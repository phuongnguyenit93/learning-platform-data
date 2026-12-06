# Tải lên tệp lớn, client chậm và upstream đọc chậm

## 1. Vì sao upload lớn khó hơn việc tăng giới hạn kích thước?

Nginx làm web server hoặc reverse proxy có thể đứng trước API nhận ảnh, tài liệu, bản sao lưu và video. Một request upload đi qua nhiều chặng:

~~~text
Client (trình duyệt/điện thoại)
      │ HTTPS; đường truyền nhanh hoặc rất chậm
      ▼
CDN / Load balancer
      │
      ▼
Nginx reverse proxy
      ├── Đọc request body
      ├── Có thể đệm body trong bộ nhớ hoặc tệp tạm
      └── Chuyển tiếp tới upstream
                     │
                     ▼
          Backend đọc request body
                     │
                     ▼
          Lưu file, quét nội dung, trả kết quả
~~~

Một cấu hình như sau chỉ giải quyết **một** phần của vấn đề:

~~~nginx
client_max_body_size 2g;
~~~

Upload vẫn có thể lỗi khi nhiều client gửi chậm, temp disk đầy, upstream đọc body chậm, backend hết connection, file storage bị nghẽn hoặc CDN có timeout thấp hơn Nginx.

Bài thuộc chương **Truyền dữ liệu** của mô-đun **NETWORK_PROXY_NGINX**, thực hành cấu hình Nginx làm web server, reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Những kiến thức về request body, backpressure và timeout liên hệ trực tiếp đến logging, rate limit, access control, WebSocket, gRPC và chẩn đoán lỗi trước backend.

**Kết quả mong đợi:**

1. Giải thích request buffering và request-body streaming khác nhau thế nào.
2. Chọn `proxy_request_buffering on/off` theo đặc điểm client, backend và lưu trữ.
3. Sử dụng đúng `client_max_body_size`, `client_body_buffer_size` và `client_body_temp_path`.
4. Phân biệt client gửi chậm, upstream **đọc body** chậm và upstream **trả response** chậm.
5. Hiểu timeout theo khoảng chờ, backpressure, retry và rủi ro upload dang dở.
6. Đo thực tế bằng `curl`, Nginx log, metric disk/memory và backend log.

## 2. Ba tốc độ khác nhau trên đường đi

Với một file 100 MiB, có ít nhất ba pha cần quan sát:

| Chặng | Ví dụ tình huống | Hệ quả |
|---|---|---|
| Client → Nginx | Mạng di động gửi 1 MiB/s | Chỉ riêng truyền body mất ít nhất khoảng 100 giây |
| Nginx → backend | LAN nhanh nhưng upstream không đọc kịp | Socket gửi upstream có thể bị nghẽn |
| Backend → storage/response | Backend nhận xong body nhưng ghi object/quét virus lâu | Client chờ phản hồi cuối cùng |

Nếu backend đọc 100 MiB với tốc độ 0,5 MiB/s, riêng việc tiêu thụ dữ liệu đã mất ít nhất khoảng 200 giây trong mô hình lý tưởng. Các số chỉ là phép ước tính minh họa, chưa tính TCP, TLS, jitter, metadata hay concurrency.

Điểm quan trọng: **backend đọc request body chậm** và **backend đã nhận xong nhưng xử lý rồi trả response chậm** là hai sự cố khác nhau, liên quan các thời điểm và giới hạn timeout khác nhau.

### 2.1. Dòng dữ liệu request và response là hai chiều khác nhau

~~~text
Client ── REQUEST BODY ──> Nginx ── REQUEST BODY ──> Backend
Client <── RESPONSE BODY ── Nginx <── RESPONSE BODY ── Backend
~~~

Các chỉ thị chính:

- `proxy_request_buffering` ảnh hưởng cách Nginx nhận và gửi **request body**.
- `proxy_buffering` ảnh hưởng cách Nginx đọc và gửi **response body**.
- `client_body_timeout` liên quan đọc request body từ client.
- `proxy_send_timeout` liên quan gửi request tới upstream.
- `proxy_read_timeout` liên quan đọc response từ upstream.

Đừng tắt `proxy_buffering` chỉ vì đang muốn “stream file upload” theo chiều client → backend.

## 3. Chế độ proxy_request_buffering on

Cấu hình:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering on;
}
~~~

Đây là chế độ mặc định thường gặp của HTTP proxy Nginx. Nginx đọc request body từ client trước khi bắt đầu chuyển body tới backend, có thể giữ phần dữ liệu trong bộ nhớ và dùng tệp tạm khi cần.

~~~text
Giai đoạn 1                      Giai đoạn 2
Client ── body ──> Nginx        Nginx ── body ──> Backend
                     │
                     └── RAM / client_body_temp_path
~~~

### 3.1. Lợi ích khi client chậm

Nếu một client cần ba phút để gửi tệp, backend **không nhất thiết phải giữ một kết nối xử lý upload suốt ba phút đó**. Nginx có thể đọc body trước, sau đó gửi nhanh hơn trên mạng nội bộ khi đã có đủ dữ liệu.

Chế độ này phù hợp khi:

- Client thường có mạng chậm hoặc không ổn định.
- Backend đọc body nhanh, không cần xử lý dữ liệu ngay từ những byte đầu tiên.
- Máy chạy Nginx có temp storage đủ dung lượng và throughput.
- Muốn hạn chế số kết nối backend bị giữ bởi các client gửi chậm.

