# Vai trò của tiến trình master và các tiến trình worker trong Nginx

## 1. Vì sao Nginx chia thành master và worker?

Nginx là web server và reverse proxy hướng sự kiện (event-driven). Khi phục vụ nhiều kết nối HTTP/HTTPS cùng lúc, Nginx thường không tạo một tiến trình hoặc một luồng riêng cho từng kết nối. Thay vào đó, nó dùng **một tiến trình master để điều phối** và **nhiều tiến trình worker để xử lý lưu lượng mạng**. Kiến trúc này phù hợp với các tác vụ như phục vụ tệp tĩnh, định tuyến theo virtual host và location, chuyển tiếp đến upstream, cân bằng tải, kết thúc TLS, WebSocket và gRPC.

Trong module **NETWORK_PROXY_NGINX**, hiểu ranh giới giữa hai loại tiến trình giúp giải thích vì sao Nginx có thể xử lý nhiều kết nối đồng thời, cách đổi cấu hình với ít gián đoạn và cách tìm nguyên nhân sự cố khi backend phản hồi chậm.

Sau bài học, người học có thể:

- Phân biệt trách nhiệm của master, worker và các tiến trình phụ trợ tùy chọn.
- Theo dõi đường đi của một yêu cầu từ cổng lắng nghe đến backend.
- Giải thích cơ chế khởi động, giám sát worker, reload và dừng Nginx.
- Liên hệ số worker, giới hạn kết nối và tài nguyên hệ điều hành với khả năng phục vụ thực tế.
- Sử dụng lệnh và log để kiểm tra kiến trúc đang hoạt động.

## 2. Bức tranh tổng thể

~~~mermaid
flowchart TB
    C["Client: trình duyệt hoặc API consumer"]
    S["Listening socket: ví dụ 80, 443, 8080"]
    M["Master process<br/>đọc cấu hình, chuẩn bị socket,<br/>tạo và quản lý worker"]
    W1["Worker 1<br/>event loop"]
    W2["Worker 2<br/>event loop"]
    WN["Worker N<br/>event loop"]
    U["Upstream backend<br/>ứng dụng, dịch vụ API"]
    C --> S
    M -->|tạo và giám sát| W1
    M -->|tạo và giám sát| W2
    M -->|tạo và giám sát| WN
    S -->|worker nhận kết nối| W1
    S -->|worker nhận kết nối| W2
    S -->|worker nhận kết nối| WN
    W1 <-->|proxy request / response| U
    W2 <-->|proxy request / response| U
    WN <-->|proxy request / response| U
~~~

Đây là sơ đồ khái niệm: master chuẩn bị socket lắng nghe, còn các worker dùng socket được kế thừa để nhận kết nối theo cơ chế của hệ điều hành và cấu hình Nginx. **Master không đứng giữa client và worker để chuyển tiếp từng request.** Khi hoạt động bình thường, đường dữ liệu đi qua worker.

| Thành phần | Công việc chính | Có trực tiếp phục vụ request? |
| --- | --- | --- |
| **Master** | Đọc và áp dụng cấu hình, quản lý socket, tạo/giám sát worker, xử lý tín hiệu điều khiển, điều phối reload và shutdown. | Không xử lý luồng HTTP thông thường. |
| **Worker** | Nhận kết nối, thực hiện TLS handshake, phân tích HTTP, chọn virtual host/location, phục vụ nội dung, chuyển tiếp upstream, ghi log và trả phản hồi. | Có. |
| **Cache manager / cache loader** (khi có cấu hình cache tương ứng) | Quản lý dung lượng cache đĩa và nạp metadata cache sau khởi động. | Không phải worker phục vụ HTTP thông thường. |

Không phải mọi triển khai đều hiển thị số tiến trình giống nhau: số worker phụ thuộc cấu hình, còn các tiến trình phụ trợ chỉ xuất hiện khi tính năng liên quan được bật.

## 3. Master process: quản lý vòng đời và cấu hình

### 3.1. Khi Nginx khởi động

