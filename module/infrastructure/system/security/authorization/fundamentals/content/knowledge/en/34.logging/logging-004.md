# Log resource: Ghi nhận tài nguyên trong nhật ký phân quyền

## 1. Mục tiêu của việc log tài nguyên

Trong phân quyền, một quyết định không chỉ liên quan đến **ai** gửi yêu cầu và **hành động** nào được thực hiện. Hệ thống còn phải biết hành động đó nhắm vào **tài nguyên nào** và ở **ngữ cảnh** nào. Mô hình cốt lõi:

~~~text
authorize(subject, action, resource, context)
  -> ALLOW | DENY | ERROR
~~~

Ví dụ, An có quyền đọc tài liệu `doc-41` của tenant Acme nhưng không được xóa nó, và không được đọc `doc-98` của tenant Beta. Một log chỉ có `user=An action=read decision=DENY` không đủ cho điều tra vì không chỉ ra đối tượng mục tiêu, ranh giới tenant, chính sách áp dụng hoặc yêu cầu cụ thể. Ngược lại, log toàn bộ nội dung `doc-98` để giải thích lý do từ chối sẽ biến nhật ký thành một nguồn rò rỉ mới.

**Log resource** là cách ghi nhận thông tin về tài nguyên trong sự kiện truy cập và phân quyền sao cho có thể truy vết được quyết định, điều tra lỗ hổng và đáp ứng yêu cầu kiểm toán, đồng thời giới hạn thông tin nhạy cảm được lưu.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, bài này thuộc chương **Logging**. Nó kết nối chủ thể – hành động – tài nguyên – ngữ cảnh với RBAC, ABAC, ACL cấp đối tượng, tenant, thực thi tại server, quản lý chính sách và kiểm thử bảo mật.

Sau bài học, người học có thể:

- Phân biệt ID tài nguyên do client yêu cầu với tài nguyên thực sự được server xác minh.
- Xây schema log có `resource.type`, tham chiếu an toàn, tenant, scope và version.
- Ghi lại ALLOW, DENY và lỗi chính sách mà không làm lộ metadata bị cấm.
- Áp dụng cùng nguyên tắc cho object, collection, search, export, batch và background job.
- Phân quyền truy cập log, tối thiểu hóa dữ liệu, chống log injection và kiểm tra tính đầy đủ của audit.
- Kiểm thử được việc ghi log đúng tài nguyên và không vượt ranh giới tenant.

## 2. Resource là gì trong sự kiện phân quyền?

Resource là đối tượng hoặc tập đối tượng mà hành động đang được kiểm soát. Đường dẫn API có thể gợi ý resource nhưng không nhất thiết biểu diễn đầy đủ nó.

| Request | Action được kiểm tra | Resource |
| --- | --- | --- |
| `GET /documents/41` | `document.read` | Một document có ID `41` |
| `PATCH /projects/9/members/7` | `project.member.update` | Quan hệ thành viên trong project `9` |
| `POST /payments/13/approve` | `payment.approve` | Lệnh thanh toán `13` |
| `GET /documents/search` | `document.search` | Collection tài liệu thuộc tenant và từng kết quả |
| `POST /documents/export` | `document.export` | Collection và job xuất dữ liệu |
| `POST /roles/assign` | `role.grant` | Vai trò, người nhận và phạm vi được cấp |

Một tài nguyên thường có những thuộc tính khác nhau:

- **Resource type:** document, payment, project, tenant, account, user membership.
- **Resource reference:** ID hoặc tham chiếu được bảo vệ dùng để xác định đối tượng.
- **Tenant/scope:** ranh giới tổ chức; tài nguyên có thể thuộc tenant hoặc hệ thống.
- **Owner/parent:** quan hệ sở hữu hoặc cấp cha khi chính sách cần.
- **Classification:** mức nhạy cảm phục vụ ABAC.
- **Version:** phiên bản tài nguyên hoặc trạng thái lúc ra quyết định.

Điểm quan trọng là phân biệt **thuộc tính sử dụng để ra quyết định** với **thuộc tính cần lưu trong log**. PDP có thể cần tên nhóm, owner, clearance hoặc nội dung nhạy cảm để đánh giá, nhưng log thường chỉ cần loại tài nguyên, tham chiếu an toàn, mã lý do và phiên bản chính sách.

