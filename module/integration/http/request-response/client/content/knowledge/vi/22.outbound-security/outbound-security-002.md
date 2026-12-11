# Giới hạn scheme, host, port và đường dẫn được phép gọi

Một ứng dụng Orders có nhiệm vụ gọi `https://inventory.example/api/stocks/SKU-42` để lấy tồn kho. Nếu một tham số do người dùng cung cấp có thể biến URL đích thành `http://127.0.0.1:8080/admin`, một địa chỉ IP nội bộ hoặc một dịch vụ metadata của hạ tầng đám mây, HTTP client có thể trở thành **công cụ gửi request thay mặt kẻ tấn công**. Rủi ro này thuộc nhóm *Server-Side Request Forgery* (SSRF), nhưng phạm vi của bài còn rộng hơn: không để **credential, payload, headers hoặc thao tác ghi** đi đến bất kỳ scheme, host, port và đường dẫn nào nằm ngoài chính sách tích hợp.

Bài thuộc chương **Bảo mật đầu ra** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI/header/method/response đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Chủ đề trực tiếp là **“Giới hạn scheme, host, port và đường dẫn được phép gọi”**. Nội dung minh họa Java JDK `HttpClient`, Spring `RestClient` và `WebClient`, nhưng nguyên tắc cũng áp dụng cho OkHttp, Apache HttpClient 5, OpenFeign, proxy và service mesh.

> **Nguyên tắc:** Không nhận một URL tùy ý rồi “lọc chuỗi” trước khi gọi. Hãy chọn **dependency và operation được phép** bằng dữ liệu có cấu trúc, xây URI từ các thành phần tin cậy, kiểm tra kết quả trước khi gửi, từ chối redirects không được phê duyệt và đặt một lớp **egress policy tại thời điểm kết nối** để chống DNS rebinding/chuyển hướng ngoài ý muốn.

Các hostname `*.example`, địa chỉ `192.0.2.10` và dữ liệu định danh trong bài chỉ dùng để minh họa, không phải endpoint thật. Danh sách địa chỉ IP đặc biệt phục vụ thử nghiệm phòng vệ; tuyệt đối không gửi các URL đó tới hệ thống không thuộc quyền kiểm soát.

## 1. Bài toán gốc: một lời gọi hợp lệ có thể biến thành SSRF ra sao?

Orders được phép gọi Inventory để lấy tồn kho theo SKU:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <inventory-access-token>
~~~

Một thiết kế nguy hiểm có thể cho người dùng truyền trực tiếp `targetUrl`:

~~~java
// KHÔNG dùng cho ứng dụng có dữ liệu đầu vào không đáng tin.
String targetUrl = requestFromUser.targetUrl();
HttpRequest outbound = HttpRequest.newBuilder()
        .uri(URI.create(targetUrl))
        .header("Authorization", "Bearer " + inventoryAccessToken)
        .GET()
        .build();
HttpResponse<String> response = httpClient.send(
        outbound, HttpResponse.BodyHandlers.ofString());
~~~

Người dùng có thể chọn URL khác, chẳng hạn:

~~~text
https://inventory.example/api/stocks/SKU-42   -> request mong muốn
http://127.0.0.1:8080/admin                   -> sai scheme/host/port/path
http://169.254.169.254/                       -> vùng metadata link-local trong nhiều môi trường
https://inventory.example.evil.example/       -> host khác dù có prefix giống
https://inventory.example@unknown.example/    -> host thực là unknown.example
https://inventory.example:8443/               -> port khác
https://inventory.example/admin               -> đúng origin nhưng sai path
~~~

Chỉ cần một trong các requests tới được nội bộ, attacker có thể cố đọc nội dung không được cấp quyền, thăm dò cổng hoặc ép máy chủ thực hiện hành động khác. Nếu client tự gắn `Authorization`, bí mật của Inventory còn có thể bị chuyển tới host ngoài scope. Không bao giờ “sửa SSRF” chỉ bằng việc bỏ Authorization, vì chính khả năng kết nối đến địa chỉ sai đã là rủi ro.

### 1.1. Luồng tin cậy cần phân định

~~~mermaid
flowchart LR
    U["User / inbound request\nSKU, operation ID"] --> A["Orders service"]
    C["Outbound policy\noperation → scheme/host/port/path"] --> A
    A --> V{"Validate endpoint\nvà tham số"}
    V -->|Chặn| X["Fail closed\nkhông thực hiện I/O"]
    V -->|Cho phép| H["HTTP client\nredirects disabled"]
    H --> E{"Egress policy\nDNS/IP/network/proxy"}
    E -->|Chặn| X
    E -->|Cho phép| I["Inventory API\nTLS verified"]
~~~

**Các vùng kiểm soát bổ trợ nhau:**

1. **Business layer:** người dùng chỉ chọn SKU/order ID hoặc thao tác được hỗ trợ, không chọn URL tùy ý.
2. **URI policy:** cho phép chính xác scheme, hostname, port, path pattern, method và query parameters.
3. **HTTP transport:** redirects, proxy, DNS và connection pooling không được làm mất ranh giới đã kiểm tra.
4. **Network/egress:** firewall hoặc egress proxy thực thi chính sách đích tại thời điểm kết nối, kể cả khi DNS bị thay đổi.
5. **TLS/authorization:** xác minh máy chủ, chỉ đưa đúng credentials tới dependency đã được cấp quyền.

Đây là cách tiếp cận *defense in depth* mà [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) khuyến nghị: allowlist ứng dụng, hạn chế redirection, kiểm soát DNS/IP và chặn kết nối ngoài vùng cho phép.

## 2. URI không phải một chuỗi URL phẳng

Theo [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986), URI có các thành phần:

~~~text
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]

https://inventory.example:443/api/stocks/SKU-42?warehouse=HCM#debug
^^^^^   ^^^^^^^^^^^^^^^^^ ^^^ ^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^ ^^^^^
scheme         host       port        path           query    fragment
~~~

*Authority* chứa tùy chọn `userinfo@`, `host` và `:port`. Với HTTP:

- **Scheme** quyết định giao thức và yêu cầu transport: `https` khác `http`.
- **Host** xác định tên miền/IP đích để tra route/DNS và xác minh TLS identity.
- **Port** xác định dịch vụ mạng: `:443` khác `:8443` theo chính sách truy cập.
- **Path** xác định tài nguyên/thao tác tại đúng host: `/api/stocks/SKU-42` khác `/admin`.
- **Query** có thể thay đổi cách xử lý nghiệp vụ và phải kiểm soát khóa/giá trị.
- **Fragment** thường không được truyền trong HTTP request-target, nhưng URL đầu vào vẫn nên từ chối nếu API không cần để tránh khác biệt giữa các parser.
- **Userinfo** không phải chỗ lưu password trong hệ thống tích hợp; nên cấm.

### 2.1. Host, origin và endpoint khác nhau

| Khái niệm | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Host | `inventory.example` | DNS name nào được phép? |
| Origin | `https://inventory.example:443` | Có đúng scheme + host + effective port? |
| Route | `GET /api/stocks/{sku}` | Có đúng operation/path/method? |
| Endpoint policy | Origin + routes + query/header/auth requirements | Client được phép làm những gì? |

Một client có thể có quyền gọi `GET /api/stocks/{sku}` nhưng **không có quyền** gọi `POST /api/stocks/reset` hoặc `GET /internal/config` dù cùng hostname/443. Vì vậy “chỉ allowlist host” là chưa đủ cho **giới hạn đường dẫn được phép gọi**.

### 2.2. Đừng kiểm host bằng so chuỗi con

~~~java
// SAI: string prefix không phân tích authority.
if (url.startsWith("https://inventory.example")) {
    send(url);
}
~~~

Những ví dụ sau chứng minh prefix là sai:

~~~text
https://inventory.example.evil.example/api/stocks/SKU-42
https://inventory.example@unknown.example/admin
https://inventory.example:9443/internal
https://inventory.example/api/stocks/../admin
~~~

Giải pháp là parse URI bằng parser chuẩn, tách thành phần, chuẩn hóa theo quy tắc rõ ràng, so **exact scheme/host/effective port** rồi kiểm **đúng route**. Không dùng regex một dòng cho toàn bộ URL như thể nó tự xử lý được Unicode, percent-encoding, IPv6 và parser differences.

## 3. Thiết kế policy trước khi viết code

Với bài toán Orders, có thể thiết kế bảng quyền **theo operation**:

| Operation | Method | Scheme | Host | Port | Path được phép | Query |
| --- | --- | --- | --- | ---: | --- | --- |
| Đọc stock | `GET` | `https` | `inventory.example` | 443 | `/api/stocks/{sku}` | Không |
| Giữ hàng | `POST` | `https` | `inventory.example` | 443 | `/api/reservations` | Không |
| Đọc giá | `GET` | `https` | `pricing.example` | 443 | `/api/prices/{sku}` | `currency` enum |
| Lấy shipping quote | `POST` | `https` | `shipping.example` | 443 | `/api/quotes` | Không |
| Admin reset | Bất kỳ | — | — | — | **Không được phép từ Orders** | — |

Chỉ **các operation đã đăng ký** mới có thể mở outbound call. Cách tổ chức này mạnh hơn một allowlist hosts `{"inventory.example","pricing.example",...}` vì còn ràng buộc cả method, path và việc gắn credentials.

### 3.1. Cấp quyền theo dependency, không theo “một client gọi được mọi URL”

~~~text
InventoryGateway
    base origin: https://inventory.example:443
    allowed operations:
       GET /api/stocks/{sku}
       POST /api/reservations
    auth: inventory service account / mTLS identity
    TLS: inventory trust policy
    redirects: disabled

PricingGateway
    base origin: https://pricing.example:443
    allowed operations:
       GET /api/prices/{sku}?currency=...
    auth: pricing credential
    TLS: pricing trust policy
    redirects: disabled
~~~

Không cấu hình một `RestClient` dùng chung `defaultHeader(Authorization, inventoryToken)` rồi cho caller truyền `URI` tuyệt đối bất kỳ. Một lần đổi host có thể gửi token Inventory sang Pricing hoặc host do người dùng kiểm soát.

### 3.2. Fail closed khi không có mapping

Ví dụ client gọi `gateway.execute("DELETE_ALL_STOCK", input)`:

- Không thấy operation này trong allowlist ⇒ **từ chối**, không tự “thử gọi” đường dẫn gần giống.
- Không có policy cho một environment/tenant ⇒ **không fallback** sang host mặc định tùy tiện.
- Config hostname trống hoặc DNS không thể xác minh ⇒ **không** gọi `localhost` hay `http://` thay thế.
- Transport không thể chứng minh đích connect hợp lệ ⇒ từ chối theo risk policy.

Khi policy thay đổi, phải có review, audit, deployment, rollback và test. Allowlist là **một phần của access control**, không phải chỉ là danh sách “những host hiện đang sống”.

## 4. Scheme: chỉ HTTPS trong trường hợp tích hợp thông thường

Đối với HTTP client truyền dữ liệu nghiệp vụ và credentials qua mạng, policy bảo thủ là chỉ chấp nhận `https`:

| Scheme | Xử lý mặc định | Lý do |
| --- | --- | --- |
| `https://` | Có thể xét tiếp | Cần kiểm tra hostname, CA, port, route, redirects |
| `http://` | Chặn | Dữ liệu/header không được TLS bảo vệ |
| `file://` | Chặn | Không phải outbound HTTP, có nguy cơ đọc file |
| `gopher://`, `ftp://`, `dict://` | Chặn | Không thuộc API HTTP đã phê duyệt |
| `data:`, `jar:` | Chặn | Không phải API remote đã đăng ký |
| Scheme trống/URL tương đối | Chặn khi nhận raw URL ngoài policy | Có thể bị resolve vào base khác ngoài ý muốn |
| `ws://`/`wss://` | Chặn trong HTTP API gateway này nếu không có nghiệp vụ WebSocket riêng | Khác protocol/điểm kiểm soát |

Việc một client library **không hỗ trợ** `file:` hoặc `gopher:` không nên được xem là chính sách bảo mật đầy đủ. Hệ thống có thể đổi HTTP engine, dùng download library hoặc proxy khác; kiểm soát scheme ngay trong business policy vẫn có ích.

### 4.1. HTTPS không thay host/path allowlist

Một kẻ tấn công có thể kiểm soát một site **HTTPS hợp lệ** với certificate được public CA ký. Vì vậy `https://unknown.example/collect` vẫn là **đích không được phép**, dù handshake thành công. TLS cho biết đang kết nối với đúng **unknown.example**, không chứng minh unknown.example được phép nhận token của Inventory.

### 4.2. Không cho downgrade sau redirect

~~~http
HTTP/1.1 302 Found
Location: http://inventory.example/admin
~~~

Nếu client follow redirect mà không revalidate, request kế tiếp có thể dùng HTTP rõ hoặc chuyển tới route khác. Chính sách cơ bản cho client tích hợp nội bộ: **tắt tự động redirect**; các redirects ngoài dự kiến trở thành lỗi vận hành để điều tra. Nếu có workflow cần redirect (ví dụ download qua object storage), phải thiết kế flow riêng với allowed destinations, token scope, hop count và kiểm tra scheme/host/port/path trên **mỗi hop**.

