# Permission bundle: Đóng gói quyền trong mô hình Authorization

## 1. Permission bundle là gì?

**Permission bundle** là một **tập hợp có tên của những permission nhỏ, có thể tái sử dụng và quản lý như một đơn vị**. Thay vì cấp từng quyền `document:read`, `document:comment:create` và `document:update-content` lặp lại cho nhiều vai trò hoặc nhóm người dùng, hệ thống định nghĩa bundle chứa những permission phù hợp với một nhiệm vụ.

Ví dụ, trong SaaS quản lý tài liệu:

```text
bundle document-reader:
  document:read

bundle document-reviewer:
  document:read
  document:comment:create

bundle document-editor:
  document:read
  document:update-content
```

Một bundle giúp mô hình quyền **dễ diễn đạt, tái sử dụng, rà soát và thay đổi có kiểm soát**. Tuy nhiên, **có permission trong bundle chưa đồng nghĩa request được phép**: policy còn phải xét chủ thể, action, resource cụ thể, tenant và ngữ cảnh.

**Permission bundle không phải một thành phần chuẩn bắt buộc trong mọi mô hình RBAC**. Đây là mẫu thiết kế đóng gói tập quyền; sản phẩm và framework có thể gọi là *permission set*, *capability set*, *permission group* hoặc dùng cấu trúc khác. Đừng giả định mọi hệ thống có cùng cú pháp, cơ chế kế thừa hay ngữ nghĩa cấp quyền.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, khái niệm này kết nối mô hình **subject – action – resource – context**, RBAC/ABAC, quyền cấp đối tượng và tenant với thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử truy cập vượt quyền.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **permission**, **bundle**, **role**, **role binding**, **entitlement** và **policy decision**.
2. Thiết kế bundle nhỏ gọn dựa trên công việc, không gom quyền nhạy cảm ngoài nhu cầu.
3. Xử lý bundle lồng nhau, trùng permission, xung đột, scope tenant và phiên bản.
4. Kết hợp việc có permission với điều kiện ABAC, ACL/ownership và `default deny` tại server.
5. Kiểm thử thay đổi bundle, thu hồi, cache và hành vi khi thiếu dữ liệu hoặc gặp lỗi đánh giá.

## 2. Đặt bundle vào chuỗi cấp quyền

Giả sử nhân viên An giữ vai trò `reviewer` trong tenant `T1`. Role này tham chiếu bundle `document-reviewer`, gồm quyền đọc và bình luận. Khi An muốn bình luận vào tài liệu `D42`, backend phải kiểm tra nhiều cấp:

```mermaid
flowchart TD
    A["Subject An"] --> B["Role binding: reviewer tại T1"]
    B --> C["Role reviewer"]
    C --> D["Bundle document-reviewer v2"]
    D --> E["Permission document:comment:create"]
    E --> F["Policy: tenant, trạng thái, classification, ACL"]
    F --> G{"Quyết định cuối PERMIT?"}
    G -->|Có| H["PEP cho tạo bình luận"]
    G -->|Không| I["PEP không thực thi"]
```

Để hiểu rõ, cần phân biệt:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Permission** | Action cụ thể nào có thể được cấp? | `document:comment:create` |
| **Bundle** | Những permission nào thường đi cùng nhau? | `document-reviewer = {read, comment:create}` |
| **Role** | Một trách nhiệm nghiệp vụ cần những tập quyền nào? | `reviewer` dùng bundle `document-reviewer` |
| **Role binding** | Subject được gán role ở phạm vi nào? | `An → reviewer@T1`, còn hiệu lực |
| **Entitlement / grant** | Quyền thực tế được cấp cho subject qua nguồn nào? | Grant do role, group/IdP hoặc cấp trực tiếp theo thiết kế |
| **Policy** | Điều kiện nào làm một yêu cầu được phép hoặc bị từ chối? | Phải cùng tenant, tài liệu ở `review`, không bị cấm |
| **Decision / PEP** | Request này có được thực hiện ngay lúc này không? | `PERMIT`/`DENY` và thực thi tại API |

Một hệ thống có thể cho role tham chiếu nhiều bundle; một hệ thống khác cho phép gán bundle trực tiếp cho user. Hai phương án đều cần **scope, nguồn cấp, vòng đời, phê duyệt và audit rõ ràng**. Không nên trộn bundle với role hoặc coi việc sở hữu bundle là một `PERMIT` trên mọi đối tượng.

### Permission khác hành động HTTP

Action nên đặt theo nghiệp vụ, không suy từ HTTP method:

| Endpoint minh họa | Permission cụ thể | Tại sao không chỉ dùng `GET`/`PATCH`? |
| --- | --- | --- |
| `GET /documents/{id}` | `document:read` | Quyền đọc đối tượng, không tự cho phép tải file |
| `POST /documents/{id}/comments` | `document:comment:create` | Bình luận khác sửa nội dung |
| `PATCH /documents/{id}/content` | `document:update-content` | Không cho sửa `tenantId`, `ownerId`, ACL |
| `POST /documents/{id}/share` | `document:share` | Thay quyền truy cập của người khác |
| `POST /documents/{id}/export` | `document:export` | Xuất dữ liệu có rủi ro riêng |

Nếu dùng permission mơ hồ như `document:manage`, cần quy định chính xác nó bao gồm gì. Không để việc thêm endpoint mới tự động trở thành quyền mới của mọi role đang giữ `manage`.

## 3. Lợi ích và giới hạn của permission bundle

