# Giới hạn của gRPC-Web và vai trò của thành phần chuyển đổi

gRPC được thiết kế để trao đổi RPC hiệu quả trên HTTP/2, với protobuf, metadata và trailer. Tuy nhiên, ứng dụng chạy trong trình duyệt không có quyền điều khiển đầy đủ HTTP/2 như một gRPC client native: browser hạn chế cách tạo frame, gửi một số header và đọc HTTP trailers. Vì vậy, trình duyệt không thể đơn giản gọi một native gRPC endpoint bằng cùng cách một ứng dụng Go, Java hoặc Python gọi.

**gRPC-Web** là giao thức tương thích với môi trường browser. Nó giữ mô hình RPC và protobuf quen thuộc, nhưng điều chỉnh cách đóng gói request/response để browser APIs có thể sử dụng. Ở nhiều kiến trúc, một thành phần **translator/proxy** nhận gRPC-Web từ browser rồi chuyển đổi sang native gRPC/HTTP/2 để gọi backend. Envoy với filter **grpc_web** là một lựa chọn phổ biến; một số gateway hoặc server có thể hỗ trợ gRPC-Web trực tiếp.

Nginx có thể đứng trước translator để phục vụ HTTPS, virtual host, routing, rate limit và logging. Nhưng cần phân biệt rõ: **grpc_pass của Nginx proxy native gRPC; nó không tự biến gRPC-Web thành native gRPC**. Nếu backend chỉ hiểu native gRPC, cần một thành phần thực hiện chuyển đổi giao thức giữa browser và backend.

Bài thuộc chương **gRPC**, module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào giới hạn của browser, khác biệt wire protocol, vai trò translator, CORS, streaming, cấu hình Nginx phía trước Envoy/gateway, chẩn đoán lỗi và lab kiểm chứng. Đây là một phần trong thực hành Nginx làm reverse proxy với upstream, TLS/HTTPS, WebSocket, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

## 1. Vì sao browser cần gRPC-Web?

Một native gRPC call thường dùng HTTP/2 với các đặc điểm:

- HTTP method POST và path xác định service/method.
- Content type application/grpc.
- Protobuf message được đóng khung theo định dạng gRPC.
- Metadata được truyền bằng HTTP headers.
- Kết quả RPC được biểu diễn qua HTTP trailers, thường có grpc-status và grpc-message.
- Streaming có thể hoạt động theo cả hai chiều trên một HTTP/2 stream.

Browser có thể dùng HTTP/2 để tải trang và gọi API, nhưng JavaScript APIs không cung cấp toàn quyền điều khiển HTTP/2 framing và trailers như một thư viện gRPC native. Một số header bị kiểm soát bởi browser, và ứng dụng web không thể tùy ý gửi mọi frame theo định dạng gRPC native.

gRPC-Web điều chỉnh giao thức để hoạt động với các API HTTP mà browser cung cấp. Ứng dụng vẫn định nghĩa service và message bằng protobuf, sinh client code, gọi method và nhận kết quả RPC. Phần chuyển đổi ở phía server/gateway đảm nhiệm khác biệt giữa giao thức browser và native gRPC.

### 1.1. Mô hình tổng thể

~~~mermaid
flowchart LR
    B["Browser<br/>JavaScript gRPC-Web client"] -->|"HTTPS<br/>gRPC-Web"| N["Nginx<br/>TLS, virtual host, policy"]
    N -->|"HTTP proxy"| T["Translator<br/>Envoy grpc_web filter"]
    T -->|"Native gRPC / HTTP2"| G["gRPC backend"]
    G --> D[("Database / services")]
~~~

Các vai trò:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Browser client** | Gửi gRPC-Web request, protobuf payload, metadata; đọc response/trailer frame |
| **Nginx** | Kết thúc TLS, chọn virtual host/location, proxy tới translator, áp dụng ACL/rate limit/log |
| **Translator** | Chuyển gRPC-Web thành native gRPC và chuyển native gRPC response về dạng gRPC-Web |
| **gRPC backend** | Thực thi service/method native gRPC, xử lý protobuf và status |

Translator không nhất thiết phải là một process riêng nếu backend hoặc gateway đã tích hợp hỗ trợ gRPC-Web. Điều cần có là **một thành phần thực sự hiểu và chuyển đổi gRPC-Web** trước khi request tới backend native gRPC.

### 1.2. Native gRPC và gRPC-Web không phải hai tên cho cùng một wire protocol

| Thuộc tính | Native gRPC | gRPC-Web |
| --- | --- | --- |
| Client phổ biến | Ứng dụng server, mobile, CLI, service | Browser JavaScript và một số client tương thích |
| Transport thường dùng | HTTP/2 | HTTP/1.1 hoặc HTTP/2 qua browser/gateway |
| Content type | application/grpc | application/grpc-web+proto hoặc application/grpc-web-text |
| Message | Protobuf trong gRPC frame | Protobuf trong gRPC-Web frame |
| Trailers | HTTP/2 trailers | Trailer frame được mã hóa trong response body |
| CORS | Thường không phải vấn đề giữa service-to-service | Cần xử lý khi browser gọi khác origin |
| Streaming | Unary, server, client và bidirectional streaming | Giới hạn theo protocol/client; phổ biến là unary và server streaming |
| Chuyển đổi | Không cần translator nếu backend nhận native gRPC | Cần translator hoặc server hỗ trợ trực tiếp |

## 2. Những giới hạn của browser khi gọi native gRPC

### 2.1. Browser không cho ứng dụng JavaScript điều khiển HTTP/2 tùy ý

Một native gRPC implementation cần kiểm soát chi tiết HTTP/2 stream, pseudo-header, metadata, frame và trailers. Browser quản lý các chi tiết này bên trong networking stack; JavaScript không thể yêu cầu fetch/XHR gửi mọi frame theo định dạng gRPC native.

Những khác biệt đáng chú ý:

- JavaScript không tự xây dựng một HTTP/2 DATA frame hoặc HEADERS frame tùy ý rồi ghi trực tiếp vào socket.
- Browser giới hạn một số request headers và quản lý các pseudo-header HTTP/2.
- Ứng dụng web không có API chung để đọc HTTP trailers theo cách native gRPC cần.
- Browser áp dụng chính sách CORS khi request tới origin khác.
- Streaming request body và duplex behavior phụ thuộc browser API; không tương đương đầy đủ client/bidirectional streaming native gRPC.

