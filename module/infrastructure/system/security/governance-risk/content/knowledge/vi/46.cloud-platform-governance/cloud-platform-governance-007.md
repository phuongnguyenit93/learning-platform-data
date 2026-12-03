# Platform control

Cloud và nền tảng dùng chung giúp tổ chức triển khai ứng dụng nhanh, mở rộng tài nguyên theo nhu cầu và tự động hóa vận hành. Tuy nhiên, một nền tảng có thể phục vụ nhiều nhóm, nhiều môi trường và nhiều loại dữ liệu. Nếu mỗi nhóm tự tạo tài khoản, mạng, danh tính, kho dữ liệu và pipeline theo cách riêng, tổ chức dễ hình thành cấu hình không nhất quán, quyền vượt mức, thiếu log, chi phí khó kiểm soát và khoảng trống trách nhiệm.

**Platform control (kiểm soát nền tảng)** là tập hợp nguyên tắc quản trị, chính sách, kiến trúc, cơ chế kỹ thuật và hoạt động giám sát nhằm bảo đảm nền tảng công nghệ được thiết kế, cấp phát, cấu hình, vận hành và thay đổi trong giới hạn rủi ro được chấp nhận. Kiểm soát nền tảng áp dụng cho lớp nền tảng dùng chung như cloud organization, account/subscription/project, mạng, danh tính, dịch vụ dữ liệu, container platform, CI/CD, logging, secrets, backup và các dịch vụ vận hành liên quan.

Trong SECURITY_GOVERNANCE_RISK, platform control kết nối quản trị cloud và platform với quản trị rủi ro an toàn thông tin. Mục tiêu là xác định ai có thể tạo và thay đổi tài nguyên, những cấu hình nào bắt buộc, cách phát hiện sai lệch, ai xử lý ngoại lệ và bằng chứng nào chứng minh kiểm soát đang hoạt động. Kiểm soát phải đủ nhất quán để bảo vệ tổ chức, đồng thời cho phép các nhóm phát triển và vận hành thực hiện công việc trong phạm vi được giao.

## 1. Platform control là gì?

Platform control là hệ thống kiểm soát áp dụng ở lớp nền tảng và các dịch vụ dùng chung. Nó định nghĩa những điều kiện tối thiểu mà mọi workload, tài khoản, môi trường hoặc nhóm sử dụng nền tảng phải tuân thủ, cùng cách giám sát và xử lý khi điều kiện không được đáp ứng.

Ví dụ:

- Chỉ danh tính được liên kết với hệ thống định danh tập trung mới được quản trị tài nguyên.
- Tài khoản production phải bật log quản trị và gửi log về hệ thống giám sát tập trung.
- Tài nguyên lưu dữ liệu nhạy cảm phải dùng cấu hình mã hóa và quyền truy cập đã phê duyệt.
- Workload không được công khai trực tiếp ra Internet nếu chưa có thiết kế và phê duyệt phù hợp.
- Pipeline triển khai phải dùng danh tính workload có quyền giới hạn, không dùng khóa cá nhân lưu lâu dài.
- Tài nguyên mới phải có owner, môi trường, phân loại dữ liệu và thông tin chi phí.
- Cấu hình vi phạm baseline phải được phát hiện, xử lý hoặc chấp nhận ngoại lệ có thời hạn.

### Platform control khác với kiểm soát một ứng dụng

Kiểm soát ứng dụng tập trung vào logic, dữ liệu và người dùng của một sản phẩm. Platform control tập trung vào năng lực và ranh giới dùng chung mà nhiều ứng dụng phụ thuộc. Một chính sách IAM ở cấp nền tảng có thể ảnh hưởng hàng trăm workload; một thay đổi network hub có thể tác động nhiều dịch vụ cùng lúc.

### Platform control không chỉ là công cụ

Cloud policy, configuration scanner, CI/CD gate và dashboard là phương tiện thực thi. Để kiểm soát có hiệu lực, tổ chức vẫn cần mục tiêu, phạm vi, chủ sở hữu, tiêu chí, quy trình xử lý, thẩm quyền và bằng chứng. Công cụ chỉ tạo cảnh báo mà không có người xử lý thì chưa tạo thành kiểm soát vận hành đầy đủ.

## 2. Mục tiêu quản trị và rủi ro cần kiểm soát

Platform control giúp duy trì trạng thái nền tảng phù hợp với yêu cầu an toàn thông tin, hoạt động và tuân thủ.

- **Ranh giới rõ ràng:** xác định account, project, subscription, network, tenant và môi trường thuộc phạm vi nào.
- **Quyền phù hợp:** giới hạn ai có thể tạo, đọc, sửa, xóa hoặc quản trị tài nguyên.
- **Cấu hình nhất quán:** áp dụng baseline và guardrails cho tài nguyên mới và hiện hữu.
- **Bảo vệ dữ liệu:** quản lý vị trí, phân loại, mã hóa, chia sẻ, lưu giữ và xóa dữ liệu.
- **Khả năng quan sát:** thu thập log, metric, trace và sự kiện bảo mật từ nền tảng.
- **Khả năng phục hồi:** bảo đảm backup, restore, failover và kế hoạch ứng phó phù hợp.
- **Quản trị thay đổi:** kiểm soát thay đổi kiến trúc, policy, network, IAM và dịch vụ dùng chung.
- **Tuân thủ:** liên kết cấu hình và bằng chứng với nghĩa vụ pháp lý, hợp đồng và chính sách.
- **Trách nhiệm giải trình:** gắn tài nguyên, quyết định và ngoại lệ với chủ sở hữu.
- **Kiểm soát chi phí:** phát hiện tài nguyên không owner, vượt ngân sách hoặc sử dụng sai mục đích.

Rủi ro thường gặp gồm tài khoản quản trị bị chiếm, tài nguyên công khai ngoài ý muốn, dữ liệu bị chia sẻ sai, log không đầy đủ, workload chạy cấu hình yếu, pipeline bị lạm dụng, thay đổi nền tảng gây gián đoạn, tài nguyên không có chủ sở hữu và phụ thuộc quá lớn vào một nền tảng hoặc nhà cung cấp.

## 3. Phân biệt governance, platform engineering và platform control

Ba khái niệm liên quan nhưng có trọng tâm khác nhau.

| Khái niệm | Trọng tâm | Kết quả |
|---|---|---|
| Platform governance | Quyết định nguyên tắc, quyền hạn, tiêu chuẩn, trách nhiệm và mức chấp nhận rủi ro | Chính sách, mô hình vận hành, thẩm quyền và cơ chế giám sát |
| Platform engineering | Xây dựng và vận hành nền tảng dùng chung để cung cấp năng lực cho nhóm phát triển | Landing zone, self-service, pipeline, template và dịch vụ nền tảng |
| Platform control | Thiết kế, thực thi và giám sát các ràng buộc nhằm duy trì trạng thái an toàn, phù hợp | Guardrails, policy, baseline, kiểm tra, cảnh báo và xử lý sai lệch |
| Workload security | Bảo vệ ứng dụng và workload cụ thể | Kiểm soát ở cấp ứng dụng, runtime, dữ liệu và người dùng |
| Cloud security posture management | Quan sát và đánh giá cấu hình, tài sản và rủi ro cloud | Findings, posture score, drift và remediation |

Governance quyết định điều gì cần được bảo vệ và ai chịu trách nhiệm. Platform engineering tạo năng lực thực thi. Platform control biến yêu cầu thành cơ chế có thể áp dụng và kiểm chứng.

## 4. Phạm vi nền tảng cần kiểm soát

