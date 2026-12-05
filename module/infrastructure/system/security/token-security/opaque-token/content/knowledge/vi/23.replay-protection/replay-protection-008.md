# Vô hiệu token nghi ngờ: phát hiện replay và chặn truy cập an toàn với opaque access token

Một access token có thể **chưa hết hạn**, còn đủ `scope`, đúng `audience`, nhưng hệ thống phát hiện dấu hiệu nó đang được dùng bởi một bên **không được ủy quyền**. Ví dụ: một access token xuất hiện trong log công khai; một refresh token đã được thay thế bị sử dụng lại; hoặc nhiều request mang cùng DPoP proof đi tới API trong thời gian ngắn. Câu hỏi quan trọng không chỉ là “có dấu hiệu đáng ngờ không?”, mà còn là **khi nào phải vô hiệu token, vô hiệu ở đâu, vô hiệu đến phạm vi nào và làm sao bảo đảm Resource Server thực sự từ chối nó**.

Bài học **“Vô hiệu token nghi ngờ”** thuộc chương **Replay protection**, trong mô-đun **opaque access token của OAuth 2.0**. Trọng tâm là phát hiện dấu hiệu token bị lộ hoặc bị replay, phân loại mức độ tin cậy của tín hiệu, quyết định **tạm chặn, thu hồi hay yêu cầu cấp lại**, phối hợp **Authorization Server (AS)** với **Resource Server (RS)**, quản lý **Token Introspection (RFC 7662)**, **Token Revocation (RFC 7009)**, cache, vòng đời refresh token, sender-constrained token và xử lý sự cố trên nhiều replica.

**Điểm cốt lõi:** Vô hiệu hóa token là một **quyết định bảo mật có thẩm quyền**, không chỉ là xóa token trong browser, đánh dấu cảnh báo trong log hay trả HTTP 401 một lần. Với opaque token, AS có thể làm token trở thành `active: false`; nhưng RS sử dụng cache `active: true` vẫn có thể chấp nhận token cũ cho tới khi nhận được trạng thái mới hoặc bị chặn bởi cơ chế nội bộ đáng tin.

## 1. Replay là gì, và thế nào là “token nghi ngờ”?

Trong ngữ cảnh OAuth, **replay attack** là việc một bên sử dụng lại credential hoặc bằng chứng xác thực đã bị thu thập để thực hiện request mà bên phát hành không dự định cho phép.

Tuy nhiên, **cùng một Bearer access token xuất hiện trên nhiều request KHÔNG tự chứng minh replay attack**. Một access token thông thường được thiết kế để client hợp lệ dùng nhiều lần trong thời hạn của nó:

```text
10:00:00  Browser/BFF gửi token T tới GET /orders
10:00:02  Cùng client gửi token T tới GET /orders/123
10:00:05  Cùng client gửi token T tới GET /profile
```

Đây có thể là **sử dụng hợp lệ** nếu token đúng audience, scope và resource policy. Không được thu hồi token chỉ vì “nhìn thấy token lần thứ hai”.

Các tín hiệu đáng nghi có độ tin cậy khác nhau:

| Tín hiệu | Ý nghĩa có thể có | Độ chắc chắn |
| --- | --- | --- |
| Access token thật được tìm thấy trong kho log hoặc repository công khai | Credential đã bị phơi bày; cần xử lý như sự cố | Cao nếu đã xác minh đó là token thật |
| Refresh token đã bị thay thế được gửi lại sau khi AS ghi nhận rotation | Có thể là reuse do đánh cắp, nhưng cũng có thể là race/network retry | Mạnh, cần xét concurrency và AS policy |
| Cùng DPoP proof `jti` bị trình lại ngoài chính sách cho phép | Dấu hiệu replay proof hoặc lỗi client | Mạnh khi khóa/ngữ cảnh/timestamp được xác minh |
| Token được dùng qua những mạng có tính chất khác nhau trong thời gian ngắn | Proxy/VPN, di chuyển, workload phân tán hoặc bị đánh cắp | Chỉ là heuristic |
| Request với token có audience sai hoặc bị chặn ở nhiều RS | Lỗi client, quét token hoặc replay chéo API | Cần tương quan thêm |
| Client dùng token sau logout hoặc sau khi AS đã revoke | Client còn cache cũ, race, hoặc attacker giữ bản sao | Cần đánh giá nguồn |
| Bất thường tần suất request hoặc endpoint nhạy cảm | Tự động hóa hợp lệ, lạm dụng hoặc bot | Chưa đủ kết luận riêng lẻ |
| Token có `scope` cao được dùng từ môi trường chưa từng thấy | Có thể là công việc quản trị hợp lệ hoặc sự cố | Cần xác minh chủ thể và ngữ cảnh |

**Nghi ngờ** là đánh giá rủi ro; **revoke** là thay đổi trạng thái quyền sử dụng. Hai khái niệm cần có ranh giới rõ để tránh tự động vô hiệu hóa nhầm token của người dùng hợp lệ.

### 1.1. Phân biệt token theft, token replay và request replay

- **Token theft**: kẻ tấn công lấy được chuỗi Bearer token, có thể dùng hoặc chưa dùng.
- **Token replay**: token/proof đã bị thu thập được trình lại trái phép.
- **Request replay**: một HTTP request nghiệp vụ được gửi lại; có thể gây trùng thao tác, ngay cả khi token hợp lệ.
- **Refresh-token reuse**: một refresh token đã bị rotation hoặc vô hiệu hóa được sử dụng lại.
- **DPoP proof replay**: bằng chứng ký DPoP có `jti`/ngữ cảnh request bị tái sử dụng trái quy tắc.

**Idempotency key** chống lặp thao tác nghiệp vụ **không thay thế** access-token validation. Ngược lại, thu hồi token không thể hoàn tác một giao dịch đã được thực hiện trước khi thu hồi.

## 2. Vai trò của các thành phần trong hệ thống

| Thành phần | Trách nhiệm chính | Giới hạn cần nhớ |
| --- | --- | --- |
| **Client / BFF / SPA** | Giữ và trình token theo grant, phản ứng khi token bị từ chối | Không tự quyết định token đã bị revoke ở AS |
| **Authorization Server (AS)** | Quản lý token/grant state, phát hành, thu hồi, introspection | Không mặc định biết toàn bộ hành vi trên từng bản ghi của RS |
| **Resource Server (RS)** | Xác minh token, audience, scope, quyền dữ liệu và ghi tín hiệu rủi ro | Không nên tin dấu hiệu nghi ngờ từ request chưa xác thực |
| **API gateway** | Kiểm soát đầu vào, có thể xác minh token và chặn theo policy | Phải ngăn bypass và header giả |
| **Risk/Detection service** | Tương quan tín hiệu, áp rule, gửi quyết định/sự kiện có thẩm quyền | Heuristic không phải bằng chứng mật mã |
| **Token/session store** | Lưu trạng thái active/revoked, version, tenant và mối quan hệ grant | Phải tránh race và stale replication |
| **Cache introspection** | Giảm số lần RS gọi AS | `active: true` đã cache có thể trở nên lỗi thời |
| **Incident response / SOC** | Xác minh sự cố, quyết định phạm vi, theo dõi hiệu lực xử lý | Cần audit, quyền tối thiểu và cơ chế chống lạm dụng |

Một request được cho phép chỉ khi **đủ mọi điều kiện**:

```text
ALLOW =
    tokenPresentAndSyntacticallyAcceptable
    AND trustedIntrospection.active === true
    AND expectedAudienceMatchesExactly
    AND requiredScopesAreGranted
    AND tokenTimeAndSenderConstraintsPass
    AND notBlockedByAuthoritativeLocalRevocationPolicy
    AND principalHasPermissionForRequestedResource
```

Ngay cả khi không có dấu hiệu replay, RS vẫn phải kiểm tra **owner/tenant/ACL** để tránh Broken Object Level Authorization (BOLA).

## 3. Opaque token không tự chứng minh ai đã cầm token

Một opaque access token có thể là:

```text
opq_A7X2d...unstructured-reference...
```

