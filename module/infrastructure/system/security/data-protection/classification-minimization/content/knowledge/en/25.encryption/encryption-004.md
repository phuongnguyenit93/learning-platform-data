# Encryption in transit

## 1. Tình huống mở đầu: biểu tượng ổ khóa trên trình duyệt đã đủ chưa?

Một nền tảng học tập cho học viên nộp bài và xem điểm qua địa chỉ `https://learning.example.test`. Trình duyệt báo kết nối được bảo vệ. Nhóm vận hành vì thế kết luận “dữ liệu đã được mã hóa khi truyền”.

Tuy nhiên kiến trúc thực tế gồm nhiều chặng:

1. Trình duyệt → CDN/public load balancer: **HTTPS**.
2. Load balancer → Spring Boot application: **HTTP plaintext** trong một mạng nội bộ được dùng chung.
3. Spring Boot → PostgreSQL chứa điểm và email: kết nối cấu hình TLS không bắt buộc.
4. Reporting job → message broker: một listener dùng plaintext do cấu hình cũ.
5. Service → object storage lưu chứng chỉ: HTTPS, nhưng một proxy debug ghi lại toàn request body.
6. Một file CSV xuất cho đối tác được tải qua HTTPS, trong khi URL ký và toàn bộ thông tin cá nhân trong file bị ghi vào log của dịch vụ.

Ngay cả khi chặng đầu dùng HTTPS đúng cách, **các chặng phía sau, endpoint, bản sao và log vẫn có thể tạo rủi ro lộ dữ liệu**. Mặt khác, chỉ bật TLS cho mọi chặng cũng không tự làm một tài khoản được phép đọc dữ liệu ít hơn, không loại bỏ thông tin không cần thu thập và không thay được quy trình retention.

**Encryption in transit (mã hóa dữ liệu khi truyền)** là việc sử dụng cơ chế mật mã trên các kênh truyền thông để bảo vệ nội dung trong lúc đi qua mạng, thường kết hợp **bí mật, toàn vẹn và xác thực đầu cuối của kênh** tùy giao thức. Với ứng dụng web, cơ chế điển hình là **TLS**, được sử dụng trong HTTPS, một số kết nối cơ sở dữ liệu, message broker và kết nối service-to-service.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Encryption in transit** thuộc chương **Encryption**. Nó liên kết với mục tiêu xây dựng chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn, xác định mục đích đến chia sẻ, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **encryption in transit**, **encryption at rest**, **end-to-end encryption**, **authentication**, **authorization** và **data minimization**.
2. Giải thích vai trò của TLS, chứng chỉ X.509, trust anchors, hostname validation, certificate chain, key exchange và authenticated encryption.
3. Thiết kế một **data flow inventory** xác định từng chặng truyền qua browser, CDN, ingress, Spring Boot, database, message broker, object storage và vendor.
4. Phân biệt **TLS termination**, **TLS re-encryption**, **TLS passthrough**, **mTLS** và service mesh; tìm chặng plaintext ngoài ý muốn.
5. Thiết kế TLS client/server phù hợp môi trường, từ chối certificate hoặc hostname không hợp lệ và không dùng `trust-all`/`verify=false` để sửa lỗi.
6. Liên kết mã hóa đường truyền với **nhãn dữ liệu, purpose, audience, quyền truy cập, log, bản xuất, backup và retention**.
7. Viết cấu hình minh họa với Spring Boot, Java HttpClient, PostgreSQL JDBC, reverse proxy và một message broker.
8. Xây positive/negative tests và bằng chứng kiểm chứng chặng truyền dữ liệu, bao gồm xoay chứng chỉ, cấu hình sai và tình huống sự cố.

## 2. Mã hóa đường truyền bảo vệ gì, không bảo vệ gì?

### 2.1. Ba thuộc tính chính của một kênh TLS được xác minh đúng

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Confidentiality** | Nội dung đi qua mạng được mã hóa, giảm khả năng người quan sát đường truyền đọc được | Người nghe lén mạng Wi-Fi không đọc được HTTP request body |
| **Integrity** | Bảo vệ phát hiện thay đổi nội dung gói tin trái phép trong kênh | Kẻ đứng giữa không thể lặng lẽ sửa JSON chấm điểm mà phiên TLS vẫn chấp nhận như hợp lệ |
| **Peer authentication** | Client/server có thể xác minh identity của bên kia theo chứng chỉ và chính sách trust | Browser xác minh mình kết nối đúng hostname, không phải server giả |

Các bảo đảm chỉ có ý nghĩa khi **thuật toán, triển khai, cấu hình, kiểm tra chứng chỉ, khóa và các endpoint** được quản lý đúng. Nếu client tắt xác thực chứng chỉ, nội dung có thể vẫn được mã hóa tới **một server giả mạo** và bị giải mã tại đó.

### 2.2. Những điều TLS không tự giải quyết

TLS **không** tự:

- Quyết định người học A có được xem bảng điểm của người học B hay không.
- Ngăn Spring Boot ghi request body chứa email/password vào application log.
- Ngăn backend, reverse proxy hoặc thiết bị được phép terminate TLS xem plaintext.
- Loại bỏ cột PII không cần trong JSON/CSV.
- Bảo đảm bản export, snapshot, backup hoặc cache có retention đúng.
- Ngăn administrator có quyền đọc cơ sở dữ liệu.
- Ngăn service bị chiếm quyền truy cập dữ liệu sau khi giải mã.
- Bảo vệ dữ liệu đã tải/copy khỏi người nhận ngoài hệ thống.
- Bảo vệ chính xác việc hiển thị/ghi log URL nếu URL mang token nhạy cảm.

Vì vậy cần **defense in depth**: TLS cho kênh, authorization cho truy cập, minimization cho nội dung, secure logging, encryption at rest, retention và giám sát.

### 2.3. Phân biệt encryption in transit và encryption at rest

| Góc nhìn | In transit | At rest |
| --- | --- | --- |
| Đối tượng | Dữ liệu đang di chuyển giữa các endpoint | Dữ liệu được lưu trong DB, file, object, disk, backup |
| Cơ chế phổ biến | TLS/HTTPS, mTLS hoặc cơ chế an toàn tương đương theo giao thức | Disk/storage/database encryption, application-level encryption |
| Bảo vệ chính | Nghe lén/sửa nội dung trên chặng truyền và xác thực peer | Truy cập trái phép vào bản lưu theo mô hình đe dọa |
| Không bảo vệ | Plaintext ở endpoints, quyền user không hợp lệ | Plaintext khi xử lý, chuyển qua mạng không mã hóa |
| Liên hệ | Dữ liệu lấy từ nơi lưu được mã hóa trước khi truyền | Dữ liệu nhận về thường lại được lưu, cần bảo vệ phần lưu |

Một database dùng disk encryption vẫn có thể trả kết quả qua kết nối plaintext; một API dùng HTTPS vẫn có thể ghi full response vào file không được bảo vệ.

### 2.4. TLS đến gateway không đồng nghĩa end-to-end encryption

**TLS termination** tại proxy có nghĩa proxy được quyền giải mã request để định tuyến/kiểm tra. Nếu proxy → backend dùng TLS lần nữa, ta có **hai kênh TLS** riêng, không phải một phiên TLS liên tục từ browser tới backend.

**End-to-end encryption (E2EE)** theo cách dùng phổ biến là nội dung chỉ được giải mã ở các đầu cuối được chủ đích cấp quyền nội dung, còn các trung gian vận chuyển không nắm khả năng giải mã. TLS qua nhiều proxy/terminators **không tự tạo E2EE**.

### 2.5. “Mạng nội bộ đáng tin” vẫn cần đánh giá

Một số đường nội bộ có thể được phân đoạn và bảo vệ ở lớp network, nhưng:

- Container/workload có thể bị chiếm quyền.
- Một máy host/network appliance có thể quan sát traffic.
- Một chặng vượt VPC/region/account/provider boundary.
- APM/service mesh/gateway có thể tạo bản sao.
- Một endpoint debug hoặc port plaintext vô tình được mở.

Không suy luận mạng private = không cần bảo vệ. Chọn kiểm soát dựa trên **phân loại dữ liệu, threat model, tính tin cậy của từng chặng và kiến trúc**, đồng thời kiểm tra hiệu lực thật.

## 3. TLS, HTTPS, mTLS và giao thức ở tầng khác

### 3.1. TLS là gì?

**Transport Layer Security (TLS)** là họ giao thức mật mã giúp thiết lập kênh an toàn giữa các endpoint. Giao thức gồm quá trình thương lượng phiên, xác thực theo điều kiện, dẫn xuất khóa và truyền bản ghi được bảo vệ bằng thuật toán mã hóa có xác thực.

Với hệ thống mới, ưu tiên **TLS 1.3** khi các thành phần hỗ trợ; **TLS 1.2** có thể được dùng với tập cấu hình mật mã phù hợp và chính sách hiện hành. Tránh các phiên bản cũ không còn đáp ứng yêu cầu bảo mật. Cấu hình cuối cần dựa trên **thư viện, platform, proxy, thiết bị/client thực tế và tiêu chuẩn tổ chức**.

### 3.2. HTTPS không phải một giao thức mã hóa riêng

HTTPS là **HTTP chạy trong một kênh bảo mật bằng TLS** (hoặc trong trường hợp HTTP/3, sử dụng QUIC tích hợp TLS 1.3 cho quá trình thiết lập bảo mật). Nó bảo vệ request/response trên kênh tương ứng.

Lưu ý:

- `https://` là điều kiện cần về scheme, nhưng **không đủ để kết luận hostname/certificate được xác minh đúng**.
- HTTP/2 thường dùng TLS với website công khai; HTTP/3 chạy trên QUIC và bảo mật khác về transport so với TCP + TLS.
- `wss://` dùng WebSocket qua kênh TLS; `ws://` truyền plaintext trừ khi được bảo vệ ở một lớp khác có kiểm chứng.
- gRPC có thể chạy qua HTTP/2 và TLS/mTLS, nhưng **gRPC không mặc định an toàn chỉ vì tên giao thức**.
- TCP hoặc message broker tùy nền tảng có chế độ TLS riêng, cần cấu hình xác thực server.

### 3.3. TLS server authentication và mutual TLS

**Server-authenticated TLS**: client xác minh server certificate và danh tính server, server thường không yêu cầu client certificate. HTTPS người dùng cuối điển hình thuộc nhóm này.

**Mutual TLS (mTLS)**: cả hai bên xác minh chứng chỉ của nhau theo cơ chế trust, giúp bên server xác thực thêm identity của client ở tầng TLS.

| Thuộc tính | Server-auth TLS | mTLS |
| --- | --- | --- |
| Mã hóa kênh | Có, nếu kết nối và cấu hình đúng | Có, nếu kết nối và cấu hình đúng |
| Client xác minh server | Có | Có |
| Server xác minh client certificate | Không bắt buộc | Có |
| Tự quyết định quyền trên bản ghi | Không | Không |
| Phù hợp | Browser/server, outbound API, nhiều DB clients | Service-to-service, workload/partner có PKI quản trị |
| Cần quản lý | Server cert và trust | Cert/trust/identity vòng đời của cả hai bên |

mTLS cung cấp **authentication**, không phải **authorization**. Service `reporting-job` được mTLS xác thực không tự được quyền `SELECT *` bảng học viên, không tự có quyền đổi retention policy.

### 3.4. Các giao thức mã hóa khác

Một số hệ thống còn dùng SSH/SFTP, IPsec/VPN, QUIC hoặc bảo mật ở tầng thông điệp. Chúng có mô hình khóa, xác thực, trust và phạm vi bảo vệ riêng. Không xem “đã có VPN” tự động giải quyết identity/authz của từng workload, và không dùng plain FTP/Telnet cho dữ liệu nhạy cảm.

Một tổ chức có thể dùng đồng thời bảo vệ ở tầng mạng (ví dụ IPsec) và TLS ứng dụng; cần hiểu **bên nào được giải mã** và đường bypass.

## 4. TLS handshake: hiểu những gì thực sự được xác thực

### 4.1. Sơ đồ khái niệm

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as TLS Server
    C->>S: ClientHello: phiên bản, cipher, key share, SNI khi áp dụng
    S-->>C: ServerHello: tham số đã chọn, key share
    S-->>C: Certificate và handshake authentication (trong TLS phù hợp)
    C->>C: Validate chain, trust, validity và hostname
    C-->>S: Handshake completion
    C->>S: Encrypted HTTP/application data
    S-->>C: Authenticated encrypted response
