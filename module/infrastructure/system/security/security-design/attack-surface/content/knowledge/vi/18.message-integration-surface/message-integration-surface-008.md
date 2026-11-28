# Webhook sender

Webhook sender là thành phần chủ động gửi HTTP request đến endpoint đã đăng ký khi một sự kiện xảy ra trong hệ thống. Ví dụ, ứng dụng gửi event order.created đến hệ thống đối tác, thông báo payment.completed đến dịch vụ kế toán hoặc gửi security.alert đến nền tảng giám sát. Webhook giúp tích hợp gần thời gian thực mà không cần bên nhận liên tục polling.

Trong quản lý message và integration attack surface, webhook sender là một điểm tạo lưu lượng outbound đến đích có thể do người dùng, tenant hoặc đối tác cung cấp. Vì vậy, rủi ro quan trọng không chỉ là request có được ký hay không. Sender có thể bị lợi dụng để truy cập mạng nội bộ, cloud metadata hoặc dịch vụ quản trị nếu URL không được xác thực; có thể làm lộ dữ liệu nếu payload quá rộng; có thể bị dùng để gửi spam hoặc tạo tải; và có thể phát lại event nếu retry, timestamp hoặc idempotency được thiết kế sai. Endpoint receiver, delivery queue, signing secret, cấu hình subscription và control plane cũng thuộc attack surface.

Mục tiêu là kiểm kê mọi webhook endpoint, event subscription, tenant, nguồn dữ liệu, credential, network egress và delivery worker; xác minh quyền sở hữu endpoint; giới hạn URL và đích mạng; ký request theo giao thức rõ ràng; bảo vệ payload; kiểm soát retry/replay; và giám sát toàn bộ vòng đời delivery. Inventory cần liên kết endpoint với owner, tenant, event types, destination domain, verification status, auth method, secret reference, network policy, retry policy và bằng chứng kiểm thử.

## 1. Webhook sender là gì?

Webhook sender là dịch vụ gửi HTTP request đến một URL khi có event phù hợp. Sender thường nhận event nội bộ, chọn subscriber, tạo payload, ký request, xếp hàng delivery và gửi request qua worker.

Một luồng điển hình:

1. Ứng dụng phát sinh event nghiệp vụ hoặc hệ thống.
2. Event broker hoặc webhook service nhận event.
3. Subscription resolver xác định tenant và endpoint đăng ký event đó.
4. Payload builder chỉ chọn các trường được phép gửi.
5. Sender tạo event ID, timestamp và chữ ký.
6. Delivery queue lưu job cùng metadata cần thiết.
7. Worker kiểm tra destination policy rồi gửi HTTPS request.
8. Sender ghi nhận status, latency, attempt và response metadata.
9. Khi cần, sender retry theo policy hoặc đưa job vào dead-letter queue.

Webhook thường có semantics at-least-once: một event có thể được gửi nhiều lần nếu response bị mất hoặc sender không biết receiver đã xử lý hay chưa. Receiver cần idempotency; sender cần event ID ổn định và retry có giới hạn.

## 2. Webhook sender nằm ở đâu trong integration attack surface?

Webhook sender kết nối nhiều tài sản và ranh giới tin cậy:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| Subscription API | Tạo, sửa, tạm dừng và xóa endpoint | Unauthorized destination change |
| Endpoint registry | Lưu URL, tenant, event và trạng thái xác minh | SSRF, ownership gap, secret exposure |
| Event source | Phát sinh sự kiện nghiệp vụ | Event spoofing, overcollection |
| Event broker | Đệm và phân phối event | Queue access, message tampering, backlog |
| Payload builder | Chọn và serialize dữ liệu | Data leakage, injection, schema drift |
| Signing service | Tạo chữ ký và quản lý secret | Key exposure, incorrect signing |
| Delivery worker | Gửi HTTP request outbound | SSRF, egress abuse, resource exhaustion |
| Retry scheduler | Lập lịch gửi lại | Replay, retry storm, duplicate delivery |
| Receiver endpoint | Nhận và xử lý event | Receiver compromise, response abuse |
| Admin console | Quản trị integration | Privilege abuse, cross-tenant access |
| Logs/metrics | Ghi nhận delivery và lỗi | Payload/secret leakage, weak audit |
| Cloud/network layer | DNS, proxy, NAT, firewall và egress | Private network reachability |

Một webhook có thể được cấu hình bởi customer admin, partner operator hoặc internal automation. Cần ghi rõ ai có thể tạo endpoint, ai phê duyệt destination, ai chọn event types và ai có quyền xem delivery history.

## 3. Trust boundary và luồng dữ liệu

Webhook sender nhận event từ hệ thống nội bộ nhưng destination thường nằm ngoài quyền quản trị của sender. URL, DNS record, redirect và HTTP response từ receiver đều cần được xem là dữ liệu không tin cậy.

```mermaid
flowchart TD
    E[Internal Event Source] --> B[Event Broker]
    B --> S[Subscription Resolver]
    S --> P[Payload Builder]
    P --> Q[Delivery Queue]
    Q --> W[Isolated Webhook Worker]
    W --> V[Destination and Egress Policy]
    V --> R[External Receiver]
    K[Signing Key Store] --> W
    W --> O[Delivery Result / Observability]
    A[Admin Identity] --> C[Subscription Control Plane]
    C --> S
```

Các ranh giới quan trọng:

- **Event source-to-webhook service:** event cần có schema, producer identity và quyền phát sinh hợp lệ.
- **Tenant-to-endpoint registry:** tenant chỉ được quản lý endpoint thuộc tenant của mình.
- **Payload builder-to-queue:** payload và metadata phải được kiểm soát, mã hóa và có retention.
- **Worker-to-destination:** URL và DNS có thể bị thay đổi hoặc trỏ đến mạng không tin cậy.
- **Worker-to-secret store:** chỉ được đọc signing key hoặc credential của đúng endpoint.
- **Receiver-to-sender response:** status, header, body và redirect đều không tin cậy.
- **Operator-to-control plane:** thay đổi endpoint, event scope và secret phải được audit.

