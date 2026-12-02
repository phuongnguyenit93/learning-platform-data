# Object storage bucket

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định bucket và object storage trong ứng dụng, API, nền tảng cloud và quy trình dữ liệu.
- Lập bản đồ control plane, data plane, principal, resource policy, network path và các consumer của object.
- Đánh giá rủi ro bucket public, ACL, IAM, policy cross-account và quyền truy cập vượt phạm vi.
- Thiết kế quyền truy cập theo least privilege, tenant isolation và workload identity.
- Quản lý signed URL, encryption, KMS key, versioning, retention và object deletion.
- Phát hiện rủi ro từ replication, event notification, static website hosting, CORS và lifecycle rule.
- Xây dựng inventory, logging, monitoring và quy trình ứng phó khi object storage bị lộ.
- Kiểm thử cấu hình bucket trong phạm vi được phê duyệt bằng dữ liệu thử nghiệm và thao tác read-only khi phù hợp.

## 1. Object storage bucket là gì?

**Object storage** là mô hình lưu dữ liệu dưới dạng các object. Mỗi object thường có nội dung, metadata và một định danh hoặc key trong một vùng lưu trữ logic. **Bucket** là vùng chứa object và thường là đơn vị cấu hình quyền, chính sách, mã hóa, lifecycle, logging hoặc replication.

Object storage được dùng để lưu:

- Tài liệu, ảnh, video và file đính kèm.
- Báo cáo, file export và bản sao lưu.
- Log, dữ liệu telemetry và dữ liệu phân tích.
- Artifact build, package và nội dung phát hành.
- Dataset, bản dump và dữ liệu phục vụ machine learning.
- Nội dung website tĩnh và tài nguyên tải xuống.
- Dữ liệu trao đổi với đối tác hoặc hệ thống bên ngoài.

Các nền tảng cloud có tên gọi và cách triển khai khác nhau. AWS S3 sử dụng bucket và object key; Azure Blob Storage tổ chức dữ liệu trong storage account và container; Google Cloud Storage dùng bucket và object. Bài học dùng thuật ngữ bucket theo nghĩa khái quát; cần đối chiếu chi tiết với provider đang triển khai.

Bucket là một phần của cloud attack surface vì cấu hình quyền, policy, endpoint, encryption key, replication và các dịch vụ tích hợp quyết định ai có thể đọc, ghi, liệt kê, chia sẻ hoặc xóa dữ liệu.

## 2. Vì sao bucket cần được kiểm kê?

Một tổ chức có thể có hàng trăm hoặc hàng nghìn bucket trên nhiều account, subscription, project và region. Một bucket có thể do đội ứng dụng tạo, pipeline tạo tự động hoặc dịch vụ cloud tạo để lưu log và backup.

Nếu inventory không đầy đủ, tổ chức khó trả lời:

- Bucket nào chứa dữ liệu nhạy cảm?
- Ai sở hữu bucket và chịu trách nhiệm rà soát?
- Bucket có public access hay cross-account access không?
- Workload nào đang đọc hoặc ghi object?
- Object được mã hóa bằng khóa nào?
- Bản sao và phiên bản cũ nằm ở đâu?
- Có signed URL hoặc link chia sẻ còn hiệu lực không?
- Bucket có được dùng làm website origin hoặc download source không?
- Log truy cập và audit event có được thu thập không?
- Khi cần thu hồi quyền, phải sửa policy ở đâu?

### 2.1. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Bucket ID/name | Định danh bucket theo provider |
| Provider/account/project | Cloud provider và phạm vi sở hữu |
| Region/location | Vị trí lưu trữ |
| Owner | Nhóm chịu trách nhiệm |
| Environment | Production, staging, development hoặc backup |
| Data classification | Phân loại dữ liệu |
| Access model | IAM, resource policy, ACL, signed URL hoặc public |
| Public access state | Trạng thái chặn hoặc cho phép truy cập public |
| Encryption | Cơ chế mã hóa và KMS key |
| Versioning | Trạng thái quản lý phiên bản |
| Retention/lifecycle | Thời hạn lưu và quy tắc xóa |
| Replication | Đích và policy replication |
| Logging/audit | Data event và cấu hình access log |
| Network controls | Endpoint, private access và policy mạng |
| Integrations | CDN, website, event, analytics và backup |
| Review evidence | Bằng chứng và ngày rà soát |

Inventory cần bao gồm bucket production, backup, log, artifact và bucket tạm. Không suy ra bucket không quan trọng chỉ từ tên hoặc dung lượng.

## 3. Mô hình bảo mật của object storage

Một bucket thường có hai nhóm mặt phẳng cần phân biệt:

- **Control plane:** tạo bucket, đổi policy, bật public access, cấu hình encryption, versioning, lifecycle, replication và logging.
- **Data plane:** liệt kê bucket/object, đọc, ghi, xóa, tag, đổi metadata hoặc tải object.

Một principal có quyền quản lý cấu hình có thể thay đổi cách mọi object được truy cập. Một principal chỉ có quyền data plane vẫn có thể đọc hoặc ghi lượng lớn dữ liệu.

### 3.1. Các thành phần của quyền truy cập

- Identity policy gắn với user, role hoặc service principal.
- Resource policy gắn với bucket hoặc resource.
- ACL nếu provider hoặc hệ thống cũ còn sử dụng.
- Organization policy, service control policy hoặc guardrail cấp cao hơn.
- KMS key policy và grant.
- Network policy, private endpoint và firewall.
- Signed URL, signed cookie hoặc SAS token.
- Quyền của dịch vụ tích hợp như CDN, backup, logging hoặc replication.

Quyền thực tế là kết quả kết hợp của các lớp policy, trust relationship và cơ chế provider. Không thể đánh giá bucket chỉ bằng một màn hình IAM hoặc một policy file.

### 3.2. Data flow tham khảo

~~~mermaid
flowchart TD
    A[User / Workload identity] --> B[Application or API]
    B --> C[Authorization decision]
    C --> D[Bucket endpoint]
    D --> E[Bucket policy and identity policy]
    E --> F[(Object storage)]
    F --> G[KMS encryption service]
    F --> H[CDN / download client]
    F --> I[Event notification]
    I --> J[Queue / worker]
    F --> K[Audit and data access logs]
    F --> L[Replication destination]
~~~

