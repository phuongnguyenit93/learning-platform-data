# Phối hợp bộ đệm, tệp tạm và I/O đĩa khi lưu lượng tăng

## 1. Vì sao buffer và I/O đĩa ảnh hưởng hiệu năng?

Nginx thường đứng giữa client và ứng dụng backend. Khi lưu lượng tăng, mỗi kết nối có thể tạo thêm dữ liệu cần giữ trong bộ nhớ, đọc từ upstream, gửi tới client hoặc ghi tạm xuống filesystem. Nếu buffer quá nhỏ, Nginx có thể phải ghi nhiều dữ liệu ra đĩa; nếu cấp buffer quá lớn, bộ nhớ tiêu thụ theo số kết nối đồng thời có thể tăng nhanh.

Một proxy xử lý hai luồng dữ liệu khác nhau:

- **Request body:** dữ liệu client gửi lên, ví dụ tệp upload hoặc payload POST. Nginx có thể đọc và buffer request trước khi gửi tới upstream.
- **Response body:** dữ liệu backend trả về, ví dụ JSON lớn, báo cáo, ảnh hoặc tệp tải xuống. Nginx có thể buffer response trước và trong khi gửi tới client.

Hai luồng này có directive và thư mục tạm riêng. Không nhầm `proxy_request_buffering` với `proxy_buffering`.

```text
                 Client
                    |
          +---------+---------+
          |                   |
      Upload body        Download response
          |                   ^
          v                   |
    Request buffering     Response buffering
    client_body_*         proxy_buffer_*
          |                   ^
          v                   |
       Temp file          Temp file
          |                   ^
          v                   |
        Upstream application
          |                   |
          +-------------------+
```

Buffering giúp Nginx hấp thụ khác biệt tốc độ giữa hai phía. Ví dụ backend tạo response nhanh nhưng client tải chậm, Nginx có thể đọc response từ backend trước, giữ một phần trong RAM và ghi phần vượt quá ra file tạm. Backend nhờ đó giải phóng kết nối sớm hơn. Nếu tắt response buffering, backend có thể phải giữ kết nối lâu theo tốc độ của client.

Tệp tạm không phải lúc nào cũng là lỗi. Nó là cơ chế để xử lý response hoặc request lớn mà không cần giữ toàn bộ nội dung trong RAM. Vấn đề xuất hiện khi dung lượng, throughput, IOPS, inode hoặc latency của filesystem không đáp ứng lưu lượng thực tế.

Bài thuộc chương **Hiệu năng** của module NETWORK_PROXY_NGINX. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt response buffering và request buffering.
2. Giải thích vai trò của proxy_buffer_size, proxy_buffers và proxy_busy_buffers_size.
3. Cấu hình proxy_temp_path, proxy_temp_file_write_size và proxy_max_temp_file_size.
4. Cấu hình client_body_buffer_size và client_body_temp_path cho request body.
5. Ước lượng bộ nhớ và dung lượng đĩa theo số kết nối đồng thời.
6. Chọn vị trí lưu file tạm theo tốc độ I/O, dung lượng, inode và mount lifecycle.
7. Biết khi nào nên bật/tắt buffering cho upload, download và streaming.
8. Đo tác động của slow client, response lớn và upload lớn.
9. Chẩn đoán lỗi 502/504, disk full, permission denied và độ trễ do I/O.

## 2. Response buffering: tách tốc độ upstream và client

Directive `proxy_buffering` điều khiển việc Nginx buffer response từ upstream.

### 2.1. Khi bật proxy_buffering

