# Resource ownership

Một nền tảng cloud có thể chứa hàng trăm tài khoản, subscription, project, network, máy ảo, cơ sở dữ liệu, bucket, cluster, workload và dịch vụ được quản lý. Tài nguyên có thể được tạo tự động bởi pipeline, do nhóm phát triển khởi tạo trong vài phút hoặc được cấp bởi nhà cung cấp. Khi không xác định rõ ai chịu trách nhiệm cho từng tài nguyên, tổ chức khó biết ai phê duyệt việc sử dụng, ai bảo vệ dữ liệu, ai xử lý cảnh báo, ai trả chi phí và ai quyết định khi tài nguyên không còn cần thiết.

**Resource ownership (quyền sở hữu và trách nhiệm đối với tài nguyên)** là việc xác định rõ cá nhân hoặc vai trò chịu trách nhiệm nghiệp vụ đối với mục đích, phạm vi, rủi ro và vòng đời của tài nguyên cloud/platform; đồng thời phân công các vai trò vận hành, quản trị kỹ thuật, bảo mật, tài chính và giám sát để tài nguyên được sử dụng đúng mục đích và được kiểm soát xuyên suốt vòng đời.

Trong module SECURITY_GOVERNANCE_RISK, resource ownership là một cơ chế quản trị giúp liên kết tài sản công nghệ với chủ sở hữu dịch vụ, dữ liệu, rủi ro, kiểm soát và bằng chứng. Quyền sở hữu cần rõ từ lúc đề xuất và tạo tài nguyên đến khi thay đổi, chuyển giao, ngừng sử dụng và xóa. Một tài nguyên không có owner rõ ràng thường trở thành điểm mù về bảo mật, chi phí, tuân thủ và khả năng phục hồi.

## 1. Resource ownership là gì?

Resource ownership là trách nhiệm giải trình đối với một tài nguyên hoặc nhóm tài nguyên trong phạm vi xác định. Owner cần bảo đảm tài nguyên có mục đích hợp lệ, có người chịu trách nhiệm, được phân loại phù hợp, được bảo vệ theo rủi ro, có ngân sách và được xử lý đúng khi không còn cần thiết.

Trong cloud, resource có thể là:

- Tài khoản cloud, organization, tenant, subscription, project hoặc resource group.
- Máy ảo, container, Kubernetes cluster, node pool và workload.
- Network, subnet, firewall, load balancer, gateway và kết nối riêng.
- Object storage, block storage, file share, database và data warehouse.
- Dịch vụ định danh, khóa mã hóa, secret, certificate và tài khoản dịch vụ.
- Logging, monitoring, backup, recovery và security services.
- API, serverless function, queue, messaging và dịch vụ tích hợp.
- Tài nguyên nền tảng dùng chung cho nhiều nhóm hoặc nhiều sản phẩm.

Owner có thể chịu trách nhiệm cho một tài nguyên đơn lẻ, một dịch vụ hoặc một nhóm tài nguyên được quản lý như một đơn vị. Cấp độ ownership phải đủ rõ để quyết định, xử lý sự cố và theo dõi chi phí. Không nhất thiết mỗi thành phần kỹ thuật nhỏ đều có một owner khác nhau; các tài nguyên có cùng mục đích và trách nhiệm có thể được quản lý theo một service owner với metadata và ranh giới cụ thể.

## 2. Vì sao phải xác định owner cho tài nguyên cloud?

Cloud cho phép tạo và thay đổi tài nguyên nhanh chóng. Nếu tốc độ cấp phát vượt quá khả năng quản trị, tổ chức có thể tích lũy tài nguyên không rõ mục đích, tài khoản đặc quyền không được rà soát, dữ liệu không có người chịu trách nhiệm hoặc dịch vụ tiếp tục chạy sau khi dự án kết thúc.

Resource ownership giúp:

1. **Làm rõ trách nhiệm:** biết ai chịu trách nhiệm nghiệp vụ, ai vận hành và ai có quyền phê duyệt.
2. **Kiểm soát bảo mật:** xác định người xử lý cảnh báo, lỗ hổng, quyền truy cập và sự cố liên quan đến tài nguyên.
3. **Bảo vệ dữ liệu:** xác định Data Owner, mức phân loại, mục đích sử dụng và yêu cầu lưu giữ.
4. **Quản lý chi phí:** gắn mức sử dụng với đơn vị, sản phẩm, dự án hoặc cost center chịu trách nhiệm.
5. **Đáp ứng tuân thủ:** truy xuất phạm vi tài nguyên, chủ sở hữu, vị trí dữ liệu, kiểm soát và bằng chứng.
6. **Duy trì tính liên tục:** xác định người quyết định mức sẵn sàng, backup, RTO/RPO và khôi phục.
7. **Ngăn tài nguyên mồ côi:** phát hiện tài nguyên không còn owner hoặc không còn mục đích.
8. **Hỗ trợ thay đổi và thu hồi:** biết ai xác nhận ảnh hưởng khi chuyển môi trường, đổi dịch vụ hoặc xóa tài nguyên.
9. **Tăng khả năng kiểm toán:** cung cấp hồ sơ về quyết định tạo, sử dụng, thay đổi và ngừng tài nguyên.

Nếu ownership không rõ, các nhóm thường giả định nhóm khác sẽ xử lý. Khi xảy ra sự cố, thời gian tìm người có thẩm quyền có thể kéo dài; khi phát sinh chi phí, không đơn vị nào nhận trách nhiệm; khi dữ liệu cần xóa, không biết ai có quyền phê duyệt.

## 3. Phân biệt owner, custodian, operator và approver

Một sai lầm phổ biến là coi người tạo tài nguyên, người có quyền quản trị cloud và owner là cùng một vai trò. Các vai trò này có thể khác nhau.