```

Sơ đồ là **đơn giản hóa**, không phải chuỗi gói đầy đủ của TLS 1.2/1.3; một số handshake messages trong TLS 1.3 được mã hóa, TLS 1.2 khác về chi tiết và mTLS còn trao đổi chứng chỉ client.

### 4.2. Certificate X.509 xác nhận điều gì?

Một server certificate thường chứa:

- Public key.
- Subject/SAN (Subject Alternative Name) đại diện các DNS names/IP thích hợp.
- Issuer/chain dẫn tới trust anchor.
- Thời hạn `notBefore/notAfter`.
- Key usage/extended key usage và những extension cần thiết.
- Chữ ký của CA/intermediate xác nhận chứng chỉ trong chain.

Client kiểm tra chuỗi tin cậy và **hostname của endpoint**. Một chứng chỉ hợp lệ cho `api.example.test` không tự hợp lệ cho `db.internal.example.test`. Không thay hostname validation bằng “cert này có vẻ thuộc cùng công ty”.

### 4.3. Truststore và keystore

| Thành phần | Chứa gì? | Ví dụ |
| --- | --- | --- |
| **Keystore/key material** | Chứng chỉ và private key của endpoint cục bộ khi cần xác thực | Server TLS certificate + private key |
| **Truststore/trust anchors** | CA/chứng chỉ được tin để xác minh peer | Internal CA cho mTLS/DB |
| **Certificate chain** | Leaf và intermediate certificates (theo cấu hình) | Server gửi chain cần thiết để client xây trust path |
| **Private key** | Bí mật để chứng minh sở hữu identity | Không đưa vào repo, log, ticket |
| **CA private key** | Khóa ký phát hành chứng chỉ | Bảo vệ đặc biệt và hạn chế quyền |

Không đưa server private key vào **truststore của mọi client**. Client thông thường chỉ cần trust material (các public certificates phù hợp). Khi bật mTLS, client còn cần identity/key material của **chính client** để chứng minh danh tính.

### 4.4. Hostname verification không được tắt

Anti-pattern:

```text
trustAllCertificates = true
verifyHostname = false
ignoreCertificateErrors = true
```

Những cấu hình này biến một lỗi trust/certificate thành nguy cơ kết nối tới peer giả. Không dùng chúng trong môi trường production để “kết nối cho chạy”, kể cả khi đường truyền vẫn hiển thị có TLS.

### 4.5. SNI, hostname và metadata ngoài nội dung

TLS bảo vệ application data nhưng không đảm bảo **ẩn mọi metadata**. Tùy TLS version, DNS, proxy, QUIC và tính năng có sẵn, người quan sát vẫn có thể suy ra:

- IP/đích kết nối.
- Thời điểm, kích thước và lượng traffic.
- Một phần thông tin handshake, có thể gồm SNI trong cấu hình thông thường.
- Domain qua DNS nếu lookup không được bảo vệ riêng.

Tính năng như Encrypted ClientHello (ECH) phụ thuộc hỗ trợ/triển khai; không giả định luôn có. Không hứa TLS che giấu hoàn toàn “ai giao tiếp với ai”.

### 4.6. Session resumption và forward secrecy

TLS hiện đại có thể dùng key exchange tạo khóa phiên mới và hỗ trợ forward secrecy trong các cấu hình phù hợp, giúp giảm hậu quả của việc private key dài hạn bị lộ đối với traffic quá khứ. Cấu hình session resumption, ticket keys và vòng đời khóa vẫn có thể ảnh hưởng mô hình đe dọa. Không dùng thuật ngữ “TLS 1.3” như bảo đảm tuyệt đối cho mọi traffic đã ghi lại.

## 5. TLS 1.2, TLS 1.3 và chính sách cấu hình

### 5.1. Phiên bản

| Phiên bản | Hướng dẫn sử dụng |
| --- | --- |
| SSL 2.0/3.0 | Không dùng cho thiết kế mới |
| TLS 1.0/1.1 | Tránh, không đáp ứng yêu cầu hiện đại của nhiều hệ thống |
| TLS 1.2 | Có thể chấp nhận với cipher suites và triển khai phù hợp |
| TLS 1.3 | Ưu tiên khi tương thích; thiết kế handshake và cipher suites hiện đại hơn |

Không gán một danh sách cipher “chuẩn cho mọi máy” vì khả năng hỗ trợ và policy thay đổi theo runtime và compliance requirements. **Không tự bật fallback về protocol cũ** để phục vụ client không quản trị được nếu dữ liệu và rủi ro không cho phép; cần lộ trình xử lý compatibility.

### 5.2. Authenticated encryption

Các chế độ AEAD hiện đại như AES-GCM và ChaCha20-Poly1305 cho phép bảo vệ bí mật cùng tính toàn vẹn của dữ liệu TLS theo cơ chế giao thức. Không tự xây giao thức mã hóa riêng bằng cách “AES rồi nối hash” nếu không có thiết kế chuyên sâu.

Các thuật toán cụ thể và phiên bản hỗ trợ phải được chọn theo **chính sách mật mã, khả năng của thư viện và endpoint**; bài học không thay security baseline của tổ chức.

### 5.3. Không nhầm minimum version với negotiated version

Một client cho phép từ TLS 1.2 có thể kết nối bằng TLS 1.3 với server hỗ trợ. Khi kiểm tra, cần ghi:

- Protocol phiên đã thương lượng.
- Cipher suite.
- Certificate chain và hostname result.
- Endpoint/route đã kiểm tra.
- Có proxy termination ở đâu.
- Đường upstream có mã hóa độc lập hay không.

**Chỉ xem flag “TLS enabled” không chứng minh mọi phiên/chặng đang dùng cấu hình mạnh.**

### 5.4. TLS 1.3 0-RTT và replay

Một số môi trường HTTP/3 hoặc TLS 1.3 có cơ chế early data (0-RTT) để giảm độ trễ. 0-RTT có **rủi ro replay** đối với thao tác không idempotent; không cho request như thay điểm, cấp chứng chỉ, chuyển tiền hoặc xóa dữ liệu được xử lý như thao tác mới chỉ dựa trên early data nếu không có kiểm soát replay phù hợp.

Không mặc định mọi server bật 0-RTT. Khi dùng tính năng này phải đối chiếu sản phẩm, method semantics và chính sách chống replay.

### 5.5. Cipher và certificate lifecycle

Một baseline cần gồm:

- Các phiên bản TLS được cho phép.
- Thuật toán/cipher hợp lệ.
- Chính sách key size và algorithms của certificate.
- Chain và trust anchors.
- Hostname validation bắt buộc.
- Cách tạo, cất, rotate, revoke và renew certificate.
- Chính sách client certificate khi dùng mTLS.
- Cách cảnh báo certificate sắp hết hạn.
- Cách kiểm tra sau deploy và rollback khi cấu hình sai.

## 6. Kiểm kê các data flows trước khi bắt đầu cấu hình

### 6.1. Mỗi cạnh data flow là một ranh giới cần kiểm tra

```mermaid
flowchart LR
    B["Browser/mobile"]
    CDN["CDN / public edge"]
    LB["Load balancer / ingress"]
    APP["Spring Boot services"]
    DB[("PostgreSQL")]
    KAFKA[("Event broker")]
    OBJ[("Object storage")]
    VENDOR["Partner API"]
    LOG[("Logging/APM collector")]
    B -->|"HTTPS"| CDN
    CDN -->|"TLS upstream (verify)"| LB
    LB -->|"TLS/mTLS upstream"| APP
    APP -->|"TLS + peer verification"| DB
    APP -->|"Broker TLS/mTLS"| KAFKA
    APP -->|"HTTPS"| OBJ
    APP -->|"HTTPS or mTLS"| VENDOR
    APP -->|"Secure telemetry transport"| LOG
```

Sơ đồ biểu thị **kiến trúc mục tiêu minh họa**, không khẳng định các chặng hiện tại đã được bảo vệ. Giữa các nodes có thể còn proxy, sidecar, NAT, cross-region links hoặc một đoạn plaintext trong cùng host. Phải theo dõi đường thực tế.

### 6.2. Data flow inventory tối thiểu

| Field | Câu hỏi cần trả lời |
| --- | --- |
| `flow_ref` | Đường truyền được kiểm tra có ID ổn định không? |
| `source_identity` / `destination_identity` | Hai đầu nào đang giao tiếp? |
| `source_component` / `destination_component` | Browser, service, broker, DB, storage, vendor? |
| `data_categories` | Điểm, liên hệ, chứng từ, secret, log metadata? |
| `classification` | Nhãn nào áp dụng cho payload và metadata? |
| `purpose_id` | Tại sao phải truyền? |
| `network_boundary` | Internet, account, cluster, region, VPC, host? |
| `transport_protocol` | HTTPS, JDBC/TLS, Kafka SSL, mTLS, SSH... |
| `tls_termination_points` | Đầu nào thực sự giải mã? |
| `peer_validation` | Ai xác minh hostname/cert/identity của ai? |
| `authentication_authorization` | User/workload quyền gì trên resource? |
| `allowed_fields` | Những dữ liệu nào được phép truyền? |
| `copies_logs` | Proxy/cache/APM có lưu bản mới không? |
| `key_cert_owner` | Ai quản lý chứng chỉ và vòng đời? |
| `verification_evidence` | Đã test thực tế từ đường nào? |

Đây là inventory để **xác định nhu cầu và bằng chứng**, không phải một cấu hình TLS có thể trực tiếp triển khai.

### 6.3. Ví dụ YAML data flow

```yaml
transport_protection_flow:
  flow_ref: assessment-api-to-grade-db
  source_ref: assessment-service-prod
  destination_ref: grade-postgres-prod
  data_categories:
    - learner_reference
    - assessment_results
  classification: CONFIDENTIAL
  purpose_id: persist_and_query_grades
  intended_protocol: postgresql_over_tls
  peer_authentication:
    server_certificate_chain: REQUIRED
    server_hostname_validation: REQUIRED
    client_certificate: OPTIONAL_IF_DB_POLICY_ALLOWS
  permitted_actions:
    - query_authorized_grades
    - persist_approved_results
  permitted_scope:
    tenants: server_authorized
    fields: contract_defined
  prohibited_patterns:
    - disable_certificate_verification
    - plaintext_fallback
    - log_database_credentials
    - export_raw_data_without_purpose
  review_triggers:
    - db_endpoint_changed
    - certificate_or_ca_rotated
    - runtime_or_driver_upgraded
    - data_classification_changed
```

Các tên và policy chỉ minh họa. Nếu DB yêu cầu mTLS, `client_certificate` phải trở thành bắt buộc; nếu không có kết nối trực tiếp tới DB mà qua pooler, phải kiểm tra **cả client → pooler và pooler → DB**.

### 6.4. Dữ liệu nào cần truyền?

Encryption không thay **column selection** hoặc **processing minimization**. Một API báo cáo chỉ cần:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedCount": 138
}
```

Không vì đã có TLS mà gửi thêm `learner_email`, `phone`, `identity_document_ref` hoặc raw bài nộp. **Mã hóa bảo vệ kênh, minimization bảo vệ cả kênh lẫn endpoint bằng việc giảm dữ liệu ngay từ nguồn.**

## 7. Trust boundaries, TLS termination và re-encryption

### 7.1. Ba mô hình phổ biến

```mermaid
flowchart TD
    subgraph A["Mô hình A: edge TLS, upstream HTTP"]
      A1["Client"] -->|"TLS"| A2["Gateway: decrypt"]
      A2 -->|"HTTP plaintext"| A3["Backend"]
    end
    subgraph B["Mô hình B: TLS re-encryption"]
      B1["Client"] -->|"TLS 1"| B2["Gateway: decrypt / validate"]
      B2 -->|"TLS 2"| B3["Backend: decrypt"]
    end
    subgraph C["Mô hình C: passthrough"]
      C1["Client"] -->|"TLS session passes through proxy"| C2["L4 proxy"]
      C2 -->|"Protected TLS bytes"| C3["Backend: decrypt"]
    end
```

Chọn mô hình theo nhu cầu định tuyến, observability, bảo mật và performance. **Mô hình A** có một chặng plaintext có thể chấp nhận hoặc không tùy chính sách/threat model; đối với dữ liệu nhạy cảm và mạng chia sẻ, cần đánh giá kỹ. **Mô hình B** cần xác minh chứng chỉ cả hai kênh. **Mô hình C** giảm điểm giải mã tại proxy nhưng một số tính năng L7 cần xử lý ở backend hoặc nơi khác.

### 7.2. Ingress và reverse proxy

Đối với `browser → ingress` cần:

- Chứng chỉ hợp lệ cho hostname công khai.
- Không cho client downgrading trái chính sách.
- Chuyển hướng HTTP → HTTPS khi phù hợp, tránh gửi dữ liệu nhạy cảm qua HTTP ban đầu.
- Thiết lập HSTS cho domain được quản trị và có kế hoạch triển khai.
- Bảo vệ cookies và session tokens.
- Đảm bảo proxy không ghi request body/Authorization không cần.

Đối với `ingress → Spring Boot` cần:

- Chọn TLS/mTLS theo threat model và policy.
- Xác minh upstream certificate/identity (không chỉ “scheme https”).
- Giới hạn network path và identity của ingress.
- Không cho một direct HTTP endpoint mở ngoài vùng đã thiết kế.

### 7.3. HTTPS → HTTP ở proxy không bị sửa chỉ bằng HSTS

HSTS hướng dẫn **browser** sử dụng HTTPS cho host tương ứng; nó không quyết định reverse proxy phải dùng TLS để kết nối tới upstream. Không đánh đồng HSTS với “TLS end-to-end”.

### 7.4. X-Forwarded-Proto và trust proxy headers

Khi TLS được terminate tại proxy, Spring Boot có thể nhận HTTP và cần biết request gốc là HTTPS để tạo redirect/link/cookie đúng. Các headers như `Forwarded` hoặc `X-Forwarded-Proto` có thể phục vụ mục đích này, nhưng **không được tin dữ liệu do client ngoài trực tiếp tự gửi**.

Cần:

1. Chỉ chấp nhận forwarded headers từ proxy tin cậy.
2. Chặn hoặc ghi đè headers untrusted ở ingress.
3. Cấu hình framework phù hợp triển khai.
4. Không sử dụng header do caller kiểm soát như bằng chứng kết nối upstream an toàn.

### 7.5. CDN và origin

Một trang HTTPS có thể được CDN phục vụ, nhưng CDN → origin có thể bị cấu hình HTTP hoặc không xác minh origin certificate. Đối với dữ liệu nhạy cảm:

- Xác định mode của CDN và origin scheme.
- Bật TLS tới origin và **xác minh** cert/hostname nếu sản phẩm hỗ trợ.
- Bảo vệ origin khỏi đường truy cập không qua kiểm soát bắt buộc.
- Không cache response cá nhân vào shared public cache.
- Dùng cache key và response headers phù hợp.
- Không cho CDN/access logs ghi signed URLs hoặc credentials ở vùng rộng.

TLS tới origin không tự đảm bảo CDN cache đúng audience, nhưng là một điều kiện quan trọng của bảo vệ đường truyền.

### 7.6. Service mesh và sidecars

Trong service mesh, một sidecar có thể thiết lập mTLS với sidecar khác, trong khi application → sidecar dùng một kết nối local khác. Vì vậy:

- Xác định encryption boundary thực tế.
- Kiểm tra workload identity, trust domain và policy mTLS `STRICT` hay tương đương.
- Đảm bảo không có đường bypass qua port/protocol khác.
- Kiểm tra lộ plaintext trong host, proxy buffers, logs và debug.
- Quản trị vòng đời cert của proxy và rotation.

Không kết luận “mesh mTLS enabled” = tất cả lưu lượng và dữ liệu đều an toàn; còn cần app authz và đúng phạm vi dữ liệu.

## 8. Chứng chỉ, CA và vòng đời khóa

### 8.1. Certificate lifecycle là một quy trình vận hành

```mermaid
flowchart LR
    REQ["Request identity / cert issuance"]
    VERIFY["Validate name, owner, purpose"]
    ISSUE["Issue from trusted CA"]
    STORE["Protect private key and chain"]
    DEPLOY["Deploy to endpoint"]
    TEST["Verify trust/hostname/handshake"]
    MON["Monitor expiry and anomalies"]
    ROT["Renew/rotate with overlap"]
    RET["Retire/revoke old identity"]
    REQ --> VERIFY --> ISSUE --> STORE --> DEPLOY --> TEST --> MON --> ROT --> RET
```

Cần owner và trách nhiệm rõ cho certificate, truststore, intermediate chains, reload/restart semantics và failure recovery.

