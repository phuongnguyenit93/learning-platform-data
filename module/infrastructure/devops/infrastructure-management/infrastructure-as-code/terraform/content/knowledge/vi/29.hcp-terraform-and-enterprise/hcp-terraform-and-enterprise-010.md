# Xác minh điều kiện gói dịch vụ, phạm vi tính năng và trách nhiệm vận hành

Khi chọn HCP Terraform hoặc Terraform Enterprise, cần xác minh ba điều trước khi thiết kế quy trình triển khai: **gói dịch vụ hoặc license có quyền sử dụng tính năng cần thiết không, tính năng đó áp dụng ở phạm vi nào, và bên nào chịu trách nhiệm vận hành từng thành phần**. Một tính năng xuất hiện trong tài liệu sản phẩm không có nghĩa mọi organization, workspace hoặc bản cài đặt đều đã được cấp quyền sử dụng. Tương tự, có quyền truy cập giao diện không đồng nghĩa người dùng có quyền cấu hình hoặc thực thi tính năng đó.

Điều kiện sử dụng có thể phụ thuộc vào plan/edition, hợp đồng, phiên bản sản phẩm, cấu hình organization, quyền của team, execution mode và giới hạn tài nguyên. HCP Terraform là dịch vụ SaaS do HashiCorp vận hành; Terraform Enterprise là nền tảng self-managed mà tổ chức triển khai và vận hành. Hai mô hình có thể cung cấp nhiều khả năng tương tự, nhưng trách nhiệm, cách cấp phép, nhịp nâng cấp và cách kiểm soát hạ tầng khác nhau.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bài thuộc chương **HCP Terraform và Enterprise**. Nội dung hướng dẫn kiểm tra entitlement, xác định phạm vi tính năng, phân biệt feature với quota và usage, đánh giá trách nhiệm SaaS/self-managed, và lập quy trình xác minh trước khi cam kết kiến trúc hoặc chi phí.

## 1. Vì sao phải xác minh gói dịch vụ và phạm vi tính năng?

HCP Terraform và Terraform Enterprise cung cấp một nền tảng quản lý workspace, run, state, policy, quyền và thực thi Terraform. Tuy nhiên, các tính năng có thể khác nhau theo gói dịch vụ, license, phiên bản hoặc cấu hình đã bật.

Ví dụ, một nhóm có thể muốn:

- Kết nối VCS và tự động tạo plan khi pull request được mở.
- Dùng remote execution hoặc agent pool trong private network.
- Áp dụng policy-as-code trước khi apply.
- Thực hiện run task để tích hợp kiểm tra bảo mật.
- Dùng private module registry.
- Cấp provider credential động qua workload identity/OIDC.
- Áp dụng SSO, SCIM, audit log hoặc quyền truy cập chi tiết.
- Quản lý chi phí, drift hoặc các giới hạn run/workspace.

Trước khi đưa những khả năng này vào thiết kế, cần biết:

1. Tính năng có thuộc gói hoặc license hiện tại không?
2. Có cần bật ở cấp organization, project hay workspace không?
3. Có yêu cầu role quản trị hoặc quyền đặc biệt không?
4. Có giới hạn số lượng, dung lượng, concurrency hoặc usage không?
5. Có yêu cầu phiên bản Terraform CLI, provider, agent hoặc nền tảng tối thiểu không?
6. Có cần thành phần phụ trợ hoặc tích hợp bên ngoài không?
7. Ai chịu trách nhiệm cấu hình, vận hành, giám sát và hỗ trợ?

Nếu bỏ qua bước xác minh, tổ chức có thể thiết kế pipeline dựa trên tính năng chưa được cấp, đánh giá sai chi phí hoặc giao nhầm trách nhiệm vận hành.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Cần xác minh ở đâu |
|---|---|---|
| Plan hoặc subscription | Gói dịch vụ SaaS và các quyền lợi đi kèm | Subscription, order form, billing/admin portal |
| Edition hoặc license | Quyền sử dụng bản self-managed và điều kiện hợp đồng | License agreement, license file/portal, hợp đồng |
| Entitlement | Quyền sử dụng một capability hoặc nhóm tính năng | Feature matrix, contract, tenant/organization settings |
| Feature availability | Tính năng có trong sản phẩm và phiên bản đang dùng | Product documentation và release notes |
| Configuration | Tính năng đã được bật và cấu hình cho tenant/scope | Organization, project, workspace hoặc admin settings |
| Permission | Người hoặc team có quyền sử dụng/cấu hình tính năng | RBAC, team permissions, workspace/project roles |
| Quota hoặc limit | Giới hạn kỹ thuật hoặc mức sử dụng tối đa | Product limits, usage page, contract |
| Billable usage | Đại lượng được dùng để tính phí theo điều khoản hiện hành | Billing/usage report và order form |

