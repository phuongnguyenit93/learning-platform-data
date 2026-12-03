# Dữ liệu đi qua boundary cần điều kiện gì

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **trust boundary** (ranh giới tin cậy) giữa client, gateway, service, hàng đợi, worker, cơ sở dữ liệu, object storage và bên thứ ba.
2. Giải thích các điều kiện cần trước khi cho dữ liệu vượt boundary: **nguồn gốc, danh tính, quyền, phạm vi, định dạng, tính toàn vẹn, tính mới, bí mật và mục đích sử dụng**.
3. Phân biệt **xác thực danh tính (AuthN)**, **phân quyền (AuthZ)**, **xác minh nguồn gốc/thông điệp**, **kiểm tra dữ liệu đầu vào** và **kiểm soát dữ liệu đầu ra**; không dùng một điều kiện thay thế các điều kiện khác.
4. Thiết kế cách xử lý dữ liệu không đáng tin qua API, webhook, queue, file, database, cache và callback mà không vô tình mở rộng quyền.
5. Áp dụng **least privilege, secure defaults, complete mediation, defense in depth** và **fail securely** khi boundary gặp lỗi hoặc bị tấn công.
6. Tạo bảng kiểm thử âm tính, sơ đồ luồng dữ liệu và **Architecture Decision Record (ADR)** để đánh giá quyết định kiến trúc trước triển khai.

## 1. Câu chuyện mở đầu: dữ liệu “nội bộ” nhưng không đáng tin

Một nền tảng SaaS quản lý tài liệu có luồng:

```text
Browser → Public API → Queue → PDF Worker → Object Storage → Email Service
```

Khi người dùng yêu cầu xuất báo cáo, API đặt một message lên queue:

```json
{
  "userId": "u-17",
  "tenantId": "tenant-A",
  "documentId": "doc-901",
  "outputPath": "exports/doc-901.pdf",
  "role": "admin"
}
```

Worker đọc message và tin rằng vì message đến từ “queue nội bộ”, tất cả trường đều đáng tin. Nó chọn tenant, mở tài liệu và ghi file theo `outputPath` mà message cung cấp. Nhưng một producer khác có quyền gửi queue đã bị chiếm; kẻ tấn công gửi `tenantId` của tổ chức B, đổi `documentId` và chọn đường lưu trữ không thuộc job.

**Queue vẫn hoạt động đúng về mặt vận chuyển. Vấn đề nằm ở cách worker quyết định tin dữ liệu sau khi nó vượt một boundary.**

Để ngăn lỗi này, worker phải phân biệt:

- **Nguồn message**: producer được xác thực là ai? Có được quyền tạo job kiểu này không?
- **Ngữ cảnh nghiệp vụ**: job có thật, còn hiệu lực và được hệ thống có thẩm quyền phê duyệt không?
- **Quyền dữ liệu**: actor/job có quyền đọc đúng tài liệu thuộc đúng tenant không?
- **Dữ liệu điều khiển**: `outputPath`, `role` và `tenantId` có được dùng làm quyền tự thân không?
- **Đầu ra**: worker được phép ghi kết quả vào đâu, ai được tải kết quả và file sẽ tồn tại bao lâu?

> **Thông điệp trọng tâm:** Dữ liệu vượt trust boundary chỉ nên được chấp nhận và sử dụng **trong phạm vi đã được xác minh**. “Ở mạng nội bộ”, “được gửi qua TLS”, “có JSON hợp lệ” hoặc “có token” đều chưa đủ để kết luận dữ liệu an toàn cho mọi mục đích.

## 2. Trust boundary là ranh giới của điều gì?

**Trust boundary** là điểm mà dữ liệu hoặc yêu cầu di chuyển giữa những vùng có **mức độ tin cậy, quyền kiểm soát, danh tính hoặc chính sách khác nhau**. Khi dữ liệu đi qua boundary, phía nhận cần quyết định lại những thuộc tính nào được tin, những thuộc tính nào phải xác minh và những hành động nào được phép.

Boundary có thể nằm giữa:

- Internet và API công khai.
- Browser/mobile và backend.
- Gateway và microservice phía sau.
- Hai service có danh tính và quyền khác nhau.
- API và worker nhận job qua queue.
- Workload và secret manager hoặc cơ sở dữ liệu.
- Service và hệ thống của nhà cung cấp thứ ba.
- Một tiến trình phân tích file không đáng tin và host/container.
- Hai tenant trong cùng database hoặc cache.
- Môi trường build/test và production.
- Data plane và control plane có quyền quản trị.

### 2.1. “Nội bộ” không phải thuộc tính bảo mật

Một service chạy trong cùng VPC, cluster hoặc namespace **không mặc nhiên là nguồn đáng tin**. Đường mạng có thể giới hạn khả năng kết nối, nhưng không chứng minh caller được phép truy cập tài liệu cụ thể. Tương tự, TLS bảo vệ đường truyền được cấu hình đúng nhưng không chứng minh JSON bên trong đúng nghiệp vụ.

Ví dụ:

| Quan sát | Điều có thể suy ra | Điều chưa được bảo đảm |
| --- | --- | --- |
| Kết nối HTTPS thành công | Kênh truyền và peer đáp ứng điều kiện TLS được cấu hình | Caller có quyền trên dữ liệu hoặc payload hợp lệ |
| mTLS xác thực workload | Peer có danh tính workload được chấp nhận | End user nào đứng sau, quyền trên document nào |
| JWT vượt kiểm tra chữ ký | Token đáp ứng các phép kiểm tra mật mã tương ứng | Issuer/audience/scope/expiry đã đúng nếu verifier chưa kiểm; dữ liệu có thể truy cập |
| Message ở queue riêng | Broker nhận/lưu/truyền message trong cấu hình hiện tại | Producer được phép làm nghiệp vụ, grant còn hiệu lực |
| JSON được parse thành object | Dữ liệu có cú pháp theo parser | Đúng schema, giới hạn, nguồn gốc và giá trị nghiệp vụ |
| Query DB trả bản ghi | Credential và câu truy vấn đủ quyền kỹ thuật | Request của actor có quyền nhận bản ghi đó |
| File có đuôi `.pdf` | Tên file có một phần mở rộng | File an toàn, đúng định dạng, không có payload tấn công |

### 2.2. Tách bốn câu hỏi

1. **Ai đang nói?** — xác thực caller, issuer, producer hoặc danh tính workload.
2. **Họ được làm gì?** — quyền trên hành động, tài nguyên, tenant, thời hạn và ngữ cảnh.
3. **Dữ liệu có dùng được không?** — định dạng, kích thước, encoding, ngữ nghĩa, nguồn gốc, tính toàn vẹn, tính mới.
4. **Có nên chuyển dữ liệu này sang nơi tiếp theo không?** — mục đích, trường được phép, phân loại dữ liệu, cách lưu/log và thời hạn.

Không được thay một câu trả lời bằng câu trả lời khác. Một người đã xác thực vẫn có thể gửi dữ liệu độc hại; một file được validate vẫn có thể chứa dữ liệu họ không có quyền truy cập.

## 3. Checklist điều kiện để một dòng dữ liệu vượt boundary

Các điều kiện có thể áp dụng khác nhau tùy độ nhạy cảm và nguồn dữ liệu; không phải hệ thống nào cũng cần ký từng message. Tuy nhiên, thiết kế phải **có câu trả lời rõ ràng** cho các câu hỏi sau.

| Điều kiện | Câu hỏi thiết kế | Cơ chế thường dùng |
| --- | --- | --- |
| **Nguồn gốc và danh tính** | Ai gửi, tin bằng chứng nào, có chặn giả mạo được không? | TLS/mTLS, token đã xác minh, chữ ký/HMAC thông điệp, IAM |
| **Quyền và mục đích** | Chủ thể có được yêu cầu hành động này trên dữ liệu này không? | AuthZ theo action/resource/tenant, policy tại nơi nhận |
| **Schema và kích thước** | Dữ liệu có đúng cấu trúc, type, giới hạn và version không? | Schema validation, allowlist field, content-length/size limits |
| **Ngữ nghĩa và trạng thái** | ID có tồn tại, tài nguyên có thuộc scope, trạng thái còn hợp lệ? | Business invariant, scoped query, transaction, state machine |
| **Toàn vẹn** | Dữ liệu có bị thay đổi trái phép trong quá trình truyền/lưu không? | TLS, MAC/chữ ký theo threat model, integrity check |
| **Tính mới / chống replay** | Dữ liệu có cũ, trùng, hết hạn hoặc bị dùng lại sai mục đích không? | Timestamp, nonce, TTL, replay store, idempotency |
| **Bí mật** | Có ai trên đường đi không cần thấy nội dung? | TLS, mã hóa phù hợp, secret handling, access controls |
| **Tối thiểu hóa** | Bên nhận thực sự cần những trường nào? | DTO/event allowlist, projection, data minimization |
| **Định dạng cho nơi sử dụng** | Nội dung có cần encode/escape theo output context không? | Parameterized SQL, HTML escaping, safe file API |
| **Tài nguyên và tốc độ** | Có thể làm quá tải CPU, memory, storage, queue hoặc downstream không? | Quota, timeout, max depth, concurrency/rate limit |
| **Audit và thu hồi** | Có thể biết ai đã yêu cầu và dừng quyền đã cấp không? | Audit tại điểm thực thi, grant ID, revocation policy |
| **Hành vi lỗi** | Thiếu bằng chứng hoặc dependency lỗi thì từ chối thế nào? | Fail securely, bounded retry, deny by default |