Ví dụ:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_buffering on;
}
```

`proxy_buffering on` là mặc định. Nginx đọc response từ upstream vào các buffer. Nếu dữ liệu không vừa vùng buffer trong bộ nhớ và client chưa nhận kịp, Nginx có thể ghi một phần response vào file tạm trên đĩa.

Lợi ích thường gặp:

- Backend không phải giữ kết nối quá lâu chỉ vì client tải chậm.
- Nginx điều tiết tốc độ gửi tới client.
- Response lớn không cần nằm toàn bộ trong RAM.
- Có thể cải thiện khả năng phục vụ nhiều client có tốc độ mạng khác nhau.

Đổi lại, Nginx phát sinh memory allocation và disk I/O. Khi nhiều response lớn cùng lúc, thư mục temporary có thể tăng nhanh và filesystem trở thành nút thắt.

### 2.2. Khi tắt proxy_buffering

```nginx
location /events/ {
    proxy_pass http://event_backend;
    proxy_buffering off;
}
```

Khi tắt, Nginx chuyển response tới client đồng thời với việc đọc từ upstream. Nginx không dùng cơ chế buffer response thông thường và không ghi response vào proxy temporary file theo cơ chế đó.

Cách này phù hợp với một số luồng streaming như Server-Sent Events (SSE), nơi client cần nhận dữ liệu sớm theo từng event. Tuy nhiên:

- Upstream có thể phải giữ kết nối lâu hơn nếu client chậm.
- Số kết nối đồng thời tới backend có thể tăng.
- Backend và Nginx cần được thiết kế cho kết nối dài.
- Tắt buffering không tự động giải quyết timeout hoặc giới hạn tốc độ.

Khi response buffering tắt, lượng dữ liệu Nginx có thể nhận từ upstream tại một thời điểm bị giới hạn bởi `proxy_buffer_size`. Vì vậy, giá trị này vẫn quan trọng với route streaming.

Upstream cũng có thể điều khiển buffering bằng response header `X-Accel-Buffering`. Nginx mặc định tôn trọng header này. Cấu hình `proxy_ignore_headers X-Accel-Buffering;` có thể bỏ qua chỉ thị đó, nhưng chỉ nên làm khi đã xác định chính sách buffering cần được kiểm soát tại Nginx.

### 2.3. Chọn buffering theo loại response

| Loại nội dung | Hướng cấu hình thường dùng | Lý do |
|---|---|---|
| JSON/API thông thường | Bật buffering | Giảm ảnh hưởng của client chậm lên backend |
| Báo cáo hoặc response lớn | Bật buffering, giới hạn temp file và giám sát disk | Tách tốc độ upstream/client, kiểm soát I/O |
| SSE | Thường tắt buffering tại route streaming | Client nhận event sớm |
| Download qua ứng dụng | Thường bật buffering nếu muốn giải phóng backend sớm | Nginx hấp thụ chênh lệch tốc độ |
| WebSocket | Dùng cấu hình upgrade/timeout riêng; response buffering không thay thế WebSocket proxy | Kết nối hai chiều, dài hạn |
| gRPC streaming | Đánh giá theo loại stream và hành vi client/backend | Cần kiểm tra flow control và độ trễ |

Không tắt buffering cho toàn bộ server chỉ vì một endpoint streaming. Tách route có yêu cầu khác nhau thành location riêng.

## 3. Các buffer cho response từ upstream

### 3.1. proxy_buffer_size

`proxy_buffer_size` xác định kích thước buffer đầu tiên dùng để đọc phần đầu response từ upstream, thường chứa response header.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffer_size 16k;
}
```

Mặc định thường là 4 KB hoặc 8 KB tùy nền tảng. Nếu upstream gửi header quá lớn, Nginx có thể ghi lỗi dạng `upstream sent too big header while reading response header from upstream`. Khi đó cần kiểm tra header thực tế và cân nhắc tăng buffer phù hợp.

Nguyên nhân header lớn có thể gồm cookie quá dài, nhiều cookie, header ứng dụng dư thừa hoặc token lớn. Tăng buffer không nên là cách che giấu việc backend gửi header bất thường.

### 3.2. proxy_buffers

`proxy_buffers` xác định số lượng và kích thước buffer dùng cho một kết nối proxied để đọc response từ upstream.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffers 8 16k;
}
```

Cú pháp là số buffer và kích thước mỗi buffer. Ví dụ cấu hình 8 buffer, mỗi buffer 16 KB, có tổng dung lượng danh nghĩa 128 KB cho nhóm buffer này trên một kết nối, ngoài các vùng nhớ khác mà request/connection cần dùng.

Giá trị mặc định thường là 8 buffer, mỗi buffer 4 KB hoặc 8 KB tùy nền tảng. Không tăng số buffer theo cảm tính; hãy xem kích thước response, tốc độ client, số kết nối đồng thời và mức sử dụng RAM.

### 3.3. proxy_busy_buffers_size

`proxy_busy_buffers_size` giới hạn tổng dung lượng buffer đang bận gửi response tới client trong khi phần còn lại tiếp tục được dùng để đọc response từ upstream.

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
}
```

Giá trị phải tương thích với kích thước buffer và tổng số buffer được khai báo. Nginx từ chối cấu hình có quan hệ kích thước không hợp lệ. Hãy dùng `nginx -t` sau mỗi thay đổi.

Không đồng nhất `proxy_busy_buffers_size` với tổng bộ nhớ của một kết nối. Nó điều khiển lượng buffer có thể ở trạng thái busy để gửi response, còn `proxy_buffers` mô tả tập buffer được dùng để đọc response.

