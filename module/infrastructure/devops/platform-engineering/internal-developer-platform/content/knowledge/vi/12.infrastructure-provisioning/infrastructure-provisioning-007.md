# Phát hiện tài nguyên tạo bên ngoài hoặc sai lệch so với khai báo

> **Chương:** Cấp phát hạ tầng  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Định hướng:** Thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ: developer tự tạo dịch vụ, cấp tài nguyên và triển khai bằng service catalog, template và self-service API; platform team bảo đảm chính sách, vận hành nền tảng và đo trải nghiệm nhà phát triển.

## 1. Bài toán: tài nguyên thực tế không còn giống những gì IDP ghi nhận

Nhóm **billing** tạo môi trường staging của `invoice-api` qua developer portal. IDP đã áp dụng một module IaC tạo bucket private, chính sách kết nối nội bộ và workload chạy trên cluster. Trong service catalog, environment được đánh dấu **Ready**.

Một tuần sau, có ba thay đổi xảy ra ngoài quy trình tiêu chuẩn:

1. Một kỹ sư mở cloud console và tạo thêm bucket `billing-export-temp` để thử dữ liệu. Bucket không xuất hiện trong service catalog.
2. Một quản trị viên sửa quyền của bucket `invoice-documents`, vô tình cho phép truy cập rộng hơn cấu hình đã được duyệt.
3. Autoscaler tăng số bản sao của `invoice-api` từ hai lên bốn theo tải. Thông tin runtime khác giá trị ban đầu nhưng **đây có thể là thay đổi hoàn toàn hợp lệ**.

Nếu hệ thống chỉ so sánh mọi giá trị runtime với một tệp YAML tĩnh, nó có thể cảnh báo sai về autoscaling nhưng bỏ sót bucket được tạo ngoài IDP. Nếu nó chỉ đọc Terraform state, bucket được tạo qua console sẽ không nằm trong danh sách tài nguyên do Terraform quản lý. Nếu nó chỉ tin các nhãn `owner` tự khai, người dùng có thể gán tài nguyên sang một nhóm khác để tránh trách nhiệm.

IDP cần phát hiện, giải thích và xử lý hai vấn đề có quan hệ nhưng khác bản chất:

- **Tài nguyên tạo bên ngoài (out-of-band/unmanaged):** tài nguyên tồn tại trong môi trường thực nhưng không có quan hệ quản lý đã được xác minh từ nền tảng.
- **Sai lệch so với khai báo (configuration drift):** một thuộc tính đang được nền tảng quản lý có trạng thái thực khác trạng thái mong muốn theo hợp đồng và chính sách tại thời điểm đánh giá.

Mục tiêu **không phải tự động xóa mọi tài nguyên lạ hay sửa mọi sai khác**, mà là duy trì bức tranh có thể tin cậy về *cái gì tồn tại, ai sở hữu, điều gì được phép và hành động an toàn tiếp theo là gì*.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt `desired state`, `IaC recorded state`, `observed state`, `resource inventory` và `catalog projection`.
- Thiết kế discovery cho tài nguyên tạo ngoài luồng ở nhiều cloud account, cluster và dịch vụ quản lý.
- Phân loại drift thật, thay đổi runtime được phép, trạng thái chưa đồng bộ và các trường hợp chưa xác định owner.
- Xây quy trình phát hiện có bằng chứng, đánh giá mức độ tác động, đối soát và quản lý ngoại lệ.
- Chọn giữa `reconcile`, `adopt/import`, thay đổi khai báo, giữ lại có kiểm soát, cách ly hoặc thu hồi.
- Bảo vệ dữ liệu, danh tính dịch vụ và tính nhất quán của IaC state trong quá trình khắc phục.
- Xây kiểm thử, chỉ số vận hành và trải nghiệm developer cho tính năng phát hiện sai lệch.

## 2. Năm nguồn thông tin cần phân biệt

Một hệ thống nhiều lớp không có một tệp đơn lẻ chứa “sự thật tuyệt đối” về hạ tầng.

| Lớp | Mô tả | Có thể sai theo cách nào? |
|---|---|---|
| **Desired state** | Yêu cầu theo hợp đồng sản phẩm, template và baseline được platform phê duyệt | Chưa áp dụng xong; có thể là phiên bản cũ hoặc hết hiệu lực |
| **IaC recorded state** | Quan hệ giữa địa chỉ tài nguyên trong IaC và đối tượng nhà cung cấp cùng metadata đã lưu | Có thể không phản ánh thay đổi ngoài console hoặc kết quả một phần |
| **Observed actual state** | Những gì API cloud, Kubernetes, database hoặc hệ thống khác trả về lúc kiểm tra | Có độ trễ, thiếu quyền truy cập, bị phân trang, chứa thuộc tính tạm thời |
| **Platform resource inventory** | Danh sách tài nguyên và quan hệ ownership, environment, provisioner, lifecycle do IDP quản lý | Có thể thiếu tài nguyên ngoài luồng hoặc chưa kịp đồng bộ |
| **Service catalog projection** | Thông tin thuận tiện cho developer tìm dịch vụ, owner, phụ thuộc và tài nguyên | Có thể hiển thị trạng thái cũ do event/projector chậm |

Ví dụ, một bucket có thể xuất hiện trong **observed actual state**, không có trong **IaC state** và không có trong **inventory**. Điều đó làm bucket trở thành *ứng viên unmanaged*; chưa đủ bằng chứng để kết luận bucket phải xóa hay không có chủ sở hữu hợp lệ.

Trường hợp khác, Terraform state ghi bucket có chính sách `private`, nhưng backend hiện quan sát cấu hình `public`. Đây là dấu hiệu drift nghiêm trọng **nếu thuộc tính đó thuộc quyền quản lý của IDP và backend quan sát chính xác**.

### Ba phép đối chiếu không được gộp làm một

1. **Declared ↔ recorded:** mã IaC khác state hiện tại như thế nào? Dùng để tạo plan có ý nghĩa đối với những resource IaC đã quản lý.
2. **Recorded ↔ observed:** trạng thái tại backend đã bị thay đổi ngoài IaC hay chưa? Cần refresh/đối soát và giải thích sai khác.
3. **Inventory ↔ discovered:** ngoài những resource đã đăng ký, account/cluster còn những resource nào? Dùng để phát hiện ứng viên unmanaged hoặc orphan.

Sơ đồ khái niệm:

~~~mermaid
flowchart LR
    D["Desired state: hợp đồng + baseline"] --> M["IaC / controller"]
    M --> S["Recorded state"]
    M --> R["Observed resources"]
    S <-->|refresh / plan| R
    R --> DISC["Discovery scanner + event feeds"]
    DISC --> RECON["Reconciliation engine"]
    D --> RECON
    S --> RECON
    INV["Resource inventory + ownership"] --> RECON
    RECON --> FIND["Findings + evidence + actions"]
    INV --> CAT["Service catalog"]
    FIND --> CAT
~~~

**Sai khác quan sát được chưa đồng nghĩa vi phạm chính sách.** Kết luận cần biết thuộc tính nào do ai sở hữu, trạng thái nào đang mong muốn, có ngoại lệ hay operation hợp lệ đang chạy không và dữ liệu quan sát có đủ mới không.

## 3. Phân loại tình huống trước khi khắc phục

Dùng một taxonomy chung cho API, dashboard, audit và cảnh báo giúp platform team tránh phản ứng sai.