### 3.2. Chi phí của buffering

Buffering không miễn phí:

- Body lớn vượt buffer RAM có thể ghi vào tệp tạm, tạo disk write/read.
- Với nhiều request đồng thời, temp disk có thể bị đầy hoặc tăng I/O latency.
- Backend có thể bắt đầu nhận body muộn vì phải đợi Nginx đọc đủ body từ client.
- Khi backend đọc chậm, Nginx vẫn phải giữ body đã đệm trong lúc chuyển tiếp.

Vì vậy, `on` giúp **tách tốc độ client khỏi tốc độ backend**, không làm backend nhanh hơn. Đo dung lượng tệp tạm, disk I/O và tổng latency để xác định giá trị thực của buffering.

### 3.3. Ví dụ áp lực lưu trữ

Giả sử 100 client đồng thời gửi file 200 MiB:

~~~text
100 x 200 MiB = 20 000 MiB ≈ 19,5 GiB
~~~

Đây là **quy mô dữ liệu có thể cần chứa trong quá trình nhận upload**, không phải khẳng định Nginx luôn chiếm tức thời đúng 19,5 GiB. Dung lượng thực phụ thuộc tiến độ của từng request, buffer RAM, file tạm và thời điểm giải phóng dữ liệu.

Nếu temp filesystem chỉ có 8 GiB trống, kịch bản nhiều upload như trên có nguy cơ thất bại hoặc gây tải I/O rất lớn. Cần thiết kế theo **concurrency x kích thước upload đang in-flight**, không chỉ theo kích thước file lớn nhất.

## 4. Chế độ proxy_request_buffering off

Cấu hình:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
~~~

Nginx cố gắng chuyển body tới backend **theo lúc dữ liệu đến từ client**, thay vì đợi nhận đủ tệp.

~~~text
Thời gian  ───────────────────────────────────────────>

Client       [chunk 1]──[chunk 2]──[chunk 3]──...
                 │          │          │
Nginx        nhận/gửi   nhận/gửi    nhận/gửi
                 │          │          │
Backend      đọc chunk  đọc chunk   đọc chunk
~~~

### 4.1. Khi nào streaming hữu ích?

- Ứng dụng backend có thể ghi object hoặc tính checksum khi body đang tới.
- File rất lớn; lưu tạm toàn bộ body ở proxy không phù hợp.
- Cần xử lý dòng dữ liệu sớm, giảm độ trễ trước khi backend bắt đầu nhận.
- Đã có chính sách kiểm soát concurrency, quota và cleanup khi upload bị hủy.

### 4.2. Đổi lại: tài nguyên upstream bị chiếm lâu hơn

Nếu client gửi trong vài phút, kết nối tới backend có thể cần tồn tại gần như toàn bộ khoảng đó. Với hàng trăm client chậm, backend có thể cạn connection pool, worker/thread xử lý, hạn mức socket hoặc tài nguyên tạm riêng.

Streaming **không bảo đảm zero-copy, không dùng bộ nhớ, hoặc không bao giờ dùng disk**. Bộ đệm TCP, HTTP framing, TLS và các tình huống đặc biệt vẫn cần xử lý dữ liệu trung gian. Cần đo trên phiên bản Nginx và giao thức thật.

### 4.3. Cẩn thận request dùng Transfer-Encoding: chunked

Một request HTTP/1.1 có thể dùng:

~~~http
POST /upload/stream/ HTTP/1.1
Host: upload.example.test
Transfer-Encoding: chunked
Content-Type: application/octet-stream
~~~

Trong một số tổ hợp giao thức, body dạng chunked **vẫn được đệm** dù `proxy_request_buffering off`, nếu giao thức proxy tới upstream không hỗ trợ truyền theo yêu cầu. Đặt tường minh:

~~~nginx
proxy_request_buffering off;
proxy_http_version 1.1;
~~~

giúp hỗ trợ cách truyền tới upstream phù hợp hơn với HTTP/1.1 chunked. Không có nghĩa Nginx sẽ giữ nguyên từng chunk từ client: Nginx có thể thay đổi framing giữa hai chặng.

Nếu frontend nhận HTTP/2/HTTP/3 và backend dùng HTTP/1.1, phải thử riêng tổ hợp đó. Nên kiểm chứng theo hành vi hơn là dựa vào giả định về phiên bản HTTP mặc định của một bản Nginx.

### 4.4. Bảng so sánh

| Tiêu chí | Buffering `on` | Buffering `off` |
|---|---|---|
| Nginx bắt đầu gửi request body lên backend | Sau pha đọc body client | Khi body tới, từng phần |
| Chống client chậm chiếm connection backend | Thường tốt hơn | Backend có thể bị giữ lâu |
| Temp-file I/O tại proxy | Có thể đáng kể | Thường giảm, không cam kết bằng 0 |
| Backend xử lý trước khi nhận đủ body | Thường không | Có thể, nếu backend hỗ trợ |
| Backpressure từ backend chậm tới client | Có thể được tách bằng vùng đệm | Có thể lan ngược trực tiếp |
| Khả năng retry request body | Có thể thuận lợi hơn trước khi gửi body | Bị giới hạn khi body đã bắt đầu gửi |
| Phù hợp | Upload thông thường, client mạng yếu | Backend streaming, file cực lớn, temp disk hạn chế |
| Rủi ro nổi bật | Hết disk hoặc storage I/O | Connection lâu, upstream chậm, cleanup phức tạp |

