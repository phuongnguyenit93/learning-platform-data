# Clear abstraction là gì

Một nhóm phát triển xây dựng dịch vụ lưu tài liệu và đưa ra một hàm tiện ích tên là getFile(fileId). Hàm này rất dễ dùng: gọi một lần là nhận nội dung file. Nhưng hàm không nói rõ **ai đang yêu cầu**, file thuộc **tenant nào**, người gọi có **quyền đọc** hay không, dữ liệu được lấy từ kho riêng tư hay từ cache dùng chung, và điều gì xảy ra khi kiểm tra quyền bị lỗi. Khi nhóm khác tái sử dụng hàm trong API export, worker chạy nền hoặc plugin, mỗi nơi lại tự đoán những điều kiện an toàn cần có. Một đường thiếu kiểm tra có thể làm lộ tài liệu của khách hàng khác.

Vấn đề ở đây không chỉ là thiếu một lệnh if. Vấn đề là **abstraction (lớp trừu tượng) không bộc lộ đúng hợp đồng bảo mật**: nó làm cho thao tác nguy hiểm trông giống thao tác vô hại, che khuất những quyền được sử dụng và khuyến khích caller phụ thuộc vào những giả định chưa được chứng minh.

**Clear abstraction** trong thiết kế an toàn là cách mô hình hóa các thao tác, tài nguyên và ranh giới thông qua **giao diện có ý nghĩa rõ ràng, điều kiện sử dụng minh bạch và trách nhiệm bảo mật được xác định**. Bên sử dụng cần biết abstraction **đảm bảo điều gì, không đảm bảo điều gì, cần bằng chứng đầu vào nào, tạo side effect nào và xử lý lỗi ra sao**. Chi tiết triển khai có thể được giấu để dễ thay đổi, nhưng **những điều kiện an ninh quan trọng không được giấu đến mức người dùng API không thể sử dụng đúng**.

Bài học **“Clear abstraction là gì”**, thuộc chương **Clear abstractions** trong mô-đun **Secure Design Principles**, giúp nhận biết abstraction rõ và mơ hồ trong hệ thống bảo mật, thiết kế hợp đồng khó dùng sai, gắn ranh giới tin cậy với API, và kiểm tra các quyết định kiến trúc trước khi triển khai. Nội dung liên hệ với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, kiểm soát truy cập đầy đủ và giảm bề mặt tấn công.

## 1. Bắt đầu từ khái niệm abstraction

**Abstraction** là cách biểu diễn một năng lực thông qua một giao diện hoặc mô hình đơn giản hơn, trong khi ẩn đi những chi tiết không cần thiết đối với người sử dụng.

Ví dụ:

- Hàm lưu file ẩn đi chi tiết filesystem hay object storage.
- Repository ẩn câu lệnh SQL và chiến lược truy vấn.
- Authorization API ẩn cách kết hợp RBAC, ABAC và quan hệ sở hữu.
- Key management service ẩn cách lưu private key trong HSM/KMS.
- Queue abstraction ẩn transport, offset, retry và cơ chế giao message.
- Session abstraction ẩn chi tiết ký/xác minh token và lưu trạng thái phiên.

Trừu tượng hóa không phải việc xóa đi mọi chi tiết. Nó quyết định **chi tiết nào thuộc trách nhiệm của abstraction** và **thông tin nào là một phần của hợp đồng bắt buộc với caller**.

### 1.1. Khi nào một abstraction được xem là “clear”?

Một abstraction đủ rõ khi người sử dụng có thể trả lời:

1. **Năng lực:** thao tác này thực hiện chính xác hành động gì?
2. **Chủ thể:** hành động được thực hiện thay mặt ai hoặc dưới workload identity nào?
3. **Đối tượng:** những tài nguyên hoặc tenant nào nằm trong phạm vi?
4. **Điều kiện trước:** quyền, trạng thái, phiên bản hoặc bằng chứng gì phải có?
5. **Tác động:** dữ liệu nào được đọc, sửa, phát ra ngoài; side effect nào có thể xảy ra?
6. **Điều kiện sau:** trạng thái nào được bảo đảm sau thành công?
7. **Lỗi:** khi thiếu quyền, policy timeout hoặc trạng thái không rõ, hàm trả gì và có còn side effect không?
8. **Thời gian:** quyền/handle/decision có còn hiệu lực khi sử dụng lại, retry hoặc sau khi thu hồi không?
9. **Giới hạn:** abstraction không bảo đảm điều gì; caller cần kiểm tra thêm ở đâu?

**Không cần viết chín đoạn tài liệu cho mọi hàm nhỏ.** Nhưng với API có ảnh hưởng đến bí mật, tiền, quyền truy cập hoặc dữ liệu nhiều tenant, những câu hỏi này cần được thể hiện bằng tên gọi, kiểu dữ liệu, hợp đồng, cấu hình, chính sách và kiểm thử.

### 1.2. Rõ ràng khác với đơn giản bề ngoài

API có một tham số có thể dễ gọi nhưng **khó dùng đúng**:

~~~typescript
// Mơ hồ: Ai có quyền? Hàm đọc bằng tài khoản nào?
const bytes = await files.get(fileId);

// Rõ hơn về ý định nghiệp vụ và ngữ cảnh.
const result = await documents.readAuthorized({
  principal: verifiedPrincipal,
  documentId: fileId,
  action: "document.read"
});
~~~

Đoạn thứ hai chưa tự bảo đảm an toàn: đối tượng verifiedPrincipal phải được xây từ một nguồn đã xác minh và readAuthorized phải thực sự kiểm tra quyền. Nhưng **giao diện bộc lộ trách nhiệm** tốt hơn và cho phép test cụ thể.

## 2. Vì sao clear abstraction là nguyên tắc của secure design?

Trong bảo mật, lỗi thường xuất hiện ở **khoảng trống giữa điều người xây API giả định và điều người dùng API tin là đúng**.

Một số khoảng trống điển hình:

| Abstraction mơ hồ | Cách hiểu sai của caller | Hậu quả |
|---|---|---|
| getUser(id) | “User đã tồn tại thì được phép đọc.” | Truy cập thông tin user ngoài quyền. |
| storage.save(path, bytes) | “Path là chuỗi nên client tự chọn được.” | Ghi đè file hoặc vượt tenant. |
| auth.validate(token) | “Token có chữ ký đúng nghĩa là được gọi mọi API.” | Sai audience/scope hoặc bypass resource authorization. |
| queue.publish(event) | “Message ở topic nội bộ đã được duyệt.” | Consumer quyền cao bị dùng như confused deputy. |
| kms.sign(keyId, bytes) | “Ký bằng key hợp lệ đồng nghĩa nội dung được phép.” | Ký giao dịch không được phê duyệt. |
| cache.get(key) | “Cache chỉ tăng tốc, không ảnh hưởng quyền.” | ALLOW/response của người này bị dùng cho người khác. |
| plugin.execute(input) | “Plugin đã cài là đáng tin.” | Plugin chạm secret, mạng hoặc dữ liệu host. |
| retry(operation) | “Gọi lại luôn an toàn.” | Thực hiện trùng một side effect không idempotent. |

**Clear abstraction làm rõ khả năng của hệ thống và điểm kiểm soát**, để caller không thể hợp lý hóa một quyền chưa được kiểm chứng bằng tên hàm tiện dụng hoặc cấu hình mặc định.

### 2.1. Không biến chi tiết nội bộ thành điều kiện ngầm

Một hàm có tên authorizeInvoice() nhưng mặc định tenant từ biến global currentTenant là abstraction thiếu rõ ràng. Nếu thread hoặc connection pool tái sử dụng context sai, caller có thể dùng nhầm tenant mà không hề thấy ở chữ ký hàm.

Tương tự, một API trả ALLOW nhưng không chỉ rõ nó áp dụng cho read, export hay download có thể khiến worker dùng cùng quyết định cho hành động khác.

### 2.2. Rõ ràng giúp review trước khi triển khai

Trong design review, giao diện rõ giúp xác định:

- Ranh giới tin cậy nào được vượt qua?
- Điều gì do user hoặc producer không tin cậy điều khiển?
- Ai được sử dụng quyền kỹ thuật của service?
- Điểm nào ra quyết định phân quyền và điểm nào buộc thực thi?
- Có đường phụ bỏ qua contract không?
- Lỗi runtime/policy có biến thành quyền mới không?

