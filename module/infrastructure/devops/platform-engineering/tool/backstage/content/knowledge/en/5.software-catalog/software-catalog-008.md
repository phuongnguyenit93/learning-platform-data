# Phân biệt dữ liệu khai báo với relations hoặc status do hệ thống tạo

## Mục tiêu học tập

Sau bài học thuộc chương **Software Catalog**, bạn có thể:

1. Phân biệt dữ liệu do nhóm phát triển khai báo trong `catalog-info.yaml` với dữ liệu được Backstage bổ sung trong quá trình xử lý entity.
2. Giải thích vì sao `spec.owner`, `spec.system` và các tham chiếu khác có thể tạo ra `relations` trong entity trả về từ Catalog API.
3. Đọc các quan hệ có hướng như `ownedBy`, `partOf`, `dependsOn` cùng quan hệ ngược tương ứng.
4. Phân biệt `spec.lifecycle`, trạng thái xử lý Catalog, dấu hiệu orphan và sức khỏe runtime của service.
5. Xác định đúng nơi cần sửa khi owner, relation hoặc status hiển thị không như mong đợi.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog cung cấp mô hình chung để khám phá service, API, resource, system, domain và nhóm sở hữu. Để dùng Catalog chính xác, cần hiểu dữ liệu nào là hợp đồng do nhóm phần mềm khai báo, dữ liệu nào là kết quả xử lý và dữ liệu nào phản ánh trạng thái do hệ thống quản lý. Nếu nhầm các lớp này, nhóm có thể cố sửa `relations` trong file YAML, hiểu `lifecycle: production` là service đang khỏe, hoặc xóa nhầm entity chỉ vì một lần xử lý gặp lỗi.

## 1. Một entity có nhiều lớp dữ liệu

Một entity Backstage thường bắt đầu từ descriptor, ví dụ `catalog-info.yaml` trong repository. Descriptor khai báo danh tính, metadata và đặc tả của tài sản phần mềm. Catalog nạp descriptor, kiểm tra, chạy các processor, tạo quan hệ và kết hợp kết quả để phục vụ qua Catalog API.

```mermaid
flowchart TB
  SRC["Descriptor do nhóm quản lý<br/>catalog-info.yaml"] --> ING["Ingestion<br/>Location / Entity Provider"]
  ING --> RAW["Raw entity"]
  RAW --> PROC["Processing<br/>validation + processors"]
  PROC --> REL["Relations và processing errors"]
  PROC --> PROCENT["Processed entity"]
  REL --> STITCH["Stitching"]
  PROCENT --> STITCH
  STITCH --> FINAL["Final entity"]
  FINAL --> API["Catalog API"]
  API --> UI["Catalog UI / plugin"]
  RUNTIME["Git / CI/CD / Kubernetes / Monitoring"] --> PLUGIN["Plugin truy vấn dữ liệu động"]
  UI --> PLUGIN
```

Có thể phân loại thông tin theo ba lớp:

| Lớp | Ví dụ | Ai chịu trách nhiệm? |
| --- | --- | --- |
| **Dữ liệu khai báo** | `metadata.name`, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.dependsOn` | Nhóm sở hữu descriptor hoặc nguồn dữ liệu có thẩm quyền |
| **Dữ liệu Catalog tạo hoặc tổng hợp** | `relations`, metadata quản lý location, dấu hiệu orphan, processing status/errors | Catalog backend, entity providers và processors |
| **Trạng thái vận hành từ hệ thống ngoài** | Pipeline đang chạy, deployment, pod health, error rate, alert | CI/CD, Kubernetes và nền tảng observability; thường được plugin truy vấn |

Một entity đọc từ Catalog API có thể chứa cả trường khai báo lẫn trường được xử lý. Vì thế không nên nhìn một JSON response rồi giả định mọi trường trong đó đều được viết trong `catalog-info.yaml`.

## 2. Dữ liệu khai báo trong descriptor

Descriptor thể hiện những thông tin mà nhóm muốn công bố và duy trì. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: default
  title: Invoice API
  description: Dịch vụ phát hành và tra cứu hóa đơn
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: example-org/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
  providesApis:
    - invoice-api
  consumesApis:
    - customer-api
  dependsOn:
    - resource:default/invoice-db
```