Phạm vi phụ thuộc kiến trúc và mô hình dịch vụ. Tổ chức cần xác định lớp nền tảng, dịch vụ dùng chung, workload và các ranh giới trách nhiệm.

### Tổ chức tài nguyên và tenant

- Cloud organization, management group, account, subscription hoặc project.
- Tenant, folder, resource group và môi trường.
- Khu vực triển khai và vùng dữ liệu.
- Mô hình tách biệt production, non-production và sandbox.
- Cơ chế tạo, chuyển giao và đóng tài khoản.

### Danh tính và quyền

- Danh tính nhân sự, workload và nhà cung cấp.
- Federation, SSO, MFA và conditional access.
- IAM role, group, policy và entitlement.
- Quyền quản trị tổ chức và quyền break-glass.
- Secrets, token, certificate và workload identity.

### Network và kết nối

- Network hub/spoke, VPC/VNet và subnet.
- Firewall, security group, route và network ACL.
- VPN, private endpoint, peering và kết nối hybrid.
- DNS, ingress, egress và API gateway.
- Network segmentation và kiểm soát luồng dữ liệu.

### Compute và workload platform

- Máy ảo, máy chủ, container và Kubernetes.
- Image, registry và runtime.
- Serverless, managed service và nền tảng ứng dụng.
- Orchestration, autoscaling và service mesh.
- Cấu hình hệ điều hành và runtime.

### Dữ liệu và dịch vụ lưu trữ

- Object storage, block storage và file storage.
- Cơ sở dữ liệu, data warehouse và data lake.
- Encryption key, KMS/HSM và secret store.
- Backup, snapshot, replication và archive.
- Data catalog, phân loại và quyền chia sẻ.

### Công cụ vận hành và phát triển

- CI/CD, source control và artifact registry.
- Infrastructure as Code (IaC).
- Observability, SIEM, CSPM và ticketing.
- Configuration management và patch management.
- ITSM, CMDB và hệ thống quản lý chi phí.

### Dịch vụ bên thứ ba

- Cloud provider và managed service provider.
- Nhà cung cấp identity, monitoring, backup hoặc security service.
- Nhà thầu phụ có quyền truy cập hoặc xử lý dữ liệu.
- Dịch vụ tích hợp, API và nền tảng bên ngoài.

## 5. Control plane và data plane

Phân biệt control plane và data plane giúp xác định vị trí cần áp dụng kiểm soát.

- **Control plane:** lớp quản lý và điều khiển tài nguyên, gồm API quản trị, IAM, policy, orchestration, cấu hình và thao tác tạo/sửa/xóa tài nguyên.
- **Data plane:** lớp xử lý lưu lượng và hoạt động thực tế của workload, gồm request ứng dụng, dữ liệu, kết nối mạng, phiên người dùng và tác vụ runtime.

### Rủi ro ở control plane

- Danh tính quản trị bị chiếm.
- Quyền tạo hoặc sửa policy quá rộng.
- Thay đổi cấu hình không được phê duyệt.
- API quản trị không được giám sát.
- Pipeline hoặc automation có thể thay đổi nhiều tài nguyên.

### Rủi ro ở data plane

- Dữ liệu bị truy cập hoặc chia sẻ trái phép.
- Workload bị khai thác.
- Lưu lượng mạng vượt ranh giới.
- Ứng dụng xử lý dữ liệu sai hoặc gián đoạn.
- Log runtime không đủ để điều tra.

### Kiểm soát cả hai lớp

Một policy có thể giới hạn cấu hình ở control plane, nhưng tổ chức vẫn cần xác minh data plane hoạt động đúng. Ví dụ, policy cấm storage public giúp ngăn cấu hình mới, nhưng cần kiểm tra các bucket hiện hữu và luồng chia sẻ dữ liệu thực tế.

## 6. Landing zone và ranh giới quản trị

Landing zone là nền tảng cloud được chuẩn bị trước với cấu trúc tài khoản, danh tính, mạng, logging, bảo mật và các dịch vụ dùng chung. Đây là nơi đặt guardrails để các nhóm triển khai workload theo cách có kiểm soát.

### Thành phần thường có

- Cấu trúc organization và phân cấp tài khoản.
- Identity federation và quyền quản trị.
- Network hub, kết nối riêng và phân vùng.
- Central logging và security monitoring.
- KMS, secrets và dịch vụ mã hóa.
- Policy baseline và cơ chế phát hiện drift.
- Backup, recovery và dịch vụ vận hành.
- Bộ template IaC và pipeline triển khai.
- Quy tắc gắn nhãn, ownership và cost allocation.

### Phân tách môi trường

Production, development, testing và sandbox có thể cần ranh giới khác nhau về danh tính, dữ liệu, network, quyền và giám sát. Không nên mặc định dữ liệu production được sao chép nguyên trạng sang môi trường thử nghiệm. Cần kiểm soát masking, quyền truy cập và xóa dữ liệu thử nghiệm.

### Ranh giới account/project

Tách tài nguyên theo đơn vị, ứng dụng, môi trường hoặc mức độ nhạy cảm có thể giảm phạm vi ảnh hưởng. Tuy nhiên, quá nhiều account hoặc project cũng làm tăng độ phức tạp. Cấu trúc cần cân bằng giữa isolation, khả năng quản trị, chi phí và trách nhiệm.

## 7. Guardrails và policy hierarchy

Guardrail là ràng buộc giúp ngăn hoặc phát hiện hoạt động vượt khỏi giới hạn được phép. Guardrails có thể áp dụng ở cấp tổ chức, folder, account, project, workload hoặc pipeline.

### Các loại guardrail

- **Preventive:** chặn hành động không phù hợp trước khi xảy ra, ví dụ cấm tạo storage công khai.
- **Detective:** phát hiện cấu hình hoặc hành vi sai lệch, ví dụ cảnh báo khi một security group mở rộng quyền truy cập.
- **Corrective:** đưa trạng thái trở lại chuẩn, ví dụ tự động gắn lại policy hoặc tạo ticket khắc phục.
- **Compensating:** giảm rủi ro khi chưa thể triển khai kiểm soát chính, ví dụ tăng giám sát và giới hạn truy cập tạm thời.

### Phân cấp policy

Một mô hình tham khảo:

1. Nguyên tắc và chính sách cấp tổ chức.
2. Tiêu chuẩn nền tảng và baseline bảo mật.
3. Policy kỹ thuật ở organization/account/project.
4. Template và module IaC.
5. Quy trình vận hành và hướng dẫn sử dụng.
6. Kiểm tra, báo cáo và bằng chứng thực thi.

Các lớp phải nhất quán. Một template cho phép cấu hình bị policy cấp tổ chức cấm sẽ tạo trải nghiệm khó hiểu và khuyến khích người dùng tìm cách né kiểm soát.

### Guardrail không nên là danh sách cấm tùy tiện

Guardrail cần gắn với mục tiêu và rủi ro. Khi chặn một hành động, thông báo nên nêu lý do, điều kiện hợp lệ và cách yêu cầu ngoại lệ. Điều này giúp nhóm sử dụng nền tảng hiểu cách đạt mục tiêu trong giới hạn cho phép.

## 8. Policy as Code

Policy as Code là cách biểu diễn và thực thi quy tắc quản trị bằng mã hoặc cấu hình máy có thể kiểm tra tự động. Quy tắc có thể được áp dụng khi tạo tài nguyên, trong pipeline, khi đánh giá trạng thái hiện hữu hoặc khi phát hiện thay đổi.

### Lợi ích

