# Ranh giới tin cậy khi đọc thông tin do proxy chuyển tiếp

Một ứng dụng backend ghi log: `clientIp=127.0.0.1`, `publicScheme=https` và `userRole=admin`. Nhưng kết nối thực tế của ứng dụng chỉ đến từ API gateway, còn ba giá trị kia được đọc từ các HTTP header. Có thể tin chúng không? **Không thể chỉ nhìn chuỗi header mà trả lời.** Cần xác định **ai được quyền cung cấp dữ liệu, người nhận đã xác thực bên gửi bằng cách nào, proxy có xóa những giá trị do client tự chèn không và các tầng xử lý có cùng một cách diễn giải không**.

Đó là vấn đề của **ranh giới tin cậy** (*trust boundary*) khi HTTP request đi qua forward proxy, CDN, reverse proxy, load balancer, API gateway hoặc service mesh. HTTP cho phép các intermediary chuyển tiếp hoặc biến đổi thông điệp và bổ sung thông tin như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Via`. Tuy nhiên, **cú pháp hợp lệ không chứng minh nguồn gốc đáng tin**. Nếu nhầm lẫn, hệ thống có thể bị giả IP để vượt kiểm soát, poisoning đường dẫn đăng nhập, trộn dữ liệu cache giữa tenant hoặc phát sinh lỗi do các tầng định tuyến khác nhau.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu mô-đun là hiểu trọn hành trình request–response qua URL, method, status, header, body, phiên bản HTTP và kết nối; thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Ở đây, mọi ví dụ đều tập trung vào câu hỏi: **điều gì thực sự quan sát được tại một hop, điều gì chỉ được khai báo, và một ứng dụng được phép hành động dựa trên thông tin nào?**

Sau bài, bạn có thể:

- Phân biệt **socket peer**, **proxy identity**, **client-side observed address**, **public origin** và **authenticated principal**.
- Xác định các trust boundaries trên sơ đồ nhiều proxy, kể cả đường đi bất ngờ **bypass CDN/gateway**.
- Thiết kế chính sách **strip → validate → normalize → emit** thông tin proxy tại đúng điểm vào.
- Phân tích `Forwarded` theo RFC 7239 và các convention `X-Forwarded-*` khi có nhiều hop, quoted IPv6, giá trị lặp và giá trị không xác định.
- Mô tả vì sao một phép “lấy IP đầu tiên” hoặc “tin N hop cuối” chỉ đúng dưới những giả định rất cụ thể.
- Dùng metadata về scheme/host để tạo `Location`, cookie, cache/CORS một cách nhất quán **mà không dùng nó làm authentication**.
- Chẩn đoán các mã `400`, `401`, `403`, `407`, `421`, `429`, `431`, `502` và `504` theo hop trả status.
- Viết mô phỏng Java 11 không mạng về việc dựng và kiểm soát một **trusted request context**, cùng test scenarios chống header spoofing.

## 1. Trust boundary là gì trong một HTTP request?

**Trust boundary** là điểm mà hệ thống phải chuyển từ “dữ liệu do bên ngoài có thể điều khiển” sang “dữ liệu được một thành phần đã xác thực kiểm chứng hoặc được ủy quyền cung cấp”. Một HTTP proxy có thể đứng ở cả hai phía boundary: nó nhận request từ phía ít tin cậy hơn, rồi tạo request mới đi vào vùng có quyền truy cập cao hơn.

~~~mermaid
flowchart LR
    C["Client Internet<br/>Không tin header tự khai"] --> E["Public edge<br/>Validate + xóa header giả"]
    E -->|"Kết nối được kiểm soát"| G["Gateway<br/>Policy + routing"]
    G -->|"Upstream được xác thực"| B["Backend<br/>Chỉ nhận trusted context"]
~~~

Một thiết kế đúng **không đơn giản là “tin `X-Forwarded-For` nếu có CDN”**. Nó cần bảo đảm CDN thực sự là peer mà hệ thống quan sát, mọi đường ingress đều đi qua bước kiểm chứng, và thông tin được tạo sau kiểm chứng không bị bên không được phép thay đổi.

### 1.1. Bốn cấp thông tin khác nhau

| Khái niệm | Nguồn hình thành | Có thể khẳng định điều gì? |
|---|---|---|
| **Transport remote peer** | Kết nối TCP/QUIC của hop hiện tại | Endpoint trực tiếp đã thiết lập kết nối tới server |
| **Authenticated proxy/service identity** | mTLS, cơ chế workload identity hoặc xác thực kênh tương ứng | Bên trực tiếp được xác thực là một proxy/service được cấp phép |
| **Forwarded request metadata** | `Forwarded`/`X-Forwarded-*` do một intermediary tạo | Lời khai về những hop trước, **nếu nguồn được xác thực và chuẩn hóa** |
| **Authenticated end-user principal** | Session, token, cơ chế ứng dụng, client certificate assertion được kiểm chứng | Danh tính và quyền ở tầng nghiệp vụ theo hợp đồng auth |

Địa chỉ IP của peer có thể là một tín hiệu bảo mật trong network policy, nhưng **không tự là danh tính người dùng**. mTLS của gateway chứng minh danh tính gateway trên kết nối backend, **không tự chứng minh user nào đã gọi request**. Một dòng `Forwarded: for=...` tự thân càng không có quyền cấp access.

### 1.2. Ai đang nói với ai trên từng hop?

Giả sử:

~~~text
Browser (198.51.100.77)
  └─HTTPS→ CDN (192.0.2.10)
               └─HTTPS→ Gateway (203.0.113.20)
                              └─HTTP/mTLS→ Orders backend
~~~

Các IP `198.51.100.77`, `192.0.2.10`, `203.0.113.20` là địa chỉ minh họa dành cho tài liệu. Backend có thể quan sát **203.0.113.20** là TCP peer trực tiếp, chứ không thể đọc ngược kết nối TCP cũ để tìm `198.51.100.77`. Muốn biết địa chỉ edge đã quan sát, phải có **assertion từ proxy đáng tin** và policy cho phép dùng nó.

### 1.3. Nguyên tắc bằng chứng mạnh hơn chuỗi header

~~~text
Bằng chứng trực tiếp:
  remote socket peer, identity của kết nối, public listener/TLS state

Dữ liệu do proxy khai:
  Forwarded / X-Forwarded-For / X-Forwarded-Proto / X-Forwarded-Host

Dữ liệu do client tự khai:
  Bất kỳ request field nào nếu chưa được trusted edge kiểm soát
~~~

Một giá trị chỉ trở nên hữu dụng trong trust model khi có **chuỗi chứng thực từ nguồn được phép**. Không có cơ chế HTTP chung khiến tên header bắt đầu bằng `X-Forwarded-` tự được nâng lên thành thông tin đáng tin.

## 2. Mô hình đe dọa: attacker có thể điều khiển những gì?

Với một public HTTP endpoint, attacker có thể cố gắng gửi:

~~~http
GET /admin HTTP/1.1
Host: api.example
Forwarded: for=127.0.0.1;proto=https;host=admin.example
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example
X-Authenticated-User: administrator

~~~

Đây là ví dụ **request không tin cậy**, không có bất kỳ bằng chứng nào rằng caller thật sự đến từ localhost, dùng HTTPS hay đã được xác thực là admin. Một client trên Internet thường có thể tự thêm các HTTP fields theo khả năng của HTTP library. Browser giới hạn một số field do JavaScript được phép đặt, nhưng **không nên dùng hạn chế của browser như lớp xác thực API** vì các HTTP client khác không bị ràng buộc như vậy.

### 2.1. Những quyền attacker thường có

- **Request target**: thay path/query, method, request body, encoding trong phạm vi hệ thống nhận.
- **Header fields**: tự khai địa chỉ client, scheme, host forwarded, role, correlation ID, trừ những field bị client stack cụ thể hạn chế.
- **Thứ tự và số lần xuất hiện**: thử nhiều field lines, nhiều giá trị, chữ hoa–thường khác nhau trong H1, các giá trị có quote/dấu phẩy.
- **Tạo kết nối trực tiếp**: nếu gateway/backend vô tình mở cổng ra mạng không tin cậy, attacker có thể tìm cách bypass lớp edge.
- **Tác động qua URL/redirect**: đưa hệ thống tới host/port khác khi upstream fetch URL do user kiểm soát.

### 2.2. Những gì attacker không tự chứng minh được

- Địa chỉ socket peer thật ở server nhận kết nối.
- Đã sở hữu private key tương ứng với client certificate mTLS được phép.
- Đã đi qua đúng CDN hoặc gateway nếu có một đường bypass chưa được chặn.
- Đã được backend xác thực principal/role/scope.
- TLS handshake thực tế của hop trước chỉ bằng `X-Forwarded-Proto: https`.

**Ranh giới an toàn phải dựa trên các bằng chứng này hoặc các cơ chế xác thực tương đương**, không dựa trên vẻ ngoài của một field.

### 2.3. Nguy cơ do cấu hình nội bộ, không chỉ attacker bên ngoài

Một service nội bộ bị xâm nhập cũng có thể gửi header giả tới backend nếu backend “tin mọi IP private”. Một gateway cấu hình sai có thể append vào `X-Forwarded-For` do client đã đưa vào mà không xóa tiền tố giả. Vì vậy trusted proxy list phải **cụ thể theo peer/workload**, không mặc định mọi node trong một VLAN hay dải mạng riêng là đủ tin.

## 3. Xác định vị trí boundary trên sơ đồ triển khai

Một đường đi có thể là:

~~~mermaid
flowchart TD
    A["User agent"] --> C["CDN / WAF"]
    C --> G["API gateway"]
    G --> B["Backend"]
    A -. "Đường bypass nếu cấu hình sai" .-> G
    A -. "Cổng backend bị lộ nếu cấu hình sai" .-> B
~~~

Đường nét đứt là **rủi ro cần loại bỏ hoặc kiểm soát**, không phải tính năng mặc định. Nếu application chỉ được bảo vệ khi mọi request đi qua CDN, thì một kết nối trực tiếp đến gateway hoặc backend **không được tiếp nhận các metadata đã giả là của CDN**.

### 3.1. Edge là điểm bắt đầu chuỗi tin cậy

Một public edge hợp lý:

1. Quan sát remote peer thật.
2. Xác định target public URI theo request-target, `Host`/`:authority` và TLS/listener context hợp lệ.
3. Thực hiện host/route validation và HTTP syntax validation.
4. Xóa các forwarded/identity assertions mà external client không có quyền cung cấp.
5. Tạo metadata mới **từ quan sát của chính edge** theo một hợp đồng đã chọn.
6. Gửi request upstream trên kết nối có chính sách tin cậy, timeout và giới hạn kích thước.

Nếu có **hai điểm vào hợp lệ** (ví dụ CDN và một dedicated direct ingress), mỗi điểm phải được kiểm chứng và chuẩn hóa tương ứng, không áp dụng mù quáng giả định “mọi traffic chắc chắn đi qua CDN”.

### 3.2. Gateway là bên nhận đã xác thực, không chỉ bên đọc header

Gateway nên kiểm tra **connection peer** là CDN/edge được ủy quyền trước khi tin metadata đã đến. Khi gateway forward về backend, backend cũng cần xác thực peer là gateway được phép. Mỗi boundary là một lần kiểm chứng riêng:

~~~text
External client → Edge:
  Không tin inbound Forwarded và X-Forwarded-*

Edge → Gateway:
  Gateway chỉ tin metadata từ edge đã xác thực

Gateway → Backend:
  Backend chỉ tin trusted context từ gateway đã xác thực
~~~

### 3.3. Tài liệu hóa trust boundary bằng bảng

| Hop | Ai có quyền tạo metadata? | Bên nhận cần kiểm tra | Khi sai thì làm gì? |
|---|---|---|---|
| Internet → edge | Edge tạo lại dựa trên kết nối client | Request grammar, public origin, route policy | Reject/sanitize, không lấy header giả |
| Edge → gateway | Edge được cấu hình | Peer identity/network ACL, metadata contract | Reject hoặc coi metadata là không tin |
| Gateway → backend | Gateway được cấu hình | mTLS/workload peer/ingress policy | Reject trước khi dùng proxy metadata |
| Backend → service khác | Bên gọi service được ủy quyền | Caller identity và quyền của API | Không truyền user/role từ header tự khai |

## 4. Forwarded, X-Forwarded-* và giá trị thật sự có thể dùng

### 4.1. RFC 7239 Forwarded

Một trusted proxy có thể sinh:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Các tham số có ý nghĩa:

| Tên | Mô tả | Không được suy |
|---|---|---|
| `for` | Node đã gửi request tới proxy đang mô tả | Đây chắc chắn là một end-user cụ thể |
| `by` | Node/interface của proxy nhận request | Giá trị ấy tự xác thực proxy |
| `host` | Host/authority trước khi proxy xử lý request | Nó có thể thay thế Host hiện tại cho mọi quyết định |
| `proto` | Scheme/protocol request tới proxy, thường `http`/`https` | Đây là HTTP/2 hay có TLS ở mọi hop |

`Forwarded` có thể chứa nhiều elements, phân cách bằng dấu phẩy, với nhiều tham số trong mỗi element phân cách bằng dấu chấm phẩy:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10;by=203.0.113.20
~~~

Đó là chuỗi **do các proxy khai báo**, không phải một chuỗi có xác thực mật mã tự động. Một client cũng có thể tự gửi đúng y nguyên.

### 4.2. X-Forwarded-For và các convention đi kèm

~~~http
X-Forwarded-For: 198.51.100.77, 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
X-Forwarded-Port: 443
~~~

Các trường `X-Forwarded-*` phổ biến nhưng **không có một grammar và semantics chung** đảm bảo mọi sản phẩm parse giống nhau. `X-Forwarded-For` thường được append, còn `X-Forwarded-Proto`/`X-Forwarded-Host` có thể được replace theo contract. Không tự dùng cùng một thuật toán “lấy đầu/lấy cuối” cho mọi field.

### 4.3. Dữ liệu không nên được tin mặc định

~~~http
Forwarded: for=127.0.0.1;host=admin.example;proto=https
X-Forwarded-For: 127.0.0.1
X-Forwarded-Host: admin.example
X-Forwarded-Proto: https
~~~

Nếu xuất hiện từ client untrusted, tất cả là **dữ liệu đầu vào**. Nếu backend tin chúng, đó là lỗi trust boundary. Cách sửa là **chặn/chuẩn hóa ở trusted edge và xác thực peer trên mỗi hop**, không chỉ đổi tên header.

### 4.4. `Via` khác Forwarded

~~~http
Via: 1.1 edge-proxy
~~~

`Via` hỗ trợ ghi nhận intermediary trong HTTP message forwarding. Nó không phải `Forwarded`, không tự chỉ ra IP của client và không xác thực route/role. Một gateway không được dùng `Via: 1.1 trusted-edge` tự khai để bỏ qua authentication.

### 4.5. `Host`/`:authority` khác Forwarded host

- `Host` của HTTP/1.1 và `:authority` của HTTP/2/3 tham gia xác định **target URI của request hiện tại**.
- `Forwarded: host=...` hoặc `X-Forwarded-Host` có thể mô tả **host của request trước một proxy**.
- TLS SNI liên quan lựa chọn TLS context/identity, không phải HTTP path và không thay thế Host.
- Socket peer/IP là endpoint mạng, không phải cùng một khái niệm với HTTP authority.

Không để routing đọc `Host` hiện tại, còn authorization đọc `X-Forwarded-Host` mâu thuẫn. **Cần một quy tắc về public origin và upstream target thống nhất giữa các tầng**.

## 5. Đọc chuỗi proxy: đừng tin “IP đầu tiên”

Giả sử client đi qua CDN và gateway:

~~~text
Client 198.51.100.77 → Edge 192.0.2.10
                     → Gateway 203.0.113.20
                     → Backend
~~~

Một chuỗi `X-Forwarded-For` trong cấu hình append có thể là:

~~~http
X-Forwarded-For: 198.51.100.77, 192.0.2.10
~~~

Backend quan sát peer trực tiếp là `203.0.113.20`. Nếu edge **đã xóa XFF từ client** và gateway append đúng, có thể lý giải:

- `192.0.2.10` là edge đã gửi request tới gateway.
- `198.51.100.77` là peer không tin cậy đầu tiên mà edge quan sát từ phía client.

Nhưng nếu client gửi:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

và edge **chỉ append**:

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

thì kết quả phía backend sau một hop nữa có thể chứa **tiền tố giả `127.0.0.1`**. Lấy IP đầu tiên dẫn tới kết luận sai và có thể mở quyền nội bộ cho attacker.

### 5.1. Một thuật toán thường dùng: từ peer gần nhất về phía client

Với chain kiểu XFF append có contract rõ, có thể:

1. Bắt đầu bằng **socket peer thực tế** mà backend quan sát.
2. Nếu peer không nằm trong tập trusted proxies, **bỏ qua XFF như metadata không tin cậy**.
3. Nếu peer đáng tin, xem địa chỉ ứng với hop trước theo thứ tự **từ phải sang trái**.
4. Bỏ qua những hops đã được xác thực là proxy đáng tin theo cấu hình.
5. Địa chỉ đầu tiên không còn thuộc trusted proxy set là **peer bên ngoài vùng proxy tin cậy**, không mặc nhiên là thiết bị người dùng.

~~~text
socket peer       = 203.0.113.20   [trusted gateway]
X-Forwarded-For    = 198.51.100.77, 192.0.2.10
trusted proxies    = {203.0.113.20, 192.0.2.10}

Bước 1: 203.0.113.20  → gateway đã tin
Bước 2: 192.0.2.10    → edge đã tin
Bước 3: 198.51.100.77 → peer ngoài trust boundary
~~~

**Điều kiện tối quan trọng:** Những phần tử phía tin cậy phải thực sự được tạo/append bởi các proxy đúng như cấu hình và không thể bị các đường bypass đánh lừa. Một thuật toán duyệt chuỗi không thể cứu được topology sai.

### 5.2. Tại sao cấu hình “trust N hops” có thể sai?

Giả sử:

~~~text
Đường A: Client → CDN → Gateway → Backend
Đường B: Client ───────→ Gateway → Backend
~~~

Backend luôn tin “hai proxy cuối”. Trên đường B, một phần giá trị do client tự chèn có thể chiếm chỗ giả định là CDN. Nếu gateway không có hành vi strip/normalize tương ứng theo ingress, **hop-count trust** có thể bị exploit.

Không có một giá trị N chung đúng cho mọi request nếu hệ thống có đường vào khác số hop; cần **ràng buộc đường ingress bằng network policy và peer identity**, hoặc có policy riêng cho từng ingress đã xác thực.

### 5.3. Nếu có NAT, VPN hoặc forward proxy bên ngoài?

`198.51.100.77` có thể là IP của một NAT mà 100 người dùng chung, VPN exit hoặc corporate forward proxy. Vì vậy kết luận đúng nên là **“địa chỉ peer đầu tiên ngoài vùng proxy tin cậy”**, không nhất thiết “địa chỉ máy cuối của user”.

Không dùng IP làm user identity, cũng không biến inferred geo-IP thành vị trí chính xác của người dùng.

## 6. Parse đúng dữ liệu: syntax validation và trust validation khác nhau

Một hệ thống phải vượt qua **hai cửa kiểm tra riêng**:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Field syntax hợp lệ?"}
    B -->|"Không"| X["Reject / lỗi cú pháp"]
    B -->|"Có"| C{"Sender và chain được tin?"}
    C -->|"Không"| Y["Không dùng metadata làm chứng cứ"]
    C -->|"Có"| D["Validate theo policy và mục đích"]
    D --> E["Trusted request context"]
~~~

### 6.1. RFC 7239 có quoted-string và dấu phân cách nhiều cấp

~~~http
Forwarded: for="[2001:db8::5]:51515";proto=https;host="api.example:8443"
~~~

Ở đây địa chỉ IPv6/port phải được đọc theo ngữ pháp node identifier và quoted-string. **Không thể tách IPv6 bằng dấu `:` đầu tiên**. Nếu raw field chứa dấu phẩy/chấm phẩy nằm trong quote, parser đơn giản `split(",")`/`split(";")` có thể hiểu sai elements/parameters.

### 6.2. Không phải mọi for đều là IP

~~~http
Forwarded: for=unknown
Forwarded: for=_obfuscated-node
~~~

`unknown` và obfuscated identifier có ý nghĩa riêng theo RFC 7239. Không gọi DNS resolution cho các chuỗi này, không biến chúng thành `0.0.0.0`, không coi là loopback hoặc xác thực user.

### 6.3. Multiple fields, duplicate parameters và giới hạn byte

Một request có thể mang nhiều field lines hoặc các giá trị list:

~~~http
Forwarded: for=198.51.100.77
Forwarded: for=192.0.2.10
~~~

Việc gom thành list phải theo quy tắc field tương ứng **và bảo toàn thứ tự**. Với các field mang scheme/host trong một contract yêu cầu **một giá trị duy nhất**, giá trị lặp/mâu thuẫn nên bị **reject** thay vì một tầng lấy đầu, tầng khác lấy cuối.

**Giới hạn header bytes, số elements, số hops và độ dài từng parameter.** Một chain được append mãi có thể bị khai thác gây `431 Request Header Fields Too Large`, quá tải parser hoặc làm tràn log.

### 6.4. Field name case và protocol conversion

HTTP field names không phân biệt chữ hoa–thường về ngữ nghĩa. Trong H2/H3, field names được truyền lowercase. Không cho client qua mặt quy tắc chỉ vì gửi cả:

~~~http
X-Forwarded-Proto: http
x-forwarded-proto: https
~~~

HTTP/1.1 và H2/H3 có framing khác nhau; gateway không được copy các field connection-specific kiểu H1 (`Connection`, `Transfer-Encoding: chunked`) sang H2/H3. **Authority/framing parsing nhất quán là một phần bảo vệ trust boundary**, không chỉ forwarding metadata.

## 7. Thiết lập trusted ingress: strip → validate → normalize → emit

Một chính sách tốt có thể diễn tả bằng pipeline:

~~~mermaid
flowchart LR
    U["Untrusted request"] --> P["HTTP parser + target validation"]
    P --> S["STRIP forwarded/identity headers của client"]
    S --> V["VALIDATE socket peer, TLS, host, route"]
    V --> N["NORMALIZE context đã xác minh"]
    N --> E["EMIT metadata được phép tới upstream"]
~~~

Từng bước có ý nghĩa riêng:

### 7.1. Strip: bỏ những field mà client không được quyền đặt

Ví dụ danh sách cần cân nhắc theo hợp đồng:

~~~text
Forwarded
X-Forwarded-For
X-Forwarded-Proto
X-Forwarded-Host
X-Forwarded-Port
X-Real-IP
X-Authenticated-User
X-Authenticated-Roles
X-Client-Cert-Verified
~~~

Không phải mọi hệ thống có đúng các tên này; cần rà soát **toàn bộ aliases** mà ứng dụng/framework phía sau đọc. Xóa một tên nhưng backend lại tin một tên tương đương do client đưa vào không giải quyết được vấn đề.

Không nên xóa bừa `Authorization` hoặc `Cookie` nếu API cần chúng để xác thực; đây là credentials của request với policy forward **khác** forwarded identity metadata.

### 7.2. Validate: xác nhận evidence ở edge

Những thứ edge có thể xác minh trực tiếp:

- Peer address từ socket và các thuộc tính transport thực.
- TLS state của listener, SNI/certificate policy và ALPN khi thích hợp.
- HTTP target URI, `Host`/`:authority` và public-origin allowlist.
- Route được phép, kích thước/định dạng HTTP message.

Nếu edge nằm sau một L4 load balancer có PROXY protocol, nó chỉ nên tin transport metadata ấy khi **listener được bảo vệ** và peer là load balancer được cấp phép. PROXY protocol **không phải một HTTP field**; cho bất kỳ Internet client gửi PROXY bytes tới listener tin cậy có thể tạo spoofing ở tầng transport.

### 7.3. Normalize: tạo context có cấu trúc

Một trusted request context nên phân biệt:

~~~text
observedPreviousPeerIp
validatedPublicScheme
validatedPublicAuthority
trustedProxyIdentity
authenticatedUserPrincipal  (nếu có; nguồn auth khác!)
requestMethod
routeName
~~~

Không trộn IP với account ID, public host với upstream host hoặc `proto=https` với HTTP/2. Nếu không có dữ liệu chính xác, dùng **unknown/missing có kiểm soát** thay vì bịa địa chỉ.

### 7.4. Emit: upstream chỉ nhận metadata đã kiểm chứng

Edge có thể tạo:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Gateway có thể append hop tiếp theo theo RFC/policy nếu hợp đồng cho phép. Backend chỉ tin field ấy **sau khi xác thực hop gửi tới**; các lớp khác trong backend nên dùng một trusted context đã được framework xác minh thay vì tự parse lại raw header ở mỗi controller.

### 7.5. Không nên tin cả hai family header khi không có precedence

Nếu request nội bộ mang:

~~~http
Forwarded: proto=https;host=api.example
X-Forwarded-Proto: http
X-Forwarded-Host: admin.example
~~~

thì không có quy tắc HTTP phổ quát nói một field **tự động thắng**. Một hệ thống nên chọn nguồn sự thật duy nhất (hoặc từ chối mâu thuẫn), đảm bảo edge và backend **cùng** cách diễn giải. Không để rate limiter, redirect builder và auth middleware tự chọn các field khác nhau.

## 8. Xác thực từng hop bằng TLS, mTLS và network policy

### 8.1. HTTPS từ client tới edge

Browser gọi:

~~~text
https://api.example/orders/42
~~~

TLS của client thường xác thực public endpoint theo tên được yêu cầu. **Điều này không xác thực HTTP user ở tầng ứng dụng**, và không chứng minh toàn bộ hop phía sau cũng được mã hóa.

### 8.2. TLS termination và upstream re-encryption

~~~text
Client == TLS A ==> Edge == TLS B ==> Gateway
                         |
                         | HTTP request được giải mã để xử lý
~~~

Đây là **hai TLS sessions độc lập**. Edge có thể đọc/viết HTTP metadata rồi tạo request upstream. Nếu TLS B là mTLS, gateway có thể xác thực edge bằng certificate/service identity — điều này hỗ trợ trust metadata, nhưng backend/gateway vẫn phải kiểm tra quyền của từng resource.

### 8.3. Chứng thư proxy không tự xác thực user gốc

~~~text
User --TLS/client auth?--> Edge --mTLS--> Gateway --mTLS--> Backend
~~~

Backend biết TLS peer trực tiếp là gateway, không tự nhìn thấy mTLS client certificate của phiên TLS đầu. Nếu cần end-user identity, edge/gateway phải **xác thực** rồi chuyển assertion có bảo vệ và giới hạn scope, hoặc backend xác thực bearer token/session được chuyển hợp lệ.

Không chấp nhận:

~~~http
X-Client-Cert-Verified: true
~~~

do caller tự gửi làm bằng chứng mTLS. Chỉ được tin metadata tương đương khi gateway đã tạo nó theo quy trình được ủy quyền và backend xác thực nguồn gửi.

### 8.4. IP allowlist không đủ nếu listener lộ rộng

Một ACL chỉ cho dải IP gateway truy cập có ích, nhưng có thể bị suy yếu bởi NAT, IP reassignment, môi trường multi-tenant hoặc proxy bị xâm nhập. Kết hợp **network isolation, mTLS identity, least privilege và policy theo resource**, thay vì mặc định “địa chỉ private = tất cả đều đáng tin”.

### 8.5. Passthrough và CONNECT không thấy HTTP đã mã hóa

Một L4 TLS passthrough hoặc HTTP CONNECT tunnel thông thường **không giải mã HTTP content**. Nó có thể biết địa chỉ/port đích tunnel và một số metadata kết nối, nhưng không tự có bằng chứng để khẳng định `Host`, path hay `Authorization` của request nằm bên trong TLS. Đừng bắt một tầng chưa parse HTTP phát sinh metadata HTTP mà nó không trực tiếp quan sát.

## 9. Sai boundary dẫn đến sai public scheme, host và redirect

Giả sử:

~~~text
Browser --HTTPS--> Reverse proxy --HTTP--> Backend
~~~

Backend thấy kết nối hop cuối là HTTP, nhưng URL public vẫn là `https://api.example`. Reverse proxy có thể giúp backend biết public scheme và host:

~~~http
Forwarded: proto=https;host=api.example;for=198.51.100.77
~~~

**Điều kiện:** giá trị phải do proxy đáng tin tạo/chuẩn hóa, không đến từ client tự khai.

### 9.1. Vòng redirect vì backend suy scheme sai

~~~text
Client GET https://api.example/login
  → Edge giải TLS, forward HTTP tới backend
  → Backend tưởng public scheme là http
  → 301 Location: https://api.example/login
  → Client lặp lại cùng URL
~~~

Giải pháp: cấu hình **public base URL** và proxy-awareness nhất quán, hoặc đọc trusted forwarded scheme theo policy. Phân định edge hay backend là nơi thực hiện canonical redirect; không sử dụng `X-Forwarded-Proto` từ Internet để “sửa” HTTPS check.

### 9.2. Host spoofing tạo reset-password link nguy hiểm

Một user không tin cậy gửi:

~~~http
GET /reset-password HTTP/1.1
Host: api.example
X-Forwarded-Host: attacker.example

~~~

Backend xây URL từ `X-Forwarded-Host` rồi gửi email:

~~~text
https://attacker.example/reset-password?token=...
~~~

Đó là **password-reset poisoning**. Không giải quyết bằng việc chỉ kiểm tra chuỗi trông giống hostname; phải dùng public base URI cấu hình/allowlist và trusted origin metadata, đặc biệt đối với links mang token.

