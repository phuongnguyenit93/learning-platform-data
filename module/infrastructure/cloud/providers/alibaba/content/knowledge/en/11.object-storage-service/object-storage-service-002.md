# Thiết kế bucket theo môi trường, tenant và khu vực trên Alibaba Cloud OSS

> **Chương:** Object Storage Service  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud với ECS, VPC, RDS, OSS, container, serverless, mạng, phân quyền, giám sát và kiểm soát chi phí. Bài này tập trung vào **cách tổ chức bucket và object của OSS theo môi trường triển khai, tenant và Region**, đồng thời xác định ranh giới bảo mật, khả năng mở rộng, phục hồi và mô hình chi phí.

## 1. Bài toán thiết kế và mục tiêu

Một sản phẩm SaaS dùng Spring Boot quản lý tài liệu, hóa đơn và ảnh cho nhiều khách hàng doanh nghiệp. Hệ thống chạy ở các môi trường `dev`, `staging` và `production`; người dùng có thể ở Việt Nam, Singapore hoặc các khu vực khác. Dữ liệu được lưu trong **Alibaba Cloud Object Storage Service (OSS)**.

Các câu hỏi cần giải quyết không chỉ là “tạo mấy bucket?”:

- Bucket production có được dùng chung với staging không?
- Tài liệu của tenant A và tenant B có thể nằm chung một bucket không? Nếu có, bảo vệ ranh giới dữ liệu bằng cách nào?
- Bucket đặt ở Region nào để đáp ứng độ trễ, yêu cầu lưu trú dữ liệu và chiến lược dự phòng?
- Khi tenant yêu cầu xóa dữ liệu hoặc chuyển Region, làm sao bảo đảm xóa/copy đầy đủ object, object versions và metadata liên quan?
- Khi ứng dụng Spring Boot được scale-out trên ECS/SAE/ACK, các instance nhận credential và quyền OSS ra sao?
- Cần làm gì để tách chi phí theo môi trường/tenant mà không tự tạo hàng nghìn bucket không cần thiết?

Một thiết kế tốt phải đồng thời đạt **cách ly hợp lý, truy cập đúng quyền, dễ vận hành, đáp ứng quy định áp dụng, mở rộng được và đo được chi phí**.

**Kết quả học tập:**

1. Hiểu phạm vi của OSS **account → Region → bucket → object key/prefix**, tránh nhầm prefix với bucket hoặc thư mục có ACL độc lập.
2. So sánh ba chiến lược tenant: **bucket dùng chung với prefix riêng**, **bucket riêng cho mỗi tenant**, và **account riêng cho nhóm tenant/đối tượng cần cách ly mạnh**.
3. Thiết kế cách tách `dev`, `staging`, `prod` và các Region với tên bucket rõ ràng.
4. Xây dựng chính sách RAM, STS, bucket policy và ứng dụng Spring Boot để chống truy cập chéo tenant.
5. Hiểu các quyết định về encryption, versioning, retention, lifecycle, replication và logging.
6. Vạch ra quy trình upload/download, di chuyển tenant, kiểm thử quyền và lập ngân sách.

**Phạm vi bài:** thiết kế kiến trúc và ví dụ tham khảo; tên API, quyền, quota, hỗ trợ replication/storage class, KMS, endpoint, giá và các giới hạn có thể khác theo Region/phiên bản dịch vụ. Trước khi triển khai production, tra cứu tài liệu Alibaba Cloud hiện hành của đúng account và Region. Mọi tên bucket, domain, tenant ID, object key trong bài chỉ là ví dụ.

## 2. Mô hình dữ liệu OSS: account, Region, bucket và object

OSS là dịch vụ **object storage**, không phải ổ đĩa block. Ứng dụng gửi yêu cầu HTTP/API để lưu hoặc đọc các object bằng **bucket** và **object key**.

Một đối tượng có thể được hình dung bằng:

```text
Account / ownership boundary
  └── Region (nơi bucket được tạo và lưu dữ liệu)
        └── Bucket (ví dụ: acme-prod-sg-docs-7f31)
              ├── tenants/t-17/invoices/2026/11/inv-001.pdf
              ├── tenants/t-17/avatars/a-01.webp
              └── tenants/t-26/invoices/2026/11/inv-002.pdf
```

Trong mô hình trên:

- **Account** sở hữu tài nguyên và là ranh giới quan trọng cho IAM, billing và vận hành.
- **Region** của bucket được chọn lúc tạo; không thể chỉ “đổi Region” của một bucket hiện hữu như sửa tag. Chuyển địa lý thường là tạo bucket đích và sao chép dữ liệu, điều chỉnh ứng dụng và quyền.
- **Bucket** là container quản trị chính cho nhiều policy và tính năng OSS: access control, encryption, versioning, lifecycle, logging, replication, CORS và những giới hạn tùy sản phẩm.
- **Object key** là tên object bên trong bucket. Chuỗi `tenants/t-17/invoices/` là **prefix trong tên key**; dấu `/` giúp tổ chức và liệt kê theo đường dẫn logic, không tự tạo thư mục có ACL riêng như filesystem truyền thống.
- **Object version** có thể tồn tại khi versioning được bật. Versioning không đồng nghĩa backup đầy đủ, và thao tác xóa thường cần hiểu cả delete marker và các phiên bản cũ.

**Tên bucket cần là duy nhất trong namespace OSS theo quy tắc dịch vụ**, vì vậy không nên đặt tên ngắn, phổ biến hoặc có thông tin nội bộ nhạy cảm. Một bucket được đặt ở một Region cụ thể; endpoint và các chính sách phụ thuộc nơi lưu dữ liệu.

### 2.1. OSS khác hệ thống file chia sẻ

| Tiêu chí | OSS object storage | NAS/file storage | ECS cloud disk |
| --- | --- | --- | --- |
| Đơn vị thao tác | Object theo key và HTTP API | File/thư mục qua giao thức file | Block device + filesystem trên máy |
| Tách dữ liệu | Bucket, prefix, object metadata và quyền | File/share permissions | Mount, partition, filesystem |
| Mở rộng | Theo khả năng dịch vụ object | Theo dịch vụ NAS và quota | Tăng disk và mở filesystem |
| Truy cập Java | OSS SDK/REST/URL ký | Java NIO qua mount tùy môi trường | `java.nio.file` trên mounted disk |
| Dùng chung nhiều ECS | API OSS cho nhiều client | Có thể mount nhiều client | Phụ thuộc loại disk và attachment |
| Phù hợp | Ảnh, tài liệu, backup, export, artifact | Shared POSIX-like files | OS disk, local filesystem workload |

Nếu ứng dụng hiện lưu file ở `/var/uploads` trên một ECS, chuyển sang OSS giúp dữ liệu ít phụ thuộc vào vòng đời instance khi Auto Scaling giảm capacity. Tuy nhiên, đổi sang OSS đòi hỏi thiết kế object key, authorization, upload lifecycle và eventual workflow; không chỉ thay `Path` thành một URL.

## 3. Ba trục thiết kế phải quyết định riêng

Ba trục quan trọng:

1. **Environment:** `dev`, `staging`, `prod`, sandbox, disaster recovery.
2. **Tenant:** khách hàng/doanh nghiệp/đơn vị dữ liệu mà ứng dụng phải cách ly.
3. **Region:** nơi bucket thực sự được tạo, gần compute hoặc theo yêu cầu dữ liệu.

Một kiến trúc có thể chọn cấu trúc như:

```mermaid
flowchart TB
    Product["SaaS document service"] --> Env["Môi trường"]
    Env --> Dev["Dev account / sandbox"]
    Env --> Stage["Staging account"]
    Env --> Prod["Production account"]
    Prod --> Sg["Region Singapore"]
    Prod --> Other["Region khác (theo chính sách)"]
    Sg --> Shared["Bucket public assets"]
    Sg --> Private["Bucket private documents"]
    Private --> TA["Prefix tenants/t-17/*"]
    Private --> TB["Prefix tenants/t-26/*"]
    Other --> DR["Bucket đích replication/DR nếu cần"]
```

Sơ đồ là ví dụ tổ chức, không quy định tất cả công ty phải có một account riêng cho mỗi Region. Trong thực tế, lựa chọn **account và bucket** phải cân bằng khả năng cách ly, quota, chi phí vận hành và mô hình tổ chức.

### 3.1. Đừng trộn mục tiêu với nhau

Việc đặt tên `prod` trong một object key không tự biến object đó thành production an toàn. Tương tự, tạo `tenants/t-17/` không tự ngăn tenant khác truy cập. Và gắn nhãn `sg` trong bucket name không di chuyển dữ liệu sang Singapore: **Region thực tế xác định khi tạo bucket**.

| Mục tiêu | Tầng kiểm soát chính | Bằng chứng cần có |
| --- | --- | --- |
| Tách production/staging | Account/bucket/role/network/config | Staging principal không đọc được prod object |
| Tách tenant | Authorization ứng dụng + RAM/bucket policy + key namespace | Tenant A không đọc/ghi/list dữ liệu B |
| Lưu tại Region đúng | Bucket Region + replication/migration policy | Metadata bucket và đối chiếu luồng dữ liệu |
| Chống lộ dữ liệu công cộng | Block Public Access, policy, signed URL | Anonymous request bị từ chối |
| Dự phòng sự cố Region | CRR/backup + runbook failover | Đã thử restore/cutover và kiểm tra RPO/RTO |
| Theo dõi chi phí tenant | Key/tags/inventory/metric và dữ liệu kế toán | Có báo cáo cost allocation nhất quán |

