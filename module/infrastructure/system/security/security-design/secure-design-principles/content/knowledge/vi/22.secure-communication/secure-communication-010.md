# Kiểm tra endpoint và hostname trong Secure Communication

## 1. Tình huống: kết nối HTTPS không có nghĩa đã kết nối đúng nơi

Một dịch vụ SaaS cần gửi sự kiện giao hàng đến endpoint webhook mà khách hàng cấu hình. Nhân viên tenant A cung cấp một URL và hệ thống thực hiện:

~~~python
# KHÔNG AN TOÀN — minh họa một anti-pattern.
response = http_client.post(
    requested_url,
    json=order_event,
    verify=False,
)
~~~

Ở đây có **hai câu hỏi bảo mật khác nhau**:

1. **Endpoint này có được phép nhận dữ liệu hay không?** URL có thể trỏ đến máy chủ nội bộ, địa chỉ metadata, tài khoản đối tác của tenant khác hoặc một endpoint do kẻ tấn công kiểm soát.
2. **Kênh mạng có xác thực đúng endpoint đã chọn hay không?** Dùng TLS nhưng bỏ xác minh chứng chỉ hoặc hostname cho phép một bên khác giả dạng đích trong những điều kiện tấn công nhất định.

Một ứng dụng có thể xác minh chứng chỉ TLS hoàn hảo nhưng vẫn gửi dữ liệu tới **một hostname không được phép**: máy chủ do kẻ tấn công sở hữu cũng có thể có chứng chỉ hợp lệ cho tên miền của họ. Ngược lại, URL được cấu hình đúng có thể bị chuyển hướng hoặc kết nối qua kênh **không xác thực server**.

Vì vậy **kiểm tra endpoint và hostname** là quá trình thiết kế và thực thi các điều kiện đảm bảo:

- Đích được chọn **phù hợp với mục đích, quyền và trust boundary**.
- Tên, scheme, port và các thành phần URL được diễn giải **đúng, không mơ hồ**.
- Kết nối được **xác thực tới danh tính server dự kiến**, không chỉ được mã hóa.
- DNS, proxy, redirect, connection reuse và các đường gọi phụ **không thay đích một cách trái phép**.
- Khi không xác minh được, hệ thống **không tự hạ cấp** sang HTTP, bỏ kiểm tra chứng chỉ hoặc chuyển sang account/endpoint rộng hơn.

Bài thuộc chương **Secure communication** trong module **Secure Design Principles**. Nó giúp vận dụng **least privilege, secure defaults, defense in depth, fail securely**, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **URL input validation, endpoint authorization, DNS resolution và TLS server identity verification**.
2. Hiểu mối quan hệ giữa **hostname, certificate SAN, SNI, HTTP Host/`:authority`, IP đích và service identity**.
3. Thiết kế cấu hình endpoint có kiểm soát, đặc biệt cho webhook, OAuth/OIDC, API đối tác và service-to-service.
4. Phân tích **SSRF, DNS rebinding, redirect, host header injection, proxy bypass** và kiểm soát egress.
5. Viết pseudocode, policy matrix, test âm tính và bằng chứng runtime cho những đường kết nối quan trọng.

## 2. Thuật ngữ: URL, endpoint, hostname và danh tính đích

Những thành phần dưới đây có liên quan nhưng **không thể thay cho nhau**:

| Thuật ngữ | Ý nghĩa | Điều cần nhớ |
|---|---|---|
| **Endpoint** | Địa chỉ/giao diện có thể nhận lời gọi theo protocol và mục đích | Một API endpoint có thể là hostname + port + path + action |
| **URL** | Tham chiếu gồm scheme, authority, path, query, fragment theo ngữ cảnh | URL được parse thành cấu trúc; không so khớp bằng chuỗi đơn giản |
| **Hostname** | Tên DNS dùng để tìm và định danh một đích trong ngữ cảnh nhất định | Có thể có nhiều IP theo thời gian |
| **IP address** | Địa chỉ mạng dùng định tuyến đến đích | IP không tự là identity của ứng dụng |
| **Port** | Điểm tiếp nhận transport của host | Port 443 không tự chứng minh HTTPS an toàn |
| **Origin** | Bộ ba scheme, host và port theo ngữ nghĩa web | Không chứa path; origin không bằng quyền trên từng API |
| **DNS resolution** | Dịch hostname thành các địa chỉ IP hoặc chuỗi ánh xạ | DNS không tự xác minh server ở tầng ứng dụng |
| **TLS certificate** | Bằng chứng khóa công khai và danh tính theo mô hình tin cậy của TLS | Phải xác minh trust chain và tên đích |
| **SAN** (*Subject Alternative Name*) | Danh sách danh tính DNS/IP được chứng chỉ khẳng định | Cơ sở phổ biến để kiểm tra hostname |
| **SNI** (*Server Name Indication*) | Tên client thông báo trong quá trình bắt tay TLS để server chọn cấu hình/chứng chỉ | Gửi SNI không đồng nghĩa đã kiểm tra chứng chỉ |
| **HTTP Host / `:authority`** | Authority được biểu diễn ở tầng HTTP | Có thể được client/proxy thay đổi; không phải bằng chứng quyền |
| **Service identity** | Danh tính workload/dịch vụ trong môi trường phân tán | Có thể dựa trên certificate, SPIFFE ID, token có audience, v.v. |

### 2.1. Phân tích một URL

~~~text
https://api.partner.example:443/v1/orders?include=status#section
│       │                   │   │         │               │
│       │                   │   │         │               └─ Fragment
│       │                   │   │         └─ Query
│       │                   │   └─ Path
│       │                   └─ Port
│       └─ Hostname
└─ Scheme
~~~

Ví dụ này dùng tên miền giả lập `partner.example`. Khi HTTP client gửi request bình thường, **fragment không được truyền trong request target tới HTTP server**; nhưng nó vẫn có thể xuất hiện trong một URL đầu vào và cần quy tắc chấp nhận/từ chối phù hợp.

Tên miền, port và path phục vụ **những quyết định khác nhau**. Một integration có thể cho phép `https://api.partner.example/v1/events` nhưng không cho phép mọi path trên cùng host, nhất là khi cùng hostname phục vụ nhiều tenant hoặc chức năng quản trị.

### 2.2. Hostname được phép không đồng nghĩa tài nguyên được phép

Giả sử `api.partner.example` hợp lệ về TLS. Nếu caller có thể chọn `/admin/export-all` thay vì `/events`, việc kiểm tra hostname vẫn chưa giới hạn **action**, **resource** hoặc **purpose**.

Muốn giảm blast radius, hãy tách:

- **Endpoint selection:** host, scheme, port, path hoặc API operation được cho phép.
- **Authentication:** danh tính của dịch vụ gọi và dịch vụ nhận.
- **Authorization:** caller được thực hiện action trên resource nào.
- **Data minimization:** thông tin nào được gửi tới đối tác.
- **Transport security:** kênh có xác thực và bảo vệ dữ liệu hay không.

## 3. Threat model: ai có thể điều khiển đích?

Các dạng đầu vào có độ tin cậy khác nhau:

| Nguồn endpoint | Người có thể thay đổi | Nguy cơ chính |
|---|---|---|
| URL hardcoded trong mã | Developer hoặc release pipeline | Cấu hình sai, nhầm production/sandbox |
| Registry cấu hình vận hành | Operator, pipeline, integration owner | Đổi endpoint/credential quá rộng, thiếu review |
| URL do tenant nhập | Tenant user hoặc admin | SSRF, exfiltration, gọi endpoint của tenant khác |
| URL trong event/webhook inbound | Đối tác hoặc message producer | Confused deputy, gọi đích không được phép |
| URL từ HTTP redirect | Server vừa được gọi | Đổi đích sang host/protocol/private IP |
| URL lấy từ API response | Hệ thống khác hoặc dữ liệu cache | Biến dữ liệu không đáng tin thành địa chỉ gọi |
| Endpoint discovery từ DNS | DNS, service discovery, resolver config | IP thay đổi, rebinding, stale cache |
| Proxy configuration | Runtime/env/operator | Route qua proxy không mong muốn, thay kiểm tra egress |
| Callback/redirect URI | Client OAuth, user hoặc app developer | Open redirect, rò token/code, callback tới sai nơi |
| Service identity metadata | PKI/identity control plane | Chứng chỉ hoặc workload identity bị cấp nhầm |

### 3.1. Mô hình tác nhân

**Tác nhân có thể là:**

- Người dùng ít quyền cố chỉ định đích mạng ngoài phạm vi.
- Admin của tenant A muốn truy cập tài nguyên tenant B.
- Đối tác bị xâm nhập trả redirect hoặc response độc hại.
- Workload nội bộ bị chiếm muốn tiếp cận metadata/control plane.
- Kẻ tấn công mạng kiểm soát đường truyền hoặc kết quả phân giải trong một số điều kiện.
- Operator vô tình bật cờ bỏ xác minh TLS hoặc cấu hình sai DNS/proxy.

Không nên giả định chỉ kẻ tấn công bên ngoài mới có thể sửa endpoint. **Một service nội bộ hoặc cấu hình triển khai vẫn là nguồn dữ liệu cần xác minh trong phạm vi nhiệm vụ**.

### 3.2. Những tài sản phải bảo vệ

- Token và credential dùng để gọi API.
- PII, dữ liệu tài chính và bí mật nghiệp vụ trong payload.
- Metadata và API quản trị nội bộ.
- Đúng tenant/account đích của một integration.
- Tính toàn vẹn của lệnh thanh toán, webhook, notification.
- Khả năng sẵn sàng khi DNS/TLS/endpoint lỗi.
- Audit và dấu vết của đích kết nối thực tế.

Một endpoint sai có thể gây **rò dữ liệu dù request vẫn trả 200**, hoặc tác động nghiệp vụ sai dù không có dữ liệu nhạy cảm.

## 4. Tách bốn bước kiểm tra trước khi gửi request

Một cách phân lớp hữu ích:

~~~mermaid
flowchart TD
    R["Endpoint từ registry/request"] --> A["1. Parse + canonicalize URL"]
    A --> B{"2. Endpoint được policy cho phép?"}
    B -- "Không" --> D["DENY, không kết nối"]
    B -- "Có" --> C["3. Resolve + kiểm soát network destination"]
    C --> E{"Địa chỉ thực và đường mạng hợp lệ?"}
    E -- "Không" --> D
    E -- "Có" --> T["4. TLS handshake + certificate/server identity"]
    T --> F{"Danh tính server khớp đích dự kiến?"}
    F -- "Không" --> D
    F -- "Có" --> H["Gửi HTTP request theo action/resource policy"]
    H --> G{"Có redirect?"}
    G -- "Có" --> A
    G -- "Không" --> I["Xử lý response, audit, retry có giới hạn"]
~~~

Sơ đồ diễn đạt **các điều kiện logic**, không có nghĩa client phải tự thay hết các lớp TLS/DNS/HTTP của thư viện. Trong implementation thực, cần dùng **HTTP client và TLS stack trưởng thành**, cấu hình chúng để mọi bước được bảo đảm kể cả retry, redirect và connection pooling.

### 4.1. Các lớp kiểm soát giải quyết những điều khác nhau

| Kiểm soát | Chặn được gì? | Không tự chặn được gì? |
|---|---|---|
| URL parsing strict | URL sai/mơ hồ, scheme/port/userinfo không hợp lệ | Endpoint hợp lệ cú pháp nhưng không được phép |
| Host/endpoint allowlist | Chỉ tới các đích được duyệt | DNS rebinding hoặc TLS MITM nếu thiếu control khác |
| DNS/IP/egress policy | Giảm truy cập private/metadata/internal destinations trái phép | Caller gửi dữ liệu nhạy cảm đến một public host không được phép nhưng lọt allowlist |
| TLS chain verification | Chứng chỉ có trust path và phù hợp tiêu chí PKI | Hostname trong chứng chỉ có đúng đích dự kiến? |
| TLS hostname verification | Bằng chứng danh tính của server trùng tên/IP đích được yêu cầu | Dịch vụ có được cấp quyền nhận dữ liệu hay action không? |
| mTLS/client authentication | Xác minh danh tính client trong giao thức có triển khai phù hợp | Quyền nghiệp vụ theo tenant/resource |
| Request authorization | Giới hạn action/resource/purpose | Đường kết nối có đang bị chuyển sang host giả không? |
| Output data minimization | Giảm dữ liệu phải chia sẻ | Thẩm quyền và danh tính người nhận |

**Có thể cần mọi lớp** trong một workflow nhạy cảm. Không nên thay URL allowlist bằng `verify=True` hay thay hostname verification bằng firewall.

## 5. URL parsing và canonicalization: tránh so khớp chuỗi mơ hồ

### 5.1. Các trường cần kiểm tra riêng

Một URL cấu hình outbound thường cần những điều kiện như:

- **Scheme:** chỉ chấp nhận `https` cho dữ liệu nhạy cảm; không để `http` fallback.
- **Hostname:** có mặt, cú pháp hợp lệ, chuẩn hóa theo một chính sách xác định.
- **Port:** chỉ các port thật sự cần, ví dụ 443 hoặc một port hợp đồng riêng.
- **Username/password trong URL:** thông thường từ chối, tránh mơ hồ parsing và rò secret.
- **Path/API operation:** giới hạn theo integration contract; không cho wildcard quá rộng.
- **Query:** chỉ các tham số được định nghĩa; không đưa token/secret vào query.
- **Fragment:** không cần cho outbound HTTP integration; nên reject nếu không có lý do.
- **URL length/control characters:** giới hạn kích thước, từ chối ký tự không mong muốn.
- **IP literal:** có chính sách rõ cho địa chỉ IP/IPv6, không mặc nhiên coi là DNS hostname.

Một danh sách “host đáng tin” không thay cho **chính sách scheme, port và path**.

### 5.2. Prefix matching là anti-pattern

~~~python
# KHÔNG AN TOÀN: URL attacker có thể có prefix giống endpoint được duyệt.
if url.startswith("https://api.partner.example"):
    send(url)
~~~

Những chuỗi có thể cần phân biệt:

~~~text
https://api.partner.example/v1/events
https://api.partner.example.attacker.example/v1/events
https://api.partner.example@attacker.example/v1/events
https://api.partner.example:8443/v1/events
http://api.partner.example/v1/events
~~~

Ở URL có ký tự `@`, phần trước `@` có thể là userinfo; **hostname thực** nằm sau `@`. Ở hostname dạng `api.partner.example.attacker.example`, prefix trông hợp lệ nhưng đó là một tên khác. Cần **parse rồi so chính xác các thành phần có cấu trúc**, không dựa vào prefix hay regex sơ sài.

### 5.3. Suffix matching cũng có thể sai

~~~python
# KHÔNG AN TOÀN: "notpartner.example" cũng có thể vượt kiểm tra mơ hồ.
allowed = host.endswith("partner.example")
~~~

Nếu thực sự cho phép một domain và subdomain của nó, phải dùng **ranh giới DNS label** thay vì suffix chuỗi:

~~~text
host == "partner.example"
HOẶC host kết thúc bằng ".partner.example"
~~~

**Nhưng** điều kiện trên vẫn chưa nói rằng **mọi subdomain đều đáng tin**. Nếu người dùng hoặc bên thứ ba có thể tạo subdomain dưới vùng đó, wildcard authorization có thể cấp quá nhiều quyền. Với integration rủi ro cao, thường ưu tiên **danh sách hostname hoặc endpoint chính xác**.

### 5.4. IDNA, Unicode, chữ hoa và dấu chấm cuối

DNS tên miền được biểu diễn theo label; hostname có thể có chữ hoa/chữ thường, Unicode/IDN hoặc dấu chấm cuối để biểu diễn tên tuyệt đối. Những biến thể này cần **chính sách canonicalization nhất quán** giữa:

1. Validation đầu vào.
2. So sánh allowlist.
3. DNS resolution.
4. SNI/TLS hostname verification.
5. HTTP Host/`:authority` và audit.

Chẳng hạn, nếu normalize bằng IDNA ở bước so allowlist nhưng HTTP client lại diễn giải Unicode khác ở bước kết nối, hai lớp có thể **không cùng xác định một hostname**. Cần dùng quy tắc IDNA/profile phù hợp của nền tảng và kiểm thử nhất quán; **không tự viết normalizer Unicode phức tạp**.

Một URL chứa **trailing dot** có thể hợp lệ trong ngữ cảnh DNS nhưng cần xử lý thống nhất khi so sánh và xác minh TLS. Không tùy tiện strip ký tự rồi coi tất cả biến thể đã được an toàn; trước hết xác định contract của client và library.

### 5.5. Các kiểu biểu diễn IP bất thường

Một số parser, runtime hoặc resolver có thể hiểu khác nhau đối với địa chỉ IPv4 dạng số nguyên, viết tắt, octal/hex hoặc IPv6 có zone identifier. Không nên dùng regex đơn giản để kết luận một host **chắc chắn không phải IP**.

Với endpoint chỉ được phép dùng hostname đã biết, dễ kiểm soát hơn khi **không chấp nhận IP literal từ client**. Nếu sản phẩm thật sự cần kết nối tới IP, phải kiểm tra địa chỉ bằng parser chuẩn, policy mạng riêng và cách xác minh danh tính TLS phù hợp.

## 6. TLS: xác minh certificate chain và hostname là hai yêu cầu

**TLS** hỗ trợ bảo mật kênh truyền và xác thực peer dựa trên chứng chỉ trong các cấu hình phổ biến. Client phải biết danh tính nào **nó dự định kết nối**, rồi so kết quả bắt tay với danh tính đó.

### 6.1. Quá trình kiểm tra server identity

Ở mức khái niệm:

1. Client xác định **expected hostname** từ endpoint đã được policy cho phép.
2. Client kết nối tới một IP phù hợp sau resolution/routing.
3. TLS handshake diễn ra; client có thể gửi expected hostname trong **SNI** nếu giao thức/cấu hình yêu cầu.
4. Server cung cấp certificate chain.
5. Client kiểm tra chain, thời hạn, key usage và các điều kiện tin cậy theo TLS stack/PKI policy.
6. Client kiểm tra **server certificate có danh tính DNS/IP phù hợp với expected target**.
7. Chỉ khi các điều kiện cần thỏa, client mới coi kết nối đã xác thực đúng peer.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS / resolver
    participant S as Target server
    C->>C: Expected host từ policy
    C->>D: Resolve expected host
    D-->>C: Candidate IP
    C->>S: TCP/QUIC transport + TLS handshake, SNI nếu áp dụng
    S-->>C: Certificate chain và TLS handshake data
    C->>C: Verify trust chain + SAN hostname + TLS policy
    alt Xác thực hợp lệ
        C->>S: HTTP request với action/scope phù hợp
        S-->>C: Response
    else Xác thực thất bại
        C-->>C: Abort; không gửi payload nhạy cảm
    end
~~~

Đây là **sơ đồ mức thiết kế**, không mô tả đầy đủ message-by-message của mọi phiên bản TLS hoặc HTTP/3. Tùy transport, TLS handshake có thể tích hợp với QUIC thay vì chạy qua TCP.

### 6.2. SAN, wildcard và hostname matching

Chứng chỉ server thường khai báo danh tính trong **Subject Alternative Name (SAN)**. Với hostname DNS, kiểm tra dạng **dNSName** theo quy tắc thư viện/chuẩn đang áp dụng; với IP literal, cần **iPAddress SAN** thích hợp. Không nên coi tên DNS khớp với một IP chỉ vì DNS resolve ra IP đó.

Ví dụ giả lập:

~~~text
Expected hostname: api.partner.example

Certificate SAN:
  DNS: api.partner.example
  DNS: files.partner.example

Kết quả về tên:
  api.partner.example    -> phù hợp
  files.partner.example  -> phù hợp nếu đó chính là expected host
  admin.partner.example  -> không được suy ra phù hợp
~~~

Chứng chỉ có nhiều SAN **không cấp quyền** gọi các host đó nếu endpoint policy của application chỉ cho phép `api.partner.example`.

