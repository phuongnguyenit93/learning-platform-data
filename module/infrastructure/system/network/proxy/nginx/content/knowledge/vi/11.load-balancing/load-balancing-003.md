# Least connections với `least_conn` và bài toán thời gian xử lý lệch nhau

## 1. Bối cảnh: chia đều request có phải chia đều tải?

Một hệ thống web dùng Nginx làm **reverse proxy** trước hai backend phục vụ cùng một API:

- Backend A thường hoàn thành một request trong **100 ms**.
- Backend B thường hoàn thành cùng loại request trong **1.500 ms**, chẳng hạn do tài nguyên khác nhau hoặc độ trễ dịch vụ phụ thuộc.
- Client gửi request liên tục trong một khoảng thời gian dài.

Nếu phân phối theo **round robin**, các request được luân phiên qua A và B. Sau đủ nhiều request, hai máy có thể nhận số request tương tự nhau, nhưng B phải giữ các request **đang chạy** lâu hơn. Bởi vậy số kết nối/request chưa hoàn tất tại B có thể cao hơn đáng kể.

Ngược lại, chiến lược **least connections** của Nginx chọn backend dựa trên số **kết nối upstream đang hoạt động** tại thời điểm lựa chọn, có tính đến trọng số của từng server. Điều này thường phù hợp khi thời gian xử lý request khác nhau đáng kể.

```mermaid
flowchart LR
    C["Clients<br/>request ngắn + dài"]
    N["Nginx<br/>least_conn"]
    A["Backend A<br/>ít kết nối đang hoạt động"]
    B["Backend B<br/>nhiều kết nối đang hoạt động"]
    C --> N
    N -->|"Ưu tiên khi phù hợp"| A
    N -.->|"Vẫn có thể nhận request"| B
```

Bài học thuộc chương **Cân bằng tải** của module **NETWORK_PROXY_NGINX**. Phạm vi module là cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, giới hạn lưu lượng, logging và chẩn đoán. Ở đây, trọng tâm là **`least_conn` trong upstream** và lý do thời gian xử lý không đều làm thay đổi tải thực tế.

Sau bài này, người học có thể:

1. Phân biệt phân phối **số request** với phân phối **kết nối đang hoạt động**.
2. Hiểu cơ chế `least_conn`, trọng số và quy tắc khi hòa.
3. Giải thích vì sao request dài, SSE hoặc WebSocket ảnh hưởng lựa chọn backend.
4. Cấu hình `upstream` sử dụng `least_conn` và `proxy_pass` đúng ngữ cảnh.
5. Nhận ra hạn chế của thuật toán khi backend không đồng đều CPU, bộ nhớ, queue và latency.
6. Tạo bài lab hai backend nhanh/chậm, đo kết quả và so sánh với round robin.
7. Phân biệt `least_conn` với keepalive, `max_conns`, health checking và rate limiting.

## 2. Từ round robin đến least connections

Nginx có nhiều cách chọn một server trong nhóm upstream. Với HTTP upstream thông thường, **round robin có trọng số** là cơ chế mặc định nếu không chọn thuật toán khác:

```nginx
upstream api_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Nếu hai backend tương đương và các request có thời lượng gần nhau, round robin dễ hiểu và thường hoạt động tốt. Nhưng nó **không nhìn trực tiếp số request đang xử lý tại mỗi backend** khi chọn server.

Khi muốn chọn theo kết nối đang hoạt động, thêm `least_conn`:

```nginx
upstream api_pool {
    least_conn;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Directive `least_conn` được khai báo **trong `upstream` và trước các dòng `server`** của nhóm. Với hai server có trọng số bằng nhau và cùng khả dụng, nếu A đang có 7 kết nối upstream hoạt động, B có 2, request mới thường được chọn vào B.

**Ý nghĩa không phải**: Nginx dự đoán backend nào sẽ trả kết quả nhanh nhất. Nginx đang quan sát **số kết nối hiện hoạt đã biết trong trạng thái upstream**, không đo trực tiếp CPU, lượng việc của database hay thời gian chạy dự kiến cho request kế tiếp.

### Bảng so sánh nhanh

| Tiêu chí | Round robin | `least_conn` |
| --- | --- | --- |
| Thông tin dùng chọn backend | Lượt phân phối có trọng số | Số kết nối upstream hoạt động, có xét trọng số |
| Khi request có thời lượng gần nhau | Đơn giản, thường đủ tốt | Cũng có thể phù hợp |
| Khi request có thời lượng rất khác nhau | Backend nhận request dài có thể tích tụ nhiều kết nối | Có xu hướng tránh backend đang giữ nhiều kết nối |
| Khi request mới đồng thời tới lúc mọi backend đều rảnh | Phân phối theo lượt | Có thể phân phối tương tự do nhiều lần hòa |
| Có biết backend đang dùng bao nhiêu CPU? | Không | Không |
| Có biết độ trễ của request tương lai? | Không | Không |
| Khi backend trả lỗi rất nhanh | Cần health/failover phù hợp | Cũng cần health/failover; ít kết nối không đồng nghĩa khỏe |

Không nên gọi `least_conn` là “thuật toán tốt nhất”. Nó giải quyết **một tín hiệu cụ thể** của tải, không giải quyết toàn bộ bài toán năng lực phục vụ.

## 3. Kết nối đang hoạt động khác gì tổng request và socket nhàn rỗi?

Ba loại số liệu dễ bị nhầm:

1. **Tổng request đã phân phối**: số request được gửi tới backend trong một khoảng thời gian.
2. **Kết nối upstream đang hoạt động**: kết nối hiện được sử dụng để xử lý request/response, tại thời điểm Nginx quyết định chọn backend.
3. **Kết nối upstream idle trong keepalive pool**: socket đã hoàn tất một lượt trao đổi và đang chờ được tái sử dụng.

Thuật toán `least_conn` dựa trên **active connections**, không phải “request đã gửi từ lúc khởi động Nginx” và cũng không đơn giản là số socket TCP, bao gồm cả mọi keepalive idle socket, nhìn từ hệ điều hành.

Ví dụ:

| Backend | Request đã phục vụ trong 1 phút | Active upstream connections hiện tại | Idle keepalive connections |
| --- | ---: | ---: | ---: |
| A | 400 | 2 | 8 |
| B | 400 | 9 | 1 |

Dù số request trong phút bằng nhau, tại thời điểm kế tiếp A có **ít kết nối hoạt động hơn**. Với trọng số bằng nhau và cả hai khả dụng, `least_conn` ưu tiên A. Các kết nối idle có thể tiếp tục tồn tại trong pool và tiêu thụ tài nguyên, nhưng không nên coi chúng là “9 + 1 = 10 đơn vị active” của B.

### Một request HTTP có tương đương một kết nối TCP mãi mãi?

Không. Với `proxy_pass` HTTP/1.1 và keepalive, một kết nối upstream có thể **được dùng lần lượt** cho nhiều request theo thời gian. Ở một thời điểm một kết nối HTTP/1.1 đang xử lý exchange có thể được tính là hoạt động; khi hoàn tất và trở thành idle, nó không còn đại diện cho một request đang chạy.

Một WebSocket hoặc luồng HTTP kéo dài có thể chiếm giữ kết nối upstream lâu hơn nhiều. Cơ chế trên không tương đương trực tiếp với “số người dùng đăng nhập” hay “số kết nối client đến Nginx”.

## 4. Least connections chọn backend thế nào?

### Không có trọng số khác nhau

Giả sử hai backend đều có `weight=1`:

```text
Trước request mới:

A: 6 active upstream connections
B: 2 active upstream connections

least_conn  -> chọn B (nếu B khả dụng và không vướng giới hạn khác)
```

Sau khi Nginx mở/chọn kết nối cho request đó, trạng thái hoạt động thay đổi. Nếu B nhanh hoàn thành, số active của B giảm và nó có thể tiếp tục được chọn. Nếu B bắt đầu xử lý request chậm, số active của B giữ cao hơn; thuật toán sẽ có xu hướng chuyển nhiều lượt sang A.

**Quyết định được đưa ra tại thời điểm chọn upstream**. Khi một request đã vào B, `least_conn` không liên tục di chuyển request ấy sang A chỉ vì B trở nên bận.

### Có trọng số `weight`

Cấu hình:

```nginx
upstream api_pool {
    least_conn;

    server 10.0.0.11:8080 weight=3;
    server 10.0.0.12:8080 weight=1;
}
```

Nginx xét số active **có tính đến trọng số**, nên backend có trọng số lớn có thể nhận nhiều kết nối đồng thời hơn trước khi trở thành “bận tương đối”. Một mô hình tư duy hữu ích để so sánh là **active connections / weight**, tuy cách triển khai thực tế còn có xử lý tie, trạng thái lỗi và điều kiện khác.

| Backend | Active | Weight | Mức bận tương đối để hình dung |
| --- | ---: | ---: | ---: |
| A | 6 | 3 | 6 / 3 = 2 |
| B | 3 | 1 | 3 / 1 = 3 |

Ở ví dụ này, A có nhiều active connection **về số tuyệt đối**, nhưng mức bận tương đối theo weight lại thấp hơn B. `least_conn` có thể ưu tiên A, khác với cách chỉ chọn số active nhỏ nhất.

Khi nhiều backend có **mức bận tương đối bằng nhau**, Nginx sử dụng một dạng **weighted round robin** để lựa chọn giữa các ứng viên ấy. Vì vậy việc nhìn vào ảnh chụp số active bằng nhau không đủ để dự đoán chắc tên backend được chọn cho một request đơn lẻ.

**Cảnh báo:** `weight` là trọng số phân phối, không phải chứng minh backend có năng lực CPU chính xác theo tỉ lệ đó. Chọn `weight=3` chỉ vì A có ba CPU còn B có một CPU có thể sai nếu thời gian xử lý phụ thuộc I/O, bộ nhớ hoặc dịch vụ ngoài.

## 5. Bài toán thời gian xử lý lệch nhau: ví dụ định lượng

Giả sử client gửi trung bình **20 request/giây** vào Nginx trong khoảng thời gian đủ dài. Hai backend đồng cấu hình về nghiệp vụ, nhưng vì lý do hệ thống:

- A phục vụ một request trong khoảng **0,1 giây**.
- B phục vụ một request trong khoảng **1,5 giây**.

Nếu round robin phân phối gần **10 request/giây tới mỗi backend**, số request trung bình đang được xử lý có thể xấp xỉ:

```text
A: 10 request/s × 0,1 s = 1 request đang xử lý (trung bình)
B: 10 request/s × 1,5 s = 15 request đang xử lý (trung bình)
```

Đây là trực giác dựa trên **Little's Law**: trong trạng thái ổn định, số công việc trung bình trong hệ thống xấp xỉ bằng tốc độ đến trung bình nhân với thời gian mỗi công việc ở trong hệ thống. Nó **không phải dự đoán chính xác** cho từng giây; các đợt burst, queue, timeout, lỗi, retry và giới hạn năng lực backend có thể làm sai khác lớn.

```mermaid
flowchart LR
    R["20 req/s"]
    RR["Round robin<br/>10 req/s mỗi bên"]
    A["A: 0,1 s<br/>≈1 in-flight"]
    B["B: 1,5 s<br/>≈15 in-flight"]
    R --> RR
    RR --> A
    RR --> B
```

Nếu đổi sang `least_conn`, tại những thời điểm A chỉ có ít request đang chạy hơn B, Nginx có xu hướng chọn A thường xuyên hơn. Phân phối sẽ **không nhất thiết 50/50 về số request**, vì mục tiêu không phải chia đều lượt request.

Một mô hình lý tưởng hóa, giả sử tốc độ xử lý vẫn giữ nguyên và không có giới hạn tài nguyên, có thể thấy trạng thái cân bằng tương đối khi:

```text
λA × 0,1 ≈ λB × 1,5
λA + λB = 20

=> λA ≈ 18,75 request/s
=> λB ≈ 1,25 request/s
```

Đây chỉ là **phép tính minh họa** cho hai backend có thời gian phục vụ cố định, không phải lời bảo đảm Nginx sẽ chia đúng các con số ấy. Thực tế thời gian xử lý thay đổi theo tải, request không đồng nhất, bộ đệm proxy, keepalive, các worker Nginx, khả năng kết nối và giới hạn CPU/DB.

### Vì sao kết quả này hữu ích?

Thuật toán ưu tiên nơi có ít kết nối đang hoạt động có thể **tránh dồn thêm nhiều request lên backend đang bận**, nhất là khi các request dài làm kết nối upstream mở trong thời gian đáng kể.

Nhưng điều đó cũng bộc lộ giới hạn: nếu A nhanh do đã tận dụng gần hết CPU và không thể nhận thêm request nhanh hơn nữa, `least_conn` có thể tiếp tục ưu tiên A trước khi các kết nối trên A tăng đủ. **Ít kết nối** không đồng nghĩa **còn nhiều tài nguyên**.

## 6. Thời gian phục vụ lệch nhau do request, không chỉ do máy

Không phải lúc nào A luôn nhanh còn B luôn chậm. Trong cùng backend có thể có:

| Loại request | Ví dụ | Thời lượng tương đối | Ảnh hưởng active connections |
| --- | --- | --- | --- |
| Truy vấn ngắn | `GET /api/products` từ cache | 20–100 ms | Giữ kết nối rất ngắn |
| Tác vụ CPU | `POST /api/render` | Vài giây | Giữ kết nối đến khi trả kết quả, nếu xử lý đồng bộ |
| Truy vấn DB chậm | `GET /api/report` | Vài giây đến hàng chục giây | Tăng số request đang hoạt động |
| SSE / long polling | `GET /events` | Phút hoặc giờ | Kết nối có thể duy trì lâu |
| WebSocket | `GET /ws` với Upgrade | Rất dài | Một tunnel có thể giữ kết nối backend lâu |
| Download | `GET /files/big.zip` | Phụ thuộc size, bandwidth, buffering | Kết nối upstream có thể ngắn hoặc dài tùy cơ chế gửi |

Trong hỗn hợp này, round robin có thể vô tình gửi nhiều request dài đến một backend. `least_conn` phản ánh việc một backend đang giữ nhiều kết nối hơn, từ đó giảm xu hướng tiếp tục chọn backend ấy.

Tuy nhiên, **một kết nối SSE ít dữ liệu** và **một request nén video dùng hết CPU** đều có thể được coi là một kết nối hoạt động. `least_conn` không đo lượng CPU hoặc memory cho từng kết nối. Nếu workload quá khác biệt, nên cân nhắc tách `location`/`upstream` hoặc dịch vụ theo loại công việc, thay vì chỉ dựa trên số active.

## 7. Cấu hình Nginx hoàn chỉnh có `least_conn`

Giả sử hai backend HTTP tại `127.0.0.1:9001` và `127.0.0.1:9002`, có API dưới đường dẫn `/api/`. Cấu hình sau đặt trong ngữ cảnh `http` (ví dụ file site được include bởi `http` của `nginx.conf`).

```nginx
upstream api_pool {
    # Giữ trạng thái upstream dùng chung giữa các worker của
    # cùng một Nginx instance (nếu version/build hỗ trợ).
    zone api_pool_zone 64k;

    # Đặt phương pháp trước các dòng server.
    least_conn;

    server 127.0.0.1:9001 weight=1 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:9002 weight=1 max_fails=2 fail_timeout=10s;

    # Idle upstream sockets được cache theo worker.
    keepalive 16;
}

log_format lb_trace
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_response_time=$upstream_response_time '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/lb-access.log lb_trace;
    error_log  /var/log/nginx/lb-error.log warn;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;

        # Cho phép HTTP/1.1 upstream keepalive;
        # không gửi Connection: close mặc định.
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
```

**Đọc cấu hình theo từng tầng:**

- `upstream api_pool` gom nhiều server có cùng vai trò.
- `least_conn` quyết định cách chọn server trong nhóm khi có request cần kết nối đến upstream.
- `zone api_pool_zone 64k` chia sẻ cấu hình/trạng thái runtime của nhóm giữa worker trong **một Nginx instance**; không chia sẻ tự động giữa các máy Nginx khác nhau.
- `weight=1` cho cả hai backend nghĩa là không ưu tiên backend nào bằng trọng số.
- `max_fails=2 fail_timeout=10s` điều chỉnh cơ chế đánh dấu server không khả dụng sau các **lần thử không thành công** theo định nghĩa proxy module; không có nghĩa Nginx kiểm tra sức khỏe ứng dụng bằng một endpoint định kỳ.
- `keepalive 16` là số **kết nối upstream idle tối đa được cache cho mỗi worker**, không phải 16 kết nối active tối đa.
- `proxy_http_version 1.1` cùng `proxy_set_header Connection "";` phối hợp với backend HTTP/1.1 có hỗ trợ kết nối giữ sống.
- `proxy_pass http://api_pool;` không kèm phần URI, nên request `/api/users` thông thường vẫn đi tới backend với URI `/api/users`.

**Giới hạn ví dụ:** cấu hình listen chỉ trên loopback phục vụ lab. Khi triển khai thực, phải chọn interface, firewall và TLS/HTTPS phù hợp. Các backend cũng phải đang chạy tại hai port đã khai báo; các đường dẫn log phải có quyền ghi.

Không cần chỉnh `worker_processes`, `worker_connections` hoặc toàn bộ `nginx.conf` chỉ để thêm `least_conn`. Cần đo thực tế trước khi thay đổi giới hạn tài nguyên.

## 8. Vì sao `zone` quan trọng nếu có nhiều worker?

Nginx có thể chạy nhiều worker. Khi không dùng một vùng shared memory cho trạng thái upstream, mỗi worker có thể duy trì thông tin về nhóm backend trong phạm vi riêng. Trong một cấu hình có nhiều worker, điều này khiến mỗi worker cân nhắc kết nối hoạt động mà nó đang biết, thay vì một bức tranh chung chính xác cho toàn bộ instance.

```nginx
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Vùng `zone` giúp các worker của **cùng instance** chia sẻ trạng thái upstream hỗ trợ lựa chọn backend nhất quán hơn. Đây là lựa chọn hữu ích khi muốn đo và triển khai `least_conn` trên nhiều worker.

Tuy nhiên:

- Không phải mọi loại trạng thái hoặc tài nguyên của worker đều chuyển thành tài nguyên dùng chung chỉ vì có `zone`.
- HTTP keepalive pool vẫn có đặc điểm lưu socket idle **theo worker**.
- Một nhóm `upstream` ở Nginx instance A không tự chia sẻ bộ đếm kết nối với instance B ở một node khác.
- Khi Nginx nằm sau một load balancer ngoài và có nhiều replica, mỗi replica có góc nhìn riêng về lưu lượng nó nhận.
- Cần kiểm tra hỗ trợ `zone` và dung lượng zone theo phiên bản/build Nginx đang chạy.

**`64k` trong `zone` là kích thước vùng nhớ chia sẻ**, không phải 64.000 request/giây hay kích thước body. Việc chọn zone quá nhỏ có thể gây lỗi cấu hình hoặc không đủ không gian chứa trạng thái cần thiết; phải đo theo số server và yêu cầu triển khai.

## 9. Weight không thay thế kiểm tra năng lực backend

Một cặp server khác cấu hình:

```nginx
upstream api_pool {
    least_conn;
    server 10.0.0.11:8080 weight=2;
    server 10.0.0.12:8080 weight=1;
}
```

Cách diễn giải:

- A có trọng số gấp đôi B, nên được phép chịu **mức active cao hơn tương đối** trước khi trở thành ứng viên kém hấp dẫn trong lựa chọn `least_conn`.
- Nếu cả hai có cùng số active, A thường được ưu tiên hơn theo mức bận đã chuẩn hóa.
- `weight=2` không cam kết “A chắc chắn nhận đúng 2/3 số request” trong mọi cửa sổ thời gian.
- Nếu B nhận nhiều request SSE sống lâu, A có thể nhận nhiều request HTTP ngắn vượt xa tỷ lệ 2:1.

### Khi nào nên đặt weight khác nhau?

Có thể cân nhắc khi backend khác nhau rõ ràng về khả năng phục vụ, ví dụ số CPU, RAM, giới hạn ứng dụng, kết nối DB hay mức latency đã đo. Nhưng cần đặt weight dựa trên **đo kiểm sức tải thực tế**, không chỉ tên máy hoặc số vCPU.

Nếu một backend bị suy giảm bất thường, đừng lập tức tăng weight của backend khác mà không kiểm tra bottleneck. Cũng cần rà soát dữ liệu phiên, tính đồng nhất dịch vụ và khả năng failover trước khi gửi thêm traffic.

## 10. HTTP keepalive và `least_conn`: không cộng nhầm các socket idle

Nhiều cấu hình dùng đồng thời:

```nginx
upstream api_pool {
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

`keepalive 16` giúp Nginx giữ một số kết nối upstream **đã hoàn tất request** để tái sử dụng. Một socket TCP đang mở không nhất thiết nghĩa là backend đang xử lý request. Đừng nhìn `netstat`/`ss` rồi mặc định toàn bộ socket `ESTABLISHED` là active trong thuật toán `least_conn`.

Điểm đáng chú ý:

1. **Connection reuse** giúp giảm chi phí thiết lập TCP/TLS upstream.
2. **Least connections** quyết định server để gửi công việc mới dựa trên trạng thái active mà thuật toán quản lý.
3. Một backend có nhiều idle socket vẫn có thể được xem là ít bận nếu ít request đang dùng kết nối.
4. Backend có thể đóng idle socket theo timeout; việc đó không có nghĩa Nginx mất chức năng least_conn.
5. Với WebSocket, socket đang tunnel dữ liệu là kết nối dài đang hoạt động, không phải idle keepalive socket sẵn sàng cho request tiếp theo.

Kết hợp hai cơ chế có ích, nhưng chúng giải quyết **hai vấn đề khác nhau**: chọn server và giảm overhead kết nối.

## 11. `max_conns` và `least_conn`: chọn ít không có nghĩa cho phép vô hạn

Đối với các phiên bản Nginx hỗ trợ tham số `max_conns` của upstream `server`, có thể giới hạn số kết nối đồng thời tới mỗi backend:

```nginx
upstream api_pool {
    zone api_pool_zone 64k;
    least_conn;

    server 10.0.0.11:8080 max_conns=100;
    server 10.0.0.12:8080 max_conns=50;
}
```

Ở đây, `max_conns=100` và `max_conns=50` là ngưỡng **kết nối đồng thời đang hoạt động** mà Nginx quản lý cho mỗi server theo cơ chế module và cấu hình. Chúng không phải giới hạn số request/giây, cũng không phải giới hạn tổng số người dùng.

Một số lưu ý quan trọng:

- Khi upstream có **shared memory zone**, giới hạn active connection có thể được quản lý chung giữa các worker trong instance; nếu không dùng shared memory, ý nghĩa có thể là giới hạn **theo worker**.
- Do các socket keepalive idle, nhiều worker và cách chia sẻ trạng thái, số kết nối TCP thực thấy ở backend có thể lớn hơn mức `max_conns` nếu chỉ đếm socket, đặc biệt trong những điều kiện mà tài liệu Nginx nêu.
- `least_conn` cố chọn server theo tải, nhưng **không vượt qua** các trạng thái server không khả dụng hoặc giới hạn connection do module thực thi.
- Nếu tất cả backend đã quá giới hạn hoặc không khả dụng, request có thể bị lỗi hoặc cần cơ chế hàng đợi/failover phù hợp; `least_conn` tự nó **không phải hàng đợi không giới hạn**.
- Không nên coi `max_conns` là cách bảo vệ duy nhất cho database pool hay thread pool của ứng dụng.

**Không trộn lẫn `max_conns` và `keepalive 16`:** một bên liên quan ngưỡng active connections, bên kia là số idle upstream sockets có thể lưu để tái sử dụng. Chúng đo hai điều khác nhau.

## 12. Health checking và lỗi nhanh: mặt trái của thuật toán

Giả sử B gặp sự cố và **trả HTTP 500 gần như tức thì**. Vì mỗi request lỗi hoàn tất nhanh, B có thể thường xuyên có **ít active connections**. Nếu chỉ xét số connection mà không xét trạng thái lỗi, `least_conn` có thể tiếp tục coi B là ứng viên ít bận.

Vì vậy hệ thống cần thêm cơ chế đánh dấu thất bại, retry và giám sát sức khỏe backend.

```nginx
upstream api_pool {
    least_conn;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

**Cần phân biệt:**

- `max_fails` và `fail_timeout` hỗ trợ **passive failure handling** dựa trên những lần kết nối/trao đổi thất bại mà Nginx coi là unsuccessful attempt; không nhất thiết tự kiểm tra URL `/health` theo lịch.
- HTTP `500` **không tự động** khiến Nginx đánh dấu một attempt là unsuccessful trong mọi cấu hình. Các mã HTTP tính vào cơ chế này phụ thuộc `proxy_next_upstream` và quy tắc của module.
- Một backend trả `200` nhưng dữ liệu sai nghiệp vụ hoặc response chậm bất thường có thể vẫn được xem là “khả dụng” theo tín hiệu health ở tầng Nginx.
- **Active health checks** và một số tính năng tinh chỉnh theo thời gian phản hồi phụ thuộc sản phẩm/phiên bản Nginx; không nên giả định bản Nginx OSS bất kỳ đều có cùng khả năng với NGINX Plus.

Ví dụ giới hạn retry cho một API có thể thêm ở location:

```nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;
}
```

Ví dụ có chủ đích **không** bật retry rộng cho các method không idempotent. Với POST tạo đơn hàng/thanh toán, request có thể được backend xử lý một phần trước khi đứt kết nối; thử lại tùy tiện có thể gây ghi lặp. Nginx cũng không thể luôn retry sau khi đã gửi response tới client. Cần đối chiếu hành vi mặc định và chính sách từng API, đồng thời dùng idempotency key khi nghiệp vụ yêu cầu.

**Kết luận:** `least_conn` là thuật toán phân phối khi backend còn khả dụng. Nó không thay thế health checking, timeout, circuit breaker, hay logic retry ở ứng dụng.

## 13. `proxy_buffering` làm thay đổi thời gian chiếm kết nối upstream

Nginx có thể đệm phản hồi backend:

```nginx
location /download/ {
    proxy_pass http://api_pool;
    proxy_buffering on;
}
```

Khi `proxy_buffering on`, Nginx có thể đọc response từ backend vào RAM và file tạm nhanh hơn tốc độ client nhận. Backend có cơ hội **hoàn tất gửi dữ liệu và giải phóng kết nối upstream sớm hơn**, dù client vẫn đang tải về từ Nginx.

Ngược lại:

```nginx
location /stream/ {
    proxy_pass http://api_pool;
    proxy_buffering off;
}
```

Khi `proxy_buffering off`, Nginx truyền dữ liệu từ upstream gần với nhịp gửi client hơn. Nếu client chậm, backpressure có thể kéo dài thời gian upstream connection đang được dùng.

Vì vậy, cùng một backend và cùng kích thước response, thời gian “active connection” mà `least_conn` quan sát có thể khác nhau theo buffering, tốc độ client và cách backend phát dữ liệu.

**Đừng nhầm:**

- Request còn mở giữa **client ↔ Nginx** không nhất thiết tương đương một kết nối còn active giữa **Nginx ↔ backend**.
- Nếu Nginx đã nhận xong response và đóng/trả kết nối upstream vào keepalive pool, client tải chậm từ buffer không đồng nghĩa backend tiếp tục bị tính active.
- Ngược lại, SSE/WebSocket sống lâu có thể khiến kết nối upstream ở trạng thái hoạt động lâu, khiến `least_conn` ưu tiên backend khác cho request mới.

Điều này liên hệ trực tiếp tới thiết kế location, upstream và chính sách streaming trong module.

## 14. SSE, long polling và WebSocket: kết nối dài có thể chi phối lựa chọn

### Server-Sent Events và long polling

SSE thường là HTTP response `text/event-stream` giữ mở nhiều phút hoặc lâu hơn. Nếu Nginx truyền stream trực tiếp (thường dùng `proxy_buffering off`), mỗi kết nối còn hoạt động có thể tiếp tục ảnh hưởng bộ đếm active của nhóm upstream.

```nginx
upstream event_pool {
    least_conn;
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 8080;

    location /events/ {
        proxy_pass http://event_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_buffering off;
        proxy_read_timeout 1h;
    }
}
```

Khi có nhiều stream dài, `least_conn` có thể phân phối stream mới về backend có ít kết nối stream đang mở hơn. Nhưng **số kết nối không phản ánh số event/giây, CPU hay dung lượng dữ liệu**: một stream gần như idle và một stream gửi dữ liệu lớn có thể cùng được đếm là một kết nối.

### WebSocket

WebSocket truyền thống sử dụng HTTP/1.1 Upgrade rồi chuyển thành tunnel. Một WebSocket thường giữ kết nối backend lâu, nên số active có thể là tín hiệu để tránh backend đang giữ nhiều socket.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_pool {
    least_conn;
    server 10.0.0.31:8080;
    server 10.0.0.32:8080;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://ws_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Cấu hình dùng `least_conn` để chọn WebSocket backend ban đầu, nhưng **không chuyển một WebSocket đã thiết lập sang backend khác khi active counts thay đổi**. Việc nâng cấp WebSocket cần các header `Upgrade`/`Connection` và timeout phù hợp; `least_conn` không tự làm thay các phần này.

### gRPC

gRPC thường dùng HTTP/2 và `grpc_pass`, không phải mẫu `proxy_pass` HTTP/1.1. Nhiều stream gRPC có đặc điểm multiplexing khác HTTP/1.1; cần đánh giá ý nghĩa kết nối và concurrency đối với module/protocol đang dùng.

Khi tối ưu gRPC, hãy kiểm tra phiên bản Nginx, cách `grpc_pass` sử dụng upstream group, số stream, tải CPU và queue của backend. Không suy luận một kết nối TCP HTTP/2 luôn bằng một công việc nghiệp vụ.

## 15. Khi nào nên tách các nhóm upstream?

Giả sử một ứng dụng có cả request cực ngắn và kết nối dài:

```text
/api/products   -> JSON, 20–50 ms
/api/report     -> báo cáo, 5–30 s
/events/        -> SSE, mở lâu
/ws/            -> WebSocket, mở lâu
```

Nếu tất cả đi chung một upstream, active connections từ SSE và WebSocket có thể chi phối tín hiệu `least_conn`, trong khi nhu cầu CPU/DB của request JSON ngắn hoàn toàn khác.

Một phương án kiến trúc là **tách pool theo loại tải**:

```nginx
upstream api_short_pool {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

upstream event_pool {
    least_conn;
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_short_pool;
    }

    location /events/ {
        proxy_pass http://event_pool;
        proxy_buffering off;
    }
}
```

Cách này có ý nghĩa khi có backend/worker pool được **cấp tài nguyên hoặc triển khai riêng** cho các loại workload. Đừng tạo hai upstream chỉ khác tên nhưng trỏ đến cùng các backend và cùng resource pool rồi kỳ vọng hai tải được cô lập thực sự: chúng có thể vẫn cạnh tranh cùng CPU, RAM, DB connections và network.

Tách nhóm phải đi kèm capacity planning, cách scale, session/state và quan sát riêng từng nhóm.

## 16. Lab: dựng hai backend khác nhau về thời gian phản hồi

Bài lab này mô phỏng hai backend HTTP xử lý cùng request nhưng có thời gian đáp ứng khác nhau:

- Backend `fast` ở `127.0.0.1:9001`: trả sau khoảng **100 ms**.
- Backend `slow` ở `127.0.0.1:9002`: trả sau khoảng **1.500 ms**.
- Nginx nhận request tại `127.0.0.1:8080` và chọn upstream bằng `least_conn`.

**Lưu ý:** đây là mô phỏng I/O delay bằng timer trong Node.js. Nó không tạo áp lực CPU hoặc DB tương đương workload production, và không phải benchmark kết luận mức lợi ích thực tế. Chỉ chạy trong môi trường lab có quyền kiểm soát.

### Bước 1 — Backend Node.js trả tên máy và độ trễ

Người học tạo file `backend-demo.js` trong **thư mục lab riêng**:

```javascript
const http = require("node:http");

const port = Number(process.argv[2] || 9001);
const name = process.argv[3] || "fast";
const baseDelayMs = Number(process.argv[4] || 100);

let active = 0;
let completed = 0;

http.createServer((req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;

  if (path === "/health") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("ok\n");
    return;
  }

  if (path !== "/api/work") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  active += 1;
  const activeAtStart = active;
  const startedAt = Date.now();

  const timer = setTimeout(() => {
    completed += 1;
    const response = {
      backend: name,
      delayMs: baseDelayMs,
      activeAtStart,
      activeAtFinish: active,
      durationMs: Date.now() - startedAt,
      completed
    };

    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8"
    });
    res.end(JSON.stringify(response) + "\n");
    active -= 1;
  }, baseDelayMs);

  // Tránh rò timer khi client/proxy đóng kết nối sớm.
  res.on("close", () => {
    if (!res.writableEnded) {
      clearTimeout(timer);
      active -= 1;
    }
  });
}).listen(port, "127.0.0.1", () => {
  console.log(name + " backend listening on " + port +
              ", delay=" + baseDelayMs + "ms");
});
```

Trong hai terminal khác nhau:

```bash
node backend-demo.js 9001 fast 100
```

```bash
node backend-demo.js 9002 slow 1500
```

Gọi thử trực tiếp:

```bash
curl -sS http://127.0.0.1:9001/api/work
curl -sS http://127.0.0.1:9002/api/work
```

Ví dụ kết quả:

```json
{"backend":"fast","delayMs":100,"activeAtStart":1,"activeAtFinish":1,"durationMs":103,"completed":1}
```

Các giá trị `durationMs` thay đổi theo timer và scheduler. Không kỳ vọng đúng 100 hoặc 1.500 mili giây tuyệt đối.

### Bước 2 — Nginx ở chế độ `least_conn`

Thêm cấu hình vào file được Nginx include trong ngữ cảnh `http`:

```nginx
upstream demo_pool {
    zone demo_pool_zone 64k;
    least_conn;

    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    keepalive 8;
}