| Vai trò | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Business/Service Owner | Chịu trách nhiệm nghiệp vụ về mục đích, kết quả, rủi ro, mức dịch vụ và vòng đời | Chủ sở hữu dịch vụ thanh toán |
| Resource Owner | Chịu trách nhiệm đối với tài nguyên hoặc nhóm tài nguyên theo phạm vi được giao; bảo đảm có mục đích và owner hợp lệ | Owner của project cloud hoặc database phục vụ dịch vụ |
| Data Owner | Chịu trách nhiệm nghiệp vụ về dữ liệu, phân loại, mục đích, quyền sử dụng và retention | Chủ sở hữu dữ liệu khách hàng |
| Technical Custodian | Quản trị kỹ thuật, cấu hình, lưu trữ, backup và bảo trì theo yêu cầu | Nhóm Cloud Operations quản lý cluster |
| Operator | Thực hiện các tác vụ vận hành được ủy quyền | Kỹ sư triển khai workload theo runbook |
| Security Owner/Advisor | Xác định yêu cầu bảo mật, giám sát rủi ro và tư vấn kiểm soát | Cloud Security hoặc Security Architecture |
| Cost/FinOps Owner | Theo dõi ngân sách, phân bổ và tối ưu chi phí | FinOps hoặc quản lý cost center |
| Approver/Change Authority | Phê duyệt cấp phát, thay đổi hoặc ngoại lệ theo thẩm quyền | Chủ sở hữu dịch vụ hoặc hội đồng thay đổi |

Trong tổ chức nhỏ, một người có thể kiêm nhiều vai trò. Tuy nhiên, cần phân tách quyền với các quyết định trọng yếu như cấp quyền đặc quyền, phê duyệt ngoại lệ, thay đổi bảo mật và xóa dữ liệu. Người vận hành tài nguyên không mặc nhiên có quyền quyết định mục đích nghiệp vụ hoặc chấp nhận rủi ro thay cho owner.

## 4. Ownership trong mô hình cloud shared responsibility

Cloud provider và khách hàng chia sẻ trách nhiệm bảo mật theo loại dịch vụ. Phạm vi cụ thể thay đổi giữa IaaS, PaaS, SaaS và từng nhà cung cấp. Resource ownership cần chỉ rõ phần nào do nhà cung cấp quản lý, phần nào thuộc tổ chức và phần nào cần phối hợp.

| Mô hình | Nhà cung cấp thường chịu trách nhiệm | Khách hàng thường chịu trách nhiệm |
|---|---|---|
| IaaS | Cơ sở vật lý, trung tâm dữ liệu, hạ tầng nền và lớp ảo hóa theo dịch vụ | Hệ điều hành khách, cấu hình mạng, ứng dụng, dữ liệu, định danh và quyền truy cập |
| PaaS | Hạ tầng nền, hệ điều hành hoặc runtime được quản lý theo dịch vụ | Ứng dụng, dữ liệu, cấu hình dịch vụ, định danh và quyền truy cập của khách hàng |
| SaaS | Ứng dụng và phần lớn nền tảng vận hành theo phạm vi dịch vụ | Người dùng, quyền truy cập, cấu hình tenant, dữ liệu, tích hợp và cách sử dụng dịch vụ |

Đây là mô hình khái quát. Ranh giới thực tế phải được xác minh trong tài liệu dịch vụ, hợp đồng, ma trận trách nhiệm và điều khoản hỗ trợ của nhà cung cấp.

Ví dụ, nhà cung cấp SaaS có thể vận hành hạ tầng và vá ứng dụng, nhưng tổ chức vẫn phải quản lý ai được cấp tài khoản, dữ liệu nào được tải lên, cấu hình chia sẻ, xác thực, retention và quy trình chấm dứt quyền truy cập. Việc thuê dịch vụ không chuyển giao toàn bộ trách nhiệm quản trị dữ liệu và rủi ro.

## 5. Cấp độ ownership trong cấu trúc cloud/platform

Tài nguyên cloud thường được tổ chức theo nhiều cấp. Ownership cần được xác định ở cấp đủ cao để quản trị tổng thể và đủ thấp để xử lý công việc cụ thể.

Một cấu trúc minh họa:

```text
Cloud Organization / Tenant
        │
        ├── Management Group / Folder
        │       │
        │       ├── Account / Subscription / Project
        │       │       │
        │       │       ├── Network / Security Boundary
        │       │       ├── Compute / Kubernetes
        │       │       ├── Database / Storage
        │       │       └── Application / Workload
        │       │
        │       └── Shared Platform Services
        │
        └── Organization-wide Identity / Logging / Policy
```

Ở cấp tổ chức, cần owner cho tenant hoặc organization, chính sách nền, identity và logging dùng chung. Ở cấp account/subscription/project, cần xác định đơn vị chịu trách nhiệm chi phí, mục đích và phạm vi. Ở cấp workload hoặc dataset, cần xác định service owner, data owner và người vận hành.

Không nên giả định cấu trúc phân cấp giống nhau giữa các nhà cung cấp. Các tên như account, subscription, project, folder, organization hoặc resource group có ý nghĩa kỹ thuật riêng. Khi xây dựng mô hình ownership, cần ánh xạ cấu trúc thực tế của từng nền tảng vào một mô hình quản trị chung của tổ chức.

## 6. Xác định phạm vi và đơn vị quản lý ownership

Trước khi gán owner, cần xác định tài nguyên nào được quản lý độc lập và tài nguyên nào thuộc một dịch vụ hoặc nền tảng lớn hơn.

Các câu hỏi cần trả lời:

- Tài nguyên phục vụ sản phẩm, quy trình hoặc dịch vụ nào?
- Tài nguyên có xử lý dữ liệu nào và mức phân loại ra sao?
- Có phải tài nguyên dùng chung cho nhiều nhóm không?
- Ai quyết định mục đích và thay đổi nghiệp vụ?
- Ai vận hành kỹ thuật và xử lý cảnh báo?
- Ai chịu trách nhiệm ngân sách và cost center?
- Tài nguyên có phụ thuộc nhà cung cấp hoặc dịch vụ bên ngoài không?
- Khi owner rời tổ chức hoặc chuyển vai trò, ai tiếp nhận?
- Khi dịch vụ ngừng hoạt động, tài nguyên được chuyển giao hay xóa?

### 6.1. Tài nguyên dùng chung

Một network hub, identity platform, logging service hoặc Kubernetes cluster có thể phục vụ nhiều sản phẩm. Khi đó cần một platform owner chịu trách nhiệm tổng thể, cùng các service owner hoặc tenant owner chịu trách nhiệm về workload và dữ liệu của mình.