## 3. Log resource phục vụ những mục đích nào?

Có ba kênh dễ bị lẫn:

| Kênh | Mục đích | Thông tin resource thích hợp |
| --- | --- | --- |
| Access log | Chẩn đoán request, HTTP status, latency | Route template `/documents/:id`, resource type; tránh raw URL/query |
| Authorization decision log | Giải thích allow/deny đối với một action/resource | Resource reference, tenant đã xác minh, decision, policy version |
| Business/security audit log | Truy vết ý định và kết quả nghiệp vụ | Resource version, actor, action, outcome, transaction/approval ID |

Ví dụ, một lần `PATCH /documents/41` bị từ chối có thể dẫn đến access log `PATCH /documents/:id 403` và authorization event `document.update DENY`. **Không được sinh `document.updated`** vì tài liệu chưa bị sửa. Nếu policy cho phép cập nhật nhưng database thất bại, authorization event có thể là ALLOW, còn outcome là FAILED. Phải giữ hai ý nghĩa này tách biệt để người điều tra không kết luận sai.

Không cần sao chép toàn bộ document sang cả ba kênh. Mỗi kênh có tập trường, người được phép đọc và thời hạn lưu riêng.

## 4. Schema cấu trúc cho resource authorization log

Một thiết kế log có cấu trúc giúp tra cứu nhất quán. Các trường điển hình:

| Trường | Ý nghĩa | Nguồn đáng tin cậy |
| --- | --- | --- |
| `event_id` | ID duy nhất của event để nhận biết trùng | Server |
| `occurred_at` | Thời điểm quyết định theo UTC | Server |
| `request_id` / `trace_id` | Liên kết request qua service | Middleware có kiểm soát |
| `subject_id` / `actor_type` | Người, service hoặc job đã hành động | Auth context đã xác minh |
| `action` | Hành động được kiểm tra | Tên action nội bộ, allowlist |
| `resource.type` | Loại tài nguyên | Handler/policy |
| `resource.ref` | Định danh hoặc bút danh an toàn | Resolver phía server |
| `resource.scope` | Object, collection hoặc batch | Handler/service |
| `resource.tenant_id` | Tenant của resource đã đối chiếu | Repository/PIP |
| `resource.version` | Phiên bản dùng để ra quyết định | Repository |
| `decision` | ALLOW, DENY, ERROR | PDP hoặc logic policy |
| `reason_code` | Mã nguyên nhân nội bộ | PDP |
| `policy_id` / `policy_version` | Chính sách được áp dụng | Policy engine |
| `outcome` | Blocked, completed, failed, pending | Service thực thi |
| `response_status` | Mã HTTP trả client, nếu có | HTTP adapter |

Đây là danh sách gợi ý, không phải mọi event đều bắt buộc có tất cả trường. Không điền giá trị giả để “đủ schema”. Một request chưa resolve được tài nguyên có thể thiếu `resource.tenant_id` hoặc `resource.version`.

Đặc biệt, **không tin metadata tài nguyên do client gửi**. Có thể tách rõ:

~~~text
requested_resource_id = giá trị ID client gửi, UNTRUSTED
resolved_resource_ref = ID đã đối chiếu với database, TRUSTED
requested_tenant_id   = giá trị client yêu cầu, UNTRUSTED
effective_tenant_id   = tenant đã xác minh của subject
resource_tenant_id    = tenant thực của resource, nếu đã resolve
~~~

Người vận hành nhìn vào log phải phân biệt được giá trị tự khai với giá trị đã được server xác thực.

## 5. Ví dụ một sự kiện quyết định trên document

An thuộc tenant Acme có quyền xem tài liệu nhưng không được sửa. Một event nội bộ có thể như sau:

~~~json
{
  "schema_version": "1.0",
  "event_id": "evt-81f3",
  "occurred_at": "2026-11-28T10:15:30.123Z",
  "request_id": "req-1a85",
  "trace_id": "trace-9d72",
  "event_type": "authorization.decision",
  "subject": {
    "id": "user-17",
    "type": "user",
    "effective_tenant_id": "tenant-acme"
  },
  "action": "document.update",
  "resource": {
    "type": "document",
    "ref": "doc-pseudo-82a1",
    "ref_kind": "pseudonymous",
    "scope": "object",
    "tenant_id": "tenant-acme",
    "version": 8
  },
  "decision": "DENY",
  "reason_code": "ROLE_MISSING_PERMISSION",
  "policy_id": "document-authz",
  "policy_version": "v12",
  "outcome": "blocked",
  "response_status": 403
}
~~~