### 3.4. Ước lượng bộ nhớ

Một phép ước lượng sơ bộ cho phần response buffer là:

```text
memory upper bound
≈ concurrent proxied connections
  × (proxy_buffer_size
     + proxy_buffers_count × proxy_buffer_size_per_buffer)
```

Đây chỉ là ước lượng giới hạn thô để lập ngân sách. Nginx cấp phát buffer theo luồng xử lý và cấu hình thực tế; không phải mọi kết nối luôn giữ toàn bộ dung lượng tối đa. Tổng RAM còn gồm connection/request state, TLS, upstream connection, cache metadata, request body buffer, worker overhead và các ứng dụng khác.

Ví dụ với proxy_buffer_size 16k và proxy_buffers 8 16k, giới hạn thô của hai phần buffer là 144 KB trên mỗi kết nối. Nếu có 2.000 kết nối cùng giữ lượng buffer tối đa, con số minh họa đã là khoảng 281 MB, chưa tính phần còn lại. Dùng số này để thấy ảnh hưởng của concurrency, không coi là dự báo RAM chính xác.

## 4. File tạm cho response: proxy_temp_path

Khi response buffering bật và response không vừa các buffer trong RAM, Nginx có thể ghi phần dữ liệu còn lại vào file tạm.

### 4.1. Khai báo đường dẫn

`proxy_temp_path` chỉ định thư mục dùng cho file tạm của response proxied. Directive có thể đặt ở context được hỗ trợ như http, server hoặc location.

```nginx
http {
    proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
}
```

Hai số cuối minh họa số ký tự hash dùng để tạo cấp thư mục con. Nginx tạo cấu trúc thư mục theo cấu hình levels; cần bảo đảm thư mục gốc tồn tại và worker có quyền truy cập.

Có thể tách cache files và proxy temporary files thành hai path riêng:

```nginx
proxy_cache_path /var/cache/nginx/cache
    levels=1:2
    keys_zone=api_cache:64m
    max_size=10g;

proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
```

Cache file và temporary file phục vụ mục đích khác nhau. proxy_cache_path dành cho response cache có thể tái sử dụng; proxy_temp_path dành cho dữ liệu tạm khi Nginx buffer response từ upstream. Đừng đặt nhầm temp directory vào document root.

### 4.2. proxy_temp_file_write_size

Directive `proxy_temp_file_write_size` giới hạn lượng dữ liệu Nginx ghi vào temporary file trong một lần ghi.

```nginx
location /downloads/ {
    proxy_pass http://download_backend;
    proxy_buffering on;
    proxy_temp_file_write_size 64k;
}
```

Giá trị mặc định thường là 8 KB hoặc 16 KB tùy nền tảng; mặc định bị giới hạn bởi kích thước của hai buffer do `proxy_buffer_size` và `proxy_buffers` xác định. Tăng kích thước ghi có thể giảm số lần ghi nhỏ, nhưng cũng ảnh hưởng cách Nginx dùng buffer và I/O. Giá trị cần tương thích với cấu hình buffer; kiểm tra tài liệu phiên bản đang chạy và `nginx -t`.

### 4.3. proxy_max_temp_file_size

Directive `proxy_max_temp_file_size` giới hạn kích thước temporary file cho một response proxied.

```nginx
location /downloads/ {
    proxy_pass http://download_backend;
    proxy_buffering on;
    proxy_max_temp_file_size 64m;
}
```

Mặc định thường là 1 GB. Đặt bằng 0 sẽ tắt việc buffer response vào temporary file; nó không đồng nghĩa tắt mọi response buffering trong RAM. Giới hạn này không áp dụng theo cùng cách cho response được cache hoặc lưu xuống disk bằng cơ chế lưu trữ khác.

Khi giới hạn temp file đã đạt, Nginx tiếp tục xử lý response theo khả năng buffer và backpressure hiện có. Nếu client chậm, upstream có thể phải chờ nhiều hơn vì Nginx không thể tiếp tục đẩy dữ liệu không giới hạn xuống disk.

Chọn giới hạn theo kích thước response lớn nhất dự kiến, concurrency và dung lượng volume. Không đặt quá cao nếu nhiều response lớn có thể cùng ghi tạm.

### 4.4. Quan hệ giữa proxy buffering và temp file

