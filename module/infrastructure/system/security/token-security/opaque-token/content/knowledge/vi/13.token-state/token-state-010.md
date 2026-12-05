# Xử lý trạng thái không rõ của opaque access token

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt **token đang hoạt động (active)**, **token không hoạt động (inactive)** và **không xác định được trạng thái (unknown/unverifiable)** trong quá trình Resource Server xác minh opaque access token.
- Giải thích vì sao **introspection trả `active: false`** khác hoàn toàn với tình huống **Authorization Server (AS) không phản hồi**, endpoint trả lỗi hoặc dữ liệu trả về sai schema.
- Phân loại các nguồn gây trạng thái không rõ: timeout, TLS/DNS, HTTP 401/403/429/5xx, response hỏng, cache quá hạn, dữ liệu AS chưa đồng bộ và sự cố cấu hình.
- Thiết kế một **state machine** và quy trình quyết định **fail closed** có trả mã lỗi cho Client phù hợp: 401, 403 hoặc lỗi phụ thuộc như 503.
- Phân tích vai trò của **introspection cache**, TTL, thời hạn token, thu hồi, quyền scope/audience, đánh đổi tính sẵn sàng và rủi ro khi dùng thông tin cũ.
- Xây dựng chiến lược resilience, giám sát, kiểm thử lỗi và runbook để xử lý trạng thái không rõ mà không vô tình cấp quyền truy cập.

## 1. “Trạng thái không rõ” là gì?

Một **opaque access token** là giá trị mà **Client** gửi tới **Resource Server (RS)** nhưng RS **không thể tự suy ra hiệu lực và quyền từ chuỗi token**. RS thường phải dựa vào **Authorization Server (AS)** qua **OAuth 2.0 Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

Trong luồng thông thường, AS trả một phản hồi introspection hợp lệ có trường Boolean **`active`**:

~~~json
{"active": true}
~~~

hoặc:

~~~json
{"active": false}
~~~

Nhưng nếu RS gọi AS mà **không nhận được kết quả đủ tin cậy** thì sao? Ví dụ AS timeout, kết nối TLS lỗi, endpoint trả HTTP 503, hoặc JSON trả về chứa `"active": "true"` dưới dạng chuỗi. Khi đó, RS **không biết token đang active hay inactive**, thay vì biết chắc token inactive.

Ta gọi đây là trạng thái **không rõ** ở góc nhìn **RS tại thời điểm xác minh**.

> **Quy tắc cốt lõi:** Không xác minh được token **không tương đương** token đã bị thu hồi; nhưng cũng **không phải** lý do để cho phép request đi qua.

### Phân biệt ba trạng thái

| Trạng thái từ góc nhìn RS | Bằng chứng | RS có được cấp quyền ngay không? | Hành động cơ bản |
|---|---|---|---|
| **ACTIVE** | Phản hồi tin cậy `active === true`, hoặc kết quả được xác minh và cache còn hạn theo chính sách. | **Chưa.** Còn kiểm tra audience, scope, thời hạn, quyền nghiệp vụ. | Tiếp tục đánh giá chính sách. |
| **INACTIVE** | Phản hồi introspection thành công và tin cậy `active === false`. | Không. | Từ chối token, thường **401 invalid_token**. |
| **UNKNOWN / UNVERIFIABLE** | Không có phản hồi tin cậy hoặc chỉ còn thông tin ngoài giới hạn cho phép. | **Không.** | **Fail closed**; trả lỗi phụ thuộc thích hợp (ví dụ **503**), giám sát và khắc phục. |

**Không phải mọi thông tin chưa biết đều là “trạng thái token không rõ”.** Chẳng hạn, AS trả `active: true` nhưng thiếu metadata `scope` mà endpoint bắt buộc phải có: trạng thái token có thể **đã biết là active**, nhưng **chưa đủ dữ liệu để xác định quyền**. RS vẫn không được cấp quyền, song phải phân loại đúng loại lỗi để điều tra.

## 2. Trạng thái không rõ nằm ở đâu trong luồng OAuth 2.0?

Giả sử có ba thành phần:

- **Client:** `shopping-web`, giữ access token được AS cấp.
- **AS:** `auth.example.test`, quản lý phát hành, trạng thái, hết hạn và thu hồi.
- **RS:** `orders-api`, nhận Bearer token, xác minh và bảo vệ đơn hàng.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 + Bearer opaque token
    RS->>AS: POST /introspect + xác thực RS
    alt AS phản hồi hợp lệ active: true
        AS-->>RS: 200, {"active":true,...}
        RS->>RS: Kiểm tra aud, scope, thời hạn, quyền
        RS-->>C: 200 hoặc lỗi phân quyền phù hợp
    else AS phản hồi hợp lệ active: false
        AS-->>RS: 200, {"active":false}
        RS-->>C: 401 invalid_token
    else Introspection timeout, lỗi hoặc response sai
        AS--xRS: Không có kết quả tin cậy
        RS->>RS: Không đổi thành active/inactive
        RS-->>C: 503 hoặc lỗi phụ thuộc phù hợp
    end
~~~

Luồng này **không đòi AS phải có một trạng thái lưu trữ tên “UNKNOWN”**. AS có thể vẫn biết token active hay inactive; **RS chỉ không thể lấy được bằng chứng đáng tin** tại lúc request diễn ra.

Nếu Client xóa token local, không có nghĩa AS đã thu hồi. Nếu RS nhận token sai audience hoặc thiếu scope nhưng `active: true`, đó là **lỗi chính sách truy cập**, không phải lỗi kết nối introspection.

## 3. “Không tồn tại token” có phải “không rõ trạng thái” không?

**Thường là không**, nếu AS đã trả kết quả introspection đúng chuẩn.

Theo RFC 7662, với token đã hết hạn, bị thu hồi, không tồn tại hoặc thông tin không được phép tiết lộ cho bên hỏi, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

RS đã có kết luận có thẩm quyền rằng **token không hoạt động trong ngữ cảnh truy vấn**. RS không nhất thiết biết **nguyên nhân**, nhưng **trạng thái được trả về không mơ hồ**.

Đây là hai lớp “không biết” khác nhau:

