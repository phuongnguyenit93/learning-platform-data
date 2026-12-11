# Basic Authentication và yêu cầu bảo vệ kênh truyền

Một dịch vụ Orders gọi Inventory API để kiểm tra số lượng còn hàng. API này dùng **HTTP Basic Authentication**: mỗi HTTP request mang một cặp *username/password* được biểu diễn dưới dạng `Authorization: Basic ...`. Chỉ cần một proxy ghi nhầm header, một lần redirect sang host không đáng tin, hoặc một đoạn kết nối HTTP không mã hóa, credential có thể bị lộ và dùng lại để truy cập dịch vụ. Do đó **Basic Authentication phải đi cùng bảo vệ kênh truyền, kiểm soát nơi gửi credential và quản lý bí mật đúng vòng đời**.

Bài thuộc chương **Xác thực** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo mục tiêu thiết kế HTTP client tin cậy — URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối và quan sát tình huống mạng bất thường — ta sẽ phân tích RFC 7617, luồng `401/WWW-Authenticate`, cách mã hóa credential, HTTPS/TLS, rủi ro proxy/redirect, và cấu hình với JDK HttpClient, Spring RestClient/WebClient, OkHttp và Spring Security. Cuối bài có ma trận kiểm thử và bài thực hành xây HTTP client không làm rò rỉ thông tin xác thực.

> **Nguyên tắc:** Base64 **không phải mã hóa bảo mật**. Basic chuyển một bí mật có thể sử dụng lại qua từng request; chỉ dùng trên **kết nối HTTPS được xác minh hợp lệ**, trong phạm vi host/quyền được cho phép, và không ghi credential vào log, URL hoặc công cụ giám sát.

Trong các ví dụ, `https://inventory.example` là domain giả định, `orders-client` và password `demo-only-password` chỉ dùng trong môi trường học tập. Không sao chép password mẫu vào cấu hình production.

## 1. Luồng HTTP Basic Authentication nhìn từ một HTTP client

Ví dụ client chưa gửi credential:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
~~~

Server yêu cầu xác thực:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
~~~

Sau khi chọn đúng tài khoản được cấp quyền, client gửi request với Basic credentials:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Basic <base64-of-username-colon-password>
~~~

Server xác minh username/password và quyền đọc kho, sau đó có thể phản hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"sku":"SKU-42","available":7}
~~~

Các khối HTTP ở đây mô tả **thông điệp ứng dụng**. Trong thực tế, tất cả thông điệp chứa credential phải chạy qua **TLS đã kiểm chứng**; ví dụ không hiển thị bản ghi TLS trên đường truyền. `<base64-of-username-colon-password>` là chỗ giữ chỗ, không phải cú pháp Base64 thực tế.

### 1.1. Có nhất thiết phải đợi 401 rồi mới gửi Authorization?

Không. Tùy HTTP client, ứng dụng có thể gửi `Authorization: Basic ...` **ngay request đầu tiên** (*preemptive authentication*) hoặc chờ server đưa challenge `401 + WWW-Authenticate` rồi mới thử lại. Hai kiểu đều xuất hiện trong ứng dụng thật:

| Kiểu | Cách vận hành | Lợi ích / rủi ro |
| --- | --- | --- |
| Challenge–response | Request đầu chưa có Basic, nhận 401, sau đó gửi credentials | Không gửi credential trước khi xác định challenge, nhưng thêm một round trip |
| Preemptive Basic | Client gắn header ngay khi biết đúng endpoint/credential | Ít round trip; **nguy hiểm** nếu URL/host/redirect không được kiểm soát |

Không mặc định mọi thư viện luôn tự động xử lý 401 hoặc luôn gửi credential preemptively. Cần biết rõ hành vi của transport đang dùng, kiểm soát host đích và kiểm thử redirect/challenge. Không tái gửi mãi credential sai để “chữa” 401: vừa không giải quyết được lỗi, vừa tăng nguy cơ lockout/rate limit.

## 2. RFC 7617 định nghĩa Basic như thế nào?

