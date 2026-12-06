# Vai trò của `client_header_timeout`, `client_body_timeout` và `send_timeout`

## 1. Ba thời điểm khác nhau trong vòng đời một request

Khi Nginx nhận một HTTP request, dữ liệu không đến cùng một lúc. Client gửi request line và header trước, có thể gửi request body sau đó; Nginx xử lý request, liên hệ backend và cuối cùng truyền response về client. Nếu một phía ngừng truyền dữ liệu quá lâu, kết nối có thể chiếm tài nguyên mà không tạo tiến triển.

Ba directive giải quyết ba giai đoạn khác nhau:

- **`client_header_timeout`** giới hạn thời gian Nginx chờ nhận đầy đủ request header từ client.
- **`client_body_timeout`** giới hạn khoảng chờ giữa các lần đọc request body từ client.
- **`send_timeout`** giới hạn khoảng chờ giữa các lần ghi response từ Nginx tới client.

Chúng không phải ba tên gọi của một bộ đếm tổng thời gian request. Chúng cũng không thay thế các timeout ở chặng Nginx → upstream như `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout`.

Trong module **NETWORK_PROXY_NGINX**, hiểu đúng các ranh giới này giúp cấu hình upload lớn, API, download, SSE, kiểm soát kết nối chậm và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:** sau bài này, người học có thể xác định timeout nào tác động ở từng chiều truyền, dự đoán kết quả khi client gửi header/body chậm hoặc không đọc response, chọn giá trị theo workload, phân biệt timeout với giới hạn kích thước/tốc độ và kiểm tra bằng log cùng thử nghiệm có kiểm soát.

## 2. Bản đồ các giai đoạn và hướng truyền

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream / Backend
    C->>N: Request line + headers
    Note over C,N: client_header_timeout
    C->>N: Request body (nếu có)
    Note over C,N: client_body_timeout
    N->>U: Chuyển request tới backend
    Note over N,U: proxy_send_timeout / proxy_connect_timeout
    U-->>N: Response từ backend
    Note over U,N: proxy_read_timeout
    N-->>C: Gửi response body
    Note over N,C: send_timeout
~~~

Đọc sơ đồ theo hướng:

1. **Client → Nginx, header:** Nginx cần nhận đủ thông tin để hiểu request và chọn virtual host/location.
2. **Client → Nginx, body:** Nginx tiếp tục đọc payload nếu request có body.
3. **Nginx → backend:** Nginx thiết lập kết nối và gửi request tới upstream.
4. **Backend → Nginx:** Nginx chờ backend trả header/body.
5. **Nginx → client:** Nginx ghi response về socket của client.

Một request có thể không có body; một response có thể không có body. Khi đó không phải mọi giai đoạn đều có dữ liệu cần truyền. Timeout có ý nghĩa ở giai đoạn mà Nginx đang chờ thao tác tương ứng.

## 3. `client_header_timeout`: giới hạn thời gian nhận request header

### 3.1. Nginx đang chờ điều gì?

Client bắt đầu gửi request:

~~~http
GET /api/users HTTP/1.1
Host: app.example.test
Accept: application/json
User-Agent: ExampleClient/1.0

~~~

Trước khi Nginx có thể xử lý request theo route thông thường, nó cần đọc request line và header. Nếu client truyền header quá chậm và không hoàn tất trong thời gian cho phép, Nginx kết thúc request với **HTTP 408 Request Time-out**.

Directive:

~~~nginx
client_header_timeout 15s;
~~~

Giá trị mặc định của `client_header_timeout` là **60 giây**. Directive này có context `http` và `server`; đặt ở cấp server để áp dụng cho các request vào virtual host đó.

### 3.2. Vì sao cần giới hạn header?

Một client có thể mở kết nối rồi gửi request header rất chậm, giữ socket và tài nguyên worker trong khi chưa gửi đủ thông tin để xử lý. Kiểu hành vi này có thể xuất hiện do mạng kém, client lỗi hoặc hành vi cố ý giữ kết nối (thường được nhắc đến trong nhóm tấn công slow-header/Slowloris).

`client_header_timeout` giúp Nginx không chờ vô hạn để nhận header. Tuy nhiên, nó **không phải biện pháp bảo vệ duy nhất**:

- Giới hạn số kết nối phù hợp với năng lực máy chủ.
- Dùng firewall/load balancer/WAF và chính sách chống lạm dụng ở lớp mạng phù hợp.
- Theo dõi số kết nối đang mở, request header timeout và nguồn lưu lượng.
- Đảm bảo client hợp lệ trên mạng chậm vẫn có đủ thời gian gửi header.

