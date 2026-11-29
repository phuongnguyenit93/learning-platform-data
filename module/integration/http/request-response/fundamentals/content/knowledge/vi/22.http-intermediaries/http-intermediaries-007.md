# Via và dấu vết chuyển tiếp qua các trung gian

Khi gọi `https://api.example/v1/orders/42`, client có thể đi qua CDN, reverse proxy, API gateway và service mesh trước khi tới backend. Từng thành phần có thể dùng HTTP/1.1, HTTP/2 hoặc HTTP/3 khác nhau, kết thúc TLS, đổi kết nối upstream, kiểm tra cache hoặc trả lỗi. Nếu chỉ nhìn status code cuối cùng, rất khó biết **request thực sự đi qua những điểm HTTP forwarding nào** và phiên bản HTTP nào đã được nhận trên mỗi chặng.

Trường **`Via`** của HTTP được thiết kế để giúp mô tả các **intermediary đã chuyển tiếp một thông điệp**. Nó hữu ích khi phân tích chuỗi trung gian, khả năng giao thức, vòng lặp request và sự khác biệt giữa request/response path. Tuy nhiên, `Via` là **metadata trong HTTP message**, không phải một log được ký số, không tự xác thực proxy đã khai báo nó, và không thay thế distributed tracing.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mô-đun hướng đến việc hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Trong bài này, chúng ta tập trung vào dấu vết chuyển tiếp và cách đọc bằng chứng ở **từng hop**.

Sau khi học, bạn sẽ có thể:

- Giải thích `Via` dùng để làm gì, giới hạn của nó và cú pháp theo RFC 9110.
- Đọc `received-protocol`, `received-by`, pseudonym và comment tùy chọn trong mỗi phần tử `Via`.
- Phân biệt thứ tự phần tử trên **request** và **response**; không nhầm phiên bản HTTP của hop nhận với hop gửi kế tiếp.
- Phân biệt `Via` với `Forwarded`, `X-Forwarded-*`, `traceparent`, request ID, socket peer và access log.
- Đọc các hành trình HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3, TLS termination và backend selection mà không suy ra quá mức từ `Via`.
- Biết cách dùng `Max-Forwards` với `OPTIONS`/`TRACE` để hiểu chẩn đoán hop, đồng thời nhận diện giới hạn và rủi ro vận hành.
- Phân tích vấn đề riêng tư, giả mạo, mất/ghép giá trị `Via`, loop, cache hit, tunnel, redirect và các mã lỗi thường gặp.
- Thực hành Java 11 mô phỏng việc **tạo/đọc dấu vết chuyển tiếp trong bộ nhớ**, không gửi request ra mạng.

## 1. Via trả lời câu hỏi nào?

Một đường đi minh họa:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP/2"| E["CDN edge"]
    E -->|"HTTP/1.1"| G["API gateway"]
    G -->|"HTTP/2"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

Mỗi hop có thể có một **kết nối** và một **phiên bản HTTP** riêng. Khi một intermediary thực hiện HTTP message forwarding và thêm dấu vết theo quy tắc giao thức, phần tử `Via` của nó mô tả **protocol mà chính nó đã nhận thông điệp** cùng định danh cho intermediary ấy.

Ví dụ, request được gửi tới origin có thể mang:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 2 cdn-edge, 1.1 api-gateway
Accept: application/json

~~~

Trong **mô hình cụ thể** này:

- `2 cdn-edge` có thể chỉ CDN đã nhận request qua HTTP/2 từ client.
- `1.1 api-gateway` có thể chỉ gateway nhận request qua HTTP/1.1 từ CDN.
- Request origin nhận qua HTTP/2 **không được suy ra trực tiếp từ phần tử cuối `1.1 api-gateway`**; đó là phiên bản mà gateway **đã nhận**, không nhất thiết phiên bản gateway **đã dùng để gửi upstream**.

Transcript H1 trên chỉ là ví dụ cách hiện thực trong một hop H1; nếu origin nhận H2 thì field block logic sẽ được trình bày theo kiểu H2, không có H1 request line. Mấu chốt là `Via` có thể đi cùng HTTP semantics qua nhiều phiên bản.

### 1.1. Via có những mục đích thực tế

Theo ngữ nghĩa HTTP, `Via` có thể hỗ trợ:

1. **Theo dõi message forwarding:** biết thông điệp đã đi qua những intermediary được khai báo nào.
2. **Chẩn đoán khả năng giao thức:** thấy protocol phiên bản nhận được ở các điểm đã bổ sung `Via`.
3. **Nhận diện và hạn chế vòng lặp:** so dấu vết và cấu hình route để phát hiện request quay lại proxy.
4. **Điều tra lỗi giao thức:** tìm ranh giới HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3 trong một kiến trúc phức tạp.
5. **Giữ thông tin khi forwarding:** tránh phải đoán hoàn toàn từ một status cuối.

### 1.2. Via không trả lời được mọi câu hỏi

| Câu hỏi | `Via` tự trả lời được không? | Cần thêm nguồn gì? |
|---|---|---|
| Intermediary nào **khai báo** đã forward message? | Có, trong giới hạn chuỗi `Via` | Cấu hình/log để xác minh |
| Protocol HTTP mà intermediary khai báo đã nhận? | Có, qua `received-protocol` | ALPN/connection metrics để đối chiếu |
| IP của người dùng cuối? | **Không** | Socket peer và trusted `Forwarded`/`X-Forwarded-For`, khi cần |
| User đã đăng nhập là ai? | **Không** | Session/token và authentication |
| TLS có bảo vệ tất cả hop? | **Không** | TLS configuration và telemetry từng hop |
| Backend instance nào xử lý? | **Không nhất thiết** | Route logs, upstream pool/instance, trace span |
| Request có đi qua CDN cache hit? | Không suy đầy đủ | CDN cache/access logs, response metadata |
| Danh sách `Via` có phải chứng cứ mật mã? | **Không** | Authenticated peer, log đáng tin, tracing bảo vệ |

**Nguyên tắc:** `Via` là **dấu vết do message mang theo**, không phải bản đồ topology đầy đủ đã được xác minh.

## 2. Cú pháp Via theo RFC 9110

Một giá trị `Via` gồm danh sách các *received-protocol* và *received-by*, có thể có comment tùy chọn:

~~~text
Via: 1.1 proxy-a, 2 gateway-b
     └───────┘  └─────────┘
      element 1    element 2
~~~

Dạng ngữ pháp được tóm lược:

~~~abnf
Via               = # ( received-protocol RWS received-by [ RWS comment ] )
received-protocol = [ protocol-name "/" ] protocol-version
received-by       = ( uri-host [ ":" port ] ) / pseudonym
protocol-name     = token
protocol-version  = token
pseudonym         = token
~~~

Ký hiệu trên dựa trên ABNF của HTTP (RFC 9110): dấu `#` biểu thị cú pháp danh sách theo quy tắc HTTP fields; `RWS` là khoảng trắng bắt buộc; `comment` có quy tắc cú pháp riêng.

### 2.1. `received-protocol`: giao thức mà proxy đã nhận

~~~http
Via: 1.1 proxy-a
~~~

`1.1` là phiên bản protocol mà proxy khai báo đã **nhận message**. Tên protocol `HTTP/` thường có thể lược bỏ khi là HTTP:

~~~http
Via: HTTP/1.1 proxy-a
~~~

Hai ví dụ trên tương đương về ý tưởng của một HTTP/1.1 received-protocol. **Không tự điền `1.1` chỉ vì một proxy là phần mềm cũ hoặc vì backend đang chạy H1**; giá trị phải dựa trên protocol của **hop inbound**.

### 2.2. `received-by`: tên, host:port hoặc pseudonym

~~~http
Via: 1.1 edge.example
~~~

~~~http
Via: 1.1 edge.example:8080
~~~

~~~http
Via: 1.1 edge-a
~~~

`received-by` giúp nhận diện intermediary theo cách được phép công bố. Có thể dùng tên host, host và port, hoặc **pseudonym** không bộc lộ tên máy thực. Không bắt buộc phải đưa IP nội bộ, hostname của pod hay tên deployment chi tiết vào response hướng tới Internet.

**Một pseudonym không phải chứng thư số.** Attacker vẫn có thể tự gõ `Via: 1.1 edge-a`. Vì thế đừng đưa tên này vào allowlist authentication như thể nó là peer identity đã được xác minh.

### 2.3. Comment là tùy chọn, không dành cho secrets

~~~http
Via: 1.1 edge-a (public edge), 2 gateway-b
~~~

Comment có thể hỗ trợ chẩn đoán nhưng không nên làm lộ tên service nội bộ, access token, tenant ID hay cấu hình nhạy cảm. Khi parse, không dùng phép `split(",")` ngây thơ trên **mọi** giá trị raw nếu chưa xử lý đúng comment/quoted forms theo grammar; dấu phân cách nằm trong vùng cú pháp khác có thể khiến parser tự viết hiểu sai.

### 2.4. Dấu phẩy là thứ tự các received hops

~~~http
Via: 1.1 edge-a, 2 gateway-b, 1.1 service-proxy-c
~~~

Thứ tự trong field quan trọng: mỗi intermediary forward có thể **append** thông tin nhận của mình, nên những phần tử xuất hiện theo thứ tự chuyển tiếp trong chuỗi được ghi nhận.

