# Phát hiện tài nguyên tạo bên ngoài hoặc sai lệch so với khai báo

Trong một Internal Developer Platform (IDP), lập trình viên có thể yêu cầu tạo database, namespace, queue, bucket hoặc môi trường triển khai qua giao diện self-service. Platform ghi nhận yêu cầu, kiểm tra policy, gọi hệ thống cấp phát và lưu định danh tài nguyên vào service catalog hoặc kho trạng thái. Tuy nhiên, hạ tầng còn có thể thay đổi qua nhiều con đường khác: kỹ sư thao tác trực tiếp trên cloud console, pipeline riêng tạo resource, controller tự điều chỉnh cấu hình, nhà cung cấp cập nhật thuộc tính mặc định hoặc một công cụ khác xóa tài nguyên đã khai báo.

Khi trạng thái thực tế khác với trạng thái được quản lý, tổ chức cần phát hiện và xử lý sai lệch (configuration drift). Khi một tài nguyên xuất hiện nhưng không có bản ghi quản lý tương ứng, đó có thể là tài nguyên được tạo ngoài luồng (unmanaged hoặc externally created resource). Hai tình huống liên quan nhưng khác nhau: drift là khác biệt trên một đối tượng đã biết; tài nguyên ngoài luồng là đối tượng chưa được gắn với nguồn khai báo hoặc owner có thẩm quyền.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, phát hiện drift giúp platform team hiểu hạ tầng đang tồn tại, giữ an toàn cho workload và đưa tài nguyên về một mô hình quản lý có trách nhiệm. Việc xử lý cần bắt đầu từ bằng chứng và ownership. Không phải mọi khác biệt đều là lỗi cần tự động ghi đè; một thay đổi có thể là ngoại lệ được phê duyệt, thay đổi do controller thực hiện hoặc một điều chỉnh khẩn cấp cần được đưa ngược vào khai báo.

## 1. Desired state, observed state và drift

Desired state là trạng thái mà hệ thống quản lý mong muốn tài nguyên đạt tới. Nó thường được mô tả bằng source of truth như mã IaC, manifest Kubernetes, cấu hình platform hoặc resource specification đã được phê duyệt.

Observed state là trạng thái mà hệ thống discovery hoặc provider API quan sát được tại một thời điểm. Nó phản ánh cấu hình và sự tồn tại thực tế, có thể bao gồm thay đổi do người dùng, controller, provider hoặc automation tạo ra.

Drift xuất hiện khi những thuộc tính được so sánh giữa desired state và observed state không khớp theo quy tắc đã định nghĩa.

Ví dụ, khai báo IaC yêu cầu database có backup retention 14 ngày, private network và encryption bật. Một người vận hành thay retention thành 3 ngày trên cloud console. Resource vẫn tồn tại và có thể vẫn phục vụ ứng dụng, nhưng observed state không còn khớp với khai báo.

### 1.1. Drift không đồng nghĩa với tài nguyên không được quản lý

| Tình huống | Mô tả | Câu hỏi cần trả lời |
|---|---|---|
| Managed resource bị drift | Resource đã có owner và khai báo, nhưng thuộc tính thực tế khác desired state | Thay đổi nào đã xảy ra và có được chấp thuận không? |
| Externally created resource | Resource tồn tại nhưng chưa có mapping đến project, IaC state hoặc catalog entry | Ai tạo, ai sở hữu và có được phép tồn tại không? |
| Orphaned resource | Resource còn tồn tại nhưng owner hoặc workload liên quan đã bị xóa/ngừng hoạt động | Có thể thu hồi an toàn không? |
| Missing resource | Resource được khai báo nhưng không còn được tìm thấy trong provider | Bị xóa có chủ ý, bị xóa nhầm hay discovery chưa cập nhật? |
| Controller-managed change | Controller thay đổi thuộc tính để hội tụ theo một desired state khác | Nguồn nào là authority thực sự? |
| Provider-managed change | Provider thay đổi metadata hoặc default mà không làm sai hợp đồng mong muốn | Có cần cập nhật baseline hoặc adapter không? |

Không nên gộp tất cả vào một nhãn drift. Phân loại đúng giúp tránh cảnh báo sai và chọn cách xử lý phù hợp.

### 1.2. Desired state cũng cần được xác định rõ

Một resource có thể được điều khiển bởi nhiều lớp: module IaC, policy engine, Kubernetes controller, cloud provider và người vận hành. Nếu hai hệ thống cùng được coi là authority cho một trường, chúng có thể liên tục ghi đè nhau.

Ví dụ, Terraform quản lý cấu hình database, trong khi một operator điều chỉnh số replica của một workload. Nếu Terraform khai báo replica cố định nhưng operator có quyền thay đổi, plan có thể báo drift liên tục. Cần quyết định trường nào do Terraform quản lý, trường nào do controller quản lý và cách hai hệ thống phối hợp.

## 2. Vì sao tài nguyên ngoài luồng xuất hiện?

Tài nguyên ngoài luồng có thể xuất hiện vì nhiều lý do. Không phải tất cả đều xuất phát từ hành vi sai trái hoặc thiếu quy trình.

Các nguyên nhân phổ biến:

- Kỹ sư tạo nhanh resource từ cloud console để xử lý incident.
- Một pipeline hoặc script cũ cấp phát resource nhưng không đăng ký vào catalog.
- Nhóm ứng dụng dùng tài khoản hoặc subscription chưa được tích hợp vào IDP.
- Template hoặc module tạo resource nhưng bước ghi nhận output bị lỗi.
- Controller hoặc operator tạo resource phụ trợ.
- Nhà cung cấp tự tạo resource liên quan đến dịch vụ managed.
- Một migration chuyển resource giữa account, project, region hoặc workspace.
- Tài nguyên được tạo thủ công cho thử nghiệm rồi bị bỏ quên.
- Import hoặc state mapping bị mất sau khi thay đổi repository.
- Một người dùng tạo resource bằng quyền được cấp rộng hơn phạm vi trách nhiệm.

