# Certificate endpoint

## Mục tiêu bài học

Sau bài này, bạn có thể nhận diện các endpoint liên quan đến chứng thư số trong bề mặt tấn công mạng, phân biệt endpoint phục vụ TLS với endpoint của CA, RA, ACME, OCSP và CRL, đồng thời đánh giá cách chứng thư được cấp, phân phối, xác minh, gia hạn và thu hồi. Bạn cũng sẽ biết cách kiểm kê trust chain, kiểm soát private key, bảo vệ API cấp phát chứng thư, cấu hình mTLS, theo dõi lỗi vòng đời và kiểm thử trong phạm vi được phê duyệt.

## 1. Certificate endpoint là gì?

**Certificate endpoint** là một điểm giao tiếp mạng hoặc dịch vụ mà tại đó chứng thư số được trình bày, yêu cầu, cấp phát, phân phối, kiểm tra trạng thái hoặc quản lý. Endpoint có thể là listener HTTPS của ứng dụng, cổng mTLS giữa các dịch vụ, API của Certificate Authority (CA), dịch vụ đăng ký chứng thư hoặc điểm cung cấp thông tin thu hồi.

Chứng thư số thường được dùng để xác minh danh tính của máy chủ, client, người dùng hoặc workload và thiết lập kết nối được bảo vệ bằng TLS. Tuy nhiên, bảo mật không chỉ phụ thuộc vào file chứng thư. Endpoint và các hệ thống xung quanh quyết định ai có thể yêu cầu chứng thư, CA nào được tin cậy, private key được bảo vệ ra sao, chứng thư được triển khai ở đâu và cách các bên phát hiện chứng thư đã hết hạn hoặc bị thu hồi.

Các endpoint thường gặp:

- **TLS service endpoint:** listener HTTPS hoặc TLS trình bày server certificate trong handshake.
- **mTLS endpoint:** dịch vụ yêu cầu client certificate để xác minh danh tính kết nối.
- **CA/RA endpoint:** giao diện hoặc API tiếp nhận CSR, xác minh yêu cầu và cấp chứng thư.
- **ACME endpoint:** API tự động hóa cấp và gia hạn chứng thư, thường dùng cho web server và workload.
- **Enrollment endpoint:** giao thức đăng ký như EST hoặc SCEP cho thiết bị và hệ thống doanh nghiệp.
- **OCSP responder:** endpoint trả trạng thái chứng thư theo Online Certificate Status Protocol.
- **CRL distribution point:** URL cung cấp Certificate Revocation List.
- **AIA endpoint:** nơi phân phối thông tin CA issuer hoặc dịch vụ OCSP được tham chiếu trong chứng thư.
- **Certificate management endpoint:** API hoặc giao diện quản trị vòng đời, policy, trust store và key reference.
- **Certificate transparency/log integration:** dịch vụ và quy trình theo dõi chứng thư được công khai ghi nhận.

Một hệ thống có thể có nhiều endpoint và nhiều CA cho các môi trường khác nhau. Cần xác định endpoint nào phục vụ Internet, endpoint nào chỉ dùng nội bộ, endpoint nào có quyền cấp chứng thư và endpoint nào chỉ cung cấp dữ liệu công khai.

## 2. Chứng thư, khóa và trust chain

Chứng thư X.509 liên kết một public key với danh tính và các thuộc tính được CA xác nhận. Chứng thư thường có subject, Subject Alternative Name (SAN), issuer, thời hạn, key usage, extended key usage (EKU), thuật toán chữ ký và các extension khác.

Trong TLS, client xác minh chứng thư server theo hostname, thời hạn, chuỗi tin cậy và các chính sách liên quan. Server dùng private key tương ứng để chứng minh quyền kiểm soát khóa trong handshake. Private key không được gửi qua mạng và cần được bảo vệ nghiêm ngặt.

```mermaid
flowchart TD
    R[Root CA trust anchor] --> I[Intermediate CA]
    I --> L[Leaf certificate]
    L --> S[TLS service endpoint]
    C[Client trust store] --> R
    C --> V[Verify chain, hostname, validity and policy]
    S --> V
```

Các thành phần cần phân biệt:

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Root CA | Trust anchor được client tin cậy | Ai quản lý và phân phối trust anchor? |
| Intermediate CA | CA trung gian ký chứng thư đầu cuối hoặc CA cấp thấp hơn | Quyền cấp phát và private key được giới hạn thế nào? |
| Leaf/server certificate | Chứng thư của hostname hoặc dịch vụ | SAN, EKU, thời hạn và key usage có đúng không? |
| Client certificate | Chứng thư xác minh client hoặc workload | Danh tính được ánh xạ sang principal nào? |
| Private key | Chứng minh quyền kiểm soát public key | Được tạo, lưu, dùng và xoay vòng ở đâu? |
| Trust store | Danh sách CA được chấp nhận | Có CA thừa, cũ hoặc không còn đáng tin không? |
| Revocation data | Thông tin chứng thư bị thu hồi | OCSP/CRL được cập nhật và kiểm tra ra sao? |

