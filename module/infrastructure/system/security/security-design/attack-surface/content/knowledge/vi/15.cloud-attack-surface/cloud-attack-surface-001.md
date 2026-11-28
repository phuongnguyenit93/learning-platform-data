# Tài khoản đám mây (Cloud account)

Cloud account là một ranh giới quản trị quan trọng trong nền tảng đám mây. Tùy nhà cung cấp, đơn vị này có thể được gọi là account, subscription, project hoặc được tổ chức dưới một tenant và organization. Nó xác định phạm vi quản lý tài nguyên, danh tính, policy, quota, billing metadata, audit log và các quan hệ tin cậy. Một cloud account được cấu hình sai có thể làm lộ nhiều workload, cho phép truy cập chéo môi trường hoặc khiến tổ chức mất khả năng kiểm soát tài nguyên và chi phí.

Không nên xem cloud account chỉ là nơi gom máy ảo và database. Account còn là lớp phân vùng bảo mật: ai có thể quản trị, workload nào được triển khai, policy nào được kế thừa, tài nguyên nào được tạo, log được gửi đi đâu và account có thể tin cậy account khác như thế nào. Cách tổ chức account ảnh hưởng trực tiếp tới phạm vi ảnh hưởng khi một credential hoặc workload bị xâm nhập.

Bài học này tập trung vào cách kiểm kê, phân loại và quản trị cloud account ở cấp tổ chức. Nội dung bao gồm account hierarchy, ownership, isolation boundary, quyền quản trị cấp cao, federation, cross-account trust, guardrails, logging, lifecycle, multi-cloud governance và kiểm thử có phạm vi. Các cấu hình chi tiết của project, IAM role, security group, object storage hoặc từng dịch vụ sẽ được rà soát ở các chủ đề chuyên biệt.

## 1. Cloud account là gì?

Cloud account là đơn vị logic do nhà cung cấp đám mây quản lý, dùng để tổ chức và kiểm soát tài nguyên. Tên gọi và mô hình phân cấp khác nhau giữa các nền tảng:

| Nền tảng | Đơn vị thường gặp | Cấp tổ chức phía trên |
|---|---|---|
| AWS | AWS account | AWS Organization và organizational unit |
| Microsoft Azure | Subscription | Microsoft Entra tenant và management group |
| Google Cloud | Project | Organization và folder |
| Nền tảng khác | Account, project hoặc subscription | Tenant, organization hoặc management hierarchy |

Các đơn vị này có điểm tương đồng nhưng không hoàn toàn tương đương. Ví dụ, tenant của một nền tảng có thể chứa nhiều subscription; organization của nền tảng khác có thể chứa nhiều folder và project. Khi xây dựng inventory, cần ghi đúng loại đối tượng theo provider thay vì ép mọi thứ vào một tên gọi duy nhất.

Cloud account thường chứa hoặc liên kết với:

- Compute: VM, container, Kubernetes cluster và serverless workload.
- Network: VPC/VNet, subnet, route, firewall và public endpoint.
- Storage: object bucket, disk, file share và backup.
- Data service: managed database, cache, warehouse và queue.
- Identity: principal, role, policy, federation và service identity.
- Security service: key management, secret store, posture management và audit.
- Billing: cost center, invoice mapping, budget và quota.
- Governance: tags, organization policy, resource policy và deployment guardrail.

Account là phạm vi quản trị có ý nghĩa, nhưng không phải lúc nào cũng là ranh giới cô lập tuyệt đối. Một số dịch vụ, network, identity hoặc resource policy có thể tạo quan hệ giữa các account. Cần đánh giá cả quyền kế thừa, trust relationship và đường truy cập liên account.

## 2. Cloud account trong bề mặt tấn công

Một account tạo ra nhiều điểm kiểm soát và cũng có thể tạo ra đường tấn công nếu bị cấu hình sai.

Các tình huống thường gặp:

- Account không có owner hoặc thông tin liên hệ đã lỗi thời.
- Nhiều môi trường production và development dùng chung account.
- Quyền quản trị cấp cao được cấp cho quá nhiều người hoặc workload.
- Root hoặc emergency credential không được bảo vệ.
- Account không gửi audit log tới nơi lưu trữ độc lập.
- Chính sách tổ chức không chặn dịch vụ hoặc region ngoài chuẩn.
- Cross-account trust cho phép principal ngoài dự kiến truy cập.
- Account cũ vẫn còn public resource hoặc credential hoạt động.
- Billing owner và security owner không rõ trách nhiệm.
- Tổ chức không phát hiện account mới được tạo ngoài quy trình.