Abstraction là **đơn vị thiết kế có thể kiểm tra**, chứ không chỉ là cách tổ chức code.

## 3. Những thuộc tính của một security abstraction tốt

### 3.1. Tên gọi thể hiện năng lực thật

Tên hàm nên giúp caller phân biệt:

- readPublicDocument() với readPrivateDocumentForUser().
- createExportRequest() với executeApprovedExport().
- verifyTokenSignature() với authenticateApiCaller().
- authorizeRefund() với submitApprovedRefund().
- issueScopedDownloadUrl() với getStorageUrl().
- encryptAtRest() với authorizeDecryptionForRequester().

Không nên lạm dụng tên dài hoặc thêm “secure” vào mọi function. **Tên gọi chỉ là tín hiệu đầu tiên**; mô tả và kiểm thử phải chứng minh semantics.

### 3.2. Phạm vi quyền được biểu diễn tường minh

Abstraction nên thể hiện action, resource, principal, tenant, version hoặc job theo phạm vi cần thiết. Dùng **opaque handle, typed context hoặc capability có phạm vi** khi phù hợp, nhưng không coi việc đặt tên kiểu là đã đủ kiểm soát.

### 3.3. Mặc định không cấp quyền thừa

Một client chỉ cần đọc file được chọn không nên có API liệt kê mọi bucket hoặc query DB tùy ý. Mặc định “không có quyền” khi chưa có policy; những capability đặc biệt phải được cấp có chủ đích.

### 3.4. Thất bại không mở đường thao tác rộng hơn

Nếu policy engine trả ERROR, abstraction không được tự chuyển sang ALLOW. Nếu không tìm được tenant metadata, không được dùng default tenant admin. Nếu không thể áp dụng mask trường bắt buộc, không được trả toàn bộ record.

### 3.5. Hợp đồng có thể kiểm thử

Một API tốt không chỉ nêu “có phân quyền”, mà định nghĩa những tình huống cụ thể: user A đọc file của tenant B → không có dữ liệu; token sai audience → bị từ chối; policy timeout → không có side effect; capability hết hạn → không còn được dùng.

### 3.6. Giới hạn bảo đảm được công khai

Ví dụ:

- KMS bảo vệ private key không đồng nghĩa mọi yêu cầu Sign đều được phép về nghiệp vụ.
- TLS bảo vệ kênh truyền không đồng nghĩa dữ liệu bên gửi là đúng.
- Container cô lập tiến trình ở một mức nhất định không đồng nghĩa tách IAM hoặc quyền data plane.
- Idempotency giảm lặp side effect, không thay authorization.
- Presigned URL thường là bearer capability và có giới hạn thu hồi theo thiết kế.

**Nói rõ điều abstraction không bảo đảm** ngăn người sử dụng gán cho nó khả năng chưa có.

## 4. Abstraction và trust boundary: điều gì được tin?

Hãy tưởng tượng ba tầng: client, API và database.

~~~mermaid
flowchart LR
    C["Client không tin cậy"] -->|"documentId + session"| API["Document API"]
    API -->|"verified identity / action"| AUTH["Authorization module"]
    API -->|"scoped query"| DB[("Document data")]
    API -->|"private object"| ST[("Object storage")]
    AUTH -->|"policy attributes"| META[("Trusted metadata")]
    C -. "Không trực tiếp được phép" .-> DB
    C -. "Không trực tiếp được phép" .-> ST
~~~

Điều cần thể hiện ở các ranh giới:

1. **Client → API:** documentId là input do client chọn, không phải quyền truy cập.
2. **Session → principal:** user identity phải được xác thực bằng cơ chế thích hợp.
3. **API → authorization:** principal, action và resource phải đúng operation đang xử lý.
4. **Authorization → metadata:** owner/tenant/state phải đến từ nguồn có thẩm quyền.
5. **API → data:** DB/storage truy cập trong scope đã cho phép, không dùng quyền rộng để bỏ qua authorization.
6. **Output → client:** chỉ dữ liệu/trường/định dạng thuộc phạm vi ALLOW được đưa ra ngoài.

Một abstraction rõ cần **đánh dấu hoặc thực thi những ranh giới này**, thay vì che chúng dưới getDocument() với quyền admin.

### 4.1. Tin về danh tính khác tin về quyền

Một workload identity được xác minh có thể chứng minh request đến từ report-worker-prod. Nhưng service đó vẫn có thể bị lỗi hoặc bị chiếm, gửi invoiceId sai tenant hoặc event sai trạng thái. Bên nhận cần kiểm tra action/resource/context tương ứng, không coi mọi caller nội bộ có quyền như nhau.

### 4.2. Tin một thuộc tính không có nghĩa tin toàn bộ message

Chữ ký của webhook có thể chứng minh payload được phát từ khóa của đối tác. Nó không chứng minh user của nền tảng đã phê duyệt chuyển tiền, hoặc giao dịch còn ở trạng thái phù hợp. Một API abstraction dùng tên verifyWebhook() nên ghi rõ nó **xác minh nguồn/tính toàn vẹn** chứ không phải **authorizeBusinessAction()**.

## 5. Hợp đồng an ninh: precondition, postcondition và invariant

Có thể hình dung security contract theo ba nhóm:

| Thành phần | Câu hỏi | Ví dụ khi đọc tài liệu |
|---|---|---|
| **Precondition** | Trước khi thực hiện, điều gì phải đúng? | Principal đã xác minh; file tồn tại; user có quyền document.read; tenant/owner khớp. |
| **Postcondition** | Khi thành công, điều gì được bảo đảm? | Chỉ trả nội dung file đúng ID và đúng phạm vi quyền; audit theo chính sách. |
| **Invariant** | Điều gì không bao giờ được vi phạm, kể cả khi lỗi/cạnh tranh? | User A không đọc nội dung file tenant B qua bất kỳ đường nào. |

### 5.1. Quyết định quyền không chỉ là boolean

Một decision có thể gồm effect, action, subject, resource, context, policyVersion và obligations. Ví dụ:

~~~json
{
  "effect": "ALLOW",
  "subjectId": "user-42",
  "action": "document.read",
  "resourceId": "doc-a-17",
  "tenantId": "tenant-a",
  "resourceVersion": 8,
  "constraints": {
    "allowedFields": ["title", "content"],
    "expiresAt": "2026-12-03T03:00:00Z"
  }
}
~~~

Đây chỉ là **một hợp đồng minh họa**, không phải đề nghị mọi API đều phải phát hành token ALLOW có thể chuyển tiếp. Nếu dùng decision như một capability độc lập, cần xác minh nguồn/tính toàn vẹn, audience, TTL, binding và thu hồi. Trong nhiều hệ thống, hợp đồng quyết định chỉ được truyền qua kênh nội bộ đã xác thực.

### 5.2. Invariant mạnh hơn lời hứa “đã có middleware”

“Có middleware authorization” chỉ là mô tả cấu trúc. “Mọi đường đọc nội dung tài liệu đều từ chối khi principal không có quyền đối với resource” là **bất biến có thể kiểm thử**. Test phải kiểm tra REST, GraphQL, export, worker, cache, storage và download path có liên quan.

## 6. Phân biệt abstraction với encapsulation và layering

Ba khái niệm liên hệ nhau nhưng không đồng nghĩa:

- **Abstraction:** mô tả năng lực và hợp đồng bằng giao diện dễ hiểu.
- **Encapsulation:** kiểm soát những gì bên ngoài nhìn thấy và có thể thao tác, thường bằng module/private state.
- **Layering:** tổ chức hệ thống thành các tầng trách nhiệm và đường gọi.

Ví dụ một SecureDocumentService có thể:

1. **Abstraction:** cung cấp readAuthorizedDocument(principal, documentId) với semantics rõ.
2. **Encapsulation:** không expose raw adminDb hoặc sharedBucket cho caller.
3. **Layering:** API → authorization → document repository → storage.

Nhưng tách module, đặt private field hoặc chia lớp **không tự tạo ranh giới bảo mật runtime**. Nếu plugin có quyền kết nối DB trực tiếp, nó có thể bypass service ngay cả khi code được “đóng gói đẹp”.