Phải phân định rõ trách nhiệm đối với cấu hình nền, phân quyền, chi phí dùng chung, thay đổi ảnh hưởng nhiều tenant, backup, giám sát và xử lý sự cố. Không nên gán nhiều owner ngang nhau mà không xác định ai là người quyết định cuối cùng.

### 6.2. Tài nguyên tạm thời

Tài nguyên phục vụ kiểm thử, thử nghiệm hoặc pipeline ngắn hạn vẫn cần owner hoặc workload identity có thể truy nguyên. Cần gắn thời hạn tồn tại, mục đích, môi trường, người chịu trách nhiệm và cơ chế tự động thu hồi. “Tạm thời” không có nghĩa là được bỏ qua kiểm soát truy cập, dữ liệu và chi phí.

## 7. Resource tagging và metadata ownership

Tagging là cách gắn metadata có cấu trúc vào tài nguyên để hỗ trợ nhận diện, phân bổ chi phí, quản trị bảo mật và tự động hóa. Tag không tự tạo ra ownership nếu giá trị không được xác minh hoặc không có quy trình duy trì.

Một bộ tag tối thiểu có thể gồm:

| Tag/metadata | Mục đích | Ví dụ giá trị |
|---|---|---|
| `owner` | Người hoặc nhóm chịu trách nhiệm | `team-payments` |
| `service` | Dịch vụ hoặc sản phẩm được hỗ trợ | `payment-api` |
| `environment` | Môi trường vận hành | `prod`, `test`, `dev` |
| `cost_center` | Đơn vị chịu chi phí | `CC-240` |
| `data_classification` | Mức phân loại dữ liệu | `confidential` |
| `criticality` | Mức độ trọng yếu | `high` |
| `managed_by` | Nhóm hoặc hệ thống quản lý | `platform-ops` |
| `created_by` | Người hoặc pipeline tạo | `pipeline-release` |
| `created_at` | Thời điểm tạo | Timestamp theo chuẩn tổ chức |
| `expiry_date` | Ngày hết hạn với tài nguyên tạm thời | Ngày theo định dạng thống nhất |
| `lifecycle_status` | Trạng thái vòng đời | `active`, `retiring`, `decommissioned` |
| `data_residency` | Yêu cầu/vùng dữ liệu nếu áp dụng | Mã vùng theo taxonomy nội bộ |

Tên tag và tập giá trị cần được chuẩn hóa. Nên dùng danh mục giá trị hợp lệ, kiểm tra tự động và tránh lưu thông tin cá nhân hoặc bí mật trong tag. Không nên dùng email cá nhân hoặc tên nhân viên làm owner duy nhất nếu có thể dùng nhóm hoặc vai trò ổn định, kèm đầu mối hiện tại trong hệ thống quản lý.

### 7.1. Tag bắt buộc và kiểm tra tự động

Tổ chức có thể định nghĩa tag bắt buộc theo loại tài nguyên hoặc môi trường. Policy engine hoặc pipeline có thể từ chối tạo tài nguyên production khi thiếu owner, service, environment hoặc classification. Với tài nguyên được tạo bởi nhà cung cấp hoặc dịch vụ không hỗ trợ tag, cần cơ chế metadata thay thế trong inventory.

### 7.2. Kiểm tra chất lượng metadata

Không chỉ kiểm tra tag có tồn tại. Cần xác minh owner còn hoạt động, service ID hợp lệ, cost center còn hiệu lực, ngày hết hạn có giá trị và classification phù hợp. Tag sai hoặc lỗi thời có thể khiến báo cáo chi phí và bảo mật gây hiểu nhầm.

## 8. Quy trình gán ownership khi cấp phát tài nguyên

Ownership cần được thiết lập trước hoặc cùng thời điểm tài nguyên được tạo. Một quy trình tiêu chuẩn có thể gồm:

1. **Đề xuất:** người yêu cầu nêu mục đích, dịch vụ, môi trường, dữ liệu, thời gian sử dụng và nhu cầu tài nguyên.
2. **Xác định owner:** chỉ định Business/Service Owner, Resource Owner, Data Owner nếu có dữ liệu và Technical Custodian.
3. **Đánh giá:** xem xét mức trọng yếu, phân loại dữ liệu, rủi ro, vị trí, kết nối, chi phí và nghĩa vụ tuân thủ.
4. **Phê duyệt:** cấp có thẩm quyền phê duyệt theo loại tài nguyên, môi trường và mức rủi ro.
5. **Cấp phát:** tạo tài nguyên qua quy trình chuẩn, account/project được kiểm soát và cấu hình nền phù hợp.
6. **Gắn metadata:** áp dụng tag, mã dịch vụ, cost center, owner, classification và thời hạn.
7. **Đăng ký:** cập nhật cloud inventory, CMDB hoặc service catalog.
8. **Kiểm tra:** xác minh quyền, logging, backup, monitoring và policy compliance.
9. **Bàn giao:** xác nhận owner và custodian nhận trách nhiệm vận hành.
10. **Theo dõi:** đưa tài nguyên vào lịch rà soát quyền, chi phí, rủi ro và vòng đời.

Nếu không xác định được owner, tài nguyên không nên được đưa vào vận hành production. Trường hợp cần cấp phát khẩn cấp phải dùng cơ chế ngoại lệ có thời hạn, người bảo trợ, biện pháp bù và lịch xác định owner chính thức.

## 9. Ma trận trách nhiệm RACI

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người được tham vấn (Consulted) và người được thông báo (Informed). Mỗi hoạt động nên có một vai trò Accountable rõ ràng.

Ví dụ minh họa:

| Hoạt động | Service Owner | Resource Owner | Platform Ops | Security | FinOps | Change Authority |
|---|---|---|---|---|---|---|
| Xác định mục đích dịch vụ | A | R | C | C | C | I |
| Gán owner và metadata | C | A/R | R | C | C | I |
| Phê duyệt cấp phát | A | R | C | C | C | A* |
| Vận hành và bảo trì | I | A | R | C | I | I |
| Đánh giá cấu hình bảo mật | C | A | R | R/C | I | I |
| Theo dõi chi phí | C | A | C | I | R | I |
| Phê duyệt thay đổi lớn | A | R | R | C | C | A* |
| Ngừng và xóa tài nguyên | A | R | R | C | C | C |