Sơ đồ khái niệm cần được điều chỉnh theo provider. Một số provider tích hợp encryption service ở lớp storage; một số luồng signed URL cho phép client truy cập storage trực tiếp sau khi backend cấp quyền.

## 4. Các kiểu truy cập bucket

### 4.1. Private bucket

Bucket private chỉ cho phép principal được cấp quyền truy cập. Đây thường là lựa chọn phù hợp cho dữ liệu nội bộ, dữ liệu khách hàng, backup và artifact.

Private không có nghĩa là không thể bị lộ. IAM policy quá rộng, credential bị đánh cắp, signed URL bị chia sẻ hoặc replication sai vẫn có thể mở đường truy cập.

### 4.2. Public bucket

Một số bucket được cấu hình cho phép anonymous principal đọc object hoặc liệt kê nội dung. Public access có thể cần cho website hoặc tài nguyên công khai, nhưng phải có phạm vi rõ ràng.

Cần phân biệt:
- Public object read: người không xác thực đọc được object đã biết.
- Public list: người không xác thực liệt kê được object hoặc key.
- Public write: người không xác thực có thể upload hoặc thay đổi object.
- Public delete: người không xác thực có thể xóa object.

Các quyền này có tác động rất khác nhau. Public write/delete thường có rủi ro cao và chỉ nên tồn tại trong thiết kế đặc biệt đã được đánh giá.

### 4.3. Cross-account hoặc cross-project access

Bucket có thể cấp quyền cho principal thuộc account, subscription hoặc project khác. Cần xác minh danh tính đối tác, phạm vi action, resource cụ thể và mục đích tích hợp.

Không cấp quyền cho toàn bộ account hoặc tổ chức đối tác nếu chỉ một workload cần truy cập một prefix hoặc một tập object.

### 4.4. Access qua dịch vụ trung gian

CDN, website hosting, data processing service hoặc backup service có thể truy cập bucket thay người dùng. Cần xác minh service principal, origin access mechanism, trust policy và phạm vi resource.

## 5. Public access và nguy cơ lộ dữ liệu

Bucket public có thể làm lộ dữ liệu do cấu hình nhầm, thay đổi policy hoặc hiểu sai giữa public read và public list.

Nguồn gốc phổ biến:

- Bucket được tạo public để thử nghiệm rồi quên chuyển lại.
- Policy cho phép wildcard principal trên resource rộng.
- ACL object cũ còn quyền public.
- Block-public-access hoặc guardrail chưa được bật ở account/organization.
- CDN origin được cấp quyền quá rộng.
- Website static hosting trỏ tới bucket chứa cả file nội bộ.
- Pipeline triển khai thay policy mà không review.
- Bucket backup hoặc export được sao chép sang môi trường public.

### 5.1. Public access không phải một trạng thái duy nhất

Đánh giá cần xác định:
- Ai có thể đọc object?
- Ai có thể liệt kê bucket?
- Ai có thể ghi, ghi đè hoặc xóa?
- Public access áp dụng cho toàn bucket hay một prefix/object?
- ACL và resource policy có cùng kết quả không?
- Có thể truy cập qua website endpoint, API endpoint hoặc CDN không?

### 5.2. Guardrail chặn public

Các provider có cơ chế khác nhau để chặn public access ở cấp organization, account, storage account, bucket hoặc container. Bật guardrail phù hợp giúp ngăn cấu hình public ngoài dự kiến.

Guardrail không thay thế việc rà soát policy và luồng public được phê duyệt. Nếu ứng dụng cần phân phối nội dung công khai, nên dùng bucket riêng hoặc prefix tách biệt với dữ liệu riêng tư.

### 5.3. Phản ứng khi phát hiện bucket public ngoài ý muốn

- Xác định owner, dữ liệu và thời gian có thể bị phơi lộ.
- Bảo toàn policy, audit event và bằng chứng cấu hình.
- Hạn chế hoặc thu hồi public access theo quy trình sự cố.
- Kiểm tra access log và data event để xác định truy cập.
- Đánh giá signed URL, CDN cache và replica.
- Xác định dữ liệu đã bị tải xuống hay sao chép.
- Thay credential hoặc key nếu có bằng chứng bị ảnh hưởng.
- Cập nhật guardrail và kiểm thử ngăn tái diễn.

Không xóa bucket hoặc log ngay khi phát hiện nếu việc đó có thể phá hủy bằng chứng cần thiết.

## 6. IAM policy và bucket resource policy

### 6.1. Identity-based policy

Identity policy gắn với user, role hoặc service principal để xác định action và resource mà identity có thể thực hiện.

Cần tránh quyền wildcard rộng như cho phép mọi action trên mọi bucket khi workload chỉ cần đọc một prefix.

### 6.2. Resource-based policy

Bucket policy hoặc resource policy xác định principal nào được phép thực hiện action trên bucket/object. Policy có thể cho phép principal cross-account hoặc dịch vụ cloud truy cập.

Cần review:
- Principal có được chỉ định cụ thể không?
- Action có tối thiểu cần thiết không?
- Resource có giới hạn đúng bucket và prefix không?
- Điều kiện như source account, source service, VPC endpoint hoặc encryption có phù hợp không?
- Có statement deny hoặc guardrail bảo vệ dữ liệu nhạy cảm không?
- Có wildcard hoặc ngoại lệ không được giải thích không?

### 6.3. Policy evaluation

Kết quả policy phụ thuộc mô hình provider. Một explicit deny thường có ưu tiên cao hơn allow trong nhiều hệ thống IAM, nhưng organization policy, session policy, boundary, trust policy và resource policy có quy tắc kết hợp riêng.

Không tự suy luận quyền cuối cùng chỉ bằng cách đọc một statement. Cần dùng policy simulator hoặc công cụ đánh giá chính thức của provider khi được phép.

### 6.4. Ví dụ nguyên tắc policy

Ví dụ pseudo-policy minh họa phạm vi quyền:

~~~yaml
principal: reporting-service-role
resource:
  bucket: finance-reports
  prefix: published/monthly/
actions:
  - object:read
  - object:list_with_prefix
conditions:
  environment: production
  encryption: required
  transport: tls
deny:
  - bucket: "*"
    actions:
      - public_access_change
      - policy_admin
~~~