Không mặc định destination đã được đăng ký một lần sẽ luôn an toàn. DNS, redirect, endpoint ownership và network route có thể thay đổi theo thời gian.

## 4. Đăng ký endpoint và xác minh quyền sở hữu

Endpoint registration là bước quyết định sender sẽ gửi dữ liệu đến đâu. Nếu người dùng có thể đăng ký URL tùy ý mà không xác minh, sender có thể trở thành proxy để truy cập hệ thống nội bộ hoặc gửi dữ liệu đến bên thứ ba không được phép.

Quy trình đăng ký nên:

- Yêu cầu người đăng ký có quyền quản lý integration của tenant.
- Kiểm tra URL syntax và scheme; chỉ cho phép HTTPS trong production trừ ngoại lệ được phê duyệt.
- Từ chối URL chứa username/password hoặc thông tin xác thực trong authority.
- Chuẩn hóa hostname, port và path theo quy tắc rõ ràng.
- Xác minh quyền kiểm soát domain hoặc endpoint bằng challenge có nonce và thời hạn.
- Gắn endpoint với tenant, owner, mục đích và event types cụ thể.
- Yêu cầu xác minh lại khi đổi hostname, port hoặc destination quan trọng.
- Ghi audit cho create, verify, change, pause và delete.
- Có quy trình revoke endpoint khi owner hoặc integration không còn hợp lệ.

Một cách xác minh là gửi challenge token ngẫu nhiên đến endpoint và yêu cầu chủ endpoint phản hồi token qua một đường xác minh được định nghĩa. Challenge cần thời hạn, không tái sử dụng và không được coi là bằng chứng rằng mọi path trên domain đều an toàn.

Không chỉ xác minh domain bằng email nếu email không chứng minh quyền kiểm soát endpoint nhận dữ liệu. Với tích hợp nội bộ hoặc đối tác được phê duyệt, có thể dùng allowlist và quy trình onboarding thay cho challenge công khai.

## 5. URL validation và SSRF prevention

Server-side request forgery (SSRF) xảy ra khi attacker khiến sender gửi request đến đích mà sender có thể truy cập nhưng người dùng không được phép truy cập trực tiếp. Webhook sender là một bề mặt SSRF điển hình nếu destination do user cung cấp.

Các đích cần chặn theo policy:

- Loopback IPv4 và IPv6.
- Private IPv4 ranges và unique-local IPv6.
- Link-local addresses.
- Multicast, unspecified, reserved và special-use ranges.
- Cloud instance metadata và service discovery endpoint.
- Kubernetes API, node management, control plane và internal admin services.
- Domain nội bộ, hostname không public hoặc suffix được tổ chức dành riêng.
- Địa chỉ IP hoặc port nằm ngoài allowlist tích hợp.

Kiểm soát phải xử lý cả hostname và địa chỉ IP:

1. Parse URL bằng thư viện chuẩn; không tự viết parser đơn giản.
2. Chỉ chấp nhận scheme, port và hostname theo policy.
3. Chuẩn hóa IDNA, dấu chấm cuối hostname, IPv4/IPv6 literal và biểu diễn địa chỉ.
4. Resolve toàn bộ A/AAAA record và kiểm tra mọi địa chỉ trả về.
5. Từ chối nếu bất kỳ địa chỉ nào thuộc vùng cấm hoặc không nằm trong allowlist.
6. Ràng buộc kết nối thực tế với địa chỉ đã kiểm tra để tránh DNS rebinding.
7. Xác minh TLS certificate theo hostname ban đầu.
8. Áp dụng network egress policy như lớp bảo vệ độc lập.

Không chỉ kiểm tra hostname tại thời điểm đăng ký. DNS có thể thay đổi giữa lúc validate và lúc gửi; worker cần áp dụng policy tại thời điểm kết nối. Nếu dùng proxy, phải xác định proxy có thực hiện DNS resolution hay không và policy được thực thi ở hop nào.

## 6. DNS rebinding, redirects và kết nối thực tế

DNS rebinding có thể làm hostname hợp lệ resolve đến địa chỉ nội bộ ở thời điểm kết nối. Một kiểm tra DNS đơn lẻ tại lúc tạo endpoint không ngăn được tình huống này.

Biện pháp:

- Resolve và kiểm tra destination ngay trước khi mở kết nối.
- Pin hoặc ràng buộc IP đã kiểm tra với socket được sử dụng, đồng thời giữ hostname cho TLS SNI và certificate verification.
- Kiểm tra lại khi connection được thiết lập mới; không dùng DNS cache không kiểm soát.
- Xử lý cả IPv4, IPv6 và các dạng địa chỉ đặc biệt.
- Vô hiệu hóa redirect mặc định.
- Nếu nghiệp vụ cần redirect, giới hạn số hop và kiểm tra lại scheme, hostname, DNS, IP và port ở từng hop.
- Không cho phép redirect HTTPS xuống HTTP.
- Không chuyển tiếp Authorization, Cookie hoặc custom secret header sang host khác.
- Theo dõi destination IP thực tế trong metadata audit mà không ghi credential.

HTTP client có thể tự động theo redirect hoặc dùng proxy theo environment variable. Cấu hình cần tắt behavior không được kiểm soát và xác minh thư viện không âm thầm bỏ qua destination policy.

## 7. Network egress isolation

URL validation ở ứng dụng là cần thiết nhưng có thể có lỗi hoặc khác biệt giữa parser và network stack. Network egress policy tạo thêm một lớp bảo vệ nếu sender bị lợi dụng.

Thiết kế:

- Chạy webhook worker trong subnet hoặc network zone riêng.
- Mặc định chặn outbound đến private, loopback, link-local và management network.
- Chỉ cho phép DNS resolver, proxy và destination class cần thiết.
- Dùng egress proxy hoặc firewall có policy theo hostname/IP/port nếu phù hợp.
- Tách worker webhook khỏi service có quyền truy cập database, control plane hoặc metadata.
- Không cấp cloud instance role rộng cho worker.
- Chặn truy cập metadata service từ worker nếu không cần.
- Giới hạn network path đến Kubernetes API, node agent và admin endpoint.
- Ghi flow log và alert khi có outbound attempt ngoài policy.