`A*` phụ thuộc mô hình phân quyền; tổ chức phải chỉ định một Accountable cuối cùng cho từng quyết định, tránh có hai vai trò A trong cùng một hoạt động. Bảng là ví dụ để thiết kế, không phải phân quyền mặc định.

## 10. Ownership và quản lý định danh, quyền truy cập

Owner cần bảo đảm quyền truy cập vào tài nguyên phù hợp với trách nhiệm và được rà soát. Tài khoản có quyền quản trị cloud có thể tạo, sửa hoặc xóa nhiều tài nguyên, vì vậy quyền này cần được kiểm soát đặc biệt.

Các nguyên tắc:

- Cấp quyền theo vai trò và nguyên tắc tối thiểu.
- Ưu tiên nhóm định danh và quyền theo chức năng thay vì cấp trực tiếp không kiểm soát.
- Sử dụng MFA và cơ chế xác thực mạnh theo chính sách.
- Tách quyền owner nghiệp vụ với quyền quản trị kỹ thuật khi phù hợp.
- Hạn chế tài khoản dùng chung; dùng danh tính cá nhân hoặc workload identity có thể truy nguyên.
- Quản lý quyền đặc quyền qua quy trình phê duyệt, thời hạn và giám sát.
- Rà soát quyền khi owner đổi vai trò, nhân sự rời tổ chức hoặc dịch vụ thay đổi.
- Ghi nhận quyền truy cập của nhà cung cấp và tài khoản hỗ trợ.

Resource Owner không cần có quyền admin để hoàn thành trách nhiệm. Owner có thể phê duyệt mục đích, rủi ro và thay đổi; Platform Ops thực hiện cấu hình; Security kiểm tra yêu cầu và giám sát. Việc phân tách này giảm nguy cơ một cá nhân tự quyết định và thực hiện mọi thao tác nhạy cảm.

## 11. Ownership và quản trị bảo mật tài nguyên

Owner chịu trách nhiệm bảo đảm tài nguyên được đưa vào hệ thống quản lý bảo mật phù hợp. Việc thực hiện kỹ thuật có thể do custodian hoặc platform team đảm nhiệm, nhưng trách nhiệm giải trình cần rõ.

Các lĩnh vực cần phân công:

### 11.1. Cấu hình an toàn

Xác định baseline áp dụng, người kiểm tra, ngoại lệ và thời hạn khắc phục. Tài nguyên cần được cấu hình theo tiêu chuẩn của tổ chức và được kiểm tra định kỳ hoặc liên tục.

### 11.2. Lỗ hổng và bản vá

Owner cần biết tài nguyên nào thuộc dịch vụ mình, mức độ trọng yếu, SLA xử lý lỗ hổng và người chịu trách nhiệm triển khai. Platform Ops có thể thực hiện vá, nhưng owner dịch vụ cần phối hợp đánh giá tác động và cửa sổ triển khai.

### 11.3. Logging và giám sát

Xác định log nào cần thu thập, nơi lưu, thời hạn, người theo dõi cảnh báo và cách chuyển cấp. Owner cần bảo đảm tài nguyên trọng yếu được tích hợp vào giám sát.

### 11.4. Backup và phục hồi

Owner xác định mức bảo vệ dữ liệu, RTO/RPO, tần suất backup và yêu cầu kiểm thử restore. Custodian triển khai kỹ thuật; owner xác nhận kết quả đáp ứng mục tiêu dịch vụ.

### 11.5. Mã hóa và quản lý khóa

Xác định phân loại dữ liệu, yêu cầu mã hóa, quyền sử dụng khóa, vòng đời khóa và người phê duyệt ngoại lệ. Khóa không nên thuộc trách nhiệm không rõ ràng hoặc phụ thuộc một tài khoản cá nhân không có kế hoạch bàn giao.

### 11.6. Sự cố và ứng phó

Khi tài nguyên có cảnh báo hoặc bị xâm nhập, cần biết ai có quyền cô lập, ai quyết định ảnh hưởng nghiệp vụ, ai thông báo cho khách hàng và ai bảo toàn bằng chứng. Owner cần được liên hệ theo danh bạ trực và cơ chế escalation đã định.

## 12. Ownership và quản trị chi phí (FinOps)

Mỗi tài nguyên tiêu thụ tài nguyên cloud đều có chi phí: compute, storage, network egress, license, managed service, log ingestion hoặc backup. Nếu không gắn với dịch vụ và cost center, tổ chức khó phân bổ và tối ưu chi phí.

Resource ownership hỗ trợ FinOps bằng cách:

- Gắn tài nguyên với service, product, project, team và cost center.
- Xác định ai xem xét ngân sách và biến động chi phí.
- Đặt budget, quota, cảnh báo và giới hạn sử dụng.
- Theo dõi tài nguyên nhàn rỗi, quá cỡ hoặc trùng lặp.
- Xác định ai quyết định tắt, thu nhỏ hoặc xóa tài nguyên.
- Phân bổ chi phí tài nguyên dùng chung theo quy tắc minh bạch.
- Gắn trách nhiệm tối ưu với owner dịch vụ và nhóm kỹ thuật.

### 12.1. Phân bổ chi phí tài nguyên dùng chung

Một nền tảng logging hoặc network hub có thể phục vụ nhiều dịch vụ. Tổ chức cần chọn cách phân bổ phù hợp như theo mức sử dụng đo được, số workload, tỷ lệ cố định hoặc mô hình showback/chargeback. Quy tắc cần được công bố và nhất quán để owner hiểu chi phí thực tế.

### 12.2. Trách nhiệm với ngân sách

Owner không nhất thiết tự vận hành công cụ billing. Tuy nhiên, cần có trách nhiệm xem xét ngân sách, giải thích biến động, quyết định ưu tiên và phê duyệt chi phí vượt ngưỡng. FinOps cung cấp dữ liệu và phương pháp; owner chịu trách nhiệm quyết định nghiệp vụ theo thẩm quyền.

## 13. Ownership trong Infrastructure as Code và nền tảng tự phục vụ

Infrastructure as Code (IaC) cho phép định nghĩa và triển khai tài nguyên bằng mã. Nền tảng tự phục vụ giúp nhóm sản phẩm tạo tài nguyên mà không cần thao tác thủ công từng bước. Điều này làm ownership metadata và guardrails trở nên quan trọng hơn.

Các kiểm soát nên có:

- Module/template chuẩn có trường owner, service, environment, classification và cost center bắt buộc.
- Pipeline xác thực người yêu cầu, quyền triển khai và repository được phê duyệt.
- Policy-as-code kiểm tra region, network exposure, encryption, logging và tag.
- Từ chối hoặc cách ly tài nguyên thiếu owner hoặc vi phạm policy.
- Ghi nhận commit, pipeline run, actor, thời điểm và trạng thái triển khai.
- Quản lý phiên bản module và quy trình thay đổi template.
- Rà soát drift giữa trạng thái thực tế và cấu hình khai báo.
- Bảo đảm owner vẫn được lưu khi tài nguyên được tái tạo hoặc thay thế.

Không nên nhúng tên người dùng hoặc secret vào template. Metadata ownership cần dùng định danh nhóm hoặc mã dịch vụ ổn định; danh bạ owner hiện tại được quản lý ở hệ thống phù hợp.

### 13.1. Ví dụ cấu trúc khai báo

Đoạn YAML minh họa các trường metadata trong một định nghĩa hạ tầng:

```yaml
metadata:
  owner: team-payments
  service: payment-api
  environment: production
  cost_center: CC-240
  data_classification: confidential
  criticality: high
  managed_by: platform-ops
  review_date: 2027-03-31
```

Đây là ví dụ minh họa, không phải schema chung cho mọi cloud provider. Tổ chức cần chuẩn hóa tên trường và cơ chế gắn metadata theo nền tảng đang sử dụng.

## 14. Ownership của tài nguyên dùng chung và nền tảng

Nền tảng cloud thường có các tài nguyên dùng chung như identity, network connectivity, DNS, logging, monitoring, secrets, container registry, CI/CD runner và policy engine. Những tài nguyên này có thể ảnh hưởng đến nhiều dịch vụ.

Mô hình trách nhiệm nên phân biệt:

- **Platform Owner:** chịu trách nhiệm mục tiêu, roadmap, rủi ro và mức dịch vụ của nền tảng dùng chung.
- **Platform Operations:** triển khai, cấu hình, bảo trì, backup và xử lý sự cố kỹ thuật.
- **Tenant/Workload Owner:** chịu trách nhiệm cấu hình, dữ liệu và ứng dụng trong phạm vi tenant/workload.
- **Security Governance:** xác định baseline, kiểm tra policy và theo dõi rủi ro dùng chung.
- **Service Owner:** xác định mức phụ thuộc và tác động khi nền tảng dùng chung gián đoạn.

Với thay đổi có ảnh hưởng diện rộng, cần có cơ chế thông báo, đánh giá tác động, lịch triển khai và rollback. Không nên để platform team tự quyết định thay đổi phá vỡ yêu cầu nghiệp vụ hoặc nghĩa vụ của tenant mà không có quy trình phối hợp.

## 15. Quản lý tài nguyên mồ côi và owner không còn hợp lệ

Orphaned resource (tài nguyên mồ côi) là tài nguyên không còn owner hợp lệ, không rõ mục đích hoặc không còn gắn với dịch vụ đang hoạt động. Tài nguyên mồ côi có thể vẫn tiêu thụ chi phí, chứa dữ liệu hoặc tạo bề mặt tấn công.

Các tình huống thường gặp:

- Nhóm dự án kết thúc nhưng máy ảo, bucket hoặc database vẫn còn.
- Nhân viên tạo tài nguyên cá nhân rồi rời tổ chức.
- Subscription hoặc project không có owner được xác nhận.
- Tài nguyên được tạo tự động nhưng pipeline không gắn metadata.
- Workload đã chuyển sang nền tảng mới nhưng bản cũ chưa được thu hồi.
- Tài nguyên dùng thử hết hạn nhưng vẫn có địa chỉ công khai hoặc dữ liệu.

### 15.1. Phát hiện tài nguyên mồ côi

Có thể phát hiện qua:

- Tag owner hoặc service bị thiếu, sai hoặc không còn tồn tại.
- Tài nguyên không có hoạt động trong thời gian xác định.
- Chi phí tăng nhưng không có owner giải thích.
- Không liên kết được với CMDB, service catalog hoặc project đang hoạt động.
- Owner không phản hồi sau nhiều lần xác minh.
- Tài nguyên có tag hết hạn hoặc trạng thái dự án đã đóng.

Không nên tự động xóa chỉ dựa trên mức sử dụng thấp. Một tài nguyên ít hoạt động có thể là backup, DR, archive hoặc hệ thống dự phòng quan trọng.

### 15.2. Quy trình xử lý

1. Phát hiện và ghi nhận tài nguyên nghi mồ côi.
2. Thu thập metadata, quan hệ phụ thuộc, dữ liệu và chi phí.
3. Tìm owner qua service catalog, CMDB, pipeline, cost center và danh bạ nhóm.
4. Gửi yêu cầu xác nhận theo quy trình và thời hạn.
5. Đánh giá rủi ro nếu tiếp tục giữ, chuyển giao hoặc xóa.
6. Nếu cần, cô lập hoặc hạn chế quyền theo phê duyệt để giảm rủi ro.
7. Chuyển giao cho owner mới hoặc phê duyệt ngừng tài nguyên.
8. Sao lưu/xuất dữ liệu cần thiết và xác nhận legal hold/retention.
9. Xóa theo quy trình, xác minh kết quả và cập nhật inventory.
10. Lưu bằng chứng, chi phí cuối cùng và người phê duyệt.

## 16. Chuyển giao ownership khi thay đổi nhân sự hoặc tổ chức

Ownership có thể bị gián đoạn khi nhân viên nghỉ việc, chuyển nhóm, dịch vụ chuyển chủ sở hữu, công ty tái cấu trúc hoặc nhà cung cấp thay đổi. Tổ chức cần quy trình bàn giao chủ động.

Quy trình bàn giao nên gồm:

- Xác định tài nguyên và dịch vụ người cũ đang sở hữu.
- Xác nhận owner mới và người thay thế dự phòng.
- Chuyển giao tài liệu, kiến trúc, runbook, ngân sách và rủi ro mở.
- Rà soát quyền quản trị, tài khoản dịch vụ, secret và khóa.
- Cập nhật tag, CMDB, service catalog, on-call và danh sách liên hệ.
- Xác nhận trách nhiệm backup, giám sát, sự cố và nhà cung cấp.
- Thu hồi quyền của người cũ theo quy trình IAM.
- Ghi nhận ngày hiệu lực và người phê duyệt bàn giao.