| Loại finding | Dấu hiệu | Ví dụ | Phản ứng điển hình |
|---|---|---|---|
| `UNMANAGED_RESOURCE` | Backend có resource chưa xác minh nguồn quản lý | Bucket tạo trong console | Tìm owner, đánh giá policy và vòng đời |
| `ORPHAN_CANDIDATE` | Có record/resource nhưng không có owner hoặc service còn hiệu lực | Volume gắn với service đã ngừng dùng | Xác minh consumer/retention trước thu hồi |
| `CONFIGURATION_DRIFT` | Thuộc tính platform-owned khác desired | Bucket bị mở public | Kiểm tra bằng chứng, ưu tiên khôi phục policy |
| `POLICY_VIOLATION` | Trạng thái thực vi phạm guardrail dù chưa xác định nguồn | Bỏ encryption, cấp IAM quá rộng | Ưu tiên xử lý theo mức rủi ro và thẩm quyền |
| `EXPECTED_RUNTIME_VARIATION` | Thuộc tính thay đổi theo cơ chế tự động được phép | Replica tăng do HPA | Không tự sửa về giá trị cố định |
| `IN_PROGRESS_CHANGE` | Operation đã được nhận nhưng chưa hoàn thành | DNS đang chuyển vùng | Theo dõi operation và giới hạn thời gian chờ |
| `APPROVED_EXCEPTION` | Sai khác được cho phép trong phạm vi và hạn dùng | Firewall mở tạm qua break-glass | Theo dõi TTL, điều kiện và thu hồi |
| `OWNERSHIP_CONFLICT` | Hai nguồn nhận quyền quản lý cùng resource | Hai Terraform state quản lý một bucket | Chặn writer xung đột và xử lý ownership |
| `UNKNOWN_OR_STALE` | Bằng chứng không đủ, lỗi API hoặc dữ liệu quá cũ | Scanner thiếu quyền list resource | Báo thiếu coverage, không kết luận an toàn |
| `CATALOG_SYNC_LAG` | Resource/inventory đúng nhưng catalog cũ | Bucket vừa cấp chưa hiện trên portal | Đồng bộ lại projection, không tạo resource mới |

Một finding có thể có **nhiều nhãn**. Bucket chưa được quản lý có public access là cả `UNMANAGED_RESOURCE` và `POLICY_VIOLATION`; ưu tiên xử lý cần dựa trên rủi ro thực, không chỉ tên loại.

### Không biến mọi sai khác thành drift

Trong Kubernetes, controller có thể tạo `status`, `resourceVersion`, `managedFields`, số pod đã chạy hoặc giá trị do autoscaler điều chỉnh. So sánh YAML bằng chuỗi rồi cảnh báo mọi khác biệt sẽ tạo nhiều nhiễu.

Một bộ so sánh cần biết các trường thuộc ba nhóm:

- **Managed desired fields:** platform hoặc developer đã được ủy quyền khai báo; thay đổi trái nguồn sự thật có thể là drift.
- **System/computed fields:** do backend sinh, thường nên so sánh bằng điều kiện hoặc bỏ qua khác biệt thông thường.
- **Shared or delegated fields:** controller khác, autoscaler hoặc cơ chế khẩn cấp được phép quản lý; phải có quy tắc cụ thể cho ownership và ngữ nghĩa.

Không dùng danh sách `ignoreChanges: "*"` rộng để loại hết cảnh báo. Nó có thể che cả việc mở quyền trái phép. Mọi loại trừ nên có chủ sở hữu, phạm vi và giải thích.

## 4. Từ service catalog tới resource inventory có thể đối soát

**Service catalog** là mặt sản phẩm cho developer khám phá dịch vụ, template, owner và môi trường. Việc phát hiện tài nguyên ngoài luồng cần một **resource inventory** có thể tra cứu theo account, vùng, cluster, provider type, environment và physical locator.

Một mô hình resource record minh họa:

~~~yaml
apiVersion: platform.example.org/v1
kind: ResourceInventoryRecord
metadata:
  resourceRef: storage://billing/invoice-api/staging/invoices
spec:
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/staging
  ownerTeamRef: team://billing
  capability: object-storage
  management:
    source: iac
    stateRef: state://billing/staging/invoice-api/storage
    implementationVersion: object-store-v3
    desiredRevision: "git:8d4e1f"
  physical:
    provider: provider-a
    accountRef: cloud-account://staging-a
    region: region-a
    locatorRef: provider-resource://object/obj-stg-42b72
status:
  lifecycle: Active
  observedGeneration: 12
  lastObservedAt: "2026-12-01T08:30:00Z"
  compliance: Compliant
~~~

Đây là **schema để học thiết kế**, không phải định dạng chuẩn của công cụ thực. Những trường như `accountRef` và `locatorRef` có thể là thông tin nội bộ chỉ hiển thị cho người có quyền. `desiredRevision` và `observedGeneration` cần được gắn đúng ngữ nghĩa phiên bản trong triển khai thật; không suy ra mọi API cung cấp chúng.

Một tài nguyên được phát hiện ngoài luồng có thể chưa có `serviceRef` đáng tin. Thay vì giả tạo quan hệ, tạo **discovered resource record** với trạng thái `OwnershipUnverified` và bằng chứng nguồn phát hiện.

### Stable identity và matching

Dùng **khóa định danh vật lý có phạm vi** như provider + account/tenant + region/cluster + resource type + provider resource ID. Tên hiển thị hoặc tag thường không đủ vì có thể trùng, đổi tên hoặc bị chỉnh tay.

Matching phải chống các trường hợp:

- Cùng tên resource trong hai account.
- Provider ID được tái sử dụng sau xóa nếu không xét lifetime.
- Hai IaC state cùng tuyên bố quản lý một physical locator.
- Service rename không làm thay đổi stable service ID.
- Resource đã migration có physical ID mới nhưng logical resource reference được giữ theo hợp đồng.
- Import/adoption chưa xong, inventory và state ở trạng thái chuyển tiếp.

### Quan hệ owner và consumer tách biệt

Resource dùng chung có thể do nhóm `platform-data` quản lý nhưng nhiều service của các team khác sử dụng. Không coi resource là orphan vì không có owner trực tiếp là team đang tiêu thụ nó; cần tra **owner thực**, **consumer bindings** và **lifecycle dependencies**.

~~~mermaid
flowchart TB
    TEAM["Team: platform-data"] -->|owns| DB["Shared database"]
    DB -->|registered as| INV["Platform resource inventory"]
    C1["checkout-api/prod"] -->|consumes| DB
    C2["report-worker/prod"] -->|consumes| DB
    INV --> CAT["Service Catalog"]
    SCAN["Discovery scanner"] -->|observes| DB
    SCAN --> F["Finding nếu quan hệ hoặc policy lệch"]
    CAT --> C1
~~~

## 5. Hai nguồn phát hiện chính: quét trạng thái và sự kiện thay đổi

Một IDP có thể kết hợp **periodic reconciliation** với **event-driven discovery**.

### 5.1. Quét định kỳ

Scanner dùng danh tính đọc theo phạm vi được cấp để liệt kê tài nguyên theo cloud account, vùng, cluster và loại dịch vụ.

Ưu điểm:

- Có thể phát hiện tài nguyên tạo trước khi IDP xuất hiện.
- Tìm được resource do console hoặc pipeline ngoài nền tảng tạo.
- Có thể xác minh trạng thái hiện tại ngay cả khi sự kiện trước đó bị mất.
- Thích hợp đối soát toàn bộ inventory theo chu kỳ.

Giới hạn:

- API phân trang, rate limiting, quota, eventual consistency.
- Một số loại resource không thể liệt kê bằng cùng một API.
- Scan nhiều account/region tốn thời gian và chi phí.
- Quyền truy cập không đủ có thể làm thiếu dữ liệu, gây **false negative**.
- Scan định kỳ có độ trễ phát hiện tối đa tùy chu kỳ và thời gian xử lý.

**Không xem kết quả rỗng là “không có tài nguyên” nếu scanner thiếu quyền hoặc lỗi một trang dữ liệu.** Hệ thống phải lưu coverage cho mỗi account/region/type và trạng thái quét.

### 5.2. Sự kiện thay đổi và audit feeds

Cloud activity logs, API audit events, Kubernetes audit hoặc các event nguồn khác có thể báo khi resource được tạo, sửa hoặc xóa.

Ưu điểm:

- Phát hiện nhanh hoạt động nằm ngoài quy trình chuẩn.
- Có thêm ngữ cảnh như principal, thời điểm, API action và nguồn thao tác.
- Hữu ích cho cảnh báo thay đổi nhạy cảm, như policy public hoặc quyền IAM.

Giới hạn:

- Event có thể đến trễ, trùng hoặc bị mất do cấu hình chuyển tiếp.
- Event “API request accepted” không phải bằng chứng resource đã hoàn thành.
- Audit retention có hạn; nguồn sự kiện khác nhau có mức chi tiết khác nhau.
- Event thường chứa định danh phải được chuẩn hóa và kết hợp với inventory.

