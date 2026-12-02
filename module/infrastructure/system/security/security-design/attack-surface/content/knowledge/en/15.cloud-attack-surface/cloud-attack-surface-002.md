# Cloud project: kiểm kê và bảo vệ ranh giới tài nguyên cloud

Cloud project là một đơn vị logic dùng để tổ chức tài nguyên, quyền truy cập, API, cấu hình và chi phí trong môi trường cloud. Trong Google Cloud, project là một đối tượng cụ thể nằm dưới organization hoặc folder; các dịch vụ như Compute Engine, Cloud Storage, BigQuery và Cloud Run thường được tạo và quản lý trong phạm vi project. Các nền tảng khác có khái niệm tương đương nhưng không hoàn toàn giống nhau: AWS dùng account làm ranh giới quản trị quan trọng và có thể tổ chức workload bằng OU/VPC; Azure dùng subscription, management group và resource group. Khi thiết kế attack surface, cần hiểu đúng mô hình của nhà cung cấp đang sử dụng thay vì coi các đơn vị này có thể thay thế nhau.

Project là một phần quan trọng của **cloud attack surface** vì nó tập hợp nhiều tài sản có thể bị truy cập qua control plane và data plane. Một project có thể chứa máy ảo, container, serverless service, database, storage bucket, service account, network, firewall rule, API, secret, key mã hóa, log sink và cấu hình IAM. Một quyền IAM quá rộng hoặc một tài nguyên public có thể tạo đường vào từ Internet đến dữ liệu hoặc workload. Một service identity bị xâm phạm cũng có thể di chuyển ngang sang tài nguyên khác nếu quyền liên project không được giới hạn.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần xem cloud project như một đơn vị kiểm kê và quản trị có owner, mục đích, môi trường, ranh giới tin cậy và vòng đời rõ ràng. Mục tiêu là biết project nào tồn tại, chứa tài sản gì, ai có quyền, dịch vụ nào được bật, đường mạng nào được mở, dữ liệu nào được lưu và các project liên kết với nhau ra sao để ưu tiên gia cố theo rủi ro.

## 1. Cloud project là gì?

Cloud project thường là một vùng quản lý logic để nhóm tài nguyên phục vụ một ứng dụng, sản phẩm, nhóm hoặc môi trường. Trong Google Cloud, mỗi project có project ID duy nhất, project number và tên hiển thị. Tài nguyên được tạo trong project có thể kế thừa một phần chính sách từ organization hoặc folder phía trên, đồng thời có thể có policy riêng ở cấp project và resource.

Project thường giúp tổ chức:

- **Quản lý tài nguyên:** gom compute, storage, database, network, serverless và dịch vụ nền tảng theo mục đích.
- **Quản lý danh tính và quyền:** gán IAM role cho user, group, service account hoặc principal khác ở phạm vi project và resource.
- **Quản lý API/service:** bật hoặc tắt các API cần thiết cho workload.
- **Theo dõi chi phí và quota:** liên kết billing, quota, budget và nhãn phân loại.
- **Phân tách môi trường:** tách development, staging, production hoặc vùng dữ liệu theo nhu cầu.
- **Kiểm soát audit:** tập hợp log quản trị, truy cập dữ liệu và hoạt động tài nguyên.

Project không tự động là một sandbox hoàn toàn độc lập. Nó vẫn có thể chia sẻ organization, billing account, identity provider, network, DNS, key management, CI/CD, log sink hoặc dịch vụ nền tảng với project khác. Một người có quyền ở cấp organization/folder có thể ảnh hưởng đến nhiều project. Một service account ở project A có thể được cấp quyền trên tài nguyên project B. Vì vậy, cần đánh giá cả ranh giới trong project và các liên kết bên ngoài project.

## 2. Project trong hệ phân cấp cloud

Trong Google Cloud, mô hình tổ chức phổ biến có dạng:

```mermaid
flowchart TD
    Org["Organization"] --> FolderA["Folder: Business unit / domain"]
    Org --> FolderB["Folder: Shared services"]
    FolderA --> Prod["Project: production"]
    FolderA --> Stage["Project: staging"]
    FolderA --> Dev["Project: development"]
    FolderB --> Network["Project: network hub"]
    FolderB --> Security["Project: security and logging"]
    Prod --> Resources1["Compute / Storage / Database / IAM"]
    Stage --> Resources2["Test workloads and data"]
    Dev --> Resources3["Developer workloads"]
```

Chính sách có thể được kế thừa từ organization xuống folder, project và một số resource hỗ trợ policy. Một quyền hoặc policy ở cấp cao có thể ảnh hưởng đến nhiều project con. Ngược lại, policy ở cấp resource có thể bổ sung hoặc giới hạn hành vi tùy cơ chế của nhà cung cấp.

### 2.1. Các đơn vị tương đương ở nền tảng khác

| Nhà cung cấp | Đơn vị quản lý phổ biến | Điểm cần hiểu khi thiết kế ranh giới |
|---|---|---|
| Google Cloud | Organization → Folder → Project → Resource | Project là đơn vị tổ chức, IAM, API enablement và billing phổ biến; policy có thể kế thừa từ cấp trên |
| AWS | Organization → OU → Account → Resource | Account là ranh giới quản trị mạnh; IAM, SCP, VPC và resource policy có vai trò riêng |
| Microsoft Azure | Management group → Subscription → Resource group → Resource | Subscription là phạm vi quản trị/billing quan trọng; resource group chủ yếu nhóm tài nguyên theo vòng đời |