gRPC-Web định nghĩa cách đóng gói phù hợp hơn với HTTP browser APIs, đồng thời đưa trạng thái RPC vào nội dung response theo cách client JavaScript đọc được.

### 2.2. Vì sao trailers là vấn đề?

Trong native gRPC, backend thường gửi HTTP/2 trailers ở cuối stream:

~~~text
grpc-status: 0
grpc-message: OK
~~~

Trailers mang trạng thái cuối cùng của RPC. Một response HTTP có thể truyền data trước, rồi mới gửi trailer xác định RPC thành công hay thất bại. Browser APIs truyền thống không cung cấp cho JavaScript quyền đọc trailers theo cách native gRPC cần.

gRPC-Web đưa phần trailer vào **một frame đặc biệt bên trong response body**. Client đọc body và giải mã frame này để lấy grpc-status, grpc-message và các trailer metadata cần thiết.

### 2.3. CORS là một yêu cầu của browser

Nếu trang https://app.example.test gọi RPC tại https://rpc.example.test, đây là cross-origin request. Browser có thể gửi preflight OPTIONS trước request RPC, tùy method/header và chính sách CORS.

Gateway cần phản hồi CORS đúng origin, method và header được phép. Các response header như grpc-status và grpc-message cần được expose để JavaScript client có thể đọc khi cần. CORS là chính sách của browser; một client CLI không nhất thiết áp dụng cùng cơ chế.

## 3. Cấu trúc request gRPC-Web

Một request gRPC-Web thường là HTTP POST tới path của RPC:

~~~http
POST /helloworld.Greeter/SayHello HTTP/1.1
Host: rpc.example.test
Content-Type: application/grpc-web+proto
X-Grpc-Web: 1
X-User-Agent: grpc-web-javascript/0.1
Accept: application/grpc-web+proto
~~~

Các thành phần:

- **POST**: method HTTP của RPC.
- **Path**: thường có dạng /package.Service/Method.
- **Content-Type**: cho biết dạng gRPC-Web binary hoặc text.
- **X-Grpc-Web**: header đánh dấu request thuộc giao thức gRPC-Web.
- **X-User-Agent**: có thể được client library dùng để mô tả client.
- **Authorization** hoặc metadata khác: dùng theo chính sách xác thực của API.

Tên header có thể được browser chuẩn hóa chữ hoa/thường; HTTP header names không phân biệt hoa thường. Translator cần hiểu đúng content type và framing, không chỉ dựa vào tên URL.

### 3.1. Hai content type thường gặp

| Content type | Cách đóng gói | Ghi chú |
| --- | --- | --- |
| application/grpc-web+proto | Binary gRPC-Web | Thường dùng cho unary RPC |
| application/grpc-web-text | Payload được Base64 encode | Phổ biến khi cần server streaming qua các browser/client stack nhất định |

Một số client library có thêm biến thể compression hoặc hậu tố content type. Hãy đối chiếu client generator, translator và phiên bản backend; không giả định mọi implementation hỗ trợ cùng tập tính năng.

### 3.2. Message frame

gRPC-Web sử dụng framing dựa trên cấu trúc gRPC: một byte flags, tiếp theo là bốn byte độ dài payload theo big-endian, rồi payload.

~~~text
+----------------+----------------------+--------------------+
| Flags: 1 byte  | Length: 4 bytes      | Message payload    |
+----------------+----------------------+--------------------+
~~~

Trong đó:

- Bit flag thấp dùng để biểu thị trạng thái compression theo định dạng gRPC.
- Frame dữ liệu thông thường có flag data, thường là 0x00 nếu không nén.
- Phần length biểu diễn số byte payload theo thứ tự byte network (big-endian).
- Payload là protobuf message được serialize.

Đây là framing của message, không phải toàn bộ HTTP request. Một HTTP body có thể chứa nhiều frame liên tiếp.

### 3.3. Trailer frame trong response

Trailer frame gRPC-Web sử dụng flag có bit cao, thường là 0x80, để đánh dấu trailer block. Sau byte flags và bốn byte length là nội dung trailer dạng header block, ví dụ:

~~~text
grpc-status: 0
grpc-message: OK
~~~

Client gRPC-Web đọc trailer frame ở cuối response body để xác định kết quả RPC. Đối với response streaming, trailer frame kết thúc luồng và chứa trạng thái cuối.

Không tự parse response gRPC-Web bằng cách tìm chuỗi grpc-status trong raw body mà bỏ qua framing và Base64 mode. Cần dùng client/protocol decoder phù hợp.

### 3.4. HTTP status 200 không đồng nghĩa RPC thành công

Một gateway có thể trả HTTP 200 OK vì transport và response framing đã được xử lý, nhưng trailer frame vẫn có:

~~~text
grpc-status: 7
grpc-message: Permission denied
~~~

Trong gRPC, trạng thái RPC được biểu diễn bằng grpc-status; nó không đồng nhất với HTTP status. Hệ thống quan sát cần thu thập cả HTTP status và gRPC status. Nếu chỉ đếm HTTP 200, dashboard có thể báo thành công dù RPC thất bại ở tầng ứng dụng.

## 4. Những giới hạn chức năng của gRPC-Web

gRPC-Web giúp browser gọi RPC nhưng không mang toàn bộ khả năng của native gRPC.

### 4.1. Client streaming và bidirectional streaming

gRPC-Web phổ biến không hỗ trợ đầy đủ **client streaming** và **bidirectional streaming** như native gRPC. Các mô hình thường dùng:

| Kiểu RPC | Native gRPC | gRPC-Web phổ biến |
| --- | --- | --- |
| Unary: một request, một response | Có | Có |
| Server streaming: một request, nhiều response | Có | Có trong các client/gateway hỗ trợ; gRPC-Web JavaScript client phổ biến dùng text mode |
| Client streaming: nhiều request, một response | Có | Không được hỗ trợ phổ biến |
| Bidirectional streaming: hai chiều đồng thời | Có | Không được hỗ trợ phổ biến |

Nếu browser cần gửi liên tục nhiều message theo một stream, phải thiết kế cách khác hoặc dùng transport phù hợp. Các lựa chọn gồm:

- Gửi nhiều unary RPC độc lập.
- Dùng server streaming khi nghiệp vụ phù hợp.
- Dùng WebSocket cho kênh hai chiều dài hạn.
- Đưa việc upload/streaming vào một service native gRPC phía server.
- Chuyển sang một gateway/protocol khác có hỗ trợ browser duplex nếu thực sự cần.

Không giả định bật một flag ở Nginx sẽ bổ sung client streaming cho gRPC-Web; giới hạn nằm ở protocol/client implementation và translator.

### 4.2. Server streaming cần kiểm tra mode

Với gRPC-Web JavaScript client phổ biến, **server streaming thường cần mode grpcwebtext**; mode binary grpcweb thường được dùng cho unary RPC. Text mode Base64 encode response body để phù hợp cách đọc streaming của browser APIs/implementation. Các client/gateway khác có thể có khác biệt về hỗ trợ, vì vậy phải xác nhận mode mà cả client lẫn translator cùng hỗ trợ.

Khi một method server-streaming hoạt động bằng native client nhưng không hoạt động từ browser, kiểm tra:

1. Client generator và mode (grpcweb hay grpcwebtext).
2. Translator có hỗ trợ server streaming không.
3. Gateway có buffering response không.
4. Nginx proxy_buffering có làm tăng độ trễ dữ liệu stream không.
5. Timeout và kết nối intermediary có giữ stream đủ lâu không.

### 4.3. Browser không có mọi loại metadata như native client

Browser có thể hạn chế một số request headers và tự quản lý header. Một client gRPC-Web thường dùng các header được protocol/library quy định, còn custom metadata cần được kiểm tra với browser và gateway. Không nên giả định metadata native gRPC tùy ý có thể gửi nguyên vẹn từ JavaScript.

### 4.4. Compression và binary/text mode

Compression, Base64 text mode và các biến thể content type phụ thuộc client library, translator và backend. Base64 làm tăng kích thước dữ liệu truyền; nó không phải cơ chế nén. Khi payload lớn, hãy cân nhắc:

- Dùng binary mode nếu client/translator hỗ trợ.
- Chọn compression được hỗ trợ đồng nhất ở hai phía.
- Giới hạn kích thước message.
- Theo dõi CPU, memory và network overhead của encode/decode.
- Tránh encode Base64 nhiều lần qua các gateway.

## 5. Vai trò của translator/gateway

Translator tiếp nhận gRPC-Web và chuyển đổi giao thức để backend native gRPC xử lý được.

~~~mermaid
sequenceDiagram
    participant W as Browser gRPC-Web client
    participant N as Nginx
    participant T as Translator
    participant G as Native gRPC backend
    W->>N: POST + application/grpc-web
    N->>T: Proxy HTTP request
    T->>T: Decode gRPC-Web framing/metadata
    T->>G: Native gRPC over HTTP/2
    G-->>T: Protobuf response + HTTP/2 trailers
    T->>T: Encode gRPC-Web response/trailer frame
    T-->>N: HTTP response gRPC-Web
    N-->>W: Response body + trailer frame
~~~

Translator thường đảm nhiệm:

1. Nhận HTTP request có content type gRPC-Web.
2. Kiểm tra và giải mã framing/flags/length, giữ protobuf payload theo định dạng RPC.
3. Chuyển metadata cần thiết sang native gRPC headers.
4. Mở native gRPC call qua HTTP/2 tới backend.
5. Chuyển protobuf response và status/trailers về định dạng gRPC-Web.
6. Xử lý CORS nếu được cấu hình filter tương ứng.
7. Ánh xạ lỗi transport/gateway phù hợp và ghi log.

Translator không thay thế logic nghiệp vụ của backend. Nó cũng không tự giải quyết authentication/authorization nếu kiến trúc chưa định nghĩa cách chuyển token, identity và metadata.

### 5.1. Envoy với grpc_web filter

Envoy có HTTP filter **envoy.filters.http.grpc_web** để chuyển gRPC-Web thành native gRPC. Filter này được đặt trong HTTP connection manager của listener nhận request từ browser.

Một fragment cấu hình minh họa:

~~~yaml
http_filters:
  - name: envoy.filters.http.grpc_web
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.grpc_web.v3.GrpcWeb
  - name: envoy.filters.http.cors
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.cors.v3.Cors
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
~~~

Đây là **fragment**, không phải một Envoy bootstrap hoàn chỉnh. Listener, route, cluster, endpoint, TLS, CORS policy và quyền truy cập cần được khai báo đầy đủ theo phiên bản Envoy. Thứ tự filter phải giữ translator/CORS trước router để request được xử lý trước khi chuyển tới cluster.

Cluster native gRPC cần giao thức HTTP/2 tới backend. Trong cấu hình Envoy, hãy khai báo HTTP/2 upstream theo API/version đang dùng; không giả định một cluster HTTP/1.1 thông thường tự trở thành gRPC chỉ vì browser gửi gRPC-Web.

### 5.2. Các lựa chọn translator khác

Tùy kiến trúc có thể dùng:

- **Envoy grpc_web filter**: Envoy nhận gRPC-Web, chuyển tới native gRPC cluster.
- **grpcwebproxy**: một proxy chuyên nhận gRPC-Web và chuyển đổi tới gRPC server.
- **Backend hỗ trợ gRPC-Web trực tiếp**: nếu framework/server có implementation phù hợp, có thể không cần translator riêng.
- **Gateway tích hợp**: một API gateway/service proxy có filter gRPC-Web và chính sách auth/CORS.

**grpc-gateway** thường được dùng để tạo REST/JSON gateway cho gRPC service. Nó không đồng nghĩa tự động với một translator gRPC-Web trong mọi cấu hình; hãy kiểm tra đúng tính năng được bật và định dạng client cần.

### 5.3. Translator không phải Nginx HTTP proxy thông thường

Nginx có thể chuyển tiếp HTTP request tới Envoy, nhưng chỉ proxy HTTP không tự:

- Decode gRPC-Web frames.
- Chuyển trailer frame thành HTTP/2 trailers native.
- Chuyển grpc-status và metadata đúng semantics.
- Biến browser request thành native gRPC call.

Đó là công việc của translator hoặc server gRPC-Web trực tiếp.

## 6. Nginx đứng trước translator

Kiến trúc thường gặp:

~~~text
Browser
  -- HTTPS + gRPC-Web -->
Nginx
  -- HTTP nội bộ hoặc HTTPS -->
Envoy / gRPC-Web translator
  -- Native gRPC + HTTP/2 -->