**Kiến trúc thực dụng** là event phát hiện nhanh, scanner định kỳ xác minh trạng thái cuối và khôi phục trường hợp mất event.

### Ví dụ luồng discovery

~~~mermaid
flowchart TD
    EVENTS["Provider / cluster audit events"] --> INGEST["Event ingestion"]
    SCAN["Periodic inventory scan"] --> INGEST
    INGEST --> NORMALIZE["Normalize provider locator + scope"]
    NORMALIZE --> DEDUPE["Deduplicate, version, freshness"]
    DEDUPE --> MATCH["Match inventory, state, ownership"]
    MATCH --> DIFFER["Compare desired vs observed theo field ownership"]
    DIFFER --> CLASSIFY["Findings: unmanaged, drift, violation, expected"]
    CLASSIFY --> RISK["Triage risk + evidence confidence"]
    RISK --> ACTION["Alert / review / reconcile / adoption / retention"]
    ACTION --> CATALOG["Catalog + operation + audit"]
~~~

Ingestion cần xử lý **idempotency và thứ tự sự kiện**, vì một event cũ có thể tới sau bản scan mới. Không dùng timestamp từ các đồng hồ khác nhau như bằng chứng thứ tự duy nhất; khi có thể dùng provider resource version, sequence, revision hoặc cơ chế quan sát mới nhất được tin cậy.

## 6. Mô hình hóa dữ liệu phát hiện và bằng chứng

Một finding hữu ích cho developer và platform operator cần hơn một tên tài nguyên.

| Trường finding | Ý nghĩa |
|---|---|
| `findingId` | Định danh ổn định để xử lý trùng và lịch sử |
| `resourceLocator` | Physical ID + provider/account/region/type đủ phân biệt |
| `resourceRef` | Logical reference trong IDP nếu đã xác minh |
| `serviceRef` / `ownerRef` | Quan hệ đã chứng thực hoặc trạng thái unknown |
| `category` | Unmanaged, drift, violation, stale, orphan candidate... |
| `fieldPaths` | Những thuộc tính khác nhau và ownership của từng thuộc tính |
| `expected` / `observed` | Giá trị hoặc mô tả đã được lọc nhạy cảm |
| `source` | Scanner, audit feed, Terraform plan, controller status... |
| `firstSeen` / `lastSeen` | Thời điểm phát hiện và lần xác minh mới nhất |
| `confidence` | Mức chắc chắn về matching, freshness và nguồn quan sát |
| `severity` | Mức tác động dựa trên rủi ro, dữ liệu, môi trường, blast radius |
| `operationContext` | Có operation/migration/exception hợp lệ đang chạy không? |
| `recommendedAction` | Điều tra, sửa khai báo, reconcile, adopt, retire, quarantine |
| `status` | Open, Acknowledged, Investigating, ApprovedException, Resolved... |

Ví dụ record **đã loại thông tin nhạy cảm**:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureFinding
metadata:
  findingId: finding-2026-1201-027
spec:
  category: CONFIGURATION_DRIFT
  resourceRef: storage://billing/invoice-api/staging/invoices
  detection:
    source: provider-inventory-scan
    observedAt: "2026-12-01T08:32:00Z"
    desiredRevision: "git:8d4e1f"
    fieldPath: storage.publicAccess
    expected: blocked
    observed: enabled
  impact:
    dataClassification: internal
    severity: high
    confidence: verified
  context:
    activeOperation: none
    approvedException: none
status:
  phase: Open
  ownerTeamRef: team://billing
  recommendedAction: restore-private-access
~~~

Ví dụ chỉ minh họa cấu trúc. **Không nên công bố cứng** dữ liệu như chính sách IAM, danh sách object hoặc tên account nội bộ trong trang catalog mà không kiểm tra quyền. Các thuộc tính nhạy cảm có thể được biểu diễn bằng diff tóm tắt và link đến hệ thống điều tra có kiểm soát.

### Quality gate cho bằng chứng

Trước khi tự sửa hoặc thu hồi, cần hỏi:

1. Resource locator có xác định đúng đối tượng hay không?
2. Nguồn quan sát có đủ quyền và bao quát loại resource đó không?
3. Thời điểm kiểm tra có mới và có phải trạng thái cuối sau operation đang chạy?
4. Desired revision và policy version dùng để so sánh còn hiệu lực không?
5. Field có thuộc quyền quản lý của nền tảng không?
6. Có approved exception hoặc emergency change còn hiệu lực không?
7. Có khả năng kết quả bị trễ do eventual consistency không?

Khi chưa đủ bằng chứng, finding chuyển `NeedsVerification` hoặc `Unknown`. **Không xem thiếu dữ liệu là an toàn hoặc là lý do để xóa tự động.**

## 7. Phát hiện drift với Terraform/OpenTofu và IaC state

Đối với resource đã được Terraform hoặc OpenTofu quản lý, plan/refresh có thể chỉ ra sai khác do thay đổi ngoài IaC trong phạm vi resource do công cụ theo dõi.

Một workflow minh họa của **runner đáng tin cậy**, với backend state và provider credential đã được cấu hình:

~~~bash
terraform init -input=false

# Lập kế hoạch so sánh cấu hình và trạng thái được làm mới, không áp dụng thay đổi.
terraform plan -input=false -lock-timeout=5m -out=drift-check.tfplan

# Trích dữ liệu máy đọc được tại vùng artifact có phân quyền chặt.
terraform show -json drift-check.tfplan > restricted-drift-check.json

# Chỉ xem chênh lệch quan sát vào state, không tự sửa cấu hình.
terraform plan -refresh-only -input=false
~~~

Đây **không phải script production hoàn chỉnh** và không nên chạy trong workspace ngẫu nhiên trên máy cá nhân. Cần bảo vệ state, raw plan và JSON output vì có thể chứa dữ liệu nhạy cảm. Công cụ, provider và backend có thể khác về phiên bản và hành vi; kiểm tra phù hợp với môi trường đã triển khai.

### Đọc kết quả đúng ý nghĩa

- **Normal plan** so sánh cấu hình mong muốn với trạng thái hiện có (và thông tin refresh khi áp dụng); nó giúp thấy điều gì sẽ thay đổi để đưa resource về mục tiêu.
- **Refresh-only plan** tập trung vào những cập nhật của IaC state dựa trên remote state đã quan sát, nhưng *chỉ tạo plan chưa ghi state*. Áp dụng refresh-only là thao tác khác, cần kiểm soát.
- **State-only inspection** cho thấy những resource mà state biết, nhưng không thể phát hiện resource hoàn toàn không có trong state.
- **No-op plan** trong phạm vi IaC không chứng minh toàn bộ account/cluster không có tài nguyên lạ hoặc policy ứng dụng đều đúng.
- **Replace hoặc delete** do plan đề xuất có thể phá hủy dữ liệu. Drift remediation vẫn phải đi qua preview, policy và approval phù hợp.

### Ví dụ drift do sửa console

Khai báo mong muốn của bucket là `publicAccess = blocked`. Một quản trị viên đổi policy thành mở truy cập. Plan có thể thể hiện cần sửa quyền về private; scanner cũng có thể tạo finding nếu đọc được effective policy.

Nếu cloud API phản hồi rằng chính sách thay đổi đã được nhận nhưng chưa có hiệu lực trên mọi request, `PolicyApplied` và `PolicyVerified` có thể phải tách. **Không tự tuyên bố đã hết rủi ro chỉ vì lệnh apply exit code 0.**

### Điều gì Terraform có thể không phát hiện?

Terraform thường không quản lý resource không nằm trong config/state của nó, trừ khi có nguồn tra cứu/kiểm tra bổ sung. Nó cũng không tự biết resource đang có người dùng bên ngoài, dữ liệu kinh doanh không thể mất hay một ngoại lệ vừa được security duyệt.

Vì thế **quét inventory ngoài IaC là năng lực bổ sung**, không phải bản thay thế cho plan/refresh.

## 8. Phát hiện drift với Kubernetes, GitOps và controller

Trong Kubernetes, nhiều bộ điều khiển cùng tạo và cập nhật đối tượng. Cần hiểu **field ownership** trước khi so sánh.

