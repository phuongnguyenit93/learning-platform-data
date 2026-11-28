# Cloud account boundary

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cloud account boundary và vai trò của nó trong việc phân chia quyền quản trị, tài nguyên, dữ liệu, trách nhiệm và phạm vi rủi ro.
- Phân biệt ranh giới tài khoản với ranh giới tổ chức, tenant, subscription, project, mạng, danh tính và ranh giới dữ liệu.
- Thiết kế cách phân vùng tài khoản cloud theo môi trường, workload, mức độ nhạy cảm và trách nhiệm vận hành.
- Nhận diện các đường kết nối liên tài khoản qua IAM, mạng, dịch vụ chia sẻ, pipeline và luồng dữ liệu.
- Áp dụng guardrails, quyền tối thiểu, ghi log tập trung và quy trình quản lý vòng đời tài khoản.
- Xác định phạm vi kiểm kê, threat modeling và kiểm thử để phát hiện cấu hình làm suy yếu ranh giới.

## 1. Cloud account boundary là gì?

**Cloud account boundary (ranh giới tài khoản cloud)** là ranh giới quản trị và bảo mật được tạo bởi một đơn vị tài khoản hoặc đơn vị triển khai tương đương trong nền tảng cloud. Ranh giới này giúp xác định tài nguyên nào thuộc phạm vi quản lý, ai có quyền quản trị, chính sách nào áp dụng, dữ liệu và hoạt động được ghi nhận ở đâu, cũng như trách nhiệm của nhóm nào.

Tên gọi thay đổi theo nhà cung cấp. AWS sử dụng account; Azure tổ chức tài nguyên theo tenant, management group, subscription và resource group; Google Cloud sử dụng organization, folder và project. Các khái niệm này không hoàn toàn tương đương. Trong bài học, “tài khoản cloud” được dùng theo nghĩa chung cho đơn vị quản lý tài nguyên và chính sách mà tổ chức lựa chọn làm ranh giới phân vùng.

Ranh giới tài khoản thường hỗ trợ nhiều mục tiêu cùng lúc:

- **Quản trị:** xác định chủ sở hữu, người phê duyệt, ngân sách, quota và trách nhiệm vận hành.
- **Danh tính và quyền:** giới hạn principal, role, service account và quyền quản lý tài nguyên trong một phạm vi.
- **Cô lập:** giảm khả năng một sự cố hoặc cấu hình sai ảnh hưởng tới các workload khác.
- **Kiểm soát:** áp dụng baseline, policy, logging, network control và yêu cầu tuân thủ theo từng miền.
- **Quan sát:** theo dõi tài nguyên, thay đổi cấu hình, hoạt động quản trị và chi phí theo phạm vi rõ ràng.
- **Phản ứng sự cố:** hỗ trợ khoanh vùng, thu thập bằng chứng, thu hồi quyền và khôi phục tài nguyên.

Một ranh giới tài khoản có giá trị khi nó làm rõ quyền và đường kết nối thực tế. Việc tạo nhiều account, subscription hoặc project tự nó không bảo đảm cô lập. Quyền liên tài khoản, mạng dùng chung, danh tính trung tâm, dịch vụ chia sẻ và pipeline có quyền rộng có thể nối các miền lại với nhau.

## 2. Ranh giới tài khoản nằm ở đâu trong cấu trúc cloud?

Các nền tảng cloud thường có cấu trúc phân cấp. Tổ chức có thể áp dụng chính sách ở cấp cao, phân chia đơn vị quản lý ở cấp trung gian, rồi đặt tài nguyên vào các đơn vị account hoặc project.

| Nền tảng | Cấu trúc thường gặp | Thành phần kiểm soát liên quan |
|---|---|---|
| AWS | Organization → Organizational Unit (OU) → Account → tài nguyên | Service Control Policies (SCP), IAM, resource policy, AWS Organizations, CloudTrail, VPC và các cơ chế chia sẻ tài nguyên |
| Microsoft Azure | Microsoft Entra tenant → Management Group → Subscription → Resource Group → tài nguyên | Azure Policy, Azure RBAC, Privileged Identity Management (PIM), Activity Logs, Virtual Network và Private Link |
| Google Cloud | Organization → Folder → Project → tài nguyên | Organization Policy, IAM, Cloud Audit Logs, Shared VPC, VPC Service Controls và service account |

Cấu trúc cụ thể, tên dịch vụ và khả năng áp dụng policy phụ thuộc nền tảng cũng như cấu hình tổ chức. Cần đọc tài liệu và xác minh cấu hình của nhà cung cấp đang sử dụng trước khi thiết kế guardrail.

### 2.1. Tổ chức và tenant

Tổ chức hoặc tenant thường là miền quản trị cấp cao, nơi quản lý danh tính, quan hệ với nhà cung cấp, cấu trúc phân cấp và một số chính sách áp dụng rộng. Một tenant có thể chứa nhiều subscription; một cloud organization có thể chứa nhiều folder, project hoặc account.

Tenant identity là một ranh giới quan trọng vì nó ảnh hưởng tới cách người dùng được xác thực, ứng dụng được đăng ký và quyền được cấp. Tuy nhiên, việc hai subscription nằm trong cùng tenant không có nghĩa mọi tài nguyên đều có cùng chủ sở hữu hoặc cùng mức tin cậy.

### 2.2. Management group, folder và organizational unit