Không nên chỉ đổi trường owner trong tag mà không rà soát quyền và trách nhiệm vận hành. Ngược lại, đổi quyền truy cập mà không cập nhật owner có thể khiến cảnh báo và quyết định vẫn được gửi đến người cũ.

## 17. Ownership trong môi trường multi-cloud và hybrid

Tổ chức có thể sử dụng nhiều nhà cung cấp cloud, trung tâm dữ liệu riêng và dịch vụ SaaS. Mỗi nền tảng có cấu trúc tài nguyên, công cụ inventory, tag và cơ chế IAM khác nhau.

Để quản trị thống nhất, cần:

1. Xây taxonomy chung cho owner, service, environment, classification, criticality và cost center.
2. Ánh xạ trường metadata chung sang tag/label của từng nền tảng.
3. Duy trì inventory tổng hợp, có nguồn và thời điểm đồng bộ.
4. Xác định owner ở cấp dịch vụ và owner kỹ thuật theo từng nền tảng.
5. Quản lý trách nhiệm shared responsibility theo từng dịch vụ cụ thể.
6. Chuẩn hóa quy trình cấp phát, thay đổi, bàn giao và thu hồi.
7. Theo dõi quyền truy cập và tài khoản hỗ trợ xuyên nền tảng.
8. Quản lý chi phí theo dịch vụ và cost center thống nhất.
9. Xác định nơi lưu dữ liệu, backup, DR và luồng chuyển dữ liệu.
10. Kiểm tra định kỳ sự khác biệt giữa inventory trung tâm và nền tảng nguồn.

Không nên ép mọi nền tảng dùng cùng tên tag nếu nhà cung cấp có giới hạn kỹ thuật. Cần có lớp ánh xạ metadata để báo cáo và policy chung vẫn hoạt động.

## 18. Ownership và quản lý vòng đời tài nguyên

Owner cần chịu trách nhiệm xuyên suốt vòng đời, không chỉ tại thời điểm cấp phát.

| Giai đoạn | Trách nhiệm ownership | Bằng chứng điển hình |
|---|---|---|
| Đề xuất | Xác định mục đích, dịch vụ, dữ liệu, môi trường và thời hạn | Yêu cầu cấp phát, business justification |
| Đánh giá | Xác định rủi ro, phân loại, chi phí và yêu cầu tuân thủ | Risk assessment, security review, budget approval |
| Cấp phát | Bảo đảm owner, metadata, quyền và baseline được thiết lập | Provisioning record, tags, policy result |
| Vận hành | Duy trì cấu hình, giám sát, backup, vá lỗi và quyền | Logs, scan reports, access review, restore test |
| Thay đổi | Đánh giá tác động, phụ thuộc và phê duyệt | Change record, approval, test evidence |
| Rà soát | Xác nhận mục đích, owner, chi phí, rủi ro và quyền còn phù hợp | Ownership review, cost review, risk review |
| Chuyển giao | Chuyển trách nhiệm, tài liệu và quyền | Handover record, updated inventory |
| Ngừng hoạt động | Xác nhận dữ liệu, phụ thuộc, retention và xóa | Decommission approval, deletion evidence |

### 18.1. Rà soát ownership định kỳ

Tần suất rà soát nên dựa trên mức trọng yếu và rủi ro. Tài nguyên production, dữ liệu nhạy cảm, tài khoản quản trị và nền tảng dùng chung thường cần được xác minh thường xuyên hơn tài nguyên thử nghiệm có thời hạn ngắn. Ngoài rà soát định kỳ, cần rà soát khi có sự kiện như owner nghỉ việc, thay đổi dịch vụ, sự cố, chuyển nhà cung cấp hoặc thay đổi yêu cầu tuân thủ.

## 19. Quản lý ngoại lệ về ownership

Một số trường hợp chưa thể xác định owner ngay, chẳng hạn phát hiện tài nguyên cũ hoặc tài nguyên được tạo bởi dịch vụ tự động. Ngoại lệ cần có giới hạn và thời hạn.

Hồ sơ ngoại lệ nên ghi:

- Tài nguyên và phạm vi liên quan.
- Lý do chưa xác định hoặc chưa thể chuyển owner.
- Người bảo trợ tạm thời (interim sponsor).
- Rủi ro về bảo mật, chi phí, dữ liệu và vận hành.
- Biện pháp bù như hạn chế quyền, cô lập, giám sát tăng cường.
- Thời hạn xác định owner chính thức.
- Người phê duyệt và điều kiện chuyển cấp.
- Kế hoạch xử lý nếu không xác định được owner đúng hạn.

Không nên duy trì ngoại lệ vô thời hạn. Nếu không có owner sau thời hạn, cần chuyển cấp để quyết định chuyển giao, tạm dừng hoặc ngừng tài nguyên theo rủi ro và nghĩa vụ áp dụng.

## 20. Hồ sơ và bằng chứng ownership

Để chứng minh ownership được quản lý thực chất, tổ chức cần lưu cả thông tin định danh và bằng chứng thực hiện trách nhiệm.

Một resource ownership register có thể có:

| Trường | Nội dung |
|---|---|
| Resource ID | Mã định danh tài nguyên từ nền tảng nguồn |
| Resource type | Loại tài nguyên |
| Provider/account/project | Nhà cung cấp, tenant, account, subscription hoặc project |
| Resource name | Tên kỹ thuật và tên dễ hiểu |
| Business purpose | Mục đích nghiệp vụ |
| Service/Product ID | Dịch vụ hoặc sản phẩm liên quan |
| Business/Service Owner | Vai trò chịu trách nhiệm nghiệp vụ |
| Resource Owner | Owner được chỉ định |
| Technical Custodian | Nhóm vận hành kỹ thuật |
| Data Owner/classification | Chủ sở hữu dữ liệu và phân loại nếu có |
| Environment/criticality | Môi trường và mức trọng yếu |
| Location/region | Khu vực triển khai và yêu cầu liên quan |
| Cost center/budget | Đơn vị chi phí và ngân sách |
| Security baseline | Baseline và trạng thái tuân thủ |
| Dependencies | Tài nguyên và dịch vụ phụ thuộc |
| Lifecycle/expiry | Trạng thái và ngày hết hạn |
| Last reviewed | Ngày, người xác nhận và kết quả rà soát |
| Evidence references | Yêu cầu, phê duyệt, log, kiểm tra và hồ sơ bàn giao |

