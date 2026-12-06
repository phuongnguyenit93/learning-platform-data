# Phân biệt mã HTTP với `grpc-status` khi quan sát lỗi

## 1. Vì sao một RPC có HTTP 200 nhưng vẫn thất bại?

gRPC chạy trên HTTP/2. Một lời gọi RPC có thể được truyền qua các HTTP/2 HEADERS, DATA frames và kết thúc bằng HEADERS chứa trailers. Trong response gRPC thông thường:

- HTTP/2 pseudo-header `:status` thường có giá trị `200`.
- `content-type` có dạng `application/grpc` hoặc biến thể như `application/grpc+proto`.
- Kết quả nghiệp vụ của RPC được đặt trong trailer `grpc-status`.
- Thông tin mô tả lỗi tùy chọn có thể nằm trong `grpc-message` và `grpc-status-details-bin`.

Ví dụ:

~~~text
HTTP/2 :status: 200
content-type: application/grpc

grpc-status: 13
grpc-message: database%20connection%20failed
~~~

HTTP transport đã trả response với status 200, nhưng RPC kết thúc bằng `INTERNAL` (mã gRPC 13). Nếu dashboard chỉ đếm HTTP 2xx, hệ thống có thể bị đánh giá là khỏe trong khi lời gọi gRPC thực tế thất bại.

Đây là khác biệt quan trọng khi dùng Nginx làm reverse proxy cho gRPC trong module **NETWORK_PROXY_NGINX**. Nginx cần hỗ trợ HTTP/2 và dùng `grpc_pass`; người vận hành phải quan sát cả tầng HTTP/2 lẫn trạng thái RPC.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt HTTP status với gRPC status, đọc response trailers, hiểu các mã gRPC 0–16, nhận diện lỗi do proxy/truyền tải, cấu hình Nginx ghi lại `grpc-status` và chẩn đoán mà không nhầm HTTP 200 với RPC thành công.

## 2. Hai tầng trạng thái của một lời gọi gRPC

### 2.1. HTTP status mô tả response ở tầng HTTP

HTTP/2 cung cấp trạng thái response qua pseudo-header `:status`. Với gRPC, response hợp lệ thông thường sử dụng HTTP 200; phần kết quả RPC được truyền bằng metadata gRPC ở trailers.

HTTP status giúp trả lời các câu hỏi như:

- HTTP/2 stream có nhận được response theo giao thức không?
- Proxy hoặc gateway có trả lỗi ở tầng HTTP không?
- Có thể đã xảy ra lỗi kết nối, timeout hoặc định tuyến trước khi backend trả một gRPC response hợp lệ không?

HTTP status **không mô tả đầy đủ kết quả nghiệp vụ của RPC**.

### 2.2. `grpc-status` mô tả kết quả RPC

gRPC quy định status của lời gọi ở phần trailers. `grpc-status` là mã số thập phân:

- `0` là `OK`.
- Giá trị khác `0` biểu thị lời gọi kết thúc với trạng thái lỗi hoặc trạng thái không thành công tương ứng.

~~~text
HTTP/2 :status: 200
content-type: application/grpc

grpc-status: 5
grpc-message: customer%20not%20found
~~~

Đây là HTTP 200 nhưng RPC trả `NOT_FOUND`. Client gRPC phải đọc trailer để biết kết quả cuối cùng.

### 2.3. Bảng phân biệt nhanh

| Trường | Tầng | Ý nghĩa |
| --- | --- | --- |
| `:status` | HTTP/2 | Trạng thái HTTP của response |
| `content-type` | HTTP | Xác định nội dung response có phải gRPC hay không |
| `grpc-status` | gRPC | Kết quả cuối cùng của lời gọi RPC |
| `grpc-message` | gRPC | Thông điệp mô tả trạng thái, nếu có |
| `grpc-status-details-bin` | gRPC | Chi tiết lỗi dạng nhị phân, nếu có |

Không thể suy ra `grpc-status` chỉ từ `:status`. Cũng không thể tự đổi mọi mã gRPC thành HTTP status bằng cách so sánh cùng số hoặc tên gần giống nhau.

## 3. Response gRPC nằm ở HEADERS, DATA và trailers như thế nào?

### 3.1. Một lời gọi thành công

~~~text
HEADERS
  :status: 200
  content-type: application/grpc

DATA
  <gRPC length-prefixed message>

HEADERS (END_STREAM)
  grpc-status: 0
~~~

Phần DATA chứa message gRPC đã được đóng khung theo định dạng gRPC. Trailers kết thúc lời gọi và mang trạng thái cuối cùng.

