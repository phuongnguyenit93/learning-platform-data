# Policy enforcement point — Điểm thực thi chính sách bảo mật

## 1. Mục tiêu học tập và bối cảnh

Trong một hệ thống có API Gateway, microservices, database, hàng đợi và công cụ quản trị, cùng một tài nguyên có thể được truy cập qua nhiều đường. Một nút “Ẩn” trên giao diện người dùng không ngăn request trực tiếp đến API; một bộ kiểm tra quyền ở Gateway không tự bảo vệ được worker đọc database; một rule ở service mesh không biết người dùng có sở hữu bản ghi đang được yêu cầu hay không. Kiến trúc bảo mật phải xác định **nơi mọi hành động nhạy cảm thực sự bị kiểm tra và chặn**.

**Policy enforcement point (PEP)** là thành phần **áp dụng quyết định của chính sách** vào một thao tác thực tế: cho phép, từ chối hoặc chỉ cho phép một phạm vi hẹp sau khi xác minh các điều kiện cần thiết. PEP có thể nằm trong middleware, gateway, service, database hoặc một điểm trung gian phù hợp với loại tài nguyên và hành động được bảo vệ.

Bài học thuộc chương **Secure architecture patterns**, trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Module hướng đến các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, người học có thể:

- Phân biệt PEP với **PDP (Policy Decision Point)**, **PIP (Policy Information Point)** và **PAP (Policy Administration Point)** trong một mô hình kiểm soát truy cập.
- Lựa chọn vị trí đặt PEP để bảo đảm **complete mediation**: những đường truy cập liên quan đều đi qua kiểm tra quyền cần thiết.
- Thiết kế hợp đồng quyết định **allow/deny/indeterminate**, phạm vi dữ liệu và các nghĩa vụ bắt buộc, với hành vi **fail securely** khi thiếu ngữ cảnh.
- Chống **confused deputy**, vượt quyền theo đối tượng (BOLA/IDOR), truy cập chéo tenant, bypass qua API cũ, job nền và các lỗi **time-of-check to time-of-use** (TOCTOU).
- Viết mã minh họa, kiểm thử âm tính, đo lường và checklist đánh giá PEP có thể áp dụng khi review kiến trúc.

**Tình huống mở đầu:** Trong một hệ thống SaaS đa tenant, `GET /documents/{documentId}` được kiểm tra JWT tại API Gateway. Service `Document` sau đó dùng `documentId` để đọc database mà không soát chủ sở hữu. Người dùng tenant A có token hợp lệ nhưng đoán được ID tài liệu thuộc tenant B. Gateway cho request đi qua vì token hợp lệ; service trả tài liệu của tenant B. **Xác thực thành công không đồng nghĩa phân quyền thành công.** PEP cần kiểm tra quyền theo **actor–action–resource–context** tại nơi có đủ dữ liệu để đánh giá.

## 2. PEP đứng ở đâu trong kiến trúc kiểm soát truy cập?

Một mô hình phổ biến tách **quyết định chính sách** khỏi **thực thi chính sách**:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Chặn thao tác, lấy ngữ cảnh đủ tin cậy, xin quyết định và áp dụng kết quả | Middleware `authorize(document.read)`; cổng kiểm soát export |
| **PDP — Policy Decision Point** | Đánh giá chính sách và trả quyết định có điều kiện/phạm vi | Policy engine xét vai trò, tenant, trạng thái tài liệu |
| **PIP — Policy Information Point** | Cung cấp thuộc tính cần thiết từ nguồn đáng tin | Identity service, resource metadata, tenant membership, risk signals |
| **PAP — Policy Administration Point** | Quản lý và phê duyệt vòng đời chính sách | Repository policy có review, version, phê duyệt và phát hành |

Các tên này thường gắn với các mô hình authorization như XACML; thực tế chúng có thể là thư viện, service riêng hoặc nhiều chức năng trong một ứng dụng. **Không bắt buộc phải có bốn dịch vụ mạng** để áp dụng mô hình. Điểm quan trọng là các trách nhiệm được xác định rõ và các giả định tin cậy có thể kiểm tra.

```mermaid
flowchart LR
    U["Client hoặc workload"] --> PEP["PEP: chặn yêu cầu"]
    PEP -->|Authorization request| PDP["PDP: đánh giá policy"]
    PIP["PIP: thuộc tính đáng tin"] --> PDP
    PAP["PAP: policy được phê duyệt"] --> PDP
    PDP -->|Allow / Deny / Indeterminate + constraints| PEP
    PEP -->|Đủ điều kiện| S["Dịch vụ / tài nguyên được bảo vệ"]
    PEP -->|Không đủ điều kiện| X["Từ chối an toàn + audit"]
```

**Ví dụ:** PEP trong Document Service nhận một yêu cầu đọc tài liệu. Nó xác minh identity do middleware cung cấp, truy vấn metadata của tài liệu (tenant, owner, classification) từ repository có kiểm soát, gọi PDP, nhận `allow` kèm `allowed_fields`, rồi đọc và chỉ trả những trường được phép. Nếu PDP trả `deny` hoặc không thể xác định kết quả, PEP không cho phép truy cập.

### 2.1. Đừng nhầm ba loại kiểm tra

**Authentication** xác minh ai đang giao tiếp (người dùng hoặc workload), **authorization** xác định chủ thể ấy được làm gì trên tài nguyên nào, còn **policy enforcement** bảo đảm kết quả authorization được áp dụng vào đường xử lý thật.

Ví dụ: API Gateway xác minh JWT đúng issuer, audience, chữ ký và thời hạn. Bước này có thể tạo `VerifiedPrincipal`. Tại PEP của service, hệ thống vẫn phải hỏi `document.read` đối với tài liệu cụ thể có tenant và phân loại dữ liệu cụ thể. PEP không được tin trường `X-User-Role: admin` từ HTTP request chỉ vì request đã qua Gateway.

## 3. Những thuộc tính khiến PEP đáng tin

Một PEP hiệu quả có những thuộc tính cơ bản:

