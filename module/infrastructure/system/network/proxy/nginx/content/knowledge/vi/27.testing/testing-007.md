# Kiểm tra tải lên lớn, tải xuống lớn và client chậm

## 1. Vì sao phải kiểm thử tải lớn và client chậm?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Hệ thống còn có thể dùng cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Các tính năng này cần được kiểm thử với kích thước dữ liệu và tốc độ client khác nhau, vì một request nhỏ hoàn tất nhanh không thể đại diện cho upload/download lớn hoặc kết nối chậm.

Một request tải file lớn có thể tiêu thụ:

- Băng thông từ client tới Nginx.
- Bộ nhớ đệm request/response.
- Dung lượng và I/O của thư mục temporary.
- File descriptor và connection slot.
- CPU cho TLS, checksum, compression hoặc WAF inspection.
- Kết nối và tài nguyên ở upstream.
- Thời gian giữ worker connection và tài nguyên hệ thống.

Một client chậm có thể giữ connection lâu dù backend xử lý rất nhanh. Nếu Nginx không buffer response, backend có thể bị giữ bận trong suốt thời gian client tải. Nếu Nginx buffer request, backend có thể chỉ nhận request sau khi client gửi xong toàn bộ body. Hai lựa chọn này tạo ra trade-off khác nhau.

```text
                  Client
                    |
                    | large upload / slow upload
                    v
              +-----------+
              |  NGINX    |
              |           |
              | client    |
              | body      |
              | buffer    |
              +-----+-----+
                    |
                    | proxy_request_buffering
                    v
              +-----------+
              | Upstream  |
              | backend   |
              +-----------+
                    |
                    | large response
                    v
              +-----------+
              |  NGINX    |
              | response  |
              | buffers / |
              | temp file |
              +-----+-----+
                    |
                    | slow download
                    v
                  Client
```

Bài học này giải thích cách Nginx nhận request body, chuyển tiếp upload, buffer response, phục vụ file tĩnh và xử lý client chậm. Phần thực hành dựng một backend có thể nhận upload theo luồng và phát download lớn để so sánh buffering với streaming.

Sau bài học, người học có thể:

1. Phân biệt client body buffering với proxy request buffering và proxy response buffering.
2. Cấu hình client_max_body_size, client_body_buffer_size và client_body_temp_path.
3. Giải thích tác động của proxy_request_buffering on/off tới upload lớn.
4. Giải thích tác động của proxy_buffering on/off tới download lớn và backend.
5. Chọn timeout phù hợp cho client body, upstream connect/send/read và downstream send.
6. Phân biệt timeout theo khoảng giữa các lần I/O với tổng thời gian request.
7. Kiểm tra dung lượng temporary storage, quyền truy cập và I/O khi tải file lớn.
8. Mô phỏng upload/download chậm bằng curl và đo thời gian, kích thước, status.
9. Phát hiện 413, 408, 499, 502 và 504 trong các tình huống tải lớn.
10. Đánh giá tác động của buffering, concurrency, TLS và rate limiting.
11. Kiểm tra file integrity, content length và khả năng resume khi tải file.
12. Thiết kế test matrix và tiêu chí nghiệm thu trước khi triển khai production.

## 2. Luồng upload qua Nginx

### 2.1. Các bước xử lý request body

Khi client gửi POST/PUT có body, Nginx đọc request line và headers trước, sau đó tiếp nhận body. Body có thể được giữ trong memory buffer hoặc ghi vào thư mục temporary tùy kích thước và cấu hình.

Với reverse proxy, Nginx có thể buffer toàn bộ request body trước khi gửi tới upstream hoặc chuyển tiếp body khi đang đọc từ client.

```text
Client sends headers
       |
       v
NGINX checks request size
       |
       v
NGINX reads request body
       |
       +---- fits in body buffer ----> memory
       |
       +---- exceeds buffer ---------> client_body_temp_path
       |
       v
proxy_request_buffering?
       |
       +---- on ----> receive full body, then send upstream
       |
       +---- off ---> stream body to upstream as it arrives
       |
       v
Application processes upload
       |
       v
Response returns to client
```

### 2.2. client_max_body_size

Chỉ thị client_max_body_size giới hạn kích thước request body mà Nginx chấp nhận:

```nginx
http {
    client_max_body_size 128m;
}
```

Có thể đặt ở http, server hoặc location context. Giá trị mặc định của Nginx là 1m. Khi request body vượt giới hạn, Nginx trả HTTP 413 Request Entity Too Large (trong HTTP semantics hiện đại thường gọi là Content Too Large).

Ví dụ áp dụng riêng cho upload:

```nginx
server {
    location /upload/ {
        client_max_body_size 128m;
        proxy_pass http://upload_backend;
    }
}
```

Giới hạn phải phù hợp với application, storage, WAF, API gateway và giới hạn của các proxy khác trên đường đi. Nếu edge cho phép 128 MB nhưng gateway hoặc application chỉ nhận 32 MB, request vẫn thất bại ở lớp phía sau.

Không đặt client_max_body_size 0 chỉ để tránh lỗi 413. Giá trị 0 tắt kiểm tra kích thước body và có thể khiến client gửi dữ liệu không giới hạn theo policy Nginx.

### 2.3. client_body_buffer_size

client_body_buffer_size xác định buffer dùng để đọc request body:

```nginx
client_body_buffer_size 128k;
```

Nếu body lớn hơn vùng buffer, Nginx có thể ghi một phần hoặc toàn bộ body vào temporary file. Đây là hành vi bình thường và không đồng nghĩa request bị lỗi.

Cần phân biệt:

- client_body_buffer_size: vùng buffer khi Nginx đọc body từ client.
- proxy_buffer_size: buffer cho phần đầu response từ upstream, thường chứa response headers.
- proxy_buffers: các buffer dùng để đọc response body từ upstream.
- proxy_request_buffering: quyết định Nginx buffer request body trước khi gửi upstream hay stream body.
- proxy_buffering: quyết định Nginx buffer response từ upstream trước/trong khi gửi client.

Không tăng tất cả các buffer lên rất lớn để xử lý file lớn. Buffer lớn có thể làm tăng mức tiêu thụ memory khi có nhiều request đồng thời.

### 2.4. client_body_temp_path

Temporary file cho request body được ghi dưới client_body_temp_path:

```nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
```

Thư mục cần:

- Tồn tại trước khi Nginx xử lý request.
- Có quyền ghi cho user chạy worker.
- Có dung lượng và inode đủ.
- Nằm trên filesystem có hiệu năng phù hợp.
- Có chính sách cleanup/monitoring rõ ràng.

Không đặt thư mục này trên filesystem read-only nếu Nginx cần ghi body. Với container, cần cân nhắc ephemeral storage limit và writable volume. Nếu thư mục nằm trên tmpfs, dữ liệu có thể tiêu thụ RAM và bị mất khi restart.

### 2.5. client_body_timeout

client_body_timeout quy định thời gian tối đa giữa hai lần đọc body liên tiếp từ client:

```nginx
client_body_timeout 30s;
```

Đây không phải giới hạn tổng thời gian để upload hoàn tất. Một client gửi chậm nhưng đều đặn vẫn có thể giữ request lâu hơn 30 giây mà không vi phạm timeout. Nếu client ngừng gửi quá khoảng thời gian này giữa hai lần đọc, Nginx đóng request.