### 3.3. Không nhầm timeout header với kích thước header

`client_header_timeout` giới hạn **thời gian nhận**, không giới hạn số byte của header. Các directive liên quan đến dung lượng header như `client_header_buffer_size` và `large_client_header_buffers` giải quyết bài toán kích thước bộ đệm.

| Vấn đề | Directive/biện pháp liên quan |
| --- | --- |
| Header chưa được gửi đủ trong thời gian cho phép | `client_header_timeout` |
| Một dòng header hoặc toàn bộ header quá lớn so với buffer | `client_header_buffer_size`, `large_client_header_buffers` |
| Quá nhiều kết nối cùng lúc | `limit_conn`, giới hạn ở load balancer/firewall và tài nguyên worker |
| Client gửi request quá thường xuyên | `limit_req` và chính sách rate limit |

Tăng `client_header_timeout` không giải quyết lỗi header quá lớn. Tăng buffer cũng không giải quyết một client gửi vài byte rồi ngừng truyền quá lâu.

### 3.4. Đặt giá trị theo môi trường

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        client_header_timeout 15s;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Đây là cấu hình minh họa. Giá trị `15s` là lựa chọn chính sách cho ví dụ, không phải giá trị tối ưu phổ quát. Nếu hệ thống phục vụ thiết bị IoT hoặc mạng vệ tinh có độ trễ cao, cần đo hành vi client hợp lệ trước khi đặt timeout ngắn.

## 4. `client_body_timeout`: giới hạn khoảng chờ khi nhận request body

### 4.1. Nginx đang chờ dữ liệu nào?

Một request upload:

~~~http
POST /api/upload HTTP/1.1
Host: app.example.test
Content-Type: application/octet-stream
Content-Length: 10485760

[10 MiB dữ liệu nhị phân]
~~~

Sau khi đọc header, Nginx cần nhận body từ client. Directive:

~~~nginx
client_body_timeout 30s;
~~~

Giá trị mặc định là **60 giây**. Nếu client không gửi dữ liệu trong khoảng thời gian được cho phép, Nginx có thể kết thúc request với **408 Request Time-out**.

Điểm rất quan trọng trong tài liệu Nginx: `client_body_timeout` được tính **giữa hai lần đọc liên tiếp**, không phải giới hạn tổng thời gian để truyền toàn bộ body.

### 4.2. Một upload kéo dài vẫn có thể hợp lệ

Giả sử `client_body_timeout 30s`:

| Hành vi client | Kết quả có thể xảy ra |
| --- | --- |
| Gửi đều dữ liệu mỗi 2 giây trong 10 phút | Có thể tiếp tục vì giữa các lần đọc vẫn có tiến triển |
| Gửi một phần rồi im lặng 40 giây | Có thể timeout vì khoảng chờ vượt 30 giây |
| Gửi body 5 GiB với tốc độ thấp nhưng liên tục | Không tự động timeout chỉ vì tổng thời gian lớn; còn phụ thuộc tiến triển từng lần đọc và các giới hạn khác |
| Không gửi body sau khi đã khai báo request cần body | Có thể bị timeout khi Nginx chờ dữ liệu |

Vì vậy, `client_body_timeout` không phải bộ đếm thời gian tổng của upload. Nếu cần giới hạn tổng thời gian của một tác vụ upload, thường phải phối hợp chính sách ở ứng dụng, API gateway hoặc tầng điều phối phù hợp.

### 4.3. Không nhầm với giới hạn dung lượng body

`client_max_body_size` giới hạn **kích thước request body**, còn `client_body_timeout` giới hạn **khoảng không có tiến triển đọc body**.

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    client_max_body_size 200m;
    client_body_timeout 60s;

    location /api/upload/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Trong ví dụ:

- Body vượt 200 MiB có thể bị từ chối với HTTP 413 Content Too Large.
- Client ngừng gửi body quá khoảng timeout có thể bị kết thúc với HTTP 408.
- Body nhỏ hơn 200 MiB vẫn có thể timeout nếu client ngừng gửi đủ lâu.
- Body lớn hơn giới hạn không trở nên hợp lệ chỉ vì client gửi nhanh.

### 4.4. Request buffering ảnh hưởng điều gì?

Khi dùng HTTP proxy, Nginx mặc định bật `proxy_request_buffering`. Trong trường hợp này, Nginx thường đọc toàn bộ request body từ client trước khi gửi body lên backend; body lớn có thể được ghi vào file tạm.