| Lợi ích | Ý nghĩa thực tế |
| --- | --- |
| **Tái sử dụng** | Nhiều role cùng dùng bundle `document-reader` thay vì sao chép danh sách action |
| **Dễ review** | Người phụ trách nghiệp vụ nhìn thấy nhóm quyền theo nhiệm vụ |
| **Giảm sai sót khi cấp quyền** | Các permission thường đi cùng nhau được đóng gói có chủ đích |
| **Quản lý thay đổi** | Có thể version hóa, xem diff, kiểm thử trước khi phát hành |
| **Truy vết** | Biết permission hiệu lực đến từ bundle/role/binding nào |
| **Gắn chính sách** | Có thể tham chiếu bundle trong mô hình role, nhưng vẫn áp điều kiện resource/context |

Bundle cũng mang rủi ro nếu thiết kế sai:

- **Privilege amplification:** thêm `document:export` vào bundle phổ biến làm mọi role tham chiếu bundle có thể được hưởng quyền xuất.
- **Bundle quá rộng:** `all-document-operations` khiến nhiệm vụ chỉ đọc bị cấp cả quyền share/delete.
- **Bundle lồng nhau phức tạp:** khó biết permission nào được thừa hưởng, dễ tạo chu trình hoặc quyền ngoài ý muốn.
- **Không gắn scope:** `document-reviewer@T1` bị hiểu như quyền trên toàn hệ thống.
- **Cache lỗi thời:** bundle đã đổi nhưng PDP/PEP dùng permission của phiên bản cũ.
- **Rà soát hình thức:** reviewer chỉ thấy tên bundle mà không thấy toàn bộ tập quyền đã mở rộng.

Vì vậy, **bundle là công cụ quản trị quyền, không phải cơ chế bảo mật tự động**. Cần kiểm tra tập quyền hiệu lực, có owner, scope và policy thực thi đúng.

## 4. Thiết kế danh mục permission trước khi tạo bundle

Bundle chất lượng cần bắt đầu từ **permission catalog** ổn định:

| Permission | Resource | Ý nghĩa | Nhạy cảm? | Điều kiện thường gặp |
| --- | --- | --- | --- | --- |
| `document:read` | Document | Đọc trường được phép | Tùy classification | Cùng tenant; ACL khi restricted |
| `document:comment:create` | Document | Thêm bình luận | Trung bình | Tài liệu ở trạng thái review, được đọc |
| `document:update-content` | Document | Sửa nội dung | Trung bình/cao | Owner, `draft`, tenant đúng |
| `document:export` | Document/export | Xuất dữ liệu | Cao | `published`, classification cho phép, MFA |
| `document:share` | Document/ACL | Cấp quyền cho người khác | Cao | Quyền quản lý chia sẻ, target trong scope |
| `document:delete` | Document | Xóa hoặc đưa vào trạng thái xóa | Cao | Workflow/phê duyệt riêng |

Trước khi chọn thành viên một bundle, phải biết permission bảo vệ **thao tác nào** và **không bao gồm thao tác nào**. Quyền đọc không tự bao gồm xuất; quyền sửa nội dung không bao gồm sửa owner/tenant; quyền chia sẻ không tự cấp quyền sửa role quản trị.

### Xác định loại bundle theo nhiệm vụ

Một cách đặt tên rõ ràng:

| Bundle | Permission đề xuất | Không bao gồm |
| --- | --- | --- |
| `document-read-basic` | `document:read` | Comment, update, export, share |
| `document-review-basic` | `document:read`, `document:comment:create` | Update, export, share |
| `document-edit-own` | `document:read`, `document:update-content` | Thay owner/tenant, export |
| `document-export-approved` | `document:export` | Xóa, chia sẻ, thay policy |
| `document-share-manager` | `document:share` | `user:grant-admin`, xóa audit |

Không bắt buộc bundle nào cũng chứa `read`: ví dụ `document-export-approved` có thể chỉ diễn tả quyền *có thể được xét khi xuất*, và policy/runtime vẫn phải kiểm soát các điều kiện dữ liệu. Nếu export cần điều kiện `read`, phải mô tả sự phụ thuộc đó rõ trong policy hoặc yêu cầu cả hai permission theo thiết kế đã thống nhất.

## 5. Bundle và ranh giới tenant, object, field

**Bundle là tập permission; binding/grant và policy quyết định phạm vi thực thi.** Một role `editor` có bundle `document-edit-own` trong tenant `T1` không được sửa tài liệu thuộc `T2`, kể cả tên permission không nhắc tới tenant.

| Độ hạt | Ví dụ | Câu hỏi chính sách |
| --- | --- | --- |
| **Global** | Quyền cấu hình nền tảng | Ai được quản trị toàn hệ thống, có cần phê duyệt độc lập? |
| **Tenant** | `reviewer@T1` | Subject còn membership đúng ở `T1` không? |
| **Project/workspace** | Chỉ project `P8` | Tài liệu có thực sự thuộc project này không? |
| **Object** | Chỉ document `D42` | Owner/ACL hoặc quan hệ chia sẻ còn hiệu lực không? |
| **Field** | Sửa `document.content` | Có thể sửa `ownerId`, `classification`, `tenantId` không? |
| **Context** | Cần MFA, trạng thái `draft` | Điều kiện thời điểm truy cập có thỏa không? |

**Cấp bundle ở tenant không thay thế object-level authorization.** Nếu `document:read` là permission cấp tenant, policy vẫn có thể yêu cầu tài liệu không bị xóa, thuộc cùng tenant, và một tài liệu `restricted` phải có ACL riêng cùng MFA.

Một vấn đề thiết kế cần làm rõ là **bundle có chứa điều kiện hay chỉ chứa permission?** Hai cách đều có thể dùng:

1. **Bundle thuần permission:** bundle chứa danh sách action; PDP/policy xử lý tenant, owner, trạng thái, MFA.
2. **Bundle có constraint:** bundle chứa permission kèm điều kiện/phạm vi riêng.

Bài này ưu tiên **bundle thuần permission**, nhằm tách việc đóng gói permission khỏi evaluation ABAC/ACL. Nếu hệ thống chọn bundle có constraint, cần quy định ngữ nghĩa kết hợp giữa constraint ở bundle, role, grant và policy, không được phép một constraint rộng hơn vô hiệu rào chắn toàn cục.

