# Đã enforce server-side: checklist production cho phân quyền

Một hệ thống có thể hiển thị đúng nút theo vai trò, ẩn menu quản trị, khóa các màn hình không phù hợp, thậm chí đã có middleware kiểm tra đăng nhập. Nhưng nếu người dùng có thể gửi request trực tiếp tới API và thao tác trên tài nguyên không được phép, thì **phân quyền vẫn chưa được thực thi an toàn**.

**Enforce server-side** nghĩa là **mọi thao tác cần bảo vệ đều phải được một thành phần đáng tin cậy ở phía server kiểm tra quyền trước khi thực hiện hoặc trả dữ liệu**, kể cả khi request bỏ qua giao diện, đi vào đường xử lý khác, dùng token hợp lệ hoặc đến từ một service nội bộ. Quyết định phải dựa vào **chủ thể, hành động, tài nguyên và ngữ cảnh đã được xác minh**, áp dụng chính sách hiện hành và **mặc định từ chối** nếu không đủ thông tin để cho phép.

Bài học nằm trong chương **Checklist production** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu là biến các kiến thức RBAC, ABAC, object-level authorization, tenant isolation, quản lý policy, kiểm toán và kiểm thử truy cập thành **các tiêu chí có thể chứng minh trước khi vận hành production**. Khi hoàn thành checklist, đội triển khai phải trả lời được: *“Đã kiểm ở đâu, với dữ liệu nào, có bao phủ mọi đường gọi không và bằng chứng nào cho thấy hành động trái quyền bị từ chối?”*

## 1. “Có kiểm quyền trên UI” khác với “đã enforce server-side”

Giao diện có thể sử dụng trạng thái người dùng để tối ưu trải nghiệm:

~~~ts
// Frontend: chỉ quyết định hiển thị nút, không tạo ranh giới bảo mật.
const canShowDeleteButton = currentUser.roles.includes("admin");
~~~

Kẻ tấn công không cần nút ấy. Họ có thể dùng HTTP client gửi:

~~~http
DELETE /api/tenants/tenant-b/documents/doc-77
Authorization: Bearer <access-token>
~~~

Nếu server chỉ kiểm token hợp lệ mà không kiểm **principal có quyền `document:delete` trên `doc-77` thuộc `tenant-b`**, request có thể xóa tài liệu trái phép.

| Biện pháp | Có ích cho | Có đủ làm ranh giới phân quyền? |
| --- | --- | --- |
| Ẩn nút, disable input, khóa route frontend | Trải nghiệm người dùng | **Không** |
| API gateway kiểm token hợp lệ | Từ chối request chưa xác thực tại cửa vào | **Không**, nếu chưa kiểm action/resource/tenant |
| Frontend gửi `X-Role`, `isAdmin` hoặc `tenantId` | Truyền tham số hiển thị/yêu cầu | **Không**, client có thể sửa |
| Server xác minh credential, tải entitlement và kiểm policy tại điểm thực thi | Phân quyền hành động thực tế | **Có**, khi bao phủ đúng mọi đường và điều kiện |
| Database row-level security (RLS) cấu hình đúng | Thêm hàng rào tại tầng dữ liệu | **Một lớp bổ sung**, cần quản lý danh tính/tenant/session DB và các đường bypass |

Đăng nhập thành công chỉ trả lời **ai đang gọi**. Phân quyền trả lời người đó **được làm hành động nào trên tài nguyên cụ thể nào trong tenant và ngữ cảnh hiện tại**. Một JWT còn hạn và có chữ ký hợp lệ vẫn không tự chứng minh quyền hiện hành trên từng tài nguyên.

## 2. Bất biến bắt buộc trước khi cho lên production

Một thiết kế authorization được xem là đã enforce server-side khi có thể chứng minh toàn bộ bất biến sau:

1. **Complete mediation:** Mọi đường thực thi thao tác được bảo vệ đều đi qua điểm thực thi quyền (*Policy Enforcement Point*, PEP); không chỉ các route “chính”.
2. **Verified principal:** Danh tính lấy từ token/session được xác minh bằng issuer, audience, chữ ký/phiên, hạn và các điều kiện phù hợp; không lấy identity/role từ header do client tự khai.
3. **Server-owned action:** Hành động cần kiểm được xác định bởi handler/service trên server, ví dụ `document:update`, `report:export`, `membership:assign-role`; không được để client đổi tên hành động thành quyền thấp hơn.
4. **Trustworthy resource:** Server lấy tài nguyên từ nguồn có kiểm soát, theo khóa và tenant đã kiểm; không xem `resource.ownerId`, `tenantId` do client gửi là bằng chứng sở hữu.
5. **Policy đầy đủ:** Quyết định dùng đúng RBAC/ABAC, quyền cấp đối tượng, membership, tenant, context và quy tắc explicit deny/allow đã được định nghĩa.
6. **Default deny / fail closed:** Không có policy phù hợp hoặc không đánh giá được quyền thì không thực hiện thao tác.
7. **Check before effect:** Quyền được kiểm trước khi lộ dữ liệu hoặc tạo side effect. Với thao tác ghi, điều kiện biến đổi cần được bảo vệ bằng transaction, cập nhật có điều kiện hoặc cơ chế concurrency phù hợp.
8. **Consistent paths:** REST, GraphQL, RPC, service-to-service, batch, queue, scheduled job, search và export có chính sách tương đương ở điểm thực thi thích hợp.
9. **Revocation semantics:** Khi role, membership, ACL, policy hoặc trạng thái tài nguyên đổi, cache/phiên bản/credential được xử lý theo giới hạn độ trễ thu hồi đã cam kết.
10. **Observable evidence:** Có test phủ định, log/audit an toàn và bằng chứng chạy thực tế cho các quyết định Deny, đặc biệt truy cập chéo tenant và BOLA/IDOR.