~~~nginx
location /api/upload/ {
    client_body_timeout 120s;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu tắt buffering:

~~~nginx
location /api/upload/ {
    client_body_timeout 120s;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx có thể chuyển body tới upstream khi đang nhận dữ liệu từ client. Tuy nhiên, `client_body_timeout` vẫn liên quan tới việc đọc body từ **client → Nginx**; `proxy_send_timeout` lại liên quan tới việc ghi request sang **Nginx → upstream**.

Khi streaming request body, backend có thể phải giữ kết nối lâu hơn vì tốc độ gửi của client ảnh hưởng trực tiếp tới tiến trình nhận body. Khi buffering bật, Nginx có thể hấp thụ tốc độ upload trước rồi mới gửi nhanh tới backend, đổi lại tốn buffer/tệp tạm.

## 5. `send_timeout`: giới hạn khoảng chờ khi gửi response tới client

### 5.1. Nginx đang chờ điều gì?

Sau khi backend trả response, Nginx cần ghi header và body về client. Nếu client đọc quá chậm hoặc không đọc khiến Nginx không thể tiếp tục ghi dữ liệu, kết nối có thể bị giữ lâu.

Directive:

~~~nginx
send_timeout 30s;
~~~

Giá trị mặc định là **60 giây**. Theo định nghĩa Nginx, timeout được tính **giữa hai lần ghi liên tiếp**, không phải thời gian tối đa để truyền toàn bộ response. Nếu client không nhận được dữ liệu trong khoảng timeout này, Nginx đóng kết nối.

### 5.2. Client chậm khác với client không đọc

Giả sử `send_timeout 30s`:

| Hành vi client | Kết quả có thể xảy ra |
| --- | --- |
| Đọc đều 100 KiB mỗi giây | Có thể không timeout vì vẫn có tiến triển ghi |
| Tạm ngừng đọc lâu hơn 30 giây và socket send buffer không còn chỗ | Nginx có thể không ghi tiếp được và đóng kết nối |
| Tải file lớn trong 5 phút nhưng liên tục đọc | Không tự động timeout chỉ vì tổng thời gian là 5 phút |
| Đóng tab/hủy kết nối | Nginx có thể ghi nhận client đóng kết nối, ví dụ log 499 trong một số tình huống |

Nginx quan sát khả năng **ghi dữ liệu vào kết nối**, không thể trực tiếp chứng minh ứng dụng trên thiết bị người dùng đã xử lý hay hiển thị từng byte. TCP socket buffer và flow control có thể cho phép một số lần ghi thành công ngay cả khi client chưa đọc hết dữ liệu ở tầng ứng dụng.

### 5.3. `send_timeout` không phải timeout của backend

`send_timeout` áp dụng cho chiều **Nginx → client**. Nếu backend mất 90 giây mới trả response header, vấn đề thuộc timeout chờ upstream như `proxy_read_timeout`, không phải `send_timeout`.

~~~nginx
location /downloads/ {
    proxy_read_timeout 120s;
    send_timeout 45s;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Ở đây:

- `proxy_read_timeout 120s` cho phép khoảng chờ giữa các lần Nginx đọc dữ liệu từ backend lâu hơn.
- `send_timeout 45s` giới hạn khoảng không có tiến triển ghi response về client.

Nếu backend gửi dữ liệu đều nhưng client không đọc được, `send_timeout` có thể đóng kết nối. Nếu client đọc tốt nhưng backend im lặng quá lâu, `proxy_read_timeout` có thể kích hoạt.

### 5.4. Vì sao download lớn không cần timeout tổng rất dài?

Một file 4 GiB có thể mất nhiều phút để tải. Nếu client vẫn nhận dữ liệu đều đặn, `send_timeout 30s` không có nghĩa Nginx sẽ đóng sau 30 giây. Nó chỉ giới hạn khoảng không có tiến triển ghi theo cơ chế của directive.

Không nên tăng `send_timeout` lên vài giờ chỉ vì file lớn. Hãy xem:

- Client có thường xuyên đọc dữ liệu không?
- Backend gửi dữ liệu đều hay bị ngừng giữa các đoạn?
- Response buffering đang bật hay tắt?
- Dung lượng buffer và tệp tạm có đủ không?
- Có timeout khác ở CDN/load balancer/client không?

## 6. So sánh ba directive với timeout của upstream

Một request reverse proxy có nhiều timeout ở hai phía:

| Directive | Hướng truyền | Nginx chờ điều gì? | Hành vi khi vượt ngưỡng |
| --- | --- | --- | --- |
| `client_header_timeout` | Client → Nginx | Nhận đủ request header | Request thường kết thúc với 408 |
| `client_body_timeout` | Client → Nginx | Khoảng giữa hai lần đọc body | Request thường kết thúc với 408 |
| `proxy_connect_timeout` | Nginx → upstream | Thiết lập kết nối tới backend | Proxy thất bại; thường có thể dẫn tới 502 |
| `proxy_send_timeout` | Nginx → upstream | Khoảng giữa hai lần ghi request tới backend | Proxy thất bại; xem error log/status |
| `proxy_read_timeout` | Upstream → Nginx | Khoảng giữa hai lần đọc response từ backend | Thường có thể dẫn tới 504 |
| `send_timeout` | Nginx → client | Khoảng giữa hai lần ghi response tới client | Kết nối client bị đóng |

Ba directive ở bài này nằm ở **phía client**. Ba `proxy_*_timeout` nằm ở **phía upstream**.

### 6.1. Ví dụ: upload chậm nhưng backend vẫn nhanh

Giả sử:

- Client mất 90 giây để upload file.
- Nginx bật `proxy_request_buffering on`.
- Backend chỉ mất 2 giây xử lý sau khi nhận đủ body.

`client_body_timeout` quyết định client có được phép có khoảng ngừng giữa các lần gửi body dài bao nhiêu. Sau khi nhận xong body, Nginx mới gửi tới backend; `proxy_send_timeout` có thể quan trọng nếu backend đọc request chậm. `proxy_read_timeout` áp dụng khi Nginx chờ response từ backend.

Không thể dùng `proxy_read_timeout` để chữa việc client ngừng upload body quá lâu: đó là sai chiều truyền.

### 6.2. Ví dụ: backend nhanh nhưng client tải rất chậm

Backend trả file 1 GiB nhanh. Nginx có thể đệm response rồi gửi dần cho client. `send_timeout` kiểm soát khoảng không có tiến triển gửi xuống client; `proxy_read_timeout` kiểm soát việc đọc response từ backend.

Nếu response buffering tắt, client chậm có thể tạo áp lực ngược khiến Nginx không đọc upstream nhanh như trước. Khi đó cần quan sát cả thời gian upstream, số kết nối đang mở và tài nguyên Nginx.

### 6.3. `ssl_handshake_timeout` và `keepalive_timeout` cũng là việc khác

| Directive | Giai đoạn |
| --- | --- |
| `ssl_handshake_timeout` | Hoàn tất TLS handshake khi thiết lập kết nối TLS |
| `client_header_timeout` | Nhận request header sau khi kết nối đã được thiết lập |
| `keepalive_timeout` | Thời gian giữ kết nối HTTP persistent ở trạng thái idle giữa các request |
| `client_body_timeout` | Nhận request body |
| `send_timeout` | Gửi response tới client |

Nếu client chưa hoàn tất TLS handshake, request HTTP header còn chưa bắt đầu được xử lý. Vì vậy `client_header_timeout` không thay thế timeout cho TLS handshake.

## 7. Chọn timeout theo loại workload

### 7.1. API JSON thông thường

~~~nginx
server {
    listen 8080;
    server_name api.example.test;

    client_header_timeout 15s;
    client_body_timeout 30s;
    send_timeout 30s;

    location /api/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 15s;
        proxy_read_timeout 30s;
        proxy_pass http://api_pool;
    }
}
~~~

Giá trị trên chỉ là điểm khởi đầu cho lab. Với client di động, mạng có độ trễ cao hoặc body lớn, cần kiểm tra tỷ lệ timeout của người dùng hợp lệ trước khi áp dụng.

### 7.2. Upload file lớn

~~~nginx
server {
    listen 8080;
    server_name upload.example.test;

    client_header_timeout 15s;
    client_body_timeout 180s;
    client_max_body_size 500m;

    location /upload/ {
        proxy_request_buffering on;
        proxy_connect_timeout 5s;
        proxy_send_timeout 120s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }
}
~~~

Ý nghĩa:

- Header vẫn cần đến đủ nhanh để Nginx bắt đầu xử lý request.
- Body có thể được gửi trong thời gian dài hơn; `client_body_timeout` cho phép khoảng ngừng dài hơn giữa các lần đọc.
- `client_max_body_size` là giới hạn dung lượng, độc lập với timeout.
- `proxy_send_timeout` xử lý khoảng chờ khi Nginx gửi body đã nhận tới backend.
- `proxy_read_timeout` xử lý khoảng chờ khi backend trả kết quả.

Nếu backend cần nhận từng chunk ngay trong lúc client upload, có thể cân nhắc `proxy_request_buffering off`; khi đó backend chịu ảnh hưởng trực tiếp hơn từ client chậm. Phải kiểm tra khả năng streaming của ứng dụng và tính chất retry trước khi đổi.

### 7.3. Download lớn

~~~nginx
location /downloads/ {
    send_timeout 120s;
    proxy_read_timeout 60s;
    proxy_buffering on;
    proxy_pass http://file_backend;
}
~~~

`send_timeout` được đặt dài hơn để chịu được các khoảng ngừng ghi có thể xảy ra với client tải file lớn hoặc mạng không ổn định. Giá trị phải dựa trên hành vi người dùng và giới hạn tài nguyên; nó không phải thời gian tối đa mà một download được phép tồn tại.

### 7.4. SSE và response streaming

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;
    send_timeout 45s;
    proxy_pass http://event_backend;
}
~~~

Hai timeout có vai trò riêng:

- `proxy_read_timeout 90s`: backend cần gửi dữ liệu/heartbeat trước khi khoảng chờ đọc upstream vượt ngưỡng.
- `send_timeout 45s`: Nginx cần có tiến triển ghi dữ liệu tới client; nếu client không đọc và socket không thể nhận thêm dữ liệu, kết nối có thể bị đóng.

Heartbeat SSE giúp duy trì hoạt động đọc từ upstream nếu được gửi đều và flush đúng cách. Nó không đảm bảo client luôn đọc được; client chậm vẫn có thể bị `send_timeout`.

### 7.5. Có cần timeout dài hơn cho tất cả route?

Không. Một route upload, một route API và một route SSE có hành vi khác nhau. Nên:

- Đặt giá trị chung hợp lý ở `server` hoặc `http`.
- Ghi đè tại `location` chỉ khi workload có nhu cầu rõ.
- Theo dõi p95/p99 và lỗi timeout theo route.
- Tránh tăng toàn bộ timeout chỉ để làm biến mất cảnh báo; việc chờ lâu hơn có thể làm tăng số kết nối và tài nguyên bị giữ khi backend hoặc client thực sự treo.

## 8. Quy tắc kế thừa và phạm vi cấu hình

Các directive có thể đặt ở nhiều context khác nhau:

| Directive | Context được hỗ trợ |
| --- | --- |
| `client_header_timeout` | `http`, `server` |
| `client_body_timeout` | `http`, `server`, `location` |
| `send_timeout` | `http`, `server`, `location` |

Giá trị đặt ở context cụ thể hơn sẽ áp dụng cho phạm vi đó; nếu không khai báo tại cấp thấp hơn, cấu hình được kế thừa từ cấp cha theo quy tắc của Nginx.

~~~nginx
http {
    client_body_timeout 45s;
    send_timeout 30s;

    server {
        listen 8080;
        server_name app.example.test;

        client_header_timeout 15s;

        location /upload/ {
            client_body_timeout 180s;
            proxy_pass http://upload_backend;
        }

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
~~~

Trong cấu hình:

- Cả server dùng `client_header_timeout 15s`.
- `/upload/` có `client_body_timeout 180s`.
- `/api/` kế thừa `client_body_timeout 45s` từ `http`.
- Các location kế thừa `send_timeout 30s` nếu không khai báo giá trị riêng.

Không đặt `client_header_timeout` bên trong `location`, vì context đó không được directive hỗ trợ. Nếu cần chính sách khác nhau cho từng hostname, đặt tại từng `server`; nếu cần chính sách khác nhau theo route, cân nhắc thiết kế header/route và các giới hạn có context `location` phù hợp.

## 9. Các giới hạn khác không phải timeout

Timeout chỉ nói về **khoảng chờ hoặc tiến triển**, không thay thế các cơ chế giới hạn khác.

| Mục tiêu | Directive/cơ chế liên quan |
| --- | --- |
| Giới hạn kích thước request body | `client_max_body_size` |
| Giới hạn dung lượng buffer body trong RAM | `client_body_buffer_size` |
| Thư mục lưu body tạm | `client_body_temp_path` |
| Giới hạn header buffer | `client_header_buffer_size`, `large_client_header_buffers` |
| Giới hạn tốc độ/số request | `limit_req` |
| Giới hạn số kết nối đồng thời | `limit_conn` |
| Timeout kết nối tới backend | `proxy_connect_timeout` |
| Timeout ghi request tới backend | `proxy_send_timeout` |
| Timeout đọc response từ backend | `proxy_read_timeout` |
| Giữ kết nối HTTP idle | `keepalive_timeout` |

Một client gửi 1 GiB body đều đặn trong nhiều giờ có thể không vi phạm `client_body_timeout` nếu không có khoảng ngừng quá dài, nhưng vẫn có thể vi phạm `client_max_body_size` hoặc giới hạn nghiệp vụ. Ngược lại, một body 1 KiB có thể bị timeout nếu client ngừng gửi giữa chừng.

## 10. Chẩn đoán timeout bằng access log và error log

### 10.1. Những biến log hữu ích

Trong context `http`, có thể khai báo:

~~~nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time request_length=$request_length '
    'bytes_sent=$bytes_sent body_bytes_sent=$body_bytes_sent '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_header="$upstream_header_time" '
    'upstream_response="$upstream_response_time"';
~~~

Sau đó trong `server`:

~~~nginx
access_log /var/log/nginx/timeout-access.log timeout_trace;
error_log /var/log/nginx/timeout-error.log warn;
~~~

| Biến | Cách dùng |
| --- | --- |
| `$status` | HTTP status cuối cùng ghi nhận cho request |
| `$request_time` | Thời gian từ lúc Nginx đọc byte đầu tiên của request tới lúc ghi log sau khi xử lý request |
| `$request_length` | Tổng độ dài request line, header và body theo cách Nginx ghi nhận |
| `$bytes_sent` | Tổng byte Nginx gửi tới client |
| `$body_bytes_sent` | Byte response body gửi tới client |
| `$upstream_addr` | Địa chỉ backend được liên hệ |
| `$upstream_status` | HTTP status từ upstream |
| `$upstream_connect_time` | Thời gian kết nối upstream |
| `$upstream_header_time` | Thời gian nhận response header upstream |
| `$upstream_response_time` | Thời gian nhận response upstream |

`$request_time` bao gồm nhiều giai đoạn. Một giá trị lớn không tự cho biết client upload chậm, backend chậm hay client download chậm. Cần đối chiếu upstream timing, error log và thời điểm quan sát được ở từng phía.

### 10.2. Các thông báo thường gặp

Các thông báo dưới đây là ví dụ về dạng lỗi có thể gặp:

~~~text
client timed out (110: Connection timed out) while reading client request headers
client timed out (110: Connection timed out) while reading client request body
client timed out (110: Connection timed out) while sending response to client
upstream timed out (110: Connection timed out) while reading response header from upstream
~~~

Đọc phần `while ...` để xác định giai đoạn:

- `reading client request headers`: xem `client_header_timeout`.
- `reading client request body`: xem `client_body_timeout`.
- `sending response to client`: xem `send_timeout`.
- `reading response header from upstream`: xem `proxy_read_timeout`.

Thông báo thực tế có thể khác theo phiên bản, hệ điều hành và tình huống. Luôn đối chiếu directive hiệu lực và request tương ứng.

### 10.3. Vì sao client thấy kết quả khác nhau?

| Timeout | Biểu hiện thường gặp |
| --- | --- |
| Header/body phía client | Nginx có thể trả 408 nếu còn khả năng gửi response lỗi |
| Gửi response phía client | Kết nối bị đóng; client có thể thấy response không hoàn chỉnh hoặc lỗi kết nối |
| Đọc upstream | Thường có thể dẫn tới 504 Gateway Timeout |
| Kết nối upstream | Thường có thể dẫn tới 502 Bad Gateway |

Không gán một HTTP status duy nhất cho mọi timeout. Đặc biệt, `send_timeout` xảy ra trong lúc Nginx đang ghi response; việc gửi thêm một status HTTP mới có thể không còn khả thi.

## 11. Thực hành kiểm tra từng timeout

### 11.1. Kiểm tra header chậm trong lab

Giả sử Nginx test nghe cổng `8088`, cấu hình:

~~~nginx
server {
    listen 8088;
    server_name lab.example.test;
    client_header_timeout 5s;

    location / {
        return 200 "ok\n";
    }
}
~~~

Trong terminal lab, mở kết nối TCP và gửi một phần header chưa hoàn chỉnh:

~~~bash
nc 127.0.0.1 8088
~~~

Sau khi kết nối, nhập từng phần:

~~~http
GET / HTTP/1.1
Host: lab.example.test
X-Debug:
~~~

Chưa kết thúc header bằng dòng trống; chờ lâu hơn 5 giây và quan sát phản hồi/error log. Kết quả dự kiến là Nginx kết thúc request do không nhận đủ header. Cách tương tác của `nc` tùy hệ điều hành; đây là thử nghiệm trong lab, không thực hiện trên dịch vụ đang phục vụ người dùng.

### 11.2. Kiểm tra body timeout

Giả sử có một backend lab ở `127.0.0.1:9000` với endpoint `/upload/` đọc hết request body trước khi trả response. Cấu hình Nginx cần chuyển request tới backend đó:

~~~nginx
# upstream khai báo trong context http.
upstream upload_test_backend {
    server 127.0.0.1:9000;
}

server {
    listen 8088;
    server_name lab.example.test;

    location /upload/ {
        client_body_timeout 5s;
        client_max_body_size 20m;
        proxy_request_buffering on;
        proxy_pass http://upload_test_backend;
    }
}
~~~

Thực tế để kiểm tra body timeout, cần một client gửi một phần body rồi **tạm ngừng lâu hơn 5 giây** trước khi tiếp tục. Một upload truyền chậm nhưng đều không nhất thiết timeout.

~~~bash
curl -v --limit-rate 4k \
  --data-binary @sample.bin \
  http://127.0.0.1:8088/upload/
~~~

Lệnh này hữu ích để quan sát upload chậm nhưng vẫn có tiến triển; nó **không bảo đảm** kích hoạt `client_body_timeout` vì `curl` vẫn có thể gửi đều đặn. Muốn kiểm tra khoảng ngừng, dùng một test client có khả năng gửi body từng phần rồi sleep giữa các phần hoặc công cụ mô phỏng mạng trong môi trường cô lập.

### 11.3. Kiểm tra send timeout

Để quan sát `send_timeout`, backend cần trả response đủ lớn và client phải ngừng đọc đủ lâu để socket ghi của Nginx không còn tiến triển.

~~~nginx
location /large-response/ {
    send_timeout 5s;
    proxy_pass http://large_file_backend;
}
~~~

Trong lab:

1. Dùng backend trả file lớn hơn khả năng buffer/socket thông thường.
2. Mở kết nối client, gửi request GET.
3. Tạm ngừng đọc response trong thời gian vượt 5 giây.
4. Quan sát error log Nginx và việc kết nối bị đóng.

Chỉ giới hạn tốc độ bằng `curl --limit-rate` chưa chắc gây timeout: nếu client vẫn đọc đều và Nginx vẫn ghi được từng phần, timeout có thể không xảy ra. Cần mô phỏng **không có tiến triển ghi**, không chỉ tốc độ trung bình thấp.

### 11.4. Kiểm tra cấu hình đang chạy

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V` cho biết phiên bản và build.
- `nginx -t` kiểm tra cú pháp và một số điều kiện file.
- `nginx -T` in cấu hình đã include để xác định timeout ở `http`, `server` và `location`.

Nếu Nginx chạy trong container hoặc dùng prefix/config riêng, kiểm tra đúng binary và đúng tệp cấu hình của tiến trình đó. Đầu ra `nginx -T` có thể chứa địa chỉ nội bộ và bí mật; bảo vệ trước khi chia sẻ. Không reload production chỉ để thử bài lab.

## 12. Những sai lầm cấu hình thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tăng `client_header_timeout` để sửa header quá lớn | Không xử lý đúng lỗi buffer/kích thước | Kiểm tra `client_header_buffer_size` và `large_client_header_buffers` |
| Tăng `client_body_timeout` để cho phép file lớn | Có thể chờ lâu hơn nhưng không thay đổi giới hạn body | Dùng `client_max_body_size` phù hợp và kiểm tra dung lượng |
| Dùng `send_timeout` để sửa backend phản hồi chậm | Không tác động khoảng chờ upstream | Kiểm tra `proxy_read_timeout` và backend |
| Dùng `proxy_read_timeout` để sửa client upload chậm | Sai chiều truyền | Kiểm tra `client_body_timeout` |
| Đặt timeout quá dài cho mọi route | Kết nối treo giữ tài nguyên lâu | Đặt theo workload, đo và giới hạn đồng thời |
| Đặt timeout quá ngắn cho mạng di động | Người dùng hợp lệ thường gặp 408/đứt kết nối | Đo phân bố thời gian thực tế, điều chỉnh theo route/client |
| Nghĩ timeout là giới hạn tổng request | Request truyền đều vẫn có thể kéo dài hơn timeout | Phân biệt idle/gap timeout với deadline nghiệp vụ |
| Nghĩ `curl --limit-rate` chắc chắn kích hoạt timeout | Client vẫn có thể tạo tiến triển đều | Mô phỏng khoảng ngừng đọc/ghi thực sự |
| Không kiểm tra timeout ở proxy/CDN phía trước | Kết nối bị đóng ở một tầng khác | Đối chiếu toàn bộ chuỗi client → CDN → Nginx → upstream |

## 13. Bài tập áp dụng và lời giải

### Bài 1 — Xác định directive đúng

Một client kết nối Nginx và gửi:

1. Request header dang dở trong 20 giây.
2. Body upload có các phần dữ liệu cách nhau 40 giây.
3. Nhận response file nhưng ngừng đọc trong thời gian dài.

Giả sử:

~~~nginx
client_header_timeout 15s;
client_body_timeout 30s;
send_timeout 20s;
~~~

**Đáp án:**

- (1) Có thể bị kết thúc vì header chưa hoàn tất trong 15 giây.
- (2) Có thể bị timeout vì khoảng giữa các lần đọc body vượt 30 giây.
- (3) Có thể bị đóng kết nối khi Nginx không thể ghi response trong khoảng 20 giây.

### Bài 2 — Upload 15 phút có vi phạm timeout 60 giây?

Client upload file lớn trong 15 phút. Mỗi 3 giây đều có dữ liệu mới được Nginx đọc. `client_body_timeout` mặc định 60 giây.

**Đáp án:** không tự động vi phạm chỉ vì tổng thời gian là 15 phút. Directive kiểm soát khoảng giữa các lần đọc body; nếu tiến triển đều trong ngưỡng thì request có thể tiếp tục, miễn không vướng giới hạn khác.

### Bài 3 — Backend chậm hay client chậm?

Nginx trả lỗi sau khi client đã gửi xong request body. Error log ghi `upstream timed out while reading response header from upstream`.

**Đáp án:** giai đoạn đang chờ là backend → Nginx, nên kiểm tra `proxy_read_timeout`, thời gian xử lý backend, database và phụ thuộc. `client_body_timeout` không phải directive phù hợp vì body đã được gửi xong.

### Bài 4 — File tải xuống lớn

Một file 3 GiB cần 12 phút để client tải xong, dữ liệu vẫn được truyền đều mỗi giây. `send_timeout` đặt 30 giây.

**Hỏi:** Nginx có đóng kết nối sau 30 giây không?

**Đáp án:** không chỉ vì tổng thời gian tải là 12 phút. Nếu việc ghi tới client vẫn có tiến triển trong khoảng timeout, kết nối có thể tiếp tục. `send_timeout` không phải deadline tổng download.

### Bài 5 — Phân biệt hai timeout cùng có chữ "send"

~~~nginx
location /api/ {
    proxy_send_timeout 10s;
    send_timeout 30s;
    proxy_pass http://api_backend;
}
~~~

**Đáp án:** `proxy_send_timeout` kiểm soát khoảng giữa các lần ghi request từ Nginx tới upstream; `send_timeout` kiểm soát khoảng giữa các lần ghi response từ Nginx tới client. Cùng chữ "send" nhưng hai đầu kết nối khác nhau.

### Bài 6 — SSE bị ngắt

Backend gửi heartbeat mỗi 20 giây; Nginx cấu hình:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 15s;
    send_timeout 45s;
    proxy_pass http://event_backend;
}
~~~

**Đáp án:** heartbeat cách nhau 20 giây có thể đến muộn hơn `proxy_read_timeout 15s`, khiến Nginx đóng kết nối do upstream không có dữ liệu kịp thời. `send_timeout 45s` là timeout phía client, không sửa được khoảng chờ upstream. Cần điều chỉnh `proxy_read_timeout` hoặc chu kỳ heartbeat và kiểm tra các proxy trung gian.

## 14. Nguyên tắc vận hành

Khi chọn timeout, hãy lần theo **đúng phía đang chờ**:

1. Nginx chưa nhận đủ request header? Xem `client_header_timeout`.
2. Client ngừng gửi request body? Xem `client_body_timeout`.
3. Nginx không ghi được response tới client? Xem `send_timeout`.
4. Nginx không kết nối được backend? Xem `proxy_connect_timeout`.
5. Nginx gửi request tới backend bị chậm? Xem `proxy_send_timeout`.
6. Backend không gửi response kịp? Xem `proxy_read_timeout`.

Sau đó phân biệt **khoảng chờ không tiến triển** với giới hạn kích thước, tốc độ, số kết nối và deadline nghiệp vụ. Chọn giá trị theo từng workload, kiểm tra cấu hình hiệu lực và quan sát log theo route trước khi thay đổi diện rộng.

`client_header_timeout`, `client_body_timeout` và `send_timeout` kiểm soát ba đoạn khác nhau của đường đi HTTP. Khi đặt đúng chỗ, chúng giúp Nginx giải phóng kết nối bị treo, đồng thời vẫn cho phép client hợp lệ gửi upload lớn hoặc nhận response dài nếu dữ liệu tiếp tục tiến triển trong khoảng cho phép.
