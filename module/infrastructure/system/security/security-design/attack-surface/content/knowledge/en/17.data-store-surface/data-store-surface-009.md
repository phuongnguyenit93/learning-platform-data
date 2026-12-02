# Object storage: kiểm soát quyền truy cập và bảo vệ dữ liệu dạng đối tượng

Object storage là mô hình lưu dữ liệu dưới dạng các đối tượng độc lập trong một vùng lưu trữ logic, thường được gọi là bucket hoặc container. Mỗi object thường gồm nội dung dữ liệu, một định danh/key và metadata. Ứng dụng truy cập object qua API hoặc endpoint của nhà cung cấp cloud thay vì thao tác trực tiếp với block device hay filesystem truyền thống. Mô hình này phù hợp với ảnh, video, tài liệu, log, bản sao lưu, artifact, dữ liệu phân tích và nội dung tĩnh của website.

Object storage là một phần quan trọng của **data store attack surface** vì dữ liệu có thể được truy cập từ nhiều workload, user, account, project hoặc dịch vụ bên ngoài. Một bucket public ngoài chủ đích, policy quá rộng, signed URL bị lộ, service account có quyền đọc toàn bộ dữ liệu hoặc replication sai phạm vi đều có thể tạo đường rò rỉ. Quyền ghi cũng quan trọng: attacker có thể thay nội dung, ghi đè object, đưa nội dung độc hại vào pipeline xử lý hoặc xóa dữ liệu và bản sao.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần kiểm kê object storage từ bucket/container đến từng nhóm dữ liệu, policy, identity, endpoint, key mã hóa, replication và quy trình lifecycle. Mục tiêu là xác định dữ liệu nào tồn tại, ai có thể đọc/ghi/xóa/chia sẻ, dữ liệu đi qua những dịch vụ nào, bản sao được lưu ở đâu và bằng chứng truy cập có được ghi nhận hay không. Một thiết kế tốt kết hợp phân loại dữ liệu, quyền tối thiểu, ranh giới tenant, mã hóa, retention, logging và kiểm soát đường phân phối.

## 1. Object storage là gì?

Trong object storage, dữ liệu được lưu thành object. Một object thường có:

- **Object key/name:** định danh object trong bucket/container.
- **Object data:** nội dung thực tế, ví dụ ảnh, file PDF, archive hoặc bản backup.
- **Metadata:** thông tin mô tả như Content-Type, kích thước, thời gian tạo, checksum hoặc custom metadata.
- **Version:** phiên bản của object nếu dịch vụ hỗ trợ versioning.
- **Policy/context:** quyền truy cập có hiệu lực từ identity policy, resource policy, ACL hoặc cơ chế tương đương.

Bucket/container là vùng chứa object và thường là nơi cấu hình policy, versioning, lifecycle, encryption, logging, replication và network access. Cấu trúc object key có thể trông giống đường dẫn thư mục, nhưng trong nhiều hệ thống đây chỉ là chuỗi định danh có prefix. Prefix không mặc nhiên là thư mục hoặc ranh giới bảo mật.

### 1.1. Object storage khác file storage và block storage

| Mô hình | Cách lưu | Truy cập thường gặp | Ví dụ sử dụng |
|---|---|---|---|
| Object storage | Object với key và metadata trong bucket/container | HTTP API, SDK, CLI, endpoint của cloud | Ảnh, tài liệu, log, backup, artifact, data lake |
| File storage | File và directory theo cây filesystem | SMB, NFS hoặc file protocol | Shared drive, home directory, ứng dụng cần filesystem semantics |
| Block storage | Các block dữ liệu được trình bày như volume | Block device gắn vào VM/server | Disk hệ điều hành, database volume, transactional workload |

Object storage thường có khả năng mở rộng lớn và tích hợp tốt với dịch vụ cloud, nhưng ứng dụng cần hiểu API semantics, consistency, versioning, metadata và policy của nhà cung cấp. Không nên gắn bucket như một filesystem rồi giả định mọi hành vi rename, lock hoặc permission giống file server.

## 2. Mô hình của các nhà cung cấp cloud

Các nền tảng dùng tên và mô hình quản trị khác nhau:

| Nhà cung cấp | Vùng chứa | Định danh object | Các cơ chế quyền thường gặp |
|---|---|---|---|
| AWS | S3 bucket | Object key | IAM policy, bucket policy, access point policy, ACL trong các trường hợp còn dùng |
| Google Cloud | Cloud Storage bucket | Object name | IAM policy ở bucket/project, uniform bucket-level access hoặc ACL trong cấu hình tương thích |
| Microsoft Azure | Storage account và Blob container | Blob name | Azure RBAC, role assignment, container access level, SAS và cơ chế authorization của Storage |

Không nên coi bucket, container và storage account là cùng một cấp tài nguyên. Một storage account Azure có thể chứa nhiều dịch vụ và container; AWS S3 bucket và Google Cloud bucket có mô hình riêng. Khi kiểm kê đa cloud, hãy ghi đúng cấp resource, principal, policy và endpoint.

## 3. Xác định object storage attack surface

Một luồng object storage điển hình:

~~~mermaid
flowchart LR
    User["Người dùng / đối tác"] --> App["Ứng dụng và API"]
    App -->|Upload / download| Bucket["Bucket / container"]
    Bucket --> Event["Event notification"]
    Event --> Worker["Worker / serverless processor"]
    Worker --> Scan["Scan / transform / index"]
    Scan --> Approved["Approved object store"]
    Approved --> CDN["CDN / download endpoint"]
    CDN --> Browser["Người nhận nội dung"]
    Bucket --> Backup["Replication / backup"]
    Bucket --> Audit["Access logs / audit events"]
    App --> Identity["Workload identity"]
    Identity --> Bucket
~~~

Các ranh giới tin cậy cần được ghi nhận:

- User hoặc đối tác gửi object vào ứng dụng.
- API xác thực caller và quyết định tenant/object scope.
- Workload identity truy cập bucket.
- Object storage áp dụng policy và encryption.
- Event notification kích hoạt worker xử lý dữ liệu không tin cậy.
- Worker ghi kết quả sang vùng lưu trữ khác.
- CDN hoặc signed URL phân phối object ra ngoài.
- Replication đưa dữ liệu sang account, project hoặc region khác.
- Audit/log pipeline lưu dấu vết truy cập.

Một bucket không phải lúc nào cũng là điểm cuối của luồng dữ liệu. Object có thể được copy, transform, export, replicate, index, preview hoặc gửi đến hệ thống bên thứ ba. Cần inventory cả các bản sao và consumer.

### 3.1. Nguồn phát hiện

- Cloud asset inventory và resource manager.
- IaC repository, module storage và deployment pipeline.
- Bucket/container policy, ACL và access point.
- IAM binding, service account, managed identity và role assignment.
- Storage access log, data access audit và event notification.
- CDN, static website, custom domain, DNS và signed URL service.
- Backup, replication, lifecycle và data export configuration.
- Secret manager/KMS và key policy.
- Ứng dụng, SDK, environment variable và storage endpoint được cấu hình.
- Ticket/data catalog ghi nhận owner, classification và retention.

Chỉ xem cấu hình trong IaC là chưa đủ. Bucket có thể được tạo thủ công, policy có thể thay đổi qua console hoặc một dịch vụ managed có thể tạo object/bucket phụ. Cần đối chiếu desired state với inventory thực tế của cloud.

## 4. Inventory cho bucket và object

Inventory nên phản ánh tài sản, dữ liệu, quyền và cách phân phối.

| Trường | Nội dung cần ghi |
|---|---|
| Storage ID | Resource ID đầy đủ của bucket/container/storage account |
| Provider and scope | Nhà cung cấp, organization/account/project/subscription và region |
| Name and endpoint | Bucket/container name, endpoint, custom domain và access point |
| Owner | Business owner, technical owner và nhóm vận hành |
| Purpose | Mục đích lưu trữ và ứng dụng sử dụng |
| Data classification | Public, internal, confidential, restricted hoặc phân loại của tổ chức |
| Data subjects | Loại dữ liệu cá nhân, khách hàng, tài chính, log hoặc dữ liệu hệ thống nếu có |
| Access model | IAM, resource policy, ACL, SAS/signed URL, access point và public access |
| Principals | User, group, service account, workload identity và external principal |
| Network exposure | Public endpoint, private endpoint, VPC endpoint, firewall và CDN |
| Encryption | TLS, encryption at rest, key type, KMS key reference và key owner |
| Versioning/retention | Versioning, soft delete, object lock, legal hold và lifecycle |
| Replication/backup | Destination, account/project, region, key và retention |
| Events/integrations | Queue, function, worker, data pipeline và third-party consumer |
| Logging | Data access audit, storage access log, retention và log destination |
| Public distribution | Website hosting, CDN, signed URL và cache policy |
| Lifecycle | Active, archived, migration, pending deletion hoặc decommissioned |
| Evidence/review | Policy snapshot, audit evidence, last review và remediation owner |

Không lưu object content, secret, signed URL hoặc token vào inventory. Với dữ liệu nhạy cảm, dùng resource ID, prefix đã phân loại, data catalog reference và metadata tối thiểu.

## 5. Phân loại dữ liệu và mục đích lưu trữ

Không thể áp dụng cùng một policy cho mọi bucket. Ảnh website public, bản backup database, log bảo mật và tài liệu khách hàng có nhu cầu truy cập, retention và phân phối khác nhau.

Một phân loại thực tế có thể gồm:

- **Public:** nội dung được phép công bố, ví dụ ảnh và tài liệu marketing đã duyệt.
- **Internal:** tài liệu dùng trong tổ chức, không dành cho truy cập Internet công khai.
- **Confidential:** dữ liệu khách hàng, hợp đồng, báo cáo nội bộ hoặc dữ liệu kinh doanh nhạy cảm.
- **Restricted:** credential, bản backup có dữ liệu nhạy cảm, dữ liệu được quản lý bởi yêu cầu pháp lý hoặc dữ liệu có tác động cao nếu bị lộ.

Phân loại phải gắn với owner và mục đích. Một bucket chứa nhiều loại dữ liệu có thể cần tách thành các bucket/container hoặc prefix với policy được kiểm soát. Nếu dùng prefix, cần xác minh policy thực sự giới hạn principal theo prefix; tên prefix tự nó không tạo ra quyền riêng.

### 5.1. Tách bucket theo trust boundary

Tách bucket/container khi có khác biệt đáng kể về:

- Mức độ nhạy cảm và đối tượng được phép đọc.
- Nhóm owner hoặc vòng đời dữ liệu.
- Môi trường production và non-production.
- Public distribution và private storage.
- Retention, legal hold hoặc object lock.
- Region/data residency.
- KMS key và người quản trị key.
- Replication destination hoặc yêu cầu backup.

Một bucket riêng giúp áp dụng policy độc lập, nhưng không tự động cô lập nếu IAM ở cấp account/project quá rộng hoặc service identity có quyền trên tất cả bucket. Cần đánh giá effective access từ mọi cấp policy.

## 6. IAM, bucket policy và ACL

Object storage thường có nhiều lớp authorization. Một request có thể chịu ảnh hưởng từ identity policy, bucket/container policy, access point, ACL, organization policy, network policy hoặc cơ chế authorization riêng của nhà cung cấp.

### 6.1. Identity-based và resource-based policy

- **Identity-based policy:** gắn quyền vào user, group, role, service account hoặc principal.
- **Resource-based policy:** gắn policy trực tiếp vào bucket/container/object hoặc access point.
- **ACL:** cơ chế quyền cũ hoặc bổ sung theo từng object/bucket trong một số nền tảng/cấu hình.
- **Organization guardrail:** policy cấp tổ chức/account/subscription có thể giới hạn hành động được phép.

