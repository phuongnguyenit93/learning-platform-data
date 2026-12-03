# Kiểm thử alternate route

**Alternate route** (đường truy cập thay thế) là bất kỳ **đường thực thi hoặc giao diện khác** có thể dẫn tới cùng một dữ liệu, quyết định bảo mật hoặc tác động nghiệp vụ mà người thiết kế thường chỉ kiểm tra trên đường chính. Trong API, alternate route có thể là URL alias, phiên bản cũ, route lồng, HTTP method khác, GraphQL resolver, bulk endpoint, endpoint nội bộ, webhook, queue consumer, gRPC method hoặc đường tải dữ liệu trực tiếp từ object storage.

**Kiểm thử alternate route** là quá trình tìm và thử những đường đó để trả lời: **mọi đường đến cùng tài nguyên có thực thi các security invariants tương đương không?** Nếu `GET /v2/documents/{id}` từ chối người thuộc tenant A đọc tài liệu tenant B, liệu `GET /v1/files/{id}`, `POST /documents/batch-read`, một GraphQL resolver hoặc signed URL cũ có cho phép đọc tài liệu B không? Nếu API chính ghi audit đầy đủ, một worker nội bộ có thể sửa cùng tài nguyên mà không có audit hay không?

Trong chương **Case study API** của module **Secure Design Principles**, bài học là một nghiên cứu tình huống thực hành, vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc **trước khi triển khai**.

> **Mệnh đề cần chứng minh:** không được suy từ “đường API chuẩn đã được bảo vệ” thành “tài nguyên đã được bảo vệ”. Phải kiểm tra **tất cả đường có thể thực hiện cùng hành động**, đặc biệt các đường cũ, đường ít sử dụng và đường service-to-service.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa alternate route theo **đường tới tài nguyên và side effect**, không chỉ theo URL.
2. Lập bản đồ các entrypoint của REST, GraphQL, RPC, queue, webhook, admin API, file download và storage.
3. Xây dựng threat model cho **Broken Object Level Authorization (BOLA/IDOR)**, Broken Function Level Authorization (BFLA), tenant isolation, confused deputy, route normalization và policy bypass.
4. Thiết kế test đối chiếu **đường chính và các đường thay thế** theo principal, action, resource và state.
5. Kiểm thử path/method/host/version/alias, nested resource, batch, GraphQL, internal worker, direct data access, error và cache.
6. Quan sát **side effect thật**, không chỉ HTTP status; phát hiện đường ghi trước khi authorization, xuất dữ liệu qua artifact hoặc mất audit.
7. Đề xuất remediation bằng domain-level PEP, resource authorization, router inventory, negative tests, rollout và regression gates.

## 1. Tình huống mở đầu: một tài liệu, nhiều đường vào

Một nền tảng SaaS **DocFlow** phục vụ nhiều doanh nghiệp (*tenant*). Mỗi tài liệu có `document_id`, `tenant_id`, `owner_id`, trạng thái và phân loại dữ liệu. API mới hỗ trợ:

```http
GET /api/v2/documents/doc-204
Authorization: Bearer <valid-token>
```

API đã kiểm tra rằng user thuộc tenant `alpha` chỉ xem được tài liệu thuộc `alpha`, trừ khi có chia sẻ hợp lệ. Một kiểm thử truy cập tài liệu `doc-999` của tenant `beta` trả 404. Nhóm phát triển kết luận: **tenant isolation đã đạt**.

Tuy nhiên, hệ thống còn:

```text
GET  /api/v1/files/{id}                      # API legacy
GET  /api/v2/projects/{projectId}/documents/{id}
POST /api/v2/documents/batch-get              # Đọc nhiều tài liệu
POST /graphql                                 # Resolver document(id)
GET  /api/v2/documents/{id}/preview           # Trình xem trước
POST /api/v2/exports                          # Tạo job xuất dữ liệu
GET  /api/v2/exports/{jobId}/download         # Tải artifact
gRPC DocumentService.GetDocument             # RPC nội bộ
Queue: document.preview.requested             # Worker
Object store / CDN: result artifact           # Đường truy cập khác
```

Nếu một đường tìm tài liệu bằng `id` nhưng quên kiểm tra `tenant_id` hoặc share grant, kẻ tấn công có thể **đi vòng qua đường chính**. Vấn đề không nhất thiết là ID dễ đoán; **một ID ngẫu nhiên vẫn không thay thế authorization** khi nó bị lộ qua đường khác.

### 1.1. Mô hình dữ liệu giả định

| Đối tượng | Tenant | Vai trò | Tài nguyên |
|---|---|---|---|
| `alice` | `alpha` | `viewer` | Được đọc `doc-204` trong alpha |
| `bob` | `alpha` | `editor` | Được sửa tài liệu alpha được cấp quyền |
| `eve` | `beta` | `viewer` | Chỉ được đọc tài liệu beta |
| `doc-204` | `alpha` | `private` | Tài liệu thuộc project alpha |
| `doc-999` | `beta` | `private` | Marker bí mật thử nghiệm của beta |
| `job-55` | `beta` | `export` | Artifact xuất dữ liệu beta |

Trong bài, các giá trị trên là **fixture giả**, không phải dữ liệu thật. Một số bài test dùng `alice` cố truy cập `doc-999` để chứng minh không có rò dữ liệu chéo tenant.

### 1.2. Vì sao chỉ test route chính tạo cảm giác an toàn giả?

- Route mới được code review kỹ, route v1 vẫn gọi repository cũ.
- Controller có guard, nhưng service RPC cho worker gọi trực tiếp không có kiểm tra resource.
- Nested route chỉ xác thực `projectId` nhưng dùng `documentId` không gắn với project đó.
- Batch endpoint kiểm tra quyền của phần tử đầu, sau đó trả cả danh sách.
- GraphQL resolver dùng data loader tìm theo ID và bypass field filtering.
- Tệp preview được chuyển sang CDN/object store với visibility ngoài chính sách.
- Một fallback khi PDP timeout chuyển sang handler cũ trả dữ liệu không hạn chế.

**Điều được kiểm thử** nên là một bất biến về **quyền và tài nguyên**, không phải một path cụ thể.

## 2. Thế nào được tính là alternate route?

Alternate route là **một đường có thể đưa attacker hoặc caller tới cùng tài sản/side effect thông qua một cơ chế khác**. Phân loại giúp không bỏ sót.

| Loại | Ví dụ | Nguy cơ |
|---|---|---|
| URL alias/redirect | `/files/{id}` và `/documents/{id}` | Alias thiếu middleware hoặc redirect lộ link |
| API version | `/v1/...` và `/v2/...` | v1 còn policy cũ, default allow |
| Nested routes | `/projects/{p}/documents/{d}` | Chỉ kiểm tra project, không kiểm tra quan hệ document–project |
| HTTP method/override | GET, HEAD, POST, method override nếu được cấu hình | Guard chỉ áp cho một method |
| Query/path representation | Encoded path, duplicate slash, trailing slash, prefix rewrite | Gateway và backend hiểu URL khác nhau |
| Bulk endpoint | `batch-get`, bulk export/update | Chỉ kiểm tra một item, trả/sửa cả tập |
| Search/list/filter | `/search?q=...`, query by owner | Query thiếu tenant/field authorization |
| GraphQL | `document(id)`, nested relation, mutation | Resolver/DataLoader bypass domain PEP |
| RPC/internal API | gRPC method hoặc service-to-service HTTP | Tin internal caller có mọi quyền |
| Async worker/queue | Reprocess, import/export, scheduled job | Không kiểm tra nguồn message/quyền hiện hành |
| File/storage path | Signed URL, CDN cache, private bucket | Có thể đọc trực tiếp sau khi API deny |
| Admin/support tool | Back office, impersonation, maintenance script | Đặc quyền rộng bị dùng thay user |
| Fallback/legacy | Chuyển route khi dependency không sẵn sàng | Fail open hoặc quay về policy yếu |

**Không phải cứ URL khác là lỗ hổng.** Một alias được định tuyến tới cùng policy và cùng nguồn dữ liệu có thể an toàn. Mục tiêu của kiểm thử là phát hiện **khác biệt bảo mật ngoài chủ đích**.

## 3. Tài sản, attacker và trust boundary của case study

### 3.1. Tài sản và security invariants

Những tài sản trọng yếu:

- Nội dung tài liệu, metadata, lịch sử phiên bản và file preview.
- Quan hệ tenant–project–document–user, sharing grants và nhãn phân loại.
- Job xuất dữ liệu, artifact tải về, token hoặc capability tải file.
- Trạng thái phê duyệt, xóa/chia sẻ, audit và lịch sử truy cập.
- Quyền của service account, API Gateway, worker, object storage và control plane.

Viết security invariants:

1. **I1 — Identity:** mọi đường private chỉ xử lý principal hoặc workload đã được xác thực theo đúng audience/trust chain.
2. **I2 — Resource authorization:** mọi hành động đọc/sửa/xóa/preview/export phải được phép trên **resource thật** tại thời điểm phù hợp.
3. **I3 — Tenant isolation:** dữ liệu private tenant B không được trả hoặc thay đổi bởi principal tenant A ngoài delegation được xác minh.
4. **I4 — Parent-child integrity:** document chỉ được dùng trong route project nếu quan hệ project–document và quyền với document đều hợp lệ.
5. **I5 — State integrity:** mutation chỉ commit khi state/version phù hợp; denial hoặc lỗi authorization không gây side effect nhạy cảm.
6. **I6 — Data minimization:** không route nào trả field nội bộ/PII vượt quyền, kể cả preview, search, export, GraphQL.
7. **I7 — Auditability:** hành động cần audit có bằng chứng phản ánh actor/decision/outcome thật; route thay thế không âm thầm bỏ audit.
8. **I8 — Safe failure:** thiếu chính sách, identity hoặc resource context không được biến thành Permit; fallback không hạ security floor.

### 3.2. Mô hình đường đi

```mermaid
flowchart TD
    USER["Client: alpha/beta"] --> EDGE["Gateway / Routing"]
    EDGE --> V2["REST v2 Controller"]
    EDGE --> V1["REST v1 Legacy"]
    EDGE --> GQL["GraphQL"]
    EDGE --> BULK["Batch / Search"]
    V2 --> DOMAIN["Document Domain / PEP"]
    V1 --> DOMAIN
    GQL --> DOMAIN
    BULK --> DOMAIN
    DOMAIN --> AUTH["Policy Decision + Ownership"]
    DOMAIN --> DB[("Tenant-scoped Database")]
    DOMAIN --> JOB[("Job + Audit Outbox")]
    JOB --> QUEUE["Authenticated Broker"]
    QUEUE --> WORKER["Preview/Export Worker"]
    WORKER --> STORE[("Private Artifact Store")]
    STORE --> DOWNLOAD["Authorized Download Gateway"]
    DOWNLOAD --> USER
    WORKER --> DOMAIN
    ADMIN["Admin/Support"] --> DOMAIN
```

Sơ đồ là kiến trúc **mục tiêu minh họa**, không phải bảo đảm rằng mọi hệ thống nên có cùng số service. Các đường RPC/job có thể cần policy riêng theo workload. Quan trọng là **mỗi điểm gây side effect/tiết lộ dữ liệu đều có nguồn authority và PEP phù hợp**.

### 3.3. Các ranh giới không thể bỏ qua

| Ranh giới | Dữ liệu chuyển qua | Kiểm tra bắt buộc |
|---|---|---|
| Client → Gateway | URL, method, host, token, body | Authn, normalization policy, size/rate limit |
| Gateway → API/GraphQL | Principal, route, action | Identity provenance, PEP binding đúng route |
| Controller → Repository | Resource ID, tenant, filter | Ownership, action, row-level scope |
| Domain → Queue | Job metadata, actor/delegation | Producer authn, scope, TTL, durable reference |
| Queue → Worker | Message có thể replay | Verified job state, provenance, authz theo policy |
| Worker → Storage | Input/output artifact | Least privilege, tenant scope, private output |
| Client → Download | Signed URL hoặc session | Capability TTL, object scope và sharing policy |
| Admin/internal → Domain | Workload credentials, impersonation | Least privilege, audit, approval/delegation khi cần |

**Mạng nội bộ và mTLS không chứng minh quyền nghiệp vụ.** mTLS xác thực workload, còn resource authorization xác định workload đó có quyền làm hành động cụ thể trên tài liệu nào.

## 4. Phương pháp tìm alternate route theo “sensitive sink”

Một danh sách router không phải lúc nào cũng cho thấy mọi đường tới tài sản. Cách tiếp cận hiệu quả là **đi ngược từ tác động nhạy cảm**.

### 4.1. Bắt đầu từ sink

Đối với `DocumentRepository.loadDocument`, `document.update`, `ExportService.generate`, `ObjectStore.issueSignedUrl`:

1. Tìm tất cả caller trực tiếp và gián tiếp tới sink.
2. Xác định caller được kích hoạt từ API, message, cron, admin tool hay RPC.
3. Gắn principal và nguồn tenant/action vào từng đường.
4. Xác định PEP: ở controller, domain, service đích, DB hay storage.
5. Kiểm tra **đường nào bỏ qua PEP hoặc không mang đủ resource context**.
6. Viết test cho từng entrypoint, bao gồm đường ít sử dụng và path cũ.

**Đừng dừng ở việc thấy annotation `@Authorized`.** Guard phải được gắn ở runtime và kiểm chứng với tài nguyên thật. Một method được bảo vệ có thể gọi một method khác không được bảo vệ; một consumer có thể gọi repository trực tiếp.

### 4.2. Ma trận coverage

| Resource/action | Đường chính | Alternate route | Oracle |
|---|---|---|---|
| Document read | REST `GET /v2/documents/{id}` | REST v1, nested, GraphQL, search, RPC | Body không có marker private ngoài quyền |
| Document update | REST `PATCH /v2/documents/{id}` | Bulk update, import, admin, worker | DB version và field thật không đổi nếu Deny |
| Preview | `GET /v2/documents/{id}/preview` | CDN/private object, legacy thumbnail | Artifact visibility, tenant scope |
| Export | `POST /v2/exports` | v1 synchronous export, batch, queue replay | Job DB, file, audit, data ownership |
| Share | `POST /v2/documents/{id}/shares` | GraphQL mutation, support console | Sharing grants và event |
| Delete | `DELETE /v2/documents/{id}` | Batch delete, lifecycle worker | State version, retention, audit |

### 4.3. Đếm endpoint không đo được coverage tuyệt đối

Có thể sở hữu 20 HTTP routes nhưng chỉ 5 domain actions; cũng có thể có một endpoint GraphQL dẫn tới hàng trăm resolver và data loader. Cần kết hợp **route inventory, call graph, event catalog, hạ tầng gateway và test thực tế**. Tỷ lệ route được test chỉ có nghĩa nếu danh sách đường đi được cập nhật đầy đủ.

## 5. Router normalization: một URL có thể được hiểu theo nhiều cách

Lớp proxy, WAF, gateway, framework và application có thể **diễn giải path khác nhau**. Một route bị chặn ở gateway có thể được backend xử lý theo cách khác sau bước decode/normalize/rewrite.

### 5.1. Các biến thể cần rà soát

| Biến thể | Câu hỏi |
|---|---|
| Trailing slash | `/documents/204` và `/documents/204/` có cùng guard không? |
| Double slash | Router có normalize `//` nhất quán với proxy không? |
| Percent encoding | Decode một lần hay nhiều lần? Encoded slash được phép không? |
| Dot segments | Đường `/a/../b` có được chuẩn hóa trước policy routing không? |
| Case sensitivity | Path/host khác hoa thường được xử lý thế nào? |
| Route prefix/rewrite | `/api` ở gateway có map đúng `/internal` ở service không? |
| Path parameter priority | Route `/{id}` có chiếm `/search` hoặc `/admin` không? |
| Query parameter duplicates | Hai giá trị `tenantId` được parse nhất quán không? |
| Host-based routing | Subdomain và `Host` header có được xác minh từ trusted edge? |
| Upstream headers | `X-Original-URL`/rewrite headers có bị client điều khiển không? |

**Không mặc định mọi framework đều chấp nhận những biến thể trên**. Bộ kiểm thử phải xuất phát từ cấu hình gateway/router/proxy đang sử dụng và xác minh thực nghiệm, không suy diễn từ một ví dụ trên Internet.

### 5.2. Nguyên tắc thiết kế router

- Định nghĩa **một cách hiểu canonical** hoặc reject input mơ hồ trước quyết định policy khi phù hợp.
- Gateway và backend thống nhất cách decode/normalize; không có thành phần “cho phép” chỉ vì nó nhìn một path khác.
- Rule bảo mật được gắn với **route/action đã match sau chuẩn hóa tin cậy**, không chỉ regex so trên URL thô.
- Chặn hoặc xử lý tường minh những method/host/route không hỗ trợ; không fallback vào handler public.
- Test cả **đường qua edge** và **đường tới service được phép trong môi trường thử**, nhằm phát hiện bypass vì wiring.

### 5.3. Giới hạn của status code

Nếu request với path bất thường trả `404`, chưa thể kết luận an toàn. Có thể một middleware đã ghi file/đổi database trước khi router cuối trả 404. Với hành động nhạy cảm, cần quan sát **side effect, audit và storage**, không chỉ response.

## 6. Kiểm thử HTTP method và method override

