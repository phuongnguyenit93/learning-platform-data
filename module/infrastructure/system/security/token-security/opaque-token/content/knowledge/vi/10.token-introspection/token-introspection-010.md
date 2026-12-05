# Audit introspection trong hệ thống opaque access token

**Audit introspection** là việc ghi nhận và đối chiếu những sự kiện quan trọng khi **Resource Server (RS)** yêu cầu **Authorization Server (AS)** kiểm tra một access token, nhằm trả lời: *ai đã xác minh token, khi nào, cho resource nào, kết quả gì, quyết định truy cập ra sao và có dấu hiệu bất thường không?* Audit giúp điều tra sự cố, phát hiện lạm dụng, chứng minh việc thực thi chính sách và đánh giá độ trễ thu hồi token.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access token có thể là **opaque token**: một chuỗi không tự mô tả để client trình qua `Authorization: Bearer ...`. RS thường sử dụng **OAuth 2.0 Token Introspection (RFC 7662)** để biết token còn hoạt động (`active`) và lấy metadata được phép công bố như scope, audience, subject, thời hạn. **Audit** là một lớp quan sát và lưu bằng chứng xung quanh quá trình xác minh này; nó **không phải endpoint introspection**, không thay thế xác minh token và không được làm lộ bearer token.

> Nguyên tắc: **Ghi đủ bằng chứng để điều tra quyết định, nhưng tuyệt đối không biến log thành nơi lưu access token, refresh token, authorization code hoặc thông tin xác thực của RS.**

## 1. Mục tiêu và phạm vi audit introspection

Một hệ thống audit hữu ích phải phân biệt được ít nhất bốn lớp sự kiện:

| Lớp | Bên ghi nhận | Sự kiện cần quan sát | Giới hạn của bằng chứng |
| --- | --- | --- | --- |
| **AS – introspection endpoint** | Authorization Server | Bên gọi được xác thực không, request có được phép, token `active` hay `inactive`, độ trễ, lỗi | Không biết toàn bộ quyền truy cập dữ liệu mà RS thực hiện sau đó |
| **RS – token verification** | Resource Server | Kiểm tra token qua introspection/cache/JWT có thành công, audience và scope đạt không | Có thể không phát sinh một request introspection mới nếu cache hit |
| **RS – authorization decision** | Resource Server | Chủ thể có được phép thực hiện thao tác trên tài nguyên/tenant cụ thể không | Scope hợp lệ chưa đủ để kết luận quyền truy cập đối tượng |
| **AS – token lifecycle** | Authorization Server | Phát hành, refresh, thu hồi, hết hạn hoặc thay đổi hiệu lực liên quan đến token | Thay đổi trạng thái tại AS có thể chưa được RS nhận biết ngay do cache |

Không nên gọi một bản ghi `active: true` là “người dùng được phép đọc dữ liệu”. AS chỉ trả trạng thái và metadata theo hợp đồng; **RS** vẫn phải kiểm tra `audience`, `scope`, chính sách tài nguyên và tenant. Tương tự, một bản ghi audit tại AS không chứng minh rằng từng API request đã được introspect: **cache introspection** có thể khiến nhiều request của RS dùng chung một kết quả xác minh trước đó.

### Audit khác gì logging thông thường và metrics?

- **Audit event**: một quyết định hoặc hành động quan trọng, có schema ổn định, danh tính nguồn phát đáng tin cậy, timestamp và dấu vết để điều tra.
- **Application log**: thông tin chẩn đoán vận hành; có thể nhiều chi tiết hơn nhưng không nên chứa token hoặc metadata nhạy cảm không cần thiết.
- **Metric**: số liệu tổng hợp như số lần introspection, tỷ lệ lỗi, p95 latency, cache hit; không nên gắn token hay người dùng làm nhãn metric.
- **Distributed trace**: chuỗi xử lý request qua các dịch vụ; giúp kết nối sự kiện qua trace ID, nhưng trace cũng phải được loại bỏ bí mật trước khi thu thập.

Các hệ thống có thể dùng chung nền tảng thu thập, nhưng phải phân quyền và đặt chính sách lưu trữ phù hợp với mức nhạy cảm của từng loại dữ liệu.

## 2. Luồng sự kiện: audit phát sinh ở AS và RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant AUD as Audit pipeline
    C->>RS: GET /v1/orders/42 + Bearer opaque token
    RS->>RS: Ghi request_id; tra cache xác minh
    alt Cache miss hoặc hết TTL
        RS->>AS: POST /introspect qua TLS + xác thực RS
        AS->>AS: Xác thực caller, kiểm tra quyền introspect, trạng thái token
        AS-->>AUD: audit: introspection_evaluated
        AS-->>RS: active + metadata được phép công bố
        RS-->>AUD: audit: verification_result, source=introspection
    else Cache hit hợp lệ
        RS-->>AUD: audit: verification_result, source=cache
    end
    RS->>RS: Kiểm tra audience, scope và quyền trên đơn hàng
    RS-->>AUD: audit: authorization_decision
    RS-->>C: 200 / 401 / 403 / 503 theo kết quả