| Câu hỏi | Tình huống | Kết luận |
|---|---|---|
| **AS có nói token được chấp nhận không?** | AS trả `active: false` hợp lệ. | **Biết rằng không được chấp nhận**; nguyên nhân có thể bị ẩn. |
| **RS có lấy được câu trả lời tin cậy từ AS không?** | AS timeout, lỗi xác thực RS, JSON sai schema. | **Không có bằng chứng**; trạng thái token **không rõ**. |
| **Token active có đủ quyền cho thao tác không?** | AS trả `active: true`, scope `orders:read`, API cần `orders:write`. | **Đã biết token active**, nhưng **không đủ scope**. |

Nhầm lẫn thường gặp nhất là viết mã:

~~~text
if introspectionRequestFailed:
    tokenIsInvalid = true
~~~

Điều này làm mất thông tin nguyên nhân, khiến Client thử xin token mới không cần thiết và che giấu sự cố mạng hoặc cấu hình credential của RS. Một lỗi khác nguy hiểm hơn:

~~~text
if introspectionRequestFailed:
    tokenIsValid = true  // KHÔNG AN TOÀN
~~~

Cả hai đều sai về ngữ nghĩa. Cách đúng là giữ **trạng thái lỗi xác minh độc lập** rồi áp dụng chính sách an toàn.

## 4. Các nguyên nhân khiến Resource Server chưa xác minh được token

### 4.1. Lỗi kết nối và dịch vụ

| Tín hiệu | Vì sao trạng thái không rõ? | Hành động tại RS |
|---|---|---|
| **Timeout kết nối** | RS chưa thiết lập được đường truyền tới AS trong giới hạn. | Không cấp quyền; ghi nhận `dependency_timeout`. |
| **Timeout đọc response** | AS có thể đã xử lý hoặc chưa; RS không nhận được kết quả đầy đủ. | Không tự suy ra `active`; giới hạn retry. |
| **DNS, TLS, chứng chỉ lỗi** | Không thiết lập được kênh đáng tin cậy tới AS. | Fail closed; cảnh báo cấu hình/chứng chỉ. |
| **HTTP 429** | Endpoint introspection từ chối/quá tải theo chính sách rate limit. | Không suy ra token inactive; áp dụng backoff. |
| **HTTP 500/502/503/504** | Hệ thống AS hoặc tầng trung gian gặp lỗi. | Không có kết quả; trả lỗi phụ thuộc phù hợp. |
| **Kết nối ngắt giữa chừng** | Response có thể không đầy đủ hoặc bị hỏng. | Bỏ response thiếu tin cậy, không ép thành active. |

**Không nên chuyển hướng truy vấn tới một URL khác do Client chỉ định** khi AS lỗi. RS phải dùng endpoint được cấu hình đáng tin; việc “thử một AS bất kỳ” có thể làm lộ access token hoặc mở đường SSRF.

### 4.2. RS không có quyền hỏi AS

RFC 7662 yêu cầu introspection endpoint được bảo vệ. Một request có thể bị từ chối nếu **credentials của RS** sai, đã hết hạn hoặc RS không được phép tra cứu token.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
~~~

Đây là **ví dụ AS từ chối bên gọi introspection**, **không phải kết luận access token Client trình đã bị thu hồi**.

Một **HTTP 403** từ introspection endpoint cũng có thể biểu thị RS không có quyền tra cứu. Trong cả hai trường hợp:

- Không dùng HTTP 401/403 của **AS** làm bằng chứng rằng token inactive.
- Không âm thầm bỏ qua introspection.
- Ghi sự kiện cấu hình/xác thực phía RS, kiểm tra credential, quyền và trạng thái phân quyền tại AS.
- Không tiết lộ credential introspection trong lỗi gửi Client hoặc log.

### 4.3. Response không hợp lệ

Một phản hồi có HTTP 200 **không đủ** nếu body sai hợp đồng RFC 7662:

~~~json
{"active": "true"}
~~~

Ví dụ này **không hợp lệ** vì `active` là **chuỗi**, trong khi trường bắt buộc phải là **Boolean**.

Những ví dụ khác:

~~~text
HTTP 200 + {}
HTTP 200 + {"active": null}
HTTP 200 + {"active": 1}
HTTP 200 + body không phải JSON hợp lệ
HTTP 200 + phản hồi bị cắt ngắn
~~~

Nếu `active` thiếu hoặc sai kiểu, RS **không được ép kiểu** rồi cấp quyền. Hãy coi đây là lỗi **protocol/schema** và xử lý theo nhánh **UNVERIFIABLE**.

**Phân biệt:** Một response hợp lệ `{"active":true}` có thể **không có `scope`**, vì trường này là tùy chọn trong RFC 7662. Nếu endpoint cần scope mà AS không trả và không có hợp đồng ràng buộc khác đáng tin, RS phải **từ chối truy cập**. Đây là **thiếu dữ liệu ủy quyền**, không nhất thiết lỗi `active` không xác định.

### 4.4. Dữ liệu bị phân tán hoặc không đồng bộ

AS có thể chạy nhiều instance, dùng kho trạng thái phân tán và các replica. Một AS node đã ghi nhận thu hồi trong khi node khác chưa nhìn thấy cập nhật.

Tình huống cần phân biệt:

- **RS thực sự nhận một phản hồi `active: true` hợp lệ:** theo giao thức, RS đã nhận một lời xác nhận từ AS được tin cậy, nhưng hệ thống **có thể đang quan sát trạng thái cũ** do replication lag.
- **RS nhận hai kết quả mâu thuẫn trong cùng một khoảng ngắn:** có dấu hiệu đồng bộ yếu hoặc cấu hình định tuyến chưa phù hợp, cần giám sát và chính sách nhất quán.

Lỗi đồng bộ **không tự làm một phản hồi Boolean hợp lệ thành một loại trạng thái thứ ba**. Vấn đề ở đây là **độ mới và tính nhất quán của bằng chứng**, cần giải quyết bằng cam kết đồng bộ, chọn đọc dữ liệu có thẩm quyền, invalidate cache hoặc giảm TTL. Không nên tự “bỏ qua kết quả bất lợi” để giữ `active: true`.

## 5. Thiết kế state machine cho kết quả xác minh

Trộn `active` với lỗi hệ thống trong một biến Boolean dẫn đến lỗi nghiêm trọng. Nên dùng kiểu dữ liệu tường minh, ví dụ:

~~~text
IntrospectionOutcome =
    ACTIVE(metadata, verifiedAt, source)
  | INACTIVE(verifiedAt, source)
  | UNVERIFIABLE(reason, observedAt)

