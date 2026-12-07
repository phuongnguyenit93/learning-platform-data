# Đặc điểm của REST, GraphQL, WebSocket và gRPC khi lập kế hoạch kiểm thử

## 1. Mục tiêu của bài học

Trong một hệ thống hiện đại, cùng một chức năng nghiệp vụ có thể được cung cấp qua nhiều giao diện: HTTP API theo phong cách **REST**, endpoint **GraphQL**, kết nối thời gian thực **WebSocket**, hoặc lời gọi dịch vụ **gRPC**. Nếu chỉ quét vài URL bằng một công cụ DAST, nhóm có thể bỏ sót phần lớn luồng dữ liệu và các kiểm tra phân quyền quan trọng.

Sau bài này, người học có thể:

1. Giải thích bản chất, định dạng thông điệp và mô hình giao tiếp của REST, GraphQL, WebSocket và gRPC, không nhầm chúng là bốn kiểu URL tương đương.
2. Từ tài liệu API và kiến trúc ứng dụng, lập **danh mục bề mặt kiểm thử**: endpoint, operation, message, RPC, phương thức xác thực và luồng dữ liệu.
3. Chọn ca kiểm thử phù hợp cho từng giao diện: xác thực, phân quyền đối tượng, kiểm tra dữ liệu, quản lý phiên, giới hạn tài nguyên và logic nghiệp vụ.
4. Hiểu **SAST** có thể tìm đường đi mã nào, **DAST** quan sát được hành vi nào, cùng các giới hạn của công cụ như **Semgrep**, **CodeQL** và **OWASP ZAP**.
5. Lập lộ trình kiểm thử có kiểm soát trên môi trường lab/staging và đưa các phép kiểm tra có giá trị vào CI/CD.

Ví dụ xuyên suốt sử dụng một hệ thống đơn hàng của cửa hàng trực tuyến. Các URL, tên RPC và tài khoản minh họa đều giả định; chỉ áp dụng thực hành trên hệ thống được cấp quyền kiểm tra.

## 2. Phân biệt bản chất và cách giao tiếp

**REST** là một phong cách kiến trúc sử dụng các nguyên tắc như tài nguyên, biểu diễn tài nguyên và giao diện thống nhất; API thường triển khai trên HTTP. **GraphQL** là ngôn ngữ truy vấn API và môi trường thực thi theo schema, thường truyền request qua HTTP. **WebSocket** là giao thức duy trì kênh giao tiếp hai chiều sau bước thiết lập kết nối. **gRPC** là framework RPC sử dụng mô tả dịch vụ (thường bằng Protocol Buffers), thường truyền qua HTTP/2.

Chúng có thể **kết hợp**: một hệ thống có REST và GraphQL trên HTTP, dùng WebSocket cho thông báo; GraphQL subscription cũng có thể được vận chuyển qua WebSocket hoặc cơ chế khác. gRPC có thể hoạt động sau API gateway. Khi kiểm thử cần xác định cả **giao diện ứng dụng** lẫn **giao thức vận chuyển**.

| Khía cạnh | REST qua HTTP (phổ biến) | GraphQL | WebSocket | gRPC |
| --- | --- | --- | --- | --- |
| Đơn vị để kiểm kê | Tài nguyên, đường dẫn, phương thức HTTP | Schema, operation, field, resolver | Đường dẫn kết nối, kiểu message, trạng thái phiên | Service, RPC method, request/response message |
| Trao đổi thông tin | Một request và một response mỗi lần gọi | Query/mutation qua HTTP; subscription có thể qua WebSocket/SSE | Kết nối lâu dài, hai chiều, nhiều message | Lời gọi RPC trên HTTP/2; có cả streaming |
| Dữ liệu phổ biến | JSON, form, multipart, XML… | Document GraphQL, variables, JSON response | Text frame, binary frame, payload tự định nghĩa | Protocol Buffers; metadata và message định khung |
| Tài liệu khám phá | OpenAPI/Swagger, route, code | GraphQL schema, introspection nếu cho phép | Tài liệu message, state machine, source code | File .proto, descriptor set, reflection nếu bật |
| Đơn vị xác thực quyền | Endpoint, HTTP method, đối tượng, thao tác | Operation, resolver, field, đối tượng | Handshake, subscription, từng message/event | Service/method, request object, stream |
| Điều dễ bỏ sót khi quét | Route ẩn, body sai định dạng, vai trò khác | Field lồng nhau, alias, batching, chi phí query | Message sau handshake, trạng thái phiên, phân quyền từng kênh | RPC không có URL dễ crawl, stream, trailer và gRPC status |

~~~mermaid
flowchart LR
    C["Client / test harness"] --> H["HTTP API gateway"]
    H --> R["REST routes"]
    H --> G["GraphQL schema và resolvers"]
    C <-->|"WebSocket messages"| W["WebSocket server"]
    H --> P["gRPC services nội bộ"]
    R --> D[("Dữ liệu và dịch vụ")]
    G --> D
    W --> D
    P --> D
~~~

Sơ đồ chỉ là một kiến trúc mẫu, không có nghĩa GraphQL hoặc WebSocket luôn nằm ngoài gateway hay gRPC chỉ dùng trong mạng nội bộ. **Đường biên tin cậy thực tế** mới quyết định phạm vi kiểm thử.

## 3. Bắt đầu từ tài sản và luồng nghiệp vụ

Giả sử hệ thống có chức năng xem đơn hàng và nhận cập nhật vận chuyển:

| Kênh | Giao diện giả định | Cùng một ràng buộc bảo mật |
| --- | --- | --- |
| REST | GET /api/orders/o101 | Người gọi chỉ được xem đơn hàng có quyền truy cập |
| GraphQL | query order(id: "o101") | Resolver không được trả đơn hàng thuộc người dùng khác |
| WebSocket | subscribe vào kênh order:o101 | Không được nhận sự kiện của đơn hàng ngoài quyền |
| gRPC | orders.v1.OrderService/GetOrder | RPC phải kiểm tra quyền trên id=o101 |

