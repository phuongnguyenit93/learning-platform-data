# Certificate change monitoring: giám sát thay đổi chứng thư và trust chain

**Certificate change monitoring** là hoạt động theo dõi việc phát hành, gia hạn, thay thế, thu hồi, cài đặt và thay đổi cấu hình certificate trong hệ thống. Mục tiêu là phát hiện certificate mới hoặc thay đổi bất thường trước khi nó tạo ra đường tin cậy trái phép, giả mạo endpoint, mở rộng quyền xác thực hoặc làm gián đoạn dịch vụ.

Certificate được dùng cho TLS server/client, mutual TLS, workload identity, VPN, SSH certificate authority, code signing, email signing, device identity và nhiều cơ chế xác thực khác. Một certificate mới có thể hợp lệ về mặt kỹ thuật nhưng vẫn không được tổ chức phê duyệt. Ví dụ, certificate có Subject Alternative Name (SAN) mới có thể mở rộng hostname được tin cậy; certificate từ CA lạ có thể được cài vào trust store; certificate mTLS mới có thể cho phép workload giả mạo service identity; certificate code signing mới có thể được dùng để ký artifact không được phê duyệt.

Monitoring cần quan sát cả certificate object lẫn thay đổi trong trust chain: CA, key, trust store, issuance policy, enrollment profile, certificate binding, DNS, endpoint và identity mapping. Chỉ theo dõi ngày hết hạn sẽ bỏ sót thay đổi có chủ đích hoặc trái phép.

## 1. Certificate trong bề mặt tấn công

Certificate là một phần của trust infrastructure. Nó liên kết public key với identity hoặc purpose theo một trust model. Certificate thường được xác minh cùng chain, validity, key usage, name constraints, policy và trust anchor.

Các loại certificate cần kiểm kê:

- TLS server certificate cho public/private endpoint.
- Client certificate dùng trong mTLS.
- Workload/service identity certificate.
- VPN và network access certificate.
- User/device certificate.
- SSH host/user certificate và SSH CA.
- Code signing và package signing certificate.
- Firmware/update signing certificate.
- Email signing/encryption certificate.
- Internal CA và intermediate CA certificate.
- Certificate cho database, broker, service mesh và control plane.

Một certificate có thể được dùng ở nhiều endpoint hoặc nhiều environment. Cần biết chính xác certificate được gắn vào đâu, ai có quyền sử dụng private key và hệ thống nào tin CA phát hành.

### 1.1. Vì sao certificate change là security event?

Thay đổi certificate có thể:

- Thêm hostname hoặc service identity mới.
- Cho phép một principal mới xác thực với workload.
- Thay CA hoặc trust anchor.
- Mở rộng key usage hoặc extended key usage.
- Thay thuật toán, key size hoặc signature algorithm.
- Thay thời hạn, policy hoặc revocation behavior.
- Thay certificate binding trên load balancer/API gateway.
- Cài certificate vào trust store của nhiều máy.
- Tạo khả năng ký code hoặc firmware.
- Làm mất khả năng xác minh do revoke/expire sai.
- Gây outage nếu renewal hoặc chain sai.

Monitoring cần phân biệt thay đổi được phê duyệt với thay đổi ngoài quy trình, đồng thời phát hiện các thay đổi có impact dù certificate vẫn còn hiệu lực.

### 1.2. Certificate, key và trust store

Ba đối tượng này có quan hệ nhưng khác nhau:

| Đối tượng | Vai trò | Rủi ro thay đổi |
|---|---|---|
| Certificate | Public identity và key binding | SAN, issuer, validity hoặc usage sai |
| Private key | Chứng minh possession của identity | Lộ key hoặc key bị thay |
| Trust store | Xác định CA/certificate được tin cậy | Thêm trust anchor trái phép |
| CA policy | Quy định ai được cấp certificate nào | Enrollment mở rộng ngoài scope |
| Binding | Gắn certificate vào endpoint/service | Endpoint dùng certificate không đúng |
| Revocation data | Trạng thái certificate | Revocation không được kiểm tra hoặc bị giả mạo |