## 4. Thiết kế theo môi trường: dev, staging và production

Tách môi trường là cách giảm rủi ro quan trọng vì developer, pipeline và test automation thường có mức tin cậy khác production.

### 4.1. Mức cách ly tối thiểu

Một quy tắc thực dụng:

- **Production dùng bucket riêng** với quyền, encryption và logging phù hợp; không đặt file khách hàng thật chung bucket test.
- **Staging có bucket riêng**, dữ liệu giả lập hoặc đã ẩn danh, quyền hạn khác prod.
- **Development có bucket riêng hoặc sandbox riêng**, lifecycle ngắn và budget được giới hạn.
- **Shared public assets** và **private documents** nên được xem là hai nhóm dữ liệu có rủi ro truy cập khác nhau; nhiều hệ thống dùng hai bucket.
- Không dùng token/credential production trong pipeline dev để “tiện test”.
- Nếu có khả năng và tổ chức yêu cầu, tách **Alibaba Cloud account** giữa prod và non-prod để giảm blast radius.

Ví dụ đặt tên:

| Environment | Bucket minh họa | Dữ liệu | Truy cập |
| --- | --- | --- | --- |
| Dev | `acme-dev-sg-docs-7f31` | Tài liệu giả | Dev role giới hạn |
| Staging | `acme-stg-sg-docs-7f31` | Dữ liệu test/ẩn danh | CI/staging runtime role |
| Prod | `acme-prod-sg-docs-7f31` | Tài liệu thật | Prod runtime role, không public |
| Prod public | `acme-prod-sg-assets-7f31` | CSS/JS/ảnh được phép công khai | CDN/origin access theo thiết kế |
| DR | `acme-dr-other-docs-7f31` | Bản sao/backup theo chính sách | Role phục hồi riêng |

Tên `other` trong DR chỉ là ví dụ: đặt một mã Region thực tế phù hợp khi triển khai. Chuỗi `7f31` là hậu tố tránh đụng tên, không phải cơ chế bảo mật.

### 4.2. Tách account hay chỉ tách bucket?

| Mô hình | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| Một account, bucket riêng mỗi môi trường | Dễ bắt đầu, ít tổ chức account | Rủi ro IAM/administrator chung, billing khó cách ly |
| Account prod riêng, non-prod riêng | Ranh giới quyền, audit và ngân sách tốt hơn | Quản lý multi-account và pipeline phức tạp hơn |
| Account riêng từng môi trường | Cách ly hành chính mạnh | Tăng vận hành, chính sách, cross-account access |

**Định hướng:** hệ thống xử lý tài liệu khách hàng thật thường có lợi khi tách account production khỏi non-production. Nhưng tạo account riêng không miễn trừ việc hạn chế quyền, bật audit, encryption, backup và quản lý secret trong từng account.

### 4.3. Ngăn copy dữ liệu production sang staging

Một lỗi phổ biến: sao chép hàng loạt object prod sang staging rồi cho developer quyền đọc toàn bộ staging. Để giảm rủi ro:

1. Xác định chính sách dữ liệu và căn cứ xử lý dữ liệu thật.
2. Ưu tiên tạo **synthetic data**; nếu buộc dùng bản sao, thực hiện ẩn danh/pseudonymization theo yêu cầu.
3. Dùng pipeline có kiểm soát, không cấp quyền wildcard prod cho developer.
4. Ghi audit của thao tác copy và giới hạn retention dữ liệu test.
5. Kiểm thử rằng một credential của dev/staging không thể đọc bucket prod.

## 5. Ba mô hình multi-tenant trên OSS

**Tenant** là đơn vị được ứng dụng xác thực, ủy quyền và tính phí, ví dụ công ty khách hàng `t-17`. Tenant ID phải là định danh ổn định do backend quản lý, không phải một giá trị lấy trực tiếp từ query string rồi tin tưởng.

### 5.1. Mô hình A — Một bucket dùng chung, mỗi tenant một prefix

```text
bucket: acme-prod-sg-docs-7f31
  tenants/t-17/invoices/2026/11/001.pdf
  tenants/t-17/uploads/4f8c/original.jpg
  tenants/t-26/invoices/2026/11/002.pdf
  tenants/t-26/uploads/3d11/original.jpg
```

**Ưu điểm:**

- Ít bucket; dễ quản lý policy mặc định, lifecycle, logging và hạ tầng.
- Không tăng số lượng bucket theo số khách hàng; phù hợp SaaS có nhiều tenant nhỏ.
- Có thể tổ chức theo prefix để truy vấn danh sách, inventory và thực hiện tác vụ nền.

**Nhược điểm và rủi ro:**

- Bucket policy và nhiều cài đặt (versioning, encryption mặc định, replication, lifecycle cấp bucket) là **tài nguyên dùng chung**. Một thay đổi sai ảnh hưởng nhiều tenant.
- Nếu key được dựng từ `tenantId` không đáng tin, dữ liệu có thể bị lưu/đọc chéo tenant.
- Thao tác liệt kê/xóa/restore riêng một tenant cần thiết kế cẩn thận, nhất là khi có object versions.
- Phân bổ chi phí, số request và retention theo tenant cần thêm metadata, tags hoặc tracking ở ứng dụng.

**Khi phù hợp:** nhiều tenant nhỏ, yêu cầu chính sách dữ liệu tương đồng, có service backend làm lớp authorization tập trung và tổ chức đủ năng lực kiểm thử cách ly.

### 5.2. Mô hình B — Mỗi tenant một bucket

```text
acme-prod-sg-tenant17-docs-7f31
  invoices/2026/11/001.pdf
  uploads/4f8c/original.jpg

acme-prod-sg-tenant26-docs-7f31
  invoices/2026/11/002.pdf
```

**Ưu điểm:**

- Dễ áp dụng một số chính sách cấp bucket khác nhau: retention, lifecycle, logging, replication hoặc encryption.
- Phạm vi tác động của thay đổi policy có thể nhỏ hơn khi quyền được cấu hình chính xác.
- Dễ đo storage capacity theo bucket và phục hồi riêng khách hàng trong một số trường hợp.

**Nhược điểm:**

- Số bucket, policy, replication rule, alert và IaC resource tăng theo lượng tenant.
- **Quota số bucket, giới hạn API và vận hành** có thể trở thành nút thắt, cần kiểm tra giới hạn trên account/Region.
- Việc tạo tenant mới có thể cần chờ provisioning và kiểm thử policy trước khi user upload.
- Một IAM administrator hoặc policy quá rộng vẫn có thể truy cập nhiều bucket; bucket riêng **không tự tạo cách ly tuyệt đối**.

**Khi phù hợp:** ít tenant lớn hoặc nhóm tenant có yêu cầu retention/encryption/replication khác nhau đáng kể; đội vận hành có quy trình tự động cấp phát bucket và theo dõi quota.

### 5.3. Mô hình C — Account riêng theo tenant/nhóm tenant

Mỗi tenant hoặc nhóm khách hàng có thể sử dụng Alibaba Cloud account riêng theo mô hình tổ chức, kết nối qua role/cross-account access được cấp quyền.

**Ưu điểm:** ranh giới IAM, audit, ngân sách và quản trị độc lập mạnh hơn; có thể đáp ứng yêu cầu vận hành riêng.

**Nhược điểm:** provisioning, billing, cross-account roles, secrets, monitoring, keys, nâng cấp policy và hỗ trợ khách hàng phức tạp hơn rất nhiều; phải xây dựng hệ thống tổ chức account chặt chẽ.

**Khi phù hợp:** khách hàng lớn, yêu cầu hợp đồng/cách ly hành chính cụ thể, dedicated deployments hoặc một số mô hình regulated workloads. Không nhất thiết tạo account riêng cho mọi người dùng cuối nhỏ lẻ.

### 5.4. Bảng so sánh nhanh

| Tiêu chí | Shared bucket + prefix | Bucket/tenant | Account/tenant |
| --- | --- | --- | --- |
| Số bucket cần quản lý | Ít | Tăng theo tenant | Tăng theo tenant, nhiều account |
| Cách ly chính sách cấp bucket | Thấp hơn | Tốt hơn | Mạnh hơn ở cấp account |
| Quota/automation | Đơn giản | Cần theo dõi quota | Vận hành tổ chức phức tạp |
| Chi phí tenant | Cần thống kê theo prefix/tag | Dễ thống kê theo bucket hơn | Tách account/billing thuận tiện hơn |
| Retention/KMS riêng | Phải chứng minh tính năng policy đáp ứng | Linh hoạt hơn | Linh hoạt và tách quyền hơn |
| Onboarding khách mới | Chỉ tạo namespace/quyền logic | Provision bucket/policy | Provision account + các thành phần |
| Phù hợp | SaaS nhiều tenant nhỏ | Tenant lớn, nhu cầu khác nhau | Dedicated/compliance/isolation mạnh |