1. **Complete mediation:** mọi thao tác thuộc phạm vi kiểm soát đều được kiểm tra tại đường vào có thể thực hiện tác dụng thật; không có “đường tắt” chưa kiểm soát.
2. **Tamper resistance:** caller không thể tự bỏ qua hoặc thay kết quả kiểm tra; thay đổi cấu hình/policy cần quyền và audit phù hợp.
3. **Minimality:** chức năng kiểm tra đủ nhỏ, dễ review, kiểm thử và quan sát; không trộn nhiều logic đặc quyền không cần thiết.
4. **Context integrity:** actor, action, resource và thuộc tính liên quan có nguồn được xác minh; dữ liệu do bên ngoài gửi không tự trở thành bằng chứng quyền.
5. **Fail securely:** thiếu quyết định hợp lệ, lỗi PDP, timeout hoặc thuộc tính không xác minh được không tự biến thành `allow`.
6. **Enforcement fidelity:** nếu PDP chỉ cho đọc 3 trường, PEP thực sự lọc tại nơi xuất dữ liệu; nếu quyết định ràng buộc tenant, truy vấn dùng đúng ràng buộc đó.
7. **Auditability:** có dấu vết phù hợp để điều tra actor, action, resource đã giảm nhạy cảm, policy version, kết quả và nguyên nhân mà không rò bí mật.

Một PEP có thể gọi PDP thành công nhưng vẫn **thực thi sai**. Ví dụ PDP trả `allow_fields=["title"]` nhưng PEP lại chạy `SELECT *` và serialize toàn bộ entity. Đúng quyết định mà sai cách áp dụng vẫn tạo lỗ hổng.

### 3.1. Mục tiêu: kiểm soát mọi đường có thể tạo tác dụng

Tài nguyên không chỉ được đọc qua API:

- HTTP/gRPC endpoints, cả API v1, API v2 và đường quản trị;
- background jobs, cron, consumer của message broker và webhook;
- database query trực tiếp, report export, notebook và data warehouse;
- cache, file/object storage, search index và CDN;
- các thao tác nội bộ giữa service, kể cả khi cùng VPC;
- luồng khôi phục, replay, migration và hỗ trợ sự cố.

Điểm cần review là **thao tác thực sự xảy ra ở đâu**, ai có thể gọi thao tác đó và có PEP nào bảo vệ nó. Các đường đọc dữ liệu cần biện pháp bảo vệ không nhất thiết giống các đường cấp quyền hay chuyển tiền, nhưng đều cần mô tả rõ.

## 4. Chọn vị trí đặt PEP theo trust boundary

Không phải mọi kiểm soát đều nằm được ở một tầng. Một kiến trúc thực tế có nhiều PEP với phạm vi khác nhau, chia sẻ **bất biến bảo mật** chung.

| Vị trí | Điều PEP biết và kiểm soát tốt | Điều nó thường không đủ ngữ cảnh để quyết định | Ví dụ |
| --- | --- | --- | --- |
| **API Gateway** | Xác thực client, quota, đường dẫn, scope tổng quát, giới hạn kích thước | Ownership của từng bản ghi, trạng thái nghiệp vụ thay đổi | Chặn request thiếu token |
| **Service mesh/sidecar** | Workload identity, mTLS, service-to-service policy, network path | Người dùng có quyền trên `invoice_id` hay không | Chỉ `billing` được gọi API nội bộ `charge` |
| **Domain service** | Actor, action, metadata tài nguyên, trạng thái, tenant | Đường database bị truy cập ngoài service nếu còn tồn tại | Kiểm tra `invoice.approve` trên hóa đơn cụ thể |
| **Database** | Row/column access, ràng buộc tenant và transaction | Ý định người dùng nếu app không truyền ngữ cảnh đáng tin | Row-level security hoặc view hạn chế |
| **Message consumer** | Danh tính producer, loại event, version, trạng thái xử lý | Quyền tại thời điểm hiện tại nếu chỉ tin message cũ | Chặn event cũ tự cấp lại quyền đã thu hồi |
| **Data export/egress** | Dữ liệu rời hệ thống, bên nhận và loại xuất | Tính hợp lệ của mục đích nếu không có business context | Chặn xuất dữ liệu PII cho đích chưa được duyệt |

**Phòng vệ chiều sâu** nghĩa là có kiểm soát bổ trợ khi một lớp lỗi, không phải lặp một đoạn `if role == admin` ở mọi nơi. Một cách chia tầng thường hữu ích:

1. Gateway xác thực client và loại bỏ input không hợp lệ.
2. Service-to-service PEP xác thực workload và chỉ chấp nhận các lời gọi được phép.
3. Domain PEP phân quyền **actor–action–resource** theo tenant và trạng thái hiện tại.
4. Data layer giới hạn row/column và audit, giảm tác động nếu service bỏ sót một điều kiện.
5. Egress PEP giới hạn dữ liệu chia sẻ ra tổ chức hoặc đối tác.

### 4.1. PEP nào chịu trách nhiệm quyết định cuối?

Với hành động `document.read`, **domain service** thường là nơi có metadata chính xác để quyết định xem tài liệu của tenant nào, có bị khóa hay chia sẻ với ai. Gateway và mesh có thể giảm bề mặt tấn công nhưng không thay cho domain PEP. Tại database, các ràng buộc tenant hỗ trợ ngăn lỗi thực thi bằng một lớp bảo vệ độc lập.

Với truy cập mạng giữa workloads, một PEP ở mesh có thể là điểm thực thi phù hợp cho policy loại “service A được kết nối service B”; domain service vẫn cần xử lý “service A được thay đổi hóa đơn nào”.

## 5. Hợp đồng ra quyết định: từ Allow/Deny tới phạm vi thực thi

Một PDP có thể trả về kết quả đơn giản `allow` hoặc `deny`. Trong hệ thống phức tạp, kết quả còn có thể chứa **phạm vi tài nguyên, trường được trả, nghĩa vụ bắt buộc và hạn hiệu lực**. Tên trường và cấu trúc sau chỉ minh họa, không phải chuẩn bắt buộc:

```json
{
  "decision": "allow",
  "action": "document.read",
  "resource_ref": "doc_492",
  "policy_version": "policy-2026-12",
  "constraints": {
    "tenant_id": "tenant-a",
    "allowed_fields": ["id", "title", "summary"],
    "max_classification": "internal"
  },
  "obligations": {
    "audit": true
  },
  "valid_until": "2026-12-03T10:15:00Z"
}
```