Token không có cấu trúc JWT đáng tin để RS tự tìm `iss`, `aud` hay `exp`. RS thường sử dụng **OAuth 2.0 Token Introspection (RFC 7662)**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_A7X2d...unstructured-reference...&token_type_hint=access_token
```

Response minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Theo RFC 7662, `active` là trường bắt buộc trong phản hồi introspection thành công; các metadata như `aud`, `scope`, `exp` là tùy chọn theo chuẩn nhưng có thể **bắt buộc theo hợp đồng AS–RS** của API. RS phải kiểm tra schema, nguồn AS tin cậy, caller authentication, TLS và các điều kiện mà API yêu cầu.

**`active: true` không chứng minh request đến từ client chính chủ.** Với Bearer token không sender-constrained, AS/RS có thể không phân biệt được hai bên cùng nắm chuỗi token. Vì vậy các tín hiệu rủi ro cần được **tương quan**, không suy luận chắc chắn từ một sự kiện đơn lẻ.

### 3.1. Bearer token có thể bị replay ngay cả khi opaque

**Bearer** là mô hình quyền của bên đang giữ chuỗi token. **Opaque** là tính chất định dạng. Một token opaque bị copy vẫn có thể được dùng như Bearer nếu:

- Token vẫn `active`.
- Token đúng audience của API đích.
- Token đủ scope.
- Attacker vượt qua hoặc không cần ràng buộc sender.
- Chính sách bảo vệ đối tượng không chặn request đó.

Không nên kết luận “khó đọc claims” đồng nghĩa “khó sử dụng token bị đánh cắp”.

### 3.2. Opaque so với JWT trong phát hiện vô hiệu hóa

| Khía cạnh | Opaque access token | JWT access token ký số |
| --- | --- | --- |
| Xác minh thông tin token | Tra cứu AS/introspection hoặc nguồn có thẩm quyền | Verify chữ ký, issuer, audience, exp và profile |
| Phản ánh revoke | Introspection mới có thể trả `active: false` | Verify offline không tự biết revoke |
| Vấn đề cache | Cache metadata `active: true` stale | Cache/denylist/state phụ trợ nếu cần revoke trước `exp` |
| Token bị đánh cắp | Bearer vẫn có thể bị replay | Bearer JWT cũng có thể bị replay |
| Sender constraint | Có thể dùng DPoP/mTLS khi hệ thống hỗ trợ | Có thể dùng DPoP/mTLS khi hệ thống hỗ trợ |
| Kiểm tra object/tenant | Bắt buộc theo policy | Bắt buộc theo policy |

Sự khác biệt không phải opaque “bất khả replay”, mà là **AS có thể cung cấp trạng thái mới qua introspection** nếu RS không giữ cache cũ quá lâu.

## 4. Phân loại tín hiệu và mức độ phản ứng

Không phải mọi dấu hiệu bất thường đều nên dẫn tới thu hồi tức thời. Một hệ thống có thể định nghĩa các **mức phản ứng nội bộ**, không phải trạng thái bắt buộc của OAuth.

| Mức | Tình huống minh họa | Phản ứng gợi ý |
| --- | --- | --- |
| **Quan sát** | IP đổi do mạng di động, chưa có tín hiệu khác | Log có kiểm soát, rate limit và theo dõi |
| **Rủi ro trung bình** | Bất thường route, traffic pattern và thiết bị mới | Step-up/re-auth khi phù hợp, giảm quyền nghiệp vụ, kiểm tra thêm |
| **Rủi ro cao** | Token xuất hiện trong nguồn dữ liệu không được phép hoặc bằng chứng replay rõ | Chặn/revoke token, điều tra grant và nguồn rò rỉ |
| **Xâm phạm xác nhận** | Attacker chứng minh đã cầm token hoặc key liên quan bị lộ | Revoke ngay, xem xét RT/grant/session, invalidation toàn hệ thống và incident response |

**Không tự động thu hồi mọi token chỉ vì vị trí IP thay đổi.** Do VPN, NAT, proxy doanh nghiệp, mạng di động và hệ thống chạy đa vùng, những heuristic đó có thể gây nhiều false positive. Việc khóa nhầm nhiều người dùng cũng có thể trở thành vector DoS nếu attacker cố tình tạo tín hiệu giả.

### 4.1. Tín hiệu có nguồn tin cậy nào?

Ưu tiên:

1. **AS state**: refresh-token rotation reuse, token đã revoke, grant invalidation.
2. **RS/gateway đã xác thực**: quan sát token fingerprint, audience mismatch, proof replay, request đến route nhạy cảm.
3. **Credential exposure đã xác minh**: token/secret được phát hiện trong hệ thống không được phép.
4. **Behavior analytics**: IP/device/traffic pattern, dữ liệu có sai số và cần đánh giá ngữ cảnh.
5. **Dữ liệu từ client**: có ích cho cảnh báo nhưng **không được dùng đơn độc** để ra lệnh thu hồi credential của người khác.

Không cho một endpoint không xác thực kiểu `POST /report-suspicious?token=...` trở thành công cụ để bất kỳ ai vô hiệu hóa token của user khác.

### 4.2. Hai trục trạng thái: rủi ro và hiệu lực

Một cách thiết kế rõ ràng là **không gộp** hai câu hỏi:

```text
riskAssessment:
    NORMAL / SUSPECTED / CONFIRMED_COMPROMISE

tokenAuthorizationState:
    ACTIVE / BLOCKED_BY_POLICY / REVOKED / EXPIRED
```

`SUSPECTED` chỉ biểu thị có tín hiệu cần xem xét. Nếu chính sách chọn **quarantine**, phải xác định rõ backend/AS có trả inactive hoặc RS có chặn token không. Đặt một nhãn “suspicious” trong log **không có hiệu lực phân quyền** nếu đường phục vụ request không kiểm tra nó.

## 5. Quyết định vô hiệu token: chọn đúng phạm vi

Câu hỏi quan trọng khi phát hiện nghi ngờ: nên vô hiệu **một access token**, **toàn bộ refresh-token family**, **grant**, **session**, hay **tất cả token của client/người dùng**?

| Phạm vi | Khi nào cân nhắc? | Đánh đổi |
| --- | --- | --- |
| **Một access token T** | Chỉ T bị lộ, không có bằng chứng grant/RT compromise | Giảm ảnh hưởng, nhưng RT còn hợp lệ có thể xin AT mới |
| **Access token + refresh token của phiên** | Token phiên bị lộ hoặc logout/compromise phiên | Chặn request hiện tại và khả năng làm mới từ phiên |
| **Refresh-token family/grant** | Refresh-token reuse/compromise, nguy cơ phát hành AT mới | Có thể buộc người dùng cấp quyền lại |
| **Toàn bộ session của một thiết bị** | Thiết bị bị mất hoặc session hijack | Ảnh hưởng thiết bị đó, giữ các thiết bị khác nếu policy cho phép |
| **Mọi session/grant của user** | Chiếm tài khoản hoặc sự cố có phạm vi rộng | Gián đoạn lớn; cần quyền quản trị và xác định chủ thể chuẩn |
| **Một OAuth client registration** | Client credential bị xâm phạm hoặc client trở thành không đáng tin | Ảnh hưởng mọi người dùng/luồng của client đó |
| **Một signing/sender key** | Khóa JWT/DPoP/mTLS bị lộ | Phải xử lý trust/key, không chỉ token một phiên |

**Ưu tiên phạm vi nhỏ nhất vẫn loại bỏ được rủi ro**. Nhưng khi refresh token hoặc client credential bị lộ, chỉ revoke AT hiện tại có thể **không đủ** vì attacker còn khả năng lấy AT mới.

### 5.1. Không được mặc định cascade giống nhau trên mọi AS

**RFC 7009** chuẩn hóa revocation endpoint và cách yêu cầu thu hồi token. Tuy nhiên, tác động tới **những token khác trong grant** phụ thuộc loại token và chính sách/khả năng AS.

- Revoke **access token** không mặc nhiên revoke mọi refresh token liên quan.
- Revoke **refresh token** có thể khiến AT liên quan cũng bị vô hiệu hóa tùy implementation/policy.
- Revoke **grant/family** thường cần cơ chế quản lý trạng thái theo AS; không phải một API logout-all chuẩn cho mọi hệ thống.
- Khi AS có thể revoke RT nhưng không hỗ trợ chặn AT đã phát hành ngay, cần ghi nhận giới hạn và dùng TTL/biện pháp RS phù hợp.

Không tuyên bố “đã an toàn toàn bộ” chỉ vì một revocation request trả thành công.

## 6. Sơ đồ luồng phát hiện → quyết định → vô hiệu hóa

```mermaid
flowchart TD
    A["RS/AS ghi nhận tín hiệu bất thường"] --> B["Xác thực nguồn tín hiệu và loại credential"]
    B --> C{"Tín hiệu có đáng tin và vượt ngưỡng policy?"}
    C -->|Không| O["Quan sát, rate-limit hoặc đánh giá thêm"]
    C -->|Có| D["Đánh giá phạm vi: AT, RT, grant, session, key"]
    D --> E{"Cần ngăn token ngay?"}
    E -->|Có| F["Áp local deny/quarantine có thẩm quyền"]
    E -->|Không| G["Step-up/review theo policy"]
    F --> H["Ghi revoke state tại AS"]
    G --> H
    H --> I["Phát invalidation có xác thực đến RS/gateway"]
    I --> J["RS từ chối cache active cũ; introspect/kiểm tra state mới"]
    J --> K["Kiểm thử revoke-to-deny, audit và phục hồi client"]
