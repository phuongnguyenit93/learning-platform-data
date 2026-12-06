# Quan hệ giữa gRPC, HTTP/2 và mô-đun ngx_http_grpc_module

Một ứng dụng gRPC gọi phương thức `helloworld.Greeter/SayHello` qua Nginx reverse proxy. Người vận hành đã mở HTTPS ở cổng 443 và thêm `proxy_pass http://grpc_backend;`, nhưng client báo lỗi protocol hoặc nhận HTTP 404. Nguyên nhân là gRPC không phải một HTTP request thông thường có body JSON: giao thức gRPC được ánh xạ lên HTTP/2, dùng HEADERS, DATA frame và trailer theo quy ước riêng. Nginx cần dùng **`grpc_pass` trong mô-đun `ngx_http_grpc_module`** để chuyển tiếp đúng loại request này.

HTTP/2 là nền tảng truyền tải của gRPC truyền thống. Một RPC được biểu diễn bằng một HTTP/2 stream; thông tin phương thức và metadata nằm trong HEADERS, message được đóng khung trong DATA, còn kết quả RPC được gửi ở trailer `grpc-status`. Nhiều RPC có thể chạy đồng thời trên một HTTP/2 connection. Vì vậy, HTTP/2 và gRPC có quan hệ chặt chẽ nhưng không phải cùng một thứ: HTTP/2 cung cấp stream/frame và vận chuyển, còn gRPC định nghĩa RPC method, serialization, metadata, status và vòng đời lời gọi.

Bài thuộc chương **gRPC** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Bài này tập trung giải thích **gRPC hoạt động trên HTTP/2 như thế nào, Nginx dùng mô-đun `ngx_http_grpc_module` để nhận và chuyển tiếp RPC ra sao**, cùng các giới hạn khi định tuyến, timeout, retry, TLS và streaming.

Sau khi học, bạn có thể:

- Phân biệt gRPC, HTTP/2, Protocol Buffers và `ngx_http_grpc_module`.
- Mô tả cách một RPC được ánh xạ thành HTTP/2 stream, HEADERS, DATA và trailing HEADERS.
- Giải thích bốn kiểu RPC: unary, server streaming, client streaming và bidirectional streaming.
- Nhận diện `content-type`, `:path`, `te: trailers`, `grpc-timeout` và `grpc-status`.
- Kiểm tra Nginx có hỗ trợ HTTP/2 và gRPC module hay không.
- Cấu hình HTTP/2 phía client, `grpc_pass` tới backend HTTP/2 và `grpcs://` cho upstream có TLS.
- Phân biệt mã HTTP status với mã gRPC status trong trailer.
- Thiết kế timeout, deadline, retry, load balancing và quan sát lỗi phù hợp với RPC/streaming.
- Thực hành với một gRPC server mẫu, Nginx và `grpcurl` để kiểm chứng đường đi của RPC.

## 1. gRPC là gì và giải quyết vấn đề nào?

gRPC là một framework gọi thủ tục từ xa (Remote Procedure Call — RPC). Ứng dụng client gọi một phương thức được định nghĩa bởi service ở máy khác thông qua stub/client được sinh từ định nghĩa API. Người viết ứng dụng làm việc với lời gọi phương thức và kiểu dữ liệu, còn thư viện gRPC lo phần truyền thông điệp, mã hóa, quản lý stream và xử lý trạng thái RPC.

Một service có thể được định nghĩa trong file `.proto`:

```protobuf
syntax = "proto3";

package helloworld;

service Greeter {
    rpc SayHello (HelloRequest) returns (HelloReply);
}

message HelloRequest {
    string name = 1;
}

message HelloReply {
    string message = 1;
}
```

Từ định nghĩa này, công cụ Protocol Buffers compiler (`protoc`) cùng plugin của ngôn ngữ tạo code client và server. Server cài đặt phương thức `SayHello`; client dùng stub để gọi phương thức tương ứng.

### 1.1. Protocol Buffers là mặc định, không phải HTTP/2

gRPC thường dùng Protocol Buffers (protobuf) làm:

- **IDL (Interface Definition Language):** mô tả service, RPC method, request và response.
- **Message serialization:** biểu diễn dữ liệu thành chuỗi byte để truyền qua mạng.

Hai vai trò này có thể phân biệt. gRPC mặc định dùng protobuf, nhưng giao thức có thể hỗ trợ kiểu serialization khác theo implementation và content type được thống nhất.

HTTP/2 không hiểu trường `name` trong protobuf, cũng không biết `SayHello` cần thực hiện logic nào. HTTP/2 chỉ vận chuyển byte và header/frame. Server gRPC giải mã message, gọi handler và mã hóa response.

### 1.2. gRPC khác REST/JSON ở đâu?

| Khía cạnh | REST API thường gặp | gRPC |
| --- | --- | --- |
| Mô hình | Tài nguyên và HTTP method | Service và RPC method |
| Payload phổ biến | JSON | Protobuf nhị phân |
| Giao thức truyền phổ biến | HTTP/1.1 hoặc HTTP/2 | HTTP/2 |
| Định nghĩa API | OpenAPI, schema hoặc tài liệu | File `.proto` |
| Code client/server | Có thể viết thủ công hoặc sinh code | Thường sinh từ `.proto` |
| Streaming | Có thể dùng SSE/WebSocket hoặc cơ chế riêng | Streaming được định nghĩa trong RPC |
| Kết quả lỗi ứng dụng | Thường dựa HTTP status và body | gRPC status, thường ở HTTP/2 trailers |
| Browser | Hỗ trợ trực tiếp qua fetch/XHR | Native gRPC cần HTTP/2 và thư viện; browser thường cần gRPC-Web |

gRPC phù hợp cho giao tiếp service-to-service cần contract rõ, kiểu dữ liệu mạnh, streaming hoặc code generation đa ngôn ngữ. REST/JSON vẫn hữu ích cho API công khai, browser và tích hợp đơn giản. Việc chọn giao thức phụ thuộc client, vận hành, khả năng quan sát, versioning và yêu cầu tương thích.

## 2. Bốn kiểu RPC trong gRPC

gRPC định nghĩa bốn kiểu method:

| Kiểu RPC | Client gửi | Server trả | Ví dụ |
| --- | --- | --- | --- |
| Unary | Một request | Một response | Lấy hồ sơ người dùng |
| Server streaming | Một request | Một stream response | Theo dõi trạng thái xử lý |
| Client streaming | Một stream request | Một response | Gửi nhiều mẫu telemetry |
| Bidirectional streaming | Một stream request | Một stream response | Đồng bộ dữ liệu hai chiều |

### 2.1. Unary RPC

Client gửi một message và nhận một message:

```protobuf
rpc SayHello (HelloRequest) returns (HelloReply);
```

Đây là kiểu gần với lời gọi hàm thông thường nhất. Dù có một request/response, nó vẫn đi qua HTTP/2 stream và gRPC framing.

### 2.2. Server streaming RPC

Client gửi một request, server trả về nhiều message:

```protobuf
rpc WatchStatus (WatchRequest) returns (stream StatusUpdate);
```

Ví dụ client yêu cầu theo dõi một job, server gửi từng thay đổi trạng thái. RPC chỉ hoàn tất khi server kết thúc stream và gửi status cuối cùng.

### 2.3. Client streaming RPC

Client gửi nhiều message, server tổng hợp và trả một response:

```protobuf
rpc UploadSamples (stream Sample) returns (UploadSummary);
```

Ví dụ thiết bị gửi nhiều mẫu đo trong một lần gọi RPC. Server có thể xử lý từng message khi nhận và chỉ trả summary khi client kết thúc phần gửi.