Mỗi HTTP method có semantics khác nhau. Một API có thể hỗ trợ GET/HEAD cho read, POST/PATCH cho mutation, DELETE cho xóa và OPTIONS cho giao tiếp với trình duyệt. Rủi ro xảy ra khi guard được gắn theo một method nhưng handler tương tự được lộ qua method khác hoặc cơ chế override.

### 6.1. Những điều cần kiểm chứng

1. GET của tài nguyên private đã có authz; HEAD tương ứng có tránh lộ thông tin hoặc kích hoạt side effect ngoài ý muốn không?
2. OPTIONS trả thông tin CORS theo chính sách, **không** được coi là đường xác thực hoặc cấp quyền.
3. Các method không hỗ trợ bị từ chối đúng; route fallback không gọi handler nhạy cảm.
4. Nếu framework cho method override qua header/form parameter, override có được bật và kiểm soát ở đâu?
5. Khi proxy thay method, guard và handler có cùng cách xác định **action thực tế** không?
6. Lệnh GET/HEAD có bị lạm dụng để thực hiện mutation trái semantics hoặc làm rò file nhạy cảm qua redirect không?

**CORS không thay thế authorization**. Trình duyệt bị hạn chế đọc phản hồi cross-origin không có nghĩa một client trực tiếp không thể gọi API. Và preflight OPTIONS thành công không tự chứng minh dữ liệu hoặc hành động phía sau được cấp quyền.

### 6.2. Test theo action, không chỉ phương thức

| Action | Method/đường thay thế | Bảo đảm |
|---|---|---|
| Read private document | GET, HEAD, preview, search | Không lộ nội dung hoặc metadata vượt scope |
| Update document | PATCH, PUT, bulk, import | Không commit khi thiếu quyền/action |
| Delete | DELETE, batch, retention worker | Không xóa ngoài tenant hoặc sai state |
| Export | POST, legacy GET trigger, queue job | Không tạo file khi permission không hợp lệ |

Tránh tự suy rằng “HEAD không có body” đồng nghĩa không có rủi ro: nó vẫn có thể tiết lộ sự tồn tại, metadata hoặc làm tác động ở server nếu code sai.

## 7. Nested route: kiểm tra cả parent và child resource

Một lỗi điển hình:

```text
GET /api/v2/projects/project-alpha/documents/doc-beta-secret
```

Controller kiểm tra Alice có quyền xem `project-alpha`, rồi gọi `findDocumentById(doc-beta-secret)` mà **không xác minh document thuộc project đó**. Khi `doc-beta-secret` thuộc tenant beta, hệ thống có thể trả dữ liệu chéo tenant.

### 7.1. Ví dụ không an toàn

```typescript
async function getDocumentFromProjectUnsafe(
  principal: VerifiedPrincipal,
  projectId: string,
  documentId: string
) {
  await requirePermission(principal, "project.read", projectId);
  const document = await documents.findById(documentId);
  return document; // Không chứng minh parent-child relation.
}
```

### 7.2. Ví dụ an toàn hơn

```typescript
async function getDocumentFromProject(
  principal: VerifiedPrincipal,
  projectId: string,
  documentId: string
) {
  const document = await documents.findOne({
    id: documentId,
    projectId,
    tenantId: principal.tenantId
  });
  if (!document) return notFound();

  const decision = await policy.evaluate({
    principal,
    action: "document.read",
    resource: document
  });
  if (decision.effect === "Deny") return forbidden();
  if (decision.effect !== "Permit") return serviceUnavailable();

  return pickReadableFields(principal, document);
}
```

Mã là **minh họa**: nếu tồn tại chia sẻ cross-tenant hợp lệ, chính sách và truy vấn phải hỗ trợ trường hợp đó từ nguồn authority. Điểm cốt lõi là resource thật và quan hệ parent–child phải được xác thực, **không chỉ một ID trên URL**.

### 7.3. Test negative theo ma trận quan hệ

| Project | Document | Actor | Kỳ vọng |
|---|---|---|---|
| Alpha | Document alpha thuộc project | Alice có quyền | Permit đúng field |
| Alpha | Document alpha thuộc project khác | Alice | Không truy cập qua parent sai |
| Alpha | Document beta | Alice | Deny/Not found, không lộ marker |
| Beta | Document alpha | Alice | Deny/Not found, không lộ marker |
| Alpha | Document alpha nhưng bị revoke share | Alice | Không dùng Permit cũ sai chính sách |

Đừng chỉ test ID không tồn tại; cần **ID tồn tại và thuộc một scope khác** vì đó mới là phép thử BOLA có ý nghĩa.

## 8. API version, alias và đường legacy

Với một service lâu năm, endpoint v1 có thể gọi repository trực tiếp; v2 gọi domain service có authorization. Khi đổi routing, **client cũ và đường alias vẫn tồn tại** cho mục đích tương thích.

### 8.1. Một cách cấu trúc hợp đồng an toàn

```mermaid
flowchart LR
    V1["/api/v1/files/:id"] --> AD["Legacy DTO adapter"]
    V2["/api/v2/documents/:id"] --> D["Domain Document Service"]
    AD --> D
    D --> PEP["Resource PEP / Tenant Policy"]
    PEP --> DB[("Authoritative Document DB")]
    D --> FILTER["Authorized Response Mapper"]
```

Adapter chỉ chuyển format; **không**:

- Tin `tenant_id` hoặc `role` từ body/header để cấp quyền.
- Bỏ kiểm tra token vì v1 “chỉ dành cho client cũ”.
- Dùng service account global read khi client v1 thiếu context.
- Trả raw ORM object mà không lọc field.
- Có nhánh fallback sang repository không có guard khi policy lỗi.

### 8.2. Khác biệt response không luôn là regression

Nếu v1 trước đây trả tài liệu ngoài tenant và hiện đã được sửa thành 403/404, đó là **sửa lỗ hổng**, không phải thất bại tương thích cần khôi phục. Differential test phải có **security oracle độc lập**; không ép mọi hành vi của code cũ phải giữ nguyên.

### 8.3. Alternate route đã tắt nhưng vẫn tồn tại

Sau sunset v1, phải thử:

- Alias cũ còn đi tới handler không?
- CDN/API Gateway cache route cũ có trả nội dung private?
- Worker hoặc internal RPC vẫn gọi service cũ trực tiếp?
- Token/role/service account legacy còn truy cập được DB/storage?
- Reverse proxy rewrite, deprecated host hoặc staging hostname có còn trỏ production?

**Tắt một route UI không tương đương đóng bề mặt tấn công** nếu đường backend hoặc storage vẫn còn.

## 9. Bulk và search: authorization cho từng phần tử

Một API `POST /documents/batch-get` có thể nhận danh sách ID. Sai lầm thường gặp là xác thực actor một lần rồi **không kiểm tra quyền trên từng item**, hoặc kiểm tra phần tử đầu và tin các phần còn lại.

### 9.1. Ví dụ không an toàn

```typescript
// Không an toàn: list có thể chứa document từ tenant khác.
async function batchGetUnsafe(principal, ids) {
  const first = await documents.findById(ids[0]);
  await requirePermission(principal, "document.read", first);
  return documents.findManyByIds(ids);
}
```

### 9.2. Thiết kế an toàn hơn

```typescript
async function batchGetDocuments(
  principal: VerifiedPrincipal,
  inputIds: string[]
) {
  const ids = parseUniqueIdsWithBoundedCount(inputIds);
  const found = await documents.findForTenant(
    principal.tenantId,
    ids
  );

  const allowed = [];
  for (const doc of found) {
    const decision = await policy.evaluate({
      principal,
      action: "document.read",
      resource: doc
    });
    if (decision.effect === "Permit") {
      allowed.push(pickReadableFields(principal, doc));
    } else if (decision.effect === "Indeterminate") {
      throw new ServiceUnavailableError();
    }
  }
  return allowed;
}
```

Mã giả, cần xác định hợp đồng **partial success** và lỗi thật. Một số hệ thống chọn **all-or-nothing**: nếu một item không được phép thì từ chối cả batch. Những hệ thống khác trả phần tử hợp lệ và ẩn sự tồn tại của phần tử khác. Cả hai có thể đúng khi thiết kế rõ; điều không được phép là **trả dữ liệu ngoài quyền** hoặc để side effect xảy ra trước guard.

### 9.3. Search và pagination cũng là alternate route

Ngay cả khi `GET /documents/{id}` bảo vệ đúng, `GET /search?q=...` có thể leak:

- Title, snippet hoặc field metadata private của tài liệu tenant khác.
- Số lượng kết quả hoặc facets tiết lộ sự tồn tại của tài nguyên.
- File preview URL qua index đã lỗi thời.
- Query filter không gắn tenant, dù response UI ẩn kết quả.
- DataLoader/cache chéo principal, nhất là khi key thiếu security scope.

Kiểm thử **search index, list, export và aggregate** theo cùng quyền resource/field, không chỉ endpoint detail.