## 5. Client gửi chậm và client_body_timeout

Khi client upload qua mạng yếu, cần tách **thời gian tổng** với **thời gian không có tiến triển**.

~~~nginx
client_body_timeout 60s;
~~~

`client_body_timeout` đặt timeout giữa các lần đọc dữ liệu liên tiếp từ client khi Nginx nhận request body. Nó **không phải giới hạn tổng thời gian upload 60 giây**.

Ví dụ:

- Client gửi một lượng dữ liệu nhỏ sau mỗi 10 giây và hoàn tất sau 15 phút: có thể không vi phạm `client_body_timeout 60s`.
- Client đang upload rồi im lặng 70 giây không gửi thêm dữ liệu: có thể vi phạm timeout đọc body.
- Client chủ động đóng kết nối trước response: Nginx có thể ghi mã `499` trong access log (mã nội bộ Nginx, không phải HTTP status được gửi cho client).

Nếu timeout khi chờ request body, Nginx có thể trả `408 Request Timeout` khi còn khả năng gửi response, hoặc client chỉ quan sát kết nối bị ngắt. Hành vi cụ thể còn phụ thuộc pha request và các lớp proxy.

### 5.1. Timeout nào đang tác động?

| Chỉ thị | Pha xử lý | Có giới hạn tổng thời gian upload? |
|---|---|---|
| `client_header_timeout` | Chờ phần request header từ client | Không |
| `client_body_timeout` | Chờ giữa các lần đọc request body từ client | Không |
| `proxy_connect_timeout` | Thiết lập kết nối tới upstream | Không |
| `proxy_send_timeout` | Chờ giữa các lần ghi request tới upstream | Không |
| `proxy_read_timeout` | Chờ giữa các lần đọc response từ upstream | Không |
| `send_timeout` | Chờ khi gửi response tới client | Không |

Điểm cần ghi nhớ:

- `proxy_send_timeout 120s` không nghĩa là “upload tối đa 120 giây”; nó liên quan khoảng thời gian chờ gửi request tới backend.
- `proxy_read_timeout 120s` không nghĩa là “backend phải hoàn tất toàn bộ response trước 120 giây”; nó liên quan thời gian chờ đọc giữa những lần backend gửi dữ liệu.
- Từng CDN/LB, ứng dụng và client có thể đặt **deadline tổng** riêng. Chỉ tăng timeout Nginx có thể không giải quyết được lỗi từ tầng khác.

### 5.2. Client chậm hợp lệ và nguy cơ lạm dụng

Một client upload chậm có thể là người dùng mạng di động bình thường, nhưng nhiều kết nối gửi từng byte để giữ request cũng là một dạng tải lạm dụng. Biện pháp phù hợp cần kết hợp:

- Timeout header/body để không giữ những kết nối hoàn toàn ngừng tiến triển.
- Giới hạn số upload đồng thời và số byte theo tài khoản/tenant.
- Xác thực và quota trước khi tiếp nhận dữ liệu lớn khi kiến trúc cho phép.
- Quản lý file descriptor, bộ nhớ và temp disk.
- Giới hạn kết nối/rate bằng khóa đáng tin cậy ở Nginx, CDN hoặc ứng dụng.

`limit_req` giới hạn tần suất request theo khóa, **không trực tiếp giới hạn tốc độ byte của body upload**. `limit_conn` cũng không thay thế quota nội dung và chính sách concurrency ứng dụng.

## 6. Upstream đọc chậm và backpressure

### 6.1. Khi backend không tiêu thụ dữ liệu đủ nhanh

Giả sử Nginx nhận request body nhanh, nhưng backend đọc chậm vì ghi NFS, ổ đĩa hoặc object storage đang nghẽn.

Với request streaming:

~~~text
Client gửi nhanh
       │
       ▼
Nginx có dữ liệu cần gửi
       │
       ▼
TCP send buffer tới backend
       │
       ▼
Backend đọc chậm → buffer đầy
       │
       ▼
Nginx phải chờ upstream nhận thêm
       │
       ▼
Nginx giảm hoặc tạm dừng đọc client
       │
       ▼
Client cảm thấy upload chậm/đứng
~~~

Đó là **backpressure**: sự chậm ở consumer cuối đường truyền lan ngược qua các buffer và cửa sổ TCP tới producer. Nó giúp hệ thống tránh phải giữ bộ nhớ vô hạn, nhưng làm upload kéo dài.

### 6.2. Phân biệt backend đọc body chậm và trả response chậm

**Trường hợp A — backend đọc request body chậm:**

~~~text
Client ── body ──> Nginx ── chờ gửi body ──> Backend đang đọc chậm
~~~

Cần quan sát tốc độ đọc body/backend, socket buffer, `proxy_send_timeout` và storage.

**Trường hợp B — backend đã đọc xong body nhưng xử lý lâu:**

~~~text
Client ── body đã hoàn tất ──> Backend xử lý/quét virus/commit object
                                      │
                                      ▼
                              Chậm trả 201 Created
~~~

Cần quan sát thời gian xử lý ứng dụng, storage commit, thời điểm phát header và `proxy_read_timeout`.

Với `proxy_request_buffering on`, Nginx có thể nhận đủ body trước khi backend bắt đầu đọc; khi backend chậm, nó vẫn cần giữ body đã đệm và gửi dần. Với `off`, backend đọc chậm có thể gây áp lực trực tiếp lên client.

