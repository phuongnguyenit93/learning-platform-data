# Thiết lập TLS, kiểm tra chứng chỉ và thương lượng giao thức qua ALPN

Một request đến `https://api.example.com/v1/orders` không được gửi dưới dạng HTTP thông thường ngay sau khi client tìm được địa chỉ IP. Với **HTTPS qua TCP**, client còn phải thiết lập **TLS (Transport Layer Security)**, xác thực danh tính của endpoint mà mình muốn liên lạc, tạo khóa bảo vệ dữ liệu và xác định phiên bản giao thức ứng dụng phù hợp. **ALPN (Application-Layer Protocol Negotiation)** là cơ chế cho phép hai phía thống nhất, chẳng hạn, sử dụng **HTTP/2** hay **HTTP/1.1** trên kết nối TLS.

Bài này nằm trong chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trọng tâm là giai đoạn **sau khi đã có đường kết nối tới endpoint và trước khi trao đổi HTTP request/response**: TLS handshake diễn ra thế nào, client kiểm tra chứng chỉ ra sao, ALPN chọn giao thức nào, và nhận diện lỗi ở đúng tầng nào. Việc hiểu phần này giúp phân tích chính xác các tình huống liên quan đến URL, header, status code, body, redirect, cache và lỗi truyền tải trong những bước tiếp theo.

## 1. TLS nằm ở đâu trong hành trình HTTP?

Xét URL:

```text
https://api.example.com:443/v1/orders?limit=10
```

Với một kết nối HTTPS **trực tiếp, mới, qua TCP**, hành trình điển hình là:

1. Client phân tích URL: scheme `https`, host `api.example.com`, port `443`, path và query.
2. Client xác định IP đích thích hợp thông qua DNS/cache/cấu hình; có thể thử IPv4 và IPv6.
3. Client thiết lập **kết nối TCP** đến địa chỉ IP và port đã chọn.
4. Client và endpoint trao đổi **TLS handshake**: thỏa thuận phiên bản TLS, thuật toán/khóa và giao thức ứng dụng (qua ALPN), đồng thời client xác thực chứng chỉ phía server.
5. Khi TLS thành công, client trao đổi dữ liệu ứng dụng đã được bảo vệ: HTTP/1.1 messages hoặc HTTP/2 frames tùy giao thức đã chọn.
6. Server xử lý request và trả HTTP response; lúc này mới có HTTP status, header và body.

```mermaid
flowchart TD
    A["URL: https://api.example.com/orders"] --> B["Xác định địa chỉ IP / chọn endpoint"]
    B --> C{"Có kết nối TLS phù hợp còn sử dụng được?"}
    C -- "Có" --> H["Gửi HTTP request trên kết nối hiện có"]
    C -- "Không" --> D["TCP three-way handshake"]
    D --> E["TLS handshake: version, key exchange, SNI, ALPN"]
    E --> F{"Kiểm tra chứng chỉ và handshake thành công?"}
    F -- "Không" --> X["Dừng kết nối / báo lỗi TLS"]
    F -- "Có" --> G{"ALPN đã chọn giao thức nào?"}
    G -- "h2" --> I["HTTP/2: preface, SETTINGS, frames/streams"]
    G -- "http/1.1" --> J["HTTP/1.1: request-line, headers, body"]
    G -- "Không chọn" --> K["Xử lý theo khả năng và chính sách của hai bên"]
    I --> H
    J --> H
    K --> H
```

Nhánh “không chọn” chỉ tiếp tục nếu client và server có cách xác định giao thức ứng dụng hợp lệ; nếu không, kết nối phải thất bại. Sơ đồ cũng giả định HTTP trên TCP; **HTTP/3** sử dụng QUIC trên UDP, với TLS 1.3 tích hợp trong quá trình thiết lập QUIC, nên không có TCP handshake độc lập.

**Không phải request HTTPS nào cũng thực hiện TLS handshake mới.** Client có thể tái sử dụng kết nối TLS đang mở, kể cả nhiều HTTP/2 streams cùng dùng một kết nối. Khi tạo kết nối mới, TLS session resumption có thể giúp giảm chi phí handshake nhưng vẫn khác với tái sử dụng một kết nối đang tồn tại.

## 2. TLS bảo vệ điều gì và không bảo vệ điều gì?

Ba mục tiêu chính của TLS trong HTTPS là:

| Tính chất | Ý nghĩa thực tế |
| --- | --- |
| **Bí mật (confidentiality)** | Nội dung HTTP truyền qua TLS được mã hóa, giúp các thiết bị chỉ chuyển tiếp gói tin không dễ đọc request path, header và body. |
| **Toàn vẹn (integrity)** | Các bản ghi TLS được xác thực, giúp phát hiện việc sửa đổi dữ liệu được bảo vệ trên đường truyền. |
| **Xác thực (authentication)** | Trong HTTPS thông thường, client xác minh rằng endpoint trình chứng chỉ phù hợp với hostname mong muốn và có chuỗi tin cậy hợp lệ. Có thể cấu hình thêm xác thực client bằng mTLS. |