| Cấu hình | Hành vi |
|---|---|
| proxy_buffering on và temp file được phép | Response dùng RAM buffer; phần vượt có thể ghi ra disk |
| proxy_buffering on, proxy_max_temp_file_size 0 | Không ghi response vào temp file; chỉ còn buffer trong RAM và backpressure |
| proxy_buffering off | Chuyển response theo luồng; không dùng response temp-file buffering thông thường |
| Upstream gửi X-Accel-Buffering: no | Có thể yêu cầu Nginx tắt buffering cho response đó |

Nếu volume temp file chậm hoặc gần đầy, response buffering có thể trở thành nguồn latency. Theo dõi cả disk throughput và thời gian upstream, không chỉ CPU.
## 5. Buffer cho request body: client_body_*

Request buffering điều khiển dữ liệu client gửi lên. Ví dụ phổ biến là upload tệp, gửi biểu mẫu hoặc POST JSON lớn.

### 5.1. proxy_request_buffering

`proxy_request_buffering` quyết định Nginx có đọc toàn bộ request body từ client trước khi gửi tới upstream hay không.

Mặc định:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering on;
}
```

Khi bật, Nginx đọc body từ client trước, giữ một phần trong memory buffer và ghi phần vượt quá ra client body temporary file nếu cần. Sau đó Nginx gửi body tới upstream. Cách này giúp backend không phải giữ kết nối trong suốt thời gian một client tải lên chậm.

Khi tắt:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;
}
```

Nginx chuyển request body tới upstream khi nhận được. Điều này hữu ích khi backend cần xử lý stream hoặc muốn bắt đầu xử lý trước khi client upload xong.

Có một hệ quả quan trọng: khi Nginx đã bắt đầu gửi request body tới một upstream, request thường không thể được chuyển sang upstream khác để retry như khi body còn được buffer đầy đủ. Vì vậy, off cần được đánh giá cùng retry policy, load balancing và khả năng xử lý streaming của ứng dụng.

Lưu ý với request dùng chunked transfer encoding: Nginx có thể vẫn buffer body nếu kết nối proxy tới upstream không dùng HTTP/1.1 hoặc HTTP/2. Nếu cần stream loại request này, kiểm tra `proxy_http_version 1.1` (hoặc cấu hình HTTP/2 upstream phù hợp với phiên bản đang dùng) và xác nhận backend hỗ trợ cách truyền tương ứng; không giả định `proxy_request_buffering off` luôn loại bỏ mọi buffering.

### 5.2. client_body_buffer_size

`client_body_buffer_size` đặt kích thước buffer dùng để đọc client request body.

```nginx
http {
    client_body_buffer_size 16k;
}
```

Mặc định thường là 8 KB hoặc 16 KB tùy nền tảng. Nếu request body lớn hơn buffer, toàn bộ hoặc phần còn lại của body có thể được ghi vào temporary file trên disk, tùy cách Nginx xử lý body.

Không tăng buffer lên hàng chục MB chỉ để tránh file tạm nếu có nhiều upload đồng thời. Bộ nhớ request body cũng nhân theo concurrency và có thể gây áp lực RAM.

### 5.3. client_body_temp_path

`client_body_temp_path` chỉ định thư mục chứa file tạm của client request body:

```nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
```

Nên tách thư mục này khỏi `proxy_temp_path` để có thể theo dõi request upload và response buffering riêng. Có thể đặt hai thư mục trên cùng volume nếu đã tính dung lượng và I/O, nhưng phải bảo đảm worker có quyền và volume được mount trước khi Nginx khởi động.

### 5.4. client_max_body_size

`client_max_body_size` giới hạn kích thước request body được chấp nhận:

```nginx
location /upload/ {
    client_max_body_size 100m;
}
```

Mặc định thường là 1 MB. Khi vượt giới hạn, Nginx trả lỗi 413 Request Entity Too Large. Đặt giới hạn phù hợp với nghiệp vụ, dung lượng disk và khả năng backend; đừng mở không giới hạn nếu endpoint upload công khai.

## 6. Lựa chọn buffering theo workload

Không có một cấu hình buffer tốt cho mọi route. Hãy phân nhóm request theo kích thước body, kích thước response, tốc độ client và yêu cầu streaming.

| Workload | Request buffering | Response buffering | Lý do |
|---|---|---|---|
| API JSON nhỏ | Bật | Bật | Hành vi mặc định thường phù hợp |
| Upload tệp lớn | Bật nếu ưu tiên bảo vệ backend; tắt nếu cần stream | Tùy response | Cân bằng retry, disk và thời gian giữ kết nối |
| Download tệp lớn | Không có body đáng kể | Thường bật | Tách tốc độ backend và client |
| SSE/event stream | Thường không có body | Thường tắt | Giảm độ trễ event |
| Backend trả báo cáo lớn | Theo request | Bật, giới hạn temp file | Backend có thể hoàn tất sớm hơn client chậm |
| gRPC streaming | Theo method và client | Đánh giá riêng | Cần bảo toàn stream và flow control |

