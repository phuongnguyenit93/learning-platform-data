# Validation tại boundary — Case study thiết kế API an toàn

## 1. Mục tiêu học tập: vì sao cần validation ngay tại ranh giới?

Một API không chỉ chuyển JSON thành object. Nó nhận dữ liệu từ một chủ thể có mức tin cậy khác, diễn giải dữ liệu thành **lệnh nghiệp vụ**, rồi có thể dùng quyền của chính server để đọc database, chuyển tiền, tạo file, gọi dịch vụ khác hoặc xuất dữ liệu. **Validation tại boundary** là tập hợp các bước xác minh đầu vào và ngữ cảnh **trước khi dữ liệu được dùng để ra quyết định hay tạo tác dụng phụ**, cùng những bước kiểm tra tiếp theo tại các ranh giới nội bộ.

Ví dụ: `POST /v1/invoices/{invoiceId}/refunds` nhận một request có `amount`, `currency` và `reason`. Request đúng cú pháp JSON vẫn có thể:

- Mang `invoiceId` thuộc tenant khác.
- Đưa số tiền vượt khoản có thể hoàn.
- Tự gắn `approved=true` hoặc `operatorRole=admin`.
- Chứa chuỗi hợp lệ về kiểu nhưng không phù hợp encoding, độ dài hoặc domain.
- Gửi lại nhiều lần sau timeout và tạo nhiều refund.
- Trỏ đến URL callback nội bộ để làm server gọi đến tài nguyên không được phép.

Nếu chỉ có `JSON.parse()` hoặc schema validation “mọi trường đều đúng kiểu” thì vẫn có thể thất bại về **authorization, business integrity và trust-boundary enforcement**.

Bài học thuộc chương **Case study API**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Phạm vi module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, người học có thể:

1. Chỉ ra các trust boundary khi request đi từ client tới gateway, domain service, database, queue và đối tác.
2. Phân biệt **transport/parsing, structural validation, semantic validation, business invariants, authentication và authorization**.
3. Thiết kế schema **allowlist**, giới hạn kích thước, xử lý kiểu/Unicode/canonicalization và phản hồi an toàn.
4. Ngăn **mass assignment, BOLA/IDOR, confused deputy, injection, SSRF, replay và TOCTOU** bằng kiểm soát ở đúng lớp.
5. Xây dựng endpoint hoàn tiền có thứ tự kiểm tra đúng, idempotency, transaction và error handling không fail-open.
6. Viết kiểm thử âm tính, property tests và fault injection chứng minh không có side effect trái phép.

**Luận điểm chính:** Validation là một chuỗi **kiểm chứng theo nguồn tin cậy và tác dụng dự kiến**, không phải một hàm kiểm tra kiểu đặt ở đầu controller rồi mặc định tin toàn bộ object.

## 2. Case study xuyên suốt: API hoàn tiền cho nền tảng đa tenant

Giả sử một SaaS cho nhiều doanh nghiệp quản lý hóa đơn và khoản thanh toán. Người dùng là nhân viên tài chính của tenant; một số người được quyền yêu cầu hoàn tiền, nhưng chỉ người có quyền phê duyệt mới được hoàn trên ngưỡng rủi ro. Payment Service gọi nhà cung cấp thanh toán bên ngoài và phát event cho sổ cái.

**API cần thiết kế:**

```http
POST /v1/invoices/inv_123/refunds HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: <opaque-key>

{
  "amount_minor": 250000,
  "currency": "VND",
  "reason_code": "CUSTOMER_REQUEST",
  "note": "Hoàn một phần theo yêu cầu của khách"
}
```

Trong ví dụ, `amount_minor` là số nguyên biểu diễn đơn vị nhỏ nhất theo hợp đồng tiền tệ của hệ thống; với VND, giả sử quy ước là 1 đơn vị = 1 đồng. Đây là **quy ước của API minh họa**, không phải tuyên bố mọi loại tiền có cùng số chữ số thập phân. Việc chuyển đổi phải dựa vào metadata tiền tệ đáng tin.

Một request hợp lệ phải thỏa **đồng thời**:

- Caller được xác thực; token đúng issuer, audience, hạn và ràng buộc theo thiết kế.
- Principal có quyền `refund.request` trên hóa đơn **thuộc tenant được phép**.
- Hóa đơn tồn tại và có thanh toán đủ điều kiện; amount/currency/recipient khớp nguồn dữ liệu server.
- Số tiền hoàn không vượt phần còn có thể hoàn và ngưỡng phê duyệt tương ứng.
- Request chỉ chứa những trường caller được điều khiển; `status`, `tenant_id`, `approved_by`, `payment_account` phải do server quyết định.
- Idempotency key được ràng buộc với principal/tenant/intent; request lặp không tạo hai refund.
- Nhà cung cấp thanh toán được gọi qua một đường có identity và credential giới hạn; kết quả không được tin vô điều kiện.

### 2.1. Sơ đồ kiến trúc và boundary

```mermaid
flowchart LR
  C["Browser/mobile/partner client"] -->|B1: HTTP + token + JSON| G["API Gateway"]
  G -->|B2: verified identity + request| A["Invoice API"]
  A -->|B3: resource + action| P["Policy / authorization"]
  A -->|B4: scoped query + transaction| DB[("Invoice / refund DB")]
  A -->|B5: business intent| Q["Durable queue / outbox"]
  Q -->|B6: message| W["Refund worker"]
  W -->|B7: provider request| X["Payment provider"]
  X -->|B8: authenticated callback| H["Webhook ingress"]
  H --> DB
  W --> DB
```

| Boundary | Bên gửi có thể kiểm soát gì? | Điều phải xác minh ở phía nhận |
| --- | --- | --- |
| **B1** Client → Gateway | Method, path, header, body, tốc độ gửi | Protocol, giới hạn kích thước, authn, rate limits |
| **B2** Gateway → API | Request và context có thể qua proxy | Workload/identity provenance, schema, input ambiguity |
| **B3** API → authorization | Actor, action, resource/context | Ownership, tenant, scope, policy version/freshness |
| **B4** API → database | Truy vấn, identifier, state transition | Parameter binding, row scope, constraint, concurrency |
| **B5** API → outbox/queue | Ý định và metadata async | Source of truth, integrity, schema/version, expiry |
| **B6** Queue → worker | Message có thể lặp, trễ, sai thứ tự | Identity, state, idempotency, authorization tại side effect |
| **B7** Worker → provider | Amount, recipient, credential, timeout | Binding với approved intent, endpoint/credential, response |
| **B8** Provider → webhook | Headers, payload, event ID, kết quả | Authenticity, freshness/replay, resource/amount, state transition |

**Điều quan trọng:** đi qua Gateway không có nghĩa mọi trường ở B2 trở thành đáng tin. Gateway có thể xác minh danh tính, nhưng API phải kiểm tra **từng resource**, queue worker phải kiểm tra **business intent** và webhook phải kiểm tra **nguồn callback** riêng.

## 3. Mô hình dữ liệu: input không tin cậy và nguồn có thẩm quyền

Thiết kế bắt đầu bằng **phân loại nguồn của mỗi trường**, không bắt đầu bằng việc deserialize tất cả vào entity database.

| Thuộc tính | Nguồn có thẩm quyền | Có nhận từ client? | Kiểm soát |
| --- | --- | --- | --- |
| `invoice_id` | Path do client chọn, nhưng quyền do server quyết định | Có, chỉ là **identifier** | Validate định dạng, tra invoice đúng scope, authz |
| `amount_minor` | Client đề xuất; giới hạn từ invoice/payment ledger | Có | Integer, dương, bound, remaining refundable |
| `currency` | Currency của thanh toán gốc trên server | Có thể để đối chiếu | Enum/format và equality với nguồn đáng tin |
| `reason_code` | Domain enum công khai | Có | Allowlist giá trị, quy tắc theo trạng thái |
| `note` | Dữ liệu hiển thị của user | Có | Kiểu, độ dài, Unicode, xử lý output context |
| `tenant_id` | Identity, membership và resource metadata | **Không** | Không đọc từ raw header/body để cấp quyền |
| `approved_by` | Quy trình phê duyệt server-side | **Không** | Server-owned; policy và audit |
| `refund_status` | State machine và bằng chứng provider | **Không** | Conditional transition, không mass assign |
| `payment_recipient` | Payment intent gốc được kiểm chứng | **Không** | Không cho thay qua request hoàn tiền |
| `Idempotency-Key` | Client tạo định danh ý định; server ràng buộc scope | Có | Syntax/length/entropy contract, uniqueness, payload binding |

