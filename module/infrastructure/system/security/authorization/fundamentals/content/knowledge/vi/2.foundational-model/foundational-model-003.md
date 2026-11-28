# Resource (tài nguyên) trong mô hình authorization

Trong hệ thống phân quyền, **resource (tài nguyên)** là **đối tượng mà một chủ thể muốn thực hiện hành động lên đó**. Resource có thể là một bản ghi, tệp, dự án, tổ chức, chức năng nghiệp vụ hoặc một tập dữ liệu. Khi người dùng gửi yêu cầu “xem tài liệu D-101”, hệ thống không chỉ cần biết người đó là ai và có quyền đọc nói chung hay không, mà còn phải trả lời: **tài liệu D-101 cụ thể có nằm trong phạm vi người đó được đọc không?**

Resource là một trong bốn yếu tố cốt lõi của authorization: **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. Xác thực (authentication) chỉ thiết lập danh tính; quyết định cấp quyền cần biết **đối tượng đích** và các ràng buộc của đối tượng đó. Bài học này tập trung vào cách định nghĩa, nhận diện, mô hình hóa và bảo vệ resource để triển khai RBAC, ABAC, phân quyền cấp đối tượng, cách ly tenant và kiểm toán ở phía server.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích resource là gì và phân biệt **resource type**, **resource instance**, **resource collection** với địa chỉ API.
2. Xác định những thuộc tính của resource quan trọng cho quyết định cấp quyền: ID, tenant, owner, trạng thái, quan hệ và mức độ nhạy cảm.
3. Thiết kế phạm vi quyền theo đối tượng, tenant và cây tài nguyên; nhận biết lúc nào quyền có thể hoặc không thể kế thừa.
4. Diễn giải cách RBAC, ABAC và kiểm soát theo quan hệ sử dụng dữ liệu resource.
5. Triển khai truy xuất và kiểm tra resource ở server theo nguyên tắc **deny by default**, đồng thời giảm rủi ro IDOR/BOLA và rò rỉ qua API danh sách.
6. Lập ma trận kiểm thử các hành động truy cập hợp lệ, vượt quyền ngang cấp, vượt quyền dọc và truy cập chéo tenant.

## 2. Resource là gì?

Xét nền tảng quản lý công việc có nhiều doanh nghiệp sử dụng chung. Ta có các loại tài nguyên:

| Resource type (loại) | Resource instance (đối tượng cụ thể) | Hành động có thể được kiểm soát |
|---|---|---|
| Organization/Tenant | Tổ chức T-ALPHA | Xem cấu hình, mời thành viên, quản lý vai trò |
| Project | Dự án P-10 thuộc T-ALPHA | Xem, sửa, lưu trữ, thêm thành viên |
| Document | Tài liệu D-101 thuộc P-10 | Đọc, chỉnh sửa, tải xuống, chia sẻ, xóa |
| Invoice | Hóa đơn I-500 thuộc T-ALPHA | Xem, phát hành, hủy, xuất PDF |
| User profile | Hồ sơ U-25 | Đọc, sửa, ẩn trường nhạy cảm |
| Report collection | Danh sách báo cáo thuộc một tenant | Liệt kê, lọc, xuất dữ liệu |

Một resource là **thứ phải được bảo vệ theo chính sách của hệ thống**. Nó không nhất thiết tương ứng với một bảng dữ liệu: thao tác “xuất toàn bộ báo cáo của tenant” cũng cần một quyết định quyền dù kết quả được tổng hợp từ nhiều bảng.

Cần phân biệt ba mức:

- **Resource type:** lớp đối tượng, như Document. Thường dùng để đặt tên quyền dạng **document:read**.
- **Resource instance:** đối tượng xác định, như Document D-101. Đây là nơi kiểm tra owner, tenant, trạng thái, danh sách người được chia sẻ và các ràng buộc cụ thể.
- **Resource collection:** tập đối tượng, như “mọi tài liệu tôi được xem”. Quyền liệt kê cần được thực hiện cùng **lọc dữ liệu**, không tự suy ra quyền xem tất cả phần tử.

**Ví dụ:** An có quyền **document:read:own** (đọc tài liệu mình sở hữu). Điều đó không có nghĩa An được đọc mọi Document; quyết định trên D-101 chỉ là **allow** nếu D-101 thực sự thuộc phạm vi của An và thỏa các điều kiện khác.

