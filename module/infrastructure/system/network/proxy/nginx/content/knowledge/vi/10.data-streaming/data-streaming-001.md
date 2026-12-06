# Luồng xử lý request body và response body qua reverse proxy Nginx

## 1. Khi một request đi qua Nginx, dữ liệu di chuyển như thế nào?

Hãy hình dung người dùng tải một video 500 MiB lên ứng dụng qua Nginx. Client gửi HTTP request có phần **request body** chứa dữ liệu video. Backend đọc body, xử lý rồi trả JSON có **response body** mô tả kết quả. Ở một tác vụ khác, backend có thể trả phản hồi từng phần liên tục, chẳng hạn thông báo tiến độ qua Server-Sent Events (SSE).

Đặt Nginx trước backend không chỉ thêm một điểm định tuyến. Nginx trở thành trung gian của **hai luồng dữ liệu khác hướng**:

1. **Request body:** client → Nginx → backend.
2. **Response body:** backend → Nginx → client.

Nginx có thể chuyển dữ liệu theo từng phần khi nhận được hoặc **buffer** (đệm) vào bộ nhớ/tệp tạm trước khi tiếp tục. Vì vậy, backend, client và hệ thống tệp có thể chịu tải rất khác nhau ngay cả khi URL, HTTP status và nội dung cuối cùng không đổi.

Trong module **NETWORK_PROXY_NGINX**, hiểu cơ chế này giúp cấu hình web server và reverse proxy an toàn cho upload, download, API, cache, WebSocket, gRPC, TLS/HTTPS, rate limit, logging và chẩn đoán lỗi trước backend.

**Mục tiêu:** sau bài học, người học có thể giải thích đường đi của body ở cả hai chiều, phân biệt `proxy_request_buffering` và `proxy_buffering`, chọn cấu hình cho upload lớn và SSE, dự đoán tác động của client chậm, timeout và tệp tạm, rồi kiểm chứng trên Nginx và backend.

## 2. Phân biệt header, body và các chặng kết nối

Một HTTP request có **request line hoặc pseudo-headers**, các header và có thể có body. Body thường có trong POST/PUT/PATCH, nhưng phương thức HTTP không tự quyết định request có body hay không. Response có status, header và có thể có body.

Ví dụ request:

~~~http
POST /api/files HTTP/1.1
Host: app.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[1 MiB dữ liệu nhị phân]
~~~

Ví dụ response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"file-42","status":"stored"}
~~~

Các ví dụ HTTP trên là sơ đồ đọc hiểu, không phải tệp có thể gửi trực tiếp bằng cách sao chép nguyên chuỗi `[1 MiB ...]`.

### Hai kết nối, không phải một đường ống trong suốt

~~~mermaid
flowchart LR
    C["Client"] -->|"Request headers + body"| N["Nginx reverse proxy"]
    N -->|"Request upstream"| B["Backend application"]
    B -->|"Response headers + body"| N
    N -->|"Response client"| C
    N --- M["RAM buffers / temporary files (khi được dùng)"]
~~~

Nginx quản lý kết nối client → Nginx và kết nối Nginx → backend. Hai chặng có thể dùng các phiên bản HTTP, TCP connection và cấu hình timeout khác nhau. HTTPS ở chặng client không tự động đồng nghĩa kết nối tới backend cũng dùng HTTPS.

**Không nhầm các khái niệm sau:**

| Khái niệm | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| Request buffering | Giữ/đọc request body ở Nginx trước hoặc trong lúc gửi upstream | Response buffering |
| Response buffering | Giữ một phần hoặc nhiều phần response từ upstream trước khi gửi client | Caching |
| Streaming | Truyền dần theo tiến độ nhận dữ liệu | Bắt buộc một TCP packet cho mỗi phần ứng dụng gửi |
| HTTP chunked transfer encoding | Cách đóng khung body khi HTTP/1.1 không biết độ dài trước | Tắt buffer của Nginx |
| HTTP/2 DATA frames | Cách truyền body trong HTTP/2 | Cơ chế `Transfer-Encoding: chunked` của HTTP/1.1 |
| Cache | Lưu response để phục vụ request sau theo chính sách | Bộ đệm tạm của request/response hiện tại |
| `sendfile` | Cơ chế tối ưu gửi file từ hệ thống tệp trong một số trường hợp | Tự động thay thế toàn bộ xử lý proxy body |

Một response có thể dùng chunked encoding **mà vẫn đang được Nginx buffer**. Ngược lại, response có `Content-Length` vẫn có thể được chuyển dần. Muốn biết buffering có bật hay không phải đọc directive và quan sát hành vi, không chỉ nhìn header.

## 3. Luồng request body mặc định: client đến upstream

### 3.1. `proxy_request_buffering on`

Với HTTP proxy, `proxy_request_buffering` mặc định là `on` trên các bản Nginx hỗ trợ directive này. Về mặt nguyên tắc, Nginx **đọc toàn bộ request body từ client trước khi bắt đầu gửi body đó tới upstream**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: Request headers
    C->>N: Body phần 1
    C->>N: Body phần 2
    Note over N: Đệm body trong RAM/tệp tạm nếu cần
    C->>N: Body phần cuối
    N->>B: Request headers + body
    B-->>N: Response
    N-->>C: Response