Các trường có ý nghĩa khác nhau:

- `apiVersion` và `kind` xác định phiên bản mô hình và loại entity.
- `metadata.name` cùng `metadata.namespace` tạo định danh entity. Namespace thường mặc định là `default` nếu không khai báo; dùng ref đầy đủ giúp dễ đọc và tránh nhầm khi có nhiều namespace.
- `title`, `description`, `tags` hỗ trợ con người tìm kiếm và hiểu tài sản.
- `annotations` cung cấp khóa tích hợp hoặc chỉ dẫn cho plugin, chẳng hạn vị trí tài liệu và định danh repository. Một số annotation do tác giả khai báo; một số annotation khác do Catalog quản lý.
- `spec.type` phân loại component theo quy ước của tổ chức.
- `spec.lifecycle` mô tả giai đoạn vòng đời đã khai báo, ví dụ `experimental`, `production` hoặc `deprecated`.
- `spec.owner` tham chiếu User hoặc Group chịu trách nhiệm chính.
- `spec.system`, `providesApis`, `consumesApis` và `dependsOn` khai báo các liên kết ngữ nghĩa giữa những entity.

Các giá trị trong `spec` là dữ liệu đầu vào để Catalog diễn giải. Chúng không phải lúc nào cũng là dữ liệu cuối cùng mà frontend hiển thị. Đặc biệt, khai báo một tham chiếu không tự tạo ra entity đích; Group, API, System hoặc Resource được tham chiếu cần tồn tại trong Catalog với entity ref phù hợp.

### Phân biệt field, annotation và relation

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| `spec.owner` | Khai báo entity chịu trách nhiệm | `group:default/team-billing` |
| `metadata.annotations` | Cung cấp metadata dạng key/value cho tích hợp | `backstage.io/techdocs-ref: dir:.` |
| `relations` | Mô tả quan hệ đã được Catalog xử lý giữa hai entity | `ownedBy` trỏ tới `group:default/team-billing` |

`spec.owner` là khai báo nguồn. `relations` là biểu diễn quan hệ được xử lý từ khai báo đó. Hai trường liên quan nhưng không thay thế nhau.

## 3. Relations được tạo như thế nào?

Relations là các cạnh có hướng trong đồ thị Software Catalog. Mỗi relation có:

- **Source:** entity đang được đọc, tức entity giữ relation.
- **Type:** loại quan hệ từ source đến target.
- **Target:** entity được tham chiếu, thể hiện bằng `targetRef`.

Ví dụ, khi component khai báo `spec.owner: group:default/team-billing`, processor có thể tạo relation `ownedBy` từ component tới group. Khi đọc entity Group, Catalog có thể thể hiện quan hệ ngược `ownerOf` trỏ về component.

Các quan hệ chuẩn thường được tạo từ những trường khai báo sau:

| Trường nguồn | Relation từ entity khai báo | Relation ngược ở entity đích |
| --- | --- | --- |
| `spec.owner` | `ownedBy` | `ownerOf` |
| `spec.system` | `partOf` | `hasPart` |
| `spec.domain` hoặc `spec.subdomainOf` tùy loại entity | `partOf` | `hasPart` |
| `spec.providesApis` | `providesApi` | `apiProvidedBy` |
| `spec.consumesApis` | `consumesApi` | `apiConsumedBy` |
| `spec.dependsOn` | `dependsOn` | `dependencyOf` |
| `spec.memberOf` | `memberOf` | `hasMember` |
| `spec.parent` / `spec.children` | `childOf` / `parentOf` | Quan hệ ngược tương ứng |

Đây là những quan hệ well-known phổ biến; cách tạo cụ thể phụ thuộc `kind`, processor và schema của entity. Không nên áp dụng một trường `spec` cho mọi loại entity nếu descriptor format không hỗ trợ trường đó.