### 3.2. Một lỗi nghiệp vụ vẫn có HTTP 200

~~~text
HEADERS
  :status: 200
  content-type: application/grpc

DATA
  <optional response message>

HEADERS (END_STREAM)
  grpc-status: 7
  grpc-message: permission%20denied
~~~

Ví dụ này thể hiện `PERMISSION_DENIED`. HTTP/2 response đã được trao đổi bình thường, nhưng ứng dụng không cho phép thao tác.

### 3.3. Trailers-only response

Nếu server phát hiện lỗi ngay khi xử lý request, response có thể không chứa DATA message:

~~~text
HEADERS (END_STREAM)
  :status: 200
  content-type: application/grpc
  grpc-status: 12
  grpc-message: method%20not%20implemented
~~~

Đây là dạng **trailers-only**. Client vẫn phải đọc `grpc-status`; không được giả định rằng thiếu DATA đồng nghĩa lỗi HTTP.

### 3.4. `grpc-message` và `grpc-status-details-bin`

- `grpc-message` là thông điệp UTF-8 được percent-encode theo quy tắc của giao thức gRPC. Ví dụ dấu cách có thể được biểu diễn thành `%20`.
- `grpc-status-details-bin` là dữ liệu nhị phân được mã hóa Base64, thường dùng để mang cấu trúc chi tiết lỗi như `google.rpc.Status` trong richer error model.
- `grpc-status-details-bin` là tùy chọn và thường chỉ có ý nghĩa khi status không phải OK.
- Proxy hoặc log HTTP thông thường không tự hiểu nội dung protobuf bên trong trường binary này.

Không nên đưa nội dung chi tiết có thể chứa dữ liệu cá nhân, SQL, token hoặc thông tin nội bộ vào `grpc-message` rồi ghi thẳng ra log công khai.

## 4. Danh sách mã trạng thái gRPC 0–16

gRPC định nghĩa một bộ status code chuẩn. Bảng dưới đây là mã và ý nghĩa phổ biến ở tầng RPC:

| Mã | Tên | Ý nghĩa |
| ---: | --- | --- |
| 0 | `OK` | Lời gọi hoàn tất thành công |
| 1 | `CANCELLED` | Lời gọi bị hủy, thường do client hoặc bên gọi |
| 2 | `UNKNOWN` | Lỗi không xác định hoặc không đủ thông tin để phân loại |
| 3 | `INVALID_ARGUMENT` | Tham số đầu vào không hợp lệ, bất kể trạng thái hệ thống |
| 4 | `DEADLINE_EXCEEDED` | Deadline hết hạn trước khi lời gọi hoàn tất |
| 5 | `NOT_FOUND` | Không tìm thấy tài nguyên được yêu cầu |
| 6 | `ALREADY_EXISTS` | Tài nguyên cần tạo đã tồn tại |
| 7 | `PERMISSION_DENIED` | Người gọi không có quyền thực hiện thao tác |
| 8 | `RESOURCE_EXHAUSTED` | Hết quota hoặc tài nguyên như bộ nhớ, dung lượng, giới hạn lưu lượng |
| 9 | `FAILED_PRECONDITION` | Trạng thái hệ thống chưa đáp ứng điều kiện để thực hiện thao tác |
| 10 | `ABORTED` | Thao tác bị hủy, thường do xung đột đồng thời hoặc transaction |
| 11 | `OUT_OF_RANGE` | Thao tác vượt ngoài phạm vi hợp lệ |
| 12 | `UNIMPLEMENTED` | Phương thức hoặc tính năng chưa được triển khai/hỗ trợ |
| 13 | `INTERNAL` | Lỗi nội bộ nghiêm trọng hoặc invariant của hệ thống bị vi phạm |
| 14 | `UNAVAILABLE` | Dịch vụ hiện không khả dụng; có thể là tình trạng tạm thời |
| 15 | `DATA_LOSS` | Mất hoặc hỏng dữ liệu không thể khôi phục |
| 16 | `UNAUTHENTICATED` | Thiếu hoặc sai thông tin xác thực |

### 4.1. Những cặp status thường bị nhầm

| Cặp | Cách phân biệt |
| --- | --- |
| `UNAUTHENTICATED` / `PERMISSION_DENIED` | Chưa xác minh được danh tính / đã biết người gọi nhưng không có quyền |
| `INVALID_ARGUMENT` / `FAILED_PRECONDITION` | Tham số sai trong mọi trạng thái / tham số có thể hợp lệ nhưng trạng thái hiện tại chưa cho phép thao tác |
| `FAILED_PRECONDITION` / `ABORTED` | Cần sửa trạng thái trước khi gọi lại / thường cần retry ở cấp cao hơn, ví dụ chạy lại transaction |
| `ABORTED` / `UNAVAILABLE` | Xung đột cần xử lý ở cấp workflow / lỗi tạm thời có thể retry chính lời gọi nếu an toàn |
| `DEADLINE_EXCEEDED` / `UNAVAILABLE` | Hết thời hạn RPC / dịch vụ hoặc kết nối không khả dụng |

