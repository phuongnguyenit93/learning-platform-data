# Configuration compliance

## 1. Configuration compliance là gì?

**Configuration compliance (tuân thủ cấu hình)** là hoạt động xác định, triển khai, giám sát và chứng minh cấu hình của hệ thống, dịch vụ cloud và nền tảng đáp ứng các baseline, chính sách, tiêu chuẩn kỹ thuật và yêu cầu quản trị đã được tổ chức phê duyệt. Hoạt động này kiểm tra trạng thái cấu hình thực tế so với trạng thái mong muốn, phát hiện sai lệch, đánh giá mức độ ảnh hưởng và theo dõi việc khắc phục.

Trong môi trường cloud, nhiều tài nguyên được tạo và thay đổi qua giao diện quản trị, API, Infrastructure as Code (IaC), pipeline hoặc dịch vụ tự động. Một thay đổi nhỏ như mở rộng quyền IAM, tạo storage public, tắt log hoặc thay đổi quy tắc mạng có thể ảnh hưởng đến nhiều hệ thống và dữ liệu. Vì vậy, tổ chức cần xác định cấu hình nào được phép, cấu hình nào bị cấm, ai có quyền thay đổi và làm thế nào để phát hiện sai lệch trong suốt vòng đời tài nguyên.

Ví dụ, baseline quy định bucket lưu dữ liệu khách hàng phải chặn truy cập công khai, mã hóa khi lưu trữ, ghi log truy cập và chỉ cho phép vai trò được phê duyệt đọc dữ liệu. Configuration compliance kiểm tra cấu hình thực tế của các bucket trong phạm vi, xác định bucket nào không đáp ứng, đánh giá dữ liệu và quyền bị ảnh hưởng, tạo hành động khắc phục và lưu bằng chứng xác minh sau khi sửa.

Trong module **SECURITY_GOVERNANCE_RISK**, configuration compliance kết nối quản trị cloud và platform với risk register, control library, regulatory mapping, vendor governance và change governance. Mục tiêu là biến yêu cầu bảo mật thành cấu hình có thể kiểm tra, duy trì trạng thái tuân thủ có bằng chứng và giúp lãnh đạo hiểu rủi ro còn lại.

## 2. Vì sao cần quản lý tuân thủ cấu hình?

Cloud và nền tảng có tốc độ thay đổi cao. Tài nguyên có thể được tạo trong vài phút, quyền có thể được mở rộng bởi pipeline và một thay đổi cấu hình có thể ảnh hưởng đến nhiều môi trường. Nếu chỉ kiểm tra tại thời điểm triển khai, sai lệch có thể xuất hiện sau đó mà không được phát hiện.

Configuration compliance giúp tổ chức:

- Chuẩn hóa cấu hình tối thiểu cho tài khoản, mạng, máy tính, lưu trữ, cơ sở dữ liệu và dịch vụ nền tảng.
- Giảm lỗi cấu hình và hạn chế các thiết lập làm lộ dữ liệu hoặc mở rộng quyền không cần thiết.
- Phát hiện cấu hình lệch baseline sau khi triển khai.
- Xác định trách nhiệm giữa đội cloud, đội nền tảng, đội ứng dụng và chủ sở hữu dữ liệu.
- Tạo bằng chứng về trạng thái cấu hình tại thời điểm đánh giá.
- Ưu tiên khắc phục theo mức độ rủi ro và mức độ trọng yếu của tài sản.
- Hỗ trợ kiểm toán, đánh giá khách hàng và mapping yêu cầu với control.
- Duy trì guardrail để ngăn cấu hình không an toàn được tạo mới.

Tuân thủ cấu hình không chỉ là việc đạt một điểm số công cụ. Tổ chức cần biết baseline nào áp dụng, tài nguyên nào thuộc phạm vi, phát hiện có đúng hay không, sai lệch ảnh hưởng đến risk nào và ai chịu trách nhiệm xử lý.

## 3. Phân biệt configuration compliance với các khái niệm liên quan

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Configuration compliance | Cấu hình có đáp ứng baseline và yêu cầu đã phê duyệt không? | Storage không public, mã hóa bật, log được gửi về hệ thống tập trung |
| Vulnerability management | Có điểm yếu phần mềm hoặc hệ thống cần xử lý không? | Máy ảo chạy phiên bản thư viện có lỗ hổng |
| Security posture management | Trạng thái bảo mật tổng thể của tài nguyên, danh tính, mạng, dữ liệu và workload | Tổng hợp misconfiguration, exposure, vulnerability và risk |
| Change management | Thay đổi cấu hình có được đề xuất, đánh giá, phê duyệt và ghi nhận không? | Thay đổi quy tắc firewall qua change request |
| Configuration management | Cấu hình được quản lý, phiên bản hóa và duy trì như thế nào? | Lưu cấu hình chuẩn trong repository và triển khai bằng pipeline |
| Compliance assessment | Tổ chức có đáp ứng các yêu cầu áp dụng trong phạm vi đánh giá không? | Đánh giá yêu cầu hợp đồng hoặc framework trên nhiều control và bằng chứng |

Một cấu hình có thể đúng baseline nhưng hệ thống vẫn tồn tại lỗ hổng phần mềm. Ngược lại, phần mềm được vá đầy đủ nhưng storage vẫn có thể bị cấu hình public. Các hoạt động này bổ trợ nhau và cần được liên kết trong quản trị rủi ro.

Configuration compliance cũng không đồng nghĩa với chứng nhận tuân thủ. Một công cụ phát hiện cấu hình đạt chuẩn chỉ cung cấp một phần bằng chứng; kết luận tuân thủ còn phụ thuộc phạm vi, yêu cầu, quy trình, trách nhiệm, hiệu lực vận hành và các bằng chứng khác.

## 4. Các lớp cấu hình trong cloud và platform

Phạm vi cấu hình thường trải qua nhiều lớp:

1. **Organization và account:** cấu trúc tổ chức, tài khoản, subscription, project, policy kế thừa và ranh giới quản trị.
2. **Identity and access:** người dùng, nhóm, role, service account, federation, MFA, quyền đặc quyền và credential.
3. **Network:** virtual network, subnet, route, firewall, security group, load balancer, private endpoint và kết nối ra/vào.
4. **Compute:** máy ảo, image, hệ điều hành, container host, runtime, metadata service và cấu hình quản trị.
5. **Storage and database:** bucket, volume, snapshot, database, quyền truy cập, mã hóa, backup và retention.
6. **Application platform:** API gateway, web application, serverless, message broker, orchestration và dịch vụ tích hợp.
7. **Logging and monitoring:** audit log, flow log, metrics, alert, đồng bộ thời gian, retention và tích hợp SIEM.
8. **Secrets and cryptography:** secret store, key management, certificate, rotation, quyền sử dụng khóa và bảo vệ bí mật.
9. **Resilience:** backup, replication, availability zone, failover, recovery và giới hạn tài nguyên.
10. **Container and Kubernetes:** cluster, namespace, workload identity, admission policy, network policy, image registry và runtime security.