**Nguyên tắc bắt buộc:** PEP chỉ được thực hiện thao tác khi tất cả điều kiện cần đã được kiểm chứng và **các constraint có thể thực thi đầy đủ**. Nếu PEP không biết cách áp dụng `allowed_fields` hoặc không thể đáp ứng yêu cầu audit bắt buộc, không được trả toàn bộ dữ liệu rồi coi đó là `allow`.

### 5.1. Xử lý trạng thái không xác định

Ở cấp thiết kế, có thể phân biệt:

| Kết quả PDP | Ý nghĩa | Hành vi PEP khuyến nghị |
| --- | --- | --- |
| `allow` có hiệu lực | Chính sách cho phép với điều kiện rõ ràng | Thực thi **chỉ trong phạm vi** và kiểm tra obligations |
| `deny` | Chính sách xác định không được phép | Dừng thao tác, trả mã lỗi có kiểm soát |
| `not_applicable` | Không có chính sách phù hợp | Mặc định từ chối trừ khi có chính sách tổng hợp rõ ràng |
| `indeterminate` hoặc lỗi | Không quyết định được do thiếu thuộc tính, PDP lỗi, timeout | Mặc định từ chối thao tác nhạy cảm; không diễn giải thành allow |
| Hết hạn/không đúng đối tượng | Kết quả cũ hoặc áp dụng sai actor/resource/action | Không dùng; đánh giá lại theo contract |

Trong một số policy engine, `not_applicable` hay `indeterminate` có semantics riêng; bảng này chỉ mô tả **quyết định thực thi cuối** phải an toàn. Định nghĩa bộ quy tắc kết hợp khi nhiều policy cùng áp dụng: ví dụ explicit deny có ưu tiên hay không, conflict xử lý thế nào, audit cho trường hợp nào. Không phó mặc cho thứ tự ngẫu nhiên của các dòng cấu hình.

### 5.2. Quyết định phải gắn với tài nguyên cụ thể

`allow(document.read)` chung cho toàn bộ request có thể không đủ khi mỗi tài liệu có owner/classification khác nhau. Quyết định cần ràng buộc với **principal, resource, action, tenant, policy version** và các thuộc tính ngữ cảnh quan trọng. Nếu service lấy metadata của `doc_A` để xin allow rồi lại đọc `doc_B`, PEP đã áp dụng quyết định sai đối tượng.

## 6. Kiến trúc ví dụ: hệ thống tài liệu đa tenant

Giả sử nền tảng cho người dùng xem, chia sẻ, tải xuống và xuất báo cáo tài liệu. Tài nguyên có `document_id`, `tenant_id`, `owner_id`, `classification` và trạng thái `locked`.

```mermaid
flowchart LR
    U["Người dùng tenant A"] --> GW["Gateway: xác thực JWT, rate limit"]
    GW --> DOC["Document API: domain PEP"]
    DOC -->|Actor/action/resource/context| PDP["PDP: policy versioned"]
    ID["Identity & membership PIP"] --> PDP
    META["Resource metadata PIP"] --> PDP
    PAP["Policy admin: review và phát hành"] --> PDP
    DOC -->|Scoped query| DB[("Document DB: tenant RLS")]
    DOC --> EXP["Export PEP"]
    EXP --> STORE[("Object storage: scoped access")]
    DOC --> AUD["Audit sink"]
```

**Bất biến bảo mật cần giữ:**

1. Người dùng tenant A không đọc, sửa, tải hoặc xuất tài liệu tenant B, kể cả khi biết chính xác `document_id`.
2. Role `viewer` chỉ đọc đúng trường được phép; role `editor` không tự cấp quyền `share_public` khi policy yêu cầu admin/owner.
3. Service `document-worker` không được dùng quyền service account rộng để thay mặt user thực hiện hành động không được user cấp phép.
4. Tài liệu `locked` không bị chỉnh sửa chỉ vì request đến từ API cũ hoặc batch job.
5. Không lộ token, đường dẫn object storage có quyền rộng hay metadata tenant khác trong lỗi và audit.

### 6.1. Bảo vệ khỏi BOLA/IDOR

Một request như:

```http
GET /api/documents/doc_492 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
X-Tenant-ID: tenant-b
```

không cho phép actor tenant A chọn tenant B. Server xác minh token/session, xác định tenant hiện tại từ nguồn được tin cậy, truy vấn metadata tài liệu và kiểm tra quyền đối với tài liệu cụ thể. Nếu `doc_492` thuộc tenant B, PEP từ chối hoặc trả phản hồi không tiết lộ tồn tại theo chính sách, **bất kể header `X-Tenant-ID` chứa gì**.

### 6.2. Metadata tài nguyên cũng có thể nhạy cảm

PEP có thể cần lấy metadata để quyết định nhưng không được trả metadata ấy trước khi phân quyền. Ví dụ xem tiêu đề, tác giả hoặc nhãn classification để “giải thích tại sao deny” có thể làm lộ tài liệu không thuộc quyền. Hãy tạo mã lỗi chung và correlation ID opaque; log nội bộ phục vụ điều tra phải được phân quyền theo tenant và hạn lưu.

## 7. Pseudocode: PEP đúng trách nhiệm trong Domain Service

Đoạn dưới minh họa thứ tự và điều kiện thực thi, **không phải API của một framework hoặc PDP cụ thể**:

```python
def read_document(request):
    # Nguồn xác thực được middleware kiểm chứng, không lấy từ header tự khai.
    principal = verified_auth_context(request)
    if principal is None:
        return unauthorized()

    document_id = parse_and_validate_resource_id(request.path.document_id)

    # Lookup metadata tối thiểu; không tiết lộ metadata ra bên ngoài.
    meta = document_repository.load_authorization_metadata(document_id)
    if meta is None:
        return safe_not_found()

    # PEP sử dụng actor, action và tài nguyên cụ thể để xin quyết định.
    decision = policy_decision_point.evaluate(
        principal=principal,
        action="document.read",
        resource={
            "id": meta.id,
            "tenant_id": meta.tenant_id,
            "owner_id": meta.owner_id,
            "classification": meta.classification,
            "locked": meta.locked,
            "version": meta.version
        },
        context=trusted_request_context(request)
    )

    if not decision.is_valid_allow_for(
        principal=principal,
        action="document.read",
        resource_id=meta.id
    ):
        audit_denial_safely(principal, "document.read", document_id)
        return safe_denial()  # Policy có thể chọn 403/404 để tránh enumeration

    allowed_fields = decision.require_field_scope()
    tenant_scope = decision.require_tenant_scope()

    # Query có ràng buộc tenant và version; tránh lấy toàn bộ rồi mới lọc.
    document = document_repository.read_projected(
        id=meta.id,
        tenant_id=tenant_scope,
        expected_version=meta.version,
        fields=allowed_fields
    )
    if document is None:
        return retry_or_reauthorize_on_conflict()

    if decision.obligations.audit_required:
        if not audit_access_with_required_guarantee(
            principal, meta.id, decision.policy_version
        ):
            return handling_defined_by_audit_policy()

    return serialize_allowed_view(document, allowed_fields)
```

**Điểm cần chú ý:**

- `verified_auth_context` kiểm tra thông tin xác thực và có provenance rõ. `trusted_request_context` không được chứa role/tenant do client tự khai chưa kiểm chứng.
- `is_valid_allow_for` không chỉ kiểm tra chuỗi `allow` mà còn xác minh kết quả thuộc đúng actor, action, resource và còn hạn theo hợp đồng.
- Query giới hạn tenant và trường ở nơi truy xuất; tránh `SELECT *` rồi lọc trong serializer nếu có nguy cơ dữ liệu bị đưa sang log/cache/nhánh lỗi.
- Metadata có thể thay đổi giữa lúc đánh giá và truy vấn. `expected_version` minh họa một hàng rào đồng bộ; với thao tác ghi, thường cần transaction/conditional update hoặc reauthorization phù hợp.
- Nếu audit là nghĩa vụ bắt buộc, phải thiết kế tính bền vững của audit và chính sách khi audit không ghi được. **Trace chẩn đoán không tự động thay thế audit bảo mật.**

### 7.1. Một lỗi PEP điển hình

```python
# KHÔNG AN TOÀN: chỉ kiểm tra danh tính, không kiểm tra quyền tài nguyên.
def get_document_bad(request):
    if verify_token(request.authorization):
        return database.load_document(request.params["id"])
    return unauthorized()
```

Vấn đề không nằm ở hàm `verify_token` có sai hay không; nó có thể đúng hoàn toàn. Lỗi là **thiếu quyết định phân quyền theo tài nguyên và không có PEP tại data access**.

## 8. Identity propagation và confused deputy

Một distributed service có thể có hai danh tính đồng thời:

- **Workload identity:** Service A được phép gọi endpoint nào của Service B.
- **End-user identity/authorization context:** User U được phép yêu cầu tác vụ nào trên tài nguyên R.

Service B cần đánh giá đúng quan hệ giữa hai danh tính. Nếu chỉ tin workload A vì “service nội bộ”, A có thể trở thành **confused deputy**: dùng quyền rộng của mình để phục vụ yêu cầu mà user U không được phép.

Ví dụ: `Export Service` có service account được đọc tất cả tài liệu để thực hiện export hợp lệ. Người dùng tenant A gọi `POST /exports` với `document_id` của tenant B. Nếu Export Service chỉ kiểm tra rằng request đến từ `Document Service` đáng tin cậy, không xác minh actor và phạm vi tài liệu thì attacker có thể xuất dữ liệu chéo tenant.

**Cách thiết kế:**

1. Xác thực workload giữa các service bằng mTLS/workload identity hoặc cơ chế được phê duyệt.
2. Truyền **ngữ cảnh ủy quyền người dùng** qua cơ chế có bảo vệ toàn vẹn, audience và expiry; không tin các header `X-User-ID`/`X-Role` do client tự đặt.
3. Tại PEP của nơi có side effect, xác minh **cả quyền của workload lẫn quyền nghiệp vụ của actor** hoặc một mô hình ủy quyền đã định nghĩa tường minh.
4. Nếu tác vụ kéo dài bất đồng bộ, dùng **business intent được phê duyệt**, phạm vi quyền hữu hạn và cơ chế thu hồi/kiểm tra lại theo chính sách. Không lưu access token của user vô hạn trong queue.
5. Xác định rõ tác vụ nào service được phép chạy **nhân danh chính nó** (ví dụ cleanup theo policy) và tác vụ nào cần bằng chứng quyền của user.

Điều này cũng bảo vệ khỏi lỗi trong adapter API v1/v2: sự khác biệt phiên bản chỉ nên thay format request/response, không làm suy giảm phân quyền chung.

## 9. Policy-as-code, quản lý thay đổi và tính nhất quán

Một PEP đáng tin cần chính sách được quản lý. Policy có thể được viết thành cấu hình, policy-as-code hoặc dữ liệu trong hệ thống IAM, nhưng phải có **owner, version, review, kiểm thử và khả năng truy nguyên thay đổi**.

Ví dụ mô hình chính sách **giả lập**, không phải cú pháp của một engine cụ thể:

```yaml
policy_id: document-read-v3
status: approved
action: document.read
effect: allow_if
conditions:
  - authenticated_principal
  - principal.tenant_id == resource.tenant_id
  - resource.status != deleted
  - principal.role in [viewer, editor, admin]
constraints:
  viewer:
    allowed_fields: [id, title, summary]
  editor:
    allowed_fields: [id, title, summary, body]
  admin:
    allowed_fields: [id, title, summary, body, classification]
default_effect: deny
```

Đây là cách diễn đạt ý định để review. Phần triển khai thật cần mô hình đầy đủ về **owner, share grants, trạng thái locked, phân loại dữ liệu, quyền theo vai trò và cách kết hợp policy**. Không nên xây authorization thực bằng parser YAML tùy ý thiếu kiểm thử.

### 9.1. PAP phải được bảo vệ như đường thay đổi đặc quyền

Người có quyền sửa policy có thể ảnh hưởng hàng triệu yêu cầu. Vì vậy:

- Bảo vệ repository/cấu hình policy bằng review, phân quyền ghi, lịch sử và phê duyệt phù hợp.
- Chạy test cho phép và test từ chối trước khi phát hành; xác minh không vô tình mở rộng quyền.
- Phân biệt quyền **đề xuất**, **phê duyệt**, **phát hành** và **thực thi** nếu mức rủi ro yêu cầu.
- Ký hoặc ràng buộc integrity khi phân phối policy tới nhiều node; giữ version và nguồn gốc rõ.
- Có quy trình rollback policy nhưng không hồi phục một chính sách yếu đã biết mà thiếu đánh giá.

**Ví dụ:** Việc thêm điều kiện `role == "support"` vào `document.read` có thể hợp lệ cho một phần tài liệu và bất hợp lệ với tài liệu có thông tin nhạy cảm. Review phải đánh giá phạm vi tài nguyên và dữ liệu, không chỉ xem cú pháp policy có đúng.

### 9.2. Tránh drift giữa các PEP

Nếu API Gateway dùng policy v2, Domain Service dùng v3, database dùng rule từ năm trước, request có thể được cho phép ở một nơi nhưng từ chối hoặc lộ dữ liệu ở nơi khác. Cần:

1. Định danh version và chính sách tương thích giữa các tầng.
2. Quy định trách nhiệm cuối cho từng bất biến.
3. Có kiểm thử tích hợp qua đúng đường gọi và các phiên bản đang chạy.
4. Theo dõi quyết định khác nhau bất thường theo cùng actor–action–resource.
5. Kiểm soát thời điểm rollout, rollback và hết hạn policy cũ.

## 10. Caching quyết định, TOCTOU và trạng thái thay đổi

Gọi PDP cho mỗi thao tác có thể tăng latency và tạo phụ thuộc vận hành. Caching có thể phù hợp với một số quyết định, nhưng **authorization decision là dữ liệu có hạn sử dụng và phụ thuộc ngữ cảnh**.

### 10.1. Cache key phải đầy đủ phạm vi

Ví dụ key chỉ là `(actor_id, action)` sẽ gây lỗi nếu actor có quyền đọc tài liệu A nhưng không có quyền đọc tài liệu B. Key cần bao gồm các thuộc tính ảnh hưởng đến quyết định, chẳng hạn:

- Principal/tenant, workload và loại hành động;
- Resource ID, tenant, classification, owner hoặc resource version;
- Policy version, trạng thái membership/role và các claim có hạn;
- Thông tin context có ảnh hưởng (ví dụ environment hoặc điều kiện truy cập).

Ngay cả key đầy đủ vẫn cần **TTL, invalidation hoặc revalidation** theo mức rủi ro. Quyền admin bị thu hồi phải có giới hạn độ trễ có thể chấp nhận, đặc biệt với tác vụ nhạy cảm. Không dùng quyết định cache quá hạn chỉ để tiếp tục phục vụ khi PDP lỗi nếu chính sách không cho phép.

### 10.2. TOCTOU: kiểm tra rồi dữ liệu thay đổi

Đây là mẫu lỗi:

```text
T1: PEP đọc document.owner = user-A, status = DRAFT.
T2: PDP cho phép user-A sửa.
T3: Một tiến trình khác chuyển owner sang user-B hoặc khóa document.
T4: PEP ghi nội dung mà không kiểm tra lại owner/status.
```

Kết quả: một quyết định hợp lệ ở T2 được dùng trên tài nguyên **khác trạng thái** tại T4.

**Kiểm soát:** thực thi điều kiện trong cùng transaction phù hợp hoặc dùng conditional update với resource version, owner, tenant và trạng thái; nếu không khớp, từ chối hoặc đánh giá lại. Với tác vụ đa dịch vụ, thiết kế state machine và reauthorization ở nơi có side effect; không kỳ vọng một transaction phân tán luôn tồn tại.

Ví dụ pseudo-SQL (tham số phải được bind an toàn; chỉ mô tả ý tưởng):

```sql
UPDATE documents
SET body = :new_body, version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :verified_actor_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Chỉ coi là thành công khi đúng 1 hàng được cập nhật.
```

Phép kiểm tra authorization đầy đủ có thể phức tạp hơn điều kiện SQL này; nó là **lớp bảo vệ bổ sung** chống thay đổi trạng thái giữa check và write.

## 11. PEP tại hàng đợi và công việc bất đồng bộ

Với `POST /exports`, Gateway có thể nhận request, nhưng công việc export thực sự chạy sau vài phút trong worker. Nếu quyền của người dùng đã bị thu hồi, tài liệu đổi tenant hoặc bị khóa trong khoảng chờ, worker phải xử lý theo **semantics ủy quyền** được thiết kế trước.

Một quy trình an toàn:

1. API xác thực và tạo **business intent** với actor, action, resource, tenant, phạm vi export, expiry và mã tác vụ được bảo vệ toàn vẹn.
2. Ghi intent và outbox event trong transaction cục bộ để tránh tình trạng có job nhưng không có trạng thái nghiệp vụ.
3. Broker chỉ cho producer/consumer được cấp phép và giới hạn payload chứa dữ liệu nhạy cảm.
4. Worker xác thực nguồn message, không tin metadata `actor_role` do producer tùy ý gắn.
5. PEP tại worker kiểm tra lại điều kiện có thể thay đổi theo chính sách: tenant, classification, quyền chia sẻ, trạng thái khóa và thời hạn intent.
6. Export PEP áp dụng field-level scope và chỉ gửi output đến storage/recipient được phép.
7. Retry và replay dùng idempotency key, không mở rộng quyền hoặc thực hiện export trùng; kết quả được audit.

**Lưu ý:** Không phải mọi tác vụ đã được phê duyệt đều cần reauthenticate người dùng tại thời điểm worker chạy. Có những business intent hợp lệ với quyền đã được đóng gói và thời hạn cụ thể. Điều quan trọng là **mô hình ủy quyền phải rõ ràng, có phạm vi hữu hạn, được xác minh tại nơi thực thi** và không để một message cũ trở thành quyền vĩnh viễn.

## 12. Fail securely khi PDP, PIP hoặc policy không sẵn sàng

