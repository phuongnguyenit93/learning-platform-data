# Data exfiltration path

Data exfiltration path là đường đi mà dữ liệu được lấy ra khỏi ranh giới kiểm soát của tổ chức, từ nguồn ban đầu tới điểm tập kết, kênh truyền và đích nhận cuối cùng. Đường này có thể đi qua một API hợp lệ, tài khoản người dùng bị chiếm, workload cloud, kho lưu trữ công khai, dịch vụ SaaS, email, hệ thống sao lưu hoặc một kết nối outbound mà nhóm vận hành chưa nhận diện. Việc dữ liệu rời khỏi một hệ thống không tự động đồng nghĩa với exfiltration: một luồng xuất dữ liệu có thể là nghiệp vụ hợp lệ nếu có mục đích, chủ thể, phạm vi, phê duyệt và biện pháp bảo vệ phù hợp. Rủi ro xuất hiện khi dữ liệu được truy cập, tập hợp, chuyển giao hoặc lưu trữ ngoài chính sách đã phê duyệt.

Một đường exfiltration thường không phải một request đơn lẻ. Nó có thể gồm nhiều bước: chiếm hoặc lạm dụng danh tính; tìm dữ liệu; mở rộng quyền; tập hợp dữ liệu ở một nơi trung gian; nén hoặc mã hóa; truyền qua một kênh có vẻ bình thường; rồi xóa dấu vết hoặc duy trì quyền truy cập. Một số cuộc tấn công dùng kênh mạng trực tiếp; một số khác lợi dụng tính năng hợp lệ như export, đồng bộ, chia sẻ file, backup, webhook, API token hoặc ứng dụng bên thứ ba. Vì vậy, chỉ chặn một port hoặc chỉ quét malware không đủ để kiểm soát đường rò rỉ.

Trong quản lý attack surface, cần lập bản đồ từ data asset đến destination, xác định principal và service có thể đọc dữ liệu, ghi nhận mọi hop trung gian, đánh giá trust boundary, kiểm soát egress và quyền chia sẻ, giám sát hành vi đọc/tập hợp bất thường, đồng thời có khả năng thu hồi credential và ngăn luồng dữ liệu khi sự cố xảy ra. Cần kết hợp kiểm soát ở nguồn dữ liệu, identity, application, storage, network, endpoint, SaaS và telemetry. Mục tiêu là giảm số đường exfiltration khả thi, làm mỗi đường có chủ sở hữu và giới hạn rõ ràng, phát hiện sớm hành vi khác baseline và bảo toàn bằng chứng khi điều tra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích data exfiltration path và phân biệt với data transfer hợp lệ.
- Mô hình hóa chuỗi nguồn dữ liệu, principal, điểm tập kết, kênh truyền và destination.
- Phân loại dữ liệu và xác định mức tác động khi bị đưa ra ngoài.
- Tìm đường exfiltration qua application/API, cloud storage, identity, endpoint, email, SaaS, backup và CI/CD.
- Nhận diện rủi ro từ credential bị chiếm, quyền quá rộng, public sharing và service integration.
- Xác định trust boundary, data owner và control owner trên từng hop.
- Thiết kế least privilege, export approval, egress policy và data minimization.
- Kết hợp DLP, CASB/SSE, CSPM, SIEM, audit và network telemetry.
- Phát hiện collection, staging, unusual transfer, DNS/HTTPS anomaly và misuse của kênh hợp lệ.
- Xây dựng quy trình containment, scope analysis, recovery và evidence preservation.
- Thiết kế kiểm thử exfiltration có kiểm soát, không truy cập hoặc chuyển dữ liệu thật ngoài phạm vi.
- Duy trì inventory và regression test cho các đường dữ liệu sau mỗi thay đổi hệ thống.

## 1. Khái niệm và phạm vi

### 1.1. Data exfiltration là gì?

Data exfiltration là việc dữ liệu được truy cập và chuyển ra khỏi phạm vi kiểm soát dự kiến mà không có thẩm quyền hoặc không tuân thủ mục đích, phạm vi, thời hạn hay biện pháp bảo vệ đã được phê duyệt. Dữ liệu có thể là:

- Thông tin nhận dạng cá nhân, hồ sơ khách hàng hoặc dữ liệu nhân sự.
- Dữ liệu tài chính, thanh toán, hợp đồng và thông tin kinh doanh.
- Source code, thiết kế, tài liệu nội bộ và intellectual property.
- Credential, API key, token, certificate và secret.
- Database dump, file export, backup, snapshot và object archive.
- Log, trace, telemetry, crash dump và support bundle.
- Cấu hình mạng, kiến trúc hệ thống, asset inventory và thông tin vận hành.
- Dữ liệu mô hình, prompt, tập huấn luyện, embedding hoặc kết quả phân tích.

Exfiltration có thể do attacker bên ngoài, insider, nhà cung cấp, ứng dụng bên thứ ba hoặc workload bị compromise. Nó cũng có thể xuất phát từ cấu hình sai vô tình, ví dụ bucket public, link chia sẻ không hết hạn hoặc backup được đồng bộ sang tài khoản cá nhân.

### 1.2. Phân biệt transfer hợp lệ và exfiltration

Một luồng dữ liệu được phép cần có:

- Mục đích nghiệp vụ cụ thể.
- Data owner và receiving party xác định.
- Principal hoặc service identity được xác minh.
- Phạm vi dữ liệu tối thiểu.
- Destination và kênh được phê duyệt.
- Cơ sở pháp lý/hợp đồng nếu có dữ liệu thuộc diện quản lý.
- Mã hóa, retention và deletion phù hợp.
- Audit, approval và khả năng thu hồi.

Một luồng trở thành rủi ro khi một hoặc nhiều điều kiện trên bị phá vỡ. Ví dụ, nhân viên được quyền export báo cáo cho khách hàng nhưng không được phép tải toàn bộ dữ liệu của các tenant khác; service được quyền gửi hóa đơn sang nhà cung cấp nhưng không được phép gửi credential hoặc database backup.

### 1.3. Exfiltration không chỉ là upload file

Các hình thức thường gặp:

| Hình thức | Ví dụ | Điểm cần kiểm soát |
|---|---|---|
| Bulk export | Tải database hoặc báo cáo lớn | Export permission, approval, volume |
| API extraction | Gọi API liên tục để thu thập record | Scope, rate, object authorization |
| Cloud object copy | Copy object sang bucket/account khác | IAM, bucket policy, audit |
| SaaS sharing | Chia sẻ tài liệu ra external tenant | Sharing policy, OAuth, recipient |
| Email transfer | Gửi attachment hoặc nội dung qua email | DLP, recipient, classification |
| Endpoint copy | Đồng bộ vào USB hoặc personal cloud | Device control, endpoint DLP |
| Backup export | Tải snapshot hoặc archive | Backup access, encryption, retention |
| Log/trace leakage | Đưa payload hoặc token vào telemetry | Redaction, access, retention |
| Service integration | Dùng webhook hoặc connector ngoài | Egress, scopes, vendor review |
| Covert channel | Lạm dụng DNS hoặc giao thức khác | Egress baseline, protocol analytics |

## 2. Mô hình đường exfiltration

### 2.1. Các giai đoạn

Một đường exfiltration có thể gồm các giai đoạn sau:

1. **Initial access** — attacker có quyền truy cập ban đầu qua phishing, credential reuse, vulnerability, compromised endpoint hoặc workload.
2. **Identity abuse** — sử dụng session, token, service account hoặc role đã bị chiếm.
3. **Discovery** — xác định data store, API, tenant, bucket, database, backup và quyền hiện có.
4. **Privilege expansion** — lợi dụng permission quá rộng, trust relationship hoặc role assignment sai.
5. **Collection** — đọc, query, export hoặc đồng bộ dữ liệu từ nhiều nguồn.
6. **Staging** — tập hợp dữ liệu vào temporary storage, archive, cache hoặc một service trung gian.
7. **Transport** — truyền qua HTTPS, email, file sharing, object storage, API, DNS hoặc giao thức khác.
8. **Destination** — đưa dữ liệu tới account, domain, tenant, storage hoặc thiết bị ngoài kiểm soát.
9. **Concealment/persistence** — xóa file tạm, sửa log, tạo token mới hoặc duy trì quyền để tiếp tục thu thập.

Không phải sự cố nào cũng có đủ các giai đoạn. Một bucket public có thể làm dữ liệu bị truy cập trực tiếp mà không cần staging; một API key bị lộ có thể cho phép tải dữ liệu ngay.

### 2.2. Sơ đồ tổng quan

~~~mermaid
flowchart LR
    A[Compromised identity or workload] --> B[Discovery and authorization abuse]
    B --> C[Data source: DB, files, SaaS]
    C --> D[Collection and staging]
    D --> E[Outbound channel]
    E --> F[External destination]
    G[Identity and access controls] -.-> B
    H[Data classification and DLP] -.-> C
    I[Egress and network policy] -.-> E
    J[Audit and detection] -.-> D
    J -.-> E
    J -.-> F
~~~

Sơ đồ chỉ là mô hình khái niệm. Khi lập bản đồ thực tế, thay các node bằng service, account, storage, endpoint, network zone và destination cụ thể; ghi cả luồng đồng bộ và bất đồng bộ.

### 2.3. Data exfiltration graph

Một graph hữu ích có ít nhất năm loại node:

- **Data asset:** database, table, object, file share, document, backup.
- **Principal:** human user, service account, workload identity, OAuth app.
- **Processing/staging:** query service, report generator, export job, cache, archive.
- **Channel:** API, HTTPS, email, broker, file sync, removable media.
- **Destination:** approved partner, external SaaS tenant, public bucket, personal account, unknown host.

Edge mô tả quan hệ như reads, exports, copies, shares, publishes, syncs hoặc downloads. Mỗi edge cần có permission, data classification, owner, purpose, volume baseline và audit source.

### 2.4. Trust boundary

Đánh dấu các ranh giới khi dữ liệu:

- Rời khỏi application hoặc tenant.
- Chuyển từ production sang non-production.
- Từ private network sang public internet.
- Từ organization tenant sang external SaaS tenant.
- Từ database sang analytics hoặc observability.
- Từ workload sang cloud control plane.
- Từ backup system sang archive hoặc vendor.
- Từ managed endpoint sang removable media/personal device.
- Từ một jurisdiction/region sang vùng khác.

Mỗi lần vượt boundary cần xác định policy áp dụng, data owner, receiving party và evidence.

## 3. Phân loại dữ liệu và xác định blast radius

Không thể ưu tiên bảo vệ nếu không biết dữ liệu nào có giá trị và tác động gì khi bị lộ.

### 3.1. Data classification

Một taxonomy mẫu:

| Mức | Mô tả | Ví dụ | Yêu cầu thường gặp |
|---|---|---|---|
| Public | Được phép công khai | Nội dung marketing đã duyệt | Integrity và publication approval |
| Internal | Dùng trong tổ chức | Tài liệu quy trình nội bộ | Authenticated access |
| Confidential | Có thể gây thiệt hại nếu lộ | Hợp đồng, dữ liệu khách hàng | Least privilege, encryption, audit |
| Restricted | Tác động rất cao hoặc chịu quản lý chặt | Credential, payment data, sensitive personal data | Strong identity, strict access, monitored export |

Tên mức phân loại có thể khác nhau giữa các tổ chức. Điều quan trọng là định nghĩa rõ tiêu chí, owner, handling rule và nơi áp dụng.

### 3.2. Xác định data owner và custodian

- Data owner quyết định mục đích sử dụng, mức phân loại và người nhận hợp lệ.
- Data custodian vận hành storage, backup, access policy và retention.
- Application owner chịu trách nhiệm code path, API và export function.
- Identity owner quản lý principal, role, token và federation.
- Network/security owner quản lý egress, gateway và monitoring.
- Vendor owner quản lý hợp đồng, integration và subprocessor.

Không mặc định người quản trị database là người có quyền phê duyệt mọi hoạt động export. Phân tách technical administration và data approval.

### 3.3. Đánh giá tác động

Xem xét:

- Số record, kích thước và số loại dữ liệu.
- Số cá nhân, khách hàng, tenant hoặc business unit bị ảnh hưởng.
- Credential có thể giúp mở rộng quyền hay không.
- Dữ liệu có thể dùng để fraud, impersonation hoặc cạnh tranh không.
- Yêu cầu thông báo sự cố hoặc nghĩa vụ hợp đồng.
- Khả năng dữ liệu được sao chép và lưu lại ở nhiều nơi.
- Khả năng thu hồi, xóa hoặc hạn chế sử dụng dữ liệu đã rò rỉ.

### 3.4. Ưu tiên đường exfiltration

Có thể dùng mô hình định tính:

**Priority = Data impact × Exposure × Access ease × Detection gap**

Chấm mỗi thành phần theo thang nội bộ, ví dụ 1–5. Đây là công cụ sắp thứ tự review, không phải công thức xác suất hay thay thế risk assessment chính thức. Đường tới dữ liệu restricted, có public exposure, quyền rộng và audit yếu cần được ưu tiên.

