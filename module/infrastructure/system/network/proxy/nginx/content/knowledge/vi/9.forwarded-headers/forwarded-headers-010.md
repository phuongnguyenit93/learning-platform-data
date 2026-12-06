# Truyền mã yêu cầu và mã truy vết qua nhiều tầng proxy

## 1. Mục tiêu và bài toán thực tế

Một request tới dịch vụ web có thể đi qua nhiều hệ thống trước khi được xử lý:

~~~text
Client
   │ HTTPS
   ▼
CDN / Load Balancer
   │
   ▼
Nginx biên (edge reverse proxy)
   │
   ▼
Nginx gateway nội bộ
   │
   ▼
Ứng dụng API
   ├── Database
   └── Dịch vụ thanh toán / hàng đợi
~~~

Giả sử client báo lỗi `502` lúc 10:35:18. Mỗi tầng có access log riêng; một số request đồng thời có cùng path, client IP có thể là IP NAT hoặc CDN, và thời gian trên các máy có thể lệch nhau. Làm sao xác định **dòng log nào thuộc cùng một request** và tìm được chặng gây lỗi?

Giải pháp thường dùng là truyền **mã tương quan yêu cầu (request/correlation ID)** xuyên suốt những chặng xử lý; với hệ thống có tracing, sử dụng thêm **trace context** để liên kết các span của một giao dịch phân tán. Đây là hai loại thông tin khác nhau, dù đều hỗ trợ truy vết.

Bài học thuộc chương **Header và IP gốc** của mô-đun **NETWORK_PROXY_NGINX**. Trong quá trình cấu hình Nginx làm web server và reverse proxy trước các virtual host, `location`, nhóm `upstream`, load balancer và TLS/HTTPS, người vận hành cần hiểu header nào được truyền tiếp, header nào phải được ghi đè ở biên tin cậy. Các nguyên tắc còn áp dụng cho cache, WebSocket, gRPC, access control, rate limit và logging.

**Kết quả học tập:**

1. Phân biệt request ID, correlation ID, trace ID, span ID và header W3C `traceparent`.
2. Xây chính sách tạo, kiểm tra và truyền `X-Request-ID` qua edge, gateway và ứng dụng.
3. Giải thích ý nghĩa của `$request_id`, `$http_x_request_id` và `proxy_set_header` trong Nginx.
4. Hiểu khi nào được truyền `traceparent`/`tracestate` và vì sao không tự “chế” trace context từ một request ID.
5. Thiết kế access log, response header và kịch bản kiểm tra nhằm lần theo request giữa nhiều tầng.
6. Phòng tránh giả mạo header, log injection, rò rỉ dữ liệu và nhầm lẫn request ID với cơ chế xác thực.

## 2. Vì sao chỉ dựa vào IP hoặc thời gian là không đủ?

Giả sử một request đến từ máy khách `198.51.100.24`. Qua CDN và Nginx, các tầng có thể nhìn thấy địa chỉ peer khác nhau:

~~~text
Browser 198.51.100.24
    │
    ▼
CDN 203.0.113.10
    │   request A, B, C cùng xảy ra
    ▼
Edge Nginx 10.0.0.10
    │
    ▼
Gateway 10.0.0.20
    │
    ▼
Backend 10.0.0.30
~~~

Địa chỉ IP mà `$remote_addr` hiển thị **không nhất thiết** là IP gốc của người dùng: đó là địa chỉ của peer TCP mà Nginx nhìn thấy, trừ khi có cấu hình real IP từ proxy tin cậy. `X-Forwarded-For` giúp mang chuỗi địa chỉ qua các proxy nhưng tự nó không chứng minh các địa chỉ đó là thật.

Ngay cả khi xác định được IP gốc, hàng trăm request có thể chia sẻ cùng IP do NAT, CDN, gateway doanh nghiệp hoặc nhiều tab trình duyệt. Chỉ tra log theo timestamp và path dễ ghép nhầm.

Một mã request được truyền nhất quán giúp xây đường nối:

~~~text
edge.log      rid=7c9e...9d2  status=502  upstream=10.0.0.20:8080
gateway.log   rid=7c9e...9d2  status=502  upstream=10.0.0.30:9000
app.log       rid=7c9e...9d2  error=DB_CONNECT_TIMEOUT
~~~

Các giá trị rút gọn ở đây chỉ minh họa. Trong hệ thống thật, ID nên có định dạng thống nhất, đủ khó trùng ngẫu nhiên và không mang dữ liệu cá nhân.

## 3. Request ID, correlation ID, trace ID và span ID

| Khái niệm | Mục đích | Phạm vi điển hình |
|---|---|---|
| **Request ID** | Định danh một request tại một tầng hoặc xuyên suốt nhiều tầng theo quy ước | Log, header, truy vấn hỗ trợ |
| **Correlation ID** | Gắn các hoạt động liên quan vào cùng một luồng nghiệp vụ | Có thể rộng hơn một HTTP request, qua queue/job |
| **Trace ID** | Định danh toàn bộ distributed trace | Nhiều service và nhiều span |
| **Span ID** | Định danh một đơn vị công việc trong một trace | Một HTTP server span, client span, DB span... |
| **Parent span** | Nêu mối quan hệ cha/con giữa các span | Cấu trúc cây thời gian của trace |

Một request ID không mặc nhiên là trace ID. Ví dụ hệ thống có thể dùng:

~~~text
X-Request-ID: 7c9e1b4a2f594835a3bf38e6091599d2

trace_id:    4bf92f3577b34da6a3ce929d0e0e4736
span_id:     00f067aa0ba902b7
~~~

