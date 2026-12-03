# Account và subscription policy

Account và subscription policy là tập hợp nguyên tắc, tiêu chuẩn, quy tắc kỹ thuật và quy trình quản trị cách tổ chức tạo, cấu hình, phân quyền, sử dụng, giám sát, thay đổi và đóng các đơn vị quản lý tài nguyên trên nền tảng đám mây. Chính sách này xác định ranh giới trách nhiệm, quyền truy cập, phạm vi dữ liệu, mạng, bảo mật, chi phí và tuân thủ cho từng cloud account, subscription hoặc project.

Các nhà cung cấp cloud sử dụng thuật ngữ và cấu trúc khác nhau. Trong AWS, account là ranh giới quản trị và thường được dùng để tách workload, môi trường hoặc đơn vị kinh doanh. Trong Microsoft Azure, subscription là đơn vị quản lý tài nguyên, quyền truy cập và thanh toán nằm dưới một tenant và có thể được tổ chức qua management group. Trong Google Cloud, project là đơn vị cơ bản để bật dịch vụ, gắn billing và áp dụng nhiều chính sách; project thường nằm trong folder và organization. Các khái niệm này có vai trò tương tự ở một số khía cạnh nhưng không hoàn toàn tương đương.

Trong module **SECURITY_GOVERNANCE_RISK**, account và subscription policy giúp chuyển khẩu vị rủi ro, yêu cầu bảo mật và nghĩa vụ tuân thủ thành guardrails áp dụng ngay khi cấp phát môi trường cloud. Chính sách cần làm rõ ai sở hữu account/subscription, workload nào được phép triển khai, dữ liệu nào được xử lý, vùng nào được sử dụng, quyền nào được cấp, log nào phải lưu, chi phí nào được theo dõi và điều kiện nào phải đáp ứng trước khi đưa tài nguyên vào vận hành.

## 1. Mục tiêu và phạm vi

Cloud account hoặc subscription là ranh giới quan trọng để quản lý tài nguyên, danh tính, chính sách, chi phí và trách nhiệm. Cấu trúc được thiết kế tốt giúp giới hạn phạm vi ảnh hưởng khi có sự cố, tách biệt workload, áp dụng chính sách nhất quán và phân bổ chi phí rõ ràng.

Account và subscription policy nhằm:

- xác định cấu trúc tổ chức cloud phù hợp với mô hình kinh doanh và rủi ro;
- tách workload, môi trường và miền dữ liệu theo mức độ cần thiết;
- quy định cách tạo, đặt tên, gắn nhãn và sở hữu account/subscription;
- kiểm soát danh tính, quyền quản trị và tài khoản dịch vụ;
- áp dụng guardrails cho vùng, dịch vụ, mạng, mã hóa và cấu hình;
- chuẩn hóa logging, monitoring, security posture và bằng chứng;
- quản lý ngân sách, chi phí, quota và giới hạn tài nguyên;
- xác định quy trình ngoại lệ và risk acceptance;
- quản lý vòng đời từ yêu cầu cấp phát đến đóng hoặc chuyển giao;
- bảo đảm thay đổi và sai lệch được phát hiện, xử lý và ghi nhận.

Phạm vi có thể bao gồm public cloud, private cloud, hybrid cloud, multi-cloud, sandbox, shared services, production, development, test, disaster recovery và các subscription/project/account do tổ chức sở hữu hoặc quản lý.

## 2. Thuật ngữ và cấu trúc theo nhà cung cấp

Không nên dùng một thuật ngữ chung rồi giả định các nhà cung cấp có cấu trúc giống nhau. Khi xây chính sách multi-cloud, cần mô tả khái niệm trung lập và ánh xạ sang đối tượng cụ thể của từng nền tảng.

| Nền tảng | Đơn vị thường được quản trị | Cấu trúc cấp cao thường gặp | Một số cơ chế quản trị |
|---|---|---|---|
| AWS | Account | AWS Organization → Organizational Unit (OU) → Account | Service Control Policies (SCP), account settings, IAM, tag policies |
| Microsoft Azure | Subscription | Microsoft Entra tenant → Management Group → Subscription → Resource Group → Resource | Azure Policy, RBAC, management locks, budgets |
| Google Cloud | Project | Organization → Folder → Project → Resource | Organization Policy, IAM, tags, billing account, quotas |

### 2.1. AWS account

AWS account là ranh giới quản lý tài nguyên, IAM, một số thiết lập bảo mật và thanh toán. Nhiều account có thể được tổ chức trong AWS Organizations và nhóm theo OU. SCP có thể đặt giới hạn quyền tối đa có hiệu lực đối với principal trong account thành viên, nhưng không cấp quyền trực tiếp cho người dùng hoặc role.

Account riêng có thể được dùng để tách production khỏi non-production, cô lập workload có yêu cầu bảo mật khác nhau, tách shared services hoặc phân định trách nhiệm và chi phí. Account management hoặc payer/billing account cần được bảo vệ đặc biệt vì có thể ảnh hưởng đến nhiều account.

### 2.2. Azure subscription

Azure subscription là đơn vị quản lý tài nguyên, quyền truy cập và thanh toán. Subscription gắn với một Microsoft Entra tenant tại một thời điểm và có thể được đặt dưới management group để kế thừa chính sách, quyền hoặc cấu trúc quản trị. Resource group giúp nhóm tài nguyên trong subscription, nhưng không thay thế ranh giới subscription khi cần tách biệt mạnh hơn.

Azure Policy có thể đánh giá hoặc áp dụng quy tắc đối với tài nguyên; Azure RBAC quản lý quyền thực hiện hành động. Hai cơ chế có mục đích khác nhau và cần được thiết kế phối hợp. Management group, subscription owner và billing administrator là các vai trò cần kiểm soát chặt.

### 2.3. Google Cloud project

Google Cloud project là đơn vị cơ bản để tổ chức tài nguyên, bật API/dịch vụ, quản lý IAM, quota và liên kết billing account. Project có thể nằm trong folder và organization để kế thừa IAM và Organization Policy. Folder hỗ trợ nhóm project theo môi trường, bộ phận hoặc workload.

Organization Policy đặt giới hạn quản trị ở cấp organization, folder hoặc project theo constraint được hỗ trợ. IAM cấp quyền cho principal trên tài nguyên. Billing account được quản lý riêng và có thể liên kết với nhiều project theo mô hình được phép.

### 2.4. Các khái niệm không hoàn toàn tương đương

Account, subscription và project có thể cùng là đơn vị phân tách workload, nhưng khả năng cô lập, kế thừa chính sách, quyền truy cập, billing và quota khác nhau. Khi xây chuẩn đa đám mây, cần xác định kết quả quản trị mong muốn, sau đó chọn cơ chế tương ứng trên từng nền tảng. Không nên giả định một control tương tự tên sẽ có cùng phạm vi hoặc hiệu lực.

## 3. Nguyên tắc thiết kế cấu trúc account/subscription

Một cấu trúc cloud cần hỗ trợ bảo mật, vận hành, tuân thủ, khả năng mở rộng và kiểm soát chi phí.