Không nên so sánh trực tiếp project của Google Cloud với resource group của Azure hoặc VPC của AWS. Hãy so sánh theo mục tiêu: phạm vi IAM, billing, quota, network, policy inheritance, audit và blast radius.

### 2.2. Ranh giới kế thừa và quyền ở cấp cao

Khi một user được gán role ở cấp organization hoặc folder, quyền có thể được kế thừa xuống các project nằm dưới cấp đó. Điều này tiện cho quản trị tập trung nhưng có thể làm một quyền rộng hơn dự kiến. Một role quản trị ở cấp cao có thể cho phép thay đổi IAM, network hoặc resource ở nhiều môi trường.

Khi review, cần xem:

- Principal nào có quyền ở organization, folder và project?
- Role được gán trực tiếp hay kế thừa?
- Có group lồng nhau hoặc service identity được cấp quyền qua group không?
- Policy nào có thể ghi đè, bổ sung hoặc giới hạn policy cấp dưới?
- Có project production nào nằm trong folder có quyền truy cập quá rộng không?
- Thay đổi ở cấp trên có được audit và review trước khi áp dụng không?

Không chỉ xem IAM policy của project riêng lẻ. Nếu chỉ đọc policy ở cấp project, có thể bỏ sót quyền kế thừa từ organization/folder hoặc quyền đến từ group và identity federation.

## 3. Project không phải ranh giới cô lập duy nhất

Tách workload vào project riêng giúp giới hạn quyền, chi phí và phạm vi quản trị, nhưng không tự động bảo đảm cô lập mạng hoặc dữ liệu. Các project có thể liên kết qua shared VPC, VPC peering, private service connection, service account impersonation, bucket policy, KMS key, DNS, CI/CD hoặc service perimeter.

Một project có thể bị ảnh hưởng từ project khác qua các đường sau:

- Service account của project A được cấp role trên project B.
- Project A có quyền impersonate service account đặc quyền ở project B.
- Workload trong hai project dùng chung network hoặc subnet.
- Bucket/database ở project B cho phép principal của project A truy cập.
- KMS key ở project A được dùng để mã hóa dữ liệu của project B và policy key quá rộng.
- Pipeline triển khai có quyền trên nhiều project và credential của pipeline bị lộ.
- Log sink hoặc export dataset chuyển dữ liệu nhạy cảm sang project có quyền truy cập rộng.
- Shared DNS, proxy hoặc egress gateway cho phép workload truy cập dịch vụ ngoài dự kiến.

Vì vậy, hãy mô hình hóa project như một node trong đồ thị tài sản và trust relationship. Cạnh nối giữa các project có thể là IAM binding, network route, shared service, data access, key usage hoặc deployment authority.

## 4. Kiểm kê tài sản trong cloud project

Inventory nên phản ánh cả tài nguyên đang chạy, tài nguyên lưu trữ, cấu hình control plane và các liên kết ra ngoài. Chỉ kiểm kê VM hoặc container sẽ bỏ sót nhiều đường vào như API gateway, public bucket, service account key, snapshot, secret hoặc database endpoint.

### 4.1. Nhóm tài sản cần phát hiện

| Nhóm | Ví dụ tài sản | Câu hỏi bảo mật |
|---|---|---|
| Compute | VM, instance group, container cluster, serverless, function, batch job | Có public IP? Image nào? Service identity nào? Metadata endpoint và startup script ra sao? |
| Network | VPC, subnet, route, firewall/security group, load balancer, NAT, peering | Ai có thể kết nối? Egress đi đâu? Có đường bypass proxy hoặc firewall không? |
| Storage | Object bucket, file share, disk, snapshot, backup | Có public access? Encryption? Retention? Cross-project permission? |
| Database/data | SQL/NoSQL, warehouse, cache, queue, stream | Endpoint public? IAM/database auth? Data classification? Backup và export? |
| Identity | User, group, service account, role binding, workload identity | Owner? Quyền tối thiểu? Key tĩnh? Impersonation? |
| API/platform | API enablement, gateway, managed service, endpoint | API nào không cần? Auth, quota, endpoint exposure và service agent? |
| Secret/key | Secret manager, KMS key, certificate, signing key | Ai đọc/giải mã? Rotation? Key admin có tách khỏi data admin không? |
| Logging/security | Audit log, log sink, alert, security finding, posture policy | Log có đầy đủ? Ai sửa/xóa? Có gửi ra project khác? |
| Deployment | IaC state, CI/CD runner, artifact registry, image, release identity | Pipeline có quyền trên project nào? Artifact có provenance? |
| Governance | Billing, quota, label, budget, organization policy | Owner? Môi trường? Hạn mức? Có policy baseline không? |

### 4.2. Các trường inventory cấp project

| Trường | Nội dung cần ghi |
|---|---|
| Project ID/number | Định danh duy nhất của project |
| Display name | Tên dễ hiểu, không dùng thay cho ID |
| Organization/folder | Vị trí trong hệ phân cấp |
| Business owner | Đơn vị chịu trách nhiệm nghiệp vụ |
| Technical owner | Nhóm vận hành và người phụ trách kỹ thuật |
| Environment | Development, test, staging, production hoặc sandbox |
| Purpose/data classification | Mục đích, loại dữ liệu và mức độ nhạy cảm |
| Billing/quota | Billing account, budget, quota và alert |
| Region/residency | Region, zone và yêu cầu lưu trú dữ liệu |
| Enabled APIs | Dịch vụ/API đang bật và lý do sử dụng |
| IAM summary | Principal, role, nguồn kế thừa và quyền đặc biệt |
| Network exposure | Public IP, listener, firewall, peering, egress và shared network |
| Data assets | Bucket, database, disk, snapshot, backup và owner |
| Workload identity | Service account, federation, key và workload mapping |
| Secrets/keys | Secret manager và KMS reference, owner, rotation |
| Logging | Audit, sink, retention, alert và quyền quản trị log |
| External links | Project khác, SaaS, partner, CI/CD và shared service |
| Lifecycle | Created, active, suspended, pending deletion hoặc archived |
| Evidence/review | Nguồn dữ liệu, ngày xác minh, phát hiện và remediation |