Không phải mọi lớp đều do cùng một nhóm quản lý. Cần xác định phạm vi trách nhiệm theo mô hình dịch vụ, chẳng hạn IaaS, PaaS, SaaS hoặc nền tảng dùng chung. Một số cấu hình thuộc nhà cung cấp cloud, một số thuộc khách hàng và một số cần phối hợp.

## 5. Nguồn yêu cầu và baseline cấu hình

Baseline cấu hình là tập hợp yêu cầu kỹ thuật và quản trị xác định trạng thái tối thiểu hoặc trạng thái được phép cho một nhóm tài nguyên. Baseline có thể được xây dựng từ:

- Chính sách an toàn thông tin và tiêu chuẩn kỹ thuật nội bộ.
- Yêu cầu pháp lý, hợp đồng và cam kết dịch vụ đã xác định là áp dụng.
- Hướng dẫn cấu hình an toàn của nhà cung cấp cloud.
- Benchmark bảo mật được tổ chức lựa chọn, ví dụ CIS Benchmarks.
- Framework hoặc control catalog như NIST, ISO/IEC 27001 và các bộ yêu cầu phù hợp.
- Threat model, risk assessment và bài học từ sự cố.
- Yêu cầu kiến trúc, vận hành, tính sẵn sàng và phân loại dữ liệu.

Không nên sao chép nguyên một benchmark thành chính sách mà không xem xét kiến trúc, dịch vụ, mức rủi ro và khả năng vận hành. Một thiết lập phù hợp với môi trường máy chủ truyền thống có thể không phù hợp với dịch vụ serverless hoặc nền tảng được quản lý. Baseline cần được điều chỉnh có căn cứ và phê duyệt theo thẩm quyền.

### 5.1. Cấu trúc của một baseline

Một baseline có thể gồm:

| Trường | Nội dung |
|---|---|
| Baseline ID | Mã định danh ổn định |
| Tên và mục tiêu | Tài nguyên hoặc nhóm cấu hình được bảo vệ |
| Phiên bản | Phiên bản nội dung và ngày hiệu lực |
| Scope | Cloud, account, project, region, workload, môi trường và loại dữ liệu |
| Requirement | Yêu cầu cần đáp ứng |
| Rule | Điều kiện cấu hình có thể kiểm tra |
| Rationale | Lý do bảo mật hoặc vận hành |
| Severity | Mức độ nếu cấu hình không đáp ứng |
| Owner | Chủ sở hữu baseline và control owner |
| Validation method | Cách kiểm tra, công cụ hoặc nguồn dữ liệu |
| Exception process | Cách xin, phê duyệt và hết hạn ngoại lệ |
| Evidence | Dữ liệu và báo cáo cần lưu |
| Review date | Ngày rà soát và điều kiện cập nhật |

### 5.2. Viết yêu cầu cấu hình có thể kiểm tra

Yêu cầu cần diễn đạt đủ cụ thể để xác định đạt hoặc không đạt. Ví dụ:

- Chưa đủ cụ thể: “Storage phải an toàn.”
- Cụ thể hơn: “Storage chứa dữ liệu khách hàng trong môi trường production phải chặn truy cập công khai; quyền đọc và ghi chỉ được cấp cho role đã phê duyệt; mã hóa khi lưu trữ phải được bật; audit log truy cập phải được gửi đến kho log tập trung.”

Nếu yêu cầu dùng từ như “thường xuyên”, “phù hợp” hoặc “đủ mạnh”, baseline cần định nghĩa tiêu chí hoặc tham chiếu đến tiêu chuẩn nội bộ để người đánh giá áp dụng nhất quán.

### 5.3. Phân biệt bắt buộc và khuyến nghị

Baseline có thể có:

- **Mandatory:** yêu cầu bắt buộc trong phạm vi áp dụng.
- **Recommended:** thiết lập được khuyến nghị nhưng cần đánh giá bối cảnh.
- **Conditional:** chỉ áp dụng khi có điều kiện cụ thể, ví dụ tài nguyên xử lý dữ liệu nhạy cảm.
- **Not applicable:** không áp dụng với lý do và người xác nhận.

Không nên trộn yêu cầu bắt buộc và khuyến nghị vào cùng một tỷ lệ mà không giải thích. Một khuyến nghị chưa triển khai không nhất thiết là vi phạm nghĩa vụ, nhưng có thể vẫn là cơ hội giảm rủi ro.

## 6. Xác định phạm vi tài nguyên

Đánh giá chỉ đáng tin cậy khi tổ chức biết tài nguyên nào thuộc phạm vi. Cần duy trì inventory đủ để nhận diện:

- Organization, account, subscription, project và region.
- Workload, ứng dụng, máy ảo, container, database và storage.
- Chủ sở hữu nghiệp vụ, kỹ thuật và dữ liệu.
- Môi trường production, staging, development và sandbox.
- Mức phân loại dữ liệu và mức độ trọng yếu dịch vụ.
- Quan hệ phụ thuộc và kết nối đến vendor hoặc hệ thống bên ngoài.
- Trạng thái tài nguyên: active, inactive, temporary hoặc decommissioned.

### 6.1. Phát hiện tài nguyên không được quản lý

Tài nguyên có thể được tạo ngoài quy trình IaC hoặc ngoài tài khoản chuẩn. Cần so sánh inventory từ nhiều nguồn như cloud API, CMDB, IaC state, tag, billing và nền tảng giám sát. Tài nguyên không có owner hoặc không có tag cần được điều tra; không nên tự động coi tài nguyên đó là vô chủ rồi xóa.

### 6.2. Tagging và metadata

Tag có thể hỗ trợ xác định owner, môi trường, ứng dụng, mức dữ liệu, cost center và thời hạn. Ví dụ:

~~~yaml
tags:
  application: customer-portal
  environment: production
  data_classification: confidential
  business_owner: customer-services
  technical_owner: platform-team
  cost_center: CC-204
  managed_by: terraform
~~~

Tag không thay thế inventory hoặc xác minh. Người dùng có thể gắn sai tag, tài nguyên có thể thiếu tag hoặc tag bị thay đổi. Cần kiểm tra tính nhất quán, quy định giá trị được phép và xác định hành động khi thiếu metadata.

## 7. Các miền kiểm soát cấu hình trọng yếu

### 7.1. Identity and Access Management

Các yêu cầu thường gặp:

- MFA cho truy cập quản trị và truy cập từ xa theo mức rủi ro.
- Quyền tối thiểu và phân tách nhiệm vụ.
- Hạn chế tài khoản root hoặc tài khoản khẩn cấp.
- Không dùng credential dùng chung khi cần truy vết cá nhân.
- Service account có owner, mục đích và phạm vi quyền rõ.
- Credential, access key và token có thời hạn hoặc cơ chế rotation phù hợp.
- Quyền được rà soát và thu hồi khi thay đổi vai trò hoặc chấm dứt hợp đồng.
- Hoạt động đặc quyền được ghi log và giám sát.

Khi kiểm tra IAM, cần xem cả policy gắn trực tiếp, policy kế thừa, nhóm, role, trust relationship, quyền impersonation và quyền có thể tạo thêm quyền. Chỉ kiểm tra danh sách user có thể bỏ sót đường cấp quyền gián tiếp.

