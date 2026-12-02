# External asset monitoring

External asset monitoring là hoạt động liên tục phát hiện, xác minh và theo dõi các tài sản của tổ chức có thể được quan sát hoặc tiếp cận từ bên ngoài trust boundary. Tài sản có thể gồm domain, subdomain, DNS record, public IP, certificate, web application, API, cloud resource, storage endpoint, remote access gateway, SaaS tenant, repository, service của vendor và các hệ thống do bên thứ ba vận hành thay mặt tổ chức.

Attack surface bên ngoài thay đổi nhanh khi có domain mới, deployment, cloud service, certificate, integration, acquisition, vendor hoặc môi trường thử nghiệm được đưa lên Internet. Một tài sản bị bỏ quên có thể không nằm trong CMDB, không có owner, dùng cấu hình cũ hoặc không được giám sát. Attacker có thể tìm thấy tài sản trước đội vận hành, khai thác endpoint cũ, subdomain không còn được quản lý, public storage hoặc dịch vụ quản trị bị expose.

Mục tiêu là xây dựng inventory external có owner và nguồn xác minh, phát hiện thay đổi theo thời gian, phân loại exposure, xác định rủi ro, giao xử lý và xác nhận remediation. Discovery và monitoring phải nằm trong phạm vi được tổ chức sở hữu hoặc được ủy quyền rõ ràng; việc nhìn thấy một hệ thống trên Internet không đồng nghĩa có quyền kiểm thử chủ động hệ thống đó.

## 1. External asset monitoring là gì?

External asset monitoring theo dõi tài sản có thể truy cập từ Internet hoặc từ mạng của đối tác bên ngoài. Nó kết hợp discovery, ownership validation, exposure assessment, change detection, risk triage và remediation tracking.

Một quy trình cần trả lời:

- Tài sản nào đang tồn tại bên ngoài?
- Tài sản thuộc tổ chức, công ty con, vendor hay bên thứ ba nào?
- Domain/IP/service có owner và business purpose không?
- Endpoint đang expose protocol, port, application và data nào?
- Cấu hình, certificate, DNS và cloud exposure có thay đổi không?
- Tài sản mới có nằm trong scope được phê duyệt không?
- Ai xử lý finding và deadline là khi nào?
- Làm sao xác minh tài sản đã được sửa hoặc loại bỏ?

Monitoring không chỉ là quét port định kỳ. Nó cần liên kết asset discovery với business ownership, change management, threat intelligence, vulnerability management và incident response.

## 2. External asset và shadow IT

External asset có thể được tạo bởi nhiều nhóm:

- Hạ tầng production do platform team quản lý.
- Marketing site, microsite, campaign landing page.
- Developer sandbox, staging, demo và temporary environment.
- SaaS tenant, third-party integration và support portal.
- Cloud storage, database, API gateway và serverless endpoint.
- Domain cũ, subdomain legacy và DNS record không còn owner.
- Vendor-managed service hoặc partner-facing portal.
- Repository, package registry và artifact endpoint công khai.

Shadow IT là tài sản hoặc dịch vụ được triển khai ngoài quy trình inventory/approval chính thức. Không phải mọi tài sản chưa có trong CMDB đều độc hại; cần xác minh owner, purpose và authorization trước khi thay đổi hoặc gỡ bỏ.

## 3. Scope, authorization và rules of engagement

Trước khi discovery, xác định:

- Root domain, subdomain, IP range, cloud account và tenant được phép.
- Công ty con, brand, subsidiary và legal entity nằm trong scope.
- Vendor/partner asset được kiểm tra theo hợp đồng hoặc ủy quyền nào.
- Passive discovery và active validation được phép đến mức nào.
- Protocol, rate, time window và source network được phép.
- Những hành động bị cấm như authentication attempt, exploitation, data extraction hoặc denial-of-service.
- Contact, stop condition và quy trình escalation.