Một kiểm tra **BOLA/IDOR** (Broken Object Level Authorization / Insecure Direct Object Reference) phải xét cả bốn lối truy cập; sửa phân quyền ở REST controller chưa bảo đảm GraphQL resolver hay WebSocket handler được bảo vệ. Đó là một ví dụ điển hình cho yêu cầu **kiểm thử đa giao diện**.

Trước khi dùng công cụ, cần ghi rõ:

- **Tài sản và môi trường:** tên dịch vụ, phiên bản/commit, hostname, cổng, môi trường staging/lab và mạng được cấp quyền.
- **Giao diện vào:** REST paths và methods, GraphQL endpoint và operations, WebSocket URL và message types, gRPC services/RPCs.
- **Vai trò:** người chưa đăng nhập, user A, user B, quản trị viên và tài khoản dịch vụ nếu có.
- **Dữ liệu thử:** đơn hàng của A/B, dữ liệu giả có thể khôi phục, trạng thái đơn hàng và các sự kiện được phép phát.
- **Phụ thuộc:** gateway, reverse proxy, service mesh, broker, authentication provider, rate limiter; điểm nào thực thi phân quyền?
- **Giới hạn phép thử:** loại request được phép, tải/giới hạn tốc độ, thời điểm, người liên hệ và cách dừng quét.

Chạy active scan hoặc thử tải trên hệ thống sản xuất có thể gây tác dụng phụ; sử dụng môi trường được cấp quyền và dữ liệu thử, đặc biệt với mutation, WebSocket message và RPC ghi trạng thái.

## 4. REST: kiểm thử tài nguyên, phương thức và ngữ nghĩa HTTP

### 4.1. Đặc điểm liên quan đến kiểm thử

REST API thường biểu diễn tài nguyên bằng URL và dùng các phương thức HTTP:

~~~http
GET /api/orders/o101?include=items HTTP/1.1
Host: api.example.test
Authorization: Bearer <test-token>
Accept: application/json
~~~

Các thành phần cần đưa vào danh mục:

- **Path và path parameter:** ví dụ **o101**, có thể là định danh tài nguyên cần xác thực quyền truy cập.
- **HTTP method:** GET, POST, PUT, PATCH, DELETE; các phương thức có ý nghĩa và thuộc tính an toàn/idempotent khác nhau.
- **Query string:** bộ lọc, phân trang, thứ tự, tùy chọn mở rộng dữ liệu; phải kiểm tra cả giá trị lặp, rỗng và không hợp lệ.
- **Request body và Content-Type:** JSON, form, multipart và dữ liệu nhị phân; phải kiểm tra parser, schema và giới hạn kích thước.
- **Header/cookie:** session, token, Origin, Accept, caching, điều kiện request… theo hợp đồng API.
- **Response:** status code, body, header, phân quyền đối tượng, thông tin lỗi và khả năng lộ dữ liệu.

Không thể lấy việc một URL trả **200 OK** làm bằng chứng rằng bảo mật của chức năng đó đúng. Một phản hồi có thể chứa dữ liệu ngoài quyền hoặc dữ liệu chưa được lọc. Đồng thời, **403** khi truy cập đối tượng khác quyền có thể là hành vi đúng, còn một số API chủ ý dùng **404** để không tiết lộ sự tồn tại của tài nguyên.

### 4.2. Ma trận kiểm thử REST

| Nhóm kiểm thử | Câu hỏi cần trả lời | Ví dụ ca kiểm thử |
| --- | --- | --- |
| Authentication | Endpoint có yêu cầu chứng thực đúng không? | Gọi bằng token hết hạn hoặc không có token |
| Authorization | Chủ thể có quyền trên tài nguyên cụ thể không? | User B thử xem đơn hàng thuộc user A |
| Input/schema | Kiểu, độ dài, biên giá trị có được ràng buộc? | page=-1, limit rất lớn, field body ngoài schema |
| Injection | Dữ liệu từ path/query/body có bị đưa vào sink nguy hiểm? | Đối chiếu truy vấn tham số hóa với cảnh báo SAST |
| HTTP semantics | Method và Content-Type có được xử lý đúng? | Gửi body sai media type; thử method không hỗ trợ |
| Business logic | Thứ tự trạng thái và ràng buộc nghiệp vụ đúng? | Hủy đơn đã giao, sửa giá của đơn không thuộc quyền |
| Bảo vệ vận hành | Rate limit, caching, header, log hợp lý? | Lặp request trong giới hạn cho phép, kiểm tra response cache |

**Hỗ trợ công cụ:** OWASP ZAP có thể thu thập request/response HTTP, khám phá trang và kiểm tra các vấn đề phổ biến. Import **OpenAPI** (khi có add-on/cấu hình hỗ trợ) giúp tăng khả năng khám phá route và tham số; không tự bảo đảm scanner đã tạo đúng trạng thái nghiệp vụ hay có đủ token và quyền. SAST với Semgrep/CodeQL có thể lần từ path/query/body đến truy vấn SQL, thao tác file hoặc lời gọi nguy hiểm trong controller/service.

### 4.3. Ví dụ request dùng trong lab

~~~bash
curl -i "https://api.example.test/api/orders/o101?include=items" \
  -H "Authorization: Bearer TEST_TOKEN" \
  -H "Accept: application/json"
~~~

Lệnh minh họa cấu trúc. **TEST_TOKEN** là placeholder, không phải thông tin đăng nhập thật. Khi chạy, cần dùng hostname và tài khoản thử được cấp quyền, không đưa secret thật vào log hoặc báo cáo.

## 5. GraphQL: kiểm thử operation, field, resolver và chi phí truy vấn

### 5.1. Một endpoint có thể chứa nhiều đường thực thi

GraphQL thường tập trung nhiều operation tại một URL, chẳng hạn **POST /graphql**. Phần quan trọng để kiểm thử nằm trong tài liệu GraphQL và các biến:

~~~http
POST /graphql HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "operationName": "GetOrder",
  "query": "query GetOrder($id: ID!) { order(id: $id) { id total owner { id } } }",
  "variables": {"id": "o101"}
}
~~~