Đừng sắp xếp danh sách alphabetically hoặc loại trùng bằng cách ghép tên proxy, vì cùng một tên có thể xuất hiện do topology phức tạp hoặc một vòng lặp thực sự.

### 2.5. Field lines lặp và danh sách

Hai dòng:

~~~http
Via: 1.1 edge-a
Via: 2 gateway-b
~~~

có thể biểu diễn một field dạng danh sách mà recipient cần hiểu theo các quy tắc kết hợp HTTP fields, giữ **thứ tự** các phần tử. Không có quy tắc “chỉ lấy dòng Via cuối cùng để biết tất cả hops”, và càng không dùng việc `Via` là list để áp dụng cùng cách xử lý cho `Set-Cookie` — trường đó có ngoại lệ riêng.

### 2.6. Port, IPv6 và token cần parser đúng

Nếu `received-by` dùng literal IPv6, ngữ pháp URI host cần được tôn trọng:

~~~http
Via: 1.1 [2001:db8::10]:8080
~~~

`2001:db8::10` thuộc dải IPv6 dành cho tài liệu. Dấu `[ ]` và `:8080` có ý nghĩa riêng; không thể dùng `split(":")` để lấy host/port khi có IPv6.

Giới hạn kích thước, số entries, số comment và số byte trước khi parse field do phía ngoài có thể gửi. Một field đúng cú pháp nhưng cực dài vẫn có thể gây quá tải hoặc phình log.

## 3. Request đi qua nhiều proxy: Via tăng theo chặng

Giả sử:

~~~text
Client --H2--> CDN edge --H1--> Gateway --H2--> Origin
~~~

Từng intermediary bổ sung entry khi forwarding request:

| Bước | Intermediary nhận message bằng | `Via` khi request được forward tiếp |
|---|---|---|
| Client gửi tới CDN | HTTP/2 | Request đầu tiên có thể chưa có `Via` |
| CDN → gateway | CDN nhận H2 | `Via: 2 edge-a` |
| Gateway → origin | Gateway nhận H1 | `Via: 2 edge-a, 1.1 gateway-b` |
| Origin xử lý | Origin nhận H2 | Đọc giá trị đã đi kèm request |

Ở chặng cuối, field block logic H2 ở origin có thể là:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42
via: 2 edge-a, 1.1 gateway-b
accept: application/json
~~~

Đây **không** phải byte H2 trên wire; H2 dùng binary frames và field block encoding. `:authority` nêu HTTP target authority, còn `via` là regular field mô tả những intermediary đã forward message theo lời khai.

### 3.1. Điểm dễ nhầm: entry là protocol inbound

Trong ví dụ trên:

~~~text
CDN nhận HTTP/2 → nó có thể ghi Via: 2 edge-a
CDN gửi HTTP/1.1 → gateway nhận H1
Gateway ghi thêm Via: 1.1 gateway-b
Gateway gửi HTTP/2 → origin nhận H2
~~~

Vì thế **`1.1 gateway-b` không có nghĩa gateway đã gửi H1 đến origin**. Nó chỉ ghi gateway đã **nhận H1** từ CDN. Muốn biết outbound protocol, phải xem upstream connection/ALPN/telemetry hoặc hop tiếp theo nếu nó cũng là intermediary ghi nhận thông tin inbound tương ứng.

### 3.2. Via không định nghĩa public URL

Client yêu cầu:

~~~text
https://api.example/v1/orders/42
~~~

Gateway có thể rewrite:

~~~text
https://orders.internal:8443/orders/42
~~~

Nhưng `Via: 2 edge-a, 1.1 gateway-b` **không mô tả đường dẫn, path rewrite, authority hoặc backend IP**. Muốn biết request target qua các hop, dùng log target URI, cấu hình route và metadata đã được tin cậy.

### 3.3. Khi có nhiều bản sao backend

Một pool `orders-1`, `orders-2` và `orders-3` có thể nằm sau cùng một gateway. `Via` thường chỉ thấy entry từ gateway, không đảm bảo nêu instance nào đã xử lý. Không dùng Via thay trace span hoặc upstream instance ID.

## 4. Response đi ngược: Via của response là chuỗi nhận response

Hãy xét:

~~~text
Request:
Client → Edge → Gateway → Origin

Response:
Origin → Gateway → Edge → Client
~~~

Đối với **response**, mỗi intermediary có thể thêm entry về protocol **mà nó đã nhận response** trên đường chuyển tiếp response. Vì vậy chuỗi `Via` mà **client nhìn thấy** không bắt buộc giống chuỗi `Via` của request mà origin nhìn thấy.

Giả sử các chặng:

~~~text
Client --H2--> Edge --H1--> Gateway --H2--> Origin
Client <--H2-- Edge <--H1-- Gateway <--H2-- Origin
~~~

Ta có thể có:

| Chỗ quan sát | Dấu vết minh họa | Cách hiểu |
|---|---|---|
| Origin nhận request | `Via: 2 edge-a, 1.1 gateway-b` | Edge nhận H2; gateway nhận H1 |
| Gateway nhận response origin | Chưa có Via do gateway thêm cho response | Gateway đang nhận H2 từ origin |
| Edge nhận response đã forward | `Via: 2 gateway-b` | Gateway đã nhận H2 response |
| Client nhận response | `Via: 2 gateway-b, 1.1 edge-a` | Edge đã nhận H1 response từ gateway |

Response về client có thể được trình bày dễ đọc:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Via: 2 gateway-b, 1.1 edge-a
Cache-Control: no-store

~~~

Transcript H1 trên chỉ là ví dụ hiển thị: trong mô hình client thực nhận H2, status được truyền bằng `:status` và field name lowercase, không phải start-line H1. Ta hiển thị H1 ở đây chỉ để dễ đọc syntax; **đừng suy client dùng H1** từ cách in tài liệu.

### 4.1. Vì sao request Via và response Via khác thứ tự?

Trên request, mỗi proxy append theo hướng **client tới origin**; trên response, mỗi proxy append theo hướng **origin tới client**. Vì thế “dấu vết request” và “dấu vết response” mô tả **hai lần forwarding khác nhau**, dù cùng một vòng trao đổi.

Không xây một trình kiểm tra yêu cầu `Via` trong response phải là chuỗi request đảo ngược **chính xác từng byte**: cache, route bất đối xứng, origin-generated `Via`, cấu hình ẩn danh, failover và các intermediary khác nhau có thể tạo dấu vết khác.

### 4.2. Nếu response do gateway tự tạo

Gateway có thể chặn authentication hoặc trả lỗi vì không có healthy backend:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0

~~~

Trong trường hợp đó **origin không tạo response** cho request này. `Via` của response không thể được diễn giải như bằng chứng có một origin hop đã trả nội dung. Khi debug cần biết **response source** (gateway, cache, WAF hay origin) từ log hoặc telemetry tin cậy.

### 4.3. Nếu đường response không hoàn toàn đối xứng

Kiến trúc distributed edge, mesh hoặc intermediate caches có thể làm request/response chain khác theo từng message. Via phản ánh **những forwarding applications đã ghi nhận trên message đó**, không bảo đảm cung cấp một sơ đồ tuyến vật lý đối xứng.

## 5. HTTP/1.1, HTTP/2 và HTTP/3 qua Via

`Via` là một **HTTP field có ngữ nghĩa chung**, nên được dùng trong các thông điệp HTTP ở nhiều phiên bản. Nhưng cách đóng khung message trên wire khác nhau:

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start-line | `GET /... HTTP/1.1` hoặc status-line | Không dùng start-line dạng text | Không dùng start-line dạng text |
| Authority | `Host` | `:authority` | `:authority` |
| Status | Status-line trong response | `:status` | `:status` |
| Header/field encoding | Header lines | Binary field blocks + frames | Field sections qua QUIC |
| Multiplexing streams | Không như H2/H3 | Có | Có |
| `Via` | Field trong H1 message | Regular field với tên `via` lowercase | Regular field với tên `via` lowercase |
| Hop-by-hop `Connection` | Có ngữ nghĩa H1 | Bị cấm | Bị cấm |

### 5.1. Ví dụ đổi phiên bản

~~~text
Client --HTTP/3--> Edge --HTTP/2--> Gateway --HTTP/1.1--> Origin
~~~

Một request đến origin có thể mang logic:

~~~http
GET /items HTTP/1.1
Host: api.example
Via: 3 edge-a, 2 gateway-b

~~~

Nếu edge nhận H3 và gateway nhận H2, các giá trị received-protocol tương ứng được khai báo trong entry. **Nhưng origin nhận H1** — điều này chỉ biết chắc từ protocol của kết nối origin–gateway, không phải từ `2 gateway-b`.

### 5.2. TLS là lớp khác

Đường đi có thể là:

~~~text
Browser --H3/QUIC-TLS--> CDN --H2/TLS--> Gateway --H1/cleartext--> Backend
~~~

Một `Via: 3 edge-a, 2 gateway-b` **không chứng minh**:

- Tất cả hop có TLS.
- Chứng thư của gateway/backend hợp lệ.
- Có mTLS hay user authentication.
- URI public là `https` hay `http` nếu không có nguồn xác minh khác.

`Via` nói về received protocol identifier, **không mang kết quả TLS validation**.

### 5.3. ALPN không nằm trong Via