Phân biệt tài sản được quan sát thụ động với tài sản được phép probe chủ động. Nếu quyền sở hữu hoặc authorization chưa rõ, ghi asset là unverified và chuyển owner xác nhận; không mở rộng phạm vi dựa trên suy đoán.

## 4. Các lớp external asset

| Lớp | Ví dụ | Câu hỏi cần theo dõi |
|---|---|---|
| Domain/DNS | Root domain, subdomain, zone, record | Ai sở hữu và quản lý DNS? |
| Network | Public IP, ASN, load balancer, firewall | Dịch vụ nào đang lắng nghe? |
| Web/API | Website, API, admin portal, webhook | Authentication và data exposure ra sao? |
| Cloud | Public bucket, VM, database, endpoint | Public access có được chủ ý không? |
| Certificate | TLS certificate, SAN, issuer | Có domain/asset mới hoặc sắp hết hạn? |
| SaaS | Tenant, app integration, support portal | Ai quản trị và scope nào được cấp? |
| Remote access | VPN, SSH gateway, RDP, bastion | Có MFA và source restriction không? |
| Supply chain | Repo, registry, package, artifact | Public data và provenance ra sao? |
| Third party | Vendor portal, managed service | Trust, contract và owner là ai? |

Một domain có thể trỏ tới nhiều cloud service; một public IP có thể host nhiều hostname. Inventory nên biểu diễn quan hệ thay vì coi mỗi kết quả discovery là một tài sản độc lập.

## 5. Asset identity, ownership và attribution

Mỗi asset cần một định danh ổn định hoặc composite key để tránh trùng lặp:

- Asset ID nội bộ.
- Domain/hostname và DNS zone.
- IP/port/protocol hoặc cloud resource ID.
- Certificate fingerprint và SAN.
- Cloud account/project/region.
- SaaS tenant ID hoặc integration ID.
- Owner team, business owner và technical contact.
- Environment, purpose, criticality và data classification.

Attribution có thể dựa trên CMDB, cloud account owner, DNS zone owner, certificate request, repository, deployment metadata, billing tag hoặc xác nhận của team. WHOIS, ASN và DNS chỉ là tín hiệu; không phải lúc nào cũng chứng minh quyền sở hữu hoặc trách nhiệm vận hành.

## 6. Passive discovery và active validation

**Passive discovery** thu thập dữ liệu quan sát được mà không gửi probe trực tiếp tới asset mục tiêu, ví dụ certificate transparency, passive DNS, public cloud metadata đã được phép truy vấn và nguồn inventory nội bộ.

**Active validation** gửi request hoặc probe tới asset trong scope để xác minh trạng thái hiện tại, ví dụ HTTP check, TLS handshake hoặc port scan giới hạn.

| Phương pháp | Lợi ích | Giới hạn |
|---|---|---|
| Passive DNS | Phát hiện hostname và thay đổi record | Có thể stale hoặc thiếu |
| Certificate transparency | Tìm domain/SAN xuất hiện trong certificate | Không chứng minh endpoint còn hoạt động |
| Cloud inventory API | Gắn resource với account/owner | Có thể bỏ sót SaaS hoặc shadow IT |
| DNS zone export | Nguồn authoritative cho zone được quản lý | Không thấy zone bên ngoài |
| HTTP/TLS validation | Xác minh endpoint đang hoạt động | Cần scope và rate limit |
| Port scan được phép | Tìm listener và exposure | Có thể ảnh hưởng thiết bị hoặc bị lọc |

Ưu tiên passive discovery để tìm ứng viên; dùng active validation trong phạm vi đã phê duyệt để xác nhận. Ghi phương pháp và thời điểm quan sát cho mỗi finding.

## 7. Domain, subdomain và DNS monitoring

Domain là gốc của nhiều external asset. Rà soát:

- Root domain và domain phụ theo brand/legal entity.
- Subdomain mới, biến mất hoặc thay đổi record.
- Wildcard DNS và record trỏ tới service không còn quản lý.
- CNAME trỏ tới SaaS/cloud resource đã bị deprovision.
- MX, TXT, SPF, DKIM, DMARC và verification record.
- Nameserver change, zone transfer exposure và registrar lock.
- DNSSEC khi phù hợp với kiến trúc.

