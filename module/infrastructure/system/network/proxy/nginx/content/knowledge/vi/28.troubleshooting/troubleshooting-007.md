# Lỗi 413 khi tải dữ liệu vượt giới hạn cho phép

## 1. Hiểu lỗi HTTP 413

HTTP **413 Content Too Large** (trước đây thường được gọi là *Payload Too Large* hoặc *Request Entity Too Large*) cho biết server từ chối xử lý request vì phần nội dung request vượt giới hạn được phép. Trong Nginx, nguyên nhân phổ biến là directive **client_max_body_size** được đặt thấp hơn kích thước body mà client gửi.

Lỗi thường xuất hiện khi người dùng upload ảnh, video, tài liệu, gửi multipart form, import dữ liệu hoặc gọi API có JSON lớn. Nginx có thể trả 413 trước khi chuyển request tới upstream. Tuy nhiên, ứng dụng backend, ingress controller, CDN, WAF hoặc API gateway ở phía trước cũng có thể áp dụng giới hạn riêng và trả cùng status.

Không nên xử lý mọi lỗi 413 bằng cách tăng một giới hạn thật lớn. Trước hết cần xác định thành phần nào từ chối request, endpoint nào cần nhận payload lớn, giới hạn nghiệp vụ hợp lý là bao nhiêu và các lớp khác trong đường đi request đang cấu hình thế nào.

Bài học thuộc chương **Khắc phục sự cố** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa HTTP 413 và các nguyên nhân phổ biến.
2. Xác định client_max_body_size đang áp dụng ở http, server hay location.
3. Phân biệt giới hạn kích thước body với buffer, timeout và giới hạn của backend.
4. Dùng curl để tái hiện lỗi bằng payload có kích thước xác định.
5. Phân biệt 413 do Nginx tạo với 413 do upstream hoặc lớp proxy khác trả về.
6. Điều chỉnh giới hạn theo endpoint và nhu cầu nghiệp vụ.
7. Kiểm tra cấu hình, reload an toàn và xác nhận thay đổi có hiệu lực.
8. Hiểu ảnh hưởng của request buffering và temporary files khi upload lớn.
9. Thiết kế upload an toàn, có giới hạn và có khả năng quan sát.
10. Xây dựng lab Nginx reverse proxy để tái hiện và xử lý lỗi 413.

## 2. Request body và giới hạn kích thước

HTTP request có thể chứa request line, headers và body. Body mang dữ liệu mà client gửi tới server, ví dụ:

- JSON trong POST/PUT/PATCH.
- File upload.
- Multipart form gồm file và các trường text.
- XML hoặc dữ liệu nhị phân.
- Nội dung import hoặc batch request.

Directive **client_max_body_size** giới hạn kích thước **request body** mà Nginx chấp nhận. Directive này không phải giới hạn tổng kích thước toàn bộ HTTP message, không phải giới hạn response body tải xuống và cũng không phải giới hạn bộ nhớ RAM dành cho mỗi request.

Ví dụ:

~~~nginx
http {
    client_max_body_size 10m;
}
~~~

Với cấu hình này, request body lớn hơn 10m sẽ bị từ chối bằng status 413. Nginx dùng hậu tố kích thước như k và m; hãy dùng cùng quy ước nhất quán khi so sánh với giới hạn ở ứng dụng hoặc nền tảng.

### 2.1. Giá trị mặc định

Nếu không cấu hình directive, giá trị mặc định của Nginx là **1m**. Vì vậy, một file upload vài megabyte có thể bị từ chối ngay cả khi backend có thể nhận file lớn hơn.

Kiểm tra cấu hình thực tế thay vì chỉ xem một file nginx.conf. Các file include, server block hoặc location cụ thể có thể ghi đè giá trị ở cấp cha.

### 2.2. Multipart form có overhead

Khi upload bằng multipart/form-data, body chứa boundary, content-disposition, filename, content-type và các field khác. Vì vậy:

- Kích thước request body thường lớn hơn kích thước file.
- Nhiều file được gửi trong cùng một request cộng dồn vào một body.
- Các field text và metadata cũng chiếm dung lượng.
- Một file vừa đúng bằng giới hạn có thể khiến toàn request vượt giới hạn.

Không đặt giới hạn đúng bằng kích thước file tối đa nếu endpoint nhận multipart. Hãy dành khoảng đệm hợp lý cho metadata và nhiều file theo contract.

### 2.3. Content-Length và request streaming

Nhiều client gửi Content-Length để thông báo kích thước body. Nginx có thể phát hiện body khai báo vượt giới hạn và trả 413 trước khi nhận hết dữ liệu.

Một số request truyền body theo streaming hoặc dùng framing của HTTP/2 mà không có Content-Length thông thường. Nginx vẫn kiểm tra kích thước body trong quá trình đọc request. Không dựa vào việc thiếu Content-Length để bỏ qua giới hạn.

### 2.4. 413 khác các lỗi upload khác