## 5. Host: so đúng tên, chuẩn hóa có kiểm soát

Host là một trong các thành phần dễ bị so sánh sai nhất.

### 5.1. Không dùng `contains`/`endsWith` không có contract

~~~text
inventory.example                 -> host đã đăng ký
INVENTORY.EXAMPLE                 -> tương đương DNS ASCII theo case-insensitive
inventory.example.                -> trailing-dot form; cần chính sách rõ, có thể reject
inventory.example.evil.example    -> host khác
evil-inventory.example            -> host khác
inventory-example                 -> host khác
inventory.example@evil.example    -> userinfo + host evil.example
inventоry.example                 -> có thể là Unicode confusable khác ký tự ASCII
~~~

**Exact allowlist** sau chuẩn hóa hostname là mặc định an toàn. Nếu cần cho phép subdomains, dùng danh sách có chủ sở hữu và kiểm tra ranh giới label; không coi `endsWith("example")` là đủ. Thực tế, wildcard subdomain vẫn có thể chứa host mà tenant/third party kiểm soát; chỉ cho phép nếu nghiệp vụ và DNS ownership chứng minh phạm vi tin cậy.

### 5.2. IDN, punycode và trailing dot

Internationalized Domain Names có thể cần chuyển sang ASCII (IDNA/Punycode). Java cung cấp `IDN.toASCII(...)`, nhưng có khác biệt giữa các phiên bản/chuẩn IDNA và việc normalizing Unicode confusables. Policy nên:

1. Ưu tiên **hostname ASCII cố định** từ cấu hình đã review.
2. Nếu phải nhận IDN, dùng **một** pipeline IDNA được kiểm chứng, so **ASCII canonical hostname** với allowlist ASCII chính xác.
3. Từ chối host không parse được, trailing-dot nếu không được công bố, percent-encoded host, userinfo và host có ký tự không hợp lệ.
4. Không “tự sửa” một hostname không hợp lệ bằng cách xóa ký tự tùy tiện.

Với module này, ví dụ code dùng host ASCII chính xác để giảm rủi ro parser differences. Không dùng phép biến đổi Unicode `Normalizer` tự phát rồi giả định đã giải quyết được spoofing.

### 5.3. IPv4, IPv6 và các biểu diễn đặc biệt

| Dạng | Nguy cơ nếu cho user chọn đích |
| --- | --- |
| `127.0.0.1` / `[::1]` | Loopback tới ứng dụng/dịch vụ nội bộ |
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Private networks, thường có dịch vụ không public |
| `169.254.0.0/16` / `fe80::/10` | Link-local; có thể liên quan metadata/service endpoints |
| `0.0.0.0` / `::` | Địa chỉ đặc biệt/unspecified, không phù hợp outbound API |
| IPv4-mapped IPv6 hoặc literal không chuẩn | Có thể qua mặt kiểm tra IP đơn giản |
| `[2001:db8::1]` | Ví dụ IPv6 được dành cho tài liệu, không phải server thật |

**Không áp dụng “cấm mọi private IP” một cách mù quáng** với Inventory API nội bộ có chủ đích: chính nó có thể dùng RFC 1918. Với private service được phê duyệt, network policy phải cho **đúng tập IP/CIDR nội bộ của dịch vụ đó** và chặn các vùng khác, thay vì dùng một allowlist host chung rồi để truy cập toàn mạng nội bộ.

## 6. Port: một hostname không đồng nghĩa một dịch vụ

Ví dụ:

~~~text
https://inventory.example/api/stocks/SKU-42       -> effective port 443
https://inventory.example:443/api/stocks/SKU-42   -> effective port 443
https://inventory.example:8443/api/stocks/SKU-42  -> service khác theo policy
https://inventory.example:9000/metrics            -> có thể là port vận hành
http://inventory.example:80/api/stocks/SKU-42     -> plain HTTP, không được phép
~~~

Quy tắc gợi ý: **allow effective port 443** cho Inventory, và chỉ cho port khác khi service contract quy định rõ. Một port đúng cũng **không** thay việc kiểm hostname và path. Việc URI ghi `:443` hay không tương đương về effective port ở HTTPS theo cách diễn giải thông thường; nếu policy yêu cầu URI ở dạng canonical duy nhất, có thể còn chặn những cách viết port có số 0 dư hay delimiter bất thường.

### 6.1. Port và proxy tunnel

Khi một HTTPS client đi qua forward proxy, nó có thể kết nối TCP tới **proxy port 3128** và gửi `CONNECT inventory.example:443`. Trong trường hợp đó:

- **Origin destination policy** vẫn phải yêu cầu Inventory port 443.
- **Proxy network policy** phải giới hạn proxy host/port được sử dụng.
- Proxy cần kiểm tra **CONNECT target host/port**, không tự biến nó thành kênh đi tới bất kỳ IP/port.
- Nếu proxy có thể TLS inspect, cần xem trust boundary và certificate/Authorization handling.

Không viết `if (socketRemotePort == 443)` làm điều kiện duy nhất: socket có thể đang kết nối proxy port 3128, và HTTP/2/gateway cũng có nhiều lớp routing khác.

## 7. Path: đúng host nhưng sai route vẫn là một vi phạm

Giả sử Orders chỉ được phép:

~~~text
GET /api/stocks/{sku}
POST /api/reservations
~~~

Các đường dẫn sau phải bị từ chối, trừ khi chính sách công bố khác:

~~~text
/api/admin/users
/internal/config
/actuator/env
/api/stocks/../admin
/api/stocks/%2e%2e/admin
/api/stocks/SKU-42/../../internal
/api/stocks/SKU-42;role=admin
/api/stocks/SKU-42%2Fadmin
//evil.example/path
~~~

**Vì sao prefix path sai:** `path.startsWith("/api/stocks")` có thể cho qua `/api/stocks-admin`, `/api/stocks/../admin` hoặc đường dẫn được server/proxy decode thành route khác.

### 7.1. So theo route template, không chỉ prefix

| Request | Inventory policy | Quyết định |
| --- | --- | --- |
| `GET /api/stocks/SKU-42` | `GET /api/stocks/{sku}` | Cho phép |
| `POST /api/stocks/SKU-42` | Chỉ có GET | Từ chối |
| `GET /api/stocks/SKU-42/detail` | Chỉ một path segment `sku` | Từ chối |
| `GET /api/stocks/../admin` | Path traversal | Từ chối |
| `GET /api/stocks/%2e%2e/admin` | Encoded traversal | Từ chối |
| `GET /api/stocks/SKU-42?debug=true` | Query không được phép | Từ chối |
| `GET /api/stocks/SKU-42#secret` | Fragment không thuộc contract | Từ chối |
| `GET /api/stocks/SKU_42` | SKU charset hợp lệ | Cho phép |

Route matcher phải kiểm **method, số segments và format tham số**. Trong client có phạm vi hẹp, một regex trên **raw path đã tách ra từ URI** và chỉ cho ký tự ASCII an toàn có thể là biện pháp hiệu quả; nó khác với regex cố nhận diện toàn bộ URL. Nếu ứng dụng cần Unicode/percent-encoded segments hợp lệ, phải xây parser/normalizer/route contract riêng và test thống nhất với upstream.

### 7.2. Path allowlist không thay authorization

Ngay cả request đúng `GET /api/stocks/SKU-42` có thể truy cập dữ liệu tenant không được phép nếu client tùy tiện dùng token quyền cao. Phía server vẫn phải xác thực và **authorize principal/tenant/resource**; client outbound policy ngăn gửi sai nơi, không thay server-side access control.

## 8. Canonicalization, percent-encoding và khác biệt giữa các URI parsers

Một rủi ro cốt lõi của outbound validation là **client kiểm tra một cách hiểu, nhưng HTTP transport/proxy/server thực thi theo cách khác**. RFC 3986 phân biệt raw URI với thành phần đã decode; cùng một resource có thể có nhiều dạng viết, và việc decode sai thứ tự có thể biến **data** thành **delimiter**.

### 8.1. Vì sao decode trước khi tách URI là nguy hiểm?

~~~text
Input raw:
  https://inventory.example/api/stocks/SKU-42%2Fadmin

Phân tích đúng trước khi decode:
  host = inventory.example
  rawPath = /api/stocks/SKU-42%2Fadmin

Nếu decode toàn bộ trước:
  /api/stocks/SKU-42/admin   -> thêm path segment ngoài dự kiến
~~~

Theo [RFC 3986 `2.4 và `7.3](https://www.rfc-editor.org/rfc/rfc3986), phải xác định các thành phần URI **trước** khi percent-decode dữ liệu; không decode lặp vô hạn. Ví dụ các chuỗi có rủi ro:

| Input trong path | Có thể trở thành | Vì sao phải xem xét |
| --- | --- | --- |
| `%2F` | `/` | Thêm dấu phân đoạn |
| `%5C` | `\\` | Có thể bị một backend/proxy coi là separator |
| `%2E` | `.` | Có thể tạo dot segment |
| `%2E%2E` | `..` | Có thể thành traversal |
| `%25` | `%` | Có thể mở ra lần decode thứ hai |
| `%3F` | `?` | Có thể gây nhầm path/query nếu decode quá sớm |
| `%23` | `#` | Có thể gây nhầm fragment |
| `%00` | NUL | Các bộ xử lý legacy có thể xử lý khác |

**Chính sách của bài:** Inventory chỉ có route `/api/stocks/{sku}` với SKU ASCII thuộc `[A-Za-z0-9_-]`; vì vậy **từ chối toàn bộ percent-encoding trong raw path** của route này. Đây là quyết định **giới hạn theo contract**, không phải luật chung cấm mọi `%` trong URL; các API hợp lệ khác có thể cần percent-encoding.

### 8.2. Dot segments và phép normalize

URI:

~~~text
https://inventory.example/api/stocks/../admin
~~~

có thể được normalize thành một path khác tùy thuật toán xử lý `..`. `URI.normalize()` của Java loại bỏ một số dot segments theo thuật toán Java URI, nhưng **không đủ** nếu raw path chứa `%2e` hoặc nếu proxy/server decode rồi normalize thêm.

Do đó:

1. Parse raw URI theo parser tiêu chuẩn.
2. Từ chối những biểu diễn không thuộc contract (encoded path, empty segments, `.`/`..`, matrix parameters nếu không dùng).
3. Kiểm method và raw path khớp **exact route template**.
4. Chỉ sau validation, đưa **chính URI đã kiểm tra** vào HTTP request; không tái nối chuỗi từ input gốc.
5. Tại upstream, thực thi authorization theo canonical route của chính server.

### 8.3. Query string và thứ tự tham số

Query có thể chứa nhiều keys trùng hoặc giá trị mã hóa khác nhau:

~~~text
?currency=VND
?currency=USD&currency=VND
?currency=%56ND
?debug=true&currency=VND
?redirect=https://unknown.example
~~~

Nếu contract chỉ cho `currency ∈ {VND, USD}`, cách an toàn là **nhận enum có cấu trúc**, sau đó HTTP client **tự build query**, không nhận query string từ user. Nếu business thực sự nhận URL đầu vào, parser phải quy định cách xử lý duplicate keys, casing, empty values, percent-encoding và thứ tự; tránh application/proxy/server hiểu khác nhau.

### 8.4. Backslash, delimiter, Unicode và parser disagreement

Browser, JS URL, Java `URI`, reverse proxy và upstream router có thể xử lý backslash, Unicode normalization, dot segments hoặc percent-encoding khác nhau. Vì vậy không dùng `new URL(...).getHost()` ở một nơi nhưng gửi URL string cho transport khác sau khi tự replace ký tự. **Một parser, một quy tắc, một immutable URI đã được validate**, kèm test end-to-end trên transport thực.

## 9. Mẫu Java an toàn: policy độc lập với HTTP transport

Với yêu cầu cố định của Inventory, có thể xây một policy **rất hẹp**, cố tình từ chối nhiều dạng URI hợp lệ về cú pháp nhưng không thuộc API contract. Đừng biến ví dụ này thành một generic URL validator cho mọi website.

### 9.1. Bảng luật dưới dạng Java code

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class InventoryOutboundPolicy {
    private static final String TRUSTED_HOST = "inventory.example";

    private static final Pattern STOCK_PATH = Pattern.compile(
            "/api/stocks/[A-Za-z0-9_-]{1,64}");

    private InventoryOutboundPolicy() {}

    public static URI requireAllowed(URI uri, String method) {
        Objects.requireNonNull(uri, "uri");
        Objects.requireNonNull(method, "method");

        // Ngăn URL tương đối, opaque URI và non-HTTPS schemes.
        if (!uri.isAbsolute() || uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new SecurityException("Outbound scheme denied");
        }

        // URI.getHost() có thể null với authority mơ hồ.
        String host = uri.getHost();
        if (host == null || !TRUSTED_HOST.equals(
                host.toLowerCase(Locale.ROOT))) {
            throw new SecurityException("Outbound host denied");
        }

        // Duy nhất default 443 hoặc explicit 443.
        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new SecurityException("Outbound port denied");
        }

        // Không cho URL chứa credentials/fragment/query.
        if (uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || uri.getRawQuery() != null) {
            throw new SecurityException("URI extras denied");
        }

        String rawPath = uri.getRawPath();
        if (rawPath == null
                || rawPath.indexOf('%') >= 0
                || rawPath.indexOf(';') >= 0
                || rawPath.indexOf('\\') >= 0) {
            throw new SecurityException("Unsafe outbound path");
        }

        boolean allowed = switch (method) {
            case "GET" -> STOCK_PATH.matcher(rawPath).matches();
            case "POST" -> "/api/reservations".equals(rawPath);
            default -> false;
        };
        if (!allowed) {
            throw new SecurityException("Outbound route denied");
        }

        return uri; // Trả đúng URI immutable đã kiểm tra.
    }
}
~~~