Nếu chỉ một vài endpoint cần streaming, đặt cấu hình trong location tương ứng. Tránh thay đổi `proxy_buffering` hoặc `proxy_request_buffering` ở cấp http mà chưa đánh giá tất cả ứng dụng.

Với route dùng `grpc_pass`, không áp dụng máy móc các directive `proxy_*`: Nginx dùng module gRPC riêng và có `grpc_buffer_size` cho response; module này chuyển response tới client ngay khi nhận được. Hãy đọc đúng tài liệu `ngx_http_grpc_module` và kiểm thử stream theo giao thức gRPC.

## 7. Chọn filesystem và lập ngân sách I/O

Temporary file có thể tạo ra lượng ghi đáng kể khi nhiều response hoặc request lớn diễn ra đồng thời. Hãy chọn volume theo dung lượng, throughput, IOPS, latency, inode và khả năng giám sát.

### 7.1. Tách volume khỏi hệ điều hành

Ví dụ bố cục:

```text
/var/cache/nginx/
├── proxy_temp/
├── client_temp/
└── cache/

/var/log/nginx/
└── access.log
    error.log

/srv/www/site/public/
└── static files
```

Tách temp directory khỏi document root. Nếu có volume riêng, tránh để file tạm lấp đầy phân vùng root chứa hệ điều hành và log.

Cache có thể tái tạo; temporary file chỉ tồn tại trong quá trình xử lý. Cả hai đều cần giới hạn và monitoring vì có thể cùng tiêu thụ dung lượng.

### 7.2. SSD/NVMe và storage mạng

- **Local SSD/NVMe:** thường có latency thấp và IOPS tốt, phù hợp với proxy temp I/O có nhiều file.
- **Volume block riêng:** giúp giới hạn dung lượng và cô lập khỏi root filesystem; cần mount trước khi Nginx chạy.
- **Ephemeral disk/container writable layer:** dễ triển khai nhưng có thể mất dữ liệu khi container thay thế và có quota riêng.
- **NFS hoặc storage mạng:** latency và throughput phụ thuộc mạng, server storage và locking; chỉ dùng sau khi kiểm thử workload thật.

Không mặc định NFS là lựa chọn tốt cho temporary file của proxy. I/O mạng có thể làm response chậm và khiến nhiều worker cùng chờ filesystem.

### 7.3. Ước lượng dung lượng tạm

Một phép tính dung lượng thô:

```text
temporary disk demand
≈ concurrent large responses × average temp bytes per response
 + concurrent buffered uploads × average temp body bytes
 + safety margin
```

Ví dụ 100 response đồng thời, mỗi response có thể ghi tạm 20 MB, có thể tạo nhu cầu khoảng 2 GB trước khi tính upload, log và phần dự phòng. Đây là ước lượng peak, không phải dung lượng cố định; cần đo tỷ lệ buffer thực tế và thời gian file tồn tại.

### 7.4. Theo dõi dung lượng byte và inode

Kiểm tra:

```bash
df -h /var/cache/nginx
df -i /var/cache/nginx
du -sh /var/cache/nginx/proxy_temp
du -sh /var/cache/nginx/client_temp
```

`df -h` cho biết block còn trống; `df -i` cho biết inode còn trống. Nhiều file nhỏ có thể làm hết inode dù còn nhiều GB. `du` cho biết dung lượng thư mục đang chiếm, nhưng số liệu có thể thay đổi nhanh khi tải đang chạy.

Không dùng `chmod -R 777` để chữa lỗi ghi. Xác định user/group của worker, quyền traverse từng thư mục cha và chính sách SELinux/AppArmor.

### 7.5. Dung lượng, throughput và IOPS là ba giới hạn khác nhau

- **Capacity:** tổng số byte có thể lưu.
- **Throughput:** số byte có thể đọc/ghi mỗi giây.
- **IOPS/latency:** số thao tác I/O mỗi giây và thời gian hoàn tất từng thao tác.

Volume đủ dung lượng vẫn có thể chậm vì throughput thấp hoặc latency cao. Ngược lại, SSD nhanh nhưng quá nhỏ có thể đầy khi nhiều upload/download lớn diễn ra đồng thời. Hãy theo dõi cả ba chiều.
## 8. Tối ưu truyền tệp tĩnh và tránh nhầm với proxy temp