TLS không tự xác định người dùng API có được phép gọi `POST /orders` hay không. **Authentication/authorization ở tầng ứng dụng**, chẳng hạn bearer token, session cookie hay quyền truy cập tài nguyên, vẫn cần được kiểm tra riêng. TLS cũng không bảo đảm server trả `200 OK`, JSON đúng schema, kết quả cache mới nhất hoặc không có lỗi nghiệp vụ.

TLS không che hoàn toàn mọi metadata kết nối: địa chỉ IP đích, timing, kích thước lưu lượng và một số thông tin handshake có thể vẫn quan sát được. Ví dụ **SNI truyền thống** có thể lộ hostname trong ClientHello. **Encrypted ClientHello (ECH)** có thể cải thiện việc che tên khi client/server và hạ tầng cùng hỗ trợ; không được mặc định mọi kết nối HTTPS đã có ECH.

**Chứng chỉ server khác khóa mã hóa nội dung:** chứng chỉ chứa thông tin danh tính và khóa công khai, hỗ trợ xác thực trong handshake; khóa đối xứng bảo vệ HTTP traffic được thiết lập từ cơ chế trao đổi khóa của phiên TLS.

## 3. TLS handshake: hai phía thỏa thuận như thế nào?

TLS handshake diễn ra trên đường kết nối đã được chuẩn bị. Với HTTPS qua HTTP/1.1 hoặc HTTP/2 thông thường, đó là **TCP**. Ví dụ sau mô tả **TLS 1.3** ở mức khái niệm, với xác thực server bằng chứng chỉ và trao đổi khóa (thường dùng ECDHE).

### 3.1. Các thông điệp chính của TLS 1.3

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS server
    Note over C,S: TCP đã ESTABLISHED
    C->>S: ClientHello: TLS versions, key_share, SNI, ALPN
    S-->>C: ServerHello: version, key_share, cipher suite
    Note over C,S: Khóa bảo vệ handshake được thiết lập
    S-->>C: EncryptedExtensions: ALPN được chọn (nếu có)
    S-->>C: Certificate: chuỗi chứng chỉ
    S-->>C: CertificateVerify: chứng minh sở hữu khóa
    S-->>C: Finished: xác nhận transcript handshake
    Note left of C: Kiểm tra chuỗi, hostname, chính sách tin cậy
    C->>S: Finished: xác nhận transcript handshake
    Note over C,S: Có thể truyền HTTP application data qua TLS
    C->>S: HTTP request được mã hóa
    S-->>C: HTTP response được mã hóa
```

* **`ClientHello`:** client cho biết phiên bản TLS hỗ trợ (qua `supported_versions`), các bộ mã phù hợp, thông tin key exchange (`key_share` khi dùng), extension **SNI** với tên server và danh sách protocol identifier **ALPN** như `h2`, `http/1.1`.
* **`ServerHello`:** server chọn tham số tương thích để hình thành bí mật phiên và khóa bảo vệ handshake; trong TLS 1.3, các thông điệp sau ServerHello thường được mã hóa.
* **`EncryptedExtensions`:** server trả các extension áp dụng cho phiên, trong đó có **ALPN đã chọn** nếu thỏa thuận sử dụng ALPN.
* **`Certificate` và `CertificateVerify`:** server gửi chứng chỉ/chuỗi cần thiết và chứng minh quyền sử dụng khóa riêng tương ứng; client kiểm tra các ràng buộc của chứng chỉ, chuỗi ký và hostname.
* **`Finished`:** hai phía xác nhận toàn vẹn transcript của handshake và kết thúc giai đoạn thiết lập; sau đó dữ liệu ứng dụng được bảo vệ bằng khóa của phiên.

Sơ đồ lược bỏ chi tiết các trạng thái khóa, việc gửi `NewSessionTicket` sau handshake và các nhánh như yêu cầu chứng chỉ client, resumed PSK, HelloRetryRequest. Trong TLS 1.3, ClientHello có thể chứa các lựa chọn được gửi lại sau HelloRetryRequest; quá trình không nhất thiết chỉ một lần trao đổi đơn giản.

**Thứ tự tin cậy quan trọng:** client phải kiểm tra thành công chứng chỉ và handshake theo chính sách trước khi coi kết nối là HTTPS đã xác thực. “TCP connected” hoặc “đã nhận Certificate” chưa đủ để xem endpoint đáng tin.

### 3.2. TLS 1.2 khác TLS 1.3 ở đâu?

| Chủ đề | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Thỏa thuận tham số | Thương lượng trong handshake với bộ mã của TLS 1.2. | Tập thuật toán được tinh gọn; `supported_versions` và `key_share` là những extension quan trọng. |
| ALPN server chọn | Thông thường thông báo trong `ServerHello`. | Thông báo trong `EncryptedExtensions` đã được bảo vệ. |
| Thời gian full handshake điển hình | Thường cần khoảng hai RTT trước khi gửi dữ liệu HTTP thông thường. | Thường khoảng một RTT cho full handshake; một số nhánh có thể dài hơn. |
| Forward secrecy | Phụ thuộc bộ mã được chọn, ví dụ ECDHE. | Thiết kế ưu tiên trao đổi khóa (EC)DHE; một số cơ chế PSK có đặc điểm khác. |
| Bảo vệ thông tin handshake | Nhiều thông điệp handshake được truyền rõ. | Phần lớn thông điệp sau `ServerHello` được mã hóa. |

Các RTT ở đây chỉ là **ước lượng giao thức**, chưa gồm DNS, TCP handshake, mất gói, thời gian xử lý và chính sách client/server. Không nên coi “TLS 1.3 = luôn nhanh hơn đúng một RTT” trong mọi lần gọi API.

Với HTTP/2 trên TLS (protocol identifier `h2`), client/server còn phải thỏa những ràng buộc giao thức, trong đó có yêu cầu TLS và bộ mã áp dụng. TLS 1.3 thường là lựa chọn hiện đại; phiên bản TLS cần được kiểm tra từ kết nối thật thay vì suy ra theo HTTP version.

### 3.3. Tái sử dụng phiên TLS, 0-RTT và an toàn request

Cần phân biệt ba cơ chế:

1. **Connection reuse:** request mới sử dụng một kết nối TCP/TLS đang mở; không phải tạo TCP connection hay TLS handshake mới.
2. **TLS session resumption:** mở kết nối mới nhưng dùng thông tin phiên trước để rút ngắn handshake nếu hai bên cho phép.
3. **TLS 1.3 early data (0-RTT):** trong những điều kiện hỗ trợ và có trạng thái phiên phù hợp, client có thể gửi một số dữ liệu ứng dụng sớm trước khi hoàn tất handshake thông thường.

**0-RTT có nguy cơ replay** (dữ liệu có thể bị phát lại) và không phù hợp với thao tác thay đổi trạng thái nếu không có biện pháp chống replay tương ứng. Không tự cho rằng client sẽ gửi `POST /payments` bằng early data, hoặc server sẽ luôn chấp nhận early data. Các hệ thống thường có chính sách hạn chế rõ ràng.

## 4. Xác thực chứng chỉ: từ khóa công khai tới tên miền đã yêu cầu

Khi mở `https://api.example.com/`, client cần xác định server đang bắt tay TLS có danh tính phù hợp với **`api.example.com`**, chứ không đơn thuần là “server có đưa ra một chứng chỉ nào đó”.

