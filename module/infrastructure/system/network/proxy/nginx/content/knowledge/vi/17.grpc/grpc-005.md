# Truyền metadata, danh tính client và mã truy vết

## 1. Vì sao cần truyền metadata qua Nginx khi proxy gRPC?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Với gRPC, payload nghiệp vụ được truyền dưới dạng message trên HTTP/2, còn nhiều thông tin điều khiển và ngữ cảnh của một RPC được trao đổi qua **metadata**.

Metadata có thể mang:

- Thông tin xác thực như bearer token.
- Địa chỉ client theo góc nhìn của proxy.
- Request ID để liên kết log giữa Nginx và backend.
- Trace context như **traceparent** và **tracestate**.
- Thông tin tenant, phiên bản client hoặc ngữ cảnh ứng dụng đã được xác thực.
- Metadata phản hồi và trailers mô tả kết quả RPC.

Khi Nginx đứng giữa client và dịch vụ gRPC, cần xác định metadata nào được chuyển tiếp, metadata nào cần chuẩn hóa hoặc ghi đè, và metadata nào phải được loại bỏ. Truyền sai danh tính client có thể làm sai audit log hoặc chính sách truy cập; truyền sai trace context có thể làm đứt distributed trace; chuyển token hoặc thông tin nhạy cảm vào log có thể tạo rủi ro bảo mật.

Kiến trúc minh họa:

~~~text
gRPC client
    |
    | HTTP/2 + gRPC metadata
    v
Nginx :443
    |
    | HTTP/2 + metadata đã được chọn/chỉnh sửa
    v
gRPC upstream pool
    |
    +----> service-a:50051
    |
    +----> service-b:50051
~~~

Nginx có thể thêm, thay thế hoặc bỏ các header gửi tới upstream bằng **grpc_set_header**. Với gRPC, các header ứng dụng này được runtime phía server nhìn thấy như metadata. Nginx cũng có thể ghi log một số biến của HTTP request và upstream để hỗ trợ đối chiếu.

**Phân biệt ba loại định danh:**

1. **Danh tính kết nối:** địa chỉ IP/port của peer kết nối tới Nginx hoặc chứng thư client TLS.
2. **Danh tính ứng dụng:** user, service account, tenant hoặc client được xác thực bằng token/chứng thư/chính sách ứng dụng.
3. **Danh tính truy vết:** request ID, trace ID và span/parent ID dùng liên kết hoạt động qua nhiều dịch vụ.

Ba loại này có thể liên hệ với nhau trong log, nhưng **không thể thay thế lẫn nhau**. Địa chỉ IP không chứng minh người dùng là ai; request ID không phải token xác thực; traceparent không phải bằng chứng danh tính.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích gRPC metadata được truyền trong HTTP/2 headers và trailers như thế nào.
- Cấu hình **grpc_set_header** để thêm, ghi đè hoặc bỏ metadata gửi tới upstream.
- Phân biệt header pseudo của HTTP/2 với custom metadata của gRPC.
- Chuẩn hóa client IP bằng Real IP module khi Nginx đứng sau load balancer đáng tin.
- Truyền Authorization, danh tính đã xác thực và thông tin mTLS mà không tin header do client tự khai.
- Tạo request ID và chuyển tiếp W3C Trace Context.
- Hiểu **traceparent**, **tracestate**, metadata dạng nhị phân **-bin** và giới hạn kích thước header.
- Cấu hình gRPC qua TLS/mTLS và xác minh chứng thư backend.
- Ghi log, kiểm tra metadata ở backend, chẩn đoán lỗi và thực hành bằng một gRPC service thử nghiệm.

## 2. gRPC metadata nằm ở đâu trong giao thức?

gRPC thông thường chạy trên HTTP/2. Một RPC được ánh xạ thành một HTTP/2 stream. Các thành phần chính:

| Thành phần | Vị trí trong HTTP/2/gRPC | Vai trò |
| --- | --- | --- |
| Request pseudo-headers | HTTP/2 HEADERS | Method, scheme, path, authority. |
| Initial metadata | HTTP/2 HEADERS | Authorization, trace context và metadata ứng dụng gửi đầu RPC. |
| Request messages | HTTP/2 DATA | Các gRPC message đã được serialize và đóng khung. |
| Response initial metadata | HTTP/2 HEADERS | Metadata ban đầu từ server về client. |
| Response messages | HTTP/2 DATA | Các gRPC message phản hồi. |
| Trailing metadata | HTTP/2 trailing HEADERS | Kết quả RPC như grpc-status, grpc-message và metadata cuối. |

Sơ đồ một unary RPC:

~~~mermaid
sequenceDiagram
    participant C as gRPC Client
    participant N as Nginx
    participant B as gRPC Backend
    C->>N: HTTP/2 HEADERS + initial metadata
    N->>B: HTTP/2 HEADERS + metadata đã cấu hình
    C->>N: DATA: gRPC request message
    N->>B: DATA: gRPC request message
    B-->>N: HEADERS: response initial metadata
    N-->>C: HEADERS: response initial metadata
    B-->>N: DATA: gRPC response message
    N-->>C: DATA: gRPC response message
    B-->>N: Trailers: grpc-status + trailing metadata
    N-->>C: Trailers
~~~

Với server streaming, client streaming và bidirectional streaming, một HTTP/2 stream có thể chứa nhiều gRPC message theo một hoặc hai chiều. Initial metadata thường xuất hiện ở đầu RPC; trailers kết thúc RPC.

### 2.1. HTTP status và gRPC status không giống nhau

Một phản hồi gRPC thành công thường có:

~~~text
HTTP/2 :status = 200
content-type: application/grpc
...
grpc-status: 0
~~~

Nếu ứng dụng gRPC trả lỗi, HTTP status vẫn có thể là **200**, còn mã kết quả RPC được thể hiện trong trailer:

~~~text
HTTP/2 :status = 200
content-type: application/grpc
...
grpc-status: 7
grpc-message: permission%20denied
~~~

Một số mã gRPC thường gặp:

| grpc-status | Tên | Ý nghĩa khái quát |
| ---: | --- | --- |
| 0 | OK | RPC thành công. |
| 1 | CANCELLED | RPC bị hủy. |
| 3 | INVALID_ARGUMENT | Đầu vào không hợp lệ. |
| 4 | DEADLINE_EXCEEDED | Hết deadline. |
| 5 | NOT_FOUND | Không tìm thấy tài nguyên. |
| 7 | PERMISSION_DENIED | Không đủ quyền. |
| 8 | RESOURCE_EXHAUSTED | Hết quota/tài nguyên hoặc bị giới hạn. |
| 13 | INTERNAL | Lỗi nội bộ. |
| 14 | UNAVAILABLE | Dịch vụ tạm thời không khả dụng. |
| 16 | UNAUTHENTICATED | Chưa xác thực hoặc thông tin xác thực không hợp lệ. |

Không suy luận **HTTP 200 = RPC thành công**. Nginx access log với **$status** có thể ghi 200 trong khi backend kết thúc RPC bằng **grpc-status** khác 0. Muốn biết kết quả nghiệp vụ, cần ghi nhận gRPC status ở ứng dụng/telemetry hoặc hệ thống hiểu gRPC trailers.

### 2.2. Metadata khác payload protobuf

Giả sử RPC gửi message:

~~~protobuf
message GetOrderRequest {
  string order_id = 1;
}
~~~

**order_id** thuộc payload protobuf. Những thông tin như authorization, traceparent hoặc x-request-id thường thuộc **metadata**.