gRPC backend
~~~

Nginx đảm nhiệm TLS frontend, virtual host, ACL, rate limit, request ID và logging. Translator đảm nhiệm chuyển đổi giao thức. Backend chỉ cần triển khai native gRPC.

### 6.1. Cấu hình Nginx proxy tới Envoy

Ví dụ Envoy lắng nghe HTTP tại 127.0.0.1:8080:

~~~nginx
# Trong ngữ cảnh http.
upstream grpc_web_gateway {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.example.test;

    ssl_certificate     /etc/nginx/certs/rpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/rpc.key;

    location / {
        # Đây là HTTP proxy tới translator, không phải grpc_pass.
        proxy_pass http://grpc_web_gateway;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 60s;
    }
}
~~~

Nginx có thể nhận HTTP/2 từ browser và chuyển request HTTP tới translator bằng HTTP/1.1. Translator cần chấp nhận transport đó và hiểu gRPC-Web. HTTP/2 frontend không tự làm Envoy upstream thành HTTP/2; Envoy sẽ thiết lập native gRPC/HTTP2 riêng tới backend.

Chỉ thị **http2 on** dùng cú pháp của các phiên bản Nginx mới hỗ trợ. Với bản cũ, cú pháp thường gặp là **listen 443 ssl http2**; hãy chọn theo phiên bản thực tế, không khai báo đồng thời cả hai dạng. Kiểm tra nginx -v, nginx -V và chạy nginx -t trước khi reload.

Nếu Envoy listener yêu cầu TLS, dùng proxy_pass https://... và cấu hình proxy_ssl_* để xác minh chứng thư của translator. Không gửi HTTP plaintext tới listener chỉ nhận TLS.

### 6.2. Vì sao dùng proxy_pass chứ không dùng grpc_pass?

| Chỉ thị Nginx | Đầu vào/đích | Vai trò |
| --- | --- | --- |
| proxy_pass http://grpc_web_gateway | HTTP/gRPC-Web tới translator | Chuyển HTTP request tới thành phần chuyển đổi |
| grpc_pass grpc://native_grpc_pool | Native gRPC tới backend gRPC | Proxy native gRPC, không dịch gRPC-Web |
| grpc_pass grpcs://native_grpc_pool | Native gRPC qua TLS | Proxy native gRPC qua TLS, không dịch gRPC-Web |

Nếu browser gửi application/grpc-web+proto trực tiếp tới một location dùng grpc_pass, Nginx không tự biến framing gRPC-Web thành native gRPC. Backend native có thể từ chối vì content type, framing hoặc HTTP semantics không đúng.

### 6.3. Khi nào Nginx proxy trực tiếp native gRPC?

Nếu client là ứng dụng native gRPC (không phải browser gRPC-Web), Nginx có thể dùng grpc_pass:

~~~nginx
upstream native_grpc_pool {
    server 10.0.3.11:50051;
    server 10.0.3.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name native-rpc.example.test;

    ssl_certificate     /etc/nginx/certs/native-rpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/native-rpc.key;

    location / {
        grpc_pass grpc://native_grpc_pool;
        grpc_set_header Host $host;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
    }
}
~~~

Đây là native gRPC proxying, không phải gRPC-Web translation. Nếu backend yêu cầu TLS, có thể dùng grpcs:// cùng nhóm chỉ thị grpc_ssl_* phù hợp.

## 7. CORS cho gRPC-Web

Browser có thể gửi preflight OPTIONS để hỏi gateway có cho phép origin, method và headers hay không. Translator/gateway phải có CORS policy tương ứng với ứng dụng web.

Ví dụ request preflight:

~~~http
OPTIONS /helloworld.Greeter/SayHello HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization
~~~

Gateway có thể cần phản hồi:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization
Access-Control-Expose-Headers: grpc-status,grpc-message,grpc-status-details-bin
Vary: Origin
~~~

Danh sách thực tế phải khớp client library và metadata ứng dụng. Một số client có thể gửi thêm grpc-accept-encoding, grpc-encoding, x-accept-content-transfer-encoding hoặc các header tương thích khác.

### 7.1. Expose header để JavaScript đọc status

Các header như grpc-status, grpc-message hoặc grpc-status-details-bin cần được expose nếu client cần đọc chúng từ response headers. Với gRPC-Web, trailer frame nằm trong body; client library có thể giải mã status từ frame đó. CORS expose headers không thay thế trailer-frame decoder, nhưng vẫn cần cho các metadata header mà implementation sử dụng.

### 7.2. Origin allowlist và credentials

Nếu dùng cookie hoặc credentials:

- Chỉ cho phép Origin cụ thể, ví dụ https://app.example.test.
- Không kết hợp Access-Control-Allow-Origin: * với credentials.
- Bật Access-Control-Allow-Credentials: true chỉ khi thật sự cần.
- Kiểm tra Vary: Origin để cache không trộn response CORS giữa các origin.
- Không coi CORS là authentication hoặc authorization.

### 7.3. Chỉ xử lý CORS ở một tầng có chủ đích

CORS có thể được xử lý tại Envoy, Nginx hoặc backend. Tránh cấu hình nhiều tầng cùng thêm Access-Control-Allow-Origin khiến response có giá trị trùng lặp hoặc xung đột.

Một lựa chọn thường hợp lý là để **translator/gateway** xử lý CORS gần gRPC-Web protocol, còn Nginx chịu trách nhiệm TLS, virtual host và edge policy. Nếu chọn Nginx làm tầng CORS, hãy xác định cách xử lý OPTIONS và tránh thêm CORS header lần thứ hai từ Envoy.

## 8. Streaming, timeout và buffering

### 8.1. Unary RPC

Unary RPC có một request và một response. Đây là trường hợp phù hợp nhất với gRPC-Web:

~~~text
Browser -> gRPC-Web request
Translator -> native gRPC unary call
Backend -> một protobuf response + status
Translator -> gRPC-Web response/trailer frame
Browser <- kết quả RPC
~~~

Một request thường hoàn tất nhanh, nhưng vẫn cần deadline, timeout và giới hạn message size. Nếu browser client timeout trước khi backend hoàn tất, trạng thái nghiệp vụ có thể mơ hồ với các thao tác ghi; hãy dùng idempotency key hoặc cơ chế tra cứu kết quả.

### 8.2. Server streaming