## 4. Lập inventory nguồn dữ liệu và điểm đọc

### 4.1. Data source inventory

Bao gồm:

- Primary database và read replica.
- Data warehouse, lake và analytics platform.
- Object storage, file share và document management.
- Search index, cache và in-memory store.
- Backup, snapshot, archive và disaster recovery copy.
- Source repository, artifact registry và package store.
- Identity directory và secret manager.
- SaaS application và collaboration platform.
- Logs, metrics, traces, crash dump và support bundle.
- Endpoint local storage và mobile application cache.

Một data store có thể được nhân bản hoặc export tự động. Inventory phải theo dõi cả bản sao và derived dataset, không chỉ nguồn chính.

### 4.2. Read path inventory

Với mỗi nguồn, ghi:

| Trường | Câu hỏi |
|---|---|
| Asset ID | Tên định danh ổn định của data asset? |
| Owner | Ai chịu trách nhiệm nội dung? |
| Classification | Dữ liệu thuộc mức nào? |
| Read principals | Ai hoặc service nào có thể đọc? |
| Read interfaces | API, SQL, console, export, sync hay file access? |
| Scope | Một record, tenant, collection hay toàn bộ store? |
| Query controls | Row-level/column-level security, filter, limit? |
| Copy paths | Snapshot, replica, cache, export, backup? |
| Audit | Có log read/export/download không? |
| Retention | Bản sao tồn tại bao lâu? |

### 4.3. API và bulk read

API có thể trở thành đường exfiltration ngay cả khi không có chức năng download. Một caller có thể phân trang, query theo nhiều filter hoặc gọi endpoint lặp lại.

Kiểm soát cần gồm:

- Object-level authorization ở mỗi request.
- Tenant binding lấy từ identity đã xác minh.
- Scope theo action và field.
- Pagination và query cost limit.
- Rate limit theo principal, tenant và data asset.
- Bulk export riêng với approval và audit.
- Phát hiện truy cập tuần tự bất thường.
- Không cho client tùy ý mở rộng filter để đọc toàn bộ dataset.

Rate limit không thay authorization. Một attacker có thể thu thập chậm để tránh threshold; cần baseline dài hạn và correlation nhiều request.

## 5. Exfiltration qua identity và credential

### 5.1. Credential bị chiếm

Các nguồn thường gặp:

- Phishing và session theft.
- Password reuse hoặc weak password.
- Token trong browser storage, log hoặc URL.
- API key trong repository, image hoặc CI variable.
- SSH key/private key bị sao chép.
- OAuth refresh token bị lộ.
- Service account có secret dài hạn.
- Workload identity bị lợi dụng qua SSRF hoặc runtime compromise.

Một credential hợp lệ có thể khiến hoạt động exfiltration trông giống truy cập bình thường. Vì vậy, phát hiện cần kết hợp principal, device, workload, data access pattern, destination và business context.

### 5.2. Least privilege

Cấp quyền theo:

- Principal cụ thể.
- Data asset cụ thể.
- Action cụ thể.
- Field hoặc row scope.
- Tenant/environment.
- Purpose và thời hạn.
- Context như device posture hoặc approval.

Không dùng một service account có quyền đọc toàn bộ database cho nhiều ứng dụng. Không cho report generator quyền truy cập raw credential hoặc bảng không phục vụ báo cáo.

### 5.3. Privileged access và JIT

Quyền export dữ liệu lớn hoặc đọc restricted data có thể cần just-in-time access. Quy trình cần có request, purpose, data scope, approver, expiry và audit. Người yêu cầu không tự phê duyệt quyền của mình. Khi công việc kết thúc, revoke role/session/token và xác minh quyền đã hết hiệu lực.

### 5.4. OAuth application và delegated access

OAuth app có thể đọc hoặc đồng bộ dữ liệu qua API thay mặt user hoặc tenant. Rà soát:

- App publisher và owner.
- Requested scopes và actual granted scopes.
- Admin consent và user consent.
- Token lifetime và refresh token policy.
- Data access và sharing behavior.
- External tenant/recipient.
- App installation và removal audit.
- Vendor/subprocessor và retention.

Không chấp nhận scope rộng như đọc mọi file hoặc mọi mailbox nếu use case chỉ cần một thư mục hoặc một mailbox. Review định kỳ app không còn owner hoặc không còn sử dụng.

## 6. Exfiltration qua application và API

### 6.1. Application export feature

Export feature hợp lệ có thể bị lạm dụng khi:

- User có thể export nhiều tenant.
- Backend không kiểm tra object ownership.
- Export job chạy bằng service account quá rộng.
- Job lưu file ở public object storage.
- Download link không hết hạn.
- Link có thể được chuyển tiếp.
- File tạm không bị xóa.
- Không ghi audit hoặc không có approval.
- Export có thể được gọi qua API ngoài UI.

Thiết kế export flow cần tách quyền request, approve, generate, download và share.

### 6.2. Kiểm soát export

- Kiểm tra data owner và business purpose.
- Giới hạn record, field, tenant và thời gian.
- Áp dụng approval theo classification/volume.
- Dùng job identity có scope tối thiểu.
- Mã hóa file khi lưu và khi truyền.
- Tạo signed URL ngắn hạn, audience/recipient phù hợp.
- Không dùng public bucket.
- Watermark hoặc record export metadata khi cần.
- Xóa file tạm theo retention.
- Ghi audit từ request tới download và expiry.

### 6.3. GraphQL, search và reporting API

Endpoint tổng hợp có thể cho phép query nhiều nguồn. Kiểm tra resolver, field-level authorization, query depth/cost, pagination và tenant scope. Không dựa vào việc frontend ẩn field. Với reporting, ưu tiên materialized view hoặc dataset đã giảm dữ liệu nhạy cảm thay vì cấp quyền raw database.

### 6.4. Webhook và callback

Webhook outbound có thể chuyển dữ liệu tới endpoint do caller cấu hình. Chỉ cho phép destination đã được phê duyệt; validate domain và resolve IP theo policy; xử lý redirect; không cho destination trỏ tới metadata hoặc private service. Giới hạn payload và redaction. Webhook inbound cũng cần signature verification để ngăn giả mạo trigger data export.

## 7. Exfiltration qua cloud và object storage

### 7.1. Public exposure

Các lỗi phổ biến:

- Bucket/container public do ACL hoặc policy.
- Object được chia sẻ bằng link không expiry.
- Cross-account policy quá rộng.
- Snapshot hoặc backup được copy sang account ngoài.
- CDN origin hoặc static hosting để lộ object.
- Access point có policy không đồng bộ với bucket.
- Storage key hoặc SAS token có quyền rộng.

### 7.2. Kiểm soát storage

- Block public access theo baseline, ngoại trừ exception có phê duyệt.
- Dùng private endpoint và network policy khi phù hợp.
- IAM theo principal, prefix, bucket và action.
- Tách read, write, list, delete và policy administration.
- Tắt ACL nếu nền tảng hỗ trợ policy-based access an toàn hơn.
- Mã hóa at rest với key ownership rõ.
- Audit object read, download, policy change và sharing.
- Dùng lifecycle để xóa object tạm.
- Phát hiện cross-account replication hoặc copy bất thường.
- Review signed URL, SAS và pre-signed request lifetime.

### 7.3. Cloud account và organization boundary

Một service có thể copy data sang bucket khác trong cùng cloud provider. Kiểm soát cần xét account, subscription, project, organization, region và owner. Không chỉ kiểm tra public internet exposure. Cross-account trust, replication role và data transfer service đều là đường exfiltration cần inventory.

### 7.4. Snapshot và backup

Backup thường chứa dữ liệu đầy đủ và ít được truy cập thường xuyên. Rà soát quyền snapshot create/share/copy/restore, encryption key, cross-region replication, backup vault, retention lock và access log. Tách quyền vận hành backup khỏi quyền đọc nội dung backup. Không coi immutable backup là bí mật nếu nhiều principal có thể tải hoặc restore nó.

## 8. Exfiltration qua network và egress

### 8.1. Egress path

Egress là traffic rời khỏi workload, network zone hoặc tổ chức. Mỗi workload cần có danh sách dependency và destination hợp lệ. Egress unrestricted cho phép service bị compromise gửi dữ liệu tới host không được biết trước.

Rà soát:

- Public internet egress.
- NAT gateway và firewall.
- HTTP/HTTPS proxy.
- DNS resolver và outbound DNS.
- Service mesh egress gateway.
- Cloud NAT, transit gateway và peering.
- VPN và private connectivity.
- SMTP relay.
- File transfer service.
- Remote support/tunnel.
- SaaS/API integration.

### 8.2. Egress controls

- Default-deny egress ở workload/segment phù hợp.
- Allowlist destination theo service, domain, port và purpose.
- Dùng proxy/gateway có authentication và logging.
- Chặn protocol không cần thiết.
- Giới hạn DNS resolver và theo dõi domain mới.
- Áp data-aware inspection khi hợp pháp và khả thi.
- Phân biệt production, staging và developer egress.
- Có exception owner, expiry và review.
- Theo dõi volume, destination novelty và unusual time.
- Tránh allowlist quá rộng như mọi domain của một cloud provider nếu chỉ cần một API cụ thể.

Egress policy phải cân bằng bảo mật và hoạt động. Một thay đổi allowlist có thể ảnh hưởng dependency hợp lệ; thử nghiệm trong môi trường phù hợp và theo dõi false positive.

### 8.3. HTTPS và TLS

HTTPS là kênh hợp lệ cho nhiều dịch vụ, do đó chỉ nhìn port 443 không phân biệt được transfer tốt và xấu. Có thể dùng proxy telemetry, destination reputation, identity, SNI/hostname khi phù hợp, request metadata, volume và DLP ở endpoint/application. TLS inspection có tác động tới privacy, certificate pinning và bảo mật; chỉ triển khai theo policy, pháp luật và kiến trúc được duyệt.

### 8.4. DNS và covert channel

DNS cần thiết cho vận hành nhưng cũng có thể bị lạm dụng làm kênh truyền dữ liệu. Dấu hiệu có thể gồm query volume bất thường, domain entropy cao, label dài, NXDOMAIN tăng hoặc một workload truy vấn domain hiếm. Không nên kết luận exfiltration chỉ từ một chỉ số; kết hợp asset owner, process, DNS resolver log, endpoint telemetry và threat intelligence.

### 8.5. Network segmentation

Tách data store, management plane, user-facing service, backup và external integration. Hạn chế service nào có thể kết nối tới data source và egress gateway. Segmentation giảm đường đi nhưng không thay authorization, encryption hoặc data classification.

## 9. Exfiltration qua email, collaboration và SaaS

### 9.1. Email

Email có thể chuyển file ra ngoài qua attachment, link cloud, forwarding rule hoặc mailbox delegation. Rà soát:

- External recipient và domain policy.
- Auto-forwarding rule.
- Mailbox delegate và shared mailbox.
- OAuth app có quyền đọc mailbox.
- Attachment size/type và DLP.
- Link sharing và expiry.
- Bulk download hoặc mailbox export.
- Admin eDiscovery/export access.

### 9.2. Collaboration và file sharing

Các nền tảng collaboration có thể chia sẻ nội dung qua link, guest account, external workspace, sync client và app integration. Kiểm soát:

- External sharing default.
- Anonymous link policy.
- Guest invitation và expiry.
- Domain allow/block list.
- Download/sync restrictions.
- Sensitivity label và DLP.
- App consent và connector scope.
- Audit share, download, sync và permission change.
- Review external collaborator không còn cần truy cập.

### 9.3. SaaS connector và third-party app

Connector có thể đồng bộ dữ liệu từ nhiều hệ thống. Đánh giá vendor, publisher, scopes, data location, retention, subprocessor, incident response và deletion. Dùng allowlist app, admin consent workflow và periodic access review. Khi connector không còn owner, revoke consent/token và xác minh dữ liệu đã được xóa theo thỏa thuận.

### 9.4. Browser và endpoint sync

Browser extension, desktop sync client và mobile app có thể tải dữ liệu xuống endpoint. Quản lý extension, device posture, local cache, clipboard, print, screen capture và offline storage theo risk. Không cho thiết bị unmanaged truy cập restricted data nếu policy không cho phép.

## 10. Exfiltration qua endpoint và thiết bị vật lý

### 10.1. Local copy

Một user hoặc process có thể tải dữ liệu xuống Downloads, temp directory, local database, browser cache hoặc removable drive. Rà soát endpoint DLP, device management, disk encryption, EDR và local admin.

### 10.2. Removable media

USB và removable media có thể tạo đường rò rỉ hoặc lây nhiễm. Chính sách có thể gồm block-by-default, allowlist thiết bị được mã hóa, read-only mode, approval, device ID và audit. Exception cần có owner, expiry và business purpose.

### 10.3. Printing, clipboard và screen capture