`doc-pseudo-82a1` chỉ là giá trị minh họa; việc tạo bút danh phải dùng thuật toán và khóa phù hợp. `reason_code` chỉ dành cho kênh nội bộ có phân quyền. Response công khai có thể chỉ trả `403 ACCESS_DENIED` kèm request ID để hỗ trợ điều tra.

Các thông tin **không nên tự động ghi** gồm: toàn bộ `document.body`, tiêu đề bí mật, đường dẫn đầy đủ có dữ liệu cá nhân, danh sách ACL, số tài khoản, mật khẩu, cookie, access token, OTP, payload upload hoặc biểu thức policy chi tiết. Những trường này có thể phục vụ đánh giá quyền nhưng không cần tồn tại trong log.

## 6. Resource ID cũng có thể nhạy cảm

Ngay cả khi log không chứa document body, định danh tài nguyên vẫn có thể làm lộ dữ liệu:

- ID tuần tự tiết lộ quy mô hoặc khả năng đoán các object khác.
- Đường dẫn như `/customers/acme/medical-files/person-x` có thể chứa tên người và loại hồ sơ.
- Tên file `salary-review-2026.xlsx` có thể tiết lộ chủ đề, thời điểm.
- Email, số điện thoại, mã nhân viên hoặc tài khoản ngân hàng dùng làm key có thể là thông tin cá nhân.
- Search query có thể chứa từ khóa dự án bí mật hoặc dữ liệu khách hàng.

Lựa chọn biểu diễn phụ thuộc mục đích và người được xem log:

| Phương án | Trường hợp dùng | Rủi ro/giới hạn |
| --- | --- | --- |
| ID thực trong audit store bảo vệ | Cần truy hồi chính xác đối tượng | Phải có phân quyền và kiểm soát export chặt |
| Surrogate ID nội bộ | Giảm lộ thông tin ngay trong tên/path | Vẫn có thể bị đối chiếu để suy ra người/đối tượng |
| Token/bút danh qua service tin cậy | Cần tương quan sự kiện mà không lộ ID | Phải quản lý ánh xạ hoặc khóa |
| HMAC theo định dạng chuẩn hóa | Cần so sánh các event cùng object trong kênh log ít đặc quyền | Bảo vệ và xoay khóa; cân nhắc phạm vi tenant và version |
| Chỉ loại tài nguyên | Metrics/telemetry tổng hợp | Không đủ để điều tra đến object cụ thể |

**Không xem `SHA256(resource_id)` là ẩn danh** với ID dễ đoán. Người có bản log có thể tính hash cho các ID từ 1 đến 100000 rồi đối chiếu. Nếu cần pseudonymization ổn định, một cấu trúc như `HMAC(secret, tenant_id || type || canonical_id)` hữu ích hơn khi khóa giữ bí mật. HMAC không phải mã hóa để giải mã về ID; nếu cần truy hồi ID gốc, dùng kho ánh xạ có kiểm soát riêng.

Đừng dùng resource ID, tên khách hàng hoặc email làm label metrics: điều đó làm tăng cardinality và phát tán dữ liệu sang hệ thống giám sát thường có nhiều người truy cập hơn audit store.

## 7. Khi resource không tồn tại hoặc bị che giấu

Một số endpoint theo chính sách **che giấu sự tồn tại** sẽ trả cùng một phản hồi `404` cho “ID không tồn tại” và “tài nguyên tồn tại nhưng người gọi không có quyền biết”. Log nội bộ có thể phân biệt để điều tra, nhưng không được đưa nguyên thông tin đó ra client.

Ví dụ:

~~~text
GET /documents/999999
  public: 404 RESOURCE_NOT_FOUND
  internal: resource_resolution=NOT_FOUND