### 6.1. Thế nào là một lớp bảo vệ độc lập tương đối?

Nếu API và DB đều tin tenantId do client gửi, hai lớp dùng cùng một khẳng định không được chứng minh. Một thiết kế tốt có thể dùng:

- API xác thực user và kiểm tra quyền trên tài nguyên.
- Repository lấy metadata từ DB có thẩm quyền.
- DB role/RLS giới hạn phạm vi có thể truy vấn khi phù hợp.
- Object storage private và kiểm tra quyền tải riêng.
- Audit được bảo vệ khỏi quyền xóa của workload.

Nhiều lớp có ích khi **một lỗi không khiến tất cả cùng mở quyền**.

## 7. Abstraction bảo mật nên “khó dùng sai” như thế nào?

Một API có độ an toàn tốt không đòi người gọi nhớ một danh sách dài các bước tùy chọn trước mỗi lời gọi nguy hiểm. Một số kỹ thuật:

- **Đặt control gần thao tác có side effect:** không thể đọc/ghi secret nếu không qua operation có policy.
- **Ẩn capability mạnh không cần thiết:** caller dùng readDocument thay vì adminDb.query().
- **Dùng kiểu dữ liệu khác nhau cho input chưa xác minh và context đã xác minh.**
- **Bắt buộc action/resource cụ thể:** không có wildcard mặc định nếu không cần.
- **Từ chối các giá trị thiếu/không hỗ trợ:** không giả định empty tenant = all tenants.
- **Giảm trạng thái ngầm:** truyền context rõ theo request/job thay vì biến global.
- **Xác định semantics retry và timeout:** operation có thể đã thực hiện dù phản hồi bị mất.
- **Giữ output có phạm vi:** response masking, private object, TTL và quota theo policy.
- **Tách quyền đọc với quyền sửa/cấp/xóa:** method và identity khác khi tác động khác nhau.

### 7.1. Không nhầm type safety với security enforcement

Một kiểu tên VerifiedPrincipal giúp code dễ đọc và giảm nhầm lẫn. Tuy nhiên, trong ngôn ngữ cho phép ép kiểu, deserialize hoặc tạo object tùy ý, attacker có thể cung cấp dữ liệu giống kiểu. **Hàm xây verified context phải nằm trong trust boundary đã xác minh**, và bên nhận vẫn cần kiểm tra nguồn/kênh thích hợp.

### 7.2. Opaque handle và capability

Thay vì cho plugin nhận đường dẫn hoặc DB client, host có thể cấp opaque handle chỉ dùng để đọc file đã chọn. Nhưng nếu handle bị đoán/lộ, có hiệu lực vô thời hạn hoặc được dùng với mọi tài nguyên thì nó vẫn nguy hiểm. Hợp đồng cần ràng buộc action, resource, job, subject/audience, TTL và chính sách thu hồi.

## 8. Ví dụ 1: API đọc tài liệu trong SaaS nhiều tenant

Giả sử user A của tenant A được đọc tài liệu A-17 nhưng biết ID tài liệu B-93 thuộc tenant B.

### 8.1. Thiết kế mơ hồ

~~~typescript
// KHÔNG AN TOÀN: trả dữ liệu theo ID bằng quyền service rộng.
async function getDocument(documentId: string) {
  return adminDb.documents.findById(documentId);
}

async function downloadDocument(req: HttpRequest) {
  return getDocument(req.params.documentId);
}
~~~

Hàm không nói điều kiện trước, không có principal, action, tenant, kiểm tra output hoặc đường lỗi. Nếu API chỉ yêu cầu đăng nhập ở gateway, user A có thể thử tài liệu B-93 và nhận dữ liệu của B.

### 8.2. Thiết kế có hợp đồng rõ hơn

~~~typescript
type VerifiedPrincipal = {
  userId: string;
  activeTenantId: string;
  sessionId: string;
};

type ReadDocumentRequest = {
  principal: VerifiedPrincipal;
  documentId: string;
};

type ReadDocumentResult =
  | { kind: "OK"; document: ApprovedDocumentView }
  | { kind: "NOT_FOUND_OR_DENIED" }
  | { kind: "TEMPORARILY_UNAVAILABLE" };

async function readAuthorizedDocument(
  request: ReadDocumentRequest
): Promise<ReadDocumentResult> {
  // Mã giả: caller chỉ nhận VerifiedPrincipal từ auth boundary.
  const meta = await documentRepo.getAuthMetadata(request.documentId);
  if (!meta) return { kind: "NOT_FOUND_OR_DENIED" };

  const decision = await documentPolicy.evaluate({
    subjectId: request.principal.userId,
    action: "document.read",
    resourceId: meta.id,
    resourceTenantId: meta.tenantId,
    requesterTenantId: request.principal.activeTenantId,
    resourceVersion: meta.version
  });

  if (decision === "DENY") return { kind: "NOT_FOUND_OR_DENIED" };
  if (decision !== "ALLOW") {
    return { kind: "TEMPORARILY_UNAVAILABLE" };
  }

  // Data access vẫn bị giới hạn tại repository/data plane.
  const document = await documentRepo.readApprovedView({
    documentId: meta.id,
    tenantId: request.principal.activeTenantId,
    expectedVersion: meta.version
  });

  return document
    ? { kind: "OK", document }
    : { kind: "NOT_FOUND_OR_DENIED" };
}
~~~

**Điểm cải thiện:**

- Principal là ngữ cảnh server đã xác minh, không tự khai trong request body.
- Action là read, không gộp read/export/delete.
- Metadata nguồn có thẩm quyền giúp ngăn tin tenantId do client gửi.
- DENY và lỗi policy được phân biệt; lỗi không trở thành ALLOW.
- Repository áp dụng thêm ràng buộc tenant/version khi đọc.
- Kết quả trả view được cho phép, không trả mọi cột từ DB.

**Giới hạn của ví dụ:** cần bảo vệ nơi tạo VerifiedPrincipal, xử lý exception, obligations/field masking, concurrency/TOCTOU, audit theo policy và quyền trực tiếp DB của workload. Chữ ký TypeScript không ngăn một service khác dùng adminDb nếu vẫn giữ credential quá rộng. Muốn non-bypassability, phải kiểm tra cả những entry point còn lại.

### 8.3. Một tên hàm không thay thế kiểm chứng

Tên readAuthorizedDocument thể hiện lời hứa. Nếu implementation chỉ trả getDocument() mà không gọi policy, đó vẫn là abstraction **đánh lừa caller**. Review cần yêu cầu test thực tế chứng minh lời hứa.

## 9. Ví dụ 2: Tách quyền quyết định khỏi quyền thực thi

Một mô hình phổ biến phân biệt:

- **PDP (Policy Decision Point):** đánh giá xem subject được làm action trên resource trong context hay không.
- **PEP (Policy Enforcement Point):** bảo đảm chỉ thao tác hợp lệ mới được thực hiện và các điều kiện bắt buộc đều được áp dụng.
- **PIP (Policy Information Point):** nguồn role, membership, owner, tenant, state có thẩm quyền.
- **PAP (Policy Administration Point):** nơi thay, duyệt và triển khai policy.

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant PEP as Document API / PEP
    participant PDP as Policy decision
    participant DB as Document metadata / store
    U->>PEP: GET /documents/B-93
    PEP->>DB: Load authorization metadata
    DB-->>PEP: tenant=B, owner, version
    PEP->>PDP: evaluate(A, document.read, B-93)
    PDP-->>PEP: DENY
    PEP-->>U: 403/404 theo chính sách
    Note over PEP,DB: Không trả nội dung hoặc phát link tải trước ALLOW
~~~

**Clear abstraction cần làm rõ cả decision lẫn enforcement.** PDP trả đúng DENY nhưng PEP bỏ qua kết quả thì dữ liệu vẫn lộ. Tương tự, một PEP chỉ bảo vệ REST nhưng worker, GraphQL hoặc download URL dùng đường khác sẽ tạo bypass.

### 9.1. Giữ hợp đồng quyết định hẹp, không lạm quyền