### 6.3. Một nguyên tắc chẩn đoán

Nếu báo lỗi chỉ nói “upload timeout” thì **không đủ để chọn timeout cần tăng**. Cần hỏi:

1. Client đang gửi byte nào và còn tiến triển không?
2. Nginx đã nhận hết request body chưa?
3. Nginx đã gửi hết body cho upstream chưa?
4. Backend đã đọc body xong nhưng chưa phản hồi hay vẫn đang đọc?
5. CDN/LB hoặc client có deadline riêng không?

Chỉ sau khi xác định pha nghẽn mới điều chỉnh `client_body_timeout`, `proxy_send_timeout` hoặc `proxy_read_timeout` thích hợp.

## 7. Giới hạn kích thước, bộ đệm và tệp tạm

### 7.1. client_max_body_size

~~~nginx
location /upload/ {
    client_max_body_size 2g;
    proxy_pass http://upload_backend;
}
~~~

`client_max_body_size` quy định kích thước request body tối đa Nginx cho phép. Vượt giới hạn thường dẫn tới **413 Content Too Large** (các công cụ cũ có thể ghi *Request Entity Too Large*).

Không nên tăng ngưỡng toàn bộ Nginx lên nhiều GiB nếu chỉ endpoint upload cần nó. `client_max_body_size 0;` có thể tắt kiểm tra giới hạn kích thước tại Nginx, nhưng không nên dùng vô điều kiện: cần quota và chặn lạm dụng ở tầng khác.

Khi `Content-Length` đã được biết, Nginx có thể từ chối sớm. Với body không biết trước độ dài, Nginx có thể đã nhận một phần dữ liệu trước khi thấy vượt giới hạn. Với `multipart/form-data`, tổng body bao gồm boundary, metadata và các form field, không chỉ byte của file.

### 7.2. client_body_buffer_size

~~~nginx
client_body_buffer_size 128k;
~~~

Chỉ thị điều chỉnh vùng buffer dành cho việc đọc request body; nó không phải giới hạn tối đa của file. Với buffering cần thiết, body vượt vùng RAM có thể được ghi tệp tạm.

Không đặt buffer bằng kích thước file lớn nhất, chẳng hạn 2 GiB, cho mọi request chỉ để tránh disk: concurrency cao sẽ tạo áp lực RAM lớn. Tùy kích thước upload phổ biến và khả năng RAM, chọn buffer phù hợp rồi đo.

### 7.3. client_body_temp_path

~~~nginx
client_body_temp_path /var/cache/nginx/client_temp 1 2;
~~~

Chỉ thị chọn nơi chứa request-body temporary files khi Nginx cần lưu body ra disk; `1 2` liên quan cấu trúc thư mục phân cấp tệp tạm.

Cần kiểm tra:

- Directory tồn tại/được phép sử dụng theo cấu hình và quyền của tiến trình.
- Disk bytes còn trống, inode, I/O throughput và độ trễ ghi/đọc.
- Dung lượng ephemeral storage của container, overlay filesystem và volume mount.
- Chính sách dọn dẹp và quyền truy cập vì body có thể chứa thông tin nhạy cảm.
- Ảnh hưởng khi nhiều worker và nhiều request upload diễn ra đồng thời.

Thông báo trong error log dạng:

~~~text
a client request body is buffered to a temporary file ...
~~~

không tự chứng minh lỗi; nó cho biết Nginx đã sử dụng tệp tạm. Phải đối chiếu disk pressure, latency và lỗi thực tế trước khi đổi kiến trúc.

### 7.4. Không nhầm các chỉ thị khác

~~~nginx
proxy_request_buffering off;   # request body: client -> upstream
proxy_buffering on;            # response body: upstream -> client
~~~

`proxy_buffer_size`, `proxy_buffers` và `proxy_temp_path` chủ yếu liên quan **response** từ upstream. `client_body_buffer_size` và `client_body_temp_path` liên quan **request body**.

Dùng `proxy_buffering off` chỉ để thử sửa upload chậm là sai hướng nếu vấn đề xảy ra khi nhận/sending request body. Nó chỉ hữu ích cho chiều response khi giao thức hoặc yêu cầu streaming response cần flush sớm.

## 8. Cấu hình lab: so sánh buffering bật và tắt

Ví dụ backend HTTP ở `127.0.0.1:9000` hỗ trợ hai tuyến `/upload/buffered/` và `/upload/stream/`. Đây là **cấu hình Nginx độc lập dành cho lab**, không chèn nguyên khối vào `http` đang tồn tại.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream upload_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    log_format upload_lab
        'rid=$request_id status=$status '
        'bytes=$request_length total=$request_time '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'uct=$upstream_connect_time uht=$upstream_header_time '
        'urt=$upstream_response_time';

    server {
        listen 8080;
        server_name upload.example.test;
        access_log /var/log/nginx/upload-lab.log upload_lab;

        client_max_body_size 2g;
        client_body_timeout 60s;
        client_body_buffer_size 128k;
        client_body_temp_path /var/cache/nginx/client_temp 1 2;

        # A. Nginx đọc đủ request body trước khi gửi.
        location /upload/buffered/ {
            proxy_pass http://upload_backend;
            proxy_request_buffering on;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 10s;
            proxy_send_timeout 120s;
            proxy_read_timeout 120s;
        }

        # B. Nginx chuyển body dần lúc nhận dữ liệu.
        location /upload/stream/ {
            proxy_pass http://upload_backend;
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 10s;
            proxy_send_timeout 120s;
            proxy_read_timeout 120s;
        }

        location / {
            return 404;
        }
    }
}
~~~