### 9.3. Cookie và TLS offloading

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Browser xét cookie theo **public response URL** và cookie policy. Backend cần biết public scheme đáng tin để phát `Secure` đúng; không xóa Secure chỉ vì upstream backend dùng HTTP.

Nếu backend gửi:

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Secure
~~~

cho một browser truy cập `api.example` thì domain không phù hợp và cookie thường bị từ chối. Không để hostname upstream rò vào `Set-Cookie` hoặc `Location`.

### 9.4. HSTS không bật TLS giữa proxy và backend

~~~http
Strict-Transport-Security: max-age=31536000
~~~

HSTS hướng user agent sử dụng HTTPS cho public host theo chuẩn. Nó **không bảo vệ hop edge→backend**; cần cấu hình upstream TLS/mTLS và xác thực identity riêng nếu hệ thống yêu cầu.

## 10. Authentication, authorization và rate limiting: không dùng IP giả làm danh tính

Một API gateway có thể dùng IP để giảm spam, nhưng với request có tác dụng nghiệp vụ cần phân biệt:

~~~text
networkPeer           = kết nối trực tiếp
observedExternalPeer  = peer ngoài trusted proxy chain
authenticatedUser     = user được xác thực bằng token/session
tenantId              = tenant mà user được phép truy cập
routeName             = API được chọn
~~~