| Đối tượng/thuộc tính | Nguồn mong muốn thường gặp | Điều cần cẩn trọng |
|---|---|---|
| Deployment image, resources, env config | GitOps/CI hoặc platform deployment controller | Tránh thay trực tiếp rồi bị controller ghi đè |
| Deployment replicas | GitOps hoặc HPA tùy thiết kế | Khi HPA điều khiển, giá trị runtime có thể thay đổi hợp lệ |
| Pod/status, timestamps | Kubernetes control plane | Không coi status/computed fields là drift |
| NetworkPolicy | Platform/network controller hoặc GitOps | Drift mở quyền có thể nghiêm trọng |
| ServiceAccount/workload identity binding | Identity/platform controller | Cần kiểm chứng issuer, scope và quyền hiệu lực |
| Managed CRD | Operator riêng | Một CRD có thể quản lý cloud resource bên ngoài |
| Admission-generated defaults | Admission/defaulting controller | So sánh theo effective policy thay vì chuỗi raw YAML |

Một số công cụ GitOps có khả năng báo `OutOfSync` hoặc đối chiếu manifest với đối tượng trực tiếp. Tuy nhiên, **OutOfSync không đồng nghĩa tài nguyên đang vi phạm chính sách**, và trạng thái đồng bộ không chứng minh mọi phụ thuộc ngoài cluster đã sẵn sàng.

### Ví dụ về HPA

Giả sử Deployment ban đầu cần hai replica nhưng HPA có quyền điều khiển scale trong khoảng 2–6. Khi runtime hiện có năm replica, đó có thể là **EXPECTED_RUNTIME_VARIATION**. Nếu một quản trị viên sửa `maxReplicas` của HPA từ 6 lên 100 trái policy, đây là drift ở một field quản lý khác.

Cách tiếp cận phù hợp là so sánh:

- Chính sách mong muốn của HPA: min/max replicas, metric target, ownership.
- Trạng thái thực của HPA: spec và status.
- Số pod hiện chạy: thông tin vận hành, không nhất thiết là config drift.

### Thay đổi trực tiếp ngoài GitOps

Một engineer sửa trực tiếp NetworkPolicy trong cluster để mở kết nối khẩn cấp. GitOps có thể sửa lại về giá trị cũ trong lần reconcile, gây vòng lặp với người vận hành.

Cần một **đường emergency override có thẩm quyền**: scope, lý do, thời hạn, người duyệt, audit và chính sách đưa thay đổi về desired state. Tránh vừa yêu cầu SRE cứu sự cố vừa để bộ điều khiển âm thầm ghi đè mọi thao tác mà không thông báo.

### CRD tạo tài nguyên bên ngoài

Một custom resource `ManagedDatabase` trong cluster có thể được operator dùng để tạo database ở cloud. Chỉ so sánh CRD spec với Git là chưa đủ: database bên ngoài có thể đã bị đổi hoặc xóa.

IDP cần kết hợp **operator conditions**, backend inventory, service identity và resource relationship graph để biết trạng thái cuối của khả năng được cấp phát.

## 9. Tìm tài nguyên tạo ngoài nền tảng

Một scanner có thể tìm ứng viên unmanaged bằng cách so tập tài nguyên **đã được quan sát** với tập **đã đăng ký có nguồn quản lý xác thực**.

~~~text
discoveredPhysicalKeys = listAllSupportedResources(scope)
managedPhysicalKeys = verifiedInventory.activePhysicalLocators(scope)

unmatched = discoveredPhysicalKeys - managedPhysicalKeys

for resource in unmatched:
    if discoveryCoverageIncomplete(resource.scope):
        createFinding(UNKNOWN_OR_STALE, resource)
        continue

    if isInKnownProvisioningWindow(resource):
        createFinding(IN_PROGRESS_CHANGE, resource)
        continue

    createFinding(
        UNMANAGED_RESOURCE,
        physicalLocator = resource.key,
        evidence = observedMetadataAndAuditEvents(resource),
        ownership = "unverified"
    )
~~~

Pseudocode **không** tự sửa, cấp quyền hoặc thu hồi resource. Trong triển khai thật, việc trừ hai tập cần xử lý uniqueness, alias, migration, nhiều state, provider eventual consistency và tài nguyên tạm được cấp bởi hệ thống quản lý khác.

### Tag và naming convention hữu ích nhưng chưa đủ

Các nhãn như `owner`, `service`, `environment`, `managed-by`, `cost-center` giúp lọc và tìm kiếm. Nhưng chúng có thể:

- Bị người tạo nhập sai hoặc bỏ trống.
- Được sao chép từ resource khác.
- Bị đổi ngoài luồng sau khi tạo.
- Không được provider hỗ trợ trên mọi loại resource.
- Mang tên team đã đổi.
- Bị giả mạo nếu principal có quyền ghi tag.

**Tag là chứng cứ phụ, không phải bằng chứng authorization hoặc ownership duy nhất.** Quyền quản trị được quyết định bởi identity, inventory và workflow đã chứng thực. Khi tag mâu thuẫn với audit/provider ownership, hệ thống phải điều tra.

### Phân biệt ba dạng unmanaged

1. **Được phép nhưng chưa nhập vào IDP:** ví dụ tài nguyên legacy do đội cơ sở hạ tầng quản lý riêng.
2. **Tạo ngoài quy trình nhưng có owner hợp lệ:** ví dụ team tạo resource thử nghiệm trực tiếp; cần review, adopt hoặc retire.
3. **Không rõ owner hoặc vi phạm policy:** cần ưu tiên triage, cách ly/thu hồi theo mức độ nguy hiểm và dữ liệu bên trong.

Không đồng nhất `managed-by != IDP` với `unauthorized`. Tổ chức có thể có các hệ thống IaC, SaaS, hệ thống dữ liệu hoặc tài nguyên legacy được vận hành hợp lệ theo nguồn sự thật khác.

## 10. Xác minh ownership và phân định nguồn sự thật

Khi phát hiện một bucket không nằm trong inventory, câu hỏi đầu tiên không phải “xóa hay giữ?” mà là **“ai có quyền quyết định và hiện hệ thống nào đang quản lý nó?”**

Một quy trình xác minh owner có thể dùng:

1. Audit event ghi principal tạo resource, thời điểm và phương thức.
2. Danh tính cloud account/project và quyền của principal.
3. Tags, naming convention và billing metadata như tín hiệu hỗ trợ.
4. Repository/CI/IaC state khác có khai báo cùng resource hay không, trong phạm vi được cho phép tra cứu.
5. Danh sách workload và access bindings có sử dụng resource hay không.
6. Service catalog, thay đổi đã phê duyệt, incident record và ngoại lệ.
7. Xác nhận của người phụ trách phù hợp khi bằng chứng còn thiếu.

Nếu có **hai state cùng nhận quản lý một resource**, không được tùy tiện cho cả hai tiếp tục apply. Đó là `OWNERSHIP_CONFLICT`; cần chặn các writer có thể xung đột, xác định một nguồn desired state, sau đó thực hiện handover có kiểm soát.

Nếu resource nằm ngoài catalog nhưng thuộc một hệ thống legacy được quản lý hợp lệ, giải pháp có thể là **đăng ký liên kết khám phá** đến hệ thống owner, thay vì import sang Terraform của IDP.

### Ranh giới tin cậy

Một developer không được gắn nhãn `serviceRef: team-b/prod` vào resource của team B rồi lấy quyền quản trị qua IDP. Việc nhận quyền sở hữu resource phải kiểm tra nguồn gốc, quyền của requester và sự đồng ý của owner hiện tại khi cần.

Tương tự, scanner có quyền đọc nhiều account không nên tự trở thành một cloud admin có quyền xóa mọi thứ mà nó tìm thấy. Cần tách **discovery identity**, **policy evaluation identity** và **remediation identity** theo nguyên tắc quyền tối thiểu.

## 11. So sánh theo policy, tránh báo động sai

Một drift engine nên nhận **hợp đồng năng lực** và **field ownership** để biết khác biệt nào quan trọng.

Ví dụ profile storage `standard-private` có thể quy định:

- Encryption bắt buộc.
- Public access bị chặn.
- Versioning có cấu hình theo yêu cầu.
- Retention theo class và chính sách dữ liệu.
- Tên bucket vật lý do provider/platform quyết định.
- Số lượng object và kích thước dữ liệu có thể thay đổi theo workload.

| Field | Dự kiến | Quan sát | Kết luận |
|---|---|---|---|
| `storage.publicAccess` | blocked | enabled | Policy violation / security drift |
| `storage.encryption` | enabled | disabled | Policy violation |
| `storage.versioning` | enabled | disabled | Managed-field drift |
| `storage.objectCount` | Không áp giá trị cố định | 18.000 | Dữ liệu vận hành, không phải drift |
| `storage.providerId` | Do provider cấp | Đổi sau migration được duyệt | Kiểm tra trạng thái migration |
| `storage.retentionDays` | 90 theo contract | 30 | Drift hoặc vi phạm retention, cần xem semantics |
| `compute.currentReplicas` | HPA cho 2–6 | 5 | Biến động runtime hợp lệ |
| `network.allowedCallers` | checkout-api | checkout-api + anonymous | Security drift nghiêm trọng |

**Giá trị “expected” phải được tính trên snapshot policy đúng phiên bản**, vì default và baseline có thể thay đổi theo thời gian. Nếu security baseline mới bắt buộc encryption, cần có quy trình rollout và compliance deadline cho resource cũ; không giả định mọi resource lập tức đáp ứng dù chưa chuyển đổi.

### Unknown fields và quan sát không đầy đủ

Một API provider có thể không trả full IAM permissions hoặc một cơ chế mã hóa backend có thể không được mô tả bằng một boolean. Nếu hệ thống không quan sát được điều kiện quan trọng, kết luận phải là `Unknown` hoặc `NeedsVerification`, không phải `Compliant`.

Đối với những guardrail nhạy cảm như public access và identity privilege, nên xác minh **effective permissions**, không chỉ đọc field một lớp mà bỏ qua policy ở cấp account, organization, gateway hoặc resource share.

## 12. Đánh giá rủi ro và sắp xếp thứ tự xử lý

Không nên xếp hàng theo thời gian phát hiện thuần túy. Một public database không có owner trong production cần ưu tiên hơn một object storage dev đã hết TTL nhưng vẫn đang chờ xác minh.

Một risk model nên xét:

| Yếu tố | Ví dụ | Tác động tới ưu tiên |
|---|---|---|
| Môi trường và mức quan trọng | Production payment API | Độ ưu tiên cao hơn |
| Phân loại dữ liệu | PII, tài chính, dữ liệu không thể tái tạo | Bảo vệ dữ liệu và pháp lý |
| Exposure và quyền | Public internet, anonymous access, admin role | Có thể là sự cố bảo mật cấp cao |
| Blast radius | VPC gateway/shared DB dùng bởi nhiều service | Cần phối hợp nhiều owner |
| Tuổi và vòng đời | Resource tồn tại lâu, không có owner | Nguy cơ tăng chi phí và khó hỗ trợ |
| Chi phí/usage | Instance thử nghiệm chạy liên tục chi phí lớn | Ưu tiên kiểm soát ngân sách |
| Confidence/freshness | Quan sát có đủ quyền và còn mới? | Tránh remediation dựa vào dữ liệu yếu |
| Reversibility | Xóa có mất dữ liệu? Có backup thật? | Quyết định review, cách ly hoặc giữ lại |
| Active operation/exception | Đang migration, emergency override còn hạn | Tránh cản trở thao tác hợp lệ |

Mức `critical/high/medium/low` và các SLA phản hồi là quyết định nội bộ cần được công bố. **Không dùng điểm số rủi ro số học duy nhất để tự cho phép phá hủy dữ liệu**; những yêu cầu phê duyệt và retention bắt buộc vẫn phải là policy gate.

### Khác nhau giữa remediation bảo mật và cleanup

Đối với một bucket vô tình mở public, có thể cần **chặn ngay access theo quy trình bảo mật đã cấp quyền** dù owner chưa xác định rõ. Nhưng việc **xóa bucket** có thể xóa dữ liệu đang được hệ thống khác sử dụng. Hai hành động có tác động rất khác nhau: chặn truy cập trái phép và phá hủy tài nguyên.

Nếu có nguy cơ mất khả năng vận hành khi cách ly, quyết định phải cân bằng mức độ khẩn cấp, blast radius và quyền của người điều hành. Không thể mặc định mọi cách ly đều không ảnh hưởng ứng dụng.

## 13. Chọn cách khắc phục phù hợp: không chỉ “terraform apply”

Tùy loại finding và ownership, nền tảng có nhiều hướng xử lý.

| Hướng xử lý | Khi phù hợp | Kiểm soát cần có |
|---|---|---|
| **Reconcile về desired state** | Field do IDP quản lý bị sửa ngoài luồng | Plan, policy, lock, khả năng gây gián đoạn |
| **Chấp nhận thay đổi và cập nhật khai báo** | Thay đổi hợp lệ cần tồn tại lâu dài | Review, cập nhật contract/config, audit |
| **Đăng ký resource có owner bên ngoài** | Hệ thống khác là nguồn quản lý chính thức | Owner verified, external reference, support runbook |
| **Adopt/import vào IaC** | Resource hợp lệ cần chuyển sang IDP quản lý | Không có writer khác, plan không phá hủy, quyền chuyển giao |
| **Approved exception** | Sai khác hợp lý tạm thời | Scope, approver, TTL, review và thu hồi |
| **Quarantine/restrict access** | Tài nguyên nguy hiểm, chưa được phép sử dụng | Kiểm tra impact và khả năng phục hồi |
| **Retire/delete** | Resource không còn consumer và đủ điều kiện xóa | Backup, retention, preview, owner approval |
| **Investigate** | Ownership, freshness hoặc tác động chưa rõ | Giữ bằng chứng và yêu cầu người phù hợp xác minh |

### Một decision flow minh họa

~~~mermaid
flowchart TD
    F["Finding mới"] --> V{"Bằng chứng đủ tin cậy?"}
    V -->|Chưa| A["NeedsVerification + scan lại"]
    V -->|Có| P{"Vi phạm bảo vệ nghiêm trọng?"}
    P -->|Có| S["Security triage / cách ly có kiểm soát"]
    P -->|Không| M{"Có source of truth xác thực?"}
    M -->|Có| D{"Khác desired ở field được quản lý?"}
    D -->|Không| N["Bỏ qua biến động hợp lệ / cập nhật thông tin"]
    D -->|Có| R["Preview reconcile hoặc cập nhật desired state"]
    M -->|Không| O["Tìm owner, audit, consumer, retention"]
    O --> T{"Ownership được xác minh?"}
    T -->|Có| H["Adopt / register external / retire theo policy"]
    T -->|Không| Q["Quarantine candidate + review"]
    S --> X["Verify effective policy + audit"]
    R --> X
    H --> X
    Q --> X
    X --> C["Cập nhật inventory, catalog, finding status"]
~~~

Bất kỳ nhánh nào có thể thay quyền truy cập hoặc tài nguyên đều phải tuân thủ authorization. Việc một hệ thống *có thể* tự động khắc phục không có nghĩa chính sách nội bộ *cho phép* nó thực hiện mọi thao tác.

## 14. Reconciliation tự động: điều kiện nào đủ an toàn?

**Auto-remediation** có giá trị với những drift lặp lại, dễ xác minh và có tác động giới hạn. Ví dụ, khôi phục một tag bắt buộc do platform quản lý hoặc áp lại một baseline network policy đã được kiểm chứng.

Trước khi bật tự sửa, cần định nghĩa:

1. **Field owner:** platform là nguồn desired state được xác thực.
2. **Desired revision:** cấu hình nguồn có version/approval còn hiệu lực.
3. **Observation quality:** dữ liệu hiện tại mới, không bị lỗi quyền hoặc partial scan.
4. **Conflict detection:** không có operation/migration/emergency override đang sửa cùng tài nguyên.
5. **Risk guardrail:** thao tác không xóa dữ liệu, không replace resource ngoài chính sách cho phép.
6. **Idempotency:** retry không tạo resource hoặc quyền trùng.
7. **Concurrency:** operation lock và state lock áp dụng theo scope.
8. **Verification:** sau thao tác phải kiểm tra trạng thái hiệu lực; lỗi có thể escalate.
9. **Rate limit và circuit breaker:** ngăn loop sửa đi sửa lại khi controller/actor khác không đồng ý.
10. **Audit và ownership:** ghi rõ cơ chế nào quyết định, áp dụng và xác minh.

### Ví dụ auto-reconcile có hạn chế

~~~text
remediate(finding):
    require(finding.category == "CONFIGURATION_DRIFT")
    require(finding.evidence.isFreshAndComplete)
    require(finding.resource.ownerVerified)
    require(finding.changedFieldsArePlatformOwned)
    require(noActiveConflictingOperation(finding.resource))
    require(noValidException(finding.resource, finding.fields))

    proposal = buildChangePreview(finding)
    if proposal.isDestructiveOrHighRisk:
        return requestApproval(proposal)

    if not policy.allowsAutomaticRepair(proposal):
        return manualReview(proposal)

    acquireOperationLock(finding.resource)
    try:
        revalidateResourceAndDesiredRevision(proposal)
        applyIdempotently(proposal)
        verifyEffectiveState()
        recordAuditAndCloseFinding()
    finally:
        releaseOperationLock()
~~~

Đây là pseudocode mô tả ý tưởng. Không thể dùng nguyên xi để thao tác trên một backend; cần state machine, retries, fencing, xử lý provider errors và kiểm soát thời điểm xảy ra lỗi.

### Tránh vòng lặp drift

Nếu HPA sửa replicas trong khi GitOps liên tục ép con số cố định, cả hai có thể “sửa đúng” theo nguồn riêng nhưng gây biến động vô ích. Giải pháp là **phân định field ownership**, không tăng tần suất reconcile vô hạn.

Nếu SRE đang dùng break-glass thay policy, IDP phải thấy exception/handover hợp lệ. Nếu exception hết hạn, cần quy trình rõ về việc khôi phục, thông báo và xử lý phụ thuộc; không tự chạy một thao tác nguy hiểm khi chưa xác minh được tình hình.

## 15. Adoption/import: đưa tài nguyên ngoài luồng vào quản lý

Một resource không có trong IaC state không thể trở thành tài nguyên do Terraform quản lý chỉ bằng việc thêm một dòng vào catalog.

### Trước khi adopt

Cần xác minh:

- Physical resource locator chính xác, chưa bị chiếm bởi state/controller khác.
- Owner, team, service, environment và người có quyền yêu cầu adoption.
- Dữ liệu đang lưu, retention, backup, RPO/RTO và consumer phụ thuộc.
- Quyền truy cập đang có, tình trạng compliance, encryption, region.
- Cấu hình IaC tương ứng có thể biểu diễn trạng thái hiện tại mà không buộc replace.
- Module, provider và state key dự kiến; isolation và permission boundary.
- Migration/transfer of ownership từ hệ thống cũ đã được chấp thuận.

### Một quy trình adoption an toàn

1. **Phát hiện:** scanner tạo resource discovery record có evidence.
2. **Xác minh:** owner và hệ thống đang quản lý resource được xác nhận.
3. **Lập kế hoạch:** tạo desired configuration phù hợp với tài nguyên hiện có và hợp đồng sản phẩm.
4. **Chặn xung đột:** dừng writer cũ hoặc chuyển quyền quản lý theo lịch kiểm soát.
5. **Import/adopt:** dùng cơ chế phù hợp với công cụ và phiên bản; Terraform có các cách import state resource khi được cấu hình đúng.
6. **Plan sau import:** kiểm tra diff, nhất là replace/delete, drift bảo mật, permission thay đổi và chi phí.
7. **Review/approval:** các thay đổi gây gián đoạn hoặc có dữ liệu phải tuân thủ chính sách.
8. **Verify:** quan sát resource và outputs; kiểm tra access bindings.
9. **Publish:** tạo logical resourceRef, liên kết owner/service/environment, version và runbook trong inventory/catalog.
10. **Gỡ quyền hệ thống cũ:** chỉ sau khi chuyển giao thành công và đã xác minh không có writer còn hoạt động.

### Điều cần tránh khi import

Import có thể gắn resource vật lý vào một địa chỉ IaC. Nó **không tự tạo chính sách bảo mật đúng**, không tự đưa tất cả thuộc tính resource vào config, và không tự chứng minh application không bị gián đoạn trong plan tiếp theo.

Cũng không nên dùng import để “nhận đại” tài nguyên của team khác chỉ vì ID hiện trong scan. Adoption phải là **thay đổi ownership được cấp quyền**.

### Nếu resource vẫn được hệ thống khác quản lý

Ví dụ một database legacy đang được nhóm data vận hành bằng quy trình riêng và IDP chỉ cần cho service khám phá/tạo connection. Giải pháp hợp lý có thể là tạo một **external-managed resource reference** với owner, SLA, policy và access binding. Không cần ép database vào state của IDP nếu việc đó làm xuất hiện hai controller tranh quyền.

## 16. Thu hồi tài nguyên lạ hoặc mồ côi: bảo toàn dữ liệu và phụ thuộc

Một tài nguyên có tag `environment=dev` không đương nhiên an toàn để xóa. Nó có thể chứa dữ liệu thử nghiệm không thể tái tạo, đang phục vụ công cụ nội bộ hoặc có retention bắt buộc.

### Các bước an toàn trước khi xóa

1. **Xác định resource và owner:** physical ID, logical ID nếu có, nguồn tạo và mức chắc chắn.
2. **Kiểm tra consumer:** network connections, workload bindings, storage clients, service catalog dependencies.
3. **Xác minh dữ liệu:** loại dữ liệu, retention, backup, legal hold, khả năng restore.
4. **Đánh giá tác động:** preview delete/replace, chi phí, downtime, blast radius.
5. **Phê duyệt:** owner/data owner/platform operator theo yêu cầu.
6. **Đặt cửa sổ thực hiện:** thông báo consumer, kế hoạch recovery, timeout.
7. **Thu hồi có thứ tự:** dừng quyền, phụ thuộc hoặc workload theo lifecycle; không cắt kết nối khi chưa có kế hoạch.
8. **Verify:** provider xác nhận resource đã xóa/giữ lại đúng; quyền, billing và inventory phản ánh kết quả.
9. **Audit/tombstone:** giữ lịch sử theo chính sách; ngăn ID cũ bị tái sử dụng trái phép.

**Retain** cũng là kết quả hợp lệ. Có thể xóa environment compute nhưng giữ object storage tới khi hết retention, chuyển owner rõ ràng và chặn workload cũ truy cập.

### Tài nguyên bị xóa ngoài luồng

Nếu scanner thấy resource đã biến mất trong provider nhưng IaC state vẫn nghĩ nó tồn tại, đây không phải “orphan cần cleanup” theo nghĩa resource còn chiếm chi phí; đó là **missing managed resource**. Cần đánh giá liệu nên tái tạo, restore dữ liệu hay cập nhật desired state. Tự tạo lại database trống có thể che mất sự cố mất dữ liệu.

## 17. Ví dụ xuyên suốt: bucket ngoài luồng và bucket bị mở public

Giả sử IDP có hai resource ở cloud account staging:

- `invoice-documents`: đã đăng ký với `service://billing/invoice-api`, do module IaC quản lý, contract yêu cầu private.
- `billing-export-temp`: được tạo qua console vào lúc thử nghiệm; không có inventory record.

Lần quét gần nhất cho kết quả:

| Resource | Inventory | Observed | Kết luận ban đầu |
|---|---|---|---|
| invoice-documents | Managed, private expected | Public access enabled | Security drift + policy violation |
| billing-export-temp | Không tìm thấy record | Private, có objects | Unmanaged candidate, owner unverified |

### Xử lý invoice-documents