Mỗi trường có thể hợp lệ về kiểu nhưng không hợp lệ về **quyền, ngữ nghĩa hoặc thời điểm**. Ví dụ `amount_minor=250000` là số nguyên dương, nhưng hóa đơn chỉ còn `100000` để hoàn; schema phải chấp nhận được kiểu, còn domain validation phải **từ chối thao tác**.

### 3.1. Chia cấp độ kiểm tra

1. **Transport/protocol validation:** TLS, HTTP framing, content type, body size, timeouts, encoding.
2. **Parsing/canonical representation:** JSON đúng cú pháp, cách xử lý duplicate key/Unicode/số lớn được quy định nhất quán.
3. **Structural/schema validation:** object có đúng các field, kiểu, giới hạn độ dài, pattern và enum.
4. **Semantic validation:** quan hệ giữa field, currency, tổng số, ngày/giờ, giá trị đối chiếu với dữ liệu đã biết.
5. **Authentication và context verification:** danh tính principal và workload được kiểm chứng.
6. **Authorization và business invariants:** actor–action–resource–tenant, trạng thái, quota, approval, cạnh tranh đồng thời.
7. **Sink-specific protection:** parameterized query, object storage ACL, SSRF egress policy, output encoding.
8. **Postcondition and audit:** không có side effect ngoài intent; trạng thái và quyết định được ghi an toàn.

Đây là các lớp **bổ sung**, không phải quy định bắt buộc thứ tự giống hệt ở mọi framework. Ví dụ hạn chế body size phải áp dụng **trước parse**, còn truy vấn invoice có thể phục vụ authorization và semantic validation trong cùng transaction hoặc một workflow được thiết kế phù hợp.

## 4. Kiểm soát ở HTTP ingress: bảo vệ parser và tài nguyên

Trước khi đọc body JSON, hệ thống phải có rào chắn:

- Chỉ chấp nhận method, route và media type mà endpoint hỗ trợ; từ chối `Content-Type` không hợp lệ nếu contract yêu cầu JSON.
- Giới hạn kích thước body, số header, độ sâu JSON, số phần tử collection, thời gian đọc và số request in-flight.
- Không phụ thuộc duy nhất vào `Content-Length` do client khai; cấu hình proxy/server để chống trường hợp framing mơ hồ và parser không đồng nhất.
- Đặt rate limit/quota theo nguyên tắc phù hợp với user, tenant, workload và resource; chỉ IP có thể không đại diện caller khi qua NAT/proxy.
- Dùng TLS và xác minh peer khi kết nối giữa các thành phần; đừng cho phép retry qua một endpoint không bảo vệ.
- Từ chối định dạng bất ngờ thay vì đoán HTML/form/XML/JSON theo nội dung body.

### 4.1. Parser differential là một boundary risk

Nếu Gateway giải mã đường dẫn hoặc body theo cách khác với downstream, attacker có thể làm **một request được hiểu khác nhau ở hai tầng**. Các tình huống cần review:

- Dấu phân tách và percent-encoding trong path.
- Duplicate JSON keys với parser nhận giá trị đầu hoặc cuối khác nhau.
- Số nguyên quá lớn vượt miền chính xác của một runtime hoặc bị chuyển thành float.
- Header trùng, cách ghép header và HTTP request framing không nhất quán giữa proxy.
- Unicode normalization khác nhau giữa authz key và database lookup.

Hướng an toàn là **một hợp đồng biểu diễn được xác định**, từ chối input mơ hồ, thống nhất cách parse giữa các tầng, sử dụng thư viện/proxy được duy trì và kiểm thử tích hợp gateway–service.

**Không tự viết parser HTTP hoặc tự sửa chuỗi raw request để “chuẩn hóa bảo mật”.** Lỗi differential thường xuất hiện chính vì nhiều tầng có nhận thức khác nhau về message boundary.

### 4.2. Trình tự kiểm tra hợp lý

```mermaid
flowchart TD
  A["Nhận HTTP request"] --> B{"Protocol/media type/body size hợp lệ?"}
  B -->|Không| DENY["Từ chối có kiểm soát"]
  B -->|Có| C{"Parse duy nhất, không mơ hồ?"}
  C -->|Không| DENY
  C -->|Có| D{"Schema + giới hạn input hợp lệ?"}
  D -->|Không| DENY
  D -->|Có| E{"Principal/context xác minh được?"}
  E -->|Không| DENY
  E -->|Có| F{"Resource-level authz hợp lệ?"}
  F -->|Không| DENY
  F -->|Có| G{"Business invariant + state hợp lệ?"}
  G -->|Không| DENY
  G -->|Có| H["Transaction/idempotent side effect"]
  H --> I["Audit + response trong đúng phạm vi"]
```

Sơ đồ trên trình bày logic. Trong triển khai thật, có thể xác thực token trước parse body để tránh xử lý tài nguyên tốn kém cho caller vô danh; nhưng **giới hạn kích thước và an toàn parser phải tồn tại ở nơi tương ứng**, không đợi authorization rồi mới thực thi.

## 5. Schema strict: allowlist thay vì “nhận mọi trường”

Một hợp đồng yêu cầu hoàn tiền có thể được mô tả bằng JSON Schema minh họa:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["amount_minor", "currency", "reason_code"],
  "properties": {
    "amount_minor": {
      "type": "integer",
      "minimum": 1,
      "maximum": 1000000000
    },
    "currency": {
      "type": "string",
      "enum": ["VND"]
    },
    "reason_code": {
      "type": "string",
      "enum": ["CUSTOMER_REQUEST", "DUPLICATE_CHARGE", "SERVICE_ISSUE"]
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  }
}
```

Đây chỉ là schema cho **ví dụ**; giới hạn amount, currency và note phải dựa trên nghiệp vụ thật. Schema còn chưa biết invoice có tồn tại, currency có khớp payment hay actor có quyền hoàn tiền không.

**`additionalProperties: false` giúp chặn trường tự phát** như `approved_by`, `refund_status` hoặc `tenant_id` tại endpoint này. Không phải API nào cũng bắt buộc từ chối unknown fields; nhưng với endpoint nhạy cảm, strict contract giảm mass assignment và khác biệt giữa client/server. Nếu buộc hỗ trợ khả năng mở rộng, phải **tách rõ extension data khỏi các trường điều khiển đặc quyền** và không bao giờ map trực tiếp chúng vào entity nhạy cảm.

### 5.1. Không âm thầm ép kiểu

Một số framework có chế độ ép kiểu `"100"` thành `100`, `"true"` thành boolean hoặc chấp nhận `null` thay cho field tùy chọn. Với thao tác tiền tệ/quyền, những chuyển đổi ngầm có thể tạo sai khác giữa validator và domain.

Nên:

- Yêu cầu JSON integer thật cho `amount_minor`, không nhận float, `NaN`, `Infinity` hay chuỗi.
- Từ chối số vượt giới hạn miền được hỗ trợ; nếu đi qua JavaScript, cần tránh mất chính xác integer lớn.
- Phân biệt **field không có**, `null` và giá trị rỗng theo hợp đồng; không gộp ba trạng thái thành “không kiểm tra”.
- Đặt giới hạn độ dài ở cả body, từng field và collection; lưu ý một số thư viện đếm độ dài theo ký tự Unicode, code point hoặc bytes khác nhau.
- Quy định chính xác hành vi với unknown enum: mặc định từ chối, không chuyển `UNKNOWN` thành `APPROVED` hoặc giá trị có đặc quyền.

### 5.2. Tránh mass assignment

Đoạn code sau minh họa **cách không nên làm**:

```python
# KHÔNG AN TOÀN: client có thể gửi các trường server-owned.
payload = parse_json(request.body)
refund = Refund(**payload)
database.save(refund)
```

Với DTO đầu vào riêng, server chỉ chọn những field hợp lệ:

```python
def to_refund_input(validated_body):
    return RefundInput(
        amount_minor=validated_body["amount_minor"],
        currency=validated_body["currency"],
        reason_code=validated_body["reason_code"],
        note=validated_body.get("note"),
    )