Tài nguyên ngoài luồng có thể gây ra chi phí, lỗ hổng bảo mật, vi phạm residency, thiếu backup hoặc không có owner trực tiếp. Nhưng xóa ngay khi phát hiện có thể làm gián đoạn ứng dụng hoặc phá hủy dữ liệu. Discovery cần đi cùng quy trình phân loại và ownership.

## 3. Mô hình quản lý và nguồn dữ liệu

Để so sánh desired state với observed state, IDP cần biết dữ liệu đến từ đâu và liên kết các đối tượng qua định danh ổn định.

Các nguồn thường gặp:

| Nguồn | Dữ liệu cung cấp | Vai trò |
|---|---|---|
| Git repository và IaC | Module, resource declaration, variable, version và owner metadata | Desired state cho resource được quản lý bằng IaC |
| Kubernetes API | Object, labels, annotations, owner references và trạng thái controller | Observed state của cluster |
| Cloud asset inventory | Resource ID, loại, account/project, region và thuộc tính | Discovery diện rộng |
| Provider API | Cấu hình chi tiết, tags, lifecycle và operation state | Xác minh thuộc tính cụ thể |
| Terraform state hoặc state backend | Mapping giữa resource address và provider resource ID | Liên kết resource IaC với resource thực |
| Service catalog | Service, owner, system, environment và resource relationship | Ngữ cảnh developer và ownership |
| CMDB/ITSM | Configuration item, lifecycle và change record | Quản trị CI, change và audit |
| Audit log/event stream | Ai thực hiện thay đổi, lúc nào, qua API nào | Bằng chứng về nguồn thay đổi |

Không nguồn nào tự trả lời tất cả câu hỏi. IaC mô tả trạng thái mong muốn; cloud inventory cho biết resource đang tồn tại; provider API trả về cấu hình chi tiết; audit log có thể cho biết actor và thao tác; catalog giúp xác định service và owner.

### 3.1. Stable identity và resource mapping

Tên hiển thị không đủ để ghép resource. Một tên database có thể trùng giữa hai account; resource có thể đổi tên hoặc chuyển region. Nên dùng định danh provider ổn định kết hợp với scope.

Một resource identity thường gồm:

- Provider hoặc platform.
- Account, subscription, project hoặc tenant.
- Resource type.
- Region, zone hoặc cluster khi có ý nghĩa.
- Provider resource ID hoặc ARN tương đương.
- IaC address và workspace/state reference nếu được quản lý bằng IaC.
- Service/catalog entity ID khi đã xác định owner.

Ví dụ, một database trong cloud có provider ID ổn định, còn IaC address có thể là module.orders.database.primary. Mapping giữa hai định danh giúp hệ thống biết hai bản ghi mô tả cùng một resource.

Không ghép tự động chỉ dựa vào tên hoặc tag đơn lẻ. Nếu có nhiều candidate hoặc dữ liệu không đủ, ghi nhận trạng thái unresolved để owner xác minh.

## 4. Discovery: tìm tài nguyên đang tồn tại

Discovery là quá trình thu thập inventory từ các hệ thống nguồn. Nó có thể chạy theo lịch, nhận event hoặc kết hợp cả hai.

### 4.1. Scheduled discovery

Một scanner định kỳ truy vấn cloud inventory, Kubernetes API hoặc provider API để lấy snapshot. Cách này dễ triển khai và có thể phát hiện cả những thay đổi không phát event.

Ưu điểm:
- Bao phủ resource tồn tại kể cả khi event bị mất.
- Có thể chạy lại để xác minh.
- Dễ đo độ đầy đủ của inventory.

Hạn chế:
- Có độ trễ giữa hai lần quét.
- Tạo tải lên API provider nếu phạm vi lớn.
- Snapshot lớn có thể tốn chi phí lưu trữ và xử lý.

### 4.2. Event-driven discovery

Hệ thống nhận audit event, cloud event hoặc Kubernetes watch event để cập nhật inventory gần thời gian thực.

Ưu điểm:
- Phát hiện thay đổi nhanh.
- Có thể xác định actor, request hoặc operation từ event.
- Giảm nhu cầu quét toàn bộ thường xuyên.

Hạn chế:
- Event có thể đến trễ, trùng hoặc sai thứ tự.
- Một số provider không phát event cho mọi loại thuộc tính.
- Mất kết nối consumer có thể tạo khoảng trống.

### 4.3. Kết hợp event và periodic reconciliation

Một mô hình đáng tin cậy là dùng event để cập nhật nhanh và periodic scan để kiểm tra lại toàn bộ hoặc một phần inventory. Event stream cung cấp tín hiệu thay đổi; snapshot giúp phát hiện event bị mất hoặc mapping đã lỗi thời.

~~~mermaid
flowchart LR
    CLOUD[Cloud APIs and inventory] --> SCAN[Scheduled discovery]
    AUDIT[Audit and change events] --> EVENT[Event consumer]
    K8S[Kubernetes API watches] --> EVENT
    SCAN --> NORMALIZE[Normalize resource identity]
    EVENT --> NORMALIZE
    NORMALIZE --> INVENTORY[(Observed inventory)]
    DESIRED[IaC and declared configuration] --> COMPARE[Drift comparison]
    INVENTORY --> COMPARE
    CATALOG[Service catalog and ownership] --> ENRICH[Ownership enrichment]
    COMPARE --> ENRICH
    ENRICH --> FINDINGS[Drift findings]
    FINDINGS --> POLICY[Policy and remediation workflow]
