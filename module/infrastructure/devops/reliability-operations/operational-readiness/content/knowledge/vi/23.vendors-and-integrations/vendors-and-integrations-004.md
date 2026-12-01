# Kiểm tra chứng chỉ, thông tin xác thực và thời hạn hợp đồng liên quan

Một dịch vụ production có thể phụ thuộc vào nhiều nhà cung cấp: API thanh toán, email/SMS, identity provider, cloud platform, DNS, certificate authority, observability, CDN hoặc nền tảng quản lý dữ liệu. Kết nối có thể đang hoạt động hôm nay nhưng đột ngột thất bại khi certificate hết hạn, API key bị thu hồi, OAuth client secret không còn hợp lệ, webhook signing secret bị lệch hoặc hợp đồng/support entitlement hết hiệu lực. Các sự kiện này thường xuất hiện dưới dạng TLS handshake failure, HTTP 401/403, webhook signature mismatch, quota/feature bị khóa hoặc vendor từ chối hỗ trợ khi có incident.

**Kiểm tra chứng chỉ, thông tin xác thực và thời hạn hợp đồng** là việc quản lý có hệ thống vòng đời của các thành phần tin cậy và quyền sử dụng dịch vụ bên ngoài: biết chúng nằm ở đâu, ai sở hữu, dùng cho integration nào, hết hạn hoặc cần gia hạn khi nào, cách xoay vòng an toàn, cách xác minh sau thay đổi và phương án khi vendor không còn cung cấp dịch vụ. Mục tiêu là phát hiện rủi ro trước khi kết nối hoặc quyền hỗ trợ bị gián đoạn, đồng thời bảo đảm thay đổi được thực hiện có kiểm soát và truy vết được.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, nhà cung cấp và tích hợp là một phần của dependency map và khả năng vận hành production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy mỗi integration cần owner kỹ thuật và nghiệp vụ, credential/certificate lifecycle, hợp đồng và support path rõ ràng, cảnh báo trước hạn và bằng chứng kiểm thử. Operational Readiness Review (ORR) cần xác nhận dịch vụ có thể tiếp tục hoạt động, được hỗ trợ và phục hồi khi một thành phần vendor sắp hết hạn hoặc thay đổi điều kiện cung cấp.

## 1. Phạm vi cần quản lý

Không chỉ certificate của website mới có hạn. Một service có thể sử dụng nhiều loại tài sản và cam kết khác nhau.

| Nhóm | Ví dụ | Rủi ro khi hết hạn/hết hiệu lực |
|---|---|---|
| TLS certificate | Server certificate, client certificate, mTLS certificate | Handshake thất bại, client không tin cậy endpoint |
| Trust material | CA bundle, intermediate certificate, trust store | Không xác minh được certificate chain |
| API credential | API key, access key, service credential | API trả 401/403 hoặc quyền bị giới hạn |
| OAuth/OIDC | Client secret, signing key, refresh token, client registration | Token không cấp mới được, signature validation lỗi |
| Webhook security | Signing secret, public key, shared secret | Không xác minh được webhook hoặc chấp nhận sai nguồn |
| Encryption/signing key | KMS key, HMAC key, code-signing key | Không mã hóa/giải mã hoặc xác minh chữ ký được |
| Vendor entitlement | License, subscription, support plan, quota | Tính năng bị khóa, giới hạn capacity hoặc mất support |
| Contractual commitment | Master agreement, order form, SLA, DPA, renewal term | Quyền sử dụng, support, data handling hoặc điều khoản dịch vụ thay đổi |
| Domain/network service | Domain registration, DNS zone, IP allocation, managed gateway | Endpoint không còn phân giải hoặc bị thu hồi |

Mỗi nhóm có vòng đời khác nhau. Certificate có `notBefore`/`notAfter`; token có thể có TTL ngắn và được cấp lại; API key có thể không tự hết hạn nhưng vẫn có thể bị thu hồi; hợp đồng có ngày kết thúc, notice period và điều khoản gia hạn. Không dùng một trường `expiry_date` chung mà không ghi rõ semantics.

### 1.1. Phân biệt các mốc thời gian

- **Credential expiration:** thời điểm credential không còn được chấp nhận.
- **Certificate notAfter:** thời điểm certificate hết hiệu lực theo chuẩn X.509.
- **Token expiry:** thời điểm token hiện tại hết hạn; client có thể cần refresh hoặc xin token mới.
- **Key rotation date:** thời điểm dự kiến chuyển sang key mới; không nhất thiết trùng ngày key cũ hết hiệu lực.
- **Contract end date:** ngày kết thúc term hiện tại theo văn bản hợp đồng.
- **Renewal/notice deadline:** hạn cuối cần gửi thông báo hoặc hoàn tất thủ tục để gia hạn/chấm dứt đúng điều khoản.
- **Support entitlement end:** thời điểm gói hỗ trợ hoặc quyền truy cập support không còn hiệu lực.
- **Grace period:** khoảng gia hạn/tạm thời nếu hợp đồng hoặc vendor xác nhận rõ; không tự giả định tồn tại.

Một hợp đồng kết thúc vào ngày 31/12 nhưng yêu cầu thông báo không gia hạn trước 90 ngày có nghĩa quyết định phải được xử lý sớm hơn ngày kết thúc. Cảnh báo chỉ dựa vào `end_date` là quá muộn.

## 2. Lập inventory cho vendor và integration

Không thể kiểm soát thứ không có trong inventory. Bắt đầu bằng danh sách nguồn có thẩm quyền và gắn từng tài sản với service sử dụng.

### 2.1. Trường thông tin cần có

