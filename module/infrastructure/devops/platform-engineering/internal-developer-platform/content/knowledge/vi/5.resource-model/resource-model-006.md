# Xác định thuộc tính nào người dùng được chọn và thuộc tính do nền tảng quản lý

Trong một **Internal Developer Platform (IDP)**, lập trình viên cần tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn (*golden paths*), trong khi đội platform chịu trách nhiệm về hạ tầng, bảo mật, vận hành và chi phí. Một quyết định thiết kế tưởng nhỏ nhưng ảnh hưởng đến toàn bộ trải nghiệm là: **mỗi thuộc tính của đối tượng nền tảng do ai được lựa chọn, ai được thay đổi và ai chịu trách nhiệm duy trì?**

Giả sử developer cần PostgreSQL cho dịch vụ đặt chỗ. Họ hiểu ứng dụng yêu cầu phiên bản PostgreSQL, dung lượng tối thiểu, môi trường sử dụng và phân loại dữ liệu. Họ không nhất thiết biết VPC, subnet, loại máy, IAM role hoặc chính sách backup nào đã được tổ chức phê duyệt. Nếu form yêu cầu quá nhiều trường hạ tầng, IDP chỉ sao chép giao diện của cloud console. Nếu form che cả những trường quyết định tính đúng đắn của ứng dụng, nền tảng lại cấp sai tài nguyên và khiến developer không thể đáp ứng nhu cầu thực tế.

Bài này thuộc chương **Mô hình tài nguyên** của **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mục tiêu là thiết kế **quyền điều khiển thuộc tính (attribute control)** dựa trên giá trị sản phẩm, trách nhiệm và rủi ro. Đây là bước cần thiết để xây dựng service catalog, project template, self-service API, chính sách bảo vệ và cơ chế đối soát, đồng thời có dữ liệu đo mức thuận tiện của lập trình viên. Mọi tên trường, ví dụ API và chính sách bên dưới là **thiết kế minh họa**, không phải schema mặc định của Backstage, Kubernetes hoặc dịch vụ cloud.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân loại một thuộc tính thành **người dùng lựa chọn**, **người dùng lựa chọn trong giới hạn**, **mặc định do nền tảng cung cấp**, **chỉ nền tảng quản lý**, **giá trị suy ra** hoặc **trạng thái quan sát**.
2. Đặt câu hỏi để quyết định ai có đủ ngữ cảnh và thẩm quyền chọn giá trị, thay vì dựa vào tên trường có vẻ kỹ thuật.
3. Thiết kế bảng chính sách theo **loại đối tượng**, **môi trường**, **lớp dịch vụ**, **vai trò người gọi** và **giai đoạn vòng đời**.
4. Phân biệt <code>requested</code>, <code>defaulted</code>, <code>effective</code> và <code>observed</code>; biết khi nào trả cho developer xem từng giá trị.
5. Xây dựng request schema và giao diện self-service để tự do trong phạm vi cho phép mà không làm mất ràng buộc an toàn.
6. Xác định thuộc tính bất biến, có thể cập nhật trực tiếp, cần workflow thay đổi hoặc hoàn toàn không thể cho người dùng sửa.
7. Thiết kế luồng yêu cầu ngoại lệ với quyền, phạm vi, thời hạn và người chịu trách nhiệm rõ.
8. Đánh giá chất lượng mô hình bằng tình huống cấp database, triển khai service và phản hồi của developer.

## 2. Tình huống: tạo booking API từ một biểu mẫu

Hệ thống đặt chỗ có **System** <code>rental-core</code>, **Service** <code>booking</code>, **Component** <code>booking-api</code> và các môi trường <code>dev</code>, <code>staging</code>, <code>production</code>. Developer dùng portal để tạo service HTTP và yêu cầu database.

Một biểu mẫu chưa có thiết kế trách nhiệm có thể chứa:

~~~text
Tên service:
Repository URL:
Kubernetes cluster:
Kubernetes namespace:
Cloud account:
Subnet:
Security group:
IAM role:
Container image:
CPU request:
CPU limit:
Replica count:
Database engine:
Database major version:
Database instance class:
Backup retention:
Encryption key:
Log destination:
On-call team:
~~~

Mỗi trường trên có thể cần ở một **hệ thống kỹ thuật nào đó**, nhưng không có nghĩa người tạo service phải được quyền nhập trực tiếp. Nếu portal mặc định cho phép nhập tất cả, một lỗi gõ sai subnet có thể làm deployment không truy cập được database; lựa chọn instance lớn có thể vượt ngân sách; lựa chọn quyền quá rộng có thể tạo rủi ro bảo mật.

Ngược lại, nếu portal chỉ có nút “Tạo ứng dụng” mà không hỏi version database hoặc khả năng xử lý thông điệp, developer có thể nhận một hệ thống không đáp ứng yêu cầu tương thích.

**Bài toán thực sự:** mỗi trường phải có **ý nghĩa đối với người sử dụng**, **nguồn có thẩm quyền** và **quy tắc thay đổi**. Một trường có thể rất kỹ thuật nhưng vẫn phải do developer quyết định (ví dụ engine major version); một trường có thể nhìn có vẻ đơn giản nhưng chỉ platform được kiểm soát (ví dụ vùng lưu dữ liệu có giới hạn pháp lý).

## 3. Sáu loại quyền điều khiển thuộc tính

Để thiết kế contract, có thể bắt đầu với sáu lớp kiểm soát. Đây là **khung phân loại đề xuất**, không phải một tiêu chuẩn bắt buộc.

| Lớp | Ai có quyền quyết định? | Ví dụ | Cách thể hiện trên portal/API |
| --- | --- | --- | --- |
| **User-selected** | Developer/owner chọn trong phạm vi quyền chung | Tên hiển thị, mô tả, liên kết tài liệu | Trường nhập/chọn, kiểm tra schema |
| **User-constrained** | Developer chọn từ tập giá trị hoặc hạn mức policy cho phép | Database version, service class, storage tối thiểu | Dropdown/range có giải thích giới hạn |
| **Platform-defaulted** | Platform đưa ra mặc định; developer có thể override khi được phép | TTL preview, workload size trong một class | Hiển thị giá trị đề xuất và điều kiện chỉnh |
| **Platform-controlled** | Platform/operator/policy quyết định và cập nhật | Cloud account, subnet, IAM trust, lớp mã hóa bắt buộc | Read-only, thường ẩn trong luồng cơ bản |
| **Derived/computed** | Hệ thống tính từ dữ liệu khác và quy tắc | Canonical ID, placement đã chọn, cost estimate | Trả trong response; có nguồn và thời điểm tính |
| **Observed/status** | Controller/provider xác nhận từ thực tế | Resource instance ID, readiness, deployed revision | Không nhận trong user spec; hiển thị trạng thái |

Trong một số thiết kế, <code>platform-defaulted</code> có thể tách thành **user-overridable** và **locked default**. Điều quan trọng hơn số nhóm là mọi thuộc tính có **owner rõ, chính sách ghi rõ và nguồn chân lý rõ**.

### 3.1. Thuộc tính có thể ở nhóm khác tùy ngữ cảnh

Ví dụ <code>replicas</code>:

- Một service staging đơn giản có thể cho developer chọn số replica trong khoảng 1–3.
- Production quan trọng có thể yêu cầu số replica tối thiểu do policy khóa.
- Workload autoscaling có thể cho developer chọn **min/max** nhưng số replica thực tế do autoscaler điều chỉnh.
- Preview environment có thể cố định một replica để giảm chi phí.

Do đó không nên gán quyền chỉ theo tên field <code>replicas</code>. Cần xét **kind + environment + class + caller role + lifecycle phase + cách vận hành**.

### 3.2. Nguồn chân lý khác với người được quyền đề xuất

Developer có thể **đề xuất** một service class, trong khi policy engine có quyền từ chối. Developer có thể chọn một deployment strategy trong danh sách, nhưng controller sẽ ghi **strategy thực tế đã áp dụng**. Người dùng có quyền sửa một trường không có nghĩa request của họ được thực thi mà không qua validation.