Không phải mọi status đều do thư viện gRPC tự tạo. Một số status thường do ứng dụng quyết định, ví dụ `INVALID_ARGUMENT`, `NOT_FOUND`, `ALREADY_EXISTS`, `FAILED_PRECONDITION`, `ABORTED`, `OUT_OF_RANGE` và `DATA_LOSS`.

### 4.2. Status không tự quyết định có nên retry hay không

`UNAVAILABLE` thường có thể được cân nhắc retry với backoff, nhưng không phải mọi RPC đều idempotent. `DEADLINE_EXCEEDED` cũng không chứng minh thao tác phía server chưa được thực hiện: server có thể đã commit thay đổi nhưng response về client bị trễ.

Trước khi retry, cần biết:

- RPC có idempotent hay không.
- Request đã tới backend và có thể đã tạo side effect chưa.
- Có idempotency key hoặc cơ chế deduplication không.
- Deadline còn đủ thời gian cho lần thử tiếp theo không.
- Status do ứng dụng trả hay do runtime/proxy tổng hợp.

Không cấu hình retry mù quáng chỉ dựa trên một mã status.

## 5. HTTP status khác 200 khi gRPC đi qua proxy

### 5.1. Khi nào client nhận HTTP status thay vì gRPC trailer?

Một lời gọi có thể không tới được gRPC server hoặc không nhận được response gRPC hợp lệ. Ví dụ:

- Nginx không kết nối được upstream.
- Backend không phản hồi trước timeout.
- Proxy phía trước trả trang HTML 502/503/504.
- Request đi nhầm HTTP server không hỗ trợ gRPC.
- TLS/ALPN/HTTP2 handshake thất bại trước khi RPC bắt đầu.
- Một intermediary trả HTTP response không có `grpc-status`.

Trong những tình huống đó, client gRPC có thể phải tổng hợp một gRPC status từ HTTP status vì không có trailer gRPC để đọc.

### 5.2. Bảng ánh xạ HTTP → gRPC khi không có `grpc-status`

gRPC công bố bảng ánh xạ dành cho **client nhận HTTP response nhưng không có `grpc-status`**:

| HTTP status | gRPC status được ánh xạ |
| --- | --- |
| 400 Bad Request | `INTERNAL` |
| 401 Unauthorized | `UNAUTHENTICATED` |
| 403 Forbidden | `PERMISSION_DENIED` |
| 404 Not Found | `UNIMPLEMENTED` |
| 429 Too Many Requests | `UNAVAILABLE` |
| 502 Bad Gateway | `UNAVAILABLE` |
| 503 Service Unavailable | `UNAVAILABLE` |
| 504 Gateway Timeout | `UNAVAILABLE` |
| Các mã khác | `UNKNOWN` |

**Quy tắc quan trọng:** bảng này chỉ dùng khi response **không có `grpc-status`**. Nếu trailer `grpc-status` đã được cung cấp, client phải dùng status gRPC đó. Ánh xạ không đối xứng và không phải phép chuyển đổi 1:1 giữa HTTP và gRPC.

Ví dụ:

- HTTP 200 + `grpc-status: 14` → `UNAVAILABLE`.
- HTTP 503 không có `grpc-status` → client có thể tổng hợp `UNAVAILABLE`.
- HTTP 200 không có `grpc-status` → không thể coi là thành công; mapping client có thể cho `UNKNOWN`.

Điều này giải thích vì sao một lỗi do Nginx trả về có thể được client báo thành gRPC `UNAVAILABLE` dù không có backend nào phát trailer `grpc-status: 14`.

## 6. Nginx xử lý gRPC ở đâu trong chuỗi?

Một cấu hình gRPC proxy có thể có các chặng:

~~~text
gRPC client
   |
   | HTTP/2 + TLS (h2)
   v
Nginx: TLS termination, HTTP/2, grpc_pass
   |
   | HTTP/2 (h2c hoặc TLS)
   v
gRPC backend
~~~

Nginx cần module gRPC proxy và hỗ trợ HTTP/2. Directive `grpc_pass` chuyển request tới gRPC server; scheme `grpc://` dùng upstream gRPC không TLS, còn `grpcs://` dùng TLS tới upstream.