Theo dõi certificate mà không theo dõi private key, CA policy và trust store sẽ tạo khoảng trống trong trust chain.

## 2. Mô hình trust chain và vòng đời certificate

Certificate thường được phát hành từ root CA hoặc intermediate CA, phân phối đến endpoint, sau đó được client xác minh theo trust store và policy.

~~~mermaid
flowchart LR
    A[Identity and certificate request] --> B[Enrollment policy]
    B --> C[Root or intermediate CA]
    C --> D[Issued certificate]
    D --> E[Key and certificate storage]
    E --> F[Endpoint binding]
    F --> G[Client validation]
    H[Trust store] --> G
    I[CT, CA audit and inventory] --> J[Change monitoring]
    C --> J
    D --> J
    E --> J
    F --> J
    H --> J
    J --> K[Alert and response]
~~~

Các trust boundary:

- Identity provider đến certificate enrollment.
- Enrollment agent đến CA.
- Root CA đến intermediate CA.
- CA đến certificate repository.
- Key vault/HSM đến application hoặc endpoint.
- Deployment controller đến load balancer/service.
- Trust store update đến client/workload.
- Revocation service đến verifier.
- External CA/ACME provider đến domain control.

Mỗi boundary cần owner, identity, approval, audit, policy và cách thu hồi.

### 2.1. Inventory và certificate registry

Mỗi certificate record nên có:

- Certificate fingerprint và serial number.
- Subject, SAN và issuer.
- Public key algorithm, size/curve và signature algorithm.
- Not Before/Not After.
- Key usage và extended key usage.
- CA chain và trust anchor.
- Environment, account, region và endpoint binding.
- Private key location/reference, không lưu private key trong inventory.
- Owner, purpose và enrollment profile.
- Renewal method và automation identity.
- Revocation status và evidence source.
- Last observed, last changed và next review.

Inventory cần hợp nhất từ CA, cloud certificate manager, load balancer, Kubernetes secret, service mesh, endpoint agent, HSM/KMS, DNS và certificate transparency.

### 2.2. Effective certificate state

Certificate trong repository có thể khác certificate đang được endpoint phục vụ. Load balancer, proxy, ingress hoặc application có thể chưa reload sau khi cập nhật.

Quan sát cả:

- Certificate được CA cấp.
- Certificate lưu trong secret manager.
- Certificate gắn trong deployment config.
- Certificate thực tế endpoint trả về.
- Chain và trust store phía client.
- Certificate được process/runtime load.
- Certificate đang dùng trong mTLS hoặc signing operation.

Không kết luận rotation thành công chỉ vì file mới đã được upload.

## 3. Nguồn dữ liệu để theo dõi certificate change

Kết hợp nguồn phát hành, nguồn lưu trữ, nguồn triển khai và nguồn quan sát bên ngoài.

| Nguồn | Thay đổi có thể phát hiện |
|---|---|
| CA audit log | Request, issue, renew, revoke, policy change |
| ACME provider | Order, challenge, issuance, renewal |
| Certificate transparency | Public certificate mới được phát hành |
| Cloud certificate manager | Create, import, bind, delete, renew |
| HSM/KMS | Key create, import, rotate, export attempt, usage |
| Secret manager | Certificate/key secret update và access |
| Load balancer/API gateway | Listener certificate binding |
| Kubernetes | Secret, ingress và service mesh certificate |
| Endpoint telemetry | Certificate thực tế đang phục vụ |
| DNS | Domain ownership và challenge record |
| Trust store inventory | CA/certificate được thêm hoặc xóa |
| Code signing service | Signing identity và certificate use |
| Device/MDM | Certificate enrollment và installation |
| CMDB/service catalog | Owner, purpose và expected binding |

### 3.1. Certificate Transparency

Certificate Transparency (CT) log giúp quan sát certificate public được phát hành cho domain. Có thể phát hiện SAN mới, issuer lạ hoặc certificate phát hành ngoài quy trình nội bộ.

CT không bao phủ mọi certificate private/internal. Nó cũng không tự chứng minh certificate đang được sử dụng hoặc private key bị lộ. Cần correlation với DNS, CA audit, endpoint scan và ownership.

