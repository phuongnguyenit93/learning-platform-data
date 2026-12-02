# TLS nội bộ, TLS công cộng và xác thực đầu cuối

Một người dùng truy cập API Spring Boot qua `https://api.example.com` có thể nhìn thấy biểu tượng ổ khóa trên trình duyệt. Nhưng liệu dữ liệu có còn được mã hóa từ Alibaba Cloud Application Load Balancer (ALB) tới container Java không? Khi Java gọi RDS qua địa chỉ private, kết nối có thực sự xác minh danh tính máy chủ hay chỉ nằm trong VPC? Nếu hai Pod ACK kết nối bằng mTLS, ứng dụng có thể bỏ qua kiểm tra quyền người dùng không? Những câu hỏi này quyết định liệu hệ thống thực sự bảo vệ được **dữ liệu trên đường truyền và danh tính các đầu giao tiếp** hay chỉ có HTTPS trên một đoạn mạng.

Bài thuộc chương **Bảo vệ dữ liệu và bí mật** của module **CLOUD_PROVIDERS_ALIBABA**, nằm trong lộ trình xây dựng và vận hành hệ thống Alibaba Cloud từ RAM, VPC, ECS, OSS, RDS đến container, serverless, sự kiện, giám sát và kiểm soát chi phí. Trọng tâm là **TLS công cộng cho người dùng Internet, TLS nội bộ giữa các workload và cơ chế xác thực đầu cuối (server authentication, mTLS, identity/authorization)**. Bài dùng Java 17+, Spring Boot 3.x, ALB, ACK/Alibaba Cloud Service Mesh (ASM), Certificate Management Service/Private CA, OSS và RDS làm ví dụ.

> **Cảnh báo về thuật ngữ:** Alibaba Cloud gọi cấu hình **HTTPS client → ALB và HTTPS ALB → backend** là “end-to-end HTTPS encryption”. Hai đoạn đó có TLS riêng, nhưng ALB **vẫn giải mã và có thể đọc request** ở giữa; điều này **không** giống một phiên TLS mật mã liên tục từ client tới tiến trình Spring Boot. Trong kiến trúc và báo cáo bảo mật, phải nói chính xác “mã hóa từng chặng” hay “TLS passthrough thực sự”, đồng thời chỉ ra nơi plaintext có thể xuất hiện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích TLS 1.2/1.3, xác thực certificate chain, SAN/hostname, SNI, truststore/keystore, mTLS và giới hạn của mã hóa đường truyền.
2. Lập **sơ đồ tất cả TLS hops**: client ↔ CDN/WAF/ALB ↔ ECS/ACK ↔ RDS/OSS/Redis/Tair/API khác.
3. So sánh TLS termination, re-encryption/two-hop HTTPS và TLS passthrough; xác định trường hợp nào bảo vệ dữ liệu tại từng biên.
4. Chọn public CA cho tên miền Internet và private CA cho tên miền/danh tính nội bộ; tổ chức cấp phát, phân phối, rotation và thu hồi certificate.
5. Thiết lập ALB HTTPS listener, TLS policy, CA client-auth khi được hỗ trợ, HTTPS backend server group và hiểu giới hạn edition.
6. Cấu hình HTTPS/mTLS trên Spring Boot và Java HttpClient; giữ bật certificate/hostname verification, tránh `trust-all`.
7. Triển khai mTLS east–west trong ACK/ASM và bổ sung AuthorizationPolicy/JWT/RBAC chứ không coi mTLS là quyền nghiệp vụ.
8. Bảo đảm RDS MySQL sử dụng `VERIFY_IDENTITY`, OSS sử dụng HTTPS-only bucket policy và các client cloud xác thực đúng endpoint.
9. Kiểm chứng bằng `openssl`, `curl`, logs/traces/metrics, negative tests, canary rollout và runbook sự cố.
10. Đánh giá tác động hiệu năng/chi phí, quản lý secrets và chứng minh chính sách TLS vẫn hiệu lực sau certificate renewal, autoscaling, failover.

## 2. Tư duy zero trust: mạng riêng chưa đủ, TLS chưa phải authorization

Có ba câu hỏi độc lập:

| Câu hỏi | Kiểm soát | Ví dụ |
|---|---|---|
| **Ai đang kết nối?** | Xác thực server certificate; client certificate trong mTLS; OIDC/JWT hoặc STS/AccessKey khi thích hợp | Java biết endpoint thật là `db-internal.example`; ALB biết client sở hữu certificate do CA tin cậy cấp |
| **Dữ liệu có được mã hóa và bảo toàn khi truyền?** | TLS versions/cipher, validation, hop coverage | Browser → ALB TLS; ALB → Spring Boot cũng TLS |
| **Danh tính đó được phép làm gì?** | RAM, service policy, JWT scopes, RBAC/ABAC, database privileges, OSS bucket policy | Certificate “payment-client” không tự cho phép đọc hóa đơn của tenant khác |

TLS chủ yếu bảo vệ **confidentiality/integrity của data in transit và xác thực một hoặc hai đầu của mỗi phiên**. Nó không tự phân quyền ở mức document, SQL row hay nghiệp vụ. Cũng không bảo vệ dữ liệu khi đã được ALB, Pod, proxy, sidecar hoặc server giải mã, lưu trên disk, ghi vào log hoặc truyền tiếp qua chặng HTTP không mã hóa.

**Private VPC address không đồng nghĩa TLS.** Routing trong VPC giảm lộ diện so với Internet, nhưng người vận hành/attacker chiếm được node, service proxy bị cấu hình sai hoặc traffic chuyển qua VPC khác vẫn có thể tạo rủi ro. Cần mã hóa khi chính sách dữ liệu và threat model yêu cầu.

## 3. TLS handshake, certificate chain và các điều kiện xác minh

### 3.1. Cơ chế khái quát của TLS 1.3

~~~mermaid
sequenceDiagram
    participant C as Java client / Browser
    participant S as Server / ALB
    C->>S: ClientHello (SNI, supported versions, key share)
    S->>C: ServerHello + certificate + proof
    Note over C: Validate chain, validity, SAN, key usage, policy
    Note over C,S: Derive session keys
    C->>S: Finished
    S-->>C: Encrypted application data
~~~

Sơ đồ giản lược: TLS 1.2 và TLS 1.3 có thứ tự/loại handshake messages khác nhau, phiên có thể resumption và các extensions khác. Những phần quan trọng cho vận hành:

- Client chỉ tin server khi **chuỗi chứng chỉ** dẫn về trust anchor tin cậy, certificate còn hạn, hợp lệ với mục đích TLS server và **DNS name/IP phù hợp SAN** của certificate.
- Server chứng minh nắm private key tương ứng certificate. Không bao giờ gửi private key cho client.
- Sau handshake, record TLS mã hóa và kiểm tra tính toàn vẹn các application bytes trên **phiên TLS đó**.
- Với **mTLS**, server còn yêu cầu và xác minh **client certificate**; cần phân quyền danh tính client sau authentication.
- Không tin certificate chỉ vì phần “CN đẹp” hoặc vì `openssl s_client` đã kết nối TCP: phải xác minh kết quả **chain và hostname**.
- SNI cho phép ALB/nginx chọn certificate theo hostname client gửi; SNI không phải bằng chứng user được cấp quyền.

### 3.2. Các khái niệm về chứng chỉ

| Thuật ngữ | Ý nghĩa | Lỗi vận hành thường gặp |
|---|---|---|
| Public key / private key | Certificate chứa public key; private key nằm ở endpoint/secure key storage | Commit private key vào Git hoặc share qua chat |
| Root CA / intermediate CA | Xây certificate chain đến trust anchor | Server không trả intermediate khiến client báo chain incomplete |
| SAN | Danh sách DNS/IP identities certificate bảo vệ | Dùng private IP hoặc alias không nằm trong SAN |
| EKU: serverAuth / clientAuth | Loại sử dụng chứng chỉ | Dùng server cert như client cert khi policy không cho |
| SNI | Server Name Indication trong TLS ClientHello | Thiếu SNI nhận default certificate sai hostname |
| Truststore | Danh sách CA/certificate client tin cậy | Import CA sai hoặc dùng `trustAll` |
| Keystore | Key pair và chain thuộc về endpoint | Nhầm chỉ import public cert mà không có private key |
| OCSP/CRL | Thông tin trạng thái thu hồi certificate | Coi certificate chưa hết hạn là chắc chắn còn hợp lệ |
| TLS termination | Nơi TLS được giải mã | Nghĩ request tiếp tục mã hóa tự động ở chặng sau |

Xác minh OCSP/CRL/certificate revocation có thể **phụ thuộc client, provider, proxy và cấu hình thực**; không coi việc có CRL endpoint trong certificate là bằng chứng mọi client đang kiểm tra revocation. Với hệ nội bộ mTLS, nên kết hợp **short-lived certificates, identity policy, key rotation và cơ chế thu hồi/mất hiệu lực** được nền tảng hỗ trợ.

### 3.3. Public CA và private CA

| Tiêu chí | Public CA | Private CA |
|---|---|---|
| Trust mặc định | Trình duyệt và nhiều Java truststores thường có các root phổ biến | Chỉ client đã cài/trust root nội bộ |
| Phù hợp | `api.example.com`, web/app Internet | `order.svc.internal`, service identity, internal database/proxy, mTLS workload |
| Xác thực sở hữu | Domain validation / organization validation theo CA | Theo chính sách doanh nghiệp và mối quan hệ với hệ danh tính |
| Quản lý | Certificate Management Service, nhà cung cấp CA, hosting/renewal | Alibaba Cloud Private CA (PCA) hoặc PKI doanh nghiệp |
| Rủi ro | Certificate/supply-chain compromise, deploy sai | CA root bị lộ sẽ ảnh hưởng toàn bộ trust domain |

Chứng chỉ **tự ký** có thể đủ cho sandbox khi root được cài có kiểm soát, nhưng không phải phương án public Internet chuẩn. Đặc biệt, không giải quyết lỗi `PKIX path building failed` bằng cách tắt certificate validation toàn cục.

## 4. Bản đồ luồng dữ liệu của hệ thống Java trên Alibaba Cloud

~~~mermaid
flowchart LR
    B["Browser / Mobile / Partner"] -->|"TLS #1 public"| E["CDN / WAF / ALB"]
    E -->|"TLS #2 hoặc HTTP"| J["Spring Boot ECS / ACK"]
    J -->|"TLS #3 MySQL"| R["RDS MySQL"]
    J -->|"HTTPS #4"| O["OSS"]
    J -->|"TLS #5"| T["Tair / Redis"]
    J -->|"mTLS qua sidecar"| M["Dịch vụ nội bộ khác"]
    J -->|"HTTPS"| P["Alibaba Cloud OpenAPI / SaaS"]
    C["Certificate Management / PCA / ASM"] -. "Cấp, phân phối và xoay cert" .-> E
    C -. "Private trust & workload identity" .-> M
~~~

Mỗi mũi tên **cần được kiểm tra độc lập**. Khi dựng threat model hãy ghi:

1. **Nguồn/đích và chủ sở hữu:** browser/ALB/Pod/RDS/OSS.
2. **Protocol thật:** HTTPS 443, TLS JDBC 3306, TLS Redis 6379 theo instance, HTTP nội bộ hay gRPC.
3. **Nơi TLS kết thúc:** CDN, WAF, ALB, Nginx, ASM sidecar, Java process hoặc RDS server.
4. **Credential/identity:** public cert, private CA client cert, JWT, RAM role/STS, DB account.
5. **Trust boundary:** Internet, VPC, giữa namespace, giữa tenant, giữa account.
6. **Evidence:** certificate fingerprint/expiry, validation mode, synthetic probe, network logs, traces và cấu hình.
7. **Owner/rotation:** team bảo mật, platform, app hay nhà cung cấp managed service.

Nếu một chặng còn HTTP và data classification yêu cầu encryption in transit, công việc chưa hoàn thành dù đoạn client–ALB có khóa HTTPS.

## 5. Ba cách triển khai TLS qua load balancer

### 5.1. TLS termination: chặng phía sau có thể là HTTP

~~~text
Browser -- HTTPS/TLS --> ALB -- HTTP --> Spring Boot :8080
           encrypted        unencrypted backend hop
~~~

ALB kiểm tra TLS ở frontend và giải mã HTTP; backend nhận plaintext HTTP. Cách này dễ vận hành và có thể được chấp nhận trong một trust zone riêng theo policy, nhưng **không thể tuyên bố data được mã hóa trên chặng ALB → Java**. Security groups/VPC không làm dữ liệu của chặng HTTP tự thành TLS.

### 5.2. TLS re-encryption / hai chặng HTTPS

~~~text
Browser -- HTTPS/TLS A --> ALB -- HTTPS/TLS B --> Spring Boot :8443
         client↔ALB             ALB↔backend
~~~

Alibaba Cloud gọi đây là **end-to-end HTTPS encryption** cho ALB. Chọn **HTTPS listener** và **HTTPS backend server group** trên ALB edition có hỗ trợ; backend Spring Boot phải thực sự phục vụ TLS và được cấp certificate phù hợp. Khi ALB terminate frontend rồi tạo phiên TLS backend, ALB **vẫn có khả năng xem/chỉnh HTTP nội dung** giữa hai phiên. Cần tìm hiểu liệu ALB **xác minh certificate/hostname backend** theo cơ chế cụ thể và edition đang dùng; **mã hóa traffic tới backend** không tự chứng minh ALB đã xác thực đúng danh tính backend bằng CA/hostname validation.

ALB Basic Edition có những hạn chế HTTPS backend và tính năng mTLS; kiểm tra **loại instance** trước khi thiết kế. Backend protocol chọn HTTPS nhưng server thực tế chỉ lắng nghe HTTP có thể làm health check hoặc request lỗi **502 Bad Gateway**.

### 5.3. TLS passthrough: endpoint cuối tự terminate

~~~text
Browser -- TLS bytes --> L4 TCP forwarding -- TLS bytes --> Java :8443
    ^ cert của Java được client kiểm tra; proxy L4 không terminate TLS ^
~~~

Một lớp cân bằng tải **TCP passthrough** thích hợp có thể chuyển tiếp TLS bytes tới Java mà không giải mã HTTP, tùy listener/network path và sản phẩm. Cần kiểm tra loại NLB/CLB listener/feature có hỗ trợ L4 TCP thực sự, health check, routing, SNI và client IP. Nếu cần WAF L7, rewrite HTTP header hoặc routing theo URL thì pure passthrough có hạn chế đáng kể.

**Tách hai khái niệm**: “mã hóa đầy đủ mọi chặng” và “mật mã đầu cuối mà proxy không đọc nội dung”. Không tự quảng cáo tính chất thứ hai khi kiến trúc chỉ có re-encryption.

## 6. HTTPS công cộng qua ALB và Certificate Management Service

Ví dụ ứng dụng công khai `https://api.example.com`:

1. Sở hữu và quản lý tên miền qua DNS có quyền kiểm soát rõ.
2. Mua/cấp phát public TLS certificate từ CA được tin cậy qua **Alibaba Cloud Certificate Management Service (CAS)** hoặc CA bên thứ ba, upload/import khi được hỗ trợ.
3. Đảm bảo certificate SAN bao gồm `api.example.com`, private key được bảo vệ.
4. Tạo **ALB HTTPS listener** port 443, chọn server certificate đã phát hành, cấu hình TLS Security Policy và SNI cho hostname bổ sung.
5. Chọn backend server group với HTTP hoặc HTTPS theo threat model, không mặc định HTTPS frontend bảo đảm backend.
6. Giới hạn backend ECS/ACK security group chỉ cho phép traffic từ ALB/service cần thiết.
7. Kiểm chứng bằng client thật, `openssl s_client` và synthetic monitor từ mạng ngoài.
8. Kết hợp WAF/Anti-DDoS/rate limits/authentication khi API public cần bảo vệ L7 và availability.

**TLS policy** của ALB quy định phiên bản TLS và cipher suites được listener chấp nhận. ALB hỗ trợ quản lý server certificate, CA certificate cho mTLS và additional certs theo SNI. Khả năng mTLS **chỉ trên HTTPS listener của ALB Standard hoặc WAF-enabled Edition** theo tài liệu 2026; Basic/Extensible, QUIC listener và HTTP listener không có mTLS tương đương. Không suy ra tất cả loại ALB có cùng giới hạn.

### 6.1. Certificate có SAN nhiều domain

Dịch vụ có `api.example.com`, `admin.example.com` và `partner.example.com` không nên dùng một wildcard quá rộng nếu quyền quản lý/rotation khác nhau. Có thể dùng certificate riêng, additional certificates và SNI trên ALB. Certificate được trust chỉ khi **tên đích khớp SAN**; đổi DNS CNAME không tự đổi SAN của cert.

**Đừng** đặt internal DNS name tùy ý dưới public CA nếu tên không đủ điều kiện xác minh; private CA thường phù hợp nội bộ.

### 6.2. Redirect, HSTS và cookies

- Tạo redirect HTTP → HTTPS ở ALB/WAF/ingress nếu nhu cầu chấp nhận, nhưng hiểu rằng **request HTTP đầu tiên chưa được mã hóa**.
- Có thể bật HSTS `Strict-Transport-Security` trên tên miền public khi toàn bộ subdomain/paths đã được kiểm tra; cẩn thận `includeSubDomains` và `preload` vì rollback có thể khó.
- Cookies xác thực cần `Secure`, `HttpOnly` và `SameSite` phù hợp; không gửi session token qua URL/query.
- Không tắt hostname validation trên client để “xử lý domain alias”; sửa certificate hoặc tên endpoint.

## 7. mTLS trên ALB: xác thực client certificate

**Mutual TLS (mTLS)** bổ sung xác thực client ở handshake. Ví dụ partner hệ thống thanh toán truy cập API nội bộ doanh nghiệp qua Internet:

~~~mermaid
sequenceDiagram
    participant P as Partner client
    participant A as ALB HTTPS listener (mTLS)
    participant J as Spring Boot backend
    P->>A: ClientHello
    A->>P: Server certificate
    P->>P: Verify ALB server identity
    A->>P: Request client certificate
    P->>A: Client certificate + proof of private key
    A->>A: Validate against configured trusted CA
    A->>J: Forward allowed HTTP/HTTPS request
    J->>J: Authorize partner + endpoint + tenant data
    J-->>P: Response through ALB
~~~

Với **Standard/WAF-enabled ALB HTTPS listener** có mTLS:

- Chọn server cert và cấu hình **trusted CA certificate** để kiểm tra client cert.
- Client cần private key + client certificate chain tương ứng, certificate có usage phù hợp.
- ALB xác thực client **ở chặng client ↔ ALB**. Nếu backend kết nối qua HTTP/HTTPS khác, ứng dụng Java **không trực tiếp nhận TLS peer certificate gốc** từ phiên frontend.
- Nếu ứng dụng cần biết identity ở layer 7, thiết kế cơ chế truyền **trusted, integrity-protected identity** từ gateway/ingress đã cấu hình; không tin header client tự gửi như `X-Client-Cert` hay `X-User`.
- Với quyền nghiệp vụ, phải mapping certificate identity với partner/service account, kiểm tra revoked/disabled identity, scopes và tenant ACL.
- Khả năng truy xuất certificate details/header từ ALB cần được đối chiếu docs/edition; **không tự giả định ALB luôn gửi một header chứa client DN**.

Client certificate chỉ xác nhận sở hữu private key được CA tin cậy cấp, không chứng minh cá nhân phía sau còn được phép làm nghiệp vụ. Khi partner mất quyền, thu hồi/mất hiệu lực quyền tại gateway/backend ngay cả khi cert còn hạn.

### 7.1. Kiểm thử mTLS của client

~~~bash
# Chỉ với endpoint thử nghiệm thực sự đã cấu hình mTLS.
curl --verbose \
  --cacert ./trusted-server-ca.pem \
  --cert ./partner-client.crt \
  --key ./partner-client.key \
  https://partner-api.example.com/health

# Không có --cert phải bị từ chối tại TLS layer/gateway
# khi listener cấu hình client certificate bắt buộc.
curl --verbose --cacert ./trusted-server-ca.pem \
  https://partner-api.example.com/health
~~~

Dùng private key sandbox có quyền file hạn chế. Không đưa key/cert cá nhân thật lên chat, repository hoặc CI logs. Nếu dùng client auth tại ALB, khi request tới Spring Boot đi qua HTTPS re-encryption, xác minh lại rằng **app chưa coi TLS backend là chứng nhận user cuối**.

## 8. TLS nội bộ và Private Certificate Authority (PCA)

Khi hai dịch vụ Java kết nối qua internal DNS, public CA không nhất thiết được sử dụng. **Private Certificate Authority (PCA)** trong Certificate Management Service cung cấp CA root/intermediate và phát hành **private certificates** cho server/client; các certificate này chỉ được tin sau khi trust root/intermediate được phân phối hợp lệ.

Thiết kế mẫu:

~~~text
Enterprise Offline Root CA (bảo vệ nghiêm ngặt)
  |
  +-- Intermediate CA: prod-services
  |      +-- server: order-api.prod.svc.internal
  |      +-- client: billing-worker.prod
  |
  +-- Intermediate CA: nonprod-services
         +-- server: order-api.dev.svc.internal
         +-- client: test-runner.dev
~~~

Đây là cách tổ chức **gợi ý**; khi dùng PCA được quản lý, việc cấp phát root/intermediate và mức kiểm soát private key phụ thuộc sản phẩm/edition. Mục đích là cô lập trust domain và giới hạn phạm vi ảnh hưởng nếu một intermediate CA hoặc workload certificate bị lộ.

### 8.1. Quy tắc phát hành