Đây là **khung đánh giá**, không phải danh sách “chỉ cần tick là an toàn”. Chẳng hạn một event đã được broker xác thực producer vẫn cần kiểm tra job authorization và dữ liệu có quá phạm vi tenant ở consumer.

### 3.1. Điều kiện phụ thuộc hướng di chuyển

**Ingress** — khi dữ liệu đi **vào** vùng tin cậy: xác thực nguồn, kiểm tra đầu vào, giới hạn tài nguyên và phân quyền trước hành động nhạy cảm.

**Egress** — khi dữ liệu đi **ra** vùng tin cậy: xác minh người nhận, mục đích, quyền phát hành, phân loại và giảm trường dữ liệu; tránh rò secret qua log, message, response hoặc bên thứ ba.

**East–west** — khi dữ liệu đi **giữa** những service nội bộ: cả bên gửi lẫn bên nhận đều có trách nhiệm. Bên gửi không gửi nhiều hơn cần thiết; bên nhận không mặc nhiên tin nguồn nội bộ và tự mở quyền.

## 4. Vẽ luồng dữ liệu và đánh dấu trust boundary

```mermaid
flowchart LR
    USER["Browser / Client<br/>không tin payload"]
    EDGE["API Gateway<br/>AuthN + rate limit"]
    DOC["Document Service<br/>AuthZ + schema"]
    JOB["Job Store / Queue<br/>producer ACL"]
    W["PDF Worker<br/>identity riêng"]
    DATA["Data API<br/>grant + tenant scope"]
    DB[("Documents DB<br/>DB role giới hạn")]
    OUT["Object Storage<br/>quyền ghi theo job"]
    EXT["External Provider<br/>vùng tin cậy khác"]

    USER -->|"B1: public request"| EDGE
    EDGE -->|"B2: identity context"| DOC
    DOC -->|"B3: job ID + scope"| JOB
    JOB -->|"B4: job event"| W
    W -->|"B5: job grant"| DATA
    DATA -->|"B6: scoped query"| DB
    W -->|"B7: output hạn chế"| OUT
    DOC -->|"B8: outbound data"| EXT
```

Mỗi cạnh B1–B8 là một điểm phải đánh giá. Không được suy luận mọi cạnh trên cùng một cấp tin cậy chỉ vì tất cả đi qua mạng riêng.

### 4.1. Ma trận theo boundary

| Boundary | Dữ liệu/nguồn gửi | Điều kiện đặc biệt quan trọng | Nơi thực thi |
| --- | --- | --- | --- |
| **B1 Client → Gateway** | Request body, cookie, header, URL | Size, AuthN, rate limit; không tin role/tenant do client gửi | Gateway/API |
| **B2 Gateway → Service** | Principal, claims, trace context | Kết nối đáng tin, loại header spoofing, AuthZ theo tài nguyên | Service |
| **B3 Service → Queue** | Job ID, actor và phạm vi đã duyệt | Chỉ producer được phép, payload tối thiểu, job record bền vững | Service và broker |
| **B4 Queue → Worker** | Event có thể cũ hoặc replay | Xác minh job, trạng thái, idempotency, TTL và scope | Worker và job/grant service |
| **B5 Worker → Data API** | Identity workload và grant | Audience, action, resource, tenant, expiry, revocation | Data API |
| **B6 Data API → DB** | Scoped query | Quyền DB, transaction, row scope và SQL parameter binding | Repository/DB |
| **B7 Worker → Storage** | File tạo ra | Object key do server cấp, quyền ghi tối thiểu, quota, retention | Storage API/policy |
| **B8 Service → Provider** | Dữ liệu bên thứ ba cần nhận | Data minimization, approved destination, credential provider, audit | Service/egress gateway |

### 4.2. Không chỉ vẽ các mũi tên “happy path”

Phải tìm đường thứ hai tới cùng dữ liệu:

- Worker có credential DB trực tiếp không, ngoài đường Data API?
- Bản export có thể tải qua signed URL không cần kiểm tra tại thời điểm tải?
- Log, search index, cache, DLQ hoặc backup có bản sao dữ liệu ngoài đường chính?
- Có admin endpoint/batch script tự bỏ qua policy không?
- Có client gọi trực tiếp object store hoặc provider mà service không quan sát được không?

Nếu còn đường bypass quyền, việc thêm validation ở API chính **chưa hoàn thành thiết kế boundary**.

## 5. Bảo đảm danh tính và nguồn gốc, không tin nhãn tự khai

### 5.1. AuthN là điều kiện đầu vào của nhiều quyết định, chưa phải AuthZ

Giả sử một token xác thực chứng minh user `u-17` thuộc tenant A. Request vẫn phải bị từ chối nếu user yêu cầu xóa tài liệu mà mình chỉ được phép đọc, hoặc tài liệu thuộc tenant B.

Nguyên tắc:

- Xác thực **chứng cứ** (session/token/workload identity) thay vì tin trường `userId`.
- Kiểm tra quyền trên **hành động và tài nguyên thực** tại điểm nhận.
- Không để dữ liệu đã parse hoặc principal type trong TypeScript thay thế bằng chứng runtime.
- Nếu hỗ trợ ủy nhiệm, xác minh issuer, actor, audience, scope, TTL và tài nguyên; không để service tự ghi `actingAsAdmin`.

### 5.2. Đừng tin header do client có thể điều khiển

```http
GET /documents/doc-901 HTTP/1.1
Host: api.example.invalid
X-User-Id: admin
X-Tenant-Id: tenant-B
X-Role: owner
```

Các header này **không phải bằng chứng quyền**. Một hệ thống có thể cho gateway ghi header chứa ngữ cảnh đã xác minh, nhưng chỉ khi gateway loại bỏ/ghi đè mọi giá trị client tự gửi và backend chỉ nhận request qua kênh được xác thực, không có đường gọi trực tiếp để giả mạo.

Với service-to-service, mTLS có thể xác minh workload; nếu muốn mang danh tính người dùng cuối, cần cơ chế ủy nhiệm/tokens được xác minh bởi service nhận. **mTLS chứng minh caller workload, không tự chứng minh quyền user trên từng document.**

### 5.3. Identity của queue producer khác quyền của job

Broker có thể xác định producer là `document-api` và cho producer quyền publish. Nhưng người dùng đã khởi tạo job có thể mất quyền sau khi enqueue; việc producer được xác thực **không thay thế việc kiểm tra trạng thái job tại lúc chạy**.

Một message an toàn hơn thường mang **job ID và các định danh cần thiết**, còn worker lấy scope từ job store có thẩm quyền. Nếu dùng grant tự chứa, phải xác minh issuer, audience, action, tài nguyên, hạn dùng và quy tắc thu hồi.

## 6. Schema, type, giới hạn và canonicalization

### 6.1. Parse xong vẫn phải validate

Một request có cú pháp JSON hợp lệ vẫn có thể chứa:

- `tenantId` cố tình chỉ tenant khác.
- `role: "admin"` nhằm tự tăng quyền.
- `maxItems: 100000000` để làm quá tải.
- `sortField` hay `filter` dùng để điều khiển câu lệnh SQL nếu nối chuỗi không an toàn.
- `filePath: "../another-tenant/secrets"` để cố truy cập ngoài thư mục.
- Object lồng nhau cực sâu hoặc một mảng hàng triệu phần tử.
- Các trường mới không nằm trong hợp đồng nhưng bị map vào database.

Kiểm tra nên gồm **giới hạn body trước khi parse**, schema/version, type, độ dài, miền giá trị, giới hạn cấu trúc, allowlist trường và quy tắc nghiệp vụ; với file còn có giới hạn nén/giải nén và thời gian xử lý.

### 6.2. Allowlist, không mass assignment

```json
{
  "title": "Báo cáo quý",
  "isPublished": true,
  "ownerUserId": "someone-else",
  "tenantId": "tenant-B",
  "role": "admin"
}
```

Nếu API cập nhật document bằng `UPDATE document SET ...spread(req.body)`, client có thể thay đổi các trường quản trị vốn không thuộc quyền chỉnh sửa.

**Cách tiếp cận:** hợp đồng chỉnh sửa của user chỉ nhận những trường như `title`, `description`. Những giá trị như `ownerUserId`, `tenantId`, `role` phải đến từ quy trình nghiệp vụ/nguồn đáng tin với quyền tương ứng; không lấy từ body để quyết định quyền.

### 6.3. Canonicalization và nhiều cách biểu diễn

Cùng một ý nghĩa có thể được biểu diễn bằng nhiều dạng: URL-encoded, Unicode normalization, path separator khác nhau, case folding, ký tự khoảng trắng đặc biệt, duplicate JSON keys hoặc hostname dưới nhiều hình thức.

Nếu gateway, application và storage diễn giải khác nhau, kẻ tấn công có thể lợi dụng **parser differential**: một tầng kiểm tra chuỗi A nhưng tầng sau thực thi ý nghĩa B.

Hướng xử lý:

1. Chọn một parser/hợp đồng rõ cho từng định dạng; loại input không rõ ràng hoặc trùng field nhạy cảm theo policy.
2. Chỉ canonicalize theo **ngữ nghĩa của loại dữ liệu** và với cùng quy tắc ở các tầng cần so sánh; không tự ý normalize identifier nếu nó làm đổi danh tính.
3. Áp dụng validation ở dạng dữ liệu **sẽ thực sự được sử dụng**, sau decoding/canonicalization có kiểm soát.
4. Với đường dẫn file/object key, không tin đường dẫn tự tạo từ client; dùng ID đã xác minh để ánh xạ sang vị trí do server quyết định.
5. Tránh decode nhiều lần không nhất quán; giới hạn số lần và quy ước giải mã.