### 3.2. CA và enrollment audit

CA audit là nguồn quan trọng để biết ai yêu cầu certificate, enrollment profile nào được dùng, approver nào phê duyệt và CA nào phát hành. Theo dõi cả thay đổi policy, template, permissions, RA/registration authority và auto-enrollment.

### 3.3. Endpoint observation

Quan sát certificate thực tế từ endpoint ở các vantage point phù hợp. Ghi fingerprint, chain, SAN, issuer, validity và binding. So sánh với registry đã phê duyệt.

Đối với internal endpoint, dùng scanner/agent trong network được phép hoặc telemetry từ service mesh/load balancer. Một lần TLS scan không thể bao phủ mọi listener, SNI hoặc client-auth configuration.

## 4. Phân loại certificate change

Không phải mọi thay đổi đều có cùng rủi ro. Chuẩn hóa event theo loại:

- **New issuance:** certificate mới được phát hành.
- **Renewal:** certificate mới thay certificate sắp hết hạn.
- **Reissue:** cấp lại do thay SAN, key hoặc metadata.
- **Replacement:** đổi certificate binding trên endpoint.
- **Revocation:** certificate bị thu hồi.
- **Trust-store update:** CA/certificate được thêm hoặc xóa.
- **CA hierarchy change:** root/intermediate hoặc cross-sign thay đổi.
- **Key change:** tạo, rotate, import hoặc revoke key.
- **Policy change:** enrollment template, EKU hoặc issuance condition thay đổi.
- **Unexpected observation:** endpoint trả certificate khác inventory.
- **Expiry event:** certificate sắp hết hạn hoặc đã hết hạn.
- **Failed validation:** chain, name, usage hoặc revocation check thất bại.

### 4.1. Expected và unexpected change

Expected change cần có ticket/change record, owner, environment, fingerprint kỳ vọng, thời gian và target binding. Unexpected change là thay đổi không khớp baseline hoặc không có evidence phê duyệt.

Một certificate mới có thể được phát hành tự động bởi ACME hoặc managed service. Tự động không có nghĩa không cần monitoring; cần policy xác định issuer, domain, key type, validity và binding được chấp nhận.

### 4.2. Risk context

Đánh giá change theo:

- Public hay private exposure.
- Identity/service được certificate đại diện.
- SAN và wildcard scope.
- CA/issuer trust.
- Key usage và EKU.
- Key algorithm và strength.
- Private key storage/exportability.
- Endpoint criticality.
- Consumer và blast radius.
- Audit và revocation capability.

## 5. Giám sát Subject, SAN và domain scope

Subject và Subject Alternative Name xác định identity mà certificate có thể đại diện. SAN thay đổi có thể mở rộng phạm vi hostname được xác thực.

Theo dõi:

- Hostname mới hoặc bị xóa.
- Wildcard SAN.
- Internal hostname xuất hiện trong public certificate.
- Domain không thuộc ownership của tổ chức.
- SAN vượt phạm vi service/tenant.
- Certificate có nhiều hostname không liên quan.
- CN/SAN mismatch.
- Domain alias hoặc subdomain cũ.
- SAN trùng lặp giữa môi trường production và non-production.

Không chỉ so sánh common name. Client hiện đại thường xác minh hostname qua SAN. Baseline cần lưu toàn bộ SAN đã chuẩn hóa.

### 5.1. Wildcard certificate

Wildcard có thể bao phủ nhiều subdomain. Đánh giá phạm vi thực tế, nơi private key được phân phối và khả năng dùng key ở service khác. Một wildcard key dùng chung cho nhiều workload có blast radius lớn.

### 5.2. Domain validation và DNS control

ACME/domain validation thường phụ thuộc DNS hoặc HTTP challenge. Quyền sửa DNS có thể ảnh hưởng đến khả năng phát hành certificate. Theo dõi thay đổi TXT challenge, DNS API token, delegated zone và validation method.

Không coi certificate hợp lệ là bằng chứng người yêu cầu có quyền nội bộ với service. CA chỉ xác minh điều kiện theo policy của mình.

## 6. Giám sát issuer, CA chain và trust anchor