1. Server certificate có `SAN DNS:order-api.prod.svc.internal`, EKU `serverAuth` và key pair phù hợp policy.
2. Client certificate có danh tính service ổn định trong SAN (URI hoặc DNS theo PKI policy), EKU `clientAuth`.
3. Certificate ngắn hạn khi cơ chế rotation tự động hỗ trợ; đặt alert trước ngày hết hạn.
4. Không chia sẻ **một private key cho tất cả Pods/tenant** khi cần định danh khác nhau.
5. Không copy private root CA key vào Kubernetes Secret dùng chung.
6. Phân phối trust anchors qua kênh được quản lý và xác thực nguồn; không lấy CA từ response network không được tin.
7. Giữ overlap hai CA/chain khi rotation, kiểm thử trust transition trước khi thu hồi chain cũ.
8. Thu hồi certificate bị lộ và **vô hiệu hóa identity** ở authorization policy; không chỉ chờ cert hết hạn.

Private CA không làm bỏ qua kiểm soát egress hoặc RAM: client mTLS trong cùng mesh vẫn cần giới hạn quyền truy cập OSS, RDS, KMS và dịch vụ khác.

## 9. TLS phía Spring Boot server: direct HTTPS

Trường hợp **Java trực tiếp terminate HTTPS** (ECS private service hoặc backend HTTPS của ALB), Spring Boot 3.x hỗ trợ Java keystore, và các phiên bản mới hỗ trợ **SSL bundles**.

### 9.1. Chuẩn bị keystore/truststore

Ví dụ server certificate, chain và private key đã được cấp **trong sandbox**; đóng thành PKCS#12 bằng lệnh OpenSSL tương tác:

~~~bash
# Chạy trên máy xây dựng/secret management được phép.
# Không in passphrase vào shell history hoặc CI logs.
openssl pkcs12 -export \
  -inkey server.key \
  -in server.crt \
  -certfile intermediate-chain.pem \
  -name order-api \
  -out server.p12
~~~

Lệnh hỏi mật khẩu khi tạo `server.p12`. Không nhúng private key/password vào Docker image hoặc `application.yml`. Dùng secret volume/secret store với quyền file tối thiểu và cơ chế rotation.

Trong truststore của server mTLS, chỉ import **CA có quyền cấp client certificates**, không import mọi public CA vì việc đó sẽ khiến bất kỳ client certificate công khai đủ điều kiện đều có thể vượt qua bước xác minh CA nếu thiếu authorization khác.

### 9.2. Spring Boot SSL bundle (JKS/PKCS12)

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    bundle: order-server
    client-auth: need

spring:
  ssl:
    bundle:
      jks:
        order-server:
          key:
            alias: order-api
          keystore:
            location: file:/run/secrets/tls/server.p12
            password: "${TLS_KEYSTORE_PASSWORD}"
            type: PKCS12
          truststore:
            location: file:/run/secrets/tls/trusted-client-ca.p12
            password: "${TLS_TRUSTSTORE_PASSWORD}"
            type: PKCS12
~~~

Đây là cấu hình **mTLS bắt buộc client certificate** dành cho Spring Boot phiên bản có hỗ trợ SSL bundle và embedded server tương ứng. `server.ssl.client-auth: need` yêu cầu cert của client. Nếu chỉ cần **server-only TLS**, có thể bỏ `client-auth` và client truststore; nếu yêu cầu “có cert thì kiểm tra” nhưng không bắt buộc, semantics `want` khác `need` và có thể gây bypass khi app lầm tưởng mọi kết nối đều được xác thực client.

**Điều kiện quan trọng:** muốn cấu hình trên hoạt động, phải có `server.p12` chứa private key+chain, `trusted-client-ca.p12` chứa trust anchors phù hợp, secrets/password được inject vào environment theo cách an toàn, và endpoint/ingress/network thực sự trỏ tới port 8443. Cấu hình SSL bundle không tự làm ALB chọn HTTPS backend hoặc enable TLS phía public listener.

### 9.3. Nếu Spring Boot đứng sau ALB

- ALB frontend HTTPS + backend **HTTP**: cấu hình TLS trong Spring Boot không cần cho đường ALB→backend nếu backend thực dùng 8080 plaintext; hãy mô tả điều đó trong risk register.
- ALB frontend HTTPS + backend **HTTPS**: group chọn HTTPS, port map tới 8443, health checks và certificate/trust phù hợp. Không trộn HTTP health check và HTTPS backend khi server chỉ phục vụ một trong hai.
- Java server mTLS behind ALB: server sẽ yêu cầu client cert **từ ALB ở chặng thứ hai**, không phải cert của browser trên chặng đầu. Đây là thiết kế khác với mTLS frontend. Phải xem **ALB có thể xuất trình client cert tới backend hay không**, không tự bật `client-auth: need` trên Java khi ALB không có identity tương ứng.

Nếu cần **TLS passthrough và Java trực tiếp nhận browser client cert**, dùng cân bằng tải L4 TCP tương thích, thiết kế routing và chứng chỉ đúng theo khả năng sản phẩm; không nhầm với HTTP layer proxy.

## 10. Java 17 HttpClient: xác minh server và mTLS client

JDK `java.net.http.HttpClient` xác minh server certificate và hostname theo hệ thống trust mặc định khi gọi HTTPS chuẩn. Với private CA, phải thêm truststore. Với mTLS, cần cả **truststore của CA server** và **keystore có certificate + private key client**.

### 10.1. Code mẫu với PKCS12 được quản lý riêng

~~~java
package example.security.tls;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.time.Duration;