```

Đây là **quy trình mẫu**, không có nghĩa mọi token nghi ngờ đều phải revoke sau khi review. Nhánh `Step-up/review` chỉ dẫn tới revoke khi chính sách/đánh giá quyết định. Trong thực tế có thể giữ token active nhưng giảm đặc quyền hoặc yêu cầu xác minh lại; mọi hành vi đó phải là **policy có hiệu lực thực tế trên đường request**.

### 6.1. Nguyên tắc “contain first” cho sự cố nghiêm trọng

Khi có bằng chứng mạnh, mục tiêu đầu tiên là **ngăn credential đang bị dùng để truy cập tài nguyên**, rồi điều tra sâu hơn. Nếu quá trình phân tích log phải chờ nhiều phút mà token còn quyền đọc dữ liệu nhạy cảm, rủi ro có thể lớn hơn gián đoạn do revoke.

Với tín hiệu yếu, việc tự động revoke token toàn hệ thống có thể vừa tạo false positive vừa thành công cụ DoS. Cần quy tắc **severity, confidence, blast radius, rate limit và quyền phê duyệt** được chuẩn hóa.

## 7. Thu hồi access token qua RFC 7009

Client hoặc thành phần được AS cấp quyền có thể yêu cầu thu hồi token tại **revocation endpoint**, nếu AS hỗ trợ loại token tương ứng.

Ví dụ minh họa:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_A7X2d...unstructured-reference...&token_type_hint=access_token
```

Những quy tắc quan trọng:

1. `token` là tham số bắt buộc.
2. `token_type_hint` là gợi ý tùy chọn, **không phải cơ chế chứng minh quyền**.
3. Endpoint phải chạy qua TLS; caller được xác thực/ủy quyền theo loại client và policy.
4. Không để RS/client tùy ý thu hồi token **không thuộc phạm vi quyền** của mình.
5. Không đưa raw token vào URL, logs, analytics, ticket hoặc event bus.
6. Không giả định mọi AS hỗ trợ revoke access token theo cùng semantics; xác minh capability thực tế.
7. Một **security operator/risk service** có thể dùng giao diện quản trị riêng được phân quyền; không nhất thiết gửi RFC 7009 như client thông thường.

### 7.1. Phản hồi HTTP 200 không nói token còn hay từng tồn tại

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Theo RFC 7009, AS có thể trả HTTP 200 cho cả trường hợp token **đã bị thu hồi** hoặc **không hợp lệ/không tồn tại**, giảm khả năng dò token. Kết quả này **không chứng minh mọi Resource Server đã nhận trạng thái mới**.

Nếu token từng active, mục tiêu vận hành là sau khi revoke, những lần introspection mới phù hợp policy trả **`active: false`**, hoặc một cơ chế có thẩm quyền tương đương phải chặn RS tiếp nhận.

### 7.2. Vô hiệu hóa trực tiếp tại AS

Trong một hệ thống nội bộ có token registry, AS có thể có thao tác quản trị:

```text
revokeToken(tokenId, reason, operationId):
    authorizeOperatorOrRiskService()
    markTokenRevokedAtomically()
    incrementTokenOrGrantSecurityVersion()
    commitAuthoritativeState()
    publishTrustedRevocationEvent()
```

Đây là **pseudocode kiến trúc**, không phải API trong RFC 7009. Dù cách triển khai khác nhau, cần có **trạng thái có thẩm quyền**, không chỉ xóa token khỏi một cache replica.

## 8. Cách Resource Server nhìn thấy token đã bị vô hiệu hóa

Khi chưa revoke, introspection có thể trả:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Sau khi AS revoke token, kết quả tra cứu mới thường là:

```json
{
  "active": false
}
```

RS phải yêu cầu `active` là **boolean `true` chính xác** và có bằng chứng audience/scope phù hợp. HTTP 200 của introspection **không có nghĩa token active**; `active: false` cũng thường đi trong HTTP 200.

### 8.1. Kiểm tra audience và scope không bị bỏ qua

Token active nhưng có audience Billing **không được chấp nhận** tại Orders API. Token đúng audience nhưng thiếu `orders.read` không được đọc đơn hàng. Token đúng tất cả thuộc tính token cũng không được đọc bản ghi thuộc tenant khác.

```text
tokenActive ?  -> chỉ điều kiện số 1
audienceMatch? -> điều kiện số 2
scopeMatch?    -> điều kiện số 3
objectPolicy?  -> điều kiện số 4
senderProof?   -> nếu profile yêu cầu, điều kiện bổ sung
```

**Vô hiệu hóa token nghi ngờ** không thay thế **authorization** thông thường. Hệ thống cần cả hai.

### 8.2. Lỗi introspection khác token bị revoke

| Phản hồi / trạng thái | Ý nghĩa | Hành vi RS |
| --- | --- | --- |
| HTTP 200, `active: true`, đủ metadata | Token đang active theo AS | Tiếp tục audience/scope/permission |
| HTTP 200, `active: false` | Token không active | 401/`invalid_token` khi phù hợp |
| HTTP 200, thiếu `active` hoặc sai kiểu | Response sai hợp đồng | Không cấp quyền |
| HTTP 401/403 từ endpoint introspection | Caller RS không được xác thực/ủy quyền hoặc lỗi tích hợp | Không cấp quyền; xử lý dependency |
| HTTP 5xx/timeout/TLS failure | Không có kết quả xác minh mới | Dùng cache còn hạn đúng policy hoặc fail closed |
| Cache active nhưng authoritative deny có phiên bản mới hơn | Token đã bị chặn theo policy | **Deny có ưu tiên**, không dùng cache active |

Nếu AS không khả dụng, không có cache hợp lệ và không thể xác minh token, có thể trả **503 Service Unavailable** thay vì mô tả nhầm mọi lỗi là token expired/revoked.

## 9. Caching introspection: điểm khó nhất của vô hiệu hóa token

RS có thể cache kết quả introspection để giảm latency và tải AS. Nhưng **kết quả `active: true` có thể lỗi thời ngay sau khi AS revoke**.

### 9.1. Cửa sổ replay khi cache chưa hết hạn

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker/Client
    participant RS as Resource Server
    participant C as Introspection Cache
    participant AS as Authorization Server
    A->>RS: Request với token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>C: Lưu active=true, TTL 30 giây
    Note over AS: Sự cố được xác nhận; revoke T
    A->>RS: Replay T sau 10 giây
    RS->>C: Cache lookup
    C-->>RS: active=true cũ
    Note over RS: Nếu không invalidation/deny overlay, vẫn có thể nhận T
    AS-->>RS: Revocation event đáng tin
    RS->>C: Invalidate T; ghi deny marker theo version
    A->>RS: Replay T lần nữa
    RS-->>A: 401 - token không được chấp nhận
```

**Không bảo đảm** mọi hệ thống có revocation event. Nếu không có, thời gian token còn có thể được chấp nhận phụ thuộc TTL, kiểm tra lại và chính sách.

### 9.2. TTL phải giới hạn theo `exp`

Khi introspection có `exp` tính bằng Unix seconds:

```text
remaining = max(0, exp - now - clockSkewMargin)
positiveTtl = min(maxConfiguredIntrospectionTtl, remaining)
```

Ví dụ:

| Giá trị | Số liệu minh họa |
| --- | --- |
| Token còn hiệu lực theo `exp` | 12 giây |
| TTL cache tối đa theo cấu hình | 60 giây |
| Safety margin | 2 giây |
| TTL positive cache thực dùng | **10 giây** |

Nếu AS **không cung cấp `exp`**, RS cần TTL hữu hạn đã thống nhất theo bảo mật, hoặc không cache đối với endpoint nhạy cảm. Đừng coi “`active: true` không có `exp`” là quyền cache vô hạn.

**Lưu ý:** Giới hạn TTL theo expiration **không giải quyết thu hồi ngay lập tức**. SLO revoke-to-deny đòi thêm TTL phù hợp hoặc invalidation/revalidation chủ động.

### 9.3. “Deny overlay” và thứ tự ưu tiên an toàn

Một lựa chọn kiến trúc là lưu **local deny marker** được phát bởi AS/risk service có thẩm quyền, độc lập với cache introspection.

```text
tokenFingerprint = HMAC(cacheSecret, rawAccessToken)