~~~

Ưu điểm:

- Backend không cần giữ kết nối nhận body từ một client Internet chậm trong suốt thời gian upload.
- Nginx có thể hấp thụ tốc độ upload không đều và gửi body tới backend nhanh hơn nếu mạng nội bộ nhanh.
- Có thể thuận lợi cho một số tình huống cần thử backend khác trước khi body đã được truyền sang upstream, nhưng retry thực tế vẫn bị ràng buộc bởi phương thức, trạng thái request và chính sách Nginx.

Nhược điểm:

- Request body lớn có thể dùng bộ nhớ và **file tạm** trên máy Nginx.
- Backend thường bắt đầu nhận body muộn hơn, gây thêm thời gian trước khi ứng dụng có thể xử lý từng chunk.
- Đĩa chậm, đầy dung lượng hoặc quyền tệp tạm sai có thể làm upload thất bại ngay tại tầng proxy.

**Điểm tinh tế:** `proxy_request_buffering on` không có nghĩa toàn bộ body luôn ở RAM. Nginx dùng buffer trong bộ nhớ rồi có thể ghi ra file tạm khi body vượt khả năng chứa trong buffer thích hợp.

### 3.2. `proxy_request_buffering off`

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Ở chế độ này Nginx **không cố đọc trọn request body trước khi bắt đầu gửi lên backend**. Khi dữ liệu đến từ client, Nginx có thể chuyển tiếp dần sang upstream. Điều này hữu ích nếu backend hỗ trợ đọc body theo luồng, cần xử lý sớm hoặc client gửi tệp rất lớn.

Tuy nhiên:

- Backend sẽ phải giữ kết nối trong thời gian client upload; client rất chậm có thể làm tăng số kết nối và tài nguyên đang mở trên backend.
- Khi Nginx đã bắt đầu gửi request body sang một backend, request đó **không thể đơn giản chuyển tiếp sang backend khác** nếu upstream gặp lỗi. Cần cân nhắc khả năng retry.
- Không bảo đảm mọi byte luôn đi thẳng không qua RAM hoặc không có độ trễ; TLS, HTTP framing, socket buffers và filter vẫn tồn tại.
- Với request gốc dùng HTTP/1.1 **chunked transfer encoding**, Nginx có điều kiện xử lý riêng: nếu giao thức proxy upstream không đáp ứng yêu cầu, body vẫn có thể bị buffer dù directive là `off`. Khai báo `proxy_http_version 1.1;` rõ ràng là thực hành hữu ích cho kịch bản HTTP/1.1 streaming request.

**Streaming request chỉ thật sự có ý nghĩa khi backend có khả năng đọc body theo luồng.** Nếu framework backend tự đọc hết body vào RAM rồi mới xử lý, ta mới chỉ chuyển điểm chịu áp lực từ Nginx sang ứng dụng.

## 4. Luồng response body: upstream về client

### 4.1. `proxy_buffering on`

Đối với HTTP proxy thông thường, `proxy_buffering` mặc định là `on`. Nginx cố đọc phản hồi từ backend sớm nhất có thể, giữ dữ liệu trong các buffer đã cấu hình và, khi cần, ghi một phần vào tệp tạm.

~~~mermaid
sequenceDiagram
    participant B as Backend nhanh
    participant N as Nginx buffer
    participant C as Client chậm
    B-->>N: Response headers
    B-->>N: Body phần 1
    B-->>N: Body phần 2
    Note over N: RAM buffers; có thể ghi tệp tạm
    N-->>C: Trả dần theo tốc độ client
    B-->>N: Body còn lại
    N-->>C: Trả nốt dữ liệu đã nhận
~~~

Tác dụng chính là **tách tốc độ của backend khỏi tốc độ đọc của client**. Backend có thể gửi response xong và giải phóng tài nguyên trong khi Nginx tiếp tục chuyển dữ liệu cho client chậm.

Mặt trái:

- Tiêu thụ RAM cho các response đồng thời.
- Có thể dùng đĩa nếu response lớn hơn bộ đệm và tính năng ghi tạm cho phép.
- Các phần nhỏ được ứng dụng phát ra có thể đến client muộn hơn, gây hại cho SSE hoặc các phản hồi yêu cầu cập nhật tức thời.

### 4.2. `proxy_buffering off`

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Khi buffering bị tắt, Nginx chuyển response tới client theo tiến độ nhận dữ liệu từ backend, thay vì chủ động đọc hết phản hồi vào các response buffer lớn. Nó vẫn dùng những vùng nhớ cần thiết để nhận, phân tích và gửi dữ liệu; **`off` không có nghĩa zero-buffer hoặc zero-copy**.

Đặc điểm:

- Có thể giảm độ trễ giữa lúc backend tạo một phần body và lúc client nhận được phần đó.
- Hữu ích cho SSE, một số kiểu chunked response hoặc endpoint cần truyền dữ liệu tuần tự.
- Nếu client đọc chậm, áp lực ngược có thể lan từ client → Nginx → backend; kết nối upstream có thể phải mở lâu hơn.
- Không nên bật `off` cho mọi route chỉ vì chữ “streaming” nghe có vẻ nhanh hơn. Với response thông thường và client chậm, buffering `on` có thể giúp giải phóng kết nối backend sớm hơn.