AuthorizationDecision =
    ALLOW
  | DENY_INVALID_TOKEN
  | DENY_INSUFFICIENT_SCOPE
  | DENY_BUSINESS_POLICY
  | DENY_UNVERIFIABLE
~~~

**IntrospectionOutcome** mô tả trạng thái bằng chứng của token. **AuthorizationDecision** là kết luận sau khi RS đánh giá đủ audience, scope, thời hạn và chính sách dữ liệu.

~~~mermaid
flowchart TD
    R["RS nhận request"] --> B{"Có đúng Bearer token?"}
    B -->|"Không"| N["401 + Bearer challenge"]
    B -->|"Có"| C{"Cache introspection tin cậy<br/>còn hạn trong đúng ngữ cảnh?"}
    C -->|"Có"| D["Dùng outcome trong TTL"]
    C -->|"Không"| E["Gọi introspection tại AS"]
    E --> F{"HTTP 200 + schema hợp lệ?"}
    F -->|"Có"| G{"active === true?"}
    G -->|"Không (false)"| I["INACTIVE → 401 invalid_token"]
    G -->|"Có"| H["ACTIVE → kiểm tra điều kiện RS"]
    F -->|"Không: timeout/401 AS/5xx/schema"| U["UNVERIFIABLE → không cấp quyền, ví dụ 503"]
    D --> G
    H --> J{"audience, thời hạn, scope,<br/>quyền nghiệp vụ đạt?"}
    J -->|"Không"| K["401 / 403 / 404 theo nguyên nhân"]
    J -->|"Có"| A["ALLOW"]
~~~

Đây là sơ đồ **mô hình hóa luồng**, không phải state machine bắt buộc của RFC 7662. Hành vi cache phải được cấu hình và giới hạn thời gian; `active: true` cũ chỉ được dùng khi **cache còn giá trị theo chính sách**.

### Một lưu ý về token không có trong request

Request hoàn toàn **không có access token** không phải “token state unknown”, vì chưa có token cần introspect. RS thường trả **401** kèm Bearer challenge phù hợp với RFC 6750. Nếu token được gửi sai cú pháp, RS xử lý lỗi input thay vì gọi AS.

## 6. Chính sách fail closed khi trạng thái không rõ

**Fail closed** là nguyên tắc: **nếu không xác minh được điều kiện bảo mật bắt buộc, không cấp quyền truy cập**.

Với opaque access token, điều này thường có nghĩa:

1. Nếu chưa có bằng chứng trạng thái tin cậy **và không có cache còn hạn**, RS **không thực hiện tác vụ được bảo vệ**.
2. RS trả một phản hồi lỗi phù hợp cho Client, thường là **503 Service Unavailable** khi sự cố ở AS/network, hoặc mã lỗi hệ thống tương ứng.
3. Không tự gán `active: true`, không tự bỏ qua audience/scope và không sử dụng thông tin cache quá hạn theo mặc định.
4. Ghi lại nguyên nhân kỹ thuật theo cách **không lộ token**, để nhóm vận hành xử lý.
5. Sau khi sự cố được khắc phục, yêu cầu mới được xác minh bình thường; không cần mặc định buộc toàn bộ Client đăng nhập lại.

### Fail closed không đồng nghĩa mọi lỗi đều là HTTP 401

Mã **401 invalid_token** thường thích hợp khi token đã được xác minh nhưng **không được chấp nhận**. Khi AS timeout, RS **chưa biết token có hợp lệ hay không**; trả `invalid_token` có thể làm Client xóa token, đăng nhập lại hoặc refresh không cần thiết.

Bảng lựa chọn thường gặp:

| Tình huống | Tín hiệu | Phản hồi RS thường phù hợp |
|---|---|---|
| Thiếu Bearer token | Không có credential để kiểm tra. | **401**, Bearer challenge. |
| `active: false` tin cậy | Token không hoạt động trong ngữ cảnh introspection. | **401 invalid_token**. |
| `active: true` nhưng thiếu scope | Token hợp lệ nhưng quyền chưa đủ. | **403 insufficient_scope**. |
| `active: true` nhưng sai audience | Token không dành cho RS này. | Thường **401 invalid_token**. |
| `active: true` nhưng không có quyền với dữ liệu | Không đạt chính sách nghiệp vụ. | **403** hoặc **404** theo chính sách. |
| AS timeout/5xx, response sai schema, credential RS lỗi | Không có bằng chứng xác minh tin cậy. | **503**, hoặc lỗi phụ thuộc phù hợp (có thể 502/504 tùy tầng). |

Ví dụ lỗi token inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ trạng thái **chưa thể xác minh** do AS gặp sự cố:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":"temporarily_unavailable"}
~~~

Response JSON này là **quy ước API minh họa**, không phải lỗi bắt buộc từ RFC 7662. Chỉ gửi `Retry-After` khi hệ thống có cơ sở hợp lý cho đề xuất retry; không phát con số giả như một cam kết AS chắc chắn hồi phục.

### Tính sẵn sàng và an toàn là một đánh đổi phải ghi rõ

Khi AS không hoạt động, một chính sách fail closed có thể làm các API phụ thuộc introspection không phục vụ được request mới. Đây là hệ quả thiết kế; **không thể đảm bảo vừa thu hồi token lập tức vừa phục vụ vô điều kiện bằng dữ liệu cũ**.

Một số hệ thống chấp nhận dùng kết quả xác minh cũ quá TTL trong sự cố để duy trì hoạt động. Đây là **ngoại lệ cần phê duyệt rủi ro**, không phải mặc định an toàn, bởi token có thể đã bị AS thu hồi trong thời gian RS mất kết nối.

Nếu có ngoại lệ, tối thiểu phải xác định:

- Endpoint/tác vụ nào được phép và endpoint nào **không bao giờ** được dùng stale cache.
- **Thời gian stale tối đa**, phạm vi Client/tenant và mức độ quyền.
- Điều kiện buộc ngắt ngoại lệ như phát hiện credential bị lộ, sự cố thu hồi diện rộng hoặc thay đổi chính sách.
- Cơ chế kiểm toán, cảnh báo, tự ngừng và xác minh sau sự cố.
- Cách chứng minh rủi ro chấp nhận token đã bị thu hồi là phù hợp yêu cầu sản phẩm.