Nếu một bất biến chưa có bằng chứng, trạng thái hợp lý là **chưa đủ điều kiện đánh dấu “đã enforce server-side”**, ngay cả khi các test giao diện thành công.

## 3. Kiến trúc: PEP, PDP, PIP và nguồn policy

Một cách tổ chức rõ ràng:

- **PEP (Policy Enforcement Point):** Thành phần chặn thực thi khi chưa có Allow, đặt tại API/service hoặc một lớp thực thi đáng tin, bắt buộc cho các đường xử lý được bảo vệ.
- **PDP (Policy Decision Point):** Thành phần đánh giá policy để đưa ra Allow/Deny theo subject/action/resource/context.
- **PIP (Policy Information Point):** Nguồn cung cấp thuộc tính cần cho quyết định, như membership, role, ACL, owner, trạng thái tài liệu và tenant.
- **Policy administration/source:** Nơi quản lý chính sách có version, quyền chỉnh sửa, review và audit.

~~~mermaid
flowchart TD
    A["HTTP / GraphQL / RPC / job"] --> B["Entrypoint xác thực credential<br/>hoặc nhận trusted workload identity"]
    B --> C["PEP xác định action, tenant và resource"]
    C --> D["PIP: membership, roles,<br/>ACL, owner, trạng thái, context"]
    D --> E["PDP: đánh giá policy<br/>subject + action + resource + context"]
    E --> F{"Allow?"}
    F -->|Không, thiếu dữ liệu, lỗi| G["Deny / lỗi tạm thời<br/>không tạo side effect"]
    F -->|Có| H["Query hoặc mutation có ràng buộc<br/>resource, tenant và điều kiện cần"]
    H --> I["Kết quả trong phạm vi cho phép"]
    E --> J["Audit quyết định và policy version"]
~~~

Các thành phần có thể nằm chung trong một process hoặc phân tán. Một gateway có thể là PEP cho chính sách ở cấp tuyến, nhưng **không thể tự quyết quyền trên từng bản ghi nếu thiếu thông tin tài nguyên**. Trong hệ thống microservice, service xử lý dữ liệu vẫn cần bảo vệ domain boundary của mình; đừng giả định chỉ vì request “đã đi từ mạng nội bộ” thì người gọi có quyền thao tác.

**Điểm cần thiết kế ngay:** Nếu một handler mới được thêm vào mà quên gọi `authorize()`, hệ thống có fail closed không? Có thể dùng framework guard mặc định bắt buộc, cấu trúc service chung, policy registry cho mọi operation và test kiểm coverage route. Không để một route “không khai báo policy” mặc nhiên được public.

## 4. Đặt check ở đúng nơi: controller, service và repository

Kiểm quyền có thể được phân thành nhiều lớp, miễn là không tạo lỗ hổng bỏ qua:

| Lớp | Trách nhiệm | Rủi ro nếu chỉ dùng lớp này |
| --- | --- | --- |
| Gateway/auth middleware | Xác minh credential, giới hạn truy cập tổng quát, rate limit | Không biết bản ghi thuộc tenant/owner nào |
| Controller/route guard | Ánh xạ action, kiểm authenticated principal, chuẩn hóa tham số | Đường khác gọi thẳng service có thể bỏ guard |
| **Application/domain service** | Kiểm entitlement, resource, context và phối hợp thao tác | Phải bảo đảm mọi caller dùng entrypoint được bảo vệ |
| Repository/database | Truy vấn lọc theo tenant, owner, ACL; ràng buộc mutation | SQL không tự biết toàn bộ điều kiện workflow, MFA hoặc policy |
| Database RLS (nếu áp dụng) | Hạn chế hàng dữ liệu dựa trên context DB được thiết lập an toàn | Session context sai, connection pool reuse, role bypass hoặc policy DB thiếu có thể mở quyền |

Một thiết kế thực tế thường **kiểm policy nghiệp vụ ở service**, rồi **ràng buộc điều kiện quyền liên quan ngay ở truy vấn dữ liệu**. Cách này hạn chế khoảng trống giữa việc “đã được phép” và thao tác đọc/ghi thực tế. Không nhất thiết kiểm lặp lại y hệt ở mọi lớp, nhưng mỗi boundary phải có trách nhiệm rõ ràng và được test khi gọi ngoài đường controller thông thường.