Một chuỗi khởi động điển hình trên hệ điều hành Unix/Linux:

1. Nginx đọc cấu hình chính và những tệp được khai báo bằng chỉ thị include.
2. Nginx kiểm tra cú pháp và chuẩn bị các tài nguyên cần thiết: socket lắng nghe, file log và một số vùng nhớ dùng chung.
3. Master tạo các worker theo giá trị **worker_processes**. Các worker kế thừa những tài nguyên cần dùng từ master.
4. Worker khởi tạo vòng lặp sự kiện và bắt đầu nhận, xử lý kết nối.
5. Master theo dõi vòng đời worker và nhận các tín hiệu quản trị.

Với một cài đặt thông thường, tiến trình master có thể chạy dưới quyền có đặc quyền để mở cổng thấp (ví dụ 80/443), rồi worker chuyển sang tài khoản ít đặc quyền hơn qua chỉ thị **user**. Nếu master đã chạy với tài khoản không có đặc quyền, chỉ thị **user** không tự nâng quyền hoặc chuyển được sang tài khoản khác. Quyền truy cập file chứng chỉ TLS, log, cache và socket cần được thiết lập phù hợp với môi trường triển khai.

### 3.2. Master làm gì khi worker gặp lỗi?

Master nhận thông tin khi một worker kết thúc và thông thường có thể tạo worker thay thế để duy trì số lượng mong muốn. Những kết nối do worker bị lỗi đang nắm giữ có thể bị ngắt; worker mới chỉ tiếp nhận các kết nối mới. Do đó, **tự khởi động lại worker giúp phục hồi năng lực phục vụ nhưng không bảo đảm mọi request đang chạy sẽ hoàn tất**.

Nếu toàn bộ worker liên tục lỗi, chỉ nhìn thấy master còn tồn tại không đủ để kết luận dịch vụ khỏe mạnh. Cần kiểm tra số PID worker, error log, khả năng kết nối và phản hồi thực tế.

### 3.3. Master không phải nơi xử lý ứng dụng

Master không thực thi logic API, không gọi từng backend thay worker và không xử lý body của từng HTTP request. Sự phân chia nhiệm vụ giữ cho hoạt động điều khiển, như reload cấu hình, tách khỏi luồng xử lý yêu cầu. Khi một worker bận vì nhiều kết nối hoặc các tác vụ nặng, các worker khác vẫn có thể tiến hành công việc của chúng trong phạm vi tài nguyên còn lại.

## 4. Worker process: nơi kết nối và request được xử lý

### 4.1. Một worker xử lý nhiều kết nối như thế nào?

Worker sử dụng **event loop** cùng cơ chế thông báo sự kiện I/O của hệ điều hành, thường là epoll trên Linux hoặc kqueue trên những hệ BSD. Khi một socket chưa có dữ liệu sẵn sàng, worker có thể tiếp tục xử lý socket khác mà không cần giữ một luồng chờ riêng cho mỗi kết nối.

Vòng đời đơn giản của một kết nối:

1. Worker nhận kết nối TCP đã sẵn sàng trên listening socket.
2. Nếu dùng HTTPS, worker tiến hành TLS handshake và giải mã dữ liệu theo cấu hình SSL/TLS.
3. Worker đọc, phân tích HTTP request; áp dụng server block, location, rewrite, access control, rate limit và các chỉ thị liên quan.
4. Với nội dung tĩnh, worker đọc/gửi dữ liệu. Với reverse proxy, worker tạo hoặc tái sử dụng kết nối tới upstream và chuyển tiếp request.
5. Worker nhận phản hồi backend, áp dụng xử lý thích hợp như header, cache hoặc logging, rồi gửi về client.
6. Nếu HTTP keep-alive còn hiệu lực, worker có thể giữ kết nối để phục vụ request tiếp theo; nếu không, kết nối được đóng.

Các kết nối WebSocket có thể duy trì lâu dài sau khi nâng cấp giao thức; gRPC qua HTTP/2 cũng có thể giữ nhiều stream trên kết nối sống lâu. Điều đó làm **thời gian giữ kết nối** quan trọng bên cạnh số request mỗi giây.