Một policy ở bucket có thể cho phép principal từ account/project khác truy cập. Ngược lại, identity policy có thể cấp quyền đọc bucket mà người quản trị bucket không nhìn thấy nếu chỉ xem một lớp policy. Cần phân tích quyền hiệu lực bằng công cụ của nhà cung cấp và kiểm tra cả principal bên ngoài tổ chức.

### 6.2. Least privilege theo thao tác

Không gom mọi quyền storage vào một role đọc/ghi toàn bucket nếu ứng dụng chỉ cần một phần chức năng. Các thao tác cần phân biệt:

- List bucket hoặc list object theo prefix.
- Read/get object và metadata.
- Create/put object.
- Overwrite object.
- Delete object hoặc delete version.
- Get/set object ACL hoặc metadata.
- Set bucket policy, CORS, lifecycle, replication hoặc website configuration.
- Manage encryption/key configuration.
- Read bucket inventory, access log hoặc audit configuration.

Một workload upload có thể chỉ cần tạo object trong prefix riêng, không cần list toàn bucket hoặc xóa object cũ. Một worker xử lý ảnh có thể cần đọc từ bucket input và ghi vào bucket output, không cần thay đổi bucket policy.

### 6.3. ACL và cơ chế quyền cũ

ACL có thể làm quyền truy cập khó quan sát vì quyền được gắn ở cấp object hoặc bucket và không nằm trong policy chính mà nhóm vận hành thường review. Nếu nền tảng hỗ trợ chế độ quản lý quyền tập trung như uniform bucket-level access hoặc tắt ACL, cân nhắc dùng để giảm độ phức tạp sau khi xác minh tương thích.

Không bật/tắt ACL mode một cách đột ngột trên bucket đang có consumer phụ thuộc. Trước khi thay đổi, inventory ACL hiện tại, principal được cấp, ứng dụng sử dụng và hành vi migration; sau đó kiểm thử và chuyển đổi theo kế hoạch.

## 7. Public access và bucket exposure

Một bucket public có thể là thiết kế hợp lệ cho nội dung được phép công bố, nhưng public access ngoài chủ đích thường là phát hiện nghiêm trọng. Rủi ro không chỉ là đọc object: public write có thể cho phép thay nội dung website, đưa file độc hại vào pipeline hoặc tạo chi phí lưu trữ lớn.

### 7.1. Các đường public access

- Bucket/container policy cho phép anonymous principal.
- ACL cấp quyền public cho bucket hoặc object.
- Access point hoặc endpoint phụ có policy rộng.
- Website hosting hoặc static website endpoint.
- Signed URL/SAS được phát hành quá rộng hoặc có thời hạn dài.
- CDN origin policy hoặc custom domain cấu hình sai.
- IAM role hoặc federated principal bên ngoài được cấp quyền.
- Cross-account/project resource policy cho phép principal không được dự kiến.
- Object được copy sang bucket public hoặc vùng export không được bảo vệ.

### 7.2. Kiểm tra public access có hiệu lực

Không chỉ tìm một dòng policy có public hoặc wildcard principal. Cần xác minh:

1. Principal anonymous hoặc wildcard nào được cho phép?
2. Quyền là list, read, write, delete hay quản trị policy?
3. Policy áp dụng toàn bucket hay chỉ object/prefix?
4. Có ACL hoặc access point nào cấp thêm quyền không?
5. Organization/account-level guardrail có chặn public access không?
6. CDN, website hosting hoặc custom domain có tạo đường truy cập riêng không?
7. Signed URL/SAS có đang hoạt động và có thể được chia sẻ không?
8. Có object public cũ hoặc cache còn tồn tại sau khi policy được sửa không?

Một bucket có endpoint Internet không đồng nghĩa object public. Dịch vụ có thể dùng public endpoint nhưng vẫn yêu cầu authentication và authorization. Ngược lại, private network không bảo vệ object nếu identity có quyền quá rộng hoặc dữ liệu được phát hành qua signed URL.

### 7.3. Ngăn public access theo mặc định

Với dữ liệu private, bật các cơ chế public access prevention/block tương ứng của nhà cung cấp và dùng organization guardrail nếu phù hợp. Chỉ tạo ngoại lệ cho bucket public có owner, mục đích, dữ liệu đã duyệt và review date. Theo dõi thay đổi policy/ACL và phát hiện bucket mới không tuân thủ baseline.

## 8. Object key, prefix và tenant isolation

Object key thường là chuỗi định danh. Một ứng dụng có thể dùng prefix để nhóm dữ liệu theo tenant, user hoặc loại nội dung, ví dụ:

~~~text
tenant-a/uploads/2026/contract.pdf
tenant-b/uploads/2026/avatar.png
~~~

Prefix hữu ích cho tổ chức, lifecycle và policy condition, nhưng không phải ranh giới bảo mật nếu ứng dụng chỉ dựa vào tên key do client gửi.

### 8.1. Rủi ro IDOR trong object storage

Giả sử API nhận một object key từ client rồi tạo signed URL mà không xác minh object thuộc tenant hiện tại. Người dùng có thể thay key để nhận URL đến tài liệu của tenant khác. Đây là lỗi authorization kiểu IDOR/BOLA ở tầng ứng dụng, dù bucket policy không public.

Biện pháp:

- Lấy tenant/user identity từ phiên đã xác thực, không lấy tenant ID từ input làm nguồn tin cậy.
- Tra cứu quyền sở hữu object trong metadata/database hoặc policy mapping được bảo vệ.
- Tạo object key phía server hoặc dùng ID khó đoán kết hợp authorization thực sự.
- Kiểm tra quyền trên từng object trước khi tạo signed URL hoặc xử lý download.
- Không coi UUID khó đoán là biện pháp thay thế authorization.
- Giới hạn list operation theo prefix và tenant scope.
- Dùng workload identity riêng hoặc policy condition phù hợp khi có thể.

### 8.2. Prefix không thay thế authorization

Nếu ứng dụng cho phép caller cung cấp tenantId và key, attacker có thể thay cả hai giá trị. Prefix condition trong bucket policy chỉ có ích khi principal và điều kiện được thiết kế để gắn với tenant identity đáng tin cậy. Không dùng label, metadata hoặc object key do client tự khai báo làm bằng chứng quyền sở hữu.