Không lưu secret value, private key, token hoặc nội dung dữ liệu nhạy cảm trong inventory. Dùng resource ID, principal email/ID theo chính sách, key version, secret reference và link đến hệ thống quản lý chính thức.

## 5. Tạo project và quản lý vòng đời

Project mới là một thay đổi attack surface. Nếu người dùng có thể tự tạo project mà không có owner, billing, logging hoặc baseline policy, tổ chức có thể xuất hiện tài nguyên không được giám sát (shadow cloud). Project thử nghiệm cũng có thể chứa dữ liệu thật, public endpoint hoặc service account có quyền rộng.

### 5.1. Quy trình tạo project có kiểm soát

Trước khi tạo, xác định:

- Mục đích nghiệp vụ và workload dự kiến.
- Owner nghiệp vụ, owner kỹ thuật và nhóm trực vận hành.
- Môi trường và mức độ nhạy cảm của dữ liệu.
- Organization/folder hoặc account/subscription phù hợp.
- Billing, budget, quota và cảnh báo chi phí.
- Region và yêu cầu lưu trú dữ liệu.
- Baseline IAM, network, logging, encryption và policy.
- API/service được phép bật.
- Các project/shared service cần liên kết.
- Thời hạn tồn tại hoặc điều kiện đóng project.

Nên tạo project bằng quy trình IaC hoặc workflow đã được review để baseline được áp dụng nhất quán. Nếu project được tạo qua console, cần có bước hậu kiểm tự động để bổ sung label, log, owner và policy còn thiếu.

### 5.2. Naming và label

Tên project và label giúp tìm kiếm, phân loại và tự động hóa. Có thể dùng quy ước như `product-env-region-purpose`, nhưng không đưa thông tin bí mật hoặc dữ liệu cá nhân vào tên.

Label hữu ích có thể gồm:

- `owner` hoặc `team`.
- `environment`.
- `application` hoặc `service`.
- `cost-center`.
- `data-classification`.
- `managed-by` (ví dụ Terraform hoặc platform team).
- `expiry-date` hoặc `review-date` cho sandbox có thời hạn.

Label không phải cơ chế authorization. Không dùng label do người dùng tự sửa làm bằng chứng duy nhất để quyết định quyền truy cập hoặc phân vùng dữ liệu. Cần bảo vệ quyền thay đổi label và xác minh metadata ở nguồn tin cậy.

### 5.3. Đóng project và xử lý tài nguyên còn lại

Khi workload kết thúc, không chỉ xóa project ngay lập tức. Trước khi đóng:

1. Xác nhận owner và phê duyệt kết thúc.
2. Xác định dữ liệu, backup, snapshot, key, log và retention cần giữ.
3. Thu hồi service account, API key, federation trust và quyền cross-project.
4. Xóa public endpoint, DNS, route và peering không còn cần.
5. Chuyển dữ liệu được phép lưu trữ sang vùng đích có owner.
6. Kiểm tra pipeline, scheduled job và external integration còn tham chiếu project.
7. Tắt API và service không cần, sau đó suspend/delete theo quy trình nhà cung cấp.
8. Cập nhật inventory, billing và bằng chứng đóng project.

Project bị xóa hoặc suspend có thể có thời gian khôi phục và hành vi billing khác nhau theo nhà cung cấp. Cần theo dõi trạng thái thực tế và không giả định mọi resource liên quan đã bị xóa ngay.

## 6. IAM ở cấp project

IAM quyết định ai hoặc workload nào được thực hiện hành động trên tài nguyên. Project là phạm vi gán role phổ biến, nhưng quyền có thể đến từ organization/folder, group, service account, resource policy hoặc federation.

### 6.1. Phân biệt principal, role và resource

- **Principal:** user, group, service account, workload identity, external identity hoặc service agent.
- **Role:** tập hợp permission được phép thực hiện.
- **Resource:** project hoặc tài nguyên cụ thể mà policy áp dụng.
- **Binding/policy:** liên kết principal với role ở một phạm vi.

Một binding project-wide có thể cấp quyền lên nhiều tài nguyên con. Cần ưu tiên resource-level role khi một workload chỉ cần truy cập một bucket, secret hoặc database cụ thể. Tuy nhiên, phải xem cả policy kế thừa và resource policy riêng.

### 6.2. Least privilege và role rộng

Tránh cấp các role quản trị rộng như Owner/Editor hoặc role tương đương cho người dùng, CI runner hay workload chỉ cần một số thao tác. Tạo custom role hoặc dùng predefined role hẹp theo chức năng, nếu nền tảng hỗ trợ và có quy trình review.

Các nguyên tắc:

- Cấp quyền cho group thay vì gán trực tiếp cho nhiều user nếu mô hình vận hành phù hợp.
- Tách quyền quản trị IAM, network, dữ liệu, billing và audit.
- Tách quyền triển khai ứng dụng khỏi quyền quản trị organization.
- Tránh principal cá nhân dùng cho workload tự động.
- Rà soát wildcard principal, domain-wide grant và binding cho `allUsers`/`allAuthenticatedUsers` hoặc đối tượng tương đương.
- Dùng điều kiện IAM khi cần giới hạn resource, thời gian hoặc ngữ cảnh; kiểm tra policy evaluation thực tế.
- Thu hồi quyền của nhân sự, vendor và pipeline khi nhiệm vụ kết thúc.