Chứng thư hợp lệ về chữ ký không tự chứng minh request được phép. TLS xác minh danh tính ở một lớp; ứng dụng vẫn cần authorization cho API, tài nguyên và hành động cụ thể.

## 3. Phân loại certificate endpoint trong network inventory

Không nên chỉ kiểm kê domain và cổng HTTPS. Hãy ghi nhận vai trò PKI, giao thức, hướng kết nối, trust boundary và quyền mà endpoint cung cấp.

| Nhóm endpoint | Ví dụ | Tác động nếu bị cấu hình sai hoặc xâm nhập |
|---|---|---|
| Public TLS listener | Website, API gateway, load balancer | Giả mạo máy chủ, gián đoạn kết nối hoặc lộ thông tin cấu hình |
| Internal TLS/mTLS listener | Service mesh, database proxy, internal API | Giả mạo workload hoặc truy cập ngang trong mạng nội bộ |
| CA/RA service | CA API, registration authority | Cấp chứng thư trái phép hoặc thay đổi trust policy |
| ACME directory/order/challenge | ACME CA integration | Cấp nhầm chứng thư nếu domain validation hoặc account bị chiếm |
| EST/SCEP enrollment | Thiết bị mạng, endpoint management | Cấp client certificate cho thiết bị không được phép |
| OCSP responder | Certificate status service | Sai lệch hoặc gián đoạn kiểm tra trạng thái thu hồi |
| CRL/AIA distribution | HTTP distribution point | Dùng dữ liệu cũ, không tải được chain hoặc lộ metadata |
| Management console/API | PKI admin, certificate inventory | Chiếm quyền quản trị CA, key hoặc trust store |
| Certificate transparency monitor | CT log integration | Bỏ sót chứng thư bất thường nếu giám sát không đầy đủ |

Một endpoint có thể thuộc nhiều nhóm. Ví dụ API gateway vừa là TLS service endpoint, vừa xác minh client certificate từ upstream và lấy thông tin thu hồi từ một dịch vụ PKI.

## 4. Khám phá endpoint và chứng thư có kiểm soát

### 4.1. Nguồn khám phá

Có thể xây dựng danh sách từ nhiều nguồn:

- DNS zone, domain inventory và danh sách hostname được phê duyệt.
- Load balancer, CDN, ingress controller, reverse proxy và API gateway.
- Kubernetes Ingress/Gateway, service mesh và service discovery.
- Cấu hình web server, TLS listener, trust store và certificate mount.
- PKI inventory, CA/RA portal, ACME account và enrollment service.
- Certificate Transparency (CT) logs đối với domain công khai.
- Trường AIA, OCSP và CRL distribution point trong chứng thư đã thu thập hợp lệ.
- CMDB, cloud resource inventory, IaC và deployment manifest.
- Access log, TLS handshake telemetry và certificate expiry monitoring.

CT logs có thể giúp phát hiện chứng thư công khai mới được cấp cho domain của tổ chức, kể cả khi hostname chưa xuất hiện trong inventory. Tuy nhiên, CT không phản ánh đầy đủ chứng thư nội bộ hoặc mọi loại PKI; cần kết hợp nguồn nội bộ.

### 4.2. Giới hạn scope

Xác định domain, IP range, môi trường, CA, tenant và endpoint nằm trong phạm vi. Không chủ động gửi CSR, tạo ACME order, yêu cầu enrollment hoặc thử thay đổi cấu hình trên CA của bên thứ ba nếu chưa có ủy quyền riêng.

Với endpoint OCSP/CRL/AIA được tham chiếu trong chứng thư, có thể ghi nhận URI và kiểm tra tính sẵn sàng theo phạm vi đã được duyệt. Việc phát hiện URI công khai không đồng nghĩa được phép thử tải, fuzz hoặc gây gián đoạn dịch vụ.

### 4.3. Dữ liệu cần thu thập

Với mỗi endpoint, ghi hostname, IP/port, protocol, loại endpoint, owner, môi trường, exposure, CA/issuer, chứng thư được trình bày, SAN, validity, EKU, key usage, thuật toán, chain, trust store, revocation source và thời điểm kiểm tra. Không thu thập hoặc lưu private key.

## 5. Kiểm tra server certificate tại TLS endpoint

Một TLS endpoint cần trình bày chứng thư phù hợp với hostname và mục đích sử dụng. Các kiểm tra quan trọng gồm:

- **Hostname/SAN:** SAN phải bao phủ hostname client truy cập; không dựa vào Common Name cũ nếu SAN là cơ chế xác minh hiện hành.
- **Validity:** chứng thư chưa hết hạn và không nằm ngoài thời gian hiệu lực.
- **Chain:** server cung cấp intermediate cần thiết; client có trust anchor phù hợp.
- **Key usage/EKU:** chứng thư có mục đích sử dụng phù hợp, ví dụ `serverAuth` cho TLS server.
- **Signature algorithm:** thuật toán chữ ký và tham số khóa đáp ứng baseline hiện hành.
- **Private key match:** private key ở endpoint tương ứng với public key trong chứng thư.
- **Key protection:** private key được giới hạn quyền, bảo vệ trong secret store/HSM/KMS hoặc cơ chế phù hợp.
- **Protocol/cipher:** TLS version và cipher suite tuân theo baseline của tổ chức.
- **Renewal:** chứng thư được gia hạn trước khi hết hạn và triển khai nhất quán trên mọi node.

Wildcard certificate có thể giảm công sức vận hành nhưng mở rộng phạm vi nếu private key bị lộ. Chỉ dùng wildcard khi có nhu cầu rõ ràng, giới hạn phạm vi domain, tách môi trường và bảo vệ key tương ứng. Không dùng chung một private key cho nhiều hệ thống không cùng mức tin cậy chỉ vì thuận tiện.

### 5.1. Chain incomplete và chain không đúng

Một server có thể gửi leaf certificate nhưng thiếu intermediate; một số client vẫn tìm được chain nhờ cache hoặc AIA fetching, trong khi client khác thất bại. Cần kiểm tra chain từ góc nhìn client mục tiêu và bảo đảm cấu hình server cung cấp đúng intermediate.

Không nên gửi root CA trong server chain nếu client đã có trust anchor và policy không yêu cầu. Root certificate không thay thế việc cài trust anchor đúng cách ở client.

### 5.2. Thuật toán và kích thước khóa

Baseline cần được cập nhật theo khuyến nghị hiện hành của tổ chức và nền tảng. Tránh thuật toán lỗi thời hoặc cấu hình yếu; xác định rõ chính sách RSA/ECDSA, kích thước khóa, hash và thời hạn. Không tự đặt một giá trị duy nhất cho mọi loại chứng thư: server TLS, client certificate, code signing và CA key có yêu cầu khác nhau.

## 6. CA, RA và enrollment endpoint

CA ký chứng thư theo policy; RA có thể tiếp nhận và xác minh yêu cầu trước khi CA cấp phát. Endpoint enrollment cho phép thiết bị, user hoặc workload đăng ký chứng thư.

Các điểm cần bảo vệ:

- Chỉ principal được phép mới có thể gửi yêu cầu enrollment hoặc CSR.
- Identity proofing và device/workload registration phải phù hợp với loại chứng thư.
- CA policy giới hạn SAN, EKU, key usage, validity, subject và loại template được cấp.
- Người yêu cầu không thể tự chọn CA, template hoặc thuộc tính có quyền cao hơn policy.
- Private key của CA được bảo vệ và thao tác ký được kiểm soát/audit.
- Enrollment token, bootstrap secret và credential được giới hạn thời gian và quyền.
- Admin endpoint được tách mạng, yêu cầu MFA và phân quyền theo nhiệm vụ.
- Các thao tác cấp, từ chối, gia hạn, thu hồi và thay đổi policy có audit trail.

Không để endpoint CA/RA có quyền ký chứng thư truy cập công khai chỉ vì dịch vụ cần nhận request từ nhiều thiết bị. Tách giao diện người dùng, API enrollment và control plane quản trị theo ranh giới mạng và danh tính.

### 6.1. CSR và subject/SAN policy

Certificate Signing Request (CSR) chứa public key và thông tin yêu cầu. CSR không chứng minh người gửi sở hữu domain, thiết bị hoặc danh tính được khai báo. CA/RA phải xác minh quyền yêu cầu các thuộc tính subject/SAN trước khi ký.

Không tin SAN hoặc subject do client tự gửi. Áp dụng allowlist domain, namespace, device identity hoặc workload identity theo requester và enrollment policy. Chặn yêu cầu cấp chứng thư có EKU hoặc key usage ngoài mục đích được phê duyệt.

## 7. ACME endpoint và domain validation

ACME tự động hóa quy trình cấp và gia hạn chứng thư. ACME client trao đổi với ACME server qua các endpoint như directory, newNonce, newAccount, newOrder, authorization, challenge và finalize. Tên và hành vi cụ thể phụ thuộc phiên bản và triển khai giao thức.

Các challenge thường gặp:

- **HTTP-01:** client chứng minh quyền kiểm soát domain bằng cách phục vụ token tại đường dẫn được CA yêu cầu qua HTTP.
- **DNS-01:** client tạo TXT record dưới domain để chứng minh quyền kiểm soát DNS.
- **TLS-ALPN-01:** client phục vụ một chứng thư/challenge đặc biệt qua TLS ALPN trên cổng được quy định.

