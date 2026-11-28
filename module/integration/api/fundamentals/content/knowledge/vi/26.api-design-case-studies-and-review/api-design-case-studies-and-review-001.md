# Phân tích nhu cầu và thiết kế hợp đồng quản lý danh mục tài nguyên

Một doanh nghiệp vận hành nhiều kho hàng cần chia sẻ **danh mục loại tài nguyên** với ứng dụng nội bộ, hệ thống ERP và đối tác cung ứng. Danh mục chứa các mục như “xe nâng 3 tấn”, “pallet nhựa”, “dịch vụ kiểm định”, kèm mã ổn định, nhóm phân loại, thuộc tính kỹ thuật và trạng thái có thể sử dụng. Bộ phận quản trị được tạo, chỉnh sửa, xuất bản hoặc ngừng sử dụng mục danh mục; đối tác chỉ được tra cứu những mục đã công bố. Dữ liệu phải được cô lập giữa các tổ chức và không được khiến hệ thống tích hợp nhận nhầm phiên bản, đọc sai trạng thái hoặc cập nhật đè dữ liệu.

Một yêu cầu rất dễ nghe lúc đầu là: “Hãy làm API CRUD cho danh mục tài nguyên”. Nếu bắt tay vào tạo năm endpoint ngay, nhóm phát triển sẽ bỏ sót các câu hỏi quan trọng: *Ai được xuất bản? Mã tài nguyên có thay được không? Một mục đã dùng trong đơn hàng có xóa được không? Trạng thái DRAFT có được lộ cho đối tác không? Nếu hai admin cập nhật cùng lúc thì ai thắng? Đồng bộ toàn bộ danh mục qua nhiều trang có bảo đảm gì?*

Bài học này thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API** của module `INTEGRATION_API_FUNDAMENTALS`. Theo mục tiêu module, chúng ta xem API là **hợp đồng giao tiếp giữa các hệ thống**: thiết kế request-response, dữ liệu, HTTP, lỗi, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng dựa trên nhu cầu tích hợp. Bài đi trọn một ca thực hành từ **phân tích nhu cầu → xác định mô hình miền → phác thảo hợp đồng → rà soát quyết định → kiểm thử giả định và tình huống sai**.

**Lưu ý phạm vi:** Tình huống, endpoint, giá trị quota, thời hạn và dữ liệu trong bài là ví dụ mô phỏng. Đây là một danh mục **định nghĩa loại tài nguyên**, không phải kho chứa từng thiết bị vật lý; hợp đồng thực phải được xác nhận với nghiệp vụ và consumer trước khi triển khai.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

- Chuyển yêu cầu “quản lý danh mục” mơ hồ thành **use cases, actors, invariants, constraints và acceptance criteria** có thể kiểm thử.
- Xác định ranh giới giữa **Catalog, Category, CatalogItem** và các hệ thống tồn kho, giá hoặc đặt lịch.
- Chọn URI, HTTP method, request/response model, validation và error contract theo **ý nghĩa nghiệp vụ**.
- Thiết kế **vòng đời DRAFT → ACTIVE → ARCHIVED**, phân quyền từng thao tác và từng tài nguyên.
- Giải quyết **mã ổn định, trùng code, concurrency, idempotency và thông điệp lỗi** cho phía tích hợp.
- Công bố quy tắc **list/search/filter/sort/pagination/cache**, không hứa sai về tính nhất quán.
- Phân tích **multi-tenancy, performance limits, observability, audit, events, versioning và migration** trong ca thực tế.
- Dùng **checklist review và contract test matrix** để tìm các khuyết điểm trước khi phát hành API.

## 2. Nhận diện bài toán nghiệp vụ trước khi nghĩ tới endpoint

Tổ chức giả định có ba nhóm người dùng chính:

| Nhóm | Công việc | Điều quan tâm |
|---|---|---|
| **Quản trị danh mục** | Tạo nháp, sửa thuộc tính, chuyển nhóm, xuất bản/ngừng sử dụng | Dữ liệu chính xác, phân quyền, lịch sử thay đổi |
| **Ứng dụng vận hành/ERP** | Đồng bộ danh mục để chọn loại tài nguyên trong luồng đặt hàng hoặc quản lý kho | Mã ổn định, lọc, phân trang, phát hiện thay đổi |
| **Đối tác bên ngoài** | Đọc những mục đang được công bố để tích hợp | Không thấy bản nháp, tài liệu rõ, lỗi có thể xử lý |

Một nhóm khác là **đội vận hành API**: cần quan sát traffic, quota, latency, lỗi tích hợp, quyền và vòng đời phiên bản.

### Mô hình dữ liệu nghiệp vụ được chọn

- `Catalog`: không gian quản lý một bộ danh mục thuộc **một tenant**.
- `Category`: nhóm phân loại thuộc một catalog, có thể phân cấp nhưng phải tránh chu trình.
- `CatalogItem`: một **loại** tài nguyên được định danh và mô tả; ví dụ loại “xe nâng điện 3 tấn”.
- `Tenant`: tổ chức sở hữu catalog và các quyền.
- `Actor`: người dùng hoặc service principal được xác thực.

**Không phải đối tượng:** xe nâng cụ thể mang số serial, số lượng tồn kho, vị trí vật lý, lịch thuê, giá hiện tại hay đơn hàng. Những dữ liệu ấy có lifecycle và owner riêng. Catalog item có thể được hệ thống khác **tham chiếu bằng ID/code**, nhưng không tự biến thành tồn kho.

## 3. Thu thập nhu cầu bằng các câu hỏi có hậu quả thiết kế

Không nên bắt đầu phỏng vấn bằng “cần GET/POST/PATCH nào?”. Hỏi theo hành vi thực tế:

1. **Ai tạo và ai duyệt?** Một quản trị viên có được xuất bản luôn hay cần vai trò `catalog:publish`?
2. **Đơn vị định danh là gì?** `id` do server cấp hay `code` do nghiệp vụ cấp? `code` có được đổi khi đã có consumer lưu lại?
3. **Danh mục có dùng chung giữa tenants không?** Nếu có, ai sở hữu và có quyền ghi? Ca này chọn **mỗi catalog thuộc một tenant**, không trộn dữ liệu.
4. **Trạng thái nào cần thiết?** Có cho sửa item đang ACTIVE không? ARCHIVED còn đọc được không?
5. **Khi item đã được dùng trong đơn** thì ngừng sử dụng có được làm mất lịch sử không?
6. **Các thuộc tính mở rộng** có cố định theo ngành hay tùy category? Ai kiểm soát schema?
7. **Danh sách có lớn không?** Vài trăm hay hàng triệu items? Có search và đồng bộ gia tăng không?
8. **Tần suất thay đổi** thế nào? Consumer cần dữ liệu mới sau bao lâu?
9. **Lỗi mạng** trong POST tạo item xảy ra thì có thể gửi lại an toàn không?
10. **Hai admin sửa cùng một item** phải xử lý xung đột như thế nào?
11. **Dữ liệu nhạy cảm** và role-specific fields có cần loại khỏi response bên ngoài không?
12. **Version và deprecation** được thông báo ra sao cho ERP/đối tác nâng cấp chậm?

Mỗi câu trả lời tạo ra **một hoặc nhiều quy tắc hợp đồng**, không chỉ ticket phát triển.

## 4. Chuyển nhu cầu thành user stories và acceptance criteria

| Actor | Nhu cầu | Tiêu chí có thể kiểm thử |
|---|---|---|
| Partner | Xem item đang công bố của catalog được phép | GET list không trả DRAFT/ARCHIVED nếu không được phép |
| ERP | Tra cứu theo code/id | Code ổn định, không trả dữ liệu tenant khác |
| Editor | Tạo item nháp với code mới | POST trả 201/Location, code unique theo catalog |
| Editor | Sửa tên/thuộc tính khi có revision hợp lệ | PATCH cần `If-Match`, stale ETag trả 412 |
| Publisher | Công bố item hợp lệ | Publish chỉ khi đủ trường và category hợp lệ |
| Publisher | Ngừng sử dụng item | ARCHIVED không được chọn cho nghiệp vụ mới nhưng lịch sử vẫn tham chiếu được |
| Partner | Duyệt danh mục hàng nghìn mục | Cursor/sort/limit có semantics rõ, không gom toàn bộ |
| Operator | Tìm nguyên nhân request lỗi | Có request ID, error code, metrics/trace |
| Security reviewer | Kiểm soát tenant/resource authorization | Mọi operation kiểm tra quyền sau xác thực |

### Ví dụ acceptance criterion cụ thể

> Với một caller chỉ có quyền `catalog:read` trên catalog A, khi gọi `GET /v1/catalogs/A/items`, kết quả chỉ chứa các item ACTIVE thuộc A. Nếu caller đổi path sang catalog B không được cấp quyền, server **không tiết lộ tên, số lượng hay item IDs của B**, kể cả qua cursor, search hoặc error message.

Đây là **tiêu chí bảo mật có thể viết thành contract test**, khác câu chung chung “đảm bảo an toàn dữ liệu”.

## 5. Ranh giới phạm vi: làm gì ở phiên bản đầu?

### In scope v1

- Quản lý category và item trong một catalog đã được cấp quyền.
- Tạo mới item ở trạng thái DRAFT; cập nhật trường được phép.
- Xuất bản (ACTIVE) và ngừng sử dụng (ARCHIVED).
- Đọc theo ID, liệt kê/lọc/tìm kiếm cơ bản có pagination.
- Định danh ổn định, uniqueness theo catalog.
- Authorization đa tenant, optimistic concurrency, idempotent create.
- Error contract, audit, observability và khả năng tích hợp.

### Out of scope v1

- Quản lý từng thiết bị có serial number, tồn kho, phân bổ tài sản.
- Giá/khuyến mại và giao dịch thanh toán.
- Đặt lịch, thuê, xuất/nhập kho.
- Tìm kiếm full-text nâng cao với relevance ranking tùy ý.
- Cross-tenant shared catalog và quyền chia sẻ phức tạp.
- Xóa vĩnh viễn item đã xuất bản và được tham chiếu.
- Import bulk lớn đồng bộ trong một HTTP request.
- Đồng bộ lịch sử vô hạn chỉ bằng một cursor list.

Những phần không thuộc v1 **không bị cấm vĩnh viễn**; chỉ được tách để hợp đồng đầu tiên có thể kiểm chứng và mở rộng được.

## 6. Quality attributes và những câu hỏi ngoài chức năng

| Khía cạnh | Yêu cầu mẫu | Tác động thiết kế |
|---|---|---|
| **Bảo mật** | Không đọc/ghi vượt tenant hay role | Resource-scoped authorization, server-derived tenant |
| **Độ tin cậy** | POST retry không tạo trùng | Idempotency key + unique constraints |
| **Concurrency** | Không làm mất bản sửa cùng lúc | `ETag`/`If-Match` và revision |
| **Hiệu năng** | List không trả vô hạn | Cursor, hard page cap, query index |
| **Độ mới dữ liệu** | GET detail phản ánh commit; search có thể trễ nếu dùng index riêng | Công bố consistency của mỗi đường đọc |
| **Khả năng tương thích** | Code và ý nghĩa field ổn định | Versioning, migration, tolerant readers |
| **Quan sát** | Có thể tra lỗi theo request/operation | Logs, metrics, traces, audit |
| **Khả năng truy cứu** | Ai publish/archive lúc nào | Audit records/transactional outbox |
| **Khả năng phục hồi** | DB/queue timeout không gây duplicate effect | Transaction, retry budgets, reconciliation |
| **Chất lượng dữ liệu** | Item ACTIVE có category và thuộc tính hợp lệ | Validation và state transition guards |

Ví dụ mục tiêu “GET detail p95 250 ms” chỉ là **SLI/SLO giả định**, phải đo trên tải, môi trường và ngưỡng thực, không nên mặc định ghi SLA trước khi xác minh.

## 7. Domain model: định nghĩa rõ Catalog, Category, CatalogItem

```mermaid
classDiagram
  class Tenant {
    +tenantId: string
  }
  class Catalog {
    +id: string
    +tenantId: string
    +code: string
    +displayName: string
  }
  class Category {
    +id: string
    +catalogId: string
    +parentCategoryId: string?
    +code: string
    +status: ACTIVE|ARCHIVED
  }
  class CatalogItem {
    +id: string
    +catalogId: string
    +categoryId: string
    +code: string
    +name: localized map
    +attributes: object
    +status: DRAFT|ACTIVE|ARCHIVED
    +revision: integer
  }
  Tenant "1" --> "*" Catalog
  Catalog "1" --> "*" Category
  Catalog "1" --> "*" CatalogItem
  Category "1" --> "*" CatalogItem
```

### Các quan hệ quan trọng