Các khái niệm này không thay thế cho nhau. Một tính năng có thể tồn tại trong phiên bản đang chạy nhưng không nằm trong entitlement hiện tại; hoặc đã được cấp nhưng chưa bật, chưa cấu hình hay người dùng chưa có quyền truy cập.

### 1.2. Không suy luận entitlement từ tên gói hoặc ảnh chụp giao diện

Tên plan, edition, feature bundle và cách tính usage có thể thay đổi theo thời gian. Một bài hướng dẫn cũ hoặc ảnh chụp màn hình của organization khác không chứng minh quyền hiện tại của tổ chức.

Dùng nguồn theo thứ tự:

- Hợp đồng, order form, license và phụ lục hiện hành.
- Subscription hoặc entitlement hiển thị trong trang quản trị của tenant.
- Feature matrix và product documentation tương ứng với sản phẩm/phiên bản.
- Release notes và tài liệu giới hạn sử dụng.
- Xác nhận bằng văn bản từ account team hoặc support khi điều khoản chưa rõ.

Trang pricing công khai hữu ích để định hướng, nhưng không thay thế điều khoản riêng, giá đã đàm phán, add-on hoặc quyền lợi theo hợp đồng.

## 2. Xác định đúng sản phẩm, phiên bản và môi trường

Trước khi kiểm tra tính năng, phải xác định đang làm việc với HCP Terraform SaaS hay Terraform Enterprise self-managed.

### 2.1. HCP Terraform

HCP Terraform là dịch vụ SaaS. HashiCorp vận hành control plane và hạ tầng dịch vụ theo điều khoản, tài liệu vận hành và gói mà khách hàng sử dụng.

Tổ chức vẫn phải quản lý:

- Organization, project, workspace và team.
- VCS connection, variables và credentials.
- Policy, approval và quyền truy cập.
- Provider permissions và cloud account.
- Agent pool nếu dùng agent execution.
- State access, state sharing và quy trình phục hồi theo khả năng dịch vụ.
- Pipeline, repository và quy trình thay đổi.

Không nên hiểu SaaS là nhà cung cấp chịu trách nhiệm thay tổ chức về mọi cấu hình bảo mật, quyền IAM hoặc thay đổi hạ tầng.

### 2.2. Terraform Enterprise

Terraform Enterprise là sản phẩm self-managed. Tổ chức triển khai nền tảng trong hạ tầng do mình kiểm soát và chịu trách nhiệm cho nhiều thành phần vận hành hơn.

Cần ghi nhận:

- Phiên bản TFE đang chạy và license tương ứng.
- Kiến trúc triển khai và các thành phần phụ thuộc.
- Hạ tầng compute, database, object storage hoặc storage backend.
- TLS certificates, DNS, load balancer và network.
- Backup, restore, disaster recovery và retention.
- Monitoring, logging, capacity và upgrade.
- Agent pools và execution environments nếu sử dụng.
- Quy trình hỗ trợ, escalation và bảo trì.

Tính năng khả dụng có thể phụ thuộc đồng thời vào edition/license và phiên bản cài đặt. Không suy ra rằng mọi tính năng có trong HCP Terraform SaaS đều có cùng cách triển khai hoặc cùng điều kiện ở TFE.

### 2.3. Ghi nhận thông tin môi trường

Tạo một hồ sơ môi trường để người kiểm tra biết chính xác đang xác minh điều gì:

| Trường | Ví dụ giá trị cần ghi |
|---|---|
| Sản phẩm | HCP Terraform hoặc Terraform Enterprise |
| Organization/tenant | Tên organization hoặc tenant đang kiểm tra |
| Project/workspace | Phạm vi workspace liên quan |
| Plan/edition | Tên gói hoặc edition hiển thị trong nguồn có thẩm quyền |
| License/subscription | Mã hoặc thời hạn theo hồ sơ nội bộ |
| Product version | Phiên bản TFE nếu self-managed |
| Terraform CLI | Phiên bản dùng trong run |
| Agent version | Phiên bản agent nếu dùng |
| Region/deployment | Region SaaS hoặc vị trí TFE |
| Kiểm tra lúc | Thời điểm đối chiếu |
| Người xác nhận | Admin, procurement, platform owner hoặc account team |

Không ghi token, license secret hoặc credential vào tài liệu inventory. Chỉ lưu định danh và vị trí tham chiếu an toàn tới hồ sơ có quyền truy cập.

