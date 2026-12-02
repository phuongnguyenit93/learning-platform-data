# Đối chiếu Catalog với nguồn chuẩn và kiểm tra chất lượng dữ liệu

## 1. Vì sao cần đối chiếu Software Catalog?

Software Catalog chỉ hữu ích khi thông tin trong đó phản ánh đúng những gì các nhóm đang phát triển và vận hành. Một Component có thể xuất hiện trong Catalog nhưng owner đã đổi; System có thể bị đổi tên; repository đã bị lưu trữ nhưng entity vẫn còn; một API reference có thể trỏ tới entity không tồn tại. Nếu không kiểm tra, developer portal sẽ dần trở thành một danh bạ cũ, khiến người dùng liên hệ sai nhóm, dựa vào dependency sai hoặc đọc nhầm tài liệu.

Trong module **DEVOPS_BACKSTAGE**, Catalog liên kết metadata sở hữu với Software Templates, TechDocs và các tích hợp DevOps. Vì vậy, chất lượng Catalog ảnh hưởng trực tiếp tới trải nghiệm tự phục vụ: template cần tạo owner hợp lệ, trang Component cần chỉ đúng repository và tài liệu, còn plugin CI/CD cần gắn trạng thái vào đúng entity.

Để duy trì chất lượng, nhóm platform cần làm hai việc liên tục:

- **Đối chiếu với nguồn chuẩn (source of truth):** xác định hệ thống nào có quyền quyết định giá trị của từng trường metadata và kiểm tra Catalog có phản ánh đúng nguồn đó không.
- **Kiểm tra chất lượng dữ liệu:** xác minh entity có cấu trúc hợp lệ, định danh duy nhất, owner và quan hệ có thể phân giải, thông tin đủ dùng và còn mới.

Catalog không nên được xem là nơi chỉnh sửa tùy tiện mọi dữ liệu. Nó là điểm tập hợp và cung cấp một góc nhìn thống nhất từ các nguồn được quản lý. Khi phát hiện sai lệch, cần sửa ở nguồn có thẩm quyền rồi để Catalog ingest lại theo cơ chế tương ứng.

## 2. Xác định source of truth cho từng loại dữ liệu

Source of truth là nơi được tổ chức công nhận có thẩm quyền đối với một thông tin. Không nhất thiết toàn bộ metadata của một entity phải đến từ cùng một hệ thống. Ví dụ, repository có thể là nguồn chuẩn cho `metadata.name`, `spec.type` và `spec.lifecycle`; hệ thống IAM là nguồn chuẩn cho danh sách User/Group; CMDB hoặc cloud inventory là nguồn chuẩn cho một số Resource; hệ thống CI/CD là nguồn chuẩn cho trạng thái build/deployment.

| Dữ liệu | Nguồn chuẩn có thể chọn | Cách Catalog nhận dữ liệu |
| --- | --- | --- |
| Component metadata, mô tả, type, lifecycle | `catalog-info.yaml` trong repository của service | Location, discovery hoặc provider phù hợp |
| Owner, User, Group, membership | Identity directory hoặc repository quản trị tổ chức | Entity provider hoặc descriptor được quản lý tập trung |
| Domain và System | Repository platform catalog hoặc hệ thống architecture registry | Static location, provider hoặc descriptor |
| API contract | Repository chứa OpenAPI/AsyncAPI definition | API entity và URL/source reference |
| Resource cloud, database, queue | CMDB, cloud inventory hoặc hệ thống hạ tầng | Entity provider tích hợp nguồn đó |
| Build/deployment status | CI/CD hoặc deployment platform | Plugin/backend integration; thường là dữ liệu động ngoài entity descriptor |
| Tài liệu kỹ thuật | Source repository hoặc tài liệu đã publish | TechDocs và metadata tham chiếu |

Đối với mỗi trường, hãy ghi rõ **ai sở hữu, ai được sửa, ai đồng bộ và tần suất cập nhật**. Nếu cả `catalog-info.yaml`, một provider và thao tác chỉnh sửa thủ công đều cùng cố gắng quyết định `spec.owner`, nhóm sẽ khó biết giá trị nào phải thắng khi có xung đột.