- Một `Catalog` thuộc **một tenant**.
- `Category`/`CatalogItem` chỉ thuộc **catalog** của chính mình.
- `CatalogItem.categoryId` phải tham chiếu category **trong cùng catalog**.
- Nếu có category tree, `parentCategoryId` không thể tạo cycle.
- `CatalogItem.code` unique **trong phạm vi catalog**, có quy tắc chuẩn hóa rõ.
- Server cấp `id` opaque và ổn định; không dùng tên làm khóa.
- `revision` tăng khi thay đổi dữ liệu nghiệp vụ, hỗ trợ concurrency.
- Không tự suy `categoryId` hoặc `tenantId` từ body do caller nhập mà không kiểm tra.

**Thực thể miền khác representation JSON**. Có thể không trả `tenantId` cho mọi caller, nhưng server vẫn phải dùng nó để phân quyền và lọc truy vấn.

## 8. Ví dụ một mục danh mục

```json
{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {
    "vi": "Xe nâng 3 tấn",
    "en": "3-ton forklift"
  },
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {
    "maxLoadKg": 3000,
    "powerType": "electric"
  },
  "status": "DRAFT",
  "revision": 3,
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:35:00Z"
}
```

### Những câu hỏi thiết kế trường

- `id`: do server sinh, opaque, không tái sử dụng.
- `code`: nghiệp vụ chọn, server chuẩn hóa và giữ ổn định; **không cho rename trong v1**.
- `name`: map ngôn ngữ; chính sách trường bắt buộc trước khi ACTIVE.
- `description`: string có giới hạn, được phép rỗng hoặc null? Cần công bố.
- `unit`: enum/controlled list, không phải text tự do.
- `attributes`: không mở vô hạn; được validate theo nhóm loại tài nguyên và giới hạn độ phức tạp.
- `status`: do state machine quản lý, không cho caller tự sửa qua PATCH thường.
- `revision`: domain version, không đồng nhất máy móc với strong ETag của mọi representation.
- `createdAt/updatedAt`: RFC 3339 UTC, do server kiểm soát.

### Đối tượng danh mục không phải instance vật lý

Một catalog item “FORKLIFT_3T” mô tả **loại thiết bị**, không nói hiện kho có bao nhiêu chiếc. Stock và reservations nằm ở domain khác, tránh để API danh mục vô tình cam kết tính đúng của tồn kho.

## 9. Mã, ID, tên và tính ổn định

Một lỗi thiết kế thường gặp là dùng `name` làm khóa tham chiếu. Khi tên tiếng Việt thay đổi, ERP không còn tìm được item.

| Trường | Vai trò | Policy v1 |
|---|---|---|
| `id` | Định danh kỹ thuật ổn định | Immutable, opaque, unique toàn hệ thống |
| `code` | Định danh nghiệp vụ trong catalog | Unique theo catalog; immutable sau tạo |
| `name.vi` | Nội dung hiển thị | Có thể cập nhật có kiểm soát |
| `categoryId` | Quan hệ phân loại | Thay được nếu category cùng catalog và hợp lệ |
| `revision` | Phát hiện cập nhật tranh chấp | Server tăng mỗi lần commit |
| `status` | Vòng đời | Chỉ đổi qua business action có quyền |

### Chính sách chuẩn hóa code

Ví dụ lựa chọn:

```text
Allowed: uppercase A-Z, digits 0-9, underscore, hyphen
Length: 2..40 characters
Comparison: exact after server-defined normalization
Example: FORKLIFT_3T
Scope: (catalogId, normalizedCode)
```

Không nên ngầm làm `"forklift_3t"` và `"FORKLIFT_3T"` là hai mã nếu nghiệp vụ coi chúng một. Cần **định nghĩa normalization và xử lý conflict**.

**Không tái sử dụng code của item đã ARCHIVED** nếu các hệ thống lịch sử vẫn tham chiếu code ấy. Nếu muốn tái dùng, phải có hợp đồng version/reference rất chặt; ca này chọn không tái sử dụng.

## 10. Thiết kế vòng đời thay vì CRUD tùy ý

```mermaid
stateDiagram-v2
  [*] --> DRAFT: Create item
  DRAFT --> ACTIVE: Publish
  ACTIVE --> ARCHIVED: Archive
  DRAFT --> ARCHIVED: Abandon draft
  ARCHIVED --> [*]: Retained for history
```

### Business rules minh họa

- **DRAFT:** editor được sửa; partner không được thấy. Có thể tạo thiếu một số field chưa bắt buộc để xuất bản.
- **ACTIVE:** hiển thị cho đối tác có quyền. Chỉ publish nếu tên `vi`, category ACTIVE và required attributes hợp lệ.
- **ARCHIVED:** không còn xuất hiện trong list dành cho “mục có thể chọn mới”, nhưng caller có quyền tham chiếu lịch sử có thể đọc detail theo policy.
- **Không có chuyển trực tiếp ARCHIVED → ACTIVE trong v1.** Muốn khôi phục là yêu cầu/v2 workflow riêng sau review.
- `status` không được cập nhật trực tiếp bằng PATCH thông thường, để không bỏ qua validation và permission `catalog:publish`.

### Tách hành động “archive” khỏi HTTP DELETE

Một mục đã dùng trong đơn hàng không nên bị xóa vật lý rồi khiến bản ghi cũ mất nghĩa. Thay vì `DELETE`, API cung cấp **business action archive** giữ ID/code, audit và các tham chiếu. Nếu không có method DELETE ở route, trả 405 theo policy với `Allow` phù hợp, không bí mật xóa item vì “CRUD cho đủ”.

## 11. Bảng quyết định thao tác

| Use case | Method/route | Semantics |
|---|---|---|
| Xem catalog | `GET /v1/catalogs/{catalogId}` | Read metadata và quyền |
| Danh sách categories | `GET /v1/catalogs/{catalogId}/categories` | Read, lọc theo quyền |
| Tạo category | `POST /v1/catalogs/{catalogId}/categories` | Server cấp ID, validate cây |
| Sửa category | `PATCH /v1/catalogs/{catalogId}/categories/{categoryId}` | Conditional update |
| Danh sách items | `GET /v1/catalogs/{catalogId}/items` | Filter, pagination |
| Xem item | `GET /v1/catalogs/{catalogId}/items/{itemId}` | Read + ETag |
| Tạo nháp | `POST /v1/catalogs/{catalogId}/items` | 201 + Location, idempotency |
| Sửa item | `PATCH /v1/catalogs/{catalogId}/items/{itemId}` | Merge Patch + If-Match |
| Xuất bản | `POST /v1/catalogs/{catalogId}/items/{itemId}/publish` | Business transition DRAFT→ACTIVE |
| Ngừng sử dụng | `POST /v1/catalogs/{catalogId}/items/{itemId}/archive` | Business transition ACTIVE→ARCHIVED |

**Không phải mọi hành động đều cần một route verb-like**, nhưng publish/archive có ý nghĩa nghiệp vụ và guard riêng, nên action endpoints có thể rõ ràng hơn PATCH `status`. Các quyết định này cần được ghi trong contract thay vì suy từ “REST phải dùng DELETE”.

### Resource hierarchy

Một URI có `catalogId` giúp nhìn rõ context. Tuy nhiên server vẫn phải kiểm tra item thật sự thuộc catalog đó; không thể chỉ authorize catalog A rồi lấy item của catalog B bằng ID.

## 12. Phác thảo luồng tích hợp end-to-end

```mermaid
sequenceDiagram
  participant E as Catalog editor
  participant API as Catalog API
  participant DB as Canonical database
  participant W as Outbox relay
  participant P as Partner app

  E->>API: POST /items (Idempotency-Key)
  API->>DB: Create DRAFT in tenant/catalog
  DB-->>API: Commit item
  API-->>E: 201 + Location + ETag
  E->>API: PATCH /items/{id} (If-Match)
  API->>DB: Conditional update
  API-->>E: 200 + new ETag
  E->>API: POST /items/{id}/publish
  API->>DB: Validate + DRAFT to ACTIVE + outbox
  API-->>E: 200 ACTIVE
  DB->>W: Committed outbox entry
  W-->>P: CatalogItemPublished event
  P->>API: GET /items?status=ACTIVE
  API-->>P: Authorized paginated list
```

Sơ đồ cho thấy **POST tạo nháp không đồng nghĩa publish**. Một đối tác chỉ có quyền đọc không được thấy dữ liệu cho tới khi workflow xuất bản hoàn tất. Đồng thời, **event delivery** có thể xảy ra sau commit; client không được suy mọi consumer đã cập nhật chỉ vì publisher nhận `200`.

## 13. Ma trận phân quyền theo vai trò và resource

| Actor | List ACTIVE | Read DRAFT | Create/PATCH draft | Publish | Archive |
|---|---|---|---|---|---|
| Partner được cấp quyền catalog | Có | Không | Không | Không | Không |
| Tenant viewer | Có | Theo policy nội bộ | Không | Không | Không |
| Catalog editor | Có | Có trong catalog được giao | Có | Không | Không |
| Catalog publisher | Có | Có trong catalog được giao | Theo quyền editor riêng | Có | Có |
| Tenant admin | Có | Có trong catalog được giao | Có | Có | Có |

**Vai trò ở bảng là giả định chính sách**, không phải enum bảo mật mặc định cho mọi tổ chức. Scope như `catalog:read`, `catalog:write`, `catalog:publish` chỉ là một lớp; authorization cuối cùng phải dựa vào **actor + action + resource + tenant + trạng thái/context**.

### Nguyên tắc không dùng client-supplied tenant làm nguồn sự thật

Sai:

```typescript
// Không an toàn: tenantId lấy từ query do caller kiểm soát.
const items = await db.items.findMany({
  where: { tenantId: request.query.tenantId }
});
```

Đúng ở mức ý tưởng:

```typescript
// Pseudocode: authorizeCatalogAccess kiểm tra identity, tenant, role.
const permittedCatalog = await authorizeCatalogAccess(
  principal,
  request.params.catalogId,
  "catalog:read"
);
const items = await db.items.findMany({
  where: {
    tenantId: permittedCatalog.tenantId,
    catalogId: permittedCatalog.id,
    status: "ACTIVE"
  }
});
```

**Không coi JWT `tenant_id` và route `catalogId` là bằng chứng đủ khi chưa xác thực scope/resource binding**. Dữ liệu phân trang, count và search đều phải lọc theo quyền **trước khi** trả kết quả.

## 14. Định nghĩa contract public và admin view

Một lựa chọn là giữ cùng resource URI nhưng **response projection khác nhau theo quyền**:

- **Partner view:** chỉ ACTIVE và các trường công bố.
- **Editor/admin view:** có thể đọc DRAFT và trường nội bộ cho việc chỉnh sửa.
- **Audit view:** tách kênh và quyền, không trả toàn bộ lịch sử trong GET item thường.

Nhưng có một đánh đổi: nếu cùng URI, response bytes thay theo role, **caching/ETag/Vary** phải được thiết kế đúng. Có thể chọn **một representation public chuẩn** cho cả GET detail, và dùng endpoint admin riêng cho edit view nếu dễ cô lập hơn.

Trong bài này, lựa chọn:

1. `GET /items` mặc định chỉ ACTIVE ở mọi role; admin có thể chỉ định `status=DRAFT` khi được quyền.
2. `GET /items/{id}` cho admin đọc DRAFT theo quyền; partner chỉ đọc ACTIVE.
3. Response chứa **field được phép** theo policy, không serialise toàn bộ entity database.
4. Dữ liệu nhạy cảm/metadata kiểm toán được truy xuất qua API khác có quyền rõ.

**Cache-Control: private, no-store** là cách minh họa đơn giản cho dữ liệu dựa trên phân quyền, không phải giải pháp duy nhất. CDN chung phải bảo đảm không lẫn tenant hay role trước khi bật cache.

## 15. Schema đầu vào và sự khác biệt với response

Request tạo item chỉ gồm những field client được đặt:

```json
{
  "code": "FORKLIFT_3T",
  "name": {
    "vi": "Xe nâng 3 tấn",
    "en": "3-ton forklift"
  },
  "description": "Dùng cho vận hành kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {
    "maxLoadKg": 3000,
    "powerType": "electric"
  }
}
```

**Không cho client ghi** `id`, `catalogId` từ body, `tenantId`, `status`, `revision`, `createdBy`, `createdAt` hoặc audit fields. Server lấy catalog từ path đã authorize, tenant từ chính sách đã xác thực, ID/timestamps từ hệ thống.

### Schema request khác schema response

| Trường | Create request | Update PATCH | Response |
|---|---|---|---|
| `code` | Required | Immutable | Included |
| `name.vi` | Optional cho DRAFT; required khi publish | Mutable với validation | Included theo view |
| `name.en` | Optional | Mutable | Included nếu có |
| `categoryId` | Required ở phiên bản v1 | Mutable nếu hợp lệ | Included |
| `unit` | Required | Mutable theo policy | Included |
| `attributes` | Optional DRAFT | Mutable theo category schema | Included |
| `status` | Không cho client set | Không cho PATCH trực tiếp | Included |
| `revision` | Server-managed | Chỉ đọc | Included |
| `createdAt/updatedAt` | Server-managed | Chỉ đọc | Included |