```

Ví dụ trên minh họa **luồng logic**. Hệ thống không nhất thiết gửi audit event đồng bộ qua mạng trên đường xử lý chính; có thể ghi vào outbox/queue đã bảo vệ rồi chuyển tiếp để giảm độ trễ. Tuy nhiên, cơ chế gửi bất đồng bộ cần có chính sách về mất sự kiện, độ bền và retry; không được tuyên bố “đã audit” nếu event chưa được ghi nhận bền vững.

**Lưu ý:** mũi tên `AS --> Audit` biểu thị việc tạo bản ghi, không có nghĩa AS gửi raw token tới hệ thống audit. Tại mọi tầng, chỉ truyền **thông tin tối thiểu** đủ để truy vết theo nhu cầu kiểm toán.

## 3. Quy trình introspection mà audit phải phản ánh chính xác

RFC 7662 định nghĩa request introspection điển hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_example_K7rM2pQ9&token_type_hint=access_token
```

Toàn bộ giá trị ở ví dụ là giả; header `Basic` chỉ minh họa một phương thức xác thực bên gọi. AS có thể dùng mTLS hoặc phương thức phù hợp khác. Giao tiếp phải qua TLS; **không log request body chứa `token` hoặc header `Authorization`**. `token_type_hint` chỉ là gợi ý, không phải bằng chứng token hợp lệ.

Một phản hồi minh họa:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1924992000
}
```

Theo RFC 7662, **`active` là trường cốt lõi**; những trường như `aud`, `scope`, `sub` và `exp` tùy hợp đồng và chính sách AS. Đối với token không hoạt động, không tồn tại hoặc không được phép công bố trạng thái cho RS đang introspect, AS thường trả:

```json
{
  "active": false
}
```

Một request introspection **không được xác thực hợp lệ** là trường hợp khác: AS phải thực thi kiểm tra quyền truy cập endpoint và từ chối theo giao thức/chính sách (ví dụ HTTP `401`) thay vì để bất kỳ bên gọi nào dò token. Audit nội bộ có thể ghi nhận `caller_auth_failed` hoặc `request_denied`, nhưng **phản hồi công khai không nên tiết lộ** token có tồn tại hay lý do nội bộ dẫn tới trạng thái `inactive`.

## 4. Thiết kế schema audit có thể truy vết

Một event audit nên có **trường chung** để các nhóm có thể tìm kiếm, đối chiếu và kiểm thử:

| Trường | Ví dụ giá trị | Mục đích |
| --- | --- | --- |
| `event_id` | `evt_7f3a...` | ID duy nhất của sự kiện để chống ghi trùng khi retry |
| `event_type` | `introspection.evaluated` | Loại hoạt động, tách xác minh với cấp quyền |
| `timestamp` | `2026-12-05T03:00:00.000Z` | Thời điểm UTC chuẩn RFC 3339/ISO 8601 |
| `service` | `authorization-server` | Dịch vụ phát sự kiện |
| `environment` | `production` | Tránh gộp nhầm sự kiện staging và production |
| `correlation_id` | `req_4b9...` | Ghép các bước liên quan; không được coi là credential |
| `introspector_id` | `orders-api` | Danh tính RS/bên được AS xác thực để introspect |
| `token_ref` | `tokref_example_8c1` | ID giả danh an toàn để nối sự kiện **khi thật sự cần** |
| `outcome` | `active`, `inactive`, `denied`, `error` | Phân loại kết quả thực tế |
| `duration_ms` | `18` | Độ trễ xử lý, hỗ trợ điều tra tải/sự cố |
| `error_class` | `dependency_timeout` | Loại lỗi ổn định, không chứa exception bí mật |
| `schema_version` | `1` | Kiểm soát thay đổi cấu trúc audit event |

Các trường **không bắt buộc xuất hiện trong mọi event**. Chẳng hạn khi xác thực introspection caller thất bại, AS chưa có danh tính caller đáng tin cậy; không được ghi `introspector_id` do request tự khai như thể đã xác minh. Nếu không tìm được bản ghi token, `token_ref` có thể không tồn tại; không nên tạo định danh có thể bị đối thủ dùng để kiểm tra xem hai token giả có trùng nhau.

**Tách ba danh tính:** `introspector_id` là RS gọi introspection, `client_id` là OAuth client được cấp token, và `subject` là chủ thể được token biểu diễn (nếu có). Chúng **không nhất thiết giống nhau**; đặc biệt token Client Credentials không mặc định đại diện cho một người dùng.

### Phân loại các outcome đủ rõ để điều tra

| Sự kiện | Ý nghĩa nội bộ | Cần tránh |
| --- | --- | --- |
| `introspection.active` | Caller hợp lệ, token được xác nhận hoạt động trong ngữ cảnh cho phép | Suy ra RS đã cho phép mọi thao tác |
| `introspection.inactive` | AS trả `active: false` | Công bố ra client nguyên nhân cụ thể hoặc thông tin token của bên khác |
| `introspection.caller_denied` | Caller không đủ quyền introspect hoặc sai credential | Ghi plaintext credential và header Authorization |
| `introspection.invalid_request` | Request thiếu/sai tham số theo chính sách | Lưu raw request body để debug |
| `introspection.error` | AS lỗi database, cache hoặc phụ thuộc nội bộ | Ghi `active: false` giả thay cho lỗi hạ tầng |
| `verification.cache_hit` | RS tái sử dụng metadata xác minh còn hiệu lực | Gọi đây là một request introspection mới tại AS |
| `authorization.insufficient_scope` | Token được xác minh nhưng không đủ scope cho API operation | Đánh đồng với token bị thu hồi |
| `authorization.resource_denied` | Scope có thể đủ nhưng subject không có quyền trên đối tượng | Ghi toàn bộ dữ liệu đối tượng nhạy cảm vào audit |

Nên dùng taxonomy có **version** và bảng ánh xạ với HTTP result. Thêm trường lý do nội bộ chỉ khi có nhu cầu vận hành rõ ràng và phân quyền xem phù hợp. Không phụ thuộc vào thông điệp lỗi tự do để tổng hợp báo cáo.

## 5. Ví dụ audit event được tối giản và bảo vệ bí mật

Ví dụ **AS ghi khi introspection hoàn tất** (mọi ID đều giả):

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_as_001",
  "event_type": "introspection.evaluated",
  "timestamp": "2026-12-05T03:00:00.000Z",
  "service": "authorization-server",
  "environment": "production",
  "correlation_id": "req_demo_913",
  "introspector_id": "orders-api",
  "outcome": "active",
  "token_ref": "tokref_demo_184",
  "duration_ms": 18,
  "error_class": null
}
```