Subdomain takeover risk thường xuất hiện khi DNS còn trỏ tới service bên thứ ba đã bị xóa hoặc không còn claim. Xác minh ownership và provider state theo quy trình an toàn; không claim resource của bên khác để thử khai thác.

## 8. Public IP, ASN và network exposure

Theo dõi public IP, ASN, network range, listener, load balancer và remote access endpoint.

Rà soát:

- IP mới được cấp hoặc chuyển sang owner khác.
- Port/service mới xuất hiện ngoài change window.
- Management interface public.
- Database, cache hoặc broker listener public.
- Firewall rule mở rộng source range.
- VPN/bastion endpoint và authentication policy.
- Public IP cũ không còn owner hoặc không còn gắn resource.

IP có thể thay đổi hoặc được chia sẻ bởi cloud provider/CDN. Xác minh asset bằng hostname, certificate, cloud resource ID và service fingerprint; tránh quy kết một IP dùng chung cho sai tổ chức.

## 9. Certificate transparency và TLS asset

Certificate có thể tiết lộ hostname mới hoặc service chưa được inventory.

Theo dõi:

- Certificate mới được cấp và SAN.
- Issuer, serial, fingerprint và expiry.
- Wildcard certificate và phạm vi sử dụng.
- Certificate cho staging/dev xuất hiện công khai.
- Certificate sắp hết hạn hoặc bị thay ngoài change window.
- Private CA hoặc certificate tự ký trên public endpoint.
- Certificate còn tồn tại sau khi domain/service đã nghỉ.

Certificate transparency là nguồn discovery, không phải inventory đầy đủ. Xác minh hostname và endpoint thực tế; certificate có thể được cấp trước khi service hoạt động hoặc tiếp tục tồn tại sau khi service bị gỡ.

## 10. Web application và API exposure

Rà soát:

- Website, admin portal, staging và debug endpoint.
- API base path, version, GraphQL endpoint và documentation.
- Authentication, authorization và tenant isolation.
- Public file upload/download và object storage URL.
- CORS, redirect, security header và rate limit.
- Error page, stack trace, debug console và health endpoint.
- API schema, OpenAPI document và endpoint cũ.
- Webhook receiver và callback.

Không chỉ dựa vào trang chủ hoặc một endpoint. API version cũ và endpoint quản trị có thể vẫn hoạt động dù không còn được liên kết từ giao diện.

## 11. Cloud resource và public exposure

Cloud inventory cần phát hiện:

- Public object storage, snapshot và backup.
- VM/container/service có public IP hoặc public listener.
- Database/cache/search service public.
- Serverless function/API gateway endpoint.
- Public dashboard, notebook hoặc development environment.
- Load balancer listener và backend mapping.
- IAM trust hoặc resource policy cho external principal.
- Cloud asset không có tag/owner.

Public access có thể là chủ ý, ví dụ website hoặc API. Review cần xác định purpose, data classification, authentication, logging và owner trước khi kết luận misconfiguration.

## 12. SaaS tenant và external integration

SaaS tenant có thể được tạo bởi team marketing, sales, HR, support hoặc developer mà central inventory không biết.

Rà soát:

- Tenant/domain được đăng ký bằng email hoặc domain công ty.
- OAuth app, SSO, SCIM và API integration.
- Third-party app được cấp scope đọc/ghi dữ liệu.
- Public share link, guest user và external collaboration.
- Admin/support account và vendor access.
- Webhook destination, signing secret và export.
- Tenant không còn owner hoặc hợp đồng đã kết thúc.

Không cố truy cập tenant của bên thứ ba để xác minh. Dùng admin API, contract inventory, billing owner và xác nhận của team được ủy quyền.

## 13. Repository, registry và public artifact