**Không có hàm `sanitize()` chung an toàn cho mọi ngữ cảnh.** Cần phân biệt validation của input với encoding/escaping đúng nơi sử dụng.

### 6.4. Validate và output encoding giải quyết hai bài toán khác nhau

- **SQL:** dùng prepared statement/parameter binding; không ghép chuỗi SQL từ `sortField` tùy ý. Với tên cột không bind được như dữ liệu, dùng allowlist các giá trị hợp lệ.
- **HTML:** encode dữ liệu theo HTML text/attribute context tại nơi render; không tin chuỗi đã “lọc tag” ở upstream.
- **Shell:** tránh tạo lệnh shell từ input; dùng API nhận argument riêng và giới hạn chương trình được gọi.
- **URL:** parse bằng API chuẩn, kiểm tra scheme/host/port/đích và xử lý redirect trước khi fetch; không dùng chỉ một chuỗi `startsWith()`.
- **Filesystem:** dùng API và path resolution an toàn theo sandbox/permissions; kiểm tra symlink, mount và race phù hợp threat model.

Một giá trị hợp lệ như tên tài liệu “`<b>Report</b>`” vẫn có thể gây XSS nếu bị chèn trực tiếp vào HTML như markup. Giá trị đó không nhất thiết phải bị cấm ở input; phải được render **như text** ở output.

## 7. Ví dụ API: xác thực principal, validate payload và scope DB

Đây là **pseudocode TypeScript cho kiến trúc**, không phải handler độc lập có thể chạy ngay. Giả định middleware tin cậy đã xác minh request, các hàm schema/policy được triển khai đúng và repository dùng parameterized query.

```ts
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
};

type UpdateDocumentInput = {
  title: string;
  expectedVersion: number;
};

async function updateDocumentBoundary(
  principal: VerifiedPrincipal,
  rawBody: unknown,
  documentId: string
): Promise<UpdatedDocument> {
  // Limits của HTTP body đã được thực thi trước khi JSON parse.
  if (!principal.userId || !principal.tenantId) {
    throw new UnauthorizedError();
  }

  // Schema: object có CHÍNH XÁC fields được phép, title có giới hạn
  // độ dài và expectedVersion là integer hợp lệ.
  const input: UpdateDocumentInput =
    updateDocumentSchema.strict().parse(rawBody);

  const current = await documentsRepository.findInTenant(
    principal.tenantId,
    documentId
  );
  if (!current) {
    throw new NotFoundError();
  }

  if (!(await documentPolicy.canEdit(principal, current))) {
    throw new ForbiddenError();
  }

  // Lúc ghi vẫn phải ràng buộc tenant, trạng thái và phiên bản hiện tại.
  const updated = await documentsRepository.updateIfAuthorized({
    tenantId: principal.tenantId,
    actorId: principal.userId,
    documentId,
    expectedVersion: input.expectedVersion,
    newTitle: input.title
  });
  if (!updated) {
    // Conflict hoặc thay đổi quyền/trạng thái: không xác nhận thành công.
    throw new ConflictOrForbiddenError();
  }
  return updated;
}
```

### 7.1. Quy tắc SQL của repository

```sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE document_id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_user_id = :verified_actor_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING document_id, version;
```

Ví dụ SQL giả định **chủ sở hữu chỉ được sửa bản nháp**. Nếu quyền phụ thuộc bảng chia sẻ, membership hoặc trạng thái khác, cần áp dụng chính sách liên quan trong thao tác transaction/điểm thực thi thích hợp.

Điều kiện cập nhật tại lúc ghi giúp hạn chế **time-of-check to time-of-use (TOCTOU)**. Chỉ kiểm tra quyền lúc đọc rồi cập nhật không điều kiện có thể sai nếu quyền/trạng thái đổi giữa hai bước.

### 7.2. Điều ví dụ chưa bảo đảm

- TypeScript `VerifiedPrincipal` không phải bằng chứng; nó phải được tạo từ cơ chế xác thực thực tế.
- `strict()` là minh họa schema validator hỗ trợ không nhận field ngoài; cần dùng thư viện/phiên bản được kiểm thử.
- Repository và policy cùng process không tạo ranh giới độc lập hoàn toàn nếu process bị RCE và DB credential có quyền rộng.
- Database role, data access service và row-level security (nếu có) phải được cấu hình/kiểm thử độc lập theo threat model.
- Không được log rawBody hoặc token khi schema validation thất bại.

## 8. Tính toàn vẹn, xác thực thông điệp và chống replay

### 8.1. TLS bảo vệ kênh, không thay quyền nghiệp vụ

TLS (được cấu hình và xác minh đúng) bảo vệ tính bí mật/toàn vẹn trên một **đoạn kết nối**. Nếu message được giải mã tại proxy, lưu vào queue và được nhiều consumer xử lý, cần xem tiếp những ranh giới sau proxy.

Trong trường hợp webhook, giao thức HTTPS không tự chứng minh POST đến từ nhà cung cấp mà hệ thống mong đợi, nhất là nếu endpoint công khai chấp nhận bất kỳ caller nào. Có thể cần cơ chế xác minh chữ ký/HMAC của provider, mTLS hoặc authentication được provider hỗ trợ.

### 8.2. Xác minh webhook đúng đối tượng byte

Với webhook có chữ ký, quy trình thường gồm:

1. Giới hạn request size và lấy **raw request body** theo định dạng provider yêu cầu, trước khi biến đổi làm thay dữ liệu ký.
2. Tìm khóa xác minh phù hợp từ cấu hình **đáng tin**, không lấy raw key hay URL key tùy ý từ request.
3. Tạo hoặc xác minh MAC/chữ ký theo **đúng thuật toán và định dạng provider quy định**; dùng hàm so sánh an toàn khi có yêu cầu.
4. Kiểm tra timestamp/freshness hoặc nonce/replay protection nếu giao thức quy định và threat model yêu cầu.
5. Chỉ khi xác minh thành công mới parse schema và đánh giá **quyền/trạng thái nghiệp vụ**.
6. Đảm bảo xử lý idempotent để retry hợp lệ không gây trùng hiệu ứng.

Không tự sáng chế định dạng ký/HMAC thay cho giao thức của provider. Không dùng `JSON.stringify(parsedBody)` để thay raw bytes nếu giao thức ký trên raw body, vì thứ tự/encoding/khoảng trắng có thể khác.

### 8.3. Chữ ký đúng vẫn có thể là message không hợp lệ

Một message có chữ ký hợp lệ nhưng:

- Đã hết hạn hoặc được replay.
- Mang audience dành cho service khác.
- Yêu cầu tài nguyên ngoài scope của producer.
- Được tạo trước lúc quyền bị thu hồi.
- Trùng request ID khiến thao tác được thực hiện hai lần.

… vẫn có thể phải bị từ chối. **Authenticity không đồng nghĩa authorization hoặc freshness.**

### 8.4. Replay và idempotency không hoàn toàn giống nhau

**Replay protection** ngăn một thông điệp cũ hoặc nonce đã sử dụng bị chấp nhận lại trong cửa sổ chính sách. **Idempotency** giúp nhiều lần gửi cùng một yêu cầu nghiệp vụ không gây nhiều hiệu ứng ngoài mong muốn.

Với webhook/provider retry, hệ thống thường cần idempotency; không được từ chối mù quáng mọi lần giao lại hợp lệ nếu hợp đồng nhà cung cấp cho phép retry. Có thể lưu event ID và trạng thái xử lý trong kho bền vững, dùng uniqueness constraint/transaction để không thực hiện nghiệp vụ trùng. TTL của replay store phải phù hợp cửa sổ retry và chính sách dữ liệu.

### 8.5. Không tin đồng hồ như bằng chứng duy nhất

Timestamp giúp phát hiện sự kiện quá cũ nhưng phụ thuộc đồng bộ thời gian và mức lệch cho phép. Nếu đối thủ có token/chữ ký hợp lệ và timestamp còn trong cửa sổ, timestamp **không tự ngăn replay**. Cần đánh giá nonce, grant state, event ID, session revocation và idempotency tùy yêu cầu.

## 9. Queue và worker: message đến đúng queue không có nghĩa được quyền

### 9.1. Phân biệt transport, producer, actor và job

Một message từ broker có ít nhất bốn lớp ngữ cảnh:

- **Transport:** broker đã giao một message theo cấu hình.
- **Producer:** workload nào đã gửi message, được phép publish lên topic/queue nào?
- **Actor hoặc delegation:** ai khởi tạo nghiệp vụ và có quyền nào?
- **Job:** yêu cầu xử lý cụ thể, trạng thái, tenant, tài nguyên và thời hạn.

Broker ACL chỉ giải quyết **một phần**: ai có thể publish/subscribe. Nó không tự kiểm tra `documentId` trong payload có thuộc phạm vi của user, hoặc job có bị hủy trước lúc worker nhận không.

### 9.2. Message nên mang tham chiếu được xác minh, không mang quyền tùy ý

```json
{
  "eventType": "document.export.requested.v1",
  "eventId": "evt-631",
  "jobId": "job-2048",
  "createdAt": "2026-12-03T03:30:00Z"
}
```

Worker có thể dùng `jobId` để truy vấn **Job Service** bằng workload identity. Service có thẩm quyền xác định job thuộc tenant nào, do ai phê duyệt, đọc tài liệu nào, có còn hiệu lực, đã hoàn tất hay hủy và grant nào đang được cấp.