## 3. Xác minh entitlement theo nguồn đáng tin cậy

Một quy trình xác minh cần đối chiếu cả quyền thương mại lẫn trạng thái kỹ thuật.

### 3.1. Kiểm tra subscription hoặc license

Với HCP Terraform:

- Xác nhận organization/tenant đang đăng nhập.
- Kiểm tra subscription/plan hiển thị trong trang quản trị hoặc billing phù hợp.
- Đối chiếu ngày hiệu lực, ngày gia hạn và add-on trong hợp đồng.
- Xác nhận organization nào được bao phủ bởi subscription.
- Kiểm tra có trial, evaluation hoặc feature preview đang được dùng không.

Với Terraform Enterprise:

- Xác nhận đúng deployment và phiên bản.
- Kiểm tra license hiện hành và thời hạn.
- Đối chiếu edition, entitlement và điều khoản hợp đồng.
- Xác nhận deployment hoặc môi trường được license cho phép.
- Kiểm tra tài liệu phát hành cho biết feature nào cần phiên bản hoặc license cụ thể.

Nếu giao diện không hiển thị đủ thông tin, yêu cầu admin hoặc account team xác nhận. Không tự suy đoán từ việc một menu item xuất hiện hay biến mất.

### 3.2. Kiểm tra feature matrix và release notes

Đối với từng capability, ghi nhận:

- Sản phẩm hỗ trợ: HCP Terraform, TFE hoặc cả hai.
- Điều kiện plan/edition/license.
- Phiên bản tối thiểu hoặc trạng thái preview/deprecated.
- Scope áp dụng: organization, project, workspace, run hay agent pool.
- Yêu cầu cấu hình hoặc tích hợp.
- Quyền cần có để bật và sử dụng.
- Giới hạn, dependency và điều kiện network.
- Hành vi khi feature bị tắt hoặc entitlement hết hạn.

Nếu tài liệu có nhiều phiên bản, dùng tài liệu tương ứng với phiên bản triển khai. Release notes có thể nêu tính năng mới, thay đổi mặc định hoặc giới hạn đã thay đổi.

### 3.3. Kiểm tra bằng thử nghiệm không gây tác động

Sau khi có bằng chứng entitlement, thử nghiệm trong organization/project/workspace sandbox:

1. Dùng tài khoản có role phù hợp.
2. Bật capability trong phạm vi test.
3. Thực hiện một workflow tối thiểu.
4. Xác nhận kết quả và log.
5. Kiểm tra quota/usage nếu có.
6. Ghi lại yêu cầu cấu hình và quyền.
7. Tắt hoặc dọn cấu hình test theo quy trình.

Không thử tính năng bằng cách thay đổi workspace production hoặc bật một capability có thể phát sinh phí mà chưa có người chịu trách nhiệm xác nhận.

## 4. Phạm vi tính năng: organization, project, workspace, run và agent

Một capability có thể được cấp ở cấp subscription nhưng cấu hình và sử dụng tại một scope cụ thể. Cần biết phạm vi của từng cài đặt.

### 4.1. Organization scope

Các cấu hình cấp organization thường ảnh hưởng tới nhiều project/workspace, ví dụ:

- Authentication và SSO.
- Team membership hoặc SCIM provisioning.
- Policy sets được chia sẻ.
- Variable sets có phạm vi rộng.
- Private registry hoặc cấu hình chung.
- Audit và tích hợp quản trị.
- Agent pools hoặc các thiết lập chung tùy sản phẩm.

Thay đổi ở cấp organization có thể ảnh hưởng diện rộng. Chỉ cấp quyền quản trị cho nhóm platform/security có trách nhiệm và cần review trước khi thay đổi.

### 4.2. Project scope

Project giúp nhóm workspace theo team, ứng dụng hoặc ranh giới quản trị. Tùy khả năng sản phẩm và entitlement, một số quyền, policy, variable set hoặc thiết lập có thể được gắn ở cấp project.

Cần kiểm tra liệu setting được kế thừa xuống workspace hay chỉ áp dụng cho project. Không giả định mọi tính năng có cùng mô hình kế thừa.

### 4.3. Workspace scope

Workspace thường là nơi gắn một stack với state, run history, variables, VCS connection và execution settings.

Khi xác minh feature ở workspace, kiểm tra:

- Workspace có đúng organization/project không?
- Workspace có đúng VCS repository, branch và working directory không?
- Run mode là remote, local hay agent?
- Workspace có được gán policy, variable set hoặc agent pool không?
- Team nào được đọc state, xem plan, apply hoặc sửa setting?
- Có quota hoặc giới hạn riêng cho workspace không?