### Resource không đồng nhất với URL

Đường dẫn **GET /api/documents/D-101** là một cách **tham chiếu** resource qua API. Resource cần được cấp quyền là **tài liệu D-101**, không phải bản thân chuỗi URL.

Một tài liệu có thể được truy cập qua nhiều đường dẫn:

- API chi tiết: **GET /api/documents/D-101**.
- API theo dự án: **GET /api/projects/P-10/documents/D-101**.
- Truy vấn GraphQL lấy node hoặc trường liên kết.
- Tác vụ nền xuất PDF hoặc gửi thông báo có đính kèm tài liệu.

Nếu chỉ bảo vệ một đường dẫn, đường truy cập còn lại có thể bỏ qua kiểm soát. Vì vậy, nguyên tắc là **mọi đường có thể đọc hoặc thay đổi cùng resource phải chịu cùng chính sách phù hợp**, thường được gom vào service/policy dùng chung.

## 3. Resource trong bộ bốn subject – action – resource – context

Có thể biểu diễn yêu cầu phân quyền bằng công thức:

**Permit(subject, action, resource, context) → Allow hoặc Deny**

Ví dụ về một lần yêu cầu:

| Thành phần | Giá trị | Nguồn đáng tin cậy nên dùng |
|---|---|---|
| Subject | User U-17, thành viên tenant T-ALPHA, có quyền document:read:own | Principal đã được server xác thực; quyền/membership được server xác minh |
| Action | document:read | Thao tác server đã xác định từ API/use case |
| Resource | Document D-101, ownerId=U-17, tenantId=T-ALPHA | Dữ liệu lấy từ kho lưu trữ đáng tin cậy |
| Context | Tenant làm việc T-ALPHA; tài liệu chưa bị khóa; thời điểm truy cập | Ngữ cảnh server kiểm soát hoặc đã xác minh |

Chính sách đọc của người sở hữu có thể diễn đạt:

> Cho phép khi subject có quyền đọc tài liệu của mình, subject và resource thuộc cùng tenant, và resource.ownerId bằng subject.userId. Nếu không đáp ứng đủ điều kiện thì từ chối.

Một thay đổi nhỏ trong resource sẽ làm quyết định khác đi:

- Thay **resource.ownerId** từ U-17 sang U-29 → U-17 không còn đạt điều kiện “own”.
- Thay **resource.tenantId** sang T-BETA → một người quản trị T-ALPHA vẫn không được mặc nhiên truy cập.
- Thay **resource.status** sang trạng thái “locked” → hành động sửa có thể bị chặn dù người dùng vẫn có quyền đọc.

Do đó, **role và permission không phải là toàn bộ quyết định**. Policy phải xét resource đích và dữ liệu liên quan đến resource.

## 4. Định danh và ranh giới của một resource

Để triển khai quyền cấp đối tượng, cần thiết kế resource đủ rõ về các thành phần sau.

### 4.1. Resource ID: biết chính xác đối tượng nào đang được yêu cầu

Mỗi đối tượng nên có định danh ổn định trong phạm vi quy định, chẳng hạn **D-101** hoặc UUID. Định danh có thể chỉ duy nhất trong một tenant, khi đó khóa logic có thể là cặp **(tenantId, documentId)**.

ID là **đầu vào để tìm đối tượng**, không phải **bằng chứng về quyền truy cập**. Đổi ID từ D-101 sang D-102 trong URL không được giúp người dùng xem tài liệu của người khác. UUID khó đoán không thay thế kiểm tra quyền.

Khi một endpoint nhận nhiều ID (ví dụ thao tác hàng loạt), cần kiểm tra **toàn bộ tập resource**; chỉ kiểm tra ID đầu tiên hoặc kiểm tra quyền chung ở endpoint là chưa đủ.

### 4.2. Tenant ID: biên cách ly giữa tổ chức/khách hàng

Trong ứng dụng multi-tenant, **tenantId** chỉ rõ resource thuộc không gian dữ liệu nào. Một user có vai trò Admin trong T-ALPHA thường chỉ có đặc quyền **trong T-ALPHA**; không tự động có quyền với D-900 của T-BETA.