Server streaming gửi nhiều response cho một request. Nếu client và translator hỗ trợ, gateway phải chuyển dữ liệu theo luồng và không giữ toàn bộ response trong buffer trước khi gửi.

Trong Nginx:

~~~nginx
location / {
    proxy_pass http://grpc_web_gateway;
    proxy_http_version 1.1;
    proxy_buffering off;
    proxy_read_timeout 5m;
}
~~~

proxy_buffering off có thể giúp response streaming được chuyển tới browser sớm hơn thay vì đợi Nginx buffer. Tuy nhiên, cấu hình phải dựa trên mode streaming của client/translator và workload thực tế. Nó không bổ sung khả năng streaming nếu client hoặc translator không hỗ trợ.

### 8.3. Client streaming và bidirectional streaming

Nếu ứng dụng browser cần gửi nhiều message trong cùng một RPC hoặc hai chiều đồng thời, gRPC-Web phổ biến không đáp ứng đầy đủ. Có thể thiết kế:

- Nhiều unary RPC với sequence number và idempotency.
- WebSocket cho kênh hai chiều.
- Upload HTTP riêng, sau đó gọi unary RPC báo hoàn tất.
- Native gRPC từ backend/service khác thay mặt browser.

Chọn transport theo semantics của ứng dụng, không chỉ theo mong muốn dùng một protocol duy nhất.

### 8.4. Timeout ở Nginx và translator

Các timeout cần xét:

| Tầng | Timeout | Điều cần biết |
| --- | --- | --- |
| Browser client | Deadline/request timeout | Thời gian ứng dụng chờ kết quả |
| Nginx → translator | proxy_connect_timeout | Thời gian thiết lập kết nối tới gateway |
| Nginx → translator | proxy_send_timeout | Khoảng chờ giữa các lần ghi request |
| Translator → Nginx | proxy_read_timeout | Khoảng chờ giữa các lần đọc response |
| Translator → backend | Native gRPC deadline/timeout | Ngân sách xử lý ở upstream |
| Backend | Application deadline | Giới hạn công việc và dependency |

proxy_read_timeout thường là khoảng thời gian giữa các lần đọc từ upstream, không phải tổng tuổi thọ RPC. Nếu server streaming không gửi message trong thời gian đó, Nginx có thể đóng kết nối. Cần phối hợp deadline và heartbeat/keepalive theo khả năng của protocol.

## 9. Metadata, authentication và authorization

gRPC-Web client có thể gửi metadata như authorization token, request ID hoặc tenant context qua HTTP headers. Translator cần chuyển các metadata được phép sang native gRPC metadata mà backend hiểu.

Ví dụ:

~~~http
Authorization: Bearer eyJ...
X-Request-ID: 8a2c...
~~~

Các nguyên tắc:

- Chỉ cho phép metadata cần thiết; không chuyển tiếp tùy tiện mọi header do client cung cấp.
- Xác thực token tại gateway hoặc backend theo thiết kế thống nhất.
- Không tin X-User-ID hoặc X-Tenant-ID nếu client tự đặt; chỉ dùng identity đã được xác minh.
- Nếu Nginx xóa hoặc ghi đè header, đảm bảo translator/backend nhận đúng hợp đồng.
- Không ghi token, cookie hoặc protobuf payload nhạy cảm vào access log.

### 9.1. Authentication ở Nginx và gateway

Nginx có thể kiểm tra xác thực ở edge, nhưng cần thống nhất cách chuyển identity tới translator/backend. Nếu Nginx dùng auth_request, kết quả xác thực phải được ánh xạ an toàn thành header nội bộ mà client không thể giả mạo.

Translator có thể xử lý JWT/OAuth hoặc chuyển metadata tới backend. Dù xác thực ở tầng nào, backend vẫn cần authorization theo method/resource nếu chính sách yêu cầu. CORS chỉ cho phép browser đọc response; nó không chứng minh người dùng có quyền gọi RPC.

### 9.2. Path và service authorization

Path gRPC thường xác định service/method, ví dụ:

~~~text
/billing.v1.InvoiceService/CreateInvoice
/billing.v1.InvoiceService/GetInvoice
~~~

Có thể áp dụng ACL/rate limit theo path hoặc method ở gateway. Tuy nhiên, phải chuẩn hóa route và tránh chỉ dựa vào chuỗi do client gửi mà bỏ qua quyền nghiệp vụ. Một người dùng có quyền gọi GetInvoice không nhất thiết có quyền CreateInvoice.

## 10. Logging và quan sát lỗi qua nhiều tầng

Một request gRPC-Web có thể đi qua Nginx, translator và backend. Mỗi tầng nhìn thấy một phần khác nhau:

| Tầng | Log hữu ích |
| --- | --- |
| Browser | URL, HTTP status, CORS, grpc-status, lỗi client |
| Nginx | request path, status, upstream_addr, upstream_status, request_time |
| Translator | gRPC-Web content type, filter errors, route/cluster, native gRPC status |
| Backend | service/method, trace ID, auth result, processing latency, grpc-status |

### 10.1. Access log Nginx

~~~nginx
log_format grpc_web_trace
    'rid="$request_id" '
    'request="$request" status=$status '
    'content_type="$http_content_type" '
    'origin="$http_origin" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/grpc-web-access.log grpc_web_trace;
error_log /var/log/nginx/grpc-web-error.log warn;
~~~

Log này cho biết request đã đi tới translator nào và HTTP status ở Nginx. Nó không tự giải mã protobuf hoặc trailer frame để lấy gRPC status.

### 10.2. Phân biệt HTTP status và gRPC status

Ví dụ:

~~~text
Nginx access log:
  status=200
  upstream_status=200

Translator/backend log:
  grpc_method=/billing.v1.InvoiceService/CreateInvoice
  grpc_status=7
  grpc_message="Permission denied"
~~~

HTTP transport đã hoạt động nhưng RPC bị từ chối quyền. Dashboard chỉ đếm HTTP 5xx sẽ bỏ sót loại lỗi này. Cần metric theo grpc-status và method.

### 10.3. Correlation ID xuyên tầng

Nginx có thể tạo $request_id và gửi X-Request-ID tới translator. Translator nên giữ hoặc ánh xạ ID này vào trace context theo chính sách, rồi backend ghi cùng trace/request ID. Với retry hoặc client gửi lại RPC, mỗi HTTP request có thể có request ID mới; nếu cần nhóm các lần gọi thuộc cùng thao tác nghiệp vụ, ứng dụng nên có operation ID riêng.