### 4.4. Run và agent pool scope

Một số tính năng chỉ được sử dụng khi run đáp ứng điều kiện cụ thể hoặc workspace được gán agent pool phù hợp. Ví dụ, remote execution, run tasks, policy checks hoặc dynamic credentials có thể có yêu cầu cấu hình theo run/workspace.

Agent pool có thể là ranh giới network và execution. Kiểm tra workspace nào được phép dùng pool, agent có healthy/capacity phù hợp không và ai có quyền sửa mapping.

## 5. Xác minh capability theo nhóm

Không nên kiểm tra một checkbox chung cho toàn sản phẩm. Hãy phân loại các nhu cầu thành nhóm và đối chiếu điều kiện từng nhóm.

| Nhóm capability | Câu hỏi cần xác minh |
|---|---|
| Workspace và remote state | Có bao nhiêu workspace/stack được quản lý? Có giới hạn hoặc điều kiện state sharing nào? |
| Remote execution | Có hỗ trợ remote runs và phiên bản CLI phù hợp không? |
| Agent execution | Có quyền sử dụng agent pool, số agent hoặc tính năng liên quan không? |
| VCS integration | Có hỗ trợ provider VCS, repository connection và trigger cần thiết không? |
| Private registry | Có thể publish/consume private modules và providers theo nhu cầu không? |
| Policy-as-code | Có hỗ trợ policy framework, policy sets và enforcement mode cần dùng không? |
| Run tasks | Có tích hợp các bước kiểm tra bên ngoài trong lifecycle run không? |
| Cost estimation | Có capability và dữ liệu provider cần thiết để ước tính chi phí không? |
| Dynamic credentials | Có tích hợp OIDC/workload identity với cloud provider đang dùng không? |
| SSO/SCIM/RBAC | Có hỗ trợ mô hình danh tính, nhóm và quyền mong muốn không? |
| Audit và reporting | Có log, export hoặc retention đáp ứng yêu cầu kiểm toán không? |
| Private networking | Có agent hoặc mô hình kết nối phù hợp private endpoint không? |

Các nhóm trên là danh sách kiểm tra nhu cầu, không phải khẳng định tất cả đều thuộc một gói cụ thể. Feature matrix, hợp đồng và phiên bản triển khai mới là căn cứ xác nhận.

### 5.1. Policy-as-code và governance

Nếu yêu cầu policy-as-code, cần xác minh:

- Policy framework được hỗ trợ và cách quản lý policy.
- Có thể áp dụng policy ở organization/project/workspace nào.
- Có chế độ advisory và enforcement phù hợp không.
- Có thể tạo exception hoặc override không, và ai được quyền.
- Policy evaluation có xuất hiện trong run history/audit không.
- Có giới hạn số policy, thời gian chạy hoặc tích hợp nào không.

Không chỉ xác minh policy engine tồn tại. Cần thử một policy cho phép và một policy từ chối trên workspace test để chứng minh enforcement hoạt động đúng.

### 5.2. Run tasks và tích hợp bên ngoài

Nếu pipeline cần quét bảo mật, kiểm tra chất lượng hoặc gọi dịch vụ ngoài trong run lifecycle, hãy kiểm tra:

- Run task được gọi ở giai đoạn nào.
- Có thể block run hay chỉ báo cáo kết quả.
- Endpoint có truy cập được từ execution environment không.
- Authentication và secret của tích hợp được lưu ở đâu.
- Timeout, retry và failure behavior là gì.
- Có giới hạn số lần gọi hoặc cấu hình theo workspace không.

Một tích hợp có thể được cấp nhưng vẫn thất bại do network, TLS, token, timeout hoặc endpoint không tương thích.

### 5.3. SSO, SCIM, RBAC và audit

Đối với yêu cầu enterprise governance, xác minh cụ thể:

- Identity provider và giao thức SSO được hỗ trợ.
- SCIM có tự động tạo, cập nhật và thu hồi membership không.
- Team mapping có thể ánh xạ tới organization/project/workspace không.
- Quyền đọc state và quyền apply có tách được không.
- Audit log bao phủ những loại sự kiện nào.
- Log retention và export có đáp ứng yêu cầu nội bộ không.
- Quyền admin và break-glass được kiểm soát ra sao.

Có SSO không tự động có nghĩa đã có SCIM, audit export hoặc RBAC chi tiết. Xác minh từng yêu cầu độc lập.

## 6. Phân biệt feature availability, quota, limit và usage

Một tính năng được cấp không có nghĩa có thể sử dụng không giới hạn. Cần tách bốn khái niệm:

- **Availability:** capability có sẵn trong sản phẩm/gói.
- **Quota:** lượng tài nguyên được cấp hoặc giới hạn theo hợp đồng/tài khoản.
- **Technical limit:** giới hạn hệ thống như kích thước, concurrency, timeout hoặc rate limit.
- **Usage/billing metric:** đại lượng được theo dõi hoặc dùng để tính phí.

Ví dụ, organization có thể được phép dùng agent execution nhưng vẫn cần kiểm soát capacity agent, concurrency hoặc tài nguyên runner. Tương tự, có quyền tạo workspace không có nghĩa mọi số lượng workspace đều nằm trong cùng mức phí.

### 6.1. Xây dựng usage inventory

Liệt kê các đại lượng thực sự có liên quan tới sản phẩm và hợp đồng hiện tại:

- Managed resources hoặc resource count nếu được dùng làm billing metric.
- Số người dùng/seat nếu gói tính theo người dùng.
- Workspace, project hoặc organization limits nếu có.
- Concurrent runs hoặc execution capacity.
- Agent pools và agent capacity.
- Lưu trữ, state versions hoặc artifact retention nếu bị giới hạn.
- API requests, run tasks hoặc các dịch vụ tích hợp nếu có quota.
- Support tier, add-on và thời hạn license.

Không giả định mọi đại lượng trên đều được tính phí. Một số chỉ là technical limit; một số chỉ áp dụng trong một plan; một số có thể không tồn tại trong hợp đồng của tổ chức.

### 6.2. Theo dõi usage và cảnh báo

Thiết lập owner và ngưỡng theo dữ liệu thực tế:

1. Xác định nguồn usage chính thức.
2. Ghi lại kỳ đo và đơn vị.
3. Theo dõi baseline và xu hướng.
4. Đặt ngưỡng cảnh báo trước khi chạm quota hoặc giới hạn.
5. Dự báo mức sử dụng khi onboarding workspace mới.
6. Rà soát resource/workspace không còn dùng.
7. Xác nhận chi phí với procurement/finance trước khi mở rộng.

Không dùng số liệu ước tính từ một giao diện cũ hoặc một báo cáo khác organization làm số liệu cam kết.

## 7. Trách nhiệm vận hành với HCP Terraform SaaS

Trong mô hình SaaS, HashiCorp vận hành nền tảng dịch vụ theo hợp đồng và tài liệu dịch vụ. Khách hàng vẫn chịu trách nhiệm về cách sử dụng nền tảng và hạ tầng được Terraform quản lý.

### 7.1. Phần nhà cung cấp vận hành

Phạm vi cụ thể theo hợp đồng và dịch vụ hiện hành, thường bao gồm vận hành control plane và hạ tầng SaaS, bảo trì dịch vụ, cập nhật nền tảng và xử lý các vấn đề thuộc dịch vụ do nhà cung cấp quản lý.

Không suy ra rằng nhà cung cấp sẽ:

- Thiết kế IAM policy của cloud account cho tổ chức.
- Bảo đảm HCL không gây xóa resource.
- Quản lý VCS repository hoặc branch protection.
- Quản lý credential của workload.
- Sửa policy, module hoặc provider configuration của khách hàng.
- Điều tra mọi lỗi ứng dụng hoặc API của cloud.

### 7.2. Phần khách hàng vận hành

Tổ chức thường vẫn chịu trách nhiệm:

- Organization, project, workspace và team configuration.
- VCS connection, branch protection và review.
- Cloud IAM, provider credentials và dynamic credential trust.
- Variables, secret handling và rotation.
- Policy sets, approval và run tasks.
- Agent pools nếu sử dụng.
- Resource, state sharing và dependency giữa stack.
- Quota/usage monitoring và cost management.
- Incident response cho cấu hình và resource thuộc phạm vi mình quản lý.

### 7.3. Kiểm tra SLA, support và data handling

Trước khi đưa nền tảng vào production, xác nhận:

- SLA và định nghĩa availability.
- Kênh support, severity và response target.
- Lịch bảo trì và thông báo thay đổi.
- Data residency hoặc vùng xử lý dữ liệu.
- Encryption và key management theo dịch vụ.
- Backup, retention và quy trình restore.
- Security/compliance reports mà tổ chức cần.
- Cách thông báo incident và xử lý dữ liệu sau khi chấm dứt dịch vụ.

Các cam kết cụ thể phải lấy từ hợp đồng và tài liệu dịch vụ hiện hành. Không tự suy diễn SLA hoặc thời gian hỗ trợ từ tên plan.

## 8. Trách nhiệm vận hành với Terraform Enterprise self-managed