1. Đối chiếu provider locator và desired revision đã được duyệt.
2. Xác nhận public access có thực sự hiệu lực từ các lớp policy không.
3. Tìm operation hoặc exception còn hiệu lực; nếu không có, coi đây là finding bảo mật nghiêm trọng.
4. Áp dụng quy trình bảo vệ phù hợp, có thể hạn chế truy cập khẩn cấp dưới quyền được cấp.
5. Tạo plan/operation đưa policy về contract `private`; tránh thay thế bucket hoặc xóa dữ liệu.
6. Verify quyền hiệu lực, audit nguyên nhân và đóng finding theo bằng chứng.

### Xử lý billing-export-temp

1. Dùng audit tạo resource để tìm principal và thời điểm, đối chiếu team/owner.
2. Kiểm tra object trong bucket, access grants, consumer, retention và chi phí.
3. Nếu team xác nhận đây là resource cần giữ, lựa chọn đăng ký external resource hoặc adopt vào IDP theo chính sách.
4. Nếu không còn cần, tạo preview retire/delete; xét backup và dữ liệu trước khi phê duyệt.
5. Nếu chưa tìm ra owner, để `OwnershipUnverified` và tiếp tục điều tra hoặc cách ly theo risk policy.
6. Cập nhật inventory, service catalog và audit sau kết quả cuối.

**Không nên dùng cùng một “Fix all”** để vừa khôi phục private access của bucket quan trọng vừa xóa bucket còn chứa dữ liệu chưa rõ owner.

## 18. Vận hành ở quy mô nhiều account, cluster và provider

Khi số lượng resource tăng, khó khăn chính không chỉ là viết một vòng quét mà là **độ bao phủ và độ tin cậy của dữ liệu**.

### Phạm vi quét

Nên quản lý một **coverage matrix**:

| Trục | Ví dụ | Tại sao cần |
|---|---|---|
| Account/project/subscription | Dev, staging, prod, shared | Ngăn bỏ sót ranh giới tổ chức |
| Region/zone | Những vùng được phép dùng | Tìm resource ở vùng không mong muốn |
| Provider/service type | Compute, object storage, IAM, DB, network | Các API liệt kê và policy khác nhau |
| Cluster/namespace | Cluster và namespace IDP hỗ trợ | Phân biệt workload do IDP quản lý và workload khác |
| Scan mode | Event, periodic, on-demand | Biết freshness và hành vi mất event |
| Permission coverage | Có quyền list/get/policy read? | Ngăn “không thấy” bị diễn giải là “không tồn tại” |
| Last success | Thời điểm quét đủ và không lỗi | Xác định finding đã stale |
| Ownership domain | Team, platform, legacy, external | Tránh adoption/cleanup sai phạm vi |

### Scaling discovery

- Dùng pagination và retry có backoff để xử lý provider rate limits.
- Giới hạn concurrency theo account/region và API quota.
- Có checkpoint để tiếp tục quét khi một phần bị lỗi.
- Lưu `lastSuccessfulScan`, `lastPartialScan`, số record và mã lỗi.
- Chống duplicate events và cập nhật phiên bản chỉ khi bằng chứng mới hơn.
- Đưa scan khó hoặc loại resource chưa hỗ trợ vào backlog capability với trạng thái rõ.
- Kiểm soát chi phí API discovery và telemetry của scanner.
- Không dùng credential cloud admin cấp phát resource cho tác vụ discovery read-only.

Một scan có thể cần **consistent snapshot logic** hoặc ít nhất cơ chế xử lý tài nguyên tạo/xóa trong lúc quét. Không tuyên bố inventory tại một thời điểm là chính xác tuyệt đối nếu mỗi API được gọi vào những thời điểm khác nhau.

### Cân bằng giữa phát hiện nhanh và cảnh báo nhiễu

Sự kiện mới tạo có thể xuất hiện trước khi workflow IDP kịp đăng ký resource. Do đó có thể đặt **grace period** hoặc liên kết với operation ID đang xử lý, nhưng cần ngoại lệ cho nguy cơ bảo mật khẩn cấp. Không trì hoãn cảnh báo mở public access chỉ vì “resource còn mới” nếu policy yêu cầu chặn ngay.

## 19. Trải nghiệm developer: finding phải dẫn tới hành động

Đối với developer, một cảnh báo `Drift detected` chung chung ít hữu ích. Portal nên trả lời được:

- Tài nguyên nào và service/environment nào bị ảnh hưởng?
- Sự khác nhau xảy ra ở field gì và vì sao field đó được kiểm soát?
- Bằng chứng từ khi nào, độ tin cậy bao nhiêu?
- Tác động đến chi phí, quyền, dữ liệu và khả năng sẵn sàng ra sao?
- Có operation hoặc ngoại lệ đang chờ không?
- Người dùng có quyền tự sửa không, hay phải nhờ platform/security?
- Sau khi khắc phục, điều kiện nào chứng minh resource đã trở lại trạng thái mong muốn?

### Ví dụ thông báo trên service page

> **Finding: Private access drift — invoice-documents**  
> Môi trường: staging · Owner: billing  
> Trạng thái mong muốn: chỉ cho truy cập riêng tư.  
> Quan sát gần nhất: policy public access đang mở; cần kiểm tra mức tiếp xúc hiệu lực.  
> Mức độ: High theo chính sách nội bộ minh họa.  
> Hành động: Xem diff đã lọc, xác minh operation/exception, yêu cầu khôi phục private access.  
> Bằng chứng: scan mới nhất cùng link audit có phân quyền.

Developer không cần xem raw IAM policy hoặc Terraform state để biết vấn đề. Nếu không có quyền sửa, UI phải cung cấp một **đường hỗ trợ rõ ràng** và ghi nhận finding để theo dõi.

### API phát hiện và trạng thái remediation

~~~http
GET /v1/services/invoice-api/findings?environment=staging

HTTP/1.1 200 OK
Content-Type: application/json

{
  "findings": [
    {
      "findingId": "finding-2026-1201-027",
      "category": "CONFIGURATION_DRIFT",
      "resourceRef": "storage://billing/invoice-api/staging/invoices",
      "fieldPath": "storage.publicAccess",
      "severity": "high",
      "phase": "Open",
      "lastObservedAt": "2026-12-01T08:32:00Z",
      "recommendedAction": "restore-private-access"
    }
  ]
}
~~~

API là **minh họa thiết kế**, không phải endpoint đang tồn tại. Cần có authorization cho cả danh sách finding và chi tiết audit. Một finding đã `Resolved` không có nghĩa sẽ không tái diễn; bộ phát hiện nên lưu `firstSeen`, `lastSeen`, `resolvedAt`, recurrence count và evidence.

## 20. Đo độ tin cậy của phát hiện và chất lượng platform

Chỉ đếm số lượng drift không đủ. Nhiều finding có thể phản ánh scanner tốt hơn, chứ chưa chắc hạ tầng xấu đi.

| Chỉ số | Định nghĩa gợi ý | Quyết định hỗ trợ |
|---|---|---|
| **Discovery coverage** | Tỷ lệ account/region/type trong phạm vi được quét thành công | Tìm vùng mù và quyền thiếu |
| **Inventory linkage coverage** | Tỷ lệ resource được quan sát có owner/management source xác thực | Giảm resource không rõ trách nhiệm |
| **Unmanaged resource count/age** | Số lượng và tuổi resource chưa có nguồn quản lý rõ | Ưu tiên điều tra legacy/shadow resources |
| **Drift detection latency p50/p95** | Từ thay đổi thực đến lúc finding được tạo | Cải thiện event pipeline/scan frequency |
| **False positive rate** | Tỷ lệ finding được xác định không phải sai lệch đáng xử lý | Điều chỉnh normalization/field ownership |
| **Critical policy exposure duration** | Thời gian trạng thái rủi ro còn tồn tại trước verify khắc phục | Giảm thời gian phơi nhiễm |
| **Time to acknowledge / resolve** | Từ finding mở đến nhận xử lý/verify hoàn tất | Tối ưu owner routing và runbook |
| **Recurrence rate** | Finding cùng nguyên nhân lặp lại sau khi sửa | Tìm tranh chấp controller hoặc quy trình ngoài luồng |
| **Auto-remediation success rate** | Tỷ lệ sửa tự động được verify và không phá policy | Đánh giá an toàn của automation |
| **Unverified ownership backlog** | Resource chưa xác định owner hoặc nguồn quản lý | Ưu tiên cleanup và cải thiện tagging/provisioning |
| **Catalog freshness** | Độ trễ inventory → catalog projection | Trải nghiệm developer và độ tin cậy hiển thị |
| **Developer satisfaction** | Mức dễ hiểu finding, tự xử lý, biết đường hỗ trợ | Cải tiến sản phẩm IDP |