| Status / lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| 400 Bad Request | Request syntax hoặc framing không hợp lệ | Header, multipart boundary, client |
| 401 Unauthorized | Thiếu hoặc sai thông tin xác thực | Authorization, session |
| 403 Forbidden | Bị policy từ chối | allow/deny, WAF, quyền |
| 408 Request Timeout | Client gửi request quá chậm hoặc timeout | client_body_timeout, network |
| 413 Content Too Large | Request body vượt giới hạn | client_max_body_size và giới hạn các lớp khác |
| 415 Unsupported Media Type | Media type không được hỗ trợ | Content-Type và API contract |
| 422 Unprocessable Content | Body hợp lệ về cú pháp nhưng không đạt validation | Business validation |
| 429 Too Many Requests | Rate limit hoặc quota request | limit_req, API quota |
| 500 Internal Server Error | Lỗi xử lý bên server/backend | Application log |
| 502 Bad Gateway | Nginx không kết nối được hoặc nhận response lỗi từ upstream | Upstream health/network |
| 504 Gateway Timeout | Upstream không phản hồi trong thời gian cho phép | Timeout và backend latency |

Một upload thất bại không nhất thiết là 413. Hãy đọc status thực tế, response body và log thay vì chỉ dựa vào thông báo hiển thị trên giao diện.

## 3. Cấu hình client_max_body_size đúng context

Directive client_max_body_size có thể được đặt trong ba context:

- http: áp dụng mặc định cho các server trong khối http.
- server: áp dụng cho virtual host đó.
- location: áp dụng cho route/location được chọn.

Giá trị được kế thừa từ cấp cấu hình trước nếu cấp hiện tại không khai báo directive này. Nếu location có cấu hình riêng, giá trị ở location được ưu tiên cho request khớp location đó.

### 3.1. Cấu hình toàn bộ HTTP service

~~~nginx
http {
    client_max_body_size 10m;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Mọi server/location không đặt giá trị riêng sẽ kế thừa giới hạn 10m. Cách này đơn giản nhưng có thể mở rộng giới hạn cho cả endpoint không cần nhận payload lớn.

### 3.2. Cấu hình theo virtual host

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        client_max_body_size 2m;

        location / {
            proxy_pass http://app_backend;
        }
    }

    server {
        listen 8080;
        server_name upload.example.test;

        client_max_body_size 50m;

        location / {
            proxy_pass http://upload_backend;
        }
    }
}
~~~

Virtual host upload có giới hạn lớn hơn. Các hostname khác vẫn dùng giới hạn riêng của chúng hoặc giá trị kế thừa từ http context.

### 3.3. Cấu hình riêng endpoint upload

Đây thường là cách có phạm vi rõ nhất:

~~~nginx
http {
    client_max_body_size 2m;

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_pass http://api_backend;
        }

        location = /upload {
            client_max_body_size 25m;
            proxy_request_buffering on;
            proxy_pass http://upload_backend;
        }
    }
}
~~~

Trong ví dụ, API thông thường giữ giới hạn 2m, còn endpoint upload nhận body tới 25m. Dùng location matching đúng với URL thực tế; /upload và /upload/ là các URI khác nhau nếu cấu hình không xử lý cả hai.

### 3.4. Kiểm tra location thực sự được chọn

Một cấu hình có thể có nhiều location:

~~~nginx
location /api/ {
    client_max_body_size 2m;
    proxy_pass http://api_backend;
}

location /api/import/ {
    client_max_body_size 40m;
    proxy_pass http://import_backend;
}
~~~

Request /api/import/data sẽ khớp location prefix dài hơn /api/, trừ khi có exact hoặc regex location ưu tiên theo quy tắc matching. Nếu request vẫn nhận 413, kiểm tra location thực tế được chọn bằng cách xem toàn bộ cấu hình và log.

Không thêm một client_max_body_size ở location bất kỳ rồi giả định mọi upload đều dùng nó. Đảm bảo route upload đi qua đúng server/location.

### 3.5. Không dùng 0 một cách tùy tiện

~~~nginx
client_max_body_size 0;
~~~

Giá trị 0 tắt việc kiểm tra kích thước request body của directive này. Điều đó không có nghĩa hệ thống có khả năng nhận body vô hạn an toàn. Payload rất lớn có thể tiêu thụ bandwidth, file tạm, file descriptor, CPU, thời gian worker và tài nguyên backend.

Chỉ cân nhắc khi có kiến trúc streaming và các giới hạn khác được thiết kế rõ. Với upload thông thường, đặt giới hạn hữu hạn theo nghiệp vụ.

## 4. Quy trình chẩn đoán lỗi 413

Khi client nhận 413, cần xác định lớp nào trả status trước khi chỉnh cấu hình.

### 4.1. Thu thập thông tin từ client

Ghi lại:

- URL và hostname.
- HTTP method.
- Content-Type.
- Kích thước file và tổng request body.
- Status code.
- Response headers và body.
- Thời điểm request.
- Client có gửi Content-Length hay không.
- Request có qua CDN, WAF, load balancer hoặc ingress không.

Dùng curl:

~~~bash
curl -i \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin \
  https://app.example.test/upload