### 2.4. Bidirectional streaming RPC

Cả client và server đều gửi nhiều message trong cùng một RPC:

```protobuf
rpc Chat (stream ChatMessage) returns (stream ChatMessage);
```

Hai hướng stream hoạt động độc lập. Client và server có thể đọc/ghi xen kẽ theo logic ứng dụng; thứ tự message trong từng hướng được giữ theo stream.

**Hệ quả đối với proxy:** một streaming RPC có thể tồn tại lâu và mang nhiều message sau khi đã thiết lập. Nginx chọn upstream khi xử lý RPC, nhưng không thể chuyển một stream đang chạy dở sang backend khác mà vẫn giữ nguyên trạng thái hội thoại.

## 3. HTTP/2 cung cấp nền tảng vận chuyển cho gRPC

gRPC truyền thống được ánh xạ lên HTTP/2. Các khái niệm chính:

- **Connection:** kết nối HTTP/2 giữa hai endpoint, thường được bảo vệ bằng TLS khi giao tiếp qua mạng.
- **Stream:** luồng logic hai chiều trong một connection. Một RPC gRPC thường sử dụng một HTTP/2 stream.
- **HEADERS frame:** mang pseudo-header và metadata.
- **DATA frame:** mang các byte của gRPC message.
- **Trailing HEADERS:** kết thúc RPC và mang kết quả gRPC.
- **Multiplexing:** nhiều stream có thể đồng thời hoạt động trên một HTTP/2 connection.
- **Flow control:** điều tiết lượng dữ liệu đang truyền để tránh bên nhận bị quá tải.

```mermaid
sequenceDiagram
    participant C as gRPC client
    participant N as Nginx
    participant G as gRPC server
    C->>N: HTTP/2 HEADERS (POST, path, content-type)
    C->>N: HTTP/2 DATA (gRPC message)
    N->>G: HTTP/2 HEADERS + DATA
    G-->>N: HTTP/2 HEADERS (initial metadata)
    G-->>N: HTTP/2 DATA (response message)
    G-->>N: Trailing HEADERS (grpc-status)
    N-->>C: HTTP/2 response + trailers
```

Nginx nhận HTTP/2 connection từ client và tạo đường upstream tới gRPC server. Đây là hai chặng kết nối riêng; Nginx xử lý việc chuyển tiếp RPC giữa chúng.

### 3.1. Một HTTP/2 connection có thể mang nhiều RPC

Ví dụ một client tạo channel tới `api.example.test` và gọi đồng thời ba RPC. Chúng có thể nằm trên các stream khác nhau của cùng HTTP/2 connection:

```text
HTTP/2 connection
  ├── Stream 1: /helloworld.Greeter/SayHello
  ├── Stream 3: /catalog.Catalog/GetItem
  └── Stream 5: /orders.OrderService/GetOrder
```

Mỗi stream có lifecycle, metadata, message và status riêng. Khi một RPC hoàn tất, stream đó kết thúc; connection có thể tiếp tục phục vụ RPC khác.

**Không đồng nhất stream với connection:** một connection không phải chỉ có một RPC. Cũng không đồng nhất một RPC với một message: streaming RPC có thể mang nhiều message trên cùng stream.

### 3.2. HTTP/2 không tự bảo đảm gRPC thành công

Client và server cần thống nhất:

- HTTP/2 hoạt động ở cả hai đầu.
- TLS/ALPN đúng nếu dùng HTTP/2 qua TLS.
- Đúng service/method path.
- Đúng content type gRPC.
- Message framing và serialization phù hợp.
- Trailers được chuyển tiếp để client nhận gRPC status.

Một HTTP/2 connection có thể thiết lập thành công nhưng RPC vẫn lỗi vì method không tồn tại, protobuf không tương thích, authorization thất bại, deadline hết hoặc backend không sẵn sàng.

## 4. Một gRPC request trông như thế nào trên HTTP/2?

Một RPC thông thường được biểu diễn bằng request HTTP/2 với các pseudo-header và metadata. Ví dụ khái niệm:

```http
:method: POST
:scheme: https
:path: /helloworld.Greeter/SayHello
:authority: api.example.test
te: trailers
content-type: application/grpc
grpc-timeout: 3S
authorization: Bearer <token>
```

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `:method: POST` | gRPC dùng HTTP POST cho RPC |
| `:path` | Đường dẫn chứa tên service và method |
| `:authority` | Authority/host đích của request |
| `te: trailers` | Báo khả năng xử lý trailers |
| `content-type: application/grpc` | Nhận diện payload gRPC |
| `grpc-timeout` | Thời lượng deadline/timeout mà client truyền |
| `authorization` | Metadata xác thực, nếu ứng dụng sử dụng |

`:path` thường có dạng:

```text
/<package>.<Service>/<Method>
```

Ví dụ:

```text
/helloworld.Greeter/SayHello
/catalog.Catalog/GetItem
/orders.OrderService/CreateOrder
```

Tên path có phân biệt chữ hoa/thường. Nếu Nginx định tuyến theo prefix, phải viết đúng tên package/service và tránh để request gRPC rơi vào location xử lý HTTP/JSON không tương thích.

### 4.1. Message gRPC được đóng khung như thế nào?

Mỗi gRPC message được đóng gói với một header 5 byte:

```text
+------------------+--------------------------+
| Compressed flag  | Message length           |
| 1 byte           | 4 bytes, big-endian      |
+------------------+--------------------------+
| Serialized message payload                    |
+------------------------------------------------+
```

- Byte đầu chỉ ra message có nén hay không.
- Bốn byte tiếp theo chứa độ dài payload.
- Phần sau là message đã serialize, mặc định thường là protobuf.

Các message đã đóng khung được truyền trong HTTP/2 DATA frames. Một message gRPC có thể bị chia thành nhiều DATA frame; ranh giới frame HTTP/2 không nhất thiết trùng với ranh giới message gRPC.

Nginx gRPC module chuyển tiếp protocol ở tầng HTTP/2; nó không giải mã các trường protobuf để gọi logic nghiệp vụ.

### 4.2. Response và trailer chứa kết quả RPC

Response có thể bắt đầu bằng:

```http
:status: 200
content-type: application/grpc
```

Sau đó server gửi DATA chứa message, rồi kết thúc bằng trailing HEADERS:

```http
grpc-status: 0
grpc-message:
```

`grpc-status: 0` nghĩa là RPC thành công. Một số mã gRPC status thường gặp:

| Mã | Tên | Ý nghĩa thường gặp |
| --- | --- | --- |
| 0 | `OK` | Thành công |
| 1 | `CANCELLED` | RPC bị hủy |
| 3 | `INVALID_ARGUMENT` | Tham số không hợp lệ |
| 4 | `DEADLINE_EXCEEDED` | Deadline đã hết |
| 5 | `NOT_FOUND` | Không tìm thấy tài nguyên |
| 7 | `PERMISSION_DENIED` | Không đủ quyền |
| 8 | `RESOURCE_EXHAUSTED` | Hết quota/tài nguyên |
| 13 | `INTERNAL` | Lỗi nội bộ |
| 14 | `UNAVAILABLE` | Dịch vụ tạm thời không khả dụng |
| 16 | `UNAUTHENTICATED` | Chưa xác thực hoặc thông tin xác thực không hợp lệ |

**HTTP status và gRPC status là hai lớp khác nhau.** Một RPC có thể trả HTTP `:status 200` nhưng trailer `grpc-status: 14` (UNAVAILABLE), nghĩa là giao thức HTTP/2 đã mang được response nhưng thao tác RPC thất bại. Không chỉ nhìn cột HTTP status trong access log để kết luận RPC thành công.