Một cấu trúc chứng chỉ thường gặp:

```text
                 Trust anchor cài trong trust store của client
                                Root CA
                                   |
                             ký chứng chỉ
                                   v
                             Intermediate CA
                                   |
                             ký chứng chỉ
                                   v
                         Leaf / server certificate
                         SAN: DNS:api.example.com
                         Public key: ...
                         Validity: notBefore → notAfter
```

Server thường gửi **leaf certificate** cùng những intermediate certificate cần thiết; root CA/trust anchor thường đã nằm trong trust store của hệ điều hành, browser hoặc runtime. Không phải lúc nào chuỗi gửi qua mạng cũng chứa root, và client có thể tìm intermediate từ cache/cơ chế khác tùy triển khai.

### 4.1. Những bước kiểm tra chính

| Kiểm tra | Câu hỏi cần trả lời | Nếu không đạt |
| --- | --- | --- |
| **Chuỗi chữ ký và trust anchor** | Có thể xây dựng đường chứng thực hợp lệ từ leaf qua intermediate đến CA được client tin cậy không? | `Unknown issuer`, `unable to get local issuer certificate` hoặc lỗi tương đương. |
| **Tên host trong SAN** | `subjectAltName` có `DNS:api.example.com` phù hợp với hostname URL không? | Hostname mismatch. |
| **Thời hạn** | Thời điểm hiện tại có nằm trong khoảng `notBefore`–`notAfter` hợp lệ không? | `Certificate expired` hoặc `not yet valid`. |
| **Mục đích và thuật toán** | Chứng chỉ/CA có quyền và thuộc tính phù hợp để xác thực server; chữ ký, khóa và thuật toán có đáp ứng chính sách không? | Chứng chỉ không được chấp nhận theo chính sách. |
| **Thu hồi và quy định của client** | Có trạng thái revocation/CT hoặc chính sách an toàn khác mà client yêu cầu không? | Từ chối hoặc cảnh báo tùy client và cách triển khai. |
| **Chứng minh sở hữu khóa** | Endpoint có chứng minh được mình sở hữu private key tương ứng với leaf certificate trong handshake không? | TLS handshake không thể xác thực thành công. |

Trên các client HTTPS hiện đại, **`subjectAltName` (SAN)** là cơ sở chính để kiểm tra tên; không dựa vào **Common Name (CN)** như một cách thay thế đáng tin cậy. Hành vi về certificate revocation (CRL/OCSP), Certificate Transparency và độ cứng của trust policy **phụ thuộc từng client/browser/runtime**, không nên hứa rằng mọi môi trường đều từ chối ngay mỗi chứng chỉ bị thu hồi.