Schema giả định:

~~~graphql
type Query {
  order(id: ID!): Order
}

type Mutation {
  cancelOrder(id: ID!): Order
}

type Order {
  id: ID!
  total: Int!
  owner: User!
  notes: String
}

type User {
  id: ID!
  email: String
}
~~~

Trong REST, ta thường đếm các cặp **method + route**; với GraphQL phải đếm **query/mutation/subscription**, field nhạy cảm và resolver. Một truy vấn có thể duyệt qua nhiều resolver, thậm chí truy xuất các kiểu dữ liệu khác nhau dù chỉ dùng một HTTP endpoint.

**Ví dụ:** kiểm tra **order(id)** có phân quyền là cần thiết nhưng chưa đủ; resolver **Order.owner.email** cũng phải chỉ trả email nếu vai trò và mục đích truy cập cho phép. Phân quyền cần thực thi ở đúng tầng dữ liệu hoặc dịch vụ, không dựa vào việc giao diện frontend có hiện field hay không.

### 5.2. Bề mặt kiểm thử đặc thù GraphQL

| Trường hợp | Rủi ro chính | Phép kiểm thử/kiểm soát cần có |
| --- | --- | --- |
| Query theo ID | BOLA/IDOR | Dùng user A/B và object thuộc các quyền khác nhau |
| Field lồng nhau | Rò rỉ dữ liệu do thiếu kiểm soát field | Kiểm tra quyền trên từng resolver/field nhạy cảm |
| Mutation | Thay đổi dữ liệu vượt quyền, mass assignment | Kiểm tra vai trò, field cho phép, chuyển trạng thái |
| Alias | Một request chứa nhiều lần gọi cùng field | Đảm bảo giới hạn và quyền áp dụng cho từng nhánh |
| Query sâu/phức tạp | Tiêu thụ CPU, bộ nhớ, database quá mức | Giới hạn độ sâu và chi phí thực tế, timeouts, pagination |
| Nhiều operation/batching | Vượt giới hạn theo số HTTP request | Tính hạn mức theo operation/tác vụ, xét batching nếu server hỗ trợ |
| Introspection | Lộ cấu trúc API cho bên không được phép nếu chính sách hạn chế | Quyết định chính sách introspection; không coi việc tắt là thay thế phân quyền |
| Variables và kiểu đầu vào | Lỗi validate, injection tại resolver | Validate kiểu/ràng buộc; dùng API truy vấn tham số hóa |
| Subscription | Rò rỉ sự kiện, phiên cũ tiếp tục nhận dữ liệu | Kiểm tra xác thực, quyền subscription và vòng đời kết nối |

Ví dụ alias hợp lệ:

~~~graphql
query CompareOrders {
  first: order(id: "o101") { id total }
  second: order(id: "o102") { id total }
}
~~~

Một bộ giới hạn chỉ đếm số HTTP request có thể không nhận ra rằng một request GraphQL chứa nhiều nhánh công việc. Cần thiết kế phép đo **query complexity**, độ sâu, số node, độ mở rộng của danh sách và công việc thực tế ở backend. Độ sâu thấp không nhất thiết rẻ; một field tạo truy vấn database lớn vẫn có thể tiêu tốn tài nguyên.

**Introspection** có thể cung cấp schema phục vụ test, nhưng một hệ thống có thể giới hạn hoặc tắt nó ở môi trường triển khai. Khi đó cần hợp đồng schema và danh mục operation được nhóm phát triển cấp cho người kiểm thử; không suy ra không có bề mặt GraphQL chỉ vì introspection không trả dữ liệu.

### 5.3. Phân tích phản hồi GraphQL

Một GraphQL response có thể trả HTTP **200** trong khi chứa lỗi mức GraphQL:

~~~json
{
  "data": {"order": null},
  "errors": [
    {
      "message": "Access denied",
      "path": ["order"]
    }
  ]
}
~~~

Không nên chỉ kiểm tra status HTTP; cần xác minh **data**, **errors**, đường dẫn field gặp lỗi và dữ liệu nhạy cảm có bị trả về một phần không. Status HTTP và body có thể khác tùy GraphQL-over-HTTP implementation; không phải mọi lỗi đều có status 200.

~~~bash
curl -i "https://api.example.test/graphql" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEST_TOKEN" \
  --data '{"operationName":"GetOrder","query":"query GetOrder($id: ID!) { order(id:$id) { id total } }","variables":{"id":"o101"}}'
~~~

**Hỗ trợ công cụ:** nếu ZAP có phần mở rộng GraphQL thích hợp, có thể nạp schema/query và quét các request được tạo. Scan web thông thường chỉ thấy **/graphql** không đồng nghĩa bao phủ toàn bộ resolver/field. SAST giúp xác định resolver, lời gọi tầng dữ liệu, kiểm tra vai trò và sink từ variables. Kết quả cần được bổ sung bằng integration test theo từng vai trò và field.

## 6. WebSocket: kiểm thử kết nối, trạng thái và từng message

### 6.1. Handshake chỉ là bước bắt đầu

WebSocket thông thường được thiết lập từ HTTP qua một **Upgrade handshake** (với HTTP/1.1). Client và server sau đó trao đổi frame hai chiều trên một kết nối lâu dài. Ví dụ minh họa request handshake:

~~~http
GET /ws/orders HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: <base64-random-key>
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Cookie: session=<test-cookie>
~~~

Server chấp nhận handshake HTTP/1.1 thường trả **101 Switching Protocols** cùng header phù hợp. HTTP/2 có thể dùng cách thiết lập WebSocket khác thay vì chuỗi Upgrade như trên. Dù bắt tay thành công, chưa có bằng chứng các thông điệp sau đó được xác thực và phân quyền đúng.

**wss://** là WebSocket được bảo vệ bằng TLS; **ws://** không mã hóa dữ liệu bằng TLS. Đối với browser, API **WebSocket** không cho JavaScript tùy ý đặt mọi HTTP request header như fetch. Hệ thống thường dùng cookie/session hoặc cơ chế cấp token/đăng ký riêng phù hợp với client; cần hiểu rõ cách ứng dụng thực tế truyền danh tính, thay vì mặc định có thể gắn Authorization tùy ý.