**Không dùng stale cache không giới hạn** chỉ vì gọi nó là “graceful degradation”.

## 7. Cache introspection làm trạng thái “không rõ” phức tạp hơn

Một RS có thể cache kết quả introspection để giảm tải và độ trễ. Nhưng cần phân biệt:

- **Cache còn hạn:** dữ liệu trước đó vẫn được chấp nhận theo một chính sách bảo mật có TTL hữu hạn.
- **Cache quá hạn:** dữ liệu có thể không còn phản ánh trạng thái AS; **không đủ làm bằng chứng hiện tại** theo chính sách bình thường.
- **Cache không có dữ liệu:** RS buộc phải hỏi AS hoặc từ chối nếu không hỏi được.

### Ví dụ dòng thời gian

Giả sử token hết hạn lúc **10:20:00**, RS cache `active: true` trong **30 giây**:

| Thời điểm | Trạng thái AS | Điều RS biết |
|---|---|---|
| **10:00:00** | Token active. | RS hỏi AS, cache `active: true` đến 10:00:30. |
| **10:00:10** | Token bị thu hồi. | RS có thể chưa biết; cache vẫn được xem là còn hạn. |
| **10:00:15** | Token đã inactive ở AS. | RS vẫn có thể chấp nhận token trong giới hạn TTL/phân quyền. |
| **10:00:30** | Token vẫn inactive. | Cache RS hết hạn, RS cần introspect lại. |
| **10:00:31** | AS mất kết nối với RS. | RS **không có kết quả còn hạn**; trạng thái ở RS là UNVERIFIABLE. |
| **10:00:32** | AS đang không thể trả kết quả. | RS **fail closed**, không mặc định dùng cache `active: true` cũ. |

**Hai loại độ trễ khác nhau:**

1. **Độ trễ nhận biết thu hồi:** RS có thể chấp nhận token trong cửa sổ cache còn hạn dù AS đã thu hồi.
2. **Độ trễ khôi phục dịch vụ:** khi AS lỗi và cache hết hạn, RS phải chặn request cho đến khi xác minh lại được (trừ ngoại lệ rủi ro đã phê duyệt).

Vì vậy, cache giúp tăng khả năng sẵn sàng **trong TTL được phê duyệt**, nhưng không loại bỏ hoàn toàn phụ thuộc vào AS.

### Giới hạn TTL

Nếu introspection response có trường `exp` tin cậy:

~~~text
secondsUntilExpiry = max(0, exp - currentTimeSeconds)
positiveCacheTTL   = min(configuredMaxTTL, secondsUntilExpiry)
~~~

- **Không cache `active: true` qua thời điểm hết hạn token**.
- Nếu AS không trả `exp`, đặt TTL hữu hạn theo hợp đồng AS/RS; không suy ra token sống vô hạn.
- Nếu có policy giới hạn tuổi token, phải áp dụng giới hạn đó ở request, không cho cache kéo dài vượt policy.
- Khóa cache phải gắn với **AS/issuer, RS, tenant và ngữ cảnh xác thực introspection** nếu metadata có thể khác nhau tùy bên hỏi.
- Khi RS thay đổi policy scope/audience, không dùng lại một quyết định `allow=true` đã cache theo policy cũ.
- Không ghi **Bearer token thô** vào log, metric hoặc cache key công khai.
- Với hệ thống đa instance, đo **RS có cache sống lâu nhất** và cả cache ở API gateway.

### Có nên cache `active: false`?

**Có thể**, với TTL ngắn và chính sách rõ ràng. Cache negative giúp giảm những lần introspection lặp lại cho token không hoạt động. Tuy nhiên, lưu kết quả quá lâu có thể khiến Client bị từ chối không cần thiết khi trạng thái/khả năng tra cứu thay đổi hoặc cache sai ngữ cảnh.

**Tuyệt đối không cache** timeout, HTTP 401 của AS, 5xx hoặc response sai schema **như thể đó là `active: false`**, vì sẽ làm lẫn lỗi dịch vụ với kết luận có thẩm quyền về token.

## 8. Quản lý retry, timeout và circuit breaker

Một lỗi introspection có thể gây bão retry: hàng nghìn request API tới RS, mỗi request lại gọi AS nhiều lần, khiến AS đã quá tải càng quá tải.

Thiết kế resilience cần gồm:

### 8.1. Timeout và deadline

- Dùng **timeout kết nối và thời gian chờ phản hồi hữu hạn**.
- Giới hạn bởi **deadline của API request**; không kéo dài vô hạn khiến thread/worker bị giữ.
- Chọn timeout phù hợp với độ trễ mạng và ngân sách latency của hệ thống.
- Nếu hết deadline, **không tự cho qua**; trả lỗi phụ thuộc.

### 8.2. Retry có kiểm soát

Introspection là truy vấn, nhưng được truyền bằng HTTP POST. Có thể thiết kế retry **có giới hạn** cho lỗi tạm thời phù hợp, song phải xét khả năng AS quá tải, timeout và điều kiện idempotency theo triển khai.

Các quy tắc nên áp dụng:

1. Chỉ retry **loại lỗi có khả năng phục hồi**, ví dụ timeout ngắn hoặc 503 tạm thời, theo chính sách.
2. Dùng **backoff** và **jitter**; không để mọi RS retry đồng loạt.
3. Không retry vô hạn hoặc nhân số request lên quá nhiều lần.
4. Không tự retry 401 do credential introspection sai như một lỗi token có thể tự hết.
5. Không gửi token đến endpoint khác chưa được cấu hình chỉ để “thử vận may”.

### 8.3. Circuit breaker và bulkhead

Một **circuit breaker** có thể tạm ngừng gọi AS khi lỗi vượt ngưỡng, ngăn bão request và giúp bảo vệ tài nguyên RS. Nhưng **circuit mở không có nghĩa token hợp lệ**: request mới không có cache hợp lệ vẫn phải đi nhánh **UNVERIFIABLE**.

**Bulkhead/concurrency limit** giúp một AS chậm không chiếm hết thread hoặc connection của RS, đồng thời đảm bảo những endpoint khác không phụ thuộc introspection có thể tiếp tục hoạt động.

### 8.4. Gộp truy vấn cùng token