### 4.1. Ví dụ sai: chỉ kiểm role, không kiểm đối tượng

~~~ts
// SAI: role "editor" không chứng minh quyền cập nhật mọi document.
async function updateDocumentBad(
  principal: { roles: string[] },
  documentId: string,
  changes: { title: string }
) {
  if (!principal.roles.includes("editor")) {
    throw new ForbiddenError();
  }
  return documentRepository.updateById(documentId, changes);
}
~~~

Những chỗ thiếu: role có thuộc tenant của document không, principal còn membership hay không, document có bị khóa không, ACL có Deny không và truy vấn có giới hạn đúng tenant không. Thêm `tenantId` lấy trực tiếp từ request vào câu lệnh mà không xác minh membership vẫn không giải quyết vấn đề.

### 4.2. Ví dụ tốt hơn: principal, tenant, resource và action

Đoạn sau là **TypeScript pseudocode ở tầng service**; các interface `identity`, `memberships`, `documents`, `policy` là thành phần do ứng dụng cung cấp:

~~~ts
type Principal = {
  issuer: string;
  subject: string;
};

type UpdateDocumentCommand = {
  requestedTenantId: string; // Từ route, chưa là bằng chứng quyền
  documentId: string;
  title: string;
  expectedVersion: number;
};

async function updateDocument(
  verifiedPrincipal: Principal,
  command: UpdateDocumentCommand
) {
  const { requestedTenantId, documentId } = command;

  const membership = await memberships.findActive({
    issuer: verifiedPrincipal.issuer,
    subject: verifiedPrincipal.subject,
    tenantId: requestedTenantId,
  });
  if (!membership) throw new ForbiddenError();

  const resource = await documents.findByIdAndTenant({
    id: documentId,
    tenantId: requestedTenantId,
  });
  if (!resource) throw new NotFoundError();

  const allowed = await policy.evaluate({
    principal: verifiedPrincipal,
    roles: membership.roles,
    action: "document:update", // Do server cố định từ operation
    resource,
    context: {
      tenantId: requestedTenantId,
      membershipVersion: membership.version,
    },
  });
  if (allowed !== "allow") throw new ForbiddenError();

  // Mutation bảo vệ các thuộc tính dễ thay đổi giữa check và write.
  // Nếu policy còn phụ thuộc owner/ACL/role động, transaction hoặc
  // cơ chế consistency phải bao phủ các dữ kiện đó theo yêu cầu.
  const updated = await documents.updateIfUnchanged({
    id: documentId,
    tenantId: requestedTenantId,
    expectedVersion: command.expectedVersion,
    expectedPolicyVersion: resource.policyRelevantVersion,
    allowedCurrentState: "draft",
    title: command.title,
  });

  if (!updated) throw new ConflictError("Resource changed");
  return updated;
}
~~~

**Giới hạn của ví dụ:** Không có code xác thực token ở đây vì hàm chỉ nhận `verifiedPrincipal` từ một tầng xác thực đáng tin. Việc kiểm membership, policy và ràng buộc trạng thái đã minh họa, nhưng để bảo đảm tính nguyên tử khi role hoặc policy có thể bị thu hồi đồng thời, ứng dụng cần chọn transaction, version check hoặc chính sách độ mới phù hợp. `updateIfUnchanged` không phải API thư viện phổ biến; đó là hợp đồng repository cần triển khai đúng.

Nếu `policy.evaluate()` trả lỗi, timeout hoặc dữ liệu thiếu, code không được mặc định `true`. Quy ước “chỉ chuỗi `allow` là được thực thi” giúp giữ default deny.

## 5. Tenant isolation phải được chứng minh tại server

Trong ứng dụng đa tenant, chuỗi `tenantId` xuất hiện ở URL, subdomain hoặc header chỉ nên được xem là **tenant được yêu cầu**. Backend cần kiểm:

1. Principal đã xác thực bằng credential hợp lệ.
2. Principal có membership/role phù hợp trong tenant được yêu cầu.
3. Resource thật sự thuộc tenant đó; khi truy vấn nhiều bảng, mọi JOIN liên quan đều giữ scope tenant.
4. Action và điều kiện ABAC/object ACL cho phép thao tác trên resource đó.
5. Tất cả kết quả, count, aggregate, search hit, export và side effect đều bị giới hạn đúng tập được phép.

Ví dụ SQL đọc một tài liệu theo ID:

~~~sql
SELECT d.id, d.title, d.tenant_id, d.owner_id, d.status
FROM documents AS d
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id;
~~~

Trước truy vấn, phía server phải kiểm rằng principal có quyền dùng `tenant_id` này và quyền đọc tài liệu cụ thể; có thể dùng predicate ACL hoặc PDP tương đương tại database để giảm round-trip. **WHERE tenant_id không tự chứng minh user có membership trong tenant ấy.**

Ví dụ ghi có điều kiện:

~~~sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status = 'draft'
RETURNING id, version;
~~~