1. **Tách biệt theo rủi ro:** workload có dữ liệu, quyền hoặc mức trọng yếu khác nhau cần ranh giới phù hợp.
2. **Giới hạn blast radius:** sự cố hoặc cấu hình sai ở một workload không nên dễ dàng lan sang toàn tổ chức.
3. **Quyền tối thiểu:** quyền quản trị chỉ cấp cho danh tính và thời gian cần thiết.
4. **Quản trị tập trung, thực thi có phân quyền:** guardrails chung được đặt ở cấp phù hợp; đội workload chịu trách nhiệm trong phạm vi được giao.
5. **Tự động hóa có kiểm soát:** account/subscription được tạo từ quy trình chuẩn và cấu hình có thể lặp lại.
6. **Có chủ sở hữu:** mỗi đơn vị quản lý có business owner, technical owner và cost owner.
7. **Tách môi trường:** production và non-production được phân tách theo mức rủi ro và yêu cầu.
8. **Theo dõi từ đầu:** logging, monitoring, billing và asset inventory được bật ngay khi cấp phát.
9. **Có thể truy vết:** tên, tag, metadata, quyết định và bằng chứng có định dạng thống nhất.
10. **Quản lý vòng đời:** account/subscription có trạng thái, ngày rà soát và quy trình đóng.
11. **Đánh giá theo ngữ cảnh:** không tạo quá nhiều đơn vị quản lý khiến vận hành phức tạp, cũng không gom tất cả workload vào một ranh giới lớn không phù hợp.

### 3.1. Chọn ranh giới phân tách

Các yếu tố có thể dùng để quyết định tách account/subscription/project:

- môi trường production, staging, test, development;
- phân loại dữ liệu và yêu cầu bảo mật;
- pháp nhân, khu vực pháp lý và yêu cầu lưu trú dữ liệu;
- đơn vị kinh doanh hoặc chủ sở hữu dịch vụ;
- mức độ trọng yếu và khả năng chịu gián đoạn;
- yêu cầu cô lập mạng hoặc quyền quản trị;
- mô hình billing và phân bổ chi phí;
- mức độ độc lập của release lifecycle;
- phụ thuộc và phạm vi ảnh hưởng khi có sự cố;
- yêu cầu kiểm toán hoặc khách hàng.

Không nên tạo một account riêng cho từng thành phần nhỏ nếu không có lợi ích quản trị tương xứng. Cũng không nên gom nhiều workload có yêu cầu bảo mật khác nhau vào cùng account chỉ để giảm số lượng account.

### 3.2. Production và non-production

Tách production khỏi non-production giúp hạn chế việc tài khoản phát triển, dữ liệu thử nghiệm hoặc công cụ thử nghiệm ảnh hưởng đến dịch vụ thật. Cần xem xét:

- danh tính và role khác nhau;
- dữ liệu test được tổng hợp, giả lập hoặc che phù hợp;
- quyền truy cập production được kiểm soát chặt hơn;
- kết nối mạng và secrets tách biệt;
- quy trình triển khai và phê duyệt khác nhau;
- logging và monitoring có mức độ phù hợp;
- không sao chép dữ liệu production sang môi trường ít kiểm soát nếu chưa có căn cứ.

### 3.3. Shared services

Các dịch vụ dùng chung như identity federation, DNS, network hub, logging, security tooling, artifact repository và backup platform cần có ranh giới quản trị riêng hoặc mô hình cô lập phù hợp. Shared services có thể trở thành điểm tập trung rủi ro, vì vậy phải có owner, kiểm soát thay đổi, dự phòng và quyền truy cập riêng.

## 4. Mô hình organization và landing zone

Landing zone là nền tảng cloud được chuẩn bị sẵn các cấu phần quản trị, bảo mật, mạng, danh tính, logging và vận hành để workload có thể triển khai theo chuẩn. Account/subscription policy là một phần của landing zone.

### 4.1. Cấu trúc logic tham khảo

~~~mermaid
flowchart TB
    ORG[Cloud Organization / Tenant]
    GOV[Governance policies and identity]
    SEC[Security and logging]
    NET[Network and connectivity]
    BILL[Billing and cost management]
    OU1[Production workloads]
    OU2[Non-production workloads]
    OU3[Sandbox and experimentation]
    OU4[Shared services]
    ORG --> GOV
    ORG --> SEC
    ORG --> NET
    ORG --> BILL
    ORG --> OU1
    ORG --> OU2
    ORG --> OU3
    ORG --> OU4
~~~

Sơ đồ minh họa nhóm chức năng, không phải cấu trúc bắt buộc của một nhà cung cấp. Các nhóm có thể được biểu diễn bằng OU, management group, folder, account, subscription hoặc project tùy nền tảng.

### 4.2. Các thành phần nền tảng

- **Identity foundation:** liên kết danh tính doanh nghiệp, MFA, federation, role và quy trình cấp/thu hồi.
- **Organization hierarchy:** cấu trúc OU/management group/folder và phân cấp policy.
- **Network foundation:** kết nối, phân đoạn, ingress/egress, DNS và private connectivity.
- **Security foundation:** logging, threat detection, security posture, key management và incident integration.
- **Management foundation:** inventory, configuration, automation, patching và operational tooling.
- **Cost foundation:** billing account, budgets, tags, cost allocation và quota.
- **Compliance foundation:** policy baseline, data residency, evidence và reporting.

### 4.3. Tách management plane và workload plane

Management plane chứa các thành phần điều khiển, tổ chức, identity, policy, billing và công cụ quản trị. Workload plane chứa ứng dụng, dữ liệu và tài nguyên phục vụ nghiệp vụ. Quyền quản trị management plane cần được giới hạn vì một thay đổi ở đây có thể ảnh hưởng nhiều workload.

### 4.4. Landing zone phải có chủ sở hữu

Platform team thường chịu trách nhiệm thiết kế và vận hành landing zone. Security/GRC xác định yêu cầu và giám sát. Workload team chịu trách nhiệm cấu hình và vận hành trong phạm vi được cấp. Mô hình cần quy định rõ ai cập nhật baseline, ai phê duyệt thay đổi và ai xử lý sai lệch.

## 5. Chính sách tạo account/subscription/project

Không nên cho phép người dùng tự tạo đơn vị quản lý cloud tùy ý bằng tài khoản cá nhân hoặc quy trình không lưu vết. Tạo mới cần qua quy trình chuẩn có kiểm tra mục đích, owner, phạm vi, dữ liệu, chi phí và cấu hình nền tảng.

### 5.1. Điều kiện trước khi tạo

Yêu cầu cấp phát nên có:

- tên workload, sản phẩm hoặc dự án;
- business owner và technical owner;
- cost center hoặc mã phân bổ chi phí;
- môi trường và mức độ trọng yếu;
- phân loại dữ liệu;
- pháp nhân và khu vực hoạt động;
- yêu cầu mạng và kết nối;
- yêu cầu bảo mật, tuân thủ và lưu trữ;
- dự kiến dịch vụ, region và quota;
- nhà cung cấp hoặc phụ thuộc liên quan;
- ngày dự kiến bắt đầu và thời hạn sử dụng;
- người phê duyệt.

### 5.2. Account vending

Account vending là quy trình tự động tạo và cấu hình account/subscription/project theo mẫu chuẩn. Quy trình có thể:

1. nhận yêu cầu từ catalog hoặc workflow;
2. xác thực owner và quyền yêu cầu;
3. kiểm tra mục đích, phân loại dữ liệu và rủi ro;
4. xác định OU/management group/folder;
5. tạo account/subscription/project;
6. liên kết billing và cost center;
7. cấu hình identity, role và break-glass;
8. áp dụng policy baseline;
9. cấu hình network, logging, monitoring và security tooling;
10. bật quota, budget, tag và inventory;
11. kiểm tra trạng thái tuân thủ;
12. bàn giao cho owner và ghi nhận bằng chứng.

### 5.3. Không cấp phát trực tiếp bằng danh tính cá nhân

