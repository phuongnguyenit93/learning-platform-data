# Mã hóa in transit

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **data in transit** và các mối đe dọa khi dữ liệu đi qua mạng, kể cả mạng riêng, proxy, service mesh, message broker và kết nối đến nhà cung cấp bên ngoài.
2. Phân biệt **mã hóa trên đường truyền (confidentiality)**, **toàn vẹn (integrity)**, **xác thực peer (authentication)**, **phân quyền (authorization)** và **bảo vệ nội dung đầu cuối**; không coi TLS là phương án giải quyết mọi lớp bảo mật.
3. Giải thích vai trò của **TLS**, xác minh chứng thư, hostname/SAN, trust anchor, cipher suite, khóa phiên và tính bí mật chuyển tiếp; hiểu các lưu ý về TLS 1.3, TLS 1.2 và HTTP/3.
4. Xác định điểm **TLS termination**, các hop có plaintext và trường hợp cần TLS/mTLS giữa Gateway, service, database, broker, object storage hoặc cloud provider.
5. Thiết kế giao tiếp **fail securely**, không bỏ xác minh chứng thư, không hạ cấp sang HTTP khi gặp lỗi, không chấp nhận client identity hoặc issuer tùy ý.
6. Quản lý cấp phát, xoay, thu hồi chứng thư và khóa, bảo vệ telemetry, bảo đảm triển khai thực tế khớp với sơ đồ kiến trúc.
7. Viết bài kiểm thử tích cực/âm tính, lập threat model, kiểm tra cấu hình mẫu và ghi ADR/checklist trước khi triển khai.

## 1. Tình huống: HTTPS ở biên chưa bảo vệ mọi đoạn mạng

Một nền tảng SaaS lưu hợp đồng nhiều tenant. Nhóm phát triển đã bật HTTPS giữa browser và API Gateway nên kết luận “tất cả dữ liệu được mã hóa khi truyền”. Sơ đồ thực tế:

```text
Browser ── HTTPS ──> API Gateway ── HTTP ──> Documents API
                                             │
                                             ├── HTTP ──> Search Service
                                             ├── TCP plaintext ──> Redis
                                             ├── DB protocol không TLS ──> DB
                                             └── Broker connection ──> Queue
                                                                        │
                                                                        ▼
                                                                  Export Worker
```

Browser thấy biểu tượng ổ khóa, nhưng API Gateway giải mã nội dung và gửi lại **HTTP plaintext** tới backend. Nếu một proxy, host, workload có quyền quan sát traffic hoặc cấu hình mạng bị thay đổi, nội dung hợp đồng và token có thể bị đọc hoặc can thiệp ở các hop chưa được bảo vệ.

Ngay cả khi tất cả các hop đều dùng TLS, một service có quyền giải mã và xử lý plaintext vẫn có thể cố ý hoặc vô tình gửi dữ liệu sang người nhận sai. **Mã hóa in transit là lớp bảo vệ kênh, không phải thay thế cho xác thực nghiệp vụ, phân quyền tài nguyên hay hạn chế dữ liệu được chia sẻ.**

> **Câu hỏi thiết kế:** Dữ liệu đi từ chủ thể A đến B qua những hop nào? Tại mỗi hop, **ai xác minh danh tính peer, ai có thể nhìn plaintext, và điều gì xảy ra nếu việc xác minh kênh không thành công?**

Đó là trọng tâm của bài **Mã hóa in transit** trong nhóm **Data protection**, gắn với thiết kế an toàn mặc định, phòng vệ chiều sâu, xác định trust boundaries và đánh giá kiến trúc trước triển khai.

## 2. Dữ liệu in transit là gì?

**Data in transit** là thông tin đang được truyền qua một kênh giao tiếp giữa các tiến trình, host, service, thiết bị hoặc vùng tin cậy. Không chỉ bao gồm HTTP từ browser mà còn có:

- Kết nối API qua HTTPS, gRPC, WebSocket hoặc HTTP/3.
- Kết nối từ application service tới database, cache hoặc message broker.
- Replication giữa database nodes hoặc giữa data centers.
- Dữ liệu qua VPN, private peering, cloud private endpoint, service mesh.
- Dữ liệu trao đổi với email/payment/OCR/analytics providers.
- Các luồng quản trị như CI/CD, remote access, backup transfer và health/metrics API.
- Token, cookie, session identifiers, webhook payloads, credentials và request metadata.

### 2.1. Mục tiêu an toàn cần tách riêng

| Thuộc tính | Điều cần bảo vệ | Ví dụ nguy cơ nếu thiếu |
| --- | --- | --- |
| **Confidentiality** | Người ngoài phạm vi không đọc được payload trên đoạn kênh | HTTP token hoặc hồ sơ bị quan sát |
| **Integrity** | Bên nhận phát hiện thông điệp bị thay đổi ngoài ý muốn | Số tiền, ID tài liệu hoặc header bị sửa trên đường |
| **Peer authentication** | Client biết đúng server, có thể xác thực client khi cần | Kết nối vào endpoint giả mạo |
| **Replay resistance** | Tránh dùng lại thông điệp/operation trái phép theo use case | Lặp một lệnh chuyển tiền hoặc tạo export |
| **Authorization** | Caller có quyền thực hiện action trên tài nguyên hay không | TLS hợp lệ nhưng user đọc sai tenant |
| **Availability** | Kênh có thể hoạt động trong điều kiện cần thiết | Chứng thư hết hạn, key rotation gây outage |

TLS hiện đại cung cấp **mã hóa, xác thực server theo PKI/cấu hình và bảo vệ toàn vẹn** cho một kết nối khi được dùng đúng. TLS có thể xác thực client qua mTLS, nhưng **không tự hiểu quyền đọc document hay duyệt giao dịch**.

TLS cũng không đảm bảo chống replay ở **tầng nghiệp vụ**: một client được xác thực vẫn có thể gửi lại cùng yêu cầu, hoặc một request bị retry ngoài dự kiến. Cần nonce, job ID, idempotency keys, trạng thái và kiểm quyền theo chức năng.

### 2.2. Không nhầm ba trạng thái dữ liệu

| Trạng thái | Ví dụ | Lớp bảo vệ đặc trưng |
| --- | --- | --- |
| **At rest** | Bảng DB, file object, backup | Mã hóa lưu trữ, quyền truy cập, retention |
| **In transit** | Request/response hoặc replication qua network | TLS/mTLS, peer validation, network controls |
| **In use** | Payload sau khi TLS được giải mã trong process | Isolation, least privilege, memory handling, kiểm input/output |

Một API Gateway có TLS không biến dữ liệu trong bộ nhớ gateway thành ciphertext. Một database mã hóa disk không có nghĩa truy vấn từ app đến DB đã dùng TLS.

### 2.3. Dữ liệu nhạy cảm thường xuất hiện ở nơi ít ngờ tới

Không chỉ body của request là nhạy cảm. Cookie, `Authorization` header, query string chứa token, đường dẫn tài nguyên, tài khoản, metadata tenant, thông điệp lỗi hoặc kết quả search cũng có thể bộc lộ thông tin.

Ngay cả khi HTTPS mã hóa nội dung ứng dụng, **địa chỉ IP, thời gian, kích thước và mẫu lưu lượng** vẫn có thể quan sát được tại một số điểm mạng. Tùy giao thức/cấu hình, DNS lookup và hostname/SNI có thể lộ metadata. Không hứa “TLS khiến mọi metadata đều bí mật”.

## 3. Threat model: ai có thể quan sát hoặc thay đổi đường truyền?

Một threat model hữu ích không chỉ giả định “attacker trên Wi-Fi công cộng”; cần xem **những thành phần thực sự nằm trên data path**.

### 3.1. Những khả năng cần xét

1. Đối thủ kiểm soát một đoạn mạng công cộng hoặc Wi-Fi không đáng tin.
2. Một host/proxy trong private subnet bị chiếm hoặc cấu hình ghi traffic quá rộng.
3. DNS, service discovery hoặc routing trả về endpoint không như dự kiến.
4. Một workload nội bộ bị RCE gửi request tới API khác và lợi dụng việc service **không xác thực peer**.
5. TLS termination xảy ra ở load balancer; hop tiếp theo là plaintext.
6. Một proxy hợp pháp có thể đọc plaintext và ghi full body/headers vào log.
7. Client bị cấu hình bỏ kiểm certificate, tạo cơ hội cho endpoint giả mạo.
8. Chứng thư/khóa bị lộ hoặc issuer cấp chứng thư sai identity.
9. Webhook, queue consumer hoặc SDK gửi credential tới host do caller chỉ định.
10. Một ứng dụng có TLS đúng nhưng vẫn có BOLA/BFLA, SSRF hoặc mass assignment.

### 3.2. Dòng tấn công ví dụ

```mermaid
flowchart TD
    Client["Client hợp lệ"]
    Edge["Gateway: TLS termination"]
    Service["Documents API"]
    DB[("Documents DB")]
    Attacker["Attacker ở node/proxy<br/>có khả năng quan sát"]

    Client -->|"HTTPS: được bảo vệ trên hop"| Edge
    Edge -->|"HTTP plaintext: rủi ro"| Service
    Service -->|"Kết nối chưa xác minh TLS"| DB
    Attacker -. "Đọc/sửa traffic nếu đạt quyền mạng phù hợp" .-> Service
```

Sơ đồ này thể hiện một **lỗ hổng thiết kế giả định**, không kết luận mọi mạng private đều dễ bị sniff hoặc mọi người trong VPC đều đọc được tất cả traffic. Khả năng thực tế phụ thuộc topology, isolation, IAM, hypervisor và control plane; điều cần tránh là **đặt tính bảo mật nội dung chỉ dựa vào giả định network private bất biến**.

### 3.3. Từ mục tiêu an toàn tới biện pháp

| Đối tượng cần bảo vệ | Rủi ro | Biện pháp |
| --- | --- | --- |
| Token đăng nhập qua browser | Lộ credential trên network | HTTPS được xác minh, Secure cookie, HSTS khi phù hợp |
| Request giữa Gateway và backend | Đọc/sửa sau TLS termination | TLS hoặc mTLS cho hop tương ứng; proxy trust policy |
| Client kết nối DB giả | Endpoint spoofing, đánh cắp DB credential | DB TLS, xác minh danh tính máy chủ và CA/hostname |
| Internal API | Workload giả mạo caller | mTLS hoặc access token đúng audience + AuthZ |
| Webhook nhận từ provider | Payload giả, replay | TLS và chữ ký/MAC webhook theo protocol, timestamp/idempotency |
| Broker/worker | Consumer đọc payload trái quyền | TLS, broker ACL, job grant, payload tối thiểu |
| Third-party service | Gửi dữ liệu đúng kênh nhưng sai recipient | TLS peer validation, destination allowlist, data minimization |

**Mã hóa và phân quyền phải kết hợp.** TLS hợp lệ với một provider không chứng minh provider đó cần nhận toàn bộ hồ sơ khách hàng.

## 4. TLS hoạt động ở mức nào?

**Transport Layer Security (TLS)** là giao thức bảo vệ một kênh giao tiếp trên mạng. Trong mô hình phổ biến, client và server thực hiện handshake, xác thực thông tin cần thiết và thiết lập khóa phiên; sau đó dữ liệu ứng dụng được bảo vệ bằng cơ chế mã hóa có kiểm tra tính toàn vẹn.

### 4.1. Mô hình handshake khái niệm

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server
    C->>S: ClientHello (phiên bản / khả năng / key share)
    S-->>C: ServerHello + chứng thư và bằng chứng handshake phù hợp
    Note over C,S: Hai bên thiết lập khóa phiên theo giao thức
    C->>C: Kiểm trust chain, SAN, validity, policy
    C->>S: Hoàn tất handshake được xác thực
    S-->>C: Dữ liệu ứng dụng được bảo vệ bằng TLS
    C->>S: Request đã mã hóa + kiểm toàn vẹn
```

Sơ đồ **lược giản**, không biểu diễn chính xác thứ tự mọi thông điệp hay mức độ mã hóa từng thông điệp của TLS 1.2 và TLS 1.3. Trong triển khai, hãy dùng **thư viện TLS được duy trì** thay vì tự xây handshake hoặc cipher protocol.

### 4.2. Xác thực server và chain chứng thư

Khi một client mở `https://api.example.invalid`, việc nhìn thấy chứng thư không đủ. Client thường cần kiểm:

- **Trust anchor:** chain tới root/trust anchor mà client đã chủ động tin cho use case.
- **Path validation:** chữ ký, các intermediate certificates và constraints phù hợp.
- **Validity window:** chứng thư nằm trong thời gian hiệu lực theo đồng hồ/policy.
- **Tên đích (SAN):** tên DNS hoặc IP mà client dự định kết nối khớp identity trong chứng thư theo profile xác minh.
- **Key usage/EKU và thuật toán:** chứng thư phù hợp server authentication và chính sách mật mã.
- **Trạng thái thu hồi khi áp dụng:** cơ chế CRL/OCSP hoặc kiểm soát thay thế theo nền tảng/rủi ro; hiểu hành vi khi không kiểm được.
- **Handshake proof:** peer thực sự chứng minh quyền sở hữu khóa private tương ứng theo giao thức.

Một chain do CA đáng tin ký **không đủ** nếu chứng thư là cho hostname khác. Không được bỏ kiểm SAN chỉ vì DNS hoặc IP “trông nội bộ”.

### 4.3. Chữ ký, mã hóa và integrity khác nhau

- **Chữ ký trên certificate/handshake** giúp xác minh thẩm quyền và gắn khóa công khai với peer identity.
- **Khóa phiên** bảo vệ nội dung truyền trên kết nối sau handshake.
- **Authenticated encryption/integrity** giúp phát hiện thay đổi ngoài ý muốn.
- **Ứng dụng** vẫn phải kiểm input, hành động, tenant, resource và trạng thái nghiệp vụ.

Không nhầm “certificate có public key” với “payload được mã hóa bằng public key của certificate cho từng request”. TLS dùng giao thức trao đổi khóa và bảo vệ record cụ thể; chi tiết tùy phiên bản/cipher suite.

### 4.4. Forward secrecy

Những cấu hình TLS hiện đại sử dụng trao đổi khóa tạm thời thích hợp có thể cung cấp **forward secrecy**: việc lộ private key dài hạn của server trong tương lai không tự động giải mã mọi phiên quá khứ đã được bảo vệ đúng bằng cơ chế đó.

Điều này **không bảo vệ** plaintext đã bị log, dữ liệu bị đọc tại endpoint hoặc khóa phiên bị trích xuất khi phiên đang chạy. Nó cũng không chứng minh mọi cài đặt TLS 1.2 cũ đều có forward secrecy; cấu hình handshake/cipher suite thực tế quan trọng.

## 5. TLS 1.3, TLS 1.2 và chính sách phiên bản

TLS 1.3 là lựa chọn hiện đại được ưu tiên khi client và server hỗ trợ. Một số hệ thống cần tương thích TLS 1.2 với các cipher suites và cài đặt được phê duyệt. Các phiên bản TLS lỗi thời không nên được giữ chỉ vì một client cũ chưa có kế hoạch nâng cấp.

| Chủ đề | TLS 1.3 | TLS 1.2 |
| --- | --- | --- |
| **Định hướng** | Thiết kế hiện đại, loại bỏ nhiều lựa chọn legacy không an toàn | Có thể bảo mật nếu cấu hình cẩn thận |
| **Cipher suites** | Tập lựa chọn hiện đại, AEAD | Nhiều lựa chọn legacy, cần policy chặt |
| **Key exchange** | Mô hình handshake hiện đại với (EC)DHE/PSK theo profile | Phụ thuộc cipher suites và cấu hình cụ thể |
| **Forward secrecy** | Thông thường có khi dùng trao đổi khóa tạm thời; lưu ý các mode PSK/resumption | Cần chọn trao đổi khóa có forward secrecy |
| **0-RTT early data** | Có thể hỗ trợ trong điều kiện phù hợp, có nguy cơ replay | Không phải cơ chế early data TLS 1.3 |
| **Vận hành** | Đánh giá phiên bản/cipher suites và compatibility | Cần cấm cipher/renegotiation yếu theo nền tảng |

**Không đặt “chỉ có TLS 1.3” làm quy tắc vô điều kiện** cho mọi hệ thống; cần xem client thực tế, chính sách tổ chức và yêu cầu tương thích. Nhưng không bật lại TLS cũ/cipher yếu một cách âm thầm để xử lý outage. Quyết định fallback phải rõ, có owner, thời hạn và test.

### 5.1. Downgrade và fallback

Nếu client thử TLS rồi thất bại, tự chuyển sang HTTP/plaintext là **fail-open**. Một hệ thống có thể cho TLS 1.2 và 1.3 theo policy, nhưng không nên chuyển sang kết nối không mã hóa hoặc bỏ xác minh certificate vì “đích nằm trong VPC”.

### 5.2. TLS 1.3 0-RTT và replay

Một số triển khai TLS 1.3 hỗ trợ **early data (0-RTT)** cho phiên được nối lại. Early data có thể bị replay theo threat model của giao thức; **không dùng cho mutation không idempotent** nếu chưa có cơ chế phòng replay ở tầng ứng dụng và cấu hình xử lý phù hợp.

Ví dụ, `POST /refunds/approve`, `POST /users/grant-role` hoặc tạo payment không được an toàn chỉ vì request đã đi trong TLS 1.3. Cần chính sách tắt/từ chối early data cho các operation nhạy cảm hoặc bảo vệ replay ở tầng ứng dụng.

### 5.3. Session resumption, cache và khóa

TLS session resumption giúp giảm chi phí handshake nhưng cần cấu hình vận hành tương ứng: khóa/ticket lifetime, rotation, môi trường được phép và sự cố thu hồi. Không truyền session tickets/PSK sang logs hay cấu hình chung không cần thiết; đừng coi resumed session là quyền nghiệp vụ kéo dài mãi.

## 6. HTTPS trong browser và ứng dụng web

**HTTPS = HTTP được truyền trên TLS**, với tên miền/identity được xác minh theo cơ chế phù hợp. Đối với ứng dụng có tài khoản, token hoặc dữ liệu cá nhân, nên phục vụ API và các tài nguyên nhạy cảm qua HTTPS.

### 6.1. Chuyển HTTP sang HTTPS: chú ý request đầu tiên

Một route HTTP trả `301/308` để chuyển sang HTTPS có thể cải thiện trải nghiệm, nhưng **request HTTP ban đầu** có thể bị quan sát hoặc thay đổi trước redirect. Không đặt credential/dữ liệu nhạy cảm vào request HTTP rồi cho rằng redirect bảo vệ retroactively.

Với web site phù hợp, **HTTP Strict Transport Security (HSTS)** giúp trình duyệt đã biết chính sách chỉ dùng HTTPS trong khoảng thời gian được khai báo. Chính sách preload có yêu cầu và hậu quả vận hành riêng, **không bật `includeSubDomains` hoặc preload** nếu chưa kiểm tra tất cả subdomains và khả năng duy trì TLS.

### 6.2. Mixed content

Một trang chính HTTPS nhưng tải script, iframe hoặc tài nguyên nhạy cảm qua HTTP có thể tạo đường tấn công. Trình duyệt hiện đại xử lý mixed content theo các quy tắc bảo vệ, nhưng ứng dụng vẫn nên **loại các URL HTTP không cần thiết** và kiểm deployment assets/API endpoints.

Không dùng “trình duyệt tự chặn” làm phương án triển khai cho các dependency quan trọng. Một môi trường webview/mobile client hoặc hệ thống proxy khác có thể có hành vi khác.

### 6.3. Cookie, token và đường truyền

- Cookie phiên cần `Secure` khi chỉ được gửi qua HTTPS; `HttpOnly` và `SameSite` có vai trò khác trong mô hình đe dọa.
- Hạn chế bearer token trong query string vì URL có thể xuất hiện ở log, analytics, referrer hoặc browser history.
- Không gửi OAuth refresh token, session secret hoặc service credential sang origin ngoài hợp đồng.
- Xác minh redirect targets để không làm rò credential tới host ngoài.
- Đánh giá CSP, CSRF, XSS và output encoding độc lập: **TLS không chữa lỗi ứng dụng**.

### 6.4. CORS không thay mã hóa hoặc authorization

CORS là cơ chế browser điều khiển một số truy cập tài nguyên cross-origin bằng JavaScript; nó không xác minh quyền nghiệp vụ của caller không phải browser. Một API có TLS và CORS “đúng” vẫn cần AuthN/AuthZ, quota và kiểm dữ liệu.

### 6.5. HTTP/2 và HTTP/3

HTTP/2 thường chạy trên TLS trong browser; HTTP/3 dùng QUIC, tích hợp bảo vệ mật mã dựa trên TLS 1.3 ở lớp QUIC theo giao thức. Với mọi transport, cần:

- Xác minh đúng server identity và destination.
- Kiểm các hops sau proxy/edge.
- Quản lý certificate/keys và HTTP request security.
- Không nhầm “đã dùng HTTP/3” với “mọi dữ liệu tới database đều được mã hóa”.

## 7. TLS termination, re-encryption và trust boundaries

Một thiết kế nói “HTTPS từ Internet đến hệ thống” phải làm rõ **TLS kết thúc ở đâu**. Các thiết bị và thành phần như CDN, API Gateway, load balancer, ingress controller và service mesh proxy có thể chấm dứt TLS để route, kiểm policy, cache hoặc ghi telemetry.

### 7.1. Ba mô hình kết nối

```mermaid
flowchart TD
    subgraph M1["Mô hình A: Edge TLS, backend plaintext"]
      A1["Client"] -->|"HTTPS"| A2["Load balancer"]
      A2 -->|"HTTP"| A3["Backend"]
    end
    subgraph M2["Mô hình B: TLS trên từng hop"]
      B1["Client"] -->|"HTTPS"| B2["Gateway"]
      B2 -->|"TLS hoặc mTLS mới"| B3["Backend"]
      B3 -->|"TLS được xác minh"| B4["Database"]
    end
    subgraph M3["Mô hình C: TLS passthrough"]
      C1["Client"] -->|"TLS connection"| C2["TCP proxy"]
      C2 -->|"Chuyển tiếp byte TLS"| C3["Backend TLS endpoint"]
    end
```

| Mô hình | Ưu điểm | Rủi ro/tradeoff |
| --- | --- | --- |
| **TLS ở edge, plaintext backend** | Đơn giản, proxy có thể đọc HTTP | Hop plaintext phải được threat model và chấp nhận rõ; không gọi “TLS end-to-end” |
| **TLS trên từng hop** | Mỗi đoạn network có bảo vệ kênh theo policy | Gateway/backend vẫn thấy plaintext; cần quản lý nhiều identity/certificates |
| **TLS passthrough** | Proxy không nhất thiết giải mã payload ứng dụng | Hạn chế inspection/routing layer 7 và khả năng tập trung policy |
| **Application-layer end-to-end encryption** | Có thể giữ bí mật nội dung với một tập recipients hẹp hơn trung gian | Key ownership, search, recovery, audit, DLP và workflow phức tạp hơn |

Không có một cấu hình duy nhất tối ưu cho mọi ứng dụng. Quyết định phải dựa trên **vị trí plaintext được phép xuất hiện, nơi thực thi quyền, dữ liệu cần bảo vệ và năng lực vận hành**.

### 7.2. Re-encryption không có nghĩa một phiên TLS kéo dài từ đầu đến cuối

Trong mô hình:

```text
Browser --[TLS session 1]--> Gateway
Gateway --[TLS session 2]--> Documents API
Documents API --[TLS session 3]--> DB
```

Gateway được phép nhìn plaintext giữa session 1 và session 2; Documents API thấy dữ liệu giữa session 2 và 3. Mỗi hop cần xác thực endpoint riêng. Cách gọi chính xác là **TLS trên từng hop**, không phải mã hóa đầu-cuối đến database theo nghĩa chỉ browser và DB đọc được dữ liệu.

### 7.3. Những câu hỏi tại điểm termination

1. Thành phần nào sở hữu private key và certificates?
2. Chứng thư được nạp từ Secret Manager/KMS hoặc cấu hình nào? Ai có quyền đọc?
3. Nơi termination có thể nhìn body, cookie, token, số tài khoản hay thông tin tenant không?
4. Proxy có được cấu hình lưu request/response body, headers hoặc URL token không?
5. Hop tiếp theo có TLS/mTLS và **server identity validation** không?
6. Backend nhận danh tính caller đã xác minh qua cơ chế nào? Có tin raw `X-User-Id` không?
7. Có route đi vòng qua proxy đã được bảo vệ không?
8. Khi proxy hoặc cert renewal lỗi, hệ thống fail-closed hay chuyển sang HTTP không xác thực?

### 7.4. Forwarded identity không phải tự động đáng tin

Khi Gateway đã xác thực user, nó có thể gắn metadata để backend sử dụng. Nhưng nếu backend cũng chấp nhận kết nối trực tiếp và tin header `X-User-Id`/`X-Tenant-Id` từ bất kỳ caller nội bộ, kẻ tấn công có thể giả danh.

Thiết kế cần strip/overwrite identity headers từ client, xác thực Gateway hoặc sử dụng context có tính toàn vẹn được bảo vệ; backend vẫn kiểm **action, tenant và resource**. TLS chỉ bảo vệ **đường gửi header**, không làm nội dung header tự trở thành sự thật.