### 6.3. Service account và workload identity

Service account là danh tính cho ứng dụng hoặc workload. Một service account có thể được gán quyền trong project hiện tại hoặc project khác. Nếu workload bị chiếm quyền, attacker có thể sử dụng quyền của service account để đọc dữ liệu, tạo tài nguyên hoặc di chuyển ngang.

Nên:

- Tạo service account riêng theo workload hoặc ranh giới quyền.
- Chỉ cấp permission cần thiết cho chức năng đó.
- Dùng workload identity/federation hoặc cơ chế cấp credential ngắn hạn thay cho key tĩnh khi có thể.
- Hạn chế ai được quyền impersonate hoặc mint token cho service account.
- Không cấp quyền tạo key hoặc quản lý IAM rộng cho chính workload.
- Kiểm soát service account gắn với VM, container, function và pipeline.
- Xóa service account không còn sử dụng sau khi kiểm tra dependency.
- Theo dõi việc sử dụng token và thay đổi IAM bất thường.

### 6.4. Service account key và credential tĩnh

Key JSON hoặc private key dài hạn có thể bị sao chép khỏi máy trạm, repository, image, artifact, log hoặc backup. Nếu key không có cơ chế thu hồi nhanh, việc lộ có thể tạo cửa truy cập kéo dài.

Ưu tiên credential ngắn hạn. Nếu bắt buộc dùng key tĩnh:

- Gắn owner, mục đích, workload và ngày review/expiry.
- Lưu trong secret manager, giới hạn quyền đọc.
- Không commit vào repository hoặc nhúng vào container image.
- Xoay vòng theo quy trình có xác minh consumer.
- Thu hồi ngay khi nghi ngờ bị lộ và rà soát hoạt động đã thực hiện.
- Hạn chế quyền tạo, tải xuống và quản lý key ở cấp organization/project.

Không lưu nội dung key trong inventory hoặc log. Chỉ lưu key ID, fingerprint, trạng thái và secret reference.

## 7. Network exposure của project

Project có thể chứa VPC, subnet, route, firewall rule, load balancer, NAT, VPN, peering, private service access và endpoint công khai. Một project mới có thể vô tình tạo public IP, mở port quản trị hoặc kết nối với mạng chia sẻ.

### 7.1. Public IP và listener

Kiểm kê mọi tài nguyên có public IP hoặc endpoint public: VM, load balancer, managed database, Kubernetes control plane, API gateway, serverless service và storage website endpoint. Với mỗi endpoint, ghi owner, port, protocol, auth, TLS, WAF/rate limit và lý do cần public.

Không coi việc không có public IP là bằng chứng tài nguyên không thể bị truy cập. Dịch vụ có thể có public DNS endpoint do nhà cung cấp quản lý, private service endpoint hoặc truy cập qua proxy/gateway.

### 7.2. Firewall, route và egress

Review inbound và outbound riêng:

- Inbound: nguồn, destination, port, protocol, target tag/identity và rule priority.
- East-west: subnet, VPC, peering, shared network, service mesh và private endpoint.
- Egress: destination, port, DNS, proxy, NAT và khả năng truy cập metadata/internal service.
- Management: SSH/RDP, admin API, Kubernetes API, database console và control endpoint.

Tránh rule `0.0.0.0/0` hoặc `::/0` cho cổng quản trị và dịch vụ dữ liệu nếu không có lý do rõ ràng. Dùng identity-aware access, bastion/session manager hoặc VPN được quản lý khi phù hợp. IPv4 và IPv6 phải được review song song.

### 7.3. Cross-project network

Shared VPC, VPC peering, transit gateway, VPN và private service connection có thể tạo đường truy cập giữa project hoặc account. Vẽ network graph thể hiện subnet, route, CIDR overlap, firewall policy, DNS và service endpoint. Không giả định peering tự cung cấp firewall policy hoặc phân đoạn theo ứng dụng.

Kiểm tra:

- Project nào có quyền quản lý host/shared network?
- Workload service project nào có thể gắn vào subnet dùng chung?
- Có route transitive ngoài dự kiến không?
- Có CIDR overlap hoặc route conflict không?
- DNS có cho phép resolve hostname nội bộ từ project không liên quan không?
- Private endpoint có mở quyền quá rộng hoặc bỏ qua auth ở ứng dụng không?
- Network policy có nhất quán với workload identity không?

## 8. Storage, database và dữ liệu trong project

Cloud project có thể lưu dữ liệu gốc, bản sao, snapshot, backup, export và cache. Các bản sao thường bị bỏ quên khi rà soát quyền truy cập.

### 8.1. Object storage

Kiểm tra bucket/container policy, public access, uniform access mode nếu nền tảng hỗ trợ, ACL cũ, signed URL, retention, versioning, lifecycle và cross-project grant. Không chỉ kiểm tra bucket-level policy; object có thể có ACL hoặc permission riêng tùy dịch vụ.

Signed URL là credential tạm thời. Cần giới hạn thời hạn, method, object và quyền; tránh ghi URL vào log hoặc analytics. Nếu URL bị lộ, người giữ URL có thể truy cập trong phạm vi và thời hạn được ký.

### 8.2. Database và data warehouse

Ghi nhận endpoint public/private, auth mode, database user, IAM integration, encryption, backup, export và network allowlist. Database account không nên dùng chung với service account có quyền quản trị project. Phân tách quyền query, schema migration, backup và admin.

