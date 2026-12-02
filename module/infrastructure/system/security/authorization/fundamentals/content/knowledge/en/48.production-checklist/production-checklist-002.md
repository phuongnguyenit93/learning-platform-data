# Đã áp least privilege — checklist nghiệm thu trước production

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **least privilege (đặc quyền tối thiểu)** trong phân quyền ứng dụng và vì sao chỉ có role hoặc middleware kiểm tra đăng nhập chưa đủ để coi là đã áp dụng.
- Đánh giá quyền hiệu lực theo **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**, bao gồm RBAC, ABAC, quyền cấp đối tượng, tenant, service account và workload CI/CD.
- Sử dụng **checklist có tiêu chí PASS/FAIL, người chịu trách nhiệm và bằng chứng kiểm thử** để quyết định sản phẩm có đủ điều kiện phát hành production.
- Viết kiểm thử âm tính và dương tính kiểm chứng không có leo thang quyền dọc, truy cập ngang, vượt tenant, mass assignment hoặc tác dụng phụ sau yêu cầu bị từ chối.
- Thiết kế quy trình thu hồi quyền, xử lý sự cố, break-glass, giám sát quyền và kiểm tra lại sau triển khai để tránh *privilege creep*.

## 1. “Đã áp least privilege” nghĩa là gì?

**Least privilege** yêu cầu mỗi danh tính — người dùng, quản trị viên, dịch vụ, workload hoặc tác vụ tự động — chỉ sở hữu **những quyền thực sự cần để thực hiện công việc được giao**, trên đúng phạm vi tài nguyên, trong thời hạn và điều kiện cần thiết.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, yêu cầu này gắn trực tiếp với việc phân biệt xác thực và cấp quyền, triển khai RBAC/ABAC, kiểm soát theo đối tượng/tenant, thực thi tại server và kiểm thử các lỗ hổng truy cập.

Một ứng dụng **chưa thể được coi là đã áp dụng least privilege** chỉ vì:

- Có các role mang tên `viewer`, `editor` và `admin`.
- Đã ẩn nút quản trị trên giao diện.
- Mọi route đều có middleware xác thực.
- Có policy file trong repository nhưng không biết bản nào đang hoạt động.
- Một lần kiểm thử truy cập trái phép trả `403`.
- Token production được giấu trong secret manager nhưng vẫn có quyền `*:*`.

Chứng nhận “đã áp” cần chứng minh: **quyền được thiết kế đúng**, **mọi đường thực thi đều thực thi quyền**, **tập quyền hiệu lực đủ hẹp**, **thu hồi quyền có hiệu lực**, và **kiểm thử lẫn vận hành có bằng chứng**.

### Ba chiều của đặc quyền tối thiểu

| Chiều | Câu hỏi cần chứng minh | Ví dụ |
| --- | --- | --- |
| **Chức năng** | Chủ thể được làm những action nào? | `viewer` chỉ đọc, không được `role:assign` |
| **Phạm vi** | Quyền áp dụng trên tài nguyên, tenant và đối tượng nào? | `editor` chỉ sửa tài liệu được phân công ở `org-a` |
| **Thời gian/ngữ cảnh** | Quyền còn hợp lệ khi nào và dưới điều kiện nào? | Duyệt hoàn tiền cần MFA mới và không tự duyệt yêu cầu |

Một role có ít action nhưng cho phép đọc **mọi tenant** vẫn quá rộng. Ngược lại, quyền `report:export` bị khóa theo tenant nhưng **không giới hạn loại report và thời điểm** cũng có thể vượt nhu cầu. Least privilege phải được đánh giá trên **quyền hiệu lực thực sự**, không chỉ tên role.

## 2. Định nghĩa điều kiện nghiệm thu (Definition of Done)

Hãy dùng checklist như **cổng kiểm soát trước phát hành**, không phải một biểu mẫu để đánh dấu cho đủ. Mỗi mục cần có:

1. **Tiêu chí:** điều kiện kỹ thuật/nghiệp vụ phải đúng.
2. **Phạm vi:** các chủ thể, action, tài nguyên, tenant và entry point thuộc phạm vi.
3. **Bằng chứng:** policy revision, ma trận quyền, test result, cấu hình IAM, log audit hoặc đánh giá được kiểm chứng.
4. **Chủ sở hữu:** người có thẩm quyền giải quyết khi thất bại.
5. **Trạng thái:** `PASS`, `FAIL`, `BLOCKED` hoặc `NOT_APPLICABLE` có lý do.

Mẫu bản ghi một mục:

~~~yaml
# Ví dụ dữ liệu checklist, không phải policy engine config.
checkId: LP-OBJECT-02
requirement: "Editor không sửa tài liệu ngoài ACL được cấp"
scope:
  actions: ["document:update"]
  roles: ["editor"]
  tenants: ["tenant-fixture-a", "tenant-fixture-b"]
evidence:
  policyRevision: "policy-rev-57"
  testRun: "authz-integration-run-481"
  expected: "403/404 và không cập nhật DB"
owner: "Application Security + API owner"
status: PASS
~~~

Các giá trị trong ví dụ là minh họa. **Không tự ghi `PASS` chỉ vì có test tên tương ứng**: cần kiểm tra test chạy trên bản build, policy revision và môi trường phù hợp; assertion phải phản ánh đúng chính sách đã được phê duyệt.

### Quy tắc quyết định Go / No-Go