Nếu nhiều request đồng thời cần introspection một token tại cùng RS, có thể dùng **single-flight** để chỉ một request hỏi AS và những request khác chia sẻ kết quả sau khi kiểm tra ngữ cảnh tin cậy. Cần giới hạn kích thước hàng chờ và đảm bảo **không trộn token/tenant/issuer/audience** trong khóa.

Không để cơ chế single-flight biến lỗi tạm thời thành một kết luận inactive được cache lâu dài.

## 9. Mã giả minh họa cho kết quả trạng thái tường minh

Một cách xây dựng middleware là tách **kết quả xác minh token** khỏi **quyết định phân quyền**.

~~~text
enum IntrospectionStatus {
    ACTIVE,
    INACTIVE,
    UNVERIFIABLE
}

resolveTokenState(token, context):
    // Chỉ dùng cache đã được AS xác minh, chưa hết TTL và đúng context.
    cached = introspectionCache.getValid(token, context)
    if cached exists:
        return cached.outcome

    try:
        response = postToConfiguredIntrospectionEndpoint(
            token = token,
            authenticatedRS = serverSideRSIdentity,
            tlsVerification = enabled,
            timeout = finiteTimeout
        )

        if response.httpStatus != 200:
            return UNVERIFIABLE(reason = classifyHttpFailure(response))

        data = parseJsonWithSizeLimit(response.body)

        if data.active is exactly true:
            outcome = ACTIVE(metadata = data)
            introspectionCache.storePositiveWithBoundedTTL(
                token, context, outcome, data.exp
            )
            return outcome

        if data.active is exactly false:
            outcome = INACTIVE
            introspectionCache.storeNegativeWithShortTTL(
                token, context, outcome
            )
            return outcome

        return UNVERIFIABLE(reason = "invalid_active_schema")

    catch timeout, tls_error, network_error, invalid_json:
        return UNVERIFIABLE(reason = "introspection_dependency_failure")


authorizeApiRequest(request):
    token = extractExactlyOneBearerToken(request)
    if token is missing:
        return 401 Unauthorized
    if token syntax is invalid:
        return 400 invalid_request

    outcome = resolveTokenState(token, configuredTrustedContext)

    if outcome.status == UNVERIFIABLE:
        recordOperationalErrorWithoutToken(outcome.reason)
        return 503 Service Unavailable

    if outcome.status == INACTIVE:
        return 401 with Bearer error = "invalid_token"

    // Đến đây chỉ có ACTIVE từ nguồn được xác minh.
    if not tokenTimeConstraintsValid(outcome.metadata):
        return 401 with Bearer error = "invalid_token"
    if not trustedAudienceMatches(outcome.metadata, "orders-api"):
        return 401 with Bearer error = "invalid_token"
    if not hasRequiredScope(outcome.metadata.scope, "orders:read"):
        return 403 with Bearer error = "insufficient_scope"
    if not principalMayReadOrder(outcome.metadata, request.orderId):
        return 403 Forbidden

    return continueProcessing()
~~~

Đây là **mã giả**, không phải API production. Cần triển khai thêm: validate Content-Type/schema, chính sách khi metadata thiếu, `nbf`, issuer, ràng buộc bên gửi nếu có, giới hạn kích thước response, bảo vệ log, thời hạn cache, cơ chế đồng bộ nhiều AS/RS và kiểm tra danh tính/tenant theo chính sách.

**Lưu ý thiết kế:** Không coi `data.active` là đúng chỉ vì nó có giá trị “truthy”. Phải kiểm tra **Boolean `true` chính xác**; chuỗi `"true"` và số `1` là dữ liệu sai schema, không đủ cấp quyền.

## 10. Thời hạn, scope và audience vẫn quan trọng khi trạng thái đã rõ

Một response introspection có `active: true` **không đồng nghĩa được phép truy cập mọi API**.

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Dù trạng thái ACTIVE, RS phải kiểm tra:

| Kiểm tra | Câu hỏi | Hành động nếu không đạt |
|---|---|---|
| **Audience** | Token có dành cho `orders-api` không? | Từ chối token cho RS hiện tại. |
| **Scope** | Endpoint có quyền `orders:read` không? | Thường 403 insufficient_scope. |
| **Thời hạn** | Token đã hết hạn hoặc chưa được dùng theo `nbf` không? | Từ chối token. |
| **Quyền nghiệp vụ** | user-42 có được đọc đơn hàng 123 không? | 403/404 theo chính sách dữ liệu. |
| **Binding** | Token có yêu cầu mTLS/DPoP hoặc ràng buộc bên gửi khác không? | Xác minh ràng buộc; không bỏ qua khi token active. |
| **Chính sách tenant/phiên** | Client thuộc đúng tenant và chưa bị khóa quyền theo chính sách RS không? | Từ chối khi không đạt. |

Đối với **scope và audience** là metadata tùy chọn của RFC 7662, nếu một endpoint bắt buộc cần chúng mà AS **không trả**, RS phải có ràng buộc tin cậy đã được thiết kế trước **hoặc từ chối truy cập**. Không suy ra trường vắng mặt là quyền không giới hạn.

Một tình huống khác: AS trả `active: true`, nhưng response không có `scope` vì RS chưa được phép thấy metadata. Khi đó không nhất thiết trạng thái token **unknown**; **khả năng cấp quyền chưa đủ thông tin**. Phân loại chính xác giúp xác định cần sửa cấu hình AS/RS hay policy API.

## 11. Trạng thái không rõ khi token bị thu hồi

Theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009), một thành phần được phép có thể yêu cầu AS thu hồi token. Sau đó, AS cần phản ánh trạng thái mới qua cơ chế xác minh đã triển khai, ví dụ introspection trả `active: false`.

Nhưng thực tế có thể có:

- **AS ghi nhận thu hồi** lúc 10:00:05.
- **RS đã cache `active: true`** lúc 10:00:00, còn hạn đến 10:00:30.
- **Mạng RS → AS lỗi** lúc 10:00:30, khi cache vừa hết hạn.

Lúc 10:00:10, RS có thể vẫn chấp nhận token theo chính sách cache cho phép, dù AS đã thu hồi. Lúc 10:00:31, RS không thể hỏi lại: **trạng thái hiện tại không xác minh được**, không phải “chắc chắn đã active”.

### Công thức trực giác về độ trễ thu hồi

Trong một thiết kế dùng cache TTL hữu hạn, độ trễ để RS nhận biết thu hồi có thể chịu ảnh hưởng từ:

~~~text
revocationVisibilityDelay ≈
    AS_statePropagationDelay
  + remainingAuthorizedCacheLifetime
  + revalidationOrDeliveryDelay
  + anyOtherPolicyOrGatewayDelay
~~~

Đây là **khung phân tích theo đường đi có thể nối tiếp**, không phải phương trình chuẩn hay cam kết thời gian. Một số độ trễ xảy ra song song, một số nối tiếp; nếu AS/RS lỗi hoặc dùng cache stale, độ trễ có thể vượt giới hạn kỳ vọng. Muốn có SLO thu hồi, phải đo trường hợp xấu nhất theo kiến trúc thực.

**Token vừa bị thu hồi không thể được xem là “đã bị RS chặn trên mọi node” chỉ vì API revocation trả HTTP 200**. Cần kiểm chứng cache, replica, các tầng gateway và thời điểm kiểm tra lại của mọi RS.

### Lựa chọn kiến trúc theo mức độ nhạy cảm

| Yêu cầu | Cách cân nhắc | Đánh đổi |
|---|---|---|
| Thu hồi nhanh cho thao tác chuyển tiền | Introspection sát thời điểm thao tác, TTL cực ngắn, kiểm tra trạng thái bổ sung hoặc ràng buộc phiên. | Chi phí mạng và phụ thuộc AS cao hơn. |
| API đọc ít nhạy cảm, cần hiệu suất | TTL cache ngắn có giới hạn và theo `exp`. | Có cửa sổ nhận biết thu hồi chậm đã được chấp nhận. |
| Cần tiếp tục hoạt động khi AS đứt mạng | Thiết kế nguồn xác minh tin cậy khác, token ngắn hạn hoặc ngoại lệ cache sau đánh giá rủi ro. | Khó đồng thời đảm bảo thu hồi nhanh và sẵn sàng cao. |
| Nhiều vùng địa lý | AS consistency phù hợp, invalidation, đo TTL của RS chậm nhất. | Độ phức tạp phân tán và chi phí vận hành lớn. |

## 12. So sánh với JWT xác minh cục bộ

**Opaque** và **JWT** khác nhau về cách RS lấy bằng chứng xác minh, chứ không làm biến mất yêu cầu kiểm tra quyền.

| Tiêu chí | Opaque token + introspection | JWT có chữ ký + xác minh cục bộ |
|---|---|---|
| Bằng chứng hiệu lực phổ biến | AS trả `active` và metadata qua kênh được bảo vệ. | RS kiểm tra chữ ký, issuer, audience, `exp`, `nbf` và các claim phù hợp. |
| Khi AS bị mất kết nối | Nếu không có cache còn hạn, RS không thể introspect, trạng thái thành **UNVERIFIABLE**. | RS có thể xác minh bằng khóa tin cậy đã có và claim còn hợp lệ, **nếu chính sách không bắt buộc kiểm tra trạng thái online**. |
| Nhận biết thu hồi trước hạn | Khi introspection thấy thay đổi hoặc cache bị invalidated. | Không tự nhận biết chỉ từ chữ ký; cần denylist, trạng thái phiên, introspection hoặc sự kiện. |
| Nguy cơ nhận trạng thái cũ | Cache introspection, AS replica chưa đồng bộ. | Dữ liệu trạng thái bổ sung/JWKS/denylist có thể cũ; token chưa hết hạn vẫn được chấp nhận theo chính sách. |
| Phân quyền | Vẫn cần scope, audience và quyền nghiệp vụ. | Vẫn cần scope, audience và quyền nghiệp vụ. |

**JWT cũng có thể được introspect** nếu AS hỗ trợ. Nếu RS bắt buộc kiểm tra thu hồi online cho JWT, mất kết nối tới hệ thống trạng thái có thể tạo tình huống **không xác minh được** tương tự opaque token.

Ngược lại, một opaque token có thể được xác minh qua một **kho trạng thái nội bộ đáng tin** thay cho HTTP introspection. Quan trọng không phải tên công nghệ mà là **RS có hay không có bằng chứng đáng tin ở thời điểm quyết định**.

## 13. Client nên phản ứng thế nào khi RS không biết trạng thái?

Client chỉ thấy HTTP response của RS; nó **không nên tự suy đoán token đã hết hạn hoặc bị thu hồi** khi RS trả lỗi phụ thuộc.

| Phản hồi RS | Cách hiểu phù hợp | Hành vi Client |
|---|---|---|
| **401 invalid_token** | Token không được RS chấp nhận. | Ngừng dùng token đó; thử xin token mới nếu được phép, giới hạn retry. |
| **403 insufficient_scope** | Token có thể hợp lệ nhưng không có quyền endpoint. | Xin thêm quyền qua luồng được phép; refresh cùng scope không tự tạo quyền mới. |
| **403/404 nghiệp vụ** | Không có quyền với đối tượng cụ thể. | Tôn trọng từ chối; không đổi ID để dò dữ liệu. |
| **503** do xác minh không khả dụng | Hệ thống RS/AS gặp vấn đề tạm thời; **chưa kết luận token sai**. | Retry có backoff khi an toàn; tránh refresh/login hàng loạt. |

**Request không idempotent cần chú ý:** khi Client nhận lỗi network/timeout, đôi khi không biết thao tác đã được thực hiện hay chưa. Không phát lại thao tác tạo thanh toán, đặt hàng hay thay đổi trạng thái nếu không có idempotency key hoặc cơ chế chống lặp đã được thiết kế.

Nếu API trả 503 **trước khi xử lý nghiệp vụ vì introspection thất bại**, request chưa được phép tiếp tục; nhưng Client không nên suy luận mọi lỗi 503 ở các tầng khác đều bảo đảm chưa có tác dụng phụ.

### Tránh bão xin token mới

Khi AS có sự cố, hàng nghìn Client cùng nhận 503 có thể nhầm thành lỗi access token và đồng loạt gọi token endpoint. Điều này làm AS tắc nghẽn thêm. Nên phân biệt **401 token invalid** và **503 verifier unavailable**, giới hạn retry, backoff và thông báo lỗi phù hợp.

## 14. Quan sát vận hành và runbook

Trạng thái không rõ cần được quan sát như một **sự cố bảo mật/độ sẵn sàng của dịch vụ xác minh**, không chỉ là lỗi HTTP chung.