Đối với tên nhiều cấp, wildcard phải được xử lý theo quy tắc so khớp tên chứng chỉ. Ví dụ `*.example.com` có thể phù hợp với `api.example.com` nhưng **không tự động** phù hợp với `a.b.example.com` hoặc `example.com`.

Nếu URL dùng **địa chỉ IP literal**, như `https://192.0.2.10/`, việc kiểm tra danh tính phải phù hợp với **IP address SAN** theo quy tắc xác minh địa chỉ IP. Một chứng chỉ chỉ chứa `DNS:api.example.com` thường không hợp lệ cho URL dùng IP trực tiếp, dù DNS của hostname trỏ tới IP đó.

### 4.2. Tại sao IP DNS, SNI và hostname kiểm tra chứng chỉ không giống nhau?

Hãy tưởng tượng:

```text
URL yêu cầu:   https://api.example.com/orders
DNS trả về:    203.0.113.20
TCP tới:       203.0.113.20:443
TLS SNI:       api.example.com
Chứng chỉ SAN: DNS:api.example.com
HTTP Host hoặc :authority: api.example.com
```

Ba ý nghĩa riêng biệt:

- **IP đích** là địa chỉ mạng được chọn để thiết lập kết nối; một địa chỉ có thể phục vụ nhiều hostname qua reverse proxy, CDN hoặc virtual hosting.
- **SNI (Server Name Indication)** là extension của TLS ClientHello báo server name mà client muốn liên lạc, giúp phía server chọn chứng chỉ/cấu hình phù hợp. **SNI chỉ là thông tin yêu cầu**, không phải bằng chứng danh tính hay một kết quả xác thực.
- **Tên cần xác minh** thường xuất phát từ hostname của URL ban đầu mà client đang gọi. Client phải kiểm tra chứng chỉ với tên này theo quy tắc xác minh thích hợp, dù DNS có CNAME trỏ đến hostname khác. Sau khi TLS thành công, tên trong HTTP `Host` (HTTP/1.1) hoặc `:authority` (HTTP/2) giúp định tuyến request ở tầng HTTP.

Đổi DNS từ IP A sang IP B không tự thay đổi hostname trong URL, SNI hay danh tính cần xác thực. Ngược lại, nhập thẳng IP của origin vào URL thường đổi **tên được xác thực**, dễ gây certificate mismatch.

> **Ghi nhớ:** `DNS thành công`, `TCP kết nối thành công`, `TLS xác thực thành công` và `HTTP response thành công` là bốn trạng thái khác nhau. Đừng lấy bằng chứng của tầng trước để kết luận tầng sau.

### 4.3. CA công cộng, CA nội bộ và chứng chỉ tự ký

- **CA công cộng:** thường được browser/runtime tin cậy nếu root của CA có trong trust store và chứng chỉ tuân thủ chính sách.
- **CA nội bộ:** có thể dùng cho dịch vụ doanh nghiệp; các client cần được cấu hình tin cậy root phù hợp. Một máy đã tin CA nội bộ không có nghĩa mọi client bên ngoài cũng tin.
- **Self-signed leaf certificate:** có thể được client tin cậy khi được cấu hình như trust anchor/được pin theo cơ chế phù hợp, nhưng mặc định thường không được những client công cộng tin cậy.

Trong môi trường phát triển, việc thêm CA nội bộ vào trust store có kiểm soát sẽ giữ được cơ chế xác thực TLS. Tùy chọn bỏ kiểm tra chứng chỉ như `curl -k`/`--insecure` làm mất bước xác minh quan trọng; không dùng cách đó như giải pháp cho môi trường thật.

### 4.4. Xác thực hai chiều (mTLS)

Trong HTTPS thông thường, **client xác thực server**; server có thể xác thực ứng dụng bằng token/cookie ở tầng HTTP. Với **mutual TLS (mTLS)**, server còn yêu cầu client trình chứng chỉ và chứng minh quyền sở hữu khóa riêng tương ứng. Server sẽ áp chính sách tin cậy/định danh của chính nó để quyết định có chấp nhận client hay không.

mTLS xác thực client ở tầng kết nối, nhưng vẫn không tự giải quyết mọi quy tắc **authorization** theo từng tài nguyên (chẳng hạn người dùng A được đọc đơn hàng nào). Hệ thống có thể dùng cả mTLS và OAuth/token trong HTTP.

## 5. ALPN: thỏa thuận HTTP/1.1 hay HTTP/2 trong TLS

ALPN là **TLS extension để thỏa thuận giao thức ứng dụng** trên một kết nối TLS. Client gửi **danh sách giao thức mà nó sẵn sàng sử dụng**, server chọn một giao thức tương thích nếu có thể.

Ví dụ:

```text
ClientHello:
  SNI  = api.example.com
  ALPN = ["h2", "http/1.1"]

Server lựa chọn:
  ALPN = "h2"

Sau TLS:
  Client gửi HTTP/2 connection preface và các frame HTTP/2
```

Một phiên khác có thể chọn `http/1.1` nếu server không hỗ trợ `h2` hoặc theo chính sách của server:

```text
ClientHello:
  ALPN = ["h2", "http/1.1"]

Server lựa chọn:
  ALPN = "http/1.1"

Sau TLS:
  Client gửi "GET /v1/orders HTTP/1.1" + headers + CRLF...
```

**ALPN không chọn phiên bản TLS.** Phiên bản TLS như 1.2/1.3 được thỏa thuận bởi cơ chế của TLS; `h2`/`http/1.1` là lựa chọn **HTTP application protocol**. `Accept: application/json` là **content negotiation ở tầng HTTP** và không có tác dụng chọn HTTP/2 qua ALPN.

### 5.1. Bảng quyết định thực tế

| Client đề nghị | Server hỗ trợ/chọn | Kết quả khi kết nối TLS thành công |
| --- | --- | --- |
| `h2` và `http/1.1` | Chọn `h2`. | Dùng HTTP/2 frames, multiplexing và streams. |
| `h2` và `http/1.1` | Chọn `http/1.1`. | Dùng HTTP/1.1 request/response framing. |
| Chỉ `http/1.1` | Chọn `http/1.1`. | HTTP/1.1; không tự dùng HTTP/2. |
| Chỉ `h2` | Server không thể/không chấp nhận `h2`. | Có thể lỗi do không có protocol chung, tùy chính sách/triển khai. |
| Không dùng ALPN | Cả hai có quy ước/phương pháp hợp lệ khác để chọn giao thức. | Có thể dùng HTTP/1.1 theo cấu hình; không được suy tự động là HTTP/2. |

Một server hỗ trợ HTTP/2 ở một endpoint không có nghĩa mọi proxy, client và đường kết nối đều đàm phán được `h2`. Ngược lại, bật `--http2` ở công cụ không bảo đảm HTTP/2 thực tế; cần quan sát **ALPN được chấp nhận và HTTP version đã dùng**.

### 5.2. Sau ALPN, dữ liệu HTTP khác nhau như thế nào?

**Nếu chọn `http/1.1`**, client gửi request-line và header theo HTTP/1.1:

```http
GET /v1/orders?limit=10 HTTP/1.1
Host: api.example.com
Accept: application/json

```

**Nếu chọn `h2`**, client phải tuân thủ HTTP/2: connection preface, SETTINGS, các frame và stream. Request được biểu diễn bằng pseudo-header và header trong binary framing; minh họa logic:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

Đây không phải một block văn bản có thể tự gửi qua socket để tạo request HTTP/2. HTTP/2 mã hóa các header block và gói chúng thành frame. **Chọn `h2` không được gửi request-line HTTP/1.1**, và **chọn `http/1.1` không được gửi HTTP/2 preface**.

HTTP/2 cho phép multiplex nhiều stream trên cùng một kết nối TLS/TCP, nhưng vẫn chịu tác động của head-of-line blocking ở tầng TCP nếu mất segment. HTTP/1.1 thường tái sử dụng kết nối persistent để gửi nhiều request theo thứ tự.

### 5.3. Những ngoại lệ cần nhận biết

- **HTTP/2 cleartext (`h2c`):** có thể hoạt động trên `http://` với cơ chế prior knowledge hoặc HTTP/1.1 Upgrade trong các triển khai hỗ trợ; không có TLS nên **không dùng ALPN TLS** trong trường hợp đó. Browser và proxy công cộng không nhất thiết hỗ trợ `h2c`.
- **HTTP/3:** dùng **QUIC/TLS 1.3**, ALPN protocol identifier thường là `h3` (có thể có biến thể theo cơ chế triển khai). Không đặt HTTP/3 lên kết nối TCP của HTTP/2. Việc client biết server hỗ trợ HTTP/3 có thể đến từ `Alt-Svc`, bản ghi DNS HTTPS/SVCB hoặc cấu hình.
- **WebSocket:** khi kết nối dùng HTTP/1.1, cơ chế upgrade diễn ra bằng thông điệp HTTP; với HTTP/2 có cơ chế riêng như extended CONNECT. Đây là chức năng tầng HTTP, không phải chọn WebSocket thay HTTP bằng ALPN trong HTTPS thông thường.

## 6. Phân biệt lỗi TLS với lỗi HTTP và lỗi kết nối

Một lỗi xuất hiện trong giai đoạn TLS có thể khiến client **chưa gửi được HTTP request**, vì vậy không có HTTP `401`/`404`/`500` từ origin để phân tích. Bảng sau giúp đặt lỗi đúng tầng:

| Hiện tượng | Giai đoạn thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `Could not resolve host` / `NXDOMAIN` | Phân giải tên. | URL hostname, DNS/cache, VPN, proxy. |
| `Connection refused` / TCP timeout | TCP/đường mạng. | IP, port, route, firewall, listener. |
| TLS protocol version/cipher mismatch | TLS handshake. | Phiên bản TLS, bộ mã, cấu hình server và client. |
| `certificate verify failed`, unknown CA | Xác thực chứng chỉ. | Chain/intermediate, trust store, private CA, CA bundle. |
| `hostname mismatch` | Xác thực danh tính server. | URL hostname, SAN của leaf, SNI, cách dùng IP literal. |
| `certificate expired` / not yet valid | Xác thực thời gian chứng chỉ. | Hạn chứng chỉ và đồng hồ hệ thống. |
| `no application protocol` / ALPN failure | Thương lượng giao thức ứng dụng. | ALPN được đề nghị, chính sách HTTP/2/HTTP/1.1, cấu hình TLS. |
| TLS thành công, ALPN chọn `http/1.1` dù kỳ vọng `h2` | Thương lượng giao thức. | Client có hỗ trợ h2 không, server/proxy có bật h2 không. |
| Nhận HTTP `301`/`404`/`503` | Tầng HTTP sau khi có kết nối. | Redirect, URL path, ứng dụng, gateway, upstream. |
| `HTTP/2 PROTOCOL_ERROR` | Framing/điều khiển HTTP/2. | Frames, SETTINGS, proxy, stream lifecycle. |

**Không phải lỗi HTTP nào cũng do origin tạo ra.** Proxy, CDN hoặc gateway có thể gửi response HTTP và status code. Khi lỗi xuất hiện sau TLS, hãy xác định client đang bắt tay với ai và thành phần nào thực sự trả response.

### 6.1. Vì sao nhập IP trực tiếp thường gặp lỗi chứng chỉ?

Giả sử `api.example.com` phân giải tới `203.0.113.20`. Gõ trực tiếp `https://203.0.113.20/orders` làm thay đổi **hostname của URL** thành IP. Client sẽ đối chiếu chứng chỉ với IP này theo quy tắc xác thực IP. Nếu leaf chỉ có `DNS:api.example.com`, việc xác thực thất bại là đúng, dù IP đó thực sự là máy chủ của dịch vụ.

Để kiểm thử đúng một IP trong môi trường kiểm soát, công cụ có thể hỗ trợ **ghim IP kết nối nhưng giữ nguyên hostname URL/SNI/HTTP authority**. Điều này khác với bỏ kiểm tra chứng chỉ.

### 6.2. HTTPS qua proxy và TLS termination

Có hai tình huống dễ nhầm:

**Forward proxy hỗ trợ CONNECT:** client thiết lập TCP tới proxy, gửi yêu cầu CONNECT; sau khi tunnel được tạo, TLS đến origin có thể chạy **xuyên qua tunnel**. Client vẫn xác thực hostname origin. Phần TCP connect mà công cụ đo được có thể trỏ tới proxy, nên cần xem log cụ thể.

**Reverse proxy/load balancer kết thúc TLS (TLS termination):** client bắt tay TLS với endpoint đầu vào (ví dụ CDN hoặc ingress) sở hữu chứng chỉ hợp lệ cho hostname công khai. Endpoint này giải mã và chuyển request tới backend bằng một kết nối khác. Kết nối backend có thể là HTTP hoặc HTTPS tùy kiến trúc và chính sách bảo vệ nội bộ.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge / reverse proxy
    participant B as Backend
    C->>E: TCP connect + TLS (SNI, ALPN)
    E-->>C: Certificate cho hostname công khai
    Note over C,E: Client xác minh endpoint TLS tại edge
    C->>E: HTTPS request được mã hóa
    E->>B: HTTP hoặc HTTPS request nội bộ
    B-->>E: Response từ backend
    E-->>C: HTTPS response được mã hóa
```

Vì vậy, thành công ở TLS giữa client và edge **không chứng minh** backend nội bộ cũng đang dùng TLS. Cần quan sát từng chặng thay vì giả định một kết nối mã hóa duy nhất xuyên suốt toàn hệ thống.

### 6.3. Redirect và connection reuse

Khi nhận response redirect tới **origin khác** (`https://api.example.com` → `https://auth.example.org`), client thường phải xác định kết nối phù hợp cho origin đích; có thể cần DNS, TCP và TLS handshake mới. Không được dùng chứng chỉ đã kiểm tra cho hostname cũ để mặc nhiên xác thực hostname mới.

Nếu request mới dùng cùng kết nối TLS đã được kiểm tra và còn phù hợp, client **không cần lặp lại xác minh chứng chỉ trên mỗi request**. Một số HTTP/2 client có thể coalesce kết nối giữa các origin khi đáp ứng những điều kiện nghiêm ngặt về chứng chỉ, quyền phục vụ authority và chính sách; không mặc định khác hostname phải có connection mới trong mọi trường hợp.

## 7. Thực hành: xem chứng chỉ, TLS version và ALPN

Các ví dụ sử dụng `example.com`, tên miền dành cho tài liệu và thực hành. Kết quả thay đổi theo mạng, phiên bản công cụ và khả năng của endpoint. Nếu môi trường đi qua proxy, đầu ra có thể thể hiện nhiều bước kết nối.

### 7.1. Đọc TLS/HTTP bằng curl

**Windows PowerShell:**