Đừng dùng một DTO cho cả POST, PATCH, GET và ORM entity. Nó dễ gây **mass assignment**: caller nhập các field nội bộ trong JSON để vượt quyền.

## 16. Invariants phải giữ đúng qua mọi endpoint

Một số bất biến cần kiểm tra trong domain, transaction hoặc database:

1. `code` unique theo `catalogId`, **kể cả ARCHIVED**.
2. `CatalogItem.categoryId` phải cùng `catalogId`; không cross-tenant foreign key.
3. Khi xuất bản, category phải ACTIVE, item có `name.vi` và thuộc tính tối thiểu.
4. `ARCHIVED` không được dùng cho giao dịch mới theo tích hợp còn hiệu lực.
5. `revision` tăng đúng một lần mỗi commit thay đổi (hoặc theo policy được công bố).
6. Item chỉ được publish nếu transition source là `DRAFT` và caller có quyền.
7. Trạng thái và timestamps do server quản lý.
8. Retry cùng logical create/publish không tạo thêm item hoặc publish event có nghĩa trùng.
9. Validation không thay thế authorization: item tồn tại đúng schema nhưng thuộc tenant khác vẫn không được truy cập.
10. Không có operation “xóa toàn bộ” vô tình làm mất các ID/code mà consumer lịch sử vẫn tham chiếu.

### Phân bổ trách nhiệm

- **Request validation:** định dạng, type, size, required/unknown fields.
- **Domain policy:** state machine, business attributes, quyền đổi trạng thái.
- **Database constraints:** unique code và foreign-key integrity, transactional consistency.
- **Integration contract:** response/error/code/consistency, retry semantics.
- **Audit/outbox:** bằng chứng đúng hành động đã commit.

Không nên đặt mọi bất biến chỉ trong frontend form hoặc chỉ trong OpenAPI. API có thể được gọi trực tiếp bởi ERP và các service khác.

## 17. Mapping use case thành HTTP API contract

Thiết kế endpoint phải nhất quán với HTTP semantics:

| Method | An toàn (safe)? | Idempotent theo semantics HTTP? | Áp dụng |
|---|---|---|---|
| `GET` | Có, không tạo side effects nghiệp vụ có chủ đích | Có | Đọc detail/list |
| `POST` | Không | Không mặc định | Create item, publish/archive action |
| `PATCH` | Không | Không bảo đảm mặc định | Partial updates với precondition |
| `PUT` | Không | Có về ý nghĩa replace | Không chọn cho v1 khi chưa có full replacement semantics |
| `DELETE` | Không | Có về intended effect | Không triển khai cho item đã công bố; dùng archive |

**Idempotency-Key trên POST** là hợp đồng API riêng, không khiến mọi POST tự có tính chất idempotent theo HTTP. Một `PATCH` dùng `If-Match` có thể giúp tránh lost update, nhưng response cho retry sau thành công vẫn cần chính sách rõ.

## 18. Hợp đồng GET detail: URI ổn định và representation theo quyền

Giả sử editor có quyền đọc item DRAFT:

```http
GET /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r3-editor-v1"
Cache-Control: private, no-cache
X-Request-Id: req_013a

{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"},
  "status": "DRAFT",
  "revision": 3,
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:35:00Z"
}
```

`X-Request-Id` là **header quy ước trong ví dụ**, không phải yêu cầu của chuẩn HTTP.

### Tại sao trả ETag?

Client cần một **validator cho representation hiện tại** để hỗ trợ revalidation và cập nhật có điều kiện. Một strong ETag phải đại diện cho representation tương ứng; nếu nội dung khác giữa editor và partner hoặc giữa v1 và v2, **không dùng cùng strong ETag chỉ vì domain revision bằng nhau**.

`Cache-Control: private, no-cache` cho phép một cache private lưu representation nhưng phải revalidate trước khi dùng lại. Với dữ liệu nhạy cảm hơn, có thể chọn `private, no-store` theo policy. **Không bật shared CDN cache cho dữ liệu phụ thuộc tenant/role nếu chưa có cache key và authorization isolation đúng**.

### GET conditional

Client có ETag:

```http
GET /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
If-None-Match: "itm_8f7d-r3-editor-v1"
Authorization: Bearer <access-token>
```

Nếu validator còn đúng cho representation client được phép thấy:

```http
HTTP/1.1 304 Not Modified
ETag: "itm_8f7d-r3-editor-v1"
Cache-Control: private, no-cache
```

**Server phải kiểm tra quyền trước khi trả thông tin có thể tiết lộ tài nguyên.** `If-None-Match` không phải giấy phép truy cập nội dung trước đó.

## 19. Hợp đồng tạo item: POST, Location và idempotency

Create request:

```http
POST /v1/catalogs/cat_warehouse/items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-forklift-3t-intent-0001

{
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"}
}
```

Nếu hợp lệ và actor là editor của catalog:

```http
HTTP/1.1 201 Created
Location: /v1/catalogs/cat_warehouse/items/itm_8f7d
Content-Type: application/json
ETag: "itm_8f7d-r1-editor-v1"
Cache-Control: no-store
X-Request-Id: req_0101

{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"},
  "status": "DRAFT",
  "revision": 1,
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:00:00Z"
}
```

### Những điều contract phải nói rõ

- `POST` tạo **DRAFT**, không tự công bố cho đối tác.
- Server sinh `id` và timestamps; `Location` là URI của resource mới.
- `code` unique theo catalog, bao gồm item đã archive.
- `Idempotency-Key` **required** cho POST create; giữ nguyên qua retry cùng logical intent.
- Một request với key cũ và fingerprint khác bị từ chối, không âm thầm tạo item thứ hai.
- Khi response mất, client retry cùng key; không suy “timeout nghĩa là chưa tạo item”.
- Nếu một **request khác/key mới** tạo item trùng `code`, trả `409 CATALOG_ITEM_CODE_CONFLICT` và hướng dẫn kiểm tra ID có sẵn theo quyền.
- Trả `201` chỉ khi transaction tạo item đã commit; nếu thao tác được nhận để xử lý nền, contract cần một đường `202`/job/status khác.

### Request bị từ chối vì dùng field server quản lý

```json
{
  "code": "FORKLIFT_3T",
  "status": "ACTIVE",
  "tenantId": "another-tenant",
  "createdBy": "admin"
}
```

Đừng lặng lẽ cho client quyết định các field này. Trong ca này, chọn **strict input schema** và trả validation code cho field không được phép; nội bộ vẫn phải có whitelist field và kiểm tra authorization.

## 20. Hợp đồng sửa: PATCH và optimistic concurrency

Một editor đọc item r3, sửa `description`:

```http
PATCH /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "itm_8f7d-r3-editor-v1"

{
  "description": "Xe nâng điện tải trọng tối đa 3 tấn."
}
```

Nếu tài nguyên và ETag còn phù hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r4-editor-v1"
Cache-Control: no-store

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "description": "Xe nâng điện tải trọng tối đa 3 tấn.",
  "categoryId": "category_lifting",
  "status": "DRAFT",
  "revision": 4
}
```

Response đã rút bớt các field vì minh họa; **một API thực phải trả đầy đủ theo response schema đã công bố**, không lúc dài lúc ngắn tùy ví dụ. Trong triển khai chọn response detail chuẩn có đủ trường như phần GET, trừ khi đặc tả quy định projection riêng.

### Đổi concurrently

Nếu một admin khác đã cập nhật item thành r4, request cũ với ETag r3 có thể nhận:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/stale-representation",
  "title":"The resource has changed",
  "status":412,
  "code":"STALE_ITEM_VERSION"
}
```

Client cần **GET lại resource và xác định cách merge nghiệp vụ**, rồi mới gửi update có precondition mới. Không tự retry request cũ bằng cách xóa `If-Match`.

### Thiếu If-Match

Nếu API yêu cầu precondition cho mọi PATCH:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/precondition-required",
  "title":"If-Match is required for this operation",
  "status":428,
  "code":"IF_MATCH_REQUIRED"
}
```

`428` là mã phù hợp trong một contract bắt buộc preconditions; cần công bố rõ server yêu cầu ETag mạnh từ GET detail hoặc cách lấy revision tương ứng.

## 21. JSON Merge Patch: null, bỏ trường và field bị khóa

Trong `application/merge-patch+json`, **một field không xuất hiện** là không thay đổi; một field có giá trị `null` thường có nghĩa **loại bỏ thành viên** khỏi object theo semantics JSON Merge Patch.

```json
{
  "description": null,
  "name": {"en": "Electric forklift 3t"}
}
```

Nếu `description` là optional, contract có thể cho phép bỏ trường mô tả. Nếu `name.vi` là required khi item ACTIVE, việc loại `name.vi` phải bị từ chối. Với nested object, Merge Patch áp dụng theo cấu trúc JSON, không mặc định “replace toàn bộ object name” khi body chỉ có `name.en`.

### Quy tắc update

| Thay đổi | DRAFT | ACTIVE | ARCHIVED |
|---|---|---|---|
| Sửa mô tả | Có | Có, phải giữ quy tắc public | Không trong v1 |
| Thêm bản dịch tên | Có | Có, có điều kiện | Không |
| Đổi `categoryId` | Có nếu cùng catalog | Có nếu category hợp lệ | Không |
| Đổi `code` | Không | Không | Không |
| Đổi `status` bằng PATCH | Không | Không | Không |
| Đổi `tenantId`/`createdAt` | Không | Không | Không |
| Xóa `name.vi` | Có thể cho DRAFT nếu policy | Không | Không |

Server dùng **allowlist field và JSON Schema** chứ không merge request thẳng vào ORM entity. Nếu muốn hỗ trợ JSON Patch (RFC 6902), phải công bố media type/ops/path/from và kiểm soát thay đổi riêng; **không ngầm coi JSON Merge Patch và JSON Patch tương đương**.

## 22. Publish: một business transition có guard

Editor không tự quyết định publication bằng `PATCH {"status":"ACTIVE"}`. Actor cần quyền publish riêng.

```http
POST /v1/catalogs/cat_warehouse/items/itm_8f7d/publish HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "itm_8f7d-r4-editor-v1"
Idempotency-Key: publish-item-8f7d-intent-0001
Accept: application/json
```

Nếu state DRAFT và mọi ràng buộc hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r5-editor-v1"
Cache-Control: no-store

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "status": "ACTIVE",
  "revision": 5,
  "publishedAt": "2026-11-27T10:00:00Z"
}
```

Response cũng được rút gọn để trình bày; hợp đồng hoàn chỉnh phải định nghĩa rõ response shape. Nếu chọn returned detail representation, các trường bắt buộc của item phải có đầy đủ.

### Được publish khi nào?

- Caller có `catalog:publish` trên **đúng catalog**.
- Item còn `DRAFT`, ETag matches.
- Category `ACTIVE` và thuộc cùng catalog.
- `name.vi`, `unit`, required attributes hợp lệ.
- `code` không xung đột, các quy tắc nghiệp vụ được đáp ứng.
- Bản ghi trạng thái và outbox/audit **commit cùng nhau** theo chiến lược đáng tin.

Không nên trả `200 ACTIVE` trước khi transaction publish thực sự commit nếu contract đồng bộ. Nếu dùng queue, thiết kế `202`/operation status riêng.

### Những lỗi hợp lệ

| Điều kiện | HTTP và code ví dụ |
|---|---|
| Thiếu publish scope | `403 FORBIDDEN` |
| Không thấy item trong quyền | `404 RESOURCE_UNAVAILABLE` |
| Category inactive hoặc thiếu thông tin | `422 ITEM_NOT_PUBLISHABLE` |
| ETag cũ | `412 STALE_ITEM_VERSION` |
| Item đã ARCHIVED | `409 INVALID_STATE_TRANSITION` |
| Cùng key nhưng request intent khác | `409 IDEMPOTENCY_KEY_REUSED` |
| Operation cùng key đang chạy | `409 OPERATION_IN_PROGRESS` hoặc `202` theo policy |

**Cùng key và cùng request đã hoàn tất** có thể được replay kết quả theo hợp đồng, ngay cả khi hiện item đã ACTIVE. Điều này khác một request publish **mới** với key khác và ETag cũ: phải áp precondition/state rules theo policy.

## 23. Archive: ngừng dùng cho giao dịch mới mà giữ lịch sử

```http
POST /v1/catalogs/cat_warehouse/items/itm_8f7d/archive HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "itm_8f7d-r5-editor-v1"
Idempotency-Key: archive-item-8f7d-intent-0001
Accept: application/json
```