## 5. Nginx và mô-đun ngx_http_grpc_module

`ngx_http_grpc_module` cho phép Nginx chuyển tiếp request tới gRPC server. Mô-đun này được giới thiệu trong Nginx **1.13.10** và yêu cầu mô-đun HTTP/2 `ngx_http_v2_module`.

Điều đó có nghĩa:

- Nginx phải có HTTP/2 module trong binary.
- Client-facing listener phải chấp nhận HTTP/2.
- Nginx dùng `grpc_pass` để gửi request tới gRPC backend.
- Các directive liên quan dùng tiền tố `grpc_`, chẳng hạn `grpc_set_header`, `grpc_read_timeout` và `grpc_next_upstream`.
- `grpc_pass` thay cho `proxy_pass` khi proxy gRPC.

### 5.1. Kiểm tra build và phiên bản

Chạy:

```bash
nginx -v
nginx -V
nginx -t
```

Trong output `nginx -V`, kiểm tra build arguments có hỗ trợ HTTP/2, thường là `--with-http_v2_module`. Gói Nginx của distribution có thể đã bật module sẵn; không cần tự build lại nếu binary hiện tại đã hỗ trợ.

Nếu Nginx báo `unknown directive "grpc_pass"`, hãy kiểm tra binary có gRPC module hay không, phiên bản/build và package được cài. Nếu báo lỗi HTTP/2 directive/listener, kiểm tra `ngx_http_v2_module` và cú pháp theo phiên bản.

### 5.2. Bật HTTP/2 ở listener client-facing

Với Nginx hiện hành, có thể dùng:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;
}
```

`http2 on;` được giới thiệu từ Nginx 1.25.1. Trên các phiên bản cũ hơn, cú pháp phổ biến là:

```nginx
server {
    listen 443 ssl http2;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;
}
```

Chọn cú pháp tương ứng với binary thực tế, không chép cả hai kiểu vào cùng cấu hình chỉ để thử. Khi dùng TLS, client và Nginx thương lượng HTTP/2 qua ALPN; certificate phải hợp lệ cho hostname.

### 5.3. HTTP/2 cleartext trong mạng nội bộ

HTTP/2 cũng có thể được dùng không TLS trong một số môi trường nội bộ bằng prior knowledge/h2c. Ví dụ listener loopback trong lab:

```nginx
server {
    listen 127.0.0.1:50052;
    http2 on;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
```

Đây là cấu hình demo cho mạng loopback. Không mở gRPC cleartext ra mạng công cộng nếu không có lớp bảo vệ phù hợp; giao tiếp service-to-service qua mạng không tin cậy nên dùng TLS hoặc mTLS.

## 6. grpc_pass: chuyển request tới gRPC backend

Cú pháp cơ bản:

```nginx
location / {
    grpc_pass grpc://127.0.0.1:50051;
}
```

`grpc_pass` chấp nhận địa chỉ IP, hostname, cổng, UNIX-domain socket hoặc một upstream server group. Có thể viết rõ scheme:

- `grpc://`: gRPC upstream không mã hóa TLS.
- `grpcs://`: gRPC upstream qua SSL/TLS.

Ví dụ dùng upstream group:

```nginx
upstream greeter_backend {
    server 10.0.1.11:50051;
    server 10.0.1.12:50051;
}

server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;
    }
}
```

Nginx dùng upstream group để chọn backend theo cơ chế load balancing của upstream HTTP. Nếu không khai thuật toán khác, round robin là cơ chế mặc định. Mỗi RPC được định tuyến tới một backend; một streaming RPC đã bắt đầu sẽ tiếp tục trên backend được chọn cho stream đó.

### 6.1. grpc_pass khác proxy_pass

| Directive | Giao thức xử lý | Mục đích |
| --- | --- | --- |
| `proxy_pass` | HTTP proxy thông thường | Chuyển request HTTP tới web/API backend |
| `grpc_pass` | gRPC qua HTTP/2 | Chuyển tiếp RPC, metadata và trailers |
| `fastcgi_pass` | FastCGI | Chuyển request tới FastCGI application |
| `uwsgi_pass` | uWSGI protocol | Chuyển request tới uWSGI server |

Không dùng `proxy_pass` chỉ vì gRPC cũng có HTTP headers. Proxy HTTP thông thường không tự xử lý đầy đủ framing, trailers và các quy ước gRPC. Dùng đúng `grpc_pass` để Nginx xử lý giao thức theo module tương ứng.

### 6.2. Định tuyến theo service và method path

Một gRPC method có path:

```text
/helloworld.Greeter/SayHello
```

Có thể định tuyến theo service prefix:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /catalog.Catalog/ {
    grpc_pass grpc://catalog_backend;
}

location /orders.OrderService/ {
    grpc_pass grpc://orders_backend;
}
```

Nếu dùng `location /` để chuyển tất cả request vào một backend, các service khác cũng có thể bị gửi nhầm. Khi Nginx đồng thời phục vụ web/REST và gRPC, hãy thiết kế location rõ ràng để không chuyển JSON request sang gRPC backend hoặc ngược lại.

### 6.3. Đường dẫn gRPC phân biệt chữ hoa/thường

Tên package, service và method trong `:path` phải khớp với định nghĩa API. Ví dụ:

```text
/helloworld.Greeter/SayHello
/helloworld.Greeter/sayHello
```

Hai path trên không mặc định tương đương. Nếu Nginx location prefix hoặc rule rewrite làm thay đổi path, backend có thể trả UNIMPLEMENTED hoặc lỗi định tuyến. Tránh rewrite path gRPC trừ khi đã kiểm thử contract cụ thể.

## 7. Cấu hình metadata và header cho gRPC

gRPC metadata được biểu diễn bằng HTTP/2 headers và trailers. Metadata thường chứa thông tin xác thực, tracing, request ID, tenant hoặc dữ liệu điều khiển ứng dụng.

Nginx dùng `grpc_set_header` để định nghĩa hoặc ghi đè header gửi tới gRPC server:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;

    grpc_set_header X-Request-ID $request_id;
    grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    grpc_set_header X-Forwarded-Proto $scheme;
    grpc_set_header Authorization $http_authorization;
}
```

Ví dụ trên truyền request ID, thông tin forwarding và Authorization nếu request có header đó. Backend gRPC có thể đọc các giá trị này như metadata theo API của ngôn ngữ đang dùng.

### 7.1. Metadata không phải dữ liệu protobuf

Phân biệt:

- **Message payload:** dữ liệu ứng dụng được serialize (thường protobuf) và nằm trong gRPC message.
- **Initial metadata:** HTTP/2 headers gửi khi bắt đầu RPC.
- **Trailing metadata:** HTTP/2 trailers gửi khi kết thúc RPC.
- **gRPC status:** kết quả RPC, thường ở trailer `grpc-status`.

Không đặt mọi dữ liệu nghiệp vụ vào header. Header/metadata có giới hạn kích thước; payload lớn nên dùng message body theo thiết kế API.

### 7.2. Quy tắc tên metadata

Tên custom metadata thường dùng ASCII chữ thường, số và dấu `-`, `_`, `.` theo quy tắc gRPC. Tên bắt đầu bằng `grpc-` được dành riêng cho protocol; ứng dụng không tự đặt tên metadata bắt đầu bằng prefix này.

Metadata nhị phân có hậu tố `-bin`. Runtime gRPC chịu trách nhiệm mã hóa/giải mã theo quy tắc của giao thức. Nginx chuyển tiếp header, không phải nơi để tự viết logic serialize protobuf.

### 7.3. Cẩn thận với header kế thừa

`grpc_set_header` được kế thừa từ context cha **chỉ khi context hiện tại không khai báo `grpc_set_header` nào**. Khi thêm một header ở location, hãy kiểm tra các header khác có còn được áp dụng như mong muốn không.

Ví dụ:

```nginx
server {
    grpc_set_header X-Request-ID $request_id;
    grpc_set_header X-Forwarded-Proto $scheme;

    location /helloworld.Greeter/ {
        grpc_set_header Authorization $http_authorization;
        grpc_pass grpc://greeter_backend;
    }
}
```

Ở location có `grpc_set_header Authorization`, không nên mặc định rằng hai header ở server level vẫn được kế thừa. Cách dễ kiểm soát là khai báo đầy đủ bộ metadata cần thiết tại location hoặc dùng snippet include thống nhất.

### 7.4. Không tin metadata do client tự khai một cách mù quáng

Client có thể gửi các header tùy chỉnh. Backend phải xác thực token, kiểm tra quyền và kiểm tra dữ liệu tenant/identity theo chính sách. Nginx có thể chuẩn hóa hoặc ghi đè metadata, nhưng header như `X-User-ID` không tự chứng minh người dùng đã được xác thực.

Không ghi Authorization, token, cookie hoặc dữ liệu nhạy cảm vào access log. Chỉ log request ID và metadata không nhạy cảm cần cho tracing.
## 8. gRPC qua TLS: client tới Nginx và Nginx tới backend

Có thể mã hóa từng chặng độc lập:

```text
gRPC client --HTTP/2 + TLS--> Nginx
Nginx       --gRPC + TLS----> Backend
```

Client-facing TLS và upstream TLS có cấu hình riêng. Certificate của Nginx bảo vệ client→Nginx; certificate của backend bảo vệ Nginx→backend.

### 8.1. Client dùng HTTPS/HTTP2 tới Nginx

Ví dụ public server:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;
    }
}
```

Client dùng TLS và thương lượng ALPN `h2`. Nếu client chỉ kết nối HTTP/1.1, gRPC native không thể hoạt động trên đường này như một request HTTP/1.1 thông thường.

### 8.2. Nginx dùng TLS tới gRPC upstream

Dùng `grpcs://`:

```nginx
upstream secure_grpc_backend {
    server grpc-01.internal.example:50051;
    server grpc-02.internal.example:50051;
}

location /helloworld.Greeter/ {
    grpc_pass grpcs://secure_grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    grpc_ssl_verify_depth 2;
}
```

Các directive quan trọng:

| Directive | Tác dụng |
| --- | --- |
| `grpc_pass grpcs://...` | Dùng TLS khi kết nối gRPC upstream |
| `grpc_ssl_server_name on` | Gửi SNI trong TLS handshake tới backend |
| `grpc_ssl_name` | Đặt hostname dùng cho SNI và xác minh certificate |
| `grpc_ssl_verify on` | Bật xác minh certificate backend |
| `grpc_ssl_trusted_certificate` | Chỉ định CA tin cậy |
| `grpc_ssl_verify_depth` | Giới hạn độ sâu chain certificate |

Theo tài liệu Nginx, `grpc_ssl_verify` mặc định là **off**, và `grpc_ssl_server_name` mặc định cũng **off**. Khi dùng gRPC TLS upstream trong môi trường production, phải chủ động bật xác minh certificate và SNI theo PKI của hệ thống. Chỉ mã hóa kết nối nhưng không xác minh danh tính backend vẫn để lại nguy cơ kết nối nhầm endpoint.

### 8.3. Mutual TLS tới backend

Nếu backend yêu cầu client certificate, Nginx có thể cung cấp:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpcs://grpc.internal.example:50051;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    grpc_ssl_certificate     /etc/nginx/certs/nginx-client.pem;
    grpc_ssl_certificate_key /etc/nginx/certs/nginx-client.key;
}
```

Certificate/key trong ví dụ là thông tin danh tính của Nginx khi kết nối backend; cần được CA nội bộ cấp và backend tin cậy. Bảo vệ private key, phân quyền đọc file và có quy trình rotation. mTLS upstream không thay xác thực người dùng ở tầng gRPC; hai lớp xác thực phục vụ các đối tượng khác nhau.

## 9. Timeout, deadline và streaming

gRPC có deadline ở cấp RPC. Client cho biết nó sẵn sàng chờ tới khi nào; nếu thời hạn hết, client có thể kết thúc RPC với `DEADLINE_EXCEEDED`.

Nginx có các timeout của kết nối và truyền dữ liệu tới upstream:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 90s;
}
```

### 9.1. Ba timeout của Nginx có ý nghĩa khác nhau

| Directive | Điều khiển | Không có nghĩa |
| --- | --- | --- |
| `grpc_connect_timeout` | Thời gian thiết lập kết nối tới gRPC upstream | Deadline tổng của RPC |
| `grpc_send_timeout` | Khoảng chờ giữa các lần ghi dữ liệu request tới upstream | Tổng thời gian upload toàn bộ stream |
| `grpc_read_timeout` | Khoảng chờ giữa các lần đọc dữ liệu response từ upstream | Tổng thời gian RPC phải kết thúc |

Giá trị mặc định của `grpc_connect_timeout` là 60 giây; `grpc_send_timeout` và `grpc_read_timeout` cũng mặc định 60 giây theo tài liệu module. Giá trị connect timeout thực tế thường không thể vượt 75 giây.

### 9.2. grpc_read_timeout không phải deadline toàn bộ stream

Với server streaming, server có thể gửi một message mỗi 20 giây trong nhiều phút. Nếu `grpc_read_timeout 60s`, các lần đọc vẫn có dữ liệu trong khoảng cho phép; tổng thời gian stream có thể dài hơn 60 giây.

Nếu backend im lặng quá thời gian đọc cho phép, Nginx đóng kết nối upstream. Vì vậy:

- Streaming API cần thiết kế heartbeat/message cadence nếu có khoảng im lặng dài.
- Timeout cần phù hợp với workload và network idle policy.
- Không đặt timeout cực lớn chỉ để che backend bị treo.
- Client deadline vẫn cần được đặt ở tầng ứng dụng.

### 9.3. Deadline gRPC khác timeout của Nginx

Header `grpc-timeout` truyền thời lượng client sẵn sàng chờ, với đơn vị như giờ, phút, giây, mili giây, micro giây hoặc nano giây. Ví dụ `3S` nghĩa là ba giây.

Nginx `grpc_read_timeout` không tự tạo deadline nghiệp vụ và không thay thế deadline do gRPC client đặt. Backend cần đọc deadline/cancellation từ gRPC runtime và dừng công việc khi RPC bị hủy nếu có thể.

Một request có thể kết thúc ở client với `DEADLINE_EXCEEDED` trong khi server đã hoàn tất tác dụng phụ nhưng response tới quá muộn. Đối với thao tác ghi dữ liệu, ứng dụng cần idempotency và xử lý trạng thái giao dịch bất định; không giả định timeout nghĩa là backend chưa thực hiện.

### 9.4. Streaming làm thay đổi cách tính tài nguyên

Một RPC streaming có thể giữ stream và tài nguyên lâu hơn unary call. Cần đo:

- Số RPC đang hoạt động và số stream đồng thời.
- Thời gian sống trung bình/p95 của stream.
- Tần suất message và kích thước message.
- Flow control, buffer và backpressure.
- Số kết nối tới backend, CPU và memory.
- Số stream bị hủy do client disconnect hoặc deadline.
- Tỷ lệ timeout ở Nginx và gRPC status tại ứng dụng.