Đây là các đơn vị phân nhóm nằm giữa tổ chức và account/project. Chúng giúp áp dụng chính sách theo mục đích chung, chẳng hạn production, non-production, sandbox, regulated workloads hoặc shared services.

Không nên dùng cấu trúc phân cấp chỉ để phản ánh sơ đồ phòng ban. Hãy chọn cách phân nhóm hỗ trợ chính sách bảo mật, quyền quản trị và trách nhiệm vận hành. Một nhóm có nhiều workload với mức độ nhạy cảm khác nhau có thể cần phân vùng sâu hơn.

### 2.3. Account, subscription và project

Đây thường là đơn vị đặt tài nguyên, gắn quyền, theo dõi chi phí và áp dụng một phần cấu hình quản trị. Chúng có thể cung cấp mức cô lập hữu ích về danh tính, policy, quota và quản lý tài nguyên.

Tuy nhiên, ranh giới này không tự động ngăn mọi tương tác. Một role được tin cậy từ account khác, một mạng được peering, một storage resource có policy chia sẻ hoặc một pipeline dùng chung đều có thể tạo đường đi xuyên ranh giới.

### 2.4. Resource group và đơn vị con

Resource group, namespace hoặc nhóm tài nguyên giúp tổ chức tài nguyên trong một account hoặc project. Chúng hữu ích cho phân quyền, vòng đời và quản lý, nhưng thường không thay thế được ranh giới account khi cần tách biệt quyền quản trị, blast radius hoặc trách nhiệm độc lập.

**Nguyên tắc:** chọn ranh giới ở cấp đủ mạnh để thực thi chính sách và giới hạn sự cố; dùng các nhóm tài nguyên bên trong để tổ chức chi tiết hơn.

## 3. Ranh giới tài khoản không đồng nghĩa với ranh giới mạng

Một sai lầm phổ biến là coi account boundary và network boundary là một. Chúng kiểm soát các khía cạnh khác nhau:

| Ranh giới | Câu hỏi chính | Ví dụ |
|---|---|---|
| Account / project | Ai sở hữu và quản trị tài nguyên? Chính sách nào áp dụng? | Production account tách khỏi development account |
| Identity | Principal nào có thể đăng nhập hoặc gọi API? | Nhân viên quản trị qua identity provider; workload dùng service identity |
| Network | Thành phần nào có thể kết nối tới thành phần nào? | VPC/VNet, subnet, route, firewall, private endpoint |
| Data | Ai có thể đọc, sửa, chia sẻ hoặc khôi phục dữ liệu? | Storage policy, database role, encryption key và backup |
| Control plane | Ai có thể thay đổi cấu hình và quyền quản trị? | Cloud console, management API, organization policy |
| Operational | Ai triển khai, giám sát, ứng cứu và thay đổi hệ thống? | CI/CD, log platform, security operations và runbook |

Một dịch vụ có thể nằm trong account production nhưng chỉ chấp nhận kết nối từ workload ở account khác. Một người dùng có thể được xác thực bởi tenant trung tâm nhưng chỉ được cấp quyền vào một subscription cụ thể. Một database có thể nằm trong project riêng nhưng được chia sẻ qua private network hoặc resource policy.

Do đó, khi đánh giá ranh giới, cần xem cả mặt phẳng quản trị (control plane) lẫn mặt phẳng dữ liệu (data plane). Control plane cho phép tạo, sửa, xóa tài nguyên và thay đổi quyền. Data plane là nơi workload và người dùng thực hiện các thao tác nghiệp vụ như đọc object, truy vấn database hoặc gửi message. Một biện pháp bảo vệ tốt phải xác định ai được quyền trên cả hai mặt phẳng.

## 4. Khi nào nên tách tài khoản cloud?

Không có một số lượng account phù hợp cho mọi tổ chức. Quyết định phân tách nên dựa trên khác biệt về mức độ tin cậy, tác động sự cố, quyền quản trị, yêu cầu dữ liệu, vòng đời và trách nhiệm.

### 4.1. Tách theo môi trường

Production nên có phạm vi quản trị và quyền riêng với development, test và sandbox. Mục tiêu là hạn chế việc credential, thử nghiệm hoặc cấu hình không ổn định ở môi trường thấp hơn tạo đường đi tới dữ liệu hoặc dịch vụ production.

Ví dụ:

- Development account dùng dữ liệu giả lập, quyền phát triển có giới hạn và tài nguyên có thể tạo/xóa thường xuyên.
- Staging account mô phỏng cấu hình production nhưng dùng dữ liệu đã được kiểm soát.
- Production account giới hạn quyền triển khai, truy cập dữ liệu thật và thay đổi hạ tầng.
- Security/logging account lưu trữ bằng chứng và dữ liệu giám sát với quyền xóa bị giới hạn.

Nếu tất cả môi trường dùng chung một account, cần có các kiểm soát bổ sung rất rõ ràng về IAM, network, dữ liệu và quy trình triển khai. Việc chỉ đặt tên resource theo “dev” hoặc “prod” không tạo ra một ranh giới bảo mật.

### 4.2. Tách theo workload hoặc miền nghiệp vụ

Có thể tách workload khi chúng có:

- Mức độ nhạy cảm hoặc yêu cầu tuân thủ khác nhau.
- Nhóm chủ sở hữu và lịch phát hành độc lập.
- Quyền truy cập dữ liệu hoặc tích hợp khác nhau.
- Mức độ quan trọng, khả năng chịu rủi ro hoặc yêu cầu khôi phục khác nhau.
- Nhu cầu giới hạn blast radius khi một workload bị xâm nhập.