### Ví dụ đầu ra đã xử lý

Từ descriptor của `invoice-api`, entity cuối cùng được Catalog API trả về có thể chứa một phần dữ liệu tương tự:

```json
{
  "kind": "Component",
  "metadata": {
    "name": "invoice-api",
    "namespace": "default",
    "title": "Invoice API",
    "annotations": {
      "backstage.io/techdocs-ref": "dir:.",
      "backstage.io/managed-by-location": "url:https://github.com/example-org/invoice-api/blob/main/catalog-info.yaml"
    }
  },
  "spec": {
    "type": "service",
    "lifecycle": "production",
    "owner": "group:default/team-billing",
    "system": "billing"
  },
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-billing"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/billing"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/invoice-api"
    },
    {
      "type": "consumesApi",
      "targetRef": "api:default/customer-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/invoice-db"
    }
  ]
}
```

Đây là response minh họa để giải thích sự khác biệt giữa `spec` và `relations`, không phải JSON phải chép vào descriptor. `relations` là danh sách chỉ đọc trong entity được lấy từ Catalog API. Quan hệ ngược được biểu diễn trên entity đầu bên kia khi quan hệ đó được tạo.

### Quan hệ có hướng

Đọc relation từ đúng góc nhìn của entity:

```mermaid
flowchart LR
  C["Component<br/>invoice-api"] -->|"ownedBy"| G["Group<br/>team-billing"]
  G -->|"ownerOf"| C
  C -->|"partOf"| S["System<br/>billing"]
  S -->|"hasPart"| C
  C -->|"dependsOn"| R["Resource<br/>invoice-db"]
  R -->|"dependencyOf"| C
  C -->|"providesApi"| A["API<br/>invoice-api"]
  A -->|"apiProvidedBy"| C
```

`ownedBy` và `ownerOf` không phải hai cách viết tùy ý của cùng một chiều. Khi truy vấn component, `ownedBy` chỉ tới Group; khi truy vấn Group, `ownerOf` chỉ tới component. Điều tương tự áp dụng cho các cặp quan hệ ngược khác.

Một relation cũng không đồng nghĩa với việc hệ thống đích đã hoạt động. `dependsOn` cho biết quan hệ phụ thuộc được mô hình hóa; nó không chứng minh database đang reachable. `providesApi` cho biết component cung cấp API theo mô hình Catalog; nó không chứng minh endpoint hiện trả HTTP 200.

## 4. Relations không phải field để tác giả tự duy trì

Không nên thêm `relations` vào `catalog-info.yaml` như thể đây là dữ liệu nguồn thông thường. Descriptor khai báo quan hệ bằng các trường `spec` có ý nghĩa phù hợp; processor diễn giải chúng và Catalog lưu relation đã xử lý.

Ví dụ đúng ở descriptor:

```yaml
spec:
  owner: group:default/team-billing
  system: system:default/billing
  dependsOn:
    - resource:default/invoice-db
```

Sau processing, Catalog tạo `ownedBy`, `partOf` và `dependsOn` trên entity tương ứng, cùng quan hệ ngược trên các entity đích.

Nếu quan hệ hiển thị sai, hãy kiểm tra:

1. Field `spec` nào là nguồn tạo relation đó?
2. Entity ref có đúng `kind`, `namespace` và `name` không?
3. Entity đích đã được đăng ký và xử lý trong Catalog chưa?
4. Có processor tùy chỉnh nào thay đổi hoặc phát sinh relation không?
5. Entity cuối cùng trong Catalog API đang trả relation gì?

Nếu tổ chức cần một quan hệ riêng không được mô hình chuẩn hỗ trợ, hãy xem xét custom entity processor hoặc cơ chế mở rộng Catalog theo phiên bản đang dùng. Cần định nghĩa rõ ngữ nghĩa, chiều quan hệ, entity kind hợp lệ và cách plugin tiêu thụ. Không chỉnh trực tiếp database Catalog để ép một relation xuất hiện.

## 5. Metadata do Catalog quản lý