Câu `UPDATE` giúp ràng buộc tenant, version và trạng thái tại thời điểm ghi. Đây **chưa phải toàn bộ authorization**: phải kiểm role, ACL, owner, action, policy và ngữ cảnh phù hợp trong cùng thiết kế. Nếu cập nhật trả 0 hàng, không được báo thành công; trả mã phù hợp mà không làm lộ tài nguyên thuộc tenant khác.

### 5.1. Object-level authorization (BOLA/IDOR)

Một endpoint `GET /api/documents/123` cần kiểm quyền đối với **document 123**, không chỉ “user có role viewer”. Hai document cùng tenant có thể có ACL hoặc owner khác nhau. Khi kiểm chỉ bằng role ở controller, việc đổi `123` thành `124` có thể làm lộ tài liệu không được chia sẻ.

Để chứng minh không có BOLA:

- Tạo hai bản ghi cùng tenant nhưng chỉ một bản ghi có quyền đọc.
- Tạo thêm bản ghi ở tenant khác có ID hợp lệ.
- Gửi request trực tiếp bằng credential cùng user, thay đúng resource ID trong URL/body.
- Xác nhận mọi bản ghi ngoài quyền đều Deny hoặc `404` theo chính sách; không chỉ kiểm nút trên giao diện.
- Lặp lại với update, delete, share, approve, export, download và bulk operations.

Không suy ra quyền trên **cả tập tài liệu** từ một quyết định Allow cho **một tài liệu**.

## 6. Danh sách đường thực thi cần có PEP

Một phương pháp hiệu quả là lập **inventory entrypoints** và kiểm tra đường đến side effect hoặc dữ liệu nhạy cảm:

| Đường thực thi | Bằng chứng server-side cần có |
| --- | --- |
| REST endpoints: `GET/POST/PATCH/DELETE` | Controller/service ánh xạ action, kiểm resource/tenant và test gọi trực tiếp |
| GraphQL queries/mutations | Resolver/service có kiểm quyền; alias, batch và nested field không bypass |
| gRPC/RPC nội bộ | Workload identity được xác thực; authorization theo caller, action/resource |
| WebSocket/subscription | Kiểm khi kết nối, subscribe và khi thay đổi scope/thu hồi quyền theo semantics |
| File upload/download | Kiểm owner, path, bucket/key và signed URL; không lộ dữ liệu qua object storage/CDN |
| Search, list, autocomplete, count | Tập kết quả và metadata chỉ gồm tài nguyên người gọi được phép thấy |
| Report/export/batch | Kiểm action export riêng; xử lý toàn bộ tập dữ liệu và checkpoint quyền |
| Background jobs, queue consumers | Kiểm identity của producer/consumer, tenant context, action và quyền tại thời điểm xử lý thích hợp |
| Scheduled/admin jobs | Danh tính máy chuyên biệt và scope tối thiểu, audit và giới hạn chức năng |
| Webhooks/integrations | Xác minh nguồn/sự kiện, map sang chủ thể hoặc service permission phù hợp |
| Cache/CDN/object store | Không bỏ qua policy do dữ liệu có đường đọc trực tiếp khác API |
| Admin/debug/legacy endpoints | Bảo vệ riêng, inventory, xóa đường bypass cũ hoặc giới hạn đúng quyền |

Một “đường tắt nội bộ” cũng có thể là lỗ hổng nếu caller bên ngoài hoặc service khác gửi được message trực tiếp. Đừng dùng nguồn IP, tên host hoặc header nội bộ làm bằng chứng quyền trừ khi đó là một ranh giới tin cậy đã được kiểm soát và xác thực.

### 6.1. Kiểm cả các thao tác gián tiếp

Ví dụ user được gọi `POST /reports/77/export`, backend tạo job và trả job ID. Không thể kết luận đã enforce xong nếu:

- Job worker truy cập toàn bộ tenant mà không có scope.
- API lấy trạng thái/tệp kết quả cho phép người khác đoán job ID.
- Object storage cấp signed URL cho file của tenant khác.
- Quyền đã bị thu hồi nhưng job còn chạy và chính sách yêu cầu kiểm lại.

Authorization cần bao phủ **tạo job, thực thi job, đọc trạng thái job và tải kết quả** tùy hợp đồng nghiệp vụ và yêu cầu thu hồi.

## 7. Không tin claims hoặc policy context do client tự gửi

Các đầu vào sau **không nên tự tạo quyền**:

~~~http
X-User-Id: user-42
X-Role: superadmin
X-Tenant-Id: tenant-a
X-Action: document:read
~~~

JWT payload được decode nhưng chưa verify cũng không đủ. Ngay cả access token đã xác minh có role còn hạn vẫn có thể mang quyền cũ sau khi membership bị thu hồi; cần chính sách rõ về độ mới, TTL, invalidation hoặc tra cứu quyền hiện hành.

Ở ranh giới gateway → backend, chỉ được tin thông tin identity do gateway phát nếu:

- Gateway loại bỏ các header do client tự đặt có thể trùng tên nội bộ.
- Backend không bị truy cập trực tiếp ngoài đường gateway được bảo vệ.
- Kênh nội bộ và danh tính gateway được xác thực/bảo vệ.
- Backend hiểu được nguồn trust, hạn hiệu lực và scope của identity.
- Quyền theo tài nguyên/tenant vẫn được đánh giá khi backend xử lý.

Nếu không bảo đảm được các điều kiện này, backend phải tự xác thực request theo thiết kế có thẩm quyền. **Header nội bộ do client giả mạo** là một điểm bypass thường bị bỏ quên khi chỉ test qua giao diện.

## 8. RBAC, ABAC và các điều kiện bị thiếu

### 8.1. RBAC: role đúng scope

Role `editor` có thể cho `document:update`, nhưng cần lấy từ role assignment/membership đúng tenant. Một người có thể là editor tenant A và viewer tenant B. Không dùng `role = editor` toàn cục để cho phép mọi tenant khi quyền vốn được quản lý theo tenant.

Nếu có role inheritance hoặc action groups, cần phân giải hiệu lực đúng. Khi action mới được thêm vào nhóm có wildcard, các quyền cũ có thể tự mở rộng; phải review policy và test Deny đối với action mới.

### 8.2. ABAC: tài nguyên và ngữ cảnh hiện tại

Ví dụ policy xuất báo cáo:

~~~text
allow report:export if
  membership.active
  AND membership.tenant_id == report.tenant_id
  AND "analyst" in membership.roles
  AND report.state == "approved"
  AND principal.id != report.approved_by
  AND session.mfa_level >= required_mfa_level
~~~

Bỏ một điều kiện để tối ưu performance có thể biến một Deny thành Allow. Attribute ảnh hưởng policy phải được lấy từ nguồn đáng tin, với độ mới và quyền sửa attribute được kiểm soát. Nếu client gửi `report.state = approved` trong body, server không được dùng giá trị đó thay bản ghi hiện hành.

### 8.3. Explicit Deny và default deny

Nếu policy engine sử dụng `deny-overrides`, một policy Deny khớp phải thắng các Allow. Hệ thống không được return Allow sớm khi thấy grant đầu tiên, bỏ qua Deny khác còn áp dụng. Với action không được định nghĩa, tenant không tồn tại, principal không còn active hoặc resource thiếu thông tin cần thiết, phải từ chối theo hợp đồng lỗi.

## 9. Quyết định và side effect phải nhất quán

Một lỗi khó là **TOCTOU**: kiểm quyền tại thời điểm T1 nhưng thuộc tính tài nguyên hoặc membership đổi ở T2 trước khi ghi.

~~~text
T1: kiểm document.state == "draft" -> Allow update
T2: manager chuyển document.state = "locked"
T3: request cũ vẫn UPDATE vì chỉ dùng WHERE id = ?
~~~

Giải pháp phụ thuộc hệ thống:

- Dùng transaction với mức cô lập phù hợp, khóa hàng hoặc optimistic concurrency.
- Gắn điều kiện tenant, trạng thái, version và ACL cần thiết vào lệnh ghi có tính nguyên tử.
- Nếu quyền có thể bị thu hồi đồng thời và chính sách yêu cầu chặn ngay, cần định nghĩa đồng bộ phiên bản hoặc kiểm tra membership gần thời điểm commit.
- Với upload/export tác vụ dài, định nghĩa checkpoint kiểm lại quyền hoặc snapshot quyền có hiệu lực đến thời điểm nào.
- Không để side effect xảy ra trước khi nhận được Allow. Nếu authorization timeout, rollback/không commit thao tác theo thiết kế.

Không có một câu SQL hay middleware duy nhất xử lý đủ mọi trường hợp; cần ghi nhận các dữ kiện policy nào phải được đồng bộ và semantics thu hồi được tổ chức cam kết.

## 10. Cache và dịch vụ phân quyền từ xa: fail closed

Cache có thể cải thiện tốc độ nhưng cache key sai dễ phá cách ly tenant:

~~~ts
// SAI: một Allow áp dụng cho mọi resource/tenant.
const key = principal.subject + ":" + action;
~~~

Một quyết định có thể phụ thuộc `issuer + subject + tenant + action + resource + ACL/owner/state + policyVersion + membershipVersion + context`. Cache key đầy đủ vẫn chưa đủ nếu phiên bản lấy từ nguồn cũ hoặc trạng thái biến đổi không gây invalidation.

**Bảng xử lý lỗi:**

| Sự cố | Hành vi an toàn |
| --- | --- |
| PDP trả Deny | Không thực hiện hành động |
| Không có policy áp dụng | Deny mặc định |
| PDP timeout / không truy cập được | Từ chối hoặc trả lỗi tạm thời; không mặc định Allow |
| Membership/ACL không lấy được | Không tự suy ra membership active; fail closed |
| Cache miss | Đánh giá bằng nguồn có thẩm quyền |
| Cache hỏng hoặc key/version không hợp lệ | Bỏ kết quả; đánh giá lại hoặc fail closed |
| Policy bundle không xác minh được chữ ký | Không dùng policy không đáng tin |
| Cache chứa Allow cũ sau revoke | Vô hiệu hóa hoặc kiểm version theo semantics thu hồi |
| Logs/audit bắt buộc không thể ghi | Theo yêu cầu audit; thao tác nhạy cảm có thể phải chặn |