Đây là mô hình khái niệm, không phải policy syntax có thể triển khai trực tiếp cho một cloud provider. Policy thật phải dùng schema và semantics chính thức của nền tảng.

## 7. Least privilege và workload identity

Workload nên truy cập bucket bằng danh tính dịch vụ có phạm vi rõ ràng. Tránh dùng access key tĩnh hoặc credential cá nhân dùng chung trong ứng dụng.

### 7.1. Quyền theo tác vụ

Ví dụ:
- Image processor chỉ đọc object đầu vào và ghi thumbnail vào prefix riêng.
- Reporting worker chỉ đọc dữ liệu tổng hợp và ghi báo cáo vào prefix phát hành.
- Backup service chỉ đọc nguồn cần backup và ghi vào bucket backup riêng.
- CDN chỉ đọc object công khai hoặc prefix đã phê duyệt.

### 7.2. Workload identity

Dùng role, managed identity, service account hoặc cơ chế federation của provider để cấp credential ngắn hạn. Hạn chế lưu access key trong source code, image, CI variable hoặc file cấu hình.

### 7.3. Tách môi trường

Tách bucket và principal theo production, staging, development và backup. Không để credential của môi trường thử nghiệm đọc dữ liệu production nếu không có yêu cầu được phê duyệt.

### 7.4. Quyền quản trị

Tách quyền đọc object khỏi quyền thay đổi bucket policy, public access, lifecycle, encryption và deletion protection. Quản trị storage nên có approval và audit phù hợp.

## 8. ACL và quyền tương thích cũ

Một số nền tảng hoặc cấu hình cũ hỗ trợ Access Control List (ACL) ở cấp bucket hoặc object. ACL có thể tồn tại song song với IAM/resource policy và gây khó hiểu khi đánh giá quyền.

Rủi ro:
- Object có ACL public dù bucket policy không public.
- ACL được copy cùng object khi replication.
- Upload client đặt ACL ngoài ý muốn.
- Legacy application phụ thuộc ACL và ngăn tổ chức chuyển sang mô hình policy tập trung.
- Quyền owner hoặc canonical user không được inventory đầy đủ.

Biện pháp:
- Kiểm kê ACL ở bucket và object nếu provider hỗ trợ.
- Xác định mô hình quyền chính thức cho từng bucket.
- Tắt ACL hoặc chuyển sang policy tập trung khi nền tảng và ứng dụng hỗ trợ.
- Ngăn upload client tự đặt ACL public.
- Kiểm thử quyền sau migration.
- Theo dõi object mới có ACL khác baseline.

Không giả định mọi provider có ACL hoặc áp dụng cùng semantics. Kiểm tra tài liệu và trạng thái thực tế của dịch vụ đang dùng.

## 9. Bucket naming, namespace và endpoint discovery

Tên bucket hoặc endpoint có thể xuất hiện trong URL, cấu hình ứng dụng, log, tài liệu, DNS và artifact. Tên khó đoán không phải cơ chế kiểm soát quyền.

Cần lưu ý:
- Quy tắc namespace và tính duy nhất theo provider.
- Bucket name có thể bị lộ qua URL hoặc log.
- Tên bucket có thể bị tái sử dụng sau khi xóa tùy provider và thời điểm.
- Endpoint region-specific hoặc account-specific.
- Static website endpoint và API endpoint có hành vi khác nhau.
- CNAME hoặc custom domain có thể trỏ tới bucket đã bị xóa hoặc không còn owner.

### 9.1. Dangling bucket và subdomain takeover

Nếu domain hoặc CNAME vẫn trỏ tới bucket/service không còn được tổ chức kiểm soát, một bên khác có thể đăng ký hoặc chiếm tài nguyên tương ứng tùy cơ chế provider. Đây là rủi ro domain ownership và cloud resource lifecycle.

Khi ngừng dịch vụ:
- Gỡ DNS alias và custom domain.
- Xác minh CDN origin và website endpoint.
- Xóa hoặc chuyển quyền bucket theo quy trình.
- Kiểm tra URL được nhúng trong ứng dụng và tài liệu.
- Theo dõi record không còn owner.

## 10. Object key, prefix và ranh giới dữ liệu

Object key là định danh object trong bucket. Prefix thường được dùng để tổ chức dữ liệu theo tenant, môi trường, loại file hoặc ngày.

Ví dụ:

~~~text
tenant-a/contracts/2026/contract-001.pdf
tenant-b/contracts/2026/contract-014.pdf
public/assets/logo.svg
internal/exports/monthly/report.csv
~~~

Prefix giúp tổ chức và giới hạn policy, nhưng không tự tạo ranh giới bảo mật nếu policy không áp dụng đúng.

### 10.1. Tenant isolation

Nếu nhiều tenant dùng chung bucket, policy và application authorization cần bảo đảm user của tenant A không đọc object của tenant B. Không chỉ dựa vào client gửi prefix hoặc tenant ID.

### 10.2. Key normalization

Object key thường là chuỗi định danh, không nhất thiết có semantics giống filesystem path. Tuy vậy, ứng dụng có thể giải mã, chuẩn hóa hoặc biến key thành đường dẫn khi xử lý. Cần tránh nhầm lẫn giữa object key và filesystem path.

### 10.3. Metadata và tag

Object metadata hoặc tag có thể được dùng cho classification, lifecycle và access policy. Nếu client được phép tự đặt tag nhạy cảm như approved, public hoặc retention-exempt, có thể làm sai policy. Chỉ cho phép producer đáng tin gán tag có ảnh hưởng bảo mật.

## 11. Signed URL, SAS và temporary access

Signed URL, Shared Access Signature (SAS) hoặc cơ chế tương tự cấp quyền truy cập tạm thời tới object hoặc phạm vi storage.

Chúng thường được dùng để cho phép client tải lên hoặc tải xuống trực tiếp mà không phải cấp credential cloud dài hạn.

### 11.1. Xem signed URL như bearer credential

Bất kỳ ai có URL hợp lệ có thể sử dụng quyền mà URL đại diện trong thời hạn và điều kiện được cấp. URL có thể bị lộ qua browser history, log, analytics, email, chat, ticket hoặc Referer.

### 11.2. Giới hạn quyền

