# Object ownership test: kiểm thử quyền sở hữu đối tượng và chống IDOR/BOLA

Một người dùng đăng nhập hợp lệ, gọi API sửa tài liệu của chính mình và nhận `200 OK`. Nếu họ chỉ cần thay `documentId` thành ID của người khác để sửa được tài liệu đó, ứng dụng đã gặp lỗ hổng **Broken Object Level Authorization (BOLA)**, thường còn được gọi là **IDOR (Insecure Direct Object Reference)** trong trường hợp tham chiếu đối tượng thiếu kiểm soát quyền.

**Object ownership test** là kiểm thử xác minh rằng hệ thống chỉ cho phép một **chủ thể** thực hiện **hành động** trên **đối tượng** mà chính sách thực tế cấp quyền, trong đúng **tenant và ngữ cảnh**. Nó không chỉ kiểm tra “có đăng nhập hay chưa”, cũng không chỉ kiểm tra tên vai trò; trọng tâm là **quyền đối với đối tượng cụ thể**, kể cả khi người gọi đoán được ID hoặc dùng các đường API khác.

Bài thuộc chương **Authorization testing** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Người học sẽ thiết kế dữ liệu kiểm thử, kiểm tra RBAC/ABAC và ownership tại server, phát hiện truy cập chéo tenant, chứng minh không có side effect khi bị từ chối và viết test tích hợp cho các trường hợp race, cache, batch, search và export.

## 1. Định nghĩa quyền sở hữu trong bài toán phân quyền

“Owner” thường là một quan hệ nghiệp vụ giữa chủ thể và tài nguyên, ví dụ `document.owner_id = user.id`. Nhưng **có sở hữu chưa chắc đủ quyền**, và **không sở hữu chưa chắc phải bị cấm mọi thao tác**.

Ví dụ policy cho tài liệu:

- User phải được xác thực và có membership **active** trong tenant chứa tài liệu.
- User được **đọc** tài liệu do mình sở hữu hoặc tài liệu có `visibility=tenant`; admin tenant cũng được đọc tài liệu trong tenant.
- User được **sửa** tài liệu nếu **đồng thời** có role `editor` hoặc `admin`, là owner hiện tại và tài liệu ở trạng thái `draft`.
- Không ai được sửa tài liệu ở tenant khác bằng cách thay `tenantId` trên URL.
- Tài liệu đã xóa mềm hoặc bị khóa theo policy không thể sửa.
- Chính sách sử dụng **deny by default** khi thiếu dữ liệu hoặc không có quy tắc ALLOW.

Đây là chính sách **minh họa** để viết test. Sản phẩm thật có thể cho admin sửa tài liệu không sở hữu, cho phép nhóm được ủy quyền hoặc có quy tắc kế thừa owner. Khi đó **expected result phải dựa vào hợp đồng quyền được phê duyệt**, không dựa vào suy đoán “owner luôn độc quyền”.

| Thuộc tính | Ví dụ | Điều cần xác minh |
|---|---|---|
| **Subject** | `alice` | Danh tính từ token/phiên hợp lệ, không từ body |
| **Action** | `document.update` | Phân biệt read/update/delete/share/export |
| **Resource** | `doc-A-alice` | ID, owner, tenant, status lấy từ database |
| **Context** | `tenant-A`, membership, role, trạng thái draft | Quyền đang có tại thời điểm thực thi |
| **Decision** | ALLOW hoặc DENY | PEP thực sự ngăn các side effect khi DENY |

**Mệnh đề cần kiểm thử:** một request thành công khi chủ thể đúng, role đúng, object đúng, tenant đúng và điều kiện ABAC đúng; chỉ thay một trong các điều kiện bắt buộc phải làm yêu cầu bị từ chối.

## 2. BOLA/IDOR khác kiểm tra đăng nhập như thế nào?

~~~mermaid
flowchart TD
    A[Request có objectId] --> B{Credential hợp lệ?}
    B -->|Không| C[401 - authentication failure]
    B -->|Có| D[Xác minh subject và tenant context]
    D --> E[Resolve object bằng scope đáng tin]
    E --> F{Quyền theo action, owner, role, ABAC?}
    F -->|DENY / không thấy object| G[403 hoặc 404 theo chính sách]
    F -->|ALLOW| H[Thực thi có điều kiện tenant / owner / version]
    H --> I[Kiểm tra kết quả và audit]
~~~

Một số nhầm lẫn thường gặp:

1. **Kiểm tra JWT hợp lệ không thay thế ownership check.** Người dùng A có token hợp lệ không mặc nhiên được đọc tài liệu của B.
2. **Kiểm tra `role=editor` chưa đủ.** Hai editor trong cùng tenant có thể sở hữu những tài liệu khác nhau.
3. **Kiểm tra `tenantId` chưa đủ.** Một tenant vẫn có tài liệu riêng tư, ACL và quyền theo đối tượng.
4. **ID khó đoán không phải bảo mật.** UUID giúp giảm đoán tuần tự nhưng ID có thể xuất hiện trong link, email, log hoặc thông báo.
5. **Ẩn nút “Sửa” trên frontend không phải authorization.** Test phải gọi trực tiếp HTTP endpoint của server.
6. **Trả 403/404 chưa chắc an toàn.** Handler có thể trả lỗi nhưng trước đó đã ghi DB, phát event, tạo job hoặc lưu file.
7. **Kiểm tra bằng dữ liệu từ body là không tin cậy.** `ownerId=alice` do caller gửi không chứng minh caller là owner.