Metadata không thay thế dữ liệu nghiệp vụ và không nên chứa toàn bộ đối tượng request. Hãy giữ payload trong schema protobuf, còn metadata dành cho ngữ cảnh của cuộc gọi.

## 3. Quy tắc đặt tên và giá trị metadata

gRPC metadata được biểu diễn bằng các HTTP/2 header fields. Theo quy tắc gRPC:

- Tên key là chuỗi ASCII, không phân biệt hoa/thường; nên gửi tên chữ thường.
- Key custom thường gồm chữ cái, chữ số và các ký tự **-**, **_**, **.**.
- Key custom **không được bắt đầu bằng tiền tố grpc-**, vì tiền tố này dành cho giao thức gRPC.
- Metadata dạng ASCII dùng key thông thường.
- Metadata nhị phân dùng key kết thúc bằng **-bin**; giá trị được mã hóa Base64 khi truyền trên HTTP/2.
- Không gửi các giá trị header chứa CR/LF hoặc dữ liệu không hợp lệ.
- Header pseudo của HTTP/2 bắt đầu bằng dấu hai chấm và do transport/gRPC module quản lý.

Ví dụ custom metadata hợp lệ:

~~~text
authorization: Bearer eyJ...
x-request-id: 5c9e3c7a...
x-client-ip: 203.0.113.18
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: vendor=value
tenant-id: tenant-42
feature-version: v2
~~~

Ví dụ metadata nhị phân:

~~~text
device-context-bin: AAECAwQFBgc=
~~~

Ví dụ tên không nên tự định nghĩa:

~~~text
grpc-user-id: 42
grpc-custom-auth: token
~~~

Các key bắt đầu bằng **grpc-** thuộc vùng tên dành riêng của giao thức; không tự đặt custom metadata trong vùng này. Dùng tên như **x-user-id**, **tenant-id** hoặc một namespace do tổ chức quy định.

### 3.1. Metadata nhị phân -bin

Một số thông tin như binary signature, context opaque hoặc dữ liệu nhị phân có thể cần metadata dạng binary. Trong gRPC, key phải kết thúc bằng **-bin** và giá trị được Base64 hóa theo định dạng giao thức.

Ví dụ giá trị byte:

~~~text
Bytes: 00 01 02 03 04 05 06
Base64: AAECAwQFBgc=
Metadata key: device-context-bin
~~~

**grpc_set_header** nhận giá trị dạng text/biến cấu hình. Nếu cần truyền metadata nhị phân, phải tạo giá trị Base64 hợp lệ trước khi cấu hình. Không đưa byte tùy ý hoặc chuỗi chứa ký tự điều khiển trực tiếp vào header.

### 3.2. Metadata có giới hạn kích thước

Metadata được truyền trong header list HTTP/2 và có thể chịu giới hạn từ client, proxy, server hoặc thư viện gRPC. Hướng dẫn gRPC gợi ý giới hạn mặc định khoảng **8 KiB** cho Request-Headers ở nhiều triển khai, nhưng cấu hình thực tế có thể khác.

Tránh đưa vào metadata:

- JWT rất lớn hoặc toàn bộ certificate chain.
- JSON hồ sơ người dùng.
- Payload nghiệp vụ.
- Dữ liệu nhị phân lớn.
- Danh sách quyền dài hoặc hàng nghìn giá trị.

Nếu metadata vượt giới hạn, handshake/RPC có thể bị từ chối hoặc thất bại trước khi handler ứng dụng chạy. Hãy kiểm tra giới hạn ở cả Nginx và gRPC runtime.

## 4. grpc_set_header: thêm, ghi đè hoặc loại bỏ metadata

Chỉ thị **grpc_set_header** thuộc HTTP gRPC module:

~~~nginx
grpc_set_header field value;
~~~

Nó cho phép định nghĩa lại hoặc bổ sung header fields gửi tới gRPC upstream. Giá trị có thể là văn bản, biến Nginx hoặc kết hợp nhiều phần. Nếu giá trị là chuỗi rỗng, field tương ứng sẽ không được gửi tới gRPC server.

Ví dụ:

~~~nginx
location / {
    grpc_set_header x-request-id $request_id;
    grpc_set_header x-client-ip $remote_addr;
    grpc_set_header traceparent $http_traceparent;

    grpc_pass grpc://grpc_backend;
}
~~~

Ý nghĩa:

- **x-request-id** được đặt theo ID do Nginx tạo.
- **x-client-ip** được lấy từ địa chỉ client mà Nginx đang nhận diện.
- **traceparent** được chuyển từ header đầu vào nếu có; nếu biến rỗng, field không được gửi.

### 4.1. Ghi đè metadata đầu vào

Giả sử client gửi:

~~~http
x-client-ip: 198.51.100.99
x-user-id: administrator
~~~

Không nên tin các giá trị này chỉ vì chúng có tên giống metadata nội bộ. Nếu Nginx là ranh giới tin cậy, có thể ghi đè địa chỉ client bằng giá trị do Nginx xác định:

~~~nginx
grpc_set_header x-client-ip $remote_addr;
~~~

Với user identity, chỉ ghi đè bằng giá trị do hệ thống xác thực đáng tin cậy cung cấp. Nginx không tự xác minh JWT chỉ vì header authorization xuất hiện. Nếu không có bước xác thực, backend phải coi token/identity là dữ liệu đầu vào chưa được tin cậy.

### 4.2. Loại bỏ metadata không được phép

~~~nginx
location /public.v1.PublicService/ {
    grpc_set_header x-internal-debug "";
    grpc_set_header x-legacy-user "";
    grpc_pass grpc://public_backend;
}
~~~

Giá trị rỗng có nghĩa field đó không được chuyển tới upstream. Dùng cách này để loại bỏ header nội bộ không được phép, nhưng cần xác định header nào thực sự được client gửi và header nào cần giữ lại.

### 4.3. Quy tắc kế thừa dễ gây lỗi

Các **grpc_set_header** được kế thừa từ cấp cấu hình trước **chỉ khi cấp hiện tại không có bất kỳ grpc_set_header nào**.

Ví dụ:

~~~nginx
http {
    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;

    server {
        location /orders.v1.OrderService/ {
            # Chỉ thị này làm nhóm grpc_set_header cấp cha
            # không còn được kế thừa tại location.
            grpc_set_header x-client-ip $remote_addr;

            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

Trong location trên, không nên giả định **x-request-id** và **traceparent** vẫn được gửi. Khi đã khai báo **grpc_set_header** ở location, hãy khai báo lại toàn bộ metadata cần dùng tại cấp đó:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;
    grpc_set_header tracestate $http_tracestate;
    grpc_set_header x-client-ip $remote_addr;

    grpc_pass grpc://orders_backend;
}
~~~

Có thể dùng file include snippet để tránh lặp, nhưng cần kiểm tra thứ tự include và ngữ cảnh. Không đặt các directive HTTP **proxy_set_header** cho **grpc_pass**; gRPC module dùng **grpc_set_header**.

### 4.4. Không tự ghi đè pseudo-headers

gRPC/HTTP/2 có các pseudo-header như:

~~~text
:method
:scheme
:path
:authority
~~~

Nginx gRPC module tự xây dựng các trường cần thiết từ request và cấu hình. Không tự đặt **:method**, **:path** hoặc **:scheme** bằng **grpc_set_header**. Nếu backend cần authority/virtual host cụ thể, cân nhắc trường **Host** theo đúng phiên bản và topology, không sửa pseudo-header tùy tiện.

## 5. Cấu hình Nginx nhận gRPC qua HTTP/2

Nginx cần HTTP/2 support để nhận gRPC request. HTTP gRPC module có từ **Nginx 1.13.10** và yêu cầu **ngx_http_v2_module**.

Ví dụ TLS listener hiện đại:

~~~nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

**http2 on;** được hỗ trợ từ **Nginx 1.25.1**. Ở bản cũ, cấu hình thường dùng tham số **http2** trong **listen**, ví dụ **listen 443 ssl http2;**; hãy kiểm tra phiên bản trước khi chọn cú pháp.

Điều kiện:

- Binary có HTTP/2 module.
- gRPC module được build/enable.
- TLS và ALPN được cấu hình phù hợp nếu nhận HTTP/2 qua TLS.
- Client dùng gRPC trên HTTP/2, không phải một HTTP/1.1 request thông thường.
- Upstream backend thực sự phục vụ gRPC.

Kiểm tra build:

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
~~~

Xem **--with-http_v2_module** và thông tin module/build. Nếu Nginx được cài từ gói của nhà cung cấp, kiểm tra package/build flags theo môi trường thực tế.

### 5.1. gRPC route theo service/method

Một gRPC method thường có path dạng:

~~~text
/package.Service/Method
~~~

Ví dụ:

~~~text
/orders.v1.OrderService/GetOrder
/orders.v1.OrderService/CreateOrder
/users.v1.UserService/GetProfile
~~~

Nginx có thể chọn location theo prefix:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}

location /users.v1.UserService/ {
    grpc_pass grpc://users_backend;
}
~~~

Path gRPC có phân biệt chữ hoa/thường theo giao thức. Nếu service name, package hoặc method khác nhau, request có thể đi vào location không mong muốn hoặc backend trả lỗi unimplemented/not found.

### 5.2. Không dùng proxy_pass cho gRPC thông thường

Cấu hình:

~~~nginx
location /orders.v1.OrderService/ {
    proxy_pass http://orders_backend;
}
~~~

là HTTP reverse proxy thông thường, không phải cách chuyển tiếp gRPC. Dùng:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}
~~~

**grpc_pass** hiểu transport gRPC trên HTTP/2, message framing và trailers. Không thay bằng **proxy_pass** chỉ vì cả hai đều trỏ tới một hostname/cổng.

## 6. Truyền request ID để đối chiếu log

Request ID là định danh cho một request ở một lớp hệ thống. Nginx cung cấp biến **$request_id** có thể dùng để tạo ID mới và truyền cho backend.

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-request-id $request_id;
    grpc_pass grpc://orders_backend;
}
~~~

Khi request đi qua Nginx, backend có thể ghi:

~~~text
request_id=6b7d2f8c...
service=OrderService
method=GetOrder
status=OK
duration_ms=18
~~~

Nginx cũng có thể ghi cùng ID:

~~~nginx
log_format grpc_access
    'time=$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'host=$host '
    'request="$request" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/grpc-access.log grpc_access;
~~~

Nhờ cùng **request_id**, người vận hành có thể tìm log ở Nginx và backend mà không phải dựa vào timestamp gần đúng.

### 6.1. Nên tạo ID mới hay giữ ID do client gửi?

Có hai chiến lược:

- **Nginx tạo ID tại edge:** dùng **$request_id** làm ID nội bộ đáng tin cậy, ghi đè giá trị **x-request-id** do client gửi.
- **Giữ ID từ gateway phía trước:** chỉ khi gateway nằm trong ranh giới tin cậy, đã xác thực/chuẩn hóa ID và Nginx được cấu hình để tin nguồn đó.

Không nên cho client tùy ý chọn request ID nếu hệ thống dùng ID để audit, đối chiếu bảo mật hoặc phân tích sự cố. Client có thể cố tình gửi ID trùng, chứa ký tự lạ hoặc giả mạo ID của request khác.

### 6.2. Request ID không phải trace ID

**$request_id** là ID do Nginx tạo để tương quan log. Nó không có cấu trúc và ngữ nghĩa của W3C **traceparent**. Không dùng trực tiếp:

~~~nginx
# Không đúng: request_id không phải traceparent hợp lệ.
# grpc_set_header traceparent $request_id;
~~~

Một trace có thể chứa nhiều span/request qua nhiều dịch vụ. Request ID thường chỉ đại diện cho một request tại một lớp hoặc một hop.

## 7. Truyền W3C Trace Context qua gRPC metadata

W3C Trace Context chuẩn hóa hai trường quan trọng:

- **traceparent:** chứa version, trace-id, parent-id và trace-flags.
- **tracestate:** chứa thông tin vendor-specific bổ sung; có thể vắng mặt.

Ví dụ:

~~~text
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: vendorA=value1,vendorB=value2
~~~

Ý nghĩa:

| Trường | Vai trò |
| --- | --- |
| version | Phiên bản định dạng trace context. |
| trace-id | ID của trace xuyên suốt hệ thống. |
| parent-id | ID của span/request cha trước đó. |
| trace-flags | Cờ như sampled. |
| tracestate | Các cặp key/value mở rộng theo tracing vendor. |

Một trace có thể đi qua:

~~~text
API Gateway
   |
   v
Nginx
   |
   v
Order Service
   |
   +----> Payment Service
   |
   +----> Inventory Service
~~~

Nếu Nginx chuyển tiếp trace context, các service có tracing SDK có thể liên kết span của chúng với trace đã bắt đầu ở phía client/gateway.

### 7.1. Cấu hình chuyển tiếp traceparent và tracestate

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header traceparent $http_traceparent;
    grpc_set_header tracestate $http_tracestate;
    grpc_set_header x-request-id $request_id;

    grpc_pass grpc://orders_backend;
}
~~~

**$http_traceparent** và **$http_tracestate** lấy giá trị header từ request gửi tới Nginx. Nếu không có giá trị, **grpc_set_header** với giá trị rỗng không gửi field đó.

**Nginx chỉ chuyển tiếp metadata trong ví dụ này.** Cấu hình không tự tạo trace, không tạo span mới, không sửa parent-id và không xác định sampling policy. Những nhiệm vụ đó thuộc tracing instrumentation/SDK hoặc tracing gateway được thiết kế cho mục đích này.

### 7.2. Nginx không tự tạo traceparent từ request_id

W3C traceparent có cấu trúc cụ thể. Ví dụ version **00**:

~~~text
00-{32 ký tự hex trace-id}-{16 ký tự hex parent-id}-{2 ký tự hex flags}
~~~

**trace-id** và **parent-id** không được là chuỗi toàn số 0. **$request_id** không tự tạo đủ các trường này và không đại diện cho trace/span graph.

Nếu cần bắt đầu trace ở edge, hãy dùng tracing instrumentation tương thích (ví dụ OpenTelemetry module/agent hoặc hệ thống gateway có khả năng tạo span và propagate context). Không tự nối chuỗi **$request_id** vào một traceparent giả.

### 7.3. Forwarding và participating khác nhau

Một intermediary có thể chỉ **forward** traceparent/tracestate, hoặc một tracing system có thể **participate** bằng cách tạo span và cập nhật parent-id/tracestate theo chuẩn.

Nginx cấu hình **grpc_set_header traceparent $http_traceparent;** đang làm việc chuyển tiếp. Backend tracing SDK sẽ tạo span con nếu được cấu hình nhận metadata và instrument RPC.

Nếu backend không có tracing SDK/interceptor, việc có header traceparent trong metadata chưa đủ để tạo distributed trace trên hệ thống quan sát.

### 7.4. Kiểm tra và bảo vệ trace context

Trace headers do client bên ngoài gửi vào có thể không hợp lệ hoặc bị giả mạo. W3C yêu cầu tracing implementation kiểm tra cấu trúc traceparent, xử lý giá trị không hợp lệ và xác định ranh giới tin cậy.