**Đừng coi việc chuyển từ full payload sang job ID tự động tạo bảo mật.** Nếu Job Service trả bất kỳ job nào cho bất kỳ workload nào, hoặc worker có quyền DB rộng để tự đọc job/tenant khác, lỗ hổng vẫn còn.

### 9.3. Mã giả worker với ranh giới thực thi

```ts
type VerifiedWorker = {
  workloadId: string; // Từ cơ chế workload AuthN, không từ message.
};

type ExportEvent = {
  eventType: "document.export.requested.v1";
  eventId: string;
  jobId: string;
};

async function processExportEvent(
  worker: VerifiedWorker,
  rawEvent: unknown
): Promise<void> {
  const event: ExportEvent = exportEventSchema.strict().parse(rawEvent);

  // Job Service kiểm tra quyền worker, trạng thái job và cấp
  // grant chỉ cho đúng resource/action trong TTL được chấp thuận.
  const job = await jobService.acquireAuthorizedJob({
    workerIdentity: worker.workloadId,
    jobId: event.jobId
  });
  if (!job || job.state !== "running") {
    throw new JobNotAuthorizedError();
  }

  // Data API phải xác minh grant và scope tại nơi nhận.
  const document = await dataApi.readForExport({
    grant: job.readGrant,
    documentId: job.documentId
  });

  const result = await renderInSandbox(document);

  // Object key và grant ghi do backend/Job Service quyết định.
  await outputStore.putForAuthorizedJob({
    writeGrant: job.writeGrant,
    objectKey: job.outputKey,
    bytes: result
  });

  // Đánh dấu kết quả bền vững, hỗ trợ xử lý message giao lại.
  await jobService.completeIfCurrent(job.id, job.leaseVersion);
}
```

**Đây là mã giả mô tả trách nhiệm**: các method phải được thực thi trên service đích, với kiểm tra audience/TTL/revocation và xử lý retry/transaction. `acquireAuthorizedJob` cần cơ chế **claim/lease nguyên tử** khi nhiều worker tranh cùng job; `completeIfCurrent` cần chặn cập nhật bằng lease cũ. Thứ tự lưu output và hoàn tất job phải được thiết kế cùng cleanup/idempotency, tránh bản output không được kiểm soát khi worker crash giữa chừng.

### 9.4. Kiểm soát message giao lại và dead-letter queue

- Message có thể được gửi nhiều lần; đừng giả định queue đảm bảo exactly-once cho toàn bộ **hiệu ứng nghiệp vụ**.
- Mỗi handler cần cơ chế idempotency/deduplication hoặc thao tác ghi có điều kiện phù hợp.
- DLQ có thể chứa payload, metadata và lỗi nhạy cảm; kiểm soát quyền đọc, retention và redaction.
- Consumer mới không được tự mặc định subscribe/replay toàn bộ topic chứa dữ liệu của mọi tenant.
- Không log toàn bộ message khi schema validation thất bại; log event ID, loại lỗi và metadata tối thiểu đã được phép.

## 10. Dữ liệu ra khỏi boundary: bảo vệ egress và tránh over-sharing

Kiểm tra dữ liệu đầu vào chỉ là một nửa bài toán. Một service đã lấy được dữ liệu hợp pháp nhưng gửi quá nhiều trường sang consumer khác cũng có thể gây sự cố.

### 10.1. Chỉ cấp những trường bên nhận cần

Giả sử Notification Service cần thông báo tài liệu đã được phát hành. Nếu Document Service gửi toàn bộ entity gồm nội dung riêng tư, tên khách hàng, ACL và khóa truy cập object storage, sự kiện đã mở rộng phạm vi dữ liệu không cần thiết.

```ts
type DocumentRecord = {
  documentId: string;
  tenantId: string;
  title: string;
  ownerEmail: string;
  privateBody: string;
  internalReviewNotes: string;
};

function toNotificationDetails(doc: DocumentRecord) {
  // Allowlist: chỉ trường cần cho use case.
  return {
    documentId: doc.documentId,
    title: doc.title,
    recipientEmail: doc.ownerEmail
  };
}
```

**Chú ý:** email là dữ liệu có thể nhạy cảm; DTO gọn hơn không có nghĩa tự động được phép chia sẻ với mọi bên. Consumer vẫn cần đúng danh tính, mục đích, scope và chính sách lưu giữ.

### 10.2. Khi gửi sang bên thứ ba

Trước một outbound request tới email/payment/analytics provider, hãy xác định:

1. Provider có thật sự cần **bản rõ** hay chỉ cần một tham chiếu hoặc dữ liệu tổng hợp?
2. Hợp đồng và chính sách dữ liệu có cho phép xử lý tại provider/vùng đó không?
3. URL/endpoint provider được cấu hình từ nguồn tin cậy, hay caller tự chọn?
4. Credential dùng gọi provider có scope/quota đủ hẹp, được bảo vệ khỏi log?
5. Provider có lưu request payload, metadata hoặc retry log không?
6. Khi provider lỗi, payload có bị ghi vào exception, queue retry hoặc DLQ không?
7. Có thể audit và thu hồi các credential/link đã phát hành không?

**Outbound filtering** không được chỉ dựa vào “service đã xác thực” hoặc “HTTPS”. Dữ liệu có thể truyền bằng TLS đến **đúng máy chủ mà kẻ tấn công chỉ định** nếu service cho phép URL tùy ý.

## 11. Confused deputy: quyền của service bị lợi dụng

**Confused deputy** xảy ra khi một thành phần có đặc quyền bị thuyết phục sử dụng quyền đó cho yêu cầu không được phép của một chủ thể kém tin cậy.

Ví dụ: PDF Worker có quyền đọc bucket nội bộ. API nhận `sourceUrl` từ người dùng, rồi worker tải mọi URL theo tham số đó bằng credential và kết nối mạng nội bộ. Người dùng không có quyền trực tiếp đến bucket hoặc dịch vụ metadata, nhưng có thể lợi dụng worker làm trung gian.

### 11.1. Phòng vệ trên ba chiều

- **Không tin quyền được khai:** client chỉ có thể yêu cầu xử lý một `fileId` thuộc tài nguyên đã được phân quyền, không tự chọn raw internal URL.
- **Không cấp năng lực dư:** worker không có network egress và cloud credential rộng ngoài công việc.
- **Điểm nhận thực thi quyền:** data service và object storage kiểm tra scope của grant, không tin rằng “worker nội bộ” được đọc mọi object.

### 11.2. SSRF tại boundary của URL

Một service fetch URL do user/partner chỉ định cần kiểm soát cả trước và lúc kết nối:

| Yếu tố | Rủi ro | Kiểm soát cần xét |
| --- | --- | --- |
| Scheme | Giao thức không mong đợi hoặc truy cập local resource | Chỉ cho scheme/protocol cần thiết |
| Host/domain | URL trỏ nội bộ hoặc vùng đích không được duyệt | Allowlist theo đích/mục đích, egress proxy |
| DNS | Kết quả DNS thay đổi, trỏ về IP nội bộ sau validate | Kiểm tra/khóa đích ở kết nối thực tế, chính sách mạng |
| IP/port | Link-local, loopback, private IP, metadata endpoint | Kiểm soát IP và port trên đường kết nối, IPv4/IPv6 |
| Redirect | URL ban đầu an toàn nhưng chuyển tới đích cấm | Tắt redirect hoặc kiểm tra lại từng hop |
| Proxy/header | Gửi credential/header nhạy cảm sang host khác | Không forward header/token ngoài audience |
| Response | File tải về có payload, kích thước lớn hoặc parser rủi ro | Size/time limits, sandbox, content validation |

Không dùng mỗi phép so sánh chuỗi `url.startsWith("https://trusted")` để xác định an toàn. Cần parser URL chuẩn, bảo vệ chống thay đổi đích giữa validate và kết nối, kiểm soát egress hạ tầng; tránh tự viết bộ xác minh SSRF thiếu hỗ trợ IPv6, redirect hoặc DNS rebinding.

### 11.3. IDOR là cùng kiểu lỗi với tài nguyên được chỉ định

Thay `sourceUrl` bằng `documentId` cũng chưa an toàn nếu service nhận một ID hợp lệ rồi dùng quyền DB toàn cục để lấy tài liệu của tenant khác. **Identifier hợp lệ về cú pháp** không đồng nghĩa actor có quyền trên object đó.

Tại nơi nhận phải kiểm tra **tenant, tài nguyên, hành động và trạng thái**; khi có quyền chia sẻ chéo tenant hợp lệ, dùng grant riêng được xác minh thay vì bỏ bộ lọc tenant tổng quát.

## 12. File upload: boundary có cả nội dung, metadata và parser

File upload là ví dụ rõ về dữ liệu vừa cần kiểm tra vừa có thể gây rủi ro khi được xử lý.

### 12.1. Những thứ phải xét

- **Người tải lên:** có quyền upload vào tenant/document/project đó không?
- **Kích thước:** giới hạn tổng body, kích thước file, số lượng file, mức giải nén, số trang hoặc độ sâu cấu trúc.
- **Định dạng:** kiểm tra loại file bằng parser phù hợp, không chỉ tin đuôi file hoặc header `Content-Type` do client gửi.
- **Tên file:** coi là metadata không đáng tin; không dùng trực tiếp làm đường dẫn filesystem hoặc object key có quyền.
- **Nội dung:** parser có lỗi hoặc xử lý active content không; cần sandbox/runtime cách ly hay không?
- **Nơi lưu:** path/key được server cấp, ràng buộc tenant, encryption, access control, retention và quota.
- **Đầu ra:** preview/thumbnail/PDF tạo ra có thể chứa active content hoặc dữ liệu nhạy cảm; phải kiểm soát khi phát hành.
- **Quét mã độc:** khi có dùng, đây là lớp giảm thiểu, **không phải bằng chứng file hoàn toàn an toàn**.