### 8.3. Object key và tên file

Không dùng trực tiếp tên file do người dùng cung cấp làm object key nếu có thể tránh. Tên file có thể chứa ký tự điều khiển, Unicode gây nhầm lẫn, thông tin cá nhân hoặc chuỗi ảnh hưởng đến URL/log. Tạo key bằng ID phía server và lưu original filename như metadata đã được kiểm tra, nếu nghiệp vụ cần hiển thị.

## 9. Signed URL, SAS và capability link

Signed URL (ví dụ S3 presigned URL hoặc Google Cloud signed URL) và Azure SAS là credential tạm thời cho phép thực hiện một tập thao tác trên tài nguyên. Người giữ URL/token có thể dùng quyền được ký trong thời hạn và phạm vi cho phép mà không cần đăng nhập theo luồng thông thường của ứng dụng.

Đây là cơ chế hữu ích để upload/download trực tiếp, giảm tải backend và tránh cấp credential cloud cho client. Tuy nhiên, signed URL hoạt động như một **bearer capability**: ai có URL hợp lệ có thể sử dụng nó trong phạm vi được cấp.

### 9.1. Phạm vi và thời hạn

Khi phát hành signed URL/SAS:

- Chỉ cấp cho đúng object hoặc phạm vi cần thiết.
- Chỉ cho phép HTTP method/operation cần thiết, ví dụ GET hoặc PUT.
- Đặt expiry ngắn theo nhu cầu thực tế.
- Giới hạn content type, content length hoặc checksum nếu cơ chế hỗ trợ và phù hợp.
- Không cấp quyền list bucket hoặc truy cập prefix rộng cho thao tác tải một object.
- Dùng HTTPS.
- Không ghi URL đầy đủ vào log, analytics, ticket hoặc chat.
- Không đặt signed URL trong query của trang có thể gửi referrer ra ngoài nếu có thể tránh.
- Kiểm soát ai được quyền ký URL và credential nào được dùng.

### 9.2. Rủi ro của signed URL

- URL bị lộ qua browser history, proxy log, analytics, screenshot, email forward hoặc referrer.
- Thời hạn quá dài làm tăng cửa sổ sử dụng credential bị lộ.
- URL cho phép PUT có thể bị dùng để upload object ngoài dự kiến hoặc ghi đè object.
- URL có quyền quá rộng có thể cấp nhiều thao tác hơn nhu cầu.
- Ứng dụng tạo URL mà không kiểm tra tenant/object ownership.
- URL vẫn có thể được dùng cho đến khi hết hạn hoặc bị vô hiệu hóa bằng cơ chế phù hợp của nền tảng.

Không phải mọi signed URL có thể bị thu hồi độc lập ngay lập tức. Cách thu hồi phụ thuộc credential ký, key, policy, object, version và nhà cung cấp. Cần thiết kế thời hạn ngắn và quy trình xử lý khi URL bị lộ.

### 9.3. Upload trực tiếp bằng signed URL

Một flow upload an toàn:

1. Client đăng nhập và yêu cầu upload.
2. Backend xác minh tenant, quyền và loại dữ liệu được phép.
3. Backend tạo object key do server quản lý.
4. Backend phát signed URL chỉ cho phép PUT đúng object, method và thời hạn ngắn.
5. Client upload object trực tiếp.
6. Backend xác minh upload hoàn tất, kích thước, checksum và metadata theo policy.
7. Worker quét/kiểm tra nội dung trước khi đánh dấu object được phép sử dụng.
8. Object chưa được kiểm tra nằm trong quarantine hoặc prefix/bucket riêng, không được phân phối công khai.

Không coi việc client upload thành công là object đã được duyệt. Backend cần xác minh object thực tế và trạng thái xử lý; tránh tin callback do client tự gửi nếu không có kiểm tra độc lập.

## 10. Encryption và quản lý key

Object storage thường hỗ trợ TLS khi truyền và encryption at rest. Hai lớp giải quyết rủi ro khác nhau:

- **Encryption in transit:** bảo vệ dữ liệu trên đường truyền giữa client, ứng dụng, proxy và storage endpoint.
- **Encryption at rest:** bảo vệ dữ liệu lưu trên hạ tầng storage theo cơ chế của nhà cung cấp.

Encryption không thay thế authorization. Nếu principal có quyền đọc object qua API, dịch vụ thường trả dữ liệu đã giải mã theo quyền đó. Một bucket mã hóa vẫn có thể public; một signed URL vẫn có thể cấp quyền đọc nội dung.

### 10.1. Server-side encryption

Các mô hình phổ biến:

- Provider-managed keys: nhà cung cấp quản lý key và rotation.
- Customer-managed keys (CMK/CMEK): tổ chức quản lý key trong KMS hoặc dịch vụ tương đương.
- Customer-provided key: một số dịch vụ cho phép caller cung cấp key; cần quản lý vòng đời và tính sẵn sàng đặc biệt cẩn thận.

Lựa chọn phụ thuộc yêu cầu compliance, data residency, quyền kiểm soát key, chi phí và khả năng vận hành. Với dữ liệu nhạy cảm, cần xác định ai có thể dùng key, ai có thể quản trị policy, ai có thể disable/destroy key và cách khôi phục.

### 10.2. Tách quyền sử dụng key và quản trị key

Tách quyền encrypt/decrypt hoặc use key khỏi quyền quản trị key/policy. Nếu cùng một principal có thể đọc dữ liệu, thay key policy và xóa audit, blast radius sẽ lớn. Dùng KMS audit, key rotation, separation of duties và quy trình disable/destroy có approval.

Khi object storage dùng key ở project/account khác, phải kiểm tra quyền cross-account/project và replication. Một key bị disable có thể làm ứng dụng không đọc được object hoặc bản backup. Ngược lại, quyền decrypt rộng có thể cho phép đọc dữ liệu ngoài dự kiến nếu principal cũng truy cập được ciphertext.

### 10.3. Client-side encryption