### 8.2. Public CA và private CA

| Loại | Phù hợp điển hình | Điều cần kiểm soát |
| --- | --- | --- |
| Public CA | HTTPS website/app công khai | DNS name, issuance, renew, public trust |
| Private/internal CA | Workload/mTLS trong tổ chức | Trust distribution, CA protection, issuance policy |
| Managed service certificate | Cloud load balancer hoặc dịch vụ được quản trị | Ownership, validation, rotation/renew status |

Không nên dùng self-signed leaf certificate kèm `trust-all` cho production. Nếu dùng self-signed hoặc private trust trong môi trường kiểm thử/đặc thù, cần **pin/trust chính xác** và quản lý vòng đời tương ứng.

### 8.3. Quản lý khóa riêng

- Không commit private keys vào Git.
- Không in PEM private key vào log, ticket hoặc chat.
- Hạn chế read access tới keystore/secret volume.
- Dùng secret manager/KMS/HSM khi phù hợp với quy mô và chính sách.
- Không chia sẻ một server private key cho mọi môi trường.
- Có lịch rotation và quy trình ứng phó khi key compromise.
- Xóa bản key không cần trong backup, artifact, CI cache theo retention phù hợp.

**Key management** khác với transport policy: biết “TLS đang chạy” chưa đủ nếu private key bị copy rộng.

### 8.4. Chứng chỉ hết hạn hoặc sai hostname

Nếu client xác thực đúng, certificate hết hạn, không trusted hoặc SAN sai phải làm kết nối **thất bại**, trừ những ngoại lệ rất đặc biệt có policy và thiết kế riêng. Khi có outage:

1. Kiểm tra hostname và trust root.
2. Kiểm tra chain/intermediate/cert expiration.
3. Kiểm tra thời gian hệ thống và server certificate được phục vụ.
4. Kiểm tra proxy/ingress route phục vụ đúng certificate.
5. Renew/rotate theo quy trình; cập nhật trust hợp lệ nếu CA đã đổi.

**Không sửa bằng cách tắt hostname verification hoặc chấp nhận mọi certificate.**

### 8.5. Certificate revocation không nên được giả định hoàn hảo

Các cơ chế CRL, OCSP, certificate lifetime ngắn và trust updates có đặc tính khác nhau theo client/library, network và policy. Một số client có thể xử lý soft-fail hoặc caching; không tuyên bố **revoke cert tại CA = mọi client ngừng tin ngay lập tức**. Khi có sự cố private key, cần xem những điểm sử dụng cert, rotation và biện pháp chặn/hạn chế phù hợp.

## 9. Spring Boot: bật TLS cho server

### 9.1. Server certificate và private key

Nếu Spring Boot trực tiếp nhận TLS từ client/proxy, server cần chứng chỉ phù hợp với hostname và private key được bảo vệ. Một cách minh họa dùng PKCS#12:

```yaml
# application.yml minh họa cho Spring Boot embedded HTTPS server.
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/learning-server.p12"
    key-store-type: PKCS12
    key-store-password: "${TLS_KEYSTORE_PASSWORD}"
    enabled-protocols:
      - TLSv1.3
      - TLSv1.2
```

Lưu ý:

- `TLS_KEYSTORE_PASSWORD` được cấp từ secret management hoặc cơ chế cấu hình có quyền; không hard-code vào Git.
- File keystore phải được mount an toàn và có quyền đọc tối thiểu cho service.
- Chứng chỉ phải chứa SAN phù hợp với tên backend/client dùng để kết nối.
- Phiên bản Spring Boot, JDK và embedded web server phải thực sự hỗ trợ protocol/cipher được yêu cầu.
- Khi có reverse proxy, phải xác định port TLS nào là **backend port** và ai xác minh chứng chỉ.
- Phải thử đường truy cập **đúng hostname và entrypoint** chứ không chỉ kiểm tra port mở.

Một số triển khai dùng Spring Boot SSL bundles hoặc quản lý TLS tại ingress/service mesh; ví dụ trên không là hướng dẫn duy nhất và cần điều chỉnh theo phiên bản đang dùng.

### 9.2. Khi Spring Boot chạy sau reverse proxy

Hai tình huống:

1. **Gateway terminate TLS, Spring Boot nhận HTTP**: chỉ bảo vệ chặng client→gateway. Phải đánh giá chặng upstream theo threat model, network boundary và policy.
2. **Gateway terminate và thiết lập TLS lại tới Spring Boot**: cần cấu hình server SSL ở backend, gateway tin đúng CA, kiểm tra hostname và hạn chế các đường HTTP bypass.

Không được kết luận cấu hình Spring Boot không có `server.ssl` là lỗi nếu hệ thống triển khai TLS hoàn toàn tại sidecar/ingress **và** đường nội bộ đã được thiết kế/bảo vệ phù hợp. Cũng không được suy luận mọi chặng an toàn chỉ vì public URL chạy HTTPS.

### 9.3. Bật client certificate authentication cho server mTLS

Với kết nối mà policy yêu cầu mTLS, ví dụ cấu hình khái niệm:

```yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: "file:/run/secrets/service-server.p12"
    key-store-type: PKCS12
    key-store-password: "${SERVER_TLS_KEYSTORE_PASSWORD}"
    trust-store: "file:/run/secrets/approved-client-ca.p12"
    trust-store-type: PKCS12
    trust-store-password: "${SERVER_TLS_TRUSTSTORE_PASSWORD}"
    client-auth: need
```

`client-auth: need` yêu cầu client certificate ở lớp TLS trong cấu hình server phù hợp. **Nó không tự gán quyền nghiệp vụ**: server phải ánh xạ và kiểm tra identity certificate từ nguồn tin cậy theo service/purpose/action/data scope, tránh “bất kỳ cert nào do một CA rộng phát hành đều có quyền admin”.

Khi mTLS terminate ở gateway hoặc mesh, application nhận thông tin identity qua cơ chế giao tiếp đáng tin và kiểm tra policy. Không tin header `X-Client-Cert` hoặc `X-Authenticated-User` do client internet tự cung cấp.

### 9.4. HTTP → HTTPS redirect và HSTS

Khi quản lý public website, có thể cấu hình reverse proxy/web layer:

- Redirect từ HTTP sang HTTPS theo lộ trình phù hợp.
- HSTS sau khi xác nhận tất cả endpoints/subdomains trong phạm vi đều hỗ trợ HTTPS.
- Cookie `Secure`, `HttpOnly` và `SameSite` phù hợp với flow.

HSTS `includeSubDomains` hoặc preload có thể làm ảnh hưởng toàn bộ subdomain và khó rollback; không bật chỉ vì muốn “tăng bảo mật” mà không inventory. Redirect cũng không mã hóa request body **đã bị gửi plaintext**; với request nhạy cảm, client phải gọi HTTPS ngay từ đầu.

### 9.5. Không lộ secret qua configuration debugging

Một endpoint quản trị hoặc log startup có thể hiển thị thuộc tính cấu hình. Dù Spring Boot có masking ở một số nơi, không mặc định mọi property/tên file/key đều an toàn để public. Hạn chế actuator/config endpoints theo quyền, không in keystore passwords/private keys hoặc token ra logs.

## 10. Java HTTP client: xác thực server là mặc định cần giữ

### 10.1. Ví dụ Java HttpClient

```java
package com.example.learning.integration;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CourseCatalogClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchCatalog() throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://catalog-api.example.test/public/api/courses"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Catalog API unavailable, status=" + response.statusCode());
        }
        return response.body();
    }
}
```

Địa chỉ `example.test` là placeholder. Java HttpClient dùng cơ chế TLS/trust/hostname verification theo runtime và cấu hình, trừ khi bị **ứng dụng hoặc môi trường thay đổi**. Ví dụ không gắn token nào và không ghi response body vào log. Khi API chứa dữ liệu nhạy cảm, cần thêm authentication/authorization, schema validation và mục đích xử lý.

### 10.2. Đừng biến HTTPS thành fallback HTTP

Anti-pattern:

```text
try https://partner-api...
if certificate_error:
    retry http://partner-api...
```

Lỗi chứng chỉ là tín hiệu cần xử lý về trust/identity. Tự động chuyển sang HTTP có thể làm lộ dữ liệu và che giấu sự cố cấu hình/MITM. Đối với các flow bắt buộc TLS, thiết kế **fail closed** và thông báo lỗi an toàn.

### 10.3. Custom truststore

Khi gọi dịch vụ nội bộ dùng private CA, có thể cần truststore cho đúng CA/chain, được phân phối qua secret/config management. Tránh:

- Nạp cert do bất kỳ client gửi lên vào truststore.
- Trust toàn bộ keystore chứa private keys không cần.
- Thêm wildcard trust không có owner.
- Đổi `https` thành `http` khi một môi trường thiếu CA.
- Ghi raw certificate private key hoặc OAuth token vào debug output.

Cấu hình custom `SSLContext`/trust manager nên tập trung, có review và kiểm thử hostname. **Không viết `X509TrustManager` luôn trả thành công** để vượt lỗi handshake.

### 10.4. Redirect, proxy và host khác

Một client có thể gọi URL HTTPS rồi bị redirect sang host khác hoặc HTTP. Cần kiểm soát:

1. Những redirects nào được phép.
2. Có gửi Authorization/cookie cho host mới không.
3. Destination có nằm trong allowlist và TLS đúng không.
4. Có nguy cơ SSRF/egress tới endpoint không được phê duyệt không.

Trong ví dụ Java trên, redirects bị tắt để caller quyết định rõ. Đây là lựa chọn minh họa, không yêu cầu mọi ứng dụng đều cấm redirect.

### 10.5. mTLS client

Nếu server đòi client certificate, Java client cần **client identity key material** và truststore xác minh server. Không chỉ có `client_certificate` là đủ; server vẫn phải:

- Xác minh certificate chain và identity.
- Ánh xạ identity → service principal.
- Kiểm tra action, resource, tenant, purpose.
- Audit request theo workload identity và hạn token.

Không dùng một client key dùng chung cho mọi service nếu việc tách identity có thể thực hiện theo kiến trúc.

## 11. PostgreSQL/JDBC: mã hóa và xác minh database endpoint

### 11.1. Kết nối DB cũng là một chặng truyền

Ứng dụng có thể dùng HTTPS tới client nhưng giao tiếp plaintext với PostgreSQL. Đối với điểm, email, token tham chiếu hoặc dữ liệu nhạy cảm, cần kiểm tra **client → DB** hoặc **client → connection pooler → DB**.

Ví dụ URL PostgreSQL JDBC:

```properties
spring.datasource.url=jdbc:postgresql://grades-db.internal.example.test:5432/learning?sslmode=verify-full
spring.datasource.username=${APP_DB_USER}
spring.datasource.password=${APP_DB_PASSWORD}
```

Với driver PostgreSQL JDBC, `sslmode=verify-full` hướng tới yêu cầu kết nối TLS cùng xác minh CA và hostname theo cơ chế driver. Phải bảo đảm trust roots/CA đã được cấu hình đúng, DB server trình bày certificate có SAN phù hợp và client không bị cấu hình khác vô hiệu hóa kiểm tra.

### 11.2. So sánh các mức xác minh

| Kiểu kết nối | Rủi ro |
| --- | --- |
| Plaintext/`sslmode=disable` | Không có TLS ở chặng DB |
| TLS nhưng không kiểm tra peer | Mã hóa tới endpoint chưa được xác minh |
| TLS kiểm tra CA nhưng không hostname | Có thể chấp nhận một cert hợp lệ cho host khác |
| TLS kiểm tra CA + hostname | Bảo đảm mạnh hơn về server identity theo trust policy |
| mTLS + DB authorization | Có thêm client identity nhưng vẫn cần DB grants và row/field scope |

Các giá trị option cụ thể phụ thuộc driver và version. Không đưa cấu hình `sslmode=require` vào tài liệu như tương đương `verify-full` trên mọi stack.

### 11.3. Connection pools và sidecar

Giả sử Spring Boot → PgBouncer qua TLS; PgBouncer → PostgreSQL plaintext. Client dùng `verify-full` chỉ xác minh pooler, **không chứng minh chặng phía sau**. Cần xem:

- Inbound TLS của pooler.
- Outbound TLS và certificate verification tới DB.
- Role mapping và secret handling.
- Logs/stats không chứa query hoặc params nhạy cảm quá mức.
- Đường admin/monitoring của pooler.

Tương tự, TLS tới một data proxy không bảo đảm proxy → backend đã mã hóa.

### 11.4. Encrypt không thay least-privilege DB grants

Một principal kết nối DB bằng TLS với quyền `SELECT` toàn bộ hồ sơ vẫn có thể hợp lệ lấy dữ liệu thừa. Giới hạn scope bằng DB permissions/view/row filtering và application authorization, không chỉ bật TLS.

### 11.5. SQL minh họa truy vấn dữ liệu tối thiểu

```sql
SELECT
    course_id,
    COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id;
```

TLS bảo vệ truy vấn và response trên kết nối; SQL giảm dữ liệu đi qua kênh và bị lưu ở consumer. Điều kiện `tenant_id` cần được xác minh từ context đáng tin, không lấy tùy ý từ caller.

## 12. Kafka, message brokers, Redis và cache connections

### 12.1. Message brokers cũng xử lý dữ liệu nhạy cảm

Event `course_completed` có thể chứa `learner_ref`, điểm hoặc metadata cá nhân. Broker bảo vệ bằng TLS/mTLS tùy sản phẩm; cần kiểm tra:

- Producer → broker.
- Broker → broker (nếu cụm có nhiều nodes).
- Broker → consumer.
- Connector → external sink.
- Admin API, schema registry, dead-letter/retry pipelines.

Không đánh dấu “Kafka TLS enabled” và bỏ qua connectors hoặc broker replication plaintext.

### 12.2. Ví dụ Spring Kafka client TLS

```yaml
spring:
  kafka:
    bootstrap-servers: "broker1.internal.example.test:9093"
    properties:
      security.protocol: SSL
      ssl.truststore.type: PKCS12
      ssl.truststore.location: /run/secrets/kafka-trust.p12
      ssl.truststore.password: "${KAFKA_TRUSTSTORE_PASSWORD}"
      ssl.endpoint.identification.algorithm: https
```

Đây là **ví dụ ý tưởng cấu hình**, cần điều chỉnh theo Spring Boot/Kafka client version và cách binding properties. Một số hệ thống dùng SASL_SSL và cơ chế authentication riêng, một số dùng mTLS client keystore, một số dùng custom `SslEngineFactory`/PEM. Đảm bảo option được bind đúng trong môi trường thật và kiểm thử hostname.