Phân biệt ba loại quyền:

- **Propose/write desired:** ai được gửi giá trị mong muốn?
- **Approve/authorize:** ai quyết định có cho phép giá trị đó?
- **Observe/reconcile:** hệ thống nào xác nhận giá trị đã được áp dụng?

Đó là sự phân chia giữa **ý định người dùng**, **chính sách nền tảng** và **trạng thái vận hành**.

## 4. Bộ câu hỏi để phân loại một thuộc tính

Trước khi đưa một trường vào manifest self-service, product owner và đội kỹ thuật nên trả lời:

1. **Ai có thông tin đúng nhất?** Developer hiểu yêu cầu tương thích, platform hiểu topology mạng và chuẩn bảo mật.
2. **Giá trị có thay đổi chức năng ứng dụng không?** Engine version, queue delivery semantics và timezone xử lý nghiệp vụ có thể là thuộc tính của ứng dụng.
3. **Giá trị có tác động tới tenant hoặc người dùng khác không?** Chia sẻ cụm, quota, routing toàn tổ chức và khóa mã hóa thường cần ràng buộc mạnh.
4. **Sai giá trị gây rủi ro gì?** Mất dữ liệu, downtime, lộ secret, chi phí tăng hay chỉ thay đổi tên hiển thị?
5. **Có thể tự động hóa lựa chọn bằng policy/capability không?** Nếu platform đã biết class và environment, developer không cần chọn instance type.
6. **Giá trị có liên quan đến luật/hợp đồng không?** Data residency phải được thể hiện như constraint có ý nghĩa và kiểm soát chặt.
7. **Giá trị có ổn định qua thay provider không?** <code>minStorageGiB</code> dễ chuyển đổi hơn SKU của một cloud cụ thể.
8. **Có thể kiểm tra được sau cấp phát không?** Nếu không, không nên hứa đây là thuộc tính được bảo đảm.
9. **Khi thay đổi cần thao tác gì?** Chỉnh metadata, restart, migration, approval, hay cấp lại tài nguyên?
10. **Có đường ngoại lệ hợp pháp không?** Nhu cầu hiếm nhưng chính đáng cần được ghi nhận và giải quyết qua cơ chế kiểm soát.

### 4.1. Cây quyết định thực hành

~~~mermaid
flowchart TD
    A["Thuộc tính mới"] --> B{"Chỉ mô tả trạng thái thực tế?"}
    B -->|"Có"| OBS["Observed: controller/provider ghi"]
    B -->|"Không"| C{"Có thể tính đáng tin từ dữ liệu khác?"}
    C -->|"Có"| DER["Derived: hệ thống tính + công bố nguồn"]
    C -->|"Không"| D{"Ảnh hưởng bảo mật, tenant, dữ liệu hoặc hạ tầng chung?"}
    D -->|"Có"| E{"Có thể biểu diễn nhu cầu bằng constraint an toàn?"}
    E -->|"Có"| SELECT["Cho chọn constraint theo policy"]
    E -->|"Không"| PLATFORM["Platform-controlled hoặc approval"]
    D -->|"Không"| F{"Developer cần quyết định để ứng dụng hoạt động đúng?"}
    F -->|"Có"| USER["User-selected / constrained"]
    F -->|"Không"| DEFAULT["Platform default; cân nhắc override có giới hạn"]
~~~

Sơ đồ là công cụ thảo luận. Trong thực tế, có thuộc tính cần kết hợp nhiều câu trả lời: ví dụ người dùng chọn data classification, security owner quyết định chính sách bảo vệ, còn controller xác nhận encryption đã áp dụng. Khi đó cần **tách field** thay vì ép mọi trách nhiệm vào một trường.

### 4.2. Phân biệt requirement với implementation choice

Ví dụ yêu cầu tính sẵn sàng:

| Phát biểu | Lớp hợp đồng | Vì sao |
| --- | --- | --- |
| “Ứng dụng cần mức khả dụng business-critical” | Ý định/class do user chọn có kiểm soát | Nói về kết quả và trách nhiệm nghiệp vụ |
| “Cần cách ly lỗi giữa các miền khả dụng” | Constraint hoặc thuộc tính class | Có ý nghĩa với reliability |
| “Dùng node pool <code>np-12</code>” | Implementation của platform | Gắn với topology hiện tại |
| “Chạy trên cluster có tên <code>prod-e1</code>” | Placement thực tế/platform | Có thể thay đổi khi platform nâng cấp |
| “Deployment hiện chạy ở 3 replica” | Observed status | Tính từ runtime, không phải lời khai của developer |

Cùng chủ đề availability nhưng các trường nằm ở những lớp khác nhau; biểu mẫu nên yêu cầu **mức dịch vụ và ràng buộc**, để platform chọn topology đáp ứng.

## 5. Bảng điều khiển theo loại tài nguyên

Một IDP cần lập **attribute control matrix** theo từng sản phẩm. Bảng dưới đây là ví dụ cho ba hành trình thường gặp.

### 5.1. Tạo Service từ template

| Thuộc tính | Ai chọn/duy trì? | Ghi chú |
| --- | --- | --- |
| <code>displayName</code>, <code>description</code> | Developer | Kiểm tra độ dài, nội dung và quyền sửa |
| <code>serviceSlug</code> | Developer chọn có giới hạn | Duy nhất trong scope; đổi tên có quy trình |
| <code>serviceId</code> | Registry cấp | Bất biến; không lấy repository làm ID |
| <code>systemRef</code> | Developer chọn từ system được phép | Registry kiểm tra quan hệ và owner |
| <code>ownerRef</code> | Thường lấy từ team người tạo; có workflow đổi | Người dùng không tự chỉ định team bất kỳ |
| <code>templateId</code> | Developer chọn từ catalog được phép | Template phải có version và support |
| <code>repositoryName</code> | Developer đề xuất theo naming policy | Platform đảm bảo không trùng, tạo với quyền phù hợp |
| <code>repositoryProvider</code> | Mặc định platform chọn; tùy tổ chức | Có thể cho chọn khi có nhu cầu được phê duyệt |
| <code>CI identity</code> | Platform-controlled | Workload identity, quyền tối thiểu |
| <code>buildArtifactRef</code> | Build system tạo | Không cho tùy ý khai artifact đã build nếu chưa xác minh |

Khi tạo service, template giúp **khởi tạo repo, cấu hình CI, docs và metadata mặc định**; registry bảo toàn ID logic và các quan hệ. Đổi provider Git hoặc cấu trúc repository về sau không làm thay service ID.

### 5.2. Cấp DatabaseClaim

| Thuộc tính | Lớp điều khiển | Ràng buộc quan trọng |
| --- | --- | --- |
| <code>serviceRef</code> | User-selected trong quyền được cấp | Phải tồn tại và thuộc phạm vi có quyền |
| <code>environmentRef</code> | User-constrained | Không vượt môi trường được phép thao tác |
| <code>engine.family</code> | User-constrained | Một số engine/class chỉ ở các environment nhất định |
| <code>engine.majorVersion</code> | User-constrained | Tương thích và capability của backend |
| <code>serviceClass</code> | User-constrained | <code>sandbox</code>, <code>standard</code>, <code>business-critical</code> chỉ là ví dụ |
| <code>minStorageGiB</code> | User-constrained | Quota, capacity và chi phí |
| <code>dataClassification</code> | Owner khai báo; policy xác thực | Giá trị thấp sai có thể gây rủi ro bảo vệ dữ liệu |
| <code>consumerRefs</code> | User-constrained | Quan hệ thuộc service/tenant hợp lệ |
| <code>backupPolicy</code> | Theo service class, có thể yêu cầu nâng mức | Không cho tắt backup bắt buộc ở production |
| <code>dbInstanceClass</code> | Platform-controlled | Mapping từ class/capacity và giới hạn thực |
| <code>networkSubnet</code> | Platform-controlled | Security/placement profile |
| <code>encryptionKeyRef</code> | Platform-controlled hoặc approved ref | Không nhận nguyên secret/key material |
| <code>providerResourceId</code> | Observed | Chỉ có sau khi provider cấp phát thành công |
| <code>connectionSecretRef</code> | Platform tạo và kiểm soát truy cập | Không trả plaintext credential |
| <code>status.phase</code> | Controller-observed | Không nhận qua request body của developer |