Issuer change có thể làm client tin một CA khác hoặc thay đổi đường xác minh.

Kiểm tra:

- Issuer DN và issuer key identifier.
- Root/intermediate CA.
- Cross-sign và chain path.
- Certificate policy OID.
- Name constraints.
- Path length constraint.
- Trust anchor và root store.
- Certificate pinning hoặc private trust bundle.
- CA migration và cross-organization trust.

Alert khi certificate cho endpoint critical được phát hành từ issuer không nằm trong allowlist hoặc chain thay đổi ngoài kế hoạch.

### 6.1. Intermediate CA

Intermediate CA có thể cấp nhiều certificate. Nếu key intermediate bị compromise, phạm vi ảnh hưởng có thể rộng. Theo dõi issuance volume, enrollment profile, policy change và key usage của intermediate.

### 6.2. Trust store change

Thêm CA vào trust store có thể khiến nhiều certificate mới được chấp nhận. Giám sát trust bundle, operating system root store, Java truststore, browser trust store, container image và application-specific CA bundle.

Trust store update cần source, approval, version, distribution evidence và rollback plan.

## 7. Giám sát public key và cryptographic parameters

Certificate chứa public key và thông tin thuật toán. Thay đổi key/algorithm có thể là rotation hợp lệ hoặc dấu hiệu key replacement ngoài dự kiến.

Theo dõi:

- Public key fingerprint.
- RSA key size hoặc EC curve.
- Signature algorithm.
- Key usage và extended key usage.
- Basic constraints.
- Certificate policy.
- Key identifier và serial number.
- Hardware-backed versus software key.
- Exportability và key access policy.

Không lưu private key trong monitoring event. Dùng key reference, HSM/KMS identifier hoặc public key fingerprint.

### 7.1. Key reuse

Cùng một key được dùng cho nhiều certificate hoặc nhiều purpose làm tăng blast radius. Tách key theo service, environment và purpose khi phù hợp. Theo dõi việc một public key xuất hiện ở nhiều certificate không liên quan.

### 7.2. Weak algorithm và downgrade

Alert khi certificate mới dùng thuật toán hoặc key size không đạt baseline. Theo dõi thay đổi TLS protocol/cipher policy cùng certificate binding vì downgrade có thể xảy ra ở cấu hình endpoint dù certificate không đổi.

## 8. Giám sát issuance và enrollment policy

CA enrollment policy quyết định ai có thể yêu cầu loại certificate nào. Policy thay đổi có thể mở rộng quyền cấp certificate cho principal không được phép.

Theo dõi:

- Enrollment template/profile.
- Allowed requester/group.
- Approval requirement.
- SAN supply permission.
- Subject supply permission.
- EKU/key usage.
- Validity period.
- Key exportability.
- Auto-enrollment scope.
- CA administrator và RA role.
- ACME account và DNS challenge permission.
- API credential và automation identity.

### 8.1. SAN supply và identity impersonation

Nếu requester có thể tự cung cấp SAN hoặc subject cho certificate nhạy cảm, họ có thể yêu cầu identity ngoài phạm vi. Giới hạn requester, template và name constraint; audit mọi SAN khác baseline.

### 8.2. Auto-enrollment

Auto-enrollment giúp vận hành nhưng có thể phân phối certificate rộng nếu group/policy sai. Theo dõi thay đổi group membership, GPO/MDM profile, enrollment scope và số lượng certificate phát hành.

### 8.3. ACME automation

Theo dõi ACME account creation, order, challenge, authorization và certificate issuance. Bảo vệ account key, DNS API token và renewal automation. Phát hiện issuance volume hoặc hostname bất thường.

## 9. Certificate binding và endpoint drift

Certificate có thể được gắn vào load balancer, API gateway, ingress, web server, service mesh hoặc application. Thay binding là thay đổi security-sensitive.

Kiểm tra:

- Listener/hostname binding.
- SNI mapping.
- TLS termination point.
- Backend re-encryption.
- mTLS client CA list.
- Service mesh identity.
- Secret reference.
- Deployment revision.
- Rollback version.
- Endpoint thực tế sau reload.