Bằng chứng có thể gồm yêu cầu cấp phát, quyết định phê duyệt, tag, bản ghi CMDB, kết quả policy-as-code, danh sách quyền, biên bản rà soát, báo cáo chi phí, hồ sơ bàn giao và bằng chứng xóa. Tag là dữ liệu hỗ trợ; không thay thế quyết định ownership và xác nhận định kỳ.

## 21. Chỉ số theo dõi chất lượng resource ownership

Các chỉ số có thể giúp phát hiện khoảng trống và đánh giá hiệu lực quản trị:

| Chỉ số | Ý nghĩa | Lưu ý khi sử dụng |
|---|---|---|
| Tỷ lệ tài nguyên có owner hợp lệ | Mức độ bao phủ ownership | Owner phải còn hoạt động và có trách nhiệm phù hợp |
| Tỷ lệ tài nguyên có service/cost center | Khả năng gắn tài nguyên với mục đích và chi phí | Kiểm tra giá trị metadata hợp lệ |
| Tỷ lệ tài nguyên có classification | Mức độ bao phủ phân loại | Chú ý tài nguyên lưu log, backup và bản sao |
| Số tài nguyên mồ côi | Quy mô tài nguyên chưa rõ trách nhiệm | Phân loại theo mức trọng yếu và dữ liệu |
| Thời gian trung bình xác định owner | Tốc độ xử lý khoảng trống | Theo dõi cả tài nguyên production và tài nguyên tạm |
| Tỷ lệ rà soát ownership đúng hạn | Mức độ duy trì thông tin | Phân tầng theo criticality |
| Tỷ lệ owner rời tổ chức chưa được thay thế | Rủi ro gián đoạn trách nhiệm | Liên kết quy trình HR/IAM và handover |
| Tỷ lệ tài nguyên vi phạm policy | Mức độ tuân thủ baseline | Phân tích nguyên nhân và owner xử lý |
| Chi phí tài nguyên không phân bổ | Mức độ thiếu trách nhiệm chi phí | Kiểm tra tài nguyên dùng chung và tag sai |
| Tỷ lệ decommission có bằng chứng | Mức độ kiểm soát kết thúc vòng đời | Bao gồm dữ liệu, backup và nhà cung cấp |

Chỉ số cần có định nghĩa, phạm vi, nguồn, tần suất và ngưỡng chuyển cấp. Không nên đặt mục tiêu chỉ để đạt tỷ lệ 100% bằng cách gán một nhóm chung cho mọi tài nguyên; ownership phải có ý nghĩa và đủ quyền xử lý.

## 22. Ví dụ thực hành: ownership cho dịch vụ thanh toán trên cloud

Một doanh nghiệp vận hành dịch vụ thanh toán trên cloud. Kiến trúc gồm API gateway, Kubernetes cluster, database giao dịch, object storage lưu hồ sơ, hệ thống logging và dịch vụ quản lý khóa. Một số thành phần dùng chung cho nhiều sản phẩm.

### 22.1. Xác định owner theo nhóm tài nguyên

| Nhóm tài nguyên | Owner nghiệp vụ/dịch vụ | Custodian | Trách nhiệm nổi bật |
|---|---|---|---|
| API gateway | Payment Service Owner | Platform Networking | Phạm vi API, xác thực, giới hạn truy cập và SLA |
| Kubernetes cluster | Platform Owner | Cloud Platform Ops | Cấu hình cluster, node, policy, patch và logging nền |
| Payment workload | Payment Service Owner | Payment Engineering | Mã ứng dụng, secret, cấu hình workload và xử lý lỗi |
| Database giao dịch | Payment Data Owner/Service Owner | Database Operations | Phân loại, quyền dữ liệu, backup, restore và retention |
| Object storage | Payment Data Owner | Storage Operations | Quyền bucket, mã hóa, lifecycle, chia sẻ và xóa |
| Logging platform | Security/Platform Owner | Observability Team | Thu thập, retention, quyền truy cập và tính toàn vẹn log |
| Key management | Security Key Owner | Cloud Security/Platform Ops | Vòng đời khóa, quyền sử dụng, rotation và audit trail |

### 22.2. Thiết lập metadata

Các tài nguyên được gắn service ID, owner group, environment, cost center, classification, criticality và managed_by. Với tài nguyên dùng chung, ghi platform owner và các tenant/service sử dụng; chi phí được phân bổ theo quy tắc đã công bố.

### 22.3. Xử lý sự cố

Khi có cảnh báo database bị truy cập bất thường, Security Operations tiếp nhận và điều tra; Database Operations bảo toàn log và hỗ trợ kỹ thuật; Payment Service Owner đánh giá ảnh hưởng nghiệp vụ; Data Owner xác định loại dữ liệu; Incident Manager điều phối; Legal/Compliance đánh giá nghĩa vụ thông báo. Việc phân vai trước giúp tránh chậm trễ khi xảy ra sự cố.

### 22.4. Kết thúc một workload

Khi một phiên bản dịch vụ bị thay thế, owner xác nhận workload không còn phục vụ giao dịch, kiểm tra phụ thuộc, lưu giữ hồ sơ cần thiết, xử lý secret và quyền, xóa tài nguyên cũ, cập nhật inventory và xác minh không còn endpoint hoặc bản sao không cần thiết. Nếu dữ liệu phải lưu theo nghĩa vụ, cần chuyển sang kho lưu trữ có owner và retention riêng thay vì để database cũ hoạt động vô thời hạn.

## 23. Những sai lầm thường gặp