Các tiêu chí cho <code>dataClassification</code> cần được văn bản hóa. Chủ sở hữu dữ liệu hiểu nội dung và mục đích sử dụng, nhưng không được tự hạ classification để né policy; có thể cần kiểm chứng hoặc phê duyệt bởi data governance.

### 5.3. Triển khai một Component

| Thuộc tính | Lớp điều khiển | Ghi chú |
| --- | --- | --- |
| <code>componentRef</code> | User-constrained | Chỉ component caller có quyền deploy |
| <code>environmentRef</code> | User-constrained | Staging và production có quyền/gate khác nhau |
| <code>artifactDigest</code> | Developer/pipeline chọn từ artifact đã xác minh | Tránh triển khai tag mutable không kiểm chứng |
| <code>workloadClass</code> | User-constrained | <code>standard-http</code>, <code>worker</code>, <code>batch</code> |
| <code>minReplicas</code>, <code>maxReplicas</code> | User-constrained nếu class hỗ trợ | Platform áp dụng minimum/capacity policy |
| <code>actualReplicas</code> | Observed | Autoscaler/runtime quyết định số thực tế |
| <code>cluster</code>, <code>namespace</code> | Platform-controlled | Suy ra từ environment/placement |
| <code>serviceAccount</code>, <code>networkPolicy</code> | Platform-controlled | Quyền và kết nối tối thiểu |
| <code>ingressHostname</code> | Platform cấp hoặc user đề xuất theo policy | Xác thực DNS, ownership và TLS |
| <code>deployedRevision</code> | Observed | Nguồn từ delivery/runtime, không do UI tự khai |

Những bảng trên giúp nhóm sản phẩm quyết định **giao diện**, **contract** và **policy** trước khi lập trình adapter. Chúng cũng phơi bày chỗ cần workflow phụ: ví dụ đổi owner hoặc chọn hostname production thường không thể được xử lý như sửa một trường text thông thường.

## 6. Thuộc tính thay đổi theo môi trường, service class và vòng đời

Phân loại quyền phải có **ngữ cảnh**, không chỉ là cờ <code>editable: true</code> gắn vĩnh viễn cho tên field.

### 6.1. Ví dụ theo môi trường

| Thuộc tính | Preview/dev | Staging | Production |
| --- | --- | --- | --- |
| Database class | Thường cho sandbox | Standard theo policy | Có thể chỉ class đạt chuẩn production |
| TTL | Developer chọn trong giới hạn | Theo lifecycle/chi phí | Thường không có TTL tự hủy tùy ý |
| Storage | Quota nhỏ, có thể tự tăng | Trong quota nhóm | Thay đổi có đánh giá tác động |
| Backup | Theo class, có thể không cam kết phục hồi dữ liệu giả | Có cấu hình kiểm thử phục hồi | Bắt buộc đáp ứng data policy và recovery objectives |
| Public exposure | Thường tắt theo mặc định | Theo allowlist | Qua gateway/domain/TLS đã quản lý |
| Deploy approval | Có thể tự động | Tự động với kiểm tra | Theo mức quan trọng và chính sách release |
| Replica policy | Có thể ít replica | Phục vụ kiểm thử | Đảm bảo ngưỡng phù hợp SLO/capacity |

Một service có criticality cao ở production không có nghĩa developer không được chọn bất kỳ thuộc tính nào. Họ vẫn cần chọn revision hoặc rollout intent trong quyền được cấp, còn platform áp dụng guardrail phù hợp.

### 6.2. Quyền thay đổi theo giai đoạn lifecycle

Lúc **create**, developer có thể chọn engine family và major version. Sau khi database chứa dữ liệu thật, đổi engine family không còn là sửa cấu hình thông thường; nó có thể đòi hỏi migration và phê duyệt.

Các trường nên có bảng đặc tính tối thiểu:

| Trường | Khi tạo | Khi cập nhật | Khi retire/xóa |
| --- | --- | --- | --- |
| ID chuẩn | Server cấp | Bất biến | Giữ dấu vết, không tái sử dụng |
| Display name | Developer chọn | Có thể rename | Giữ lịch sử để audit |
| Database version | Chọn trong capability | Qua upgrade/migration workflow | Không còn thao tác nếu đã deprovision |
| Storage minimum | Chọn trong quota | Có thể tăng theo policy; giảm cần đánh giá dữ liệu | Theo retention/deprovision |
| Owner | Lấy từ ngữ cảnh/cho chọn có hạn | Transfer ownership có kiểm chứng | Vẫn cần owner giải quyết dữ liệu |
| Placement backend | Platform chọn | Có thể chuyển qua migration có kiểm soát | Provider deprovision theo policy |
| Resource status | Controller báo | Controller đối soát | Controller xác minh xóa |

### 6.3. Sự khác biệt giữa quyền thao tác và quyền phê duyệt

Một developer có thể **gửi yêu cầu tăng storage**, nhưng việc chấp thuận tăng vượt quota cần người phê duyệt. Một team có thể **đề xuất chuyển owner** nhưng chỉ hoàn thành sau khi team nhận chấp thuận. Do đó contract có thể có:

- <code>canRequest</code>: có được gửi yêu cầu không?
- <code>allowedValues</code>: những giá trị hợp lệ với ngữ cảnh hiện tại.
- <code>requiresApproval</code>: điều kiện nào cần phê duyệt.
- <code>effectivePolicy</code>: policy nào quyết định kết quả.
- <code>canApplyDirectly</code>: có thể thực hiện mà không cần workflow thay đổi dài hay không.

Không để giao diện hiển thị “editable” mà API luôn từ chối vì user không có quyền. Portal nên lấy capability/permission hiện hành để hiển thị đường đi phù hợp.

## 7. Thiết kế hợp đồng dữ liệu: desired, effective và observed

Một sai lầm thường gặp là chỉ lưu một bản <code>spec</code> rồi ghi đè nó bằng các giá trị platform tự chọn. Khi đó developer không biết chính xác mình đã yêu cầu gì và nền tảng đã áp dụng gì.

Một thiết kế rõ ràng có thể tách:

- **Requested spec:** giá trị user gửi và chịu trách nhiệm khai báo.
- **Effective spec:** giá trị sau default, policy, normalization và lựa chọn đã được chấp nhận.
- **Planned implementation:** cách platform dự định thực hiện, có thể mang tính nội bộ.
- **Observed status:** giá trị được controller xác nhận từ provider/runtime.

Ví dụ request:

~~~yaml
# Hợp đồng ví dụ, không phải schema của sản phẩm có sẵn
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  name: booking-data
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumerRefs:
    - component:org-rental/booking-api
~~~

Response sau khi chấp nhận và cấp phát thành công, ở dạng rút gọn:

~~~yaml
apiVersion: idp.example/v1
kind: DatabaseClaim
metadata:
  id: claim-7f2a
  name: booking-data
  generation: 1
  tenant: org-rental
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/staging
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    minStorageGiB: 20
  data:
    classification: internal
  consumerRefs:
    - component:org-rental/booking-api
effectiveSpec:
  engine:
    family: postgresql
    majorVersion: "16"
  class: standard
  capacity:
    allocatedGiB: 25
  backup:
    policyRef: backup-policy:staging-standard
  network:
    profileRef: network-profile:private-staging
status:
  phase: Ready
  observedGeneration: 1
  resourceInstanceRef: resource-instance:org-rental/ri-a125
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderConfirmed
    - type: ConsumerAccessReady
      status: "True"
      reason: BindingVerified