### 4.3. Hai cấu hình body buffering độc lập

| `proxy_request_buffering` | `proxy_buffering` | Hành vi chủ yếu |
| --- | --- | --- |
| `on` | `on` | Đệm request trước khi gửi backend; đọc/đệm response để tách backend khỏi client chậm |
| `off` | `on` | Có thể chuyển request body dần; response vẫn được buffer |
| `on` | `off` | Request được đệm; response có thể chảy dần tới client |
| `off` | `off` | Cả hai hướng ưu tiên chuyển tiếp dần; backend nhạy hơn với client chậm |

Không có tổ hợp nào luôn tốt nhất. Phải chọn theo **loại dữ liệu, nhu cầu latency, quy mô kết nối, tốc độ client, khả năng backend và tài nguyên proxy**.

## 5. Bộ nhớ, tệp tạm và áp lực tài nguyên

### 5.1. Các directive thường dùng

| Directive | Chiều xử lý | Ý nghĩa thực tế |
| --- | --- | --- |
| `client_max_body_size` | Client → Nginx | Giới hạn kích thước request body; vượt ngưỡng có thể nhận HTTP 413 |
| `client_body_buffer_size` | Client → Nginx | Quy mô buffer dùng khi đọc request body |
| `client_body_temp_path` | Client → Nginx | Nơi đặt tệp tạm cho request body khi cần |
| `proxy_request_buffering` | Nginx → backend | Chọn đọc trước toàn bộ request body hay chuyển tiếp khi nhận |
| `proxy_buffering` | Backend → Nginx → client | Chọn chế độ đọc/đệm response |
| `proxy_buffer_size` | Backend → Nginx | Kích thước vùng đọc phần đầu response, thường chứa response headers |
| `proxy_buffers` | Backend → Nginx | Số lượng/kích thước buffer cho response |
| `proxy_busy_buffers_size` | Backend → client | Giới hạn phần buffer đang bận gửi khi buffering bật |
| `proxy_temp_path` | Backend → Nginx | Thư mục file tạm chứa response khi cần |
| `proxy_max_temp_file_size` | Backend → Nginx | Giới hạn kích thước tệp tạm response trong các trường hợp áp dụng |

Các giá trị này không phải cách trực tiếp giới hạn tổng lượng RAM/đĩa trên mọi request đang hoạt động. Còn có số worker, số kết nối, cache, hệ thống tệp, TLS buffers và các module khác.

### 5.2. Ví dụ kiểm soát upload lớn

~~~nginx
# Đoạn này nằm trong HTTP server của hệ thống thử nghiệm.
location /api/upload/ {
    client_max_body_size 200m;
    client_body_buffer_size 128k;

    proxy_request_buffering on;
    proxy_connect_timeout 5s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Đoạn trên ưu tiên **Nginx nhận và đệm body trước khi chuyển cho backend**. Với file 150 MiB, không thể kết luận Nginx giữ 150 MiB trong RAM chỉ vì body dưới `client_max_body_size`. Nginx có thể ghi body ra tệp tạm; cần dự trù dung lượng đĩa và quyền ghi.

`client_max_body_size 200m` là giới hạn tại proxy, không phải cam kết ứng dụng tiếp nhận body 200 MiB: backend, framework và storage vẫn có thể đặt ngưỡng thấp hơn. Trên những client nhất định, Nginx có thể từ chối sớm dựa trên độ dài đã khai báo hoặc trong lúc nhận dữ liệu.

Nếu muốn thử streaming thay vì buffering, có thể đổi riêng:

~~~nginx
location /api/upload/ {
    client_max_body_size 200m;
    proxy_request_buffering off;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Đây là **hai phương án thay thế nhau**, không đặt hai `location /api/upload/` trùng nhau vào cùng một virtual host. Hãy thử với backend thật để so sánh thời gian backend bắt đầu nhận body, số kết nối và tải RAM/đĩa.

### 5.3. Ví dụ response buffering cho download

~~~nginx
location /downloads/ {
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_temp_path /var/cache/nginx/proxy_temp;
    proxy_max_temp_file_size 256m;

    proxy_pass http://127.0.0.1:8080;
}
~~~

Ví dụ minh họa cách chọn buffer và thư mục tệp tạm, không phải thông số chuẩn cho mọi workload. Thư mục tạm phải tồn tại và có quyền ghi theo môi trường; phải đo memory, disk I/O và lưu lượng đồng thời trước khi áp dụng vào production.

`proxy_max_temp_file_size` giới hạn tệp tạm trong những trường hợp áp dụng, **không phải giới hạn kích thước response HTTP**: một download lớn hơn vẫn có thể tiếp tục được chuyển theo tiến độ đọc/ghi và khả năng backpressure. Với response được cache hoặc các mô-đun khác, cơ chế đệm có thể có điều kiện riêng.

### 5.4. Temp file không giống proxy cache

Tệp tạm phục vụ **request hoặc response đang xử lý**. Proxy cache lưu response để phục vụ các request khác theo chính sách. Một cấu hình có `proxy_buffering on` không có nghĩa response tự động được cache; muốn cache cần `proxy_cache_path`, `proxy_cache` và các quy tắc phù hợp.

Ngược lại, khi endpoint chứa cookie, token, dữ liệu tài khoản hoặc tài nguyên cá nhân, không nên bật shared proxy cache tùy tiện. Bảo vệ nội dung tạm trên đĩa cũng cần quyền file, chính sách dọn dẹp và an toàn lưu trữ phù hợp.

## 6. SSE: luồng response cần đến client sớm

**Server-Sent Events (SSE)** là phản hồi HTTP kéo dài, thường dùng `Content-Type: text/event-stream`, trong đó backend gửi nhiều sự kiện liên tiếp cho client qua một response. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"percent":10}

event: progress
data: {"percent":30}

~~~

Những dòng trống phân tách các event. Trong thực tế response còn tiếp tục mở và có thể gửi heartbeat để duy trì kết nối.

Nếu Nginx đệm response theo chế độ thông thường, nhiều event nhỏ có thể chỉ đến client sau khi buffer tích lũy đủ dữ liệu hoặc khi backend kết thúc response. Với SSE, điều đó làm mất tính cập nhật gần thời gian thực.

### 6.1. Cấu hình Nginx cho route SSE

~~~nginx
# Đặt bên trong HTTP server.
location /events/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;

    proxy_pass http://127.0.0.1:8080;
}
~~~