| Trường | Ý nghĩa |
|---|---|
| `integration_id` | Định danh ổn định của kết nối |
| Vendor/service | Nhà cung cấp và sản phẩm cụ thể |
| Internal service | Service, workflow hoặc môi trường sử dụng |
| Business purpose | Lý do nghiệp vụ cần integration |
| Technical owner | Team chịu trách nhiệm cấu hình, vận hành và rotation |
| Business owner | Người chịu trách nhiệm nhu cầu, ngân sách và quyết định tiếp tục |
| Vendor contact | Support portal, account team và escalation path |
| Asset type | Certificate, API key, OAuth client, contract, license… |
| Reference | Secret manager entry, certificate inventory hoặc contract repository reference |
| Validity/expiry | Mốc hiệu lực và semantics của mốc |
| Renewal lead time | Thời gian chuẩn bị, phê duyệt, cấp phát và rollout |
| Dependency criticality | Mức độ ảnh hưởng nếu mất integration |
| Data/security scope | Loại dữ liệu, quyền và trust boundary liên quan |
| Renewal/rotation method | Quy trình đã được kiểm thử |
| Fallback/exit plan | Cách giảm tác động hoặc chuyển nhà cung cấp |
| Last verified | Lần kiểm tra gần nhất và evidence |

### 2.2. Lưu reference, không lưu secret

Inventory cần giúp người vận hành tìm đúng tài sản nhưng không trở thành kho chứa bí mật. Không ghi API key, private key, client secret, token hoặc webhook secret vào YAML, spreadsheet, ticket hay dashboard. Chỉ lưu reference đến secret manager/certificate manager có RBAC, cùng metadata không nhạy cảm như owner, version, purpose và ngày hết hạn.

Đối với contract, lưu link đến bản hợp đồng trong repository được kiểm soát quyền. Không sao chép điều khoản thương mại, dữ liệu cá nhân hoặc nội dung nhạy cảm vào inventory chung nếu người dùng inventory không có quyền truy cập.

### 2.3. Xác định source of truth

Một tổ chức có thể có nhiều hệ thống: secret manager, certificate manager, CMDB/service catalog, procurement system, contract repository và vendor portal. Cần chỉ rõ nguồn nào là chuẩn cho từng loại dữ liệu:

- Certificate validity: certificate inventory hoặc certificate manager, đối chiếu endpoint thực tế.
- Secret reference/version: secret manager.
- Integration owner và dependency: service catalog/CMDB.
- Contract term, notice period và renewal: contract repository/procurement system.
- Support entitlement và quota: vendor portal hoặc xác nhận bằng văn bản từ vendor.

Nếu hai nguồn không khớp, ghi nhận discrepancy và giao owner xác minh. Không tự chọn ngày muộn hơn hoặc trạng thái thuận tiện hơn.

### 2.4. Khám phá integration bị bỏ sót

Đối chiếu service dependency map với:

- Outbound DNS/TLS destinations và egress inventory.
- API gateway, webhook configuration và OAuth client registry.
- Secret manager references và certificate stores.
- IaC/config repository và deployment manifests.
- Vendor invoice, purchase order, subscription và contract list.
- Alert/log của authentication, TLS và provider error.
- Backup, DR, CI/CD, monitoring và security tooling.

Các integration dùng trong incident, backup hoặc break-glass thường ít được gọi nhưng rất quan trọng khi cần. Cần kiểm tra cả đường vận hành phụ trợ, không chỉ request path chính.

## 3. Đánh giá criticality và blast radius

Không phải mọi vendor có mức ưu tiên như nhau. Criticality cần dựa trên chức năng, dữ liệu, khả năng thay thế và thời gian gián đoạn chấp nhận được.

### 3.1. Câu hỏi đánh giá

- Integration có nằm trên critical user journey không?
- Nếu vendor không khả dụng, service có degraded mode không?
- Bao nhiêu service, region, tenant hoặc workflow phụ thuộc?
- Có thể chuyển sang provider khác không, và mất bao lâu?
- Credential/certificate có quyền đọc, ghi, ký hoặc quản trị tài nguyên nào?
- Vendor xử lý loại dữ liệu nào và có lưu dữ liệu không?
- Hợp đồng có support SLA, incident notification hoặc data export commitment không?
- Thời gian cấp lại credential hoặc ký hợp đồng mới là bao lâu?

### 3.2. Ma trận criticality tham khảo

| Mức | Đặc điểm | Kiểm soát gợi ý |
|---|---|---|
| Critical | Mất integration làm dừng workflow cốt lõi hoặc tạo rủi ro dữ liệu/security | Owner chính và backup, cảnh báo nhiều mốc, tested rotation/fallback, vendor escalation 24/7 nếu cần |
| High | Ảnh hưởng đáng kể đến một nhóm operation hoặc khả năng hỗ trợ | Renewal lead time rõ, test định kỳ, escalation và workaround |
| Medium | Có thể tạm ngừng với tác động giới hạn | Theo dõi expiry, owner và manual fallback |
| Low | Công cụ phụ trợ, dễ thay thế và không ảnh hưởng runtime critical | Inventory, review và decommission đúng hạn |

Criticality không chỉ phản ánh uptime. Một certificate dùng để ký artifact release hoặc một KMS key giải mã backup có thể không nằm trên request path nhưng rất quan trọng khi triển khai hoặc khôi phục.

### 3.3. Dependency map

Gắn vendor với các service và capability sử dụng nó. Ví dụ, một identity provider có thể phục vụ cả đăng nhập người dùng, service-to-service authentication và quyền truy cập console vận hành. Một API key hết hạn có thể ảnh hưởng một integration; một root/intermediate CA bị thu hồi có thể ảnh hưởng nhiều kết nối.