`sendfile` và `aio` thường liên quan đến việc phục vụ file tĩnh từ filesystem. Chúng không thay thế `proxy_buffering` hoặc `proxy_temp_path`.

### 8.1. sendfile

```nginx
http {
    sendfile on;
    tcp_nopush on;
}
```

`sendfile on` cho phép Nginx sử dụng cơ chế sendfile của hệ điều hành khi truyền file tĩnh. `tcp_nopush on` có thể tối ưu cách gửi header và dữ liệu file khi kết hợp sendfile trên nền tảng hỗ trợ.

Các directive này không có nghĩa mọi response proxied đều được truyền trực tiếp từ file backend. Response proxy vẫn tuân theo cơ chế proxy buffering và temp file riêng.

### 8.2. aio threads và directio

Một số workload phục vụ file lớn có thể cân nhắc `aio threads` hoặc `directio` theo hệ điều hành, filesystem và cách build Nginx. Chúng có phạm vi và trade-off riêng; không bật chỉ vì thấy CPU hoặc disk bận.

Đo bằng workload đại diện, bao gồm kích thước file, số client, TLS, cache state và loại storage. Một thay đổi giảm CPU có thể làm tăng I/O hoặc latency nếu cấu hình không phù hợp.

## 9. Đo lường và chẩn đoán dưới tải

Đừng suy đoán buffer phù hợp chỉ từ một request đơn lẻ. Thu thập dữ liệu khi có tải đại diện và so sánh trước/sau từng thay đổi.

### 9.1. Log thời gian và byte upstream

Ví dụ:

```nginx
log_format io_diag
    '$remote_addr "$request" status=$status '
    'request_length=$request_length '
    'body_sent=$body_bytes_sent '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time '
    'upstream_cache=$upstream_cache_status';

access_log /var/log/nginx/io_access.log io_diag;
```

Các trường giúp phân tích:

- `request_length`: kích thước request nhận từ client, gồm request line, header và body.
- `body_bytes_sent`: số byte body Nginx gửi tới client.
- `upstream_response_time`: thời gian nhận response từ upstream theo cách Nginx đo.
- `request_time`: tổng thời gian xử lý request đến khi kết thúc gửi response.
- `upstream_addr` và `upstream_status`: backend được chọn và status trả về.
- `upstream_cache_status`: nếu location có proxy cache, trạng thái cache tương ứng.

Không đưa Authorization, cookie hoặc body nhạy cảm vào log chỉ để đo hiệu năng.

### 9.2. Quan sát hệ điều hành

Các công cụ thường hữu ích trên Linux:

```bash
iostat -xz 1
pidstat -dru -p ALL 1
vmstat 1
df -h
df -i
ss -s
```

- `iostat -xz 1`: quan sát throughput, queue và độ trễ thiết bị block.
- `pidstat`: quan sát CPU, memory và I/O theo process.
- `vmstat`: theo dõi run queue, swap và trạng thái hệ thống.
- `df`: theo dõi dung lượng block và inode.
- `ss -s`: xem tổng quan socket và kết nối.

Các lệnh này cần quyền và package tương ứng. Đọc số liệu theo thời gian và đối chiếu với request log; một snapshot đơn lẻ có thể bỏ lỡ đỉnh tải.

### 9.3. Dấu hiệu cần điều tra

| Triệu chứng | Hướng điều tra |
|---|---|
| Backend giữ kết nối lâu khi client tải chậm | Kiểm tra `proxy_buffering`, kích thước response và tốc độ client |
| Temporary directory tăng nhanh | Kiểm tra response/upload concurrency, temp-file limit và dung lượng volume |
| 413 khi upload | Kiểm tra `client_max_body_size` |
| 502 với lỗi upstream header quá lớn | Kiểm tra header backend và `proxy_buffer_size` |
| Disk latency tăng, request chậm | Kiểm tra temp file, volume, IOPS và throughput |
| RAM tăng khi concurrency tăng | Ước lượng buffer/request memory theo số kết nối |
| Upload không retry sang upstream khác | Kiểm tra `proxy_request_buffering off` và thời điểm body đã được gửi |
| SSE gửi event trễ | Kiểm tra buffering tại Nginx và header `X-Accel-Buffering` |
| Disk còn dung lượng nhưng ghi thất bại | Kiểm tra inode, permission và security policy |
## 10. Lab: response lớn, upload lớn và temporary files