Signed URL nên giới hạn:
- Một object hoặc prefix nhỏ nhất cần thiết.
- Method cụ thể như GET hoặc PUT.
- Thời hạn ngắn theo nhu cầu.
- Content type hoặc header bắt buộc nếu provider hỗ trợ.
- IP hoặc network condition nếu phù hợp và không gây lỗi cho người dùng hợp lệ.
- Quyền ghi đè hoặc tạo object theo policy.

Không cấp quyền list bucket nếu client chỉ cần tải một object.

### 11.3. Phát hành link

Backend cần xác thực caller, kiểm tra quyền trên object, xác định method và expiry rồi mới ký URL. Không để client tự chọn bucket, key, permission hoặc thời hạn vượt policy.

### 11.4. Thu hồi và rotation

Signed URL thường không có cơ chế thu hồi riêng lẻ đơn giản. Cần hiểu provider hỗ trợ revoke bằng cách nào: thay signing key, thay policy, xóa/đổi object, giới hạn credential hoặc chờ hết hạn.

Việc rotation key có thể ảnh hưởng nhiều URL và workload cùng dùng key. Lập kế hoạch trước và theo dõi link đã phát hành.

### 11.5. Upload bằng signed URL

Với URL cho phép PUT, cần giới hạn key, content length, content type, metadata và quyền overwrite theo khả năng provider. Object vừa upload nên vào vùng quarantine trước khi được công bố hoặc xử lý.

## 12. Encryption at rest và in transit

### 12.1. Mã hóa khi lưu trữ

Object storage thường hỗ trợ server-side encryption. Các mô hình có thể gồm:
- Provider-managed encryption key.
- Customer-managed key trong KMS.
- Customer-provided key trong một số dịch vụ.
- Client-side encryption trước khi upload.

Lựa chọn phụ thuộc phân loại dữ liệu, yêu cầu compliance, khả năng rotation và quyền truy cập key.

### 12.2. Mã hóa khi truyền

Dùng HTTPS/TLS cho API và object endpoint. Ứng dụng không nên gửi credential hoặc dữ liệu nhạy cảm qua HTTP không mã hóa.

Có thể dùng policy để từ chối request không bảo mật nếu provider hỗ trợ điều kiện này.

### 12.3. KMS key policy

Mã hóa bằng customer-managed key chỉ hiệu quả khi quyền sử dụng key được kiểm soát đúng. Review:
- Ai có quyền encrypt/decrypt?
- Workload nào có quyền sử dụng key?
- Ai có thể thay key policy hoặc grant?
- Key có bị chia sẻ giữa nhiều tenant hoặc môi trường không?
- Có audit event cho decrypt và policy change không?
- Khi key bị disable hoặc scheduled deletion, dữ liệu có bị mất khả năng truy cập không?

### 12.4. Encryption không thay thế authorization

Người có quyền decrypt và đọc object vẫn có thể truy cập dữ liệu. Encryption at rest không ngăn public access hoặc IAM policy quá rộng.

### 12.5. Default encryption và enforcement

Bật default encryption để object mới được mã hóa. Nếu policy yêu cầu customer-managed key, cần kiểm tra object thực tế dùng đúng key và từ chối upload không đáp ứng yêu cầu khi nền tảng hỗ trợ.

## 13. Versioning, delete marker và phục hồi dữ liệu

Versioning giữ nhiều phiên bản của cùng object key. Điều này giúp phục hồi sau ghi đè hoặc xóa nhầm nhưng cũng tạo thêm bản sao dữ liệu cần bảo vệ.

### 13.1. Rủi ro từ version cũ

Version cũ có thể chứa dữ liệu nhạy cảm đã bị loại bỏ khỏi phiên bản hiện tại. Nếu policy chỉ kiểm soát object hiện tại hoặc người dùng không hiểu cách liệt kê version, dữ liệu cũ có thể bị truy cập ngoài dự kiến.

### 13.2. Delete marker

Ở một số hệ thống, thao tác xóa object đã bật versioning tạo delete marker thay vì xóa mọi version. Object cũ vẫn tồn tại và có thể được khôi phục hoặc truy cập bằng version ID nếu principal có quyền.

### 13.3. Quyền quản lý version

Tách quyền đọc current object, đọc version, xóa version và thay đổi versioning. Không cấp quyền xóa vĩnh viễn cho workload chỉ cần xóa logic.

### 13.4. Phục hồi và retention

Xác định thời gian giữ version, chi phí và yêu cầu phục hồi. Lifecycle rule cần được kiểm thử để tránh xóa nhầm version cần thiết cho điều tra hoặc khôi phục.

## 14. Object Lock, retention và legal hold

Một số object storage hỗ trợ WORM hoặc Object Lock để ngăn object bị thay đổi/xóa trong thời gian nhất định.

Các khái niệm:
- Retention period: thời gian object phải được giữ.
- Governance mode: một số principal có quyền đặc biệt có thể bypass theo policy.
- Compliance mode: hạn chế bypass nghiêm ngặt hơn tùy provider.
- Legal hold: giữ object cho tới khi được gỡ hold.

Cần đánh giá:
- Ai có quyền đặt hoặc gỡ legal hold?
- Ai có thể thay retention?
- Có principal nào bypass governance mode không?
- Version và replica có cùng retention không?
- Lifecycle rule có xung đột retention không?
- Có quy trình xử lý dữ liệu cá nhân hoặc yêu cầu xóa không?

Object Lock giúp bảo vệ tính bất biến nhưng không bảo đảm confidentiality. Object bị khóa vẫn có thể bị đọc nếu quyền truy cập quá rộng.

## 15. Lifecycle policy và xóa object

Lifecycle rule có thể chuyển storage class, archive hoặc xóa object/version theo tuổi dữ liệu.

Rủi ro:
- Rule xóa nhầm dữ liệu còn cần.
- Version cũ bị giữ vô thời hạn và tăng chi phí.
- Temporary object không được dọn dẹp.
- Prefix filter quá rộng ảnh hưởng nhiều loại dữ liệu.
- Lifecycle policy thay đổi không được review.
- Object bị chuyển archive khiến khôi phục chậm hoặc không sẵn sàng.

Biện pháp:
- Gắn owner và mục đích cho mỗi lifecycle rule.
- Kiểm tra prefix, tag và thời hạn.
- Dùng dry-run hoặc inventory simulation nếu provider hỗ trợ.
- Tách retention pháp lý khỏi cleanup kỹ thuật.
- Audit thay đổi policy.
- Có backup/restore plan và kiểm tra phục hồi định kỳ.

