# Bật hoặc tắt proxy_request_buffering khi tải dữ liệu lên upstream

## 1. Vì sao upload qua reverse proxy cần một quyết định riêng?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành như web server và reverse proxy phía trước các backend, với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Một quyết định quan trọng ở đường đi **client → Nginx → upstream** là Nginx có nên **đọc và lưu toàn bộ phần thân request trước khi chuyển sang backend** hay không.

Giả sử client tải một tệp 500 MiB lên:

~~~http
POST /api/uploads HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 524288000

... 500 MiB dữ liệu nhị phân ...
~~~

Đối với cùng một request:

- Với **proxy_request_buffering on**, Nginx thường nhận đủ request body từ client rồi mới bắt đầu gửi body đó đến upstream. Dữ liệu có thể nằm trong bộ nhớ và/hoặc tệp tạm.
- Với **proxy_request_buffering off**, Nginx cố gắng chuyển tiếp request body tới upstream ngay trong lúc dữ liệu tiếp tục được client gửi tới; không yêu cầu nhận toàn bộ body trước khi truyền.

Hai cách đều có thể trả cùng một HTTP response, nhưng có khác biệt lớn về **độ trễ bắt đầu xử lý ở backend, khả năng phát lại request khi upstream lỗi, ổ đĩa tạm, thời gian giữ kết nối và tác động của client tải chậm**.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả chính xác tác dụng, ngữ cảnh và giá trị mặc định của **proxy_request_buffering**.
2. Phân biệt **request-body buffering** với **response buffering** qua **proxy_buffering**.
3. Chọn **on** hoặc **off** phù hợp cho upload file, API JSON, truyền dữ liệu theo luồng và backend xử lý đồng thời khi nhận.
4. Giải thích tác động đến bộ nhớ, tệp tạm, backpressure, timeout và khả năng retry khi backend lỗi.
5. Nhận diện ngoại lệ khi client dùng **Transfer-Encoding: chunked** và phiên bản HTTP của kết nối proxy.
6. Kiểm thử, quan sát và chẩn đoán sự cố upload bằng curl, access/error log và các biến Nginx.

## 2. proxy_request_buffering là gì?

Chỉ thị thuộc HTTP proxy module, có dạng:

~~~nginx
proxy_request_buffering on;
proxy_request_buffering off;
~~~

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Tên | **proxy_request_buffering** |
| Chức năng | Quyết định Nginx có đọc/buffer request body trước khi gửi cho HTTP upstream hay truyền dần khi nhận được |
| Giá trị | **on** hoặc **off** |
| Mặc định | **on** |
| Ngữ cảnh | **http**, **server**, **location** |
| Áp dụng | Request được chuyển tiếp bởi **proxy_pass** trong HTTP proxy module |
| Không quyết định | Việc buffer **response** từ backend, số lượng backend, phương thức xác thực, hay khả năng backend tự đọc request body theo luồng |

Ví dụ khai báo ở cấp server:

~~~nginx
http {
    server {
        listen 8080;
        server_name upload.example.test;

        # Các location kế thừa giá trị này nếu không ghi đè.
        proxy_request_buffering on;

        location /api/uploads/ {
            # Đổi riêng cho endpoint upload streaming.
            proxy_request_buffering off;
            proxy_pass http://127.0.0.1:3000;
        }

        location /api/ {
            # Kế thừa on.
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Chỉ thị điều khiển **phía yêu cầu**: dữ liệu từ client vào Nginx rồi đi tới backend. Nó không tự làm cho ứng dụng backend xử lý từng chunk; ứng dụng hoặc framework có thể tự buffer body sau khi nhận.

**Không đồng nghĩa với:**

- **client_max_body_size**: giới hạn kích thước request body.
- **client_body_buffer_size**: kích thước buffer trong bộ nhớ dùng khi nhận body.
- **proxy_buffering**: buffering **response** từ upstream về client.
- **proxy_pass_request_body off**: không gửi request body tới upstream, khác hoàn toàn với streaming.
- **proxy_next_upstream**: điều kiện chuyển sang upstream khác sau lỗi, không phải công tắc buffering.

## 3. Luồng dữ liệu với on và off

~~~mermaid
flowchart TB
    subgraph ON["proxy_request_buffering on"]
        direction LR
        C1["Client<br/>gửi toàn bộ body"] --> N1["Nginx<br/>nhận, buffer RAM / tệp tạm"]
        N1 --> U1["Upstream<br/>nhận body sau khi Nginx đã đọc đủ"]
    end
    subgraph OFF["proxy_request_buffering off"]
        direction LR
        C2["Client<br/>gửi từng phần body"] --> N2["Nginx<br/>truyền dần, có backpressure"]
        N2 --> U2["Upstream<br/>có thể nhận trong lúc client vẫn upload"]
    end
~~~

Đây là mô hình khái niệm, không mô tả chính xác kích thước mọi buffer hoặc từng gói TCP. Cả hai chế độ vẫn có buffer mạng và bộ nhớ ở các tầng, và ứng dụng downstream có thể buffer độc lập.

### 3.1. Khi bật on

~~~text
Thời điểm                Client            Nginx               Backend
t0                       Bắt đầu POST      Đọc header/body     Chưa nhận body
t1                       Gửi phần 1        Buffer phần 1       Chưa nhận body
t2                       Gửi phần 2        Buffer phần 2       Chưa nhận body
t3                       Gửi phần cuối     Đã nhận đủ body     Chuẩn bị nhận
t4                       Đã gửi xong       Gửi body upstream   Nhận dữ liệu
t5                       Chờ response      Chuyển response     Trả response
~~~

Nginx có thể giữ dữ liệu body trong bộ nhớ hoặc ghi ra tệp tạm khi body lớn hơn buffer phù hợp. Vì vậy **on** thường tách tốc độ upload của client khỏi tốc độ đọc request body của upstream: backend chỉ tham gia truyền phần thân khi Nginx đã nhận đủ body.

Khi client rất chậm, backend không phải giữ kết nối đang chờ từng byte body từ client trong toàn bộ thời gian upload. Đổi lại, Nginx phải tiếp nhận và có thể lưu nhiều dữ liệu đồng thời, tạo áp lực lên vùng temp.

### 3.2. Khi tắt off

~~~text
Thời điểm                Client            Nginx               Backend
t0                       Bắt đầu POST      Mở đường proxy      Có thể bắt đầu xử lý
t1                       Gửi phần 1        Chuyển phần 1       Nhận phần 1
t2                       Gửi phần 2        Chuyển phần 2       Nhận phần 2
t3                       Gửi phần cuối     Chuyển phần cuối    Nhận phần cuối
t4                       Chờ response      Chuyển response     Trả response
~~~

Ở chế độ **off**, dữ liệu có thể được chuyển tiếp ngay khi nhận; tiến trình backend có cơ hội bắt đầu đọc body trước khi client upload xong.

Nhưng **off không bảo đảm từng byte lập tức xuất hiện ở backend**: buffer của Nginx, TCP, TLS, HTTP framing, hệ điều hành, proxy khác và thư viện HTTP của backend đều có thể làm thay đổi cách dữ liệu được gom hoặc thời điểm được đọc. Không đánh đồng chỉ thị này với khả năng streaming đầu-cuối đã được chứng minh.

### 3.3. Backpressure là gì?

**Backpressure** xảy ra khi phía nhận không tiêu thụ nhanh bằng phía gửi. Ví dụ, backend ghi dữ liệu xuống một đĩa chậm và đọc request body chậm. Với **off**, Nginx có thể không gửi tiếp được tới upstream; các buffer lấp đầy, khiến tốc độ Nginx đọc từ client bị giảm theo.

Điều này thường là hành vi điều tiết dòng dữ liệu tự nhiên, không nhất thiết là lỗi. Nhưng nó kéo dài thời gian giữ kết nối trên Nginx và backend. Với **on**, Nginx có thể tiếp tục nhận body từ client bằng buffer riêng trong khi backend chưa đọc; áp lực được dịch sang **bộ nhớ/tệp tạm tại proxy**.

## 4. Bật proxy_request_buffering on

### 4.1. Ví dụ cấu hình upload thông thường

~~~nginx
http {
    upstream upload_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name upload.example.test;

        client_max_body_size 600m;
        client_body_buffer_size 128k;

        location /api/uploads/ {
            proxy_request_buffering on;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://upload_api;
        }
    }
}
~~~

Trong ví dụ:

- **client_max_body_size 600m** cho phép body lớn đến giới hạn cấu hình; tệp 500 MiB trong ví dụ có thể đi qua nếu không vướng giới hạn khác.
- **client_body_buffer_size 128k** quyết định kích thước buffer khi nhận body. Nó không có nghĩa request tối đa 128 KiB: phần vượt quá có thể được Nginx ghi ra tệp tạm.
- **proxy_request_buffering on** yêu cầu buffer body trước khi chuyển tiếp tới backend.
- **proxy_pass http://upload_api;** không có URI thay thế, nên trong trường hợp thông thường backend nhận nguyên path **/api/uploads/**.

Một điểm cần nhớ: Nginx **không phải công cụ kiểm định loại tệp hoặc quét virus chỉ nhờ bật on**. Nó chỉ nhận và buffer body theo cơ chế của HTTP proxy; các kiểm tra nội dung phải được triển khai bằng ứng dụng hoặc thành phần chuyên dụng.

### 4.2. Khi nào on thường hữu ích?

**On** là lựa chọn phù hợp với nhiều API thông thường và những backend cần tránh giữ kết nối upload của client quá lâu. Các lợi ích có thể gồm:

- Giảm việc backend bị tác động trực tiếp bởi client có uplink chậm hoặc không ổn định.
- Cho phép Nginx nhận body đầy đủ trước khi gửi tới upstream; điều này có thể giúp việc chuyển request sang backend dự phòng khả thi hơn trong những điều kiện retry cho phép.
- Hỗ trợ backend chủ yếu mong đợi request body hoàn chỉnh, không có nhu cầu bắt đầu xử lý trước khi upload xong.
- Tách biệt tương đối thời gian nhận body ở client và thời gian gửi đến backend.

Đổi lại là khả năng tạo **I/O tệp tạm** và yêu cầu tính toán dung lượng khi nhiều upload lớn xảy ra đồng thời. Với các workload upload lớn, đó thường là trade-off quan trọng hơn việc nhìn vào mỗi thông số CPU.

### 4.3. Tệp tạm và quyền truy cập

Nginx có thể dùng thư mục tạm của client request body khi buffer không thể nằm hết trong bộ nhớ:

~~~nginx
http {
    client_body_temp_path /var/lib/nginx/client-body-temp 1 2;

    server {
        listen 8080;
        client_body_buffer_size 128k;
        client_max_body_size 600m;

        location /api/uploads/ {
            proxy_request_buffering on;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Đường dẫn **/var/lib/nginx/client-body-temp** chỉ là ví dụ và phải phù hợp với bản cài/volume. Nginx worker cần quyền sử dụng thư mục; hệ điều hành, container hoặc sandbox có thể còn giới hạn quyền ghi. Kích thước cần dự tính theo số lượng upload đồng thời, kích thước body, chiến lược lưu và tốc độ tiêu thụ.

Khi Nginx cảnh báo dữ liệu request body được buffer vào tệp tạm, đó **không mặc nhiên là lỗi 5xx**. Nhưng nếu thư mục không ghi được, ổ đĩa đầy hoặc hệ thống tệp quá chậm, upload có thể thất bại hoặc giảm hiệu năng đáng kể.

**client_body_temp_path** quản lý phần body từ client, khác với vùng cache response hoặc tệp tạm cho response upstream.

## 5. Tắt proxy_request_buffering off

### 5.1. Ví dụ endpoint upload streaming

~~~nginx
http {
    upstream ingest_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name ingest.example.test;

        client_max_body_size 2g;

        location /api/ingest/ {
            proxy_request_buffering off;

            # Chọn rõ HTTP/1.1 cho chặng Nginx -> upstream.
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://ingest_api;
        }
    }
}
~~~

Nếu backend hỗ trợ đọc dòng dữ liệu từ request body ngay khi nó tới, cấu hình này giúp upstream **nhận được dữ liệu sớm hơn**, thay vì phải đợi Nginx đọc đủ body. Nó phù hợp với một số đường ingest, streaming upload hoặc xử lý có thể thực hiện tăng dần.

Không nên bật **off** trên mọi location mà không đo đạc. Nếu backend giữ một connection/task/thread cho mỗi upload, hàng nghìn client tải chậm có thể chiếm nhiều tài nguyên backend hơn so với khi Nginx chủ động buffer.

### 5.2. Tác động đến retry và failover

Một giới hạn quan trọng: **sau khi Nginx bắt đầu gửi request body lên một upstream, nó không thể tùy ý chuyển chính request đó sang server upstream khác** khi chế độ request buffering tắt.

Ví dụ có hai backend:

~~~nginx
http {
    upstream ingest_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /upload/ {
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_pass http://ingest_pool;
        }
    }
}
~~~

Nếu backend 3001 nhận được 200 MiB đầu tiên của một request 500 MiB rồi ngắt kết nối, Nginx **không thể giả định** rằng nó có đủ bản sao body để bắt đầu lại trên 3002. Request có thể kết thúc lỗi dù pool có một backend khác khỏe.

Ngược lại, với **on**, Nginx có thể còn giữ body đã đọc đầy đủ; điều đó hỗ trợ khả năng retry **trong những điều kiện cho phép**, nhưng **không bảo đảm retry luôn thực hiện**. Quyết định còn phụ thuộc trạng thái response, loại lỗi, **proxy_next_upstream**, phương thức HTTP và khả năng phát lại một thao tác ghi mà không tạo hiệu ứng phụ.

**POST/PATCH không mặc nhiên an toàn để phát lại:** backend thứ nhất có thể đã lưu một phần hoặc toàn bộ dữ liệu trước khi kết nối lỗi. Retry cùng request có thể tạo bản ghi trùng, ghi đè hoặc giao dịch lặp. Đối với thao tác không idempotent, nên cân nhắc **idempotency key**, upload session/resumable upload và cơ chế xác nhận trạng thái ở ứng dụng.

### 5.3. Backend cần hỗ trợ streaming thực sự

Nginx tắt buffering không ép framework ứng dụng phát dữ liệu tới handler ngay lập tức. Chẳng hạn một middleware nhận file có thể tự đọc toàn bộ body vào bộ nhớ/đĩa trước khi controller được chạy. Khi đó, độ trễ end-to-end có thể vẫn gần như cũ.

Một luồng end-to-end đúng nghĩa thường đòi hỏi:

1. Client gửi body tăng dần, không chờ hoàn thành toàn bộ file mới bắt đầu upload.
2. Nginx chuyển tiếp sớm với **proxy_request_buffering off**, không gặp trường hợp bất khả thi do HTTP framing/phiên bản upstream.
3. Thư viện HTTP và middleware của backend hỗ trợ xử lý dữ liệu tăng dần.
4. Backend có chính sách backpressure, giới hạn kích thước và dọn dẹp dữ liệu nếu client ngắt giữa chừng.

Đánh giá bằng **thời điểm backend nhận chunk đầu tiên**, không chỉ bằng thời gian phản hồi tổng thể.

## 6. Ngoại lệ: request dùng Transfer-Encoding: chunked

HTTP/1.1 cho phép request body được truyền bằng **Transfer-Encoding: chunked**, khi client gửi từng phần được đóng khung mà không cần biết trước tổng kích thước body.

~~~http
POST /api/ingest HTTP/1.1
Host: ingest.example.test
Transfer-Encoding: chunked

5
hello
6
 world
0

~~~

Đây là ví dụ khái niệm về framing chunked; trong giao thức thật, các dòng và ranh giới chunk sử dụng CRLF phù hợp. **Chunked** không có nghĩa là gRPC, WebSocket hoặc một loại response streaming.

Điểm cần chú ý: với HTTP proxy module, **khi request gốc dùng chunked transfer encoding, Nginx có thể vẫn buffer body dù proxy_request_buffering off, trừ khi đã bật một phiên bản HTTP phù hợp cho kết nối proxy, chẳng hạn HTTP/1.1**.

Do đó, với endpoint cần hỗ trợ upload chunked và streaming, nên chỉ định rõ:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**proxy_http_version** điều khiển phiên bản HTTP ở **chặng Nginx → upstream**, không phải phiên bản HTTP của **client → Nginx**. Một client sử dụng HTTP/2 để kết nối tới Nginx không làm cho chặng upstream tự chuyển thành HTTP/2.

Một vài điều cần phân biệt:

- **Chunked transfer encoding** là cơ chế framing của HTTP/1.1. HTTP/2 sử dụng framing riêng, không mang nguyên header Transfer-Encoding: chunked trên kết nối HTTP/2.
- Khi Nginx proxy body, nó có thể xử lý và đóng khung lại dữ liệu; không hứa rằng các ranh giới chunk ban đầu sẽ được giữ nguyên trước backend.
- Một proxy, CDN hoặc ingress đứng trước có thể tự buffer request, khiến tắt buffering ở Nginx phía sau chưa đủ để đạt end-to-end streaming.
- Tình huống **proxy_pass** HTTP thông thường khác **grpc_pass** của gRPC; không mặc nhiên áp dụng toàn bộ chỉ thị của HTTP proxy module cho module gRPC.

Nếu cần xác minh hành vi với phiên bản Nginx cụ thể, phải thử trực tiếp một client gửi chunked với backend ghi nhận thời điểm nhận từng phần.

## 7. proxy_request_buffering khác proxy_buffering

Đây là hai chỉ thị được đặt tên gần giống nhưng điều khiển **hai chiều ngược nhau**:

~~~mermaid
flowchart LR
    C["Client"]
    N["Nginx"]
    U["Upstream"]
    C -->|"Request body:<br/>proxy_request_buffering"| N
    N -->|"Request forwarded"| U
    U -->|"Response:<br/>proxy_buffering"| N
    N -->|"Response delivered"| C
~~~

| Chỉ thị | Chiều dữ liệu | Khi on | Khi off |
| --- | --- | --- | --- |
| **proxy_request_buffering** | Client → Nginx → upstream | Nhận/buffer request body trước khi chuyển tiếp | Truyền request body tăng dần tới upstream |
| **proxy_buffering** | Upstream → Nginx → client | Nginx có thể đọc/buffer response từ upstream trước khi client tiêu thụ hết | Chuyển response tới client sớm hơn khi nhận từ upstream |

Cấu hình có thể điều chỉnh hai chiều độc lập:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_buffering on;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Trong ví dụ, Nginx **stream request body lên upstream** nhưng có thể **buffer response từ upstream** theo cơ chế HTTP proxy. Một endpoint trả response theo luồng, như **Server-Sent Events (SSE)**, có thể cần cân nhắc **proxy_buffering off** để phản hồi được truyền liên tục; điều đó không tự làm request upload streaming.

**WebSocket** là tình huống khác: sau khi HTTP Upgrade thành công, kết nối trở thành kênh giao tiếp được chuyển tiếp theo cơ chế riêng. Đừng dùng **proxy_request_buffering off** như thay thế cho cấu hình Upgrade/Connection và timeout của WebSocket.

## 8. Tác động lên độ trễ, RAM, đĩa và số kết nối

Không tồn tại một lựa chọn tối ưu cho mọi endpoint. Nên xem tác động theo đặc điểm luồng dữ liệu.

| Khía cạnh | **on** | **off** |
| --- | --- | --- |
| Thời điểm upstream bắt đầu nhận body | Sau khi Nginx nhận đủ body | Có thể trong lúc client còn upload |
| Upload từ client chậm | Nginx hấp thụ phần lớn độ trễ nhận body | Backend có thể giữ kết nối lâu theo tốc độ client |
| RAM/bộ nhớ Nginx | Dùng buffer để nhận body | Vẫn có buffer, nhưng không chủ động giữ toàn bộ body trước khi gửi |
| Tệp tạm Nginx | Có thể ghi body lớn ra tệp tạm | Thường giảm nhu cầu lưu toàn bộ body vì proxy ngay khi nhận, nhưng không bảo đảm không có bất kỳ buffering nào |
| Lưu lượng sang backend | Có thể nhanh và tập trung hơn sau khi body hoàn chỉnh | Đến sớm hơn nhưng bị ảnh hưởng tốc độ client/backpressure |
| Retry sang upstream khác | Có thể khả thi hơn nếu còn body và chính sách cho phép | Bị hạn chế sau khi đã bắt đầu chuyển body |
| Ứng dụng xử lý tăng dần | Bị trì hoãn bởi bước nhận đủ body ở proxy | Có cơ hội xử lý từng phần nếu backend thực sự hỗ trợ |
| Khi backend chậm | Nginx có thể buffer body ở phía client | Backpressure có thể lan ngược đến client |
| Vận hành | Cần dự toán temp disk | Cần dự toán thời gian giữ upstream connection và tài nguyên ứng dụng |

### 8.1. Ví dụ định lượng để hình dung

Giả sử client upload **500 MiB** với uplink thực tế **5 MiB/s**; việc gửi body từ client về lý thuyết cần khoảng:

\[
T_{\text{client upload}} \approx \frac{500\ \text{MiB}}{5\ \text{MiB/s}} = 100\ \text{s}
\]

Nếu backend có thể nhận dữ liệu qua mạng nội bộ **100 MiB/s**, thời gian truyền **500 MiB** từ Nginx tới backend về lý thuyết khoảng **5 giây**, chưa tính xử lý, TLS, tải hệ thống và những chi phí khác.

- Với **on**, backend có thể bắt đầu nhận body sau khoảng 100 giây, rồi hoàn tất truyền body trong vài giây tiếp theo.
- Với **off**, backend có thể nhận phần đầu ngay và dòng dữ liệu kéo dài theo tốc độ upload khoảng 100 giây, nếu nó hỗ trợ xử lý tăng dần và không bị giới hạn khác.

Đây **không phải phép đo thời gian đáp ứng thật**; nó chỉ cho thấy mô hình buffer thay đổi **khi nào backend được tham gia**. Thời gian mà client hoàn tất request còn phụ thuộc phương thức, xử lý backend và thời điểm response được gửi.

### 8.2. Nhiều upload đồng thời gây áp lực gì?

Với **on**, nhiều client upload lớn có thể dùng đồng thời các tệp tạm. Không nên đơn giản nhân kích thước tối đa với mọi connection rồi coi đó là lượng đĩa chắc chắn bị dùng; thực tế phụ thuộc tỉ lệ dữ liệu đang buffer, giới hạn kết nối và thời gian nhận. Nhưng đây là kịch bản dung lượng cần thiết kế.

Với **off**, nhiều client upload chậm có thể khiến nhiều backend connection hoạt động lâu. Nếu backend cấp tài nguyên theo connection/request, việc off không cân bằng giữa client chậm và backend. Phần lớn sự đánh đổi là **đưa gánh nặng từ temp disk/độ trễ ở Nginx sang khả năng xử lý luồng và connection ở backend**.

## 9. Retry, cân bằng tải và tính đúng đắn của thao tác upload

Nginx có thể định nghĩa một pool:

~~~nginx
http {
    upstream uploads_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/uploads/ {
            proxy_request_buffering on;
            proxy_pass http://uploads_pool;
        }
    }
}
~~~

Với **on**, body đã được đọc đủ tại Nginx trước khi gửi upstream; điều đó giúp Nginx **có khả năng** phát lại dữ liệu trên một kết nối tới server khác **nếu** các điều kiện retry cho phép.

Tuy nhiên, **proxy_next_upstream** chỉ cho phép thử backend khác trong những trường hợp và thời điểm nhất định. Các yêu cầu ghi như POST/PATCH có thể không được retry mặc định sau khi đã gửi request tới upstream, vì backend đầu tiên có thể đã thực hiện tác dụng phụ. Khi dùng một số tùy chọn cho retry request không idempotent, phải hiểu rủi ro xử lý trùng.

Ví dụ một quy tắc retry cho các lỗi kết nối/timeout (chỉ mang tính minh họa):

~~~nginx
location /api/uploads/ {
    proxy_request_buffering on;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;

    proxy_pass http://uploads_pool;
}
~~~

Đừng suy ra “hai server thì Nginx sẽ tự upload lại an toàn”. Nginx cũng không thể retry một cách thông thường nếu nó đã gửi response xuống client. Một backend có thể đã nhận và lưu toàn bộ file nhưng mất kết nối trước khi trả response; client hoặc gateway không có bằng chứng để biết thao tác đã commit hay chưa.

Thiết kế upload có độ tin cậy cao nên có:

1. **Upload ID / idempotency key** để backend phân biệt retry với upload mới.
2. **Upload nhiều phần / resumable protocol** (nếu cần) để tránh gửi lại toàn bộ dữ liệu lớn khi lỗi.
3. **Giới hạn tệp, checksum và xác minh kết quả** sau upload.
4. **Dọn dẹp các upload chưa hoàn tất**, kể cả trường hợp client ngắt hoặc backend đổi.
5. **Kiểm soát retry ở cả client, Nginx và backend**, tránh nhiều lớp tự retry khiến tải tăng đột biến.

Đây là vấn đề tính đúng đắn ứng dụng, không thể giải quyết chỉ bằng một công tắc buffering.

## 10. Giới hạn dung lượng và timeout vẫn phải hoạt động

Tắt request buffering không đồng nghĩa tắt mọi giới hạn Nginx.

### 10.1. client_max_body_size

~~~nginx
server {
    listen 8080;
    client_max_body_size 1g;

    location /api/uploads/ {
        proxy_request_buffering off;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**client_max_body_size** giới hạn kích thước request body. Nếu biết **Content-Length** và nó lớn hơn giới hạn, Nginx có thể từ chối sớm bằng HTTP **413 Content Too Large**. Nếu không biết trước tổng kích thước (chẳng hạn upload chunked), Nginx vẫn có thể áp dụng giới hạn trong quá trình đọc dữ liệu.

Với **off**, nếu giới hạn chỉ bị phát hiện sau khi đã truyền một phần body, **backend có thể đã nhận dữ liệu trước khi Nginx trả lỗi cho client**. Điều này cần được xử lý ở ứng dụng, đặc biệt với endpoint có hiệu ứng phụ.

**client_max_body_size 0** có thể vô hiệu hóa giới hạn theo chỉ thị đó, nhưng không nên đặt tùy tiện ở môi trường public. Vẫn cần giới hạn ở ingress/backend, quota người dùng và chống lạm dụng.

### 10.2. Các timeout liên quan

| Chỉ thị | Điều khiển | Đừng hiểu nhầm |
| --- | --- | --- |
| **client_body_timeout** | Khoảng thời gian chờ giữa những lần đọc request body từ client | Không phải thời hạn tối đa của toàn bộ upload |
| **proxy_connect_timeout** | Timeout thiết lập kết nối tới upstream | Không điều khiển tốc độ client gửi dữ liệu |
| **proxy_send_timeout** | Khoảng chờ giữa những lần ghi request tới upstream | Không phải tổng thời gian chuyển toàn bộ body |
| **proxy_read_timeout** | Khoảng chờ giữa những lần đọc response từ upstream | Không phải tổng thời gian backend xử lý mọi request |
| **send_timeout** | Khoảng chờ giữa các lần truyền response đến client | Không liên quan trực tiếp thời gian nhận request body |

Cấu hình ví dụ cho endpoint upload chậm có kiểm soát:

~~~nginx
server {
    listen 8080;

    client_max_body_size 1g;
    client_body_timeout 60s;

    location /api/uploads/ {
        proxy_request_buffering off;
        proxy_http_version 1.1;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Không mặc định tăng mọi timeout lên vài giờ vì một file lớn. Cần đo tốc độ hợp lý, hành vi client tạm dừng, đặc điểm backend và giới hạn tài nguyên. Khi có request không kết thúc hoặc client tải siêu chậm, timeout theo khoảng trống dữ liệu có thể vẫn cho phép kết nối kéo dài nếu dữ liệu tiếp tục tới đúng hạn.

### 10.3. Điều kiện bảo mật khi streaming body

Các trường hợp cần chú ý:

- **Slow upload / slow client:** với **off**, upstream connection có thể bị giữ lâu, tạo bề mặt lạm dụng tài nguyên backend. Với **on**, áp lực có thể chuyển sang vùng buffer/tệp tạm Nginx.
- **Upload chưa hoàn tất:** backend phải xử lý việc kết nối bị ngắt, rollback hoặc xóa dữ liệu một phần.
- **Giới hạn nội dung:** kiểm tra MIME, checksum, định dạng, quyền upload và malware ở tầng phù hợp; Nginx không tự xác thực nội dung chỉ bằng buffering.
- **Request có auth:** bảo đảm xác thực và phân quyền trước khi backend lưu hoặc xuất bản nội dung; kiểm tra xử lý khi upload đang dở.
- **Dữ liệu nhạy cảm:** không bật ghi toàn bộ request body vào log, tránh để tệp tạm và quyền truy cập filesystem bị lộ.

Khi Nginx là reverse proxy phía trước nhiều virtual host/tenant, cấu hình limit theo path/host và quota ứng dụng nên được kiểm tra cùng nhau để một nhóm upload không chiếm hết dung lượng hoặc connection.

## 11. Cấu hình lab: hai endpoint cùng backend, khác buffering

Để so sánh trực tiếp, ta cấu hình hai endpoint tới cùng một ứng dụng HTTP. Giả định backend chạy tại **127.0.0.1:3000** và có route **POST /upload** chấp nhận body; ứng dụng cần ghi lại thời điểm nó nhận byte đầu tiên và thời điểm hoàn tất đọc body.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format upload_trace
        '$remote_addr "$request" status=$status '
        'request_length=$request_length request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_response=$upstream_response_time';

    upstream upload_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name upload.lab.test;

        access_log /var/log/nginx/upload-trace.log upload_trace;

        # Giới hạn và timeout dùng chung.
        client_max_body_size 600m;
        client_body_buffer_size 128k;
        client_body_timeout 60s;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        location = /buffered {
            proxy_request_buffering on;
            proxy_http_version 1.1;

            # Backend đều nhận POST /upload.
            proxy_pass http://upload_backend/upload;
        }

        location = /streamed {
            proxy_request_buffering off;
            proxy_http_version 1.1;

            proxy_pass http://upload_backend/upload;
        }

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }
    }
}
~~~

Điểm cần hiểu rõ:

- Hai location **= /buffered** và **= /streamed** đều dùng một **URI /upload** ở proxy_pass; đó là route mà backend cần hỗ trợ.
- **proxy_request_buffering** là khác biệt chính giữa hai nhánh.
- **proxy_http_version 1.1** được chỉ định rõ để tránh nhầm lẫn ở tình huống HTTP/1.1 chunked và giữ hai phép thử tương đương.
- Những chỉ thị **proxy_set_header** ở cấp server được kế thừa trong hai location proxy nếu không khai báo proxy_set_header ở cấp location. Nếu thêm bất kỳ proxy_set_header nào ở location, cần kiểm tra quy tắc kế thừa để không vô tình bỏ header cần thiết.
- Backend vẫn có thể tự buffer toàn bộ request body; muốn kiểm nghiệm ý nghĩa streaming, backend phải ghi nhận sự kiện nhận body và hỗ trợ đọc từng phần.

**Không sử dụng các endpoint thử nghiệm này để nhận upload công khai nếu chưa có xác thực, phân quyền, quota và kiểm tra dữ liệu.** Các đường dẫn log chỉ phù hợp khi bản cài Nginx có quyền tạo/ghi.

### 11.1. Ví dụ backend tối thiểu về hành vi cần quan sát

Ứng dụng backend nên xuất ra những thông tin như:

~~~text
request_id:  a3f1... (ví dụ)
route:       POST /upload
t_headers:   thời điểm nhận headers
t_first:     thời điểm đọc chunk body đầu tiên
t_last:      thời điểm hoàn tất đọc body
bytes:       tổng bytes đã đọc
result:      HTTP status
~~~

Không nên dựa vào việc Nginx trả 200 từ **/health** để khẳng định upload streaming. Endpoint health chỉ chứng minh listener Nginx sẵn sàng trả lời, không đo độ trễ đưa body tới backend.

## 12. Thử nghiệm bằng curl

### 12.1. Chuẩn bị dữ liệu thử

Giả định đã có một tệp tên **upload.bin** cỡ vài MiB đến vài chục MiB trong môi trường lab; không nhất thiết thử ngay 500 MiB. Nếu cần tạo tệp giả trên Linux:

~~~bash
# Tạo file dữ liệu 32 MiB tại thư mục lab.
dd if=/dev/zero of=upload.bin bs=1M count=32
~~~

Việc tạo tệp là thao tác minh họa khi người học thực hành; không cần tạo bất kỳ tệp nào trong workspace tài liệu hiện tại.

Kiểm tra cấu hình Nginx trước khi reload:

~~~bash
sudo nginx -t
sudo nginx -T

# Khi kiểm tra đã thành công và được phép thay đổi dịch vụ:
sudo nginx -s reload
~~~

**nginx -T** có thể xuất nội dung cấu hình nhạy cảm; rà soát trước khi chia sẻ đầu ra. Với Nginx trong container, cách reload và nơi lưu log có thể khác.

### 12.2. So sánh upload cùng tệp

Chạy hai request (nếu backend có route **POST /upload**):

~~~bash
# Nhánh nhận và buffer toàn bộ body trước khi chuyển đi.
curl --http1.1 -i --limit-rate 256k \
  -H 'Host: upload.lab.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/buffered

# Nhánh truyền body tăng dần khi nhận.
curl --http1.1 -i --limit-rate 256k \
  -H 'Host: upload.lab.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/streamed
~~~

**--limit-rate 256k** giới hạn tốc độ truyền để làm nổi bật khác biệt về thời điểm upstream nhận byte đầu tiên. Con số không đại diện tốc độ thực tế production. Tránh gửi song song hai phép thử nếu backend sử dụng chung tài nguyên/ghi vào cùng đích làm sai quan sát.

Nên ghi lại:

1. Thời điểm client bắt đầu gửi dữ liệu.
2. Thời điểm backend nhận request header.
3. Thời điểm backend đọc được chunk body đầu tiên.
4. Thời điểm backend đọc xong body và hoàn thành xử lý.
5. Tổng thời gian client nhận HTTP response.
6. Dấu hiệu ghi tệp tạm và mức sử dụng I/O trên Nginx khi bật **on**.

**Kết quả mong đợi:** với **on**, thời điểm backend nhận body trễ hơn rõ rệt nếu tốc độ upload client chậm; với **off**, backend có thể nhận body sớm hơn. Tổng thời gian không nhất thiết giảm nhiều nếu backend cần đợi toàn bộ file mới thực hiện thao tác cuối.

### 12.3. Thử client chunked

Để thử một request HTTP/1.1 có framing chunked, có thể dùng curl theo một cách được phiên bản curl hiện tại hỗ trợ, chẳng hạn cấu hình header Transfer-Encoding để curl tự tạo framing phù hợp:

~~~bash
curl --http1.1 -i \
  -H 'Host: upload.lab.test' \
  -H 'Transfer-Encoding: chunked' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/streamed
~~~

Hãy dùng **curl -v** hoặc công cụ quan sát phía backend để xác minh request thực sự được gửi dưới dạng chunked; không suy ra chỉ từ ý định đặt header. Nếu HTTP client tự thêm **Content-Length**, cần kiểm tra request thực tế và tránh kết hợp framing mâu thuẫn.

Thử cả nhánh **/buffered** và **/streamed**, đồng thời đối chiếu **proxy_http_version** của cấu hình. Việc chunked được tái đóng khung trên chặng upstream là chi tiết triển khai; tiêu chí chính vẫn là **backend có thể bắt đầu nhận body trước khi client gửi xong không**.

### 12.4. Thử client ngắt giữa upload

Trong môi trường kiểm thử được kiểm soát, tạo một upload chậm rồi dừng phía client trước khi hoàn thành. So sánh:

- Với **on**, upstream có thể chưa hề nhận request body nếu client ngắt trước lúc Nginx đọc đủ body.
- Với **off**, upstream có thể đã nhận và lưu một phần dữ liệu; phải dọn dẹp theo logic ứng dụng.

Không thử kiểu ngắt kết nối hàng loạt trên hệ thống production. Chỉ cần một phiên thử nghiệm để xác minh xử lý upload chưa hoàn tất và kiểm tra log.

## 13. Quan sát thực tế qua access log và error log

Một mẫu log phù hợp để so sánh hai chế độ:

~~~nginx
http {
    log_format upload_observe
        'request_id=$request_id '
        'request="$request" status=$status '
        'length=$request_length req_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_response=$upstream_response_time';

    server {
        listen 8080;
        access_log /var/log/nginx/upload-observe.log upload_observe;

        location /api/uploads/ {
            proxy_request_buffering off;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Những biến có ý nghĩa:

| Biến | Cách đọc |
| --- | --- |
| **$request_length** | Số byte của request theo số liệu Nginx ghi nhận, gồm request line, header và body; không phải một phép đo chỉ riêng kích thước file. |
| **$request_time** | Thời gian từ lúc Nginx bắt đầu đọc request đến lúc ghi log/kết thúc xử lý request theo ngữ nghĩa của Nginx. |
| **$upstream_connect_time** | Thời gian thiết lập kết nối đến upstream, nếu có. |
| **$upstream_response_time** | Thời gian liên quan đến việc nhận response upstream; với nhiều lần thử upstream có thể có nhiều giá trị. |
| **$upstream_addr** | Địa chỉ backend được kết nối hoặc đã thử. |
| **$status** | HTTP status Nginx trả về client. |

Nếu **on**, **$request_time** có thể lớn hơn đáng kể thời gian hoạt động upstream được báo trong log, vì thời gian client upload được tính trong tổng request nhưng backend chỉ nhận body sau đó. Nếu **off**, thời gian hoạt động upstream có thể bao gồm nhiều thời gian client còn upload. Đây chỉ là **dấu hiệu tham khảo**, không thể chỉ dùng một con số để chứng minh streaming; cần log hoặc tracing tại backend.

### 13.1. Những thông báo hữu ích trong error log

Tình huống thường gặp:

| Dấu hiệu | Cách hiểu ban đầu | Hướng kiểm tra |
| --- | --- | --- |
| **a client request body is buffered to a temporary file** | Nginx đang dùng tệp tạm cho client body; thường là cảnh báo vận hành chứ không mặc nhiên lỗi request | Kiểm tra kích thước body, client_body_buffer_size, temp path, I/O, số upload đồng thời |
| **413 Content Too Large** | Body vượt giới hạn | Kiểm tra client_max_body_size ở http/server/location, gateway khác và ứng dụng |
| **client timed out while reading client request body** | Client không gửi dữ liệu đúng hạn | Kiểm tra client_body_timeout, mạng client, tốc độ/điều kiện upload |
| **upstream timed out while sending request to upstream** | Nginx không gửi request tới backend được trong khoảng chờ thích hợp | Kiểm tra proxy_send_timeout, backend đọc chậm/backpressure |
| **connect() failed ... while connecting to upstream** | Không mở được kết nối tới backend | Kiểm tra địa chỉ/cổng, listener, firewall, socket/DNS |
| **upstream prematurely closed connection** | Backend đóng kết nối bất thường | Kiểm tra backend bị lỗi, quá tải, xử lý partial upload và log ứng dụng |
| **no space left on device** khi ghi body tạm | Hệ thống tệp chứa temp body đầy | Kiểm tra disk quota, volume và mức upload đồng thời |

Dòng lỗi cụ thể phụ thuộc phiên bản, ngữ cảnh xử lý và nơi Nginx ghi log. Nếu thấy 502 hoặc 504, phải phân biệt lỗi xảy ra khi **đang gửi request body**, khi **chờ response**, hay ngay lúc **kết nối upstream**, thay vì tăng timeout theo phỏng đoán.

## 14. Quyết định nên bật hay tắt trong từng tình huống

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do và điều kiện |
| --- | --- | --- |
| API JSON hoặc form nhỏ | **on** | Giá trị mặc định đơn giản, giảm phụ thuộc tốc độ client ở backend. |
| Upload tệp thông thường, backend muốn nhận đủ body | **on**, nếu temp disk đủ | Backend không cần giữ kết nối dài theo uplink client; cần dự toán I/O. |
| Upload rất lớn, nhiều client đồng thời, temp disk là nút thắt | **Cân nhắc off** | Có thể giảm lưu toàn bộ body ở proxy, nhưng phải kiểm tra tải connection/backend. |
| Ingest theo luồng, backend xử lý từng phần | **off** | Có cơ hội xử lý sớm; cần xác minh cả HTTP framing và backend streaming. |
| Backend chỉ nhận dữ liệu sau khi client tải xong | **on** thường hợp lý | Off không nhất thiết cải thiện xử lý, trong khi kéo dài upstream connection. |
| Cần khả năng retry/failover khi mất upstream | **on** thường thuận lợi hơn | Vẫn cần chính sách proxy_next_upstream và tính đúng đắn thao tác ghi. |
| Nhiều client có đường truyền chậm/không ổn định | **on** để cô lập backend trong nhiều trường hợp | Dự toán temp disk/timeout; off cần giới hạn số kết nối backend. |
| Upload dạng chunked với yêu cầu stream | **off + proxy_http_version 1.1** là điểm bắt đầu | Kiểm tra client framing và phiên bản Nginx; không bảo đảm ứng dụng stream. |
| WebSocket | **Không giải quyết bằng chỉ thị này** | Cần cấu hình Upgrade/Connection, timeout và backend hỗ trợ. |
| SSE response | **proxy_buffering** quan trọng hơn | Đây là response stream, không phải request upload. |
| gRPC streaming | **Xem module gRPC và HTTP/2 riêng** | Không suy diễn proxy_request_buffering của HTTP proxy_pass sang grpc_pass. |

Không dùng bảng như một quy tắc cứng. Cách chọn cuối cùng phải dựa vào **tốc độ upload, loại body, khả năng stream ở backend, nhu cầu retry, quyền truy cập, giới hạn dung lượng và kết quả thử dưới tải thực tế**.

## 15. Bài tập và câu hỏi kiểm tra

### Bài tập 1 – Giải thích thời điểm upstream nhận dữ liệu

Client gửi file **200 MiB** với tốc độ **2 MiB/s**; backend có thể nhận với tốc độ **40 MiB/s**. Hãy ước tính thời gian tối thiểu để client gửi hết file và thời gian gửi body từ proxy tới upstream nếu có thể chạy riêng hai giai đoạn. So sánh thời điểm upstream nhận body đầu tiên với **on** và **off**. Nêu lý do không thể dùng phép tính đơn giản đó để kết luận tổng độ trễ production.

### Bài tập 2 – Phân chia theo location

Một Nginx có ba endpoint:

- **POST /api/json**: body nhỏ, backend không hỗ trợ streaming.
- **POST /api/upload**: tệp lớn, backend xử lý tăng dần.
- **GET /events**: Server-Sent Events trả response tăng dần.

Hãy đề xuất chỗ đặt **proxy_request_buffering on/off** và khi nào cần **proxy_buffering off**. Giải thích vì sao cấu hình request và response buffering khác nhau.

### Bài tập 3 – Thử HTTP/1.1 chunked

Tạo request chunked và dùng backend ghi nhận thời điểm bắt đầu đọc body. Thử **proxy_request_buffering off** với **proxy_http_version 1.1** rồi so sánh với **on**. Nếu kết quả vẫn giống nhau, hãy liệt kê các tầng có thể đang buffer request trước khi backend nhìn thấy nó.

### Bài tập 4 – Failover trong upload

Upstream pool có hai backend. Backend A nhận 30% file rồi đóng kết nối; backend B vẫn khỏe. Hãy giải thích vì sao **off** không thể mặc định chuyển phần còn lại sang B, và vì sao **on** cũng không đồng nghĩa retry an toàn với một request POST. Đề xuất idempotency key hoặc cơ chế resumable upload.

### Bài tập 5 – Capacity planning

Một cụm Nginx nhận nhiều file lớn đồng thời. Với chế độ **on**, hãy thiết kế các metric cần đo về dung lượng/IOPS của thư mục temp, số upload đồng thời, thời gian client gửi body và tần suất cảnh báo tệp tạm. Với **off**, hãy thiết kế metric về kết nối upstream hoạt động, tốc độ đọc của backend, request bị ngắt và tỷ lệ timeout.

### Tự kiểm tra

1. **proxy_request_buffering** tác động đến request hay response?
2. Giá trị mặc định là gì và khai báo ở những ngữ cảnh nào?
3. Vì sao **on** vẫn có thể dùng tệp tạm dù không vượt **client_max_body_size**?
4. Khi **off**, Nginx có còn dùng buffer TCP/bộ nhớ không?
5. Khi nào backend có thể nhận dữ liệu sớm hơn và điều kiện ở ứng dụng là gì?
6. Vì sao chunked upload cần xem **proxy_http_version** của chặng upstream?
7. Khi off và đã gửi body, điều gì hạn chế chuyển sang upstream khác?
8. Vì sao **proxy_buffering off** không phải giải pháp cho request upload streaming?
9. **client_body_timeout** có phải giới hạn tổng thời gian upload không?
10. Vì sao 413 vẫn có thể xảy ra khi **proxy_request_buffering off**?
11. Khi nào **$request_time** có thể lớn nhưng **$upstream_response_time** nhỏ?
12. Bật streaming có tự bảo đảm dữ liệu upload được lưu đúng, nguyên vẹn và không trùng không?

## 16. Kiến thức cần ghi nhớ

- **proxy_request_buffering on** (mặc định): Nginx nhận và buffer toàn bộ request body trước khi chuyển sang HTTP upstream; body lớn có thể dùng **tệp tạm**.
- **proxy_request_buffering off**: Nginx cố gắng chuyển body tới upstream trong lúc nhận dữ liệu từ client; backend có thể xử lý sớm nhưng cũng phải chịu tác động từ upload chậm và backpressure.
- **Off không bảo đảm end-to-end streaming** vì client, HTTP framing, reverse proxy khác hoặc middleware backend vẫn có thể buffer.
- Với client **HTTP/1.1 chunked**, phải xem xét **proxy_http_version** của chặng upstream: chỉ tắt buffering có thể chưa đủ để tránh Nginx buffer request.
- **Buffering on** thường thuận lợi hơn cho khả năng phát lại request trong những điều kiện retry phù hợp, nhưng không bao giờ thay thế thiết kế **idempotency/resumable upload** khi request có hiệu ứng phụ.
- **proxy_request_buffering** điều khiển chiều **client → upstream**; **proxy_buffering** điều khiển chiều **upstream → client**.
- Chọn chế độ bằng đo đạc: **độ trễ byte đầu tới backend, số kết nối upstream, dung lượng temp, timeout, khả năng retry và tính đúng đắn của ứng dụng**.