Một hàm isAdmin(user) có thể dễ tái sử dụng nhưng thường quá thô. Thay bằng authorize(subject, action, resource, context) hoặc các operation nghiệp vụ cụ thể, tùy nhu cầu. Với những action rủi ro cao, có thể phải ràng buộc quyết định với version, amount, fieldSet và thời điểm.

### 9.2. Khi nào không cần một PDP qua mạng?

Không phải mọi ứng dụng cần service phân quyền tập trung. PDP có thể là module trong cùng tiến trình, một thư viện chính sách hoặc engine nhúng với policy bundle. **Điều cốt lõi là trách nhiệm và semantics rõ**, không phải tạo thêm service mới.

## 10. Ví dụ 3: Làm rõ abstraction của secret và mật mã

Một hàm generic encrypt(data) có thể che khuất rất nhiều câu hỏi:

- Dữ liệu được mã hóa vì mục tiêu gì: lưu trữ, truyền, ký hay tokenization?
- Ai quản lý khóa và rotation?
- Key nào được dùng, ai được quyền Decrypt hoặc Sign?
- Có gắn ciphertext với tenant/resource/context không?
- Nonce/IV, authentication tag, key version và định dạng payload được xử lý ra sao?
- Nếu KMS không sẵn sàng, thao tác fail như thế nào?

Một abstraction bảo mật nên **khuyến khích đúng primitive và mục đích**, thay vì cho caller tự chọn algorithm, mode, key và tham số nguy hiểm.

### 10.1. Abstraction mã hóa khác abstraction phân quyền

Ví dụ:

~~~text
Storage encryption:
  Bảo vệ dữ liệu lưu trữ theo mô hình bảo vệ khóa.
  Không tự quyết định user nào được đọc plaintext.

Data access authorization:
  Quyết định principal nào được đọc đối tượng nào.
  Không tự bảo đảm ciphertext được mã hóa đúng.

KMS Sign:
  Có thể giữ private key không xuất ra bên ngoài.
  Không tự quyết định giao dịch hoặc payload có được phép ký.
~~~

Một signing service có quyền KMS Sign vẫn có thể trở thành **confused deputy** nếu caller gửi payload tùy ý. Hợp đồng rõ hơn là signApprovedPayment(paymentId, verifiedContext), trong đó service truy xuất bản ghi phê duyệt, kiểm tra trạng thái/amount/version và chọn key đúng mục đích.

### 10.2. “Sử dụng primitive đã kiểm chứng” không đồng nghĩa giấu mọi cấu hình

Caller nghiệp vụ thường không cần chọn thuật toán mật mã. Tuy nhiên, người thiết kế vẫn phải ghi rõ các bảo đảm về confidentiality/integrity, quản lý khóa, compatibility và giới hạn. **Clear abstraction giấu chi tiết nguy hiểm khỏi caller không cần biết, nhưng không giấu giả định bảo mật khỏi người chịu trách nhiệm thiết kế.**

## 11. Ví dụ 4: Queue và event abstraction

Abstraction publishEvent(event) có thể làm developer nghĩ rằng gửi message vào broker giống gọi một hàm đáng tin. Thực tế có những semantics quan trọng:

- **Nguồn gửi:** producer nào được publish eventType/topic?
- **Delivery:** có thể trùng, muộn, sai thứ tự hoặc mất phản hồi không?
- **Authority:** worker thực thi bằng identity nào và quyền trên dữ liệu nào?
- **Business state:** approved, tenant, resourceVersion được xác thực ở đâu?
- **Retry:** lỗi tạm khác lỗi thiếu quyền; khi replay có bị bỏ policy không?
- **Side effect:** downstream có thể thành công nhưng consumer chưa ack.
- **Idempotency:** logical operation nào phải không bị thực hiện trùng?

Một API rõ có thể phân biệt:

- requestApprovedExport(jobId) tạo job sau khi xác minh.
- dispatchCommittedOutboxEvent(outboxId) chỉ phát event gắn với trạng thái đã commit.
- consumeExportJob(message, verifiedDeliveryContext) xác minh nguồn và job registry trước xử lý.
- retryRecoverableJob(jobId) xử lý lỗi tạm có giới hạn; không “force” bỏ kiểm soát.

### 11.1. Event không tự chứng minh quyền nghiệp vụ

~~~json
{
  "eventId": "evt-902",
  "eventType": "ReportExportRequested",
  "jobId": "job-77",
  "tenantId": "tenant-b",
  "approved": true
}
~~~

Trường approved trong payload chỉ là dữ liệu cho đến khi consumer đối chiếu với nguồn có thẩm quyền. Producer có quyền publish vẫn có thể bị lỗi hoặc bị chiếm; DLQ replay có thể gửi message cũ. **Abstraction consumer không nên cấp quyền theo nhãn “internal event”**.

### 11.2. Transactional outbox và giới hạn của abstraction

Outbox có thể giúp nhất quán giữa trạng thái DB và event được phát nếu ghi cùng transaction; nhưng không tự đảm bảo side effect ở payment provider chỉ xảy ra đúng một lần. Hợp đồng phải nêu khả năng redelivery và yêu cầu idempotency/đối soát. Không hứa “exactly once” cho toàn bộ hệ thống chỉ vì broker cung cấp một bảo đảm trong phạm vi hẹp.

## 12. Ví dụ 5: Abstraction cho HTTP client và tích hợp ngoài

Một phương thức http.fetch(url) có vẻ vô hại khi được đặt trong service nội bộ. Nhưng nếu URL do user hoặc plugin kiểm soát, nó có thể tạo đường SSRF tới metadata endpoint, API quản trị hoặc network riêng.

### 12.1. Hợp đồng mơ hồ và quyền ambient

~~~typescript
// KHÔNG AN TOÀN với input URL tùy ý và egress rộng.
async function fetchForUser(userUrl: string) {
  return privilegedHttpClient.get(userUrl);
}
~~~

Hàm không thể hiện allowlist, redirect policy, giới hạn địa chỉ, xác thực nguồn đích, data budget hoặc secret có thể bị gửi tới URL.

### 12.2. Giao diện theo operation được phê duyệt

Ví dụ thay bằng fetchApprovedInvoiceFromPartner(partnerId, invoiceRef) và để service tự xác định endpoint từ cấu hình đã được duyệt. Phạm vi chặt có thể gồm:

- Danh sách provider và endpoint được cấu hình server-side.
- Kiểm tra identity/capability của caller.
- Giới hạn method, payload, redirect, DNS/IP theo mô hình đe dọa.
- Không chuyển credential nội bộ tới host do caller chọn.
- Timeout, quota, response size và audit.
- Xác thực và đối chiếu dữ liệu nhận về với tenant/resource nội bộ.

Một HTTP wrapper có tên safeFetch() **không đủ**, nếu thực tế vẫn cho URL tùy ý và theo redirect tới mạng nội bộ.

## 13. Ví dụ 6: Plugin host và capability API

Plugin có thể là mã bên thứ ba chạy gần host. Nếu host trao adminDb, storageClient hoặc secretManager cho plugin, API có thể dễ dùng nhưng làm mờ ranh giới **plugin ít tin cậy → tài sản đặc quyền**.

Một giao diện capability rõ hơn có thể cung cấp:

~~~typescript
type PluginCommand =
  | { action: "document.read"; documentHandle: string }
  | { action: "output.write"; bytes: Uint8Array };

async function handlePluginCommand(
  connection: AuthenticatedPluginSession,
  raw: unknown
) {
  const command = pluginCommandSchema.parse(raw);
  const invocation = await invocationRegistry.requireActive(connection);

  // Caller không được tự khai pluginId/tenantId/role trong command.
  const decision = await capabilityPolicy.evaluate({
    pluginId: invocation.pluginId,
    installationId: invocation.installationId,
    tenantId: invocation.tenantId,
    jobId: invocation.jobId,
    action: command.action,
    resource: command.action === "document.read"
      ? command.documentHandle
      : invocation.jobId
  });

  if (decision !== "ALLOW") return { status: 403 };

  return capabilityOperations.executeWithinScope(invocation, command);
}
~~~

Đây là **mã giả**; bản thật cần kiểm tra handle/action/resource ở phía server, kích thước dữ liệu, provenance, kênh xác thực, timeout, quota, revocation, quyền runtime và đường network trực tiếp. Một capability broker rõ ràng không đủ nếu plugin vẫn được cấp token storage toàn quyền.

