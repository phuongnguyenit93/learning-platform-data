# Kiểm tra chứng chỉ TLS, chuỗi tin cậy và quy trình gia hạn

Một dịch vụ có thể hoạt động bình thường trong môi trường kiểm thử nhưng thất bại khi đưa vào production nếu chứng chỉ TLS hết hạn, tên máy chủ không khớp, thiếu chứng chỉ trung gian hoặc client không tin cậy CA phát hành. Những lỗi này có thể làm người dùng không kết nối được, service-to-service request bị từ chối, health check thất bại hoặc pipeline không thể gọi endpoint. Vì vậy, kiểm tra chứng chỉ, chuỗi tin cậy và quy trình gia hạn là một phần của Operational Readiness Review (ORR).

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, kết nối mạng và TLS liên quan trực tiếp đến khả năng sẵn sàng, quan sát, ứng phó sự cố và bàn giao. Bài học này hướng dẫn cách xác minh chứng chỉ được trình bày bởi endpoint, cách client xây dựng chuỗi tin cậy, cách kiểm tra hostname và mục đích sử dụng, cách quản lý private key, cùng quy trình gia hạn và thay thế chứng chỉ an toàn. Mục tiêu là chứng minh rằng kết nối được bảo vệ đúng trong các luồng quan trọng và sẽ tiếp tục hoạt động trong suốt vòng đời dịch vụ.

## 1. TLS bảo vệ kết nối như thế nào?

TLS (Transport Layer Security) là giao thức bảo vệ dữ liệu trao đổi giữa hai đầu kết nối. TLS cung cấp mã hóa, kiểm tra tính toàn vẹn và xác thực danh tính peer theo mô hình chứng chỉ. Với HTTPS, máy chủ thường trình bày chứng chỉ để client xác minh danh tính máy chủ. Với mutual TLS (mTLS), client cũng trình bày chứng chỉ để máy chủ xác minh danh tính client.

Trong quá trình thiết lập kết nối TLS, hai bên thương lượng phiên bản và bộ thuật toán phù hợp, thực hiện trao đổi khóa, xác minh chứng chỉ theo cấu hình và thiết lập khóa phiên. Sau handshake, dữ liệu ứng dụng được bảo vệ bằng khóa phiên. Việc handshake thành công không tự chứng minh toàn bộ ứng dụng hoạt động đúng; nó chỉ chứng minh một kết nối TLS được thiết lập trong điều kiện kiểm tra.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server / Ingress
    participant CA as Trust Store / CA
    C->>S: ClientHello (SNI, supported versions, cipher suites)
    S-->>C: ServerHello và chứng chỉ máy chủ
    C->>CA: Xác minh chữ ký, chain, thời hạn, hostname
    CA-->>C: Trust decision
    C->>S: Hoàn tất handshake / Finished
    S-->>C: Finished
    C->>S: Dữ liệu ứng dụng đã mã hóa
