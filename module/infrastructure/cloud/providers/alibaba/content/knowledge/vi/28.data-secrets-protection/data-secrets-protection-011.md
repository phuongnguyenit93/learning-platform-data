# Rà soát cấu hình, lưu bằng chứng và đối chiếu yêu cầu tuân thủ

> **Chương:** Bảo vệ dữ liệu và bí mật  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Thiết kế và vận hành ứng dụng trên Alibaba Cloud qua tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Ví dụ trong bài là ứng dụng Java/Spring Boot chạy trên Container Service for Kubernetes (ACK), lưu đơn hàng trong ApsaraDB RDS, hóa đơn trên OSS và sử dụng KMS/Secrets Manager để bảo vệ bí mật.

## 1. Bài toán: cấu hình được khai báo chưa chắc là cấu hình đang chạy

Một nhóm phát triển cho rằng bucket OSS chứa hóa đơn đã ở chế độ private vì Terraform/ROS mô tả như vậy. Tuy nhiên, một quản trị viên vừa đổi bucket policy trực tiếp trên console, hoặc một object cụ thể có quyền đọc công khai. Tương tự, tài khoản ứng dụng được mô tả là chỉ đọc RDS nhưng bản credential đang chạy trong Pod lại dùng tài khoản có quyền thay đổi schema.

Khi có đợt kiểm tra bảo mật hoặc đánh giá tuân thủ, câu trả lời **“chúng tôi đã cấu hình an toàn”** không đủ. Người kiểm tra cần biết:

1. **Yêu cầu nào** áp dụng cho dữ liệu, dịch vụ và môi trường này?
2. **Control nào** được thiết kế để đáp ứng yêu cầu?
3. **Cấu hình thực tế nào** đã được kiểm tra, tại tài khoản, region, resource và thời điểm nào?
4. **Bằng chứng nào** chứng minh control thực sự đang hoạt động?
5. **Ai đã kiểm tra**, phát hiện sai lệch gì, khắc phục ra sao và lần kiểm tra lại cho kết quả gì?
6. **Ai chịu trách nhiệm** nếu control chưa đạt hoặc có ngoại lệ được chấp thuận?

Bài học **“Rà soát cấu hình, lưu bằng chứng và đối chiếu yêu cầu tuân thủ”** giúp xây dựng một quy trình có thể thực hiện nhiều lần và có thể kiểm toán. Phạm vi của module **CLOUD_PROVIDERS_ALIBABA** là hạ tầng và ứng dụng trên Alibaba Cloud; vì vậy các ví dụ chú trọng quyền truy cập dữ liệu, mã hóa, secrets, mạng, sao lưu, audit và dịch vụ managed cloud.

Sau bài học, bạn có thể:

- Tổ chức một cuộc rà soát dựa trên **tài sản → dữ liệu → yêu cầu → control → phép kiểm tra → bằng chứng → kết luận**.
- Kiểm tra khác biệt giữa cấu hình mong muốn trong IaC và trạng thái vận hành thực tế trên Alibaba Cloud.
- Xây dựng ma trận yêu cầu–kiểm soát–bằng chứng cho RAM, KMS, OSS, RDS, ACK và log/audit.
- Lưu bằng chứng có metadata, toàn vẹn, giới hạn quyền đọc và thời hạn lưu phù hợp.
- Phân biệt **compliant theo một rule**, **đạt một control**, và **đáp ứng toàn bộ nghĩa vụ tuân thủ**.
- Xử lý drift, phát hiện, ngoại lệ, kiểm tra lại và tái đánh giá sau thay đổi.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Requirement** | Điều kiện phải đáp ứng từ chính sách, hợp đồng, tiêu chuẩn hoặc quy định áp dụng | Hóa đơn chứa dữ liệu cá nhân phải được hạn chế truy cập |
| **Control** | Biện pháp quản lý/kỹ thuật được chọn để đáp ứng requirement | OSS private, phân quyền RAM, kiểm tra quyền cấp signed URL |
| **Configuration** | Thiết lập hiện tại của resource hoặc ứng dụng | Block Public Access, bucket policy, KMS key, RDS whitelist |
| **Test / Assessment** | Phép kiểm tra có tiêu chí pass/fail | Thử người dùng B tải hóa đơn của A phải bị từ chối |
| **Evidence** | Dữ liệu chứng minh phép kiểm tra tại phạm vi và thời điểm cụ thể | JSON cấu hình đã che thông tin nhạy cảm, kết quả test, log audit |
| **Finding** | Sai lệch so với control/requirement | Tài khoản DB dùng quyền DDL không cần thiết |
| **Exception** | Chấp thuận rủi ro có thẩm quyền, phạm vi và thời hạn | Chưa áp dụng mã hóa bổ sung cho một dữ liệu không nhạy cảm theo chính sách |
| **Remediation** | Hành động sửa phát hiện | Thu hẹp RAM policy, đưa secret vào KMS |
| **Retest** | Đánh giá lại sau thay đổi | Kiểm tra policy thực tế và thử thao tác bị từ chối |
| **Attestation** | Xác nhận của người chịu trách nhiệm về điều đã đánh giá | Chủ sở hữu hệ thống xác nhận evidence pack và rủi ro tồn dư |

**Sự khác biệt quan trọng:** một rule của Cloud Config hiển thị **COMPLIANT** chỉ cho biết resource thỏa logic của rule tại thời điểm đánh giá đó. Nó không tự chứng minh API không có lỗi truy cập chéo tenant, secrets không từng bị lộ, hoặc toàn bộ hệ thống đáp ứng ISO 27001, PCI DSS hay yêu cầu pháp luật.

Một control có thể cần **nhiều bằng chứng**: bucket private là một phần; service cấp URL tải hóa đơn vẫn cần kiểm tra quyền người dùng. Một evidence có thể hỗ trợ **nhiều yêu cầu**; nhưng không được tái sử dụng tùy tiện nếu phạm vi và thời gian không phù hợp.

## 3. Kiến trúc mẫu và ranh giới cuộc rà soát

Giả định hệ thống có luồng:

~~~mermaid
flowchart LR
    U["Khách hàng"] -->|"HTTPS"| ALB["ALB / Ingress"]
    ALB --> APP["ACK: Java checkout-api"]
    APP -->|"TLS + DB account"| RDS[("RDS đơn hàng")]
    APP -->|"STS / RAM role"| OSS[("OSS hóa đơn private")]
    APP -->|"Quyền hạn chế"| KMS["KMS / Secrets Manager"]
    CI["CI/CD + ACR"] --> APP
    AUD["ActionTrail + Cloud Config"] --> EV["SLS/OSS Evidence Store"]
    APP --> LOG["SLS application logs"]
    REV["Reviewer"] -->|"Read-only, audit"| EV
~~~

Một bảng scope tối thiểu:

| Asset | Dữ liệu | Môi trường | Owner | Mức ảnh hưởng |
|---|---|---|---|---|
| checkout-api | Định danh và trạng thái đơn | ACK production | Checkout team | Cao |
| invoice-bucket | Hóa đơn, có thể chứa dữ liệu cá nhân | OSS production | Billing team | Rất cao |
| orders-db | Đơn hàng và dữ liệu khách | RDS production | DBA/Data owner | Rất cao |
| service role | Quyền truy cập dữ liệu và secret | RAM/ACK production | Platform team | Cao |
| app-secret | Credential hoặc API key cần bảo vệ | KMS/Secrets Manager | Security/Platform | Cao |
| audit project | Lịch sử thay đổi và log phục vụ điều tra | ActionTrail/SLS | Security Operations | Cao |
| pipeline | Build/deploy và quyền sửa cấu hình | CI/CD, ACR | DevOps | Cao |