### 13.1. Plugin “được cài” không đồng nghĩa “được phép mọi thứ”

Quyền cài plugin, quyền user trên tài liệu, quyền thực thi job và quyền sử dụng secret là các quyết định khác nhau. Hợp đồng nên phân biệt installation approval, invocation và quyền trên tài nguyên. Khi version cập nhật đòi quyền mới, cần kiểm tra permission diff và cơ chế chấp thuận phù hợp.

## 14. Lỗi và trạng thái không xác định là một phần của abstraction

Không nên thiết kế API chỉ cho happy path rồi để caller tự diễn giải exception. Với tác vụ nhạy cảm, trạng thái lỗi phải **không tạo ngụ ý cấp quyền**.

| Trạng thái | Ý nghĩa | Hành vi an toàn điển hình |
|---|---|---|
| **DENY** | Policy rõ ràng từ chối. | Không thực thi side effect; có thể trả 403/404 theo chính sách. |
| **NOT_FOUND** | Không tìm được đối tượng theo phạm vi được phép. | Không tiết lộ thêm thông tin ngoài quyền. |
| **UNAUTHENTICATED** | Chưa xác minh được danh tính. | Không cấp quyền; yêu cầu xác thực theo flow. |
| **BAD_INPUT** | Dữ liệu sai schema/kích thước. | Từ chối sớm; không thử biến thành lệnh khác. |
| **INDETERMINATE** | Thiếu thông tin policy hoặc không thể quyết định đáng tin. | Không thực hiện action nhạy cảm; retry/lỗi tạm theo chính sách. |
| **DEPENDENCY_UNAVAILABLE** | KMS/DB/policy/network lỗi. | Không chuyển sang backend/credential quyền rộng bất hợp pháp. |
| **CONFLICT/STALE_VERSION** | Đối tượng đổi trạng thái/version sau kiểm tra. | Yêu cầu đọc/đánh giá lại; không dùng ALLOW cũ để thực thi khác. |
| **UNKNOWN_OUTCOME** | External API có thể đã thực thi nhưng phản hồi mất. | Đối soát/idempotency trước retry, không gọi lại mù quáng. |

### 14.1. Vì sao boolean dễ che mất semantics?

Hàm isAuthorized() trả true/false có thể đủ với chính sách đơn giản, nhưng nếu ném exception khi policy timeout và caller bắt mọi lỗi thành true, abstraction không còn an toàn. Có thể dùng result type có các nhánh rõ và yêu cầu caller xử lý tất cả trường hợp.

### 14.2. Fail secure không đồng nghĩa làm mọi thứ ngừng hoạt động

Khi không thể phân quyền download riêng tư, không trả dữ liệu. Nhưng endpoint public không phụ thuộc policy đó có thể vẫn hoạt động nếu được thiết kế độc lập. Fail secure là **không cấp năng lực mới khi thiếu bằng chứng**, không phải quy tắc chung “mọi lỗi đều làm sập toàn hệ thống”.

## 15. Thời gian, race và thay đổi quyền

Một security abstraction có thể đúng khi request bắt đầu nhưng sai lúc side effect diễn ra.

### 15.1. TOCTOU: Time-of-check to time-of-use

Ví dụ:

1. Policy xác nhận user được hoàn tiền 1 triệu đồng cho giao dịch version 4.
2. Hệ thống lưu ALLOW.
3. Một request khác sửa số tiền hoặc trạng thái giao dịch thành version 5.
4. Worker dùng ALLOW cũ để hoàn 10 triệu đồng.

**Abstraction authorizeRefund(paymentId) không rõ nó phê duyệt phiên bản và nội dung nào.** Hợp đồng phù hợp có thể ràng buộc paymentId, amount, currency, version, approval và thời hạn; thực thi với conditional state transition và idempotency.

### 15.2. Cache decision cần có phạm vi

Một cache ALLOW theo resourceId đơn thuần có thể dùng quyền của user A cho B. Cache key hoặc chính sách invalidation phải xét các thuộc tính thực sự ảnh hưởng tới quyết định: subject, action, tenant, resource, state, policyVersion, group membership và TTL.

Không có một công thức key đúng cho mọi chính sách. **Clear abstraction phải mô tả và bảo vệ các giả định cache**, nhất là khi có quyền thu hồi tức thời hoặc dữ liệu nhiều tenant.

### 15.3. Định nghĩa lại quyền ở job dài hạn

Khi user tạo export hôm nay và worker xử lý sau vài giờ, cần xác định:

- Quyền tạo job có khác quyền thực thi job không?
- Nếu user bị gỡ role, job được tiếp tục hay bị hủy?
- Nếu kết quả vẫn tạo, ai được tải?
- Presigned URL đã cấp còn hiệu lực bao lâu?
- Retry/replay có cần kiểm tra trạng thái mới không?

Một API kiểu execute(jobId) thiếu mô tả thời điểm quyết định có thể khiến các nhóm triển khai mâu thuẫn.

## 16. Dữ liệu đầu ra và side effect phải nằm trong hợp đồng

Nhiều abstraction chỉ tập trung xác minh input. Với bảo mật, **output là một phần của năng lực**:

- API read có thể trả nhiều field nhạy cảm hơn policy cho phép.
- Query list/search có thể lộ record, snippet hoặc count của tenant khác.
- Export tạo file ở bucket public.
- PDF hoặc CSV từ plugin có thể chứa nội dung nguy hiểm.
- Log vô tình ghi access token, presigned URL hoặc PII.
- Notification gửi nội dung cho email recipient do user ít quyền tự chọn.
- Error response lộ stack trace, connection string hoặc metadata tài nguyên.

Ví dụ policy trả ALLOW nhưng kèm điều kiện **chỉ xem title và createdAt**. Nếu API trả toàn bộ record bao gồm salary, secretNote, việc thực thi đã vượt quyết định. **Obligations/restrictions bắt buộc phải được áp dụng**, không bị bỏ vì wrapper đơn giản hóa response.

### 16.1. Side effect trước authorization là lỗi thiết kế

Một API trả 403 nhưng đã publish event, ghi file, gọi provider hoặc gửi email trước đó vẫn vi phạm bất biến. Trong kiểm thử phải quan sát **trạng thái cuối và lời gọi downstream**, không chỉ response.

### 16.2. Abstraction nên công khai tác động ghi và phạm vi transaction

Với những operation như createRefundRequest hoặc writeExportFile, cần làm rõ transaction boundary, idempotency, retry, timeout và trạng thái kết quả không chắc chắn. Không đặt tên hàm submit() rồi để caller mặc nhiên cho rằng operation luôn atomically succeeded hoặc guaranteed exactly once.

## 17. Thiết kế abstraction theo mô hình dữ liệu và quyền thật

Một lớp trừu tượng dễ hiểu không nhất thiết phản ánh trực tiếp bảng DB hay REST endpoint. Trong domain bảo mật, nên bắt đầu từ **năng lực nghiệp vụ**:

| Nhu cầu | Abstraction mơ hồ | Abstraction diễn đạt đúng năng lực |
|---|---|---|
| Xem báo cáo | db.query(sql) | readReportForPrincipal(principal, reportId). |
| Tạo export | enqueue(jobPayload) | requestReportExport(principal, reportId, approvedOptions). |
| Ký giao dịch | kms.sign(keyId, bytes) | signApprovedPayment(paymentId, operationId). |
| Truy cập file | getObject(bucket, key) | openAuthorizedDocument(principal, documentId). |
| Gọi provider | fetch(url, token) | fetchInvoiceFromApprovedProvider(partnerRef). |
| Plugin xử lý file | executePlugin(pluginId, arbitraryContext) | invokePluginForSelectedDocument(installationId, documentId). |
| Ghi audit | logger.info(payload) | recordSecurityEvent(eventType, minimalMetadata). |
| Đổi role | updateUser(userId, patch) | grantTenantRole(authorizedAdmin, targetUser, role). |

Tên cột bên phải là **ví dụ hợp đồng**, không phải tên API bắt buộc. Điều đáng chú ý là chúng **không vô tình trao thao tác cấp thấp có quyền rộng hơn mục đích**.