Lab dùng Node.js backend và Nginx để quan sát response buffering, request buffering và file tạm. Các lệnh là hướng dẫn thực hành; chưa chạy trên môi trường thực tế trong lúc soạn bài.

### 10.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-io-lab/proxy_temp
mkdir -p /tmp/nginx-io-lab/client_temp
```

### 10.2. Chạy backend Node.js

Mở terminal và chạy server:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  if (req.url === "/large") {
    const body = Buffer.alloc(8 * 1024 * 1024, "x");
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": body.length
    });
    res.end(body);
    return;
  }

  if (req.url === "/upload" && req.method === "POST") {
    let bytes = 0;
    req.on("data", chunk => { bytes += chunk.length; });
    req.on("end", () => {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ received_bytes: bytes }) + "\n");
    });
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("io lab backend\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("io lab backend on 127.0.0.1:19000");
});
'
```

Endpoint `/large` trả 8 MB. Endpoint `/upload` đếm byte nhận được và trả JSON.

### 10.3. Cấu hình Nginx

Đặt các directive sau trong context phù hợp:

```nginx
http {
    proxy_temp_path /tmp/nginx-io-lab/proxy_temp 1 2;
    client_body_temp_path /tmp/nginx-io-lab/client_temp 1 2;

    upstream io_lab_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name io-lab.test;

        location /large {
            proxy_pass http://io_lab_backend;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 8 16k;
            proxy_busy_buffers_size 32k;

            proxy_temp_file_write_size 64k;
            proxy_max_temp_file_size 4m;
        }

        location /upload {
            proxy_pass http://io_lab_backend;

            client_max_body_size 20m;
            client_body_buffer_size 16k;
            proxy_request_buffering on;
        }
    }
}
```

`proxy_max_temp_file_size 4m` giới hạn temporary response file cho một response. File 8 MB có thể cần buffer và temp file khi client đọc chậm. Nginx vẫn có thể điều tiết luồng khi giới hạn temp file đạt tới.

### 10.4. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Chỉ reload khi `nginx -t` thành công. Nếu Nginx chạy trong container, địa chỉ loopback bên trong container không mặc nhiên trỏ tới host hoặc container backend khác.

### 10.5. Kiểm tra response buffering

Gửi response lớn với tốc độ client bị giới hạn:

```bash
curl --limit-rate 128k \
  -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s bytes=%{size_download}\n' \
  http://127.0.0.1:18080/large
```

Trong lúc tải, mở terminal khác và quan sát thư mục tạm:

```bash
du -sh /tmp/nginx-io-lab/proxy_temp
find /tmp/nginx-io-lab/proxy_temp -type f
```

File tạm có thể tồn tại trong khi response đang được buffer và bị xóa sau khi request hoàn tất. Kết quả phụ thuộc tốc độ client, buffer, filesystem và phiên bản Nginx; nếu không nhìn thấy file, hãy thử client chậm hơn hoặc response lớn hơn trong giới hạn lab.

### 10.6. Kiểm tra request buffering khi upload

Tạo file upload 2 MB:

```bash
dd if=/dev/zero of=/tmp/nginx-io-lab/upload.bin bs=1M count=2
```

Gửi file:

```bash
curl -i \
  --data-binary @/tmp/nginx-io-lab/upload.bin \
  http://127.0.0.1:18080/upload
```

Với `client_body_buffer_size 16k`, request body lớn hơn buffer có thể được ghi vào client body temporary directory khi request buffering bật. Backend trả `received_bytes` gần 2 MB.

Để so sánh streaming request, tạm đổi `proxy_request_buffering on` thành `off`, chạy `nginx -t`, reload rồi gửi lại file. Quan sát thời gian backend bắt đầu nhận body và lưu ý khả năng retry upstream thay đổi khi Nginx đã gửi body.

### 10.7. Dọn lab

Dừng Node.js bằng `Ctrl+C`. Gỡ riêng server block lab và các path directive, chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ xóa `/tmp/nginx-io-lab` do bạn tạo sau khi không còn cấu hình tham chiếu; không xóa temporary path production.
## 11. Bài tập tự kiểm tra

1. **Hai loại buffering:** `proxy_buffering` và `proxy_request_buffering` khác nhau thế nào?  
   **Đáp án:** directive đầu điều khiển response từ upstream; directive sau điều khiển request body từ client.

2. **Client chậm:** Vì sao response buffering có thể giúp backend giải phóng kết nối sớm hơn?  
   **Đáp án:** Nginx đọc response từ backend và giữ buffer/temp file, sau đó gửi tới client theo tốc độ client.