### 6.2. Message và state machine mới là đối tượng kiểm thử

Sau kết nối, một ứng dụng có thể truyền các message JSON theo hợp đồng riêng:

~~~json
{"type":"subscribe","channel":"order:o101"}
~~~

~~~json
{"type":"order.updated","orderId":"o101","status":"shipped"}
~~~

Kiểm thử không chỉ là “kết nối được” mà phải kiểm tra **trình tự các trạng thái**:

~~~mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connected: handshake + auth
    Connected --> Subscribed: subscribe được phân quyền
    Connected --> Connected: message bị từ chối
    Subscribed --> Subscribed: nhận event đúng phạm vi
    Subscribed --> Connected: unsubscribe
    Connected --> Disconnected: disconnect / timeout
    Subscribed --> Disconnected: hết hạn phiên / mất kết nối
~~~

| Tình huống | Kiểm tra mong muốn |
| --- | --- |
| Client chưa đăng nhập kết nối | Chính sách xác thực handshake/kênh được áp dụng |
| Trình duyệt từ origin không được tin cậy kết nối bằng cookie | Server kiểm tra Origin khi phù hợp; chống cross-site WebSocket hijacking |
| User B subscribe order của user A | Server từ chối hoặc không phát sự kiện ngoài quyền |
| Phiên hết hạn trong lúc còn kết nối | Có chính sách thu hồi/kiểm tra lại quyền hợp lý |
| Message có field ngoài schema hoặc sai kiểu | Parser từ chối an toàn, không gây lỗi không kiểm soát |
| Subscribe nhiều channel hoặc gửi message nhanh | Giới hạn số subscription, số message và mức dùng tài nguyên |
| Ngắt kết nối, reconnect, gửi lại message | Không tạo giao dịch lặp trái nghiệp vụ hoặc rò rỉ sự kiện cũ |
| Server phát event | Người nhận đúng vai trò, đúng channel, đúng phạm vi tenant |

**Origin** là tín hiệu hữu ích để bảo vệ WebSocket dùng trong trình duyệt, đặc biệt khi trình duyệt tự gửi cookie. Origin **không phải** cơ chế chứng thực danh tính và các client ngoài trình duyệt có thể tự tạo header; hệ thống vẫn cần xác thực, phân quyền và bảo vệ phiên. Không nên truyền token nhạy cảm trong query string của WebSocket URL vì URL có thể lọt vào log hoặc telemetry.

Đối với frame nhị phân, người kiểm thử phải có tài liệu về cấu trúc payload; không thể giả định mọi WebSocket message đều là JSON. Nếu luồng sự kiện phụ thuộc trạng thái từ một REST/GraphQL mutation, cần kiểm thử cả thao tác tạo sự kiện và quyền nhận event.

**Hỗ trợ công cụ:** ZAP có thể quan sát/kiểm tra traffic WebSocket bằng chức năng hoặc add-on tương ứng khi traffic đi qua proxy; các WebSocket message thường cần kịch bản riêng hoặc kiểm thử giao thức ở tầng ứng dụng. Việc ZAP baseline scan thành công với đường dẫn handshake không xác nhận đã kiểm thử các loại message và state machine. Semgrep/CodeQL có thể rà soát handler xử lý subscription, tra cứu channel và cơ chế authorize.

## 7. gRPC: kiểm thử service, method, metadata và stream

### 7.1. gRPC không phải tập URL JSON thông thường

gRPC thường dựa trên **HTTP/2** và dùng Protocol Buffers để mô tả service và kiểu message. Ví dụ hợp đồng .proto tối giản:

~~~protobuf
syntax = "proto3";

package orders.v1;

service OrderService {
  rpc GetOrder (GetOrderRequest) returns (Order);
  rpc WatchOrder (WatchOrderRequest) returns (stream OrderEvent);
}

message GetOrderRequest { string id = 1; }
message WatchOrderRequest { string id = 1; }
message Order { string id = 1; int64 total_cents = 2; }
message OrderEvent { string id = 1; string status = 2; }
~~~

**GetOrder** là unary RPC: một request và một response. **WatchOrder** là server streaming: một request có thể dẫn đến nhiều message trả về. gRPC còn có **client streaming** và **bidirectional streaming**.

| Hình thức RPC | Dữ liệu truyền | Điều cần kiểm tra |
| --- | --- | --- |
| Unary | 1 request → 1 response | Quyền từng method/object, validate message, lỗi và deadline |
| Server streaming | 1 request → nhiều response | Phân quyền mỗi stream, vòng đời token, hủy stream, lọc sự kiện |
| Client streaming | Nhiều request message → 1 response | Giới hạn số message, kích thước, thứ tự và trạng thái nhập |
| Bidirectional streaming | Hai phía gửi nhiều message độc lập | State machine, backpressure, phân quyền từng loại hành động, đóng luồng |

Mặc dù nhiều RPC được vận chuyển trên HTTP/2, bộ quét chỉ biết gửi REST HTTP/1.1 + JSON không tự gọi được method gRPC hoặc diễn giải message Protobuf. **gRPC-Web** là biến thể giao tiếp cho trình duyệt qua proxy/lớp tương thích; khi có gRPC-Web, phải xác định khả năng hỗ trợ riêng thay vì xem nó giống hệt gRPC thuần.

### 7.2. Tài liệu và trạng thái lỗi

Lập danh mục gRPC từ **file .proto**, descriptor set hoặc **server reflection** nếu triển khai cho phép. Reflection có thể bị tắt có chủ đích; người kiểm thử vẫn cần schema được cấp đúng phạm vi.

Ví dụ với service lab hỗ trợ server reflection và kết nối không TLS chỉ trên localhost:

~~~bash
grpcurl -plaintext localhost:50051 list
grpcurl -plaintext -d '{"id":"o101"}' \
  localhost:50051 orders.v1.OrderService/GetOrder
~~~