### 9.1. SNI và multi-tenant listener

Một listener có thể phục vụ nhiều hostname và certificate theo SNI. Kiểm tra mapping hostname-to-certificate, default certificate và behavior khi SNI thiếu hoặc không khớp. Certificate default không nên vô tình phục vụ hostname ngoài scope.

### 9.2. mTLS

Với mTLS, theo dõi cả server certificate và client CA/trust policy. Thay đổi trusted client CA có thể cho phép workload hoặc client mới xác thực. Kiểm tra certificate-to-identity mapping, SPIFFE/SVID hoặc subject mapping theo kiến trúc.

### 9.3. Endpoint drift

So sánh certificate fingerprint thực tế với registry và deployment config. Nếu endpoint trả certificate khác, xác định đó là rollout đang diễn ra, stale cache, load balancer node drift hay unauthorized binding change.

## 10. Giám sát renewal, expiry và revocation

Expiry monitoring giúp tránh outage; revocation monitoring giúp ngăn certificate bị compromise tiếp tục được chấp nhận.

Theo dõi:

- Days to expiry.
- Renewal success/failure.
- Certificate chain validity.
- OCSP/CRL availability.
- Revocation status và timestamp.
- Client revocation checking behavior.
- Renewal identity và automation log.
- Certificate cũ còn được dùng sau rotation.
- Certificate mới chưa được binding.
- Overlap window và rollback.

### 10.1. Renewal failure

Renewal có thể lỗi do DNS challenge, rate limit CA, permission, clock skew hoặc secret hết hạn. Alert đủ sớm để sửa trước expiry. Không tự động gia hạn bằng cách bỏ verification hoặc chấp nhận certificate từ issuer bất kỳ.

### 10.2. Revocation

Khi revoke, xác minh endpoint, client và workload thực sự ngừng chấp nhận certificate. Một số client có thể không kiểm tra revocation hoặc cache OCSP/CRL. Cần kiểm tra behavior thực tế và kế hoạch thu hồi session/credential liên quan.

### 10.3. Emergency revocation

Khi key compromise, cần biết certificate nào dùng key đó, endpoint nào đang bind và client nào tin. Registry nên hỗ trợ tra cứu theo fingerprint, public key hash, serial, issuer và owner để khoanh vùng nhanh.

## 11. Giám sát trust store và certificate distribution

Certificate có thể được phân phối qua:

- OS root store.
- Java/application truststore.
- Container base image.
- Kubernetes secret/config.
- Service mesh control plane.
- MDM/device management.
- Browser policy.
- VPN client profile.
- Application bundle hoặc firmware.

Theo dõi version và digest của trust bundle. Alert khi CA mới được thêm, CA bị xóa, certificate pin thay đổi hoặc distribution target vượt phạm vi.

Không cho một application tự tải trust bundle từ URL chưa xác minh. Trust update cần signature/integrity, version và rollback.

## 12. Certificate Transparency và external observation

CT log cung cấp quan sát độc lập về public certificate issuance. Có thể phát hiện:

- SAN mới ngoài inventory.
- Certificate cho subdomain cũ.
- Issuer không mong đợi.
- Certificate phát hành trong thời gian không có change.
- Certificate wildcard mở rộng scope.
- Certificate lặp lại với key bất thường.

Correlation với DNS ownership, CA audit, certificate registry và change record. CT không bao phủ certificate private/internal và có thể có độ trễ hoặc dữ liệu thiếu theo hệ thống quan sát.

## 13. Phát hiện certificate anomaly

Một số tín hiệu:

- Issuer mới cho production hostname.
- SAN thêm domain ngoài ownership.
- Public key fingerprint thay đổi không có change record.
- Certificate có EKU/key usage khác baseline.
- Certificate lifetime khác policy.
- Wildcard certificate mới.
- Certificate phát hành từ CA không được phê duyệt.
- Enrollment profile cho phép requester rộng hơn.
- Trust store có root/intermediate mới.
- mTLS client CA list thay đổi.
- Certificate binding thay đổi trên load balancer.
- Renewal thất bại lặp lại.
- Revoked certificate vẫn được endpoint phục vụ.
- Signing certificate mới được dùng ngoài release workflow.