TLS có thể dùng ALPN như `h2` hoặc `http/1.1`; HTTP/3 chạy qua QUIC/TLS 1.3 tích hợp. Muốn biết protocol thực tế của mỗi hop, đối chiếu `Via` với ALPN/HTTP version metrics, kết nối và cấu hình gateway. Không coi `Via` là bằng chứng mạnh hơn telemetry kết nối được xác thực.

### 5.4. Chuyển giao thức phải giữ HTTP semantics

Gateway nhận H1 rồi forward H2/H3 cần xử lý:

- Request target/`Host` ↔ `:scheme`/`:authority`/`:path`.
- `Connection` và các field hop-by-hop H1.
- `Content-Length`/`Transfer-Encoding: chunked` và DATA frames.
- Trailers, end-of-stream, response status và body phù hợp.

`Via` không sửa được một giao thức chuyển sai. Nó chỉ có thể giúp nhận ra **chặng nào đã tham gia forwarding** để điều tra.

## 6. Via và Forwarded: hai câu hỏi khác nhau

Một request upstream có thể chứa:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Via: 2 edge-a, 1.1 gateway-b
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

Ở đây:

- `Via` mô tả **intermediary forwarding và received HTTP protocol**.
- `Forwarded` mô tả các thuộc tính của **request trước các proxy** như node phía gọi, public scheme/host, theo lời khai các proxy.
- `Host: orders.internal` là authority của **request hiện tại** trên hop tới backend.

Ba thông tin có thể đồng thời đúng theo một hợp đồng proxy; không được gộp chúng thành một giá trị `host` duy nhất.

### 6.1. So sánh các trường thường gặp

| Trường | Trọng tâm | Có thể là dữ liệu client tự khai? | Có phải user authentication? |
|---|---|---|---|
| `Via` | Những forwarding intermediaries và received protocol | Có | Không |
| `Forwarded` | `for`, `by`, `host`, `proto` qua proxies | Có | Không |
| `X-Forwarded-For` | Chuỗi previous peer addresses theo convention | Có | Không |
| `X-Forwarded-Proto` | Scheme do proxy khai báo | Có | Không |
| `X-Forwarded-Host` | Public/prior host theo convention | Có | Không |
| `Host` / `:authority` | Target authority của request hiện tại | Client có thể tác động, phải validate | Không |
| `Authorization` | HTTP credentials cho tài nguyên | Client cung cấp, server **xác minh** | Có thể là một phần của authentication |
| `traceparent` | Liên kết trace context giữa spans | Có | Không |
| `X-Request-ID` | Correlation ID theo convention riêng | Có | Không |

**Đừng xác thực proxy bằng tên `Via`**, và đừng xác thực user bằng `Forwarded: for=127.0.0.1`.

### 6.2. Via không thay thế X-Forwarded-For

~~~http
Via: 1.1 edge-a
~~~

Entry này **không nêu địa chỉ client**. Muốn xác định peer ngoài vùng trusted proxy, cần quan sát tại edge hoặc một chain `Forwarded`/XFF được **edge đã xác thực** tạo/chuẩn hóa.

### 6.3. Forwarded không thay thế Via

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Field này **không nêu chắc received HTTP version của từng intermediary**. `proto=https` nói về scheme, không có nghĩa `HTTP/2`. Một client có thể dùng HTTPS trên HTTP/1.1, HTTP/2 hoặc HTTP/3.

### 6.4. Các field không tự khớp nhau

Một hệ thống có thể có:

~~~http
Via: 1.1 edge-a
Forwarded: for=198.51.100.77;proto=https, for=192.0.2.10
~~~

Nếu số lượng entries không khớp, điều đó **không tự chứng minh** có tấn công hay có một hop bị mất. Một số forwarding metadata có thể được tạo/loại theo chính sách khác; L4 passthrough và CONNECT không parse HTTP payload; một proxy có thể replace thông tin private; hoặc request đi qua đường phức tạp. Hãy đối chiếu topology và policy, không “điền” thêm hop hư cấu.

## 7. Via khác distributed tracing và request correlation ID

`Via` gắn vào HTTP message như một danh sách metadata forwarding. **Distributed tracing** lại mô tả các spans, quan hệ cha–con, thời gian, tên service và tình trạng xử lý trong hệ thống quan sát. Hai cách ghi nhận có thể hỗ trợ nhau nhưng khác chức năng.

Một request có thể mang:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 2 edge-a, 1.1 gateway-b
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Request-ID: req-demo-42

~~~

`traceparent` ở đây là **ví dụ cú pháp của W3C Trace Context**, không phải một token xác thực; `X-Request-ID` là convention ứng dụng, không có ngữ nghĩa HTTP chuẩn toàn cục.

### 7.1. Via không có thời gian, span ID hay trạng thái từng service

| Nhu cầu | Via | Distributed tracing / logs |
|---|---|---|
| Nhìn thấy những forwarding proxy được khai báo | Có | Có thể, nếu proxy instrumented |
| Biết received HTTP version của từng entry | Có | Cần ghi riêng nếu instrumented |
| Biết xử lý mất 50 ms tại hop nào | Không | Có thể qua span timing |
| Biết gateway chọn upstream nào | Không | Route/upstream span và log |
| Biết request nào cùng một trace | Không được thiết kế cho việc này | Trace ID |
| Biết một request từ cache hit hay origin | Không tự xác định | Cache/server logs, spans, headers |
| Kiểm tra user authorization | Không | Cần auth context riêng; logs chỉ hỗ trợ chẩn đoán |

### 7.2. Trace context cũng có ranh giới tin cậy

Client không tin cậy có thể tự tạo một `traceparent`, nên:

- Không dùng trace ID như API key hoặc danh tính đã xác thực.
- Validate cấu trúc/độ dài trước khi ghi log hoặc truyền tiếp.
- Giới hạn sampling, baggage, attributes có thể bị attacker điều khiển.
- Không tự động lấy mọi field từ `Forwarded`, `Cookie` hoặc `Authorization` làm trace attributes.
- Khi cần liên kết qua boundary, instrumented gateway có thể tạo spans mới và ghi thông tin route đã xác minh.

Tương tự, việc một `Via` entry trông giống tên proxy thật **không chứng minh** nó đã đi qua proxy ấy.

### 7.3. Correlation ID giúp ghép log, không chứng minh topology

Một gateway có thể sử dụng:

~~~text
request_id=req-0042
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
route=orders-v1
upstream=orders-2
status=200
~~~

Log này hữu ích hơn `Via` khi cần tìm instance, nhưng vẫn cần biết log được tạo ở đâu, quyền ghi log, thời gian, identity và dữ liệu có bị spoof không. Correlation ID được client cung cấp nên được sanitize/replace theo policy, không dùng làm credential.

## 8. Request loop và Max-Forwards: Via giúp chẩn đoán nhưng không chặn thay bạn

Một proxy cấu hình sai có thể forward request quay lại chính nó:

~~~mermaid
flowchart LR
    C["Client"] --> A["Gateway A"]
    A --> B["Proxy B"]
    B -->|"Route sai"| A
~~~

Nếu vòng lặp tiếp tục, hệ thống có thể tiêu thụ kết nối, CPU, header bytes và tăng latency. `Via` có thể xuất hiện lặp:

~~~http
Via: 1.1 gateway-a, 2 proxy-b, 1.1 gateway-a
~~~

Đây là **dấu hiệu cần điều tra**, không phải thuật toán phát hiện loop hoàn chỉnh:

- Cùng proxy có thể đi qua hai lần trong một topology hợp lệ, tùy kiến trúc.
- Attacker có thể tạo hoặc chèn `Via` giống tên gateway.
- Một số chặng L4 tunnel không bổ sung `Via` cho HTTP bên trong.
- Tên có thể là pseudonym hoặc đã được chuẩn hóa theo policy.

### 8.1. Loop prevention thực sự cần gì?

Một thiết kế phòng loop nên có:

1. Route graph và upstream targets không tạo đường vòng ngoài ý định.
2. Phát hiện khi một proxy định gửi tới **chính nó** hoặc alias của nó.
3. Giới hạn request forwarding, timeout và số lần retry.
4. Kiểm tra DNS/service discovery và fallback/upstream redirects.
5. Telemetry giúp nhận ra chuỗi route lặp lại với cùng request/trace.
6. Giới hạn header sizes để vòng lặp không tạo field phình vô hạn.

`Via` là **một tín hiệu hỗ trợ**, không thay các cơ chế trên.

### 8.2. Max-Forwards cho OPTIONS và TRACE

HTTP có field `Max-Forwards` nhằm giới hạn số lần forward của những request dùng **`TRACE` hoặc `OPTIONS`**. Nó không phải hop limit tổng quát áp dụng tự động cho mọi `GET`/`POST`.

~~~http
OPTIONS /v1/orders HTTP/1.1
Host: api.example
Max-Forwards: 2

~~~

Theo ngữ nghĩa dành cho hai method này, intermediary nhận request kiểm tra giá trị:

- Nếu `Max-Forwards: 0`, intermediary **không forward tiếp** mà xử lý như final recipient cho method tương ứng.
- Nếu lớn hơn 0 và forward tiếp, intermediary giảm giá trị theo quy tắc.
- Nếu field vắng, không suy ra một giới hạn hop tùy ý.

Một chuỗi minh họa:

~~~text
Client OPTIONS ... Max-Forwards: 2
    ↓
Proxy A nhận 2, nếu forward → gửi 1
    ↓
Proxy B nhận 1, nếu forward → gửi 0
    ↓
Proxy C nhận 0 → không forward nữa, xử lý request tại C
~~~

Điều này hữu ích khi debug tầng nào đang nhận request, **nếu các intermediary được triển khai hỗ trợ đúng semantics và cho phép phương thức ấy**. Nó không bảo đảm tiết lộ toàn bộ topology.

### 8.3. Vì sao không khuyên bật TRACE rộng rãi?

`TRACE` có các cân nhắc bảo mật vì nó liên quan phản chiếu request và có thể bị lạm dụng. Nhiều hệ thống cố ý vô hiệu hóa method này. **Không bật TRACE trên production chỉ để “xem Via”**. Nếu cần chẩn đoán, có thể dùng logs, tracing, metrics hoặc `OPTIONS` trong môi trường được phép. Tuyệt đối không đưa credentials thật vào một bài thử TRACE.

### 8.4. Via và Max-Forwards khác nhau

| Trường | Ngữ nghĩa |
|---|---|
| `Via` | Dấu vết các forwarding applications và received protocols |
| `Max-Forwards` | Giới hạn forwarding của `TRACE`/`OPTIONS` theo quy tắc method |
| `Retry-After` | Gợi ý thời gian chờ trên một số response, không đếm hop |
| `Connection: close` | Quản lý kết nối HTTP/1.x hiện tại, không ngăn route loop toàn cục |
| Trace ID | Liên kết telemetry, không phải hop-count có hiệu lực trên proxy |

## 9. Quyền riêng tư, pseudonym và việc không làm lộ hạ tầng

Một intermediary có thể nhận diện bằng tên dễ hiểu:

~~~http
Via: 1.1 edge-public.example, 2 payments-gateway-internal.svc.cluster.local
~~~

Nhưng khi response tới Internet, những tên đó có thể tiết lộ thông tin hạ tầng, cloud region, service topology hoặc naming conventions mà bên ngoài không cần. `received-by` hỗ trợ **pseudonym**, ví dụ:

~~~http
Via: 1.1 edge-a, 2 gw-b
~~~

### 9.1. Pseudonym có ích thế nào?

- Giảm tiết lộ hostname, port, địa chỉ nội bộ.
- Vẫn cho vận hành nhận ra chuỗi proxy khi có bảng ánh xạ nội bộ phù hợp.
- Tránh để log công khai mang tên tenant/workload nhạy cảm.
- Tạo định danh ổn định vừa đủ cho troubleshooting mà không đẩy hạ tầng vào message công khai.

### 9.2. Không gán pseudonym thành credential

`edge-a` chỉ là token trong HTTP message. Nó không có chữ ký, không thể dùng như mTLS certificate hoặc ACL trusted peer. Nếu backend được thiết kế “nhìn thấy `Via: 1.1 edge-a` thì bỏ qua WAF”, attacker có thể gửi đúng chuỗi ấy.

### 9.3. Ẩn bớt thông tin mà vẫn tuân thủ yêu cầu forwarding

HTTP intermediary có các trách nhiệm forwarding theo RFC 9110, bao gồm việc biểu thị dấu vết `Via` phù hợp với loại forwarding. **Giảm tiết lộ bằng pseudonym/định danh được phép** là khác với **giả mạo hoặc xóa bừa lịch sử forwarding**. Khi cần ẩn thông tin nội bộ, thiết kế policy dựa trên chuẩn và kiểm chứng của chính proxy implementation.

Không tự tái sắp xếp hoặc xóa entry do bên khác tạo rồi xem phần `Via` còn lại là audit log toàn vẹn. Một hệ thống có thể có chính sách bảo mật làm một phần chi tiết không quan sát được; khi ấy phải ghi nhận giới hạn thay vì bịa tuyến.

### 9.4. Via không phải nơi chứa dữ liệu riêng tư của user

Tránh đưa vào `Via`:

~~~text
Via: 1.1 alice-email@example
Via: 1.1 tenant-1234567890-secret-backend
~~~

Các giá trị chỉ là minh họa **không nên sử dụng**: `Via` dành cho dấu vết intermediary, không dành cho email user, token, session ID hoặc thông tin nhận diện nhạy cảm. Cần kiểm soát cả server logs, tracing spans và response headers để tránh PII exposure.

## 10. Trust boundary: Via cũng là dữ liệu do sender khai báo

Một external client có thể gửi:

~~~http
GET /admin HTTP/1.1
Host: api.example
Via: 1.1 trusted-cdn, 2 internal-gateway
X-Forwarded-For: 127.0.0.1
Forwarded: for=127.0.0.1;host=admin.example;proto=https

~~~

Đây là một **request chưa xác thực** về nguồn. Server không được suy từ `Via` rằng request đã được CDN xử lý, hay từ XFF rằng địa chỉ gọi là localhost.

### 10.1. Thứ tự bằng chứng

~~~mermaid
flowchart TD
    A["Nhận HTTP request"] --> P["Xác thực socket peer / TLS identity"]
    P --> T{"Peer được phép làm proxy?"}
    T -->|"Không"| R["Không tin forwarding metadata"]
    T -->|"Có"| V["Kiểm tra contract, grammar, ingress path"]
    V --> C["Trusted normalized context"]
    C --> D["Route / auth / logging / cache policy"]
~~~

`Via` có thể được lưu để hỗ trợ chẩn đoán **sau khi validate và sanitize**, nhưng nó không thay thế:

- mTLS hoặc service identity của proxy.
- Public host allowlist và policy TLS/listener.
- Authentication/authorization của end user.
- Chính sách network không cho client bypass edge/gateway.

### 10.2. Vấn đề direct-to-backend bypass

~~~text
Đường dự kiến: Client → CDN → Gateway → Backend
Đường bypass:  Client ────────────────→ Backend
~~~

Nếu backend mở cổng trực tiếp ra Internet và tin `Via: 1.1 gateway` như một chứng cứ, attacker có thể truy cập mà không qua policy edge. **Phải hạn chế đường ingress và xác thực proxy peer thực tế** trước khi dùng bất cứ metadata nào.

### 10.3. Via không xác thực được thông tin địa chỉ client

Chỉ một `Via: 1.1 proxy-a` không cho biết remote IP của client trước proxy. Nếu cần IP cho rate limit, hãy dùng **địa chỉ được edge tin cậy quan sát**, sau đó truyền bằng một cơ chế được phép như `Forwarded`/`X-Forwarded-For` đã strip/normalize. Không dùng Via pseudonym như khóa rate limit của từng người dùng.

### 10.4. Host, Forwarded host, Via và DNS là các tầng khác nhau

~~~http
GET /v1/orders HTTP/1.1
Host: orders.internal
Via: 1.1 gateway-a
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

- `Host: orders.internal` — authority request hiện tại theo contract của hop backend.
- `Forwarded: host=api.example` — thông tin public/prior host do proxy khai báo.
- `Via: 1.1 gateway-a` — proxy đã khai báo received protocol và received-by.
- Socket peer và DNS — nguồn thông tin kết nối mạng, không nằm trong ba field trên.

Không cho một giá trị `Via` quyết định authorization hay định tuyến sang admin backend.

### 10.5. Tránh HTTP header và log injection

Nếu một hệ thống tự ghép:

~~~text
logLine = "via=" + rawRequestVia
~~~

mà không lọc ký tự điều khiển và giới hạn byte, attacker có thể làm nhiễu logs. Nếu tự dựng raw response header từ chuỗi không tin cậy, còn có nguy cơ response splitting ở những stack xử lý sai. Dùng HTTP parser/library đúng chuẩn, validate `received-by`, escape/sanitize log và không ghi nguyên mọi request headers.

### 10.6. Dấu vết không đáng tin không làm thay đổi HTTP status semantics

`Via` giả mạo có thể cần bị từ chối do policy hoặc cú pháp, nhưng bản thân `Via` không tự quyết định user nhận `401`/`403`/`429`. Những status đó phải dựa trên authentication, authorization và quota thực tế, không dựa trên tên proxy attacker tự khai.

## 11. CDN, cache, gateway và nguồn thực sự tạo response

Một request có thể được trả từ cache:

~~~mermaid
flowchart TD
    C["Client HTTPS GET"] --> E["CDN edge"]
    E --> H{"Fresh cache entry hợp lệ?"}
    H -->|"Có"| R["CDN trả response"]
    H -->|"Không"| G["Gateway"]
    G --> O["Origin"]
    O --> G
    G --> R
    R --> C
~~~

Ở cache hit, **origin không nhận request**. Một response có `Via` không chứng minh rằng origin vừa mới xử lý request đó.

### 11.1. Via và cache metadata có nhiệm vụ khác

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: public, max-age=120
Age: 23
Via: 1.1 edge-cache
Content-Length: 5

hello
~~~

Đây là response minh họa có body 5 byte ASCII `hello`. `Age: 23` nêu age estimate theo quy tắc HTTP Caching; `Via` nói proxy forwarding. **`Via` không chứa freshness lifetime, validator, cache hit flag hay cache key**.