Success theo lựa chọn contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r6-editor-v1"

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "status": "ARCHIVED",
  "revision": 6,
  "archivedAt": "2026-11-27T11:00:00Z"
}
```

Archive không xóa ID/code hoặc lịch sử giao dịch. Hệ thống tiêu thụ danh mục cần hiểu:

- Item ARCHIVED không được chọn cho đơn/đăng ký mới.
- Đơn cũ vẫn tham chiếu `itemId`/code được, qua **lịch sử đã lưu hoặc endpoint được quyền**.
- Partner public list mặc định không trả archived; detail cho archived cần chính sách quyền/historical access rõ.
- Không tự thay item archived bằng một item mới cùng code.
- Archive có audit event và, nếu tích hợp dựa trên events, có `CatalogItemArchived`.
- Không mặc định “DELETE” hay biến `404` thành xóa thật.

## 24. Category tree: quan hệ và cycle detection

Ví dụ:

```text
catalog: cat_warehouse
category: handling
  category: lifting
    item: FORKLIFT_3T
  category: pallets
    item: PALLET_PLASTIC
category: services
  category: inspection
    item: SAFETY_INSPECTION
```

Yêu cầu:

1. `parentCategoryId` nếu có phải thuộc **cùng catalog** và tenant.
2. Category không được là ancestor của chính nó (cycle).
3. Có thể đặt **max hierarchy depth** để bảo vệ hiệu năng.
4. Không archive category đang chứa item ACTIVE mà không có quy trình xử lý/di chuyển.
5. Không xóa vật lý category đang được tham chiếu bởi lịch sử.
6. Mỗi category code có scope và normalization rõ.
7. Sort trong cây và cách truy subtrees phải được công bố.
8. Nếu list categories hỗ trợ parent filter, filter đó phải được authorize trước khi query.

### Vì sao không nhận cây JSON bất kỳ rồi lưu?

Một payload nested cực sâu có thể gây stack overflow/recursive queries và bảo mật authorization phức tạp. Trong v1, quản lý category đơn lẻ bằng resource IDs và transaction constraints giúp kiểm soát rủi ro. Bulk tree mutation có thể là một workflow riêng với dry-run/validation khi thật sự cần.

## 25. GET collection và contract pagination

Yêu cầu:

```http
GET /v1/catalogs/cat_warehouse/items?limit=2&status=ACTIVE&categoryId=category_lifting HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "itm_8f7d",
      "code": "FORKLIFT_3T",
      "name": {"vi": "Xe nâng 3 tấn"},
      "categoryId": "category_lifting",
      "status": "ACTIVE",
      "updatedAt": "2026-11-27T10:00:00Z"
    },
    {
      "id": "itm_8f8a",
      "code": "FORKLIFT_1T",
      "name": {"vi": "Xe nâng 1 tấn"},
      "categoryId": "category_lifting",
      "status": "ACTIVE",
      "updatedAt": "2026-11-27T09:30:00Z"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "nextCursor": "opaque_cursor_abc",
    "hasNextPage": true
  }
}
```

Đây là **list projection** được khai khác detail response. Phải công bố schema list item rõ, không bắt consumer đoán liệu list có đủ fields như GET detail.

Trang tiếp:

```http
GET /v1/catalogs/cat_warehouse/items?limit=2&status=ACTIVE&categoryId=category_lifting&cursor=opaque_cursor_abc HTTP/1.1
Authorization: Bearer <access-token>
```

### Policy pagination ví dụ

| Thuộc tính | Contract |
|---|---|
| `limit` | Integer 1–100; default 25 |
| `status` | Mặc định ACTIVE; DRAFT/ARCHIVED chỉ với quyền phù hợp |
| `categoryId` | Filter exact theo category cùng catalog |
| `q` | Optional search trên code và tên; max 100 ký tự |
| Sort | `updatedAt DESC, id DESC` |
| `nextCursor` | Opaque string hoặc null |
| `hasNextPage` | Boolean |
| Cursor TTL | Ví dụ 15 phút |
| Scope | Tenant, catalog, filters, sort, authorization |
| Invalid/expired | Mã lỗi máy đọc được |
| Consistency | Không hứa snapshot khi dataset đang đổi nếu không có snapshot |

**Code `q` và semantics search** cần giới hạn rõ: trong ca này tìm theo substring/token đơn giản và sort vẫn theo updatedAt; không ngầm đổi sort theo relevance mà không công bố.

## 26. Cursor keyset và thứ tự ổn định

Nếu sort chỉ theo `updatedAt DESC`, hai records cập nhật cùng thời điểm có thể trùng/bỏ sót ở ranh giới. Sử dụng tie-breaker unique `id DESC`.

SQL ý tưởng:

```sql
SELECT id, code, status, updated_at
FROM catalog_items
WHERE tenant_id = :authorized_tenant
  AND catalog_id = :catalog_id
  AND status = 'ACTIVE'
  AND category_id = :category_id
  AND (
    updated_at < :cursor_updated_at
    OR (
      updated_at = :cursor_updated_at
      AND id < :cursor_item_id
    )
  )
ORDER BY updated_at DESC, id DESC
LIMIT :page_size_plus_one;
```

Đây là **truy vấn minh họa**, chưa bao gồm search `q`, indexes, collation, null handling hoặc authorization by field. Điều quan trọng: **tenant/catalog/filters nằm trong query trước pagination**, cursor được xác thực/bind scope; không dùng cursor của tenant khác để lấy dữ liệu.

### Cursor không bảo đảm snapshot

`updatedAt` có thể thay đổi giữa pages, khiến item chuyển vị trí. Keyset làm duyệt ổn định hơn offset trong một số tình huống nhưng **không bảo đảm không trùng/không thiếu trên tập đang cập nhật**. Nếu client cần full consistent snapshot, phải có snapshot token/read timestamp hoặc cơ chế dữ liệu chuyên biệt. Đừng hứa “đọc đúng mỗi item một lần” từ một API collection bình thường.

## 27. Trường hợp đồng bộ ERP: list khác change feed

ERP thường cần hai nhu cầu:

1. **Đồng bộ ban đầu:** lấy toàn bộ items đang ACTIVE.
2. **Đồng bộ gia tăng:** biết item nào thay đổi trạng thái, tên hoặc thuộc tính.

Một list cursor có TTL 15 phút **không phải checkpoint durable cho hệ thống chạy hàng tháng**. Có thể thiết kế thêm một API dành cho changes ở giai đoạn sau, ví dụ:

```http
GET /v1/catalogs/cat_warehouse/changes?since=opaque_change_token HTTP/1.1
Authorization: Bearer <access-token>
```

Nhưng **endpoint này chưa nằm trong phạm vi triển khai v1 của ca**. Nó thể hiện một yêu cầu cần đưa vào backlog và thiết kế riêng: change token retention, thứ tự và deletion/archival events, at-least-once delivery, dedupe, authorization và cách xử lý khi token hết hạn.

### Nếu tạm thời chỉ có list

- Client xử lý từng page, dedupe theo stable ID.
- Có thể định kỳ quét lại cả list khi dữ liệu nhỏ; hiểu giới hạn snapshot.
- Cần API detail/historical references cho các item đã archive.
- Không dùng `updatedAt > lastSeenAt` một cách tùy tiện khi timestamp cùng nhau, clock skew và updates cạnh tranh.
- Nếu cần completeness mạnh, **phải làm rõ yêu cầu trước khi cam kết**; không che thiếu hụt bằng mô tả “cursor đảm bảo đồng bộ”.

## 28. Error contract: cùng mã lỗi, cùng cách khắc phục

Một API cho tích hợp cần **HTTP status + machine-readable code + semantics** nhất quán. Ví dụ Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_028c

{
  "type": "https://api.example.test/problems/catalog-code-conflict",
  "title": "Catalog item code already exists",
  "status": 409,
  "code": "CATALOG_ITEM_CODE_CONFLICT",
  "detail": "The code is already in use in this catalog.",
  "requestId": "req_028c"
}
```

**Không phải lúc nào nên trả ID của item xung đột**: caller có thể không có quyền biết item đã tồn tại hoặc đang DRAFT. Chỉ cung cấp liên kết khi đã kiểm tra quyền và chính sách tiết lộ thông tin.

### Bảng lỗi cần công bố

| HTTP | `code` ví dụ | Lý do | Client nên làm gì |
|---|---|---|---|
| `400` | `INVALID_QUERY` | Cursor/filter hoặc syntax sai | Sửa query |
| `401` | `UNAUTHENTICATED` | Thiếu token/hết hạn/sai audience | Refresh/authenticate |
| `403` | `FORBIDDEN` | Thiếu action/resource permission | Không retry mù |
| `404` | `RESOURCE_UNAVAILABLE` | Không thấy hoặc bị che theo policy | Kiểm tra ID/quyền, không enumeration |
| `409` | `CATALOG_ITEM_CODE_CONFLICT` | Code unique conflict | Dùng code khác hoặc tra theo quyền |
| `409` | `INVALID_STATE_TRANSITION` | Publish/archive sai state | GET state và đổi workflow |
| `409` | `IDEMPOTENCY_KEY_REUSED` | Same key, request khác | Sửa client, không retry nóng |
| `409` | `OPERATION_IN_PROGRESS` | Same key đang xử lý | Poll/chờ theo policy |
| `412` | `STALE_ITEM_VERSION` | `If-Match` không còn đúng | GET và reconcile |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | PATCH body không đúng Content-Type | Gửi Merge Patch |
| `422` | `ITEM_VALIDATION_FAILED` | Field values/business constraints không hợp lệ | Sửa payload |
| `422` | `ITEM_NOT_PUBLISHABLE` | Thiếu required fields/invalid category | Bổ sung dữ liệu |
| `428` | `IF_MATCH_REQUIRED` | Thiếu precondition bắt buộc | GET ETag rồi thử thao tác |
| `429` | `REQUEST_RATE_LIMITED` | Quota vượt | Theo `Retry-After`/backoff |
| `503` | `SERVICE_UNAVAILABLE` | Service/dependency tạm thiếu năng lực | Retry trong budget, write outcome có thể UNKNOWN |

Mã HTTP cụ thể cho `INVALID_QUERY`, `ITEM_VALIDATION_FAILED` và những lỗi khác là **lựa chọn contract của ví dụ**, không phải quy tắc duy nhất của mọi API.

### Field errors

```json
{
  "type":"https://api.example.test/problems/validation",
  "title":"Item validation failed",
  "status":422,
  "code":"ITEM_VALIDATION_FAILED",
  "fieldErrors":[
    {"path":"/attributes/maxLoadKg","code":"INVALID_RANGE"},
    {"path":"/name/vi","code":"REQUIRED_BEFORE_PUBLISH"}
  ]
}
```

Giữ `fieldErrors[].path` theo một quy ước rõ (ví dụ JSON Pointer) và **không bắt client parse `detail` theo ngôn ngữ tự nhiên**. Không phản chiếu input chứa dữ liệu nhạy cảm vào error body.

## 29. HTTP validation và giới hạn dữ liệu

Một policy minh họa:

| Trường/vùng | Rule | Lý do |
|---|---|---|
| `code` | 2–40 ký tự, theo regex đã định | Uniqueness và interop |
| `name.vi` | 1–200 Unicode characters khi publish | Hiển thị, bảo vệ data quality |
| `description` | ≤2.000 ký tự, optional | Tránh payload khổng lồ |
| `categoryId` | Cùng catalog, category ACTIVE khi publish | Referential integrity |
| `attributes` | Max 20 keys, typed per category | Chi phí và schema consistency |
| `q` | Max 100 ký tự | Search abuse protection |
| `limit` | 1–100 | Query cost cap |
| HTTP body | Ví dụ max 64 KiB | API ingress protection |
| Rate | Ví dụ 120 reads/phút/client-tenant | Capacity/fairness |

Cần phân biệt **UTF-8 bytes** với Unicode characters, và **nullable** với optional/missing. Các giới hạn phải đo/đưa vào OpenAPI và gateway sao cho phù hợp. Nếu max HTTP body gateway 64 KiB nhưng docs bảo 128 KiB, đó là documentation drift.

### Không chỉ validate phía client

Client có thể bỏ qua UI, gửi trực tiếp API hoặc tạo JSON không chuẩn qua SDK. Server phải kiểm tra fields, content type, size, types, enum, object depth và những quan hệ nghiệp vụ.

## 30. Bảo mật: test IDOR/BOLA ngay trong ca thiết kế

Một đường dẫn:

```text
GET /v1/catalogs/cat_A/items/itm_B
```

Nếu `itm_B` thuộc catalog B, API **không được** trả nó chỉ vì actor có `catalog:read` trên catalog A. Cần scope **cả catalog và item**.

### Bốn lớp kiểm tra

1. **Authentication:** token/session/principal hợp lệ.
2. **Action permission:** caller có quyền đọc, ghi, publish hay archive?
3. **Resource relationship:** item/category thuộc đúng catalog/tenant?
4. **State/field permissions:** DRAFT, ARCHIVED và internal attributes có được xem/sửa không?