Chính sách thất bại theo nhiều cách: timeout, network partition, dữ liệu PIP sai, cache cũ, policy chưa được phát hành, version không tương thích hoặc lỗi deserialize. Hãy phân biệt **quyết định từ chối của policy** với **không đủ thông tin để ra quyết định**; cả hai không dẫn đến tự động `allow`.

| Sự cố | Hành vi khuyến nghị tại PEP | Hệ quả vận hành cần chuẩn bị |
| --- | --- | --- |
| PDP trả deny | Chặn thao tác; thông báo đúng ngữ nghĩa và không lộ dữ liệu | Audit deny, hỗ trợ quy trình cấp quyền |
| PDP timeout | Từ chối chức năng nhạy cảm hoặc trả lỗi tạm thời | Retry budget, circuit breaker, monitoring |
| PIP không có tenant/owner đáng tin | Không suy đoán owner từ header client | Cách ly bản ghi lỗi metadata, quy trình bổ sung dữ liệu |
| Policy chưa nạp xong | Không chấp nhận mặc định mọi hành động | Startup/readiness gate hoặc policy snapshot đã phê duyệt |
| Policy bị thu hồi | Ngừng dùng snapshot hết hiệu lực | Version pin/invalidation và xử lý job tồn đọng |
| Audit bắt buộc không ghi được | Thực hiện chính sách nghiệp vụ/audit đã xác định trước | Hàng đợi audit bền vững hoặc chặn tác vụ theo yêu cầu |
| Cache quyết định hết hạn | Từ chối hoặc hỏi PDP lại; không gia hạn âm thầm | Giới hạn độ trễ khi quyền bị thu hồi |

Một **fallback được phê duyệt** có thể dùng bản policy đã ký, còn hạn và đúng môi trường để duy trì chức năng thiết yếu, miễn nó được đánh giá rủi ro và không tự mở rộng quyền. Đây phải là thiết kế trước sự cố, có telemetry, hạn hiệu lực và cơ chế thu hồi. Không triển khai đường `except PDPTimeout: return allow`.

### 12.1. Fail securely nhưng vẫn quản lý khả dụng

Chức năng công khai đã được phân loại có thể vẫn hoạt động khi PDP lỗi nếu không yêu cầu decision nhạy cảm. Các thao tác cấp quyền, xuất PII, chuyển tiền hoặc thay đổi tài nguyên cần giới hạn chặt. Không đồng nhất fail securely với “tắt tất cả hệ thống”; hãy xác định trước tính chất bảo mật của mỗi operation.

**Circuit breaker** có thể hạn chế số kết nối tới PDP đang lỗi nhưng không được chuyển trạng thái breaker thành cơ chế miễn kiểm tra quyền. Các request không thể xác minh phải nhận lỗi an toàn và có correlation ID, thay vì được cấp quyền tạm bằng suy đoán.

## 13. Threat modeling cho PEP

| Nguy cơ | Kịch bản khai thác | Hậu quả | Hàng rào bảo vệ |
| --- | --- | --- | --- |
| **Bypass PEP** | API v2 có authorize nhưng API v1 hoặc admin endpoint đọc DB trực tiếp | Truy cập tài nguyên trái phép | Một domain gate chung, inventory mọi entry point, test đường vòng |
| **BOLA/IDOR** | User có token hợp lệ đoán ID tài liệu tenant khác | Lộ dữ liệu chéo tenant | Actor–action–resource, kiểm tra tenant/owner tại server |
| **Client-supplied privilege** | Request mang `X-Role=admin` hoặc `tenant_id` giả | Nâng quyền | Verified identity và PIP đáng tin; bỏ qua header tự khai |
| **Confused deputy** | Service có quyền rộng thực hiện export cho caller không đủ quyền | Truy xuất vượt phạm vi | Xác minh workload và end-user intent tại điểm side effect |
| **Policy drift** | Gateway và service chạy policy khác nhau | Quyết định lệch, lỗi deny/bypass | Versioning, compatibility tests, telemetry |
| **Stale allow cache** | Quyền bị thu hồi nhưng quyết định cũ còn hiệu lực | Quyền tiếp tục được dùng | TTL/invalidation, revalidate tác vụ nhạy cảm |
| **TOCTOU** | Owner/tenant/status đổi sau kiểm tra | Ghi trái quyền | Transaction/conditional write, resource version |
| **Incomplete obligations** | PDP yêu cầu mask field nhưng PEP trả entity đầy đủ | Rò dữ liệu nhạy cảm | Enforce projection trước read/export; từ chối nếu không thực thi |
| **PDP outage bypass** | Code bắt exception rồi `allow=true` | Tất cả request vượt kiểm tra | Fail securely và kiểm thử fault injection |
| **Policy tampering** | Caller/service tự sửa rule hoặc policy bundle | Mở rộng quyền diện rộng | PAP bảo vệ, integrity, review, phân quyền ghi |
| **Decision replay** | Dùng allow của actor A/tài liệu A cho actor B/tài liệu B | Truy cập sai đối tượng | Binding actor–action–resource, freshness/version |
| **Insecure audit/log** | Log nguyên token, PII, policy input | Rò dữ liệu qua observability | Field allowlist, masking, audit ACL/retention |

**Ranh giới tin cậy đặc biệt nguy hiểm:** việc gửi một **quyết định** qua mạng không tự biến nó thành đáng tin. Nếu PDP là service từ xa, PEP phải xác thực kênh/danh tính và kiểm tra kết quả trả về có đúng request, đúng phiên bản chính sách và còn hiệu lực. Tránh coi JSON `{"decision":"allow"}` từ một nguồn bất kỳ là lệnh có quyền.

## 14. Kiểm thử PEP: có chặn đúng lúc và đúng đối tượng?

Kiểm thử PEP phải chứng minh **deny thật sự ngăn truy cập và ngăn side effect**, kể cả khi lời gọi đi qua những tuyến khác nhau. Test “PDP trả false” chỉ chứng minh một phép tính; nó chưa chứng minh service không lộ dữ liệu.

### 14.1. Ma trận kiểm thử tích hợp