~~~

Ở ví dụ này, platform cấp 25 GiB để đáp ứng **tối thiểu** 20 GiB vì backend có mức cấp phát theo bậc. Đây là hành vi hợp lệ **nếu contract định nghĩa storage là minimum**, hiển thị kích thước thực, và không vượt ràng buộc chi phí/quota của người dùng. Nếu field được định nghĩa là “chính xác 20 GiB”, hệ thống không được âm thầm đổi thành 25 GiB.

### 7.1. Công bố nguồn gốc của một giá trị

Để người dùng tin được kết quả, có thể ghi provenance:

~~~json
{
  "field": "effectiveSpec.backup.policyRef",
  "value": "backup-policy:staging-standard",
  "source": "platform-policy",
  "policyRef": "database-standard-v2",
  "resolvedAt": "2026-12-01T08:00:00Z"
}
~~~

Đối với giá trị do user nhập, lưu <code>source=user-request</code>; đối với giá trị theo mặc định, <code>source=platform-default</code>. Không nhất thiết phải lưu provenance đầy đủ cho mọi trường nhỏ, nhưng các trường liên quan bảo mật, chi phí và compatibility rất đáng có.

### 7.2. Phân biệt omitted, null và explicit value

Ba yêu cầu sau có thể mang nghĩa khác nhau:

~~~yaml
# A: không khai; platform áp dụng default của class
spec:
  backup: {}
---
# B: đề xuất tắt backup (có thể bị policy từ chối)
spec:
  backup:
    enabled: false
---
# C: yêu cầu áp dụng policy đã công bố
spec:
  backup:
    policyRef: backup-policy:standard
~~~

Nếu cho phép <code>null</code>, phải quyết định <code>null</code> có nghĩa “xóa override”, “không xác định” hay “tắt tính năng”. Không dựa vào cách parser mặc định để quyết định một thay đổi có ảnh hưởng dữ liệu. API nên có semantics rõ cho <code>PATCH</code>, field mask hoặc endpoint chuyển trạng thái đặc biệt.

### 7.3. Đừng đưa observed state trở lại requested spec

Nếu autoscaler hiện chạy 5 replica, điều đó không nhất thiết là giá trị developer đã yêu cầu. Nếu backend chuyển region trong phạm vi đã được phê duyệt, không nên sửa <code>environmentRef</code> của developer thành một tên cluster cụ thể. Hãy giữ **ý định**, **quyết định áp dụng** và **quan sát thực tế** riêng để audit và đối soát.

## 8. API về lựa chọn hợp lệ: capability và policy cùng điều khiển form

Form không nên lưu cứng các giá trị trong mã frontend. Một user có quyền với staging và production có thể nhìn thấy các class khác nhau; quota và khả năng provider có thể thay đổi.

Một endpoint tham khảo:

~~~http
GET /api/v1/capabilities/database-claims?serviceRef=service%3Aorg-rental%2Fbooking&environmentRef=environment%3Aorg-rental%2Fstaging HTTP/1.1
Authorization: Bearer <access-token>
~~~

Phản hồi được **lọc theo quyền và ngữ cảnh**:

~~~json
{
  "apiVersion": "idp.example/v1",
  "kind": "DatabaseClaim",
  "environment": "staging",
  "fields": {
    "spec.engine.family": {
      "control": "user-constrained",
      "allowedValues": ["postgresql"],
      "required": true
    },
    "spec.engine.majorVersion": {
      "control": "user-constrained",
      "allowedValues": ["15", "16"],
      "required": true
    },
    "spec.class": {
      "control": "user-constrained",
      "allowedValues": ["sandbox", "standard"],
      "default": "standard"
    },
    "spec.capacity.minStorageGiB": {
      "control": "user-constrained",
      "minimum": 1,
      "maximum": 100,
      "unit": "GiB"
    },
    "spec.providerAccount": {
      "control": "platform-controlled",
      "visible": false
    }
  },
  "evaluatedAt": "2026-12-01T08:00:00Z",
  "policyVersion": "database-policy-v2"
}
~~~

Đây là dữ liệu UI/contract minh họa. **Không xem danh sách trả về là giấy phép có hiệu lực vô thời hạn**: policy, quota và capability có thể thay đổi trước khi người dùng nhấn Tạo. Server phải xác thực lại payload tại thời điểm nhận và tại các bước thực thi có rủi ro.

### 8.1. Một request hợp lệ về schema vẫn có thể sai về quyền

Ví dụ:

~~~yaml
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  class: business-critical
~~~

Một developer có thể nhìn thấy schema đúng nhưng không có quyền cấp database production. API phải từ chối theo **authorization**, bất kể frontend đã ẩn hay hiện lựa chọn. Không nên chỉ kiểm tra role ở UI, vì script hoặc CLI có thể gọi API trực tiếp.

### 8.2. Phản hồi khi field bị khóa

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "error": {
    "code": "FIELD_PLATFORM_MANAGED",
    "message": "Thuộc tính providerAccount do nền tảng quản lý.",
    "fieldErrors": [
      {
        "path": "spec.providerAccount",
        "reason": "READ_ONLY_FIELD"
      }
    ],
    "nextActions": [
      "Xóa trường khỏi manifest yêu cầu",
      "Xem lựa chọn region/placement được hỗ trợ nếu có nhu cầu đặc biệt"
    ],
    "requestId": "req-7f2a"
  }
}
~~~

Trong một API chuẩn hóa, trường khóa do client gửi có thể được xử lý bằng 400 hoặc 422 tùy hợp đồng; điều quan trọng là **không âm thầm tin giá trị client gửi** và trả lý do cụ thể. Không tiết lộ tên account hoặc network nội bộ cho người không đủ quyền.

## 9. Schema machine-readable cần phản ánh quyền và vòng đời

Có thể chia schema thành **input schema**, **output schema** và **policy metadata**.

- **Input schema** quy định trường developer được phép gửi cho thao tác cụ thể.
- **Output schema** mô tả dữ liệu platform trả, kể cả computed/observed fields.
- **Policy metadata** quyết định allowed values, approval và default theo identity, class, environment và thời điểm.
- **Transition contract** quy định trường nào mutable và những thay đổi nào yêu cầu workflow.

Một schema giản lược:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseClaimCreateSpec",
  "type": "object",
  "required": ["serviceRef", "environmentRef", "engine", "class"],
  "additionalProperties": false,
  "properties": {
    "serviceRef": { "type": "string", "minLength": 1 },
    "environmentRef": { "type": "string", "minLength": 1 },
    "engine": {
      "type": "object",
      "required": ["family", "majorVersion"],
      "additionalProperties": false,
      "properties": {
        "family": { "const": "postgresql" },
        "majorVersion": { "type": "string", "pattern": "^[0-9]+$" }
      }
    },
    "class": {
      "type": "string",
      "enum": ["sandbox", "standard", "business-critical"]
    },
    "capacity": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "minStorageGiB": { "type": "integer", "minimum": 1 }
      }
    }
  }
}
~~~

Schema trên cố ý **không có** <code>cloudAccount</code>, <code>subnet</code>, <code>resourceInstanceId</code> hoặc <code>status</code> trong đầu vào. Nếu client gửi các trường này, <code>additionalProperties: false</code> ở từng object có liên quan có thể giúp từ chối.

**Lưu ý quan trọng:** các chú thích như <code>readOnly</code> trong OpenAPI/JSON Schema không phải cơ chế phân quyền tự thực thi. Server vẫn phải kiểm tra quyền ghi, tách request DTO khỏi object nội bộ và chặn các trường chỉ controller được cập nhật. Nếu dùng một model serialize cho cả input lẫn output, rất dễ vô tình cho phép **mass assignment** vào các thuộc tính như owner, status hoặc tenant.

### 9.1. Cách thiết kế update schema

Thao tác create và update thường **không có cùng quyền sửa**. Ví dụ engine version cho phép chọn lúc tạo, nhưng thay đổi sau đó phải đi qua upgrade operation; owner chuyển bằng transfer workflow; resource ID không sửa được.