Một ma trận ownership đơn giản có thể được thống nhất như sau:

| Trường | Owner dữ liệu | Nguồn chuẩn | Hành động khi lệch |
| --- | --- | --- | --- |
| `metadata.name` | Nhóm service | Repository service | Sửa descriptor hoặc quy trình rename |
| `spec.owner` | Nhóm service và platform governance | Repository hoặc directory theo quy ước tổ chức | Sửa ở nguồn được chỉ định, xác nhận Group/User tồn tại |
| `spec.lifecycle` | Nhóm service | Repository service hoặc release governance | Cập nhật lifecycle theo vòng đời thực tế |
| Group membership | Nhóm IAM/HR | Identity directory | Đồng bộ lại bằng provider |
| Deployment status | Nhóm vận hành | CI/CD hoặc deployment platform | Refresh dữ liệu qua integration |

Không có một ma trận đúng cho mọi công ty. Điều quan trọng là không để hai nguồn cùng có quyền ghi một trường mà không có quy tắc ưu tiên rõ ràng.

## 3. Hiểu Catalog như một góc nhìn được tạo từ nguồn dữ liệu

Với phần lớn triển khai Backstage, entity được đưa vào Catalog từ descriptor, location hoặc entity provider. Catalog đọc, validate, xử lý, làm giàu metadata và tạo các relation để frontend có thể tìm kiếm và duyệt đồ thị phần mềm.

```mermaid
flowchart LR
    G[Git repositories<br/>catalog-info.yaml] --> I[Catalog ingestion]
    D[Identity directory] --> P[Entity provider]
    C[Cloud / CMDB] --> P
    I --> S[Catalog processing<br/>validate / process / stitch]
    P --> S
    S --> DB[(Catalog database)]
    DB --> UI[Software Catalog UI / API]
    CI[CI/CD platform] --> X[Operational plugin API]
    X --> UI
```

Catalog database lưu góc nhìn đã được xử lý để truy vấn nhanh. Các relation như `ownedBy`, `partOf`, `dependsOn`, `providesApi` được hình thành từ thông tin entity và quá trình stitching. Trạng thái deployment hoặc lần chạy pipeline thường đến từ hệ thống vận hành qua plugin, không nên coi Catalog entity là bản ghi realtime của mọi chỉ số runtime.

Điều này dẫn tới một nguyên tắc: **đừng sửa trực tiếp dữ liệu đã được Catalog xử lý để chữa sai lệch có nguồn gốc từ upstream**. Hãy sửa descriptor, provider hoặc hệ thống có thẩm quyền, sau đó kích hoạt/đợi ingestion và xác minh kết quả. Nếu sửa ở một nơi chỉ là bản chiếu, lần đồng bộ sau có thể ghi đè thay đổi hoặc làm sai lệch quay lại.

## 4. Hai mô hình ingest chính: Locations và Entity Providers

Backstage có nhiều cơ chế đưa entity vào Catalog. Hai nhóm thường gặp có vòng đời khác nhau:

| Cơ chế | Cách hoạt động | Phù hợp với |
| --- | --- | --- |
| Catalog locations | Đăng ký URL/file hoặc `Location` entity để Catalog đọc descriptor | `catalog-info.yaml` trong Git, metadata do nhóm service quản lý |
| Entity providers | Plugin/provider phát hiện dữ liệu từ hệ thống ngoài rồi gửi các mutation entity cho Catalog | Identity directory, cloud inventory, discovery theo organization hoặc API nguồn |

### Locations và vòng đời descriptor

Một location chỉ ra nơi Catalog đọc descriptor. Ví dụ `catalog-info.yaml` nằm trong repository service; Catalog xử lý entity từ location đó. Khi nguồn thay đổi, Catalog refresh để đọc nội dung mới. Khi location bị gỡ, các entity chỉ còn phụ thuộc vào location đó có thể trở thành orphan; cần kiểm tra và xử lý theo chính sách lifecycle của tổ chức.

### Entity Providers và quyền sở hữu tập entity