| Tình huống | Đầu vào/thao tác | Kỳ vọng |
| --- | --- | --- |
| Đọc tài liệu hợp lệ | User tenant A có quyền với document A | Chỉ trường được phép, audit theo policy |
| Chéo tenant | User tenant A đọc document B | Từ chối; không lộ title, owner hoặc existence trái policy |
| Giả mạo role | Header `X-Role=admin` không khớp token | Không nâng quyền |
| Truy cập API cũ | Gọi v1, v2 và admin endpoint cho cùng resource | Cùng bất biến authorization |
| Service-to-service | Workload chưa được phép gọi API nội bộ | Mesh/gateway/service PEP chặn đúng tầng |
| Bypass qua worker | Queue message chứa resource khác tenant | Consumer PEP chặn trước export/side effect |
| PIP thiếu metadata | Resource thiếu owner/tenant | Không suy diễn thành public hoặc allow |
| PDP timeout | Mô phỏng lỗi policy engine | Không đọc/ghi tài nguyên nhạy cảm |
| Quyết định hết hạn | Replay `allow` cũ sau thay quyền | Không dùng quyết định cũ |
| Field constraints | Viewer được phép đọc title nhưng không body | Body không xuất hiện trong response, cache, export hoặc logs |
| TOCTOU | Resource đổi owner/status giữa check và write | Conditional write thất bại hoặc reauthorize |
| Policy đổi phiên bản | Rolling deploy, cache cũ và rollback | Không có khoảng trống policy mở quyền |
| Audit bắt buộc lỗi | Audit sink không ghi được | Hành vi đúng theo nghĩa vụ đã phê duyệt, không báo giả thành công |
| Concurrent requests | Hai request thay đổi cùng tài nguyên | State/owner/invariants được giữ trong transaction |

### 14.2. Kiểm tra nhiều đường vào

Với cùng cặp `principal/resource`, hãy chạy test qua REST, gRPC, admin API, event consumer, scheduled job và export API nếu chúng tồn tại. Xác minh không chỉ HTTP status mà cả:

- Số hàng database thay đổi, thuộc tính nào được đọc/ghi;
- Object được tạo trong storage, cache và search index;
- Message/event gửi sang broker hoặc bên thứ ba;
- Audit record và kết quả policy được ghi an toàn;
- Dữ liệu nào xuất hiện trong logs, traces và thông báo lỗi.

Một HTTP 403 ở Gateway không đủ nếu worker đã hoàn tất export trước khi Gateway trả lỗi. Ngược lại, một API trả 200 chưa chắc sai nếu hợp đồng cho phép trả một **view đã giảm trường** đúng phạm vi.

### 14.3. Property test cho invariant đa tenant

Ví dụ một thuộc tính cần đúng với **mọi** đầu vào được sinh trong test:

```text
For every authenticated principal p, resource r, action a:
  if p.tenant != r.tenant and no approved cross-tenant grant exists:
      no protected read, write, export or side effect may succeed,
      regardless of endpoint version, retry count, headers or worker path.
```

Tính chất trên phải được điều chỉnh nếu có cross-tenant sharing hợp lệ, nhưng vẫn cần chứng minh grant rõ ràng được kiểm tra đúng phạm vi và hạn hiệu lực. Kiểm tra các trường hợp role lạ, resource thiếu metadata, policy không tải được và request cùng lúc để bắt lỗi mà unit test giản đơn khó phát hiện.

## 15. Observability và vận hành PEP

PEP là điểm chặn nên cần telemetry để phát hiện deny bất thường, policy outage hoặc regression; tuy nhiên log không được trở thành đường rò thông tin quyền và dữ liệu.

| Tín hiệu | Giúp trả lời | Giới hạn an toàn |
| --- | --- | --- |
| `authz_decisions_total` theo action/result | Tỉ lệ allow/deny thay đổi sau rollout? | Tránh label chứa user ID hoặc document ID cardinality cao |
| `authz_decision_latency` | PDP/PIP có làm chậm request? | Phân tách theo action và policy version được kiểm soát |
| `authz_indeterminate_total` | Lỗi nào khiến không quyết định được? | Nhóm reason hữu hạn, không log secret |
| `authz_cache_hit_rate` và TTL | Cache có giảm tải hoặc giữ allow cũ? | Không log raw decision chứa PII |
| `policy_version` | Node đang chạy policy nào? | Không tiết lộ cấu hình nhạy cảm cho người không có quyền |
| `authz_policy_disagreement` | Gateway/domain/database có lệch kết quả? | Thử nghiệm và so sánh ở phạm vi được phép |
| `audit_write_failure` | Nghĩa vụ audit có được thực hiện? | Audit riêng có integrity và quyền đọc hạn chế |

Nên có cảnh báo có owner khi PEP bypass test thất bại, PDP timeout tăng, policy version lệch hoặc tỷ lệ deny thay đổi lớn sau deploy. Đặc biệt, **deny giảm đột ngột** không nhất thiết là hệ thống an toàn hơn; có thể policy bị nới hoặc một đường truy cập bỏ qua PEP.

### 15.1. Khi điều tra sự cố

Cần có correlation ID, actor/workload ID ở định dạng bảo vệ, action, resource reference tối thiểu, policy version và loại kết quả. Chỉ người/phần mềm có quyền phù hợp được xem audit. **Trace ID không phải credential**, không nên cấp quyền xem tài liệu chỉ vì người dùng cung cấp được trace ID của request.

## 16. Bài thực hành: PEP trong dịch vụ xuất dữ liệu

**Bối cảnh:** Nền tảng quản lý tài liệu của nhiều doanh nghiệp có hai API:

- `GET /documents/{id}` đã kiểm tra owner và tenant.
- `POST /exports` nhận danh sách `document_ids`, ghi queue, sau đó worker dùng service account quyền rộng để tải và nén tài liệu. Worker tin `tenant_id` bên trong message và không hỏi PDP.

Nhóm phát triển cho rằng hệ thống an toàn vì Gateway xác thực JWT và chỉ người đăng nhập mới gọi được `POST /exports`.

**Câu hỏi:**