Account gốc hoặc quyền owner toàn cục không nên gắn với một nhân viên duy nhất. Cần sử dụng danh tính tổ chức, quy trình federation, quyền quản trị có kiểm soát và cơ chế khôi phục độc lập.

### 5.4. Môi trường sandbox

Sandbox có thể hỗ trợ thử nghiệm nhưng cần giới hạn:

- ngân sách và quota;
- loại dịch vụ được bật;
- region và dữ liệu được sử dụng;
- quyền tạo tài nguyên Internet-facing;
- thời gian tồn tại;
- quyền truy cập và lưu log;
- quy trình chuyển workload sang môi trường chính thức.

Không nên coi sandbox là vùng không cần bảo mật. Sandbox có thể chứa secrets, mã nguồn hoặc dữ liệu nhạy cảm và vẫn là một phần của bề mặt tấn công.

## 6. Quy tắc đặt tên, tag và metadata

Tên và metadata giúp nhận diện owner, môi trường, mục đích, chi phí và mức độ trọng yếu. Quy ước phải ổn định, dễ tự động hóa và tránh đưa thông tin nhạy cảm vào tên tài nguyên.

### 6.1. Quy tắc đặt tên

Một tên account/subscription/project có thể chứa:

- tổ chức hoặc pháp nhân;
- business unit;
- workload/service;
- môi trường;
- region hoặc jurisdiction nếu cần;
- số thứ tự hoặc mã định danh.

Ví dụ minh họa:

~~~text
<org>-<business>-<workload>-<environment>-<region>-<sequence>
acme-payments-ledger-prod-apac-01
acme-data-analytics-dev-apac-02
~~~

Không nên đưa tên cá nhân, dữ liệu khách hàng, thông tin bí mật hoặc chi tiết kiến trúc nhạy cảm vào tên.

### 6.2. Tag và metadata tối thiểu

| Tag/metadata | Mục đích |
|---|---|
| Owner | Người chịu trách nhiệm |
| BusinessUnit | Đơn vị kinh doanh |
| CostCenter | Phân bổ chi phí |
| Environment | Production, staging, test, development, sandbox |
| Workload | Tên ứng dụng/dịch vụ |
| DataClassification | Phân loại dữ liệu |
| Criticality | Mức độ trọng yếu |
| ComplianceScope | Phạm vi nghĩa vụ/kiểm toán |
| Region/Jurisdiction | Khu vực hoặc pháp vực liên quan |
| CreatedDate | Ngày tạo |
| ExpiryDate | Ngày hết hạn với tài nguyên tạm thời |
| ManagedBy | Đội hoặc nền tảng quản lý |
| SupportContact | Đầu mối hỗ trợ |

### 6.3. Kiểm soát tag

Chính sách nên xác định tag bắt buộc, giá trị hợp lệ, định dạng, trường hợp được miễn và cơ chế phát hiện thiếu tag. Tag không phải ranh giới bảo mật; không dùng tag thay cho IAM hoặc policy enforcement.

### 6.4. Quản lý thay đổi metadata

Owner, cost center, criticality hoặc data classification có thể thay đổi. Thay đổi cần được cập nhật trong nguồn dữ liệu chuẩn và đồng bộ tới hệ thống billing, inventory, risk register và báo cáo.

## 7. Identity và quyền quản trị

Quản trị danh tính là một trong những lớp quan trọng nhất của account/subscription policy. Quyền quản trị cloud có thể tạo, xóa, chia sẻ dữ liệu, thay đổi logging và vô hiệu hóa kiểm soát.

### 7.1. Federation và danh tính doanh nghiệp

Ưu tiên liên kết cloud với hệ thống danh tính doanh nghiệp để:

- tập trung xác thực và vòng đời nhân sự;
- áp dụng MFA;
- thu hồi quyền khi nhân sự nghỉ việc hoặc đổi vai trò;
- quản lý nhóm và role theo nhiệm vụ;
- ghi nhận hoạt động quản trị;
- giảm tài khoản cục bộ không được kiểm soát.

Tài khoản gốc hoặc tài khoản khẩn cấp cần được quản lý riêng, không dùng cho công việc thường ngày.

### 7.2. Least privilege và role-based access

Quyền nên được cấp theo nhiệm vụ, phạm vi tài nguyên và thời hạn. Tách biệt các vai trò:

- organization/platform administrator;
- security administrator;
- network administrator;
- billing administrator;
- workload administrator;
- auditor/read-only reviewer;
- deployment/service identity;
- incident responder.

Không nên cấp quyền owner toàn subscription/account cho mọi kỹ sư chỉ để thuận tiện triển khai.

### 7.3. Privileged access management

Với quyền đặc quyền, cần:

- phê duyệt trước khi cấp;
- sử dụng quyền tạm thời khi phù hợp;
- MFA và xác thực mạnh;
- ghi log phiên và hành động;
- tách tài khoản quản trị khỏi tài khoản thường;
- rà soát định kỳ;
- thu hồi ngay khi không còn nhu cầu;
- cảnh báo hoạt động bất thường.

### 7.4. Break-glass account

Break-glass là cơ chế truy cập khẩn cấp khi hệ thống danh tính chính không khả dụng hoặc cần ứng cứu. Chính sách cần xác định:

- điều kiện kích hoạt;
- người được phép sử dụng;
- bảo vệ thông tin xác thực;
- lưu giữ và kiểm soát bí mật;
- thông báo và giám sát;
- ghi nhận lý do và hành động;
- rà soát sau sử dụng;
- thay đổi thông tin xác thực sau sự kiện.

Break-glass không phải tài khoản chia sẻ dùng hàng ngày. Cần kiểm tra định kỳ để bảo đảm cơ chế khẩn cấp hoạt động nhưng không tạo đường truy cập thường trực.

### 7.5. Service principal và workload identity

Ứng dụng và pipeline cần danh tính dịch vụ riêng. Ưu tiên managed identity, workload identity federation hoặc cơ chế không dùng secret dài hạn khi nền tảng hỗ trợ. Nếu phải dùng secret/key, cần vault, rotation, scope tối thiểu và giám sát sử dụng.

### 7.6. Quyền cross-account và cross-subscription

Truy cập giữa các account/subscription cần có mục đích, trust relationship, owner và phạm vi rõ. Không mở quyền rộng ở cấp organization chỉ để đơn giản hóa tích hợp. Cần xem xét log ở cả bên cấp quyền và bên sử dụng.

## 8. Policy guardrails và cấu hình nền tảng

Guardrail là quy tắc hoặc cơ chế giới hạn cách tài nguyên được tạo và vận hành. Có thể chia thành preventive, detective và corrective.

### 8.1. Preventive guardrails

Ngăn cấu hình không được phép ngay từ đầu, ví dụ:

- giới hạn region được phép sử dụng;
- ngăn public storage hoặc public database ngoài trường hợp được duyệt;
- yêu cầu mã hóa;
- yêu cầu tag bắt buộc;
- cấm dịch vụ hoặc SKU chưa được phê duyệt;
- giới hạn tạo tài khoản quản trị;
- yêu cầu network flow qua điểm kiểm soát;
- yêu cầu private endpoint cho dịch vụ nhạy cảm;
- ngăn tắt log hoặc security tooling;
- giới hạn loại image hoặc artifact được triển khai.

### 8.2. Detective guardrails

Phát hiện sai lệch sau khi tạo hoặc khi cấu hình thay đổi:

- phát hiện resource public;
- phát hiện region không được phép;
- phát hiện IAM quá rộng;
- phát hiện log bị tắt hoặc thiếu nguồn;
- phát hiện encryption/key policy sai;
- phát hiện tài nguyên không có owner/tag;
- phát hiện budget vượt ngưỡng;
- phát hiện thay đổi bất thường.

### 8.3. Corrective guardrails

Tự động hoặc điều phối khắc phục:

- gắn tag hoặc chuyển tài nguyên vào workflow xử lý;
- tạo ticket cho owner;
- thu hồi quyền không còn hiệu lực;
- cô lập tài nguyên vi phạm theo playbook;
- bật lại logging khi được phép;
- xóa tài nguyên tạm hết hạn theo quy trình;
- áp dụng cấu hình chuẩn.

Tự động khắc phục cần có đánh giá tác động và khả năng rollback. Không nên tự động xóa hoặc cô lập tài nguyên production nếu chưa xác định điều kiện, owner và cơ chế an toàn.

### 8.4. Policy hierarchy

Chính sách cấp organization có thể đặt giới hạn tối thiểu. OU/management group/folder có thể áp dụng tiêu chuẩn theo nhóm. Account/subscription/project và workload có thể bổ sung quy tắc cụ thể nhưng không được vô hiệu hóa guardrail bắt buộc ở cấp cao hơn.

### 8.5. Các cơ chế theo nền tảng

| Nhu cầu | AWS | Azure | Google Cloud |
|---|---|---|---|
| Tổ chức đơn vị | Organizations, OU, accounts | Management groups, subscriptions | Organization, folders, projects |
| Giới hạn quyền cấp cao | SCP | Management group/subscription RBAC boundaries và policy controls theo thiết kế | Organization Policy và IAM |
| Đánh giá cấu hình | AWS Config và dịch vụ security posture phù hợp | Azure Policy và Defender for Cloud | Cloud Asset Inventory, Security Command Center và Organization Policy |
| Quản lý truy cập | IAM, IAM Identity Center | Microsoft Entra ID, Azure RBAC, PIM | Cloud IAM, workforce/workload identity |
| Quản lý chi phí | AWS Budgets, Cost Explorer | Azure Cost Management | Cloud Billing budgets và reports |

Tên dịch vụ và phạm vi chức năng có thể thay đổi theo phiên bản, gói dịch vụ và cấu hình. Cần kiểm tra tài liệu nhà cung cấp khi thiết kế triển khai. Bảng chỉ nêu các nhóm cơ chế, không phải cấu hình hoàn chỉnh.

## 9. Chính sách region, data residency và dịch vụ

Region được phép sử dụng cần được xác định theo dữ liệu, pháp vực, độ trễ, khả năng phục hồi, dịch vụ khả dụng và nghĩa vụ hợp đồng.

### 9.1. Region allowlist

Chính sách có thể:

- xác định region được phép cho từng phân loại dữ liệu;
- hạn chế tạo tài nguyên ở region chưa được đánh giá;
- quy định cách dùng region DR;
- xác định yêu cầu chuyển dữ liệu qua biên giới;
- yêu cầu phê duyệt khi dịch vụ không có tại region chuẩn;
- ghi nhận vị trí xử lý dữ liệu của nhà cung cấp và nhà thầu phụ.

Không nên coi region của tài nguyên là bằng chứng duy nhất về vị trí dữ liệu. Một dịch vụ có thể sao lưu, xử lý metadata hoặc dùng control plane ở khu vực khác. Cần kiểm tra tài liệu và điều khoản cụ thể của dịch vụ.

### 9.2. Service allowlist

Tổ chức có thể giới hạn dịch vụ được sử dụng dựa trên:

- mức độ rủi ro;
- năng lực vận hành và giám sát;
- khả năng logging và kiểm soát;
- yêu cầu dữ liệu và tuân thủ;
- chi phí và hỗ trợ;
- khả năng tích hợp với nền tảng chuẩn.

Dịch vụ mới cần được đánh giá trước khi cho phép rộng rãi. Có thể thử nghiệm trong sandbox có kiểm soát trước khi đưa vào catalog.

### 9.3. Tắt dịch vụ không sử dụng

Dịch vụ không cần thiết nên bị giới hạn hoặc tắt theo baseline để giảm bề mặt tấn công và chi phí. Tuy nhiên, phải đánh giá phụ thuộc trước khi vô hiệu hóa dịch vụ đang được workload sử dụng.

## 10. Network và kết nối

Account/subscription policy cần xác định mô hình mạng và trách nhiệm quản lý kết nối.

### 10.1. Phân đoạn

Phân đoạn có thể dựa trên:

- production/non-production;
- workload và trust boundary;
- mức phân loại dữ liệu;
- Internet-facing/internal;
- shared services và workload;
- vùng pháp lý hoặc địa điểm;
- hệ thống quản trị và hệ thống nghiệp vụ.

### 10.2. Ingress và egress

Chính sách nên xác định:

- điểm vào được phép;
- kiểm soát WAF, load balancer và API gateway;
- quy tắc outbound và DNS;
- proxy hoặc egress inspection khi cần;
- quyền truy cập quản trị từ xa;
- private connectivity;
- quy trình phê duyệt public IP và endpoint.

Không nên cho phép mọi workload truy cập Internet không giới hạn nếu không có đánh giá. Đồng thời, kiểm soát egress quá cứng có thể làm gián đoạn cập nhật, backup hoặc tích hợp; cần có danh sách và quy trình quản lý ngoại lệ.

### 10.3. Kết nối giữa account/subscription

Hub-and-spoke, transit network hoặc kết nối riêng có thể giúp quản lý tập trung, nhưng cần xác định:

- owner của hub và spoke;
- route propagation;
- network segmentation;
- DNS resolution;
- kiểm soát lưu lượng east-west;
- logging và điều tra;
- dự phòng và failure domain.

### 10.4. Quản trị thay đổi mạng

Thay đổi route, firewall, peering, private endpoint hoặc public exposure cần change review phù hợp. Cần lưu yêu cầu, phê duyệt, kết quả kiểm thử, log triển khai và xác minh sau thay đổi.

## 11. Logging, monitoring và security posture

Logging và monitoring cần được bật ngay khi account/subscription được tạo. Nếu chỉ cấu hình sau khi workload đi vào vận hành, có thể xuất hiện khoảng trống bằng chứng và phát hiện.

### 11.1. Nguồn log tối thiểu

Tùy nền tảng và mức độ trọng yếu, có thể cần:

- hoạt động quản trị organization/account/subscription/project;
- thay đổi IAM và role;
- đăng nhập và xác thực;
- thay đổi policy và cấu hình;
- hoạt động mạng và flow;
- truy cập dữ liệu;
- sự kiện từ workload và ứng dụng;
- hoạt động key management;
- thay đổi billing và quota;
- phát hiện từ security tooling.

### 11.2. Tập trung log

Log cần được gửi về hệ thống tập trung có kiểm soát truy cập, lưu trữ, retention và cảnh báo. Workload team không nên có khả năng tùy ý xóa hoặc sửa bằng chứng quản trị trọng yếu.

### 11.3. Retention và bảo vệ

Thời hạn lưu cần căn cứ vào nghĩa vụ pháp lý, hợp đồng, nhu cầu điều tra, chi phí và chính sách tổ chức. Cần bảo vệ tính toàn vẹn, đồng bộ thời gian và khả năng truy xuất.

### 11.4. Security posture

Chính sách nên yêu cầu:

- asset inventory;
- đánh giá cấu hình;
- vulnerability management;
- threat detection;
- security incident integration;
- quản lý key và secrets;
- backup/restore;
- rà soát quyền;
- theo dõi policy compliance;
- xử lý drift.