- Áp dụng nhất quán trên nhiều tài khoản và môi trường.
- Kiểm tra sớm trước khi triển khai.
- Có phiên bản, review và lịch sử thay đổi.
- Tạo bằng chứng thực thi có thể lặp lại.
- Giảm phụ thuộc vào kiểm tra thủ công.
- Cho phép phát hiện drift và đo mức tuân thủ.

### Ví dụ quy tắc ở mức khái niệm

~~~text
RULE storage_must_not_be_public:
    WHEN resource.type == "object_storage"
    REQUIRE resource.public_access == false
    EXCEPT approved_exception_with_expiry

RULE production_requires_owner:
    WHEN resource.environment == "production"
    REQUIRE resource.owner IS NOT EMPTY

RULE privileged_identity_requires_mfa:
    WHEN identity.privilege_level == "admin"
    REQUIRE identity.mfa == true
~~~

Đây là mã giả minh họa, không phải cú pháp của một cloud provider cụ thể.

### Quản lý vòng đời policy

- Xác định mục tiêu và rủi ro mà policy xử lý.
- Chọn phạm vi và điều kiện áp dụng.
- Viết quy tắc và ví dụ hợp lệ/không hợp lệ.
- Review kỹ thuật, an toàn thông tin và tác động vận hành.
- Kiểm thử bằng dữ liệu đại diện.
- Triển khai ở chế độ audit hoặc cảnh báo nếu phù hợp.
- Áp dụng enforcement theo kế hoạch.
- Theo dõi false positive, false negative và ngoại lệ.
- Quản lý phiên bản, thay đổi và rollback.

### Kiểm thử policy

Policy cần có kiểm thử cho trường hợp được phép, bị cấm, ngoại lệ hết hạn, thiếu thuộc tính và thay đổi không mong đợi. Quy tắc quá rộng có thể chặn hoạt động hợp lệ; quy tắc quá hẹp có thể bỏ sót rủi ro.

## 9. IAM và quyền quản trị nền tảng

Quyền quản trị nền tảng có thể tạo, sửa hoặc xóa nhiều tài nguyên, thay đổi policy, truy cập dữ liệu và vô hiệu hóa giám sát. Vì vậy, cần kiểm soát mạnh hơn quyền sử dụng thông thường.

### Nguyên tắc

- Liên kết danh tính với nguồn định danh được quản lý.
- Bắt buộc MFA cho quyền nhạy cảm theo baseline.
- Dùng role-based access và quyền tối thiểu.
- Phân tách quyền quản trị, phát triển và kiểm toán.
- Hạn chế quyền lâu dài; ưu tiên JIT/PAM khi phù hợp.
- Không dùng tài khoản dùng chung cho hoạt động quản trị.
- Quản lý break-glass có bảo vệ và hậu kiểm.
- Ghi log mọi hoạt động quản trị trọng yếu.
- Rà soát quyền theo chu kỳ và khi thay đổi nhân sự.

### Phân cấp quyền

Có thể phân biệt:

- Organization/platform administrator.
- Security administrator.
- Network administrator.
- Identity administrator.
- Workload/application administrator.
- Data administrator.
- Billing/cost administrator.
- Read-only auditor.

Tên role tùy nền tảng. Cần xem quyền thực tế mà role cho phép, không chỉ dựa vào tên.

### Workload identity

Pipeline và ứng dụng cần danh tính riêng. Ưu tiên federation hoặc credential ngắn hạn thay cho khóa dài hạn. Quyền phải giới hạn theo repository, environment, resource và hành động cần thực hiện. Cần thu hồi hoặc xoay vòng credential khi workload, pipeline hoặc nhà cung cấp thay đổi.

### Kiểm tra quyền hiệu lực

Quyền có thể đến từ nhiều nguồn: role trực tiếp, group, inherited policy, organization-level grant hoặc service account. Rà soát cần xem xét quyền hiệu lực và đường kế thừa, không chỉ danh sách gán trực tiếp.

## 10. Network control và segmentation

Network control xác định thành phần nào có thể giao tiếp, qua giao thức nào và trong điều kiện nào. Mục tiêu là giảm bề mặt tấn công, giới hạn di chuyển ngang và bảo vệ luồng dữ liệu.

### Thành phần kiểm soát

- VPC/VNet và subnet.
- Route table và network ACL.
- Security group hoặc firewall rule.
- Ingress và egress control.
- Private endpoint và service endpoint.
- VPN, peering và kết nối hybrid.
- DNS và API gateway.
- Web application firewall khi phù hợp.
- Network flow logs và giám sát.

### Nguyên tắc

- Chỉ mở luồng cần thiết.
- Giới hạn nguồn, đích, cổng và giao thức.
- Phân vùng theo môi trường và mức nhạy cảm.
- Hạn chế truy cập quản trị từ Internet.
- Kiểm soát egress để giảm rò rỉ và kết nối không mong muốn.
- Rà soát rule tạm thời và tự động hết hạn nếu có thể.
- Ghi nhận owner, mục đích và ngày rà soát cho rule quan trọng.

### Kiểm soát luồng

Một yêu cầu kết nối cần nêu ứng dụng nguồn, đích, giao thức, cổng, mục đích, owner và thời hạn. Không nên mở toàn bộ dải mạng hoặc mọi cổng chỉ để xử lý một vấn đề kết nối.

### Network segmentation

Phân vùng có thể tách workload production, môi trường phát triển, dữ liệu nhạy cảm, hệ thống quản trị và dịch vụ công khai. Cần kiểm tra cả luồng east-west giữa workload và north-south giữa workload với bên ngoài.

## 11. Workload, compute và container control

Platform control cần xác định điều kiện tối thiểu cho workload trước khi chạy và trong thời gian vận hành.

### Máy ảo và máy chủ

- Dùng image đã được phê duyệt và cập nhật.
- Tắt dịch vụ không cần thiết.
- Áp dụng cấu hình hệ điều hành chuẩn.
- Giới hạn quyền quản trị và truy cập từ xa.
- Cài agent bảo vệ và gửi log theo baseline.
- Quản lý patch và lỗ hổng theo mức độ.
- Theo dõi thay đổi cấu hình.

### Container và Kubernetes

- Chỉ sử dụng image từ registry được quản lý.
- Quét image và thành phần phụ thuộc.
- Tránh chạy container với quyền root hoặc privileged khi không cần.
- Giới hạn capability, volume mount và host access.
- Áp dụng network policy và namespace isolation.
- Dùng RBAC và service account riêng.
- Quản lý secret bằng secret store phù hợp.
- Kiểm soát admission policy và cấu hình cluster.
- Gửi audit log và runtime telemetry.
- Cập nhật node, control plane và add-on theo lịch.

### Serverless và managed services

Managed service giảm một phần trách nhiệm vận hành hạ tầng nhưng không loại bỏ trách nhiệm cấu hình, IAM, dữ liệu, network, log và giám sát của khách hàng. Cần xác định rõ ranh giới trách nhiệm theo mô hình dịch vụ.

### Runtime protection

Giám sát workload khi chạy có thể phát hiện hành vi bất thường, truy cập trái phép, thay đổi file hoặc kết nối đáng ngờ. Runtime control cần được tích hợp với quy trình cảnh báo và ứng phó; không nên chỉ triển khai agent mà không xác định ai nhận và xử lý sự kiện.

## 12. Data control và bảo vệ thông tin

Nền tảng thường lưu trữ và xử lý nhiều loại dữ liệu. Kiểm soát cần dựa trên phân loại, mục đích sử dụng, nghĩa vụ và mức tác động.

### Data classification

Phân loại dữ liệu giúp xác định:

- Ai được truy cập.
- Có được chia sẻ ra ngoài hay không.
- Mức mã hóa cần thiết.
- Nơi được phép lưu trữ hoặc xử lý.
- Thời hạn lưu giữ và cách hủy.
- Cách giám sát và phản ứng khi xảy ra sự cố.

### Kiểm soát lưu trữ

- Chặn cấu hình public ngoài phạm vi được duyệt.
- Dùng mã hóa khi lưu và truyền theo baseline.
- Giới hạn quyền đọc, ghi, xóa và chia sẻ.
- Quản lý versioning, backup và retention.
- Ghi log truy cập và thay đổi quyền.
- Kiểm tra vị trí và luồng dữ liệu.
- Phát hiện tài nguyên lưu trữ không có owner.

### Key management

Khóa mã hóa cần có owner, mục đích, quyền sử dụng, vòng đời, cơ chế xoay vòng, backup và xử lý khi nghi ngờ bị lộ. Quyền quản lý khóa nên được phân tách phù hợp với quyền truy cập dữ liệu.

### Data egress

Kiểm soát dữ liệu đi ra cần xem xét API, kết nối mạng, export, snapshot, replication và chia sẻ với bên thứ ba. Một policy chặn public access chưa đủ nếu người dùng vẫn có thể tạo bản sao dữ liệu và chia sẻ qua kênh khác.

## 13. Logging, monitoring và observability

Khả năng quan sát giúp xác định nền tảng đang hoạt động thế nào và phát hiện sai lệch. Logging, metrics và tracing có mục tiêu khác nhau nhưng cần được liên kết.

- **Logs:** ghi sự kiện và hành động đã xảy ra.
- **Metrics:** đo trạng thái hoặc xu hướng theo thời gian.
- **Traces:** theo dõi luồng xử lý qua nhiều thành phần.
- **Security events:** sự kiện có ý nghĩa đối với phát hiện và ứng phó bảo mật.

### Nguồn log nền tảng

- Hoạt động IAM và quản trị.
- Thay đổi policy và cấu hình.
- Network flow và firewall.
- Truy cập dữ liệu và storage.
- Control plane API.
- Kubernetes audit và runtime.
- CI/CD và source control.
- KMS, secrets và certificate.
- Backup, restore và thay đổi lịch.
- Hệ thống bảo mật và cảnh báo.

### Yêu cầu kiểm soát log

- Xác định nguồn log trọng yếu và owner.
- Bảo đảm thu thập liên tục và cảnh báo khi mất nguồn.
- Đồng bộ thời gian.
- Giới hạn quyền truy cập và sửa/xóa.
- Bảo vệ log khỏi thay đổi trái phép.
- Xác định retention theo nhu cầu và nghĩa vụ.
- Gửi log về nơi tập trung phù hợp.
- Kiểm tra khả năng truy vấn và phục vụ điều tra.

### Monitoring không chỉ là thu thập

Mỗi cảnh báo cần có mức độ, người nhận, thời hạn phản hồi, hướng dẫn xử lý và cơ chế chuyển cấp. Cần kiểm tra định kỳ rằng cảnh báo hoạt động, không bị tắt và không tạo quá nhiều false positive.

## 14. Configuration baseline và drift management

Baseline là cấu hình hoặc trạng thái chuẩn đã được phê duyệt cho một loại tài nguyên hoặc môi trường. Configuration drift là sự khác biệt giữa trạng thái thực tế và baseline mong muốn.

### Ví dụ baseline

- Tài khoản production bật logging.
- Storage không cho truy cập công khai.
- Tài khoản quản trị yêu cầu MFA.
- Máy chủ dùng image được phê duyệt.
- Cluster giới hạn quyền chạy privileged workload.
- Backup được cấu hình theo yêu cầu dịch vụ.
- Tài nguyên có owner và environment tag.

### Nguồn drift

- Thay đổi thủ công ngoài quy trình.
- Pipeline dùng phiên bản template cũ.
- Tự động hóa chạy lỗi hoặc không đồng bộ.
- Nhà cung cấp thay đổi mặc định dịch vụ.
- Ngoại lệ tạm thời không được thu hồi.
- Tài nguyên cũ không được đưa vào baseline mới.

### Phát hiện drift

- So sánh trạng thái thực tế với IaC hoặc cấu hình chuẩn.
- Dùng CSPM/configuration scanner.
- Theo dõi audit log và sự kiện thay đổi.
- Kiểm tra định kỳ theo loại tài nguyên.
- Phát hiện tài nguyên không có trong inventory.

### Xử lý drift

1. Xác minh phát hiện và phạm vi.
2. Xác định nguyên nhân và thời điểm.
3. Đánh giá tác động và mức rủi ro.
4. Khôi phục baseline hoặc lập ngoại lệ hợp lệ.
5. Kiểm tra các tài nguyên tương tự.
6. Lưu bằng chứng và cập nhật hồ sơ.
7. Điều chỉnh quy trình để ngăn tái diễn.

Không nên tự động sửa mọi drift mà không xem xét tác động. Một cấu hình khác baseline có thể là thay đổi hợp lệ đã được phê duyệt nhưng chưa cập nhật nguồn chuẩn. Ngược lại, việc tự động sửa sai có thể gây gián đoạn workload.

## 15. Infrastructure as Code và kiểm soát thay đổi

Infrastructure as Code (IaC) biểu diễn tài nguyên và cấu hình nền tảng bằng mã. IaC giúp tái tạo môi trường, review thay đổi và giảm thao tác thủ công.

### Kiểm soát IaC

- Lưu mã trong repository được quản lý.
- Review và phê duyệt thay đổi.
- Quét secret và cấu hình không an toàn.
- Kiểm tra policy trước khi apply.
- Giới hạn quyền pipeline.
- Tách môi trường và state.
- Bảo vệ state file và thông tin nhạy cảm.
- Ghi log triển khai và kết quả.
- Kiểm tra drift giữa code và môi trường.
- Quản lý phiên bản module và dependency.

### Pipeline triển khai nền tảng

Một pipeline có thể gồm:

1. Commit và pull request.
2. Lint và kiểm tra cú pháp.
3. Kiểm tra bảo mật và secrets.
4. Policy validation.
5. Review và phê duyệt.
6. Plan/diff để xem thay đổi dự kiến.
7. Apply theo môi trường.
8. Kiểm tra trạng thái sau triển khai.
9. Gửi log và cập nhật inventory.

### Ngăn thay đổi ngoài pipeline

Nếu người dùng vẫn có quyền sửa tài nguyên trực tiếp, trạng thái thực tế có thể lệch khỏi IaC. Cần hạn chế quyền thủ công, ghi nhận break-glass và có cơ chế reconcile. Không nên xóa quyền khẩn cấp hoàn toàn nếu tổ chức cần duy trì khả năng ứng phó; thay vào đó phải bảo vệ và hậu kiểm.

## 16. CI/CD và software supply chain

Pipeline là một phần của nền tảng và có thể tạo hoặc thay đổi tài nguyên production. Vì vậy, pipeline cần được xem như một danh tính và hệ thống có rủi ro riêng.

### Kiểm soát pipeline

- Phân tách quyền người viết mã, người review và người triển khai.
- Bảo vệ nhánh và quy tắc phê duyệt.
- Dùng workload identity hoặc credential ngắn hạn.
- Giới hạn quyền theo repository và environment.
- Quét dependency, artifact và image.
- Ký hoặc xác minh artifact khi phù hợp.
- Bảo vệ runner và môi trường build.
- Hạn chế script và plugin không được tin cậy.
- Ghi log hoạt động và deployment.
- Kiểm soát secrets và quyền truy cập registry.