### Định nghĩa mẫu

Nếu phạm vi bắt buộc có **20 account-region-type partitions**, scanner quét đủ và thành công 18 partitions, có thể báo **discovery coverage = 18/20 = 90%** theo định nghĩa này. Đây là ví dụ toán học; cần xác định trọng số và “thành công” trước khi dùng thực tế.

Mục tiêu như **95% sai lệch ở tài nguyên dev chuẩn được phát hiện trong 10 phút** chỉ là **SLO minh họa**, không phải tiêu chuẩn chung. Nên phân nhóm theo độ quan trọng, loại provider, khả năng nhận event và yêu cầu bảo mật.

### Ngăn tối ưu sai chỉ số

Nếu team đóng finding bằng cách bỏ field khỏi danh sách kiểm tra, số lượng cảnh báo giảm nhưng độ tin cậy không tăng. Vì thế nên theo dõi **coverage, false negatives được phát hiện qua audit, ngoại lệ, thời gian phơi nhiễm và kiểm chứng kết quả**, thay vì chỉ nhìn số ticket đã đóng.

## 21. Bài tập: thiết kế phát hiện và xử lý cho môi trường nhiều team

Một IDP quản lý ba environment:

- **checkout-api/prod** dùng database managed service và private API gateway.
- **report-worker/staging** dùng object storage và queue.
- **frontend-preview/dev** dùng container compute có TTL.

Scanner báo năm sự kiện:

1. Gateway production có rule mới cho phép CIDR truy cập rộng hơn policy.
2. Một object storage xuất hiện trong account staging với tag `owner=reporting`, nhưng không có inventory record.
3. HPA tăng `frontend-preview/dev` từ một lên ba replica trong khoảng min/max được duyệt.
4. Database production thiếu khỏi kết quả API một lần do scanner hết quyền ở region đó.
5. Một volume của environment đã xóa vẫn tồn tại, có snapshot và retention chưa hết hạn.

### Câu hỏi phân tích

1. Hãy gán taxonomy phù hợp cho từng sự kiện và giải thích tại sao không thể gọi cả năm là `CONFIGURATION_DRIFT`.
2. Sự kiện nào cần ưu tiên security triage? Bằng chứng nào xác nhận quyền thực sự được mở?
3. Tại sao tag `owner=reporting` chưa đủ để trao quyền xóa storage cho team reporting?
4. Nếu API scanner bị từ chối truy cập, `database missing` có được xem là bằng chứng resource đã bị xóa không?
5. HPA tăng replica trong giới hạn có cần auto-reconcile về một replica không?
6. Với volume còn retention, cần lưu những thông tin owner/data/lifecycle nào trước khi thu hồi?
7. Hãy đề xuất quy trình adopt storage nếu team xác nhận resource hợp lệ và muốn đưa vào managed IaC.
8. Mỗi finding cần API status, audit và số đo nào để developer theo dõi kết quả?

### Một hướng lời giải

| Sự kiện | Phân loại ban đầu | Hành động |
|---|---|---|
| Gateway prod mở rule | Security drift / policy violation | Xác minh effective policy, xem exception, bảo vệ theo quy trình, reconcile hoặc rollback có kiểm soát |
| Storage staging ngoài inventory | Unmanaged candidate / ownership unverified | Điều tra audit, owner, dữ liệu, quyền; adopt/register/retire |
| HPA scale 1 → 3 | Expected runtime variation nếu đúng contract | Theo dõi metrics, không ép replica về 1 |
| DB không hiện vì thiếu quyền scan | Unknown / coverage gap | Khắc phục quyền scanner, quét lại; không tuyên bố DB đã xóa |
| Volume sau xóa environment | Retained resource hoặc orphan candidate tùy dữ liệu | Kiểm tra retention, snapshot, consumer, owner; không xóa trước hạn |

Bài tập có thể mở rộng bằng cách đề xuất một bảng **findings** có trường `category`, `confidence`, `ownerRef`, `resourceRef`, `firstSeen`, `lastObservedAt`, `status` và `recommendedAction`. Một thiết kế tốt sẽ có **quy trình xác minh trước khi hành động**, đặc biệt với resource chứa dữ liệu và các thay đổi bảo mật.

## 22. Checklist nghiệm thu cho khả năng phát hiện resource và drift

- [ ] Service catalog và resource inventory có stable IDs, owner, environment, capability và lifecycle.
- [ ] Discovery bao quát những account/region/cluster/resource type được công bố hỗ trợ.
- [ ] Mỗi lần scan ghi rõ thời điểm, quyền, phạm vi, completeness và lỗi; thiếu dữ liệu không bị coi là an toàn.
- [ ] Kết hợp event-driven discovery và periodic scan/resync theo nhu cầu độ trễ.
- [ ] Physical locator được chuẩn hóa đủ scope; có xử lý rename, migration và resource ID conflict.
- [ ] Đối chiếu inventory với provider để tìm unmanaged, orphan candidate và resource missing.
- [ ] So sánh desired, IaC recorded, observed với nguồn và version đúng.
- [ ] Field ownership phân biệt platform-managed, developer-managed và system-generated.
- [ ] Autoscaling, controller status và biến động runtime hợp lệ không tạo false positive hàng loạt.
- [ ] Findings có category, evidence, freshness, confidence, severity, owner và trạng thái rõ.
- [ ] Resource ngoài luồng không tự được nhận owner/quyền chỉ vì tag hoặc tên.
- [ ] Có đường xử lý ownership conflict giữa IaC states/controllers khác nhau.
- [ ] Policy guardrails đọc được effective permission, public access, encryption và các điều kiện bắt buộc phù hợp.
- [ ] Approved exceptions có scope, người duyệt, hạn dùng và bằng chứng, tránh reconcile trái quy trình.
- [ ] Auto-remediation có giới hạn field, revalidation, concurrency, idempotency và verify.
- [ ] Resource chứa dữ liệu hoặc được dùng chung không bị tự xóa trước backup/retention/approval.
- [ ] Adoption/import có kiểm tra ownership và plan sau import; không tạo hai nguồn desired state.
- [ ] Resource đã xóa ở provider được đánh giá theo missing-resource recovery thay vì tạo database trống mù quáng.
- [ ] Reconciliation cập nhật inventory, catalog, status và audit sau khi verify.
- [ ] Portal/API/CLI/GitOps cung cấp finding có thể hành động và đường hỗ trợ phù hợp quyền.
- [ ] Có contract/integration/security tests cho scan thiếu quyền, duplicate event, stale snapshot, drift và adoption.
- [ ] Có failure-injection tests cho provider timeout, scanner outage, partial scan và state conflicts.
- [ ] Có dashboard cho coverage, detection latency, MTTR, recurrence, orphan backlog và developer satisfaction.
- [ ] Team platform sở hữu scanner/policy engine và runbook; owner tài nguyên chịu trách nhiệm theo hợp đồng công bố.

### Kết luận

**Phát hiện tài nguyên tạo bên ngoài hoặc sai lệch so với khai báo** giúp Internal Developer Platform duy trì tính nhất quán khi hạ tầng thực tế thay đổi qua cloud console, pipeline khác, autoscaler, controller và quá trình khôi phục sự cố. Chức năng này nối **quan sát tài nguyên thật** với **desired state, quyền sở hữu và chính sách của sản phẩm nội bộ**.

Một IDP trưởng thành phải phân biệt điều gì thực sự vi phạm với biến động runtime hợp lệ, công bố độ tin cậy của bằng chứng, xác định đúng owner và cung cấp hướng xử lý an toàn. Khi discovery, policy, IaC reconciliation, service catalog và kiểm toán phối hợp, developer có thể tự phục vụ tài nguyên mà vẫn biết điều gì đang được quản lý, điều gì sai lệch và làm sao đưa hệ thống trở lại trạng thái mong muốn.