### 7.2. Network security

Baseline mạng có thể quy định:

- Không mở cổng quản trị ra Internet nếu không có phê duyệt và kiểm soát phù hợp.
- Hạn chế ingress và egress theo nhu cầu.
- Phân đoạn vùng mạng theo mức độ tin cậy và loại workload.
- Dùng private connectivity khi phù hợp.
- Kiểm soát luồng giữa workload và dịch vụ dữ liệu.
- Ghi log luồng mạng và thay đổi quy tắc trọng yếu.
- Rà soát rule không còn sử dụng hoặc quá rộng.

Một rule cho phép truy cập từ mọi nguồn có thể là dấu hiệu cần điều tra, nhưng không phải mọi rule rộng đều có cùng mức rủi ro. Cần xác định cổng, giao thức, đích, dịch vụ, khả năng xác thực, vị trí tài nguyên và dữ liệu được bảo vệ.

### 7.3. Storage và database

Các cấu hình thường được kiểm tra:

- Public access bị chặn theo baseline.
- Quyền truy cập theo danh tính và vai trò.
- Mã hóa khi lưu trữ và truyền dữ liệu.
- Quản lý khóa và quyền sử dụng khóa.
- Backup, retention, versioning và khả năng khôi phục.
- Audit log truy cập và thay đổi.
- Xóa dữ liệu theo chính sách và hợp đồng.
- Bảo vệ snapshot, bản xuất, cache và bản sao.

Không chỉ kiểm tra thuộc tính mã hóa bật hay tắt. Cần xác định dữ liệu nào được mã hóa, khóa do ai quản lý, ai có thể giải mã, khóa có được bảo vệ và backup có nằm trong phạm vi hay không.

### 7.4. Compute và workload

Kiểm tra image chuẩn, phiên bản hệ điều hành, cấu hình quản trị từ xa, endpoint protection, metadata access, patching, hardening, agent giám sát và quyền của workload. Với máy ảo hoặc container, cần xem nguồn image, tính toàn vẹn, thư viện phụ thuộc, quyền chạy và cơ chế cập nhật.

Một image được phê duyệt tại thời điểm tạo có thể trở nên lỗi thời. Cần xác định chu kỳ cập nhật và cách phát hiện workload đang chạy phiên bản không còn được hỗ trợ.

### 7.5. Logging và monitoring

Baseline cần xác định:

- Loại audit event phải thu thập.
- Nguồn log và tài nguyên thuộc phạm vi.
- Cơ chế gửi, lưu trữ, bảo vệ và retention.
- Đồng bộ thời gian và khả năng tương quan sự kiện.
- Cảnh báo cho hành động đặc quyền hoặc cấu hình trọng yếu.
- Người nhận, thời gian xử lý và cơ chế chuyển cấp.
- Phát hiện khi log bị tắt, gián đoạn hoặc thay đổi.

Có log không đồng nghĩa có giám sát hiệu quả. Cần xác minh log được gửi đầy đủ, có thể truy vấn, được bảo vệ và có người xử lý cảnh báo.

### 7.6. Secrets và cryptographic configuration

Kiểm tra bí mật có được lưu trong secret manager thay vì mã nguồn hoặc image; quyền truy cập có giới hạn; secret có rotation; certificate được theo dõi thời hạn; key được quản lý theo mục đích và phân quyền; hoạt động sử dụng khóa được ghi log.

Không lưu giá trị secret thật trong báo cáo compliance hoặc ví dụ cấu hình. Bằng chứng nên thể hiện metadata, trạng thái và kết quả kiểm tra mà không tiết lộ nội dung bí mật.

### 7.7. Container và Kubernetes

Đối với nền tảng container, baseline có thể bao gồm:

- Không chạy workload với quyền đặc quyền nếu không có căn cứ.
- Hạn chế chạy container bằng root.
- Kiểm soát nguồn image và quét image trước triển khai.
- Giới hạn quyền service account và workload identity.
- Áp dụng network policy phù hợp.
- Bảo vệ API server và quyền truy cập cluster.
- Dùng admission policy để ngăn cấu hình bị cấm.
- Bảo vệ secret, audit log và cấu hình control plane.
- Quản lý namespace, quota và tài nguyên dùng chung.

Phải phân biệt trách nhiệm của nhà cung cấp cluster được quản lý với trách nhiệm của khách hàng đối với workload, namespace, identity và network policy.

## 8. Shared responsibility trong cấu hình cloud

Trách nhiệm cấu hình phụ thuộc mô hình dịch vụ:

| Mô hình | Nhà cung cấp thường quản lý | Khách hàng thường quản lý |
|---|---|---|
| IaaS | Hạ tầng vật lý, lớp ảo hóa và một phần nền tảng | Hệ điều hành khách, IAM, mạng ảo, workload, dữ liệu và cấu hình ứng dụng |
| PaaS | Hạ tầng, hệ điều hành nền tảng và runtime do dịch vụ quản lý | Dữ liệu, danh tính, quyền ứng dụng, cấu hình dịch vụ và tích hợp |
| SaaS | Ứng dụng và hạ tầng dịch vụ theo hợp đồng | Người dùng, quyền, cấu hình tenant, dữ liệu, thiết bị và cách sử dụng |

Bảng này chỉ là mô hình tổng quát. Trách nhiệm cụ thể phải được xác định từ tài liệu dịch vụ, hợp đồng và ma trận shared responsibility của nhà cung cấp.

Một tổ chức có thể cấu hình đúng phần thuộc trách nhiệm của mình nhưng vẫn phụ thuộc vào control của vendor. Khi đó, cần đánh giá evidence của vendor, phạm vi dịch vụ, ngoại lệ và cách tổ chức giám sát phần trách nhiệm được chia sẻ.

## 9. Cấu hình mong muốn và cấu hình thực tế

Configuration compliance thường so sánh hai trạng thái:

- **Desired state:** cấu hình được quy định trong baseline hoặc IaC đã phê duyệt.
- **Observed state:** cấu hình thực tế được thu thập từ cloud API, agent, scanner, control plane hoặc nguồn dữ liệu khác.

Một rule có thể biểu diễn dưới dạng điều kiện:

~~~text
Resource: production storage containing customer data
Requirement: public access is blocked
Expected: public_access = false
Observed: public_access = true
Result: Non-compliant
~~~

Kết quả chỉ đáng tin khi nguồn quan sát đủ mới, đúng tài nguyên và có quyền đọc cần thiết. Nếu scanner không truy cập được một account hoặc region, không được coi tài nguyên ở đó là compliant; cần ghi trạng thái unknown hoặc not assessed.

### 9.1. Trạng thái đánh giá nên tách biệt