# refund_id, tenant_id, approved_by, status, recipient,
# provider_reference đều phải do server quyết định.
```

**Allowlist ở DTO không thay thế phân quyền:** cho phép gửi `amount_minor` không có nghĩa client được hoàn mọi giá trị.

## 6. Canonicalization, Unicode và định danh tài nguyên

**Canonicalization** là biến một biểu diễn về dạng chuẩn để so sánh hoặc xử lý nhất quán. Làm sai có thể tạo đường bypass: tầng kiểm tra quyền dùng chuỗi A, tầng truy vấn dùng chuỗi B nhưng hai chuỗi lại chỉ cùng một tài nguyên.

### 6.1. Một số tình huống phải quyết định rõ

| Dữ liệu | Mơ hồ tiềm ẩn | Chiến lược |
| --- | --- | --- |
| Path `/invoices/{id}` | Percent-encoding, dấu phân cách, path segment bất ngờ | Router chuẩn, giới hạn identifier, từ chối path không đúng contract |
| Email/tên tài khoản | Chữ hoa/thường, Unicode, khoảng trắng, normalization | Dùng quy tắc định danh đã định nghĩa; không tự lower-case tùy ý |
| ID tài nguyên | `00123` và `123` có thể bị coi giống nhau | Coi ID là opaque string theo format thống nhất |
| Số tiền | `1.0`, `1e0`, float, integer và giới hạn miền | Số nguyên đơn vị nhỏ nhất, type strict, bound |
| Header định danh | Case và duplicate header | Sử dụng framework parser, từ chối mơ hồ theo contract |
| URL đích | DNS có thể đổi, redirect sang mạng nội bộ | Không cho caller chỉ định URL tùy ý; egress policy và xác minh đích |
| Text tự do | Unicode, control characters, null byte, hiển thị HTML | Validation theo mục đích + output encoding đúng context |

**Không “sanitize mọi thứ” bằng một hàm chung**. SQL injection, XSS, command injection và path traversal có **điểm nhận (sink) khác nhau**. Ví dụ output encoding HTML cần được áp dụng khi render trong HTML, còn query database cần parameter binding; chỉ xóa dấu nháy trong input không phải biện pháp phòng SQL injection đáng tin.

### 6.2. Quy tắc đúng cho identifier

Nếu invoice ID là opaque ID do server sinh, API có thể chỉ chấp nhận những ký tự và độ dài hợp lệ với định dạng đã công bố, không cắt bớt, không đoán ID thay thế. **Authorization phải so tài nguyên được tra từ nguồn có thẩm quyền**, không cấp quyền dựa trên tiền tố `inv_` hay việc ID “trông hợp lệ”.

Nếu cần normalize một trường, hãy làm **một lần theo hợp đồng đã được kiểm chứng**, rồi dùng cùng canonical value ở cache key, policy decision, database lookup và audit. Đừng authorize trên raw path nhưng thực thi trên path đã qua một bước giải mã khác.

## 7. Authentication và kiểm chứng security context

Validation tại boundary không chỉ kiểm tra body. **Danh tính và ngữ cảnh quyền** cũng là dữ liệu đi qua ranh giới:

- Token do client gửi phải được xác minh theo cơ chế áp dụng: chữ ký/issuer/audience, thời hạn, thuật toán được phép, key selection, trạng thái thu hồi hoặc session contract.
- Service-to-service request phải có workload identity và scope phù hợp; cùng VPC không có nghĩa được tin toàn bộ.
- Header như `X-Tenant-ID`, `X-User-ID` hoặc `X-Role` do client tự đặt **không có thẩm quyền** để cấp quyền.
- Trường tenant trong request có thể dùng để kiểm tra **khớp** với ngữ cảnh đã xác minh, nhưng không dùng để **quyết định** tenant một cách độc lập.
- Correlation ID, trace ID và idempotency key là dữ liệu theo dõi/điều phối, **không phải credential**.

### 7.1. Không tạo confused deputy

Order Service có thể gọi Refund Service bằng service account đủ quyền xử lý nhiều tenant. Nếu Refund Service chỉ kiểm tra “caller là Order Service” rồi tin `invoice_id` và `tenant_id` từ body, user tenant A có thể lợi dụng quyền service để thao tác hóa đơn tenant B.

Điểm bảo vệ đúng là:

1. Xác minh **workload identity** được phép gọi API nội bộ.
2. Xác minh **business actor hoặc intent đã được cấp phép**, có scope/expiry.
3. Tra invoice từ nguồn có thẩm quyền và kiểm tra tenant/ownership.
4. Kiểm tra action `refund.request` và điều kiện phê duyệt.
5. Chỉ sau đó cho tác vụ đi đến phần tạo side effect.

**Defense in depth:** Gateway chặn client vô danh, domain service chặn vượt quyền theo tài nguyên, database/worker bảo vệ tiếp ở nơi có dữ liệu và tác dụng thật.

## 8. Authorization theo tài nguyên: schema đúng vẫn có thể sai quyền

Một ID có format hợp lệ không có nghĩa người dùng được sử dụng nó. Đây là lớp bảo vệ chống **Broken Object Level Authorization (BOLA/IDOR)**.

### 8.1. Ma trận quyền mẫu

| Actor | Invoice | Action | Kết quả đúng |
| --- | --- | --- | --- |
| Finance staff tenant A có grant | Invoice tenant A, hợp lệ | `refund.request` trong hạn mức | Allow có điều kiện |
| Viewer tenant A | Invoice tenant A | `refund.request` | Deny |
| Finance staff tenant A | Invoice tenant B | `refund.request` | Deny, không lộ metadata tenant B |
| Finance staff tenant A | Invoice đã hoàn hết | `refund.request` | Deny theo business state |
| Approver có grant hợp lệ | Refund chờ duyệt thuộc phạm vi | `refund.approve` | Allow có kiểm soát, audit |
| Payment worker | Intent được duyệt, đúng tenant | `refund.execute` | Allow với workload scope và trạng thái |
| Payment worker | Request mới tự tạo ngoài intent | `refund.execute` | Deny |

### 8.2. Tránh check ở Gateway rồi tin mãi

Authn tại Gateway có thể tạo `VerifiedPrincipal`, nhưng Refund Service cần xác minh **actor–action–resource–context**. Nếu request đi vòng qua Gateway bằng internal API, cron, webhook hoặc queue, **đường đó vẫn có enforcement point**.

Với một số API, phản hồi `404` thay vì `403` cho tài nguyên tenant khác có thể hạn chế enumeration. Tuy nhiên, việc lựa chọn status không thay thế kiểm tra quyền; mọi đường lỗi vẫn không được tiết lộ owner, tên hóa đơn hoặc số tiền.

### 8.3. Quyền field-level và operation-level

Quyền `invoice.read` không mặc nhiên bao gồm `invoice.export`, `invoice.refund` hay `invoice.approve`. Trong cùng một action, trường `note` có thể do user sửa, nhưng `approved_by` phải do workflow phê duyệt. Kiểm tra theo **action và field** giúp ngăn việc chỉ dựa trên quyền “update” quá rộng.

## 9. Semantic validation: ràng buộc amount, currency và trạng thái

Ngay cả sau khi authn/authz hợp lệ, thao tác còn phải thỏa các ràng buộc nghiệp vụ:

- Hóa đơn ở trạng thái đủ điều kiện hoàn tiền.
- Payment thực sự thuộc invoice và tenant đang xét.
- Số tiền đã thanh toán và đã hoàn được lấy từ ledger/server, không lấy từ body client.
- Amount là số dương, không vượt `paid_minor - refunded_minor - pending_refunds_minor` theo hợp đồng đã chọn.
- Currency phải khớp payment gốc; việc đổi tiền phải theo một quy trình riêng được phê duyệt, không tự quy đổi từ `currency` client.
- Trạng thái như `REFUNDED`, `CANCELLED`, `DISPUTED` có quy tắc cụ thể; unknown state phải được xử lý an toàn.
- Nếu yêu cầu vượt ngưỡng, cần approval workflow, không để client tự thêm `approved=true`.
- Recipient/refund destination phải phù hợp phương thức thanh toán gốc và quy trình chống gian lận; không tự lấy bank account từ note.

### 9.1. Bất biến cần kiểm tra tại nơi có trạng thái

Với một khoản thanh toán:

\[
0 \le \mathrm{refunded} + \mathrm{reserved\_refund} \le \mathrm{paid}
\]

Đây là bất biến **minh họa** ở cùng đơn vị tiền tệ, với giả định amount đã xác thực và không có trường hợp chargeback/adjustment đặc thù. Nếu hai request cùng hoàn `100000` khi còn `150000`, cả hai có thể đọc “đủ số dư” nếu kiểm tra ngoài transaction. Do đó business validation cần gắn với **concurrency control** ở database hoặc hệ thống nắm nguồn sự thật.

### 9.2. Kiểm tra trạng thái không chỉ ở thời điểm đọc

Ví dụ TOCTOU:

```text
T1: Request A đọc remaining_refundable = 150000.
T2: Request B cũng đọc remaining_refundable = 150000.
T3: A xin hoàn 100000 và ghi thành công.
T4: B xin hoàn 100000 dựa trên giá trị cũ.
Kết quả không mong muốn: tổng số hoàn vượt 150000.
```

Giải pháp là bảo vệ kiểm tra và cập nhật bằng transaction/locking/conditional update, tùy database và mô hình ledger. Một câu lệnh `if amount <= remaining` ở controller **không đủ** để chứng minh invariant khi có hai request đồng thời.

## 10. Database boundary: parameter binding, tenant scope và transaction

### 10.1. Injection là vấn đề của sink

Không nối chuỗi dữ liệu client vào SQL, shell command, template hoặc expression evaluator. Với SQL, dùng **prepared statement/parameter binding**; tên bảng hoặc cột động cần allowlist do server quyết định, vì chúng thường không thể được bind như giá trị.

Ví dụ:

```python
# KHÔNG AN TOÀN: ghép định danh không tin cậy vào câu truy vấn.
query = "SELECT * FROM invoices WHERE id = '" + invoice_id + "'"