Với mỗi dependency, ghi:

- Service/operation phụ thuộc.
- Region/environment sử dụng.
- Failure mode khi credential hoặc hợp đồng hết hiệu lực.
- Fallback có thực sự độc lập hay dùng chung vendor/failure domain.
- Owner và escalation path.

## 4. Quản lý certificate lifecycle

Certificate là một assertion có thời hạn về identity/public key, được xác minh qua chain of trust. Việc thay certificate cần phối hợp issuer, private key, trust store, client/server và thời gian rollout.

### 4.1. Kiểm tra certificate đang được phục vụ

Đối với endpoint TLS, xác minh:

- Subject/SAN khớp hostname hoặc service identity.
- `notBefore` và `notAfter` hợp lệ.
- Certificate chain đầy đủ và đúng thứ tự.
- Intermediate/root CA được trust ở client cần thiết.
- Key usage và extended key usage phù hợp.
- Signature algorithm và key size đáp ứng policy.
- TLS version/cipher và hostname verification hoạt động.
- OCSP/CRL/revocation behavior phù hợp với môi trường.
- Endpoint thực tế đang trả certificate version dự kiến.

Kiểm tra file certificate trên disk chưa đủ. Load balancer, ingress, CDN hoặc process có thể vẫn đang phục vụ certificate cũ do chưa reload hoặc propagation chưa hoàn tất.

### 4.2. `notAfter` và cảnh báo trước hạn

Đặt cảnh báo theo lead time cần thiết để hoàn thành cả quy trình cấp mới và rollout. Ví dụ minh họa cho certificate Critical có thể kiểm tra ở mốc 60, 30, 14, 7 và 2 ngày trước hạn; ngưỡng thật phải dựa trên thời gian cấp certificate, change window và khả năng rollout.

Theo dõi:

- Số ngày còn hiệu lực.
- Certificate sắp hết hạn theo service/hostname/region.
- Endpoint đang trả certificate nào.
- Renewal request đang ở trạng thái nào.
- Rollout đã cập nhật bao nhiêu instance/region.
- Certificate chain/trust validation có lỗi không.

Alert phải route đến technical owner và backup owner; với certificate dùng chung, thông báo thêm owner của các service phụ thuộc.

### 4.3. Quy trình rotation certificate

Một quy trình an toàn thường gồm:

1. Xác định certificate, issuer, owner, SAN, environment và tất cả consumer.
2. Xác nhận thời hạn mới, policy CA và yêu cầu key algorithm.
3. Tạo key pair mới trong hệ thống bảo vệ phù hợp; private key không rời trust boundary cần thiết.
4. Gửi CSR hoặc dùng quy trình cấp certificate đã được phê duyệt.
5. Kiểm tra SAN, validity, chain, EKU, key usage và issuer.
6. Cài certificate mới ở staging hoặc một cohort canary.
7. Xác minh TLS handshake, hostname verification và client compatibility.
8. Rollout theo instance/region với post-check.
9. Xác nhận mọi endpoint đang phục vụ certificate mới.
10. Giữ certificate cũ trong khoảng overlap nếu policy cho phép và cần rollback.
11. Thu hồi hoặc retire certificate cũ theo quy trình.
12. Cập nhật inventory, expiry monitor và evidence.

Không thu hồi certificate cũ ngay sau khi tạo certificate mới nếu consumer vẫn có thể dùng bản cũ. Ngược lại, không giữ certificate/ private key cũ vô thời hạn nếu không còn cần thiết.

### 4.4. mTLS và client certificate

Với mutual TLS, cả client và server có thể cần certificate. Rotation phải phối hợp hai phía:

- Client trust store chấp nhận CA/certificate mới.
- Server xác minh client certificate mới.
- Có overlap/dual trust window được định nghĩa.
- Client certificate mapping và authorization không bị thay đổi ngoài dự kiến.
- Endpoint kiểm tra đúng certificate version trong từng region.

Nếu hai phía đổi cùng lúc mà không có overlap, kết nối có thể bị gián đoạn. Kiểm tra cả outbound và inbound mTLS, không chỉ public HTTPS endpoint.

### 4.5. Trust store và CA rollover

Khi CA/intermediate thay đổi, có thể cần cập nhật trust store trước khi endpoint bắt đầu dùng certificate mới. Thứ tự thường là phân phối trust anchor mới, xác minh client đã tin cậy, rollout certificate mới, sau đó mới loại bỏ trust anchor cũ nếu policy yêu cầu. CA rollover có blast radius lớn nên cần inventory consumer và diễn tập.

### 4.6. Private key handling

- Tạo và lưu private key trong HSM/KMS/secret manager phù hợp.
- Hạn chế quyền export và đọc private key.
- Không đưa key vào source control, container image hoặc log.
- Ghi nhận key version/reference và owner.
- Rotate khi hết hạn, nghi ngờ compromise hoặc theo policy.
- Thu hồi quyền và xử lý key cũ theo retention/security policy.

## 5. Quản lý API key, OAuth và credential

Credential thường gắn với identity và permission. Hết hạn chỉ là một trong các lý do cần thay đổi; credential cũng có thể bị lộ, thu hồi hoặc vượt quá scope cần thiết.

### 5.1. Phân loại credential