Một field `X-Forwarded-For` **không tạo** `authenticatedUser`; `Forwarded: host=admin.example` cũng **không cấp** quyền admin. Không nên cho request từ IP tự nhận là loopback bỏ qua kiểm tra quyền.

### 10.1. `Authorization` và `Proxy-Authorization` có phạm vi khác

Client gọi API:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

`Authorization` là credential của tài nguyên/HTTP authentication phía origin. Một forward proxy riêng có thể dùng `407 Proxy Authentication Required` và `Proxy-Authorization` để xác thực client của proxy.

| Loại xác thực | Field/status đặc trưng | Đích tin cậy |
|---|---|---|
| Xác thực origin/API | `Authorization`, `401`, `WWW-Authenticate` | Dịch vụ tài nguyên hoặc gateway được ủy quyền xác thực |
| Xác thực forward proxy | `Proxy-Authorization`, `407`, `Proxy-Authenticate` | Proxy đang nhận hop tương ứng |
| Xác thực proxy/service peer | mTLS/identity/network authorization | Thành phần HTTP intermediary cụ thể |
| Xác thực người dùng ứng dụng | Session/Bearer/token và logic authorization | User/principal theo hợp đồng nghiệp vụ |

Không forward proxy credentials tới origin, không log Bearer token và không lấy giá trị `X-Authenticated-User` do client tự khai để thay token verification.

### 10.2. IP allowlist chỉ là một lớp chính sách

Giả sử một endpoint chỉ cho phép mạng doanh nghiệp. IP từ trusted edge có thể giúp kiểm tra điều kiện mạng, nhưng:

- Nhiều user có thể đi qua một NAT hoặc corporate proxy.
- Một user có thể đổi mạng hoặc VPN endpoint.
- Header address có thể bị giả nếu trust boundary sai.
- Một IP hợp lệ không có nghĩa người dùng đó được thực hiện mọi hành động.

Với tài nguyên nhạy cảm, kết hợp kiểm tra network, user principal, scope và tenant; **deny by default** khi thiếu bằng chứng, thay vì suy “không biết IP thì là localhost”.

### 10.3. Rate limiting trước và sau authentication

Gateway có thể dùng:

| Giai đoạn | Khóa rate limit hợp lý | Rủi ro cần xét |
|---|---|---|
| Anonymous/public API | Trusted observed peer IP, route, hành vi | NAT nhiều user, bot rotation, IPv6 |
| API key đã xác minh | API key identity + route/tenant | Key sharing, quota scope |
| User đã đăng nhập | Authenticated principal + tenant + endpoint | Role/tenant authorization vẫn phải kiểm tra |
| Service-to-service | Workload identity + route/cost | Retry storms, shared service identity |

Khi giới hạn:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

`Retry-After: 30` là hướng dẫn đợi theo đơn vị giây; không chứng minh caller đã được xác thực hay tất cả request sau 30 giây chắc chắn thành công. **Đừng để attacker thay `X-Forwarded-For` để tạo vô hạn rate-limit buckets.**

### 10.4. Identity metadata do gateway tạo

Gateway có thể thêm một assertion nội bộ:

~~~http
X-Authenticated-User: user-42
X-Authenticated-Tenant: tenant-a
~~~

Đây **không phải field HTTP chuẩn có giá trị authentication tự thân**. Để backend được tin:

1. Edge phải loại mọi field cùng tên từ client không tin cậy.
2. Gateway xác thực user và kiểm tra token/session thật.
3. Kênh gateway→backend và peer identity phải được bảo vệ.
4. Backend chỉ tin assertion từ gateway đã được cấp phép.
5. Backend vẫn cần kiểm tra quyền trên tài nguyên theo hợp đồng.

Một thiết kế tốt còn hạn chế backend được **delegate** quyền nào, thay vì xem gateway là quyền admin không điều kiện.

## 11. Cache, CORS và content negotiation qua trust boundary

### 11.1. Cache không thể dùng một host do client tự khai

Hai public URL:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

có thể đều đi tới `profiles.internal`. Nếu CDN/shared cache tạo cache key chỉ từ upstream `Host: profiles.internal` và path `/profile`, nó có thể trộn hai tenant.

Cache phải xét **target URI logic**, chính sách tái sử dụng, `Cache-Control`, `Vary`, auth và các điều kiện representation. Một `Forwarded: host=tenant-a.example` do client tự viết **không** là cơ sở an toàn để chọn tenant/cache entry.

### 11.2. Vary và content negotiation

Client:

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

~~~

Cache cần xem `Vary` khi chọn biến thể. Nhưng không tự thêm:

~~~http
Vary: X-Forwarded-For
~~~

chỉ vì header tồn tại; điều đó có thể làm giảm khả năng reuse, tăng cardinality và **không giải quyết việc response thực sự cá nhân hóa**. Nếu response phụ thuộc user, phải có cache policy và authorization phù hợp.