Ví dụ, hệ thống thanh toán có thể được đặt trong miền quản trị riêng với quyền triển khai và truy cập dữ liệu chặt hơn hệ thống phân tích nội bộ.

### 4.3. Tách shared services và security services

Các dịch vụ dùng chung như identity integration, DNS, network hub, artifact registry, monitoring, log archive và security tooling thường có ảnh hưởng tới nhiều account. Đặt chúng trong phạm vi riêng giúp quản lý chủ sở hữu, quyền và thay đổi tập trung.

Tuy nhiên, shared services cũng là mục tiêu có giá trị cao. Nếu một dịch vụ chia sẻ bị chiếm quyền, tác động có thể lan rộng tới nhiều account. Vì vậy cần giới hạn quyền quản trị, kiểm soát kết nối, xác minh danh tính của consumer và ghi nhận mọi hoạt động chia sẻ.

### 4.4. Tách theo yêu cầu dữ liệu hoặc pháp lý

Dữ liệu có yêu cầu riêng về vị trí lưu trữ, thời hạn lưu, quyền truy cập, mã hóa hoặc kiểm toán có thể cần miền quản lý riêng. Việc tách account hỗ trợ thực thi chính sách, nhưng không tự chứng minh tuân thủ. Cần xem cả dịch vụ được sử dụng, vị trí vùng, bản sao lưu, log, khóa mã hóa và bên thứ ba nhận dữ liệu.

### 4.5. Tránh phân tách quá mức

Quá nhiều account có thể làm tăng độ phức tạp của IAM, mạng, logging, chi phí, quota và quy trình ứng cứu. Tài khoản bị bỏ quên, thiếu chủ sở hữu hoặc không nhận baseline bảo mật có thể trở thành điểm yếu mới.

Trước khi tạo ranh giới mới, trả lời các câu hỏi:

1. Khác biệt về mức tin cậy, dữ liệu, quyền hoặc trách nhiệm là gì?
2. Ranh giới mới sẽ thực thi chính sách nào mà cấu trúc hiện tại chưa đáp ứng tốt?
3. Ai quản lý account, ai phê duyệt quyền và ai ứng cứu sự cố?
4. Các kết nối cần thiết qua ranh giới là gì?
5. Có thể duy trì baseline, logging, inventory và kiểm tra định kỳ trên account mới không?

## 5. Mô hình phân vùng tham khảo

Một mô hình phổ biến là phân tách các miền production, non-production, shared services và security. Đây là điểm khởi đầu để thảo luận, không phải cấu trúc bắt buộc.

~~~text
Cloud Organization / Tenant
|
+-- Governance
|   +-- Production OU / Folder
|   |   +-- Account: Customer-facing workloads
|   |   +-- Account: Payments
|   |
|   +-- Non-production OU / Folder
|   |   +-- Account: Development
|   |   +-- Account: Test and staging
|   |
|   +-- Shared services OU / Folder
|   |   +-- Account: Identity and DNS integration
|   |   +-- Account: Network hub
|   |   +-- Account: Artifact and platform services
|   |
|   +-- Security OU / Folder
|       +-- Account: Security tooling
|       +-- Account: Central log archive
|       +-- Account: Incident response
|
+-- Organization-level policies and identity controls
~~~

Mỗi account cần có chủ sở hữu, mục đích, môi trường, mức phân loại dữ liệu, policy baseline và danh sách kết nối được phê duyệt. Các miền production và security nên có quy trình quản trị đặc biệt vì chúng có quyền hoặc dữ liệu ảnh hưởng tới nhiều hệ thống.

### 5.1. Production

Production chứa workload phục vụ hoạt động thật và dữ liệu thật. Quyền quản trị nên giới hạn cho nhóm có trách nhiệm; quyền triển khai cần tách khỏi quyền đọc dữ liệu khi có thể. Thay đổi nhạy cảm cần được ghi nhận và có quy trình phê duyệt phù hợp.

### 5.2. Non-production

Non-production phục vụ phát triển và kiểm thử. Dữ liệu thật cần được thay bằng dữ liệu giả lập hoặc được làm giảm khả năng nhận dạng theo yêu cầu. Credential, kết nối và role của môi trường này không nên có đường truy cập rộng vào production.

### 5.3. Shared services

Shared services cung cấp khả năng dùng chung. Cần xác định consumer nào được sử dụng, giao diện chia sẻ nào được mở, quyền nào được cấp và cách thu hồi khi một workload không còn cần dịch vụ.

### 5.4. Security và log archive

Security account có thể chứa công cụ giám sát, cấu hình phát hiện, điều phối ứng cứu và log tập trung. Log archive cần bảo vệ tính toàn vẹn, thời gian lưu giữ và quyền xóa. Tài khoản quản trị thường ngày không nên có quyền sửa hoặc xóa bằng chứng bảo mật ngoài quy trình được kiểm soát.

### 5.5. Management và break-glass

Tổ chức cần có cách quản lý quyền cấp cao và xử lý tình huống khẩn cấp. Tài khoản break-glass phải được bảo vệ, giám sát, kiểm tra định kỳ và chỉ dùng theo quy trình. Không dùng tài khoản khẩn cấp như tài khoản quản trị hằng ngày.

## 6. Danh tính và quyền liên tài khoản

Danh tính là một trong những đường xuyên ranh giới quan trọng nhất. Một account có thể được tách riêng về tài nguyên nhưng vẫn bị ảnh hưởng nếu principal từ account khác có quyền assume role, impersonate service account, quản lý subscription hoặc gọi API nhạy cảm.