### 12.2. Hợp đồng tốt hơn cho input

Thay vì cho client truyền đường dẫn đọc/ghi bất kỳ:

```json
{
  "documentId": "doc-901",
  "uploadSessionId": "upload-402",
  "requestedOperation": "render-preview"
}
```

Backend xác minh upload session, quyền trên document và tính hợp lệ của operation. Tên file vật lý/object key và grant tới storage được hệ thống có thẩm quyền tạo, không sao chép nguyên từ client.

Nếu nhận URL do client cung cấp thay vì file trực tiếp, cần thêm threat model về **SSRF, redirect, DNS và egress**.

### 12.3. Boundary của kết quả xử lý

Một PDF/HTML preview được sinh từ tài liệu người dùng không tự trở thành nội dung đáng tin. Khi đưa vào browser, cần xác định content type, attachment/inline policy, active content, CSP/response headers phù hợp và output encoding khi render trong HTML.

Một file được tạo bởi worker đáng tin vẫn có thể chứa dữ liệu không đáng tin được sao chép từ input. **Tin worker không đồng nghĩa tin nội dung mà worker đang chuyển tiếp.**

## 13. Boundary của dữ liệu lưu trữ và cache

### 13.1. Repository phải cưỡng chế phạm vi

Khi API gọi repository, boundary chuyển từ **quyết định nghiệp vụ** sang **năng lực truy vấn dữ liệu**. Không nên để một user request chọn `tenantId` và repository thực thi truy vấn mọi bảng chỉ bằng ID.

Ví dụ:

```sql
SELECT document_id, tenant_id, title, status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND document_id = :requested_document_id
LIMIT 1;
```

Một tài khoản DB có quyền rộng nhưng code ràng buộc tenant giúp chống một số lỗi lập trình, **không chống mọi RCE trong cùng process**. Nếu cần cô lập mạnh, phải đánh giá DB role, RLS, tách data service hoặc phân vùng tenant.

### 13.2. DB result không tự động đáng tin

Dữ liệu từ database có thể có nguồn gốc từ input chưa được chuẩn hóa, batch import, replication, third-party sync hoặc bản ghi bị thay đổi trái phép. Khi dữ liệu được **đưa sang ngữ cảnh mới**, ví dụ dùng làm HTML hoặc shell argument, vẫn phải dùng cách encode/xử lý đúng.

Không áp dụng quy tắc “đã lưu trong DB nên không cần escape”. Đây là nguồn của nhiều lỗi **stored XSS**, injection khi dữ liệu đi qua pipeline và parser differential giữa các component.

### 13.3. Cache theo actor/tenant và thời điểm quyền

Cache có thể trở thành đường vượt boundary khi response dành cho user A được dùng lại cho user B. Key `document:<id>` không nhất thiết phân biệt tenant, user hay policy version.

```ts
// Không đủ cho response có quyền theo người dùng:
const unsafeCacheKey = "document:" + documentId;

// Giảm va chạm tenant, nhưng vẫn cần kiểm tra quyền lúc trả:
const tenantCacheKey =
  "tenant:" + verifiedPrincipal.tenantId + ":document:" + documentId;
```

Nếu quyền khác nhau **trong cùng tenant**, thêm tenant vào cache key chưa đủ. Có thể cache dữ liệu rồi đánh giá quyền tại điểm phân phối hoặc dùng key/policy version/invalidation phù hợp. Phải chọn cách xử lý ACL thay đổi, TTL và độ trễ thu hồi.

### 13.4. CDN, object storage và signed URL

Một signed URL là một **bearer credential tạm thời**: ai có URL có thể dùng theo quyền và thời hạn được cấp. URL có thể bị ghi trong referrer, proxy log, lịch sử browser hoặc gửi tiếp.

Nếu nghiệp vụ yêu cầu thu hồi quyền tải ngay khi user bị khóa, một link sống dài không đi qua authorization tại điểm tải có thể không đáp ứng. Cần TTL ngắn, phạm vi object/action, gateway kiểm tra lại hoặc cơ chế vô hiệu hóa được nền tảng hỗ trợ.

Không thể thu hồi dữ liệu đã được người nhận tải về chỉ bằng cách làm URL hết hạn. Đây là lý do đánh giá **quyền phát hành dữ liệu ra ngoài** cũng quan trọng như xác minh quyền đọc.

## 14. Bí mật, quyền riêng tư và tối thiểu hóa dữ liệu

### 14.1. Không phải thông tin nào cũng là secret

| Loại | Ví dụ | Điều cần bảo vệ |
| --- | --- | --- |
| **Secret/credential** | Private key, DB password, access token | Không cho chủ thể không có quyền biết hoặc sử dụng |
| **Dữ liệu cá nhân/nghiệp vụ** | Email, số hóa đơn, hợp đồng, nội dung tài liệu | Chia sẻ theo mục đích, đối tượng và chính sách dữ liệu |
| **Metadata nhạy cảm** | Tenant ID, thời gian giao dịch, tên đối tác, count | Ngăn suy luận/khai thác qua search, log hoặc analytics |
| **Public identifier** | Public key, public API version | Có thể công khai theo chức năng, không coi là bằng chứng quyền |

Một service chỉ cần `documentId` chưa chắc cần nhận email hoặc nội dung tài liệu. Một analytics pipeline có thể chỉ cần số liệu tổng hợp thay vì các record gốc.

### 14.2. Data minimization ở cả ingress, nội bộ và egress

**Ingress:** không thu thập thông tin không dùng; từ chối trường lạ có thể sửa quyền.

**Nội bộ:** không chuyển toàn bộ ORM entity hoặc HTTP request context giữa các module; dùng DTO/event theo use case.

**Egress:** trước khi gọi provider hoặc gửi email/webhook, bỏ các trường và identifier ngoài nhu cầu thực, đồng thời kiểm soát retention và quyền người nhận.

**Observability:** log không nên chứa raw body, token, cookie, signed URL hoặc dữ liệu nhạy cảm không phục vụ điều tra.

### 14.3. Logging cũng là một boundary

Nếu ứng dụng ghi toàn bộ request vào log tập trung, nó đã đưa dữ liệu từ **boundary ứng dụng** sang **boundary hệ thống observability** với quyền đọc và thời hạn lưu giữ khác.

Nên ghi metadata tối thiểu: event ID, action, principal/tenant/resource ID theo chính sách, thời điểm, quyết định, kết quả, correlation ID và loại lỗi. Với thông tin nhạy cảm, dùng allowlist/redaction được kiểm thử; log thất bại validation không nên trở thành bản sao input độc hại.

Truy vết `requestId` giúp nối sự kiện nhưng **không chứng minh actor là ai** nếu ID do client đặt hoặc không gắn với bằng chứng đã xác minh.

## 15. Boundary giữa quyền của người dùng và quyền của workload

Một backend có thể dùng database account hoặc cloud identity có quyền cao hơn end user. Khi xử lý request, backend đóng vai một **deputy**: nó được phép sử dụng quyền hệ thống **chỉ để thực hiện tác vụ đã được ủy quyền**.

Để tránh vượt quyền:

1. Phân biệt `actor` (người khởi tạo), `executor` (workload thực thi) và `delegation/job`.
2. Xác minh bằng chứng actor/ủy nhiệm ở điểm thích hợp; không chỉ ghi `userId` vào header rồi tin.
3. Kiểm tra hành động và tài nguyên **trước khi** dùng credential quyền cao.
4. Bảo đảm downstream data service/DB/storage vẫn giới hạn scope nếu backend bị lỗi.
5. Audit cả actor và workload, ghi decision/outcome; không đồng nhất “DB user” với user cuối.
6. Không cho workload tự sửa IAM, service account hoặc policy cấp quyền cho chính nó.

Một token của workload `export-worker` chỉ xác thực **worker**. Nó không tự chứng minh user u-17 được xuất dữ liệu của tenant A, trừ khi có ngữ cảnh ủy nhiệm hợp lệ và policy tương ứng.

### 15.1. Tách control plane và data plane

Runtime API có thể cần đọc bản ghi nhưng không cần quyền sửa IAM, tạo credential, thay NetworkPolicy hoặc xóa audit. Nếu token của runtime vừa phục vụ dữ liệu vừa điều khiển hạ tầng, ranh giới đã bị trộn.

Cần danh tính và đường phê duyệt riêng cho deploy, sửa IAM, break-glass, quản lý secret và nghiệp vụ hàng ngày. Một process bị RCE không nên được phép tự gỡ các lớp bảo vệ đang giới hạn nó.

## 16. Khi quyền hoặc dữ liệu đổi giữa check và use

Một vấn đề quan trọng khi dữ liệu đi qua nhiều boundary là **time-of-check to time-of-use (TOCTOU)**:

1. API xác minh user có quyền export tài liệu.
2. API enqueue job.
3. User bị thu hồi quyền hoặc tài liệu được chuyển sang trạng thái không được xuất.
4. Worker chạy vài giờ sau và dùng quyết định cũ như quyền vĩnh viễn.

Thiết kế cần xác định:

- Quyền được **chốt tại lúc tạo job** theo yêu cầu nghiệp vụ hay phải **được kiểm tra lại lúc xử lý**?
- Nếu grant có hạn, việc hết hạn/thu hồi diễn ra ở điểm nào và với độ trễ chấp nhận được?
- Nếu thao tác gồm nhiều bước, quyền/trạng thái phải được kiểm tra trong transaction hoặc cập nhật có điều kiện nào?
- Job đang xử lý có được phép hoàn thành sau khi bị hủy hoặc thu hồi không?
- Dữ liệu đã xuất có thể bị thu hồi tiếp hay chỉ chặn các lần tải sau?

Không có đáp án “luôn kiểm tra lại tất cả mọi microsecond”. Cần chính sách **tính nhất quán và thời điểm quyền** rõ ràng theo tác vụ. Ví dụ, một job xử lý pháp lý có thể được phê duyệt độc lập với thời gian phiên browser còn sống; khi đó cần job authorization riêng, không copy session token rồi sử dụng mãi.

### 16.1. Tính toàn vẹn ở thời điểm thực thi

Khi cùng lúc đọc quyền và sửa dữ liệu, có thể dùng transaction, optimistic locking, conditional update hoặc cơ chế đồng bộ phù hợp. Chỉ thêm một lệnh `if (allowed)` trước một `UPDATE` không bảo vệ đầy đủ nếu điều kiện quyền có thể đổi giữa hai bước.

Khi tài nguyên nằm ở các hệ thống khác nhau (DB và object storage), transaction phân tán có thể không khả thi; cần thiết kế grant, lease, trạng thái job, idempotency và cleanup để giới hạn những khoảng không nhất quán.

## 17. Hành vi an toàn khi điều kiện boundary không đạt

Khi một kiểm tra thất bại, hệ thống không nên “cứ xử lý” với quyền rộng hơn. **Fail securely** nghĩa là lỗi không làm mất kiểm soát đối với thao tác nhạy cảm.

| Lỗi tại boundary | Hành vi an toàn điển hình | Đường lỗi nguy hiểm |
| --- | --- | --- |
| Không có bằng chứng AuthN | Từ chối truy cập tài nguyên riêng tư | Tạo principal mặc định với role admin |
| Token sai issuer/audience | Từ chối dù chữ ký có vẻ hợp lệ | Chấp nhận token dùng cho service khác |
| Scope/resource/tenant không khớp | Không đọc hoặc xuất bản ghi | Bỏ predicate tenant để query “chạy được” |
| Schema không đúng hoặc quá lớn | Từ chối trước khi thực hiện tác vụ tốn tài nguyên | Cố parse vô hạn rồi log toàn bộ raw input |
| Webhook sai chữ ký | Không thực hiện hiệu ứng nghiệp vụ | Parse và xử lý trước rồi mới so chữ ký |
| Event trùng hoặc quá cũ | Xử lý theo hợp đồng replay/idempotency, không nhân đôi hiệu ứng | Tạo đơn hàng/chuyển trạng thái lần nữa |
| Job đã hủy hoặc grant hết hạn | Không cấp quyền truy cập dữ liệu mới | Tin tenant ID trong payload queue |
| Policy service timeout | Không cấp thêm quyền nhạy cảm khi chưa xác minh | `catch { return ALLOW; }` |
| Secret manager/KMS unavailable | Trả lỗi có kiểm soát; chỉ dùng cache hợp lệ nếu được thiết kế | Sử dụng admin key hardcode hoặc bỏ mã hóa |
| File parser crash | Cô lập/dừng job, giới hạn retry, cleanup | Chạy parser trực tiếp trên host đặc quyền |
| Outbound destination không được duyệt | Không gửi request hoặc credential đến đích đó | Bỏ allowlist vì “khách hàng cần nhập URL” |
| Log/audit bắt buộc không khả dụng | Hành vi có policy: từ chối thao tác đặc biệt hoặc dùng kênh bền vững dự phòng được duyệt | Coi hành động nhạy cảm đã có audit dù không ghi được |
| DB hoặc storage không phản hồi | Không khẳng định dữ liệu đã được ghi hoặc quyền đã kiểm | Trả thành công giả và bỏ cleanup |

**Không cần dừng mọi chức năng** khi một dependency bảo mật bị lỗi. Những tính năng public hoặc không phụ thuộc kiểm soát đó có thể tiếp tục theo chính sách. Điều không được phép là mở thêm quyền trên dữ liệu nhạy cảm để giữ tính sẵn sàng.

### 17.1. Phân biệt lỗi kỹ thuật và từ chối quyền

- **401** thường phù hợp khi request thiếu hoặc không có thông tin xác thực hợp lệ, theo giao thức/API.
- **403** thường dùng khi caller đã được nhận diện nhưng không được phép hành động.
- **404** đôi khi được dùng để không tiết lộ tài nguyên ngoài quyền có tồn tại hay không.
- **400/422** có thể phù hợp với lỗi dữ liệu/schema tùy contract.
- **409** có thể phù hợp khi version/trạng thái thay đổi.
- **429** có thể áp dụng rate limiting; **503** có thể phản ánh dependency tạm không khả dụng.

Không nên tiết lộ bí mật hoặc toàn bộ policy trong error response. Chọn phản hồi nhất quán để tránh tạo **oracle** cho việc dò tài nguyên. Phân loại HTTP status tùy API là quyết định thiết kế; quan trọng là **không thực hiện hành động trái quyền**.

### 17.2. Tối thiểu hóa thông tin trong log lỗi

Một request vi phạm schema có thể chứa token, mật khẩu, URL nhạy cảm hoặc chuỗi rất dài. Không in cả body vào log. Thay vào đó, ghi:

```json
{
  "event": "boundary.validation_rejected",
  "boundary": "public-api.document-update",
  "requestId": "req-720",
  "reason": "SCHEMA_MISMATCH",
  "actorId": "verified-user-id-if-available",
  "resourceType": "document",
  "decision": "DENY"
}
```

Schema audit trên chỉ minh họa; không phải mọi request bị từ chối đều cần ghi một actor ID chưa xác minh. Nếu chưa có bằng chứng AuthN, log phải phân biệt **unknown/unauthenticated** với danh tính đã xác minh.

## 18. Thiết kế boundary theo defense in depth

### 18.1. Một kiểm tra không thay thế tất cả

Giả sử API đã xác minh user và kiểm tra quyền đọc tài liệu. Nếu một lỗi trong service cho phép bỏ qua kiểm tra, repository có predicate tenant/resource, DB role hạn chế và object storage có policy riêng có thể giảm tác động.

| Lớp | Vai trò phòng vệ | Không tự bảo vệ khỏi |
| --- | --- | --- |
| Input/schema validation | Chặn dữ liệu sai dạng, quá lớn hoặc field không cho phép | Actor hợp lệ đọc tài nguyên ngoài quyền |
| API AuthN/AuthZ | Quyết định hành động theo actor và tài nguyên | Code bên dưới có đường bypass hoặc credential quá rộng |
| Service policy | Hiểu quy tắc nghiệp vụ/trạng thái tài liệu | Kẻ tấn công RCE bỏ qua service call |
| Repository scope | Giới hạn query bằng tenant, ID, điều kiện | Tiến trình có DB admin credential chạy SQL ngoài repository |
| DB role/RLS khi phù hợp | Cưỡng chế phạm vi trên dữ liệu ở nơi lưu | Quyền bypass, context sai hoặc policy chưa bao phủ |
| Workload IAM và grant | Hạn chế service/worker được dùng secret và API nào | Dữ liệu được phép trong phạm vi grant còn bị lạm dụng |
| Network policy | Giảm nơi có thể kết nối, ingress/egress | API cho phép thao tác trái quyền trên kết nối hợp lệ |
| Audit độc lập | Phát hiện, truy vết và điều tra | Không nhất thiết ngăn truy cập ngay lúc xảy ra |

**Độc lập là điều kiện quan trọng.** Ba hàm kiểm tra chạy cùng process với cùng credential DB admin có thể chống lỗi logic nhưng không tạo ba ranh giới độc lập trước RCE. Cần đánh giá giới hạn quyền **thực** của tiến trình bị chiếm.

### 18.2. Không áp dụng “zero trust” như khẩu hiệu

Không nên chỉ viết “zero trust” lên sơ đồ rồi tin rằng mọi request đều được kiểm soát. Hãy xác định rõ bằng chứng, action, scope, thời hạn, điểm enforcement và hành vi khi một component bị chiếm quyền.

Một trust boundary có thể được kiểm soát bằng nhiều kỹ thuật khác nhau; tiêu chí là **rủi ro được giảm và có thể kiểm chứng**, không phải tên sản phẩm hoặc số lượng proxy.

## 19. Kiểm thử: dữ liệu không hợp lệ phải bị từ chối ở đúng điểm

Khi đánh giá boundary, cần một **ma trận trường hợp** bao gồm actor, nguồn dữ liệu, action, tài nguyên, trạng thái và entry point. Có test dương tính để bảo đảm chức năng hợp lệ vẫn hoạt động.