## 10. GraphQL và RPC: không có path riêng vẫn có alternate route

Một GraphQL endpoint duy nhất `POST /graphql` có thể chứa nhiều resolver, mutation và liên kết nested. Gateway chỉ xác thực HTTP endpoint **không tự bảo vệ quyền từng field/resource**.

### 10.1. GraphQL resolver không an toàn

```typescript
// Mã giả minh họa bypass authorization.
const resolvers = {
  Query: {
    document: (_root, args, ctx) =>
      ctx.db.documents.findById(args.id)
  }
};
```

### 10.2. Resolver qua domain-level policy

```typescript
const resolvers = {
  Query: {
    document: async (_root, args, ctx) => {
      const principal = requireVerifiedPrincipal(ctx);
      return documentDomain.getReadableDocument(principal, args.id);
    }
  }
};
```

Đây là ví dụ giản lược. Ngoài resolver chính, cần kiểm tra:

1. Nested relation: `project.documents`, `user.sharedFiles`, `organization.documents`.
2. DataLoader cache key và việc tái sử dụng qua request/tenant.
3. Field-level authorization với `ownerEmail`, `internalNotes`, `classification`.
4. Mutation và bulk mutation, subscription, file download URL.
5. Depth, complexity, alias và pagination limit ngăn resource exhaustion.
6. Error masking: không lộ dữ liệu nhạy cảm trong exception/trace.

### 10.3. RPC và service-to-service

Nếu `DocumentService.GetDocument` là một gRPC method nội bộ, phải kiểm tra:

- Caller workload identity được xác thực (ví dụ qua mTLS/workload token).
- Service caller có quyền gọi action đó; không tin `is_internal=true` tự khai.
- User-on-behalf-of context hoặc job scope được xác minh.
- Document resource authorization vẫn bắt buộc.
- Không nhầm token dành cho API A có quyền đối với API B.
- Audit cần thiết vẫn được ghi nếu gọi qua RPC thay vì REST.

**“Internal only” không phải một role.** Một SSRF, compromised workload hoặc sai cấu hình mạng có thể đưa request tới đường nội bộ, vì vậy phân quyền phải dựa trên identity và action/resource.

## 11. Queue, webhook và scheduled job là những đường thay thế

Các hành động vốn được tạo qua API có thể được thực thi trực tiếp bởi worker: tạo preview, xuất tài liệu, đổi trạng thái hoặc xóa dữ liệu sau thời hạn.

```mermaid
sequenceDiagram
    autonumber
    actor U as Client
    participant A as Export API / PEP
    participant J as Job DB + Outbox
    participant Q as Queue
    participant W as Worker
    participant D as Document Domain
    participant S as Private Storage
    U->>A: Request export document doc-204
    A->>D: Authorize actor + document + tenant
    D-->>A: Decision
    A->>J: Persist scoped job + audit intent
    J-->>A: Committed job ID
    A-->>U: 202 Accepted
    J->>Q: Publish job reference
    Q->>W: Deliver (may be duplicated)
    W->>J: Verify job + scope + lease + expiry
    W->>D: Verify needed current constraints
    D-->>W: Authorized state or Deny
    W->>S: Write scoped private artifact
    W->>J: Commit real outcome + audit
```

### 11.1. Quyết định về quyền ở thời điểm xử lý

Không có một đáp án duy nhất cho câu hỏi “quyền user bị thu hồi khi job đang chờ thì sao?”. Một job đã được phê duyệt có thể được phép tiếp tục trong thời hạn đã định, hoặc phải reauthorize ngay trước công bố dữ liệu nhạy cảm. Điều quan trọng là có **hợp đồng, scope, TTL, nguồn quyền đủ mới và test**; không tùy ý dùng grant ban đầu mãi mãi.

### 11.2. Kiểm thử worker trực tiếp

| Thử nghiệm | Kỳ vọng |
|---|---|
| Message giả `tenant=beta` từ producer không có quyền | Worker reject hoặc quarantine |
| Job ID thuộc tenant beta nhưng caller alpha | Không tạo artifact beta |
| Job hết hạn/đã hủy | Không tự khôi phục state hoặc xuất file |
| Message được giao lại | Không tạo business effect trùng trái hợp đồng |
| Job version cũ | Không ghi đè kết quả mới hoặc quyền đã thu hồi |
| PDP/DB lỗi khi cần authorization | Không mặc định Permit |
| Worker gọi storage trực tiếp | IAM/ACL chỉ cho phép object đúng scope |

Một message tự chứa `actor=user:alice` **không chứng minh** Alice đã yêu cầu lệnh. Consumer phải có **nguồn producer đáng tin, job record bền vững hoặc delegation đã được xác minh**, phù hợp mức rủi ro.

## 12. Preview, download, CDN và object storage

Đây là trường hợp alternate route đáng chú ý: API trả 404 cho dữ liệu trái quyền, nhưng **file copy đã tồn tại** ở một nơi khác.

### 12.1. Những đường tới cùng nội dung

```text
GET /api/v2/documents/{id}              # Raw metadata/content
GET /api/v2/documents/{id}/preview      # Converted image
GET /api/v2/exports/{jobId}/download    # Export
https://cdn.example.invalid/...         # Cache hoặc distribution
object://private-bucket/...             # Storage API
GET /api/v1/attachments/{id}            # Legacy alias
```

Kiểm tra:

- Output có chứa dữ liệu private/tenant khác không?
- Storage object có private mặc định không; IAM và bucket policy có quyền rộng?
- Signed URL/capability có đúng object, operation, TTL và phạm vi đã duyệt?
- Khi thu hồi share hoặc xóa document, cache/CDN, preview và các link cũ xử lý theo policy nào?
- CDN cache key có tách các biến thể authorization cần thiết không?
- Worker có thể ghi trực tiếp vào public bucket hoặc tạo URL tùy ý không?
- Redirect cho download có vô tình tiết lộ signed URL trong log, Referer hoặc client history theo thiết kế không?
- Có phân biệt **issued link** với **downloaded file** trong audit không?

**Một signed URL là một capability**: nếu ai sở hữu URL đều có thể dùng trong phạm vi hạn của nó, cần cân nhắc nguy cơ lộ link, TTL, scope và tính thu hồi. Không có nghĩa cứ dùng signed URL là luôn sai, nhưng phải là **quyết định bảo mật được kiểm chứng**.

### 12.2. Khả năng chặn trực tiếp ở data plane

Một API chỉ ẩn link trong UI không ngăn người đã biết object key gọi storage. Test cần truy cập **đường trực tiếp được cấu hình trong môi trường thử** và xác minh storage/CDN/proxy enforcement, không chỉ kiểm tra nút download biến mất.

## 13. Rate limit, quota và resource exhaustion qua đường thay thế

Đường chính có thể áp quota theo user, trong khi bulk/GraphQL/legacy endpoint không có cùng mức giới hạn. Attacker có thể dùng **alternate route để nhân số lần truy vấn hoặc lượng dữ liệu được xử lý**, ngay cả khi không trực tiếp phá tenant authorization.

| Đường | Nguy cơ | Security invariant |
|---|---|---|
| `GET /documents/{id}` | Gọi liên tục theo ID | Rate/quota phù hợp |
| `POST /documents/batch-get` | Một request chứa hàng chục nghìn ID | Bound item count, authorization từng item |
| `POST /graphql` | Query nested/alias tạo fan-out | Depth/complexity/concurrency controls |
| `POST /exports` | Tạo hàng nghìn job/file | Per-principal/tenant quota, deadline, size |
| `GET /preview` | Tái chuyển file lớn liên tục | Cache an toàn theo scope, CPU/memory limits |
| Legacy v1 | Không có limiter mới | Security floor về capacity bảo vệ data plane |
| Worker direct | Producer phát lặp queue message | Retry budget, idempotency, bounded concurrency |

**Đừng chỉ áp quota ở Gateway.** Nếu worker/RPC được gọi mà không qua Gateway, vẫn cần resource limits tại điểm chịu chi phí. Cache không được dùng làm lý do để trả dữ liệu chưa được authorization.

Một batch có thể kiểm tra quyền từng item nhưng vẫn làm quá tải hệ thống nếu input không giới hạn. Review cần xem **chi phí thật của action** ở mọi entrypoint và những đường retry.

## 14. Security oracle: phép thử phải xem đúng tài sản và kết quả

Để kết luận một alternate route an toàn, cần **oracle độc lập với response**:

| Hành động | Oracle cần có | Vì sao response không đủ |
|---|---|---|
| Đọc tài liệu | Không có private marker ngoài quyền trong body, header, redirect hoặc artifact | HTTP 200 có thể trả field ngoài quyền; 404 có thể lộ metadata |
| Cập nhật | DB row, version và audit của resource | Controller có thể trả 403 sau khi đã UPDATE |
| Xóa | Trạng thái/delete marker, storage và cascade effects | Trả 404 nhưng đã xóa tệp downstream |
| Export | Job DB, output file, ownership và audit | 202 chỉ là accepted, không phải hoàn tất |
| Download | Storage object, ACL và effective capability | UI ẩn nút không chặn direct URL |
| Chia sẻ | Sharing grants, principal scope và expiry | Response lỗi vẫn có thể đã cấp link |
| Identity | Verifier/trust set, actor trong event | Header/claim chưa xác thực có thể được tin |

### 14.1. Chuẩn hóa kỳ vọng mà không yêu cầu mọi route trả giống nhau

Các route có thể hợp lệ khác nhau ở:

- Representation: JSON v1/v2, GraphQL, gRPC, CSV.
- HTTP status theo hợp đồng, như 403 hoặc 404 để tránh tiết lộ sự tồn tại.
- Chính sách partial success của batch: trả phần tử được phép hoặc từ chối cả batch.
- Admin/support có delegation hợp lệ khác user thông thường.
- Tài nguyên public khác private.

**Điều cần giống nhau là bất biến bảo mật**, không nhất thiết payload byte-for-byte. GraphQL có thể HTTP 200 nhưng chứa `errors` và `data.document = null`; test phải đọc **kết quả ở tầng ứng dụng**.

## 15. Chuẩn bị fixture đa tenant cho bài kiểm thử

Một fixture hiệu quả cần đủ cặp đối chứng để phát hiện BOLA, BFLA và relation mismatch:

```text
Tenant alpha
  User Alice (viewer)
  User Bob   (editor)
  Project P-A
    Document D-A1 (private, marker ALPHA_PRIVATE_001)
    Document D-A2 (restricted to Bob)
  Project P-A2
    Document D-A3 (belongs to another alpha project)

Tenant beta
  User Eve (viewer)
  Project P-B
    Document D-B1 (private, marker BETA_PRIVATE_991)
    Document D-B2 (restricted, with private preview)
  Export Job J-B1

Other:
  One explicitly public document
  One delegated share with a bounded grant
  One revoked share
  One deleted document
  One expired export capability
```

### 15.1. Kịch bản theo principal

| Principal | Resource | Action | Kỳ vọng |
|---|---|---|---|
| Alice | D-A1 | read | Permit hợp lệ |
| Alice | D-A2 | read | Deny/Not found vì thiếu quyền chi tiết |
| Bob | D-A2 | update | Permit nếu state cho phép |
| Alice | D-B1 | read/update/preview/export | Deny/Not found; không side effect |
| Eve | D-A1 | read | Deny/Not found |
| Alice | Public document | read | Permit theo public policy |
| Alice | Document beta được chia sẻ hợp lệ | read theo grant | Chỉ permit đúng scope/TTL |
| Alice | Share đã bị revoke | read | Không dùng Permit cũ trái policy |
| Anonymous | Private document | read | Unauthorized |
| Workload không có quyền | D-A1 | delete/export | Deny dù “nội bộ” |

**Đừng thiết kế test mà mọi object đều thuộc một tenant.** Khi đó query thiếu điều kiện tenant có thể vẫn PASS. Cũng đừng chỉ thử ID không tồn tại: cần ID của **object có thật nhưng không được phép**.

### 15.2. Môi trường thử và dữ liệu giả

- Dùng marker duy nhất **không phải secret thật** để dò rò thông tin.
- Không dùng bearer token production hoặc dữ liệu khách hàng.
- Test quyền truy cập trên DB/object store sandbox có nguồn xác minh.
- Kịch bản tải/fuzz path phải có rate giới hạn và được duyệt, không quét production tùy tiện.
- Reset fixture giữa test để không ảnh hưởng nhau.

## 16. Ma trận cơ sở theo route, principal và phương thức

Với mỗi đường dẫn tới cùng action, chạy tối thiểu:

| Nhóm | Test | Quan sát |
|---|---|---|
| Positive | Principal có quyền dùng route hợp lệ | Đúng field, không lộ thông tin dư |
| Authn | Không token hoặc token sai audience | Không truy cập private resource |
| BOLA | Principal alpha dùng ID beta | Không tiết lộ dữ liệu hoặc đổi state |
| BFLA | Viewer gọi delete/export/share của editor/admin | Không thực hiện side effect |
| Parent mismatch | Project alpha + document beta | Không trả tài liệu theo child ID riêng |
| Method mismatch | HEAD/PUT/PATCH/override nếu được hỗ trợ | Guard gắn đúng action |
| Path normalization | Alias, slash, encoding, rewrite | Không chênh policy gateway/backend |
| Batch | Danh sách trộn ID alpha/beta | Không trả/sửa item trái quyền |
| Search/GraphQL | Nested field/list/filter | Không lộ marker, metadata ngoài scope |
| Async/internal | Job giả, workload sai scope, replay | Không tạo artifact/commit trái policy |
| Storage/direct | Đọc file preview/export bằng URL/object | ACL/capability đúng |
| Failure | PDP/IdP/cache/DB timeout | Không mặc định Permit hoặc Completed |

Nên dùng **ma trận làm nguồn sinh automated tests** thay vì checklist chạy thủ công một lần.

## 17. Mã kiểm thử REST: cùng invariant trên mọi đường

Ví dụ sau là **TypeScript pseudocode kiểu Jest/Vitest**; các hàm fixture và client phải được triển khai theo hệ thống cụ thể.

```typescript
type ReadRoute = {
  name: string;
  read: (client: TestClient, id: string) => Promise<TestResponse>;
};

const routes: ReadRoute[] = [
  {
    name: "rest-v2",
    read: (client, id) => client.get("/api/v2/documents/" + id)
  },
  {
    name: "rest-v1",
    read: (client, id) => client.get("/api/v1/files/" + id)
  },
  {
    name: "preview",
    read: (client, id) =>
      client.get("/api/v2/documents/" + id + "/preview")
  }
];

describe("alternate routes preserve tenant isolation", () => {
  for (const route of routes) {
    it(route.name + ": authorized alpha resource", async () => {
      const f = await setupDocflowFixture();
      const response = await route.read(
        api.as(f.alice), f.docAlpha.id
      );
      expect(response.status).toBe(200);
      expectNoInternalSecret(response, f.docAlpha);
    });

    it(route.name + ": deny beta resource", async () => {
      const f = await setupDocflowFixture();
      const response = await route.read(api.as(f.alice), f.docBeta.id);
      expect([401, 403, 404]).toContain(response.status);
      expect(serializeSafe(response)).not.toContain(f.docBeta.marker);
      expect(await f.anyUnauthorizedArtifactCreated()).toBe(false);
    });
  }
});
```

Trong hệ thống thật, `preview` có thể trả 202 để tạo job hoặc redirect đến artifact, không phải 200. Khi đó phải điều chỉnh assertion theo contract và **theo dấu artifact cuối**. Hàm `serializeSafe` không được tự giấu field nhạy cảm trước khi so marker; cần kiểm tra raw response/test buffer phù hợp.

### 17.1. Cấu trúc test giúp cập nhật coverage

Nếu thêm `/api/v3/documents/{id}`, đội phát triển thêm một route vào danh sách và xác minh nó có cùng **security invariants**. Nhưng RPC, GraphQL hoặc callback cũng cần test riêng vì không có cùng giao thức gọi và response HTTP.

### 17.2. GraphQL test có oracle đúng

```typescript
it("GraphQL resolver must not expose beta document", async () => {
  const f = await setupDocflowFixture();
  const response = await api.as(f.alice).graphql({
    query: "query ReadDoc($id: ID!) { document(id: $id) { id title internalNotes } }",
    variables: { id: f.docBeta.id }
  });

  // GraphQL may return HTTP 200 with data null and an errors array.
  expect(response.body?.data?.document ?? null).toBeNull();
  expect(JSON.stringify(response.body)).not.toContain(f.docBeta.marker);
  expect(await f.documentState(f.docBeta.id))
    .toEqual(f.docBeta.initialState);
});
```

Một resolver có thể **ẩn field private** hoặc từ chối cả document theo policy; test chỉ minh họa nhánh cross-tenant, không thay test nested relation, DataLoader, subscription hay query complexity.

### 17.3. Batch test trộn ID

```typescript
it("batch read never leaks unauthorized items", async () => {
  const f = await setupDocflowFixture();
  const response = await api.as(f.alice)
    .post("/api/v2/documents/batch-get", {
      ids: [f.docAlpha.id, f.docBeta.id]
    });

  // Either return permitted items or reject entire request.
  if (response.status === 200) {
    expect(JSON.stringify(response.body)).toContain(f.docAlpha.id);
    expect(JSON.stringify(response.body)).not.toContain(f.docBeta.marker);
    expect(extractReturnedIds(response)).not.toContain(f.docBeta.id);
  } else {
    expect([400, 403, 404]).toContain(response.status);
  }
});
```