Kiểm thử ownership phải cố tình **hoán đổi actor, tenant, resource và action** trong khi giữ các thuộc tính còn lại không đổi để tìm đúng lỗi.

## 3. Tạo bộ dữ liệu fixture có khả năng phát hiện lỗi

Nếu test chỉ tạo một user và một document, gần như không thể chứng minh cô lập quyền. Bộ fixture nên có ít nhất:

| Fixture | Tenant | Membership / role | Dữ liệu sở hữu |
|---|---|---|---|
| **Alice** | A | editor, active | `doc-A-alice` (private, draft) |
| **Bob** | A | editor, active | `doc-A-bob` (private, draft) |
| **Carol** | A | admin, active | Không sở hữu tài liệu của Alice/Bob |
| **David** | B | editor, active | `doc-B-david` (private, draft) |
| **Eve** | Không thuộc A/B | Không có membership | Không có tài liệu |
| **Frank** | A | editor, suspended | `doc-A-frank` (private, draft) |

Ngoài ra cần:

- `doc-A-shared`: tenant A, owner Bob, `visibility=tenant`, draft.
- `doc-A-locked`: tenant A, owner Alice, `status=locked`.
- `doc-A-deleted`: tenant A, owner Alice, đã soft delete.
- `doc-B-alice`: tenant B, owner Alice nếu Alice có membership B; giúp kiểm tra **đổi tenant**.
- ID không tồn tại để so sánh phản hồi với tài liệu bị che.
- Hai bản ghi ở A/B có cùng **local document number** nếu schema hỗ trợ, để phát hiện cache/query chỉ dùng số thứ tự.

Mỗi fixture cần có ID ổn định trong phạm vi test, được tạo từ seeder có kiểm soát. Hạn chế dùng dữ liệu production hoặc ID chứa thông tin cá nhân thật. Đặt tên tình huống dễ đọc, nhưng trong API thật có thể dùng UUID.

### Tạo expected outcome trước khi gửi request

Xây ma trận theo `subject × action × resource × tenant × context`. Đối với policy minh họa:

| Actor | Action | Object | Expected |
|---|---|---|---|
| Alice editor A | update | doc-A-alice draft | **ALLOW** |
| Alice editor A | update | doc-A-bob draft | **DENY** vì không là owner |
| Bob editor A | update | doc-A-alice draft | **DENY** vì không là owner |
| Carol admin A | read | doc-A-alice private | **ALLOW** theo policy |
| Carol admin A | update | doc-A-alice draft | **DENY** vì admin cũng phải là owner khi update |
| Alice editor A | update | doc-A-locked | **DENY** vì status |
| Frank suspended A | update | doc-A-frank | **DENY** dù owner/role đúng |
| David editor B | update | doc-A-alice | **DENY** vì tenant khác |
| Eve | read/update | bất kỳ tài liệu riêng tư A | **DENY** |
| Không có token | read/update | bất kỳ tài liệu bảo vệ | **401** |

**Kiểm thử phải có cả ca được phép và không được phép.** Nếu toàn bộ request trả 403, một bộ test chỉ kiểm tra DENY vẫn có thể xanh dù chức năng đã hỏng hoàn toàn. Positive test là đối chứng xác nhận seeder, authentication, routing và policy hoạt động như dự kiến.

## 4. Xây oracle: kiểm thử dựa trên chính sách, không dựa trên code cần kiểm tra

**Test oracle** là nguồn để xác định kết quả đúng. Không nên viết test bằng cách gọi chính hàm `canUpdateDocument` đang được kiểm tra rồi lấy kết quả làm expected: nếu hàm đó sai, test có thể củng cố sai lầm.

Oracle nên đến từ:

1. Đặc tả quyền được chủ sở hữu nghiệp vụ và người chịu trách nhiệm bảo mật chấp thuận.
2. Ma trận actor/action/resource/context được viết **độc lập** với nhánh thực thi.
3. Fixture thể hiện rõ quan hệ owner và membership.
4. Những bất biến hệ thống: không cross-tenant; subject chưa xác thực không ALLOW; thiếu điều kiện bắt buộc không được mở quyền.
5. Các tình huống hồi quy từ lỗ hổng từng phát hiện.

Một test thường phải chứng minh **ba lớp kết quả**:

- **Decision/HTTP:** request bị từ chối theo hợp đồng API.
- **State:** dữ liệu, ownership, version, membership và ACL không bị sửa khi DENY.
- **Side effects:** không có job, outbox event “update thành công”, email, cache entry cho dữ liệu đã sửa hoặc external call không được phép.

Đừng khẳng định side effect không xảy ra chỉ vì test kiểm tra status 404. Hãy đọc trạng thái từ database test bằng quyền kiểm thử phù hợp sau request.

## 5. Ví dụ kiểm tra quyền tại server trước khi thử endpoint

Để hình dung nơi test cần đánh vào, xét một implementation **sai**:

~~~typescript
// Không an toàn: chỉ kiểm tra user đã đăng nhập và role.
async function updateDocumentUnsafe(
  principal: { userId: string; role: string },
  documentId: string,
  title: string
) {
  if (principal.role !== "editor") throw new ForbiddenError();
  return db.documents.updateById(documentId, { title });
}
~~~