Entity Provider phù hợp khi một hệ thống ngoài là nguồn chuẩn và cần đồng bộ tập entity theo thời gian. Provider kết nối với Catalog qua cơ chế `EntityProviderConnection` và gửi mutation. Về khái niệm:

- **Full mutation:** provider công bố toàn bộ tập entity mà nó đang quản lý; những entity trước đó do provider cung cấp nhưng không còn trong tập mới có thể được gỡ khỏi phần dữ liệu provider sở hữu.
- **Delta mutation:** provider chỉ công bố phần thêm mới và phần cần loại bỏ so với trạng thái trước.

Điều này giúp Catalog phản ánh việc một Group bị xóa khỏi directory hoặc một Resource không còn tồn tại trong inventory. Cần thiết kế provider sao cho danh tính entity ổn định và mutation phản ánh đúng tập dữ liệu do provider sở hữu. Không gửi một full mutation chỉ chứa một phần dữ liệu trong khi provider vẫn quản lý nhiều entity khác, vì những entity bị bỏ sót có thể bị loại khỏi Catalog.

Provider không nên ghi đè tùy tiện entity do một nguồn khác sở hữu. Hãy thiết kế ownership và origin rõ ràng, tránh để location và provider cùng quản lý cùng một entity reference nếu không có quy tắc hợp nhất được kiểm soát.

## 5. Đối chiếu bằng entity reference ổn định

Trước khi so sánh trường dữ liệu, phải xác định đúng entity ở hai phía. Backstage định danh entity bằng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

```text
component:default/payments-api
group:default/platform-team
system:default/commerce-platform
```

Không dùng `metadata.title`, display name hoặc URL repository làm khóa so sánh chính vì những giá trị đó có thể thay đổi hoặc không duy nhất. Khi so sánh, chuẩn hóa kind và namespace theo quy tắc entity reference của Backstage; namespace bị bỏ qua thường được hiểu là `default`.

| Trường hợp | Kết quả đối chiếu |
| --- | --- |
| `component:default/payments-api` ở cả nguồn và Catalog | Cùng một entity |
| `component:payments/payments-api` so với `component:default/payments-api` | Hai entity khác nhau vì namespace khác |
| `component:default/payments-api` so với `resource:default/payments-api` | Hai entity khác nhau vì kind khác |
| `payments-api` so với reference đầy đủ | Cần ngữ cảnh kind/namespace để chuẩn hóa trước khi so sánh |

Trong code plugin, dùng helper của `@backstage/catalog-model` như `parseEntityRef` và `stringifyEntityRef` để parse/chuẩn hóa reference. Tránh tự tách chuỗi bằng `split`, vì reference rút gọn có thể cần default kind hoặc namespace.

## 6. Những chiều chất lượng dữ liệu cần kiểm tra

Chất lượng Catalog không chỉ là YAML hợp lệ. Một entity có thể parse thành công nhưng vẫn thiếu owner, trỏ tới Group không tồn tại, dùng type không theo taxonomy hoặc chứa dữ liệu đã cũ.

| Chiều chất lượng | Câu hỏi kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| Validity | Descriptor có đúng schema và kind được phép không? | `spec.lifecycle` sai cấu trúc hoặc kind bị rule chặn |
| Uniqueness | Entity reference có duy nhất không? | Hai nguồn cùng khai báo `component:default/payments-api` |
| Completeness | Trường bắt buộc theo chuẩn tổ chức có đủ không? | Component production thiếu owner hoặc description |
| Referential integrity | Các reference có phân giải tới entity tồn tại không? | `spec.owner` trỏ tới Group chưa ingest |
| Consistency | Metadata giữa các nguồn có cùng ý nghĩa không? | Repository nói owner là Payments Team nhưng directory chỉ ra Platform Team |
| Freshness | Dữ liệu có được cập nhật trong SLA không? | Component vẫn tồn tại sau khi repository đã archived |
| Accuracy | Giá trị có phản ánh thực tế không? | Lifecycle là `production` nhưng service đã retired |
| Traceability | Có biết nguồn và người chịu trách nhiệm cập nhật không? | Entity không xác định được repository/owner dữ liệu |