Phạm vi đánh giá phải ghi **Alibaba Cloud account**, **region**, **VPC**, **cluster/namespace**, **resource ID**, **deployment version/image digest**, **data owner** và khoảng thời gian. Mọi tài khoản/subaccount và region liên quan cần được liệt kê; resource tồn tại ở region phụ hoặc môi trường disaster recovery không tự nằm trong phạm vi nếu chưa được khai báo.

### 3.1. Phân loại dữ liệu trước khi chọn control

Một mô hình phân loại nội bộ minh họa:

- **Public:** dữ liệu công khai theo thiết kế, đã được phê duyệt.
- **Internal:** cấu hình, tài liệu vận hành và dữ liệu phục vụ nhân viên, không dành cho Internet.
- **Confidential:** danh tính người dùng, hợp đồng, hóa đơn, số điện thoại, dữ liệu giao dịch.
- **Restricted:** secrets, private keys, khóa mã hóa, dữ liệu chịu yêu cầu pháp lý/kinh doanh đặc biệt.

Từng tổ chức cần định nghĩa mức phân loại theo chính sách của mình. Một bucket “không chứa PII” không mặc nhiên được phép public: còn phải xem dữ liệu kinh doanh, khả năng suy luận, metadata, quyền sở hữu và yêu cầu hợp đồng.

### 3.2. Dòng đời dữ liệu cần được kiểm tra

~~~mermaid
flowchart LR
    C["Thu thập"] --> T["Truyền"]
    T --> S["Lưu trữ"]
    S --> P["Xử lý / chia sẻ"]
    P --> A["Lưu trữ dài hạn"]
    A --> D["Xóa / hết hạn"]
    S --> B["Backup / DR"]
    B --> X["Phục hồi có kiểm soát"]
    X --> S
~~~

Rà soát chỉ tập trung vào encryption at rest sẽ bỏ sót nhiều điểm: bản sao dữ liệu trong log, dữ liệu truyền tới webhook, file backup tồn tại quá hạn, môi trường thử nghiệm dùng dữ liệu thật, hoặc quyền truy cập dữ liệu đã nghỉ việc.

## 4. Quy trình rà soát tám bước có thể lặp lại

~~~mermaid
flowchart TD
    A["1. Xác định phạm vi và yêu cầu"] --> B["2. Lập catalog controls và chủ sở hữu"]
    B --> C["3. Lấy baseline / trạng thái mong muốn"]
    C --> D["4. Thu trạng thái thực tế bằng quyền read-only"]
    D --> E["5. Kiểm tra và thu bằng chứng"]
    E --> F{"Control đạt?"}
    F -- "Không / thiếu dữ liệu" --> G["6. Ghi finding và xử lý"]
    G --> E
    F -- "Đạt" --> H["7. Đối chiếu requirements, review bằng chứng"]
    H --> I["8. Phê duyệt và giám sát drift"]
    I --> D
~~~

**Bước 1 – Scope và nguồn nghĩa vụ:** xác định hệ thống, loại dữ liệu, region, người sở hữu dữ liệu, phiên bản release và các yêu cầu đang áp dụng. Không mặc định một bộ tiêu chuẩn quốc tế áp dụng cho mọi sản phẩm.

**Bước 2 – Control catalog:** mỗi yêu cầu gắn với ID control, mục tiêu, tài sản, phương pháp test, tần suất, owner và điều kiện pass/fail.

**Bước 3 – Baseline:** lấy IaC, policy chuẩn, kiến trúc được phê duyệt và danh sách thay đổi dự kiến. Đây là nguồn mô tả “mong muốn”, chưa phải bằng chứng về trạng thái thật.

**Bước 4 – Actual state:** kiểm tra cấu hình từ các API/console Alibaba Cloud, Kubernetes API, hệ thống DB hoặc nguồn quan sát có thẩm quyền. Dùng tài khoản chỉ đọc khi có thể.

**Bước 5 – Evidence capture:** lưu kết quả cùng timestamp UTC, resource identity, công cụ/phiên bản, người thu, phương pháp, kết luận và checksum. Với control hành vi, cần negative test hoặc kiểm tra thực thi, không chỉ chụp màn hình cài đặt.

**Bước 6 – Remediation:** ghi finding, tác động, owner, mức ưu tiên, ticket, phương án khắc phục, thời hạn và retest. Không sửa lén trong lúc chỉ làm nhiệm vụ đánh giá.

**Bước 7 – Mapping và review:** đánh giá evidence có thực sự chứng minh requirement đúng phạm vi, đủ mới và đầy đủ không. Phân biệt PASS, FAIL, NEEDS_REVIEW và NOT_APPLICABLE.

**Bước 8 – Decision và continuous monitoring:** chủ sở hữu có thẩm quyền ký kết luận theo phạm vi, đồng thời thiết lập đánh giá định kỳ hoặc theo sự kiện thay đổi. Điểm PASS hôm qua không bảo đảm hôm nay vẫn PASS.

## 5. Xây ma trận Requirement–Control–Test–Evidence

Dưới đây là mẫu các control nội bộ; ID minh họa được tạo cho bài học và không phải ID tiêu chuẩn bắt buộc của Alibaba Cloud.

| Control ID | Yêu cầu kiểm soát | Resource | Kiểm tra | Bằng chứng |
|---|---|---|---|---|
| DP-01 | Dữ liệu nhạy cảm không public | OSS invoice bucket | Block Public Access, ACL/policy, thử anonymous access | Snapshot policy + negative test |
| DP-02 | Truy cập theo người sở hữu | API hóa đơn | Test user A/B, tenant authorization | Kết quả integration/security test |
| DP-03 | Dữ liệu mã hóa khi lưu | OSS/RDS | Kiểm tra encryption settings và key mapping | Config export + key metadata |
| DP-04 | Đường truyền được bảo vệ | ALB/API/DB | TLS listener, client config, test TLS | Listener settings + test handshake |
| DP-05 | Workload có quyền tối thiểu | RAM/ACK | Effective permissions + negative permission test | Policy snapshot + kết quả deny |
| DP-06 | Secrets không ở source/image | CI/CD, ACK, KMS | Secret scan, workload config, rotation test | Scan report + secret reference |
| DP-07 | Có audit thao tác quản trị | ActionTrail/SLS | Kiểm tra trail, delivery và một sự kiện thử | Trail config + log event ID |
| DP-08 | Có thể khôi phục dữ liệu | RDS/OSS | Backup policy và restore diễn tập | Report restore, RPO/RTO đo được |
| DP-09 | Có kiểm soát retention/xóa | RDS/OSS/SLS/backup | So chính sách và vòng đời dữ liệu | Lifecycle + test/record xóa |
| DP-10 | Phát hiện cấu hình sai lệch | Cloud Config/alert | Rule coverage và event drift thử | Rule state, evaluation, alert test |