Rủi ro có thể lan rộng theo nhiều hướng. Một principal có quyền quản trị account có thể tạo workload, thay đổi network, đọc secret hoặc sửa logging. Một account bị chiếm quyền có thể trở thành bàn đạp sang account khác nếu trust policy hoặc shared service quá rộng.

## 3. Lập inventory cloud account

Inventory phải phản ánh cả account đang hoạt động, account mới tạo, account tạm thời và account đã ngừng nhưng chưa đóng hoàn toàn.

### 3.1. Nguồn phát hiện

Kết hợp các nguồn:

- Organization hoặc tenant management API.
- Cloud asset inventory và resource graph.
- Billing console và invoice export.
- Identity provider và federation configuration.
- Cloud control plane audit log.
- Landing zone và account vending system.
- Infrastructure-as-code repository.
- CMDB và service catalog.
- Contract, procurement và nhà cung cấp quản lý cloud.
- Backup, security monitoring và incident platform.

Đối chiếu danh sách account từ organization với billing, deployment và security tooling. Account không xuất hiện trong inventory trung tâm cần được xác minh owner và nguồn tạo.

### 3.2. Trường thông tin cần ghi

| Trường | Nội dung |
|---|---|
| Account ID | ID duy nhất do provider cấp |
| Account name | Tên theo quy ước tổ chức |
| Provider | Nhà cung cấp cloud |
| Tenant / organization | Tenant hoặc organization quản lý |
| Parent / OU / folder | Vị trí trong hierarchy |
| Environment | Production, staging, development, sandbox hoặc security |
| Business owner | Nhóm chịu trách nhiệm nghiệp vụ |
| Technical owner | Nhóm vận hành tài nguyên |
| Security contact | Nhóm nhận cảnh báo bảo mật |
| Billing owner | Cost center và người chịu trách nhiệm chi phí |
| Data classification | Mức nhạy cảm của dữ liệu dự kiến |
| Allowed regions | Region được phép sử dụng |
| Network connectivity | Kết nối tới account hoặc mạng khác |
| Identity model | Federation, native identity và break-glass |
| Logging destination | Nơi lưu audit log |
| Guardrail profile | Policy cấp tổ chức được áp dụng |
| Lifecycle state | Requested, active, restricted, closing hoặc closed |
| Creation / review date | Ngày tạo và lần rà soát gần nhất |

Không ghi access key, password, recovery code hoặc private key vào inventory. Lưu tham chiếu tới secret manager hoặc quy trình quản lý credential.

### 3.3. Phát hiện account ngoài quy trình

Tìm account được tạo trực tiếp qua console, API, reseller hoặc nhà cung cấp nhưng không đi qua account vending. Đối chiếu timestamp tạo, creator principal, parent hierarchy, billing owner và resource đầu tiên được triển khai.

Account mới chưa có owner không nên tự động được xem là vô hại. Đưa vào trạng thái cần xác minh, hạn chế quyền tạo tài nguyên nhạy cảm và thông báo nhóm quản trị theo quy trình.

## 4. Thiết kế account hierarchy

Hierarchy giúp tổ chức policy, quyền quản trị, logging và trách nhiệm theo nhóm. Thiết kế cần đủ đơn giản để vận hành và đủ rõ để phân tách mức tin cậy.

Một mô hình tham khảo:

~~~mermaid
flowchart TD
    O[Cloud organization] --> M[Management and governance]
    O --> S[Security accounts]
    O --> L[Log archive accounts]
    O --> N[Shared network accounts]
    O --> P[Production accounts]
    O --> D[Non-production accounts]
    O --> X[Sandbox accounts]
    P --> P1[Business workload A]
    P --> P2[Business workload B]
    D --> D1[Development]
    D --> D2[Testing]
~~~

Các nhóm thường gặp:

- **Management / governance:** quản lý organization, policy và account lifecycle.
- **Security:** security tooling, detection, incident response và delegated administration.
- **Log archive:** lưu audit log tập trung với quyền ghi và đọc được phân tách.
- **Shared network:** hub network, DNS, connectivity và egress controls.
- **Production:** workload phục vụ người dùng hoặc xử lý dữ liệu thật.
- **Non-production:** development, test và staging.
- **Sandbox:** thử nghiệm giới hạn với dữ liệu và quota phù hợp.

Không nhất thiết phải tạo một account cho mọi ứng dụng nhỏ. Chọn ranh giới theo blast radius, dữ liệu, owner, vòng đời, compliance, network dependency và mức độ đặc quyền.

## 5. Chọn ranh giới account theo rủi ro