Rủi ro và kiểm soát:

- ACME account key bị lộ có thể cho phép quản lý order hoặc chứng thư thuộc account.
- DNS API token có quyền quá rộng có thể cho phép sửa nhiều zone hoặc record.
- HTTP-01 challenge path có thể bị reverse proxy, cache hoặc routing sai.
- Automation có thể cấp chứng thư cho hostname ngoài scope nếu account/credential quá rộng.
- Wildcard issuance thường cần DNS-01; token DNS cần quyền tối thiểu và tách zone.
- Renewal job lỗi hoặc không chạy có thể dẫn đến chứng thư hết hạn.
- Challenge response và account key không được ghi vào log hoặc artifact công khai.

Giới hạn ACME account theo domain/zone cần thiết, dùng DNS credential riêng và quyền tối thiểu, tách staging khỏi production, theo dõi issuance bất thường và xác minh renewal sau triển khai. Không chia sẻ một ACME account key rộng giữa nhiều nhóm nếu có thể tách quyền theo service/domain.

## 8. OCSP, CRL và AIA endpoint

Chứng thư có thể chứa URI để client tìm thông tin issuer hoặc trạng thái thu hồi.

### 8.1. OCSP responder

OCSP cho phép client hỏi trạng thái của một chứng thư, thường là good, revoked hoặc unknown. Responder cần trả kết quả được xác thực theo chuẩn và được client kiểm tra đúng cách.

Các rủi ro:

- Responder không khả dụng hoặc phản hồi chậm làm ảnh hưởng TLS handshake.
- Response cũ hoặc sai chữ ký bị chấp nhận do client kiểm tra không đầy đủ.
- Client dùng soft-fail trong khi threat model yêu cầu kiểm tra nghiêm ngặt.
- OCSP endpoint bị lạm dụng làm lộ thông tin truy vấn chứng thư hoặc gây tải.
- OCSP stapling được cấu hình sai hoặc staple hết hạn.

OCSP stapling cho phép server gửi kèm response OCSP đã được ký trong TLS handshake, giúp giảm nhu cầu client tự truy vấn responder. Server cần cập nhật staple trước khi hết hạn và xử lý lỗi refresh theo policy. Client vẫn phải xác minh chữ ký và thời hạn response.

### 8.2. CRL distribution point

CRL là danh sách chứng thư đã bị CA thu hồi, được phân phối qua một hoặc nhiều URI. Client tải CRL, xác minh chữ ký, thời gian hiệu lực và kiểm tra serial number của chứng thư.

CRL lớn hoặc cập nhật chậm có thể gây tải và tạo khoảng thời gian mà trạng thái thu hồi chưa được phản ánh. Delta CRL hoặc phân vùng CRL có thể hỗ trợ hệ thống lớn, nhưng cần bảo đảm client và CA cùng hiểu đúng cơ chế.

### 8.3. AIA

Authority Information Access có thể chứa URI để lấy intermediate issuer hoặc thông tin OCSP. Nếu client cần tải intermediate động, endpoint AIA có thể ảnh hưởng đến khả năng dựng chain. Không dựa vào AIA để bù cho việc server không gửi chain cần thiết.

### 8.4. Fail-open và fail-closed

Khi không thể kiểm tra revocation, một số client có thể tiếp tục kết nối (soft-fail); một số policy có thể từ chối (hard-fail). Không có một lựa chọn phù hợp cho mọi tình huống. Cần phân loại dịch vụ, mức nhạy cảm, khả năng sẵn sàng của responder và nguy cơ chấp nhận chứng thư đã bị thu hồi.

Đối với kết nối nội bộ nhạy cảm hoặc xác thực client certificate có quyền cao, cần đánh giá kỹ hành vi khi revocation source không khả dụng. Không nên để lỗi OCSP/CRL âm thầm làm giảm mức bảo vệ mà không có cảnh báo.

## 9. mTLS endpoint và client certificate

Mutual TLS yêu cầu cả client và server xác minh chứng thư của phía còn lại. mTLS thường được dùng giữa service, workload, API partner, thiết bị quản trị hoặc hệ thống doanh nghiệp.

Một endpoint mTLS cần:

- Yêu cầu client certificate đúng nơi cần thiết.
- Tin đúng CA hoặc trust bundle, không tin toàn bộ CA không liên quan.
- Kiểm tra chain, thời hạn, EKU, key usage và trạng thái thu hồi theo policy.
- Ánh xạ SAN/subject hoặc định danh SPIFFE tương ứng sang principal nội bộ.
- Áp dụng authorization cho API/resource sau khi xác minh TLS identity.
- Xoay vòng client certificate và trust bundle mà không tạo khoảng trống bảo vệ.
- Ghi nhận principal và certificate reference trong audit, không ghi private key.