```

Một số khái niệm cần phân biệt:

- **TLS certificate:** chứng chỉ số chứa public key và thông tin nhận dạng được CA ký hoặc tự ký.
- **Private key:** khóa bí mật tương ứng với public key; phải được bảo vệ và không được chia sẻ trong hồ sơ ORR.
- **Certificate Authority (CA):** tổ chức hoặc hệ thống phát hành và ký chứng chỉ.
- **Trust anchor:** CA gốc hoặc điểm tin cậy được cấu hình trong trust store của client.
- **Certificate chain:** đường dẫn chữ ký từ chứng chỉ máy chủ qua các CA trung gian đến trust anchor.
- **Trust store:** tập hợp CA hoặc chứng chỉ được một client/runtime tin cậy.
- **Keystore:** nơi lưu khóa và chứng chỉ mà một ứng dụng hoặc runtime sử dụng; cách dùng thuật ngữ có thể khác giữa nền tảng.
- **SNI (Server Name Indication):** thông tin tên máy chủ client gửi trong handshake để server chọn đúng chứng chỉ/virtual host.
- **SAN (Subject Alternative Name):** danh sách DNS name hoặc IP address mà chứng chỉ được cấp để xác thực.

## 2. Hiểu cấu trúc chứng chỉ X.509

Chứng chỉ X.509 thường chứa subject, issuer, serial number, thời hạn hiệu lực, public key, chữ ký CA và các extension. Khi review, không nên chỉ xem tên subject hoặc ngày hết hạn. Cần kiểm tra các trường ảnh hưởng trực tiếp đến việc client chấp nhận chứng chỉ.

| Trường / extension | Ý nghĩa | Điều cần kiểm tra |
|---|---|---|
| Subject | Danh tính được mô tả trong chứng chỉ. | Thông tin có phù hợp với quy ước cấp phát; hostname hiện đại cần được kiểm tra qua SAN. |
| Subject Alternative Name (SAN) | Các DNS name hoặc IP address được chứng chỉ bao phủ. | Tên client thực sự dùng để kết nối phải khớp SAN theo quy tắc hostname verification. |
| Issuer | CA đã ký chứng chỉ. | Issuer có đúng CA dự kiến và chain có thể được xây dựng không? |
| Serial number | Mã định danh chứng chỉ do issuer cấp. | Dùng để đối chiếu inventory, thu hồi hoặc điều tra. |
| Not Before / Not After | Thời điểm bắt đầu và kết thúc hiệu lực. | Thời gian hiện tại nằm trong khoảng hiệu lực; đồng hồ hệ thống được đồng bộ. |
| Subject Public Key Info | Public key và thuật toán khóa. | Loại khóa và kích thước đáp ứng chính sách của tổ chức và client. |
| Key Usage | Những mục đích mật mã mà khóa được phép dùng. | Phù hợp với vai trò ký chứng chỉ, ký số hoặc key encipherment theo loại chứng chỉ. |
| Extended Key Usage (EKU) | Mục đích sử dụng mở rộng, ví dụ serverAuth hoặc clientAuth. | Chứng chỉ được cấp cho đúng vai trò server hoặc client. |
| Basic Constraints | Cho biết chứng chỉ có đại diện CA hay không. | Chứng chỉ leaf thông thường không được đánh dấu CA; CA intermediate phải phù hợp. |
| Signature Algorithm | Thuật toán CA dùng để ký chứng chỉ. | Không dùng thuật toán bị chính sách hoặc client cấm. |

### 2.1. SAN và hostname verification

Client xác minh tên endpoint mà nó kết nối có nằm trong SAN của chứng chỉ hay không. Ví dụ client truy cập `api.example.com` thì chứng chỉ cần có DNS SAN tương ứng hoặc wildcard hợp lệ theo quy tắc hostname matching. Chứng chỉ có subject ghi `api.example.com` nhưng SAN thiếu tên này vẫn có thể bị client hiện đại từ chối.

Wildcard certificate như `*.example.com` chỉ bao phủ một nhãn con theo quy tắc matching thông thường; nó không tự bao phủ `a.b.example.com` hoặc tên gốc `example.com`. Không được tắt hostname verification để xử lý lỗi mismatch. Cần cấp chứng chỉ chứa đúng SAN hoặc sửa cấu hình client/endpoint để dùng tên đã được cấp.

Nếu kết nối qua IP address, chứng chỉ cần có IP SAN tương ứng; DNS SAN chứa chuỗi giống địa chỉ IP không thay thế IP SAN. Khi có reverse proxy hoặc ingress, hãy kiểm tra hostname mà client thực sự gửi qua SNI và hostname được dùng để xác minh chứng chỉ.

### 2.2. Thời hạn hiệu lực và đồng hồ hệ thống

Chứng chỉ có `Not Before` và `Not After`. Client từ chối chứng chỉ chưa bắt đầu hiệu lực hoặc đã hết hạn. Sai lệch đồng hồ có thể khiến chứng chỉ hợp lệ bị xem là chưa hiệu lực hoặc đã hết hạn. Vì vậy, cần kiểm tra NTP/time synchronization ở máy chủ, container host, node và các thành phần xác minh TLS.

Ngày hết hạn không phải yếu tố duy nhất. Chứng chỉ có thể bị thu hồi trước thời hạn; CA có thể thay đổi chính sách; thuật toán hoặc key size có thể không còn được chấp nhận; trust store có thể không còn tin issuer. Inventory và cảnh báo cần bao phủ các yếu tố này.

## 3. Xây dựng và xác minh certificate chain

Một chuỗi chứng chỉ điển hình có ba tầng:

```mermaid
flowchart TD
    R[Root CA - Trust Anchor] --> I[Intermediate CA]
    I --> L[Leaf Certificate - Server hoặc Client]
    L --> E[Endpoint sử dụng private key tương ứng]
    T[Client Trust Store] -. tin cậy .-> R