Cần nhớ:

- **traceparent** không phải credential.
- **tracestate** có thể chứa dữ liệu opaque của vendor; không log toàn bộ một cách vô điều kiện.
- Không dùng trace flags để quyết định quyền truy cập hoặc tính phí.
- Không cho phép client đặt tùy ý trace ID nếu tổ chức cần bảo đảm nguồn gốc trace.
- Tracing SDK ở backend nên validate và xử lý context theo W3C Trace Context.

## 8. Chuyển tiếp danh tính client và địa chỉ IP

Nginx có thể truyền địa chỉ client tới backend dưới dạng metadata:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-client-ip $remote_addr;
    grpc_set_header x-forwarded-for $remote_addr;
    grpc_set_header x-forwarded-proto $scheme;

    grpc_pass grpc://orders_backend;
}
~~~

Trong trường hợp Nginx trực tiếp nhận kết nối từ client, **$remote_addr** thường là địa chỉ peer mà Nginx nhìn thấy. Nếu Nginx nằm sau load balancer hoặc reverse proxy khác, **$remote_addr** có thể là địa chỉ của proxy phía trước.

### 8.1. Khi Nginx đứng sau trusted load balancer

Nếu load balancer được quản trị tin cậy và gửi **X-Forwarded-For**, có thể dùng Real IP module:

~~~nginx
http {
    # Chỉ tin đúng CIDR của load balancer/proxy đã quản trị.
    set_real_ip_from 10.20.0.0/16;
    set_real_ip_from 192.0.2.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream orders_backend {
        server 10.20.1.11:50051;
        server 10.20.1.12:50051;
    }

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        location /orders.v1.OrderService/ {
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-for $remote_addr;
            grpc_set_header x-request-id $request_id;

            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

**set_real_ip_from** phải chứa địa chỉ hoặc CIDR của các proxy được tin cậy, không phải mạng client Internet tùy ý. Khi **real_ip_recursive on**, Nginx đi qua chuỗi địa chỉ theo quy tắc tin cậy để chọn địa chỉ không đáng tin cuối cùng phù hợp.

Real IP module có thể không được build mặc định; kiểm tra build options và tài liệu binary đang dùng. Nếu module chưa được bật, **$remote_addr** vẫn có thể là proxy phía trước.

### 8.2. Không tin X-Forwarded-For do client tự gửi

Một client độc hại có thể gửi:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

Nếu Nginx không có ranh giới trusted proxy và backend tin giá trị này, client có thể giả mạo địa chỉ. Khi Nginx là edge trực tiếp, cách an toàn đơn giản thường là ghi đè metadata bằng **$remote_addr**, thay vì giữ nguyên chuỗi header không tin cậy.

Nếu cần giữ chuỗi proxy, chỉ dùng **$proxy_add_x_forwarded_for** sau khi đã thiết kế rõ các hop nào được tin cậy và header đầu vào được chuẩn hóa ra sao. **$proxy_add_x_forwarded_for** nối thêm địa chỉ Nginx nhìn thấy vào giá trị X-Forwarded-For hiện có; nó không tự xác minh các phần tử cũ.

### 8.3. IP address không phải danh tính user

**x-client-ip** chỉ biểu diễn địa chỉ mạng mà Nginx xác định. Nó không chứng minh:

- Người dùng đã đăng nhập.
- Client có quyền đọc một order.
- Request thuộc tenant nào.
- Token chưa hết hạn hoặc chưa bị thu hồi.
- Client không dùng NAT/VPN/proxy chung.

Dùng IP cho audit hoặc chính sách mạng khi phù hợp, nhưng xác thực và phân quyền nghiệp vụ phải dựa vào token, client certificate hoặc cơ chế danh tính đáng tin khác.

## 9. Truyền Authorization và danh tính đã xác thực

gRPC metadata thường dùng trường **authorization** để gửi bearer token hoặc thông tin xác thực. Nginx có thể chuyển tiếp:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header authorization $http_authorization;
    grpc_set_header x-request-id $request_id;
    grpc_pass grpc://orders_backend;
}
~~~

Ví dụ request:

~~~text
authorization: Bearer eyJhbGciOi...
~~~

Backend cần xác minh token theo chính sách: chữ ký, issuer, audience, expiration, scope/role và trạng thái thu hồi nếu hệ thống yêu cầu.

**Chuyển tiếp authorization không có nghĩa Nginx đã xác thực token.** Nếu Nginx không có một bước auth riêng, backend vẫn là nơi chịu trách nhiệm kiểm tra token và phân quyền.

### 9.1. Không tin x-user-id từ client

Không nên viết:

~~~nginx
# Không an toàn nếu header đầu vào do client kiểm soát.
grpc_set_header x-user-id $http_x_user_id;
~~~

rồi để backend coi đó là danh tính đã xác thực. Client có thể tự gửi **x-user-id: admin**.

Nếu một gateway xác thực trước Nginx và cấp metadata identity, cần:

1. Chỉ cho phép kết nối từ gateway đáng tin tới Nginx.
2. Gateway xóa header identity do client tự gửi.
3. Gateway tự đặt identity sau khi xác thực.
4. Nginx chỉ nhận identity từ đúng peer/transport đáng tin.
5. Backend chỉ tin metadata identity từ Nginx/gateway đã xác thực, ví dụ qua mạng riêng hoặc mTLS.
6. Log và audit ghi rõ nguồn phát hành danh tính.

Nếu Nginx trực tiếp nhận request từ Internet, hãy chuyển token cho backend xác minh hoặc sử dụng cơ chế xác thực được triển khai rõ ràng ở edge.

### 9.2. Client certificate ở chặng client → Nginx

Nếu hệ thống dùng mutual TLS để xác thực client, Nginx có thể yêu cầu chứng thư client:

~~~nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

    ssl_client_certificate /etc/nginx/ca/client-ca.pem;
    ssl_verify_client on;

    location /orders.v1.OrderService/ {
        grpc_set_header x-client-cert-verify $ssl_client_verify;
        grpc_set_header x-client-cert-subject $ssl_client_s_dn;
        grpc_set_header x-client-cert-serial $ssl_client_serial;

        grpc_pass grpc://orders_backend;
    }
}
~~~

Trong ví dụ, Nginx xác minh client certificate theo CA đã cấu hình trước khi chấp nhận request. Các biến **$ssl_client_verify**, **$ssl_client_s_dn** và **$ssl_client_serial** cung cấp trạng thái/thông tin chứng thư client.

Backend chỉ nên tin các metadata certificate này khi request chắc chắn đến từ Nginx đáng tin. Không để client bên ngoài gửi trực tiếp header cùng tên vào backend. Nên chặn đường truy cập trực tiếp backend hoặc dùng mTLS giữa Nginx và backend.

### 9.3. Danh tính mTLS phía upstream là một việc khác

Nếu Nginx cần xác thực với gRPC backend bằng client certificate, đó là mTLS trên chặng Nginx → backend:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpcs://orders_backend;

    grpc_ssl_certificate /etc/nginx/tls/nginx-client.crt;
    grpc_ssl_certificate_key /etc/nginx/tls/nginx-client.key;

    grpc_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
    grpc_ssl_verify on;
    grpc_ssl_server_name on;
    grpc_ssl_name orders.internal.example;
}
~~~

Chứng thư client ở listener (**ssl_client_certificate**, **ssl_verify_client**) dùng để xác thực client → Nginx. Chứng thư **grpc_ssl_certificate** dùng để Nginx xác thực với gRPC backend. Hai chặng có CA, khóa và mục đích khác nhau.