**Giải thích cấu hình:**

1. Hai location khác nhau để thử `on` và `off` với cùng loại request.
2. `proxy_pass http://upload_backend;` không có phần URI nên backend nhận public path, giả sử không có rewrite. Backend phải có route tương ứng.
3. `proxy_http_version 1.1;` và `Connection "";` giúp chọn rõ cách sử dụng HTTP upstream và không phụ thuộc mặc định của bản Nginx.
4. Timeout và ngưỡng 2 GiB chỉ là giá trị để minh họa, không phải cấu hình khuyến nghị chung cho production.
5. Đảm bảo temp/log directory có quyền và dung lượng, cổng 8080/9000 không xung đột.
6. Backend nên ghi thời điểm request tới, lúc đọc byte đầu, byte cuối, lúc xử lý và lúc trả response.

Nếu framework backend tự buffer toàn bộ request trước khi gọi handler, `proxy_request_buffering off` ở Nginx **không tự làm handler xử lý sớm**. Để xác minh streaming end-to-end, phải instrument cả web server và body parser backend.

## 9. Kiểm thử bằng curl với tệp lớn và client chậm

### 9.1. Kiểm tra cấu hình trước khi áp dụng

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và tham chiếu cần thiết; `nginx -T` in cấu hình đã đọc, giúp thấy các location và chỉ thị hiệu lực. **Hai lệnh không thực hiện upload thử** và không chứng minh temp disk đủ hoặc backend hoạt động.

Sau khi test và rà soát xong, trên môi trường dùng systemd có thể reload:

~~~bash
sudo systemctl reload nginx
~~~

Container, Kubernetes hoặc trình quản lý tiến trình khác dùng quy trình tương ứng. Test đúng binary, config file và prefix sẽ được dùng khi deploy.

### 9.2. Gửi raw request body

Giả sử có file thử nghiệm không nhạy cảm tại `/path/to/large.bin`:

~~~bash
curl -v --http1.1 \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/buffered/
~~~

Với cùng file:

~~~bash
curl -v --http1.1 \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/stream/
~~~

`--data-binary` gửi byte của file làm body. Nếu backend API nhận `multipart/form-data`, dùng `curl -F 'file=@/path/to/large.bin'` và kiểm tra contract tương ứng; multipart có thêm boundary, field và metadata.

### 9.3. Mô phỏng client băng thông thấp

~~~bash
curl -v --http1.1 --limit-rate 256k \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/stream/
~~~

Lặp lại với `/upload/buffered/`. Quan sát thời điểm backend nhìn thấy request và bắt đầu đọc body, số kết nối backend đồng thời, tệp tạm ở Nginx, I/O, response time và tình trạng upload thành công.

`--limit-rate` giúp mô phỏng throughput, không mô phỏng đầy đủ jitter, packet loss, handover mạng di động hoặc client sleep.

### 9.4. Xem byte và thời gian client thấy

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s uploaded=%{size_upload} bytes\n' \
  -H 'Host: upload.example.test' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/buffered/
~~~

`%{http_code}`, `%{time_total}` và `%{size_upload}` là số liệu của curl. Chúng chưa chứng minh backend đã ghi file hoàn chỉnh; cần xác nhận checksum hoặc trạng thái storage.

### 9.5. Thử ngưỡng body và timeout

Trong staging, thiết lập một route có giới hạn `client_max_body_size 10m;` rồi gửi body lớn hơn 10 MiB để kiểm tra 413. Không hạ giới hạn production chỉ để thử.

Để thử `client_body_timeout`, cần mô phỏng client ngừng hẳn gửi byte giữa request body lâu hơn timeout. Một client gửi đều đặn nhưng chậm có thể không vượt timeout này.

Để thử upstream đọc chậm, dùng backend lab có chế độ đọc một khối rồi tạm ngừng có kiểm soát; không cố ý gây nghẽn storage production.

## 10. Quan sát bằng log và metric

Một số biến quan trọng:

| Biến | Giúp trả lời | Không thể kết luận |
|---|---|---|
| `$request_id` | Mã request Nginx đang xử lý | Không tự liên kết mọi hop |
| `$request_length` | Tổng byte request gồm dòng request, header, body | Không phải kích thước file đơn lẻ |
| `$request_time` | Thời gian request theo Nginx | Không chỉ thời gian nhận body |
| `$upstream_addr` | Backend được chọn | Có thể nhiều giá trị nếu retry |
| `$upstream_connect_time` | Thời gian thiết lập upstream | Không đo tốc độ backend đọc body |
| `$upstream_header_time` | Thời gian liên quan tới header response upstream | Không tách riêng pha xử lý của app |
| `$upstream_response_time` | Thời gian liên quan tới response upstream | Không phải tổng client upload |
| `$upstream_status` | Mã HTTP upstream, khi có | Có thể thiếu nếu lỗi trước khi nhận response |
| `$status` | Mã cuối theo Nginx | `499` là mã log nội bộ cho client ngắt sớm |

Giả sử request time là 80 giây còn upstream response time chỉ 2 giây trong chế độ buffered. Điều này **có thể** cho thấy client gửi chậm trước khi backend nhận body, nhưng cũng có khả năng khác như disk I/O hoặc response gửi client chậm. Cần nối với client timing và backend log.