Cả request ID và trace ID trong ví dụ đều là chuỗi 32 ký tự hex, nhưng **cùng độ dài không có nghĩa cùng ngữ nghĩa**. Không đổi tên biến hoặc cắt chuỗi rồi coi đó là trace context hợp lệ.

### 3.1. Request ID do Nginx tạo

Nginx cung cấp biến `$request_id`: một định danh cho request, được tạo từ 16 byte ngẫu nhiên và biểu diễn thành 32 ký tự hex trong các bản Nginx hỗ trợ biến này.

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Giá trị `$request_id` thuộc request mà **Nginx hiện tại** đang xử lý. Nếu request đi qua edge rồi gateway, mỗi Nginx có thể có `$request_id` riêng cho request HTTP mà nó nhận. Vì vậy, nếu mỗi tầng đều viết:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

thì **mỗi tầng có thể thay mã**, làm mất liên kết xuyên tầng. Chỉ nên tạo ID mới tại những điểm được chỉ định trong kiến trúc; tầng còn lại cần truyền ID được tin cậy theo chính sách.

### 3.2. Request ID được client đưa vào

Nginx truy cập header yêu cầu nhận được qua biến dạng `$http_<ten_header>`. Ví dụ:

~~~text
Header: X-Request-ID
Biến:   $http_x_request_id
~~~

Dấu gạch nối trong tên header được biểu diễn bằng dấu gạch dưới trong tên biến. Giá trị này phản ánh dữ liệu mà request gửi đến Nginx; nếu client có thể chủ động đặt header, đó là **đầu vào không đáng tin**.

~~~nginx
proxy_set_header X-Request-ID $http_x_request_id;
~~~

Câu lệnh trên có thể tiện trong mạng nội bộ tin cậy, nhưng **không phải chính sách an toàn mặc định cho public edge**: kẻ ngoài có thể tự đặt cùng một ID, cố tình gây nhầm log hoặc thao túng dữ liệu theo dõi.

### 3.3. Correlation ID không phải bí mật xác thực

ID chỉ để đối chiếu log không phải token truy cập, khóa API, session cookie hay bằng chứng request do bên nào gửi. Dù ID khó đoán, không nên dùng việc biết ID để cấp quyền xem dữ liệu hoặc thực thi thao tác. Hệ thống hỗ trợ tra log cần xác thực và phân quyền độc lập.

## 4. Thiết kế quy tắc truyền mã qua các tầng

Một mô hình dễ kiểm soát:

~~~text
                     Internet — không tin header tự khai
                                  │
                                  ▼
                         EDGE (trust boundary)
                  tạo canonical X-Request-ID mới
                                  │
             ┌────────────────────┴──────────────────┐
             │                                      │
       Access log rid                        HTTP response
             │                              X-Request-ID: rid
             ▼
       GATEWAY nội bộ
       kiểm tra format + nguồn proxy được phép
       giữ nguyên rid; fallback khi thiếu/sai
             │
             ▼
       APPLICATION
       dùng rid trong structured log
       tạo span/trace context bằng tracer nếu cần
~~~

Tại **biên public**, chính sách đơn giản và an toàn là **ghi đè** `X-Request-ID` mà client gửi bằng giá trị do edge tạo. Nhờ vậy, log downstream dùng ID thống nhất mà không nhận ID tự chọn từ client.

Tại **gateway nội bộ**, chỉ nên giữ ID có định dạng mong đợi **và đến từ hop đã được tin cậy**. Nếu request đến từ nguồn không được phép, việc chuỗi ID trông hợp lệ không chứng minh gì. Áp dụng network ACL, bind interface nội bộ, mTLS hoặc cơ chế xác thực peer thích hợp.

| Tầng | Header đầu vào | Hành động khuyến nghị | Header chuyển tiếp |
|---|---|---|---|
| Client Internet | Có thể thiếu hoặc bị tự đặt | Không coi là trusted ID | Edge quyết định ID chính thức |
| Edge Nginx | `$http_x_request_id` không tin cậy | Sinh `$request_id` và ghi đè | `X-Request-ID: <edge-id>` |
| Gateway nội bộ | ID từ edge được tin cậy | Kiểm tra định dạng, fallback ID mới khi cần | Giữ nguyên ID hợp lệ |
| Backend | ID từ gateway | Đưa vào request context + log | Truyền sang service downstream khi cần |
| Async job / queue | Metadata của công việc | Truyền correlation context độc lập; có chính sách hết hạn | ID gắn công việc hoặc giao dịch |

**Không có tiêu chuẩn bắt buộc mọi tổ chức dùng tên `X-Request-ID`.** Một số nền tảng dùng `X-Correlation-ID`, `Request-Id` hoặc trường tùy chỉnh. Điều quan trọng là thống nhất quy ước và không tạo hai nguồn sự thật cho cùng một request.

## 5. Cấu hình edge: tạo request ID và đưa vào response