## 16. Replication và bản sao cross-region

Replication có thể hỗ trợ disaster recovery, giảm độ trễ hoặc chia sẻ dữ liệu giữa region/account.

Tuy nhiên, replication mở rộng số nơi chứa dữ liệu và số policy cần kiểm soát.

Cần kiểm tra:
- Destination bucket và account/project.
- Principal được phép replicate.
- Encryption key ở destination.
- Versioning requirement.
- Replication of delete markers hoặc delete events.
- Object Lock/retention compatibility.
- Ownership và ACL behavior.
- Region và data residency requirement.
- Logging và audit ở cả source lẫn destination.
- Quy trình xóa và thu hồi bản sao.

Replication có thể sao chép cả object nhạy cảm hoặc cấu hình không mong muốn. Cần giới hạn prefix/tag và không mặc định mọi object trong source đều nên được replicate.

## 17. CORS và bucket endpoint

CORS quy định browser có thể thực hiện hoặc đọc một số request cross-origin. CORS không phải cơ chế xác thực hoặc authorization cho bucket.

### 17.1. CORS policy

Rà soát:
- Allowed origins có chính xác không?
- Allowed methods có giới hạn không?
- Allowed headers có cần thiết không?
- Expose headers có tiết lộ metadata không?
- Max age có phù hợp không?
- Credentialed browser access có được hỗ trợ đúng cách không?

Không dùng wildcard origin rộng cho dữ liệu private chỉ vì frontend cần tải object. Bucket vẫn phải có authorization ở tầng storage hoặc ứng dụng.

### 17.2. Static website hosting

Static website hosting có thể công khai object theo thiết kế. Nên tách bucket website khỏi bucket dữ liệu nội bộ, backup và upload.

Nếu dùng CDN trước website bucket, ưu tiên origin access mechanism được provider hỗ trợ thay vì mở toàn bộ bucket public nếu không cần.

### 17.3. CORS và signed URL

CORS có thể giới hạn browser JavaScript đọc response nhưng không làm signed URL trở thành private. Người có URL vẫn có thể dùng client khác trong thời hạn cho phép.

## 18. Event notification và tích hợp downstream

Object storage có thể phát event khi object được tạo, xóa, thay đổi tag hoặc replication hoàn tất.

Event thường đi tới queue, function, workflow hoặc analytics service.

Rủi ro:
- Event giả hoặc không được xác thực.
- Replay hoặc duplicate event.
- Worker có quyền quá rộng.
- Object key trong event được dùng không an toàn.
- Event tạo vòng lặp giữa bucket và worker.
- Nội dung object chưa được quét nhưng đã được xử lý.
- Dead-letter queue chứa metadata nhạy cảm.
- Event delivery thất bại nhưng không có cảnh báo.

Biện pháp:
- Xác minh nguồn event bằng cơ chế provider.
- Kiểm tra schema và event type.
- Dùng idempotency và xử lý duplicate.
- Giới hạn worker identity theo bucket/prefix.
- Đưa upload mới vào quarantine trước khi xử lý.
- Thiết kế tránh event loop.
- Theo dõi retry, dead-letter và độ trễ xử lý.

## 19. Object upload và đường ghi dữ liệu

Bucket không chỉ có nguy cơ bị đọc trái phép. Quyền ghi có thể cho phép attacker thay thế nội dung, cài file độc hại hoặc làm sai pipeline dữ liệu.

### 19.1. Upload trực tiếp

Nếu client upload trực tiếp bằng signed URL, backend cần ràng buộc key, method, expiry và điều kiện nội dung. Không cấp quyền ghi tùy ý vào prefix public hoặc bucket chứa artifact tin cậy.

### 19.2. Quarantine

Tách vùng upload chưa tin cậy khỏi vùng phát hành. Sau upload:
1. Xác minh object và metadata.
2. Quét malware hoặc kiểm tra nội dung theo policy.
3. Xác minh loại file và kích thước.
4. Kiểm tra quyền, owner và tenant.
5. Chuyển hoặc copy sang vùng approved.
6. Ghi audit và cập nhật trạng thái.

### 19.3. Ghi đè object

Nếu nhiều producer ghi cùng key, có thể gây race hoặc thay thế dữ liệu. Dùng key duy nhất, versioning, conditional write hoặc cơ chế khóa phù hợp với provider.

### 19.4. Metadata và content type

Không tin Content-Type do client gửi. Xác minh định dạng theo nội dung hoặc policy và đặt metadata response phù hợp trước khi phục vụ object.

## 20. CDN, origin access và cache

CDN có thể phục vụ object nhanh hơn và giảm tải storage, nhưng thêm một lớp authorization và cache.

Cần xác minh:
- CDN origin trỏ đúng bucket.
- Origin access identity/control được cấu hình đúng.
- Bucket không cần public nếu CDN có thể xác thực origin.
- Cache key không bỏ qua query hoặc header có ảnh hưởng quyền.
- Signed URL/cookie được xác minh tại edge.
- Private response không bị cache shared ngoài ý muốn.
- Purge/invalidation được thực hiện khi object bị thu hồi.
- CDN log không lưu credential đầy đủ.
- Error page và origin fallback không làm lộ thông tin.

Khi bucket public để CDN truy cập, bất kỳ client nào có thể gọi trực tiếp origin nếu không có guardrail bổ sung. Cần kiểm tra đường truy cập trực tiếp, không chỉ URL CDN.

## 21. Logging, audit và monitoring

Object storage có nhiều loại sự kiện khác nhau. Cần phân biệt control-plane event với data access event.

### 21.1. Control-plane audit

Theo dõi:
- Tạo hoặc xóa bucket.
- Thay bucket policy, ACL và public access setting.
- Thay encryption, KMS key hoặc retention.
- Thay versioning, lifecycle và replication.
- Thay CORS, website hosting và notification.
- Thay logging hoặc endpoint configuration.
- Thay quyền principal và service role.

### 21.2. Data-plane event

Theo dõi các hành động phù hợp:
- Get/read object.
- Put/upload object.
- Delete object hoặc version.
- List bucket/object.
- Thay metadata hoặc tag.
- Truy cập qua signed URL hoặc CDN khi provider cung cấp log.