## 6. Ví dụ xuyên suốt: Permission bundle cho SaaS quản lý tài liệu

Giả sử sản phẩm có `Tenant T1/T2` và các vai trò `viewer`, `reviewer`, `editor`, `data_exporter`. Document gồm `id`, `tenantId`, `ownerId`, `status`, `classification`, `version`, ACL.

### Chính sách nghiệp vụ

1. Mọi request đòi **membership active** của subject trong tenant hiện hành đã được server xác minh.
2. Resource thực phải thuộc cùng tenant, chưa bị xóa.
3. Tài liệu `internal` được đọc khi subject có `document:read` trong tenant.
4. Tài liệu `restricted` chỉ được đọc nếu subject có `document:read`, có ACL đọc cho đúng object **và** phiên đã MFA hợp lệ.
5. `document:comment:create` cần quyền đọc cùng đối tượng, chỉ khi tài liệu ở trạng thái `review`.
6. `document:update-content` chỉ được trên tài liệu `draft` do chính subject sở hữu.
7. `document:export` chỉ thực hiện với tài liệu `internal`, `published`, khi MFA hợp lệ.
8. Các action chưa khai báo, gồm `document:delete`, **mặc định không được phép**.

### Ma trận role → bundle

| Role được gán tại tenant | Bundle | Permission tiềm năng |
| --- | --- | --- |
| `viewer@T1` | `document-read-basic@v1` | Read |
| `reviewer@T1` | `document-review-basic@v2` | Read, comment |
| `editor@T1` | `document-edit-own@v1` | Read, update-content |
| `data_exporter@T1` | `document-export-approved@v1` và `document-read-basic@v1` | Read, export |

**“Permission tiềm năng” không phải quyết định cuối.** Editor ở `T1` vẫn bị từ chối sửa `D42` nếu owner là người khác. Data exporter chưa MFA vẫn bị chặn, dù role chứa quyền `document:export`.

### Các request cần phân biệt

| Yêu cầu | Bundle có permission? | Điều kiện khác | Kết quả cuối |
| --- | --- | --- | --- |
| Reviewer T1 đọc tài liệu internal T1 | Có `read` | Cùng tenant, không xóa | `PERMIT` |
| Reviewer T1 bình luận tài liệu ở `review` | Có `comment:create` | Có `read`, đúng tenant, trạng thái | `PERMIT` |
| Reviewer T1 sửa tài liệu `draft` | **Không** có `update-content` | Dù cùng tenant | `DENY` |
| Editor T1 sửa tài liệu draft do mình sở hữu | Có `update-content` | Owner/status/tenant hợp lệ | `PERMIT` |
| Editor T1 sửa tài liệu của người khác | Có `update-content` | Owner không khớp | `DENY` |
| Viewer T1 đọc tài liệu restricted không có ACL | Có `read` | Thiếu ACL | `DENY` |
| Data exporter T1 xuất internal published, MFA xác minh | Có `export` | Đủ điều kiện | `PERMIT` |
| Data exporter T1 xuất restricted | Có `export` | Policy không cho xuất restricted | `DENY` |
| Admin T1 thử xem tài liệu T2 nhờ bundle | Có thể có `read` ở T1 | Resource khác tenant | `DENY` |
| Role bất kỳ gọi `document:delete` | Không có permission tương ứng | Action chưa được cấp | `DENY` |
| Role hợp lệ nhưng PIP timeout khi tải membership | Chưa xác định quyền đáng tin | Lỗi đánh giá | Không thực thi; có thể `INDETERMINATE` |

## 7. Cấu trúc dữ liệu và phiên bản bundle

Một bundle nên có thông tin để giải thích và quản trị:

| Trường | Công dụng |
| --- | --- |
| `id`, `version` | Nhận diện chính xác nội dung bundle |
| `purpose`, `owner` | Lý do nghiệp vụ và người chịu trách nhiệm |
| `permissions` | Tập action nguyên tử được bao gồm |
| `includes` | Các bundle khác được tái sử dụng, nếu cho phép lồng nhau |
| `scopePolicy` | Loại phạm vi được phép gán: tenant/project/global |
| `riskLevel` | Tín hiệu dùng cho review, không tự cấp quyền |
| `status` | Draft, approved, published, retired theo workflow |
| `digest`, `reviewEvidence` | Liên kết nội dung được duyệt với bản phát hành |

Ví dụ YAML **pseudocode** (không phải schema của một engine cụ thể):

```yaml
bundles:
  - id: document-read-basic
    version: 1
    purpose: Read documents under the applicable policy
    scopePolicy: tenant
    status: published
    permissions:
      - document:read

  - id: document-review-basic
    version: 2
    purpose: Read and comment on review-stage documents
    scopePolicy: tenant
    status: published
    includes:
      - id: document-read-basic
        version: 1
    permissions:
      - document:comment:create

  - id: document-export-approved
    version: 1
    purpose: Export approved internal documents
    scopePolicy: tenant
    status: published
    permissions:
      - document:export

roles:
  - id: reviewer
    bundleRefs:
      - id: document-review-basic
        version: 2

bindings:
  - subjectId: u17
    roleId: reviewer
    tenantId: T1
    active: true
```

Thông tin `purpose` chỉ mô tả ý định. Quy tắc “chỉ bình luận ở `review`” và “chỉ xuất `internal` đã `published`” **phải được PDP/PEP thực thi**, không tự xuất hiện từ chuỗi `purpose`.

### Phân biệt version, status và hiệu lực

- **Draft:** đang sửa; PDP không được tự động dùng.
- **Approved:** nội dung đã qua review, nhưng chưa chắc triển khai.
- **Published:** artifact được phát hành; cần xác nhận PDP đã nạp đúng version.
- **Effective:** version thực sự đang được PDP sử dụng tại một môi trường.
- **Retired:** không còn được chọn cho grant/role mới; các tham chiếu cũ cần kế hoạch di chuyển.