Một cache có thể thêm thông tin chẩn đoán như `Cache-Status` theo cơ chế riêng/chuẩn nếu được triển khai, nhưng không nên suy một cơ chế cache cụ thể chỉ từ một entry Via.

### 11.2. Cache hit và request Via

Một client request qua edge có thể đã có `Via` từ forward proxy phía client. CDN sau đó trả cache hit. **Dấu vết request mà origin thường thấy không tồn tại cho lần gọi đó** vì không có origin request. Hãy đọc edge access logs, caching headers và trace spans thay vì tìm một dòng Via trong origin log.

### 11.3. Content negotiation và Vary

Request:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
Via: 1.1 edge-cache

~~~

`Vary` có vai trò chọn biến thể representation trong cache, còn `Via` không. Không dùng `Via` làm cache key tùy tiện; cũng không gộp hai public hosts/tenants chỉ vì chúng dùng cùng một `Via` pseudonym.

### 11.4. Shared cache và dữ liệu riêng tư

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

Shared cache phải tuân thủ hạn chế đặc biệt với request chứa `Authorization` và response directives. Với dữ liệu cá nhân nhạy cảm, API thường dùng:

~~~http
Cache-Control: private, no-store
~~~

Một `Via` hợp lệ không chứng minh cache an toàn và không cấp quyền chia sẻ dữ liệu tài khoản. Tách **cache correctness** khỏi **trace forwarding**.

### 11.5. Tác động tới redirect

Gateway có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

Khi client follow `Location`, nó tạo **request mới**. Dấu vết `Via` của request tiếp theo **không nhất thiết phải giống** request trước do DNS, cache, edge region, auth hoặc route thay đổi. Đừng ghép hai request thành một message chỉ vì chúng cùng một redirect chain.

## 12. Forward proxy, CONNECT tunnel, TLS passthrough và các khoảng trống dấu vết

Không phải mọi thành phần nằm trên đường truyền đều là **HTTP intermediary có khả năng đọc thông điệp HTTP hiện tại**.

### 12.1. Forward proxy HTTP thông thường

Một client dùng forward proxy để truy cập HTTP có thể gửi:

~~~http
GET http://catalog.example:8080/items HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

Proxy nhận **absolute-form** request-target, quyết định đích theo URI tuyệt đối và có thể forward tới origin dưới dạng:

~~~http
GET /items HTTP/1.1
Host: catalog.example:8080
Via: 1.1 corp-proxy
Accept: application/json

~~~

Ở đây `Via: 1.1 corp-proxy` mô tả HTTP/1.1 inbound proxy nhận, không chỉ định thay thế `Host`. `Host` và target URI phải được xử lý theo quy tắc HTTP/1.1; một `Via` giá trị đúng không cứu được một request bị route nhầm authority.

### 12.2. CONNECT tunnel tới origin HTTPS

Với forward proxy HTTP/1.1:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Proxy có thể trả phản hồi thành công cho việc tạo tunnel. Sau khi tunnel bắt đầu, client truyền **TLS bytes** qua nó tới TLS endpoint phía xa. Trong mô hình CONNECT tunnel thông thường:

- Proxy biết đích tunnel `api.example:443`.
- Proxy có thể biết socket peer và các thông tin về CONNECT request.
- Proxy **không tự giải mã** HTTP request/response chạy bên trong TLS.
- Nó không thể bổ sung `Via` vào **HTTP message được mã hóa bên trong tunnel** nếu không làm TLS termination/inspection được ủy quyền.

Vì vậy nếu origin nhìn thấy request không có `Via` của corporate forward proxy, điều đó **không tự chứng minh proxy không tồn tại**; nó có thể đã tạo CONNECT tunnel ở tầng ngoài.

### 12.3. `200 Connection Established` khác `200 OK` của API

Một `200` ở CONNECT chỉ đánh dấu thành công của việc tạo tunnel theo ngữ nghĩa CONNECT. Sau đó client còn TLS handshake và HTTP request tới `/v1/orders`. Đừng đếm `200` này là response của API.

### 12.4. TLS passthrough ở tầng L4

~~~text
Client == TLS (H2/H3 content được bảo vệ) ==> L4 device ==> TLS endpoint
~~~

Một L4 load balancer passthrough không kết thúc TLS để đọc HTTP message, nên không tự ghi được `Via` **bên trong message đã mã hóa**. Nó có thể có transport/load-balancer logs riêng, nhưng những logs đó không tương đương HTTP `Via`.

Nếu một tổ chức có TLS inspection được ủy quyền, trust model thay đổi: proxy kết thúc một phiên TLS, đọc HTTP rồi tạo phiên mới, do đó có thể xử lý Via theo vai trò HTTP intermediary. **Đừng đánh đồng passthrough và termination.**

### 12.5. PROXY protocol không phải Via

Một load balancer L4 có thể truyền địa chỉ nguồn/đích qua **PROXY protocol** nếu listener phía sau hỗ trợ và chỉ chấp nhận peers được phép. PROXY protocol có framing riêng ở **tầng transport**, không phải một HTTP field line. Không chèn:

~~~text
Via: 1.1 edge-a
~~~

vào byte stream TLS như một cách thay PROXY protocol. Điều đó có thể phá handshake và không tạo bằng chứng identity. Với cả hai loại metadata, phải kiểm tra **peer thực tế** trước khi tin thông tin nguồn.

## 13. Via và việc chẩn đoán lỗi qua từng hop

`Via` có ích khi đoán chặng forwarding nào đã xuất hiện trong thông điệp, nhưng mỗi status vẫn cần đối chiếu **nguồn tạo response**:

| Status / triệu chứng | Diễn giải phù hợp | Cần xem thêm |
|---|---|---|
| `400 Bad Request` | Malformed HTTP request, Host, Via hay framing không hợp lệ | Parser logs tại hop nhận |
| `401 Unauthorized` | Origin/API yêu cầu authentication | `WWW-Authenticate`, token/session |
| `403 Forbidden` | Authorization/WAF/policy từ chối | Policy ở gateway hay backend |
| `407 Proxy Authentication Required` | Forward proxy yêu cầu xác thực | `Proxy-Authenticate`, trước khi CONNECT hoàn tất |
| `421 Misdirected Request` | Authority không phù hợp connection/origin mà server phục vụ | TLS/SNI, `:authority`, H2 coalescing |
| `429 Too Many Requests` | Quota/rate limit vượt ngưỡng | Key rate-limit, `Retry-After` nếu có |
| `431 Request Header Fields Too Large` | Header section quá lớn, có thể do Via chain | Header bytes, số elements, loops |
| `502 Bad Gateway` | Gateway gặp lỗi response upstream không hợp lệ hoặc lỗi proxy tương ứng | Protocol/TLS/framing, upstream logs |
| `503 Service Unavailable` | Không có backend sẵn sàng hoặc overload/maintenance | Service discovery, pool health |
| `504 Gateway Timeout` | Gateway không nhận response upstream đúng hạn | Phase timeout, deadline, retry |
| `200 OK` nhưng origin không có log | CDN/cache hit hoặc một thành phần khác tạo response | Cache logs, `Age`/`Cache-Status` nếu có |

### 13.1. Via có thể không cho thấy lỗi từ đâu

Ví dụ client nhận:

~~~http
HTTP/1.1 502 Bad Gateway
Via: 1.1 edge-a, 2 gateway-b
Content-Length: 0

~~~

Không thể kết luận **gateway-b đã nhận 502 từ origin** chỉ vì có entry `2 gateway-b`. Gateway có thể tự tạo 502 do TLS upstream thất bại; edge có thể tạo 502 do message từ gateway không hợp lệ; và các entry đã xuất hiện theo forwarding policy. Cần **upstream status, error phase và request ID** từ logs.

### 13.2. 504 sau request làm thay đổi trạng thái

Nếu `POST /payments` đã tới backend và gateway timeout, việc origin không trả response kịp **không chứng minh giao dịch chưa commit**. Một `Via` entry không quyết định có được retry hay không. Cần idempotency contract, key chống thực thi lặp, tra cứu giao dịch, deadline và retry budget.

### 13.3. 431 khi Via chain phình dài

Nếu proxy loop làm `Via` tăng qua nhiều hops, recipient có thể trả `431` vì header section quá lớn. Tăng giới hạn header vô hạn không giải quyết loop; cần sửa route, giới hạn forwarding/retry và sanitize đầu vào. `431` cũng có thể do cookie hoặc nhiều headers khác, không chỉ Via.

### 13.4. Lỗi TLS trước HTTP không có status

Nếu client không tin chứng thư edge hoặc gateway không xác thực được upstream, **TLS handshake có thể thất bại trước HTTP message**. Chỉ khi gateway tạo một HTTP response cho client mới có status như `502`. Đừng gán “mọi TLS error là HTTP 502”.

### 13.5. Response Via vắng mặt không chứng minh đường đi direct

Nguyên nhân có thể gồm:

- Client chỉ nhìn thấy response sinh ra ở một intermediary theo policy riêng.
- Message đi trong tunnel TLS mà proxy bên ngoài không đọc được.
- Một số thành phần là L4 proxy chứ không phải HTTP forwarder.
- Hệ thống triển khai không đúng chuẩn hoặc đã cấu hình ẩn/loại thông tin.
- Request đi qua cache/reverse proxy có behavior riêng.

**Kết luận điều tra nên nói “không có Via trong response quan sát được”**, thay vì khẳng định “không có proxy”.