| Trạng thái | Ý nghĩa |
|---|---|
| Compliant | Đã kiểm tra và đáp ứng rule trong phạm vi, thời điểm xác định |
| Non-compliant | Đã kiểm tra và phát hiện cấu hình không đáp ứng |
| Unknown | Không đủ dữ liệu hoặc quyền để xác định |
| Not assessed | Chưa được đưa vào đợt đánh giá |
| Not applicable | Rule không áp dụng, có căn cứ và người xác nhận |
| Error | Công cụ hoặc quá trình thu thập gặp lỗi |
| Accepted exception | Sai lệch được chấp thuận theo quy trình, có phạm vi và thời hạn |

Accepted exception không biến cấu hình sai lệch thành cấu hình compliant. Báo cáo cần hiển thị riêng ngoại lệ đã được phê duyệt để người đọc hiểu rủi ro vẫn tồn tại và đang được quản lý theo điều kiện.

## 10. Configuration as Code và Policy as Code

### 10.1. Infrastructure as Code

Infrastructure as Code (IaC) mô tả hạ tầng bằng mã hoặc cấu hình có thể quản lý phiên bản, rà soát và triển khai lặp lại. Ví dụ, nhóm nền tảng dùng template để tạo network, storage, IAM role và logging.

IaC giúp chuẩn hóa cấu hình, giảm thao tác thủ công và tạo dấu vết thay đổi. Tuy nhiên, IaC không tự bảo đảm an toàn. Template có thể chứa cấu hình sai, module dùng chung có thể lan truyền lỗi và tài nguyên được tạo thủ công ngoài pipeline vẫn có thể lệch baseline.

Các thực hành cần có:

- Lưu mã hạ tầng trong repository được kiểm soát.
- Rà soát và phê duyệt thay đổi trước khi merge.
- Quét cấu hình và secret trong pipeline.
- Dùng module hoặc template đã được kiểm tra.
- Phân tách quyền giữa người viết, người duyệt và pipeline triển khai.
- Lưu trạng thái, phiên bản và kết quả triển khai.
- Phát hiện tài nguyên ngoài IaC hoặc drift so với desired state.

### 10.2. Policy as Code

Policy as Code biểu diễn yêu cầu cấu hình thành rule có thể thực thi tự động. Rule có thể chạy trong pipeline, admission controller hoặc công cụ đánh giá trạng thái cloud.

Ví dụ logic đơn giản:

~~~text
IF resource.environment == "production"
AND resource.data_classification IN ["confidential", "restricted"]
THEN require:
  encryption_enabled == true
  public_access == false
  audit_logging == true
  owner_tag IS NOT EMPTY
~~~

Policy cần được kiểm thử với trường hợp đạt, không đạt, ngoại lệ hợp lệ và dữ liệu thiếu. Một rule quá rộng có thể chặn workload hợp lệ; rule quá hẹp có thể bỏ sót tài nguyên. Cần có owner, phiên bản, lý do, phạm vi, ngày hiệu lực và quy trình thay đổi.

### 10.3. Preventive và detective guardrails

- **Preventive guardrail:** ngăn hành động không được phép trước khi cấu hình được áp dụng, ví dụ policy từ chối tạo storage public trong account production.
- **Detective guardrail:** phát hiện sai lệch sau khi cấu hình xuất hiện, ví dụ scanner cảnh báo storage public được tạo ngoài pipeline.

Tổ chức thường cần kết hợp cả hai. Preventive guardrail có thể bị giới hạn bởi dịch vụ hoặc quyền quản trị; detective control giúp phát hiện phần lọt qua và thay đổi sau triển khai.

Không nên dùng preventive rule mà không có quy trình break-glass phù hợp cho tình huống khẩn cấp. Quyền bỏ qua guardrail cần giới hạn, ghi log, phê duyệt và hậu kiểm.

## 11. Continuous compliance và phát hiện configuration drift

**Configuration drift** là sai lệch giữa cấu hình thực tế và cấu hình mong muốn hoặc baseline đã phê duyệt. Drift có thể xuất hiện do:

- Người quản trị sửa trực tiếp trên console.
- Pipeline hoặc module IaC thay đổi không đồng bộ.
- Dịch vụ cloud cập nhật mặc định hoặc thay đổi API.
- Tài nguyên được tạo ngoài quy trình chuẩn.
- Một thay đổi khẩn cấp không được đưa lại vào IaC.
- Policy hoặc baseline được cập nhật nhưng tài nguyên cũ chưa được điều chỉnh.
- Quyền hoặc cấu hình bị thay đổi bởi automation hoặc vendor.

Continuous compliance là hoạt động đánh giá lặp lại hoặc liên tục để phát hiện trạng thái không đáp ứng và thay đổi theo thời gian. Không nhất thiết mọi rule phải chạy theo thời gian thực; tần suất cần dựa trên tốc độ thay đổi và mức rủi ro.

### 11.1. Vòng đời phát hiện drift

1. Thu thập observed state từ nguồn được xác định.
2. Chuẩn hóa dữ liệu và xác định tài nguyên thuộc phạm vi.
3. Đối chiếu với baseline có hiệu lực.
4. Ghi nhận kết quả, thời điểm và độ tin cậy.
5. Tạo finding cho sai lệch cần xử lý.
6. Gán owner, severity, due date và hành động.
7. Khắc phục qua change process hoặc pipeline được phê duyệt.
8. Chạy lại kiểm tra để xác minh.
9. Lưu bằng chứng, đóng finding hoặc gia hạn ngoại lệ đúng thẩm quyền.

### 11.2. Phát hiện nhưng không tự động sửa mọi cấu hình

Auto-remediation có thể hữu ích với sai lệch đơn giản, đã được đánh giá và có thể đảo ngược. Tuy nhiên, tự động sửa một cấu hình có thể gây gián đoạn hoặc làm mất dữ liệu nếu không hiểu ngữ cảnh. Ví dụ, đóng một cổng mạng có thể làm ngừng kết nối của dịch vụ trọng yếu; xóa một role có thể phá vỡ tiến trình khôi phục.

Trước khi bật auto-remediation, cần xác định:

- Loại finding được phép tự động xử lý.
- Phạm vi tài nguyên và điều kiện loại trừ.
- Tác động dự kiến và khả năng rollback.
- Quyền của automation và cơ chế bảo vệ credential.
- Kiểm thử trong môi trường phù hợp.
- Log hành động, thông báo và người chịu trách nhiệm.
- Quy trình xử lý khi automation thất bại.

Với thay đổi có tác động lớn, nên tạo ticket hoặc change request để người có thẩm quyền xem xét trước.

## 12. Đánh giá mức độ nghiêm trọng và ưu tiên khắc phục

Không nên ưu tiên finding chỉ dựa trên tên rule hoặc điểm mặc định của công cụ. Cần đánh giá:

- Mức độ nhạy cảm và trọng yếu của tài sản.
- Khả năng tiếp cận từ Internet hoặc từ vùng không tin cậy.
- Quyền mà cấu hình đang cấp hoặc cho phép.
- Loại dữ liệu và hậu quả nếu bị truy cập, sửa hoặc xóa.
- Khả năng khai thác và các điều kiện cần thiết.
- Control khác đang giảm thiểu rủi ro.
- Mức độ phơi lộ và thời gian tồn tại.
- Nghĩa vụ pháp lý, hợp đồng và khẩu vị rủi ro.