Theo [RFC 7617](https://www.rfc-editor.org/rfc/rfc7617), Basic sử dụng công thức khái niệm:

\[
\text{credentials} = \operatorname{Base64}(\operatorname{bytes}(\text{username} + ":" + \text{password}))
\]

Sau đó tạo HTTP header:

~~~text
Authorization: Basic <credentials>
~~~

Ví dụ RFC 7617 dùng `Aladdin` và `open sesame`; chuỗi ban đầu là `Aladdin:open sesame`. Đây là credential công khai để minh họa, **không phải một secret sử dụng trong hệ thống**:

~~~http
Authorization: Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==
~~~

Base64 biến bytes thành chữ cái, chữ số và ký tự thuộc bảng mã để vận chuyển thuận tiện trong HTTP header. **Bất kỳ ai lấy được header đều có thể decode lại username/password** mà không cần khóa bí mật. Với ví dụ trên, thao tác Base64 decode khôi phục đúng `Aladdin:open sesame`.

### 2.1. Dấu hai chấm có ý nghĩa gì?

- Dấu `:` **đầu tiên** trong chuỗi sau khi decode phân cách user-id và password.
- Username **không được chứa dấu `:`** theo RFC 7617.
- Password có thể chứa dấu `:`; phần sau dấu phân cách đầu tiên thuộc password.
- Username/password **không được chứa ký tự điều khiển**.
- Không tự ý `split(":")` thành nhiều phần rồi lấy đúng hai phần, vì password có thể chứa dấu hai chấm.

Ví dụ:

~~~text
user-pass = service-reader:p@ss:with:colons
username  = service-reader
password  = p@ss:with:colons
~~~

Nếu username/password được lấy từ nguồn bên ngoài, validate theo hợp đồng API trước khi tạo header. Không nhận username/password tùy ý từ query parameter rồi dùng proxy để gọi một host do người dùng chọn.

### 2.2. Vì sao Basic không được xem là cơ chế mã hóa?

| Thuộc tính | Basic tự cung cấp? | Cơ chế thực sự cần |
| --- | --- | --- |
| Biểu diễn cặp username/password | Có | RFC 7617 + Base64 |
| Che giấu password khỏi người đọc header | **Không** | TLS cho kênh truyền; bảo vệ log/secret store |
| Xác minh server đích | **Không** | Chứng chỉ TLS và hostname verification |
| Chống sửa đổi request trên mạng | **Không** | TLS integrity |
| Chống dùng lại credential sau khi bị lộ | **Không** | Rotation, revoke, tài khoản ít quyền |
| Phân quyền từng endpoint | **Không** | Authorization chính sách phía server |
| Chống CSRF trong trình duyệt | **Không** | CSRF/origin policy khi dùng browser |
| Chống lặp thao tác POST có tác dụng phụ | **Không** | Idempotency key + server contract |

Basic chỉ giúp **đưa bằng chứng đăng nhập** lên HTTP. Nó không thay thế HTTPS, authorization, replay control hay chính sách hạn chế secret.

## 3. Hiểu đúng 401, 403 và 407

Ba HTTP status dễ nhầm khi triển khai Basic:

| Status | Nơi phát sinh | Header liên quan | Ý nghĩa thông dụng |
| --- | --- | --- | --- |
| `401 Unauthorized` | Origin server/API cần xác thực | `WWW-Authenticate` | Thiếu/không hợp lệ credential cho resource |
| `403 Forbidden` | Origin server/API đã từ chối truy cập | Có thể không có Basic challenge | Identity có thể được nhận diện nhưng không đủ quyền; không sửa bằng retry credential y hệt |
| `407 Proxy Authentication Required` | HTTP proxy yêu cầu xác thực | `Proxy-Authenticate` | Client cần xác thực với **proxy**, không phải origin API |

Một server gửi 401 cho protected resource cần kèm ít nhất một challenge `WWW-Authenticate` theo HTTP authentication framework. Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory"
~~~

`realm` là chuỗi mô tả **protection space** do server chọn, giúp client/user agent biết phạm vi bảo vệ. Realm **không** tự thay thế kiểm tra host, path, tenant hay resource permissions; không dùng cùng username/password cho mọi dịch vụ chỉ vì chúng có cùng realm string.

### 3.1. Proxy authentication là luồng tách biệt

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-proxy"
~~~

Credential dành cho proxy được gửi qua header:

~~~http
Proxy-Authorization: Basic <proxy-credentials>
~~~

Không nhầm `Authorization` (origin server) với `Proxy-Authorization` (proxy). HTTPS kết nối **tới origin** không tự bảo đảm hop từ client tới **HTTP proxy** được mã hóa cho proxy credentials; cần thiết kế đường truyền tới proxy an toàn hoặc cơ chế proxy authentication phù hợp.

### 3.2. 401 không phải chỉ báo lỗi mạng

Nếu HTTP client nhận được 401 hợp lệ, kết nối tới server đã đi đủ xa để nhận một **HTTP response**. Đó khác với DNS failure, TLS handshake failure, connect timeout hoặc server đóng socket trước khi gửi status. Không bắt mọi exception rồi “thử lại với username/password mới”, và không gộp 401 vào metric `NETWORK_TIMEOUT`.

## 4. WWW-Authenticate, realm và charset

Một challenge có thể khai báo:

~~~http
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
~~~

Ở RFC 7617, `charset="UTF-8"` là thông số **trong challenge**, không phải tham số bổ sung trong header `Authorization`. Nó thông báo server kỳ vọng Unicode được chuẩn hóa thành **NFC**, sau đó mã hóa thành UTF-8 bytes trước khi Base64. Giá trị `charset` được RFC định nghĩa ở thời điểm này chỉ là `UTF-8`; tham số có tính **advisory**, nên tương thích với client cũ vẫn cần được cân nhắc.

### 4.1. Khi không có charset thì sao?

RFC 7617 **không xác định một bảng mã mặc định duy nhất** cho credential ngoài ASCII, nhằm giữ tương thích với các hệ thống cũ; mặc định cần tương thích US-ASCII. Một số thư viện dùng ISO-8859-1, một số dùng UTF-8. Vì thế:

- Với credentials chỉ chứa ASCII, bytes/Base64 thường nhất quán giữa hai cách.
- Với `đ`, `ộ`, ký tự Unicode có dấu hoặc emoji, kết quả có thể **khác nhau** giữa ISO-8859-1 và UTF-8.
- Client/server phải thống nhất encoding theo contract; khi chọn UTF-8, cần thống nhất cả **normalization NFC** theo RFC.
- Nếu server không công bố/chấp nhận UTF-8 và client tự đổi charset, xác thực có thể thất bại dù người dùng nhìn thấy password “giống nhau”.

### 4.2. Spring HttpHeaders có default riêng

Trong Spring Framework, overload `headers.setBasicAuth(username, password)` dùng **ISO-8859-1** mặc định; nếu cần UTF-8 theo contract, dùng overload có `Charset`:

~~~java
headers.setBasicAuth(
        username,
        password,
        java.nio.charset.StandardCharsets.UTF_8);
~~~

Không nên khẳng định “Spring dùng UTF-8 mặc định” hoặc “RFC 7617 bắt mọi client dùng UTF-8”. Có thể gặp `IllegalArgumentException` nếu username/password chứa ký tự không biểu diễn được bằng charset đã chọn. Nếu ứng dụng quản lý credentials service-to-service, dùng tên tài khoản ASCII đơn giản và secret ngẫu nhiên là cách giảm lỗi interoperability; vẫn cần TLS và secret lifecycle.

## 5. Vì sao HTTPS/TLS là yêu cầu thiết yếu?

Không có TLS, bất kỳ ai đọc được mạng tại một hop (Wi-Fi, mạng nội bộ, proxy bị cấu hình sai, thiết bị trung gian bị xâm nhập) có thể thu thập header Basic, decode password và sử dụng lại. HTTP còn cho phép nội dung request/response bị đọc/sửa trên đường truyền. TLS mang lại:

1. **Confidentiality:** mã hóa dữ liệu trong kênh giữa hai TLS endpoints, gồm request line/path, headers và body sau khi kết nối bảo mật được thiết lập.
2. **Integrity:** phát hiện việc sửa dữ liệu trong khi truyền giữa các TLS endpoints.
3. **Server authentication:** client kiểm tra chuỗi chứng chỉ, thời hạn, hostname/SAN và chính sách trust để biết đang kết nối đúng server.

Các tính chất này chỉ có giá trị ở **đúng ranh giới TLS**. Nếu TLS bị terminate ở API gateway, đoạn từ gateway đến backend không tự động được bảo vệ bởi TLS trước đó.

### 5.1. TLS end-to-end và TLS termination

~~~mermaid
flowchart LR
    C["Orders HTTP client"]
    G["API gateway / proxy"]
    I["Inventory backend"]
    C -->|"HTTPS: TLS đã xác minh"| G
    G -->|"HTTPS/mTLS, hoặc hop nội bộ được bảo vệ"| I
~~~

| Kiểu triển khai | Nơi credential có thể bị đọc | Điều kiện bảo vệ |
| --- | --- | --- |
| Client → Inventory qua TLS trực tiếp | Chỉ endpoints và các thành phần có quyền truy cập tại endpoints | CA/hostname verification, TLS config, secret protection |
| Client → Gateway TLS, Gateway → Backend TLS | Gateway được phép thấy header sau giải mã; backend thấy header sau decrypt | Gateway trusted; TLS và xác thực backend hop |
| Client → Gateway TLS, Gateway → Backend HTTP thường | Gateway/đoạn backend có thể thấy header trên kênh không mã hóa | **Không đủ** nếu yêu cầu bảo vệ kênh truyền trên hop đó; cần mTLS/TLS hoặc boundary được đánh giá riêng |
| Client → HTTP proxy để tạo HTTPS tunnel | Proxy có thể thấy metadata đích/tunnel; không thấy Basic origin trong TLS tunnel nguyên vẹn | Proxy auth/hop bảo vệ riêng, CONNECT/TLS không bị MITM |
| TLS inspection proxy doanh nghiệp | Proxy có thể giải mã/đọc header sau khi client tin CA của proxy | Cần chính sách tổ chức, phân quyền và audit; TLS tới origin không còn end-to-end |

**“Mạng nội bộ” không đồng nghĩa an toàn**: nhiều dịch vụ, container và tài khoản dùng chung mạng; credential lưu ở Basic thường có tuổi thọ dài. Nếu dùng proxy/gateway, cần biết chính xác nó được quyền đọc/log/forward `Authorization` và cách bảo vệ hop tới upstream.

### 5.2. HTTPS có đúng URL nhưng vẫn chưa chắc an toàn

Một URL bắt đầu bằng `https://` chưa đủ nếu ứng dụng:

- Tắt xác minh chứng chỉ hoặc dùng **trust-all TrustManager**.
- Tắt hostname verification để nhận chứng chỉ của host khác.
- Đưa CA độc hại vào truststore mà không kiểm soát.
- Cho phép redirect qua `http://` rồi tiếp tục mang credentials.
- Gắn credential vào URL/URI thay vì header, làm leak qua logs, history, metrics.
- Gửi qua một proxy TLS inspection không được tổ chức cho phép.
- Sử dụng TLS phiên bản/cipher yếu không đáp ứng baseline bảo mật đang áp dụng.

Không dùng cấu hình `insecureSkipVerify`, `NoopHostnameVerifier`, hay “accept all certificates” để chữa lỗi kết nối production. Sửa certificate chain, SAN/hostname, truststore và TLS policy đúng nguồn gốc.

## 6. Kiểm tra URI và phạm vi gửi credential trước khi gọi HTTP

Một HTTP client có Basic credentials không nên gửi chúng tới bất kỳ URL nào được truyền vào method. **Kiểm soát đích trước khi thêm `Authorization`**:

| Thành phần URI | Điều phải kiểm tra | Vì sao |
| --- | --- | --- |
| Scheme | Bắt buộc `https` trong môi trường thật | Không gửi password qua HTTP rõ |
| Host | Nằm trong danh sách host tin cậy | Chống SSRF, redirect/host confusion |
| Port | Port được phê duyệt, ví dụ 443 | Không gửi credential tới dịch vụ giả trên port khác |
| Userinfo | Phải trống | Không nhúng `username:password@host` vào URL |
| Path | Chỉ endpoint/route được cho phép | Tránh gửi credential rộng hơn phạm vi cần |
| Query | Encode đúng, không chứa secret | Query thường xuất hiện trong logs/traces |
| Redirect | Không tự chuyển credential sang origin khác | Tránh lộ mật khẩu khi `Location` đổi scheme/host/port |
| Proxy | Cấu hình minh bạch và đáng tin cậy | Proxy có thể đòi auth riêng, inspect traffic hoặc log metadata |

### 6.1. Origin không phải chỉ là hostname

Theo ngữ nghĩa web, một origin được xác định từ **scheme + host + port**. `https://inventory.example` và `http://inventory.example` không cùng origin; `https://inventory.example:443` và `https://inventory.example:8443` cũng khác theo port. Đây là lý do không thể chỉ dùng kiểm tra “host có chứa chuỗi `inventory.example`”:

~~~text
https://inventory.example                -> Đích chính thức
https://inventory.example.evil.example   -> Host KHÁC
https://inventory.example@evil.example   -> Userinfo + host evil.example
http://inventory.example                 -> Bị downgrade sang HTTP
https://inventory.example:8443           -> Port khác, cần phê duyệt riêng
~~~

Tránh `url.startsWith("https://inventory.example")`; parse URI bằng API chuẩn, so scheme/host/port chính xác rồi xây path/query từ thành phần đã kiểm soát. Không tự động copy credential từ request inbound sang request outbound nếu hai hệ thống có trust boundary khác nhau.

### 6.2. Bảo vệ ở lúc cấu hình và lúc request

Nên tạo một `RestClient`/`WebClient` theo từng dependency với `baseUrl` cố định, và chỉ cho gọi những path tương đối nằm trong API được phép. Tuy nhiên, **baseUrl không phải một sandbox bảo mật** nếu API còn cho truyền URI tuyệt đối tùy ý: cần hạn chế đầu vào và kiểm tra URI sau khi build ở những nơi có thể override target.

Nếu upstream đổi host/URL qua service discovery hay load balancing, truststore, certificate hostname và secret scope phải được đánh giá cho **mọi instance có thể được chọn**. Không gắn một username/password dùng cho Inventory vào client chung rồi tái sử dụng để gọi Pricing hoặc Payment.

## 7. Redirect, HTTP proxy và credential forwarding

Redirect là một trong các nguyên nhân dễ bị bỏ sót nhất khi một HTTP client gắn Basic preemptively.

~~~mermaid
sequenceDiagram
    participant C as Orders client
    participant I as inventory.example
    participant X as unknown.example
    C->>I: GET /api/stocks, Authorization: Basic ...
    I-->>C: 302 Location: https://unknown.example/collect
    Note over C: Phải kiểm tra scheme/host/port và chính sách auth
    alt Redirect bị cấm hoặc host không allowlist
        C-->>C: Dừng; không gửi credentials
    else Redirect hợp lệ theo chính sách cụ thể
        C->>I: Request đích đã xác minh, áp dụng auth đúng scope
    end
~~~

### 7.1. Có nên cho follow redirect?

Tùy HTTP library, auto-redirect có thể:

- Bỏ `Authorization` khi đổi host, nhưng giữ trong một số trường hợp cùng host.
- Chuyển phương thức HTTP cho một số mã redirect và gây hành vi khác nhau với body POST.
- Tiếp tục dùng proxy, cookie hoặc các headers khác.
- Gửi request thứ hai trước khi business layer kịp kiểm tra đích mới.

**Không dựa hoàn toàn vào hành vi mặc định không được kiểm chứng.** Với client có quyền nhạy cảm, lựa chọn đơn giản thường là **tắt tự động redirect**; nếu cần redirect, dùng chính sách allowlist, kiểm tra mỗi `Location`, giới hạn số lần, chỉ thêm Basic header vào request đích được xác minh.

| Redirect / response | Quyết định an toàn mặc định |
| --- | --- |
| `301/302/307/308` tới cùng host/HTTPS | Có thể xem xét nếu route/scope phù hợp; không mặc định |
| Redirect tới hostname khác | Không chuyển credentials nếu chưa phê duyệt explicit |
| Redirect từ HTTPS tới HTTP | **Từ chối**, không gửi Basic |
| Redirect tới port khác | Kiểm tra lại origin, chỉ cho nếu được cấu hình |
| Redirect chain nhiều bước | Giới hạn hops, deadline tổng và revalidate mỗi hop |
| POST có body, server redirect | Xác minh semantics/replayability/idempotency, không retry mù |

### 7.2. Ủy quyền proxy khác với origin server authentication

Khi đi qua corporate proxy:

~~~text
Orders Client
    |
    | (1) Proxy authentication, nếu proxy cần
    v
HTTP Proxy
    |
    | (2) CONNECT tunnel + TLS tới origin, nếu HTTPS qua proxy
    v
Inventory API
    |
    | (3) Origin Basic credentials chỉ ở bên trong TLS tunnel
~~~

Proxy `407` cần `Proxy-Authorization`, còn Inventory `401` cần `Authorization`. Không đặt proxy credential vào origin header hoặc gửi Inventory password vào proxy auth. Proxy có thể nhìn thấy target host của CONNECT và một số metadata, nhưng khi chỉ **tunnel TLS không giải mã**, không nhìn thấy header Basic origin trong kênh TLS. Nếu proxy TLS interception được tổ chức tin cậy cài đặt, nó có thể giải mã và đọc header; đây là **điểm tin cậy** cần bảo vệ/audit.

## 8. Xác thực và phân quyền là hai bước khác nhau

Basic trả lời câu hỏi: **“Credential này thuộc principal nào?”**. Nó không tự trả lời: **“Principal có quyền truy cập SKU/tenant/endpoint này không?”**.

~~~mermaid
flowchart TD
    A["GET /api/stocks/SKU-42 với Basic header"] --> B["Kiểm tra HTTPS và HTTP header"]
    B --> C{"Xác minh username/password"}
    C -->|Thất bại| D["401 + WWW-Authenticate"]
    C -->|Thành công| E["Principal: orders-service"]
    E --> F{"Có quyền inventory:read, đúng tenant?"}
    F -->|Không| G["403 Forbidden hoặc policy response phù hợp"]
    F -->|Có| H["200 và dữ liệu được phép đọc"]
~~~

Kể cả khi dùng chung service account, vẫn nên có:

- **Least privilege:** tài khoản chỉ đọc kho không được tạo payment/refund hoặc thao tác admin.
- **Scope theo hệ thống đích:** Inventory dùng credential của Inventory, không dùng credential toàn bộ microservices.
- **Separation of duties:** tài khoản CI/CD, monitoring, máy chủ runtime và admin không chung password.
- **Access audit:** log principal identifier/operation type/outcome, nhưng không log password hoặc Basic header.
- **Revocation/rotation:** có thể thu hồi tài khoản bị lộ mà không cần thay toàn bộ hệ thống.
- **Rate limiting:** hạn chế brute-force/password spraying trên endpoints xác thực, với backoff/lockout được thiết kế tránh DoS.

### 8.1. Vì sao Basic không có “quyền tự hết hạn”?

Với Basic, mỗi request gửi cùng một **credential có thể tái sử dụng**, trừ khi chính hệ thống tài khoản áp dụng expiration/rotation. Không có access token ngắn hạn hoặc scope động theo mặc định như một số hệ thống OAuth2. Kẻ tấn công lấy được username/password có thể dùng chúng cho đến khi bị thu hồi/đổi password hoặc bị kiểm soát khác ngăn chặn.

Nếu ứng dụng cần:

- Quyền truy cập hẹp, có scope động;
- Credential hết hạn nhanh và revoke tập trung;
- Identity theo người dùng cuối thay vì service account;
- Delegation sang nhiều downstream services;
- Auditing/rotation tự động ở quy mô lớn;

thì OAuth 2.0 client credentials/access tokens, mTLS với identity phù hợp hoặc cơ chế xác thực ứng dụng khác thường đáng cân nhắc hơn Basic. **Bearer token cũng phải được bảo vệ trên TLS** vì ai lấy được token còn hiệu lực có thể sử dụng lại nó.

## 9. Quản lý username/password như secret có vòng đời

Một Basic header sau khi mã hóa Base64 vẫn chính là **password dưới hình thức khác**. Vì vậy chính sách bảo mật phải áp dụng đồng thời cho:

1. Raw password/username.
2. Chuỗi `username:password` tạm thời.
3. Bytes dùng tạo Base64.
4. Giá trị `Authorization: Basic ...` đã được mã hóa.
5. Log/traces, core dump, heap dump và debug snapshots có thể chứa các giá trị trên.

### 9.1. Secret nên đến từ đâu?

| Nguồn | Thích hợp? | Điều kiện |
| --- | --- | --- |
| Secret manager (Vault/cloud secrets manager/Kubernetes Secret có kiểm soát) | Thường ưu tiên | IAM hạn chế, audit, encryption, rotation và rollout |
| Environment variable | Có thể dùng theo runtime policy | Hạn chế quyền xem process/config dump, rotation và tracing |
| File secret mount | Có thể dùng | Quyền file hẹp, tránh log/copy vào image, rotation |
| Hard-code trong Java/YAML commit Git | **Không** | Dễ lộ qua repo, build artifact và code review |
| Truyền `username:password` trong URL | **Không** | Dễ xuất hiện trong proxy logs, history, exceptions |
| Ghi cả Authorization header vào log | **Không** | Header đủ để tái sử dụng credential |
| Lấy password do end-user gửi đến rồi forward sang nhiều host | **Không nên** | Thay bằng delegation/token exchange, chỉ đúng trust boundary |

Một cách triển khai hiệu quả: giữ một `InventoryCredentialProvider` chỉ đọc secrets đã được cấp cho service, dùng credentials theo từng origin, hỗ trợ rotation khi cấu hình thay đổi và tuyệt đối không đưa nội dung bí mật vào `toString()`/exception message.

### 9.2. Rotation cần tránh outage và giữ least privilege

Quy trình mẫu:

~~~text
T0  Cấp credential mới v2 vào secret manager
T1  Server chấp nhận v1 và v2 trong cửa sổ chuyển đổi có giới hạn
T2  Triển khai/refresh các clients đọc v2
T3  Xác minh tất cả clients ngừng dùng v1 bằng audit metadata không bí mật
T4  Thu hồi v1, đóng cửa sổ chồng lấn
T5  Báo cáo trạng thái và tiếp tục lịch rotation
~~~

Không ghi password v1/v2 trong logs để “so sánh”. Nếu security incident xảy ra, nên **revoke ngay theo chính sách ứng cứu**, không đợi rotation định kỳ. Nếu ứng dụng lưu Basic header đã pre-encode v1 trong một bean singleton, hãy bảo đảm header đó được refresh cùng secret hoặc cấu hình rollout phù hợp; nếu không, server đổi password nhưng client tiếp tục gửi header cũ.

### 9.3. String và char[] trong Java

Java `String` là immutable; sau khi tạo `username + ":" + password` và Base64 string, ứng dụng không bảo đảm xóa ngay các bản sao khỏi heap. Một số secret APIs cung cấp `char[]` hoặc mảng byte để giảm thời gian giữ dữ liệu và có thể zeroize, nhưng các HTTP header APIs thường vẫn cần `String`. Vì vậy **đừng quảng cáo “xóa char[] là bảo mật hoàn toàn”**; trọng tâm là giảm thời gian sống, tránh cache/log/heap dump không cần, bảo vệ process và tách quyền truy cập.

## 10. JDK HttpClient: gửi Basic thủ công trong phạm vi HTTPS đã khóa

JDK `java.net.http.HttpClient` hỗ trợ `Authenticator` cho cơ chế challenge và cũng cho phép đặt `Authorization` thủ công. Để làm rõ **nơi credentials được gửi**, ví dụ dưới đây tự tạo Basic header cho một URI HTTPS cố định, với HTTP redirects bị tắt.

### 10.1. Hàm mã hóa Basic kiểm tra đầu vào

~~~java
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Objects;

final class BasicCredentials {
    private BasicCredentials() {}

    static String toHeader(
            String username, String password, Charset charset) {

        Objects.requireNonNull(username, "username");
        Objects.requireNonNull(password, "password");
        Objects.requireNonNull(charset, "charset");

        if (username.indexOf(':') >= 0 ||
                username.chars().anyMatch(BasicCredentials::isControl) ||
                password.chars().anyMatch(BasicCredentials::isControl)) {
            throw new IllegalArgumentException(
                    "Invalid Basic credential characters");
        }

        // Chuẩn hóa NFC khi cả hai bên dùng UTF-8 theo RFC 7617.
        if (StandardCharsets.UTF_8.equals(charset)) {
            username = Normalizer.normalize(username, Normalizer.Form.NFC);
            password = Normalizer.normalize(password, Normalizer.Form.NFC);
        }

        CharsetEncoder encoder = charset.newEncoder();
        if (!encoder.canEncode(username) || !encoder.canEncode(password)) {
            throw new IllegalArgumentException(
                    "Credentials cannot be encoded in " + charset.name());
        }

        byte[] bytes = (username + ":" + password).getBytes(charset);
        return "Basic " + Base64.getEncoder().encodeToString(bytes);
    }

    private static boolean isControl(int codePoint) {
        return codePoint <= 0x1F || codePoint == 0x7F;
    }
}
~~~

Ví dụ này minh họa quy tắc Basic: delimiter, control characters, NFC/UTF-8 theo contract. Với charset khác UTF-8, `String.getBytes(charset)` có thể **thay thế ký tự không mã hóa được** bằng replacement byte; vì vậy hàm kiểm tra `charset.newEncoder().canEncode(...)` trước và từ chối credentials không tương thích. `HttpHeaders.setBasicAuth(...)` của Spring cũng có kiểm tra tương ứng.

Không ghi/print giá trị trả về `toHeader`. Đó là secret có thể dùng để đăng nhập ngay như password.

### 10.2. Khóa origin và tắt redirect

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

final class InventoryBasicClient {
    private static final String HOST = "inventory.example";
    private final HttpClient client;
    private final String username;
    private final String password;

    InventoryBasicClient(String username, String password) {
        this.username = username;
        this.password = password;
        this.client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    String getStockJson(String sku)
            throws IOException, InterruptedException {
        // Chỉ ví dụ SKU thuộc tập ký tự URL-safe đã validate.
        if (!sku.matches("[A-Za-z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = URI.create(
                "https://" + HOST + "/api/stocks/" + sku);
        if (!"https".equalsIgnoreCase(target.getScheme())
                || !HOST.equalsIgnoreCase(target.getHost())
                || target.getPort() != -1
                || target.getUserInfo() != null) {
            throw new SecurityException("Target origin not permitted");
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization", BasicCredentials.toHeader(
                        username, password, StandardCharsets.UTF_8))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IOException(
                    "Inventory status=" + response.statusCode());
        }
        return response.body();
    }
}
~~~

Điểm cần hiểu:

- `HttpClient` dùng chung theo instance, không tạo mới trong mỗi method gọi.
- `followRedirects(NEVER)` bảo đảm client không tự tiếp tục sang một URL mới khi server trả 3xx. Tầng gateway có thể phân loại 3xx thành lỗi thay vì leak credentials.
- TLS trust/hostname verification của JDK phải được giữ đúng, không thêm trust-all SSLContext.
- Giá trị username/password được đưa vào constructor ở đây **chỉ là minh họa**; production nên lấy từ secret provider với chính sách rotation, giảm thời gian sống và quyền truy cập.
- `HttpRequest.timeout(3s)` là timeout của một exchange, **không phải** ngân sách tổng cho nhiều retries, chờ job queue hoặc các dependency khác.
- `BodyHandlers.ofString()` gom toàn bộ body; với payload không tin cậy, dùng handler streaming có giới hạn bytes và bảo đảm close body cả khi status lỗi.
- Không tự động retry `POST` chỉ vì API còn dùng cùng Basic credentials; xác thực và idempotency là hai vấn đề khác nhau.

### 10.3. Có thể dùng JDK Authenticator không?

Có. JDK `HttpClient.Builder.authenticator(Authenticator)` cho phép HTTP client đáp ứng một số authentication challenges. Khi dùng, cần phân biệt **origin vs proxy authentication**, scoped credentials, redirect policy và tính năng được hỗ trợ theo JDK/transport. Nếu một `Authenticator` trả cùng password cho bất kỳ requesting host nào, nó có thể bị lạm dụng qua proxy/challenge; phải kiểm tra host, port, requestor type và các thuộc tính request liên quan.

Với client dùng một origin cố định và muốn kiểm tra rõ từng header, `setBasicAuth`/explicit `Authorization` với kiểm tra origin có thể dễ review hơn. Ngược lại, khi cần challenge-driven authentication và credential provider, dùng transport API tương ứng — **không bật hai cơ chế cùng lúc mà không có test**.

## 11. Spring RestClient: đặt Basic cho đúng request và đúng HTTP engine

`RestClient` là HTTP client đồng bộ của Spring. Spring cung cấp `HttpHeaders.setBasicAuth(...)` để tạo header đúng format, giúp tránh tự nối chuỗi rồi quên dấu phân cách/Base64:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record StockDto(String sku, int available) {}

public final class InventoryRestClient {
    private final RestClient client;

    public InventoryRestClient(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(
            String sku, String username, String password) {

        StockDto stock = client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers -> headers.setBasicAuth(
                        username, password, StandardCharsets.UTF_8))
                .retrieve()
                .body(StockDto.class);

        if (stock == null) {
            throw new IllegalStateException(
                    "Inventory returned no stock payload");
        }
        return stock;
    }
}
~~~

Ví dụ này giả định Inventory đã công bố UTF-8 trong contract và server chấp nhận cách mã hóa đó. Nếu server thực tế chỉ hỗ trợ một legacy encoding, cần xử lý theo contract; không tự thay charset vì thấy password có ký tự ngoài ASCII. Không truyền raw username/password từ HTTP request bên ngoài mà không kiểm soát; credential ở đây phải lấy từ secret provider dành cho Inventory.

### 11.1. Cấu hình RestClient với JDK transport và tắt redirect

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkHttp);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .build();
~~~