### 12.3. SASL không tự đồng nghĩa encryption

SASL là cơ chế authentication; tùy giao thức và mode, nó có thể được kết hợp với TLS. Với Kafka:

- `SSL`: TLS transport, client authentication tùy cấu hình.
- `SASL_SSL`: SASL authentication qua TLS.
- `SASL_PLAINTEXT`: không có TLS transport.

Không chọn `SASL_PLAINTEXT` cho dữ liệu nhạy cảm chỉ vì có username/password; cần bảo vệ thông tin xác thực và payload trên đường truyền.

### 12.4. Redis/Cache

Một Redis server có thể chạy TLS qua endpoint tương ứng (ví dụ `rediss://` cho clients hỗ trợ) hoặc một chặng proxy/mesh. Kiểm tra:

- TLS thực tế, chain và server identity verification.
- Authentication/ACL/command scope.
- TTL và cache dữ liệu cá nhân.
- Có endpoint plaintext song song còn mở không.
- Cache backup và replication cũng được bảo vệ.

**TLS không biến cache thành nơi giữ dữ liệu lâu dài hợp lệ**: retention, eviction, backup và quyền đọc vẫn phải xem riêng.

### 12.5. Dead-letter queue và replay

Một consumer gửi event lỗi vào DLQ qua TLS nhưng để raw payload chứa PII trong DLQ quá lâu vẫn có rủi ro. Review transport và data minimization/retention cho tất cả destinations, kể cả retry, observability và test consumers.

## 13. Object storage, API bên thứ ba và dữ liệu xuất

### 13.1. Bảo vệ cả upload và download

Một hệ thống chứng chỉ có thể có các đường:

- Spring Boot → object storage: upload PDF.
- Browser → signed URL/CDN: download PDF.
- Image/PDF preview service → object storage.
- Backup/replication giữa regions.
- Partner API nhận export.

Mỗi chặng cần được đánh giá theo cơ chế TLS/transport của chính nó. Một upload HTTPS không chứng minh một public object URL khác không tồn tại; một download HTTPS không chứng minh người nhận **được phép xem** nội dung.

### 13.2. Signed URL

Signed/presigned URL thường hoạt động như bearer capability trong một phạm vi và thời hạn: người có URL có thể sử dụng nó nếu không có ràng buộc bổ sung. TLS:

- Bảo vệ URL trên **chặng kết nối** tương ứng.
- Không ngăn user chuyển tiếp URL.
- Không ngăn token query bị ghi vào application logs/analytics/referrer nếu cấu hình sai.
- Không ngăn bản tải được lưu/forward.
- Không tự thu hồi URL trước hạn hoặc hủy object ở origin.

Vì vậy chọn TTL, action scope, nơi gửi, token handling, audit và retention phù hợp. Không gửi signed URL vào log dạng nguyên văn.

### 13.3. Egress policy và đích được phép

Mã hóa thành công tới `https://attacker.example.test` không làm request đó hợp pháp. Nếu một service có quyền đọc hồ sơ và tự gửi raw data tới destination tùy ý, TLS có thể **bảo vệ chính hành vi exfiltration** khỏi người quan sát mạng.

Chính sách cần:

- Destination allowlist/approved partner endpoint.
- Authenticated peer/hostname validation.
- Data categories và output contract tối thiểu.
- Quyền export và business purpose.
- Kiểm tra HTTP redirects và DNS/egress constraints khi cần.
- Logs/audit metadata và retention.

### 13.4. Vendor TLS termination và onward transfer

Khi dữ liệu đi tới SaaS/processor:

1. Xác định endpoint của vendor và chứng chỉ tin cậy.
2. Kiểm tra authentication/authorization và phạm vi API.
3. Xác định vendor có chuyển tiếp tới subprocessors hoặc hệ thống khác không theo hợp đồng/căn cứ.
4. Đánh giá nơi lưu/copies/retention, không chỉ đường truyền.
5. Kiểm tra cách vendor ghi access logs/headers.

Transport security là một phần của **third-party data handling**, không phải toàn bộ chứng minh về quyền riêng tư.

### 13.5. Kết nối tới kho backup và replica

Một snapshot được mã hóa at rest vẫn có thể được copy qua một giao thức không bảo vệ transport. Với backup/restore cần đánh giá **đường truyền nội dung, đường control plane, service account, nơi giải mã và các chặng đồng bộ**. Quyền restore có thể cấp đường đọc dữ liệu nhiều hơn ứng dụng; TLS không thay least privilege hay retention.

## 14. Authentication, authorization và mTLS identity

### 14.1. Kênh an toàn khác quyền nghiệp vụ

Một workload có certificate hợp lệ chỉ chứng minh nó sở hữu identity được cấp theo PKI và trust policy. Để đọc `assessment_results`, server vẫn cần đánh giá:

```text
verified_service_identity
  + approved_purpose
  + requested_action (READ/EXPORT/UPDATE)
  + resource classification
  + tenant/course/record/field scope
  + context (environment, time, request)
  = application authorization decision
```

Nếu một CA nội bộ phát cert cho nhiều service, không thể cho tất cả service trong CA quyền superuser DB chỉ vì mTLS handshake thành công.

### 14.2. Session cookie, bearer token và OAuth

Bearer tokens truyền qua HTTPS giảm nguy cơ bị đọc trên mạng nhưng:

- Token lộ trong JS/log/repo vẫn bị lạm dụng.
- Token không tự có scope tối thiểu.
- Một token có thể được replay trong hạn nếu không có ràng buộc bổ sung.
- Refresh tokens hoặc API keys có lifecycle/rotation riêng.

Kết hợp TLS với token audience, scopes, expiry, issuer validation, access policy và secure storage. Không gửi token qua URL query nếu có lựa chọn phù hợp hơn; hạn chế leakage trong referrer/log/browser history.

### 14.3. mTLS và token không loại trừ nhau

mTLS có thể xác thực service/workload, trong khi application token hoặc chính sách ABAC xác định user và request scope. Hai lớp có mục đích riêng. Nếu dùng token binding/holder-of-key hoặc sender-constrained tokens, phải đối chiếu khả năng của hệ thống và cách xác minh, không tự giả định mọi bearer token được gắn với mTLS session.

### 14.4. Certificate identity mapping

Không dùng:

```text
if certificate_is_trusted_by_any_internal_ca:
    authorize_admin = true
```

Thay bằng mapping có kiểm soát từ certificate/workload identity tới principal, rồi thực thi action/resource policy. Danh tính service cần được quản trị khi workload bị thay thế, chuyển môi trường, hết purpose hoặc certificate bị rotate.

### 14.5. Kết nối đã có TLS không đồng nghĩa cả luồng xử lý có quyền

Với một request từ service báo cáo:

1. Sidecar xác thực certificate workload.
2. API gateway xác minh token/audience hoặc metadata đáng tin.
3. Service policy xác minh `purpose=completion_summary_reporting`.
4. Repository chỉ chọn rows/columns được phép.
5. Response chỉ chứa số liệu cần thiết.
6. Logs không sao chép thông tin nhạy cảm.

Mỗi bước là lớp riêng; nếu bỏ bước 4, mTLS không tự ngăn `SELECT *`.

## 15. Browser/mobile: redirects, cookies và mixed content

### 15.1. Mixed content

Một trang HTTPS tải script hoặc form/action qua HTTP có thể tạo rủi ro, dù trang gốc dùng TLS. Browser hiện đại chặn hoặc nâng cấp nhiều loại mixed content, nhưng không lấy trình duyệt làm cơ chế kiểm soát duy nhất.

Rà soát:

- Scripts, CSS, images, video và iframe.
- Form submission action.
- API/XHR/fetch/WebSocket endpoints.
- Service worker, third-party SDK.
- Các URL được sinh từ configuration.

Trong ứng dụng web, tránh HTTP resources nhạy cảm và không đưa session tokens vào endpoint plaintext.

### 15.2. HSTS không phải authorization

HSTS giúp browser ưu tiên HTTPS theo policy của host. Nó không bảo vệ:

- SQL/query của backend tới database.
- Chặng HTTP gateway → service.
- Service account credentials.
- Public access sai ở object storage.
- XSS/CSRF/IDOR ở ứng dụng.

Chỉ định HSTS scope sau khi kiểm tra các subdomain và có kế hoạch rollback theo đặc tính trình duyệt.

### 15.3. Cookies

| Attribute | Vai trò |
| --- | --- |
| `Secure` | Cookie chỉ được gửi qua secure transport theo mô hình browser |
| `HttpOnly` | Giảm khả năng JS truy cập cookie, không ngăn mọi XSS |
| `SameSite` | Kiểm soát một số trường hợp gửi cookie cross-site; hỗ trợ chống CSRF |
| `Domain/Path` | Giới hạn phạm vi gửi cookie; cần thiết kế tránh chia sẻ rộng |

TLS không thay CSRF protection, session handling, token rotation và kiểm soát user authorization.

### 15.4. Ứng dụng mobile

Ứng dụng mobile cần:

- Kiểm tra TLS server certificate và hostname với truststore đúng.
- Không bật cơ chế bypass certificate để debug trong production.
- Giới hạn dữ liệu nhạy cảm ở request/response và thiết bị.
- Cân nhắc pinning khi threat model và chiến lược rotation đáp ứng.
- Kiểm tra backend redirects/proxies, session/key storage trên client.

Certificate pinning có thể tăng khả năng phát hiện một số thay đổi trust không mong muốn, nhưng có rủi ro outage nếu rotate cert/CA không chuẩn bị; không xem pinning là yêu cầu phổ quát cho mọi app.

### 15.5. Proxy kiểm thử và TLS interception

Trong môi trường kiểm thử được cho phép, một TLS-intercepting proxy có thể giúp xem request phục vụ QA. Nó được **thiết kế để giải mã**, nên payload và credentials trong proxy/log cần cùng chính sách bảo vệ và retention như dữ liệu gốc.

Không để chứng chỉ interception CA của môi trường test được tin ở production một cách không kiểm soát.

## 16. Data minimization, classification và endpoint security

### 16.1. TLS không giảm lượng dữ liệu truyền

Giả sử endpoint HTTPS trả:

```json
{
  "learnerRef": "L-101",
  "courseId": "C-07",
  "completed": true,
  "personalEmail": "learner@example.test",
  "phone": "TEST-ONLY",
  "identityDocumentRef": "PRIVATE-DOC-001",
  "supportNotes": "PRIVATE-TEST-DATA"
}
```

Nếu người nhận chỉ cần `completed` và `courseId`, việc thêm email/phone/chứng từ **không được biện minh bởi TLS**. Dữ liệu thừa sẽ tồn tại ở client, browser dev tools, API gateway, cache hoặc telemetry sau giải mã.

### 16.2. Tối thiểu hóa từng đường truyền

| Luồng | Dữ liệu cần | Không nên tự gửi |
| --- | --- | --- |
| Public course catalog | Tên khóa, lịch, mô tả công khai | Hồ sơ học viên, ghi chú nội bộ |
| Learner dashboard | Tiến độ của chính học viên | Điểm/tài khoản của lớp khác |
| Reporting aggregate | Course/period/count | Email, phone, bản ghi xác minh |
| Support diagnosis | Request ref, safe error code, trạng thái | Password, raw token, toàn request body |
| Security audit | Actor/action/resource/time/outcome | Raw payload hoặc secret trừ trường hợp có căn cứ riêng |
| Backup/restore metadata | Snapshot ref, scope, policy, status | Toàn plaintext database vào ticket |
| Certificate verification | Thuộc tính cần cho xác thực chứng chỉ | Full profile ngoài mục đích |

### 16.3. Dữ liệu nhạy cảm ở điểm terminate

Khi TLS terminate:

- Web server/ingress có thể thấy request.
- Application có thể parse JSON/file.
- Reverse proxy có thể buffer body.
- Traces có thể ghi headers/URI.
- APM agent có thể lấy query/response attributes.

**Mã hóa đường truyền bảo vệ đoạn giữa endpoints**, không làm plaintext biến mất khỏi bộ nhớ/buffer ở điểm xử lý. Quản lý log retention, proxy buffer, core dump, temporary files và quyền debug cần tương xứng classification.

### 16.4. Privacy-preserving observability

Thay vì log request body:

```json
{
  "eventType": "outbound_tls_request",
  "flowRef": "assessment-service-to-grade-db",
  "destinationRef": "grade-db-prod",
  "tlsPolicyRef": "internal-confidential-flow-v2",
  "peerValidation": "PASSED",
  "connectionOutcome": "SUCCESS",
  "observedAt": "2026-11-30T04:00:00Z"
}
```

Event là **minh họa**, không khẳng định backend có sẵn trường `peerValidation`. Nếu thu telemetry này, cần nguồn đáng tin và không mặc định thành công trên một connection áp cho mọi route/connections sau đó. Không log raw URL có query token, private key, password hoặc nội dung bài nộp.

### 16.5. Encryption và retention là hai kiểm soát độc lập

Một dữ liệu đã mã hóa trên đường truyền vẫn có thể phải xóa khi hết purpose. Encryption không thay delete, anonymization, update label hoặc kiểm soát bản sao. Khi dữ liệu đã được tải bởi đối tác qua HTTPS, bản tải có lifecycle riêng và có thể ngoài phạm vi kiểm soát trực tiếp.

## 17. Kiểm thử TLS: cần xác minh từng chặng

### 17.1. Kiểm tra một hostname public

Trong môi trường và domain được phép kiểm thử:

```bash
# Không dùng -k hoặc --insecure.
curl --verbose --fail --proto '=https' \
  --tlsv1.2 https://api.example.test/health
```

Ví dụ lệnh mang tính minh họa. `--tlsv1.2` của curl là **phiên bản tối thiểu** theo cách hỗ trợ của curl, không chứng minh phiên đã thương lượng chính xác TLS 1.2; có thể dùng TLS 1.3. Quan sát output protocol, certificate validation, hostname và HTTP response. Không gửi dữ liệu thật nhạy cảm trong lệnh kiểm tra chỉ để test kết nối.

Để kiểm tra chứng chỉ/trust của một TLS server với OpenSSL trong phạm vi có quyền:

```bash
openssl s_client -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error
```

Không dùng một output `CONNECTED` làm kết luận hoàn chỉnh nếu lỗi chain/hostname hoặc nếu nhiều routes/CDN edges có certificate khác nhau. Các option và khả năng hỗ trợ tùy phiên bản OpenSSL; client dùng thực tế có thể có truststore/hostname policy khác.