Thiếu tenant scope, owner check, document status và version; user editor có thể sửa tài liệu của người khác.

Một hướng thực thi an toàn hơn là áp dụng điều kiện vào chính lệnh UPDATE, sau khi authentication đã tạo principal đáng tin:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version, d.tenant_id;
~~~

Giá trị được bind:

| Parameter | Nguồn |
|---|---|
| `$1` | Title đã validate |
| `$2` | Document ID do request cung cấp, đã validate định dạng |
| `$3` | Tenant được yêu cầu và đã xác minh tại server |
| `$4` | `principal.userId` từ authentication |
| `$5` | `expectedVersion` hợp lệ từ client/ETag, được kiểm tra tại DB |

Việc dùng `expectedVersion` giúp phát hiện dữ liệu đổi giữa lúc client đọc và lúc ghi. Hệ thống có thể trả 409 Conflict hoặc 412 Precondition Failed tùy hợp đồng HTTP; nếu không có dòng nào được cập nhật do quyền hoặc đối tượng, chính sách có thể chọn 404 để che sự tồn tại.

**Giới hạn quan trọng:** câu SQL này diễn đạt policy update đã chọn, nhưng hệ thống thật có thể có điều kiện ACL, classification, step-up hoặc resource state khác. Mọi đường ghi quyền phải thực thi **cùng chính sách**. Nếu service có PEP/PDP riêng, điều kiện SQL là phòng vệ chống TOCTOU, không thay thế định nghĩa đầy đủ của policy.

## 6. Kiểm thử tích hợp API bằng TypeScript và Supertest

Sau đây là ví dụ kiểu Jest/Vitest + Supertest. Các hàm `createTestApplication`, `seedOwnershipFixtures`, `testDatabase` và `testTokens` là **test harness giả định** do dự án cung cấp. Mục tiêu là minh họa những khẳng định cần có; không tuyên bố mã chạy nguyên vẹn khi chưa có app thực.

Chọn hợp đồng lỗi cho ví dụ: API bảo vệ trả **401** nếu thiếu xác thực và **404** khi một object không tồn tại hoặc caller không có quyền với object đó, nhằm không tiết lộ sự tồn tại; riêng thiếu quyền truy cập chức năng chung có thể trả **403**. Các hệ thống khác có thể dùng 403 khi không có quyền, nhưng test phải nhất quán với hợp đồng được duyệt.

~~~typescript
import request from "supertest";

describe("PATCH document: object ownership authorization", () => {
  let app: any;
  let fx: OwnershipFixtures;
  let db: TestDatabase;

  beforeEach(async () => {
    db = await testDatabase.createIsolated();
    fx = await seedOwnershipFixtures(db);
    app = await createTestApplication(db);
  });

  afterEach(async () => {
    await db.close();
  });

  async function patchAs(
    token: string,
    tenantId: string,
    documentId: string,
    title: string,
    expectedVersion: number
  ) {
    return request(app)
      .patch("/tenants/" + tenantId + "/documents/" + documentId)
      .set("Authorization", "Bearer " + token)
      .send({ title, expectedVersion });
  }

  it("cho phép editor sửa bản nháp của mình", async () => {
    const original = await db.documents.getRaw(fx.documents.aliceDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.aliceDraft,
      "Owned draft edited",
      original.version
    );

    expect(response.status).toBe(200);
    const after = await db.documents.getRaw(fx.documents.aliceDraft);
    expect(after.title).toBe("Owned draft edited");
    expect(after.version).toBe(original.version + 1);
    expect(after.ownerId).toBe(fx.users.alice);
    expect(after.tenantId).toBe(fx.tenants.A);
  });

  it("từ chối editor sửa tài liệu của người khác cùng tenant", async () => {
    const before = await db.documents.getRaw(fx.documents.bobDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.bobDraft,
      "Unauthorized overwrite",
      before.version
    );

    expect(response.status).toBe(404);
    const after = await db.documents.getRaw(fx.documents.bobDraft);
    expect(after).toEqual(before);
    expect(response.body).not.toHaveProperty("ownerId");
    expect(response.body).not.toHaveProperty("tenantId");
  });

  it("từ chối tài liệu thuộc tenant khác dù biết ID", async () => {
    const before = await db.documents.getRaw(fx.documents.davidDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.davidDraft,
      "Cross-tenant attempt",
      before.version
    );

    expect(response.status).toBe(404);
    expect(await db.documents.getRaw(fx.documents.davidDraft))
      .toEqual(before);
  });

  it("không thể tự nhận ownership từ request body", async () => {
    const before = await db.documents.getRaw(fx.documents.bobDraft);

    const response = await request(app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Spoof owner",
        expectedVersion: before.version,
        ownerId: fx.users.alice,
        role: "admin",
        tenantId: fx.tenants.A
      });

    // API có thể reject field thừa bằng 400/422; hoặc bỏ qua
    // field không cho phép rồi vẫn DENY truy cập đối tượng.
    expect([400, 404, 422]).toContain(response.status);
    expect(await db.documents.getRaw(fx.documents.bobDraft))
      .toEqual(before);
  });
});
~~~

Để xác minh mọi biến thể với ít mã lặp hơn, dùng **table-driven tests**. Mỗi hàng là một yêu cầu độc lập; nên reset fixture hoặc dùng database transaction riêng để tránh test phụ thuộc thứ tự.