Giả sử edge nhận request HTTP trên `8080` trong lab, chuyển đến gateway nội bộ trên `127.0.0.1:8081`.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    log_format edge_access
        'rid=$request_id '
        'client=$remote_addr host=$host '
        'status=$status upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'rt=$request_time urt=$upstream_response_time '
        '"$request"';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/edge-access.log edge_access;

        location / {
            proxy_pass http://127.0.0.1:8081;

            proxy_set_header Host gateway.internal.test;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            # Không cho ID từ response upstream tạo trùng header.
            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

**Giải thích:**

- `proxy_set_header X-Request-ID $request_id;` đặt ID mới ở request đi tới gateway, dù client đã gửi giá trị gì.
- `add_header X-Request-ID $request_id always;` đưa cùng ID vào response, kể cả nhiều response 4xx/5xx được xử lý trong location này.
- `proxy_hide_header X-Request-ID;` loại header ID do upstream trả về ở response để tránh lặp với header do edge chủ động thêm.
- `log_format` ghi ID và thông tin upstream để đối chiếu với gateway/backend. Chỉ dùng những trường log thực sự cần thiết.

Đây là một **mẫu cấu hình độc lập** để giải thích edge. Nếu hệ thống đang có `http`/`server`, chèn các chỉ thị vào đúng context, không tạo khối `http` lồng nhau.

**Chú ý phạm vi:** `add_header` trong ví dụ nằm trong `location /`. Nếu Nginx có location khác, error page hoặc đường xử lý không đi qua location đó, header response có thể không được thêm như kỳ vọng. Để đảm bảo chính sách bao phủ toàn service, cần rà soát mọi server/location liên quan và quy tắc kế thừa `add_header`.

**TLS:** Bản lab minh họa HTTP trực tiếp. Production cần HTTPS đúng hostname/chứng chỉ và chính sách trust cho CDN/load balancer. Nếu TLS kết thúc ở edge phía trước, `$scheme` của Nginx này có thể không phải scheme mà client nhìn thấy.

## 6. Gateway: tiếp nhận và giữ ID từ proxy tin cậy

Gateway nhận request từ edge. Dùng `map` để phân biệt ID có hình thức đúng (32 ký tự hex) với ID thiếu hoặc sai.

~~~nginx
# Đặt trong http; map không tự chứng minh nguồn request là đáng tin.
map $http_x_request_id $correlation_id {
    default $request_id;
    ~^[0-9a-fA-F]{32}$ $http_x_request_id;
}

server {
    listen 127.0.0.1:8081;
    server_name gateway.internal.test;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host backend.internal.test;
        proxy_set_header X-Request-ID $correlation_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

- `map` nhận ID hợp định dạng từ header nếu xuất hiện; nếu không, dùng `$request_id` của gateway.
- Với yêu cầu đi qua edge mẫu, ID do edge phát sinh sẽ được giữ nguyên.
- `listen 127.0.0.1:8081;` trong lab hạn chế listener này nhận kết nối từ interface mạng bên ngoài. Trong kiến trúc nhiều máy, thay bằng địa chỉ nội bộ thực và firewall/ACL/mTLS phù hợp.
- Giới hạn 32 ký tự hex là **quy ước của bài thực hành**, không phải quy tắc bắt buộc cho mọi `X-Request-ID`.

**Một regex định dạng không xác minh provenance.** Attacker vẫn có thể tự tạo 32 ký tự hex. Nếu gateway bị expose trực tiếp, attacker có thể đưa ID giả mạo nhưng trông hợp lệ. Cần giới hạn người có quyền gọi gateway. Với hệ thống gồm nhiều vùng tin cậy, cân nhắc thêm cơ chế xác thực giữa các proxy và chính sách tạo ID mới tại điểm vào mỗi vùng.

Để log ID được dùng khi chuyển tiếp, dùng `$correlation_id` thay vì `$request_id` đơn lẻ:

~~~nginx
log_format gateway_access
    'rid=$correlation_id '
    'raw_id="$http_x_request_id" '
    'status=$status upstream=$upstream_addr rt=$request_time';
~~~

Trường `raw_id` chỉ nên có trong môi trường debug được bảo vệ hoặc khi input đã được hạn chế; log toàn bộ header tùy ý do client gửi có thể tăng dung lượng, chứa dữ liệu nhạy cảm hoặc gây nhầm lẫn khi phân tích. Thông thường chỉ cần `rid=$correlation_id` trong access log production.

### 6.1. Không ghi đè ID ở mọi hop

Cấu hình có vấn đề:

~~~nginx
# Ở gateway: ghi đè ID mà edge đã tạo.
proxy_set_header X-Request-ID $request_id;
~~~

Kết quả:

~~~text
Edge rid = 0a0a0a...     →   Gateway rid = b1b1b1...
                               → Backend rid = b1b1b1...
~~~

Khi đó tìm theo edge ID có thể không thấy request tương ứng trong backend log. Nếu gateway có nhu cầu định danh request riêng cho nội bộ, nên ghi nó vào một trường khác, chẳng hạn `gateway_local_id=$request_id`, trong khi vẫn truyền `X-Request-ID: $correlation_id` cho chuỗi end-to-end.

## 7. Lab ba tầng chạy trên cùng một Nginx

Để kiểm chứng bằng `curl` mà không cần triển khai nhiều máy, có thể mô phỏng ba hop với ba listener khác nhau của **một** tiến trình Nginx: edge `8080`, gateway `127.0.0.1:8081` và backend `127.0.0.1:9000`. Mỗi HTTP request vào từng listener là một lượt xử lý riêng; cấu hình này giúp quan sát ID được tái tạo hoặc truyền tiếp.

Đây là **tệp Nginx độc lập** cho phòng lab; không ghép toàn bộ vào `nginx.conf` hiện có.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    map $http_x_request_id $correlation_id {
        default $request_id;
        ~^[0-9a-fA-F]{32}$ $http_x_request_id;
    }

    log_format edge_lab 'layer=edge rid=$request_id '
                        'status=$status upstream=$upstream_addr '
                        'rt=$request_time';
    log_format gateway_lab 'layer=gateway rid=$correlation_id '
                           'local=$request_id status=$status '
                           'upstream=$upstream_addr';

    # Edge: từ client; tạo canonical ID mới.
    server {
        listen 8080;
        server_name api.example.test;
        access_log /var/log/nginx/edge-lab.log edge_lab;

        location / {
            proxy_pass http://127.0.0.1:8081;

            proxy_set_header Host gateway.internal.test;
            proxy_set_header X-Request-ID $request_id;

            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;
        }
    }

    # Gateway: nhận ID từ edge, fallback khi cần.
    server {
        listen 127.0.0.1:8081;
        server_name gateway.internal.test;
        access_log /var/log/nginx/gateway-lab.log gateway_lab;

        location / {
            proxy_pass http://127.0.0.1:9000;

            proxy_set_header Host backend.internal.test;
            proxy_set_header X-Request-ID $correlation_id;
        }
    }

    # Backend mô phỏng: phản hồi lại ID thực nhận.
    server {
        listen 127.0.0.1:9000;
        server_name backend.internal.test;

        location / {
            return 200 "backend received id=$http_x_request_id\n";
        }
    }
}
~~~

**Cách đọc:** request đầu tiên ở edge sinh ra `$request_id` riêng; gateway đọc nó qua `$http_x_request_id` và truyền tiếp bằng `$correlation_id`; backend mô phỏng echo giá trị header được nhận. Backend `return 200` ở đây không mô phỏng logic kinh doanh, nhưng đủ để thử propagation.

**Chuẩn bị:** xác nhận các cổng 8080, 8081, 9000 trống, log directory tồn tại và Nginx có quyền ghi log. Nếu đang có service production, dùng namespace/container/máy staging riêng. Không ghi đè cấu hình Nginx đang phục vụ production chỉ để chạy lab.

### 7.1. Test cấu hình và gửi request

~~~bash
nginx -t -c /path/to/lab-nginx.conf
~~~

Nếu tệp lab nằm ngoài đường dẫn mặc định, có thể cần thiết lập prefix `-p` tương ứng, quyền ghi log và các đường dẫn đang sử dụng. Sau khi khởi chạy lab qua quy trình phù hợp, thử:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/orders?id=7
~~~

Response dự kiến có dạng:

~~~http
HTTP/1.1 200 OK
X-Request-ID: 7c9e1b4a2f594835a3bf38e6091599d2

backend received id=7c9e1b4a2f594835a3bf38e6091599d2
~~~

ID là **ví dụ**; mỗi request thực tế sẽ có giá trị khác. So sánh header `X-Request-ID` trong response với ID mà backend echo. Hai giá trị cần khớp.

Tiếp theo thử client gửi ID do mình tự chọn:

~~~bash
curl -i -H 'Host: api.example.test' \
  -H 'X-Request-ID: 11111111111111111111111111111111' \
  http://127.0.0.1:8080/orders
~~~

Edge vẫn sinh ID mới, không dùng giá trị `1111...` trong request client. Nhờ vậy, việc ghi log và truyền qua gateway không phụ thuộc vào một ID do client tự khai.

Nếu gọi thẳng gateway trong lab:

~~~bash
curl -i -H 'Host: gateway.internal.test' \
  -H 'X-Request-ID: 22222222222222222222222222222222' \
  http://127.0.0.1:8081/orders
~~~

Gateway giữ ID đúng định dạng. Điều này **cố ý minh họa giới hạn của regex**, không phải khuyến nghị expose gateway trực tiếp; listener loopback chỉ truy cập từ chính host. Trong hệ thống thật phải kiểm soát nguồn kết nối.

### 7.2. Đọc log của hai tầng

Ví dụ về hai dòng có thể tương ứng:

~~~text
layer=edge rid=7c9e1b4a2f594835a3bf38e6091599d2 status=200 ...
layer=gateway rid=7c9e1b4a2f594835a3bf38e6091599d2 local=6b... status=200 ...
~~~

`local` trên gateway có thể khác `rid` vì gateway cũng có request riêng. Khi tra cứu sự cố, dùng **rid end-to-end** để nối log và dùng local ID/connection ID nếu cần đào sâu hành vi từng Nginx.

## 8. W3C Trace Context: traceparent và tracestate

Request ID mang lại khả năng tìm log theo mã, nhưng không cung cấp sẵn **thời gian từng chặng** hoặc quan hệ giữa các span. Distributed tracing bổ sung thông tin đó.

Ví dụ header W3C `traceparent`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Các phần:

~~~text
00 - 4bf92f3577b34da6a3ce929d0e0e4736 - 00f067aa0ba902b7 - 01
│            │                            │                │
version      trace-id (16 byte)           parent-id        trace-flags
             32 hex ký tự                 8 byte/16 hex    1 byte/2 hex
~~~

- `trace-id` chung cho các span thuộc cùng một trace.
- `parent-id` xác định span được bên gửi request dùng làm ngữ cảnh cha.
- `trace-flags` chứa cờ, thường trong đó có bit sampled.
- `tracestate` (nếu có) mang trạng thái/vendor metadata liên quan đến trace context.
- `baggage` là cơ chế riêng để chuyển thông tin ngữ cảnh dạng key/value; không nên mặc định cho phép mang PII hoặc bí mật xuyên service.

Ví dụ `traceparent` trên có định dạng hợp lệ cho version 00; một implementation đúng phải kiểm tra cấu trúc, độ dài, ký tự hex, các giá trị ID bị cấm (như toàn số 0 ở các trường ID yêu cầu khác 0) và quy tắc theo phiên bản.

### 8.1. Một trace đi qua nhiều span

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

[HTTP server edge / gateway]  span A
       │
       └── [HTTP client đến app] span B
               │
               ├── [HTTP server app] span C
               │       └── [DB query] span D
               │
               └── [gọi service khác] span E
~~~

Trong hệ thống có instrumentation, các span có ID riêng nhưng **chia sẻ trace-id**; mối quan hệ cha/con được tạo qua trace context. Header `traceparent` truyền một ngữ cảnh cho hop tiếp theo; tracer phải xử lý việc nhận context, tạo span phù hợp và đưa context mới vào outbound request khi tạo span client.

**Không đồng nhất request ID với trace ID; không lấy 16 ký tự đầu của `$request_id` để tự tạo span ID.** Đúng hơn là sử dụng tracer/instrumentation hoặc một module đã được kiểm chứng, ví dụ theo chuẩn OpenTelemetry, để tạo trace context đúng chuẩn.

### 8.2. Nginx truyền traceparent thế nào?

Nginx HTTP proxy thông thường chuyển tiếp nhiều header nhận từ client sang upstream, trừ các header bị thay đổi/loại bỏ bởi chính sách và cấu hình. Vì vậy trace context từ client có thể được chuyển **ngay cả khi không viết `proxy_set_header traceparent`**. Điều này là lý do cần chính sách trust rõ ràng ở biên.

Nếu đang ở một hop **nội bộ được phép truyền context**, có thể cấu hình tường minh:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header traceparent $http_traceparent;
    proxy_set_header tracestate $http_tracestate;
}
~~~