### 6.1. Phân biệt quyền trong account và quyền liên account

Quyền trong account xác định principal được làm gì với tài nguyên thuộc phạm vi đó. Quyền liên account tạo quan hệ tin cậy giữa principal ở miền này và tài nguyên hoặc role ở miền khác.

Ví dụ về quan hệ liên account:

- Một pipeline ở account công cụ được phép triển khai vào account production.
- Một security service account được phép đọc metadata từ các project.
- Một workload ở account ứng dụng được phép đọc object từ storage account dùng chung.
- Nhóm vận hành trung tâm được cấp quyền hỗ trợ nhiều subscription.

Mỗi quan hệ cần có mục đích, chủ sở hữu, phạm vi quyền, điều kiện xác thực, thời hạn và cách thu hồi.

### 6.2. Quyền tối thiểu và trust policy

Chỉ cấp quyền cần cho một nhiệm vụ cụ thể. Tránh wildcard principal, quyền quản trị toàn account hoặc quyền truy cập mọi resource nếu use case chỉ cần một dịch vụ hoặc một tập tài nguyên.

Khi thiết lập trust giữa các miền, kiểm tra:

- Principal chính xác nào được tin cậy.
- Có điều kiện ràng buộc organization, account, project, workload hoặc môi trường hay không.
- Vai trò được assume có thời hạn và phạm vi quyền ra sao.
- Có xác minh external ID, audience, subject hoặc điều kiện tương đương phù hợp với cơ chế liên kết không.
- Có thể thu hồi quyền mà không làm gián đoạn các workload khác không.
- Hoạt động assume role hoặc impersonation có được ghi log và cảnh báo không.

Không coi việc principal nằm trong cùng organization là đủ để cấp quyền. Danh tính vẫn cần được xác minh và phân quyền theo mục đích.

### 6.3. Người dùng, workload identity và credential

Ưu tiên cơ chế danh tính liên kết hoặc credential ngắn hạn cho workload khi nền tảng hỗ trợ. Hạn chế khóa dài hạn, secret dùng chung và credential lưu trong mã nguồn hoặc pipeline.

Tách vai trò quản trị danh tính, quản trị hạ tầng, triển khai ứng dụng và truy cập dữ liệu khi mức độ rủi ro yêu cầu. Với tài khoản đặc quyền, dùng MFA, quyền tạm thời và quy trình phê duyệt phù hợp. Quyền của nhân viên nghỉ việc, nhà thầu kết thúc hợp đồng hoặc ứng dụng ngừng sử dụng cần được thu hồi kịp thời.

### 6.4. Guardrails ở cấp tổ chức

Các policy cấp organization, management group hoặc folder có thể ngăn một số cấu hình bị cấm, giới hạn vùng triển khai, hạn chế dịch vụ hoặc ngăn vô hiệu hóa logging. Ví dụ là SCP trong AWS, Azure Policy hoặc Organization Policy trong Google Cloud.

Guardrail thường đặt giới hạn cho những gì account con có thể thực hiện; nó không tự cấp quyền cho principal. Quyền thực tế còn phụ thuộc IAM, resource policy, trust relationship và các cơ chế khác. Cần kiểm tra cách các policy tương tác, thứ tự đánh giá và ngoại lệ của nền tảng cụ thể.

## 7. Kết nối mạng và dịch vụ dùng chung qua ranh giới

Kết nối giữa account có thể cần thiết cho vận hành, nhưng mỗi kết nối mở thêm một đường tương tác cần quản lý.

### 7.1. Mô hình hub-and-spoke

Trong mô hình hub-and-spoke, một miền mạng trung tâm cung cấp kết nối hoặc kiểm soát cho nhiều miền workload. Mô hình này hỗ trợ quản trị định tuyến, firewall, DNS và kết nối hybrid tập trung.

Cần tránh biến hub thành vùng tin cậy tuyệt đối. Kiểm soát vẫn phải giới hạn luồng theo nguồn, đích, giao thức và mục đích. Một spoke không nên tự động truy cập mọi spoke khác chỉ vì chúng cùng kết nối tới hub.

### 7.2. Peering, shared VPC và private connectivity

VPC/VNet peering, Shared VPC, Private Link hoặc cơ chế kết nối tương tự cho phép workload giao tiếp qua các ranh giới quản trị. Mỗi kết nối cần ghi rõ:

- Bên cung cấp và bên tiêu thụ.
- Dải địa chỉ, route và DNS được chia sẻ.
- Dịch vụ và cổng được phép.
- Có cho phép kết nối hai chiều hay chỉ một chiều.
- Ai có quyền thay đổi cấu hình.
- Cách giám sát, thu hồi và kiểm tra kết nối.

Không mặc định rằng private connectivity đồng nghĩa với an toàn. Kết nối riêng vẫn có thể bị lạm dụng nếu quyền ứng dụng yếu hoặc dịch vụ đích tin cậy request không đúng cách.

### 7.3. Egress và kết nối tới dịch vụ bên ngoài

Workload có thể tạo đường ra ngoài tới API nhà cung cấp, package registry, SaaS hoặc Internet. Kiểm soát egress giúp giảm khả năng dữ liệu bị đưa ra ngoài và hạn chế liên lạc tới hạ tầng không được phép.