Với TFE self-managed, tổ chức chịu trách nhiệm vận hành ứng dụng nền tảng cùng các thành phần hạ tầng liên quan.

### 8.1. Hạ tầng và tính sẵn sàng

Platform team cần thiết kế và vận hành:

- Compute và capacity cho application services.
- Database và storage theo kiến trúc được hỗ trợ.
- Object storage hoặc nơi lưu trữ state/artifact theo cấu hình.
- Load balancer, DNS và TLS certificates.
- Network, firewall, proxy và outbound access.
- Backup, restore và disaster recovery.
- Monitoring, log collection và alerting.
- Scaling và capacity planning.

Kiến trúc cụ thể phụ thuộc phiên bản TFE và mô hình triển khai được hỗ trợ. Không tự thay đổi database, storage hoặc topology ngoài hướng dẫn sản phẩm.

### 8.2. Nâng cấp và tương thích

Tổ chức cần lập lịch:

- Đọc release notes và upgrade path.
- Kiểm tra phiên bản Terraform CLI tương thích.
- Kiểm tra agent version và provider/module behavior.
- Thử upgrade trong môi trường staging.
- Sao lưu và xác minh khả năng restore.
- Đánh giá downtime hoặc run interruption.
- Lên kế hoạch rollback/recovery nếu upgrade thất bại.

Không nâng cấp production chỉ dựa trên việc có phiên bản mới. Xác định compatibility và quy trình chuyển đổi theo tài liệu chính thức của phiên bản.

### 8.3. Bảo mật và vận hành hệ thống

TFE operator cần quản lý:

- Admin access và break-glass.
- TLS certificate, secret và encryption key.
- Network segmentation và egress.
- Host/container hardening theo mô hình triển khai.
- Database credentials và backup access.
- Agent token và execution isolation.
- Audit logs và log retention.
- Vulnerability/patch management.
- Incident response và support escalation.

Việc TFE chạy trong mạng riêng không tự làm nó an toàn. Cần kiểm soát người có thể truy cập control plane, runner, state, logs và database.

## 9. Ma trận phân công trách nhiệm

Một ma trận RACI đơn giản giúp tránh việc một hạng mục không có owner. RACI cần được điều chỉnh theo tổ chức và hợp đồng.

| Hoạt động | Nhà cung cấp HCP Terraform | Platform team khách hàng | Cloud/app team | Security/procurement |
|---|---|---|---|---|
| Vận hành SaaS control plane | R/A theo dịch vụ | C | I | I |
| Quản lý organization/workspace | I | R/A | C | C |
| Cloud IAM và provider role | I | C | R/A | C |
| HCL, module và resource design | I | C | R/A | C |
| VCS và pipeline | I | R/A | R/C | C |
| Policy và approval | I | R | R/C | A/C |
| Agent host/network nếu có | I | R/A | C | C |
| TFE infrastructure/DB/backup | Không áp dụng như SaaS | R/A | I | C |
| License/subscription và renewal | C | C | I | R/A |
| Support case thuộc nền tảng | R theo support agreement | R/C | C | I |

Trong bảng, R là người thực hiện, A là người chịu trách nhiệm cuối cùng, C là bên tham vấn và I là bên được thông báo. Với HCP Terraform, nhà cung cấp chỉ chịu trách nhiệm trong phạm vi dịch vụ và hợp đồng. Với TFE, trách nhiệm vận hành nền tảng chủ yếu thuộc tổ chức triển khai.

## 10. Đánh giá tính phù hợp theo tình huống

Chọn sản phẩm và capability dựa trên yêu cầu thực tế, không dựa vào danh sách tính năng dài nhất.

| Nhu cầu | Câu hỏi quyết định | Hướng đánh giá |
|---|---|---|
| Muốn giảm vận hành control plane | Có chấp nhận SaaS và điều khoản data handling không? | Đánh giá HCP Terraform |
| Cần control plane self-managed | Có đội ngũ vận hành DB, storage, backup, upgrade và HA không? | Đánh giá Terraform Enterprise |
| Resource nằm trong private network | Worker SaaS có route phù hợp không? | Đánh giá agent execution hoặc TFE network placement |
| Cần policy enforcement | Policy framework có entitlement, scope và enforcement mode cần thiết không? | Kiểm tra policy capability và test sandbox |
| Cần SSO/SCIM | Identity provider và quy trình joiner/mover/leaver có được hỗ trợ không? | Kiểm tra entitlement, configuration và RBAC |
| Cần audit export | Log bao phủ sự kiện và retention có đáp ứng kiểm toán không? | Đối chiếu gói, cấu hình và integration |
| Cần dynamic credentials | Provider và identity provider có tương thích không? | Thử OIDC trên workspace test |
| Muốn dùng private registry | Phạm vi module/provider và quyền consumer có đáp ứng không? | Kiểm tra registry entitlement và access |
| Có giới hạn chi phí | Usage metric và quota có được xác định trong hợp đồng không? | Dùng usage report và procurement review |