## 14. Quy trình quan sát và chẩn đoán một request qua nhiều trung gian

Một quy trình thực hành hợp lý:

~~~text
Client URL / request method
        ↓
Kết nối tới edge: DNS, TLS, ALPN, HTTP version
        ↓
Inbound HTTP message: Host/:authority, Via, Forwarded
        ↓
Gateway routing: route, upstream pool, protocol conversion
        ↓
Origin processing hoặc response do cache/gateway tạo
        ↓
Response: status, Via, cache/redirect fields, body
        ↓
Ghép bằng trace ID + access logs của các hop
~~~

### 14.1. Tạo bảng hai chiều

| Cần ghi | Request path | Response path |
|---|---|---|
| Nguồn và đích của từng kết nối | Client→edge→gateway→origin | Origin→gateway→edge→client |
| HTTP version inbound tại mỗi proxy | H2 / H1 / H2 | H2 / H1 / H2 theo chiều đảo |
| `Via` | Entry append theo forwarding request | Entry append theo forwarding response |
| Target URI/authority | Có thể rewrite giữa hops | `Location` có thể trỏ public URL |
| Tầng phát status | Không áp dụng | Origin, cache, gateway hoặc edge |
| Tương quan logs | Trace/request ID | Cùng trace hoặc liên kết hợp đồng |

### 14.2. Những thông tin nên ghi trong logs

Một access log nội bộ có thể chứa:

~~~text
time=2026-11-29T09:00:00Z
request_id=req-example-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=gateway
received_http=1.1
forwarded_http=2
route=orders-v1
upstream_pool=orders-service
upstream_status=200
response_status=200
duration_ms=32
~~~

Dữ liệu là **minh họa**, không phải kết quả thực của hệ thống. Tên `received_http`/`forwarded_http` được viết tách nhau để không nhầm `Via` protocol inbound với outbound.

Không ghi `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie` hoặc secret trong query. Nếu cần ghi raw Via/Forwarded để debug, phải giới hạn quyền, độ dài và sanitize ký tự điều khiển.

### 14.3. Những kiểm tra thường cần ở CLI

Ví dụ dùng lệnh **tham khảo**, không thực hiện trong bài:

~~~bash
# Chỉ quan sát endpoint public mà curl thực sự kết nối.
curl -v -I https://api.example/

# Yêu cầu HTTP/2 nếu bản curl hỗ trợ, không bảo đảm sẽ dùng H2.
curl --http2 -v https://api.example/

# Chỉ chạy nếu curl có hỗ trợ HTTP/3 và hạ tầng có QUIC/UDP.
curl --http3 -v https://api.example/

# Quan sát TLS/ALPN của một kết nối TCP/TLS public.
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1
~~~

Các lệnh trên **không thấy được kết nối gateway→backend** nếu chỉ truy cập public endpoint. `openssl s_client` theo ví dụ kiểm tra TCP/TLS, không kiểm tra trực tiếp HTTP/3 qua QUIC.

Nếu dùng `curl -I`, hãy nhớ nó gửi `HEAD` trong trường hợp thông thường và server có thể xử lý khác GET; đừng kết luận một endpoint streaming/POST hoạt động như vậy dựa trên kết quả HEAD.

### 14.4. Khi có multiple Via field lines

Hãy ghi lại field theo ngữ nghĩa danh sách và thứ tự trước khi kết luận. Một HTTP API có thể cung cấp `allValues("Via")` thay vì một `firstValue("Via")`. **Không ghép strings bằng cách làm mất quote/comment grammar**, và không coi giá trị đầu/ cuối là proxy duy nhất.

### 14.5. Điểm khởi đầu tốt nhất là sự kiện bất thường đầu tiên

Ví dụ client thấy `502`, nhưng gateway log cho thấy handshake upstream thất bại sau khi nhận H1 request. Hãy điều tra TLS/certificate trên **gateway→upstream** trước, không sửa client HTTP version chỉ vì Via có `1.1 gateway`.

Nếu client thấy `200` nhưng origin không có log, kiểm tra **edge cache hit** trước. Nếu một request có Via lặp lại các proxy, kiểm tra **routing loops** và retries trước khi tăng giới hạn header.

## 15. Java 11+: mô phỏng tạo Via theo hai chiều, không gọi mạng

Ví dụ dùng Java 11 để tạo danh sách dấu vết **trong bộ nhớ**. Nó mô phỏng hai proxy có protocol inbound khác nhau trên request và response. Chương trình **không mở socket, không gửi HTTP request, không tạo HTTPS/TLS handshake và không tự parse wire format**.

~~~java
import java.net.http.HttpHeaders;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.StringJoiner;

public final class ViaHopTraceDemo {
    // Các version chỉ phục vụ ví dụ H1/H2/H3, không phải parser tổng quát.
    static final Set<String> DEMO_VERSIONS =
        Set.of("1.1", "2", "3");

    static final class ReceivedHop {
        final String receivedVersion;
        final String pseudonym;

        ReceivedHop(String receivedVersion, String pseudonym) {
            if (!DEMO_VERSIONS.contains(receivedVersion)) {
                throw new IllegalArgumentException(
                    "Unsupported demo version");
            }
            if (!pseudonym.matches("[a-z][a-z0-9-]{0,31}")) {
                throw new IllegalArgumentException(
                    "Invalid demo pseudonym");
            }
            this.receivedVersion = receivedVersion;
            this.pseudonym = pseudonym;
        }

        String asViaElement() {
            return receivedVersion + " " + pseudonym;
        }
    }

    static void appendReceivedHop(
        List<ReceivedHop> trace,
        String actuallyReceivedVersion,
        String intermediaryPseudonym
    ) {
        trace.add(new ReceivedHop(
            actuallyReceivedVersion, intermediaryPseudonym));
    }

    static String renderVia(List<ReceivedHop> trace) {
        StringJoiner list = new StringJoiner(", ");
        for (ReceivedHop hop : trace) {
            list.add(hop.asViaElement());
        }
        return "Via: " + list;
    }

    public static void main(String[] args) {
        // Request: client --H2--> edge --H1--> gateway --H2--> origin.
        List<ReceivedHop> requestVia = new ArrayList<>();
        appendReceivedHop(requestVia, "2", "edge-a");
        appendReceivedHop(requestVia, "1.1", "gateway-b");

        System.out.println(renderVia(requestVia));
        // Via: 2 edge-a, 1.1 gateway-b

        // Response: origin --H2--> gateway --H1--> edge --H2--> client.
        List<ReceivedHop> responseVia = new ArrayList<>();
        appendReceivedHop(responseVia, "2", "gateway-b");
        appendReceivedHop(responseVia, "1.1", "edge-a");

        System.out.println(renderVia(responseVia));
        // Via: 2 gateway-b, 1.1 edge-a

        // Một client bất kỳ có thể tự gửi Via có vẻ rất đáng tin.
        HttpHeaders untrustedClientFields = HttpHeaders.of(
            Map.of(
                "Via",
                List.of("1.1 internal-admin-proxy")
            ),
            (fieldName, fieldValue) -> true
        );

        System.out.println(
            untrustedClientFields.allValues("Via"));
        // [1.1 internal-admin-proxy] - KHÔNG là proof of proxy identity

        // Không dựa vào header client để tạo requestVia/responseVia:
        // các ReceivedHop được nhập từ các hop giả lập đã xác định.
        System.out.println(requestVia.size());
        // 2
    }
}
~~~

### 15.1. Bốn điều chương trình minh họa

1. Một entry chứa **received protocol** và **pseudonym** của intermediary.
2. Request Via `2 edge-a, 1.1 gateway-b` không bằng response Via `2 gateway-b, 1.1 edge-a`.
3. Một `HttpHeaders` object có thể chứa chuỗi Via trông hợp lệ từ input client, nhưng **không xác thực được nguồn**.
4. Chương trình tạo mỗi entry theo sự kiện “hop nhận message” trong mô phỏng. **Không tự suy outbound protocol từ received-protocol của entry cuối**.

### 15.2. Giới hạn được chủ ý

- Chương trình chỉ sinh một **subset cú pháp**: `1.1`, `2`, `3` và pseudonym đơn giản. RFC 9110 còn cho phép protocol-name, hostname/port, comment và những cú pháp phức tạp khác.
- Không parse giá trị `Via` do client gửi, không kiểm tra danh sách nhiều field lines hay các comment lồng/escape.
- Không dùng `java.net.http.HttpClient.send(...)`; không có DNS, TLS, ALPN, H1/H2/H3 negotiation hoặc network observation.
- Không có reverse proxy thật, không forward request/response, không áp dụng `Max-Forwards`, cache, redirect hoặc authentication.
- Không thể dùng object `ReceivedHop` làm dấu vết có chứng cứ mật mã; production cần peer identity/logs/tracing độc lập.
- Nếu triển khai proxy thật, **phải xử lý Via nhận từ upstream theo RFC**, không lấy ví dụ tạo danh sách mới này làm chỉ thị được phép xóa các entries hợp lệ trước đó.

### 15.3. Phân biệt bản ghi mô phỏng với log có bằng chứng

Ở chương trình, `"2"` được truyền như một chuỗi **đã biết theo giả định**. Trong runtime thực, intermediary phải biết protocol version của message nó vừa parse/nhận. Nếu middleware tin một custom field như `X-Http-Version: 2` do client đưa vào, Via được tạo từ đó **không phản ánh bằng chứng transport**.