Ví dụ frontend HTTPS:

~~~nginx
http {
    upstream grpc_backend {
        server 10.20.0.11:50051;
        server 10.20.0.12:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name rpc.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            grpc_connect_timeout 5s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;
        }
    }
}
~~~

Đây là ví dụ cấu hình, cần thay địa chỉ backend và đường dẫn chứng chỉ bằng giá trị thật. Backend phải nhận gRPC qua HTTP/2 tại cổng 50051. Cú pháp `http2 on;` áp dụng cho các bản Nginx hỗ trợ directive này; trên bản cũ có thể dùng `listen 443 ssl http2;`. Kiểm tra phiên bản và cú pháp của binary đang chạy trước khi triển khai.

Nếu cần TLS cả chặng Nginx → backend, dùng `grpc_pass grpcs://...` và cấu hình xác minh TLS upstream phù hợp:

~~~nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    grpc_connect_timeout 5s;
    grpc_send_timeout 60s;
    grpc_read_timeout 60s;
}
~~~

Không tắt xác minh chứng chỉ để chữa lỗi TLS. SNI, tên certificate, CA tin cậy và hostname upstream phải khớp với thiết kế.

## 7. Nginx chuyển tiếp gRPC trailers như thế nào?

Module `ngx_http_grpc_module` chuyển các trailer fields nhận từ upstream tới client mà không diễn giải nội dung của chúng. Vì thế `grpc-status` có thể được chuyển tiếp như trailer gRPC; Nginx không cần biến nó thành HTTP status khác để client hiểu.

### 7.1. `grpc_intercept_errors` không phải bộ đọc `grpc-status`

Nginx có directive:

~~~nginx
grpc_intercept_errors on;
~~~

Directive này quyết định response từ gRPC upstream có **HTTP response code từ 300 trở lên** có được chuyển thẳng tới client hay bị Nginx intercept để xử lý bằng `error_page`.

Nó không có nghĩa Nginx sẽ đọc trailer `grpc-status` rồi chuyển `NOT_FOUND` thành HTTP 404 hoặc `INTERNAL` thành HTTP 500. Một gRPC response HTTP 200 với trailer `grpc-status: 13` vẫn là HTTP 200 ở tầng HTTP.

Nếu muốn giữ nguyên ngữ nghĩa gRPC, cần cẩn thận khi bật `grpc_intercept_errors` và khi viết `error_page`. Không biến response gRPC thành HTML error page chỉ vì một RPC kết thúc bằng status khác 0.

### 7.2. `grpc_next_upstream` cũng xét lỗi ở tầng proxy

Nginx có `grpc_next_upstream` để quy định khi nào thử backend khác, ví dụ lỗi kết nối, timeout hoặc một số HTTP status từ upstream. Directive này hữu ích khi Nginx chưa nhận được response hợp lệ và request còn có thể được thử lại theo chính sách.

Tuy nhiên, `grpc_next_upstream` không phải bộ retry theo mọi mã `grpc-status` trong trailers. Nếu backend trả HTTP 200 và kết thúc RPC bằng `grpc-status: 14`, Nginx đã nhận được response gRPC với trailers; không nên giả định directive này sẽ đọc `UNAVAILABLE` rồi tự thử peer tiếp theo.

Retry dựa trên gRPC status thường cần được thiết kế ở client/runtime hoặc tầng ứng dụng, với chính sách idempotency, deadline và duplicate suppression phù hợp.

## 8. Ghi log cả HTTP status và gRPC status trong Nginx

### 8.1. Vì sao chỉ ghi `$status` là chưa đủ?

Nginx có các biến:

- `$status`: HTTP status cuối cùng mà Nginx ghi nhận cho response.
- `$upstream_status`: HTTP status của response nhận từ upstream.
- `$upstream_addr`: địa chỉ backend được liên hệ.
- `$upstream_response_time`: thời gian nhận response từ upstream.

Các biến trên không thay thế trailer `grpc-status`. Với một RPC lỗi nghiệp vụ nhưng HTTP response hợp lệ, log có thể trông như:

~~~text
status=200 upstream_status=200 grpc_status=13
~~~

Nếu dashboard chỉ đếm HTTP 5xx, nó có thể bỏ sót lỗi này.

### 8.2. Dùng `$upstream_trailer_grpc_status`

Nginx upstream module cung cấp biến `$upstream_trailer_...` để lấy field từ response trailers của upstream. Với gRPC, có thể ghi:

~~~nginx
log_format grpc_trace
    'request="$request" '
    'http_status=$status '
    'upstream_http_status="$upstream_status" '
    'grpc_status="$upstream_trailer_grpc_status" '
    'grpc_message="$upstream_trailer_grpc_message" '
    'upstream_addr="$upstream_addr" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.example.test;

    access_log /var/log/nginx/grpc-access.log grpc_trace;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

`log_format` được khai báo trong context `http`; `access_log` được đặt ở context server/location phù hợp. Ví dụ chỉ minh họa phần log và route, cần ghép vào cấu hình gRPC đầy đủ.

Biến `$upstream_trailer_grpc_status` cần Nginx upstream module hỗ trợ biến trailer (được giới thiệu từ Nginx 1.13.10). Nếu binary quá cũ hoặc build không hỗ trợ, cần kiểm tra phiên bản/module trước khi sử dụng. `$upstream_trailer_grpc_message` cũng có thể ghi lại thông điệp percent-encoded; cân nhắc bỏ trường này nếu nội dung có thể chứa thông tin nhạy cảm.

Khi có nhiều lần thử upstream, các biến upstream có thể chứa nhiều giá trị theo quy tắc phân tách của Nginx. Hãy đối chiếu `$upstream_addr`, `$upstream_status` và trailer để hiểu lần thử nào tạo response cuối. Không giả định một trường log đơn lẻ luôn đại diện cho mọi lần thử.

### 8.3. Vì sao log có thể trống grpc_status?

Một giá trị trống không tự động có nghĩa `grpc-status` bằng 0. Có thể xảy ra các tình huống:

- Nginx không nhận được response trailers từ upstream.
- Kết nối bị reset hoặc timeout trước khi RPC kết thúc.
- Nginx trả lỗi ở tầng HTTP trước khi nhận response gRPC.
- Backend hoặc intermediary trả response không đúng định dạng gRPC.
- Phiên bản Nginx không hỗ trợ biến trailer hoặc cách log chưa đúng.

Trong trường hợp này, cần xem thêm error log, HTTP status, upstream status, gRPC client error và trace của backend.

### 8.4. Không ghi metadata nhạy cảm

`grpc-message` có thể chứa mô tả lỗi do ứng dụng tạo. `grpc-status-details-bin` có thể chứa chi tiết cấu trúc. Không nên ghi toàn bộ metadata, authorization header, token, dữ liệu người dùng hoặc binary details vào access log mặc định.

Hãy ưu tiên ghi mã status, method, service, request ID, thời gian và địa chỉ upstream. Nếu cần lưu message chi tiết, phải có chính sách lọc, giới hạn độ dài, phân quyền và thời gian lưu phù hợp.

## 9. Đọc một số tình huống lỗi thường gặp

| HTTP status | Trailer grpc-status | Cách hiểu |
| ---: | ---: | --- |
| 200 | 0 | HTTP transport và RPC đều hoàn tất thành công |
| 200 | 5 | HTTP response hợp lệ; RPC không tìm thấy tài nguyên |
| 200 | 7 | HTTP response hợp lệ; RPC bị từ chối quyền |
| 200 | 13 | HTTP response hợp lệ; RPC gặp lỗi nội bộ |
| 200 | 14 | HTTP response hợp lệ; RPC báo dịch vụ không khả dụng |
| 502 | Không có | Có thể Nginx không kết nối được upstream hoặc nhận response không hợp lệ |
| 503 | Không có | Có thể proxy/gateway không có backend khả dụng hoặc chủ động từ chối |
| 504 | Không có | Có thể proxy timeout khi chờ upstream |
| 200 | Không có | Response có thể không tuân thủ gRPC; client có thể tổng hợp `UNKNOWN` |

### 9.1. HTTP 200, gRPC 5: lỗi nghiệp vụ

~~~text
http_status=200
upstream_http_status=200
grpc_status=5
grpc_message="order%20not%20found"
~~~

Hướng điều tra: kiểm tra ID tài nguyên, tenant, dữ liệu và logic ứng dụng. Không tăng `grpc_read_timeout` hoặc đổi upstream chỉ vì thấy một RPC `NOT_FOUND`.

### 9.2. HTTP 200, gRPC 14: backend báo không khả dụng

~~~text
http_status=200
upstream_http_status=200
grpc_status=14
grpc_message="dependency%20temporarily%20unavailable"
~~~

Hướng điều tra: kiểm tra backend và phụ thuộc, tải hệ thống, quota, readiness và retry ở client. Đây vẫn là một gRPC response hợp lệ về mặt giao thức; không nhất thiết là Nginx gặp lỗi HTTP.

### 9.3. HTTP 502, không có gRPC trailer