Không phải mọi trường đều bắt buộc với mọi kind. Ví dụ `owner` có thể được tổ chức đặt thành bắt buộc cho Component production; một entity thử nghiệm có thể có chính sách khác. Hãy định nghĩa quy tắc theo loại entity và lifecycle thay vì áp dụng một danh sách field chung thiếu ngữ cảnh.

## 7. Kiểm tra schema, policy và metadata bắt buộc

Catalog xử lý entity theo schema và các policy/processor đã cấu hình. Ngoài validation kỹ thuật, tổ chức thường cần quy tắc chất lượng bổ sung như:

- Component phải có `spec.owner` và owner phải trỏ tới Group/User được quản lý.
- Component production phải có `spec.system`, `spec.lifecycle` và mô tả đủ rõ.
- `spec.type` phải thuộc taxonomy đã công bố.
- Annotation repository hoặc TechDocs phải theo quy ước của tổ chức nếu plugin phụ thuộc vào chúng.
- Entity có `dependsOn`, `providesApis` hoặc `consumesApis` phải tham chiếu tới entity đích tồn tại.

Một descriptor mẫu:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

Các annotation trong ví dụ chỉ phù hợp nếu tích hợp GitHub và TechDocs của portal được cấu hình tương ứng. Một annotation có mặt không bảo đảm repository tồn tại hoặc tài liệu đã build thành công; đó là những điều cần kiểm tra qua integration riêng.

Có thể áp dụng policy/processor để validate hoặc chuẩn hóa entity ở thời điểm ingestion. Tuy nhiên, đừng nhồi mọi quy tắc nghiệp vụ vào processor nếu nhóm cần báo lỗi sớm cho tác giả. Những kiểm tra có thể chạy trong pull request nên được đưa vào CI hoặc template validation để người tạo nhận phản hồi trước khi Catalog ingest.

## 8. Đối chiếu source và Catalog theo từng trạng thái sai lệch

Khi so sánh snapshot nguồn chuẩn với Catalog, phân loại kết quả thành các trường hợp có hành động khác nhau:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Present and matching | Entity có ở cả hai phía và trường thuộc quyền quản lý khớp nhau | Giữ nguyên, tiếp tục kiểm tra freshness |
| Missing in Catalog | Nguồn có entity nhưng Catalog chưa có | Kiểm tra location/provider, reader, schema và ingestion error |
| Missing in source | Catalog còn entity nhưng nguồn chuẩn đã xóa/retire | Xác minh việc xóa, kiểm tra orphan/provider mutation rồi dọn theo chính sách |
| Field drift | Cùng entity nhưng giá trị khác nhau | Xác định field owner, sửa ở nguồn chuẩn và ingest lại |
| Duplicate identity | Nhiều nguồn khai báo cùng entity reference | Chọn một nguồn sở hữu hoặc thiết kế hợp nhất rõ ràng |
| Invalid relation | Owner/System/API/Resource reference không phân giải | Bổ sung entity đích hoặc sửa reference sai |
| Stale source | Nguồn chưa được cập nhật trong thời hạn quy định | Liên hệ data owner và xử lý theo SLA |

Không phải mọi khác biệt đều là drift cần sửa. Một số trường được Catalog hoặc processor tạo ra, ví dụ relation đã stitch, `metadata.uid`, `metadata.etag`, `metadata.generation`, `metadata.updatedAt` hoặc annotation nguồn/origin. Khi so sánh, chỉ so sánh các trường thuộc quyền quản lý của source of truth. Tránh coi các trường dẫn xuất hoặc nội bộ của Catalog là dữ liệu mà repository phải đồng bộ ngược lại.

## 9. Kiểm soát entity trùng, orphan và entity không còn được quản lý

### Entity trùng

Entity reference là định danh logic. Nếu hai location hoặc provider cùng đưa ra entity có cùng `kind`, `namespace` và `name`, Catalog có thể báo lỗi xung đột hoặc không chấp nhận một nguồn. Hãy tìm nguồn sở hữu thực sự và tránh đăng ký trùng descriptor qua nhiều đường ingestion.