Mô hình event-driven cho phép xử lý nhiều kết nối với ít luồng hơn mô hình “một luồng cho một kết nối”. Tuy nhiên, không nên hiểu rằng mọi hoạt động trong mọi bản dựng Nginx đều chỉ chạy một luồng: một số tính năng, chẳng hạn thread pool cho tác vụ file I/O, có thể dùng luồng bổ trợ khi được cấu hình.

### 4.2. Một request reverse proxy đi qua đâu?

Ví dụ client gọi **GET /api/products** đến Nginx:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant B as Backend API
    C->>W: Kết nối và gửi GET /api/products
    Note over W: Chọn server/location; áp dụng quy tắc
    W->>B: Proxy request qua upstream
    B-->>W: HTTP 200 + JSON
    Note over W: Xử lý header, log, cache nếu cấu hình
    W-->>C: HTTP 200 + JSON
~~~

Master đã chuẩn bị hạ tầng để worker hoạt động, nhưng không tham gia từng mũi tên trong chuỗi request/response này. Khi backend chậm, worker có thể chờ sự kiện I/O từ backend và tiếp tục phục vụ các kết nối khác; tuy vậy, kết nối chờ vẫn sử dụng file descriptor và bộ nhớ.

### 4.3. Quan hệ giữa worker và CPU

Mỗi worker là một tiến trình riêng, có không gian địa chỉ riêng và có thể được hệ điều hành lên lịch trên một lõi CPU. Với workload thiên về network I/O, một worker có thể quản lý rất nhiều kết nối. Với workload nặng CPU như bắt tay TLS, mã hóa hoặc xử lý nội dung, số lõi CPU và phân bố tải giữa các worker có ảnh hưởng rõ rệt.

Giá trị **worker_processes auto** cho phép Nginx xác định số worker theo CPU mà nó nhận diện. Đây là điểm khởi đầu hợp lý, nhưng trong container có CPU quota, workload TLS cao hoặc tài nguyên bị chia sẻ, vẫn phải đo đạc thực tế. Tăng số worker vô hạn không làm throughput tăng vô hạn vì còn chi phí chuyển ngữ cảnh, bộ nhớ và giới hạn của backend.

## 5. Cấu hình minh họa

Ví dụ sau thể hiện một reverse proxy HTTP có hai backend. Đây là cấu hình học tập, giả định máy có tài khoản **nginx**, thư mục log/PID phù hợp và hai ứng dụng đang nghe trên cổng 9001, 9002. Cần điều chỉnh đường dẫn và người dùng theo hệ điều hành; muốn phục vụ HTTPS thực tế phải bổ sung **listen 443 ssl**, chứng chỉ và khóa TLS.

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    upstream api_backends {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name example.local;
        access_log /var/log/nginx/access.log combined;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://api_backends;
        }
    }
}
~~~

Trong cấu hình này:

| Chỉ thị | Liên hệ với kiến trúc tiến trình |
| --- | --- |
| **worker_processes auto** | Xác định số worker mà master tạo và quản lý. |
| **worker_connections 2048** | Đặt giới hạn số kết nối đồng thời mà **mỗi worker** có thể mở, trong phạm vi các giới hạn hệ thống. |
| **events** | Chứa các thiết lập xử lý kết nối và sự kiện của worker. |
| **upstream api_backends** | Khai báo nhóm backend để worker chọn đích và chuyển tiếp request. |
| **keepalive 32** trong upstream | Cho phép cache các kết nối upstream nhàn rỗi trong mỗi worker, tối đa theo cấu hình và phiên bản áp dụng; không có nghĩa chỉ xử lý được 32 request. |
| **server / location / proxy_pass** | Mô tả quy tắc mà worker áp dụng khi xử lý request; không tạo thêm một master hay một worker cho từng location. |
| **error_log / access_log** | Ghi nhận lỗi và lưu lượng; thông tin có thể đến từ các tiến trình khác nhau. |