### Artifact provenance

Với workload quan trọng, tổ chức nên biết artifact đến từ repository nào, commit nào, pipeline nào, người phê duyệt nào và các bước kiểm tra nào đã chạy. Điều này hỗ trợ truy vết khi phát hiện thành phần bị xâm phạm.

### Quyền pipeline

Pipeline không nên dùng quyền quản trị toàn tổ chức nếu chỉ cần triển khai một ứng dụng. Cần giới hạn scope, thời gian và môi trường, đồng thời tách danh tính build khỏi danh tính deploy nếu phù hợp.

## 17. Secrets, keys và certificate governance

Secrets là thông tin xác thực hoặc bí mật kỹ thuật cho phép truy cập hệ thống, dữ liệu và dịch vụ. Rò rỉ secret có thể làm mất hiệu lực nhiều lớp kiểm soát.

### Loại secrets

- API key và access token.
- Mật khẩu tài khoản dịch vụ.
- Private key và certificate.
- Database credential.
- KMS key và key encryption key.
- Secret dùng trong pipeline và automation.

### Kiểm soát

- Dùng secret manager hoặc vault phù hợp.
- Không lưu secret trong source code, image hoặc log.
- Giới hạn quyền đọc và sử dụng.
- Ưu tiên credential ngắn hạn hoặc federation.
- Xoay vòng và thu hồi theo vòng đời.
- Theo dõi truy cập và cảnh báo bất thường.
- Có quy trình ứng phó khi secret bị lộ.
- Tách quyền quản trị secret khỏi quyền sử dụng secret khi phù hợp.

### Certificate lifecycle

Theo dõi cấp phát, owner, mục đích, thời hạn, gia hạn và thu hồi chứng thư. Chứng thư hết hạn có thể gây gián đoạn; chứng thư bị lộ hoặc cấp sai có thể tạo rủi ro xác thực.

### Kiểm tra tự động

Pipeline có thể quét secret trước khi merge; nền tảng có thể cảnh báo credential lâu không xoay vòng hoặc quyền truy cập bất thường. Cảnh báo phải tạo quy trình xử lý, không chỉ ghi nhận.

## 18. Backup, recovery và resilience controls

Platform control cần bảo đảm khả năng phục hồi của nền tảng và workload. Backup không tự động chứng minh có thể khôi phục.

### Nội dung kiểm soát

- Xác định dịch vụ, dữ liệu và cấu hình cần backup.
- Đặt RPO/RTO phù hợp với mức trọng yếu.
- Phân tách quyền quản trị backup với hệ thống nguồn khi cần.
- Bảo vệ backup khỏi sửa đổi hoặc xóa trái phép.
- Mã hóa và kiểm soát truy cập bản sao.
- Theo dõi lỗi backup và dung lượng.
- Kiểm thử restore và tính nhất quán dữ liệu.
- Kiểm tra failover và phụ thuộc hạ tầng.
- Lưu kết quả kiểm thử và hành động khắc phục.

### Resilience của control plane

Nếu hệ thống định danh, quản trị, DNS hoặc logging ngừng hoạt động, khả năng vận hành và ứng phó có thể bị ảnh hưởng. Cần đánh giá các dịch vụ nền tảng dùng chung, vùng lỗi, quyền khẩn cấp và phương án khôi phục.

### Kiểm thử khôi phục

Kết quả cần xác minh dữ liệu, cấu hình, quyền, kết nối và ứng dụng hoạt động đúng. Chỉ có báo cáo “backup job thành công” chưa đủ chứng minh dịch vụ có thể phục hồi theo RTO/RPO.

## 19. Kiểm soát bảo mật ở nhiều lớp

Platform control hiệu quả cần kết hợp kiểm soát ở nhiều lớp thay vì phụ thuộc vào một công cụ hoặc một policy.

| Lớp | Mục tiêu | Ví dụ kiểm soát |
|---|---|---|
| Organization/account | Thiết lập ranh giới và guardrails | Policy cấp tổ chức, account vending, hạn chế vùng |
| Identity | Giới hạn danh tính và quyền | Federation, MFA, RBAC, JIT, PAM |
| Network | Kiểm soát luồng | Segmentation, firewall, private endpoint, egress |
| Compute/workload | Giảm rủi ro runtime | Image baseline, patch, container policy, EDR |
| Data | Bảo vệ thông tin | Classification, encryption, access, retention |
| Application/API | Bảo vệ chức năng và giao tiếp | API authentication, rate limit, validation, WAF |
| Pipeline/supply chain | Bảo vệ đường triển khai | Code review, artifact scan, provenance, workload identity |
| Logging/monitoring | Phát hiện và điều tra | Audit log, SIEM, alerting, immutable evidence |
| Recovery | Duy trì khả năng phục hồi | Backup, restore test, failover, runbook |

Các lớp cần liên kết với nhau. Ví dụ, network segmentation có thể giảm phạm vi truy cập nhưng không thay thế IAM; mã hóa không thay thế quản lý quyền; logging không thay thế xử lý cảnh báo.

## 20. Preventive, detective, corrective và compensating controls

Một thiết kế control cần cân nhắc cả ngăn chặn, phát hiện và xử lý.

### Preventive controls

Ngăn hành động không phù hợp trước khi tạo tác động:

- Policy chặn storage public.
- Chỉ cho phép vùng triển khai được duyệt.
- Bắt buộc MFA cho quyền quản trị.
- Giới hạn quyền pipeline.
- Chặn image không đạt tiêu chí.
- Bắt buộc tag owner và environment.

### Detective controls

Phát hiện trạng thái hoặc hành vi không phù hợp:

- CSPM phát hiện cấu hình sai.
- Alert khi có thay đổi policy.
- Phát hiện tài khoản đặc quyền bất thường.
- Theo dõi nguồn log ngừng gửi.
- Phát hiện tài nguyên không có owner.
- Phát hiện chi phí tăng bất thường.

### Corrective controls

Đưa trạng thái về mức chấp nhận được:

- Tạo ticket và giao owner.
- Thu hồi quyền hoặc credential.
- Khôi phục cấu hình chuẩn.
- Cô lập workload.
- Vá lỗ hổng và xác minh lại.
- Thực hiện rollback hoặc phục hồi.

### Compensating controls

Giảm rủi ro khi chưa thể áp dụng kiểm soát chính:

- Giới hạn network và thời gian.
- Tăng giám sát và rà soát thủ công.
- Dùng quyền chỉ đọc thay cho quyền quản trị.
- Tách dữ liệu hoặc workload.
- Áp dụng phê duyệt kép.

Biện pháp bù trừ phải có owner, thời hạn và bằng chứng. Không nên để kiểm soát bù trừ trở thành trạng thái vĩnh viễn mà không được đánh giá lại.

## 21. Exception management và risk acceptance

Một số workload có thể cần cấu hình khác baseline do yêu cầu kỹ thuật, tương thích hoặc giới hạn dịch vụ. Ngoại lệ cần được quản lý rõ ràng.

### Hồ sơ ngoại lệ

- Policy hoặc baseline bị sai khác.
- Tài nguyên, môi trường và phạm vi ảnh hưởng.
- Lý do nghiệp vụ/kỹ thuật.
- Rủi ro và tác động.
- Phương án thay thế đã xem xét.
- Biện pháp bù trừ.
- Owner và người chịu trách nhiệm rủi ro.
- Người phê duyệt theo thẩm quyền.
- Ngày bắt đầu, ngày hết hạn và lịch rà soát.
- Điều kiện chấm dứt ngoại lệ.

### Không phải mọi yêu cầu ngoại lệ đều có thể chấp nhận