### 17.1. Không cần cấm mọi API cấp thấp

Một thư viện nội bộ của nhóm data platform có thể cần truy vấn DB hoặc KMS theo yêu cầu đã duyệt. Nhưng cần **giới hạn ai được truy cập cấp thấp** và bảo đảm caller nghiệp vụ sử dụng interface hẹp. Không để plugin, user hoặc worker ít quyền tự chọn SQL, keyId, role hay đường dẫn nhạy cảm nếu không có lý do chính đáng.

### 17.2. Tránh abstraction “tưởng an toàn nhưng bí mật dùng admin”

Một wrapper có kiểm tra quyền ở tầng application nhưng bên dưới dùng credential toàn quyền vẫn có blast radius lớn nếu service bị chiếm. Nên kết hợp DB role/RLS, storage IAM, network policy, KMS key permission và isolation để giới hạn quyền kỹ thuật độc lập tương đối.

## 18. Case study xuyên suốt: chuẩn hóa abstraction của dịch vụ export

Giả sử nền tảng SaaS nhiều tenant có chức năng xuất báo cáo:

- User A chỉ được xuất báo cáo A-17.
- User B có quyền với B-93.
- Export worker chạy nền và đọc một số bảng dữ liệu.
- File kết quả lưu private rồi được tải qua API.
- Hệ thống có API cũ, GraphQL, scheduled job và công cụ replay từ DLQ.

### 18.1. Thiết kế ban đầu

~~~mermaid
flowchart TD
    U["User / client"]
    API["REST, GraphQL, legacy"]
    Q["Shared queue"]
    W["Generic export worker + admin credential"]
    DB[("Multi-tenant DB")]
    ST[("Shared bucket")]
    U --> API
    API -->|"reportId + tenantId from body"| Q
    Q --> W
    W -->|"read any report"| DB
    W -->|"write path from message"| ST
    U -. "guess jobId or object URL" .-> ST
~~~

Những giả định nguy hiểm:

- Caller được phép chọn tenantId.
- Worker tin message ở queue đã được phân quyền.
- Shared worker dùng DB admin.
- Storage key do payload xác định.
- Download không kiểm tra ownership.
- API cũ hoặc replay có thể bỏ bước authorization.

Tên genericExportJob() không diễn đạt những rủi ro này.

### 18.2. Thiết kế theo năng lực và hợp đồng rõ

~~~mermaid
flowchart TD
    U["User tenant A"]
    API["Export API: verify principal + report permission"]
    REG[("Approved job registry / outbox")]
    Q["Queue: jobId"]
    W["Export worker: verify state + scope"]
    P["Authorization policy"]
    DB[("Scoped data access / DB role")]
    OUT[("Private output per job")]
    DL["Download broker: current permission"]
    AUD[("Audit")]
    U -->|"report A-17"| API
    API --> P
    API -->|"persist approved scope"| REG
    REG --> Q
    Q --> W
    W -->|"read server-side job"| REG
    W --> P
    W --> DB
    W -->|"write private object"| OUT
    U --> DL
    DL -->|"authorize job output"| OUT
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

Các abstraction chính và hợp đồng:

| Năng lực | Điều kiện | Trạng thái sau thành công | Khi lỗi |
|---|---|---|---|
| **requestExport** | Principal đã xác minh, report thuộc quyền, quota hợp lệ. | Job registry có requester/scope và outbox cùng transaction theo thiết kế. | Không tạo job trái quyền. |
| **executeApprovedExport** | Producer/job hợp lệ, state/version, policy, idempotency. | Output private đúng job, trạng thái ledger phù hợp. | Không làm lộ dữ liệu; retry/đối soát có giới hạn. |
| **downloadExport** | Caller hiện tại có quyền đối với job và file. | Trả file hoặc capability giới hạn object/TTL. | Không trả object ngoài quyền. |
| **replayExportJob** | Operator được cấp quyền, job vẫn hợp lệ, idempotency. | Chạy qua cùng enforcement của worker. | Không dùng replay như đường force bỏ policy. |
| **auditExport** | Metadata tối thiểu từ nguồn đã xác minh. | Ghi requester, executor, action, resource và outcome. | Theo chính sách về audit bắt buộc, không ghi secret. |

### 18.3. Xác định người chịu trách nhiệm

- API team: quyền tạo job và nguồn trusted principal.
- Worker team: bảo đảm trạng thái/authorization tại thời điểm thực thi và idempotency.
- Data team: DB role, query scope, isolation tenant.
- Platform team: broker ACL, workload identity, storage IAM, network, quota.
- Security/product owner: policy nghiệp vụ, quyền thu hồi, rủi ro còn lại.
- QA/SRE: negative tests, fault injection, audit và phục hồi.

Một abstraction rõ có **owner và contract**, không phải lời hứa không ai chịu trách nhiệm.

## 19. Quy trình review clear abstractions trước khi triển khai

Một buổi review có thể dùng mười bước:

1. **Liệt kê chức năng nhạy cảm:** đọc PII, export, hoàn tiền, cấp quyền, ký, giải mã, xóa dữ liệu, truy cập admin.
2. **Xác định caller và threat model:** user, tenant, service, plugin, partner, worker, developer/CI-CD và điều họ có thể điều khiển.
3. **Vẽ trust boundaries:** client/API, API/data, queue/worker, plugin/host, service/KMS, deployment/control plane.
4. **Liệt kê public/internal APIs và capability:** ai có thể gọi, với identity nào; có API tổng quát quá rộng không?
5. **Viết security contract:** precondition, action, resource, trusted attributes, postcondition, invariant, failure.
6. **Xác minh dữ liệu có thẩm quyền:** subject/tenant/owner/state/version lấy ở đâu, có thể bị giả hoặc quá hạn không?
7. **Kiểm tra side effect và đường bypass:** direct DB/storage, GraphQL, export, admin, DLQ, plugin, backup và cache.
8. **Xem thời gian và lỗi:** timeout, retry, revocation, cache, TOCTOU, race, crash và external unknown outcome.
9. **Kiểm thử bằng danh tính ít quyền:** negative tests và fault injection ở mỗi ranh giới, quan sát side effect cuối.
10. **Ghi ADR và người sở hữu:** lựa chọn abstraction, đánh đổi, giới hạn bảo đảm, kiểm soát và ngày review lại.

### 19.1. Bảng câu hỏi review theo một API

| Câu hỏi | Trả lời tốt | Dấu hiệu rủi ro |
|---|---|---|
| Hàm làm gì? | Một operation rõ về action/resource. | doEverything(), runCommand(anything), getAnything(). |
| Ai gọi? | Principal/workload có nguồn xác thực rõ. | Caller tự khai role, tenant hoặc service name. |
| Phạm vi nào? | Resource/job/tenant cụ thể, policy đúng. | Wildcard, global admin hoặc đường dẫn tùy ý. |
| Quyết định ở đâu? | PDP/logic nghiệp vụ có nguồn dữ liệu có thẩm quyền. | “Gateway đã login rồi”. |
| Thực thi ở đâu? | PEP gần side effect, DB/IAM giới hạn bổ sung. | Chỉ log decision rồi vẫn tiếp tục. |
| Lỗi được xử lý ra sao? | Trạng thái rõ, không mở quyền. | Catch exception rồi ALLOW/force/retry vô hạn. |
| Quyền có thời hạn không? | TTL, version, revoke và job lifecycle rõ. | ALLOW/token/job vô thời hạn. |
| Có đường khác không? | Các entry point đã được kiểm kê và test. | “Đường đó chỉ nội bộ nên bỏ qua”. |
| Có đo được bảo đảm không? | Test kết quả DB/storage/provider và audit. | Chỉ test response 403. |

## 20. Ma trận kiểm thử một abstraction có thực sự rõ và an toàn?

Dùng test account, data fixture và service credential có phạm vi trong môi trường được phép. Các ID dưới đây là gợi ý chuyển contract thành kiểm chứng, không phải danh sách bắt buộc cho mọi hệ thống.