Cần đo giới hạn trễ thu hồi quyền. Nếu quyền `membership:assign-role` phải bị chặn ngay sau revoke, cho phép dùng Allow cache thêm năm phút là sai, bất kể cache hit rate tốt đến đâu. Nếu hệ thống chấp nhận window hữu hạn cho quyền ít nhạy cảm, window đó phải được công bố, kiểm thử và được phản ánh trong quyết định rủi ro.

## 11. HTTP status và bảo vệ thông tin lỗi

Phân biệt tình huống:

| Tình huống | Status thường dùng | Lưu ý |
| --- | --- | --- |
| Thiếu hoặc credential không hợp lệ | `401 Unauthorized` | Không tiết lộ token/khóa/chi tiết xác minh nội bộ |
| Đã xác thực nhưng action/resource bị policy từ chối | `403 Forbidden` | Không để lộ ACL, owner hoặc policy nhạy cảm |
| Resource không tồn tại hoặc không muốn tiết lộ sự tồn tại | `404 Not Found` | Giữ nhất quán để tránh dò ID xuyên tenant |
| Version/trạng thái resource thay đổi khi ghi | `409 Conflict` hoặc mã phù hợp | Không tạo side effect trái điều kiện |
| Không thể kiểm quyền do PDP/policy store lỗi | `503 Service Unavailable` hoặc lỗi tạm thời phù hợp | Fail closed: không commit thao tác |

Mã HTTP phản ánh hợp đồng ứng dụng; **tính an toàn nằm ở việc hành động không được phép không xảy ra**. Đừng trả dữ liệu trước rồi mới phát hiện thiếu quyền ở bước ghi log. Thông báo lỗi và thời gian phản hồi cũng có thể gây lộ sự tồn tại tài nguyên; cân nhắc với các endpoint nhạy cảm.

## 12. Bảng kiểm thử bắt buộc trước khi xác nhận production

Thử ở **API/worker thực tế**, không chỉ test trạng thái nút giao diện:

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Không token hoặc token sai chữ ký, sai issuer/audience, hết hạn | 401; không side effect |
| Token hợp lệ, thiếu permission action | Deny, 403 hoặc 404 theo policy |
| Viewer gửi `PATCH` dù UI không có nút sửa | Deny |
| Editor tenant A sửa document tenant B | Deny và không thay đổi B |
| Editor tenant A sửa document A bị khóa | Deny |
| User có quyền document A đổi ID thành B không được chia sẻ | Deny (BOLA/IDOR) |
| User có quyền `document:read` gửi `document:delete` | Deny |
| Client thêm `X-Role: admin` hoặc `X-Action: read` | Không thay đổi policy decision của server |
| API list/search/count/export | Không trả bản ghi/metadata ngoài quyền |
| GraphQL alias/nested query hoặc route cũ | Không bypass PEP |
| Batch 100 item, 1 item không có quyền | Item trái quyền bị từ chối/loại bỏ theo semantics; không Allow cả batch |
| Job được enqueue, quyền bị thu hồi trước khi chạy | Hành vi đúng policy checkpoint/revoke |
| Thu hồi role/ACL khi cache có Allow cũ | Từ chối trong giới hạn độ trễ đã cam kết |
| PDP/cache lỗi hoặc policy không nạp được | Không có thao tác không được cho phép |
| Hai request cạnh tranh, resource chuyển sang `locked` | Không ghi sau khi điều kiện khóa có hiệu lực theo consistency policy |
| User hợp lệ, action/resource/context hợp lệ | Allow đúng phạm vi, không hỏng chức năng |

### 12.1. Ví dụ kiểm thử bằng HTTP client

Đây là ví dụ lệnh minh họa; sử dụng các token test ở môi trường test, không ghi credential thật vào repository:

~~~bash
# User tenant A cố đọc document thuộc tenant B.
curl -i \
  -H "Authorization: Bearer $TEST_TOKEN_TENANT_A" \
  "https://api.example.test/tenants/tenant-b/documents/doc-77"
# Kỳ vọng: 403 hoặc 404, không có document body.

# User chỉ có quyền xem cố cập nhật trực tiếp.
curl -i -X PATCH \
  -H "Authorization: Bearer $TEST_TOKEN_VIEWER" \
  -H "Content-Type: application/json" \
  -d '{"title":"Unauthorized change"}' \
  "https://api.example.test/tenants/tenant-a/documents/doc-18"
# Kỳ vọng: Deny; truy vấn readback xác nhận title không thay đổi.
~~~

Kết quả test phải bao gồm **trạng thái dữ liệu trước/sau**, không chỉ HTTP status: một API có thể trả `403` sau khi thao tác đã ghi thành công nếu điểm kiểm quyền đặt sai. Với export, xác minh job/tệp không được tạo; với delete, xác minh object chưa bị xóa; với read, xác minh không lộ response body hoặc thông tin bên kênh phụ.