SQL conceptual:

```sql
SELECT i.*
FROM catalog_items i
JOIN catalogs c ON c.id = i.catalog_id
WHERE i.id = :item_id
  AND i.catalog_id = :authorized_catalog_id
  AND i.tenant_id = :authorized_tenant_id
  AND c.tenant_id = :authorized_tenant_id;
```

Câu SQL mới chỉ minh họa scoping. Kiểm tra quyền actor/action/field phải được thực hiện tại policy boundary/DB phù hợp; RLS có thể bổ sung nhưng không thay domain authorization.

### Danh sách, search, count

Nếu query trước hết lấy 100 items toàn hệ thống rồi mới lọc quyền trong application, caller có thể nhận page thiếu, count sai, timing leakage hoặc kết quả bỏ sót. **Áp filter quyền ở query trước limit/cursor/count**, không dùng client-supplied tenant ID.

## 31. Retry, idempotency và race condition

Một client POST với key K, server commit item, nhưng response `201` bị mất:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Catalog API
  participant D as Database
  C->>A: POST /items, Idempotency-Key K
  A->>D: Atomic claim K + insert item
  D-->>A: Commit itm_8f7d
  A--xC: Response 201 mất
  C->>A: Retry same request and K
  A-->>C: Replayed existing result (no new item)
```

### Cần công bố

- Key scope ví dụ: `tenant + client + operation + key`.
- Fingerprint gồm method/route/normalized business request.
- Retention tối thiểu ví dụ 24 giờ sau ghi nhận.
- Cùng key/cùng request: replay result hoặc operation status đúng hợp đồng.
- Cùng key/khác request: `409 IDEMPOTENCY_KEY_REUSED`.
- Cùng key khi operation chưa xong: `409 OPERATION_IN_PROGRESS` hoặc `202` có status URL.
- Sau TTL, không còn request replay guarantee; unique `(catalogId, code)` vẫn ngăn tạo một code trùng, **nhưng caller phải đối soát item đã có**.
- Replay phải còn kiểm tra identity/tenant/resource authorization thích hợp.

### Unique constraint là tầng bảo vệ bổ sung

Chỉ có câu lệnh “kiểm tra code chưa tồn tại” rồi insert là có race. Đặt **unique index/constraint** trên `(catalog_id, normalized_code)` và xử lý collision thành error 409 có semantics rõ. Idempotency key và unique code bảo vệ **hai loại trùng khác nhau**.

### Publish cũng cần chống thao tác lặp

Nếu cùng K replay sau publish thành công, có thể trả lại kết quả theo contract. Nếu publisher gửi key mới khi item đã ACTIVE, đó là transition mới không hợp lệ; xử lý status/ETag theo policy, không tạo event `Published` thứ hai.

## 32. Caching và conditional requests

Read-heavy catalog là ứng viên caching, nhưng **dữ liệu theo tenant và role** cần thận trọng.

| Trường hợp | Chiến lược có thể chọn | Nguy cơ |
|---|---|---|
| GET item public trong một tenant | Private cache + ETag | Đọc stale sau publish/archive |
| GET editor DRAFT | `no-store` hoặc private revalidation | Rò draft sang partner |
| GET list ACTIVE có filters | Cursor-bound responses, ngắn TTL nếu dùng cache | Lẫn filter/tenant hoặc invalidation khó |
| Shared CDN cache | Chỉ khi representation và quyền cho phép | Rò cross-tenant data |
| POST/PATCH/publish/archive | Không cache response ngoài quy tắc cụ thể | Replay sai hoặc stale state |

Nếu server trả `ETag`, strong validator phải phù hợp **representation bytes**. Không dùng một strong ETag chung cho editor response có private fields và partner response khác nội dung.

### Invalidation

Một item được ARCHIVED có thể vẫn nằm trong client cache hoặc search index. Contract phải nói:

- Dữ liệu list được coi mới tới đâu, có TTL hoặc invalidation nào?
- Ứng dụng đặt hàng nên kiểm tra item ACTIVE **tại thời điểm tạo giao dịch**, không tin vào cached catalog cũ.
- If-None-Match GET cần kiểm tra authorization, không dùng 304 để lộ resource.
- Khi thay thuộc tính, ETag/detail và các search/index caches cần được xử lý nhất quán.
- Nếu dùng event notification, webhook **không tự đảm bảo mọi consumer cập nhật tức thời**.

## 33. Nhất quán dữ liệu và index search

Một thiết kế có thể lưu catalog canonical trong DB, còn `q` dùng search index cập nhật bất đồng bộ:

```mermaid
flowchart LR
  A["POST/PATCH/Publish"] --> B["Canonical Catalog DB"]
  B --> C["Transactional outbox"]
  C --> D["Search index updater"]
  C --> E["Change event publisher"]
  F["GET /items/{id}"] --> B
  G["GET /items?q=..."] --> D
```

### Phải công bố consistency thực tế

- `GET detail` có thể đọc trạng thái đã commit nếu backend chọn read-your-writes trên nguồn chính.
- `GET list/search` có thể bị trễ do index/outbox.
- Nếu dùng replica, ngay cả detail có thể có replication lag; **đừng hứa read-your-writes mà implementation không đảm bảo**.
- Một mục ACTIVE vừa publish có thể chưa xuất hiện trong kết quả tìm kiếm; client nên dùng detail/status khi cần xác nhận cụ thể.
- Archive có thể bị trễ ở search index; **hệ thống thực thi giao dịch** phải kiểm tra canonical state, không dựa vào search result để cấp quyền hoặc cho chọn resource mới.

Có thể đặt freshness SLO cho index sau đo thực tế; không tự ghi một cam kết “chắc chắn trong 1 giây” mà không có instrumentation.

## 34. Events, webhook và audit sau publish

Một consumer có thể muốn nhận event khi item được công bố/thay đổi:

```json
{
  "eventId":"evt_catalog_81",
  "eventType":"catalog.item.published",
  "schemaVersion":"1.0",
  "occurredAt":"2026-11-27T10:00:00Z",
  "catalogId":"cat_warehouse",
  "itemId":"itm_8f7d",
  "itemRevision":5
}
```

Đây là **đề xuất sự kiện nếu có nhu cầu**, không bắt buộc trong API v1. Để triển khai an toàn cần:

- Chỉ phát sau khi transaction nghiệp vụ commit.
- Dùng **transactional outbox** hoặc cơ chế bền tương đương tránh commit mà mất event.
- Event ID ổn định cho **một occurrence**, delivery ID riêng cho mỗi webhook attempt.
- Consumers xử lý **at-least-once/out-of-order** nếu delivery contract như vậy; inbox dedupe theo event ID và xử lý revision.
- Signature/secret rotation, retry, ACK, dead-letter queue và retention được công bố.
- Không đưa editor-only fields hoặc PII vào payload partner.
- Nếu thông điệp phát tới tenant khác, phải kiểm soát subscription authorization.

### Audit khác webhook

Audit ghi **ai publish, với quyền nào, đối tượng nào, outcome COMMITTED**, chịu retention/integrity theo chính sách. Webhook gửi **thông tin thay đổi cho consumer**, có thể bị giao lại, trễ hoặc không đến nếu receiver ngừng hoạt động. **Không dùng delivery logs của webhook thay audit**.

## 35. OpenAPI tối thiểu cho những điểm cốt lõi

Một trích đoạn OpenAPI 3.1 giúp máy kiểm tra request/response của list và create:

```yaml
openapi: 3.1.0
info:
  title: Example Resource Catalog API
  version: 1.0.0
  description: >
    Example contract. See developer guides for lifecycle,
    tenant authorization, cursor expiry, retry and idempotency.
servers:
  - url: https://api.example.test
paths:
  /v1/catalogs/{catalogId}/items:
    parameters:
      - name: catalogId
        in: path
        required: true
        schema: {type: string}
    get:
      operationId: listCatalogItems
      security:
        - bearerAuth: []
      description: >
        Ordered by updatedAt DESC, id DESC. Default status ACTIVE.
        Cursor is opaque and scoped to tenant, catalog and filters.
      parameters:
        - name: status
          in: query
          schema:
            type: string
            enum: [DRAFT, ACTIVE, ARCHIVED]
            default: ACTIVE
          description: DRAFT/ARCHIVED require additional permissions
        - name: categoryId
          in: query
          schema: {type: string}
        - name: q
          in: query
          schema: {type: string, maxLength: 100}
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 25
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        '200':
          description: Page of visible catalog items
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ItemPage'
        '400':
          description: Invalid query or cursor
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '429':
          description: Rate limited
    post:
      operationId: createCatalogItem
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateItem'
      responses:
        '201':
          description: Draft item created
          headers:
            Location:
              schema: {type: string}
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Item'
        '409':
          description: Code or idempotency conflict
        '422':
          description: Invalid item input
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateItem:
      type: object
      additionalProperties: false
      required: [code, categoryId, unit]
      properties:
        code: {type: string, minLength: 2, maxLength: 40}
        name:
          type: object
          additionalProperties: {type: string}
        description:
          type: [string, 'null']
          maxLength: 2000
        categoryId: {type: string}
        unit:
          type: string
          enum: [piece, kg, hour, service]
        attributes:
          type: object
          maxProperties: 20
    Item:
      type: object
      required: [id, catalogId, code, categoryId, unit, status, revision]
      properties:
        id: {type: string}
        catalogId: {type: string}
        code: {type: string}
        name:
          type: object
          additionalProperties: {type: string}
        description: {type: [string, 'null']}
        categoryId: {type: string}
        unit: {type: string}
        attributes: {type: object}
        status:
          type: string
          enum: [DRAFT, ACTIVE, ARCHIVED]
        revision: {type: integer, minimum: 1}
        createdAt: {type: string, format: date-time}
        updatedAt: {type: string, format: date-time}
    ItemPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Item'
        pageInfo:
          type: object
          required: [limit, hasNextPage, nextCursor]
          properties:
            limit: {type: integer}
            hasNextPage: {type: boolean}
            nextCursor: {type: [string, 'null']}