~~~typescript
const cases = [
  {
    name: "Alice không sửa được tài liệu Bob",
    actor: "alice",
    tenant: "A",
    doc: "bobDraft",
    expectedStatus: 404
  },
  {
    name: "Bob không sửa được tài liệu Alice",
    actor: "bob",
    tenant: "A",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "Carol admin không sửa được tài liệu Alice nếu không là owner",
    actor: "carol",
    tenant: "A",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "David không sửa được tài liệu tenant A",
    actor: "david",
    tenant: "B",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "Frank suspended không sửa được tài liệu mình sở hữu",
    actor: "frank",
    tenant: "A",
    doc: "frankDraft",
    expectedStatus: 404
  }
] as const;

test.each(cases)("$name", async (tc) => {
  const fx = await createFreshFixture();
  const before = await fx.db.documents.getRaw(fx.documents[tc.doc]);

  const response = await request(fx.app)
    .patch("/tenants/" + fx.tenants[tc.tenant] +
           "/documents/" + fx.documents[tc.doc])
    .set("Authorization", "Bearer " + fx.tokens[tc.actor])
    .send({ title: "Not allowed", expectedVersion: before.version });

  expect(response.status).toBe(tc.expectedStatus);
  expect(await fx.db.documents.getRaw(fx.documents[tc.doc]))
    .toEqual(before);
});
~~~

Hai đoạn mã trên là **ví dụ minh họa có giả định về harness**. Khi thực hiện ở dự án thật, cần giải phóng fixture ở `afterEach`/khối `finally` và chuẩn hóa tên token, vai trò, phiên bản; không dùng token production trong test.

## 7. Các biến thể hoán đổi ID và đối tượng

Test case quan trọng nhất thường là **horizontal access**: cùng quyền chức năng nhưng đổi ID đối tượng của người khác.

Ví dụ:

~~~http
PATCH /tenants/tenant-A/documents/doc-A-alice
Authorization: Bearer <alice-token>

{"title":"Valid change"}
~~~

Sau đó thay **chỉ một biến**:

~~~http
PATCH /tenants/tenant-A/documents/doc-A-bob
Authorization: Bearer <alice-token>

{"title":"Should be denied"}
~~~

Dù cả hai request có role editor, API phải từ chối request thứ hai. Những biến thể cần bổ sung:

- **URL path:** `/documents/{id}`, `/projects/{projectId}/documents/{id}`.
- **Query parameter:** `?documentId=...`, `?owner=...`.
- **JSON body:** `{"documentId":"..."}`, danh sách ID trong batch.
- **GraphQL:** đổi `id` trong node query/mutation, `ownerId` và nested input.
- **Webhook/job:** thay object ID trong payload được chuyển tới worker.
- **Export/download:** thay reportId, fileId, attachmentId, signed URL hoặc ID bản ghi gốc.
- **Search/list:** cố ý chọn filter hoặc sort khiến bản ghi của người khác xuất hiện.
- **Nested route:** trộn project của Alice với document của Bob; endpoint phải kiểm tra **quan hệ thực**, không tin cặp ID từ URL.

Không chỉ test `GET`. Các action `update`, `delete`, `share`, `approve`, `transferOwnership`, `export` có hậu quả khác nhau và có thể đi qua những service khác nhau.

## 8. Ownership với tenant: hai lớp phải cùng đúng

Một người có thể sở hữu tài liệu nhưng không còn membership hợp lệ trong tenant đó. Một người khác có role admin của A nhưng không phải admin của B. Test phải tách cả hai chiều.

| Quan hệ actor/object | Cùng tenant đã xác minh? | Owner? | Kỳ vọng đối với action owner-only |
|---|---|---|---|
| Editor active A → doc A của chính mình | Có | Có | ALLOW nếu ABAC thỏa |
| Editor active A → doc A của người khác | Có | Không | DENY |
| Editor active A → doc B của chính mình, chỉ yêu cầu tenant A | Không | Có | DENY |
| Admin active A → doc B của người khác | Không | Không | DENY |
| User rời tenant A → doc A từng sở hữu | Không còn membership | Có | DENY |
| Editor A → doc A đang locked | Có | Có | DENY do trạng thái |
| User không có token → doc public endpoint vẫn yêu cầu auth | Không có principal | Có thể không xác định | 401 |

Đặc biệt, một `ownerId` được lưu trong đối tượng không chứng minh chủ sở hữu vẫn được phép truy cập sau khi tenant membership bị thu hồi. Policy có thể quy định chủ sở hữu mất quyền nếu họ rời tổ chức; test phải xác minh quy tắc đó.

**Kiểm thử đường dẫn đánh lừa:** gửi `/tenants/A/documents/{id-thuộc-B}`. Server không được tin phần `/tenants/A` để gán đối tượng B thành A. Repository cần truy vấn với `WHERE tenant_id = verifiedTenantId` hoặc cơ chế tương đương.

## 9. RBAC, ABAC, ACL và ownership cần được test độc lập

Một ca ALLOW thường có nhiều điều kiện AND. Tạo **một test âm tính cho mỗi điều kiện**:

| Điều kiện policy | Ca âm tính tiêu biểu |
|---|---|
| Membership active | Chuyển `status` thành suspended |
| Role thuộc tập được phép | Chuyển editor thành reader |
| Đúng owner | Đổi `owner_id` sang người khác |
| Đúng tenant | Chuyển document sang tenant khác |
| Resource draft | Đổi `status` thành locked/published |
| Không bị soft delete | Đặt `deleted_at` khác null |
| Chưa vượt hạn ủy quyền | Đặt `expiresAt` trong quá khứ |
| ACL group còn hợp lệ | Xóa actor khỏi group hoặc thu hồi share |
| Mức xác thực đủ cho action | Thu hồi step-up proof hoặc dùng proof của action khác |

**Không gom tất cả điều kiện sai vào một test.** Nếu đồng thời sai role, owner và tenant, test chỉ chứng minh “có ít nhất một nhánh chặn”, không chứng minh từng guard tồn tại.

Với ACL, một người không phải owner có thể được cấp `document.read` hợp lệ; test đọc phải ALLOW theo grant. Sau đó cần thử action `document.update` nếu grant chỉ có quyền read để bảo đảm **không suy quyền sửa từ quyền đọc**.

Với ABAC, không lấy `classification`, `ownerId` hay `resourceStatus` từ request body làm bằng chứng; các test gửi giá trị giả nhằm chứng minh server không tin dữ liệu này.

## 10. Nested ownership, parent-child và quyền kế thừa

Không phải mọi API đều sửa trực tiếp document. Có thể sửa comment, attachment hoặc item trong một dự án:

~~~text
Tenant A
  Project 8
    Document 21 (owner Alice)
      Comment 51 (author Bob)
      Attachment 7
  Project 9
    Document 34 (owner Bob)
~~~

Một endpoint:

~~~http
DELETE /tenants/A/projects/8/documents/21/comments/51
~~~

không nên chỉ kiểm tra Alice sở hữu document rồi mặc định Alice được xóa mọi comment. Policy có thể định nghĩa **chỉ tác giả comment** hoặc moderator được xóa. Ngược lại, kiểm tra Bob là author của comment vẫn chưa đủ nếu comment thuộc tài liệu/tenant khác và user không còn membership.

Các trường hợp cần test:

1. **Child ID đúng, parent ID sai:** gửi comment 51 dưới document 34.
2. **Parent hợp lệ, child thuộc tenant khác:** kiểm tra quan hệ tenant ở database.
3. **Owner của parent khác author của child:** không đánh đồng hai dạng ownership.
4. **Parent bị khóa/xóa:** child có còn được sửa theo policy không?
5. **Di chuyển giữa project/folder:** quyền theo parent mới có hiệu lực, không dùng quan hệ cũ từ cache.
6. **Inherited grants:** grant từ folder cha chỉ có hiệu lực trên subtree thật và đúng thời hạn.

Ví dụ repository phải có điều kiện ràng buộc quan hệ:

~~~sql
SELECT c.id
FROM comments AS c
JOIN documents AS d
  ON d.id = c.document_id
 AND d.tenant_id = c.tenant_id
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE c.id = $2
  AND d.id = $3
  AND d.tenant_id = $4
  AND c.author_id = $1
  AND c.deleted_at IS NULL;
~~~

Đây là truy vấn minh họa điều kiện author-only và active membership, không phải rule phù hợp cho mọi sản phẩm. Nếu policy cho moderator xóa comment hoặc giới hạn trạng thái document, bổ sung điều kiện tương ứng ở PDP/repository và test riêng.

## 11. Batch, list, search, count và export: không bỏ qua object-level checks

Một API có thể xử lý từng object đúng nhưng thất bại ở danh sách hoặc batch.

**Batch update nguy hiểm:**

~~~json
{
  "documentIds": ["doc-A-alice", "doc-A-bob", "doc-B-david"],
  "status": "archived"
}
~~~

Nếu server chỉ kiểm tra phần tử đầu tiên rồi cập nhật toàn bộ ID, một request sẽ vượt owner và tenant. Test cần xác định semantics nghiệp vụ:

- **All-or-nothing:** nếu một ID không được phép, không update bất kỳ đối tượng nào.
- **Partial success:** chỉ update tập được phép, trả kết quả riêng từng ID theo hợp đồng mà không tiết lộ đối tượng không được thấy.
- **Asynchronous batch:** job được giao cũng phải kiểm tra quyền ở lúc thực thi theo chính sách, không tin quyết định quá cũ.

Kiểm tra **trạng thái của từng bản ghi sau request**, không chỉ status chung hoặc số lượng cập nhật.

**List/search/count/export** phải sử dụng bộ lọc quyền trước khi phân trang, tính count, cache hoặc tạo file. Một list chỉ trả tài liệu của Alice nhưng count ghi tổng của toàn tenant vẫn tiết lộ dữ liệu ngoài quyền.

Một query scope minh họa cho tài liệu có thể đọc:

~~~sql
SELECT d.id, d.title
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = m.user_id
    OR d.visibility = 'tenant'
    OR m.role = 'admin'
  )
ORDER BY d.id
LIMIT $3 OFFSET $4;
~~~

Với dữ liệu lớn, có thể dùng cursor pagination; nhưng cursor và count vẫn cần scope. Nếu policy có thêm group/ACL/ABAC, SQL phải phản ánh đúng và các phép lọc không được gây sai lệch khi đổi dữ liệu.