Tenant đang hoạt động do client đề xuất phải được **server xác minh** qua membership hoặc cơ chế ủy quyền thích hợp. Không coi header **X-Tenant-ID**, request body hoặc query parameter do client gửi là cơ sở đủ để cấp quyền.

Nếu một resource được chia sẻ xuyên tenant theo nghiệp vụ, hãy thiết kế cơ chế chia sẻ và quyền riêng, có audit, thay vì bỏ hẳn điều kiện cách ly tenant.

### 4.3. Owner và quan hệ với subject

Thuộc tính **ownerId** giúp diễn đạt quy tắc “chỉ chủ sở hữu được sửa”. Tuy nhiên “owner” không phải lúc nào cũng là người tạo ra resource: quyền sở hữu có thể được chuyển giao, còn createdBy chỉ là thông tin lịch sử.

Ngoài owner, quyền có thể dựa vào các quan hệ:

- User là thành viên dự án chứa tài liệu.
- User được chia sẻ quyền đọc hoặc chỉnh sửa tài liệu.
- User quản lý một nhóm được phép phê duyệt hóa đơn.
- Service account được ủy quyền chạy quy trình trên resource cụ thể.

Tất cả quan hệ này cần được quản lý tại nguồn tin cậy và kiểm tra tại thời điểm phù hợp, tránh lấy danh sách người được phép từ payload do người gọi tự cung cấp.

### 4.4. Trạng thái và thuộc tính nghiệp vụ

Tài nguyên có thể mang các thuộc tính như **status, classification, departmentId, createdAt, visibility**. Chính sách dựa trên các thuộc tính này là một hình thức ABAC.

Ví dụ: Người chỉnh sửa chỉ được cập nhật tài liệu khi **status=draft**. Khi status chuyển thành **approved**, cùng chủ thể có thể chỉ được đọc. Tương tự, dữ liệu phân loại “confidential” có thể yêu cầu thêm quyền hoặc điều kiện trước khi tải xuống.

Cần phân biệt thuộc tính **dùng để cấp quyền** với thuộc tính **có thể sửa bởi client**. Nếu client tự gửi status=draft để qua kiểm tra, chính sách có thể bị qua mặt. Khi xử lý cập nhật, server phải sử dụng trạng thái đáng tin cậy, bảo vệ các trường như ownerId/tenantId và kiểm tra lại điều kiện trước khi ghi.

## 5. Resource có thể tạo thành cây hoặc đồ thị

Trong hệ thống thực tế, tài nguyên thường có quan hệ phân cấp:

~~~mermaid
flowchart TD
    T["Tenant T-ALPHA"] --> P["Project P-10"]
    P --> D1["Document D-101"]
    P --> D2["Document D-102"]
    T --> B["Billing"]
    B --> I["Invoice I-500"]
~~~

Cây này giúp trả lời: tài liệu thuộc dự án nào, dự án thuộc tenant nào, quyền ở cấp cha có tác động đến cấp con hay không.

**Không mặc định quyền trên cha được kế thừa xuống tất cả con.** Quy tắc kế thừa phải được mô tả rõ cho từng loại hành động. Ví dụ:

| Quyền ở cấp cha | Có thể ảnh hưởng cấp con như thế nào? | Điều phải xác định |
|---|---|---|
| project:read | Có thể cho phép thấy thông tin tổng quan dự án | Có tự cho đọc mọi tài liệu, kể cả tài liệu riêng tư, không? |
| project:manage_members | Cho phép thay đổi thành viên dự án | Có tự cho xem nội dung mật của thành viên khác không? |
| tenant:billing_admin | Có thể quản lý hóa đơn trong tenant | Có cho truy cập tài liệu dự án không? Thường là không |
| tenant:admin | Có thể bao gồm quyền quản trị một số resource | Phạm vi, ngoại lệ và dữ liệu nhạy cảm cần được ghi rõ |

Nếu chính sách quy định thành viên Project P-10 được xem tài liệu D-101, việc kiểm tra cần xác minh **D-101 thực sự thuộc P-10**. Đường dẫn **/projects/P-10/documents/D-101** do client cung cấp không chứng minh quan hệ cha–con; server phải đối chiếu dữ liệu thật.

Với tài nguyên có nhiều cha hoặc liên kết chia sẻ, cấu trúc trở thành **đồ thị quan hệ** thay vì một cây. Khi đó, mô hình phân quyền theo quan hệ (thường gọi ReBAC) có thể phù hợp hơn việc chỉ xét một ownerId.