# Ý tưởng an toàn: tham số hóa + giới hạn tenant đã xác thực.
row = db.query_one(
    "SELECT id, tenant_id, paid_minor, refunded_minor, status "
    "FROM invoices WHERE id = :invoice_id AND tenant_id = :tenant_id",
    {"invoice_id": invoice_id, "tenant_id": verified_principal.tenant_id},
)
```

Đối với hệ thống đa tenant, **query có tenant scope** giúp giảm lỗi truy cập nhầm, nhưng không thay thế đầy đủ kiểm tra role/ownership trong domain. Row-level security, database permissions, view hẹp và account tách biệt là những lớp bổ sung có thể kiểm chứng.

### 10.2. Atomic reservation cho refund

Một phương án là giữ khoản tiền hoàn đang chờ trong transaction, dùng ràng buộc và trạng thái do database bảo vệ. Đoạn pseudo-SQL chỉ minh họa ý tưởng; schema và transaction thật cần thiết kế theo database cụ thể:

```sql
BEGIN;

-- Khóa hoặc đồng bộ theo payment để tránh hai tác vụ cùng vượt hạn mức.
SELECT paid_minor, refunded_minor, reserved_refund_minor, version
FROM payments
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Trong transaction, kiểm tra:
-- amount_minor > 0
-- refunded_minor + reserved_refund_minor + amount_minor <= paid_minor
-- invoice/payment vẫn ở trạng thái có thể hoàn.

UPDATE payments
SET reserved_refund_minor = reserved_refund_minor + :amount_minor,
    version = version + 1
WHERE id = :payment_id
  AND tenant_id = :verified_tenant_id;

-- INSERT refund_intents với unique scoped idempotency key.
-- INSERT outbox event trong cùng transaction.
COMMIT;
```

Phải thực thi các bước kiểm tra dưới cùng giao dịch với cập nhật, xử lý khi không tìm thấy row, deadlock/serialization conflict và các ràng buộc unique. Phần comment không phải logic có thể deploy. Không gọi provider **trong một transaction database mở dài hạn** nếu có thể tránh; dùng ý định bền vững/outbox và xử lý bất đồng bộ với idempotency.

### 10.3. Ranh giới quyền dữ liệu

Credential của Refund Service không nên có quyền quản trị database, đọc backup, sửa policy hoặc truy vấn bảng nhân sự. Nếu service bị khai thác, **least privilege ở database** giới hạn blast radius. Thử thực tế rằng account runtime không thể thao tác ngoài scope, không chỉ xem cấu hình role theo tên.

## 11. Idempotency: validation của “cùng một ý định”

Lời gọi qua mạng có thể timeout **sau khi phía provider đã thực hiện refund**. Client retry nếu tạo key mới mỗi lần có thể làm hoàn trùng.

Một cơ chế idempotency phù hợp cần:

1. Xác minh format/giới hạn của `Idempotency-Key`; coi nó như opaque input, không phải quyền truy cập.
2. Ràng buộc key với tenant/principal hoặc một scope được thiết kế, action và **payload/intent chuẩn**.
3. Đảm bảo cạnh tranh đồng thời bằng unique constraint/transaction.
4. Với cùng key và cùng intent, trả trạng thái/kết quả đã có mà không tạo side effect mới.
5. Với cùng key nhưng payload khác, trả conflict theo API contract.
6. Với lệnh đã gửi provider mà chưa rõ kết quả, giữ `UNKNOWN`/`PENDING_RECONCILIATION`; không tự coi là thất bại.
7. Có TTL/retention phù hợp với retry window và trạng thái còn tồn tại; không tái sử dụng key quá sớm cho giao dịch đang treo.

| Trường hợp | Hành vi đúng |
| --- | --- |
| Key mới, intent hợp lệ | Tạo một refund intent có owner/tenant/amount rõ |
| Key đã có, cùng payload | Trả existing operation/status, không tạo refund thứ hai |
| Key đã có, khác amount/currency | Từ chối xung đột, không thay request cũ |
| Key giống nhưng tenant khác | Không truy xuất hoặc lộ dữ liệu cross-tenant; scope nhất quán |
| Provider đã xử lý nhưng response mất | Đối soát theo key/reference ổn định, không phát intent mới |
| Message được redeliver | Worker dedup/conditional transition tại side effect |

**Validation không kết thúc sau việc kiểm tra JSON:** tính nhất quán giữa các lần gọi cũng là một loại **ngữ nghĩa đầu vào theo thời gian**.

## 12. Outbound boundary: URL, SSRF và gọi đối tác

Ranh giới không chỉ tồn tại ở dữ liệu **đi vào**. Khi server tạo request đi ra, nó có thể bị biến thành proxy có đặc quyền nếu attacker điều khiển URL đích, host, header hoặc credential.

Ví dụ, nếu API nhận `callback_url` để gửi trạng thái refund, một URL đúng cú pháp HTTPS vẫn chưa chắc là đích được phép. Nó có thể dẫn tới mạng riêng, metadata service, địa chỉ loopback hoặc một host có hành vi redirect bất ngờ.

### 12.1. Chính sách an toàn cho destination

- **Ưu tiên không cho client tự chọn URL** trong nghiệp vụ vốn chỉ cần callback tới endpoint đã đăng ký trước và xác minh của đối tác.
- Nếu phải chấp nhận URL, dùng parser URL chuẩn, allowlist scheme/host/port theo chính sách, tắt credential trong URL và giới hạn redirect.
- Xác minh địa chỉ được kết nối thực tế theo egress/network policy, không chỉ kiểm tra chuỗi hostname; cân nhắc DNS re-resolution, proxy và redirect.
- Không gửi token service hoặc dữ liệu nhạy cảm tới bất kỳ endpoint nào chỉ vì URL có vẻ hợp lệ.
- Giới hạn timeout, kích thước response và số redirect; phản hồi từ provider phải được parse và validate như dữ liệu ít tin cậy.
- Cố định provider endpoint và credential theo environment/tenant đã phê duyệt, không cho request body thay tùy ý.

**Regex kiểm tra `^https://` không phải biện pháp chống SSRF đầy đủ.** Cần chính sách đích và thực thi ở network boundary.

