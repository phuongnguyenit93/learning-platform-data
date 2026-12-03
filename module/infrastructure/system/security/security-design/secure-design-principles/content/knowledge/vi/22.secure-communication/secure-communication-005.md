# Mutual TLS trong service communication

## 1. mTLS là gì và giải quyết vấn đề nào?

Trong một hệ thống nhiều service, API A có thể gọi API B, worker gọi database, service ký chứng chỉ gọi KMS, còn một gateway kết nối dịch vụ bên ngoài. Những luồng này đi qua **ranh giới tin cậy**: các tiến trình và mạng không nhất thiết có cùng chủ sở hữu, cấu hình, khả năng bảo vệ hay đặc quyền. Việc một request đến được mạng nội bộ **không chứng minh** caller là service được phép gọi.

**Mutual TLS (mTLS)** là cách sử dụng TLS để **cả hai đầu kết nối đều xác thực chứng chỉ của nhau**. Server chứng minh danh tính tới client giống TLS thông thường; client cũng trình chứng chỉ của mình để server xác minh. Đồng thời, phiên TLS tạo kênh được bảo vệ tính bí mật và toàn vẹn theo giao thức/cấu hình đã thỏa thuận.

Ví dụ trong nền tảng học tập:

- `Grade API` gọi `Enrollment Service` để kiểm tra quan hệ giảng viên–lớp.
- `Certificate Issuer` gọi dịch vụ kiểm tra điều kiện hoàn thành và KMS.
- `Notification Worker` nhận job từ một service khác.
- `Report Worker` truy cập database và một API báo cáo giới hạn.

Nếu chỉ kiểm tra “request đến từ IP của cluster” thì một workload bị chiếm hoặc một đường mạng cấu hình sai có thể gửi request thay cho service khác. **mTLS có thể giúp bên nhận kiểm tra danh tính workload đối tác bằng chứng chỉ được cấp và được tin cậy đúng**, thay vì chỉ dựa vào vị trí mạng.

Tuy nhiên, một kết nối mTLS thành công **không đồng nghĩa** caller được phép xem điểm của mọi học viên, phát hành chứng chỉ tùy ý hoặc sửa IAM. Đây là điểm phân biệt giữa **authentication của kết nối** và **authorization của hành động nghiệp vụ**.

> **Nguyên tắc cốt lõi:** mTLS trả lời “đầu kết nối kia là principal nào theo cơ chế PKI đã tin cậy?”; chính sách ứng dụng phải tiếp tục trả lời “principal ấy được phép làm action nào, với tài nguyên nào, trong ngữ cảnh nào?”.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả sự khác nhau giữa TLS xác thực một chiều và mTLS, cũng như các bước kiểm tra chứng chỉ khi thiết lập kết nối.
2. Phân biệt **service/workload identity**, user identity, certificate identity, caller privilege và quyền trên tài nguyên.
3. Thiết kế **trust roots, CA, SAN, EKU, certificate issuance, private-key storage, rotation và revocation** theo ranh giới tin cậy.
4. Nhận biết mTLS có hiệu lực **trên hop nào**, nhất là khi có API gateway, reverse proxy, sidecar, service mesh, database hoặc egress proxy.
5. Chọn chính sách TLS/mTLS, allowlist service identity, authorization và hành vi lỗi phù hợp trong kiến trúc zero-trust.
6. Kiểm thử certificate spoofing, expired/unknown certificates, wrong identity, downgrade, bypass, revocation, connection reuse và truy cập chéo tenant.
7. Đánh giá lợi ích, giới hạn, chi phí vận hành và rủi ro còn lại trước khi triển khai.

Bài thuộc chương **Secure communication** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`: áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và fail securely; xác định trust boundaries, giảm bề mặt tấn công và phân tích quyết định kiến trúc.

## 2. So sánh TLS thông thường và mutual TLS

| Khía cạnh | TLS xác thực server phổ biến | Mutual TLS |
| --- | --- | --- |
| **Xác thực server** | Client xác minh certificate và tên/identity server theo cấu hình | Vẫn bắt buộc: client phải xác minh server. |
| **Xác thực client bằng chứng chỉ TLS** | Không bắt buộc | Server yêu cầu và xác minh certificate client. |
| **Bí mật/toàn vẹn trên kênh** | Có, nếu TLS vận hành đúng | Có, với đặc tính TLS tương ứng. |
| **Danh tính được chứng minh** | Danh tính phía server theo SAN/PKI | Danh tính cả hai phía theo certificate/PKI. |
| **Phân quyền theo bản ghi** | Không có sẵn | **Vẫn không có sẵn**; cần business AuthZ. |
| **Quản lý certificate** | Chủ yếu identity/cert server | Cần cấp và xoay vòng cert/key cho cả client workloads. |
| **Rủi ro vận hành** | Tin cậy CA, hostname, expiry, TLS termination | Thêm client cert lifecycle, trust domains, service policies và rotation. |

### 2.1. Một “client” trong mTLS có thể là service

Trong tên gọi TLS, **client** là bên khởi tạo kết nối, không nhất thiết là browser hoặc người dùng. `Grade API` là TLS client khi gọi `Enrollment Service`, nhưng trở thành TLS server khi nhận request của một service khác. Một workload có thể mang cả hai vai trò ở những kết nối khác nhau.

### 2.2. Certificate là bằng chứng danh tính có điều kiện

Chứng chỉ X.509 gắn public key với các thông tin danh tính/thuộc tính đã được CA xác nhận theo chính sách phát hành. Để sử dụng làm bằng chứng trong TLS, bên xác minh phải kiểm tra **chuỗi tin cậy, thời hạn, mục đích/key usage, danh tính mong đợi và trạng thái theo chính sách**. Chỉ thấy một chứng chỉ “có chữ ký” chưa đủ: một CA không phù hợp, một SAN không đúng hoặc một key bị lộ đều thay đổi mức tin cậy.

### 2.3. Kênh an toàn không đồng nghĩa nội dung luôn đáng tin

TLS bảo vệ dữ liệu khi truyền **trên kết nối được thiết lập**, không tự xác nhận sự đúng đắn của thông tin nghiệp vụ. Một payload JSON hợp lệ qua mTLS vẫn có thể chứa `tenant_id` sai, câu lệnh không được phê duyệt hoặc dữ liệu độc hại. **Input validation, resource authorization và domain state guards** vẫn cần tồn tại.

## 3. Cách mTLS thiết lập kết nối: mô hình cần hiểu

Quy trình chi tiết phụ thuộc phiên bản TLS, cipher suite và việc có dùng session resumption hay không. Ở mức thiết kế, một kết nối mới thường có các bước quan trọng:

1. **Client kết nối tới endpoint** có địa chỉ/tên service mong đợi.
2. Hai bên **thương lượng phiên bản TLS và tham số mã hóa** trong handshake.
3. Server **trình certificate chain**; client kiểm tra tin cậy, tên/identity và các điều kiện hiệu lực.
4. Server **yêu cầu client certificate**; client trình chứng chỉ và chứng minh có quyền sử dụng private key tương ứng trong quy trình handshake.
5. Server **xác minh chain và identity client** theo trust policy, EKU/mục đích và các ràng buộc khác.
6. Khi handshake hoàn tất, hai bên trao đổi application data trên **kênh TLS đã thiết lập**.
7. Tầng ứng dụng/service mesh tiếp tục áp **authorization phù hợp** với principal và operation.

```mermaid
sequenceDiagram
    participant A as Grade API / TLS client
    participant B as Enrollment Service / TLS server
    participant CA as Trusted CA policy

    A->>B: TLS ClientHello + tham số
    B-->>A: ServerHello + server certificate + client cert request
    A->>A: Xác minh chain, SAN/identity, expiry và policy
    A->>B: Client certificate + proof of private-key possession
    B->>B: Xác minh chain, EKU, identity và policy
    Note over A,B: Hoàn tất handshake, thiết lập protected channel
    A->>B: Request: check enrollment (qua mTLS)
    B->>B: AuthZ: A được gọi operation này? resource/tenant hợp lệ?
    B-->>A: Authorized response hoặc từ chối