**Không có “một bucket cho mọi tenant” hoặc “một bucket cho mọi user” là đáp án tuyệt đối.** Kiến trúc có thể kết hợp: shared bucket cho tenant nhỏ, bucket riêng cho enterprise, account riêng cho khách yêu cầu cách ly mạnh.

## 6. Chọn Region: locality, residency, latency và DR

Region là một ràng buộc gốc của thiết kế bucket. Ví dụ backend Spring Boot chạy ở một Region, bucket OSS đặt ở Region khác:

- Mỗi lần upload/download cần trao đổi dữ liệu qua liên vùng, có thể tăng latency và network cost.
- Access path cần endpoint thích hợp; endpoint nội bộ không nhất thiết dùng được từ VPC ở Region khác.
- Tài liệu có thể phải tuân thủ yêu cầu lưu dữ liệu theo địa lý hoặc hợp đồng khách hàng.
- Cross-region replication và disaster recovery cần được thiết kế như các tính năng riêng, không mặc định có chỉ vì bucket tồn tại.

### 6.1. Ma trận quyết định Region

| Yếu tố | Câu hỏi cần trả lời | Tác động |
| --- | --- | --- |
| Vị trí compute | ECS/SAE/ACK/FC chạy ở Region nào? | Chọn bucket gần workload giảm độ trễ và traffic liên vùng |
| Vị trí người dùng | Người dùng tải ảnh/tài liệu từ đâu? | Cân nhắc CDN cho public objects hoặc mô hình download thích hợp |
| Residency | Dữ liệu có bắt buộc ở một quốc gia/khu vực? | Không bật replication/copy vượt phạm vi cho phép |
| KMS | Key phải thuộc khu vực/quyền nào? | Encryption và role có điều kiện theo Region |
| DR | RPO/RTO mong muốn khi Region gặp sự cố? | Cần replication + kiểm thử failover, không chỉ đổi DNS |
| Phí | Storage, request, transfer, replication ở Region nào? | Phân tích tổng chi phí, không chỉ storage GB |
| Sản phẩm | Loại storage class, replication, lifecycle có được hỗ trợ? | Kiểm tra feature matrix và quota |

### 6.2. Tách bucket theo Region

```text
acme-prod-sg-docs-7f31     (bucket thuộc Region A)
acme-prod-my-docs-7f31     (bucket thuộc Region B nếu được hỗ trợ)
acme-prod-dr-docs-7f31     (bucket dự phòng ở Region được phê duyệt)
```

**Quan trọng:** ký hiệu `sg`, `my` chỉ là naming convention; Region thực **phải kiểm tra trong metadata cấu hình bucket**. Đừng suy rằng mọi mã quốc gia đều là Region OSS hiện có hoặc thuộc cùng mô hình tuân thủ.

### 6.3. Đừng nhầm cross-region replication với sao lưu hoàn chỉnh

OSS có khả năng replication theo dịch vụ, nhưng cần xác minh:

- Loại replication (same-region/cross-region) và cặp Region có hỗ trợ hay không.
- Cơ chế đồng bộ object mới, thay đổi, delete markers, metadata, tags và versioning.
- Thời gian replication, monitoring backlog và xử lý lỗi.
- Quy tắc key/encryption ở bucket nguồn/đích và quyền KMS.
- Dữ liệu đã tồn tại **trước khi bật replication** có cần đồng bộ bổ sung?
- Chính sách xóa/retention ở bucket đích có đáp ứng mục tiêu phục hồi không?

Replication thường là quá trình có độ trễ và **không tự bảo đảm RPO bằng 0**. Nếu xóa nhầm object được replicate, bản sao có thể chịu tác động tùy cấu hình. Cần backup độc lập, versioning, restore test và cơ chế failover/failback.

### 6.4. Thiết kế single-writer và tránh xung đột

Một ứng dụng có thể đọc tại Region gần người dùng nhưng viết vào Region sở hữu dữ liệu (*home Region*) để giảm xung đột. Với active-active multi-region, cần định nghĩa rõ cách xử lý concurrent writes, object version, tombstone và metadata tại RDS. Không mặc định hai bucket khác Region tự hợp nhất thay đổi theo thứ tự ứng dụng mong muốn.

## 7. Đặt tên bucket và object key có thể vận hành lâu dài

Tên bucket có thể được tham chiếu trong code, endpoint, policy và log. Một lần đặt tên kém có thể gây khó khăn khi chuyển môi trường, tạo bucket mới hoặc lập báo cáo.

### 7.1. Naming convention cho bucket

Một mẫu:

```text
<organization>-<environment>-<region-tag>-<purpose>-<unique-suffix>
```

Ví dụ minh họa:

```text
acme-dev-sg-assets-7f31
acme-stg-sg-docs-7f31
acme-prod-sg-docs-7f31
acme-prod-sg-assets-7f31
```

Khi triển khai, phải tuân thủ quy tắc ký tự/độ dài/tính duy nhất tên bucket của OSS. Nói chung nên sử dụng chữ thường, chữ số và dấu gạch nối theo quy tắc dịch vụ, tránh ký tự đặc biệt, khoảng trắng, dữ liệu cá nhân hoặc thông tin bí mật. Hậu tố duy nhất giúp tránh xung đột tên, không phải bí mật và không nên thay cho access control.

**Không nhúng tên người dùng, email, mã số định danh cá nhân, tên bệnh, số hợp đồng hoặc chuỗi AccessKey vào bucket name.** Tên resource có thể xuất hiện trong URL, log, policy hoặc thông tin quan sát được.

### 7.2. Naming convention cho object key

Ví dụ trong shared bucket:

```text
tenants/<trusted-tenant-id>/<resource-type>/<year>/<month>/<uuid>.<ext>
```

Một ví dụ cụ thể:

```text
tenants/t-17/invoices/2026/11/7fa2d4c8.pdf
tenants/t-17/uploads/2026/11/bd23ae90.bin
tenants/t-26/invoices/2026/11/3c61e5ac.pdf
```

Nên ưu tiên **opaque IDs** hoặc UUID thay vì tên file do client gửi, vì:

- Tránh xung đột khi nhiều người upload `invoice.pdf`.
- Hạn chế lộ dữ liệu nhạy cảm trong URL/log.
- Giảm phụ thuộc vào cách encode dấu cách, Unicode, ký tự `/` hoặc chuỗi đáng ngờ.
- Tạo object key bất biến, dễ gắn version và idempotency token.

**Object key nên do backend xây dựng từ identity đã xác thực**, không tin một chuỗi `tenantId` trong request body/query làm bằng chứng quyền truy cập.

### 7.3. Prefix không phải thư mục bảo mật

Một prefix như `tenants/t-17/` không tự sinh ACL riêng hoặc ranh giới danh tính. Trong OSS, object namespace phần lớn là tập key; các thao tác list theo prefix giúp tìm object nhưng không tự bảo vệ tenant.

Nếu dùng bucket policy/RAM để giới hạn access theo prefix, kiểm tra riêng:

- Quyền `GetObject`, `PutObject`, `DeleteObject` trên object resource.
- Quyền liệt kê bucket theo prefix và điều kiện tương ứng được dịch vụ hỗ trợ.
- Multipart upload, copy object, tag/metadata, versioned operation và các API khác.
- Người dùng có thể đổi key đích hoặc thêm encoded delimiter để vượt qua logic ứng dụng không?
- SDK/policy có phân biệt bucket-level action và object-level action không?

Cấu hình đúng thường cần **hai lớp**: authorization tại API và policy/role giới hạn tài nguyên OSS. Không chỉ dựa vào naming convention.

## 8. Thiết kế đường truy cập từ Spring Boot tới OSS

Một kiến trúc thường gặp:

```mermaid
flowchart LR
    User["Browser/mobile"] --> API["Spring Boot API\nXác thực tenant + RBAC"]
    API --> RDS[("RDS: object metadata + owner")]
    API --> Role["Instance/Workload RAM role\ntemporary credential"]
    Role --> OSS["Private OSS Bucket\nRegion đúng"]
    API --> Url["URL ký ngắn hạn nếu cho phép"]
    Url --> User
    User -. "Upload/download trực tiếp\nchỉ khi đã được cấp quyền" .-> OSS
```

RDS có thể lưu metadata:

```text
file_id: f-001
tenant_id: t-17
bucket_id: acme-prod-sg-docs-7f31
region: <actual-region>
object_key: tenants/t-17/uploads/2026/11/uuid.bin
content_type: application/pdf
size_bytes: 123456
checksum: <expected-checksum>
status: PENDING | VERIFIED | AVAILABLE | DELETED
created_at: ...
```

**Tách object metadata trong RDS** giúp backend xác minh ai được phép đọc, kiểm soát phiên bản nghiệp vụ và phát hành URL download có hạn. OSS object key không nên là khóa thay thế toàn bộ mô hình ownership và authorization.

### 8.1. Truy cập private qua server hoặc signed URL?

Hai phương án:

| Phương án | Luồng | Ưu điểm | Rủi ro/cần bảo vệ |
| --- | --- | --- | --- |
| **Proxy qua Spring Boot** | Client → Spring Boot → OSS → Client | Backend kiểm soát đầy đủ auth/streaming | Tăng tải và egress qua compute, memory/timeout |
| **Signed URL có hạn** | Client xin quyền → API xác minh → cấp URL → client gọi OSS | Giảm bandwidth API, tải lớn hiệu quả | URL là bearer capability; cần TTL ngắn, scope đúng, tránh lộ qua log/referer |
| **STS scoped credential** | API xác thực → cấp credential tạm hạn chế quyền → client SDK upload | Phù hợp upload nhiều phần/multipart | Policy tối thiểu, thời hạn, chống scope creep, quản lý refresh/revoke |

**Không tạo signed URL trước khi kiểm tra quyền truy cập.** Một URL ký đúng mật mã vẫn có thể làm lộ dữ liệu nếu backend ký object của tenant khác do nhận key từ client mà không xác thực ownership.

### 8.2. Luồng upload trực tiếp an toàn

```mermaid
sequenceDiagram
    actor Client as Client của tenant t-17
    participant API as Spring Boot
    participant DB as RDS
    participant OSS as OSS private bucket
    participant Worker as Scanner/Verifier
    Client->>API: POST /files/upload-intents
    API->>API: Authn + authz tenant + quota
    API->>DB: Tạo file record PENDING với key do server tạo
    API-->>Client: Upload URL/STS scope ngắn hạn
    Client->>OSS: Upload đúng key, đúng method, hạn mức
    OSS-->>Client: Xác nhận nhận object
    Client->>API: POST /files/{id}/complete
    API->>OSS: HEAD/check object metadata, size, checksum
    API->>Worker: Quét nội dung hoặc kiểm tra theo policy
    Worker-->>API: VERIFIED hoặc REJECTED
    API->>DB: Mark AVAILABLE hoặc REJECTED
```

**Cần lưu ý:** Việc client gọi `complete` không đủ để tin rằng object an toàn, thuộc đúng tenant hoặc đúng checksum. Backend phải kiểm tra object thực, policy, content type, size và bước scan nếu ứng dụng yêu cầu. Nếu scanner bất đồng bộ, lưu trạng thái `PENDING/QUARANTINED` cho tới khi có kết quả; không công khai object trước khi duyệt.

### 8.3. Upload qua API backend

Với file nhỏ hoặc workflow cần kiểm soát stream, Spring Boot có thể nhận multipart file rồi upload bằng SDK. Cần:

- Giới hạn size, loại nội dung, timeout và concurrency.
- Stream dữ liệu, tránh giữ toàn bộ file lớn trong JVM heap.
- Chống zip bomb và malware theo yêu cầu sản phẩm.
- Tạo object key server-side.
- Ghi metadata RDS theo giao dịch phù hợp; xử lý các khoảng trống giữa OSS và RDS.
- Hỗ trợ retry và idempotency cho các yêu cầu upload.

Với file lớn, direct upload với signed URL/STS và multipart workflow thường phù hợp hơn, miễn kiểm soát quyền và dọn multipart uploads không hoàn tất.

## 9. Phân quyền RAM, STS, bucket policy và ACL

**Ranh giới bảo mật phải thực thi bằng chính sách thực**, không chỉ prefix.

### 9.1. Các tầng kiểm soát

| Tầng | Trách nhiệm |
| --- | --- |
| Application authn/authz | Client thuộc tenant nào? Có được xem file `f-001` không? |
| RAM role/STS | Process hoặc client được gọi hành động OSS nào, trên resource nào, trong bao lâu? |
| Bucket policy | Ai được truy cập bucket/object theo điều kiện được hỗ trợ? |
| Object/bucket ACL | Mức truy cập bổ sung theo chế độ và tính năng OSS |
| Block Public Access | Giảm nguy cơ public exposure không mong muốn |
| Encryption/KMS | Bảo vệ dữ liệu lưu trữ và phân quyền key nếu áp dụng |
| VPC/endpoint/network | Đường kết nối an toàn tới OSS; không thay authorization |

**Định hướng mặc định:** bucket lưu hóa đơn/hồ sơ khách hàng **private**, chặn truy cập public, ứng dụng nhận credential tạm qua RAM role phù hợp. Không tạo AccessKey dài hạn trong source code, user data, Docker image hoặc YAML triển khai.

### 9.2. Least privilege theo bucket và prefix

Ví dụ policy logic cho workload của tenant t-17:

```text
Allow:
  read object under bucket/private/tenants/t-17/*
  write object under bucket/private/tenants/t-17/uploads/*
Deny / not granted:
  read tenant t-26 objects
  delete bucket
  modify bucket policy
  list all objects across all tenants
  disable encryption or audit
```

Đây là **mô tả chính sách**, không phải JSON policy OSS/RAM có thể áp trực tiếp. Khi viết policy thật, dùng cú pháp Alibaba Cloud action/resource/condition chính xác cho những API cần dùng; kiểm tra cả các hành động cấp **bucket** như list và cấp **object** như get/put. Nếu cấp một RAM role chung cho toàn backend, backend phải thực thi chặt chẽ ownership theo tenant để tránh lộ dữ liệu qua lỗi ứng dụng.

Để cấp STS cho tenant/client, dùng cơ chế AssumeRole/role session và policy scope được sản phẩm hỗ trợ; không cho client tự chọn IAM policy rộng. Sau đó, **thử một request vượt quyền có chủ đích** để chứng minh tenant không thể đọc hoặc list key của tenant khác.

### 9.3. Khi nào không nên cấp trực tiếp OSS credential cho client?

Nếu ứng dụng có quy trình duyệt tài liệu, watermark, đánh giá quyền phức tạp, hoặc không thể diễn đạt chính xác quyền bằng prefix/resource policy, proxy qua API hoặc cấp **signed URL cực hẹp** sau authorization sẽ dễ kiểm soát hơn.

Một STS token cho phép `oss:GetObject` trên cả bucket dù chỉ cần một file cụ thể sẽ mở rộng bề mặt rủi ro. Thời hạn credential ngắn giúp giới hạn tác động nhưng **không sửa policy quá rộng**.

### 9.4. CORS, Referer và signed URL không thay authorization

- **CORS** chỉ quyết định liệu browser có cho JavaScript đọc response cross-origin theo policy; nó **không chặn được mọi client không phải browser**.
- **Referer-based anti-hotlinking** nếu có là biện pháp bổ sung, không chứng minh danh tính tenant.
- **Signed URL** cần được cấp sau authorization, dùng đúng method/key/expiry và điều kiện được ký; không đưa URL nhạy cảm vào analytics hoặc log công cộng.
- **Bucket name khó đoán** không phải biện pháp bảo mật.

## 10. Tích hợp Java/Spring Boot mà không tin object key từ client

Một pattern đơn giản là để backend quyết định vị trí object. Client chỉ yêu cầu upload và cung cấp metadata cần kiểm tra; **tenant ID lấy từ principal đã xác thực**, không lấy từ query `tenantId`.

### 10.1. Model và abstraction lưu trữ

```java
import java.io.InputStream;
import java.time.Instant;
import java.util.UUID;

public record ObjectLocation(
        String bucket,
        String region,
        String key) {}

public record UploadRecord(
        String fileId,
        String tenantId,
        ObjectLocation location,
        String status,
        Instant createdAt) {}

public interface ObjectStorageGateway {
    void put(ObjectLocation location, InputStream data,
             long contentLength, String contentType);
    InputStream open(ObjectLocation location);
    void delete(ObjectLocation location);
}
```

`ObjectStorageGateway` là adapter do dự án triển khai bằng **Alibaba Cloud OSS Java SDK** phù hợp. Bài học không hardcode tên class/constructor SDK theo một phiên bản chưa xác nhận. Adapter cần nhận credential từ instance/workload role provider, có retry/timeout, đóng stream, metric và logging không lộ secret.

### 10.2. Chọn bucket theo environment và Region trên server

```java
import java.util.Map;

public final class BucketRegistry {
    private final Map<String, String> bucketByEnvRegion =
            Map.of(
                "prod:sg", "acme-prod-sg-docs-7f31",
                "stg:sg",  "acme-stg-sg-docs-7f31",
                "dev:sg",  "acme-dev-sg-docs-7f31"
            );

    public String resolve(String environment, String regionTag) {
        String bucket = bucketByEnvRegion.get(
                environment + ":" + regionTag);
        if (bucket == null) {
            throw new IllegalArgumentException(
                    "Unsupported environment or region");
        }
        return bucket;
    }
}
```

Đây là ví dụ minh họa ánh xạ cố định. Trong production, mapping cần được quản lý tập trung, review, tách quyền giữa môi trường và ghi Region ID thực. **Không nhận một tên bucket tự do từ user rồi dùng server credential đọc mọi bucket**.

### 10.3. Sinh key chỉ từ tenant đáng tin cậy

```java
import java.util.UUID;

public final class ObjectKeyFactory {
    public String newUploadKey(String trustedTenantId) {
        if (trustedTenantId == null ||
                !trustedTenantId.matches("t-[a-zA-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException(
                    "Invalid internal tenant identifier");
        }
        return "tenants/" + trustedTenantId
                + "/uploads/" + UUID.randomUUID() + ".bin";
    }
}
```

Chuỗi `trustedTenantId` phải đến từ **kết quả xác thực/ủy quyền của backend hoặc registry nội bộ**, không phải raw path param. Regex minh họa chỉ kiểm tra định dạng, **không chứng minh tenant ownership**. Dùng UUID cho key, tên file gốc nên được lưu riêng dưới dạng metadata đã chuẩn hóa và kiểm soát encoding.