```

- **Root CA:** thường là trust anchor đã được cài sẵn hoặc phân phối qua chính sách tin cậy. Root thường tự ký và được quản lý độc lập.
- **Intermediate CA:** được root hoặc một CA cấp cao hơn ký; dùng để phát hành leaf certificate và giảm việc sử dụng trực tiếp khóa root.
- **Leaf / end-entity certificate:** chứng chỉ của máy chủ hoặc client, chứa public key của endpoint và SAN tương ứng.

Server thường gửi leaf certificate cùng các intermediate certificate cần thiết để client xây dựng đường dẫn. Root certificate thường không cần gửi vì client phải có trust anchor trong trust store. Việc gửi root không làm cho một CA lạ trở nên đáng tin cậy.

### 3.1. Chain validation gồm những gì?

Client hoặc TLS library có thể kiểm tra:

1. Chữ ký trên từng chứng chỉ có hợp lệ theo public key của issuer không?
2. Có thể xây dựng đường dẫn từ leaf qua intermediate đến trust anchor không?
3. Chứng chỉ nằm trong thời hạn hiệu lực không?
4. Chứng chỉ có bị thu hồi theo cơ chế kiểm tra được cấu hình không?
5. Basic Constraints, Key Usage và EKU có phù hợp với vai trò không?
6. Hostname hoặc IP mà client kết nối có khớp SAN không?
7. Thuật toán chữ ký, loại khóa và độ dài khóa có đáp ứng chính sách không?
8. Các ràng buộc CA và policy liên quan có được đáp ứng không?

Kết quả chain validation phụ thuộc trust store và chính sách của client. Trình duyệt, hệ điều hành, Java runtime, container image, service mesh và thiết bị mạng có thể dùng các trust store khác nhau. Chứng chỉ được một client tin cậy không có nghĩa mọi client trong hệ thống đều tin cậy.

### 3.2. Lỗi chain thường gặp

| Lỗi | Nguyên nhân có thể | Hướng xác minh |
|---|---|---|
| `unable to get local issuer certificate` | Thiếu intermediate hoặc client không có issuer phù hợp. | Kiểm tra chain server gửi và trust store của client. |
| `self-signed certificate` / unknown CA | Chứng chỉ tự ký hoặc CA không có trong trust store. | Xác nhận CA dự kiến, chính sách trust và nguồn phân phối CA. |
| `certificate verify failed` | Chữ ký, thời hạn, chain, purpose hoặc trust anchor không hợp lệ. | Lấy lỗi chi tiết từ TLS library và kiểm tra từng chứng chỉ. |
| `hostname mismatch` | SAN không chứa hostname client dùng. | So sánh URL/hostname, SNI và SAN. |
| `certificate has expired` | Leaf hoặc intermediate đã hết hạn. | Kiểm tra `Not After` của mọi chứng chỉ trong chain và đồng hồ. |
| `certificate is not yet valid` | Chưa đến `Not Before` hoặc đồng hồ sai. | Kiểm tra timestamp và NTP. |
| `unsupported certificate purpose` | EKU hoặc Key Usage không phù hợp. | Kiểm tra serverAuth/clientAuth và mục đích chứng chỉ. |

## 4. Trust store, keystore và các điểm kết thúc TLS

Một hệ thống có thể kết thúc TLS tại nhiều vị trí: load balancer, ingress controller, API gateway, reverse proxy, service mesh sidecar hoặc chính ứng dụng. Mỗi điểm kết thúc có thể sử dụng chứng chỉ, private key và trust store riêng.

| Thành phần | Vai trò TLS | Điều cần xác minh |
|---|---|---|
| Public load balancer | Kết thúc TLS từ Internet hoặc mạng đối tác. | Certificate/SAN, chain, listener, SNI, expiry và quá trình cập nhật certificate. |
| Ingress / API gateway | Kết thúc TLS cho route hoặc virtual host. | Secret được tham chiếu, chain đầy đủ, reload khi secret thay đổi và route đúng. |
| Application server | Kết thúc TLS trực tiếp hoặc mTLS. | Keystore, alias, key permissions, trust store và cấu hình protocol. |
| Service mesh | mTLS giữa workload hoặc proxy. | CA bundle, workload identity, rotation, policy và trạng thái proxy. |
| Outbound client | Xác minh chứng chỉ của dependency. | Trust store trong runtime/container, hostname verification và CA nội bộ. |
| Batch / integration worker | Kết nối API hoặc hệ thống đối tác. | Chứng chỉ client nếu mTLS, trust anchor, secret mount và quy trình gia hạn. |

### 4.1. Trust store của client

Trust store chứa CA hoặc chứng chỉ được client tin cậy. Nguồn trust có thể đến từ hệ điều hành, Java cacerts, container image, thư viện ứng dụng hoặc cấu hình riêng. Khi thêm CA nội bộ, cần phân phối qua kênh có kiểm soát và xác minh fingerprint hoặc nguồn phát hành theo quy trình của tổ chức.

Không nên thêm tùy tiện một leaf certificate vào trust store để làm biến mất lỗi. Cách đó có thể tạo pinning ngoài dự kiến, gây khó khăn khi gia hạn và che giấu vấn đề CA chain. Hãy xác định trust anchor đúng và phân phối CA theo chính sách.

### 4.2. Keystore và private key

Keystore hoặc secret store chứa private key và chứng chỉ mà endpoint cần sử dụng. Private key cần được bảo vệ bằng quyền truy cập tối thiểu, mã hóa khi lưu trữ, audit và rotation phù hợp. Nếu nền tảng hỗ trợ, có thể dùng HSM hoặc managed key service để giảm việc xuất private key.

Không gửi private key qua email/chat, không commit vào repository và không đưa vào evidence package. Khi cần chứng minh endpoint sở hữu private key tương ứng, có thể kiểm tra handshake thành công, metadata key/certificate hoặc quy trình ký challenge theo công cụ đã được phê duyệt mà không tiết lộ key.

## 5. TLS một chiều và mutual TLS

Với TLS một chiều, client xác minh chứng chỉ server. Với mTLS, server cũng yêu cầu client trình bày chứng chỉ; server xác minh chain và danh tính client theo trust store/policy của nó.

| Nội dung | TLS một chiều | mTLS |
|---|---|---|
| Server certificate | Server trình bày cho client. | Server trình bày cho client. |
| Client certificate | Thường không yêu cầu. | Client trình bày khi server yêu cầu. |
| Trust validation | Client xác minh server. | Client xác minh server và server xác minh client. |
| Danh tính ứng dụng | Thường dựa thêm vào token/session/application auth. | Chứng chỉ cung cấp danh tính ở lớp kết nối; authorization ứng dụng vẫn cần policy. |
| Vận hành | Gia hạn chứng chỉ server và CA chain. | Gia hạn cả client/server cert, trust bundle, policy và rollout đồng bộ. |

mTLS không tự động thay thế authorization. Một client certificate hợp lệ chứng minh danh tính theo CA/policy; hệ thống vẫn phải quyết định danh tính đó được phép gọi API hoặc truy cập tài nguyên nào. Cần liên kết subject/SAN/SPIFFE ID hoặc thuộc tính danh tính với policy rõ ràng.

Khi triển khai mTLS giữa các service, phải xác định rõ CA phát hành, cách tạo danh tính workload, trust bundle ở hai phía, thời gian sống chứng chỉ, cơ chế rotation, hành vi khi chứng chỉ không hợp lệ và cách xử lý workload cũ trong giai đoạn chuyển đổi.

## 6. Kiểm tra chứng chỉ bằng công cụ

Các lệnh dưới đây minh họa cách kiểm tra. Thay hostname, port và đường dẫn bằng giá trị thuộc môi trường được phép; không đưa private key hoặc secret vào command history hay log.

### 6.1. Kiểm tra chứng chỉ endpoint đang trình bày

```bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify 10 \
  -verify_hostname api.example.com \
  -showcerts \
  -verify_return_error </dev/null