Nếu sender phải gọi endpoint đối tác trên Internet, không có nghĩa worker cần quyền truy cập toàn bộ Internet và mạng nội bộ. Xác định rõ vùng đích và giới hạn egress theo threat model.

## 8. HTTP client, proxy và transport configuration

HTTP client của sender là một dependency bảo mật. Cấu hình mặc định có thể tự theo redirect, dùng proxy từ environment, giữ connection, gửi header mặc định hoặc chấp nhận certificate không hợp lệ nếu ứng dụng tùy chỉnh sai.

Rà soát:

- Certificate verification được bật và dùng trust store phù hợp.
- Không tắt hostname verification.
- Redirect disabled hoặc có policy kiểm tra từng hop.
- Proxy configuration được kiểm soát, không lấy tùy ý từ user input.
- Connect timeout, read timeout và total deadline được đặt.
- Response body có giới hạn kích thước.
- Connection pool và số kết nối đồng thời có giới hạn.
- Không gửi cookie jar giữa các destination.
- Không tự động chuyển tiếp credential khi host thay đổi.
- HTTP protocol negotiation và connection reuse tương thích với proxy/receiver.
- DNS resolution và socket destination có thể được audit.

Không dùng một HTTP session chia sẻ giữa tenant nếu session có cookie, client certificate hoặc credential theo endpoint. Connection pool cần được phân tách theo trust context hoặc không lưu state xác thực giữa destination.

## 9. TLS và xác thực server

Webhook sender thường gửi payload chứa dữ liệu nghiệp vụ qua Internet. TLS bảo vệ confidentiality và integrity trên đường truyền, đồng thời xác thực server nếu client kiểm tra certificate đúng cách.

Yêu cầu:

- Dùng HTTPS cho endpoint production.
- Xác minh certificate chain, hostname và thời hạn.
- Không cho phép certificate validation bị tắt qua cấu hình tenant.
- Dùng TLS policy được hỗ trợ và cập nhật.
- Theo dõi certificate expiry và handshake failure.
- Không gửi payload nhạy cảm qua HTTP cleartext.
- Với hệ thống yêu cầu cao, đánh giá mTLS hoặc private connectivity đến đối tác.
- Khi dùng mTLS, quản lý client certificate theo endpoint/tenant và có rotation/revocation.

TLS không xác thực rằng endpoint có quyền nhận một loại event cụ thể. Sender vẫn cần endpoint ownership verification, authorization và payload scope.

## 10. Request signing bằng HMAC

Request signing cho phép receiver xác minh request thực sự đến từ sender có signing secret tương ứng và nội dung không bị thay đổi trên đường truyền. Một thiết kế phổ biến dùng HMAC-SHA256 trên raw request body kết hợp timestamp.

Ví dụ header minh họa:

```http
POST /hooks/events HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt_01JEXAMPLE
X-Webhook-Timestamp: 1795867200
X-Webhook-Signature: v1=hex_encoded_hmac
```

Một cách tính chữ ký có thể dùng chuỗi timestamp, dấu phân cách và raw body bytes. Cả sender và receiver phải thống nhất chính xác thuật toán, encoding, header name, timestamp unit và cách canonicalize. Không ký JSON đã parse rồi serialize lại nếu byte representation có thể thay đổi giữa hai phía.

Nguyên tắc:

- Dùng HMAC-SHA256 hoặc thuật toán được tổ chức phê duyệt.
- Dùng secret ngẫu nhiên có entropy đủ cao, riêng cho từng endpoint hoặc integration.
- Ký raw body bytes và timestamp theo format đã định nghĩa.
- Gắn signature version để có thể nâng cấp thuật toán.
- Không đặt secret trong URL, payload, log hoặc dashboard.
- Không dùng checksum không có secret làm bằng chứng xác thực.
- Không dùng chữ ký cho một body khác với body thực tế được gửi.
- Có test vector chung cho sender và receiver.

Ví dụ pseudocode:

```text
signed_content = timestamp + "." + raw_body
signature = HMAC_SHA256(endpoint_secret, signed_content)
header = "v1=" + HEX(signature)
```

Pseudocode chỉ mô tả nguyên tắc. Triển khai thực tế phải thống nhất byte encoding và cách so sánh chữ ký ở receiver; receiver nên dùng constant-time comparison.

## 11. Timestamp, replay protection và event identity

Một request đã ký hợp lệ vẫn có thể bị chặn lại và gửi lại nếu receiver không kiểm tra thời gian và event identity. Timestamp giới hạn cửa sổ replay; event ID giúp phát hiện delivery trùng.

Thiết kế:

- Gửi timestamp theo đơn vị và format thống nhất.
- Receiver chỉ chấp nhận timestamp trong cửa sổ sai lệch cho phép.
- Event ID ổn định qua mọi lần retry của cùng một event.
- Receiver lưu event ID đã xử lý trong khoảng thời gian phù hợp với retry/replay window.
- Có thể kết hợp endpoint ID, event ID và timestamp trong signed content.
- Không tạo event ID mới mỗi lần retry.
- Xác định rõ cách xử lý clock skew và đồng bộ thời gian.
- Ghi nhận duplicate/replay mà không thực hiện lại side effect.

Webhook delivery thường at-least-once nên duplicate có thể xảy ra hợp lệ. Receiver cần idempotency; sender cần retry cùng event identity và không coi duplicate response là lỗi bảo mật nếu giao thức cho phép.

## 12. Secret lifecycle và rotation

Signing secret là credential có thể giả mạo webhook nếu bị lộ. Secret cần được quản lý theo endpoint và có vòng đời rõ.

Biện pháp:

- Sinh secret bằng cryptographically secure random generator.
- Lưu trong secret manager hoặc vault được kiểm soát.
- Mỗi endpoint/tenant có secret riêng; tránh dùng một global secret.
- Chỉ worker cần gửi đến endpoint mới được đọc secret tương ứng.
- Không trả secret đầy đủ qua API sau lần tạo đầu tiên.
- Cho phép rotation với giai đoạn overlap có thời hạn.
- Hỗ trợ key ID/version để receiver biết key nào được dùng.
- Revoke secret cũ sau khi xác minh receiver đã chuyển.
- Audit secret create, rotate, revoke và access.
- Không log signature input, secret hoặc request header nhạy cảm.

Rotation cần có quy trình tránh outage: tạo key mới, phân phối qua kênh an toàn, sender bắt đầu ký bằng key mới, receiver chấp nhận key mới và key cũ trong khoảng chuyển đổi, sau đó thu hồi key cũ. Thời gian overlap phải ngắn và được theo dõi.

## 13. Payload minimization và data classification

Webhook thường được gửi đến hệ thống ngoài tổ chức. Payload cần chứa đúng dữ liệu receiver cần để xử lý event, không nên gửi toàn bộ record chỉ vì tiện.

Thực hành:

- Xác định event schema và purpose cho từng subscription.
- Chỉ gửi field được phê duyệt.
- Phân loại dữ liệu cá nhân, tài chính, bí mật và dữ liệu nội bộ.
- Dùng reference ID để receiver lấy thêm dữ liệu qua API được xác thực nếu cần.
- Redact token, password, private key, session ID và internal metadata.
- Tránh gửi full object, audit history hoặc dữ liệu không liên quan.
- Tách event type có dữ liệu nhạy cảm và yêu cầu approval/contract riêng.
- Hỗ trợ payload version và schema evolution.
- Đánh giá retention và quyền lưu payload ở queue, retry store và logs.

Payload càng lớn càng tăng tác động của endpoint compromise, queue leak và log exposure. Data minimization là biện pháp giảm thiểu rủi ro ngay từ nguồn.

## 14. Event schema, serialization và injection

Payload nên có schema rõ ràng, version và event identity. Sender cần serialize bằng JSON library chuẩn thay vì nối chuỗi hoặc chèn giá trị vào template không an toàn.

Các trường nên cân nhắc:

| Trường | Mục đích |
|---|---|
| id | Event ID ổn định qua retry |
| type | Loại event đã đăng ký |
| created_at | Thời điểm event phát sinh |
| sent_at | Thời điểm delivery attempt |
| version | Phiên bản schema |
| tenant_ref | Tham chiếu tenant không tiết lộ dữ liệu thừa |
| data | Payload tối thiểu đã được phân loại |

Rà soát:

- Kiểu dữ liệu, độ dài và required field được validate.
- Field name và event type nằm trong allowlist.
- JSON escaping được xử lý bởi serializer.
- Không cho tenant cung cấp raw header, raw HTTP method hoặc body tùy ý.
- Không đánh giá template hoặc script từ event payload.
- Không chèn event data vào shell command, URL path hoặc query string.
- Payload có giới hạn kích thước và nesting depth.
- Schema version tương thích và có quy trình deprecation.

Nếu receiver cần signature trên payload, sender phải ký đúng byte sequence cuối cùng sau serialization. Không thay đổi body sau khi tạo signature.

## 15. Tenant isolation và subscription authorization

Một webhook service đa tenant cần bảo đảm tenant chỉ quản lý endpoint, secret, event và delivery thuộc tenant của mình.

Rà soát:

- Tenant identity lấy từ session/token đã xác thực, không lấy trực tiếp từ body làm nguồn tin cậy.
- API kiểm tra ownership trước create, update, pause, test, rotate và delete.
- Query delivery history được giới hạn theo tenant và endpoint.
- Secret reference được ràng buộc với endpoint và tenant.
- Event router không thể gửi event tenant A đến endpoint tenant B.
- Subscription không cho phép tenant tự đăng ký event nội bộ hoặc dữ liệu ngoài quyền.
- Admin/support cross-tenant access có approval, audit và thời hạn.
- Cache key và queue partition không trộn dữ liệu tenant.
- Retry worker xác minh lại tenant/endpoint binding trước khi gửi.

Không chỉ kiểm tra quyền ở API quản lý endpoint. Event routing và background worker cũng phải enforce tenant binding; đây là nơi có thể xảy ra cross-tenant delivery nếu metadata bị thay đổi hoặc queue message bị giả mạo.

## 16. Event subscription và quyền nhận event

Tenant hoặc partner có thể chọn event type mà endpoint muốn nhận. Không nên cho subscriber đăng ký mọi event theo mặc định.

Kiểm soát:

- Event types có catalog, mô tả dữ liệu và classification.
- Subscription chỉ cho phép event type được tenant/partner phê duyệt.
- Event nhạy cảm yêu cầu role hoặc approval cao hơn.
- Có thể filter theo resource scope mà không cho người dùng tự viết query không giới hạn.
- Subscription được giới hạn số lượng và tần suất.
- Khi quyền tenant thay đổi, subscription được review hoặc revoke.
- Event không được gửi nếu resource đã bị xóa hoặc consent/purpose không còn hợp lệ theo policy.
- Có cơ chế test event dùng dữ liệu giả lập.

Không dùng test event chứa dữ liệu thật. Cần đánh dấu rõ event thử nghiệm để receiver không thực hiện nghiệp vụ thật.

## 17. Delivery queue và message integrity

Queue tách event generation khỏi HTTP delivery, giúp retry và hấp thụ tải. Tuy nhiên, queue chứa payload, destination reference và delivery metadata nên cần bảo vệ như data store nhạy cảm.

Rà soát:

- Producer nào có quyền publish delivery job?
- Consumer/worker nào có quyền đọc và ack queue?
- Queue message có schema validation và integrity protection không?
- Destination được lấy từ registry có kiểm tra hay tin URL nằm trong message?
- Payload/metadata có mã hóa khi lưu và truyền không?
- Queue retention và dead-letter retention có giới hạn không?
- Message visibility/lease và acknowledgement có thể gây duplicate không?
- Queue partition có tách tenant hoặc trust domain khi cần?
- Replay hoặc redrive có audit và approval không?