Đối với object đã lưu, nên truy vấn RDS theo `fileId` và `tenantId` trước, lấy bucket/key từ record, không cho client gửi arbitrary key:

```java
// Pseudocode thuộc tầng service:
FileRecord file = repository.findById(fileId);
authorization.assertCanRead(
    currentPrincipal, file.tenantId(), file.acl());
ObjectLocation location = file.location();
return storage.open(location);
```

Phần trên là pseudocode: `repository`, `authorization` và `storage` là các interface do dự án triển khai. Đừng sao chép trực tiếp vào controller rồi bỏ qua kiểm tra quyền mỗi lần gọi.

### 10.4. Cách chọn OSS endpoint

SDK thường cần **Region/endpoint đúng** với bucket. Về mặt khái niệm:

```text
Application deployed in Region R
  -> OSS bucket in Region R
  -> OSS endpoint suited to network and Region
  -> SDK with role-based temporary credentials
```

Đối với ECS trong cùng Region, có thể sử dụng internal endpoint khi dịch vụ hỗ trợ và tuyến mạng hợp lệ để tối ưu đường truyền; từ Internet, máy phát triển hay Region khác, endpoint nội bộ đó có thể không truy cập được. Không tự dựng endpoint bằng cách nối chuỗi `oss-<region>` mà chưa tra cứu host hợp lệ cho sản phẩm/Region và phương thức truy cập (virtual-hosted/path-style).

## 11. Multi-tenant authorization gắn với RDS

OSS là nơi lưu **byte object**, còn RDS thường giữ **chủ sở hữu và metadata nghiệp vụ**. Với hệ thống tài liệu, tối thiểu nên có:

| Trường | Ý nghĩa |
| --- | --- |
| `file_id` | ID opaque do hệ thống tạo, không đoán theo trình tự nếu không cần |
| `tenant_id` | Chủ sở hữu/nhóm tenant |
| `bucket_name`, `region`, `object_key` | Vị trí vật lý hiện tại |
| `object_version` nếu dùng | Version ID để đọc/khôi phục chính xác |
| `content_type` và `size_bytes` | Kiểm soát loại và kích thước |
| `checksum` | Xác minh integrity |
| `state` | PENDING, VERIFIED, AVAILABLE, DELETED/QUARANTINED |
| `created_by`, `created_at` | Audit và truy vết |
| `classification`, `retention_until` | Chính sách bảo vệ và xóa dữ liệu |

**Không lưu URL ký dài hạn vào RDS như định danh file.** Signed URL có thời hạn và có thể chứa token; lưu metadata và tạo URL mới sau mỗi lần authorization.

### 11.1. Tránh lỗi IDOR/BOLA

Nếu API nhận `GET /files/123` rồi lấy object theo `files/123` mà không kiểm tra tenant, người dùng có thể đoán ID của tenant khác (*Broken Object Level Authorization*).

Luồng an toàn:

1. Xác thực principal.
2. Xác định danh tính tenant và vai trò.
3. Truy vấn metadata theo file ID.
4. Kiểm tra file thuộc tenant hoặc có quyền chia sẻ được cấp hợp lệ.
5. Chỉ sau đó tạo signed URL hoặc stream nội dung.
6. Ghi audit ở mức phù hợp.

Một RAM role có thể chỉ giới hạn theo prefix, nhưng nếu backend dùng role có quyền nhiều tenant thì **authorization trong ứng dụng vẫn là bắt buộc**.

### 11.2. Khi có chia sẻ giữa tenant

Một số sản phẩm cho phép tenant A chia sẻ tài liệu với tenant B. Không nên sao chép file sang prefix B hoặc mở bucket public như giải pháp tắt. Thay vào đó:

- Lưu **sharing grant** trong RDS, gồm owner tenant, recipient, resource, quyền và hạn.
- Authorization kiểm tra cả ownership và grant.
- URL ký chỉ phát hành sau khi kiểm tra grant hiện còn hiệu lực.
- Có cơ chế revoke/expire grant; lưu ý signed URL đã phát hành có thể còn dùng đến khi hết hạn theo cơ chế dịch vụ.
- Nếu cần thu hồi tức thì, ưu tiên proxy/edge auth hoặc thời hạn URL rất ngắn và phương án invalidate phù hợp.

## 12. Bảo vệ dữ liệu: encryption, KMS, TLS và public access

### 12.1. Encryption at rest

OSS hỗ trợ các lựa chọn **server-side encryption** theo tính năng, có thể bao gồm mã hóa với khóa do dịch vụ quản lý hoặc tích hợp **KMS**. Chọn theo mức độ kiểm soát:

| Cơ chế | Mục tiêu | Điều phải kiểm tra |
| --- | --- | --- |
| Mã hóa server-side mặc định | Giảm rủi ro lộ dữ liệu ở tầng lưu trữ | Bucket/object có thực sự được mã hóa; loại SSE |
| SSE-KMS khi sử dụng | Quản lý truy cập key/audit/rotation theo khả năng KMS | Region của key, quyền role, quota/chi phí KMS |
| Mã hóa phía client | Chỉ client/ứng dụng được cấp key mới giải mã | Key management, mất key, metadata, tìm kiếm/preview khó hơn |
| TLS trong truyền tải | Bảo vệ dữ liệu client ↔ OSS | HTTPS endpoint, certificate validation |

**Không nhầm encryption với access control.** Dữ liệu có SSE-KMS vẫn có thể bị đọc nếu principal có cả quyền OSS và KMS tương ứng. Ngược lại, tắt hoặc xóa key sai có thể làm mất khả năng giải mã data hợp lệ.

### 12.2. Khóa khác nhau theo tenant?

- **Một key dùng chung** đơn giản nhưng blast radius lớn hơn.
- **Key riêng theo nhóm tenant hoặc bucket** có thể đáp ứng phân tách audit/quyền.
- **Key riêng từng tenant** tăng khả năng phân tách quản trị nhưng cần nhiều policy, rotation và lifecycle; có thể vướng quota/chi phí.

Chỉ chọn thiết kế khi dịch vụ OSS/KMS hỗ trợ cơ chế đang định dùng và có quy trình giữ/khôi phục key. Không xóa hoặc vô hiệu key để “xóa dữ liệu tenant” khi chưa đánh giá tác động tới tất cả object và phiên bản dùng key đó.

### 12.3. Public bucket hay private bucket cho asset?

Tách hai loại:

- **Private documents:** mặc định private, Block Public Access/bucket policy phù hợp; download qua API hoặc URL ký có hạn.
- **Public static assets:** có thể phục vụ qua CDN/OSS theo cấu hình origin bảo vệ; không nhất thiết phải mở toàn bộ bucket cho anonymous read. Dùng cơ chế truy cập origin phù hợp với CDN đang dùng.

Nếu CDN đã cache một private response nhầm, sửa policy OSS chưa chắc xóa bản copy tại edge ngay lập tức. Phải kiểm tra cache key, headers và purge/invalidation riêng. Header `Cache-Control` và CORS **không thay cho OSS policy**.

## 13. Versioning, lifecycle và xóa dữ liệu theo tenant

### 13.1. Versioning và khả năng khôi phục

Khi bật OSS versioning theo khả năng bucket, thay một object cùng key có thể tạo version mới thay vì mất version trước ngay. Xóa object theo key có thể tạo **delete marker**; version cũ vẫn có thể tồn tại.

Ưu điểm:

- Phục hồi khi người dùng/ứng dụng ghi đè nhầm.
- Hỗ trợ audit và khôi phục phiên bản tài liệu khi chính sách cho phép.

Rủi ro:

- **Chi phí lưu nhiều version** tăng theo số lần cập nhật.
- Yêu cầu xóa dữ liệu phải xử lý cả current/noncurrent versions và delete markers theo policy.
- Retention/replication/object lock có thể ngăn xóa theo chính sách.
- Versioning không bảo vệ khỏi tất cả lỗi account hoặc hành vi người có quyền cao.

### 13.2. Lifecycle policy

Ví dụ mục tiêu nghiệp vụ:

| Nhóm object | Mục tiêu lifecycle | Điều kiện cần xem |
| --- | --- | --- |
| `uploads/pending/*` | Xóa object bỏ dở sau thời gian được phê duyệt | Không xóa file đang được xử lý hợp lệ |
| `invoices/*` | Giữ theo thời hạn retention hợp đồng/quy định áp dụng | Object versions, legal hold và quyền xóa |
| `exports/temp/*` | Xóa sau 7 ngày nếu đây là chính sách đã duyệt | Người dùng cần tải về trong bao lâu? |
| `assets/versioned/*` | Chuyển class hoặc xóa theo vòng đời release | CDN/client có còn tham chiếu? |
| Noncurrent versions | Giữ hoặc xóa theo lịch có kiểm soát | Khả năng restore và policy bảo tồn |
| Incomplete multipart uploads | Dọn sau khoảng thời gian hợp lý | Không ảnh hưởng upload đang chạy |