~~~

Xem chi tiết kết nối:

~~~bash
curl -v \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin \
  https://app.example.test/upload
~~~

Không chia sẻ verbose output chứa Authorization, Cookie hoặc token nếu chưa che dữ liệu nhạy cảm.

### 4.2. Xác định Nginx có tạo 413 hay không

Tìm error log cùng thời điểm request. Một thông báo thường gặp là:

~~~text
client intended to send too large body: 3145728 bytes
~~~

Thông báo này cho biết Nginx đã từ chối body do vượt giới hạn. Câu chữ cụ thể có thể khác theo phiên bản.

Đối chiếu access log với các biến:

- $status: status cuối cùng Nginx gửi client.
- $request_length: tổng byte request mà Nginx nhận, gồm request line, headers và body đã đọc.
- $content_length: giá trị Content-Length nếu client gửi.
- $upstream_status: status nhận từ upstream nếu request đã được chuyển tiếp.
- $upstream_addr: địa chỉ upstream được sử dụng.
- $request_time: tổng thời gian xử lý request.

Ví dụ log format hỗ trợ điều tra:

~~~nginx
log_format upload_debug
    '$time_iso8601 '
    'request="$request" '
    'status=$status '
    'request_length=$request_length '
    'content_length="$http_content_length" '
    'upstream_status="$upstream_status" '
    'upstream_addr="$upstream_addr" '
    'request_time=$request_time';

access_log /dev/stdout upload_debug;
error_log /dev/stderr warn;
~~~

Nếu Nginx tự từ chối request trước khi gọi upstream, $upstream_status thường rỗng. Nếu upstream nhận request và trả 413, $upstream_status có thể là 413. Hãy dùng log để xác định luồng thực tế.

### 4.3. Kiểm tra các lớp phía trước Nginx

Đường đi request có thể là:

~~~text
Client
  |
  v
CDN / WAF
  |
  v
Load balancer / Ingress
  |
  v
Nginx reverse proxy
  |
  v
Application / API server
~~~

Mỗi lớp có thể áp dụng body size limits riêng. Ví dụ:

- CDN có giới hạn upload theo gói dịch vụ.
- WAF từ chối request theo policy hoặc inspection limit.
- Kubernetes Ingress Controller có annotation/config riêng.
- API gateway có request size quota.
- Nginx từ chối theo client_max_body_size.
- Framework backend giới hạn multipart hoặc JSON body.

Nếu 413 xuất hiện ở CDN/ingress, request có thể không đến Nginx. Vì vậy, Nginx access log không có request tương ứng là một dấu hiệu hữu ích, nhưng vẫn cần kiểm tra log của lớp trước và sampling/retention.

### 4.4. Kiểm tra giới hạn ở ứng dụng backend

Ngay cả khi Nginx chấp nhận request, backend có thể từ chối:

- PHP: upload_max_filesize và post_max_size.
- Java/Spring: multipart max file size và max request size.
- Node.js: giới hạn body parser hoặc middleware upload.
- Python framework: request/form upload limits.
- Application API: giới hạn nghiệp vụ theo user/tenant.

Giới hạn backend cần đủ lớn để nhận request Nginx chuyển tiếp, nhưng không nên cao hơn nhu cầu nghiệp vụ một cách vô điều kiện. Nếu backend trả 413, sửa Nginx lên 100m sẽ không giải quyết nguyên nhân.

### 4.5. Phân biệt body limit với timeout và buffer

Các directive liên quan nhưng không thay thế nhau:

| Directive | Chức năng | Có trực tiếp đặt max body size không? |
| --- | --- | --- |
| client_max_body_size | Giới hạn kích thước request body | Có |
| client_body_buffer_size | Buffer bộ nhớ dùng khi đọc client request body | Không |
| client_body_timeout | Timeout giữa các lần đọc body từ client | Không |
| client_body_temp_path | Nơi lưu request body tạm khi cần ghi ra đĩa | Không |
| proxy_request_buffering | Quyết định Nginx buffer request body trước khi gửi upstream | Không |
| proxy_read_timeout | Timeout giữa các lần đọc response từ upstream | Không |
| proxy_send_timeout | Timeout giữa các lần ghi request tới upstream | Không |
| proxy_max_temp_file_size | Giới hạn file tạm cho buffering response upstream | Không |

Không tăng client_body_buffer_size để sửa 413. Buffer nhỏ hơn body không đồng nghĩa request bị từ chối; Nginx có thể ghi phần body còn lại vào temporary file.

## 5. Kiểm tra và cập nhật cấu hình an toàn

### 5.1. Xem cấu hình thực tế đã nạp

Dùng:

~~~bash
nginx -T
~~~

nginx -T kiểm tra cấu hình và in các file cấu hình được include. Tìm:

~~~text
client_max_body_size
~~~

Xem giá trị được đặt ở http, server và location. Chú ý file include có thể chứa directive mà bạn không nhìn thấy trong nginx.conf chính.

Trong container:

~~~bash
docker exec nginx-proxy nginx -T
~~~