Ví dụ **RS ghi quyết định quyền** sau khi đã kiểm tra metadata:

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_rs_002",
  "event_type": "authorization.decision",
  "timestamp": "2026-12-05T03:00:00.024Z",
  "service": "orders-api",
  "environment": "production",
  "correlation_id": "req_demo_913",
  "verification_source": "introspection",
  "token_ref": "tokref_demo_184",
  "audience_check": "pass",
  "scope_check": "pass",
  "resource_policy_check": "deny",
  "operation": "orders.read",
  "http_status": 403
}
```

Hai bản ghi thể hiện đúng sự khác nhau: **AS công nhận token còn hoạt động** nhưng **RS từ chối đọc đơn hàng cụ thể**. Event RS tránh lưu số đơn hàng, tên người dùng hoặc tenant thô khi không thật sự cần; nếu phải định danh đối tượng để điều tra, dùng ID tối thiểu, giả danh hóa hoặc tách quyền xem theo chính sách.

Không có trường `access_token`, `refresh_token`, `authorization`, `client_secret`, request body thô hay toàn bộ introspection response trong ví dụ trên. Đây là một **lựa chọn có chủ ý**: các trường đó có thể là credential hoặc tiết lộ thông tin chủ thể, phạm vi quyền và tài nguyên.

## 6. Bảo vệ token khi cần đối chiếu nhiều sự kiện

Một nhu cầu audit thực tế là hỏi: “các lần introspection này có dùng **cùng một token** không?” Không được trả lời bằng cách lưu token raw. Các phương án theo mức nhu cầu:

1. **Chỉ dùng correlation ID/request ID** khi điều tra một request cụ thể; đây là lựa chọn ít dữ liệu nhất.
2. **Dùng ID bản ghi nội bộ** khi AS đã xác minh và tìm được token, nếu ID đó không phải bearer credential và không làm lộ dữ liệu nhạy cảm.
3. **Dùng fingerprint có khóa** (ví dụ HMAC-SHA-256 dưới khóa riêng cho audit), chỉ khi cần nối sự kiện theo token ở nhiều dịch vụ. Chỉ xuất ID giả danh trong phạm vi và thời gian được kiểm soát.

Ví dụ mã Python minh họa tạo fingerprint, không phải mã triển khai hoàn chỉnh:

```python
import hashlib
import hmac