### 14.1. Những chỉ số cần thu thập

| Nhóm chỉ số | Ví dụ | Mục đích |
|---|---|---|
| **Outcome introspection** | ACTIVE, INACTIVE, UNVERIFIABLE. | Tách token bị từ chối thật với lỗi không xác minh được. |
| **Mã lỗi hạ tầng** | timeout, DNS/TLS failure, 401 RS auth, 429, 5xx, invalid JSON. | Xác định nguồn sự cố. |
| **Latency** | p50/p95/p99 thời gian introspection. | Phát hiện AS chậm trước khi request timeout. |
| **Cache** | Hit, miss, positive/negative TTL, stale bị từ chối. | Đánh giá hiệu năng và cửa sổ thu hồi. |
| **Quyền** | insufficient_scope, wrong_audience, business_denied. | Không nhầm lỗi chính sách với lỗi token. |
| **Thu hồi** | Độ trễ AS ghi nhận → mọi RS ngừng chấp nhận. | Đo yêu cầu bảo mật/SLO. |
| **Đa vùng** | Chênh lệch outcome giữa AS/RS instance, replication lag. | Phát hiện trạng thái quan sát không nhất quán. |

**Không ghi Bearer token, refresh token, client secret hoặc credential introspection dạng rõ** vào log/trace/metric. Có thể log request ID, issuer logic, Client ID được phép, route, error category, độ trễ và một mã tương quan không tiết lộ credential.

### 14.2. Runbook theo nhóm nguyên nhân

1. **Xác định phạm vi:** chỉ một RS, một tenant, một vùng hay toàn hệ thống? Phân biệt tăng 401 do token inactive với tăng 503 do AS lỗi.
2. **Kiểm tra kết nối RS–AS:** endpoint được cấu hình đúng chưa, DNS/TLS/chứng chỉ/CA còn hợp lệ không?
3. **Kiểm tra xác thực introspection:** credential RS đã hết hạn, bị rotate hoặc AS thay đổi quyền chưa? Không thử lộ secret qua log.
4. **Kiểm tra sức khỏe AS:** latency, 429/5xx, kết nối DB, số worker, rate limits và replica lag.
5. **Kiểm tra cache:** TTL, hit/miss, cache quá hạn, bão single-flight, chính sách invalidate và kết quả trên nhiều instance.
6. **Áp dụng biện pháp giảm tải an toàn:** rate limit, connection pooling, circuit breaker; không bật bỏ qua token validation vì áp lực vận hành.
7. **Khôi phục và xác minh:** kiểm thử token active hợp lệ, token revoked/expired, scope sai và AS timeout; xác nhận hệ thống không cấp quyền trong nhánh UNVERIFIABLE.
8. **Tổng kết sự cố:** đo tổng thời gian ảnh hưởng, số request bị từ chối do không xác minh được, rủi ro stale cache nếu có và hành động phòng ngừa.

Nếu phải mở chế độ ngoại lệ cho phép stale cache, ghi nhận người phê duyệt, phạm vi, thời gian hết hạn, monitoring và quy trình tự tắt. Không để ngoại lệ tồn tại vĩnh viễn sau sự cố.

## 15. Tình huống thực hành: orders-api khi AS gặp sự cố

### Bối cảnh

Hệ thống gồm:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Endpoint:** `GET /orders/123`, đòi hỏi `orders:read`.
- **Audience:** `orders-api`.
- **Phân quyền nghiệp vụ:** user-42 chỉ được đọc đơn của mình.
- **Cache introspection:** TTL tối đa **20 giây**, không vượt quá `exp`.

### Ba request liên tiếp

**Request A — AS phản hồi active:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"scope":"orders:read","aud":["orders-api"],"sub":"user-42","exp":1893456000}
~~~

RS đã có bằng chứng token active. Nếu audience, scope, hạn và quyền đơn hàng đều đạt, request được phục vụ.

**Request B — AS phản hồi inactive:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
~~~

Đây là **kết luận có thẩm quyền**, không phải lỗi AS: RS từ chối token, thường bằng **401 invalid_token**.

**Request C — AS lỗi:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"service_unavailable"}
~~~

Đây là response **ví dụ của introspection endpoint/hạ tầng**. Nó **không mang kết luận `active`**. Nếu RS không có cache đã xác minh còn hạn, nó phải **không cấp quyền** và có thể trả 503 cho Client.

### Bài toán thời gian

Tại 09:00:00, RS introspect token và nhận active. Cache hết hạn lúc 09:00:20. Tại 09:00:05, AS ghi nhận token bị thu hồi. Đến 09:00:22, AS gặp lỗi nên RS không thể xác minh lại.

- **09:00:10:** RS có thể vẫn chấp nhận trong TTL cache đã phê duyệt, dù token thật đã bị thu hồi.
- **09:00:22:** RS **không được cho qua bằng cache hết hạn**, trừ một chính sách stale có phê duyệt riêng.
- **09:00:30:** Nếu AS phục hồi và trả `active: false`, RS từ chối token bằng nhánh INACTIVE; nhánh trước đó UNVERIFIABLE không có nghĩa token đã được xác nhận inactive.
- **Sau khi AS ổn định:** Client có token hợp lệ khác có thể gọi lại; không cần đăng xuất hàng loạt chỉ vì trước đó RS trả 503.

### Ma trận kiểm thử