### 13.1. Baseline và allowlist

Baseline cần theo service/environment và purpose. Không dùng một allowlist issuer chung cho mọi certificate. Ví dụ, code signing, public TLS và internal mTLS có trust policy khác nhau.

### 13.2. Change correlation

Kết hợp certificate event với deployment, DNS, IAM, secret manager, CA audit và change ticket. Một fingerprint mới sau deployment có approval có thể là expected; cùng fingerprint xuất hiện trên hostname lạ hoặc issuer không rõ cần điều tra.

### 13.3. Anomaly scoring

Có thể chấm điểm theo issuer novelty, SAN expansion, key change, requester identity, endpoint criticality, timing và approval status. Anomaly score hỗ trợ triage nhưng không thay thế xác minh evidence.

## 14. Logging và monitoring event schema

Mỗi event nên có:

- Event type: issue, renew, bind, revoke, trust update.
- Certificate fingerprint và serial.
- Subject/SAN/issuer đã chuẩn hóa.
- Public key fingerprint và algorithm.
- Key usage/EKU.
- Validity interval.
- CA/enrollment profile.
- Requester/approver identity.
- Target endpoint/service.
- Source system và environment.
- Change ticket/reference.
- Timestamp, event ID và result.
- Evidence source và confidence.

Không ghi private key, PFX password, token hoặc secret. Nếu cần liên kết key, dùng key ID hoặc HSM/KMS reference.

## 15. Response khi phát hiện certificate change bất thường

1. Xác định certificate fingerprint, serial, issuer và SAN.
2. Xác định endpoint/service và environment bị ảnh hưởng.
3. Kiểm tra CA audit, requester, approver và enrollment profile.
4. Đối chiếu change ticket, deployment và DNS event.
5. Xác định private key location và khả năng compromise.
6. Tìm certificate khác dùng cùng public key.
7. Kiểm tra endpoint thực tế và trust store client.
8. Cô lập hoặc gỡ binding theo incident/change process.
9. Revoke certificate và xử lý cache/revocation propagation.
10. Rotate/reissue bằng identity và key đã xác minh.
11. Kiểm tra client, workload và integration đã nhận certificate mới.
12. Lưu evidence và cập nhật inventory/baseline.

Không chỉ xóa certificate khỏi một secret store nếu endpoint hoặc client vẫn đang dùng nó. Response cần xử lý cả binding, trust store, session và credential phụ thuộc.

### 15.1. Khi CA bị compromise

Đánh giá toàn bộ certificate do CA/intermediate đó phát hành trong cửa sổ rủi ro. Cần phối hợp trust-store update, revoke/reissue, endpoint binding và client compatibility. Root/CA trust change có thể ảnh hưởng rộng hơn một service.

### 15.2. Khi private key bị compromise

Xác định mọi certificate dùng key, nơi key được lưu, process có quyền đọc và bản sao backup. Revoke/reissue với key mới; kiểm tra log truy cập HSM/KMS/secret store và loại bỏ bản sao không còn cần.

## 16. Governance và change management

Certificate change cần owner, purpose và approval theo mức độ ảnh hưởng.

Change record nên có:

- Certificate/endpoint ID.
- Old/new fingerprint.
- Issuer và SAN trước/sau.
- Key algorithm và usage.
- Target environment.
- Requester và approver.
- Reason/ticket.
- Effective time và rollback.
- Verification evidence.
- Monitoring window.

Tách quyền CA administrator, enrollment requester, key custodian, deployment operator và trust-store administrator khi phù hợp. Không để một principal tự yêu cầu, phê duyệt, ký, triển khai và xóa audit của certificate change.

## 17. Kiểm thử Certificate change monitoring có phạm vi

Các bước kiểm thử:

1. Đối chiếu certificate inventory với CA và cloud manager.
2. So sánh fingerprint endpoint thực tế với baseline.
3. Kiểm tra SAN/issuer/key change alert bằng test certificate.
4. Xác minh CA audit ghi requester và approver.
5. Kiểm tra enrollment policy và SAN supply restriction.
6. Thử trust-store change trong môi trường test.
7. Kiểm tra mTLS client CA update và identity mapping.
8. Xác minh renewal failure alert trước expiry.
9. Thử revoke và xác nhận verifier xử lý đúng.
10. Kiểm tra CT alert cho public domain trong scope.
11. Correlate event với deployment/change ticket.
12. Xác minh không log private key hoặc secret.
13. Kiểm tra response runbook và rollback.
14. Đối chiếu alert với endpoint thật sau thay đổi.

Dùng test CA/key và staging endpoint. Không revoke certificate production hoặc thay trust anchor thật chỉ để kiểm thử.

### 17.1. Negative test

Tạo test certificate với SAN/issuer không được phép hoặc thử bind certificate sai environment. Monitoring cần phát hiện hoặc policy enforcement cần từ chối. Kiểm tra cả event bị từ chối để chứng minh audit có ghi nhận.

### 17.2. Evidence

Lưu certificate metadata, fingerprint, CA event, endpoint observation, trust-store version, change ticket, alert và kết quả verification. Không lưu private key hoặc password vào report.

## 18. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| CA enrollment policy | Requester có thể tự đặt SAN | Cấp certificate cho hostname ngoài quyền |
| DNS API token bị lộ | Domain validation không kiểm soát | Phát hành certificate cho subdomain |
| Trust store update | CA mới được thêm không review | Tin certificate do CA ngoài kiểm soát |
| mTLS client CA change | Trust policy mở rộng | Workload giả mạo service identity |
| Signing key compromise | Key dùng chung hoặc exportable | Ký artifact trái phép |
| Wildcard certificate | Private key phân phối rộng | Chiếm nhiều hostname cùng lúc |
| Load balancer binding | Certificate bị thay không audit | Endpoint dùng identity không mong đợi |
| Revocation gap | Client không kiểm tra revoke | Certificate bị compromise vẫn được chấp nhận |
| Renewal automation | Credential ACME rộng | Issuance hoặc DNS change ngoài scope |
| Legacy trust bundle | CA cũ còn được tin | Trust chain không còn phù hợp |

## 19. Ưu tiên remediation

| Phát hiện | Tác động tiềm tàng | Hướng xử lý |
|---|---|---|
| Certificate mới không change record | Identity hoặc endpoint giả mạo | Xác minh issuer, requester và binding |
| SAN ngoài ownership | Mở rộng identity scope | Revoke/reissue và siết enrollment |
| Private key exportable | Key theft | HSM/KMS, non-exportable key |
| Trust anchor mới không review | Trust expansion | Review, approve và version trust bundle |
| mTLS CA list quá rộng | Service impersonation | Thu hẹp CA và identity mapping |
| Revoked cert vẫn được dùng | Credential compromise kéo dài | Kiểm tra revocation propagation |
| Renewal không monitor | Outage hoặc fallback yếu | Alert sớm và test automation |
| Certificate binding drift | Endpoint identity mismatch | Verify runtime và audit deployment |

Ưu tiên cao với CA, signing key, root/intermediate trust, wildcard certificate, mTLS trust và public production endpoint.

## 20. Ví dụ certificate inventory

~~~yaml
certificate:
  id: cert-api-prod-001
  fingerprint_sha256: example-fingerprint
  serial_number: example-serial
  subject: CN=api.example.com
  san:
    - api.example.com
  issuer: approved-public-ca
  key:
    algorithm: ECDSA
    curve: P-256
    private_key_reference: kms://prod/tls/api-example
    exportable: false
  usage:
    - server_auth
  validity:
    not_before: "2026-11-01T00:00:00Z"
    not_after: "2027-02-01T00:00:00Z"
  binding:
    environment: production
    endpoint: api.example.com:443
    owner: api-platform
  lifecycle:
    state: active
    renewal_method: managed-automation
    review_date: "2026-12-01"
  monitoring:
    issuance_event: required
    fingerprint_drift: alert
    expiry_days_warning: 30
    revocation_check: required
~~~

Inventory chỉ chứa reference đến private key, không chứa key material. Các giá trị fingerprint, serial và thời hạn phải lấy từ certificate thực tế.