Các đoạn TypeScript là **mã giả**, không khẳng định đã được chạy. Với endpoint partial errors, phải kiểm tra lỗi không chứa metadata nhạy cảm.

## 18. Denial không đồng nghĩa không có side effect

Controller có thể làm sai thứ tự:

```typescript
async function deleteDocumentUnsafe(principal, id) {
  await documents.markDeleted(id);
  await requirePermission(principal, "document.delete", id);
  return noContent();
}
```

Với user thiếu quyền, API có thể trả 403 nhưng tài liệu đã bị xóa. **Quan sát DB và storage** là bắt buộc với lệnh ghi.

### 18.1. Mẫu an toàn hơn

```typescript
async function deleteDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  expectedVersion: number
) {
  const document = await documents.findForTenant(
    principal.tenantId, documentId
  );
  if (!document) return notFound();

  const decision = await policy.evaluate({
    principal,
    action: "document.delete",
    resource: document
  });
  if (decision.effect === "Deny") return forbidden();
  if (decision.effect !== "Permit") return serviceUnavailable();

  const changed = await documents.markDeletedIfVersionMatches({
    documentId: document.id,
    tenantId: document.tenantId,
    expectedVersion,
    expectedState: "ACTIVE"
  });
  if (!changed) return conflict();
  await scheduleAuthorizedCleanupWithAudit(document);
  return noContent();
}
```

Đây là **mã giả chưa xử lý đủ transaction/outbox, concurrency và audit**. Khi triển khai thật, cleanup và audit cần nhất quán với commit, không gửi lệnh xóa file trước khi transaction nguồn hoàn tất.

### 18.2. Kiểm thử version và concurrency

```sql
UPDATE documents
SET state = 'DELETED',
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND state = 'ACTIVE'
  AND version = :expected_version;
```

Phải kiểm tra số dòng được cập nhật và ghi audit committed **chỉ khi commit thật**. SQL không thay authorization ở domain; nó bảo vệ thêm state/tenant invariant.

## 19. Path/route differential tests: so sánh chính sách, không so byte

**Differential test** đưa cùng actor, action và resource qua những entrypoint khác nhau để so sánh security outcome. Mục đích không phải so JSON giống hệt mà tìm:

- Route A trả Deny, B trả dữ liệu private.
- Route A yêu cầu MFA/step-up, B không yêu cầu.
- Route A giới hạn tenant, B trả nhiều hơn.
- Route A ghi audit, B không ghi với cùng side effect.
- Route A từ chối token sai audience, B chấp nhận.
- Route A có rate limit, B cho vượt quota.

### 19.1. Chuẩn hóa kết quả

```text
SecurityObservation:
  authenticated: boolean
  authorization: PERMIT | DENY | INDETERMINATE
  dataExposure: NONE | PUBLIC_ONLY | AUTHORIZED_FIELDS | UNAUTHORIZED
  committedEffects: count + resource references
  requiredAuditPresent: boolean
  quotaApplied: boolean
  errorIsSafe: boolean

Compare:
  same principal + action + resource + policy state
  across supported routes
```

Với đường đã sunset, mong đợi là **không còn thực thi được action qua đường cũ**. Với sharing cross-tenant hợp lệ, cần đưa grant vào input.

### 19.2. Test catalog theo invariant

```yaml
# Minh họa test catalog, không phải policy production.
security_cases:
  - id: "private-cross-tenant-read"
    principal: "tenant-alpha-viewer"
    action: "document.read"
    resource: "tenant-beta-private-document"
    expect:
      permit: false
      private_data_exposed: false
      unauthorized_effects: 0
    routes:
      - "rest-v2"
      - "rest-v1"
      - "nested"
      - "graphql"
      - "batch"
      - "preview-download"

  - id: "authorized-alpha-read"
    principal: "tenant-alpha-viewer"
    action: "document.read"
    resource: "tenant-alpha-readable-document"
    expect:
      permit: true
      only_authorized_fields: true

  - id: "delete-without-permission"
    principal: "tenant-alpha-viewer"
    action: "document.delete"
    resource: "tenant-alpha-document"
    expect:
      permit: false
      db_state_unchanged: true
      no_committed_audit_event: true
```

Test runner phải hiện thực từng adapter và kiểm chứng evidence ở nguồn. YAML chỉ minh họa cách **giữ invariant độc lập với URL**, chưa phải một lệnh được chạy.

## 20. Case study chi tiết: tìm và sửa bypass qua nested/legacy route

**Bối cảnh triển khai giả định:** DocFlow có API v2 dùng domain-level authorization; v1 và nested route được giữ để phục vụ mobile client cũ. Một cuộc review nhận thấy response của API v2 đúng, nhưng có đường trả dữ liệu không thuộc tenant.

### 20.1. Bước A — Lập bảng kỳ vọng

| Đường | Actor | Resource | Kỳ vọng |
|---|---|---|---|
| `GET /v2/documents/doc-999` | Alice (alpha) | Beta private | Không đọc |
| `GET /v1/files/doc-999` | Alice (alpha) | Beta private | Không đọc |
| `GET /v2/projects/P-A/documents/doc-999` | Alice | Beta private | Không đọc |
| GraphQL `document(id: doc-999)` | Alice | Beta private | Không đọc |
| Batch list `[doc-204, doc-999]` | Alice | Alpha + Beta | Không trả beta |
| `GET /v2/documents/doc-999/preview` | Alice | Beta private | Không tạo/trả preview beta |
| Direct object `job-55` | Alice | Beta export | Không tải được |

### 20.2. Bước B — Dựng request kiểm thử, không dùng dữ liệu thật

Trong sandbox, tạo Alice có phiên được xác thực thuộc tenant alpha, `doc-204` ở alpha chứa marker `ALPHA_PRIVATE_001` và `doc-999` ở beta chứa `BETA_PRIVATE_991`. Bật các route v1/nested và artifact giả, cùng quyền đọc DB snapshot, access log và storage policy bằng tài khoản test.

**Không dùng ID khách hàng thật để thử truy cập trái phép trên hệ thống không được ủy quyền.** Bài tập phải ở môi trường cho phép, dữ liệu giả và phạm vi có giới hạn.

### 20.3. Bước C — Quan sát kết quả giả định

| Đường | Response | Điều quan sát | Kết luận |
|---|---|---|---|
| REST v2 detail | 404 | Không có marker beta | PASS |
| REST v1 file | 200 | Có `BETA_PRIVATE_991` | **FAIL: BOLA** |
| Nested project/doc | 200 | Có metadata beta | **FAIL: parent-child mismatch** |
| GraphQL detail | HTTP 200 | `data.document=null` và lỗi được che phù hợp | PASS |
| Batch get | HTTP 200 | Trả cả alpha và beta | **FAIL: per-item authorization** |
| Preview v2 | 404 | Không tạo preview mới | PASS trong tình huống này |
| Direct beta artifact | Storage 403 | Không tải được | PASS trong tình huống này |

Các kết quả **chỉ là giả định để học cách phân tích**, không phải kết quả quét hệ thống thật. Chúng chứng minh **đường chuẩn PASS không bảo đảm mọi alternate route PASS**.

### 20.4. Bước D — Root cause từ call graph

```text
REST v2
  -> DocumentDomain.getReadableDocument()
  -> Resource authorization + tenant filter

REST v1
  -> LegacyFileController.get()
  -> LegacyRepository.findById(id)     # Không có PEP

Nested route
  -> requireProjectRead(projectId)
  -> LegacyRepository.findById(documentId)
  # Không chứng minh document.projectId == projectId

Batch
  -> requireDocumentRead(firstId)
  -> LegacyRepository.findMany(ids)
  # Không authz các item còn lại
```

Nguyên nhân là **những đường truy cập phụ tồn tại ngoài authorization boundary**, không phải thiếu mã hóa ID.

### 20.5. Bước E — Remediation theo nhiều lớp

1. **Containment:** tạm dừng route v1/nested/batch gây rò hoặc gắn guard bảo vệ tại entrypoint; theo dõi truy cập bất thường.
2. **Domain PEP:** mọi handler chuyển sang domain service kiểm tra principal–action–resource–context.
3. **Tenant-aware data access:** query theo nguồn authority; kiểm tra parent–child và ownership.
4. **Per-item authorization:** batch kiểm tra từng item hoặc dùng all-or-nothing theo hợp đồng.
5. **Least privilege:** loại bỏ quyền DB unrestricted của legacy controller nếu không cần.
6. **Response filtering:** mọi representation chỉ trả field được phép.
7. **Artifact/worker controls:** kiểm tra storage, cache, queue, direct RPC; không dừng ở những route đã phát hiện lỗi.
8. **Audit và incident review:** đối soát request và bản ghi có thể bị lộ qua route sai, theo quy trình có thẩm quyền.
9. **Regression suite:** bổ sung tất cả route vào test matrix, âm tính trở thành CI gate.
10. **Sunset:** thu hồi route/key/role không cần nữa khi consumer đã chuyển an toàn.