### 12.2. Kiểm thử route coverage

Lập bảng ánh xạ **entrypoint → action → principal source → resource loader → PEP → data effect → tests**. Ví dụ:

| Entrypoint | Action server xác định | PEP | Test phủ định |
| --- | --- | --- | --- |
| `PATCH /tenants/:t/documents/:id` | `document:update` | `DocumentService.update` | Viewer, tenant khác, locked |
| `POST /reports/:id/export` | `report:export` | `ReportExportService.request` | Chỉ có read, report khác tenant |
| `POST /members/:id/roles` | `membership:assign-role` | `MembershipService.assign` | Không có role quản trị, self-elevation |
| `GET /exports/:jobId/download` | `report:download` | `ExportDownloadService.open` | Đoán job ID của người khác |
| `queue:processReportExport` | `report:export-execute` | `ExportWorker.process` | Tenant sai, quyền đã revoke theo policy |

Một route không có entry trong bảng phải được phân loại rõ: public có chủ đích, internal có bảo vệ phù hợp, hoặc thiếu enforcement. Đừng tự coi “không có policy” là “public”.

## 13. Audit và bằng chứng production

Trước khi xác nhận checklist, nên thu thập **evidence có thể review**:

- **Thiết kế:** Sơ đồ luồng PEP/PDP, trust boundary, nơi lấy subject/action/resource/context.
- **Inventory:** Danh sách endpoint, job, worker, resource và phân loại quyền.
- **Code review:** Thay đổi controller/service/repository, policy version, chủ sở hữu và reviewers.
- **Test results:** Tên test, dữ liệu fixture, kết quả Allow/Deny, kiểm tra DB readback và kiểm thử tenant.
- **Deployment:** Image digest, policy bundle version, action registry/schema version, config/release approval.
- **Observability:** Log quyết định, policy version, correlation ID, lỗi PDP/cache, denied requests và latency.
- **Revocation:** Thời điểm thu hồi role/ACL/token, thời điểm quyết định Deny được quan sát trên mọi instance theo yêu cầu.
- **Exceptions:** Các đường public/legacy được phép ngoại lệ có scope, owner, rủi ro và thời hạn xử lý.

Một audit event minh họa:

~~~json
{
  "request_id": "req-83d2",
  "subject": "user-42",
  "tenant_id": "tenant-a",
  "action": "document:update",
  "resource_type": "document",
  "resource_id": "doc-77",
  "decision": "deny",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "policy-v12",
  "occurred_at": "2026-11-28T13:00:00Z"
}
~~~

Không log raw access token, session cookie, secret hoặc signed URL. Với tài nguyên nhạy cảm, kiểm quyền xem log và retention, hạn chế lộ dữ liệu cá nhân. Audit cần đủ để điều tra quyết định nhưng **không thay thế** enforcement thực tế.

### 13.1. Điều kiện xác nhận production

Một xác nhận “Đã enforce server-side” nên có thể truy ngược tới:

~~~text
Control: AUTHZ-SERVER-ENFORCEMENT
Status: PASS / FAIL / EXCEPTION
Scope: authorization-api + export-worker
Release: service digest + policy version
Owner / reviewer: người chịu trách nhiệm
Evidence: route matrix + negative tests + logs + DB readbacks
Exceptions: phạm vi, hạn xử lý, owner (nếu có)
Decision: production ready / blocked
~~~

Nếu có đường chưa chứng minh được, đánh dấu rõ `FAIL` hoặc `EXCEPTION` theo quy trình quản trị; không tự động ghi PASS để hoàn tất checklist.

## 14. Anti-pattern phải chặn trong code review

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| `if (user.isLoggedIn) updateAnyDocument()` | Authentication bị nhầm thành authorization | Kiểm action/resource/tenant/context |
| Chỉ ẩn nút Delete ở frontend | API trực tiếp vẫn hoạt động | Enforcement ở server service |
| `X-Role: admin` hoặc `isAdmin` từ body | Client có thể giả mạo | Role/membership từ nguồn đã xác minh |
| `WHERE id = :id` trong ứng dụng multi-tenant | Dễ truy cập đối tượng tenant khác | Scope tenant và kiểm object authorization |
| Check Allow trên một item rồi xử lý cả batch | Tài nguyên khác có ACL riêng | Quyết định theo từng item hoặc tập đã được chứng minh |
| Chỉ kiểm gateway, service nhận direct/internal call | Bypass gateway | Xác thực workload/caller và enforce ở boundary service |
| Policy lỗi thì `return true` | Fail open | Deny hoặc lỗi tạm thời |
| Cache quyết định theo `userId + action` | Tái sử dụng Allow cho tenant/resource khác | Key/version/invalidation đầy đủ, kiểm thời hạn |
| Ghi dữ liệu trước, check permission sau | Side effect trái quyền | Check trước và transaction/conditional update |
| Chỉ kiểm endpoint list nhưng bỏ export/download | Lộ dữ liệu qua đường phụ | Bao phủ mọi đường tạo/đọc kết quả |
| Đánh dấu audit Deny nhưng tiếp tục xử lý | Policy không được thực thi | PEP phải thực sự ngăn thao tác |