## 10. Cấu hình gRPC metadata đầy đủ trong một location

Ví dụ dưới đây kết hợp HTTP/2, upstream, request ID, trace context và thông tin client đã được Nginx xác định.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream orders_grpc {
        least_conn;

        server 10.20.1.11:50051 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:50051 max_fails=2 fail_timeout=10s;
    }

    log_format grpc_access
        'time=$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_response_time="$upstream_response_time"';

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        ssl_certificate /etc/nginx/tls/grpc-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc-privkey.pem;

        access_log /var/log/nginx/grpc-access.log grpc_access;

        location /orders.v1.OrderService/ {
            grpc_pass grpc://orders_grpc;

            # Request ID nội bộ do Nginx tạo.
            grpc_set_header x-request-id $request_id;

            # Danh tính mạng theo góc nhìn Nginx.
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-proto $scheme;

            # Forward W3C trace context nếu request có gửi.
            grpc_set_header traceparent $http_traceparent;
            grpc_set_header tracestate $http_tracestate;

            # Chuyển bearer token để backend tự xác minh.
            grpc_set_header authorization $http_authorization;

            grpc_connect_timeout 3s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;
        }
    }
}
~~~

Đây là mẫu minh họa. Trước khi triển khai, thay hostname, certificate, IP, cổng và CA bằng giá trị thật; xác định có trusted proxy hay không; giới hạn quyền truy cập backend; xác minh module/build và kiểm tra log không làm lộ token.

### 10.1. Vì sao không có proxy_set_header?

**grpc_pass** dùng module **ngx_http_grpc_module**, vì vậy dùng **grpc_set_header** để chỉnh metadata/header gửi tới gRPC upstream. **proxy_set_header** dành cho HTTP proxy module và không phải directive để thay metadata trong gRPC module.

### 10.2. Vì sao vẫn cần timeout?

- **grpc_connect_timeout**: giới hạn thời gian thiết lập kết nối upstream.
- **grpc_send_timeout**: khoảng thời gian giữa các lần ghi request tới upstream.
- **grpc_read_timeout**: khoảng thời gian giữa các lần đọc response từ upstream.

Các timeout send/read không phải tổng thời gian tối đa của toàn RPC. Với streaming RPC, message có thể truyền định kỳ trong thời gian dài; nếu không có dữ liệu trong khoảng read timeout, Nginx có thể đóng kết nối. Deadline gRPC do client gửi qua **grpc-timeout** là khái niệm khác, thuộc ngân sách thời gian của RPC.

## 11. gRPC qua TLS và xác minh backend

Khi backend hỗ trợ gRPC qua TLS, dùng scheme **grpcs://**:

~~~nginx
upstream secure_orders {
    server orders-1.internal.example:8443;
    server orders-2.internal.example:8443;
}

location /orders.v1.OrderService/ {
    grpc_pass grpcs://secure_orders;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    grpc_ssl_verify_depth 3;

    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;
}
~~~

Các chỉ thị:

- **grpc_pass grpcs://...**: dùng gRPC trên TLS ở chặng upstream.
- **grpc_ssl_server_name on**: gửi SNI khi thiết lập TLS tới backend.
- **grpc_ssl_name**: tên dùng cho SNI và xác minh certificate; mặc định lấy host từ grpc_pass.
- **grpc_ssl_verify on**: bật xác minh chứng thư backend.
- **grpc_ssl_trusted_certificate**: CA trust bundle dùng để xác minh certificate.
- **grpc_ssl_verify_depth**: độ sâu kiểm tra chain.

Không tắt **grpc_ssl_verify** chỉ để bỏ qua lỗi chứng thư. Hãy sửa SAN, SNI, CA chain hoặc hostname đúng với backend.

### 11.1. HTTP/2 và TLS ở hai phía

Có thể có hai chặng:

~~~text
gRPC client -- HTTP/2 + TLS --> Nginx
Nginx -- HTTP/2 + TLS --> gRPC backend
~~~

Nếu Nginx kết thúc TLS ở edge nhưng dùng **grpc://** tới backend, chặng thứ hai là HTTP/2 không mã hóa trong mạng backend. Nếu dùng **grpcs://**, Nginx thiết lập TLS tới backend và cần xác minh server identity.

TLS ở client → Nginx không tự bảo vệ dữ liệu trên chặng Nginx → backend. Chọn mô hình theo ranh giới mạng, dữ liệu và chính sách bảo mật.

## 12. Metadata phản hồi và trailers

Metadata không chỉ đi từ client tới backend. gRPC server có thể gửi:

- **Initial metadata:** gửi trước message response.
- **Trailing metadata:** gửi khi RPC hoàn tất.
- **grpc-status / grpc-message:** thông tin kết quả RPC trong trailers.

Nginx gRPC module chuyển các trailer fields nhận từ upstream tới client mà không diễn giải nội dung. Một số header response mặc định bị ẩn, ví dụ **Date**, **Server** và các header **X-Accel-***; nếu cần cho phép chuyển một field bị ẩn, xem xét **grpc_pass_header** sau khi đánh giá rủi ro.

Ví dụ backend có thể gửi trailing metadata:

~~~text
grpc-status: 0
x-server-region: ap-southeast-1
x-operation-id: op-12345
~~~

Ứng dụng client nhận trailers qua API gRPC tương ứng ngôn ngữ. Không nhầm trailers với các HTTP response headers ban đầu.

### 12.1. Nginx access log không tự đọc mọi gRPC trailer

Access log chuẩn của Nginx có các biến như **$status**, **$upstream_status**, **$request_time**, **$upstream_addr**. Những biến này hữu ích để chẩn đoán HTTP transport và upstream, nhưng không nên giả định **$status** chính là **grpc-status**.

Ví dụ một RPC có HTTP status 200 và gRPC status 7 (**PERMISSION_DENIED**). Nếu chỉ đếm HTTP 5xx, dashboard có thể báo request thành công dù ứng dụng đã từ chối.

Để quan sát gRPC status, hãy log ở gRPC server/client interceptor hoặc OpenTelemetry instrumentation. Có thể dùng request ID để nối application log với Nginx access log.

## 13. Mã truy vết và cấu trúc distributed trace

Một trace thường bao gồm nhiều span:

~~~mermaid
flowchart LR
    A["API Gateway<br/>span A"]
    N["Nginx edge<br/>forward context"]
    B["Order Service<br/>span B"]
    C["Payment Service<br/>span C"]
    D["Inventory Service<br/>span D"]
    A --> N --> B
    B --> C
    B --> D
~~~

Nginx trong cấu hình cơ bản có thể chuyển tiếp context, còn các service được instrument tạo span. Một trace ID chung giúp tìm toàn bộ hoạt động liên quan.

### 13.1. Request ID và trace ID trong log

Một mẫu log ứng dụng:

~~~text
request_id=6b7d2f8c
trace_id=0af7651916cd43dd8448eb211c80319c
span_id=b7ad6b7169203331
service=orders
method=GetOrder
grpc_status=0
duration_ms=18
~~~

- **request_id:** định danh do Nginx/gateway tạo cho request tại edge.
- **trace_id:** định danh trace xuyên suốt nhiều dịch vụ.
- **span_id:** định danh một hoạt động trong trace.
- **grpc_status:** kết quả RPC ở tầng gRPC.

Nên log cả request ID và trace context nếu có, nhưng không thay trace ID bằng request ID. Một trace có thể có nhiều RPC/request ID khác nhau.

### 13.2. Không dùng trace metadata cho quyết định bảo mật