Account boundary hữu ích khi cần phân tách quyền quản trị, dữ liệu hoặc phạm vi ảnh hưởng.

Nên cân nhắc tách account khi:

- Workload có mức nhạy cảm dữ liệu khác nhau.
- Nhóm vận hành hoặc owner khác nhau.
- Production cần tách khỏi non-production.
- Một workload cần quyền quản trị hoặc network đặc biệt.
- Có yêu cầu residency, compliance hoặc audit khác nhau.
- Shared service có mức tin cậy cao cần được kiểm soát riêng.
- Cần giới hạn blast radius khi workload bị xâm nhập.
- Một môi trường thử nghiệm có thể chạy mã hoặc dependency không tin cậy.

Không tạo ranh giới chỉ theo sơ đồ phòng ban nếu workload vẫn cần chia sẻ quyền quản trị quá rộng. Cũng không gom nhiều hệ thống không liên quan vào một account chỉ để giảm chi phí quản lý. Cần đánh giá chi phí vận hành, giới hạn quota, shared networking và khả năng quan sát.

## 6. Tách production, non-production và sandbox

Production thường chứa dữ liệu và workload có tác động trực tiếp tới khách hàng. Non-production có thể chứa bản sao dữ liệu, credential hoặc cấu hình tương tự production. Sandbox có thể chạy thử nghiệm và mã không tin cậy.

Nguyên tắc:

- Dùng account riêng cho production và non-production khi mức rủi ro yêu cầu.
- Không dùng credential production trong development hoặc sandbox.
- Không sao chép dữ liệu thật sang môi trường thử nghiệm nếu chưa được bảo vệ hoặc làm giả danh.
- Tách network, role và secret theo account.
- Giới hạn khả năng deploy từ non-production sang production.
- Yêu cầu approval và pipeline đáng tin cho thay đổi production.
- Đặt quota và budget riêng cho sandbox.
- Có thời hạn cho account thử nghiệm.
- Tự động xóa tài nguyên và đóng account hết hạn sau khi xác minh dependency.

Một account staging có thể vẫn nhạy cảm nếu chứa dữ liệu thật hoặc kết nối tới production. Phân loại theo dữ liệu và quyền thực tế, không chỉ theo tên môi trường.

## 7. Management account và quyền cấp tổ chức

Management account hoặc tenant-level administrator thường có khả năng quản lý account con, billing, policy và cấu hình tổ chức. Đây là danh tính có ảnh hưởng rất lớn và cần được bảo vệ đặc biệt.

Nguyên tắc:

- Giảm số lượng người và workload có quyền quản trị organization.
- Không dùng management account cho workload ứng dụng thông thường.
- Dùng danh tính cá nhân có federation và MFA mạnh.
- Tách quyền billing, security administration và organization administration khi nền tảng hỗ trợ.
- Dùng quyền tạm thời hoặc just-in-time cho thao tác nhạy cảm.
- Ghi audit mọi thay đổi hierarchy, policy và account membership.
- Bảo vệ recovery channel và thông tin liên hệ.
- Duy trì quy trình emergency access có phê duyệt và kiểm tra sau sử dụng.

Không dùng management account như một account ứng dụng tiện lợi. Nếu account quản trị cấp cao bị chiếm quyền, attacker có thể tác động tới nhiều account con cùng lúc.

## 8. Root user và break-glass access

Một số cloud provider có root user hoặc tài khoản gốc với quyền không thể giới hạn hoàn toàn bằng policy thông thường. Các nền tảng khác có tenant emergency administrator hoặc cơ chế khôi phục tương đương.

Yêu cầu quản trị:

- Xác định account nào có root hoặc emergency principal.
- Dùng credential mạnh và MFA phù hợp.
- Không dùng root cho công việc hàng ngày.
- Bảo vệ recovery email, phone và hardware factor.
- Lưu thông tin khôi phục trong quy trình được kiểm soát.
- Tách người giữ credential và người phê duyệt sử dụng khi phù hợp.
- Cảnh báo mọi lần đăng nhập hoặc thay đổi nhạy cảm.
- Kiểm tra định kỳ khả năng recovery mà không tiết lộ secret.
- Thu hồi hoặc thay thế credential khi người giữ thay đổi vai trò.
- Ghi lại lý do, thời gian, hành động và kết quả sau mỗi lần break-glass.

Break-glass không nên là tài khoản dùng chung không có audit. Cần có quy trình xác minh danh tính, thời hạn, giám sát và hậu kiểm.

## 9. Identity federation và truy cập account

Người dùng quản trị cloud nên truy cập bằng danh tính tổ chức thông qua identity provider và federation khi nền tảng hỗ trợ. Cách này giúp tập trung lifecycle, MFA, conditional access và thu hồi khi nhân sự thay đổi.