Các đường này khó quan sát hoàn toàn bằng network telemetry. Cần sensitivity label, endpoint control, watermarking, access policy, user awareness và quy trình xử lý tài liệu. Chọn biện pháp tương xứng với dữ liệu; không mặc định mọi loại dữ liệu cần cùng mức giám sát.

### 10.4. Mobile device

Kiểm soát managed/unmanaged device, app protection, local backup, offline cache, copy/paste sang app cá nhân và remote wipe. Dữ liệu restricted nên có chính sách download và retention riêng.

## 11. Exfiltration qua backup, logs và observability

### 11.1. Backup và archive

Backup có thể chứa database dump, credential, file đính kèm và dữ liệu đã xóa khỏi hệ thống chính. Các bản sao có thể được giữ lâu hơn retention của nguồn. Rà soát backup operator, restore operator, archive tier, replication và vendor access.

### 11.2. Logs và traces

Log thường bị xem là dữ liệu vận hành nhưng có thể chứa:

- Authorization header hoặc session token.
- Query string có PII.
- Request/response body.
- SQL parameter.
- Email, phone hoặc customer identifier.
- Secret trong exception hoặc debug output.
- Nội dung file hoặc prompt.
- Internal hostname, IP và architecture metadata.

Áp dụng structured logging, redaction trước khi ghi, allowlist field, sampling và access control. Không dựa vào redact sau khi log đã được gửi tới hệ thống ngoài.

### 11.3. Telemetry pipeline

Telemetry có thể được gửi tới SaaS vendor hoặc nhiều workspace. Kiểm tra endpoint, data residency, tenant, API key, retention, subprocessor và quyền support. Tách security audit khỏi telemetry analytics nếu cần bảo vệ integrity và access.

### 11.4. Crash dump và support bundle

Crash dump có thể chứa memory, token hoặc payload. Support bundle cần được tạo có chọn lọc, redacted, mã hóa và chia sẻ qua kênh có expiry. Tránh tự động gửi bundle đầy đủ tới vendor mà không review data content và contract.

## 12. Exfiltration qua CI/CD và software supply chain

### 12.1. Pipeline identity

Build agent có thể có quyền đọc repository, artifact, secret và production environment. Nếu job chạy code không tin cậy nhưng nhận credential mạnh, attacker có thể dùng pipeline làm đường lấy secret hoặc dữ liệu.

Kiểm soát:

- Tách build/test/deploy/signing identity.
- Không cấp production secret cho pull request không tin cậy.
- Dùng short-lived workload identity.
- Protected environment và approval.
- Runner isolation và ephemeral runner khi phù hợp.
- Artifact access policy.
- Secret masking không thay thế việc không cấp secret.
- Audit artifact download và secret access.

### 12.2. Artifact và package registry

Rà soát quyền pull/export package, container image, source archive, debug symbol và build artifact. Một artifact có thể chứa file cấu hình, embedded key hoặc test data. Dùng access control, provenance, scanning và retention.

### 12.3. Repository và code search

Source code có thể chứa sample data, test fixture, credential, internal endpoint và schema nhạy cảm. Áp repository access theo team, branch protection, secret scanning và review lịch sử. Khi secret bị commit, xóa khỏi head không thu hồi secret đã bị lộ; phải rotate và đánh giá clone/fork/cache.

## 13. Các attack path mẫu

### 13.1. Tài khoản người dùng bị chiếm → SaaS export

1. Attacker chiếm session hoặc OAuth token.
2. Token có scope rộng cho phép đọc tài liệu.
3. Attacker tìm workspace và folder có dữ liệu confidential.
4. Tải dữ liệu hoặc tạo external sharing link.
5. Dữ liệu được đồng bộ sang tenant ngoài.

Điểm kiểm soát: phishing-resistant MFA, session protection, OAuth scope review, external sharing restriction, download telemetry, DLP và token revocation.

### 13.2. Workload bị compromise → cloud object storage

1. Application vulnerability cho phép thực thi code trong workload.
2. Workload identity có quyền list/read toàn bộ bucket.
3. Attacker dùng identity của workload để truy vấn object.
4. Dữ liệu được copy sang destination ngoài organization.
5. Outbound traffic đi qua HTTPS hợp lệ.

Điểm kiểm soát: workload identity per-service, bucket/prefix scope, object read audit, egress policy, anomaly detection và incident revoke.

### 13.3. Public export link → external download

1. User được phép tạo report.
2. Export job tạo file ở storage.
3. Signed URL không expiry hoặc có scope quá rộng.
4. Link được chia sẻ hoặc bị log lộ.
5. Người không có quyền tải file.

Điểm kiểm soát: short-lived URL, recipient binding khi khả thi, least privilege, encryption, download audit, deletion và link revocation.

### 13.4. Backup operator → snapshot copy

1. Principal có quyền quản lý backup.
2. Quyền đó bao gồm đọc, copy và chia sẻ snapshot.
3. Snapshot chứa toàn bộ dữ liệu production.
4. Snapshot được copy sang account ngoài.
5. Không có audit object-level hoặc alert cross-account.

Điểm kiểm soát: tách backup administration và data access, vault lock, cross-account policy, encryption key separation, audit snapshot copy và dual approval.

### 13.5. CI runner → secret → data store

1. Pull request không tin cậy chạy trong runner có quyền đọc secret.
2. Secret được dùng để gọi database hoặc storage.
3. Runner bị lợi dụng để truy cập dữ liệu.
4. Dữ liệu đi ra qua pipeline log/artifact hoặc outbound connection.

Điểm kiểm soát: ephemeral runner, untrusted job isolation, OIDC federation, no production secret in PR context, egress restrictions và artifact audit.

### 13.6. Log pipeline → third-party observability

1. Application log toàn bộ request header.
2. Token hoặc PII được ghi vào log.
3. Agent gửi log tới SaaS workspace.
4. Người dùng vendor hoặc workspace khác có thể xem dữ liệu.
5. Dữ liệu tồn tại lâu hơn retention nguồn.

Điểm kiểm soát: redact tại source, schema allowlist, vendor review, workspace access, retention và deletion verification.

## 14. Phòng ngừa: kiểm soát nhiều lớp

### 14.1. Data-layer controls

- Row-level và column-level security.
- Field masking/tokenization.
- Database views cho reporting.
- Read replica riêng với scope giới hạn.
- Export quota và approval.
- Query audit và anomaly detection.
- Encryption at rest và key separation.
- Data retention và deletion.
- Classification metadata được gắn với asset.

### 14.2. Identity controls