**traceparent** và **tracestate** phục vụ observability. Không dùng chúng làm quyền truy cập, tenant ID hoặc bằng chứng user đã đăng nhập. Client có thể tự gửi traceparent tùy ý; sampling flag cũng không phải một policy bảo mật.

### 13.3. Privacy và dữ liệu nhạy cảm

**tracestate** có thể chứa dữ liệu vendor-specific. Không nên nhét email, tên người dùng, số tài khoản hoặc dữ liệu cá nhân vào trace context. Không log authorization token, cookie hoặc binary metadata nhạy cảm.

Nếu cần correlate theo user, dùng định danh giả danh/opaque theo chính sách, có kiểm soát truy cập và retention của hệ thống tracing.

## 14. Kiểm soát metadata theo trust boundary

Một proxy nên phân loại metadata thành các nhóm:

| Nhóm | Ví dụ | Chính sách |
| --- | --- | --- |
| Giao thức gRPC | content-type, te, grpc-timeout, grpc-encoding | Để gRPC runtime/module quản lý; không tự tạo trường grpc-* tùy tiện. |
| Authentication | authorization | Chuyển tiếp có chủ đích; backend hoặc auth gateway xác minh. Không log token. |
| Client network | x-client-ip, x-forwarded-for | Chỉ lấy từ $remote_addr đã xác định hoặc trusted proxy chain. |
| Request correlation | x-request-id | Tạo/chuẩn hóa ở edge; ghi log cùng giá trị. |
| Distributed trace | traceparent, tracestate | Forward/validate theo tracing policy; không coi là identity. |
| Application identity | tenant-id, x-user-id | Chỉ tin nếu được xác thực và cấp bởi thành phần đáng tin. |
| Binary context | device-context-bin | Chỉ dùng khi cần; Base64, giới hạn kích thước và kiểm soát nội dung. |

### 14.1. Chặn giả mạo header identity

Một mẫu kiến trúc:

~~~text
Internet client
     |
     v
Trusted auth gateway
     |
     | verified identity metadata
     v
Nginx gRPC edge
     |
     | mTLS / private network
     v
gRPC backend
~~~

Nếu gateway xác thực user và gắn **x-authenticated-user**, Nginx chỉ nên tin header đó khi kết nối đến từ gateway đã được xác thực và các đường truy cập khác bị chặn. Backend cũng phải xác minh request đến từ Nginx/gateway đáng tin.

Không có một **grpc_set_header** nào tự biến một chuỗi do client gửi thành danh tính đã xác thực.

### 14.2. Giới hạn số lượng và kích thước metadata

- Chỉ gửi những metadata backend thực sự cần.
- Tránh lặp nhiều giá trị cùng key nếu ứng dụng không định nghĩa cách xử lý.
- Giữ token ngắn gọn và không thêm toàn bộ profile vào header.
- Giới hạn header list size phù hợp ở client, proxy và server.
- Xử lý metadata binary theo **-bin** và Base64.
- Không ghi metadata nhạy cảm vào log hoặc tracing attributes nếu không có lý do.

## 15. Logging và chẩn đoán tại Nginx

Một access log dành cho gRPC:

~~~nginx
http {
    log_format grpc_observe
        'time=$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'request="$request" '
        'http_status=$status '
        'upstream="$upstream_addr" '
        'upstream_http_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        access_log /var/log/nginx/grpc-access.log grpc_observe;

        location /orders.v1.OrderService/ {
            grpc_set_header x-request-id $request_id;
            grpc_set_header traceparent $http_traceparent;
            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

Biến cần quan sát:

| Biến | Ý nghĩa |
| --- | --- |
| **$request_id** | ID request do Nginx tạo. |
| **$remote_addr** | Địa chỉ client theo cấu hình Real IP nếu module đã thay đổi. |
| **$request** | Dòng request, bao gồm gRPC method path. |
| **$status** | HTTP status cuối mà Nginx trả về. |
| **$upstream_addr** | Địa chỉ upstream được chọn/thử. |
| **$upstream_status** | HTTP status từ upstream theo lần thử. |
| **$upstream_connect_time** | Thời gian kết nối tới upstream. |
| **$upstream_header_time** | Thời gian nhận response header. |
| **$upstream_response_time** | Thời gian nhận response upstream. |
| **$request_time** | Thời gian request tại Nginx. |

Nginx error log có thể chỉ ra lỗi kết nối, timeout, TLS, upstream reset hoặc response header không hợp lệ. Đối chiếu với log gRPC backend để biết method, request ID, trace ID, gRPC status và thời gian xử lý.

### 15.1. Không ghi toàn bộ metadata ra log

Không dùng debug log hoặc log format tùy tiện để in mọi request headers. Authorization, cookie, client certificate details, token, personal data và **tracestate** có thể nhạy cảm.

Chỉ log những trường đã chọn như request ID, client IP đã chuẩn hóa, service/method, upstream, HTTP status và thời gian. Log gRPC status ở ứng dụng theo chính sách bảo mật.

### 15.2. Phân biệt lỗi HTTP transport và lỗi RPC

| Hiện tượng | Lớp có thể phát sinh | Nơi kiểm tra |
| --- | --- | --- |
| HTTP 502 | Nginx không giao tiếp upstream thành công hoặc response không hợp lệ | Nginx error log, backend listener, TLS, network. |
| HTTP 504 | Timeout giao tiếp upstream | grpc_connect_timeout, grpc_send_timeout, grpc_read_timeout, backend logs. |
| HTTP 200 + grpc-status 7 | Transport thành công, ứng dụng từ chối quyền | gRPC server logs/interceptor, authorization metadata. |
| HTTP 200 + grpc-status 14 | RPC không khả dụng | gRPC status/trailers, backend health, retry policy. |
| HTTP 415 | Content-Type không phải gRPC hợp lệ hoặc request đến sai endpoint | Client protocol, route, gRPC module. |
| HTTP 404 | Sai service path/location hoặc backend route | /package.Service/Method, location, server registration. |
| Deadline exceeded | Deadline client hoặc timeout ở một lớp | gRPC client deadline, Nginx timeout, backend processing. |
| Metadata too large | Header list vượt giới hạn một thành phần | Client, Nginx, gRPC server header limits. |

## 16. Lab: chuyển metadata, request ID và trace context tới backend

Lab cần một gRPC backend có thể đọc metadata và ghi chúng vào log. Nginx làm HTTP/2 edge trên loopback, sau đó proxy tới backend gRPC.

### 16.1. Điều kiện

- Nginx có **ngx_http_v2_module** và **ngx_http_grpc_module**.
- Một gRPC server thử nghiệm lắng nghe tại **127.0.0.1:50051**.
- Server có method ví dụ **orders.v1.OrderService/GetOrder**.
- Server đọc initial metadata và ghi **x-request-id**, **x-client-ip**, **traceparent**, **tracestate**.
- Nginx lắng nghe ở **127.0.0.1:8443**.
- Có chứng thư TLS lab cho **localhost**, hoặc thay cấu hình bằng môi trường test phù hợp.

Địa chỉ/port là giá trị minh họa. Không dùng domain/certificate lab trong production.

### 16.2. Cấu hình Nginx lab

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    upstream grpc_lab_backend {
        server 127.0.0.1:50051;
    }

    log_format grpc_lab
        'request_id=$request_id '
        'remote=$remote_addr '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    server {
        listen 127.0.0.1:8443 ssl;
        http2 on;

        server_name localhost;

        ssl_certificate /etc/nginx/tls-lab/server.crt;
        ssl_certificate_key /etc/nginx/tls-lab/server.key;

        access_log /var/log/nginx/grpc-lab-access.log grpc_lab;

        location /orders.v1.OrderService/ {
            grpc_pass grpc://grpc_lab_backend;

            grpc_set_header x-request-id $request_id;
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-proto $scheme;

            grpc_set_header traceparent $http_traceparent;
            grpc_set_header tracestate $http_tracestate;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 30s;
        }
    }
}
~~~

Cấu hình chỉ dùng HTTP/2 TLS ở client → Nginx và gRPC không mã hóa ở Nginx → backend. Trong môi trường production, đánh giá mã hóa chặng backend và dùng **grpcs://** nếu cần TLS.

### 16.3. Kiểm tra và nạp cấu hình

~~~bash
nginx -v
nginx -V 2>&1

sudo nginx -t
sudo nginx -s reload
~~~

Chỉ reload instance lab sau khi kiểm tra cú pháp thành công. Nếu dùng Nginx container hoặc binary tùy chỉnh, chạy lệnh trong đúng môi trường.

### 16.4. Gọi RPC kèm metadata

Với một gRPC client test hỗ trợ gửi metadata, gọi:

~~~bash
grpcurl -insecure \
  -H 'x-test-client: lab' \
  -H 'traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01' \
  -H 'tracestate: lab=example' \
  localhost:8443 \
  orders.v1.OrderService/GetOrder
~~~

Cú pháp request body phụ thuộc protobuf service; nếu method yêu cầu message, truyền JSON body phù hợp. **-insecure** chỉ phù hợp chứng thư self-signed trong lab, không dùng để xác minh TLS production.

### 16.5. Kiểm tra metadata ở backend

Backend nên log các metadata nhận được, ví dụ:

~~~text
x-request-id: 9c1f...
x-client-ip: 127.0.0.1
x-forwarded-proto: https
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: lab=example
~~~

**x-request-id** do Nginx tạo; **traceparent** và **tracestate** được chuyển tiếp từ client trong lab. Nginx không tạo trace span chỉ vì các header này có mặt.

Đối chiếu **x-request-id** trong backend log với Nginx access log. Kiểm tra HTTP status và gRPC status riêng.

### 16.6. Thử ghi đè metadata client

Gửi thêm:

~~~text
x-client-ip: 203.0.113.99
~~~

Nếu Nginx đặt:

~~~nginx
grpc_set_header x-client-ip $remote_addr;
~~~

backend phải nhận địa chỉ theo góc nhìn Nginx, không phải giá trị do client tự khai. Đây là phép thử minh họa vì sao metadata danh tính cần được chuẩn hóa tại trust boundary.

### 16.7. Thử loại bỏ metadata

Thêm:

~~~nginx
grpc_set_header x-test-client "";
~~~

Sau đó gọi lại RPC. Backend không còn nhận **x-test-client**. Ghi nhận rằng chỉ thị **grpc_set_header** rỗng loại bỏ field khỏi request gửi tới upstream.

### 16.8. Thử trace context không hợp lệ

Gửi **traceparent** sai định dạng. Nginx ở cấu hình cơ bản có thể chuyển giá trị này tiếp; tracing SDK ở backend phải validate và xử lý theo W3C Trace Context. Nginx không tự phân tích cấu trúc traceparent trong ví dụ.

Không dùng trace header sai để kiểm thử production. Thực hiện trong lab và quan sát backend tracing behavior.

## 17. Troubleshooting: lỗi metadata, danh tính và trace

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Backend không nhận x-request-id | grpc_set_header chưa đặt hoặc bị mất do kế thừa ở location | Kiểm tra cấu hình hiệu lực và khai báo lại các header tại location. |
| Backend nhận IP của load balancer | Nginx chưa cấu hình Real IP hoặc chưa tin proxy đúng cách | Kiểm tra set_real_ip_from, real_ip_header, module build và $remote_addr. |
| Backend nhận IP giả từ client | Forward nguyên X-Forwarded-For không tin cậy | Ghi đè bằng $remote_addr đã chuẩn hóa hoặc chỉ tin chuỗi từ proxy tin cậy. |
| Backend nhận x-user-id do client tự đặt | Không có bước xác thực/ghi đè identity | Backend xác minh token; chỉ nhận identity từ gateway đã xác thực. |
| Trace bị tách thành hai trace | Traceparent không được forward, bị ghi đè hoặc SDK không đọc metadata | So traceparent, tracing interceptor và trace exporter ở từng service. |
| Traceparent không hợp lệ | Client gửi sai format hoặc giá trị bị sửa | Validate theo W3C; bỏ qua/restart trace theo SDK policy. |
| Traceparent xuất hiện nhưng không có span | Chỉ forward header, chưa instrument backend | Bật tracing SDK/interceptor; Nginx không tự tạo span. |
| HTTP 200 nhưng RPC lỗi | gRPC status khác 0 trong trailers | Kiểm tra gRPC server/client logs, không chỉ $status. |
| Metadata binary không parse được | Key không kết thúc -bin hoặc giá trị Base64 sai | Kiểm tra quy tắc metadata binary và runtime. |
| Header too large | Token/tracestate/custom metadata vượt giới hạn | Giảm kích thước và kiểm tra limits của client/proxy/server. |
| grpc_set_header unknown directive | Thiếu gRPC module/build không phù hợp | Kiểm tra nginx -V, package/module và nginx -t. |
| HTTP/2 handshake thất bại | Thiếu HTTP/2 module, TLS/ALPN hoặc listener chưa bật HTTP/2 | Kiểm tra http2 on, certificate, OpenSSL và build flags. |
| gRPC trả 404 | Sai path service/method hoặc location | Kiểm tra /package.Service/Method và backend registration. |
| gRPC trả 415 | Client gửi content-type không phải application/grpc | Kiểm tra client dùng gRPC protocol đúng. |
| Backend TLS verify thất bại | CA, SAN, SNI hoặc hostname không khớp | Kiểm tra grpc_ssl_name, grpc_ssl_server_name, trusted certificate. |
| Metadata ở http/server không xuất hiện tại location | Có grpc_set_header riêng ở location nên cấp cha không được kế thừa | Khai báo lại toàn bộ metadata cần dùng. |
| Token xuất hiện trong log | Log raw headers hoặc debug data nhạy cảm | Loại bỏ authorization/cookie khỏi log, giới hạn debug và retention. |

### Quy trình chẩn đoán

1. Xác định client đang gọi đúng HTTP/2 gRPC endpoint hay HTTP/1.1/REST.
2. Kiểm tra **nginx -V** và **nginx -t** để xác nhận module/build.
3. Kiểm tra location có khớp service/method path.
4. Xác nhận **grpc_pass** trỏ đúng upstream.
5. Xem **grpc_set_header** ở cấp http/server/location và quy tắc kế thừa.
6. Kiểm tra metadata key có hợp lệ, chữ thường và không dùng tiền tố grpc- tùy tiện.
7. Đối chiếu **$remote_addr**, trusted proxy chain và Real IP configuration.
8. Xác minh token/identity ở backend, không chỉ nhìn metadata đã đến.
9. So request ID ở Nginx và backend.
10. So traceparent/tracestate qua từng service và kiểm tra tracing SDK.
11. Phân biệt HTTP status với **grpc-status** trong trailers.
12. Nếu TLS upstream lỗi, kiểm tra SNI, tên certificate, CA trust và client certificate.
13. Kiểm tra header size, timeout, log và giới hạn kết nối.
14. Không log toàn bộ metadata nhạy cảm trong lúc debug.

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1. Thêm metadata bằng grpc_set_header

Cho một location:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}
~~~