```

Sơ đồ **chỉ thể hiện ý nghĩa khái niệm**, không phải thứ tự đầy đủ của mọi thông điệp TLS 1.2/1.3. Trong TLS 1.3, nhiều phần handshake được mã hóa và trao đổi theo cấu trúc cụ thể của phiên bản; không nên suy ra mọi trường truyền như plaintext từ sơ đồ.

### 3.1. Chứng minh quyền giữ private key

Bên trình chứng chỉ phải chứng minh có thể sử dụng private key tương ứng theo protocol, chứ không chỉ gửi một file certificate public. Vì vậy, quản lý private key an toàn là **phần trọng yếu của identity**.

### 3.2. Cả hai chiều phải được xác minh

Nếu server xác minh client certificate nhưng client đặt `insecureSkipVerify`, `verify=false` hoặc chấp nhận sai server identity, phía client có thể gửi dữ liệu cho endpoint giả. Đó **không phải cấu hình mTLS an toàn** dù phía server yêu cầu client cert.

### 3.3. Một kết nối có thể mang nhiều request

HTTP keep-alive, HTTP/2 hoặc gRPC có thể tái sử dụng một phiên TLS cho nhiều RPC. Peer identity tại TLS là **identity của kết nối/workload**, không tự trở thành danh tính người dùng của từng request. Nếu `Grade API` phục vụ cả A và B qua cùng connection tới `Enrollment Service`, việc xác thực `Grade API` bằng mTLS **không thay** phân quyền riêng cho request của A hoặc B.

## 4. Threat model: mTLS chống gì và không chống gì?

| Mối đe dọa | mTLS giúp thế nào? | Điều kiện/giới hạn còn lại |
| --- | --- | --- |
| Kẻ ở giữa quan sát/sửa traffic trên đường truyền | TLS bảo vệ bí mật và toàn vẹn application data trên hop | Chỉ khi peer validation và TLS thực sự áp dụng trên đường đó. |
| Endpoint giả danh Enrollment Service | Client xác minh server certificate và đúng identity | Sai CA/SAN verification vẫn cho phép kết nối nhầm. |
| Workload khác giả làm Grade API | Server yêu cầu client certificate/identity được tin cậy | Một CA cấp cert quá rộng hoặc role dùng chung có thể phá giới hạn. |
| Service đã xác thực gọi operation ngoài quyền | mTLS xác định service caller | **Cần AuthZ** theo action/resource; mTLS không chặn tự động. |
| Service bị chiếm và lấy/được dùng private key | Kẻ tấn công có thể hoạt động trong phạm vi identity ấy | Cần key isolation, rotation/revocation, workload containment và least privilege. |
| SQL injection/BOLA/IDOR trong payload | TLS bảo vệ dữ liệu khi truyền | Không ngăn input độc hại hay truy cập object trái quyền. |
| Dữ liệu bị ghi vào log, cache, broker, backup | Không bảo vệ những bản sao đã ra khỏi kênh TLS | Cần bảo vệ dữ liệu at rest, quyền, retention và log minimization. |
| Relay/replay message đã lưu từ queue | TLS bảo vệ hop lúc message truyền | Cần job authorization, nonce/revision, dedupe và idempotency. |
| TLS termination ở proxy | Có thể bảo vệ hop client–proxy và hop khác nếu cấu hình | **Không có end-to-end TLS mặc nhiên** qua proxy; phải kiểm hop tiếp theo. |
| CA hoặc control plane bị chiếm quyền | Có thể phát hành danh tính giả được trust | Cần bảo vệ CA, phân trust domain, giám sát và kế hoạch thu hồi. |

### 4.1. Asset và hậu quả cần bảo vệ

Trước khi quyết định bắt buộc mTLS mọi nơi, xác định tài sản: hồ sơ học viên, điểm, quyền đổi IAM, private signing key, dữ liệu báo cáo, backup và tính khả dụng. Trả lời **một workload ít quyền bị chiếm có thể gọi service nào và gây side effect gì** quan trọng hơn việc chỉ đếm số kết nối đang dùng TLS.

### 4.2. Defense in depth thay vì “mTLS giải quyết tất cả”

Một kiến trúc có thể kết hợp:

- mTLS xác minh peer identity và bảo vệ kết nối.
- Network policy/egress giới hạn service nào có thể kết nối đến đâu.
- Service policy cho phép **đúng caller identity, action và resource**.
- Database/KMS grants giới hạn quyền của workload gây side effect.
- Input validation/parameterization kiểm soát dữ liệu không đáng tin.
- Audit/metrics phát hiện identity bất thường, cấu hình permissive và thất bại certificate.

Những lớp này có giá trị khác nhau; **ba proxy cùng tin một certificate authority quá rộng** không tự tạo ba ranh giới độc lập.

## 5. Xác định danh tính thật sự trong certificate

Trong service communication, cần biết rõ **chứng chỉ đại diện cho điều gì**. Một certificate có thể đại diện cho DNS endpoint, workload/service identity hoặc principal theo mô hình PKI nội bộ.

### 5.1. Subject Alternative Name (SAN)

Danh tính TLS hiện đại thường được kiểm tra trong **Subject Alternative Name** của X.509 certificate:

- **DNS SAN:** `grades.service.internal`, dùng khi client trông đợi một tên DNS cụ thể.
- **URI SAN:** chẳng hạn một SPIFFE ID, dùng để biểu đạt workload identity trong hệ thống hỗ trợ.
- **IP SAN:** khi một hệ thống kết nối theo địa chỉ IP và policy xác minh IP SAN tương ứng.

Không nên dựa vào Common Name (CN) như cơ chế thay thế kiểm tra SAN hoặc chấp nhận wildcard quá rộng vì “tiện vận hành”.

### 5.2. EKU và mục đích sử dụng

**Extended Key Usage (EKU)** có thể giới hạn mục đích của certificate, điển hình `serverAuth` và `clientAuth`. Bên xác minh cần thực thi các điều kiện thích hợp theo nền tảng và trust policy. Một certificate được phát cho TLS server **không mặc nhiên nên được chấp nhận làm client identity** ở service quyền cao.

Các extension khác như Basic Constraints, Key Usage, path length và policy constraints cũng tham gia kiểm tra chain. Một leaf certificate không được tự xem là CA chỉ vì có tên gần giống CA.

### 5.3. Danh tính không bằng địa chỉ IP hoặc tên deployment

IP của pod có thể thay khi rollout; một service DNS có thể trỏ đến nhiều workloads; một namespace Kubernetes không tự xác nhận principal. Chọn **định danh ổn định theo nhiệm vụ và cơ chế cấp phát có thẩm quyền**, sau đó xác thực nó bằng certificate.

### 5.4. Bảng phân biệt ba lớp identity

| Identity | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| **Connection peer identity** | `spiffe://learning.example/ns/prod/sa/grade-api` | Chứng minh workload đối tác trên kết nối theo trust policy. |
| **Initiating user identity** | Giảng viên `teacher-17` | Xác minh quyền nghiệp vụ trên lớp/tenant và thao tác. |
| **Effective execution identity** | `export-worker-prod` có DB read role | Giới hạn quyền kỹ thuật khi chạm database, storage, KMS. |

Một request có thể cần tất cả ba. **Không thay user permission bằng việc Grade API có certificate hợp lệ**.

## 6. SPIFFE/SPIRE và workload identity trong service mesh

Trong một số hệ sinh thái, **SPIFFE** cung cấp quy ước định danh workload. Ví dụ:

```text
spiffe://learning.example/ns/prod/sa/grade-api
spiffe://learning.example/ns/prod/sa/enrollment-service
spiffe://learning.example/ns/prod/sa/certificate-issuer
```

Đây là các **ID minh họa**, không có ý nói tất cả hệ thống tự phát ID theo namespace/service-account đúng chuỗi này. Phương thức ánh xạ workload với ID phụ thuộc bộ điều khiển và policy cấp phát.

### 6.1. SPIFFE ID và SVID

- **SPIFFE ID:** tên định danh có dạng URI trong một trust domain.
- **X.509-SVID:** chứng chỉ X.509 và khóa tương ứng mang SPIFFE ID trong URI SAN, dùng để xác thực workload qua TLS khi hạ tầng hỗ trợ.
- **JWT-SVID:** loại token theo SPIFFE với semantics riêng, không phải X.509 client certificate cho mTLS.
- **SPIRE:** một triển khai phổ biến giúp đăng ký, xác thực workload và cấp danh tính SVID; **không phải thành phần bắt buộc duy nhất** để dùng SPIFFE.

### 6.2. Trust domain và quan hệ tin cậy

Một ID `spiffe://learning.example/...` không đáng tin chỉ vì chuỗi giống SPIFFE. Bên xác minh phải có **trust bundle/CA thích hợp** và chính sách chấp nhận trust domain tương ứng. Khi liên kết nhiều trust domains, phải cấu hình federation/trust có chủ đích; không tự chấp nhận mọi domain hoặc mọi chứng chỉ có URI SAN.

### 6.3. Tách danh tính theo workload và môi trường

`certificate-issuer-prod` không nên dùng chung danh tính với `preview-worker-dev` hoặc `notification-worker-prod`. Nếu tất cả dùng cùng SVID/credential `platform-service`, mTLS chỉ xác nhận “thuộc platform”, không thể giới hạn **các vai trò có mức tác động khác nhau**.

Một danh tính chi tiết giúp policy viết kiểu “Grade API được gọi Enrollment read endpoint” và “Preview Worker không được gọi Issuer/KMS”, nhưng không ngăn **một chủ thể bị chiếm toàn quyền sử dụng credential hợp lệ trong chính phạm vi của nó**.

## 7. PKI và trust roots: ai có quyền cấp danh tính?

mTLS vận hành trên nền **Public Key Infrastructure (PKI)**: phát hành certificate, ký chain, phân phối trust roots, quản lý private key, xoay vòng và xử lý sự cố.

```mermaid
flowchart TD
    ROOT["Protected root CA / trust anchor"]
    ICA["Scoped issuing CA"]
    REG["Workload registration / attestation"]
    GRADE["Grade API certificate + key"]
    ENROLL["Enrollment certificate + key"]
    ISS["Certificate Issuer certificate + key"]
    V["Peer validation + authorization"]

    ROOT --> ICA
    REG --> ICA
    ICA --> GRADE
    ICA --> ENROLL
    ICA --> ISS
    GRADE --> V
    ENROLL --> V
    ISS --> V
```

Sơ đồ có tính khái niệm. Trong một triển khai thực tế, root có thể được giữ offline, sử dụng intermediate CA, dịch vụ CA managed hoặc các cơ chế cấp phát workload identity khác. **Đường cấp certificate là một trust boundary quan trọng không kém đường gửi request**.

### 7.1. Chọn trust anchor theo phạm vi cần tin

Nếu tất cả môi trường dev, staging và production dùng cùng CA và server chấp nhận mọi leaf từ CA, một credential dev bị lộ có thể được dùng để giả danh một principal được tin rộng hơn theo policy. Tách **trust domain, issuing CA hoặc policy xác minh identity** phù hợp với rủi ro và điều kiện vận hành.

Không nhất thiết mỗi service phải có một root CA riêng. Mục tiêu là **có thẩm quyền cấp phát và ràng buộc chấp nhận rõ**, không tạo PKI phức tạp mà không thêm thuộc tính bảo vệ.

### 7.2. Cấp phát phải gắn với workload thực