Việc client trình bày một chứng thư được ký bởi CA tin cậy không có nghĩa client được phép gọi mọi API. Server cần ánh xạ danh tính chứng thư sang service identity hoặc user identity cụ thể và kiểm tra quyền ở tầng ứng dụng.

### 9.1. Trust store quá rộng

Nếu mTLS endpoint tin một root CA dùng chung cho nhiều mục đích, một chứng thư hợp lệ được cấp cho hệ thống khác có thể bị chấp nhận ngoài dự kiến nếu mapping identity quá lỏng. Tách CA hoặc trust bundle theo môi trường, workload class và use case khi phù hợp. Áp dụng EKU và SAN policy; không chỉ kiểm tra “chain có trusted” rồi cấp quyền rộng.

### 9.2. Service mesh và certificate rotation

Service mesh có thể tự cấp và xoay vòng workload certificate. Cần xác định control plane, identity namespace, trust domain, thời hạn chứng thư, nơi giữ private key và cách proxy nhận trust bundle mới.

Kiểm tra hành vi khi control plane không khả dụng, certificate hết hạn, workload được thay thế hoặc trust bundle thay đổi. Rotation cần tránh cả hai tình huống: key cũ được chấp nhận quá lâu và certificate mới chưa được tin cậy ở mọi proxy.

## 10. Bảo vệ private key và trust material

Private key là tài sản nhạy cảm nhất trong quy trình chứng thư. Nếu key bị lộ, attacker có thể giả mạo endpoint hoặc client cho đến khi chứng thư bị thu hồi và các bên áp dụng trạng thái mới.

Nguyên tắc:

- Tạo private key trong môi trường kiểm soát; ưu tiên HSM, KMS hoặc secure enclave khi phù hợp.
- Không gửi private key trong CSR hoặc qua kênh enrollment.
- Không commit key vào repository, container image, artifact, ticket hoặc log.
- Giới hạn quyền truy cập và thao tác sử dụng key theo service identity.
- Tách CA signing key khỏi server key và client key.
- Hạn chế export key; ghi audit cho thao tác ký hoặc giải mã.
- Có quy trình backup, recovery và key rotation được phê duyệt.
- Thu hồi chứng thư và xử lý incident khi có nghi ngờ key compromise.
- Quản lý trust store, root/intermediate bundle và thay đổi CA như một thay đổi bảo mật trọng yếu.

Mã hóa file private key bằng password không tự giải quyết việc bảo vệ nếu password được lưu cạnh file hoặc tiến trình có thể đọc cả hai. Cần bảo vệ toàn bộ đường phân phối và quyền truy cập.

## 11. Certificate lifecycle management

Vòng đời chứng thư gồm yêu cầu, xác minh, cấp phát, triển khai, giám sát, gia hạn, thu hồi và kết thúc sử dụng.

```mermaid
flowchart TD
    A[Inventory và yêu cầu] --> B[CSR / enrollment]
    B --> C[Identity và domain validation]
    C --> D[CA policy check]
    D --> E[Issue certificate]
    E --> F[Deploy certificate và key reference]
    F --> G[Monitor validity / chain / endpoint]
    G --> H{Renewal window?}
    H -->|Chưa| G
    H -->|Rồi| I[Renew và deploy phiên bản mới]
    I --> G
    G --> J{Compromise hoặc không còn dùng?}
    J -->|Có| K[Revoke và cập nhật trust/revocation]
    J -->|Không| G
```

### 11.1. Gia hạn tự động

Gia hạn tự động giảm nguy cơ hết hạn nhưng không bảo đảm triển khai thành công. Cần theo dõi toàn bộ chuỗi: order, challenge, issuance, lưu key/cert, deploy, reload service và xác minh handshake trên mọi node.

Không đánh dấu renewal thành công chỉ vì CA đã cấp chứng thư. Endpoint có thể vẫn trình bày chứng thư cũ do load balancer, CDN, proxy hoặc pod chưa reload. Kiểm tra chứng thư thực tế từ góc nhìn client sau mỗi lần triển khai.

### 11.2. Thu hồi

Thu hồi cần được thực hiện khi private key bị lộ, domain/thiết bị không còn thuộc quyền kiểm soát, chứng thư cấp sai hoặc dịch vụ kết thúc. Sau khi gửi yêu cầu revoke, cần xác minh OCSP/CRL và các validator áp dụng trạng thái mới. Chỉ ghi trạng thái trong CMDB mà không cập nhật CA hoặc client validation không đủ.

### 11.3. Thay đổi CA hoặc trust anchor