### 11.5. Account mới phải được giám sát từ ngày đầu

Quy trình account vending cần kiểm tra log destination, alert, security tooling, owner và contact trước khi đánh dấu account sẵn sàng. Không coi việc tạo thành công account là hoàn thành onboarding.

## 12. Mã hóa, key management và secrets

Account/subscription policy cần xác định tiêu chuẩn bảo vệ dữ liệu ở cả lớp lưu trữ, truyền tải và xử lý.

### 12.1. Encryption baseline

- xác định loại dữ liệu cần mã hóa;
- yêu cầu giao thức truyền an toàn;
- áp dụng encryption at rest theo mức phân loại;
- hạn chế cấu hình mã hóa yếu;
- quản lý khóa theo quy trình được phê duyệt;
- xem xét key rotation và thu hồi;
- giám sát quyền sử dụng khóa;
- ghi nhận ngoại lệ.

### 12.2. Customer-managed keys

Với workload cần customer-managed keys, phải xác định owner, quyền quản trị, backup/rotation, recovery, separation of duties và tác động khi khóa bị vô hiệu hóa. Việc dùng customer-managed key không tự động làm dữ liệu an toàn nếu quyền quản trị khóa quá rộng hoặc quy trình phục hồi không có.

### 12.3. Secrets

Không lưu secret trong source code, image hoặc metadata công khai. Ưu tiên secret manager/vault, workload identity và cơ chế rotation. Cần xác định account nào sở hữu vault, ai được đọc secret và log truy cập được gửi đi đâu.

## 13. Billing, budget và cost governance

Cloud cost có thể tăng nhanh khi tài nguyên được tạo không kiểm soát. Billing governance cần được tích hợp vào account/subscription policy ngay từ đầu.

### 13.1. Phân bổ chi phí

Mỗi account/subscription/project cần gắn với:

- cost center;
- business unit;
- workload;
- owner;
- environment;
- dự án hoặc sản phẩm;
- mã hợp đồng nếu cần.

### 13.2. Budget và cảnh báo

Thiết lập budget theo account, subscription, project, workload hoặc cost center. Cảnh báo nên có ngưỡng, người nhận, hành động và quy trình xử lý. Budget alert thường là cảnh báo, không phải lúc nào cũng tự động chặn chi tiêu.

### 13.3. Quản lý quota và service limit

Quota giúp giới hạn tài nguyên và bảo vệ khỏi tiêu thụ vượt dự kiến. Cần:

- đặt quota theo môi trường và mức trọng yếu;
- theo dõi mức sử dụng;
- xác định owner yêu cầu tăng;
- đánh giá chi phí và tác động;
- phê duyệt tăng quota;
- rà soát quota không còn cần.

Không nên nâng quota rộng chỉ để giải quyết lỗi triển khai tạm thời.

### 13.4. Chi phí shared services

Chi phí network hub, logging, security tooling và backup có thể được phân bổ theo quy tắc minh bạch. Nếu không có cost allocation, các workload có thể không nhận thức được chi phí thật hoặc tranh chấp trách nhiệm ngân sách.

### 13.5. FinOps

FinOps kết nối kỹ thuật, tài chính và nghiệp vụ để tối ưu chi phí cloud. Account policy cần hỗ trợ dữ liệu chi phí đủ chính xác, owner rõ, tag nhất quán, forecast và cơ chế review. Tối ưu chi phí không được làm suy giảm kiểm soát bảo mật hoặc khả năng phục hồi mà chưa đánh giá rủi ro.

## 14. Resource policy, quota và giới hạn kỹ thuật

Ngoài policy cấp tổ chức, cần quy định tài nguyên nào được tạo và cách cấu hình.

### 14.1. Resource baseline

Baseline có thể bao gồm:

- loại dịch vụ và SKU được phép;
- image/base image được phê duyệt;
- encryption mặc định;
- network exposure;
- logging và diagnostic settings;
- backup và retention;
- tagging;
- quyền truy cập;
- giới hạn public endpoint;
- cấu hình bảo vệ dữ liệu.

### 14.2. Policy as code

Policy as code biểu diễn quy tắc bằng mã để có thể review, kiểm thử, version control và triển khai nhất quán. Quy trình cần:

- owner của policy;
- repository và branch protection;
- peer review;
- test policy với mẫu hợp lệ/không hợp lệ;
- phê duyệt thay đổi;
- triển khai theo môi trường;
- theo dõi kết quả và rollback;
- lưu lịch sử phiên bản.

### 14.3. Ngăn drift

Configuration drift là tình trạng tài nguyên lệch khỏi baseline do thay đổi thủ công, tự động hoặc lỗi pipeline. Cần phát hiện, phân loại và xử lý drift. Không phải mọi khác biệt đều phải tự động sửa; cần xem ảnh hưởng và owner.

### 14.4. Tài nguyên công khai

Public storage, database, VM, endpoint hoặc service cần được kiểm soát. Chính sách có thể cấm mặc định và yêu cầu exception cho trường hợp có mục đích rõ, biện pháp bảo vệ và thời hạn. Phát hiện public exposure cần được xử lý theo mức độ và khả năng tiếp cận dữ liệu.

## 15. Vòng đời account/subscription

Account/subscription cần có trạng thái và quy trình xuyên suốt, không chỉ tạo một lần rồi để tồn tại vô thời hạn.

~~~mermaid
flowchart TD
    A[Yêu cầu cấp phát] --> B[Phân loại và phê duyệt]
    B --> C[Tạo từ landing zone]
    C --> D[Áp dụng baseline và guardrails]
    D --> E[Kiểm tra readiness]
    E --> F[Hoạt động và giám sát]
    F --> G[Định kỳ rà soát]
    G --> H{Còn nhu cầu?}
    H -- Có --> F
    H -- Thay đổi owner/phạm vi --> I[Đánh giá và cập nhật]
    I --> F
    H -- Không --> J[Đóng và xử lý dữ liệu/tài nguyên]
    J --> K[Xác minh và lưu hồ sơ]
~~~

### 15.1. Request và approval

Yêu cầu cần nêu mục đích, owner, dữ liệu, môi trường, region, chi phí, quota và thời hạn. Phê duyệt theo mức rủi ro và thẩm quyền.

### 15.2. Provisioning

Tạo đơn vị quản lý từ mẫu đã được kiểm soát. Tự động áp dụng identity, policy, network, logging, security tooling, billing và tag.

### 15.3. Readiness validation

Trước khi bàn giao, xác minh:

- owner và contact;
- billing và cost center;
- policy baseline;
- quyền quản trị;
- logging và monitoring;
- security posture;
- network;
- region và service restrictions;
- budget và quota;
- inventory.

### 15.4. Vận hành và rà soát định kỳ

Rà soát:

- owner còn đúng;
- mục đích sử dụng còn hợp lệ;
- quyền và role;
- tài nguyên không sử dụng;
- policy compliance và drift;
- chi phí và budget;
- log/alert;
- ngoại lệ và risk acceptance;
- phụ thuộc và dữ liệu;
- ngày hết hạn.

### 15.5. Thay đổi owner hoặc mục đích

Khi chuyển workload, thay owner, đổi pháp nhân, region hoặc phân loại dữ liệu, cần đánh giá tác động đến quyền, billing, nghĩa vụ, backup, log và hợp đồng. Không chỉ đổi tag mà bỏ qua các kiểm soát liên quan.

### 15.6. Đóng account/subscription/project

Trước khi đóng:

- xác nhận business owner không còn nhu cầu;
- xác định tài nguyên và phụ thuộc;
- xuất hoặc lưu dữ liệu cần giữ;
- đáp ứng retention và legal hold;
- thu hồi quyền và credential;
- chấm dứt kết nối và tích hợp;
- xử lý backup/snapshot;
- hủy tài nguyên theo quy trình;
- giải quyết billing và cam kết;
- xác minh log và bằng chứng cần lưu;
- cập nhật inventory và register.

Không nên đóng account chỉ vì không còn workload nhìn thấy; có thể còn snapshot, backup, domain, key, log hoặc nghĩa vụ hợp đồng.

## 16. Quản lý ngoại lệ và risk acceptance

Không phải mọi workload đều có thể tuân theo baseline giống nhau. Một số yêu cầu có thể cần ngoại lệ do giới hạn kỹ thuật, legacy, yêu cầu khách hàng hoặc tính chất dịch vụ. Ngoại lệ phải được quản trị có thời hạn.

### 16.1. Hồ sơ ngoại lệ

Một yêu cầu ngoại lệ cần có:

- policy/control bị yêu cầu ngoại lệ;
- account/subscription/project và tài nguyên liên quan;
- lý do và mục tiêu;
- rủi ro và tác động;
- biện pháp bù đắp;
- owner;
- người phê duyệt;
- thời hạn;
- trigger đánh giá lại;
- kế hoạch khắc phục lâu dài;
- bằng chứng và lịch sử rà soát.

### 16.2. Thẩm quyền

Ngoại lệ có mức rủi ro cao cần được phê duyệt ở cấp phù hợp. Người yêu cầu không nên tự phê duyệt. CISO/GRC có thể đánh giá và tư vấn, nhưng quyền chấp nhận rủi ro phải theo ma trận thẩm quyền.

### 16.3. Giới hạn của acceptance

Risk acceptance không thay thế nghĩa vụ pháp lý, giấy phép hoặc cam kết hợp đồng bắt buộc. Nếu baseline phản ánh nghĩa vụ bắt buộc, cần xử lý theo quy định và tham vấn pháp chế/compliance; không dùng một phiếu ngoại lệ nội bộ để bỏ qua nghĩa vụ.

### 16.4. Tự động hết hạn

Ngoại lệ cần có expiry date và cơ chế cảnh báo. Khi hết hạn, phải gia hạn có đánh giá lại, khắc phục hoặc dừng hoạt động theo quyết định. Không nên để ngoại lệ tồn tại vô thời hạn.

## 17. Quản trị thay đổi policy và cấu trúc

Thay đổi hierarchy, policy, identity, billing hoặc network có thể ảnh hưởng nhiều workload. Cần có quy trình change management.

### 17.1. Thay đổi cần review

- tạo, di chuyển hoặc xóa OU/folder/management group;
- thay đổi SCP, Azure Policy hoặc Organization Policy;
- thay đổi quyền quản trị cấp cao;
- thay đổi billing account hoặc cost allocation;
- thay đổi region/service allowlist;
- thay đổi network hub, peering hoặc routing;
- thay đổi log destination hoặc retention;
- thay đổi baseline image hoặc encryption;
- thay đổi account owner hoặc pháp nhân;
- thay đổi automation/account vending.

### 17.2. Quy trình thay đổi

~~~mermaid
flowchart TD
    A[Change request] --> B[Phân tích phạm vi và phụ thuộc]
    B --> C[Đánh giá bảo mật, tuân thủ và chi phí]
    C --> D[Kiểm thử policy/automation]
    D --> E[Phê duyệt theo thẩm quyền]
    E --> F[Triển khai có kiểm soát]
    F --> G[Kiểm tra tác động và drift]
    G --> H[Cập nhật tài liệu và bằng chứng]
~~~

### 17.3. Thử nghiệm trước khi áp dụng rộng

Policy mới nên được thử ở môi trường kiểm thử hoặc chế độ audit/dry-run khi nền tảng hỗ trợ. Sau khi hiểu tác động và xử lý false positive, có thể triển khai theo nhóm hoặc theo đợt. Với policy có thể chặn workload production, cần kế hoạch rollback và owner trực.

## 18. Multi-cloud governance

Doanh nghiệp sử dụng nhiều nhà cung cấp cần một bộ nguyên tắc chung, đồng thời cho phép triển khai theo cơ chế riêng của từng nền tảng.

### 18.1. Chuẩn trung lập nhà cung cấp

Có thể định nghĩa các yêu cầu chung:

- mỗi đơn vị cloud có owner và cost owner;
- workload production được tách khỏi sandbox;
- danh tính doanh nghiệp và MFA được sử dụng;
- quyền đặc quyền có kiểm soát;
- region và dịch vụ được phê duyệt;
- logging được tập trung;
- mã hóa và quản lý key theo phân loại;
- tag/metadata bắt buộc;
- budget và quota;
- ngoại lệ có thời hạn;
- quy trình đóng và lưu bằng chứng.

### 18.2. Ánh xạ sang nền tảng

Mỗi yêu cầu chung cần có mapping:

| Control intent | AWS | Azure | Google Cloud |
|---|---|---|---|
| Phân tách workload | Account/OU | Subscription/Management Group | Project/Folder |
| Giới hạn hành động cấp cao | SCP, IAM boundaries và permission design | Azure Policy, RBAC và PIM | Organization Policy, IAM |
| Danh tính tập trung | IAM Identity Center/federation | Microsoft Entra ID | Workforce Identity Federation/Cloud IAM |
| Kiểm tra cấu hình | AWS Config, security services | Azure Policy, Defender for Cloud | Asset Inventory, Security Command Center |
| Phân bổ chi phí | Cost allocation tags, billing reports | Cost Management, tags | Billing account, labels/tags |

Mapping phải ghi rõ khác biệt về phạm vi, quyền kế thừa, hành vi deny/allow và giới hạn kỹ thuật. Không nên đánh giá một nền tảng compliant chỉ vì đã bật một dịch vụ có tên tương tự.

### 18.3. Quản trị policy catalog

Policy catalog có thể có:

- control ID trung lập;
- mục tiêu kiểm soát;
- rủi ro được xử lý;
- yêu cầu tối thiểu;
- mapping tới từng nhà cung cấp;
- cách kiểm tra;
- bằng chứng;
- owner;
- phiên bản và ngày hiệu lực.

### 18.4. Quản lý khoảng trống giữa các nền tảng

Nếu một nền tảng không hỗ trợ cùng mức kiểm soát, cần xác định biện pháp bù đắp, rủi ro còn lại và người phê duyệt. Không nên giả định các cơ chế native có thể thay thế hoàn toàn nhau.

## 19. Tích hợp account policy với governance, risk và compliance

Account/subscription policy cần liên kết với các cấu phần GRC khác.

### 19.1. Risk register

Các rủi ro có thể gồm:

- account không có owner;
- quyền quản trị quá rộng;
- production và non-production dùng chung ranh giới;
- public exposure ngoài kiểm soát;
- region không phù hợp;
- log không được tập trung;
- billing không phân bổ được;
- quota không được kiểm soát;
- ngoại lệ hết hạn;
- account không sử dụng nhưng còn credential/tài nguyên.

### 19.2. Control register

Mỗi guardrail nên có control ID, mục tiêu, phạm vi, owner, tần suất, cách kiểm tra, bằng chứng và trạng thái. Có thể liên kết một control với nhiều account/subscription.

### 19.3. Compliance mapping