Nếu không bật reflection, dùng **-proto** hoặc **-protoset** với descriptor tương ứng. Trong hệ thống thật, dùng TLS và cấu hình xác thực phù hợp. Các lệnh lab trên không phù hợp để kết nối production qua mạng công cộng.

gRPC dùng **metadata** để truyền thông tin như credential, correlation ID hoặc tenant context theo thiết kế hệ thống. Các điều kiện lỗi ứng dụng thường được biểu diễn bằng **gRPC status**, ví dụ:

- **UNAUTHENTICATED**: không có hoặc không hợp lệ thông tin xác thực.
- **PERMISSION_DENIED**: đã biết danh tính nhưng không có quyền cho thao tác.
- **INVALID_ARGUMENT**: request không thỏa điều kiện đầu vào.
- **RESOURCE_EXHAUSTED**: vượt giới hạn tài nguyên/quota.
- **DEADLINE_EXCEEDED**: không hoàn thành trong thời hạn được yêu cầu.

Không đánh giá RPC chỉ bằng **HTTP status**. Với HTTP/2, status gRPC có thể nằm trong trailer (hoặc phần header trong một số trường hợp); nhiều phản hồi lỗi gRPC ở tầng ứng dụng vẫn có HTTP **200**, kèm **grpc-status** khác 0. Test phải kiểm tra status gRPC, message và dữ liệu trả về, cũng như thời điểm stream đóng.

### 7.3. Các rủi ro cần ưu tiên ở gRPC

- **Xác thực và phân quyền method/object:** metadata hợp lệ không bảo đảm caller có quyền xem id của người dùng khác.
- **Interceptor/middleware:** kiểm tra có áp dụng nhất quán cho unary và streaming RPC hay không.
- **Kiểu dữ liệu Protobuf:** kiểm tra giá trị mặc định, trường tùy chọn và sự khác biệt giữa giá trị thiếu và giá trị bằng 0 khi xử lý nghiệp vụ; điều này phụ thuộc schema/presence của Protobuf.
- **Giới hạn tài nguyên:** kích thước message, số stream đồng thời, tốc độ, deadline, hủy request và backpressure.
- **Error handling:** mã trạng thái phù hợp, không để lộ stack trace hoặc thông tin nhạy cảm trong status message.
- **Gọi dịch vụ nội bộ:** mTLS, danh tính service, quyền theo service/method và ranh giới tenant.

SAST có thể tìm lỗ hổng trong các method handler hoặc interceptor; DAST cần **client/harness hiểu gRPC** và schema phù hợp. Cần kiểm thử streaming với thông điệp thật và quan sát trạng thái, không lấy một lệnh unary thành công làm đại diện cho cả service.

## 8. Lập ma trận kiểm thử chung cho cả bốn giao diện

Một danh mục kiểm thử tốt có hai chiều: **giao diện/entry point** và **kiểm soát bảo mật**. Mẫu ban đầu:

| Kiểm soát | REST | GraphQL | WebSocket | gRPC |
| --- | --- | --- | --- | --- |
| Xác thực | Header, cookie trên từng request | HTTP request và kết nối subscription | Handshake và phiên còn sống | Metadata, interceptor trên RPC/stream |
| Phân quyền tài nguyên | Object ID trong route/query/body | Field/resolver, object ID, nested data | Channel, loại message, event nhận | Method + ID trong Protobuf, từng stream |
| Validate đầu vào | URL, query, JSON/form/multipart | Arguments, variables, input types | Message schema và thứ tự trạng thái | Protobuf fields, constraints nghiệp vụ |
| Kiểm soát tải | Rate limit request/endpoint | Query complexity, alias, batching, pagination | Message rate, connection/subscription count | Message size, concurrent streams, deadline |
| Lỗi và bằng chứng | HTTP status, body, headers | HTTP + data/errors và path | Handshake + frame + close code/event | grpc-status, trailers, response/stream |
| Bao phủ | Method × route × role | Operation × field × role | Message × state × role | RPC × stream type × role |

Từ bảng này, xây các trường hợp kiểm thử có thể chạy lại:

1. **Positive case:** chủ thể có quyền gọi đúng chức năng với dữ liệu hợp lệ.
2. **Negative authentication:** không gửi credential, gửi credential hết hạn hoặc không hợp lệ.
3. **Negative authorization:** dùng người dùng B với tài nguyên của A, kiểm tra cả field và event ở kênh liên quan.
4. **Input boundaries:** dữ liệu thiếu, sai kiểu, rỗng, vượt giới hạn và sự kết hợp của nhiều tham số.
5. **Business state:** thao tác ở trạng thái không hợp lệ, lặp request/message, đứt kết nối/stream.
6. **Load/resource boundaries:** kiểm tra giới hạn trong mức được cấp phép, tránh gây gián đoạn môi trường.
7. **Evidence:** lưu request/operation/message đã làm sạch, kết quả dự kiến, kết quả thực tế, tài khoản thử, phiên bản service và kết luận.

### 8.1. Ví dụ kiểm thử quyền xem đơn hàng

Giả sử có hai người dùng thử **user A**, **user B** và đơn hàng **o101** của A:

| Kênh | Ca có quyền | Ca vượt quyền | Bằng chứng cần lưu |
| --- | --- | --- | --- |
| REST | A gọi GET /orders/o101 | B gọi cùng URL | HTTP status, body, đối tượng trả về |
| GraphQL | A query order(id:o101) | B query cùng ID và thêm nested fields | data/errors, field nào bị che hoặc từ chối |
| WebSocket | A subscribe order:o101 | B yêu cầu subscribe order:o101 | Event nhận được, phản hồi từ chối, trạng thái phiên |
| gRPC | A gọi GetOrder(id=o101) | B gọi cùng RPC | grpc-status, body message, metadata an toàn |

**Điều kiện đạt:** B không nhận được dữ liệu hoặc sự kiện vượt quyền ở bất kỳ giao diện nào. Không ép tất cả giao diện phải dùng cùng một HTTP code: GraphQL, WebSocket và gRPC biểu diễn lỗi khác nhau. Xác minh cả khả năng dữ liệu bị lộ **một phần** qua nested field hoặc event stream.