Ngoại lệ nội bộ không thể miễn trừ nghĩa vụ pháp lý hoặc hợp đồng. Nếu một cấu hình bị cấm bởi nghĩa vụ bắt buộc, cần tham vấn chức năng pháp chế/tuân thủ và xác định phương án đáp ứng. Không dùng risk acceptance để hợp thức hóa vi phạm.

### Theo dõi ngoại lệ

Nền tảng nên phát hiện ngoại lệ sắp hết hạn, quá hạn hoặc không còn owner. Khi hết hạn, hệ thống có thể chặn triển khai, tạo cảnh báo hoặc yêu cầu phê duyệt lại. Cần tránh tự động xóa cấu hình ngoại lệ khi điều đó có thể gây gián đoạn; hành động phải dựa trên đánh giá và kế hoạch.

## 22. Configuration drift và remediation workflow

Phát hiện drift cần được chuyển thành hành động có thể quản lý.

### Workflow đề xuất

1. Nhận finding từ policy engine, CSPM, log hoặc kiểm tra định kỳ.
2. Xác định tài nguyên, owner, môi trường và mức trọng yếu.
3. Xác minh phát hiện và loại trừ false positive.
4. Đánh giá khả năng khai thác và tác động.
5. Chọn hành động: sửa cấu hình, cô lập, chấp nhận ngoại lệ hoặc điều tra.
6. Giao người thực hiện và thời hạn theo mức rủi ro.
7. Kiểm tra thay đổi có được phê duyệt không.
8. Xác minh trạng thái sau remediation.
9. Lưu bằng chứng và đóng finding.
10. Phân tích nguyên nhân để ngăn tái diễn.

### Ưu tiên remediation

Có thể ưu tiên theo:

- Mức độ nghiêm trọng của cấu hình sai.
- Khả năng khai thác và mức phơi lộ.
- Độ nhạy cảm của dữ liệu.
- Mức trọng yếu của workload.
- Khả năng truy cập từ Internet.
- Quyền đặc quyền liên quan.
- Thời gian tồn tại và mức độ lan rộng.
- Nghĩa vụ hoặc thời hạn xử lý.

Không nên chỉ dựa vào điểm scanner. Một finding điểm trung bình trên hệ thống rất trọng yếu có thể cần xử lý sớm hơn finding điểm cao ở tài nguyên cô lập, tùy bối cảnh.

## 23. Quản trị thay đổi nền tảng

Thay đổi platform policy, network hub, IAM, logging, KMS, cluster hoặc IaC module dùng chung có thể tác động đến nhiều workload.

### Trước thay đổi

- Xác định phạm vi và các dịch vụ phụ thuộc.
- Đánh giá rủi ro và tác động.
- Kiểm thử policy và template.
- Xác định kế hoạch rollout và rollback.
- Thông báo owner bị ảnh hưởng.
- Xác định điều kiện dừng và giám sát.
- Có phê duyệt theo mức trọng yếu.

### Trong triển khai

- Dùng pipeline và quyền giới hạn.
- Triển khai theo giai đoạn hoặc canary khi phù hợp.
- Theo dõi lỗi, cảnh báo và tác động.
- Ghi nhận trạng thái và quyết định.
- Dừng mở rộng nếu vượt ngưỡng.

### Sau triển khai

- Xác minh dịch vụ và workload.
- Kiểm tra policy enforcement và logging.
- Đánh giá drift và finding mới.
- Cập nhật baseline, tài liệu và inventory.
- Thực hiện post-implementation review.

### Thay đổi khẩn cấp

Emergency change có thể cần thiết để chặn sự cố hoặc lỗ hổng đang bị khai thác. Vẫn cần người có thẩm quyền, phạm vi tối thiểu, log, giám sát và hậu kiểm. Không nên để quyền quản trị khẩn cấp trở thành kênh triển khai thường xuyên.

## 24. Platform control trong môi trường nhiều cloud

Tổ chức có thể sử dụng nhiều cloud provider, nền tảng SaaS, hệ thống tại chỗ và Kubernetes. Kiểm soát cần thống nhất mục tiêu nhưng hiểu khác biệt kỹ thuật giữa các nền tảng.

### Nguyên tắc chung

- Duy trì inventory tập trung.
- Chuẩn hóa phân loại dữ liệu và mức trọng yếu.
- Dùng federation và quy tắc quyền nhất quán.
- Xác định baseline tương đương theo từng nền tảng.
- Chuẩn hóa log, owner, tag và quy trình remediation.
- Quản lý secret và credential theo cùng nguyên tắc.
- Theo dõi phụ thuộc và rủi ro tập trung.
- Định nghĩa bằng chứng tối thiểu có thể so sánh.

### Không ép mọi nền tảng dùng cùng cấu hình

Hai nền tảng có thể cung cấp chức năng tương tự nhưng cách thực thi khác nhau. Governance nên chuẩn hóa mục tiêu kiểm soát và tiêu chí chấp nhận; platform team ánh xạ thành policy và cấu hình phù hợp từng provider.

### Shared responsibility

Trách nhiệm của provider thay đổi theo IaaS, PaaS, SaaS và managed service. Tổ chức cần ghi rõ ai quản lý hạ tầng, hệ điều hành, runtime, dữ liệu, danh tính, network, backup và log. Không nên giả định nhà cung cấp chịu trách nhiệm cho toàn bộ stack.

## 25. Quản trị chi phí và tài nguyên

Chi phí là một phần của governance vì tài nguyên không được quản lý có thể gây lãng phí, làm tăng bề mặt tấn công và che khuất ownership.

### Kiểm soát cơ bản

- Bắt buộc tag owner, application, environment và cost center.
- Theo dõi ngân sách và cảnh báo vượt ngưỡng.
- Phát hiện tài nguyên không sử dụng hoặc không có owner.
- Quản lý quota và giới hạn tạo tài nguyên.
- Kiểm soát tài nguyên công khai hoặc có chi phí bất thường.
- Có quy trình thu hồi tài nguyên sau khi kết thúc dự án.
- Phân biệt chi phí production và non-production.

### FinOps và security governance

Tối ưu chi phí không nên làm suy yếu kiểm soát bảo mật. Ví dụ, tắt logging hoặc giảm retention để giảm chi phí có thể tạo rủi ro điều tra và tuân thủ. Thay đổi chi phí có tác động đến kiểm soát cần được đánh giá và phê duyệt.

### Tài nguyên mồ côi

Tài nguyên không có owner hoặc không còn workload sử dụng có thể giữ dữ liệu, secret, IP hoặc quyền truy cập. Cần xác minh phụ thuộc và retention trước khi xóa; không tự động xóa chỉ dựa trên thời gian không hoạt động.

## 26. Bằng chứng và auditability của platform control

Kiểm soát nền tảng cần tạo bằng chứng cho thấy policy đã được xác định, thực thi và giám sát.

### Các loại bằng chứng

- Policy và baseline đã phê duyệt.
- Cấu hình organization/account/project.
- Kết quả policy evaluation và enforcement.
- IaC repository, pull request và pipeline log.
- IAM role assignment và access review.
- Audit log, network log và security events.
- CSPM findings và remediation ticket.
- Báo cáo backup/restore và kiểm thử DR.
- Hồ sơ ngoại lệ và risk acceptance.
- Biên bản CAB và post-implementation review.
- Dashboard, KPI/KRI và báo cáo quản trị.

### Yêu cầu đối với bằng chứng