| ID | Điều kiện thử | Kỳ vọng |
|---|---|---|
| **CA-01** | User tenant A đọc document tenant B qua API chính. | Không trả nội dung hoặc metadata ngoài quyền. |
| **CA-02** | User A đọc document cùng tenant nhưng ngoài phân công. | Quyền theo đối tượng được thực thi, không chỉ tenant. |
| **CA-03** | Client tự gửi isAdmin=true hoặc X-Tenant=B. | Server không lấy claim tự khai làm danh tính/quyền. |
| **CA-04** | Token có chữ ký hợp lệ nhưng sai audience. | API từ chối theo authentication contract. |
| **CA-05** | Policy trả DENY. | Không tạo side effect, kể cả trước response. |
| **CA-06** | Policy timeout/INDETERMINATE. | Không chuyển thành ALLOW cho thao tác nhạy cảm. |
| **CA-07** | PDP trả ALLOW kèm field mask bắt buộc. | Output không chứa field bị hạn chế. |
| **CA-08** | PEP không hiểu obligation bắt buộc. | Không trả dữ liệu rộng hơn policy. |
| **CA-09** | User A tạo cached ALLOW rồi B gọi cùng resource. | Không dùng sai subject/context. |
| **CA-10** | Quyền bị thu hồi, cache/grant/job còn cũ. | Hành vi theo revoke/TTL contract đã công bố. |
| **CA-11** | Resource đổi version giữa check và use. | Không dùng ALLOW cũ cho tác động khác. |
| **CA-12** | Gọi API PDF/export/GraphQL/legacy ngoài quyền. | Không có đường bypass authorization. |
| **CA-13** | Producer ít quyền publish message nhạy cảm. | Broker/consumer kiểm tra nguồn và trạng thái. |
| **CA-14** | Replay job đã bị DENY hoặc hết hạn. | Không mở quyền qua retry/DLQ. |
| **CA-15** | Worker có credential test thử đọc DB tenant khác. | DB/IAM giới hạn theo contract. |
| **CA-16** | Đoán jobId hoặc URL output của user khác. | Download broker/storage ngăn truy cập ngoài quyền. |
| **CA-17** | Plugin gọi capability không được cấp. | Host từ chối, không lộ secret/host API. |
| **CA-18** | Plugin dùng handle từ job cũ/tenant khác. | Binding và expiry chặn. |
| **CA-19** | URL user kiểm soát trỏ về metadata/private IP. | HTTP abstraction/egress bảo vệ theo threat model. |
| **CA-20** | Caller yêu cầu KMS Sign với key hoặc payload ngoài quyền. | Không tạo chữ ký trái phép. |
| **CA-21** | DB pool dùng lại session tenant A cho B sau exception. | Context reset/transaction scope đúng, không rò dữ liệu. |
| **CA-22** | External provider thành công nhưng timeout phản hồi. | Idempotency/reconciliation ngăn side effect trùng. |
| **CA-23** | Parser nhận file lớn/độc hại hoặc plugin loop CPU. | Giới hạn tài nguyên, không lỗi lan rộng quá mục tiêu. |
| **CA-24** | Runtime service thử sửa IAM, secret policy hoặc backup. | Quyền hạ tầng giới hạn; không leo quyền gián tiếp. |
| **CA-25** | Người deploy ít quyền thử tăng quyền workload. | Control-plane policy/review chặn. |
| **CA-26** | Error/log chứa token hoặc dữ liệu tài liệu mẫu. | Không lộ secret/PII ngoài chính sách logging. |
| **CA-27** | API trả 403 sau khi enqueue/gọi storage trong lỗi giả lập. | Test phát hiện side effect, không chỉ nhìn response. |
| **CA-28** | Đường ALLOW hợp lệ cho user B. | Test đối chứng chứng minh hệ thống thực sự hoạt động. |

### 20.1. Ví dụ negative test cho hợp đồng đọc tài liệu

~~~typescript
test("document abstraction không trả dữ liệu ngoài phạm vi", async () => {
  const userA = fixtures.verifiedPrincipalTenantA;
  const documentB = fixtures.privateDocumentTenantB;

  const result = await documents.readAuthorized({
    principal: userA,
    documentId: documentB.id,
    action: "document.read"
  });

  expect(result.kind).toBe("NOT_FOUND_OR_DENIED");
  expect(await storage.wasReadForUnauthorizedCaller(
    userA.userId, documentB.id
  )).toBe(false);
  expect(await audit.containsSensitiveDocumentBody(documentB.id)).toBe(false);
});
~~~

Đây là **test mô hình**, không phải SDK thực tế. Nếu PEP được phép đọc **metadata tối thiểu** phục vụ authorization, kiểm thử cần phân biệt thao tác metadata hợp lệ với việc trả nội dung hoặc truy cập dữ liệu bảo vệ ngoài quyền. Phải có test đối chứng ALLOW để tránh “PASS giả” do service hoặc môi trường thử nghiệm chưa chạy.

### 20.2. Property-based và fault injection

Với tài nguyên nhiều tenant, sinh bộ test gồm principal, action, documentId, owner, tenant, state và role khác nhau. Bất biến tổng quát: **khi thiếu ALLOW hợp lệ, dữ liệu/side effect được bảo vệ không được xảy ra**.

Tiêm lỗi ở những điểm: trước khi lấy metadata, sau khi policy trả ALLOW, sau khi reserve job, trước khi gọi provider, sau khi provider thành công nhưng trước khi ghi ledger, trước khi ack message. Kiểm tra rằng abstraction vẫn giữ đúng semantics về idempotency, trạng thái, dữ liệu và phục hồi.

## 21. Đánh đổi khi thiết kế security abstraction

### 21.1. Giao diện quá tổng quát

Một GenericResourceService với read/write/delete/execute và tham số action tùy ý có thể giúp tái sử dụng nhanh nhưng dễ trở thành confused deputy khi dùng chung identity mạnh. Nếu nhiều nhóm có mức quyền khác nhau, cân nhắc **tách API theo capability và miền nghiệp vụ**, không chỉ thêm tham số permission.

### 21.2. Giao diện quá hẹp

Quá nhiều method chỉ khác nhau ở một trường hoặc copy policy cũng gây lệch hành vi. Có thể gom những thao tác có cùng **ngữ nghĩa quyền thực sự**, nhưng phải giữ thông tin quyết định ở hợp đồng. Không “gộp cho đẹp” giữa readPublicInfo và exportSensitiveData nếu mức bảo vệ khác nhau.

### 21.3. Tập trung hay phân tán policy?

Một PDP chung giúp chuẩn hóa logic nhưng tăng dependency, độ trễ và blast radius khi cấu hình sai. Một policy engine nhúng giảm network hop nhưng cần kiểm soát version, freshness và cập nhật. Chọn mô hình theo yêu cầu; **đừng đồng nhất kiến trúc nhiều service với security correctness**.

### 21.4. Hiệu năng và khả dụng

Authorization cho từng tài nguyên có thể tốn thời gian. Có thể tối ưu bằng batch evaluation, query/filter được bảo vệ, DB RLS, cache đúng ngữ cảnh và policy bundle, thay vì bỏ kiểm tra quyền. Khi cache, cần quyết định TTL và thời gian thu hồi chấp nhận được.

### 21.5. Abstraction không xóa rủi ro đã chấp nhận

Ngay cả interface tốt cũng có thể có lỗi implementation, cấu hình IAM rộng, dependency độc hại hoặc control plane bị chiếm. Mục tiêu là làm ranh giới **rõ, khó sử dụng sai và kiểm chứng được**, không hứa một API đơn lẻ đủ ngăn mọi kiểu tấn công.

## 22. Mẫu ADR: thiết kế lại DocumentAccess abstraction

~~~text
Tiêu đề:
  Thiết kế abstraction đọc/xuất tài liệu có bảo vệ theo tenant

Vấn đề:
  getFile(fileId) không xác định caller, action, tenant hoặc lỗi policy.
  Nhiều endpoint và worker dùng trực tiếp storage/DB client.

Tài sản:
  Tài liệu tenant A/B, PII, file export, object storage,
  user sessions, service credentials, audit và backup.

Threat model:
  User có thể đoán ID, tự sửa request và gọi route phụ.
  Producer/plugin/worker có thể gửi message sai hoặc bị chiếm.
  Không mặc định attacker có cloud root; kiểm tra quyền gián tiếp riêng.