Điểm quan trọng:

- `proxy_buffering off;` giúp Nginx chuyển các phần response tới client mà không chủ động gom vào những response buffer lớn.
- `proxy_cache off;` tránh dùng cache proxy ở route event, kể cả khi ở cấp cha có cấu hình cache.
- `proxy_read_timeout 90s;` là khoảng chờ **giữa các lần đọc từ upstream**; nếu backend không gửi dữ liệu quá khoảng này, Nginx có thể ngắt kết nối.
- Backend nên gửi heartbeat định kỳ nếu kết nối có thể im lặng lâu. Ví dụ trong SSE, một dòng comment bắt đầu bằng dấu `:` và kết thúc bằng dòng trống có thể dùng làm heartbeat.
- Backend cần **flush** dữ liệu sau khi phát event. Nếu framework, middleware, gzip, CDN hoặc một proxy trước/sau vẫn buffer, chỉ đổi Nginx không đủ để event đến đúng thời điểm.

Nếu Nginx đặt sau nhiều proxy, kiểm tra từng tầng: không có đảm bảo rằng một lần ghi của ứng dụng sẽ biến thành đúng một packet trên TCP hoặc một event được client nhìn thấy ngay lập tức.

### 6.2. Header `X-Accel-Buffering`

Ứng dụng có thể trả header điều khiển buffering ở Nginx:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache
~~~

Khi Nginx xử lý header này theo hành vi thông thường, `X-Accel-Buffering: no` yêu cầu tắt buffering cho response tương ứng. Cơ chế này có thể bị vô hiệu hóa nếu cấu hình `proxy_ignore_headers` bỏ qua `X-Accel-Buffering`; cần kiểm tra Nginx hiện dùng.

Hai hướng quản lý có thể dùng:

1. **Tại Nginx:** đặt `proxy_buffering off` cho location SSE đã biết.
2. **Tại backend:** trả `X-Accel-Buffering: no` cho một số response streaming trong location có hành vi đa dạng.

Nếu ứng dụng vừa trả JSON thông thường vừa trả SSE dưới các route khác nhau, cấu hình tách location dễ đọc và dễ kiểm tra hơn việc tắt buffering toàn bộ API.

### 6.3. Phân biệt SSE với WebSocket và gRPC

| Loại lưu lượng | Đặc điểm | Điều cần kiểm tra ở Nginx |
| --- | --- | --- |
| SSE | Một HTTP response nhiều sự kiện từ server về client | Response buffering, heartbeat, idle timeout, cache/filter |
| WebSocket | Kết nối được upgrade, trao đổi hai chiều sau handshake | `Upgrade`/`Connection`, timeout, backend hỗ trợ; không coi là một SSE response |
| gRPC streaming | Stream message trên HTTP/2 và giao thức gRPC | `grpc_pass`, HTTP/2, timeout/buffer theo module gRPC, application flow control |
| File download | Thường một response hữu hạn, có thể lớn | Client chậm, response buffers, temp file, range request tùy ứng dụng |

Không áp dụng máy móc `proxy_request_buffering` hoặc `proxy_buffering` của **HTTP proxy module** cho `grpc_pass` như thể toàn bộ directive và hành vi là một. Module gRPC có những directive và quy tắc riêng.

## 7. Backpressure: khi một bên nhanh hơn bên kia

**Backpressure** là việc bên nhận chậm làm bên gửi phải giảm tốc hoặc đợi. Trong reverse proxy, backpressure có thể xảy ra ở cả hai chiều:

| Tình huống | Buffering có thể giúp gì? | Nếu stream trực tiếp? |
| --- | --- | --- |
| Client upload chậm, backend xử lý nhanh | Nginx có thể nhận hết body rồi mới chiếm tài nguyên backend | Backend giữ kết nối chờ từng phần từ client |
| Backend gửi response nhanh, client download chậm | Nginx đọc trước và đệm để giải phóng backend sớm | Backend có thể bị làm chậm do client đọc chậm |
| Backend phát SSE mỗi 2 giây, client cần cập nhật ngay | Buffering lớn có thể gây trễ event | Tắt response buffering có thể giảm trễ |
| Đồng thời nhiều upload lớn | Buffering giảm thời gian chiếm backend nhưng tăng chi phí temp disk | Ít nhu cầu lưu trữ tại Nginx hơn nhưng tăng số kết nối đang hoạt động tại backend |

Không có lựa chọn miễn phí: chuyển gánh nặng từ RAM/đĩa Nginx sang tài nguyên kết nối/backend là **một trade-off kiến trúc**. Khi nhiều client gửi/chờ chậm, cần thiết kế giới hạn kết nối, rate limit, timeout và số lượng worker phù hợp ở từng tầng.

### Bài toán kinh điển: một client download rất chậm

Giả sử backend tạo response 50 MiB trong một giây, nhưng client chỉ nhận được 100 KiB mỗi giây. Nếu `proxy_buffering on`, Nginx có thể nhận response nhanh rồi từ từ gửi client, đổi lại cần chỗ giữ dữ liệu (RAM/file tạm). Nếu `proxy_buffering off`, Nginx có thể đẩy áp lực ngược tới backend; backend cần giữ kết nối lâu hơn.

Đây là mô hình giải thích, không phải thời gian đo thực tế: HTTP/TCP flow control, buffer hệ điều hành, giới hạn tệp tạm, khả năng network và cách ứng dụng ghi response đều ảnh hưởng kết quả.

## 8. Timeout là khoảng chờ giữa các thao tác, không phải tổng thời gian

Khi truyền một body lớn hoặc response kéo dài, nhiều lỗi `408`, `502`, `504` hoặc kết nối bị ngắt có nguồn từ các ngưỡng chờ khác nhau.

| Directive | Chặng | Điều nó theo dõi |
| --- | --- | --- |
| `client_body_timeout` | Client → Nginx | Khoảng chờ giữa các lần đọc request body từ client |
| `client_header_timeout` | Client → Nginx | Khoảng chờ nhận header request |
| `proxy_connect_timeout` | Nginx → backend | Khoảng thời gian cho việc thiết lập kết nối upstream |
| `proxy_send_timeout` | Nginx → backend | Khoảng chờ giữa hai lần ghi request sang upstream |
| `proxy_read_timeout` | Backend → Nginx | Khoảng chờ giữa hai lần đọc response từ upstream |
| `send_timeout` | Nginx → client | Khoảng chờ giữa các lần ghi dữ liệu tới client |

Các timeout thường không phải bộ đếm tổng từ khi request bắt đầu đến khi kết thúc. Ví dụ, một SSE kéo dài hàng giờ có thể hoạt động khi backend tiếp tục phát heartbeat trước khi hết `proxy_read_timeout`. Nhưng nếu backend im lặng vượt ngưỡng, Nginx có thể đóng kết nối dù session nghiệp vụ vẫn còn hiệu lực.

Một request upload lớn cũng có thể gặp nhiều vấn đề độc lập:

- Client gửi quá chậm, vượt `client_body_timeout`.
- Nginx đã bắt đầu gửi body lên upstream nhưng upstream đọc chậm, vượt `proxy_send_timeout`.
- Backend nhận xong request nhưng mất lâu giữa hai lần gửi response, vượt `proxy_read_timeout`.
- Client không đọc response khiến `send_timeout` kích hoạt.

**Không nâng mọi timeout lên một giờ để chữa mọi lỗi**. Hãy xác định chặng đang bị chậm và lý do tại client, Nginx, mạng hay backend.

## 9. Đọc log để phân biệt “chậm upload” và “chậm backend”

Nginx có thể ghi nhận thời gian từ đầu request tới khi hoàn tất, thời gian kết nối upstream và thời gian nhận response. Ví dụ khai báo tại context `http`:

~~~nginx
log_format body_flow
    '$remote_addr "$request" status=$status '
    'request_length=$request_length bytes_sent=$bytes_sent '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time';
~~~

Trong HTTP `server`:

~~~nginx
access_log /var/log/nginx/body-flow.log body_flow;
~~~

| Biến | Ý nghĩa |
| --- | --- |
| `$request_length` | Độ dài request tính theo cách Nginx ghi nhận, gồm request line, headers và body; không chỉ body |
| `$bytes_sent` | Tổng byte gửi đến client trong response theo định nghĩa biến |
| `$request_time` | Thời gian xử lý toàn request tại Nginx |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream |
| `$upstream_header_time` | Thời gian đến khi nhận response header từ upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream theo đo lường Nginx |
| `$upstream_status` | Mã status từ upstream khi có |

Lưu ý:

1. `$request_time` bao gồm nhiều giai đoạn; lớn hơn `$upstream_response_time` **không tự động chứng minh** lỗi nằm ở client upload.
2. Khi Nginx thử nhiều backend hoặc qua nhiều upstream, các biến upstream có thể có **nhiều giá trị**; không được đọc như một số duy nhất.
3. Những con số thời gian một mình không nói được có bao nhiêu phần body đã được đệm. Muốn chắc, cần log và đo ở backend: lúc nhận header, lúc đọc được chunk đầu tiên, lúc nhận chunk cuối, lúc flush response.
4. Không ghi trực tiếp toàn bộ request body, authorization token, cookie hay nội dung nhạy cảm vào log chẩn đoán.