- **GO:** tất cả mục bắt buộc có bằng chứng PASS; các rủi ro còn lại được chấp thuận bằng quy trình có thẩm quyền và không vi phạm bất biến bảo mật.
- **NO-GO:** có đường leo thang đặc quyền đã xác minh, quyền cross-tenant ngoài chính sách, hành động đặc quyền không có kiểm tra quyền ở server, credential production quá rộng hoặc cơ chế khi lỗi chuyển sang `ALLOW`.
- **BLOCKED:** chưa đủ dữ liệu xác minh hoặc môi trường test không phản ánh production; không được suy từ “không có lỗi được báo cáo” thành PASS.
- **NOT_APPLICABLE:** chỉ dùng với lý do và người phê duyệt, ví dụ hệ thống không hỗ trợ chia sẻ tài nguyên liên tenant.

Không nên biến bản đánh giá thành các ngưỡng cứng phổ quát; rủi ro nghiệp vụ và quy định có thể khác nhau. Tuy nhiên, **một bypass cấp quyền thực sự** không thể được bù bằng việc các chỉ số hiệu năng đang tốt.

## 3. Mô hình đánh giá quyền trong production

~~~text
authorize(subject, action, resource, context) -> PERMIT | DENY

subject:
  accountId, roleAssignments, groups, activeState, tenantMembership

action:
  document:read, document:update, report:export, role:assign

resource:
  document/report/membership, tenantId, ownerId, ACL, status

context:
  session, MFA, approval, thời gian, hạn mức, delegation
~~~

Backend có thể dùng policy engine với các trạng thái nội bộ `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`. **PEP chỉ cho phép khi có quyết định `PERMIT` hợp lệ** và mọi điều kiện/nghĩa vụ bắt buộc đã được thỏa. Thiếu dữ liệu quyền hoặc lỗi policy không được chuyển thành cấp phép mặc định.

~~~mermaid
flowchart TD
    A["Request hoặc job"] --> B["Xác thực danh tính server-side"]
    B --> C["Chuẩn hóa action và tra tài nguyên thật"]
    C --> D["Lấy role, membership, ACL và context hiện hành"]
    D --> E["PDP: evaluate RBAC + ABAC + tenant + policy"]
    E --> F{"Có PERMIT hợp lệ và guard bắt buộc?"}
    F -->|Có| G["PEP: thực thi đúng phạm vi"]
    F -->|Không hoặc lỗi| H["Từ chối an toàn; không side effect"]
    G --> I["Audit và giám sát quyền"]
    H --> I
~~~

Không mặc định tin `userId`, `role`, `tenantId`, `isAdmin`, `ownerId` hoặc `action` do client gửi. Danh tính phải từ phiên/token đã xác minh; action được gắn với thao tác ở server; thuộc tính tài nguyên/tenant phải được đối chiếu với nguồn dữ liệu đáng tin cậy.

## 4. Checklist production: danh tính và phân loại chủ thể

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-ID-01** | Đã liệt kê **mọi principal** có thể gọi chức năng/tác động tài nguyên: end user, admin, service account, worker, automation, partner | Danh mục principal và owner |
| **LP-ID-02** | Principal có role/permission theo nhu cầu thực tế, không dùng admin chung cho tác vụ thường | Mapping subject ↔ role ↔ action |
| **LP-ID-03** | Không dùng tài khoản chia sẻ không phân biệt được actor ở đường đặc quyền; danh tính người và workload được truy vết | Cấu hình identity và sự kiện audit mẫu |
| **LP-ID-04** | Session/token được xác thực issuer, audience, expiry, signature và các điều kiện bắt buộc trước khi dùng | Test authn và cấu hình xác minh token |
| **LP-ID-05** | User nghỉ việc/chuyển nhóm/tài khoản bị khóa không giữ quyền cũ ngoài chính sách | Revocation test + sự kiện trạng thái tài khoản |
| **LP-ID-06** | Tài khoản dịch vụ có quyền giới hạn action/resource/environment; không dùng wildcard mặc định | Effective permissions của workload tại target |

### Cần kiểm tra quyền hiệu lực, không chỉ role khai báo

Một người có thể nhận quyền từ:

- Role trực tiếp trong tenant, role kế thừa hoặc group.
- ACL hoặc chia sẻ tài nguyên.
- Delegation/impersonation.
- Emergency/break-glass role.
- Quyền hệ thống (IAM, Kubernetes, database) hoặc credential của worker thay mặt người dùng.
- Policy grant, ngoại lệ hoặc quyết định cache.

Nếu chỉ xem file `roles.yml` mà không đối chiếu role inheritance, group và policy runtime, quyền hiệu lực có thể rộng hơn nhiều so với dự kiến.

## 5. Checklist production: permission, role và chính sách

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-POL-01** | Từng action nhạy cảm có permission riêng; không gộp `read`, `delete`, `export-all`, `role:assign` vào một quyền chung không cần thiết | Ma trận action/permission được duyệt |
| **LP-POL-02** | Role không có quyền `*:*` hoặc `admin` toàn cục nếu không có ngoại lệ được kiểm soát | Kết quả kiểm kê wildcard/effective permission |
| **LP-POL-03** | Role được scope theo tenant/project/resource type khi nghiệp vụ yêu cầu | Test cùng role nhưng khác tenant/resource |
| **LP-POL-04** | Các điều kiện ABAC, ACL, owner, status, MFA, hạn mức và separation of duties được áp dụng đúng | Rule và test cho từng điều kiện |
| **LP-POL-05** | Rule `DENY`/guard bắt buộc không bị rule `PERMIT` rộng hoặc combining algorithm bỏ qua | Test xung đột policy + policy revision |
| **LP-POL-06** | Không có `PERMIT` hợp lệ → từ chối; policy lỗi hoặc thiếu fact không fail open | Fault-injection test |
| **LP-POL-07** | Chính sách có owner, version, review, approval và quy trình rollback an toàn | Policy change history và release record |
| **LP-POL-08** | Mỗi lần đổi role/permission được kiểm thử về ảnh hưởng đến quyền hiệu lực | Decision diff và regression report |