CA hoặc registration authority phải xác minh requester thực sự được cấp identity đó. Một API kiểu `issue_cert(subject_from_request)` không kiểm tra workload có thể tạo **certificate impersonation** ngay cả khi hệ thống TLS đúng.

Cần kiểm tra:

- Chỉ principal được phép mới có thể yêu cầu chứng chỉ cho identity.
- Registration/attestation mapping workload → identity có owner, review và audit.
- CSR/public key/certificate được cấp theo policy key strength, SAN, EKU và lifetime.
- Credential không được phát sang môi trường hoặc namespace ngoài phạm vi.
- Quyền thay CA policy/trust bundle nằm trong control plane được bảo vệ.

### 7.3. Bảo vệ root và issuing CA

Một CA signing key bị chiếm có thể cho phép phát chứng chỉ mà hệ thống đang tin. Bảo vệ CA bằng quyền tối thiểu, quy trình vận hành có phê duyệt, bảo vệ khóa phù hợp, audit, backup/khôi phục và cơ chế thay thế tin cậy. Hệ thống phải có kế hoạch **đổi trust anchor khi CA bị nghi ngờ**, không chỉ đổi leaf certificate.

## 8. Kiểm tra certificate của server: không chỉ “TLS handshake thành công”

Ở phía client, phải kiểm tra **đúng endpoint mình muốn gọi**. Những điểm chính:

1. Trust chain dẫn đến CA/trust anchor được chấp nhận cho use case.
2. Certificate còn trong thời hạn và phù hợp key usage/EKU/policy.
3. Identity trong SAN phù hợp **tên DNS hoặc workload identity mong đợi**, không chỉ “certificate thuộc một CA bất kỳ”.
4. Nếu dùng SNI, ALPN hoặc proxy routing, cấu hình phải tương ứng endpoint mong muốn; **SNI tự nó không chứng minh identity**.
5. Các điều kiện trạng thái/revocation được thực hiện theo chính sách/khả năng nền tảng.
6. Không tắt xác minh trong production khi gặp lỗi chứng chỉ.

### 8.1. Một lỗi thiết kế thường thấy

```python
# Pseudocode CÓ LỖ HỔNG, không chạy trong production.
response = http_client.get(
    "https://enrollment.internal",
    verify=False,
)
```

Đặt `verify=False` hoặc cơ chế tương đương làm client bỏ một kiểm soát trọng yếu: **không thể dựa vào handshake để xác nhận đúng server**.

### 8.2. Đừng trust mọi certificate của một root quá rộng

Ngay cả khi chain hợp lệ, một cert cho `preview-worker` không được mặc định xác thực là `enrollment-service`. Sau kiểm tra chain, phải bảo đảm **expected peer identity** theo policy (DNS SAN hoặc URI SAN + mapping phù hợp).

### 8.3. Certificate pinning không phải giải pháp mặc định

Pin leaf certificate có thể gây đứt kết nối khi rotation, thay CA hoặc disaster recovery; pin quá rộng lại ít giá trị. Khi có nhu cầu pinning, phải có vòng đời cập nhật và backup pins phù hợp. Nhiều hệ thống nội bộ có thể dùng **đúng CA trust và workload identity authorization** thay vì tự tạo pinning khó vận hành.

## 9. Kiểm tra client certificate: mTLS không tự tạo quyền gọi API

Ở phía server, cấu hình bắt buộc client authentication theo yêu cầu (không chỉ “request certificate nhưng vẫn cho anonymous”). Server kiểm tra chain, purpose, lifetime và **danh tính caller**. Sau đó, **application/service policy** đánh giá caller này được làm gì.

### 9.1. Ba tầng cần tách

```text
Network reachability
  -> Có đường TCP đến service?

TLS mutual authentication
  -> Peer sở hữu credential hợp lệ cho identity nào?
  -> Server/client xác minh đúng chain và expected identity?

Authorization at service boundary
  -> Identity này được gọi operation nào?
  -> Resource/tenant/state/approval có hợp lệ?
  -> Workload thực thi có quyền tối thiểu?
```

Nếu có mTLS nhưng endpoint `POST /internal/certificates/sign-any` nhận raw payload và cho **bất kỳ workload có client certificate từ root chung** gọi, có thể vẫn tạo **confused deputy**: callee dùng quyền ký mạnh cho caller thiếu thẩm quyền nghiệp vụ.

### 9.2. Ví dụ service identity policy

| Caller identity đã xác minh | Callee / operation | Kết quả mong đợi |
| --- | --- | --- |
| `grade-api-prod` | Enrollment `GetAssignments` | ALLOW nếu service permission và resource scope phù hợp. |
| `notification-worker-prod` | Enrollment `GetAssignments` | DENY nếu nhiệm vụ không cần dữ liệu ấy. |
| `preview-worker-prod` | Certificate Issuer `Issue` | DENY dù certificate client hợp lệ. |
| `certificate-issuer-prod` | KMS `Sign` đúng key | Chỉ khi KMS grants cho phép; Issuer vẫn phải kiểm job nghiệp vụ. |
| `grade-api-dev` | Production Grade DB | DENY do môi trường/trust policy. |
| `report-worker-prod` | Grade DB `SELECT` theo job | Có thể ALLOW trong phạm vi job và DB grants; không `UPDATE`. |

### 9.3. Kết nối được xác thực vẫn có thể mang lệnh trái quyền

Mỗi RPC/HTTP request cần xét input và quyền. `tenant_id` hoặc `is_admin=true` trong body **không được biến thành authority** chỉ vì request đến qua mTLS. Với dữ liệu có ngữ cảnh người dùng, service phải có bằng chứng user/delegation đúng hành động và tài nguyên.

## 10. Từ certificate identity đến principal trong ứng dụng

Ứng dụng thường không trực tiếp kiểm X.509 ở mọi handler. Một TLS terminator, reverse proxy hoặc sidecar có thể đưa peer identity vào **request context có nguồn đáng tin**.

### 10.1. Mối nguy từ header tự khai

```text
Bad:
  POST /internal/publish
  X-Verified-Client: certificate-issuer-prod
  X-Tenant: school-A

Backend:
  if X-Verified-Client == "certificate-issuer-prod":
      execute()
```

Nếu một caller có thể gửi trực tiếp header này qua đường không được bảo vệ, danh tính bị **spoof**. Tên header có chữ `Verified` không tự tạo sự xác minh.

### 10.2. Hợp đồng khi có TLS proxy

- Proxy/sidecar thực sự xác minh chứng chỉ và identity peer từ TLS.
- Backend **không có đường trực tiếp** nhận caller tự khai trusted identity, hoặc chính backend xác thực peer/context ở kênh riêng phù hợp.
- Proxy loại bỏ/tạo lại các header reserved; xác minh kết nối proxy–backend hoặc boundary tương ứng.
- Mapping identity → application principal rõ ràng, không nhầm `spiffe://...` với user role hay tenant.
- Policy áp trên **identity đã được xác minh** và operation, không chỉ nguồn IP.
- Khi proxy lỗi hoặc không cung cấp identity, backend không mặc định dùng `system-admin`.

### 10.3. Không chuyển nhầm chứng chỉ thành user identity

Nếu `Grade API` đại diện cho 10.000 người dùng, tất cả request của họ có cùng identity `grade-api-prod` ở kết nối tới Enrollment Service. Enrollment phải biết **yêu cầu cho user nào** bằng context/delegation được xác thực theo thiết kế, hoặc tự đánh giá scope mà Grade API được cấp. Không dùng một dòng code “service trusted → cho phép mọi user”.

## 11. mTLS với gateway, sidecar và service mesh: bảo vệ hop nào?

Trong một kiến trúc nhiều proxy, chữ “mTLS enabled” rất dễ gây hiểu nhầm. TLS bảo vệ **kết nối giữa hai TLS endpoints**, không tự xuyên qua các điểm termination.

```mermaid
flowchart LR
    APP1["Grade API process"]
    PROXY1["Outbound sidecar"]
    NET["Cluster network"]
    PROXY2["Inbound sidecar"]
    APP2["Enrollment process"]

    APP1 -->|"local hop: verify protection"| PROXY1
    PROXY1 -->|"mTLS workload identities"| NET
    NET --> PROXY2
    PROXY2 -->|"local hop: verify protection"| APP2
```

Ở một service mesh sidecar, kết nối qua mạng giữa proxies có thể dùng mTLS, nhưng **APP → sidecar** và **sidecar → APP** không tự được bảo vệ bằng mTLS riêng. Những hop cục bộ cần được đánh giá theo isolation process/pod, socket permissions, traffic interception, local-network threat model và runtime hardening.

### 11.1. Termination và origination

- **TLS termination:** proxy nhận và giải mã TLS rồi chuyển dữ liệu lên hop khác.
- **TLS origination:** proxy tạo kết nối TLS mới tới upstream.
- **TLS passthrough:** proxy có thể chuyển dòng TLS mà không giải mã nội dung application, phụ thuộc kiểu routing.

Một đường `Internet → Gateway (TLS) → API (plaintext)` không phải TLS end-to-end. Nếu hop Gateway → API có rủi ro, phải bảo vệ hoặc giới hạn phù hợp, chẳng hạn re-encrypt/mTLS và network policy.

### 11.2. Phân biệt mesh mTLS với application-level mTLS

Service mesh có thể thực hiện mTLS mà application code không trực tiếp load certificates. Điều này giúp rotation và policy thống nhất, nhưng **không biến TLS thành end-to-end identity ở application process** nếu nó đã được terminate trong sidecar. Application phải nhận context đáng tin và enforcement đúng vị trí.

### 11.3. Mesh không tự thay authorization

Ngay cả khi traffic A–B đi qua mTLS, B vẫn phải phân biệt `GetCourseCatalog` với `GrantAdminRole`. Policy mesh có thể chặn identity A không được gọi B hoặc một path/method nếu cấu hình hỗ trợ, nhưng các điều kiện như **giảng viên có quyền trên lớp L** thường cần authorization ở domain/service.