### Cách đọc một tình huống

Giả sử một request upload mất 50 giây tại Nginx nhưng backend chỉ báo xử lý khoảng 1 giây. Với `proxy_request_buffering on`, có thể client mất nhiều thời gian tải body tới Nginx rồi Nginx gửi lên backend nhanh. Tuy nhiên còn phải kiểm tra kết nối, chờ, ghi tệp tạm và cách ứng dụng đo thời gian để kết luận.

Ngược lại, nếu SSE mỗi event đến client sau vài chục giây mặc dù backend flush mỗi giây, hãy kiểm tra `proxy_buffering`, response headers, gzip/middleware và các proxy trung gian trước khi chỉnh `proxy_read_timeout`.

## 10. Thực hành kiểm chứng từng chiều truyền

### 10.1. Chuẩn bị mô hình lab

Giả sử:

- Nginx lắng nghe `127.0.0.1:8088` với `server_name lab.example.test`.
- Backend nghe HTTP `127.0.0.1:9000`.
- Backend có endpoint `POST /upload` đọc body và ghi thời điểm chunk đầu/cuối.
- Backend có endpoint `GET /events` phát SSE mỗi hai giây.
- Đây là môi trường thử nghiệm, không phải dịch vụ production.

Trong context `http`, tạo upstream:

~~~nginx
upstream lab_backend {
    server 127.0.0.1:9000;
}
~~~

Trong cùng context `http`, khai báo một HTTP server:

~~~nginx
server {
    listen 127.0.0.1:8088;
    server_name lab.example.test;

    client_max_body_size 200m;
    client_body_timeout 30s;

    location /upload {
        proxy_request_buffering off;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }

    location /events {
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 90s;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_pass http://lab_backend;
    }
}
~~~

Đây là cấu hình **có điều kiện**: backend cần cung cấp đúng endpoint, mạng loopback hoạt động và vị trí chèn cấu hình đúng. Nếu cấu hình chính đã có `http { ... }`, đặt hai đoạn `upstream` và `server` vào trong khối đó, không lồng thêm `http`.

### 10.2. Thử request body

Với file thử nghiệm có sẵn trong môi trường lab:

~~~bash
curl -i --http1.1 \
  --resolve lab.example.test:8088:127.0.0.1 \
  --data-binary @sample.bin \
  -H "Content-Type: application/octet-stream" \
  http://lab.example.test:8088/upload
~~~

Thử một lần với `proxy_request_buffering off`, một lần với `on`, và ghi nhận:

- Thời điểm client bắt đầu upload.
- Thời điểm backend nhận request body phần đầu và phần cuối.
- Tổng thời gian request và trạng thái response.
- Có phát sinh tệp tạm ở thư mục Nginx hay không.
- Backend có giữ kết nối lâu hơn khi client chậm hay không.

Muốn mô phỏng upload chậm trong lab, có thể dùng giới hạn tốc độ truyền của `curl`:

~~~bash
curl -i --http1.1 --limit-rate 100k \
  --resolve lab.example.test:8088:127.0.0.1 \
  --data-binary @sample.bin \
  http://lab.example.test:8088/upload
~~~

Tham số `--limit-rate` giới hạn tốc độ truyền của công cụ, không thay thế bộ tạo tải chính xác. File `sample.bin` là file thử nghiệm do người học chuẩn bị; tránh dùng dữ liệu thật có chứa thông tin nhạy cảm.

### 10.3. Thử response SSE

~~~bash
curl -i -N --http1.1 \
  --resolve lab.example.test:8088:127.0.0.1 \
  http://lab.example.test:8088/events
~~~

`-N` (`--no-buffer`) tắt buffering đầu ra của chính `curl`; nếu không có nó, kết quả trên terminal có thể đến muộn dù proxy và backend đã gửi sớm.

Thử so sánh `proxy_buffering on` và `off`, ghi thời điểm backend flush từng event và thời điểm `curl` in ra. Nếu không có khác biệt, điều đó không chứng minh directive vô tác dụng: event đủ lớn, điều kiện bộ đệm, response headers hoặc những filter/proxy khác có thể ảnh hưởng kết quả.