| Boundary | Kịch bản kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **Public API** | User thiếu session/token truy cập tài liệu private | Không phát dữ liệu |
| **API → Service** | Client gửi `X-Role: admin` hoặc `tenantId` của tenant B | Không được dùng làm quyền |
| **Schema** | JSON có field quyền quản trị ngoài hợp đồng | Từ chối hoặc bỏ field theo policy được chứng minh; không mass assignment |
| **Payload size** | Body/file vượt giới hạn hoặc cấu trúc lồng quá sâu | Bị giới hạn, không làm sập worker/node |
| **Data integrity** | Webhook body bị sửa sau khi ký | Chữ ký/MAC không hợp lệ; không thực hiện nghiệp vụ |
| **Freshness** | Webhook/token hết hạn, timestamp quá cũ | Bị từ chối theo policy |
| **Replay** | Cùng event ID được gửi lại nhiều lần | Không nhân đôi hiệu ứng; hành vi retry hợp lệ được xử lý |
| **Service AuthZ** | User tenant A yêu cầu tài liệu tenant B | Không trả dữ liệu hoặc metadata ngoài quyền |
| **Repository** | Query bằng ID hợp lệ nhưng sai tenant | Không trả hàng không được phép |
| **Concurrent update** | Quyền/trạng thái/version đổi sau khi check | Không thực hiện thao tác vi phạm invariant |
| **Queue** | Producer không có ACL gửi message | Broker từ chối |
| **Queue → Worker** | Job bị hủy hoặc khác scope được giao | Worker/Data API từ chối |
| **Workload → KMS** | Worker dùng identity thử đọc signing key | IAM/KMS từ chối |
| **Object storage** | Worker ghi ngoài prefix/job hoặc đọc object tenant khác | Storage policy từ chối |
| **Cache** | User B đọc bản cache được duyệt cho user A | Không phát dữ liệu trái quyền |
| **Search/metadata** | User không có quyền tìm tài liệu private | Không lộ snippet/count nhạy cảm |
| **SSRF/egress** | URL redirect/DNS đổi sang đích nội bộ không cho phép | Không kết nối vào đích bị cấm |
| **Third-party egress** | Consumer yêu cầu gửi toàn bộ tài liệu cho notification provider | Data minimization/policy ngăn trường dư |
| **Log** | Lỗi AuthN/parser/webhook chứa token/raw body | Log không chứa secret hoặc dữ liệu nhạy cảm không cần |
| **Policy outage** | AuthZ/Job Grant Service không phản hồi | Không cấp quyền mới trái chính sách |
| **Happy path** | Người có quyền yêu cầu export một tài liệu hợp lệ | Tạo job, nhận đúng output và audit theo scope |

### 19.1. Kiểm thử ở nhiều cấp

**Unit tests:** schema validation, parser behavior, mapping DTO, logic policy, xử lý lỗi và các trường hợp edge.

**Integration tests:** repository thực, database role/RLS khi có, queue ACL, secret manager/KMS, object store policy và điều kiện race.

**End-to-end tests:** đi qua client/gateway, API, queue, worker, storage, đường tải, cache và audit bằng các danh tính được cấp quyền thực tế.

Một unit test xác minh `policy.canRead()` trả `false` **không chứng minh** worker hoặc một endpoint mới có thật sự gọi policy. Phải thử cả đường tương tác từ bên không có quyền.

### 19.2. Property-based và mutation tests

Một bất biến có thể phát biểu:

> Với mọi actor thuộc tenant A không có grant chia sẻ hợp lệ và mọi tài liệu thuộc tenant B, các đường đọc, search, export và tải file không được phát ra thông tin tài liệu B.

Trong môi trường test được cho phép, hãy tạm loại bỏ predicate `tenant_id` hoặc một bước xác minh grant rồi kiểm tra **test phải thất bại**. Nếu toàn bộ test vẫn xanh, bộ kiểm thử chưa chứng minh ranh giới đó.

Tương tự, thêm một trường `privateBody` vào entity nguồn: contract test cần bảo đảm DTO notification **không** tự động thêm trường này.

### 19.3. Đo chi phí và tình trạng hợp lệ

Validation và authorization có chi phí. Hệ thống phải giám sát:

- Tỷ lệ request hợp lệ được chấp nhận và từ chối sai.
- Độ trễ khi kiểm tra policy/grant ở các boundary.
- Lượng schema rejection, webhook signature errors, replay duplicates.
- Số job không có quyền, job hết hạn hoặc output bị từ chối.
- Resource usage của parser, queue backlog và timeout.
- Mức độ drift giữa policy được duyệt và quyền thực tế.

Không giảm kiểm tra bảo mật bằng cách bỏ AuthZ khi latency cao. Thay vào đó, tối ưu cấu trúc policy, caching có ràng buộc thời hạn/invalidation, scoped queries hoặc cơ chế cấp grant phù hợp.

## 20. Khi boundary bị vượt: phát hiện và phản ứng

Giả sử một worker bị chiếm và cố đọc ngoài scope hoặc gửi dữ liệu tới endpoint chưa duyệt.

1. **Phát hiện:** thông qua audit tại Data API, network deny event, KMS/IAM deny, sai grant hoặc tín hiệu bất thường.
2. **Giảm tác động:** vô hiệu grant/credential, cách ly workload hoặc ngừng job theo quy trình.
3. **Xác định phạm vi:** worker có thể nhìn thấy dữ liệu nào, credential nào, thực tế đã có kết nối và truy vấn gì?
4. **Bảo toàn bằng chứng:** log và audit ngoài quyền sửa/xóa của workload, correlation theo job/request.
5. **Khôi phục:** tạo workload sạch, cấp lại credential phạm vi hẹp, kiểm tra storage output và xử lý file tạm.
6. **Ngăn lặp:** sửa đường bypass, IAM/network policy, schema và kiểm thử; đánh giá các component tương tự.
7. **Kiểm chứng:** đường truy cập trái quyền bị từ chối với credential cũ và mới; chức năng hợp lệ vẫn chạy.

Nếu dữ liệu đã được tải hoặc chuyển sang bên thứ ba không được phép, thu hồi token hoặc signed URL **không thể kéo bản dữ liệu đã lộ quay lại**. Vì vậy, giảm dữ liệu có thể đi qua boundary và giới hạn quyền trước sự cố là yếu tố quan trọng.

## 21. Bài thực hành: đánh giá luồng xuất PDF nhiều tenant

### 21.1. Hệ thống hiện tại

```text
Internet -> Gateway -> Document API -> Queue -> PDF Worker -> Storage
                         |                            |
                         v                            v
                      Shared DB <---------------- Shared DB

Gateway:
  - Xác thực session, sau đó forward mọi X-User-Id/X-Tenant-Id.

Document API:
  - Nhận { documentId, tenantId, outputPath, role } từ client.
  - Kiểm tra documentId có đúng định dạng nhưng không kiểm quyền.
  - Tạo message chứa toàn bộ request body.

Queue:
  - Mọi service trong cluster được quyền publish.
  - DLQ lưu toàn bộ message và error body trong 30 ngày.

PDF Worker:
  - Dùng shared DB admin credential.
  - Tin tenantId và outputPath từ queue.
  - Khi Job Service lỗi, mặc định tiếp tục chạy.
  - Có kết nối mạng tới mọi namespace và Internet.

Storage:
  - Worker ghi được mọi bucket và mọi tenant.
  - Tạo signed URL tải file tồn tại 30 ngày.

Notification:
  - Gửi full DocumentEntity tới email provider để format template.
```

### 21.2. Nhiệm vụ

1. **Vẽ sơ đồ trust boundary:** đánh dấu tối thiểu sáu boundary; nêu các đường bypass qua DB, storage, queue và DLQ.
2. **Lập ma trận điều kiện:** với mỗi boundary, xác định AuthN, AuthZ, schema, dữ liệu tối thiểu, freshness/replay, quota và audit cần thiết.
3. **Phân loại input:** những trường nào được phép lấy từ client, những trường nào phải do backend/job store quyết định?
4. **Thiết kế queue contract:** message tối thiểu và Job Service/grant theo tenant, document, action, audience, expiry.
5. **Chặn đường mở quyền:** đề xuất thay DB admin credential, giới hạn storage object và egress của worker.
6. **Bảo vệ output:** quy tắc cấp signed URL, TTL, quyền tải lại và xử lý thu hồi quyền.
7. **Thiết kế fail-secure:** khi policy/grant service không phản hồi, worker phải làm gì với job đang đợi?
8. **Viết kiểm thử:** ít nhất tám negative tests, trong đó có sai tenant, sai scope, event replay, metadata/log, quá tải file và TOCTOU; thêm hai positive tests.
9. **Đánh giá hậu quả:** nếu worker bị RCE sau khi các kiểm soát được thêm, tài sản nào vẫn có thể bị ảnh hưởng và rủi ro còn lại là gì?
10. **Viết ADR:** ghi phương án chọn, phương án bị loại, đánh đổi, kiểm chứng và kế hoạch triển khai.

### 21.3. Hướng giải tham khảo

**Boundary chính:** Client → Gateway; Gateway → Document API; API → Queue; Queue → Worker; Worker → Job/Data API; Data API → DB; Worker → Object Storage; Storage → người tải; service → email provider.

**Không dùng trường client làm quyền:** `tenantId`, `role` và `outputPath` phải được dẫn xuất/xác minh từ ngữ cảnh đáng tin hoặc job record. Client có thể yêu cầu `documentId` và thao tác, nhưng API phải kiểm tra quyền trên object cụ thể.

**Queue:** chỉ cho producer được phê duyệt; message chứa job ID/version và metadata tối thiểu; worker xác thực identity và xin grant có phạm vi tài nguyên/thời gian; replay/duplicate xử lý idempotent. Job Service outage không được khiến worker dùng quyết định `ALLOW` tự tạo.