### 17.2. Kiểm tra kết nối DB bằng driver thật

Không đủ khi ping port `5432`. Cần:

1. Dùng JDBC driver và URL đúng như application sẽ dùng.
2. Kiểm tra policy bắt buộc TLS, trust roots và hostname.
3. Chứng minh certificate sai/hostname sai bị từ chối.
4. Kiểm tra DB proxy/pooler và chặng downstream riêng.
5. Xác minh service account vẫn chỉ có quyền truy vấn cần thiết.

Một chỉ số server nói kết nối dùng TLS có thể hỗ trợ kiểm chứng, nhưng cần đảm bảo đó chính là **session của job/route đang xét**.

### 17.3. Kiểm tra mTLS

Ma trận tối thiểu:

| Client | TLS certificate | Scope/service identity | Kỳ vọng |
| --- | --- | --- | --- |
| Workload được phê duyệt | Hợp lệ và đúng identity | Đúng purpose/action | Handshake thành công, action hợp lệ được phép |
| Workload được phê duyệt | Hợp lệ | Hành động ngoài scope | Handshake có thể thành công, API phải từ chối |
| Client lạ | Không có cert khi mTLS bắt buộc | Không xác minh | Handshake bị từ chối |
| Client lạ | Cert do CA không tin | Không hợp lệ | Handshake bị từ chối |
| Client có cert đúng | Cert hết hạn/thu hồi theo policy | Không đáp ứng trust | Từ chối theo cơ chế kiểm chứng được thiết kế |
| Actor khác dùng cert cũ | Identity/cert không còn hợp lệ | Role bị thu hồi | Không truy cập dữ liệu cấm |

**Không dùng chính chứng chỉ CA production hoặc private keys thật** trong fixture test không được bảo vệ.

### 17.4. Kiểm tra chặng plaintext ngoài ý muốn

Với sự đồng ý và phạm vi của hệ thống, dùng cấu hình proxy/mesh/network policies và traffic-level observation để kiểm tra:

- Có listener HTTP plaintext song song không?
- Upstream config có URL `http://` không?
- Có chặng TLS được terminate nhưng không re-encrypt không?
- Kết nối broker replication hoặc DB pooler có plaintext không?
- Internal debug endpoint bị public bypass ingress không?
- Load balancer có mode origin TLS “không xác minh chứng chỉ” không?

Không thu thập payload nhạy cảm từ mạng production nếu chỉ cần xác minh thông số TLS. Thường có thể dùng test connection và telemetry về negotiated protocol thay vì packet capture chứa dữ liệu cá nhân.

### 17.5. Negative test phải fail closed

Các tình huống nên thử trên môi trường có quyền:

- Certificate hết hạn.
- SAN/hostname không khớp.
- Root CA không tin.
- Server chỉ hỗ trợ protocol cũ ngoài policy.
- Server yêu cầu client cert nhưng client không có.
- Proxy cố chuyển upstream HTTPS thành HTTP khi policy chặn.
- Request redirect tới HTTP hoặc host chưa duyệt.
- Truststore bị rotate sai/certificate chain thiếu.

Kỳ vọng hệ thống **không tự bỏ qua xác minh peer hoặc plaintext fallback**. Có thể trả lỗi cấu hình an toàn và tạo alert; không log credentials hoặc raw payload trong exception.

### 17.6. Positive test quan trọng không kém

Sau khi tăng mức bảo vệ, cần xác minh:

- Web/mobile hợp lệ vẫn đăng nhập và tải tài liệu được phép.
- Các service được phê duyệt vẫn giao tiếp qua mTLS.
- PostgreSQL queries trong tenant/field scope hợp lệ vẫn chạy.
- Event pipeline vẫn phát/tiêu thụ đúng sự kiện.
- Certificate rotation không gây interruption vượt kế hoạch.
- Partner integration vẫn dùng đúng host/trust và chỉ chuyển dữ liệu được phép.

Chỉ có negative test mà nghiệp vụ ngừng hoạt động không phải triển khai hoàn chỉnh.

## 18. Quan sát, chứng cứ và giám sát transport

### 18.1. Chỉ số hữu ích

| Metric/signal | Công dụng | Điểm mù |
| --- | --- | --- |
| `tls_handshake_failures` | Phát hiện lỗi protocol/cert | Lỗi có thể do client cũ hoặc tấn công, cần phân loại |
| `certificate_days_to_expiry` | Chủ động renew | Có thể chỉ giám sát một endpoint/CDN edge |
| `minimum_tls_version_policy_coverage` | Phạm vi áp policy | Chưa chứng minh negotiated versions từng route |
| `hostname_validation_enforced` | Đảm bảo peer identity | Phải kiểm chứng ở client/runtime thật |
| `plaintext_listener_count` | Phát hiện đường bypass | Inventory có thể chưa đủ |
| `mtls_active_workloads` | Bao phủ service identities | Không thay authorization audit |
| `tls_upstream_verification_failures` | Phát hiện proxy→backend trust issues | Không nói gì về app log/copies |
| `unexpected_http_redirects` | Dò downgrade/unsafe redirect | HTTP 301 không hẳn là rò nếu không gửi dữ liệu |
| `cert_rotation_overdue` | Key/cert hygiene | Không xác nhận cert đã bị lộ |
| `unprotected_data_flows` | Ưu tiên khắc phục theo nhãn | Phải có data flow inventory đúng |
| `tls_config_drift` | Phát hiện cấu hình thay ngoài quy trình | Source of truth có thể lỗi/thất lạc |

### 18.2. Bằng chứng nên mô tả đúng chặng

```yaml
transport_verification_evidence:
  flow_ref: assessment-api-to-grade-db
  check_ref: TLS-CHECK-2026-017
  source_ref: assessment-service-prod
  destination_ref: grade-postgres-prod
  route_version_ref: grade-db-route-v4
  tested_at: "2026-11-30T06:00:00Z"
  protocol_result: "TLS_NEGOTIATED"
  peer_identity_result: "HOSTNAME_AND_TRUST_PASSED"
  application_action_result: "AUTHORIZED_QUERY_SUCCEEDED"
  invalid_peer_negative_test: "REJECTED_IN_APPROVED_TEST"
  downstream_hop_ref: none
  data_categories: [assessment_results]
  evidence_access: restricted
  next_review_trigger: certificate_or_route_change
```

Đây là evidence mẫu, không phải log tự sinh từ JDBC. Nếu có pooler ở giữa, `downstream_hop_ref` không thể để `none`; cần thêm một kết quả kiểm tra riêng cho pooler→DB. Dữ liệu audit phải có nguồn đáng tin, quyền xem và retention riêng.

### 18.3. Không ghi raw TLS session secrets

Trong một số môi trường debug, có thể tạo SSL session key logs hoặc packet capture để giải mã traffic phục vụ điều tra. Những tệp này có khả năng làm mất tính bí mật của nội dung đã capture, nên **phải được bảo vệ như dữ liệu rất nhạy cảm, giới hạn người xem và xóa theo quy trình**. Không đưa chúng vào CI artifacts/public tickets.

### 18.4. Cảnh báo certificate sắp hết hạn

Một hệ thống quản trị certificate nên:

1. Biết domain/service/owner sử dụng certificate.
2. Theo dõi expiry của leaf và intermediate/CA liên quan.
3. Có cách renew/deploy trước hạn với cơ chế rollback.
4. Kiểm tra server đang thật sự phục vụ cert mới.
5. Có ứng phó khi cert hết hạn hoặc CA đổi bất thường.

Không chỉ gửi một email rồi mặc định certificate tự động được rotate.

## 19. Những hiểu lầm và anti-pattern phổ biến

| Anti-pattern | Vấn đề | Thiết kế phù hợp |
| --- | --- | --- |
| “Trang có HTTPS nên toàn hệ thống đã được mã hóa” | Chưa kiểm tra ingress→app, app→DB, broker, vendor | Kiểm kê và xác minh từng chặng |
| “Đường nội bộ không cần TLS” | Mạng/host/workload có thể bị quan sát hoặc chiếm quyền | Đánh giá threat model, policy và ranh giới mạng |
| `verify=false` hoặc `trustAll` | Mã hóa tới peer chưa được xác minh | Sửa CA chain/hostname/truststore đúng |
| Chứng chỉ hợp lệ cho host khác | Có thể bị xác nhận sai danh tính | Hostname/SAN verification |
| Chỉ kiểm tra trust CA, bỏ hostname | Cert do cùng CA phát hành vẫn không chứng minh đúng server | Bật đủ CA + hostname checks |
| Đặt certificate và private key trong Git | Private key có thể bị lộ/lưu lịch sử | Secret management và rotation |
| Dùng một key chung cho nhiều môi trường | Tăng phạm vi ảnh hưởng khi key lộ | Tách identity và key lifecycle |
| Gateway terminate TLS rồi upstream plaintext không kiểm soát | Chặng plaintext có nguy cơ lộ | Re-encrypt hoặc kiểm soát riêng có căn cứ |
| mTLS cert từ CA nội bộ = admin | Authentication bị nhầm thành authorization | Mapped identity + policy theo action/resource |
| Có VPN nên không cần authn/authz service | VPN chỉ xử lý một lớp mạng | Identity, TLS và least privilege theo risk |
| Bật HSTS là DB đã được bảo vệ | HSTS chỉ hướng dẫn browser | Cấu hình TLS cho từng downstream client |
| Dùng HTTPS rồi trả toàn entity | Data minimization và authorization bị bỏ qua | Output schema/field/row contract |
| HTTPS tới URL tùy ý | Có thể exfiltration được mã hóa | Egress allowlist/purpose/export approval |
| CDN HTTPS chỉ tới client | CDN→origin có thể insecure | Origin TLS và peer verification |
| Mesh mTLS nhưng có port bypass | Không phải toàn traffic qua mesh | Network policy/traffic routing verification |
| Dùng SASL mà không TLS | Credentials/payload có thể lộ | SASL_SSL hoặc bảo vệ phù hợp |
| JDBC `sslmode=require` coi là đủ danh tính | Tùy driver có thể không kiểm tra hostname | Verify-full/trust semantics của driver |
| Xóa certificate cũ mà không kiểm tra active clients | Gây outage | Rotation có overlap, observability và rollback |
| Log signed URL/cookie/Authorization | Tạo bản sao credentials | Safe structured logging |
| TLS 1.3 nghĩa là không có replay | 0-RTT khi bật có đặc tính replay | Chặn/kiểm soát early data cho action nhạy cảm |
| TLS encryption đồng nghĩa dữ liệu đã xóa | Dữ liệu tại endpoints/copies vẫn tồn tại | Retention và data lineage riêng |
| Chỉ kiểm tra handshake thành công | Peer có thể sai, policy có thể thiếu | Negative tests cho trust, hostname và scope |
| Chỉ kiểm tra một public hostname | Để sót internal API/DR/staging/vendor | Flow inventory và test theo đường thực |

### 19.1. “Encrypted” phải đi kèm câu hỏi “encrypted between what and what?”

Một audit statement tốt:

> “Kênh từ `assessment-service` đến `grades-db` sử dụng TLS với chain và hostname verification tại JDBC client, đã kiểm tra ở endpoint thực và tại mốc phiên bản cấu hình này.”

Một statement chưa đủ:

> “Hệ thống đã bật encryption.”

Độ chính xác của phát biểu có tác động tới review, incident response và khả năng phát hiện đường lộ.

### 19.2. Cipher mạnh không sửa được trust sai

Ngay cả cipher AEAD hiện đại không ngăn một man-in-the-middle có certificate được client chấp nhận sai vì trust-all. Khi đó attacker có thể làm endpoint TLS thực sự, giải mã và chuyển tiếp dữ liệu. Vì thế **peer authentication** và **certificate validation** phải được kiểm thử độc lập với protocol/cipher.

### 19.3. Không tự tin vào một checkbox trên cloud console

Nhãn như “Require TLS” có thể:

- Áp cho frontend nhưng không phải upstream.
- Áp cho một listener nhưng còn port khác.
- Không áp cho broker-to-broker traffic.
- Không cấu hình đúng hostname verification ở client.
- Không áp cho region/backup/DR.

Chỉ kết luận về những đường đã được xác minh bằng cấu hình và test thực tế.

## 20. Rotation, hết hạn và sự cố liên quan chứng chỉ

### 20.1. Một kế hoạch rotation phải có thứ tự

Đối với server certificate:

1. Inventory hostname, route, owner, trust anchors và các clients.
2. Tạo/nhận chứng chỉ mới có SAN/usage phù hợp.
3. Bảo vệ private key mới bằng secret management.
4. Cập nhật server/ingress theo kế hoạch triển khai.
5. Xác minh clients qua đường kết nối thực tế.
6. Kiểm tra lỗi handshake, latency và authentication failures.
7. Chỉ retire key/certificate cũ khi giai đoạn chuyển đổi đạt điều kiện.
8. Xử lý các bản sao key cũ đúng lifecycle.

Không hard-code certificate fingerprint trong client mà không có chiến lược rotation khi chọn certificate pinning.

### 20.2. Đổi private CA hoặc trust anchor

Quy trình phức tạp hơn vì cả server và clients có thể cần thay. Có thể cần **giai đoạn tin cả CA cũ và CA mới được phê duyệt** để tránh downtime, nhưng giới hạn thời gian/trust scope và thu hồi CA cũ sau khi kết thúc. Không thêm CA mới rộng không có identity governance chỉ để “kết nối chạy”.

### 20.3. Khi private key nghi bị lộ

Ưu tiên:

- Đánh giá key nào, cert nào, hostname và endpoints liên quan.
- Hạn chế tiếp tục sử dụng key theo incident procedure.
- Phát hành/thay thế certificate và key, cập nhật trust/revocation thích hợp.
- Kiểm tra bản sao trong repo, CI, secret volumes, backups, logs.
- Đánh giá khả năng impersonation hoặc traffic interception trong phạm vi có bằng chứng.
- Review nguyên nhân, owner, permissions, key distribution và monitoring.

**Lộ private key không chứng minh mọi phiên TLS quá khứ bị giải mã**, đặc biệt khi dùng key exchange có forward secrecy, nhưng vẫn là sự cố nghiêm trọng. Không đưa private key hoặc packet capture giải mã ra kênh báo cáo rộng.

### 20.4. Certificate hết hạn gây outage

Một trường hợp thường gặp: renew thành công tại secret store nhưng ingress vẫn phục vụ cert cũ do không reload. Cần:

1. Kiểm tra certificate thực sự được phục vụ theo SNI/host.
2. Xác minh intermediate chain.
3. Kiểm tra route của từng edge/region.
4. Kiểm tra refresh/reload và pod rollout.
5. Giữ nguyên hostname verification; không yêu cầu clients tắt.
6. Cập nhật alert/rotation tests để ngăn lặp lại.

### 20.5. API mTLS service không còn owner

Khi workload bị loại bỏ, certificate và các trust/role grants có thể còn. Reviewer cần đóng vòng đời:

- Deactivate/revoke certificates khi phù hợp.
- Loại identity khỏi authorization policy.
- Hạn chế service account/cloud trust.
- Xác minh không còn active sessions hoặc alternate credentials.
- Xử lý dữ liệu, logs, exports từng tạo theo retention riêng.

## 21. Kiến trúc tham chiếu theo nhãn dữ liệu

### 21.1. Nguyên tắc “đúng mức bảo vệ theo từng flow”

Không phải mọi luồng đều chứa cùng dữ liệu. Một website public catalog có rủi ro khác luồng nhận giấy tờ xác minh. Có thể thiết kế profile:

| Loại luồng | Ví dụ | Điều kiện kỹ thuật cần review |
| --- | --- | --- |
| Public browsing | Public course catalog | HTTPS, certificate, HSTS/cookies tùy flow |
| Authenticated application | Dashboard học viên | HTTPS, session protection, resource authorization |
| Confidential service→DB | Điểm và liên hệ | TLS peer verification, DB least privilege, scoped query |
| Restricted document transfer | Hồ sơ xác minh | TLS/mTLS hoặc tương đương theo thiết kế, recipient identity, minimal file scope |
| Service-to-service event | Completion event | TLS/mTLS hoặc broker protocol phù hợp, ACL/topic scope, no raw PII dư |
| Security audit transport | Security events | Authenticated secure transport, log minimization và integrity |
| Backup/DR transfer | Backup hoặc snapshot | Secure transport, backup access/restore policies, retention |
| Third-party report | CSV tổng hợp cho đối tác | HTTPS/TLS xác minh peer + contract/recipient/export control |

Các dòng là **baseline định hướng**, không tự thay chính sách/mức compliance và threat model của hệ thống cụ thể.

### 21.2. Mã hóa không sửa được đường quyền sai

Một tài sản `RESTRICTED` gửi qua mTLS đến một workload `support-debug` vẫn là lỗi nếu workload đó không có purpose/permission xử lý. Thậm chí mTLS có thể tạo niềm tin giả khiến team bỏ kiểm tra field-level ACL.

Ở chiều ngược lại, một endpoint public hợp lệ vẫn cần HTTPS để bảo vệ integrity, ngăn sửa nội dung và hỗ trợ người dùng nhận đúng trang, dù nội dung trang không được coi là bí mật.

### 21.3. Multi-tenant isolation

TLS giữa client và API thường không tự phân biệt tenant A/B. Query scope, token audience, application policy và DB authorization cần bảo đảm không lộ chéo tenant. mTLS workload identity có thể chứng minh service là ai, nhưng request mang user context vẫn cần kiểm tra tenant/record.

### 21.4. Phân quyền cho proxy và certificate management

Người có quyền:

- Sửa TLS termination rules.
- Tắt certificate validation.
- Đọc private key.
- Tạo interception CA.
- Thay CDN origin hoặc route.
- Tải full proxy logs.

đều có khả năng ảnh hưởng tới bí mật hoặc toàn vẹn kênh. Chúng cần **privileged access review**, owner và audit tương xứng, kể cả khi không có role mang tên `ADMIN`.

## 22. Case study: bảo vệ đường truyền cho nền tảng học trực tuyến

### 22.1. Data inventory và business purposes

Nền tảng có các data products:

| Dataset | Nội dung | Nhãn minh họa | Purpose |
| --- | --- | --- | --- |
| `public_course_catalog` | Thông tin tuyển sinh đã duyệt | PUBLIC | Người học tìm khóa |
| `learner_profiles` | Email và thông tin liên hệ | CONFIDENTIAL | Quản lý tài khoản, liên lạc được phép |
| `assessment_results` | Điểm và trạng thái hoàn thành | CONFIDENTIAL | Chấm/hiển thị kết quả |
| `verification_documents` | Hồ sơ xác minh | RESTRICTED | Quy trình xác minh chuyên trách |
| `support_tickets` | Trao đổi/screenshot hỗ trợ | Có thể CONFIDENTIAL | Giải quyết vấn đề hỗ trợ |
| `security_audit` | Actor, event, action, outcome | Theo policy audit | Giám sát/điều tra |
| `completion_summary` | Đếm hoàn thành theo khóa/kỳ | Tùy audience và độ hạt | Báo cáo nghiệp vụ |

### 22.2. Sơ đồ hiện trạng cần xử lý

```mermaid
flowchart LR
    U["Browser"]
    EDGE["Public edge/CDN"]
    IN["Ingress"]
    API["Spring Boot"]
    PG[("PostgreSQL grades")]
    B[("Message broker")]
    STORE[("Certificate bucket")]
    LOG[("Logs/APM")]
    U -->|"HTTPS verified"| EDGE
    EDGE -->|"HTTPS configured"| IN
    IN -->|"HTTP old setting"| API
    API -->|"TLS without hostname check"| PG
    API -->|"Plaintext listener"| B
    API -->|"HTTPS"| STORE
    API -->|"Logs include request body"| LOG
```

Sơ đồ mô tả **tình huống giả lập để thực hành**, không phải sự cố đã quan sát ở hệ thống cụ thể.

### 22.3. Định nghĩa bảo vệ mục tiêu

| Chặng | Mục tiêu | Cách xác minh |
| --- | --- | --- |
| Browser → CDN | HTTPS cert/hostname hợp lệ | Browser/curl test trên public hostname |
| CDN → ingress | TLS đến origin nếu required; kiểm tra peer | Provider config + endpoint verification |
| Ingress → Spring Boot | TLS/mTLS upstream theo policy; hạn đường HTTP khác | Ingress config, backend handshake và bypass test |
| Spring Boot → PostgreSQL | TLS, xác minh CA+hostname | JDBC config/negative cert tests |
| Producer/consumer → broker | TLS/mTLS hoặc SASL_SSL phù hợp | Client/broker listeners, auth và negative tests |
| Spring Boot → object store | HTTPS, đúng identity và action | SDK/client config, upload/download fixtures |
| Browser → signed certificate URL | HTTPS, TTL/link scope | Anonymous/recipient tests theo policy |
| Service → logs/APM | Secure transport, minimal logs | Transport config + canary no-PII test |

### 22.4. Chuyển đổi theo thứ tự rủi ro

1. **Inventory:** làm rõ tất cả listeners, URL/proxies, principal và data categories.
2. **Contain:** nếu đang có đường lộ dữ liệu nhạy cảm hoặc key leak, xử lý theo incident response.
3. **Trust/PKI:** cấp server/mesh/broker certificates, thiết lập CA trust và rotation plan.
4. **Upstream:** chuyển ingress→backend sang kênh được bảo vệ theo policy, kiểm tra server identity.
5. **DB:** bật/ép TLS verification ở JDBC và DB/pooler, tránh `trustAll`.
6. **Broker/cache:** bảo vệ client/broker/broker-to-broker/connector flows.
7. **Third-party:** dùng approved endpoints, TLS identity verification và minimal export contract.
8. **Observability:** bỏ raw credentials/body khỏi logs/APM, bảo vệ session evidence.
9. **Verification:** tích hợp tests và alert cho cert, trust, plaintext fallback.
10. **Lifecycle:** quản trị secret/cert, backups, test, rotation và data retention.

Không triển khai “bật TLS tất cả” trong một lần rồi bỏ qua ảnh hưởng mTLS identities và client trust; cần thử nghiệm compatibility và có rollback được kiểm soát, **không rollback thành trust-all/plaintext cho luồng nhạy cảm**.

### 22.5. Luồng từ học viên xem điểm

```mermaid
sequenceDiagram
    participant U as Learner browser
    participant I as Ingress/API gateway
    participant A as Grade Spring Boot
    participant D as PostgreSQL
    U->>I: HTTPS GET /me/grades + authenticated session
    I->>A: Verified upstream TLS/mTLS
    A->>A: Verify identity + tenant/ownership + purpose
    A->>D: TLS with CA/hostname verification, scoped SELECT
    D-->>A: Only authorized grade fields
    A-->>I: Minimal grade DTO
    I-->>U: HTTPS protected response
```

**Cả bốn yếu tố** cần đúng: kênh, danh tính, quyền theo record và schema kết quả. Nếu chỉ có ba yếu tố đầu mà SQL lấy toàn bộ cột và log raw entity, rủi ro vẫn còn.

### 22.6. Luồng service báo cáo

Mục tiêu là số hoàn thành theo khóa/kỳ. Query minh họa:

```sql
SELECT course_id,
       COUNT(DISTINCT learner_ref) AS completed_count
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND completed = TRUE
  AND finalized = TRUE
GROUP BY course_id;
```

Job dùng JDBC/TLS verified, DB role/view scope hẹp, chỉ gửi aggregate qua HTTPS đến dashboard theo người nhận được phép. Không truyền email/hồ sơ nguồn tới dashboard để “đủ dữ liệu” vì đã có mã hóa.

### 22.7. Kết quả minh họa sau remediation

```yaml
data_flow_verification_summary:
  scope_ref: learning-platform-prod-tls-review
  verified_flows:
    - browser_to_edge
    - edge_to_ingress
    - ingress_to_grade_api
    - grade_api_to_postgres
    - completion_producer_to_broker
    - report_service_to_partner_api
  tests:
    hostname_mismatch_rejected: true
    missing_client_cert_rejected_for_mtls: true
    plaintext_fallback_rejected_on_sensitive_routes: true
    approved_workloads_functional: true
    sensitive_payload_absent_from_general_logs: true
  result: VERIFIED_IN_TESTED_SCOPE
  unresolved:
    - review_separate_backup_replication_route
```

Đây là **kết quả giả lập**, không phải log kiểm thử thật. `VERIFIED_IN_TESTED_SCOPE` không có nghĩa mọi đường truyền đều an toàn; backup replication chưa review phải có owner/next action.

### 22.8. Bài học rút ra

- Public HTTPS chỉ bảo vệ điểm đầu của sơ đồ.
- Certificate verification ở DB quan trọng ngang việc bật TLS.
- mTLS service identity không thay tenant/field authorization.
- Mỗi data product chỉ truyền cột và bản ghi cần thiết.
- Proxy, logs, CDN cache, exports và backups cần kiểm soát riêng.
- Tests phải đi đúng từng route, kể cả negative cases và sau rotation.

## 23. Reverse proxy và infrastructure-as-code

### 23.1. NGINX minh họa TLS frontend và re-encryption

Một reverse proxy có thể nhận HTTPS từ client và dùng TLS để gọi backend. Ví dụ **rút gọn**:

```nginx
server {
    listen 443 ssl;
    server_name learning.example.test;

    ssl_certificate /etc/nginx/tls/public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/public-key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /api/ {
        proxy_pass https://grade-api.internal.example.test:8443;
        proxy_ssl_server_name on;
        proxy_ssl_name grade-api.internal.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/tls/approved-upstream-ca.pem;

        proxy_set_header Host grade-api.internal.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Đây là một mẫu **học tập**, không phải cấu hình NGINX đầy đủ để triển khai production. Thực tế cần kiểm tra version/cipher suite, chain trust, timeout, Host header theo app routing, forwarded headers/real IP trust, buffer/log policies, upstream health, mTLS client cert nếu backend yêu cầu và các route không được liệt kê. Khóa private phải có quyền chặt, không chứa trong repo hoặc cấu hình public.

### 23.2. Vì sao `proxy_ssl_verify on` quan trọng?

Chỉ đổi `proxy_pass http://...` thành `proxy_pass https://...` chưa đủ nếu NGINX không xác minh certificate của upstream theo chính sách. Các thuộc tính `proxy_ssl_server_name` và `proxy_ssl_name` giúp chỉ định hostname khi kết nối/kiểm tra trong trường hợp phù hợp. Cần tin đúng CA, kiểm tra cert của backend và **thử negative case sai hostname** để chứng minh cấu hình đang được dùng thực.

### 23.3. Listener HTTP song song

Nếu proxy còn lắng nghe port 80, phải có chính sách rõ:

- Redirect đúng host/route cho lưu lượng phù hợp.
- Không nhận và xử lý request nhạy cảm qua HTTP.
- Không dùng HTTP route làm đường bypass authn/authz.
- Hạn chế trực tiếp đến backend plaintext port qua network policies.

Một redirect có thể giúp user điều hướng sang HTTPS, nhưng **dữ liệu đã gửi qua plaintext trước redirect không được mã hóa ngược lại**.

### 23.4. IaC controls

Trong Terraform/Helm/Kubernetes manifests hoặc các cấu hình tương đương, có thể kiểm tra:

- Listener nào yêu cầu TLS.
- Origin protocol và peer verification.
- Secret/cert references có owner/lifecycle.
- Môi trường nào bật allow-insecure.
- Có thay đổi policy/lộ port ngoài change review không.
- CI/test có sử dụng credential thật không.
- Có endpoint staging với bản sao production nhưng HTTP/public không.

Policy-as-code và linters hỗ trợ phát hiện drift, không thay **actual-handshake verification** hoặc kiểm soát nghiệp vụ.

### 23.5. Không nhầm encryption ở network với không còn plaintext

Khi ingress và application cùng trên một host, có thể tồn tại loopback HTTP, Unix socket hoặc shared memory. Điều này cần được mô tả đúng trong threat model: **nội dung plaintext vẫn có tại process/buffer**, dù giữa các host sử dụng TLS. Nếu nội dung `RESTRICTED` và yêu cầu bảo vệ endpoint đặc biệt, phải xem thêm process isolation, system access, logs, dumps và quyền sidecar.

## 24. Quy trình review thay đổi TLS có trách nhiệm

### 24.1. Các trigger cần review

- Thay hostname, endpoint, URL scheme hoặc DNS.
- Bật CDN, API gateway, load balancer hoặc service mesh mới.
- Thay truststore/CA, certificate issuance và rotation.
- Cập nhật JDK, Spring Boot, client driver, OpenSSL hoặc proxy.
- Thay broker, PostgreSQL pooler hoặc object storage endpoint.
- Thêm data flow tới partner/vendor.
- Thay classification của dữ liệu qua kênh.
- Đổi cơ chế identity từ mTLS sang bearer hoặc ngược lại.
- Thêm debug tooling, TLS interception hoặc traffic capture.
- Phát hiện `allow-insecure`, plaintext fallback hoặc cert hết hạn.
- Đổi network/namespace/region, expose internal port.