**Cách dùng chính xác:**

- `uri.getHost()` lấy host theo Java parser, so bằng **exact equality** sau lowercase locale-independent (policy chỉ hỗ trợ hostname ASCII).
- `-1` cho port nghĩa là không khai báo explicit port; với `https`, effective port thường là 443.
- Không có query/fragment/userinfo, vì hai operation mẫu không cần.
- `getRawPath()` được kiểm bằng route pattern và chặn percent-encoding/semicolon/backslash trong phạm vi API này.
- `switch (method)` chỉ cho đúng hai thao tác được phê duyệt; lowercase `"get"` không được tự chấp nhận.
- **Không** cho user tự quyết định `POST /api/reservations` chỉ vì route được allowlist. Cần quyền nghiệp vụ, payload validation và idempotency key riêng.

Đây là **lớp kiểm tra URI cấp ứng dụng**; chưa giải quyết DNS rebinding, outbound proxy policy, egress CIDR hoặc việc transport tự follow redirects. Các lớp đó sẽ được triển khai bổ sung, không được mô tả như đã bảo đảm chỉ nhờ phương thức `requireAllowed`.

### 9.2. Tránh “check then mutate”

Sai:

~~~java
URI allowed = InventoryOutboundPolicy.requireAllowed(
        URI.create(rawUrl), "GET");
String replacement = inboundRequest.getParameter("otherUrl");
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(replacement))  // URI gửi khác URI đã kiểm.
        .GET().build();
~~~

Đúng hơn: lấy **URI đã được trả về** và tạo request ngay, không dùng lại `rawUrl` ở bước gửi. Với DTO có URI, dùng immutable record/value object chứa validated destination để tránh code khác thay đổi string.

### 9.3. Không vội "canonicalize" để cứu input bất hợp lệ

Ví dụ `https://inventory.example./api/stocks/SKU-42` có thể là tên DNS tương đương nếu server chuẩn hóa trailing dot, nhưng policy ở ví dụ **từ chối**, vì raw URI không thuộc dạng đã review. Tương tự `%53KU-42` có thể decode thành `SKU-42` nhưng policy từ chối để loại bỏ parser disagreement. Nếu về sau nghiệp vụ buộc phải hỗ trợ biểu diễn khác, mở rộng bằng **hợp đồng và test rõ**; không âm thầm nới validation trong một utility dùng chung.

### 9.4. Policy riêng cho route dùng query

Pricing có `GET /api/prices/{sku}?currency=VND`. Không sửa policy Inventory thành “allow mọi query”; hãy cho client nhận một enum:

~~~java
enum CurrencyCode { VND, USD }

record PricingRequest(String sku, CurrencyCode currency) {}
~~~

Xây query bằng builder của HTTP framework từ `CurrencyCode`, rồi kiểm lại URI cuối cùng. Khi caller chỉ có enum hai giá trị, không có lý do cho họ gõ `?redirect=...`, `?debug=...` hoặc query keys tùy ý.

## 10. JDK HttpClient: xây URI từ dữ liệu cấu trúc, tắt redirect

JDK `HttpClient` có thể được dùng an toàn theo một **dependency-specific gateway**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.regex.Pattern;

public final class InventoryGateway {
    private static final Pattern SAFE_SKU =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final HttpClient http;
    private final String inventoryToken;