Điểm này rất quan trọng khi kiểm thử client chậm. Cần phân biệt upload lâu vì tốc độ thấp với upload bị treo vì không gửi thêm dữ liệu.

### 2.6. client_header_timeout

client_header_timeout kiểm soát thời gian Nginx chờ client gửi hết request headers:

```nginx
client_header_timeout 15s;
```

Đây là timeout khác với client_body_timeout. Một client gửi header chậm có thể giữ connection trước khi Nginx bắt đầu xử lý body. Có thể dùng để giảm nguy cơ slow-header connection chiếm tài nguyên quá lâu.

### 2.7. Kích thước body và request không có Content-Length

Request có thể gửi body bằng Content-Length hoặc transfer encoding dạng chunked. Nginx vẫn áp dụng giới hạn body khi đọc dữ liệu, kể cả khi không có Content-Length ban đầu.

Không dựa duy nhất vào header Content-Length do client gửi để bảo vệ backend. Nginx phải kiểm tra body thực tế theo policy.

Với HTTP/1.1 chunked request, nếu muốn stream body qua proxy, cần bảo đảm phiên bản HTTP dùng để proxy hỗ trợ transfer phù hợp. Có thể đặt proxy_http_version 1.1 rõ ràng khi cấu hình proxy_request_buffering off.

## 3. Buffer request khi proxy upload

### 3.1. proxy_request_buffering on

Mặc định proxy_request_buffering là on. Nginx đọc toàn bộ request body trước khi gửi request tới upstream:

```nginx
location /upload/ {
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
```

Lợi ích:

- Backend không cần giữ connection trong suốt thời gian client upload chậm.
- Nginx có thể xác định body vượt giới hạn trước khi chuyển tới backend.
- Request đã được nhận đầy đủ trước khi bắt đầu upstream request.
- Có nhiều cơ hội retry upstream hơn trước khi body được gửi.

Chi phí:

- Nginx giữ connection client lâu trong lúc nhận body.
- Body lớn có thể ghi temporary file.
- Temporary storage cần đủ dung lượng và I/O.
- Upload chậm có thể làm tăng số connection và file tạm đang tồn tại.

### 3.2. proxy_request_buffering off

Khi tắt buffering, Nginx gửi body tới upstream ngay khi đọc được từ client:

```nginx
location /upload-stream/ {
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_pass http://upload_backend/;
}
```

Lợi ích:

- Backend có thể bắt đầu xử lý dữ liệu trước khi client gửi xong.
- Giảm nhu cầu ghi toàn bộ request body vào temporary file.
- Có thể phù hợp với streaming upload hoặc backend xử lý theo chunk.

Chi phí và giới hạn:

- Backend phải chịu connection lâu từ client chậm.
- Upstream có thể bị chiếm tài nguyên trong thời gian upload.
- Nếu Nginx đã bắt đầu gửi body tới một upstream, không thể chuyển request sang upstream khác để retry như khi body còn được buffer đầy đủ.
- Phải kiểm tra backpressure, timeout và behavior khi client ngắt kết nối.

### 3.3. So sánh hai chế độ

| Tiêu chí | proxy_request_buffering on | proxy_request_buffering off |
| --- | --- | --- |
| Gửi body tới backend | Sau khi nhận đầy đủ body | Trong khi đang nhận body |
| Temporary file request | Có thể dùng | Giảm nhu cầu buffer toàn bộ body |
| Backend chịu ảnh hưởng client chậm | Ít hơn trong giai đoạn upload | Nhiều hơn |
| Backend bắt đầu xử lý sớm | Không | Có |
| Retry sang upstream khác | Có thể trước khi gửi body | Bị hạn chế sau khi bắt đầu gửi body |
| Phù hợp | Upload thông thường, backend không cần streaming | Streaming upload, xử lý theo chunk |
| Rủi ro chính | Disk I/O và temporary storage | Giữ upstream connection lâu |

### 3.4. Chọn theo loại ứng dụng

Dùng buffering on khi backend chỉ cần xử lý sau khi có đầy đủ file, hoặc khi muốn bảo vệ backend khỏi tốc độ upload của client. Dùng buffering off khi ứng dụng thực sự cần streaming và có khả năng xử lý backpressure.

Không tắt buffering chỉ vì file lớn. File lớn có thể được buffer ra disk; quyết định cần dựa trên throughput, disk capacity, backend concurrency và yêu cầu latency.

### 3.5. Upload có nhiều lớp proxy

Nếu request đi qua edge Nginx rồi gateway Nginx, mỗi hop có policy riêng. Edge có thể buffer body trước khi gửi gateway; gateway lại buffer trước application.

Điều này có thể tạo nhiều lần ghi temporary file và tăng disk I/O. Nếu cần streaming end-to-end, phải kiểm tra proxy_request_buffering tại từng hop và đảm bảo HTTP version phù hợp.

Một hop tắt buffering không giúp streaming end-to-end nếu hop phía trước vẫn đợi nhận đủ body. Ngược lại, một hop bật buffering có thể bảo vệ backend phía sau khỏi client chậm.

## 4. Buffer response khi tải xuống lớn

### 4.1. proxy_buffering on

Mặc định proxy_buffering là on. Nginx đọc response từ upstream vào các buffer và có thể ghi phần dư ra temporary file trước/trong khi gửi cho client:

```nginx
location /download/ {
    proxy_buffering on;
    proxy_pass http://download_backend;
}
```

Lợi ích:

- Backend có thể gửi response nhanh hơn và giải phóng connection sớm hơn.
- Client chậm không nhất thiết giữ backend connection trong toàn bộ thời gian tải.
- Nginx có thể điều tiết tốc độ gửi downstream.
- Có thể hấp thụ khác biệt tốc độ giữa upstream và client.

Chi phí:

- Tốn memory cho response buffers.
- Response lớn có thể ghi temporary file.
- Cần dung lượng, inode và I/O cho proxy temp path.
- Nginx vẫn giữ client connection trong suốt quá trình gửi response.

### 4.2. proxy_buffering off

Khi tắt response buffering:

```nginx
location /download-stream/ {
    proxy_buffering off;
    proxy_pass http://download_backend;
}
```

Nginx chuyển response tới client ngay khi nhận từ upstream. Nếu client đọc chậm, backpressure có thể truyền ngược tới upstream. Backend có thể phải giữ connection và tiếp tục gửi chậm theo client.

Cách này có thể phù hợp với streaming response, event stream hoặc ứng dụng cần dữ liệu được chuyển tiếp ngay. Với tải file lớn thông thường, buffering on thường giúp tách tốc độ backend khỏi tốc độ client tốt hơn.

### 4.3. Phân biệt proxy_buffering với proxy_request_buffering

| Directive | Hướng dữ liệu | Câu hỏi |
| --- | --- | --- |
| proxy_request_buffering | Client → Nginx → upstream | Nginx nhận hết upload rồi mới gửi backend hay stream ngay? |
| proxy_buffering | Upstream → Nginx → client | Nginx buffer response hay chuyển ngay tới client? |

Hai directive độc lập. Có thể buffer request nhưng stream response, hoặc stream request nhưng buffer response. Chọn từng chế độ theo workload.

### 4.4. proxy_buffer_size và proxy_buffers

Ví dụ:

```nginx
location /download/ {
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
    proxy_pass http://download_backend;
}
```

- proxy_buffer_size dùng cho phần đầu response từ upstream, thường chứa response headers.
- proxy_buffers xác định số lượng và kích thước buffer bổ sung cho response.
- proxy_busy_buffers_size giới hạn phần buffer đang bận gửi tới client trong khi phần còn lại có thể tiếp tục đọc từ upstream.