Ví dụ, hai storage cùng bật public access có thể có mức rủi ro khác nhau nếu một nơi chứa dữ liệu công khai đã được phê duyệt, còn nơi kia chứa hồ sơ khách hàng. Cả hai cần được kiểm tra theo baseline; quyết định xử lý và mức ưu tiên cần tính đến dữ liệu, mục đích và phạm vi.

### 12.1. Ma trận ưu tiên tham khảo

| Mức | Đặc điểm | Hướng xử lý |
|---|---|---|
| Critical | Có khả năng gây tác động nghiêm trọng, tài sản trọng yếu hoặc dữ liệu nhạy cảm đang bị phơi lộ; cần hành động ngay | Cô lập hoặc giảm phơi lộ, chuyển cấp và khắc phục khẩn cấp |
| High | Sai lệch tạo đường truy cập hoặc quyền đáng kể, ảnh hưởng dịch vụ quan trọng | Ưu tiên xử lý trong thời hạn ngắn được phê duyệt |
| Medium | Sai lệch có tác động hạn chế hơn hoặc có nhiều kiểm soát giảm thiểu | Lập kế hoạch và theo dõi theo mức rủi ro |
| Low | Sai lệch ít ảnh hưởng hoặc thiên về chuẩn hóa, nhưng vẫn cần có owner và quyết định | Khắc phục theo chu kỳ hoặc kế hoạch cải tiến |

Đây là thang tham khảo. Tổ chức cần định nghĩa tiêu chí, thời hạn và cấp chuyển báo cáo. Không nên gán thời hạn cứng chung cho mọi môi trường hoặc mọi nghĩa vụ.

## 13. Đánh giá ngoại lệ cấu hình

Một số workload có thể cần cấu hình khác baseline do tương thích, yêu cầu nghiệp vụ hoặc giới hạn của dịch vụ. Ngoại lệ phải được quản lý có giới hạn.

Một yêu cầu ngoại lệ nên nêu:

- Baseline rule và tài nguyên bị ảnh hưởng.
- Lý do kỹ thuật hoặc nghiệp vụ có bằng chứng.
- Phạm vi, dữ liệu, môi trường và thời gian.
- Risk scenario và mức rủi ro còn lại.
- Biện pháp bù trừ.
- Risk owner, control owner và người phê duyệt.
- Ngày hết hạn, điều kiện rà soát và kế hoạch khắc phục.

Không nên dùng exception để bỏ qua yêu cầu pháp lý hoặc nghĩa vụ bắt buộc mà tổ chức không có quyền miễn trừ. Nếu baseline nội bộ cho phép ngoại lệ, vẫn cần kiểm tra nghĩa vụ cấp cao hơn.

### 13.1. Ví dụ ngoại lệ

Một workload cũ cần một cổng mạng để giao tiếp với thiết bị chuyên dụng. Baseline mặc định chặn cổng đó. Đội vận hành đề nghị ngoại lệ trong thời gian chuyển đổi. Hồ sơ cần chỉ rõ địa chỉ nguồn, đích, giao thức, lý do, tài sản, thời hạn, giám sát và kế hoạch thay thế. Nếu có thể, giới hạn kết nối qua private network hoặc gateway; ghi log và cảnh báo; đặt ngày kết thúc. Khi workload được nâng cấp, phải thu hồi rule và xác minh bằng scanner.

Ngoại lệ đã được chấp thuận vẫn là sai lệch so với baseline. Báo cáo nên hiển thị riêng trạng thái exception accepted và ngày hết hạn để tránh nhầm với compliant.

## 14. Evidence cho configuration compliance

Evidence cần cho thấy cấu hình nào đã được kiểm tra, ở đâu, khi nào và bằng phương pháp nào. Các nguồn có thể gồm:

- Kết quả truy vấn cloud API hoặc cấu hình control plane.
- Báo cáo CSPM hoặc công cụ posture management.
- IaC plan, mã nguồn, kết quả policy check và phê duyệt pull request.
- Cloud audit log và log thay đổi cấu hình.
- Danh mục tài nguyên, tag và quan hệ owner.
- Kết quả kiểm tra thủ công có biên bản và ảnh chụp phù hợp.
- Ticket khắc phục, kết quả triển khai và lần quét xác minh.
- Hồ sơ exception, phê duyệt và biện pháp bù trừ.

### 14.1. Thuộc tính của evidence tốt

| Tiêu chí | Câu hỏi |
|---|---|
| Relevance | Evidence có hỗ trợ đúng rule và control không? |
| Scope | Có bao phủ đúng account, region, resource và môi trường không? |
| Currency | Dữ liệu được thu thập khi nào, có còn phản ánh hiện trạng không? |
| Authenticity | Nguồn dữ liệu có thể xác minh và được bảo vệ không? |
| Completeness | Có tài nguyên nào không được quét hoặc thiếu quyền đọc không? |
| Traceability | Có liên kết với finding, owner, change và action không? |
| Integrity | Có kiểm soát sửa đổi và lưu giữ phù hợp không? |

Ảnh chụp màn hình có thể hỗ trợ giải thích nhưng thường không đủ làm bằng chứng duy nhất nếu không có thời điểm, account, region, resource ID và nguồn xác minh. Báo cáo tổng hợp cần lưu phương pháp, phiên bản rule và phạm vi thu thập.

### 14.2. Snapshot và continuous evidence

Snapshot cho biết trạng thái tại một thời điểm. Nó hữu ích cho đánh giá định kỳ nhưng không chứng minh cấu hình luôn đúng trong cả kỳ. Continuous evidence có thể ghi nhận thay đổi hoặc kết quả kiểm tra lặp lại, nhưng cần xác minh tính đầy đủ, khoảng thời gian mất dữ liệu và cách xử lý lỗi thu thập.

Nếu công cụ không quét được một account hoặc region, báo cáo phải thể hiện rõ phần chưa đánh giá. Không nên diễn giải “không có finding” thành “không có sai lệch” khi độ bao phủ chưa đầy đủ.

## 15. Liên kết baseline với risk, control và requirement

Một rule cấu hình cần có mối liên hệ với mục tiêu kiểm soát và rủi ro mà nó hỗ trợ. Ví dụ:

| Baseline rule | Control objective | Risk được giảm thiểu | Evidence |
|---|---|---|---|
| Chặn public access cho storage dữ liệu khách hàng | Ngăn truy cập dữ liệu từ đối tượng không được phép | Rò rỉ dữ liệu do cấu hình lưu trữ công khai | Cloud config, access policy, audit log |
| MFA cho role quản trị | Giảm nguy cơ chiếm quyền quản trị | Tài khoản đặc quyền bị chiếm | IAM policy, MFA status, sign-in log |
| Bật audit log control plane | Phát hiện và truy vết thay đổi | Thay đổi trái phép hoặc không được phê duyệt | Log configuration, delivery status, alert test |
| Hạn chế ingress vào workload | Giảm bề mặt truy cập | Khai thác dịch vụ quản trị hoặc ứng dụng | Firewall rule, network flow log |
| Backup được bảo vệ và kiểm thử | Hỗ trợ khôi phục dữ liệu và dịch vụ | Mất dữ liệu hoặc gián đoạn kéo dài | Backup policy, restore test, access log |