### 24.2. Review form mẫu

```yaml
transport_change_review:
  change_ref: TLS-CHANGE-2026-042
  flow_ref: assessment-api-to-grade-db
  source_owner_ref: assessment-service-owner
  destination_owner_ref: grade-db-owner
  classification: CONFIDENTIAL
  purpose_id: persist_and_query_grades
  prior_route_ref: grade-db-route-v3
  proposed_route_ref: grade-db-route-v4
  transport_mode: TLS_WITH_SERVER_IDENTITY_VERIFICATION
  hostname_validation: REQUIRED
  trust_policy_ref: approved-db-ca-roots-v2
  minimum_protocol_policy_ref: organization-tls-baseline
  credentials_policy_ref: restricted-db-credentials
  data_contract_ref: authorized-grade-access-v2
  evidence_expected:
    - positive_client_connection
    - invalid_hostname_negative_test
    - invalid_trust_negative_test
    - query_scope_verification
    - rollback_readiness
  approval_state: PENDING_TECHNICAL_REVIEW
```

Review phải có owner và đúng phạm vi; thông số trong mẫu **không tự thực thi chính sách**. Không lưu password hoặc private key dưới dạng field trong phiếu này.

### 24.3. Approve, deploy, verify là ba trạng thái khác nhau

```text
REVIEW_REQUESTED
  -> APPROVED_FOR_CHANGE
  -> DEPLOYING
  -> VERIFYING_EACH_HOP
  -> VERIFIED_COMPLETE

VERIFYING_EACH_HOP
  -> PARTIAL_VERIFICATION
  -> REPAIR_OR_ROLLBACK
  -> VERIFYING_EACH_HOP
```

Một deployment thành công không chứng minh certificate mới đang được mọi edge phục vụ hoặc clients thật đang verify đúng hostname.

### 24.4. Rollback không được phá security baseline

Nếu bật mTLS khiến job hợp lệ lỗi do chưa có truststore, rollback sang `http://` hoặc `trustAll` trên production để “chạy ngay” có thể tạo sự cố dữ liệu. Cần phương án khôi phục tương thích với policy: sửa trust material, xác minh identity, chọn đường fallback đã được bảo vệ hoặc tạm ngừng flow khi bắt buộc fail closed.

### 24.5. Thay đổi scope dữ liệu có thể đổi mức bảo vệ

Một API trước đây chỉ trả public catalog, sau đó được sửa để trả email người học qua cùng đường. Mặc dù TLS không đổi, **data classification, authorization, logging, caching và retention review** phải được thực hiện lại. Không suy luận protocol đã bảo vệ đủ cho mục đích mới.

## 25. Incident response: TLS thất bại hoặc transport bị hạ cấp

### 25.1. Tình huống A — cert của database hết hạn

Spring Boot bắt đầu báo handshake failure và job chấm điểm không thể ghi kết quả. Cần:

1. Xác định endpoint/certificate đang được phục vụ.
2. Xác minh expiry, CA chain, hostname và system clock.
3. Renew/deploy certificate đúng quy trình, không tắt verification.
4. Kiểm tra các DB poolers/replicas và connection pools.
5. Reconnect/test với client thực tế.
6. Xem những request đã thất bại, queue/retry và tính đúng nghiệp vụ, tránh duplicate.

Không tự ghi toàn SQL params/bài làm của học viên vào debug logs để điều tra lỗi TLS.

### 25.2. Tình huống B — ingress kết nối backend bằng HTTP ngoài ý muốn

Một thay đổi IaC làm `proxy_pass` chuyển sang HTTP nhưng endpoint backend còn mở. Hướng xử lý:

- Cắt hoặc giới hạn route plaintext theo phương án có kiểm soát.
- Re-encrypt theo policy, bật upstream cert verification.
- Xác định thời gian cấu hình tồn tại, những flows/labels bị ảnh hưởng.
- Đánh giá rủi ro theo network topology, logs, access evidence và mức quan sát; **không kết luận dữ liệu chắc chắn đã bị đọc** chỉ vì có plaintext.
- Bổ sung negative tests/policy guardrail ngăn config drift.

### 25.3. Tình huống C — developer tắt certificate validation

Một client bị lỗi khi CA đổi; người phát triển thêm trust-all logic để khôi phục. Tác động:

- Client có thể bắt tay thành công với endpoint không đúng.
- MITM hoặc proxy độc hại có thể đọc/chỉnh dữ liệu.
- Một kết quả `TLS connected` không còn là bằng chứng identity.

Khắc phục: loại bỏ bypass, sửa truststore và server cert/hostname, review code và mọi môi trường sử dụng cùng thư viện, thêm test certificate sai bị từ chối. Nếu nghi đã có interception, mở incident assessment.

### 25.4. Tình huống D — mTLS certificate của workload bị lộ

Cần:

- Xác định identity/workload và khả năng impersonation.
- Rotate key/cert và thay trust/revocation phù hợp.
- Kiểm tra audit, nơi đã lưu key, các workload khác dùng chung key.
- Thu hẹp role/data scopes; không chỉ đổi cert rồi giữ quyền rộng.
- Kiểm tra active sessions và provider semantics.
- Đánh giá dữ liệu có thể đã được truy cập/sao chép, không khẳng định khi thiếu bằng chứng.

### 25.5. Tình huống E — proxy TLS inspection ghi PII

Một công cụ kiểm thử vô tình được bật trên production và ghi decrypted HTTP bodies có điểm và chứng từ. Dù đường browser→proxy dùng HTTPS, nội dung nhạy cảm bị nhân bản ở điểm terminate. Xử lý:

1. Hạn hoặc dừng capture không được phép.
2. Bảo toàn bằng chứng cần cho điều tra nhưng không tạo thêm bản sao rộng.
3. Kiểm kê các file capture/log/snapshots và người có quyền đọc.
4. Phân loại, đánh giá tác động và nghĩa vụ cần thực hiện.
5. Xử lý retention/xóa khi đủ điều kiện và kiểm tra bản sao.
6. Sửa cấu hình QA/observability, kiểm tra canary không còn bị log.

### 25.6. Bảng phân biệt mức độ phát hiện

| Nhận định | Có thể kết luận từ gì? |
| --- | --- |
| “Flow có thể truyền plaintext” | Cấu hình/routing có chặng không mã hóa |
| “Client chấp nhận cert không tin” | Negative test chứng minh bypass |
| “Có traffic đi trên route đó” | Network/connection logs có scope tương ứng |
| “Có dữ liệu nhạy cảm trong capture” | Bằng chứng được xem xét có quyền và tối thiểu |
| “Bị bên ngoài đọc hoặc tải” | Cần chứng cứ riêng; không suy luận tự động |
| “Đã xử lý an toàn” | Sửa cấu hình, kiểm thử, root cause, bản sao và giới hạn còn lại |

Đối với sự cố, cần minh bạch **đã xác minh được gì** và **điều gì chưa biết**; không khẳng định tuyệt đối chỉ từ một checkbox hoặc absence of logs.

## 26. Hiệu năng, tính sẵn sàng và quyết định kiến trúc

### 26.1. TLS có overhead nhưng cần đo đúng

TLS dùng CPU cho mật mã, handshake và quản lý phiên. Trong nhiều hệ thống hiện đại, overhead có thể được giảm bằng thư viện tối ưu, connection reuse/pooling và TLS 1.3; tác động thực tế tùy traffic, số request, payload và hardware.

Không tắt TLS ở một chặng nhạy cảm chỉ dựa trên giả định “TLS chậm”, mà hãy đo:

- Handshakes/s và handshake latency.
- Connection reuse/keep-alive.
- CPU và latency trước/sau thay đổi.
- Session resumption/ticket handling phù hợp.
- Number of proxy/mesh hops.
- Những queue timeouts hoặc connection pool limits.

### 26.2. TLS không bảo đảm availability

Chứng chỉ hết hạn, truststore sai hoặc CA outage có thể làm kênh bị từ chối theo thiết kế. Cần **quản trị vòng đời và alert**, chứ không vô hiệu hóa validation để tránh downtime. Phương án sẵn sàng có thể gồm renew automation, chủ sở hữu rõ, staged rollout, redundant cert/endpoint theo policy và controlled rollback.

### 26.3. mTLS overhead vận hành

Ngoài encryption, mTLS yêu cầu:

- Workload identity provisioning.
- Certificate issuance, rotation và trust distribution.
- Policy cho service identities.
- Alert expired/revoked credentials.
- Quy trình debug mà không làm lộ key.

Lợi ích xác thực service phải được đối chiếu chi phí vận hành và threat model; **không dùng một shared mTLS identity cho mọi workload** chỉ để giảm công quản trị.

### 26.4. Connection reuse không bỏ kiểm tra ban đầu

Một connection pool có thể tái sử dụng kênh đã được TLS handshake/peer validation, theo semantics thư viện. Tuy nhiên cần đánh giá:

- Kênh tạo sau rotation có dùng trust đúng không?
- Có host/proxy đổi trong pool không?
- Idle sessions và credential revocation được xử lý ra sao?
- Connection fallback nếu TLS lỗi có chấp nhận plaintext không?

Không dùng “pool đã mở được” làm lý do bỏ qua certificate checking trong các kết nối mới.

## 27. Câu hỏi thường gặp

**Q1. Website hiện biểu tượng ổ khóa, có cần kiểm tra TLS ở backend nữa không?**

Có. Ổ khóa trình duyệt chỉ phản ánh kết nối tới endpoint mà trình duyệt đang giao tiếp. Phải kiểm tra CDN→origin, ingress→Spring Boot, service→DB, broker, storage và vendor tùy kiến trúc.

**Q2. mTLS có giúp bỏ OAuth hoặc authorization trên API không?**

Không mặc định. mTLS xác thực identity ở tầng kênh; API vẫn cần kiểm tra actor, purpose, action, tenant, row/field scope và quyền export. Khi mTLS và token kết hợp, phải thiết kế vai trò từng lớp.

**Q3. Mã hóa dữ liệu bằng AES trước khi gửi có thay TLS không?**

Không nhất thiết. Application-level encryption có thể bảo vệ payload ở một lớp, nhưng còn integrity, key exchange, replay, identity, metadata và lỗi triển khai. TLS chuẩn bảo vệ kênh; nếu cần mã hóa nội dung độc lập với trung gian, cần thiết kế end-to-end/message security được review thay vì tự ghép thuật toán.

**Q4. Vì sao không dùng `curl -k` trong production health check?**

`-k` bỏ qua xác minh certificate ở curl, khiến kết quả “HTTP thành công” không chứng minh đúng server identity. Một health check bảo mật cần xác minh chain/hostname theo trust policy.

**Q5. Có TLS nhưng certificate hết hạn thì phải làm sao?**

Kiểm tra thời gian/chain/route, renew certificate và xác minh endpoint. Không bật trust-all để vượt lỗi. Nếu có outage, xử lý theo kế hoạch khôi phục hợp lệ và đánh giá tác động đến event/retry.

**Q6. Có thể để HTTP giữa hai container cùng node không?**

Điều này phụ thuộc threat model, chính sách và kiến trúc. Không mặc định hợp lệ hoặc sai tuyệt đối chỉ từ cùng node; phải đánh giá process/host isolation, security boundary, plaintext buffers và yêu cầu dữ liệu. Nếu cần TLS theo policy thì phải bảo vệ chặng đó hoặc kiến trúc tương đương được phê duyệt.

**Q7. `sslmode=require` của PostgreSQL có giống `verify-full` không?**

Không nên coi là giống. `verify-full` hướng tới xác minh certificate chain và hostname theo semantics pgJDBC; các mode khác có thể không xác minh đầy đủ. Phải xem đúng JDBC driver/version/cấu hình.

**Q8. Nếu dịch vụ gọi broker bằng SASL thì dữ liệu được mã hóa chưa?**

Chưa chắc. Với Kafka, `SASL_PLAINTEXT` không sử dụng TLS transport, còn `SASL_SSL` kết hợp authentication và TLS. Cần kiểm tra broker listener và đường producer/consumer/inter-broker/connector.

**Q9. HSTS có thể thay TLS tới origin không?**

Không. HSTS chỉ là chính sách ở browser đối với host; nó không mã hóa reverse proxy→origin.

**Q10. TLS có ngăn lưu dữ liệu cá nhân vào log không?**

Không. Proxy, application hoặc APM tại điểm terminate có thể thấy plaintext và ghi lại. Cần log minimization, access control và retention.

**Q11. Nếu object storage đã encrypt at rest, upload HTTP có an toàn không?**

At-rest encryption không tự bảo vệ bytes trên đường truyền. Cần secure transport tới đúng endpoint, chứng thực và policy phù hợp; không đưa raw data nhạy cảm qua HTTP không bảo vệ.

**Q12. Signed URL có TLS là chỉ người nhận định trước mới tải được?**

Không tự động. Người giữ URL có thể chuyển tiếp trong hạn nếu không có ràng buộc danh tính khác. TLS chỉ bảo vệ các chặng kết nối tương ứng; cần audience, TTL, action và token handling.

**Q13. Có mTLS giữa sidecars thì application→sidecar được mã hóa không?**

Không suy luận tự động. Service mesh có thể mã hóa giữa sidecars nhưng app→sidecar là một chặng khác. Cần xác định boundary và kiểm soát host/process isolation, routes và bypass.

**Q14. Tại sao một report qua HTTPS vẫn có thể vi phạm minimization?**

Vì report có thể chứa email, phone và hồ sơ không cần cho purpose. Mã hóa không loại bỏ dữ liệu thừa sau khi client nhận.

**Q15. Nếu lộ private key của server, mọi dữ liệu TLS trước đây có bị giải mã không?**

Không thể kết luận từ sự kiện lộ key một mình. Thiết kế forward secrecy, key exchange, session tickets, captured traffic và cấu hình thực tế ảnh hưởng rủi ro. Vẫn phải xử lý key compromise như sự cố cần kiểm tra và rotate.

**Q16. Có nên certificate pinning cho mọi mobile app không?**

Không có quy tắc một chiều. Pinning có thể hữu ích theo threat model nhưng tăng rủi ro outage khi cert/CA rotation; cần vận hành nhiều pins/backup và khả năng recovery nếu áp dụng.

**Q17. Có nên log TLS handshake cùng full request để tiện debug?**

Không mặc định. Thường chỉ cần protocol, peer verification outcome, route, request reference và mã lỗi đã làm sạch. Full body, token hoặc session key logs cần quyền và retention đặc biệt nếu thật sự được phép.