Ghi nhận destination, giao thức, danh tính workload và loại dữ liệu có thể rời khỏi account. Các ngoại lệ cần chủ sở hữu, lý do và ngày xem xét lại. Log egress có ích cho điều tra, nhưng cần cân nhắc độ bao phủ, chi phí và bảo vệ dữ liệu log.

## 8. Ranh giới dữ liệu, mã hóa và lưu trữ

Ranh giới tài khoản cần được phản ánh trong quyền dữ liệu. Nếu account production chứa dữ liệu nhạy cảm nhưng account non-production có thể đọc bản sao đầy đủ, ranh giới đã không đạt mục tiêu cô lập.

### 8.1. Phân loại và định vị dữ liệu

Với từng luồng dữ liệu, ghi nhận:

- Chủ sở hữu dữ liệu và mục đích xử lý.
- Phân loại và mức nhạy cảm.
- Account/project nguồn và đích.
- Vùng địa lý, dịch vụ lưu trữ và bản sao.
- Principal có quyền đọc, sửa, xuất hoặc xóa.
- Thời hạn lưu giữ, backup và quy trình xóa.
- Bên thứ ba hoặc dịch vụ chia sẻ có nhận dữ liệu hay không.

### 8.2. Resource policy và quyền chia sẻ

Storage, database, message queue và các dịch vụ khác có thể có policy riêng cho phép principal hoặc account khác truy cập. Hãy rà soát cả IAM policy và resource policy. Một quyền bị giới hạn ở IAM có thể vẫn được mở bởi policy trên tài nguyên, tùy cơ chế đánh giá của nền tảng.

Chỉ chia sẻ tài nguyên với principal cụ thể và mục đích rõ ràng. Tránh policy công khai hoặc wildcard khi không cần. Với dữ liệu nhạy cảm, cần ghi log truy cập và xem xét việc xuất dữ liệu ra ngoài miền quản trị.

### 8.3. Khóa mã hóa

Khóa mã hóa có thể được quản lý tập trung hoặc trong từng account. Mỗi mô hình có trade-off về quản trị, khả năng khôi phục, phân quyền và phạm vi ảnh hưởng.

Nếu dùng khóa tập trung, giới hạn principal được phép sử dụng khóa, tách quyền quản lý khóa khỏi quyền đọc dữ liệu và theo dõi thao tác policy. Nếu dùng khóa theo account, cần có baseline về rotation, backup, quyền sử dụng và quy trình xử lý khi account bị đóng hoặc chuyển chủ sở hữu.

### 8.4. Backup và khôi phục

Backup cần có ranh giới quyền riêng đủ mạnh để một tài khoản quản trị bị xâm nhập không thể dễ dàng xóa cả dữ liệu gốc lẫn bản sao lưu. Cân nhắc tài khoản backup riêng, quyền xóa được giới hạn, immutable retention hoặc cơ chế bảo vệ tương đương của nhà cung cấp.

Kiểm thử khôi phục định kỳ để xác minh dữ liệu, khóa, cấu hình mạng và danh tính cần thiết vẫn có thể sử dụng khi account chính gặp sự cố.

## 9. Shared services và rủi ro tập trung

Shared services giúp giảm trùng lặp, chuẩn hóa và hỗ trợ vận hành. Đồng thời, chúng có thể tạo ra điểm tập trung quyền lực và phụ thuộc.

Các dịch vụ dùng chung thường gặp:

- Identity provider, federation và directory integration.
- DNS, certificate management và network hub.
- Logging, monitoring, SIEM và security tooling.
- Artifact registry, package mirror và CI/CD platform.
- Secret management, key management và cấu hình nền tảng.
- Backup, recovery và dịch vụ dữ liệu dùng chung.

Với mỗi dịch vụ, xác định provider, consumer, giao diện, quyền, dữ liệu, SLA, chủ sở hữu và cách xử lý khi dịch vụ bị xâm nhập hoặc gián đoạn.

Ví dụ, nếu một CI/CD account có quyền triển khai tới tất cả production accounts, đây là đường kiểm soát quan trọng. Cần bảo vệ repository, runner, identity federation, approval, artifact và secret. Nên giới hạn quyền triển khai theo workload, môi trường và thời gian; theo dõi mọi lần cấp hoặc sử dụng quyền.

Tương tự, log archive tập trung giúp điều tra nhưng cần bảo đảm workload hoặc account bị giám sát không thể sửa hoặc xóa bằng chứng. Phân tách quyền ghi log, quản trị nền tảng log và quyền truy xuất dữ liệu điều tra.

## 10. Quản lý vòng đời account và baseline bảo mật

Ranh giới chỉ hiệu quả khi được áp dụng nhất quán từ lúc tạo tới khi đóng account.

### 10.1. Tạo account

Nên cấp phát account qua quy trình có kiểm soát hoặc landing zone. Trước khi đưa vào sử dụng, xác định:

- Mục đích, owner, môi trường và phân loại dữ liệu.
- Vị trí trong hierarchy và policy áp dụng.
- Nhóm quản trị và phương thức đăng nhập.
- Baseline IAM, network, logging, encryption và tagging.
- Kết nối được phép tới shared services và account khác.
- Ngân sách, quota, region và yêu cầu tuân thủ.
- Cơ chế phát hiện thay đổi và liên hệ ứng cứu.

### 10.2. Baseline

Baseline thường bao gồm:

- Không dùng tài khoản root/owner cho công việc thường ngày; bảo vệ và giám sát quyền cấp cao.
- Bật MFA và quản lý quyền đặc quyền theo nguyên tắc tối thiểu.
- Ghi nhận hoạt động control plane và các log cần thiết của data plane.
- Gửi log tới miền lưu trữ tập trung có kiểm soát quyền xóa.
- Áp dụng network baseline, hạn chế ingress/egress và quản lý DNS.
- Quản lý secret, khóa mã hóa và credential theo chính sách.
- Bật policy guardrail, cấu hình phát hiện và cảnh báo.
- Gắn tag hoặc metadata về owner, môi trường, dữ liệu, chi phí và thời hạn.
- Theo dõi tài nguyên công khai, policy chia sẻ và quyền liên account.

### 10.3. Thay đổi và drift

Cấu hình có thể lệch khỏi baseline do thay đổi thủ công, pipeline, dịch vụ mới hoặc ngoại lệ tạm thời. So sánh cấu hình thực tế với trạng thái mong muốn; ghi nhận ai thay đổi, lý do, phê duyệt và thời hạn ngoại lệ.

Thay đổi cần được đánh giá tác động tới account boundary. Ví dụ: mở trust policy, thêm route, chia sẻ storage, tạo service account mới hoặc thay đổi log destination có thể tạo đường tấn công mới dù không thêm workload mới.

### 10.4. Đóng hoặc chuyển account

Trước khi đóng account, xác định dữ liệu cần giữ, log và bằng chứng, khóa mã hóa, DNS, certificate, tài nguyên được chia sẻ, trust relationship, backup, chi phí và các consumer phụ thuộc. Thu hồi quyền và credential, xóa hoặc chuyển dữ liệu theo chính sách, gỡ kết nối và cập nhật inventory.

Không đóng account chỉ dựa vào việc workload đã ngừng chạy. Tài khoản vẫn có thể chứa khóa, dữ liệu, role hoặc trust relationship đang được hệ thống khác sử dụng.

## 11. Lập bản đồ và đánh giá attack path xuyên account

Để đánh giá attack surface, cần nối account với các điểm vào, danh tính, dịch vụ và tài nguyên mà nó có thể truy cập. Một sơ đồ chỉ có tên account sẽ không thể hiện được các đường đi.

### 11.1. Thu thập dữ liệu

Sử dụng các nguồn được tổ chức cho phép:

- Inventory từ cloud organization, tenant, management group, subscription, folder, project và account.
- IAM role, service account, federation, trust policy và resource policy.
- Network topology, route, firewall, peering, shared network và private endpoint.
- Storage, database, encryption key, backup và data-sharing policy.
- CI/CD, artifact registry, secret store và deployment role.
- Audit log, configuration history, security finding và owner registry.

Ghi lại thời điểm, nguồn và độ tin cậy của dữ liệu. Tài nguyên không xuất hiện trong một nguồn có thể vẫn tồn tại ở nguồn khác hoặc do nhóm khác quản lý.

### 11.2. Vẽ đường kết nối

Với mỗi account, xác định:

1. Principal nào có thể quản trị account hoặc assume role vào account?
2. Workload nào có thể gọi API hoặc dịch vụ ở account khác?
3. Network path nào cho phép kết nối giữa các miền?
4. Resource policy nào cho phép đọc, ghi hoặc quản lý tài nguyên từ xa?
5. Shared service nào có thể thay đổi workload hoặc dữ liệu?
6. Có đường nào từ non-production, developer tooling hoặc bên thứ ba tới production không?
7. Nếu một account bị chiếm quyền, account nào và dữ liệu nào có thể bị ảnh hưởng tiếp?

### 11.3. Ví dụ attack path

~~~text
Tài khoản phát triển bị lộ credential
             |
             v
Quyền truy cập CI/CD dùng chung
             |
             v
Pipeline có role triển khai production
             |
             v
Account production
             |
             v
Thay đổi workload hoặc cấu hình
             |
             v
Dữ liệu khách hàng
~~~

Đây là kịch bản kiến trúc giả định. Điểm cần xem xét là credential ở account phát triển có thể kích hoạt pipeline hay không, pipeline có quyền triển khai rộng tới đâu, phê duyệt có độc lập không và log có đủ để truy vết.

Các biện pháp giảm thiểu có thể gồm tách runner theo môi trường, dùng workload identity ngắn hạn, giới hạn role triển khai theo account và service, yêu cầu phê duyệt độc lập cho production, xác minh artifact và bảo vệ log.

### 11.4. Đánh giá blast radius

Blast radius là phạm vi tài nguyên, dữ liệu, dịch vụ hoặc người dùng có thể bị ảnh hưởng khi một thành phần bị xâm nhập hoặc cấu hình sai. Để đánh giá, giả định một principal hoặc workload bị chiếm quyền rồi xác định:

- Quyền trực tiếp và quyền có thể đạt được tiếp theo.
- Account, project, subscription hoặc service có thể truy cập.
- Dữ liệu có thể đọc, sửa, xóa hoặc xuất.
- Khả năng thay đổi identity, network, logging và policy.
- Phụ thuộc chung khiến sự cố lan rộng.
- Khả năng cô lập, thu hồi credential và khôi phục.

Một account tách biệt nhưng có trust relationship quá rộng có thể có blast radius lớn. Một shared service có quyền cao cũng có thể trở thành điểm tập trung rủi ro.

## 12. Kiểm thử ranh giới tài khoản có phạm vi