~~~text
http_status=502
upstream_http_status="502"
grpc_status=""
upstream_addr="10.20.0.11:50051"
~~~

Hướng điều tra: kiểm tra địa chỉ/port backend, HTTP/2 giữa Nginx và upstream, TLS nếu dùng `grpcs://`, error log và khả năng backend đang lắng nghe. Client gRPC có thể ánh xạ HTTP 502 không có `grpc-status` thành `UNAVAILABLE`.

### 9.4. HTTP 504, không có gRPC trailer

Hướng điều tra: xem `grpc_read_timeout`, `grpc_send_timeout`, `grpc_connect_timeout`, thời gian xử lý backend và deadline từ client. `grpc_read_timeout` là khoảng chờ giữa các lần đọc response từ gRPC server, không phải tổng deadline của toàn bộ RPC.

## 10. Timeout, deadline và gRPC status

### 10.1. Deadline phía client khác timeout Nginx

Client gRPC có thể đặt deadline cho lời gọi. Deadline là thời điểm mà client không còn chờ kết quả RPC; khi hết hạn, client thường nhận `DEADLINE_EXCEEDED` (mã 4).

Nginx có các directive:

| Directive | Hướng | Vai trò |
| --- | --- | --- |
| `grpc_connect_timeout` | Nginx → upstream | Giới hạn thời gian thiết lập kết nối tới gRPC server |
| `grpc_send_timeout` | Nginx → upstream | Giới hạn khoảng giữa các lần ghi request tới gRPC server |
| `grpc_read_timeout` | Upstream → Nginx | Giới hạn khoảng giữa các lần đọc response từ gRPC server |

Các timeout này không phải cùng một deadline end-to-end. Một RPC có thể hết deadline ở client trước khi Nginx chạm `grpc_read_timeout`; hoặc Nginx đóng upstream trước deadline client.

### 10.2. Một timeout có thể xuất hiện thành status nào?

| Tình huống | Biểu hiện có thể gặp |
| --- | --- |
| Client deadline hết hạn | `DEADLINE_EXCEEDED` ở client |
| Backend trả trailer `grpc-status: 4` | RPC kết thúc với `DEADLINE_EXCEEDED` |
| Nginx timeout khi đọc upstream và trả HTTP 504 không có trailer | Client có thể tổng hợp `UNAVAILABLE` theo HTTP-to-gRPC mapping |
| Kết nối HTTP/2 bị reset | Client runtime ánh xạ lỗi transport sang status phù hợp, thường có thể là `UNAVAILABLE` hoặc `INTERNAL` tùy lỗi |

Do đó, không thể chỉ nhìn một status `DEADLINE_EXCEEDED` rồi khẳng định Nginx đã timeout. Hãy phân biệt status do client deadline, do backend gửi trong trailers, hay do runtime tổng hợp từ transport.

### 10.3. Streaming RPC

Với server-streaming, client-streaming hoặc bidirectional-streaming, một RPC có thể trao đổi nhiều message trước khi kết thúc. `grpc-status` thường chỉ xuất hiện ở trailers cuối cùng.

Nếu stream đang hoạt động nhưng backend không gửi dữ liệu trong khoảng `grpc_read_timeout`, Nginx có thể đóng kết nối. Nếu backend gửi message đều nhưng cuối cùng trả `grpc-status: 13`, đó là lỗi RPC ở thời điểm kết thúc, không phải lỗi HTTP read timeout.

## 11. Cấu hình và kiểm tra Nginx gRPC

### 11.1. Kiểm tra binary và cấu hình

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

- `nginx -V` cho biết phiên bản, build options và module liên quan.
- Module gRPC proxy cần hỗ trợ HTTP/2 (`ngx_http_v2_module`).
- `nginx -t` kiểm tra cú pháp cấu hình.
- `nginx -T` in cấu hình đã include để xác định `grpc_pass`, HTTP/2, timeout và log format.

Nếu Nginx chạy trong container hoặc dùng `-p`/`-c` riêng, hãy kiểm tra đúng binary và đúng cấu hình của tiến trình đó. Đầu ra `nginx -T` có thể chứa thông tin nội bộ và đường dẫn bí mật; không chia sẻ nguyên vẹn ra nơi công khai.

### 11.2. Dùng grpcurl kiểm tra RPC

Nếu dịch vụ có reflection được bật, có thể liệt kê service:

~~~bash
grpcurl -vv rpc.example.test:443 list
~~~

Gọi một phương thức với dữ liệu JSON phù hợp:

~~~bash
grpcurl -vv \
  -d '{"id":"order-123"}' \
  rpc.example.test:443 \
  example.orders.v1.OrderService/GetOrder