Một quyết định tốt cần ghi cả lợi ích, chi phí, giới hạn, rủi ro, trách nhiệm vận hành và phương án thay thế.

## 11. Quy trình xác minh trước khi đưa vào production

Có thể dùng quy trình sau cho mỗi capability hoặc yêu cầu nền tảng:

1. **Mô tả nhu cầu:** viết rõ workflow hoặc control cần có và lý do.
2. **Xác định sản phẩm:** HCP Terraform hay Terraform Enterprise; ghi organization hoặc deployment.
3. **Xác minh hợp đồng:** đối chiếu plan/edition, entitlement, add-on, thời hạn và điều kiện.
4. **Xác minh phiên bản:** kiểm tra product version, Terraform CLI, provider và agent.
5. **Xác định scope:** organization, project, workspace, run hay agent pool.
6. **Kiểm tra permission:** xác định ai có thể bật, cấu hình, sử dụng và xem dữ liệu.
7. **Kiểm tra limit/usage:** xác định quota, technical limit và billable metric.
8. **Kiểm tra dependency:** VCS, identity provider, network, private registry và dịch vụ ngoài.
9. **Thử nghiệm sandbox:** chạy workflow tối thiểu, ghi log và kết quả.
10. **Phân công vận hành:** ghi owner cho configuration, security, backup, upgrade, support và cost.
11. **Phê duyệt production:** platform, security, procurement và application owner review theo phạm vi.
12. **Lập lịch rà soát:** kiểm tra entitlement, usage, license expiry và feature changes định kỳ.

### 11.1. Mẫu bảng xác minh capability

| Trường | Nội dung cần ghi |
|---|---|
| Capability | Tên tính năng hoặc control |
| Business requirement | Nhu cầu mà capability giải quyết |
| Product | HCP Terraform hoặc Terraform Enterprise |
| Plan/edition/license | Nguồn entitlement và thời hạn |
| Product version | Phiên bản cần có |
| Scope | Organization/project/workspace/run/agent |
| Permission owner | Team/role có quyền cấu hình |
| Dependency | VCS, identity, network, API hoặc add-on |
| Limit/usage | Quota, technical limit, billable metric |
| Test evidence | Run ID, log, ảnh chụp hoặc kết quả test |
| Operational owner | Nhóm chịu trách nhiệm vận hành |
| Support path | Kênh escalation và hợp đồng liên quan |
| Review date | Ngày cần xác minh lại |

### 11.2. Điều kiện để đánh dấu đã xác minh

Chỉ đánh dấu capability là VERIFIED khi:

- Có nguồn entitlement hoặc license đáng tin cậy.
- Đã xác nhận sản phẩm và phiên bản.
- Đã xác định scope và permission.
- Đã xác minh limit/usage có liên quan.
- Workflow sandbox đạt kết quả mong đợi.
- Có owner vận hành và support path.
- Không còn giả định chưa được kiểm chứng ảnh hưởng tới production.

Nếu một điều kiện chưa rõ, ghi trạng thái PENDING hoặc NEEDS-CONFIRMATION cùng người chịu trách nhiệm và ngày cần giải quyết. Không chuyển thành VERIFIED chỉ vì tính năng xuất hiện trong menu.

## 12. Lỗi thường gặp khi đánh giá gói dịch vụ và trách nhiệm

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Thấy tính năng trong tài liệu nhưng không dùng được | Chưa có entitlement, chưa bật hoặc thiếu quyền | Đối chiếu contract, settings và RBAC |
| Admin dùng được nhưng team không dùng được | Permission ở scope chưa được cấp | Kiểm tra team/project/workspace roles |
| Sandbox chạy được nhưng production không chạy | Workspace, agent pool, network hoặc permission khác | So sánh cấu hình và scope giữa hai môi trường |
| Có feature nhưng vượt quota | Availability bị nhầm với unlimited usage | Kiểm tra quota, usage report và hợp đồng |
| Tính phí cao hơn dự kiến | Nhầm technical limit với billable metric | Đối chiếu usage definition và billing period |
| HCP Terraform không truy cập private endpoint | Remote worker không có network route phù hợp | Xem agent execution hoặc kiến trúc network khác |
| TFE thiếu tính năng trong tài liệu SaaS | Khác phiên bản, license hoặc mô hình triển khai | Kiểm tra TFE release notes và license |
| SaaS provider bị giao vận hành IAM khách hàng | Nhầm trách nhiệm nhà cung cấp với customer | Phân công rõ cloud IAM owner |
| TFE backup không khôi phục được | Chưa kiểm thử restore hoặc thiếu dependency | Diễn tập recovery theo kiến trúc được hỗ trợ |
| License sắp hết hạn | Không có owner theo dõi renewal | Đặt lịch cảnh báo và procurement owner |
| Feature preview bị dùng trong production | Không phân biệt preview với GA/contractual support | Kiểm tra trạng thái release và support terms |
| Không biết ai chịu trách nhiệm khi run lỗi | Thiếu RACI và escalation path | Gán owner cho platform, cloud, app và vendor support |