Các metric quan trọng:

| Nơi đo | Metric | Tại sao |
|---|---|---|
| Nginx | Active connections, file descriptor, CPU/RAM | Sức ép nhiều client |
| Temp storage | Free bytes/inode, I/O throughput, latency | Buffering có gây nghẽn disk không |
| Network | Socket queues, retransmissions | Backpressure và đường mạng |
| Backend | Concurrent upload, body read duration, thread pool | Upstream có bị giữ lâu không |
| Storage | File/object write latency, quota/errors | Tốc độ backend tiêu thụ body |
| CDN/LB | Body limit, idle/total timeout | Lỗi có thể ở trước Nginx |
| Client | Upload bytes, progress, timeout/cancel | Góc nhìn thực tế của người dùng |

CPU thấp không chứng minh mọi thứ khỏe: backend có thể chờ NFS hoặc object storage trong khi connection bị giữ lâu.

## 11. Retry, load balancing và upload dang dở

Với Nginx load balancing:

~~~nginx
upstream upload_backend {
    server 10.0.0.21:9000;
    server 10.0.0.22:9000;
}
~~~

Giả sử backend A đã nhận 60% file rồi chết. **Không thể giả định** Nginx sẽ tự replay toàn bộ request một cách an toàn sang B.

- Với `proxy_request_buffering off`, khi body đã bắt đầu được gửi sang A, request không thể tùy ý chuyển sang server khác.
- Với `on`, body có thể vẫn được đệm tại Nginx nên có điều kiện retry thuận lợi hơn trong một số giai đoạn, nhưng vẫn phụ thuộc `proxy_next_upstream`, HTTP method, response đã gửi và trạng thái backend.
- POST/PUT upload có thể tạo side effect; A có thể đã ghi tệp một phần, còn client không biết commit xảy ra hay chưa.

**Hướng thiết kế:**

1. Dùng upload session ID, idempotency key và cơ chế xác thực ownership.
2. Ghi `pending`, kiểm tra byte count/checksum trước khi commit `completed`.
3. Có cleanup phần dữ liệu dang dở và TTL khi client cancel hoặc backend chết.
4. Hỗ trợ resumable/multipart upload với retry từng part cho file rất lớn.
5. Thiết kế response rõ ràng khi kết quả commit không xác định; không retry POST bừa bãi.
6. Không dùng `X-Request-ID` để suy ra quyền truy cập hoặc thay thế idempotency key.

## 12. Bảo mật, giới hạn tài nguyên và dữ liệu tạm

### 12.1. Slow client có thể hợp lệ hoặc là lạm dụng

Một người dùng tải file qua mạng chậm là tình huống hợp lệ. Tuy nhiên, nhiều kết nối gửi từng lượng dữ liệu nhỏ nhằm giữ socket cũng có thể làm kiệt tài nguyên. Các biện pháp cần kết hợp:

- Giới hạn `client_max_body_size` theo endpoint; không tăng toàn cục lên nhiều GiB nếu chỉ một tuyến cần.
- `client_header_timeout` và `client_body_timeout` hợp lý để không giữ kết nối hoàn toàn không tiến triển.
- Giới hạn số upload đồng thời, quota số byte theo user/tenant và hạn mức storage.
- Xác thực/ủy quyền trước khi chấp nhận tài nguyên upload lớn, khi topology cho phép.
- Quản lý file descriptors, memory, buffer, temp disk và worker connections.
- Dùng chính sách CDN/WAF/LB để bảo vệ biên Internet; kiểm tra body limit và timeout từng tầng.

`limit_req` chủ yếu giới hạn tần suất request theo khóa, **không trực tiếp giới hạn byte/giây của request body**. `limit_conn` hạn chế mức đồng thời theo khóa trong các điều kiện áp dụng, nhưng không thay thế quota nội dung. Nếu đặt giới hạn theo IP, phải xác minh IP gốc qua proxy **được tin cậy**, không chấp nhận tùy ý `X-Forwarded-For` từ client Internet.

### 12.2. Bảo vệ temp directory

Nginx có thể ghi body vào `client_body_temp_path`, bao gồm dữ liệu người dùng hoặc nội dung nhạy cảm:

- Cấp quyền directory/file phù hợp cho Nginx, không biến nó thành web root công khai.
- Chọn storage được bảo vệ theo chính sách hệ thống, theo dõi quota, inode và tốc độ I/O.
- Kiểm soát retention, cleanup khi upload lỗi hoặc client ngắt; không dùng thư mục temp như kho lưu trữ nghiệp vụ vĩnh viễn.
- Không ghi body, bearer token hay thông tin cá nhân vào access/error log chỉ vì muốn debug.
- Nếu dùng container, xem giới hạn ephemeral storage và quyền mount volume.

Một số cơ chế như `client_body_in_file_only` có thể ép body vào file trong tình huống tích hợp đặc biệt. Không bật mặc định mà chưa hiểu vòng đời tệp, quyền truy cập và rủi ro lưu dữ liệu.

### 12.3. TLS, upload validation và chống lỗi ứng dụng

TLS chỉ bảo vệ những chặng kết nối thực sự dùng HTTPS. Nếu client → Nginx dùng TLS nhưng Nginx → backend dùng HTTP, phải đảm bảo mạng nội bộ phù hợp với mức bảo mật yêu cầu hoặc cấu hình HTTPS upstream đúng chứng chỉ/SNI.