## 8. mTLS: xác thực cả hai phía trong service-to-service

**Mutual TLS (mTLS)** bổ sung xác thực client certificate bên cạnh xác thực server. Nó thường có ích khi giao tiếp workload-to-workload cần nhận biết danh tính service, đặc biệt giữa các vùng tin cậy và ở hạ tầng tự động cấp chứng thư.

### 8.1. Thông điệp mà mTLS có thể chứng minh

```text
Data API nhận một kết nối từ "preview-worker-prod"
  → TLS policy đã xác minh chứng thư client và identity tương ứng.

Điều có thể kết luận: peer chứng minh danh tính workload được policy tin.
Điều KHÔNG tự kết luận:
  - Actor cuối có quyền export tài liệu?
  - Worker được đọc tenant nào?
  - Job chưa hết hạn/hủy?
  - Phép đọc có đúng loại dữ liệu được phép?
```

Nếu một root CA nội bộ cấp chứng thư cho nhiều workload, Data API không thể chỉ kiểm “được CA ký” rồi cấp toàn bộ quyền admin. Nó phải ràng buộc **SAN/workload identity, trust domain, môi trường, audience, operation và resource grant**.

### 8.2. Server certificate và client certificate có mục đích khác nhau

| Chứng thư | Bên xác minh | Mục đích |
| --- | --- | --- |
| Server certificate | Client hoặc proxy client | Tin đang kết nối đúng server/trust domain |
| Client certificate | Server hoặc mTLS terminator | Xác thực client peer/workload |
| CA/intermediate certificate | TLS verifier trong certificate path | Xây chuỗi tin cậy, với constraints/usage tương ứng |

Không để một chứng thư của service A được dùng như chứng thư của service B khi policy yêu cầu identity riêng; không tái sử dụng một private key cho mọi workload chỉ vì dễ quản lý.

### 8.3. Identity mapping và ủy nhiệm

Giả sử `export-worker-prod` gọi Data API. Data API nên:

1. Xác minh peer là workload được phép gọi service.
2. Xác minh **job grant** do issuer tin cậy cấp, có `sub` hoặc holder binding đúng workload.
3. Xác minh grant dành cho Data API, không phải Admin API.
4. Kiểm action, tenant, resource, expiry và trạng thái job.
5. Thực hiện query/operation có scope, không dùng `SELECT *` cho mọi tenant.
6. Audit actor khởi tạo, workload thực thi và kết quả, không log raw token.

Một kết nối mTLS an toàn vẫn có thể bị dùng cho mục đích trái phép bởi workload đã được xác thực. **Peer authentication và function/resource authorization không thay thế nhau.**

### 8.4. Service mesh là công cụ, không phải bằng chứng tự động

Mesh có thể tự quản lý mTLS và cấp/chuyển chứng thư. Cần kiểm:

- Mesh đang yêu cầu mTLS strict hay chấp nhận plaintext fallback?
- Traffic nào thật sự qua sidecar/proxy? Có đường bypass?
- Workload identity được gắn với namespace/service account như thế nào?
- Authorization policy có giới hạn **caller, destination và hành động**?
- Ai có thể sửa mesh trust policy hoặc giả identity?
- Tại proxy nào request được giải mã và có được ghi log raw payload?

Nếu mesh bật mTLS toàn cluster nhưng mọi workload được gọi `/admin/*`, vẫn còn lỗi authorization dù transport đã được mã hóa.

## 9. Kết nối database cần bảo vệ riêng

Một ứng dụng dùng HTTPS ở frontend vẫn có thể kết nối đến database bằng giao thức không TLS. Đặc biệt với data platform chứa nhiều tenant, cần đánh giá **driver/client configuration**, chính sách server và đường qua proxy/connection pooler.

### 9.1. Sơ đồ

```text
Client --HTTPS--> API --TLS--> DB Proxy --TLS--> DB
                          |                  |
                     TLS termination     DB permissions
```

Nếu DB proxy kết thúc TLS rồi mở kết nối plaintext đến DB, đừng xem hop thứ hai mặc nhiên an toàn. Nếu DB hỗ trợ TLS nhưng ứng dụng **không xác minh CA/hostname**, một endpoint giả mạo có thể được chấp nhận tùy topology.

### 9.2. Các cấu hình cần đánh giá

| Nội dung | Câu hỏi |
| --- | --- |
| Driver hỗ trợ TLS? | Kết nối thật có mã hóa, hay chỉ server có khả năng TLS? |
| TLS server enforcement? | Server có từ chối client không TLS đối với use case yêu cầu? |
| Certificate validation? | Client có xác minh CA/trust anchor và hostname theo driver? |
| Connection string | Có chế độ `prefer`/fallback khiến plaintext được chấp nhận không? |
| Proxy/pooler | Mỗi hop có TLS và identity validation phù hợp? |
| DB credentials | Mật khẩu/token có bị gửi trước khi thiết lập kênh bảo vệ không? |
| Role/tenant scope | DB account có quyền rộng bất kể kết nối TLS hợp lệ? |
| Rotation | Khi DB certificate/CA đổi, client có cập nhật trust store không? |

### 9.3. Ví dụ PostgreSQL client policy

Với PostgreSQL/libpq, chế độ `sslmode=verify-full` có ý nghĩa xác minh chứng thư và tên server theo cơ chế của client. Ví dụ khái niệm:

```text
host=db.prod.example.invalid
port=5432
dbname=documents
user=documents_app
sslmode=verify-full
sslrootcert=/etc/trust/approved-db-ca.pem
```

Đường dẫn và CA phải đến từ cấu hình được quản trị; không đặt mật khẩu vào connection string rồi log ra ngoài. Đây là **ví dụ libpq**; mỗi driver, proxy và cloud provider có cách thiết lập khác, cần kiểm tra tài liệu của sản phẩm thực dùng.

Các chế độ như `require` không nhất thiết đồng nghĩa **xác minh hostname đầy đủ** trong mọi driver. Đừng suy từ từ khóa “SSL enabled” rằng mọi thuộc tính của kênh đã đạt.

### 9.4. Mã hóa đường truyền không thay DB role/RLS

Nếu một worker có DB superuser credential, TLS chỉ bảo vệ cách nó gửi truy vấn; nó không ngăn worker đọc mọi bảng. Nên dùng identity/role hẹp, data owner API và per-tenant/resource constraints.

### 9.5. Replication và backup transfer

Replication stream, bulk restore, export/import và backup transfer cũng chứa dữ liệu nhạy cảm, có thể dùng credential hoặc kênh riêng. Đừng chỉ mã hóa **application query traffic** mà bỏ qua đường quản trị/DR.

Những đường này có thể sử dụng TLS/VPN/IPsec hoặc cơ chế bảo vệ khác phù hợp; nhưng cần xác minh peer, key lifecycle, access policy và quyền khôi phục độc lập.

## 10. Message broker, cache và stream processors

Message broker nằm trong private subnet vẫn là một network service. Producer và consumer có thể gửi event chứa PII, IDs, secret references hoặc job grants; nếu kết nối plaintext hoặc ACL rộng, thông điệp có thể bị đọc/sửa/giả mạo.

### 10.1. Bảo vệ ba lớp

1. **Transport:** TLS tới broker/service endpoint; certificate validation và khi cần mTLS.
2. **Identity và broker ACL:** principal/workload nào được publish/subscribe topic/queue nào?
3. **Application data/authz:** schema và payload tối thiểu; consumer kiểm job/action/tenant và chống replay/idempotency.

| Tình huống | TLS giúp gì | TLS chưa giải quyết |
| --- | --- | --- |
| Producer nối broker | Mã hóa và xác minh broker, có thể client auth | Producer có được publish topic này? |
| Consumer nhận event | Bảo vệ hop broker–consumer | Event có thật là job còn hiệu lực? |
| DLQ lưu message | Bảo vệ lúc gửi vào/đọc ra | Dữ liệu lưu at rest, retention, ai có quyền đọc DLQ |
| Broker replication | Bảo vệ traffic giữa broker nodes theo cấu hình | Quyền của admin và replication storage |
| Redis cache qua TLS | Bảo vệ kênh client–cache | Cache keys/values và ACL/tenant isolation |

### 10.2. Ví dụ event ít dữ liệu

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-302",
  "jobId": "job-903"
}
```

Không gửi nguyên private key, session token hoặc hồ sơ đầy đủ vào queue chỉ vì “đã mã hóa TLS”. Broker, consumer, DLQ, log và backup vẫn có thể giữ bản sao sau khi hop TLS được giải mã.

### 10.3. TLS có thể được terminate ở broker/proxy

Đối với broker cluster, cần kiểm cả producer→broker, broker→broker, broker→consumer và connector→sink; mỗi hop có thể dùng cơ chế xác thực khác. Một TLS listener tồn tại **không chứng minh mọi client đang sử dụng nó** nếu listener plaintext vẫn được bật.

### 10.4. Cache không tự đúng quyền

Redis có TLS và private endpoint nhưng key `document:<id>` không phân tách người dùng/tenant vẫn có thể trả nhầm dữ liệu. Đây là lỗi policy/cache scope, không phải lỗi confidentiality của network.

## 11. Cloud, private endpoints và VPN

PrivateLink/private endpoint, VPC peering, VPN hoặc dedicated connectivity có thể giúp giới hạn route và giảm exposure. Tuy vậy **private IP không phải bằng chứng mã hóa**, và kết nối qua private route **không tự xác minh quyền của resource server**.

### 11.1. Ba lớp cần xác nhận

| Lớp | Kiểm tra |
| --- | --- |
| **Network path** | Nguồn/destination/route/port được phép |
| **Transport** | TLS hoặc giao thức bảo vệ được phê duyệt, kiểm identity peer |
| **Resource policy** | Principal có quyền gọi operation trên object/tenant/key nào |

Một workload kết nối được đến object storage qua private endpoint **không tự có quyền đọc mọi object**. Ngược lại, một IAM role có `GetObject` rộng vẫn nguy hiểm dù chỉ đi qua HTTPS private path.

### 11.2. Không coi VPN là một trust boundary đủ mạnh

Người dùng kết nối VPN có thể được cấp network reachability, nhưng endpoint có thể bị nhiễm mã độc hoặc account bị chiếm. API vẫn cần session/workload identity và authorization; đường truyền trên mỗi hop cần được đánh giá đúng.

### 11.3. Hybrid/cloud-to-cloud

Một luồng đi qua cloud load balancer, private peering, service gateway và provider endpoint có thể có nhiều nơi termination, route và credential. Lập sơ đồ đầy đủ **source → middleboxes → destination**; không coi nhãn “cloud backbone” như bảo đảm mọi hop đã mã hóa bằng TLS theo yêu cầu của ứng dụng.

### 11.4. Egress là chiều ngược lại của bảo vệ

Worker có HTTPS egress đến mọi host vẫn có thể làm lộ dữ liệu cho một host trái phép. Mã hóa TLS với **attacker-controlled server** chỉ giúp kẻ tấn công nhận dữ liệu qua một kênh được bảo vệ.

Do đó cần destination allowlist, policy egress, SSRF controls, request/payload limits, signed grant và audit. **TLS xác minh đang nói chuyện với host đã được chọn; nó không tự xác định host đó được phép nhận dữ liệu.**

## 12. TLS khác mã hóa end-to-end ở tầng ứng dụng

### 12.1. Encryption theo từng hop

```text
Sender --TLS--> Gateway --TLS--> Service --TLS--> Storage API
            plaintext      plaintext     plaintext
            at Gateway     at Service    at storage endpoint
```

Trong mô hình này, các thành phần trung gian được phép giải mã để áp dụng nghiệp vụ. Phù hợp với nhiều hệ thống server-side, miễn quyền, logs và dữ liệu ở những nơi thấy plaintext được bảo vệ.

### 12.2. End-to-end encryption theo nghĩa hẹp hơn

Nếu yêu cầu là **chỉ người gửi và người nhận cuối cùng có thể giải mã nội dung**, ứng dụng phải thiết kế encryption ở tầng nội dung cùng key ownership và distribution phù hợp. Khi đó Gateway/server có thể chỉ nhìn ciphertext của nội dung, nhưng metadata và một số thao tác vẫn có thể lộ.

Đừng gọi “end-to-end encrypted” chỉ vì:

- Browser→Gateway có HTTPS.
- Gateway→Backend được re-encrypt.
- DB bật encryption at rest.
- Một service trung gian vẫn nhận plaintext và có khóa giải mã.

### 12.3. Phải xác định ai được giải mã

| Kiến trúc | Ai có thể xem nội dung? | Đánh đổi |
| --- | --- | --- |
| HTTPS + server-side processing | Service/server được phép xử lý plaintext | Dễ search/analytics, cần isolation và AuthZ chặt |
| TLS hop-by-hop + encrypted storage | Proxy/service theo từng hop, người có decrypt permission | Bảo vệ đường truyền và storage khác nhau |
| Client-side content encryption | Những bên có content keys (theo giao thức) | Khó search, recovery, moderation và workflow server-side |

Một quyết định dùng E2EE có thể ảnh hưởng nhu cầu lưu trữ/khôi phục, chia sẻ nhóm, tìm kiếm, tuân thủ dữ liệu và ứng cứu. Không nên thêm thuật ngữ E2EE vào tài liệu marketing hoặc ADR khi kiến trúc chưa có key management chứng minh thuộc tính đó.

## 13. Ví dụ TypeScript/Node.js: HTTPS client xác minh server

Mẫu dưới minh họa một backend gọi một service HTTPS nội bộ và chủ động tin **CA được duyệt**. Nó không tự quyết định caller được phép đọc tài liệu nào; authorization cần được kiểm ở service nhận.

### 13.1. HTTPS client không tắt certificate verification

```ts
import https from "node:https";
import { readFileSync } from "node:fs";