def audit_token_ref(raw_token: str, audit_key: bytes, key_version: str) -> str:
    # audit_key lấy từ secret manager, khác khóa phát hành/lookup token.
    # raw_token chỉ tồn tại tạm thời trong bộ nhớ xử lý yêu cầu.
    digest = hmac.new(
        audit_key,
        raw_token.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return f"{key_version}:{digest}"
```

Ví dụ cố ý dùng đầy đủ digest; trong triển khai thực tế phải đánh giá nhu cầu lưu/truy vấn và khả năng giảm dữ liệu. Ngay cả fingerprint cũng có thể trở thành **định danh theo dõi**: cần giới hạn dịch vụ được tạo, người được truy vấn, thời gian lưu và kế hoạch rotation khóa. Nếu khóa audit đổi, fingerprint cùng token sẽ thay đổi; **đây là thay đổi biểu diễn audit**, không phải token tự đổi giá trị.

**Không đưa fingerprint vào phản hồi introspection cho client hoặc bên không được phép.** Không dùng hash không khóa với token entropy yếu; giải pháp đầu tiên vẫn là sinh token ngẫu nhiên mật mã có entropy đủ lớn. Tránh tính fingerprint từ header `Authorization` nguyên vẹn (có thể bao gồm dữ liệu nhạy cảm/định dạng không nhất quán); adapter chỉ nhận giá trị token đã trích và được xử lý an toàn.

### Danh sách dữ liệu tuyệt đối tránh ghi nguyên văn

| Dữ liệu | Vì sao nhạy cảm | Ghi gì thay thế |
| --- | --- | --- |
| Raw access token / refresh token | Có thể bị phát lại khi còn hiệu lực | Correlation ID, ID bản ghi nội bộ, token fingerprint có kiểm soát |
| `Authorization: Bearer ...` | Chứa bearer credential | `auth_scheme=Bearer` hoặc `credential_present=true` |
| Credential gọi introspection (Basic/mTLS private material) | Cho phép truy cập endpoint bảo vệ | Danh tính caller **đã xác thực** và phương thức auth ở mức tổng quát |
| Authorization code, PKCE verifier, secret | Có thể ảnh hưởng giao dịch OAuth | Loại grant, kết quả xác minh, ID giao dịch không bí mật |
| Toàn bộ request/response introspection | Có token thô hoặc `sub`, scope, metadata nhạy cảm | Outcome, danh tính RS, các mã quyết định tối thiểu |
| Cookie, session ID, dữ liệu cá nhân, payload API | Có thể tiết lộ phiên và nội dung tài nguyên | Mã thao tác, pseudonymous subject hoặc dữ liệu đã hạn chế |

Phải cấu hình **redaction tại nguồn** và cả tầng collector/log ingestion. Không dựa vào việc xóa token sau khi đã lưu log nhiều bản sao, vì dữ liệu có thể nằm trong trace, backup, dead-letter queue hoặc công cụ giám sát.

## 7. Ghép sự kiện audit từ AS và RS bằng correlation ID

Một introspection request thường có thể được liên hệ với API request gây ra nó, nhưng **không nên tin tuyệt đối `X-Request-ID` hoặc trace header do client gửi**. RS nên kiểm tra định dạng/độ dài, tự sinh ID khi cần và chỉ truyền correlation metadata qua kênh được xác thực giữa RS và AS. AS vẫn phải ghi `introspector_id` từ thông tin xác thực thực tế, không từ header do client tự xưng.

Ví dụ một request có luồng:

```text
RS:  11:00:00.000 request_received          correlation=req-813
RS:  11:00:00.003 verification.cache_miss    correlation=req-813
AS:  11:00:00.013 introspection.evaluated    correlation=req-813, active
RS:  11:00:00.020 verification.success       correlation=req-813
RS:  11:00:00.024 authorization.denied       correlation=req-813, insufficient_scope
```

Nếu có **nhiều request RS đồng thời** cần xác minh một token, adapter có thể gộp introspection thành một lời gọi (single-flight) để giảm tải. Khi ấy **một AS event** có thể liên quan **nhiều RS requests**. Audit cần thể hiện mối quan hệ đó bằng `verification_request_id`/trace span và các request ID liên quan nếu thật sự cần; không ép giả định 1:1.

Phải sử dụng timestamp đồng bộ theo UTC và ghi thêm thời lượng bằng đồng hồ đo thời gian đơn điệu ở nơi phù hợp. Do mạng/queue, thứ tự sự kiện đến hệ thống audit **không nhất thiết là thứ tự thực hiện**; khi điều tra phải xét timestamp nguồn, độ lệch đồng hồ và ID quan hệ.

## 8. Cache introspection làm thay đổi cách đọc số liệu audit

RS có thể cache kết quả `active: true` trong TTL ngắn để giảm độ trễ và tải AS. Vì vậy:

- **Số API request ≠ số lần introspection tại AS.** Cache hit tạo request được cấp quyền mà AS không thấy một introspection mới.
- **Một `active: true` trong audit AS không bảo đảm token vẫn hoạt động vài giây sau.** Token có thể bị thu hồi hoặc hết hạn.
- **Số `active: false` không phản ánh đầy đủ số lần truy cập bị từ chối.** RS còn từ chối vì scope, audience, quyền dữ liệu hoặc các lỗi trước khi introspection.
- **Không có event AS tại thời điểm một API request không chứng minh RS bỏ qua xác minh.** Có thể cache hit hoặc mô hình xác minh khác; cần xem event RS.

Ví dụ giả định:

| Mốc | Trạng thái AS | RS đang dùng | Bằng chứng audit |
| --- | --- | --- | --- |
| 09:00:00 | Token T đang hoạt động | Cache miss, gọi introspection | AS ghi `active`, RS ghi source=`introspection` |
| 09:00:04 | AS thu hồi T | RS còn cache `active: true` trong TTL đã phê duyệt | AS có sự kiện revocation; RS có thể ghi source=`cache` |
| 09:00:10 | T vẫn bị thu hồi | RS cache hết hạn, gọi AS | AS trả `active: false`; RS từ chối |

Các mốc chỉ minh họa, không phải cấu hình TTL khuyến nghị. Để audit **độ trễ thu hồi**, cần nối thời điểm trạng thái bị vô hiệu ở AS với **lần RS cuối cùng chấp nhận token**, phân biệt thời điểm xử lý thật, độ trễ nhận event và cache TTL đã cấu hình. Không được khẳng định “thu hồi tức thời” chỉ vì AS có endpoint revocation.

Với dịch vụ nhạy cảm, audit có thể ghi thêm `cache_age_ms`, `verification_source`, `verification_policy_version` hoặc `cache_ttl_policy_ms` dưới dạng số, không chứa token. **Tránh biến những số này thành chứng cứ rằng token vẫn hợp lệ**: chúng chỉ mô tả RS dựa trên kết quả xác minh nào.

## 9. Những lỗi cần phân biệt khi điều tra

| Biểu hiện | Trạng thái thật sự | Audit nên ghi | Hành vi RS điển hình |
| --- | --- | --- | --- |
| AS trả `active: false` | Có phản hồi xác minh token không hoạt động/không được công bố | `outcome=inactive` | Từ chối, thường `401 invalid_token` |
| RS nhận `active: true` nhưng audience sai | Token không dành cho RS | `verification=active`, `audience_check=fail` | Từ chối, thường `401` |
| Token hợp lệ nhưng thiếu scope | Không đủ quyền thực hiện thao tác | `scope_check=fail` | `403 insufficient_scope` |
| Scope đủ nhưng không có quyền đối tượng | Không được phép truy cập tài nguyên | `resource_policy_check=deny` | `403` hoặc `404` theo policy |
| AS introspection timeout | **Chưa xác minh được** | `outcome=dependency_timeout` | Không cho truy cập; có thể trả `503` |
| AS trả lỗi `5xx` | Sự cố thành phần xác minh | `outcome=dependency_error` | Không tự coi token là `active` |
| RS có cache còn TTL | Có metadata trước đó còn dùng được theo policy | `verification_source=cache`, cache age | Kiểm tra audience, scope, quyền tài nguyên |
| RS có cache **hết TTL** và AS lỗi | Không còn căn cứ tin cậy | `cache_expired` + `dependency_error` | Không âm thầm gia hạn cache |
| Bên gọi introspection không được xác thực | Request tới AS không được ủy quyền | `caller_auth_failed` | AS từ chối request; không tiết lộ trạng thái token |

**Ranh giới quan trọng:** `active: false` là một **kết quả giao thức từ AS**, còn timeout không phải một kết quả như vậy. Để báo cáo đúng sự cố, tách **lỗi xác thực token**, **lỗi phân quyền** và **lỗi hạ tầng**; không gom tất cả vào một nhãn `invalid_token`.

## 10. Phát hiện dấu hiệu tấn công qua audit

Audit chỉ phát huy giá trị khi có các phát hiện gắn với hành động cụ thể:

| Dấu hiệu quan sát | Rủi ro có thể xảy ra | Cách phản ứng/kiểm chứng |
| --- | --- | --- |
| Một introspector có tỷ lệ `inactive` tăng bất thường | Token hết hạn hàng loạt, client lỗi, hoặc thử token đoán mò | Kiểm tra phiên bản client, thời điểm cấp token, lượng request và nguồn mạng |
| Liên tục gọi introspection với credential sai | Brute force vào endpoint hoặc cấu hình RS sai | Rate-limit, kiểm tra nguồn, xác thực client, cảnh báo bảo mật |
| Nhiều yêu cầu introspection từ caller không đăng ký | Thăm dò endpoint, sai cấu hình hoặc truy cập trái phép | Từ chối, điều tra đường mạng, kiểm tra allowlist/chính sách |
| Một token_ref xuất hiện ở nhiều hệ thống/vùng bất thường | Có thể token bị sao chép hoặc chuyển tiếp sai | Đối chiếu loại client, gateway, cơ chế truy cập, tránh khẳng định bị đánh cắp chỉ từ một dấu hiệu |
| Token bị thu hồi nhưng RS tiếp tục chấp nhận quá TTL/SLO | Cache lỗi, invalidation chậm hoặc thiếu kiểm tra | So thời điểm thu hồi với `cache_age_ms`, route và phiên bản policy |
| `insufficient_scope` tăng sau một lần deploy | Thay đổi policy/thiếu scope hoặc tích hợp sai | So sánh phiên bản API, policy, grant được cấp |
| Introspection timeout tăng ở nhiều RS | AS/network quá tải hoặc outage | Xem p95 latency, error rate, circuit breaker, cache miss |
| Có request RS thành công nhưng không ghi verification/audit event | Bypass middleware hoặc pipeline audit mất dữ liệu | Đối chiếu access logs đã redacted, trace và thống kê queue |

Không đưa `token_ref`, `sub`, email hoặc client ID có số lượng cực lớn vào **label metric**; điều này gây tăng cardinality, tốn chi phí và có thể làm rò rỉ dữ liệu. Với cảnh báo bảo mật, cần ngưỡng theo baseline từng dịch vụ, tránh kết luận sự cố từ một mẫu nhỏ.

### Metric gợi ý

- `introspection_requests_total` theo `introspector`, `outcome`, `environment` (chỉ khi nhãn đã được kiểm soát).
- `introspection_duration_seconds` dưới dạng histogram để theo dõi p50, p95, p99.
- `resource_server_verification_total` theo `source=introspection|cache|jwt`, `result`.
- `authorization_denials_total` theo loại `invalid_token|insufficient_scope|resource_denied|unavailable`.
- `audit_pipeline_delivery_failures_total` và độ trễ từ lúc phát sự kiện đến lúc ghi bền vững.

Nên đo **tỷ lệ cache hit/miss**, tỷ lệ `active: false`, độ trễ nhận biết token bị thu hồi và sự cố xác thực introspection caller. Cần giải thích được số liệu đang đo ở **AS** hay **RS**, vì hai phía có số lượng sự kiện khác nhau.

## 11. Lưu trữ, bảo toàn và quyền truy cập audit

Audit log có thể tiết lộ sơ đồ hệ thống, hoạt động khách hàng, quyền API và dấu hiệu bảo mật. Vì vậy phải quản lý log như một **tài sản nhạy cảm**:

1. **Giảm dữ liệu tại nguồn**: chỉ thu thập trường phục vụ mục đích audit rõ ràng; mặc định không thu raw request/response/token.
2. **Bảo đảm danh tính người ghi**: service identity, TLS/mTLS hoặc kênh tin cậy giữa dịch vụ và collector; không để client tự tạo audit event được hệ thống tin ngang event của AS.
3. **Chống sửa/xóa trái phép**: quyền ghi nối thêm, kiểm soát truy cập, cơ chế chống chỉnh sửa hoặc xác thực tính toàn vẹn phù hợp mức rủi ro.
4. **Phân quyền đọc và truy vấn**: chỉ đội vận hành/bảo mật có trách nhiệm được xem nội dung cần thiết; ghi audit khi đọc, xuất hoặc thay đổi chính sách lưu.
5. **Mã hóa dữ liệu** khi truyền và lưu; kiểm soát khóa, backup và dead-letter queue chứa sự kiện.
6. **Chính sách retention** theo loại dữ liệu, nhu cầu điều tra và yêu cầu pháp lý/tổ chức áp dụng; tránh chọn thời hạn tùy ý hoặc giữ vô hạn.
7. **Thử khôi phục và kiểm tra đầy đủ**: phát hiện mất event, ghi trùng do retry, sai lệch đồng hồ, lỗi parser và sự cố collector.
8. **Version hóa schema** và quản lý thay đổi để dashboard/cảnh báo không hiểu sai trường kết quả sau khi deploy.

Nếu pipeline audit cần đảm bảo không mất sự kiện cho các quyết định quan trọng, có thể dùng **outbox transaction**, queue bền vững hoặc cơ chế tương đương. Khi audit sink không sẵn sàng, phải có chính sách rõ về buffering, retry, giới hạn dung lượng và hành vi với thao tác rủi ro cao. Không nên tự động **bỏ qua xác thực access token** để bù sự cố ghi audit.

## 12. Ví dụ bộ ghi audit an toàn tại RS

Mã giả Python dưới đây nhấn mạnh **allowlist trường**, phân loại quyết định và cấm raw token trong log. Adapter introspection và cơ chế ghi bền vững là những thành phần riêng, được giả định đã bảo vệ:

```python
from datetime import datetime, timezone
from uuid import uuid4


ALLOWED_OUTCOMES = {
    "active", "inactive", "insufficient_scope",
    "resource_denied", "dependency_timeout", "dependency_error",
}


def audit_event(*, service: str, correlation_id: str,
                outcome: str, verification_source: str,
                duration_ms: int):
    if outcome not in ALLOWED_OUTCOMES:
        raise ValueError("unknown audit outcome")
    if verification_source not in {"introspection", "cache"}:
        raise ValueError("unknown verification source")
    if not isinstance(duration_ms, int) or duration_ms < 0:
        raise ValueError("invalid duration")

    # Xây event theo allowlist; không truyền dict request/response thô.
    return {
        "schema_version": 1,
        "event_id": str(uuid4()),
        "event_type": "verification.result",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": service,
        "correlation_id": correlation_id,
        "outcome": outcome,
        "verification_source": verification_source,
        "duration_ms": duration_ms,
    }


# emit_audit_durably(audit_event(...)) qua kênh được bảo vệ.
# Không truyền token, Authorization header, client secret hoặc
# nguyên vẹn introspection response vào audit_event.
```

Đây là **mã minh họa thiết kế**, chưa xác minh đầu vào `service`/`correlation_id` theo trust boundary, chưa giới hạn độ dài hoặc bảo vệ chống log injection, chưa có retry/backpressure/outbox. Khi triển khai phải tạo `service` từ danh tính runtime và chuẩn hóa `correlation_id` theo chính sách. Việc chọn các trường được ghi cần phù hợp nhu cầu kiểm toán, riêng dữ liệu subject/token phải có đánh giá quyền riêng tư và phân quyền.

## 13. Kiểm thử audit theo tình huống có thật

Một hệ thống chỉ “có log” chưa đồng nghĩa audit đầy đủ. Nên kiểm thử cả **đường thành công, bị từ chối và lỗi hạ tầng**, kể cả khi cache hoạt động:

| Tình huống kiểm thử | Kết quả xác minh/quyền mong đợi | Bằng chứng audit mong đợi |
| --- | --- | --- |
| Opaque token hợp lệ, audience/scope/quyền đúng | RS có thể trả `200` | AS `active` nếu có introspection mới; RS `verification.success` và `authorization.allow` |
| Token `active: false` | RS từ chối, thường `401` | AS `inactive`; RS `invalid_token`; không log token |
| Token active nhưng sai audience | RS từ chối | RS `audience_check=fail`; không coi là `insufficient_scope` |
| Token active nhưng thiếu scope | `403 insufficient_scope` | RS `scope_check=fail` và operation tương ứng |
| Scope đúng nhưng tenant khác | `403` hoặc `404` theo chính sách | RS `resource_policy_check=deny`, không lộ dữ liệu tenant |
| Caller introspection không xác thực | AS từ chối request | Event `caller_auth_failed`; không lộ token tồn tại hay không |
| Cache hit còn TTL | RS xác minh qua cache rồi xét quyền | RS `source=cache`; **không cần** AS event mới |
| AS timeout, không có cache hợp lệ | RS không cho truy cập; có thể `503` | `dependency_timeout`, không ghi `inactive` giả |
| AS timeout, cache đã hết hạn | RS từ chối xử lý theo policy | `cache_expired` và lỗi hạ tầng; không gia hạn TTL ngầm |
| Token bị thu hồi khi RS có cache | Chấp nhận hay từ chối phụ thuộc TTL/invalidation thiết kế | Có thể nối event revocation với lần RS xác minh tiếp theo |
| Audit collector lỗi hoặc queue đầy | Chính sách buffering/độ bền được thực thi | Có metric lỗi gửi, cảnh báo, không im lặng mất event |
| Request chứa token trong URL/header lạ | Không làm lộ token qua telemetry | Test quét log, trace, metric, exception và DLQ |

Khi kiểm thử, dùng **token giả và fixture dành riêng cho test**, không gửi token production vào hệ thống kiểm thử hay file snapshot. Ngoài việc kiểm tra có event, phải kiểm tra **event không chứa bí mật**, có trường đúng kiểu, đúng thời điểm, không bị ghi trùng ngoài hợp đồng và có thể truy vết xuyên dịch vụ.

## 14. Tình huống điều tra: token đã thu hồi nhưng API vẫn trả 200

Giả sử access token **T** được cấp cho `orders-api` với `scope=orders.read` và thời hạn 15 phút. RS cache kết quả introspection tối đa 20 giây theo policy được phê duyệt.

1. **10:00:00** — RS introspect T, AS trả `active: true`. Audit AS ghi `introspection.active`; RS ghi `verification_source=introspection`.
2. **10:00:05** — AS thu hồi T. Audit vòng đời token ghi một **sự kiện revocation riêng**, không phải sự kiện introspection.
3. **10:00:10** — Client tiếp tục dùng T. Nếu cache còn hiệu lực, RS **có thể** trả `200` sau khi kiểm tra audience, scope và quyền dữ liệu. Audit RS phải cho thấy `verification_source=cache`, cache age và outcome; AS có thể **không nhận introspection mới**.
4. **10:00:21** — Cache cũ hết hạn; RS introspect lại và nhận `active: false`. RS từ chối, thường `401 invalid_token`, ghi kết quả xác minh và quyết định.
5. **Điều tra** — So timestamp revocation với các request RS được chấp nhận sau đó; kiểm tra cache TTL, cơ chế invalidation và SLO độ trễ thu hồi. Nếu RS tiếp tục chấp nhận **quá giới hạn chính sách**, điều tra lỗi cache, replica AS, đồng hồ hoặc bypass middleware.

Các mốc là giả định, không mô tả hệ thống production cụ thể. **Không kết luận có lỗ hổng chỉ từ việc AS có revocation lúc 10:00:05 mà RS trả 200 lúc 10:00:10**; phải xét policy cache đã phê duyệt. Ngược lại, không dùng lý do “có cache” để bỏ qua bằng chứng RS chấp nhận quá TTL được phép.

## 15. Checklist thiết kế audit introspection

- AS có xác thực và kiểm tra quyền **bên gọi introspection** trước khi trả dữ liệu token không?
- Event audit có phân biệt `active`, `inactive`, request bị từ chối và lỗi hạ tầng không?
- RS có ghi nguồn xác minh **introspection / cache**, kết quả kiểm tra audience, scope và quyền nghiệp vụ ở mức đủ điều tra không?
- Có **correlation ID** an toàn để nối luồng AS–RS mà không cần ghi raw bearer token không?
- Có loại bỏ access token, refresh token, authorization code, client secret, Authorization header và request/response thô khỏi logs, traces, metrics, audit queue không?
- Có nhu cầu thật sự về `token_ref` không? Nếu có, ID đó có được tạo và lưu theo chính sách giả danh, khóa, quyền truy vấn và retention rõ ràng không?
- Đã phân biệt **AS introspection count** với **RS authorization count** khi cache hit chưa?
- Có theo dõi p95/p99 latency, `active: false`, timeout, rate-limit, cache hit và độ trễ nhận biết thu hồi không?
- Có cảnh báo abuse/credential stuffing hoặc caller introspection bất thường, nhưng tránh dùng nhãn metric chứa danh tính nhạy cảm không?
- Audit pipeline có phân quyền, mã hóa, bảo toàn dữ liệu, thời hạn lưu, schema version và phát hiện mất sự kiện không?
- Khi AS hoặc audit pipeline gặp lỗi, hệ thống có hành vi được định nghĩa trước mà **không fail-open xác thực** không?
- Kiểm thử đã xác nhận audit **không chứa credential** ở mọi nhánh lỗi và được đối chiếu với log quyết định quyền của RS chưa?

**Ghi nhớ:** audit introspection cần quan sát **ba điều khác nhau**: trạng thái token tại AS, quá trình RS xác minh (trực tiếp hoặc qua cache), và quyết định truy cập tài nguyên của RS. Những sự kiện đó có thể khác thời điểm, khác số lượng và khác kết quả. Hệ thống audit tốt giúp giải thích sự khác nhau, xác định giới hạn thu hồi và phát hiện lạm dụng, trong khi vẫn bảo vệ tuyệt đối bí mật bearer token và metadata nhạy cảm.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (OAuth 2.0 Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