Wildcard certificate có giới hạn matching; đừng tự viết luật `*` khớp mọi cấp subdomain. Ví dụ `*.partner.example` không được tự coi là khớp `a.b.partner.example`. Các quy tắc cụ thể do TLS/PKI stack tiêu chuẩn thực thi.

### 6.3. SNI không phải hostname verification

SNI chủ yếu giúp server **chọn certificate và virtual host phù hợp**. Một client có thể gửi SNI `api.partner.example` nhưng vẫn chấp nhận chứng chỉ sai nếu người viết code **tắt certificate/hostname verification**.

**Bất biến:** tên được gửi trong SNI, tên dùng để xác minh chứng chỉ và hostname mà endpoint policy cho phép phải có **mối quan hệ được định nghĩa rõ**. Không để chúng bị thay độc lập bởi input không đáng tin.

### 6.4. TLS encryption không chứng minh quyền nghiệp vụ

Kết nối tới `https://malicious.example` có thể có TLS hoàn toàn hợp lệ **cho malicious.example**. Điều đó chỉ chứng minh client đang nói chuyện với server được xác thực theo tên đó; không chứng minh **đây là CRM account của tenant A** hay có quyền nhận payload.

### 6.5. Không bỏ xác minh khi test hoặc khi gặp lỗi

~~~python
# KHÔNG AN TOÀN: anti-pattern thường gặp.
http_client.get(url, verify=False)
~~~

Các biến thể tương đương như “trust all certificates”, callback certificate validation luôn trả true hoặc hostname verifier luôn cho phép đều nguy hiểm nếu đi vào production.

Nếu môi trường dev dùng CA nội bộ, nên cấp **CA trust riêng được quản lý** hoặc certificate đúng danh tính; không biến `insecure=true` thành fallback tự động. Khi chứng chỉ hết hạn/sai tên, **dừng kết nối nhạy cảm và sửa cấu hình**, không chuyển xuống HTTP.

## 7. Phân biệt DNS resolution, IP đích và server identity

DNS xác định **đường đi ứng viên** tới một hostname; TLS xác thực **danh tính server theo certificate**; endpoint policy quyết định **hostname và dịch vụ có được phép nhận request**.

### 7.1. DNS thay đổi theo thời gian

Một hostname có thể có nhiều A/AAAA record, nằm sau load balancer hoặc thay đổi theo TTL. Có thể xảy ra:

~~~text
T0: resolve webhook.example -> public IP hợp lệ
T1: application cho phép URL
T2: HTTP client resolve lại -> private/loopback/link-local IP
T3: request tới đích không được phép
~~~

Đây là một dạng **DNS rebinding hoặc TOCTOU giữa validation và connect**, khi kẻ tấn công có khả năng ảnh hưởng DNS/trình tự resolution trong môi trường cụ thể.

### 7.2. Kiểm tra IP một lần trước kết nối chưa đủ

Anti-pattern:

~~~python
# KHÔNG AN TOÀN về mô hình: DNS có thể đổi giữa các lần resolve.
ip = dns.resolve(host)
if is_public_ip(ip):
    http_client.get("https://" + host + path)
~~~

HTTP client có thể resolve hostname **một lần nữa** lúc kết nối; kết quả kiểm tra đầu tiên không còn ràng buộc với **socket thực**.

Một thiết kế có thể cần **custom resolver/transport** giữ liên kết giữa địa chỉ đã được kiểm tra và kết nối; đồng thời vẫn dùng **expected hostname gốc** cho SNI và certificate verification. Giải pháp cụ thể phụ thuộc HTTP client, DNS, proxy và network topology.

### 7.3. Một hostname có nhiều IP

Khi resolver trả nhiều địa chỉ:

- Phải có chính sách xem **từng ứng viên** có được phép không.
- Nếu client chọn địa chỉ khác, địa chỉ được chọn vẫn phải chịu policy.
- Phải xử lý IPv4 **và IPv6**, không chỉ một họ địa chỉ.
- Connection pooling, retry hoặc failover không được chuyển sang IP ngoài phạm vi.
- Cần biết traffic thực sự đi qua proxy/service mesh nào để đặt control ở nơi có hiệu lực.

Nếu không thể bảo đảm ràng buộc IP đúng tại application, **egress gateway/firewall** chặn mạng nội bộ hoặc metadata có thể là một lớp phòng vệ bổ sung quan trọng. Nó cũng không thay việc xác minh TLS/hostname.

### 7.4. IP và hostname xác thực khác nhau

Giả sử cần gọi `api.partner.example`, DNS trả IP `203.0.113.20` (địa chỉ ví dụ dành cho tài liệu). Client có thể mở kết nối TCP tới IP đó **nhưng phải xác minh TLS theo `api.partner.example`** nếu đó là danh tính dự kiến.

Không đổi expected hostname thành IP vừa resolve chỉ để “cho chứng chỉ khớp”; điều đó làm mất mối liên kết giữa **endpoint đã được chọn** và **server identity**.

### 7.5. DNSSEC và DNS-over-HTTPS có vai trò riêng

Các cơ chế bảo vệ DNS có thể hữu ích trong một số threat model, nhưng **không thay certificate hostname verification** và cũng không xác nhận một hostname được phép nhận dữ liệu của tenant. Ngay cả DNS chính xác, một URL do attacker sở hữu vẫn có thể dẫn đến exfiltration nếu policy cho phép gọi tùy ý.

## 8. SSRF: URL là dữ liệu hay là quyền điều khiển network?

**Server-Side Request Forgery (SSRF)** xuất hiện khi một tác nhân ảnh hưởng đích kết nối mà server thực hiện, rồi lợi dụng quyền mạng/danh tính của server để gọi tài nguyên ngoài phạm vi tác nhân đó.

### 8.1. Các đích cần phân loại

| Đích | Vì sao cần lưu ý? |
|---|---|
| Loopback (IPv4/IPv6) | Endpoint quản trị chỉ bind local |
| Private network | Service nội bộ và cơ sở dữ liệu không public |
| Link-local | Các dịch vụ metadata hoặc giao diện host nội bộ có thể lộ |
| Cloud instance metadata | Có thể chứa credential hoặc token theo cấu hình nền tảng |
| Kubernetes control plane/service | Có khả năng thao tác quản trị nếu workload có quyền |
| Unix socket/định dạng URI khác | Có thể mở đường tới daemon hoặc file cục bộ nếu library hỗ trợ |
| Đích Internet của attacker | Có thể nhận dữ liệu dù IP hoàn toàn public |
| Partner account của tenant khác | Truyền dữ liệu sai người nhận ngay trên hostname hợp lệ |

Ví dụ địa chỉ trong tài liệu phải được hiểu theo **phân loại địa chỉ của môi trường**, không suy rằng mọi private address luôn bị cấm. Service-to-service hợp lệ có thể cần private IP; quan trọng là **đường nào được phép gọi**, từ danh tính nào và theo purpose nào.

### 8.2. Chính sách outbound nên ưu tiên allowlist có mục đích

Với connector đến một API đối tác cố định, một mẫu hữu ích là:

~~~text
Allowed:
  HTTPS
  Exact host: api.partner.example
  Port: 443
  Path prefix theo contract: /v1/events/
  Provider account: account đã xác minh cho tenant A
  TLS: verify chain + expected hostname
  Redirect: disabled hoặc kiểm tra lại từng hop
  Credentials: audience/scope cho đúng provider

Denied:
  Schemes khác
  Username/password trong URL
  Host/IP/port ngoài contract
  Endpoint tùy ý do request body chỉ định
  Redirect sang private/internal/host không cho phép
~~~

Đây là **mô tả mục tiêu chính sách**, chưa phải cấu hình tự có hiệu lực. Một path prefix phải được so sánh sau khi xử lý URL đúng theo parser/server; **path prefix không tự tạo quyền** trên object.

### 8.3. Network egress là một lớp độc lập

Khi có dữ liệu nhập từ tenant để tạo webhook URL, nên cân nhắc egress proxy/gateway có thể thực thi:

- Chỉ scheme/protocol và port cần thiết.
- Hạn chế truy cập localhost, link-local, metadata, private network khi chức năng không yêu cầu.
- Kiểm soát DNS resolution và đích kết nối thực.
- Logging an toàn về destination/policy decision; không ghi secret.
- Các workload/namespace khác nhau có chính sách egress khác nhau.

**NetworkPolicy/firewall không hiểu quyền của khách hàng:** có thể ngăn gọi metadata nhưng vẫn cho phép gửi dữ liệu tenant B tới account bên ngoài của tenant A nếu routing ứng dụng sai.

## 9. Redirect là một lần lựa chọn endpoint mới

Một HTTP client có thể tự follow redirect từ server ban đầu đến một host khác. Nếu chỉ xác minh URL đầu tiên, endpoint policy có thể bị bypass.

### 9.1. Ví dụ luồng nguy hiểm

~~~text
Client dự định:
  POST https://api.partner.example/v1/events

Server trả:
  HTTP 302
  Location: http://internal.service.local/admin

HTTP client auto-follow:
  Gửi tiếp theo đích mới nếu thiếu kiểm soát
~~~

Đây là sơ đồ **mô tả rủi ro**, không khẳng định mọi HTTP client sẽ tự gửi lại body hoặc Authorization header trong ví dụ. Hành vi thay method, forward credential và redirect phụ thuộc thư viện, status code và cấu hình — **phải kiểm chứng client thực tế**.

### 9.2. Quy tắc thiết kế

1. Với webhook/outbound chứa dữ liệu nhạy cảm, cân nhắc **tắt tự follow redirect** nếu không có nhu cầu rõ.
2. Nếu cho phép redirect, **parse và authorize URL đích ở mọi hop** như một endpoint mới.
3. Giới hạn số hop, scheme, host/port và vòng lặp.
4. Không mang credential của host trước sang host khác ngoài authority hợp lệ.
5. Không tự downgrade HTTPS xuống HTTP.
6. Nếu redirect chuyển từ public sang private/metadata, chặn theo network policy.
7. Kiểm tra điều gì xảy ra với request body và method ở 301/302/303/307/308 theo HTTP client.

Một redirect cùng hostname cũng có thể chuyển path sang chức năng không được phép. Vì thế **host check không đủ nếu integration contract hạn chế path/action**.