if authoritativeLocalDenySet.contains(tokenFingerprint):
    return DENY

metadata = trustedIntrospectionCache.get(tokenFingerprint)
if metadata is missing:
    metadata = introspectFromTrustedAS(token)

if metadata.active !== true:
    return DENY

return CONTINUE_AUDIENCE_SCOPE_AND_OBJECT_AUTHORIZATION
```

Nhưng có các điều kiện:

- Deny marker phải có **nguồn được xác thực**, không tin bất kỳ request hoặc event nào từ Internet.
- Cache key tránh dùng raw token làm tên hiển thị/log; dùng HMAC hoặc định danh dẫn xuất có khóa.
- Token fingerprint là **định danh tra cứu nội bộ**, không phải credential mới được sử dụng để gọi API.
- **Một kết quả introspection `active: true` cũ không được xóa deny marker mới**.
- Deny marker có thể cần sống ít nhất tới khi token không còn dùng được theo hạn/policy, kể cả sau restart.
- Nếu cần chống replay cực nhanh, RS phải kiểm tra deny state **trước** cache allow và bảo đảm trạng thái được phân phối phù hợp.

### 9.4. Race giữa response introspection và sự kiện revoke

Ví dụ:

```text
T0 RS gửi introspection T tới AS.
T1 AS trả active=true nhưng response đang trên đường mạng.
T2 AS ghi revoke(T) và phát event version=42.
T3 RS nhận event, đặt local deny T tại version=42.
T4 Response introspection active=true từ T1 đến RS.
```

Sai lầm: response `active=true` cũ ghi đè deny state mới, làm token “sống lại”.

Một thiết kế an toàn cần:

1. Tách **authoritative deny/version** khỏi cache allow.
2. Ưu tiên deny khi có phiên bản mới hơn.
3. Đặt **tombstone** hoặc version fence để response cũ không làm hồi sinh token.
4. Làm rõ semantics khi event đến trễ, trùng, đảo thứ tự.
5. Kiểm tra lại quyền sau khi cache update trong đường request nếu chính sách yêu cầu.

Nếu AS không cung cấp token security version, vẫn có thể dùng **local deny overlay có ưu tiên tuyệt đối** cho token đã quyết định revoke. Không tự tạo một hệ thống version giả thiếu nhất quán rồi coi đó là guarantee.

### 9.5. Multi-region và cache context

Với nhiều RS/gateway:

```text
AS --revocation--> Gateway EU
  |--------------> Gateway APAC
  |--------------> Orders RS region 1
  |--------------> Orders RS region 2
```

Không đủ nếu chỉ xóa một local cache. Cần xác định:

- Mỗi replica có nhận/sync event không?
- Nếu event bus mất kết nối, TTL nào chặn stale allow?
- Cache có namespace theo issuer/caller/resource context không?
- API nào yêu cầu deny tức thì và API nào chấp nhận độ trễ hữu hạn?
- Khi một region mất state mới, có cần ngừng cấp quyền cho route nhạy cảm không?
- Khi failover, replica dự phòng có thể có cache active cũ không?

**Không dùng kết quả introspection của Orders như quyền truy cập Billing**. Dù token đa audience, mỗi RS vẫn cần kiểm tra audience và scope trên route của mình.

## 10. Revoke-to-deny SLO: đo hiệu lực, không chỉ đo HTTP 200

Một mục tiêu bảo mật quan trọng là **độ trễ từ lúc revoke có thẩm quyền đến khi các RS chặn token**.

```text
t_authoritative_revoke = AS commit token T thành revoked
t_effective_deny(rs)   = thời điểm RS thực tế từ chối T

revokeToDenyLatency(rs) =
    t_effective_deny(rs) - t_authoritative_revoke
```

Để đánh giá toàn hệ thống:

```text
globalRevokeToDeny = max(
    revokeToDenyLatency(rs1),
    revokeToDenyLatency(rs2),
    ...,
    revokeToDenyLatency(rsN)
)
```

Các công thức là **mô hình quan sát**, không phải metric chuẩn OAuth. Nếu hệ thống hứa “chặn trong 5 giây” nhưng có RS giữ cache active 30 giây không invalidation, kiến trúc **không đáp ứng**.

### 10.1. Xác định bảo đảm cụ thể

Một tài liệu vận hành có thể định nghĩa:

| Mức bảo vệ | Cơ chế tham khảo | Giới hạn cần công bố |
| --- | --- | --- |
| Thông thường | Introspection cache TTL hữu hạn | Chậm nhận revoke tới một cửa sổ TTL |
| Nhạy cảm | Revalidate trước thao tác trọng yếu hoặc TTL ngắn | Tăng dependency AS và latency |
| Sự cố token bị lộ | Push invalidation + deny overlay | Cần event delivery/replica health rõ ràng |
| Không thể xác minh | Fail closed, không dùng cache quá hạn | Có thể giảm availability |
| Token sender-constrained | mTLS/DPoP proof + token validation | Giảm replay ngoài holder key, không xóa hoàn toàn nguy cơ |

Đánh đổi cần được **ghi nhận chính thức** thay vì tuyên bố “opaque token cho phép revoke ngay lập tức” không có căn cứ.

## 11. Refresh-token reuse: bằng chứng mạnh nhưng cần tránh race

Refresh token rotation có thể hoạt động:

```text
AS cấp RT1 cho phiên S.
Client gửi RT1 hợp lệ.
AS cấp RT2 và vô hiệu hóa RT1.

Một yêu cầu khác gửi RT1:
    -> RT1 đã dùng.
    -> AS phát hiện reuse theo cơ chế triển khai.
```

**RFC 9700 — OAuth 2.0 Security Best Current Practice** quy định các biện pháp chống replay thích hợp cho refresh token của public client, chẳng hạn sender-constrained refresh token hoặc refresh token rotation.

Nhưng một lần dùng lại RT1 **có thể** do:

- Attacker đánh cắp RT1.
- Hai tab browser refresh đồng thời.
- Hai BFF replicas không phối hợp.
- Client retry request khi response từ AS bị mất.
- Job hoặc service phiên bản cũ giữ RT1 trong cache.
- Sự cố triển khai rotation hoặc token-store không cập nhật nguyên tử.

AS không nhất thiết phân biệt chắc chắn attacker với client khi chỉ quan sát reuse. Vì thế có thể cần **thu hồi token family/grant, yêu cầu authorization lại và ghi tín hiệu điều tra**, chứ không tuyên bố đã xác định danh tính attacker.

### 11.1. Khi phát hiện reuse nên vô hiệu gì?

Một policy bảo thủ có thể:

1. Đánh dấu refresh-token family/grant liên quan là **compromised** hoặc vô hiệu hóa theo AS.
2. Không cho tiếp tục refresh bằng RT hiện tại.
3. Cân nhắc thu hồi **access token đã cấp từ grant đó** hoặc yêu cầu chúng bị từ chối theo policy.
4. Gửi thông báo và yêu cầu người dùng xác thực/ủy quyền lại khi cần.
5. Điều tra các race hợp lệ để giảm false positive trong lần triển khai tiếp theo.

**Không giả định** mọi AS sẽ tự revoke toàn bộ access token khi RT reuse; phải kiểm thử behavior thực tế.

### 11.2. Single-flight và CAS để tránh tự gây cảnh báo

```text
function obtainToken(sessionId):
    entry = tokenStore.read(sessionId)

    if entry.accessTokenStillUsable():
        return entry.accessToken

    acquireDistributedLease(sessionId)
    try:
        latest = tokenStore.read(sessionId)
        if latest.accessTokenStillUsable():
            return latest.accessToken

        result = AS.refresh(latest.refreshToken)

        success = tokenStore.compareAndSwap(
            sessionId,
            expectedVersion = latest.version,
            newAccessToken = result.accessToken,
            newRefreshToken = result.rotatedRefreshToken
        )

        if !success:
            triggerSafeReconciliation()
            return DO_NOT_REUSE_OLD_REFRESH_TOKEN

        return result.accessToken
    finally:
        releaseOwnedLease(sessionId)