| Loại | Điều cần kiểm tra |
|---|---|
| API key | Owner, scope, environment, creation/last-used, expiry/revocation và quota |
| Cloud access key | Principal, IAM policy, last-used, rotation và key deactivation |
| OAuth client secret | Client ID, grant type, secret version, expiry và token issuance |
| Refresh token | TTL, rotation/reuse detection và revocation behavior |
| Signing key | Key ID, algorithm, public key distribution, overlap và verifier compatibility |
| Webhook secret | Signing algorithm, key version, replay protection và consumer rollout |
| mTLS client credential | Certificate identity, chain, expiry và trust mapping |

### 5.2. Least privilege và scope

Credential chỉ nên có quyền cần thiết cho integration:

- Tách sandbox/test và production.
- Tách read-only và write permissions.
- Giới hạn resource, tenant, project hoặc API operation.
- Không chia sẻ một key giữa nhiều service không liên quan.
- Ưu tiên workload identity/federation thay cho long-lived static secret nếu vendor hỗ trợ.
- Theo dõi credential không còn được sử dụng và thu hồi theo quy trình.

### 5.3. Rotation với overlap

Nếu provider hỗ trợ hai credential đồng thời, có thể dùng quy trình overlap:

1. Tạo credential mới với scope tương đương hoặc hẹp hơn.
2. Lưu secret mới vào secret manager bằng version mới.
3. Cập nhật một consumer/canary và kiểm tra authentication/authorization.
4. Rollout các consumer còn lại.
5. Xác minh không còn request sử dụng credential cũ.
6. Thu hồi credential cũ.
7. Theo dõi lỗi 401/403 và audit sau rotation.

Nếu provider chỉ cho phép một credential hoạt động, cần kế hoạch maintenance/coordination, rollback option và xác minh thời gian propagation. Không giả định tạo key mới tự động vô hiệu hóa key cũ hoặc ngược lại.

### 5.4. OAuth/OIDC client secret và signing key

Phân biệt client secret dùng để xác thực client với signing key dùng để ký token. Khi rotate signing key, verifier thường cần nhận public key mới qua JWKS hoặc trust configuration trước khi issuer bắt đầu ký bằng key mới. Duy trì overlap theo TTL token và policy để token được ký bằng key cũ vẫn xác minh được trong thời gian hợp lệ.

Kiểm tra:

- `kid` và key selection behavior.
- JWKS cache/refresh interval.
- Token TTL và clock skew allowance.
- Client secret expiry và secret version đang dùng.
- Revocation/introspection behavior.
- Consumer có cache metadata lâu hơn rotation window không.

### 5.5. Webhook signing secret

Webhook secret cần hỗ trợ xác minh nguồn gửi và chống replay theo thiết kế. Rotation cần:

- Consumer chấp nhận key mới trước khi sender chuyển sang key mới nếu provider hỗ trợ overlap.
- Có key ID/version hoặc quy tắc xác định key hợp lệ.
- Kiểm tra timestamp/signature và replay window.
- Theo dõi signature mismatch theo provider/endpoint.
- Thu hồi key cũ sau khi xác nhận mọi sender/consumer đã chuyển.

Không tắt signature verification để khắc phục lỗi rotation. Nếu cần fallback, dùng phương án được security owner phê duyệt và có thời hạn rõ.

### 5.6. Khi nghi ngờ credential compromise

Hết hạn theo lịch khác với compromise. Khi nghi ngờ lộ credential:

1. Kích hoạt incident/security process theo policy.
2. Xác định principal, scope, last-used và resource có thể bị truy cập.
3. Tạo credential thay thế qua kênh tin cậy nếu cần duy trì service.
4. Thu hồi/disable credential bị nghi ngờ theo quyết định có thẩm quyền.
5. Kiểm tra audit log, unusual access và data exfiltration indicators.
6. Xoay các credential liên quan nếu có nguy cơ cùng trust boundary.
7. Xác minh consumer dùng credential mới và không còn dùng bản cũ.
8. Ghi evidence và cập nhật impact scope.

Không gửi secret bị nghi ngờ vào ticket hoặc chat để “xác minh”. Chỉ ghi secret reference/version và metadata đã mask.

## 6. Kiểm tra thời hạn hợp đồng và quyền sử dụng dịch vụ

Hợp đồng và subscription ảnh hưởng khả năng tiếp tục dùng dịch vụ, được hỗ trợ và xử lý dữ liệu. Technical owner cần phối hợp business/procurement/legal owner; không tự diễn giải điều khoản pháp lý thay cho người có thẩm quyền.

### 6.1. Các mốc cần theo dõi

- Start date và current term end date.
- Auto-renewal condition.
- Notice period và deadline gửi non-renewal notice.
- Renewal option và thời gian cần để exercise option.
- Price/commitment change hoặc minimum spend.
- Support entitlement end và support tier.
- License/subscription expiry và grace period nếu có xác nhận.
- Data export/return/deletion window khi chấm dứt.
- Transition assistance và termination assistance.
- SLA/service credit và incident notification commitments.

Ngày hết hạn hợp đồng có thể khác ngày hết hạn license, tenant hoặc support portal. Cần lưu từng mốc với nguồn xác nhận.

### 6.2. Đánh giá điều khoản liên quan vận hành

Đối với integration quan trọng, phối hợp người phụ trách hợp đồng để kiểm tra các chủ đề:

- Phạm vi dịch vụ, quota, rate limit và feature entitlement.
- Support hours, severity definition, response target và escalation channel.
- Availability/service level commitments và cách báo cáo.
- Incident notification và security breach notification.
- Data location, retention, deletion và export.
- Subprocessor hoặc dependency vendor quan trọng.
- Backup/continuity statement và recovery responsibility.
- Audit rights, access control và security requirements.
- Change notice, deprecation và API version support.
- Renewal, termination, transition và exit assistance.