**Q18. Khi client không tương thích TLS mới, có thể bật giao thức cũ cho mọi endpoint không?**

Không nên mở rộng fallback mặc định cho toàn hệ thống. Cần đánh giá compatibility, mức dữ liệu, phương án nâng client hoặc gateway hợp lệ, isolation và chấp thuận ngoại lệ theo risk policy nếu có.

## 28. Bài tập thực hành và kiểm thử chấp nhận

Một nền tảng đào tạo dùng browser, mobile, CDN, ingress, Spring Boot, PostgreSQL qua connection pooler, Kafka, Redis, object storage, search, APM, backup, CI/CD và hệ thống đối tác. Dữ liệu gồm `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets` và `completion_summary`.

### 28.1. Yêu cầu phân tích

1. Phân biệt confidentiality/integrity/peer authentication của TLS với application authorization.
2. Vẽ sơ đồ browser→CDN→ingress→service→DB và đánh dấu mọi điểm terminate TLS.
3. Xác định chặng nào còn plaintext nếu ingress re-encryption chưa bật.
4. Giải thích vì sao HTTPS ở browser không chứng minh JDBC đã mã hóa.
5. Lập data flow inventory cho luồng bài nộp và chứng chỉ, có nhãn/purpose/owner.
6. Xác định trường trong báo cáo hoàn thành nên loại khỏi response ngay cả khi dùng TLS.
7. So sánh TLS server-auth và mTLS theo việc xác minh client identity.
8. Giải thích certificate chain, SAN, trust anchors và hostname validation.
9. Lập phương án sửa khi server cert hợp lệ nhưng hostname không khớp.
10. Thiết kế truststore cho Spring Boot kết nối internal private CA mà không dùng trust-all.
11. Viết YAML minh họa Spring Boot HTTPS server với secret reference, không hard-code password.
12. Bổ sung điều kiện `client-auth: need` cho route mTLS và nói rõ authz vẫn cần.
13. Đánh giá PostgreSQL `sslmode=verify-full` và rủi ro khi chỉ dùng `sslmode=require`.
14. Thiết kế test cho JDBC client→pooler và pooler→DB riêng biệt.
15. Giải thích khác biệt giữa Kafka `SSL`, `SASL_SSL` và `SASL_PLAINTEXT`.
16. Kiểm kê TLS trên producer, consumer, broker replication, schema registry và DLQ connector.
17. Nêu cách bảo vệ Redis mà không biến cache thành nơi lưu PII vô hạn.
18. Giải thích vì sao HSTS không bảo vệ internal service hops.
19. Thiết kế reverse proxy TLS re-encryption và kiểm tra upstream peer.
20. Đề xuất kế hoạch rotate private CA cho workload mTLS có nhiều clients.
21. Thiết kế negative test: untrusted root, expired certificate và hostname mismatch.
22. Thiết kế negative test: plaintext fallback và redirect tới HTTP endpoint.
23. Nêu rủi ro nếu client bật certificate trust-all để xử lý lỗi production.
24. Giải thích cách một HTTPS request vẫn có thể ghi raw email vào APM log.
25. Thiết kế safe audit event mô tả TLS status mà không chứa request body/token.
26. Xác định cách kiểm tra signed URL không bị ghi vào logs hoặc third-party analytics.
27. Nêu vì sao encrypted exfiltration tới host không được phê duyệt vẫn là lộ dữ liệu.
28. Lập plan để kiểm tra CDN→origin, không chỉ browser→CDN.
29. Đề xuất cách bảo vệ dữ liệu test/canary khi kiểm thử TLS interception.
30. Thiết kế cách kiểm tra backup restore/replication connections và IAM scope.
31. Giải thích replay risk của 0-RTT và chọn API action không được xử lý sớm.
32. Nêu chỉ số cho certificate expiry, handshake failures và plaintext bypass.
33. Đề xuất change review khi nâng JDK/Spring Boot/driver hoặc thêm proxy mới.
34. Thiết kế test chứng minh API đúng quyền nhưng đã bị lỗi TLS phải fail closed.
35. Phân biệt “TLS đã thiết lập”, “đã xác minh peer”, “đúng authorization” và “đã giảm dữ liệu”.

### 28.2. Ma trận kiểm thử tích cực/tiêu cực

| Test | Kỳ vọng |
| --- | --- |
| Browser tới HTTPS hostname đã duyệt | Certificate, hostname và protocol hợp lệ |
| Client tới hostname sai | TLS validation từ chối |
| Client tới CA không tin | TLS validation từ chối |
| Server cert hết hạn | Kết nối thất bại theo policy |
| TLS client chứng chỉ thiếu khi server yêu cầu mTLS | Handshake thất bại |
| mTLS identity hợp lệ nhưng request ngoài tenant | Handshake có thể pass; app authorization từ chối |
| User hợp lệ yêu cầu đúng điểm của mình | TLS + authorization + minimal DTO đều pass |
| HTTPS tới proxy nhưng upstream HTTP ngoài policy | Phát hiện và chặn/khắc phục theo cấu hình |
| TLS database qua pooler | Xác minh độc lập cả hai chặng |
| Broker listener chỉ cho phép plaintext | Lỗi policy được phát hiện, sensitive flow không chạy plaintext |
| API client redirect sang HTTP | Không tự chuyển kèm dữ liệu/tokens nhạy cảm |
| CDN cache response private | Không phục vụ nội dung sai audience dù dùng HTTPS |
| Signed URL bị log | Test canary phát hiện và sửa logging |
| Rotation cert hợp lệ | Client được phép kết nối, cert cũ xử lý theo policy |
| Connection tới endpoint vendor không duyệt | Egress/authorization policy từ chối dù TLS hợp lệ |
| App dùng trust-all | Linter/review/negative test phát hiện bypass |
| TLS hợp lệ nhưng API trả field nhạy cảm dư | Data contract test phát hiện |
| Packet capture/SSL key log nằm trong public artifact | Security/retention review phát hiện |
| Restore môi trường test mở port plaintext | Regression/scan trong phạm vi được phép phát hiện |
| Broker/DB cert đổi mà service không reload | Alert và staged recovery phù hợp |

### 28.3. Mini-lab không dùng dữ liệu production

Sử dụng môi trường thử được cấp phép với certificate test và một endpoint `/health` không chứa PII:

1. Dựng server HTTPS với certificate có SAN đúng host thử.
2. Kết nối bằng client xác minh trust + hostname; ghi protocol và kết quả.
3. Thay bằng certificate không trusted hoặc SAN sai, chứng minh client từ chối.
4. Nếu có mTLS, tạo client cert test đúng identity; chứng minh cert khác bị từ chối.
5. Giữ mTLS hợp lệ nhưng gọi action không thuộc scope; server trả deny theo application policy.
6. Thêm một proxy/re-encryption hop; kiểm tra hai chặng riêng.
7. Dùng canary response chỉ chứa giá trị giả, xác minh log không ghi body/token.
8. Thay certificate hợp lệ bằng phiên bản mới theo rotation plan.
9. Xác minh đường HTTP fallback không hoạt động đối với action nhạy cảm.
10. Lưu kết quả bằng metadata an toàn, không lưu private keys hoặc decrypted packet captures vào artifact chung.

### 28.4. Hướng đối chiếu

Một bài giải tốt:

- Có sơ đồ **mọi ranh giới**, không chỉ URL trình duyệt.
- Nêu rõ **ai terminate**, **ai xác minh certificate**, **đường nào được re-encrypt**.
- Dùng đúng trust roots và hostname checks, không bypass khi lỗi.
- Giải thích mTLS identity khác authorization.
- Gắn classification/purpose với payload tối thiểu và destination.
- Có negative tests cho wrong host, invalid CA, downgrade và wrong user scope.
- Có kế hoạch cert/key rotation và giám sát.
- Có assessment log, cache, backup và dữ liệu test.
- Phân biệt sự thật đã test với giả định hoặc coverage chưa biết.

## 29. Checklist triển khai Encryption in transit

### Inventory và chính sách

- [ ] Đã kiểm kê browser/mobile, CDN, gateway, proxy, Spring Boot, DB, broker, cache, object storage, vendors và backup.
- [ ] Mỗi flow có owner, source/destination identity, data classification và purpose.
- [ ] Đã xác định trust boundary, network boundary và nơi giải mã TLS.
- [ ] Có policy về TLS versions/cipher suites, certificate trust và yêu cầu mTLS khi cần.
- [ ] Đã ghi rõ những chặng bắt buộc mã hóa và những trường hợp đặc biệt được phê duyệt.
- [ ] Chỉ chuyển các field/record cần thiết theo purpose, không serialize toàn entity vì có TLS.
- [ ] Có policy authentication, authorization, tenant/field và export độc lập với TLS.

### Chứng chỉ và khóa

- [ ] Certificate có SAN/hostname đúng, chain và validity phù hợp.
- [ ] Client kiểm tra CA và hostname, không dùng `trust-all`, `-k`, `verify=false`.
- [ ] Truststore chứa trust material cần thiết, không chứa private keys thừa.
- [ ] Keystore/private keys được bảo vệ qua secret management và phân quyền.
- [ ] Không commit/log/export private key hoặc password keystore.
- [ ] Có owner, monitor expiry, renew/rotate, revoke và incident handling.
- [ ] Có plan thay CA/truststore với staged rollout và xác minh clients.
- [ ] Có kiểm tra protocol/cipher được thương lượng từ client thực tế.
- [ ] Nếu dùng certificate pinning, có chiến lược rotation/recovery.

### Frontend, proxy và service

- [ ] Public HTTPS endpoints được xác minh trên đúng hostname.
- [ ] HSTS/redirect được triển khai với hiểu biết subdomain và mixed content.
- [ ] Secure cookies và session/token handling phù hợp ứng dụng.
- [ ] CDN→origin dùng chính sách TLS và peer verification phù hợp.
- [ ] Ingress→backend được bảo vệ theo policy; không có direct HTTP bypass.
- [ ] Proxy headers không bị tin từ client không đáng tin.
- [ ] Nếu dùng service mesh, đã kiểm tra mTLS boundaries và đường bypass.
- [ ] mTLS client identities được map tới principal và kiểm tra quyền nghiệp vụ.
- [ ] Không có plaintext fallback khi certificate/handshake lỗi trên flow yêu cầu TLS.

### Downstream và dữ liệu dẫn xuất

- [ ] PostgreSQL/JDBC xác minh CA và hostname theo driver, kiểm tra pooler→DB.
- [ ] Kafka producer/consumer/broker/connector/registry sử dụng transport theo policy.
- [ ] Cache/Redis replication và client connections được bảo vệ tương ứng.
- [ ] Object storage upload/download dùng secure transport, quyền và mục đích phù hợp.
- [ ] Signed URL có TTL/action/recipient controls, không ghi raw URL/token vào log.
- [ ] Third-party API dùng đúng hostname, CA trust, egress allowlist và data contract.
- [ ] Backup/restore/replication links được review, không chỉ disk encryption.
- [ ] Nội dung đã giải mã tại proxy/app không bị lưu thừa trong logs/cache/temp.
- [ ] Mọi data export và bản tải có retention/authorization riêng.

### Kiểm thử và vận hành

- [ ] Có positive test qua từng route hợp lệ.
- [ ] Có negative test invalid CA, wrong hostname, expired cert, missing mTLS cert.
- [ ] Có test từ chối request ngoài action/tenant/field dù mTLS thành công.
- [ ] Có test ngăn HTTP fallback, redirect sai đích và port bypass.
- [ ] Có kiểm tra TLS sau thay JDK, framework, client driver, proxy hoặc certificate.
- [ ] Có giám sát certificate expiry, handshake failure, plaintext listeners và drift.
- [ ] Có incident response cho key compromise, misconfigured trust, expired cert và TLS interception logs.
- [ ] Có runbook rotation không yêu cầu disable validation.
- [ ] Evidence ghi flow, route, version, peer validation và kết quả test với quyền phù hợp.
- [ ] Không ghi raw tokens, private keys, decrypted data hay session key logs vào ticket chung.
- [ ] Đã kiểm tra dữ liệu thử, capture, APM, CI artifacts và lifecycle/retention.
- [ ] Đã ghi rõ những chặng/copies chưa kiểm chứng; không tuyên bố “mã hóa end-to-end” khi chỉ test frontend.

## 30. Ghi nhớ

**Encryption in transit là bảo vệ dữ liệu trên từng chặng truyền bằng cơ chế mật mã và xác minh peer phù hợp; không phải chỉ bật HTTPS ở phía trình duyệt.** Một hệ thống có thể dùng TLS đúng ở frontend nhưng còn plaintext sau load balancer, kết nối DB không kiểm tra certificate, broker listener không có TLS hoặc proxy ghi nội dung đã giải mã vào log.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **inventory data flows và classification → xác định mục đích và dữ liệu tối thiểu → thiết kế TLS/mTLS với PKI/trust/hostname verification → bảo vệ browser–gateway–service–DB–broker–storage–vendor và backup → kiểm tra từng hop bằng positive/negative tests → quản trị cert/key, log, token, copies, retention và quyền truy cập → giám sát drift và ứng phó sự cố**.

Một cấu hình TLS tốt **không làm mất tính tối thiểu hóa**: người nhận vẫn chỉ được thấy những gì cần cho purpose, dù đường truyền có thể bảo vệ toàn bộ bytes. Và một quyết định mã hóa chỉ hoàn tất khi đã xác minh **đúng endpoint, đúng quyền, đúng nội dung và đúng phạm vi chặng được bảo vệ**, thay vì coi một lần handshake thành công là bằng chứng cho toàn kiến trúc.

**Tài liệu tham khảo định hướng:** RFC 8446 (TLS 1.3), RFC 5246 (TLS 1.2), RFC 9110 và tài liệu HTTP/HTTPS/HTTP/3 phù hợp; OWASP Transport Layer Security Cheat Sheet, OWASP Authorization Cheat Sheet và Logging Cheat Sheet; NIST SP 800-52 về cấu hình và quản trị TLS; tài liệu chính thức của Spring Boot SSL, Java JSSE/HttpClient, PostgreSQL JDBC SSL, Apache Kafka SSL/SASL, Kubernetes/service mesh và cloud load balancer/CDN đang sử dụng. Các tên miền `example.test`, YAML, SQL, Java, proxy config, số liệu và sơ đồ trong bài **chỉ phục vụ học tập**, cần đối chiếu phiên bản phần mềm, tiêu chuẩn mật mã, chính sách, hợp đồng và nghĩa vụ áp dụng trước triển khai.