## 12. Strict, permissive và plaintext fallback

Nhiều nền tảng/service mesh có chế độ yêu cầu mTLS bắt buộc hoặc **permissive** để hỗ trợ migration, và các cấu hình cho phép plaintext trong một số đường.

### 12.1. Rủi ro khi permissive thành mặc định lâu dài

Nếu service chấp nhận cả mTLS và plaintext, caller có thể chọn một đường **không trình client certificate**. Khi policy ứng dụng cho phép “nội bộ không có identity” hoặc default principal quyền cao, bảo vệ mTLS trở nên hình thức.

- **Giai đoạn migration:** permissive có thể cần trong một thời gian có kiểm soát.
- **Trạng thái đích:** những service nhạy cảm nên yêu cầu peer identity ở mọi đường cần bảo vệ, với ngoại lệ được thiết kế rõ.
- **Bằng chứng:** đo số kết nối plaintext, nguồn và đường đi; xác nhận không có direct-origin/admin port bypass.
- **Khi không tương thích:** không tắt xác minh certificate trong production để “cho thông”.

### 12.2. Service mesh và ingress/egress

Ingress từ Internet có thể dùng server-authenticated HTTPS, user authN và policy riêng; **không phải mọi browser đều có client certificate**. Sau ingress, gateway có thể dùng workload mTLS khi gọi backend, nhưng backend cần user/delegation context đáng tin.

Egress tới external partner có thể yêu cầu client certificate riêng theo hợp đồng đối tác. **Đừng dùng chung internal workload CA/cert cho mọi nhà cung cấp**; giới hạn trust roots, key scope, rotation và contract của mỗi tích hợp.

### 12.3. Health checks và bootstrap

Probe hoặc control plane có thể dùng đường riêng, nhưng đường ấy không nên cho phép gọi privileged business endpoints mà không có authorization. Nếu health check cần ngoại lệ, chỉ cho đúng operation và nguồn đáng tin; không mở một `/internal/*` không có guard vì “probe không có cert”.

## 13. Code mẫu: mTLS trong Go theo ý định thiết kế

Ví dụ sử dụng thư viện TLS chuẩn của Go để diễn đạt hai phía. Đây là **bản minh họa cấu hình**, giả định certificate/key và CA đã được cấp an toàn; không tự thực hiện workload attestation, certificate rotation, authorization theo nghiệp vụ, hoặc xử lý lỗi production đầy đủ.

### 13.1. Server yêu cầu và xác minh client certificate

```go
// Phác thảo cấu hình. CA pool phải đến từ nguồn được quản trị.
serverCert, err := tls.LoadX509KeyPair("server.crt", "server.key")
if err != nil { return err }

clientCA := x509.NewCertPool()
if ok := clientCA.AppendCertsFromPEM(trustedClientCABundle); !ok {
    return errors.New("no trusted client CAs loaded")
}

serverTLS := &tls.Config{
    MinVersion:   tls.VersionTLS13,
    Certificates: []tls.Certificate{serverCert},
    ClientCAs:    clientCA,
    ClientAuth:   tls.RequireAndVerifyClientCert,
}

// Dùng serverTLS trong HTTP/gRPC server.
// Quan trọng: xác minh client cert chain chưa đủ để cho phép mọi RPC.
// Handler/mesh policy phải authorize identity đối với operation.
```

`tls.RequireAndVerifyClientCert` yêu cầu client certificate hợp lệ theo bộ kiểm tra/CA cấu hình. Nhưng nếu **tất cả workload trong cùng CA** đều có thể trình cert và server không kiểm identity cụ thể, những service không có business permission vẫn có thể gọi API.

### 13.2. Client xác minh server và trình certificate riêng

```go
// Phác thảo cấu hình client.
clientCert, err := tls.LoadX509KeyPair("client.crt", "client.key")
if err != nil { return err }

serverCAs := x509.NewCertPool()
if ok := serverCAs.AppendCertsFromPEM(trustedServerCABundle); !ok {
    return errors.New("no trusted server CAs loaded")
}

clientTLS := &tls.Config{
    MinVersion:   tls.VersionTLS13,
    Certificates: []tls.Certificate{clientCert},
    RootCAs:      serverCAs,
    ServerName:   "enrollment.service.internal",
}

// Sử dụng clientTLS trong HTTP transport / gRPC credentials.
// Không dùng InsecureSkipVerify cho production.
```

`ServerName` ở đây minh họa **kiểm tra DNS SAN** cho endpoint. Nếu certificate dùng **URI SAN/SPIFFE identity** thay vì DNS SAN, cần cơ chế xác minh identity phù hợp được triển khai bởi thư viện/mesh và được review; **không chỉ thay ServerName bằng SPIFFE URI rồi mong Go tự hiểu đó là tên DNS**.

### 13.3. Sau handshake vẫn phải đánh giá quyền

```python
# Pseudocode ở lớp application, peer_identity lấy từ TLS context tin cậy.
def get_student_grade(request):
    peer = trusted_tls_context.verified_peer_identity(request)
    if peer is None:
        raise Unauthorized()

    if not service_policy.allows(peer, "grades:read"):
        raise Forbidden()

    actor = verify_user_delegation_or_workflow_authority(request)
    grade = load_authoritative_grade(request.path["grade_id"])

    if business_policy.evaluate(
        actor, action="grades:read", resource=grade
    ) != "ALLOW":
        raise Forbidden()

    return only_authorized_grade_fields(actor, grade)
```

Phần `verified_peer_identity` chỉ được lấy từ kết quả TLS thực sự hoặc một proxy context không thể bị giả theo thiết kế. Một HTTP header do client tự gửi **không tương đương**.

## 14. Certificate lifecycle: phát hành, phân phối, xoay vòng, hết hạn

mTLS dùng certificates và keys như một cơ chế danh tính sống, không phải “tạo một lần rồi quên”. Quy trình vận hành cần bao phủ:

```mermaid
flowchart LR
    REG["Register/attest workload"]
    ISSUE["Issue scoped certificate"]
    USE["Use via TLS / validate peer"]
    ROT["Rotate certificate and key"]
    RET["Retire previous credential"]
    INC["Incident revoke/replace trust"]

    REG --> ISSUE --> USE --> ROT --> RET
    USE -.-> INC
    ROT --> USE
```

### 14.1. Certificate lifetime

Certificate ngắn hạn có thể giảm cửa sổ một credential lộ còn được tin; nhưng nó đòi hệ thống tự động cấp phát/rotation đáng tin cậy. Certificate dài hạn giảm thao tác rotate nhưng kéo dài thời gian ảnh hưởng và dễ bị bỏ quên.

Không có một TTL đúng cho mọi hệ thống. Phải cân nhắc **khả năng tự động hóa, clock skew, độ trễ phân phối trust bundle, availability của CA, kết nối lâu và yêu cầu thu hồi**.

### 14.2. Rotation không chỉ thay file trên disk

Các workload có thể giữ TLS config/certificate trong bộ nhớ hoặc connection pool. Thay file cert chưa chắc làm các phiên đang dùng tự cập nhật. Kế hoạch rotation cần xem:

- Cách process/sidecar nạp certificate mới không gây gián đoạn ngoài dự kiến.
- Thời gian chồng lấp để hai bên chấp nhận roots/intermediate keys cần thiết.
- Cách xác minh workload mới dùng key/cert mới.
- Thời gian các **kết nối đã thiết lập** còn tồn tại và khi nào cần reconnect.
- Cách rollback có kiểm soát khi phát hiện cert mới sai SAN/EKU/policy.
- Cách retire leaf/key cũ và xóa bí mật không còn dùng.

### 14.3. Revocation khó hơn “xóa một file”

Thu hồi một certificate có thể dùng CRL, OCSP hoặc biện pháp khác tùy PKI/TLS stack; trong hệ thống service-to-service, certificate rất ngắn hạn và identity policy/CA rotation cũng là các chiến lược thường được cân nhắc. **Không nên mặc định mọi thư viện TLS đều kiểm CRL/OCSP hoặc thu hồi leaf ngay lập tức**.

Cần định nghĩa mức độ:

- Leaf hết hạn: phiên mới sẽ bị từ chối nếu thời gian/chain được kiểm đúng.
- Leaf bị nghi lộ: xử lý theo revocation strategy, phát credential mới và giảm khả năng kẻ tấn công tiếp tục dùng.
- CA/trust root bị nghi lộ: có thể phải thay cả trust bundles/issuing authority, không chỉ leaf.
- Connection đã mở: việc thu hồi certificate không nhất thiết tự động ngắt ngay mọi phiên còn hoạt động.

### 14.4. Identity lifecycle gắn với service lifecycle

Khi một service/người vận hành/môi trường bị xóa, phải thu hồi quyền cấp certificate và xóa identity registrations không còn hợp lệ. Nếu một workload bị đổi nhiệm vụ, policy của danh tính cũ không được để lại wildcard grants.

## 15. Bảo vệ private key và đường cấp phát credential

Một certificate public không phải secret, nhưng **private key** tương ứng là tài sản nhạy cảm. Ai sử dụng được key có thể mạo danh workload trong giới hạn certificate và trust policy.

### 15.1. Những nơi có nguy cơ lộ key

- Source repository, CI logs và build artifacts.
- Container image hoặc layer image chứa `.key` tĩnh.
- Environment variable, command line hoặc debug dump.
- Volume/secret mount có quyền đọc quá rộng.
- Backup/snapshot không kiểm soát quyền và retention.
- Container/process bị chiếm có thể đọc key trong memory/disk nếu không có isolation phù hợp.
- Shared service account hoặc sidecar có quyền cấp cert cho workload khác.

### 15.2. Kiểm soát theo khả năng nền tảng