log_format leastconn_lab
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr '
    'upstream_time=$upstream_response_time '
    'request_time=$request_time';

server {
    listen 127.0.0.1:8080;
    server_name lb.example.test;

    access_log /var/log/nginx/leastconn-lab.log leastconn_lab;

    location /api/ {
        proxy_pass http://demo_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_connect_timeout 3s;
        proxy_read_timeout 5s;
    }
}
```

**Không lồng thêm `http { ... }`** nếu file đang được include ở trong `http`. Backend và Nginx phải chạy trên cùng network namespace với ví dụ loopback này; trong Docker Compose, dùng tên service/port nội bộ thay vì giả định `127.0.0.1` trỏ được từ container Nginx đến container backend.

Kiểm tra:

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ reload khi hợp lệ:

```bash
sudo systemctl reload nginx
```

Nếu máy dùng cơ chế khởi động khác, reload theo cách đang vận hành Nginx. `nginx -T` có thể in thông tin cấu hình nhạy cảm; không công bố đầu ra ngoài phạm vi phù hợp.

### Bước 3 — Gửi request và xem backend trả lời

```bash
curl -sS -H 'Host: lb.example.test' \
  http://127.0.0.1:8080/api/work
```

Lặp lại lệnh vài lần có thể cho kết quả luân phiên hoặc không luân phiên, vì active count thay đổi theo thời gian. **Gửi tuần tự từng request và chờ hoàn tất trước khi gửi tiếp không phải phép thử tốt cho `least_conn`**: ở mỗi lượt cả hai backend có thể lại về 0 active và quyết định hòa sẽ khiến kết quả giống round robin.

Muốn quan sát thuật toán có ý nghĩa, cần **nhiều request cùng lúc hoặc đến liên tục trước khi response trước đó hoàn tất**.

## 17. Tạo tải đến liên tục và so sánh phân phối

Tạo file `load-client.js` trong thư mục lab. Script dưới đây dùng module HTTP có sẵn của Node.js, gửi **80 request**, cách nhau khoảng **50 ms**, nên vẫn có nhiều request đang bay cùng lúc.

```javascript
const http = require("node:http");