### 8.2. Những phép thử không thể sao chép nguyên xi giữa các giao diện

- Thử **405 Method Not Allowed** có ý nghĩa với một REST endpoint HTTP, nhưng không tương đương việc kiểm tra một GraphQL mutation trái quyền.
- Đếm số **HTTP requests** không đo đầy đủ chi phí GraphQL có alias hoặc gRPC/WebSocket stream kéo dài.
- Thử **CSRF** trên REST/GraphQL dùng cookie cần xét ngữ cảnh browser và chính sách chống CSRF; với WebSocket dùng cookie cần chú ý Origin và bảo vệ phiên, trong khi cơ chế RPC nội bộ có bề mặt khác.
- Quét thiếu **Content-Type** ảnh hưởng REST/GraphQL over HTTP; với gRPC cần kiểm tra định dạng Protobuf, metadata và trạng thái RPC.
- Trả **101** ở WebSocket hoặc **200** ở HTTP của một RPC gRPC không chứng minh chức năng sau đó thành công hoặc đã phân quyền đúng.

## 9. Công cụ SAST và DAST nên được phân công như thế nào?

### 9.1. SAST: nhìn mã nguồn, resolver và handler

Trong **Semgrep**, rule theo framework có thể phát hiện pattern nguy hiểm (SQL string concatenation, path traversal, dùng hàm nguy hiểm) trong REST controller, GraphQL resolver, WebSocket handler hoặc gRPC method. **CodeQL** có thể cung cấp phân tích đường đi dữ liệu từ source đến sink đối với ngôn ngữ và kiểu phân tích được hỗ trợ.

Đầu vào có thể khác nhau:

| Giao diện | Source trong mã cần xem | Sink/kiểm soát cần xác minh |
| --- | --- | --- |
| REST | Path/query/body/header | Truy vấn SQL, file I/O, SSRF, output HTML, authorization |
| GraphQL | Resolver args, variables, context | Data loader, truy vấn DB, field resolver, policy theo field |
| WebSocket | Handshake identity, parsed message, channel ID | Subscription registry, publish, lệnh nghiệp vụ, event routing |
| gRPC | Request message, metadata, stream message | Method handler, interceptor, DB/service call, stream send |

**Không mặc định** một rule SAST biết được toàn bộ logic xác thực và phân quyền nếu framework, annotation hoặc thư viện của dự án không nằm trong phạm vi phân tích. Cần xác minh bằng code review và test đúng trạng thái. Cảnh báo công cụ là giả thuyết để triage; không có cảnh báo không có nghĩa không có rủi ro.

### 9.2. DAST: cần công cụ hiểu đúng giao thức

| Loại giao diện | Cách tiếp cận DAST phù hợp | Giới hạn cần ghi vào báo cáo |
| --- | --- | --- |
| REST | ZAP proxy/spider, OpenAPI import khi hỗ trợ; test bằng HTTP client | Thiếu route ẩn, dữ liệu bắt buộc, trạng thái nghiệp vụ, tài khoản |
| GraphQL | Client biết schema, test operations/variables; ZAP GraphQL add-on nếu cài và hỗ trợ | Một URL không đại diện toàn schema; giới hạn introspection |
| WebSocket | Proxy/recorder hỗ trợ WebSocket, kịch bản message/state có xác thực | Baseline HTTP scan không đủ cho frame sau handshake |
| gRPC | grpcurl, test client gRPC hoặc harness từ .proto; quan sát status/stream | HTTP crawler chung không hiểu Protobuf/RPC và streaming |

**ZAP baseline** thường tập trung vào crawl và passive scan phần HTTP có thể truy cập. Nó không tự động thực hiện đầy đủ active scan, authorization testing hoặc stateful testing trên mọi protocol. Mọi active scan/phép thử có khả năng thay đổi trạng thái chỉ chạy trên môi trường và phạm vi được cho phép.

Để tránh kết luận sai, báo cáo phải phân biệt:

- **Không phát hiện lỗi trên phần đã kiểm tra.**
- **Không kiểm tra được** vì không có schema, token, kết nối hoặc trạng thái phù hợp.
- **Scan thất bại** do cấu hình, hạ tầng, timeout hoặc lỗi công cụ.
- **Cảnh báo cần xác minh** và **lỗ hổng đã được xác nhận**.

## 10. Quy trình lập kế hoạch kiểm thử từ thiết kế đến CI/CD

### Giai đoạn A — Khám phá và xác định phạm vi

Tạo **inventory** cho từng kênh và gắn với chức năng nghiệp vụ. Lấy hợp đồng từ OpenAPI, GraphQL schema, WebSocket message specification hoặc .proto; đối chiếu route/handler trong code và đường vào qua gateway. Xác định môi trường, tài khoản, dữ liệu thử, yêu cầu khôi phục và mức tải cho phép.

Mẫu inventory đơn giản:

| ID | Giao diện | Entry point | Auth | Rủi ro ưu tiên | Cách kiểm tra |
| --- | --- | --- | --- | --- | --- |
| E1 | REST | GET /api/orders/:id | Bearer token | BOLA | HTTP integration test + ZAP |
| E2 | GraphQL | Query.order và Order.owner | Auth context | Field-level authorization | GraphQL integration test |
| E3 | WebSocket | /ws/orders, subscribe order:id | Cookie/session | Unauthorized subscription | Stateful WS test |
| E4 | gRPC | OrderService/GetOrder, WatchOrder | Service metadata | Object/stream authorization | gRPC client test |

### Giai đoạn B — Thiết kế bộ ca và dữ liệu thử

Với mỗi mục, tối thiểu có **một ca thành công**, **một ca từ chối xác thực**, **một ca vượt quyền** và **các ca dữ liệu biên phù hợp**. Với kênh có trạng thái, bổ sung disconnect/reconnect, thời điểm hết hạn phiên và thứ tự message. Chuẩn bị dữ liệu có quyền sở hữu khác nhau và khả năng reset. Mọi test phải có **assertion** về dữ liệu hoặc event được trả về, không chỉ về mã trạng thái hoặc việc kết nối thành công.