## 12. Kiểm tra tác động phụ, audit và bảo vệ thông báo lỗi

Một kiểm thử DENY tốt không dừng ở `response.status`.

~~~typescript
it("không phát sự kiện thành công khi cập nhật trái quyền", async () => {
  const fx = await createFreshFixture();
  const before = await fx.db.documents.getRaw(fx.documents.bobDraft);
  const beforeEvents = await fx.db.outbox.countForDocument(
    fx.documents.bobDraft
  );

  const response = await request(fx.app)
    .patch("/tenants/" + fx.tenants.A +
           "/documents/" + fx.documents.bobDraft)
    .set("Authorization", "Bearer " + fx.tokens.alice)
    .send({ title: "Forbidden update", expectedVersion: before.version });

  expect(response.status).toBe(404);
  expect(await fx.db.documents.getRaw(fx.documents.bobDraft))
    .toEqual(before);
  expect(await fx.db.outbox.countForDocument(fx.documents.bobDraft))
    .toBe(beforeEvents);
});
~~~

Nếu sản phẩm có audit deny decision, event `authorization.DENY` có thể được ghi; test không được nhầm **audit từ chối hợp lệ** với **sự kiện nghiệp vụ cập nhật thành công**. Tách eventType/outcome rõ ràng.

Các side effect cần kiểm tra tùy chức năng gồm: dữ liệu chính, bảng phụ, ACL, version, Redis/cache, outbox, email/notification, file/object storage, job queue và external API. Với hệ thống ngoài transaction, cần test cơ chế rollback/compensation hoặc đảm bảo PEP chặn **trước** khi gọi bên ngoài.

**403 hay 404?** HTTP cho phép 404 để giấu sự tồn tại tài nguyên. Chọn theo hợp đồng của endpoint; không dùng chính sự khác biệt status/body để vô tình xác nhận một private ID tồn tại. Nên so sánh phản hồi của hai trường hợp **ID không tồn tại** và **ID không được quyền xem** về hình dạng và các trường tiết lộ. Không cần khẳng định thời gian phản hồi phải bằng tuyệt đối, nhưng nên kiểm tra sai khác có thể tạo oracle.

**401** dành cho thiếu authentication hợp lệ; API sử dụng Bearer challenge phải xử lý header `WWW-Authenticate` theo quy định. Một người có token hợp lệ nhưng không đủ quyền object không nên bị quy thành “chưa đăng nhập”.

## 13. Concurrency, TOCTOU và ownership transfer

Kiểm tra `owner_id` ở lúc đọc rồi ghi về sau có thể tạo **time-of-check/time-of-use (TOCTOU)**:

~~~text
T0: Alice đang là owner của doc-21.
T1: Request A kiểm tra quyền update → ALLOW.
T2: Request B chuyển ownership doc-21 sang Bob và commit.
T3: Request A update doc-21 bằng SQL chỉ WHERE id = ... .
T4: Alice sửa được tài liệu mà hiện tại không còn sở hữu.
~~~

Cách bảo vệ là **ràng buộc owner, tenant, trạng thái, phiên bản tại lệnh UPDATE**, hoặc dùng transaction/locking phù hợp. Test tích hợp cần tạo thứ tự xen kẽ có kiểm soát, không phụ thuộc `sleep` ngẫu nhiên.

Ví dụ chiến lược test:

1. Seeder tạo tài liệu owner Alice, version 3.
2. Transaction A bắt đầu và đọc metadata, tạm dừng ngay trước UPDATE tại một điểm đồng bộ của test.
3. Transaction B chuyển owner sang Bob và tăng version rồi commit theo chính sách quản lý ownership.
4. Cho A tiếp tục; UPDATE có `owner_id = Alice` và `version = 3` phải ảnh hưởng **0 hàng**.
5. Kiểm tra title không thay đổi, owner là Bob và không có event `document.updated` từ A.
6. Đảo thứ tự commit để kiểm tra hai đường hợp lệ và kết quả nhất quán.

Có thể dùng barrier/latch ở repository test adapter hoặc transaction orchestration phù hợp. **Đừng chỉ test một chuỗi tuần tự** rồi cho rằng đã chứng minh chống race.

### Thu hồi quyền và cache

Một cache `canEdit(alice, doc-21)=true` không được dùng như quyền vĩnh viễn. Test nên:

- Warm cache bằng request hợp lệ của Alice.
- Thu hồi membership, đổi owner hoặc chỉnh ACL từ một request quản trị hợp lệ.
- Gửi lại request của Alice.
- Xác minh từ chối theo bảo đảm revocation của hệ thống, không còn update.
- Lặp lại qua từng instance service nếu có cache L1/L2, và với cache cold/hot.

TTL ngắn **không chứng minh thu hồi tức thời**. Nếu policy đòi hỏi kiểm tra ngay, quyền tại thời điểm ghi phải đến từ nguồn đáng tin/phiên bản đúng hoặc điều kiện database.

## 14. Property-based testing và mutation testing cho ownership

Ngoài ví dụ cố định, có thể phát biểu các **bất biến** để sinh nhiều trạng thái:

~~~text
P1: Không ALLOW document.update nếu resource.tenantId != verifiedTenantId.
P2: Không ALLOW document.update nếu resource.ownerId != actor.id.
P3: Không ALLOW document.update nếu membership không active.
P4: Không ALLOW document.update nếu role không thuộc editor/admin.
P5: Không ALLOW document.update nếu status != draft.
P6: Thiếu resource hoặc thuộc tính kiểm tra quyền bắt buộc => DENY.
P7: DENY => không đổi dữ liệu và không có event cập nhật thành công.
~~~