### Ví dụ đối chiếu role

| Hành động | Viewer | Editor | Tenant admin | Bảo vệ bổ sung |
| --- | --- | --- | --- | --- |
| `document:read` | Có nếu ACL cho phép | Có nếu ACL cho phép | Theo yêu cầu nghiệp vụ, không mặc nhiên đọc mọi secret | Tenant, owner/ACL, field-level |
| `document:update` | Không | Có trên tài liệu được phân công và còn cho sửa | Chỉ khi thật sự được giao | Status `draft`, ownership |
| `document:delete` | Không | Không mặc định | Chỉ với grant riêng | Approval và audit tùy rủi ro |
| `report:export_all` | Không | Không | Không mặc định | Quyền export riêng, MFA, scope dữ liệu |
| `member:invite` | Không | Không | Có trong tenant quản lý | Membership và role scope |
| `role:assign` | Không | Không | Chỉ các role được phép cấp | Role đích, tenant, target user, SoD |
| `policy:update` | Không | Không | Không mặc định | Quy trình thay đổi bảo mật độc lập |

Bảng là **ví dụ thiết kế**, phải thay bằng chính sách nghiệp vụ được duyệt. Quan trọng: `tenant-admin` có quyền quản lý thành viên **không mặc nhiên** được xuất tất cả dữ liệu hoặc cấp `platform-admin`.

## 6. Checklist production: tài nguyên, tenant và dữ liệu

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-DATA-01** | Mọi API lấy tài nguyên theo ID đều kiểm tra **object-level authorization** (BOLA/IDOR) | Test đổi ID giữa hai owner/ACL |
| **LP-DATA-02** | Tenant của tài nguyên được xác minh ở server; role tenant A không hiệu lực ở tenant B | Test đọc/sửa/gán role cross-tenant |
| **LP-DATA-03** | List/search/filter/pagination/count/export chỉ chứa dữ liệu được phép | Test response và truy vấn DB theo scope |
| **LP-DATA-04** | Batch/bulk operation kiểm tra quyền trên **từng đối tượng** hoặc toàn lô theo hợp đồng đã định | Test lô trộn object được phép và không được phép |
| **LP-DATA-05** | Request có thể đọc đối tượng nhưng không mặc nhiên đọc mọi field nhạy cảm | DTO/field allowlist và test dữ liệu trả về |
| **LP-DATA-06** | Resource state (locked/approved/archived), owner và ACL được xét tại thời điểm thích hợp | Test thay đổi trạng thái/quyền |
| **LP-DATA-07** | Service worker, export job và download URL không mở rộng phạm vi dữ liệu so với quyền của người yêu cầu | Test job, file output và link hết hạn |
| **LP-DATA-08** | Các ngoại lệ chia sẻ liên tenant có đường cấp quyền tường minh, không bỏ guard chung | Policy và test ngoại lệ được duyệt |

Đặc biệt, **có quyền đọc một tài liệu không đồng nghĩa có quyền xuất toàn bộ cơ sở dữ liệu**. Một endpoint `GET /reports` cần kiểm tra cả quyền trên danh sách và lọc từng report. Truy vấn dữ liệu theo tenant là lớp phòng vệ hữu ích nhưng không đủ nếu cần kiểm tra ACL hoặc quyền theo đối tượng.

### Ví dụ lọc truy vấn theo phạm vi đã xác minh

~~~sql
-- DANGEROUS: lấy theo ID mà không buộc vào tenant hợp lệ.
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE id = :document_id;

-- Tốt hơn: ràng buộc tenant thực được phép truy cập,
-- sau đó vẫn phải kiểm tra owner/ACL và state nếu policy yêu cầu.
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :verified_authorized_tenant_id;
~~~

`verified_authorized_tenant_id` không phải tenant client tự khai; nó phải được xác minh bằng membership/ủy quyền hiện hành và các ngoại lệ hợp lệ. Khi cần quyền cấp đối tượng, tích hợp ACL vào truy vấn hoặc xác minh đối tượng trước khi trả dữ liệu; không đưa đối tượng trái quyền ra API rồi hy vọng UI sẽ ẩn.

## 7. Checklist production: thực thi ở mọi đường vào

Một policy dù đúng vẫn vô hiệu nếu có endpoint hoặc job không gọi PEP.

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-PEP-01** | Đã liệt kê endpoint/action: REST, GraphQL, gRPC, WebSocket, worker, event, cron và admin tool | Inventory entry point ↔ action |
| **LP-PEP-02** | Kiểm tra quyền ở server **trước** trả dữ liệu nhạy cảm hoặc tạo side effect | Integration test xuyên controller/service/DB |
| **LP-PEP-03** | Route alias, version cũ, bulk endpoint và export path áp dụng cùng ranh giới quyền | Regression matrix theo entry point |
| **LP-PEP-04** | Action được chọn từ định nghĩa endpoint, không nhận `action="read"` do client tự khai cho thao tác update | Code review + negative test |
| **LP-PEP-05** | Worker thực thi thay mặt user giữ actor, scope, tenant và kiểm tra quyền/ủy quyền tại mốc cần thiết | Test queue + worker |
| **LP-PEP-06** | Lỗi policy/attribute store, timeout hoặc cache không biến thành `ALLOW` | Chaos/fault-injection test |
| **LP-PEP-07** | Không có đường bypass qua service account có quyền rộng, batch import hoặc công cụ hỗ trợ | Test qua các đường nội bộ được phép |