Nếu cần biết TLS/mTLS trên kết nối, hãy lấy telemetry TLS của listener, không dùng `Via` hay `X-Forwarded-Proto` thay thế.

## 16. Test matrix cho Via và dấu vết chuyển tiếp

| Tình huống | Quan sát minh họa | Kết luận an toàn |
|---|---|---|
| Edge nhận H2, gateway nhận H1 | `Via: 2 edge-a, 1.1 gateway-b` | Hai entry mô tả **inbound protocols** |
| Origin nhận H2 | Entry cuối vẫn là `1.1 gateway-b` | Không mâu thuẫn; outbound gateway là H2 |
| Response quay ngược | `Via: 2 gateway-b, 1.1 edge-a` | Response Via không bắt buộc bằng request Via |
| Client tự gửi Via | `Via: 1.1 trusted-edge` | Không được coi là proxy identity |
| User có corporate CONNECT proxy | Origin không thấy Via của corporate proxy | Không chứng minh proxy không tồn tại; tunnel có thể không đọc HTTP bên trong |
| L4 passthrough | Không tạo Via trong encrypted HTTP | L4 không parse message |
| CDN cache hit | Backend không có request log | Có thể hợp lệ; kiểm tra cache |
| Gateway tự tạo 503 | `Via` vẫn xuất hiện ở response | Không chứng minh origin đã xử lý |
| H1 → H2 | `Via` còn như regular HTTP field | Framing phải đổi phù hợp, không copy `Connection` |
| Hai Via field lines | `Via: 1.1 a` và `Via: 2 b` | Parse list/giữ thứ tự, không chỉ lấy first/last |
| IPv6 received-by | `Via: 1.1 [2001:db8::10]:8080` | Parse authority hợp lệ; không dùng split dấu colon |
| Pseudonym | `Via: 1.1 edge-a` | Giảm tiết lộ host, không tự xác thực |
| Comment trong Via | `Via: 1.1 edge-a (public edge)` | Comment là optional, cần parse đúng grammar |
| Via lặp proxy | `Via: 1.1 a, 2 b, 1.1 a` | Nghi loop, cần logs và route graph |
| OPTIONS Max-Forwards 0 | Intermediary nhận ở hop đó | Không forward tiếp request theo semantics này |
| GET có Max-Forwards 0 | Request GET | Không mặc định dùng làm hop limit cho GET |
| Quá nhiều entries | Header section quá lớn | Có thể 431; giới hạn size và sửa loop |
| Redirect `308` | Client có thể tạo request mới | Via của request tiếp theo có thể khác |
| Source IP trong Forwarded | `Forwarded: for=...` | Không có trong Via; cần trusted chain |
| Response cá nhân qua CDN | Có `Via` từ edge | Không chứng minh caching đúng; kiểm tra `Cache-Control`/auth |
| Client TLS handshake thất bại | Không có HTTP response | Không có status/Via để đọc cho lần đó |
| Origin 502 | Có proxy chain | Phải xem hop phát 502 và upstream error phase |
| Trace context hợp lệ | `traceparent: ...` | Correlation, không authentication |
| Gateway đổi public Host | `Host: orders.internal` | Via không mang public URI contract |

### 16.1. Bài test tối thiểu trước khi đưa proxy vào production

1. Đo received/outbound protocol trên mỗi hop và xác nhận `Via` khai đúng **received**.
2. Đọc request Via tại origin và response Via tại client, ghi rõ **chiều**.
3. Test với nhiều request trên cùng H2 connection và các authority hợp lệ khác nhau.
4. Test client tự gửi `Via`/`Forwarded`/`X-Forwarded-*` giả; chắc chắn không vượt authorization.
5. Test cache hit, origin error, gateway-generated error và upstream timeout.
6. Test HTTP/1.1 framing malformed, duplicated fields và header section size giới hạn.
7. Test route loop và timeout/retry budget trong môi trường riêng, không ép production nhận `TRACE`.
8. Kiểm tra pseudonym và logging không tiết lộ host nội bộ/token/session.

## 17. Bài tập tình huống có lời giải

### Bài A — Đọc một phần tử Via

~~~http
Via: 1.1 edge-a
~~~

**Hỏi:** `1.1` và `edge-a` biểu thị gì?

**Lời giải:** `1.1` là **received-protocol** mà intermediary `edge-a` khai báo khi nhận message; `edge-a` là `received-by` pseudonym hoặc tên node. Không suy `edge-a` đã gửi HTTP/1.1 tới upstream.

### Bài B — Request Via qua hai hop

Client gửi H2 tới edge; edge gửi H1 tới gateway; gateway gửi H2 tới origin.

**Hỏi:** Request tại origin có thể mang `Via` gì?

**Lời giải:** `Via: 2 edge-a, 1.1 gateway-b`. Edge nhận H2, gateway nhận H1; origin nhận H2 theo kết nối cuối, nhưng protocol H2 đó **không được mô tả bởi entry cuối `1.1 gateway-b`**.

### Bài C — Response Via có giống request Via?

Response đi origin→gateway qua H2, gateway→edge qua H1, edge→client qua H2.

**Hỏi:** Response Via tại client có thể là gì?

**Lời giải:** `Via: 2 gateway-b, 1.1 edge-a`. Đây là các inbound protocols khi gateway và edge **nhận response**. Thứ tự không giống request Via ở bài B vì message đi chiều ngược.

### Bài D — Protocol outbound

~~~http
Via: 1.1 gateway-b
~~~

**Hỏi:** Có thể khẳng định gateway gửi request tới origin bằng HTTP/1.1 không?

**Lời giải:** Không. Giá trị nói gateway **đã nhận** HTTP/1.1. Outbound có thể là H1/H2/H3 theo cấu hình và kết nối; cần telemetry từng hop.

### Bài E — HTTP/3 và Via

Client dùng H3 tới CDN; CDN dùng H2 tới gateway; gateway dùng H1 tới origin.

**Hỏi:** Dấu vết request có thể ghi thế nào?

**Lời giải:** `Via: 3 edge-a, 2 gateway-b` nếu các intermediary khai báo received protocol như mô hình. `3` không chứng minh gateway→origin dùng H3; origin đang nhận H1.

### Bài F — Via có phải user IP?

~~~http
Via: 1.1 edge-a
Forwarded: for=198.51.100.77
~~~

**Hỏi:** Field nào chứa địa chỉ node phía gọi theo lời khai proxy?

**Lời giải:** `Forwarded: for=198.51.100.77`; `Via` nêu proxy/protocol. Dù vậy `Forwarded` vẫn cần trusted boundary trước khi dùng địa chỉ làm tín hiệu policy.

### Bài G — Via pseudonym

~~~http
Via: 1.1 gw-a
~~~

**Hỏi:** `gw-a` có đủ để backend xác thực request đến từ gateway chính thức không?

**Lời giải:** Không. Pseudonym là dữ liệu HTTP tự khai; cần xác thực socket peer/mTLS/workload identity, không dùng `Via` làm credential.

### Bài H — IPv6 received-by

~~~http
Via: 1.1 [2001:db8::10]:8080
~~~

**Hỏi:** Có thể `split(":")` rồi lấy mục đầu làm host không?

**Lời giải:** Không. IPv6 có nhiều dấu hai chấm và dấu ngoặc vuông xác định literal; cần parser URI/Via phù hợp.

### Bài I — Dấu phẩy và comment

~~~http
Via: 1.1 edge-a (public edge), 2 gateway-b
~~~

**Hỏi:** Chia raw field bằng mọi dấu phẩy rồi bỏ phần trong ngoặc một cách tùy tiện có đủ không?

**Lời giải:** Không cho parser tổng quát. Phải xử lý ngữ pháp `comment`, escape và các delimiter theo RFC trước khi tách danh sách, sau đó bảo toàn thứ tự entries.

### Bài J — Nhiều Via field lines

~~~http
Via: 1.1 edge-a
Via: 2 gateway-b
~~~

**Hỏi:** Chỉ đọc dòng đầu `Via` có đầy đủ dấu vết không?

**Lời giải:** Không. `Via` có ngữ nghĩa danh sách; recipient phải xử lý các field lines phù hợp quy tắc kết hợp và giữ thứ tự.

### Bài K — Client giả tên gateway

Client ngoài Internet gửi:

~~~http
Via: 1.1 internal-gateway
~~~

**Hỏi:** Backend có nên bỏ authorization vì nghĩ request đã qua gateway không?

**Lời giải:** Không. Attacker có thể tự tạo field; phải xác thực peer kết nối và áp dụng authentication/authorization độc lập.

### Bài L — Direct-to-backend bypass

Backend công khai cổng TCP, trong khi bảo mật được thiết kế chỉ ở CDN. Request trực tiếp vẫn mang `Via: 1.1 trusted-cdn`.

**Lời giải:** Đây là rủi ro bypass. Backend phải hạn chế ingress và xác thực gateway/CDN peer thực tế; header không thể chứng minh đã đi qua CDN.

### Bài M — CONNECT tunnel

Client đi qua corporate forward proxy bằng `CONNECT api.example:443`, TLS tới origin không bị giải mã.