Nginx giới hạn kích thước body không có nghĩa Nginx tự xác minh MIME type, checksum, nội dung file, tên file hoặc malware. Những bước này thuộc ứng dụng/storage hoặc thành phần chuyên dụng; tránh để file upload nằm trong thư mục có khả năng thực thi code hoặc truy cập không kiểm soát.

## 13. Những mô hình và giao thức upload khác

### 13.1. multipart/form-data

Một request HTML form có thể gồm file, field, boundary và header từng part:

~~~text
Body = boundary + metadata/field + bytes của file + boundary kết thúc
~~~

`client_max_body_size` giới hạn **body tổng**, không riêng số byte của file thuần. Tệp đúng 10 MiB dưới một giới hạn 10m vẫn có thể bị 413 sau khi cộng overhead multipart.

Nginx HTTP proxy cơ bản chuyển request body; ứng dụng quyết định cách parse và ghi file. Nếu backend dùng parser cần đọc đủ multipart trước handler, Nginx streaming không tự biến handler thành streaming.

### 13.2. Resumable hoặc multipart upload

Với file nhiều GiB và mạng không ổn định, một request duy nhất có thể bị ngắt do client sleep, CDN timeout hoặc backend restart. Mô hình bền vững hơn:

~~~text
Client tạo upload session
       │
       ├── Upload part 1 + checksum
       ├── Upload part 2 + checksum
       ├── Upload part 3 + checksum
       │          └── Retry từng part hỏng
       ▼
Backend xác minh đủ part
       │
       ▼
Commit/Finalize file
~~~

Mỗi part có thể có kích thước nhỏ hơn, timeout rõ ràng và chính sách retry/idempotency riêng. Backend hoặc object storage chịu trách nhiệm ghép, xác thực checksum, ownership và dọn các session chưa hoàn tất.

Một lựa chọn khác là ứng dụng phát hành **URL upload ký sẵn** để client gửi trực tiếp tới object storage, giảm dung lượng byte đi qua Nginx/API servers. Cần kiểm soát scope, thời gian hết hạn, quota, CORS, file validation và giai đoạn finalize.

### 13.3. WebSocket, gRPC và response streaming

WebSocket là kết nối hai chiều sau HTTP Upgrade; `proxy_request_buffering` của HTTP upload không thay thế cơ chế message framing/backpressure và timeout của WebSocket. Cần cấu hình Upgrade/Connection và xử lý kích thước message ở tầng ứng dụng.

gRPC có streaming HTTP/2, flow control và deadline theo giao thức riêng. Nginx thường dùng `grpc_pass` cùng nhóm chỉ thị của module gRPC, **không áp dụng máy móc `proxy_request_buffering` của `proxy_pass` cho gRPC**. Kiểm chứng bằng client gRPC thật và quan sát backend đọc stream.

Nếu backend **trả progress** qua SSE/response stream, đó là chiều upstream → client, liên quan `proxy_buffering` và việc flush response. Không dùng một chỉ thị để suy ra hành vi của cả hai chiều.

## 14. Bảng triệu chứng và quy trình chẩn đoán

| Hiện tượng | Khả năng thường gặp | Kiểm tra tiếp |
|---|---|---|
| Upload lớn lập tức trả 413 | Body limit tại Nginx, CDN, LB hoặc app | Xác định tầng trả 413, tính cả multipart overhead |
| Upload chậm rồi ngắt | Client/body idle timeout hoặc deadline ở CDN/LB | Đối chiếu timeline và timeout từng tầng |
| Nginx báo tệp tạm | Request buffering và body lớn hơn buffer | Kiểm tra disk pressure; thông báo chưa chắc là lỗi |
| Nginx hết disk khi đồng thời upload | Temp quota/inode/throughput không đủ | Tính tổng dữ liệu in-flight, giảm concurrency hoặc đổi kiến trúc |
| Tắt buffering thì backend hết connection | Client chậm giữ upstream connection lâu | Đo active request/worker pool, cân nhắc buffering lại |
| Client upload đứng khi backend đọc chậm | TCP backpressure/socket send buffer đầy | Đo backend body read rate và proxy_send_timeout |
| Gửi xong body rồi chờ response rất lâu | Backend ghi storage, quét file, commit object chậm | Đo backend processing, storage và proxy_read_timeout |
| Log Nginx mã 499 | Client đóng kết nối trước response | Kiểm tra timeout client, hủy request, cleanup backend |
| Lỗi 502 | Upstream đóng/không kết nối được hoặc giao thức lỗi | Xem error log, upstream và backend log |
| Lỗi 504 | Upstream timeout ở pha cụ thể | Phân biệt connect/send/read, không tăng tất cả timeout |
| Một replica lỗi, replica khác tốt | Khác disk quota, permission, backend/storage | So node, volume và upstream_addr |
| File bị trùng khi retry | Upload không idempotent | Upload session, checksum, commit/cleanup |
| Chunked upload không stream như dự kiến | Proxy HTTP version/framing hoặc backend buffer | Kiểm tra proxy_http_version 1.1 và body parser |
| Nginx streaming nhưng app handler chạy muộn | Web server/framework tự buffer body | Instrument quá trình đọc body trong backend |

**Trình tự điều tra ngắn:**