const total = 80;
const gapMs = 50;
const counts = {};
const latencies = [];
let started = 0;
let finished = 0;
let failed = 0;

function reportIfDone() {
  if (finished !== total) return;
  const meanMs = latencies.reduce((a, b) => a + b, 0) /
                 (latencies.length || 1);
  console.log("Backend counts:", counts);
  console.log("Completed:", total - failed,
              "Errors:", failed,
              "Mean client time (ms):", meanMs.toFixed(1));
}

function oneRequest(id) {
  const begin = Date.now();

  const req = http.get({
    hostname: "127.0.0.1",
    port: 8080,
    path: "/api/work",
    headers: {
      Host: "lb.example.test",
      Connection: "close"
    }
  }, (res) => {
    let body = "";
    res.setEncoding("utf8");
    res.on("data", (chunk) => { body += chunk; });
    res.on("end", () => {
      const ms = Date.now() - begin;
      latencies.push(ms);

      try {
        const data = JSON.parse(body);
        const name = data.backend || "unknown";
        counts[name] = (counts[name] || 0) + 1;
        if (res.statusCode !== 200) failed += 1;
        console.log("#" + id + ": " + name + " " + ms + " ms");
      } catch (e) {
        failed += 1;
        console.log("#" + id + ": invalid response (" +
                    res.statusCode + ")");
      }

      finished += 1;
      reportIfDone();
    });
  });

  req.on("error", (err) => {
    failed += 1;
    finished += 1;
    console.log("#" + id + ": " + err.message);
    reportIfDone();
  });
}