External asset monitoring cũng cần xem nguồn và artifact có thể truy cập công khai:

- Public source repository và organization.
- Package/container registry và image tag.
- Artifact, release bundle và source map.
- CI badge, build log và deployment metadata.
- Secret hoặc credential vô tình commit.
- Documentation chứa endpoint nội bộ hoặc test account.
- Public bucket chứa backup hoặc export.

Kết hợp secret scanning, repository inventory và provenance. Khi phát hiện secret, xử lý theo incident process: revoke/rotate credential và xác định consumer, không chỉ xóa commit mới.

## 14. Vendor, partner và subsidiary asset

Asset của bên thứ ba có thể xử lý dữ liệu hoặc kết nối tới hệ thống nội bộ.

Rà soát:

- Vendor domain, portal và support gateway.
- Partner API và site-to-site connection.
- Managed service, CDN, WAF và DNS provider.
- Subsidiary domain và cloud account.
- External identity/federation trust.
- Data processor và nơi lưu dữ liệu.
- Hợp đồng, authorization, support window và end date.

Ghi rõ asset do tổ chức sở hữu, asset được quản lý thay mặt tổ chức và asset chỉ có quan hệ nghiệp vụ. Chỉ giám sát/chủ động kiểm tra trong phạm vi hợp đồng hoặc ủy quyền.

## 15. Discovery source và data pipeline

Một pipeline monitoring có thể:

1. Thu thập asset từ nguồn authoritative và passive discovery.
2. Chuẩn hóa domain, IP, certificate, cloud ID và SaaS tenant.
3. Correlate record với owner, environment và purpose.
4. Deduplicate và gắn confidence.
5. So sánh với baseline/last-seen state.
6. Phân loại thay đổi và exposure.
7. Tạo finding/ticket hoặc alert.
8. Theo dõi remediation và xác minh trạng thái mới.

Giữ source, timestamp, collection method và confidence. Không biến dữ liệu passive stale thành kết luận asset đang hoạt động.

## 16. Asset correlation và deduplication

Một hostname có thể xuất hiện trong DNS, certificate, cloud inventory và scanner; một IP có thể được chia sẻ bởi nhiều service. Cần correlation để tránh duplicate và false attribution.

Các tín hiệu:

- DNS A/AAAA/CNAME và nameserver.
- Certificate SAN/fingerprint.
- HTTP response, redirect và server metadata.
- Cloud resource ID, account, region và tag.
- ASN/network ownership.
- Deployment, repository và service catalog.
- Owner confirmation và billing metadata.

Ghi confidence và provenance. Nếu hai nguồn mâu thuẫn, giữ trạng thái unverified và giao owner xác minh thay vì tự hợp nhất.

## 17. Change detection và asset drift

Theo dõi thay đổi:

- Asset mới, mất hoặc đổi owner.
- DNS record, certificate, public IP hoặc port thay đổi.
- Endpoint chuyển từ private sang public.
- Authentication requirement bị bỏ hoặc thay đổi.
- Cloud resource policy/public access thay đổi.
- SaaS integration/permission mới.
- Domain/subdomain trỏ tới provider khác.
- Certificate hết hạn hoặc issuer thay đổi.

Change detection cần baseline theo thời gian và change record. Một thay đổi hợp lệ có thể được triển khai bởi pipeline; một thay đổi ngoài workflow cần xác minh nhanh hơn.

## 18. Subdomain takeover và dangling DNS

Dangling DNS xuất hiện khi record còn trỏ tới service/resource đã bị xóa hoặc chưa được claim. Nếu provider cho phép người khác tạo lại resource cùng hostname, có thể xảy ra takeover.

Kiểm soát:

- Inventory CNAME và provider target.
- Xác minh resource ownership trước khi deprovision.
- Xóa DNS record trước hoặc đồng bộ với việc gỡ service theo quy trình.
- Review record cũ và subdomain không còn owner.
- Alert khi CNAME trỏ tới target không còn tồn tại.
- Không để verification record hoặc wildcard route bị bỏ quên.