~~~

Event-driven không loại bỏ nhu cầu reconciliation định kỳ. Scheduled scan không thay thế được audit event nếu cần biết ai đã thay đổi cấu hình. Hai cơ chế bổ sung cho nhau.

## 5. Chuẩn hóa observed state trước khi so sánh

Provider API có thể trả về cùng một cấu hình theo các định dạng khác nhau. Một giá trị mặc định có thể không xuất hiện trong response, thứ tự phần tử trong danh sách có thể không mang ý nghĩa, và timestamp hoặc computed field có thể thay đổi dù cấu hình nghiệp vụ không đổi.

Trước khi so sánh, cần chuẩn hóa:

- Resource identity và scope.
- Tên field và kiểu dữ liệu.
- Default value và omitted field.
- Đơn vị đo, timezone và format.
- Danh sách có thứ tự và danh sách không có thứ tự.
- Trường do provider tự quản lý.
- Trường nhạy cảm không thể đọc lại.
- Thuộc tính computed hoặc volatile.
- Quan hệ giữa parent và child resource.

Ví dụ, provider có thể trả retention là số nguyên ngày, còn IaC module dùng duration string. Hai giá trị tương đương phải được chuyển về một dạng chuẩn trước khi so sánh.

### 5.1. Không so sánh mọi field như nhau

Một số field có ý nghĩa bảo mật cao như public access, encryption, network exposure và backup retention. Một số field thay đổi tự nhiên như last modified timestamp hoặc provider-generated status. Một số field chỉ được controller quản lý.

Cần có schema mô tả:
- Field có được quản lý hay không.
- Desired source nào có authority.
- Cách chuẩn hóa và so sánh.
- Mức độ quan trọng nếu khác biệt.
- Có được tự động sửa hay cần approval.
- Field có thể đọc lại từ provider hay không.

Không nên tạo drift finding cho mọi khác biệt trong raw JSON. Điều đó tạo nhiễu và làm người vận hành bỏ qua cảnh báo quan trọng.

## 6. Phân loại drift theo nguyên nhân và mức độ ảnh hưởng

Một finding nên mô tả loại sai lệch, bằng chứng và tác động. Có thể phân loại theo nhiều chiều.

### 6.1. Theo loại thay đổi

| Loại | Ví dụ | Rủi ro thường gặp |
|---|---|---|
| Configuration drift | Backup retention bị giảm | Khả năng khôi phục suy giảm |
| Security drift | Storage chuyển sang public | Rò rỉ dữ liệu |
| Network drift | Security group mở thêm port | Tăng bề mặt tấn công |
| Capacity drift | Instance size bị đổi | Hiệu năng hoặc chi phí thay đổi |
| Version drift | Base image hoặc runtime khác baseline | Lỗi tương thích hoặc lỗ hổng |
| Relationship drift | Resource chuyển sang account hoặc network khác | Mất khả năng truy vết và phân tích tác động |
| Existence drift | Resource bị xóa hoặc xuất hiện ngoài khai báo | Service gián đoạn hoặc inventory thiếu |
| Tag/ownership drift | Owner tag bị xóa hoặc sai | Không biết ai chịu trách nhiệm |

### 6.2. Theo mức độ nghiêm trọng

Mức độ cần dựa trên tác động thực tế, không chỉ số lượng field khác nhau.

- Critical: public exposure ngoài ý muốn, mất encryption bắt buộc, xóa resource trọng yếu hoặc thay đổi gây rủi ro dữ liệu nghiêm trọng.
- High: thay đổi security/network, backup hoặc availability vượt baseline.
- Medium: sai lệch cấu hình có ảnh hưởng vận hành nhưng có biện pháp kiểm soát.
- Low: metadata, tag hoặc khác biệt không ảnh hưởng trực tiếp đến runtime.

Một finding nên có severity, confidence, detected_at, last_seen_at, affected_service, resource_id, desired_value, observed_value, source và recommended_action.

### 6.3. Phân biệt drift thực với noise

Các khác biệt có thể là false positive khi:
- Provider tự bổ sung default field.
- Field là computed value.
- Một danh sách được sắp xếp lại nhưng semantics không đổi.
- Controller liên tục cập nhật field do nó sở hữu.
- Discovery snapshot chưa đồng bộ.
- Hai hệ thống biểu diễn cùng giá trị theo đơn vị khác nhau.
- Giá trị bị che bởi API nên không thể so sánh chính xác.

Hệ thống cần confidence hoặc finding type như confirmed, suspected, suppressed và unknown. Suppression cần có lý do, owner và thời hạn; không nên tắt cảnh báo vĩnh viễn mà không có review.

## 7. Xác định owner trước khi hành động

Tài nguyên được tạo ngoài luồng thường thiếu metadata. Việc xác định owner cần kết hợp nhiều bằng chứng:

- Tags như service, team, environment, cost center và managed-by.
- Audit event chỉ ra principal hoặc pipeline đã tạo resource.
- IaC state hoặc deployment record có resource ID tương ứng.
- Network relationship, DNS name hoặc workload connection.
- Cloud account/project ownership.
- CMDB CI relationship.
- Catalog service và dependency.
- Ticket hoặc change record có liên quan.

Một tag đơn lẻ không phải bằng chứng tuyệt đối. Ví dụ, tag team có thể cũ sau khi tái cơ cấu; creator có thể là service account dùng chung; resource có thể được tạo bởi managed service thay mặt một workload.