Không phải provider bật data event mặc định hoặc lưu đầy đủ mọi request. Cần xác nhận cấu hình, chi phí, retention và coverage.

### 21.3. Tín hiệu bất thường

- Bucket chuyển từ private sang public.
- Policy thêm wildcard principal hoặc action rộng.
- Object được đọc hàng loạt từ principal lạ.
- Upload tăng đột biến.
- Object bị xóa hoặc ghi đè ngoài lịch.
- KMS decrypt hoặc policy change bất thường.
- Replication destination thay đổi.
- Signed URL issuance tăng mạnh.
- Data access từ region hoặc workload không dự kiến.
- Logging hoặc audit bị tắt.

### 21.4. Bảo vệ log

Log có thể chứa object key, user identity, source IP hoặc query string của signed URL. Mask credential và giới hạn quyền đọc log. Không ghi URL có chữ ký đầy đủ nếu không cần.

## 22. Data classification và bảo vệ dữ liệu

Bucket cần được phân loại theo dữ liệu lưu trữ, không chỉ theo tên hoặc owner.

Các nhóm có thể gồm:
- Public: nội dung được phép công khai.
- Internal: dữ liệu sử dụng nội bộ.
- Confidential: dữ liệu nghiệp vụ nhạy cảm.
- Restricted: dữ liệu cá nhân, tài chính, credential hoặc dữ liệu được quản lý đặc biệt.
- Backup/archive: bản sao cần bảo vệ và retention riêng.

### 22.1. Tách bucket theo mức nhạy cảm

Tách public asset khỏi private document, backup và log. Điều này giúp policy, encryption, lifecycle và owner rõ ràng hơn.

### 22.2. Tag và metadata

Dùng tag cho owner, environment, classification, retention và application. Đảm bảo tag quan trọng không thể bị principal không đáng tin thay đổi.

### 22.3. Data residency

Region của bucket và replica có thể ảnh hưởng yêu cầu pháp lý, hợp đồng và quyền truy cập. Kiểm tra region, replication, backup và dịch vụ xử lý downstream.

### 22.4. Data minimization

Không lưu dữ liệu không cần thiết. Đặt thời hạn cho export, temporary object và log. Xóa bản sao theo policy nhưng bảo toàn dữ liệu phải giữ theo legal hold.

## 23. Quyền quản trị bucket và thay đổi cấu hình

Quyền quản trị có thể thay đổi public access, policy, encryption, retention, versioning hoặc xóa bucket. Đây là quyền có tác động rộng.

Biện pháp:
- Tách role quản trị khỏi role đọc/ghi object.
- Dùng MFA hoặc strong authentication cho thao tác quản trị quan trọng.
- Dùng approval cho public access, policy rộng và xóa bucket.
- Hạn chế quyền tạo hoặc thay đổi KMS key policy.
- Dùng policy-as-code và review thay đổi.
- Theo dõi drift giữa cấu hình mong muốn và cấu hình thực tế.
- Có break-glass role được kiểm soát và audit.

Không để pipeline ứng dụng có quyền thay đổi bucket policy hoặc public access nếu chỉ cần upload artifact.

## 24. Backup và khả năng phục hồi

Object storage thường được dùng làm backup destination. Bucket backup cần tách khỏi quyền quản trị của workload nguồn.

Cần xem xét:
- Backup identity chỉ có quyền cần thiết.
- Backup không thể bị xóa cùng lúc bởi principal ứng dụng nguồn.
- Versioning, immutability hoặc Object Lock theo yêu cầu.
- Encryption key có được bảo vệ độc lập không?
- Replication có tạo bản sao trong account/region riêng không?
- Restore có được kiểm thử định kỳ không?
- Có cảnh báo khi backup job thất bại hoặc dung lượng thay đổi bất thường không?
- Retention có đáp ứng yêu cầu khôi phục và pháp lý không?

Một bản backup được tạo thành công nhưng không thể decrypt hoặc restore không phải là một bản backup hữu ích. Kiểm tra toàn bộ chuỗi từ object tới key và quy trình phục hồi.

## 25. Quy trình ứng phó khi bucket hoặc object bị lộ

Khi phát hiện bucket public ngoài ý muốn, credential bị lộ hoặc truy cập object bất thường:

### Bước 1: Ghi nhận

Ghi bucket ID, provider/account, region, owner, policy, object scope, thời điểm và nguồn phát hiện. Không đưa signed URL hoặc credential đầy đủ vào ticket.

### Bước 2: Xác định dữ liệu

Xác định classification, tenant, số lượng object, version, replica và downstream copy có thể bị ảnh hưởng.

### Bước 3: Bảo toàn bằng chứng

Lưu policy snapshot, control-plane audit, data event, CDN log, KMS event và deployment history theo quy trình. Hạn chế quyền truy cập bằng chứng.

### Bước 4: Containment

Tùy tình huống:
- Thu hồi public access hoặc policy ngoài dự kiến.
- Vô hiệu hóa credential hoặc role bị lộ.
- Thu hồi hoặc rút ngắn signed URL theo khả năng provider.
- Chặn truy cập qua CDN hoặc origin nếu cần.
- Tạm dừng pipeline upload/replication bị ảnh hưởng.
- Bảo vệ backup và key.

Thực hiện theo incident commander và owner; tránh thay đổi làm mất bằng chứng.

### Bước 5: Đánh giá truy cập

Rà soát data event, access log, CDN và audit để xác định object nào được đọc, ghi, xóa hoặc liệt kê. Xác định thời gian phơi lộ và principal liên quan.

### Bước 6: Khắc phục

Thu hẹp IAM/resource policy, sửa ACL, bật guardrail, tách bucket, sửa signed URL flow, cập nhật KMS policy và bổ sung kiểm soát upload.

### Bước 7: Phục hồi

Xác minh object integrity, phục hồi version hoặc backup nếu cần, kiểm tra replica và cache. Xác nhận ứng dụng hợp lệ vẫn hoạt động.

### Bước 8: Rút kinh nghiệm

Xác định nguyên nhân gốc, owner, điểm kiểm soát thiếu, thay đổi pipeline và cảnh báo cần bổ sung. Cập nhật inventory và kiểm thử hồi quy.

## 26. Quy trình kiểm thử bucket có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi provider, account/project, bucket, region, principal test, môi trường, loại thao tác được phép và điều kiện dừng. Không thử trên bucket ngoài quyền kiểm tra.