Các điều khoản thực tế phụ thuộc hợp đồng và luật áp dụng. Business/procurement/legal owner cần xác nhận nội dung và rủi ro; technical owner cung cấp dependency, data flow và thời gian thay thế cần thiết.

### 6.3. Renewal lead time

Không chờ đến ngày hết hạn mới bắt đầu gia hạn. Tính lead time từ:

- Quyết định tiếp tục sử dụng và phê duyệt ngân sách.
- Review điều khoản, security/privacy và procurement.
- Đàm phán giá, quota hoặc support tier.
- Ký hợp đồng/đơn đặt hàng.
- Vendor cập nhật entitlement/license.
- Kiểm tra quyền truy cập, quota và support portal sau gia hạn.

Đặt mốc review trước notice deadline đủ xa để hoàn thành các bước. Với vendor critical hoặc quy trình mua sắm dài, cần bắt đầu sớm hơn nhiều tháng tùy lead time thực tế.

### 6.4. Xác minh entitlement sau renewal

Có hợp đồng đã ký không đảm bảo portal đã cập nhật. Sau renewal, xác minh:

- Subscription/tenant đang ở trạng thái active.
- License/feature/quota đúng gói đã mua.
- Support plan và support contacts còn hiệu lực.
- Invoice/order reference khớp term.
- API/console không còn cảnh báo expiry.
- Có evidence từ vendor portal hoặc xác nhận bằng văn bản.

## 7. Thiết kế cảnh báo expiry và renewal

Alert cần xuất hiện đủ sớm để owner hoàn thành rotation hoặc renewal, không chỉ nhắc khi sắp hết hạn.

### 7.1. Xác định lead time theo quy trình

Với mỗi tài sản, ước lượng:

- Thời gian vendor cấp mới hoặc phê duyệt.
- Thời gian internal approval/procurement.
- Change window và rollout duration.
- Thời gian overlap để consumer chuyển đổi.
- Thời gian xử lý lỗi và rollback.
- Buffer cho ngày nghỉ, vùng giờ và vendor support hours.

Alert threshold nên lớn hơn tổng lead time cần thiết cộng buffer. Ví dụ, certificate có thể cảnh báo 30/14/7/2 ngày; hợp đồng có thể cần 180/120/90/60 ngày, nhưng các con số chỉ là ví dụ. Dùng deadline thực tế và notice period của từng tài sản.

### 7.2. Phân cấp severity

| Trạng thái | Hành động gợi ý |
|---|---|
| Sắp đến mốc review | Tạo task cho owner, xác nhận nguồn và kế hoạch |
| Đã đến renewal/rotation window | Nhắc owner và approver, theo dõi tiến độ |
| Chưa có kế hoạch khi gần hạn | Escalate đến service/business owner |
| Đã quá hạn hoặc entitlement bị ảnh hưởng | Incident/change theo impact, kích hoạt fallback nếu cần |
| Credential có dấu hiệu compromise | Security incident ngay theo policy, không chờ expiry threshold |

Không gộp expiry alert với compromise alert. Hai loại có urgency, evidence và quy trình phản ứng khác nhau.

### 7.3. Metadata alert

Alert nên chứa:

- Asset/integration ID và loại tài sản.
- Vendor/service và internal service owner.
- Environment/region/endpoint nếu phù hợp.
- Ngày hết hạn và số ngày còn lại.
- Source of truth/reference đã mask.
- Renewal/rotation ticket và deadline.
- Runbook link và escalation contact.
- Dependency criticality và fallback status.

Không đưa credential, private key hoặc nội dung hợp đồng nhạy cảm vào alert payload.

### 7.4. Theo dõi coverage và stale inventory

Đo tỷ lệ tài sản critical có owner, expiry/notice date, source reference và alert. Theo dõi inventory không được xác minh trong thời gian dài, endpoint không khớp certificate record và contract thiếu renewal owner. Một hệ thống cảnh báo tốt vẫn thất bại nếu inventory không đầy đủ.

## 8. Quy trình xử lý expiry theo từng loại

### 8.1. Certificate sắp hết hạn

1. Xác định endpoint/consumer và certificate đang được phục vụ.
2. Xác nhận owner, issuer, SAN, chain và ngày hết hạn.
3. Tạo certificate mới và kiểm tra trust chain.
4. Rollout trust material nếu CA thay đổi.
5. Cài certificate mới theo canary/staged rollout.
6. Xác minh endpoint thực tế và toàn bộ region.
7. Giữ overlap nếu cần, sau đó retire/revoke certificate cũ.
8. Cập nhật inventory và đóng ticket khi evidence đạt.

### 8.2. API key/client secret sắp hết hạn

1. Xác định principal, consumer, scope và key version.
2. Xác nhận provider hỗ trợ overlap hay cần cutover window.
3. Tạo credential mới với quyền tối thiểu.
4. Lưu vào secret manager, cập nhật một consumer test/canary.
5. Kiểm tra authentication và authorization với API thực tế.
6. Rollout tất cả consumer, theo dõi 401/403 và usage của key cũ.
7. Thu hồi key cũ sau khi không còn usage hợp lệ.
8. Kiểm tra audit và cập nhật inventory.

### 8.3. Contract/support entitlement sắp hết hạn

1. Xác định end date, notice deadline, renewal option và support end date.
2. Xác nhận business owner, technical owner, procurement/legal contact.
3. Đánh giá criticality, usage, cost, quota và phương án thay thế.
4. Quyết định renew, renegotiate, replace hoặc exit theo thẩm quyền.
5. Hoàn thành approval/ký kết trước deadline.
6. Xác minh vendor portal, entitlement, quota và support access.
7. Cập nhật dependency map, contract reference và renewal alert.