Các giá trị trên là ví dụ. Tính toán theo response headers, concurrency, memory budget và kích thước dữ liệu thực tế. Không dùng buffer size quá lớn để thay thế việc thiết kế temporary storage.

### 4.5. proxy_temp_path

Khi response không vừa trong buffers, Nginx có thể ghi dữ liệu ra proxy temporary files:

```nginx
http {
    proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
}
```

Thư mục cần quyền ghi và dung lượng phù hợp. Theo dõi dung lượng, inode, disk latency và file cleanup. Nếu nhiều download lớn cùng lúc, temporary storage có thể tăng nhanh.

### 4.6. proxy_max_temp_file_size

Directive này giới hạn kích thước tối đa của response được ghi vào temporary file khi proxy buffering bật:

```nginx
proxy_max_temp_file_size 512m;
```

Giá trị 0 tắt việc ghi response vào temporary file. Khi đó Nginx phải điều tiết theo các buffer có sẵn và tốc độ downstream; upstream có thể bị backpressure sớm hơn.

Không đặt 0 chỉ để tránh disk I/O mà chưa đo tác động tới upstream connections. Cũng không đặt giới hạn quá cao mà không tính tổng dung lượng khi có nhiều response đồng thời.

### 4.7. proxy_temp_file_write_size

Directive này điều khiển kích thước dữ liệu mỗi lần ghi vào temporary file:

```nginx
proxy_temp_file_write_size 64k;
```

Điều chỉnh theo buffer size và filesystem. Giá trị quá nhỏ có thể tăng số lần ghi; giá trị quá lớn có thể làm tăng lượng dữ liệu mỗi lần ghi. Đo trong workload thực tế thay vì chọn chỉ dựa vào một file download.

### 4.8. Header X-Accel-Buffering

Upstream có thể gửi X-Accel-Buffering để điều khiển response buffering. Nếu ứng dụng gửi header này, Nginx có thể thay đổi hành vi buffer theo response.

Không để backend không tin cậy tự do quyết định buffering cho mọi route. Có thể cấu hình policy ignore header nếu cần kiểm soát từ Nginx, nhưng phải kiểm tra tác động với các endpoint streaming vốn cần buffering off.

## 5. Phục vụ file tĩnh dung lượng lớn

### 5.1. Static file qua root hoặc alias

Nginx có thể phục vụ file trực tiếp mà không cần proxy tới application:

```nginx
server {
    listen 8080;
    server_name files.lab.test;

    location /files/ {
        alias /srv/files/;
        sendfile on;
    }
}
```

Với URL /files/archive.bin, Nginx tìm file /srv/files/archive.bin. Cần kiểm tra đường dẫn, quyền đọc và quyền traverse thư mục.

### 5.2. sendfile

sendfile cho phép Nginx sử dụng cơ chế kernel để chuyển dữ liệu file tới socket hiệu quả hơn trong các điều kiện hỗ trợ:

```nginx
sendfile on;
```

Đây là lựa chọn thường dùng cho static file lớn. Nó không thay thế disk capacity, network throughput hoặc kiểm soát concurrency. Kiểm tra behavior với filesystem, container volume và platform thực tế.

### 5.3. Range request và resume

HTTP Range cho phép client yêu cầu một phần của file. Nginx static file module hỗ trợ byte ranges trong các trường hợp thông thường.

Ví dụ:

```bash
curl -H 'Range: bytes=0-1048575' \
  -D headers.txt \
  -o first-megabyte.bin \
  http://127.0.0.1:18092/static/large.bin
```

Kỳ vọng response 206 Partial Content và Content-Range phù hợp. Range giúp client tải lại một phần hoặc tiếp tục download nếu server và client hỗ trợ.

Đối với file qua upstream, khả năng resume còn phụ thuộc application backend có xử lý Range/If-Range đúng hay không. Không giả định mọi reverse-proxied download đều tự hỗ trợ resume.

### 5.4. Content-Length và streaming response

Nếu backend biết trước kích thước file, Content-Length giúp client hiển thị tiến độ và phát hiện response bị cắt. Với streaming response không biết trước kích thước, có thể dùng transfer framing phù hợp với HTTP version.

Kiểm tra response thực tế qua Nginx, vì buffering, compression hoặc transformation có thể thay đổi cách truyền dữ liệu.

## 6. Timeout và client chậm

### 6.1. Không có một timeout duy nhất cho toàn request

Nginx có nhiều timeout cho các giai đoạn khác nhau:

| Directive | Giai đoạn | Ý nghĩa |
| --- | --- | --- |
| client_header_timeout | Client gửi headers | Thời gian nhận request headers |
| client_body_timeout | Client gửi body | Khoảng thời gian giữa hai lần đọc body |
| send_timeout | Nginx gửi response tới client | Khoảng thời gian giữa hai lần ghi thành công |
| proxy_connect_timeout | Nginx kết nối upstream | Thời gian thiết lập kết nối |
| proxy_send_timeout | Nginx gửi request tới upstream | Khoảng thời gian giữa hai lần ghi |
| proxy_read_timeout | Nginx đọc response từ upstream | Khoảng thời gian giữa hai lần đọc |
| keepalive_timeout | Client connection idle | Thời gian giữ keepalive connection |

Các timeout dạng khoảng giữa thao tác I/O không phải tổng deadline của request. Một request truyền dữ liệu liên tục có thể kéo dài lâu hơn giá trị timeout mà không bị ngắt.

### 6.2. client_body_timeout không phải tổng thời gian upload

Ví dụ:

```nginx
client_body_timeout 30s;
```

Nếu client gửi từng phần dữ liệu và không để khoảng trống giữa hai lần đọc vượt 30 giây, upload có thể kéo dài nhiều phút mà vẫn không vi phạm timeout. Nếu client ngừng gửi body trong thời gian vượt ngưỡng, Nginx có thể đóng request.

Khi kiểm thử, ghi tốc độ upload và thời điểm backend nhận chunk đầu tiên. Không kết luận timeout hoạt động sai chỉ vì tổng upload time dài hơn 30 giây.

### 6.3. proxy_send_timeout và proxy_read_timeout

Ví dụ:

```nginx
proxy_connect_timeout 5s;
proxy_send_timeout 60s;
proxy_read_timeout 60s;
```

- proxy_connect_timeout giới hạn thời gian thiết lập kết nối upstream.
- proxy_send_timeout đo khoảng thời gian giữa các lần ghi request tới upstream.
- proxy_read_timeout đo khoảng thời gian giữa các lần đọc response từ upstream.

Nếu backend đang xử lý lâu mà chưa gửi byte nào, proxy_read_timeout có thể hết hạn. Nếu backend gửi dữ liệu đều đặn, tổng thời gian response có thể dài hơn timeout.

### 6.4. send_timeout cho downstream chậm

```nginx
send_timeout 30s;
```

send_timeout giới hạn khoảng thời gian giữa các lần ghi response tới client. Nó không giới hạn tổng thời gian download.

Một client tải đều ở tốc độ thấp có thể vẫn giữ kết nối lâu hơn 30 giây. Một client ngừng đọc đủ lâu có thể bị Nginx đóng connection.

### 6.5. Tách timeout theo location

Upload và download có profile khác nhau. Có thể cấu hình riêng:

```nginx
location /upload/ {
    client_body_timeout 120s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}

location /download/ {
    send_timeout 60s;
    proxy_read_timeout 120s;
    proxy_buffering on;
    proxy_pass http://download_backend;
}
```

Các giá trị chỉ là ví dụ. Tăng timeout phải đi kèm giới hạn kích thước, concurrency, rate và capacity. Timeout quá dài có thể làm connection bị giữ lâu và tăng nguy cơ cạn tài nguyên.

### 6.6. Slowloris và slow body

Client gửi headers hoặc body rất chậm có thể giữ connection. Các biện pháp thường phối hợp:

- client_header_timeout.
- client_body_timeout.
- client_max_body_size.
- limit_conn theo key phù hợp.
- Firewall/load balancer connection limits.
- Rate limiting ở lớp phù hợp.
- Monitoring active connections và request duration.

Không chỉ tăng timeout để hỗ trợ client chậm. Phải xác định tốc độ tối thiểu, thời gian tối đa theo nghiệp vụ và capacity.

## 7. Giới hạn tốc độ download

### 7.1. limit_rate

Nginx có thể giới hạn tốc độ gửi response cho một request:

```nginx
location /downloads/ {
    limit_rate 512k;
    root /srv/www;
}
```

Giá trị 512k là khoảng 512 KiB/s theo cách biểu diễn size của Nginx. limit_rate áp dụng cho response của một request/connection; nó không phải quota tổng hợp theo user trên nhiều connection.

### 7.2. limit_rate_after

Có thể cho phép một phần đầu response truyền nhanh trước khi áp dụng rate:

```nginx
location /downloads/ {
    limit_rate_after 1m;
    limit_rate 512k;
    root /srv/www;
}
```

Ví dụ cho phép 1 MB đầu truyền trước khi giới hạn phần còn lại. Cách này có thể cải thiện cảm nhận ban đầu khi tải file, nhưng cần kiểm thử với nhiều client và connection song song.

### 7.3. Rate limit không thay thế kiểm soát concurrency

Một client có thể mở nhiều connection để tải song song. limit_rate trên từng request không đảm bảo tổng tốc độ của client không vượt một ngưỡng chung.

Nếu cần giới hạn tổng concurrency hoặc tổng băng thông theo account, cần policy ở gateway/application hoặc hệ thống rate limit có trạng thái chung. Kết hợp limit_conn và rate limit phù hợp với key đã xác minh.

## 8. Temporary storage và tài nguyên hệ thống

### 8.1. Hai loại temporary file chính

| Directive | Dữ liệu ghi | Khi nào có thể phát sinh |
| --- | --- | --- |
| client_body_temp_path | Request body từ client | Upload lớn hoặc buffering request |
| proxy_temp_path | Response body từ upstream | Response buffering vượt memory buffers |

Hai thư mục có thể nằm trên cùng filesystem hoặc tách riêng. Nếu cùng filesystem, upload và download đồng thời có thể cạnh tranh dung lượng và I/O.

### 8.2. Ước lượng dung lượng

Một phép ước lượng sơ bộ cho temporary storage:

- Số upload đang buffer × kích thước body trung bình.
- Số download đang buffer × phần response chưa gửi xong.
- Thêm khoảng trống cho log, file hệ thống và các workload khác.
- Cộng biên an toàn cho burst và file lớn nhất.

Ví dụ, 20 upload đồng thời với body 100 MB có thể cần tới khoảng 2 GB temporary storage nếu toàn bộ body được buffer ra disk. Đây là ước lượng capacity, không phải công thức chính xác vì một phần body có thể nằm trong memory hoặc đã được chuyển tiếp.

### 8.3. Filesystem và inode

Theo dõi:

- Dung lượng còn trống.
- Inode còn trống.
- IOPS và disk latency.
- Filesystem quota.
- Mount options.
- Container ephemeral storage.
- Disk pressure trên Kubernetes node.
- Permission và ownership.
- SELinux/AppArmor policy.

Disk đầy có thể làm upload/download lỗi dù Nginx config hợp lệ. Một thư mục có đủ dung lượng nhưng hết inode cũng có thể không tạo được temporary file mới.

### 8.4. Tách volume cho temporary data

Trong môi trường container, có thể mount volume riêng cho temp data. Cần bảo đảm:

- Directory được tạo trước khi Nginx khởi động.
- Worker user có quyền ghi.
- Volume không bị read-only.
- Capacity limit đủ cho peak load.
- Cleanup khi container được thay thế.
- Không dùng volume chia sẻ với dữ liệu nghiệp vụ cần giữ nếu Nginx có thể xóa temporary files.

Temporary files là dữ liệu trung gian. Không dựa vào chúng để lưu file upload bền vững; application phải ghi file vào storage chính thức.

### 8.5. Memory và concurrency

Mỗi request có thể dùng nhiều buffers và giữ socket/file descriptor. Khi concurrency tăng, tổng memory pressure tăng dù từng buffer nhỏ.

Theo dõi:

- Active connections.
- Worker process memory.
- File descriptors.
- Buffer/temp file activity.
- Request duration.
- CPU và disk wait.
- Upstream active connections.

Không tăng worker_connections mà bỏ qua giới hạn file descriptor, memory và backend capacity.

## 9. Thiết kế bài kiểm thử tải lớn

### 9.1. Chọn kích thước test

Chọn các mức dữ liệu đại diện:

| Mức | Kích thước ví dụ | Mục tiêu |
| --- | ---: | --- |
| Nhỏ | 1 MB | Baseline |
| Trung bình | 16 MB | Buffer transition |
| Lớn | 64 MB | Temporary file và throughput |
| Rất lớn | 128 MB | Kiểm tra giới hạn được cấu hình |
| Vượt giới hạn | 129 MB | Xác nhận 413 |

Các con số chỉ là ví dụ cho lab có client_max_body_size 128m. Production cần dùng kích thước thực tế và policy của ứng dụng.

### 9.2. Kiểm tra upload

Với mỗi mức kích thước, ghi:

- HTTP status.
- Upload bytes.
- Upload time.
- Average throughput.
- Request ID.
- Thời điểm backend nhận chunk đầu tiên.
- Thời điểm backend nhận chunk cuối.
- Temporary storage usage.
- CPU, memory và disk I/O.

So sánh proxy_request_buffering on và off.

### 9.3. Kiểm tra download

Ghi:

- HTTP status.
- Content-Length hoặc bytes thực nhận.
- Download duration.
- Throughput.
- Hash của file nếu cần xác nhận integrity.
- Upstream response completion time.
- Temporary file usage.
- Active upstream connections.

So sánh proxy_buffering on và off với client nhanh và client chậm.

### 9.4. Kiểm tra client chậm

Dùng curl --limit-rate để giới hạn tốc độ:

```bash
curl --limit-rate 512k ...
```

Đối với upload, giới hạn tốc độ gửi body. Đối với download, giới hạn tốc độ nhận response. Quan sát xem backend có bị giữ connection lâu hay Nginx buffer dữ liệu ra temporary storage.

### 9.5. Kiểm tra concurrency

Không chỉ test một file đơn lẻ. Chạy nhiều upload/download đồng thời để tìm:

- Disk capacity exhaustion.
- File descriptor exhaustion.
- Backend connection saturation.
- Queueing và latency.
- 413/408/499/502/504.
- Buffer/temp file growth.
- CPU và memory pressure.