### 5.1. Một finding không đồng nghĩa một vi phạm tiêu chuẩn

Ví dụ DP-01 FAIL vì bucket chứa hóa đơn đang public. Điều này cho thấy control truy cập bị phá vỡ và có khả năng lộ dữ liệu. Reviewer phải xác định **nghĩa vụ cụ thể**, phạm vi dữ liệu bị ảnh hưởng, thời điểm và đường truy cập trước khi kết luận về tuân thủ hợp đồng hoặc pháp luật. Một phát hiện cloud configuration không tự xác định liệu có sự cố rò rỉ thực tế hay không; cần điều tra logs và tác động.

### 5.2. Kiểm tra tính đầy đủ của coverage

Nếu chương trình yêu cầu bảo vệ dữ liệu **lúc lưu, khi truyền và lúc xóa**, ba trạng thái mã hóa, TLS và lifecycle đều cần bằng chứng tương ứng. Không được lấy một ảnh chụp KMS encryption setting rồi tuyên bố đã đáp ứng cả yêu cầu xóa dữ liệu hoặc kiểm soát truy cập.

Một yêu cầu có thể do nhiều đội cùng chịu trách nhiệm: data owner định nghĩa retention, platform triển khai lifecycle, security giám sát, engineering xử lý bản sao trong app và logs.

## 6. Kiểm tra cấu hình tài khoản, RAM và quyền thực tế

### 6.1. Danh tính nào đang có quyền?

Danh sách phải bao gồm RAM users, roles, trust policies, workload identity, ServiceAccounts trên ACK, identity của CI/CD và quyền grant của các resource. Chỉ kiểm tra tên policy là không đủ vì quyền hiệu lực có thể đến từ nhiều policy, trust relationships, conditions và resource policy.

Các câu hỏi quan trọng:

- Quản trị viên có sử dụng MFA/SSO theo chính sách và không dùng tài khoản chính cho công việc hằng ngày?
- Có AccessKey dài hạn không cần thiết hoặc credential không còn owner?
- Ứng dụng đọc OSS/RDS có được phép sửa bucket policy, xóa KMS key hay tạo RAM user?
- CI/CD có thể sửa ActionTrail, thay Cloud Config rule hoặc xóa log bằng quyền triển khai bình thường?
- Trust policy có cho phép principal ngoài phạm vi assume role?
- Quyền có được giới hạn theo resource ARN, prefix/object, điều kiện và môi trường tương ứng?

### 6.2. Prefer credential tạm thời khi có hỗ trợ

Trên ECS có thể dùng instance RAM role; trên ACK có thể dùng cơ chế workload identity/role phù hợp phiên bản cluster, ví dụ RRSA trong những cấu hình hỗ trợ. Tùy dịch vụ tích hợp, ứng dụng nhận credential tạm thời qua STS và SDK provider thay vì hard-code AccessKey trong image.

**Không đánh đồng** RAM role với Kubernetes RBAC. RAM quyết định quyền sử dụng API tài nguyên Alibaba Cloud; Kubernetes RBAC quyết định thao tác với Kubernetes API. Một Pod có thể không được đọc Kubernetes Secret nhưng vẫn có quyền OSS quá rộng qua RAM, hoặc ngược lại.

### 6.3. Negative permission test

Với identity thử nghiệm đại diện checkout-api:

1. Thử đọc đúng prefix hóa đơn được cấp quyền → **được phép**.
2. Thử đọc object của tenant/ứng dụng khác → **bị từ chối**, nếu policy thiết kế để cô lập chúng.
3. Thử cập nhật bucket policy → **bị từ chối**.
4. Thử liệt kê/xóa KMS key ngoài phạm vi → **bị từ chối**.
5. Kiểm tra log và tài liệu kết quả không chứa credential.

Chạy phép thử trong môi trường được phép và bằng resource test, không thực hiện thử quyền bằng cách thao tác phá hủy dữ liệu production. Nếu API chỉ cần đọc quyền, không gửi lệnh xóa thật để chứng minh một quyền từ chối; dùng policy simulation hoặc resource an toàn theo chính sách của tổ chức khi phù hợp.

## 7. Kiểm tra OSS và đường đi tới dữ liệu

### 7.1. Không chỉ xem một cờ “Private”

Với bucket hóa đơn, rà soát:

- **Block Public Access** ở các phạm vi được hỗ trợ và trạng thái thực tế của bucket.
- Bucket policy, bucket/object ACL, access point policy hoặc các cơ chế cấp quyền liên quan.
- RAM users/roles nào có GetObject, PutObject, DeleteObject, ListObjects và quyền thay chính sách.
- Ứng dụng có cấp signed URL sau khi kiểm tra ownership/tenant chưa.
- Đường truy cập OSS qua Internet, VPC endpoint hoặc kênh nội bộ có đúng thiết kế.
- Server-side encryption (ví dụ SSE-KMS khi yêu cầu), quyền với key và cách xoay vòng.
- Bucket versioning, retention, lifecycle, cross-region replication và backup nếu thuộc yêu cầu.
- Access logs/audit cần thiết để xác minh ai đã truy cập hoặc thay cấu hình.

**Điểm dễ bị bỏ sót:** bucket private không ngăn lỗi API cấp signed URL cho người không có quyền. Control cần cả kiểm tra chính sách ở storage và negative test của ứng dụng.

### 7.2. Mẫu test chéo người dùng

~~~text
Dữ liệu thử:
  userA sở hữu invoice-A
  userB sở hữu invoice-B

Kịch bản 1: userA lấy invoice-A
  Kỳ vọng: trả dữ liệu/URL hợp lệ trong thời hạn thiết kế

Kịch bản 2: userB yêu cầu invoice-A
  Kỳ vọng: 403 hoặc 404 an toàn, không cấp URL truy cập invoice-A

Kịch bản 3: request không có token
  Kỳ vọng: từ chối, không trả dữ liệu nhạy cảm

Kịch bản 4: URL đã quá hạn
  Kỳ vọng: không còn truy cập hợp lệ
~~~

Lưu test results, ID của tài nguyên **test**, status code và timestamp. Không lưu nguyên hóa đơn của khách hàng thật trong evidence pack.

### 7.3. Kết luận DP-01 theo hai lớp

Một báo cáo đầy đủ nên có:

- **Storage-level:** policy/ACL/private/public access controls → PASS/FAIL.
- **Application-level:** ownership, URL issuance, token/expiry → PASS/FAIL.
- **Residual risk:** nếu một lớp có vấn đề, tác động và biện pháp khắc phục.
- **Time and scope:** bucket ID, region, release version, người kiểm tra và thời điểm.

Kết quả không thể chỉ là “OSS encrypted: YES”; mã hóa và phân quyền là các control khác nhau.

## 8. Rà soát RDS, mã hóa, backup và dữ liệu sao chép

### 8.1. RDS access và cấu hình bảo vệ

Với instance chứa đơn hàng, kiểm tra:

| Control | Phương pháp xác minh | Lưu ý |
|---|---|---|
| Không mở ngoài ý muốn | Endpoint, whitelist/security access, VPC route | Endpoint private không tự loại mọi rủi ro lateral movement |
| Least privilege DB | Users/grants và quyền theo schema | App không dùng root/admin cho CRUD |
| TLS in transit | Client config và certificate validation | Không tắt xác minh TLS để chạy nhanh |
| Encryption at rest | Trạng thái mã hóa và key mapping | Cơ chế, edition và quyền key tùy dịch vụ |
| Credential management | KMS/Secrets Manager, rotation, owner | Secret không nằm trong source, logs hoặc image |
| Backup retention | Chính sách backup, retention, phạm vi | Có backup chưa có nghĩa đã restore được |
| Restore capability | Diễn tập restore vào nơi cô lập | Đo RPO/RTO và kiểm tra dữ liệu |
| Audit logging | Loại sự kiện, retention, người xem | Không mặc định mọi câu SQL được ghi |

Việc backup/xóa phải nhất quán với chính sách lưu dữ liệu, bản sao snapshot, replica và DR. Xóa bản ghi chính không đảm bảo ngay lập tức mọi backup đã không còn dữ liệu; cần xác định thời hạn và cơ chế thực hiện dựa trên dịch vụ và quy định áp dụng.

### 8.2. Bằng chứng restore đáng tin cậy

Một bằng chứng restore không chỉ gồm ảnh “Backup successful”. Cần có:

- Restore job ID, nguồn backup, thời điểm backup, loại instance đích.
- Thời gian bắt đầu/kết thúc; **RTO thực đo**.
- Điểm phục hồi dữ liệu gần nhất so với yêu cầu; **RPO thực đo**.
- Test tính toàn vẹn: số lượng bản ghi, checksum hoặc business reconciliation trên dữ liệu test.
- Ghi nhận cấu hình mạng/quyền truy cập của bản restore và cách dọn tài nguyên lab an toàn.
- Giới hạn: nếu chỉ thử một loại restore, không kết luận mọi kịch bản DR đều được kiểm chứng.

Không phục hồi vào DB production đang vận hành để thử nghiệm. Dùng instance/test environment độc lập với dữ liệu được phép.

## 9. Rà soát KMS, secrets và vòng đời credential

### 9.1. Kiểm tra secrets từ nguồn đến nơi sử dụng

Một secret có thể xuất hiện ở nhiều vị trí: CI/CD variable, KMS Secrets Manager, Kubernetes Secret, env trong Pod, JVM heap, application log, heap dump, backup hoặc developer laptop. Rà soát phải xem toàn bộ đường đi:

~~~mermaid
flowchart LR
    H["Tạo secret"] --> K["Lưu tại KMS/Secrets Manager"]
    K --> R["Cấp quyền RAM / identity"]
    R --> W["Workload lấy secret"]
    W --> U["Sử dụng ngắn hạn trong ứng dụng"]
    K --> ROT["Rotation / revoke"]
    W --> A["Log/audit đã lọc thông tin nhạy cảm"]
    ROT --> V["Verify dùng credential mới"]
~~~

Một checklist quan trọng:

1. Có owner của secret, mục đích sử dụng và thời gian/điều kiện rotation.
2. Quyền đọc/decrypt/rotate được chia tách theo nhu cầu; key administrator không tự động có mọi quyền đọc dữ liệu.
3. Secrets không xuất hiện trong Git, image layer, CI logs, command history hay application exception.
4. Workload nhận credential qua identity phù hợp và có thể thu hồi quyền.
5. Có thể rotation mà không gián đoạn lâu quá mức SLO; đã thử khả năng rollback trong lab.
6. Khi credential bị lộ, có thể vô hiệu hóa/thu hồi và xác định phạm vi sử dụng từ audit.
7. Backup của secret hoặc key material được quản lý theo trách nhiệm khôi phục.

**Kubernetes Secret** có cấu trúc lưu trữ riêng, nhưng không tự đồng nghĩa với encrypted secret manager. Phải kiểm tra Kubernetes RBAC, cơ chế encryption at rest của cluster, quyền node và quy trình đồng bộ secret nếu dùng CSI/External Secrets.

### 9.2. Thử rotation an toàn

~~~text
Trước thử:
  App sử dụng secret version N, health và nghiệp vụ tốt

Thực hiện trong lab:
  1. Tạo secret version N+1 theo quy trình
  2. Cấp quyền version mới cho workload phù hợp
  3. Cập nhật/reload app và xác minh kết nối được
  4. Thu hồi version N theo cửa sổ chuyển đổi
  5. Chứng minh credential cũ không còn dùng được
  6. Kiểm tra logs không chứa giá trị của N hoặc N+1

Bằng chứng:
  secret metadata (không có value), change ID, test result,
  event audit và timestamp UTC
~~~

Không chụp màn hình trường plaintext secret hoặc đính kèm file export chứa key vào hồ sơ tuân thủ.

## 10. Rà soát ACK, network và các bản sao dữ liệu phụ

Dữ liệu có thể bị lộ qua đường mạng hoặc quyền workload dù OSS/RDS đã bảo vệ:

- ACK: namespace/RBAC, ServiceAccount, token mount, Pod securityContext, secret mounts, quyền node và NetworkPolicy.
- VPC: Security Group, route, egress/NAT, public IP, các kết nối cross-VPC và quyền truy cập database.
- ALB/Ingress: TLS certificate, routing, header, rate control/WAF nếu yêu cầu, cổng origin không mở vượt thiết kế.
- ECS: SSH/RDP, instance role, file trên đĩa, log và snapshot.
- Serverless/Function Compute: execution role, env secrets, event trigger permissions và dữ liệu trong logs.
- Messaging: topic/queue ACL, DLQ, retention, payload chứa dữ liệu nhạy cảm, quyền subscriber.
- Observability: SLS logs, traces và metrics không chứa secret, raw token, email/ID nhạy cảm vượt nhu cầu.

### 10.1. Kiểm tra Kubernetes với quyền read-only

Các lệnh sau phục vụ **quan sát tài nguyên trong namespace được cấp phép**, không thay đổi cluster:

~~~bash
kubectl config current-context
kubectl -n production get deployments
kubectl -n production get serviceaccounts
kubectl -n production get roles,rolebindings
kubectl -n production get networkpolicies
kubectl -n production get pods -o wide
kubectl -n production auth can-i get secrets --as=system:serviceaccount:production:checkout-api
~~~

Dòng cuối minh họa truy vấn quyền hiệu lực của ServiceAccount, nhưng việc impersonation **--as** đòi quyền impersonate từ người chạy; lỗi **Forbidden** có thể do người đánh giá không được impersonate, không chứng minh ServiceAccount có/không có quyền. Khi đó nhờ quản trị viên được cấp phép kiểm tra theo phương pháp tương đương.

**Không xuất Kubernetes Secret bằng lệnh get secret -o yaml vào bằng chứng chia sẻ.** Ngay cả khi dữ liệu trong trường data được base64, nó vẫn có thể giải mã được. Với deployment YAML, cần redaction cho inline env vars/arguments nếu chứa secrets.

### 10.2. Kiểm tra policy bằng hành vi

Một NetworkPolicy “deny-all” được khai báo chưa chắc được thực thi nếu CNI/cluster không hỗ trợ policy theo cách dự kiến. Khi thích hợp, dùng Pod test hợp lệ để xác minh:

- Checkout Pod kết nối được RDS/OSS/service cần thiết.
- Pod không thuộc allowlist không thể truy cập endpoint nội bộ nhạy cảm.
- Egress tới địa chỉ ngoài phạm vi bị chặn theo chính sách.
- Sự thay đổi không làm mất DNS, health probes, metrics hoặc dịch vụ thiết yếu.