Client-side encryption mã hóa dữ liệu trước khi gửi lên object storage. Storage chỉ nhận ciphertext, còn key/plaintext được quản lý bên ngoài. Cách này có thể giảm khả năng nhà cung cấp hoặc principal chỉ có quyền storage đọc nội dung, nhưng làm phức tạp tìm kiếm, preview, malware scanning, key recovery và chia sẻ.

Thiết kế cần quy định:

- Key được tạo, phân phối, rotate và thu hồi thế nào.
- Metadata nào còn lộ dù payload đã mã hóa.
- Làm sao quét/kiểm tra nội dung trước hoặc sau mã hóa.
- Ai có thể khôi phục key khi người dùng rời tổ chức.
- Backup ciphertext và key material có được bảo vệ độc lập không.

## 11. Versioning, soft delete và bảo vệ khỏi xóa dữ liệu

Versioning giữ lại các phiên bản object khi object bị ghi đè hoặc xóa theo semantics của dịch vụ. Soft delete hoặc retention có thể giữ object trong một khoảng thời gian trước khi xóa vĩnh viễn. Các cơ chế này hỗ trợ khôi phục khi thao tác nhầm hoặc một số sự cố ransomware.

### 11.1. Versioning

Khi bật versioning, thao tác ghi mới có thể tạo version mới; thao tác xóa có thể tạo delete marker hoặc trạng thái xóa logic tùy nền tảng. Một số API có thể đọc version cụ thể, xóa version cụ thể hoặc list version.

Kiểm soát:

- Xác định bucket nào cần versioning.
- Giới hạn quyền xóa version vĩnh viễn.
- Kiểm tra lifecycle có xóa noncurrent version theo thời hạn nào.
- Theo dõi số version và chi phí lưu trữ.
- Bảo vệ version history khỏi principal có quyền quá rộng.
- Kiểm tra ứng dụng có vô tình đọc version cũ hoặc ghi đè metadata không.

Versioning không phải backup độc lập. Principal có quyền quản trị bucket có thể xóa nhiều version hoặc thay đổi policy/lifecycle nếu không có guardrail.

### 11.2. Object lock, retention và legal hold

Một số dịch vụ hỗ trợ retention policy, WORM (write once, read many) hoặc legal hold để ngăn object bị sửa/xóa trong thời hạn. Chế độ governance có thể cho phép principal đặc quyền override theo điều kiện; chế độ compliance thường nghiêm ngặt hơn và khó rút ngắn retention. Tên và semantics khác nhau giữa nhà cung cấp.

Trước khi bật:

- Xác định yêu cầu pháp lý, hợp đồng và thời gian lưu.
- Phân biệt retention mặc định với retention gắn cho từng object.
- Xác định ai có thể đặt/gỡ legal hold hoặc override governance.
- Kiểm tra replication, lifecycle và khả năng xóa sau retention.
- Thử quy trình khôi phục và decommission.

Không đặt retention quá dài chỉ để tăng an toàn nếu không có yêu cầu; điều đó có thể làm tăng chi phí và giữ dữ liệu cá nhân lâu hơn mức cần thiết.

### 11.3. Backup độc lập

Replication và versioning có thể sao chép cả thao tác xóa hoặc object bị mã hóa/ghi đè tùy cấu hình. Backup chống ransomware cần có ranh giới quản trị và retention độc lập, quyền xóa tách biệt, khả năng restore được kiểm thử và bản sao không thể bị workload production sửa/xóa tùy tiện.

## 12. Replication và data residency

Object replication có thể sao chép dữ liệu giữa bucket, account/project, region hoặc tenant. Mục tiêu gồm availability, disaster recovery, latency và tuân thủ yêu cầu lưu trú dữ liệu.

Các rủi ro:

- Dữ liệu confidential được replicate sang region không được phép.
- Replication role có quyền đọc/ghi/xóa quá rộng.
- Destination bucket có policy yếu hơn source.
- Encryption key ở destination không được bảo vệ hoặc không có owner.
- Object deletion/overwrite được replicate theo cấu hình ngoài ý muốn.
- Replication lag khiến dữ liệu backup chưa đủ mới khi cần restore.
- Metadata, ACL hoặc tag không được sao chép như mong đợi.

Khi cấu hình replication:

- Ghi rõ source, destination, account/project, region và data classification.
- Dùng identity replication riêng với quyền tối thiểu.
- Kiểm tra policy và public access ở destination.
- Xác minh encryption và key access ở cả hai đầu.
- Xác định delete marker/version replication và retention.
- Kiểm tra object lock/retention tương thích.
- Theo dõi replication status, failure và lag.
- Định kỳ thử restore từ destination.

Không coi replication là backup nếu cả source và destination dùng chung credential hoặc cùng quyền quản trị có thể xóa cả hai. Backup cần khả năng phục hồi đã kiểm thử, không chỉ có một bản copy.

## 13. Lifecycle, retention và xóa dữ liệu

Lifecycle rule tự động chuyển object sang storage class khác, archive hoặc xóa object/version sau một khoảng thời gian. Rule sai có thể xóa dữ liệu còn cần, giữ dữ liệu nhạy cảm quá lâu hoặc chuyển dữ liệu đến lớp lưu trữ có yêu cầu phục hồi khác.

Thiết kế lifecycle:

- Gắn rule với data classification và business owner.
- Phân biệt current version, noncurrent version, incomplete multipart upload và delete marker.
- Xác định thời gian lưu theo yêu cầu nghiệp vụ/pháp lý.
- Kiểm tra thứ tự giữa replication, retention, object lock và lifecycle.
- Không xóa object trước khi backup/replication đạt trạng thái cần thiết.
- Test rule trên prefix/bucket thử nghiệm trước khi áp dụng rộng.
- Audit thay đổi lifecycle và có quy trình rollback nếu hỗ trợ.
- Theo dõi storage cost và số object được transition/delete.

Xóa dữ liệu trong object storage có thể không đồng nghĩa dữ liệu biến mất ngay khỏi mọi bản sao, version, backup, cache hoặc replication destination. Cần mô tả rõ retention và deletion semantics trong inventory.