Tăng concurrency từ từ và có giới hạn trong staging. Không tạo tải vượt năng lực production khi chưa có kế hoạch kiểm soát.

### 9.6. Xác nhận nội dung

Với upload, backend có thể tính SHA-256 trong lúc nhận body. So sánh hash ở client và backend để xác nhận không mất hoặc đổi dữ liệu.

Với download, so sánh file nhận được với hash nguồn. Kiểm tra kích thước thực nhận, Content-Length và status. Một response 200 nhưng file bị cắt hoặc sai nội dung vẫn là test thất bại.

## 10. Lab: upload/download lớn và client chậm

Lab dùng Linux/WSL, Nginx, Node.js và curl. Tất cả listener bind loopback. Không chạy cấu hình thử nghiệm trên Nginx production.

### 10.1. Sơ đồ và cổng

```text
curl
 |
 | upload / slow upload
 | slow download
 v
NGINX 127.0.0.1:18092
 |
 +---- client body buffer/temp
 |
 +---- proxy request buffering on/off
 |
 +---- proxy response buffering on/off
 |
 +---- proxy temp files
 |
 v
Node.js 127.0.0.1:3209
   /upload
   /download/<megabytes>
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18092 |
| Node.js backend | 127.0.0.1:3209 |
| Client body temp | /tmp/nginx-large/client_body |
| Proxy temp | /tmp/nginx-large/proxy_temp |
| Access log | /tmp/nginx-large/access.log |
| Error log | /tmp/nginx-large/error.log |

### 10.2. Tạo thư mục lab

```bash
mkdir -p /tmp/nginx-large/client_body
mkdir -p /tmp/nginx-large/proxy_temp
mkdir -p /tmp/nginx-large/static
```

Nginx worker cần quyền ghi vào hai thư mục temporary và quyền đọc file static. Nếu chạy Nginx bằng user khác, điều chỉnh ownership/permissions phù hợp.

### 10.3. Tạo backend Node.js

Tạo file /tmp/nginx-large/app.js:

```javascript
const http = require("node:http");
const crypto = require("node:crypto");

const server = http.createServer((req, res) => {
  const requestId = req.headers["x-request-id"] || "-";

  if (req.method === "POST" && req.url === "/upload") {
    const startedAt = Date.now();
    const hash = crypto.createHash("sha256");
    let bytes = 0;
    let firstChunkAt = null;

    console.log(JSON.stringify({
      event: "upload-request-start",
      requestId,
      time: new Date(startedAt).toISOString()
    }));

    req.on("data", (chunk) => {
      if (firstChunkAt === null) {
        firstChunkAt = Date.now();
        console.log(JSON.stringify({
          event: "upload-first-chunk",
          requestId,
          elapsedMs: firstChunkAt - startedAt
        }));
      }
      bytes += chunk.length;
      hash.update(chunk);
    });

    req.on("end", () => {
      const record = {
        event: "upload-complete",
        requestId,
        bytes,
        sha256: hash.digest("hex"),
        durationMs: Date.now() - startedAt
      };
      console.log(JSON.stringify(record));
      res.writeHead(200, {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        "X-Request-ID": requestId
      });
      res.end(JSON.stringify(record) + "\n");
    });

    req.on("aborted", () => {
      console.log(JSON.stringify({
        event: "upload-aborted",
        requestId,
        bytes
      }));
    });
    return;
  }

  const match = req.url.match(/^\/download\/([0-9]+)$/);
  if (req.method === "GET" && match) {
    const mb = Math.min(Math.max(Number(match[1]) || 1, 1), 256);
    const totalBytes = mb * 1024 * 1024;
    const chunk = Buffer.alloc(64 * 1024, 0x61);
    let sent = 0;
    const startedAt = Date.now();

    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": String(totalBytes),
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });

    function pump() {
      while (sent < totalBytes) {
        const length = Math.min(chunk.length, totalBytes - sent);
        sent += length;
        const data = length === chunk.length ? chunk : chunk.subarray(0, length);
        if (!res.write(data)) {
          res.once("drain", pump);
          return;
        }
      }
      res.end(() => {
        console.log(JSON.stringify({
          event: "download-generated",
          requestId,
          bytes: sent,
          durationMs: Date.now() - startedAt
        }));
      });
    }

    res.on("close", () => {
      if (!res.writableEnded) {
        console.log(JSON.stringify({
          event: "download-client-closed",
          requestId,
          bytesGenerated: sent
        }));
      }
    });

    pump();
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not found\n");
});

server.listen(3209, "127.0.0.1", () => {
  console.log("large-transfer lab backend listening on 127.0.0.1:3209");
});
```

Backend nhận upload theo stream, tính số byte và SHA-256 mà không giữ toàn bộ file trong memory. Download được phát theo chunk 64 KiB và có backpressure khi socket không nhận thêm dữ liệu.

Chạy:

```bash
node /tmp/nginx-large/app.js
```

### 10.4. Tạo Nginx configuration

Tạo file /tmp/nginx-large/nginx.conf:

```nginx
worker_processes 2;
pid /tmp/nginx-large/nginx.pid;
error_log /tmp/nginx-large/error.log info;

events {
    worker_connections 512;
}

http {
    client_max_body_size 128m;
    client_body_buffer_size 128k;
    client_body_temp_path /tmp/nginx-large/client_body 1 2;
    client_body_timeout 30s;
    client_header_timeout 15s;

    proxy_temp_path /tmp/nginx-large/proxy_temp 1 2;

    proxy_connect_timeout 5s;
    proxy_send_timeout 60s;
    proxy_read_timeout 60s;
    proxy_http_version 1.1;

    log_format large_transfer
        '$time_iso8601 request_id=$request_id '
        'method=$request_method uri=$uri status=$status '
        'request_length=$request_length request_time=$request_time '
        'body_bytes_sent=$body_bytes_sent '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_response_time=$upstream_response_time';

    access_log /tmp/nginx-large/access.log large_transfer;

    upstream large_backend {
        server 127.0.0.1:3209;
    }

    server {
        listen 127.0.0.1:18092;
        server_name large.lab.test;

        send_timeout 30s;

        location = /upload-buffered {
            proxy_request_buffering on;
            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend/upload;
        }

        location = /upload-stream {
            proxy_request_buffering off;
            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend/upload;
        }

        location /download/ {
            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;
            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 512m;

            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend;
        }

        location /download-stream/ {
            rewrite ^/download-stream/(.*)$ /download/$1 break;
            proxy_buffering off;

            proxy_set_header X-Request-ID $request_id;
            add_header X-Request-ID $request_id always;
            proxy_pass http://large_backend;
        }

        location /static/ {
            alias /tmp/nginx-large/static/;
            sendfile on;
        }
    }
}
```

Các location upload-buffered và upload-stream cùng gửi tới backend /upload nhưng khác chế độ request buffering. Hai location download dùng cùng backend route /download/MB nhưng khác response buffering.

### 10.5. Kiểm tra và khởi động Nginx

```bash
nginx -t -c /tmp/nginx-large/nginx.conf
nginx -c /tmp/nginx-large/nginx.conf
ss -lntp | grep -E '18092|3209'
```

Nếu cần prefix riêng cho lab, dùng tham số -p trỏ tới thư mục lab. Xác nhận Nginx listener và Node.js backend đều chỉ bind loopback.

### 10.6. Tạo payload upload

Tạo file 64 MB:

```bash
dd if=/dev/zero of=/tmp/nginx-large/payload.bin bs=1M count=64 status=progress
sha256sum /tmp/nginx-large/payload.bin
```

Ghi lại hash phía client để so sánh với hash backend trả về.

### 10.7. Upload với buffering bật

```bash
curl --noproxy '*' -sS -D /tmp/nginx-large/upload-buffered.headers \
  -o /tmp/nginx-large/upload-buffered.json \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-buffered