### 12.2. Không tin response từ provider chỉ vì TLS thành công

TLS có thể xác minh đường kết nối đến provider, nhưng phản hồi vẫn cần kiểm tra schema, trạng thái, currency/amount, reference, tính phù hợp với refund intent, khả năng nhận response trễ hoặc lặp. Một response `success=true` không được tự động cập nhật một intent thuộc tenant khác hoặc amount khác.

## 13. Async boundary: từ request sang queue và worker

Khi Refund API ghi event để worker xử lý, một **trust boundary mới** xuất hiện. Queue message có thể bị redeliver, gửi sai thứ tự, phát từ producer chưa được phép hoặc chứa payload cũ sau khi quyền người dùng thay đổi.

Một message phù hợp có thể chỉ mang **reference** tới business intent đã được lưu có kiểm soát:

```json
{
  "event_type": "RefundRequested",
  "event_version": 1,
  "event_id": "evt_987",
  "refund_intent_id": "rfi_456",
  "created_at": "2026-12-03T08:00:00Z"
}
```

Các giá trị chỉ minh họa; **message không tự là chứng cứ cho phép hoàn tiền**. Worker phải:

1. Xác thực workload/producer ACL hoặc bằng chứng nguồn phù hợp.
2. Parse schema/version và kiểm tra message ID, giới hạn kích thước, expiry nếu có.
3. Tải refund intent từ nguồn có thẩm quyền, xác minh trạng thái, tenant, amount và quyền xử lý của workload.
4. Kiểm tra điều kiện ủy quyền đã phê duyệt cho công việc nền; không tin trường `actor_role` tự khai trong message.
5. Claim tác vụ một cách idempotent và chỉ thực hiện transition hợp lệ.
6. Gọi provider bằng downstream key ổn định; xử lý timeout như trạng thái chưa biết.
7. Chỉ ack sau khi kết quả xử lý đã được lưu bền vững theo contract; có DLQ và reconciliation.

### 13.1. Quyền ở thời điểm thực thi

Khi user bị thu hồi quyền sau khi tạo request nhưng trước khi worker chạy, hành vi phải được **định nghĩa trong mô hình ủy quyền**: có nghiệp vụ đã được phê duyệt có thể tiếp tục trong scope/hạn nhất định, có nghiệp vụ phải kiểm tra quyền hiện tại trước side effect. Không dùng access token của người dùng giữ vô hạn trong queue và không coi event cũ là giấy phép vĩnh viễn.

## 14. Webhook boundary: xác minh nguồn, replay và nội dung

Một callback `POST /webhooks/payment` là **điểm vào công khai khác**, không thể được tin chỉ vì payload có `"status": "SUCCEEDED"`.

Các bước tối thiểu:

1. Nhận body theo đúng giới hạn kích thước và media type.
2. **Xác thực nguồn webhook** theo tài liệu và cơ chế bảo mật của provider: chữ ký trên raw bytes hoặc canonical representation **đúng như hợp đồng**, key/identity đúng môi trường, thời hạn/timestamp khi áp dụng.
3. Xác định event ID và chống replay bằng dedup; không tin timestamp từ nguồn không xác thực.
4. Parse và validate schema, event type, required fields và giới hạn dữ liệu.
5. Liên kết provider reference với **refund intent hiện có** trên server; so sánh tenant/amount/currency/trạng thái theo nguồn có thẩm quyền.
6. Chỉ áp dụng state transition hợp lệ, có transaction/conditional update; không chuyển sang `SUCCEEDED` cho intent không khớp.
7. Ghi audit tối thiểu, không log signature key, full token hoặc dữ liệu thanh toán nhạy cảm.

**Chú ý về chữ ký:** nếu provider ký raw body, việc parse rồi serialize trước khi verify có thể làm thay đổi bytes và phá kiểm tra. Phải theo đúng contract của provider; không tự phát minh quy tắc canonicalization và không áp dụng một kiểu cho mọi provider.

### 14.1. Khi callback đến trước HTTP response

Distributed call có thể xảy ra theo thứ tự:

```text
T1 Worker gọi provider tạo refund.
T2 Provider commit refund.
T3 Provider gửi webhook SUCCEEDED.
T4 Worker nhận HTTP timeout từ lượt gọi ban đầu.
T5 Worker đọc trạng thái của intent.
```

Nếu worker xử lý timeout bằng cách ghi đè `SUCCEEDED → FAILED` thì hệ thống sai. State machine phải kiểm tra **trạng thái hiện tại và nguồn bằng chứng**, không gán kết quả cuối theo thứ tự thông báo đến.

```mermaid
stateDiagram-v2
  [*] --> PENDING: Intent được phê duyệt
  PENDING --> PROCESSING: Worker claim
  PROCESSING --> SUCCEEDED: Bằng chứng provider hợp lệ
  PROCESSING --> FAILED: Bằng chứng thất bại cuối hợp lệ
  PROCESSING --> UNKNOWN: Timeout / không chắc
  UNKNOWN --> SUCCEEDED: Webhook hoặc reconciliation xác nhận
  UNKNOWN --> FAILED: Reconciliation xác nhận thất bại cuối
  UNKNOWN --> PROCESSING: Retry được phép, cùng key
  SUCCEEDED --> [*]
  FAILED --> [*]
```

Đây là mô hình minh họa, không đầy đủ cho mọi provider. Với refund yêu cầu phê duyệt riêng, có thể thêm `AWAITING_APPROVAL` và các transition khác; nguyên tắc là **không dùng timeout để suy ra đã thất bại**.

## 15. Thiết kế endpoint: kiểm chứng theo từng boundary

Pseudocode sau mô tả **ý tưởng kiến trúc**, không phải code copy-paste để chạy production:

```python
def create_refund(request):
    # A. Protocol limits đã được gateway/server áp dụng trước khi đọc body.
    principal = verified_auth_context(request)
    if principal is None:
        return error(401, "unauthenticated")

    # B. Parse strict và schema validation, không cho extra/server-owned fields.
    invoice_id = parse_invoice_id(request.path.invoice_id)
    body = parse_json_strict(
        request.body,
        reject_duplicate_keys=True,
        reject_ambiguous_numbers=True,
    )
    inp = validate_refund_schema(body)
    key = validate_idempotency_key(request.headers["Idempotency-Key"])

    # C. Tra resource đúng tenant và kiểm tra action cụ thể.
    # Không tin tenant/role do client gửi.
    invoice = load_invoice_for_authorization(invoice_id)
    if invoice is None:
        return safe_not_found()

    decision = authorize(
        principal=principal,
        action="refund.request",
        resource=invoice,
        context=trusted_request_context(request),
    )
    if not decision.valid_allow:
        return safe_denial()

    # D. Trong transaction, đọc trạng thái có thẩm quyền và ràng buộc quyền.
    with database.transaction() as tx:
        current = tx.lock_payment(invoice.payment_id, invoice.tenant_id)
        if current is None or not same_authorized_resource(current, invoice):
            return safe_conflict()

        # Đọc intent cũ TRƯỚC khi kiểm tra remaining balance: request
        # lặp không bị từ chối chỉ vì khoản tiền đã được reserve lần đầu.
        payload_hash = canonical_intent_hash(inp, invoice.id)
        existing = tx.find_refund_intent_by_key(
            tenant_id=invoice.tenant_id,
            invoice_id=invoice.id,
            idempotency_key=key,
        )
        if existing is not None:
            if existing.payload_hash != payload_hash:
                return error(409, "idempotency_conflict")
            return accepted(existing.public_reference, existing.status)

        enforce_refund_state_and_amount(
            payment=current,
            amount_minor=inp.amount_minor,
            currency=inp.currency,
            reason_code=inp.reason_code,
            decision=decision,
        )

        # Unique key ở DB chống hai request đồng thời cùng tạo intent.
        # Khi unique conflict, đọc lại intent và so payload_hash.
        intent = tx.create_refund_intent_uniquely(
            tenant_id=invoice.tenant_id,
            invoice_id=invoice.id,
            actor_id=principal.id,
            idempotency_key=key,
            payload_hash=payload_hash,
            amount_minor=inp.amount_minor,
            currency=inp.currency,
        )
        tx.reserve_refundable_amount(current, intent)
        tx.insert_outbox_once(intent.id, "RefundRequested")

    # E. Không gọi provider trước khi transaction + authorization hoàn tất.
    return accepted(
        operation_id=intent.public_reference,
        status=intent.status,
    )
```

### 15.1. Những phần phải được làm rõ khi triển khai thật

- `verified_auth_context` phải có nguồn và kiểm chứng cụ thể; không biến header client thành `principal`.
- `parse_json_strict` phải dùng parser với semantics đã kiểm thử; không phải mọi thư viện đều hỗ trợ các tham số minh họa.
- `authorize` phải ràng buộc tenant, owner, action, resource và tính hiện hành của thuộc tính quan trọng.
- `load_invoice_for_authorization` không được làm lộ metadata nếu principal không có quyền.
- **Idempotency scope và thứ tự xử lý** phải bảo đảm request lặp không bị validate sai vì số tiền đã được giữ trước đó; ví dụ tra intent trong transaction trước khi kiểm tra remaining amount cho **request mới**, nhưng vẫn phải kiểm tra người gọi có quyền xem/tiếp tục intent tương ứng.
- `create_refund_intent_uniquely` phải có unique constraint chịu được request đồng thời; khi đụng unique key, rollback hoặc retry transaction đúng cách, đọc lại intent để so payload hash và trả trạng thái phù hợp. Không bỏ qua lỗi transaction hay giả định việc kiểm tra tồn tại trước đó đã loại bỏ race.
- Khi gặp exception, transaction phải rollback theo khả năng DB; không commit một nửa intent mà không có outbox.
- Consumer ở boundary B6 cần idempotency, ký/xác minh và reconciliation riêng; endpoint không tự đảm bảo provider chỉ thực hiện một lần.
- `accepted`/`operation_id` không phải giấy phép đọc status cho mọi người; status endpoint vẫn phải phân quyền theo tenant.

### 15.2. Tránh nhầm giữa validation và escaping

`note` là dữ liệu văn bản tự do. Có thể cần validate độ dài và ký tự điều khiển, nhưng khi hiển thị trong HTML thì phải **encode theo HTML output context**; khi lưu vào SQL phải parameterize; khi xuất CSV cần biện pháp chống spreadsheet formula injection phù hợp; khi đưa vào log phải giảm dữ liệu. Không có một hàm `sanitize(note)` chung vừa giải quyết tất cả sink vừa không phá nội dung hợp lệ.

## 16. API contract và mã lỗi an toàn

Phản hồi phải giúp client hành động đúng nhưng không tiết lộ trạng thái/metadata nhạy cảm.

| Trường hợp | HTTP status minh họa | Nội dung nên thể hiện |
| --- | --- | --- |
| JSON malformed, extra field, wrong type | `400` hoặc `422` tùy contract | Mã lỗi ổn định, field có vấn đề nhưng không lộ nội bộ |
| Chưa xác thực | `401` | Yêu cầu luồng auth hợp lệ |
| Không đủ quyền | `403` hoặc `404` theo chính sách | Không lộ sự tồn tại/tên/tenant tài nguyên |
| Invoice đúng quyền nhưng trạng thái không thể refund | `409` hoặc `422` | Business conflict không chứa thông tin riêng ngoài phạm vi |
| Idempotency key đã dùng với payload khác | `409` | Không tạo intent thứ hai |
| Rate limit | `429` | Retry/limit trong phạm vi cho phép |
| Dependency/policy không sẵn sàng | `503` nếu phù hợp | Không coi như allow; giữ trạng thái an toàn |
| Đã tiếp nhận ý định, đang xử lý | `202` | Operation ID opaque và status endpoint có authz |

**Response error nên có mã ổn định và correlation ID**, nhưng không trả stack trace, SQL, credential, nội dung token hay metadata tenant không được phép. `operation_id` cũng phải opaque/khó dự đoán hoặc được bảo vệ bằng kiểm tra quyền; không dùng ID như bearer token.

### 16.1. Fail securely khác với trả lỗi chung cho mọi tình huống

Khi PDP hoặc tenant metadata service timeout, thao tác hoàn tiền nhạy cảm không được thực hiện ngoài kiểm soát. Nhưng endpoint public khác có thể tiếp tục phục vụ dữ liệu cache công khai theo chính sách. **Fail securely nghĩa là giữ invariant**, không phải mặc định toàn bộ ứng dụng dừng bất kể tính chất tác vụ.

## 17. Ma trận kiểm thử validation tại boundary

Các test cần đi qua **đường xử lý thật**: Gateway → API → database/outbox → worker/webhook, trong môi trường sandbox có dữ liệu và provider giả. Đối chiếu không chỉ HTTP status mà cả **database, event, provider call, audit và object được tạo**.

### 17.1. Structural và protocol tests

| Input thử nghiệm | Kỳ vọng |
| --- | --- |
| Body trống khi schema yêu cầu JSON | Từ chối; không tạo refund |
| JSON malformed, duplicate key trong môi trường parser hỗ trợ phát hiện | Từ chối input mơ hồ |
| `amount_minor` là chuỗi, float, boolean, `null` hoặc số vượt miền | Từ chối kiểu/giới hạn sai, không ép kiểu ngầm |
| Extra `approved_by`, `status`, `tenant_id` | Từ chối theo strict schema; không mass assign |
| `currency` không thuộc allowlist | Từ chối, không quy đổi ngầm |
| `note` quá dài hoặc body quá lớn | Chặn trước side effect; không cạn tài nguyên |
| `Content-Type` không phải loại được phép | Từ chối theo hợp đồng |
| Path có encoding hoặc định dạng ID bất thường | Chỉ parse một cách nhất quán hoặc từ chối |
| Many nested arrays/objects gây độ sâu bất thường | Giới hạn parser và tài nguyên hoạt động |

### 17.2. Authorization và business tests

| Tình huống | Kỳ vọng |
| --- | --- |
| Finance tenant A hoàn tiền invoice A hợp lệ | Allow trong đúng amount/scope |
| Finance tenant A gửi invoice B của tenant B | Deny; không gọi provider và không lộ invoice B |
| Viewer tenant A gọi refund | Deny, không tạo outbox |
| Client tự gửi `X-Role=admin` | Không thay kết quả authz |
| Client gửi field `approved=true` | Không tự cấp quyền phê duyệt |
| Amount vượt remaining refundable | Từ chối hoặc đi qua workflow riêng nếu policy yêu cầu |
| Currency không khớp payment gốc | Từ chối, không tự chuyển đổi |
| Invoice đã hoàn hết hoặc bị khóa | Không tạo tác dụng trái trạng thái |
| Hai yêu cầu đồng thời cùng chi tiêu phần remaining | Tổng reserved/refunded không vượt paid |
| Resource đổi tenant/status giữa check và commit | Transaction chặn/retry có kiểm soát, không ghi ngoài scope |