Nginx không thể cân bằng lại một stream đang chạy dở sang backend khác. Nếu cần phục hồi sau mất kết nối, client và ứng dụng phải có cơ chế reconnect, resume token, offset hoặc replay theo thiết kế nghiệp vụ.

## 10. Retry và load balancing cho gRPC

Có thể khai báo nhiều backend:

```nginx
upstream greeter_pool {
    server 10.0.1.11:50051 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:50051 max_fails=2 fail_timeout=10s;
    server 10.0.1.13:50051 backup;
}

server {
    listen 443 ssl;
    http2 on;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_pool;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

Nginx chọn backend theo upstream policy. Round robin là mặc định; có thể sử dụng các tham số/thuật toán upstream được hỗ trợ như `weight`, `backup` hoặc `least_conn` theo nhu cầu.

### 10.1. Retry gRPC cần đặc biệt cẩn thận

gRPC request dùng HTTP POST. Nginx không biết một RPC method cụ thể chỉ đọc dữ liệu hay tạo side effect. Theo mặc định, request method không idempotent như POST không được chuyển sang peer khác **sau khi request đã được gửi tới upstream**, trừ khi bật `non_idempotent`.

Ví dụ:

```nginx
grpc_next_upstream error timeout;
```

Cấu hình này cho phép thử upstream khác khi gặp lỗi/timeout theo điều kiện, nhưng không mặc định mở retry POST sau khi request đã gửi. Không nên tùy tiện thêm:

```nginx
# Chỉ bật nếu backend có hợp đồng idempotency/dedup rõ ràng:
grpc_next_upstream error timeout non_idempotent;
```

Nếu RPC tạo đơn hàng hoặc chuyển tiền, retry sau khi backend đã commit nhưng response bị mất có thể thực hiện side effect lần thứ hai. Cần idempotency key, dedup dùng chung và logic nghiệp vụ đảm bảo an toàn.

### 10.2. Retry không cứu được stream đã gửi response

Nginx chỉ có thể chuyển request sang upstream khác khi chưa gửi dữ liệu response tới client. Nếu server streaming đã gửi nhiều message rồi kết nối bị lỗi, Nginx không thể âm thầm chuyển phần còn lại sang server khác và giữ nguyên một RPC nhất quán.

Hãy thiết kế client retry/reconnect ở tầng gRPC khi phù hợp, có resume/dedup cho streaming và tôn trọng deadline. Retry ở client, Nginx và service mesh có thể nhân số lần gọi; cần giới hạn tổng retry budget.

### 10.3. gRPC status không giống upstream HTTP status trong retry

`grpc_next_upstream http_503` xét **HTTP status 503** mà upstream trả về. Nó không đồng nghĩa với gRPC trailer `grpc-status: 14` (UNAVAILABLE). Trong giao thức gRPC, response bình thường có thể là HTTP 200 nhưng trailer báo lỗi.

Vì vậy, không giả định `grpc_next_upstream http_503` sẽ retry mọi RPC có status UNAVAILABLE. Hãy phân biệt lỗi kết nối/HTTP upstream với status gRPC ở trailer và thiết kế retry policy ở client hoặc tầng hiểu gRPC status khi cần.

### 10.4. Health check và backend readiness

Nginx upstream có thể dùng cơ chế passive failure như `max_fails` và `fail_timeout` để hạn chế peer có lỗi. Nhưng gRPC có health checking protocol riêng, ví dụ `grpc.health.v1.Health/Check`.

Không mặc định rằng Nginx OSS sẽ tự gọi gRPC health method cho mọi backend chỉ vì có `grpc_pass`. Dùng health probe của nền tảng hoặc công cụ phù hợp, quản lý readiness/draining của server và theo dõi RPC error rate. Khi một backend đang shutdown, cần ngừng nhận RPC mới và cho streaming RPC hiện tại kết thúc theo graceful shutdown.

## 11. gRPC status, HTTP error và xử lý lỗi trong Nginx

Một gRPC response thường có HTTP status 200, còn kết quả RPC ở `grpc-status` trailer. Ví dụ:

```text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 14
grpc-message = upstream temporarily unavailable
```

Ở đây HTTP/2 response được gửi đúng định dạng gRPC, nhưng RPC thất bại với UNAVAILABLE.

### 11.1. grpc_intercept_errors xử lý HTTP status, không phải gRPC trailer

Directive:

```nginx
grpc_intercept_errors on;
```

cho phép Nginx intercept response từ gRPC upstream có HTTP status từ 300 trở lên để xử lý qua `error_page`. Mặc định directive này là `off`.

Nó không có nghĩa Nginx tự diễn giải mọi giá trị `grpc-status` trong trailing HEADERS rồi chuyển thành trang lỗi HTML. Một RPC có HTTP 200 và gRPC status 14 vẫn là response HTTP 200 ở lớp HTTP.

### 11.2. Không dùng error_page HTML cho native gRPC một cách máy móc

gRPC client mong đợi HTTP/2 response với content type và trailer phù hợp. Nếu Nginx thay response lỗi bằng một trang HTML, client có thể nhận lỗi protocol hoặc trạng thái không như mong muốn.

Với native gRPC:

- Để backend trả gRPC status hợp lệ.
- Dùng Nginx xử lý lỗi transport/HTTP ở đúng lớp.
- Dùng client/app metrics để phân biệt gRPC status.
- Nếu muốn chuyển lỗi thành JSON/HTML cho browser, đó là một API gateway/translation layer có thiết kế riêng, không chỉ bật `error_page`.

### 11.3. HTTP 404 và UNIMPLEMENTED không phải cùng một mã

Nếu method path sai, backend có thể trả gRPC status `UNIMPLEMENTED` trong trailer. Nếu Nginx location không khớp hoặc request bị gửi sang web server khác, client có thể nhận HTTP 404. Hai trường hợp có nguyên nhân khác nhau:

- HTTP 404: cần kiểm tra virtual host, location, route và Nginx.
- gRPC UNIMPLEMENTED: cần kiểm tra package/service/method path, server registration và version API.

## 12. gRPC-Web không phải native gRPC

Native gRPC client dùng HTTP/2 và trailers. Trình duyệt JavaScript không cung cấp đầy đủ API socket/HTTP2 như gRPC native, vì vậy gRPC-Web sử dụng một giao thức/biểu diễn tương thích browser riêng.

Cần phân biệt:

| Công nghệ | Đặc điểm |
| --- | --- |
| Native gRPC | gRPC trên HTTP/2, hỗ trợ các kiểu RPC theo client/runtime |
| gRPC-Web | Biến thể dành cho browser, có quy ước framing/trailer riêng và giới hạn streaming theo implementation |
| HTTP REST/JSON | HTTP API thông thường, dễ gọi trực tiếp từ browser |
| WebSocket | Kênh hai chiều riêng, không tự trở thành gRPC |

`ngx_http_grpc_module` phục vụ native gRPC qua HTTP/2; **không tự động chuyển gRPC-Web thành native gRPC**. Nếu browser cần gRPC-Web, dùng proxy/adapter hỗ trợ giao thức đó (chẳng hạn Envoy với cấu hình gRPC-Web) hoặc cung cấp API HTTP phù hợp.

## 13. Nginx nhận gRPC nhưng backend dùng giao thức nào?

Một topology phổ biến:

```text
Native gRPC client
    |
    | HTTP/2 + TLS
    v
Nginx edge
    |
    | gRPC over HTTP/2 (cleartext hoặc TLS)
    v