const approvedCa = readFileSync("/etc/trust/documents-ca.pem");

const clientAgent = new https.Agent({
  ca: approvedCa,
  minVersion: "TLSv1.2",
  rejectUnauthorized: true
});

async function fetchDocumentSummary(
  verifiedDocumentId: string,
  accessToken: string
): Promise<string> {
  // URL đích đến từ cấu hình đáng tin, không do request body chỉ định.
  const url = new URL(
    "/internal/documents/" +
      encodeURIComponent(verifiedDocumentId) +
      "/summary",
    "https://documents.prod.example.invalid"
  );

  return new Promise((resolve, reject) => {
    const req = https.request(
      url,
      {
        method: "GET",
        agent: clientAgent,
        headers: {
          Authorization: "Bearer " + accessToken,
          Accept: "application/json"
        },
        timeout: 5000
      },
      (res) => {
        if (res.statusCode !== 200) {
          res.resume();
          reject(new Error("Upstream request rejected"));
          return;
        }

        const chunks: Buffer[] = [];
        let length = 0;
        const MAX_BYTES = 1024 * 1024;

        res.on("data", (chunk: Buffer) => {
          length += chunk.length;
          if (length > MAX_BYTES) {
            req.destroy(new Error("Response too large"));
            return;
          }
          chunks.push(chunk);
        });
        res.on("end", () =>
          resolve(Buffer.concat(chunks).toString("utf8"))
        );
        res.on("error", reject);
      }
    );

    req.on("timeout", () => req.destroy(new Error("Timeout")));
    req.on("error", reject);
    req.end();
  });
}
```

**Giải thích và giới hạn:**

- Hostname được giữ trong URL cấu hình; Node TLS client thực hiện xác minh server theo cơ chế chuẩn khi verification được bật. Cần bảo đảm cấu hình runtime/agent không override hành vi này.
- `ca` chứa public CA certificate được tin cho use case, **không phải private key**. File và cơ chế cập nhật CA phải được quản trị.
- `minVersion: "TLSv1.2"` là **ngưỡng tương thích minh họa**; có thể yêu cầu TLS 1.3 nếu môi trường hỗ trợ và policy quy định. Không bật lại TLS yếu để “sửa” lỗi.
- Không đưa `accessToken` vào log, URL query hoặc error message. Token phải đúng audience/scope, được cấp cho caller và service nhận phải kiểm nó.
- Hàm trả JSON dạng string để tập trung vào TLS; production cần parse schema, giới hạn response, retry, status, redirects và data validation theo hợp đồng.
- Ví dụ không tự động follow redirect. Nếu thêm redirect, phải kiểm mọi đích và **không chuyển Authorization header sang origin khác**.

### 13.2. Phản ví dụ: tắt xác minh TLS

```ts
// KHÔNG SỬ DỤNG: giảm bảo vệ kênh.
const unsafeAgent = new https.Agent({
  rejectUnauthorized: false
});
```

Tương tự, không đặt `NODE_TLS_REJECT_UNAUTHORIZED=0` cho process, không dùng HTTP fallback và không ghi “SSL error ignored” trong production. Phải sửa chain/hostname/clock/trust store ở **nguyên nhân**.

### 13.3. Trust store tùy ý cũng nguy hiểm

Nếu caller có thể gửi `caUrl` hoặc `certificatePem` rồi server tự tin chúng cho kết nối hiện tại, attacker có thể đưa CA do mình sở hữu vào trust store và cung cấp endpoint giả mạo. Tập CA/issuer phải đến từ **cấu hình đã được phê duyệt**, có quy trình review và rotation.

## 14. Ví dụ mTLS Node.js: xác thực client workload

Một service server có thể yêu cầu client certificate cho các endpoint giữa workloads. Ví dụ sau tập trung vào **kênh mTLS**; phần phân quyền action/resource cần bổ sung.

```ts
import https from "node:https";
import { readFileSync } from "node:fs";

const server = https.createServer(
  {
    key: readFileSync("/run/tls/server.key"),
    cert: readFileSync("/run/tls/server.crt"),
    ca: readFileSync("/run/tls/approved-client-ca.pem"),
    requestCert: true,
    rejectUnauthorized: true,
    minVersion: "TLSv1.2"
  },
  async (req, res) => {
    const tlsSocket = req.socket as import("node:tls").TLSSocket;
    if (!tlsSocket.authorized) {
      res.writeHead(403).end();
      return;
    }

    // mTLS chứng minh client có certificate được trust policy chấp nhận;
    // cần trích và kiểm workload identity (SAN, trust domain) an toàn.
    // Không coi việc có cert hợp lệ là quyền được gọi mọi API.
    res.writeHead(501, { "Content-Type": "text/plain" });
    res.end("Add verified workload authorization policy");
  }
);

server.listen(8443);
```

**Cảnh báo quan trọng:**

- Ví dụ cố ý trả `501`; **không phải endpoint nghiệp vụ đầy đủ**. Trước khi xử lý request thực, cần xác minh **client identity cụ thể**, ánh xạ sang allowed operations và resource grants.
- `req.socket.authorized` hoặc kiểm chữ ký chứng thư **không tự cấp role**. Chỉ nhận workoad được policy cho phép, không tất cả client certificates dưới CA chung.
- Private key của server phải được bảo vệ khi mount/đọc; không để worker khác hoặc log/debug truy cập.
- Khi TLS được terminate ở proxy, application có thể **không** nhận TLS socket của client. Lúc đó phải xác minh mTLS ở proxy và truyền identity context đến backend bằng kênh đã bảo vệ, chống spoofing.
- Với server production, cần cấu hình error handling, graceful shutdown, health checks, key rotation và các middleware/limits tương ứng.

### 14.1. Một API mTLS còn phải kiểm use case

Giả sử `preview-worker-prod` gọi `GET /internal/documents/doc-91`. Cho dù peer certificate hợp lệ, service vẫn phải kiểm:

```text
peer workload identity == preview-worker-prod
AND operation == document.read-for-preview
AND job grant issuer + audience + subject hợp lệ
AND tenantId/documentId đúng grant
AND grant chưa hết hạn, chưa bị thu hồi
AND trạng thái tài liệu cho phép preview
```

Đây là sự kết hợp giữa **secure communication** và **complete mediation**: kênh bảo vệ dữ liệu khi truyền; dịch vụ sở hữu dữ liệu bảo vệ hành động.

## 15. Ví dụ NGINX: HTTPS ở edge và TLS tới upstream

Một reverse proxy có thể **terminate TLS từ client** và tạo kết nối TLS khác đến backend. Ví dụ NGINX khái niệm dưới yêu cầu proxy kiểm chứng chứng thư upstream bằng CA đã duyệt.

```nginx
upstream documents_backend {
    server documents.prod.example.invalid:8443;
}

server {
    listen 443 ssl;
    server_name api.example.invalid;

    ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /documents/ {
        proxy_pass https://documents_backend;

        # Đặt Host được kỳ vọng ở backend; không lấy tên từ client
        # để quyết định chứng thư upstream.
        proxy_set_header Host documents.prod.example.invalid;

        # Xác minh peer certificate và hostname upstream.
        proxy_ssl_server_name on;
        proxy_ssl_name documents.prod.example.invalid;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
        proxy_ssl_verify_depth 3;

        # Gateway vẫn phải strip/ghi đè identity headers do client gửi,
        # xác minh user và thực thi các policy tương ứng.
        proxy_set_header X-Verified-User "";
    }
}
```

**Đọc kỹ giới hạn trước khi dùng:**

- `ssl_protocols` nêu mức tương thích minh họa; bản NGINX/OpenSSL và chính sách hiện hành quyết định chính xác hỗ trợ TLS 1.2/1.3 và cipher suites.
- `proxy_ssl_verify on` và `proxy_ssl_name` là những cấu hình quan trọng để **không chỉ mã hóa mà còn xác minh endpoint**. Nếu bỏ chúng, kết nối HTTPS đến backend có thể thiếu xác minh danh tính như dự kiến.
- `proxy_ssl_trusted_certificate` là file CA được duyệt; phải quản trị rotation và quyền sửa.
- Mẫu chưa mô tả client AuthN/AuthZ đầy đủ, rate limit, timeout, body size, error handling hay headers forwarded. **Không coi nó là cấu hình production hoàn chỉnh.**
- Thiết lập `X-Verified-User` rỗng chỉ minh họa việc không tin header tự khai; trong hệ thống thật, identity propagation phải dùng cơ chế đã xác thực, đồng nhất với authn middleware và những route khác.
- `proxy_pass` tạo TLS từ proxy tới upstream; **không dùng cùng một TLS session** với browser.

### 15.1. Không lầm Ingress TLS với backend TLS

Một Kubernetes Ingress có cấu hình `tls` thường chủ yếu định nghĩa TLS ở ingress endpoint. Nó **không tự chứng minh** ingress controller đã dùng HTTPS/mTLS tới service backend; phương thức backend phụ thuộc controller và cấu hình thêm.

```yaml
# Minh họa một Ingress có TLS ở đầu vào; backend encryption cần
# cấu hình riêng theo controller/Gateway API và phải được test.
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: documents-public
  namespace: documents
spec:
  tls:
    - hosts:
        - api.example.invalid
      secretName: api-edge-tls
  rules:
    - host: api.example.invalid
      http:
        paths:
          - path: /documents
            pathType: Prefix
            backend:
              service:
                name: documents-api
                port:
                  number: 8443
```

**Port 8443 không tự nói Ingress phải dùng HTTPS tới backend.** Để xác định backend traffic, cần đọc cấu hình của **controller thực tế**, kiểm đúng tính năng TLS/mTLS và xác minh kết nối trong môi trường test. Không tự gắn annotation của một controller sang controller khác mà giả định cùng semantics.

### 15.2. NetworkPolicy và TLS làm hai việc khác nhau

Kubernetes NetworkPolicy có thể giới hạn pod nào kết nối được tới port nào, nhưng không tự xác minh hostname/certificate hoặc bắt buộc TLS cho một HTTP request. Kết hợp network policy với TLS/mTLS và AuthZ thay vì chọn một lớp để thay các lớp còn lại.

## 16. Chứng thư, private keys và trust stores là tài sản bảo mật

Một kết nối TLS an toàn phụ thuộc vào **việc cấp và quản lý danh tính**. Chứng thư hợp lệ nhưng bị cấp cho workload sai hoặc private key bị lấy trộm vẫn tạo rủi ro.

### 16.1. Vòng đời chứng thư

```mermaid
flowchart LR
    ID["Định danh endpoint<br/>owner + SAN"]
    ISSUE["Cấp chứng thư<br/>issuer/CA policy"]
    DEPLOY["Phân phối cert/key<br/>quyền tối thiểu"]
    VERIFY["Client verify chain<br/>SAN + purpose"]
    RENEW["Renew / rotate<br/>theo kế hoạch"]
    REVOKE["Revoke / remove trust<br/>khi cần"]
    AUDIT["Audit và đối chiếu<br/>actual state"]

    ID --> ISSUE
    ISSUE --> DEPLOY
    DEPLOY --> VERIFY
    VERIFY --> RENEW
    RENEW --> VERIFY
    VERIFY --> REVOKE
    ISSUE -.-> AUDIT
    REVOKE -.-> AUDIT