### Bước 2: Thu thập cấu hình

Lấy bucket policy, IAM policy liên quan, ACL nếu có, public access block, encryption, versioning, lifecycle, replication, CORS, website hosting và logging.

### Bước 3: Kiểm tra public exposure

Dùng console hoặc API read-only để xác định anonymous access, public list/read/write và đường truy cập qua CDN/website endpoint. Không tải dữ liệu nhạy cảm để chứng minh public access; dùng object fixture được phê duyệt.

### Bước 4: Kiểm tra effective access

Dùng policy simulator hoặc công cụ provider để đánh giá principal test có thể list, get, put, delete hoặc quản trị bucket hay không. Xem xét cả identity policy, resource policy, ACL, organization guardrail và KMS policy.

### Bước 5: Kiểm tra signed URL

Dùng object fixture để xác minh method, object scope, expiry và cách xử lý URL hết hạn. Không ghi URL thật vào log hoặc báo cáo.

### Bước 6: Kiểm tra encryption

Xác minh default encryption, key được dùng và quyền decrypt. Dùng object thử nghiệm; không thay key production trong bài kiểm tra.

### Bước 7: Kiểm tra versioning và lifecycle

Tạo fixture trong bucket test, quan sát version/delete marker và mô phỏng lifecycle bằng công cụ phù hợp. Không xóa dữ liệu production để thử retention.

### Bước 8: Kiểm tra logging và alert

Xác nhận control-plane và data-plane event được ghi, có owner và alert khi public policy hoặc quyền rộng thay đổi.

### Bước 9: Kiểm tra replication và event

Xác minh destination, principal, encryption và event consumer. Dùng object fixture để kiểm tra idempotency và retry.

### Bước 10: Ghi bằng chứng

Ghi bucket ID, policy version, principal test, thời điểm, kết quả và owner. Che access key, signed URL, token và nội dung object nhạy cảm.

## 27. Ví dụ lệnh kiểm tra cấu hình read-only

Các lệnh sau minh họa việc đọc cấu hình của bucket AWS S3 thuộc phạm vi được phê duyệt. Thay tên bucket bằng fixture hoặc bucket mà nhóm có quyền kiểm tra.

Kiểm tra public access block:

~~~bash
aws s3api get-public-access-block --bucket example-private-bucket
~~~

Kiểm tra trạng thái bucket policy public:

~~~bash
aws s3api get-bucket-policy-status --bucket example-private-bucket
~~~

Kiểm tra encryption mặc định:

~~~bash
aws s3api get-bucket-encryption --bucket example-private-bucket
~~~

Kiểm tra versioning:

~~~bash
aws s3api get-bucket-versioning --bucket example-private-bucket
~~~

Kiểm tra lifecycle configuration:

~~~bash
aws s3api get-bucket-lifecycle-configuration --bucket example-private-bucket
~~~

Các lệnh này chỉ đọc cấu hình và không chứng minh toàn bộ effective access. Cần xem thêm IAM, resource policy, ACL, organization guardrail, KMS key policy và cấu hình CDN liên quan. Provider khác có công cụ và tên API riêng.

## 28. Ví dụ thực tế: bucket chứa báo cáo khách hàng

Một nền tảng SaaS tạo báo cáo hàng tháng và lưu PDF trong object storage. Backend phát hành signed URL cho người dùng tải trực tiếp. Bucket có CDN để tăng tốc phân phối.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định API, reporting worker, bucket, KMS key, CDN, user và tenant.
2. **Phân loại:** xác định báo cáo chứa dữ liệu confidential và không được public.
3. **Quyền ghi:** reporting worker chỉ ghi vào prefix báo cáo của tenant được xử lý.
4. **Quyền đọc:** backend kiểm tra user và tenant trước khi ký URL.
5. **Signed URL:** giới hạn một object, method GET và thời hạn ngắn.
6. **Bucket policy:** chỉ cho phép workload và CDN origin identity đã xác minh; chặn public access ngoài dự kiến.
7. **Encryption:** bật default encryption bằng key phù hợp và giới hạn quyền decrypt.
8. **CDN:** cấu hình origin access, cache key và invalidation để tránh phục vụ nhầm report.
9. **Audit:** ghi user, tenant, object ID và thời điểm cấp link; không lưu URL đầy đủ.
10. **Lifecycle:** xóa export tạm theo retention và giữ version theo yêu cầu.
11. **Kiểm thử:** dùng hai tenant fixture xác nhận user A không thể xin hoặc sử dụng link của tenant B.
12. **Giám sát:** cảnh báo public policy change, số lượt đọc bất thường và KMS decrypt ngoài mẫu.

Kết quả mong muốn là bucket private, workload chỉ có quyền cần thiết, URL chia sẻ ngắn hạn và mọi bản sao dữ liệu có owner cùng policy rõ ràng.

## 29. Mẫu inventory cho object storage bucket

Ví dụ metadata minh họa:

~~~yaml
bucket_id: CUSTOMER-REPORTS-001
provider: cloud-object-storage
account_or_project: production-data
region: approved-region
owner: reporting-platform
environment: production
classification: confidential
access:
  model: private
  public_access: blocked
  identity_policy: reporting-worker-minimal
  resource_policy: allow-approved-workloads
  acl_mode: disabled_or_not_used
object_layout:
  tenant_prefix: true
  public_prefix: none
delivery:
  model: backend-issued-signed-url
  method: GET
  expiry: short_lived
encryption:
  at_rest: enabled
  key_type: customer_managed
  key_policy_reviewed: true
  in_transit: tls_required
data_protection:
  versioning: enabled
  retention: approved-policy
  object_lock: as_required
  lifecycle_reviewed: true
replication:
  enabled: false
logging:
  control_plane: enabled
  data_access_events: enabled
  signed_url_values: masked
integrations:
  cdn: approved-origin-only
  event_consumer: reporting-audit-worker
review:
  owner: reporting-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật phải phản ánh provider, policy, data classification và owner đã được xác minh.

## 30. Những sai lầm thường gặp

**Cho rằng bucket private là đủ:** IAM, signed URL, CDN, replication và credential vẫn có thể làm lộ object.

**Chỉ kiểm tra bucket policy:** identity policy, ACL, organization guardrail và KMS key policy cũng ảnh hưởng quyền thực tế.