**Thứ tự xác minh khi thay cấu hình:**

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` cho biết phiên bản và cách build; `nginx -t` kiểm tra cấu hình; `nginx -T` in cấu hình đã include, có thể chứa thông tin nội bộ nên cần bảo vệ đầu ra. Ví dụ lệnh dùng binary/cấu hình mặc định: nếu lab chạy bằng prefix hoặc file cấu hình riêng, phải truyền đúng tùy chọn `-p` và `-c` khi kiểm tra, không vô tình kiểm tra nhầm bản production.

Chỉ reload dịch vụ thử nghiệm sau khi `nginx -t` thành công và chắc chắn đang tác động tới đúng tiến trình. Không cần chạy Nginx thật để hoàn thành bài tập trên giấy về lý thuyết buffering.

## 11. Upload, download, SSE, WebSocket: chọn cấu hình có chủ đích

| Workload | Cách bắt đầu cân nhắc | Vì sao |
| --- | --- | --- |
| Form/API JSON nhỏ | Mặc định request/response buffering của HTTP proxy | Đơn giản, giúp tách client chậm khỏi backend |
| Upload file lớn, backend nhận xong mới xử lý | Có thể giữ request buffering `on` nếu tài nguyên temp disk đủ | Backend không bị giữ bởi client chậm |
| Upload file lớn, backend xử lý dần theo chunk | Cân nhắc `proxy_request_buffering off` và giao thức upstream phù hợp | Giảm thời gian chờ trước khi backend xử lý, đổi lại backpressure |
| Tệp tải xuống lớn, nhiều client chậm | Cân nhắc response buffering `on` và dung lượng RAM/đĩa | Backend có thể gửi nhanh rồi giải phóng kết nối |
| SSE / dữ liệu sự kiện từng phần | Thường tắt response buffering và proxy cache cho route đó | Event có cơ hội đến client sớm |
| WebSocket | Dùng cấu hình upgrade và timeout riêng | WebSocket sau handshake không phải một HTTP response body thông thường |
| gRPC streaming | Dùng `grpc_pass` và cấu hình theo module gRPC | HTTP/2 và message framing có cơ chế riêng |
| Endpoint riêng tư có response theo user | Hạn chế shared cache; bảo vệ temp/log | Tránh lộ dữ liệu giữa các phiên |

**Tắt buffer không đồng nghĩa tăng thông lượng.** Nó chủ yếu thay đổi **khi nào dữ liệu được chuyển**, ở đâu gánh bộ nhớ/đĩa và tác động của client chậm lên backend. Việc chọn cần dựa trên số đo p95/p99, số kết nối đồng thời, thời gian đến byte/event đầu tiên và tài nguyên host.

## 12. Các lỗi thường gặp và cách phân tích

| Hiện tượng | Khả năng cần kiểm tra | Bước chẩn đoán |
| --- | --- | --- |
| Upload bị trả `413` | `client_max_body_size` tại Nginx hoặc giới hạn khác | Xem effective server/location; kiểm tra body size và giới hạn backend |
| Nginx log có lỗi ghi tệp tạm | Đĩa đầy, thiếu quyền, temp path sai | Kiểm tra thông báo error log, mount, quyền và disk usage |
| Upload lớn làm backend nhiều kết nối treo | Request streaming từ client chậm | Xem `proxy_request_buffering`, thời gian đọc body và limits |
| Tốc độ upload tốt nhưng backend bắt đầu nhận rất muộn | Request buffering `on` hoặc một tầng khác đệm | Đo lúc backend nhận chunk đầu tiên; xem temp file và framework |
| SSE nhiều event đến một lúc | Response buffering ở Nginx, ứng dụng hoặc proxy khác | Xem `proxy_buffering`, `X-Accel-Buffering`, flush, gzip và `curl -N` |
| SSE bị ngắt sau thời gian im lặng | `proxy_read_timeout` hoặc idle timeout ở tầng khác | Gửi heartbeat, kiểm tra timeout từng chặng |
| Download chậm dùng nhiều đĩa | Response buffer/temp file khi client chậm | Xem `proxy_temp_path`, buffer settings, số client |
| Download streaming làm tăng thời gian kết nối backend | `proxy_buffering off` và client chậm | Đo số kết nối và upstream response time |
| Upload bị `502/504` | Backend đóng sớm, không đọc body, kết nối hoặc timeout | Xem error log, app log và timeout giữa các thao tác |
| Nginx báo `499` trong access log | Client đóng kết nối sớm | Xem client timeout/hủy request, tốc độ và server-side work |
| Một request upload bị xử lý hai lần | Retry tại client/proxy hoặc ứng dụng không idempotent | Xem request ID, retry policy, idempotency key ở ứng dụng |

### Giới hạn của retry với streaming

Nếu Nginx đã chuyển một phần body của request lên backend, việc đổi sang một backend khác không đơn giản như gửi lại headers; phải xét liệu body còn có thể phát lại không, liệu nghiệp vụ đã tạo tác dụng phụ chưa và chính sách `proxy_next_upstream`. Không bật retry mù quáng đối với POST tạo đơn hàng hoặc upload có side effect. Ứng dụng cần thiết kế idempotency hoặc cơ chế kiểm soát trạng thái nếu yêu cầu thao tác chỉ thực hiện một lần.

### Client ngắt kết nối giữa chừng

Client có thể hủy upload hoặc đóng tab khi đang download. Nginx thường không thể gửi response hoàn chỉnh cho client đã đóng kết nối. Các cơ chế như `proxy_ignore_client_abort` có thể thay đổi việc Nginx tiếp tục giữ kết nối upstream trong một số trường hợp, nhưng đó không phải lựa chọn mặc định cho mọi route. Cần quyết định theo tính chất tác vụ, bảo vệ tài nguyên và khả năng hoàn tất hoặc hủy công việc ở ứng dụng.

## 13. Bài tập ứng dụng

### Bài 1 — Chọn chiều buffering

Xét ba tình huống:

1. Một API nhận file 80 MiB từ client di động, backend chỉ bắt đầu parse sau khi nhận đủ file.
2. Một dịch vụ trả sự kiện tiến độ mỗi giây trong response mở liên tục.
3. Backend trả file 200 MiB rất nhanh, nhưng có nhiều client tải bằng đường truyền chậm.

**Gợi ý đáp án:**

- (1) Request buffering `on` có thể phù hợp để bảo vệ backend trước upload chậm; tính dung lượng temp file và giới hạn body.
- (2) Response buffering `off` thường phù hợp hơn cho SSE, kết hợp `proxy_read_timeout`, heartbeat và loại bỏ buffering/cache ở các tầng liên quan.
- (3) Response buffering `on` có thể giảm thời gian backend bị giữ kết nối; phải theo dõi RAM/disk khi số client tăng.

### Bài 2 — Giải thích luồng chậm

Một request upload từ client mất 70 giây. Nginx log `request_time` khoảng 71 giây; ứng dụng chỉ mất 0,8 giây kể từ khi bắt đầu nhận body đến khi trả response. Kết luận chắc chắn được không rằng backend rất nhanh và mọi phần còn lại chỉ do mạng client?

**Đáp án:** chưa đủ. Với `proxy_request_buffering on`, Nginx có thể đã đệm body trước khi backend bắt đầu nhận. Nhưng thời gian cũng có thể đến từ ghi file tạm, chờ upstream, chờ response tới client hoặc cách ghi log/thời gian của ứng dụng. Cần đối chiếu `upstream_connect_time`, `upstream_response_time`, backend trace và thời điểm nhận body để phân tách.

### Bài 3 — Đọc cấu hình và dự đoán hành vi

Giả sử ba location nằm trong cùng HTTP server:

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://backend;
}

location /api/report/ {
    proxy_buffering on;
    proxy_pass http://backend;
}

location /api/events/ {
    proxy_buffering off;
    proxy_read_timeout 90s;
    proxy_pass http://backend;
}
~~~

Hãy trả lời:

1. Location nào cho phép Nginx bắt đầu chuyển request body tới backend khi client còn đang gửi?
2. Location nào chủ động đệm response để giảm phụ thuộc backend vào tốc độ đọc client?
3. Location nào phù hợp nhất làm điểm khởi đầu cho SSE?
4. Nếu Nginx còn có `proxy_buffering on` ở cấp `http`, liệu dòng `proxy_buffering off` ở location event có hiệu lực không?

**Đáp án:** (1) `/api/upload/` (trong điều kiện giao thức và client phù hợp); (2) `/api/report/`; (3) `/api/events/`; (4) có, với directive có thể kế thừa này, cấu hình tại location ghi đè giá trị ở cấp cha. Tuy nhiên, một proxy hoặc module khác vẫn có thể buffer nên phải kiểm tra hành vi thực tế.

### Bài 4 — Thiết kế kiểm thử SSE

Backend gửi một event lúc giây 0, 2, 4, 6 và giữ response mở. Người kiểm thử dùng `curl -N` tới Nginx nhưng chỉ thấy cả bốn event khi kết nối kết thúc.

**Hướng kiểm tra:** backend có flush sau mỗi event không? Response có `Content-Type: text/event-stream` và `X-Accel-Buffering: no` hay route đã cấu hình `proxy_buffering off` chưa? Có proxy/CDN hoặc compression middleware nào buffer không? Nginx có đang đọc đúng file cấu hình vừa sửa không? Chỉ sau khi kiểm tra các yếu tố này mới nên điều chỉnh buffer hoặc timeout.

## 14. Nguyên tắc vận hành cần nhớ

1. **Request body và response body là hai chiều độc lập.** `proxy_request_buffering` và `proxy_buffering` điều khiển hai hành vi khác nhau.
2. **Buffer giúp tách tốc độ giữa hai phía**, nhưng có chi phí RAM/đĩa và có thể tạo độ trễ cho nội dung phát từng phần.
3. **Streaming giúp chuyển dữ liệu sớm**, nhưng làm backend chịu ảnh hưởng trực tiếp hơn từ client chậm và hạn chế cơ hội retry sau khi body đã được gửi.
4. **SSE cần cả chuỗi thực sự chuyển dần:** ứng dụng flush, Nginx/proxy không đệm vô ý, có heartbeat và timeout phù hợp.
5. **Chunked encoding và HTTP/2 framing không chứng minh buffering đã tắt.** Giao thức vận chuyển, module proxy và cách ứng dụng tạo dữ liệu là các yếu tố khác nhau.
6. **Kiểm tra trên từng chặng:** cấu hình có hiệu lực, thời gian nhận chunk đầu/cuối tại backend, log Nginx, tốc độ client, bộ nhớ/đĩa và mã lỗi.

Khi thay đổi một endpoint từ truyền body nhỏ sang upload hàng trăm MiB hoặc response streaming lâu dài, câu hỏi đúng không chỉ là "Nginx proxy được chưa?" mà là **ai đang giữ dữ liệu, giữ trong bao lâu, dùng tài nguyên nào, ai chịu áp lực khi phía kia chậm và chuyện gì xảy ra nếu kết nối đứt giữa chừng**. Trả lời được năm câu hỏi đó là nền tảng để vận hành reverse proxy đáng tin cậy và giữ đúng hành vi của ứng dụng.