```

Đây là **pseudocode minh họa**. Trong hệ thống nhiều replica cần lease có fencing, transaction/atomic update, timeout và xử lý thất bại khi AS đã xử lý refresh nhưng client chưa nhận response.

Một race của client không có nghĩa có thể bỏ qua reuse detection để “cải thiện UX”. Cần sửa concurrency và chọn chính sách bảo vệ replay có chủ đích.

## 12. DPoP proof replay khác Bearer token reuse

**DPoP (RFC 9449)** tạo bằng chứng được ký để chứng minh client đang sở hữu khóa liên kết với token. Proof thường ràng buộc request qua các thuộc tính như `htm`, `htu`, `iat`, `jti`, và thêm hash access token `ath` khi gửi token tới RS theo yêu cầu chuẩn.

Ví dụ payload DPoP proof minh họa:

```json
{
  "htm": "GET",
  "htu": "https://api.orders.example/v1/orders/ord-123",
  "iat": 1893455700,
  "jti": "proof-random-4a8f...",
  "ath": "BASE64URL-SHA256-ACCESS-TOKEN"
}
```

Với DPoP, **trùng một proof `jti` ngoài cửa sổ/chính sách hợp lệ** có thể là tín hiệu replay rõ hơn việc cùng access token xuất hiện trên nhiều request. Tuy nhiên hệ thống phải xác minh **chữ ký proof, khóa, method, URL, thời điểm, nonce (nếu dùng), access-token hash và token binding** theo RFC và profile, không chỉ đọc chuỗi `jti`.

### 12.1. Bảo vệ proof replay

- Dùng cache các proof `jti` đã thấy theo **ngữ cảnh khóa/endpoint/issuer phù hợp**, TTL giới hạn theo thời gian proof được chấp nhận.
- Chặn proof trùng theo chính sách; cache cần được phối hợp qua replica nếu muốn bảo đảm chống replay phân tán.
- Dùng DPoP nonce khi AS/RS yêu cầu để hỗ trợ freshness và giảm rủi ro replay.
- Không coi `jti` tự khai từ JSON chưa verify là định danh đáng tin.
- Một proof trùng có thể xuất phát từ client lỗi; phải phân biệt **từ chối proof** với **tự động revoke toàn grant** theo mức tín hiệu.

### 12.2. Sender constraint không loại bỏ khả năng xâm phạm

DPoP/mTLS có thể giảm việc attacker chỉ cầm chuỗi token mà replay từ nơi khác, nhưng không ngăn tất cả trường hợp:

- Attacker lấy được **private key/chứng chỉ** hoặc quyền sử dụng key.
- XSS trong SPA có thể gọi API hoặc dùng Web Crypto key đang có trong runtime.
- Server/proxy cấu hình sai sender binding.
- Gateway forward token mà bỏ mất proof/identity đã xác minh.

Khi nghi key bị lộ, có thể cần **rotate key, revoke token gắn key cũ và cấp token mới**. Chỉ đưa key mới vào client không khiến token cũ tự inactive tại AS.

## 13. mTLS certificate-bound token và việc vô hiệu hóa

Với **RFC 8705**, access token có thể bị ràng buộc vào chứng chỉ client. RS cần kiểm tra bằng chứng TLS/certificate binding theo kiến trúc.

Kịch bản:

```text
Token T được AS cấp, bind với certificate A.
Client gửi T cùng certificate A -> có thể được nhận nếu đủ policy.
Attacker chỉ lấy chuỗi T, không có private key A -> bị RS từ chối.
Attacker lấy cả private key A -> rủi ro replay vẫn tồn tại.
```

Khi private key A bị lộ:

1. Thu hồi token T/grant liên quan theo AS policy.
2. Chặn certificate A tại trust layer theo chính sách.
3. Cấp certificate/key B từ hạ tầng đáng tin.
4. Phát hành **token mới ràng buộc với B** nếu còn quyền.
5. Theo dõi mọi RS từ chối T/cert A theo mục tiêu bảo mật.

Không coi “đã đổi certificate của client” là đủ để chặn một token còn active và được bind với A.

## 14. Token replay trên nhiều audience và qua API gateway

Một access token có thể có:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Nếu token này bị lộ, nó có thể được thử ở **cả hai** Resource Server nếu không có sender constraint. Do đó một sự kiện revoke phải được áp dụng ở **mọi API nằm trong phạm vi token**, không chỉ API đầu tiên ghi nhận nghi ngờ.

### 14.1. Khi gateway xác minh token thay backend

Một thiết kế hợp lệ có thể:

- Gateway introspect opaque token.
- Gateway kiểm tra expected audience của route và scope.
- Gateway áp local deny overlay.
- Gateway chuyển ngữ cảnh danh tính qua kênh backend được xác thực.

Backend phải **chặn đường gọi trực tiếp bỏ qua gateway** hoặc tự xác minh credential phù hợp. Không tin header do client tự khai như:

```http
X-Verified-Subject: admin
X-Token-Active: true
X-Scopes: orders.read
```

Những chuỗi này không có tính xác thực chỉ vì tên trông có vẻ được xác minh.

### 14.2. Token forwarding và replay giữa các service

Không phải vì token có nhiều audience mà backend A được tự do chuyển token của client sang B. Việc **delegation** phải theo trust/authorization policy, sender constraint và audit. Khi phù hợp có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** để AS cấp token mới cho audience đích và scope hẹp hơn.

Nếu token nguồn bị nghi lộ, cần hiểu **token trao đổi** có bị AS thu hồi theo nguồn/grant hay không. Không mặc định revoke một token tự động vô hiệu mọi token hậu duệ trừ khi AS hỗ trợ cascade theo chính sách đã kiểm thử.

## 15. Thiết kế API quản trị để vô hiệu token nghi ngờ

Một hệ thống có thể có **security action service** nội bộ, nhận sự kiện xác minh và thực hiện quyết định.

Ví dụ request **nội bộ, không phải chuẩn OAuth**:

```http
POST /internal/security/token-actions HTTP/1.1
Host: security-control.internal
Authorization: Bearer <authorized-security-service-token>
Content-Type: application/json

{
  "action": "REVOKE_ACCESS_TOKEN",
  "tokenFingerprint": "hmac-sha256:fp_4f1c...",
  "reasonCode": "VERIFIED_CREDENTIAL_EXPOSURE",
  "operationId": "incident-2026-0042",
  "scope": "ONE_ACCESS_TOKEN"
}
```

**Không dùng chỉ fingerprint để thu hồi nếu AS không có mapping tin cậy tới token ID**. Một fingerprint của RS và AS có thể được dẫn xuất bằng các secret khác nhau. Cần registry/secure lookup, không cho người gọi tự thay field để nhắm vào token của người khác.

### 15.1. Quyền gọi security action

- Chỉ **risk service/operator** có role phù hợp và đã xác thực bằng credential mạnh mới được gọi.
- Phân tách quyền **đề nghị**, **phê duyệt** và **thực thi** khi blast radius lớn.
- Kiểm tra **tenant/client/resource ownership** để tránh revoke chéo tổ chức.
- Dùng operation ID/idempotency key, audit ai/ở đâu/tại sao.
- Áp rate limit và anomaly detection cho chính API điều khiển.
- Tránh nhập raw Bearer token qua query; nếu bắt buộc truyền token, bảo vệ kênh, hạn lưu và dữ liệu log.
- Không cho untrusted client tự đặt `reasonCode=CONFIRMED_COMPROMISE` để bỏ qua review.

### 15.2. Không để hệ thống detection thành công cụ DoS

Một detector chỉ dựa vào “IP mới” có thể bị attacker kích hoạt bằng việc thử một token hoặc gửi request giả. Nếu detector tự khóa mọi phiên, attacker có thể gây gián đoạn diện rộng.

Thiết kế nên kết hợp:

1. **Tín hiệu mạnh** từ AS và chứng cứ được xác minh.
2. **Ngưỡng/ngữ cảnh** cho heuristic yếu.
3. **Giới hạn phạm vi tác động** theo một token, session hoặc client trước khi mở rộng.
4. **Human review** hoặc approval bổ sung cho thao tác có blast radius cao.
5. **Phân biệt chặn request tức thời với revoke toàn grant**.
6. **Cơ chế khôi phục an toàn** khi false positive mà không tái kích hoạt credential đã lộ.

## 16. State machine: active, suspected, blocked, revoked

Một state machine nghiệp vụ tham khảo:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: AS phát hành token
    ACTIVE --> SUSPECTED: Tín hiệu cần xem xét
    SUSPECTED --> ACTIVE: Đánh giá sai, chưa revoke
    SUSPECTED --> BLOCKED: Policy tạm chặn có thẩm quyền
    ACTIVE --> BLOCKED: Compromise nghiêm trọng
    BLOCKED --> REVOKED: AS ghi revoke state
    ACTIVE --> REVOKED: Chủ động revoke/logout
    SUSPECTED --> REVOKED: Quyết định revoke trực tiếp
    ACTIVE --> EXPIRED: Đến hạn
    SUSPECTED --> EXPIRED: Đến hạn
    BLOCKED --> EXPIRED: Đến hạn
    REVOKED --> [*]
    EXPIRED --> [*]
```