cat /tmp/nginx-large/upload-buffered.json
```

Kỳ vọng status 200, backend nhận đủ 64 MB và SHA-256 khớp với file nguồn. Trong log Node.js, upload-first-chunk thường xuất hiện sau khi Nginx đã nhận đủ request body vì proxy_request_buffering đang bật.

### 10.8. Upload với streaming

```bash
curl --noproxy '*' -sS -D /tmp/nginx-large/upload-stream.headers \
  -o /tmp/nginx-large/upload-stream.json \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-stream

cat /tmp/nginx-large/upload-stream.json
```

Kỳ vọng backend nhận chunk đầu sớm hơn trong quá trình client upload. So sánh duration, bytes và SHA-256 với chế độ buffered.

### 10.9. Upload chậm

Giới hạn tốc độ upload xuống 512 KiB/s:

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/payload.bin \
  -w 'status=%{http_code} uploaded=%{size_upload} total=%{time_total}s\n' \
  http://127.0.0.1:18092/upload-buffered
```

Lặp lại với /upload-stream. So sánh thời điểm backend nhận chunk đầu tiên và số connection upstream đang hoạt động. Ở chế độ buffered, backend thường không bị giữ connection trong toàn bộ thời gian client upload.

### 10.10. Kiểm tra giới hạn body

Tạo file vượt giới hạn 128 MB, ví dụ 129 MB:

```bash
dd if=/dev/zero of=/tmp/nginx-large/oversize.bin bs=1M count=129 status=progress
```

Gửi:

```bash
curl --noproxy '*' -i \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-large/oversize.bin \
  http://127.0.0.1:18092/upload-buffered
```

Kỳ vọng Nginx trả 413. Với request có Content-Length, Nginx có thể phát hiện vượt giới hạn từ headers trước khi nhận toàn bộ body. Backend không nên có upload-complete event cho request bị Nginx từ chối.

### 10.11. Download lớn với buffering bật

Tải file 64 MB:

```bash
curl --noproxy '*' -sS \
  -o /tmp/nginx-large/download-buffered.bin \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download/64

sha256sum /tmp/nginx-large/download-buffered.bin
```

Kỳ vọng status 200, kích thước 64 MB và hash tương ứng với nội dung backend phát. Quan sát Node.js log: backend có thể hoàn tất gửi response tới Nginx trước khi client tải xong.

### 10.12. Download chậm với buffering bật

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download/64
```

Client mất nhiều thời gian hơn để nhận file. Với proxy_buffering on, Nginx có thể đọc response nhanh từ backend và giữ phần dư trong memory/temp file. Theo dõi proxy_temp_path và backend completion time.

### 10.13. Download chậm với buffering tắt

```bash
curl --noproxy '*' --limit-rate 512k -sS \
  -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} total=%{time_total}s\n' \
  http://127.0.0.1:18092/download-stream/64
```

So sánh với /download/64. Khi buffering off, tốc độ client có thể tạo backpressure tới backend và kéo dài thời gian backend giữ connection.

### 10.14. Quan sát temporary storage

Trong lúc upload/download lớn đang chạy, kiểm tra:

```bash
du -sh /tmp/nginx-large/client_body
du -sh /tmp/nginx-large/proxy_temp
df -h /tmp
df -i /tmp
```

Thời điểm kiểm tra quan trọng vì Nginx có thể xóa temporary file sau khi request hoàn tất. Chạy test chậm hoặc file lớn hơn nếu cần quan sát rõ hơn.

### 10.15. Kiểm tra static file và Range

Tạo file static:

```bash
dd if=/dev/zero of=/tmp/nginx-large/static/large.bin bs=1M count=64 status=progress
```

Tải một phần đầu file:

```bash
curl --noproxy '*' -H 'Range: bytes=0-1048575' \
  -D /tmp/nginx-large/range.headers \
  -o /tmp/nginx-large/range.bin \
  http://127.0.0.1:18092/static/large.bin

cat /tmp/nginx-large/range.headers
```

Kỳ vọng 206 Partial Content và Content-Range mô tả đúng byte range. Kiểm tra file range có kích thước 1 MiB.

### 10.16. Kiểm tra access/error logs

```bash
tail -n 100 /tmp/nginx-large/access.log
tail -n 100 /tmp/nginx-large/error.log
```

Đối chiếu request ID, request_length, request_time, status và upstream response time. Không ghi hoặc chia sẻ body upload, token hoặc dữ liệu nhạy cảm trong log.

### 10.17. Dọn lab

Dừng Nginx lab:

```bash
nginx -s quit -c /tmp/nginx-large/nginx.conf
```

Dừng Node.js bằng Ctrl+C trong terminal đang chạy backend. Chỉ xóa thư mục /tmp/nginx-large khi không còn cần payload/log để phân tích. Không dùng lệnh dọn dẹp toàn hệ thống trên máy dùng chung.

## 11. Đọc kết quả kiểm thử

### 11.1. Upload buffering

| Quan sát | Buffering on | Buffering off |
| --- | --- | --- |
| Backend nhận chunk đầu | Sau khi Nginx nhận đủ body | Trong lúc client đang gửi |
| Backend connection duration | Thường ngắn hơn với client chậm | Có thể gần bằng thời gian upload |
| Request temp file | Có thể phát sinh | Giảm nhu cầu buffer toàn bộ body |
| Retry sau khi upstream lỗi | Có thể trước khi body được gửi | Hạn chế sau khi đã gửi body |
| Phù hợp | Bảo vệ backend khỏi client chậm | Streaming upload |

### 11.2. Download buffering

| Quan sát | Buffering on | Buffering off |
| --- | --- | --- |
| Backend gửi response | Nginx có thể đọc nhanh và buffer | Có thể bị backpressure từ client |
| Client chậm | Nginx giữ buffer/temp file | Upstream có thể phải chờ |
| Temporary response file | Có thể phát sinh | Thường giảm/không dùng cho response này |
| Backend connection duration | Có thể ngắn hơn | Có thể kéo dài |
| Phù hợp | Download lớn thông thường | Streaming cần chuyển tiếp ngay |

### 11.3. Các biến log cần theo dõi

Có thể ghi:

```nginx
log_format transfer
    'request_id=$request_id '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_response_time=$upstream_response_time';