### 11.3. Shared cache và thông tin nhạy cảm

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

Shared cache có các hạn chế đặc biệt với request chứa `Authorization`. Với dữ liệu riêng tư, API thường dùng:

~~~http
Cache-Control: private, no-store
~~~

Không dùng địa chỉ client hoặc `X-User-ID` do client tự khai làm ranh giới bảo vệ dữ liệu cache. `Vary: Cookie` cũng không tự biến shared cache thành một hệ thống authentication an toàn.

### 11.4. CORS Origin và HTTP Host là hai dữ liệu khác nhau

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example
Forwarded: host=api.example;proto=https

~~~

`Host` là authority của request hiện tại; `Origin` là origin của ngữ cảnh tạo request theo browser; `Forwarded host` là metadata về hop trước do proxy khai báo.

Nếu một response CORS thay đổi theo request `Origin`, khi cacheable cần xét:

~~~http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
~~~

`Origin` có thể được một HTTP client ngoài browser tự gửi, nên **không dùng CORS làm authentication**. Không bao giờ thay `Origin` bằng `X-Forwarded-Host` để kiểm tra quyền đọc tài khoản.

### 11.5. Cache hit không có backend hop tương ứng

~~~mermaid
flowchart TD
    C["Client"] --> E["CDN edge"]
    E --> Q{"Cache hit hợp lệ?"}
    Q -->|"Có"| R["Trả response từ cache"]
    Q -->|"Không"| G["Gateway + origin"]
    G --> R
~~~

Ở cache hit, backend không nhận request và không có `Forwarded` log cho lần gọi đó. Đây có thể là hoạt động hợp lệ theo RFC 9111; cần xem edge cache logs, `Age`, `Cache-Control`, `Vary` trước khi nghi lỗi mạng.

## 12. HTTP versions và trust: truyền field không thay chứng thực

Trong hệ thống thực tế:

~~~text
Client -- HTTP/3 over QUIC/TLS --> CDN
CDN -- HTTP/2 over TLS/mTLS --> Gateway
Gateway -- HTTP/1.1 over TLS --> Backend
~~~

`Forwarded` có thể đi xuyên các hop, nhưng **mỗi hop là một kết nối/protocol riêng**:

~~~text
HTTP/2 field block logic:
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Sau gateway, một request HTTP/1.1 có thể là:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10

~~~

Hai thông điệp trên là **minh họa format logic**, không phải bằng chứng truy vết có chữ ký. Gateway có thể rewrite path/authority theo chính sách; backend phải kiểm tra peer đáng tin trước khi dùng thông tin public origin.

### 12.1. `proto=https` không phải HTTP/2

Một client có thể dùng HTTPS trên H1, H2 hoặc H3. `proto=https` mô tả scheme theo lời khai proxy, **không** cho biết phiên bản HTTP trên hop client, không chứng minh upstream cũng được mã hóa. Muốn biết H1/H2/H3, phải quan sát ALPN/QUIC/HTTP protocol thực tế theo từng kết nối.

### 12.2. Hop-by-hop fields không được chuyển nguyên

~~~http
Connection: X-Debug-Hop, close
X-Debug-Hop: edge-7
~~~

Trong HTTP/1.1, intermediary phải xử lý `Connection` và loại những fields được nêu khi forward. Trong H2/H3, các connection-specific fields kiểu H1 bị cấm. Nếu một request H1 có `Transfer-Encoding: chunked`, gateway đổi sang H2/H3 phải **dechunk** và tạo DATA frames đúng, không giữ các chunk markers như application content.

### 12.3. Request smuggling tận dụng sự bất đồng parser

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Sender HTTP/1.1 không được tạo message mang đồng thời hai field framing trên. Nếu edge và origin khác cách xác định ranh giới request, có thể xảy ra **request smuggling**. Một parser đúng, validation nghiêm ngặt và protocol conversion nhất quán quan trọng không kém việc strip forwarded identity headers.

### 12.4. Proxy identity với HTTP/2 connection reuse

Trong H2/H3, nhiều requests có thể cùng dùng một kết nối. Không suy mọi request trên connection đều có cùng `:authority` hoặc cùng user. Gateway vẫn phải xác thực **target URI và principal cho mỗi request**; `421 Misdirected Request` có thể liên quan khi server không có quyền xử lý authority trên connection ấy.

## 13. Các mô hình tấn công do sai ranh giới tin cậy

### 13.1. Direct-to-backend bypass

~~~text
Đúng: Client → CDN (xác thực) → Gateway → Backend
Sai:  Client ─────────────────────────→ Backend
~~~

Nếu backend có cổng public nhưng lại tin `Forwarded` như thể mọi request đều qua gateway, attacker có thể tự đặt `X-Authenticated-User`/`X-Forwarded-For` để lách lớp kiểm tra ở edge.

Phòng vệ: chặn kết nối trực tiếp không được phép, yêu cầu identity gateway ở backend, không cho raw headers từ client bị coi là internal assertions.

### 13.2. Host header poisoning

Request giả:

~~~http
GET /password-reset HTTP/1.1
Host: api.example
Forwarded: proto=https;host=attacker.example

~~~

Nếu backend xây link token từ `Forwarded host` chưa được tin, attacker có thể làm link đi sang domain khác. Cần public-origin allowlist, URL builder an toàn và trusted metadata.

### 13.3. Sai HTTPS policy

Request công khai không bảo vệ có thể kèm:

~~~http
X-Forwarded-Proto: https
~~~

Nếu backend coi đây là bằng chứng client đã dùng TLS, nó có thể bỏ qua canonical HTTPS redirect hoặc security checks. Chỉ tin scheme quan sát ở trusted public listener, hoặc metadata được nguồn tin cậy truyền qua kênh được kiểm soát.

### 13.4. Role/tenant spoofing

~~~http
X-Authenticated-User: admin
X-Tenant-ID: internal
~~~

Nếu API authorization dựa trên các custom fields do client tự khai, attacker có thể vượt quyền. Gateway phải strip tên có thể spoof, xác thực principal thật, truyền assertion qua kết nối được bảo vệ và giới hạn quyền backend.

### 13.5. Split interpretation giữa các middleware

Ví dụ:

~~~http
Forwarded: proto=https;host=api.example
X-Forwarded-Proto: http
X-Forwarded-Host: admin.example
~~~

Nếu middleware tạo redirect dùng `Forwarded`, còn authentication/routing dùng X-header khác, cùng một request có thể được hiểu là **hai origin khác nhau**. Một hợp đồng duy nhất và validation mâu thuẫn giúp tránh kiểu split interpretation này.

### 13.6. SSRF qua endpoint nhận URL

Một API gateway/backend nhận input `url=https://public.example/resource` rồi fetch URL đó. Nếu origin trả `302 Location: http://127.0.0.1/admin`, việc follow mà không tái kiểm tra có thể gây **SSRF**. Phải kiểm tra scheme/host/port, resolved IP và đích kết nối thực trên **từng redirect hop**, không cho `Host` hay forwarded metadata tự ý thay đích đã duyệt.

### 13.7. Header overgrowth và log injection

Chuỗi Forwarded có thể được append qua nhiều hop hoặc client gửi payload dài. Nếu ứng dụng log nguyên raw field, attacker có thể làm phình logs, tăng chi phí lưu trữ hoặc đưa ký tự điều khiển vào hệ thống quan sát. Giới hạn kích thước, sanitize log, mask địa chỉ khi không cần và không ghi secrets.

## 14. Mã lỗi theo từng điểm kiểm soát

Một request bị chặn tại edge, gateway hay backend có thể sinh status khác nhau. Đọc status **cùng vị trí tạo ra nó** thay vì gán tất cả lỗi cho origin.

| Kết quả | Tình huống phù hợp thường gặp | Cần kiểm tra |
|---|---|---|
| `400 Bad Request` | Message/authority/header syntax malformed | Parser và validation tại hop nhận |
| `401 Unauthorized` | Resource cần authentication credentials hợp lệ | `WWW-Authenticate`, token/session và auth policy |
| `403 Forbidden` | Request bị từ chối bởi authorization/WAF/policy | Principal/scope, trusted source metadata |
| `407 Proxy Authentication Required` | Forward proxy yêu cầu credentials | `Proxy-Authenticate`, proxy config, không nhầm origin 401 |
| `421 Misdirected Request` | Connection/origin không phù hợp để xử lý target authority | H2 coalescing, `:authority`, TLS identity, virtual host |
| `429 Too Many Requests` | Quota/rate limit bị vượt | Key là principal hay trusted external peer IP? |
| `431 Request Header Fields Too Large` | Header section quá lớn | Forwarded chain, header limits, append policy |
| `502 Bad Gateway` | Gateway nhận upstream response không hợp lệ hoặc gặp lỗi gateway tương ứng | TLS/ALPN/framing/response upstream |
| `503 Service Unavailable` | Không có backend sẵn sàng, maintenance/overload | Pool health/discovery/capacity |
| `504 Gateway Timeout` | Gateway không nhận upstream response đúng hạn | Deadline/connect/read timeout và logs |