gRPC backend
```

Nginx cần gRPC module và HTTP/2 module. Backend cũng cần server gRPC nói cùng protocol. Nginx không chuyển gRPC thành JSON/REST và không thay đổi protobuf schema.

### 13.1. HTTP/3 ở edge không có nghĩa gRPC module tự chạy trên HTTP/3

Mô-đun `ngx_http_grpc_module` dựa trên HTTP/2 module và gRPC protocol mapping trên HTTP/2. Không suy ra rằng bật HTTP/3/QUIC listener sẽ tự biến `grpc_pass` thành gRPC-over-HTTP/3.

Nếu một CDN nhận HTTP/3 từ browser rồi kết nối origin bằng HTTP/2, Nginx origin chỉ cần hỗ trợ protocol trên chặng CDN→origin. Với native gRPC, bảo đảm HTTP/2 trên chặng gRPC thực tế.

### 13.2. TLS termination ở Nginx và TLS tới backend

Có thể kết thúc TLS ở Nginx rồi chuyển gRPC không mã hóa tới backend trong mạng nội bộ được bảo vệ. Tuy nhiên, nếu traffic backend đi qua mạng không tin cậy hoặc cần xác thực workload, nên dùng `grpcs://` với xác minh certificate/mTLS.

Header `X-Forwarded-Proto` chỉ mô tả scheme client-facing; nó không mã hóa chặng Nginx→backend.
## 14. Quan sát và logging cho gRPC

Access log Nginx vẫn hữu ích để quan sát HTTP request, backend được chọn và latency. Ví dụ:

```nginx
log_format grpc_access
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'remote="$remote_addr" '
    'method="$request_method" uri="$request_uri" '
    'http_status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/grpc-access.log grpc_access;
```

Các biến giúp trả lời:

- Request tới Nginx từ đâu?
- Method path nào được gọi?
- Nginx chọn backend nào?
- Upstream HTTP status là gì?
- Kết nối và response mất bao lâu?
- Nginx trả HTTP status cuối cùng nào?

### 14.1. HTTP access log không tự cho biết grpc-status

Nếu access log ghi `http_status=200`, điều đó chưa chứng minh RPC có `grpc-status=0`. gRPC status nằm trong trailer, và Nginx access log HTTP thông thường không nên được xem là nguồn duy nhất để phân loại kết quả RPC.

Cần kết hợp:

- Metrics từ gRPC server/client theo service/method/status.
- Distributed tracing với trace ID truyền qua metadata.
- Log ứng dụng chứa gRPC status và error detail đã được lọc.
- Nginx access/error log để chẩn đoán HTTP transport, upstream và latency.
- Công cụ kiểm tra gRPC như `grpcurl` hoặc health probe.

Không log payload protobuf mặc định; payload có thể chứa dữ liệu cá nhân, token hoặc thông tin nghiệp vụ nhạy cảm.

### 14.2. Request ID và tracing metadata

Nginx có thể thêm ID:

```nginx
location / {
    grpc_pass grpc://greeter_backend;
    grpc_set_header X-Request-ID $request_id;
}
```

Backend cần đọc và gắn ID vào log/tracing. Trong hệ thống distributed tracing, có thể truyền metadata theo chuẩn tracing của tổ chức (ví dụ trace context), nhưng phải bảo đảm các hop không tự ý ghi đè hoặc nhận giá trị không tin cậy.

### 14.3. Đọc error log theo đúng lớp

Một số lỗi cần phân biệt:

| Error/log symptom | Khả năng nguyên nhân |
| --- | --- |
| `connect() failed` | TCP connect tới backend thất bại |
| `upstream timed out` | Timeout kết nối/gửi/đọc theo directive tương ứng |
| `upstream sent invalid header` | Response upstream không hợp lệ với giao thức gRPC |
| TLS certificate verify error | CA, hostname, SNI hoặc certificate chain upstream |
| Client báo HTTP/2 protocol error | HTTP/2 listener, proxy path, protocol mismatch hoặc connection bị đóng |
| HTTP 200 nhưng client báo UNAVAILABLE | Xem gRPC trailer/status và backend health |
| HTTP 404 | Kiểm tra Nginx location và service path |
| UNIMPLEMENTED | Method không tồn tại hoặc server không đăng ký method đó |

## 15. Lab: tạo gRPC server, đặt Nginx ở giữa và gọi bằng grpcurl

Lab dùng Python gRPC server và Nginx HTTP/2 listener trên loopback. Client gọi Nginx, Nginx chuyển request tới backend qua gRPC. Môi trường lab dùng h2c (HTTP/2 cleartext) để giảm bước tạo certificate; chỉ bind loopback và không phơi dịch vụ ra mạng công cộng.

### 15.1. Điều kiện lab

- Python 3.
- Nginx có `ngx_http_v2_module` và `ngx_http_grpc_module`.
- `grpcurl` đã cài.
- Các cổng `127.0.0.1:50051` và `127.0.0.1:50052` còn trống.

Kiểm tra Nginx:

```bash
nginx -v
nginx -V
nginx -t
```

Nếu Nginx không có HTTP/2/gRPC support, dùng bản build/package có các module tương ứng trước khi tiếp tục.

### 15.2. Tạo file hello.proto

Trong một thư mục lab riêng, tạo `hello.proto`:

```protobuf
syntax = "proto3";

package helloworld;

service Greeter {
    rpc SayHello (HelloRequest) returns (HelloReply);
}

message HelloRequest {
    string name = 1;
}

message HelloReply {
    string message = 1;
}
```

Service có một unary RPC `SayHello` để minh họa luồng request/response đơn giản.

### 15.3. Cài Python gRPC tools và sinh code

Tạo virtual environment và cài thư viện:

```bash
python -m venv .venv

# Linux/macOS
. .venv/bin/activate

# Windows PowerShell dùng:
# .venv\Scripts\Activate.ps1

python -m pip install grpcio grpcio-tools
```

Sinh code Python từ proto:

```bash
python -m grpc_tools.protoc \
  -I. \
  --python_out=. \
  --grpc_python_out=. \
  hello.proto
```

Sau bước này có hai file sinh tự động:

```text
hello_pb2.py
hello_pb2_grpc.py
```

### 15.4. Tạo gRPC backend server

Tạo `server.py`:

```python
from concurrent import futures

import grpc

import hello_pb2
import hello_pb2_grpc


class Greeter(hello_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        return hello_pb2.HelloReply(
            message="Hello, " + request.name
        )


def serve():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    hello_pb2_grpc.add_GreeterServicer_to_server(
        Greeter(), server
    )

    # Chỉ nghe loopback cho lab.
    server.add_insecure_port("127.0.0.1:50051")

    server.start()
    print("gRPC backend listening on 127.0.0.1:50051")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
```

Chạy backend trong terminal thứ nhất:

```bash
python server.py
```

Server dùng HTTP/2 cleartext trong loopback lab. Khi triển khai thật, cấu hình TLS/mTLS theo yêu cầu bảo mật và trust boundary.

### 15.5. Cấu hình Nginx làm gRPC reverse proxy

Trong context `http` của Nginx lab, thêm:

```nginx
upstream greeter_backend {
    server 127.0.0.1:50051;
}

log_format grpc_lab
    'status=$status '
    'request="$request" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:50052;
    http2 on;

    server_name grpc-lab.local;

    access_log /var/log/nginx/grpc-lab.log grpc_lab;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;

        grpc_set_header X-Request-ID $request_id;

        grpc_connect_timeout 3s;
        grpc_send_timeout 15s;
        grpc_read_timeout 30s;
    }
}
```

Cấu hình này tạo:

- Listener HTTP/2 cleartext ở `127.0.0.1:50052` để `grpcurl -plaintext` gọi.
- Upstream group `greeter_backend` trỏ tới Python server.
- Location theo service path `/helloworld.Greeter/`.
- `grpc_pass` chuyển gRPC request tới backend.
- Timeout phù hợp cho phép thử unary.