## 6. Thiết kế mức độ chi tiết của resource

Chọn sai mức độ chi tiết sẽ tạo lỗ hổng hoặc làm chính sách quá khó quản lý.

| Mức kiểm soát | Câu hỏi cần giải quyết | Rủi ro khi bỏ qua |
|---|---|---|
| **Chức năng/API** | Subject được thực hiện action DELETE không? | User chỉ có quyền đọc gọi được endpoint xóa (BFLA) |
| **Loại resource** | Subject có quyền document:read không? | Quyền chung bị diễn giải thành toàn quyền trên mọi document |
| **Đối tượng cụ thể** | Subject được đọc Document D-101 không? | Đổi ID xem bản ghi người khác (IDOR/BOLA) |
| **Tập đối tượng** | Những document nào được xuất hiện trong danh sách/tổng hợp? | API list, search, export làm lộ đối tượng ngoài phạm vi |
| **Trường dữ liệu** | Subject được thấy ownerEmail, salary, secretNotes không? | Trả về toàn object dù quyền chỉ cho phép xem dữ liệu cơ bản |
| **Quan hệ/tenant** | Resource ở tenant và dự án nào? | Quyền của tenant này tác động nhầm sang tenant khác |

**Trường dữ liệu có thể cần quyền riêng.** Ví dụ, một user được đọc thông tin khách hàng nhưng không được đọc số định danh hoặc lịch sử thanh toán. Trong trường hợp đó, kiểm tra **customer:read** chưa đủ; phần trả dữ liệu phải áp dụng chính sách theo trường hoặc trả DTO đã lọc.

**Hành động tổng hợp cũng cần quyền.** Tính tổng doanh thu, đếm số tài liệu hay xuất CSV có thể tiết lộ thông tin dù API không trả chi tiết từng resource. Phạm vi truy vấn và kết quả tổng hợp phải tuân thủ chính sách đã xác định.

## 7. RBAC, ABAC và quyền cấp đối tượng sử dụng resource thế nào?

Ba kiểu kiểm soát có thể kết hợp trên cùng một yêu cầu:

| Mô hình | Căn cứ chính | Ví dụ với Document D-101 |
|---|---|---|
| **RBAC (Role-Based Access Control)** | Vai trò và permission được gán | Editor có permission document:edit |
| **ABAC (Attribute-Based Access Control)** | Thuộc tính subject, resource, action, environment | Chỉ sửa nếu tài liệu status=draft và thuộc phòng ban được phép |
| **Quan hệ/quyền cấp đối tượng** | Mối quan hệ với chính resource | Chỉ owner hoặc người có quyền edit được chia sẻ mới được sửa |

Một policy có thể kết hợp:

**Allow edit(D) nếu:**

1. Subject đã được xác thực và thuộc tenant chứa D.
2. Subject có permission **document:edit:own** và là owner của D, **hoặc** có permission **document:edit:tenant** trong tenant đó.
3. D đang ở trạng thái **draft**, không bị khóa.
4. Không có quy tắc chặn ưu tiên khác đối với D.

Ví dụ, một Editor ở T-ALPHA không được sửa tài liệu của T-BETA; một Editor có quyền sửa “own” cũng không được sửa tài liệu của đồng nghiệp. Người có quyền chỉnh sửa không mặc nhiên có quyền **share**, **approve** hoặc **delete**; đó là các action khác, có thể có policy riêng.

Với các quy tắc ngoại lệ, cần quy định rõ **thứ tự ưu tiên**. Một thiết kế thường gặp là **deny by default** và từ chối khi điều kiện bắt buộc không thỏa. Nếu tồn tại quyền chặn tường minh (explicit deny), cách nó tương tác với các quyền allow cũng phải được đặc tả thống nhất.

## 8. Thực thi quyền trên resource tại server

Quy trình tổng quát cho yêu cầu đọc tài liệu riêng tư:

~~~mermaid
flowchart TD
    A["Yêu cầu GET /documents/:id"] --> B{"Authentication hợp lệ?"}
    B -- "Không" --> C["401: yêu cầu xác thực"]
    B -- "Có" --> D["Xác định principal, tenant, action"]
    D --> E["Truy vấn resource trong tenant đã xác minh"]
    E --> F{"Resource tồn tại trong phạm vi?"}
    F -- "Không" --> G["404: không tìm thấy"]
    F -- "Có" --> H{"Policy cho phép đọc resource này?"}
    H -- "Không" --> I["403: từ chối"]
    H -- "Có" --> J["Lọc trường dữ liệu theo quyền"]
    J --> K["Trả dữ liệu và ghi audit phù hợp"]
~~~

Sơ đồ minh họa một chính sách phản hồi phổ biến. Một số hệ thống trả 404 thay cho 403 để che sự tồn tại của resource không được phép truy cập. Hãy áp dụng nhất quán theo thiết kế API; **không để mã lỗi hoặc nội dung lỗi tiết lộ dữ liệu ngoài phạm vi**.

### 8.1. Ví dụ TypeScript: lấy resource rồi đánh giá policy

Giả sử middleware xác thực đã kiểm tra session/token, xác minh membership tenant đang hoạt động và tạo **req.principal** từ dữ liệu đáng tin cậy. Repository trả về resource theo khóa ID + tenant; ví dụ dưới đây tập trung vào quyết định quyền.

~~~ts
type Permission =
  | "document:read:own"
  | "document:read:shared"
  | "document:read:tenant";

type Principal = {
  userId: string;
  activeTenantId: string; // Đã được server xác minh membership
  permissions: ReadonlySet<Permission>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedReaderIds: readonly string[];
  status: "draft" | "approved" | "archived";
  title: string;
  body: string;
};

function canReadDocument(subject: Principal, doc: Document): boolean {
  // Không để permission ở tenant này được dùng cho tenant khác.
  if (subject.activeTenantId !== doc.tenantId) return false;

  const readTenant = subject.permissions.has("document:read:tenant");
  const readOwn =
    subject.permissions.has("document:read:own") &&
    subject.userId === doc.ownerId;
  const readShared =
    subject.permissions.has("document:read:shared") &&
    doc.sharedReaderIds.includes(subject.userId);

  return readTenant || readOwn || readShared;
}

app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.principal as Principal;

  // tenantId lấy từ principal đã xác minh, không lấy từ request.
  const doc = await documents.findByIdAndTenant(
    req.params.id,
    subject.activeTenantId
  );
  if (!doc) return res.sendStatus(404);
  if (!canReadDocument(subject, doc)) return res.sendStatus(403);

  // Chỉ trả các trường mà API và chính sách cho phép đọc.
  return res.status(200).json({
    id: doc.id,
    title: doc.title,
    body: doc.body,
    status: doc.status,
  });
});
~~~

Điều kiện quyền **document:read:tenant**, **document:read:own** và **document:read:shared** phải được gán theo chính sách riêng của hệ thống. Việc người dùng có ID trong sharedReaderIds chỉ cho phép đọc khi họ đồng thời có permission **document:read:shared** và cùng tenant trong mô hình này; mô hình chia sẻ liên tenant phải được thiết kế riêng.

**Những điểm cốt lõi của đoạn mã:**

- **Authentication** tạo principal tin cậy; nó không tự cho phép đọc mọi document.
- **Resource lookup** dùng tenant được xác minh, ngăn tìm kiếm tùy ý ngoài tenant; đối tượng không được tìm thấy trong phạm vi trả 404.
- **Policy** kiểm tra chính đối tượng vừa truy xuất. Có quyền đọc loại Document chưa đủ nếu subject không đáp ứng quan hệ owner/shared/tenant.
- **Response DTO** chỉ trả trường mong muốn; nếu một số trường nhạy cảm, bổ sung quyền theo trường trước khi đưa vào phản hồi.
- Với API tạo, sửa, xóa, duyệt hoặc chia sẻ, phải có các quyết định authorization **riêng cho từng action**.

### 8.2. Truy vấn danh sách phải lọc ngay từ nguồn dữ liệu

Một lỗi điển hình là endpoint chi tiết đã kiểm tra owner, nhưng endpoint **GET /documents** lại trả toàn bộ tài liệu của tenant. Quy tắc quyền phải áp dụng cho **mọi hàng** trong kết quả tìm kiếm.