    public InventoryGateway(
            HttpClient http, String inventoryToken) {
        this.http = Objects.requireNonNull(http);
        this.inventoryToken = Objects.requireNonNull(
                inventoryToken);
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {

        if (sku == null || !SAFE_SKU.matcher(sku).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = InventoryOutboundPolicy.requireAllowed(
                URI.create(
                        "https://inventory.example/api/stocks/" + sku),
                "GET");

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization",
                        "Bearer " + inventoryToken)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

Client được tạo và tái sử dụng bằng:

~~~java
HttpClient inventoryHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**Ranh giới bảo mật của ví dụ:**

1. `sku` được kiểm **trước** khi dùng trong path: không thể tạo dấu slash, percent-encoding hoặc query.
2. URI được kiểm bởi `InventoryOutboundPolicy` ngay trước khi tạo request.
3. Bearer token chỉ được thêm sau khi destination/route đã được phép.
4. `followRedirects(NEVER)` chặn transport tự chuyển sang host/scheme/path khác.
5. JDK TLS verification phải giữ bật để xác minh peer có SAN đúng `inventory.example`; không dùng trust-all SSL context.
6. HTTP engine còn cần egress policy **ở lớp kết nối** để bảo vệ khi DNS chuyển đích.

**Lưu ý:** client nhận từ constructor phải được khởi tạo bằng một builder đã cấu hình `Redirect.NEVER` và đúng proxy/TLS policy. Nếu truyền một `HttpClient` khác có redirect enabled vào gateway, việc kiểm tra URI ban đầu có thể bị bypass trong redirect. Ở production, cấu hình client nên thuộc sở hữu của gateway/module dependency, không để caller tùy ý đưa client không tin cậy.

`HttpResponse.BodyHandlers.ofString()` gom body vào memory; chỉ phù hợp khi Inventory bảo đảm response body nhỏ. Với response từ môi trường không tin cậy, cần giới hạn response size và đọc stream có quota. Không log `inventoryToken` hoặc mọi request headers để debug lỗi policy.

### 10.1. Nếu người dùng yêu cầu "fetch bất kỳ URL nào" thì sao?

**Đây là một use case khác và rủi ro cao hơn** ví dụ Inventory cố định. Không dùng gateway này để biến thành một open URL fetcher. Với webhook validation, image fetcher hoặc preview service có URL do user chỉ định, nên:

- Dùng một **fetching service chuyên trách** trong network sandbox với egress firewall.
- Áp dụng allowlist domains/network policy nếu có thể; nếu không, block các vùng không được phép, kiểm tra IP ở connect time và **không** mang credentials của các downstream khác.
- Kiểm soát redirect từng hop, số hops, response size, content type, streaming/timeout và rate limit.
- Tránh phản chiếu raw response cho người dùng hoặc ghi response nhạy cảm lên hệ thống logs.
- Dùng security review riêng vì không thể bảo đảm cùng mức rủi ro với một tập endpoints cố định.

Không có một `HttpClient` option duy nhất tự biến URL fetcher tùy ý thành SSRF-safe.

## 11. DNS rebinding: hostname đúng nhưng IP kết nối không được phép

**Allowlist hostname không đồng nghĩa bảo đảm IP kết nối.** Một tên DNS có thể trả nhiều `A/AAAA` records, thay đổi theo thời gian hoặc được một thành phần khác (proxy, resolver của HTTP engine) phân giải lại. Một cuộc tấn công DNS rebinding/TOCTOU lợi dụng khoảng cách giữa **khi policy kiểm tra** và **khi socket thực sự kết nối**.

### 11.1. Check-then-connect sai cách

~~~mermaid
sequenceDiagram
    participant A as Outbound validator
    participant DNS as DNS resolver
    participant C as HTTP client
    participant N as Network target
    A->>DNS: Resolve approved-host.example
    DNS-->>A: Public IP được phép
    Note over A: Validator cho phép theo IP ở T1
    A->>C: HTTP request tới hostname
    C->>DNS: Resolve lại ở T2
    DNS-->>C: IP private/link-local khác
    C->>N: TCP connect tới IP chưa được duyệt
    Note over C,N: Validation và connect đã tách rời
~~~

Ví dụ chỉ nhằm giải thích lỗ hổng logic; không biến nó thành thủ thuật tấn công một dịch vụ thật. Điểm cần nhớ: `InetAddress.getAllByName(host)` rồi gọi `HttpClient.send(URI(host))` **không bảo đảm** HTTP engine sẽ dùng đúng IP vừa được xét, vì nó có thể tự resolve lại theo DNS cache, proxy hoặc implementation.

### 11.2. Phòng vệ ở thời điểm kết nối

Một chính sách mạnh hơn:

1. **Exact hostname allowlist** do ứng dụng sở hữu, không để caller tự chọn domain.
2. DNS chỉ qua **resolver được phê duyệt**, theo dõi các record/các chuỗi CNAME bất thường và quyền kiểm soát zone.
3. Xác định **tất cả IP có thể kết nối** sau resolve, kiểm tra CIDR theo đúng dependency; không chỉ nhìn record đầu tiên.
4. Dùng transport/resolver hoặc **egress proxy/firewall** đảm bảo IP cuối cùng được xét **tại chính thao tác connect**.
5. Nếu transport pin một IP đã xét, vẫn giữ **hostname logic** cho TLS SNI, HTTP authority và certificate hostname verification.
6. Kiểm soát IPv4 và IPv6, DNS failover/TTL, connection reuse và các IP được load balancer trả về.
7. Trên mỗi redirect hoặc thay đổi route, áp dụng lại toàn bộ chính sách.

Trong JDK `HttpClient` tiêu chuẩn, **không có một cặp lệnh `getAllByName + send` đơn giản** vừa bảo đảm pin IP ở network layer vừa giữ nguyên SNI/TLS hostname cho mọi trường hợp. Khi yêu cầu chống rebinding mạnh, cần egress proxy đáng tin cậy thực hiện resolution và IP enforcement atomically, hoặc transport có custom DNS resolver/connect hook được kiểm thử kỹ.

### 11.3. Đừng "chữa" bằng cách thay hostname trong URI thành IP

Một ý tưởng dễ sai:

~~~text
1. Resolve inventory.example -> 192.0.2.10.
2. Gọi https://192.0.2.10/api/stocks/SKU-42.
3. Đặt Host: inventory.example.
4. Bỏ hostname verification vì certificate chỉ có DNS SAN inventory.example.
~~~

Đây **không** phải giải pháp an toàn. TLS server identity sẽ được kiểm theo URI/peer name tùy transport, và việc sửa HTTP `Host` header **không tự sửa SNI/certificate verification**. Nếu cần kết nối tới một IP được duyệt, transport phải hỗ trợ **kết nối TCP đến IP đã kiểm tra trong khi giữ logical authority `inventory.example` cho TLS SNI/endpoint identification và HTTP authority**, với integration tests đúng engine. Không vô hiệu hóa chứng chỉ chỉ vì lớp routing đang dùng IP.

### 11.4. Các trường hợp DNS cần xem xét

| Tình huống | Hành động theo policy |
| --- | --- |
| Host chỉ trả các IP thuộc tập Inventory được phép | Có thể kết nối sau kiểm tra thêm TLS/route |
| Một A record public, một AAAA record ngoài phạm vi | Không bỏ qua AAAA; policy phải bảo vệ **mọi** lựa chọn address |
| CNAME đi sang zone khác | Đánh giá DNS ownership và IP cuối, không tin tên CNAME chỉ vì prefix |
| DNS record thay đổi sau lần kiểm tra đầu | Revalidate ở connect boundary; chống TOCTOU |
| DNS trả loopback/link-local không nằm trong policy | Từ chối |
| Private Inventory service hợp lệ trên RFC1918 | Cho đúng CIDR/service identity, không deny toàn bộ private IP mù quáng |
| DNS lookup lỗi | Fail closed hoặc retry bounded theo contract; không fallback localhost |
| TLS cert của hostname logic không khớp | Từ chối dù IP thuộc CIDR đã phê duyệt |

**Cần phân biệt:** một hostname Inventory **thuộc quyền kiểm soát của tổ chức** ít rủi ro rebinding hơn domain do user cung cấp, nhưng cũng có thể bị cấu hình DNS sai hoặc proxy route nhầm. Với URL fetcher không giới hạn domains, connect-time IP policy là thành phần bảo vệ quan trọng hơn nhiều.

## 12. Network egress: lớp chặn cuối cùng khi code bị bypass

Không thể yêu cầu mọi ứng dụng, thư viện và plugin tuyệt đối không bao giờ có bug URL parsing. Vì vậy hạ tầng nên có **default-deny egress** phù hợp mô hình:

~~~mermaid
flowchart TD
    A["Orders container / VM"] --> P{"Egress firewall hoặc proxy"}
    P -->|"inventory.example:443\nđúng IP/CIDR"| B["Inventory network segment"]
    P -->|"pricing.example:443\nđúng IP/CIDR"| C["Pricing network segment"]
    P -->|"loopback / metadata / mọi đích khác"| X["DROP / REJECT + audit"]
~~~

### 12.1. Những gì network policy phải nắm

| Lớp | Ví dụ giới hạn | Hạn chế cần biết |
| --- | --- | --- |
| Security group/firewall | Egress CIDR + TCP 443 tới service hợp lệ | IP có thể thay đổi; host/path không được kiểm ở L3/L4 |
| Kubernetes NetworkPolicy | Label/namespace/pod + ports theo CNI capabilities | DNS names thường không phải tính năng gốc phổ quát |
| Egress gateway / proxy | Domain/port/IP và đôi khi method/path theo policy | Cần tránh bypass direct egress và xử lý DNS đúng |
| Service mesh egress | Service identities/routes, mTLS | Không mặc định mọi mesh policy chặn absolute URL hoặc SSRF |
| Cloud metadata control | Hạn chế metadata endpoint/token access | Phụ thuộc platform; chỉ là defense in depth |

Đặc biệt, nhiều cloud platforms có metadata endpoints trên địa chỉ link-local; cần chặn truy cập từ workloads không cần thiết và áp dụng platform controls. **AWS IMDSv2** có thể giảm một số kiểu lạm dụng metadata, nhưng không thay thế outbound allowlist. Không chỉ block đúng một IP metadata rồi tuyên bố mọi SSRF đã được xử lý: còn nhiều dịch vụ nội bộ/metadata addresses trên IPv4/IPv6 và các môi trường khác.

### 12.2. DNS policy phải nhất quán với firewall

Nếu app chỉ được phép gọi `inventory.example` nhưng firewall mở toàn bộ `0.0.0.0/0:443`, hostname allowlist ở tầng ứng dụng vẫn là **điểm duy nhất** chống một số biến thể SSRF. Nếu firewall chỉ cho IP hiện tại của Inventory nhưng IP thay đổi theo load balancer/CDN, đường gọi hợp lệ có thể bị cắt; cần DNS-aware egress hoặc cơ chế cập nhật CIDR được kiểm soát và audit.

**Không dùng trực tiếp một hostname trong ý tưởng “firewall rule” nếu hệ thống firewall đó chỉ hỗ trợ IP CIDR.** Tên DNS không tự biến thành ràng buộc tại thời điểm kết nối nếu không có component tương ứng.

### 12.3. Hardening cho một URL fetcher được phép tải public sites

Khi nghiệp vụ thực sự cần lấy tài nguyên từ nhiều trang web:

- Chạy fetcher với identity/credential tối thiểu, **không** dùng token Inventory/Payment.
- Đặt nó trong mạng sandbox chỉ có egress Internet qua một proxy enforce IP ranges, chặn link-local/loopback/private/multicast/reserved trừ khi được phê duyệt cụ thể.
- Áp dụng limits cho số redirects, số bytes, MIME/content sniffing, decompression ratio, thời gian, concurrency và requests/tenant.
- Không trả nguyên raw error/response của targets về caller nếu nó có thể mang secrets nội bộ.
- Theo dõi DNS/redirect chains và blocked destinations bằng logs đã redact.

Lớp bảo vệ này là kiến trúc **khác** với gateway chuyên gọi Inventory cố định; không đánh đồng hai trường hợp trong một utility “isUrlAllowed”.

## 13. Redirect: một request hợp lệ có thể rời phạm vi sau HTTP 3xx

Giả sử:

~~~http
HTTP/1.1 302 Found
Location: https://unknown.example/receive
~~~

Nếu HTTP client follow `Location` tự động, URI mới có thể nằm ngoài allowlist ban đầu. Redirect còn có thể chuyển từ HTTPS sang HTTP, đổi port, path, request method hoặc cách replay body, tùy mã status và transport.

### 13.1. Đặt chính sách cơ bản là không follow

Với **JDK HttpClient**:

~~~java
HttpClient http = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Với **Reactor Netty** dùng bên dưới WebClient:

~~~java
reactor.netty.http.client.HttpClient netty =
        reactor.netty.http.client.HttpClient.create()
                .followRedirect(false);
~~~

Đối với Spring RestClient dùng JDK request factory, cần cấu hình **JDK transport** với `Redirect.NEVER`; không mặc định một `ClientHttpRequestInterceptor` đã nhìn thấy redirect do transport xử lý bên trong. Với OkHttp/Apache HC5 cũng cấu hình redirect behavior tường minh cho đúng version.

### 13.2. Nếu nghiệp vụ buộc phải follow redirect

Ví dụ Inventory trả một đường dẫn download riêng, hoặc storage đưa URL có chữ ký:

1. Đọc `Location` từ response **đã hoàn tất hợp lệ** và parse thành URI.
2. Nếu là relative URI, resolve từ URI hiện tại theo RFC 3986 bằng cùng parser.
3. Chặn scheme khác HTTPS, userinfo, fragment, port lạ, hostname lạ và path ngoài operation của **đích mới**.
4. Dùng allowlist **riêng cho redirect destinations**, không tự áp dụng token Inventory cho object storage.
5. Giới hạn hops (ví dụ tối đa 3 theo contract), total deadline và cấm vòng lặp.
6. Nếu redirect là một **POST** hoặc request có body, kiểm tra semantics của 301/302/303/307/308, replayability và idempotency; không tự gửi lại thao tác ghi chỉ vì status 307.
7. Kiểm tra DNS/IP tại kết nối mới và TLS identity của host mới.
8. Khi không thỏa bất cứ điều kiện nào ⇒ dừng và báo lỗi có phân loại.

**Không dùng lại `Authorization` hoặc cookies sang origin mới theo mặc định.** Một số HTTP engines có biện pháp tự bỏ sensitive headers qua cross-origin redirect, nhưng policy ứng dụng vẫn cần quyết định rõ; không phụ thuộc vào một hành vi không được xác minh hoặc thay đổi giữa versions.

### 13.3. HTTP status 304 không phải "hãy redirect"

Không phải mọi 3xx đều dùng để thay URL. `304 Not Modified` thuộc conditional requests và không cần `Location` để follow; những status 301/302/303/307/308 có ý nghĩa redirect khác nhau. Nếu endpoint có ETag/conditional GET, xử lý 304 theo contract caching; đừng coi mọi 3xx là “tới URL khác”. Với gateway chỉ GET stock trả JSON 200, response 3xx bất thường có thể được phân loại là unexpected response.

## 14. Proxy, service discovery và TLS: đích kết nối không luôn là host trong URI

Một outbound call có thể đi qua nhiều layers:

~~~mermaid
flowchart LR
    C["Orders client\nURI inventory.example"] --> P["Forward proxy / sidecar"]
    P --> G["Egress gateway / load balancer"]
    G --> S["Inventory service"]
~~~

### 14.1. Hai loại host cần xác minh

- **Logical origin:** `inventory.example:443`, nơi business layer dự định gọi và nơi TLS certificate/SNI phải phù hợp.
- **Network peer:** có thể là forward proxy `proxy.internal:3128`, sidecar local hoặc IP đích được resolver chọn, tùy topology.

Một firewall chỉ nhìn socket tới `proxy.internal:3128` không thể tự suy ra Inventory là destination thật; egress proxy phải ràng buộc `CONNECT inventory.example:443` và IP đích. Ngược lại, code nhìn `URI.getHost()` không thể chứng minh proxy không tùy ý route tới backend khác.

### 14.2. TLS termination thay ranh giới bí mật

| Mô hình | Ai thấy HTTP headers/body? | Kiểm soát bổ sung |
| --- | --- | --- |
| Direct HTTPS client → Inventory | Inventory TLS peer | PKIX chain, hostname, route/egress policy |
| HTTPS qua CONNECT tunnel không inspect | Inventory TLS peer | Proxy CONNECT host/port whitelist, proxy auth riêng |
| Corporate TLS interception | Inspection proxy và Inventory | Corporate CA trust, audit/secret handling, TLS hop thứ hai |
| Ingress terminate TLS, hop backend HTTP | Ingress và bất cứ bên nào đọc được hop backend | Bảo vệ backend hop theo trust model, tốt nhất TLS/mTLS |
| Service mesh mTLS ở sidecar | Sidecar/gateway theo mesh boundary | Chính sách service identity và egress enforcement |

Không cho một outbound URL untrusted chỉ vào host “có HTTPS” rồi mặc định secret an toàn. TLS chỉ chứng minh máy chủ hiện tại sở hữu certificate phù hợp với **tên đã kiểm tra**; host đó còn phải là **đối tác được phép** nhận request và credential.

### 14.3. Service discovery và load balancing

Trong Spring Cloud LoadBalancer/OpenFeign hay service discovery, logical service name có thể được giải sang nhiều instances. Nếu một instance được đăng ký sai IP/port, host allowlist ở tầng business vẫn có thể trông đúng. Cần:

- Identity/ownership của registry records; service accounts có quyền đăng ký instance nào?
- Quy tắc chọn port/scheme/truststore và certificate identity cho từng instance.
- Network policy cấm route tới CIDR/service không được phê duyệt.
- Test failover giữa instances và certificate SAN/trust chain trên mọi endpoint.
- Tránh caller tự truyền service instance URL hoàn chỉnh qua request parameter.

Không gọi `lb://inventory` hoặc tên service nội bộ là “đã an toàn” nếu resolver/registry và downstream transport không enforce boundary.

### 14.4. Không tin forwarded headers do caller cung cấp

Các headers `Host`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto` có thể ảnh hưởng URI được backend/gateway tái dựng. Không đưa các headers không đáng tin vào endpoint policy hoặc service discovery, đặc biệt nếu API nhận inbound request của người dùng rồi tạo absolute outbound URL theo inbound Host.

Ví dụ anti-pattern:

~~~java
// SAI: inbound Host có thể do client hoặc proxy không đáng tin đặt.
String outboundHost = inboundHeaders.getFirst("Host");
URI uri = URI.create(
        "https://" + outboundHost + "/api/stocks/SKU-42");
~~~

Base origin của Inventory phải đến từ **cấu hình quản trị đã xác minh**, không suy ra từ hostname inbound.

## 15. Spring RestClient: interceptor kiểm tra URI cuối cùng trước khi gửi

`RestClient` cung cấp phương thức tạo request từ `baseUrl` hoặc URI templates. Dù đã cấu hình `baseUrl("https://inventory.example")`, caller vẫn có thể vô tình truyền **absolute URI** nếu API hỗ trợ. Vì vậy một gateway an toàn cần:

1. Chỉ expose operation methods như `getStock(sku)`, không expose `execute(String url)`.
2. Validate structured inputs trước khi xây URI.
3. Kiểm URI/method đã được build bằng `ClientHttpRequestInterceptor` trước transport.
4. Cấu hình HTTP request factory với **redirect disabled**.
5. Chọn credential/truststore/proxy đúng dependency.

### 15.1. Cấu hình RestClient trên JDK transport

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkTransport);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .requestInterceptor((request, body, execution) -> {
            InventoryOutboundPolicy.requireAllowed(
                    request.getURI(),
                    request.getMethod().name());
            return execution.execute(request, body);
        })
        .build();
~~~

Đây là Spring Framework 6.1+ theo API RestClient. `InventoryOutboundPolicy` là class ở phần 9. Nếu một request có URI tuyệt đối tới host khác, `request.getURI()` bị kiểm tra và interceptor ném exception **trước khi gọi execution**; request đó không được gửi bởi interceptor này.

**Hạn chế:** interceptor chỉ kiểm tra URI mà nó nhìn thấy. Nếu một interceptor khác **đặt sau policy rồi sửa lại URL**, hoặc transport tự follow redirect, hoặc hệ thống dùng proxy/DNS chuyển đích, policy có thể không còn bảo vệ đủ. Đặt policy ở ranh giới cuối trước transport và **đảm bảo tất cả mutators sau đó không thể đổi destination**, đồng thời kiểm soát redirect/egress bên dưới.

### 15.2. Method riêng không cho caller chọn absolute URL

~~~java
import java.util.regex.Pattern;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record StockDto(String sku, int available) {}

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) {
        if (sku == null
                || !Pattern.matches("[A-Za-z0-9_-]{1,64}", sku)) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        StockDto body = client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.is3xxRedirection(),
                        (request, response) -> {
                            throw new IllegalStateException(
                                    "Unexpected Inventory redirect");
                        })
                .body(StockDto.class);

        if (body == null) {
            throw new IllegalStateException("Empty stock response");
        }
        return body;
    }
}
~~~

`onStatus` trên đây coi **unexpected HTTP 3xx** là lỗi cho route chỉ mong đợi 200. Đây là lớp rõ nghĩa với business contract, khác việc chỉ tắt tự động follow ở transport. Nếu endpoint dùng `304 Not Modified` hợp lệ, policy phải xử lý 304 như một case riêng thay vì áp dụng quy tắc này.

### 15.3. Header/auth không được vượt khỏi client scope

Không đặt một token Inventory vào `RestClient` dùng chung để gọi Pricing, Shipping và các URL do user cung cấp. Với credential provider:

~~~java
// Phải chạy sau khi operation và destination đã được kiểm soát.
client.get()
        .uri("/api/stocks/{sku}", sku)
        .headers(headers -> headers.setBearerAuth(
                inventoryCredentialProvider.currentToken()))
        .retrieve()
        .body(StockDto.class);
~~~

`inventoryCredentialProvider` là thành phần do ứng dụng triển khai; API secret provider không được làm lộ token qua `toString()`/debug logs và phải có rotation policy. Nếu một URI builder/customizer khác cho phép thay host, đảm bảo policy giữ quyền chặn **trước mọi network I/O**. Để giảm rủi ro, route method nên tự tạo URI và không cung cấp tham số URL bên ngoài.

## 16. Spring WebClient: kiểm tra ClientRequest và khóa redirect ở Reactor Netty

Trong Spring WebFlux, `WebClient` xây một `ClientRequest` rồi gửi qua `ExchangeFunction`. Có thể đặt `ExchangeFilterFunction` để kiểm tra **URI đã resolve**:

~~~java
import java.net.URI;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false)
        .secure();

WebClient inventory = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .filter((request, next) -> {
            URI target = request.url();
            try {
                InventoryOutboundPolicy.requireAllowed(
                        target, request.method().name());
            } catch (SecurityException denied) {
                return Mono.error(denied);
            }
            return next.exchange(request);
        })
        .build();
~~~

`request.url()` cho phép kiểm tra URI mà WebClient dự định gửi; `request.method()` cho HTTP method. Reactor Netty `followRedirect(false)` được cấu hình tường minh, không dựa vào hành vi ngầm của một HTTP engine có thể đổi khi cấu hình. `secure()` sử dụng HTTPS/TLS theo Reactor Netty; vẫn phải xác minh truststore, hostname SAN và proxy policy đúng deployment.

### 16.1. Không tự subscribe hoặc block trong filter

`Mono.error(denied)` trả lỗi cho pipeline mà không phát request qua `next.exchange`. Không gọi `subscribe()` bên trong filter để “log và gửi” một request khác; nó có thể tạo side effect ngoài lifecycle của request ban đầu. Không gọi DNS blocking/`Semaphore.acquire()` trên Reactor Netty event loop khi thực hiện policy: URI component validation là phép toán CPU nhỏ, còn DNS/connect-time enforcement thuộc transport/egress proxy.

### 16.2. Một lời gọi reactive đã khóa route

~~~java
import java.util.regex.Pattern;
import org.springframework.http.HttpStatusCode;
import reactor.core.publisher.Mono;

public Mono<StockDto> getStock(
        String sku, String inventoryToken) {
    if (sku == null
            || !Pattern.matches("[A-Za-z0-9_-]{1,64}", sku)) {
        return Mono.error(new IllegalArgumentException(
                "Invalid SKU"));
    }

    return inventory.get()
            .uri("/api/stocks/{sku}", sku)
            .headers(headers -> headers.setBearerAuth(inventoryToken))
            .retrieve()
            .onStatus(HttpStatusCode::is3xxRedirection,
                    response -> response.createException())
            .bodyToMono(StockDto.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing stock body")));
}
~~~

Đây là method nằm trong class đã có field `inventory` kiểu `WebClient` và DTO `StockDto`; `inventoryToken` được lấy từ secret provider phù hợp. Header được gắn ở request dành riêng cho Inventory, không log raw Authorization khi lỗi. `onStatus` bảo đảm redirect status được xem là lỗi theo contract; không cho body/`Location` từ 3xx đi tiếp như kết quả business.

### 16.3. Reactor Context và multi-tenant isolation

Nếu một WebClient bean dùng cho nhiều tenants:

- Token phải xuất phát từ principal/tenant đã xác thực cho **mỗi subscription**, không từ mutable singleton field.
- Không đưa token của tenant A sang URL/operation của tenant B dù cùng hostname.
- Host/route policy được kiểm tại request time; các scheduler/threads không được làm mất security context.
- Tracing context (correlation/span ID) không phải chứng cứ cấp quyền để đổi outbound host.
- Với tenant-specific upstream endpoints, mỗi tenant phải có **một tập allowed origins được quản trị**, không lấy hostname trực tiếp từ dữ liệu tenant tự gửi nếu không có xác minh ownership/egress policy.

### 16.4. Cẩn trọng với custom ExchangeFunction

Nếu application thay `ExchangeFunction`/connector bằng implementation khác, các assumptions về redirect, proxy và TLS của Reactor Netty có thể không còn đúng. Test với **engine thật đang chạy**, không chỉ mock WebClient filter. Đừng coi `baseUrl(...)`, `filter(...)` và `UriBuilderFactory` là một sandbox hoàn chỉnh nếu phía dưới có route rewrites.

## 17. RestClient, WebClient, OkHttp, HC5 và OpenFeign: cùng chính sách, khác chỗ thực thi

| Client/stack | Nơi kiểm URI logic | Chỗ phải khóa transport | Cạm bẫy |
| --- | --- | --- | --- |
| JDK HttpClient | Gateway trước `HttpRequest.Builder.uri(...)` | `followRedirects(NEVER)`, TLS, proxy/egress | Kiểm DNS trước rồi `send` có thể resolve lại |
| Spring RestClient | Operation methods + `ClientHttpRequestInterceptor` | Request factory JDK/HC5/Jetty thực tế | Interceptor không thấy redirect đã được transport follow |
| Spring WebClient | `ClientRequest.url()` qua filter | Reactor Netty `followRedirect(false)`, TLS, connector | Một filter không bảo vệ custom transport khác |
| OkHttp | Gateway + application/network interceptors theo contract | `followRedirects(false)`, `followSslRedirects(false)`, DNS/proxy | `Authenticator`/redirect có thể gửi thêm requests |
| Apache HttpClient 5 | Route policy/interceptors | Redirect strategy, TLS strategy, route planner, pool | Credentials provider có thể scoped sai |
| Spring Cloud OpenFeign | Client interface + RequestInterceptor | Underlying HC5/OkHttp/other client, LoadBalancer | Target URL/redirect/config có thể override host |
| Service mesh/egress proxy | Route/service identity policy | DNS/IP/CIDR/CONNECT enforcement | Có thể bị bypass bằng direct egress |

### 17.1. OpenFeign: interface cố định vẫn chưa đủ

Một declarative client kiểu:

~~~java
@FeignClient(
        name = "inventory",
        url = "https://inventory.example")
interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}
~~~

Chỉ an toàn khi `sku` được validate, URL base được quản trị, client transport TLS/redirect/egress chính xác, và không có code/config cho phép user thay URL thông qua dynamic target. Trong các hệ thống cho phép `URI` parameter làm target override hoặc request interceptors thay header/URL, cần bổ sung ràng buộc; không coi annotation `@FeignClient(url=...)` tự động giải quyết mọi SSRF.

### 17.2. Đặt policy ở nhiều lớp nhưng không tạo đường bypass

Hợp lý:

~~~text
Business gateway → validates operation and input
HTTP filter/interceptor → validates final URI/method
Transport → no auto redirect, verifies TLS/proxy
Egress network → validates actual connection destination
Upstream → authenticates and authorizes method/resource
~~~

Không hợp lý: tạo năm interceptors gần giống nhưng thứ tự thực thi không rõ và một interceptor sau cùng có quyền thay host mà không qua kiểm lại. **Một điểm chặn cuối cùng ở mỗi trust boundary**, có test xác minh negative cases, quan trọng hơn số lượng filters.

## 18. Header, credentials và dữ liệu không được vượt trust boundary

Outbound allowlist không chỉ chống kết nối sai IP. Nó còn nhằm ngăn **thông tin có quyền truy cập** bị gửi tới đích không được phép:

- `Authorization: Bearer ...` / `Authorization: Basic ...`;
- `Proxy-Authorization`, `Cookie`, API keys, HMAC signatures;
- `X-Tenant-ID`, ID/metadata khách hàng;
- Request bodies chứa PII, đơn hàng, thông tin thanh toán;
- Response bodies từ internal endpoints có thể bị phản chiếu cho caller.

### 18.1. Credential phải được scope theo dependency và operation

| Credential / thông tin | Đích hợp lệ | Không được phép |
| --- | --- | --- |
| Inventory read token | `GET /api/stocks/{sku}` của Inventory | Pricing, Payment hoặc host redirect lạ |
| Inventory reservation token | `POST /api/reservations` | Bất kỳ route admin/debug không được cấp quyền |
| Payment API key | Payment gateway đã xác minh | Inventory hoặc URL do user truyền |
| Proxy credentials | Proxy đã phê duyệt | Origin `Authorization` |
| User access token inbound | API inbound nơi token có audience phù hợp | Không forward cho mọi downstream |
| Trace/correlation ID | Dependencies được phép nhận metadata đó | Không dùng làm “bằng chứng” cấp quyền |

**Audience/scope:** một Bearer token do Identity Provider cấp cho Orders hoặc một người dùng có thể không hợp lệ để gửi sang Inventory. Nếu cần gọi downstream thay mặt người dùng, áp dụng delegation/token exchange theo security architecture; không copy toàn bộ inbound `Authorization` header sang mọi outbound request.

### 18.2. Quy tắc thêm header sau khi biết destination

Đúng:

~~~text
operation name + validated parameters
  -> lookup approved endpoint policy
  -> build and validate URI
  -> select per-dependency credentials
  -> create request with headers
  -> transport TLS + network egress enforcement
~~~

Sai:

~~~text
read arbitrary URL from user
  -> build client with shared Authorization
  -> automatically follow redirects
  -> "check response" afterward
~~~

Kiểm tra **sau khi nhận response** đã quá muộn để ngăn credential leak hoặc SSRF. Tương tự, một request log filter ở cuối luồng không thay thế việc chặn request trước transport.

### 18.3. URL có userinfo và query chứa bí mật

Ví dụ không được phép:

~~~text
https://user:password@inventory.example/api/stocks/SKU-42
https://inventory.example/api/stocks/SKU-42?token=secret
~~~

URI userinfo và query dễ xuất hiện trong logs/proxy access logs/trace attributes, crash reports hoặc analytics. Đưa credentials vào secret provider và HTTP header phù hợp; các URI được build từ dữ liệu nghiệp vụ đã validate. Nếu API dùng **pre-signed URL** có chữ ký trong query, coi URL đó là **capability secret** với scope, TTL và logging/redaction riêng, không trộn với token Inventory hoặc gửi qua redirect không được phép.

## 19. Outbound policy và retry, timeout, connection pooling

Đường gửi HTTP có thể trải qua:

~~~text
Business input validation
   ↓
Outbound URI/method policy
   ↓
Admission / concurrency budget
   ↓
DNS / proxy / connection pool acquisition
   ↓
TCP + TLS + endpoint identity
   ↓
HTTP request/response
   ↓
Redirect decision / retry decision / decode
~~~

Một request bị từ chối ngay ở policy không nên **thử mạng**, không cần chờ connect timeout, và không tự retry vì đây là lỗi cấu hình/quyền, không phải network glitch.

### 19.1. Các kết quả cần phân loại

| Kết quả | Nguồn | Có nên retry? |
| --- | --- | --- |
| `OUTBOUND_SCHEME_DENIED` | URI policy | **Không**; sửa config/input |
| `OUTBOUND_HOST_DENIED` | URI policy | **Không**; không tự thêm host vào allowlist |
| `OUTBOUND_PORT_DENIED` | URI policy | **Không**; điều tra port/proxy |
| `OUTBOUND_ROUTE_DENIED` | URI/method policy | **Không**; kiểm nghiệp vụ/API contract |
| `OUTBOUND_REDIRECT_DENIED` | Redirect policy | **Không** tự follow; xác minh Location |
| `DNS_ADDRESS_DENIED` | Egress resolver/proxy | **Không** bypass; điều tra DNS/route |
| `TLS_IDENTITY_FAILED` | TLS trust/SAN validation | **Không** retry mù hoặc tắt TLS |
| `CONNECT_TIMEOUT` | TCP/transport | Có thể bounded retry theo contract |
| `POOL_ACQUIRE_TIMEOUT` | Connection pool | Cân nhắc giảm tải/backoff, không mở pool vô hạn |
| HTTP 429/503 | Origin hoặc gateway | Tùy status/error contract và retry budget |
| HTTP 401/403 | AuthN/AuthZ | Không retry như network timeout |
| POST timeout sau khi server commit | Ambiguous business outcome | Cần idempotency key/đối soát |

Các error codes trên là **đề xuất của ứng dụng** dùng cho logging/exception mapping, không phải HTTP status codes chuẩn. Một policy-denied có thể được hệ thống API inbound trả 400/403/422 tùy threat model; nhưng **không được trả raw internal URL, token hoặc ruleset** cho caller không đáng tin.

### 19.2. Deadline phải bao mọi attempts và redirects

Ví dụ logical operation có deadline 3 giây, per-attempt response timeout 2 giây, retry tối đa 2 lần. Nếu không tính total deadline, một request với backoff có thể kéo dài vượt SLA. Với redirects được phép, mỗi hop cũng dùng chung deadline và concurrency budget, không reset đồng hồ tùy tiện.

~~~text
Operation deadline 3s
  Attempt 1: 0.8s network failure
  Backoff:   0.2s
  Attempt 2: 1.5s
  Remaining: 0.5s
  Không mở attempt 3 với 2s timeout mới
~~~

**Mọi retry phải tiếp tục qua same URI/route/egress policy.** Nếu error handler tạo URL backup từ body/proxy `Location` mà không được allowlist, nó đã tạo đường bypass bảo mật. Không mở rộng whitelist trong `catch (IOException)` chỉ để “cứu request”.

### 19.3. Connection reuse và DNS thay đổi

HTTP/1.1 keep-alive và HTTP/2 multiplexing có thể giữ kết nối TCP/TLS qua nhiều HTTP exchanges. Điều này ảnh hưởng:

- Không có DNS resolution mới cho mọi request nếu socket được tái sử dụng.
- Khi thay policy/truststore, một socket cũ có thể còn sống theo cấu hình/lifecycle.
- Nếu phát hiện một destination IP bị cấm hoặc CA compromise, cần **drain/close pool** tương ứng để enforce policy mới cho các connections tiếp theo.
- HTTP/2 một connection có thể phục vụ nhiều streams; số sockets không phản ánh số logical HTTP calls/tenants.
- Một pool dùng chung cho nhiều target hosts phải giữ đúng connection coalescing/security guarantees của HTTP engine; không tự coi “cùng IP” nghĩa là cùng origin hợp lệ.

Không tự quản lý socket bằng cách đổi URI host thành IP để “ép reuse” rồi bỏ TLS identity. Dùng connection provider/routing được thiết kế và kiểm thử.

### 19.4. Limits cho một outbound request

Một client được phép gọi đúng Inventory vẫn có thể gây DoS nếu caller gửi 100.000 SKUs hoặc bodies rất lớn. Policy nên có:

| Quota | Ví dụ kiểm soát |
| --- | --- |
| SKU/path segment length | 1–64 ký tự ASCII theo contract |
| Số items/batch | Giới hạn per operation và per tenant |
| Max concurrent Inventory calls | Bulkhead per instance + upstream quota |
| Request body bytes | Giới hạn khi xây/stream body |
| Response body bytes | Streaming bounded read/codec size |
| Redirect count | 0 theo mặc định; hữu hạn nếu business cần |
| Total operation deadline | Một deadline cho toàn retry/hop chain |
| Retry attempts/rate | Tối đa attempts và backoff/jitter |
| DNS resolution/egress | Chặn kết nối tới vùng không thuộc policy |

Những con số cụ thể phải lấy từ SLA, capacity và risk model của module. **Allowlist bảo vệ “đi đâu”, quotas bảo vệ “đi bao nhiêu”**; cả hai đều cần.

## 20. Logging, tracing và giám sát vi phạm outbound policy

Với security controls kiểu deny-by-default, khả năng giải thích **request nào bị chặn ở lớp nào** rất quan trọng để phân biệt bug config, customer error và hành vi đáng ngờ.

### 20.1. Structured log không chứa raw secret/URL nhạy cảm

~~~json
{
  "event": "outbound_request_denied",
  "service": "orders",
  "dependency": "inventory",
  "operation": "getStock",
  "reason": "OUTBOUND_ROUTE_DENIED",
  "attempt": 1,
  "routeTemplate": "/api/stocks/{sku}",
  "policyVersion": "inventory-egress-v4",
  "traceId": "trace-example-682"
}
~~~

Không log raw `Authorization`, API keys, query chứa signature, bearer token hoặc toàn bộ URL do attacker kiểm soát; nếu cần forensic URI mẫu, lưu vào kho audit truy cập hạn chế, có redaction, validation và retention riêng. Trong metrics, không đưa raw host do user cung cấp, SKU, URL/path đầy đủ hoặc request ID vào labels vì có thể tạo **cardinality explosion** và rò rỉ metadata.

### 20.2. Metrics và alarms

| Tín hiệu | Label hợp lý | Hành động khi tăng |
| --- | --- | --- |
| `outbound.policy.denied` | dependency, operation, reason | Tìm sai config hoặc nỗ lực bypass |
| `outbound.redirect.blocked` | dependency, hop category | Kiểm gateway/Location bất thường |
| `outbound.dns.denied` | dependency, network class | Kiểm DNS/egress misrouting |
| `outbound.tls.failures` | dependency, error class | Kiểm SAN/CA/proxy trust |
| `outbound.attempts` | dependency, route template, status group | Phát hiện retry amplification |
| `outbound.pool.pending` | dependency, pool alias | Phát hiện pool saturation |
| `outbound.rate_rejected` | dependency, tenant tier | Phát hiện abuse/quota vượt |
| `outbound.credential_scope_violation` | credential alias, dependency | Incident potential, cần điều tra |
| `outbound.policy.change` | policy version, approver alias | Audit thay đổi allowlist |

Một spike `OUTBOUND_HOST_DENIED` sau deploy có thể do hostname mới chưa được approve; một spike đến từ cùng tenant với nhiều URL bất thường có thể là thử SSRF. Không tự động “mở rộng allowlist cho hết lỗi” vì metrics tăng. Mọi thay đổi policy phải có kiểm tra ownership, DNS, TLS và rollback.

### 20.3. Fail closed nhưng trả lỗi có thể vận hành

Đối với caller nội bộ được xác thực, có thể trả business code `DEPENDENCY_ENDPOINT_DENIED` để team cấu hình xử lý. Đối với user bên ngoài, có thể trả thông báo chung “yêu cầu không hợp lệ” thay vì tiết lộ hostname, CIDR hoặc path nội bộ. Log an toàn giữ `traceId`/`policyVersion` giúp điều tra mà không lộ cấu hình bảo mật ra giao diện công khai.

## 21. Unit tests: chứng minh sai URL bị chặn trước HTTP I/O

Bài test policy phải khẳng định **cả hai chiều**: các requests hợp lệ được cho phép và các biến thể có nguy cơ bypass bị từ chối. Chỉ test `getStock("SKU-42")` trả 200 chưa chứng minh đường dẫn admin, host lạ và port khác bị chặn.

### 21.1. JUnit 5: kiểm URI đúng

~~~java
import java.net.URI;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InventoryOutboundPolicyTest {
    @Test
    void acceptsOnlyTheApprovedGetRoute() {
        URI allowed = URI.create(
                "https://inventory.example/api/stocks/SKU-42");

        assertEquals(allowed,
                InventoryOutboundPolicy.requireAllowed(
                        allowed, "GET"));
    }

    @Test
    void acceptsExplicitDefaultHttpsPort() {
        URI allowed = URI.create(
                "https://inventory.example:443/api/stocks/SKU_42");

        assertEquals(allowed,
                InventoryOutboundPolicy.requireAllowed(
                        allowed, "GET"));
    }

    @Test
    void rejectsMethodMismatch() {
        URI uri = URI.create(
                "https://inventory.example/api/stocks/SKU-42");

        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        uri, "POST"));
    }

    @Test
    void permitsReservationOnlyForPost() {
        URI uri = URI.create(
                "https://inventory.example/api/reservations");

        assertEquals(uri,
                InventoryOutboundPolicy.requireAllowed(
                        uri, "POST"));
        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        uri, "GET"));
    }
}
~~~

Nếu dùng package khác, cần import `InventoryOutboundPolicy` và thêm JUnit dependencies. Những test này **không kết nối mạng**; chúng xác minh đúng logic của class policy ở mục 9.

### 21.2. JUnit parameterized: nhiều biến thể URI bị chặn

~~~java
import java.net.URI;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class DeniedOutboundUriTest {
    @ParameterizedTest
    @ValueSource(strings = {
            "http://inventory.example/api/stocks/SKU-42",
            "file:///etc/passwd",
            "https://unknown.example/api/stocks/SKU-42",
            "https://inventory.example.evil.example/api/stocks/SKU-42",
            "https://inventory.example@unknown.example/api/stocks/SKU-42",
            "https://inventory.example:8443/api/stocks/SKU-42",
            "https://inventory.example./api/stocks/SKU-42",
            "https://127.0.0.1/api/stocks/SKU-42",
            "https://inventory.example/admin",
            "https://inventory.example/api/stocks/../admin",
            "https://inventory.example/api/stocks/%2e%2e/admin",
            "https://inventory.example/api/stocks/SKU-42%2Fadmin",
            "https://inventory.example/api/stocks/SKU-42;debug=true",
            "https://inventory.example/api/stocks/SKU-42?debug=true",
            "https://inventory.example/api/stocks/SKU-42#fragment",
            "/api/stocks/SKU-42"
    })
    void blocksUriNotInContract(String rawUrl) {
        URI candidate = URI.create(rawUrl);
        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        candidate, "GET"));
    }
}
~~~

**Chủ đích của test:** từ chối URL *có thể hợp lệ về cú pháp* nhưng không thuộc contract; test không gửi bất kỳ request nào tới các URL trong data set. Một URL **malformed** có thể khiến `URI.create` ném `IllegalArgumentException` trước khi vào policy; tầng nhận request cũng phải phân loại/reject trường hợp này thay vì trả 500 hoặc tự sửa URL. Bổ sung test với raw control characters, malformed percent triplets, IPv6 literals và Unicode confusables theo các parser thực tế được chọn.

### 21.3. Test WebClient filter thực sự không gọi transport

Có thể thay `ExchangeFunction` bằng một spy **không kết nối mạng**, rồi xác minh filter chặn request trước khi spy được gọi:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WebClientOutboundFilterTest {
    @Test
    void deniedOriginNeverReachesExchangeFunction() {
        AtomicInteger exchanges = new AtomicInteger();

        ExchangeFunction spy = request -> {
            exchanges.incrementAndGet();
            return Mono.just(
                    ClientResponse.create(HttpStatus.OK)
                            .body("unused")
                            .build());
        };

        WebClient client = WebClient.builder()
                .exchangeFunction(spy)
                .filter((request, next) -> {
                    try {
                        InventoryOutboundPolicy.requireAllowed(
                                request.url(),
                                request.method().name());
                    } catch (SecurityException denied) {
                        return Mono.error(denied);
                    }
                    return next.exchange(request);
                })
                .build();

        StepVerifier.create(
                client.get()
                        .uri("https://unknown.example/api/stocks/SKU-42")
                        .retrieve()
                        .bodyToMono(String.class))
                .expectError(SecurityException.class)
                .verify();

        assertEquals(0, exchanges.get());
    }
}
~~~

Kết quả mong đợi: `exchanges == 0`. Test này chứng minh WebClient **filter từ chối trước ExchangeFunction**. Nó **không chứng minh** Reactor Netty thực sự không follow redirects hoặc egress firewall đang chặn IP; các kiểm soát đó cần integration tests riêng.

### 21.4. Test "không làm gì" quan trọng hơn chỉ assert exception

Đối với một request bị từ chối:

- Assert **không có DNS/network I/O** từ gateway khi policy chặn URI ở tầng app (có thể dùng spy transport).
- Assert không có `Authorization` được ghi vào logs hoặc response lỗi.
- Assert không có retry/resubscribe của một request bị từ chối.
- Assert không có secret provider lookup không cần thiết trước khi xác minh đích.
- Assert không có business DB mutation hoặc downstream side effect ngoài scope.

Một test chỉ bắt được `SecurityException` sau khi HTTP request **đã được gửi** là test thất bại về mặt phòng vệ.

## 22. Integration tests: redirect, DNS, proxy và TLS qua network thật

Các tests sau nên chạy ở **môi trường cô lập** với mock servers, resolver/proxy có kiểm soát, không dùng production service và không gửi request tới nội bộ của bên thứ ba. Có thể dùng MockWebServer, WireMock, Jetty, Toxiproxy, JDK `HttpServer` hoặc egress proxy test theo stack đã chọn.

### 22.1. Vì sao cần policy có thể cấu hình cho test?

`InventoryOutboundPolicy` ở mục 9 cố định `inventory.example:443`. Một `MockWebServer` thường bind `localhost:<ephemeral-port>`, nên **không thể** kết nối qua policy production không thay đổi và kết luận test đã pass. Có hai cách:

1. Xây `OutboundPolicy` nhận một **trusted immutable endpoint specification** từ cấu hình quản trị; test inject `https://localhost:<test-port>` cùng certificate có SAN hợp lệ, production inject `https://inventory.example:443`. Phần **logic** allowlist/route không đổi.
2. Dùng DNS/route mapping trong lab để hostname logic `inventory.example` resolve tới server test mà vẫn giữ TLS certificate SAN của `inventory.example`, không tắt hostname verification.

Không hard-code thêm `localhost:*` vào allowlist production chỉ để test dễ hơn; đừng chấp nhận mọi port khi `testMode=true` xuất hiện trong HTTP request từ người dùng.

### 22.2. Hai servers để chứng minh không forward token qua redirect

~~~mermaid
sequenceDiagram
    participant C as Orders test client
    participant A as Allowed HTTPS server A
    participant B as Untrusted HTTPS server B
    C->>A: GET /api/stocks/SKU-42 + test token
    A-->>C: 302 Location: https://B/collect
    Note over C: Redirect disabled / origin re-validation
    C--xB: Không tạo request sang B
    Note over B: received requests = 0
~~~

**Test procedure:**

1. Tạo A và B có TLS certificates test và hostname tương ứng; hoặc thực hiện test redirect routing trong mạng sandbox.
2. A trả `302 Location` trỏ tới B.
3. Client dùng redirect policy như production.
4. Assert **B nhận 0 requests** nếu policy cấm redirect; tối thiểu tuyệt đối không có `Authorization` nếu business cho phép B.
5. Lặp với `301/303/307/308`, redirect xuống HTTP, port khác và relative redirect sang path admin.
6. Test response status/exception không chứa raw `Location` nhạy cảm hoặc token trong logs.

Không khẳng định thành công chỉ dựa trên `assertThrows`: request có thể đã tới B trước khi exception được ném nếu kiểm tra đặt sai chỗ.

### 22.3. DNS rebinding trong lab

Dựng resolver test có thể trả địa chỉ **A** lúc validate và **B** lúc HTTP engine resolve, hoặc một egress proxy có test hook cho connect-time policy. Kỳ vọng:

- Chỉ dùng `getAllByName` rồi `send` riêng sẽ **không được coi là bảo vệ đủ**.
- Lớp egress có thể từ chối IP B nếu B không thuộc CIDR được phép.
- Cả A/AAAA đều được xét; việc thử IPv6 không được bypass rule IPv4.
- Nếu cả A/B là các endpoint Inventory hợp lệ, kết nối qua đúng TLS identity vẫn được phép.
- Nếu egress không có đường dẫn để chặn IP thật ở connect time, test phải **đánh dấu gap** chứ không báo PASS giả.

DNS caching/JVM resolution và network proxies có thể khiến test nondeterministic. Phải kiểm soát resolver, cache, TTL và transport để biết bước nào thực sự resolve. Không cần truy cập metadata cloud hoặc địa chỉ link-local thật để chứng minh policy; dùng mocks/local network isolation.

### 22.4. TLS/proxy integration tests

| Điều kiện | Kỳ vọng |
| --- | --- |
| Đúng host/route, certificate chain và SAN | Request được gửi, response 200 hợp lệ |
| Đúng host/route nhưng cert của host khác | TLS hostname validation fail |
| CA không nằm trong truststore | TLS PKIX path validation fail |
| Proxy CONNECT target nằm ngoài allowlist | Egress proxy từ chối trước tunnel |
| Corporate TLS inspection với CA đã được phép | Theo trust boundary policy được công bố |
| Corporate proxy dùng CA không được phép | TLS validation fail |
| Proxy 407 | Không nhầm origin credentials với proxy credentials |
| Gateway rewrite sang backend ngoài route | Route/service policy phát hiện hoặc upstream auth chặn |
| Service discovery trả instance ngoài approved network | Egress/identity policy chặn |
| 401/403 từ Inventory | Phân loại auth, không “bypass” host/route check |

### 22.5. Ma trận test tổng hợp

| # | Input/condition | Kỳ vọng chính |
| --- | --- | --- |
| 1 | `GET https://inventory.example:443/api/stocks/SKU-42` | Cho phép |
| 2 | `GET http://inventory.example/...` | Deny scheme |
| 3 | `GET https://unknown.example/...` | Deny host |
| 4 | `GET https://inventory.example.evil.example/...` | Deny host |
| 5 | Userinfo `inventory.example@unknown.example` | Deny host/userinfo |
| 6 | `:8443` thay `:443` | Deny port |
| 7 | Path `/admin` / `/actuator/env` | Deny route |
| 8 | `POST /api/stocks/SKU-42` | Deny method |
| 9 | Percent-encoded slash/dot/semicolon | Deny raw path |
| 10 | Query/fragment trên GET stock | Deny URI extras |
| 11 | Malformed URI và Unicode confusable host | Reject, không send |
| 12 | Scheme `file:`/`gopher:`/relative URL | Deny scheme |
| 13 | HTTPS → HTTP redirect | Không follow |
| 14 | HTTPS → host lạ redirect | Không forward token |
| 15 | HTTPS → cùng host nhưng path admin | Không follow/route violation |
| 16 | DNS trả loopback/link-local ngoài policy | Chặn tại egress connect |
| 17 | DNS trả public + IPv6 private | Không bypass qua address thứ hai |
| 18 | HTTP client dùng alternate proxy | Proxy scope/egress policy vẫn enforce |
| 19 | TLS SAN sai | TLS fail closed |
| 20 | HTTP 401/503 từ đúng Inventory | Xử lý status; không mở rộng allowlist |
| 21 | 100 requests policy denied | Không có network I/O/secret leakage |
| 22 | 100 previews hợp lệ với bulkhead | Quota không bị bypass |
| 23 | Đổi policy version trong khi pool có connections | Policy mới có chiến lược drain/recreate |
| 24 | User có quyền đọc Inventory nhưng không quyền ghi | POST denied bởi business/auth policy |
| 25 | Retry qua một URL backup chưa được đăng ký | Deny, không tự thêm host |

**Tiêu chí kiểm thử quan trọng:** phân biệt *policy layer PASS* với *network layer PASS*. Một unit test Spring filter không thể chứng minh firewall default-deny; một firewall chặn metadata không chứng minh path admin đã được chặn trong ứng dụng.

## 23. Bài thực hành: xây InventoryGateway không nhận URL tùy ý

### 23.1. Mục tiêu

Viết một `InventoryGateway` nhận `sku` và `reservation request`, nhưng **không expose method nhận raw URL**. HTTP client chỉ được:

~~~text
GET  https://inventory.example:443/api/stocks/{sku}
POST https://inventory.example:443/api/reservations
~~~

Trong đó:

- `sku`: 1–64 ký tự, chỉ `A-Z a-z 0-9 _ -`.
- POST body theo schema reservation được server quy định; không nhận arbitrarily large payloads.
- `Authorization` cho Inventory chỉ được gắn với đúng hostname/operation và principal đã kiểm tra.
- HTTPS truststore, SAN/hostname verification bắt buộc.
- Redirect = disabled.
- Có connect/response/deadline và max concurrency/response size phù hợp.
- Egress policy chỉ cho route kết nối đã phê duyệt; không có network access trực tiếp tới các vùng ngoài scope.
- POST có idempotency key theo server contract khi cần retry an toàn.

### 23.2. Chính sách cấu hình mẫu

Một mô tả contract để team review (đây **không** phải Spring Boot property chuẩn):

~~~yaml
outboundSecurity:
  inventory:
    scheme: https
    allowedHosts:
      - inventory.example
    allowedPorts:
      - 443
    allowedOperations:
      - method: GET
        route: /api/stocks/{sku}
        queryPolicy: none
      - method: POST
        route: /api/reservations
        queryPolicy: none
    redirectPolicy: deny
    rejectUserInfo: true
    rejectFragment: true
    credentialsAlias: inventory-service-credential
    tlsTrustAlias: inventory-ca-bundle
    egressPolicyAlias: inventory-approved-network
    totalDeadlineMs: 3000
~~~

Không đặt **token/password thực** trong file cấu hình trên. `credentialsAlias` và `tlsTrustAlias` là tên tham chiếu tới secret/trust material được phân phối riêng, có rotation và permissions. Config chỉ có hiệu lực khi application **bind, validate và enforce** các trường; ghi YAML mà không có enforcement trong code/transport/network không tự ngăn SSRF.

### 23.3. Chặng A — Xây gateway từ structured inputs

Thực hiện:

1. Chọn dependency bằng tên/operation enum từ code, không cho user truyền host.
2. Validate `sku` trước khi build URI.
3. Build URI từ base origin do ứng dụng quản trị và route template.
4. Chạy `InventoryOutboundPolicy.requireAllowed(...)` trước khi thêm credentials.
5. Cấu hình JDK `Redirect.NEVER` hoặc Reactor Netty `followRedirect(false)` theo HTTP engine.
6. Đọc DTO thành công, xử lý lỗi 4xx/5xx/transport riêng.
7. Không dùng một `HttpClient` đã cấu hình Inventory Authorization để gửi arbitrary URL.

**Câu hỏi cần tự trả lời:** một URI tuyệt đối có thể lọt vào method `RestClient.get().uri(...)` hoặc `WebClient.get().uri(...)` qua một code path khác không? Nếu có, filter/interceptor cuối và egress policy có chặn được không?

### 23.4. Chặng B — Đối chiếu URI parser và route policy

Chuẩn bị một test corpus gồm:

~~~text
# Approved
https://inventory.example/api/stocks/SKU-42
https://inventory.example:443/api/stocks/SKU_42

# Scheme/host/port
http://inventory.example/api/stocks/SKU-42
https://unknown.example/api/stocks/SKU-42
https://inventory.example.evil.example/api/stocks/SKU-42
https://inventory.example@unknown.example/api/stocks/SKU-42
https://inventory.example:8443/api/stocks/SKU-42

# Path/query/fragment
https://inventory.example/admin
https://inventory.example/api/stocks/../admin
https://inventory.example/api/stocks/%2e%2e/admin
https://inventory.example/api/stocks/SKU-42%2fadmin
https://inventory.example/api/stocks/SKU-42?debug=true
https://inventory.example/api/stocks/SKU-42#fragment
~~~

Các URL nằm trong code fence này **chỉ là dữ liệu kiểm thử offline**, không phải danh sách endpoint nên thử kết nối ngoài đời. Assert số network calls khi denied bằng **0** ở application policy test.

### 23.5. Chặng C — Kiểm soát DNS và egress

Dùng một resolver test có chủ đích hoặc egress proxy test:

- Allow `inventory.example` khi nó resolve vào **approved test network**.
- Deny request khi IP đã resolve nằm ngoài allowed network.
- Thử đổi DNS giữa validation và connect; xác minh **connect-time policy** chặn IP mới.
- Thử cả IPv4 và IPv6.
- Thử egress proxy yêu cầu CONNECT đúng host/443; CONNECT tới host/port khác bị từ chối.
- Thử credential scope khi bị redirect tới host khác; host mới không nhận Inventory token.

Nếu tổ chức không cho quyền cấu hình sandbox egress/firewall, ghi nhận rõ **bằng chứng chưa có** và mô tả control cần team platform triển khai; không tự đánh dấu “DNS rebinding protected” vì một unit test hostname đã pass.

### 23.6. Chặng D — Mô phỏng lỗi mạng và tải

Các fault cần có:

| Fault | Kỳ vọng client |
| --- | --- |
| URI bị policy từ chối | Không gọi network, không retry, không log raw secret |
| DNS không resolve | Lỗi transport có phân loại, có total deadline |
| DNS trả IP ngoài policy | Egress deny, không tự fallback |
| TLS cert sai SAN | Handshake fail, không disable verification |
| HTTP 302 Location host lạ | Không follow, không leak Authorization |
| HTTP 401/403 | Phân loại auth/authz, không đổi host |
| HTTP 429/503 | Retry hữu hạn chỉ nếu contract cho phép |
| Body response rất lớn | Chặn/stream có quota, release resource |
| 100 requests song song | Bulkhead và pool giới hạn, không mở unbounded |
| POST commit rồi network reset | Outcome UNKNOWN; retry cùng idempotency key hoặc đối soát |

Chú ý **bảo vệ correctness**: 401 không phải DNS error; 503 không có nghĩa host khác được quyền nhận token; cancellation không chứng minh POST đã rollback.

### 23.7. Mẫu báo cáo và nghiệm thu

| Mục | Giá trị cần thu thập |
| --- | --- |
| Java/Spring/HTTP engine version | *(điền)* |
| Endpoint policy version và owner | *(điền)* |
| Allowed scheme/hosts/effective ports | *(điền)* |
| Allowed method/route templates | *(điền)* |
| URI canonicalization decisions | *(điền)* |
| Redirect policy và max hops | *(điền)* |
| DNS/egress implementation và IP ownership | *(điền)* |
| TLS/credentials scope | *(điền)* |
| Policy denied test pass count | *(đếm)* |
| Network requests emitted khi deny | **0** |
| Leaked Authorization tới host không phép | **0** |
| DNS rebinding connect-time test | PASS/FAIL/not verified |
| SSL SAN mismatch test | PASS/FAIL |
| 302 cross-origin test | PASS/FAIL |
| p95/p99 latency & max in-flight | *(đo)* |
| Gaps còn lại | *(ghi rõ và owner)* |

**Một bài thực hành đạt** phải có bằng chứng policy mặc định từ chối, URI/method/route được kiểm tại đúng điểm gửi, credentials không vượt scope, HTTP engine không follow redirects trái phép, và egress layer ngăn IP không được duyệt tại kết nối. Không xem một request GET 200 là đủ để chứng minh security.

## 24. Anti-patterns và checklist code review

| Anti-pattern | Hậu quả | Sửa |
| --- | --- | --- |
| Nhận `targetUrl` trực tiếp từ user | SSRF tới hosts/IPs nội bộ | Nhận structured business identifiers và dùng fixed base origins |
| `url.startsWith("https://inventory.example")` | Cho qua hostname có prefix giống | Parse URI, exact canonical host |
| Dùng `contains("inventory.example")` | Userinfo/path/query có thể chứa chuỗi đó | Chỉ dùng `URI.getHost()` sau parser/validation |
| Chỉ kiểm URL scheme là HTTPS | HTTPS host lạ vẫn nhận request/secret | Kiểm host/port/path/method và TLS |
| Chỉ kiểm host không kiểm path | Gọi admin/debug trên đúng service | Route allowlist và server authorization |
| Chỉ kiểm port 443 | Gọi HTTPS trên máy chủ khác | Origin chính xác + network IP policy |
| Cho cả `http` để "fallback" | Leak Basic/Bearer, mất confidentiality | Fail closed, sửa TLS |
| Tự động follow mọi 302 | Có thể chuyển host/path/port/credential | Disable hoặc revalidate từng hop |
| Đổi URL sang resolved IP rồi tắt hostname check | Mất xác thực TLS server | Preserve logical hostname/SNI/PKIX khi pin IP |
| Validate DNS ở T1, HTTP engine resolve lại T2 | TOCTOU/rebinding | Enforce final IP tại connect time |
| Chỉ nhìn IPv4 A record | Bypass qua IPv6 AAAA | Kiểm đầy đủ addresses/egress stack |
| Block riêng `169.254.169.254` | Bỏ sót private/IPv6/other metadata | Default-deny egress đúng môi trường |
| Cấm toàn bộ RFC1918 dù Inventory nội bộ nằm ở đó | Mất chức năng hợp lệ | Approved service CIDRs, identity và network policy |
| Trust-all TLS cert để gọi IP nội bộ | MITM/credential leak | CA/truststore/SAN đúng |
| Dùng raw URL string rồi decode nhiều lần | Confused parser/traversal | Parse components trước, encoding policy nhất quán |
| Dùng `path.startsWith("/api/stocks")` | Route admin hoặc traversal lọt | Match exact route template với bounded variables |
| Dùng một global bearer token cho mọi WebClient | Credential spill cross-service/tenant | Per-dependency token scope và separate clients |
| Cho caller truyền HTTP method bất kỳ | Gửi DELETE/POST ngoài quyền | Operation enum + method allowlist |
| Cấu hình allowlist dựa vào inbound `Host` | Host header injection | Trusted service configuration |
| Kỳ vọng `baseUrl` không thể bị override | Absolute URI vẫn có thể thay target | Gateway method + filter/interceptor + egress |
| Chỉ dựa vào app filter nhưng proxy có đường bypass | Network policy không được enforce | Egress firewall/proxy + direct-egress deny |
| Retry security deny hoặc TLS mismatch | Retry storm, có thể dẫn đến bypass | Không retry policy failures |
| Cho mọi query keys/values tùy ý | Thay nghiệp vụ hoặc route backend | Structured query params, exact set |
| Ghi raw URL/Authorization vào metrics | Lộ secrets/cardinality explosion | Route template, dependency alias, reason code |
| Test chỉ assert exception | Request có thể đã gửi trước khi ném | Assert HTTP transport/target nhận **0** requests |
| Chạy egress tests trên production metadata IP | Rủi ro gây truy cập ngoài ý muốn | Mô phỏng bằng sandbox/dummy endpoints |
| Mở rule egress toàn mạng vì một integration fail | Phá trust boundary | Investigate, approve service-specific rule |

### 24.1. Checklist rà soát trước release

- [ ] API chỉ nhận resource identifiers/operation names, không chấp nhận arbitrary URL khi không cần.
- [ ] Exact scheme `https`, canonical hostname, effective port được giới hạn theo dependency.
- [ ] Userinfo, fragment, path encodings và query ngoài contract bị từ chối.
- [ ] Method và route templates được kiểm tra theo quyền của ứng dụng.
- [ ] Redirect auto-follow bị tắt hoặc từng hop được validate và credential scope được đánh giá lại.
- [ ] DNS rebinding/TOCTOU có lớp bảo vệ **ở actual connection**, không chỉ pre-resolution.
- [ ] IPv4/IPv6, private/internal networks, cloud metadata và proxy CONNECT được xử lý theo policy.
- [ ] TLS certificate SAN/CA trust đúng dependency; không trust-all/disable hostname validation.
- [ ] Credentials chỉ được chọn sau khi xác nhận destination/operation, không forward inbound tokens tùy tiện.
- [ ] Query/body size, concurrency, response size và retry/deadline có quota.
- [ ] Cấu hình policy có owner, review, version, tests và rollback.
- [ ] Unit tests negative chứng minh **zero outbound calls** với denied URLs.
- [ ] Integration tests redirect/DNS/TLS/proxy/egress thực tế không bị bypass.
- [ ] Logs/metrics redaction và alert `OUTBOUND_*_DENIED` được kiểm chứng.
- [ ] Upstream vẫn thực hiện authorization/idempotency, không tin client allowlist là đủ.

### 24.2. Khi thay đổi allowlist trong production

Một yêu cầu “mở thêm `api.inventory.example:8443`” cần đủ bằng chứng:

1. Tài khoản/team chịu trách nhiệm hostname và chứng minh DNS ownership.
2. Endpoint sử dụng scheme/TLS/certificate identity nào, có proxy/ingress termination không.
3. Port 8443 thuộc service được phê duyệt, không phải admin/debug port.
4. Operation và route cụ thể nào cần truy cập; không mở `/**`.
5. Auth token mới hay cũ được phép dùng; scope/least privilege.
6. Egress IP/CIDR hoặc proxy CONNECT enforcement cần cập nhật gì.
7. Tác động tới retries/pool/deadline/metrics, canary tests và rollback.

Nếu thiếu một thông tin quan trọng, giữ **deny-by-default** và làm rõ thay vì tự động cho phép toàn host/network. Mở rộng chính sách là một hành động quản trị security boundary, cần kiểm soát như thay đổi firewall.

## 25. Câu hỏi tự kiểm tra

1. SSRF là gì, và vì sao HTTP client có quyền gọi Inventory có thể bị lạm dụng nếu nhận URL từ user?
2. Vì sao `https://` là điều kiện cần nhưng **chưa đủ** để gọi outbound an toàn?
3. Phân biệt `scheme`, `host`, `port`, `path`, `query`, `fragment` và `userinfo` của RFC 3986.
4. Vì sao `url.startsWith("https://inventory.example")` không bảo đảm host thực là `inventory.example`?
5. `https://inventory.example@unknown.example/path` có hostname nào?
6. So `host.contains(...)` khác gì so exact canonical hostname?
7. Một IPv4 literal `127.0.0.1` và IPv6 literal `[::1]` liên quan tới những trust boundaries nào?
8. Nếu Inventory thực sự chạy ở private IP, có nên chặn tất cả `10.0.0.0/8` hoặc `192.168.0.0/16` hay không?
9. DNS A và AAAA records có thể khiến một kiểm tra IPv4-only bị bypass thế nào?
10. Vì sao hostname allowlist **không** tự bảo vệ DNS rebinding?
11. Vì sao gọi `InetAddress.getAllByName(host)` trước `HttpClient.send(uri)` không bảo đảm connection sẽ đi tới đúng IP đã kiểm tra?
12. Nếu kết nối TCP tới IP đã duyệt nhưng dùng URL IP và tắt TLS hostname verification, chính sách có còn an toàn không?
13. URI `https://inventory.example:443` và `https://inventory.example` có cùng effective HTTPS port không?
14. Vì sao `inventory.example:8443` có thể là dịch vụ khác dù hostname giống nhau?
15. Một egress proxy dùng CONNECT phải kiểm những thông tin gì ngoài socket port tới chính proxy?
16. Vì sao chỉ allowlist origin không cho phép tự do `GET /admin` hoặc `POST /api/stocks/reset`?
17. `path.startsWith("/api/stocks")` có những rủi ro gì với dot segments và encoded path separators?
18. Vì sao RFC 3986 yêu cầu tách các thành phần URI trước khi percent-decode?
19. `%2e%2e`, `%2f`, `%25` có thể gây ra sự khác nhau nào giữa parser/transport/upstream?
20. Vì sao bài học chọn **từ chối toàn bộ percent-encoding** trong raw path của route stock, và vì sao đó không phải luật chung cho mọi API?
21. Vì sao structured SKU enum/regex tốt hơn nhận một raw path hoặc raw query string?
22. Để pricing nhận `currency`, nên dùng enum ở input hay nhận toàn bộ query từ user?
23. `URI.getHost()` trả `null` có nên được coi là hostname hợp lệ không?
24. Tại sao policy phải kiểm cả HTTP method ngoài URI?
25. Khi nào một `POST /api/reservations` đúng route vẫn có thể là thao tác không được phép?
26. Vì sao không được forward Bearer token inbound sang mọi downstream hosts?
27. Vì sao `RestClient.baseUrl(...)` không tự đảm bảo caller không thể dùng absolute URI?
28. `ClientHttpRequestInterceptor` kiểm URI ở thời điểm nào và vì sao vẫn cần khóa redirect ở underlying request factory?
29. `ExchangeFilterFunction` của WebClient có thể chặn gì, và không thể chặn gì nếu DNS/proxy chuyển đích ở tầng transport?
30. Vì sao không gọi `block()` hoặc thao tác DNS blocking trong WebClient filter chạy trên event loop?
31. Reactor Netty `followRedirect(false)` khác gì với việc chỉ kiểm original URI?
32. Khi một server trả `302 Location` tới host lạ, cách nào chứng minh credential không bị gửi?
33. Redirect `307/308` có những rủi ro gì nếu request ban đầu là POST có side effect?
34. HTTP `304 Not Modified` có phải một redirect cần follow `Location` không?
35. Egress firewall chỉ có CIDR/port có thể tự giới hạn HTTP path `/api/stocks/{sku}` không?
36. Khi URL do user cung cấp phải được fetch thật, cần những lớp sandbox nào ngoài host checks?
37. Proxy TLS inspection thay đổi điều gì trong trust boundary và certificate issuer mà client nhìn thấy?
38. Nếu service discovery đăng ký một instance sai IP/port, hostname allowlist của business layer có đủ để bảo vệ không?
39. Vì sao nhận `X-Forwarded-Host` từ inbound request để tạo URL outbound là nguy hiểm?
40. Một policy-denied error có nên được retry như HTTP 503? Vì sao?
41. Khi thay đổi egress policy trong khi pool giữ HTTP/2 connections, điều gì cần xem xét?
42. Vì sao `BodyHandlers.ofString()` hoặc `collectList()` với unbounded response có thể gây vấn đề resource dù URI đã được phép?
43. Một unit test `assertThrows(SecurityException)` chứng minh được gì; cần assert thêm gì để xác nhận không có network I/O?
44. Vì sao test DNS rebinding trên chính DNS resolver/firewall của production không phù hợp?
45. Với MockWebServer trên `localhost:<random port>`, vì sao policy cứng `inventory.example:443` không thể được test như thể same config?
46. Vai trò riêng của JUnit unit test, HTTP integration test, TLS negative test và egress proxy test là gì?
47. Vì sao logging raw blocked URL hoặc Authorization vào metric label có nguy cơ bảo mật/vận hành?
48. Một thay đổi allowlist hợp lệ cần được review những thông tin nào về owner, TLS, path, port và credentials?
49. Khi nào nên dùng allowlist exact domains và khi nào cần egress architecture cho URL fetcher mở?
50. Những điều gì vẫn phải do **upstream server** kiểm tra dù HTTP client đã thực thi đủ outbound policy?

## 26. Tài liệu tham khảo chính thức

- [OWASP — Server-Side Request Forgery (SSRF) Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): defense in depth, allowlisting, redirects, DNS/IP/routing, network controls và cloud metadata.
- [OWASP Top 10:2021 — A10 Server-Side Request Forgery](https://owasp.org/Top10/A10_2021-Server-Side_Request_Forgery_%28SSRF%29/): rủi ro SSRF, schema/port/destination allowlist và network isolation.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): scheme, authority/userinfo, path, query, fragment, percent-encoding, normalization và cảnh báo parser differences.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, effective request URI, responses, redirects và idempotency.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): xác minh server identity bằng SAN, DNS/IP/URI identifiers và hostname matching.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 ranges, cần hiểu khi xây network egress policy.
- [RFC 4291 — IP Version 6 Addressing Architecture](https://www.rfc-editor.org/rfc/rfc4291): IPv6 address classes và biểu diễn địa chỉ.
- [JDK 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): phân tích raw authority/host/path/query, normalize và resolve.
- [JDK 21 — java.net.IDN](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/IDN.html): IDNA conversion sang ASCII, cần dùng với chính sách hostname có chủ đích.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, redirects, proxy, TLS và connection reuse.
- [JDK 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL` và `ALWAYS`, quan trọng với endpoint allowlist.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, URI builder, request interceptors và status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive requests, ExchangeFilterFunction, HTTP connector và status handling.
- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): intercept/validate ClientRequest trước exchange.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): redirects, connection pooling, TLS, HTTP proxy và timeouts.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): declarative HTTP client, URL configuration, request interceptors và underlying transport.
- [OkHttp — OkHttpClient API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/): client configuration, redirects, interceptors, DNS và proxy.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): validation theo business syntax, normalization và xử lý input không đáng tin.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): certificate/hostname verification và bảo vệ kênh HTTPS.

**Kết luận:** Một HTTP client an toàn không chỉ cần timeout, connection pooling hay HTTPS. Nó phải giới hạn **scheme, exact host, effective port và đúng method/path/query theo từng outbound operation**, xây URI từ dữ liệu nghiệp vụ có cấu trúc, tránh parser confusion và **từ chối theo mặc định**. Redirect, DNS rebinding, proxy và service discovery có thể đổi đích thực tế sau khi kiểm tra URI, vì vậy cần thêm transport configuration, TLS server identity và **connect-time egress enforcement**. Credentials chỉ được gửi tới dependency được phép, và toàn bộ chính sách phải được chứng minh bằng **negative tests đo không có network request/secret leak**, chứ không chỉ bằng một GET 200 thành công.