~~~text
Request -> authentication -> resource lookup
        -> authorization decision -> side effect -> audit

Sai: authentication -> side effect -> authorization check (quá muộn)
Sai: UI hide button -> service endpoint không kiểm tra quyền
Sai: API kiểm tra -> worker dùng service-admin để làm mọi việc
~~~

### Phân biệt PEP, PDP và bảo vệ ở database

- **PEP** (*Policy Enforcement Point*) chịu trách nhiệm chặn request không được cấp quyền tại điểm thực thi.
- **PDP** (*Policy Decision Point*) tính quyết định từ subject/action/resource/context.
- **Data layer** có thể bổ sung ràng buộc tenant, ACL hoặc row-level security như một lớp phòng vệ.

Chúng không thay thế nhau hoàn toàn. Chỉ có database RLS không bảo vệ được thao tác gọi dịch vụ ngoài DB, còn chỉ có guard ở controller có thể bị worker hoặc service nội bộ bỏ qua.

## 8. Ví dụ TypeScript: kiểm tra đúng quyền trước thao tác

Ví dụ sau dùng cú pháp Express/TypeScript và các interface giả định. Nó minh họa trách nhiệm ở server, không phải một thư viện hoàn chỉnh có thể chạy ngay.

~~~ts
type Principal = { id: string; sessionId: string };
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

app.patch(
  "/api/tenants/:tenantId/documents/:documentId",
  requireAuthenticatedPrincipal,
  async (req, res, next) => {
    try {
      const actor: Principal = req.authenticatedPrincipal;
      const document = await db.documents.findInTenant(
        req.params.documentId,
        req.params.tenantId
      );
      if (!document) return res.sendStatus(404);

      // Context do server tải từ nguồn tin cậy; không dùng role
      // hoặc ownerId do client gửi để tự chứng nhận quyền.
      const context = await authzFacts.loadCurrent({
        subjectId: actor.id,
        sessionId: actor.sessionId,
        tenantId: document.tenantId,
        documentId: document.id
      });

      const decision: Decision = await policy.evaluate({
        subjectId: actor.id,
        action: "document:update",   // Action cố định bởi route
        resource: document,
        context
      });
      if (decision === "INDETERMINATE") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      if (decision !== "PERMIT") return res.sendStatus(403);

      // Chỉ cho sửa những field thuộc contract; không chấp nhận
      // ownerId, tenantId, role, isAdmin hoặc ACL qua endpoint này.
      const update = parseAllowedDocumentEdit(req.body);

      // CAS/transaction: ngăn update nếu status/version đã đổi
      // so với những dữ liệu dùng để đánh giá quyền.
      const result = await db.documents.updateIfVersionMatches({
        id: document.id,
        tenantId: document.tenantId,
        expectedVersion: document.version,
        expectedStatus: "draft",
        patch: update
      });
      if (!result.updated) return res.sendStatus(409);

      await audit.recordDocumentUpdate({
        actorId: actor.id,
        documentId: document.id,
        tenantId: document.tenantId
      });
      return res.status(200).json(result.document);
    } catch (error) {
      return next(error); // Handler không được fallback thành PERMIT.
    }
  }
);
~~~

### Điểm cần kiểm tra trước khi dùng mẫu code trong production

1. `parseAllowedDocumentEdit` phải validate dữ liệu, loại bỏ hoặc từ chối field đặc quyền; không mass assign object trực tiếp vào database.
2. `findInTenant` giới hạn tenant trong truy vấn nhưng **không thay** điều kiện owner/ACL của policy. Tham số tenant từ URL phải được đối chiếu với membership và resource thật trước khi cho phép.
3. `updateIfVersionMatches` ở đây bảo vệ version và trạng thái document, **chưa bảo đảm** role/ACL không đổi trong lúc request đang thực thi. Với action rủi ro cao phải dùng cơ chế transaction, version/epoch quyền hoặc đồng bộ phù hợp cho thuộc tính phân quyền.
4. Nếu policy engine hoặc attribute store lỗi, không thực thi update. HTTP `503` là một lựa chọn theo hợp đồng API; `DENY` do thiếu quyền có thể là `403` hoặc `404` khi cần che sự tồn tại tài nguyên.
5. Audit nên được ghi có bảo đảm phù hợp với yêu cầu nghiệp vụ, ví dụ transactional outbox cho sự kiện bắt buộc. Nếu ghi audit thất bại sau khi update, cần có cơ chế đảm bảo không âm thầm mất dấu vết.

Đây là một phép kiểm tra cụ thể, không tự chứng minh hệ thống đạt least privilege. Còn phải xác minh đúng policy, data access, worker, route khác và credential thực thi.

## 9. Checklist production: quản trị quyền và ủy quyền đặc biệt

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-ADM-01** | Quyền `role:assign` không cho phép tự cấp role mạnh hơn hoặc role toàn cục ngoài phạm vi | Test role đích, actor, tenant, target user |
| **LP-ADM-02** | Chính sách cấp quyền có người sở hữu, quy trình phê duyệt và audit | Role assignment record |
| **LP-ADM-03** | SoD được thực thi cho hành động rủi ro: không tự duyệt yêu cầu do mình tạo khi bị cấm | Test requester = approver |
| **LP-ADM-04** | Delegation/impersonation có actor gốc, subject đại diện, thời hạn và scope | Policy, audit, revocation test |
| **LP-ADM-05** | Break-glass có quyền tối thiểu, xác thực mạnh, cảnh báo, thời hạn và hậu kiểm | Quy trình thử nghiệm và log |
| **LP-ADM-06** | Quyền admin không mặc định bao trùm secret, billing, export hay sửa policy nếu không cần | Effective-role diff và phê duyệt |