- Liên kết được với control objective và phạm vi.
- Có nguồn, thời điểm và owner.
- Bao phủ kỳ hoặc thời điểm liên quan.
- Có khả năng truy xuất và tái thực hiện.
- Được bảo vệ khỏi sửa đổi trái phép.
- Có retention phù hợp.
- Thể hiện cả ngoại lệ và kết quả khắc phục.

### Evidence không chỉ là ảnh chụp cấu hình

Ảnh chụp có thể minh họa trạng thái tại một thời điểm nhưng thường không chứng minh lịch sử, phạm vi hoặc hiệu quả vận hành. Cần kết hợp cấu hình, log, kết quả policy engine, ticket, phê duyệt và bằng chứng xác minh.

## 27. Quy trình triển khai platform control

Một chương trình có thể triển khai theo mười hai bước.

### Bước 1: Xác định phạm vi

Lập danh mục cloud, account, project, platform service, workload, môi trường và nhà cung cấp.

### Bước 2: Phân loại tài sản và rủi ro

Xác định dữ liệu, mức trọng yếu, quyền truy cập, phụ thuộc và nghĩa vụ.

### Bước 3: Xác định mục tiêu kiểm soát

Chuyển yêu cầu quản trị và rủi ro thành mục tiêu cụ thể, có thể kiểm tra.

### Bước 4: Thiết kế baseline và guardrails

Xác định policy, cấu hình chuẩn, ngoại lệ được phép và mức enforcement.

### Bước 5: Phân công owner và thẩm quyền

Chỉ định platform owner, control owner, workload owner, risk owner và người phê duyệt.

### Bước 6: Triển khai cơ chế thực thi

Dùng policy as code, IaC, IAM, network control, logging và công cụ posture management.

### Bước 7: Kiểm thử

Kiểm tra trường hợp hợp lệ, vi phạm, ngoại lệ, false positive và tác động đến workload.

### Bước 8: Rollout theo giai đoạn

Áp dụng trên phạm vi thử nghiệm hoặc audit mode khi phù hợp, sau đó mở rộng theo kế hoạch.

### Bước 9: Giám sát và phát hiện drift

Thu thập trạng thái, cảnh báo, finding và chỉ số; xác định người xử lý.

### Bước 10: Remediation và exception

Khắc phục sai lệch, đánh giá ngoại lệ, xác minh hiệu quả và chuyển cấp.

### Bước 11: Báo cáo và đánh giá

Tổng hợp mức bao phủ, rủi ro, ngoại lệ, finding và xu hướng cho lãnh đạo.

### Bước 12: Cải tiến

Cập nhật baseline, policy, template và quy trình theo thay đổi, sự cố và bài học.

### Luồng vận hành

~~~text
Inventory và phân loại
          |
          v
Đánh giá rủi ro và xác định mục tiêu
          |
          v
Baseline / Guardrails / Policy as Code
          |
          v
Kiểm thử và phê duyệt
          |
          v
Triển khai theo giai đoạn
          |
          v
Enforcement và monitoring
          |
          v
Finding / Drift / Exception
          |
          v
Remediation và xác minh
          |
          v
Báo cáo, evidence và cải tiến
~~~

## 28. Vai trò và trách nhiệm

Platform control liên quan đến nhiều nhóm. Cần phân biệt người sở hữu nền tảng, người sở hữu workload, người sở hữu rủi ro và người vận hành kiểm soát.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Hội đồng/cấp quản trị | Phê duyệt nguyên tắc, khẩu vị và vấn đề vượt thẩm quyền |
| Platform owner | Chịu trách nhiệm nền tảng, kiến trúc, năng lực và vận hành |
| Platform engineering | Xây dựng landing zone, template, automation và dịch vụ dùng chung |
| Cloud/Infrastructure operations | Vận hành tài nguyên, cấu hình, network và khả năng phục hồi |
| CISO/Cloud security | Xác định baseline, guardrails và yêu cầu bảo mật |
| IAM owner | Quản lý danh tính, role, quyền và access review |
| Network owner | Quản lý phân vùng, luồng và kết nối |
| Data owner | Phân loại dữ liệu và phê duyệt quyền sử dụng |
| Workload/application owner | Chịu trách nhiệm ứng dụng, dữ liệu và cấu hình workload |
| Risk/compliance | Theo dõi rủi ro, nghĩa vụ, ngoại lệ và báo cáo |
| FinOps | Theo dõi chi phí, ngân sách và tối ưu tài nguyên |
| Internal audit | Đánh giá độc lập thiết kế và hiệu quả kiểm soát |

### RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Platform owner | Platform engineering | CISO/Cloud security | Workload owner | Risk/compliance |
|---|---|---|---|---|---|
| Xác định baseline | A | R | R/C | C | C |
| Xây guardrail/policy | A | R | R | C | C |
| Triển khai landing zone | A | R | C | I | I |
| Triển khai workload | C | C | C | A/R | I |
| Giám sát drift | A | R | R | C | C |
| Khắc phục finding nền tảng | A | R | C | C | I |
| Khắc phục finding workload | C | C | C | A/R | I |
| Phê duyệt ngoại lệ | C | I | R/C | R | A theo thẩm quyền |
| Báo cáo rủi ro trọng yếu | R | C | R | C | A/C theo quy chế |

RACI cần điều chỉnh theo cơ cấu thực tế. Không để platform team tự chấp nhận mọi rủi ro của workload; workload owner vẫn chịu trách nhiệm về mục đích và dữ liệu của ứng dụng.

## 29. Chỉ số và KPI/KRI

Chỉ số cần phản ánh cả mức bao phủ kiểm soát, chất lượng vận hành và rủi ro.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ tài khoản nằm trong inventory | Mức đầy đủ của phạm vi | Phát hiện account/project chưa được quản lý |
| Tỷ lệ tài nguyên có owner | Trách nhiệm giải trình | Xử lý tài nguyên mồ côi |
| Tỷ lệ tài nguyên đáp ứng baseline | Mức tuân thủ cấu hình | Phân tích theo môi trường và mức trọng yếu |
| Số drift nghiêm trọng chưa xử lý | Rủi ro cấu hình hiện hữu | Chuyển cấp theo thời hạn |
| Thời gian khắc phục finding | Hiệu quả remediation | So sánh theo mức độ và owner |
| Tỷ lệ quyền đặc quyền được rà soát | Chất lượng IAM governance | Phát hiện quyền tồn đọng |
| Tỷ lệ nguồn log trọng yếu hoạt động | Khả năng quan sát | Cảnh báo khoảng trống giám sát |
| Tỷ lệ workload có backup đã kiểm thử | Khả năng phục hồi | Đối chiếu với RTO/RPO |
| Số ngoại lệ quá hạn | Rủi ro kéo dài | Yêu cầu xử lý hoặc phê duyệt lại |
| Tỷ lệ pipeline dùng identity ngắn hạn | Mức giảm credential lâu dài | Theo dõi adoption |
| Số thay đổi nền tảng gây sự cố | Tác động thay đổi | Phân tích nguyên nhân và kiểm soát |
| Chi phí tài nguyên không có owner | Lãng phí và thiếu quản trị | Xác minh trước khi thu hồi |

### Leading và lagging indicators

Leading indicators có thể gồm tỷ lệ tài nguyên mới được tạo từ template chuẩn, số ngoại lệ sắp hết hạn hoặc tỷ lệ policy được kiểm thử. Lagging indicators gồm số sự cố do cấu hình sai, số tài nguyên public ngoài ý muốn và số lần mất log.

Không nên dùng một điểm posture tổng thể để tuyên bố nền tảng an toàn. Cần xem mức nghiêm trọng, phạm vi, thời gian tồn tại và mức độ quan trọng của từng finding.