Một số metadata trong final entity được Catalog thêm vào để hỗ trợ quản trị nguồn gốc và vòng đời entity. Chúng không phải dữ liệu mà nhóm ứng dụng nên tự đặt tùy ý.

| Metadata/annotation | Vai trò | Cách xử lý |
| --- | --- | --- |
| `metadata.uid` | Định danh nội bộ của entity trong Catalog | Để Catalog quản lý |
| `metadata.etag` | Dấu phiên bản dùng trong API và đồng bộ | Để Catalog quản lý |
| `backstage.io/managed-by-location` | Location trực tiếp quản lý/nạp entity | Kiểm tra nguồn đăng ký khi cần truy vết |
| `backstage.io/managed-by-origin-location` | Location gốc dẫn đến entity trong luồng đăng ký | Dùng để hiểu nguồn gốc |
| `backstage.io/orphan` | Đánh dấu entity đã mất các liên kết quản lý từ nguồn cha | Điều tra quan hệ nguồn và chính sách orphan |

`backstage.io/source-location` và `backstage.io/techdocs-ref` là ví dụ annotation phục vụ điều hướng/tích hợp có thể được khai báo trong descriptor. Chúng khác với annotation `managed-by-*` do Catalog quản lý.

Không nên tự gán `metadata.uid`, `etag`, `managed-by-location` hoặc `backstage.io/orphan` trong file descriptor để làm thay đổi trạng thái Catalog. Nếu cần đổi nơi quản lý entity, hãy thực hiện qua quy trình đăng ký location/provider và kiểm tra nguồn dữ liệu.

## 6. Phân biệt lifecycle, processing status, orphan và runtime health

Từ “status” có thể chỉ nhiều ý nghĩa. Khi đọc trang entity, cần xác định status đang nói về lớp nào.

| Khái niệm | Nguồn | Nó trả lời câu hỏi nào? | Có thể dùng để kết luận service đang khỏe? |
| --- | --- | --- | --- |
| `spec.lifecycle` | Descriptor hoặc nguồn khai báo | Service đang ở giai đoạn nào trong vòng đời sản phẩm? | Không |
| Catalog processing status/errors | Catalog backend | Entity có được nạp và xử lý thành công không? | Không |
| `backstage.io/orphan` | Catalog stitching | Entity còn được nguồn cha giữ trong đồ thị quản lý không? | Không |
| Runtime health / deployment status | Kubernetes, CI/CD, monitoring hoặc plugin | Ứng dụng, pipeline hoặc workload hiện hoạt động thế nào? | Có thể, trong phạm vi tín hiệu và thời điểm đo |

### 6.1 `spec.lifecycle` là phân loại do chủ sở hữu khai báo

Ví dụ:

```yaml
spec:
  lifecycle: production
```

Giá trị `production` mô tả component đã được đưa vào giai đoạn production và được duy trì theo quy ước của tổ chức. Nó không phải kết quả health check. Một service có thể có `lifecycle: production` trong khi deployment đang lỗi, database mất kết nối hoặc tỷ lệ lỗi tăng cao.

Ngược lại, một component có `lifecycle: experimental` vẫn có thể chạy ổn định trong môi trường thử nghiệm. Lifecycle hỗ trợ phân loại và quản trị vòng đời, không thay thế metric hay trạng thái triển khai.

### 6.2 Processing status phản ánh chu trình Catalog

Catalog ingest và xử lý entity bất đồng bộ. Khi descriptor không đọc được, YAML không hợp lệ, reference hoặc processor gặp lỗi, Catalog có thể ghi nhận processing error. Với nhiều loại lỗi, final entity có thể chứa trường `status` để mô tả vấn đề; giao diện có thể hiển thị lỗi qua component như `EntityProcessingErrorsPanel`.

Một điểm quan trọng: nếu lần processing mới thất bại, Catalog có thể giữ phiên bản final entity gần nhất đã xử lý thành công thay vì thay thế nó bằng một phiên bản lỗi. Vì vậy trang entity vẫn có thể mở được và hiển thị dữ liệu cũ trong khi trạng thái processing báo lỗi. “Entity còn xuất hiện” không đồng nghĩa “dữ liệu vừa được cập nhật thành công”.