~~~

Tên service, method và payload là ví dụ; phải thay bằng API thật. Nếu server không bật reflection, cung cấp proto/protoset tương ứng bằng tùy chọn của `grpcurl`.

`grpcurl -vv` giúp quan sát thông tin request/response và status ở client. Nó không thay thế access log Nginx hay trace backend; hãy ghép request ID và thời gian để tìm cùng một RPC qua các tầng.

### 11.3. Đối chiếu client, Nginx và backend

Khi một lời gọi lỗi, thu thập:

1. Status và message mà client gRPC báo.
2. HTTP status, `$upstream_status`, `$upstream_addr` và `$upstream_response_time` ở Nginx.
3. `$upstream_trailer_grpc_status` nếu biến này khả dụng.
4. Error log của Nginx tại cùng thời điểm.
5. Server log và distributed trace của service.
6. Deadline, method, request ID và trạng thái retry.

Không dùng payload nhạy cảm làm correlation ID. Một request ID ngẫu nhiên, được tạo hoặc xác nhận theo chính sách tin cậy, thường phù hợp hơn.

## 12. Bảng chẩn đoán nhanh

| Dấu hiệu | Khả năng | Bước kiểm tra |
| --- | --- | --- |
| HTTP 200, `grpc-status=5` | Không tìm thấy tài nguyên | Kiểm tra dữ liệu, ID, tenant và route |
| HTTP 200, `grpc-status=7` | Quyền bị từ chối | Kiểm tra identity, policy và authorization |
| HTTP 200, `grpc-status=8` | Hết quota/tài nguyên | Kiểm tra quota, concurrency, memory và rate limit |
| HTTP 200, `grpc-status=13` | Backend/runtime báo lỗi nội bộ | Xem stack trace, dependency và server logs |
| HTTP 200, `grpc-status=14` | Backend báo unavailable | Xem readiness, dependency, tải và retry |
| HTTP 502, trailer trống | Kết nối/response upstream lỗi | Kiểm tra port, protocol HTTP/2, TLS và error log |
| HTTP 503, trailer trống | Gateway không phục vụ request | Kiểm tra upstream availability, policy và quá tải |
| HTTP 504, trailer trống | Gateway chờ upstream quá lâu | Kiểm tra grpc timeout, deadline và backend latency |
| HTTP 200, trailer trống | Response không đầy đủ hoặc không đúng gRPC | Kiểm tra content-type, trailers, intermediary và version |
| Client báo `DEADLINE_EXCEEDED`, Nginx không có 504 | Deadline client có thể hết trước timeout proxy | Kiểm tra `grpc-timeout`, client deadline và trace |
| `grpc-status` có nhưng `$status` luôn 200 | Có thể là hành vi bình thường của gRPC | Dashboard cần metric gRPC status riêng |
| `grpc-status` không xuất hiện trong access log | Biến trailer không hỗ trợ, trailer không tới hoặc response chưa kết thúc | Kiểm tra Nginx version/build, upstream trailers và error log |

## 13. Bài tập tình huống và lời giải

### Bài 1 — HTTP 200 có đồng nghĩa RPC thành công?

Client nhận:

~~~text
:status: 200
content-type: application/grpc
grpc-status: 5
grpc-message: user%20not%20found
~~~

**Đáp án:** không. HTTP response là 200, nhưng RPC kết thúc với `NOT_FOUND` (5). Cần ghi nhận đây là lỗi nghiệp vụ/API, không phải HTTP transport success toàn phần.

### Bài 2 — HTTP 503 không có trailer

Client nhận HTTP 503 từ gateway và không có `grpc-status`.

**Đáp án:** đây có thể là lỗi proxy hoặc intermediary trước khi nhận được gRPC trailers. Theo HTTP-to-gRPC mapping, client có thể tổng hợp `UNAVAILABLE` (14). Cần kiểm tra Nginx upstream availability và error log; không kết luận backend đã tự trả `grpc-status: 14`.

### Bài 3 — HTTP 200 nhưng không có `grpc-status`

Một server trả HTTP 200 và `content-type: application/grpc`, nhưng stream kết thúc mà không có trailer status.

**Đáp án:** response không hoàn chỉnh theo giao thức. Client không được tự coi đó là `OK`; theo HTTP-to-gRPC mapping, HTTP 200 không có `grpc-status` có thể được tổng hợp thành `UNKNOWN`. Kiểm tra server implementation, proxy và việc đóng HTTP/2 stream.

### Bài 4 — `grpc_intercept_errors on` có bắt được INTERNAL?