Thay đổi `document-review-basic@v2` sang `v3` phải có **diff quyền**. Nếu `v3` thêm `document:export`, mọi binding tham chiếu đến `v3` có khả năng được mở rộng quyền. Đó là thay đổi bảo mật, không phải chỉnh mô tả đơn thuần.

## 8. Bundle lồng nhau, quyền hiệu lực và xung đột

Nếu bundle có thể tham chiếu bundle khác:

```mermaid
flowchart BT
    Reader["document-read-basic v1: read"] --> Reviewer["document-review-basic v2: comment"]
    Reader --> Editor["document-edit-own v1: update-content"]
    Reader --> Exporter["document-export-workflow v1: export"]
```

Trong sơ đồ, một cạnh `Reader → Reviewer` nghĩa `Reviewer` **bao gồm** permission của `Reader`. Bundle có thể được biểu diễn bằng phép hợp các tập:

```text
effectivePermissions(bundle) =
  directPermissions(bundle)
  UNION effectivePermissions(each included bundle)

effectivePermissions(subject, tenant) =
  UNION các bundle hợp lệ đến từ role/grant đang có hiệu lực
  trong ĐÚNG tenant (và đúng các scope khác được hỗ trợ)
```

Phép hợp chỉ xây tập quyền **có thể dùng để xét**. Nếu hệ thống hỗ trợ `DENY` tường minh, điều kiện ABAC hoặc quyền ACL, cần phối hợp theo policy và thuật toán được định nghĩa; không đơn giản lấy `PERMIT` nếu permission có mặt trong set.

### Bốn lỗi thường gặp

1. **Chu trình:** `bundle A → B → A` khiến resolver lặp vô hạn hoặc không tính được.
2. **Phiên bản không cố định:** `includes: latest` làm thêm quyền ngoài quy trình đã phê duyệt.
3. **Bundle không tồn tại:** engine không tìm thấy dependency, nhưng code vẫn bỏ qua lỗi rồi cho phép theo dữ liệu chưa hoàn chỉnh.
4. **Bùng nổ đặc quyền:** role phổ biến kế thừa một bundle nhạy cảm sau một lần thay đổi không được đánh giá tác động.

Trùng permission trong nhiều bundle có thể được **deduplicate** để tính tập hiệu lực, nhưng audit vẫn nên biết **nguồn grant nào** đưa permission đó vào. Khi thu hồi một binding, permission có thể vẫn còn do binding/ACL khác; không được báo rằng toàn bộ quyền đã biến mất nếu chưa xác minh.

## 9. Ví dụ TypeScript: mở rộng bundle có kiểm tra version và chu trình

Đoạn mã sau tập trung vào **đóng gói và mở rộng permission**. Các loại permission được liệt kê rõ để action lạ không tự được cấp; nguồn dữ liệu bên ngoài vẫn phải được kiểm tra schema tại runtime.

```ts
const PERMISSIONS = [
  "document:read",
  "document:comment:create",
  "document:update-content",
  "document:export",
  "document:share",
] as const;

type Permission = (typeof PERMISSIONS)[number];
type BundleRef = { id: string; version: number };
type BundleDefinition = {
  ref: BundleRef;
  permissions: readonly Permission[];
  includes: readonly BundleRef[];
  status: "published" | "retired";
};

type BundleCatalog = ReadonlyMap<string, BundleDefinition>;

function bundleKey(ref: BundleRef): string {
  // Các ID/version phải được validate ở adapter trước khi dùng làm key.
  return JSON.stringify([ref.id, ref.version]);
}

function expandBundle(
  root: BundleRef,
  catalog: BundleCatalog,
  visiting = new Set<string>(),
  memo = new Map<string, ReadonlySet<Permission>>(),
): ReadonlySet<Permission> {
  const key = bundleKey(root);
  const cached = memo.get(key);
  if (cached) return cached;
  if (visiting.has(key)) throw new Error("bundle-cycle");

  const bundle = catalog.get(key);
  if (!bundle || bundle.status !== "published") {
    throw new Error("bundle-version-unavailable");
  }
  if (bundleKey(bundle.ref) !== key) {
    throw new Error("bundle-identity-mismatch");
  }
  visiting.add(key);
  try {
    const expanded = new Set<Permission>();
    for (const permission of bundle.permissions) {
      // Runtime allowlist: dữ liệu lấy từ kho không mặc nhiên đúng TS type.
      if (!PERMISSIONS.includes(permission)) {
        throw new Error("unknown-permission");
      }
      expanded.add(permission);
    }
    for (const childRef of bundle.includes) {
      for (const permission of expandBundle(childRef, catalog, visiting, memo)) {
        expanded.add(permission);
      }
    }
    memo.set(key, expanded);
    return expanded;
  } finally {
    visiting.delete(key);
  }
}
```

Resolver này có chủ đích **throw khi bundle bị thiếu, chưa phát hành, sai định danh hoặc có chu trình**. PEP không được bắt exception đó rồi trả `ALLOW`. Với hệ thống lớn, có thể validate toàn bộ dependency graph trước khi phát hành và cache kết quả theo **phiên bản đã xác minh** thay vì mở rộng mỗi request.

**Một lưu ý quản trị:** một bundle version đã publish nên bất biến. Nếu artifact `v2` bị sửa tại chỗ trong kho, `memo` có thể chứa tập quyền cũ trong khi những PDP khác tải tập quyền mới. Cần dùng digest/version và cơ chế kích hoạt nguyên tử.

## 10. Kết hợp bundle với quyết định authorization trên object

Mở rộng bundle chỉ xác định **permission hiệu lực theo grant**. Muốn ra quyết định, cần thêm subject, action, resource và context đã được xác minh.