Có thể định nghĩa:

~~~text
CreateDatabaseClaim:
  engine.majorVersion: writable (constrained)
  class: writable (constrained)
  minStorageGiB: writable (constrained)
  providerAccount: forbidden

UpdateDatabaseClaim:
  minStorageGiB: writable with quota check
  engine.majorVersion: upgrade workflow only
  data.classification: governed change workflow
  providerAccount: forbidden
  status: forbidden
  id: immutable
~~~

Một endpoint <code>PATCH</code> chung không có nghĩa mọi field đều cho sửa. Server phải thực thi field-level authorization sau khi phân giải identity và ngữ cảnh.

## 10. Mặc định của nền tảng: giảm thao tác nhưng phải minh bạch

Một default tốt giảm số quyết định cần đưa ra. Tuy nhiên default chỉ có giá trị khi người dùng biết **điều gì được chọn** và **điều kiện nào khiến default thay đổi**.

### 10.1. Các loại default phổ biến

| Loại | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Context default** | Environment lấy từ workspace đang mở | Hiển thị rõ để tránh triển khai nhầm |
| **Product class default** | Database <code>standard</code> có backup policy mặc định | Công bố đặc tính và giới hạn |
| **Policy-enforced value** | Encryption luôn bật với dữ liệu confidential | Không cho override trái policy |
| **Calculated default** | Replica baseline dựa trên class và tải ước tính | Nêu cách điều chỉnh/giới hạn khi cần |
| **Operational default** | Log/metrics destination theo environment | Có thể read-only, phải truy xuất được |
| **Temporary environment default** | Preview có TTL 48 giờ | Hiển thị ngày hết hạn và quyền gia hạn |

**Default không đồng nghĩa “có thể bị bỏ qua”**. Một trường không xuất hiện trong request vẫn có thể có giá trị quan trọng do platform áp dụng. Effective spec nên cho thấy kết quả để developer không phải đoán.

### 10.2. Khi default thay đổi

Giả sử policy <code>standard</code> tăng backup retention từ 7 lên 14 ngày. Có hai hướng:

- **Snapshot-at-create:** resource cũ giữ 7 ngày đến khi chủ động migrate/update.
- **Continuously-managed:** controller áp dụng policy mới cho các resource thuộc class đó theo quy trình.

Không có đáp án chung. Đội platform phải công bố **semantics theo version**, mức độ tác động và quy trình thay đổi. Với production, tăng hoặc giảm retention có thể ảnh hưởng chi phí, tuân thủ và dữ liệu; không được âm thầm áp dụng nếu chính sách yêu cầu kiểm soát.

### 10.3. Khi user được override

Cho phép override nếu nó mang lại lợi ích thực và nền tảng có thể bảo đảm giới hạn. Ví dụ developer có thể chọn TTL 24–72 giờ cho preview, nhưng không được vô hiệu hóa TTL của môi trường vốn được tạo để tự hủy.

Điều kiện override nên có:

1. Ranh giới giá trị (enum/range).
2. Quyền theo vai trò và environment.
3. Kiểm tra quota và chi phí.
4. Quy tắc cập nhật/rollback.
5. Dữ liệu audit.
6. Phản hồi thể hiện rõ override được chấp thuận hay bị chặn.

## 11. Tính bất biến và khả năng sửa phải theo thuộc tính

Mô hình cần phân biệt **immutable**, **mutable**, **conditionally mutable**, **workflow-only** và **observed-only**.

| Phân loại thay đổi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Immutable** | Không sửa sau tạo; tạo object mới nếu cần | Canonical ID, kind |
| **Mutable metadata** | Sửa trực tiếp trong quyền cho phép | Display name, mô tả, liên kết tài liệu |
| **Conditionally mutable** | Sửa khi thỏa quota/role/phase | Min storage, replica bounds |
| **Workflow-only** | Thay đổi qua tiến trình phê duyệt/migration | Đổi owner, region dữ liệu, engine major version |
| **Observed-only** | Không có API user write | Actual replicas, provider ID, Ready conditions |

Một thuộc tính không thể sửa trực tiếp không có nghĩa developer không được yêu cầu thay đổi. Họ có thể tạo một **change request** với thông tin tác động, và platform thực hiện workflow phù hợp.

### 11.1. Ví dụ yêu cầu chuyển từ PostgreSQL 15 sang 16

Nếu database đang phục vụ production, thao tác:

~~~http
PATCH /api/v1/database-claims/claim-7f2a
Content-Type: application/json

{
  "spec": {
    "engine": {
      "majorVersion": "16"
    }
  }
}
~~~

có thể **không được phép** nếu contract chỉ cho đổi version thông qua upgrade workflow. API nên trả lỗi có hành động tiếp theo:

~~~json
{
  "error": {
    "code": "FIELD_REQUIRES_WORKFLOW",
    "fieldErrors": [
      {
        "path": "spec.engine.majorVersion",
        "reason": "UPGRADE_OPERATION_REQUIRED"
      }
    ],
    "nextActions": [
      {
        "action": "CREATE_UPGRADE_REQUEST",
        "target": "/api/v1/database-upgrades"
      }
    ]
  }
}
~~~

Workflow nâng cấp cần kiểm tra tương thích, backup, tác động downtime, phương án rollback và quyền phê duyệt. Đừng coi mọi thao tác sửa <code>spec</code> là an toàn hoặc có thể áp dụng ngay lập tức.

### 11.2. Tránh race khi sửa

Nếu hai caller cùng tăng dung lượng hoặc sửa owner, nên dùng **optimistic concurrency** với ETag/generation:

~~~http
PATCH /api/v1/database-claims/claim-7f2a
If-Match: "generation-4"
Content-Type: application/json

{
  "spec": {
    "capacity": {
      "minStorageGiB": 40
    }
  }
}
~~~

Nếu version đã thay đổi, server trả <code>412 Precondition Failed</code> thay vì ghi đè cập nhật mới. Cả quyền sửa theo field lẫn kiểm tra version cần được thực thi trong cùng logic giao dịch thích hợp.

## 12. Chính sách bảo vệ đặt ở đâu?

Với field-level control, cần phân biệt **ba nơi triển khai**:

- **Portal/CLI:** hỗ trợ người dùng hiểu trường nào khả dụng và vì sao bị khóa.
- **API server:** nguồn thực thi kiểm tra schema, identity, policy, field-level authorization và concurrency.
- **Controller/adapter:** kiểm tra lại những ràng buộc liên quan lúc thực thi và xác nhận observed state.

Không được coi việc một input bị disable trên frontend là kiểm soát bảo mật; attacker hoặc script có thể gọi API trực tiếp. Ngoài ra, policy có thể thay đổi giữa lúc yêu cầu được chấp nhận và khi controller thực thi. Các điều kiện có rủi ro cao phải được đối soát lại.

### 12.1. Mô hình chính sách theo ngữ cảnh

Một biểu thức chính sách minh họa:

~~~text
canWrite(field, caller, object, action, environment) =
  field is declared writable for action
  AND caller has permission on object and environment
  AND proposed value is within allowed domain
  AND object lifecycle permits the change
  AND quotas and data policies are satisfied
  AND required approval exists when applicable
~~~

Kết quả nên phân biệt:

- <code>ALLOWED</code>: thao tác hợp lệ.
- <code>DENIED_BY_PERMISSION</code>: caller thiếu quyền.
- <code>INVALID_VALUE</code>: giá trị ngoài domain.
- <code>POLICY_CONSTRAINT_VIOLATION</code>: vi phạm data/region/quota.
- <code>WORKFLOW_REQUIRED</code>: cần tiến trình riêng.
- <code>UNSUPPORTED_CAPABILITY</code>: không có backend đáp ứng.
- <code>CONFLICT</code>: state/revision đã thay đổi.

