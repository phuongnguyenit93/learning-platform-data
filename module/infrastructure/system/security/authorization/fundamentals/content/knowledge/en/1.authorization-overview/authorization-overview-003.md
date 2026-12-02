# Authorization so với access control

## Mục tiêu học tập

Trong bảo mật hệ thống, **authorization** (ủy quyền hoặc quyết định cấp quyền) và **access control** (kiểm soát truy cập) thường được dùng gần như đồng nghĩa. Hai thuật ngữ có liên hệ chặt chẽ, nhưng phân biệt chúng giúp thiết kế hệ thống dễ kiểm chứng hơn: **authorization trả lời yêu cầu có được phép hay không**, còn **access control bao gồm các quy tắc, thành phần và biện pháp thực thi để việc truy cập thực tế tuân theo quyết định đó**.

Sau bài học, bạn có thể:

1. Phân biệt authentication, authorization và access control trong một yêu cầu truy cập cụ thể.
2. Mô tả một quyết định cấp quyền dựa trên **chủ thể, hành động, tài nguyên và ngữ cảnh**.
3. Xác định vai trò của chính sách, bộ ra quyết định và điểm thực thi trong kiến trúc ứng dụng.
4. Nhận diện những trường hợp hệ thống có kiểm tra quyền nhưng vẫn để lộ dữ liệu, nhất là ở cấp đối tượng và cấp tenant.
5. Thiết kế các ca kiểm thử chứng minh quyền được kiểm tra **và được thực thi** trên server.

## 1. Bắt đầu từ một yêu cầu truy cập

Giả sử một nền tảng học trực tuyến có nhiều tổ chức (tenant). Người dùng An đã đăng nhập vào tổ chức A, có vai trò `editor` và gửi yêu cầu:

```http
PATCH /api/documents/doc-42
Content-Type: application/json

{"title":"Bản cập nhật"}
```

Máy chủ cần trả lời nhiều câu hỏi khác nhau:

- **Authentication:** Người gửi yêu cầu có đúng là An hay không? Phiên/token có hợp lệ không?
- **Authorization:** An có được **sửa** tài liệu `doc-42` **trong tình huống hiện tại** không?
- **Access control:** Máy chủ có thực sự chặn thao tác sửa nếu An không được phép, kể cả khi An gọi API trực tiếp, đổi `documentId`, hoặc bỏ qua giao diện không?

Đăng nhập thành công **không** tự động cho phép sửa mọi tài liệu. Việc màn hình không hiển thị nút “Sửa” cũng **không** chứng minh API đã được bảo vệ.

## 2. Ba khái niệm và mối quan hệ

| Khái niệm | Câu hỏi cốt lõi | Đầu vào điển hình | Kết quả hoặc trách nhiệm |
| --- | --- | --- | --- |
| **Authentication** (xác thực) | “Ai đang gửi yêu cầu?” | Mật khẩu, passkey, session, token, chứng thực dịch vụ | Xác lập danh tính đáng tin cậy ở mức cần thiết |
| **Authorization** (quyết định cấp quyền) | “Chủ thể này có được làm hành động đó với tài nguyên này, trong ngữ cảnh này không?” | Danh tính đã xác thực, vai trò, thuộc tính, quan hệ, chính sách | Quyết định `Permit`/`Deny` và có thể kèm điều kiện/nghĩa vụ |
| **Access control** (kiểm soát truy cập) | “Làm thế nào chỉ những truy cập được phép mới thực hiện được?” | Chính sách, quyết định authorization, điểm kiểm soát, cơ chế thực thi | Cho qua hoặc chặn thao tác; áp dụng ràng buộc tại API, dịch vụ, cơ sở dữ liệu hoặc lớp khác |