Với data warehouse, kiểm tra dataset/table permission, authorized view, external table, export destination, query job identity và quyền đọc kết quả. Dữ liệu có thể bị lộ qua bản export hoặc temporary dataset dù database gốc được bảo vệ.

### 8.3. Disk, snapshot và backup

Snapshot và backup thường chứa dữ liệu tương đương nguồn. Xác định ai có thể tạo, đọc, copy, export, share hoặc restore. Giới hạn quyền restore vì khôi phục snapshot vào project khác có thể tạo một bản sao dữ liệu ngoài kiểm soát. Kiểm tra encryption key và retention của backup.

## 9. Compute, metadata service và runtime identity

VM, container và serverless workload thường có identity gắn kèm để gọi dịch vụ cloud. Nếu workload bị xâm phạm, metadata service hoặc credential endpoint có thể cung cấp token của service account gắn với runtime.

Các điểm cần kiểm tra:

- Service account/managed identity được gắn vào workload.
- Permission của identity trên project hiện tại và project khác.
- Cấu hình metadata service và cơ chế bảo vệ request đến metadata endpoint.
- Workload có quyền truy cập token scope quá rộng hay không.
- Startup script, instance template, user data và environment variable có chứa secret không.
- Container image, package, extension và runtime có được cập nhật không.
- VM/instance có public IP, port quản trị hoặc egress rộng không.
- Workload có thể truy cập filesystem, socket hoặc host resource vượt nhu cầu không.
- Serverless ingress/egress và authentication policy có được giới hạn không.

Không đưa service account key vào image hoặc startup script. Dùng secret manager và workload identity; chỉ cấp quyền đọc secret cho workload cần thiết. Nếu nhiều workload dùng chung một service account, một workload bị xâm phạm có thể có quyền của tất cả workload còn lại.

## 10. API và dịch vụ được bật trong project

Trong Google Cloud, nhiều dịch vụ yêu cầu enable API trong project trước khi sử dụng. API được bật có thể tạo service agent, endpoint, quota và bề mặt cấu hình mới. Bật một API không nhất thiết làm endpoint public ngay lập tức, nhưng nó cho phép tài nguyên/dịch vụ liên quan được tạo và cần được quản lý.

Rà soát:

- Danh sách API/service đang bật và owner yêu cầu.
- API nào không còn được sử dụng hoặc được bật thử nghiệm.
- Service agent nào được tạo và quyền được cấp tự động.
- API endpoint có public/private access, auth và quota ra sao.
- Có API admin hoặc debug nào được mở ngoài dự kiến không.
- Billing/quota alert có đủ để phát hiện lạm dụng không.
- Service usage thay đổi có được audit và review không.

Không tắt API chỉ vì thấy tên lạ. Một managed service có thể phụ thuộc API nền tảng hoặc service agent. Xác minh dependency và owner trước khi thay đổi.

Ví dụ một số lệnh đọc thông tin trong Google Cloud CLI (thay placeholder bằng project ID được phép kiểm tra):

```bash
gcloud projects describe PROJECT_ID
gcloud projects get-iam-policy PROJECT_ID
gcloud services list --enabled --project=PROJECT_ID
gcloud compute firewall-rules list --project=PROJECT_ID
```

Các lệnh trên chỉ đọc metadata/policy theo quyền hiện có; kết quả có thể không bao gồm mọi policy kế thừa hoặc mọi dịch vụ được quản lý. Cần kết hợp organization/folder policy, resource inventory và giao diện audit phù hợp. Không chạy lệnh trên project ngoài phạm vi được giao.

## 11. Secret, encryption và Cloud KMS

Secret manager và KMS là tài sản có quyền cao vì chúng kiểm soát credential và khả năng giải mã dữ liệu. Một project có thể lưu secret cho workload trong project khác hoặc dùng key từ project tập trung.

Các nguyên tắc:

- Dùng secret manager thay vì hardcode credential trong code, image, user data hoặc IaC variable file.
- Cấp quyền access secret theo từng secret/version và workload identity khi nền tảng hỗ trợ.
- Tách quyền sử dụng key (encrypt/decrypt) khỏi quyền quản trị key và policy.
- Kiểm soát ai có thể tạo, rotate, disable, destroy hoặc thay đổi IAM trên key.
- Bật audit cho secret access và key operation theo yêu cầu dữ liệu.
- Dùng key rotation/versioning và quy trình thu hồi credential.
- Xác định key nào bảo vệ bucket, database, disk, backup hoặc project khác.
- Kiểm tra key deletion schedule, retention và khả năng khôi phục.

Encryption at rest không thay thế IAM hoặc network controls. Nếu principal có quyền đọc dữ liệu qua dịch vụ, họ có thể nhận plaintext theo quyền được cấp. Ngược lại, key policy sai có thể làm dữ liệu không thể giải mã hoặc cho phép principal ngoài dự kiến.

## 12. Logging, audit và phát hiện thay đổi

Project cần có telemetry đủ để biết ai tạo, sửa, đọc hoặc xóa tài nguyên và dữ liệu. Không chỉ bật log mặc định rồi coi là hoàn tất; cần xác định loại log, nơi lưu, quyền đọc/xóa và retention.

### 12.1. Nhóm log quan trọng