Một rule có thể hỗ trợ nhiều risk và một risk có thể cần nhiều rule. Không nên coi một finding cấu hình là toàn bộ risk scenario; cần xem nguyên nhân, hậu quả, control khác và phần rủi ro còn lại.

Khi yêu cầu từ framework hoặc hợp đồng được đưa vào regulatory mapping, crosswalk nên liên kết requirement với control nội bộ và baseline rule. Mapping thể hiện quan hệ; bằng chứng triển khai và vận hành vẫn cần được đánh giá riêng.

## 16. Quy trình triển khai chương trình configuration compliance

### Bước 1. Xác định mục tiêu và phạm vi

Xác định cloud, platform, account, region, workload, dữ liệu, môi trường và nhóm vendor thuộc phạm vi. Ghi rõ mục tiêu như giảm misconfiguration, hỗ trợ kiểm toán hoặc đáp ứng yêu cầu khách hàng.

### Bước 2. Thu thập nguồn yêu cầu

Tập hợp chính sách, baseline, benchmark, nghĩa vụ và risk assessment. Xác định phiên bản, applicability, owner và ngày hiệu lực.

### Bước 3. Xây dựng baseline

Chuyển yêu cầu thành rule cụ thể, có rationale, severity, phạm vi, phương pháp kiểm tra và quy trình exception. Rà soát với đội cloud, security, platform, application và data owner.

### Bước 4. Xây dựng inventory và tagging

Thu thập tài nguyên từ cloud API và nguồn quản lý nội bộ. Xác định owner, môi trường, dữ liệu, mức trọng yếu và trạng thái. Đưa tài nguyên không rõ owner vào quy trình xác minh.

### Bước 5. Chọn phương pháp kiểm tra

Xác định rule nào kiểm tra qua IaC, cloud API, CSPM, agent, log hoặc kiểm tra thủ công. Ghi giới hạn và quyền cần thiết cho mỗi phương pháp.

### Bước 6. Kiểm thử rule và phạm vi

Kiểm thử trường hợp compliant, non-compliant, not applicable, exception và unknown. Đánh giá false positive, false negative và tác động nếu bật preventive guardrail.

### Bước 7. Triển khai guardrail và monitoring

Ưu tiên preventive control cho yêu cầu rõ, có thể tự động hóa an toàn. Bổ sung detective monitoring cho sai lệch ngoài pipeline và thay đổi sau triển khai.

### Bước 8. Đánh giá finding và ưu tiên

Xác minh finding, tài sản, dữ liệu, owner, mức độ phơi lộ và risk liên quan. Phân biệt finding thật, false positive, unknown và exception.

### Bước 9. Khắc phục và xác minh

Giao owner, action, due date và acceptance criteria. Thực hiện thay đổi qua quy trình được phê duyệt; chạy lại kiểm tra và lưu evidence xác minh.

### Bước 10. Báo cáo và cải tiến

Tổng hợp coverage, trạng thái, gap, exception, thời gian khắc phục và xu hướng. Rà soát baseline, rule và phạm vi khi có thay đổi kiến trúc, dịch vụ hoặc yêu cầu.

~~~mermaid
flowchart TD
    A[Xác định mục tiêu và phạm vi] --> B[Thu thập yêu cầu và baseline]
    B --> C[Inventory và tagging]
    C --> D[Chọn nguồn kiểm tra và công cụ]
    D --> E[Kiểm thử rule]
    E --> F[Triển khai guardrail và monitoring]
    F --> G[Phát hiện, xác minh và ưu tiên finding]
    G --> H[Khắc phục qua change process]
    H --> I[Quét lại và xác minh evidence]
    I --> J[Báo cáo, rà soát baseline và cải tiến]
~~~

## 17. Xử lý finding và quản lý remediation

Một finding cấu hình cần có đủ thông tin để owner hiểu và xử lý:

- Finding ID và thời điểm phát hiện.
- Baseline ID, rule ID và phiên bản rule.
- Resource ID, account, region và môi trường.
- Observed value và expected value.
- Dữ liệu, ứng dụng và risk scenario liên quan.
- Severity, rationale và người xác minh.
- Owner, action, due date và trạng thái.
- Change request hoặc ticket liên quan.
- Evidence trước và sau khắc phục.

### 17.1. Các trạng thái xử lý

| Trạng thái | Ý nghĩa |
|---|---|
| New | Finding mới được tạo |
| Triaged | Đã xác minh sơ bộ và phân loại |
| Assigned | Đã giao owner |
| In progress | Đang khắc phục |
| Pending change | Chờ change request hoặc cửa sổ triển khai |
| Exception requested | Đang xin ngoại lệ |
| Exception approved | Được chấp thuận có giới hạn |
| Remediated | Đã thay đổi cấu hình nhưng chưa xác minh lại |
| Verified | Đã chạy lại kiểm tra và có bằng chứng đạt |
| Closed | Được đóng theo quy trình |
| False positive | Rule hoặc dữ liệu không phản ánh sai lệch thực tế, có căn cứ |

Không đóng finding chỉ vì owner nói đã sửa. Cần chạy lại rule hoặc sử dụng bằng chứng độc lập phù hợp. False positive phải có lý do, bằng chứng và người xác nhận; nếu rule sai, cần tạo action sửa rule thay vì bỏ qua lặp lại.

### 17.2. Khắc phục qua change governance

Thay đổi cấu hình production cần tuân theo quy trình change phù hợp. Ticket remediation phải liên kết với change request, kiểm thử, phê duyệt, kế hoạch rollback và kết quả triển khai. Với tình huống khẩn cấp, ghi rõ lý do, quyền phê duyệt và hậu kiểm.

## 18. Đo lường và báo cáo configuration compliance

Một dashboard hữu ích cần cho thấy trạng thái và rủi ro, không chỉ một tỷ lệ tổng hợp.

Các chỉ số có thể gồm:

- **Asset coverage:** tỷ lệ tài nguyên thuộc phạm vi đã được inventory và đánh giá.
- **Rule coverage:** tỷ lệ baseline rule đã được tự động hóa hoặc có phương pháp kiểm tra.
- **Compliance rate:** tỷ lệ kết quả compliant trong các rule và tài nguyên đã đánh giá.
- **Unknown rate:** tỷ lệ tài nguyên hoặc rule chưa đủ dữ liệu để kết luận.
- **Critical finding count:** số finding nghiêm trọng đang mở.
- **Mean time to remediate:** thời gian trung bình từ phát hiện đến xác minh khắc phục.
- **Overdue finding:** số finding quá hạn theo mức độ.
- **Exception count and age:** số ngoại lệ và thời gian tồn tại.
- **Recurring drift:** số sai lệch tái xuất hiện sau khắc phục.
- **Prevented change:** số thay đổi bị guardrail chặn theo rule.

### 18.1. Đọc tỷ lệ compliance đúng cách