Những chỉ thị **worker_processes** và **events** thuộc lớp cấu hình toàn cục/điều phối; quy tắc HTTP nằm trong **http**, **server**, **location**. Một máy có hàng chục virtual host hoặc location vẫn dùng chung nhóm worker của Nginx, chứ không có một worker riêng cho mỗi website.

### Đừng nhầm worker_connections với số người dùng tối đa

Giả sử Nginx có 4 worker và **worker_connections 2048**. Tích số học là **4 × 2048 = 8192 kết nối** theo giới hạn cấu hình của các worker, nhưng **không phải cam kết phục vụ 8192 client đồng thời**:

- Một request reverse proxy có thể đồng thời giữ kết nối phía client và kết nối phía upstream; cả hai đều chiếm tài nguyên kết nối/file descriptor.
- Keep-alive, WebSocket, HTTP/2 và thời gian backend xử lý quyết định bao nhiêu kết nối còn đang tồn tại.
- Giới hạn file descriptor của tiến trình (ví dụ **ulimit -n** hoặc **worker_rlimit_nofile**), bộ nhớ, CPU, backlog và năng lực backend có thể thấp hơn giới hạn cấu hình.
- Lưu lượng thực tế cần được đo bằng concurrency, requests/second, độ trễ và tỷ lệ lỗi, thay vì chỉ đọc hai tham số worker.

Vì vậy, bước điều chỉnh đầu tiên là xác định nút thắt: CPU worker, số kết nối/file descriptor, timeout upstream, tốc độ đĩa hay chính backend.

## 6. Reload và shutdown: tại sao có thể thay cấu hình với ít gián đoạn?

Master nhận tín hiệu điều khiển. Với **reload**, master thử đọc cấu hình mới, chuẩn bị các tài nguyên cần thiết và khởi động một thế hệ worker mới. Sau khi thế hệ mới sẵn sàng, worker cũ được yêu cầu dừng nhận kết nối mới và cố gắng hoàn thành các yêu cầu đang xử lý. Nếu không áp dụng được cấu hình mới, master duy trì cấu hình và worker cũ đang hoạt động.

~~~mermaid
flowchart LR
    A["Master + workers cũ"] -->|reload/HUP| B["Master kiểm tra và áp dụng cấu hình"]
    B -->|thành công| C["Tạo workers mới"]
    C --> D["Workers cũ ngừng nhận kết nối mới"]
    D --> E["Hoàn tất kết nối đang phục vụ rồi thoát"]
    B -->|thất bại| F["Tiếp tục cấu hình và workers cũ"]
~~~

Trình tự vận hành thường dùng trên Linux:

~~~bash
# Kiểm tra cú pháp và khả năng nạp cấu hình.
sudo nginx -t

# Chỉ reload sau khi kiểm tra thành công.
sudo nginx -s reload

# Kiểm tra tiến trình và phản hồi của dịch vụ.
ps -o pid,ppid,user,stat,cmd -C nginx
curl -i http://127.0.0.1:8080/
~~~

Các lệnh **nginx -s** yêu cầu có quyền gửi tín hiệu đến master và phải dùng đúng cấu hình/đường dẫn PID của phiên bản Nginx đang chạy. Với hệ thống dùng systemd, thao tác tương đương thường được thực hiện qua service manager theo unit của bản phân phối.

| Thao tác | Tín hiệu điển hình | Tác động cần nhớ |
| --- | --- | --- |
| **nginx -s reload** | HUP | Master nạp cấu hình, tạo worker mới nếu thành công; worker cũ rút dần. |
| **nginx -s quit** | QUIT | Dừng mềm (graceful shutdown), cho các request/kết nối hiện có cơ hội hoàn tất. |
| **nginx -s stop** | TERM | Yêu cầu dừng nhanh, các kết nối đang xử lý có thể bị ngắt. |
| **nginx -s reopen** | USR1 | Mở lại file log, thường dùng sau khi xoay vòng log. |