**Đây là state machine nội bộ**, không phải các giá trị `active` của RFC 7662. Nếu token được đánh dấu `SUSPECTED` nhưng không bị chặn, AS có thể vẫn trả `active: true` tùy policy. Nếu state là `BLOCKED`, thiết kế phải đảm bảo RS thực sự từ chối qua introspection hoặc deny overlay; không thể chỉ lưu nhãn mà tiếp tục ALLOW.

### 16.1. Không hồi sinh token đã revoke

Một sự cố false positive có thể được khắc phục bằng **cấp access token mới** sau khi xác minh lại người dùng/client và grant. Tránh “bật lại” chính token cũ đã revoke, vì:

- Attacker có thể vẫn nắm chuỗi token đó.
- Các replica/caches có thể đã đồng bộ trạng thái revoked.
- Khôi phục token cũ làm rối phiên bản trạng thái và audit.
- Một token bị lộ không trở nên an toàn chỉ vì detector sau đó giảm mức rủi ro.

Nếu `SUSPECTED` chỉ là nhãn chưa revoke, có thể gỡ nhãn sau review; nhưng đó khác hoàn toàn với tái kích hoạt một token đã revoked.

## 17. Pseudocode xử lý một token bị nghi lộ

Ví dụ này mô tả **AS + risk service** và **RS** theo nguyên tắc tách quyền:

```text
function processSuspicion(event):
    assert verifyEventSourceAndIntegrity(event)
    assert event.hasTrustedTokenReferenceOrMapping()
    assert authorizedToEvaluate(event.issuer, event.tenant, event.clientId)

    evidence = riskEngine.correlate(event)
    action = policy.decide(
        confidence = evidence.confidence,
        severity = evidence.severity,
        blastRadius = evidence.estimatedBlastRadius
    )

    if action == OBSERVE:
        audit.recordMetadataOnly(event, action)
        return

    if action == STEP_UP_OR_REVIEW:
        applyApprovedActionOnlyToAffectedSession(event)
        audit.recordMetadataOnly(event, action)
        return

    if action == BLOCK_OR_REVOKE:
        tokenRecord = authoritativeTokenStore.lookupSecurely(event.tokenRef)
        if tokenRecord is absent:
            return SAFE_NOT_FOUND_WITH_AUDIT

        authorizeScopeOfRevocation(tokenRecord, action)

        // Chặn quyền bằng trạng thái có thẩm quyền, không chỉ log.
        result = authoritativeTokenStore.atomicallyBlockOrRevoke(
            tokenRecord.id,
            expectedStateOrVersion = tokenRecord.version,
            operationId = event.operationId
        )

        if result alreadyRevoked:
            return IDEMPOTENT_SUCCESS

        publishAuthenticatedRevocationEvent(
            tokenRef = tokenRecord.internalId,
            stateVersion = result.version,
            context = tokenRecord.issuerAndResourceScope
        )

        if policy.requiresGrantOrRefreshFamilyRevoke:
            revokeRelatedGrantAndRefreshFamilyUnderASPolicy(tokenRecord)

        audit.recordMetadataOnly(event, action)
        scheduleRevokeToDenyVerification(tokenRecord.id)
```

**Pseudocode không phải API RFC chuẩn**. Các thao tác state phải có transaction, quyền truy cập, idempotency, retry, sự đồng bộ AS replica và chính sách giới hạn blast radius. Không nên tin mọi trường trong `event` khi nguồn của event chưa được xác thực.

### 17.1. Pipeline ở Resource Server

```text
function handleProtectedRequest(request, route):
    token = extractExactlyOneBearerToken(request)
    if token absentOrMalformed:
        return 401 with Bearer challenge

    fingerprint = HMAC(localFingerprintKey, token)

    if trustedLocalDenyOverlay.contains(fingerprint):
        return 401

    metadata = introspectOrReadTrustedUnexpiredCache(
        token,
        configuredIssuerAndCallerContext
    )

    if metadata unavailable:
        return 503 or policyDefinedDependencyFailure

    if metadata.active is not exactly boolean true:
        return 401

    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401

    if !scopeSetContainsRequiredAction(metadata.scope, route.requiredScope):
        return 403 insufficient_scope

    if !timeAndSenderProofValid(metadata, request):
        return 401

    // Deny có thể đến trong lúc introspect; kiểm tra lại nếu cần.
    if trustedLocalDenyOverlay.contains(fingerprint):
        return 401

    principal = buildPrincipalFromVerifiedMetadata(metadata)
    if !resourcePolicy.permits(principal, request.resource):
        return 403 or 404 by concealment policy

    return processAuthorizedRequest(request, principal)
```

Tính đúng đắn của “kiểm tra lại deny” phụ thuộc bảo đảm consistency của state. Với tác vụ dài hoặc nhạy cảm, có thể cần kiểm tra tại điểm commit theo policy. **Không có cách nào đảm bảo hủy một thao tác đã được thực hiện trước lúc revoke** chỉ bằng cách đổi state token.

## 18. Race condition và thứ tự xử lý sự kiện

Ba loại race đáng chú ý:

### 18.1. Introspection response cũ đến sau revoke

```text
RS gọi introspection -> AS đọc active=true.
AS revoke token và phát event.
RS nhận event, đặt deny.
Response introspection cũ đến: active=true.
```

Giải pháp: **deny marker/tombstone ưu tiên**; response active cũ không ghi đè state revoked. Có thể dùng monotonically increasing version nếu kiến trúc hỗ trợ.

### 18.2. Refresh token được dùng trong lúc revoke

```text
Risk service quyết định revoke grant G.
Client gửi RT1 gần đồng thời.
AS cấp AT2/RT2 trước khi state revoke G được commit.
```

Cần có **grant-level fencing**, transaction hoặc reconciliation bảo đảm token được cấp trong race cũng bị xử lý theo chính sách. Không chỉ revoke AT1 rồi giả định G đã chấm dứt.

### 18.3. Sự kiện revoke được gửi lại hoặc đến đảo thứ tự

```text
event v42: token REVOKED
event v41: token ACTIVE (đến trễ)
```

Không để v41 xóa trạng thái v42. Event consumer phải **idempotent** và bảo toàn **thứ tự ưu tiên trạng thái**. Một token đã revoke không nên được “unrevoke” chỉ vì event cũ hoặc cache hồi sinh.

### 18.4. Cách kiểm thử race có ý nghĩa

Dùng delay có kiểm soát tại AS, queue và cache:

- Chặn response introspection active trên network.
- Commit revoke và gửi event.
- Cho response active tới sau.
- Gọi RS qua mọi replica.
- Xác minh **không replica nào trả ALLOW sau điểm bảo đảm đã định**.

Đây là test quan trọng hơn việc chỉ gọi revoke rồi kiểm tra lại ở một instance không có cache.

## 19. Thiết kế audit và privacy khi điều tra token nghi ngờ

Một hệ thống replay detection cần đủ dữ liệu tương quan, nhưng không được biến log thành nơi **phát tán Bearer token**.

### 19.1. Nên ghi gì?

- **Issuer**, client ID và resource/audience ở dạng đã xác minh.
- **Token fingerprint an toàn**: HMAC có khóa quản lý nội bộ, không phải raw token.
- Thời điểm, request ID, endpoint category, kết quả 401/403/200 đã loại thông tin nhạy cảm.
- Loại tín hiệu: `REFRESH_REUSE`, `DPOP_PROOF_REPLAY`, `VERIFIED_EXPOSURE`, `AUDIENCE_MISMATCH`.
- Confidence/severity, policy version và người/automation ra quyết định.
- Operation ID, token/grant state version, mốc commit revoke và event propagation.
- Kết quả revoke-to-deny theo RS/region.
- Dữ liệu network/device ở mức **cần thiết và có thời hạn lưu** theo privacy policy.

### 19.2. Không nên ghi gì?

- Raw `Authorization: Bearer ...`.
- Raw access token hoặc refresh token trong error body, event bus và dashboard.
- Client secret, private key DPoP/mTLS/JWT.
- Bản sao request body chứa thông tin cá nhân khi không cần điều tra.
- Query URL chứa token hoặc thông số xác thực nhạy cảm.
- Fingerprint có thể dùng như credential nếu một API vô tình chấp nhận nó.

### 19.3. Hạn chế false positives và bảo vệ người dùng