Thiết kế cần xác định:

- IdP nào là nguồn danh tính có thẩm quyền?
- Account hoặc tenant nào tin cậy issuer đó?
- Subject, audience và claim nào được chấp nhận?
- Ai được phép assume role hoặc impersonate principal?
- Quyền nào được cấp sau federation?
- Session duration và điều kiện tái xác thực ra sao?
- Có kiểm soát device posture hoặc network context không?
- Làm thế nào thu hồi session khi user bị khóa?
- Audit log có liên kết được danh tính IdP với principal cloud không?

Không dùng một trust condition quá rộng cho toàn bộ repository, tenant hoặc organization. Ràng buộc federation theo group, workload, account và nhiệm vụ cụ thể. Chi tiết role và permission được quản lý ở lớp IAM chuyên biệt.

## 10. Cross-account trust và shared service

Account thường cần truy cập tài nguyên ở account khác, ví dụ workload đọc secret, ghi log, lấy image hoặc dùng shared network. Quan hệ này tạo đường truy cập vượt qua ranh giới account.

Lập inventory cho mỗi trust relationship:

| Trường | Nội dung |
|---|---|
| Source account | Account khởi tạo truy cập |
| Target account | Account cung cấp tài nguyên |
| Principal | User, role hoặc workload identity |
| Trust mechanism | Assume role, federation, resource policy hoặc service link |
| Resource scope | Tài nguyên đích |
| Allowed action | Hành động được phép |
| Condition | External ID, organization, source identity hoặc context |
| Owner | Nhóm quản lý hai đầu |
| Expiry / review | Thời hạn và lịch rà soát |

Nguyên tắc:

- Chỉ tin cậy account và principal được xác định.
- Giới hạn resource và action.
- Dùng external ID hoặc điều kiện chống confused deputy khi phù hợp với dịch vụ.
- Không cấp quyền truy cập toàn organization nếu chỉ cần một account.
- Ghi nhận cả quyền ở phía principal và resource policy.
- Theo dõi thay đổi trust và quyền delegation.
- Thu hồi trust khi workload hoặc tích hợp kết thúc.

Shared network, log archive, security tooling và artifact registry cần có mô hình trust riêng. Không để shared service trở thành đường truy cập ngang không kiểm soát giữa các account.

## 11. Organization policy và guardrails

Guardrail là policy hoặc cơ chế ở cấp tổ chức nhằm giới hạn cấu hình mà account con được phép tạo. Tên và hành vi khác nhau theo provider, ví dụ service control policy, organization policy, management group policy hoặc policy constraint.

Guardrail có thể kiểm soát:

- Region hoặc location được phép.
- Dịch vụ không được bật.
- Public IP hoặc public endpoint theo chuẩn.
- Vô hiệu hóa audit log hoặc security service.
- Tạo key dài hạn hoặc thay đổi identity policy.
- Resource encryption và key selection.
- Network configuration và peering.
- Public storage hoặc resource sharing.
- Tag bắt buộc và owner metadata.
- Account rời khỏi organization hoặc đổi hierarchy.

Cần phân biệt deny guardrail, policy inheritance và permission grant. Một organization policy có thể chặn một hành động nhưng không tự cấp quyền cho principal. Cũng cần kiểm tra exception và principal có khả năng thay đổi policy.

Guardrail phải được thử nghiệm trong môi trường phù hợp. Policy quá rộng có thể chặn hoạt động hợp lệ hoặc khiến đội vận hành tìm cách bypass bằng account khác.

## 12. Landing zone và account vending

Landing zone là nền tảng cấu hình ban đầu để account mới được tạo với các guardrail, logging, identity, network và security baseline đã xác định. Account vending là quy trình cấp account theo mẫu và metadata chuẩn.

Một quy trình tốt gồm:

1. Yêu cầu account với mục đích, owner, môi trường và data classification.
2. Phê duyệt bởi owner và nhóm quản trị theo mức rủi ro.
3. Tạo account dưới đúng organization, OU hoặc folder.
4. Áp dụng baseline policy và guardrail.
5. Cấu hình identity federation và emergency access.
6. Kết nối audit log và security monitoring.
7. Thiết lập network và shared service theo mẫu.
8. Gán budget, quota, tag và contact.
9. Kiểm tra posture trước khi cho phép triển khai workload.
10. Đưa account vào inventory và service catalog.

Account không nên được xem là sẵn sàng chỉ vì API tạo account trả thành công. Cần xác minh baseline và log hoạt động trước khi đưa dữ liệu hoặc workload vào.