Một quyết định bị từ chối cần **lý do dễ hiểu và hành động sửa**. Không cho người dùng sửa được bằng cách thử ngẫu nhiên những giá trị không được công bố.

### 12.2. Các tình huống bắt buộc kiểm tra bằng API

| Yêu cầu | Kỳ vọng |
| --- | --- |
| Developer gửi <code>status.phase=Ready</code> | Từ chối; controller sở hữu status |
| Developer tự gửi <code>tenant=other-org</code> | Kiểm tra identity và từ chối truy cập trái phạm vi |
| Chọn instance class cloud ngoài policy | Từ chối field không được công bố trong contract |
| Chọn PostgreSQL major version không có backend phù hợp | Lỗi capability, không cấp âm thầm version khác |
| Chọn database backup disabled ở production | Từ chối theo policy hoặc class không cho override |
| Tăng storage vượt quota | Từ chối/quy trình xin quota, không cấp vượt hạn mức |
| Thay owner bằng team không nhận bàn giao | Không áp dụng; chuyển sang workflow transfer |
| Deployment staging trỏ database production | Kiểm tra binding cross-environment, thường từ chối |
| Caller gửi lại idempotency key với payload khác | Báo conflict; không tạo trùng |
| Policy đổi sau khi API chấp nhận yêu cầu | Controller đánh giá lại những điều kiện bắt buộc trước hành động |

Các test nên kiểm tra cả đường **trực tiếp qua API**, không chỉ thao tác từ portal.

## 13. Thiết kế trải nghiệm: ẩn độ phức tạp đúng chỗ

Một form tốt giảm số lựa chọn mặc định nhưng không làm mất khả năng giải thích.

### 13.1. Chế độ cơ bản cho developer

Ví dụ hành trình “Cấp database”:

1. Chọn **service** từ những service có quyền.
2. Chọn **environment** được phép.
3. Chọn **PostgreSQL version** tương thích.
4. Chọn **database class** đã có mô tả hành vi.
5. Chọn **storage tối thiểu** và **phân loại dữ liệu**.
6. Xem **giá trị áp dụng dự kiến**, quota, chi phí dự kiến nếu có nguồn số liệu và chính sách xóa.
7. Gửi yêu cầu, nhận operation ID và theo dõi tới Ready.

Các trường cloud account, subnet, IAM, backup job và monitoring agent được platform xử lý. Developer vẫn có thể xem thông tin được phép trong **chi tiết hoạt động** để điều tra khi cần.

### 13.2. Chế độ nâng cao cho người có quyền

Nếu có nhu cầu đặc biệt, có thể hiển thị:

- Placement preference trong các region/provider được phê duyệt.
- Workload class chuyên biệt.
- Tính năng tương thích hoặc extension có trong capability catalog.
- Giới hạn capacity bổ sung trong phạm vi cho phép.
- Link tới yêu cầu ngoại lệ và đánh giá tác động.

Chế độ nâng cao **không làm mất policy**. Nó mở lựa chọn hợp pháp cho nhóm có nhu cầu và quyền phù hợp, tránh buộc họ đi vòng qua IDP.

### 13.3. Hiển thị vì sao một giá trị bị khóa

Thay vì chỉ hiện “Không thể sửa”, có thể hiển thị:

> **Backup policy: Staging Standard** — được nền tảng quản lý theo class đã chọn. Nếu cần mức khôi phục cao hơn, chọn class khác hoặc gửi yêu cầu thay đổi.

Lời giải thích này gắn quyết định với **hợp đồng sản phẩm**, không yêu cầu developer hiểu tên Terraform module hoặc chính sách IAM nội bộ. Nếu trường không thể sửa vì thiếu quyền, UI có thể cung cấp đường xin quyền theo quy trình tổ chức.

## 14. Field ownership là trách nhiệm vận hành, không chỉ UI

Người quyết định một field còn phải đảm bảo dữ liệu của field được cập nhật đúng.

| Nhóm field | Nguồn có thẩm quyền | Cách xác minh độ mới |
| --- | --- | --- |
| User request | Manifest/portal/API được xác thực | Spec generation, audit |
| Team owner | Directory + workflow ownership | Resolve ref, team còn hoạt động |
| Policy/default | Policy/catalog sản phẩm nền tảng | Policy version và lịch review |
| Capability | Backend adapter/capability registry | CheckedAt, trạng thái provider |
| Placement | Planner/controller | Plan ID và resource mapping |
| Provider external ID | Provider/controller | Resource inventory được đối soát |
| Deployment revision | CI/CD và runtime | Digest/revision quan sát |
| Health/Ready | Controller/observability | Last observed at + conditions |
| Cost estimate | Cost model/provider pricing feed | Timestamp, vùng và giả định |

Nếu một trường **do platform quản lý** nhưng không ai chịu trách nhiệm kiểm tra drift hoặc cập nhật khi backend thay đổi, việc khóa field ở UI không tạo ra vận hành tốt hơn.

### 14.1. Drift giữa effective và observed

Giả sử effective spec yêu cầu backup của database staging nhưng operator tắt backup trực tiếp trong provider. Controller phải quan sát được lệch trạng thái và áp dụng chính sách:

~~~mermaid
flowchart TD
    DES["Requested + Effective Spec"] --> RECON["Controller đối soát"]
    RECON --> OBS["Đọc Provider/Runtime"]
    OBS --> DECIDE{"Thuộc tính thực đáp ứng hợp đồng?"}
    DECIDE -->|"Có"| READY["Condition đạt / Ready"]
    DECIDE -->|"Không"| RISK{"Có an toàn để tự sửa?"}
    RISK -->|"Có"| FIX["Reconcile theo policy"]
    FIX --> RECON
    RISK -->|"Không"| BLOCK["Degraded / Alert / Approval"]
    BLOCK --> REVIEW["Operator xem và xử lý"]
~~~

Không tự động sửa mọi drift; có những thay đổi tạm thời trong xử lý sự cố cần chờ phê duyệt. Nhưng status phải cho biết **hợp đồng hiện chưa được đáp ứng**. Một resource instance tồn tại không đồng nghĩa mọi policy vẫn được duy trì.

### 14.2. Sự khác biệt giữa claimed và applied

Nếu developer yêu cầu <code>minStorageGiB=20</code> và platform cấp 25 GiB, hai giá trị đều hữu ích. Nếu developer yêu cầu chỉ dữ liệu synthetic nhưng resource thực chứa dữ liệu confidential, catalog cần cơ chế kiểm tra và cập nhật phân loại; không coi nhãn trong manifest là bằng chứng duy nhất về nội dung dữ liệu.

Một lớp metadata đúng cần nêu cả **nguồn khai báo**, **nguồn quan sát**, **độ tin cậy** và **trách nhiệm xử lý mâu thuẫn**.

## 15. Escape hatch: xử lý nhu cầu hiếm một cách có trách nhiệm

Không có bộ thuộc tính tiêu chuẩn nào phục vụ mọi workload. Ví dụ một service phải dùng PostgreSQL extension chưa có trong service class chuẩn, hoặc cần network placement chuyên biệt.

Thay vì cho developer truyền toàn bộ provider configuration vào request:

~~~yaml
# Minh họa yêu cầu ngoại lệ riêng
apiVersion: idp.example/v1
kind: PlatformException
metadata:
  name: booking-db-extension-request
spec:
  serviceRef: service:org-rental/booking
  environmentRef: environment:org-rental/production
  fieldPath: spec.engine.extensions
  requestedValue: postgresql-extension-x
  reason: "Can extension cho logic tim kiem"
  ownerRef: team:org-rental/team-rentals
  expiresAt: "2027-03-31T00:00:00Z"
  fallbackPlanRef: docs:booking-db-migration
~~~

Mẫu này chỉ minh họa cơ chế **yêu cầu năng lực**, không phải giấy phép tự động bật extension. Workflow kiểm tra compatibility, security, hỗ trợ provider, owner, tác động vận hành và thời hạn ngoại lệ.