```

Lệnh này kết nối đến endpoint, gửi SNI, hiển thị các chứng chỉ server trình bày và yêu cầu OpenSSL báo lỗi xác minh. Cần đọc cả `Verify return code` và thông tin handshake. Kết quả chỉ phản ánh endpoint, trust store và phiên bản OpenSSL tại máy đang chạy lệnh.

### 6.2. Xem thuộc tính chứng chỉ

```bash
openssl x509 -in server.pem -noout \
  -subject -issuer -serial -dates \
  -ext subjectAltName \
  -ext keyUsage \
  -ext extendedKeyUsage
```

Các trường cần đối chiếu gồm subject/issuer, serial, thời hạn, SAN, Key Usage và EKU. Nếu cần xem fingerprint:

```bash
openssl x509 -in server.pem -noout -fingerprint -sha256
```

Fingerprint giúp đối chiếu chứng chỉ với inventory hoặc thông tin được phê duyệt. Không dùng fingerprint đơn lẻ để thay thế kiểm tra chain và hostname.

### 6.3. Xác minh chain từ file

Giả sử `leaf.pem` là chứng chỉ endpoint, `intermediates.pem` chứa intermediate cần thiết và `root-ca.pem` là trust anchor đã được xác nhận:

```bash
openssl verify \
  -CAfile root-ca.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.example.com \
  leaf.pem
```

Lệnh này kiểm tra chain, mục đích server và hostname với trust anchor được chỉ định. Cần dùng phiên bản OpenSSL hỗ trợ các tùy chọn tương ứng và chọn đúng trust anchor đã xác nhận. Đường dẫn chain có thể thay đổi khi CA rollover hoặc cross-signing.

### 6.4. Kiểm tra Java trust store

```bash
keytool -list -cacerts
keytool -list -keystore application-truststore.p12 -storetype PKCS12
```

Lệnh hiển thị các entry trong trust store. Không ghi mật khẩu keystore trực tiếp trong script hoặc tài liệu. Cần xác định ứng dụng thực sự dùng trust store nào: default JVM trust store, file riêng, trust manager do framework tạo hay trust bundle được mount trong container.

### 6.5. Kiểm tra từ đúng môi trường runtime

Kiểm tra từ laptop quản trị không đủ nếu production workload chạy trong container với trust store khác. Khi được phép, hãy kiểm tra từ đúng image/runtime hoặc một workload chẩn đoán có cấu hình tương đương, dùng DNS, route, proxy, SNI và trust store giống ứng dụng. Ghi rõ môi trường, thời điểm, runtime và CA bundle được dùng.

## 7. Quy trình gia hạn và thay thế chứng chỉ

Gia hạn chứng chỉ là một quy trình vận hành có nhiều bước. Một chứng chỉ mới được phát hành chưa có nghĩa endpoint đã sử dụng nó. Cần xác minh private key, chain, SAN, thời hạn, phân phối secret, reload/restart và client trust.

```mermaid
flowchart TD
    A[Inventory và theo dõi expiry] --> B[Khởi tạo renewal theo policy]
    B --> C[Xác minh domain/identity và yêu cầu cấp]
    C --> D[CA phát hành leaf và chain]
    D --> E[Kiểm tra SAN, EKU, dates, issuer, key pair]
    E --> F[Lưu secret và phân phối có kiểm soát]
    F --> G[Reload hoặc rollout endpoint]
    G --> H[Kiểm tra handshake từ client đại diện]
    H --> I{Kết nối và chain hợp lệ?}
    I -->|Có| J[Cập nhật inventory và bằng chứng]
    I -->|Không| K[Rollback hoặc khắc phục]
    K --> F