Đây chỉ là ví dụ **truyền nguyên header hiện có**, không có bước kiểm tra W3C đầy đủ, không sinh span mới và không cung cấp tracing tự động. Khi biến rỗng, Nginx không gửi trường header tương ứng theo cơ chế `proxy_set_header`. Trong production cần xác định ứng dụng/tracer nào chịu trách nhiệm validate, nhận và phát context.

Một proxy thuần forwarding mà **không tạo span mới** có thể giữ context để downstream tiếp tục trace. Nếu proxy được instrument và tạo span HTTP của chính nó, instrumentation phải xây quan hệ span và cập nhật outbound context đúng cách; không chỉ copy nguyên `traceparent` bất kể tình huống.

### 8.3. Chính sách ở biên public

Khi client Internet gửi `traceparent`, có hai chiến lược thường gặp:

1. **Không nhận trace context từ bên ngoài:** loại các trace header không tin cậy tại edge, bắt đầu trace mới trong ứng dụng/tracing gateway nội bộ.
2. **Chấp nhận external context theo chính sách:** validate định dạng, giới hạn độ dài, ngăn misuse/PII, kiểm soát sampling và ranh giới trust; tracer có thể tiếp tục trace hoặc tạo trace mới theo quyết định tổ chức.

Nếu muốn loại bỏ context ở public edge để không truyền thẳng vào nội bộ:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header traceparent "";
    proxy_set_header tracestate "";
    proxy_set_header baggage "";
}
~~~