Không coi queue message là đáng tin chỉ vì nó đến từ broker nội bộ. Nếu producer hoặc queue bị compromise, worker có thể nhận destination/payload giả mạo. Worker cần kiểm tra endpoint ID và policy từ registry tin cậy, không dùng URL tự do trong job payload.

## 18. Retry, backoff và delivery semantics

Retry giúp xử lý lỗi mạng tạm thời nhưng có thể gây tải hoặc gửi lặp nếu không giới hạn.

Policy cần xác định:

- Số lần thử tối đa và thời gian tồn tại của event.
- Exponential backoff với jitter để tránh retry đồng loạt.
- Xử lý Retry-After trong giới hạn được cấu hình.
- Lỗi nào retry: network timeout, 408, 429 và một số 5xx theo policy.
- Lỗi nào không retry mặc định: phần lớn 4xx do request/schema/auth, trừ trường hợp cụ thể như 408/429.
- 3xx được xử lý theo redirect policy; không tự động coi redirect là thành công.
- Response 2xx được xác định theo contract receiver.
- Sau retry limit, đưa vào dead-letter queue và thông báo owner.
- Retry không tạo event ID hoặc signature identity mới ngoài timestamp/attempt metadata được thiết kế.

Không retry vô hạn. Một endpoint lỗi có thể tạo backlog và chiếm worker pool; cần circuit breaker, endpoint pause và quota.

## 19. Idempotency và duplicate delivery

Sender không thể luôn biết receiver đã xử lý event hay chưa. Ví dụ, receiver xử lý xong nhưng response bị mất; sender timeout và gửi lại. Vì vậy, duplicate delivery là tình huống bình thường trong at-least-once delivery.

Nguyên tắc:

- Event ID giữ nguyên giữa các attempt.
- Có delivery attempt ID riêng để phân biệt từng lần gửi.
- Receiver dùng event ID hoặc idempotency key để deduplicate.
- Sender ghi nhận event ID, endpoint ID, attempt count và outcome.
- Retry không tạo side effect mới ở sender hoặc receiver.
- Có retention cho idempotency record dài hơn retry window.
- Xác định cách xử lý out-of-order event.
- Nếu event cần thứ tự, dùng sequence/version theo aggregate hoặc partition.

Không hứa exactly-once delivery nếu hệ thống chỉ có queue và HTTP request thông thường. Mô tả semantics chính xác trong contract và thiết kế receiver idempotent.

## 20. HTTP response và receiver behavior

Receiver response là dữ liệu không tin cậy. Sender chỉ cần status và một lượng metadata nhỏ để quyết định retry; không cần tải hoặc parse response body tùy ý.

Kiểm soát:

- Giới hạn response body size và thời gian đọc.
- Không thực thi nội dung response.
- Không theo link hoặc callback URL do response body cung cấp.
- Không dùng response header để thay đổi destination, secret hoặc event scope.
- Redact body/header nhạy cảm trong log.
- Parse Retry-After an toàn và giới hạn thời gian chờ.
- Xử lý status theo contract rõ ràng.
- Không để response body lớn chiếm memory worker.
- Không phản chiếu response body nguyên vẹn vào dashboard hoặc API admin.

Receiver có thể trả HTML, JSON lỗi, redirect hoặc dữ liệu bất thường. Sender cần xử lý như untrusted input và chỉ lưu metadata cần thiết.

## 21. Timeout, concurrency và rate limiting

Webhook endpoint có thể chậm, treo hoặc cố tình giữ connection mở. Nếu sender không giới hạn tài nguyên, một số destination có thể làm cạn worker, socket hoặc queue.

Giới hạn cần xác định:

- DNS/connect/TLS handshake timeout.
- Read timeout và total request deadline.
- Response body size.
- Payload size.
- Số delivery đồng thời toàn hệ thống.
- Quota theo tenant và endpoint.
- Số connection trong pool.
- Retry queue depth và event age.
- Số event/giây và burst allowance.
- Thời gian worker giữ job.

Dùng bulkhead để endpoint chậm không ảnh hưởng các tenant khác. Circuit breaker có thể tạm dừng endpoint khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, sau đó thử phục hồi theo policy. Rate limit phải bảo vệ cả sender và receiver; không để một tenant gửi event làm ảnh hưởng hệ thống khác.

## 22. Header, credential và outbound authentication

Webhook sender thường gửi content type, event ID, timestamp và signature. Một số tích hợp cần bearer token, basic auth hoặc client certificate; đây là credential có thể bị lộ nếu quản lý sai.

Nguyên tắc:

- Sender tự kiểm soát HTTP method, Host, Content-Length, Content-Type và header security.
- Không cho người dùng tùy ý đặt Host, Cookie, Authorization hoặc hop-by-hop header.
- Không gửi cookie jar hoặc credential của ứng dụng nội bộ.
- Nếu dùng bearer token, lưu trong secret manager và scope riêng theo endpoint.
- Không đặt token trong URL query string.
- Không chuyển credential khi redirect sang host khác.
- Ưu tiên HMAC signing nếu receiver có thể xác minh chữ ký thay vì dùng token quyền rộng.
- Với OAuth, dùng audience, scope, expiry và refresh flow được giới hạn.
- Với mTLS, certificate riêng theo integration và có revoke.

Custom header do tenant cung cấp cần allowlist tên, giới hạn kích thước và cấm các header có thể thay đổi routing, proxy behavior hoặc authentication ngoài policy.

## 23. Endpoint change, verification và pause

Đổi destination có thể chuyển dữ liệu sang host mới. Đây là thao tác nhạy cảm tương tự thay đổi tài khoản nhận dữ liệu.

Quy trình:

- Yêu cầu quyền quản trị endpoint của tenant.
- Xác minh lại hostname/destination mới.
- Áp dụng SSRF và egress validation ở thời điểm update và delivery.
- Tạo audit event chứa actor, old/new destination reference và reason.
- Có thể yêu cầu approval cho endpoint nhận dữ liệu nhạy cảm.
- Không gửi event trong thời gian endpoint đang pending verification.
- Hỗ trợ pause ngay lập tức khi nghi ngờ endpoint compromise.
- Khi delete, xử lý queue đang chờ theo policy: cancel, expire hoặc drain có kiểm soát.
- Revoke secret cũ và xóa credential theo retention policy.

Không chỉ disable subscription ở UI trong khi queue còn job cũ có thể gửi. Worker cần kiểm tra trạng thái endpoint/subscription ngay trước delivery hoặc dùng revocation/version mechanism có hiệu lực rõ ràng.

## 24. Payload privacy, queue retention và data deletion

Payload có thể tồn tại trong broker, retry store, dead-letter queue, delivery log và backup. Xóa endpoint không tự động xóa mọi payload đã tạo.

Rà soát:

- Queue retention và dead-letter retention có giới hạn không?
- Payload có được mã hóa khi lưu và truyền không?
- Ai có quyền đọc queue hoặc redrive message?
- Logs có lưu payload hoặc response body không?
- Payload có thể chứa PII, payment detail hoặc confidential data không?
- Khi tenant yêu cầu xóa, event chưa gửi được xử lý thế nào?
- Backup/replica có giữ payload sau deletion không?
- Có thể purge theo tenant/endpoint/event class không?
- Delivery history có lưu tối thiểu metadata thay vì full body không?

Áp dụng retention theo classification và purpose. Nếu cần lưu bằng chứng delivery, giữ event ID, timestamp, destination reference, status và hash của payload thay vì nội dung đầy đủ khi có thể.

## 25. Observability, audit và alerting

Webhook service cần log đủ để biết ai cấu hình endpoint, event nào được gửi, đến đâu, bằng credential version nào và kết quả ra sao. Không ghi secret hoặc payload nhạy cảm.

Sự kiện nên ghi:

- Endpoint created, verified, updated, paused, resumed và deleted.
- Actor, tenant, endpoint ID, destination domain reference và approval.
- Subscription event types thay đổi.
- Signing secret created/rotated/revoked và key version.
- Delivery created, attempted, succeeded, failed, retried, expired và dead-lettered.
- Destination IP/network policy decision và redirect rejection.
- TLS/certificate failure và authentication error.
- Rate limit, circuit breaker và queue backlog.
- Manual replay/redrive và actor thực hiện.
- Egress policy violation và worker exception.

Không ghi URL có embedded credential, full Authorization header, signing secret, bearer token, raw payload hoặc response body mặc định. Destination URL có thể chứa path token; cần redact path/query theo policy.

Metrics:

- Delivery success/failure rate theo endpoint/tenant.
- Latency, timeout và response status distribution.
- Retry count, event age và dead-letter volume.
- Queue depth và worker saturation.
- Outbound destination policy rejection.
- Endpoint verification coverage.
- Secret rotation age và certificate expiry.
- Payload size distribution.
- Rate-limit/circuit-breaker activation.

Alert khi endpoint production đổi sang domain chưa xác minh, worker thử truy cập IP bị cấm, tỷ lệ 4xx/5xx tăng đột biến, queue backlog vượt ngưỡng hoặc một tenant tạo delivery volume bất thường.

## 26. Thiết kế inventory cho webhook sender

Inventory nên ghi endpoint, tenant, event scope và cách bảo vệ outbound request. Không lưu secret hoặc payload thật.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Endpoint ID, integration ID, tenant ID | Xác định tài sản |
| Ownership | Business owner, technical owner, partner owner | Giao trách nhiệm |
| Destination | Scheme, hostname, port, path reference, verified_at | Kiểm soát đích |
| Network | DNS/IP policy, egress zone, proxy, allowlist | Ngăn SSRF |
| Subscription | Event types, resource scope, payload schema | Giới hạn dữ liệu |
| Identity | Tenant admin, service identity, worker role | Quản lý quyền |
| Authentication | HMAC version, mTLS, OAuth/token reference | Xác minh request |
| Secret | Vault reference, key version, rotation date | Quản lý credential |
| Delivery | Timeout, retry, rate, concurrency, circuit breaker | Kiểm soát vận hành |
| Replay | Event ID, timestamp window, idempotency contract | Ngăn replay/duplicate |
| Storage | Queue, DLQ, retention, encryption | Bảo vệ payload |
| Monitoring | Audit, metrics, alert, log redaction | Phát hiện bất thường |
| Lifecycle | Pending, verified, active, paused, revoked, retired | Quản lý vòng đời |
| Evidence | Config source, test date, observed_at | Truy vết và độ mới |

Ví dụ bản ghi:

```yaml
webhook_endpoint_id: partner-orders-events
tenant: partner-tenant
owner: partner-integrations
destination:
  scheme: https
  hostname: hooks.partner.example
  port: 443
  verification_status: verified
  verified_at: recorded-in-evidence
network_policy:
  private_and_link_local_denied: true
  dns_rebinding_protection: enabled
  redirects: disabled
  egress_zone: webhook-workers
subscription:
  events:
    - order.created
    - order.cancelled
  payload_schema: orders-event-v2
  data_classification: confidential
authentication:
  signing: hmac-sha256
  secret_reference: vault://integrations/partner-orders
  key_version: v3
delivery:
  connect_timeout_seconds: 3
  total_timeout_seconds: 10
  max_attempts: approved-policy
  rate_limit: approved-policy
replay:
  stable_event_id: true
  timestamp_validation_contract: enabled
storage:
  queue_encryption: enabled
  retention: approved-policy
lifecycle_status: active
```

Các giá trị chỉ minh họa. Không ghi secret, bearer token, raw payload hoặc signed URL vào inventory; dùng reference đến secret manager và audit system.

## 27. Kiểm thử webhook sender có phạm vi

Kiểm thử cần xác định tenant, endpoint, event type, destination domain, worker environment và loại request được phép. Dùng receiver thử nghiệm do nhóm kiểm soát và payload giả lập.