## 13. Ownership và trách nhiệm

Mỗi account cần có owner cụ thể. Không nên chỉ gán tên cá nhân vì thay đổi nhân sự có thể khiến account mất người chịu trách nhiệm.

Các vai trò thường gồm:

- **Business owner:** xác nhận mục đích, dữ liệu và mức độ quan trọng.
- **Technical owner:** quản lý workload, triển khai và vận hành.
- **Account custodian:** quản lý cấu hình account và metadata.
- **Security owner:** giám sát posture, finding và incident.
- **Billing owner:** theo dõi chi phí, budget và chargeback.
- **Organization administrator:** quản lý hierarchy và guardrail.
- **Approver:** phê duyệt quyền hoặc ngoại lệ nhạy cảm.

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng cần phân biệt người yêu cầu, người phê duyệt và người thực hiện với các thao tác có tác động cao. Account cần có group owner thay thế khi cá nhân rời tổ chức.

## 14. Billing, quota và cost governance

Billing không phải ranh giới bảo mật, nhưng là một phần quan trọng của quản trị account. Chi phí bất thường có thể là dấu hiệu resource bị lạm dụng, cryptomining, workload không được quản lý hoặc cấu hình sai.

Cần:

- Gắn account với cost center và owner.
- Đặt budget và cảnh báo theo account hoặc môi trường.
- Theo dõi quota và service limit.
- Cảnh báo resource hoặc region mới bất thường.
- Phân tích tăng chi phí theo service và thời điểm.
- Giới hạn quyền tạo tài nguyên tốn kém.
- Đặt quota sandbox và account thử nghiệm.
- Kiểm tra chi phí sau incident hoặc thay đổi exposure.
- Không để billing alert là tín hiệu duy nhất của sự cố.

Account có thể được gom chung trong một billing profile nhưng vẫn cần tách biệt về security boundary. Ngược lại, tách invoice không tự động tạo ra isolation.

## 15. Logging và audit tập trung

Audit log của cloud account cần được gửi tới nơi lưu trữ có kiểm soát độc lập với account phát sinh log. Nếu principal có quyền quản trị account cũng có thể xóa log tại chỗ, khả năng điều tra sẽ bị suy giảm.

Thiết kế nên:

- Thu thập control plane audit event từ mọi account.
- Bao phủ hoạt động đăng nhập, API call, policy change và resource change.
- Gửi log tới log archive account hoặc nền tảng tập trung.
- Tách quyền ghi, đọc, retention và xóa log.
- Bật log cho region và service được sử dụng.
- Bảo vệ log bằng encryption và access policy.
- Theo dõi account ngừng gửi log.
- Đồng bộ thời gian và account ID để tương quan sự kiện.
- Kiểm tra khả năng truy vấn và phục hồi log.
- Giữ bằng chứng khi account bị đóng.

Không chỉ bật log mặc định rồi giả định đã đủ. Xác minh loại event, vùng, retention, delivery failure và quyền sửa cấu hình.

## 16. Security service và delegated administration

Các dịch vụ security tập trung có thể quản lý finding, posture, threat detection, vulnerability và policy trên nhiều account. Delegated administrator cho phép một account chuyên trách quản lý dịch vụ mà không dùng management account cho mọi tác vụ.

Rà soát:

- Account nào là delegated administrator?
- Quyền quản trị được cấp cho những account thành viên nào?
- Có thể đăng ký hoặc gỡ account khỏi dịch vụ tập trung bởi ai?
- Finding có được tổng hợp từ mọi region và account không?
- Account mới có tự động được onboard không?
- Account bị đóng có còn subscription hoặc role trust không?
- Security service có thể đọc resource hoặc metadata nào?
- Log và finding được lưu ở đâu, ai có thể xóa?

Security account cũng cần được bảo vệ như tài sản đặc quyền. Nếu account này bị chiếm, attacker có thể làm suy yếu detection hoặc thay đổi cấu hình nhiều account.

## 17. Network connectivity giữa các account

Kết nối giữa account có thể được tạo qua VPC/VNet peering, transit gateway, hub-and-spoke, VPN, private endpoint, service endpoint hoặc public internet. Những kết nối này tạo đường truy cập east-west.

Lập bản đồ:

- Account nguồn và đích.
- Network, subnet và route.
- Protocol, port và service được phép.
- DNS resolution và private zone.
- Firewall, network policy và egress.
- Shared network account hoặc hub.
- Owner và mục đích kết nối.
- Logging và thời hạn ngoại lệ.