Nếu quyết định không renew, cần có exit plan cho data export, credential revocation, integration disable, customer notice và migration trước ngày quyền sử dụng chấm dứt.

## 9. Fallback và vendor exit plan

Fallback chỉ hữu ích nếu được thiết kế và kiểm thử. Một URL provider thứ hai trong config không chứng minh có thể chuyển đổi an toàn.

### 9.1. Các kiểu fallback

- **Alternate provider:** chuyển sang vendor khác có API/contract/data path đã sẵn sàng.
- **Degraded mode:** tạm dừng capability không critical và giữ workflow cốt lõi.
- **Queue and retry:** lưu yêu cầu để xử lý sau, có retention và idempotency.
- **Manual operation:** operator xử lý theo runbook khi volume thấp và có giới hạn.
- **Graceful disable:** tắt integration có kiểm soát và thông báo tác động.
- **Restore/export:** lấy dữ liệu từ vendor hoặc backup để chuyển sang hệ thống khác.

### 9.2. Kiểm tra độc lập failure domain

Provider dự phòng có thể dùng cùng cloud, DNS, certificate authority, payment network hoặc identity provider với provider chính. Khi dependency chung lỗi, cả hai cùng thất bại. Dependency map cần thể hiện các failure domain chung.

### 9.3. Exit plan

Exit plan cho vendor critical nên có:

- Data inventory, format và khả năng export.
- Thời hạn truy cập dữ liệu sau termination.
- Cách xác minh completeness/integrity của export.
- Mapping sang data model/provider mới.
- Credential, webhook, DNS và endpoint cutover.
- Customer/workflow impact và migration window.
- Xóa dữ liệu/credential ở vendor cũ theo policy và xác nhận.
- Owner, budget, timeline và approval.

Không đợi vendor thông báo ngừng dịch vụ mới bắt đầu tìm hiểu khả năng export. Kiểm tra điều khoản và khả năng kỹ thuật trong giai đoạn ORR.

## 10. Vendor support và escalation readiness

Hợp đồng có support tier nhưng nhóm vẫn cần biết cách mở case và cung cấp evidence.

Xác minh:

- Support portal/login hoạt động và có ít nhất hai người/role truy cập.
- Support plan và entitlement còn hiệu lực.
- Severity mapping nội bộ tương ứng với vendor severity.
- Response target, support hours và timezone.
- Case escalation path và account manager contact.
- Thông tin cần có khi mở case: tenant/account ID, region, request ID, timestamps, impact summary.
- Cách chia sẻ evidence an toàn và redaction policy.
- Vendor status page và incident notification subscription.

Không đưa secret, raw personal data hoặc payload nhạy cảm vào support ticket. Dùng request ID, sanitized trace/log và secure transfer channel theo policy.

## 11. Runbook khi credential/certificate hết hạn hoặc integration bị từ chối

### 11.1. Xác nhận triệu chứng

1. Lấy alert/incident ID, endpoint, service, region và thời điểm.
2. Kiểm tra lỗi TLS, 401/403, signature mismatch hoặc entitlement response.
3. Xác nhận telemetry freshness và đối chiếu nhiều instance.
4. Kiểm tra certificate/credential version đang được sử dụng.
5. Đối chiếu validity/expiry với source of truth.
6. Kiểm tra vendor status, quota và contract/support state.

### 11.2. Xác định phạm vi

- Integration nào và consumer nào bị ảnh hưởng?
- Chỉ một region/environment hay tất cả?
- Request read-only hay write/transaction?
- Có request đã commit nhưng response bị lỗi không?
- Có credential mới đã được rollout một phần không?
- Các service khác dùng chung certificate/key/vendor account không?

### 11.3. Khôi phục

1. Nếu là expiry theo lịch, thực hiện rotation/renewal runbook.
2. Nếu là compromise, kích hoạt security incident và revoke theo authority policy.
3. Nếu vendor entitlement hết hạn, liên hệ procurement/business owner và vendor support; không tự bypass license.
4. Nếu vendor outage, dùng fallback đã được phê duyệt.
5. Xác minh authentication, TLS, API operation và business workflow.
6. Đối soát transaction/queue nếu có request ở trạng thái unknown.
7. Theo dõi SLI và error rate sau khôi phục.
8. Ghi evidence, owner và action item để tránh tái diễn.

### 11.4. Stop conditions

Dừng và escalation nếu:

- Không xác định được credential/certificate nào đang active.
- Không có quyền hoặc approval để revoke/rotate.
- Private key hoặc secret nghi ngờ bị lộ.
- Certificate chain hoặc identity mapping không xác minh được.
- Rotation làm tất cả consumer mất khả năng xác thực.
- Provider có transaction ở trạng thái unknown.
- Contract/entitlement có tranh chấp hoặc chưa được xác nhận.
- Fallback không độc lập hoặc chưa được kiểm thử.

## 12. Observability cho expiry và vendor dependency

Theo dõi cả trạng thái tài sản và chất lượng kết nối thực tế.