### Giai đoạn C — Chạy SAST, sau đó thử nghiệm động có kiểm soát

1. Chạy **Semgrep/CodeQL** cho repository và rule phù hợp stack; đọc code path, xác minh điều kiện để phát hiện là lỗi thật.
2. Deploy bản build có định danh commit lên staging/lab; kiểm tra health và tạo dữ liệu fixture.
3. Chạy DAST HTTP/API với đúng tài khoản, body, schema và policy. Bổ sung test GraphQL, WebSocket, gRPC bằng client hiểu giao thức.
4. Đối chiếu SAST và DAST: finding mã có đường đi runtime nào; vấn đề runtime có xuất hiện ở mã, middleware hay cấu hình triển khai?
5. Triage, sửa nguyên nhân, thêm regression test và chạy lại phần kiểm tra liên quan.

~~~mermaid
flowchart TD
    I["Inventory: REST / GraphQL / WS / gRPC"] --> T["Threat model + role/test data"]
    T --> S["SAST: Semgrep / CodeQL"]
    S --> D["Deploy staging"]
    D --> R["HTTP + GraphQL DAST"]
    D --> W["WebSocket stateful tests"]
    D --> P["gRPC method/stream tests"]
    R --> E["Tổng hợp bằng chứng"]
    W --> E
    P --> E
    E --> V{"Finding được xác minh?"}
    V -->|Có| F["Sửa + regression test"]
    F --> S
    V -->|Không hoặc cần thêm dữ liệu| A["Triage/ghi rõ giới hạn"]
~~~

### Giai đoạn D — Đưa vào CI/CD theo độ ổn định và mức rủi ro

| Điểm chạy | Kiểm tra nên chạy | Điều kiện đạt |
| --- | --- | --- |
| Pull request | SAST, unit test validation/authorization, contract/schema checks | Không có lỗi mới đáp ứng tiêu chí chặn đã được thống nhất |
| Sau deploy staging | REST/GraphQL smoke + bảo mật cơ bản, xác thực và BOLA test | Endpoint/operation quan trọng chạy đúng với user test |
| Sau khi staging ổn định | WebSocket message/state test, gRPC unary/stream test | Không rò rỉ dữ liệu sai quyền, không lỗi luồng nghiêm trọng |
| Lịch kiểm tra được cấp phép | DAST sâu hơn, kiểm tra giới hạn tài nguyên trong ngưỡng an toàn | Báo cáo có scope, coverage và finding đã phân loại |
| Trước phát hành | Tổng hợp rủi ro, ngoại lệ, bản sửa và độ bao phủ | Gate dựa trên chính sách và người chịu trách nhiệm |

Pipeline mẫu ở **mức thiết kế** (các job là nhãn công việc, không phải cấu hình CI có thể chạy ngay):

~~~yaml
pipeline:
  pull_request:
    - sast_semgrep_and_codeql
    - unit_and_authorization_tests
    - api_schema_contract_checks
  staging:
    - deploy_test_build
    - seed_isolated_test_data
    - rest_graphql_security_smoke
    - websocket_stateful_security_tests
    - grpc_unary_and_stream_security_tests
    - collect_sanitized_reports
  scheduled_staging:
    - authorized_dast_scans
    - review_coverage_and_exceptions
~~~

Khi triển khai thật phải ánh xạ các job này sang hệ CI đang dùng, pin phiên bản công cụ, quản lý token bằng secret store, giới hạn quyền của runner, làm sạch report và thiết kế cơ chế cleanup fixture. Không đặt tài khoản hoặc token thật trong cấu hình mẫu và không đưa request chứa credential vào artifact công khai.

Ban đầu nên chạy **quan sát và triage**, sau đó mới chặn theo **finding mới đã xác minh hoặc điều kiện có độ tin cậy phù hợp**. Với repository hoặc API nhiều cảnh báo tồn đọng, dùng baseline và kế hoạch xử lý thay vì chặn tất cả ngay lập tức. Một job không kết nối được gRPC hoặc thiếu WebSocket credential là **không được kiểm tra**, không thể tính là pass.

## 11. Đo mức bao phủ và ưu tiên công việc

Số lần quét và số alert không đủ để đo chất lượng kiểm thử. Hãy báo cáo **những phần thực sự được chạm đến**:

| Giao diện | Mẫu số bao phủ phù hợp | Dấu hiệu bao phủ chưa đủ |
| --- | --- | --- |
| REST | Method × route × vai trò × loại body quan trọng | Chỉ quét trang public hoặc không có dữ liệu hợp lệ |
| GraphQL | Query/mutation/subscription × field nhạy cảm × vai trò | Chỉ gọi introspection hoặc một query đơn giản |
| WebSocket | Loại message × trạng thái kết nối × vai trò × channel | Chỉ thực hiện handshake, không subscribe/receive |
| gRPC | Service/method × kiểu stream × vai trò × trạng thái lỗi | Chỉ gọi một unary RPC và không đọc grpc-status |

Ví dụ báo cáo: **REST 12/15 method-route được gọi qua vai trò phù hợp; GraphQL 8/11 operation được kiểm tra quyền, còn 3 operation chưa có test fixture; WebSocket 4/6 loại message đã có assertion; gRPC 3/5 method đã được gọi, thiếu hai streaming method**. Các con số chỉ minh họa cách đo; phải lấy từ inventory và bằng chứng chạy thực tế.

Thứ tự ưu tiên không bắt buộc giống nhau giữa các hệ thống. Có thể chọn theo:

1. **Mức phơi lộ:** API public, WebSocket có cookie hoặc gRPC được mở qua gateway có rủi ro tiếp cận khác service nội bộ bị phân đoạn nghiêm ngặt.
2. **Độ nhạy dữ liệu:** danh tính, giao dịch, quyền quản trị, dữ liệu đa tenant và thông điệp thời gian thực.
3. **Độ phức tạp luồng:** GraphQL nhiều resolver, WS stateful, gRPC streaming thường cần test chuyên biệt hơn.
4. **Lịch sử lỗi và thay đổi:** module vừa sửa phân quyền, thêm field hoặc đổi gateway cần được kiểm thử hồi quy sớm.
5. **Mức độ kiểm soát hiện tại:** có schema, test fixture, người sở hữu và khả năng xác minh finding hay chưa.