Kết quả test cần ghi **nguồn, đích, namespace, thời điểm, expected/actual**, đồng thời tránh kiểm thử gây gián đoạn mạng production.

## 11. Dùng các dịch vụ Alibaba Cloud để thu evidence

### 11.1. Cloud Config: đánh giá cấu hình

**Alibaba Cloud Cloud Config** có thể khám phá tài nguyên, ghi nhận thay đổi và đánh giá theo quy tắc được hỗ trợ hoặc quy tắc tùy chỉnh phù hợp. Nó giúp kiểm tra có hệ thống và phát hiện drift.

Lưu tối thiểu:

- Rule ID/phiên bản và logic hoặc tham chiếu đến logic kiểm tra.
- Resource ID/type/region/account và thời gian evaluation.
- Trạng thái COMPLIANT, NON_COMPLIANT, NOT_APPLICABLE hoặc trạng thái mà rule trả về.
- Thông tin remediation và lần đánh giá lại sau sửa.
- Coverage: các resource nào **không được rule đánh giá**, các account/region bị thiếu.
- Quyền truy cập và cách xuất dữ liệu từ nguồn có thẩm quyền.

**Không coi NOT_APPLICABLE như PASS.** Nếu một bucket chứa dữ liệu nhạy cảm nhưng rule không áp dụng vì kiểu resource hoặc scope sai, cần sửa coverage chứ không tuyên bố đạt.

### 11.2. ActionTrail: lịch sử thao tác

**ActionTrail** hỗ trợ theo dõi sự kiện thao tác Alibaba Cloud control plane theo phạm vi dịch vụ và loại event được hỗ trợ, cùng khả năng thiết lập trail để delivery tới nơi lưu trữ như SLS/OSS. Để làm bằng chứng, kiểm tra:

- Trail được bật ở đúng phạm vi tài khoản/region/sự kiện.
- Loại event cần điều tra có thực sự được ghi; không giả định tất cả object read/SQL/data-plane actions đều xuất hiện mặc định.
- Event được delivery tới nơi lưu có quyền đọc/ghi giới hạn và retention thích hợp.
- Ai có thể dừng trail, đổi retention, sửa policy hoặc xóa log.
- Độ trễ ingestion, khả năng tra cứu và các khoảng thời gian thiếu sự kiện.

Ví dụ phát hiện IAM policy bị đổi: ActionTrail giúp xác minh actor, action, event time, resource và request ID; Cloud Config giúp đánh giá cấu hình mới có vi phạm rule hay không. Hai nguồn cùng bổ sung nhưng không thay thế nhau.

### 11.3. Security Center: findings có phạm vi

**Security Center** có thể bổ sung lỗ hổng, baseline và tín hiệu bảo vệ workload theo dịch vụ/gói đã bật. Báo cáo scan phải gắn với **asset ID, thời điểm, phiên bản, coverage**. Không có lỗ hổng được báo không chứng minh mã ứng dụng không có lỗi BOLA/IDOR hoặc quyền OSS đã được thiết kế đúng.

### 11.4. SLS: bảo quản logs và báo cáo

**Simple Log Service (SLS)** thường được dùng để thu thập, lập chỉ mục và phân tích logs; có thể hỗ trợ các tập dữ liệu audit/evidence theo kiến trúc. Khi dùng SLS hoặc OSS làm evidence store:

- Tạo project/logstore/bucket với owner, region và chính sách lưu rõ ràng.
- Phân quyền người ghi, người đọc và người kiểm tra; tránh một tài khoản vừa có quyền thay/sửa/xóa bằng chứng vừa phê duyệt.
- Xác định index và query cần thiết; hạn chế dữ liệu nhạy cảm/PII được lập chỉ mục.
- Xem xét retention, legal hold/WORM hoặc cơ chế bảo vệ bất biến **nếu dịch vụ và chính sách áp dụng hỗ trợ**.
- Kiểm tra được event bị thiếu, collector lỗi, pipeline backlog hoặc việc thay đổi cấu hình logging.
- Kế hoạch xuất bản sao để audit bên ngoài phải che các trường không được chia sẻ.

### 11.5. Không phụ thuộc hoàn toàn vào screenshot

Ảnh giao diện giúp người review nhanh, nhưng khó chứng minh chính xác resource và logic so với JSON export hoặc API response. Tốt nhất là kết hợp **machine-readable export đã lọc**, **test results**, **link vào nguồn quản lý**, **metadata kiểm chứng** và một screenshot minh họa nếu thật sự cần.

## 12. Lưu bằng chứng sao cho có thể kiểm chứng và không lộ dữ liệu

### 12.1. Metadata tối thiểu cho một evidence record

Một record có thể dùng các trường:

| Trường | Ý nghĩa |
|---|---|
| evidenceId | Định danh duy nhất của bằng chứng |
| controlId/requirementId | Control và requirement được hỗ trợ |
| sourceSystem | Cloud Config, ActionTrail, OSS API, RDS API, test tool... |
| accountIdAlias/region | Tài khoản và region theo định danh được phép chia sẻ |
| resourceIdAlias | Resource được kiểm tra, được pseudonymize khi cần |
| collectedAtUtc | Thời điểm thu, UTC |
| collectorIdentity | Người hoặc service principal thu thập |
| method/toolVersion | Cách lấy dữ liệu và phiên bản công cụ |
| expected/actual | Điều kiện cần và thực tế quan sát |
| status | PASS, FAIL, NEEDS_REVIEW, NOT_APPLICABLE |
| contentHash | SHA-256 của artifact evidence **sau redaction** |
| storageLocation | Đường dẫn kho bằng chứng có kiểm soát |
| expiry/nextReview | Khi bằng chứng cần được đánh giá lại |
| reviewer/approval | Người kiểm tra độc lập và quyết định |

Ví dụ YAML **chỉ dùng dữ liệu giả**, mô tả evidence metadata:

~~~yaml
evidenceId: EVD-OSS-20261129-0007
controlId: DP-01
requirementIds:
  - REQ-DATA-ACCESS-01
system: checkout-production
sourceSystem: OSS-configuration-and-negative-test
accountAlias: prod-account-A
region: ap-southeast-1
resourceAlias: invoice-bucket-prod
collectedAtUtc: "2026-11-29T06:30:00Z"
collector: security-review-readonly-role
method: export-config-plus-authorized-test
expected: private-bucket-and-cross-tenant-denied
actual: private-bucket-and-cross-tenant-denied
status: PASS
artifact:
  location: evidence://restricted/2026-11/DP-01/evidence.json
  sha256: "example-hash-replace-with-actual-sha256"
reviewer: security-reviewer
reviewedAtUtc: "2026-11-29T07:00:00Z"
nextReview: "2026-12-29"
notes: "Illustration only; no real customer data"
~~~

**Lưu ý:** chuỗi sha256 và URL evidence trong ví dụ là placeholder; không dùng chúng làm bằng chứng thật. Nếu cơ quan kiểm toán cần đối chiếu bản gốc trước redaction, phải thiết kế quy trình lưu bản gốc riêng có quyền chặt hơn; không băm bản đã sửa rồi tuyên bố đó là bản gốc nguyên vẹn.