Xác minh bằng provider state và owner confirmation. Không claim resource bên thứ ba hoặc tạo nội dung trên hostname không thuộc quyền quản lý để thử nghiệm.

## 19. Public storage và data exposure

Public storage có thể là bucket, blob container, file share, snapshot, backup hoặc static website.

Rà soát:

- Anonymous read/list/write.
- Public ACL, bucket policy và signed URL.
- Backup/snapshot chứa dữ liệu production.
- Directory listing và predictable object key.
- CORS và cross-origin access.
- Retention, lifecycle và deletion.
- Encryption at rest và access log.

Xác định dữ liệu thật có được phép public không. Nếu public access là chủ ý, cần owner, classification, content review và change monitoring.

## 20. External identity và remote access

Theo dõi:

- VPN/ZTNA, bastion và remote desktop gateway.
- Public SSH/RDP hoặc management interface.
- IdP login endpoint và federation metadata.
- Vendor support access.
- OAuth/OIDC redirect endpoint và callback.
- Client certificate và device identity.
- Password reset/recovery endpoint.

Kiểm tra MFA, device posture, source restriction, session lifetime, account lifecycle và audit. Một endpoint public có authentication vẫn cần authorization và rate limit phù hợp.

## 21. Vulnerability intelligence và exposure correlation

External monitoring có thể correlate asset với vulnerability intelligence:

- Product/version đang expose.
- Known exploited vulnerability và advisory.
- Certificate/library/runtime hết hỗ trợ.
- Default configuration hoặc admin endpoint.
- Misconfiguration và public data exposure.
- Exploit evidence hoặc threat activity liên quan.

Không suy luận vulnerability chỉ từ banner/version có thể giả mạo. Xác minh asset/version bằng nguồn nội bộ hoặc phương pháp được phép, rồi ưu tiên theo exposure, asset criticality và exploitability.

## 22. Risk triage và prioritization

Ưu tiên dựa trên:

- Internet exposure và authentication.
- Data classification và business criticality.
- Privilege của endpoint hoặc identity.
- Exploitability và known exploitation.
- Asset owner và confidence.
- Attack path tới internal resource.
- Detection và recovery capability.
- Thời gian asset tồn tại ngoài inventory.

Một public admin portal không owner hoặc public storage chứa backup có thể ưu tiên cao hơn nhiều endpoint public thông thường. Ghi lý do, evidence và confidence cho từng quyết định.

## 23. Alerting và notification

Alert nên có:

- Asset ID và hostname/IP/resource reference.
- Loại thay đổi và thời gian quan sát.
- Source/evidence và confidence.
- Exposure, protocol, port và data classification.
- Owner và contact.
- Expected change hoặc change ticket nếu tìm thấy.
- Severity/risk rationale.
- Hành động tiếp theo và deadline.

Giảm alert fatigue bằng deduplication, suppression có expiry và correlation với change management. Suppression không được che giấu public exposure hoặc asset owner unknown vô thời hạn.

## 24. Ownership validation và response workflow

Khi phát hiện asset mới:

1. Xác định domain/IP/resource và nguồn phát hiện.
2. Correlate với CMDB, cloud account, DNS zone và certificate.
3. Tìm owner từ deployment, repository, billing hoặc service catalog.
4. Gửi yêu cầu xác nhận qua kênh nội bộ.
5. Phân loại owned, managed-by-vendor, partner hoặc unverified.
6. Gán risk và action theo ownership/authorization.
7. Cập nhật inventory và next review.

Không tự thay đổi hoặc tắt asset chưa xác minh owner. Nếu có dấu hiệu compromise nghiêm trọng, escalation theo incident process và rules of engagement.

## 25. Monitoring cadence và coverage

Một mô hình có thể kết hợp:

- Event-driven monitoring cho cloud/IAM/DNS change.
- Daily/weekly passive discovery.
- Scheduled active validation trong scope.
- Monthly review asset owner và exception.
- Quarterly review domain, vendor và external trust.
- Trigger-based review sau deployment, acquisition hoặc incident.

Cadence cần theo criticality và tốc độ thay đổi. Endpoint public critical có thể cần event monitoring; domain legacy có thể review theo chu kỳ dài hơn nhưng phải có owner và expiry.

## 26. False positive, stale data và confidence

Nguồn external có thể trả dữ liệu stale, shared IP, wildcard certificate hoặc hostname không còn hoạt động.

Quản lý:

- Ghi timestamp và source.
- Gắn confidence level.
- Kiểm tra DNS resolution và provider state theo scope.
- Correlate nhiều nguồn.
- Không tự quy ownership chỉ từ ASN hoặc certificate issuer.
- Giữ trạng thái unverified khi chưa đủ evidence.
- Có expiry cho suppression và false-positive decision.

False positive cần được giải quyết bằng evidence và owner review, không xóa khỏi inventory mà không lưu lý do.

## 27. External asset monitoring và incident response

Khi phát hiện asset mới, public exposure hoặc thay đổi đáng ngờ:

1. Xác định asset, owner, scope và thời gian thay đổi.
2. Bảo toàn DNS, certificate, cloud audit, network và web telemetry.
3. Xác minh change record và deployment source.
4. Đánh giá public exposure, data class và attack path.
5. Cô lập hoặc restrict theo runbook nếu được phép và cần thiết.
6. Revoke credential/key nếu có dấu hiệu lộ.
7. Xác định data access và downstream connection.
8. Khôi phục cấu hình từ source đã xác minh.
9. Retest endpoint và xác nhận exposure đã thay đổi.
10. Cập nhật inventory, alert và review trigger.

Không xóa asset hoặc DNS record trước khi bảo toàn evidence và xác định dependency. Việc gỡ vội có thể làm mất dữ liệu điều tra hoặc gây outage.

## 28. Third-party coordination và authorization

Với vendor/partner:

- Xác định asset owner và legal/contract owner.
- Ghi phạm vi giám sát được phép.
- Xác định active testing có được phép không.
- Có contact/escalation và incident notification channel.
- Ghi thời hạn hợp đồng và access expiry.
- Không thu thập dữ liệu hoặc probe ngoài scope.
- Chia sẻ finding qua kênh được phê duyệt.

Một asset có tên thương hiệu của tổ chức không chứng minh tổ chức có quyền vận hành nó. Cần phân biệt domain ownership, DNS control, hosting responsibility và authorization to test.

## 29. Remediation và closure

Remediation có thể gồm:

- Gỡ public exposure hoặc giới hạn listener.
- Disable service hoặc endpoint cũ.
- Sửa DNS/dangling record.
- Bảo vệ storage và backup.
- Bật authentication/MFA/authorization.
- Cập nhật TLS/certificate và key.
- Thu hẹp cloud/IAM policy.
- Rotate/revoke credential.
- Gán owner và đưa asset vào inventory.

Đóng finding khi có evidence sau thay đổi, ví dụ endpoint không còn public, policy đã sửa, certificate hợp lệ hoặc owner đã xác nhận. Cần kiểm tra asset có bị tái tạo bởi automation hay không.

## 30. Inventory cho external asset monitoring

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Asset | Asset ID, type, hostname/IP/resource ID | Nhận diện |
| Ownership | Legal entity, owner team, vendor/partner | Attribution |
| Discovery | Source, method, observed_at, confidence | Nguồn phát hiện |
| Exposure | Public/internal, protocol, port, endpoint | Bề mặt |
| DNS/certificate | Zone, record, SAN, issuer, expiry | Domain identity |
| Cloud/SaaS | Account, tenant, region, provider | Context |
| Data | Classification, purpose, retention | Tác động |
| Identity | AuthN, role, external trust, owner | Access |
| Change | First seen, last seen, change ticket | Drift |
| Risk | Severity, exploitability, blast radius | Ưu tiên |
| Response | Finding, owner, status, deadline | Xử lý |
| Governance | Scope, authorization, exception, expiry | Kiểm soát |
| Evidence | Last validated, test result, review date | Xác minh |