| Nhóm | Metric/indicator | Mục đích |
|---|---|---|
| Certificate | Days to expiry, endpoint certificate serial/fingerprint, chain validation | Phát hiện expiry và rollout không đồng nhất |
| Credential | Days to expiry, active version, last-used, auth failure rate | Theo dõi rotation và consumer còn dùng key cũ |
| OAuth | Token issuance/refresh failures, invalid signature, JWKS refresh errors | Phát hiện lỗi client secret/signing key |
| Webhook | Signature mismatch, delivery failure, replay rejection | Kiểm tra sender/consumer key alignment |
| Vendor API | Availability, latency, 401/403/429/5xx, quota | Đánh giá chất lượng integration |
| Contract | Days to notice deadline/end date, renewal state, entitlement state | Tránh mất quyền sử dụng/support |
| Support | Case response time, open critical case, portal access | Kiểm tra khả năng escalation |
| Inventory | Owner coverage, stale record, missing expiry/reference | Đánh giá độ đầy đủ quản trị |
| Fallback | Readiness, last exercise, switch duration | Biết phương án thay thế có thể dùng không |

Alert cần có owner và route cụ thể. Không dùng một alert chung “vendor expiry soon” cho hàng trăm integration mà không chỉ ra tài sản, deadline và người chịu trách nhiệm.

## 13. Kiểm thử rotation và renewal

Kiểm thử trong staging hoặc test tenant với vendor/provider sandbox nếu có. Nếu cần kiểm tra production path, dùng canary và change window đã được phê duyệt.

### 13.1. Certificate test

- Certificate mới có SAN, chain, validity và usage đúng.
- Client/server trust store chấp nhận certificate mới.
- Tất cả ingress/region/instance phục vụ version mới.
- mTLS client/server rotation không tạo khoảng trống trust.
- Certificate cũ được retire/revoke đúng thời điểm.
- Alert expiry được cập nhật sau rotation.

### 13.2. Credential test

- Credential mới có đúng scope và environment.
- Consumer lấy đúng secret version.
- Authentication và authorization thành công.
- Rotation overlap/one-key cutover hoạt động theo policy.
- Key cũ không còn usage sau cutover.
- Revoke/rollback behavior được kiểm tra.

### 13.3. Contract/entitlement test

- Vendor portal cho thấy term và entitlement đúng.
- Support case có thể mở bằng role được chỉ định.
- Quota/feature/license thực tế khớp gói dịch vụ.
- Renewal reminder đến owner/approver.
- Exit/data export path có thể thực hiện hoặc đã được xác minh bằng chứng.

### 13.4. Diễn tập lỗi

- Certificate hết hạn hoặc chain thiếu trong sandbox.
- Credential bị revoke trước khi consumer chuyển hết.
- OAuth signing key đổi trong khi token cũ còn hiệu lực.
- Webhook sender/consumer dùng key version khác nhau.
- Vendor API rate limit hoặc outage.
- Support portal không truy cập được bằng account chính.
- Renewal approval trễ qua notice deadline.
- Provider chấm dứt một API version hoặc thay quota.

## 14. Quản lý thay đổi và review định kỳ

Các sự kiện cần cập nhật inventory và đánh giá lại:

- Thêm vendor, API hoặc data flow mới.
- Thay đổi scope/permission hoặc credential owner.
- Certificate issuer, CA, algorithm hoặc trust store rollover.
- Rotate/revoke API key, OAuth secret, signing key hoặc webhook secret.
- Thay đổi hostname, region, endpoint, quota hoặc API version.
- Gia hạn, renegotiate hoặc chấm dứt hợp đồng.
- Thay đổi support tier, SLA, subprocessor hoặc data residency.
- Thay đổi service owner, team hoặc criticality.
- Vendor thông báo deprecation, security advisory hoặc incident.

Review định kỳ cần đối chiếu inventory với nguồn thực tế: endpoint scan, secret manager metadata, vendor portal và contract repository. Xác nhận owner còn hiệu lực và tài sản không còn dùng đã được decommission/credential revoke đúng quy trình.

## 15. Mẫu vendor/integration inventory

```yaml
integration:
  id: payment-provider-primary
  vendor: "[vendor name]"
  product: "[API/service name]"
  purpose: "Authorize and reconcile payment transactions"
  services:
    - checkout-api
    - payment-reconciliation-worker
  environments: [production, staging]
  criticality: critical
  owners:
    technical: payment-platform
    business: "[business owner role]"
    backup: "[backup owner/team]"
  support:
    portal_reference: "[approved support portal reference]"
    entitlement_reference: "[contract repository/vendor account reference]"
    support_tier: "[verified tier]"
    escalation_path: "[internal/vendor contact reference]"
  assets:
    - type: api_credential
      secret_reference: "[secret manager path/version; no secret value]"
      owner: payment-platform
      expiry_at: "[UTC timestamp or provider-defined date]"
      rotation_method: overlapping_keys
      last_verified_at: "[UTC timestamp]"
    - type: contract
      contract_reference: "[restricted repository reference]"
      term_end_at: "[verified date]"
      notice_deadline_at: "[verified date]"
      renewal_owner: "[procurement/business role]"
  dependency:
    failure_mode: "Payment authorization unavailable or uncertain"
    fallback: "[approved degraded/manual/alternate-provider plan]"
  monitoring:
    expiry_alerts: ["[alert IDs] "]
    dashboard: "[dashboard reference]"
    runbook: "[runbook reference]"
  review:
    last_verified_at: "[UTC timestamp]"
    next_review_at: "[UTC timestamp]"
```

Đây là mẫu metadata, không phải nơi lưu secret hoặc bản hợp đồng. Tên trường và timestamp cần theo schema của inventory nội bộ; contract reference phải có RBAC phù hợp.

## 16. Mẫu renewal/rotation plan