Trong Kubernetes, xem cấu hình Nginx của đúng pod/controller và manifest/ConfigMap tương ứng theo cách triển khai của cluster.

### 5.2. Thay đổi giới hạn đúng nơi

Ví dụ chỉ endpoint upload cần 25m:

~~~nginx
location = /upload {
    client_max_body_size 25m;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

Nếu endpoint nằm trong một location khác, chỉnh đúng block đang xử lý request. Không tăng giới hạn toàn bộ server khi chỉ một route cần upload lớn, trừ khi đó là policy có chủ đích.

### 5.3. Kiểm tra cú pháp trước khi reload

~~~bash
sudo nginx -t
~~~

Chỉ reload khi test thành công:

~~~bash
sudo systemctl reload nginx
~~~

Hoặc dùng:

~~~bash
sudo nginx -s reload
~~~

Reload yêu cầu Nginx master process đọc cấu hình mới và khởi động worker mới. Các worker cũ thường hoàn tất request đang xử lý theo quy trình graceful shutdown.

Trong Docker, cách reload tùy entrypoint và signal handling của image:

~~~bash
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -s reload
~~~

Không chạy reload mù quáng sau khi chỉnh file. Xác nhận cấu hình được mount vào container và đúng file đang được Nginx đọc.

### 5.4. Xác minh sau reload

1. Kiểm tra nginx -T cho thấy giá trị mới.
2. Gửi payload dưới giới hạn và xác nhận request thành công.
3. Gửi payload trên giới hạn và xác nhận 413.
4. Kiểm tra access/error log.
5. Xác nhận backend chỉ nhận request hợp lệ.
6. Kiểm tra các endpoint không liên quan vẫn giữ giới hạn cũ.

Đừng chỉ dựa vào việc reload trả exit code 0; cần xác minh behavior từ client.

## 6. Request buffering và upload lớn

Nginx có thể đọc request body vào memory buffer và temporary file trước khi gửi tới upstream. Cơ chế này giúp Nginx kiểm soát luồng truyền, nhưng ảnh hưởng đến disk I/O, latency và tài nguyên khi upload lớn.

### 6.1. proxy_request_buffering mặc định

Với proxy_request_buffering on (mặc định), Nginx đọc toàn bộ request body từ client trước khi gửi body tới upstream. Điều này có nghĩa:

- Backend không nhận body ngay khi client bắt đầu upload.
- Nginx có thể ghi body ra temporary file nếu không vừa buffer.
- Nginx phát hiện giới hạn body trước khi gửi request tới backend.
- Temporary storage cần đủ dung lượng và quyền ghi.

Cơ chế buffering thường phù hợp với upload thông thường và backend không cần xử lý streaming ngay từ đầu.

### 6.2. Tắt request buffering

~~~nginx
location /upload-stream/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_pass http://upload_backend;
}
~~~

Khi tắt buffering, Nginx gửi body tới upstream ngay khi nhận được. Điều này có thể giảm nhu cầu lưu toàn bộ body tạm trên Nginx và hỗ trợ backend xử lý streaming.

Tuy nhiên:

- Upstream phải sẵn sàng đọc request body liên tục.
- Nginx khó retry request sang upstream khác sau khi đã bắt đầu gửi body.
- Kết nối upstream bị giữ trong thời gian client upload.
- Body size limit vẫn cần được áp dụng.
- Timeout, backpressure và tài nguyên backend cần được thiết kế phù hợp.

Tắt buffering không phải cách sửa lỗi 413. client_max_body_size vẫn có hiệu lực.

Với request dùng HTTP/1.1 chunked transfer encoding, Nginx có thể vẫn buffer body dù proxy_request_buffering off nếu proxy tới upstream không dùng HTTP/1.1. Nếu cần streaming chunked, kiểm tra phiên bản Nginx và giao thức upstream; có thể cần đặt proxy_http_version 1.1 và xác nhận backend hỗ trợ. Thay đổi này chỉ ảnh hưởng cách chuyển tiếp body, không bỏ giới hạn kích thước.

### 6.3. Temporary file và dung lượng đĩa

Directive client_body_temp_path chỉ định nơi lưu request body tạm:

~~~nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
~~~

Thư mục phải tồn tại hoặc được Nginx tạo theo cấu hình phù hợp, có quyền ghi cho worker và đủ dung lượng. Trong container, filesystem writable layer hoặc volume có thể bị giới hạn. Kiểm tra dung lượng, inode và permission nếu upload lớn bị lỗi ghi file tạm.

Không nhầm temporary file của request body với proxy response cache. Chúng phục vụ các mục đích khác nhau.

### 6.4. Timeout khi client upload chậm

client_body_timeout quy định khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ client, không phải tổng thời gian upload:

~~~nginx
location /upload/ {
    client_max_body_size 100m;
    client_body_timeout 60s;
    proxy_pass http://upload_backend;
}
~~~

Nếu client dừng gửi dữ liệu quá lâu giữa hai lần đọc, Nginx có thể đóng request. Tăng timeout chỉ khi có lý do nghiệp vụ và đã đánh giá nguy cơ giữ connection lâu. Timeout lớn không thay thế rate limiting hoặc kiểm soát tài nguyên.