Nên lưu cả owner đã xác minh và confidence của kết quả. Nếu không đủ bằng chứng, gán trạng thái ownership unresolved và yêu cầu triage.

### 7.1. Resource owner và creator là hai vai trò khác nhau

Creator là principal thực hiện thao tác tạo. Owner là nhóm chịu trách nhiệm về mục đích, vận hành, chi phí và vòng đời của resource. Một pipeline platform có thể tạo resource cho team Commerce; creator là workload identity của platform, owner vẫn là Commerce.

Không gán owner chỉ dựa vào creator. Hãy đối chiếu request metadata, service catalog, IaC mapping và quy trình cấp phát.

## 8. Drift detection trong IaC và Kubernetes

### 8.1. IaC state và provider refresh

Với công cụ IaC như Terraform, state map resource address trong cấu hình với resource thực tế. Khi refresh hoặc chạy plan, công cụ đọc trạng thái provider và so sánh với configuration để xác định thay đổi.

Một plan có thể phát hiện:
- Resource được chỉnh sửa ngoài Terraform.
- Resource bị xóa trực tiếp.
- Configuration thay đổi khiến plan muốn update hoặc replace resource.

Terraform plan chỉ đánh giá những resource được mô tả hoặc liên kết trong cấu hình và state của workspace; nó không tự inventory toàn bộ cloud để tìm mọi resource chưa import. Cần discovery từ cloud inventory/provider API để phát hiện các resource chưa có mapping, sau đó mới quyết định import.

Chế độ refresh-only có thể giúp xem và ghi nhận trạng thái remote mới vào state mà không thay đổi configuration. Tuy nhiên, state được refresh không làm cho cấu hình khai báo tự cập nhật. Một normal plan tiếp theo vẫn có thể đề xuất đưa resource về desired configuration. Không apply refresh-only hoặc chỉnh state chỉ để làm biến mất finding; trước hết cần xác định thay đổi bên ngoài là quyết định cần giữ và đưa vào code, hay là drift cần revert.

Ví dụ minh họa:

~~~hcl
resource "example_database" "orders" {
  name                   = "orders-prod"
  backup_retention_days  = 14
  public_access_enabled  = false
  encryption_enabled     = true
}
~~~

Nếu observed state cho thấy backup retention còn 3 ngày, drift finding cần ghi cả desired value 14 và observed value 3, cùng provider resource ID và thời điểm quan sát. Người vận hành quyết định cập nhật khai báo, khôi phục cấu hình hoặc ghi nhận ngoại lệ có thời hạn.

### 8.2. Kubernetes desired state và controller

Trong Kubernetes, manifest hoặc custom resource thường mô tả desired state. Controller liên tục so sánh trạng thái hiện tại với mong muốn rồi thực hiện reconciliation.

Tuy nhiên, không phải mọi thay đổi trong live object đều là drift:
- status do controller cập nhật là observed status.
- metadata do admission webhook hoặc controller bổ sung có thể là field được hệ thống sở hữu.
- replica count có thể do Horizontal Pod Autoscaler quản lý.
- field do nhiều controller cùng ghi có thể gây conflict.

Nếu GitOps controller quản lý replicas nhưng HPA cũng điều chỉnh replicas, cần cấu hình quyền sở hữu field phù hợp. Nếu không, hai controller có thể liên tục kéo trạng thái theo hai hướng.

## 9. Phát hiện resource không có trong desired inventory

Để phát hiện tài nguyên ngoài luồng, cần so sánh observed inventory với tập resource đã được quản lý hoặc cho phép tồn tại.

Một resource được xem là unmanaged candidate khi:
- Discovery tìm thấy resource trong scope được quản lý.
- Không có mapping đến IaC state, platform request, catalog entity hoặc nguồn khai báo được công nhận.
- Resource không thuộc nhóm provider-managed hoặc system-managed đã biết.
- Không có exception hoặc ownership record hợp lệ.

Không nên lập tức kết luận đây là resource trái phép. Nó có thể là resource mới được tạo trong một migration hoặc chưa kịp đồng bộ.

### 9.1. Resource classification

Có thể chia thành:

1. **Managed:** có nguồn khai báo và owner rõ.
2. **Managed with drift:** có mapping nhưng thuộc tính sai lệch.
3. **Unmanaged candidate:** có observed resource nhưng chưa có mapping.
4. **Approved external:** resource được tạo bởi hệ thống khác nhưng đã đăng ký owner và phạm vi.
5. **Provider/system managed:** resource do provider hoặc controller tạo và nằm trong danh sách loại trừ có kiểm soát.
6. **Orphaned:** resource còn tồn tại nhưng không còn owner hoặc workload hợp lệ.
7. **Unknown:** chưa đủ dữ liệu để phân loại.

Loại trừ provider-managed resource cần dựa trên rule cụ thể như resource type, tag, relationship hoặc account boundary. Không dùng một allowlist quá rộng khiến resource lạ bị bỏ qua.

### 9.2. Kiểm tra trước khi đánh dấu unmanaged

Trước khi mở finding, hãy kiểm tra:
- Discovery scope có đúng account/project/region không?
- Resource có phải child resource hoặc managed resource phụ trợ?
- Mapping index đã cập nhật đủ chưa?
- IaC state backend có đang unavailable không?
- Event ingestion có lag hoặc lỗi không?
- Resource có được tạo trong change window không?
- Có migration hoặc import đang diễn ra không?

Những bước này giúp giảm cảnh báo sai do pipeline đồng bộ chậm.

## 10. Quy trình xử lý tài nguyên tạo bên ngoài

Khi phát hiện một unmanaged candidate, quy trình cần thu thập bằng chứng, xác định owner, đánh giá rủi ro rồi mới chọn hành động.