```ts
type RoleBinding = {
  subjectId: string;
  tenantId: string;
  bundleRefs: readonly BundleRef[];
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "review" | "published" | "deleted";
  classification: "internal" | "restricted";
  readerAclIds: readonly string[];
};

type AuthorizationInput = {
  subjectId: string;
  activeTenantId: string;
  membershipActive: boolean;
  bindings: readonly RoleBinding[];
  action: string;
  document: DocumentResource;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function evaluateDocumentAccess(
  input: AuthorizationInput,
  catalog: BundleCatalog,
): Decision {
  const deny = (reasonCode: string): Decision => ({ effect: "DENY", reasonCode });
  const d = input.document;

  // Tenant và membership đến từ nguồn có thẩm quyền, không từ client.
  if (input.membershipActive !== true) return deny("inactive-membership");
  if (d.tenantId !== input.activeTenantId || d.status === "deleted") {
    return deny("tenant-or-resource-denied");
  }

  const permissions = new Set<Permission>();
  for (const binding of input.bindings) {
    if (!binding.active || binding.subjectId !== input.subjectId ||
        binding.tenantId !== input.activeTenantId) continue;
    for (const ref of binding.bundleRefs) {
      for (const permission of expandBundle(ref, catalog)) {
        permissions.add(permission);
      }
    }
  }

  if (!PERMISSIONS.some(p => p === input.action) ||
      !permissions.has(input.action as Permission)) {
    return deny("no-granted-permission");
  }

  const isRestricted = d.classification === "restricted";
  if (isRestricted &&
      (!d.readerAclIds.includes(input.subjectId) ||
       input.mfaVerified !== true)) {
    return deny("restricted-access-conditions");
  }
  if (d.classification !== "internal" && !isRestricted) {
    return deny("invalid-classification");
  }

  switch (input.action) {
    case "document:read":
      return { effect: "PERMIT", reasonCode: "read-allowed" };
    case "document:comment:create":
      if (permissions.has("document:read") && d.status === "review") {
        return { effect: "PERMIT", reasonCode: "review-comment-allowed" };
      }
      break;
    case "document:update-content":
      if (d.status === "draft" && d.ownerId === input.subjectId) {
        return { effect: "PERMIT", reasonCode: "own-draft-update-allowed" };
      }
      break;
    case "document:export":
      if (!isRestricted && d.status === "published" &&
          input.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "approved-export-allowed" };
      }
      break;
  }
  return deny("policy-conditions-not-met");
}
```

### Những giới hạn cố ý của ví dụ

- Bộ dữ kiện đầu vào phải được **adapter kiểm tra kiểu ở runtime**. Dữ liệu như `status="something"`, sai tenant, `mfaVerified="true"` hay role/grant không thể tải **không được tạo `PERMIT`**.
- Mô hình minh họa dùng `DENY` cho các yêu cầu đã đánh giá được và chỉ ra nhánh `PERMIT` tường minh. Khi catalog/PIP lỗi, hàm có thể **throw**, để PEP xử lý như lỗi đánh giá (hoặc `INDETERMINATE` với engine hỗ trợ), không coi là `DENY` do thiếu quyền.
- `RoleBinding` ở ví dụ chứa bundle trực tiếp để code dễ theo dõi. Trong hệ thống RBAC chuẩn hơn, binding có thể trỏ tới `roleId`, và role definition trỏ tới bundle. Khi đó phải mở rộng qua role **đã được phát hành và đúng version/scope**.
- Phần điều kiện được viết để minh họa và chỉ xử lý bốn action đã nêu. Action `document:share` có trong catalog nhưng **không có nhánh cho phép**, vì đó là thao tác nhạy cảm cần policy riêng.
- Nếu có rule **explicit deny** hoặc các điều kiện toàn cục như chặn tài khoản bị khóa, hãy áp theo chính sách phối hợp trước khi quyết định cuối. Việc có permission trong set không được vượt rào chắn đó.

## 11. PEP tại server: không cấp quyền khi bundle/PIP bị lỗi

Điểm thực thi (**PEP**) phải gọi logic đánh giá với dữ kiện được tải từ những nguồn đáng tin cậy và chỉ cho thực hiện thao tác khi nhận được quyết định cuối cùng hợp lệ.

```ts
async function readDocument(request: Request, documentId: string) {
  const session = await requireValidSession(request); // Authentication.
  const tenantId = await resolveVerifiedTenant(session, request);

  let decision: Decision;
  let document: DocumentResource;
  try {
    // Các adapter này phải validate schema, scope và phiên bản dữ liệu.
    const data = await loadAuthorizationData({
      userId: session.userId,
      tenantId,
      documentId,
    });
    document = data.document;
    decision = evaluateDocumentAccess({
      subjectId: session.userId,
      activeTenantId: tenantId,
      membershipActive: data.membership.active,
      bindings: data.bindings,
      action: "document:read",
      document,
      mfaVerified: await getVerifiedMfaState(session),
    }, data.publishedBundleCatalog);
  } catch (error) {
    await recordEvaluationFailureBestEffort({
      event: "authorization.bundle_evaluation_failed",
      resourceId: documentId,
      action: "document:read",
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  await auditAuthorizationDecision({
    subjectId: session.userId,
    tenantId,
    resourceId: documentId,
    action: "document:read",
    effect: decision.effect,
    reasonCode: decision.reasonCode,
  });

  // Không đọc lại bằng ID trần nếu dữ liệu có thể đổi tenant hoặc trạng thái.
  return readAuthorizedDocumentView({ documentId: document.id, tenantId });
}
```