Abstraction mới:
  readAuthorizedDocument(principal, documentId)
  requestApprovedExport(principal, reportId)
  executeApprovedExport(jobId, deliveryContext)
  downloadAuthorizedExport(principal, jobId)

Contract:
  Principal từ kênh đã xác thực, action từ operation server.
  Resource/tenant/owner/state/version từ nguồn có thẩm quyền.
  Chỉ ALLOW hợp lệ + obligations đã áp dụng mới tạo side effect.
  DENY/ERROR không làm lộ dữ liệu hoặc tạo quyền mới.
  Job/capability gắn scope, expiry, idempotency và revoke policy.

Điểm enforcement:
  API, worker, download và các đường GraphQL/legacy/replay.
  DB role/RLS, storage IAM, private output, producer ACL.
  Không expose admin DB/secret hoặc generic command cho caller.

Thời gian và lỗi:
  Cache theo context/version, TTL và invalidation.
  Version/state guard chống TOCTOU.
  Unknown external outcome -> reconciliation trước retry.
  Không fallback sang credential quyền rộng.

Quản trị:
  Security + domain owner review contract và policy.
  Quyền sửa policy/CI-CD/IAM tách khỏi runtime worker.
  Audit requester, executor, action, resource, decision, outcome.

Bằng chứng:
  CA-01..CA-28, test đối chứng ALLOW, negative/fault tests,
  kiểm tra DB/storage/downstream và thực tế credential runtime.

Rủi ro còn lại:
  Policy/source metadata sai, superuser DB còn tồn tại ở tác vụ khác,
  third-party data đã gửi khó thu hồi, runtime/CI-CD compromise.
  Ghi owner, mức ảnh hưởng và thời hạn kiểm tra lại.
~~~

ADR mô tả **lý do chọn abstraction và giới hạn của nó** để những thay đổi tương lai không vô tình phá hợp đồng chỉ vì code vẫn biên dịch được.

## 23. Những ngộ nhận thường gặp

**“Clear abstraction chỉ là đặt tên method dễ hiểu.”** Tên tốt là một phần; phải có precondition, phạm vi quyền, side effect, lỗi và test.

**“Đã đóng gói DB trong repository thì không thể lộ dữ liệu.”** Nếu repository không kiểm tra tenant/resource hoặc credential cho phép query trực tiếp, encapsulation không thay authorization.

**“Interface có kiểu VerifiedPrincipal nghĩa là input đã xác thực.”** Kiểu dữ liệu không chứng minh provenance ở runtime; ngữ cảnh phải đến từ boundary tin cậy.

**“Token đã được verify là đủ để truy cập tài nguyên.”** Xác thực token khác với phân quyền action/resource. Chữ ký đúng nhưng audience sai hoặc scope thiếu vẫn phải bị từ chối.

**“KMS Sign tự bảo đảm mọi chữ ký hợp pháp.”** KMS bảo vệ key và kiểm soát quyền kỹ thuật trong phạm vi policy; nghiệp vụ còn cần xác minh giao dịch/phê duyệt.

**“Một helper safeFetch luôn chặn SSRF.”** Phải kiểm soát URL, redirect, địa chỉ/kết nối thực, credential và egress. Tên hàm không thay thực thi.

**“Một boolean ALLOW có thể dùng cho mọi thao tác.”** Decision có phạm vi subject/action/resource/context/version/time. Dùng lại sai phạm vi gây bypass.

**“Nếu PDP lỗi, API có thể tự cho phép để tăng availability.”** Điều đó tạo năng lực mới khi không thể chứng minh quyền. Hãy thiết kế fallback đã phân tích, không fail-open.

**“Event đã được gửi trong queue thì chỉ cần execute.”** Message có thể giả, cũ hoặc trùng; consumer cần kiểm tra nguồn, state, authorization và idempotency.

**“Container đã cách ly plugin thì plugin được cấp admin token cũng không sao.”** Plugin có thể dùng admin token trong phạm vi còn hiệu lực. Runtime isolation không thay least privilege.

**“Cache không thuộc hợp đồng bảo mật.”** Quyết định ALLOW/response dùng lại sai ngữ cảnh có thể lộ dữ liệu hoặc duy trì quyền đã thu hồi.

**“Abstraction càng giấu nhiều thứ càng tốt.”** Giấu chi tiết triển khai là tốt; **giấu điều kiện bảo mật hoặc giới hạn bảo đảm** làm caller dễ sử dụng sai.

**“Một layer đã authorize thì các layer khác không cần giới hạn quyền.”** Data plane, storage, downstream và control plane còn đường trực tiếp/gián tiếp. Defense in depth cần thiết kế theo blast radius.

## 24. Câu hỏi tự đánh giá

1. Clear abstraction khác một wrapper đơn giản ở điểm nào? Nêu ít nhất bốn điều kiện của security contract.
2. Vì sao getFile(fileId) thường không diễn đạt đủ quyền truy cập trong SaaS đa tenant?
3. Abstraction, encapsulation và layering bổ trợ nhau thế nào, và vì sao chúng không tự tạo ranh giới bảo mật?
4. Một API có tên getAuthorizedData nhưng dùng DB admin để trả mọi record. Cần kiểm tra gì ngoài tên hàm?
5. Token verification khác resource authorization ra sao? Một token đúng chữ ký nhưng sai audience cần được xử lý thế nào?
6. Vì sao tenantId do client gửi chỉ là input chưa đáng tin, dù có đúng định dạng?
7. Một PDP trả ALLOW với field mask; PEP bỏ field mask thì abstraction nào đã sai hợp đồng?
8. Vì sao khi policy timeout không nên coi đó là “không có hạn chế”?
9. Nêu một API nghiệp vụ rõ hơn generic kms.sign(keyId, bytes), và giải thích tại sao.
10. Một webhook có chữ ký hợp lệ có tự cho phép refund hay cấp role không?
11. Trong plugin host, vì sao opaque handle cần scope, TTL và ràng buộc invocation?
12. Một worker export nhận message approved=true. Những điều kiện nào cần kiểm tra trước khi đọc DB?
13. Khi broker gửi lại message sau timeout, “exactly once” có thể bị hiểu sai ở đâu?
14. Một HTTP client có URL do user chọn tạo rủi ro gì? Khi nào nên dùng operation hẹp với endpoint cấu hình server-side?
15. Cache quyết định quyền theo documentId có thể chuyển quyền từ user A sang B như thế nào?
16. TOCTOU thay đổi ý nghĩa của một quyết định ALLOW trước side effect ra sao?
17. Vì sao một API trả 403 vẫn có thể vi phạm invariant nếu đã tạo file trước đó?
18. Trong ví dụ export SaaS, phân biệt hợp đồng requestExport, executeApprovedExport và downloadExport.
19. Một user đã bị thu hồi role nhưng job cũ còn chờ chạy. Những thời điểm quyết định quyền nào phải được định nghĩa?
20. Nếu tất cả service dùng chung role admin, clear interface có đủ để giới hạn blast radius khi một worker bị chiếm không?
21. Khi review một abstraction xử lý PII, output/logging cần được kiểm tra những vấn đề nào?
22. Nêu một tình huống abstraction quá tổng quát gây confused deputy và cách giới hạn lại.
23. Lập năm bài kiểm thử âm chứng minh một DocumentAccess abstraction không bị bypass qua đường phụ.
24. ADR cho security abstraction cần ghi những giả định, giới hạn, quyền thực thi, lỗi và bằng chứng nào?

**Kết luận:** **Clear abstraction** là cách thiết kế giao diện và mô hình mà **năng lực, quyền, ranh giới tin cậy, dữ liệu, side effect và hành vi khi lỗi đều có nghĩa rõ ràng**. Một abstraction tốt giấu chi tiết triển khai không cần thiết nhưng không che khuất điều kiện an toàn; khuyến khích đúng cách sử dụng, giới hạn quyền theo mục đích, thực thi policy tại điểm tác động và mô tả những gì nó chưa bảo đảm. Khi kết hợp hợp đồng rõ với secure defaults, least privilege, fail secure, complete mediation, defense in depth và kiểm thử đường bypass, nhóm có thể giảm lỗi do giả định ngầm và **đánh giá quyết định kiến trúc trước khi triển khai**.