| Tình huống | Trạng thái ở RS | Kết quả mong đợi |
|---|---|---|
| HTTP 200, `active: true`, đúng scope/audience, đủ quyền dữ liệu | ACTIVE | Cho phép request. |
| HTTP 200, `active: false` | INACTIVE | 401 invalid_token. |
| HTTP 200, `active: "false"` (chuỗi) | UNVERIFIABLE | Không cấp quyền; lỗi schema. |
| HTTP 200, thiếu `active` | UNVERIFIABLE | Không cấp quyền; lỗi protocol. |
| HTTP 401 từ AS do credential RS sai | UNVERIFIABLE | Không cấp quyền; cảnh báo cấu hình. |
| HTTP 403 từ AS do RS chưa được ủy quyền introspect | UNVERIFIABLE | Không cấp quyền; lỗi phân quyền RS–AS. |
| HTTP 429 từ AS | UNVERIFIABLE nếu không có cache hợp lệ | Không cấp quyền; backoff, giới hạn retry. |
| AS timeout/TLS lỗi, không có cache còn hạn | UNVERIFIABLE | Có thể trả 503. |
| AS lỗi nhưng cache `active:true` còn hạn, đúng ngữ cảnh | ACTIVE theo cache được phê duyệt | Tiếp tục kiểm tra scope/audience/quyền, không vượt TTL. |
| Cache hết hạn, AS vẫn lỗi | UNVERIFIABLE | Fail closed, không dùng cache quá hạn. |
| AS vừa thu hồi, cache còn hạn | ACTIVE cũ tại RS, có rủi ro chậm nhận biết | Chấp nhận tối đa theo TTL được phê duyệt; đo SLO thu hồi. |
| AS trả `active:true` nhưng scope thiếu | ACTIVE nhưng không đủ quyền/metadata | Từ chối endpoint yêu cầu scope. |
| AS trả `active:true` nhưng sai audience | ACTIVE nhưng sai RS | Từ chối request. |
| AS trả `active:true`, đúng scope nhưng user không sở hữu đơn | ACTIVE nhưng không đủ quyền dữ liệu | 403/404 theo chính sách. |
| RS dùng Client header tự khai `X-Token-Active:true` | Không tin cậy | Không dùng để xác minh. |
| Gateway/RS nhận hai Authorization header mâu thuẫn | Input không đáng tin | Từ chối request mơ hồ; không thử từng credential. |
| AS nhiều replica trả kết quả trạng thái khác nhau | Dấu hiệu không nhất quán | Giám sát, điều tra consistency; không mặc định chọn active. |

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hiểu đúng |
|---|---|
| “Không rõ trạng thái” là AS đã trả `active:false`. | **Sai.** `active:false` là kết quả introspection có thẩm quyền; nguyên nhân có thể không được tiết lộ. |
| “AS trả HTTP 401 nghĩa là token của Client bị thu hồi.” | Có thể credential **của RS dùng introspection** sai; đó là lỗi xác minh. |
| “Nếu AS timeout thì token chắc còn active vì Client có expires_in.” | Thời hạn Client biết không chứng minh token chưa bị thu hồi. |
| “Fail closed nghĩa là luôn trả 401.” | Không cấp quyền là nguyên tắc; **503** có thể phù hợp hơn cho lỗi phụ thuộc. |
| “Cache active càng lâu thì API càng an toàn.” | TTL dài làm chậm nhận biết thu hồi và giảm scope đã bị gỡ. |
| “HTTP 200 của AS nghĩa là active.” | Phải đọc `active` đúng kiểu Boolean; HTTP 200 có thể đi cùng inactive. |
| “Đang có dữ liệu cache nhưng quá hạn vẫn là xác minh thành công.” | Chỉ khi có **ngoại lệ stale cache được phê duyệt**; mặc định không đủ tin cậy. |
| “Token active là đủ quyền mọi API.” | Cần audience, scope, thời hạn, binding và quyền đối tượng. |
| “Đổi sang JWT sẽ giải quyết mọi lỗi thu hồi.” | JWT xác minh cục bộ giảm phụ thuộc AS nhưng không tự biết thu hồi trước hạn. |
| “Circuit breaker mở thì nên tự cho qua request.” | Circuit breaker giúp bảo vệ dịch vụ, **không cấp quyền** khi thiếu bằng chứng. |
| “Lỗi schema có thể ép kiểu `active` cho tiện.” | Sai schema phải bị từ chối; không để truthy string trở thành quyền truy cập. |
| “Chỉ cần log token để debug cho dễ.” | Bearer token là credential; log nguyên văn có thể làm lộ quyền truy cập. |

## 17. Câu hỏi tự kiểm tra

1. Hãy phân biệt **ACTIVE**, **INACTIVE** và **UNVERIFIABLE** theo góc nhìn Resource Server khi xác minh opaque access token.
2. Nếu AS trả **HTTP 200 + `{"active":false}`**, vì sao đây **không phải** trạng thái unknown?
3. Nếu introspection trả **HTTP 401 do credential RS sai**, vì sao không thể kết luận token của Client đã bị thu hồi?
4. Trong trường hợp AS timeout, tại sao RS không được mặc định `active:true` dù Client cho biết token chưa hết `expires_in`?
5. Khi AS không khả dụng, khác nhau thế nào giữa **cache còn TTL** và **cache đã hết TTL**?
6. Vì sao **fail closed** có thể dùng mã 503 thay vì 401 khi không xác minh được?
7. Một token được RS xác minh active nhưng có audience của API khác. Lỗi này khác UNVERIFIABLE thế nào?
8. Token được RS cache active trong 60 giây, AS thu hồi 1 giây sau đó. Hãy phân tích độ trễ nhận biết thu hồi và rủi ro khi AS tiếp tục lỗi sau khi cache hết hạn.
9. Circuit breaker và retry jitter giúp gì cho AS? Chúng có tự làm token hợp lệ không?
10. Nếu hai AS replica trả `active:true` và `active:false` cho cùng token sau thu hồi, nhóm kỹ thuật nên điều tra những nguyên nhân gì?
11. Vì sao Client nhận 503 không nên lập tức tạo hàng loạt yêu cầu refresh token/đăng nhập?
12. Hãy viết bộ kiểm thử với tối thiểu các nhánh: active, inactive, timeout, 401-AS, malformed JSON, stale cache, thiếu scope, sai audience.
13. Một API chuyển tiền yêu cầu thu hồi token trong tối đa 5 giây. Những yếu tố nào phải đo ngoài TTL cache?
14. Vì sao người vận hành không được bật “bỏ qua xác minh token khi AS lỗi” như cách khắc phục nhanh trên production?

**Ghi nhớ:** **Trạng thái không rõ** là khi Resource Server **chưa có bằng chứng tin cậy** về hiệu lực opaque access token, ví dụ do introspection timeout, AS trả lỗi hoặc response sai schema. Nó **khác** với một câu trả lời **`active:false`** hợp lệ và khác với token active nhưng thiếu scope. Mặc định an toàn là **không cấp quyền khi không xác minh được**, bảo vệ thời hạn cache, trả lỗi phụ thuộc có ngữ nghĩa rõ ràng và thiết kế resilience/giám sát để khôi phục khả năng xác minh mà không mở đường sử dụng token đã bị thu hồi.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