Nếu Nginx cũ dùng cú pháp HTTP/2 listener khác, tham khảo `listen 127.0.0.1:50052 http2;` theo phiên bản. Không thay `grpc_pass` bằng `proxy_pass`.

### 15.6. Kiểm tra và reload Nginx

Chạy:

```bash
sudo nginx -t
sudo nginx -s reload
```

Nếu dùng một Nginx instance riêng hoặc prefix cấu hình riêng, chạy lệnh đúng với instance đó. Không reload nhầm Nginx đang phục vụ production.

### 15.7. Gọi trực tiếp backend để có kết quả đối chứng

Trước tiên gọi backend trực tiếp:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
```

Kết quả mong đợi:

```json
{
  "message": "Hello, Ada"
}
```

Nếu gọi trực tiếp thất bại, xử lý server/proto trước khi điều tra Nginx.

### 15.8. Gọi qua Nginx

Gọi cùng RPC qua listener proxy:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50052 \
  helloworld.Greeter/SayHello
```

Kết quả mong đợi cũng là:

```json
{
  "message": "Hello, Ada"
}
```

Nếu backend trực tiếp hoạt động nhưng gọi qua Nginx thất bại, kiểm tra:

1. Nginx listener có HTTP/2 không.
2. Location có khớp `/helloworld.Greeter/SayHello` không.
3. `grpc_pass` có trỏ đúng upstream không.
4. Backend có nghe đúng địa chỉ/port không.
5. Error log Nginx có lỗi connect/protocol/timeout không.

### 15.9. Kiểm tra metadata và request ID

Thử thêm metadata tùy chỉnh:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -H 'x-client-name: lab' \
  -d '{"name":"Ada"}' \
  127.0.0.1:50052 \
  helloworld.Greeter/SayHello
```

Nginx có thể bổ sung metadata ở phía upstream bằng `grpc_set_header`. Trong môi trường thực, backend cần đọc metadata theo API gRPC của ngôn ngữ đang dùng và xác thực những giá trị liên quan đến danh tính/quyền.

### 15.10. Tái hiện lỗi backend không khả dụng

Dừng Python server, rồi gọi lại qua Nginx. Nginx có thể trả lỗi gateway hoặc status phù hợp với lỗi upstream; kiểm tra error log và access log để phân biệt lỗi connect với gRPC application status.

Khởi động lại backend và thử lại. Phép thử này kiểm tra đường kết nối tới upstream; nó không mô phỏng mọi gRPC status như NOT_FOUND hay PERMISSION_DENIED.

### 15.11. Gọi qua TLS trong production-like setup

Lab loopback dùng h2c. Trong môi trường TLS thật:

- Client gọi hostname Nginx qua TLS và ALPN `h2`.
- Nginx listener có `listen 443 ssl; http2 on;`.
- Nginx dùng `grpc_pass grpcs://...` nếu upstream cũng cần TLS.
- Certificate/SNI/CA của upstream được xác minh.
- Client dùng CA/trust store đúng, không bỏ qua xác minh certificate.

Có thể kiểm tra TLS gRPC bằng `grpcurl` với CA phù hợp (ví dụ `-cacert`) hoặc công cụ client tương đương. Không dùng chế độ bỏ xác minh như một cấu hình production.

## 16. Các lỗi thường gặp khi triển khai gRPC qua Nginx

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `unknown directive "grpc_pass"` | Binary không có gRPC module | Kiểm tra package/build và Nginx version |
| `grpc_pass` tồn tại nhưng HTTP/2 không hoạt động | Thiếu HTTP/2 module hoặc listener không bật H2 | Kiểm tra `ngx_http_v2_module`, `http2 on`/cú pháp listener |
| Client báo protocol error | Client dùng HTTP/1.1 hoặc proxy hop không hỗ trợ HTTP/2 | Kiểm tra ALPN và HTTP/2 ở từng chặng |
| HTTP 404 | Location/path không khớp hoặc request tới sai virtual host | Kiểm tra `:path`, package/service/method và `server_name` |
| gRPC UNIMPLEMENTED | Server không đăng ký method hoặc path sai | Đối chiếu file proto và server registration |
| HTTP 200 nhưng RPC lỗi | Trailer `grpc-status` khác 0 | Xem client verbose, app logs và gRPC metrics |
| gRPC UNAVAILABLE | Backend không sẵn sàng, lỗi kết nối hoặc app trả status | Kiểm tra upstream, health, deadline và error logs |
| DEADLINE_EXCEEDED | Deadline client hết hoặc xử lý backend quá lâu | Kiểm tra deadline, latency từng hop và cancellation |
| TLS handshake error upstream | CA/SNI/hostname/certificate không khớp | Cấu hình `grpc_ssl_*` và PKI đúng |
| Certificate backend không được xác minh | `grpc_ssl_verify` mặc định off | Bật verify, trusted CA và hostname phù hợp |
| Streaming bị đóng sau thời gian im lặng | `grpc_read_timeout` ngắn hoặc idle timeout ở hop khác | Điều chỉnh timeout, heartbeat và client deadline |
| Request body lớn bị lỗi | Flow control, giới hạn message, backend memory hoặc network | Kiểm tra message size/flow control ở gRPC runtime và buffer |
| Metadata biến mất sau khi sửa location | `grpc_set_header` không kế thừa theo cách dự đoán | Khai báo đầy đủ bộ header trong location hoặc include snippet |
| Backend nhận Host/authority sai | Cấu hình host/authority không phù hợp | Kiểm tra `grpc_set_header` và backend virtual host |
| Nginx retry không chuyển sang backend khác | Không còn peer, không đủ tries/time hoặc request POST đã gửi | Xem `grpc_next_upstream` và giới hạn retry |
| Streaming RPC không failover giữa chừng | Stream đã bắt đầu gửi response | Thiết kế reconnect/resume ở client/app |
| gRPC-Web client không kết nối được | Nginx gRPC module không dịch gRPC-Web | Dùng adapter/gateway hỗ trợ gRPC-Web |
| gRPC health check báo lỗi dù port mở | TCP accept không chứng minh health RPC thành công | Gọi `grpc.health.v1.Health/Check` bằng probe phù hợp |
| Access log báo HTTP 200 nhưng người dùng thấy lỗi | Log HTTP không thể hiện gRPC trailer status | Thu thập gRPC status từ client/backend telemetry |
| Backend trực tiếp chạy nhưng qua Nginx lỗi | Sai listener, location, grpc_pass, TLS hoặc network policy | Tách phép thử direct và proxied, đọc error log |

## 17. Checklist triển khai gRPC production