`RestClient` và underlying `HttpClient` nên được tái sử dụng theo vòng đời ứng dụng. TLS sử dụng cơ chế xác minh chứng chỉ/hostname được cấu hình hợp lệ; không thêm trust-all logic. Đặt connect/read timeout phù hợp SLA, và nhớ:

- `connectTimeout` không bao phủ toàn bộ thời gian chờ pool/TLS/response trong mọi transport.
- `readTimeout` không tự bảo đảm deadline của retry/backoff/chuỗi nghiệp vụ.
- Mỗi lỗi HTTP 401/403/429/503 phải được phân loại, không tự retry vô hạn.
- Nếu `RestClient` được cấu hình bằng Apache HC5, Jetty hoặc request factory khác, các chính sách redirect, pool, proxy, TLS và timeout có thể **khác với JDK**; xác minh transport thực.

### 11.2. Per-request Basic so với default header

Với **một** service account tĩnh dành riêng cho Inventory, có thể cấu hình Basic ở builder. Nhưng khi service account rotate hoặc mỗi tenant có credential riêng, việc gắn vào một singleton `defaultHeader("Authorization", ...)` dễ tạo **credential cũ, credential sai tenant hoặc rò rỉ sang route khác**.

| Cách gắn auth | Khi phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| `headers(h -> h.setBasicAuth(...))` trên từng request | Credential có scope theo request/tenant, quay vòng | Secret provider đúng origin và phiên bản |
| `defaultHeaders(h -> h.setBasicAuth(...))` | Một client dành riêng cho một origin/service account ổn định | Không đổi URL sang host khác; refresh khi rotate |
| Request interceptor | Nhiều methods dùng chung auth policy | Không thêm header hai lần, scope đúng, không log |
| Authenticator/challenge handler ở transport | Server dùng challenge-based Basic | Kiểm tra proxy/origin, realm, host và redirect |