Khi điều tra, kiểm tra processing status/error, event/log của backend và thời điểm entity được cập nhật. Không tự suy ra processing thành công chỉ từ việc Catalog API trả về một entity.

### 6.3 Orphan là trạng thái quan hệ quản lý

Trong quá trình xử lý, Catalog theo dõi các liên kết nội bộ từ entity cha đến entity con mà processor phát ra. Nếu một entity con không còn được bất kỳ nguồn cha nào giữ lại, nó có thể trở thành orphan. Stitching sẽ thêm annotation:

```yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
```

Annotation này do Catalog thêm, không nên khai báo thủ công. Orphan không nhất thiết có nghĩa file bị xóa hoặc service đã ngừng chạy. Nó cho biết entity đã mất đường quản lý từ nguồn cha trong đồ thị Catalog và cần được xem xét.

Theo tài liệu Backstage, entity orphan có thể được giữ lại để xử lý hoặc tự động xóa theo cấu hình `catalog.orphanStrategy`; hành vi mặc định và cấu hình thực tế cần được kiểm tra theo phiên bản triển khai. Khi một entity bị orphan ngoài dự kiến, hãy tìm location cha, danh sách `targets`, provider hoặc processor đã từng phát ra entity đó.

### 6.4 Runtime health thuộc hệ thống vận hành

Trạng thái pipeline, deployment, pod, error rate và latency thường thay đổi nhanh. Chúng nên đến từ CI/CD, Kubernetes hoặc hệ thống observability qua plugin/backend integration. Catalog có thể giữ các định danh ổn định để plugin biết cần truy vấn tài nguyên nào.

Ví dụ, annotation định danh workload có thể giúp plugin tìm namespace và deployment. Plugin sau đó gọi hệ thống runtime với quyền phù hợp và hiển thị thời điểm lấy dữ liệu. Không nên ghi một giá trị `status: healthy` thủ công vào descriptor để thay thế health check.

## 7. Ví dụ xử lý một thay đổi owner

Giả sử `invoice-api` được bàn giao từ `team-billing` sang `team-finance`. Descriptor là nguồn khai báo owner:

```yaml
spec:
  owner: group:default/team-finance
```

Luồng dự kiến:

1. Nhóm quản trị tổ chức bảo đảm `group:default/team-finance` tồn tại trong Catalog, thường thông qua provider đồng bộ IdP.
2. Chủ service tạo pull request cập nhật `spec.owner` trong repository.
3. Reviewer xác nhận việc chuyển giao và merge thay đổi.
4. Catalog phát hiện thay đổi, ingest và chạy processors.
5. Processor tạo relation `ownedBy` tới `team-finance`; quan hệ ngược `ownerOf` xuất hiện trên Group tương ứng.
6. Catalog stitching cập nhật final entity và API trả dữ liệu mới sau chu trình xử lý.
7. Người dùng kiểm tra trang component và trang Group để xác nhận hai chiều quan hệ.

Nếu entity Group chưa tồn tại hoặc ref sai namespace, quan hệ có thể không trỏ đến entity mà người dùng mong đợi. Cần kiểm tra cả khai báo owner và entity đích.

**Đổi `spec.owner` không tự cấp quyền repository, quyền deploy hay quyền truy cập Kubernetes.** Quyền thực tế cần được thay đổi trong Git provider, CI/CD, cloud hoặc hệ thống identity theo quy trình riêng.

## 8. Xử lý các tình huống thường gặp