**Đây là pseudocode TypeScript của các thành phần giả định**, không phải API của một thư viện cụ thể. Trong triển khai thật, cần giải quyết trường hợp `document` không tồn tại, kiểm tra schema ở adapter, giữ tương đương policy nếu dữ liệu được đọc lại, bảo vệ projection/field-level, và phân biệt lỗi vận hành với thiếu quyền trong audit. Nếu audit là điều kiện bắt buộc của hành động, việc ghi audit phải có bảo đảm nhất quán phù hợp.

Đặc biệt, **lỗi catalog, bundle reference không tồn tại, policy version không nạp được, PIP timeout hoặc cache hỏng không được chuyển thành `PERMIT`**. Giữ nguyên nguyên tắc **default deny/fail-closed**, đồng thời phân loại lỗi để vận hành và kiểm toán.

## 12. Thay đổi bundle có thể mở quyền hàng loạt

Giả sử `document-review-basic@v2` chứa `document:read` và `document:comment:create`. Đội sản phẩm đề xuất thêm `document:export` vào bản `v3`.

| Điểm cần review | Câu hỏi bắt buộc |
| --- | --- |
| **Tác động** | Những role, tenant, group và subject nào sẽ nhận được `export`? |
| **Nhu cầu** | Reviewer có thực sự cần export, hay chỉ một nhóm riêng? |
| **Rủi ro dữ liệu** | Export có thể sao chép dữ liệu ra ngoài hệ thống không? |
| **Điều kiện context** | Có yêu cầu MFA, classification, giới hạn thời gian? |
| **SoD** | Bundle mới có kết hợp với quyền khác gây xung đột nhiệm vụ? |
| **Kiểm thử** | Có tình huống chuyển từ `DENY → PERMIT` ngoài ý định không? |
| **Phê duyệt** | Owner nghiệp vụ và người phê duyệt bảo mật có xem diff chính xác không? |
| **Phát hành** | Các PDP sẽ nạp và kích hoạt version nào, rollback thế nào? |

**Thiết kế tốt hơn trong nhiều trường hợp:** giữ `document-review-basic` hẹp và tạo bundle `document-export-approved` riêng để chỉ gán cho nhóm cần xuất dữ liệu. Đây là thực hành **least privilege**, giảm việc mở quyền cho toàn bộ reviewer.

### Hai chiến lược versioning phổ biến

1. **Pinned version:** role tham chiếu `bundle@v2`; muốn dùng `v3` phải thay tham chiếu qua review, test và release.
2. **Moving alias:** role tham chiếu `current`, việc đổi alias sang `v3` ảnh hưởng mọi role dùng alias; cần kiểm soát tương đương một thay đổi policy/cấp quyền.

Pinned version thường dễ truy vết hơn với bundle nhạy cảm. Nếu dùng alias, **không coi đổi alias là một chỉnh sửa cấu hình vô hại**. Cần log chính xác những phiên bản đang có hiệu lực tại từng PDP.

### Quy trình quản trị gợi ý

```mermaid
flowchart TD
    A["Đề xuất bundle / permission mới"] --> B["Tạo revision không thay đổi bản đang chạy"]
    B --> C["Validate permission catalog và dependency graph"]
    C --> D["Tính diff quyền hiệu lực trên role, binding, tenant"]
    D --> E["Test authorization: PERMIT, DENY, lỗi PIP/PDP"]
    E --> F{"Owner / security review chấp thuận?"}
    F -->|Không| B
    F -->|Có| G["Đóng gói artifact bất biến"]
    G --> H["Phát hành/cập nhật role reference có kiểm soát"]
    H --> I["Xác minh PDP dùng đúng version"]
    I --> J["Audit, monitoring và kế hoạch rollback"]
```

PAP (Policy Administration Point) hoặc quy trình tương đương phụ trách soạn, duyệt và phát hành; PDP (Policy Decision Point) đánh giá quyền theo policy đang có hiệu lực; PIP cung cấp membership, resource/ACL/context; PEP tại server bắt buộc thực thi kết quả.

## 13. Thu hồi bundle, effective permissions và cache

Một user có thể nhận `document:read` từ nhiều đường:

```text
u17
  -> reviewer@T1 -> document-review-basic@v2 -> document:read
  -> viewer@T1   -> document-read-basic@v1  -> document:read
  -> ACL riêng trên D42                      -> quyền đọc D42 (nếu policy hỗ trợ)
```

Khi thu hồi `reviewer@T1`, user có thể **vẫn còn quyền đọc** do `viewer@T1` hoặc ACL. Do đó, cần phân biệt:

- **Revoke binding:** bỏ một nguồn permission/grant.
- **Revoke bundle từ role:** thay role definition, có thể tác động tới nhiều subject.
- **Retire bundle version:** ngăn tham chiếu hoặc phát hành mới theo chính sách quản trị, không nhất thiết tự xóa mọi phiên bản đã cache.
- **Effective permission check:** xác định user còn permission qua nguồn nào khác.
- **Actual authorization check:** kiểm tra trên object/context thực tế xem PEP còn trả `PERMIT` không.

Phải thu hồi ở **nguồn có thẩm quyền**, kể cả group/IdP nếu binding đến từ đồng bộ. Chỉ xóa một bản sao trong service có thể khiến vòng đồng bộ tiếp theo gán lại quyền.

### Cache và độ tươi

| Loại cache | Gợi ý khóa | Rủi ro |
| --- | --- | --- |
| Bundle expansion | Bundle ID + immutable version/digest | Nội dung sửa tại chỗ gây lệch phiên bản |
| Role → bundle mapping | Role ID + version + tenant/scope khi có tùy biến | Thay role nhưng giữ mapping cũ |
| Subject binding | Subject ID + tenant + source/version | Role đã thu hồi vẫn được nhận |
| Decision cache | Subject + action + resource + tenant + context/policy version | `PERMIT` stale, dùng nhầm MFA hoặc scope |