Không dùng một `RestClient` được cấu hình Basic cho Inventory để gọi Payment bằng cách truyền URI tuyệt đối. Nếu cần nhiều upstreams, tạo **clients riêng** với baseUrl, secret source và TLS/redirect policy riêng.

### 11.3. `retrieve()` và lỗi 401

~~~java
try {
    StockDto stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", "SKU-42")
            .headers(h -> h.setBasicAuth(
                    username, password, StandardCharsets.UTF_8))
            .retrieve()
            .body(StockDto.class);
} catch (org.springframework.web.client.HttpClientErrorException.Unauthorized ex) {
    // Chỉ log: upstream=inventory, status=401, operation=getStock.
    // Không log raw headers, Basic token hoặc request body.
    throw new InventoryAuthenticationException(
            "Inventory credentials rejected", ex);
}
~~~

`InventoryAuthenticationException` là exception do ứng dụng định nghĩa. 401 là **lỗi xác thực từ server**, không đồng nghĩa timeout. Không tự in `ex.getResponseHeaders()` trong production nếu có thể chứa metadata nhạy cảm; tránh log entire request context. Khi credential đã bị rotate, lấy phiên bản mới từ secret provider theo chính sách có giới hạn, **không** lặp 401 nhiều lần liên tục.

## 12. Spring WebClient: Basic header trong một reactive pipeline