```powershell
# Kiểm tra tính năng build curl trước
curl.exe --version

# Xem kết nối, TLS, xác thực chứng chỉ, ALPN và HTTP response
curl.exe -v https://example.com/

# Ép phía client dùng HTTP/1.1 trên HTTPS
curl.exe -v --http1.1 https://example.com/

# Yêu cầu HTTP/2 nếu bản build có hỗ trợ
curl.exe -v --http2 https://example.com/

# Đo các mốc thời gian tích lũy
curl.exe -sS -o NUL -w 'tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} http=%{http_version}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl --version
curl -v https://example.com/
curl -v --http1.1 https://example.com/
curl -v --http2 https://example.com/

curl -sS -o /dev/null \
  -w 'tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total} http=%{http_version}\n' \
  https://example.com/
```

Cách đọc:

1. `curl --version` cho biết công cụ có được biên dịch hỗ trợ HTTP/2 hay không. Nếu không có tính năng HTTP2, `--http2` không thể chứng minh gì về server.
2. Trong `-v`, xác định địa chỉ đã kết nối, TLS version, thông tin certificate verification, ALPN mà client đề nghị và protocol được server chấp nhận. Mức chi tiết tùy phiên bản/build `curl`.
3. Tìm dòng response như `HTTP/2 200` hoặc `HTTP/1.1 200 OK`. ALPN là đầu mối quan trọng; dòng HTTP version là xác nhận kết quả giao thức phía client thực dùng.
4. `time_connect` và `time_appconnect` là **mốc tích lũy** tính từ lúc bắt đầu transfer. Với kết nối HTTPS/TCP mới, chênh lệch giữa chúng có thể phản ánh thời gian TLS. Khi có proxy, reuse hoặc giao thức khác, cần xem log trước khi kết luận.
5. `-v` có thể hiển thị một số header và thông tin nhạy cảm của request; khi chia sẻ log, phải loại bỏ token, cookie, API key và thông tin cá nhân.

Không dùng `--insecure`/`-k` để làm cho bài kiểm tra “thành công” khi mục đích đang là xác minh tính đúng đắn của TLS. Tùy chọn này cho phép bỏ bước kiểm tra chứng chỉ và che giấu nguyên nhân lỗi.

### 7.2. Quan sát certificate chain và ALPN bằng OpenSSL

Trên hệ thống có bản `openssl` phù hợp:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -alpn h2,http/1.1 \
  -verify_hostname example.com \
  -verify_return_error \
  -showcerts
```

Ý nghĩa các tùy chọn:

| Tùy chọn | Mục đích |
| --- | --- |
| `-connect example.com:443` | Chọn socket endpoint để mở kết nối. |
| `-servername example.com` | Gửi SNI để server chọn chứng chỉ/cấu hình tương ứng. |
| `-alpn h2,http/1.1` | Đề nghị danh sách HTTP application protocol qua ALPN. |
| `-verify_hostname example.com` | Kiểm tra hostname của chứng chỉ theo tên mong muốn. |
| `-verify_return_error` | Báo lỗi xác minh chứng chỉ thay vì tiếp tục bỏ qua lỗi kiểm tra. |
| `-showcerts` | Hiển thị những chứng chỉ server đã gửi qua TLS; không đồng nghĩa server đã gửi cả trust root. |

Tìm `ALPN protocol: h2` hoặc `ALPN protocol: http/1.1` và kết quả kiểm tra như `Verify return code: 0 (ok)`, đồng thời đọc cảnh báo/lỗi nếu có. Lưu ý `s_client` là **công cụ phân tích TLS**, bản thân việc bắt tay thành công không có nghĩa bạn đã gửi một HTTP request hợp lệ.

Nếu kết nối thử đến một IP nhưng cần xác thực hostname, phải giữ **SNI và hostname verification** theo tên dịch vụ; không đánh đồng `-connect` với `-servername`. Ví dụ sau chỉ minh họa cấu trúc, IP thuộc dải dành cho tài liệu nên **không phải lệnh kiểm thử dịch vụ thật**:

```text
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com
```

### 7.3. Tình huống đọc log mẫu

Giả sử một client báo:

```text
TCP: connected to 203.0.113.20:443
TLS: negotiated TLSv1.3
Certificate subjectAltName: DNS:api.example.com (matched)
Certificate chain: verified
ALPN: server accepted h2
HTTP: response 200 on stream 1
```

Có thể kết luận:

- Đường TCP tới endpoint đã thiết lập được.
- Client đã hoàn tất TLS và chấp nhận chứng chỉ theo chính sách xác minh đang áp dụng.
- Kết nối dùng HTTP/2; request và response thuộc tầng HTTP sau TLS.
- Status `200` là response HTTP mà client quan sát được; chưa đủ để kết luận toàn bộ backend phía sau proxy đều hoạt động khỏe hoặc cùng dùng TLS.

Nếu thay dòng “certificate chain: verified” bằng “`certificate verify failed`”, phải xử lý sự cố chứng chỉ dù TCP connect đã thành công. Nếu ALPN chọn `http/1.1`, client phải gửi HTTP/1.1, không tự dùng frame HTTP/2.

## 8. Bài tập tự kiểm tra

### Tình huống 1: Có IP nhưng certificate mismatch

Client mở `https://api.example.com/data`. DNS trả `203.0.113.20`, TCP tới port 443 thành công. Server gửi leaf certificate chỉ có `DNS:other.example.com`. Client báo hostname mismatch.