Không giả định private connectivity là đáng tin tuyệt đối. Workload trong account nguồn có thể bị xâm nhập; chỉ cho phép kết nối tới dịch vụ và port cần thiết, xác thực ở lớp ứng dụng và theo dõi truy cập.

## 18. Resource sharing và dịch vụ dùng chung

Một số cloud service cho phép chia sẻ image, snapshot, key, dataset, secret, artifact, network hoặc resource giữa các account. Cần inventory cả chiều chia sẻ và quyền nhận.

Câu hỏi rà soát:

- Ai có thể chia sẻ resource ra ngoài organization?
- Có chia sẻ public hoặc cross-tenant không?
- Recipient được xác định theo account ID, group hay wildcard?
- Resource có chứa dữ liệu nhạy cảm hoặc credential không?
- Sharing có tự hết hạn không?
- Khi account rời organization, quyền chia sẻ được thu hồi ra sao?
- Audit log ghi nhận create, accept và revoke không?
- Có resource được chia sẻ nhưng không còn consumer?

Resource policy và identity policy có thể cùng quyết định quyền. Kiểm tra effective access ở cả phía owner lẫn recipient.

## 19. Account lifecycle

Cloud account cần được quản lý từ yêu cầu đến khi đóng. Account không còn workload vẫn có thể giữ credential, trust, DNS, public endpoint, backup hoặc dữ liệu.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved
    Approved --> Provisioning
    Provisioning --> Active
    Active --> Restricted
    Restricted --> Active
    Active --> Closing
    Restricted --> Closing
    Closing --> Closed
    Closed --> [*]
~~~

### 19.1. Tạo account

Xác định mục đích, owner, môi trường, data classification, region, network dependency, guardrail và billing. Tạo qua quy trình chuẩn và xác minh baseline trước khi triển khai workload.

### 19.2. Rà soát định kỳ

Rà soát owner, hierarchy, quyền quản trị, trust relationship, public exposure, log delivery, resource sharing, budget và ngoại lệ. Account có dữ liệu nhạy cảm hoặc quyền cao cần chu kỳ rà soát phù hợp với rủi ro.

### 19.3. Hạn chế account

Khi nghi ngờ compromise hoặc vi phạm policy, có thể chuyển account sang trạng thái restricted theo playbook: giới hạn credential, egress hoặc provisioning, giữ logging và duy trì khả năng điều tra. Cần xác định tác động nghiệp vụ và quy trình phê duyệt trước khi chặn tài nguyên trọng yếu.

### 19.4. Đóng account

Trước khi đóng:

1. Xác định owner và workload còn hoạt động.
2. Kiểm kê dữ liệu, backup, snapshot và retention.
3. Xác định DNS, certificate, network link và resource sharing.
4. Thu hồi user, key, role trust và federation.
5. Chuyển hoặc lưu log theo chính sách.
6. Xử lý billing, contract và quota.
7. Xóa resource theo quy trình được phê duyệt.
8. Xác minh không còn public endpoint hoặc credential.
9. Đóng account qua organization control.
10. Cập nhật inventory và bằng chứng hoàn tất.

Không đóng account chỉ vì không thấy compute đang chạy. Có thể còn object storage, database, backup, DNS hoặc trust relationship.

## 20. Multi-cloud và mô hình quản trị thống nhất

Tổ chức dùng nhiều provider cần một mô hình quản trị chung nhưng không nên giả định các khái niệm provider tương đương hoàn toàn.

Chuẩn hóa các thuộc tính:

- Provider và account identifier.
- Organization hoặc tenant parent.
- Environment và data classification.
- Owner và contact.
- Identity source và emergency access.
- Network connectivity.
- Audit log destination.
- Guardrail profile.
- Billing owner và budget.
- Lifecycle state và review date.

Dùng một schema inventory chung và giữ metadata riêng của provider khi cần. Ánh xạ policy theo mục tiêu bảo mật, không chỉ theo tên tính năng. Ví dụ, yêu cầu "production không public database endpoint" cần được triển khai và kiểm tra theo cách riêng trên từng provider.

## 21. Đường tấn công liên account

Cloud account có thể tham gia vào chuỗi tấn công nhiều bước. Ví dụ:

~~~mermaid
flowchart LR
    A[Compromised developer identity] --> B[Non-production account]
    B --> C[Read shared secret or artifact]
    C --> D[Cross-account trust]
    D --> E[Production workload account]
    E --> F[Access sensitive data]
    E --> G[Attempt to alter audit or security config]
    L[Central log archive] -. records .-> B
    L -. records .-> D
    L -. records .-> E
~~~

Các đường cần xem xét:

- Danh tính non-production có quyền đọc secret production.
- Account workload có thể assume role ở shared service account.
- Shared network cho phép truy cập quá rộng tới backend.
- Artifact hoặc image không đáng tin được triển khai sang production.
- Delegated administrator có quyền thay đổi policy nhiều account.
- Management account hoặc emergency identity bị chiếm.
- Account bị xâm nhập có thể tắt log hoặc security monitoring.
- Account cũ còn trust sau khi workload đã ngừng.

Đánh giá từng cạnh bằng policy, trust configuration, network rule và audit evidence. Không suy luận rằng có thể đi từ account A sang account B chỉ vì hai account cùng organization.

## 22. Kiểm thử cloud account có phạm vi

Kiểm thử cần xác minh account inventory, guardrail, trust và logging mà không tạo thay đổi ngoài phạm vi.

### 22.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Account inventory | Đối chiếu organization, billing và CMDB | Không có account không owner |
| Hierarchy | Xác minh parent và OU/folder | Account ở đúng vùng policy |
| Management access | Rà soát principal cấp cao | Chỉ nhóm được phê duyệt có quyền |
| Root / break-glass | Kiểm tra trạng thái MFA và quy trình recovery | Credential được bảo vệ và có audit |
| Federation | Xác minh issuer, subject và audience | Chỉ danh tính dự kiến nhận quyền |
| Cross-account trust | Đọc policy và kiểm tra principal được phép | Trust hẹp theo account và nhiệm vụ |
| Guardrail | Kiểm tra policy ở môi trường thử nghiệm | Hành động bị cấm được chặn |
| Audit log | Xác minh event tới log archive | Log đầy đủ và không thể bị account nguồn xóa |
| Network link | Đối chiếu route và rule | Chỉ dependency được phép kết nối |
| Lifecycle | Kiểm tra account thử nghiệm hết hạn | Thu hồi và đóng theo quy trình |
| Billing | Kiểm tra budget và alert | Owner nhận cảnh báo đúng |
| New account | Tạo qua sandbox quy trình | Baseline được áp dụng trước workload |

### 22.2. Phương pháp kiểm tra

- Ưu tiên read-only inventory và policy review.
- Dùng test account hoặc environment do tổ chức kiểm soát.
- Dùng principal thử nghiệm với quyền tối thiểu.
- Kiểm tra policy bằng simulator hoặc dry-run nếu provider hỗ trợ.
- Không thử tắt log hoặc xóa guardrail trên production.
- Xác minh bằng audit event và cấu hình thực tế.
- Ghi account ID, principal, thời điểm và policy version.
- Dừng khi phát hiện quyền hoặc dữ liệu ngoài phạm vi.

### 22.3. Giới hạn an toàn

- Không dùng root credential thật trong kiểm thử thông thường.
- Không tạo public resource hoặc mở network rule trên production để chứng minh exposure.
- Không đọc dữ liệu khách hàng ngoài phạm vi.
- Không xóa account, key, backup hoặc log trong hoạt động rà soát.
- Không thay đổi organization policy nếu chưa có change approval.
- Dùng account giả lập và dữ liệu thử nghiệm.
- Bảo vệ output kiểm thử vì account ID và topology cũng có thể nhạy cảm.

## 23. Logging, chỉ số và cảnh báo

Một chương trình quản trị account cần theo dõi cả trạng thái hiện tại và thay đổi theo thời gian.

Chỉ số có thể gồm:

- Tỷ lệ account có business owner và technical owner.
- Số account ngoài hierarchy hoặc không qua vending.
- Số account production dùng chung với non-production.
- Số principal có quyền quản trị organization.
- Số cross-account trust không có owner hoặc review date.
- Tỷ lệ account gửi audit log đầy đủ.
- Số account thiếu guardrail hoặc security baseline.
- Số emergency access event và kết quả hậu kiểm.
- Số account hết hạn nhưng chưa đóng.
- Số public resource hoặc network exposure finding.
- Số ngoại lệ quá hạn.
- Chi phí bất thường theo account và service.

Cảnh báo cần gắn với owner và hành động xử lý. Ví dụ, account mới được tạo ngoài quy trình cần được xác minh; log ngừng gửi cần tạo cảnh báo; thay đổi organization policy cần có audit và review.

Không dùng một chỉ số duy nhất để kết luận account an toàn. Account có owner và guardrail vẫn có thể chứa resource public hoặc IAM policy quá rộng.

## 24. Sai lầm thường gặp

**Dùng một account cho mọi môi trường.** Sự cố ở development có thể ảnh hưởng production. Tách account theo mức tin cậy và dữ liệu.