## 21. Ví dụ certificate change event

~~~json
{
  "event_type": "certificate.binding.changed",
  "event_id": "cert-event-example-42",
  "timestamp": "2026-11-28T10:15:30Z",
  "actor": "deployment-identity-prod",
  "target": {
    "service": "customer-api",
    "endpoint": "api.example.com:443",
    "environment": "production"
  },
  "certificate": {
    "old_fingerprint": "old-example-fingerprint",
    "new_fingerprint": "new-example-fingerprint",
    "issuer": "approved-public-ca",
    "san": [
      "api.example.com"
    ],
    "key_algorithm": "ECDSA"
  },
  "change": {
    "ticket": "CHG-EXAMPLE-204",
    "approval": "approved",
    "result": "success"
  }
}
~~~

Event thực tế cần được ký hoặc bảo vệ integrity theo hệ thống logging. Không coi trường approval do caller tự gửi là bằng chứng phê duyệt nếu chưa đối chiếu change system.

## 22. Vòng đời Certificate change monitoring

1. **Inventory:** thu thập certificate, key reference, CA, binding và owner.
2. **Baseline:** ghi fingerprint, SAN, issuer, usage và trust chain.
3. **Ingest:** thu CA, ACME, HSM/KMS, registry và endpoint event.
4. **Normalize:** chuẩn hóa fingerprint, serial, SAN và identity.
5. **Correlate:** nối change event với deployment, DNS và approval.
6. **Detect:** cảnh báo issuer/SAN/key/trust drift.
7. **Triage:** xác minh expected hoặc unexpected change.
8. **Respond:** revoke, rotate, reissue và sửa binding nếu cần.
9. **Verify:** kiểm tra endpoint và client trust state.
10. **Review:** cập nhật policy, owner và baseline.

## 23. Checklist Certificate change monitoring

- [ ] Đã inventory certificate theo endpoint, environment và purpose.
- [ ] Đã ghi fingerprint, serial, SAN, issuer và key usage.
- [ ] Private key chỉ được lưu dưới dạng reference trong inventory.
- [ ] Đã inventory root/intermediate CA và trust store.
- [ ] Đã giám sát CA issuance, renewal, reissue và revocation.
- [ ] Đã giám sát enrollment template, requester và SAN supply permission.
- [ ] Đã giám sát ACME account, DNS challenge và automation credential.
- [ ] Đã theo dõi certificate thực tế được endpoint phục vụ.
- [ ] Đã phát hiện issuer, SAN, key algorithm và fingerprint drift.
- [ ] Đã theo dõi mTLS client CA và identity mapping.
- [ ] Đã theo dõi trust-store và CA bundle change.
- [ ] Đã correlation với DNS, deployment và change ticket.
- [ ] Đã cấu hình expiry/renewal failure alert.
- [ ] Đã kiểm tra revocation propagation và verifier behavior.
- [ ] Đã có response cho CA/key compromise.
- [ ] Alert có owner, evidence và confidence.
- [ ] Monitoring không ghi private key hoặc secret.
- [ ] Có test certificate và staging để kiểm thử change detection.
- [ ] Có runbook revoke/reissue/rollback.
- [ ] Inventory và baseline được cập nhật sau change đã duyệt.

## Kết luận

Certificate change monitoring bảo vệ trust chain bằng cách theo dõi certificate, private-key reference, CA, enrollment policy, trust store, endpoint binding và trạng thái xác minh thực tế. Chỉ theo dõi expiry là chưa đủ; cần phát hiện SAN, issuer, key, trust anchor và mTLS policy thay đổi ngoài dự kiến. Kết hợp CA audit, CT, ACME, HSM/KMS, secret manager, cloud control plane và endpoint observation để correlation với owner, deployment và approval. Khi có bất thường, xác định phạm vi certificate/key, revoke hoặc reissue theo quy trình, kiểm tra trust propagation và xác minh endpoint thực tế. Monitoring có inventory, baseline, evidence và response rõ ràng giúp phát hiện sớm việc mở rộng trust hoặc sử dụng certificate trái phép.