Ví dụ bản ghi:

```yaml
external_asset_id: api-public-orders-01
asset:
  type: web_api
  hostname: api.example.invalid
  environment: production
ownership:
  legal_entity: primary-organization
  owner: orders-platform
discovery:
  sources:
    - approved-cloud-inventory
    - dns-zone-monitor
    - certificate-monitor
  method: passive-plus-authorized-validation
  confidence: confirmed
exposure:
  reachability: public
  protocol: HTTPS
  authentication: required
data:
  classification: confidential-business-data
governance:
  scope_reference: approved-external-monitoring-scope
  last_review: recorded-in-evidence
monitoring:
  dns_change_alert: enabled
  certificate_expiry_alert: enabled
  endpoint_validation: scheduled
```

Các giá trị chỉ minh họa. Không lưu credential, token hoặc payload nhạy cảm trong inventory; chỉ lưu reference và metadata cần thiết.

## 31. Kiểm thử external asset monitoring có phạm vi

Kiểm thử cần xác định root domain, IP range, cloud account, tenant, vendor và phương pháp được phép. Dùng asset canary hoặc endpoint thử nghiệm khi cần.

Kế hoạch nên ghi:

- Domain/IP/resource nằm trong scope.
- Passive source và active validation được phép.
- Rate limit, thời gian và source network.
- Protocol/request type được phép.
- Không brute-force, exploit, authenticate hoặc trích xuất dữ liệu ngoài phép.
- Không claim resource bên thứ ba.
- Điều kiện dừng, owner, rollback và contact.
- Evidence không chứa secret hoặc dữ liệu cá nhân không cần thiết.

Các bước xác minh:

1. So sánh discovery output với inventory authoritative.
2. Kiểm tra normalization, deduplication và ownership correlation.
3. Xác minh asset mới trong sandbox hoặc scope được phép.
4. Kiểm tra alert khi DNS/certificate/public exposure thay đổi.
5. Kiểm tra false positive và stale record handling.
6. Xác minh owner notification và response workflow.
7. Kiểm tra scope enforcement và audit của active validation.
8. Xác nhận remediation được retest và inventory cập nhật.
9. Kiểm tra suppression có owner và expiry.

Không quét Internet ngoài scope, không gửi payload khai thác và không truy cập hệ thống chỉ vì phát hiện hostname hoặc IP có liên quan.

## 32. Metrics và hiệu quả monitoring

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ external asset có owner | Đo attribution |
| Số asset mới chưa xác minh | Theo dõi shadow IT |
| Thời gian từ first-seen tới owner confirmation | Đo response |
| Tỷ lệ public endpoint có authentication và TLS | Đo hardening |
| Số dangling DNS/subdomain chưa xử lý | Theo dõi takeover risk |
| Số public storage exposure | Theo dõi data leak |
| Tỷ lệ asset có last-validated timestamp | Đo freshness |
| Số alert false-positive/stale | Đo signal quality |
| Tỷ lệ finding được retest sau remediation | Đo closure quality |
| Số external trust/exception quá hạn | Theo dõi governance |

Mỗi metric cần định nghĩa scope, mẫu số, source, owner và chu kỳ. Không dùng tổng số asset phát hiện làm chỉ số duy nhất; cần biết bao nhiêu asset được xác minh, có owner và được giám sát.

## 33. Ví dụ thực hành: phát hiện subdomain staging bị bỏ quên