**Tạo account mà không có owner.** Finding, billing và incident không có người xử lý. Gắn group owner và contact từ đầu.

**Dùng management account cho workload.** Quyền của workload có thể lan tới toàn organization. Giữ management account cho governance.

**Coi account là ranh giới cô lập tuyệt đối.** Cross-account trust, shared network và resource policy tạo đường truy cập. Kiểm kê quan hệ giữa các account.

**Chỉ bật logging trong account nguồn.** Principal quản trị account có thể làm suy yếu log tại chỗ. Gửi log tới archive độc lập.

**Cho phép tạo account thủ công không kiểm soát.** Account ngoài inventory có thể thiếu guardrail và monitoring. Dùng account vending và phát hiện drift.

**Dùng chung root hoặc break-glass credential.** Khó truy vết và thu hồi. Bảo vệ emergency access theo quy trình có audit.

**Tin billing boundary là security boundary.** Gom invoice không tạo isolation. Thiết kế account và policy riêng theo rủi ro.

**Không rà soát account đã ngừng.** Credential, backup, DNS và trust có thể còn tồn tại. Dùng lifecycle và retirement checklist.

**Áp dụng cùng policy cho mọi account.** Sandbox, production và security account có nhu cầu khác nhau. Dùng profile phù hợp nhưng giữ baseline bắt buộc.

## 25. Checklist rà soát cloud account

- [ ] Đã kiểm kê account, subscription hoặc project trong mọi organization và tenant.
- [ ] Mỗi account có ID, provider, parent và environment.
- [ ] Business owner, technical owner, security contact và billing owner đã rõ.
- [ ] Production, non-production và sandbox được phân tách theo rủi ro.
- [ ] Account hierarchy và landing zone được tài liệu hóa.
- [ ] Management account không chạy workload ứng dụng thông thường.
- [ ] Root và break-glass access có MFA, recovery control và audit.
- [ ] Federation dùng issuer, subject và audience được giới hạn.
- [ ] Cross-account trust có owner, scope và review date.
- [ ] Guardrail cấp tổ chức được áp dụng và kiểm thử.
- [ ] Account mới đi qua account vending hoặc quy trình phê duyệt.
- [ ] Audit log được gửi tới nơi lưu trữ độc lập.
- [ ] Security delegated administration có phạm vi rõ ràng.
- [ ] Network connectivity giữa account được inventory.
- [ ] Resource sharing được giới hạn và rà soát.
- [ ] Budget, quota và alert gắn với owner.
- [ ] Account lifecycle có trạng thái và điều kiện đóng.
- [ ] Account ngoài quy trình được phát hiện và điều tra.
- [ ] Có kiểm thử read-only và bằng chứng guardrail.
- [ ] Thay đổi hierarchy, identity, trust hoặc logging kích hoạt review.

## 26. Đầu ra cần có

Một hoạt động rà soát cloud account nên tạo ra:

1. **Cloud account inventory:** ID, provider, hierarchy, environment, owner, data classification và lifecycle.
2. **Account hierarchy map:** organization, tenant, management group, OU, folder và account.
3. **Isolation decision record:** lý do tách hoặc gom account theo blast radius và dependency.
4. **Ownership matrix:** business, technical, security, billing và organization owner.
5. **Privileged access register:** management access, root, emergency principal và recovery control.
6. **Trust relationship map:** federation, cross-account access và shared service.
7. **Guardrail baseline:** policy bắt buộc, exception và cách xác minh.
8. **Landing zone record:** account vending, logging, network, identity và security onboarding.
9. **Audit and monitoring plan:** event coverage, log archive, alert và owner.
10. **Lifecycle register:** requested, active, restricted, closing và closed.
11. **Test evidence:** account, principal, policy, thời điểm và kết quả.
12. **Remediation backlog:** account mồ côi, trust rộng, log thiếu, guardrail gap và account ngoài quy trình.

Các đầu ra phải liên kết account với workload, danh tính, network, dữ liệu, owner và policy. Khi tổ chức thêm provider hoặc account mới, nhóm có thể áp dụng cùng mục tiêu governance và xác minh những khác biệt riêng của nền tảng.

Cloud account là một trong những lớp nền tảng quyết định phạm vi ảnh hưởng của sự cố trên cloud. Khi account được phân vùng theo rủi ro, có owner rõ ràng, quyền quản trị được bảo vệ, trust được giới hạn, guardrail và audit log được áp dụng nhất quán, tổ chức có thể quản lý cloud ở quy mô lớn mà vẫn kiểm soát được các đường truy cập và thay đổi quan trọng.