## 7. Đặt giới hạn phù hợp với nghiệp vụ

Giới hạn body size cần xuất phát từ loại dữ liệu, số file, trải nghiệm người dùng và khả năng backend.

### 7.1. Lập bảng giới hạn theo endpoint

Ví dụ minh họa:

| Endpoint | Payload dự kiến | Giới hạn Nginx tham khảo | Lý do |
| --- | ---: | ---: | --- |
| /api/search | JSON nhỏ | 1m | Không cần body lớn |
| /api/profile | JSON form | 2m | Cho phép metadata/avatar reference |
| /upload/avatar | Ảnh | 8m | File ảnh có giới hạn rõ |
| /upload/document | Tài liệu | 25m | Hỗ trợ PDF/tệp văn phòng |
| /import/batch | Dữ liệu import | 50m | Batch payload lớn, cần quota riêng |

Các con số chỉ để minh họa cách phân loại. Mỗi hệ thống cần quy định file size, request size và số lượng file cụ thể.

### 7.2. Tính cả số file và metadata

Nếu API cho phép nhiều file, request size là tổng kích thước file cộng metadata/multipart overhead. Ví dụ 5 file, mỗi file 8 MB, có thể cần giới hạn body lớn hơn 40 MB.

Đặt giới hạn ở cả:

- Tổng request body.
- Kích thước mỗi file.
- Số file trong request.
- Số request upload đồng thời.
- Tổng quota theo user/tenant.
- Tổng dung lượng lưu trữ.
- Thời gian upload tối đa.

Nginx chỉ kiểm soát một phần. Giới hạn mỗi file và quota theo user thường phải thực hiện tại ứng dụng hoặc storage service.

### 7.3. Giới hạn lớn làm tăng rủi ro tài nguyên

Một giới hạn body lớn có thể làm tăng:

- Băng thông inbound.
- Disk I/O và dung lượng temporary file.
- Số kết nối bị giữ lâu.
- Bộ nhớ ở backend và middleware.
- Thời gian xử lý virus scan, parsing hoặc validation.
- Rủi ro DoS qua upload chậm hoặc payload lớn.

Kết hợp giới hạn kích thước với authentication, authorization, rate/concurrency limit, timeout, quota, storage lifecycle và malware scanning.

### 7.4. Upload rất lớn nên dùng kiến trúc phù hợp

Với file hàng trăm MB hoặc GB, cân nhắc:

- Multipart/chunked upload ở tầng ứng dụng.
- Upload trực tiếp tới object storage bằng signed URL.
- Resumable upload để tiếp tục sau khi mất kết nối.
- Kiểm tra checksum và hoàn tất upload ở backend.
- Quét malware và kiểm tra file type trước khi công bố.

Nginx có thể làm gateway cho control API và xác thực, trong khi luồng file đi trực tiếp tới storage. Không nhất thiết giữ toàn bộ file lớn qua một request HTTP duy nhất.

## 8. Các lớp khác cũng có thể trả 413

Một kiến trúc có nhiều proxy thường có nhiều body size limits. Kiểm tra từng lớp theo đúng thứ tự request đi qua.

### 8.1. Kubernetes Ingress

Với NGINX Ingress Controller, có thể có annotation riêng, ví dụ:

~~~yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/proxy-body-size: "25m"
~~~

Tên annotation và hành vi phụ thuộc NGINX Ingress Controller đang dùng. Không áp dụng annotation này cho mọi ingress controller. Kiểm tra tài liệu phiên bản controller và cấu hình đã render.

Nếu controller dùng ConfigMap hoặc policy khác để đặt giới hạn, annotation có thể bị override hoặc không được hỗ trợ.

### 8.2. CDN, WAF và API gateway

Các dịch vụ edge có thể giới hạn upload theo plan, route, content type hoặc inspection policy. Nếu response 413 không có trong Nginx log, kiểm tra request ID, edge logs và response headers của nhà cung cấp.

### 8.3. Load balancer

Một số load balancer hoặc reverse proxy phía trước có thể giới hạn request size hoặc buffer. Kiểm tra listener, gateway policy và body buffering của lớp đó. Đừng thay đổi Nginx nếu request chưa tới Nginx.

### 8.4. Backend framework

Đồng bộ giới hạn Nginx và backend. Ví dụ Nginx nhận 25m nhưng framework chỉ cho 10m thì request 15m vẫn bị backend từ chối. Nếu backend giới hạn 25m còn Nginx là 10m, Nginx sẽ chặn trước.

Lập bảng cấu hình end-to-end:

| Lớp | Giá trị ví dụ | Nơi cấu hình/kiểm tra |
| --- | ---: | --- |
| CDN/WAF | 30m | Policy/dashboard của nhà cung cấp |
| Ingress | 25m | Annotation/ConfigMap/controller |
| Nginx upload location | 25m | client_max_body_size |
| Application | 25m | Framework multipart/body parser |
| Storage quota | Theo user | Application/storage policy |