Với action nhạy cảm (`export`, `share`, `manage-policy`), thời hạn của cache và yêu cầu thu hồi có thể chặt hơn quyền đọc thông thường. Không dùng một `PERMIT` đã cache trong tenant `T1` để cấp quyền ở `T2`, hoặc dùng MFA đã xác minh ở phiên trước cho phiên mới.

## 14. SoD, quyền nhạy cảm và giới hạn việc ghép bundle

**Separation of Duties (SoD)** yêu cầu tránh tổ hợp permission cho phép một người tự thực hiện những bước lẽ ra phải được kiểm tra độc lập.

| Tổ hợp quyền | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| `invoice:create` + `invoice:approve` | Tạo rồi tự duyệt hóa đơn | Tách role/bundle hoặc cấm tự duyệt object do mình tạo |
| `user:grant-role` + `policy:publish` | Tự nâng quyền và thay policy | Reviewer độc lập, giới hạn scope |
| `document:read-restricted` + `document:export` | Tăng khả năng trích xuất dữ liệu mật | Không tự cho export restricted; MFA và action riêng |
| `audit:delete` + quyền quản trị rộng | Che giấu dấu vết | Hạn chế xóa audit, phân tách đặc quyền |

Việc tạo bundle mới có thể phát sinh SoD conflict **dù từng bundle riêng lẻ hợp lệ**. Cần phân tích tập quyền hiệu lực của các bundle được gán cho cùng subject, kể cả group và inheritance. Nếu cần ngoại lệ, nên có thời hạn, người phê duyệt, giới hạn object và log.

Khi policy yêu cầu **dynamic SoD**, ví dụ không cho tác giả tự phê duyệt tài liệu của mình, chỉ tách bundle chưa đủ: PDP còn cần `resource.createdBy` hoặc quan hệ phù hợp để kiểm tra từng request.

## 15. Kiểm toán và khả năng giải thích quyết định

Một decision `DENY` hoặc `PERMIT` hữu ích hơn khi có thể truy nguyên:

1. Subject lấy quyền từ binding/role nào, ở tenant nào?
2. Permission đến từ bundle ID và version nào, trực tiếp hay được include?
3. Policy ID/version nào đánh giá resource/context?
4. Vì sao action được phép hoặc bị chặn?
5. Có lỗi tải bundle/PIP hoặc cache cũ không?

Ví dụ audit nội bộ:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "tenantId": "T1",
  "action": "document:comment:create",
  "resourceId": "D42",
  "effect": "PERMIT",
  "roleId": "reviewer",
  "bundleId": "document-review-basic",
  "bundleVersion": 2,
  "policyId": "document-access",
  "policyVersion": "v5",
  "reasonCode": "review-comment-allowed"
}
```

Trong hệ thống có nhiều nguồn grant, một log có thể cần thêm danh sách nguồn permission hoặc mã tham chiếu audit, nhưng không phải mọi dữ kiện nhạy cảm đều nên được sao chép vào log. **Không ghi token, bí mật MFA, nội dung tài liệu hoặc toàn bộ ACL** nếu không cần thiết. Bảo vệ quyền xem audit theo tenant và vai trò vận hành.

Phân biệt sự kiện **bundle changed**, **role rebinding**, **grant revoked**, **policy published** và **runtime decision**. Một bản ghi “đã thu hồi binding” không chứng minh action đã bị chặn nếu vẫn có permission từ đường khác.

## 16. Bộ kiểm thử Permission bundle

Kiểm thử cả cấu trúc bundle và hành vi PEP thực tế:

| Ca kiểm thử | Tình huống | Kỳ vọng |
| --- | --- | --- |
| B1 | Bundle `document-review-basic@v2` include `document-read-basic@v1` | Effective permissions chứa read + comment |
| B2 | Bundle include cùng permission qua nhiều nhánh | Deduplicate permission, vẫn truy nguồn được |
| B3 | Bundle A include B, B include A | Validation/resolver phát hiện cycle, không nạp sai |
| B4 | Bundle tham chiếu version không tồn tại | Lỗi rõ ràng, không tự cấp quyền |
| B5 | Bundle draft chưa publish được tham chiếu | Không dùng để đánh giá quyền |
| B6 | Bundle chứa permission không có trong catalog | Validation chặn |
| B7 | Reviewer T1 gọi `document:update-content` | `DENY`: không có permission |
| B8 | Editor T1 sửa tài liệu draft do mình sở hữu | `PERMIT` nếu policy khác đều thỏa |
| B9 | Editor T1 sửa draft của người khác | `DENY` dù có bundle editor |
| B10 | User có role ở T1, tài liệu thuộc T2 | `DENY`, không rò rỉ resource T2 |
| B11 | Viewer đọc restricted nhưng thiếu ACL/MFA | `DENY` dù bundle chứa `read` |
| B12 | Exporter xuất internal published với MFA | `PERMIT` khi đúng scope/condition |
| B13 | Exporter xuất restricted | `DENY`, không có side effect |
| B14 | Action mới `document:delete` chưa được policy xử lý | Default deny |
| B15 | PIP không tải được membership | Không thực thi; lỗi đánh giá/`INDETERMINATE` |
| B16 | Thêm `document:export` vào bundle v3 | Diff quyền `DENY → PERMIT` được đánh giá/phê duyệt |
| B17 | Xóa reviewer binding nhưng còn viewer binding | Read còn hiệu lực; comment bị thu hồi nếu không có grant khác |
| B18 | Cache permission của T1 bị đưa vào request T2 | Không cấp quyền chéo tenant |
| B19 | Grant thu hồi nhưng token/cache cũ còn permission | Hết hiệu lực trong giới hạn nhất quán được phê duyệt |
| B20 | API cập nhật chỉ được sửa content nhưng payload có `ownerId` | Field-level check chặn mass assignment |
| B21 | Batch/export hoặc background job dùng bundle | Từng resource và quyền ở thời điểm cần thiết được kiểm tra |
| B22 | Bundle version thay đổi khi PDP đang xử lý | Mỗi decision dùng snapshot/version nhất quán |

### Những bất biến quan trọng

```text
Permission không có trong effective set của subject/scope
  => Không có PERMIT từ permission đó.