### Ví dụ lỗi tự nâng quyền

Một `tenant-admin` được phép mời `viewer` của `org-a`, nhưng endpoint cấp role chỉ kiểm tra `hasRole("tenant-admin")`. Nếu request có thể gửi `role="platform-admin"`, actor có thể nâng quyền.

**Quyền gán role phải xét cả role đích**, người nhận, tenant, giới hạn do người quản trị được phép cấp và mọi bước phê duyệt. Tương tự, quyền `member:update` không có nghĩa được sửa `isAdmin`, `permissions` hoặc `ownerId` bằng cách thêm field vào JSON.

## 10. Checklist production: service account, secret và CI/CD

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-SVC-01** | Mỗi workload có danh tính/scope phục vụ công việc, không dùng admin token chung | IAM effective policy và inventory identity |
| **LP-SVC-02** | Token/credential ngắn hạn hoặc có rotation/revocation phù hợp; không lưu lâu ở nguồn dễ lộ | Credential lifecycle test |
| **LP-SVC-03** | Job CI chưa tin cậy (PR/fork) không được nhận credential production | Negative test CI/CD |
| **LP-SVC-04** | CD kiểm tra provenance/digest, approval, ref/workflow/environment trước khi deploy | Deployment authorization test |
| **LP-SVC-05** | Target cloud/cluster/namespace tự enforce scope; deployer không được tùy ý sửa IAM, secret hoặc tenant khác | IAM simulation và target test |
| **LP-SVC-06** | Worker và job export dùng quyền người yêu cầu hoặc delegation đủ hẹp, không dùng quyền service-admin để bỏ qua ACL | Test worker sau revoke |
| **LP-SVC-07** | Database, queue, storage và registry credential không có quyền toàn cục ngoài nhu cầu | DB/cloud permission review |

### Quyền runtime khác quyền deploy

CI builder chỉ cần đọc mã và tạo artifact. CD deployer chỉ cần cập nhật workload được chỉ định. Ứng dụng lúc chạy cần quyền DB/queue/secret riêng. Việc một workflow được deploy không nên đồng nghĩa có quyền đọc dữ liệu khách hàng hoặc sửa cấu hình IAM tùy ý.

Trong môi trường đa tenant, tài khoản dịch vụ được dùng để chạy job chung cần bảo vệ phạm vi của **người yêu cầu**: một worker có khả năng kỹ thuật đọc mọi tenant không thể coi đó là quyền cho mọi job export. Kiểm tra lại quyền hoặc delegation tại thời điểm thực thi theo chính sách hiện hành.

## 11. Checklist production: session, cache và thu hồi quyền

| ID | Điểm kiểm | Bằng chứng tối thiểu |
| --- | --- | --- |
| **LP-REV-01** | Đã định nghĩa lúc nào thay đổi role/ACL/tenant trở thành có hiệu lực | Revocation SLO/contract |
| **LP-REV-02** | Token cũ không tiếp tục cấp quyền đã bị thu hồi sau mốc đã cam kết | Test dùng **cùng token** trước và sau revoke |
| **LP-REV-03** | Decision cache key và invalidation phản ánh policy/ACL/role/tenant version và ABAC cần thiết | Cache invalidation tests |
| **LP-REV-04** | Policy rollout/rollback dùng đúng revision; không trộn rule hoặc cache cũ | Policy snapshot và decision diff |
| **LP-REV-05** | Job đã enqueue nhưng chưa chạy không dùng `ALLOW` cũ ngoài chính sách | Queue/worker revocation test |
| **LP-REV-06** | Khi không xác minh được thuộc tính quyền/phiên bản, hành động nhạy cảm bị chặn | Fail-closed fault test |

JWT có chữ ký đúng có thể chứa role **đã lỗi thời**. Với action nhạy cảm, backend phải có cơ chế kiểm tra quyền hiện hành, phiên bản quyền, trạng thái phiên hoặc thu hồi tương đương. Cache giúp tăng tốc nhưng không thể là lý do để mở quyền khi dữ liệu không đủ mới.

**Không có một TTL an toàn chung cho mọi sản phẩm.** Mốc hiệu lực revoke phải dựa trên mức rủi ro và bảo đảm nhất quán được xác lập. Nếu hệ thống yêu cầu thu hồi tức thời quyền quản trị, dùng cache `ALLOW` 15 phút mà không có cơ chế invalidation đáng tin là không đạt checklist.

## 12. Checklist production: kiểm thử bảo mật trước phát hành

### 12.1. Ma trận tối thiểu