### 12.2. Trình tự thu, lọc và niêm phong

1. Tạo evidence ID, xác nhận scope/resource và quyền thu thập.
2. Lấy dữ liệu từ nguồn có thẩm quyền bằng API/console/test đã được phép.
3. Kiểm tra hoàn chỉnh, timestamp, phiên bản và các trường bí mật/PII.
4. **Redact hoặc pseudonymize** dữ liệu sẽ đưa vào kho chia sẻ; lưu bản gốc nếu thật sự cần trong kho riêng có quyền nghiêm ngặt.
5. Tạo SHA-256 của artifact cuối, lưu checksum vào metadata.
6. Đẩy artifact vào kho có quyền ghi và xem được giới hạn; chọn retention/immutability phù hợp.
7. Review độc lập, ghi kết luận và hạn tái kiểm tra.
8. Theo dõi event thay đổi resource để xác định khi nào evidence không còn đại diện cho trạng thái hiện tại.

**Checksum không phải chữ ký số.** SHA-256 hỗ trợ phát hiện khác biệt khi có giá trị hash đáng tin để đối chiếu. Để nâng mức bảo đảm nguồn gốc, có thể sử dụng signing, timestamp có thẩm quyền, access audit và kho bất biến theo chính sách; cần thiết kế cả quản lý khóa ký và xác minh chữ ký.

### 12.3. Phân quyền evidence store

Tách tối thiểu:

- **Collector:** ghi artifact mới, không có quyền sửa hoặc xóa bản đã niêm phong khi hệ thống hỗ trợ.
- **Reviewer:** đọc, đối chiếu và ghi nhận nhận xét; không sửa artifact gốc.
- **Risk approver:** phê duyệt exception/kết luận, không tự thay evidence.
- **Storage admin:** quản trị hạ tầng theo quy trình, hoạt động nhạy cảm có audit.
- **Auditor:** truy cập read-only theo scope, thời hạn và mục đích đã xác nhận.

Đừng lưu token, RAM AccessKey, mật khẩu DB, nội dung file private OSS, private key hoặc dữ liệu cá nhân đầy đủ vào kho evidence vì nghĩ rằng “càng nhiều chứng cứ càng tốt”. Một báo cáo chứa secrets sẽ tự tạo ra sự cố mới.

## 13. Đối chiếu yêu cầu tuân thủ theo nguồn có thẩm quyền

### 13.1. Xác định chuẩn áp dụng trước

Các nguồn có thể gồm:

- Chính sách bảo vệ thông tin và phân loại dữ liệu của tổ chức.
- Cam kết với khách hàng và điều khoản hợp đồng cụ thể.
- Tiêu chuẩn được tổ chức chọn như ISO/IEC 27001/27002, SOC 2 Trust Services Criteria hoặc PCI DSS **nếu thuộc phạm vi áp dụng**.
- Quy định bảo vệ dữ liệu cá nhân, an ninh mạng và lưu trữ dữ liệu theo quốc gia/region, loại dữ liệu và vai trò tổ chức.

**Không tự tuyên bố** một sản phẩm “tuân thủ GDPR/PCI DSS/luật Việt Nam” chỉ vì đã bật mã hóa hoặc dùng Alibaba Cloud có chứng chỉ. Việc xác định nghĩa vụ pháp lý, phạm vi đánh giá, phiên bản chuẩn và kết luận chính thức phải được thực hiện bởi bộ phận pháp chế, compliance hoặc đơn vị đánh giá có thẩm quyền.

### 13.2. Ma trận đối chiếu ví dụ

Các mã yêu cầu dưới đây là **mã nội bộ minh họa**, không phải trích dẫn điều khoản cụ thể của bất kỳ tiêu chuẩn nào:

| Requirement ID | Mục tiêu | Control | Evidence | Kết luận |
|---|---|---|---|---|
| REQ-DATA-ACCESS-01 | Chỉ chủ thể được phép mới truy cập hóa đơn | DP-01, DP-02 | OSS policy + negative API tests | PASS nếu cả hai đạt |
| REQ-CRYPTO-01 | Dữ liệu nhạy cảm được bảo vệ khi lưu và truyền | DP-03, DP-04 | KMS/OSS/RDS settings + TLS test | NEEDS_REVIEW nếu thiếu phạm vi |
| REQ-IDENTITY-01 | Credential có owner và quyền tối thiểu | DP-05, DP-06 | RAM policy, secret scan, rotation | PASS/FAIL |
| REQ-AUDIT-01 | Hoạt động có tác động cao truy vết được | DP-07 | ActionTrail/SLS + delivery test | PASS nếu coverage đủ |
| REQ-RESILIENCE-01 | Dữ liệu khôi phục được theo mục tiêu | DP-08 | Backup policy + restore report | FAIL nếu chỉ có backup |
| REQ-RETENTION-01 | Dữ liệu được lưu/xóa theo chính sách | DP-09 | Lifecycle, retention, deletion test | NEEDS_REVIEW nếu backup chưa xét |
| REQ-DRIFT-01 | Sai lệch cấu hình được phát hiện và xử lý | DP-10 | Cloud Config evaluation + alert/ticket | PASS/FAIL |

Một requirement có thể ánh xạ nhiều controls (**one-to-many**) và một control có thể hỗ trợ nhiều requirements (**many-to-many**). Bằng chứng phải chứng minh **mục tiêu** đã đạt chứ không chỉ có file đính kèm.

### 13.3. Bốn trạng thái đánh giá

- **PASS:** phạm vi, phương pháp và bằng chứng đủ để xác nhận đạt control tại thời điểm đánh giá.
- **FAIL:** có bằng chứng không đạt điều kiện.
- **NEEDS_REVIEW / UNKNOWN:** thiếu bằng chứng, coverage không đủ, công cụ không chạy hoặc kết quả mâu thuẫn.
- **NOT_APPLICABLE:** chứng minh requirement không áp dụng cho tài sản trong phạm vi, được owner/reviewer xác nhận.

Không gộp UNKNOWN vào PASS. Với N/A cần lưu **lý do cụ thể**, ví dụ resource không xử lý loại dữ liệu mà control yêu cầu, và bằng chứng hỗ trợ.

### 13.4. Thời gian hiệu lực của chứng cứ

Ví dụ evidence về quyền RAM từ ngày 1 không chứng minh quyền vẫn thế vào ngày 29 nếu policy vừa được thay đổi. Tùy độ biến động và mức nhạy cảm, chọn:

- Evidence tại **release gate** hoặc khi mở resource mới.
- Đánh giá **định kỳ** theo rủi ro.
- Đánh giá lại **theo sự kiện** khi policy, key, ACL, topology, app auth hoặc dữ liệu thay đổi.
- Kiểm tra continuous compliance để phát hiện drift gần thời gian thực, cộng với kiểm tra thủ công đối với logic nghiệp vụ.

## 14. Tự động hóa bằng policy-as-code và CI/CD

Rà soát thủ công có thể bỏ sót thay đổi và tốn thời gian. Nên tự động phần có thể kiểm chứng:

1. **IaC scanning:** kiểm tra Terraform/ROS/Helm trước merge; chặn resource public ngoài allowlist hoặc workload privileged.
2. **Static validation:** kiểm tra RAM policy quá rộng, Secret xuất hiện trong manifest hoặc image, mã hóa bị tắt.
3. **Runtime posture:** Cloud Config/Security Center đánh giá cấu hình resource thật sau deploy.
4. **Functional security tests:** negative authorization, signed URL scope, TLS handshake, rotation.
5. **Evidence pipeline:** snapshot kết quả đã redacted, hash và đẩy vào kho có audit.
6. **Drift detection:** đối chiếu state mới với baseline và mở finding/ticket.
7. **Approval workflow:** security/data owner review kết quả trước khi kết luận go/no-go.

Một ví dụ pseudo policy kiểm tra (không phải cú pháp riêng của Cloud Config):

~~~text
control: DP-01
scope: OSS buckets tagged data-classification=confidential

for each bucket in scope:
    if coverage_missing:
        status = NEEDS_REVIEW
    else if public_access_blocked
            and effective_anonymous_read_denied
            and effective_anonymous_write_denied:
        status = PASS
    else:
        status = FAIL

record: resource_id, account, region, evaluated_at,
        policy_version, test_method, status, evidence_reference
~~~

**Điểm cần hiểu:** một policy chỉ kiểm tra một nhãn như **data-classification=confidential** sẽ bỏ sót bucket chưa được gắn nhãn. Do đó phải có control về **inventory/tag completeness**, và không tin vào metadata do resource owner có thể tự đặt nếu đó là yếu tố quyết định quyền.

### 14.1. Drift detection sau phát hành

~~~mermaid
flowchart TD
    A["Baseline và control catalog"] --> B["Runtime evaluation"]
    B --> C{"Compliant?"}
    C -- "Có" --> D["Lưu evaluation và next review"]
    C -- "Không / Unknown" --> E["Finding + owner + severity"]
    E --> F["Xác minh thay đổi / impact"]
    F --> G["Remediate hoặc exception có hạn"]
    G --> H["Retest và thu evidence mới"]
    H --> B
    D --> I["Watch for config change"]
    I --> B
~~~

Không tự động “remediate” bằng hành động nguy hiểm như xóa resource, khóa hàng loạt tài khoản hoặc đổi policy production khi chưa xem tác động. Việc tự sửa chỉ phù hợp với control đã xác nhận an toàn, phạm vi rõ và có rollback phù hợp.

## 15. Review bằng chứng: chất lượng, tính liên quan và tính toàn vẹn

Một bằng chứng tốt phải trả lời được:

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| **Authenticity** | Nó đến từ nguồn nào? Ai thu? Có audit/chữ ký/hash không? |
| **Accuracy** | Công cụ đọc đúng property/resource? Có test hành vi nếu cần? |
| **Completeness** | Có bao phủ mọi account, region, replica, bucket, user, secret? |
| **Timeliness** | Có còn mới so với lần thay đổi gần nhất? |
| **Relevance** | Có trực tiếp chứng minh yêu cầu được đánh giá? |
| **Integrity** | Artifact có bị chỉnh sửa sau khi thu hay không? |
| **Confidentiality** | Có chứa dữ liệu bí mật/PII vượt quyền người xem không? |
| **Repeatability** | Có thể chạy lại cùng test với cùng phạm vi không? |
| **Traceability** | Liên kết được requirement/control/resource/finding/retest/approval? |

### 15.1. Các anti-pattern cần tránh

- **Screenshot không có resource ID/time:** khó xác minh đang nhìn đúng tài khoản/region.
- **Terraform plan coi là bằng chứng production:** chưa chứng minh đã apply và không bị drift.
- **Một rule Cloud Config PASS đại diện cho toàn hệ thống:** bỏ sót account, region, dữ liệu và control ở app.
- **Scanner không báo lỗi nghĩa là tuân thủ hoàn toàn:** scanner chỉ phát hiện tập vấn đề mà nó hỗ trợ.
- **Bằng chứng chứa secret:** tạo nguy cơ rò rỉ từ chính kho audit.
- **N/A không có lý do:** khiến requirement mất kiểm soát.
- **Không có reviewer độc lập:** người sửa đồng thời tự xác nhận kết quả mà thiếu biện pháp kiểm tra chéo.
- **Retest trên release cũ:** không chứng minh bản production sắp triển khai đã sửa lỗi.
- **Checksum không lưu ở nơi đáng tin:** không đủ để xác định bản ghi bị thay đổi.
- **Có backup nhưng chưa thử restore:** không chứng minh khả năng khôi phục.
- **Dữ liệu bị mất trong khoảng collector lỗi:** không thể suy luận không có sự kiện xấu.

### 15.2. Quy trình khi bằng chứng không đủ

Nếu kết quả chưa đủ để kết luận:

1. Ghi trạng thái **NEEDS_REVIEW**.
2. Xác định phần còn thiếu: resource, thời gian, nguồn dữ liệu, phép thử hay quyền truy cập.
3. Phân công người cung cấp evidence bổ sung.
4. Nếu không thể kiểm tra trực tiếp, đánh giá rủi ro và giới hạn kết luận, không tự điền PASS.
5. Nếu có ngoại lệ, ghi người chấp thuận, phạm vi và ngày hết hạn.
6. Khi thu bổ sung xong, đánh giá lại requirement và cập nhật record, giữ lịch sử.

## 16. Finding, ngoại lệ và quyết định có điều kiện

### 16.1. Mẫu finding

~~~yaml
findingId: FIN-2026-017
controlId: DP-05
resourceAlias: checkout-app-role
environment: production
observedAtUtc: "2026-11-29T08:10:00Z"
summary: "Workload role allows changing OSS bucket policy"
expected: "Only scoped GetObject/PutObject permission"
actual: "Policy also permits bucket policy modification"
severity: HIGH
evidenceIds:
  - EVD-RAM-20261129-0042
owner: platform-team
remediation: "Restrict policy, deploy, retest effective permissions"
dueDate: "YYYY-MM-DD"
status: OPEN
~~~

Đây là dữ liệu giả. Một finding thực tế nên chỉ rõ nguồn và test đã chứng minh quyền hiệu lực, tránh kết luận từ chữ trong policy mà không xem conditions, trust policy và resource policy.

### 16.2. Risk acceptance không thay cho control

Nếu không thể sửa trước release, phải ghi:

- Rủi ro và tác động đối với dữ liệu/người dùng.
- Vì sao chưa sửa được và control bù trừ nào **đã kiểm chứng**.
- Asset, account, region, thời hạn hiệu lực của ngoại lệ.
- Owner có trách nhiệm theo dõi, deadline, điều kiện kích hoạt review sớm.
- Người có thẩm quyền phê duyệt theo chính sách tổ chức.
- Kế hoạch khắc phục và bằng chứng khi đóng ngoại lệ.

Với vấn đề như OSS bucket chứa dữ liệu cá nhân public hoặc ứng dụng cấp URL chéo tenant, thông thường không nên phát hành cho tới khi ngăn truy cập trái phép và đánh giá tác động. Quyết định cuối phải theo yêu cầu pháp lý, chính sách tổ chức và mức rủi ro thực tế.

## 17. Bài thực hành: audit dữ liệu và secrets của checkout-api