| Trường | Nội dung |
|---|---|
| Asset/integration ID | Tài sản cần gia hạn/xoay vòng |
| Owner/backup | Người chịu trách nhiệm và người thay thế |
| Expiry/notice deadline | Mốc xác thực từ source of truth |
| Lead time | Cấp mới, approval, procurement và rollout |
| Consumers | Service/region/tenant dùng tài sản |
| New version | Reference/version mới, không chứa secret |
| Approval/change | Ticket, approver và maintenance window |
| Rollout sequence | Canary, cohort, region và thứ tự consumer |
| Verification | TLS/auth/API/business workflow checks |
| Old asset retirement | Điều kiện và thời điểm revoke/retire |
| Fallback | Cách dừng, rollback hoặc chuyển provider |
| Evidence | Log, test result, endpoint scan và vendor confirmation |

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Không có inventory | Bỏ sót certificate/credential/hợp đồng phụ trợ | Đối chiếu service map, secret store, endpoint và procurement records |
| Chỉ lưu ngày hết hạn | Không biết ai phải hành động hoặc gia hạn ở đâu | Gắn owner, source, lead time, runbook và ticket |
| Lưu secret trong inventory | Tạo thêm nơi rò rỉ credential | Chỉ lưu secret manager reference/version |
| Chỉ kiểm tra certificate file | Endpoint vẫn phục vụ certificate cũ | Probe endpoint thực tế ở mọi region/instance |
| Rotate key không overlap | Consumer cũ bị 401/403 | Staged rollout và overlap nếu provider hỗ trợ |
| Revoke key cũ quá sớm | Một số consumer chưa chuyển bị gián đoạn | Xác minh usage và consumer coverage trước revoke |
| Không kiểm tra JWKS/cache | Token mới không xác minh được hoặc token cũ lỗi sớm | Tính TTL, refresh interval và overlap window |
| Cảnh báo hợp đồng ở ngày kết thúc | Bỏ lỡ notice deadline và procurement lead time | Theo dõi notice deadline và renewal milestones |
| Tin rằng hợp đồng ký là entitlement đã active | API/license/support vẫn bị khóa | Xác minh vendor portal và quyền thực tế |
| Fallback dùng chung dependency | Provider chính lỗi thì provider dự phòng cũng lỗi | Phân tích failure domain và diễn tập |
| Không có owner backup | Ticket expiry bị bỏ quên khi owner vắng mặt | Gán backup owner và escalation |
| Không kiểm thử support path | Không mở được case khi incident xảy ra | Diễn tập đăng nhập và mở support case |

## 18. Checklist ORR cho vendor và integration

Reviewer cần xác nhận:

1. Có inventory vendor/integration gắn với service, operation và environment.
2. Mỗi integration critical có technical owner, business owner và backup owner.
3. Certificate, trust material, API credential, OAuth, signing key và webhook secret có reference an toàn và lifecycle rõ.
4. Không lưu secret/private key trong inventory, ticket, log hoặc source control.
5. Certificate endpoint được kiểm tra validity, SAN, chain, EKU và rollout thực tế.
6. Credential có scope tối thiểu, environment tách biệt và rotation/revocation procedure.
7. OAuth/JWKS/webhook rotation có overlap, TTL/cache và compatibility test phù hợp.
8. Expiry alert dùng lead time thực tế, route đến owner/backup và có runbook.
9. Contract end date, notice deadline, renewal option, license và support entitlement được xác minh.
10. Business/procurement/legal owner chịu trách nhiệm xác nhận điều khoản và renewal decision.
11. Vendor support portal, severity mapping, escalation contact và evidence-sharing path đã được kiểm tra.
12. Critical vendor có fallback/degraded mode/exit plan và dependency failure domain được đánh giá.
13. Rotation/renewal đã được diễn tập hoặc kiểm thử trong môi trường phù hợp.
14. Có dashboard/metrics cho expiry, auth failure, TLS error, quota, entitlement và inventory coverage.
15. Có runbook cho expiry, compromise, provider outage và contract/entitlement lapse.
16. Có quy trình decommission, revoke credential và data export/deletion khi chấm dứt vendor.

Các thiếu sót có thể chặn phát hành gồm: integration critical không có owner; certificate/credential có thể hết hạn mà không cảnh báo; secret được lưu không an toàn; không thể rotate mà không gây outage; support entitlement hoặc notice deadline chưa rõ; hoặc không có fallback cho vendor dependency không thể thay thế trong RTO. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 19. Tiêu chí hoàn thành

Quản lý certificate, credential và hợp đồng sẵn sàng cho production khi nhóm có thể trả lời và chứng minh:

- Vendor/integration nào hỗ trợ service và workflow critical?
- Ai sở hữu kỹ thuật, nghiệp vụ và ai thay thế khi owner vắng mặt?
- Certificate/credential nào đang được sử dụng, ở version nào và hết hạn khi nào?
- Private key/secret được lưu và cấp quyền qua hệ thống nào?
- Rotation diễn ra theo thứ tự nào, có overlap không và xác minh bằng cách nào?
- Contract end date, notice deadline, renewal owner và support entitlement được xác nhận ở đâu?
- Alert có đủ sớm và đến đúng người không?
- Khi credential bị compromise hoặc vendor ngừng hỗ trợ, ai quyết định và runbook nào được kích hoạt?
- Fallback có độc lập với failure domain của provider chính không?
- Bằng chứng nào chứng minh endpoint, authentication, entitlement và support path đang hoạt động?

Khi inventory có owner và source of truth, expiry được cảnh báo theo lead time, rotation/renewal được kiểm thử và vendor exit/fallback được chuẩn bị, nhóm có thể duy trì integration ổn định và xử lý thay đổi trước khi chúng trở thành incident. Đây là bằng chứng quan trọng để ORR đánh giá các dependency bên ngoài đã sẵn sàng cho production.