import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTlsClient {

    private static KeyStore loadStore(Path file, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(file)) {
            store.load(in, password);
        }
        return store;
    }

    public static HttpClient create(
            Path clientStorePath,
            char[] clientStorePassword,
            Path trustedCaStorePath,
            char[] caStorePassword) throws Exception {

        KeyStore clientKeys =
                loadStore(clientStorePath, clientStorePassword);

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientKeys, clientStorePassword);

        KeyStore trust = loadStore(trustedCaStorePath, caStorePassword);
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(kmf.getKeyManagers(), tmf.getTrustManagers(), null);

        return HttpClient.newBuilder()
                .sslContext(tls)
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    public static void main(String[] args) throws Exception {
        // Ví dụ sandbox: secret files đã được mount từ secret manager.
        char[] clientPassword =
                System.getenv("TLS_CLIENT_STORE_PASSWORD").toCharArray();
        char[] trustPassword =
                System.getenv("TLS_TRUST_STORE_PASSWORD").toCharArray();

        try {
            HttpClient http = create(
                Path.of("/run/secrets/tls/client.p12"),
                clientPassword,
                Path.of("/run/secrets/tls/trusted-server-ca.p12"),
                trustPassword);

            HttpRequest req = HttpRequest.newBuilder(
                    URI.create("https://order-api.prod.svc.internal:8443/health"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            HttpResponse<String> response =
                http.send(req, HttpResponse.BodyHandlers.ofString());

            System.out.println("status=" + response.statusCode());
        } finally {
            java.util.Arrays.fill(clientPassword, '\0');
            java.util.Arrays.fill(trustPassword, '\0');
        }
    }
}
~~~

Điểm bảo mật:

- Không có `TrustManager` chấp nhận tất cả cert, `HostnameVerifier` luôn true hoặc `-Dcom.sun.net.ssl.checkRevocation=false` chỉ để vượt lỗi.
- Dùng hostname **nằm trong SAN** của certificate. `.internal` ở ví dụ chỉ có khi DNS/route được cấu hình thật.
- Keystore chứa **client private key**, truststore chứa **CA của server**; không hoán đổi.
- Password lấy qua environment để minh họa; production có thể dùng secret volume/secret API, tránh dump environment và không gửi password qua CLI arguments.
- `main` giả định biến môi trường tồn tại; bản production cần validate missing secret trước khi gọi `toCharArray()` để tránh NullPointerException.
- Java 17 `HttpClient` không triển khai `AutoCloseable`; không viết `try (HttpClient ...)` trên Java 17.
- `HttpClient` có thể tái sử dụng; khi thay client cert/truststore, cần thiết kế **recreate client/SSLContext** hoặc framework reload được hỗ trợ, không giả định đổi file dưới `/run/secrets` sẽ cập nhật TLS context của client đang sống.
- Đoạn code chỉ kiểm chứng lớp TLS/HTTP, chưa có authorization token hoặc retry budget; ứng dụng nghiệp vụ cần bổ sung.

### 10.2. Server certificate validation và auth ở client

**mTLS không thay thế application auth.** Ngay cả khi server xác thực client certificate, API vẫn phải kiểm tra JWT/service identity, scopes, user/tenant authorization và rate limit. Với API có cả mTLS và bearer token, hãy xác định rõ policy: xác thực cả hai, mapping giữa cert subject/SPIFFE identity và JWT subject hay chỉ một loại phù hợp.

## 11. ACK và Alibaba Cloud Service Mesh (ASM): mTLS east–west

ASM cung cấp cơ chế mTLS cho traffic giữa các workload có sidecar proxy (tùy mesh mode/phiên bản) mà không buộc Spring Boot phải tự cấp certificate mỗi Pod. Control plane quản lý identity theo Kubernetes ServiceAccount, certificate issuance và rotation.

~~~mermaid
flowchart LR
    JA["Spring Boot Pod A"] --> SA["Envoy sidecar A"]
    SA -->|"mTLS giữa proxies"| SB["Envoy sidecar B"]
    SB --> JB["Spring Boot Pod B"]
    CA["ASM control plane/CA"] -. "Workload cert rotation" .-> SA
    CA -. "Workload cert rotation" .-> SB
~~~

**Ranh giới:** Proxy A → Proxy B được bảo vệ bằng mTLS; **Java process → sidecar trong cùng Pod** và **sidecar → Java process** có thể là plaintext trên loopback/local interface. Đây là kiến trúc **workload-to-workload mTLS**, không phải một phiên TLS kết thúc trực tiếp trong Java process. Nếu requirement bắt buộc app tự giữ private key/terminate TLS, cần thiết kế khác hoặc bổ sung app-level TLS.

### 11.1. PERMISSIVE và STRICT

| Chế độ | Hành vi | Khi sử dụng |
|---|---|---|
| `PERMISSIVE` | Workload có thể chấp nhận plaintext và mTLS tùy policy | Giai đoạn chuyển đổi khi vẫn có client chưa vào mesh |
| `STRICT` | Chỉ chấp nhận mTLS đối với phạm vi policy áp dụng | Production đã xác minh tất cả clients được mesh hỗ trợ |
| `DISABLE` | Tắt mTLS theo nơi hỗ trợ | Chỉ khi có lý do đặc biệt; không dùng để khắc phục nhanh sự cố không rõ nguyên nhân |

Với sidecar hai phía được inject đúng, ASM có thể tự thiết lập mTLS. Nhưng **không kết luận toàn namespace đang STRICT chỉ vì thấy một vài connections có mTLS**. Trong giai đoạn PERMISSIVE, plaintext clients vẫn có thể kết nối. Muốn chứng minh bắt buộc, phải kiểm tra policy và negative test một client ngoài mesh.

### 11.2. PeerAuthentication trong ASM/Istio

~~~yaml
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: require-mtls
  namespace: order-prod
spec:
  mtls:
    mode: STRICT
~~~

YAML là chính sách mẫu cho môi trường ASM/Istio có hỗ trợ CRD `security.istio.io/v1`; một số phiên bản sử dụng `v1beta1`. Phải kiểm tra `kubectl api-resources` và docs đúng version. `STRICT` trên namespace `order-prod` có thể khiến các clients **không có sidecar, legacy agents, startup probes hoặc một số gateway hops** thất bại; chuyển đổi bằng PERMISSIVE/canary trước và test đầy đủ.

### 11.3. AuthorizationPolicy giới hạn service identity

~~~yaml
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: order-api-allow-billing
  namespace: order-prod
spec:
  selector:
    matchLabels:
      app: order-api
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - "cluster.local/ns/billing-prod/sa/billing-worker"
      to:
        - operation:
            methods: ["GET", "POST"]
            paths: ["/internal/orders/*"]
~~~

**Chỉ là policy mẫu**: tên namespace/service account, trust domain, HTTP path và port phải khớp workload thực, các policies khác cũng có thể ảnh hưởng. Trong Istio/ASM, khi một workload có ít nhất một ALLOW policy áp dụng, requests không match sẽ bị từ chối theo logic authorization của mesh; cần benchmark/test mọi routes, health endpoints và cách xử lý gRPC. Dùng `PeerAuthentication` (xác thực peer) **cùng** `AuthorizationPolicy` (quyền truy cập), không dùng policy sau khi chưa chắc identity được xác thực.

### 11.4. Ingress và egress trong mesh

- **ASM ingress gateway mTLS:** client bên ngoài trình cert, ingress xác minh bằng CA; authorization theo client principal/SPIFFE khi có cấu hình phù hợp.
- **East–west:** sidecar↔sidecar dùng mTLS khi cả hai thuộc mesh/correct policy.
- **ASM egress gateway:** có thể nâng cấp kết nối ra ngoài thành mTLS tới đối tác, theo cấu hình. App có thể gửi plaintext tới local proxy rồi egress gateway thiết lập mTLS ra ngoài — **phải ghi rõ plaintext tồn tại trước gateway**.
- Mesh không tự quản toàn bộ RDS/OSS traffic: external services, direct IP, DNS exceptions và bypass routes cần được kiểm tra, không giả định tất cả network flows đều nằm trong proxy path.

## 12. ACK Ingress, certificate secrets và tránh rò private key

Không có ASM, ACK thường dùng ALB Ingress Controller, Nginx ingress controller hoặc gateway. Từng loại có cách quản lý TLS khác nhau:

| Lớp | Certificate đặt ở đâu | Cần kiểm chứng |
|---|---|---|
| ALB HTTPS listener | Certificate Management Service/ALB binding | Certificate, SNI, TLS policy, mTLS edition, backend protocol |
| Nginx Ingress TLS | Kubernetes TLS Secret hoặc secret integration | `tls.crt`/`tls.key`, namespace, RBAC, ingress host và rotation |
| Spring Boot TLS | Java keystore/secret mount | SAN/chain, password, listener port và keystore reload |
| ASM ingress gateway | Mesh gateway secret/certificate management | Client CA, SDS/rotation, AuthorizationPolicy |
| L4 passthrough | TLS keys ở backend app | Backend identity, SNI/routing, L4 listener và certificate rotation |

Trong Kubernetes, `Secret` không tự động là kho an toàn nếu RBAC quá rộng, mã hóa at rest không được bật phù hợp hoặc key bị in trong pod spec/log. Dùng secret management/CSI driver theo policy, giới hạn người có quyền `get/list/watch secrets`, audit truy cập và bảo vệ etcd/KMS encryption.

Dùng `kubectl describe pod` hoặc dump deployment khi debug có thể lộ secret values qua biến môi trường/args nếu cấu hình sai; tránh chia sẻ output nguyên văn. **Không commit `tls.key` vào Git** chỉ vì manifest `Ingress` cần `secretName`.

## 13. TLS tới RDS MySQL: cần xác thực hostname, không chỉ bật SSL

Alibaba Cloud **RDS for MySQL** có tính năng **SSL encryption** theo version/edition. Theo tài liệu cập nhật tháng 10/2026:

- SSL encryption **có thể đang tắt mặc định**, không nên suy ra từ việc endpoint private.
- Có thể bật cho **internal endpoint hoặc public endpoint** theo điều kiện service; tài liệu có cảnh báo **chỉ một endpoint được bảo vệ tại một thời điểm** ở chế độ được mô tả.
- Bật/tắt SSL có thể làm instance restart và primary/secondary switchover tùy engine/version; lên lịch và kiểm tra kết nối lại.
- **Forceful SSL** chỉ hỗ trợ các engine/minor versions nhất định; khi bật sẽ từ chối clients plaintext.
- Read-only instances và proxy/read-write splitting endpoint có thể cần cấu hình TLS riêng.
- RDS MySQL trong tài liệu này **không hỗ trợ xác thực client identity bằng client TLS certificate**, nên không gọi đó là mutual TLS RDS; dùng DB account/privileges, network allowlist và SSL server auth.

### 13.1. Năm mức `sslMode` của MySQL Connector/J

| Mode | Mã hóa? | Kiểm tra CA? | Kiểm tra hostname? | Khuyến nghị |
|---|---|---|---|---|
| `DISABLED` | Không | Không | Không | Tránh trên đường có yêu cầu encryption |
| `PREFERRED` | Thử TLS nhưng có thể fallback | Không đảm bảo | Không | Không đạt tiêu chí bắt buộc TLS |
| `REQUIRED` | Có, không fallback plaintext | Không bảo đảm đủ | Không | Chỉ bắt buộc encryption; không chống MITM đủ |
| `VERIFY_CA` | Có | Có | Không | Tốt hơn REQUIRED nhưng chưa xác minh tên endpoint |
| **`VERIFY_IDENTITY`** | Có | Có | **Có** | Ưu tiên khi endpoint/SAN hợp lệ và certificate chain được trust |

`VERIFY_IDENTITY` là lựa chọn bảo vệ mạnh khi có **CA hợp lệ và hostname của endpoint đúng certificate**. Nếu server certificate không chứa hostname alias đang dùng, hãy sửa endpoint/certificate theo quy định, **không** tự hạ xuống `REQUIRED` rồi tuyên bố hoàn thành bảo mật.

### 13.2. Spring Boot và MySQL Connector/J

Một cấu hình minh họa khi RDS SSL đã bật và CA/truststore đã được cấp:

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://my-rds-instance.mysql.rds.aliyuncs.com:3306/orders?sslMode=VERIFY_IDENTITY&trustCertificateKeyStoreUrl=file:/run/secrets/db/rds-ca.jks"
    username: "order_app"
    password: "${DB_PASSWORD}"
    hikari:
      maximum-pool-size: 12
      connection-timeout: 2000
~~~

**Điều kiện**: URL hostname, RDS edition, truststore JKS, driver version và method load truststore phải phù hợp với tài liệu MySQL Connector/J đang dùng. Nếu truststore cần password, cấu hình qua properties/secret injection an toàn, không đưa vào JDBC URL trong log hoặc Git. Bản production nên đưa JDBC URL và truststore path qua config server/secret store, kiểm tra cách Spring/Hikari escape URL/secret.

Tài liệu RDS cung cấp `ApsaraDB-CA-Chain.pem` và có thể cung cấp JKS truststore; phải kiểm tra trust anchor đang dùng và chính sách thay CA/rotation. Không import tất cả certificate vô tội vạ vào JVM default truststore.

### 13.3. Xác minh bằng MySQL session

~~~sql
-- Chạy trong connection của ứng dụng hoặc phiên kiểm thử:
SHOW STATUS LIKE 'Ssl_cipher';
SHOW STATUS LIKE 'Ssl_version';
~~~

`Ssl_cipher` không rỗng cho biết session đó đang mã hóa; để xác nhận **server identity validation** vẫn cần kiểm tra cấu hình client `VERIFY_IDENTITY` và negative tests với CA/hostname sai. Kết quả `Ssl_cipher` không chứng minh client đã kiểm tra hostname.

## 14. TLS tới OSS: HTTPS và bucket policy bắt buộc

Alibaba Cloud Object Storage Service hỗ trợ HTTP và HTTPS. **Chỉ sử dụng URL `https://` trong code chưa đủ** nếu một client hoặc presigned URL khác vẫn có thể gọi bucket qua HTTP. Dùng **OSS bucket policy** để từ chối requests không có secure transport.

Ví dụ bucket policy theo tài liệu OSS, thay tên bucket bằng giá trị thực trước khi deploy:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": ["oss:*"],
      "Principal": ["*"],
      "Resource": [
        "acs:oss:*:*:my-private-bucket",
        "acs:oss:*:*:my-private-bucket/*"
      ],
      "Condition": {
        "Bool": {
          "acs:SecureTransport": ["false"]
        }
      }
    }
  ]
}
~~~

**Cảnh báo:** policy có hiệu lực đối với bucket thật, gồm cả tác vụ quản trị/data clients theo điều kiện policy. Chỉ áp trong sandbox sau khi backup policy hiện tại và test các clients hợp lệ. Phạm vi syntax/ARN/account placeholder phải được kiểm tra trong OSS console trước khi publish; cách nhập từ console **Access Method = HTTP → Deny** cũng được tài liệu OSS mô tả.

| Biện pháp | Mục tiêu |
|---|---|
| HTTPS endpoint + Java SDK verify CA/hostname | Bảo vệ kết nối ứng dụng → OSS |
| Bucket policy deny HTTP | Không cho clients bypass bằng HTTP |
| RAM/STS least privilege | Giới hạn ai được GET/PUT/LIST/DELETE object |
| Bucket ACL = private và object ACL policy | Ngăn public exposure ngoài ý muốn |
| SSE-KMS/SSE-OSS | Mã hóa object at rest; **khác với TLS in transit** |
| PrivateLink/internal endpoint khi phù hợp | Network isolation; **không thay thế xác thực TLS** |
| Presigned URL thời hạn ngắn | Giới hạn phạm vi/thời gian quyền tạm; URL vẫn là bearer capability |
| Log redaction | Không ghi signature/query/token vào access logs ứng dụng |

Nếu dùng **custom domain** cho OSS hoặc dùng **CDN**, phải cấu hình certificate cho **domain thực mà client truy cập** trên OSS/CDN; certificate mặc định của endpoint Alibaba không tự bao phủ `files.example.com`.

## 15. TLS tới Tair/Redis và các API cloud khác

Tair (Redis OSS-compatible) hỗ trợ TLS tùy edition/engine/minor version. Alibaba Cloud có chính sách nâng cấp từ SSL cũ sang TLS từ 2023; không mặc định mọi instance đều có cùng port/protocol. Với Java Lettuce/Redisson/Jedis, cần:

1. Bật TLS trên instance/endpoint theo edition được hỗ trợ.
2. Kết nối bằng URI/protocol/config TLS tương thích, ví dụ `rediss://...` khi client hỗ trợ.
3. Trust đúng CA và xác minh hostname/peer nếu client có cấu hình.
4. Sử dụng Redis ACL/password/identity phù hợp và network allowlist; TLS **không thay thế Redis authentication**.
5. Đo connection handshakes, throughput và CPU/latency; không mở plaintext fallback vì kết nối lỗi.
6. Tách TLS failover/rotation test khỏi lỗi protocol/Redis command.

Alibaba Cloud OpenAPI/STS/KMS, Model Studio, OSS và đối tác SaaS thường có HTTPS endpoints; ứng dụng Java/SDK cần đúng **Region, hostname, TLS validation và signing/token authorization**. **TLS chỉ xác thực server**, còn request tới OSS/OpenAPI vẫn cần RAM/STS/AccessKey signing hoặc API key theo sản phẩm.

## 16. Xác thực “đầu cuối” có nhiều tầng

Trong tài liệu thiết kế, **end-to-end authentication** nên được phát biểu cụ thể:

| Tầng | Ví dụ danh tính | Cơ chế xác thực | Quyền cần kiểm tra tiếp |
|---|---|---|---|
| Public client → ALB | Browser nhận biết `api.example.com` | Public server certificate / hostname verification | Chưa chứng minh người dùng đã đăng nhập |
| Partner → ALB | Partner client certificate | ALB listener mTLS với trusted CA | Partner có quyền API nào? |
| ALB → Spring Boot | ALB/network identity hoặc HTTPS backend | Backend TLS/mTLS khi topology hỗ trợ | App cần tin identity forwarding thế nào? |
| Workload A → B trong ASM | SPIFFE/service account principal | Sidecar mTLS | AuthorizationPolicy; business tenant ACL |
| Spring Boot → RDS | RDS endpoint hostname | JDBC `VERIFY_IDENTITY` | DB user/privileges; SQL/table/row auth |
| Spring Boot → OSS | Bucket endpoint hostname | HTTPS + TLS validation | RAM/STS + bucket/object policy |
| Spring Boot → OpenAPI | API endpoint hostname | HTTPS + TLS validation | Signed request/API key permission |
| User → application | OIDC/JWT/session | Signature, issuer, audience, expiration | RBAC/ABAC, resource owner, authorization |

**mTLS khẳng định workload/certificate identity, không xác nhận quyền nghiệp vụ của mọi người dùng đứng sau workload đó.** Với một backend đại diện nhiều tenants, không gắn mọi requests vào một client cert rồi bỏ `tenantId`/ACL.

### 16.1. Bảo vệ header identity được forward

Gateway TLS-terminating có thể thêm metadata như `X-Forwarded-Proto`, `X-Forwarded-For` hoặc client identity header. Những header này **phải được chuẩn hóa tại trusted proxy**:

- Proxy xóa hoặc ghi đè các header cùng tên do client gửi.
- Backend chỉ chấp nhận traffic từ proxy/ingress tin cậy, bảo vệ bằng SG/NetworkPolicy/mTLS hoặc signed header.
- Nếu cần client identity, dùng format được gateway hỗ trợ và verify provenance; không parse một header do browser tự khai.
- App dùng authorization sau authentication, tránh cho client tự đưa `tenant_id`, `role=admin` hoặc certificate DN.
- Phải nhận biết `https` ở frontend thông qua trusted forwarded headers để tạo đúng redirect/secure cookies, không tin `X-Forwarded-Proto` từ bất kỳ IP nào.

## 17. Truststore, keystore và quản lý secrets

### 17.1. Phân biệt các kho

~~~text
server-keystore.p12
  - server private key
  - server leaf certificate
  - intermediate certificate chain

server-truststore.p12
  - trusted CA để xác minh client cert (nếu mTLS)

client-keystore.p12
  - client private key
  - client certificate chain

client-truststore.p12
  - trusted CA để xác minh server certificate
~~~

**Keystore và truststore không phải đồng nghĩa.** Có thể cùng format JKS/PKCS12, nhưng nội dung và quyền cần cấp khác nhau. Root CA **private key** không được đưa vào một workload keystore thông thường.

### 17.2. Kênh lưu trữ an toàn

- Dùng Certificate Management Service/Private CA cho phát hành; dùng Alibaba Cloud KMS/Secrets Manager hoặc hệ quản lý secret được phê duyệt để phân phối key/passphrase.
- Trong ACK, dùng RBAC/Secret/CSI secret mounts phù hợp; giới hạn Pod ServiceAccount, có encryption at rest và audit.
- Trong ECS, chạy Java bằng service account, file owner/permissions đủ chặt (ví dụ `chmod 600` và group đúng), không để key trong shared world-readable path.
- Không lưu secrets trong Docker image, Git repo, chat, Terraform state không được mã hóa, debug log, systemd command-line arguments hoặc CI artifact.
- Rotations cần xem xét **process reload/certificate reload**; thay file keystore không có nghĩa JVM tự sử dụng certificate mới ngay.
- Khi bí mật bị lộ, không chỉ thay password của keystore: cần **revoke/replace certificate và rotate private key** nếu key bị lộ.

### 17.3. KMS và TLS là hai việc khác nhau

KMS quản lý encryption keys và secrets, **không tự bật TLS** cho mọi connection. Một object OSS dùng SSE-KMS được mã hóa khi lưu, nhưng download qua HTTP vẫn có nguy cơ bị nghe lén; ngược lại HTTPS bảo vệ đường truyền nhưng không bảo đảm dữ liệu sau khi lưu được mã hóa. Hai lớp phải được cấu hình và đánh giá độc lập.

## 18. TLS security policy: phiên bản, thuật toán và compatibility

| Lựa chọn | Mục tiêu | Lưu ý |
|---|---|---|
| TLS 1.3 | Giao thức hiện đại, cipher suites tốt | Client cũ hoặc proxy cũ có thể không hỗ trợ |
| TLS 1.2 | Độ tương thích cao với Java hiện đại và backend services | Chọn cipher suites mạnh, tránh algorithms yếu |
| TLS 1.0/1.1 | Legacy | Đã bị loại khỏi khuyến nghị hiện đại; không bật chỉ để tránh nâng cấp client |
| Cipher suites | Ưu tiên AEAD, ECDHE/FWD secrecy ở chế độ phù hợp | Policy trên ALB/CLB khác JVM; kiểm thử client thật |
| Certificate RSA/ECDSA | Chọn phù hợp compatibility và hiệu năng | ALB có lựa chọn theo SNI/cipher/cert type |
| HSTS | Giảm downgrade ở browser sau khi policy được biết | Chỉ cho public HTTPS domain; đánh giá subdomains/preload |
| Client authentication | mTLS tùy trust domain | Không thể áp mọi browser/user thông thường |
| Certificate chain | Đúng leaf/intermediates/root trust | Không phát root private key ra client |

Không nên cố viết một cipher list duy nhất cho ALB, nginx, JVM và RDS. Chúng có **supported policies và certificate formats khác nhau**. Lựa chọn chuẩn là dùng policy mạnh nhất có thể mà vẫn đáp ứng client compatibility có kiểm chứng, theo chuẩn bảo mật của tổ chức. Kiểm thử Java 17, browser hiện đại, mobile SDK và những partner integration thực.

### 18.1. Khi client cũ chỉ hỗ trợ TLS 1.0

Không hạ chính sách toàn hệ thống xuống TLS 1.0 để phục vụ một partner cũ. Phương án an toàn hơn:

1. Đánh giá phạm vi bắt buộc và deadline nâng cấp phía partner.
2. Nếu buộc duy trì tạm, cô lập một endpoint/segment cụ thể và có monitoring, exception approval, expiry date.
3. Không cho endpoint legacy truy cập cùng tài nguyên nhạy cảm nếu không có tầng bảo vệ bổ sung.
4. Loại bỏ exception theo lịch đã duyệt.

## 19. Vòng đời certificate: cấp → triển khai → giám sát → đổi → thu hồi

~~~mermaid
flowchart LR
    CSR["CSR / key generation"] --> ISSUE["CA issuance"]
    ISSUE --> STORE["Secret storage / inventory"]
    STORE --> DEPLOY["ALB / ECS / ACK / ASM deployment"]
    DEPLOY --> VERIFY["Check chain/SAN/expiry/handshake"]
    VERIFY --> MON["Expiry + error rate monitoring"]
    MON --> RENEW["New certificate/key issuance"]
    RENEW --> OVERLAP["Overlap trust & canary rollout"]
    OVERLAP --> RETIRE["Revoke/retire old identity & key"]
    RETIRE --> MON
~~~

### 19.1. Đừng nhầm subscription renewal với certificate replacement

Tài liệu Certificate Management Service 2026 phân biệt:

- **Renew subscription**: gia hạn quyền sử dụng dịch vụ/plan theo hợp đồng.
- **Issue new certificate**: CA cấp một certificate có hiệu lực cụ thể.
- **Deploy new certificate**: cập nhật listener/ingress/server thực tế.
- **Managed/hosted service**: một số loại certificate có thể tự động apply/deploy theo điều kiện tính năng và cấu hình; không áp cho mọi uploaded cert/server/Region.
- **Certificate expiry**: certificate cũ không tự kéo dài hạn chỉ vì subscription đã được gia hạn.

Trong Certificate Management Service V2.0, có khác biệt với V1.0 cũ; tài liệu 2026 mô tả **automatic hosting không đồng nghĩa tự động mua gia hạn subscription** và một số deployment tự quản cần cơ chế riêng. Do đó phải kiểm chứng **certificate đang được server/ALB thật sự trình ra**, không chỉ nhìn trạng thái “Renewed” ở console.

### 19.2. Xoay vòng tránh downtime

1. Inventory certificate ID, SANs, chủ sở hữu, đích deployment, hạn hết hạn và trust anchors của clients.
2. Tạo certificate/key mới; nếu đổi CA root/intermediate, **phân phối trust mới đến client trước**.
3. Deploy canary trên một listener/Pod/endpoint; kiểm tra handshake với truststore cũ và mới khi cần.
4. Với ALB, cập nhật listener certificate/CA trust settings theo cơ chế sản phẩm; với Java/Pod, xác định cách reload/restart êm.
5. Theo dõi TLS handshake failures, 4xx/5xx, latency, RDS/OSS connection errors và user impact.
6. Rollout toàn bộ, giữ overlap đủ lâu cho clients/connection pools cũ đổi cert.
7. Xác minh thumbprint và expiry trên mọi public/private endpoint; không chỉ tin deployment job thành công.
8. Thu hồi/disable old identity/key và xóa secret bản cũ theo policy, nhưng **không phá trust của clients chưa di chuyển** trước khi xác nhận.

**Cert rotation mTLS** có thể làm mất kết nối nếu server truststore chỉ tin một root và client/server được rollout lệch thời điểm. Plan tốt nhất có **dual-trust overlap** và negative tests sau khi old root bị thu hồi.