const timer = setInterval(() => {
  started += 1;
  oneRequest(started);

  if (started >= total) {
    clearInterval(timer);
  }
}, gapMs);
```

Chạy:

```bash
node load-client.js
```

Khi chạy `least_conn` với hai backend nhanh/chậm, người học có thể thấy nhóm `fast` nhận **nhiều lượt request hơn** khi nhóm `slow` vẫn có nhiều request đang xử lý. Tuy nhiên **không áp một tỷ lệ cứng**: kết quả phụ thuộc khoảng cách arrival, thời gian backend, scheduling, số worker, connection pool và các yếu tố hệ thống.

### Đối chứng với round robin

Trong `upstream demo_pool`, bỏ hoặc chú thích dòng `least_conn;`:

```nginx
upstream demo_pool {
    zone demo_pool_zone 64k;

    # Không có least_conn => round robin mặc định.
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;

    keepalive 8;
}
```

Kiểm tra/reload, sau đó chạy lại `node load-client.js`.

Với round robin và backend đều khả dụng, số request phân phối thường gần cân bằng hơn, nhưng **số active connections tại backend slow** có thể lớn hơn do nó giữ request lâu. Đây là sự đối chiếu quan trọng: **số lượt request ≠ số request đang xử lý**.

Một lượt đo không đủ để kết luận độ ổn định. Nên lặp phép thử, ghi số lượng request thành công, latency, số request dở dang, CPU và error log. Giữ cùng môi trường, cùng số worker và cùng backend delay giữa các lượt.

### Mẫu bảng ghi kết quả

| Phép thử | Số request vào A | Số request vào B | Max active A | Max active B | Mean/P95 latency |
| --- | ---: | ---: | ---: | ---: | --- |
| Round robin | đo thực tế | đo thực tế | đo thực tế | đo thực tế | đo thực tế |
| `least_conn` | đo thực tế | đo thực tế | đo thực tế | đo thực tế | đo thực tế |
| `least_conn` + weights | đo thực tế | đo thực tế | đo thực tế | đo thực tế | đo thực tế |

Không điền các con số giả làm kết quả đo. Script đang minh họa số request và mean client latency; để ghi `Max active` hoặc P95, cần mở rộng backend/client hoặc thu số liệu từ monitoring.

## 18. Đọc log Nginx đúng cách

Một log format phù hợp:

```nginx
log_format lb_diagnostic
    '$remote_addr "$request" '
    'status=$status upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';