- **Coi người tạo tài nguyên là owner:** người tạo có thể rời nhóm hoặc chỉ thực hiện yêu cầu kỹ thuật.
- **Chỉ gắn tên cá nhân vào tag:** không có nhóm thay thế hoặc quy trình bàn giao khi nhân sự thay đổi.
- **Owner không có thẩm quyền:** người được gán không thể quyết định ngân sách, rủi ro hoặc thay đổi cần thiết.
- **Đồng nhất owner với admin:** quyền sở hữu nghiệp vụ không đòi hỏi quyền quản trị toàn bộ nền tảng.
- **Không phân biệt service owner và resource owner:** trách nhiệm ở cấp dịch vụ và thành phần kỹ thuật bị nhập nhằng.
- **Dùng tag làm bằng chứng duy nhất:** tag có thể sai, cũ hoặc không được kiểm tra.
- **Bỏ qua tài nguyên dùng chung:** không rõ ai chịu trách nhiệm khi thay đổi ảnh hưởng nhiều dịch vụ.
- **Không quản lý owner nhà cung cấp:** tài khoản hỗ trợ và dịch vụ bên ngoài có quyền truy cập nhưng không có đầu mối.
- **Không gắn chi phí:** tài nguyên không được phân bổ, gây lãng phí và khó giải trình.
- **Không gắn ngày hết hạn:** môi trường thử nghiệm và tài nguyên tạm tiếp tục tồn tại.
- **Tự động xóa tài nguyên ít hoạt động:** có thể xóa nhầm backup, DR hoặc archive quan trọng.
- **Không cập nhật sau tái cấu trúc:** owner trong CMDB, tag và on-call không còn đúng.
- **Không liên kết ownership với incident:** nhóm ứng phó mất thời gian tìm người quyết định.
- **Không có quy trình ngoại lệ:** tài nguyên không owner được duy trì vô thời hạn.

## 24. Bài tập tự kiểm tra

Một tổ chức phát hiện trong tenant cloud có nhiều tài nguyên thiếu tag owner. Một số máy ảo không hoạt động trong 90 ngày; một bucket lưu log bảo mật không có service ID; một database production được tạo bởi nhân viên đã rời công ty; một cluster Kubernetes dùng chung cho ba sản phẩm nhưng chỉ có nhóm hạ tầng được ghi là owner. Chi phí cloud tăng nhưng chưa phân bổ được cho các đơn vị.

Hãy đề xuất phương án cải thiện resource ownership:

1. Phân loại các vấn đề theo mức độ rủi ro và loại tài nguyên.
2. Xác định thông tin cần thu thập để tìm owner hợp lệ.
3. Đề xuất bộ metadata bắt buộc và cách kiểm tra tự động.
4. Phân định vai trò cho cluster dùng chung và ba workload.
5. Đề xuất quy trình xử lý database production không còn owner.
6. Nêu điều kiện trước khi xử lý máy ảo ít hoạt động.
7. Đề xuất cách phân bổ chi phí và các chỉ số theo dõi.

**Gợi ý trả lời:**

- Database production không owner và bucket log bảo mật cần ưu tiên cao vì có thể liên quan dữ liệu, điều tra và tính liên tục. Cluster dùng chung cần làm rõ platform owner và từng service owner. Máy ảo ít hoạt động cần xác minh vai trò trước khi tắt/xóa.
- Tra cứu service catalog, CMDB, project, pipeline, cost center, người phê duyệt, log tạo, quan hệ mạng, dữ liệu và lịch sử thay đổi. Không chỉ dựa vào tên người tạo.
- Metadata có thể gồm owner group, service ID, environment, cost center, classification, criticality, managed_by, created_at và expiry_date. Pipeline/policy kiểm tra giá trị hợp lệ và từ chối tài nguyên production thiếu trường bắt buộc.
- Platform Owner chịu trách nhiệm cluster, cấu hình nền và thay đổi dùng chung; từng Service Owner chịu trách nhiệm workload, dữ liệu, mục đích và chi phí tương ứng; Platform Ops vận hành kỹ thuật.
- Với database, xác định service và data owner, quyền, backup, retention, cảnh báo, phụ thuộc và rủi ro. Gán interim owner nếu cần, chuyển giao chính thức hoặc lập kế hoạch ngừng có phê duyệt.
- Trước khi xử lý VM, xác minh có phải DR, batch, archive hoặc tài nguyên dự phòng; kiểm tra owner, phụ thuộc, dữ liệu, backup, lịch sử sử dụng và phê duyệt. Thử dừng có giám sát trước khi xóa nếu phù hợp.
- Phân bổ chi phí theo service/cost center, có quy tắc riêng cho cluster dùng chung. Theo dõi tỷ lệ owner hợp lệ, tài nguyên mồ côi, chi phí chưa phân bổ, rà soát đúng hạn và decommission có bằng chứng.

Không nên xóa tài nguyên chỉ vì thiếu tag hoặc không có hoạt động gần đây. Cần xác minh mục đích, phụ thuộc, dữ liệu và nghĩa vụ trước khi quyết định.

## 25. Kết nối resource ownership với chu trình quản trị rủi ro

Resource ownership là cơ chế gắn trách nhiệm vào tài sản cloud/platform. Owner xác định mục đích và phạm vi; tổ chức đánh giá rủi ro, phân loại dữ liệu, gán kiểm soát và quyền; tài nguyên được cấp phát và vận hành; các thay đổi, chi phí, cảnh báo và bằng chứng được theo dõi; khi owner hoặc mục đích thay đổi, trách nhiệm được bàn giao hoặc tài nguyên được thu hồi.

```text
Đề xuất tài nguyên và mục đích
              ↓
Xác định owner / custodian / approver
              ↓
Đánh giá rủi ro, dữ liệu, chi phí và nghĩa vụ
              ↓
Phê duyệt, cấp phát và gắn metadata
              ↓
Vận hành, bảo mật, giám sát và tối ưu
              ↓
Rà soát owner, quyền, chi phí và vòng đời
              ↓
Chuyển giao / ngừng / xóa có kiểm soát
              ↓
Lưu bằng chứng và cập nhật inventory
```

Một mô hình resource ownership tốt phải cho biết tài nguyên tồn tại để phục vụ mục đích gì, ai chịu trách nhiệm cuối cùng, ai vận hành, dữ liệu nào được xử lý, rủi ro và chi phí thuộc về ai, và ai quyết định khi cần thay đổi hoặc ngừng tài nguyên. Khi thông tin này được duy trì xuyên suốt vòng đời, tổ chức có thể quản trị cloud/platform rõ ràng hơn, giảm tài nguyên mồ côi và cải thiện khả năng bảo mật, tuân thủ, kiểm soát chi phí và giải trình.