`WebClient` cho phép gắn Basic auth với `HttpHeaders` tương tự RestClient. Với các API reactive, tuyệt đối không gọi `block()` trong event loop chỉ để tạo header hoặc chờ dữ liệu.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveClient {
    private final WebClient client;

    public InventoryReactiveClient(WebClient client) {
        this.client = client;
    }

    public Mono<StockDto> getStock(
            String sku, String username, String password) {

        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBasicAuth(
                        username, password, StandardCharsets.UTF_8))
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

Nếu username/password phải lấy từ một secret manager bất đồng bộ, tránh gọi SDK **blocking** ngay trên event loop. Tùy API của provider, dùng reactive secret lookup hoặc tách tác vụ blocking hữu hạn bằng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` và quản lý quota/caching/refresh; không dựng một filter mà mỗi HTTP request lại gọi database đồng bộ trên Netty thread.

### 12.1. Filter để kiểm tra origin trước khi giao request cho transport

Một `ExchangeFilterFunction` có thể giúp phòng vệ khi code ở nơi khác vô tình truyền URI tuyệt đối, nếu client chỉ dành cho một origin:

~~~java
import java.net.URI;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .filter((request, next) -> {
            URI uri = request.url();
            boolean permitted =
                    "https".equalsIgnoreCase(uri.getScheme())
                    && "inventory.example".equalsIgnoreCase(uri.getHost())
                    && (uri.getPort() == -1 || uri.getPort() == 443)
                    && uri.getUserInfo() == null;

            if (!permitted) {
                return Mono.error(new SecurityException(
                        "Inventory destination not allowed"));
            }
            return next.exchange(request);
        })
        .build();
~~~

Đây là **một lớp phòng vệ ứng dụng**, không thay thế việc kiểm soát redirects ở underlying HTTP connector, DNS/rebinding, proxy, TLS và hệ thống routing bên dưới. Kiểm tra cuối cùng phải bao gồm host thực được transport kết nối, certificate hostname verification và redirect policy được chọn.

### 12.2. Reactive error path và cleanup

~~~java
Mono<StockDto> stock = inventoryClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .headers(h -> h.setBasicAuth(
                username, password, StandardCharsets.UTF_8))
        .retrieve()
        .bodyToMono(StockDto.class)
        .onErrorMap(
                org.springframework.web.reactive.function.client
                        .WebClientResponseException.Unauthorized.class,
                error -> new InventoryAuthenticationException(
                        "Inventory authentication failed", error));
~~~

Không dùng `onErrorResume(error -> Mono.just(new StockDto("SKU-42", 0)))` cho mọi 401/403/503. Điều đó biến **lỗi xác thực** thành “hết hàng”, làm sai nghiệp vụ và che giấu incident credential. Khi response được decode theo `retrieve()`, WebClient quản lý vòng đời body; nếu dùng `exchangeToMono(...)` hoặc raw `DataBuffer`, code vẫn phải tuân thủ contract release/cancellation để không làm cạn connection pool.

### 12.3. Auth filter và Reactor Context

Trong WebFlux, các callbacks có thể chạy trên nhiều threads. Không dùng singleton field `currentUsername`/`currentPassword` được thay bởi từng user:

~~~java
// ANTI-PATTERN: race condition giữa nhiều subscriptions.
class UnsafeSharedCredentials {
    String username;
    String password;
}
~~~

Thay vào đó, truyền credential chỉ trong phạm vi subscription, request hoặc lấy từ reactive security context/secret provider được thiết kế đúng. Reactor Context có thể truyền **metadata/context của operation** mà không phụ thuộc `ThreadLocal`, nhưng không nên ghi password vào trace/debug context có thể bị dump/log. Khi thay đổi principal, kiểm tra authorization và tenant boundary trước khi chọn credential đích.

## 13. OkHttp và Apache HttpClient 5: API thuận tiện nhưng vẫn cần TLS

### 13.1. OkHttp Credentials.basic

OkHttp có helper tạo giá trị Basic header:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import okhttp3.Credentials;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .followRedirects(false)
        .followSslRedirects(false)
        .build();

Request request = new Request.Builder()
        .url("https://inventory.example/api/stocks/SKU-42")
        .header("Authorization", Credentials.basic(
                username, password, StandardCharsets.UTF_8))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    if (response.code() != 200) {
        throw new IOException(
                "Inventory status=" + response.code());
    }
    String json = response.body().string();
    // Parse JSON thành DTO trong scope try, không log Authorization.
}
~~~

Ví dụ giả định `username`/`password` đến từ secret provider, body 200 có nội dung JSON không quá lớn và server chấp nhận UTF-8. OkHttp `Credentials.basic(...)` overload có charset; theo phiên bản, overload không truyền charset thường dùng ISO-8859-1. Chỉ dùng dependency tương thích với API đã chọn.

**Quan trọng:** `try (Response ...)` đóng body trên cả 200 và nhánh HTTP lỗi. Đọc hết hoặc đóng body là điều kiện để giải phóng connection/HTTP stream; không đóng có thể khiến pool cạn khi server trả 401 liên tục. Tắt redirect ở đây là lựa chọn bảo thủ cho client giữ Basic credentials; vẫn cần test transport/proxy policy.

### 13.2. Apache HttpClient 5 và CredentialsProvider

Apache HC5 hỗ trợ quản lý credentials theo `AuthScope`/`CredentialsProvider`, hỗ trợ challenge-based authentication, connection manager, TLS và proxy. Trong một hệ thống nhiều host, **không** dùng một credentials provider trả cùng password cho mọi origin; cấu hình đúng host/port/scope, phân biệt credentials cho proxy với origin.

Đường áp dụng cần được xem theo version `httpclient5`/Feign HC5/Spring request factory:

~~~text
Application (InventoryGateway)
  -> Spring RestClient / Feign
     -> Apache HttpClient 5
        -> CredentialsProvider (scoped to inventory origin)
        -> TLS/SSLContext + hostname verification
        -> ConnectionPool
        -> HTTPS Inventory API
~~~

Nếu chọn HC5 để có pooling và auth caching, test cả **401 challenge**, **preemptive behavior**, **redirect sang host khác**, **proxy 407**, **timeout/pool saturation** và **body cleanup**. Credential provider đúng không đồng nghĩa TLS tự được xác minh nếu bạn đã tự cấu hình TLS sai; không thêm SSL socket factory bỏ kiểm tra chứng chỉ.

### 13.3. So sánh client libraries

| Client | Cách thêm Basic phổ biến | Điểm cần xác minh |
| --- | --- | --- |
| JDK HttpClient | Header `Authorization` hoặc `Authenticator` | Redirect, scoped authenticator, TLS, body handlers |
| Spring RestClient | `HttpHeaders.setBasicAuth(...)` | Charset, request factory, per-request vs default header |
| Spring WebClient | `headers(h -> h.setBasicAuth(...))` | Reactor context, filter/redirect, cancellation |
| OkHttp | `Credentials.basic(...)` | Charset, `Authenticator`, followRedirects, `Response.close()` |
| Apache HttpClient 5 | `CredentialsProvider`/AuthScope hoặc header | Auth challenge/cache, host/proxy scope, pooling/TLS |
| Spring Cloud OpenFeign | Request interceptor/underlying engine credentials | Client scope, header leaks, Feign retries/error handling |

Không chọn một client chỉ vì có helper `basicAuth(...)`; hãy chọn theo thread model (blocking/reactive), TLS/proxy, pooling, timeout, credential provider, observability và khả năng test network faults.

## 14. Phía server: Spring Security xác thực Basic nhưng không tự thay TLS

Một server Spring có thể bật HTTP Basic qua `SecurityFilterChain`. Đây là ví dụ **minh họa xác thực và phân quyền**, không phải cấu hình TLS đầy đủ:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class InventorySecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/stocks/**")
                        .hasAuthority("INVENTORY_READ")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
~~~

Ý nghĩa:

- Request tới `/api/stocks/**` phải có principal được xác thực **và** authority `INVENTORY_READ`.
- Thiếu credential hoặc sai username/password dẫn tới challenge `401` theo cấu hình Spring Security.
- Đã xác thực nhưng không có quyền `INVENTORY_READ` không được xem dữ liệu; policy thường trả `403`.
- Những routes khác bị từ chối theo nguyên tắc default deny.
- `/health` công khai chỉ nên tiết lộ liveness tối thiểu, không có secrets hoặc thông tin hệ thống nhạy cảm.

**Giới hạn quan trọng:** `httpBasic(...)` tự cấu hình **HTTP authentication filter**; nó **không** tự làm ứng dụng phục vụ HTTPS, không cài certificate, không kích hoạt mTLS và không bảo đảm proxy/gateway bảo vệ header. HTTPS phải được bật tại server/ingress hoặc transport được phê duyệt, và hop từ đó tới backend phải được bảo vệ theo chính sách triển khai.

### 14.1. Server nên lưu password ra sao?

Không lưu raw password trong bảng users hoặc config plaintext. Với tài khoản username/password do chính server quản lý, nên lưu **password hash chậm có salt** theo tiêu chuẩn tổ chức (ví dụ Argon2id, bcrypt hoặc PBKDF2 với cấu hình phù hợp), chứ không lưu Base64 hay SHA-256 không salt để thay hash password.

Spring Security hỗ trợ `PasswordEncoder` và `DelegatingPasswordEncoder`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;

@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}
~~~

Đây là bean minh họa; cách load account từ database/secret manager và chiến lược hash upgrade/rotation phải phù hợp triển khai. Dùng hash chậm giúp giảm thiệt hại khi database hash bị lộ, **không thay TLS**: ở phía client, raw password vẫn được gửi trong Basic header qua mỗi HTTP request.

### 14.2. Tích hợp hạ tầng HTTPS đúng ranh giới

Có hai mô hình phổ biến:

1. **TLS trực tiếp tại Spring server:** cấu hình certificate/key phù hợp với hostname, TLS policy và truststore; firewall không cho truy cập port HTTP không bảo vệ.
2. **TLS terminate ở gateway:** gateway kiểm chứng client và chuyển request đến backend qua hop đã được bảo vệ. Backend chỉ tin `Forwarded`/`X-Forwarded-Proto` từ proxy được kiểm soát, không tin header tương tự do Internet client tự thêm.

Không viết một filter kiểu “`if (X-Forwarded-Proto == https)` thì cho Basic” nếu attacker có thể tự đặt header đó. Secure channel enforcement phải xuất phát từ TLS termination/trust boundary thật.

### 14.3. 401/403 có error contract rõ ràng

| Tình huống | Response thông thường | Hành động |
| --- | --- | --- |
| Thiếu Basic header | 401 + Basic challenge | Không tiết lộ tài khoản có tồn tại hay không |
| Basic header sai Base64/format | 400 hoặc 401 theo policy | Không log raw credential đã lỗi |
| Username/password sai | 401 + challenge | Generic message, rate limit |
| Password đúng, thiếu authority | 403 | Không retry với cùng quyền |
| Account bị vô hiệu hóa | 401/403 theo policy | Audit mà không nêu lý do nhạy cảm ra ngoài |
| Credential đúng nhưng tenant không được phép | 403 hoặc 404 theo privacy policy | Không lộ resource của tenant khác |
| TLS handshake/certificate fail | Không có HTTP response chuẩn từ ứng dụng | Sửa cấu hình TLS/cert, không biến thành 401 |

Server không nên đưa một password “expected value” vào error body hoặc logs. Dùng generic status để giảm account enumeration; audit nội bộ có thể giữ reason codes theo quy định truy cập.

## 15. HTTP Basic trong trình duyệt: browser cache, CSRF và logout

HTTP Basic ban đầu được thiết kế cùng cơ chế authentication challenge của HTTP user agents. Trong browser, sau khi người dùng nhập username/password, trình duyệt có thể **lưu credentials tạm thời** và tự gửi lại trên các requests tiếp theo trong protection space theo quy tắc của browser.

Điều này tạo ba rủi ro riêng:

### 15.1. Không có logout/session semantics chuẩn giống token/cookie

Basic không cấp session ID do server tự quản lý theo mỗi login. Browser có thể tiếp tục tự gửi cached credential khi truy cập lại resource. Một nút “Logout” ở trang web **không bảo đảm** mọi browser xóa credential Basic ngay lập tức. Cách loại bỏ quyền truy cập có hiệu lực tại server là **vô hiệu hóa/rotate credential**, hoặc dùng session/token authentication khác có logout/revocation phù hợp.

### 15.2. CSRF có thể áp dụng dù server dùng Basic

Khi browser tự gắn Basic credentials cho một origin, một trang độc hại có thể tìm cách khiến browser gửi một request thay đổi trạng thái đến origin đó. **CORS không phải cơ chế chống CSRF đầy đủ**; nó chủ yếu kiểm soát việc scripts ở origin khác đọc response và một số kiểu cross-origin requests, chứ không tự ngăn mọi request được tạo.

Vì vậy nếu một web app dùng Basic authentication và có `POST`/`PUT`/`PATCH`/`DELETE` qua browser:

- Bảo vệ bằng **CSRF tokens/origin validation** theo threat model.
- Không tự động tắt Spring Security CSRF chỉ vì API “stateless”.
- Xác định liệu trình duyệt có thể gọi API trực tiếp với cached Basic credentials hay không.
- Chỉ tắt CSRF cho những endpoints thực sự không dùng browser cookie/Basic auto-auth theo risk assessment rõ, ví dụ machine-to-machine API chỉ dùng request-specific header từ client riêng.

### 15.3. HSTS và HTTPS ở phía browser

`Strict-Transport-Security` có thể hướng dẫn **browser hỗ trợ HSTS** chỉ dùng HTTPS cho hostname sau khi policy được chấp nhận (hoặc preload khi phù hợp). HSTS hữu ích để giảm nguy cơ chuyển hướng sang HTTP khi người dùng gõ URL, **không thay TLS**, không thay certificate validation, và không buộc mọi Java HTTP clients hoạt động như browser.

Một header response ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000
Cache-Control: no-store
~~~

Chính sách HSTS còn liên quan subdomains/preload và rủi ro rollout; chỉ bật `includeSubDomains` khi toàn bộ subdomains đáp ứng HTTPS. Đừng đưa một header mẫu vào production mà chưa kiểm tra hạ tầng và thời gian rollback.

### 15.4. Không cache dữ liệu xác thực nhạy cảm sai phạm vi

Response cho authenticated endpoints có thể chứa thông tin người dùng/đơn hàng. Để tránh shared proxy cache hoặc browser lưu nội dung nhạy cảm không cần thiết, cân nhắc:

~~~http
Cache-Control: private, no-store
~~~

Khi response dành riêng cho user/tenant, mặc định thiết kế bảo thủ; nếu có nhu cầu cache dữ liệu công khai hoặc 304 conditional response, phải phân tích RFC 9111 và policy CDN/proxy. **Không** dùng `Cache-Control: public` hoặc đưa response có user-specific data vào cache dùng chung mà không có khóa cache và authorization phù hợp.

## 16. TLS, timeout, retry và xử lý lỗi xác thực

Một lỗi HTTP client không luôn nằm ở cùng tầng:

~~~text
Client có URI + Basic credentials
   |
   +-- Chọn proxy/route và phân giải DNS
   +-- TCP connect
   +-- TLS handshake: trust/hostname/SNI/CA
   +-- Gửi HTTPS request với Authorization
   +-- Server xác thực Basic và kiểm tra quyền
   +-- Server trả 200/401/403/429/503
   +-- Đọc body/parse JSON
   |
Business operation hoàn tất hoặc lỗi
~~~

### 16.1. Phân loại lỗi và hành động

| Triệu chứng | Có HTTP response từ Inventory? | Nên xử lý |
| --- | --- | --- |
| DNS resolution failure | Chưa | Kiểm tra DNS/network/config, timeout và retry policy |
| TCP connect refused/timeout | Chưa | Kiểm tra route/port/upstream availability |
| TLS certificate không tin cậy | Chưa có HTTP response hợp lệ | Sửa truststore/certificate, **không tắt verify** |
| Hostname mismatch | Chưa | Sửa hostname/SAN/service discovery |
| TLS protocol/cipher mismatch | Chưa | Sửa TLS versions/policy hai phía |
| HTTP 401 + Basic challenge | **Có** | Kiểm tra credential, charset, realm, secret rotation |
| HTTP 403 | **Có** | Kiểm tra quyền/tenant, không retry mù |
| HTTP 407 + Proxy-Authenticate | Response từ proxy | Kiểm tra proxy config/credential riêng |
| HTTP 429/503 | Có thể từ origin/gateway | Retry hữu hạn theo contract, `Retry-After` khi có |
| HTTP 200 JSON malformed | Có | Lỗi dữ liệu/decoder, không coi là auth |
| Read timeout sau khi server xử lý POST | Có thể response đã bị mất | Xác định outcome chưa rõ; idempotency/reconciliation |

Không dùng khối `catch (Exception)` rồi trả “unauthorized” cho mọi lỗi; nó che giấu TLS/network incidents. Ngược lại, không retry 401 vô hạn như một network failure: password sai thường không tự đúng sau 200 ms.

### 16.2. Secret rotation và retry giới hạn

Một ứng dụng có thể rơi vào trường hợp credential v1 bị thu hồi trong khi một request vẫn dùng v1:

~~~text
Attempt 1: HTTPS -> Basic v1 -> HTTP 401
Refresh secret provider (có giới hạn, theo policy)
Attempt 2: HTTPS -> Basic v2 -> HTTP 200
~~~

Đó là ví dụ về **refresh và thử lại có kiểm soát**, không phải quy tắc phổ quát. Hãy:

1. Phân biệt 401 do credential hết hạn/rotate với 401 do user sai quyền hoặc charset không tương thích.
2. Chỉ refresh khi secret provider được phép, không gọi provider trên mọi lỗi/attempt.
3. Không retry vô hạn nếu v2 cũng sai; có alert và fail-closed.
4. Với POST có tác dụng phụ, chỉ thử lại nếu server contract bảo đảm idempotency/operation outcome. Một response 401 từ origin thường nghĩa là chưa được xử lý nghiệp vụ, nhưng **không giả định** điều đó qua mọi proxy/custom authentication flow nếu chưa có contract.

### 16.3. Retry khi TLS lỗi là sai hướng

Một chứng chỉ hết hạn, hostname không trùng hoặc truststore bị cấu hình sai thường không tự được sửa bằng thêm attempts. Một client **không được tự động fallback từ HTTPS sang HTTP**, không tự xóa `Authorization` rồi yêu cầu backend chấp nhận “guest mode”, và không bật “trust all” để giảm tỉ lệ lỗi. Hãy fail closed, giám sát và sửa nguyên nhân gốc.

## 17. Observability: đo xác thực nhưng không để lộ credentials

HTTP Basic header dễ bị ghi nhầm bởi:

- HTTP wire logging/debug logging của Apache HC5, OkHttp, Reactor Netty hoặc proxy.
- Request/response logging interceptors mà không redact.
- Error/tracing middleware gom mọi headers thành attributes.
- Access logs chứa `userinfo` nếu username/password bị nhúng trong URL.
- Exception messages/heap dumps hoặc APM snapshots.
- CI test logs khi in toàn bộ `MockHttpServletRequest`.

### 17.1. Một sự kiện log an toàn

~~~json
{
  "event": "inventory_authentication_failed",
  "dependency": "inventory",
  "route": "/api/stocks/{sku}",
  "method": "GET",
  "status": 401,
  "principalAlias": "orders-service",
  "credentialVersion": "v2",
  "traceId": "trace-example-682"
}
~~~

Đây là metadata minh họa; `principalAlias` và `credentialVersion` chỉ được ghi khi không gây tiết lộ thông tin nhạy cảm theo policy. Không đưa raw `Authorization`, password, `Proxy-Authorization`, session/token hoặc thông tin cá nhân vào log.

### 17.2. Metric nên có

| Tín hiệu | Nhãn an toàn | Công dụng |
| --- | --- | --- |
| Số HTTP 401/403 theo dependency | dependency, route template, status | Phát hiện credential rotate/authorization sai |
| TLS handshake failures | dependency, TLS error category | Phát hiện cert/truststore/scheme lỗi |
| Số lần secret refresh | credential alias/version class | Phát hiện refresh loop và rotation |
| Proxy 407 | proxy alias, status | Tách proxy auth khỏi origin auth |
| Basic challenge count | dependency, realm alias (cardinality giới hạn) | Phát hiện server/transport đổi authentication flow |
| Redirect blocked | dependency, reason category | Phát hiện URL bất thường hoặc host mới |
| HTTP latency và retries | dependency, attempt/status group | Phân biệt lỗi auth với nghẽn transport |
| Unauthorized access attempts | endpoint/authority category | Phát hiện brute force hoặc scope sai |

Không dùng username không kiểm soát, raw password, full URL query hoặc Basic token làm metric label vì **lộ dữ liệu và tăng cardinality**. Các metric/trace chỉ giúp phân tích hiện tượng, không thay thế audit credential store và kiểm tra transport.

## 18. Kiểm thử: chứng minh Basic đúng và credential không rời kênh an toàn

Một bài test chỉ assert “server trả 200” chưa chứng minh **không lộ credential**, vì code có thể đã gửi password qua HTTP thường hoặc forward nó sang host khác trước khi nhận 200. Nên có hai lớp:

1. **Unit/HTTP mock tests** cho format Base64, header, method, status mapping và policy không retry.
2. **Integration tests qua socket/TLS thật** cho certificate, hostname, proxy/redirect, reset, timeout và lifecycle resource.

### 18.1. Kiểm tra chuẩn mã hóa theo RFC 7617

Ví dụ JUnit 5 dùng hàm `BasicCredentials.toHeader` đã giới thiệu:

~~~java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BasicCredentialsTest {
    @Test
    void followsRfc7617AsciiExample() {
        String header = BasicCredentials.toHeader(
                "Aladdin", "open sesame", StandardCharsets.UTF_8);
        assertEquals(
                "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ==",
                header);
    }

    @Test
    void rejectsColonInUsername() {
        assertThrows(IllegalArgumentException.class, () ->
                BasicCredentials.toHeader(
                        "service:admin", "secret",
                        StandardCharsets.UTF_8));
    }

    @Test
    void allowsColonInPassword() {
        String header = BasicCredentials.toHeader(
                "service", "one:two", StandardCharsets.UTF_8);
        assertEquals(
                "Basic c2VydmljZTpvbmU6dHdv",
                header);
    }
}
~~~

Các test chỉ dùng credential **mẫu công khai**, không đưa password production vào source/test logs. Một test bổ sung nên kiểm tra username/password Unicode được normalize NFC theo contract; với ISO-8859-1, test reject ký tự không biểu diễn được.

### 18.2. Kiểm tra RestClient gửi header đúng

Sử dụng Spring Test `MockRestServiceServer` để assert request, **không cần mở socket**:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

class InventoryRestClientTest {

    @Test
    void usesBasicHeaderForInventoryGet() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        server.expect(requestTo(
                        "https://inventory.example/api/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "Authorization",
                        "Basic QWxhZGRpbjpvcGVuIHNlc2FtZQ=="))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        InventoryRestClient gateway =
                new InventoryRestClient(restClient);
        StockDto stock = gateway.getStock(
                "SKU-42", "Aladdin", "open sesame");

        assertEquals(7, stock.available());
        server.verify();
    }
}
~~~

Ví dụ dùng `StockDto`/`InventoryRestClient` ở phần 11; cần dependencies Spring Web, Spring Test, Jackson JSON converter và JUnit 5 tương thích. `MockRestServiceServer` kiểm tra **logic header và DTO**, nhưng không chứng minh TLS handshake, certificate validation, redirect của JDK transport hay hoạt động connection pool.

### 18.3. Test 401 và mapping lỗi thay vì retry mù

Một server mock có thể trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="inventory", charset="UTF-8"
Cache-Control: no-store
~~~

Kỳ vọng client:

1. Phân loại là lỗi **authentication** với dependency name là Inventory.
2. Không log `Authorization` hoặc raw username/password.
3. Không retry vô hạn; nếu có cơ chế refresh secret, tối đa số attempts được contract cho phép.
4. Không biến lỗi thành `StockDto(available=0)`.
5. Đóng/tiêu thụ response body dù status lỗi để không làm cạn connection pool.

**Lưu ý với Spring Security:** tài liệu Spring Security mô tả một số trường hợp request có `X-Requested-With: XMLHttpRequest` được xử lý đặc biệt để không hiện Basic login dialog trong browser; mặc định có thể bỏ header `WWW-Authenticate` và body của response 401. Khi kiểm thử một triển khai cụ thể, đừng suy luận mọi 401 do framework tạo đều có cùng biểu diễn header trên mọi loại request; đối chiếu cấu hình `AuthenticationEntryPoint`. Hợp đồng HTTP authentication thông thường vẫn yêu cầu challenge cho 401.

### 18.4. Kiểm thử TLS thực và negative cases

Dùng một HTTPS mock server có certificate thử nghiệm và một client truststore **chỉ tin CA test được cấp quyền**. Nếu dùng MockWebServer/Jetty/WireMock, chọn artifact/version phù hợp; không triển khai test bằng cách tắt hostname verification:

| Case | Cách tạo | Kỳ vọng |
| --- | --- | --- |
| TLS hợp lệ, đúng hostname | Certificate test CA + SAN khớp host | HTTP request được gửi, nhận 200 |
| Certificate không được trust | HTTPS server với CA ngoài truststore | TLS handshake fail, **không** gửi Basic qua HTTP thay thế |
| Hostname mismatch | Certificate chỉ hợp lệ cho host khác | HTTPS fail theo policy |
| Certificate expired/not yet valid | Certificate thời hạn không hợp lệ | Kết nối bị từ chối |
| TLS protocol không tương thích | Server chỉ hỗ trợ version bị cấm | Fail closed, không tự giảm chuẩn |
| HTTPS → HTTP redirect | Server trả `Location: http://...` | Client **không** gửi Basic qua HTTP |
| HTTPS → host lạ | Server trả `Location: https://unknown.example` | Client chặn, không forward credential |
| HTTPS cùng host redirect | Redirect hợp lệ theo contract | Chỉ follow khi đã xác minh scope, redirect count/deadline |
| Proxy trả 407 | Corporate proxy mock | Không nhầm proxy credentials với origin credentials |
| Response 401 liên tục | Server từ chối account | Không retry storm/không body leak |
| Network reset giữa body | Server đóng socket giữa response | Transport exception, cleanup stream/pool slot |
| Shared client, hai users | Gọi song song với hai accounts | Không dùng nhầm credential của caller khác |
| Basic username UTF-8 | Server challenge `charset="UTF-8"` | Encoding/NFC phù hợp contract |
| Proxy TLS interception | Test controlled trusted proxy | Nhìn rõ boundary được phép đọc credentials |

### 18.5. Đo sự kiện “không gửi” chứ không chỉ assert exception

Khi test một redirect bị chặn, chỉ `assertThrows(SecurityException.class, ...)` là chưa đủ nếu code đã gửi credential tới server thứ hai trước khi ném lỗi. Dùng **hai mock servers**:

~~~text
HTTPS Server A (allowed)    -> 302 Location: https://Server-B/collect
HTTPS Server B (untrusted)  -> ghi lại mọi HTTP request nhận được

Expected:
  - Server A có request ban đầu theo policy.
  - Client dừng trước khi gọi B, hoặc B tuyệt đối không nhận Authorization.
  - Không có HTTP downgrade/retry khác sau lỗi.
~~~

Đối với cấu hình tắt redirect hoàn toàn, kỳ vọng **B không nhận bất kỳ request nào**. Với redirect allowlist có kiểm tra, có thể cho phép request tới B khi B thuộc danh sách được phê duyệt, nhưng phải kiểm tra chính sách secret scope/Authorization theo origin đích.

## 19. Bài thực hành: InventoryGateway dùng Basic qua TLS an toàn

**Yêu cầu:** xây một client Java gọi `GET /api/stocks/{sku}` từ Inventory; phía Inventory bật Spring Security Basic và kiểm tra authority `INVENTORY_READ`. Hệ thống chạy qua HTTPS với chứng chỉ test CA đáng tin; không mở cổng HTTP cho endpoint chứa Basic.

### 19.1. Thành phần cần dựng

~~~mermaid
flowchart LR
    A["Orders test application"]
    B["Credential provider + rotate"]
    C["InventoryGateway (JDK hoặc Spring)"]
    D["HTTPS endpoint / certificate validation"]
    E["Spring Security Basic auth"]
    F["Inventory controller"]
    A --> C
    B --> C
    C -->|"HTTPS + scoped Authorization"| D
    D --> E
    E -->|"Principal + INVENTORY_READ"| F
~~~

Nhiệm vụ cụ thể:

1. **Server:** tạo Spring Security `SecurityFilterChain` chỉ cho GET kho khi có `INVENTORY_READ`. Không hard-code password production; dùng account/password hash từ cấu hình test có kiểm soát.
2. **TLS:** server hoặc gateway có certificate test CA và SAN khớp hostname. Client trust đúng test CA, không dùng trust-all.
3. **Client:** dùng JDK HttpClient, Spring RestClient hoặc WebClient với HTTPS base URL cố định, Basic per request hoặc provider có scope rõ.
4. **Charset:** chạy test với credentials ASCII; nếu server dùng Unicode, công bố `charset="UTF-8"` và kiểm tra NFC/UTF-8.
5. **Credential lifecycle:** account v1 → v2, test client refresh đúng, tối đa attempts và không log secret.
6. **Redirect:** server trả `Location` tới host lạ hoặc HTTP; xác minh không phát credentials ngoài allowlist.
7. **Quyền:** thử một account thiếu `INVENTORY_READ`, xác nhận 403 hoặc contract tương ứng.
8. **Phân loại lỗi:** phân biệt 401, 403, 407, TLS handshake failure, connect timeout, 503, JSON sai.
9. **Quan sát:** log structured event có tên dependency/route/outcome/trace nhưng không có Authorization/PII.
10. **Resource cleanup:** lặp 100 response 401/403 và kiểm tra pool/HTTP client vẫn hoạt động, không để open response/body.

### 19.2. Yêu cầu vận hành

| Cấu phần | Chính sách ví dụ | Cần kiểm chứng |
| --- | --- | --- |
| Base URL | `https://inventory.example` | Scheme, host và port được allowlist |
| Transport | JDK HttpClient hoặc HC5 | Redirect, TLS, proxy và body cleanup đúng |
| Connect timeout | 1 giây | Không chặn vô hạn trước TCP |
| Response timeout | 2 giây | Phân biệt lỗi 401 với timeout |
| Total deadline | 3 giây cho một logical GET | Bao gồm retry/refresh policy có giới hạn |
| Secret | Chỉ từ secret provider | Không nằm trong repo/log/URL |
| TLS trust | Test CA/SAN đúng | Invalid cert/hostname phải fail closed |
| Rotation | v1 → v2 | Client dùng v2 sau refresh theo policy |
| Redirect | Mặc định cấm | Không gửi Basic tới URL không được phép |
| Logging | Route template, status và credential alias | Redact raw headers và payload nhạy cảm |

Các giá trị 1/2/3 giây **chỉ là ví dụ**. Kết quả của một test không thể xác nhận production TLS/timeout nếu môi trường/proxy khác. Chọn policy dựa vào SLA, network topology, yêu cầu bảo mật và khả năng của upstream.

### 19.3. Ma trận kết quả thực nghiệm

| Tình huống | Có TLS hợp lệ? | HTTP status / lỗi | Có Basic tới đúng host? | Có credential leak? | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Username/password đúng, đủ quyền | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Thiếu Authorization | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Password sai | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Đủ xác thực nhưng thiếu quyền | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Certificate hết hạn | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Hostname/SAN sai | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| HTTPS → HTTP redirect | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| HTTPS → host lạ redirect | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Proxy yêu cầu 407 | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| 100 lần 401 liên tiếp | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |
| Rotate secret giữa hai calls | *(kiểm)* | *(đo)* | *(kiểm)* | *(kiểm)* | *(điền)* |

### 19.4. Tiêu chí nghiệm thu

Một bài thực hành đạt yêu cầu khi:

- Basic username/password được mã hóa đúng RFC 7617 theo charset contract, không nhầm Base64 là bảo mật.
- HTTP client từ chối plain HTTP, certificate/hostname không hợp lệ và redirect bất thường **trước khi gửi credential tới nơi không được phép**.
- Server chỉ cho resource có authority phù hợp, phân loại 401/403.
- Proxy authentication 407 được tách khỏi Origin Basic 401.
- Secret không nằm trong code/URL/log/metrics; rotation có kiểm chứng.
- Lỗi 401 không gây retry storm; TLS lỗi không tự fallback sang HTTP.
- Đã test qua socket TLS thật, không chỉ mock method hoặc test mã hóa Base64.
- Việc đóng body/connection sau 401/403 được quản lý, không làm pool cạn khi lỗi liên tiếp.

## 20. Những anti-pattern phổ biến và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gửi `Authorization: Basic ...` qua HTTP thường | Lộ username/password cho người đọc mạng | Bắt buộc HTTPS trước khi gắn credential |
| Chuyển HTTP → HTTPS sau request đầu đã mang Basic | Header đã có thể lộ ở hop HTTP đầu | Client gọi HTTPS ngay từ đầu, không “thử HTTP trước” |
| Cho rằng Base64 đã mã hóa password an toàn | Có thể decode password tức thì | TLS, secret store, redaction và rotation |
| Tắt TLS certificate validation | Có thể đưa password cho server giả mạo/MITM | Cài đúng CA/truststore và hostname verification |
| Dùng `NoopHostnameVerifier` để qua test | Chấp nhận chứng chỉ của host khác | Sửa DNS/certificate SAN/hostname |
| Tự follow redirect sang host khác | Có nguy cơ forward Basic hoặc metadata nhạy cảm | Cấm hoặc kiểm soát scheme/host/port mỗi hop |
| Dùng `url.startsWith("https://inventory.example")` | Host `inventory.example.evil.example` vẫn khớp prefix | Parse URI, so origin chính xác |
| Dùng URL `https://user:pass@host/path` | Secret vào logs, history, error reports | Tách secret khỏi URL, dùng scoped header/provider |
| Gửi credential Inventory sang Pricing | Vượt trust boundary, lộ quyền | Mỗi dependency có credential/client riêng |
| Dùng một Basic token dài hạn cho mọi microservices | Một rò rỉ ảnh hưởng mọi hệ thống | Least privilege, rotation, tách account/scope |
| Đặt password trong `application.yml` commit Git | Secret bị chia sẻ/đưa vào artifact | Secret manager/secure mount và hạn chế quyền |
| Bật full wire logging không redact | Lộ Basic header và payload | Mask `Authorization`, `Proxy-Authorization`, cookies |
| Lưu Basic header pre-encoded vô hạn | Không nhận credential rotate, khó revoke | Secret provider/credential refresh theo policy |
| Nhầm 401 với 403 | Retry password khi thiếu quyền | Tách authentication và authorization |
| Nhầm 407 proxy với 401 origin | Gửi password đến proxy/sai server | Dùng đúng header/credential domain |
| Retry 401 vô hạn | Lockout, tăng tải, không sửa sai | Refresh secret hữu hạn, fail-closed |
| Retry TLS error bằng cách chuyển sang HTTP | Bỏ bảo vệ kênh truyền | Dừng và sửa trust/certificate |
| Mặc định Unicode credentials luôn dùng UTF-8 | Lỗi interoperability với legacy servers | Thỏa thuận charset và NFC theo RFC |
| Dùng `String.split(":")` để parse decoded Basic | Password có dấu `:` bị cắt sai | Phân tách tại dấu `:` đầu tiên |
| Tin `X-Forwarded-Proto` do client tự gửi | Giả mạo HTTPS khi backend HTTP | Chỉ tin proxy được xác thực/kiểm soát |
| Tắt CSRF vì “API stateless” dùng Basic từ browser | Browser có thể tự gửi Basic vào request giả mạo | Đánh giá CSRF và browser auth behavior |
| Cho rằng Basic đã phân quyền toàn bộ URL | Account có thể truy cập resource vượt quyền | RBAC/ABAC theo endpoint, tenant, resource |
| Đưa `Authorization` vào metric label | Lộ secret, cardinality cao | Chỉ ghi dependency, route template, status group |
| Giữ raw response 401/403 chưa đóng | Connection pool bị cạn khi lỗi tăng | Đóng body/response theo HTTP client contract |
| Dùng tài khoản root/admin cho GET Inventory | Credential leak có blast radius rất lớn | Account chỉ có `INVENTORY_READ` |
| Bỏ mTLS/TLS hop nội bộ vì “gateway đã HTTPS” | Header Basic có thể lộ ở backend network | Bảo vệ và xác thực mọi hop chứa secret |

### 20.1. Checklist review trước khi triển khai

- [ ] Có mô hình trust boundary từ client, proxy/ingress tới origin backend?
- [ ] Mọi hop xử lý password/Basic header có được bảo vệ bởi TLS hoặc boundary được đánh giá rõ?
- [ ] Client xác minh certificate chain/SAN/hostname và không cho trust-all?
- [ ] URL chỉ được tạo từ base host tin cậy, không có userinfo; scheme luôn HTTPS?
- [ ] Redirect được tắt hoặc revalidate mỗi hop, không forward credentials ra host lạ?
- [ ] Proxy authentication tách biệt origin authentication?
- [ ] Charset/normalization được công bố và test với credentials thực tế theo contract?
- [ ] Secret được cấp qua secret provider, có least privilege, rotation, revocation?
- [ ] Authorization được thực hiện trên server theo principal/tenant/resource?
- [ ] Browser-based Basic auth có CSRF và logout threat model?
- [ ] Logs, metrics, tracing, errors và cache không giữ raw credentials/PII?
- [ ] TLS errors, 401/403/407, network timeout được phân loại riêng, không retry mù?
- [ ] Body của 401/403/5xx được đóng/released, không gây connection leak?
- [ ] Negative integration tests xác minh không có credential gửi tới host lạ/HTTP?

## 21. Câu hỏi tự kiểm tra

1. Basic Authentication theo RFC 7617 mã hóa username/password theo trình tự nào?
2. Vì sao Base64 không bảo vệ password trước người đọc HTTP header?
3. Dấu hai chấm đầu tiên trong decoded Basic có ý nghĩa gì? Username có được chứa dấu `:` không?
4. Password có dấu `:` có hợp lệ không và server nên parse ra sao?
5. Những ký tự nào không được chứa trong username/password theo RFC 7617?
6. `Authorization: Basic` khác `Authorization: Bearer` ở bản chất credential thế nào?
7. `401` khác `403` ở bước authentication/authorization nào?
8. Vì sao một HTTP 401 thông thường có `WWW-Authenticate`? `realm` dùng để làm gì?
9. `407` và `Proxy-Authenticate` khác gì với `401` và `WWW-Authenticate`?
10. Khi client được challenge `charset="UTF-8"`, việc normalize NFC và mã hóa bytes nên diễn ra thế nào?
11. RFC 7617 có bắt charset mặc định phải luôn là UTF-8 khi không có challenge không?
12. Overload `HttpHeaders.setBasicAuth(username, password)` của Spring mặc định dùng charset nào?
13. Client và server không thống nhất charset có thể dẫn đến lỗi gì dù password nhìn giống nhau?
14. HTTPS/TLS mang lại ba tính chất an toàn nào mà Basic không tự mang lại?
15. Vì sao `https://` vẫn chưa đủ nếu ứng dụng tắt certificate hoặc hostname verification?
16. TLS terminate ở gateway có bảo vệ tự động hop gateway → backend không? Khi nào cần mTLS?
17. HTTP redirect từ HTTPS về HTTP nguy hiểm thế nào với Basic preemptive?
18. Vì sao dùng `String.startsWith` kiểm tra host không đủ chống redirect/SSRF?
19. Origin gồm các thành phần nào? Đổi port có làm thay đổi origin không?
20. `Proxy-Authorization` được gửi cho ai? Có nên dùng lại password của Inventory không?
21. JDK HttpClient `Redirect.NEVER` giải quyết rủi ro nào, và nó không thay thế điều gì?
22. Làm sao cấu hình Spring RestClient/WebClient để Basic credential không bị lẫn giữa hai users?
23. Vì sao username/password có thể cần refresh dù HTTP client là singleton?
24. Basic có cung cấp logout/revocation của một browser session theo mặc định không?
25. Vì sao một web app dùng Basic và POST có thể vẫn cần chống CSRF?
26. CORS có tự động ngăn mọi request gây CSRF không?
27. Vì sao không được tắt TLS verify khi mock HTTPS server dùng certificate chưa được trust?
28. Một TLS hostname mismatch có phải là HTTP 401 từ Inventory không?
29. Nếu app nhận 401 liên tục, vì sao không retry vô hạn và không log Basic header để debug?
30. `Cache-Control: no-store` giúp giảm rủi ro nào cho authenticated response?
31. Làm sao kiểm thử một redirect không gửi Basic credential sang host B thay vì chỉ assert exception?
32. Vì sao unit test `MockRestServiceServer` chưa đủ chứng minh certificate verification đúng?
33. Server lưu password hash có loại bỏ nhu cầu dùng TLS khi client gửi Basic không?
34. Sử dụng Basic với một service account root cho mọi microservices có rủi ro gì?
35. Khi nào nên cân nhắc OAuth2 access token hoặc mTLS thay vì Basic?
36. Nếu POST dùng Basic bị read timeout sau commit, tại sao Basic không thay thế idempotency key?

## 22. Tài liệu tham khảo

- [RFC 7617 — The 'Basic' HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617): chuẩn username/password, Base64, `realm`, `charset="UTF-8"` và cảnh báo bảo mật.
- [RFC 9110 — HTTP Semantics, Authentication](https://www.rfc-editor.org/rfc/rfc9110): `401`, `403`, `407`, `WWW-Authenticate`, `Authorization` và semantics HTTP.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): quy tắc caching, Authorization và Cache-Control.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): giao thức TLS hiện đại và bảo vệ kênh truyền.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS dành cho các user agents hỗ trợ.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS version, certificate, HTTPS, mTLS và trust boundary.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication design, error handling, rate limiting và credentials.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý secret theo vòng đời, rotation và quyền truy cập.
- [Spring Framework — HttpHeaders Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpHeaders.html): `setBasicAuth`, charset default, `encodeBasicAuth` và `setBearerAuth`.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, HTTP transport và status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): request headers, reactive pipeline và response handling.
- [Spring Security — HTTP Basic Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/basic.html): `BasicAuthenticationFilter`, `SecurityFilterChain` và `WWW-Authenticate`.
- [Spring Security — Cross-Site Request Forgery (CSRF)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): browser auth behavior và CSRF protection.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTPS transport, `Authenticator`, redirects và TLS configuration.
- [JDK 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL` và `ALWAYS`.
- [OkHttp — Credentials API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-credentials/): helper tạo Basic credentials theo charset.

**Kết luận:** Basic Authentication là cơ chế HTTP đơn giản để gửi **username/password có thể tái sử dụng**, được Base64-encode chứ **không được bảo mật bởi Base64**. Muốn dùng đúng, HTTP client phải gửi credentials qua **HTTPS với certificate/hostname được xác minh**, giới hạn origin và redirect, tách proxy auth, thống nhất charset, bảo vệ secret qua vòng đời rotation và không log header. Phía server phải xác thực **và phân quyền** riêng, kiểm soát browser/CSRF khi liên quan, đồng thời phân loại đúng lỗi 401/403/407 và lỗi TLS. Một HTTP client chỉ đáng tin khi những bảo vệ đó được kiểm chứng bằng **negative integration tests**, không chỉ bằng một request 200 thành công.