Giả sử dashboard báo 98% compliant. Cần hỏi:

- Mẫu số gồm những tài nguyên và rule nào?
- Các account hoặc region chưa quét có bị loại khỏi mẫu số không?
- Rule có mức trọng yếu khác nhau không?
- Tỷ lệ có tính exception approved như compliant không?
- Dữ liệu có được cập nhật đúng thời điểm không?
- Có finding Critical nào đang mở dù tỷ lệ tổng thể cao không?

Một tỷ lệ cao có thể che giấu một sai lệch nghiêm trọng trên tài sản trọng yếu. Báo cáo lãnh đạo nên hiển thị cả mức bao phủ, finding theo mức độ, exception, unknown và xu hướng.

### 18.2. Ví dụ báo cáo

| Chỉ số | Giá trị minh họa | Diễn giải |
|---|---:|---|
| Tài nguyên trong inventory | 1.200 | Tổng tài nguyên được xác định trong phạm vi |
| Đã được đánh giá | 1.140 | Còn 60 tài nguyên chưa có kết quả |
| Compliant | 1.060 | Đạt các rule đã kiểm tra |
| Non-compliant | 80 | Có sai lệch cần phân loại và xử lý |
| Unknown/Error | 60 | Chưa đủ cơ sở kết luận |
| Finding Critical đang mở | 3 | Cần chuyển cấp và ưu tiên xử lý |
| Exception còn hiệu lực | 12 | Cần theo dõi owner và ngày hết hạn |

Các con số chỉ minh họa. Cần định nghĩa đơn vị đếm và tránh cộng các nhóm không loại trừ lẫn nhau.

## 19. Quản lý phiên bản baseline và thay đổi rule

Baseline cần được rà soát khi:

- Có dịch vụ cloud hoặc tính năng mới.
- Kiến trúc, dữ liệu hoặc mức độ trọng yếu thay đổi.
- Có sự cố, finding lặp lại hoặc kết quả kiểm toán.
- Nhà cung cấp thay đổi mặc định, API hoặc mô hình trách nhiệm.
- Có yêu cầu mới từ chính sách, hợp đồng hoặc framework.
- Rule tạo nhiều false positive hoặc bỏ sót sai lệch.
- Tổ chức thay đổi khẩu vị rủi ro hoặc chiến lược bảo mật.

Mỗi thay đổi baseline cần có lý do, owner, phiên bản, ngày hiệu lực, đánh giá tác động, kiểm thử và phê duyệt. Khi rule mới có hiệu lực, cần xác định cách xử lý tài nguyên hiện hữu và cách quản lý tài nguyên tạo mới.

Không nên sửa trực tiếp rule production mà không có version control. Cần lưu lịch sử để giải thích vì sao một tài nguyên được đánh giá compliant ở thời điểm trước nhưng không còn đáp ứng baseline mới.

## 20. Vai trò và trách nhiệm

- **Cloud/platform governance owner:** duy trì chương trình, phạm vi, baseline, quy tắc và báo cáo.
- **Security architecture:** xác định yêu cầu kỹ thuật, threat model và mức bảo vệ cần thiết.
- **Cloud platform owner:** quản lý account, organization, guardrail, nền tảng dùng chung và nguồn dữ liệu cấu hình.
- **Workload/application owner:** chịu trách nhiệm cấu hình ứng dụng và tài nguyên thuộc workload.
- **Data owner:** xác định phân loại, quyền truy cập, lưu giữ và yêu cầu bảo vệ dữ liệu.
- **Control owner:** xác nhận mục tiêu, thiết kế, vận hành và evidence của control.
- **Risk owner:** đánh giá rủi ro còn lại, ưu tiên xử lý và đề xuất chấp nhận theo thẩm quyền.
- **DevOps/SRE:** duy trì IaC, pipeline, monitoring, remediation và khả năng khôi phục.
- **Vendor manager:** xác minh trách nhiệm cấu hình của nhà cung cấp và evidence liên quan.
- **Legal/Compliance:** xác định yêu cầu áp dụng và nghĩa vụ hợp đồng.
- **Change authority:** phê duyệt thay đổi cấu hình trọng yếu theo ma trận phân quyền.
- **Internal audit/assurance:** đánh giá độc lập phương pháp và bằng chứng theo phạm vi được giao.

Một finding có thể liên quan nhiều nhóm. Cần có một owner chịu trách nhiệm điều phối và xác định người thực hiện từng hành động; tránh để finding bị bỏ ngỏ vì các nhóm cho rằng cấu hình thuộc trách nhiệm của nhau.

## 21. Mẫu hồ sơ configuration compliance

YAML dưới đây minh họa cấu trúc baseline, kết quả kiểm tra và finding. Mã và giá trị chỉ phục vụ học tập.

~~~yaml
baseline:
  baseline_id: CLD-STORAGE-BASELINE
  title: Baseline bảo vệ storage dữ liệu khách hàng
  version: 1.2
  effective_date: 2026-12-01
  scope:
    cloud_accounts:
      - production-account
    environments:
      - production
    data_classifications:
      - confidential
      - restricted
  owner: Cloud security governance

rules:
  - rule_id: CFG-STO-001
    requirement: Public access phải bị chặn
    expected_state:
      public_access: false
    severity: Critical
    rationale: Ngăn truy cập dữ liệu từ đối tượng không được phép
    validation_method: Cloud control plane query
    mandatory: true

  - rule_id: CFG-STO-002
    requirement: Mã hóa khi lưu trữ phải được bật
    expected_state:
      encryption_enabled: true
    severity: High
    rationale: Bảo vệ dữ liệu lưu trữ
    validation_method: Storage configuration assessment
    mandatory: true

  - rule_id: CFG-STO-003
    requirement: Audit log phải được gửi đến kho log tập trung
    expected_state:
      audit_logging: enabled
      central_destination: configured
    severity: High
    rationale: Hỗ trợ phát hiện và truy vết truy cập
    validation_method: Configuration and delivery test
    mandatory: true

assessment:
  assessment_id: ASM-CLOUD-2026-12-01
  assessed_at: 2026-12-03T08:00:00Z
  source: Cloud posture scanner
  scope:
    accounts_assessed: 1
    regions_assessed: 3
    resources_discovered: 120
    resources_assessed: 116
  results:
    compliant: 108
    non_compliant: 8
    unknown: 4

findings:
  - finding_id: CFG-F-001
    rule_id: CFG-STO-001
    resource_id: storage-customer-export
    account: production-account
    region: region-a
    observed_state:
      public_access: true
    expected_state:
      public_access: false
    severity: Critical
    risk_id: RSK-CUSTOMER-DATA-EXPOSURE
    owner: Customer data platform team
    action: Restrict public access and verify data access history
    due_date: 2026-12-04
    status: Assigned
    evidence_refs:
      - EVD-CLOUD-CONFIG-001
      - EVD-STORAGE-AUDIT-001

exceptions:
  - exception_id: EXC-CFG-001
    rule_id: CFG-NET-004
    resource_id: legacy-integration
    reason: Technical dependency during migration
    compensating_controls:
      - Source network restriction
      - Enhanced network flow monitoring
    risk_owner: Platform service owner
    approver: Authorized risk approver
    expiry_date: 2027-01-15
    status: Approved