Các lớp phải tương thích với nhau và có chủ đích. Thường lớp ngoài cần cho phép đủ payload để lớp trong thực hiện validation chi tiết, nhưng không nên mở giới hạn vô hạn.

## 9. Thực hành: tái hiện và sửa lỗi 413 bằng Docker Compose

Lab tạo một Nginx reverse proxy trước backend Python đơn giản. Nginx giới hạn upload ở 2m. Payload 1 MB đi qua; payload 3 MB bị Nginx từ chối trước khi backend nhận request.

### 9.1. Tạo thư mục

~~~bash
mkdir -p nginx-413-lab
cd nginx-413-lab
~~~

### 9.2. Tạo backend echo nhỏ

Tạo file app.py:

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)

        payload = json.dumps({
            "path": self.path,
            "received_bytes": len(body)
        }).encode()

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print("backend:", fmt % args, flush=True)

HTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
~~~

Backend đọc body theo Content-Length và trả số byte đã nhận. Nó chỉ phục vụ lab, không phải upload service production.

### 9.3. Tạo cấu hình Nginx

Tạo file nginx.conf:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr warn;

events {
    worker_connections 256;
}

http {
    log_format upload
        '$time_iso8601 "$request" '
        'status=$status '
        'request_length=$request_length '
        'content_length="$http_content_length" '
        'upstream_status="$upstream_status" '
        'upstream_addr="$upstream_addr" '
        'request_time=$request_time';

    access_log /dev/stdout upload;

    upstream upload_backend {
        server backend:9000;
    }

    server {
        listen 8080;
        server_name _;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location = /upload {
            client_max_body_size 2m;
            proxy_request_buffering on;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://upload_backend;
        }
    }
}
~~~

Endpoint /upload có giới hạn 2m. Nginx buffer request body trước khi chuyển tới backend. Khi body vượt giới hạn, Nginx trả 413.

### 9.4. Tạo compose.yaml

~~~yaml
services:
  backend:
    image: python:3.12-alpine
    container_name: nginx-413-backend
    working_dir: /app
    command: ["python", "/app/app.py"]
    volumes:
      - "./app.py:/app/app.py:ro"
    expose:
      - "9000"

  nginx:
    image: nginx:stable
    container_name: nginx-413-proxy
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    depends_on:
      - backend
~~~

### 9.5. Khởi động và kiểm tra

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Kiểm tra health:

~~~bash
curl -i http://127.0.0.1:18080/healthz
~~~

### 9.6. Tạo payload có kích thước xác định

Trên Linux/macOS:

~~~bash
dd if=/dev/zero of=payload-1m.bin bs=1M count=1
dd if=/dev/zero of=payload-3m.bin bs=1M count=3
ls -lh payload-1m.bin payload-3m.bin
~~~

Trên Windows PowerShell có thể tạo file lab bằng:

~~~powershell
fsutil file createnew payload-1m.bin 1048576
fsutil file createnew payload-3m.bin 3145728
~~~

Lệnh fsutil cần quyền phù hợp trên một số môi trường. Thực hiện trong thư mục lab.

### 9.7. Upload payload dưới giới hạn

~~~bash
curl -i \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload-1m.bin \
  http://127.0.0.1:18080/upload
~~~

Mong đợi HTTP 200 và JSON có received_bytes bằng 1048576. Backend log cho biết đã nhận request.

### 9.8. Upload payload vượt giới hạn

~~~bash
curl -i \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload-3m.bin \
  http://127.0.0.1:18080/upload
~~~

Mong đợi HTTP 413. Request không được chuyển tiếp tới backend. Kiểm tra:

~~~bash
docker logs --tail=100 nginx-413-proxy
docker logs --tail=100 nginx-413-backend
~~~

Nginx error log có thể ghi thông báo body vượt giới hạn. Backend không có log POST tương ứng vì Nginx đã từ chối trước khi proxy request.

### 9.9. Sửa giới hạn theo endpoint

Sửa nginx.conf:

~~~nginx
location = /upload {
    client_max_body_size 5m;
    proxy_request_buffering on;
    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://upload_backend;
}
~~~

Kiểm tra và reload:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Gửi lại payload 3 MB. Mong đợi HTTP 200 và backend báo received_bytes là 3145728.

### 9.10. Kiểm tra request lớn hơn giới hạn mới

Tạo file 6 MB rồi upload. Mong đợi 413 vì giới hạn mới là 5m. Việc test cả hai phía của ngưỡng xác nhận directive thực sự được áp dụng.

### 9.11. Dọn dẹp

~~~bash
docker compose down
~~~

Sau khi lab dừng, xóa payload và file tạm nếu không cần. Chỉ thao tác trong thư mục lab; không xóa dữ liệu hoặc volume của dịch vụ khác.