**Các mốc ngày ở đây chỉ là ví dụ thiết kế, không phải chính sách tuân thủ bắt buộc.** Nếu tenant A yêu cầu giữ 3 năm còn tenant B chỉ 90 ngày, shared bucket cần quy tắc theo prefix/tag tương thích tính năng OSS. Nếu không thể biểu đạt/kiểm chứng an toàn bằng policy hiện có, tách bucket/tenant có thể đơn giản hơn.

### 13.3. Xóa tenant thực sự nghĩa là gì?

Không thể chỉ chạy “delete prefix” rồi kết luận đã xóa toàn bộ dữ liệu. Một tenant có thể có:

- Current object và noncurrent versions.
- Delete markers, multipart upload dở, inventory/snapshot/copy/replica.
- Log, backup RDS và metadata/URL cache.
- Bucket DR ở Region khác.
- Retention/Object Lock/legal hold ngăn xóa hoặc trì hoãn.

Quy trình xóa phải định nghĩa rõ **phạm vi**, **legal retention**, **bằng chứng xóa**, **ngoại lệ** và **thời hạn**. Không cố vượt qua retention hợp lệ chỉ để xóa ngay. Việc xóa không thể đảo ngược cần phê duyệt và audit.

## 14. Replication, backup và disaster recovery

Bucket trong một Region có thể vẫn hoạt động tốt khi ECS đơn lẻ chết, nhưng Region failure hoặc lỗi thao tác ở mức quyền cao cần kế hoạch khác.

### 14.1. Mẫu active-passive

```mermaid
flowchart TB
    AppA["Spring Boot production\nRegion A"] --> DB1[("RDS Region A")]
    AppA --> OSSA["OSS bucket chính\nRegion A"]
    OSSA -. "Replication / backup\ncó độ trễ" .-> OSSB["OSS bucket DR\nRegion B"]
    DB1 -. "Database DR riêng" .-> DB2[("RDS Region B")]
    AppB["Ứng dụng chờ phục hồi\nRegion B"] --> DB2
    AppB --> OSSB
    Operator["Runbook failover"] --> AppB
```

**Điều kiện quan trọng:** dữ liệu nghiệp vụ ở RDS và object ở OSS có thể ở những thời điểm sao chép khác nhau. Sau failover, một record RDS có thể tham chiếu object chưa tới bucket DR, hoặc ngược lại.

Cần thiết kế:

- RPO và RTO có thể đo được.
- Đối chiếu metadata RDS ↔ object inventory và cơ chế retry/backfill.
- Thứ tự khôi phục database, bucket, encryption key và service endpoint.
- Quyền role/STS của ứng dụng ở Region DR, không chỉ copy object.
- Chính sách replay/reprocess job còn dang dở.
- Kiểm thử failover/failback định kỳ với dữ liệu giả.

### 14.2. Không dùng DNS như phép màu DR

Đổi `files.example.com` sang endpoint Region B không chứng minh mọi object đã tồn tại, key KMS hợp lệ hoặc authorization database đồng bộ. Hơn nữa, URL ký thường gắn với endpoint/host/method/thời hạn theo cơ chế ký; URL cũ có thể không dùng được sau khi đổi hạ tầng. Trong runbook DR, **phát hành lại URL ký** sau khi backend chuyển và dữ liệu/role đã sẵn sàng.

## 15. Chi phí: bucket không phải đơn vị chi phí duy nhất

OSS thường tính phí dựa trên nhiều chiều:

- **Dung lượng lưu trữ** theo storage class, thời gian lưu và versioning.
- **Request API** như PUT/GET/LIST và một số loại operation khác.
- **Lưu lượng outbound** tới Internet/CDN hoặc qua Region theo mô hình dịch vụ.
- **Replication** hoặc sao chép dữ liệu giữa Region nếu bật.
- **KMS** requests/key usage nếu dùng SSE-KMS.
- **Lifecycle/storage class retrieval** hoặc minimum storage duration theo loại class.
- **Monitoring, inventory, log và các dịch vụ liên quan**.

Một bucket riêng cho mỗi tenant không nhất thiết làm tổng byte dữ liệu giảm; đôi khi số rule/log/policy tăng khiến vận hành tốn kém hơn. Bucket dùng chung cũng không tự tạo khả năng phân bổ phí chính xác theo tenant.

### 15.1. Phân bổ chi phí tenant

Có thể kết hợp:

1. Ghi `tenant_id` vào metadata RDS cho mỗi file.
2. Gắn object tags theo tenant/cost center nếu dịch vụ và quy tắc tag cho phép.
3. Tổng hợp storage bytes theo prefix hoặc OSS inventory phục vụ phân tích.
4. Theo dõi request count và byte outbound từ ứng dụng/CDN/log phù hợp.
5. Đối chiếu báo cáo nội bộ với hóa đơn thực tế, lưu ý cách tính request/replication khác nhau.

**Ví dụ cách tính khái niệm:**

```text
cost_tenant =
    storage_gib_month * price_storage
  + request_count_by_type * price_request
  + outbound_gb * price_egress
  + replication_and_kms_allocation
  + shared_operational_overhead
```

Công thức mang tính quản trị, không phải bảng giá chính thức. Với shared bucket, một số khoản như replication, list/inventory và logging cần quy tắc phân bổ. Đừng báo cho tenant “phí = dung lượng * giá/GiB” rồi bỏ qua traffic, versioning và retrieval cost.

### 15.2. Chọn storage class theo vòng đời

Dữ liệu truy cập thường xuyên có yêu cầu latency khác archive. Khi chuyển sang class lưu trữ tiết kiệm hơn, xem minimum retention, request retrieval, thời gian khôi phục và chi phí. Nếu người dùng muốn tải hóa đơn ngay lập tức, lưu mọi invoice trong class yêu cầu restore trước có thể làm trải nghiệm không đáp ứng SLA.

Một số storage class/tính năng có hỗ trợ Region và điều kiện khác nhau; kiểm tra tại thời điểm thiết kế. Lifecycle policy nên phản ánh **access pattern thực**, không chỉ mục tiêu giảm phí.

## 16. Vận hành multi-account và multi-Region bằng IaC

Tự tạo bucket bằng tay khi có tenant mới dễ sinh lệch cấu hình. Hệ thống nên có **mẫu khai báo** được quản lý trong Git và công cụ phù hợp, ví dụ Terraform provider cho Alibaba Cloud hoặc Resource Orchestration Service (ROS).

Một schema cấu hình khái niệm:

```yaml
# Pseudocode manifest; KHÔNG phải schema Terraform/ROS chính thức.
environment: prod
region: approved-region-id
purpose: private-documents
bucket_name: acme-prod-sg-docs-7f31
visibility: private
block_public_access: enabled
server_side_encryption: required
versioning: enabled_if_approved
access_logging: required
object_key_pattern: tenants/<trusted-tenant-id>/<type>/<uuid>
replication:
  enabled: false
  approval_required: true
lifecycle:
  - category: temporary-exports
    retention_days: approved_by_policy
```

**Không áp trực tiếp YAML này lên Alibaba Cloud:** nó là hợp đồng kiến trúc để đội phát triển chuyển thành IaC/policy phù hợp. Trước khi xây dựng module, tra cứu provider schema, action/resource/condition của RAM, quota và supported features của Region.

### 16.1. Kiểm soát cấu hình lệch (*configuration drift*)

Kiểm tra thường xuyên:

- Bucket policy có bị mở thành public hoặc bị thêm anonymous ACL không?
- Account/role production có bị cấp wildcard không?
- Encryption, versioning, logging, retention có bị thay đổi?
- Bucket DR có replication status đúng và có lỗi không?
- Có bucket mới không thuộc inventory, không có owner/tag?
- Có credential lâu hạn còn trong CI/instance?
- Các môi trường có bị trỏ nhầm tới bucket của nhau?
- Có resource vượt quota hoặc lưu ở Region không được phê duyệt?

Có thể dùng ActionTrail/audit và monitoring theo khả năng OSS/Alibaba Cloud để ghi lại thay đổi; alert theo mức rủi ro. Không chỉ tìm bucket public bằng một lần kiểm tra ban đầu, vì cấu hình có thể trôi sau nhiều bản release.

## 17. Di chuyển từ shared bucket sang dedicated bucket

Một tenant lớn bắt đầu yêu cầu bucket riêng, key KMS riêng và retention khác. Di chuyển không chỉ là copy object:

1. **Khảo sát:** số object, dung lượng, current/noncurrent versions, tags, ACL, metadata, multipart uploads, lifecycle, encryption.
2. **Tạo bucket đích:** đúng account/Region, policy private, role, KMS, logging, lifecycle và quota.
3. **Lập mapping:** `file_id → source bucket/key/version → destination bucket/key/version`, lưu trong hệ thống quản lý migration.
4. **Sao chép dữ liệu:** dùng OSS API/batch copy/replication phù hợp, quan sát quyền, checksum, retry và chi phí liên vùng.
5. **Đồng bộ thay đổi:** trong lúc copy, dữ liệu mới vẫn được upload; cần dual-write có kiểm soát, change log hoặc cửa sổ freeze.
6. **Đối chiếu:** số lượng, size, checksum và quyền; không coi HTTP 200 của copy là toàn bộ migration đã hoàn tất.
7. **Cutover:** ứng dụng chuyển metadata/registry để file của tenant dùng bucket mới; phát hành URL ký từ nơi mới.
8. **Theo dõi:** đọc/ghi/404/403, CDN cache, replication lag, business metrics và log.
9. **Rollback:** còn thời gian giữ bucket cũ, có kế hoạch chuyển lại metadata nếu phát hiện sai.
10. **Dọn tài nguyên:** xóa data source khi được phê duyệt, bao gồm versions/replicas theo retention; cập nhật cost allocation và IaC.