### Orphaned entity

Trong Catalog, entity có thể trở thành *orphan* khi không còn được tham chiếu bởi một location gốc phù hợp. Ví dụ, một `catalog-info.yaml` từng được đọc qua Location nhưng repository hoặc location gốc bị xóa. Backstage có thể đánh dấu entity bằng annotation `backstage.io/orphan` để nhận biết tình trạng này.

Orphan không đồng nghĩa với **thiếu owner**. Một entity có thể có `spec.owner` hợp lệ nhưng vẫn orphan vì nguồn location không còn tồn tại. Ngược lại, một entity không có `spec.owner` vẫn có thể được ingest từ một location hợp lệ.

Khi phát hiện orphan:

1. Xác minh repository/location có bị xóa hoặc đổi URL ngoài dự kiến không.
2. Kiểm tra entity có được chuyển sang provider hoặc source khác chưa.
3. Liên hệ owner dữ liệu để quyết định khôi phục nguồn, đăng ký lại hoặc retire entity.
4. Chỉ xóa khi đã xác nhận entity không còn cần thiết và quy trình lifecycle cho phép.

Với Entity Provider, provider có trách nhiệm phản ánh tập entity mà nó quản lý qua full/delta mutations. Khi entity không còn thuộc nguồn, mutation phù hợp sẽ cập nhật tập được provider sở hữu. Không nên dùng orphan cleanup để thay thế logic đồng bộ của provider.

## 10. Freshness, drift và SLA cập nhật

Một entity hợp lệ nhưng đã cũ vẫn là dữ liệu chất lượng thấp. Tổ chức nên đặt SLA freshness theo loại nguồn:

| Nguồn | Ví dụ SLA gợi ý | Dấu hiệu cần theo dõi |
| --- | --- | --- |
| Git descriptor | Cập nhật sau mỗi merge thay đổi metadata; ingestion hoàn tất trong thời gian ngắn theo năng lực hệ thống | Commit mới nhưng Catalog vẫn giữ giá trị cũ |
| Identity directory | Đồng bộ theo lịch đã thống nhất với IAM | User/Group đã rời tổ chức vẫn còn trong Catalog |
| Cloud/CMDB inventory | Theo chu kỳ inventory của nền tảng | Resource đã xóa nhưng entity vẫn tồn tại |
| CI/CD status | Theo lần deploy hoặc webhook/event | Trang service hiển thị lần build quá cũ |

Các con số SLA cụ thể phải dựa trên tần suất thay đổi, tải hệ thống và yêu cầu nghiệp vụ; không dùng cùng một chu kỳ cho dữ liệu directory, descriptor Git và trạng thái deployment realtime.

Để phát hiện drift, có thể chạy một tác vụ định kỳ đọc snapshot từ nguồn chuẩn và Catalog API, chuẩn hóa entity reference, so sánh các trường có owner rõ ràng rồi phát hiện sai lệch. Báo cáo nên bao gồm thời điểm snapshot, source, entity reference, field sai khác và data owner để có thể xử lý.

## 11. Ví dụ logic kiểm tra chất lượng dữ liệu

Một quality check đơn giản có thể xác định các trường bắt buộc cho Component. Đây là ví dụ TypeScript thuần minh họa logic; trong ứng dụng thật, cần lấy entity qua Catalog API hoặc từ snapshot đã export và dùng type/schema phù hợp với phiên bản Backstage.

```ts
type ComponentRecord = {
  kind: string;
  metadata: {
    name: string;
    namespace?: string;
    description?: string;
  };
  spec?: {
    type?: string;
    lifecycle?: string;
    owner?: string;
    system?: string;
  };
};

type QualityIssue = {
  entityRef: string;
  field: string;
  message: string;
};

function checkComponent(entity: ComponentRecord): QualityIssue[] {
  if (entity.kind.toLocaleLowerCase('en-US') !== 'component') {
    return [];
  }

  const namespace = entity.metadata.namespace ?? 'default';
  const entityRef = `component:${namespace}/${entity.metadata.name}`;
  const issues: QualityIssue[] = [];

  if (!entity.metadata.description?.trim()) {
    issues.push({
      entityRef,
      field: 'metadata.description',
      message: 'Component cần có mô tả dễ hiểu',
    });
  }

  if (!entity.spec?.type?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.type',
      message: 'Component cần có type theo taxonomy',
    });
  }

  if (!entity.spec?.owner?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.owner',
      message: 'Component cần khai báo owner',
    });
  }

  if (!entity.spec?.lifecycle?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.lifecycle',
      message: 'Component cần khai báo lifecycle',
    });
  }

  return issues;
}
```