### 9.3. Retry và connection pool

Retry có thể làm kết nối mới tới một IP khác hoặc nhận redirect khác. Connection pool có thể tái sử dụng kênh đã được xác thực, nhưng caller phải bảo đảm **authority và identity của connection đúng với request**. Không giả định chỉ cần validate một lần ở controller rồi mọi request nền sau đó đều an toàn.

## 10. HTTP Host, reverse proxy và origin confusion

Ở tầng HTTP, tên host có thể xuất hiện dưới dạng header `Host` (HTTP/1.1) hoặc pseudo-header `:authority` (HTTP/2). Reverse proxy có thể chuyển tiếp thông tin qua các header như `Forwarded` hay `X-Forwarded-Host`.

**Không phải tất cả các giá trị này đều đáng tin.** Chúng có thể đến từ client hoặc từ một proxy chỉ đáng tin khi ứng dụng thực sự kiểm soát đường vào.

### 10.1. Host header injection

Một ứng dụng tạo link reset password bằng:

~~~python
# KHÔNG AN TOÀN: dùng host do request/client ảnh hưởng.
reset_url = "https://" + request.headers["Host"] + "/reset?token=" + token
send_email(user.email, reset_url)
~~~

Nếu hệ thống chấp nhận Host lạ và dùng nó để tạo link, email có thể chứa một domain do attacker chỉ định. Đây là đường rò token/đánh lừa người dùng **dù link nhìn có HTTPS**.

### 10.2. Cách thiết kế an toàn hơn

- Sử dụng **canonical public origin** từ cấu hình đã được kiểm soát cho link/security-sensitive callback.
- Nếu có custom domain theo tenant, ánh xạ domain → tenant bằng **registry được xác minh**, có quy trình ownership verification và revocation.
- Giới hạn allowed hosts ở gateway/application phù hợp topology.
- Chỉ tin forwarded host/proto từ **proxy đã được xác thực và được phép ghi đè**, strip/normalize header do client cung cấp.
- Không dựa vào Host để xác định quyền tenant nếu thiếu membership/resource authorization.

### 10.3. TLS termination ở proxy

Khi TLS kết thúc tại load balancer/ingress rồi chuyển tiếp đến backend, việc client xác thực hostname ở edge **không tự bảo vệ chặng backend**. Hãy xác định threat model của đoạn edge → service và dùng mTLS, TLS nội bộ hoặc kênh mạng được kiểm soát khi cần.

Nếu backend lấy `X-Forwarded-Proto: https` làm bằng chứng an toàn kênh nhưng header có thể do client tự gửi, nó có thể đưa ra quyết định sai. **Forwarded context chỉ đáng tin qua đường proxy được kiểm soát**.

## 11. Service-to-service: xác minh danh tính dịch vụ đích

Trong một kiến trúc microservices, tên như `payments.internal` hoặc `user-service.namespace.svc` có thể định tuyến đúng service theo DNS của cluster, nhưng cần phân biệt:

- **Khả năng định tuyến:** hostname resolve và kết nối được.
- **Danh tính workload:** đúng service/pod/workload được cấp danh tính.
- **Thẩm quyền yêu cầu:** service gọi có được phép thực hiện action/resource đó hay không.

### 11.1. mTLS và danh tính workload

**Mutual TLS (mTLS)** là TLS mà cả client và server có thể xuất trình chứng chỉ để xác thực peer theo chính sách. Mô hình service identity có thể dùng **DNS SAN** hoặc các định danh workload như **URI SAN/SPIFFE ID** theo hệ sinh thái triển khai.

~~~text
Caller expected:
  Destination workload identity: payments-api (trust domain đã định)
  Action: charge:create
  Resource: invoice trong tenant A

Evidence:
  Peer certificate hợp lệ trong trust domain được chấp thuận;
  Workload identity khớp policy của service gọi;
  Caller identity được service đích xác minh;
  Request action/resource được authorize riêng.
~~~

**SPIFFE ID không phải hostname DNS.** Nếu một hệ thống sử dụng URI SAN để xác minh workload identity, cần một mô hình tin cậy và policy tương ứng. Không ngầm áp quy tắc DNS hostname matching cho mọi loại SAN, cũng không bỏ xác minh peer vì “đã có service mesh”.

### 11.2. Mesh không thay business authorization

Một service mesh có thể xác thực workload và áp policy kết nối. Nó không tự biết người dùng cuối có quyền refund hóa đơn B hoặc đọc tài liệu nhạy cảm thuộc A hay không. Layer ứng dụng vẫn phải dùng **principal–action–resource–context** khi cần.

### 11.3. Phụ thuộc vào CA/trust store

Server có thể dùng certificate do public CA hoặc private/internal CA phát hành. Hệ thống cần quản lý:

- Trust roots được phép và cách cập nhật/thu hồi.
- Lifetime/rotation của certificate và private key.
- Không dùng **trust-all** khi certificate nội bộ hết hạn.
- Tên hoặc identity phải khớp với expected target.
- Giới hạn tổn hại khi một service hoặc CA bị chiếm.
- Audit cấp phát danh tính và quyền cấu hình mesh.

**Certificate pinning** có thể có vai trò trong một số threat model, nhưng tăng độ phức tạp rotation/khả năng phục hồi và **không phải mặc định thay thế** cho validation TLS chuẩn. Nếu dùng, phải có cơ chế pin rollover và xử lý lỗi không mở quyền.

## 12. Proxy, environment và service discovery: đích thực có thể khác đích trong code

Ứng dụng thường dùng thư viện HTTP hoạt động qua proxy, service mesh, DNS cache hoặc load balancer. Vì vậy **giá trị URL xuất hiện trong source code chưa chắc mô tả toàn bộ đường truyền**.

### 12.1. HTTP proxy và HTTPS CONNECT

Với HTTPS qua proxy HTTP, client có thể dùng cơ chế **CONNECT** để tạo đường hầm đến đích. Cần hiểu:

- Proxy nào được phép sử dụng và ai có thể cấu hình nó?
- Client có đang xác minh **TLS server identity của endpoint cuối** hay chỉ xác minh proxy?
- Proxy có quyền quan sát hoặc chấm dứt TLS theo thiết kế không?
- Khi proxy resolve DNS thay client, **policy DNS/IP** thực thi ở đâu?
- Redirect và credential có bị chuyển qua một proxy khác không?

Trong môi trường có TLS interception được tổ chức cho phép, trust boundary thay đổi: một proxy có thể thấy plaintext. Phải review danh tính, quyền truy cập, retention và dữ liệu được phép đi qua đó. **Không tự thêm CA tùy tiện** hoặc tắt hostname verification chỉ để proxy hoạt động.

### 12.2. Biến môi trường có thể thay routing

Một số HTTP client có thể tôn trọng những cấu hình như `HTTP_PROXY`, `HTTPS_PROXY` hoặc `NO_PROXY` tùy ngôn ngữ/thư viện. Cấu hình runtime khác với local có thể khiến:

- Request qua proxy bất ngờ.
- Policy egress tại Pod bị bỏ qua hoặc chuyển sang tuyến khác.
- Host nội bộ bị gửi tới proxy ngoài.
- Header Authorization hoặc payload nhạy cảm bị xử lý sai trust boundary.

**Không giả định tất cả thư viện dùng giống nhau.** Hãy kiểm chứng cấu hình effective của client thật, đặc biệt khi worker, container và CI dùng environment khác nhau.

### 12.3. Service discovery, alias và split-horizon DNS

Cùng hostname có thể trả địa chỉ khác nhau giữa mạng nội bộ và Internet. Một alias/CNAME có thể chuyển đến dịch vụ khác, và một endpoint được khai báo bằng tên logical service có thể cần một danh tính workload không trùng hostname DNS.

Hãy ghi rõ:

1. Tên logical service được cấu hình.
2. Cơ chế discovery và nguồn cấu hình nào đáng tin.
3. Tên/identity dùng để xác minh TLS hoặc mTLS.
4. Tập network destination được phép.
5. Quy tắc khi service được chuyển cluster/region.

**Không lấy CNAME hoặc IP được resolver trả về làm một sự phê duyệt thẩm quyền mới**: đích vẫn phải thỏa policy của endpoint ban đầu.

## 13. Webhook outbound: ràng buộc hostname với tenant và account

Một SaaS có hai tenant **Aurora** và **Birch**. Mỗi tenant đăng ký webhook nhận event. Cả hai có thể dùng cùng một dịch vụ webhook-hosting, nhưng đích cụ thể và secret riêng.

### 13.1. Mô hình đăng ký

~~~text
WebhookRegistration {
  registration_id
  owning_tenant
  verified_destination
  allowed_event_types
  delivery_credential_reference
  status: ACTIVE | DISABLED
  schema_version
  created_by / approved_by (nếu policy yêu cầu)
  revision
}
~~~

Trường `verified_destination` ở đây phải đại diện cho **đích đã đi qua quy trình xác minh và được lưu phía server**, không chỉ là URL client gửi rồi được đổi tên.

### 13.2. Quy trình đăng ký endpoint

1. Xác thực admin/chủ thể có quyền quản lý webhook của tenant.
2. Parse URL và kiểm tra scheme/host/port/path theo chính sách sản phẩm.
3. Xác định endpoint và account thực của integration; nếu cần, thực hiện ownership verification/challenge theo cơ chế được thiết kế.
4. Kiểm tra SSRF policy, network egress và hạn chế các địa chỉ không được gọi.
5. Ghi cấu hình có revision và audit; secret được quản lý riêng.
6. Chỉ kích hoạt sau khi các điều kiện bắt buộc đạt.
7. Khi sửa destination, **xem đó là thay đổi trust boundary**, kiểm tra lại thay vì tái dùng phê duyệt cũ.

**Ownership verification không thay TLS hoặc authorization.** Nó xác nhận một điều kiện về quyền kiểm soát đích theo quy trình cụ thể; vẫn cần chính sách gửi dữ liệu và certificate verification ở lúc delivery.

### 13.3. Delivery request và retry