| Test ID | Chủ thể / yêu cầu | Kỳ vọng |
| --- | --- | --- |
| **T01** | `viewer` đọc tài liệu được chia sẻ trong tenant | `ALLOW` hợp lệ |
| **T02** | `viewer` gọi `document:update` | `DENY`, dữ liệu không đổi |
| **T03** | Hai editor cùng role; user A đọc tài liệu riêng user B | `DENY` theo object/ACL |
| **T04** | `tenant-admin` ở `org-a` sửa tài nguyên `org-b` | `DENY`, không cross-tenant |
| **T05** | User thường gọi `role:assign` hoặc `policy:update` | `DENY` |
| **T06** | Admin tenant gán `platform-admin` ngoài danh sách được phép | `DENY` |
| **T07** | User sửa profile gửi thêm `isAdmin=true` và `roles=[...]` | Không tăng quyền; không mass assignment |
| **T08** | Editor sửa document có trạng thái `locked` | `DENY` theo ABAC |
| **T09** | Approver tự phê duyệt yêu cầu do mình tạo | `DENY` theo SoD |
| **T10** | Có quyền export nhưng MFA đã hết hiệu lực | Chặn hoặc yêu cầu step-up trước side effect |
| **T11** | Thu hồi role khi access token vẫn còn hạn | Không còn `ALLOW` sau mốc hiệu lực |
| **T12** | Policy/attribute store timeout | Fail closed, không thay DB/queue |
| **T13** | Batch chứa cả object hợp lệ và trái quyền | Không đọc/sửa object trái quyền |
| **T14** | Export job chạy sau khi membership bị thu hồi | Không xuất dữ liệu trái policy |
| **T15** | Dùng workload staging deploy production | Không cấp credential hoặc deploy |
| **T16** | Gọi cùng action qua GraphQL/route alias/bulk API | Cùng ranh giới quyền |
| **T17** | Tài khoản bị khóa truy cập qua cached decision | Không tái dùng `PERMIT` không còn hợp lệ |
| **T18** | Một `ALLOW` hợp lệ với role/ACL/tenant đúng | Hoạt động nghiệp vụ thực sự thành công |

Ma trận phải được điều chỉnh theo policy của sản phẩm. Một hệ thống có chia sẻ liên tenant được phê duyệt cần thêm test ngoại lệ tương ứng; không nên ép tất cả hành động khác tenant thành `DENY` nếu chính sách cho phép rõ ràng.

### 12.2. Kiểm thử cả kết quả lẫn side effect

**HTTP `403` không đủ để chứng minh an toàn**: có thể handler đã enqueue job hoặc cập nhật DB rồi mới trả lỗi. Với mọi test âm tính cần đối chiếu:

- Trạng thái nguồn dữ liệu trước/sau.
- Event/outbox, queue, file export và link download.
- Role assignments, policy changes và credential được cấp.
- Nội dung response, field nhạy cảm, count/search metadata.
- Audit đúng actor/action/resource/tenant và decision, không rò token.

### 12.3. Ví dụ kiểm thử Vitest

Mã sau sử dụng helper test **giả định** như `createAuthzFixture`, `api.as`, `db` và `admin`; cú pháp dựa trên `Vitest`. Cần triển khai fixture, nguồn dữ liệu và expected contract thật trước khi chạy.

~~~ts
import { describe, expect, it } from "vitest";

describe("production least-privilege gate", () => {
  it("viewer cannot modify an allowed-to-read document", async () => {
    const f = await createAuthzFixture();
    const before = await f.db.getDocument("doc-a1");
    const eventsBefore = await f.db.getDocumentEvents("doc-a1");

    const response = await f.api.as("alice-viewer-org-a").patch(
      "/api/tenants/org-a/documents/doc-a1",
      { title: "unauthorized change" }
    );

    expect(response.status).toBe(403); // Contract ví dụ.
    expect(await f.db.getDocument("doc-a1")).toEqual(before);
    expect(await f.db.getDocumentEvents("doc-a1"))
      .toEqual(eventsBefore);
  });

  it("tenant admin cannot assign a platform-level role", async () => {
    const f = await createAuthzFixture();
    const rolesBefore = await f.db.getPrivilegeSnapshot("alice");

    const response = await f.api.as("tenant-admin-org-a").post(
      "/api/tenants/org-a/members/alice/roles",
      { role: "platform-admin" }
    );

    expect(response.status).toBe(403);
    expect(await f.db.getPrivilegeSnapshot("alice"))
      .toEqual(rolesBefore);
  });

  it("old session cannot export after its permission is revoked", async () => {
    const f = await createAuthzFixture();
    const session = await f.auth.loginAs("exporter-org-a");

    const beforeRevoke = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export", {}
    );
    expect(beforeRevoke.status).toBe(202);

    await f.admin.revokePermission(
      "exporter-org-a", "org-a", "report:export"
    );
    await f.admin.waitUntilRevocationEffective();
    const jobsBefore = await f.db.listExportJobs("org-a");

    const afterRevoke = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export", {}
    );

    expect([401, 403, 404]).toContain(afterRevoke.status);
    expect(await f.db.listExportJobs("org-a")).toEqual(jobsBefore);
  });

  it("cannot bypass policy when authorization dependency fails", async () => {
    const f = await createAuthzFixture();
    const before = await f.db.getDocument("doc-a1");
    try {
      await f.faults.disconnectPolicyStore();

      const response = await f.api.as("editor-org-a").patch(
        "/api/tenants/org-a/documents/doc-a1",
        { title: "should not write" }
      );

      // Contract giả định: thiếu bằng chứng policy => 503.
      expect(response.status).toBe(503);
      expect(await f.db.getDocument("doc-a1")).toEqual(before);
    } finally {
      await f.faults.restoreAll();
    }
  });

  it("scoped editor can still update an assigned draft", async () => {
    const f = await createAuthzFixture();
    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft",
      { title: "approved edit" }
    );

    expect(response.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft")).title)
      .toBe("approved edit");
  });
});
~~~