## 10. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Đã tăng giới hạn nhưng vẫn 413 | Sửa sai server/location hoặc request khớp location khác | Dùng nginx -T, kiểm tra Host và URI |
| Chỉ upload qua một hostname bị 413 | Virtual host có giới hạn khác | Kiểm tra server_name và server block |
| Upload file nhỏ được, file multipart bị 413 | Multipart boundary/metadata làm tổng body vượt limit | Tăng khoảng đệm hợp lý hoặc giảm số file |
| Nginx log không có request 413 | CDN, WAF hoặc ingress từ chối trước | Kiểm tra log lớp trước Nginx |
| upstream_status là 413 | Backend trả 413 | Kiểm tra framework body/multipart limit |
| Nginx error log báo body quá lớn | Nginx client_max_body_size từ chối | Điều chỉnh đúng context và reload |
| Đã tăng client_body_buffer_size nhưng vẫn 413 | Nhầm buffer với max body size | Đặt client_max_body_size |
| Upload lớn gây disk full | Temporary body files dùng hết storage | Kiểm tra temp path, quota và dung lượng |
| Upload chậm bị timeout | Client gửi body không đều hoặc network chậm | Kiểm tra client_body_timeout và client/network |
| Backend không thấy request | Nginx chặn trước khi proxy hoặc request chưa tới upstream | Kiểm tra upstream_status, access/error log |
| Reload xong nhưng behavior không đổi | Reload sai instance/container hoặc file mount khác | Xem nginx -T trong đúng process/container |
| Upload vượt giới hạn chỉ khi qua ingress | Controller có body size limit riêng | Kiểm tra annotation/config controller |
| Tắt buffering nhưng vẫn 413 | Body size limit vẫn được áp dụng | Điều chỉnh client_max_body_size nếu hợp lệ |
| Upload rất lớn làm backend quá tải | Thiếu quota/concurrency/storage control | Thiết kế upload flow và giới hạn theo user |

## 11. Quy trình xử lý sự cố 413 trong production

1. Thu thập URL, method, Content-Type, kích thước file và timestamp từ client.
2. Ghi nhận status, response headers và response body.
3. Dùng request ID nếu client hoặc gateway cung cấp ID đáng tin cậy.
4. Kiểm tra request có xuất hiện trong Nginx access log không.
5. Kiểm tra Nginx error log để tìm thông báo body vượt giới hạn.
6. Xem upstream_status để biết request có tới backend hay không.
7. Kiểm tra nginx -T và giá trị client_max_body_size ở http/server/location.
8. Kiểm tra CDN, WAF, load balancer và ingress controller.
9. Kiểm tra giới hạn framework/API ở backend.
10. Xác định giới hạn nghiệp vụ theo endpoint, file count và tenant quota.
11. Điều chỉnh đúng context, kiểm tra nginx -t, reload và xác minh lại.
12. Theo dõi status 413, upload success rate, temporary storage và backend load sau thay đổi.

Nếu không có request tương ứng trong Nginx logs, điều tra lớp trước. Nếu Nginx log 413 và upstream status rỗng, tập trung vào cấu hình Nginx. Nếu upstream status là 413, kiểm tra backend. Nếu mọi lớp đều ghi nhận request nhưng status khác nhau, đối chiếu request ID và thời điểm để xác định response nào tới client.

## 12. Checklist phòng tránh lỗi 413

### Cấu hình

1. Xác định endpoint nào thực sự cần upload lớn.
2. Đặt client_max_body_size ở context hẹp nhất phù hợp.
3. Kiểm tra inheritance và location matching.
4. Dùng nginx -T để xác nhận cấu hình thực tế.
5. Đồng bộ giới hạn Nginx, ingress, gateway và backend.
6. Không đặt client_max_body_size 0 nếu không có thiết kế streaming và giới hạn thay thế.
7. Phân biệt body size, memory buffer, temp storage và timeout.

### Tài nguyên và bảo mật

8. Đảm bảo temp path có quyền ghi và đủ dung lượng.
9. Kiểm tra disk quota, inode và container ephemeral storage.
10. Giới hạn kích thước từng file, tổng request và số file.
11. Có rate/concurrency limit cho upload.
12. Xác thực và phân quyền trước khi nhận dữ liệu lớn khi kiến trúc cho phép.
13. Kiểm tra file type, checksum và malware.
14. Có quota theo user/tenant và lifecycle cho file tạm.
15. Bảo vệ backend khỏi payload lớn hoặc upload chậm.

### Kiểm thử và quan sát

16. Test payload dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
17. Test multipart overhead và nhiều file.
18. Kiểm tra Nginx-generated 413 khác upstream-generated 413.
19. Theo dõi status, request_length, content_length và upstream_status.
20. Có dashboard upload success, 413 rate, bytes và temp storage.
21. Ghi lại thay đổi cấu hình và có rollback plan.
22. Kiểm tra endpoint khác vẫn giữ giới hạn ban đầu.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** HTTP 413 có nghĩa gì?

**Câu 2.** Directive nào của Nginx giới hạn request body size?

**Câu 3.** Giá trị mặc định của client_max_body_size là bao nhiêu?

**Câu 4.** Directive này có thể đặt trong những context nào?

**Câu 5.** Khi location không khai báo client_max_body_size, giá trị được lấy từ đâu?