| Triệu chứng | Lớp cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `spec.owner` đúng nhưng trang không hiện owner như mong đợi | Entity ref và relation | Kiểm tra Group/User đích, namespace và processing error |
| Component có `dependsOn` nhưng đồ thị không hiện dependency | Descriptor, processor và entity đích | Kiểm tra cú pháp ref, kind được hỗ trợ và final entity |
| Group không liệt kê component dù component khai báo owner | Quan hệ ngược và processing | Đọc entity Group từ Catalog API, kiểm tra `ownerOf` |
| Lifecycle là `production` nhưng service đang down | Runtime integration | Kiểm tra CI/CD, Kubernetes, monitoring; lifecycle không phải health |
| Entity có `backstage.io/orphan: 'true'` | Nguồn cha/provider/processor | Tìm nơi từng phát ra entity và xác nhận có nên đăng ký lại hay xóa |
| Entity vẫn hiển thị nhưng có processing error | Processing status | Kiểm tra lỗi ingest/processor, nguồn Git và phiên bản final gần nhất |
| Relation vẫn trỏ tới owner cũ sau khi merge PR | Ingestion và processing delay | Kiểm tra lần đồng bộ gần nhất, event/log và entity API |

### Quy trình điều tra theo lớp

```mermaid
flowchart TD
  START["Thông tin trên trang entity không đúng"] --> SOURCE["Kiểm tra descriptor / nguồn có thẩm quyền"]
  SOURCE --> VALID{"Dữ liệu khai báo đúng?"}
  VALID -- "Không" --> FIX["Sửa nguồn và review"]
  VALID -- "Có" --> PROC["Kiểm tra ingestion, processors và processing errors"]
  PROC --> ERR{"Có lỗi hoặc chưa xử lý?"}
  ERR -- "Có" --> REPAIR["Sửa nguồn/provider/processor; chờ xử lý lại"]
  ERR -- "Không" --> REL["Đọc final entity và relations qua Catalog API"]
  REL --> EXPECT{"Relations đúng?"}
  EXPECT -- "Không" --> REF["Kiểm tra entity ref, kind, namespace và custom processor"]
  EXPECT -- "Có" --> RUNTIME["Nếu cần health, truy vấn CI/CD / runtime / monitoring"]
  FIX --> PROC
  REPAIR --> REL
  REF --> PROC
```

Quy trình này giữ việc sửa chữa ở đúng nơi chịu trách nhiệm: metadata nguồn được sửa trong nguồn; lỗi đồng bộ được xử lý ở provider/processor; runtime health được lấy từ hệ thống vận hành.

## 9. Kiểm tra entity bằng Catalog API

Khi debug, hãy đọc entity cuối cùng qua Catalog API hoặc giao diện developer portal. API thường được dùng qua endpoint dạng `/api/catalog/entities/by-name/{kind}/{namespace}/{name}`; đường dẫn và quyền truy cập có thể khác theo cấu hình triển khai.

Khi đọc response, tập trung vào:

- `metadata.name` và `metadata.namespace`: entity có đúng định danh không?
- `metadata.annotations`: annotation nào do descriptor khai báo, annotation nào do Catalog quản lý?
- `spec`: các trường nguồn như `owner`, `lifecycle`, `system`, `dependsOn` có đúng không?
- `relations`: Catalog đã tạo quan hệ nào và `targetRef` đang trỏ tới đâu?
- `status`: có processing error hoặc cảnh báo nào không?

Ví dụ truy vấn kiểm tra owner và relation:

```bash
curl -H "Authorization: Bearer $CATALOG_TOKEN" \
  "https://portal.example.com/api/catalog/entities/by-name/component/default/invoice-api"
```

Đây là ví dụ minh họa; API base URL, authentication và quyền đọc Catalog phụ thuộc môi trường. Không đưa token thật vào shell history hoặc tài liệu.

Có thể kiểm tra entity đích bằng cách truy vấn `group/default/team-billing`, `system/default/billing` hoặc resource tương ứng. Khi quan hệ có `targetRef` nhưng entity đích không được tìm thấy, hãy kiểm tra quá trình đăng ký và đồng bộ entity đó.

## 10. Nguyên tắc thiết kế dữ liệu Catalog