**Hỏi:** Origin có bắt buộc thấy Via của corporate proxy trong HTTP request bên trong tunnel không?

**Lời giải:** Không. Proxy tunnel chỉ chuyển TLS bytes, không đọc/biến đổi HTTP message đã mã hóa bên trong. Có thể có proxy trong transport path nhưng không có entry của nó trong inner HTTP Via.

### Bài N — L4 TLS passthrough

Một load balancer L4 không kết thúc TLS.

**Hỏi:** Nó có tự bổ sung `Via` vào HTTP/2 bên trong TLS không?

**Lời giải:** Không khi chỉ passthrough. Nó không có khả năng đọc/sửa các HTTP fields đã mã hóa, dù vẫn có transport-level logs riêng.

### Bài O — Loop và Via lặp

~~~http
Via: 1.1 proxy-a, 2 proxy-b, 1.1 proxy-a
~~~

**Hỏi:** Đây có chắc chắn là một vòng lặp không?

**Lời giải:** Đây là tín hiệu đáng nghi, chưa phải chứng cứ hoàn chỉnh. Cần đối chiếu route graph, alias, telemetry và request ID; attacker cũng có thể giả Via. Sửa loop bằng routing/limit, không chỉ xóa entry.

### Bài P — OPTIONS Max-Forwards

Proxy A nhận `OPTIONS /debug` với `Max-Forwards: 1` và forward tới proxy B.

**Hỏi:** Giá trị gửi tiếp là gì, nếu A forward đúng semantics?

**Lời giải:** `Max-Forwards: 0`. B khi nhận 0 không forward tiếp mà xử lý như final recipient cho OPTIONS theo quy tắc HTTP.

### Bài Q — GET Max-Forwards

Client gửi:

~~~http
GET /orders HTTP/1.1
Host: api.example
Max-Forwards: 0

~~~

**Hỏi:** Có quy tắc chung bắt buộc mọi proxy ngừng forward GET vì field này không?

**Lời giải:** Không. `Max-Forwards` được định nghĩa cho `TRACE` và `OPTIONS`, không phải hop limit tổng quát cho mọi method. Proxy phải có loop/timeout policy khác cho GET.

### Bài R — Cache hit

Client nhận `200 OK` với `Via: 1.1 edge-cache` nhưng origin không có request log.

**Lời giải:** Có thể edge trả cache hit hợp lệ. Kiểm tra `Cache-Control`, `Age`, `Vary` và cache logs trước khi kết luận request mất.

### Bài S — `Age` và `Via`

~~~http
Age: 23
Via: 1.1 edge-cache
~~~

**Hỏi:** Field nào liên quan estimated age theo caching semantics?

**Lời giải:** `Age`. `Via` mô tả forwarding intermediary; không tự nêu cache freshness hoặc hit/miss.

### Bài T — Content negotiation

Response có:

~~~http
Vary: Accept-Language, Accept-Encoding
Via: 1.1 edge-cache
~~~

**Hỏi:** Cache có được bỏ qua `Vary` chỉ vì `Via` cho biết cùng một edge không?

**Lời giải:** Không. Cache phải tuân thủ điều kiện chọn representation theo `Vary` và target URI; Via không thay cache key/freshness rules.

### Bài U — Gateway-generated 503

Client nhận `503` và `Via` của edge, không có backend log.

**Hỏi:** Có thể kết luận backend đã gửi `503` không?

**Lời giải:** Không. Gateway/edge có thể tự tạo response khi không có healthy upstream; phải kiểm tra source của status trong logs.

### Bài V — TLS failure

Browser không tin certificate public edge, không nhận status line hoặc Via.

**Lời giải:** TLS handshake/validation có thể thất bại **trước HTTP response**. Không có HTTP status/Via trong lần gọi ấy để diễn giải; kiểm tra TLS certificate/hostname.

### Bài W — Traceparent và Via

~~~http
Via: 1.1 gateway-a
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

**Hỏi:** Có thể dùng trace ID làm API key hoặc dùng Via làm span timeline?

**Lời giải:** Không. `traceparent` hỗ trợ tương quan distributed tracing nhưng không là credential; `Via` nêu forwarding metadata chứ không có duration/span timing.

### Bài X — Kết hợp toàn bộ bằng chứng

Browser gửi H2 tới edge, edge dùng H1 tới gateway, gateway dùng H2 tới origin. Backend thấy:

~~~text
:method: GET
:scheme: https
:authority: orders.internal
:path: /orders/42
via: 2 edge-a, 1.1 gateway-b
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

**Hỏi:** Hãy phân biệt public host, upstream authority, received HTTP versions và địa chỉ người dùng.

**Lời giải:** `orders.internal` là authority request tới backend trong hợp đồng minh họa. `api.example` là public/prior host **do proxy khai trong Forwarded**. Edge khai đã nhận H2, gateway khai đã nhận H1; origin nhận H2 theo hop gateway→origin. `198.51.100.77` là node do proxy khai đã quan sát, **không tự là authenticated user**; phải xác minh trusted proxy chain trước khi dùng. `Via` không chứng minh TLS hoặc identity trên mọi hop.

## 18. Checklist vận hành và tài liệu tham khảo

### 18.1. Khi thiết kế hệ thống

1. **Vẽ hop:** client→CDN→gateway→origin, đánh dấu nơi HTTP được parse và nơi chỉ có L4/tunnel.
2. **Ghi phiên bản inbound/outbound tách biệt** cho từng intermediary, vì `Via` mô tả received protocol.
3. **Đọc Via theo chiều**: request Via và response Via được tạo trên hai đường forwarding.
4. **Bảo toàn field semantics**: parse list/received-by/comment đúng, giữ thứ tự entries, giới hạn độ dài.
5. **Dùng pseudonym khi phù hợp** để tránh lộ hostname, port hoặc topology nhạy cảm.
6. **Đừng tin Via như credential**: xác thực socket peer/mTLS/service identity và ranh giới ingress.
7. **Đừng nhầm Via với Forwarded**: source IP/public scheme/host cần một hợp đồng khác đã xác minh.
8. **Đừng nhầm Via với tracing**: dùng spans/logs/trace IDs để đo thời gian, route và upstream instance.
9. **Chặn route loops**: kiểm tra upstream target, aliases, retries, timeouts và header growth.
10. **Dùng Max-Forwards đúng phạm vi**: `TRACE`/`OPTIONS` khi có chính sách cho phép, không áp dụng tùy tiện cho POST/GET.
11. **Xét cache/redirect riêng**: CDN hit không tạo origin request; redirect tạo request mới.
12. **Kiểm tra H1/H2/H3 conversion**: field names, pseudo-headers, framing và connection-specific fields.
13. **Đọc status cùng nguồn tạo**: 502/503/504 không thể gán hop chỉ từ Via.
14. **Bảo vệ observability**: không log secrets, sanitize raw header fields và giới hạn PII/retention.

### 18.2. Khi điều tra một sự cố

~~~text
1. Public URL, method, HTTP status và thời điểm
            ↓
2. Endpoint client đã kết nối, TLS/ALPN, protocol version
            ↓
3. Request Via tại hop có thể quan sát
            ↓
4. Trusted peer identity, route, upstream protocol, trace ID
            ↓
5. Response source: origin, gateway, CDN/cache, WAF
            ↓
6. Response Via + cache/redirect/content metadata
            ↓
7. Đối chiếu logs từ hop đầu tiên khác kỳ vọng
~~~

Không có `Via` không phải bằng chứng chắc chắn không có proxy. Có `Via` cũng không phải bằng chứng chắc chắn proxy đó đã thực sự tham gia. **Cách đọc đúng là coi Via là một mẩu dấu vết cần đối chiếu với những bằng chứng của từng kết nối và log đã được xác thực**.

**Kết luận:** `Via` có ý nghĩa nhất khi người đọc hiểu **hai chiều forwarding**, **protocol inbound tại từng intermediary** và **giới hạn tin cậy** của thông tin do HTTP message mang theo. Nó giúp phát hiện nơi có thể xảy ra protocol conversion và hỗ trợ điều tra loop, nhưng không thay `Forwarded`, distributed tracing, connection/TLS telemetry, cache metadata hay authentication. Muốn hiểu chính xác hành trình request–response, hãy kết hợp tất cả các lớp thông tin ấy theo đúng ngữ nghĩa và ranh giới tin cậy.

### 18.3. Nguồn quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ngữ nghĩa request–response, intermediaries, message forwarding và HTTP fields.
- [RFC 9110 — mục 7.6.3: Via](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.3): cú pháp `Via`, received-protocol, received-by, pseudonyms và mục đích của field.
- [RFC 9110 — mục 7.6.2: Max-Forwards](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.2): giới hạn forwarding cho `TRACE` và `OPTIONS`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request-target, `Host`, connection management, message framing và `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, field blocks, streams, protocol conversion và connection-specific field restrictions.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics qua QUIC streams và field sections.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `for`, `by`, `host`, `proto` và trách nhiệm bảo vệ thông tin qua proxy.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Age`, `Vary`, freshness và shared caches.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): metadata cache khi được triển khai, khác với `Via`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): authority, URI host/port và syntax tham chiếu.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS peer authentication và bảo vệ kết nối.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections/streams, nền tảng transport của HTTP/3.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` và `tracestate` để liên kết spans, **không phải user authentication**.