**Giới hạn của graceful reload:** kết nối dài như WebSocket hoặc stream có thể khiến worker cũ tồn tại lâu hơn dự kiến. Chỉ thị **worker_shutdown_timeout** có thể đặt thời hạn để worker cũ kết thúc; khi tới hạn, các kết nối còn lại có thể bị đóng. Do vậy “reload ít gián đoạn” không đồng nghĩa “không bao giờ ngắt kết nối”. Ứng dụng cần có khả năng kết nối lại khi thích hợp.

## 7. Quan sát master và worker trong thực tế

Trên Linux, có thể quan sát quan hệ cha–con bằng:

~~~bash
ps -o pid,ppid,user,stat,cmd -C nginx
pgrep -a nginx
~~~

Ví dụ kết quả minh họa (PID và tài khoản thay đổi theo máy):

~~~text
  PID  PPID USER   STAT CMD
 1200     1 root   Ss   nginx: master process /usr/sbin/nginx
 1201  1200 nginx  S    nginx: worker process
 1202  1200 nginx  S    nginx: worker process
~~~

Ở đây, PID 1200 là master, còn hai worker có **PPID 1200**. Để theo dõi các tín hiệu quan trọng khác:

~~~bash
# Xác định Nginx đang lắng nghe cổng nào.
sudo ss -lntp

# Đọc lỗi vận hành: quyền truy cập, socket, timeout, upstream...
sudo tail -f /var/log/nginx/error.log

# Xem access log, nếu đã khai báo đường dẫn tương ứng.
sudo tail -f /var/log/nginx/access.log

# Xem toàn bộ cấu hình sau khi xử lý các chỉ thị include.
sudo nginx -T
~~~

Lệnh **nginx -T** có thể in cả những đường dẫn hoặc giá trị cấu hình nhạy cảm, nên chỉ chia sẻ đầu ra khi đã rà soát. Trong container, đường dẫn log và cách chạy Nginx có thể khác; nhiều image chuyển log sang stdout/stderr. Khi Nginx chạy foreground bằng **daemon off;**, mô hình master/worker thông thường vẫn có thể tồn tại.

Nếu được biên dịch kèm module **stub_status**, có thể bổ sung endpoint theo dõi tổng số kết nối đang hoạt động và trạng thái Reading/Writing/Waiting. Ví dụ đặt trong một **server** chỉ được truy cập từ nội bộ:

~~~nginx
location = /nginx_status {
    stub_status;
    allow 127.0.0.1;
    deny all;
}
~~~

**stub_status** cho góc nhìn kết nối, còn **ps/top** hoặc hệ thống metrics của OS giúp nhìn CPU, RSS, PID worker và file descriptor. Không nên suy ra số worker chỉ từ số kết nối hiển thị ở stub_status.

## 8. Tình huống thường gặp và cách phân tích

| Triệu chứng | Liên quan đến master/worker ra sao? | Bước kiểm tra thực tế |
| --- | --- | --- |
| Reload xong vẫn thấy worker PID cũ | Worker cũ có thể đang hoàn tất request hoặc giữ kết nối dài. | So sánh PID trước/sau reload; kiểm tra WebSocket và **worker_shutdown_timeout**. |
| Master còn sống nhưng nhiều request thất bại | Worker có thể chết lặp lại hoặc bị giới hạn tài nguyên. | Kiểm tra số worker, error log, CPU/RAM và giới hạn file descriptor. |
| Thấy lỗi **worker_connections are not enough** | Worker đạt giới hạn kết nối mà nó có thể mở. | Quan sát số kết nối tới client/upstream, **worker_connections**, **ulimit -n** và thời gian giữ kết nối. |
| Nhiều HTTP **502 Bad Gateway** | Worker không nhận được phản hồi upstream hợp lệ; nguyên nhân có thể ở backend, kết nối hoặc giao thức. | Đọc error log, kiểm tra upstream có lắng nghe không, kiểm tra kết nối và cấu hình **proxy_pass**. |
| Nhiều HTTP **504 Gateway Timeout** | Worker chờ upstream quá thời hạn cấu hình. | Đo độ trễ backend và các timeout như **proxy_connect_timeout**, **proxy_read_timeout**. |
| CPU worker cao, độ trễ tăng | TLS, xử lý HTTP, nén, nội dung hoặc tải mạng có thể gây bão hòa. | So CPU từng PID worker, lưu lượng, profile và độ trễ backend trước khi tăng số worker. |
| Worker không mở được log hoặc file tĩnh | Tài khoản worker có thể thiếu quyền, dù master được khởi động với quyền cao hơn. | Xem **user**, quyền thư mục/tệp và lỗi **permission denied**. |