Kiểm thử phải dựa trên phạm vi được phê duyệt. Trước khi thực hiện, xác định rõ organization/tenant, account/subscription/project, môi trường, principal thử nghiệm, loại thao tác, giới hạn và đầu mối liên hệ. Không tự ý thử quyền trên account hoặc dữ liệu không thuộc phạm vi.

Các hạng mục kiểm tra thường gồm:

| Hạng mục | Nội dung cần xác minh | Bằng chứng phù hợp |
|---|---|---|
| Account inventory | Có account/project nào thiếu owner, sai hierarchy hoặc không có baseline? | Inventory, owner registry, policy assignment |
| IAM và trust | Principal nào có quyền liên account, quyền có đúng mục đích và phạm vi? | Role binding, trust policy, access review, audit log |
| Guardrails | Policy cấp tổ chức có áp dụng đúng và có ngoại lệ không kiểm soát? | Policy evaluation, configuration record, exception register |
| Network | Các kết nối xuyên account có đúng nguồn, đích và giao thức? | Network topology, route, firewall và flow log |
| Resource sharing | Storage, database, key và service có bị chia sẻ quá rộng? | Resource policy, key policy, sharing configuration |
| Logging | Log có được gửi tới nơi lưu trữ độc lập và được bảo vệ khỏi sửa/xóa? | Audit configuration, destination policy, retention |
| CI/CD | Pipeline có quyền triển khai vượt quá workload hoặc môi trường cần thiết? | Pipeline identity, deployment role, approval history |
| Recovery | Có thể cô lập account và khôi phục dữ liệu khi có sự cố? | Kết quả diễn tập, backup và recovery test |

Khi kiểm thử quyền, dùng principal thử nghiệm và tài nguyên kiểm thử được chỉ định. Xác minh cả trường hợp được phép và bị từ chối. Với thay đổi có thể ảnh hưởng production, ưu tiên đánh giá cấu hình, policy simulation hoặc môi trường kiểm thử; mọi thao tác thực tế cần nằm trong kế hoạch được phê duyệt.

Mỗi phát hiện nên ghi account ID hoặc định danh nội bộ, owner, principal, tài nguyên, đường kết nối, policy liên quan, bằng chứng, tác động, biện pháp khắc phục và kết quả xác minh lại.

## 13. Ưu tiên rủi ro ở ranh giới cloud account

Một cấu hình sai ở account boundary có thể tạo tác động lớn nếu nó mở đường tới nhiều workload hoặc dữ liệu. Hãy đánh giá theo:

- **Khả năng tiếp cận:** principal hoặc dịch vụ nào có thể chạm tới ranh giới?
- **Phạm vi quyền:** quyền chỉ đọc, sửa, triển khai hay quản trị toàn account?
- **Độ nhạy cảm:** dữ liệu, workload hoặc chức năng đích quan trọng tới mức nào?
- **Khả năng lan rộng:** có trust relationship, shared service hoặc network path nào nối sang miền khác?
- **Khả năng phát hiện:** hoạt động có được log, cảnh báo và liên kết với owner không?
- **Khả năng phục hồi:** có thể thu hồi quyền, cô lập account và khôi phục dữ liệu không?

Ví dụ, một role liên account chỉ đọc metadata không có cùng tác động với role có thể sửa policy IAM, thay đổi network và triển khai workload. Một kết nối private tới database nhạy cảm cũng cần được đánh giá cùng quyền ứng dụng và phân quyền database, không chỉ dựa vào trạng thái private.

Có thể ưu tiên xử lý theo ba nhóm:

- **Khẩn cấp:** trust relationship không rõ chủ, credential đặc quyền bị lộ, account production có đường quản trị từ miền không tin cậy hoặc log có thể bị xóa bởi principal đang bị giám sát.
- **Có thời hạn:** quyền liên account rộng hơn nhu cầu, shared service chưa có owner rõ ràng, guardrail có ngoại lệ chưa được rà soát hoặc network path chưa có chủ sở hữu.
- **Theo dõi:** account cũ, policy chưa đồng nhất hoặc metadata thiếu nhưng chưa có đường tiếp cận đáng kể; cần gắn owner và thời hạn xử lý.

Không dùng số lượng account hay số policy làm thước đo duy nhất. Mục tiêu là biết ranh giới có thực thi đúng ý định và giới hạn được tác động của sự cố hay không.

## 14. Ví dụ thực tế: phân vùng một nền tảng SaaS

Giả sử một công ty vận hành nền tảng SaaS có dữ liệu hồ sơ khách hàng, thanh toán và dịch vụ phân tích. Công ty có các miền:

- Production workload account chứa API, worker và database phục vụ khách hàng.
- Payments account quản lý tích hợp thanh toán và dữ liệu giao dịch nhạy cảm.
- Development account dành cho nhóm phát triển.
- Shared services account cung cấp DNS, network hub và artifact registry.
- Security account nhận audit log, cảnh báo và công cụ ứng cứu.

### 14.1. Xác định ranh giới

Production và payments được tách vì dữ liệu, quyền và tác động sự cố khác nhau. Development không chứa dữ liệu khách hàng thật và không có quyền trực tiếp quản trị production. Shared services chỉ cung cấp giao diện cần thiết; consumer được đăng ký và giới hạn. Security account nhận log từ các miền nhưng quyền xóa log bị giới hạn.

### 14.2. Xác định kết nối được phép