## 14. Event notification và pipeline xử lý object

Object storage có thể phát event khi object được tạo, xóa hoặc thay đổi metadata. Event thường được gửi đến queue, topic, function hoặc worker để quét malware, tạo thumbnail, indexing hoặc xử lý dữ liệu.

Event-driven pipeline mở rộng attack surface vì object không tin cậy có thể kích hoạt parser hoặc code xử lý tự động.

Kiểm soát:

- Chỉ subscribe event cần thiết và giới hạn bucket/prefix/event type.
- Xác thực event source và resource ID trước khi xử lý.
- Không tin payload event như bằng chứng object đã được quét.
- Dùng idempotency key hoặc object version/generation để tránh xử lý trùng.
- Chống event loop khi worker ghi output vào cùng bucket/prefix.
- Giới hạn kích thước, định dạng và số lần retry.
- Chạy parser/worker trong sandbox, không có quyền storage rộng hoặc network egress tùy ý.
- Đưa object chưa duyệt vào quarantine.
- Ghi trạng thái scan, version/hash và policy version để downstream xác minh.

Một event có thể bị gửi lặp hoặc đến trễ. Worker cần kiểm tra object version/generation hiện tại và xử lý idempotent. Không giả định event đến đúng một lần hoặc theo thứ tự tuyệt đối.

## 15. Static website, CDN và cache

Object storage có thể phục vụ website tĩnh hoặc làm origin cho CDN. Khi đó, bucket/object trở thành nội dung hiển thị trực tiếp cho người dùng Internet.

Các điểm cần kiểm tra:

- Bucket/website endpoint có public read theo chủ đích không?
- Chỉ object đã duyệt mới được publish?
- Ai có thể upload hoặc overwrite nội dung?
- CI/CD có thể ghi đè file JavaScript, HTML, CSS hoặc cấu hình không?
- Content-Type và cache-control có đúng không?
- CDN origin access có bị giới hạn chỉ cho CDN không?
- Cache purge/invalidation có hoạt động khi nội dung bị thu hồi?
- Custom domain, DNS và certificate có owner?
- CORS có cho phép origin và method cần thiết không?
- Source map, backup, build artifact hoặc file cấu hình có bị publish nhầm không?

Public website bucket thường cần quyền đọc anonymous nhưng quyền ghi phải rất hẹp. Dùng deployment identity riêng, artifact signing/review, versioning và audit. Không cho developer hoặc runtime application ghi tùy ý vào bucket production nếu không có quy trình kiểm soát.

### 15.1. CORS không phải authorization

CORS là policy của trình duyệt quyết định trang web ở origin khác có thể đọc response trong một số cross-origin request hay không. CORS không chặn mọi client như curl, server-to-server request hoặc người dùng truy cập trực tiếp endpoint. Nó không thay thế IAM, bucket policy hoặc authentication.

Không cấu hình Access-Control-Allow-Origin wildcard cùng credential nếu ứng dụng không có lý do rõ ràng và không hiểu giới hạn của trình duyệt. Chỉ cho phép origin, method và header cần thiết. Cần xác minh CORS ở endpoint thực tế, bao gồm CDN và custom domain.

## 16. Multipart upload và lạm dụng tài nguyên

Multipart upload chia object lớn thành nhiều phần để upload song song hoặc tiếp tục sau lỗi. Nếu client khởi tạo upload rồi không hoàn tất hoặc hủy, các part tạm có thể chiếm storage và phát sinh chi phí.

Kiểm soát:

- Giới hạn kích thước object và số upload đồng thời theo user/tenant.
- Giới hạn thời gian hoàn tất upload.
- Tự động abort incomplete multipart uploads bằng lifecycle rule phù hợp.
- Xác thực caller trước khi cấp upload capability.
- Giới hạn part count và kích thước nếu dịch vụ hỗ trợ.
- Kiểm tra checksum/object integrity khi hoàn tất.
- Theo dõi số upload đang mở, dung lượng part tạm và chi phí.
- Không cho một user tạo hàng loạt upload session ngoài quota.

Với upload trực tiếp, backend cần quản lý upload session ID và object key. Không cho client chọn bucket tùy ý hoặc ghi vào prefix của tenant khác.

## 17. Metadata, tags và thông tin có thể bị lộ

Object metadata và tags có thể chứa tên người dùng, email, customer ID, loại tài liệu, nguồn upload hoặc trạng thái nghiệp vụ. Metadata có thể được trả trong response API, log, inventory hoặc event notification ngay cả khi nội dung object không được đọc.

Nguyên tắc:

- Chỉ lưu metadata cần thiết.
- Không đưa secret, token, số định danh nhạy cảm hoặc dữ liệu cá nhân vào key/tag nếu không cần.
- Không coi object tag là authorization nếu người upload có thể tự đặt hoặc sửa.
- Bảo vệ quyền set/get metadata và tags.
- Xác minh metadata sau upload; không tin Content-Type hoặc custom metadata do client tự khai báo.
- Redact metadata nhạy cảm trong log và event.
- Có retention và quy trình xóa metadata khi object hết vòng đời.

Tags có thể được dùng trong lifecycle, billing hoặc policy condition. Nếu một principal có quyền thay tag để thay đổi policy hoặc retention behavior, tag mutation trở thành một đường tấn công cần được kiểm soát.

## 18. Logging và giám sát data access

Control-plane audit thường ghi thay đổi bucket policy, IAM, lifecycle hoặc encryption. Data-plane logging ghi hoạt động đọc/ghi object. Hai loại bằng chứng bổ sung cho nhau.

### 18.1. Những sự kiện nên theo dõi

- Get/read/download object.
- Put/upload/overwrite object.
- Delete object hoặc delete version.
- List bucket/object theo prefix.
- Thay đổi bucket/container policy hoặc ACL.
- Thay đổi public access block, CORS, website hosting hoặc access point.
- Tạo hoặc sử dụng signed URL/SAS nếu nền tảng có thể audit.
- Thay đổi encryption, KMS key policy và key state.
- Thay đổi versioning, retention, object lock và lifecycle.
- Tạo/xóa replication rule hoặc thay đổi destination.
- Thay đổi logging, event notification, CDN origin hoặc cache policy.
- Access denied, request bất thường và truy cập từ nguồn lạ.