### 17.3. Distributed và fault-injection tests

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng idempotency key, payload như nhau | Một refund intent, không tạo side effect lần hai |
| Cùng key, amount khác | Conflict, intent cũ nguyên vẹn |
| Provider commit rồi mất response | `UNKNOWN`/reconciliation; không hoàn trùng |
| Queue redelivery sau worker commit | Dedup/conditional transition; một tác dụng |
| Webhook giả mạo hoặc sai chữ ký | Từ chối, không đổi trạng thái |
| Webhook hợp lệ nhưng sai amount/reference | Không áp vào intent khác |
| Webhook `SUCCEEDED` đến trước response timeout | Không ghi đè trạng thái cuối hợp lệ thành thất bại |
| Token hết hạn/thu hồi | Đúng chính sách auth; không fallback tăng quyền |
| PDP/tenant metadata timeout | Không thực hiện refund trái phép |
| Audit bắt buộc hoặc outbox lỗi | Hành vi đúng theo transaction/audit policy, không báo thành công giả |
| Gateway và service parse path/JSON khác nhau | Contract test phát hiện; không có bypass |
| SSRF URL hoặc provider endpoint lạ | Egress/allowlist từ chối; không gửi credential |

### 17.4. Property-based tests

Một property quan trọng:

```text
For all principals p, invoices i, requests r and entrypoints e:
  if p is not authorized to perform refund.request on i,
     no refund intent may be approved or executed for (p, i),
     regardless of fields, headers, retry count, queue path or API version.

For all payment intents x:
  sum(final_refunds(x)) + sum(valid_reservations(x))
    must not exceed confirmed_paid_amount(x)
    under the accounting rules of the domain.
```

Property phải được điều chỉnh cho refund pending/chargeback, tiền tệ, tenant, ngưỡng và trạng thái thực của domain. Dùng dữ liệu **giả** và provider sandbox; không gây hoàn tiền thật trong kiểm thử.

## 18. Observability và audit: phát hiện bypass mà không rò dữ liệu

Mỗi boundary cần có tín hiệu giúp xác định validation lỗi ở đâu:

| Tín hiệu | Ý nghĩa | Kiểm soát dữ liệu |
| --- | --- | --- |
| `request_validation_failed_total` | Schema/type/size bị từ chối | Label hữu hạn theo loại lỗi, không gắn raw body |
| `authorization_denied_total` | Quyền bị từ chối theo action | Không log token, PII hoặc resource metadata nhạy cảm |
| `idempotency_conflict_total` | Client dùng key với intent khác | Không log raw key nếu không cần |
| `refund_invariant_violation_total` | Amount/state không đạt | Không expose dữ liệu payment ngoài quyền |
| `pdp_unavailable_total` | Policy dependency lỗi | Cảnh báo fail-secure mode, không mặc định allow |
| `webhook_invalid_signature_total` | Callback không xác thực | Log mã lỗi, không log secret/header nhạy cảm |
| `refund_unknown_age_seconds` | Operation chưa có trạng thái cuối | Theo dõi reconciliation và SLA |
| `provider_retry_attempts` | Phát hiện retry storm | Phân biệt by operation category, giới hạn cardinality |
| `cross_tenant_denial_tests` | Theo dõi negative tests | Chạy với dữ liệu giả, không ghi ID nhạy cảm |

**Audit** cần ghi được quyết định có thẩm quyền và trạng thái nghiệp vụ: actor/workload, action, resource reference phù hợp, policy version, event/result, thời điểm và correlation ID. **Trace** giúp phân tích latency/flow và có thể bị sampling; không tự thay thế audit bắt buộc. Giữ audit trong hệ thống có ACL, integrity, retention và quyền truy cập theo nhu cầu.

### 18.1. Dấu hiệu bất thường cần xem xét

- Tỷ lệ `400/422` tăng mạnh sau release: có thể là client drift hoặc schema quá chặt, nhưng không nên vội bỏ validation.
- `403` giảm đột ngột trong khi traffic tương tự: có thể do bypass hoặc policy nới rộng.
- Refund `UNKNOWN` tồn đọng: cần reconciliation, không chỉ tăng retry.
- Cùng một client tạo nhiều intent gần giống nhau: có thể thiếu idempotency hoặc client SDK tạo key sai.
- Nhiều request từ một tenant thử ID của tenant khác: dấu hiệu enumeration; vẫn bảo vệ privacy trong log/response.
- Validator và domain không thống nhất về enum/currency/ID: rủi ro parser differential hoặc contract migration.

## 19. Rollout, versioning và backward compatibility

Đưa validation chặt hơn vào một API đang có client cũ cần lộ trình, nhưng không được giữ đường bypass vô thời hạn.

### 19.1. Lộ trình triển khai an toàn

1. **Khảo sát contract thực tế** bằng log đã giảm nhạy cảm, inventory client/SDK và bộ test hiện trạng.
2. **Phân loại thay đổi:** sửa lỗ hổng authorization là bắt buộc; giới hạn string/enum hoặc thêm required field có thể cần version/transition.
3. **Định nghĩa invariant chung** cho mọi API version: tenant isolation, không mass assign, chống trùng, không fail-open.
4. **Tạo DTO/schema version riêng** nhưng dùng cùng domain authorization và state machine; không sao chép logic security dễ drift.
5. **Triển khai canary** theo tenant/cohort, theo dõi rejection và false positive; không bật relaxed validation cho tenant bất kỳ như một cờ vĩnh viễn.
6. **Cập nhật SDK/documentation** kèm mã lỗi ổn định và hành vi retry; thông báo giới hạn mới rõ.
7. **Kiểm thử mixed-version và rollback** để bản cũ không cho qua một field/status mà bản mới coi là không an toàn.
8. **Gỡ đường cũ** sau thời hạn hỗ trợ và bằng chứng không còn caller; thu hồi quyền/API key/feature flag dư.

### 19.2. Không đổi bảo mật để giữ tương thích

| Hành vi cũ | Thay đổi hợp lý | Hành vi phải tránh |
| --- | --- | --- |
| Client gửi `tenant_id` | Cho gửi nếu cần, nhưng chỉ đối chiếu với tenant server đã xác thực | Tin `tenant_id` client để cấp quyền |
| Client gửi `amount` dạng float | Chuyển sang minor-unit integer với migration rõ ràng | Âm thầm round/ép kiểu mất tiền |
| API v1 cho extra fields | Version DTO và chặn server-owned fields; lộ trình sunset | Map extra fields vào refund entity |
| Token cũ không đúng audience | Yêu cầu refresh/upgrade qua luồng hợp lệ | Bỏ kiểm tra audience để không làm lỗi client |
| Provider timeout | Trả operation ID và đối soát | Retry với key mới cho cùng intent |
| Enum mới không được client cũ hiểu | Contract version và xử lý unknown hạn chế | Map unknown sang `APPROVED` hoặc `SUCCEEDED` |

## 20. Bài thực hành tổng hợp: sửa một API hoàn tiền không an toàn

**Đề bài:** Hệ thống legacy có endpoint:

```python
# MINH HỌA LỖI — KHÔNG ĐƯỢC DÙNG TRONG PRODUCTION
def refund_bad(request):
    if not verify_token(request.authorization):
        return unauthorized()
    body = parse_json(request.body)
    invoice = db.get_invoice(request.path.invoice_id)
    refund = Refund(**body)
    refund.invoice_id = invoice.id
    refund.status = "APPROVED" if body.get("approved") else "PENDING"
    provider.refund(
        amount=body["amount"],
        account=body["refund_account"],
    )
    db.save(refund)
    return {"status": "SUCCESS"}
```

Endpoint này có thể sử dụng account database quyền rộng, không giới hạn body, không kiểm tra resource-level authorization, cho client chọn tài khoản nhận tiền, không có idempotency và ghi database sau khi gọi provider.

### 20.1. Câu hỏi cần trả lời