```

### 16.2. Các điều kiện khi cấp chứng thư

- Ai được yêu cầu cert cho `admin.prod.example.invalid`?
- Có kiểm tra quyền sở hữu tên, workload service account hoặc trust domain?
- Cert chứa những SAN, EKU và validity nào?
- CA/intermediate nào có thẩm quyền ký, với constraints ra sao?
- Ai có thể lấy private key hoặc yêu cầu CA phát hành thay service khác?
- Quy trình xác minh thực tế ở **client** có kiểm đúng hostname/trust policy không?

Nếu một workload staging có thể tự xin cert dưới identity production, mTLS sẽ xác thực **một danh tính bị cấp sai**, và role mapping không cứu được giả định ban đầu. Cần bảo vệ certificate issuance/attestation và trust anchor.

### 16.3. Private key không được phân phối như config chung

Không commit private key lên Git, nhúng vào container image, gửi qua queue, log/debug hoặc đặt trong shared directory rộng. Dùng secret delivery/PKI automation được quản lý; giới hạn quyền đọc file/secret và process có thể access.

Khi công nghệ hỗ trợ key trong HSM/KMS hoặc phần cứng bảo vệ riêng, cần xác minh **loại key và operation có thực sự không xuất được hay không**. Không tự gán tính chất non-exportable chỉ vì secret ở “cloud KMS”.

### 16.4. Rotation và revocation không giống nhau

- **Renewal/rotation:** cấp cert/key mới và chuyển service sang dùng theo kế hoạch; có thể cần thời gian overlap được phê duyệt.
- **Revocation:** chứng thư/credential không còn được chấp nhận khi verifier áp dụng đúng cơ chế hoặc trust policy tương ứng.
- **Trust anchor removal:** loại bỏ CA/issuer hoặc điều kiện trust khỏi bên nhận; có phạm vi ảnh hưởng lớn.

Không khẳng định “cert đã bị thu hồi” là mọi client lập tức từ chối. Nhiều hệ thống có hành vi CRL/OCSP khác nhau, hoặc dùng cert ngắn hạn, trust rotation hay cơ chế control plane. **Độ trễ thu hồi và hành vi khi nguồn revocation unavailable phải được kiểm chứng**.

### 16.5. Clock, expiry và certificate automation

Hệ thống cần theo dõi cert expiration, clock synchronization, issuer availability, CA bundle deployment và rollout. Một cert hết hạn có thể gây outage lớn, khiến đội vận hành chịu áp lực tắt verification. Tránh điều đó bằng:

1. Alert đủ sớm cho chứng thư sắp hết hạn.
2. Auto-renewal với owner và access policy rõ.
3. Cách cập nhật certificate/key/trust store an toàn cho process đang chạy.
4. Test tương thích key/certificate mới và phương án rollback.
5. Negative tests chứng minh chứng thư hết hạn/sai identity vẫn bị từ chối.

### 16.6. Pinning và trust anchor độc lập

Public-key/certificate pinning có thể giảm một số rủi ro từ trust stores rộng trong một số mô hình, nhưng tạo rủi ro **khóa ứng dụng khỏi server khi rotate certificate/key**. Nếu dùng pinning, phải có kế hoạch backup pins/update/incident response.

Không bắt buộc pinning cho mọi ứng dụng chỉ vì nói về TLS; quyết định phụ thuộc threat model, platform và khả năng vận hành.

## 17. Chọn nơi thực thi quyền: TLS không làm mất nhu cầu authorization

TLS là điều kiện quan trọng khi truyền dữ liệu nhạy cảm, nhưng application service vẫn cần kiểm:

- **Principal:** user hoặc workload nào đã được xác thực?
- **Action:** caller được thực hiện chức năng này không?
- **Audience:** token/grant có dành cho API nhận không?
- **Resource/tenant:** tài liệu, khoản thanh toán, job có thuộc đúng scope không?
- **State/time:** quyền còn hiệu lực, tài nguyên chưa bị khóa/xóa?
- **Data minimization:** trả các trường thật sự cần, không copy raw entity?
- **Audit:** quyết định và kết quả được ghi mà không làm lộ credential?

### 17.1. TLS không ngăn một client hợp lệ gửi lệnh sai

Một account viewer kết nối qua HTTPS với chứng thư server hợp lệ vẫn có thể cố gọi `POST /admin/users/assign-role`. Nếu endpoint không kiểm function-level authorization, transport an toàn không ngăn BFLA.

### 17.2. mTLS không thay job grant

Một worker chứng minh danh tính `export-worker-prod` bằng mTLS nhưng vẫn cần grant cho `tenant-A/doc-91` trước khi Data API trả dữ liệu. Một certificate cho workload không tự cho phép đọc mọi document.

### 17.3. Không dùng “encrypted traffic” để bỏ validate input

Payload được TLS bảo vệ vẫn có thể chứa dữ liệu do user/attacker tạo. Parser phải kiểm schema, độ dài, định dạng, injection controls, path traversal, SSRF và tính hợp lệ nghiệp vụ. TLS chỉ bảo vệ **kênh vận chuyển**, không làm payload trở nên đáng tin.

### 17.4. Chống confused deputy

Nếu một backend nhận URL tùy ý rồi gọi HTTPS với provider token đặc quyền, nó có thể gửi token tới endpoint do attacker kiểm soát. Cần ràng buộc **destination, redirect, hostname validation, outbound credential audience và purpose**; không tự gắn header Authorization khi follow redirect tới origin khác.

## 18. Bảo vệ WebSocket, gRPC và các giao thức trên TLS

Không chỉ REST cần encryption in transit. Mỗi protocol có **điểm nâng cấp, termination và identity handling** riêng.

### 18.1. WebSocket

- `wss://` là WebSocket được bảo vệ qua TLS; `ws://` không cung cấp TLS cho hop tương ứng.
- Browser có thể mở WebSocket sau HTTPS page, nhưng server vẫn cần kiểm origin/session/token theo threat model và **phân quyền từng message/subscription**.
- Nếu WebSocket được upgrade tại proxy rồi truyền plaintext tới backend, phải đánh giá và bảo vệ hop mới.
- Message có thể chứa nội dung, token hoặc metadata nhạy cảm; không log raw frames để debug không kiểm soát.

Một kết nối `wss` hợp lệ không cho client quyền subscribe topic `all-tenants-audit`. Bảo vệ kênh khác quyền nhận dữ liệu.

### 18.2. gRPC

gRPC thường dùng HTTP/2, và với nhiều triển khai production được bảo vệ bằng TLS. Cần xác minh:

1. Client xác thực đúng server identity.
2. Nếu dùng mTLS, service biết đúng client workload identity.
3. Metadata chứa token không bị gửi tới sai audience/destination.
4. Mỗi RPC method/stream có AuthZ theo operation và resource.
5. Khi có proxy/sidecar, từng hop gRPC có policy TLS rõ.
6. Long-lived streams xử lý renewal, token expiry/revocation và authorization changes theo contract.

Một gRPC channel đã mTLS không tự khiến mọi `AdminService.DeleteAll` được phép.

### 18.3. Webhooks và callbacks

Một webhook receiver dùng HTTPS vẫn cần xác minh **nguồn và nội dung sự kiện** theo cơ chế provider (ví dụ chữ ký/MAC và replay window nếu giao thức có hỗ trợ). Bất kỳ client nào cũng có thể gửi request HTTPS tới public endpoint.

Ngược lại, service gửi callback/webhook ra ngoài phải kiểm **destination** được phép nhận dữ liệu, không dùng một URL do user tự khai để exfiltrate provider token hoặc PII.

### 18.4. Remote administration

SSH hoặc VPN/IPsec là các cơ chế bảo vệ kênh khác TLS và có các thuộc tính riêng. Bài học tập trung TLS vì phổ biến ở HTTP/API, nhưng nguyên tắc chung vẫn là:

- Xác minh đúng peer/host key/trust anchor.
- Không dùng plaintext protocol nếu yêu cầu bảo mật kênh.
- Quản lý credential, rotation, access logs.
- Không coi khả năng thiết lập kết nối là quyền admin.

## 19. Logging và observability: TLS không bảo vệ log sau giải mã

Một hệ thống có toàn bộ network hops mã hóa nhưng Gateway ghi `Authorization` và full request body vào APM vẫn có thể làm lộ dữ liệu. **Tại điểm TLS termination và application processing, payload là plaintext trong phạm vi tiến trình.**

### 19.1. Bảng kiểm log và telemetry

| Nơi | Có thể giữ dữ liệu gì sau TLS termination? | Kiểm soát |
| --- | --- | --- |
| CDN/API Gateway | URL, query, cookies, headers, request/response body | Logging allowlist, retention, access controls |
| Service mesh proxy | HTTP metadata, peer identity, errors, một số payload theo cấu hình | Giới hạn tracing, không capture secrets |
| Application logger | Business objects, user attributes, exceptions | Schema log an toàn, redaction tại nguồn |
| APM/trace | Headers, URI, parameters, exception details | Filter dữ liệu trước khi export |
| DB query logging | SQL statements hoặc literal chứa PII | Parameter binding, audit/log policy |
| DLQ/retry store | Message body và error object | Payload tối thiểu, retention và ACL |
| Crash/core dump | Memory có token, plaintext, private keys | Giới hạn debug, retention, quyền hệ điều hành |
| Browser analytics | URL, session identifiers, form values | Data collection policy và SDK config |

### 19.2. Log request có chủ đích

```json
{
  "event": "tls_peer_and_api_authorization",
  "requestId": "req-884",
  "peerWorkload": "export-worker-prod",
  "tlsEstablished": true,
  "action": "document:read-for-export",
  "tenantId": "tenant-A",
  "resourceId": "doc-91",
  "decision": "DENY",
  "reasonCode": "WRONG_JOB_SCOPE"
}
```

Không ghi certificate private key, raw access token, session cookie, signed URL hoặc toàn bộ document body. Các identifier trong log cũng có thể là metadata nhạy cảm nên phải có quyền đọc/retention phù hợp.

### 19.3. TLS telemetry không phải kết luận đã an toàn

Chỉ số `TLS_HANDSHAKE_SUCCESS` chứng minh một connection được thiết lập theo cấu hình hiện có; nó **không chứng minh** hostname validation được bật, mọi hop đều dùng TLS, hay request có resource authorization.

Telemetry phù hợp có thể bao gồm TLS version/cipher family theo metadata, certificate expiry, verification failures, số request dùng HTTP, nguồn gọi direct backend, peer identity mismatch và policy deny — không cần thu thập raw payload.

### 19.4. Tránh ghi nhầm secrets vào URL

Ví dụ `GET /download?token=...` có thể dùng bearer capability, nhưng URL có thể xuất hiện trong access log, browser history hoặc referrer tùy kiến trúc. Khi không tránh được signed URL, giới hạn TTL, scope, recipient, log retention và cách truyền link; không đánh đồng HTTPS với việc URL không thể bị rò ở endpoint.

## 20. Lỗi, downgrade và fail securely

Một hệ thống có thể đúng trên happy path nhưng **mở quyền khi chứng thư hết hạn hoặc verifier bị lỗi**.

### 20.1. Failure matrix

| Sự cố | Phản ứng bảo vệ | Phản ví dụ nguy hiểm |
| --- | --- | --- |
| Certificate hết hạn | Kết nối thất bại; sửa renewal/cert chain | Tắt verify certificate |
| SAN/hostname mismatch | Client từ chối endpoint | Tin CA rồi bỏ hostname check |
| Unknown CA/key | Từ chối hoặc xử lý trust update được duyệt | Tin bất kỳ CA do caller gửi |
| TLS handshake lỗi | Retry có giới hạn và xử lý dependency outage | Fallback sang HTTP |
| Server chỉ chấp nhận TLS cũ | Nâng cấp client/server hoặc phê duyệt exception tạm | Bật lại protocol/cipher yếu vô thời hạn |
| mTLS client identity không hợp lệ | Không cấp API nhạy cảm | Chấp nhận vì source IP private |
| Proxy re-encryption lỗi | Không gửi plaintext sang upstream không được bảo vệ | Tắt TLS ở hop nội bộ |
| Certificate renewal outage | Alert/rollover đúng quy trình | Dùng chung private key giữa mọi service |
| Job grant sai audience | Resource API từ chối dù TLS đúng | Chấp nhận vì “dịch vụ nội bộ” |
| DNS hoặc route tới sai host | TLS identity validation từ chối | Bỏ server-name verification |
| OCSP/CRL unavailable | Áp dụng chính sách thu hồi được phê duyệt, ghi rõ bảo đảm thực tế | Tuyên bố “đã kiểm không bị thu hồi” khi chưa kiểm |
| Policy Service timeout | Không cấp mới quyền nhạy cảm thiếu bằng chứng | `catch { allow(); }` |
| Audit bắt buộc lỗi | Hành vi fail-secure hoặc kênh bền vững dự phòng theo policy | Báo “audited” khi thực tế không ghi được |

### 20.2. Không dùng “trust all certificates”

Một số môi trường dev dùng self-signed certificates, dễ dẫn đến workaround bỏ verify ở client. Thiết kế tốt hơn:

1. Tạo CA môi trường thử nghiệm có owner.
2. Phân phối CA công khai vào **trust store riêng cho dev/test**, không đụng production.
3. Cấp server cert có SAN đúng tên service.
4. Bật peer verification và negative test.
5. Khi chuyển production, dùng trust anchor và issuance policy đã được phê duyệt.

### 20.3. No silent downgrade

Một service có thể thử HTTPS, gặp lỗi rồi tự chuyển sang `http://...`. Với endpoint chứa secret, PII hoặc admin operations, đó là hành vi **mất bảo vệ kênh ngoài ý muốn**.

Yêu cầu **HTTPS-only/TLS-required** phải được biểu diễn ở client, proxy, service ingress và test. Retry có thể thực hiện sau một lỗi thoáng qua nhưng **không được xóa điều kiện bảo mật**.

### 20.4. Chính sách availability cũng là bảo mật

Một PKI automation kém có thể làm gián đoạn toàn bộ hệ thống; operator vì áp lực có thể tắt mTLS. Bảo vệ cần đi cùng năng lực:

- Cert expiry monitoring và kế hoạch tự động renewal.
- Rollout theo giai đoạn, trust bundle overlap có kiểm soát.
- Dự phòng issuer/PKI theo threat model.
- Test rollback không tái chấp nhận credential đã bị xác nhận lộ.
- Runbook xử lý certificate mismatch, chain lỗi, clock drift.

**Fail securely** không đồng nghĩa dừng tất cả chức năng công khai; nó nghĩa là **không mở kết nối, quyền hoặc dữ liệu nhạy cảm khi điều kiện bảo mật bắt buộc chưa được xác minh**.

## 21. Kiểm chứng bằng công cụ: cấu hình khác với hành vi thực tế

Không chỉ đọc cấu hình `ssl_enabled: true`. Hãy kiểm tra ở **client, proxy và server**, bao gồm negative tests.

### 21.1. Ví dụ kiểm chứng TLS server

Các lệnh sau là mẫu dùng trong **môi trường/tài nguyên có quyền kiểm thử**. Địa chỉ và CA mang tính minh họa; không truy vấn bất kỳ endpoint thực nào ở bài viết.

```sh
# Kiểm tra kết nối HTTPS, certificate và redirect chain.
curl -v --cacert ./approved-ca.pem \
  https://api.example.invalid/health

# Kiểm tra certificate chain và hostname bằng OpenSSL s_client.
openssl s_client \
  -connect api.example.invalid:443 \
  -servername api.example.invalid \
  -verify_hostname api.example.invalid \
  -verify_return_error \
  -CAfile ./approved-ca.pem
```

Lưu ý:

- `-servername` dùng cho SNI; **không tự thay hostname verification**. `-verify_hostname` và trust CA phù hợp mới thể hiện mục tiêu kiểm tên.
- `-verify_return_error` khiến lỗi xác minh được xử lý như lỗi thay vì chỉ hiển thị cảnh báo trong những cách dùng công cụ nhất định.
- Một thành công từ bên ngoài chỉ kiểm hop mà công cụ kết nối đến; backend/DB/broker vẫn cần test riêng.
- Không dùng `curl -k` hoặc `--insecure` để kết luận kênh được xác minh.
- Kết quả tùy OpenSSL/libcurl, trust store, proxy và cấu hình. Cần xác nhận command thật dùng đúng môi trường/cert profile.

### 21.2. Các negative tests bắt buộc

Hãy chứng minh **certificate được cấp cho host sai phải bị từ chối**, chứ không chỉ quan sát “một certificate hợp lệ kết nối thành công”.

Mỗi cấu hình có thể có các phép thử:

- Cert ký bởi CA không được tin.
- Cert đúng CA nhưng sai SAN/hostname.
- Cert hết hạn hoặc chưa đến hiệu lực.
- Cert dùng EKU/usage không phù hợp theo profile.
- Client thiếu cert khi endpoint yêu cầu mTLS.
- Client có cert hợp lệ nhưng **sai workload identity**.
- Backend listener HTTP tồn tại ngoài ý muốn.
- Client/proxy tắt TLS verification trong một môi trường.
- Token/grant sai audience dù TLS/mTLS thành công.
- Kết nối tới đúng proxy nhưng proxy→backend dùng plaintext ngoài policy.

### 21.3. Đừng đưa credential thật vào command line/log

Command lines, shell history, CI output hoặc debugging artifacts có thể giữ token, password và private key. Khi kiểm chứng TLS, có thể dùng CA public certificate và endpoint test; **không in private keys**, không dùng production user token nếu không cần.

### 21.4. Kiểm tra đường truyền thật ở từng hop

| Hop | Bằng chứng phù hợp |
| --- | --- |
| Browser → Edge | HTTPS certificate/hostname checks, browser behavior, HSTS khi có |
| Edge → Backend | Proxy upstream TLS config, logs handshake có kiểm soát, negative hostname test |
| Backend → DB | Driver TLS config, server enforcement, verified peer, test sai CA |
| Service → Broker | Broker listener policy và client TLS verification, broker ACL |
| Mesh workload → workload | Strict mTLS enforcement, workload identity, authorization tests |
| Service → Provider | HTTPS peer validation, destination allowlist, redirect/token handling |
| Backup replication | Kênh bảo vệ từng bước và hạn chế principal/restore permissions |

Chỉ số “100% request public là HTTPS” **không đủ** nếu có secret ở các hop bên trong và công cụ báo cáo chưa bao phủ chúng.

## 22. Ma trận kiểm thử chuyên sâu cho data in transit

### 22.1. Negative tests

| STT | Điều kiện kiểm | Yêu cầu | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | Browser gửi HTTP tới API nhạy cảm | HTTPS-only | Không xử lý credential/dữ liệu qua HTTP |
| 2 | Client gọi server cert sai hostname | Identity verification | TLS failure |
| 3 | Server cert do CA không được tin cấp | Trust anchor | TLS failure |
| 4 | Certificate hết hạn | Validity | TLS failure |
| 5 | Server cert không phù hợp usage | Certificate policy | TLS failure |
| 6 | Client dùng `rejectUnauthorized=false` | Secure config gate | CI/config lint từ chối |
| 7 | Backend TLS proxy bị cấu hình plaintext | Hop coverage | Test/inspection phát hiện |
| 8 | Client không gửi cert vào mTLS endpoint | Client AuthN | Không vào API bảo vệ |
| 9 | Client cert hợp lệ nhưng identity staging | Identity policy | Production từ chối |
| 10 | Workload identity đúng, job grant sai tenant | App AuthZ | Data API từ chối |
| 11 | Access token đúng issuer, sai audience | Token profile | Resource API từ chối |
| 12 | Gửi token sang redirect khác origin | Credential egress | Không forward Authorization |
| 13 | WebSocket `ws://` vào endpoint riêng tư | Transport policy | Không chấp nhận |
| 14 | gRPC plaintext vào service yêu cầu TLS | Transport policy | Không chấp nhận |
| 15 | DB driver dùng chế độ không verify hostname | DB TLS policy | Test/gate thất bại |
| 16 | Broker TLS listener tồn tại nhưng consumer dùng plaintext | Transport enforcement | Consumer bị từ chối hoặc test phát hiện |
| 17 | Metadata/certificate key bị đưa vào logs | Data leakage prevention | Logging contract test phát hiện |
| 18 | Mất JWKS/PKI, hệ thống fallback HTTP | Fail secure | Không downgrade |
| 19 | TLS 1.3 early data replay một mutation | Anti-replay | Operation không nhân đôi trái chính sách |
| 20 | Proxy terminate TLS nhưng tin `X-User-Id` client | Trust boundary | Không giả danh được user |
| 21 | Một provider HTTPS do attacker chọn | Destination policy | Không gửi PII/token |
| 22 | TLS certificate rotation làm trust bundle cũ vẫn nhận mãi | Trust lifecycle | Không chấp nhận identity/key cũ ngoài chính sách |
| 23 | Kiểm soát certificate chỉ ở Gateway | Complete hop coverage | Kiểm tra phát hiện hop yếu tiếp theo |
| 24 | Private endpoint cho IAM role không có quyền | Resource AuthZ | Không đọc được object/secret |

### 22.2. Positive tests

1. Browser và API client có trust store hợp lệ sử dụng HTTPS, kết nối đúng hostname và nhận response được cấp quyền.
2. Gateway re-encrypt tới backend với trust CA/hostname đúng; request hợp lệ vẫn hoạt động.
3. Workload A có mTLS identity phù hợp và grant hợp lệ gọi Data API để đọc đúng resource.
4. DB driver có certificate validation đọc/ghi dữ liệu theo DB role, không cần tắt TLS.
5. Broker producer/consumer được cấp quyền kết nối qua TLS/mTLS và xử lý event đúng ACL/idempotency.
6. Certificate renewal diễn ra theo kế hoạch, client không mất xác minh peer hoặc cần bật plaintext fallback.
7. Provider được duyệt có TLS và payload tối thiểu nhận request hợp lệ; callback được xác thực theo giao thức.
8. Client không hỗ trợ TLS 1.3 nhưng được policy cho TLS 1.2 hiện đại có thể hoạt động nếu tương thích là yêu cầu đã phê duyệt.

### 22.3. Mutation tests để kiểm bộ test có bắt lỗi

Trong sandbox được ủy quyền, tạm tạo từng thay đổi:

1. Bỏ `proxy_ssl_verify on` khỏi proxy.
2. Đổi `https://` thành `http://` ở một internal client.
3. Bật `rejectUnauthorized: false` trong HTTPS client.
4. Thay SAN mong đợi bằng hostname sai.
5. Cho client thiếu chứng thư vào mTLS endpoint.
6. Cho service dùng access token của API khác.
7. Bật raw Authorization header logging tại proxy test.
8. Bỏ cơ chế chống duplicate của một mutation dùng early data/retry.

**Test/policy gate phải phát hiện được lỗi**. Nếu chỉ có test happy path, lỗ hổng handshake/hostname/bypass có thể không bị nhìn thấy.

Không thực hiện thử nghiệm tấn công, quét hoặc thay đổi chứng thư production ngoài phạm vi được phép.

## 23. Thiết kế theo rủi ro: phân loại kết nối trước khi bật TLS

Một quyết định thiết kế cần xác định nơi bắt buộc TLS/mTLS, nơi cần thêm content-level encryption, và trường hợp nào không có network path nào cần mã hóa.

### 23.1. Bảng phân loại ví dụ

| Data flow | Dữ liệu/điểm rủi ro | Yêu cầu nên đánh giá |
| --- | --- | --- |
| Browser → Account API | Cookie, access token, thông tin user | HTTPS server validation, HSTS khi phù hợp, cookie controls |
| Mobile app → Document API | Token, PII, file upload | TLS server identity, network SDK trust, scope và payload size |
| Gateway → Private Backend | Token, JSON body, user context | TLS/mTLS tùy boundary, verify upstream, identity propagation |
| Preview Worker → Data API | Tài liệu, job grant | mTLS/workload identity, grant theo resource, egress restriction |
| Documents API → DB | Customer records, DB credentials | DB TLS verify server, DB IAM/role hẹp, không fallback plaintext |
| Service → Redis | Session/cache values | TLS, ACL, cache scope/retention |
| Service → Broker | Events/job context | TLS/ACL và payload tối thiểu |
| Broker → Analytics sink | Dataset nhạy cảm | TLS trên connector, schema policy, sink access controls |
| Admin → Management API | Quyền thay IAM/role, chứng thư | Kênh mã hóa + xác thực mạnh, SoD, audit |
| CI/CD → Deployment Platform | Token federation, artifact | TLS server identity, token audience, role scope, provenance |
| Backup → Remote Storage | Database snapshots | Kênh bảo vệ, encryption at rest, hạn chế restore permissions |
| Service → External Provider | Email, payment, dữ liệu tích hợp | HTTPS peer validation, destination allowlist, data minimization |

Mức bảo vệ không nên quyết định chỉ theo “public/private” mà cần xem **ai xử lý plaintext, credential nào đi qua, khả năng bị chiếm, phạm vi tài sản và hậu quả rò rỉ**.

### 23.2. Một quyết định rõ ràng hơn “TLS everywhere”

“TLS everywhere” là định hướng có ích, nhưng review cần biết:

1. Mỗi service có **hostname/identity** nào và cách verifier xác minh ra sao?
2. Private CA/trust store phục vụ môi trường nào? Có tách staging/production?
3. Proxy termination có tạo hop plaintext nào ngoài policy không?
4. Client driver và broker connector có bật/verify TLS thật không?
5. Dữ liệu gì được đưa sang logs/traces sau khi giải mã?
6. Workload nào có quyền yêu cầu key/cert hoặc sửa policy?
7. Nếu PKI/Key Service lỗi, có fallback nào mở quyền không?
8. Negative tests nào chứng minh wrong identity, no TLS và wrong audience bị chặn?