- IP có thể đại diện NAT/VPN; “đổi quốc gia” không tự xác nhận theft.
- Nhiều request hợp lệ cùng token là chuyện bình thường với Bearer AT.
- Cần cơ chế kiểm tra lại, thông báo an toàn và cấp token mới sau step-up.
- Với trường hợp cần revoke rộng, áp review/approval theo blast radius.
- Không tiết lộ cho client không có quyền biết chi tiết token của user khác.
- Lưu evidence trong hệ thống được phân quyền, có retention và quy trình xóa phù hợp.

## 20. HTTP response khi token bị vô hiệu

**RS** cần trả mã lỗi giúp client xử lý đúng nhưng không lộ nguyên nhân điều tra nhạy cảm.

| Tình huống | Phản hồi thường phù hợp | Ghi chú |
| --- | --- | --- |
| Token bị revoke hoặc introspection `active: false` | `401 Unauthorized`, `invalid_token` khi phù hợp | Không cần nói “attacker từ IP nào” |
| Token bị chặn bởi authoritative deny policy | Thường 401 theo hợp đồng token invalid | Không làm lộ risk score nhạy cảm |
| Token active nhưng thiếu scope | `403 Forbidden`, `insufficient_scope` | Refresh cùng scope không tự thêm quyền |
| Token active và scope đủ nhưng thiếu quyền object | `403` hoặc `404` theo policy | Tránh BOLA và lộ tài nguyên |
| Token sai audience | Thường 401 như token không hợp lệ cho API | Không cho replay chéo API |
| Introspection AS lỗi, không có cache đáng tin | `503 Service Unavailable` khi phù hợp | Không được fail open |
| Public endpoint không yêu cầu token | Theo route public policy | Không áp credential guard sai trên endpoint công khai |

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Khi thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

**Không ép client refresh vô hạn khi RS trả 401**; nếu grant/refresh token cũng đã bị thu hồi, client phải yêu cầu đăng nhập/ủy quyền lại theo policy. Không dùng HTTP 503 như bằng chứng access token bị compromise: đó có thể là dependency failure.

## 21. Kịch bản 1: Bearer token xuất hiện trong log

Một đội bảo mật phát hiện một chuỗi có định dạng access token trong bản log có thể bị truy cập ngoài phạm vi được phép.

### Quy trình xử lý tham khảo

1. **Xác minh tín hiệu** bằng phương pháp an toàn, tránh phát tán thêm raw token qua hệ thống tìm kiếm hoặc ticket.
2. **Xác định token record** qua kênh kiểm tra có quyền và fingerprint/secure lookup.
3. **Khoanh vùng**: issuer, client, token/grant, audience, scope, expiration, liên kết session.
4. Nếu token thực và còn hiệu lực, **revoke AT ngay** theo policy rủi ro.
5. Nếu có thể kẻ tấn công giữ **refresh token/client credential** kèm theo, mở rộng scope sang RT/grant và credential rotation thích hợp.
6. **Đẩy invalidation** tới các RS liên quan, xử lý cache stale và đo revoke-to-deny.
7. **Tìm nguồn rò rỉ**: reverse proxy, exception handler, tracing, analytics, copy/paste, CI artifact.
8. **Cấp lại credential/token** qua luồng tin cậy cho user/client hợp lệ.
9. **Giữ audit an toàn**, rà soát request được thực hiện trước lúc token bị chặn.

Đừng đợi token hết hạn chỉ vì hạn còn 2 phút nếu phạm vi quyền nhạy cảm. Nhưng cũng đừng log lại toàn bộ chuỗi token trong bước điều tra.

## 22. Kịch bản 2: hai vùng cùng thấy token sau khi logout

Một ứng dụng dùng opaque token ở Orders và Inventory, triển khai trên hai region:

```text
10:00:00 AS revoke token T sau logout.
10:00:01 Gateway EU nhận invalidation.
10:00:02 EU trả 401 cho T.
10:00:04 APAC chưa nhận invalidation, còn cache active tới 10:00:30.
10:00:10 T vẫn gọi Inventory ở APAC thành công nếu không có guard bổ sung.
```

Đây là ví dụ về **revoke propagation gap**.

Hướng giải quyết:

- Đo **mỗi region** thay vì chỉ thử một endpoint.
- Có TTL cache thấp hơn mục tiêu revoke hoặc cơ chế event/invalidation được xác thực.
- Khi region bị mất kết nối với revocation control plane, có policy chuyển sang xác minh trực tiếp hoặc **fail closed** cho thao tác nhạy cảm.
- Nếu dùng token đa audience, đảm bảo mọi RS phù hợp đều nhận trạng thái.
- Không khôi phục `active: true` từ cache cũ sau khi local deny đã áp dụng.

**Logout success ở UI và revoke HTTP 200 chưa đủ để tuyên bố T bị từ chối toàn cầu.**

## 23. Kịch bản 3: DPoP proof bị replay nhưng token chưa chắc bị lộ

RS nhận hai request với **cùng một proof `jti`** trong ngữ cảnh mà chính sách yêu cầu mỗi proof là duy nhất.

Điều RS nên làm:

1. Verify chữ ký proof và token binding theo RFC 9449.
2. Kiểm tra `htu`, `htm`, `iat`, `ath`, nonce nếu có, và freshness.
3. Từ chối proof lặp khi vi phạm chính sách.
4. Ghi một tín hiệu **proof replay** có nguồn tin cậy; tương quan với client version, network và các lỗi khác.
5. Chỉ revoke toàn token/grant nếu mức rủi ro/policy yêu cầu; không đồng nhất lỗi retry proof của client với compromise chắc chắn.
6. Kiểm tra proof replay cache trên nhiều RS replicas để tránh attacker chuyển request qua node khác.

Một Bearer access token thông thường được dùng lặp lại qua nhiều request **không** tương đương với DPoP proof lặp `jti`.

## 24. Kịch bản 4: refresh token bị reuse do race

BFF có hai replica không dùng distributed coordination:

```text
Replica A đọc RT1, gọi refresh.
Replica B cũng đọc RT1, gọi refresh.
AS xử lý A, cấp RT2; RT1 hết hiệu lực.
AS nhận B với RT1 -> reuse detected.
```

AS có thể áp policy revoke token family vì không thể phân biệt chắc attacker với client lỗi.

Phòng ngừa:

- Distributed single-flight refresh.
- Token-store versioning, compare-and-swap, lease fencing.
- Atomic update của access/refresh token mới.
- Không retry cùng RT sau timeout mà không xét trạng thái không chắc chắn.
- Kiểm thử đa replica/đa tab để không tự gây báo động.
- Xử lý reuse ở AS như tình huống bảo mật nghiêm túc, **không tắt detection vô điều kiện**.

## 25. Ma trận kiểm thử vô hiệu token nghi ngờ