Ví dụ, khi upstream mất kết nối và Nginx trả **502**, việc “tăng worker_processes” thường không giải quyết gốc rễ. Đầu tiên hãy xác minh backend có thực sự chạy, địa chỉ/cổng đúng và lỗi được ghi ở error log. Tương tự, khi thấy kết nối WebSocket duy trì qua reload, hãy xem đó là hệ quả của cơ chế rút worker cũ trước khi kết luận reload bị treo.

## 9. Thực hành nhỏ: tự kiểm chứng vai trò từng tiến trình

Giả sử bạn có một máy thử nghiệm với Nginx đang hoạt động và có quyền quản trị phù hợp:

1. Chạy **ps -o pid,ppid,user,stat,cmd -C nginx** và xác định PID master, PID các worker, quan hệ PPID giữa chúng.
2. Ghi lại danh sách PID, sau đó kiểm tra cú pháp bằng **nginx -t** và reload bằng **nginx -s reload**. Quan sát sự thay đổi PID worker và việc master thường giữ nguyên PID.
3. Gọi thử một virtual host hoặc endpoint reverse proxy bằng **curl**. Đối chiếu access log và error log nếu có lỗi.
4. Đọc **worker_processes** và **worker_connections** trong cấu hình đang áp dụng. Giải thích vì sao tích của chúng không bằng số request đồng thời có thể bảo đảm.
5. Nếu dùng WebSocket hoặc kết nối dài, quan sát worker cũ sau reload và giải thích tại sao nó có thể còn sống một khoảng thời gian.

Chỉ thực hiện reload trên môi trường thử nghiệm hoặc nơi bạn được phép thay đổi dịch vụ. Không cần cố tình kill worker trong hệ thống đang phục vụ người dùng để chứng minh cơ chế tự phục hồi.

### Câu hỏi tự kiểm tra

1. Vì sao một Nginx có 100 virtual host không cần tạo 100 worker?
2. Master cần làm gì khi nhận HUP, và worker cũ xử lý kết nối đang mở ra sao?
3. Trong reverse proxy, một client có thể dùng nhiều hơn một file descriptor ở phía Nginx vì sao?
4. Nếu backend chậm nhưng worker vẫn hoạt động, bước chẩn đoán tiếp theo là gì?
5. Vì sao khi nâng **worker_processes** mà backend đã quá tải, thời gian phản hồi vẫn có thể không cải thiện?

## 10. Những ý cần ghi nhớ

- **Master quản lý cấu hình và vòng đời tiến trình; worker trực tiếp phục vụ lưu lượng HTTP/HTTPS.**
- **Mỗi worker xử lý nhiều kết nối bằng event loop**, giúp tận dụng I/O không đồng bộ mà không cần một tiến trình cho từng client.
- Khi reload thành công, **thế hệ worker mới tiếp nhận lưu lượng** và worker cũ được yêu cầu rút dần; kết nối dài cần được tính đến.
- **Số worker và số kết nối là giới hạn kỹ thuật, không phải cam kết throughput.** Tối ưu Nginx phải đo cả tài nguyên OS, thời gian giữ kết nối, TLS và khả năng backend.
- Khi chẩn đoán reverse proxy, hãy phân biệt lỗi quản lý tiến trình, lỗi worker quá tải và lỗi của upstream; phối hợp PID, log, metrics và kiểm thử request thực tế.