```

### 7.1. Lập inventory chứng chỉ

Inventory cần bao phủ mọi endpoint và luồng nội bộ, bao gồm chứng chỉ public, private CA, mTLS client certificate, ingress, load balancer, service mesh, database, message broker, API partner và các job định kỳ.

Mỗi bản ghi nên có:

- Certificate ID hoặc serial number và fingerprint.
- Hostname/SAN hoặc danh tính workload.
- Issuer, chain/trust anchor và loại CA.
- Vị trí kết thúc TLS, môi trường, account/cluster/namespace.
- Secret/keystore reference hoặc hệ thống quản lý chứng chỉ; không lưu private key.
- Not Before, Not After, ngày phát hành và trạng thái thu hồi nếu có.
- Owner kỹ thuật, owner nghiệp vụ và nhóm trực nhận cảnh báo.
- Cách gia hạn, phương thức xác minh domain/identity và phụ thuộc.
- Thời gian cần để cấp, phân phối, reload và kiểm tra sau gia hạn.

### 7.2. Thiết kế cửa sổ gia hạn

Không chờ đến sát ngày hết hạn mới bắt đầu. Cửa sổ renewal cần đủ thời gian cho CA issuance, phê duyệt, DNS challenge, rollout nhiều môi trường và xử lý sự cố. Thời điểm cụ thể phụ thuộc thời hạn chứng chỉ, chính sách CA và thời gian triển khai của tổ chức.

Thiết lập nhiều ngưỡng cảnh báo, ví dụ cảnh báo sớm cho owner, cảnh báo ưu tiên cao khi đến gần hạn và escalation nếu renewal chưa hoàn tất. Cần cảnh báo theo certificate inventory, không chỉ dựa trên một dashboard của load balancer. Các chứng chỉ nội bộ hoặc client certificate có thể không xuất hiện trong bộ giám sát public endpoint.

### 7.3. Các phương thức cấp và gia hạn

Một số cách thường gặp:

- **Manual CA workflow:** người vận hành tạo CSR, gửi CA, nhận certificate và chain, kiểm tra rồi cài đặt. Cần checklist và người chịu trách nhiệm rõ vì dễ quên bước hoặc nhầm endpoint.
- **ACME:** tự động hóa chứng minh quyền kiểm soát domain và cấp/gia hạn chứng chỉ. Challenge có thể là HTTP-01, DNS-01 hoặc TLS-ALPN-01 tùy CA/client và loại endpoint. DNS credential phải được bảo vệ và giới hạn quyền.
- **Kubernetes cert-manager:** controller quản lý Certificate resource, tạo CSR/ACME request theo issuer, lưu kết quả vào Secret và theo dõi renewal. Cần giám sát trạng thái Certificate/CertificateRequest/Order/Challenge, issuer, Secret và quá trình reload của ingress/workload.
- **Cloud certificate manager:** nhà cung cấp quản lý phát hành và gia hạn cho load balancer/gateway. Cần kiểm tra trạng thái gắn certificate, domain validation, region/scope và cách ứng dụng nhận phiên bản mới.
- **Service mesh PKI:** control plane hoặc CA nội bộ phát hành workload certificate thời hạn ngắn và tự rotation. Cần giám sát CA, trust bundle, proxy readiness và khả năng tương thích trong giai đoạn chuyển CA.

Tự động gia hạn giảm thao tác thủ công nhưng không loại bỏ yêu cầu vận hành. DNS challenge có thể lỗi do quyền hoặc propagation; issuer có thể mất kết nối; secret có thể được cập nhật nhưng ingress không reload; client có thể không tin CA mới. Mỗi cơ chế cần cảnh báo trạng thái và kiểm tra end-to-end.

### 7.4. Kiểm tra private key và certificate pair

Chứng chỉ mới phải tương ứng với private key đang được endpoint sử dụng. Nếu CSR được tạo từ key khác, cài nhầm certificate hoặc secret mount không đồng bộ, TLS handshake có thể thất bại. Có thể so sánh public key của certificate với public key suy ra từ private key bằng công cụ phù hợp mà không xuất hoặc hiển thị private key. Quy trình phải giữ key material trong hệ thống được bảo vệ.

### 7.5. Triển khai thay thế và reload

Khi secret hoặc certificate được cập nhật, endpoint phải thực sự nạp chứng chỉ mới. Tùy nền tảng, có thể cần reload process, restart pod, rollout deployment hoặc cập nhật listener. Một số ứng dụng chỉ đọc keystore khi khởi động. Cần kiểm tra cơ chế reload thực tế và tránh restart đồng loạt gây gián đoạn.

Trong giai đoạn chuyển đổi CA, có thể cần trust overlap: client tạm thời tin cả CA cũ và CA mới trong khi server/client certificates được thay thế. Chỉ loại bỏ CA cũ sau khi xác nhận không còn endpoint hoặc client hợp lệ phụ thuộc vào nó. Kế hoạch cần tính cả trust bundle rollout và chứng chỉ đang lưu trong cache hoặc thiết bị ít được cập nhật.

## 8. Gia hạn chứng chỉ và quản lý sự cố

Một quy trình gia hạn cần có hành động khi automation thất bại hoặc chứng chỉ sắp hết hạn. Runbook nên nêu cách tìm certificate owner, xác định endpoint đang trình bày chứng chỉ nào, kiểm tra chain, xác minh CA/issuer, cấp mới, cập nhật secret, reload, test và rollback.

| Tình huống | Triệu chứng có thể thấy | Hành động đầu tiên |
|---|---|---|
| Certificate sắp hết hạn | Alert expiry hoặc inventory báo thời gian còn lại thấp. | Xác nhận owner, renewal status, CA và thời gian triển khai còn lại. |
| Renewal job thất bại | ACME order/challenge lỗi, cert-manager báo Ready=False hoặc cloud manager báo validation pending. | Kiểm tra issuer, DNS/HTTP challenge, quyền credential và log controller. |
| Endpoint vẫn trình bày cert cũ | Secret đã cập nhật nhưng handshake trả serial/fingerprint cũ. | Kiểm tra reload/restart, secret reference, replica và load balancer listener. |
| Chain thiếu intermediate | Client báo unable to get issuer hoặc unknown CA. | Kiểm tra full chain được cấu hình và client trust store. |
| SAN không khớp | Hostname verification failed. | Kiểm tra SNI, hostname client dùng và SAN; cấp lại chứng chỉ nếu cần. |
| Client không tin CA mới | Chỉ một nhóm client lỗi sau CA rotation. | Xác minh trust bundle rollout, runtime trust store và kế hoạch overlap. |
| mTLS client certificate hết hạn | Server từ chối client hoặc handshake alert. | Xác định client identity, gia hạn cert, cập nhật secret và test policy. |
| Private key không khớp | Handshake/cấu hình TLS không nạp được cert/key pair. | Kiểm tra public key correspondence trong môi trường bảo vệ, triển khai pair đúng. |

Nếu chứng chỉ đã hết hạn và gây gián đoạn, ưu tiên khôi phục kết nối an toàn. Không tắt xác minh chứng chỉ, hostname verification hoặc mTLS để làm cho traffic chạy lại. Hãy dùng chứng chỉ hợp lệ, chain đúng và trust store được phê duyệt. Nếu phải chuyển CA hoặc thay đổi cấu hình, ghi lại quyết định, phạm vi ảnh hưởng và bước rollback.

## 9. Quy trình xác minh TLS trước ORR

### Bước 1: Lập bản đồ các luồng kết nối

Liệt kê kết nối inbound, outbound và service-to-service quan trọng. Ghi source, destination, hostname, port, protocol, TLS termination point, client runtime và việc có dùng mTLS hay không. Đưa cả endpoint health check, callback, webhook, batch và hệ thống đối tác vào phạm vi nếu chúng ảnh hưởng đến chức năng.

### Bước 2: Lập inventory chứng chỉ và CA

Tìm certificate ở load balancer, ingress, gateway, application keystore, service mesh, database, broker và client secret. Ghi SAN, issuer, serial/fingerprint, expiry, EKU, owner, vị trí sử dụng và trust anchor. Xác định chứng chỉ nào được cấp tự động và chứng chỉ nào còn quy trình thủ công.

### Bước 3: Xác minh endpoint thực tế

Kết nối đến endpoint với đúng hostname/SNI và port từ mạng hoặc runtime đại diện. Ghi certificate chain server gửi, serial/fingerprint, SAN, thời hạn, protocol, handshake result và lỗi xác minh nếu có. Kiểm tra từng replica hoặc listener nếu các endpoint có thể dùng cấu hình khác nhau.

### Bước 4: Xác minh chain và trust store

Kiểm tra leaf, intermediate và trust anchor. Thực hiện từ các loại client quan trọng: browser/OS, JVM, container, service mesh, integration worker. Xác nhận client dùng trust store nào và CA nội bộ được phân phối theo quy trình nào.

### Bước 5: Xác minh hostname, purpose và policy

So sánh hostname/SNI với SAN; kiểm tra EKU, Key Usage, Basic Constraints, thời hạn, thuật toán và key size theo policy. Với mTLS, kiểm tra cả server validation của client certificate và client validation của server certificate, cùng mapping danh tính sang authorization policy.

### Bước 6: Kiểm tra cảnh báo và quy trình gia hạn

Xác nhận inventory có đầy đủ chứng chỉ, cảnh báo expiry được gửi đến owner/on-call, renewal job hoạt động, issuer/ACME credentials còn quyền phù hợp và có hướng dẫn xử lý khi job thất bại. Kiểm tra cả certificate private CA, client cert và endpoint không public.

### Bước 7: Diễn tập renewal hoặc rotation

Trong môi trường được phép, thực hiện renewal test hoặc rotation test. Xác minh certificate/key pair, chain, secret update, reload, kết nối sau thay thế, trust overlap nếu có và rollback. Nếu không thể diễn tập production, ghi rõ môi trường và khác biệt so với production.

### Bước 8: Ghi nhận bằng chứng và quyết định

Liên kết kết quả với tiêu chí ORR. Mỗi lỗi chain, hostname, expiry, renewal, trust distribution hoặc mTLS cần finding có tác động, owner, thời hạn và điều kiện đóng. Các rủi ro chưa xử lý phải được decision owner đánh giá theo chính sách.

## 10. Bằng chứng TLS cần đưa vào hồ sơ ORR

| Nhóm | Bằng chứng có thể dùng | Nội dung cần thể hiện |
|---|---|---|
| Endpoint certificate | Kết quả TLS scan/handshake từ endpoint và thời điểm kiểm tra. | SAN, issuer, serial/fingerprint, validity, chain server trình bày. |
| Chain validation | Kết quả verify từ client/runtime đại diện. | Trust anchor, intermediate path, verification result và công cụ/runtime. |
| Hostname validation | Kết quả kết nối với đúng SNI/hostname. | Hostname được dùng, SAN khớp và kết quả verification. |
| Trust store | Inventory hoặc cấu hình trust store. | CA được tin cậy, nguồn phân phối, phiên bản và owner. |
| mTLS | Kết quả handshake hai chiều và policy mapping. | Client/server certificate, EKU, danh tính và quyền được cấp. |
| Expiry monitoring | Dashboard, alert rule và thử định tuyến cảnh báo. | Số ngày còn lại, owner nhận alert, escalation và thời điểm kiểm tra. |
| Renewal automation | Log renewal, trạng thái controller/ACME hoặc cloud manager. | Issuer, challenge, thời điểm, trạng thái cấp và lỗi nếu có. |
| Rotation test | Biên bản thay certificate/CA và kiểm tra sau rollout. | Certificate mới được endpoint trình bày, client vẫn trust, rollback đã kiểm tra. |
| Private key handling | Policy secret management, quyền truy cập và audit. | Key không bị lộ, owner, scope, rotation và cách lưu trữ. |
| Runbook | Hướng dẫn gia hạn và xử lý lỗi TLS đã được review/diễn tập. | Điều kiện bắt đầu, bước xác minh, hành động, escalation và rollback. |

Không lưu private key, password keystore hoặc token ACME trong evidence register. Nếu cần minh họa cấu hình, hãy che secret và lưu đường dẫn tới kho quản lý bí mật theo quyền truy cập. Bằng chứng cần có timestamp vì chứng chỉ, trust bundle và endpoint configuration có thể thay đổi nhanh.

### Mẫu certificate inventory

```yaml
certificate_id: CERT-API-001
service: order-api
environment: production
endpoint: api.example.com:443
tls_termination: ingress-controller
san:
  - DNS:api.example.com