**Bối cảnh lab:** checkout-api Java/Spring Boot chạy trên ACK, có một bucket hóa đơn thử trong OSS, RDS chứa dữ liệu test, identity cho workload và KMS/Secrets Manager. Người học được cấp quyền read-only để kiểm tra và quyền test trên dữ liệu lab. Không dùng dữ liệu khách hàng thật.

### Bước 1 — Định nghĩa scope

Ghi account alias, region, VPC, ACK cluster, namespace, tên/bí danh OSS bucket, RDS instance, workload RAM role, nhóm secret và version ứng dụng.

### Bước 2 — Phân loại dữ liệu

Đánh dấu hóa đơn và đơn hàng là Confidential; secret là Restricted. Ghi các đường dữ liệu qua ALB, API, RDS, OSS, backup, log và môi trường test.

### Bước 3 — Chọn năm yêu cầu cần chứng minh

Ví dụ: hạn chế truy cập, encryption at rest, TLS in transit, least privilege workload, backup/restore. Từ đó lập mapping tới DP-01..DP-08 và định nghĩa expected/pass criteria.

### Bước 4 — Thu cấu hình thực tế

Đọc OSS access controls, metadata encryption, RDS endpoint/grants/backup settings, RAM policy và ACK workload identity. Dùng dữ liệu đã lọc từ console/API; lưu timestamp UTC và identity người thu.

### Bước 5 — Thực hiện negative tests

Dùng user A/B test truy cập hóa đơn, truy cập OSS anonymous và thử quyền workload với các resource được phép kiểm tra. Ghi expected/actual và error code, không ghi secret value.

### Bước 6 — Kiểm tra audit

Xác minh ActionTrail/trail delivery, Cloud Config rule coverage và SLS log ingestion. Kiểm tra một event thử có thể tra cứu được, với phạm vi chính xác và không chứa nội dung nhạy cảm.

### Bước 7 — Lưu evidence

Tạo evidence ID, redaction, SHA-256, metadata, đường dẫn restricted store và review record. Kiểm tra một bản evidence sau khi tải về vẫn khớp checksum đã được lưu ở nơi tin cậy.

### Bước 8 — Tạo finding và retest

Giả định bucket có policy cấp anonymous read. Ghi finding DP-01 FAIL, sửa trên tài nguyên lab theo quy trình được ủy quyền, rồi kiểm tra cả policy lẫn anonymous access trước khi chuyển PASS. Giữ evidence cả trước và sau sửa.

### Bước 9 — Đối chiếu yêu cầu

Lập ma trận yêu cầu–control–evidence, đánh dấu PASS/FAIL/NEEDS_REVIEW/N/A. Với một requirement về backup, nếu chỉ có ảnh cấu hình backup mà chưa thử restore, phải đánh dấu phần recovery là NEEDS_REVIEW hoặc FAIL theo chính sách, không tự nhận hoàn tất.

### Bước 10 — Lập báo cáo

Báo cáo cần nêu:

- Phạm vi, thời gian, identity và phiên bản được đánh giá.
- Danh mục requirements và controls.
- Kết quả từng test và evidence ID.
- Findings, impact, owner, deadline, exception nếu có.
- Coverage gap và hạn tái kiểm tra.
- Kết luận có giới hạn; không tuyên bố đạt toàn bộ tiêu chuẩn khi chỉ đánh giá một phần.

### 17.1. Tiêu chí nghiệm thu

Bài lab đạt khi:

1. Có sơ đồ luồng dữ liệu và danh mục tài sản.
2. Ít nhất năm controls có phương pháp test và expected behavior.
3. Bằng chứng có source, scope, timestamp, collector identity và checksum hợp lệ.
4. Có một negative test về truy cập dữ liệu, một kiểm tra least privilege và một bằng chứng trạng thái encryption.
5. Có kiểm tra trail/audit delivery và phát hiện evidence bị thiếu.
6. Có ít nhất một finding và quá trình retest có trước/sau.
7. Không lưu raw secret, hóa đơn thật hay thông tin định danh nhạy cảm trong evidence pack.
8. Ma trận requirement–control–evidence và báo cáo kết luận phân biệt đúng PASS, FAIL, UNKNOWN và N/A.

## 18. Câu hỏi tự kiểm tra

1. Vì sao Terraform khai báo bucket private chưa đủ chứng minh bucket production đang private?
2. Một Cloud Config rule trả COMPLIANT thì đã đủ kết luận toàn bộ ứng dụng tuân thủ hay chưa?
3. Tại sao cần kiểm tra cả OSS bucket policy và API cấp signed URL?
4. Bằng chứng tốt cần những metadata nào để auditor có thể xác minh thời gian, scope và nguồn?
5. Khi RAM policy có điều kiện, vì sao chỉ nhìn action wildcard chưa đủ xác định quyền hiệu lực?
6. Sự khác biệt giữa encryption at rest, in transit và quyền truy cập dữ liệu là gì?
7. Vì sao hash của file đã redacted không được tuyên bố là hash của bản gốc?
8. Khi quy tắc chỉ áp dụng cho bucket có tag Confidential, bucket không có tag tạo ra lỗ hổng coverage nào?
9. Vì sao trạng thái NOT_APPLICABLE phải có lý do cụ thể?
10. “Có backup” và “có khả năng restore theo RTO/RPO” khác nhau như thế nào?
11. Những rủi ro nào phát sinh nếu evidence store cho phép collector sửa/xóa cả bản gốc lẫn metadata phê duyệt?
12. Khi ActionTrail không có dữ liệu về một object read, có thể kết luận thao tác đó không xảy ra không?
13. Một finding đã sửa nhưng chưa retest có được đánh dấu PASS không?
14. Vì sao kết luận tuân thủ phải nêu phiên bản yêu cầu, phạm vi và giới hạn?
15. Cách xử lý khi cấu hình runtime drift sau ngày phê duyệt là gì?

## Tài liệu tham khảo

- [Alibaba Cloud Cloud Config](https://www.alibabacloud.com/help/en/cloud-config/): resource inventory, configuration evaluation và compliance rules.
- [Alibaba Cloud ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/): theo dõi hoạt động và trail delivery.
- [Alibaba Cloud Resource Access Management (RAM)](https://www.alibabacloud.com/help/en/ram/): principal, policy, role và phân quyền.
- [Alibaba Cloud Key Management Service (KMS)](https://www.alibabacloud.com/help/en/kms/): quản lý khóa, secrets và kiểm soát quyền.
- [Alibaba Cloud Object Storage Service (OSS)](https://www.alibabacloud.com/help/en/oss/): bucket/object access control, encryption và lifecycle.
- [Alibaba Cloud ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/): quyền DB, backup, mã hóa và vận hành dữ liệu.
- [Alibaba Cloud Simple Log Service (SLS)](https://www.alibabacloud.com/help/en/sls/): log collection, query, retention và audit data.
- [Alibaba Cloud Security Center](https://www.alibabacloud.com/help/en/security-center/): baseline và vulnerability signals.
- [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/): kiểm tra RBAC, Pod Security, secrets và network.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): tham khảo phương pháp xác minh control của ứng dụng.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): catalog kiểm soát bảo mật và quyền riêng tư; ánh xạ cần đúng scope.
- [ISO/IEC 27001 overview](https://www.iso.org/standard/27001): hệ thống quản lý an toàn thông tin, không thay thế kiểm toán/chứng nhận chính thức.