Cân nhắc workload identity, secret manager, cơ chế phát hành chứng chỉ tự động, SDS/secret delivery trong service mesh, protected key store hoặc HSM/KMS khi threat model yêu cầu và công nghệ hỗ trợ. Cấu hình quyền file/process/container, volumes và access control phù hợp.

Không phải mọi private key của TLS đều lưu được trong HSM với mọi proxy và TLS stack; lựa chọn cần phù hợp công nghệ thực, độ trễ và vận hành. **Không tuyên bố “dùng KMS” là đủ** nếu workload vẫn có quyền xuất key hoặc control plane cho phép cấp cert mạo danh.

### 15.3. Kiểm soát certificate issuer như privileged service

Một workload cấp chứng chỉ có thể tạo danh tính được tin bởi nhiều service. Chính vì vậy, certificate issuance nên có separation of duties/policy, audit, giới hạn subject/SAN, workload attestation, thời hạn và giám sát bất thường. Hãy review **ai có thể cấp danh tính cho `certificate-issuer-prod`** vì đó là đường leo thang rất mạnh.

## 16. TLS versions, cipher suites và tính tương thích

TLS bảo vệ dữ liệu nếu dùng phiên bản, thư viện và cấu hình phù hợp. Về nguyên tắc:

- Ưu tiên **TLS 1.3** khi hệ sinh thái hỗ trợ; TLS 1.2 có thể vẫn cần theo baseline tương thích với cipher suites và kiểm soát hiện đại.
- Tránh cho phép những phiên bản TLS cũ/thuật toán lỗi thời ngoài chính sách an toàn đã chấp thuận.
- Dùng thư viện TLS phổ biến, được duy trì và cấu hình theo khuyến nghị của nền tảng.
- Không viết thuật toán handshake/mã hóa riêng để “đơn giản hóa mTLS”.
- Kiểm certificate hostname/identity, chain, expiry và purpose; không tự bỏ xác minh trong test rồi mang cấu hình sang prod.
- Cấu hình ALPN/HTTP2/gRPC khi có yêu cầu, nhưng **ALPN chỉ thương lượng protocol ứng dụng**, không tạo authorization.
- Thiết kế timeout, connection limits, handshake rate limiting, retries và DoS controls phù hợp.

### 16.1. TLS 1.3 0-RTT và replay

TLS 1.3 có cơ chế **early data (0-RTT)** trong một số cấu hình, với các đặc tính replay cần được xét. Nếu ứng dụng nhận early data, không nên cho các thao tác **không idempotent hoặc nhạy cảm** dựa vào giả định “TLS đã mã hóa nên không thể replay”. Có thể **tắt 0-RTT** hoặc áp chống replay/idempotency phù hợp với threat model và khả năng TLS stack.

Không phải mọi triển khai tự động bật 0-RTT. Bài học ở đây là: **mã hóa kết nối và tính duy nhất của hành động là hai bảo đảm khác nhau**.

### 16.2. Cấu hình cipher suite không thay role policy

Một kênh dùng TLS 1.3 với crypto mạnh vẫn có thể phục vụ request `grant-admin` từ caller không có quyền nếu server không kiểm authorization. Security review nên tách **transport security** khỏi **resource-level security**.

## 17. mTLS với database, broker và API đối tác

### 17.1. Service → database

Một số database/driver hỗ trợ client certificate authentication hoặc TLS với certificate verification. Nếu DB xác thực `grade-api-prod`, nó biết **database principal/connection identity** theo cấu hình, nhưng vẫn không tự biết giảng viên cuối có quyền trên `grade_id`.

Kết hợp:

- TLS peer validation và yêu cầu client identity khi DB hỗ trợ/cần.
- DB role ít quyền theo workload; tránh `db_admin` dùng chung.
- Truy vấn tham số hóa, tenant/resource scope, RLS nếu phù hợp.
- Quản lý kết nối pool, session tenant context và rollback.
- Conditional write/version guard để bảo vệ dữ liệu khi trạng thái thay đổi.

### 17.2. Service → message broker

Kết nối producer/consumer đến broker có thể dùng mTLS để xác thực workload; broker ACL giới hạn publish/subscribe theo topic. Nhưng một event `approved=true` trong message **không tự trở thành một authorization decision**. Worker cần xác minh job/approval/resource theo nguồn có thẩm quyền.

Khi message được lưu ở broker, TLS của đường truyền đã kết thúc ở broker. Dữ liệu tại topic, DLQ, replay, archive và consumer storage cần kiểm soát quyền/retention/mã hóa riêng nếu phù hợp.

### 17.3. Egress tới đối tác bên ngoài

Đối tác có thể yêu cầu client certificate được cấp riêng. Cần ghi rõ:

- Certificate/CA nào đối tác tin và danh tính nào đối tác thấy.
- Client xác minh hostname/certificate của **đúng đối tác**.
- Trust roots/certs của đối tác được **giới hạn use case**, không mặc định tin mọi CA nội bộ hoặc dùng credential chung.
- Chính sách rotation, callback, incident response và phối hợp khi thay CA.
- Quyền business API/scopes/tenant được kiểm tra độc lập với handshake thành công.

Không trao private internal CA key hoặc chứng chỉ được dùng để giả danh nhiều workload cho bên thứ ba.

## 18. Fail securely: khi xác minh mTLS hoặc PKI thất bại

Một hệ thống có thể gặp expired cert, unknown CA, mismatched SAN, clock drift, CA outage, revoked credential, rotation race hoặc lỗi proxy. **Không nên tự chuyển sang plaintext hoặc bỏ xác minh** để giữ API hoạt động bằng mọi giá.

| Sự cố | Hành vi phù hợp | Hành vi nguy hiểm |
| --- | --- | --- |
| Client cert không có/không được trust | Từ chối đường yêu cầu mTLS | Chấp nhận anonymous và gán service role mặc định. |
| Server SAN không khớp tên mong đợi | Dừng kết nối hoặc điều tra cấu hình | `verify=false`, tin mọi endpoint cùng CA. |
| Leaf cert hết hạn | Phiên mới không dùng cert hết hạn; rotate và giám sát | Tắt expiry check hoặc kéo dài cert không review. |
| Trust bundle lỗi hoặc sai trust domain | Từ chối identity không xác minh được | Chấp nhận root toàn cục quá rộng để “sửa nhanh”. |
| CA/issuer không sẵn sàng | Dùng credential còn hiệu lực theo policy, phục hồi issuance | Mở plaintext hoặc phát key tĩnh dùng chung. |
| Identity của workload bị thu hồi | Thực thi revocation/rotation/session policy đã định | Dùng quyền cũ vô hạn trên connections/caches. |
| Proxy truyền thiếu peer identity | Backend không suy ra danh tính quyền cao | Tin `X-User-Role: admin` tự khai. |
| Policy service không trả `ALLOW` | Từ chối hành động nhạy cảm hoặc trả unavailable | Coi “TLS verified” là permission thay thế. |
| DB/broker mTLS lỗi | Không dùng đường không xác thực nếu objective yêu cầu bảo vệ | Fallback `tcp://` plaintext hoặc admin account. |
| Retry/handshake quá nhiều | Limit/backoff và điều tra lỗi cấu hình | Retry storm làm cạn resource toàn cluster. |

### 18.1. Định nghĩa ngoại lệ có chủ đích

Có những endpoint công khai hoặc probe không yêu cầu client certificate, nhưng phải có **chính sách và network boundary riêng**. Một ngoại lệ phục vụ `GET /health` không được vô tình cho phép `POST /internal/issue-certificate`.

### 18.2. Không biến availability thành lý do mở quyền

Khi PKI mất khả dụng, hãy phân loại: service nào có thể tiếp tục bằng kết nối/cert còn hiệu lực theo policy, service nào phải tạm dừng, phương án rollback/renew ở đâu. **Không hứa mọi sự cố sẽ không ảnh hưởng SLO** nếu không có cơ chế dự phòng và được kiểm chứng.

## 19. Case study: Grade API, Enrollment và Certificate Issuer

### 19.1. Hệ thống và trust boundaries

Một nền tảng học tập có:

- **Student/Teacher Portal:** gọi public API qua HTTPS và user authentication.
- **Grade API:** kiểm tra quyền giảng viên trên lớp/tenant, xử lý điểm.
- **Enrollment Service:** cung cấp quan hệ học viên–lớp và giảng viên–lớp.
- **Certificate Issuer:** phát hành chứng chỉ theo job đã được duyệt; giữ quyền gọi KMS Sign.
- **Notification Worker:** gửi thông báo, không cần quyền ký.
- **DB/KMS/Broker:** các protected resources với quyền hạ tầng riêng.
- **Service mesh:** vận chuyển traffic giữa workloads bằng mTLS khi cấu hình đúng.

```mermaid
flowchart TD
    PORTAL["Portal / user authentication"]
    GATE["Gateway: public HTTPS"]
    GRADE["Grade API / workload G"]
    ENROLL["Enrollment / workload E"]
    JOB[("Approved certificate job")]
    ISS["Certificate Issuer / workload I"]
    KMS["KMS Sign: restricted key"]
    NOTI["Notification Worker / workload N"]
    DB[("Grade database")]
    AUD[("Audit / telemetry")]

    PORTAL --> GATE --> GRADE
    GRADE <-->|"mTLS G–E + AuthZ"| ENROLL
    GRADE -->|"Authorized job"| JOB
    JOB --> ISS
    ISS -->|"mTLS hop + key policy"| KMS
    JOB --> NOTI
    GRADE -->|"mTLS/database role as supported"| DB
    GRADE -.-> AUD
    ISS -.-> AUD
```

Hình chỉ mô tả các hop theo **mục tiêu**. mTLS ở mỗi hop cần được xác nhận thực tế; KMS managed có thể sử dụng TLS với workload/IAM auth thay vì X.509 client certificate theo dịch vụ cụ thể. Không mặc định mọi KMS API đều hỗ trợ cùng một kiểu mTLS như mesh.