## 20. Lệnh kiểm tra certificate, TLS phiên bản và hostname

Chỉ kiểm thử các domain/endpoint của sandbox hoặc hệ thống đã cho phép.

### 20.1. Kiểm tra public HTTPS

~~~bash
# Kiểm tra hostname, chain và thời gian trên endpoint public.
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -showcerts </dev/null
~~~

Cần xem `Verify return code: 0 (ok)`, chain, SAN/hostname, TLS version, cipher và chứng chỉ thực được server gửi. Dùng `-servername` để gửi SNI. Nếu server sử dụng private CA, thêm `-CAfile private-root-ca.pem` đã được tin cậy và tải qua kênh xác thực. **Không dùng `curl -k` hoặc `openssl s_client` không có bước verify rồi coi đó là bằng chứng an toàn.**

### 20.2. Xem hạn và SAN certificate được lưu cục bộ

~~~bash
openssl x509 \
  -in server.crt \
  -noout -subject -issuer -dates \
  -ext subjectAltName
~~~

### 20.3. Kiểm tra endpoint private HTTPS

~~~bash
curl --verbose \
  --cacert ./approved-private-ca.pem \
  --connect-timeout 3 --max-time 8 \
  https://order-api.prod.svc.internal:8443/health
~~~

### 20.4. Positive và negative mTLS

~~~bash
# Positive: client cert/key được CA tin cậy cấp.
curl --verbose \
  --cacert ./server-ca.pem \
  --cert ./authorized-client.crt \
  --key ./authorized-client.key \
  https://secure-api.example.com/health

# Negative: không đưa client cert.
curl --verbose \
  --cacert ./server-ca.pem \
  https://secure-api.example.com/health

# Negative: dùng client certificate từ CA không được tin.
curl --verbose \
  --cacert ./server-ca.pem \
  --cert ./wrong-client.crt \
  --key ./wrong-client.key \
  https://secure-api.example.com/health
~~~

Với `curl`, có thể handshake lỗi/connection reset hoặc gateway HTTP error tùy stack; test nên dựa trên **việc access bị từ chối và log xác thực**, không chỉ một mã HTTP cố định. Không dùng certificate/key khách hàng thật trong lab.

### 20.5. Java TLS debug khi thật sự cần

~~~bash
# Bật tạm trên sandbox; output có thể rất chi tiết và nhạy cảm.
java -Djavax.net.debug=ssl:handshake \
  -jar order-api.jar
~~~

Java debug TLS có thể in handshake metadata, certificate details, endpoints và cấu trúc phiên, gây log volume lớn. Không bật thường trực trên production hoặc gửi raw debug logs ra ticket/chat. Nếu cần production, kích hoạt có thời hạn, giới hạn quyền truy cập và thu hồi log theo policy.

## 21. Troubleshooting: TLS handshake, hostname và route

| Triệu chứng | Khả năng nguyên nhân | Bước xác minh |
|---|---|---|
| `PKIX path building failed` | CA không nằm trong truststore, thiếu intermediate, truststore sai | Xem chain qua `openssl`, xác nhận CA đã được phê duyệt |
| `No subject alternative DNS name matching` | Endpoint hostname không nằm trong SAN | Sửa endpoint hoặc cấp cert có SAN phù hợp |
| `certificate_unknown` | CA bị từ chối, client cert không hợp lệ hoặc thiếu trust | Xem server/client truststore và mTLS peer logs |
| `bad_certificate` / `certificate_required` | Client certificate sai/hết hạn/không gửi | Kiểm tra client PKCS12 và ALB/Java mTLS config |
| `handshake_failure` | Cipher suites/TLS version hoặc client-auth không tương thích | So TLS policy và versions của JDK/ALB |
| `protocol_version` | Client TLS cũ, server tắt TLS 1.0/1.1 | Nâng cấp client; chỉ ngoại lệ có đánh giá |
| `502 Bad Gateway` sau ALB đổi HTTPS backend | Backend đang listen HTTP hoặc TLS/health check sai | Kiểm tra server group HTTPS, port, cert, health checks |
| RDS `SSL connection error` | SSL feature chưa bật, endpoint khác, trust/hostname không đúng | RDS SSL tab, JDBC mode, truststore, session cipher |
| Java gọi OSS bị `SSLHandshakeException` | URL endpoint alias/certificate hoặc proxy TLS sai | Kiểm tra hostname, CA, Region, custom domain |
| Một số Pod lỗi sau rotation | Chưa reload truststore/cert, secret chưa sync | So fingerprint trong từng Pod, rollout/canary |
| mTLS ASM `PERMISSIVE` nhưng test plaintext vẫn được | Chính sách chưa STRICT hoặc traffic bypass mesh | Xem policy, sidecars, scope/namespace, gateway path |
| mTLS ASM STRICT chặn một service cũ | Service chưa inject sidecar, trust domain mismatch | Migrate canary, inject/authorize service trước |
| `curl -k` chạy được nhưng curl chuẩn không | Validation chain/hostname thất bại | Không dùng `-k` production; sửa PKI |
| TLS đạt nhưng HTTP 403 | Authz/JWT/RAM/OSS policy/DB permissions sai | Phân biệt TLS layer với app authorization |

### 21.1. Điều tra theo từng chặng

Với client → ALB → Java → RDS:

1. Client có thể resolve hostname và mở TCP 443 tới đúng public endpoint không?
2. Browser/OpenSSL xác minh được **ALB certificate + SAN** không?
3. ALB có trả lỗi TLS handshake/mTLS authentication không?
4. Backend server group là HTTP hay HTTPS? Nếu HTTPS, port 8443 và backend listener/health checks hợp lệ chưa?
5. Spring Boot log cho thấy request vào controller chưa? Có trusted forwarded headers/secure cookies phù hợp không?
6. Java JDBC kết nối RDS qua endpoint nào, `sslMode` nào, có CA và hostname validation chưa?
7. RDS `Ssl_cipher` của chính session đang kiểm tra có giá trị không?
8. Vấn đề kết nối là TLS hay security group, NACL, VPC route, DB credentials, IAM, CPU/connection pool?
9. Sau thay certificate, tất cả Pods/clients đã nhận truststore mới chưa?
10. Có incident/alert về expiry, handshake errors hoặc cert rotation trong cùng thời điểm không?

**Một error `SSLHandshakeException` không phải lý do hợp lệ để disable TLS verification.** Tìm đúng chặng và đúng nguyên nhân.

## 22. Logging, metric và audit mà không lộ secrets

TLS cần có telemetry nhưng không được biến telemetry thành kênh rò rỉ thông tin.

| Tín hiệu | Ví dụ field an toàn | Không nên log |
|---|---|---|
| TLS handshake failure count | endpointAlias, environment, exceptionType, tlsVersion | Private key, password, full header |
| Certificate expiry | certID, SAN alias, notAfter, owner | Keystore password, private key bytes |
| ALB frontend metrics | TLS policy, 4xx/5xx, handshake/SSL error count khi có | Client credential hoặc raw JWT |
| ASM mTLS | workload principal alias, policy decision, connection error | Raw certificate/private key, user PII |
| Java outbound | partnerAlias, durationMs, error category, traceId | Full signed OSS URL, DB credential |
| RDS | sslMode configured, connection failures, session cipher probe | Full JDBC URL có password |
| Certificate change audit | actor role, change ticket, time, deployment status | Secret payload trong audit |
| Billing | cert renew count, PCA quota, ALB/ASM resources | Customer personal data |

- Dùng **Alibaba Cloud CloudMonitor, ARMS, SLS/Log Service và service dashboards** theo edition hỗ trợ để theo dõi cả app và TLS endpoint.
- Xây alert certificate gần hết hạn, certificate deployment failure, handshake error rate, ALB 502, RDS SSL session fail và ASM authorization denials.
- Không coi “SSL handshake error = 0” là bằng chứng mọi chặng đã được mã hóa. Một **plaintext backend** vẫn có thể chạy khỏe mạnh và không phát sinh TLS error nào!
- Kiểm tra certificate **đang được trình ra qua SNI của endpoint thực**, cả khi console báo đã gia hạn.
- Với các probes tự động, không tắt validation và không dùng self-signed root không xác minh nguồn.
- Đặt retention/permissions hợp lý cho TLS debug logs và certificate inventory.

## 23. Chi phí và hiệu năng của TLS

TLS tạo CPU/latency ở handshake và mã hóa/giải mã, nhưng điều này thường là cái giá cần thiết để bảo vệ dữ liệu. Cần đo thay vì suy đoán:

- **Handshake** tốn thêm round trips và CPU; connection reuse, TLS session resumption và HTTP/2 có thể giảm chi phí trên request.
- **mTLS** yêu cầu client certificate và CA/trust policy, ảnh hưởng interoperability hơn là chỉ thêm một bước mã hóa payload.
- **Hai chặng HTTPS** tăng số phiên TLS và chỗ terminate, nhưng đáp ứng yêu cầu encrypt giữa ALB và backend.
- **ASM sidecars/ingress/egress** dùng CPU/memory và có thể thay đổi latency; phải sizing ACK requests/limits và theo dõi throughput.
- **PCA** và public certificates có phí/quota và chi phí vận hành; certificate hosting/deployment và KMS/Secrets Manager có thể có phí riêng.
- **Log retention/monitoring** cũng ảnh hưởng chi phí SLS/ARMS.
- **RDS SSL enable/disable** có thể làm restart/switchover và tăng CPU. Benchmark trên workload thật, không chỉ test một query.
- **Certificate rotation** cần automation và canary để giảm downtime; rủi ro service outage do cert hết hạn thường lớn hơn chi phí quản lý vòng đời.

Đừng tối ưu latency bằng cách chuyển `VERIFY_IDENTITY` xuống `REQUIRED` hoặc tắt TLS cho RDS/OSS khi policy yêu cầu xác thực đích. Tối ưu bằng giữ kết nối, pool phù hợp, session reuse, sizing gateway và cải thiện traffic path.

## 24. Quy trình triển khai production từng bước

### Giai đoạn 1: Inventory và threat model

- Vẽ các TLS hops: browser ↔ ALB/CDN/WAF ↔ Java ↔ RDS/OSS/Tair/microservices.
- Với mỗi hop, ghi hostname, port, client, server, CA/trust, TLS version, owner và nơi terminate.
- Phân loại dữ liệu và yêu cầu tuân thủ; xác định có cần **two-hop HTTPS, mTLS workload** hay **true passthrough**.
- Xác định identity mapping: certificate principal, service account, JWT scopes, RAM/STS/DB user.
- Kiểm kê CA root/intermediate, certificate expiry và quy trình rotation.

### Giai đoạn 2: Thiết kế cơ chế trust

- Public domain qua public CA và ALB listener thích hợp.
- Internal services qua PCA hoặc ASM certificate authority theo trust domain.
- Hạn truy cập private key, định nghĩa SAN/EKU và certificate lifetime theo policy.
- Thiết lập truststore riêng cho internal CA; không thay đổi global JVM truststore nếu không cần.
- Gắn authorization policy sau peer authentication; không bỏ business ACL.