```

Đây là **một mẫu tối thiểu**, chưa diễn đạt mọi endpoint, scopes resource-level, full error schemas, examples, ETag semantics, publish/archive, field validation theo category và contract cho role-specific projections. Trong production, phải hoàn thiện schema list item thay vì tham chiếu detail `Item` nếu thực sự trả projection ngắn, và thêm operation definitions đầy đủ.

**OpenAPI không tự bảo đảm** uniqueness, state machine, tính nhất quán của search hay Idempotency-Key retention. Những điều này cần văn bản giải thích và contract/integration tests.

## 36. Review thiết kế bằng quyết định và bằng chứng, không bằng sở thích

Trước khi phát hành contract, nhóm nên ghi **những quyết định không hiển nhiên**:

| Quyết định | Vì sao chọn | Phương án khác | Điều cần xác minh |
|---|---|---|---|
| Mỗi catalog thuộc một tenant | Giảm phức tạp cô lập dữ liệu v1 | Catalog toàn cục/chia sẻ | Đối tác có thật sự cần shared catalog? |
| Item type không phải physical asset | Tránh trộn domain inventory | Một entity bao mọi thứ | Owner nghiệp vụ và lifecycle khác nhau |
| Code immutable | Bảo toàn reference ERP | Cho rename với aliases | Có yêu cầu đổi code và migration không? |
| DRAFT→ACTIVE→ARCHIVED | Kiểm soát public visibility | Boolean `enabled` | Có cần nhiều mức phê duyệt? |
| POST action publish/archive | Giữ guard/state semantics | PATCH status | SDK có hiểu operation không? |
| Soft archive, không hard delete | Giữ lịch sử tham chiếu | DELETE vật lý | Retention/quyền xóa dữ liệu áp dụng? |
| Cursor, max 100 | Bảo vệ tải và dữ liệu lớn | Offset pagination | Consumer cần random page không? |
| If-Match khi sửa | Tránh lost update | Last-write-wins | Consumer có đọc ETag và xử lý 412? |
| Idempotency-Key create | Chống retry tạo trùng | Chỉ unique code | Cần xử lý intent body khác nhau |
| Public status ACTIVE mặc định | Tránh lộ draft | API admin riêng | View caching và quyền có rõ không? |

**Mỗi quyết định có một lý do và một giả định**, không phải “chuẩn REST bắt buộc”. Nếu giả định thay đổi, cần xem lại hợp đồng và migration cost.

## 37. Review theo ba journey của consumer

### Journey A: đối tác tra cứu danh mục để nhập vào ERP

1. Lấy token có `catalog:read` trên catalog được cấp.
2. Gọi `GET /v1/catalogs/{catalogId}/items?status=ACTIVE&limit=50`.
3. Lặp lại với `nextCursor` đến khi `null`.
4. Lưu `id/code` làm foreign reference và tên để hiển thị.
5. Khi code không còn xuất hiện ở list ACTIVE, **không tự xóa lịch sử ERP**; tra lifecycle policy hoặc thay đổi từ event/change feed.
6. Nếu cursor hết hạn, bắt đầu lại/dedupe; không tự giải mã token.
7. Khi có `429`, tôn trọng `Retry-After`, budget và quota.

**Rủi ro:** list traversal không phải snapshot. Với dữ liệu quan trọng, cần requirements và hợp đồng sync mạnh hơn.

### Journey B: quản trị tạo và xuất bản một item

1. Chọn code, category và thuộc tính.
2. `POST /items` với Idempotency-Key → `201 DRAFT`.
3. Nếu response timeout, retry **cùng logical key và payload**, không tạo key mới.
4. `GET /items/{id}` lấy ETag.
5. `PATCH` trường được phép với `If-Match`; khi 412, giải quyết conflict.
6. Actor có `catalog:publish` gửi `POST /publish` với ETag/key.
7. Server kiểm tra category/required fields/state/authorization trong transaction.
8. GET detail xác nhận ACTIVE; search index/event có thể trễ theo policy.

**Rủi ro:** một admin có thể tạo nhưng không có quyền publish, và **POST create chưa hề công bố item**.

### Journey C: đối tác xử lý item đã ARCHIVED

1. ERP đã lưu `itemId` trong đơn cũ.
2. API archive item và không trả nó trong list ACTIVE nữa.
3. Khi hiển thị lịch sử, ERP cần access tới thông tin đã lưu tại thời điểm giao dịch hoặc một **historical detail contract có phân quyền**.
4. Khi tạo đơn mới, domain giao dịch phải kiểm tra trạng thái canonical ACTIVE; cache danh mục cũ không được phép “hợp thức hóa” item ARCHIVED.
5. Không dùng lại `code` của item đã archive để tránh tham chiếu lịch sử sang đối tượng mới.

**Rủi ro:** “xóa khỏi danh sách đang sử dụng” khác “xóa khỏi cơ sở dữ liệu và mọi tham chiếu”.

## 38. So sánh các phương án thiết kế phổ biến

| Vấn đề | Phương án A | Phương án B | Lựa chọn trong ca |
|---|---|---|---|
| Tạo item | Client gửi `PUT /items/{code}` | Server tạo ID qua `POST /items` | POST vì server cấp ID, code unique |
| Cập nhật | PUT thay toàn bộ | PATCH sửa phần được phép | PATCH Merge Patch + If-Match |
| Chuyển trạng thái | PATCH `status` | POST publish/archive action | Action route để giữ guard |
| Xóa | DELETE item | Archive giữ lịch sử | Archive |
| List | Offset `page=N` | Cursor/keyset | Cursor với sort stable |
| Search | Chính DB query | Async search index | Có thể bắt đầu DB; nếu dùng index cần công bố lag |
| Đồng bộ | Quét lại list định kỳ | Change feed/snapshot | V1 list; change feed cần review riêng |
| Concurrency | Last-write-wins | ETag/If-Match | ETag để tránh mất sửa |
| Tách dữ liệu | DB riêng mỗi version | Shared canonical domain + adapters | Canonical domain, versioned contract |
| Realtime update | Client poll | Event/webhook | Chỉ khi có nhu cầu và security review |

Không có một phương án chiến thắng mọi trường hợp. Review phải cân nhắc **khả năng client thực hiện, độ tin cậy, chi phí vận hành, quyền và tương thích**.

## 39. Kiểm tra nguyên tắc “API là hợp đồng” qua từng tầng

```mermaid
flowchart TD
  C["Consumer ERP / Partner / Admin"] --> G["Gateway: authn, quotas, routing"]
  G --> A["API adapter: version, schema, errors"]
  A --> P["Authorization policy + domain commands"]
  P --> D[("Canonical catalog DB")]
  P --> O["Transactional audit/outbox"]
  O --> E["Search index / events"]
  G -.-> T["Metrics and request logs"]
  A -.-> T
  P -.-> T
```

Phân chia trách nhiệm:

- **Gateway:** TLS, coarse routing, token verification tùy cấu hình, rate limiting và request size.
- **API adapter:** map representation, HTTP status, input schema, content negotiation.
- **Domain/application service:** authorization trên từng object/action/field, state transitions, revision, business constraints.
- **Database:** atomicity, uniqueness, referential integrity, transaction.
- **Outbox/relay:** phát sự kiện và audit theo consistency/retention policy.
- **Observability:** logs/traces/metrics cho vận hành, không thay audit.
- **Consumer:** xử lý retry, pagination, version compatibility theo hợp đồng công bố.

Không nên dựa duy nhất vào gateway để authorize item ID, vì gateway thường không biết **quan hệ item–catalog–tenant** và trạng thái publication. Ngược lại, không nên bắt consumer suy lỗi DB hoặc thao tác transaction nội bộ từ HTTP response.

## 40. Pseudocode concurrency: điều kiện cùng một transaction

Giả sử DB có `revision`. Một update có thể dùng điều kiện CAS:

```sql
BEGIN;

UPDATE catalog_items
SET description = :new_description,
    revision = revision + 1,
    updated_at = :now
WHERE id = :item_id
  AND catalog_id = :authorized_catalog_id
  AND tenant_id = :authorized_tenant_id
  AND revision = :expected_revision
  AND status IN ('DRAFT', 'ACTIVE');

-- Nếu affected rows != 1: rollback và phân loại 404/412/409
-- dựa trên quyền, revision và state, không tiết lộ cross-tenant details.

INSERT INTO audit_outbox (
  audit_event_id, operation_id, event_type, payload
) VALUES (
  :audit_event_id, :operation_id,
  'CATALOG_ITEM_UPDATED', :redacted_audit_data
);

COMMIT;
```

Đây là **SQL conceptual**: cần chỉ ghi audit khi update thực sự thành công, xử lý affected rows trước INSERT, đảm bảo constraints, transaction rollback và không rò resource existence. Để dùng ETag, API phải chuyển `If-Match` thành **điều kiện domain revision tương ứng**, không nhầm strong ETag giữa các representations khác nhau.

### Tranh chấp publish và edit

Nếu editor PATCH r4→r5 và publisher đồng thời cố publish với ETag r4, một trong các thao tác phải nhận **412** theo policy. Publisher cần GET lại item r5 và xác minh thuộc tính trước khi gửi publish mới. **Không được dùng phiên bản cũ để publish dữ liệu đã thay đổi mà publisher chưa thấy**.

## 41. Ma trận kiểm thử hợp đồng ở mức request-response

| Kịch bản | Request/tiền điều kiện | Kỳ vọng |
|---|---|---|
| GET ACTIVE hợp lệ | Reader đúng catalog | `200`, field projection đúng |
| GET DRAFT bằng partner | Không có quyền draft | `404`/`403` theo non-disclosure policy |
| GET item sai catalog | ID thuộc catalog khác | Không lộ dữ liệu; auth test đạt |
| GET list | `limit=100` | Đạt max nếu quota cho phép |
| GET list | `limit=101` | Validation error code, không query quá tải |
| Filter/sort/cursor | Cursor khác filter | Invalid cursor; không trộn scope |
| Cursor expired | Hết TTL | Error riêng + hướng restart |
| POST create hợp lệ | Code chưa tồn tại, editor có quyền | 201, Location, ETag, DRAFT |
| POST tạo trùng code | Key mới, cùng code | 409 code conflict |
| POST cùng key/payload | Retry sau mất response | Một item, kết quả replay theo policy |
| POST cùng key/payload khác | Intent khác | Conflict, không tạo item |
| PATCH hợp lệ | Editor, ETag hiện tại | 200, revision tăng |
| PATCH thiếu If-Match | Precondition required | 428 |
| PATCH ETag stale | Revision đã thay đổi | 412, không mất update |
| PATCH `status` | Field không cho update | Validation/forbidden field theo contract |
| Publish valid | Publisher, DRAFT đủ điều kiện | ACTIVE, event/audit đúng |
| Publish thiếu name/category | Invariant fail | 422 ITEM_NOT_PUBLISHABLE |
| Publish thiếu quyền | Editor không publisher | 403, không đổi state |
| Archive ACTIVE | Authorized publisher | ARCHIVED và không có trong active list |
| Archive DRAFT | Nếu policy cho abandon | Chuyển ARCHIVED có audit |
| Archive ARCHIVED lần mới | Invalid state (trừ replay cùng key) | Error theo contract |
| DELETE item | Method không hỗ trợ | 405 + Allow phù hợp |
| Unauthorized tenant | Bất kỳ route | Không lộ item/count/category |
| Xem item qua ETag | If-None-Match khớp, có quyền | 304 |
| GET If-None-Match sai quyền | Partner không xem DRAFT | Không trả 304 làm lộ |
| Body/complexity limit | Payload vượt cap | 413/422 theo policy |
| Rate limit | Vượt quota | 429, Retry-After nếu công bố |

**Cần kiểm tra cả success lẫn error semantics.** Một contract test chỉ so JSON happy path không phát hiện được lỗi state machine, IDOR hoặc lost update.

## 42. Ma trận kiểm thử dữ liệu và nghiệp vụ

| Bất biến | Tình huống gây lỗi | Cách kiểm chứng |
|---|---|---|
| Unique code trong catalog | Hai POST song song cùng code | Unique constraint + một kết quả conflict |
| Cross-catalog foreign key | Category thuộc catalog khác | 422/404 và không ghi item |
| No category cycles | Chuyển cha thành con của hậu duệ | Reject atomic |
| Publish guard | Item thiếu `name.vi` | Không ACTIVE, error rõ |
| Archived code reserved | Tạo item mới dùng code đã archive | Conflict |
| Revision monotonic | Hai PATCH cùng ETag | Chỉ một update commit; một 412 |
| Event once per business transition | Retry publish cùng key | Một event occurrence; multiple delivery allowed |
| No mass assignment | POST có `tenantId/status` | Reject/ignore theo strict contract; không vượt quyền |
| Correct history | Archive item đang được tham chiếu | Đơn cũ còn hiểu item, không tạo đơn mới |
| Correct tenant count | GET list/count trên hai tenants | Không lộ tổng số của tenant khác |
| Search eventual consistency | Publish rồi query index | Hành vi đúng policy freshness |
| Caching isolation | Editor xem DRAFT, partner thử URL | Không có response leakage |
| Replay after TTL | Same create intent rất muộn | Không double business code; có reconciliation |
| Audit completeness | Transaction commit nhưng relay lỗi | Outbox còn record, sau đó gửi đúng |
| Consumer compatibility | Thêm optional field/enum | SDK cũ chạy test theo policy |

Trong trường hợp một test khó làm deterministic (đặc biệt eventual consistency và race), nên dùng **test controls/fault injection** ở môi trường được phép, không đợi sự cố ngẫu nhiên.

## 43. Kiểm thử với các lỗi vận hành thường gặp

```mermaid
flowchart TD
  A["Integration test scenario"] --> B{"Fault injected"}
  B -->|Commit then lost response| C["Retry same key, one item"]
  B -->|Concurrent PATCH| D["One success, one 412"]
  B -->|Outbox relay down| E["Commit durable, eventual delivery"]
  B -->|Search index lag| F["GET detail vs list freshness contract"]
  B -->|Auth policy revoked| G["No data leak even with old cursor"]
  B -->|429/503| H["Backoff; no retry storm"]