3. **Header lớn:** Lỗi `upstream sent too big header` cần kiểm tra directive nào?  
   **Đáp án:** kiểm tra header thực tế và cân nhắc `proxy_buffer_size`; không tăng tùy tiện nếu backend gửi cookie/header bất thường.

4. **Response temp file:** `proxy_max_temp_file_size 0` có nghĩa gì?  
   **Đáp án:** tắt việc ghi response vào temporary file; không đồng nghĩa tắt mọi buffer RAM.

5. **Upload lớn:** Khi request body vượt `client_body_buffer_size`, Nginx có thể làm gì?  
   **Đáp án:** ghi body hoặc phần body vượt buffer vào client body temporary file.

6. **Streaming upload:** Rủi ro nào xuất hiện khi `proxy_request_buffering off`?  
   **Đáp án:** sau khi Nginx bắt đầu gửi body tới upstream, request thường không thể retry sang upstream khác.

7. **Dung lượng:** Vì sao phải theo dõi inode ngoài dung lượng byte?  
   **Đáp án:** volume có thể hết inode dù còn nhiều GB, đặc biệt khi tạo nhiều file tạm nhỏ.

8. **SSE:** Vì sao một endpoint SSE thường tắt response buffering?  
   **Đáp án:** để event được chuyển tới client sớm thay vì bị giữ trong buffer; cần đánh giá kết nối dài tới backend.

9. **Filesystem:** Vì sao không nên đặt temp path trong document root?  
   **Đáp án:** tránh khả năng file tạm bị ánh xạ nhầm thành nội dung public.

10. **Ước lượng RAM:** Concurrency ảnh hưởng ngân sách buffer thế nào?  
    **Đáp án:** giới hạn buffer theo mỗi kết nối nhân với số kết nối đồng thời tạo ra mức sử dụng tiềm năng; cần cộng thêm các loại memory khác.

## 12. Checklist và tài liệu tham khảo

Trước khi điều chỉnh buffer và temporary file, hãy kiểm tra:

- [ ] Đã phân biệt response buffering với request buffering.
- [ ] Chỉ tắt buffering tại route thực sự cần streaming.
- [ ] `proxy_buffer_size`, `proxy_buffers` và `proxy_busy_buffers_size` tương thích.
- [ ] Header upstream lớn đã được kiểm tra trước khi tăng buffer.
- [ ] `proxy_temp_path` nằm ngoài document root và có quyền ghi phù hợp.
- [ ] `proxy_temp_file_write_size` và `proxy_max_temp_file_size` phù hợp kích thước response.
- [ ] `client_body_buffer_size` và `client_body_temp_path` phù hợp với upload.
- [ ] `client_max_body_size` đặt theo giới hạn nghiệp vụ.
- [ ] `proxy_request_buffering off` đã được đánh giá cùng retry và load balancing.
- [ ] RAM được ước lượng theo concurrency và buffer tối đa.
- [ ] Volume có đủ dung lượng, inode, throughput và IOPS.
- [ ] Mount point có sẵn trước khi Nginx khởi động.
- [ ] Đã theo dõi `df -h`, `df -i`, I/O latency và request timing dưới tải.
- [ ] Log không chứa token, cookie hoặc request body nhạy cảm.
- [ ] Đã kiểm thử response lớn, upload lớn, slow client và streaming.
- [ ] `nginx -t` thành công trước reload.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_buffering`, `proxy_buffers`, `proxy_buffer_size`, `proxy_temp_path`, `proxy_request_buffering` và các directive liên quan.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `client_body_buffer_size`, `client_body_temp_path`, `client_max_body_size`, `sendfile` và `aio`.
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass` và `grpc_buffer_size` cho kết nối gRPC.
- [Nginx — Admin Guide: Reverse Proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/): bối cảnh reverse proxy và xử lý request/response.
- [Linux — iostat](https://man7.org/linux/man-pages/man1/iostat.1.html): quan sát throughput, queue và độ trễ thiết bị block.
- [Linux — df](https://man7.org/linux/man-pages/man1/df.1.html): theo dõi dung lượng filesystem và inode.

**Ghi nhớ:** response buffering bảo vệ backend khỏi client tải chậm bằng cách dùng RAM và có thể dùng file tạm; request buffering giúp Nginx nhận body từ client trước khi chuyển tới backend. Hai luồng có buffer, temp path và trade-off khác nhau. Khi lưu lượng tăng, hãy đặt giới hạn theo concurrency, dung lượng và tốc độ I/O, rồi đo dưới workload đại diện trước khi thay đổi cấu hình.