Giá trị rỗng trong `proxy_set_header` làm Nginx bỏ header khỏi request upstream. **Đừng áp dụng cấu hình này một cách máy móc** nếu tổ chức thực sự cần end-to-end tracing xuyên ranh giới và đã có chính sách xác minh context phù hợp.

Nginx Open Source thuần chỉ với vài dòng `map`/`proxy_set_header` không phải một bộ xử lý W3C Trace Context đầy đủ. Việc validate, quản lý sampling, tạo span và export tới hệ thống tracing nên do instrumentation đáng tin cậy đảm nhiệm.

### 8.4. Không để trace flags quyết định bảo mật

Bit sampled trong `traceparent` không phải xác thực, không cấp quyền truy cập và không đảm bảo trace được thu thập thực sự. Client có thể tự khai các giá trị trace. Nếu để client bên ngoài tự quyết định mọi chính sách sampling, attacker có thể gây tăng tải telemetry hoặc làm méo dữ liệu quan sát. Bộ thu thập và tracer cần có giới hạn lưu lượng, sampling policy và xử lý input phù hợp.

## 9. Structured logging và liên kết với trace

### 9.1. Những trường nên có trong log

Ở mỗi tầng, một bản ghi có cấu trúc thường chứa:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| `timestamp` | ISO 8601 có timezone | Đối chiếu thời gian |
| `service` | `api-gateway` | Phân biệt service |
| `request_id` | `7c9e...99d2` | Kết nối log end-to-end |
| `trace_id` | `4bf92...e4736` | Tìm distributed trace |
| `span_id` | `00f...b7` | Xác định công việc trong trace |
| `method`, `path` | `GET /orders` | Bối cảnh request |
| `status` | `502` | Kết quả HTTP |
| `upstream_addr` | `10.0.0.30:9000` | Xác định backend |
| `duration_ms` | `158.2` | Quan sát độ trễ |
| `error_code` | `DB_TIMEOUT` | Nhóm lỗi |

Đối với request đến ứng dụng, middleware có thể đọc `X-Request-ID` từ gateway đáng tin cậy rồi đặt vào request-scoped context. Mỗi log của việc xử lý request dùng ID trong context đó; khi gọi service khác, chuyển ID theo chính sách.

Với tracing, middleware/tracer đặt `trace_id`, `span_id` vào context log. **Không tự phân tích `traceparent` rồi lấy parent-id làm span hiện tại** nếu đã có tracer: parent-id là định danh của ngữ cảnh cha được nhận, còn span server hiện tại cần được tạo riêng.

### 9.2. Kết nối access log Nginx và application log

Access log Nginx:

~~~text
service=edge rid=7c9e1b4a2f594835a3bf38e6091599d2 status=502 urt=0.158
~~~

Log gateway:

~~~text
service=gateway rid=7c9e1b4a2f594835a3bf38e6091599d2 upstream=10.0.0.30:9000 status=502
~~~

Log ứng dụng:

~~~json
{"service":"orders-api","request_id":"7c9e1b4a2f594835a3bf38e6091599d2","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","level":"error","event":"db_connection_timeout"}
~~~