Không có quy tắc HTTP tổng quát nói “header spoofed → luôn 403”; edge có thể reject cú pháp bằng `400`, policy bằng `403` hoặc một response riêng phù hợp. Quan trọng là **thất bại phải không cấp thêm quyền**.

### 14.1. 502 không chứng minh TLS client bị lỗi

Nếu gateway không thể xác thực certificate của backend, nó có thể trả `502` cho client, trong khi browser–gateway TLS vẫn hợp lệ. Kiểm tra phase lỗi gateway→upstream thay vì tắt public TLS validation.

### 14.2. 504 không chứng minh POST chưa chạy

Nếu gateway gửi `POST /payments` rồi timeout, backend có thể đã commit nhưng response về muộn. Không mặc định retry POST; cần idempotency key, transaction query và retry budget. Forwarded headers không quyết định tính an toàn của việc thử lại.

### 14.3. 431 nên dẫn đến giới hạn hợp lý

Khi chain bị append dài, tăng giới hạn header size vô hạn **không phải giải pháp**. Xác định max hops, max bytes, edge stripping, log redaction và giới hạn nhận request để phòng DoS/overgrowth.

## 15. Java 11+: mô phỏng kiểm tra trusted boundary trong bộ nhớ

Ví dụ sau mô phỏng **hai việc khác nhau**: public edge tạo metadata từ thông tin đã quan sát, còn backend **chỉ chấp nhận** metadata sau khi xác thực upstream peer là gateway được phép. Một client có thể gửi `Forwarded` giả, nhưng giá trị đó không trở thành nguồn của `TrustedContext`.

Mã **không mở socket, không gọi HTTP request, không chạy TLS/mTLS và không viết file**. Tham số `observedPeerFromTransport`, `tlsAtPublicListener` và `verifiedPeerWorkload` giả lập thông tin mà tầng transport/security cung cấp, **không phải dữ liệu lấy từ header**. `TrustedContext` chỉ là mô hình nội bộ; trong hệ thống thật phải có transport identity, network policy và bảo đảm message không bị bên không được phép sửa.

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class TrustedProxyBoundaryDemo {
    private static final Set<String> ALLOWED_PUBLIC_HOSTS =
        Set.of("api.example", "docs.example");
    private static final String GATEWAY_IDENTITY = "svc:gateway-prod";

    static final class TrustedContext {
        final String observedExternalPeer;
        final String publicScheme;
        final String publicHost;

        TrustedContext(String peer, String scheme, String host) {
            this.observedExternalPeer = peer;
            this.publicScheme = scheme;
            this.publicHost = host;
        }
    }

    static final class SanitizedForUpstream {
        final TrustedContext context;
        final Map<String, List<String>> forwardingHeaders;

        SanitizedForUpstream(TrustedContext context,
                             Map<String, List<String>> headers) {
            this.context = context;
            this.forwardingHeaders = headers;
        }
    }

    // Edge không dùng những header client tự khai để xác định peer/scheme.
    // observedPeerFromTransport và tlsAtPublicListener là minh họa
    // cho BẰNG CHỨNG từ kết nối thực, không phải HTTP request fields.
    static SanitizedForUpstream normalizeAtPublicEdge(
        String observedPeerFromTransport,
        boolean tlsAtPublicListener,
        String validatedPublicHost,
        HttpHeaders untrustedIncomingHeaders
    ) {
        String host = validatedPublicHost.toLowerCase(Locale.ROOT);
        if (!ALLOWED_PUBLIC_HOSTS.contains(host)) {
            throw new SecurityException("Public host not allowed");
        }
        if (!tlsAtPublicListener) {
            throw new SecurityException("HTTPS required");
        }

        // Đây là IP literal ví dụ đã được quan sát và validate
        // bởi tầng transport; không lấy từ X-Forwarded-For.
        if (!"198.51.100.77".equals(observedPeerFromTransport)) {
            throw new IllegalArgumentException(
                "Unexpected demo peer");
        }

        TrustedContext context = new TrustedContext(
            observedPeerFromTransport, "https", host);

        // SẢN XUẤT metadata mới, không append vào input chưa tin.
        String field = "for=" + context.observedExternalPeer
            + ";proto=" + context.publicScheme
            + ";host=" + context.publicHost;

        Map<String, List<String>> sanitized = Map.of(
            "Forwarded", List.of(field)
        );
        // untrustedIncomingHeaders chỉ là input cho minh họa:
        // edge thật phải lọc những field không được phép từ request.
        return new SanitizedForUpstream(context, sanitized);
    }

    // Backend phải xác thực peer KẾT NỐI trước khi tin context.
    // verifiedPeerWorkload mô phỏng danh tính đã xác minh từ mTLS,
    // không được lấy từ X-Authenticated-User/Forwarded header.
    static TrustedContext acceptAtBackend(
        String verifiedPeerWorkload,
        SanitizedForUpstream received
    ) {
        if (!GATEWAY_IDENTITY.equals(verifiedPeerWorkload)) {
            throw new SecurityException("Untrusted upstream peer");
        }
        return received.context;
    }

    public static void main(String[] args) {
        HttpHeaders attackerHeaders = HttpHeaders.of(
            Map.of(
                "Forwarded", List.of(
                    "for=127.0.0.1;proto=http;host=admin.example"),
                "X-Forwarded-For", List.of("127.0.0.1"),
                "X-Forwarded-Proto", List.of("http"),
                "X-Forwarded-Host", List.of("admin.example")
            ),
            (name, value) -> true
        );

        SanitizedForUpstream fromEdge = normalizeAtPublicEdge(
            "198.51.100.77",   // remote peer quan sát được
            true,              // kết nối client tới edge dùng TLS
            "api.example",     // public authority đã qua allowlist
            attackerHeaders
        );

        TrustedContext backendView = acceptAtBackend(
            "svc:gateway-prod", // peer identity giả lập đã xác thực
            fromEdge
        );

        System.out.println(backendView.observedExternalPeer);
        // 198.51.100.77, không phải 127.0.0.1 do client tự ghi
        System.out.println(backendView.publicScheme);
        // https, không phải http do client tự ghi
        System.out.println(backendView.publicHost);
        // api.example, không phải admin.example
        System.out.println(fromEdge.forwardingHeaders.get("Forwarded"));
        // [for=198.51.100.77;proto=https;host=api.example]

        try {
            acceptAtBackend("svc:unknown", fromEdge);
            throw new AssertionError("Bypass should fail");
        } catch (SecurityException expected) {
            System.out.println("Rejected untrusted upstream peer");
        }

        // Header giả tồn tại ở input nhưng KHÔNG điều khiển context.
        System.out.println(
            attackerHeaders.firstValue("x-forwarded-for").orElse(""));
        // 127.0.0.1 - giá trị không được tin
    }
}
~~~

### 15.1. Ba điểm cần đọc thật kỹ

1. **Tầng kết nối tạo evidence.** Trong demo, các tham số `observedPeerFromTransport`, `tlsAtPublicListener`, `verifiedPeerWorkload` là những *đầu vào đã được giả định xác minh*. Nếu một server thật lấy chúng từ HTTP fields do client cung cấp, toàn bộ cơ chế trở nên vô nghĩa.
2. **Edge thay metadata, không nối tiếp thông tin giả.** Bộ `forwardingHeaders` mới chỉ có một giá trị `Forwarded` được dựng từ context đã kiểm tra; các `X-Forwarded-*` attacker đưa vào không được copy qua.
3. **Backend kiểm chứng trước khi tin.** `acceptAtBackend` từ chối một upstream identity lạ ngay cả khi metadata trong object trông hợp lệ.

### 15.2. Vì sao đây chưa phải middleware production?

- Nó không xác thực TLS/mTLS thật, không lấy socket peer từ listener và không tạo các kết nối giữa edge/gateway/backend.
- Nó dùng một peer IPv4 literal cố định để tránh phải dạy parser IP trong cùng ví dụ; **không** dùng hard-coded IP này làm allowlist thực tế.
- Nó không phải parser RFC 7239 hoàn chỉnh, không xử lý IPv6, quoted-string, obfuscated identifiers hay nhiều elements.
- Nó không định tuyến HTTP request, không parse request-target, duplicate `Host`, H2/H3 pseudo-headers hay framing.
- Nó không xác thực user, không kiểm tra tenant/role, không mã hóa hoặc ký `TrustedContext`.
- Nó không có service discovery, rotation/expiry của proxy identities, retry, timeout, cache, CORS hay WebSocket streaming.
- Nó không làm an toàn nếu network có thể bị bypass hoặc một proxy đáng tin đã bị chiếm quyền.

Trong sản phẩm thật, hãy dùng HTTP server/proxy framework có hỗ trợ **trusted proxy configuration** và các cơ chế xác thực kết nối; cấu hình allowlist, stripping và validation đồng bộ trên toàn request pipeline.

### 15.3. Một thay đổi nhỏ có thể làm hỏng toàn bộ thiết kế

Nếu thay:

~~~java
String peer = observedPeerFromTransport;
~~~

bằng:

~~~java
String peer = untrustedIncomingHeaders
    .firstValue("X-Forwarded-For")
    .orElse("unknown");
~~~

thì `peer` có thể bằng `127.0.0.1` do attacker tự gửi. Đó là ví dụ **trộn chứng cứ transport với lời khai HTTP**. Sai lầm này có thể không bị phát hiện trong kiểm thử thông thường vì request hợp pháp cũng có header `X-Forwarded-For`.

## 16. Test matrix: kiểm tra nhiều đường ingress và dữ liệu mâu thuẫn

Không chỉ test một request hợp lệ qua CDN; một trust policy cần **negative tests**.

| Kịch bản | Input/hạ tầng | Kỳ vọng |
|---|---|---|
| Request sạch qua CDN | Edge quan sát peer, tạo `Forwarded` hợp lệ | Backend dùng context đã xác thực |
| Client giả localhost | `X-Forwarded-For: 127.0.0.1` từ Internet | Không được nâng quyền hay đổi observed peer |
| Client giả HTTPS | `X-Forwarded-Proto: https` nhưng public listener không có TLS | Không vượt HTTPS policy |
| Client giả host | `Forwarded: host=admin.example` | Không chọn tenant/admin dựa trên field giả |
| Đường bypass CDN | Client đi trực tiếp tới gateway | Reject hoặc xử lý như ingress riêng có kiểm chứng |
| Đường bypass gateway | Client kết nối trực tiếp tới backend | Không tin identity/forwarded metadata |
| Peer proxy không được phép | mTLS identity lạ | Từ chối trước khi dùng context |
| Hai nguồn mâu thuẫn | `Forwarded proto=https`, XFP `http` | Theo chính sách chọn nguồn chuẩn hóa hoặc reject |
| Duplicate forwarded proto/host | Nhiều giá trị cạnh tranh | Không chọn tùy ý dựa trên parser khác nhau |
| Header cực dài | Hàng trăm elements/hops | Reject theo giới hạn, không gây log/CPU DoS |
| IPv6 hợp lệ | `for="[2001:db8::5]:51515"` | Parse đúng hoặc không dùng làm IP nếu unsupported |
| `for=unknown` | Không có địa chỉ cụ thể | Giữ unknown, không bịa IP |
| NAT/corporate proxy | Nhiều user chung source IP | Không dùng IP như user ID |
| HTTP/2/H3 | Field names lowercase, multiplexed streams | Kiểm tra theo từng request, không theo connection-only principal |
| Cache hit CDN | Không có upstream request | Không kết luận backend bị mất request |
| Redirect loop HTTPS | Backend thấy HTTP upstream | Kiểm tra trusted public scheme/base URL |
| Cookie sai Domain | Backend trả domain nội bộ | Không gửi cookie không phù hợp public host |
| Token auth hợp lệ, forwarded IP sai | `Authorization` hợp lệ nhưng XFF spoofed | User auth vẫn xét token; IP policy không dùng dữ liệu giả |
| POST upstream timeout | Gateway trả `504` | Không retry vô điều kiện nếu không idempotent |
| Request framing mâu thuẫn | H1 `Content-Length` và `Transfer-Encoding` cùng có | Parser reject/xử lý theo RFC, không bị header khác che lỗi |

### 16.1. Quan sát có cấu trúc và log an toàn

Một log hữu ích:

~~~text
request_id=example-42
trusted_ingress=edge-prod
socket_peer=203.0.113.20
observed_external_peer=198.51.100.77
public_origin=https://api.example
route=orders-api
upstream_status=200
response_status=200
~~~

Đây là **dữ liệu minh họa**, không phải mẫu log buộc hệ thống phải lưu IP gốc. Tùy yêu cầu bảo vệ dữ liệu, có thể hash/mask IP, rút ngắn retention hoặc không lưu. Không ghi nguyên bearer token, `Cookie`, `Proxy-Authorization`, mật khẩu, certificate private key hoặc query chứa secret.

Nên phân biệt **input raw forwarded value** với **trusted normalized context** trong telemetry; nếu có log raw headers để debug, phải giới hạn quyền và sanitize để tránh header/log injection.

## 17. Bài tập tình huống có lời giải

### Bài A — Header hợp lệ có được tin không?

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

**Hỏi:** Chỉ cần parse RFC 7239 thành công đã đủ để gọi đây là metadata đáng tin?

**Lời giải:** Chưa. Phải biết socket peer gửi request, nguồn metadata có được xác thực, edge đã strip/normalize và nội dung có khớp public-origin policy không. Syntax validation và trust validation là hai bước.

### Bài B — Backend thật sự thấy ai?

Backend nhận socket peer `203.0.113.20`, còn `Forwarded: for=198.51.100.77`.

**Hỏi:** IP nào là peer của **kết nối backend**?

**Lời giải:** `203.0.113.20`. `198.51.100.77` là giá trị node trước proxy **theo lời khai**. Backend chỉ dùng nó làm observed external peer khi chain đã được kiểm chứng.

### Bài C — Client tự nhận loopback

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Hỏi:** Endpoint admin nên cho qua không?

**Lời giải:** Không. Header không xác thực IP socket và không là credential. Authorization phải dựa trên principal/quyền được xác minh; proxy metadata chỉ được sử dụng trong phạm vi trust boundary.

### Bài D — Peer của backend không đáng tin

Request tới backend có header trông như do gateway tạo nhưng kết nối không đến từ gateway được phép.

**Lời giải:** Phải từ chối hoặc không tin metadata. Không để header tự khai thay bằng chứng của peer trực tiếp.

### Bài E — Bypass CDN

Đường bình thường: client→CDN→gateway→backend. Một request khác đi trực tiếp client→gateway nhưng gateway vẫn mặc định tin hai hop.

**Lời giải:** Chính sách hop-count bị đặt trên topology không nhất quán. Cần chặn bypass hoặc phân loại/validate từng ingress và strip metadata theo boundary của nó.

### Bài F — XFF đầu danh sách

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

**Hỏi:** Có thể xác định 127.0.0.1 là user chỉ vì nó nằm đầu danh sách?

**Lời giải:** Không. Client có thể chèn tiền tố giả. Cần biết edge có reset/append và xác thực chuỗi từ peer gần nhất.

### Bài G — Duyệt từ phải sang trái

Backend peer `203.0.113.20`; XFF `198.51.100.77, 192.0.2.10`. Peer và `192.0.2.10` đều thuộc trusted proxies đã xác minh, edge đã xóa dữ liệu client trước khi thêm.

**Lời giải:** `198.51.100.77` là peer đầu tiên ngoài vùng trusted proxies trong mô hình này. Không mặc định đó là IP của thiết bị user, vì có thể tồn tại NAT/VPN ngoài vùng.

### Bài H — `for=unknown`

~~~http
Forwarded: for=unknown;proto=https
~~~

**Hỏi:** Có thể thay `unknown` bằng `0.0.0.0` để dùng làm IP của user?

**Lời giải:** Không. `unknown` biểu thị không có node address cụ thể trong field. Cần giữ unknown hoặc fallback an toàn, không tạo địa chỉ hư cấu.

### Bài I — IPv6 + port

~~~http
Forwarded: for="[2001:db8::5]:51515";proto=https
~~~

**Hỏi:** Parser dùng `split(":")` là đủ?

**Lời giải:** Không. IPv6 chứa nhiều dấu `:`, lại có quoted-string; phải parse đúng RFC 7239/IP literal và giới hạn độ dài.

### Bài J — `proto=https`

Trusted CDN gửi `Forwarded: proto=https` tới gateway; gateway dùng HTTP/1.1 cleartext tới backend.

**Lời giải:** Không mâu thuẫn. `proto` có thể nói về public scheme trước CDN; nó **không** có nghĩa hop gateway→backend cũng dùng TLS.

### Bài K — Giả scheme

Client gửi `X-Forwarded-Proto: https` qua một public HTTP listener không có TLS.

**Lời giải:** Không được dùng field ấy làm bằng chứng kết nối đã được bảo vệ. Scheme được xác định từ trusted listener/edge; nếu policy bắt buộc HTTPS thì từ chối/chuyển hướng theo cấu hình hợp lệ.

### Bài L — Host poisoning

~~~http
Host: api.example
X-Forwarded-Host: attacker.example
~~~

Backend tạo reset-link từ X-header.

**Lời giải:** Đây là lỗi trust boundary. Dùng public base URL/host allowlist, xóa X-header untrusted tại ingress và không để dữ liệu attacker điều khiển đường dẫn token.

### Bài M — TLS/mTLS và user identity

Gateway kết nối backend bằng mTLS, backend biết peer là `gateway-prod`.

**Hỏi:** Như vậy backend đã biết user nào gọi order 42 chưa?

**Lời giải:** Chưa. mTLS xác thực gateway trên hop đó; user principal cần token/session hoặc assertion đã được gateway xác thực và truyền an toàn.

### Bài N — Tin mọi IP private