- **Admin activity:** tạo/xóa resource, thay đổi IAM, firewall, route, API enablement, key và policy.
- **Data access:** đọc/ghi dữ liệu ở dịch vụ hỗ trợ audit; có thể cần bật riêng và phát sinh chi phí.
- **System/event log:** hoạt động nền tảng, lỗi, health và sự kiện runtime.
- **Network telemetry:** flow log, firewall log, DNS query, load balancer access và egress.
- **Workload log:** ứng dụng, container, function, job và deployment.
- **Security finding:** phát hiện public exposure, credential, malware, misconfiguration hoặc hành vi bất thường.

### 12.2. Bảo vệ log

- Gửi log quan trọng đến project security/logging riêng hoặc hệ thống SIEM có kiểm soát.
- Tách quyền tạo log, đọc log, thay đổi sink và xóa log.
- Hạn chế quyền project owner có thể xóa hoặc sửa nơi lưu audit theo thiết kế tổ chức.
- Dùng retention phù hợp và bảo vệ archive/log bucket.
- Ghi audit cho thay đổi log sink, exclusion, retention và export destination.
- Redact token, secret, dữ liệu cá nhân và payload không cần thiết.
- Đồng bộ thời gian và dùng request/correlation ID để liên kết hoạt động.

Các tín hiệu cần cảnh báo:

- Binding IAM rộng hoặc thay đổi principal đặc quyền.
- Tạo service account key hoặc tăng quyền impersonation.
- Public bucket, firewall rule hoặc endpoint mới.
- Tắt audit, thay đổi sink, giảm retention hoặc xóa log.
- Bật API mới, tạo project mới hoặc thay đổi billing.
- Thay đổi KMS key policy hoặc secret access.
- Workload truy cập project/region/resource ngoài baseline.
- Snapshot/export/backup được tạo hoặc chia sẻ bất thường.

## 13. IaC, CI/CD và supply chain của project

Cloud project thường được tạo và thay đổi bằng Terraform, Pulumi, Cloud Deployment Manager, Bicep, CloudFormation hoặc pipeline nội bộ. IaC giúp chuẩn hóa cấu hình nhưng state, provider credential, pipeline runner và artifact cũng trở thành attack surface.

Review cần xem:

- Repository IaC, module dùng chung và version pinning.
- State file có chứa secret hoặc metadata nhạy cảm không; backend state có IAM và encryption phù hợp không.
- CI/CD identity có quyền trên bao nhiêu project và môi trường.
- Pull request có review, policy-as-code, plan approval và separation of duties không.
- Runner có quyền truy cập Internet, metadata service hoặc secret ngoài nhu cầu không.
- Artifact/image có provenance, signature và registry access policy không.
- Pipeline có thể thay đổi IAM, firewall, log sink hoặc KMS policy mà không cần phê duyệt không.
- Credential có được cấp ngắn hạn qua federation thay vì key tĩnh không.
- Drift giữa IaC và cấu hình thực tế được phát hiện và xử lý ra sao.

Không coi cấu hình trong repository là sự thật duy nhất. Tài nguyên có thể được tạo thủ công, policy kế thừa có thể thay đổi và drift có thể khiến cấu hình thực tế khác IaC. Cần đối chiếu cloud inventory và audit log.

## 14. Cross-project trust và đường di chuyển ngang

Một attacker thường tìm cách mở rộng quyền từ tài nguyên đầu tiên bị xâm phạm. Trong cloud, đường di chuyển ngang có thể đi qua IAM, service account impersonation, shared network, storage policy, KMS, pipeline hoặc log system.

Ví dụ đồ thị quan hệ:

```mermaid
flowchart LR
    CompromisedVM["VM bị xâm phạm\nProject A"] --> SA["Service account A"]
    SA -->|Impersonate| AdminSA["Service account B"]
    AdminSA --> ProjectB["Project B resources"]
    CompromisedVM --> SharedNet["Shared VPC / peering"]
    SharedNet --> InternalAPI["Internal API\nProject C"]
    Pipeline["CI/CD identity"] --> ProjectA
    Pipeline --> ProjectB
    ProjectB --> KMS["Central KMS / secrets"]
```

Khi review cross-project trust, lập danh sách:

- Principal ở project nào được cấp quyền ở project nào khác?
- Ai có quyền impersonate service account hoặc tạo token?
- Service account nào được gắn vào workload có mức phơi lộ cao?
- Project nào chia sẻ network, subnet, DNS, proxy hoặc egress gateway?
- Resource policy của bucket/database/secret/key có principal ngoài project không?
- Pipeline nào có thể deploy hoặc thay đổi policy trên nhiều project?
- Log/data export có chuyển sang project có quyền truy cập rộng không?

Ưu tiên xóa binding không cần thiết, tách service identity, giảm quyền impersonation, giới hạn network và dùng service perimeter hoặc policy tương đương khi phù hợp. Service perimeter có thể giảm một số đường truy cập dữ liệu giữa vùng tin cậy nhưng không thay thế IAM và network policy.

## 15. Các attack path điển hình

### 15.1. Public VM với service account quá quyền

Một VM có public IP và SSH mở rộng. Workload chạy bằng service account có quyền đọc bucket và impersonate service account khác. Nếu VM bị chiếm quyền, attacker có thể lấy token từ runtime identity rồi truy cập dữ liệu hoặc project khác.

Giảm rủi ro bằng cách đóng public SSH, dùng access gateway, giảm quyền service account, giới hạn metadata credential, cập nhật image, hạn chế egress và giám sát token usage.

### 15.2. Bucket public chứa bản export

Database chính được bảo vệ nhưng job export tạo object trong bucket có policy public. Dữ liệu bị lộ qua URL hoặc endpoint storage.

Kiểm soát bằng uniform access/public access prevention theo nền tảng, bucket policy hẹp, signed URL thời hạn ngắn, kiểm tra export destination và alert khi policy thay đổi.