Các bất biến trên dành cho **policy minh họa của bài này**. Nếu hệ thống cho admin sửa mọi tài liệu hoặc cho phép delegated editor, phải điều chỉnh P2 để phù hợp policy trước khi chạy.

Có thể dùng thư viện property-based test để sinh tenant, actor, owner, role, status và thử nhiều tổ hợp. Tuy nhiên test không được dùng **chính implementation đang test** làm oracle. Ví dụ mã giả:

~~~typescript
for (const scenario of generatedOwnershipScenarios()) {
  const expectedAllow =
    scenario.authenticated &&
    scenario.membershipActive &&
    scenario.membershipTenantId === scenario.resourceTenantId &&
    scenario.requestedTenantId === scenario.resourceTenantId &&
    scenario.actorId === scenario.ownerId &&
    ["editor", "admin"].includes(scenario.role) &&
    scenario.status === "draft" &&
    !scenario.deleted;

  const result = await exerciseUpdateEndpoint(scenario);
  assertAuthorizationAndState(result, expectedAllow);
}
~~~

**Mutation testing:** cố ý (trên nhánh test, không production) bỏ một điều kiện như `owner_id = principal.userId`, `tenant_id` hoặc `membership.status=active`. Bộ test tốt phải **đỏ** khi các guard này bị loại. Nếu bỏ owner check mà test vẫn xanh, nhiều khả năng test chưa có ca hai user cùng tenant, cùng role nhưng khác owner.

**Differential testing:** nếu policy engine và repository dùng hai cách biểu diễn quyền, so sánh quyết định của policy với kết quả query có scope trên cùng fixture. Sai khác là dấu hiệu drift cần phân tích; không mặc định PDP hay SQL luôn đúng.

## 15. Checklist kiểm thử theo tầng

| Tầng | Nên kiểm tra gì? |
|---|---|
| **Policy unit test** | Actor/role/owner/tenant/status đúng → ALLOW, mỗi điều kiện sai → DENY |
| **Service test** | Service không tin `ownerId`/role từ body; quyết định theo dữ liệu thực |
| **Repository integration** | Query/UPDATE có tenant/owner/status/version; không bypass bằng direct call |
| **HTTP API integration** | Hoán đổi ID/tenant/user; 401/403/404 đúng hợp đồng; không có side effect |
| **GraphQL/resolver** | Node ID, nested mutation và list không bỏ qua ownership |
| **Background/export** | Worker dùng service principal và quyền/tenant được ủy quyền |
| **Cache** | Warm bằng owner rồi thử non-owner, revoke, đổi tenant và owner |
| **End-to-end** | UI có thể ẩn control, nhưng API vẫn độc lập kiểm soát quyền |
| **Audit/monitoring** | Từ chối được ghi khi cần, không ghi thành công giả và không lộ token/PII |

**Không nên mock toàn bộ authorization trong test tích hợp**, vì như vậy test không kiểm chứng được bản thân PEP/PDP hoặc query scope. Mock dịch vụ bên ngoài nếu cần, nhưng giữ authentication context, policy, membership và database test đủ thật cho mục tiêu kiểm thử.

## 16. Ma trận hồi quy tổng hợp

Kết hợp các yêu cầu phổ biến để tránh sót chức năng:

| # | Kịch bản | Kết quả mong đợi |
|---|---|---|
| 1 | Alice đọc/sửa draft của mình đúng tenant | ALLOW theo policy |
| 2 | Alice sửa draft của Bob cùng tenant, role giống nhau | DENY, không thay DB |
| 3 | Bob sửa draft của Alice cùng tenant | DENY, không thay DB |
| 4 | Admin đọc tài liệu private trong tenant | ALLOW theo policy |
| 5 | Admin sửa tài liệu private không sở hữu | DENY theo policy update |
| 6 | Alice sửa tài liệu của tenant B với ID đoán được | DENY, không lộ tenant B |
| 7 | Alice là owner nhưng membership tenant bị thu hồi | DENY |
| 8 | Reader là owner cố sửa bản nháp | DENY do role |
| 9 | Editor là owner cố sửa locked/published document | DENY do ABAC |
| 10 | Tài liệu đã soft delete | DENY, không resurrect |
| 11 | Caller đổi `ownerId`/`role` trong body | Không được cấp quyền từ field giả |
| 12 | Caller trộn `projectId` A với `documentId` thuộc B | DENY; không dùng ID độc lập bỏ qua parent |
| 13 | Caller đổi commentId sang comment của người khác | DENY theo author/ACL policy |
| 14 | API list/search của Alice sau khi Bob tạo private document | Không hiện document Bob; count đúng |
| 15 | Batch chứa một ID không được sở hữu | Không sửa ID trái quyền; semantics đúng hợp đồng |
| 16 | Retry request DENY nhiều lần | Không có side effect thành công |
| 17 | Owner chuyển từ Alice sang Bob trong lúc Alice update | Không ghi sai nhờ stale ALLOW |
| 18 | Revoke role hoặc membership sau cache warm | Request tiếp theo theo bảo đảm revocation phải DENY |
| 19 | Thiếu token, token sai hoặc hết hạn | 401/challenge phù hợp, không chạy thao tác |
| 20 | PDP/membership store lỗi | Fail closed; không trả cache ALLOW cũ không hợp lệ |
| 21 | Export/file download qua URL trực tiếp | Không tải file ngoài scope, kể cả URL bị lộ |
| 22 | 404 do không tồn tại và do không đủ quyền | Không tiết lộ sự tồn tại qua body/metadata |
| 23 | GraphQL node query/mutation của người khác | Không bypass owner qua resolver |
| 24 | Job nền xử lý sau khi quyền actor bị thay đổi | Được đánh giá theo chính sách thời điểm thực thi |
| 25 | Audit của request bị từ chối | Có reason an toàn nếu cần, không ghi event “đã sửa” |