Yêu cầu pháp lý, hợp đồng và tiêu chuẩn cần được ánh xạ tới:

- account/subscription thuộc phạm vi;
- loại dữ liệu và region;
- policy/control liên quan;
- owner;
- bằng chứng;
- ngoại lệ;
- trạng thái đáp ứng.

### 19.4. Internal audit và external assurance

Kiểm toán có thể kiểm tra mẫu account/subscription để xác minh policy được áp dụng, quyền phù hợp, logging hoạt động và chi phí được phân bổ. Báo cáo bên ngoài có thể hỗ trợ, nhưng cần xem phạm vi và kỳ; không tự chứng minh toàn bộ organization tuân thủ.

## 20. Chỉ số và báo cáo quản trị

Chỉ số cần phản ánh chất lượng governance và rủi ro, không chỉ số lượng account.

| Chỉ số | Ý nghĩa |
|---|---|
| Owner coverage | Tỷ lệ account/subscription có business và technical owner |
| Baseline compliance | Tỷ lệ đơn vị đạt baseline bắt buộc |
| Policy drift | Số và tuổi sai lệch policy |
| Privileged access review | Tỷ lệ quyền đặc quyền được rà soát đúng hạn |
| MFA coverage | Tỷ lệ danh tính quản trị áp dụng MFA theo chuẩn |
| Logging coverage | Tỷ lệ đơn vị gửi đủ log trọng yếu về hệ thống tập trung |
| Region compliance | Tỷ lệ workload ở region được phép |
| Public exposure | Số tài nguyên công khai ngoài ngoại lệ hợp lệ |
| Tag completeness | Tỷ lệ đơn vị có tag/metadata bắt buộc |
| Budget coverage | Tỷ lệ account/subscription có budget và owner nhận cảnh báo |
| Cost variance | Chênh lệch chi phí so với forecast/budget |
| Unused account | Số đơn vị không hoạt động hoặc không còn owner |
| Exception overdue | Số ngoại lệ quá hạn |
| Account closure lead time | Thời gian từ yêu cầu đóng đến xác minh hoàn tất |
| Vending success rate | Tỷ lệ cấp phát đúng baseline ngay lần đầu |

### 20.1. Dashboard cho cloud governance

Báo cáo quản trị có thể nhóm theo:

- nhà cung cấp cloud;
- OU/management group/folder;
- business unit;
- workload và môi trường;
- mức độ trọng yếu;
- phân loại dữ liệu;
- region;
- trạng thái policy;
- chi phí và ngoại lệ.

### 20.2. Ngưỡng và hành động

Mỗi KRI/KPI cần có owner, ngưỡng, tần suất và hành động khi vượt ngưỡng. Ví dụ, account production thiếu log cần được xử lý ưu tiên; subscription vượt budget cần xác định nguyên nhân, forecast và quyết định điều chỉnh.

## 21. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Cloud governance board | Phê duyệt nguyên tắc, cấu trúc và ngoại lệ trọng yếu |
| Cloud platform team | Xây dựng landing zone, account vending và baseline |
| Cloud account/subscription owner | Chịu trách nhiệm đơn vị quản lý và phối hợp tuân thủ |
| Workload owner | Chịu trách nhiệm ứng dụng, dữ liệu và rủi ro workload |
| Security/CISO | Xác định guardrails và giám sát posture |
| IAM team | Quản lý federation, role, MFA và quyền đặc quyền |
| Network team | Quản lý kết nối, phân đoạn và kiểm soát lưu lượng |
| FinOps/Finance | Quản lý billing, budget, forecast và phân bổ chi phí |
| Legal/Compliance/Privacy | Xác định nghĩa vụ, khu vực dữ liệu và yêu cầu tuân thủ |
| Procurement/vendor management | Quản lý nhà cung cấp, hợp đồng và phụ thuộc |
| Operations/SRE | Giám sát, phục hồi và vận hành dịch vụ |
| Internal audit | Đánh giá độc lập thiết kế và hiệu lực governance |

### 21.1. RACI tham khảo

| Hoạt động | Governance board | Platform team | Security/IAM | Workload owner | FinOps | Legal/Compliance |
|---|---|---|---|---|---|---|
| Phê duyệt account policy | A | R | C | C | C | C |
| Thiết kế hierarchy | A | R | C | C | C | I |
| Cấp phát account/subscription | I | A/R | C | C | C | I |
| Áp dụng security baseline | I | R | A | C | I | C |
| Quản lý workload và dữ liệu | I | C | C | A/R | I | C |
| Budget và cost allocation | I | C | I | R | A | I |
| Ngoại lệ bảo mật | A theo thẩm quyền | C | R | R | I | C |
| Rà soát tuân thủ | I | R | R | R | C | A |
| Đóng account/subscription | I | R | C | A | C | C |

RACI cần được điều chỉnh theo cơ cấu và ma trận thẩm quyền thực tế.

## 22. Ví dụ: chính sách account/subscription cho doanh nghiệp tài chính

Một doanh nghiệp tài chính sử dụng Azure cho hệ thống giao dịch, báo cáo và phân tích. Tổ chức có dữ liệu nhạy cảm, workload production trọng yếu và nhiều đội phát triển.

### 22.1. Thiết kế cấu trúc

- management group cấp cao cho platform governance;
- subscription production riêng cho hệ thống giao dịch;
- subscription non-production cho dev/test;
- subscription shared services cho logging, network và security tooling;
- subscription sandbox có quota và thời hạn;
- phân vùng theo yêu cầu dữ liệu và vận hành.

### 22.2. Chính sách chính

- mọi subscription phải có owner, cost center và criticality;
- quyền quản trị qua Entra ID và PIM theo quy trình;
- MFA bắt buộc với danh tính đặc quyền;
- Azure Policy áp dụng region, tag, encryption và logging baseline;
- production không cho phép public storage mặc định;
- log quản trị và chẩn đoán gửi về workspace tập trung;
- budget và cảnh báo gắn với cost owner;
- ngoại lệ phải có owner, expiry và phê duyệt;
- đóng subscription phải xác minh dữ liệu, backup và nghĩa vụ lưu trữ.

### 22.3. Kiểm tra trước khi bàn giao

Platform team xác minh subscription được đặt đúng management group, policy được áp dụng, quyền owner hạn chế, log được gửi, budget được cấu hình và inventory có metadata. Workload owner xác nhận dữ liệu, region và mục đích sử dụng.

### 22.4. Xử lý ngoại lệ

Một ứng dụng legacy chưa hỗ trợ private endpoint cần truy cập qua public endpoint. Owner phải nêu lý do, dữ liệu liên quan, kiểm soát bù đắp, phạm vi IP, giám sát, thời hạn và kế hoạch chuyển đổi. Security/GRC đánh giá, cấp có thẩm quyền quyết định và ngoại lệ được theo dõi tới khi hết hạn.

## 23. Ví dụ: cấp phát AWS account cho workload mới

Một nhóm phát triển cần AWS account mới cho dịch vụ phân tích dữ liệu.

Quy trình:

1. tạo yêu cầu với workload, owner, cost center, data classification và region;
2. xác định account thuộc OU phù hợp;
3. phê duyệt quyền và ngân sách;
4. tạo account qua account vending workflow;
5. liên kết billing và cost allocation tags;
6. cấu hình federation và role;
7. áp dụng SCP và baseline cấu hình;
8. cấu hình VPC, DNS, egress và kết nối;
9. bật CloudTrail và gửi log tới kho tập trung;
10. cấu hình security posture, alert và inventory;
11. đặt budget, quota và service allowlist;
12. kiểm tra policy compliance và bàn giao owner.