Một luồng triage tham khảo:

~~~mermaid
flowchart TD
    FOUND[Resource discovered] --> MATCH{Known mapping exists?}
    MATCH -->|Yes| COMPARE[Compare desired and observed]
    MATCH -->|No| CLASSIFY[Classify resource type and scope]
    CLASSIFY --> EXCLUDE{Provider or controller managed?}
    EXCLUDE -->|Yes| REGISTER[Record managed relationship]
    EXCLUDE -->|No| OWNER[Resolve creator and owner]
    OWNER --> KNOWN{Owner confirmed?}
    KNOWN -->|No| REVIEW[Ownership investigation]
    KNOWN -->|Yes| RISK[Assess security, cost and impact]
    COMPARE --> DRIFT{Drift confirmed?}
    DRIFT -->|No| CLOSE[Close as expected or noise]
    DRIFT -->|Yes| RISK
    RISK --> ACTION[Choose adopt, revert, quarantine or retire]
    ACTION --> VERIFY[Verify and record outcome]
~~~

### 10.1. Xác định creator và owner

Đối chiếu audit log, principal, source IP nếu được phép, request ID, pipeline run và change ticket. Sau đó liên hệ resource với service hoặc nhóm có thể chịu trách nhiệm. Nếu owner chưa rõ, mở finding cần triage và gắn deadline.

### 10.2. Đánh giá tác động trước khi thay đổi

Thu thập:
- Có workload hoặc traffic đang dùng resource không?
- Resource có dữ liệu quan trọng không?
- Có dependency hoặc consumer nào không?
- Có public exposure hoặc policy violation không?
- Có backup, encryption và recovery path không?
- Resource tạo ra chi phí bao nhiêu?
- Xóa hoặc thay đổi có ảnh hưởng đến production không?
- Có approval hoặc change freeze đang hiệu lực không?

Không xóa resource chỉ vì không tìm thấy trong IaC. Resource có thể đang được một hệ thống khác quản lý.

## 11. Chọn hành động: adopt, revert, quarantine hay retire

Không có một remediation phù hợp cho mọi finding. Hành động cần dựa trên owner, mục đích và rủi ro.

| Hành động | Khi phù hợp | Việc cần làm |
|---|---|---|
| Adopt/import | Resource hợp lệ và cần tiếp tục được quản lý | Xác định owner, import vào IaC hoặc đăng ký vào platform inventory, tạo baseline |
| Revert/remediate | Resource được quản lý và thay đổi là ngoài ý muốn | Khôi phục desired configuration qua nguồn có thẩm quyền |
| Quarantine | Resource chưa rõ owner hoặc có rủi ro cần cô lập | Giới hạn access/network theo quy trình an toàn, giữ bằng chứng |
| Register external | Resource được một hệ thống khác quản lý hợp lệ | Ghi owner, authority, relationship và nguồn trạng thái |
| Retire/delete | Resource không còn mục đích và đã xác minh không có dependency | Thực hiện decommission có approval, backup và kiểm tra sau xóa |
| Exception | Sai lệch được chấp thuận trong một khoảng thời gian | Ghi lý do, risk owner, expiry và compensating control |

### 11.1. Adopt hoặc import resource

Adopt phù hợp khi resource ngoài luồng là hợp lệ và tổ chức muốn đưa nó vào quy trình quản lý chuẩn.

Các bước:
1. Xác minh owner, mục đích và environment.
2. Thu thập cấu hình thực tế từ provider.
3. Kiểm tra policy, security, network, backup và encryption.
4. Xác định module hoặc resource definition phù hợp.
5. Import resource vào state hoặc tạo mapping inventory.
6. Viết desired configuration khớp với trạng thái đã xác minh.
7. Chạy plan và review mọi thay đổi dự kiến.
8. Đưa resource vào pipeline và catalog.
9. Ghi provenance, import actor, thời điểm và baseline.

Import chỉ tạo mapping quản lý; nó không tự đảm bảo cấu hình resource an toàn hoặc đã phù hợp với chuẩn. Sau import, plan có thể đề xuất thay đổi lớn. Cần review trước khi apply.

### 11.2. Revert drift

Nếu thay đổi ngoài ý muốn, sửa desired source và triển khai qua pipeline đã được kiểm soát. Không sửa trực tiếp state hoặc console để che khác biệt. Sau remediation, chạy discovery/plan lại để xác minh observed state khớp với desired state.

Với thay đổi security critical, có thể cần xử lý nhanh hơn quy trình thông thường nhưng vẫn cần ghi incident/change record, xác nhận impact và có người chịu trách nhiệm.

### 11.3. Quarantine

Quarantine có thể bao gồm thu hồi quyền truy cập, chặn network, tắt public endpoint hoặc giới hạn credential. Tuy nhiên, thao tác cô lập cũng có thể làm service ngừng hoạt động. Cần policy theo loại resource, environment và mức rủi ro; production resource cần quy trình incident/approval phù hợp.

### 11.4. Delete hoặc retire

Trước khi xóa, xác minh owner, dependency, backup, retention, legal hold, state mapping và change approval. Thực hiện decommission qua workflow có thể phục hồi hoặc có bước xác nhận. Sau xóa, kiểm tra provider inventory và cập nhật catalog/CMDB.

## 12. Tự động remediation đến đâu?

Tự động hóa giúp giảm thời gian tồn tại của drift nhưng có thể gây outage nếu hành động sai. Nên phân chia theo mức rủi ro.