Backend trả HTTP 200 với trailer `grpc-status: 13`. Nginx đặt:

~~~nginx
grpc_intercept_errors on;
error_page 500 502 503 504 /gateway-error;
~~~

**Đáp án:** không theo cách suy luận này. `grpc_intercept_errors` xử lý HTTP response code từ 300 trở lên; trailer `grpc-status: 13` không làm HTTP `:status` đổi thành 500. Nginx vẫn có thể chuyển tiếp trailer gRPC. Muốn quan sát lỗi RPC, log trailer status.

### Bài 5 — Nên retry mã nào?

Một client nhận `UNAVAILABLE` từ RPC `CreatePayment`.

**Đáp án:** không retry mù quáng. `UNAVAILABLE` thường là trạng thái tạm thời, nhưng thao tác tạo thanh toán có thể đã được xử lý trước khi kết nối bị lỗi. Cần idempotency key, trạng thái giao dịch và retry policy có backoff/deadline trước khi gửi lại.

### Bài 6 — `DEADLINE_EXCEEDED` có chứng minh Nginx timeout?

Client báo `DEADLINE_EXCEEDED`, nhưng access log Nginx có HTTP 200 và trailer `grpc-status=4`.

**Đáp án:** backend hoặc gRPC runtime đã trả trailer status 4. Đây không phải bằng chứng Nginx `grpc_read_timeout` đã kích hoạt. Cần xem deadline client/server, thời gian xử lý và trace.

### Bài 7 — Vì sao dashboard 2xx xanh nhưng người dùng vẫn lỗi?

Dashboard chỉ thống kê `$status` và `$upstream_status`; cả hai thường là 200. Người dùng phản ánh nhiều RPC bị `PERMISSION_DENIED`.

**Đáp án:** dashboard đang quan sát HTTP status nhưng bỏ qua gRPC trailers. Thêm metric/log cho `grpc-status` ở Nginx nếu khả dụng và ở ứng dụng; phân loại lỗi theo service/method mà không ghi dữ liệu nhạy cảm.

### Bài 8 — HTTP 404 có phải gRPC NOT_FOUND?

Nginx trả HTTP 404 khi client gọi nhầm path gRPC và không có `grpc-status`.

**Đáp án:** theo mapping khi không có trailer, HTTP 404 được client ánh xạ thành `UNIMPLEMENTED` (12), không phải `NOT_FOUND` (5). `NOT_FOUND` là status RPC cho tài nguyên không tồn tại trong một method hợp lệ.

## 14. Nguyên tắc quan sát và vận hành

Khi phân tích một lỗi gRPC qua Nginx, hãy đi theo thứ tự:

1. **Xác nhận giao thức:** client có kết nối HTTP/2 thành công không? TLS/ALPN có thương lượng đúng không?
2. **Kiểm tra HTTP response:** `$status` và `$upstream_status` là bao nhiêu?
3. **Đọc gRPC trailer:** có `$upstream_trailer_grpc_status` không, giá trị là gì?
4. **Phân biệt nguồn lỗi:** backend phát status, Nginx phát HTTP error, hay client runtime tổng hợp từ transport?
5. **Đối chiếu thời gian:** deadline client, `grpc_connect_timeout`, `grpc_send_timeout`, `grpc_read_timeout` và latency backend.
6. **Kiểm tra tính an toàn khi retry:** RPC có idempotent không, backend có thể đã thực hiện side effect chưa?
7. **Liên kết trace:** dùng request ID, service/method, upstream address và thời điểm để nối client, proxy và backend.

Không đánh đồng HTTP 200 với RPC thành công, không đổi gRPC status thành HTTP status theo cùng số và không retry mọi lỗi tự động. Hệ thống giám sát gRPC cần theo dõi **HTTP transport status và gRPC application status như hai tín hiệu riêng**.

## 15. Tài liệu tham khảo

- [Nginx — Module ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): cấu hình `grpc_pass`, timeout, `grpc_intercept_errors` và hành vi chuyển tiếp trailers.
- [Nginx — Module ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): biến `$upstream_status` và `$upstream_trailer_...`.
- [gRPC — HTTP/2 protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): cấu trúc HEADERS, DATA, trailers, `grpc-status` và `grpc-message`.
- [gRPC — HTTP to gRPC Status Code Mapping](https://grpc.github.io/grpc/core/md_doc_http-grpc-status-mapping.html): ánh xạ khi client nhận HTTP response không có `grpc-status`.
- [gRPC — Status Codes](https://grpc.io/docs/guides/status-codes/): danh sách mã và ý nghĩa status gRPC.