Certificate monitoring phát hiện một subdomain staging mới. Passive DNS cho thấy record CNAME trỏ tới một SaaS hosting target; cloud inventory không có resource tương ứng. Team service catalog chưa ghi owner. Endpoint trả về trang mặc định của provider và không yêu cầu authentication.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Subdomain không có owner | Không ai chịu trách nhiệm | Correlate repository/deployment và xác minh team |
| CNAME trỏ tới target không rõ trạng thái | Dangling DNS/takeover risk | Kiểm tra provider resource ownership |
| Trang mặc định public | Có thể bị claim hoặc dùng sai | Disable mapping sau khi owner xác nhận |
| Không có trong inventory | Monitoring không bao phủ | Thêm asset và owner |
| Không có change record | Khó truy vết nguồn tạo | Kiểm tra DNS/deployment audit |

Nhóm xác minh target đã được deprovision, tìm change record, liên hệ owner và xóa DNS record theo quy trình. Họ thêm monitoring cho dangling CNAME, cập nhật inventory và yêu cầu owner review staging domain trước khi kết thúc campaign. Không thử claim target của bên thứ ba.

Ví dụ cho thấy passive discovery có thể tìm thấy tài sản mà CMDB chưa biết; attribution và authorization cần được xác minh trước remediation.

## 34. Sai lầm thường gặp

- **Coi mọi domain có tên tổ chức là tài sản được phép kiểm thử:** bỏ qua ownership và authorization.
- **Chỉ dựa vào CMDB:** bỏ sót shadow IT và asset bên ngoài.
- **Chỉ dùng active scan:** có thể vượt scope hoặc gây tác động.
- **Coi certificate transparency là inventory đầy đủ:** certificate không chứng minh endpoint đang hoạt động.
- **Gộp shared IP thành một owner:** dễ quy kết sai.
- **Không theo dõi dangling DNS:** subdomain cũ có thể bị takeover.
- **Chỉ kiểm tra website chính:** bỏ sót API, admin, staging và remote access.
- **Không inventory SaaS/vendor:** external trust tồn tại ngoài quản trị.
- **Không gắn first-seen/last-seen:** khó nhận biết asset mới hoặc stale.
- **Đóng finding sau khi xóa DNS mà không kiểm tra dependency:** có thể gây outage.
- **Suppress alert vô thời hạn:** che giấu exposure.
- **Không retest sau remediation:** không biết asset đã thực sự biến mất hoặc được harden.

## 35. Checklist external asset monitoring

- [ ] Scope domain, IP, cloud, SaaS, vendor và active testing được xác định.
- [ ] Asset có owner, legal entity, purpose và environment.
- [ ] Discovery dùng nhiều nguồn authoritative và passive.
- [ ] Active validation chỉ thực hiện trong phạm vi được phép.
- [ ] Domain, subdomain, DNS, certificate và public IP được theo dõi.
- [ ] Web/API, admin endpoint, storage và cloud exposure được kiểm tra.
- [ ] SaaS, vendor, partner và subsidiary trust được inventory.
- [ ] Repository, registry và public artifact được xem xét.
- [ ] Asset correlation có confidence và provenance.
- [ ] Change detection có baseline, first-seen và last-seen.
- [ ] Dangling DNS và subdomain takeover risk được giám sát.
- [ ] Public storage và data exposure có owner/alert.
- [ ] External identity, VPN và remote access được review.
- [ ] Finding được ưu tiên theo exposure, data và attack path.
- [ ] Owner notification, remediation và retest có quy trình.
- [ ] False positive và stale data có expiry/suppression control.
- [ ] Incident response bảo toàn evidence trước khi gỡ asset.
- [ ] Inventory có authorization, evidence, review date và lifecycle.
- [ ] Metrics có scope, source, owner và chu kỳ.
- [ ] Third-party monitoring tuân thủ hợp đồng và ủy quyền.

External asset monitoring giúp tổ chức phát hiện tài sản Internet-facing trước khi chúng trở thành điểm mù trong attack surface. Khi discovery nhiều nguồn được gắn với ownership, authorization, change detection, risk triage, remediation và retest, các domain, endpoint, cloud resource và integration bên ngoài có thể được quản lý theo vòng đời thay vì chỉ được nhìn thấy khi sự cố xảy ra.