Ví dụ SQL mang tính minh họa, với tham số được bind an toàn từ principal và chính sách server:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.title, d.status
FROM documents AS d
WHERE d.tenant_id = :active_tenant_id
  AND (
    :can_read_tenant = TRUE
    OR (:can_read_own = TRUE AND d.owner_id = :user_id)
    OR (
      :can_read_shared = TRUE
      AND EXISTS (
        SELECT 1
        FROM document_readers AS dr
        WHERE dr.document_id = d.id
          AND dr.tenant_id = d.tenant_id
          AND dr.user_id = :user_id
      )
    )
  );
~~~

Đảm bảo rằng phân trang, **COUNT**, tìm kiếm, export và thống kê áp dụng **cùng phạm vi**. Không phân trang trên toàn bộ bảng rồi mới lọc ở client: cách đó vừa rò rỉ dữ liệu vừa khiến số trang/kết quả không đúng. Khi một loại tài liệu có điều kiện bổ sung (ví dụ classification), thêm ràng buộc vào cả truy vấn lẫn chính sách chi tiết.

### 8.3. Cập nhật resource và thay đổi đồng thời

Với thao tác sửa, chỉ kiểm tra trên bản ghi đã tải rồi chờ một khoảng thời gian mới ghi có thể tạo lỗi **TOCTOU** (time-of-check to time-of-use). Trong thời gian đó, chủ sở hữu hoặc trạng thái tài liệu có thể thay đổi.

Một cách xử lý là thực thi cập nhật có điều kiện bên trong transaction:

~~~sql
UPDATE documents
SET title = :new_title, version = version + 1
WHERE id = :document_id
  AND tenant_id = :active_tenant_id
  AND owner_id = :user_id
  AND status = 'draft'
  AND version = :expected_version;
~~~

Câu lệnh trên chỉ minh họa policy **chủ sở hữu được sửa bản nháp**, với quyền chức năng sửa đã được server kiểm tra trước đó. Ứng dụng phải kiểm tra số hàng cập nhật; **0 hàng** có thể nghĩa là resource không tồn tại, không còn đủ quyền, trạng thái thay đổi hoặc xung đột phiên bản. Không tự động xem đó là thành công.

Nếu chính sách cho phép người có quyền quản trị sửa tài liệu không thuộc sở hữu của mình, cần một nhánh hoặc biểu thức quyền tương ứng có kiểm soát. Với thao tác nhiều bảng, dùng transaction và kiểm tra các điều kiện quan trọng trên dữ liệu hiện hành để tránh ghi một phần sau khi quyền đã thay đổi.

## 9. Các lỗi phổ biến khi mô hình hóa resource

### Lỗi 1: Coi biết ID là có quyền

~~~ts
// SAI: Đăng nhập thành công không chứng minh quyền với documentId.
app.get("/api/documents/:id", requireAuthentication, async (req, res) => {
  return res.json(await documents.findById(req.params.id));
});
~~~

Người dùng có thể đổi ID để truy cập tài liệu của người khác. Đây là một biểu hiện của **IDOR (Insecure Direct Object Reference)**, thường thuộc nhóm **BOLA (Broken Object Level Authorization)** trong bảo mật API. Dùng UUID khó đoán chỉ giảm khả năng đoán ID, không sửa được lỗ hổng chính sách.

### Lỗi 2: Tin tenant/owner do client tự truyền

~~~ts
// SAI: tenantId do client gửi không phải bằng chứng membership.
const doc = await documents.findByIdAndTenant(
  req.params.id,
  req.headers["x-tenant-id"]
);
~~~

Hãy xác định tenant đang hoạt động từ thông tin đã được server kiểm tra. Khi user thuộc nhiều tenant, việc chọn tenant phải đi kèm xác minh membership và quyền tương ứng.

### Lỗi 3: Chỉ kiểm tra quyền trên resource cha hoặc ở giao diện

Một user có quyền xem Project P-10 không nhất thiết được đọc Document D-101 nếu tài liệu này ở chế độ riêng tư. Tương tự, ẩn nút “Xóa” trên UI không chặn được request DELETE gửi trực tiếp. Quyền kế thừa phải có quy tắc rõ, và quyết định quyền phải được thực thi tại server trên đối tượng cần tác động.

### Lỗi 4: Bảo vệ chi tiết nhưng quên list, search, export, bulk action