### 10.4. Các metric nên theo dõi

- RPC calls/s theo service/method.
- HTTP status ở Nginx và gateway.
- gRPC status theo mã 0–16.
- Unary latency p50/p95/p99.
- Server-stream duration, message rate và disconnects.
- Translator CPU/memory, active connections và queue.
- CORS preflight failures.
- Native gRPC upstream connection/handshake failures.
- Payload size, Base64 overhead và message-too-large errors.
- Authentication/authorization denied.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Browser báo CORS error | Preflight không được trả đúng hoặc thiếu allow/expose header | OPTIONS response, Origin, allowed headers |
| HTTP 404 | Route path sai hoặc gateway không có route service/method | /package.Service/Method, Envoy route, backend service name |
| HTTP 415 Unsupported Media Type | Gateway không nhận content type gRPC-Web | application/grpc-web+proto/-text, translator filter |
| HTTP 400 | Framing, content type hoặc header không hợp lệ | Translator log, client library/version |
| HTTP 200 nhưng RPC thất bại | grpc-status khác 0 trong trailer frame/header | Decode bằng client, gateway/backend gRPC status |
| HTTP 502 | Nginx không kết nối translator hoặc TLS upstream lỗi | Nginx error log, upstream_addr, TCP/TLS |
| HTTP 503 | Translator/backend không có cluster/peer khả dụng | Envoy cluster health, backend readiness |
| HTTP 504 | Timeout giữa Nginx, translator hoặc backend | proxy timeout, gRPC deadline, backend latency |
| Unary hoạt động, server streaming không hoạt động | Client/mode/translator hoặc buffering không phù hợp | grpcwebtext support, stream handling, proxy_buffering |
| Client streaming không hoạt động | Giới hạn gRPC-Web phổ biến | Đổi thiết kế hoặc dùng native gRPC/transport khác |
| Browser gọi trực tiếp backend native gRPC thất bại | Thiếu gRPC-Web translator hoặc backend không hỗ trợ | Đặt Envoy/gateway hoặc bật hỗ trợ trực tiếp |
| grpc_pass trả protocol/content error | Gửi gRPC-Web vào native gRPC proxy | Dùng proxy_pass tới translator |
| Backend không nhận Authorization | Header không được chuyển/metadata mapping sai | Nginx headers, translator config, backend interceptor |
| Preflight thành công nhưng RPC bị 403 | CORS được phép nhưng authentication/authorization từ chối | Token, identity, method ACL |
| Chỉ lỗi với payload lớn | Message/body size limit, Base64 overhead, buffering | Client/gateway/backend limits |
| Nginx trả response trước khi stream cập nhật | Proxy buffering hoặc translator không flush | proxy_buffering, gateway streaming mode |

### 11.1. Thứ tự điều tra

1. Xác nhận browser gửi request tới đúng HTTPS host/path.
2. Kiểm tra preflight OPTIONS và CORS response.
3. Kiểm tra request có content type gRPC-Web đúng không.
4. Xác nhận Nginx chọn đúng location và translator upstream.
5. Đọc Nginx error/access log để phân biệt 502/503/504.
6. Đọc translator log: filter đã nhận gRPC-Web và route tới cluster nào?
7. Xác nhận cluster kết nối backend bằng native gRPC/HTTP2.
8. So sánh HTTP status với gRPC status.
9. Kiểm tra method, protobuf schema, metadata và authorization.
10. Với streaming, kiểm tra mode, buffering, timeout và disconnect ở từng hop.

## 12. Lab: Nginx trước Envoy gRPC-Web translator

Lab mô tả cách kiểm chứng đường đi browser → Nginx → Envoy → native gRPC backend. Cần một backend gRPC mẫu, Envoy có filter grpc_web, Nginx và client gRPC-Web được sinh từ protobuf service. Dùng môi trường local/staging, không công khai backend thử nghiệm.

### 12.1. Chuẩn bị một service gRPC mẫu

Ví dụ service Hello:

~~~protobuf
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
~~~

Backend native gRPC triển khai helloworld.Greeter/SayHello trên cổng nội bộ, ví dụ 127.0.0.1:50051 trong lab. Backend nhận HTTP/2/native gRPC, không cần tự xử lý gRPC-Web nếu translator đứng trước.

### 12.2. Cấu hình Envoy translator

Trong listener HTTP Envoy, bật filter envoy.filters.http.grpc_web và envoy.filters.http.cors trước router. Route path /helloworld.Greeter/SayHello tới cluster gRPC backend. Cluster phải dùng HTTP/2 upstream.

Các thành phần cấu hình cần có:

~~~yaml
# Fragment minh họa, không phải bootstrap Envoy hoàn chỉnh.
http_filters:
  - name: envoy.filters.http.grpc_web
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.grpc_web.v3.GrpcWeb
  - name: envoy.filters.http.cors
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.cors.v3.Cors
  - name: envoy.filters.http.router
    typed_config:
      "@type": type.googleapis.com/envoy.extensions.filters.http.router.v3.Router
~~~

Route và cluster cần được khai báo riêng. Ví dụ policy CORS ở route có thể cho phép đúng origin https://app.example.test, method POST/OPTIONS, các header mà client gửi và expose grpc-status, grpc-message. Cluster phải hướng tới backend native gRPC và sử dụng HTTP/2; kiểm tra cú pháp cluster theo phiên bản Envoy triển khai.

### 12.3. Đặt Nginx trước Envoy

Ví dụ Nginx listener nhận HTTPS:

~~~nginx
upstream grpc_web_gateway {
    server 127.0.0.1:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.lab.test;

    ssl_certificate     /etc/nginx/certs/rpc-lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/rpc-lab.key;

    location / {
        proxy_pass http://grpc_web_gateway;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        proxy_read_timeout 60s;
    }
}
~~~

Trong kiến trúc này Nginx dùng proxy_pass tới Envoy vì Envoy nhận HTTP/gRPC-Web. Envoy mới là thành phần chuyển gRPC-Web sang native gRPC. Nếu Nginx dùng grpc_pass ở location này, request gRPC-Web không tự được chuyển đổi.

### 12.4. Kiểm tra CORS preflight

Từ máy có thể truy cập endpoint lab:

~~~bash
curl -i -X OPTIONS \
  https://rpc.lab.test/helloworld.Greeter/SayHello \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,grpc-timeout,authorization'
~~~

Kỳ vọng response có allow-origin đúng origin, method POST/OPTIONS và các request headers cần thiết. Nếu response 404/405 hoặc thiếu CORS headers, kiểm tra tầng đang xử lý OPTIONS và policy CORS của Envoy/Nginx. Không thêm * cùng credentials để làm cho test qua một cách tùy tiện.

### 12.5. Gọi RPC bằng browser gRPC-Web client

Sinh client từ file protobuf bằng toolchain gRPC-Web mà dự án chọn. Trong JavaScript, client gọi method Greeter.SayHello tới URL https://rpc.lab.test, gửi HelloRequest{name: "Nginx"} và nhận HelloReply. Client library cần được cấu hình đúng mode binary/text và transport.

Trong Developer Tools → Network:

1. Xác nhận request tới /helloworld.Greeter/SayHello.
2. Kiểm tra Content-Type là application/grpc-web+proto hoặc application/grpc-web-text.
3. Nếu cross-origin, quan sát OPTIONS preflight.
4. Kiểm tra HTTP response status.
5. Để client library decode trailer frame và quan sát grpc-status.
6. Đối chiếu Nginx access log, Envoy log và backend RPC log bằng request/trace ID.

### 12.6. So sánh với native gRPC

Nếu backend bật reflection hoặc có proto descriptor, có thể gọi trực tiếp bằng grpcurl:

~~~bash
grpcurl -plaintext \
  -d '{"name":"Nginx"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
~~~

Lệnh trên kiểm thử **native gRPC trực tiếp tới backend**, không phải gRPC-Web và không đi qua Nginx/Envoy. Nó giúp xác nhận service backend hoạt động trước khi kiểm tra translator. Nếu backend dùng TLS, bỏ -plaintext và cấu hình CA/server name phù hợp.

### 12.7. Thử các lỗi có chủ đích

- Tắt grpc_web filter ở Envoy: quan sát request gRPC-Web không được chuyển đổi đúng.
- Đổi route path: quan sát HTTP 404.
- Xóa một request header cần thiết trong client: quan sát translator/client error.
- Đổi Origin sang tên ngoài allowlist: quan sát CORS/authorization policy.
- Cho cluster trỏ sai cổng: quan sát lỗi kết nối upstream của Envoy.
- Đặt timeout ngắn trong staging: quan sát deadline/504 và phân biệt HTTP status với gRPC status.

Sau mỗi lần thử, khôi phục cấu hình và xác nhận một unary RPC thành công. Không thay đổi gateway production để tái hiện các lỗi này.

### 12.8. Giới hạn của lab

- Fragment Envoy cần được ghép vào bootstrap hoàn chỉnh đúng phiên bản.
- Lab tập trung unary RPC; server streaming cần xác nhận client mode và gateway support.
- grpcurl chỉ kiểm thử native gRPC.
- Curl OPTIONS chỉ kiểm tra preflight, không chứng minh protobuf RPC thành công.
- Muốn kiểm thử gRPC-Web thực sự cần client library/browser đã sinh từ protobuf.

## 13. Giới hạn và lựa chọn kiến trúc

| Nhu cầu | Hướng phù hợp |
| --- | --- |
| Browser gọi unary RPC | gRPC-Web + translator hoặc server hỗ trợ trực tiếp |
| Browser nhận server stream | gRPC-Web nếu client/translator hỗ trợ, thường kiểm tra text mode và buffering |
| Browser gửi client stream/bidirectional stream | WebSocket hoặc transport khác; native gRPC ở môi trường không bị giới hạn browser |
| Service-to-service RPC | Native gRPC/HTTP2, không cần gRPC-Web |
| REST/JSON public API | REST API hoặc gateway JSON; không ép mọi consumer dùng gRPC-Web |
| TCP protocol không phải HTTP | Nginx stream hoặc proxy TCP phù hợp |
| Browser cần hai chiều message liên tục | WebSocket thường phù hợp hơn gRPC-Web phổ biến |

### 13.1. gRPC-Web không thay thế REST trong mọi trường hợp

gRPC-Web phù hợp khi:

- Hệ thống đã có protobuf service contract.
- Muốn dùng code generation và type-safe client.
- Browser chủ yếu cần unary hoặc server streaming.
- Có thể vận hành translator/gateway và CORS/auth policy.

REST/JSON có thể phù hợp hơn khi API cần tương thích rộng với hệ sinh thái browser, công cụ HTTP phổ biến, cache HTTP hoặc consumer không dùng protobuf.

### 13.2. Không dùng translator chỉ vì backend dùng gRPC

Nếu mọi client đều là service native, thêm gRPC-Web translator sẽ tạo thêm một hop và thêm thành phần vận hành không cần thiết. Chỉ thêm khi có browser client hoặc một nhu cầu tương thích thực sự.

### 13.3. Không nhầm gRPC-Web với WebSocket

gRPC-Web vẫn là RPC theo HTTP với message/trailer framing. WebSocket là kênh frame hai chiều dài hạn. Nếu nghiệp vụ cần client gửi message liên tục và server push song song, WebSocket có thể đơn giản hơn; nếu cần typed RPC unary/server stream và protobuf contract, gRPC-Web có thể phù hợp.

## 14. Checklist triển khai Nginx và gRPC-Web

1. Xác định consumer là browser gRPC-Web hay native gRPC client.
2. Kiểm tra backend native gRPC hoạt động độc lập trước khi thêm translator.
3. Chọn translator/server hỗ trợ gRPC-Web và xác nhận phiên bản/protocol.
4. Bật grpc_web filter hoặc tính năng gRPC-Web trực tiếp.
5. Đặt native gRPC cluster dùng HTTP/2 upstream.
6. Định nghĩa route service/method đúng package và tên method.
7. Cấu hình CORS origin, method, request headers, expose headers và credentials.
8. Đặt Nginx HTTPS frontend và proxy tới translator bằng proxy_pass.
9. Không dùng grpc_pass để kỳ vọng tự dịch gRPC-Web.
10. Nếu Nginx → translator dùng TLS, bật xác minh certificate và hostname phù hợp.
11. Chuyển tiếp Authorization/metadata theo allowlist; không tin identity header do client tự khai.
12. Kiểm tra content type binary/text và streaming mode.
13. Thiết kế timeout, message size, buffering và deadline qua mọi hop.
14. Thu thập HTTP status và gRPC status riêng biệt.
15. Liên kết Nginx, translator và backend bằng trace/request ID.
16. Kiểm thử CORS preflight, unary success, gRPC error, backend unavailable và timeout.
17. Nếu dùng server streaming, kiểm tra Base64/text mode, response flush và buffering.
18. Nếu cần client/bidi streaming, chọn transport khác hoặc native gRPC client.