Hãy thêm:

- **x-request-id** do Nginx tạo.
- **x-client-ip** từ địa chỉ client đã chuẩn hóa.
- **traceparent** và **tracestate** nếu client gửi.
- **authorization** để backend tự xác minh token.

Giải thích trường nào do Nginx tạo, trường nào được chuyển tiếp và trường nào không được xem là đã xác thực.

### Bài 2. Kế thừa grpc_set_header

Ở cấp **http**, cấu hình **x-request-id** và **traceparent**. Ở cấp location, thêm **x-client-ip**. Vì sao backend có thể chỉ nhận **x-client-ip**? Viết lại location để tất cả metadata cần thiết đều được gửi.

### Bài 3. Xử lý IP sau load balancer

Một Nginx nhận request từ load balancer tại **10.20.0.10**; header X-Forwarded-For chứa **198.51.100.25**. Hãy viết cấu hình **set_real_ip_from**, **real_ip_header**, **real_ip_recursive** và giải thích vì sao không tin mọi địa chỉ Internet gửi X-Forwarded-For.

### Bài 4. Phân biệt request ID và traceparent

Một đồng nghiệp viết:

~~~nginx
grpc_set_header traceparent $request_id;
~~~

Giải thích vì sao không đúng. Viết cách tạo request ID và cách forward W3C trace context riêng biệt.

### Bài 5. HTTP 200 nhưng gRPC lỗi

Nginx access log ghi status 200 nhưng client báo **PERMISSION_DENIED**. Giải thích sự khác nhau giữa HTTP status và gRPC status, xác định vị trí cần kiểm tra trailers và log ứng dụng.

### Bài 6. Binary metadata

Ứng dụng muốn truyền 7 byte binary trong metadata. Hãy chọn key có hậu tố **-bin**, tính/kiểm tra Base64 và giải thích vì sao không đưa raw byte vào **grpc_set_header**.

### Bài 7. mTLS ở hai chặng

Thiết kế hai chặng:

1. Client xác thực với Nginx bằng client certificate.
2. Nginx xác thực với gRPC backend bằng client certificate khác.

Nêu vai trò của **ssl_client_certificate**, **ssl_verify_client**, **grpc_ssl_certificate**, **grpc_ssl_certificate_key**, **grpc_ssl_trusted_certificate**, **grpc_ssl_verify** và SNI.

### Bài 8. Trace bị đứt

Client gửi traceparent hợp lệ, Nginx chuyển tiếp, nhưng backend tạo một trace mới. Đưa ra các giả thuyết về interceptor, metadata key casing, SDK propagation format, trust policy và trace exporter. Phân biệt lỗi Nginx forwarding với lỗi instrumentation.

### Bài 9. Metadata spoofing

Client gửi:

~~~text
x-user-id: admin
x-client-ip: 127.0.0.1
traceparent: 00-00000000000000000000000000000000-0000000000000000-01
~~~

Phân tích trường nào có thể bị giả mạo, trường nào không hợp lệ, và backend/Nginx cần xử lý ra sao để không cấp quyền dựa trên metadata tự khai.

### Câu hỏi tự kiểm tra

1. gRPC metadata được truyền trong thành phần HTTP/2 nào?
2. Initial metadata và trailing metadata khác nhau thế nào?
3. Vì sao HTTP 200 chưa chứng minh RPC thành công?
4. **grpc_set_header** dùng để làm gì?
5. Giá trị rỗng trong **grpc_set_header** có tác dụng gì?
6. Vì sao grpc_set_header ở location làm mất kế thừa các directive cùng loại từ cấp cha?
7. Tại sao custom metadata không nên bắt đầu bằng **grpc-**?
8. Metadata binary phải dùng hậu tố nào và mã hóa ra sao?
9. **$remote_addr** thay đổi thế nào khi bật Real IP module?
10. Vì sao chỉ tin X-Forwarded-For từ trusted proxy?
11. Vì sao IP address không phải user identity?
12. **authorization** được chuyển tiếp có đồng nghĩa Nginx đã xác minh JWT không?
13. **x-request-id** khác trace-id và span-id ở điểm nào?
14. W3C traceparent gồm những trường gì?
15. Nginx có tự tạo span chỉ vì forward traceparent không?
16. Vì sao không nên dùng trace flags làm quyền truy cập?
17. **grpc_pass** khác **proxy_pass** thế nào?
18. Vì sao gRPC cần HTTP/2 support?
19. **grpc://** và **grpcs://** khác nhau ở chặng upstream nào?
20. Nginx cần làm gì để xác minh certificate backend gRPC?
21. Vì sao cần log gRPC status ở ứng dụng thay vì chỉ đếm HTTP 5xx?
22. Những metadata nào không nên ghi vào access log?

## 19. Kiến thức cần ghi nhớ

- gRPC metadata là các key/value gắn với một RPC và được truyền qua HTTP/2 headers; trailers mang kết quả RPC và metadata cuối.
- **HTTP status 200 không đồng nghĩa gRPC status OK**. Hãy kiểm tra **grpc-status** trong trailers và log ứng dụng.
- **grpc_set_header** thêm, ghi đè hoặc bỏ header/metadata gửi tới gRPC upstream. Giá trị rỗng loại bỏ field.
- Các **grpc_set_header** ở location có thể làm mất kế thừa toàn bộ directive cùng loại từ cấp cha; khai báo đầy đủ metadata cần thiết tại location.
- Custom metadata nên dùng key chữ thường, ASCII và không bắt đầu bằng **grpc-**. Metadata nhị phân dùng hậu tố **-bin** và Base64.
- Danh tính mạng, danh tính ứng dụng và danh tính truy vết là ba khái niệm khác nhau. Không tin **x-user-id** hoặc **x-client-ip** do client tự khai.
- Nếu đứng sau load balancer, chỉ tin header địa chỉ từ các peer được khai báo trong **set_real_ip_from**; Real IP module phải được build/enable.
- **$request_id** hữu ích để nối log, nhưng không phải W3C traceparent. Forward **traceparent/tracestate** riêng và dùng tracing SDK để tạo span.
- Forward authorization không tự xác minh token. Backend hoặc auth gateway phải kiểm tra chữ ký, issuer, audience, expiration và quyền.
- Với TLS upstream, dùng **grpcs://**, SNI, tên xác minh, CA trust và bật **grpc_ssl_verify** theo chính sách.
- Nginx gRPC module cần HTTP/2 support. Kiểm tra binary, cú pháp **http2** và module trước khi triển khai.
- Log Nginx cho biết HTTP transport/upstream; log gRPC server/client và tracing instrumentation mới cho biết đầy đủ RPC status, metadata nghiệp vụ và trace span.

### Tài liệu chính thức để đối chiếu

- Nginx — HTTP gRPC module (grpc_pass, grpc_set_header, timeout, TLS): https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — HTTP/2 module: https://nginx.org/en/docs/http/ngx_http_v2_module.html
- Nginx — Real IP module (set_real_ip_from, real_ip_header): https://nginx.org/en/docs/http/ngx_http_realip_module.html
- gRPC — Metadata: https://grpc.io/docs/guides/metadata/
- gRPC — gRPC over HTTP/2 protocol: https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md
- W3C — Trace Context: https://www.w3.org/TR/trace-context/

Các địa chỉ, chứng thư, token và metadata trong ví dụ đều là dữ liệu minh họa. Khi triển khai, đối chiếu phiên bản Nginx, gRPC runtime và tracing SDK thực tế; xác định rõ trust boundary trước khi cho backend tin bất kỳ metadata danh tính nào.