1. **Giữ descriptor là hợp đồng khai báo:** chỉ đưa dữ liệu có chủ quản và có quy trình cập nhật rõ ràng vào nguồn.
2. **Dùng trường `spec` đúng ngữ nghĩa:** `owner` cho trách nhiệm, `lifecycle` cho vòng đời, `dependsOn` cho phụ thuộc; không dùng một trường để biểu diễn nhiều ý nghĩa.
3. **Để Catalog tạo relations:** khai báo reference ở nguồn và để processor/stitching tạo đồ thị.
4. **Không tự ghi metadata quản lý:** UID, ETag, managed-by và orphan marker do Catalog quản lý.
5. **Tách processing status khỏi runtime health:** xử lý Catalog lỗi không chứng minh ứng dụng lỗi; processing thành công cũng không chứng minh ứng dụng khỏe.
6. **Sử dụng plugin cho dữ liệu biến động nhanh:** pipeline, deployment và metric cần được truy vấn từ hệ thống có thẩm quyền.
7. **Theo dõi độ mới:** biết lần đồng bộ và lần lấy dữ liệu gần nhất để người dùng hiểu giá trị đang xem.
8. **Không dùng owner để cấp quyền ngầm:** authorization phải được kiểm tra ở backend và hệ thống đích.

## 11. Bài thực hành

**Bối cảnh:** nhóm Billing có `invoice-api`, API `invoice-api`, API `customer-api`, Group `team-billing`, System `billing` và Resource `invoice-db`. Bạn cần mô hình hóa quan hệ và giải thích những gì Backstage tự tạo.

**Yêu cầu:**

1. Viết descriptor cho Component `invoice-api` với `owner`, `system`, `providesApis`, `consumesApis`, `dependsOn` và `lifecycle`.
2. Viết descriptor tối thiểu cho các entity Group, System, API và Resource được tham chiếu để các `targetRef` có entity tương ứng.
3. Liệt kê relations mà bạn kỳ vọng ở Component và quan hệ ngược trên Group, System, API, Resource.
4. Giải thích vì sao `lifecycle: production` không thể dùng làm bằng chứng deployment khỏe.
5. Mô tả cách điều tra nếu Catalog hiển thị processing error hoặc annotation `backstage.io/orphan`.

**Tiêu chí hoàn thành:** người học phân biệt được trường khai báo với relation đã xử lý; giải thích được chiều relation và `targetRef`; không ghi relations/orphan marker vào descriptor; biết nơi xem processing errors và nơi lấy runtime health.

## 12. Câu hỏi tự kiểm tra

1. Vì sao `spec.owner` và relation `ownedBy` liên quan nhưng không phải cùng một trường?
2. Khi `invoice-api` khai báo `spec.dependsOn`, Catalog xử lý dữ liệu đó như thế nào?
3. `ownerOf` xuất hiện ở entity nào khi component có `ownedBy` tới Group?
4. `spec.lifecycle: production` có thể xác nhận deployment hiện tại thành công không? Vì sao?
5. Annotation `backstage.io/orphan` được tạo khi nào và nên được xử lý ra sao?
6. Vì sao entity có thể vẫn xuất hiện trên trang dù lần processing gần nhất gặp lỗi?
7. Nếu muốn bổ sung một loại relation nội bộ, cần mở rộng ở lớp nào?

**Gợi ý:** `spec` là dữ liệu nguồn; processor phát relation; quan hệ ngược thể hiện từ entity đích; lifecycle là phân loại vòng đời; orphan được stitching đánh dấu khi entity mất các liên kết quản lý; Catalog có thể giữ final entity thành công gần nhất khi lần xử lý mới lỗi; relation tùy chỉnh cần cơ chế processor/mô hình được hỗ trợ.

## Tài liệu tham khảo

- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — các trường khai báo, quan hệ và phần chỉ đọc của entity.
- [Backstage – Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/) — ngữ nghĩa và chiều của các relation chuẩn.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, errors, stitching và orphaning.
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — annotation do Catalog quản lý và annotation tích hợp.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — đọc entity cuối cùng từ Catalog API.

Ví dụ trong bài mô tả mô hình Catalog phổ biến. Hành vi của processor, provider, orphan cleanup, API và plugin tùy chỉnh cần được đối chiếu với phiên bản Backstage cùng cấu hình thực tế của tổ chức.