### 23.3. Đánh giá riêng nội bộ cùng process

Giao tiếp hàm trong cùng process không phải một network channel cần TLS, nhưng dữ liệu plaintext trong memory vẫn cần bảo vệ bằng **scope, encapsulation, isolation và logic phân quyền**. Không nên “bọc TLS” một lời gọi nội bộ chỉ để đạt nhãn tuân thủ; nên ưu tiên chính xác boundary và threat model.

## 24. Migration: từ plaintext/internal trust sang kênh được xác minh

Nhiều hệ thống đã chạy lâu với HTTP nội bộ hoặc database connections không verify hostname. Chuyển sang TLS/mTLS phải có kế hoạch tránh outage nhưng **không tạo đường fallback yếu hơn**.

### 24.1. Lộ trình

**Bước 1 — Inventory traffic:** Liệt kê mọi luồng client→edge, edge→service, service→DB/cache/broker, inter-node replication, worker→provider, CI/backup/admin. Phân loại payload, owner, credentials và trạng thái mã hóa hiện tại.

**Bước 2 — Vẽ termination points:** Ai giải mã? Ở đâu truyền plaintext? Proxy/sidecar nào có thể ghi body/headers? Xác định đường bypass.

**Bước 3 — Xác định trust policy:** Chọn CA/issuer và certificate SAN/workload identity theo môi trường; quy định TLS versions/ciphers dựa trên policy/khả năng platform.

**Bước 4 — Chuẩn bị issuance/rotation:** Cấp/chuyển chứng thư với quyền tối thiểu, quản lý trust bundle, đặt alert expiry và test renewal.

**Bước 5 — Cấu hình cả client và server:** Không chỉ “bật HTTPS listener”; client cần verify CA/hostname và server phải từ chối plaintext ở boundary bắt buộc.

**Bước 6 — Chuyển từng hop:** Có thể dùng giai đoạn đo lường để biết client nào cần nâng cấp; khi dữ liệu nhạy cảm, không dùng trạng thái “TLS optional” kéo dài không kiểm soát.

**Bước 7 — Bổ sung AuthN/AuthZ:** Map mTLS identity hoặc token đúng audience vào operation/resource permissions. Không chuyển traffic sang TLS rồi bỏ qua business checks.

**Bước 8 — Kiểm tra end-to-end:** Dùng identity và driver thật để thử no TLS, wrong CA, wrong SAN, missing client cert, sai audience, revoked grant và correct positive paths.

**Bước 9 — Khóa legacy ports/paths:** Loại listener plaintext, tắt `skip verify`, bỏ trust exceptions không còn cần; kiểm actual config sau deploy.

**Bước 10 — Vận hành:** Giám sát certificate expiry, trust drift, handshake failures, quyền sửa policy, response/log data và sự cố downgrade.

### 24.2. Giai đoạn chuyển tiếp cần giới hạn

Nếu một consumer legacy không hỗ trợ TLS hiện đại, cần xem có thể nâng SDK/runtime, dùng adapter/proxy được phê duyệt hoặc tách boundary khác không. Mỗi ngoại lệ phải có **owner, phạm vi, dữ liệu được đi qua, biện pháp bù trừ, thời hạn loại bỏ và test**.

Không âm thầm “cho phép HTTP nếu HTTPS lỗi” để giữ availability. Một transitional allowlist theo IP không thay peer validation; nếu buộc phải dùng do giới hạn đặc biệt, rủi ro phải được mô tả rõ và xử lý như ngoại lệ.

### 24.3. Rollout và rollback

Khi triển khai chứng thư/key mới:

- Có thể cần overlap CA/cert theo kế hoạch, nhưng không giữ trust anchor cũ vô hạn.
- Rollout từng nhóm clients và theo dõi handshake fail để xác định dependency.
- Có thể rollback một cấu hình tương thích **vẫn bảo vệ kênh**, không rollback sang plaintext hoặc trust-all.
- Nếu key bị nghi bị lộ, không dùng lại chỉ vì bản cũ dễ vận hành.
- Test cả luồng đúng và sai sau lần thay đổi topology/proxy/mesh/driver.

### 24.4. Thời gian sống của certificate và downtime

Chứng thư thời gian ngắn có thể giảm cửa sổ lạm dụng nhưng đòi hỏi automation đáng tin. Chứng thư dài hạn làm giảm tần suất renewal nhưng tăng tác động khi bị lộ và dễ bị quên hạn. **Không có TTL lý tưởng cho mọi service**; chọn theo mức rủi ro và năng lực cấp phát/thu hồi thực tế.

## 25. Bài thực hành: HTTPS ở Edge nhưng các hop nội bộ thiếu bảo vệ

### 25.1. Kiến trúc hiện tại

Một SaaS lưu hợp đồng và ảnh giấy tờ định danh trong nhiều tenant có:

```text
Browser --HTTPS--> Public CDN
                        |
                      HTTPS
                        v
                   API Gateway
                        |
                        | HTTP
                        v
                   Documents API
                     |       \
                     |        \-- HTTP --> Search / OCR Service
                     |
                     +-- PostgreSQL (sslmode=prefer)
                     |
                     +-- Redis (plaintext)
                     |
                     +-- Broker (TLS listener + plaintext listener)
                                 |
                                 v
                            Export Worker
                                 |
                                 +-- HTTPS arbitrary URL --> Provider

Các vấn đề đang có:
  1. Security report chỉ kiểm browser → CDN là HTTPS.
  2. Gateway → Documents API dùng HTTP private subnet.
  3. Node.js client gọi một internal API với rejectUnauthorized=false.
  4. DB driver dùng sslmode=prefer, không kiểm hostname.
  5. Broker mở đồng thời plaintext và TLS listeners.
  6. Mesh mTLS bật nhưng mọi service cert hợp lệ đều có quyền /admin.
  7. Worker dùng shared service account và token không có audience rõ.
  8. Browser gửi signed download URLs trong query/log analytics.
  9. Proxy debug có thể capture toàn bộ Authorization header.
 10. Một webhook receiver chỉ dùng HTTPS, không kiểm chữ ký provider.
 11. CA/cert rotation thủ công, không có expiry alert.
 12. Khi handshake lỗi, một SDK tự thử lại bằng HTTP.
 13. CI runner có quyền đọc private key và sửa trust policy.
 14. Export Worker được phép gọi HTTPS đến mọi host trên port 443.
```

### 25.2. Nhiệm vụ

1. **Lập data-flow và trust-boundary graph:** Đánh dấu mọi hop, TLS termination, vùng plaintext và điểm có thể ghi log.
2. **Phân loại dữ liệu:** Session token, PII, document body, signed URL, job grant và database credential.
3. **Xác định ít nhất mười lỗi:** Phân biệt lỗi **transport**, **peer identity**, **authorization**, **data minimization** và **operations**.
4. **Thiết kế Gateway→Backend:** Chọn TLS/mTLS, SAN/workload identity, trusted CA và policy propagation, không tin forwarded headers do client tự khai.
5. **Thiết kế DB/broker/cache:** Chọn enforcement TLS ở server và verified TLS client, đánh giá những listener plaintext, role/ACL.
6. **Thiết kế Export Worker:** Tách workload identity, giảm scope, chỉ cho gọi provider endpoints đã duyệt và chống SSRF.
7. **Thiết kế webhook receiver:** Vì sao HTTPS chưa đủ xác thực người gửi sự kiện? Cần kiểm gì trong message signature/timestamp/replay theo provider?
8. **Quản lý keys:** Ai cấp cert, ai có private keys, renewal/rotation/revocation, trust store và phản ứng khi key lộ?
9. **Thiết kế logs:** Cho biết metadata nào nên ghi và những payload/credential nào không được ghi.
10. **Bộ test:** Viết ít nhất mười negative tests, năm positive tests và một test chứng minh mutation như `rejectUnauthorized=false` bị CI phát hiện.
11. **Phân tích blast radius:** Nếu Preview/Export Worker bị RCE, TLS còn bảo vệ điều gì và những năng lực của worker bị lạm dụng ra sao?
12. **Viết ADR:** Ghi các phương án, đánh đổi latency/compatibility/operations và tiêu chí chấp nhận.

### 25.3. Hướng giải tham khảo

**Lỗi transport:** HTTP giữa Gateway→Backend, Redis plaintext, DB optional TLS và broker plaintext listener. **Lỗi peer identity:** `rejectUnauthorized=false`, DB không verify hostname, mesh chấp nhận mọi workload CA. **Lỗi application:** Worker token không audience, webhook không verify signature, admin endpoint không AuthZ theo operation. **Lỗi sharing:** signed URL/log Authorization header. **Lỗi operations:** cert renewal không giám sát, CI có private-key/policy privileges, SDK fallback HTTP, egress HTTPS tùy ý.

**Kiến trúc đích:** Mỗi network hop nhạy cảm dùng TLS được xác minh; service-to-service có workload identity khi phù hợp. Gateway strip client identity headers và backend verify nguồn. Data API kiểm actor/job/tenant/resource, DB role giới hạn, broker ACL theo producer/consumer, worker dùng grant ngắn hạn. Egress chỉ tới providers được duyệt, không cho URL tùy ý; webhook dùng TLS và cơ chế xác thực message đúng giao thức.

**Kiểm thử:** Sai SAN, sai CA, hết hạn, không có mTLS cert, staging identity, plaintext listener, wrong audience, job sai resource, redirect sang origin lạ, Authorization trong log và failure fallback HTTP đều bị phát hiện. Luồng user, DB, broker, worker, cert renewal và provider hợp lệ vẫn hoạt động.

**Rủi ro còn lại:** TLS kết thúc ở service hợp lệ nên service đó vẫn xem plaintext; RCE tại một workload có thể lạm dụng quyền và dữ liệu thuộc nhiệm vụ của workload. Cần isolation, least privilege, data minimization, audit và khả năng thu hồi độc lập. Bảo vệ in transit không thu hồi được file đã bị tải hoặc secret đã bị log.

## 26. Architecture Decision Record mẫu

```text
ADR-107: Bảo vệ dữ liệu in transit trên toàn bộ trust boundaries

Bối cảnh:
- Nền tảng xử lý tài liệu, credentials, PII và event nhiều tenant.
- HTTPS mới được kiểm ở public edge; một số backend/DB/broker hops
  có thể dùng plaintext hoặc không xác minh identity server.
- Workloads private network vẫn có rủi ro RCE/lateral movement.
- TLS termination, mesh, cloud endpoints và provider traffic cần
  policy và bằng chứng hoạt động thực tế.

Quyết định:
- Mọi network hop mang dữ liệu nhạy cảm yêu cầu kênh mã hóa và
  integrity protection theo policy hiện hành, ưu tiên TLS hiện đại.
- Client xác minh server trust chain, SAN/hostname và usage;
  không dùng trust-all hoặc bỏ certificate validation.
- Cho phép TLS 1.3; TLS 1.2 chỉ khi cần và được cấu hình theo
  cipher/policy được duyệt. Không fallback sang plaintext.
- Edge termination được ghi trên data-flow; backend re-encryption
  được yêu cầu khi hop đó thuộc scope bảo vệ.
- mTLS hoặc cơ chế workload authentication phù hợp được áp dụng
  tại các trust boundaries quan trọng; certificate identity
  không tự tạo business authorization.
- Resource services kiểm function, tenant, job grant và data scope
  độc lập với TLS và vị trí mạng.
- DB/cache/broker clients xác minh TLS peer; server từ chối
  plaintext khi policy bắt buộc; broker ACL/DB roles tách riêng.
- Webhook messages được xác thực theo protocol và chống replay
  khi cần, không chỉ dựa vào kênh HTTPS.
- Egress destinations, redirects và credentials được kiểm soát;
  TLS tới attacker-controlled host không được xem là an toàn.
- Private keys, CA issuance, trust bundle và cert rotation
  có owner/automation, least privilege, alert và audit.
- Gateway/proxy/mesh không log raw Authorization, private key,
  request body nhạy cảm hay signed URL ngoài yêu cầu được duyệt.
- CI và runtime permission tests kiểm mọi hop, wrong identity,
  downgrade, side effects, certificate renewal và drift.

Phương án không chọn:
- Chỉ bảo vệ client → CDN bằng HTTPS.
- Coi private VPC/VPN hoặc service mesh là đủ bảo đảm.
- Bật TLS nhưng skip hostname/certificate verification.
- Dùng HTTP fallback mỗi khi PKI/handshake lỗi.
- Cho một shared cert/private key và DB admin role cho mọi service.

Đánh đổi:
- Thêm cert automation, trust stores và upstream TLS verification.
- Có chi phí handshake/CPU và yêu cầu tương thích client/driver.
- Cần quản lý CA/key rotation, outage, certificate lifecycle và logs.
- Gateway/service có thể tiếp tục thấy plaintext; không tuyên bố E2EE.

Tiêu chí chấp nhận:
- Browser, edge, backend, DB, broker/cache và egress được kiểm theo
  danh sách kết nối, không có hop plaintext ngoài ngoại lệ đã duyệt.
- Wrong CA, wrong SAN, expired certificate và untrusted client
  identity bị từ chối tại từng điểm bắt buộc.
- Không có rejectUnauthorized=false hoặc HTTP downgrade.
- DB/broker clients dùng connection modes verify đúng server.
- Mỗi API vẫn kiểm actor/workload, token audience, action, tenant
  và resource; không cho mTLS làm role admin.
- Rotation không gây fail-open, cert expiry được cảnh báo.
- Webhook/mutation/replay và redirect handling được test riêng.
- Log/tracing không chứa raw credential/PII ngoài policy.
- Actual deployment config và permission tests được đối chiếu.

Rủi ro còn lại:
- Endpoints/proxies được phép xử lý plaintext vẫn có thể bị chiếm.
- Metadata mạng và traffic patterns có thể tiếp tục quan sát được.
- Dữ liệu đã xuất hoặc lưu ở log/storage cần bảo vệ ngoài TLS.
- Issuer/PKI/Identity/Key control plane là điểm chung cần tách
  quyền quản trị, hardening và ứng cứu độc lập.
```