~~~mermaid
sequenceDiagram
    participant API as SaaS API
    participant REG as Verified webhook registry
    participant JOB as Job store
    participant W as Delivery worker
    participant E as HTTPS endpoint
    API->>REG: Tenant + event type
    REG-->>API: Registration ID + revision
    API->>JOB: Lưu intent tối thiểu và scope
    JOB-->>W: job_id
    W->>REG: Check ACTIVE, tenant, destination revision
    REG-->>W: Expected endpoint + policy
    W->>W: Parse, destination policy, DNS/egress
    W->>E: TLS verify hostname + HTTPS POST
    E-->>W: Response / redirect / error
    W->>JOB: Status, retry policy, audit
~~~

Worker không lấy URL trực tiếp từ message rồi gọi không điều kiện. Nếu tenant thay đích sau khi job được tạo, thiết kế phải xác định **sử dụng snapshot được phê duyệt hay cấu hình hiện hành**, trong đó không được âm thầm gửi event của A sang account/host của B.

### 13.4. Giảm dữ liệu và secret khi giao webhook

- Payload chỉ có những field cần cho event và purpose.
- Không gửi raw service API token vào header của đối tác.
- Nếu ký webhook, ký theo cơ chế an toàn đã định, có key theo registration/tenant và luân chuyển key.
- Không để token/secret trong query URL hoặc log.
- Trên redirect, phải kiểm tra lại endpoint và **không chuyển authentication header** sang đích không cùng authority hợp lệ.
- Khi webhook bị disable, xác định xử lý queue/retry/replay có thời hạn.

Endpoint đúng hostname **không tự cho phép gửi tất cả dữ liệu**; tenant/event type và data minimization vẫn là những ràng buộc riêng.

## 14. Inbound webhook: danh tính đối tác và mapping resource

Với webhook inbound, vấn đề không chỉ là ứng dụng đi đâu, mà còn là **đối tác nào được phép gọi và dữ liệu của họ tác động vào tenant nào**.

### 14.1. Hostname nhận request có phải bằng chứng nguồn gửi?

Không. Một request gửi đến `hooks.example.test` có `Host` hợp lệ không chứng minh người gọi là payment provider; Host là **địa chỉ đích**, không phải danh tính bên gửi. Source IP có thể hỗ trợ khi đối tác cung cấp danh sách chính thức nhưng không nên tự là quyền nghiệp vụ duy nhất nếu mô hình không đảm bảo.

Inbound webhook có thể yêu cầu:

- Chữ ký/MAC trên **raw body** theo contract của provider.
- Credential/key mapping với account và tenant đúng.
- Kiểm tra thời gian/replay và event ID/idempotency.
- Đối chiếu event resource với sở hữu thực trong hệ thống.
- Schema version, loại event và action được cho phép.
- Rate limits, payload limits, audit và error handling.

### 14.2. Sai lầm: chữ ký đúng nhưng tenant sai

Giả sử event do đối tác P ký hợp lệ và có:

~~~json
{
  "provider_account": "merchant-A",
  "tenant_id": "tenant-B",
  "invoice_id": "inv-B9",
  "status": "PAID"
}
~~~

Nếu hệ thống tin `tenant_id` trong body để quyết định nơi ghi, một provider account A hoặc request bị lỗi mapping có thể cập nhật hóa đơn B.

**Thiết kế:** dùng **credential/provider account đã xác minh** để tìm integration registration, rồi kiểm tra mapping tới tenant và resource tại nguồn server có thẩm quyền. Chữ ký đúng chỉ xác nhận một khía cạnh của message; **không mặc định cấp quyền trên mọi resource được tham chiếu**.

### 14.3. Callback URL public vẫn cần canonical host

Nếu SaaS có custom domains, không lấy `Host`/`X-Forwarded-Host` không đáng tin làm nguồn duy nhất khi dựng callback hoặc webhook verification URL. Dùng canonical origin/registry đã xác minh, và test cả request trực tiếp bypass proxy.

## 15. OAuth/OIDC và các URL mang ý nghĩa danh tính

Trong OAuth/OIDC, endpoint và hostname liên quan trực tiếp tới **cấp token, nhận authorization code, nhận metadata và xác minh issuer**.

### 15.1. Redirect URI không phải một URL tùy ý

Nếu authorization server cho client chọn redirect URI quá rộng, code hoặc token có thể bị gửi sang đích không mong muốn. Với redirect URI, cần:

- Đăng ký trước các URI hợp lệ và **so khớp theo quy tắc giao thức/loại client**.
- Không dùng kiểm tra prefix kiểu `https://app.example` dẫn đến hostname giống prefix.
- Không tự cho phép HTTP, wildcard hoặc path tùy ý khi không có cơ sở từ protocol/client type.
- Hạn chế open redirect tại callback origin.
- Áp dụng `state`, PKCE, issuer/client binding và những yêu cầu OAuth/OIDC liên quan theo luồng.

**Chính xác thuật toán so khớp redirect URI còn phụ thuộc chuẩn và client type.** Với ứng dụng web thông thường, exact registered URI matching là hướng quan trọng; có ngoại lệ có điều kiện cho loopback redirect của native apps. Không tự mở ngoại lệ cho production web client.

### 15.2. Issuer, discovery và JWKS endpoint

Một ứng dụng OIDC có thể nhận cấu hình `issuer` rồi tải discovery document hoặc JWKS. Nếu nhận issuer tùy ý từ request user, ứng dụng có thể:

- Gọi endpoint không được phép (**SSRF**) trong quá trình discovery.
- Tin metadata/JWKS sai để xác minh token giả.
- Chấp nhận token đúng chữ ký nhưng **sai issuer hoặc audience**.

Thiết kế cần:

1. Chỉ dùng issuer/authority được quản lý và có quyền cấu hình.
2. Kiểm tra TLS, hostname và endpoint policy cho các metadata fetch.
3. Ràng buộc kết quả discovery/JWKS với **expected issuer** theo contract.
4. Xác minh `iss`, `aud`, expiry và các điều kiện token phù hợp.
5. Không dùng header/token claim như `jku`/`x5u` để tải khóa từ URL tùy ý khi không có chính sách tin cậy tương ứng.
6. Quản lý cache và rotation khóa mà không fail-open.

### 15.3. Token đúng chữ ký nhưng sai đích

Một access token phát cho **Service X** không tự được dùng cho **Service Y**, dù cả hai dịch vụ có thể tin cùng một identity provider. **Issuer, audience, scope, token type và business authorization** là các điều kiện riêng.

Endpoint hostname verification chứng minh kết nối đến đúng server; token audience verification chứng minh token được phát cho đúng bên nhận. Không được dùng một cơ chế thay cho cơ chế kia.

## 16. Ví dụ pseudocode: validate endpoint cố định trước khi gọi

Đối với integration có **một đích cố định**, có thể đặt tập endpoint được phép ở cấu hình server. Ví dụ minh họa sau chỉ thực hiện **URL structure and policy validation**, chưa phải một HTTP transport chống SSRF đầy đủ.

### 16.1. Bước một: tách và kiểm tra thành phần URL

~~~python
from urllib.parse import urlsplit

EXACT_ALLOWED_HOSTS = frozenset({
    "api.partner.example",
    "events.partner.example",
})

ALLOWED_PATHS = frozenset({
    "/v1/events",
    "/v1/notifications",
})

class EndpointRejected(ValueError):
    pass

def validate_fixed_partner_url(raw: str) -> tuple[str, str, int, str]:
    # Demo phục vụ bài học, KHÔNG phải URL security validator tổng quát.
    if not isinstance(raw, str) or not raw or len(raw) > 2048:
        raise EndpointRejected("bad URL")
    if any(ord(ch) <= 32 or ord(ch) == 127 for ch in raw):
        raise EndpointRejected("control/space character")
    if "\\" in raw:
        raise EndpointRejected("backslash not supported")

    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        port = parsed.port  # Có thể raise ValueError nếu port không hợp lệ.
    except ValueError as exc:
        raise EndpointRejected("invalid authority") from exc

    if parsed.scheme != "https":
        raise EndpointRejected("HTTPS required")
    if not host or parsed.username is not None or parsed.password is not None:
        raise EndpointRejected("missing host or URL credentials")
    if "%" in parsed.netloc or "@" in parsed.netloc:
        raise EndpointRejected("ambiguous authority")
    if parsed.fragment or parsed.query:
        raise EndpointRejected("fragment/query not in contract")
    if host not in EXACT_ALLOWED_HOSTS:
        raise EndpointRejected("host not allowed")
    if (port or 443) != 443:
        raise EndpointRejected("port not allowed")
    if parsed.path not in ALLOWED_PATHS:
        raise EndpointRejected("path not allowed")

    return parsed.scheme, host, (port or 443), parsed.path
~~~

**Giới hạn cố ý của ví dụ:**

- Host allowlist chỉ chứa **ASCII lowercase chính xác**, không hỗ trợ tùy ý IDNA/trailing dot/IPv6; nếu ứng dụng cần chúng phải có chính sách canonicalization riêng và test.
- Dùng `urlsplit` không tự cung cấp một bộ **URL validation theo mọi chuẩn parser**; không diễn giải việc chạy demo này là đã chống mọi parser ambiguity.
- Tên được duyệt chỉ được dùng cho **một integration cố định**, không phù hợp nếu sản phẩm thực sự cần webhook URL tùy ý.
- Một path được duyệt vẫn cần **action/resource authorization**, không tự đảm bảo payload an toàn.
- Không xử lý DNS/IP policy, TLS, proxy, redirect, credential hoặc connection reuse; các bước đó phải được kiểm chứng **ở HTTP client/egress thực**.

### 16.2. Bước hai: thực thi bằng transport có kiểm soát

~~~python
def deliver_partner_event(registration, event, transport):
    if not registration.is_active:
        raise EndpointRejected("integration disabled")

    # Đích lấy từ server-managed registration, không nhận URL từ event.
    scheme, host, port, path = validate_fixed_partner_url(
        registration.destination_url
    )
    require_authorized_tenant_event(registration, event)

    projection = map_minimal_partner_payload(event)

    # Pseudocode cho một adapter transport được kiểm thử:
    return transport.post_verified(
        scheme=scheme,
        expected_hostname=host,
        port=port,
        path=path,
        body=projection,
        tls_chain_verification=True,
        tls_hostname_verification=True,
        redirect_policy="DENY",
        egress_policy="PARTNER_V1",
        credential_ref=registration.credential_ref,
        idempotency_key=event.id,
    )