Nếu workload xử lý dữ liệu nhạy cảm, cần thêm đánh giá region, key management, data access, retention, backup và nghĩa vụ áp dụng. Không nên cho phép nhóm tự tạo account bằng email cá nhân rồi chuyển giao sau.

## 24. Những sai lầm thường gặp

- **Gom mọi workload vào một account/subscription:** blast radius lớn và quyền khó phân tách. Cần thiết kế ranh giới theo rủi ro và trách nhiệm.
- **Tạo quá nhiều account không có chuẩn:** chi phí vận hành và quản trị tăng. Cần mô hình phân tách có nguyên tắc.
- **Nhầm account, subscription và project là giống nhau:** policy áp dụng sai phạm vi. Cần mapping theo chức năng từng nền tảng.
- **Không có owner:** không ai xử lý cảnh báo, chi phí và ngoại lệ. Cần owner bắt buộc trước khi cấp phát.
- **Cấp quyền owner rộng:** tăng nguy cơ thao tác sai hoặc lạm dụng. Cần least privilege và privileged access management.
- **Dùng tài khoản cá nhân làm root/admin:** mất khả năng kiểm soát khi nhân sự rời tổ chức. Cần danh tính tổ chức và break-glass được quản lý.
- **Không tách production và non-production:** dữ liệu và quyền thử nghiệm có thể ảnh hưởng hệ thống thật. Cần ranh giới và quy tắc dữ liệu.
- **Bật policy nhưng không giám sát:** drift tồn tại lâu. Cần detective controls và owner xử lý.
- **Chỉ có preventive policy:** cấu hình sai hoặc thay đổi ngoài luồng không được phát hiện. Cần phối hợp preventive, detective và corrective.
- **Coi tag là kiểm soát bảo mật:** tag không ngăn truy cập. Cần IAM và policy enforcement.
- **Không bật log ngay từ đầu:** thiếu bằng chứng khi có sự cố. Cần tích hợp logging vào account vending.
- **Không giới hạn region/dịch vụ:** dữ liệu và tài nguyên có thể đi ngoài phạm vi đã đánh giá. Cần allowlist và quy trình ngoại lệ.
- **Không quản lý billing và quota:** phát sinh chi phí bất ngờ. Cần budget, alert và owner.
- **Ngoại lệ vô thời hạn:** baseline bị suy yếu dần. Cần expiry và review.
- **Đóng account quá nhanh:** mất dữ liệu, log hoặc bằng chứng cần lưu. Cần checklist decommission.
- **Không rà soát phụ thuộc:** đóng account gây gián đoạn dịch vụ khác. Cần dependency mapping.
- **Giả định policy đa cloud giống nhau:** bỏ qua khác biệt kế thừa và quyền. Cần kiểm thử mapping từng nền tảng.

## 25. Checklist Account và subscription policy

Trước khi tạo:

- mục đích, workload và owner đã xác định;
- business unit, cost center và criticality đã có;
- dữ liệu, pháp nhân và region được phân loại;
- hierarchy và ranh giới phù hợp;
- dịch vụ và quota cần thiết đã được xác định;
- yêu cầu bảo mật, tuân thủ và nhà cung cấp đã được xem xét.

Khi cấp phát:

- account/subscription/project được tạo qua quy trình được kiểm soát;
- identity federation, MFA và role đã cấu hình;
- break-glass được quản lý;
- policy baseline và guardrails đã áp dụng;
- network và region phù hợp;
- logging, monitoring và security tooling hoạt động;
- tag, inventory, budget và quota có đủ;
- owner xác nhận tiếp nhận.

Trong vận hành:

- quyền đặc quyền được rà soát;
- policy drift và public exposure được giám sát;
- log được tập trung và lưu đúng thời hạn;
- budget, cost và quota được theo dõi;
- ngoại lệ có thời hạn và được rà soát;
- thay đổi cấu trúc/policy được phê duyệt;
- owner và mục đích còn hợp lệ.

Khi đóng:

- workload và phụ thuộc đã được chuyển hoặc kết thúc;
- dữ liệu, backup, snapshot và log được xử lý đúng;
- credential và quyền đã thu hồi;
- billing và cam kết được giải quyết;
- nghĩa vụ retention/legal hold được đáp ứng;
- inventory, register và hồ sơ được cập nhật;
- việc đóng được xác minh và phê duyệt.

## 26. Mẫu yêu cầu cấp phát account/subscription

~~~text
Request ID:
Cloud provider:
Requested unit: Account / Subscription / Project
Business purpose:
Workload / product:
Business owner:
Technical owner:
Cost owner / Cost center:
Environment:
Criticality:
Data classification:
Legal entity / jurisdiction:
Required regions:
Required services:
Network/connectivity:
Identity/access requirements:
Logging/monitoring requirements:
Security/compliance scope:
Supplier/dependencies:
Budget:
Quota:
Start date:
Expiry/review date:
Approver:
Landing zone / hierarchy target:
Provisioning result:
Readiness validation:
Evidence location:
~~~

## 27. Câu hỏi kiểm tra chất lượng policy

1. Chính sách có phân biệt đúng account, subscription, project và các cấp tổ chức không?
2. Ranh giới có phù hợp với dữ liệu, mức trọng yếu và blast radius không?
3. Mọi đơn vị quản lý có business owner, technical owner và cost owner không?
4. Production và non-production có được phân tách phù hợp không?
5. Quy trình account vending có áp dụng baseline ngay từ đầu không?
6. Identity federation, MFA và privileged access có được kiểm soát không?
7. Break-glass có được bảo vệ, giám sát và hậu kiểm không?
8. Region, dịch vụ và network exposure có guardrails không?
9. Logging và security posture có được bật và giám sát không?
10. Encryption, key và secrets có owner và quy trình vòng đời không?
11. Billing, budget, quota và tag có hỗ trợ trách nhiệm giải trình không?
12. Policy có preventive, detective và corrective controls không?
13. Ngoại lệ có lý do, owner, approver, expiry và kế hoạch khắc phục không?
14. Thay đổi policy và hierarchy có được kiểm thử, phê duyệt và ghi nhận không?
15. Quy trình đóng account có xử lý dữ liệu, backup, log, credential và phụ thuộc không?
16. Mapping multi-cloud có xét khác biệt về phạm vi và kế thừa policy không?
17. Bằng chứng có thể truy vết từ yêu cầu tới cấu hình và kết quả vận hành không?

Nếu câu trả lời cho một yêu cầu trọng yếu chưa rõ, cần ghi nhận khoảng trống, người phụ trách và thời hạn xử lý trước khi đánh dấu đơn vị cloud sẵn sàng.

## Kết luận

Account và subscription policy xác định cách tổ chức thiết kế, cấp phát, bảo vệ, giám sát và đóng các đơn vị quản lý cloud. Chính sách hiệu quả cần phân biệt đúng cấu trúc từng nhà cung cấp, thiết kế ranh giới theo rủi ro, gắn owner và cost owner, áp dụng identity cùng guardrails, kiểm soát region/dịch vụ/network, bật logging và security posture, quản lý ngân sách/quota và duy trì vòng đời có kiểm soát. Ngoại lệ phải có căn cứ, thẩm quyền và thời hạn; thay đổi phải được đánh giá và lưu bằng chứng. Khi account vending và policy enforcement được tích hợp vào landing zone, tổ chức có thể mở rộng cloud nhất quán, giới hạn blast radius và chứng minh trách nhiệm giải trình trong quản trị rủi ro an toàn thông tin.