### 15.3. CI/CD identity có quyền admin nhiều project

Pipeline runner dùng key tĩnh có quyền quản trị trên development và production. Nếu repository hoặc runner bị xâm phạm, attacker có thể thay đổi IAM, tạo workload hoặc lấy dữ liệu production.

Tách identity theo môi trường, dùng federation/token ngắn hạn, giới hạn permission deploy, yêu cầu approval cho production và audit mọi thay đổi quyền.

### 15.4. Quyền kế thừa ở folder quá rộng

Một group developer được gán role rộng ở folder chứa cả staging và production. Dù project production không có binding trực tiếp, thành viên group vẫn kế thừa quyền.

Review policy ở mọi cấp, tách folder theo ranh giới quản trị và dùng group riêng cho production. Xác minh quyền hiệu lực bằng công cụ policy analysis của nhà cung cấp.

## 16. Baseline bảo mật cho project mới

Một baseline có thể được điều chỉnh theo mức rủi ro và yêu cầu nền tảng:

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Có business owner, technical owner, purpose và expiry/review date |
| Hierarchy | Đặt trong organization/folder/account/subscription phù hợp; hiểu policy inheritance |
| IAM | Least privilege, group-based access, không cấp role admin rộng theo mặc định |
| Workload identity | Identity riêng theo workload; ưu tiên credential ngắn hạn/federation |
| Service account keys | Hạn chế tạo key tĩnh; kiểm soát tải xuống, rotation và revocation |
| Network | Không public management port; firewall/egress allowlist; kiểm tra IPv4 và IPv6 |
| Storage/data | Public access prevention khi phù hợp; encryption, retention và backup policy |
| API/services | Chỉ bật API cần thiết; theo dõi service agent và quota |
| Secrets/KMS | Secret manager, tách key usage/admin, audit và rotation |
| Logging | Admin audit, data access theo yêu cầu, network/workload telemetry và log export riêng |
| Compute | Image cập nhật, metadata/workload identity có kiểm soát, không chứa secret trong startup data |
| CI/CD | Federation, plan review, separation of duties và artifact provenance |
| Governance | Labels, budget, quota, policy-as-code và drift detection |
| Lifecycle | Quy trình tạo, review, suspend, archive và xóa project |

Baseline cần được triển khai bằng policy-as-code hoặc workflow tự động nếu có thể. Các ngoại lệ cần owner, lý do, phạm vi, thời hạn và biện pháp bù trừ.

## 17. Quy trình review cloud project có kiểm soát

Một đợt review có thể thực hiện theo thứ tự:

1. **Chốt phạm vi:** project ID, organization/folder, account/subscription, region và môi trường được phép rà soát.
2. **Xác minh ownership:** business owner, technical owner, mục đích, dữ liệu và vòng đời.
3. **Thu thập inventory:** compute, network, storage, database, API, IAM, secrets, KMS, logs, CI/CD và tài nguyên managed.
4. **Đọc policy kế thừa:** xem organization/folder/account-level policy, project IAM và resource policy.
5. **Kiểm tra public exposure:** endpoint, IP, listener, bucket, database, management port và service public.
6. **Mô hình hóa network:** route, firewall, peering, shared VPC, egress, DNS và origin path.
7. **Kiểm tra workload identity:** service account, key, impersonation, metadata access và cross-project role.
8. **Kiểm tra data protection:** encryption, KMS, secret, backup, snapshot, export và retention.
9. **Kiểm tra control plane:** API enablement, admin endpoint, project creation, billing, quota và policy change.
10. **Kiểm tra telemetry:** audit coverage, log sink, retention, access control và alert.
11. **Mô hình hóa attack path:** nối public entry, identity, network, data và quyền quản trị để xác định blast radius.
12. **Ưu tiên remediation:** xử lý public exposure và quyền đặc quyền trước, sau đó là drift, telemetry và hygiene.
13. **Xác minh lại:** kiểm tra cấu hình sau thay đổi, cập nhật inventory và lưu bằng chứng đã redacted.

Chỉ thực hiện active testing trên project và tài nguyên thuộc phạm vi được cho phép. Ưu tiên API đọc metadata, policy analyzer, cloud security posture tool và staging. Không thử truy cập dữ liệu thật, thay đổi IAM, xóa resource hoặc tạo tải lớn nếu chưa có phê duyệt và phương án khôi phục.

## 18. Ví dụ: tách project production và development

Một nhóm phát triển ứng dụng có một project dùng chung cho development và production. Developer cần tạo VM, bật API, kiểm tra log và thử nghiệm database. Để tiện vận hành, nhóm được cấp role Editor rộng trên project. Workload production cũng dùng service account có quyền đọc nhiều bucket trong project.

Review cho thấy môi trường thử nghiệm và production chia sẻ cùng IAM boundary, network và data. Một credential developer bị lộ có thể tác động đến production hoặc dữ liệu khách hàng.

Thiết kế cải thiện:

- Tạo project riêng cho development, staging và production, đặt trong folder phù hợp.
- Gán group developer quyền cần thiết ở development; production chỉ cấp quyền deploy/vận hành theo nhiệm vụ.
- Dùng service account riêng cho từng workload và môi trường.
- Tách network, subnet, firewall, database và storage theo trust boundary.
- Không copy dữ liệu production sang development nếu chưa masking hoặc có phê duyệt.
- Dùng pipeline identity ngắn hạn; tách quyền build, deploy và quản trị.
- Gửi audit log đến project logging/security riêng có quyền xóa hạn chế.
- Áp dụng baseline API, secret, KMS, budget, quota và public exposure.
- Rà soát cross-project binding và quyền impersonation.
- Định kỳ so sánh inventory với IaC để phát hiện tài nguyên tạo thủ công.