1. **Kiểm tra build:** Nginx có `ngx_http_grpc_module` và `ngx_http_v2_module`.
2. **Bật HTTP/2 đúng listener:** TLS/ALPN `h2` cho client-facing gRPC.
3. **Định tuyến đúng service path:** location phải khớp `/<package>.<Service>/<Method>`.
4. **Dùng `grpc_pass`:** không thay bằng `proxy_pass` cho native gRPC.
5. **Chọn upstream scheme:** `grpc://` cho chặng nội bộ không TLS được bảo vệ; `grpcs://` khi cần TLS.
6. **Bảo vệ TLS:** bật xác minh certificate upstream, CA và SNI; dùng mTLS khi cần.
7. **Kiểm soát metadata:** chỉ chuyển tiếp header cần thiết, xác thực Authorization và không tin metadata danh tính do client tự khai.
8. **Thiết kế timeout:** tách connect/send/read timeout của Nginx với deadline RPC của client.
9. **Xử lý streaming:** đo stream duration, heartbeat, flow control và tài nguyên active.
10. **Thiết kế retry:** xem xét HTTP POST, side effect, idempotency, giới hạn tries/time và retry ở client.
11. **Health/readiness:** dùng gRPC health protocol hoặc probe của nền tảng; không chỉ kiểm tra port.
12. **Quan sát đúng status:** log HTTP status và upstream latency; lấy gRPC status từ app/client telemetry.
13. **Kiểm tra browser:** phân biệt native gRPC với gRPC-Web, chọn gateway phù hợp nếu cần.
14. **Kiểm thử nhiều backend:** failover, drain, deadline, backend restart và stream interruption.
15. **Giới hạn bảo mật:** bảo vệ cổng backend, giới hạn quyền truy cập, bảo vệ certificate/private key và log.
16. **Kiểm tra cấu hình:** `nginx -t` và `nginx -T` trước reload; triển khai staging trước production.

## 18. Bài tập vận dụng có đáp án

**Câu 1.** gRPC có phải chỉ là JSON gửi qua HTTP/2 không?

**Đáp án:** Không. gRPC là framework RPC; mặc định thường dùng protobuf để định nghĩa API và serialize message. HTTP/2 cung cấp transport, còn gRPC định nghĩa method, message framing, metadata và status.

**Câu 2.** Vì sao gRPC truyền thống cần HTTP/2?

**Đáp án:** gRPC ánh xạ RPC lên HTTP/2 stream, dùng HEADERS/DATA/trailers và multiplex nhiều RPC trên connection. Native gRPC không phải HTTP/1.1 request thông thường.

**Câu 3.** Một RPC unary dùng một HTTP/2 stream hay một connection riêng?

**Đáp án:** Một RPC thường dùng một stream; nhiều RPC có thể chia sẻ một HTTP/2 connection.

**Câu 4.** Trường `:path` của gRPC có dạng nào?

**Đáp án:** Thông thường `/<package>.<Service>/<Method>`, ví dụ `/helloworld.Greeter/SayHello`.

**Câu 5.** HTTP response trả `:status 200` nhưng client báo UNAVAILABLE. Có mâu thuẫn không?

**Đáp án:** Không. HTTP status 200 là kết quả ở lớp HTTP; gRPC status nằm trong trailer `grpc-status` và có thể khác 0.

**Câu 6.** Vì sao cần `ngx_http_v2_module` khi dùng `ngx_http_grpc_module`?

**Đáp án:** Mô-đun gRPC của Nginx yêu cầu HTTP/2 module để xử lý gRPC transport trên HTTP/2.

**Câu 7.** Nên dùng `proxy_pass` hay `grpc_pass` để chuyển native gRPC?

**Đáp án:** Dùng `grpc_pass` để Nginx xử lý giao thức gRPC, metadata và trailers.

**Câu 8.** Khác biệt giữa `grpc://` và `grpcs://` là gì?

**Đáp án:** `grpc://` dùng gRPC không TLS ở upstream; `grpcs://` dùng TLS. Với upstream TLS, cần xác minh certificate và SNI theo PKI.

**Câu 9.** `grpc_read_timeout 60s` có nghĩa RPC phải kết thúc trong một phút không?

**Đáp án:** Không. Nó giới hạn khoảng chờ giữa các lần đọc response; streaming có thể dài hơn nếu dữ liệu tiếp tục được gửi trong khoảng timeout.

**Câu 10.** Vì sao Nginx không nên tự retry một RPC tạo đơn hàng sau khi request đã gửi?

**Đáp án:** gRPC dùng HTTP POST và Nginx không biết method có side effect hay không. Retry sau khi backend đã commit có thể tạo đơn hàng trùng; cần idempotency/dedup.

**Câu 11.** Một server-streaming RPC đã gửi 10 message rồi backend bị lỗi. Nginx có thể chuyển 10 message tiếp theo sang backend khác không?

**Đáp án:** Không thể trong suốt cùng response sau khi dữ liệu đã gửi tới client. Ứng dụng cần reconnect/resume hoặc xử lý lỗi stream.

**Câu 12.** `grpc_intercept_errors on;` có biến trailer `grpc-status: 14` thành HTTP 503 không?

**Đáp án:** Không. Directive intercept response HTTP status từ 300 trở lên; gRPC status trong trailer là lớp khác.

**Câu 13.** Client dùng gRPC-Web gọi Nginx với `grpc_pass`. Nginx có tự chuyển đổi protocol không?

**Đáp án:** Không. Native gRPC và gRPC-Web khác nhau; cần adapter/gateway hỗ trợ gRPC-Web.

**Câu 14.** Vì sao không thể kết luận RPC thành công từ access log HTTP status 200?

**Đáp án:** gRPC status được gửi trong trailer. Phải xem gRPC status từ client/backend metrics hoặc tracing.

**Câu 15.** Backend TLS có certificate nội bộ nhưng Nginx báo verify error. Nên làm gì?

**Đáp án:** Cài CA nội bộ tin cậy cho Nginx, bật `grpc_ssl_verify on`, bật SNI và đặt `grpc_ssl_name` khớp hostname trên certificate. Không tắt verify để che lỗi trong production.

**Câu 16.** Một HTTP/2 connection có 100 RPC streams đồng thời có nghĩa Nginx chỉ mở một kết nối tới backend không?

**Đáp án:** Không thể suy ra số upstream connection từ số client connection/stream. Client↔Nginx và Nginx↔backend là hai chặng riêng; Nginx chọn upstream và quản lý kết nối theo module/cấu hình.

## 19. Ghi nhớ khi vận hành

Quan hệ giữa ba thành phần có thể tóm tắt:

```text
gRPC
  = RPC methods + message framing + metadata + status
  + HTTP/2 mapping

HTTP/2
  = connection + streams + HEADERS/DATA frames + trailers
  + multiplexing + flow control

ngx_http_grpc_module
  = Nginx module nhận/chuyển tiếp gRPC qua HTTP/2
  + grpc_pass + grpc_* directives
```

Nginx không cần biết protobuf field để chuyển RPC; nó cần đúng HTTP/2/gRPC protocol, route, upstream, TLS, timeout và trailer. Hãy quan sát đồng thời HTTP transport và gRPC application status để tìm đúng nguyên nhân.

**Kết luận:** gRPC truyền thống sử dụng HTTP/2 để vận chuyển các RPC stream, còn `ngx_http_grpc_module` cho phép Nginx nhận và chuyển tiếp những request đó bằng `grpc_pass`. HTTP/2 xử lý connection/stream/frame; gRPC định nghĩa service/method, protobuf message, metadata và status. Khi triển khai, cần bật HTTP/2, chọn đúng upstream scheme, bảo vệ TLS, cấu hình timeout/deadline và retry theo semantics của RPC, đồng thời theo dõi trailer `grpc-status` chứ không chỉ HTTP status. Với streaming, hãy thiết kế cancellation, reconnect và graceful shutdown ở tầng ứng dụng vì proxy không thể di chuyển một stream đang chạy sang backend khác.

## Tài liệu tham khảo

- [Nginx — Module ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [Nginx — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [gRPC — Introduction to gRPC and Protocol Buffers](https://grpc.io/docs/what-is-grpc/introduction/)
- [gRPC — Core concepts, architecture and lifecycle](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC — Metadata](https://grpc.io/docs/guides/metadata/)
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/)
- [gRPC — Status Codes](https://grpc.io/docs/guides/status-codes/)
- [gRPC — Protocol: gRPC over HTTP/2](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [Protocol Buffers — Overview](https://protobuf.dev/overview/)