- MFA và phishing-resistant authentication cho quyền nhạy cảm.
- Least privilege và separation of duties.
- JIT/PAM cho bulk export và admin read.
- Short-lived token và workload identity.
- OAuth consent review.
- Session revoke và credential rotation.
- Periodic access review.
- Không dùng shared account.

### 14.3. Application controls

- Server-side authorization tại mỗi API.
- Tenant/object ownership validation.
- Rate limit và query cost limit.
- Export workflow có approval.
- Signed link ngắn hạn.
- Input validation và SSRF protection.
- Data minimization.
- Idempotency và audit.
- Không expose debug/export endpoint không cần thiết.

### 14.4. Storage và cloud controls

- Private-by-default.
- Block public access.
- IAM theo bucket/prefix/object/action.
- Cross-account access review.
- Snapshot/backup policy.
- Key ownership và encryption.
- Object-level audit.
- Lifecycle và temporary file cleanup.
- CSPM/configuration drift monitoring.

### 14.5. Network và egress controls

- Default-deny egress theo risk.
- Proxy/egress gateway.
- Domain/service allowlist.
- DNS logging và anomaly detection.
- Network segmentation.
- Block unnecessary protocols.
- Rate/volume baseline.
- External destination inventory.
- Exception expiry.

### 14.6. Endpoint và SaaS controls

- Managed device requirement.
- Endpoint DLP/EDR.
- Removable media policy.
- Browser extension governance.
- SaaS sharing restriction.
- CASB/SSE visibility.
- OAuth app governance.
- External collaborator review.
- Local disk encryption và remote wipe.

## 15. Detection và telemetry

Không có một chỉ báo đơn lẻ nào chứng minh exfiltration. Cần kết hợp identity, data access, endpoint, application, storage, DNS, proxy, firewall và SaaS audit.

### 15.1. Data access signals

- Principal đọc dữ liệu ngoài nhiệm vụ.
- Tăng đột biến record hoặc object được truy cập.
- Nhiều tenant hoặc partition được đọc trong thời gian ngắn.
- Query có pattern tuần tự bất thường.
- Export lớn ngoài business hour.
- User tải nhiều file mà trước đó không truy cập.
- Service account truy cập bảng hoặc bucket mới.
- Read access sau khi role vừa được nâng.

### 15.2. Staging signals

- Archive hoặc temporary file lớn xuất hiện ở path bất thường.
- Nhiều object được copy sang một bucket trung gian.
- Export job tạo volume vượt baseline.
- Data warehouse query tạo dataset mới ngoài lịch.
- File tạm không được xóa theo retention.
- Một service đọc từ nhiều nguồn rồi ghi vào destination ít dùng.

### 15.3. Egress signals

- Destination mới hoặc domain hiếm.
- Outbound byte volume tăng mạnh.
- Một workload gửi dữ liệu vào thời điểm bất thường.
- DNS query entropy/volume bất thường.
- TLS connection tới endpoint không nằm trong dependency inventory.
- SMTP hoặc file transfer bất thường.
- Cross-region/cross-account transfer tăng.
- SaaS external sharing hoặc download tăng.

### 15.4. Identity signals

- Login từ device/location mới trước bulk export.
- OAuth consent scope rộng mới được cấp.
- Service account token được dùng từ workload khác.
- Refresh token tồn tại sau khi user rời tổ chức.
- Role/permission thay đổi ngay trước data collection.
- MFA reset hoặc recovery bất thường.
- New API key hoặc access key tạo trước egress spike.

### 15.5. Audit fields

Nên ghi:

- Event ID và timestamp đồng bộ.
- Actor/principal và principal type.
- Source asset/workload/device.
- Data asset, tenant và classification.
- Action: read, list, query, export, copy, share, download.
- Record/object count và byte count khi phù hợp.
- Destination/service/recipient.
- Approval/ticket/purpose.
- Policy decision và result.
- Request/correlation/trace ID.
- Egress metadata và network zone.
- Credential/key ID reference, không ghi secret.

### 15.6. Correlation

Ví dụ một detection rule logic:

- Cùng principal vừa có login bất thường,
- sau đó đọc nhiều object hoặc nhiều tenant,
- tiếp theo tạo export/archive,
- rồi gửi outbound tới destination mới.

Một chuỗi event liên kết thường có giá trị hơn threshold byte đơn lẻ. Cần baseline theo role, workload, business calendar và data class để giảm false positive.

## 16. DLP, CASB, CSPM và giới hạn của công cụ

### 16.1. DLP

Data Loss Prevention có thể phát hiện hoặc chặn dữ liệu dựa trên classification, pattern, label, destination và context. DLP có thể hoạt động ở endpoint, email, web, SaaS hoặc storage.

Giới hạn:

- Mã hóa, nén và custom format có thể làm nội dung khó phân tích.
- False positive có thể cản trở nghiệp vụ.
- DLP không biết mọi business purpose.
- Dữ liệu có thể rời hệ thống qua kênh không được tích hợp.
- Policy có thể bị bypass nếu service account hoặc API không được giám sát.

### 16.2. CASB/SSE

CASB hoặc Security Service Edge có thể cung cấp visibility và policy cho SaaS, user activity, app discovery và external sharing. Cần tích hợp với identity, tenant context, DLP và vendor governance.

### 16.3. CSPM/CNAPP

Cloud Security Posture Management và nền tảng cloud-native security có thể phát hiện public bucket, permissive IAM, exposed snapshot, cross-account trust và configuration drift. Kết quả cần được map về owner và data classification để ưu tiên đúng.

### 16.4. SIEM/XDR

SIEM liên kết event từ identity, endpoint, network, storage và SaaS. XDR/EDR cung cấp telemetry process/host. Chất lượng detection phụ thuộc vào coverage, timestamp, asset identity, retention và parser. Không coi việc có sản phẩm đã cài là bằng chứng rằng đường exfiltration được giám sát đầy đủ.

## 17. Kiểm soát destination và data sharing

### 17.1. Approved destination registry

Duy trì registry cho destination được phép nhận dữ liệu:

- Organization/tenant/account ID.
- Domain, endpoint hoặc bucket.
- Receiving party và owner.
- Business purpose.
- Data classification được phép.
- Protocol và encryption requirement.
- Retention/deletion commitment.
- Region/residency.
- Contract/DPA reference nếu cần.
- Approval, review date và expiry.

### 17.2. External sharing

- Tắt anonymous link mặc định.
- Giới hạn domain hoặc tenant nhận.
- Dùng expiry và recipient verification.
- Không cho external user re-share nếu không cần.
- Ghi download và permission change.
- Review guest và shared link định kỳ.
- Thu hồi quyền khi hợp đồng hoặc dự án kết thúc.