## 15. Bài tập vận dụng

### Tình huống A — Browser gọi native gRPC trực tiếp

Một JavaScript app dùng fetch gửi POST /inventory.Stock/GetItem với Content-Type: application/grpc tới native gRPC backend. Backend hoạt động khi gọi từ Go client nhưng browser lỗi.

**Yêu cầu:** giải thích browser hạn chế HTTP/2 framing/trailers thế nào, phân biệt native gRPC với gRPC-Web và đề xuất translator.

### Tình huống B — Nginx dùng grpc_pass cho gRPC-Web

~~~nginx
location / {
    grpc_pass grpc://grpc_backend;
}
~~~

Browser gửi application/grpc-web+proto nhưng backend báo protocol/content type error.

**Yêu cầu:** giải thích vì sao grpc_pass không phải translator, đề xuất Nginx proxy_pass tới Envoy grpc_web filter và mô tả giao thức ở từng hop.

### Tình huống C — HTTP 200 nhưng RPC lỗi

Browser Network tab cho thấy HTTP 200, nhưng client nhận Permission denied.

**Yêu cầu:** giải thích grpc-status khác HTTP status; xác định trailer frame và cách quan sát lỗi ở translator/backend.

### Tình huống D — Preflight thất bại

Browser gửi OPTIONS với Origin https://app.example.test, request headers gồm content-type, x-grpc-web, authorization và grpc-timeout. Gateway chỉ cho phép content-type.

**Yêu cầu:** xác định vì sao browser chặn RPC, viết allow-header phù hợp, expose grpc-status/grpc-message và nêu lý do không dùng wildcard với credentials.

### Tình huống E — Server streaming bị dồn response

Native gRPC server streaming hoạt động, nhưng browser chỉ nhận toàn bộ message khi stream kết thúc.

**Yêu cầu:** kiểm tra client mode, grpcwebtext support, translator streaming và proxy_buffering; giải thích vì sao tắt buffering ở Nginx không thể tự bổ sung streaming nếu translator/client không hỗ trợ.

### Tình huống F — Cần bidirectional streaming

Ứng dụng chat muốn browser gửi message liên tục và server push response đồng thời trên cùng một phiên RPC.

**Yêu cầu:** phân tích giới hạn gRPC-Web phổ biến và so sánh WebSocket, nhiều unary RPC hoặc một gateway hỗ trợ transport khác.

### Tình huống G — Native backend khỏe nhưng qua gateway lỗi

grpcurl gọi backend thành công, còn browser gRPC-Web nhận 502.

**Yêu cầu:** phân chia kiểm tra Nginx → translator, translator filter/route, translator → native gRPC cluster, HTTP/2 upstream và CORS. Vì sao grpcurl thành công chưa chứng minh đường gRPC-Web hoạt động?

### Tình huống H — Ghi log sai thành công

Dashboard chỉ đo HTTP 2xx, báo 99,9% thành công. Backend ghi nhiều grpc-status=7 và grpc-status=14.

**Yêu cầu:** giải thích hai nhóm lỗi RPC, đề xuất metric theo grpc-status/method và cách liên kết log Nginx, Envoy, backend.

### Tình huống I — Lab

Dựng Greeter service native, Envoy grpc_web filter và Nginx HTTPS frontend. Kiểm tra preflight, gọi unary bằng browser client, so sánh với grpcurl trực tiếp backend, sau đó đổi route và cluster để tái hiện 404/502.

**Yêu cầu:** lưu bằng chứng cho từng hop và xác định thành phần nào thực hiện chuyển đổi gRPC-Web.

### Câu hỏi tự kiểm tra

1. Vì sao browser không thể gọi native gRPC theo cách một Go/Java client gọi?
2. gRPC-Web giải quyết giới hạn nào của browser?
3. Hai content type gRPC-Web phổ biến là gì?
4. Trailer frame có flag đặc biệt nào và mang thông tin gì?
5. Vì sao HTTP 200 không chứng minh RPC thành công?
6. Những kiểu streaming nào thường được gRPC-Web hỗ trợ và giới hạn nào cần nhớ?
7. Vì sao server streaming có thể cần text mode ở một số client implementation?
8. Translator đảm nhiệm những bước chuyển đổi nào?
9. Envoy filter nào chuyển gRPC-Web thành native gRPC?
10. Vì sao cluster native gRPC phải dùng HTTP/2 upstream?
11. Nginx nên dùng proxy_pass hay grpc_pass để chuyển tới HTTP gRPC-Web translator?
12. grpc_pass phù hợp với loại client/protocol nào?
13. CORS preflight cần cho phép những header nào?
14. Access-Control-Expose-Headers giúp JavaScript đọc thông tin gì?
15. Vì sao CORS không thay authentication?
16. grpc-gateway REST/JSON có đồng nghĩa gRPC-Web translator không?
17. Tại sao grpcurl thành công không chứng minh browser gRPC-Web thành công?
18. Làm sao phân biệt HTTP status và grpc-status?
19. Nginx proxy_buffering ảnh hưởng server streaming như thế nào?
20. Nếu cần bidirectional streaming từ browser, có những kiến trúc thay thế nào?

**Kết luận:** gRPC-Web giúp browser sử dụng RPC và protobuf trong giới hạn của HTTP APIs, nhưng không mang toàn bộ khả năng native gRPC, đặc biệt với client/bidirectional streaming và trailers. Khi backend chỉ hiểu native gRPC, cần một **translator thực sự** như Envoy grpc_web filter hoặc một server/gateway hỗ trợ trực tiếp. Nginx có thể kết thúc HTTPS và proxy HTTP tới translator; grpc_pass dành cho native gRPC và không tự chuyển gRPC-Web. Hãy thiết kế đúng CORS, auth, HTTP/2 upstream, timeout, streaming mode và observability; luôn đo cả HTTP status lẫn grpc-status để biết RPC có thực sự thành công hay không.