## 27. Checklist review mã hóa in transit trước triển khai

### 27.1. Dữ liệu và đường đi

- [ ] Đã xác định dữ liệu nhạy cảm và credentials trên mọi network flow của sản phẩm.
- [ ] Đã vẽ sơ đồ **toàn bộ các hop**: browser/mobile, CDN, gateway, ingress, service, worker, database, cache, broker, replica, backup và provider.
- [ ] Đã đánh dấu những điểm **TLS termination/re-encryption/passthrough**, nơi proxy hoặc backend nhìn plaintext.
- [ ] Không gọi hop-by-hop TLS là E2EE nếu thành phần trung gian được giải mã nội dung.
- [ ] Mỗi hop mang dữ liệu nhạy cảm có policy mã hóa và integrity phù hợp; ngoại lệ phải có owner, lý do và thời hạn.
- [ ] Đã đánh giá metadata DNS/SNI/IP/traffic size và không hứa TLS che mọi thông tin.
- [ ] Các luồng quản trị, replication, telemetry và backup transfer không bị bỏ sót.

### 27.2. TLS và certificate validation

- [ ] HTTPS/TLS được yêu cầu theo policy, không có silent downgrade sang HTTP.
- [ ] TLS versions và cipher suites được chọn phù hợp môi trường, không chấp nhận protocol yếu chỉ để tương thích vô hạn.
- [ ] Client kiểm **CA/trust anchor**, certificate path, validity, identity/SAN, usage và chính sách thu hồi tương ứng.
- [ ] Server certificate đúng hostname/trust domain; DNS hoặc private IP không được coi là identity thay thế.
- [ ] Không có `rejectUnauthorized: false`, `verify=False`, `curl -k` được dùng làm cấu hình/kiểm chứng production.
- [ ] HTTPS client không lấy CA, hostname, redirect target hoặc trust policy từ input không đáng tin.
- [ ] HTTP/2, HTTP/3/QUIC, gRPC và WebSocket có bảo vệ transport theo giao thức và topology thực.
- [ ] TLS 1.3 early data/0-RTT được tắt hoặc xử lý replay phù hợp cho những mutation không idempotent.
- [ ] Session resumption và ticket/PSK lifecycle được đánh giá theo rủi ro.

### 27.3. Internal communication

- [ ] Edge→backend có TLS/mTLS nếu boundary yêu cầu, **không chỉ client→edge**.
- [ ] Ingress controller, load balancer và service mesh được cấu hình **verify upstream**, không chỉ bật port 443/8443.
- [ ] Backend không tin identity headers do client/proxy không được xác minh gửi.
- [ ] mTLS phân biệt workload identities theo service/environment/trust domain.
- [ ] Một client certificate hợp lệ dưới CA chung không tự cấp quyền mọi operation.
- [ ] Service owner kiểm token audience, job/action, tenant/resource và state ở điểm thực thi.
- [ ] DB driver có TLS đúng chế độ server identity validation; DB proxy và DB server hops đều được đánh giá.
- [ ] Broker, cache và replication clients cũng sử dụng TLS theo chính sách, không có plaintext listeners dư.
- [ ] Broker ACL, DB roles, object policies và service permissions giới hạn blast radius, không dùng shared admin credentials.

### 27.4. Keys và vận hành

- [ ] CA/issuer, SAN, trust stores, key ownership và certificate issuance được quản trị theo môi trường.
- [ ] Private keys không nằm trong source Git, image layer, log, queue hoặc thư mục dùng chung không cần thiết.
- [ ] Quyền sử dụng key/cert tách khỏi quyền sửa CA/IAM/trust policy của chính workload.
- [ ] Có certificate expiry alerts, rotation automation và kế hoạch cập nhật trust bundle an toàn.
- [ ] Revocation/removal of trust được thử trên verifier thật, với độ trễ chấp nhận được và failure policy rõ.
- [ ] Khi certificate renewal hoặc PKI lỗi, không tự tắt TLS/mTLS verification.
- [ ] Có phương án rollback **không mở rộng** trust hoặc tái chấp nhận key đã lộ.
- [ ] HSTS, HTTPS redirects và includeSubDomains/preload (nếu dùng) được review về tương thích và tác động vận hành.

### 27.5. Dữ liệu, tích hợp và giám sát

- [ ] Gateway/proxy/APM/tracing không ghi raw token, cookie, signed URL, secret hoặc body nhạy cảm dư.
- [ ] Signed URL được xem là bearer capability, có TTL/scope và không bị phát trong URL logs ngoài policy.
- [ ] Webhook receiver xác minh nguồn/message signature/timestamp/replay theo giao thức provider, không chỉ dựa trên HTTPS.
- [ ] Egress endpoints/redirects được ràng buộc theo provider và purpose; không gửi bearer token sang origin khác.
- [ ] Mỗi provider chỉ nhận dữ liệu cần cho use case; HTTPS không được xem như bằng chứng được phép chia sẻ.
- [ ] Cache/queue/search/worker xử lý dữ liệu sau TLS termination với AuthZ, retention và data minimization.
- [ ] Network segmentation và private endpoints làm lớp giảm reachability, **không được dùng làm AuthN/AuthZ thay thế**.
- [ ] Audit/telemetry ghi identity, decision, outcome, certificate lifecycle và drift mà không thu thập secrets.

### 27.6. Bằng chứng và kiểm thử

- [ ] Có positive tests cho client/server đúng identity, TLS/mTLS/DB/broker và cert rotation.
- [ ] Có negative tests cho wrong CA, wrong SAN/hostname, expired cert, missing/wrong client cert.
- [ ] Có test HTTP/plaintext listener bị từ chối khi policy yêu cầu TLS.
- [ ] Có test token/grant sai audience/resource bị từ chối **dù TLS/mTLS thành công**.
- [ ] Có test redirect khác origin không nhận Authorization header.
- [ ] Có test proxy→backend re-encryption và actual config từng hop.
- [ ] Có test job retry/0-RTT hoặc cơ chế replay liên quan không nhân đôi side effect.
- [ ] Có test failure/renewal không làm hệ thống fail-open.
- [ ] Có mutation/config tests chứng minh CI phát hiện `skip cert verify`, downgrade và logging secrets.
- [ ] Có kiểm thử với identity/trust policies thực trong sandbox được phép, không chỉ mock TLS helper.
- [ ] ADR ghi quyết định, điều kiện tương thích, điểm termination, residual risks và owner cho exception.

## 28. Câu hỏi tự đánh giá

1. Data in transit khác dữ liệu at rest và in use ở điểm nào?
2. HTTPS giữa browser và Gateway có chứng minh backend/DB traffic cũng được mã hóa không?
3. TLS cung cấp những thuộc tính nào về confidentiality, integrity và peer authentication?
4. Vì sao TLS không giải quyết lỗi BOLA/BFLA hoặc SQL injection?
5. Một certificate chain hợp lệ nhưng SAN không khớp hostname có được chấp nhận không?
6. Root CA/trust anchor khác private key của server và public key như thế nào?
7. Vì sao dùng private IP hoặc VPN không đủ để kết luận kết nối có tính bảo mật nội dung?
8. TLS 1.3 có ưu điểm tổng quát gì và khi nào có thể cần TLS 1.2 theo policy?
9. Vì sao fallback từ HTTPS sang HTTP khi handshake thất bại là fail-open?
10. Tại sao early data 0-RTT của TLS 1.3 có thể yêu cầu bảo vệ replay ở application?
11. Forward secrecy giảm rủi ro nào, và không bảo vệ những bản copy plaintext nào?
12. Khi Gateway terminate rồi re-encrypt tới backend, gateway có thấy plaintext không? Có nên gọi đó là E2EE?
13. mTLS khác TLS chỉ xác thực server ở điểm nào?
14. Vì sao mTLS chứng minh `worker-prod` không tự chứng minh quyền đọc mọi tài liệu?
15. Một CA chung cho staging và production có thể dẫn đến lỗi trust nào?
16. Tại sao PostgreSQL/libpq `sslmode=verify-full` có ý nghĩa khác một cấu hình chỉ “prefer TLS”?
17. Broker có TLS listener nhưng plaintext listener vẫn mở; còn nguy cơ gì?
18. Cấu hình `tls` ở Kubernetes Ingress có tự bảo đảm traffic Ingress→Pod được mã hóa không?
19. Vì sao NGINX proxy dùng `https://upstream` vẫn cần kiểm `proxy_ssl_verify` và hostname?
20. Một service gọi HTTPS endpoint do user tự chọn có thể exfiltrate dữ liệu dù TLS đúng không?
21. Webhook receiver dùng HTTPS có chắc request do provider hợp lệ gửi không?
22. `wss://` và `ws://` khác nhau thế nào? WebSocket connection TLS có tự cấp quyền mọi message không?
23. TLS có che toàn bộ địa chỉ IP, thời gian, kích thước traffic, DNS và SNI không?
24. Những thành phần nào có thể thấy plaintext và log dữ liệu dù trên network đã dùng TLS?
25. Khi cert bị lộ, rotate, revoke và loại trust anchor khác nhau như thế nào?
26. Vì sao không thể chỉ dựa vào việc một certificate đã được “revoked” trong giao diện CA để chứng minh mọi client đã từ chối?
27. Pinning bảo vệ rủi ro nào và có thể gây vấn đề gì khi rotate?
28. Nếu một server chỉ chạy TLS 1.3 nhưng hệ thống cũ mất kết nối, bạn đánh giá phương án tương thích ra sao mà không bỏ bảo vệ?
29. Negative test nào chứng minh client thực sự kiểm hostname, không chỉ tạo kênh encrypted?
30. Làm thế nào xác minh Gateway→Backend, Backend→DB và Broker→Worker cùng đạt policy chứ không chỉ Client→Gateway?
31. Tại sao `curl -k` không thể là bằng chứng rằng certificate validation đã thành công?
32. Với một export worker bị RCE, TLS còn bảo vệ những gì và những quyền nghiệp vụ nào vẫn phải bị giới hạn?
33. Nếu signed URL được ghi trong access logs, TLS ở network có ngăn bearer capability bị đọc từ logs không?
34. Làm thế nào phát hiện trong CI hoặc production một SDK mới có `rejectUnauthorized=false`?
35. Khi PKI/Job Policy Service timeout, điều gì bắt buộc phải giữ nguyên để không biến lỗi thành quyền truy cập?
36. ADR về mã hóa in transit cần mô tả những trust boundaries, ngoại lệ và bằng chứng kiểm thử nào?

**Ghi nhớ:** **Mã hóa in transit** bảo vệ thông tin **trên đường đi giữa các peer được xác minh theo chính sách**; nó không tự bảo vệ plaintext sau khi TLS kết thúc và không cấp quyền nghiệp vụ. Hãy xác định mọi hop, kiểm đúng CA/hostname/SAN, buộc kênh TLS phù hợp thay vì fallback plaintext, đánh giá mTLS cho workloads, bảo vệ keys/certificate lifecycle và loại các đường log/bypass. Kết hợp **least privilege, complete mediation, secure defaults, defense in depth, hạn chế data sharing và negative tests ở runtime**, để một hệ thống không chỉ “có HTTPS” mà thực sự bảo vệ dữ liệu khi đi qua các ranh giới tin cậy.