~~~

`transport.post_verified` ở trên là **giao diện giả lập để đặc tả điều kiện**, không phải API chuẩn của Python. Khi triển khai phải chọn HTTP client thật, kiểm tra hành vi proxy/DNS/TLS/redirect và **không tự cài một TLS stack**. Đối với DNS rebinding, policy phải ràng buộc với **IP kết nối thực**, không chỉ lời gọi `validate_fixed_partner_url`.

### 16.3. Không dùng cấu hình cờ để dễ dàng bỏ security

Không đưa một boolean như `skip_tls_verify` hoặc `allow_any_host` ra ngoài request/job DTO. Nếu có nhu cầu kiểm thử development CA, dùng **môi trường và trust store riêng có kiểm soát**, bảo đảm cờ test không thể xuất hiện trong production qua config drift.

## 17. Chống TOCTOU: đích có thể đổi sau khi được duyệt

Một URL hoặc integration registration có thể được xác minh tại **T0**, nhưng đến **T1** bị đổi hostname, DNS, account hoặc certificate. Worker xử lý event cũ ở **T2** phải áp dụng contract phù hợp với sự thay đổi.

### 17.1. Những loại thay đổi cần phân biệt

| Thay đổi | Vấn đề có thể xảy ra | Control cần cân nhắc |
|---|---|---|
| DNS trả IP mới | Kết nối đến mạng không cho phép | Egress/IP policy tại connect |
| Certificate bị rotate | Nhầm tên hoặc trust root | Xác minh chain/SAN ở handshake |
| Integration destination đổi | Job cũ gửi vào account mới sai chủ | Revision binding/snapshot/recheck |
| Tenant disable webhook | Queue retry tiếp tục gửi | Revocation contract và job status |
| Redirect đổi host | Endpoint policy bị lách | Chặn hoặc validate từng hop |
| Credentials bị thu hồi | Worker fallback admin key | Fail securely, retry có giới hạn |
| Service discovery đổi cluster | Mismatch workload identity | Verify identity ở hop mới |
| Domain bị chuyển quyền sở hữu | Địa chỉ công khai không còn cùng bên nhận | Ownership lifecycle/review của destination |

### 17.2. Snapshot hay revalidate?

Hai cách xử lý job:

- **Revalidate at delivery:** worker dùng cấu hình active hiện tại, kiểm tra version/destination và quyền lúc gửi.
- **Authorized snapshot có hạn:** job gắn endpoint+account+scope đã được phê duyệt tại lúc tạo, nhưng vẫn xác minh TLS và network policy tại lúc kết nối.

Không ngầm gửi sang hostname mới chỉ vì registration ID vẫn giống. Cũng không tự gửi đến endpoint cũ nếu nó đã bị vô hiệu hóa hoặc không còn thuộc người nhận được cấp quyền. Hãy thiết kế **policy revision, TTL, disable/revoke và audit** rõ.

### 17.3. Thử nghiệm sau thay đổi certificate/hostname

Một hệ thống có thể chạy đúng hàng tháng rồi hỏng khi đối tác rotate certificate, thêm CDN hoặc thay CNAME. Test nên mô phỏng:

- Certificate mới hợp lệ cho hostname hiện tại.
- Certificate hợp lệ cho một hostname **khác**.
- Expired/revoked theo cơ chế TLS stack/PKI sử dụng.
- Redirect sang host khác.
- DNS thay đổi giữa các lần gọi.
- Chuyển account/tenant khi job còn trong queue.

Khi kiểm tra certificate revocation, cần hiểu **khả năng và chính sách thực tế** của TLS stack (CRL/OCSP/khác), không tự giả định mọi client đều bắt buộc kiểm tra theo cùng cách.

## 18. Các anti-pattern đặc biệt nguy hiểm

### 18.1. “HTTPS nên URL nào cũng được”

Sai. HTTPS đến domain attacker vẫn có chứng chỉ hợp lệ cho domain đó. Cần **endpoint authorization**, không chỉ TLS.

### 18.2. “Host nằm trong chuỗi URL nên được phép”

Sai. `https://api.partner.example@attacker.example/path` có thể có host thực là `attacker.example`. Phải parse authority rồi so với allowlist.

### 18.3. “Đã kiểm tra IP lúc đăng ký webhook”

Không đủ. DNS/IP có thể đổi trước lúc giao hàng, và HTTP client có thể resolve lại. Cần policy ở **connect/egress runtime**.

### 18.4. “SNI đúng là đủ”

Sai. SNI không tự xác minh certificate. Client phải kiểm tra trust chain và danh tính server dự kiến.

### 18.5. “Certificate được CA cấp là chắc chắn đúng đích”

Sai. Chứng chỉ tin cậy cho `other.example` không chứng minh `api.partner.example`. Cần **SAN/hostname matching**.

### 18.6. “Dùng IP trực tiếp tránh mọi rủi ro DNS”

Không đủ. IP có thể thay đổi/được dùng chung; cần ràng buộc expected identity và chính sách địa chỉ. Không tắt hostname verification khi kết nối IP.

### 18.7. “Service mesh đã xử lý hết security”

Không. Mesh có thể bảo vệ workload identities và network, nhưng không tự biết quyền tài nguyên/nghiệp vụ hay account đối tác.

### 18.8. “Redirect do đối tác trả nên đáng tin”

Không. Redirect dẫn tới endpoint mới; cần áp policy lại và bảo vệ credential/body.

### 18.9. “Host header lấy từ request là canonical origin”

Không. Host/forwarded headers cần nguồn đáng tin và allowlist, nhất là khi tạo reset links/OAuth redirects.

### 18.10. “Một CNAME khác vẫn là cùng service có quyền”

Không mặc nhiên. DNS alias chỉ mô tả định tuyến; phải kiểm chứng endpoint policy và identity của service.

### 18.11. “Internal service gọi nhau không cần certificate verification”

Sai nếu threat model yêu cầu xác thực peer. Mạng nội bộ có thể có workload bị chiếm hoặc routing sai; chọn mTLS/service identity theo kiến trúc.

### 18.12. “Khi TLS lỗi thì tạm dùng verify=False”

Nguy hiểm. Đây là fail-open ở trust boundary. Sửa CA/certificate/hostname/config; không hạ bảo vệ để giữ tính năng chạy.

### 18.13. “Một regex URL là đủ chống SSRF”

Không. Parser, Unicode, IPv6, DNS, redirect, proxy và IP tại socket tạo nhiều đường khác nhau. Cần **defense in depth**.

### 18.14. “Mọi private IP đều là đích xấu”

Không đúng với microservice nội bộ hợp lệ. Cần **policy theo chức năng**: một public webhook không nên gọi metadata/private network, nhưng service-to-service có thể cần private address với workload identity phù hợp.

### 18.15. “Certificate pinning thay tất cả”

Sai. Pinning không kiểm tra caller có quyền gửi data hoặc chống mọi SSRF; còn tạo rủi ro availability khi rotate. Nếu dùng phải có threat model và lifecycle.

## 19. Security invariants cho endpoint và hostname

Những bất biến sau là **yêu cầu thiết kế cần kiểm chứng**, không phải xác nhận về một ứng dụng cụ thể.

| ID | Bất biến | Bằng chứng kiểm chứng |
|---|---|---|
| SC-01 | Mọi outbound endpoint nhạy cảm có owner, purpose và policy selection rõ | Registry và threat-model inventory |
| SC-02 | URL được parse/so sánh theo thành phần, không qua prefix chuỗi | Test userinfo, suffix, scheme, port |
| SC-03 | Hostname canonicalization đồng nhất giữa allowlist, DNS, TLS và HTTP | IDNA/case/trailing-dot integration tests |
| SC-04 | Scheme, port, path, query được giới hạn theo contract | Exact endpoint/action test |
| SC-05 | TLS chain và server hostname verification không bị tắt trong production | Effective client config và bad-cert test |
| SC-06 | SNI và expected TLS identity ràng buộc đúng endpoint được chọn | Wrong-SAN/cert tests |
| SC-07 | Public webhook không thể dùng SSRF để tiếp cận internal/metadata ngoài policy | DNS/IP/egress tests |
| SC-08 | DNS resolution và socket thật không tách rời validation bảo mật | Rebinding/multi-A/AAAA/connection tests |
| SC-09 | Redirect/retry không làm đổi host, scheme, body hoặc credential ngoài quyền | 30x/redirect-chain/retry tests |
| SC-10 | Proxy/mesh routing hiệu lực không làm mất xác thực server đích | Runtime proxy/CONNECT tests |
| SC-11 | Host/Forwarded headers không tự trở thành canonical origin hoặc quyền | Reset-link/tenant-host tests |
| SC-12 | Service-to-service xác minh peer identity và business authorization riêng | mTLS/identity/action tests |
| SC-13 | Webhook registration và delivery ràng buộc tenant/account/destination revision | Cross-tenant/job-state tests |
| SC-14 | Inbound webhook xác minh nguồn và resource mapping, không tin body tenant | Signature/replay/owner tests |
| SC-15 | OAuth/OIDC redirect, issuer, discovery, JWKS tuân thủ expected authority | Redirect/issuer/audience tests |
| SC-16 | Endpoint/secret/policy lỗi không gây HTTP fallback hoặc trust-all | Fault-injection và no-send tests |
| SC-17 | Không có URL/credential/secret nhạy cảm trong log/trace/error | Redaction and telemetry tests |
| SC-18 | Field/data gửi ra ngoài chỉ đúng purpose và quyền resource | Data minimization/payload tests |
| SC-19 | Rotate/disable/rename/certificate change không làm job cũ gửi sai đích | Revision/revoke/TOCTOU tests |
| SC-20 | Endpoint legacy, debug, admin và alternative protocol không bypass các control | Surface inventory/regression tests |
| SC-21 | Quyền của workload/connector và network egress giảm blast radius | Effective IAM/network tests |
| SC-22 | Test có bằng chứng từ kết nối runtime, không chỉ helper URL validator | End-to-end capture, cert và IP logs |