issuer: "Example Intermediate CA 02"
serial_number: "example-serial"
sha256_fingerprint: "record-fingerprint-reference"
not_after: "2027-03-15T00:00:00Z"
trust_anchor: "Example Root CA"
extended_key_usage:
  - serverAuth
renewal_method: cert-manager-acme
secret_reference: "namespace/order-api-tls"
owner: "Platform Networking"
renewal_alerts:
  - "30 days"
  - "14 days"
  - "7 days"
last_verified_at: "2026-12-01T10:00:00+07:00"
```

Đây là mẫu cấu trúc tham khảo. Giá trị fingerprint, serial và thời hạn phải được lấy từ chứng chỉ thực tế; không dùng placeholder để kết luận readiness.

## 11. Ví dụ xuyên suốt: Order API và mTLS đến Payment Service

Giả sử Order API nhận HTTPS từ client tại `api.shop.example`, sau đó gọi Payment Service qua mTLS trong cluster. Ingress kết thúc TLS công khai; service mesh thiết lập mTLS giữa các workload.

### Kết nối inbound

Client gửi SNI `api.shop.example`. Ingress phải trình bày chứng chỉ có SAN bao phủ hostname này và chain phù hợp với trust store của client. ORR cần xác minh endpoint thực tế từ mạng đại diện, không chỉ xem YAML Secret. Nếu có nhiều ingress replica hoặc nhiều vùng, kiểm tra các endpoint liên quan để tránh cấu hình không đồng nhất.

### Kết nối service-to-service

Order API và Payment Service dùng workload identity do mesh cấp. Mỗi proxy trình bày workload certificate và xác minh certificate peer theo trust bundle. Policy của mesh chỉ cho phép danh tính Order API gọi các route cần thiết của Payment Service. Chứng chỉ hợp lệ chứng minh peer có danh tính do CA tin cậy cấp; policy authorization vẫn phải giới hạn hành động.

### Gia hạn và rotation

Ingress certificate được gia hạn qua ACME/cert-manager; workload certificate được mesh tự động rotation theo thời hạn ngắn. Nhóm phải xác minh cả hai cơ chế: cert-manager báo trạng thái Ready và Secret được cập nhật; ingress thực sự reload; mesh proxy nhận certificate mới; trust bundle tương thích; request từ Order API đến Payment Service vẫn thành công. Nếu CA của mesh được thay, cần giai đoạn trust overlap và xác nhận không còn workload dùng CA cũ trước khi loại bỏ.

### Điều kiện nghiệm thu mẫu

| ID | Điều kiện | Bằng chứng |
|---|---|---|
| TLS-IN-01 | Ingress trình bày certificate còn hiệu lực, SAN khớp `api.shop.example` và chain được client đại diện xác minh thành công. | Handshake result, certificate chain, SAN và timestamp. |
| TLS-IN-02 | Cảnh báo expiry được định tuyến đến owner/on-call theo các ngưỡng đã thống nhất. | Alert rule, test notification và owner mapping. |
| TLS-INT-03 | Order API và Payment Service hoàn tất mTLS; peer identity được map đúng policy. | Mesh telemetry, mTLS test và authorization policy. |
| TLS-ROT-04 | Renewal/rotation cập nhật certificate trên mọi endpoint/replica liên quan mà không làm gián đoạn vượt ngưỡng cho phép. | Rotation exercise, handshake sau thay thế và rollout record. |
| TLS-KEY-05 | Private key được lưu trong secret management phù hợp và chỉ principal được phép mới truy cập. | Policy, access review và audit record đã che dữ liệu bí mật. |

Nếu ingress certificate hợp lệ nhưng một JVM client nội bộ không tin CA, luồng inbound vẫn có thể hoạt động trong khi outbound bị lỗi. Vì vậy, kiểm tra phải bao gồm client runtime thực tế và trust store của từng loại workload quan trọng.

## 12. Xử lý rủi ro và finding liên quan TLS

Một finding TLS nên ghi rõ endpoint hoặc luồng bị ảnh hưởng, chứng chỉ/CA liên quan, loại client, triệu chứng, bằng chứng, tác động, owner, hạn và điều kiện đóng.

Ví dụ:

> **TLS-CL-007 — JVM trust store thiếu CA nội bộ mới**  
> Quan sát: curl trong container chẩn đoán xác minh endpoint thành công, nhưng Java workload nhận lỗi PKIX path building failed.  
> Điểm chưa rõ: JVM đang dùng default trust store hay trust store riêng được mount từ Secret.  
> Cần làm rõ: xác nhận trust store thực tế, CA bundle version và cơ chế reload.  
> Tác động: Order API có thể không gọi được Payment Service sau CA rotation.  
> Điều kiện đóng: Java workload đại diện xác minh chain thành công sau cập nhật trust bundle; negative test với CA không được tin cậy vẫn bị từ chối.

Không đóng finding chỉ vì một công cụ khác xác minh thành công. Phải kiểm tra bằng runtime và luồng kết nối chịu ảnh hưởng. Nếu chấp nhận rủi ro tạm thời, cần người có thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn xem xét. Việc bỏ qua certificate validation hoặc tắt mTLS không phải biện pháp khắc phục phù hợp.

## 13. Duy trì readiness sau khi triển khai

Sau khi phát hành, owner cần duy trì inventory, expiry monitoring, renewal automation, trust store và runbook. Những thay đổi sau nên kích hoạt review lại:

- Thay domain, hostname, DNS, ingress, load balancer hoặc TLS termination point.
- Thay CA, intermediate, trust anchor, thuật toán hoặc chính sách chứng chỉ.
- Thêm client runtime, container image, JVM version hoặc thiết bị cần trust CA mới.
- Bật mTLS, thay workload identity hoặc thay policy authorization.
- Thay cơ chế cấp/gia hạn, DNS provider, ACME issuer hoặc secret management.
- Thay đổi topology, thêm region/cluster hoặc endpoint mới.
- Thay đổi lịch trực, owner hoặc quy trình xử lý sự cố TLS.

Theo dõi renewal cần quan sát cả trạng thái cấp chứng chỉ và trạng thái sử dụng chứng chỉ. Certificate resource `Ready=True` chưa chắc chứng minh mọi ingress đã reload. Alert hết hạn chưa đủ nếu không có owner và runbook. Nên kiểm tra endpoint fingerprint/serial sau renewal và từ client đại diện để xác nhận thay đổi đã đến đích.

## 14. Checklist thực hành trước ORR

- [ ] Đã liệt kê các luồng inbound, outbound và service-to-service quan trọng.
- [ ] Đã xác định TLS termination point, hostname, port, SNI và client runtime.
- [ ] Đã có inventory chứng chỉ, CA, issuer, SAN, serial/fingerprint, owner và expiry.
- [ ] Leaf và intermediate chain được trình bày đầy đủ; trust anchor có trong trust store đúng.
- [ ] Hostname/IP verification và EKU/Key Usage phù hợp với vai trò.
- [ ] Thời hạn chứng chỉ và đồng hồ hệ thống được kiểm tra.
- [ ] Trust store của OS, JVM, container, mesh và integration client quan trọng đã được xác minh.
- [ ] Với mTLS, cả hai phía xác minh certificate và policy authorization đúng danh tính.
- [ ] Private key được bảo vệ; không xuất hiện trong repository, log hoặc evidence package.
- [ ] Renewal automation có owner, cảnh báo, quyền và kiểm tra trạng thái.
- [ ] Rotation/reload đã được thử; endpoint thực sự trình bày certificate mới.
- [ ] Có trust overlap và kế hoạch CA rollover khi cần.
- [ ] Runbook xử lý expiry, chain, hostname, trust và renewal failure đã được review/diễn tập.
- [ ] Evidence có timestamp, môi trường, runtime, nguồn và giới hạn rõ ràng.
- [ ] Finding và risk acceptance có owner, thời hạn, biện pháp giảm thiểu và điều kiện đóng.

Một dịch vụ chỉ có thể được xem là sẵn sàng về TLS khi các kết nối quan trọng được xác minh bằng đúng client/runtime, certificate chain và hostname hợp lệ, private key được bảo vệ, và quy trình gia hạn có thể phát hiện cũng như xử lý lỗi trước khi chứng chỉ hết hạn. Các bằng chứng này cần được duy trì trong suốt vòng đời dịch vụ để mỗi lần thay đổi CA, endpoint hoặc môi trường đều có thể được đánh giá lại có căn cứ.