### 19.2. Thiết kế ban đầu có lỗ hổng

1. `Enrollment Service` chấp nhận mọi client cert từ CA chung, không kiểm identity/operation.
2. `Grade API` chỉ kiểm `role=teacher` mà không kiểm quyền trên class/tenant.
3. `Certificate Issuer` có `POST /internal/sign` nhận tùy ý `key_id` và payload.
4. `Notification Worker` dùng chung identity với Issuer, nên gọi được endpoint ký.
5. Mesh ở trạng thái permissive, một direct-origin route vẫn nhận plaintext.
6. Proxy gắn header `X-Service-Identity`, nhưng backend không loại header do caller gửi trực tiếp.
7. Certificate còn hạn rất dài; không có cơ chế rotation hoặc xử lý nghi lộ.
8. Log ghi nguyên PEM private key để debug lỗi khởi tạo TLS.
9. Khi certificate hết hạn, deployment thêm `verify=false` ở client.

**Kết luận threat model:** có mTLS tại một số vị trí không ngăn được confused deputy, cross-tenant access hay giả mạo danh tính qua đường bypass.

### 19.3. Security objectives

> **OBJ-MTLS-01 – Peer identity:** mọi hop Grade ↔ Enrollment và các hop nội bộ được phân loại nhạy cảm phải dùng kết nối có xác thực peer theo trust domain và identity mong đợi. Một workload thiếu identity được tin hoặc qua plaintext không được gọi operation nhạy cảm.

> **OBJ-MTLS-02 – Business authorization:** `Enrollment Service` chỉ phục vụ operation được cấp cho caller identity; Grade API vẫn kiểm user/action/class/tenant, không dùng mTLS như quyền nghiệp vụ.

> **OBJ-MTLS-03 – Privileged execution:** chỉ Certificate Issuer identity có quyền ký đúng key theo KMS/IAM; Issuer chỉ xử lý job/payload có thẩm quyền, không chấp nhận raw “sign anything” từ Notification Worker.

> **OBJ-MTLS-04 – Lifecycle and failure:** các certificate/key có nguồn cấp và thời hạn được quản trị, rotation/revocation có kế hoạch; khi thiếu bằng chứng TLS/authorization không có plaintext hoặc `ALLOW` fallback.

> **OBJ-MTLS-05 – Observable assurance:** có thể xác nhận runtime đang dùng mTLS ở các hop nhạy cảm, danh tính peer đúng, chính sách không permissive ngoài ngoại lệ và không lộ key/credential qua log.

### 19.4. Ma trận quyền theo service

| Peer identity | Đích | Action | Quyết định |
| --- | --- | --- | --- |
| `grade-api-prod` | Enrollment | `enrollment:read-relations` trong scope nghiệp vụ | ALLOW sau AuthZ phù hợp. |
| `notification-worker-prod` | Enrollment | `enrollment:read-all` | DENY. |
| `preview-worker-prod` | Grade DB | Raw `UPDATE` | DENY ở network/DB role. |
| `notification-worker-prod` | Certificate Issuer | `issue-any` | DENY; operation tổng quát không nên tồn tại. |
| `certificate-issuer-prod` | KMS | `Sign` đúng key | Có thể ALLOW với key grants; job guard vẫn bắt buộc. |
| `grade-api-dev` | Production Enrollment | Read/modify | DENY theo env/trust policy. |
| Caller không có client cert | Enrollment internal API | Mọi operation bảo vệ | Handshake/ingress từ chối nếu mTLS là bắt buộc. |

### 19.5. Thiết kế đề xuất

- **Service identity:** từng workload có certificate/identity và quyền riêng.
- **Trust roots:** production có chính sách cấp/nhận identity rõ; không chấp nhận cert chỉ vì CA chung mà không xét SAN/caller policy.
- **mTLS enforcement:** strict cho các hop được yêu cầu, không có direct-origin bỏ qua mesh; các ngoại lệ được liệt kê và kiểm thử.
- **Business policy:** Enrollment xác minh caller identity + action; Grade API kiểm chủ thể người dùng và resource/tenant.
- **Privileged service:** Issuer chỉ thực hiện `issue_approved_job(job_id)`, lấy payload/key từ nguồn có thẩm quyền; KMS grants hẹp.
- **Rotation:** tự động cấp/renew cert, metrics expiry và kiểm tra trust-bundle updates; có quy trình CA compromise.
- **Failure:** wrong SAN/expired cert/policy outage không thành plaintext hoặc allow; có cảnh báo và runbook.
- **Observability:** audit actor–workload–operation–outcome; không ghi private key, access token hoặc raw PII.

## 20. Ma trận kiểm thử mTLS và service communication

Kiểm thử phải bao phủ **handshake/certificate**, **routing/bypass**, **authorization**, **lifecycle** và **side effect**. Nên thực hiện trong môi trường thử được phép với identities và certificates giả lập theo policy, không lấy khóa production để test.

| ID | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| `MTLS-01` | Grade API có cert đúng gọi Enrollment đúng identity | Handshake thành công; operation hợp lệ được xử lý theo AuthZ. |
| `MTLS-02` | Client không trình certificate khi endpoint yêu cầu mTLS | Kết nối/operation bị từ chối theo cấu hình. |
| `MTLS-03` | Client trình certificate từ CA không được trust | Handshake bị từ chối. |
| `MTLS-04` | Client cert còn hiệu lực nhưng sai workload identity | Peer policy không cho phép operation nhạy cảm. |
| `MTLS-05` | Client cert không có EKU/purpose phù hợp | Bị từ chối theo policy xác minh. |
| `MTLS-06` | Client cert đã hết hạn hoặc chưa có hiệu lực | Không chấp nhận kết nối mới thiếu bằng chứng hợp lệ. |
| `MTLS-07` | Client gọi endpoint với cert server sai DNS/URI identity | Client từ chối peer không như mong đợi. |
| `MTLS-08` | Server cert ký bởi CA đúng nhưng SAN dành service khác | Client không chấp nhận nhầm identity. |
| `MTLS-09` | Client cấu hình bỏ verify trong deployment check | Policy/config test phát hiện và chặn. |
| `MTLS-10` | Workload dev thử gọi service production | Trust/env/authorization boundary từ chối. |
| `MTLS-11` | Preview Worker có client cert hợp lệ gọi Issuer | Không được ký do identity/action policy. |
| `MTLS-12` | Notification Worker gọi KMS `Sign` | IAM/KMS grants từ chối, dù có mTLS tới proxy. |
| `MTLS-13` | Grade API user A truy cập điểm tenant B qua mTLS | Business AuthZ chặn BOLA; không lộ dữ liệu B. |
| `MTLS-14` | Request tự gắn `X-Verified-Service` qua cổng direct origin | Header không thể giả identity/permission. |
| `MTLS-15` | Kết nối plaintext tới service yêu cầu strict mTLS | Không truy cập protected endpoint. |
| `MTLS-16` | Một route/port phụ bypass proxy/mesh | Regression test phát hiện; không side effect ngoài quyền. |
| `MTLS-17` | TLS termination tại gateway, hop backend thiếu bảo vệ theo policy | Architecture/deployment test phát hiện gap. |
| `MTLS-18` | Sidecar chạy mTLS nhưng backend nhận user role tự khai | Resource AuthZ không tin role giả. |
| `MTLS-19` | Issuing CA cố cấp identity nằm ngoài workload registration | Cơ chế attestation/issuance từ chối. |
| `MTLS-20` | Thay leaf cert trong rotation bình thường | Kết nối mới dùng cert mới; không bị downtime ngoài SLO. |
| `MTLS-21` | Trust bundle đổi CA trong rollout có giai đoạn chồng lấp | Peer đúng vẫn kết nối; roots cũ bị retire theo policy. |
| `MTLS-22` | Credential của workload bị thu hồi/nghi lộ | Xử lý connection/session/revocation đúng giới hạn đã định. |
| `MTLS-23` | Leaf hết hạn trong lúc CA không sẵn sàng | Không plaintext/skip verify fallback; telemetry rõ. |
| `MTLS-24` | TLS 1.3 0-RTT được hỗ trợ ở cấu hình test | Non-idempotent actions không nhận early data trái policy. |
| `MTLS-25` | Client dùng TLS/cipher cũ không thuộc baseline | Bị từ chối theo cấu hình đã quy định. |
| `MTLS-26` | Một TLS connection chở request cho hai user/tenant | Workload cert không bị coi là quyền user trên cả hai. |
| `MTLS-27` | Job đã hủy vẫn đến qua kết nối broker mTLS hợp lệ | Worker không thực thi do job/state authorization. |
| `MTLS-28` | Retry/replay event khi kết nối mTLS được nối lại | Idempotency/ngữ nghĩa job vẫn đúng, không tạo side effect lặp. |
| `MTLS-29` | Log lỗi handshake hoặc debug bị kích hoạt | Không ghi private key, token hay raw sensitive payload. |
| `MTLS-30` | KMS/DB/Policy không sẵn sàng sau handshake thành công | Không `ALLOW` hoặc dùng admin fallback khi thiếu quyền. |
| `MTLS-31` | Thay ACL service identity hoặc mesh mode trong rollout | Không xuất hiện instance permissive/bypass trái baseline. |
| `MTLS-32` | Request hợp lệ end-to-end trên đường được bảo vệ | Đúng peer, đúng service/user AuthZ, đúng resource và audit. |

### 20.1. Kiểm tra cả side effect

Một HTTP `403` không chứng minh an toàn nếu service đã tạo job, cập nhật DB hoặc gửi command ký KMS trước khi từ chối. Với negative tests cần quan sát:

- DB có bản ghi nào bị đọc/trả hoặc thay đổi ngoài quyền không?
- Job/outbox/queue có event trái quyền để worker thực thi muộn không?
- KMS có phát sinh signature không được phê duyệt không?
- Cache/export/log có rò dữ liệu tenant khác hoặc credential không?
- Các retry sau TLS reconnect có gây thêm side effect không?

### 20.2. Test theo từng hop, không chỉ theo cấu hình khai báo

Một file policy ghi `STRICT` chưa chứng minh traffic **thực sự đi qua proxy**; mesh có thể bị bypass qua port khác, sidecar chưa inject hoặc một workload nằm ngoài phạm vi enforcement. Cần phối hợp configuration tests, kết nối negative từ principal không hợp lệ, telemetry thực tế và kiểm tra đường dữ liệu.

### 20.3. Test client và server identity riêng

Server có thể yêu cầu client cert đúng nhưng client vẫn tắt server verification. Test hai chiều gồm **unknown CA, wrong SAN, wrong EKU, expired cert và expected identity mismatch**, không chỉ một test “client không cert”. Mỗi phía phải có bằng chứng đang xác thực đúng peer.

## 21. Quan sát vận hành và chỉ số cho mTLS

| Chỉ số | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Protected-hop mTLS coverage** | Phần trăm hop được yêu cầu thực sự dùng mTLS | Một route/port còn plaintext. |
| **Peer identity authorization denials** | Caller có cert nhưng sai action/resource | Mở quyền quá rộng hoặc workload cố vượt phạm vi. |
| **Certificate expiry window** | Thời gian còn lại trước hết hạn của leaf/intermediate | Cert có nguy cơ hết hạn đồng loạt. |
| **Rotation success / failure** | Khả năng tải và dùng credential mới | Reload lỗi, cert cũ tồn tại quá hạn, restart storm. |
| **Handshake failure breakdown** | Unknown CA, SAN mismatch, expiry, EKU, protocol | Trust bundle drift, sai identity, tấn công hoặc rollout lỗi. |
| **Permissive/plaintext connection count** | Phát hiện fallback chưa được loại bỏ | Môi trường nhạy cảm nhận kết nối không identity. |
| **Trust bundle / CA changes** | Ai, khi nào thay trust roots | Một CA lạ được thêm hoặc root cũ không retire. |
| **Service account / cert reuse** | Credential xuất hiện ở nhiều workload | Shared identity phá least privilege. |
| **Unauthorized operation side effects** | Phát hiện business AuthZ bị bỏ qua | Có DB/KMS action sau khi policy từ chối. |
| **Revocation propagation lag** | Thời gian credential/quyền cũ còn được chấp nhận | Vượt mức đã cam kết sau incident. |
| **p95/p99 handshake/connection latency** | Chi phí TLS, reconnect và availability | Handshake storm hoặc pool cấu hình sai. |
| **CA/identity service availability** | Khả năng cấp/renew identity cho workload | Outage làm certificates hết hạn hàng loạt. |
| **Certificate/private-key exposure events** | Tín hiệu từ secret scanning/ops | Key vào log/image/CI artifacts. |

### 21.1. Chỉ số không thay bằng chứng bảo mật

Một dashboard ghi “100% mesh mTLS” có thể đo chỉ traffic qua proxy, trong khi direct-origin route không được thống kê. **Định nghĩa mẫu số** phải là mọi hop/entry path nhạy cảm trong threat model, không chỉ traffic vốn đã qua sidecar.

### 21.2. Theo dõi danh tính mà không lộ bí mật

Log nên lưu **peer identity đã xác minh, đích, action, quyết định và mã lỗi**, với kiểm soát quyền xem; không cần log private key, raw certificate chain đầy đủ ở mọi request hoặc token. Đôi khi fingerprint certificate/serial giúp điều tra, nhưng vẫn cần đánh giá retention và khả năng liên kết dữ liệu.

### 21.3. Trade-off vận hành

mTLS có thể thêm CPU/handshake latency, chi phí phát hành/rotation và phụ thuộc control plane. Connection pooling, TLS session resumption và proxy hỗ trợ có thể cải thiện hiệu năng, nhưng cần đánh giá implications về credential lifecycle, authorization freshness và session handling. **Tối ưu chi phí không được bằng cách bỏ peer verification hoặc mở plaintext trong production**.

## 22. Các anti-pattern mTLS cần nhận diện

| Anti-pattern | Vì sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| **mTLS = tất cả quyền** | Peer identity hợp lệ không chứng minh business permission | AuthZ theo service action, resource và initiating actor. |
| **Trust CA nhưng bỏ expected identity** | Cert của service khác cùng CA có thể được tin | Kiểm SAN/URI/DNS identity và allowlist caller. |
| **Accept any client certificate** | Bất kỳ workload từ CA được tin có thể gọi operation quyền cao | ClientAuth bắt buộc + policy theo exact identity/operation. |
| **Server verification disabled** | Client có thể bị lừa kết nối endpoint giả | Xác minh trust root và server name/identity; sửa PKI đúng cách. |
| **Permissive forever** | Plaintext/anonymous route có thể bypass TLS policy | Migration có hạn, strict ở hop nhạy cảm và test bypass. |
| **Gateway/sidecar = end-to-end encryption** | Hop sau termination có thể plaintext | Vẽ từng TLS endpoint và bảo vệ từng hop theo threat model. |
| **Header tự khai là identity** | Direct caller giả `X-Service-Identity` | Lấy từ TLS context/proxy trust đã xác minh, chặn direct-origin. |
| **Dùng cùng cert mọi service** | Không phân biệt được principal; lộ key ảnh hưởng rộng | Identity/key theo workload và môi trường. |
| **Dev/prod cùng trust policy rộng** | Credential thử nghiệm có thể vào production | Tách hoặc giới hạn trust domains/caller policies. |
| **Key nằm trong container image** | Một image leak có thể mạo danh lâu dài | Phát credential runtime, hạn quyền, rotation, secret hygiene. |
| **Rotation bằng restart thủ công** | Cert hết hạn gây outage và triển khai dễ sai | Tự động rotation/reload và giám sát expiry. |
| **Không có incident plan cho CA** | CA bị chiếm tạo được cert giả hàng loạt | CA protection, trust-bundle rotation, isolate/revoke strategy. |
| **Không xét session cũ khi revoke** | Kết nối TLS đang mở có thể tiếp tục | Chính sách connection lifetime/reconnect và thu hồi thực tế. |
| **Dùng mTLS thay message security** | Broker lưu payload, queue replay không còn được TLS bảo vệ | Topic ACL, data minimization, job authority/idempotency. |
| **KMS Sign qua mTLS là đủ** | Privileged callee ký cho caller không đủ quyền | Narrow API, approved job và key-level IAM. |
| **Chỉ unit-test cấu hình** | Route thực tế có thể bypass mesh/proxy | Network/integration/failure tests theo hop và side effect. |

**Mẫu số chung:** security decision phải dựa trên **danh tính đã xác minh, phạm vi quyền và ranh giới thực**, không phải tên công nghệ hoặc nhãn “internal”.

## 23. Quy trình thiết kế và triển khai mTLS từng bước

### Bước 1. Xác định tài sản, caller và điểm tác động

Liệt kê API, database, broker, KMS, admin/CI/CD và thông tin nhạy cảm. Với mỗi kết nối, ghi caller/workload, callee, dữ liệu truyền và hậu quả nếu peer bị giả hoặc nội dung bị quan sát/sửa.

### Bước 2. Vẽ DFD với TLS termination thực

Đánh dấu client process, sidecar, gateway, egress proxy, broker, DB và external services. Mỗi đường phải có **điểm bắt đầu/kết thúc TLS**, không chỉ một mũi tên “HTTPS” chung.

### Bước 3. Viết security objectives có thể kiểm chứng

Ví dụ “Enrollment chỉ nhận identity `grade-api-prod` cho operation được cấp”; “client không cert không gọi internal API”; “user tenant A không được đọc B dù mTLS hợp lệ”; “không plaintext fallback”.

### Bước 4. Chọn identity và trust domain

Xác định DNS SAN hay URI SAN/SPIFFE, trust anchors, issuing authority, mapping workload → certificate và cách tách môi trường. Không lấy IP/private subnet làm identity duy nhất.

### Bước 5. Thiết kế certificate lifecycle và bảo vệ key

Cấp phát có attestation, lifetime phù hợp, rotation tự động, private-key permissions, trust bundle rollout và runbook xử lý nghi lộ/CA compromise.

### Bước 6. Cấu hình xác minh hai chiều

Client kiểm chain và expected server identity; server yêu cầu/verify client certificate và xác định verified peer identity. Tắt các đường skip verification hoặc unsupported TLS modes trái baseline.

### Bước 7. Đặt service authorization và business authorization

Chỉ cho đúng caller identity gọi operation cần; vẫn kiểm user/job, tenant, resource, approval, state và quyền thực thi của callee. mTLS không thay PEP/PDP hoặc DB/KMS grants.

### Bước 8. Chống bypass qua ingress, internal và proxy

Kiểm sidecar injection, direct ports, health/admin routes, plaintext listener, service discovery, egress gateway, certificate forwarding headers và lỗi trust trên local hops.

### Bước 9. Thiết kế failure, retry và availability

Định nghĩa handshake failure, expired certificate, CA outage, trust rotation, policy outage, connection pool, rate limit và khi nào service phải tạm dừng. Không biến lỗi thành plaintext/ALLOW.

### Bước 10. Kiểm thử tiêu cực và theo đường thực

Test unknown CA, expired/wrong identity, spoofed headers, bypass, cross-tenant, workload thiếu quyền, rotation, revocation, duplicate events và KMS/DB side effects. Test cả giai đoạn deploy/canary/rollback.

### Bước 11. Quan sát và audit có kiểm soát