**Câu hỏi:** Lỗi nằm ở DNS, TCP, TLS hay HTTP? Đổi HTTP method từ GET sang POST có giúp không?

**Đáp án:** Lỗi ở **xác thực danh tính server trong TLS**; IP/TCP đã hoạt động. Chứng chỉ không khớp hostname trong URL. Đổi method không xử lý được vì request HTTP chưa được gửi dưới một kết nối TLS hợp lệ.

### Tình huống 2: HTTP/2 chỉ hoạt động trong một môi trường

Cùng URL HTTPS, môi trường A ghi `ALPN: h2`; môi trường B ghi `ALPN: http/1.1`. Cả hai đều nhận HTTP `200`.

**Câu hỏi:** Có thể khẳng định môi trường B bị lỗi TLS không?

**Đáp án:** Không. Cả hai có thể đã xác thực TLS thành công nhưng thương lượng **HTTP version khác nhau**. Cần xem tính năng HTTP/2 của client, cấu hình server, proxy và danh sách ALPN hai phía.

### Tình huống 3: Dùng IP của CDN thay hostname

Một kỹ sư gõ `https://203.0.113.20/` thay vì `https://api.example.com/` để “đi thẳng tới máy”. Server trả chứng chỉ hợp lệ cho `api.example.com` nhưng client từ chối.

**Câu hỏi:** Tại sao kết nối tới đúng IP vẫn có lỗi?

**Đáp án:** Chứng chỉ phải phù hợp với **định danh trong URL đang truy cập**. IP literal trong URL cần chứng chỉ có IP SAN phù hợp. Có thể dùng công cụ cho phép cố định IP kết nối trong khi giữ nguyên hostname/SNI/verification khi cần debug một endpoint cụ thể.

### Tình huống 4: Lỗi API sau TLS thành công

Log ghi `TLSv1.3 established; ALPN h2`, rồi request nhận `HTTP/2 503`.

**Câu hỏi:** Client có nên sửa trust store để xử lý `503` không?

**Đáp án:** Không có căn cứ để làm như vậy. Kết nối TLS đã thành công, `503 Service Unavailable` là **HTTP response** do một thành phần HTTP trả về. Cần điều tra server, gateway, upstream và chính sách retry phù hợp với request.

### Tình huống 5: Bật 0-RTT để tăng tốc thanh toán

Một service muốn gửi request thanh toán có tác dụng tạo giao dịch bằng TLS 1.3 early data vì “đã mã hóa rồi nên chắc chắn an toàn”.

**Câu hỏi:** Rủi ro bị bỏ qua là gì?

**Đáp án:** **Replay của early data**. Mã hóa không tự loại bỏ nguy cơ dữ liệu được gửi lại. Các endpoint thay đổi trạng thái cần có chính sách từ chối/kiểm soát early data và cơ chế chống replay, idempotency phù hợp.

## 9. Tổng kết hành trình

1. Với HTTPS chạy trên TCP, **TCP handshake xảy ra trước**, rồi tới **TLS handshake**, rồi mới gửi dữ liệu HTTP thông thường trên kết nối đã xác thực.
2. TLS cung cấp bảo vệ dữ liệu truyền và cơ chế **xác thực endpoint**; client phải kiểm tra chuỗi chứng chỉ, danh tính host qua SAN, thời hạn và các chính sách tin cậy phù hợp.
3. **IP đích, SNI và hostname cần kiểm tra** có vai trò khác nhau. DNS trả IP không thể thay thế kiểm tra danh tính trong chứng chỉ.
4. **ALPN chọn giao thức ứng dụng**, chẳng hạn `h2` hoặc `http/1.1`; ALPN khác cơ chế thương lượng phiên bản TLS và khác header `Accept` của content negotiation.
5. **HTTP/2 qua TLS vẫn dùng TCP** trong trường hợp `h2`; HTTP/3 sử dụng QUIC/TLS 1.3 và không có TCP handshake.
6. **Không phải mỗi request có TLS handshake mới** vì kết nối persistent/HTTP/2 multiplexing có thể dùng lại kết nối đã thiết lập. Resumption và 0-RTT là cơ chế riêng với những đặc điểm an toàn riêng.
7. Khi debug, hãy đi theo thứ tự **DNS → TCP → TLS + certificate verification → ALPN → HTTP request/response**. Lỗi ở mỗi bước cần cách sửa tương ứng; một HTTP status code chỉ có ý nghĩa khi đã tới tầng trao đổi HTTP.

Nắm chắc TLS, kiểm tra chứng chỉ và ALPN giúp bạn đọc đúng log HTTPS, không nhầm lỗi kết nối với lỗi ứng dụng, và giải thích được vì sao hai client gọi cùng URL lại có thể sử dụng HTTP/1.1 hoặc HTTP/2 khác nhau.