Backend tin mọi nguồn trong `10.0.0.0/8` và dùng `X-Authenticated-User` cho authorization.

**Lời giải:** Có nguy cơ cao nếu mạng chứa service/tenant không được phép hoặc máy bị xâm nhập. Thu hẹp ingress, xác thực workload peer, strip fields và kiểm tra quyền theo resource.

### Bài O — Hai header mâu thuẫn

~~~http
Forwarded: proto=https;host=api.example
X-Forwarded-Proto: http
X-Forwarded-Host: admin.example
~~~

**Lời giải:** Không có một quy tắc HTTP chung cho mọi stack rằng field nào luôn thắng. Thiết lập nguồn chuẩn hóa duy nhất và reject mâu thuẫn theo policy; không cho middleware chọn các nguồn khác nhau.

### Bài P — Cookie Secure ở backend

Browser dùng HTTPS tới edge, backend chỉ thấy HTTP upstream.

**Lời giải:** Backend vẫn có thể phát cookie `Secure` cho public HTTPS origin. Nó cần public scheme đáng tin, không được bỏ Secure chỉ vì hop cuối không có TLS.

### Bài Q — HSTS trên edge

Response public chứa `Strict-Transport-Security` nhưng gateway gọi backend qua HTTP.

**Lời giải:** HSTS chi phối user agent/public origin, **không mã hóa chặng upstream**. Cần TLS/mTLS riêng nếu chính sách yêu cầu hop nội bộ được bảo vệ.

### Bài R — CORS và forwarded host

~~~http
Host: api.example
Origin: https://app.example
Forwarded: host=api.example
~~~

**Hỏi:** CORS nên kiểm tra gì?

**Lời giải:** `Origin: https://app.example` theo chính sách CORS, không dùng `Forwarded host` thay cho Origin. CORS không là cơ chế xác thực user.

### Bài S — Shared cache nhiều tenant

CDN cache `/profile` nhưng quên phân biệt `tenant-a.example` và `tenant-b.example`.

**Lời giải:** Có thể trộn response giữa hai authority. Cache key/reuse policy phải xét target URI và auth/`Vary` phù hợp; `Forwarded host` giả mạo không phải biện pháp cách ly.

### Bài T — H2 không chấp nhận Connection

Một gateway copy `Connection: keep-alive` và `Transfer-Encoding: chunked` vào H2 field block.

**Lời giải:** Sai protocol. Phải loại các connection-specific fields kiểu H1 và chuyển framing đúng; `Forwarded` là field khác, có thể tồn tại nếu hợp lệ và được phép.

### Bài U — Rate limit bị né

API giới hạn theo `X-Forwarded-For` đầu tiên; attacker thay giá trị này sau mỗi request.

**Lời giải:** Policy không tin cậy. Dùng observed peer đã xác minh tại edge, user/API key/tenant khi có, và rate-limit buckets theo hợp đồng phù hợp.

### Bài V — 431 do chuỗi proxy

Request mang rất nhiều `Forwarded` elements khiến gateway trả `431`.

**Lời giải:** Giới hạn byte/số hop, reset dữ liệu client không tin tại edge và tránh append vô hạn; không chỉ tăng max header size không giới hạn.

### Bài W — 504 sau POST

Gateway trả `504` khi đã chuyển `POST /payments` tới backend.

**Lời giải:** Không mặc định POST lại; backend có thể đã commit. Cần idempotency key, deadline, tra cứu giao dịch và kiểm soát retry.

### Bài X — Điều kiện tin cậy tối thiểu

**Hỏi:** Backend cần điều gì trước khi dùng `Forwarded: for=...;proto=...;host=...` để ra quyết định?

**Lời giải:** Xác thực peer trực tiếp; biết trusted ingress đã quan sát, strip/normalize/emit ra sao; kiểm tra syntax và public-origin policy; dùng metadata đúng mục đích, không thay authentication/authorization.

## 18. Checklist triển khai và quy trình xử lý sự cố

### 18.1. Checklist ranh giới tin cậy

1. **Vẽ từng hop** client→CDN→gateway→backend, chỉ rõ hop nào có TLS, H1/H2/H3 và ai kết thúc kết nối.
2. **Liệt kê mọi đường ingress**, kể cả bypass CDN, traffic internal, health check và service mesh route.
3. **Xác thực peer thực sự** trước khi dùng Forwarded metadata; không dựa vào danh tính proxy tự khai trong header.
4. **Dùng network policy/mTLS/workload identity** để chỉ proxy được phép vào backend.
5. **Xóa inbound spoofable fields** ở public edge: `Forwarded`, các X-header và custom identity assertions.
6. **Chọn một hợp đồng** Forwarded chuẩn hoặc X-header do proxy cụ thể chuẩn hóa, không trộn nguồn mâu thuẫn.
7. **Parse có giới hạn**: quoted-string, IPv6, unknown, số phần tử, tổng byte, duplicate fields.
8. **Xác định public origin** từ HTTPS listener và target URI hợp lệ; không từ X-header untrusted.
9. **Tách client IP khỏi user identity**, và tách public host khỏi upstream host.
10. **Không dùng IP để cấp quyền admin**; kiểm tra session/token, scope, tenant và tài nguyên.
11. **Tránh thông tin nội bộ bị lộ** qua `Location`, `Set-Cookie`, logs/traces và lỗi.
12. **Thiết kế cache/CORS nhất quán** với target URI, `Origin`, `Vary`, `Authorization` và private responses.
13. **Kiểm tra protocol conversion** H1↔H2/H3, connection-specific fields, framing và body.
14. **Giới hạn retry/timeout**, không vô điều kiện replay request gây tác dụng phụ.
15. **Ghi telemetry tối thiểu cần thiết**, che secrets và áp dụng chính sách lưu giữ IP/tracing.

### 18.2. Quy trình debug từ bằng chứng mạnh tới metadata yếu

~~~text
1. Kết nối thực ở hop cuối:
   socket peer / mTLS identity / network policy
         ↓
2. Hop trước được xác thực:
   trusted ingress identity, route, TLS/listener state
         ↓
3. Thông tin do proxy cung cấp:
   Forwarded / X-Forwarded-* / Via
         ↓
4. Quy tắc chuẩn hóa:
   parse, strip/append, allowed host/proto, chain verification
         ↓
5. Kết quả nghiệp vụ:
   auth, rate limit, Location, Cookie, cache/CORS, status
~~~

Nếu không biết **ai tạo metadata**, đừng bắt đầu bằng việc điều chỉnh `X-Forwarded-For`. Trước hết hãy xác định peer và ingress; sau đó mới xét parser/chain và policy đã áp dụng.

### 18.3. Một bảng log minh họa

| Thành phần | Peer quan sát | Public scheme/host được xác minh | Hành động |
|---|---|---|---|
| CDN edge | `198.51.100.77` | `https://api.example` | Strip inbound forwarded headers, tạo trusted metadata |
| Gateway | `192.0.2.10` | Nhận context từ CDN được xác thực | Kiểm tra peer, append theo contract, chọn upstream |
| Backend | `203.0.113.20` | Nhận context từ gateway được xác thực | Dùng thông tin hợp lệ cho logs/URL policy; auth user riêng |

Đây là ví dụ có địa chỉ tài liệu. Đừng biến địa chỉ log hoặc Forwarded thành user ID, và không suy **đường đi thật** chỉ từ một giá trị field cuối.

**Kết luận:** Khi HTTP request đi qua proxy, mỗi hop tạo một ranh giới giữa **thông tin trực tiếp quan sát/xác thực** và **thông tin do bên khác khai báo**. Chỉ dựa vào tên `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` hay `X-Authenticated-User` không tạo ra tin cậy. Hệ thống an toàn cần **ingress đã xác thực, header sanitization, context normalization, nguồn sự thật nhất quán và authorization độc lập** — sau đó mới dùng metadata để debug, định tuyến, tạo URL, cache hoặc giới hạn lưu lượng.

## 19. Tài liệu quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): intermediaries, request target, HTTP fields, routing, message forwarding, status và authentication.
- [RFC 9110 — mục 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): trách nhiệm chuyển tiếp của HTTP intermediary, `Connection` và `Via`.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): cú pháp `for`/`by`/`host`/`proto`, danh sách elements, quoted-string và các cân nhắc bảo mật/riêng tư.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `Host`, request-target, framing và an toàn khi có `Transfer-Encoding`/`Content-Length`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, multiplexing, connection-specific fields và `421`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP trên QUIC và việc chuyển tiếp giữa HTTP versions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared cache, `Vary`, `Cache-Control` và điều kiện tái sử dụng response.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): scheme, authority, path, query và rules khi dựng URL.
- [RFC 6648 — Deprecating the X- Prefix](https://www.rfc-editor.org/rfc/rfc6648.html): lý do tránh đặt tên protocol element mới với `X-`.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, peer authentication và bảo vệ kết nối.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Set-Cookie` và phạm vi Domain/Path/Secure.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): cơ chế HSTS của user agent trên public HTTPS origin.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC streams/connections để hiểu HTTP/3.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` phục vụ tracing, **không phải một cơ chế authentication**.