### 15.1. Trường hợp nên nâng thành sản phẩm chính thức

Nếu nhiều team liên tục yêu cầu cùng một extension hoặc cùng kiểu workload, đó là tín hiệu **platform product chưa đáp ứng nhu cầu phổ biến**. Product owner nên phân tích:

- Số người dùng và mức tác động.
- Rủi ro bảo mật/khả năng vận hành.
- Chi phí duy trì capability mới.
- Khả năng kiểm thử hợp đồng trên các backend.
- Có nên tạo class hoặc feature flag công khai mới không.

Một escape hatch được dùng quá thường xuyên có thể làm golden path mất ý nghĩa. Metrics về ngoại lệ nên được dùng để cải tiến sản phẩm, không chỉ để phạt những nhóm có nhu cầu khác biệt.

## 16. Quản lý chi phí và hạn mức theo quyền chọn thuộc tính

Một trong những lý do chính để không cho developer trực tiếp chọn instance size tùy ý là **chi phí và capacity**. Tuy nhiên, nếu platform chọn mọi thứ mà không hiển thị tác động tài chính, người dùng cũng không thể chịu trách nhiệm với nhu cầu của mình.

Cách tiếp cận hợp lý:

1. Developer chọn **service class** và **mức dung lượng/tải tối thiểu**.
2. Platform tính placement, SKU thực tế và ước tính chi phí dựa trên backend khả dụng.
3. API trả **ước tính có nguồn, thời điểm và điều kiện** trước khi người dùng xác nhận nếu sản phẩm hỗ trợ.
4. Policy kiểm tra quota/budget và có approval khi vượt giới hạn.
5. Controller lưu instance/owner/cost-center để đối chiếu chi phí thực tế.
6. Portal cho thấy khi usage hoặc chi phí vượt ngưỡng của class để developer có thể điều chỉnh yêu cầu.

**Không khẳng định chi phí ước tính là hóa đơn chắc chắn.** Giá thay đổi theo provider, vùng, usage, thuế và hợp đồng. Nếu hệ thống không có dữ liệu giá đáng tin, nên hiển thị **mức tương đối** hoặc thông báo cần đánh giá chi phí, tránh đưa ra một số giả.

### 16.1. Lựa chọn tối thiểu, mong muốn và giới hạn tối đa

Một field đơn như <code>storageGiB</code> có thể không đủ rõ. Với một số sản phẩm, nên mô hình hóa:

~~~yaml
capacity:
  minStorageGiB: 20
  preferredStorageGiB: 30
  maxCostPerMonth:
    amount: 100
    currency: USD
~~~

Đây là **ví dụ ngữ nghĩa**, không phải capability mặc định. Nếu tổ chức hỗ trợ budget constraint, planner cần xác định hành vi khi không thể đáp ứng đồng thời dung lượng tối thiểu và giới hạn chi phí: trả lỗi, yêu cầu tăng ngân sách hoặc đề xuất class khác. Không âm thầm hạ dung lượng thấp hơn minimum.

## 17. Ví dụ end-to-end: từ template tới tài nguyên đang chạy

Một developer chọn template HTTP service, tạo <code>booking-api</code>, yêu cầu database rồi triển khai lên staging.

~~~mermaid
sequenceDiagram
    actor DEV as Developer
    participant UI as Portal / Template
    participant API as Self-service API
    participant POL as Policy + Capability
    participant CAT as Catalog / Desired
    participant CTRL as Controller
    participant PROV as Provider / Runtime
    DEV->>UI: Chọn service, environment, class
    UI->>API: Lấy allowed fields/defaults
    API->>POL: Kiểm tra ngữ cảnh và quyền
    POL-->>UI: Các lựa chọn được phép
    DEV->>UI: Gửi DatabaseClaim
    UI->>API: Request + idempotency key
    API->>POL: Validate lại toàn bộ field
    POL-->>API: Cho phép
    API->>CAT: Ghi requested/effective + operationId
    API-->>DEV: Accepted + operationId
    CTRL->>CAT: Lấy desired state
    CTRL->>PROV: Provision theo placement/policy
    PROV-->>CTRL: Resource instance + observed
    CTRL->>CAT: Ghi binding, conditions, status
    DEV->>API: Tra cứu operation/resource
    API-->>DEV: Effective values + Ready/Failed
~~~

Những gì developer **được chọn** trong hành trình: service thuộc quyền, môi trường, class, engine version, dung lượng tối thiểu và consumer. Những gì platform **quản lý**: ID, provider account, network, IAM, instance size, backup policy của class, secret/binding, observed status. Với mỗi bước có quyền cao hơn, phải có hành động và workflow riêng được công bố.

### 17.1. Hợp đồng phản hồi minh bạch

Một phản hồi trước khi cấp phát có thể trình bày:

~~~json
{
  "operationId": "op-booking-db-01",
  "phase": "Accepted",
  "requested": {
    "engineVersion": "16",
    "class": "standard",
    "minStorageGiB": 20
  },
  "effective": {
    "engineVersion": "16",
    "class": "standard",
    "backupPolicy": "staging-standard",
    "networkProfile": "private-staging"
  },
  "managedFields": [
    "providerAccount",
    "subnet",
    "iamRole",
    "resourceInstanceId",
    "status"
  ],
  "links": {
    "operation": "/api/v1/operations/op-booking-db-01"
  }
}
~~~

**Accepted không phải Ready.** Thông tin effective tại thời điểm nhận có thể còn là **kế hoạch dự kiến**; khi placement/quota thay đổi, platform phải xác minh lại. Nếu thuộc tính có khả năng điều chỉnh lúc cấp phát, contract cần phân biệt **planned effective** với **applied/observed** và ghi provenance phù hợp.

## 18. Anti-pattern và hệ quả

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Cho mọi trường cloud API xuất hiện trong form | Developer phải biết internals, khó đổi provider | Tạo intent contract và class |
| Ẩn cả trường tương thích ứng dụng | Cấp engine/protocol không phù hợp | Cho chọn version/semantics trong capability |
| Khóa field chỉ trên frontend | API trực tiếp vẫn có thể sửa field nhạy cảm | Enforce ở server và controller |
| Dùng một flag <code>editable</code> toàn cục | Quyền sai theo môi trường, role hoặc phase | Quyết định theo context |
| Ghi đè requested spec bằng default/provider value | Mất ý định gốc, khó audit | Tách requested/effective/observed |
| Coi <code>readOnly</code> annotation là authorization | Mass assignment và sửa status trái phép | Request DTO + policy write check |
| Cho override backup/encryption bắt buộc | Vi phạm policy và làm mất dữ liệu | Không cho override trái guardrail |
| Cho user chỉnh trực tiếp owner team bất kỳ | Mất trách nhiệm, quyền và audit | Ownership transfer workflow |
| Đổi database engine bằng PATCH thường | Gián đoạn hoặc migration lỗi | Upgrade/change workflow |
| Không công bố default | Developer bất ngờ về retention/TTL/chi phí | Effective spec và provenance |
| Dùng provider ID làm service ID | Chuyển hạ tầng làm đứt liên kết | ID logic ổn định |
| Mọi nhu cầu đặc thù đều bị từ chối | Shadow infrastructure và trải nghiệm kém | Escape hatch có kiểm soát |
| Mọi yêu cầu đặc biệt đều được raw override | Golden path mất khả năng bảo vệ | Feature/class và ngoại lệ theo scope |
| Chỉ quan tâm % form hoàn thành | Che lỗi khi runtime không đáp ứng | Đo time to usable, drift và support |
| Không kiểm tra policy lại khi thực thi | Điều kiện đã thay đổi nhưng vẫn cấp sai | Revalidate ở các bước có rủi ro |

## 19. Thực hành: quyết định ownership cho từng field

**Bối cảnh:** đội platform đang mở chức năng “Tạo dịch vụ HTTP và database staging” cho ba nhóm phát triển. Họ đã chuẩn hóa service catalog, template, quyền truy cập theo team và các service class cơ bản. Một nhóm muốn chọn số replica; một nhóm muốn dùng PostgreSQL extension; nhóm thứ ba muốn đặt database ở cloud region cụ thể.