review:
  next_review_date: 2027-01-01
  triggers:
    - Baseline version change
    - New production account
    - New data classification
    - Critical cloud security incident
~~~

Hồ sơ thực tế cần dùng resource ID, account, region, timestamp, rule version và evidence reference từ hệ thống quản lý. Không đưa secret hoặc thông tin xác thực vào YAML. Trạng thái và số liệu trong ví dụ không phải kết quả đánh giá thực tế.

## 22. Sai lầm thường gặp khi quản lý configuration compliance

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một baseline cho mọi loại workload | Cấu hình không phù hợp hoặc bỏ sót yêu cầu riêng | Xây baseline theo dịch vụ, dữ liệu, môi trường và mức rủi ro |
| Không xác định phạm vi tài nguyên | Báo cáo thiếu account hoặc region | Duy trì inventory và đo asset coverage |
| Coi không có finding là compliant | Tài nguyên chưa quét bị hiểu nhầm là đạt | Tách Unknown, Not assessed và Error |
| Chỉ kiểm tra tại thời điểm triển khai | Drift xuất hiện sau đó không được phát hiện | Continuous monitoring theo mức rủi ro |
| Tin hoàn toàn vào điểm số công cụ | Finding sai hoặc thiếu ngữ cảnh dẫn đến quyết định sai | Xác minh tài sản, dữ liệu, quyền và risk scenario |
| Tự động sửa mọi finding | Có thể gây gián đoạn hoặc mất dữ liệu | Phân loại remediation, kiểm thử và có rollback |
| Không liên kết rule với risk và control | Không biết vì sao rule quan trọng | Gắn objective, risk, owner và evidence |
| Coi exception là compliant | Che giấu rủi ro còn tồn tại | Báo cáo exception riêng, có hạn và điều kiện |
| Baseline không có version | Không truy vết được kết luận theo thời điểm | Quản lý version, hiệu lực và lịch sử |
| Bỏ qua shared responsibility | Giả định vendor chịu trách nhiệm mọi lớp | Xác định control của vendor và customer |
| Không xác minh sau remediation | Finding được đóng khi cấu hình vẫn sai | Chạy lại rule và lưu bằng chứng |
| Chỉ báo cáo compliance rate | Che khuất Critical finding và unknown | Báo cáo coverage, severity, exception và trend |

## 23. Bài tập thực hành

Một tổ chức vận hành nền tảng xử lý hồ sơ khách hàng trên cloud. Baseline nội bộ yêu cầu storage dữ liệu nhạy cảm không được public, role quản trị phải dùng MFA, audit log control plane phải được gửi về hệ thống tập trung và tài khoản dịch vụ phải có owner. Công cụ posture management báo cáo:

- Một storage bucket production cho phép public access.
- Hai role quản trị chưa bật MFA.
- Một account chưa gửi audit log trong 36 giờ.
- Mười hai tài khoản dịch vụ không có owner tag.
- Một workload có ngoại lệ mở cổng mạng đến hết tháng nhưng chưa có bằng chứng giám sát.
- Một region mới chưa nằm trong phạm vi scanner.

Hãy thực hiện:

1. Xác định trạng thái compliant, non-compliant, unknown hoặc not assessed cho từng kết quả.
2. Phân loại mức độ ưu tiên dựa trên tài sản, dữ liệu và khả năng phơi lộ.
3. Liên kết từng finding với risk scenario và control objective.
4. Xác định bằng chứng cần thu thập để xác minh finding.
5. Đề xuất remediation, owner, due date và tiêu chí đóng.
6. Đánh giá ngoại lệ mở cổng mạng và xác định điều kiện cần bổ sung.
7. Xử lý account chưa được quét và tài khoản dịch vụ thiếu owner.
8. Đề xuất guardrail preventive và detective phù hợp.
9. Xây dựng dashboard báo cáo cho lãnh đạo.

**Gợi ý phân tích:** Storage public trên production có dữ liệu nhạy cảm cần được xác minh và giảm phơi lộ ngay; kiểm tra access policy và log để xác định có truy cập không mong muốn hay không. Role quản trị thiếu MFA cần xác định quyền thực tế và áp dụng xác thực tăng cường hoặc giới hạn truy cập trong thời gian xử lý. Account không gửi log phải được coi là unknown về khả năng giám sát cho đến khi xác minh; cần khôi phục luồng log và kiểm tra sự kiện trong khoảng trống. Tài khoản dịch vụ thiếu owner cần xác định ứng dụng phụ thuộc, không xóa hàng loạt khi chưa hiểu tác động. Ngoại lệ mạng phải có phạm vi, owner, giám sát và ngày hết hạn; nếu thiếu bằng chứng, cần xem xét lại phê duyệt. Region chưa được scanner bao phủ là not assessed, không phải compliant. Sau remediation, chạy lại rule, xác minh evidence và cập nhật risk register.

## 24. Checklist trước khi kết luận configuration compliance

- [ ] Baseline có mã, phiên bản, owner và ngày hiệu lực.
- [ ] Nguồn yêu cầu và applicability được xác định.
- [ ] Scope account, region, resource, workload và môi trường rõ ràng.
- [ ] Inventory có owner, dữ liệu và mức độ trọng yếu.
- [ ] Rule có expected state, rationale, severity và cách kiểm tra.
- [ ] Nguồn observed state đủ quyền, độ mới và độ bao phủ.
- [ ] Compliant, Non-compliant, Unknown, Not assessed và Error được phân biệt.
- [ ] Finding được xác minh theo tài sản và risk scenario.
- [ ] Shared responsibility được làm rõ.
- [ ] Exception có lý do, phạm vi, biện pháp bù trừ, owner và ngày hết hạn.
- [ ] Remediation được thực hiện qua quy trình thay đổi phù hợp.
- [ ] Finding chỉ được đóng sau khi kiểm tra lại và lưu evidence.
- [ ] Baseline và policy-as-code được version control và phê duyệt.
- [ ] Báo cáo có coverage, severity, unknown, exception và xu hướng.
- [ ] Có lịch rà soát và sự kiện kích hoạt cập nhật baseline.

## 25. Kết luận

Configuration compliance giúp tổ chức xác định và duy trì cấu hình cloud, platform theo baseline đã được phê duyệt. Một chương trình hiệu quả cần có yêu cầu cụ thể, inventory đầy đủ, rule có thể kiểm tra, nguồn observed state đáng tin cậy, guardrail phù hợp và quy trình xử lý drift có owner. Kết quả cần phân biệt trạng thái compliant với unknown, ngoại lệ và phần chưa đánh giá; finding phải được liên kết với risk, control, hành động và bằng chứng xác minh. Khi baseline được quản lý phiên bản, giám sát được duy trì và thay đổi được kiểm soát, tổ chức có thể giảm sai lệch cấu hình, hiểu rõ rủi ro còn lại và chứng minh trạng thái quản trị cloud một cách có thể truy vết.