**Một cách hiểu thực dụng:** authorization là phần **ra quyết định** nằm trong quy trình access control rộng hơn. Access control còn liên quan đến cách mô tả chính sách, thu thập thuộc tính, đặt điểm kiểm tra, thực thi quyết định và theo dõi hoạt động. Trong tài liệu sản phẩm hoặc tiêu chuẩn, ranh giới từ ngữ có thể khác nhau: đôi khi “authorization” được dùng cho toàn bộ quá trình cho phép truy cập, còn “access control” nhấn mạnh cơ chế kiểm soát. Khi trao đổi kỹ thuật, hãy nói rõ đang bàn về **chính sách**, **quyết định** hay **thực thi** để tránh hiểu nhầm.

Ví dụ:

- “An đã đăng nhập” là kết quả liên quan đến **authentication**.
- “An là `editor`, sở hữu `doc-42`, và tài liệu còn là bản nháp nên được phép sửa” là một **quyết định authorization**.
- “API từ chối `PATCH` của người không đủ quyền và không cập nhật dữ liệu” là **access control đang được thực thi**.

### Authorization không đồng nghĩa với chỉ kiểm tra role

Một quyết định quyền thường có dạng:

```text
authorize(subject, action, resource, context) -> decision
```

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `subject` (chủ thể) | Người dùng, tài khoản dịch vụ hoặc tiến trình yêu cầu truy cập | An, `userId=u-17`, thành viên tenant A, role `editor` |
| `action` (hành động) | Việc muốn làm | `document:read`, `document:update`, `course:publish` |
| `resource` (tài nguyên) | Đối tượng cụ thể bị tác động | Tài liệu `doc-42`, thuộc tenant A, owner là An |
| `context` (ngữ cảnh) | Điều kiện có ý nghĩa đối với chính sách | Trạng thái bản nháp, thời gian, mức bảo đảm xác thực, kênh truy cập |
| `decision` (quyết định) | Kết quả đánh giá chính sách | `Permit` hoặc `Deny` |

Với cùng một chủ thể và vai trò, đổi hành động từ `read` sang `update`, đổi chủ sở hữu, đổi tenant hoặc đổi trạng thái tài liệu đều có thể làm kết quả khác đi. Vì vậy, chỉ kiểm tra `isAuthenticated === true` hoặc `role === "editor"` thường chưa đủ.

Trong các policy engine có thể xuất hiện thêm `NotApplicable` (không có chính sách phù hợp) và `Indeterminate` (không đủ dữ liệu hoặc lỗi đánh giá). **Đừng mặc định hai trạng thái này tương đương được phép**; hệ thống phải có quy tắc kết hợp và xử lý lỗi rõ ràng, thường là từ chối theo nguyên tắc *fail closed*.

## 3. Quyết định đúng vẫn cần thực thi đúng

Một hệ thống có thể tính ra `Deny` rất chính xác nhưng vẫn lộ dữ liệu nếu lập trình viên quên áp dụng kết quả vào một endpoint. Chiều ngược lại cũng xảy ra: endpoint có middleware và trả `403`, nhưng chính sách kiểm tra sai phạm vi tenant nên vẫn cho phép truy cập chéo ở các đường đi khác.

Một kiến trúc thường tách các trách nhiệm như sau:

```mermaid
flowchart TD
    A[Client gọi API] --> B[Server xác thực phiên hoặc token]
    B --> C[PEP: điểm chặn truy cập]
    C --> D[Thu thập subject, action, resource, context]
    D --> E[PDP: đánh giá chính sách authorization]
    F[PAP: quản lý chính sách] --> E
    G[PIP: nguồn thuộc tính tin cậy] --> E
    E -->|Permit| H[PEP cho phép thao tác được bảo vệ]
    E -->|Deny hoặc lỗi không an toàn| I[PEP từ chối]
    H --> J[Thao tác dữ liệu và ghi audit khi phù hợp]
    I --> K[Phản hồi từ chối và ghi audit khi phù hợp]
```

Các thành phần trong sơ đồ:

- **PDP — Policy Decision Point:** Đánh giá các chính sách để đưa ra quyết định. Có thể là một hàm trong ứng dụng hoặc một dịch vụ/policy engine riêng.
- **PEP — Policy Enforcement Point:** Chặn ngay trên đường thực hiện thao tác; nhận quyết định và thực sự cho qua hoặc từ chối. Ví dụ: lớp xử lý API, service, database row-level security.
- **PAP — Policy Administration Point:** Nơi khai báo, phê duyệt, phiên bản hóa và quản lý chính sách.
- **PIP — Policy Information Point:** Nguồn cung cấp thuộc tính cần thiết, chẳng hạn vai trò theo tenant, chủ sở hữu và trạng thái tài nguyên. PIP phải trả về dữ liệu mà hệ thống có thể tin cậy.

Không bắt buộc triển khai bốn dịch vụ độc lập. Với ứng dụng nhỏ, chúng có thể là các hàm và bảng dữ liệu trong cùng một backend. Điều quan trọng là **có điểm ra quyết định, có điểm thực thi không thể bị bỏ qua và có nguồn dữ liệu chính sách đáng tin cậy**.

### Một kịch bản so sánh

Chính sách: *Người có vai trò `editor` chỉ được sửa tài liệu bản nháp do chính họ sở hữu trong tenant của mình; `tenant_admin` được sửa tài liệu thuộc tenant đó.*

| Giai đoạn | Ví dụ với yêu cầu của An | Phần chịu trách nhiệm chính |
| --- | --- | --- |
| Xác thực | Session cho biết chủ thể là `u-17`; hệ thống xác minh session | Authentication |
| Tải thông tin | Tìm `doc-42`; xác định tenant, owner, trạng thái | Thu thập dữ liệu cho authorization |
| Đánh giá | `editor` + cùng tenant + đúng owner + `draft` ⇒ `Permit` | Authorization / PDP |
| Thực thi | Backend thực hiện cập nhật; nếu `Deny`, từ chối trước khi sửa | Access control / PEP |
| Kiểm toán | Ghi ai đã yêu cầu, hành động, kết quả, tài nguyên và mã truy vết | Giám sát và audit của hệ thống kiểm soát |

Lưu ý: **audit không thay thế enforcement**. Ghi nhận một lượt truy cập trái phép sau khi dữ liệu đã bị trả về là quá muộn.

## 4. RBAC, ABAC và quyền trên đối tượng nằm ở đâu?

RBAC, ABAC và các mô hình liên quan giúp **biểu diễn quy tắc để ra quyết định authorization**. Chúng không tự đảm bảo quyền được thực thi tại mọi điểm truy cập.

| Cách tiếp cận | Dựa trên điều gì? | Ví dụ | Điều cần lưu ý |
| --- | --- | --- | --- |
| **RBAC** (role-based access control) | Vai trò và quyền gán cho vai trò | `viewer` được xem tài liệu, `editor` được đề nghị sửa | Phải xác định phạm vi role: toàn hệ thống hay trong tenant; role đơn thuần không chứng minh quyền với từng đối tượng |
| **ABAC** (attribute-based access control) | Thuộc tính của subject, resource, action và context | Chỉ được sửa tài liệu `status=draft` và `classification=internal` | Không tin thuộc tính nhạy cảm do client tự khai; phải có nguồn dữ liệu và quy tắc cập nhật rõ ràng |
| **ACL** (access control list) | Danh sách ai hoặc nhóm nào có quyền trên đối tượng cụ thể | Tài liệu cho phép `u-17:read`, `group-reviewers:comment` | Cần kiểm soát thừa kế, thu hồi quyền và khả năng quản lý khi số lượng đối tượng lớn |
| **Quan hệ/ownership** | Quan hệ giữa chủ thể và tài nguyên | Người tạo đơn được sửa đơn khi còn nháp | Phải lấy owner/quan hệ từ dữ liệu tin cậy; không suy owner chỉ từ URL hoặc tham số gửi lên |
| **Tenant scoping** | Phạm vi tổ chức mà chủ thể và tài nguyên thuộc về | Admin tenant A không được sửa tài liệu tenant B | Vai trò `admin` thường vẫn bị giới hạn theo tenant; phải kiểm tra cả tenant lẫn quyền cụ thể |

Ví dụ một quyết định thực tế có thể **kết hợp** các cách trên:

```text
ALLOW update(document) khi
    subject.tenantId == document.tenantId
    AND (
        subject.hasRole("tenant_admin")
        OR (
            subject.hasRole("editor")
            AND document.ownerId == subject.id
            AND document.status == "draft"
        )
    )
DENY trong mọi trường hợp còn lại
```

Phần `hasRole` là RBAC; điều kiện về owner, tenant và trạng thái là kiểm tra thuộc tính/quan hệ ở cấp đối tượng. **Đây vẫn chỉ là chính sách/quyết định** cho tới khi backend sử dụng nó để bảo vệ thao tác thật.

### Phạm vi tenant và quyền cấp đối tượng là hai tầng riêng

Giả sử An có quyền `editor` ở tenant A. Việc An đoán được ID của tài liệu thuộc tenant B không làm An trở thành thành viên tenant B. Tương tự, hai tài liệu cùng thuộc tenant A vẫn có thể có owner khác nhau và chính sách sửa khác nhau.

Do đó, không thể rút gọn điều kiện `canUpdate` thành `role === 'editor'`. Một kiểm tra hợp lệ tối thiểu cần quan tâm đến **quyền đối với hành động**, **đúng tài nguyên**, **đúng tenant** và các điều kiện bổ sung (ví dụ owner, status). Nếu người dùng thuộc nhiều tenant, tenant đang hoạt động cũng cần được kiểm chứng với danh sách thành viên thực tế; không tin `X-Tenant-Id` hoặc `tenantId` trong body nếu chưa xác minh.

## 5. Ví dụ triển khai trên server