Kế hoạch nên ghi:

- Webhook service, tenant và endpoint ID.
- Destination hostname/IP và port nằm trong scope.
- Event types và payload fields được phép.
- Signing key thử nghiệm và receiver test identity.
- Network egress source, proxy và destination allowlist.
- Giới hạn event count, request rate, concurrency và thời gian.
- Retry, replay, redirect và timeout behavior cần xác minh.
- Các destination/network range bị loại trừ.
- Điều kiện dừng, người liên hệ và cách xóa test data.
- Audit reference, delivery ID và bằng chứng cần lưu.

Các bước xác minh an toàn:

1. Đối chiếu endpoint registry với owner, tenant và verification status.
2. Kiểm tra scheme, URL parser, port, DNS A/AAAA và IP classification bằng test fixture.
3. Xác minh worker chặn loopback, private, link-local, metadata và management destination trong lab.
4. Kiểm tra DNS rebinding và redirect handling bằng controlled test domain.
5. Xác minh TLS certificate/hostname validation.
6. Kiểm tra chữ ký HMAC trên raw body và timestamp bằng test vector.
7. Xác minh event ID ổn định qua retry và receiver xử lý idempotent.
8. Kiểm tra payload chỉ chứa field được phép và không chứa secret.
9. Xác minh tenant A không thể sửa endpoint hoặc đọc delivery của tenant B.
10. Kiểm tra timeout, response size, rate limit, backoff và DLQ.
11. Đối chiếu audit log, secret rotation và egress log.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không gửi request đến cloud metadata, internal production service, hệ thống quản trị hoặc host không thuộc phạm vi. Không flood endpoint đối tác hoặc sử dụng payload nhạy cảm thật. Kiểm tra SSRF bằng canary service và network lab do nhóm kiểm thử kiểm soát.

## 28. Ứng phó khi webhook sender bị lạm dụng

Khi phát hiện outbound request bất thường, endpoint bị đổi trái phép hoặc signing secret lộ, cần xác định destination, payload, tenant và worker có liên quan.

Quy trình xử lý:

1. Xác định endpoint ID, tenant, event type, worker, delivery ID và thời gian.
2. Bảo toàn audit event, queue metadata, network flow và destination decision.
3. Pause endpoint/subscription hoặc chặn egress theo incident plan.
4. Xác định endpoint có bị đổi, DNS có thay đổi hoặc redirect có được theo dõi không.
5. Xác định event/payload nào đã gửi, receiver nào nhận và dữ liệu có thể bị lộ.
6. Revoke/rotate signing secret, bearer token hoặc client certificate liên quan.
7. Kiểm tra worker có truy cập private network, metadata hoặc service khác không.
8. Kiểm tra queue, retry và DLQ để tránh job cũ tiếp tục gửi.
9. Khôi phục endpoint từ cấu hình đã xác minh và phát lại event theo approval/idempotency policy nếu cần.
10. Cập nhật egress rule, endpoint verification, alert, inventory và incident finding.

Không chỉ xóa endpoint registry record nếu queue vẫn còn job tham chiếu. Cần vô hiệu hóa delivery theo endpoint/version và xác minh worker không thể tiếp tục gửi đến destination đã revoke.

## 29. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy cảm payload, mức độ tin cậy của destination, khả năng tiếp cận mạng từ worker và quyền của principal quản lý subscription.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Destination trust | Endpoint đã xác minh ownership và có owner hiện tại không? |
| Network reachability | Worker có thể truy cập private, metadata hoặc management network không? |
| Payload sensitivity | Event có chứa PII, financial data, token hoặc confidential data không? |
| Identity | Ai có quyền tạo, đổi, pause hoặc replay endpoint? |
| Signing | Request có chữ ký, timestamp và key riêng theo endpoint không? |
| Replay | Event ID ổn định và receiver có idempotency không? |
| Delivery control | Timeout, retry, concurrency và rate limit có giới hạn không? |
| Tenant isolation | Endpoint, secret, queue và history có tách tenant không? |
| Persistence | Queue, DLQ, logs và backup giữ payload trong bao lâu? |
| Confidence | URL validation, DNS pinning và egress policy đã được kiểm thử runtime chưa? |

Các trường hợp thường cần ưu tiên cao:

- Endpoint do user cung cấp được gọi mà không có URL/IP validation.
- Worker có thể truy cập metadata, loopback hoặc private management network.
- Redirect được theo tự động đến destination chưa kiểm tra.
- Payload nhạy cảm được gửi qua HTTP hoặc đến endpoint chưa xác minh ownership.
- Một signing secret dùng chung cho nhiều tenant hoặc integration.
- Credential nằm trong URL, log hoặc custom header không kiểm soát.
- Tenant có thể đổi destination hoặc đăng ký event ngoài quyền.
- Retry không giới hạn tạo delivery storm hoặc replay không kiểm soát.
- Queue/DLQ chứa payload nhạy cảm và có quyền đọc rộng.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ endpoint có owner và verification status | Đo độ bao phủ endpoint registry |
| Tỷ lệ delivery chỉ dùng HTTPS với certificate validation | Đo transport security |
| Số outbound request bị chặn do destination policy | Phát hiện SSRF attempt hoặc misconfiguration |
| Tỷ lệ worker nằm trong egress-isolated zone | Đo network containment |
| Tỷ lệ endpoint dùng secret riêng và rotation đúng hạn | Đo signing key hygiene |
| Tỷ lệ event có stable ID và timestamp contract | Đo replay/idempotency readiness |
| Tỷ lệ payload theo schema/minimization policy | Đo data minimization |
| Retry/DLQ rate và event age | Theo dõi delivery health |
| Số endpoint đổi destination ngoài workflow | Phát hiện config tampering |
| Tỷ lệ audit coverage cho endpoint/secret/replay | Đo khả năng truy vết |
| Thời gian pause/revoke endpoint khi incident | Đo hiệu quả containment |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng tỷ lệ request có HMAC; cần xét destination, egress, payload, tenant authorization và retry behavior.