- **Tự động quan sát:** discovery, diff, phân loại, gắn owner candidate và tạo finding.
- **Tự động thông báo:** cảnh báo owner, mở ticket hoặc gửi notification qua kênh đã được phê duyệt.
- **Tự động sửa an toàn:** chỉ áp dụng với field có semantics rõ, impact thấp và policy cho phép; cần idempotency và kiểm chứng.
- **Cần approval:** thay đổi production, network/security boundary, data retention, database configuration hoặc resource có dữ liệu.
- **Cần điều tra thủ công:** owner không rõ, kết quả discovery mâu thuẫn, side effect không xác định hoặc resource không thể đối soát.

Một policy có thể cho phép tự động sửa tag chuẩn hóa hoặc bật encryption khi thao tác không gây mất dữ liệu và đã được kiểm chứng. Việc thay đổi database tier, xóa bucket hoặc đóng network route production cần đánh giá tác động riêng.

### 12.1. Guardrail cho remediation tự động

Mỗi action tự động nên có:
- Scope resource và environment.
- Policy version và điều kiện áp dụng.
- Owner hoặc approval rule.
- Idempotency key và execution ID.
- Pre-check và post-check.
- Timeout, retry và rollback/compensation nếu khả thi.
- Audit record và thông báo.
- Kill switch hoặc cơ chế pause rollout.

Không chạy remediation trên toàn bộ inventory cùng lúc. Dùng canary hoặc batch nhỏ, quan sát kết quả rồi mới mở rộng.

## 13. Drift do thay đổi khẩn cấp

Trong incident, kỹ sư có thể thay đổi cấu hình trực tiếp để khôi phục dịch vụ. Đây là break-glass change và có thể cần thiết khi pipeline hoặc control plane không khả dụng.

Sau khi incident được kiểm soát:
1. Ghi nhận ai thay đổi, lúc nào, vì sao và resource nào bị tác động.
2. Tạo incident/change record.
3. Đánh giá thay đổi còn cần thiết hay chỉ là biện pháp tạm thời.
4. Nếu giữ thay đổi, cập nhật desired source qua pull request và review.
5. Nếu không giữ, khôi phục cấu hình theo kế hoạch an toàn.
6. Chạy discovery và xác nhận drift đã được giải quyết.
7. Xem lại quyền break-glass và thời hạn credential.

Break-glass không nên trở thành đường vận hành thường xuyên. Quyền đặc biệt cần được giới hạn, audit và thu hồi sau khi hết nhu cầu.

## 14. Quản lý exception có thời hạn

Một số sai lệch được chấp thuận vì giới hạn của provider, yêu cầu migration hoặc đặc thù workload. Exception cần được ghi nhận có cấu trúc:

- Resource ID và field được miễn.
- Desired value và observed value.
- Lý do nghiệp vụ/kỹ thuật.
- Owner và risk approver.
- Ngày bắt đầu và ngày hết hạn.
- Compensating control.
- Kế hoạch khắc phục hoặc review lại.
- Policy version và change record liên quan.

Khi exception hết hạn, hệ thống cần tạo finding hoặc yêu cầu owner quyết định gia hạn có review. Không để suppression không thời hạn làm mất khả năng nhìn thấy rủi ro.

## 15. Đưa drift finding vào service catalog và quy trình vận hành

Developer portal có thể là điểm vào để owner xem tài nguyên và sai lệch liên quan service. Mỗi finding nên hiển thị:

- Service và resource identity.
- Resource type, environment, account/project và region.
- Finding category và severity.
- Desired/observed values đã được mask phù hợp.
- Nguồn dữ liệu và thời điểm discovery.
- Creator hoặc principal nếu có bằng chứng.
- Owner, confidence và trạng thái triage.
- Recommended action và policy.
- Exception/change ticket liên quan.
- Link đến IaC, provider console, runbook hoặc incident.

Không đưa toàn bộ raw provider response hoặc secret vào catalog. Chỉ hiển thị thuộc tính cần thiết; thông tin nhạy cảm cần được truy cập qua nguồn có quyền riêng.

### 15.1. Trạng thái finding

Một lifecycle tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Detected | Discovery ghi nhận khác biệt |
| Validating | Đang xác minh mapping và dữ liệu |
| Open | Drift hoặc unmanaged resource được xác nhận |
| Assigned | Đã có owner xử lý |
| Exception | Có miễn trừ được phê duyệt và còn hạn |
| Remediating | Đang thực hiện hành động |
| Resolved | Đã xác minh desired/observed state phù hợp hoặc resource đã được quản lý |
| Suppressed | Được loại khỏi cảnh báo theo rule có lý do và expiry |
| Reopened | Sai lệch xuất hiện lại sau khi đã xử lý |

Resolved cần dựa trên lần discovery hoặc kiểm tra sau remediation. Việc đóng ticket không tự chứng minh resource đã trở về đúng trạng thái.

## 16. Ví dụ: phát hiện database được tạo thủ công

Một nhóm Commerce cần database mới cho service orders-api. Một kỹ sư tạo database từ cloud console trong lúc chờ pipeline cấp phát. Database hoạt động nhưng không có IaC mapping và không xuất hiện trong catalog.

Discovery tìm thấy resource với account, region, resource ID và tags. Audit event cho thấy creator là principal của kỹ sư. Catalog không có resource mapping, còn CMDB chưa có CI. Policy cho biết production database phải có encryption, private networking và backup retention tối thiểu.

Quy trình xử lý:

1. Đánh dấu unmanaged candidate, chưa xóa.
2. Đối chiếu audit event và liên hệ nhóm Commerce.
3. Xác minh resource thực sự phục vụ orders-api và có dữ liệu cần giữ.
4. Kiểm tra encryption, network, backup, access policy và cost.
5. Nếu resource hợp lệ, chọn module database chuẩn và import resource vào state.
6. Viết desired configuration phản ánh baseline đã phê duyệt.
7. Chạy plan; review để bảo đảm không có replacement hoặc destructive change ngoài dự kiến.
8. Merge thay đổi, đưa resource vào pipeline và đăng ký catalog relationship.
9. Chạy discovery lại để xác nhận mapping và policy.
10. Ghi provenance và đóng finding.