```

Các biến thường dùng:

| Biến | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| `$upstream_addr` | Backend endpoint đã được liên hệ | Khi retry có thể chứa nhiều địa chỉ |
| `$upstream_status` | Status HTTP được nhận từ upstream | Có thể chứa nhiều status nếu có retry |
| `$upstream_connect_time` | Thời gian kết nối tới upstream | Không tự đo CPU backend |
| `$upstream_response_time` | Thời gian Nginx trao đổi/nhận response upstream | Không đồng nghĩa toàn bộ thời gian client tải về |
| `$request_time` | Thời gian request ở Nginx từ đầu đến cuối theo cách module đo | Có thể lớn hơn upstream time khi client chậm |
| `$status` | Status gửi về client | Không khẳng định backend khỏe chỉ vì là 200 |

Ví dụ log:

```text
192.0.2.10 "GET /api/work HTTP/1.1" status=200 upstream_addr="127.0.0.1:9002" upstream_status="200" upstream_connect_time="0.001" upstream_response_time="1.502" request_time=1.504
```

Có thể suy ra request đã được gửi đến backend cổng `9002` và backend cần khoảng 1,5 giây để trả response trong phép đo đó. **Không suy ra chỉ từ một dòng log rằng `least_conn` hoạt động đúng hay sai**, vì thuật toán dựa trên trạng thái active của **tất cả backend tại thời điểm quyết định**.

### Access log không chứa sẵn số active connections của từng backend

Các biến `$upstream_addr` và `$upstream_response_time` cho phép **đếm phân phối và quan sát latency**. Nhưng một dòng access log thông thường không phải snapshot toàn bộ bộ đếm active upstream của Nginx.

Muốn xác minh deeper:

- Cho backend lab ghi số active ngay khi mỗi request bắt đầu/kết thúc.
- Sử dụng hệ thống metrics theo backend, active requests, queue và latency.
- Theo dõi upstream health, lỗi, timeout và số kết nối TCP.
- Nếu sản phẩm/bản triển khai hỗ trợ API thống kê chi tiết upstream, dùng theo tài liệu của phiên bản đó; không giả định mọi bản Nginx OSS đều có các biến/API như NGINX Plus.

Có thể dùng `stub_status` cho một số số liệu trạng thái chung của Nginx (nếu module khả dụng), nhưng **nó không tự cung cấp đầy đủ active connections riêng cho từng peer upstream**.

## 19. Phân biệt `least_conn` với các thuật toán và giới hạn khác

| Cơ chế | Câu hỏi trả lời | Khác biệt với `least_conn` |
| --- | --- | --- |
| Round robin | Backend nào tới lượt? | Không trực tiếp cân theo active connections |
| Weighted round robin | Chia lượt theo trọng số? | Chủ yếu tính lượt phân phối, không trực tiếp phản ánh request còn mở |
| `least_conn` | Backend nào ít active connection **tương đối theo weight**? | Là chủ đề chính |
| `ip_hash` | Làm sao một IP có xu hướng đi cùng backend? | Chú trọng tính ổn định theo IP, không chọn theo active |
| `hash` | Chọn backend từ một key tùy định nghĩa? | Chú trọng phân phối theo key |
| `random two least_conn` | Chọn hai ứng viên ngẫu nhiên rồi so sánh độ bận | Không xét toàn bộ nhóm theo đúng cách `least_conn` |
| `limit_req` | Một key được gửi bao nhiêu request theo thời gian? | Rate limiting cho request, không chọn upstream |
| `limit_conn` | Giới hạn kết nối/request đồng thời theo key? | Chính sách giới hạn, không quyết định backend nào |
| `max_conns` | Giới hạn active connections tới một backend? | Là ngưỡng per-server, không phải thuật toán lựa chọn |
| Timeout / failover | Khi nào bỏ một peer chậm/lỗi? | Bổ trợ kiểm soát lỗi, không thay thế balancing |

`least_time` (chọn dựa trên yếu tố thời gian phản hồi và số active) là một khả năng có ở một số sản phẩm/phiên bản NGINX Plus; không nên giả định bản Nginx open-source đang cài có directive đó. Nếu latency là tín hiệu quan trọng hơn connection count, cần đối chiếu sản phẩm, phiên bản và mô hình hệ thống.

## 20. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Hai backend vẫn nhận gần 50/50 request | Các request quá ngắn; mỗi lần chọn hai bên đều 0 active | Dùng tải có concurrency và backend delay khác nhau |
| Một backend nhận nhiều request nhưng active ít | Backend xử lý nhanh, hoàn tất trước lượt kế | Đây có thể là hành vi `least_conn` mong muốn |
| Backend trả lỗi nhanh vẫn được chọn | Active count thấp nhưng backend không khỏe | Error log, passive health settings, timeout, kiểm tra ứng dụng |
| Nginx báo `502 Bad Gateway` | Không kết nối được peer, peer trả header lỗi hoặc không có peer khả dụng | `error_log`, `$upstream_addr`, thử kết nối backend trực tiếp |
| Nginx báo `504 Gateway Timeout` | Upstream chậm, quá connect/read timeout | Kiểm tra `proxy_connect_timeout`/`proxy_read_timeout` và backend latency |
| Thiết lập `keepalive 16` nhưng vẫn thấy nhiều TCP socket | `keepalive` không giới hạn tổng active sockets | Phân biệt idle pool với active/request count |
| Dùng `max_conns=50` nhưng đếm thấy nhiều socket hơn | Idle keepalive và điều kiện worker/zone | Đọc tài liệu active/idle, chia sẻ trạng thái |
| Worker khác nhau phân phối không giống nhau | Upstream state chưa shared hoặc worker thấy tải khác | Xem `zone`, số worker, dữ liệu metrics |
| WebSocket dồn vào một peer | Tải khởi đầu lệch, connection rất dài hoặc session routing khác | Kiểm tra `least_conn`, trạng thái live socket, sticky behavior |
| Thay `weight` nhưng không đúng tỷ lệ lượt mong đợi | `least_conn` cân active tương đối, không hứa tỷ lệ request cứng | Đo active/weight và phân phối dài hạn |
| Backend sau Docker không kết nối được | Dùng `127.0.0.1` bên trong container Nginx | Dùng DNS service trên mạng container đúng |
| Lab thấy kết quả khác giữa các lần | Nhiều request đến sát nhau, timer, CPU scheduler, pool, số worker | Chạy lại phép thử có kiểm soát và thu log |
| Ứng dụng mất phiên đăng nhập | Session state cục bộ từng backend; request không sticky | Lưu session dùng chung hoặc cơ chế affinity thích hợp |

### Cẩn trọng trạng thái phiên (session affinity)

`least_conn` không bảo đảm một người dùng sẽ luôn được gửi tới cùng backend. Nếu session chỉ lưu trong RAM của một instance, người dùng có thể bị lỗi khi request tiếp theo được chọn sang backend khác.

Giải pháp thông thường là **lưu state/session vào kho dùng chung**, hoặc áp dụng cơ chế affinity phù hợp với kiến trúc. Đừng kỳ vọng `least_conn` tự tạo sticky sessions.

## 21. Chiến lược lựa chọn thuật toán trong hệ thống thật

Có thể dùng các câu hỏi sau để đưa ra quyết định:

1. **Có phải mọi backend tương đương?** Nếu không, cần đo năng lực và cân nhắc `weight` hoặc chia pool.
2. **Request có thời gian xử lý rất khác nhau?** Nếu có và active connection là tín hiệu phù hợp, thử `least_conn`.
3. **Kết nối sống lâu chiếm tỷ lệ lớn?** SSE/WebSocket có thể ảnh hưởng nặng tới số active; cần xem mỗi connection có tiêu thụ tài nguyên tương tự nhau không.
4. **Backend có lỗi nhanh hoặc queue nội bộ?** Phải có health check, timeout, error rate và metrics; active thấp không đủ.
5. **Có nhiều worker hoặc nhiều Nginx replica?** Hiểu phạm vi state của `zone` và từng instance.
6. **Client có tải chậm?** Kiểm tra `proxy_buffering` vì nó có thể thay đổi thời gian giữ upstream connection.
7. **Có ràng buộc session hoặc cache locality?** Least connections có thể đổi peer giữa các request; không phải chiến lược affinity.
8. **Có SLO latency và năng lực đo?** So sánh round robin với least_conn bằng P50/P95/P99, error rate, CPU, queue length và active connections.

Nên tiến hành thay đổi theo cách có thể quay lại: giữ một cấu hình đối chứng, thử trên môi trường test hoặc một nhóm nhỏ traffic, quan sát lỗi/latency/tải backend trước khi mở rộng.

## 22. Bài tập và đáp án gợi ý

**Bài 1 — Chọn server.** A có 7 active connections, B có 3; cả hai `weight=1` và khả dụng. `least_conn` sẽ ưu tiên ai?

*Gợi ý:* B có ít active connections hơn nên là ứng viên được ưu tiên.

**Bài 2 — Trọng số.** A có 6 active, `weight=3`; B có 3 active, `weight=1`. Không xét trạng thái lỗi, peer nào có mức bận tương đối nhỏ hơn?

*Gợi ý:* A: 6/3 = 2; B: 3/1 = 3, nên A có mức bận tương đối thấp hơn.

**Bài 3 — Kết nối giữ sống.** A có 4 active connections và 20 idle keepalive sockets. B có 6 active và 2 idle. Có nên cộng tất cả socket rồi chọn B không?

*Gợi ý:* Không. `least_conn` cân active upstream connections theo cơ chế của nó; idle sockets không phải 20 request đang chạy.

**Bài 4 — Thời gian phản hồi.** Với round robin, mỗi server nhận 10 req/s. A xử lý mỗi request 0,1 s, B xử lý 1,5 s. Số công việc trung bình đang xử lý xấp xỉ bao nhiêu?

*Gợi ý:* A ≈ 1, B ≈ 15 nếu đạt trạng thái ổn định và các giả định đơn giản được đáp ứng.

**Bài 5 — Thử nghiệm.** Vì sao gửi 20 lệnh `curl` tuần tự rồi đếm backend không đủ để phân biệt round robin và least_conn?

*Gợi ý:* Sau mỗi response cả hai server có thể trở lại 0 active; nhiều lượt là trường hợp hòa. Cần gửi request đồng thời hoặc liên tục.

**Bài 6 — SSE.** Backend A đang có 100 SSE streams sống lâu nhưng CPU rất thấp; backend B có 10 request nén dữ liệu dùng CPU cao. `least_conn` có chắc ưu tiên đúng backend rảnh CPU hơn không?

*Gợi ý:* Không. Nó quan sát kết nối active, không đo CPU và chi phí xử lý mỗi request.

**Bài 7 — Buffering.** Một backend trả tệp lớn rất nhanh nhưng client tải chậm. Tại sao `proxy_buffering on` có thể khiến backend không giữ kết nối lâu như `off`?

*Gợi ý:* Nginx có thể nhận response vào buffer/temp file sớm, sau đó tiếp tục gửi cho client; upstream connection có thể được giải phóng trước.

**Bài 8 — Nhiều worker.** Vì sao có thể dùng `zone api_pool_zone 64k;` trong upstream?

*Gợi ý:* Dùng shared memory cho trạng thái upstream giữa worker thuộc cùng Nginx instance; không làm Nginx trên nhiều máy tự đồng bộ.

**Bài 9 — Lỗi nhanh.** Một backend lỗi trả HTTP 500 trong 5 ms. Vì sao ít active connections chưa chứng minh backend khỏe?

*Gợi ý:* Request lỗi đóng rất nhanh nên active count có thể thấp. Cần xem failure handling, retry, error rate và health của ứng dụng.

**Bài 10 — Giới hạn kết nối.** `max_conns=50` có đồng nghĩa `keepalive 50` không?

*Gợi ý:* Không. `max_conns` liên quan active connection cap của peer; `keepalive` là số idle upstream connection cached theo worker.

**Bài 11 — Session.** `least_conn` có bảo đảm request lần sau của cùng user về cùng một backend không?

*Gợi ý:* Không. Cần lưu session dùng chung hoặc cơ chế affinity phù hợp.

**Bài 12 — Nghiệm thu.** Dùng hai số liệu nào là không đủ để khẳng định `least_conn` cải thiện hệ thống production?

*Gợi ý:* Chỉ nhìn số request mỗi backend hoặc thời gian trung bình. Cần thêm percentile latency, error rate, CPU/DB queue, active connections, backend availability và kết quả quan sát theo thời gian.

## 23. Checklist triển khai

- [ ] Xác nhận các backend cùng phục vụ hợp đồng API; hiểu ràng buộc state/session.
- [ ] Đặt `least_conn;` đúng ngữ cảnh `upstream` và trước các khai báo `server`.
- [ ] Khai báo `weight` theo năng lực thực tế nếu backend không tương đương.
- [ ] Xem xét `zone` khi có nhiều worker; hiểu phạm vi chỉ trong cùng Nginx instance.
- [ ] Kiểm tra `keepalive`, HTTP/1.1 và `Connection`; phân biệt idle với active.
- [ ] Đặt timeout, passive failure handling, retry an toàn cho API; không retry POST mù quáng.
- [ ] Nếu dùng `max_conns`, kiểm tra version và đừng nhầm với idle sockets.
- [ ] Xem tỷ lệ request ngắn/dài, SSE, WebSocket, gRPC và ảnh hưởng của `proxy_buffering`.
- [ ] Ghi `$upstream_addr`, `$upstream_response_time`, `$upstream_status`, `$request_time`.
- [ ] Đo active/concurrent requests tại backend, CPU, queue, error rate và P95/P99.
- [ ] Đối chứng với round robin bằng cùng mức concurrency/workload, không chỉ `curl` tuần tự.
- [ ] Xác minh cấu hình bằng `nginx -t` trước khi reload; thử failover có kiểm soát.
- [ ] Chọn phương án xử lý session affinity hoặc shared session store nếu ứng dụng cần.
- [ ] Với Docker/Kubernetes, kiểm tra DNS, port, network và sự thay đổi địa chỉ backend.
- [ ] Quan sát dài hạn và chuẩn bị rollback nếu lỗi hoặc latency tăng.

## 24. Kết luận

`least_conn` của Nginx chọn upstream dựa trên **số kết nối đang hoạt động có tính đến trọng số**, không phải dựa trên tổng request đã phục vụ hay số socket nhàn rỗi. Khi backend giữ các request trong những khoảng thời gian rất khác nhau, phương pháp này có thể phân phối tải hợp lý hơn so với chỉ luân phiên lượt request.

Điểm mạnh của `least_conn` cũng chính là giới hạn của nó: kết nối active là **tín hiệu gián tiếp** của tải. Nó không đo CPU, độ phức tạp nghiệp vụ, queue database hoặc tốc độ xử lý tương lai. Đặc biệt với SSE, WebSocket, buffering và backend trả lỗi nhanh, mối liên hệ giữa active connections và “backend khỏe hơn” có thể không còn đơn giản.

Một triển khai tốt cần phối hợp **thuật toán cân bằng tải**, **shared upstream state**, **timeout/failure handling**, **keepalive**, **quan sát per-backend** và **thử nghiệm đối chứng có concurrency**. Chỉ khi đó ta mới biết `least_conn` có cải thiện độ trễ, độ tin cậy và mức sử dụng tài nguyên của hệ thống thực tế hay không.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_upstream_module: least_conn](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#least_conn): thuật toán chọn server có ít active connections và xét trọng số.
- [NGINX — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone): shared memory cho nhóm upstream.
- [NGINX — ngx_http_upstream_module: server](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server): `weight`, `max_conns`, `max_fails` và `fail_timeout`.
- [NGINX — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive): cached idle upstream connections.
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): lỗi/retry của upstream HTTP.
- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): response buffering và thời gian giữ upstream connection.
- [NGINX — Using nginx as HTTP load balancer](https://nginx.org/en/docs/http/load_balancing.html): tổng quan các phương pháp cân bằng tải.
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): kết nối Upgrade/tunnel trong môi trường reverse proxy.