**Câu 6.** Vì sao multipart request có thể lớn hơn tổng kích thước file?

**Câu 7.** Nginx có thể trả 413 trước khi chuyển request tới upstream không?

**Câu 8.** upstream_status giúp phân biệt loại 413 nào?

**Câu 9.** request_length khác http_content_length thế nào?

**Câu 10.** Vì sao client_body_buffer_size không sửa được lỗi 413?

**Câu 11.** client_body_timeout đo khoảng thời gian nào?

**Câu 12.** proxy_request_buffering off có tắt client_max_body_size không?

**Câu 13.** Vì sao tắt buffering có thể làm retry upstream khó hơn?

**Câu 14.** client_max_body_size 0 có rủi ro gì?

**Câu 15.** Vì sao cần kiểm tra CDN/WAF/Ingress khi không thấy request trong Nginx log?

**Câu 16.** PHP có những giới hạn upload nào cần kiểm tra?

**Câu 17.** Vì sao upload nhiều file cần tính tổng request body?

**Câu 18.** Vì sao upload rất lớn có thể cần object storage hoặc resumable upload?

**Câu 19.** Cần chạy lệnh nào trước khi reload cấu hình Nginx?

**Câu 20.** Làm thế nào xác minh thay đổi giới hạn có hiệu lực?

**Câu 21.** Vì sao không nên đặt giới hạn lớn cho toàn bộ server nếu chỉ một route cần upload lớn?

**Câu 22.** Temporary body files có thể gây lỗi gì khi storage đầy?

**Câu 23.** Nếu upstream trả 413 thì cần sửa ở đâu?

**Câu 24.** Nếu Nginx trả 413 và upstream_status rỗng, cần điều tra gì?

**Câu 25.** Một kiểm thử ngưỡng upload cần có những trường hợp nào?

### Đáp án tham khảo

1. Server từ chối request vì body vượt giới hạn.
2. client_max_body_size.
3. 1m.
4. http, server và location.
5. Kế thừa từ cấp cấu hình cha gần nhất có khai báo directive.
6. Vì multipart có boundary, headers và metadata.
7. Có; Nginx có thể phát hiện body khai báo vượt ngưỡng hoặc từ chối trong lúc đọc.
8. Phân biệt 413 do Nginx tạo với status 413 do upstream trả.
9. request_length là tổng byte request Nginx nhận; http_content_length là header Content-Length do client gửi.
10. Buffer điều khiển vùng nhớ khi đọc body, không đặt giới hạn tổng kích thước.
11. Khoảng thời gian giữa hai lần đọc liên tiếp body từ client.
12. Không; body size limit vẫn có hiệu lực.
13. Vì body có thể đã được gửi một phần tới upstream nên không thể tùy ý phát lại sang server khác.
14. Body rất lớn có thể tiêu thụ bandwidth, disk, connection và backend resources.
15. Vì lớp trước có thể từ chối request trước khi Nginx nhận.
16. upload_max_filesize và post_max_size.
17. Tổng body gồm tất cả file và multipart metadata.
18. Vì request đơn lẻ có thể giữ connection và temporary storage lâu; resumable/chunked flow hỗ trợ phục hồi.
19. nginx -t.
20. Reload đúng instance, xem nginx -T và gửi payload dưới/trên ngưỡng.
21. Vì mở rộng attack surface và tiêu thụ tài nguyên cho endpoint không cần upload lớn.
22. Nginx không thể ghi body tạm và request có thể thất bại.
23. Giới hạn multipart/body parser hoặc business policy ở backend.
24. client_max_body_size, server/location matching và các cấu hình include.
25. Payload dưới ngưỡng, đúng ngưỡng và vượt ngưỡng; thêm multipart/multiple files nếu endpoint hỗ trợ.

## 14. Tài liệu tham khảo

- [Nginx Core Module — client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size) — giới hạn request body và context.
- [Nginx Core Module — client_body_buffer_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_buffer_size) — buffer khi đọc request body.
- [Nginx Core Module — client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_timeout) — timeout giữa các lần đọc body.
- [Nginx Proxy Module — proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering) — buffering request trước khi proxy tới upstream.
- [Nginx Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html) — cấu trúc cấu hình, server và location.
- [curl man page](https://curl.se/docs/manpage.html) — gửi request body và kiểm tra response.
- [Kubernetes NGINX Ingress annotations](https://kubernetes.github.io/ingress-nginx/user-guide/nginx-configuration/annotations/) — cấu hình body size cho ingress-nginx.

**Kết luận:** Lỗi 413 thường xuất hiện khi request body vượt client_max_body_size hoặc giới hạn của một lớp khác trên đường đi. Hãy xác định thành phần trả status bằng access/error log và upstream_status, kiểm tra context cấu hình thực tế, đồng bộ giới hạn với backend, rồi kiểm thử payload dưới và trên ngưỡng. Chỉ tăng giới hạn ở endpoint cần thiết và luôn đánh giá temporary storage, timeout, quota cùng khả năng chịu tải của backend.