### 19.1. Thế nào là bằng chứng đủ?

Một unit test cho `validate_url()` trả DENY là cần thiết nhưng **chưa chứng minh** HTTP client không tự follow redirect, proxy không override DNS hay certificate verification vẫn bật. Mỗi control phải có **owner, điểm enforcement, cấu hình runtime và phép thử đi hết đường mạng tương ứng**.

Một test TLS có chứng chỉ sai tên phải **thực sự kết nối tới test server được phép** với certificate có chain/trust phù hợp nhưng SAN không khớp; nếu chỉ dùng một certificate không tin cậy, có thể chỉ chứng minh chain check, không chứng minh hostname check.

## 20. Ma trận kiểm thử âm tính và luồng lỗi

### 20.1. URL parsing và endpoint policy

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T01 | URL chính xác `https://api.partner.example/v1/events` | Được xét tiếp các tầng TLS/quyền khác |
| T02 | Scheme `http` | Từ chối, không downgrade |
| T03 | URL có userinfo `api.partner.example@attacker.example` | Không nhầm attacker host thành allowed host |
| T04 | Host `api.partner.example.attacker.example` | Từ chối, không so prefix |
| T05 | Host `notpartner.example` với suffix mơ hồ | Từ chối nếu không nằm trong allowlist |
| T06 | Port 8443 khi chỉ cho 443 | Từ chối |
| T07 | Path `/admin/export-all` dưới host được phép | Từ chối nếu path không thuộc contract |
| T08 | Query chứa token hoặc param không được cấp | Từ chối/không truyền secret theo contract |
| T09 | URL có fragment, control character, backslash | Xử lý theo strict policy; không diễn giải khác giữa parser/client |
| T10 | Unicode/IDNA/homoglyph biến thể | Không được nhầm thành hostname đã được duyệt |
| T11 | Host uppercase hoặc dấu chấm cuối | Canonicalization nhất quán theo contract |
| T12 | IPv4 noncanonical, IPv6 literal/zone ID | Không bypass policy IP/host |
| T13 | Host rỗng hoặc port sai cú pháp | Không kết nối, trả lỗi an toàn |
| T14 | URL có query/parameter quá dài | Chặn theo resource/config policy |

### 20.2. TLS certificate, DNS và egress

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T15 | Chứng chỉ hợp lệ cho đúng host | Bắt tay thành công khi trust/policy khác thỏa |
| T16 | Chứng chỉ trusted nhưng SAN thuộc host khác | Không gửi dữ liệu nhạy cảm |
| T17 | Chứng chỉ hết hạn/chưa có hiệu lực | Kết nối thất bại theo TLS policy |
| T18 | Chain không tin cậy | Không tự bật trust-all |
| T19 | Wildcard không khớp độ sâu hostname | Kết nối bị từ chối |
| T20 | SNI đúng nhưng hostname verification tắt trong config | Test/config gate phát hiện lỗi |
| T21 | IP literal nhưng chỉ có DNS SAN không phù hợp | Không coi là IP identity hợp lệ |
| T22 | DNS lần đầu public, lúc connect trả loopback | Không kết nối đích bị cấm |
| T23 | DNS có cả A/AAAA public và private | Chỉ dùng địa chỉ thỏa policy |
| T24 | Retry chuyển sang IP ngoài scope | Không bypass IP/egress policy |
| T25 | HTTP client chạy với proxy env khác nhau | Routing và TLS identity vẫn đúng policy |
| T26 | Service mesh đổi upstream identity | Không chấp nhận peer ngoài trust contract |
| T27 | Workload gọi metadata/private admin ngoài policy | Bị egress/network layer chặn |

### 20.3. Redirect, credential, tenant và callback

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T28 | HTTPS 302 tới HTTP | Không hạ bảo vệ |
| T29 | 307/308 tới public attacker hostname | Không tự gửi lại body/token |
| T30 | Redirect tới localhost/metadata/private | Chặn theo endpoint/network policy |
| T31 | Redirect loop nhiều hop | Dừng ở giới hạn, không gửi vô hạn |
| T32 | Redirect cùng host nhưng path admin | Theo path/action policy, không auto-allow |
| T33 | User A chọn webhook ID của tenant B | Không gửi tới account/endpoint của B |
| T34 | Client sửa header Host khi tạo reset link | Link dùng canonical origin đáng tin |
| T35 | Client giả `X-Forwarded-Host` | Không được proxy/backend coi là host đáng tin |
| T36 | Webhook inbound ký đúng nhưng resource thuộc tenant B ngoài account | Không tác động B |
| T37 | Inbound webhook chữ ký sai, timestamp/replay không hợp lệ | Từ chối và không side effect |
| T38 | OAuth redirect URI chỉ khớp prefix | Không nhận endpoint attacker |
| T39 | OIDC metadata/JWKS URL từ issuer không được cho phép | Không fetch/không tin token |
| T40 | Token có chữ ký hợp lệ nhưng issuer/audience khác | Không được chấp nhận cho service đích |
| T41 | Tenant disable webhook khi worker retry | Không gửi ngoài revoke policy |

### 20.4. Fault injection, vận hành và legacy

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| T42 | DNS timeout hoặc lỗi resolution | Retry hữu hạn; không thử arbitrary host |
| T43 | Cert rotate hợp lệ theo trust/identity mới | Khôi phục theo contract, không tắt verification |
| T44 | Private CA hết hạn/lỗi trust store | Fail securely; có cảnh báo/rotation |
| T45 | Proxy không sẵn sàng | Không kết nối trực tiếp qua đường bypass nếu proxy bắt buộc |
| T46 | Integration registry không sẵn sàng | Không gửi đến default/global destination |
| T47 | Credential provider hết hạn | Không dùng global admin token fallback |
| T48 | Callback host tùy chỉnh bị chuyển owner | Revalidate mapping/revoke theo lifecycle |
| T49 | SDK debug log URL kèm secret, response hoặc auth header | Test phát hiện và redaction |
| T50 | Worker gọi endpoint legacy bỏ check khi v2 bị lỗi | Không tạo đường bypass |
| T51 | Nhiều replica có DNS/proxy/TLS config khác nhau | Cùng enforcement policy hiệu lực |
| T52 | Đích hợp lệ nhưng request vượt resource/action scope | Business authorization vẫn chặn |
| T53 | Cùng endpoint đúng host nhưng payload chứa field dư/PII | Data-minimization test phát hiện |
| T54 | Proxy/worker nhận Host của tenant A rồi gửi request B | Không giữ nhầm account/hostname/credential |

**Đây là kế hoạch test, không phải kết quả thực thi.** Với các tình huống DNS rebinding, proxy/metadata và TLS failure, phải dùng **môi trường test cô lập, host/certificate do nhóm kiểm soát**. Không thử gọi metadata/control-plane của một môi trường production ngoài phạm vi cho phép.

### 20.5. Pseudocode cho các trường hợp kiểm tra

~~~python
# Mô hình test gợi ý. Không phải code đã chạy trên production.
cases = [
    ("https://api.partner.example/v1/events", True),
    ("http://api.partner.example/v1/events", False),
    ("https://api.partner.example.attacker.example/v1/events", False),
    ("https://api.partner.example@attacker.example/v1/events", False),
    ("https://api.partner.example:8443/v1/events", False),
    ("https://api.partner.example/admin", False),
]

for url, should_pass_structure_policy in cases:
    try:
        validate_fixed_partner_url(url)
        observed = True
    except EndpointRejected:
        observed = False
    assert observed == should_pass_structure_policy

# End-to-end tests riêng phải kiểm actual IP, certificate SAN,
# redirect, credential forwarding, tenant/account, job replay và side effects.
~~~

Không dùng chỉ một “happy path” với `verify=True` để tuyên bố đầy đủ: cần chứng minh **hostname mismatch, invalid chain và redirect** bị chặn trong HTTP stack thật.

## 21. Case study: SaaS webhook nhiều tenant và HTTPS partner

### 21.1. Bối cảnh

Nền tảng **Northstar** quản lý thanh toán cho tenant **Orchid** và **Maple**. Mỗi tenant có cấu hình webhook outbound; Northstar còn gọi một payment provider cố định và nhận webhook thanh toán inbound.

Kiến trúc hiện tại:

~~~text
Public API -> Webhook registry -> Delivery queue -> Worker -> HTTPS
                                   |
                                   +-> Shared HTTP client

Payment API -> Payment provider client
Payment webhook inbound -> Callback API -> Payments DB
~~~

Các quyết định ban đầu:

1. Tenant có thể sửa webhook URL bằng text input.
2. Registry validate với `startswith("https://hooks.partner.example")`.
3. Worker bật follow-redirect mặc định.
4. Workload có HTTP proxy config khác nhau ở staging và production.
5. Khi TLS certificate lỗi, code fallback sang `verify=False` cho “khả năng hoạt động”.
6. HTTP client có thể resolve hostname lại lúc gửi.
7. Queue lưu URL trực tiếp do user nhập, không có registration revision.
8. Worker dùng chung provider API token của nhiều tenant.
9. Email reset dùng Host header của request để tạo link.
10. Inbound payment webhook ký hợp lệ nhưng body được phép chỉ định `tenant_id` tùy ý.
11. OIDC client cho nhập URL discovery trong một tham số không kiểm soát.

### 21.2. Câu hỏi thực hành

1. Vẽ **đường dữ liệu và trust boundary** cho outbound webhook, payment provider, callback và OAuth/OIDC discovery.
2. Tìm tối thiểu **mười điểm** có thể làm sai endpoint/hostname hoặc quyền dữ liệu.
3. Lập **endpoint policy** cho payment provider cố định và cho custom webhook của tenant; giải thích điểm khác nhau.
4. Xác định các kiểm tra TLS: chain, SAN/expected host, SNI, trust store và mTLS ở các đường có áp dụng.
5. Mô tả chính sách DNS/IP/egress chống SSRF, gồm redirect và proxy.
6. Thiết kế registration revision, disable/revoke, queue job và thay đổi endpoint khi job đang chờ.
7. Viết **tám test âm tính**, ba test fault injection và hai test đúng luồng.
8. Nêu bằng chứng phải thu trước khi cho phép production delivery.