## 30. Ví dụ thực hành: webhook gửi sự kiện đơn hàng cho đối tác

Một nền tảng thương mại cho phép đối tác đăng ký URL để nhận order.created và order.cancelled. Sender tạo JSON payload, ký HMAC và gửi qua queue. Khi rà soát, nhóm phát hiện URL được chấp nhận nếu parser đọc được, worker tự động theo redirect, một HMAC secret được dùng chung cho nhiều endpoint và payload gửi toàn bộ customer object.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| URL không kiểm tra DNS/IP | SSRF đến private hoặc metadata endpoint | Resolve/validate mỗi lần kết nối và chặn egress |
| Tự động theo redirect | Redirect có thể chuyển request đến host nội bộ | Tắt redirect hoặc validate từng hop |
| Secret dùng chung | Lộ một key ảnh hưởng nhiều đối tác | Secret riêng theo endpoint và rotation |
| Payload chứa full customer object | Gửi dữ liệu vượt nhu cầu | Schema tối thiểu, chỉ gửi order reference và field được phép |
| Retry không có event ID ổn định | Receiver có thể xử lý side effect nhiều lần | Stable event ID và idempotency contract |

Nhóm bổ sung endpoint challenge, HTTPS-only, DNS/IP validation, egress isolation, redirect disabled, HMAC key riêng và event ID ổn định. Payload được thu gọn theo schema. Worker giới hạn timeout, response size, concurrency và retry; endpoint có thể pause để ngăn job cũ tiếp tục gửi. Kiểm thử trong lab xác minh private IP bị chặn, signature hợp lệ trên raw body, duplicate event không tạo side effect và tenant không thể đổi endpoint của tenant khác.

Ví dụ cho thấy HMAC chỉ xác minh nguồn và tính toàn vẹn của request. Nó không ngăn sender gửi dữ liệu đến sai host, không giới hạn payload và không ngăn SSRF nếu network policy yếu.

## 31. Sai lầm thường gặp

- **Chỉ kiểm tra URL lúc đăng ký:** DNS có thể đổi sau đó hoặc bị rebinding.
- **Tin HTTPS là đủ:** TLS không chứng minh endpoint được phép nhận dữ liệu.
- **Tự động theo redirect:** có thể chuyển request đến địa chỉ chưa kiểm tra.
- **Chặn hostname nhưng không kiểm tra IP:** bỏ sót private, link-local hoặc metadata address.
- **Chỉ validate ở ứng dụng:** thiếu egress isolation khi parser hoặc logic validation có lỗi.
- **Dùng một signing secret cho mọi endpoint:** mở rộng phạm vi khi một key bị lộ.
- **Ký JSON sau khi parse/serialize lại:** sender và receiver có thể tính signature trên byte khác nhau.
- **Không có timestamp/event ID:** tăng nguy cơ replay và xử lý trùng.
- **Retry vô hạn:** tạo retry storm và backlog.
- **Coi HTTP 2xx là exactly-once:** receiver có thể đã xử lý nhưng response bị mất.
- **Gửi toàn bộ object:** tăng tác động khi endpoint compromise.
- **Cho tenant tự đặt mọi header:** có thể làm sai routing, auth hoặc proxy behavior.
- **Tin queue nội bộ:** worker vẫn có thể nhận job giả hoặc destination không hợp lệ.
- **Xóa endpoint nhưng để queue gửi tiếp:** delivery cũ có thể đi đến destination đã revoke.
- **Log raw payload và credential:** biến observability thành nơi rò rỉ dữ liệu.

## 32. Checklist quản lý webhook sender

- [ ] Đã kiểm kê webhook service, endpoint, tenant, owner, event types và consumer.
- [ ] Endpoint registration yêu cầu authorization và xác minh quyền sở hữu.
- [ ] Chỉ cho phép HTTPS và port theo policy; URL parser dùng thư viện chuẩn.
- [ ] DNS A/AAAA được kiểm tra; private, loopback, link-local, metadata và special-use IP bị chặn.
- [ ] Destination được kiểm tra tại thời điểm kết nối để chống DNS rebinding.
- [ ] Redirect bị tắt hoặc mỗi hop được validate lại; không downgrade HTTPS.
- [ ] Worker chạy trong egress-isolated network và không có quyền metadata/admin không cần thiết.
- [ ] TLS certificate và hostname verification được bật.
- [ ] Request được ký bằng HMAC hoặc cơ chế xác thực được phê duyệt; key riêng theo endpoint.
- [ ] Timestamp, stable event ID và replay/idempotency contract được định nghĩa.
- [ ] Secret được lưu trong vault, rotate/revoke và không xuất hiện trong log/API.
- [ ] Payload được tối thiểu hóa, phân loại và validate theo schema.
- [ ] Tenant chỉ quản lý endpoint, secret, event và delivery của mình.
- [ ] Queue producer/consumer, message integrity, retention và DLQ được bảo vệ.
- [ ] Retry có giới hạn, exponential backoff, jitter và circuit breaker.
- [ ] Timeout, response size, concurrency, quota và rate limit được đặt.
- [ ] HTTP client không chia sẻ cookie/credential giữa destination và không tin response.
- [ ] Endpoint pause/revoke ngăn cả delivery job đang chờ.
- [ ] Logs redact URL token, header, secret, payload và response body.
- [ ] Audit bao phủ endpoint, subscription, secret, delivery, replay và egress decision.
- [ ] Kiểm thử có scope, canary receiver, dữ liệu giả lập và điều kiện dừng.
- [ ] Incident response bao gồm egress containment, queue purge/hold và secret rotation.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Webhook sender là một dịch vụ outbound có thể chuyển dữ liệu nội bộ đến endpoint bên ngoài. Khi endpoint được xác minh, URL và DNS được kiểm tra tại thời điểm kết nối, worker bị cô lập egress, payload được tối thiểu hóa, request được ký và retry có kiểm soát, tổ chức có thể cung cấp tích hợp đáng tin cậy mà vẫn hạn chế SSRF, data leakage, replay và lạm dụng delivery.