Nếu database không đạt yêu cầu security, nhóm cần lập remediation plan. Không nên bật một thay đổi có thể gây downtime mà chưa đánh giá; có thể cần cửa sổ bảo trì, migration hoặc tạo resource thay thế rồi chuyển dữ liệu.

~~~mermaid
sequenceDiagram
    participant User as Engineer
    participant Cloud as Cloud console
    participant Audit as Audit events
    participant Scan as Discovery service
    participant IDP as IDP inventory
    participant Owner as Commerce owner
    participant IaC as IaC pipeline

    User->>Cloud: Create database manually
    Cloud-->>Audit: ResourceCreated event
    Scan->>Cloud: Discover resource
    Cloud-->>Scan: Resource ID and configuration
    Scan->>IDP: Upsert observed inventory
    IDP->>IDP: No declared mapping found
    IDP->>Owner: Open unmanaged resource finding
    Owner->>IDP: Confirm ownership and intent
    Owner->>IaC: Prepare import and desired config
    IaC->>Cloud: Plan and verify
    IaC-->>IDP: Managed resource reference
    IDP->>IDP: Reconcile and close finding
~~~

## 17. Kiểm soát thay đổi đồng thời giữa IaC và người vận hành

Một vấn đề khó là drift detection và remediation có thể chạy cùng lúc với một deployment hoặc thao tác thủ công hợp lệ. Nếu scanner so sánh snapshot giữa lúc apply đang diễn ra, nó có thể báo drift tạm thời. Nếu remediation chạy khi pipeline đang cập nhật, hai actor có thể ghi đè nhau.

Các biện pháp:
- Ghi nhận operation window và change ID.
- Tạm hoãn hoặc giảm severity finding trong thời gian apply đã được phê duyệt.
- Dùng lock hoặc concurrency control của IaC state backend.
- Không chạy hai apply cùng lúc trên cùng state.
- So sánh lại sau khi operation hoàn tất.
- Kiểm tra generation/version hoặc resource etag trước khi update.
- Nếu observed state thay đổi sau pre-check, dừng remediation và yêu cầu plan mới.

Không dùng suppression dài hạn cho mọi resource trong một environment chỉ vì có pipeline đang chạy. Suppression cần giới hạn theo resource, operation và thời gian.

## 18. Bảo mật và audit của discovery/remediation

Discovery thường cần quyền đọc inventory rộng, còn remediation cần quyền ghi có phạm vi lớn hơn. Không nên dùng cùng một credential có toàn quyền cho cả hai vai trò.

Nguyên tắc:
- Dùng read-only identity cho discovery khi có thể.
- Tách identity của scanner, importer và remediation worker.
- Scope quyền theo account, project, resource type và environment.
- Cấp quyền ngắn hạn hoặc workload identity thay cho secret dài hạn.
- Ghi audit cho mọi import, update, quarantine và delete.
- Không lưu secret hoặc dữ liệu nhạy cảm trong finding.
- Mask field nhạy cảm trong diff và log.
- Bảo vệ state backend, inventory store và audit log.
- Kiểm soát quyền phê duyệt exception và remediation.
- Đảm bảo người yêu cầu remediation không tự phê duyệt thay đổi nhạy cảm nếu policy yêu cầu separation of duties.

Một finding có thể tiết lộ cấu trúc mạng hoặc tên resource nội bộ. Quyền xem finding cần theo service, environment và data classification.

## 19. Độ mới và độ tin cậy của dữ liệu

Drift detection chỉ tốt khi observed inventory đủ mới và desired snapshot đúng phiên bản. Mỗi finding cần ghi:

- Observed_at: thời điểm provider hoặc scanner quan sát resource.
- Discovered_at: thời điểm hệ thống inventory nhận dữ liệu.
- Desired_revision: commit, version hoặc revision của khai báo.
- Last_successful_scan: lần discovery thành công gần nhất.
- Source health: trạng thái kết nối đến provider.
- Confidence: mức chắc chắn của mapping và so sánh.

Nếu scanner mất quyền truy cập cloud API, không nên kết luận resource đã biến mất. Hãy thể hiện inventory stale hoặc source unavailable. Tương tự, nếu pipeline vừa cập nhật desired state nhưng catalog chưa đồng bộ, finding cần được đánh dấu pending synchronization thay vì mở một incident giả.

Có thể đặt freshness target theo loại resource và mức criticality. Production network/security resource cần chu kỳ phát hiện nhanh hơn metadata ít thay đổi. Nhưng chu kỳ quét phải tôn trọng API quota và tải của provider.

## 20. Đo lường hiệu quả drift management

| Chỉ số | Ý nghĩa |
|---|---|
| Discovery coverage | Tỷ lệ account/project/cluster nằm trong phạm vi inventory |
| Managed resource coverage | Tỷ lệ resource có owner và nguồn khai báo |
| Unmanaged resource count | Số candidate chưa được phân loại hoặc quản lý |
| Drift detection latency | Thời gian từ thay đổi đến khi finding được tạo |
| Mean time to acknowledge | Thời gian từ finding đến khi owner nhận xử lý |
| Mean time to remediate | Thời gian từ xác nhận đến khi drift được giải quyết |
| Repeat drift rate | Tỷ lệ resource tái xuất hiện cùng loại sai lệch |
| False positive rate | Tỷ lệ finding được đóng vì noise hoặc mapping sai |
| Exception age | Tuổi và số exception quá hạn |
| Orphan resource cost | Chi phí resource chưa có owner hoặc không còn mục đích |
| Policy violation exposure | Thời gian resource tồn tại trong trạng thái vi phạm policy |
| Auto-remediation success | Tỷ lệ action tự động thành công và được post-check xác nhận |