API danh sách, kết quả tìm kiếm và báo cáo tổng hợp có thể trả thông tin từ resource ngoài phạm vi. API thao tác hàng loạt có thể vô tình kiểm tra một phần tử nhưng sửa cả tập. Mỗi đối tượng phải được xét theo chính sách; với bulk action, cần xác định trước hành vi **tất cả hoặc không gì** hay **thành công một phần**, cùng thông tin trả về an toàn.

### Lỗi 5: Kiểm tra quyền bằng thuộc tính cũ

Quyền có thể bị thu hồi, owner có thể được đổi, resource chuyển trạng thái hoặc thành viên rời tenant. Caching có thể tăng hiệu năng nhưng phải có chiến lược hết hạn và vô hiệu hóa phù hợp độ nhạy cảm. Với thay đổi quan trọng, cần đánh giá chính sách trên trạng thái mới nhất trước khi thực hiện tác động.

## 10. Chính sách resource cần được quản lý và kiểm toán ra sao?

Một định nghĩa resource hữu ích cho đội phát triển và bảo mật nên nêu rõ:

- **Resource type và ID:** tên đối tượng, khóa định danh, khả năng định danh trong từng tenant.
- **Ranh giới và quan hệ:** tenantId, parentId, owner, chia sẻ, vai trò trên dự án/nhóm.
- **Các action nhạy cảm:** read, create, update, delete, approve, share, export hoặc action đặc thù nghiệp vụ.
- **Policy áp dụng:** vai trò/permission cần có, điều kiện theo thuộc tính, các quy tắc kế thừa và ngoại lệ.
- **Nguồn dữ liệu đáng tin cậy:** thuộc tính nào tra từ DB hoặc policy service; thuộc tính nào có thể thay đổi và cách xác minh.
- **Hành vi khi từ chối:** status code, nội dung phản hồi và việc có che sự tồn tại của resource hay không.
- **Audit:** ai yêu cầu action gì trên loại resource/ID nào, tenant nào, thời điểm, kết quả allow/deny, phiên bản hoặc lý do policy.

Trong kiến trúc có phân tách, **PEP (Policy Enforcement Point)** là nơi thực thi chặn/cho phép (chẳng hạn service), còn **PDP (Policy Decision Point)** là nơi tính toán quyết định (hàm policy hoặc policy engine). Dù tách ra thành hệ thống riêng hay không, các điểm truy cập đến resource nên dùng cùng ngữ nghĩa quyền và cùng nguồn thuộc tính đáng tin cậy.

Ví dụ bản ghi audit tối giản:

~~~json
{
  "subjectId": "U-17",
  "action": "document:read",
  "resourceType": "Document",
  "resourceId": "D-102",
  "tenantId": "T-ALPHA",
  "decision": "DENY",
  "reason": "NOT_OWNER_OR_SHARED",
  "policyVersion": "v4"
}
~~~

Chỉ ghi dữ liệu cần thiết cho truy vết; **không log access token, mật khẩu hay nội dung nhạy cảm của resource**. Đối với hành động ghi, nên có dấu vết thay đổi và người thực hiện ở mức phù hợp.

## 11. Ma trận kiểm thử quyền trên resource

Giả sử:

- An (U-17) thuộc T-ALPHA, có **document:read:own** và **document:edit:own**.
- Bình (U-29) thuộc T-ALPHA, sở hữu D-102.
- Chi (U-80) thuộc T-BETA, sở hữu D-900.
- D-101 do An sở hữu, đang ở trạng thái draft; D-102 do Bình sở hữu; D-900 ở tenant khác.
- Admin T-ALPHA có quyền đọc mọi document trong T-ALPHA nhưng không có quyền toàn hệ thống.