1. Nêu ít nhất ba trust boundary và các nơi cần thực thi chính sách.
2. Vì sao kiểm tra `authenticated == true` ở Gateway không đủ?
3. Nếu user tenant A gửi ID tài liệu tenant B vào danh sách export thì hệ thống phải làm gì?
4. Nếu quyền của user bị thu hồi sau khi job được xếp hàng thì worker xử lý ra sao?
5. Khi PDP timeout giữa lúc worker xử lý, có thể xuất phần dữ liệu đã đọc rồi báo thành công không?
6. Cần test và bằng chứng gì trước khi triển khai sửa lỗi?

**Hướng phân tích:**

1. Các boundary gồm client→Gateway, Gateway→Export API, API→queue, queue→worker, worker→Document DB/Object Storage và export→người nhận. PEP tại API kiểm tra intent; worker PEP kiểm tra quyền trước khi tạo dữ liệu; storage/egress thêm giới hạn quyền độc lập.
2. Xác thực chỉ xác minh danh tính. Service account rộng là một **deputy** có thể bị lợi dụng để đọc tài liệu khác tenant. Phân quyền phải gắn với từng `document_id` và action `document.export`, có thể khác `document.read`.
3. PEP từ chối tài liệu không được phép, đồng thời hợp đồng export phải xác định rõ xử lý **toàn bộ job hay một phần**. Với export nhạy cảm, chọn cơ chế không phát hành bundle nếu thiếu quyền trên bất kỳ thành phần nào có thể dễ kiểm soát hơn. Không lộ metadata tài liệu bị từ chối trong response.
4. Dùng một business intent có actor, tenant, scope, expiry và policy xử lý quyền bị thu hồi được phê duyệt. Worker xác minh trạng thái quyền trước side effect theo hợp đồng, không tin message là giấy phép vĩnh viễn.
5. Nếu nghĩa vụ policy không thể được đáp ứng, worker dừng và không phát hành export chưa hoàn tất. Tài liệu tạm phải nằm ở vùng cách ly có TTL và ACL; trạng thái job phản ánh **FAILED/RETRYABLE/PENDING_REVIEW** theo chính sách, không báo thành công giả.
6. Chạy negative tests chéo tenant, giả mạo message, token hết hạn, thay quyền trong lúc chạy, PDP timeout, policy drift, retry/replay và kiểm tra storage không chứa bundle trái phép. Đọc audit có bằng chứng actor, action, resource và policy version; không log body/PII.

**Thiết kế được đề xuất:** Domain PEP xác minh danh sách tài nguyên trước khi tạo job; worker PEP đánh giá lại quyền phù hợp tại lúc tạo tác dụng phụ; truy vấn database giới hạn tenant và trường; export output dùng đường lưu tạm có ACL/TTL; mọi đường phát hành bundle qua egress PEP kiểm tra người nhận. Sửa lỗi phải bao quát cả đường xuất dữ liệu, không chỉ endpoint đọc thông thường.

## 17. Checklist review kiến trúc PEP

Khi đánh giá một hệ thống chuẩn bị triển khai, reviewer nên yêu cầu câu trả lời và bằng chứng cho những điểm sau:

1. **Protected action:** Những hành động/tài nguyên nào cần policy, kể cả API cũ, admin, batch, cache, queue và export?
2. **Complete mediation:** Có đường nào tạo side effect hoặc trả dữ liệu mà không đi qua PEP phù hợp không?
3. **Trust boundary:** Ai có thể tạo dữ liệu yêu cầu, truyền danh tính/tenant/context và thay policy hay decision?
4. **Verified identity:** Workload identity và end-user authorization có được phân biệt, ràng buộc audience/expiry và xác minh ở hop cần thiết không?
5. **Authoritative attributes:** Role, tenant, owner, classification và trạng thái resource lấy từ nguồn nào? Có tin client header hoặc message thiếu bảo vệ không?
6. **Decision contract:** PEP xử lý `allow`, `deny`, `not_applicable`, `indeterminate`, expiry, constraints và obligations ra sao?
7. **Enforcement thực tế:** Có field projection, tenant-scoped query và ràng buộc ở database hoặc nơi ghi side effect không?
8. **Consistency và freshness:** Policy version, cache TTL, revocation và TOCTOU được kiểm soát thế nào?
9. **Fail securely:** Nếu PDP/PIP/audit lỗi, thao tác nhạy cảm có bị chặn hoặc xử lý theo phương án đã phê duyệt không?
10. **Defense in depth:** Gateway, mesh, domain, database, broker và egress có vai trò bảo vệ rõ, không phó mặc cho một lớp không đủ ngữ cảnh không?
11. **Negative tests:** Đã thử chéo tenant, role spoofing, API cũ, worker, decision replay, stale cache và policy timeout chưa?
12. **Operations:** Có owner, logging/audit đúng mức, giám sát deny, policy drift và quy trình rollback policy an toàn chưa?

Đầu ra mong đợi của review là **bản đồ entry point–protected action–PEP**, hợp đồng PDP/PIP/PAP, danh sách bất biến, chính sách có version, kiểm thử đúng đường gọi và phương án xử lý khi dependency kiểm soát quyền gặp lỗi.

## 18. Tổng kết

**Policy enforcement point là nơi quyết định bảo mật chuyển thành hành vi hệ thống.** Một chính sách được viết đúng nhưng chỉ nằm trên tài liệu, dashboard hoặc trong PDP mà không thực thi ở đường truy cập thực tế thì không thể bảo vệ tài nguyên.

Đối với kiến trúc an toàn, hãy bảo đảm **mỗi thao tác nhạy cảm được kiểm tra tại điểm có đủ ngữ cảnh và thẩm quyền**, với danh tính đáng tin, policy hiện hành, scope tối thiểu, mặc định từ chối và kiểm soát thời điểm sử dụng. Kết hợp PEP ở Gateway, service, database, queue và egress theo đúng trách nhiệm sẽ tạo **phòng vệ chiều sâu** mà vẫn dễ review.

Câu hỏi cần lặp lại khi thiết kế là: **“Nếu caller tìm được đường đi khác, làm sai ngữ cảnh, thay đổi trạng thái giữa chừng hoặc làm PDP mất kết nối, điều gì vẫn ngăn hành động trái phép?”**. Khi trả lời được bằng sơ đồ, code kiểm soát và negative tests, PEP trở thành một mẫu kiến trúc bảo mật có thể kiểm chứng.