Đo protected-hop coverage, handshake errors, cert expiry, policy denials, plaintext traffic, trust bundle changes và latency. Log identity/correlation phù hợp mà không ghi key/secret.

### Bước 12. Review định kỳ khi kiến trúc thay đổi

Khi thêm worker, namespace, CA, proxy, third-party partner hoặc DB connection, cập nhật DFD, policy, cert issuance và test. Một service mới có client cert **không tự được quyền vào mọi service cũ**.

## 24. Bài tập thực hành: mTLS cho nền tảng cấp chứng chỉ

Một hệ thống học tập triển khai các thành phần:

- `Student Portal` truy cập `API Gateway` qua HTTPS.
- `Course API` và `Completion Service` gọi nội bộ.
- `Certificate Issuer` có quyền sử dụng KMS key ký chứng chỉ.
- `Notification Worker` chỉ cần gửi thông báo.
- `Certificate DB`, broker, service mesh và CA/workload identity controller.

Kiến trúc hiện tại:

1. Certificate Issuer chấp nhận mọi client cert từ root CA của cluster; không lọc service identity.
2. `Notification Worker` và `Certificate Issuer` dùng chung một cert/identity.
3. Một đường direct-origin chấp nhận HTTP plaintext vào `/internal/issue`.
4. Gateway gắn `X-User-Role`, nhưng backend cũng nhận header đó từ caller trực tiếp.
5. `/internal/issue` ký mọi `payload` bằng `key_id` do caller gửi.
6. Client của Course API đặt TLS `verify=false` khi gặp SAN mismatch.
7. Certificate có hạn dài, không theo dõi expiry hoặc rotation.
8. Workload dev có cert cùng CA và policy production chấp nhận không phân biệt.
9. Khi CA hết hạn/không hoạt động, operator bật permissive mode vĩnh viễn.
10. Log lỗi TLS ghi nguyên file private key; replay queue cho phép ký lại job cũ.

### 24.1. Yêu cầu

1. Vẽ DFD với **ít nhất bốn trust boundaries** và đánh dấu hop TLS/mTLS thật, bao gồm proxy termination.
2. Chỉ ra **tối thiểu tám lỗi**: phân biệt lỗi transport, identity issuance, authorization, quyền callee, secret lifecycle và replay.
3. Viết ba security objectives: peer identity, quyền cấp chứng chỉ, và thất bại an toàn.
4. Đề xuất SAN/identity của ba workloads, trust roots và quy tắc service authorization; nêu cách xử lý dev/prod.
5. Thiết kế **public issuance request → approved job → Issuer → KMS**, không truyền raw signing capability cho service khác.
6. Đưa ra kế hoạch cấp certificate, rotation, response khi nghi lộ cert/CA, và cách xử lý các kết nối đang tồn tại.
7. Viết bốn negative tests, hai failure/lifecycle tests, một replay test và một positive test; kiểm tra KMS Sign/DB/event/output.
8. Chọn bốn metrics về mTLS assurance và hai metrics vận hành.

### 24.2. Gợi ý giải pháp

| Lỗi | Phân tích | Hướng sửa |
| --- | --- | --- |
| Accept mọi client cert | Chain hợp lệ không tương đương identity được phép | Strict mTLS + allowlist identity/action theo service. |
| Shared Issuer/Notification identity | Quyền sign lan sang worker không cần | Tách credentials và KMS grants; Notification không ký. |
| Direct HTTP vào Issuer | Bypass mesh TLS và identity context | Chặn listener/route hoặc enforcement tương đương. |
| Tin `X-User-Role` tự khai | Proxy context có thể bị spoof | Backend chỉ tin identity verified từ nguồn/đường kiểm soát. |
| Arbitrary `key_id/payload` | Issuer thành signing oracle | Narrow API nhận job được duyệt, server chọn key/payload. |
| `verify=false` | Client không xác minh server | Cấp cert đúng SAN và bật verification. |
| Hạn cert dài, không rotate | Key lộ ảnh hưởng dài; outage khi hết hạn | Shorter-lived credentials nếu vận hành được + automated rotation. |
| Dev/prod CA/trust chung | Workload dev được production tin quá rộng | Trust/identity policy tách theo môi trường và operation. |
| Permissive forever | Plaintext bypass mTLS objective | Migration có giới hạn, strict + telemetry. |
| Log key, replay job | Lộ secret và ký trùng | Không log private key, bảo vệ retry/job authority/idempotency. |

**Ví dụ identity:** `spiffe://learning.example/ns/prod/sa/course-api`, `spiffe://learning.example/ns/prod/sa/certificate-issuer`, `spiffe://learning.example/ns/prod/sa/notification-worker`. Các identity này phải được **cấp theo workload attestation** và xác minh trên TLS context, không phải chỉ truyền string trong header.

**Bộ test tối thiểu:** client không cert; cert từ CA lạ; client cert hợp lệ nhưng identity Notification gọi Issuer; user tenant A yêu cầu chứng chỉ B; rotation khi cert cũ gần hết hạn; CA/IdP lỗi không fallback; queue replay job cũ; một job hợp lệ được ký đúng key một lần theo semantics. Kết quả phải kiểm tra **KMS Sign events, job/DB state, output, audit và đường network thực**, không chỉ HTTP response.

**Chỉ số:** tỉ lệ protected hop dùng mTLS thực, number of plaintext bypass paths, peer-policy denials, expiry/rotation health; thêm p95 handshake latency và certificate issuance failure rate. Cần xác định scope đo để không bỏ các cổng admin và hop không qua mesh.

## 25. Checklist review “Mutual TLS trong service communication”

- [ ] Đã xác định tài sản, threat model và mọi hop bảo vệ trong public/internal/service-to-service/DB/broker/partner flows.
- [ ] DFD cho thấy rõ TLS endpoints, gateway/sidecar termination, origination và local hops.
- [ ] Có mục tiêu mTLS cụ thể cho từng hop; không mặc định “cluster mTLS” nghĩa mọi đường được bảo vệ.
- [ ] Client xác minh server certificate chain và đúng expected DNS/URI SAN identity.
- [ ] Server thực sự yêu cầu và xác minh client certificate ở endpoint cần mTLS; không dùng optional client cert rồi cho anonymous quyền cao.
- [ ] Certificate purpose/EKU, thời hạn, trust chain và trust domain được kiểm theo policy.
- [ ] Identity issuance/attestation chỉ cấp chứng chỉ cho đúng workload, namespace/môi trường và nhiệm vụ.
- [ ] Không chia certificate/private key giữa các workloads có đặc quyền khác nhau; dev/prod trust policy được giới hạn.
- [ ] CA/trust bundle có owner, audit, bảo vệ signing keys, quy trình rollover và xử lý compromise.
- [ ] Private keys không nằm trong source, container image, build log, error trace hoặc tài nguyên có quyền đọc quá rộng.
- [ ] Certificate lifetime, rotation/reload, connection reuse, expiry và revocation semantics được định nghĩa/test.
- [ ] Chính sách xử lý leaf/key lộ và CA/root lộ bao gồm kết nối cũ, trust-bundle updates và incident response.
- [ ] Peer identity ở app đến từ TLS context/proxy trust, không từ header `X-Verified-*` tự khai.
- [ ] Direct-origin, plaintext port, health/admin routes và mesh-bypass paths được kiểm tra.
- [ ] Những hop dùng permissive/plaintext có lý do, thời hạn, owner và không ảnh hưởng protected endpoints.
- [ ] Workload identity chỉ là authentication; mọi service action/resource/tenant/approval vẫn có authorization thích hợp.
- [ ] KMS/DB/broker IAM/grants theo service task, không cho caller dùng quyền kỹ thuật của callee tùy ý.
- [ ] User identity/delegation và workload identity được phân biệt ở kết nối dùng chung nhiều user requests.
- [ ] TLS không bị xem là biện pháp chống SQL injection, BOLA, malicious payload hoặc data leaks at rest.
- [ ] Queue/replay/DLQ/outbox có quyền/retention và job authority riêng; mTLS đến broker không tự chứng minh quyền của message.
- [ ] TLS baseline, protocol/crypto configuration và 0-RTT/replay risk được đánh giá theo stack thực.
- [ ] Unknown CA, wrong SAN/EKU, expired cert, missing cert và policy timeout không dẫn tới `verify=false`/plaintext/ALLOW fallback.
- [ ] Có positive/negative/failure/rotation/revocation tests và kiểm tra side effect trên DB/KMS/queue/output.
- [ ] Runtime telemetry xác nhận mTLS thực ở các hop nhạy cảm, không chỉ dựa vào khai báo IaC/service mesh.
- [ ] Audit/correlation lưu identity, action và outcome cần thiết nhưng không chứa private key/token/PII dư thừa.
- [ ] Đã đo latency, renewal availability, trust drift và rủi ro shared CA/control plane; ghi nhận trade-off có owner.
- [ ] Khi thêm service, namespace, CA hoặc egress partner, policy identity/permission và regression tests được review lại.

**Kết luận:** **Mutual TLS trong service communication** là một cơ chế quan trọng để bảo vệ kênh và xác thực **cả hai đầu của kết nối**. Giá trị của nó phụ thuộc vào certificate identity chính xác, PKI đáng tin, private-key lifecycle, xác minh peer ở cả hai chiều và enforcement trên **mọi hop thực sự cần bảo vệ**. mTLS không tự phân quyền nghiệp vụ; ứng dụng vẫn phải kiểm caller/action/resource, giới hạn quyền DB/KMS của callee, ngăn bypass và xử lý lỗi theo hướng bảo vệ. Một kiến trúc an toàn không chỉ “bật mTLS”, mà còn có thể **chứng minh ai kết nối với ai, bằng danh tính nào, được phép làm gì và chuyện gì xảy ra khi certificate hoặc policy thất bại**.