```

Diễn giải:

- request_length giúp ước lượng kích thước request line, headers và body nhận được.
- request_time bao gồm thời gian nhận request và gửi response ở Nginx.
- body_bytes_sent là số byte response body Nginx gửi client.
- upstream_response_time cho biết thời gian nhận response từ upstream.
- status giúp phân biệt success, client abort và lỗi gateway.

Không dùng request_time như thời gian backend thuần túy. Với download chậm, request_time có thể lớn vì Nginx phải gửi response tới client lâu.

### 11.4. Kiểm tra integrity

Upload backend ghi timestamp khi nhận request và chunk đầu tiên, đồng thời trả bytes và SHA-256. So sánh timestamp bắt đầu ở client với event upload-request-start để thấy backend bắt đầu nhận request khi nào. Với buffering on, event này thường xuất hiện sau khi client gửi xong body; với buffering off, nó thường xuất hiện trong lúc client vẫn đang upload.

So sánh hash với:

```bash
sha256sum /tmp/nginx-large/payload.bin
```

Download lab phát byte 0x61 lặp lại, nên có thể tính hash file nhận được và so sánh giữa các chế độ buffering. Nếu hai chế độ tạo nội dung khác nhau, kiểm tra truncation, client abort, proxy timeout và backend stream logic.

### 11.5. Đo throughput

Throughput gần đúng:

```text
throughput = bytes_transferred / elapsed_seconds
```

Đổi đơn vị rõ ràng giữa bit/s và byte/s. curl --limit-rate thường dùng đơn vị byte; dashboard network interface có thể hiển thị bit/s. Không so sánh hai số khác đơn vị.

### 11.6. Đánh giá backend occupancy

So sánh thời điểm Node.js ghi upload-first-chunk và upload-complete. Với download, quan sát download-generated và thời điểm curl hoàn tất.

Nếu backend hoàn tất sớm nhưng client vẫn tải, Nginx đã tách được tốc độ upstream khỏi downstream trong test đó. Nếu backend hoàn tất gần cùng thời điểm client, buffering có thể đang tắt, temp file bị giới hạn hoặc response chưa đủ lớn để vượt buffers.

## 12. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Upload trả 413 | Body vượt client_max_body_size | Config hiệu lực ở mọi hop, request size |
| Upload trả 408 | Client gửi body quá chậm hoặc ngừng gửi vượt client_body_timeout | Thời gian giữa các lần gửi |
| Upload lớn lỗi khi disk gần đầy | client_body_temp_path hết dung lượng/inode | df, du, permissions, error log |
| Backend chỉ nhận body sau upload | proxy_request_buffering on | So sánh thời điểm first chunk |
| Backend bị giữ connection lâu khi upload | proxy_request_buffering off và client chậm | Upstream active connections |
| Upload không retry được sang server khác | Body đã bắt đầu gửi tới upstream | proxy_request_buffering và upstream retry |
| Download lớn làm disk tăng | proxy_buffering on ghi temp file | proxy_temp_path và proxy_max_temp_file_size |
| Backend giữ connection lâu khi client chậm | proxy_buffering off | Upstream response time và client rate |
| Download bị cắt | send_timeout, client abort, disk hoặc upstream failure | curl bytes, error log, status |
| Download trả 504 | Upstream không gửi dữ liệu trong proxy_read_timeout | Backend first byte và read timeout |
| Client tải chậm bị ngắt | send_timeout hoặc mạng gián đoạn | Khoảng giữa các lần ghi |
| Temporary file không tạo được | Directory thiếu quyền, read-only hoặc SELinux/AppArmor | Ownership, mount, audit log |
| Disk đầy dù file đã tải xong | Temp file chưa cleanup hoặc log/temp workload khác | du, lsof, cleanup behavior |
| Memory tăng cao | Buffers/concurrency lớn | Worker memory, proxy_buffers, active requests |
| Upload/download chậm dù backend nhanh | Client bandwidth hoặc buffering/temp disk bottleneck | Client rate, disk I/O, upstream time |
| 499 tăng | Client đóng connection trước khi response hoàn tất | Client timeout, download duration |
| 502 tăng | Upstream reset hoặc connect failure | Error log, upstream_addr/status |
| Range trả 200 thay vì 206 | Backend hoặc route không hỗ trợ Range như mong muốn | Response headers, static vs proxy |
| Hash không khớp | Truncation, transformation hoặc test source khác | Content-Length, bytes, checksum |
| Nhiều request cùng lúc làm Nginx quá tải | Connection, file descriptor, disk hoặc upstream capacity | Active connections, worker limits, disk wait |

### 12.1. Quy trình điều tra

1. Xác định lỗi nằm ở upload, upstream processing hay download.
2. Ghi kích thước body/response và request ID.
3. Kiểm tra client_max_body_size và timeout ở từng hop.
4. Xác định request/response buffering mode.
5. Kiểm tra client_body_temp_path và proxy_temp_path.
6. Đọc access/error log và upstream timing.
7. Kiểm tra client có ngừng gửi/đọc hay không.
8. Kiểm tra backend nhận bao nhiêu byte và thời điểm nhận.
9. So sánh hash và Content-Length.
10. Đo disk, memory, CPU và active connections.
11. Chạy lại với concurrency thấp để cô lập nguyên nhân.
12. Điều chỉnh một biến mỗi lần và lặp lại test.

### 12.2. Lệnh quan sát

```bash
nginx -t
nginx -T
df -h
df -i
du -sh /var/cache/nginx/client_temp
du -sh /var/cache/nginx/proxy_temp
ss -tan
tail -n 100 /var/log/nginx/access.log
tail -n 100 /var/log/nginx/error.log
```

Thay đường dẫn theo cấu hình thực tế. nginx -T và logs có thể chứa thông tin nội bộ; kiểm duyệt trước khi chia sẻ.

## 13. Nguyên tắc tuning và triển khai

### 13.1. Không tối ưu chỉ bằng tăng buffer

Tăng buffer có thể giảm số lần ghi temporary file trong một số workload, nhưng cũng tăng memory theo số request đồng thời. Tuning phải xem cả concurrency và tổng memory budget.

### 13.2. Không tắt buffering theo cảm tính

- Upload thông thường: buffering on thường giúp bảo vệ backend.
- Streaming upload: buffering off nếu application hỗ trợ xử lý chunk.
- Download file lớn: buffering on thường giúp giải phóng backend sớm hơn.
- Streaming response: buffering off khi cần chuyển tiếp ngay.

Test bằng traffic thực tế trước khi áp dụng rộng.

### 13.3. Timeout phải đi cùng capacity

Timeout dài hơn làm request được phép tồn tại lâu hơn. Kết hợp với client chậm và concurrency cao, Nginx có thể giữ nhiều connection, buffers và temporary files.

Cần kết hợp:

- Giới hạn body size.
- Timeout theo từng giai đoạn.
- Rate limit và connection limit.
- Temporary storage quota.
- Backend concurrency limit.
- Monitoring và alert.
- Policy client retry/resume.

### 13.4. Đặt giới hạn ở mọi proxy hop

Mỗi proxy có thể có client_max_body_size, buffering và timeout riêng. Tạo bảng policy cho edge, gateway và application ingress. Giới hạn đầu vào ở edge nên phù hợp với giới hạn của lớp sau để tránh nhận dữ liệu lớn rồi mới bị từ chối ở backend.

### 13.5. Upload bền vững thuộc trách nhiệm application/storage

Nginx temporary file chỉ là vùng đệm trung gian. Application cần:

- Xác thực quyền upload.
- Kiểm tra file type và content.
- Đặt quota theo user/tenant.
- Lưu vào durable storage.
- Xử lý file không hoàn tất.
- Quét malware nếu policy yêu cầu.
- Không tin tên file hoặc Content-Type do client cung cấp.

Không coi Nginx đã buffer thành công là file đã được lưu bền vững.

### 13.6. Theo dõi và cảnh báo

Nên theo dõi:

- 413/408/499/502/504 rate.
- Upload/download bytes và duration.
- Active connections.
- Upstream active connections.
- Request body temp usage.
- Proxy temp usage.
- Disk free space và inode.
- Disk latency/throughput.
- Worker memory/CPU.
- Backend upload/download duration.
- Hash/integrity failure nếu application cung cấp.

Đặt cảnh báo trước khi temp filesystem đầy; không đợi Nginx bắt đầu trả 500/5xx.

## 14. Checklist nghiệm thu

### Upload lớn

- [ ] Body dưới giới hạn được chấp nhận.
- [ ] Body vượt giới hạn trả 413.
- [ ] Buffering on gửi body tới backend sau khi Nginx nhận xong.
- [ ] Buffering off stream body trong lúc client upload.
- [ ] SHA-256 backend khớp file nguồn.
- [ ] Temporary path có quyền ghi và đủ dung lượng.
- [ ] Client chậm được xử lý theo timeout đã định.
- [ ] Client abort không làm backend lưu file không hoàn chỉnh ngoài policy.

### Download lớn

- [ ] Response có status và Content-Length đúng.
- [ ] File nhận được đủ byte và hash đúng.
- [ ] Buffering on giải phóng backend sớm hơn khi client chậm.
- [ ] Buffering off được kiểm thử cho streaming endpoint.
- [ ] Proxy temp path đủ capacity.
- [ ] Range/resume hoạt động nếu ứng dụng yêu cầu.
- [ ] send_timeout không ngắt client hợp lệ.
- [ ] Client abort được ghi nhận và cleanup phù hợp.

### Client chậm và concurrency

- [ ] Phân biệt timeout tổng thể với timeout giữa các lần I/O.
- [ ] Test slow upload và slow download.
- [ ] Test nhiều request đồng thời trong staging.
- [ ] Theo dõi memory, disk, inode và file descriptor.
- [ ] Upstream không bị giữ bận ngoài capacity.
- [ ] Rate limit/connection limit phù hợp.
- [ ] Error/access logs đủ để điều tra.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| client_body_buffer_size là giới hạn kích thước upload | client_max_body_size mới là giới hạn body |
| File lớn hơn body buffer sẽ bị từ chối | Nginx có thể ghi phần dư ra temporary file |
| proxy_request_buffering và proxy_buffering là một | Một directive điều khiển request body, directive kia điều khiển response |
| Tắt request buffering luôn tốt cho upload lớn | Backend có thể bị giữ connection theo tốc độ client |
| Bật response buffering giữ toàn bộ response trong RAM | Nginx có thể ghi phần dư ra temporary file |
| client_body_timeout là tổng thời gian upload | Nó đo khoảng giữa các lần đọc body |
| proxy_read_timeout là tổng thời gian response | Nó đo khoảng giữa các lần đọc từ upstream |
| send_timeout là tổng thời gian download | Nó đo khoảng giữa các lần ghi tới client |
| limit_rate giới hạn tổng băng thông một user | Nó áp dụng cho response/request connection, không phải quota tổng hợp user |
| Nginx temp file là durable upload storage | Đây chỉ là dữ liệu tạm |
| nginx -t thành công chứng minh upload lớn hoạt động | Cần test runtime, disk, timeout và backend |
| HTTP 200 nghĩa là file không bị cắt | Cần kiểm tra bytes, Content-Length và hash |
| Một client chậm luôn gây timeout | Nếu I/O tiếp tục đều đặn trong khoảng timeout, request có thể kéo dài lâu |
| Tăng timeout giải quyết mọi lỗi upload | Có thể làm connection bị giữ lâu hơn và tăng áp lực tài nguyên |
| Range request luôn được backend proxy hỗ trợ | Cần kiểm tra ứng dụng upstream và response thực tế |

## 16. Bài tập thực hành

### Bài 1 — Phân biệt các buffer

Giải thích vai trò của client_body_buffer_size, proxy_buffer_size, proxy_buffers, proxy_request_buffering và proxy_buffering. Cho biết directive nào tác động tới upload và directive nào tác động tới download.

### Bài 2 — Kiểm tra 413

Nginx đặt client_max_body_size 32m. Thiết kế test cho file 16 MB, 32 MB và 40 MB. Dự đoán status và xác định backend có nhận request hay không.

### Bài 3 — Upload buffering

Dùng cùng file 64 MB, thử proxy_request_buffering on và off. Ghi thời điểm backend nhận chunk đầu tiên, thời gian hoàn tất và upstream connection duration.

### Bài 4 — Slow upload

Giới hạn client ở 256 KiB/s. Giải thích vì sao client_body_timeout 30s không nhất thiết ngắt một upload kéo dài nhiều phút nếu dữ liệu vẫn đến đều đặn.

### Bài 5 — Download buffering

Dùng response 64 MB và client tải ở 256 KiB/s. So sánh proxy_buffering on/off về backend completion time, temporary disk và connection occupancy.

### Bài 6 — Temporary storage

Thiết kế capacity estimate cho 30 upload đồng thời, mỗi file 80 MB, cùng 20 download response 100 MB. Nêu cách tính khoảng trống và cảnh báo disk/inode.

### Bài 7 — Range và resume

Kiểm tra Range request với static file và file từ upstream. Xác nhận 206, Content-Range và tính toàn vẹn của phần tải lại.

### Bài 8 — Timeout

Phân biệt client_body_timeout, proxy_send_timeout, proxy_read_timeout và send_timeout. Đưa ra ví dụ request bị timeout dù tổng thời gian chưa vượt con số cấu hình.

### Bài 9 — Client abort

Cho client hủy download sau 5 giây. Quan sát status 499 hoặc log tương ứng, backend connection và cleanup temporary file.

### Bài 10 — Concurrency

Chạy nhiều upload/download đồng thời trong staging. Theo dõi memory, disk I/O, file descriptor, active connections và backend latency. Xác định điểm nghẽn đầu tiên.

### Bài 11 — Thiết kế location

Viết hai location upload: một buffered và một streaming. Viết hai location download: một buffered và một streaming. Giải thích workload phù hợp với từng location.

### Bài 12 — Kế hoạch nghiệm thu

Tạo test matrix bao gồm kích thước, tốc độ client, concurrency, buffering mode, expected status, hash, temp storage và latency. Đề xuất ngưỡng go/no-go trước production.

### Tiêu chí nghiệm thu

- Phân biệt đúng các loại buffer và hướng dữ liệu.
- Cấu hình client_max_body_size và temp paths phù hợp.
- Hiểu trade-off của proxy_request_buffering on/off.
- Hiểu trade-off của proxy_buffering on/off.
- Cấu hình timeout theo từng giai đoạn I/O.
- Kiểm thử slow upload/download và concurrency.
- Xác nhận kích thước, Content-Length, Range và checksum.
- Phát hiện 413, 408, 499, 502 và 504.
- Theo dõi temporary storage, memory, disk I/O và backend occupancy.
- Có checklist nghiệm thu trước khi triển khai.

## 17. Tài liệu tham khảo chính thức

- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): client_body_temp_path, client_body_buffer_size, client_body_timeout và send_timeout.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): client_max_body_size, client_header_timeout, sendfile và limit_rate.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_request_buffering, proxy_buffering, proxy buffers, temp files và upstream timeouts.
- [NGINX HTTP Limit Rate](https://nginx.org/en/docs/http/ngx_http_core_module.html#limit_rate): limit_rate và limit_rate_after.
- [NGINX Static Content](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): root, alias và static file serving.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Content-Length, Range, 206 và 413 semantics.
- [curl Manual](https://curl.se/docs/manpage.html): --limit-rate, --data-binary, --range và transfer metrics.