### 17.3. Third-party transfer

Trước khi chuyển dữ liệu cho vendor, xác định data minimization, encryption, purpose limitation, access, subprocessor, retention, deletion và incident notification. API key cần riêng theo integration và có scope giới hạn. Không gửi dataset production đầy đủ nếu vendor chỉ cần một tập con hoặc dữ liệu giả lập.

## 18. Ứng phó khi phát hiện đường exfiltration

### 18.1. Triage

1. Xác định data asset, classification và owner.
2. Xác định principal, workload hoặc device liên quan.
3. Xác định source, staging, channel và destination.
4. Xác minh transfer có được phê duyệt không.
5. Ước lượng data volume, time window và tenant affected.
6. Bảo toàn logs, traces, object metadata, endpoint evidence và network flow.
7. Xác định credential hoặc trust relationship có thể bị compromise.

Không vội xóa file, revoke mọi service account hoặc tắt toàn bộ egress nếu điều đó làm mất evidence hoặc gây outage không kiểm soát. Phối hợp incident commander và owner để containment có thứ tự.

### 18.2. Containment

Tùy đường đi đã xác nhận:

- Revoke session/token/API key hoặc workload identity.
- Disable OAuth app hoặc external sharing.
- Chặn signed URL, public object hoặc access policy sai.
- Giới hạn export endpoint hoặc bulk query.
- Chặn destination/egress cụ thể.
- Cô lập workload hoặc endpoint bị compromise.
- Tạm dừng connector/sync job bị lạm dụng.
- Thu hẹp database/storage permission.
- Bật enhanced logging cho asset liên quan.

Ưu tiên chặn đúng edge của graph thay vì chặn mù toàn bộ mạng. Nếu dữ liệu vẫn đang truyền, cân nhắc containment khẩn cấp theo quy trình đã phê duyệt.

### 18.3. Scope analysis

- Tìm thời điểm truy cập đầu tiên và cuối cùng.
- Xác định dữ liệu đã đọc, export, copy hoặc share.
- Tìm mọi destination và account nhận.
- Kiểm tra file tạm, archive, backup và replica.
- Tìm token/key mới hoặc role change.
- Xác định dữ liệu có chứa secret hay không.
- Kiểm tra log/trace có lộ dữ liệu thêm không.
- Xác định vendor/subprocessor và downstream copy.
- Đánh giá khả năng xóa, thu hồi hoặc hạn chế sử dụng bản sao.

### 18.4. Recovery

- Rotate/revoke credential đã lộ.
- Sửa policy ở source, API, storage và egress.
- Xóa hoặc thu hồi link/object không hợp lệ.
- Rebuild workload từ image sạch nếu cần.
- Revalidate external integration.
- Kiểm tra các consumer hợp lệ trước khi bật lại flow.
- Thêm detection/regression test.
- Cập nhật inventory, data flow và risk record.
- Thực hiện nghĩa vụ thông báo theo policy, hợp đồng và quy định áp dụng.

### 18.5. Lessons learned

Xác định nguyên nhân gốc: quyền quá rộng, inventory thiếu, data classification chưa áp dụng, export không có approval, public sharing, secret bị lộ, egress unrestricted, telemetry gap hoặc vendor control yếu. Mỗi remediation cần owner, deadline, evidence và cách xác minh.

## 19. Kiểm thử data exfiltration path an toàn

Kiểm thử phải giới hạn trong tài sản, identity, dữ liệu và destination đã được phê duyệt. Ưu tiên synthetic data hoặc canary record; không lấy dữ liệu cá nhân thật ra ngoài chỉ để chứng minh khả năng.

### 19.1. Data path walkthrough

- Chọn một data asset và data class.
- Theo dõi các principal có thể đọc.
- Lập sơ đồ query/export/copy/share.
- Liệt kê staging và temporary storage.
- Ghi outbound channel và destination.
- Xác định log/audit source.
- Xác minh owner và approval cho từng hop.

### 19.2. Authorization tests

Dùng test identity:

- User chỉ đọc tenant của mình.
- Service chỉ đọc field được cấp.
- User thường không thể gọi bulk export.
- Tenant admin không đọc tenant khác.
- OAuth app không vượt scope.
- Expired/revoked token không đọc được.
- Export job không dùng service identity rộng hơn mục đích.
- Direct storage access bị từ chối khi không có permission.

### 19.3. Destination tests

- Upload synthetic canary tới approved test destination.
- Kiểm tra destination ngoài allowlist bị chặn.
- Kiểm tra signed link hết hạn và bị revoke.
- Kiểm tra external share cần approval.
- Kiểm tra cross-account copy có audit/alert.
- Kiểm tra egress policy theo workload identity.

### 19.4. DLP và detection tests

Dùng marker giả lập, không dùng dữ liệu thật. Xác minh:

- DLP phát hiện label hoặc test pattern.
- Alert chứa asset, principal và destination.
- Correlation ID liên kết application và network event.
- False positive được xử lý.
- Không ghi raw secret hoặc PII vào alert.
- Alert đến đúng owner/on-call.

### 19.5. Backup/log tests

- Dùng test backup để xác minh quyền read/copy/share.
- Kiểm tra log redaction với synthetic token.
- Xác minh support bundle không chứa secret.
- Kiểm tra retention/deletion của file tạm.
- Xác minh backup audit được bảo vệ khỏi principal vận hành thông thường.

### 19.6. Điều kiện dừng

Dừng ngay khi:

- Test chạm dữ liệu hoặc tenant ngoài scope.
- Có dữ liệu thật được gửi tới destination ngoài phê duyệt.
- Có nguy cơ gây lockout, outage hoặc làm đầy storage.
- Egress test có thể tác động tới hệ thống bên thứ ba.
- Phát hiện credential hoặc private key thật.
- Test tạo side effect hoặc chia sẻ link không dự kiến.

Ghi asset ID, test principal, synthetic marker, endpoint, destination, timestamp và correlation ID. Không lưu raw data, token hoặc secret. Báo đầu mối theo Rules of Engagement.

## 20. Ví dụ: kiểm soát export dữ liệu khách hàng

Một reporting service cần tạo báo cáo cho tenant A. Người yêu cầu là tenant analyst và chỉ được xem một số trường đã phê duyệt. File được cung cấp qua signed link trong thời gian ngắn.