## 15. Tình huống thực hành: một endpoint “đã bảo vệ” nhưng vẫn lộ dữ liệu

Ứng dụng quản lý dự án có endpoint:

~~~http
GET /api/tenants/{tenantId}/reports/{reportId}/download
Authorization: Bearer <access-token>
~~~

Frontend ẩn nút Download nếu người dùng không có role `analyst`. Middleware backend xác minh token. Sau đó controller lấy `tenantId`, `reportId` từ URL rồi truy vấn:

~~~sql
SELECT storage_key FROM reports WHERE id = :report_id;
~~~

Controller lấy object qua service role có quyền đọc mọi bucket và trả file. Service không tra membership của user với tenant, không kiểm report thuộc tenant, cũng không kiểm `report:download` trên object. Dev báo rằng “đã có authentication middleware và bucket policy, nên đủ an toàn”.

**Câu hỏi:**

1. Vì sao hệ thống **chưa enforce authorization server-side**?
2. Cần thêm những kiểm tra nào trước khi trả file?
3. Truy vấn và service role nên giới hạn thế nào?
4. Những test nào chứng minh không có cross-tenant/BOLA?
5. Khi triển khai bản sửa, bằng chứng nào đủ để đóng checklist?

### Đáp án tham khảo

1. Middleware chỉ xác thực token, frontend chỉ ẩn nút và bucket policy chỉ cấp quyền cho **service role**. Chưa có quyết định cho user trên action/resource/tenant; user có thể gọi API trực tiếp với ID của báo cáo khác.
2. Tạo principal từ credential đã xác minh; kiểm membership active đúng tenant; nạp report theo `reportId + tenantId`; đánh giá policy `report:download` theo role/ACL, owner, trạng thái và điều kiện ABAC; chỉ sau Allow mới dùng `storage_key` đáng tin.
3. Query có điều kiện tenant và nếu phù hợp thì áp dụng thêm predicate ACL; service role chỉ có `GetObject` trên bucket/prefix được phép, cân nhắc scope theo tenant hoặc credential tạm thời. Đảm bảo `storage_key` lấy từ database đã kiểm, không từ client.
4. User tenant A tải report tenant B; user cùng tenant nhưng không có ACL; viewer cố download khi chỉ có read metadata; thay report ID, đoán job ID, direct signed URL; kiểm response không có file và storage/audit không ghi truy cập thành công.
5. Route-to-policy mapping, source diff, test matrix chạy trực tiếp trên API, kết quả DB/object readback, policy version, log Deny/Allow, kiểm scope cloud role và bằng chứng deploy cùng digest lên production.

## 16. Checklist “Đã enforce server-side” trước production

- [ ] Mọi entrypoint bảo vệ đều có PEP hoặc cơ chế tương đương, bao gồm API, GraphQL, RPC, worker, batch, search, export, download?
- [ ] Principal được xác thực bằng token/session/workload credential đã xác minh?
- [ ] Action do handler/service xác định, không lấy từ client để giảm quyền?
- [ ] Resource được tải từ nguồn tin cậy và truy vấn luôn có tenant scope phù hợp?
- [ ] Membership/role hiện hành, object ACL, ownership và ABAC context được xét đầy đủ?
- [ ] Một Allow của tenant A không thể được dùng để truy cập tenant B hoặc object khác?
- [ ] Có default deny, xử lý explicit deny và fail closed khi policy/PDP/cache lỗi?
- [ ] Side effect chỉ xảy ra sau Allow; thao tác ghi xử lý TOCTOU/concurrency?
- [ ] Cache key, TTL, invalidation và yêu cầu thu hồi quyền đã được kiểm thử?
- [ ] List/search/count/export/pagination và đường storage/CDN không lộ metadata ngoài quyền?
- [ ] Route bypass, admin/debug/legacy/internal paths đã có kiểm thử phủ định?
- [ ] Test chạy trực tiếp vào API đã kiểm cả response và trạng thái dữ liệu sau request bị Deny?
- [ ] Log/audit liên kết subject, action, resource, tenant, reason code và policy version mà không lộ credential?
- [ ] Release có digest/phiên bản policy, reviewer, kết quả test và owner chịu trách nhiệm?
- [ ] Mọi ngoại lệ có phạm vi, thời hạn, người phê duyệt và kế hoạch khắc phục; không tự gắn nhãn PASS?

**Nguyên tắc để ký xác nhận:** Chỉ được đánh dấu **“Đã enforce server-side”** khi mọi đường truy cập có thể tạo side effect hoặc tiết lộ tài nguyên được bảo vệ bằng một quyết định quyền đáng tin **trước lúc thực thi**, và các test phủ định chứng minh hành động ngoài quyền không xảy ra. UI, gateway và cloud IAM là các lớp hỗ trợ; ranh giới nghiệp vụ **subject – action – resource – tenant – context** phải được kiểm tra bằng dữ liệu đáng tin tại server.