Đoạn mã TypeScript dưới đây minh họa tách **hàm quyết định** và **điểm thực thi**. Giả định `principal` đã được middleware xác thực, còn dữ liệu tài liệu và vai trò theo tenant đến từ backend. Các hàm repository/validation là giao diện minh họa, cần được cài đặt phù hợp ứng dụng.

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Principal = {
  id: string;
  tenantId: string;        // Backend xác minh membership trong tenant này.
  roles: ReadonlySet<Role>; // Role được nạp từ nguồn tin cậy.
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

// PDP: tính quyết định dựa trên chủ thể, tài nguyên và quy tắc.
function canUpdateDocument(p: Principal, d: Document): boolean {
  if (p.tenantId !== d.tenantId) return false;
  if (p.roles.has("tenant_admin")) return true;

  return p.roles.has("editor")
    && d.ownerId === p.id
    && d.status === "draft";
}

// PEP: handler server buộc mọi yêu cầu PATCH phải đi qua kiểm tra.
async function updateDocumentHandler(req: RequestContext, res: ResponseContext) {
  const p = req.authenticatedPrincipal; // Không lấy userId/roles từ req.body.
  const document = await repository.findDocument(req.params.documentId);

  // Che giấu sự tồn tại của tài liệu ngoài phạm vi tenant.
  if (!document || document.tenantId !== p.tenantId) {
    return res.sendStatus(404);
  }
  if (!canUpdateDocument(p, document)) {
    await auditAccess(p, "document:update", document.id, "deny");
    return res.sendStatus(403);
  }

  const patch = validateAndPickEditableFields(req.body); // Chỉ title, description...

  // Phần ghi phải kiểm tra lại version và điều kiện chính sách trong
  // một thao tác/transaction, tránh tài nguyên đổi trạng thái giữa
  // lúc kiểm tra và lúc cập nhật (time-of-check/time-of-use).
  const updated = await repository.updateDocumentWithGuards({
    documentId: document.id,
    tenantId: p.tenantId,
    expectedVersion: document.version,
    actorId: p.id,
    canActAsTenantAdmin: p.roles.has("tenant_admin"),
    patch,
  });
  if (!updated) return res.sendStatus(409); // Ví dụ: version/điều kiện đã đổi.

  await auditAccess(p, "document:update", document.id, "permit");
  return res.sendStatus(204);
}
```

Ý nghĩa của ví dụ:

- `canUpdateDocument` là **quyết định authorization**. Hàm này thuần dữ liệu, dễ kiểm thử theo bảng chính sách.
- `updateDocumentHandler` là **điểm thực thi access control**. Nó từ chối yêu cầu không có quyền trước khi ghi dữ liệu.
- Việc tải tài liệu từ backend giúp kiểm tra đúng `ownerId`, `status` và `tenantId` của **đối tượng được yêu cầu**, thay vì tin giá trị trong request.
- `updateDocumentWithGuards` cần giữ nguyên các ràng buộc tenant, owner, status và version khi thực hiện cập nhật; lời gọi trong ví dụ chưa phải bản cài đặt hoàn chỉnh. Nếu cập nhật quyền/role diễn ra đồng thời, hệ thống còn phải xác định cách xử lý hiệu lực thu hồi quyền trong transaction hoặc theo phiên bản chính sách.
- `validateAndPickEditableFields` ngăn client tự thay `ownerId`, `tenantId`, `status` hoặc các trường nhạy cảm qua kỹ thuật *mass assignment*.

Một điểm cần phân biệt: **`403 Forbidden` hay `404 Not Found` là cách biểu đạt kết quả ra HTTP**, còn tính an toàn phụ thuộc vào việc dữ liệu hoặc thao tác có thực sự bị chặn không. `401 Unauthorized` thường dùng khi chưa có thông tin xác thực hợp lệ; `403` khi đã xác định chủ thể nhưng không có quyền; `404` có thể dùng để không tiết lộ tài nguyên ngoài phạm vi truy cập. Phản hồi nên nhất quán và tránh rò rỉ thông tin về đối tượng ngoài tenant.

## 6. Những khoảng hở thường gặp giữa authorization và access control

### 6.1. Chỉ ẩn nút ở giao diện

Frontend ẩn nút “Xóa” với `viewer`, nhưng `DELETE /api/documents/:id` không kiểm tra role. Người dùng gọi HTTP trực tiếp vẫn xóa được. **Giao diện chỉ giúp trải nghiệm người dùng; điểm thực thi phải nằm ở phía đáng tin cậy**, thông thường là backend. Có thể bổ sung phòng thủ ở tầng cơ sở dữ liệu.

### 6.2. Chỉ kiểm tra quyền ở cấp chức năng, bỏ qua đối tượng

Middleware xác nhận người dùng có quyền `document:read`, rồi trả bất kỳ tài liệu nào theo ID. Kẻ tấn công thay `doc-42` thành `doc-43` và đọc tài liệu của người khác. Đây là kiểu lỗi **Broken Object Level Authorization (BOLA)**, thường được gọi là IDOR trong nhiều ngữ cảnh. Muốn ngăn, phải ràng buộc quyền với **từng tài nguyên cụ thể**.

### 6.3. Quên kiểm tra phạm vi tenant

Admin tenant A gọi API với ID tài liệu tenant B. Nếu handler chỉ kiểm tra `isAdmin`, thao tác vẫn được phép dù tài liệu ngoài phạm vi. Phải đặt điều kiện tenant tại mọi đường truy cập, kể cả danh sách, xuất dữ liệu, truy vấn hàng loạt, tác vụ nền và API nội bộ. Database row-level security có thể tăng khả năng phòng vệ, nhưng vẫn cần cấu hình và kiểm thử đúng.

### 6.4. PDP trả `Deny` nhưng kết quả không được sử dụng

Ví dụ một handler gọi `authorize(...)` chỉ để ghi log, sau đó luôn chạy lệnh cập nhật. Quyết định chính sách có mặt trong mã nhưng **không tạo thành rào chắn**. Mọi đường thực hiện thao tác nhạy cảm phải kiểm tra quyết định tại điểm không thể bỏ qua.

### 6.5. Dữ liệu hoặc chính sách đã thay đổi sau khi kiểm tra

Tại thời điểm kiểm tra, tài liệu là `draft`, nhưng trước lúc ghi, người khác đã chuyển sang `published`. Nếu cập nhật vẫn thành công mà không kiểm tra lại điều kiện/version, chính sách có thể bị vượt qua. Dùng transaction, điều kiện `WHERE` có guard, optimistic locking hoặc cơ chế tương đương. Các hệ thống có cache quyền cũng phải tính đến việc thu hồi quyền và làm mới dữ liệu.

### 6.6. Nhận thuộc tính cấp quyền từ client

Ví dụ client gửi `{"role":"tenant_admin","tenantId":"B"}` rồi backend dùng trực tiếp để quyết định. Client được quyền **yêu cầu** hành động, không được tự chứng nhận vai trò, tenant membership, owner hoặc trạng thái tài nguyên. Các giá trị đó cần được xác minh từ session/token hợp lệ và nguồn dữ liệu server đáng tin cậy.

### 6.7. Áp dụng không nhất quán giữa nhiều giao diện

REST API có chặn truy cập nhưng GraphQL resolver, endpoint export, upload, WebSocket, job xử lý hàng loạt hoặc truy vấn nội bộ lại bỏ qua. Nên tập trung logic cấp quyền vào những dịch vụ/hàm có thể tái sử dụng, quy định rõ PEP ở mỗi đường vào và bổ sung kiểm tra ở tầng dữ liệu khi phù hợp.

## 7. Thiết kế chính sách để dễ vận hành và kiểm toán

Một hệ thống access control đáng tin cần thêm các nguyên tắc quản trị:

**Quyền tối thiểu (least privilege).** Chỉ cấp quyền cần thiết cho nhiệm vụ. `viewer` không tự động được sửa, và `tenant_admin` không tự động là global admin.

**Mặc định từ chối (deny by default).** Khi thiếu quyền, thiếu thuộc tính, không khớp chính sách hoặc policy engine gặp lỗi, hệ thống không nên vô tình cấp quyền. Những luồng cần “step-up authentication” phải được biểu diễn và thực thi rõ, không âm thầm cho phép.

**Một nguồn quy tắc có thể kiểm chứng.** Cần biết chính sách nào được áp dụng cho hành động nào, ai phê duyệt/sửa chính sách, phiên bản đang dùng, thời điểm có hiệu lực và cách thu hồi quyền. Tránh tản mát những điều kiện quyền mâu thuẫn ở nhiều endpoint.

**Kiểm toán đủ ngữ cảnh, bảo vệ dữ liệu nhạy cảm.** Với thao tác quan trọng, có thể ghi `actorId`, `tenantId`, `action`, loại/ID tài nguyên, `decision`, lý do/mã chính sách, phiên bản chính sách, timestamp và request/trace ID. Không ghi token, mật khẩu hoặc nội dung tài liệu nhạy cảm vào log. Audit log cần được kiểm soát quyền xem và chống sửa đổi trái phép.

**Phòng thủ nhiều lớp.** Kiểm tra tại ứng dụng là bắt buộc cho nghiệp vụ, có thể kết hợp ràng buộc SQL, row-level security, giới hạn quyền service account, và kiểm soát truy cập hạ tầng. Mỗi lớp cần nhất quán về tenant và hành động.

## 8. Kiểm thử: chứng minh cả quyết định và thực thi

Với chính sách ở phần 4, lập bảng các trường hợp sau. Đặt giả thiết tất cả chủ thể đã được xác thực và danh sách role được lấy đúng từ backend.

| Chủ thể | Tài liệu | Hành động | Quyết định mong đợi |
| --- | --- | --- | --- |
| `editor` tenant A | Tài liệu tenant A, chính mình sở hữu, `draft` | `update` | `Permit` |
| `editor` tenant A | Tài liệu tenant A, chính mình sở hữu, `published` | `update` | `Deny` |
| `editor` tenant A | Tài liệu tenant A, người khác sở hữu, `draft` | `update` | `Deny` |
| `viewer` tenant A | Tài liệu tenant A, chính mình sở hữu, `draft` | `update` | `Deny` |
| `tenant_admin` tenant A | Tài liệu tenant A, người khác sở hữu, `published` | `update` | `Permit` |
| `tenant_admin` tenant A | Tài liệu tenant B, bất kỳ owner/trạng thái | `update` | `Deny` |
| Người dùng đã mất membership tenant A | Tài liệu tenant A | `update` | `Deny` |

Kiểm thử nên có **hai cấp**:

1. **Unit test cho authorization/PDP:** gọi trực tiếp `canUpdateDocument` hoặc policy engine với nhiều kết hợp subject–action–resource–context; kiểm tra `Permit`, `Deny`, trạng thái thiếu dữ liệu và quy tắc ưu tiên.
2. **Integration/API test cho access control/PEP:** gửi yêu cầu thật đến endpoint, kể cả khi sửa ID, tenant ID, role trong body/header hoặc gọi không qua giao diện. Xác nhận phản hồi thích hợp, **không có bản ghi nào bị xem/sửa/xóa trái quyền**, không có tác dụng phụ, và audit được ghi đúng ở nơi cần thiết.

Ví dụ hai kiểm thử cho cùng một tình huống:

```text
Unit test:
  canUpdateDocument(editorA, documentOfTenantB) == false

API test:
  PATCH /api/documents/<id-cua-tenant-B> với session editorA
  -> yêu cầu bị từ chối hoặc tài nguyên bị che giấu
  -> đọc lại database: dữ liệu tenant B không thay đổi
```

Nếu chỉ unit test ra `false`, ta chưa biết endpoint có gọi hàm này hay không. Nếu chỉ kiểm tra status HTTP, ta chưa chứng minh thao tác không gây tác dụng phụ. **Phải kiểm tra cả quyết định lẫn kết quả thực tế**.

Ngoài các trường hợp trên, nên kiểm thử truy cập đồng thời khi tài nguyên đổi trạng thái, quyền bị thu hồi, lối vào qua endpoint phụ, truy vấn nhiều tài nguyên, và lỗi không liên lạc được policy engine. Với list/export, cần xác minh **toàn bộ tập kết quả** đều nằm trong phạm vi được phép, không chỉ kiểm tra một ID.

## 9. Tự đánh giá qua ba tình huống

**Tình huống A:** Giao diện đã ẩn nút “Xuất dữ liệu” với `viewer`, nhưng API export vẫn trả danh sách học viên. Đây là lỗi ở đâu? Ở **access control/enforcement**: kiểm tra UI không bảo vệ endpoint server. Cần đặt PEP trên API export và lọc dữ liệu theo quyền thật.

**Tình huống B:** API gọi đầy đủ hàm `authorize`, nhận `Permit` cho một `tenant_admin` A khi sửa hồ sơ thuộc tenant B. Đây là lỗi ở đâu? Quyết định **authorization/policy** sai: thiếu phạm vi tenant, hoặc nguồn thuộc tính tenant không tin cậy. PEP có thể đang thực thi chính xác một quyết định sai.

**Tình huống C:** Người dùng có role `editor`, đã xác thực, nhưng không sở hữu bản nháp muốn sửa. `401`, `403` hay `404`? Nếu danh tính hợp lệ, nguyên nhân là **không đủ quyền** (`403`). Hệ thống có thể chọn `404` để tránh tiết lộ sự tồn tại của tài nguyên ngoài phạm vi. Dù mã trả về là gì, backend đều phải chặn việc sửa.

## Kết luận

**Authentication** xác định chủ thể; **authorization** quyết định chủ thể ấy được làm gì với tài nguyên nào, trong điều kiện nào; **access control** đưa chính sách và quyết định vào các điểm kiểm soát thực tế. RBAC, ABAC, ACL, quan hệ sở hữu và ranh giới tenant giúp biểu diễn quyền, nhưng chỉ an toàn khi backend áp dụng chúng ở mọi đường truy cập và kiểm thử được rằng thao tác trái phép không thể xảy ra.

Khi xem xét một tính năng mới, hãy luôn hỏi đủ bốn câu: **Ai thực hiện? Làm hành động gì? Trên đối tượng nào? Trong ngữ cảnh nào?** Sau đó hỏi thêm câu quyết định: **Chỗ nào trên server buộc quyết định ấy phải được thực thi?**