Đoạn code trên chỉ kiểm tra tính đầy đủ của một số trường. Nó chưa xác minh owner có tồn tại, type có nằm trong taxonomy, entity reference có hợp lệ, System có được ingest hay dữ liệu còn mới. Các kiểm tra đó cần tra cứu Catalog snapshot/relations hoặc source of truth tương ứng.

Ví dụ báo cáo đầu ra:

| Entity reference | Field | Issue | Data owner |
| --- | --- | --- | --- |
| `component:default/payments-api` | `spec.owner` | Owner chưa được khai báo | Payments Team |
| `component:default/storefront` | `spec.system` | System reference không phân giải | Commerce Team |
| `component:default/daily-sales-aggregation` | Freshness | Snapshot nguồn đã cũ hơn SLA | Data Engineering |

Quality gate nên phân loại lỗi theo mức độ:

- **Error:** identity trùng, schema sai, owner reference bắt buộc không phân giải hoặc dữ liệu có nguy cơ gây sai hành động.
- **Warning:** description thiếu, tag chưa theo quy ước hoặc freshness gần chạm SLA.
- **Info:** thay đổi metadata đã được đồng bộ, entity đã được retire hoặc một trường không áp dụng cho loại entity.

Không nên chặn mọi thay đổi chỉ vì một warning. Hãy định nghĩa điều kiện fail rõ ràng theo loại entity và lifecycle.

## 12. Quy trình đối soát và remediation

Một quy trình vận hành có thể thực hiện theo các bước:

```mermaid
flowchart TD
    A[Chọn source of truth và data owner] --> B[Thu thập snapshot nguồn]
    B --> C[Đọc snapshot Catalog]
    C --> D[Chuẩn hóa entity references]
    D --> E[So sánh field thuộc quyền quản lý]
    E --> F[Chạy validity / completeness / relations / freshness]
    F --> G{Có sai lệch?}
    G -- Không --> H[Lưu kết quả và theo dõi SLA]
    G -- Có --> I[Phân loại drift và mức độ]
    I --> J[Giao data owner sửa nguồn chuẩn]
    J --> K[Ingest / refresh / provider mutation]
    K --> L[Xác minh Catalog và quan hệ]
    L --> H
```

Chi tiết thực hiện:

1. **Chốt phạm vi:** chọn các entity kind, namespace và nguồn cần kiểm tra.
2. **Lấy snapshot:** thu thập dữ liệu từ Git, directory, CMDB hoặc provider và Catalog API tại thời điểm có thể so sánh.
3. **Chuẩn hóa:** tạo entity reference đầy đủ, chuẩn hóa giá trị theo schema và loại bỏ trường nội bộ/dẫn xuất khỏi phép so sánh.
4. **Đối chiếu:** so sánh những field mà nguồn đang kiểm tra có quyền sở hữu.
5. **Chạy quality rules:** kiểm tra validity, uniqueness, completeness, relations, freshness và traceability.
6. **Phân loại và giao xử lý:** gán lỗi cho data owner, ghi nguồn, thời điểm và hành động cần thực hiện.
7. **Sửa tại nguồn:** cập nhật descriptor, directory hoặc inventory; không sửa tay bản ghi Catalog như cách chữa gốc.
8. **Đồng bộ lại:** refresh location, chờ provider chạy hoặc yêu cầu provider phát mutation theo cơ chế tích hợp.
9. **Xác minh:** đọc lại entity, relations và trạng thái ingestion để bảo đảm sai lệch đã được giải quyết.