Thay root/intermediate CA ảnh hưởng đến mọi client và service phụ thuộc. Cần kế hoạch phân phối trust bundle, giai đoạn overlap, kiểm tra chain, thời điểm ngừng CA cũ và phương án rollback. Không xóa trust anchor cũ trước khi xác nhận mọi client hợp lệ đã chuyển đổi; đồng thời không giữ CA cũ vô thời hạn nếu nó không còn được tin cậy.

## 12. Bảo vệ certificate management endpoint

Giao diện quản trị chứng thư có thể cho phép tạo CA, thay đổi template, phê duyệt CSR, tải certificate bundle hoặc thao tác với key. Đây là control plane có tác động lớn.

Kiểm soát cần có:

- Đặt management endpoint trong mạng quản trị hoặc private access path phù hợp.
- Yêu cầu MFA và danh tính mạnh; dùng role tách biệt cho request, approve, issue và revoke.
- Áp dụng least privilege cho service account và automation.
- Phân tách nhiệm vụ (separation of duties) cho CA signing và thay đổi trust policy.
- Audit đầy đủ người yêu cầu, người phê duyệt, template, SAN, EKU, serial và kết quả.
- Hạn chế export private key và certificate bundle chứa dữ liệu nội bộ.
- Bảo vệ API bằng TLS/mTLS, rate limit và schema validation.
- Có break-glass procedure, giám sát và review sau sử dụng.
- Không dùng chung credential quản trị giữa các môi trường.

## 13. Các lỗi cấu hình và kịch bản rủi ro thường gặp

| Vấn đề | Hậu quả có thể có | Hướng giảm thiểu |
|---|---|---|
| Certificate hết hạn | Client từ chối kết nối hoặc gián đoạn dịch vụ | Expiry monitoring, renewal alert và kiểm tra deploy |
| SAN không khớp hostname | Client không xác minh đúng server | Cấp lại cert đúng SAN và kiểm tra endpoint thực tế |
| Intermediate thiếu | Một số client không dựng được trust chain | Cấu hình full chain phù hợp và kiểm tra nhiều client |
| Private key lộ | Giả mạo endpoint/client | Revoke, rotate key và điều tra phạm vi sử dụng |
| CA/RA API phơi Internet không cần thiết | Cấp chứng thư trái phép hoặc thay policy | Network segmentation, MFA, authorization và audit |
| ACME DNS token quá rộng | Chiếm quyền DNS hoặc cấp cert ngoài scope | Token riêng theo zone, least privilege và rotation |
| Trust store quá rộng | Chấp nhận danh tính ngoài dự kiến | Tách trust domain, CA và identity mapping |
| OCSP/CRL stale hoặc fail-open ngoài policy | Chấp nhận cert đã thu hồi | Giám sát freshness và xác định fail policy |
| mTLS chỉ kiểm tra CA | Client được tin nhưng không được phân quyền đúng | Ánh xạ principal và authorization theo workload |
| Renewal chỉ cập nhật một node | Chứng thư không nhất quán, có node hết hạn | Kiểm tra toàn bộ load balancer/pod/region |
| Root/intermediate cũ còn được tin | Duy trì trust không cần thiết | Trust store review và kế hoạch decommission |
| Certificate transparency alert bị bỏ sót | Không phát hiện cert công khai bất thường | CT monitoring, owner và quy trình triage |

## 14. Kiểm thử certificate endpoint có kiểm soát

Kiểm thử cần có scope rõ ràng: hostname, IP/port, môi trường, loại chứng thư, CA, endpoint quản trị, client thử nghiệm và giới hạn request. Không gửi CSR hoặc yêu cầu cấp chứng thư trên CA không thuộc quyền kiểm soát; không thử revoke hoặc thay đổi trust policy trên production nếu chưa được phê duyệt.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê domain, listener, CA/RA, ACME, OCSP/CRL và endpoint enrollment nằm trong phạm vi.
2. **Thu thập chứng thư:** lấy server certificate và chain qua kết nối TLS được phép; không yêu cầu hoặc truy cập private key.
3. **Kiểm tra danh tính:** đối chiếu SAN, hostname, issuer, validity, EKU và key usage.
4. **Kiểm tra chain:** xác minh intermediate, trust anchor và kết quả từ client/runtime mục tiêu.
5. **Kiểm tra TLS:** xác minh protocol, cipher, SNI và cấu hình endpoint theo baseline.
6. **Kiểm tra revocation:** xác minh OCSP/CRL URI, chữ ký, freshness, stapling và hành vi khi responder không khả dụng theo test plan.
7. **Review enrollment:** kiểm tra authorization, CSR policy, SAN/EKU allowlist, token scope và audit bằng tài khoản thử nghiệm.
8. **Kiểm tra mTLS:** xác minh client không có cert hoặc cert không hợp lệ bị từ chối; cert hợp lệ vẫn phải qua authorization.
9. **Kiểm tra renewal/revocation:** dùng staging CA hoặc certificate test để xác minh toàn bộ quy trình, gồm triển khai và cập nhật validator.
10. **Kiểm tra key handling:** review quyền, secret store/HSM/KMS reference và log; không xuất hoặc sao chép private key.
11. **Ghi nhận và retest:** lưu metadata đã được phép, owner, bằng chứng và trạng thái khắc phục.