| Nguồn | Đích | Mục đích | Kiểm soát cần có |
|---|---|---|---|
| Development | Artifact registry | Đẩy artifact thử nghiệm | Danh tính riêng, repository được phép, scan và tag |
| CI/CD production runner | Production workload | Triển khai bản phát hành | Identity ngắn hạn, role giới hạn, phê duyệt và audit |
| Production workload | Payments service | Xử lý giao dịch | Private connectivity, service identity, quyền API tối thiểu |
| Các account | Security log archive | Gửi audit log | Kênh ghi được kiểm soát, retention và quyền xóa riêng |
| Workload account | Shared DNS/network | Sử dụng dịch vụ nền tảng | Consumer allowlist, route và policy rõ ràng |

### 14.3. Phân tích kịch bản

Giả sử credential của một developer bị lộ. Nếu developer có thể truy cập account production hoặc sửa pipeline có quyền triển khai production, ranh giới môi trường không đạt mục tiêu. Cần thu hồi credential, kiểm tra hoạt động, đánh giá quyền kế thừa và xác minh artifact đã phát hành.

Nếu developer chỉ có quyền trong development, pipeline production dùng identity riêng, yêu cầu phê duyệt độc lập và log được lưu ở security account, sự cố có thể được khoanh vùng tốt hơn. Những kiểm soát này giảm khả năng lan rộng nhưng vẫn cần xác minh thực tế.

Giả sử tiếp theo một workload production bị xâm nhập. Nếu workload có quyền đọc toàn bộ storage trong payments account, tác động có thể vượt khỏi chức năng của nó. Thu hẹp resource policy, giới hạn API và phân quyền theo dịch vụ giúp giảm blast radius.

## 15. Những sai lầm thường gặp

- **Coi account là ranh giới cô lập tuyệt đối:** bỏ qua IAM trust, resource policy, network peering và shared services.
- **Dùng chung quyền quản trị cho mọi account:** làm giảm hiệu quả phân vùng và tăng khả năng lan rộng khi credential bị lộ.
- **Đặt production và development chung phạm vi quyền:** cho phép thử nghiệm hoặc công cụ phát triển ảnh hưởng tới dữ liệu và dịch vụ thật.
- **Chỉ dựa vào network isolation:** quên kiểm tra control plane, API quản trị, service identity và quyền dữ liệu.
- **Tạo account nhưng không có owner:** khiến baseline, logging, patching và incident response không được duy trì.
- **Chia sẻ dịch vụ quá rộng:** một shared service có thể trở thành điểm kiểm soát tập trung hoặc đường lan truyền sự cố.
- **Không kiểm tra resource policy:** IAM có vẻ hạn chế nhưng tài nguyên vẫn có thể được chia sẻ ngoài dự kiến.
- **Cho phép pipeline triển khai quá rộng:** một lỗi ở repository hoặc runner có thể tác động nhiều account.
- **Đóng account thiếu quy trình:** để sót credential, DNS, khóa, dữ liệu hoặc trust relationship.
- **Không kiểm tra ngoại lệ guardrail:** ngoại lệ tạm thời có thể tồn tại lâu và làm suy yếu chính sách cấp tổ chức.

## 16. Checklist thiết kế và rà soát cloud account boundary

- [ ] Mỗi account, subscription hoặc project có mục đích, owner và môi trường rõ ràng.
- [ ] Cấu trúc organization, tenant, management group, folder và account phản ánh yêu cầu quản trị và bảo mật.
- [ ] Production, non-production, shared services và security được phân vùng theo mức độ tin cậy phù hợp.
- [ ] Account mới nhận baseline IAM, network, logging, encryption, tagging và guardrail trước khi triển khai workload.
- [ ] Principal, role, service account và trust relationship liên account có owner và mục đích.
- [ ] Quyền liên account tuân theo nguyên tắc tối thiểu và có thể thu hồi.
- [ ] Kết nối mạng xuyên account có nguồn, đích, giao thức và chủ sở hữu được ghi nhận.
- [ ] Resource policy, storage sharing, database access và key policy được rà soát.
- [ ] Dữ liệu nhạy cảm có phân loại, nơi lưu trữ, luồng chia sẻ và thời hạn lưu giữ rõ ràng.
- [ ] Shared services có danh sách consumer, quyền quản trị và quy trình xử lý sự cố.
- [ ] CI/CD chỉ có quyền triển khai tới workload và môi trường cần thiết.
- [ ] Audit log được gửi tới miền lưu trữ có quyền xóa được kiểm soát.
- [ ] Có phát hiện drift, ngoại lệ policy và thay đổi trust/network/resource sharing.
- [ ] Có quy trình tạo, chuyển chủ sở hữu và đóng account.
- [ ] Attack path xuyên account và blast radius được đánh giá định kỳ.
- [ ] Kiểm thử ranh giới có phạm vi, principal thử nghiệm, bằng chứng và xác minh sau khắc phục.
- [ ] Có diễn tập thu hồi quyền, cô lập account và khôi phục dữ liệu.

## Kết luận

Cloud account boundary giúp tổ chức phân chia quyền quản trị, trách nhiệm, tài nguyên và phạm vi rủi ro. Giá trị bảo mật của ranh giới phụ thuộc vào cách nó kết hợp với identity, network, data, control plane, shared services và quy trình vận hành. Thiết kế tốt cần xác định rõ account nào thuộc phạm vi nào, kết nối nào được phép, principal nào có quyền vượt ranh giới và cách phát hiện thay đổi. Khi các ranh giới được kiểm kê, áp dụng guardrail, kiểm thử và duy trì theo vòng đời, tổ chức có thể giảm blast radius và kiểm soát attack surface trên toàn bộ môi trường cloud.