Với lỗi ảnh hưởng owner hoặc quyền tự phục vụ, nên ưu tiên xử lý trước lỗi mang tính trình bày như thiếu tag. Việc thay đổi owner cần review vì nó có thể ảnh hưởng tới trách nhiệm vận hành và quy trình phê duyệt.

## 13. Đưa kiểm tra chất lượng vào quy trình phát triển

Không nên chờ tới lúc entity đã được ingest vào production mới phát hiện descriptor sai. Có thể đặt các lớp kiểm tra ở nhiều điểm:

| Giai đoạn | Kiểm tra phù hợp | Phản hồi |
| --- | --- | --- |
| Pull request của repository service | YAML parse, schema, required metadata, type taxonomy, owner format | Comment/check status để tác giả sửa trước merge |
| Software Template | Bắt buộc owner, type, lifecycle; sinh descriptor theo chuẩn | Người tạo không thể hoàn tất form với metadata thiếu |
| Catalog ingestion | Entity policy, processor, relation stitching và ingestion errors | Ngăn hoặc đánh dấu dữ liệu không hợp lệ |
| Scheduled reconciliation | So sánh source snapshot với Catalog, kiểm tra freshness và orphan | Báo cáo drift cho data owner |
| Platform dashboard | Theo dõi tỷ lệ entity có owner, lỗi ingestion, stale data và orphan | Nhóm platform theo dõi chất lượng theo thời gian |

Các chỉ số có thể theo dõi:

- Tỷ lệ Component có owner hợp lệ.
- Tỷ lệ Component có System và lifecycle theo chính sách.
- Số entity reference không phân giải được.
- Số entity trùng hoặc orphan cần xử lý.
- Tuổi của snapshot gần nhất theo source/provider.
- Thời gian từ khi source thay đổi đến khi Catalog phản ánh thay đổi.
- Số ingestion errors theo nguồn và kind.

Chỉ số phải có định nghĩa rõ. Ví dụ, tỷ lệ owner hợp lệ phải đo cả việc field tồn tại lẫn entity owner có thể phân giải, không chỉ đếm chuỗi `spec.owner` không rỗng.

## 14. Checklist và tiêu chí hoàn thành

Trước khi công nhận dữ liệu Catalog đạt chất lượng, hãy xác nhận:

- [ ] Mỗi loại entity/field có source of truth và data owner được xác định.
- [ ] Không có nhiều nguồn cùng sở hữu một field mà thiếu quy tắc ưu tiên.
- [ ] Entity được so sánh bằng reference chuẩn `kind:namespace/name`.
- [ ] Các field nội bộ hoặc dẫn xuất của Catalog không bị coi là dữ liệu upstream phải đồng bộ ngược.
- [ ] Descriptor hợp lệ theo schema và taxonomy type/lifecycle của tổ chức.
- [ ] Entity reference duy nhất; không có duplicate identity không được xử lý.
- [ ] Owner, System, API, Resource và dependency reference được phân giải.
- [ ] Entity orphan được điều tra và xử lý theo lifecycle; không xóa hàng loạt thiếu kiểm soát.
- [ ] Provider dùng full/delta mutations đúng tập entity thuộc quyền sở hữu.
- [ ] Freshness và thời gian đồng bộ nằm trong SLA theo từng nguồn.
- [ ] Sai lệch được sửa ở source of truth rồi ingest/refresh và xác minh lại.
- [ ] Có quality gate ở pull request/template/ingestion và reconciliation định kỳ.

Người học hoàn thành chủ đề **Vòng đời entity — Đối chiếu Catalog với nguồn chuẩn và kiểm tra chất lượng dữ liệu** khi có thể xác định nguồn chuẩn cho metadata, phân biệt location với entity provider, so sánh entity bằng reference ổn định, phát hiện drift/orphan và xây dựng quy trình remediation có xác minh. Đây là nền tảng để Software Catalog của **DEVOPS_BACKSTAGE** duy trì ownership đáng tin cậy và hỗ trợ hiệu quả Software Templates, TechDocs cùng các tích hợp DevOps.