### 17.1. Lưu ý dual-write và tính nhất quán

Dual-write OSS A và B không phải atomic transaction. Có thể upload A thành công nhưng B thất bại, hoặc ngược lại. Tốt hơn nên dùng **một nguồn ghi chính**, lưu event/outbox và đồng bộ có retry/idempotency. Cutover chỉ sau khi so sánh dữ liệu đã được làm đầy và yêu cầu lag thỏa đáng.

### 17.2. Di chuyển Region theo yêu cầu residency

Nếu tenant yêu cầu dữ liệu chỉ nằm ở Region X, kiểm tra cả:

- Bản gốc/bản sao/backup còn ở Region Y không?
- Replication policy hoặc log chứa dữ liệu nhạy cảm có rời X không?
- KMS key và chính sách key access ở đâu?
- CDN cache hoặc tải qua endpoint trung gian có ảnh hưởng chính sách không?
- Record RDS và search index chứa metadata/file contents nằm ở đâu?

**Vị trí bucket không phải bằng chứng duy nhất về data residency**. Kết luận tuân thủ cần đánh giá toàn bộ luồng dữ liệu và yêu cầu pháp lý/hợp đồng áp dụng.

## 18. Ba kịch bản kiến trúc thực tế

### 18.1. SaaS nhiều tenant nhỏ

**Đầu bài:** 2.000 doanh nghiệp dùng phần mềm quản lý hóa đơn, mỗi doanh nghiệp có lượng file nhỏ, chính sách lưu giữ gần giống nhau.

**Phương án khởi điểm:** bucket private chung theo environment và Region, dùng `tenants/<id>/*`; metadata/authorization trong Spring Boot + RDS. Quyền OSS của runtime giới hạn tới bucket, client chỉ dùng URL ký sau kiểm tra permission. Có inventory, tagging, audit, versioning/lifecycle theo chính sách chung.

**Khi nào phải thay:** tenant nào yêu cầu retention hoặc encryption khác không biểu đạt an toàn trong shared bucket, hoặc cần tách ranh giới quản trị rõ hơn, hãy đưa sang dedicated bucket/account.

### 18.2. Tenant enterprise cần isolation cao

**Đầu bài:** 20 khách hàng lớn, mỗi khách có cam kết data retention, encryption và audit khác nhau.

**Phương án:** bucket riêng cho tenant trong account production hoặc account dedicated theo yêu cầu. Dùng provisioning module riêng cho bucket policy, KMS, logging, lifecycle, quota, DR và cảnh báo. Ứng dụng đọc registry `tenant → bucket/Region` và cấm client sửa mapping.

**Đánh đổi:** bucket/policy tăng, điều phối nhiều resource; phải xây dựng tự động onboarding/offboarding trước khi số tenant tăng.

### 18.3. Nền tảng bán hàng có public asset toàn cầu

**Đầu bài:** ảnh sản phẩm public và tài liệu invoice private.

**Phương án:**

- Public product assets dùng bucket/namespace riêng, có CDN và cache key/TTL phù hợp.
- Invoices dùng bucket private, server-side authorization và URL download ngắn hạn.
- Region của bucket private theo nơi đặt compute và yêu cầu dữ liệu, còn content distribution public có thể dùng CDN theo chính sách.
- Không áp quy tắc cache `public, max-age=1y` cho API download invoice hoặc response cá nhân hóa.

**Đánh đổi:** hai luồng bảo mật và invalidation khác nhau; cần phân biệt logs/cost trong vận hành.

## 19. Lab: tạo mô hình bucket theo môi trường, tenant và Region

**Mục tiêu lab:** kiểm chứng một thiết kế OSS an toàn, không rò rỉ dữ liệu giữa `dev`, `prod` hoặc giữa tenant `t-17`, `t-26`; đồng thời phân tích lợi ích và giới hạn của prefix isolation.

**Điều kiện:** tài khoản Alibaba Cloud lab được cấp quyền hợp lệ, ngân sách phù hợp, ít nhất một Region OSS được hỗ trợ, công cụ kiểm tra OSS API/SDK và ứng dụng giả lập có hai principal tenant. Không dùng dữ liệu hoặc credential production. Nếu không được phép tạo nhiều account/Region, chỉ kiểm thử một số nhánh thực tế và ghi rõ phần thiết kế chưa triển khai.

### 19.1. Giai đoạn 1 — Lập bảng phân loại

```text
Environment: dev, prod
Tenant IDs: t-17, t-26
Object categories: invoices, avatars, temp-exports
Region: approved lab region
Confidentiality: private invoices, public demo assets
Retention: invoices theo policy lab; temp exports ngắn hạn
```

Chọn bucket name hợp lệ, duy nhất và có owner/tag. Tạo một bucket lab cho dev và một bucket lab cho prod, **hoặc** mô phỏng prod bằng environment riêng trong sandbox nếu không được phép tạo production thực.

### 19.2. Giai đoạn 2 — Policy mặc định

1. Đặt bucket chứa documents ở chế độ private, bật các cơ chế chặn public access được hỗ trợ.
2. Cấu hình encryption phù hợp Region và budget.
3. Cấp RAM role ứng dụng với đúng quyền cần thiết; không cấp quyền xóa bucket hoặc sửa policy.
4. Tạo ít nhất hai object test:

```text
tenants/t-17/invoices/lab-a.pdf
tenants/t-26/invoices/lab-b.pdf
```

5. Dùng hai principal của ứng dụng, mỗi principal chỉ có quyền đọc file của tenant mình.
6. Test truy vấn file ID của tenant khác và URL/key trực tiếp: phải bị từ chối qua API và không được nhận credential quá rộng.

### 19.3. Giai đoạn 3 — Upload/download và kiểm tra CORS

1. Client t-17 xin upload intent.
2. Backend xác định tenant từ principal, sinh key dưới `tenants/t-17/*`.
3. Client upload file giả bằng signed URL hoặc cơ chế STS scoped.
4. Backend xác nhận kích thước, checksum và chuyển trạng thái AVAILABLE.
5. Client t-17 tải đúng file sau authorization.
6. Client t-26 thử tải bằng file ID của t-17: API không cấp URL.
7. Kiểm tra anonymous GET bucket/object và request từ browser khác origin.
8. Đánh giá CORS không phải authorization; không dùng kết quả “browser chặn” làm bằng chứng private object an toàn.

### 19.4. Giai đoạn 4 — Quy tắc lifecycle và chi phí

1. Tạo file thử trong prefix `temp-exports/` và một lifecycle rule theo thời hạn lab được phê duyệt.
2. Nếu bật versioning, tạo hai version của một key test và xác minh cách liệt kê/khôi phục.
3. Đo dung lượng, số object và số request giả trong khoảng kiểm tra.
4. Tính chi phí tương đối theo storage/requests/traffic/replication.
5. Thử mô hình chuyển tenant t-26 sang bucket riêng bằng **dữ liệu giả**, kiểm tra mapping trước/sau.
6. Xóa resources lab theo policy; không xóa dữ liệu thật hoặc key dùng chung.

### 19.5. Bằng chứng cần lưu

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Bucket dev/prod tách | Role dev không đọc được prod bucket |
| Bucket private | Anonymous access bị chặn |
| Tenant t-17 upload | Key do backend tạo, thuộc prefix t-17 |
| Tenant t-26 đọc file t-17 qua API | Authorization từ chối |
| STS/signed URL scoped | Không cấp quyền list/get tenant khác |
| Object version | Các version được quản lý đúng policy |
| Lifecycle | Rule chỉ áp nhóm key/tags đã được phê duyệt |
| Encryption | Metadata/config phản ánh trạng thái đã định |
| Cost allocation | Biết phân biệt storage, request, traffic và chi phí chung |
| Region | Bucket thực thuộc Region đã chọn, không suy từ tên |
| Migration lab | Object số lượng/size/checksum đúng sau copy |
| Cleanup | Không còn bucket, object, token hoặc tài nguyên lab không được kiểm soát |