**Dùng tên khó đoán thay authorization:** bucket name và object key không thay thế access control.

**Cấp quyền wildcard:** principal hoặc action quá rộng làm tăng phạm vi khi credential bị lộ.

**Cho rằng CORS bảo vệ bucket:** CORS chỉ ảnh hưởng browser cross-origin; nó không thay thế authorization.

**Coi signed URL như URL bình thường:** signed URL là bearer credential và có thể bị sao chép.

**Không kiểm soát quyền PUT:** attacker hoặc client lỗi có thể ghi đè object, đưa file độc hại hoặc thay nội dung được CDN phục vụ.

**Chỉ mã hóa mà bỏ qua KMS policy:** principal có quyền decrypt rộng vẫn có thể đọc dữ liệu.

**Bỏ qua version cũ:** dữ liệu nhạy cảm có thể còn trong version hoặc replica dù object hiện tại đã thay đổi.

**Tin replication là backup hoàn chỉnh:** replication có thể sao chép cả thao tác xóa hoặc lỗi cấu hình; cần kiểm thử restore độc lập.

**Không bật data access logging:** control-plane audit không cho biết ai đã đọc object.

**Public website dùng chung bucket dữ liệu:** lỗi policy có thể làm lộ backup, export hoặc file nội bộ.

**Xóa bucket mà không kiểm tra DNS:** CNAME hoặc custom domain còn tồn tại có thể tạo rủi ro dangling resource.

**Không kiểm thử cache:** CDN có thể tiếp tục phục vụ object sau khi quyền đã bị thu hồi.

## 31. Checklist rà soát object storage bucket

- [ ] Đã kiểm kê bucket theo provider, account/project, region và owner.
- [ ] Bucket có data classification và mục đích rõ ràng.
- [ ] Public access được chặn mặc định hoặc có exception được phê duyệt.
- [ ] Đã kiểm tra public read, list, write và delete riêng biệt.
- [ ] Đã rà soát identity policy, resource policy và ACL nếu có.
- [ ] Principal, action, resource và condition tuân theo least privilege.
- [ ] Cross-account access có owner, mục đích và thời hạn review.
- [ ] Workload dùng managed identity hoặc credential ngắn hạn khi phù hợp.
- [ ] Production, staging, development và backup được tách quyền.
- [ ] Tenant isolation được kiểm tra ở application và storage policy.
- [ ] Object key, prefix và metadata không được dùng thay authorization.
- [ ] Signed URL/SAS giới hạn object, method và expiry.
- [ ] Signed URL không bị ghi đầy đủ vào log, analytics hoặc ticket.
- [ ] Default encryption và TLS được cấu hình theo policy.
- [ ] KMS key policy, grant, decrypt permission và rotation được rà soát.
- [ ] Versioning và quyền đọc/xóa version được quản lý.
- [ ] Retention, Object Lock và legal hold đáp ứng yêu cầu.
- [ ] Lifecycle rule được review và không xóa nhầm dữ liệu.
- [ ] Replication destination, encryption và delete behavior được kiểm soát.
- [ ] CORS chỉ cho phép origin, method và header cần thiết.
- [ ] Static website bucket tách khỏi dữ liệu private.
- [ ] Event notification xác minh nguồn, schema, idempotency và quyền worker.
- [ ] Upload đi qua quarantine hoặc kiểm tra nội dung phù hợp.
- [ ] CDN origin access, cache key và purge được kiểm thử.
- [ ] Control-plane và data-plane audit được bật theo yêu cầu.
- [ ] Có cảnh báo public access, policy change, bulk read/write/delete và KMS anomaly.
- [ ] Backup được bảo vệ độc lập và đã thử restore.
- [ ] Có quy trình ứng phó khi bucket/object bị lộ.
- [ ] Owner, evidence và ngày rà soát được cập nhật.

## 32. Kết luận

Object storage bucket là một tài sản cloud có thể chứa dữ liệu công khai, nội bộ hoặc nhạy cảm và thường được nhiều workload cùng sử dụng. Bề mặt tấn công không chỉ nằm ở bucket policy mà còn gồm identity policy, ACL, KMS key, signed URL, object key, CDN, CORS, replication, lifecycle và event consumer.

Quản lý an toàn cần inventory đầy đủ, phân loại dữ liệu, chặn public access ngoài dự kiến, cấp quyền tối thiểu, tách tenant và môi trường, bảo vệ credential cùng encryption key, kiểm soát version và replica, đồng thời bật audit phù hợp. Kiểm thử bằng principal và object fixture giúp xác nhận quyền hiệu lực; giám sát policy change và data access giúp phát hiện sớm việc lộ hoặc lạm dụng dữ liệu.

## Thuật ngữ cần nhớ

- **Object storage:** mô hình lưu dữ liệu dưới dạng object cùng metadata và định danh.
- **Bucket:** vùng chứa logic của object storage.
- **Object key:** định danh object bên trong bucket.
- **Control plane:** mặt phẳng quản lý cấu hình và tài nguyên cloud.
- **Data plane:** mặt phẳng thực hiện thao tác đọc, ghi, liệt kê hoặc xóa object.
- **Resource policy:** policy gắn với tài nguyên để xác định principal và action được phép.
- **ACL:** Access Control List, cơ chế cấp quyền ở cấp tài nguyên hoặc object.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Signed URL:** URL có chữ ký cấp quyền truy cập tạm thời.
- **SAS:** Shared Access Signature, cơ chế cấp quyền truy cập có giới hạn trong Azure Storage.
- **KMS:** Key Management Service, dịch vụ quản lý khóa mã hóa.
- **Versioning:** cơ chế giữ nhiều phiên bản của cùng object key.
- **Delete marker:** dấu đánh dấu xóa logic trong hệ thống có versioning.
- **Object Lock:** cơ chế giữ object bất biến theo retention hoặc legal hold.
- **Replication:** sao chép object sang bucket hoặc region khác.
- **CORS:** chính sách cho phép hoặc hạn chế browser truy cập tài nguyên cross-origin.
- **Quarantine:** vùng cách ly object chưa được kiểm tra hoặc phê duyệt.
- **Data access event:** sự kiện ghi nhận thao tác đọc, ghi, liệt kê hoặc xóa dữ liệu.