Dữ liệu ở trên chỉ là ví dụ. Khi được phép tra cứu, tìm chính xác `request_id` trong hệ thống log tập trung, rồi dùng `trace_id` để xem span nào tốn thời gian hoặc lỗi. Nếu request không tới app (ví dụ lỗi TLS giữa gateway và backend), có thể chỉ thấy log edge/gateway; điều đó cũng là thông tin hữu ích.

### 9.3. Những giới hạn của access log

- `$request_time` là thời gian Nginx xử lý request theo định nghĩa của module, không phải thời gian xử lý riêng ở app.
- `$upstream_response_time` phản ánh thời gian liên quan upstream, có thể chứa nhiều giá trị khi retry; không đồng nghĩa tổng thời gian request.
- `$request_id` ở gateway là ID cục bộ gateway nếu không dùng biến correlation đã giữ từ edge.
- `error_log` chuẩn không tự động gắn cùng `X-Request-ID` vào mọi dòng lỗi; cần kết hợp access log, thông tin connection/request hoặc tracing để đối chiếu.
- Nếu một request bị retry tới nhiều upstream, nhiều lần thử có thể dùng **cùng request ID** nhưng liên quan nhiều lần kết nối. Tracing nên thể hiện điều này bằng span/attribute phù hợp, không nhất thiết bằng cách tạo request ID mới.

## 10. Mối liên hệ với IP gốc và các forwarded header khác

Mặc dù đề bài tập trung vào mã yêu cầu và mã truy vết, hệ thống cần phân biệt chúng với header mạng:

| Header | Mục đích | Cảnh báo |
|---|---|---|
| `X-Request-ID` | Tương quan log request | Không phải chuẩn xác thực; client có thể tự gửi |
| `traceparent` | Truyền W3C trace context | Phải validate/trust, không tương đương request ID |
| `tracestate` | Trạng thái bổ sung của tracing | Có thể mang metadata vendor; phải giới hạn |
| `baggage` | Truyền key/value qua nhiều service | Rủi ro PII, kích thước và cardinality |
| `X-Forwarded-For` | Chuỗi địa chỉ IP qua proxy | Chỉ tin các hop được xác định |
| `X-Real-IP` | Thường là IP client được proxy đặt | Không tự xác thực nguồn |
| `X-Forwarded-Proto` | Scheme gốc theo proxy | Có thể bị giả mạo nếu không qua proxy tin cậy |
| `X-Forwarded-Host` | Host công khai theo proxy | Cần validate để tránh host injection |
| `Forwarded` | Header chuẩn hóa về proxy information | Không có nghĩa các giá trị tự đáng tin |

Ví dụ:

~~~nginx
proxy_set_header X-Request-ID $request_id;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
~~~

Dù xuất hiện trong cùng một cấu hình, các header giải quyết các câu hỏi khác nhau. Không dùng request ID để suy ra client IP, cũng không lấy client IP làm request ID.

Nếu cần xác định IP gốc qua CDN/LB, phải cấu hình module real IP hoặc cơ chế tương đương theo **danh sách địa chỉ proxy được tin cậy**, ví dụ các chỉ thị `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` theo topology. Không dùng `real_ip_header X-Forwarded-For` từ Internet một cách vô điều kiện: khi đó client có thể giả mạo IP để vượt rate limit hoặc sai log.

## 11. Kế thừa header, định tuyến và các lỗi dễ bỏ sót

### 11.1. proxy_set_header kế thừa theo nhóm

Trong Nginx, `proxy_set_header` ở cấp cha chỉ được kế thừa nếu cấp hiện tại **không khai báo một chỉ thị `proxy_set_header` nào**. Ví dụ:

~~~nginx
http {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header Host $host;

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Bởi `location /api/` có `proxy_set_header X-Forwarded-Proto`, hai giá trị cấp `http` không được kế thừa như bạn có thể tưởng. Nếu muốn giữ request ID và Host, cần khai báo lại hoặc tổ chức file cấu hình dùng chung đúng ngữ cảnh:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header Host $host;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Điều này có thể gây một lỗi khó nhận ra: thêm một header tracing vào location để điều tra, nhưng vô tình làm mất header Host hoặc X-Request-ID từ cấp cha.

### 11.2. Những location khác nhau có thể mất ID

`/api/`, `/ws/`, `/grpc/` và các route tệp tĩnh có thể sử dụng những module hoặc location khác nhau. Nếu chỉ thêm `X-Request-ID` ở `location /api/`, request tới `/ws/` sẽ không tự nhận cùng chính sách đó.

Khi triển khai, rà soát các `server`/`location` và cả đường đi error page/internal redirect. Với gRPC, có các chỉ thị riêng của module như `grpc_set_header`; không nên sao chép `proxy_set_header` vào mọi giao thức mà không kiểm tra module.

### 11.3. WebSocket và gRPC

WebSocket bắt đầu bằng HTTP handshake nên ID có thể được đưa vào request handshake; về sau một kết nối có thể mang rất nhiều message. Một ID gắn handshake **không tương đương ID của từng message**. Nếu ứng dụng muốn trace từng message, cần cơ chế ở tầng message/tracing phù hợp.

gRPC mang metadata và trace context theo HTTP/2. Có thể truyền correlation ID qua metadata/header theo quy ước service, đồng thời dùng interceptor/instrumentation để quản lý W3C trace context. Một gRPC stream dài có nhiều sự kiện; không nên giả định mỗi bản ghi dữ liệu trong stream là một HTTP request riêng.

### 11.4. Cache và rate limit

Request ID thường khác nhau mỗi request nên **không nên đưa vào cache key của nội dung công khai** một cách mặc định. Nếu thêm `$request_id` vào `proxy_cache_key`, tỷ lệ cache hit có thể gần như biến mất.

Đối với rate limit, ID ngẫu nhiên của từng request cũng là **khóa không phù hợp** nếu mục tiêu là giới hạn theo IP, tenant hoặc API key, vì mỗi request sẽ vào một bucket khác. Hãy dùng định danh khách hàng/địa chỉ được xác thực theo chính sách và bảo đảm forwarded IP tin cậy.

Khi backend trả `Vary` hoặc dữ liệu theo Host, Authorization/cookie, việc truyền ID không tự thay đổi chính sách cache. Cần xử lý phân vùng và quyền truy cập độc lập.

## 12. Quy trình điều tra lỗi qua nhiều tầng

Giả sử trình duyệt nhận `502` và header:

~~~http
X-Request-ID: 7c9e1b4a2f594835a3bf38e6091599d2
~~~

Một quy trình hợp lý:

1. **Ghi nhận ID** cùng thời điểm có timezone, hostname, path và status; không yêu cầu người dùng gửi token hoặc thông tin nhạy cảm trong URL.
2. **Tìm access log ở edge** theo ID. Xem `status`, `upstream_addr`, `upstream_status`, `$request_time`, `$upstream_response_time`.
3. **Tìm gateway log** theo **cùng ID đã truyền**. Nếu không thấy, xem lỗi xảy ra trước gateway, header bị thay, mất log hoặc request đi tới replica khác.
4. **Tìm app log** theo ID. Nếu có trace ID, mở distributed trace để xác định span và dependency bị lỗi.
5. **Đối chiếu nhiều lần thử upstream** hoặc retry, đặc biệt khi có balancing giữa các backend.
6. **Kiểm tra ranh giới tin cậy** nếu ID đổi hoặc xuất hiện bất thường: edge có thực ghi đè ID client không? Gateway có bị gọi trực tiếp không? Một location có làm mất cấu hình `proxy_set_header` cấp cha không?
7. **Thử lại trong staging** với curl, quan sát cả response header, backend echo và log; chỉ thay đổi cấu hình sau khi xác định nguyên nhân.

Bảng tra nhanh:

| Hiện tượng | Khả năng | Cách kiểm tra |
|---|---|---|
| Edge và gateway có hai ID khác nhau | Gateway đã tự ghi `$request_id` | Dùng biến correlation ID từ header đã được tin cậy |
| Có ID ở client nhưng không thấy trong access log | ID response khác ID log, location khác, pipeline log thiếu | So sánh `add_header`/`log_format`/`proxy_hide_header` |
| Client gửi ID rồi thấy chính ID đó tại backend | Edge đang truyền raw `$http_x_request_id` | Đánh giá chính sách trust, ghi đè ở public edge |
| ID đầu vào hợp format nhưng giả | Gateway expose trực tiếp hoặc không xác minh peer | Bind nội bộ, ACL/mTLS hoặc chính sách auth tương ứng |
| Trace trên các service bị đứt | Không truyền/không trích xuất trace context | Kiểm tra tracer, instrumentation, `traceparent` và policy |
| Trace có parent-child sai | Copy traceparent mặc dù proxy tạo span mới | Để instrumentation tạo và inject context |
| Log chứa ID rất dài hoặc lạ | Header raw không được kiểm tra | Giới hạn độ dài/ký tự, loại input không hợp lệ |
| Nginx test thành công nhưng backend thiếu ID | Header ở location bị bỏ qua/kế thừa sai | `nginx -T`, backend echo và request thực |
| 502 mà app không có log | Lỗi trước khi request đến app | Xem gateway error log, kết nối, DNS, TLS/SNI |
| Cache hit ratio giảm sau thêm tracing | ID bị đưa vào `proxy_cache_key` | Loại ID khỏi cache key, kiểm tra policy cache |

## 13. Bảo mật, quyền riêng tư và vận hành

**Nguyên tắc 1 — Tách tracing khỏi xác thực.** Request ID/trace ID dùng để quan sát, không chứng minh quyền truy cập. Hệ thống hỗ trợ phải kiểm tra người tra cứu log có quyền xem dữ liệu tương ứng.

**Nguyên tắc 2 — Không tin header từ Internet theo mặc định.** Public edge nên ghi đè correlation ID nếu tổ chức không có chính sách trust external ID. Với W3C trace context, quyết định riêng việc reject/continue, validate và sampling.

**Nguyên tắc 3 — Giới hạn header.** Áp dụng giới hạn kích thước, định dạng, số lượng/cấu trúc baggage/tracestate và chính sách dữ liệu nhạy cảm. Đừng truyền cookie, bearer token hoặc PII vào trace ID hay baggage.

**Nguyên tắc 4 — Theo dõi overhead.** Tạo và truyền một ID ngắn thường nhẹ, nhưng xuất toàn bộ log/trace cho mỗi request có thể tốn dung lượng, mạng và chi phí. Dùng sampling và retention theo mục đích; vẫn giữ các chỉ số lỗi/độ trễ cần thiết.

**Nguyên tắc 5 — Bảo vệ log và đầu ra cấu hình.** `nginx -T` có thể in các giá trị cấu hình nhạy cảm. Access log chứa path/query và header có thể chứa PII. Hạn chế quyền truy cập, áp dụng chính sách xóa/ẩn dữ liệu và không chia sẻ dump tùy tiện.

**Nguyên tắc 6 — ID xuyên asynchronous boundary cần thiết kế riêng.** Khi request đẩy thông điệp vào queue và worker xử lý về sau, không còn một chuỗi HTTP proxy liên tục. Hãy truyền correlation/tracing metadata qua message headers hoặc payload metadata đáng tin cậy và tránh dùng ID này làm bằng chứng auth.

## 14. Bài tập và đáp án gợi ý

### Bài 1 — Vì sao hai tầng không nối log được?

Edge dùng:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Gateway cũng dùng:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

**Câu hỏi:** Vì sao ID ở log backend khác edge, dù hai lệnh đều hợp lệ?

**Gợi ý:** Mỗi Nginx có request riêng, `$request_id` được tạo ở từng nơi. Gateway phải lấy ID đáng tin cậy từ edge, ví dụ qua `$http_x_request_id` sau kiểm tra nguồn/định dạng, thay vì tạo mã mới cho header end-to-end.

### Bài 2 — Client gửi ID giả

Request:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
X-Request-ID: attacker-chosen
~~~

**Câu hỏi:** Ở public edge, nên truyền hay ghi đè header này?

**Gợi ý:** Với chính sách ID nội bộ, edge ghi đè bằng `$request_id`. Không nên cho client tự định nghĩa ID sẽ dùng để truy log hệ thống nếu chưa có cơ chế trust và validation.

### Bài 3 — Nhận dạng traceparent

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

**Yêu cầu:** xác định version, trace-id, parent-id và trace-flags. Request ID có phải trace ID này không?

**Gợi ý:** Version `00`, trace-id `4bf92f3577b34da6a3ce929d0e0e4736`, parent-id `00f067aa0ba902b7`, flags `01`. Request ID là trường độc lập, trừ khi hệ thống đã thiết kế một mapping rõ ràng và đúng ngữ nghĩa.

### Bài 4 — Kế thừa proxy_set_header

Ở cấp `http`:

~~~nginx
proxy_set_header X-Request-ID $request_id;
proxy_set_header Host $host;
~~~

Trong `location /api/`:

~~~nginx
proxy_pass http://backend;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

**Câu hỏi:** X-Request-ID và Host cấp cha có còn tự áp dụng trong location này không?

**Gợi ý:** Không theo quy tắc kế thừa nhóm `proxy_set_header`. Phải khai báo lại các header cần thiết hoặc include cấu hình chung trong đúng location.

### Bài 5 — Chọn cache key

Nhóm vận hành đề nghị thêm `$request_id` vào cache key vì “mỗi request đều phải truy vết được”.

**Câu hỏi:** Lựa chọn này gây gì?

**Gợi ý:** Cache key trở thành gần như duy nhất mỗi request, làm cache hit giảm mạnh. Correlation ID nên xuất hiện trong log/tracing, không phải mặc định là thành phần cache key.

### Bài 6 — Tìm chặng gây lỗi 502

Edge log có `rid=A` và status 502, gateway log có `rid=A` và upstream timeout, backend app không thấy request với `rid=A`.

**Yêu cầu:** đưa ra hai giả thuyết và phép kiểm tra.

**Gợi ý:** Gateway không kết nối được backend hoặc backend chưa xử lý đủ để log; cũng có thể log backend ở replica khác hoặc bị mất. Xem `upstream_addr`, network/TLS/SNI, error log, backend replica và tracing. Chưa có dữ liệu thì không khẳng định lỗi do app.

### Bài 7 — Chọn trust boundary cho trace context

Ứng dụng muốn nhận `traceparent` từ client Internet, trong khi hệ thống chưa có validation hoặc rate limit telemetry.

**Câu hỏi:** Có nên chuyển nguyên header vào mọi service không?

**Gợi ý:** Không mặc định. Cần quyết định accept/reject theo chính sách, validate định dạng, giới hạn baggage/tracestate, kiểm soát sampling và dùng instrumentation thích hợp. Có thể bắt đầu trace mới tại biên tin cậy thay vì tiếp tục context ngoài.

## 15. Tổng kết

1. **Request ID** giúp tìm và nối log của cùng một request; **trace ID/span ID** giúp thấy cấu trúc và thời gian các tác vụ trong distributed trace. Chúng không tự động tương đương.
2. **`$request_id` là ID cục bộ của Nginx đang xử lý request.** Nếu mọi hop đều tạo mới và thay header, chuỗi correlation sẽ bị đứt.
3. **`$http_x_request_id` là đầu vào header**, có thể do client tự đặt. Public edge nên có chính sách ghi đè hoặc xác thực; gateway chỉ nên tin nguồn proxy được phép.
4. **`proxy_set_header X-Request-ID ...`** quyết định ID đi tới upstream; **`add_header`** quyết định ID trả về client; **`log_format`** quyết định ID hiển thị trong access log. Phải thống nhất cả ba.
5. **W3C `traceparent` và `tracestate`** cần validation và instrumentation đúng. Sao chép header không tự tạo span hay đảm bảo distributed tracing hoạt động.
6. **Truy vết không thay thế bảo mật.** Không dùng ID để cấp quyền, không tin forwarded headers từ hop không xác thực và không đưa dữ liệu nhạy cảm vào log/baggage.
7. **Kiểm tra xuyên tầng:** gửi request thử, quan sát response ID, đối chiếu gateway/backend echo, đọc access log và dùng trace ID để tìm lỗi khi đã có tracing.

Với một đường đi request dài qua CDN, Nginx edge, gateway và ứng dụng, **mã được tạo ở đúng trust boundary, truyền nhất quán và ghi vào log** là nền tảng để chẩn đoán 404/502/504, timeout, cache, WebSocket/gRPC và các lỗi khó tái hiện. Mọi cấu hình minh họa cần được kiểm tra bằng `nginx -t`, đối chiếu bằng `nginx -T` và thử trong môi trường phù hợp trước khi triển khai chính thức.