### Giai đoạn 3: Triển khai sandbox/canary

- Tạo listener/secret/certificate cho sandbox, không reuse production keys.
- Bật HTTPS backend khi cần, xác minh ALB edition/backend protocol.
- Cấu hình RDS SSL, Connector/J `VERIFY_IDENTITY`, OSS bucket HTTPS-only policy.
- Với ASM, thử `PERMISSIVE` trong giai đoạn migrate, sau đó `STRICT` khi mọi clients đã tương thích.
- Chạy positive và negative TLS/mTLS/hostname/expired certificate tests.

### Giai đoạn 4: Bảo vệ vận hành

- Kiểm tra SG/NetworkPolicy/private routing, không chỉ TLS.
- Bật cert expiry/handshake failure alerts, SLS/ARMS traces và operation audit.
- Thử rolling update và cert rotation không mất service identity/authorization.
- Có plan revoke/rotate khi private key lộ và kiểm tra dữ liệu đã log/cache.
- Có rollback **không làm tắt xác minh CA hoặc dùng plaintext fallback**. Khi lỗi cert, rollback về một cert/trust policy đã được phê duyệt còn hạn.

### Giai đoạn 5: Phê duyệt và mở rộng

- Lập báo cáo theo từng hop, evidence, owner, tính phí, downtime window và exceptions.
- Dùng IaC/versioned config cho listeners, TLS policies, ASM PeerAuthentication/AuthorizationPolicy và secret references.
- Đánh giá performance p95/p99, handshake errors, CPU và cert rotation.
- Định kỳ rà soát CA trust, unused certs, exception expiry và compromised workload identities.

## 25. Bài thực hành: bảo vệ ứng dụng đặt hàng Java trên ACK

**Bối cảnh:** ứng dụng `order-api` chạy trong ACK, public ALB phục vụ `api.example.com`; backend Java truy cập RDS MySQL, OSS để lưu hóa đơn, một dịch vụ `billing-worker` trong cùng cluster. Mục tiêu là **bảo đảm traffic đã mã hóa trên mọi chặng được lựa chọn, định danh service và user được xác minh đúng**.

### Phần A: TLS công cộng và backend

1. Dùng domain sandbox hợp lệ do tổ chức kiểm soát, cấp một certificate public qua Certificate Management Service.
2. Tạo ALB HTTPS listener 443, gắn certificate và TLS security policy phù hợp client test.
3. Kiểm tra `openssl s_client` với hostname/SNI và certificate chain.
4. Triển khai Spring Boot HTTPS port 8443 bằng SSL bundle với server certificate private.
5. Tạo backend server group **HTTPS** theo edition hỗ trợ và kiểm tra không còn HTTP plaintext ở chặng ALB→app theo cấu hình/packet capture được cho phép.
6. Ghi rõ ALB vẫn terminate frontend, không gọi đó là cryptographic TLS passthrough.
7. Tạo một probe dùng hostname sai và xác minh client certificate validation thất bại.

### Phần B: Internal workload mTLS

1. Tạo namespace `order-dev` và `billing-dev` trong ASM-enabled ACK sandbox.
2. Inject sidecar cho `order-api` và `billing-worker`, xác minh mTLS traffic.
3. Ban đầu dùng PERMISSIVE để đo traffic legacy, sau đó áp `PeerAuthentication STRICT` vào namespace được thử.
4. Tạo `AuthorizationPolicy` chỉ cho service account `billing-worker` gọi `/internal/orders/*`.
5. Thử một Pod không được phép gọi endpoint: request phải thất bại do policy, dù network route thông.
6. Thử non-mesh plaintext client: STRICT phải từ chối theo phạm vi policy.
7. Kiểm tra danh tính SPIFFE/service account, không giả định pod label là cryptographic identity.

### Phần C: TLS tới data services

1. Trên RDS sandbox tương thích, bật SSL, lấy CA bundle và cấu hình Java Connector/J `VERIFY_IDENTITY`.
2. Truy vấn `Ssl_cipher` và `Ssl_version` trong session, kiểm tra fail khi dùng CA/hostname không hợp lệ.
3. Tạo OSS bucket sandbox, đặt bucket policy **deny HTTP** và xác minh HTTPS hoạt động, HTTP bị từ chối.
4. Với Tair/Redis sandbox có TLS hỗ trợ, dùng client protocol TLS và xác minh server trust; không tự đoán mọi Redis instance có port/CA như nhau.
5. Dùng RAM/STS và DB account riêng, không coi TLS là cơ chế cấp quyền dữ liệu.

### Phần D: Rotation, negative tests và audit

1. Cấp cert mới bằng PCA sandbox, thêm trust root/intermediate mới vào client trước.
2. Rolling reload một Pod/sidecar, xác minh các Pod còn lại vẫn kết nối.
3. Thử cert hết hạn/sai SAN/sai client identity; ghi error category và không tắt validation.
4. Alert khi cert gần hết hạn và khi TLS handshake failures tăng; xem ALB/Java/ASM/RDS logs.
5. Báo cáo trước/sau: TLS hops, verification mode, server/client identity, p95/p99, CPU, renewal/rotation evidence và chi phí.
6. Dọn secret, certificate và resources **sandbox** theo owner/ID; không thu hồi root CA hoặc xóa certificate production.

**Tiêu chí đạt:** có bằng chứng cho từng TLS hop, đúng SAN/chain/hostname, ALB re-encryption được mô tả chính xác, RDS dùng `VERIFY_IDENTITY`, OSS deny HTTP, mTLS bảo vệ liên workload và AuthorizationPolicy chặn service không có quyền; rotation có thể thực hiện mà không làm client dùng plaintext fallback.

## 26. Ma trận kiểm thử

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| T01 | Client truy cập HTTPS public với hostname đúng | Handshake và chain verification thành công |
| T02 | Client dùng hostname không nằm trong SAN | Certificate verification thất bại |
| T03 | Certificate hết hạn | Client từ chối hoặc gateway báo lỗi phù hợp |
| T04 | Certificate thiếu intermediate | Xử lý đúng theo trust chain, không disable validation |
| T05 | Server chỉ hỗ trợ TLS 1.0, client áp TLS 1.2+ | Handshake thất bại đúng policy |
| T06 | ALB frontend HTTPS nhưng backend group HTTP | Xác định vẫn còn plaintext backend hop |
| T07 | ALB backend group HTTPS và Java phục vụ HTTPS | Backend TLS hoạt động, không 502 do protocol mismatch |
| T08 | ALB HTTPS listener cần mTLS nhưng client không có cert | Bị từ chối |
| T09 | ALB mTLS với client cert sai CA | Bị từ chối |
| T10 | Java client TLS private CA trust đúng | HTTPS thành công |
| T11 | Java client truststore sai CA | `PKIX/SSLHandshakeException` đúng mong đợi |
| T12 | Java keystore thiếu client private key | mTLS không thành công |
| T13 | ASM PERMISSIVE nhận plaintext ở scope tương ứng | Ghi nhận còn gap để chuyển đổi |
| T14 | ASM STRICT từ chối non-mesh/plaintext client | Đúng policy, không fallback |
| T15 | mTLS hợp lệ nhưng AuthorizationPolicy không cho phép | Bị từ chối ở authorization |
| T16 | RAM/JWT không có quyền nhưng TLS hợp lệ | Business API/OSS vẫn từ chối |
| T17 | RDS `sslMode=PREFERRED` với server không hỗ trợ TLS | Có thể fallback; **không** đạt yêu cầu bắt buộc |
| T18 | RDS `VERIFY_IDENTITY` đúng CA và hostname | JDBC thành công và `Ssl_cipher` không rỗng |
| T19 | RDS `VERIFY_IDENTITY` hostname alias sai | JDBC thất bại; không hạ mode xuống REQUIRED |
| T20 | OSS HTTPS-only bucket policy, thử HTTP | HTTP bị Deny ngay cả khi client có key |
| T21 | OSS HTTPS và RAM policy thiếu quyền | TLS OK nhưng OSS API bị từ chối |
| T22 | Client cert sau rotation nhưng server chưa trust root mới | Fail có kiểm soát; fix bằng dual-trust overlap |
| T23 | Thay cert file nhưng JVM chưa reload | Kiểm tra cert thực, restart/reload an toàn |
| T24 | ALB cert renewal hoàn thành nhưng listener còn old cert | Probe phát hiện khác biệt bằng fingerprint/expiry |
| T25 | TLS handshake failure tăng sau rollout | Alert và rollback theo policy, không mở plaintext |
| T26 | Truy vấn logs/debug | Không lộ private key, keystore password hoặc authorization headers |
| T27 | Browser dùng HTTP đầu tiên khi chưa HSTS | Xác nhận chưa bảo vệ request đầu; redirect không mã hóa request cũ |
| T28 | Cross-region/egress endpoint đổi DNS | Validate hostname, CA, VPC routing và Region |
| T29 | Client certificate còn hạn nhưng identity đã bị thu hồi quyền | Authorization chặn dù TLS có thể hoàn tất |
| T30 | Giảm CPU/replicas với mTLS bật | P95/p99, connection count và gateway capacity trong budget |

Tất cả bài test failure injection, invalid certificates, network probing và thay policies phải thực hiện trong **sandbox có quyền**, không làm ảnh hưởng khách hàng hoặc cơ sở dữ liệu production.

## 27. Các sai lầm thường gặp

1. **Coi HTTPS ở ALB đồng nghĩa TLS tới Spring Boot.** Backend có thể vẫn HTTP.
2. **Coi two-hop HTTPS đồng nghĩa proxy không đọc dữ liệu.** ALB terminate/giải mã ở giữa.
3. **Bật mTLS trên ALB và nghĩ Spring Boot thấy certificate của browser.** Backend ở TLS session khác.
4. **Bật TLS nhưng không verify hostname/SAN.** Mã hóa nhưng có nguy cơ MITM.
5. **Dùng `sslMode=REQUIRED` cho RDS rồi tuyên bố đã xác minh server identity.** Cần `VERIFY_IDENTITY` và CA đúng.
6. **Cho rằng private endpoint/VPC chắc chắn mã hóa.** Mạng riêng không tự là TLS.
7. **Dùng một private root CA/key cho mọi môi trường mà không cô lập.** Mất key ảnh hưởng rộng.
8. **Đưa private key vào container image hoặc repo.** Bị phát tán qua registry/backups.
9. **Sửa PKIX lỗi bằng `trustAll` hoặc `curl -k`.** Vô hiệu hóa xác thực đích.
10. **Sử dụng client cert không có clientAuth EKU hoặc SAN identity sai.** mTLS failure.
11. **Chỉ cho CA trust nhưng không giới hạn principal/AuthorizationPolicy.** Mọi client có cert hợp lệ có thể bị cấp quyền quá rộng.
12. **Nhầm mTLS workload với user authorization.** Người dùng vẫn cần JWT/session/ACL.
13. **Bật ASM STRICT trước khi mọi service có sidecar/trust.** Gây gián đoạn đường legacy.
14. **Không kiểm chứng đường bypass sidecar hoặc outbound direct IP.** Có plaintext gap.
15. **Coi ALB backend HTTPS là chứng minh backend certificate được xác minh mạnh.** Phải xem behavior sản phẩm thật.
16. **Cho rằng certificate “renewed” là certificate mới đã deploy.** Cần probe endpoint thực.
17. **Xoay CA mà không có giai đoạn dual-trust.** Làm đứt toàn bộ client cũ.
18. **Cấp certificate public cho hostname nội bộ không đủ điều kiện.** Sai trust model.
19. **Để HTTP OSS bucket vẫn truy cập được.** Một SDK khác có thể bypass HTTPS.
20. **Chỉ xem `Ssl_cipher` rồi nghĩ JDBC đã verify hostname.** Session cipher không chứng minh verification mode.
21. **Cho phép mọi forwarded header do client gửi.** Dễ giả mạo identity/protocol.
22. **Bật TLS 1.0 để hỗ trợ một partner cũ trên mọi endpoint.** Tăng rủi ro toàn dịch vụ.
23. **Ghi TLS debug log dài hạn với secrets/metadata.** Tạo rò rỉ và chi phí.
24. **Không tính CPU/latency và chứng chỉ rotation trong capacity planning.** Dễ outage khi traffic tăng.