1. Nêu ít nhất **tám lỗi hoặc giả định tin cậy** không an toàn trong endpoint trên.
2. Vẽ trust boundary từ client tới provider và database; chỉ ra PEP/validation cần đặt ở đâu.
3. Đề xuất request schema strict và danh sách field **server-owned**.
4. Thiết kế kiểm tra tenant/ownership, amount/currency/recipient và approval workflow.
5. Nếu provider đã hoàn tiền nhưng phản hồi mất, API cần trả trạng thái gì và tránh trùng thế nào?
6. Viết tối thiểu năm negative tests và ba fault-injection tests.
7. Nếu client cũ phụ thuộc field `approved`, làm thế nào chuyển đổi mà không tiếp tục cho client tự phê duyệt?

### 20.2. Phân tích tham khảo

**Những điểm yếu:** token hợp lệ nhưng không có `refund.request` trên invoice; bỏ tenant/owner; deserialization mass assignment; client tự đặt approved; client tự chọn tài khoản đích; không kiểm tra amount/currency/remaining; không idempotency; provider call trước ghi ý định bền vững; timeout bị hiểu sai; thiếu giới hạn size/type/enum; database account có thể quá rộng; không có audit/anti-replay.

**Kiến trúc sửa:** Gateway kiểm tra HTTP limit và authn. Domain API dùng strict DTO, xác định principal/tenant server-side, tra invoice có thẩm quyền và authorize theo actor–action–resource. Trong transaction, kiểm tra trạng thái và amount, tạo refund intent với scoped idempotency key, reserve balance và ghi outbox. Worker xác minh business intent rồi gọi **provider endpoint được cấu hình**, dùng downstream idempotency key ổn định; webhook xác minh chữ ký và áp dụng state transition có điều kiện. Trả `202` cho intent chưa kết thúc; status API kiểm tra quyền riêng.

**Negative tests tối thiểu:**

| Input/tình huống | Kết quả an toàn |
| --- | --- |
| Token tenant A + invoice tenant B | Deny; provider không được gọi |
| `approved=true` hoặc `refund_account` do client gửi | Strict schema từ chối, không cấp quyền/đổi đích |
| Amount âm, float, quá remaining | Từ chối, không reserve tiền |
| Token thiếu scope/role phù hợp | Deny; không tạo outbox |
| JSON chứa duplicate keys hoặc extra fields | Từ chối input mơ hồ/không đúng schema |
| Cùng key, khác amount | Conflict; trạng thái ban đầu không đổi |

**Fault-injection tests:** (i) provider commit nhưng response timeout, (ii) queue redelivery sau commit, (iii) PDP/tenant metadata timeout. PASS khi không hoàn trùng, không vượt quyền và trạng thái chưa biết được đối soát. Có thể bổ sung webhook giả chữ ký, callback sai amount và hai request cùng lúc khi balance gần hết.

**Tương thích:** Không chấp nhận field `approved` như một mệnh lệnh cấp quyền dù client cũ gửi. Có thể hỗ trợ schema cũ bằng adapter **bỏ qua hoặc từ chối có thông báo** trường cấm theo lộ trình; việc phê duyệt chỉ đến từ server-side approval workflow. Quyết định giữ/từ chối field phải tính đến khả năng client tưởng yêu cầu đã được duyệt, nên hợp đồng response cần minh bạch.

## 21. Checklist security design review cho API boundary

Trước khi đưa một endpoint nhạy cảm lên production, reviewer nên yêu cầu:

1. **Boundary map:** Có sơ đồ client → gateway → service → DB/queue/provider/webhook, kèm actor và dữ liệu đi qua?
2. **Input provenance:** Trường nào client điều khiển, trường nào lấy từ identity/DB/provider, trường nào server-owned?
3. **HTTP limits:** Method/media type, body/header size, parse depth, timeout và rate limit được cấu hình ở nơi xử lý thật?
4. **Parsing consistency:** Gateway/service có thống nhất path decoding, JSON duplicate keys, số lớn, encoding và Unicode?
5. **Schema contract:** Chỉ chấp nhận field/kiểu/enum/độ dài cần thiết, không mass assign hoặc âm thầm coercion?
6. **Authentication:** Token/session/workload identity được xác minh issuer, audience, expiry và scope theo cơ chế phù hợp?
7. **Authorization:** Mọi đường vào, kể cả admin/v1/worker/webhook, có kiểm tra actor–action–resource–tenant trước side effect?
8. **Business constraints:** Amount, currency, recipient, state, approval và remaining được ràng buộc với dữ liệu có thẩm quyền?
9. **Concurrency:** Có transaction/unique constraint/conditional update bảo vệ invariant khi hai request chạy đồng thời?
10. **Idempotency:** Key scope/payload binding, retry window, trạng thái UNKNOWN và reconciliation đã được định nghĩa?
11. **Sink controls:** Query parameterization, output encoding theo context, network egress, storage ACL và secrets scope được bảo vệ?
12. **Async validation:** Queue producer/consumer, event schema, replay, DLQ, quyền intent và callback signature được kiểm tra?
13. **Fail securely:** Khi PDP, DB, queue, provider, audit hoặc validator lỗi, có từ chối hoặc giữ trạng thái an toàn?
14. **Error privacy:** Không rò dữ liệu tenant khác, token, SQL, stack trace hoặc internal network trong response/log?
15. **Negative tests:** Có test cross-tenant, mass assignment, unknown state, bad type, parser differential, replay và webhook giả?
16. **Side-effect evidence:** Test xác nhận DB, provider, event, object storage và audit không có hành động trái phép?
17. **Versioning:** API cũ và mới cùng invariant, rollback không mở lại đường bypass, SDK/client có lộ trình chuyển?
18. **Ownership:** Có owner cho contract/policy, incident response, reconciliation, test coverage và các ngoại lệ chưa đóng?

**Đầu ra bàn giao** có thể gồm: contract schema, trust-boundary diagram, phân loại trường theo nguồn, ma trận permission và invariants, pseudocode/implementation diff, kết quả negative/fault tests, audit evidence, policy version và danh sách rủi ro còn lại với người chịu trách nhiệm.

## 22. Tổng kết

**Validation tại boundary** là thực hành kiểm tra dữ liệu và ngữ cảnh **tại điểm thay đổi mức tin cậy**, đồng thời tiếp tục kiểm tra tại nơi có thông tin và quyền để tạo tác dụng. Kiểu JSON đúng là điều kiện cần nhưng không đủ; một yêu cầu chỉ được thực thi khi **danh tính, hành động, tài nguyên, trạng thái nghiệp vụ và phạm vi side effect đều hợp lệ**.

Áp dụng các nguyên tắc của thiết kế an toàn:

- **Đặc quyền tối thiểu:** endpoint, workload, database và provider credential chỉ có quyền cần cho tác vụ đã phê duyệt.
- **Mặc định an toàn:** input mơ hồ, unknown enum, thiếu tenant/identity/policy hoặc invalid signature không được tự suy thành allow.
- **Phòng vệ chiều sâu:** gateway kiểm tra protocol, domain service kiểm tra authorization/ngữ nghĩa, database giữ invariant, worker/webhook kiểm tra nguồn và trạng thái.
- **Giảm bề mặt tấn công:** strict DTO, body limits, egress allowlist, field projection và loại bỏ đường API/credential legacy không cần thiết.
- **Fail securely:** khi timeout, mất phản hồi, parser mismatch hoặc policy/provider lỗi, bảo vệ ý định và dữ liệu; không bỏ qua kiểm tra để “cứ cho chạy”.

Khi review API, hãy luôn hỏi: **“Nếu tất cả trường do caller cung cấp đều có thể bị chọn để đánh lừa hệ thống, điểm nào xác minh nguồn sự thật và ngăn dữ liệu ấy trở thành quyền hoặc tác dụng phụ trái phép?”**. Một câu trả lời có **hợp đồng rõ, enforcement tại boundary, transaction đúng và negative tests kiểm tra side effect** mới tạo được bảo đảm kỹ thuật.