```

Các bài thử cần đặt câu hỏi:

1. Nếu response `201` biến mất ngay sau commit, client có tra được item đã tạo không?
2. Nếu process restart khi publish, audit/outbox có giữ được trạng thái chính xác không?
3. Nếu DB connection timeout, API có **biết chắc** transaction commit hay không?
4. Nếu permission của user bị thu hồi giữa hai pages, cursor cũ có bị từ chối không?
5. Nếu event được giao lại nhiều lần, consumer có xử lý duplicate đúng không?
6. Nếu category ARCHIVED sau khi item ACTIVE, invariant có còn giữ không?
7. Nếu API quota service lỗi, hệ thống fail-open hay fail-closed theo chính sách nào?
8. Nếu một item metadata chứa chuỗi rất dài hoặc JSON sâu, quota/validation có bảo vệ?
9. Nếu một schema phiên bản mới thêm enum, strict clients cũ làm gì?
10. Nếu cached item ACTIVE giờ ARCHIVED, hệ thống tạo đơn mới có kiểm tra trạng thái authoritative không?

**Không chỉ đo số 2xx/5xx.** Một HTTP `200` trả dữ liệu sai tenant hoặc tạo state transition không hợp lệ có thể nguy hiểm hơn một `500` tạm thời.

## 44. Review performance: danh mục lớn và truy vấn khó

Giả sử một tenant có 2 triệu items, 30.000 categories và mỗi editor có quyền trên một số catalog. Những rủi ro:

- `GET /items` không page, trả quá nhiều rows.
- `OFFSET` lớn gây scan chậm.
- `q` có query complexity rất cao, wildcard không giới hạn.
- `attributes` mở tự do, index phình to.
- `GET category tree` recursive query quá sâu hoặc cycle.
- N+1 lookup category/permission cho từng item.
- `totalCount` exact tốn tài nguyên ở mọi page.
- Dữ liệu ACTIVE/DRAFT bị lọc **sau** pagination.
- Một batch gọi nhiều categories tạo nhiều queries.
- Search index lag gây hiểu lầm rằng publish thất bại.

### Đường tối ưu có căn cứ

1. Page cap, query bounds, max attribute size/depth.
2. Index aligned với tenant/catalog/status/filter/sort, xác minh bằng query plans.
3. Keyset cursor với tie-breaker và điều kiện nhất quán.
4. Authorization predicates trong query, tránh N+1 policy calls khi có thể.
5. Caching dành cho representations có quyền đúng và validators chính xác.
6. Rate/cost budgets, concurrency limits và per-tenant fairness.
7. Background import/export jobs thay vì synchronous bulk vô hạn.
8. Performance tests theo dữ liệu thực tế và biến đổi search index freshness.
9. Metrics p95/p99, error rate, DB pool, queue lag và business operation outcomes.
10. Công bố các giới hạn thật trong tài liệu, không để gateway khác OpenAPI.

**Một API nhỏ hoạt động nhanh không chứng minh thiết kế scale tốt**; kiểm tra query shape và kích thước dataset trước khi cam kết.

## 45. Changelog và tiến hóa hợp đồng

Ngay cả khi v1 đã phát hành, có thể phát sinh nhu cầu mới:

- Thêm optional `manufacturer`.
- Thêm unit `set`.
- Thêm state `SUSPENDED` khác ARCHIVED.
- Cho phép đổi code và giữ aliases.
- Cung cấp change feed cho ERP.
- Thêm category tree multi-parent.
- Chuyển từ synchronous publish sang approval workflow.

### Đánh giá thay đổi

| Thay đổi | Rủi ro |
|---|---|
| Thêm optional response field | Strict decoders có thể lỗi; privacy phải review |
| Thêm required create field | Client cũ bị 422 |
| Đổi nghĩa `code` | Tham chiếu lịch sử sai dù schema không đổi |
| Thêm enum `SUSPENDED` | Switch exhaustiveness của SDK cũ bị phá |
| Đổi sort default | Cursor sync có thể skip/duplicate |
| Chuyển publish `200` sang `202` | Client cũ tưởng đã ACTIVE |
| Giảm page max từ 100 xuống 20 | Workloads hợp lệ trước đó bị lỗi |
| Đổi auth scope | Client nhận 403; cần migration |
| Đổi cursor TTL | Scheduled jobs có thể không resume được |
| Đổi JSON Merge Patch sang JSON Patch | Thay Content-Type và semantics |

**Backward compatibility phải xét cú pháp, ngữ nghĩa và hành vi**. Một tài liệu v2 không cho phép sửa âm thầm response v1 đang hỗ trợ. Khi breaking, cần versioning/migration guide và giai đoạn chạy song song nếu consumer chưa nâng cấp đồng loạt.

## 46. Documentation package cho đối tác

Để hợp đồng có thể được sử dụng ngoài đội xây API, cần:

- **OpenAPI 3.1/reference** đầy đủ paths, methods, schemas, parameters, errors, security.
- **Quickstart** lấy token, GET list, GET detail, POST draft (admin), publish, phân trang.
- **Lifecycle guide** với trạng thái, quyền và xử lý archived historical references.
- **Pagination and consistency guide** có sort, cursor TTL, invalid/expired behavior.
- **Retry/idempotency guide** có scope, fingerprint, retention, outcome UNKNOWN.
- **Authorization guide** có tenant/catalog scopes, 403/404 non-disclosure.
- **Limits policy** gồm page max, body size, query complexity, quota và `429 Retry-After`.
- **Error catalog** với stable machine code, field errors và client action.
- **Webhook/change feed guide** nếu triển khai, có event schema/retention/replay/signature.
- **Version/changelog/deprecation policy** và SDK compatibility matrix.
- **Sandbox fixture** với DRAFT, ACTIVE, ARCHIVED, cross-catalog ID, stale ETag.
- **Support guide** lấy request ID, time, route/version, không gửi secrets.

Một developer portal chỉ liệt kê `POST /items` với JSON schema chưa đủ để một đối tác hiểu **trạng thái publish, retry, quyền, tính nhất quán và thay đổi hợp đồng**.

## 47. Buổi review thiết kế: hỏi gì để phát hiện sai sớm?

Một buổi design review không nên chỉ chiếu OpenAPI rồi hỏi “mọi người đồng ý không?”. Có thể tổ chức theo các vai trò:

| Người review | Câu hỏi phản biện |
|---|---|
| Product/domain owner | Item là **loại tài nguyên** hay vật thể cụ thể? ARCHIVED có phá lịch sử không? |
| ERP integrator | Khi đồng bộ 100.000 items, có bị thiếu vì dataset thay đổi không? |
| Security reviewer | Partner có thể thấy DRAFT qua ID khác hoặc cursor cũ không? |
| API designer | PATCH có phân biệt missing/null? Error codes có ổn định không? |
| Data architect | Unique code và FK same-catalog được bảo vệ ở DB không? |
| Reliability engineer | Retry sau response mất có tạo item/event thứ hai không? |
| SRE | Có quota, ETag, index, SLO, dashboard và runbook không? |
| Client SDK maintainer | 412/429/409 và enum mới được xử lý ra sao? |
| Audit/compliance reviewer | Ai đã publish/archive, outcome nào đã commit, retention ra sao? |
| Partner support | Có request ID, guides, sandbox, examples và migration path không? |

### Những câu hỏi phải trả lời trước khi sign-off

- Item đã ARCHIVED có được GET detail từ đối tác hay chỉ qua historical API?
- Khi cùng code tồn tại ở hai catalogs thuộc hai tenants, thế nào là unique?
- Nếu user có `catalog:write` nhưng không có `catalog:publish`, họ có tìm cách PATCH status được không?
- Nếu category bị archive đúng lúc publish item, transaction xác minh thế nào?
- Nếu cùng key được gửi sau TTL, caller biết operation đã xảy ra bằng gì?
- Nếu GET detail dùng primary nhưng list dùng search index, server công bố lag thế nào?
- Nếu sử dụng strong ETag với nhiều representations theo vai trò, ETag được tạo ra sao?
- Nếu item đang ACTIVE nhưng có dịch vụ ngoài đã lưu code, “rename code” sẽ phá gì?
- Nếu consumer yêu cầu “đồng bộ đúng mọi thay đổi”, có cần change feed hoặc snapshot contract không?
- Ai chịu trách nhiệm phát hành/migrate một breaking change?

**Câu trả lời “để code tự xử lý” không đủ** khi behavior là phần consumer phải phụ thuộc vào. Nó cần được đưa vào hợp đồng, tài liệu và tests.

## 48. Những dấu hiệu contract chưa đủ chín

| Dấu hiệu | Nguy cơ |
|---|---|
| “CRUD” là tài liệu yêu cầu duy nhất | Không rõ state, quyền và domain invariants |
| Cùng một JSON schema cho create/update/detail | Mass assignment, sai required/readOnly |
| `tenantId` lấy từ body | Cross-tenant access |
| `GET /items` không có page cap/sort | OOM, timeout, sync thiếu/trùng |
| `name` được dùng làm khóa | Rename phá consumer |
| Archive thực hiện bằng hard delete | Mất lịch sử và tham chiếu |
| `PATCH status=ACTIVE` bypass workflow | Publish thiếu validation/quyền |
| POST không có retry/idempotency | Double create khi timeout |
| Không có unique constraint code | Race khi nhiều editor tạo đồng thời |
| PATCH không có revision/If-Match | Lost update |
| `ETag` chung cho nhiều JSON khác nhau | Sai representation validator |
| 403/404 để lộ tên item ngoài quyền | Enumeration/IDOR |
| Client tự decode cursor | Thay encoding gây lỗi |
| Tuyên bố cursor = snapshot | Sai khi dữ liệu đổi |
| Một log được coi là audit chắc chắn | Có thể ghi trước commit/mất record |
| Chỉ nhìn HTTP 2xx để xác nhận publish event | Async delivery có thể trễ |
| OpenAPI ghi max 100, gateway chặn ở 50 | Documentation drift |
| Thêm enum mới không có compatibility review | SDK strict decoder lỗi |
| Một thay đổi v2 âm thầm làm v1 khác nghĩa | Client cũ không tương thích |

**Red flags không tự chỉ ra giải pháp duy nhất**, nhưng là tín hiệu cần thêm quyết định, bằng chứng hoặc bài kiểm thử.

## 49. Case study tích hợp: từ yêu cầu tới bản hợp đồng có thể đánh giá

Đặt mình vào vai nhà thiết kế API. Bộ phận nghiệp vụ đưa thêm các yêu cầu:

> Đối tác cần nhập toàn bộ danh mục thiết bị mỗi đêm; danh mục có 100.000 items và khoảng 2.000 thay đổi mỗi ngày. Quản trị viên muốn đổi tên item ACTIVE, nhưng ERP có thể vẫn đang hiển thị tên cũ. Một số item bị ngừng cung cấp và đã xuất hiện trong đơn hàng cũ. Đối tác cũng có mạng không ổn định, POST tạo item có thể bị gửi lại.

### Bước 1 — Tách câu hỏi thành nhóm

**Identity và domain**

- `itemId`, `code` có ổn định không?
- Một item ARCHIVED còn cần tra lịch sử không?
- Có cho phép rename `name` mà không đổi `code` không?

**Consistency và đồng bộ**

- “Nhập toàn bộ mỗi đêm” có yêu cầu snapshot hay chỉ kết quả gần đúng?
- Nếu cần đồng bộ không mất thay đổi, có change feed/sequence/snapshot không?
- Index search có thể trễ bao lâu?

**Reliability**

- POST retry cùng key/payload được xử lý thế nào?
- Khi response mất, client tra `operationId` hoặc item bằng code ở đâu?
- Khi hai editor sửa cùng lúc, chọn last-write-wins hay CAS/ETag?

**Security**

- Các bên có quyền trên những catalog nào?
- Đối tác có thấy DRAFT hay metadata nội bộ không?
- Một item được archive có thể được truy xuất qua historical reference ra sao?

### Bước 2 — Chốt một tập quyết định có điều kiện

| Yêu cầu | Quyết định trong bài | Phần còn cần xác nhận |
|---|---|---|
| Stable ERP reference | `id`/`code` không đổi | Quy định aliases nếu business muốn rename code |
| Đổi tên ACTIVE | PATCH có ETag, không đổi code | Hiệu lực với đơn cũ và hiển thị lịch sử |
| Ngừng sử dụng | ARCHIVE, giữ ID/code | Quyền GET historical detail |
| POST mạng chập chờn | Idempotency-Key + unique code | Retention và operation lookup |
| Hai editor | If-Match, 412, merge thủ công | UX conflict resolution |
| Nhiều items | Cursor/page cap | SLO và indexes trên dữ liệu thật |
| Nightly full sync chính xác | **Yêu cầu chưa được thỏa chỉ bằng cursor** | Cần snapshot/change feed/retention thiết kế riêng |
| Phân quyền | Scope theo actor + tenant + resource + action | Role matrix/partner agreements |
| Bên ngoài cần nhận thay đổi | Outbox/event notifications nếu triển khai | Webhook contracts, consumer readiness |

**Một review tốt có thể kết luận “chưa được phép hứa yêu cầu đồng bộ không bỏ sót”**, thay vì cố ghi trong docs một bảo đảm chưa thiết kế.

### Bước 3 — Viết acceptance test cho điểm quan trọng nhất

```text
Given:
  Tenant A owns catalog cat_A.
  Partner P has catalog:read on cat_A only.
  Editor E has catalog:write on cat_A.
  Publisher U has catalog:publish on cat_A.
  Item itm_1 is DRAFT and belongs to cat_A.

When:
  Partner P GET /v1/catalogs/cat_A/items?status=ACTIVE

Then:
  itm_1 is absent and no draft metadata is leaked.

When:
  Editor E POST /v1/catalogs/cat_A/items
  with unique code and Idempotency-Key K

Then:
  one DRAFT item is committed and Location is returned.

When:
  The same request is retried with the same K after response loss

Then:
  no second item is created; result follows replay contract.

When:
  Publisher U publishes valid item using current If-Match

Then:
  item becomes ACTIVE, revision changes, one logical publish
  event exists; partner reads the published representation.

When:
  Partner P tries item ID belonging to tenant B

Then:
  no resource data/count/ownership information is disclosed.