## 12. Mẫu báo cáo phát hiện để đội phát triển xử lý được

Một phát hiện nên có:

| Trường | Ví dụ minh họa |
| --- | --- |
| Định danh | SEC-ORDER-014 |
| Kênh và vị trí | GraphQL Query.order → Order.owner.email |
| Bản build/môi trường | Commit và staging deployment cụ thể |
| Vai trò/tài nguyên | User B, đơn o101 của user A |
| Điều kiện kiểm thử | Operation, variables, auth context và phiên làm việc đã làm sạch |
| Kết quả kỳ vọng | User B không thấy dữ liệu của A |
| Kết quả quan sát | Trả về email chủ đơn trong nested field |
| Mức độ và căn cứ | Đánh giá phơi lộ, ảnh hưởng và khả năng tái hiện |
| Cách sửa đề xuất | Thực thi quyền ở resolver/service dữ liệu |
| Bằng chứng đóng | Integration test với A/B + kết quả chạy lại |

Nếu chưa có dữ liệu khẳng định lỗi, đánh dấu **cần xác minh** và nêu rõ phần còn thiếu. Nếu phân loại **false positive**, phải chỉ ra bằng chứng kỹ thuật vì sao phát hiện không tạo thành vấn đề trong ngữ cảnh thực tế. Nếu chấp nhận rủi ro thật, cần người duyệt, lý do và thời hạn xem xét lại; không gộp vào false positive.

Đối với WebSocket và gRPC, báo cáo nên kèm **trình tự message/RPC**, thời điểm đóng kết nối hoặc stream và mã lỗi ở tầng tương ứng. Với GraphQL, lưu operation, variables, data/errors và field path, đã loại bỏ dữ liệu nhạy cảm.

## 13. Bài thực hành tổng hợp

Hãy giả định bạn được giao kiểm thử hệ thống staging có:

- REST **GET /orders/:id** và **POST /orders/:id/cancel**;
- GraphQL **order(id)**, **cancelOrder(id)** và **Order.owner.email**;
- WebSocket **/ws/orders** với message **subscribe(orderId)**;
- gRPC **OrderService/GetOrder** và **WatchOrder** (server streaming).

**Yêu cầu thực hành:**

1. Lập inventory gồm method/operation/message/RPC, đường dẫn hay schema tham chiếu và nguồn credential.
2. Chuẩn bị user A/B và hai đơn hàng do mỗi người sở hữu; nêu cách reset dữ liệu.
3. Viết ma trận kiểm thử để xác minh A chỉ xem/hủy/subscribe đơn của A, B chỉ xem/hủy/subscribe đơn của B; kiểm tra cả nested field GraphQL và gRPC stream.
4. Chọn một rule Semgrep/CodeQL phù hợp stack để tìm vị trí mã xử lý ID hoặc nơi dữ liệu đến thao tác nhạy cảm; ghi hạn chế nếu rule không mô hình hóa phân quyền.
5. Dùng DAST hoặc integration test phù hợp từng kênh, ghi bằng chứng request/message/status, kết luận và phần chưa bao phủ.
6. Đề xuất tối thiểu một job PR và một nhóm job staging trong CI/CD; xác định điều kiện fail có căn cứ, cách bảo vệ secret và xử lý scan failure.

**Tiêu chí hoàn thành:** giải thích được tại sao **bốn đường vào cùng một tài nguyên** đều cần kiểm tra quyền, chứng minh được ít nhất một ca có quyền và một ca từ chối quyền cho mỗi kênh, ghi đúng trạng thái lỗi của từng giao diện và không đánh đồng “scanner chạy xong” với “đã kiểm tra đầy đủ”.

## 14. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một DAST scanner truy cập thành công **POST /graphql** vẫn có thể bỏ sót phần lớn rủi ro bảo mật GraphQL?

**Câu 2.** WebSocket trả **101 Switching Protocols**. Có thể kết luận người dùng đã được kiểm tra quyền subscribe vào mọi channel chưa?

**Câu 3.** Một gRPC method trả HTTP **200** nhưng trailer có **grpc-status: 7**. Kết quả RPC này là thành công hay bị từ chối?

**Câu 4.** Đã sửa lỗi BOLA ở REST **GET /orders/:id**. Vì sao vẫn phải kiểm tra GraphQL resolver, WebSocket subscription và gRPC handler?

**Câu 5.** Khi một job WebSocket trong CI không nhận được credential thử và không gửi được message nào, nên báo **pass**, **fail bảo mật**, hay **scan failure/chưa được kiểm tra**?

**Gợi ý trả lời:**

1. Một URL có thể chứa nhiều operation/resolver/field; scanner cần schema, variables, quyền và các ca hợp lệ để đi đến chúng.
2. Chưa. Handshake chỉ thiết lập kênh; cần kiểm tra xác thực và phân quyền cho từng subscription, message và event.
3. **grpc-status 7 = PERMISSION_DENIED**: RPC không thành công ở tầng gRPC; chỉ nhìn HTTP 200 sẽ đánh giá sai.
4. Cùng tài nguyên có thể được truy cập qua các handler hoặc tầng dịch vụ khác, nên phải xác minh quyền áp dụng nhất quán trên mọi đường vào.
5. **Scan failure/chưa được kiểm tra**; cần khắc phục cấu hình hoặc credential trước khi ghi nhận kiểm tra thành công.

**Ghi nhớ:** Với REST, lập kế hoạch theo **method và tài nguyên**; với GraphQL theo **operation, field và resolver**; với WebSocket theo **message và trạng thái kết nối**; với gRPC theo **RPC method và loại stream**. Kết hợp SAST để kiểm tra đường đi mã và DAST/test client để xác minh hành vi thực tế, luôn gắn với vai trò, phạm vi, bằng chứng và CI/CD.