Data access logging có thể cần bật riêng, có thể phát sinh chi phí và có giới hạn theo dịch vụ. Xác minh loại event, coverage, retention và độ trễ trước khi coi log là bằng chứng đầy đủ.

### 18.2. Bảo vệ log

- Gửi log quan trọng đến account/project security riêng.
- Tách quyền tạo, đọc, export, sửa retention và xóa log.
- Bật immutability/retention lock cho log quan trọng nếu phù hợp.
- Không log signed URL đầy đủ, authorization header hoặc secret.
- Redact object key nếu key có dữ liệu cá nhân hoặc thông tin nghiệp vụ nhạy cảm.
- Đồng bộ thời gian và liên kết request ID, principal, bucket, object version.
- Giám sát thay đổi log configuration và destination.

### 18.3. Tín hiệu bất thường

- Một principal đọc số lượng object lớn hơn baseline.
- Download tăng đột biến hoặc truy cập nhiều prefix không liên quan.
- Một workload đọc bucket ngoài phạm vi công việc.
- Public access hoặc cross-account policy mới xuất hiện.
- Nhiều object bị overwrite/delete hoặc version bị xóa hàng loạt.
- Signed URL được phát hành với expiry dài hoặc scope rộng.
- Replication destination thay đổi ngoài cửa sổ triển khai.
- KMS key bị disable, policy bị sửa hoặc decrypt tăng bất thường.
- Multipart upload không hoàn tất tăng nhanh.
- Bucket mới được tạo mà không có owner/classification.

Một lượt đọc lớn có thể là backup hoặc data pipeline hợp lệ. Kết hợp principal, request pattern, change ticket, source network và object classification trước khi kết luận.

## 19. Kiểm thử object storage có kiểm soát

Review cần kiểm tra cả cấu hình lẫn hành vi truy cập thực tế. Chỉ sử dụng bucket/object thử nghiệm hoặc thao tác đọc được phê duyệt; không thử xóa, overwrite hoặc tải dữ liệu thật ngoài phạm vi.

### 19.1. Quy trình review

1. **Chốt phạm vi:** account/project/subscription, bucket/container, region, endpoint và môi trường được phép kiểm tra.
2. **Xác định owner và dữ liệu:** purpose, classification, retention và consumer.
3. **Thu thập policy:** IAM, bucket/container policy, ACL, access point, organization guardrail và signed access model.
4. **Kiểm tra public exposure:** anonymous access, website hosting, CDN, custom domain và object public.
5. **Kiểm tra tenant isolation:** quyền list/read/write/delete theo tenant, prefix và object ownership.
6. **Kiểm tra credential:** workload identity, access key, SAS, signed URL, expiry và secret storage.
7. **Kiểm tra encryption:** TLS, at-rest encryption, KMS policy, key rotation và cross-project access.
8. **Kiểm tra lifecycle:** versioning, retention, legal hold, delete behavior, replication và backup.
9. **Kiểm tra event pipeline:** source validation, retry, idempotency, quarantine và worker permissions.
10. **Kiểm tra distribution:** CDN, cache, CORS, Content-Type và origin restriction.
11. **Kiểm tra audit:** data access log, policy change, retention, redaction và alert.
12. **Mô hình hóa attack path:** principal → policy/capability → bucket/object → consumer/replica/CDN.
13. **Khắc phục và xác minh:** thu hẹp quyền, sửa policy và kiểm tra lại bằng test identity.

### 19.2. Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Anonymous đọc bucket private | Bị từ chối |
| Anonymous list bucket private | Bị từ chối |
| Workload chỉ được upload prefix của tenant A | Không thể ghi vào prefix tenant B |
| User tenant A yêu cầu object của tenant B | Backend từ chối trước khi cấp signed URL |
| Signed URL chỉ cho GET một object | Không dùng được để PUT hoặc đọc object khác |
| Signed URL hết hạn | Request bị từ chối |
| Client upload object có metadata giả | Backend xác minh và chuẩn hóa metadata |
| Principal không có quyền xóa version | Không thể xóa version |
| Destination replication policy rộng hơn source | Phát hiện và yêu cầu khắc phục |
| Worker nhận event trùng | Xử lý idempotent, không tạo output lặp |
| Object chưa scan được yêu cầu download | Bị chặn hoặc giữ trong quarantine |
| Public policy được thêm ngoài quy trình | Có alert và audit evidence |
| KMS key bị disable | Có cảnh báo và recovery procedure |
| Multipart upload bỏ dở | Được cleanup theo lifecycle/quota |
| CDN cache object private | Không phân phối public hoặc chéo tenant |
| Log chứa signed URL/token | Không được ghi hoặc được redaction |

Lưu bucket ID, test identity, object ID giả, policy version, request ID, thời điểm và kết quả. Không lưu URL có chữ ký, credential hoặc nội dung dữ liệu thật vào báo cáo.

## 20. Ví dụ: upload/download tài liệu nhiều tenant

Một ứng dụng SaaS cho phép mỗi khách hàng tải tài liệu lên và tải lại sau khi đăng nhập. Ứng dụng dùng một bucket chung, object key theo dạng customerId/fileName. Backend nhận customer ID và tên file từ request, sau đó tạo signed URL để client upload/download trực tiếp.

Review phát hiện ba vấn đề:

- Backend tin customer ID do client gửi mà không kiểm tra quan hệ với session.
- Signed URL download được tạo từ object key tùy ý, không xác minh object thuộc tenant.
- Bucket có quyền list rộng cho một service account dùng chung; worker xử lý ảnh cũng có quyền xóa object trên toàn bucket.

Thiết kế cải thiện:

1. Backend lấy tenant ID từ identity đã xác thực và kiểm tra quyền trên tài nguyên.
2. Server tạo object key bằng ID ngẫu nhiên/định danh nội bộ; original filename chỉ là metadata hiển thị đã kiểm tra.
3. Signed URL chỉ cho phép một method, một object, thời hạn ngắn và HTTPS.
4. Upload đi vào bucket/prefix quarantine; worker xác minh kích thước, checksum, loại file và scan result.
5. Worker chỉ có quyền đọc input và ghi output đã duyệt; không có quyền xóa bucket hoặc sửa policy.
6. Download chỉ được cấp sau khi backend xác minh tenant ownership và trạng thái object.
7. Bucket private, public access prevention được bật; CDN chỉ phục vụ nội dung public đã duyệt từ origin riêng.
8. Versioning/retention và backup được cấu hình theo classification; quyền xóa version tách biệt.
9. Data access audit được gửi sang security project; alert khi một identity đọc nhiều tenant.
10. Định kỳ kiểm tra policy, signed URL lifetime và cross-project permissions.

Trong thiết kế này, prefix hỗ trợ tổ chức dữ liệu nhưng authorization vẫn được quyết định từ identity và metadata ownership. Signed URL giảm tải backend nhưng được giới hạn như một capability tạm thời. Worker xử lý file không tin cậy với quyền tối thiểu và object chưa được duyệt không thể đi vào đường phân phối.

## 21. Baseline bảo mật cho object storage

| Miền | Baseline khuyến nghị |
|---|---|
| Ownership | Mỗi bucket/container có owner, purpose và data classification |
| Public access | Private by default; public exception có approval, owner và review date |
| IAM | Least privilege theo operation, bucket và prefix; rà soát policy kế thừa |
| ACL | Tắt hoặc giảm sử dụng ACL cũ khi nền tảng và ứng dụng hỗ trợ |
| Tenant isolation | Backend xác minh object ownership; prefix không thay thế authorization |
| Signed access | Method/object scope hẹp, expiry ngắn, HTTPS và không log capability URL |
| Upload | Server-generated key, size/checksum validation, quarantine và content scan |
| Encryption | TLS và at-rest encryption; KMS policy/rotation theo classification |
| Versioning | Bật cho dữ liệu cần khôi phục; giới hạn quyền xóa version |
| Retention | Lifecycle, legal hold và object lock theo yêu cầu thực tế |
| Replication | Destination có policy, key, owner và data residency tương ứng |
| Events | Xác minh source, idempotency, retry limit và worker isolation |
| Distribution | CDN/origin restriction, cache policy, CORS và Content-Type phù hợp |
| Logging | Data access audit, policy change audit, redaction và log retention |
| Recovery | Backup độc lập và restore test định kỳ |
| Lifecycle | Quy trình tạo, review, archive, migrate và decommission bucket |

Ngoại lệ cần lý do, owner, phạm vi, thời hạn và biện pháp bù trừ. Không bật public access hoặc cấp quyền cross-account chỉ để giải quyết lỗi ứng dụng tạm thời.

## 22. Sai lầm thường gặp

- **Coi bucket private là đã an toàn:** IAM hoặc workload identity vẫn có thể có quyền đọc quá rộng.
- **Chỉ kiểm tra bucket policy:** bỏ sót identity policy, ACL, access point, organization policy hoặc signed URL.
- **Coi prefix là thư mục bảo mật:** object key là định danh; ứng dụng vẫn phải xác minh quyền từng object.
- **Tin object ID khó đoán:** UUID không thay thế authorization.
- **Cấp signed URL quá rộng hoặc quá lâu:** tăng khả năng URL bị lộ và sử dụng ngoài dự kiến.
- **Ghi signed URL vào log:** biến log thành nơi chứa bearer credential.
- **Tin metadata do client upload:** Content-Type, filename và custom tags có thể bị giả mạo.
- **Cho worker quyền quản trị bucket:** một lỗi parser có thể dẫn đến xóa hoặc đọc toàn bộ dữ liệu.
- **Coi encryption là authorization:** dữ liệu mã hóa vẫn có thể được đọc bởi principal có quyền truy cập qua dịch vụ.
- **Coi versioning là backup:** attacker có quyền cao có thể xóa version hoặc thay đổi retention.
- **Coi replication là backup độc lập:** xóa hoặc mã hóa dữ liệu có thể lan sang destination.
- **Không rà soát CDN/cache:** object đã thu hồi có thể còn được phân phối từ cache.
- **Coi CORS là kiểm soát truy cập:** CORS chủ yếu là policy của trình duyệt, không chặn mọi client.
- **Không quản lý multipart upload:** part tạm có thể chiếm dung lượng và chi phí.
- **Không bật data access audit:** không có bằng chứng đầy đủ về ai đã đọc/ghi object.
- **Không kiểm tra destination và bản sao:** dữ liệu có thể bị chuyển sang region/account có policy yếu hơn.

## 23. Tự kiểm tra

1. Object storage khác file storage và block storage như thế nào?
2. Vì sao object key prefix không tự tạo ranh giới bảo mật giữa các tenant?
3. IAM policy, resource policy và ACL có thể kết hợp tạo effective access ra sao?
4. Public endpoint khác public object access ở điểm nào?
5. Signed URL/SAS hoạt động như bearer capability và cần giới hạn những thuộc tính nào?
6. Vì sao upload trực tiếp bằng signed URL vẫn cần quarantine, validation và scan?
7. Encryption at rest và KMS không thay thế authorization như thế nào?
8. Versioning, object lock, replication và backup có mục tiêu khác nhau ra sao?
9. Vì sao CORS không phải cơ chế authorization cho object storage?
10. Inventory cần ghi những gì để nối bucket, identity, object, replication, CDN và audit evidence?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê object storage theo dữ liệu, quyền, endpoint và vòng đời; phát hiện public exposure và cross-tenant access; giới hạn signed URL; bảo vệ key; và xác minh các bản sao, event pipeline cùng đường phân phối. Bảo mật object storage cần được duy trì từ lúc tạo bucket, upload object, xử lý và chia sẻ đến retention, replication, backup và xóa dữ liệu.