### 19.1. Bài tập A — Phân loại trường

Hãy phân loại các trường sau thành sáu lớp ở phần 3, giải thích lý do và chỉ ra ngữ cảnh có thể làm thay đổi quyền:

| Field | Nhóm tự phân loại | Câu hỏi cần trả lời |
| --- | --- | --- |
| <code>service.displayName</code> | ... | Có ảnh hưởng vận hành hay quyền không? |
| <code>service.ownerRef</code> | ... | Owner mới có chấp thuận chưa? |
| <code>database.majorVersion</code> | ... | Ứng dụng có yêu cầu tương thích không? |
| <code>database.instanceClass</code> | ... | Có thể ánh xạ từ class và quota không? |
| <code>database.backupPolicy</code> | ... | Class/environment nào bắt buộc? |
| <code>database.providerResourceId</code> | ... | Ai xác nhận từ provider? |
| <code>database.dataClassification</code> | ... | Ai hiểu dữ liệu, ai phê duyệt mức bảo vệ? |
| <code>deployment.artifactDigest</code> | ... | Artifact đã được build và xác minh chưa? |
| <code>deployment.actualReplicas</code> | ... | Autoscaler hay caller điều khiển? |
| <code>deployment.namespace</code> | ... | Có cần developer biết topology cụ thể? |
| <code>environment.allowedRegions</code> | ... | Đây là policy hay sở thích user? |
| <code>status.Ready</code> | ... | Nguồn xác minh là gì? |

### 19.2. Bài tập B — Thiết kế manifest và policy

Yêu cầu của developer:

> “Service booking chạy ở staging, PostgreSQL 16, ít nhất 20 GiB, class standard. Dữ liệu internal. Tôi muốn hai replica API và được phép dùng database.”

Hãy thiết kế:

1. Manifest <code>DatabaseClaim</code> chỉ chứa các trường developer được phép gửi.
2. Một manifest deployment intent có <code>artifactDigest</code>, environment và replica policy hợp lệ.
3. Bản phản hồi effective spec trong đó platform chọn network/backup profile mà developer không phải nhập.
4. Hai policy: chặn request gửi <code>providerAccount</code> trực tiếp và chặn binding staging sang production.
5. Một error envelope có field path, code và next action khi PostgreSQL version không được backend staging hỗ trợ.
6. Phương án xử lý nếu developer muốn extension hoặc region ngoài danh sách phê duyệt.
7. Quy trình đổi major version trên database đang có dữ liệu production.
8. Ba metric để biết form mới giảm tải cho developer hay không.

### 19.3. Đáp án định hướng

**Tên hiển thị:** developer chọn; kiểm tra format. **Owner:** lấy từ ngữ cảnh hoặc chọn trong những team phù hợp; đổi owner qua workflow. **PostgreSQL version:** user-constrained; API/adapter xác minh capability. **Instance class, namespace, provider ID:** platform-controlled hoặc observed. **Backup:** platform áp dụng theo class/environment; chỉ cho nâng mức khi sản phẩm hỗ trợ. **Data classification:** owner khai báo nhưng policy/data governance có quyền kiểm chứng. **Artifact digest:** caller chọn từ bản build hợp lệ, delivery/runtime xác nhận deployed digest. **Actual replicas và Ready:** observed-only.

Khi staging chưa hỗ trợ version mong muốn, API trả <code>UNSUPPORTED_CAPABILITY</code>, trường <code>spec.engine.majorVersion</code>, danh sách lựa chọn hợp lệ nếu caller được xem, và đường yêu cầu ngoại lệ. Không âm thầm chuyển version. Nếu region bị ràng buộc data residency, không chấp thuận chuyển provider chỉ để tối ưu chi phí.

Một bộ metric khởi đầu hợp lý: **time to usable resource**, **tỷ lệ request được hoàn thành không cần can thiệp thủ công**, và **tỷ lệ field/policy error có thể tự sửa**. Sau đó đối chiếu với số lượng ngoại lệ, ticket hỗ trợ và phản hồi của developer để cải tiến catalog.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Một thuộc tính được chọn trong portal có mặc nhiên được API chấp nhận không?  
**Gợi ý:** Không. API cần xác thực identity, quyền, policy, quota và khả năng backend; portal chỉ giúp hiển thị lựa chọn.

**Câu 2.** PostgreSQL major version là field kỹ thuật. Có nên luôn do platform tự chọn?  
**Gợi ý:** Không. Version có thể ảnh hưởng tính tương thích của ứng dụng, nên developer thường cần lựa chọn trong capability được phép.

**Câu 3.** <code>status.phase=Ready</code> có nên xuất hiện trong create request?  
**Gợi ý:** Không. Đây là observed state do controller cập nhật sau khi kiểm chứng.

**Câu 4.** Khi user bỏ trống backup policy, platform áp dụng default. Có cần cho user thấy giá trị áp dụng không?  
**Gợi ý:** Có, nhất là nếu ảnh hưởng khả năng phục hồi, dữ liệu hoặc chi phí.

**Câu 5.** Developer muốn hạ classification từ confidential xuống internal để dùng class rẻ hơn. Có được chấp nhận chỉ bằng thay field không?  
**Gợi ý:** Không. Cần kiểm soát ngữ nghĩa dữ liệu, quyền và quy trình phê duyệt phù hợp.

**Câu 6.** Service staging chuyển sang cluster khác. Có cần thay service ID hoặc environment ID không?  
**Gợi ý:** Không nếu bản chất logic không đổi; mapping/runtime do platform quản lý.

**Câu 7.** <code>minStorageGiB=20</code> và backend cấp 25 GiB có tự động là lỗi không?  
**Gợi ý:** Không nếu contract định nghĩa mức tối thiểu, chi phí/quota cho phép và effective value được công bố.

**Câu 8.** Vì sao một <code>readOnly: true</code> trong schema chưa đủ để bảo vệ status?  
**Gợi ý:** Annotation không thay thế server-side authorization và tách input/output schema.

**Câu 9.** Một trường được cho sửa lúc create nhưng không cho sửa qua PATCH thông thường. Thiết kế này có hợp lý không?  
**Gợi ý:** Có. Engine version, region và owner có thể cần workflow thay đổi/di chuyển riêng.

**Câu 10.** Mỗi lần có nhu cầu ngoài class chuẩn nên mở raw cloud config cho toàn bộ developer?  
**Gợi ý:** Không. Dùng capability/class hoặc escape hatch có quyền, phạm vi, audit và kế hoạch quản trị.

## 21. Ghi nhớ

Khi thiết kế **Mô hình tài nguyên** của một IDP, câu hỏi quan trọng không chỉ là “đối tượng có những trường gì?”, mà là **ai có quyền quyết định giá trị của từng trường ở từng thời điểm**, **giá trị đó được kiểm tra bằng gì**, và **ai chịu trách nhiệm duy trì khi hạ tầng thay đổi**.

Developer nên được tự chọn những thuộc tính mang ý nghĩa đối với ứng dụng: năng lực, version tương thích, môi trường, mức phục vụ, dung lượng và các ràng buộc nghiệp vụ trong quyền cho phép. Platform quản lý những quyết định chung về placement, network, identity, security baseline, provisioning và trạng thái thực tế. Những trường nằm giữa hai phía cần **giới hạn, mặc định minh bạch, approval và workflow thay đổi**.

Thiết kế ranh giới thuộc tính rõ ràng giúp **service catalog** có dữ liệu đúng, **template** tạo cấu hình phù hợp, **self-service API** thực thi chính sách nhất quán và **golden path** giảm số quyết định hạ tầng mà developer phải học. Việc tách requested, effective và observed state còn giúp vận hành, audit, kiểm soát chi phí và đo trải nghiệm nhà phát triển một cách đáng tin cậy.