Permission có trong bundle
  KHÔNG đồng nghĩa có PERMIT trên mọi resource/context.

Nếu resource thuộc tenant T2 và subject chỉ có quyền ở T1
  => Không thực thi action trên resource T2.

Nếu lỗi tải bundle hoặc membership bắt buộc
  => Không tạo PERMIT bằng fallback.

Sau khi thay bundle/role hoặc thu hồi grant
  => Kiểm tra lại effective permissions và kết quả PEP.
```

Với endpoint ghi, test cần đọc lại DB để xác nhận request bị từ chối **không tạo side effect**. Với danh sách, search, signed download URL hoặc export, cần kiểm tra không trả dữ liệu/metadata ngoài quyền, không chỉ HTTP status.

## 17. Bài tập: Thiết kế bundle cho quản lý hóa đơn đa tenant

Một SaaS có hai tenant `A` và `B`, các action:

```text
invoice:read
invoice:create
invoice:update-own-draft
invoice:approve
invoice:export
invoice:manage-sharing
```

Người dùng có thể là `employee`, `finance_approver`, `finance_auditor`, `tenant_admin`. Hóa đơn có `tenantId`, `createdBy`, `status`, `amountMinorUnits`, `version`. Quy tắc nghiệp vụ: approver chỉ duyệt hóa đơn `pending` cùng tenant, không do mình tạo, trong hạn mức và khi đã MFA; auditor chỉ xem và xuất dữ liệu tổng hợp được phép; quản trị viên tenant không tự vượt ranh giới tenant.

**Nhiệm vụ:**

1. Đề xuất 4–6 bundle nhỏ, đặt ID và version, nêu rõ permission được chứa và không được chứa.
2. Thiết kế role → bundle mapping; một subject có thể giữ nhiều role trong tenant nhưng phải kiểm soát SoD.
3. Giải thích vì sao một `invoice:approve` permission chưa đủ: phải kiểm tra owner, trạng thái, hạn mức, tenant và MFA.
4. Mô tả cách xử lý quyền `finance_approver@A` khi user chuyển sang công việc chỉ cần đọc tại tenant `B`.
5. Giả sử thêm `invoice:export` vào bundle phổ biến: lập bảng diff tác động tới role/binding và đề xuất cách hạn chế mở quyền.
6. Đề xuất quy trình version, review, phê duyệt, rollout, cache invalidation và rollback.
7. Viết ít nhất mười test, có đủ bundle include cycle, permission unknown, grant sai tenant, resource khác tenant, thiếu MFA, permission bị thu hồi và PDP/PIP timeout.

**Gợi ý đối chiếu:** đừng tạo bundle `finance-everything` nếu công việc chỉ cần duyệt hóa đơn. `invoice:approve` cần điều kiện `invoice.createdBy != subject.id` và kiểm tra dữ liệu ở thời điểm ghi; `invoice:export` nên là quyền riêng có điều kiện. Role ở tenant A không tự cấp quyền tại B. Thu hồi một bundle không nhất thiết làm mất permission nếu subject còn nguồn grant khác.

## 18. Checklist thiết kế và vận hành Permission bundle

- [ ] Có catalog permission có action và resource rõ ràng, không nhập nhằng với HTTP method.
- [ ] Bundle có mục đích, owner, version, scope được hỗ trợ và danh sách permission đầy đủ.
- [ ] Không gộp quyền nhạy cảm `export`, `share`, `delete`, `grant-role` một cách mặc định vào bundle phổ biến.
- [ ] Cấu trúc include không có chu trình, permission unknown hoặc version không tồn tại.
- [ ] Role/binding mang tenant hoặc phạm vi chính xác; không hiểu scope tenant thành quyền global.
- [ ] Có thể giải thích permission hiệu lực đến từ binding, role, bundle và version nào.
- [ ] Điều kiện ABAC, ACL/ownership, status, MFA và field-level được kiểm tra **tại server**.
- [ ] Quyết định cuối khác `PERMIT` hoặc lỗi PIP/PDP/catalog không dẫn đến thực thi.
- [ ] Thay đổi bundle được tính diff trên **mọi role và binding bị ảnh hưởng**, có approval theo rủi ro.
- [ ] Phiên bản đã phê duyệt bất biến; PDP có cơ chế biết bản nào đang có hiệu lực.
- [ ] Cache có khóa tenant, resource, context và version phù hợp; có chiến lược thu hồi quyền.
- [ ] Việc gỡ một grant được xác minh trên **tập quyền hiệu lực**, không chỉ tại một bản ghi.
- [ ] Phát hiện tổ hợp bundle gây SoD conflict và quyền vượt nhu cầu.
- [ ] Kiểm thử cả API object, list, export, field update, background job và lỗi nguồn dữ liệu.
- [ ] Audit phân biệt thay bundle, gán/thu hồi grant và kết quả authorization request.

## 19. Ghi nhớ

**Permission bundle là một đơn vị đóng gói các permission**, giúp RBAC dễ tái sử dụng, quản lý và review. Nhưng bundle **không tự là quyết định cấp quyền**: role và binding cho biết subject có khả năng sử dụng những permission nào trong một phạm vi; PDP phải tiếp tục xét **action, resource cụ thể, tenant và context**; PEP chỉ thực thi khi có `PERMIT` cuối cùng hợp lệ. Thiết kế bundle tốt ưu tiên **least privilege**, quyền nhạy cảm tách riêng, dependency/version rõ ràng, phân tích tác động khi thay đổi, thu hồi có kiểm chứng và kiểm thử đủ cả trường hợp bị từ chối lẫn lỗi hệ thống.