| Ca kiểm thử | Hành động/Resource | Kỳ vọng |
|---|---|---|
| 1. Thiếu xác thực | Không có phiên, đọc D-101 | 401 với tài nguyên yêu cầu xác thực |
| 2. Đúng chủ | An đọc D-101 | Allow |
| 3. Khác owner | An đọc D-102 | Deny (ví dụ 403) |
| 4. Khác tenant | An đọc D-900 | Deny; có thể dùng 404 để che tồn tại |
| 5. Quyền admin có phạm vi | Admin T-ALPHA đọc D-102 | Allow |
| 6. Admin chéo tenant | Admin T-ALPHA đọc D-900 | Deny |
| 7. Quyền chia sẻ | An được chia sẻ D-102 nhưng không có quyền document:read:shared | Deny theo policy minh họa |
| 8. Đủ quyền chia sẻ | An có document:read:shared và được chia sẻ D-102 | Allow |
| 9. Đổi route cha | Truy cập D-900 qua /projects/P-10/documents/D-900 | Không được bỏ qua ranh giới thực tế của D-900 |
| 10. Chặn sửa theo trạng thái | An sửa D-101 sau khi chuyển sang approved | Deny |
| 11. Truy vấn danh sách | An list/search/export tài liệu | Chỉ xuất những resource được phép đọc; tổng số cũng trong phạm vi |
| 12. Thao tác hàng loạt | An gửi sửa cả D-101 và D-102 | Không được sửa D-102; hành vi partial/atomic đúng đặc tả |
| 13. Thay tenant ở request | Client tự đổi header tenantId=T-BETA | Không được chọn tenant nếu server chưa xác minh membership |
| 14. Quyền theo trường | An được đọc tài liệu nhưng không có quyền xem ghi chú nhạy cảm | Không trả trường nhạy cảm |
| 15. Đổi owner đồng thời | Owner D-101 đổi ngay trước khi An ghi dữ liệu | Không được ghi dựa trên owner cũ nếu policy yêu cầu owner hiện hành |
| 16. Nhiều đường truy cập | Đọc D-102 qua REST, GraphQL, export hoặc tác vụ nền | Quyết định tương đương theo cùng policy và principal phù hợp |

Khi viết test tự động, xây dựng các fixture có **ít nhất hai user cùng tenant, một user khác tenant, resource có owner khác nhau, các role/permission khác nhau và nhiều trạng thái resource**. Kiểm tra không chỉ mã HTTP mà cả **payload, số lượng bản ghi, dữ liệu log phù hợp và tác dụng phụ thực tế**.

Đặc biệt, request bị từ chối nhưng đã gây thay đổi DB hoặc đưa thông tin nhạy cảm vào dữ liệu trả về vẫn là lỗi authorization.

## 12. Bài tập tình huống

Một API trả kết quả **GET /api/projects/P-10/documents**. Server kiểm tra An là thành viên P-10 rồi lấy tất cả tài liệu có projectId=P-10. Trong số đó có D-101 công khai cho thành viên dự án, D-102 chỉ dành cho owner là Bình, và D-103 được đánh dấu confidential.

**Câu hỏi:**

1. Đâu là resource collection và đâu là các resource instance?
2. Vì sao chỉ kiểm tra quyền xem Project P-10 chưa chứng minh được quyền đọc cả D-101, D-102 và D-103?
3. API nên làm gì để tránh làm lộ D-102, D-103 qua danh sách, COUNT, tìm kiếm và export?
4. Nếu client gửi một projectId khác trên URL, backend cần xác minh quan hệ nào với từng document?
5. Nếu An có quyền đọc nội dung D-101 nhưng không có quyền xem trường secretNotes, phải áp dụng quyền ở mức nào?

**Gợi ý đáp án:**

1. Danh sách tài liệu thuộc P-10 là collection; mỗi D-101, D-102, D-103 là instance.
2. Quyền xem dự án có thể không đồng nghĩa quyền xem mọi tài liệu; chính sách riêng tư và phân loại của từng tài liệu vẫn có hiệu lực.
3. Áp dụng policy trên các tài liệu và lọc tại nguồn dữ liệu; mọi API list/search/count/export phải thống nhất phạm vi.
4. Xác minh document thực sự thuộc P-10 và P-10 thuộc tenant được phép truy cập; không tin ID ghép từ client.
5. Dùng kiểm soát ở mức trường/thuộc tính và DTO được lọc trước khi trả kết quả.

## Ghi nhớ

**Resource là đối tượng thực sự chịu tác động của action và phải được kiểm tra quyền theo đúng định danh, phạm vi và trạng thái hiện hành.** Cần mô hình hóa resource theo **loại, đối tượng, collection, quan hệ cha–con, tenant, owner và thuộc tính**; sau đó thực thi policy nhất quán ở server cho từng action, từng đường truy cập và từng tập kết quả. Một session hợp lệ, một vai trò chung, một URL đúng hay một ID khó đoán đều **không thay thế** quyết định authorization trên resource cụ thể.