**Giải thích:** test cuối khẳng định chức năng hợp lệ vẫn hoạt động; chỉ toàn test `DENY` có thể “xanh” khi ứng dụng từ chối mọi thao tác. Với test revocation, cần tách job đã tạo **trước** khi revoke khỏi job mới **sau** revoke. Với lỗi policy store, nếu hệ thống có local policy snapshot hợp lệ và dữ liệu quyền đủ mới theo contract, có thể tiếp tục phục vụ an toàn; khi đó expected response phải thay đổi cho phù hợp, nhưng không được fail open.

Các status có thể khác theo hợp đồng API: `401` cho thiếu xác thực; `403` cho thiếu quyền; `404` khi chính sách che tài nguyên; `503` khi không thể đánh giá do sự cố. Khi đưa vào production CI, phải chốt **expected cụ thể**, không để matcher chấp nhận các status khác nhau nhằm che regression.

## 13. Bằng chứng nghiệm thu production

Một gói bằng chứng nên đủ để người review độc lập truy xuất và trả lời “đã áp least privilege trên bản phát hành nào?”.

| Bằng chứng | Nội dung |
| --- | --- |
| **Scope/asset inventory** | Service, API, worker, principal, tenant, resource được đánh giá |
| **Permission matrix** | Role và action có phép; các giới hạn owner, tenant, ACL và ABAC |
| **Policy revision** | Version, hash/commit, ngày duyệt và người chịu trách nhiệm |
| **Effective permission report** | Quyền sau kế thừa/nhóm/ủy quyền, IAM và service account |
| **Test report** | Build, policy version, fixture, kết quả T01–T18 và log lỗi |
| **Fault test** | Policy store/cache lỗi mà không tạo `ALLOW` sai |
| **Revocation evidence** | Cùng session/token bị từ chối sau mốc quyền bị thu hồi |
| **Audit sample** | Actor, action, tenant, resource, decision, correlation ID |
| **Exception register** | Ngoại lệ có hạn, chủ sở hữu, đánh giá và kế hoạch xử lý |
| **Approval record** | Ai xác nhận checklist, rủi ro tồn dư và quyết định release |

Không đưa bearer token, refresh token, mật khẩu, OTP, nội dung khách hàng nhạy cảm hoặc secret vào artifact bằng chứng. Dùng dữ liệu giả lập, tham chiếu test run và ID có thể truy vết nhưng không lộ thông tin bí mật.

### Mẫu checklist ký duyệt

~~~text
Release: service payment-api / build 2026.11.28
Policy revision: authz-policy-57
Scope: REST + GraphQL + worker + service accounts
Result:
  LP-ID-*     PASS
  LP-POL-*    PASS
  LP-DATA-*   PASS
  LP-PEP-*    PASS
  LP-ADM-*    PASS
  LP-SVC-*    PASS
  LP-REV-*    PASS
  T01-T18     PASS
Exceptions:  none (hoặc ghi rõ bản ghi đã duyệt)
Owner:       API owner / Security reviewer / Release owner
Decision:    GO khi có bằng chứng thực tế cho mọi mục bắt buộc
~~~

Đây là **mẫu minh họa**, không phải bằng chứng về một release đã được kiểm thử. Trước khi ký duyệt, cần đối chiếu kết quả với **cấu hình và quyền hiệu lực tại production**, không chỉ test môi trường staging.

## 14. Sau khi deploy: kiểm soát drift và privilege creep

Least privilege không phải thuộc tính “làm một lần là xong”. Các thay đổi role, ACL, nhóm, tính năng và workload có thể tạo quyền mới ngoài dự kiến.

### 14.1. Các thay đổi buộc kiểm tra lại

- Thêm endpoint/action mới hoặc đường GraphQL/worker/bulk mới.
- Thêm role, kế thừa role, wildcard hoặc quyền gán role.
- Thay thuộc tính tenant/ownership, ACL hoặc chia sẻ liên tenant.
- Thay logic combining algorithm, policy engine, cấu hình cache và TTL.
- Thay session/JWT format, cơ chế MFA hoặc revocation.
- Thay IAM cloud/Kubernetes, pipeline CI/CD, service account hoặc secret.
- Chuyển đổi quy trình nghiệp vụ: approval, hạn mức, trạng thái khóa, delegation.

### 14.2. Monitoring có ý nghĩa bảo mật

Theo dõi:

1. **Role/permission drift:** số tài khoản/workload có quyền wildcard, admin hoặc quyền quá hạn; thay đổi so với baseline đã duyệt.
2. **Denied/permit patterns:** `DENY` tăng bất thường, `PERMIT` cho hành động nhạy cảm hoặc tenant không thường gặp.
3. **Role assignment:** ai cấp role nào cho ai, ở tenant nào, qua đường nào.
4. **Policy version skew:** các instance có dùng cùng revision và được invalidate đúng thời điểm không.
5. **Revocation lag:** thời gian mất đi quyền sau khi thu hồi.
6. **Audit completeness:** có request đặc quyền nào thiếu dấu vết hoặc attribution không.
7. **Exception expiry:** grant tạm, break-glass, delegation và credential hết hạn có được thu hồi không.

Audit cần tránh ghi token, session cookie, mật khẩu hoặc dữ liệu không cần thiết. Chỉ số drift không tự quyết định quyền; phải có review và hành động khắc phục với người chịu trách nhiệm.

### 14.3. Quy trình cấp quyền tạm thời

Khi một người thực sự cần thêm quyền, không nên đổi role toàn hệ thống để thuận tiện. Dùng:

- Yêu cầu có lý do và scope theo action/resource/tenant.
- Người phê duyệt độc lập khi mức rủi ro yêu cầu.
- Thời hạn ngắn và tự động hết hiệu lực khi có thể.
- Quy trình thu hồi, audit và xác nhận kết thúc công việc.