### 21.3. Gợi ý phân tích sai sót

Các vấn đề quan trọng:

- `startswith` có thể nhầm hostname giả hoặc userinfo.
- Redirect có thể đưa request sang host/port/scheme ngoài policy.
- DNS check tách khỏi socket mở đường TOCTOU/rebinding.
- Proxy effective config có thể đưa request ra tuyến không mong muốn.
- `verify=False` bỏ tính xác thực server.
- URL trong queue tự khai không gắn với registration/tenant được xác minh.
- Credential chung làm tăng blast radius, có thể bị forward sai đích.
- Host header có thể làm link reset chứa domain attacker.
- Chữ ký webhook inbound không tự cấp quyền ghi tenant B.
- Discovery URL tùy ý có thể thành SSRF và sai issuer trust.
- Thiếu giới hạn payload/event field có thể gây exfiltration dù TLS đúng.

### 21.4. Thiết kế mục tiêu cho hai loại outbound

| Khía cạnh | Payment provider cố định | Custom tenant webhook |
|---|---|---|
| Đích | Exact host/port/path từ cấu hình server | URL đăng ký qua workflow có quyền |
| Scheme | HTTPS bắt buộc | HTTPS bắt buộc theo policy |
| Host allowlist | Danh sách chính xác | Đối chiếu policy và SSRF/ownership verification |
| DNS/IP | Thực thi network/egress contract | Kiểm tại connect; không gọi internal/metadata trái policy |
| Redirect | Tắt hoặc giới hạn theo provider contract | Ưu tiên tắt; nếu cho phép validate từng hop |
| TLS | Verify chain + expected provider hostname | Verify chain + hostname đã được đăng ký |
| Credential | Scope cho đúng provider/account | Per-registration secret/credential scope |
| Data sharing | Payment action/resource đúng tenant | Event payload tối thiểu theo event/tenant |
| Async | Payment job/intent có version, idempotency | Registration revision, TTL, disable/revoke |
| Logging | Không log token/payment secrets | Không log webhook secret/raw payload |

**Khác biệt cốt lõi:** với provider cố định, policy có thể **rất hẹp** và dễ chứng minh. Với custom URL, cần quản lý **một đầu vào do tenant kiểm soát** và đặt nhiều giới hạn ở runtime (URL parsing, DNS/IP, redirect, egress và tenant mapping).

### 21.5. Một số tình huống kiểm thử đề xuất

| Loại | Scenario | Kỳ vọng |
|---|---|---|
| Negative | Host `hooks.partner.example.attacker.example` | Không vượt allowlist |
| Negative | Redirect sang loopback | Không gửi payload |
| Negative | TLS certificate trusted nhưng SAN host sai | Không gửi dữ liệu |
| Negative | DNS chuyển public → private | Egress chặn |
| Negative | Queue job A chứa registration ID B | Worker không gửi |
| Negative | Payment token của A trong request của B | Không thực thi action sai account |
| Negative | Host giả trong reset link request | Canonical link không đổi |
| Negative | Inbound event hợp lệ chữ ký nhưng invoice thuộc tenant khác | Không update |
| Fault | Registry timeout | Không dùng endpoint fallback toàn cục |
| Fault | Cert hết hạn | Không tắt verify |
| Fault | Proxy lỗi | Không bypass chính sách mạng |
| Positive | Provider đúng hostname/cert và action/resource hợp lệ | Gửi đúng dữ liệu tối thiểu |
| Positive | Tenant sửa webhook qua workflow được duyệt | Chỉ job đúng revision/recipient mới được giao |

### 21.6. Bằng chứng chấp nhận trước release

- Endpoint inventory và sơ đồ network path kể cả proxy/mesh.
- Effective TLS client config, trust roots, SNI/hostname matching trong test server có kiểm soát.
- Test redirect/status codes và credential forwarding của đúng HTTP library/version.
- DNS rebinding/IP/IPv6/egress policy test ở runtime phù hợp.
- Tenant registration mapping, job revision và kết quả disable/replay.
- Tập outbound request đã capture: **host/IP/TLS identity**, payload, header an toàn và account.
- Fault injection kết quả **no-send** khi không có căn cứ.
- Audit không chứa token/secret/PII ngoài mục đích.

## 22. Quy trình review và kiểm soát thay đổi

### 22.1. Trước khi thiết kế/coding

1. Inventory tất cả HTTP/gRPC/WebSocket/webhook/OIDC discovery và outbound fetch.
2. Đánh dấu **nguồn endpoint**: code, registry, tenant, event, response, redirect, DNS.
3. Xác định principal, tenant, owner và purpose của mỗi đường.
4. Định nghĩa allowed scheme/host/port/path và mức hỗ trợ custom URL.
5. Chọn expected peer identity, TLS trust policy, client/mTLS identity nếu áp dụng.
6. Thiết kế DNS/IP/egress, proxy, redirect và retry behavior.
7. Xác định workflow cấp/sửa/disable endpoint và credential.
8. Ghi lỗi fail-secure, telemetry, alerting và data minimization.

### 22.2. Trong CI/CD

| Gate | Nội dung |
|---|---|
| Parser/URL policy | Unit tests cho userinfo, prefix, IDNA, IP và thành phần URL |
| TLS identity | Negative cert tests và kiểm tra verify không bị tắt |
| Egress | Bảo vệ private/metadata theo trust model; kiểm IPv4/IPv6 |
| Redirect/proxy | Test theo client/library và effective environment |
| Workload identity | Đúng peer và caller, không lấy mTLS thay resource authz |
| Integration binding | Tenant/account/recipient/revision/idempotency |
| OAuth/OIDC | Issuer, discovery, redirect URI và audience được kiểm tra |
| Secret/data | Không log/forward credential sai authority, payload đúng purpose |
| Failure/release | Không có fallback insecure, rollback không mở lại legacy |

### 22.3. Khi vận hành

- Theo dõi các lần certificate/hostname validation thất bại, endpoint thay đổi bất thường, redirect bị chặn, DNS/IP thay đổi và policy egress deny.
- Kiểm tra hạn certificate, khả năng rotate, CA trust update và credential scope trước khi hết hạn.
- Audit ai đăng ký/sửa/disable endpoint, tenant nào và mục đích gì.
- Điều tra network proxy và service mesh drift, đặc biệt khi chuyển region/cluster.
- Có runbook phục hồi **mà không dùng trust-all/verify=False**.
- Review và xóa endpoint, registration, credential không còn sử dụng.

Không log raw access token, URL query chứa secret, presigned URL hoặc response body nhạy cảm khi điều tra lỗi. Sử dụng **hostname canonical, registration ID, status code, error category, trace ID an toàn** theo nhu cầu.

## 23. Checklist trước khi triển khai endpoint và hostname

- [ ] Mỗi outbound/inbound endpoint có purpose, owner, nguồn cấu hình và mức tin cậy được xác định.
- [ ] URL được parse theo scheme/authority/host/port/path/query, không so `startswith`.
- [ ] Hostname/canonicalization/IDNA được áp dụng nhất quán giữa validation và transport.
- [ ] Không cho userinfo, control character hoặc scheme/protocol ngoài contract.
- [ ] Exact host/port/path allowlist được dùng cho partner cố định khi khả thi.
- [ ] Custom URL có quyền đăng ký, ownership/destination workflow và SSRF policy.
- [ ] Hành động nhạy cảm bắt buộc HTTPS theo thiết kế; không fallback HTTP.
- [ ] Trust chain và certificate hostname/SAN được verify bởi TLS stack đúng cấu hình.
- [ ] SNI và expected peer identity phù hợp endpoint đã được duyệt.
- [ ] IP literal và DNS hostname có quy tắc identity verification riêng.
- [ ] DNS/IP/IPv6 và kết nối thực chịu egress policy; không chỉ check IP trước khi connect.
- [ ] Redirect ở mọi hop bị tắt hoặc được validate lại theo đầy đủ policy.
- [ ] Retry/failover/connection pool không tạo đường chuyển đích hoặc quyền mới.
- [ ] Proxy/mesh runtime và environment variables được đánh giá, không bypass policy.
- [ ] Host/`:authority`/Forwarded headers chỉ được tin theo đường ingress đã xác minh.
- [ ] Reset link/callback dùng canonical origin/tenant domain registry có quyền.
- [ ] mTLS/workload identity xác minh peer; business authorization vẫn riêng biệt.
- [ ] Webhook outbound chỉ gửi event/payload đúng tenant, registration và account đích.
- [ ] Inbound webhook xác thực nguồn, event/version, tenant mapping và chống replay.
- [ ] OAuth/OIDC issuer, discovery, redirect, JWKS, token audience theo expected authority.
- [ ] Token/API key/secret không bị forward sang redirect/destination ngoài quyền.
- [ ] Khi TLS/DNS/registry/token lỗi không có `verify=False` hoặc global endpoint fallback.
- [ ] Có test certificate SAN sai, chain sai, DNS rebinding, IPv6 và redirect private.
- [ ] Có test cross-tenant, proxy/egress và alternate endpoint/legacy route.
- [ ] Có bằng chứng từ cấu hình và kết nối runtime thật: host, certificate, policy, payload.
- [ ] Audit và telemetry không chứa secret hoặc data payload không cần thiết.
- [ ] Kế hoạch rotate/disable/revoke/rollback gắn với owner, revision và rủi ro tồn dư.

**Kết luận:** **Kiểm tra endpoint và hostname** là xác minh **đúng đích được phép** và **đúng danh tính server thực sự đang kết nối** qua từng trust boundary. Parse URL, allowlist, DNS/IP policy, TLS certificate/hostname verification, mTLS, redirect control và quyền nghiệp vụ là **những lớp bổ sung**, không thể dùng một lớp thay tất cả. Khi endpoint được cấu hình đúng, nhưng DNS, proxy, certificate hoặc quyền tenant thay đổi, hệ thống phải tiếp tục **fail securely** và không mở đường kết nối rộng hơn. Đó là cách Secure Communication giảm attack surface, hạn chế exfiltration và đưa ra bằng chứng thiết kế an toàn trước khi triển khai.