## 13. Quản lý thay đổi entitlement và feature theo thời gian

Entitlement và feature availability không phải dữ liệu cố định. Gói dịch vụ có thể được nâng cấp/hạ cấp, license có thể gia hạn, tính năng có thể đổi tên, thay điều kiện, bị deprecate hoặc chuyển sang mô hình tính phí khác.

Thiết lập quy trình quản lý thay đổi:

- Theo dõi thông báo sản phẩm và release notes.
- Rà soát hợp đồng trước renewal hoặc thay đổi subscription.
- Kiểm tra workspace và policy có phụ thuộc feature sắp thay đổi không.
- Đánh giá impact lên VCS, agents, registry, dynamic credentials và pipeline.
- Thử nghiệm trong sandbox trước khi nâng cấp TFE hoặc thay đổi cấu hình lớn.
- Cập nhật RACI, runbook và usage forecast.
- Lưu bằng chứng xác nhận entitlement mới.
- Xác định cách xử lý nếu feature bị mất quyền hoặc license hết hạn.

Không giả định hạ cấp gói chỉ làm mất một menu item. Có thể ảnh hưởng workflow, số lượng tài nguyên, quyền truy cập hoặc khả năng quản trị. Trước khi thay đổi subscription/license, cần xác nhận tác động và kế hoạch chuyển đổi.

## 14. Checklist xác minh gói, tính năng và trách nhiệm

- [ ] Đã xác định rõ HCP Terraform SaaS hay Terraform Enterprise self-managed.
- [ ] Đã xác nhận organization/tenant hoặc deployment chính xác.
- [ ] Plan/edition/license được đối chiếu với hợp đồng hoặc nguồn quản trị chính thức.
- [ ] Đã kiểm tra ngày hiệu lực, thời hạn và add-on.
- [ ] Feature matrix phù hợp sản phẩm và phiên bản đang dùng.
- [ ] Đã phân biệt entitlement, configuration, permission, quota và usage.
- [ ] Đã xác định capability áp dụng ở organization, project, workspace, run hay agent scope.
- [ ] Đã kiểm tra VCS, policy, run tasks, registry, agents, SSO/SCIM, audit và dynamic credentials theo nhu cầu.
- [ ] Đã xác định technical limits và billable metrics thực tế.
- [ ] Đã thử nghiệm capability trong sandbox.
- [ ] HCP SaaS và TFE có RACI riêng cho trách nhiệm vận hành.
- [ ] Có owner cho IAM, VCS, variables, policies, agents và state.
- [ ] TFE có owner cho infrastructure, database, storage, backup, upgrade và monitoring.
- [ ] SLA, support, data handling và escalation được xác nhận theo hợp đồng.
- [ ] Có usage monitoring và lịch rà soát license/subscription.
- [ ] Các capability chưa được xác minh được ghi PENDING/NEEDS-CONFIRMATION.
- [ ] Có quy trình đánh giá impact khi entitlement, plan hoặc phiên bản thay đổi.

## Tài liệu tham khảo

- [HCP Terraform documentation](https://developer.hashicorp.com/terraform/cloud-docs)
- [Terraform Enterprise documentation](https://developer.hashicorp.com/terraform/enterprise)
- [HCP Terraform: Workspaces](https://developer.hashicorp.com/terraform/cloud-docs/workspaces)
- [HCP Terraform: Teams and Permissions](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/permissions)
- [HCP Terraform: Agents](https://developer.hashicorp.com/terraform/cloud-docs/agents)
- [HCP Terraform: Policy Enforcement](https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement)
- [HCP Terraform: Run Tasks](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/run-tasks)
- [HCP Terraform: Dynamic Provider Credentials](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials)
- [HashiCorp Product Pricing](https://www.hashicorp.com/pricing)