## 30. Ví dụ thực tế: xây landing zone cho nền tảng cloud

### Bối cảnh

Một tổ chức mở rộng cloud để triển khai nhiều ứng dụng nội bộ và dịch vụ khách hàng. Các nhóm cần tự tạo tài nguyên nhưng nền tảng phải duy trì yêu cầu chung về IAM, network, logging, dữ liệu và chi phí.

### Thiết kế control

Platform team xây cấu trúc organization và account theo môi trường, thiết lập identity federation, MFA cho quyền quản trị, network hub, central logging, KMS và policy baseline.

Các template IaC tạo tài nguyên với tag owner, application, environment và cost center. Policy engine kiểm tra vùng triển khai, cấu hình storage, network exposure và logging.

### Triển khai

Nhóm thử nghiệm một account non-production. Policy ban đầu chạy ở audit mode để xác định false positive và tác động. Sau khi hiệu chỉnh, các policy trọng yếu chuyển sang enforcement. Pipeline kiểm tra IaC trước khi apply.

### Phát hiện

Một workload cần mở kết nối ra ngoài để tích hợp đối tác nhưng baseline mặc định chặn egress. Owner gửi yêu cầu nêu đích, giao thức, mục đích, thời hạn và biện pháp giám sát. Network owner và security review đánh giá rủi ro, phê duyệt phạm vi tối thiểu và đặt ngày rà soát.

### Giám sát

Dashboard theo dõi tài nguyên không owner, storage public, quyền quản trị, nguồn log, finding và ngoại lệ quá hạn. Finding được giao owner và theo dõi đến khi xác minh.

### Kết quả

Các nhóm có thể tự phục vụ trong giới hạn chuẩn; platform team duy trì guardrails và visibility; lãnh đạo có bằng chứng về phạm vi, ngoại lệ và rủi ro còn lại.

## 31. Ví dụ thực tế: kiểm soát Kubernetes platform

### Bối cảnh

Một tổ chức vận hành Kubernetes dùng chung cho nhiều nhóm sản phẩm. Rủi ro gồm workload có quyền quá cao, image không đáng tin, secret lộ, network không phân vùng và audit log không đầy đủ.

### Guardrails

- Namespace được gắn owner và environment.
- RBAC giới hạn theo namespace và nhiệm vụ.
- Service account riêng cho workload.
- Image lấy từ registry được quản lý.
- Admission policy kiểm tra cấu hình.
- Hạn chế privileged container và host mount.
- Network policy giới hạn luồng.
- Secret được lấy từ secret manager.
- Audit log gửi về hệ thống tập trung.
- Node và control plane được cập nhật theo lịch.

### Monitoring

Policy engine và runtime monitoring phát hiện workload sai baseline, quyền bất thường, image có lỗ hổng hoặc thay đổi cluster. Mỗi finding được liên kết với namespace owner và mức độ.

### Xử lý ngoại lệ

Một workload legacy cần quyền đặc biệt để truy cập thiết bị. Owner phải chứng minh nhu cầu, giới hạn node và namespace, áp dụng giám sát bổ sung, xác định thời hạn và kế hoạch loại bỏ phụ thuộc. Ngoại lệ được rà soát theo lịch.

### Xác minh

Sau remediation, kiểm tra lại manifest, policy result, runtime state và log. Không đóng finding chỉ vì pipeline đã chạy thành công nếu trạng thái thực tế vẫn vi phạm.

## 32. Sai lầm thường gặp

- **Chỉ triển khai công cụ:** có scanner nhưng không có owner và remediation.
- **Không có inventory:** không biết tài nguyên nào thuộc phạm vi.
- **Dùng quyền quản trị rộng:** tăng tác động khi danh tính hoặc pipeline bị chiếm.
- **Chỉ kiểm soát control plane:** bỏ qua dữ liệu và hoạt động thực tế ở data plane.
- **Baseline không gắn rủi ro:** policy cứng nhắc hoặc bỏ sót kiểm soát quan trọng.
- **Policy as Code chưa kiểm thử:** chặn hoạt động hợp lệ hoặc để lọt cấu hình sai.
- **Không quản lý drift:** trạng thái thực tế khác mã nguồn nhưng không ai xử lý.
- **Tự động sửa thiếu đánh giá:** remediation gây gián đoạn workload.
- **Không quản lý ngoại lệ:** ngoại lệ không có hạn hoặc không có owner.
- **Chỉ dựa vào chứng nhận provider:** bỏ qua trách nhiệm cấu hình của tổ chức.
- **Thiếu logging:** không thể điều tra thay đổi hoặc truy cập.
- **Không kiểm thử restore:** có backup nhưng không thể phục hồi.
- **Pipeline dùng secret dài hạn:** tăng nguy cơ lộ credential.
- **Không phân tách môi trường:** dữ liệu và quyền production lan sang thử nghiệm.
- **Không theo dõi phụ thuộc:** thay đổi dịch vụ dùng chung gây tác động diện rộng.
- **Tối ưu chi phí bằng cách tắt kiểm soát:** tạo khoảng trống bảo mật và bằng chứng.
- **Đo posture bằng một điểm số:** che khuất finding trọng yếu.
- **Không cập nhật tài liệu:** baseline, owner và kiến trúc lỗi thời.

## 33. Danh sách kiểm tra platform control

Khi xây dựng hoặc rà soát nền tảng, có thể xác nhận:

- Phạm vi organization, account, project và workload được kiểm kê.
- Ranh giới production/non-production được xác định.
- Có landing zone và baseline được phê duyệt.
- Danh tính quản trị dùng federation/MFA và quyền tối thiểu.
- Workload identity và pipeline có quyền giới hạn.
- Network segmentation và egress được kiểm soát.
- Storage, database và dữ liệu nhạy cảm có cấu hình bảo vệ.
- KMS, secrets và certificate có owner và vòng đời.
- Compute/container có image, runtime và patch baseline.
- CI/CD và IaC có review, policy validation và log.
- Logging bao phủ nguồn trọng yếu và có cảnh báo mất nguồn.
- Drift và finding có owner, mức độ và thời hạn xử lý.
- Ngoại lệ có phê duyệt, biện pháp bù trừ và ngày hết hạn.
- Backup/restore được kiểm thử theo yêu cầu dịch vụ.
- Thay đổi nền tảng có đánh giá tác động và rollback.
- Nhà cung cấp và shared responsibility được xác định.
- Bằng chứng được bảo vệ và truy xuất.
- KPI/KRI hỗ trợ quyết định và cải tiến.

## 34. Kết luận

Platform control là tập hợp kiểm soát quản trị và kỹ thuật giúp duy trì nền tảng cloud và platform ở trạng thái phù hợp với mục tiêu, nghĩa vụ và mức rủi ro được chấp nhận. Nó bao phủ ranh giới tài nguyên, danh tính, network, workload, dữ liệu, pipeline, secrets, logging, backup, cấu hình và nhà cung cấp.

Một chương trình hiệu quả bắt đầu từ inventory và phân loại rủi ro, xác định baseline và guardrails, áp dụng policy as code và IaC, giới hạn quyền quản trị, giám sát drift, xử lý finding và quản lý ngoại lệ có thời hạn. Kiểm soát cần kết hợp preventive, detective, corrective và compensating controls; có owner, thẩm quyền, bằng chứng và chỉ số. Khi platform control được tích hợp vào thiết kế và vận hành, các nhóm có thể sử dụng nền tảng theo cách nhất quán, dễ quan sát và có khả năng giải trình, trong khi tổ chức duy trì được kiểm soát rủi ro an toàn thông tin.