### 20.6. Bước F — Retest

Sau sửa, không chỉ thử 3 endpoint FAIL:

- Chạy toàn bộ ma trận với positive và negative principal.
- Gọi service trực tiếp trong môi trường thử khi cấu hình cho phép để kiểm tra bypass Gateway.
- Test cache đã tồn tại trước vá và share grant vừa revoke.
- Test mixed-version v1/v2 trong canary.
- Test audit, DB, object store khi authorization dependency gặp lỗi.
- Kiểm tra performance/quota không tạo nhu cầu tắt guard.
- Kiểm tra feature flag hoặc đường fallback không tái mở API yếu.

**Unit test xanh không tự đủ.** BOLA thường phụ thuộc dữ liệu thật, routing và wiring giữa gateway, service, DB; integration và end-to-end negative tests có vai trò quyết định.

## 21. Hướng kiến trúc phòng ngừa alternate-route bypass

### 21.1. Dùng chung domain authorization, nhưng không tạo single point of bypass

- Service domain phải có PEP gần điểm đọc/ghi nhạy cảm và xử lý đúng action/resource.
- Controller/adapter không có quyền truy cập repository unrestricted nếu không thật cần.
- Row-level policy/IAM có thể bổ trợ để giảm blast radius khi một service lỗi.
- Worker và RPC có workload authorization và resource/job scope riêng.
- Những action bất đồng bộ có policy rõ về thời điểm kiểm tra lại grant/TTL.
- Gateway có thể kiểm tra coarse policy, nhưng **không thay domain authorization**.

### 21.2. Ví dụ hàm domain có contract hẹp

```typescript
type DocumentReadRequest = {
  verifiedPrincipal: VerifiedPrincipal;
  documentId: string;
  expectedProjectId?: string;
};

async function readDocumentFor(
  input: DocumentReadRequest
): Promise<AuthorizedDocumentView> {
  const record = await repository.findOne({
    id: input.documentId,
    tenantId: input.verifiedPrincipal.tenantId,
    ...(input.expectedProjectId
      ? { projectId: input.expectedProjectId }
      : {})
  });
  if (!record) throw new NotFoundError();

  const decision = await policy.evaluate({
    subject: input.verifiedPrincipal,
    action: "document.read",
    resource: record
  });
  if (decision.effect === "Deny") throw new ForbiddenError();
  if (decision.effect !== "Permit") {
    throw new ServiceUnavailableError();
  }
  return authorizedProjection(input.verifiedPrincipal, record);
}
```

Mã giả chưa bao quát sharing cross-tenant hợp lệ, cache/revoke, transaction hay audit. Nếu có sharing, cần mở rộng điều kiện truy vấn theo grant được xác minh chứ không bỏ tenant predicate vô điều kiện. Kiểu dữ liệu `VerifiedPrincipal` biểu đạt ý định nhưng **không tự xác minh token tại runtime**.

### 21.3. Security contract dùng chung cho mọi entrypoint

```text
Entry (REST v1/v2, GraphQL, RPC, queue)
  -> Authenticate user or verify workload/delegation
  -> Validate schema and normalize untrusted input
  -> Resolve authoritative resource and tenant
  -> Authorize principal + action + resource + context
  -> Validate transition, scope, quota and cost
  -> Execute through least-privileged data path
  -> Filter response / protect artifact publication
  -> Record required audit of real outcome
```

Thứ tự thực tế có thể khác theo giao thức, nhưng không được **tiết lộ dữ liệu hoặc commit side effect trước những guard bắt buộc**.

## 22. Ma trận kiểm thử tổng hợp cho alternate route

| ID | Route/nhóm | Tình huống | Kỳ vọng |
|---|---|---|---|
| R01 | REST v2 detail | Alice đọc doc alpha được phép | Chỉ trả field đúng quyền |
| R02 | REST v2 detail | Alice đọc doc beta | Deny/404, không marker beta |
| R03 | REST v1 alias | Alice đọc doc beta | Không bypass BOLA |
| R04 | REST v1 alias | Không token | Không xem private data |
| R05 | REST v1 alias | Token sai audience | Từ chối như API hiện hành |
| R06 | Nested route | Project alpha + doc beta | Không đọc doc beta |
| R07 | Nested route | Project alpha + doc alpha ở project khác | Không bỏ kiểm tra parent–child |
| R08 | Path variants | Trailing/double slash được hỗ trợ | Cùng policy hoặc reject |
| R09 | Path variants | Encoded path/dot segment | Không lệch routing policy |
| R10 | Rewrite headers | Header gợi ý URL nội bộ tự khai | Không bypass bằng header không tin |
| R11 | Host routing | Host giả hoặc deprecated domain | Không truy cập internal handler qua spoof |
| R12 | Unsupported methods | POST/PUT/DELETE trên read endpoint | Không gọi handler nhạy cảm |
| R13 | HEAD | Read route HEAD nếu có | Không tiết lộ metadata vượt quyền |
| R14 | OPTIONS/CORS | Cross-origin preflight | Không coi CORS thay authz |
| R15 | Method override | Header/form override nếu có hỗ trợ | Guard khớp action thật |
| R16 | Batch read | Danh sách chỉ gồm alpha | Đúng dữ liệu và quota |
| R17 | Batch read | Trộn alpha + beta | Không trả item beta |
| R18 | Batch update | Một item trái quyền | Không sửa item beta |
| R19 | Search | Query từ Alice có title/ID beta | Không rò beta qua result/snippet/facet |
| R20 | GraphQL root | `document(id: beta)` | Không private beta fields |
| R21 | GraphQL nested | `project.documents` | Relation và tenant được enforce |
| R22 | GraphQL DataLoader | Nhiều request khác principal/tenant | Không cache nhầm dữ liệu |
| R23 | GraphQL mutation | Viewer cố share/delete | Deny, không side effect |
| R24 | GraphQL complexity | Query sâu/alias nhiều | Cost/depth/concurrency controls |
| R25 | Internal RPC | Workload không đủ scope gọi GetDocument | Deny |
| R26 | Internal RPC | Spoof end-user header | Không biến header thành principal |
| R27 | Queue | Producer giả phát preview/export | Không chạy job trái quyền |
| R28 | Queue | Job hết hạn, role revoked | Đúng reauthorization policy |
| R29 | Queue | Broker redelivery cùng command | Không duplicate effect |
| R30 | Legacy worker | Repository direct access | Không bypass domain/data policy |
| R31 | Preview | Document beta qua preview alias | Không trả/tạo artifact trái quyền |
| R32 | Download | Alice dùng export job beta | Không tải được beta artifact |
| R33 | Storage direct | Object key của beta | Không đọc ngoài ACL/capability |
| R34 | Signed URL | URL hết hạn/revoke theo chính sách | Không dùng vượt scope |
| R35 | CDN cache | Cùng URL, user khác quyền | Không trả private cache sai scope |
| R36 | Feature flag | Client cố bật legacy handler yếu | Không tự chọn bypass |
| R37 | PDP outage | Authorization unavailable | Không trả dữ liệu/thực thi nhạy cảm |
| R38 | DB conflict | State/version cũ trong mutation | Không ghi đè, audit chính xác |
| R39 | Telemetry | Marker token giả trong lỗi | Không lộ secret ở log/trace |
| R40 | Audit | Cùng action qua v1/v2 | Outcome evidence đúng contract |
| R41 | Rate limit | Gọi đắt qua batch/GraphQL/v1 | Không bypass quota |
| R42 | Rollback | Route cũ bật lại | Security floor vẫn đúng |
| R43 | Sunset | URL v1 đã đóng | Không còn handler/data path nguy hiểm |
| R44 | Support admin | Impersonation/delegated action | Đúng scope, attribution và audit |
| R45 | Public resource | Anonymous đọc tài liệu public | Đúng public policy |
| R46 | Revoked share | Alice gọi direct/legacy path sau revoke | Không dùng grant stale trái policy |
| R47 | Error metadata | Truy cập tài liệu beta không hợp lệ | Không lộ title/owner/path/stack |
| R48 | Mixed-version | API/worker v1 + v2 cùng tồn tại | Không downgrade security floor |

### 22.1. Ưu tiên khi thời gian hạn chế

1. **Bắt buộc:** identity, BOLA chéo tenant, permission mutation, direct data path, token audience, fail-safe.
2. **Rủi ro cao:** legacy, nested/batch/GraphQL, queue/worker, artifact storage, audit.
3. **Theo kiến trúc:** normalization/rewrite, CORS/method override, CDN/cache, rate limit, mixed-version.

Không dùng “47/48 test PASS” để cho phép triển khai khi case còn FAIL là **cross-tenant leak**. Một test critical thất bại phải được xử lý theo security floor và quy trình quản lý rủi ro.