```

Cách viết **Given–When–Then** giúp nối yêu cầu nghiệp vụ với provider contract tests và consumer integration tests.

## 50. Bài tập tự đánh giá

Các câu hỏi sau dựa trên hợp đồng Resource Catalog v1 trong bài. Hãy cân nhắc **actor, tài nguyên, state, dữ liệu và hậu quả tích hợp** trước khi xem đáp án.

**Câu 1.** “Danh mục tài nguyên” có nhất thiết chứa từng chiếc xe nâng vật lý và số lượng tồn kho không?

**Câu 2.** Vì sao chỉ mô tả “làm CRUD” chưa đủ để định nghĩa publish và archive?

**Câu 3.** Partner có quyền `catalog:read` muốn xem item DRAFT bằng ID đoán được. Có nên trả 200 không?

**Câu 4.** Caller gửi `tenantId=tenant_B` trong body khi token chỉ thuộc tenant A. API xử lý ra sao?

**Câu 5.** Hai items có code `FORKLIFT_3T` trong hai catalogs khác nhau. Có vi phạm unique theo ca không?

**Câu 6.** Một item ARCHIVED có code `FORKLIFT_3T`. Editor muốn tạo item mới cùng code trong catalog cũ. Có được không?

**Câu 7.** Admin đổi `name.vi` của item ACTIVE. ERP dùng `code` để liên kết. Thiết kế nào giúp tham chiếu không gãy?

**Câu 8.** Một editor có quyền sửa DRAFT nhưng không có quyền publish. Họ PATCH body `{"status":"ACTIVE"}`. Có nên chấp nhận?

**Câu 9.** Vì sao category ID trong create request phải thuộc cùng catalog?

**Câu 10.** Client POST tạo item, server commit rồi response mất. Client nên dùng key mới hay key cũ?

**Câu 11.** Hai POST song song tạo cùng `code` bằng hai keys khác nhau. Chỉ kiểm tra `SELECT no row` trước insert có đủ không?

**Câu 12.** Hai editors đọc ETag r3 rồi cùng PATCH. Điều gì nên xảy ra?

**Câu 13.** Client PATCH thiếu If-Match khi API yêu cầu precondition. Mã HTTP nào phù hợp trong ví dụ?

**Câu 14.** JSON Merge Patch body `{"description":null}` có đồng nghĩa mô tả trở thành string rỗng không?

**Câu 15.** Vì sao API không cho update `status` bằng một PATCH tổng quát?

**Câu 16.** Partner lấy cursor cho tenant A rồi dùng với tenant B. Chỉ kiểm tra signature cursor có đủ không?

**Câu 17.** `GET /items` sắp xếp theo `updatedAt DESC` nhưng không có tie-breaker. Rủi ro gì?

**Câu 18.** Keyset cursor có bảo đảm không thiếu/trùng mọi item nếu một số item đổi `updatedAt` giữa pages không?

**Câu 19.** ERP cần snapshot chính xác của 100.000 items. API list thông thường có thể tự hứa đáp ứng không?

**Câu 20.** Đối tác tạo đơn mới dựa vào cached item ACTIVE nhưng item đã ARCHIVED. Tầng nào phải kiểm tra trạng thái cuối cùng?

**Câu 21.** Dùng strong ETag giống nhau cho editor JSON và partner JSON khác field có đúng không?

**Câu 22.** `POST /publish` trả `200` nhưng outbox event chưa giao cho đối tác. Điều này có tự mâu thuẫn không?

**Câu 23.** Một webhook event được giao lại ba lần. Có nên tạo ba logical `CatalogItemPublished` events không?

**Câu 24.** Một request tạo item trùng code với item DRAFT mà caller không được đọc. Error body có nên trả ID/name của DRAFT item đó không?

**Câu 25.** Thêm `status=SUSPENDED` vào response v1 có chắc tương thích chỉ vì status vẫn string không?

**Câu 26.** Publisher nhận lỗi 412 khi publish, có nên bỏ If-Match rồi gửi lại không?

**Câu 27.** `POST /items` request có field `createdAt` và `createdBy`. Nên xử lý thế nào?

**Câu 28.** Vì sao số HTTP 201 có thể khác số business items vừa tạo?

**Câu 29.** Khi archive item, có nên xóa luôn lịch sử order từng tham chiếu item đó để database sạch không?

**Câu 30.** Review phát hiện gateway max body 64 KiB nhưng OpenAPI/docs ghi 128 KiB. Đây là lỗi gì?

### Đáp án và giải thích

1. **Không.** Ca này quản lý **định nghĩa loại tài nguyên**; inventory/asset instances là domain khác.
2. CRUD không nói rõ **ai được publish, điều kiện chuyển trạng thái, lịch sử và quyền partner**; cần state machine.
3. **Không.** Phải kiểm tra action/resource/state permission, che tồn tại theo policy.
4. **Không tin dữ liệu body**; tenant lấy từ identity/catalog đã authorize, reject field trái phép.
5. **Không**, nếu uniqueness chỉ trong từng catalog. Cần xác định normalization rõ.
6. **Không trong ca này.** Code được giữ để bảo toàn reference lịch sử.
7. Dùng `id`/`code` immutable, `name` là field hiển thị có thể đổi.
8. **Không.** Status chuyển qua publish action và quyền `catalog:publish` riêng.
9. Tránh cross-catalog/cross-tenant foreign key, rò dữ liệu và trạng thái sai.
10. **Key cũ** cho cùng logical intent và payload; không tạo operation mới chỉ vì mất response.
11. **Không.** Có race; dùng DB unique constraint/transaction.
12. Một thay đổi commit, thay đổi còn lại nhận **412** theo optimistic concurrency policy.
13. **428 Precondition Required** là một lựa chọn phù hợp khi server yêu cầu If-Match.
14. **Không.** JSON Merge Patch `null` có semantics xóa thành viên; empty string là giá trị khác.
15. Cần publish guard về quyền, required fields, category và audit, không bypass state machine.
16. **Không.** Phải bind tenant/catalog/filter/authorization/expiry vào cursor context.
17. Nhiều records cùng timestamp có thứ tự không ổn định; cursor dễ miss/duplicate.
18. **Không.** Keyset không tự cung cấp snapshot khi dataset thay đổi.
19. **Không.** Cần snapshot/change feed với contract về retention/consistency/sequence.
20. **Domain xử lý đơn/giao dịch** phải kiểm tra canonical ACTIVE tại commit; cache chỉ là gợi ý UI.
21. **Không.** Strong ETag phải phù hợp representation bytes; views khác cần validator riêng.
22. **Không nhất thiết.** Publish đã commit, event delivery có thể bất đồng bộ; contract phải nói rõ.
23. **Không.** Một logical event, nhiều delivery attempts; consumer dedupe theo event ID.
24. **Không**, nếu caller thiếu quyền; tránh tiết lộ DRAFT resource qua conflict response.
25. **Không chắc.** Strict enum readers có thể lỗi; cần compatibility review/migration policy.
26. **Không.** GET lại, xác minh thay đổi và dùng precondition mới.
27. Reject unknown/read-only fields theo strict input contract, không mass-assign vào ORM.
28. Idempotency replay có thể trả lại 201 nhiều lần cho **một item**; business count dựa commit.
29. **Không.** Archive giữ lịch sử; dữ liệu giao dịch có retention/domain rules riêng.
30. **Documentation/contract drift**; phải đồng bộ policy gateway và specs, test end-to-end.

## 51. Checklist rà soát trước khi phê duyệt thiết kế

### A. Nhu cầu và phạm vi

- [ ] Actors, workflows và use cases đã được xác nhận với nghiệp vụ/consumer.
- [ ] Phân biệt catalog item type với physical asset, stock, price, booking.
- [ ] In-scope/out-of-scope v1 được ghi rõ.
- [ ] Có acceptance criteria đo được, không chỉ câu “CRUD hoạt động”.
- [ ] SLO/scale/freshness yêu cầu được đánh giá với dữ liệu thực, không hứa bừa.

### B. Domain và dữ liệu

- [ ] Catalog/Category/Item có định danh và relationship rõ.
- [ ] `code` normalization/uniqueness/immutability được công bố.
- [ ] Category tree không cycle, FK luôn cùng catalog.
- [ ] Trạng thái DRAFT/ACTIVE/ARCHIVED và transitions có guard.
- [ ] Không hard delete item đang được hệ thống khác tham chiếu.
- [ ] Server owns ID, tenant, revision, timestamps và audit.
- [ ] Schema create/PATCH/detail/list là những contracts riêng.

### C. HTTP và trải nghiệm client

- [ ] URI, methods, `201/200/304`, Location, ETag và content types rõ.
- [ ] PATCH dùng If-Match, conflict 412/428 và client recovery.
- [ ] POST idempotency scope/fingerprint/replay/in-progress/TTL được công bố.
- [ ] Error contract có status + stable machine code + field errors.
- [ ] Pagination có max/default, sort tie-breaker, cursor scope và expiry.
- [ ] Không tuyên bố cursor là durable checkpoint hoặc snapshot nếu chưa chứng minh.
- [ ] Cache và conditional GET không rò representation theo role/tenant.
- [ ] Hard size/rate/query caps khớp gateway và tài liệu.

### D. Bảo mật, độ tin cậy và vận hành

- [ ] Authentication và authorization theo **actor + action + resource + tenant + state**.
- [ ] Partner không đọc được DRAFT qua list, detail, search, count hoặc cursor.
- [ ] Không có mass assignment, cross-catalog FK hoặc IDOR.
- [ ] Domain uniqueness và revision được DB transaction bảo vệ.
- [ ] Outbox/audit phản ánh committed transitions, không ghi publish event trùng.
- [ ] Webhook/queue retries và consumer dedupe có policy nếu được hỗ trợ.
- [ ] Logs/metrics/traces/audit hỗ trợ điều tra mà không ghi secrets/PII.
- [ ] Có runbook cho 409, 412, 429, 503, timeout và outcome UNKNOWN.
- [ ] Contract/fault/security tests bao gồm race, retry, cache và cross-tenant.

### E. Tiến hóa và bàn giao

- [ ] OpenAPI và developer guide cùng mô tả một contract.
- [ ] SDK/client được thử với enum/field/version changes.
- [ ] Có changelog, deprecation/migration plan cho breaking changes.
- [ ] Có sandbox fixtures cho states, errors và permissions.
- [ ] Các giả định chưa giải quyết được liệt kê với owner/decision deadline.
- [ ] Review ghi decision rationale và bằng chứng, không chỉ “đã đồng ý”.

## 52. Những quyết định cần ghi vào biên bản review

Trước khi coi bài toán đã thiết kế xong, hãy xác nhận các điểm sau với chủ sở hữu nghiệp vụ và phía tích hợp:

| Chưa xác nhận | Vì sao không nên tự đoán | Quyết định đề xuất |
|---|---|---|
| Partner có cần đọc item ARCHIVED theo ID không? | Ảnh hưởng lịch sử và authorization | Chốt historical access policy trước triển khai |
| ERP có cần snapshot đồng bộ mỗi đêm không? | Cursor list không đủ bảo đảm | Thiết kế snapshot/change feed riêng nếu bắt buộc |
| Item ACTIVE đổi category được không? | Ảnh hưởng consumer cache và phân loại | Cho phép có guard hoặc tạo workflow duyệt |
| Có chia sẻ catalog giữa tenants không? | Phá giả định tenant-local | Để ngoài v1, nghiên cứu mô hình sở hữu |
| Có cần approval hai bước khi publish không? | Thay auth và lifecycle | Xác nhận với compliance/domain owner |
| Audit retention và dữ liệu nào cần lưu? | Phụ thuộc chính sách và pháp lý | Quy định riêng, không lấy debug log thay audit |
| Target data volume/throughput thực tế? | Quyết định indexes, max page, costs | Load test và định nghĩa SLO có bằng chứng |
| Có cần bulk import từ ERP không? | Synchronous POST có thể quá tải | Nếu cần, thiết kế async job + status |
| Đối tác cần thời gian cảnh báo deprecation bao lâu? | Hợp đồng nâng cấp khác nhau | Ban hành version support policy |

**Kết luận:** Thiết kế hợp đồng API quản lý danh mục tài nguyên bắt đầu từ **hành vi nghiệp vụ và nghĩa vụ tích hợp**, không bắt đầu từ việc liệt kê CRUD. Một hợp đồng tốt phải xác định **tài nguyên, ID/code ổn định, trạng thái, quyền, validation, HTTP semantics, lỗi, concurrency, idempotency, phân trang, cache, consistency và vòng đời phiên bản**; đồng thời nói trung thực điều gì **chưa được bảo đảm**. Khi đi qua một tình huống đủ thực tế với user stories, state machine, request/response examples, ma trận kiểm thử, threat model và review decisions, đội thiết kế có thể phát hiện sớm những lỗi như **lộ bản nháp, mã bị tái sử dụng, mất cập nhật, tạo trùng sau timeout hoặc đồng bộ thiếu dữ liệu** — trước khi các consumer phụ thuộc vào chúng trong production.