Ưu tiên kiểm tra thụ động, cấu hình, certificate metadata và staging PKI. Không fuzz endpoint CA/OCSP công khai, tạo lượng lớn order hoặc cố tình làm hết hạn/revoke chứng thư production để kiểm tra. Với lỗi có thể gây gián đoạn, dùng môi trường thử nghiệm và kế hoạch rollback đã được phê duyệt.

## 15. Ghi nhận phát hiện và ưu tiên xử lý

Một finding cần ghi endpoint, hostname, port, loại chứng thư, issuer, serial hoặc fingerprint phù hợp, SAN, validity, chain, trust context, môi trường và owner. Không đưa private key, enrollment token hoặc secret vào báo cáo.

Ưu tiên theo khả năng giả mạo danh tính, quyền mà chứng thư mở ra, mức phơi lộ endpoint, khả năng cấp phát trái phép, thời gian thu hồi và phạm vi hệ thống phụ thuộc.

Ví dụ:

- CA management API có thể cấp chứng thư với SAN tùy ý và phơi ra Internet: tác động rất cao.
- Server certificate sắp hết hạn trên một endpoint quan trọng: rủi ro gián đoạn cần xử lý trước hạn.
- Intermediate thiếu nhưng client mục tiêu vẫn có chain khác đáng tin: cần khắc phục tính tương thích và độ tin cậy.
- OCSP responder chậm nhưng client soft-fail: đánh giá theo policy và độ nhạy cảm, không mặc định là compromise.
- mTLS chấp nhận mọi cert từ một root dùng chung: cần kiểm tra identity mapping và quyền thực tế.

## 16. Ví dụ: PKI cho API nội bộ và website công khai

Một tổ chức vận hành website công khai, API gateway và nhiều service nội bộ. Website dùng chứng thư server từ CA công khai; API gateway dùng mTLS đến một số partner; service mesh cấp workload certificate từ private CA.

Nhóm bảo mật lập inventory gồm:

- Public HTTPS listener và chứng thư SAN/chain tương ứng.
- ACME account và DNS token dùng cho renewal.
- Private CA, enrollment API và trust bundle của service mesh.
- mTLS listener, client identity mapping và policy authorization.
- OCSP/CRL distribution endpoint và hành vi revocation của client.
- Management console/API và nhóm quản trị có quyền issue/revoke.

Review phát hiện một DNS token ACME có quyền sửa toàn bộ zone trong khi chỉ cần xác minh một số hostname. Nhóm đề xuất cấp token riêng theo zone hoặc record scope mà nhà cung cấp hỗ trợ, lưu trong secret manager, theo dõi sử dụng và xoay vòng. Họ cũng phát hiện một internal gateway tin CA bundle rộng hơn nhu cầu; nhóm thu hẹp trust bundle và bổ sung mapping SAN sang service principal.

Sau khi sửa, nhóm dùng staging CA và client thử nghiệm để xác minh issuance, renewal, chain, mTLS authorization và revoke propagation. Họ kiểm tra chứng thư đang được trình bày từ mọi gateway instance và xác nhận log không chứa private key hoặc token.

## 17. Theo dõi và quản lý thay đổi certificate endpoint

Certificate surface thay đổi khi thêm hostname, tạo service mới, đổi CA, thay trust store, cập nhật load balancer, thay DNS provider hoặc nâng service mesh. Cần đưa thay đổi vào quy trình quản lý tài sản và triển khai.

Nên theo dõi:

- Hostname hoặc TLS listener mới xuất hiện.
- Certificate mới có SAN, issuer, EKU hoặc validity ngoài baseline.
- Chứng thư sắp hết hạn hoặc renewal thất bại.
- Certificate Transparency log ghi nhận cert mới ngoài dự kiến.
- ACME account, DNS token hoặc enrollment credential được tạo/thay đổi.
- CA template, signing policy, trust bundle hoặc root/intermediate thay đổi.
- OCSP/CRL không cập nhật, response stale hoặc responder unavailable.
- Private key được truy cập hoặc export ngoài quy trình.
- mTLS handshake thất bại tăng hoặc principal mới xuất hiện.
- Certificate revoked nhưng endpoint vẫn trình bày cert cũ hoặc validator chưa cập nhật.

Chỉ số có thể gồm:

- Số endpoint có certificate inventory đầy đủ và owner.
- Số chứng thư hết hạn trong các mốc cảnh báo.
- Tỷ lệ renewal thành công đến bước deploy và xác minh endpoint.
- Số endpoint có chain, SAN hoặc EKU sai baseline.
- Số CA/enrollment endpoint chưa được giới hạn mạng hoặc MFA.
- Độ trễ từ lúc revoke đến khi các validator áp dụng trạng thái.
- Số ACME issuance bất thường và CT alert chưa xử lý.
- Số trust bundle cũ hoặc CA không còn owner.

Log cần ghi certificate reference, issuer, serial/fingerprint, endpoint, principal, thao tác và kết quả. Không log private key, password, token hoặc nội dung bí mật của HSM/KMS. Với OCSP/CRL, theo dõi freshness và lỗi truy vấn; với mTLS, ghi principal đã ánh xạ thay vì chỉ ghi “TLS thành công”.

## 18. Những hiểu lầm thường gặp

- **“Có HTTPS nghĩa là certificate surface đã an toàn.”** Cần kiểm tra chain, hostname, key, renewal, revocation và control plane cấp chứng thư.
- **“Chứng thư hợp lệ đồng nghĩa request được phép.”** TLS xác minh danh tính; authorization vẫn phải được thực hiện riêng.
- **“CSR chứng minh người gửi sở hữu domain.”** CSR chứng minh khả năng tạo request với public key, không chứng minh quyền đối với SAN.
- **“ACME tự động nghĩa là không có rủi ro.”** Account key, DNS token, challenge routing và renewal pipeline đều cần bảo vệ.
- **“mTLS chỉ cần tin CA.”** Cần ánh xạ certificate identity sang principal và kiểm tra quyền cụ thể.
- **“OCSP không truy cập được thì cứ tiếp tục.”** Fail-open/soft-fail phải là quyết định policy dựa trên rủi ro.
- **“CA nội bộ không cần phân đoạn mạng.”** CA và management endpoint có quyền cấp trust nên cần bảo vệ chặt.
- **“Gia hạn thành công nghĩa là endpoint đã dùng cert mới.”** Cần xác minh listener, CDN, proxy và mọi instance thực tế.
- **“Xóa certificate khỏi inventory là đã thu hồi.”** Phải revoke ở CA và cập nhật validator/trust consumer.
- **“Wildcard certificate luôn tiện và an toàn.”** Private key wildcard có phạm vi ảnh hưởng rộng nếu bị lộ.

## 19. Checklist certificate endpoint review

- [ ] Đã kiểm kê TLS, mTLS, CA/RA, ACME, enrollment, OCSP, CRL, AIA và management endpoint chưa?
- [ ] Mỗi endpoint có owner, môi trường, exposure, protocol và network boundary chưa?
- [ ] Certificate SAN có khớp hostname và mục đích sử dụng không?
- [ ] Validity, issuer, chain, EKU, key usage và thuật toán có đáp ứng baseline không?
- [ ] Private key được bảo vệ, giới hạn quyền và không xuất hiện trong repository/image/log không?
- [ ] CA/RA management được phân đoạn mạng, MFA, least privilege và audit chưa?
- [ ] CSR SAN/EKU/subject được xác minh theo requester và policy chưa?
- [ ] ACME account, challenge, DNS token và renewal job có scope/quyền tối thiểu không?
- [ ] OCSP/CRL/AIA endpoint có chữ ký, freshness, availability và fail policy rõ ràng không?
- [ ] mTLS có trust bundle hẹp, identity mapping và authorization theo principal không?
- [ ] Renewal đã được xác minh trên mọi listener, node, proxy và region chưa?
- [ ] Revocation có lan đến các validator trong thời gian quy định không?
- [ ] Root/intermediate trust store có owner và quy trình thay đổi/decommission không?
- [ ] CT monitoring và cảnh báo issuance bất thường có owner xử lý không?
- [ ] Log và telemetry có đủ thông tin điều tra mà không lộ private key/token không?
- [ ] Kiểm thử dùng staging CA, certificate test và endpoint trong phạm vi được phê duyệt chưa?
- [ ] Inventory và policy được cập nhật sau mỗi thay đổi certificate lifecycle chưa?

## Kết luận

Certificate endpoint bao gồm các điểm phục vụ TLS, mTLS, cấp phát, đăng ký, phân phối và kiểm tra trạng thái chứng thư. Khi kiểm kê đầy đủ endpoint và trust chain, bảo vệ CA/RA cùng private key, giới hạn ACME và enrollment, xác minh OCSP/CRL, ánh xạ client certificate sang principal, quản lý renewal/revocation và theo dõi thay đổi, đội ngũ có thể giảm nguy cơ giả mạo danh tính, cấp chứng thư trái phép và gián đoạn dịch vụ do lỗi PKI.