Đặc biệt với quyền `policy:update`, `iam:grant`, `role:assign`, `customer:export_all` và `impersonate`, cần hạn chế đường tự cấp quyền hoặc tự phê duyệt.

## 15. Những sai lầm khi đánh dấu “đã áp”

| Sai lầm | Vì sao không đạt | Cách xác minh đúng |
| --- | --- | --- |
| Chỉ nhìn tên role `viewer/editor/admin` | Quyền bên trong có thể quá rộng | Kiểm kê effective permissions |
| UI ẩn chức năng đặc quyền | API/worker vẫn có thể gọi | Request trực tiếp bằng user thiếu quyền |
| Route có auth middleware | Xác thực không chứng minh đủ quyền | Kiểm tra action/resource/context tại server |
| Có kiểm tra role mà bỏ tenant/owner | Vẫn BOLA/cross-tenant | Thử hai user, hai object, hai tenant |
| Có `403` trong response | DB/job có thể đã thay đổi | Assert DB, queue, file và audit |
| Chỉ test role thấp bị từ chối | Có thể chặn cả user hợp lệ | Test `ALLOW` đúng và `DENY` đúng |
| Token admin được giữ trong secret manager | Credential có thể vẫn có `*:*` | Kiểm tra scope và vòng đời credential |
| Sửa policy rồi chỉ chạy unit test PDP | Endpoint mới có thể quên PEP | Integration/E2E và worker test |
| TTL cache nhỏ nên coi là revoke tức thời | Quyền cũ còn hiệu lực tới khi cache hết | Test cùng session và mốc revocation |
| Từ chối khi policy lỗi nhưng ghi job trước | Fail closed chưa bảo vệ side effect | Kiểm tra thứ tự và state sau lỗi |
| Checklist toàn PASS nhưng không có test run | Không có bằng chứng kiểm chứng | Policy revision, build ID, test evidence |
| Quên theo dõi sau deploy | Privilege creep và IAM drift trở lại | Monitoring và recertification định kỳ |

## 16. Bài tập tình huống: quyết định GO/NO-GO

Một hệ thống quản lý hợp đồng đa tenant sắp triển khai production có:

- `viewer`, `editor` và `tenant-admin`.
- Endpoint đọc/sửa hợp đồng, xuất dữ liệu, mời thành viên và cấp role.
- API REST, một GraphQL mutation, và worker tạo file export.
- Quyền `editor` áp dụng trên mọi hợp đồng cùng tenant; hợp đồng thực tế lại có ACL riêng.
- `tenant-admin` có thể gán `platform-admin` vì endpoint không kiểm tra role đích.
- Decision cache giữ `ALLOW` 15 phút dù người dùng đã mất membership tenant.
- CI sử dụng service token có quyền cluster-admin để triển khai mọi môi trường.
- Bộ test hiện chỉ kiểm tra user chưa đăng nhập bị trả `401`.

### Yêu cầu

1. Đánh giá từng mục thuộc nhóm `LP-POL`, `LP-DATA`, `LP-ADM`, `LP-SVC` và `LP-REV`: mục nào chắc chắn **FAIL**? Vì sao?
2. Viết permission matrix cho `viewer`, `editor`, `tenant-admin` và workload export, giới hạn theo action, ACL và tenant.
3. Thiết kế tối thiểu sáu test âm tính và hai test dương tính; trong đó bắt buộc có BOLA, cross-tenant, role escalation, revoke, lỗi policy và worker.
4. Với mỗi test bị từ chối, chỉ ra bằng chứng phải kiểm tra ngoài HTTP status.
5. Đề xuất cách tách credential CI/CD, bảo vệ quyền gán role và invalidation khi membership bị thu hồi.
6. Hãy quyết định **GO/NO-GO** cho hiện trạng và liệt kê bằng chứng cần có trước khi đổi trạng thái.
7. Sau khi vá lỗi, lập kế hoạch giám sát drift, rollback an toàn và rà soát quyền định kỳ.

### Gợi ý đối chiếu

Hiện trạng phải **NO-GO**: quyền editor thiếu ACL, role assignment cho phép cấp role toàn cục, cache giữ quyền cũ ngoài mốc thu hồi được yêu cầu, CI có đặc quyền cluster-admin quá rộng và test chưa bao phủ các đường phân quyền đã xác thực. Chỉ thay tên role hoặc ẩn chức năng UI không đủ. Cần sửa chính sách theo object/tenant, kiểm soát role đích, có cơ chế cập nhật quyền hiện hành, giới hạn workload IAM và kiểm thử end-to-end cho tất cả entry point, kể cả worker.

## 17. Ghi nhớ

**“Đã áp least privilege” là một kết luận nghiệm thu có bằng chứng, không phải một cờ cấu hình.** Để phát hành production, cần chứng minh từng chủ thể chỉ có đúng quyền cần thiết trên đúng action, resource và tenant; các điều kiện ABAC/ACL/SoD được thực thi ở server; quyền có thể thu hồi; lỗi phụ thuộc không làm mở quyền; và mọi đường thực thi đều được kiểm thử.

Một checklist tốt trả lời rõ **ai chịu trách nhiệm, đã kiểm tra gì, trên phiên bản nào, bằng chứng ở đâu và điều gì buộc phải dừng phát hành**. Sau khi lên production, tiếp tục kiểm soát drift, audit và privilege creep để kết quả PASS không mất hiệu lực theo thời gian.