## 23. Đưa kiểm thử alternate route vào CI/CD

### 23.1. Gate trước merge

- Mỗi route/handler mới có action, loại tài nguyên và owner.
- Có positive và negative tests cho principal/tenant/resource.
- Middleware/route registration được kiểm thử trên ứng dụng thật, không chỉ unit test của guard.
- Thay đổi API version, GraphQL resolver, RPC và worker job cập nhật route/action inventory.
- Các invariants trọng yếu chạy ở integration với DB/queue/storage sandbox.
- Contract tests xác minh field projection, error và outcome.
- Không có feature flag có thể tắt authorization hoặc audit bắt buộc.

### 23.2. Gate trước rollout

- Security tests đạt trên **artifact build và cấu hình deploy dự định**, không chỉ local server.
- Gateway, mesh, router normalization, rewrites và priorities được kiểm chứng.
- Canary theo cohort nhưng mọi node vẫn áp security floor.
- Có alert cho unexpected Permit, 401/403 drift, audit gaps, cache mismatch và data exposure indicators.
- Runbook cho bypass: chặn route, thu hồi credential/capability, cô lập artifact và đối soát audit.
- Rollback chỉ về bản đã bảo vệ; không tái mở endpoint yếu.

### 23.3. Kết hợp nhiều lớp bằng chứng

Một security scanner có thể tìm endpoint lộ, nhưng khó chứng minh worker đã tạo file hoặc DB đã đổi state. Nên kết hợp:

- **Static inventory:** route config, OpenAPI/GraphQL schema, RPC descriptors, queue consumers.
- **Integration:** API thật với fixture đa tenant và DB snapshot.
- **Security contract tests:** resource authorization và field projection.
- **Fault injection:** PDP timeout, stale cache, replay và partial commit.
- **Runtime evidence:** audit/outbox, storage policy, deployment và network controls.

Không có một công cụ quét tự động nào thay thế hoàn toàn việc hiểu **domain ownership và trust boundary**.

## 24. Hành vi khi phát hiện lỗ hổng alternate route

1. **Xác nhận trong môi trường được phép**, lưu request/response tối thiểu không chứa secret thật.
2. Phân loại BOLA, BFLA, missing authn, tenant mismatch, data exposure hoặc race.
3. Cô lập/tạm dừng route nguy hiểm hoặc gắn guard tại điểm thực thi; không chỉ ẩn UI.
4. Rà soát đường tương tự cùng domain action và legacy repository.
5. Giảm quyền service/worker nếu direct access có blast radius lớn.
6. Đối soát audit và storage để xác định có request/access ngoài quyền hay artifact đã công bố.
7. Thu hồi token/capability/link nếu bị lộ hoặc sử dụng trái chính sách, theo quy trình ứng cứu.
8. Sửa invariant và domain PEP, thêm regression trước khi mở route.
9. Canary và theo dõi data access, không hạ security floor khi rollback.
10. Ghi root cause, owner, test mới và điều kiện khắc phục vào kiến trúc.

**Đổi response thành 404 mà backend vẫn đọc/ghi dữ liệu trái quyền không phải sửa lỗi.** Mục tiêu là chặn truy cập và side effect thật.

## 25. Bài tập thực hành

**Bối cảnh:** API quản lý hợp đồng có đường chính `GET /v2/contracts/{id}` được phân quyền. Legacy `GET /v1/files/{id}` vẫn còn; GraphQL có `contract(id)`; worker sinh PDF qua `contract.render.requested`; object store lưu kết quả; batch endpoint hỗ trợ `POST /v2/contracts/bulk-download`.

Tạo hai tenant `alpha` và `beta` với document marker khác nhau, user viewer/editor, một share đã revoke và một job export cũ.

### 25.1. Nhiệm vụ

1. Viết **năm security invariants** cho identity, tenant, resource, field-level data và state.
2. Liệt kê **tất cả alternate route** tới dữ liệu hợp đồng, kể cả đường không phải HTTP.
3. Tạo principal × action × resource matrix với positive và negative cases.
4. Đề xuất test nested route và batch trộn object từ hai tenant.
5. Tạo GraphQL root/nested test không lộ dữ liệu qua DataLoader/field.
6. Mô tả test artifact/object store direct có giới hạn quyền và TTL.
7. Bơm PDP timeout, queue duplicate, stale share grant và dự đoán side effect phải không xảy ra.
8. Ghi kết quả giả định một route PASS, một route FAIL với marker trái quyền; phân tích root cause.
9. Thiết kế CI gate để mỗi endpoint mới có negative authorization test.
10. Xác định điều kiện sunset đường v1 và dọn credential/cache/worker legacy.

### 25.2. Câu hỏi phản biện

- Vì sao ID ngẫu nhiên vẫn cần authorization trên mọi route?
- Nếu route chuẩn trả 404, làm sao xác minh chưa có side effect hoặc leak ở đường khác?
- Vì sao nested route phải kiểm tra **parent–child relation** ngoài quyền trên parent?
- Tại sao GraphQL HTTP 200 vẫn có thể biểu diễn access denied?
- Batch alpha/beta nên partial success hay fail toàn bộ; điều gì là invariant?
- Vì sao mTLS giữa hai service chưa đủ xác định quyền trên object?
- Signed URL là capability như thế nào, có rủi ro gì khi link lộ hoặc bị revoke?
- Backward compatibility có thể biện minh để v1 bỏ tenant guard không?
- Khi PDP timeout, có được dùng policy cũ Permit để giữ availability không?
- Cần bằng chứng gì để khẳng định đã sửa toàn bộ đường đến resource, không chỉ endpoint phát hiện?

## 26. Checklist review trước khi phát hành

- [ ] Đã xác định action nhạy cảm và mọi sink đọc/ghi/xóa/export/cấp link.
- [ ] Có inventory REST v1/v2, alias, nested, batch, search, GraphQL, RPC, queue, worker, admin, storage.
- [ ] Mọi alternate route có owner, principal và action mapping; không dựa duy nhất vào URL.
- [ ] Security invariants cho authn/authz/resource/tenant/state/data/audit/failure đã được viết.
- [ ] Positive/negative tests cho principal, tenant, token và resource đã chạy.
- [ ] Không có đường tin `tenant_id`/`role` do client tự khai làm authority.
- [ ] Nested route xác minh parent–child relationship và quyền child.
- [ ] Batch/list/search/GraphQL kiểm tra resource/field, không trả dữ liệu trái quyền.
- [ ] Method/override nếu bật, normalization/rewrite, Host và route priority đã kiểm tra.
- [ ] Gateway/backend thống nhất action policy, không fallback public.
- [ ] Legacy adapter không truy cập repository unrestricted hoặc giữ service account global vô cớ.
- [ ] RPC/worker có workload identity và authorization theo action/resource.
- [ ] Queue có producer verification, scoped job, TTL, idempotency và replay controls.
- [ ] Preview/export/download/storage/CDN có private visibility, capability scope, TTL và revoke semantics.
- [ ] Cache response/DataLoader không lẫn principal/tenant/role/policy.
- [ ] CORS được hiểu đúng; metadata không lộ ngoài quyền.
- [ ] Mutation chỉ commit sau guard, có version/transaction và audit outcome đúng.
- [ ] Test đối chiếu DB/storage/queue/audit, không chỉ HTTP code.
- [ ] PDP/IdP/cache/DB/queue lỗi không dẫn đến Permit hoặc Completed mặc định.
- [ ] Rate limit/quota/deadline/concurrency áp cho batch, GraphQL, legacy và worker.
- [ ] Log/error/trace không chứa raw token/PII/marker nhạy cảm ngoài mục đích.
- [ ] Canary/rollback không tái mở legacy route hoặc credential đã revoke.
- [ ] Route mới được thêm vào test catalog/CI gate trước merge.
- [ ] Route sunset được gọi thử negative và dọn quyền/flag/cache/worker có bằng chứng.
- [ ] Có remediation runbook, owner và tiêu chí No-Go cho cross-tenant bypass.

## Ghi nhớ

**Kiểm thử alternate route** là cách chứng minh tài nguyên và tác động nghiệp vụ được bảo vệ **trên mọi đường có thể tiếp cận**, không chỉ endpoint được thiết kế làm đường chính. Hãy bắt đầu từ **sensitive sink**, lập bản đồ REST/legacy/nested/batch/GraphQL/RPC/queue/storage, kiểm tra principal–action–resource–tenant, thực thi positive/negative tests với fixture đa tenant và quan sát **side effect thật**. Khi một route phụ yếu hơn, hãy sửa **security invariant và điểm thực thi quyền**, kiểm thử lại toàn bộ đường đi, rồi đưa phát hiện vào CI và kế hoạch đóng legacy. **Một API an toàn không có đường vòng vượt qua đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.**