| Test case | Kết quả mong đợi |
| --- | --- |
| Một Bearer AT xuất hiện nhiều lần trên request hợp lệ | **Không** tự coi là replay và revoke |
| Token thực bị xác minh lộ trong log công khai | Kích hoạt incident policy, revoke/chặn phù hợp |
| Event nghi ngờ từ nguồn không xác thực | Không được điều khiển revocation |
| Một IP mới nhưng hành vi bình thường | Không auto revoke theo heuristic đơn độc |
| Nhiều tín hiệu yếu tương quan thành mức cao | Risk engine áp policy có audit và giới hạn phạm vi |
| Token active nhưng audience sai | RS từ chối dù không có suspicion |
| Token active, audience đúng nhưng thiếu scope | 403 thiếu scope |
| Token active/scope đúng nhưng khác tenant | Từ chối object access |
| AS revoke access token T | Introspection mới trả inactive theo policy |
| RFC 7009 revoke token không tồn tại | Endpoint không rò rỉ thông tin tồn tại token |
| RFC 7009 trả HTTP 200 | Không tự kết luận mọi RS đã deny |
| AS chỉ hỗ trợ revoke RT, không revoke AT trực tiếp | Hệ thống ghi nhận giới hạn và giải pháp bù |
| Revoke AT nhưng RT còn hợp lệ | Phát hiện rủi ro issuance lại; policy xử lý RT |
| Revoke RT/grant nhưng AT cũ vẫn active theo AS | Không giả định cascade, kiểm thử tại RS |
| Revocation event gửi trùng | Idempotent, không gây sai trạng thái |
| Revocation event đến đảo thứ tự | Stale event không hồi sinh token |
| Response introspection active cũ đến sau deny event | Deny overlay thắng, RS từ chối |
| RS cache active 60 giây, token còn `exp` 10 giây | Cache không vượt hạn token |
| Token bị revoke trong khi cache active | Đo revoke-to-deny SLO |
| Gateway EU đã nhận revoke, APAC chưa nhận | Kiểm thử phát hiện propagation gap |
| Region mất kết nối control plane | Áp fail-closed/revalidation theo policy route |
| AS introspection HTTP 200, `active: false` | Từ chối |
| AS introspection HTTP 200, `active: "false"` | Không ép kiểu thành boolean hợp lệ |
| AS timeout và không có cache hợp lệ | Không cấp quyền; dependency error |
| AS timeout nhưng cache còn hạn đúng caller context | Chỉ dùng theo policy, vẫn kiểm tra aud/scope |
| Token đã local deny nhưng AS cache trả active cũ | Deny có thẩm quyền vẫn được ưu tiên |
| Token đã revoked nhưng detector hạ mức suspicion | Không tự re-activate credential cũ |
| Refresh token RT1 được rotation thành RT2, RT1 bị dùng lại | AS áp reuse policy và đánh giá family/grant |
| Hai BFF replicas refresh RT1 cùng lúc | Test phát hiện race; coordination chặn tái diễn |
| Response refresh bị mất sau khi AS đã xử lý | Client không retry RT cũ vô hạn |
| Same DPoP proof `jti` được replay | RS từ chối proof lặp theo RFC/profile |
| Same access token với các DPoP proof hợp lệ riêng biệt | Không nhầm reuse token với proof replay |
| DPoP proof có `ath` sai | Từ chối sender binding |
| DPoP proof sai `htu`/`htm` | Từ chối |
| Token DPoP-bound thiếu proof | Từ chối dù token active |
| mTLS-bound token không kèm cert/key phù hợp | Từ chối |
| Sender private key bị lộ | Rotate/revoke binding/token theo incident policy |
| Token đa audience bị revoke | Tất cả audience/RS liên quan áp trạng thái |
| Gateway gửi identity header nhưng backend bị gọi trực tiếp | Backend chặn spoof/bypass |
| Security-action API bị user bình thường gọi để revoke token người khác | Bị từ chối |
| Risk event chứa raw access token ở audit log | Security test phát hiện và loại bỏ |
| AS trả inactive, frontend tự refresh liên tục | Client giới hạn retry, xử lý re-auth |
| Request thanh toán đã commit trước khi revoke | Không báo “revoke đã hoàn tác”; xử lý nghiệp vụ riêng |
| Token mới được cấp trong lúc grant đang revoke | Fencing/reconciliation xử lý issuance race |
| Revocation request retry sau timeout | Idempotent/bounded, không log credential |
| Cấp token mới cho user sau false positive | Yêu cầu xác thực phù hợp; không bật lại token đã revoke |

Các phép kiểm thử cần chạy trên **request thực qua từng gateway/Resource Server**, với fake clock, AS timeout, cache TTL, delay/reorder event, nhiều replica, sender-constrained token và workload refresh đồng thời. Việc chỉ kiểm tra trạng thái trong database AS chưa chứng minh được token đã bị chặn trên đường API.

## 26. Vận hành, metrics và cảnh báo

Những chỉ số nên được theo dõi:

- **Số event nghi ngờ** theo loại và mức confidence.
- **Số token bị block/revoke** theo issuer, client, tenant và policy reason đã được tổng hợp an toàn.
- **False-positive rate** và kết quả review, tránh khóa nhầm hàng loạt.
- **Revoke-to-deny latency** theo RS/region ở p95/p99 hoặc theo SLO đã công bố.
- **Tỷ lệ cache hit/miss**, cache active bị invalidation và số stale introspection response bị bỏ.
- **Refresh-token reuse detections** phân biệt với lỗi do concurrency.
- **DPoP proof replay/nonce errors** và sender-binding failures.
- **Số token bị trình lại sau revoke** theo fingerprint an toàn.
- **AS/introspection 401/403/5xx**, tách caller auth với token inactive.
- **Pending revocation task**, dead-letter/retry backlog và độ trễ propagation.
- **Client token issuance sau session/grant fencing** để phát hiện race.
- **Các API/region chưa áp revocation theo SLO**, đặc biệt sau failover.

### 26.1. Alert fatigue và quyền riêng tư

Không cần cảnh báo pager cho mỗi lần user đổi IP hoặc refresh token timeout. Hãy phân loại severity, correlation và blast radius. Dữ liệu mạng/thiết bị cần lưu trong giới hạn mục đích, thời gian và quyền truy cập. **Audit bảo mật không phải lý do để log access token thô**.

## 27. Checklist thiết kế vô hiệu token nghi ngờ

1. **Định nghĩa replay cho từng loại credential:** Bearer AT reuse bình thường; RT reuse, DPoP proof replay và token theft là những tình huống khác nhau.
2. **Xác minh nguồn tín hiệu:** không cho request/event không tin cậy trực tiếp điều khiển revocation.
3. **Phân loại confidence và severity:** heuristic yếu cần correlation/review, tránh DoS do false positive.
4. **Chọn scope thu hồi:** AT, RT family, grant, session, client credential hay key, theo mức compromise.
5. **Có trạng thái có thẩm quyền tại AS:** `active: false` sau revoke khi introspection mới theo policy.
6. **Thực hiện RFC 7009 đúng giao thức** khi thích hợp: caller authentication, HTTPS, token và token type hint; không đoán cascade.
7. **Đồng bộ revoke đến RS/gateway:** TTL hữu hạn, invalidation đáng tin, deny overlay nếu yêu cầu chặn sớm.
8. **Ưu tiên deny trước cached allow:** event phiên bản mới/tombstone không bị response introspection cũ ghi đè.
9. **Đảm bảo cache không vượt `exp`:** dùng hạn token và mục tiêu revoke-to-deny SLO.
10. **Fail closed khi thiếu bằng chứng:** AS, cache hoặc risk-state dependency lỗi không được mặc định ALLOW.
11. **Không quên audience, scope và object authorization:** token active không mặc nhiên có quyền.
12. **Bảo vệ refresh-token rotation:** single-flight, distributed CAS/fencing, reuse handling và atomic token store.
13. **Hỗ trợ sender-constrained token:** DPoP proof validation/replay cache và mTLS certificate binding khi áp dụng.
14. **Ngăn gateway bypass:** chỉ tin context từ thành phần đã xác thực, không tin header browser tự khai.
15. **Hạn chế quyền security-action API:** phân quyền tenant/client, audit operation ID và rate limit.
16. **Không hồi sinh credential đã revoke:** cấp token mới qua luồng tin cậy sau khi đánh giá an toàn.
17. **Quản lý request đã thực hiện:** revoke không rollback transaction; có idempotency và xử lý nghiệp vụ riêng.
18. **Bảo vệ logs và telemetry:** dùng fingerprint dẫn xuất an toàn; không log Bearer/refresh token.
19. **Kiểm thử race và propagation:** multi-region, delayed event, stale cache, AS outage, token issuance race.
20. **Đo hiệu lực thực tế:** revoke-to-deny tại các RS quan trọng thay vì chỉ dựa vào HTTP 200 của revocation endpoint.

**Kết luận:** **Vô hiệu token nghi ngờ** là một hoạt động có nhiều lớp: **phát hiện tín hiệu đáng tin**, **đánh giá rủi ro**, **chọn phạm vi chặn/thu hồi**, **cập nhật trạng thái có thẩm quyền tại Authorization Server**, rồi **bảo đảm Resource Server không tiếp tục chấp nhận token qua cache hoặc đường bypass**. Với opaque token, introspection là phương tiện quan trọng để RS thấy `active: false`, nhưng bản thân opaque token **không ngăn một chuỗi Bearer bị replay**. Refresh-token rotation, DPoP/mTLS, cache invalidation, session fencing và kiểm tra quyền tài nguyên phải được thiết kế nhất quán để token bị nghi ngờ không tiếp tục mở quyền ngoài chính sách, đồng thời tránh khóa nhầm hàng loạt người dùng hợp lệ.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access/refresh token, client và các grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách trình Bearer token và `invalid_token`, `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** endpoint thu hồi token, caller auth và phản hồi.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp` và trạng thái opaque token.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** token ràng buộc chứng chỉ.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** audience/resource đích của access token.
- **RFC 8693 — OAuth 2.0 Token Exchange:** mô hình ủy nhiệm, audience và cấp token khác.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof `jti`, `htm`, `htu`, `ath` và sender constraint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** bảo vệ refresh token, xử lý replay và khuyến nghị OAuth Security BCP.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** phân quyền trên từng resource.
- **OWASP Logging Cheat Sheet:** tránh ghi credential và dữ liệu nhạy cảm vào log.