## 20. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| User t-26 đọc được file t-17 | IDOR/BOLA hoặc backend role rộng, key client-controlled | Kiểm tra authorization, RDS metadata, RAM/bucket policy |
| Anonymous GET thành công | Bucket/object policy hoặc ACL public | Kiểm tra Block Public Access, bucket policy và ACL |
| Upload 403 | Role/policy sai resource/action, hết hạn URL, endpoint sai | Xem request ID, key, expiry và principal |
| ListObjects lộ key tenant khác | Bucket-level list permission quá rộng, filter prefix chỉ ở UI | Kiểm tra ListBucket permissions và condition |
| CORS lỗi nhưng curl tải được | Browser-origin policy, không phải network auth | CORS rules/preflight và request headers |
| Signed URL hết hạn sớm | Clock skew, TTL, URL bị encode lại, credential hết hạn | Theo dõi thời điểm ký, method/key/host |
| File OSS tồn tại nhưng RDS vẫn PENDING | Callback/verify worker lỗi, event mất | Kiểm tra HEAD/checksum, retry/outbox, trạng thái record |
| RDS AVAILABLE nhưng OSS 404 | Copy fail, xóa nhầm, Region/bucket/key sai | RDS mapping, object existence, version/delete marker |
| Ảnh public không cập nhật | CDN/browser cache hoặc URL không version hóa | Cache-Control, CDN purge/key và object version |
| Chi phí tăng | Versioning, traffic, requests, replication, incomplete multipart | Báo cáo storage classes, inventory, CDN/OSS billing |
| Replication không đầy đủ | Policy/source object, lỗi quyền/KMS, backlog | Kiểm tra replication status và source/destination |
| Lỗi SSE-KMS khi GET | KMS permissions/key state/Region sai | Audit key/role và policy |
| Dữ liệu tenant bị xóa chưa hết | Noncurrent versions, replicas, backup, legal retention | Lập inventory, restore/retention plan |
| Bucket tạo nhầm Region | Registry/config sai hoặc chọn Region không đúng | Metadata bucket/endpoint, mapping trong app |
| Khó đổi bucket name | Name ảnh hưởng endpoint/policy, không phải thuộc tính rename tùy ý | Tạo bucket mới + migration/cutover theo quy trình |

**Quy trình điều tra từng tầng:**

1. Xác định principal, tenant, environment và Region của request.
2. Kiểm tra API authorization, metadata file owner trong RDS.
3. Xác định bucket/key/version/endpoint thực tế đã được sử dụng.
4. Kiểm tra RAM role/STS policy, bucket policy, ACL, encryption/KMS.
5. Nếu request dùng signed URL, xem method, expiry, host, headers và thời gian hệ thống.
6. Kiểm tra object tồn tại, versioning/delete marker, lifecycle và replication.
7. Nếu có CDN, xác định response trả từ edge hay OSS origin; kiểm tra cache policy.
8. Xử lý nguyên nhân gốc, không mở bucket public hoặc cấp `oss:*` để né lỗi 403.
9. Thử lại bằng cả principal hợp lệ và principal không có quyền, ghi audit/sự kiện.

## 21. Checklist đưa vào production

- [ ] Mỗi environment có bucket/role hoặc account isolation đã được review.
- [ ] Mô hình tenant (shared-prefix, per-bucket hay per-account) được chọn dựa trên rủi ro, quota và chi phí.
- [ ] Tenant ID do backend tin cậy cấp; object key không nhận trực tiếp từ input client.
- [ ] Bucket Region được chọn theo compute, data residency, latency và kế hoạch DR.
- [ ] Private document bucket không anonymous; Block Public Access và access policy được kiểm thử.
- [ ] Có least-privilege RAM role/STS, không lưu AccessKey dài hạn trong mã/CI/JAR.
- [ ] Bucket/object access policy được kiểm tra cả GET/PUT/DELETE/LIST/COPY/MULTIPART/VERSION.
- [ ] Ứng dụng xác thực ownership trong RDS trước mọi download, signed URL hoặc STS.
- [ ] Signed URL ngắn hạn, scope chặt, không đưa token lên analytics hoặc logs.
- [ ] Encryption at rest và TLS được kiểm tra; KMS có quyền và cơ chế khôi phục key.
- [ ] Lifecycle/versioning/retention được duyệt theo dữ liệu thật và tuân thủ.
- [ ] Có quy trình xóa tenant gồm object versions, replicas, multipart uploads, backups và metadata.
- [ ] Có audit/log, phát hiện cấu hình public hoặc policy drift, cảnh báo chi phí.
- [ ] Replication/DR được thử phục hồi, không mặc định RPO=0.
- [ ] Có phương án migration bucket/Region và rollback theo object inventory.
- [ ] Các loại file được kiểm tra size, content type, checksum và malware nếu cần.
- [ ] Có chính sách quota tenant, rate limiting, multipart cleanup và lifecycle.
- [ ] Cost allocation phân biệt storage, requests, traffic, KMS, replication, lifecycle/retrieval.
- [ ] IaC/provisioning module được review, tagging/owner rõ, quota được giám sát.
- [ ] Test hai tenant và hai environment chứng minh không có cross-tenant/cross-env access.

## 22. Câu hỏi ôn tập và tình huống thiết kế

1. OSS bucket, object key, prefix và Region khác nhau thế nào?
2. Vì sao chỉ có `tenants/t-17/` không chứng minh dữ liệu đã được cách ly?
3. Khi có 5.000 tenant nhỏ cùng retention, vì sao shared bucket có thể hợp lý hơn bucket/tenant?
4. Khi tenant enterprise yêu cầu encryption và retention riêng, phương án bucket/tenant hoặc account/tenant mang lại lợi ích gì?
5. Vì sao bạn không nên đặt dữ liệu production và staging trong cùng bucket?
6. Một backend có quyền đọc cả bucket có thể làm lộ dữ liệu chéo tenant theo những đường nào?
7. Vì sao nên lưu file metadata/tenant owner trong RDS thay vì tin một key do client cung cấp?
8. CORS khác access control OSS như thế nào?
9. Signed URL và STS có điểm mạnh gì, và điều gì vẫn cần authorization phía Spring Boot?
10. Vì sao đặt tên bucket có chữ `sg` không chứng minh dữ liệu đã ở một Region mong muốn?
11. Cross-region replication có đáp ứng RPO=0 và thay thế backup không? Tại sao?
12. Khi bật versioning, xóa object key có chắc mọi phiên bản đã được xóa không?
13. Làm sao đảm bảo yêu cầu xóa dữ liệu tenant được thực thi cả trên bucket DR và metadata?
14. Nếu tenant chuyển từ shared prefix sang dedicated bucket, phải xử lý những gì ngoài copy object?
15. Những chi phí nào có thể phát sinh ngoài số byte đang lưu?
16. Vì sao một URL ký đã phát hành có thể gây khó khăn khi thu hồi quyền ngay lập tức?
17. Một KMS key bị vô hiệu hóa có thể ảnh hưởng những tenant nào? Thiết kế giảm blast radius?
18. Khi Spring Boot scale-out, nên dùng RAM role/temporary credentials như thế nào?
19. Làm sao xác minh tenant t-26 **không** thể list hoặc GET object t-17?
20. Khi nào nên dùng NAS thay vì OSS, và khi nào cloud disk ECS phù hợp hơn?

**Bài tập tổng hợp:** Thiết kế nền tảng `document-service` phục vụ 800 tenant nhỏ và 12 khách enterprise. Hệ thống có prod/staging, người dùng thuộc nhiều khu vực, backend Spring Boot chạy qua ECS/ALB, metadata lưu RDS. Đề xuất tên bucket, Region mapping, tenant model, RAM/STS, object key, upload/download, encryption, versioning/lifecycle, replication/DR, chi phí và quy trình xóa/migration tenant. Giải thích ít nhất hai phương án và lý do chọn phương án cuối.

**Tiêu chí đạt:** học viên chỉ ra được ranh giới giữa **quy ước tên**, **phân quyền thực**, **khu vực lưu trữ** và **chính sách vòng đời**; kiểm chứng được hai principal không truy cập chéo; và có runbook cho onboarding, restore, migration, cost reporting và xóa tenant.

## 23. Tài liệu chính thức cần đối chiếu

Ưu tiên tài liệu Alibaba Cloud theo đúng Region/phiên bản:

- **Alibaba Cloud OSS — Buckets và Regions:** tạo bucket, naming rules, endpoints, quota, permissions và các tính năng theo Region.
- **OSS Access Control / Block Public Access / Bucket Policy / ACL:** anonymous access, cross-account access, object-level authorization và điều kiện policy.
- **Alibaba Cloud RAM / STS / ECS instance roles:** temporary credentials, AssumeRole, scope resource theo object prefix và quyền list.
- **OSS Java SDK:** credential providers, upload/download/multipart, presigned URLs, metadata, checksum, timeout/retry.
- **OSS Server-Side Encryption / KMS:** SSE options, key permissions, audit, Region availability và chi phí.
- **OSS Versioning / Lifecycle / Object Lock:** version IDs, delete markers, noncurrent versions, retention, legal hold và object deletion.
- **OSS Replication / Backup / Disaster Recovery:** cross-region replication, độ trễ, object historical sync, failover/failback và consistency.
- **OSS Inventory / Monitoring / Billing:** storage classes, object counts/bytes, request metrics, usage reports, budget, replication cost.
- **Alibaba Cloud ECS/SAE/ACK/FC và VPC:** internal endpoints, network routing, role credentials và đường truy cập giữa compute và OSS.
- **Spring Boot / Java security:** file upload validation, business authorization/IDOR prevention, streaming, audit và quản lý metadata trong RDS.

**Nguyên tắc cuối cùng:** **Bucket tách tài nguyên; prefix tổ chức object; IAM/policy và ứng dụng mới thực sự thực thi quyền; Region quyết định nơi dữ liệu được lưu; lifecycle/replication quyết định vòng đời và khả năng phục hồi.** Chỉ khi các lớp này khớp với nhau, thiết kế OSS cho nhiều môi trường, tenant và khu vực mới vừa an toàn vừa vận hành hiệu quả.