Không nên chỉ đặt mục tiêu giảm số finding bằng cách tăng suppression. Cần theo dõi cả thời gian phơi nhiễm rủi ro, tỷ lệ owner được xác định, chi phí orphan và mức độ tái diễn.

## 21. Những sai lầm thường gặp

### 21.1. Tự động revert mọi khác biệt

Một thay đổi có thể là break-glass fix hoặc thuộc quyền sở hữu của controller. Revert tự động có thể làm incident tái diễn hoặc phá hỏng workload. Cần xác định authority, change window và mức rủi ro trước khi sửa.

### 21.2. Xóa ngay resource không có trong IaC

Resource có thể được quản lý bởi một hệ thống khác, có dữ liệu hoặc đang phục vụ traffic. Hãy xác định owner, dependency và retention trước khi decommission.

### 21.3. Dùng tag làm bằng chứng owner duy nhất

Tag có thể sai hoặc cũ. Kết hợp audit, request, IaC mapping, catalog và relationship; nếu chưa đủ bằng chứng, để unresolved.

### 21.4. So sánh raw JSON

Provider default, computed field, thứ tự danh sách và format khác nhau tạo false positive. Chuẩn hóa theo schema và field ownership trước khi diff.

### 21.5. Bỏ qua drift vì scanner không truy cập được

Source unavailable không có nghĩa resource không tồn tại hoặc không drift. Hiển thị trạng thái dữ liệu stale, retry discovery và cảnh báo về coverage.

### 21.6. Import resource mà không review plan

Import chỉ gắn mapping. Plan tiếp theo có thể đề xuất thay đổi hoặc thay thế resource. Phải review và xác nhận tác động trước khi apply.

### 21.7. Không đưa emergency change về source of truth

Nếu thay đổi khẩn cấp được giữ lại nhưng không cập nhật IaC, drift sẽ tái xuất hiện ở lần apply sau. Cần post-incident review và cập nhật desired source.

### 21.8. Không có thời hạn cho exception

Suppression vĩnh viễn làm mất khả năng phát hiện. Mọi exception cần owner, expiry và review.

## 22. Lộ trình triển khai

Có thể triển khai drift management theo từng bước:

1. **Xác định phạm vi discovery:** chọn account, project, cluster và loại resource quan trọng.
2. **Xây stable identity mapping:** liên kết provider resource ID, IaC state, catalog entity và CMDB CI.
3. **Định nghĩa schema và authority:** chỉ rõ field nào do IaC, controller, provider hoặc owner quản lý.
4. **Thu thập observed inventory:** kết hợp scheduled scan và event stream; theo dõi freshness.
5. **Chuẩn hóa và so sánh:** loại bỏ volatile field, chuẩn hóa default và phân loại finding.
6. **Bổ sung ownership enrichment:** kết hợp tags, audit, request, catalog và relationship.
7. **Triển khai triage workflow:** xác nhận owner, severity, change context và hành động.
8. **Bắt đầu remediation có approval:** ưu tiên import/adopt và sửa drift có rủi ro rõ ràng.
9. **Tự động hóa phạm vi thấp:** chỉ bật auto-remediation cho field an toàn, có pre-check và post-check.
10. **Đo coverage và giảm tái diễn:** theo dõi detection latency, remediation time, false positive và exception age.

Bắt đầu với một nhóm resource như database hoặc network policy giúp kiểm chứng mapping và semantics trước khi mở rộng toàn bộ cloud estate.

## 23. Nguyên tắc thực hành

- Phân biệt managed drift, unmanaged resource, orphaned resource và missing resource.
- Xác định desired state và authority theo từng field; không giả định một công cụ sở hữu toàn bộ cấu hình.
- Dùng scheduled discovery cùng event-driven discovery để cân bằng độ mới và độ bao phủ.
- Ghép resource bằng stable identity, không chỉ dựa vào tên hoặc tag.
- Chuẩn hóa observed state và loại field volatile trước khi so sánh.
- Ghi bằng chứng, nguồn, timestamp, severity, confidence và owner cho từng finding.
- Xác minh creator, owner, workload dependency và change context trước khi hành động.
- Chọn adopt/import, revert, quarantine, register external, exception hoặc retire theo rủi ro.
- Review plan và tác động trước khi apply hoặc xóa resource.
- Giới hạn auto-remediation theo policy, environment, idempotency, pre-check và post-check.
- Đưa break-glass change trở lại desired source sau incident.
- Đặt expiry cho exception và suppression; theo dõi drift tái diễn.
- Tách quyền discovery read-only khỏi quyền remediation.
- Đo discovery coverage, detection latency, remediation time, orphan cost và false positive rate.

Phát hiện tài nguyên tạo ngoài hoặc sai lệch so với khai báo giúp IDP duy trì một bức tranh đáng tin cậy về hạ tầng. Discovery cho biết resource nào đang tồn tại; mapping và ownership xác định ai chịu trách nhiệm; so sánh desired/observed state làm rõ sai lệch; policy và quy trình remediation quyết định cách xử lý. Khi các bước này có bằng chứng, quyền hạn và kiểm tra sau thay đổi, platform có thể giảm tài nguyên mồ côi, hạn chế drift bảo mật và giữ cho hạ tầng thực tế phù hợp với những gì tổ chức đã khai báo và phê duyệt.