GET /documents/41 (không được quyền nhìn thấy)
  public: 404 RESOURCE_NOT_FOUND
  internal: decision=DENY, disclosure=CONCEALED
~~~

Sự khác biệt nội bộ chỉ hợp lệ nếu kênh log có phân quyền phù hợp. Không gửi `owner_id`, `resource_tenant_id`, `classification` hoặc reason code bí mật vào HTTP body, header, URL redirect hay dashboard mà người gọi có thể xem.

Một resource chưa resolve chỉ có **attempted reference**. Nếu client gửi `id=../../private`, không ghi như thể đó là object thực sự tồn tại. Giới hạn độ dài, escape ký tự điều khiển và đánh dấu nguồn là untrusted. Phần `resource.tenant_id` đã xác minh phải giữ `null` khi chưa có nguồn tin cậy.

Với request chưa đăng nhập, có thể không cần phân giải object để tránh xử lý hoặc tiết lộ metadata. Log lúc này ghi actor type `anonymous` và route chuẩn hóa, không cố lấy thông tin tenant từ đối tượng bị cấm.

## 8. Tài nguyên phân cấp và quan hệ

Nhiều quyết định dựa trên quan hệ cha – con. Ví dụ:

~~~text
tenant/acme
  -> project/9
    -> document/41
      -> comment/6
~~~

Khi user xóa comment, PDP có thể cần xem quyền trên cả comment và document cha. Log resource có thể ghi một đối tượng chính cùng quan hệ thiết yếu:

~~~json
{
  "action": "comment.delete",
  "resource": {
    "type": "comment",
    "ref": "comment-pseudo-6",
    "tenant_id": "tenant-acme",
    "parent": {
      "type": "document",
      "ref": "document-pseudo-41"
    }
  },
  "decision": "DENY",
  "reason_code": "PARENT_DOCUMENT_ACCESS_DENIED"
}
~~~

Chỉ ghi parent nếu phục vụ điều tra hoặc policy cụ thể. Không sao chép toàn bộ cây folder, danh sách thành viên hoặc ACL khi không cần.

Với một thanh toán, resource chính là `payment/13`, nhưng còn có `source_account` và `beneficiary` là tài nguyên liên quan. Một cách biểu diễn là mảng `related_resources` có `relation` rõ ràng:

~~~json
{
  "resource": { "type": "payment", "ref": "payment-pseudo-13" },
  "related_resources": [
    { "relation": "source", "type": "account", "ref": "account-pseudo-a" },
    { "relation": "destination", "type": "beneficiary", "ref": "beneficiary-pseudo-b" }
  ]
}
~~~

Nếu các tài nguyên liên quan thuộc tenant khác nhau, phải kiểm tra từng ranh giới theo policy, không suy từ ID thanh toán rằng mọi quan hệ đã được cấp quyền.

## 9. Collection, search, export và batch

### Collection và search

`GET /documents/search?q=...` có resource phạm vi collection; mỗi hit lại là một resource riêng khi áp dụng quyền đọc. Log cho lượt search có thể ghi:

~~~json
{
  "action": "document.search",
  "resource": {
    "type": "document",
    "scope": "collection",
    "tenant_id": "tenant-acme"
  },
  "query_fingerprint": "query-hmac-token",
  "authorized_result_count": 5,
  "decision": "ALLOW",
  "outcome": "completed"
}
~~~

Không mặc định log raw search query. Từ khóa có thể chứa tên khách hàng hoặc nội dung bí mật. `authorized_result_count` phải dựa trên kết quả đã lọc quyền; log không được trở thành lối tắt để công khai tổng số tài liệu cấm.

### Export

Với export, thay vì log hàng nghìn ID và toàn bộ dữ liệu xuất ra, có thể ghi `export_job_ref`, phạm vi tenant, chính sách, số bản ghi được phép, một manifest reference bảo vệ và digest để đối soát. Manifest cần có kho lưu, phân quyền và thời hạn giữ riêng. Đường tải export phải kiểm tra quyền tại thời điểm truy cập theo yêu cầu nghiệp vụ.

### Batch

Một batch xóa 100 tài liệu có thể có 85 tài liệu hợp lệ và 15 không được phép. Policy có thể là **all-or-nothing** hoặc **partial success**. Log cần phản ánh đúng ngữ nghĩa đã chọn:

~~~json
{
  "action": "document.bulk_delete",
  "resource": {
    "type": "document",
    "scope": "batch",
    "batch_ref": "batch-7e5",
    "tenant_id": "tenant-acme"
  },
  "requested_count": 100,
  "allowed_count": 85,
  "denied_count": 15,
  "outcome": "partial"
}
~~~

Đây là **log nội bộ**, không phải JSON để trả nguyên cho client. Nếu sự tồn tại của 15 tài liệu bị cấm là bí mật, response công khai không thể tùy ý hiển thị con số đó. Với thao tác all-or-nothing, cần kiểm tra trước mọi tài nguyên rồi mới bắt đầu tác động để tránh thay đổi một phần trước khi gặp DENY.

## 10. Logging tại điểm thực thi chính sách trên server

**PEP (Policy Enforcement Point)** là nơi chặn hoặc cho phép hành động; **PDP** quyết định quyền; **PIP** cung cấp thông tin về membership, ACL, classification và tenant. Resource logging nên gắn với PEP hoặc một thành phần chung gần điểm thực thi.

~~~mermaid
flowchart TD
  A[HTTP hoặc Job request] --> B[Xác minh subject và tenant]
  B --> C[Resolve resource phù hợp]
  C --> D[PEP gọi PDP]
  D --> E{Quyết định}
  E -- ALLOW --> F[Xử lý nghiệp vụ]
  E -- DENY --> G[Chặn request]
  E -- ERROR --> H[Fail closed]
  F --> I[Ghi nhận outcome]
  G --> J[Structured authorization event]
  H --> J
  I --> J
  J --> K[Audit pipeline được bảo vệ]
~~~

Một request có thể gọi nhiều lần authorize, ví dụ kiểm tra `document.read` rồi `document.update`. Dùng `decision_id` hoặc cùng `request_id` kết hợp `action` để biết các event là những quyết định riêng, không gộp nhầm chúng.

Cần quyết định thời điểm ghi event: khi PDP trả lời, khi nghiệp vụ hoàn tất, hoặc cả hai với liên kết rõ ràng. `ALLOW` chỉ có nghĩa được cấp quyền; không được suy ra `SUCCESS` khi database hoặc dịch vụ ngoài có thể gặp lỗi.

Một ví dụ TypeScript được đơn giản hóa:

~~~ts
type DecisionKind = "ALLOW" | "DENY" | "ERROR";