1. Xác nhận mã lỗi và thời điểm phía client; ghi request ID nếu có.
2. Đọc access/error log Nginx, `upstream_addr`, status và timing.
3. Xác định body bị giữ ở Nginx, đang gửi upstream hay backend đã đọc đủ.
4. Kiểm tra temp disk, memory, socket/concurrency và storage latency.
5. Xem log backend, log của CDN/LB và ứng dụng đã commit file hay chưa.
6. Thay đổi từng nhóm cấu hình, thử lại có đối chứng trong staging.

Không tăng đồng loạt mọi timeout và buffer vì làm tăng tiêu thụ tài nguyên mà chưa biết nguyên nhân.

## 15. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Client chậm, backend chỉ xử lý file hoàn chỉnh

Ứng dụng nhận file 300 MiB. Client thường ở mạng di động, backend chỉ xử lý khi có đủ body. Nginx có temp storage đủ dung lượng và I/O.

**Gợi ý:** Thử `proxy_request_buffering on` trước, vì backend không cần bị giữ trong suốt thời gian client upload. Theo dõi disk temp, latency và concurrency.

### Bài 2 — Streaming với file vài GiB

Backend có thể ghi object theo từng chunk và hỗ trợ upload session/cleanup. Storage tạm trên Nginx hạn chế.

**Gợi ý:** Thử `proxy_request_buffering off`, HTTP upstream phù hợp, quota và giới hạn concurrency. Không coi việc tắt buffering tự giải quyết backend đọc chậm.

### Bài 3 — Client body timeout

Client gửi một ít dữ liệu mỗi 10 giây, hoàn tất trong 15 phút; cấu hình `client_body_timeout 60s;`.

**Câu hỏi:** Có nhất thiết bị ngắt sau phút đầu không?

**Gợi ý:** Không, vì timeout liên quan khoảng chờ giữa những lần đọc body, không phải thời gian tổng. Tuy nhiên client/CDN/LB có thể có deadline riêng.

### Bài 4 — multipart vượt limit

File đúng 10 MiB được gửi qua multipart/form-data; `client_max_body_size 10m;`.

**Gợi ý:** Body có boundary, field và metadata, nên có thể lớn hơn giới hạn dù file thuần vừa đúng 10 MiB.

### Bài 5 — Backpressure

Backend nhận 64 KiB rồi tạm dừng đọc 2 phút. Nginx `proxy_request_buffering off`; client upload đang nhanh bỗng bị chậm.

**Gợi ý:** TCP send buffer có thể đầy; Nginx không gửi tiếp và giảm đọc client. Xem backend read rate, socket và `proxy_send_timeout`, không chỉ `client_body_timeout`.

### Bài 6 — Failover khi body đã gửi

Nginx đã stream 80% body tới backend A thì A chết; backend B còn khỏe.

**Gợi ý:** Không thể coi chuyển request sang B là an toàn/tự động. Cần session ID, idempotency, checksum, cleanup và client retry theo thiết kế.

### Bài 7 — Cảnh báo temp file

Error log có cảnh báo lưu request body ra temp file; upload trả 201 và latency chưa tăng.

**Gợi ý:** Có thể là hành vi bình thường với request buffering. Chỉ điều chỉnh khi thấy disk/full/inode/latency hoặc chi phí storage không phù hợp.

### Bài 8 — Thiết kế ma trận kiểm thử

Dịch vụ tài liệu hỗ trợ file 1 GiB qua CDN HTTPS và backend object storage, nhiều client mạng yếu.

**Yêu cầu:** Nêu ít nhất tám trường hợp cần thử.

**Gợi ý:** File nhỏ, sát giới hạn, vượt giới hạn, multipart overhead, client băng thông thấp, client ngừng giữa body, upstream đọc chậm, backend xử lý sau body lâu, hàng trăm upload đồng thời, client cancel, backend chết giữa upload, retry, một node hết temp disk, CDN timeout, TLS/Host và checksum/quota. Với mỗi test, đo kết quả client, log Nginx, backend và storage.

## 16. Tổng kết

1. Upload tệp lớn là bài toán **end-to-end**: client, CDN, Nginx, backend và storage đều có thể là nút thắt.
2. `proxy_request_buffering on` thường cách ly backend khỏi client chậm, đổi lại RAM/tệp tạm và disk I/O của Nginx.
3. `proxy_request_buffering off` cho phép backend đọc body dần, nhưng tăng thời gian giữ kết nối và khả năng backpressure lan về client.
4. `client_max_body_size` giới hạn body; `client_body_buffer_size` và `client_body_temp_path` ảnh hưởng nơi và cách dữ liệu được đệm.
5. `client_body_timeout`, `proxy_send_timeout` và `proxy_read_timeout` liên quan những khoảng chờ ở các pha khác nhau, không phải cùng một hạn mức tổng upload.
6. `proxy_request_buffering` khác `proxy_buffering`: chiều request và chiều response không nên bị nhầm lẫn.
7. Retry upload không tự an toàn sau khi gửi một phần body; cần idempotency, session, checksum và cleanup.
8. `nginx -t` kiểm tra cú pháp, nhưng phải thử client chậm, upstream đọc chậm, storage I/O và load concurrency để kiểm chứng thực tế.

Một cấu hình tốt không phải cấu hình có timeout và buffer lớn nhất. Nó phải đặt đúng giới hạn tài nguyên và nơi chịu backpressure, phù hợp với tốc độ mạng client, năng lực đọc của upstream và số upload đồng thời. Chỉ khi thử cả client chậm lẫn upstream chậm mới có cơ sở chọn chế độ upload phù hợp để triển khai.