Tách project làm giảm phạm vi tác động của một credential hoặc thay đổi sai, nhưng cần kiểm soát các liên kết dùng chung. Nếu developer vẫn có quyền impersonate production service account hoặc shared network cho phép truy cập database, ranh giới thực tế vẫn còn yếu.

## 19. Checklist kiểm thử và xác minh

Thực hiện trong project thử nghiệm hoặc bằng thao tác đọc/kiểm tra được phê duyệt:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Project không có owner hoặc purpose | Được phát hiện và gán owner trước khi vận hành lâu dài |
| User chỉ cần quyền đọc nhưng được cấp role quản trị rộng | Phát hiện và thu hẹp role |
| Quyền được kế thừa từ folder/organization | Hiển thị trong effective access review |
| Service account không còn consumer | Được điều tra và thu hồi sau khi xác minh dependency |
| Workload dùng key tĩnh không có owner | Được thay bằng identity ngắn hạn hoặc có kế hoạch kiểm soát |
| Public IP/management port không cần thiết | Bị đóng hoặc giới hạn nguồn theo policy |
| Bucket/object public ngoài chủ đích | Bị phát hiện và hạn chế public access |
| Database endpoint public | Có auth, TLS, allowlist và lý do được phê duyệt; nếu không cần thì đóng |
| Cross-project IAM hoặc impersonation rộng | Được phát hiện và giới hạn theo workload |
| API không còn sử dụng | Được xác minh dependency trước khi tắt |
| Audit log hoặc sink bị tắt/thay đổi | Có cảnh báo và audit độc lập |
| Snapshot/export/backup được chia sẻ ngoài dự kiến | Bị phát hiện và quyền được thu hẹp |
| CI/CD identity có quyền production quá rộng | Được tách và giới hạn quyền |
| IPv6 hoặc endpoint phụ bị bỏ sót | Có inventory và policy tương đương |
| Project hết vòng đời | Credential, network, data và resource được xử lý theo quy trình đóng |

Lưu project ID, resource ID, principal, policy version, thời điểm và kết quả. Không lưu secret hoặc dữ liệu nhạy cảm vào báo cáo. Với phát hiện đã xử lý, ghi lại cấu hình trước/sau ở dạng an toàn và bằng chứng kiểm tra lại.

## 20. Sai lầm thường gặp

- **Coi project là sandbox hoàn toàn độc lập:** project có thể chia sẻ IAM cấp trên, network, identity, key và pipeline.
- **Chỉ đọc IAM policy ở cấp project:** bỏ sót quyền kế thừa và resource policy.
- **Dùng Owner/Editor cho mọi người và workload:** làm tăng blast radius khi credential bị lộ.
- **Dùng một service account cho nhiều workload:** khó thu hồi có chọn lọc và quyền tích lũy quá rộng.
- **Lưu service account key trong repository hoặc image:** tạo credential dài hạn dễ bị sao chép.
- **Chỉ kiểm kê VM:** bỏ sót bucket, snapshot, database, API, secret, key, serverless và log sink.
- **Tin label là policy:** label có thể bị thay đổi và không thay thế IAM/network control.
- **Cho rằng private network là đủ:** workload nội bộ vẫn có thể bị xâm phạm hoặc truy cập chéo project.
- **Không review IPv6 và managed endpoint:** bỏ sót đường public ngoài firewall IPv4.
- **Bật API mà không theo dõi service agent/quota:** tạo thêm quyền và dịch vụ ngoài inventory.
- **Bảo vệ database gốc nhưng bỏ quên export/snapshot:** bản sao dữ liệu có thể có policy yếu hơn.
- **Chỉ tin IaC:** bỏ sót tài nguyên tạo thủ công và drift runtime.
- **Cho CI/CD quyền quản trị nhiều môi trường:** biến pipeline thành điểm tập trung có thể ảnh hưởng toàn bộ cloud.
- **Log tập trung nhưng quyền xóa quá rộng:** attacker có thể xóa dấu vết cùng với tài nguyên bị sửa.
- **Không có quy trình đóng project:** để lại DNS, key, role, endpoint và chi phí sau khi workload kết thúc.

## 21. Tự kiểm tra

1. Cloud project là gì và khác gì với account, subscription, resource group hoặc VPC?
2. Vì sao project không tự động tạo ra ranh giới cô lập hoàn toàn?
3. Quyền IAM được kế thừa từ organization/folder có thể làm thay đổi effective access của project như thế nào?
4. Vì sao service account riêng theo workload và credential ngắn hạn giúp giảm blast radius?
5. Những đường cross-project nào có thể cho phép di chuyển ngang?
6. Vì sao inventory cần bao gồm snapshot, backup, export, secret, KMS và log sink chứ không chỉ compute?
7. Project mới nên có baseline nào trước khi đưa workload production vào?
8. CI/CD identity có thể trở thành đường tấn công vào nhiều project ra sao?
9. Khi đóng project, cần xử lý những dependency và credential nào?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê project theo tài sản, danh tính, mạng, dữ liệu và quyền quản trị; đọc policy theo toàn bộ hệ phân cấp; phát hiện các liên kết cross-project; và ưu tiên gia cố theo attack path cùng blast radius. Quản lý cloud project hiệu quả đòi hỏi theo dõi cả cấu hình hiện tại lẫn vòng đời tạo, thay đổi, liên kết và đóng tài nguyên để giảm cloud attack surface theo thời gian.