async function updateDocument(
  ctx: VerifiedRequestContext,
  id: string,
  patch: ValidatedDocumentPatch
) {
  // tenant đến từ membership đã xác minh, không lấy từ body
  const doc = await documents.findInTenant(id, ctx.tenantId);

  if (!doc) {
    await audit.append({
      requestId: ctx.requestId,
      subjectId: ctx.subject.id,
      action: "document.update",
      resource: {
        type: "document",
        scope: "object",
        attemptedRef: safeAttemptedReference(id),
        resolvedRef: null,
        tenantId: null
      },
      decision: "DENY",
      reasonCode: "NOT_FOUND_OR_NOT_VISIBLE",
      outcome: "blocked"
    });
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const result = await policy.authorize({
    subject: ctx.subject,
    action: "document.update",
    resource: doc,
    context: { tenantId: ctx.tenantId }
  });

  await audit.append({
    requestId: ctx.requestId,
    subjectId: ctx.subject.id,
    action: "document.update",
    resource: {
      type: "document",
      scope: "object",
      resolvedRef: pseudonymize(doc),
      tenantId: doc.tenantId,
      version: doc.version
    },
    decision: result.kind,
    reasonCode: result.reasonCode,
    policyVersion: result.policyVersion,
    outcome: result.kind === "ALLOW" ? "authorized" : "blocked"
  });

  if (result.kind === "ERROR")
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");

  if (result.kind !== "ALLOW")
    throw publicError(403, "ACCESS_DENIED");

  return documents.applyAuthorizedUpdate(ctx, doc, patch);
}
~~~

Đây là pseudocode để diễn tả cách cấu trúc log. Trong sản phẩm thực tế phải bổ sung chính sách **che giấu sự tồn tại** khi người gọi không có quyền đọc document: một 403 chỉ phù hợp nếu có quyền biết đối tượng tồn tại. Cần kiểm tra quyền lại ở thời điểm commit khi dữ liệu có thể thay đổi giữa lúc kiểm tra và sử dụng (TOCTOU), và bảo vệ đường service khỏi các caller khác bỏ qua handler.

`audit.append` là thao tác quan trọng, nhưng không nên mặc định coi việc gửi event thành công là giao dịch nghiệp vụ thành công. Với các action bắt buộc phải có audit bền vững, cần cơ chế outbox/transaction hoặc một chiến lược đảm bảo ghi log trước khi commit.

## 11. Tính nhất quán giữa các service và tác vụ nền

Trong microservices, một request có thể đi qua gateway, API, PDP, worker và storage. Nếu mỗi nơi ghi resource khác kiểu hoặc mất correlation ID, người điều tra không tái hiện được hành vi.

~~~text
Gateway         trace_id=tr-77 request_id=req-100
Document API    action=document.export resource=collection/acme
PDP             decision_id=dec-8 decision=ALLOW
Export worker   job_id=job-55 initiator=user-17
Storage service job_id=job-55 export_ref=exp-55
~~~

Hãy thống nhất `resource.type`, phạm vi tenant, cách pseudonymize reference và `event schema version`. Không cần đưa raw ID đến mọi service; nếu một service chỉ cần job ID thì log job ID và correlation ID là đủ.

Với tác vụ queue, phân biệt:

- **Initiator:** chủ thể yêu cầu công việc.
- **Executor:** danh tính service account đang xử lý.
- **Resource:** tài nguyên hoặc batch mà worker tác động.
- **Auth decision:** quyết định tại thời điểm tạo job và quyết định tại lúc thực thi, nếu policy yêu cầu kiểm tra lại.
- **Outcome:** hoàn thành, bị từ chối, lỗi hoặc chưa rõ trạng thái.

Ví dụ, người dùng được phép export lúc 10:00 nhưng mất membership lúc 10:05; worker bắt đầu lúc 10:10. Nếu chính sách đòi quyền tại lúc thực thi, phải kiểm tra lại. Log lúc tạo job không thể được dùng như giấy phép vô thời hạn.

## 12. Tránh log injection và metadata giả mạo

Dữ liệu từ URL và request có thể chứa ký tự xuống dòng, dấu ngoặc, JSON hoặc chuỗi giả mạo một event khác. Cách dễ sai:

~~~ts
logger.info("Denied resource=" + request.params.id);
~~~

Cách giảm nguy cơ:

1. Dùng structured logger và JSON serializer chuẩn, không nối raw input vào chuỗi log.
2. Validation cho loại ID, độ dài, encoding và các ký tự điều khiển.
3. Không cho client chọn tên field, resource type, subject ID hoặc action code bằng body.
4. Đánh dấu rõ `requested_*` là untrusted; `resolved_*` đến từ database/PDP có thẩm quyền.
5. Sử dụng allowlist field khi thu nhận log; loại bỏ dữ liệu ngoài schema.
6. Không ghi `Authorization` header, cookie, OTP, access token, raw body và file upload theo mặc định.

Structured logging giúp parser ổn định nhưng không làm input đáng tin cậy hơn. Vẫn cần kiểm soát nội dung và phân quyền hệ thống log.

## 13. Độ bền audit: tránh mất hoặc đếm trùng sự kiện

Với hành động nhạy cảm như chuyển tiền, cấp role admin hoặc xóa dữ liệu quan trọng, có thể cần cam kết **mỗi hành động được thực thi phải có dấu vết kiểm toán bền vững**. `console.log` rồi tiếp tục thực thi chưa đủ cho yêu cầu này.

Những cơ chế thường dùng:

- **Transactional outbox:** ghi bản ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction; worker chuyển event sang audit sink.
- **Append-only store:** lưu event theo hướng chỉ thêm và bảo vệ khỏi sửa/xóa trái phép.
- **Idempotent ingestion:** event ID ổn định để nhận biết retry trùng.
- **Giám sát pipeline:** theo dõi backlog, tỷ lệ lỗi, độ trễ, thiếu field bắt buộc.
- **Fail closed khi cần:** nếu chính sách bắt buộc bảo đảm audit trước commit mà cơ chế đó không sẵn sàng, dừng thao tác nhạy cảm.

Với thao tác chỉ đọc, có thể dùng logging bất đồng bộ để tránh tác động mạnh đến latency, nhưng phải xác định mức độ mất log chấp nhận được theo yêu cầu vận hành. Không ngầm hứa “không mất event” khi kiến trúc chỉ gửi best effort.

Trong pipeline phân tán, sự kiện có thể đến không đúng thứ tự. Dùng timestamp, sequence, resource version và correlation ID để khôi phục diễn biến; không chỉ dựa trên thời điểm hệ thống log nhận bản ghi.

## 14. Bảo mật kho log và giới hạn truy cập

Log resource có thể tiết lộ việc ai đã truy cập tài liệu, một tài khoản có tồn tại, tenant có bao nhiêu giao dịch hay người nào được phê duyệt. Vì thế **log là dữ liệu cần phân quyền**.

| Rủi ro | Kiểm soát |
| --- | --- |
| Dashboard cho mọi nhân viên xem raw resource ID | RBAC/ABAC cho log reader và phạm vi tenant |
| Log của Beta xuất hiện với người vận hành Acme | Cách ly index/tenant hoặc lọc chính sách server tại lúc query |
| Dữ liệu nhạy cảm bị sao chép qua search index/snapshot | Áp quyền và retention nhất quán lên các bản sao |
| Producer giả mạo event | Xác thực service, kiểm tra nguồn và schema ingestion |
| Log bị sửa để xóa dấu vết | Phân quyền ghi/xóa, append-only, theo dõi tính toàn vẹn |
| Log chứa token hoặc nội dung bí mật | Redaction tại nguồn, kiểm tra cả pipeline và destination |
| Lưu vô thời hạn | Thời gian lưu theo mục đích, độ nhạy cảm và quy định áp dụng |
| Export log không kiểm soát | Cấp quyền và audit chính hành động export log |

Giới hạn người được xem `resource.ref`, `reason_code` và `resource.tenant_id` ngay cả trong tổ chức. Có thể thiết kế một kho audit hạn chế chứa ID thực phục vụ điều tra và một luồng metrics/observability chỉ dùng dữ liệu đã giảm chi tiết.

Không đặt một thời hạn lưu cố định áp dụng cho mọi tổ chức. Nhu cầu kiểm toán, hợp đồng, pháp luật và chính sách bảo vệ dữ liệu quyết định retention.

## 15. Monitoring từ resource logs

Đối với metric, chỉ dùng label cardinality thấp như service, action, resource type, decision và mã lỗi tổng quát:

~~~text
authorization_decisions_total{
  service="document-api",
  action="document.update",
  resource_type="document",
  decision="DENY"
} 124
~~~

Không thêm `resource_id`, email, document title, search query hoặc access token làm label. Ngoài rủi ro rò rỉ, số lượng nhãn quá lớn có thể gây tải cao và khiến metric khó sử dụng.

Những tín hiệu đáng theo dõi:

- Tỷ lệ DENY theo action và resource type; thay đổi mạnh sau deploy policy.
- Lỗi PDP và timeout theo service/tenant ở mức tổng hợp phù hợp.
- Cùng một chủ thể liên tục thử nhiều object ID trong thời gian ngắn.
- Quyền ACL bị thu hồi trước khi có truy cập mới.
- Lượt export, xóa hoặc cấp quyền nhạy cảm tăng bất thường.
- Độ trễ audit ingestion, backlog, event lỗi schema, số lần retry.

Bất thường là tín hiệu cần điều tra, không mặc định chứng minh hành vi tấn công. Ví dụ, tăng 403 có thể do client lỗi hoặc policy triển khai chưa đồng bộ.

## 16. Bài tập kiểm thử resource logging

Tạo fixture gồm hai tenant Acme/Beta; An và Bình trong Acme; document công khai trong tenant, document riêng tư, document cấp ACL cho An, document thuộc Beta và một ID không tồn tại.

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| An đọc document có quyền | Event ghi đúng action và resource reference; decision ALLOW |
| An sửa document chỉ có quyền đọc | DENY, outcome blocked, không có event `document.updated` |
| An đọc document của Beta | Không nhận dữ liệu; log nội bộ không đánh dấu tenant input giả là verified |
| ID không tồn tại | Chỉ có attempted reference; không tự tạo owner/tenant metadata |
| An tự sửa `tenant_id` hoặc `user_id` trong body | Effective tenant/subject vẫn lấy từ auth context |
| Người dùng bị thu hồi ACL | Decision mới phản ánh policy hiện hành; không ghi ALLOW từ cache hết hạn |
| PDP timeout | Event ERROR và không thực thi; không ghi sai như policy DENY |
| Search có từ khóa riêng tư | Log không lưu raw query trong hệ thống quan sát chung |
| Export batch chứa tài liệu cấm | Log đúng scope batch và outcome; response không lộ metadata bị cấm |
| ID chứa newline/JSON giả | Không tạo log event giả, schema vẫn parse được |
| Request có cookie, bearer token hoặc OTP | Không xuất hiện trong log hoặc dashboard |
| Worker retry cùng event | Event ID/correlation cho phép deduplicate |
| Nhân viên Acme truy vấn audit tenant Beta | Bị từ chối ở server, không thấy resource metadata Beta |
| Audit sink không sẵn sàng | Hành động nhạy cảm có audit bắt buộc không commit trái chính sách |

Một số bất biến để tự động hóa:

~~~text
for event in authorization_events:
    assert event.resource.type is registered
    assert event.action is trusted
    assert event.decision in {ALLOW, DENY, ERROR}
    assert event.effective_tenant is derived_from_verified_context
    assert noSecretsOrRawSensitivePayload(event)

for denied_sensitive_action in requests:
    assert noBusinessSideEffect(denied_sensitive_action)
    assert existsCorrelatedAuthorizationEvent(denied_sensitive_action)

for log_reader in test_users:
    assert log_reader.sees_only_authorized_audit_entries
~~~

Test cả API đọc log và export audit. Ghi event đúng nhưng để user xem log của tenant khác vẫn là lỗi phân quyền nghiêm trọng.

## 17. Thực hành và checklist

**Bài tập:** Thiết kế `GET /documents/:id`, `PATCH /documents/:id` và `POST /documents/export` cho tenant Acme/Beta. Quyền truy cập phụ thuộc RBAC (role), ABAC (classification, membership), owner, ACL cấp đối tượng và tenant.

Hãy thực hiện:

1. Định nghĩa `AuthorizationEvent` có subject, action, resource, context, decision, outcome, policy version, request ID.
2. Tách `requested_resource_id` với `resolved_resource_ref` và tenant từ server.
3. Tạo helper pseudonymize/allowlist để không log nguyên nội dung hay metadata nhạy cảm.
4. Ghi quyết định tại PEP cho ALLOW, DENY và ERROR; ghi outcome riêng khi thao tác thực sự hoàn tất.
5. Gắn correlation ID cho luồng export job và worker, có retry idempotent.
6. Viết integration test cho cross-tenant, ID không tồn tại, thiếu quyền sửa, thu hồi ACL, log injection và log reader không được phép.

Trước khi triển khai, tự xác nhận:

- Đối tượng nào là resource chính, đối tượng nào chỉ là quan hệ phụ?
- Resource type, scope, tenant và version có định nghĩa nhất quán giữa service?
- Có phân biệt ID do client yêu cầu và object đã được server resolve không?
- Có trường nào đang log raw body, token, ACL hoặc dữ liệu cá nhân không cần thiết không?
- Audit có phân biệt ALLOW/DENY/ERROR với thành công/thất bại nghiệp vụ không?
- Các luồng batch, search, export, queue và quyền vừa bị thu hồi có được bao phủ không?
- Quyền đọc, export và thời hạn lưu log có được kiểm tra và kiểm toán không?

**Ghi nhớ:** Log resource làm rõ **đối tượng nào** đã được kiểm tra quyền trong một yêu cầu cụ thể. Một bản ghi tốt phải liên kết resource với chủ thể, hành động, tenant, quyết định, policy version và kết quả thực thi; một bản ghi an toàn phải tránh sao chép nội dung nhạy cảm, bảo vệ định danh tài nguyên và kiểm soát chặt quyền truy cập chính nhật ký.