## 28. Checklist trước khi đưa vào production

- [ ] Đã có sơ đồ từng TLS hop và vị trí plaintext/termination.
- [ ] Public domain dùng cert hợp lệ, SAN đúng, CA được trust và TLS policy có kiểm chứng.
- [ ] Xác định rõ ALB dùng HTTPS frontend, HTTP/HTTPS backend hay L4 passthrough; không nhầm các tính chất.
- [ ] Nếu cần mTLS trên ALB, đã xác minh edition, HTTPS listener, trusted CA và client certificates.
- [ ] App biết chính xác cơ chế forwarded identity đáng tin; không tin header do client tự khai.
- [ ] Internal services có private CA/ASM identity phù hợp, không chia sẻ root private key.
- [ ] Spring Boot keystore/truststore được mount an toàn, TLS listener và client-auth mode phù hợp.
- [ ] Không tồn tại `trust-all`, `HostnameVerifier=true`, `curl -k`, JDBC `sslMode=PREFERRED` trên critical path được yêu cầu TLS.
- [ ] ACK/ASM sidecars và PeerAuthentication đã được kiểm tra; STRICT chỉ bật khi migration sẵn sàng.
- [ ] ASM AuthorizationPolicy/RBAC/ABAC triển khai cùng mTLS, không bỏ quyền user/tenant.
- [ ] RDS SSL hỗ trợ và đã bật đúng endpoint; client dùng `VERIFY_IDENTITY`, CA và SAN hợp lệ.
- [ ] RDS read replicas/proxy có TLS riêng khi cần; đã tính restart/switchover risk.
- [ ] OSS bucket policy từ chối HTTP, HTTPS endpoints và custom domain cert đúng.
- [ ] Redis/Tair/OSS/OpenAPI clients xác minh certificate/hostname theo phiên bản SDK.
- [ ] Certificate private keys không ở Git/image/log; secrets được cấp quyền tối thiểu và có audit.
- [ ] Certificate expiry/rotation/revocation có owner, alert, dual-trust overlap và rollback an toàn.
- [ ] Positive/negative TLS/mTLS/hostname/authorization tests đã chạy trên sandbox.
- [ ] ALB/Java/ASM/RDS logs/metrics theo dõi handshake errors, 502, p95/p99, CPU và latency.
- [ ] Đã tính chi phí public CA/PCA/CAS, KMS/Secrets Manager, ALB/ASM resources, logging.
- [ ] Có tài liệu ngoại lệ cho legacy clients, deadline loại bỏ và người phê duyệt.

## 29. Câu hỏi tự kiểm tra

1. Một website dùng HTTPS trên ALB nhưng backend dùng HTTP có được coi là mã hóa trên mọi chặng không?
2. HTTPS client → ALB → HTTPS Java khác thế nào với TLS passthrough?
3. Vì sao private IP bên trong VPC không chứng minh payload được mã hóa?
4. Public CA và private CA khác nhau ở trust distribution và use case?
5. SAN và SNI có vai trò khác nhau như thế nào?
6. Vì sao một certificate hợp lệ về thời gian vẫn có thể bị client từ chối?
7. Truststore khác keystore ở những dữ liệu nào?
8. ALB mTLS xác thực người dùng nghiệp vụ hay chỉ client TLS peer?
9. Điều kiện edition/listener nào của ALB hỗ trợ client certificate authentication?
10. Nếu Spring Boot đứng sau ALB có `client-auth: need`, certificate Java nhận được thuộc phiên nào?
11. Trong ASM, PERMISSIVE và STRICT khác nhau ở điều gì?
12. mTLS có thể thay thế AuthorizationPolicy/JWT/RAM không?
13. Tại sao certificate rotation cần dual-trust overlap?
14. RDS MySQL `REQUIRED` khác `VERIFY_IDENTITY` ở mức bảo vệ nào?
15. Câu SQL `SHOW STATUS LIKE 'Ssl_cipher'` xác nhận điều gì, và không xác nhận điều gì?
16. Vì sao nên dùng OSS bucket policy từ chối HTTP thay vì chỉ sử dụng SDK URL HTTPS?
17. Certificate Management Service auto-renew subscription có tự bảo đảm listener dùng certificate mới?
18. Những sự cố nào gây ra `PKIX path building failed` và cách sửa nào không an toàn?
19. Khi Java HTTPS client gọi host qua IP thay vì DNS trong SAN, điều gì xảy ra?
20. Những field log/metric nào nên thu để theo dõi mTLS failures mà không lộ key?
21. Với gRPC/mTLS qua ALB/ASM, cần kiểm tra gì ngoài việc port 443 mở?
22. Nêu cách xác nhận traffic RDS private thực sự đang mã hóa và xác thực server hostname.
23. Vì sao WAF, SG, JWT và TLS bảo vệ những rủi ro khác nhau?
24. Nếu một partner mất quyền nhưng client cert chưa hết hạn, hệ thống nên xử lý thế nào?

## 30. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud dưới đây được đối chiếu theo phiên bản sản phẩm công bố trong năm 2026. Tính năng, tên console, Region, edition, SSL/TLS policy và API có thể thay đổi; phải kiểm tra môi trường thật trước khi triển khai.

**Public TLS, ALB và certificate lifecycle**

- [Alibaba Cloud ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates) — server certificate, SNI, CA cho mTLS, edition và listener restrictions.
- [Alibaba Cloud ALB — HTTPS Mutual Authentication](https://www.alibabacloud.com/help/en/slb/application-load-balancer/configure-mutual-authentication-on-an-https-listener) — client certificate, trust chain và cấu hình ALB listener mTLS.
- [Alibaba Cloud ALB — End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https) — HTTPS frontend và HTTPS backend group.
- [Alibaba Cloud ALB — Create and manage server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group) — backend protocol HTTP/HTTPS/gRPC, edition và health checks.
- [Certificate Management Service — SSL Certificates V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide) — phát hành, triển khai và quản lý chứng chỉ public.
- [Certificate Management Service — Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting) — phân biệt auto-management với auto-renew subscription.
- [Certificate Management Service — Certificate renewal/expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal) — phát hành certificate mới và deploy để tránh hết hạn.
- [Certificate Management Service — Deploy certificates to cloud services](https://www.alibabacloud.com/help/en/ssl-certificate/deploy-ssl-certificates-to-alibaba-cloud-services) — cập nhật SLB, WAF, CDN và các dịch vụ được hỗ trợ.
- [Private CA — Purchase and enable private CA](https://www.alibabacloud.com/help/en/ssl-certificate/purchase-and-enable-a-private-ca) — root/intermediate PKI cho dịch vụ nội bộ.
- [Private CA — Manage private certificates](https://www.alibabacloud.com/help/en/ssl-certificate/manage-private-certificates) — cấp server/client cert, revoke và trust management.

**ACK/ASM và xác thực dịch vụ**

- [Alibaba Cloud ASM — End-to-end mTLS encryption](https://www.alibabacloud.com/help/en/asm/sidecar/use-asm-to-implement-application-end-to-end-mtls-encryption) — ingress, east–west, egress, workload identity, certificate rotation, PERMISSIVE/STRICT.
- [Alibaba Cloud ASM — Zero Trust security overview](https://www.alibabacloud.com/help/en/asm/sidecar/overview-of-zero-trust-security) — peer authentication và request authentication.
- [Alibaba Cloud ASM — mTLS ingress and authorization](https://www.alibabacloud.com/help/en/asm/sidecar/use-cases/configure-mtls-service-on-asm-ingress-gateway-and-restrict-specific-client-access) — client cert/SPIFFE, AuthorizationPolicy.
- [Alibaba Cloud ASM — Manage TLS certificates](https://www.alibabacloud.com/help/en/asm/sidecar/use-the-certificate-management-feature-of-asm) — certificate lifecycle đa cluster.

**RDS, OSS và data services**

- [Alibaba Cloud RDS MySQL — Configure SSL encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption) — bật TLS, force SSL, CA, certificate rotation, modes và session validation.
- [Alibaba Cloud RDS MySQL — Connect using SSL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/ssl-connect-to-the-rds-mysql-database) — JDBC modes `VERIFY_CA`/`VERIFY_IDENTITY`.
- [Alibaba Cloud OSS — HTTPS-only bucket policy](https://www.alibabacloud.com/help/en/oss/tutorial-example-using-the-bucket-policy-to-access-oss-resources) — từ chối HTTP requests.
- [Alibaba Cloud OSS — Access over HTTPS](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-by-https-protocol) — endpoints, certificate cho custom domain và enforce HTTPS.
- [Alibaba Cloud Tair/Redis — TLS upgrade](https://www.alibabacloud.com/help/en/redis/product-overview/encryption-upgrade-from-ssl-to-tls) — SSL/TLS theo phiên bản và thay đổi hỗ trợ.
- [Spring Boot — SSL bundles](https://docs.spring.io/spring-boot/reference/features/ssl.html) — reusable JKS/PKCS12/PEM SSL configuration.
- [Oracle Java 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — SSLContext, HTTPS client và authentication.

**Kết luận:** **TLS công cộng** bảo vệ danh tính domain và dữ liệu ở biên Internet; **TLS nội bộ** bảo vệ đường truyền giữa các workloads/dịch vụ cloud; **mTLS** bổ sung xác thực hai chiều; **authorization** quyết định danh tính đó được phép thực hiện gì. Muốn nói hệ thống “mã hóa đầu cuối”, phải chỉ ra **từng TLS hop và nơi giải mã**, xác minh certificate chain/hostname thật, kiểm soát khóa bí mật và chứng minh quyền user/service bằng policies độc lập.