~~~yaml
data_export:
  id: tenant-report-export
  data_asset:
    name: customer-report-view
    classification: confidential
    owner: customer-data
  requester:
    identity: workforce_or_tenant_identity
    required_permission: report.export.request
    tenant_binding: required
  approval:
    required_for:
      - large_volume
      - restricted_fields
      - external_recipient
    separation_of_duties: true
  query:
    allowed_fields:
      - report_period
      - aggregate_metric
    prohibited_fields:
      - password_hash
      - access_token
      - payment_secret
    row_scope: requester_tenant_only
    max_records: policy_defined
  execution:
    service_identity: reporting-export-worker
    least_privilege: true
    audit: required
  storage:
    location: private_export_bucket
    encryption: required
    public_access: denied
    temporary_object_ttl: short_lived
  download:
    signed_url: true
    expiry: short_lived
    recipient_binding: required_when_supported
    download_audit: required
  egress:
    destination: approved_tenant_download
    default: deny
  monitoring:
    unusual_volume_alert: enabled
    external_share_alert: enabled
~~~

Các field là metadata tham chiếu, không phải schema bắt buộc của cloud provider hoặc application. Cần ánh xạ vào authorization engine, report service, approval workflow, object storage, signed URL service, egress control và SIEM thực tế.

### 20.1. Request flow

1. Tenant analyst xác thực bằng identity hợp lệ.
2. API kiểm tra permission và tenant binding.
3. Policy xác định field, row scope và volume được phép.
4. Nếu cần, approval được cấp bởi principal khác.
5. Export worker dùng service identity riêng và query view đã giới hạn.
6. File được ghi vào private storage với encryption.
7. Download link ngắn hạn được cấp theo policy.
8. Download và expiry được audit.
9. File tạm bị xóa theo lifecycle.
10. Detection đối chiếu volume, requester, tenant và destination.

### 20.2. Failure behavior

Nếu approval service, policy engine hoặc data classification lookup không khả dụng, export nhạy cảm phải bị từ chối hoặc đưa vào trạng thái chờ theo policy. Không fallback sang export toàn bộ dữ liệu. Nếu download link bị lộ, phải có khả năng revoke object/link và xác định các lần tải đã xảy ra.

## 21. Sai lầm thường gặp

**Chỉ giám sát outbound byte.** Transfer chậm hoặc dùng API hợp lệ có thể không vượt threshold. Correlate identity, data read, export và destination.

**Chỉ chặn port lạ.** HTTPS, SaaS và cloud API là kênh hợp lệ. Kiểm soát theo identity, destination, data và purpose.

**Cho phép service account đọc toàn bộ database.** Compromise một workload tạo blast radius lớn. Tách identity và scope theo data asset.

**Chỉ bảo vệ database chính.** Replica, backup, snapshot, cache và export có thể chứa dữ liệu tương đương. Inventory cả bản sao.

**Cho rằng dữ liệu đã mã hóa thì không thể exfiltrate.** Principal hợp lệ có thể đọc plaintext rồi gửi ra ngoài. Kết hợp authorization, DLP và egress control.

**Public sharing link không expiry.** Link có thể được chuyển tiếp và tồn tại lâu. Dùng expiry, recipient restriction, audit và revocation.

**Không quản lý OAuth app.** App bên thứ ba có thể có scope rộng và refresh token lâu dài. Review consent, owner và usage.

**Không kiểm tra export API.** Ẩn nút export trên UI không chặn API. Enforce server-side authorization và approval.

**Log đầy đủ request để debug.** Log có thể thành data store rò rỉ mới. Redact trước khi gửi và giới hạn access.

**Backup operator có quyền đọc mọi snapshot.** Quyền vận hành có thể trở thành quyền lấy dữ liệu. Tách control plane backup và data access.

**Tin destination thuộc cloud provider là an toàn.** Cross-account bucket vẫn có thể nằm ngoài organization. Kiểm tra account, tenant, region và owner.

**DLP được xem là giải pháp duy nhất.** DLP có thể không thấy mọi protocol, encrypted payload hoặc service API. Kết hợp source control và telemetry.

**Không theo dõi data flow sau thay đổi.** Thêm connector hoặc service có thể tạo đường mới. Review change và cập nhật graph.

**Containment xóa ngay mọi file.** Có thể mất evidence và không biết scope. Bảo toàn evidence rồi xử lý theo incident commander.

## 22. Quy trình rà soát data exfiltration path

Một vòng rà soát có thể thực hiện theo trình tự:

1. Chọn data asset và xác định owner, classification, business impact.
2. Lập danh sách principal, service, app và role có thể đọc dữ liệu.
3. Thu thập API, query, export, share, sync, backup và replication path.
4. Vẽ graph nguồn → processing/staging → channel → destination.
5. Đánh dấu trust boundary, tenant/account/region và external party.
6. Kiểm tra object/row/field authorization, OAuth scopes và service identity.
7. Rà soát public storage, signed URL, snapshot và cross-account policy.
8. Kiểm tra email, SaaS, webhook, endpoint sync và removable media.
9. Đánh giá egress, DNS, proxy, network segmentation và external destination.
10. Kiểm tra logs/traces, crash dump, support bundle và CI/CD artifact.
11. Xác minh DLP, CASB/SSE, CSPM, SIEM và audit coverage.
12. Thực hiện test bằng synthetic data, test identity và approved destination.
13. Khắc phục quyền quá rộng, destination không hợp lệ và telemetry gap.
14. Gắn owner, exception expiry và regression test cho từng đường.
15. Cập nhật graph khi có service, dataset, vendor, region hoặc integration mới.

Mỗi đường cần có trạng thái: approved, restricted, monitored, blocked hoặc unknown. Đường unknown tới dữ liệu confidential/restricted cần được ưu tiên làm rõ. Không để một destination, connector hoặc export job tồn tại mà không có owner và mục đích.

## Kết luận

Data exfiltration path là chuỗi quan hệ giữa dữ liệu, principal, service trung gian, staging location, kênh truyền và destination. Rủi ro có thể đi qua credential bị chiếm, API/export hợp lệ bị lạm dụng, cloud storage public, backup, SaaS sharing, email, endpoint sync, log pipeline hoặc CI/CD. Phòng vệ hiệu quả cần data classification, inventory và graph đầy đủ; authorization theo asset/action/tenant; least privilege; kiểm soát export và external sharing; egress policy; DLP và telemetry nhiều lớp; cùng khả năng revoke credential, thu hồi link và cô lập workload. Kiểm thử cần dùng synthetic data và destination được duyệt. Khi mọi luồng dữ liệu có owner, purpose, scope, destination và evidence, tổ chức có thể giảm đường rò rỉ khả thi, phát hiện sớm bất thường và giới hạn tác động khi một identity hoặc workload bị compromise.