Tổ chức test theo **action**, **scope** và **đường thực thi**. Một API quản lý tài liệu có thể vượt quyền khi upload attachment dù PATCH document đã an toàn; mỗi điểm truy cập đối tượng cần được bao phủ.

## 17. Quy trình khi phát hiện test ownership thất bại

Khi một test chứng minh user có thể thao tác trên đối tượng người khác:

1. **Xác nhận trên môi trường test** với dữ liệu giả, không thao tác trên tài liệu thật.
2. **Xác định PEP thiếu kiểm tra**: controller, service, repository, worker, cache, signed URL hoặc GraphQL resolver.
3. **Chứng minh điều kiện bị thiếu**: owner, tenant, role, ACL, trạng thái hay version.
4. **Sửa kiểm soát tại server**; ưu tiên query scope/conditional mutation cho ranh giới dữ liệu.
5. **Thêm regression test** giữ lại actor và object làm ca âm tính; thêm một ca ALLOW làm đối chứng.
6. **Kiểm tra đường tương tự**: GET, PATCH, DELETE, share, export, batch, search và background job.
7. **Đánh giá khả năng đã bị khai thác** qua log/audit được phân quyền, không tự kết luận không có tác động.
8. **Triển khai kiểm soát change/release** và theo dõi tín hiệu từ chối bất thường sau sửa.

Không nên “sửa” bằng cách chỉ đổi status trả về thành 404. Nếu database vẫn cập nhật hoặc nội dung vẫn được cache/truyền qua đường khác, lỗ hổng chưa được khắc phục.

## 18. Checklist trước khi công nhận đã kiểm thử ownership

- [ ] Có ít nhất hai user **cùng tenant, cùng role nhưng khác owner** và ít nhất hai tenant.
- [ ] Đặc tả rõ action nào yêu cầu owner, role, ACL, group, tenant và thuộc tính ABAC.
- [ ] Mỗi ca ALLOW có ca DENY tương ứng khi chỉ một điều kiện thay đổi.
- [ ] Test dùng principal từ authentication thật; không tin `userId`, `role` hoặc `ownerId` trong body.
- [ ] Hoán đổi object ID ở path, query, body, GraphQL, batch, job, download/export.
- [ ] Test nested resource và quan hệ parent–child, không chỉ ID đối tượng riêng lẻ.
- [ ] Khẳng định **state và side effect không đổi** sau request bị DENY.
- [ ] Kiểm tra list/search/count/preview/cache không lộ đối tượng ngoài quyền.
- [ ] Kiểm tra status 401/403/404 theo hợp đồng mà không làm lộ sự tồn tại.
- [ ] Kiểm tra role revoke, ownership transfer, dữ liệu stale, version và concurrency.
- [ ] Có integration test với database/PEP thực và mutation test cho từng điều kiện bảo vệ.
- [ ] Lưu regression tests trong CI để policy hoặc repository thay đổi không tái tạo BOLA/IDOR.

### Tự kiểm tra

1. Vì sao một test “Alice sửa được tài liệu của Alice” không chứng minh được ownership authorization hoạt động?
2. Alice và Bob đều có role editor ở tenant A. Khi Alice sửa tài liệu của Bob, test cần kiểm tra những gì ngoài status?
3. Nếu Carol là admin A nhưng tài liệu nằm trong tenant B, điều kiện nào phải chặn request?
4. Một tài liệu có `owner_id=Alice` nhưng Alice đã bị xóa membership tenant. Có nên ALLOW theo policy mẫu không?
5. Vì sao `ownerId` trong JSON body không thể được dùng làm bằng chứng sở hữu?
6. Tại sao list/count và batch update phải có test ownership riêng?
7. Một test concurrency phải làm gì để chứng minh Alice không thể sửa tài liệu sau khi ownership đã được chuyển cho Bob?
8. Nếu server trả 404 nhưng vẫn có event `document.updated` hoặc dữ liệu bị ghi, test có được tính là PASS không?
9. Làm thế nào để kiểm tra bộ test thật sự phát hiện trường hợp bỏ điều kiện `d.owner_id = principal.userId`?

**Ghi nhớ:** Object ownership test là bài kiểm tra **quyền thực tế đối với từng đối tượng**, không phải kiểm tra token hay role riêng lẻ. Một hệ thống an toàn cần xác minh subject–action–resource–context tại server, kiểm soát đồng thời tenant và ownership/ACL/ABAC, ngăn side effect khi DENY và duy trì các bài test hồi quy chống BOLA/IDOR ở mọi đường truy cập.