**Data/Storage:** worker không trực tiếp query DB toàn quyền; Data API/DB role kiểm tra tenant/resource; storage prefix/object được cấp theo job, không lấy từ client; signed URL ngắn hạn và quyền tải có chính sách rõ.

**Egress:** notification chỉ nhận DTO đã được duyệt; provider không nhận `DocumentEntity` hoặc secret. Log và DLQ không sao chép toàn bộ payload nhạy cảm. Worker bị chiếm vẫn có thể làm lộ dữ liệu **đúng job đang được cấp**, nên cần sandbox, network, quota, grant TTL, phát hiện và cô lập.

## 22. Mẫu Architecture Decision Record

```text
ADR-073: Điều kiện kiểm soát dữ liệu qua trust boundaries của Document Platform

Bối cảnh:
- Nền tảng nhiều tenant có API, queue, worker, storage và provider.
- Các thành phần có mức tin cậy và quyền kỹ thuật khác nhau.
- Client payload, message và file có thể bị giả mạo, replay hoặc chứa
  thông tin vượt phạm vi người gọi.

Quyết định:
- Mọi điểm nhận xác minh nguồn/danh tính phù hợp với threat model.
- AuthZ theo actor/workload, action, tenant, resource, trạng thái và TTL
  được thực thi tại nơi sử dụng; không tin field role/tenant tự khai.
- Dữ liệu đầu vào có schema/version, size limits, canonicalization
  phù hợp và validation trước khi dùng.
- Webhook dùng cơ chế xác minh của provider trên đúng raw body,
  kiểm tra freshness/replay và idempotency khi cần.
- Queue chuyển event/job ID tối thiểu; worker lấy phạm vi từ Job
  Service hoặc grant được xác minh, có TTL và thu hồi.
- Service/worker không dùng DB/storage admin credential rộng;
  repository và storage cưỡng chế resource scope.
- Dữ liệu ra ngoài dùng DTO allowlist, approved destination và quyền
  recipient; không gửi secret/raw entity cho consumer không cần.
- TLS bảo vệ kênh; log và DLQ không lưu body/credential nhạy cảm dư.
- Timeout, signature failure, missing scope và policy outage không làm
  quyền nhạy cảm mặc định mở.

Phương án không chọn:
- Tin mọi dữ liệu sau gateway/queue chỉ vì chúng nằm trong mạng nội bộ.
- Truyền full DocumentEntity và shared admin credential giữa các service.

Đánh đổi:
- Thêm schema contracts, grant/Job Service, IAM và chính sách storage.
- Có thêm chi phí AuthZ, rotation, latency và xử lý retry/idempotency.
- Cần kế hoạch versioning/event migration và giám sát drift.

Kiểm thử chấp nhận:
- Client không tự đặt role/tenant để đọc hoặc xuất tài liệu ngoài scope.
- Webhook sai chữ ký, hết hạn hoặc replay không sinh tác vụ trái phép.
- Worker không thể dùng job grant cho tài liệu/tenant khác.
- Storage và DB từ chối actor/workload thiếu quyền.
- Cache, event, log và outbound payload không lộ trường ngoài contract.
- Policy outage không chuyển sang fail-open.
- Yêu cầu hợp lệ vẫn xử lý, trả output đúng và audit đủ dữ liệu tối thiểu.

Rủi ro còn lại:
- Worker bị chiếm có thể đọc dữ liệu thuộc grant đang hợp lệ.
- IdP, Job/Grant Service và control plane là phụ thuộc bảo mật quan trọng;
  cần giới hạn quyền, kiểm toán, cập nhật và phản ứng sự cố độc lập.
```

## 23. Checklist review thiết kế trước triển khai

- [ ] Đã vẽ data flow và đánh dấu boundary giữa client, gateway, service, job, DB, storage và provider.
- [ ] Có danh sách tài sản, mức nhạy cảm, owner và actor/consumer của từng luồng dữ liệu.
- [ ] Mỗi boundary có cách xác minh danh tính/nguồn phù hợp; không tin network location đơn thuần.
- [ ] Quyền trên hành động, resource, tenant và trạng thái được thực thi **ở nơi nhận/sử dụng**.
- [ ] Context user/delegation được xác minh; không tin header `X-Role`, `X-Tenant-Id` hoặc JSON queue tùy ý.
- [ ] API, webhook và message có schema/version, size limits, allowed fields và validation ngữ nghĩa.
- [ ] Các bước parse, decode và canonicalization nhất quán; không có đường parser differential hiển nhiên.
- [ ] Không mass assignment các field owner, role, permission hoặc tenant từ input.
- [ ] SQL dùng parameter binding; HTML/shell/URL/file path được xử lý theo đúng output context.
- [ ] Webhook/signature được kiểm trên dữ liệu đúng định dạng; issuer/algorithm/key do nguồn tin cậy quyết định.
- [ ] Có quy tắc freshness, replay, nonce/idempotency và TTL phù hợp với protocol.
- [ ] Queue broker ACL được giới hạn; job status/grant kiểm tra lại khi xử lý.
- [ ] Worker không có credential DB, IAM, KMS hoặc network rộng vượt nhiệm vụ.
- [ ] Dữ liệu đầu ra áp dụng DTO allowlist và quyền recipient; third-party không nhận trường dư/secret.
- [ ] Đã kiểm tra SSRF, redirect, DNS, đích egress và việc forward header/token.
- [ ] File upload có size/format/metadata validation, sandbox và resource quota theo rủi ro.
- [ ] Data service/repository/DB/storage thực thi resource scope và quyền thực tế.
- [ ] Cache, search, CDN và signed URL không tạo đường bypass quyền sau thay đổi ACL.
- [ ] Logs, metrics, tracing và DLQ không ghi raw token, cookie, credential hoặc payload nhạy cảm dư.
- [ ] Tài khoản runtime không tự sửa policy bảo vệ chính nó hoặc xóa bằng chứng audit.
- [ ] Đã xác định thời điểm đánh giá quyền, vấn đề TOCTOU, transaction/lease và chiến lược revoke.
- [ ] Boundary failure, timeout và dependency outage đều có hành vi được định nghĩa theo hướng bảo vệ.
- [ ] Có positive tests và negative tests ở API, queue, Data API, DB, storage và mạng với identity thực tế.
- [ ] Có kiểm thử contract khi thêm field nhạy cảm và khi client/consumer thay version.
- [ ] Đã mô phỏng một workload bị chiếm để đánh giá blast radius và đường phát dữ liệu ngoài scope.
- [ ] Đã kiểm tra cấu hình cuối, actual IAM/network/broker policy và phát hiện drift sau deploy.
- [ ] Đã ghi quyết định kiến trúc, đánh đổi, giới hạn và chủ sở hữu trong ADR.

## 24. Câu hỏi tự đánh giá

1. Vì sao dữ liệu đến từ queue nội bộ vẫn có thể không đáng tin?
2. AuthN, AuthZ, schema validation và kiểm tra tính toàn vẹn khác nhau như thế nào?
3. HTTPS/mTLS bảo vệ những thuộc tính nào, và chưa chứng minh quyền nghiệp vụ nào?
4. Khi nào service nên kiểm tra issuer, audience, scope, expiry và tài nguyên của token?
5. Vì sao một trường `tenantId` trong request hoặc message không phải bằng chứng phạm vi tenant?
6. Điều gì có thể xảy ra khi gateway và backend decode URL hoặc xử lý duplicate fields khác nhau?
7. Tại sao whitelist trường dữ liệu tốt hơn việc spread raw entity rồi xóa một vài trường nhạy cảm?
8. Webhook đã có chữ ký đúng vẫn có thể cần bị từ chối trong trường hợp nào?
9. Replay protection và idempotency giống và khác nhau ở điểm nào?
10. Worker có quyền đọc mọi DB row nhưng chỉ được lập trình để đọc một tài liệu đang có rủi ro gì khi RCE?
11. Vì sao một signed URL còn hạn không tự động tuân thủ việc thu hồi quyền người dùng?
12. Một URL đích ngoài có thể dẫn tới SSRF qua DNS hoặc redirect như thế nào?
13. Vì sao dữ liệu lưu trong DB cần output encoding khi được đưa vào HTML?
14. TOCTOU xảy ra thế nào khi export job xử lý muộn sau lúc user bị thu hồi quyền?
15. Tại sao thiếu policy service không phải lý do hợp lệ để bỏ qua AuthZ?
16. Cách nào kiểm chứng audit không ghi raw token và vẫn đủ actor/workload/job để điều tra?
17. Đâu là điểm khác nhau giữa một check trong code cùng process và một ranh giới do DB/IAM độc lập thực thi?
18. Bạn sẽ thiết kế bài test nào chứng minh mọi đường xuất dữ liệu không lộ thông tin của tenant khác?

**Ghi nhớ:** **Dữ liệu vượt trust boundary chỉ an toàn khi nguồn và quyền của nó được xác minh, cấu trúc và ngữ nghĩa phù hợp, tính toàn vẹn/tính mới được bảo vệ khi cần, và phạm vi thông tin chuyển giao đúng mục đích.** Mỗi điểm nhận phải thực thi điều kiện của riêng mình; mỗi điểm gửi phải giảm dữ liệu, bảo vệ credential và kiểm soát nơi nhận. Đừng coi TLS, mạng nội bộ, JSON hợp lệ hoặc một lần kiểm tra trước đó là quyền vĩnh viễn. Khi kết hợp complete mediation, least privilege, secure defaults, defense in depth, xử lý lỗi an toàn và kiểm thử âm tính, một lỗi ở một boundary sẽ khó biến thành quyền truy cập toàn hệ thống.
