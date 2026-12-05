# Endpoint thu hồi token trong OAuth 2.0: RFC 7009, opaque token và hiệu lực tại Resource Server

Trong chương **Revocation** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này tập trung vào **endpoint thu hồi token** (*token revocation endpoint*): giao diện để OAuth client có quyền yêu cầu **Authorization Server (AS)** vô hiệu hóa một access token hoặc refresh token trước khi token hết hạn. Chuẩn chính là **RFC 7009 — OAuth 2.0 Token Revocation**.

Bài học đặt endpoint thu hồi vào hệ thống sử dụng **opaque access token**. Token không tự mang trạng thái mà Resource Server (RS) có thể tin cậy đọc được từ chuỗi; AS quản lý trạng thái, còn RS thường xác minh qua **RFC 7662 Token Introspection**. Vì vậy, một yêu cầu thu hồi thành công ở AS chỉ thực sự bảo vệ API khi **đường introspection, bản sao dữ liệu, cache và chính sách của RS** cùng tôn trọng trạng thái mới.

**Mục tiêu sau bài học:**

1. Biết endpoint thu hồi dùng để làm gì, ai được gọi và gửi HTTP request theo RFC 7009.
2. Phân biệt `token`, `token_type_hint`, client authentication và token type `Bearer`.
3. Hiểu lý do RFC 7009 trả **`200 OK` cả cho token không hợp lệ/đã thu hồi**, và khi nào xuất hiện lỗi `unsupported_token_type` hoặc `503`.
4. Phân biệt tác động khi thu hồi **access token**, **refresh token**, authorization grant và session đăng nhập.
5. Thiết kế lưu trạng thái revoked có thẩm quyền, không cho token bị “hồi sinh” qua replica/cache.
6. Phân tích **độ trễ thu hồi end-to-end** khi RS cache kết quả introspection.
7. Xử lý lỗi mạng, retry, audit, bảo vệ credential và kiểm thử mà không biến endpoint thành công cụ dò token.

## 1. Token revocation giải quyết vấn đề nào?

Một access token thường có **thời hạn**. Nếu chỉ chờ `exp` hoặc `expires_at`, token bị mất cắp vẫn có thể được dùng cho tới khi hết hạn, trong phạm vi audience, scope và quyền tài nguyên.

**Revocation** cho phép AS quyết định một token **không còn hiệu lực trước thời điểm hết hạn**.

Ví dụ:

```text
10:00:00  AS cấp opaque access token T
          lifetime = 900 giây; hết hạn 10:15:00
          audience = reports-api
          scope    = reports:read

10:04:00  Worker nghi token T đã lộ trong log
10:04:10  Client/operator yêu cầu thu hồi T tại AS
10:04:11  AS ghi quyết định revoked thành công

Từ sau thời điểm thu hồi có hiệu lực theo hợp đồng:
          introspection mới của T phải dẫn tới inactive,
          kể cả 10:15:00 chưa tới.
```

Đây là lý do expiry và revocation cần được thiết kế cùng nhau. **Expiry** đặt giới hạn thời gian đã biết trước; **revocation** xử lý sự kiện làm credential cần mất hiệu lực sớm.

### Các tình huống thực tế

- Người dùng bấm “Ngắt kết nối ứng dụng” và client thu hồi token đang nắm giữ.
- Ứng dụng đăng xuất, không muốn tiếp tục dùng refresh token cũ.
- Quản trị viên phát hiện access token bị ghi vào log hoặc vô tình chia sẻ.
- Một thiết bị bị mất và những credential tương ứng cần được vô hiệu hóa.
- Một OAuth client ngừng hoạt động hoặc bị rút quyền truy cập.
- Security incident yêu cầu khóa grant hoặc toàn bộ token có liên quan theo policy.

**Không phải mọi tình huống đều giải quyết chỉ bằng việc gọi `/revoke` một lần.** Nếu phải thu hồi hàng loạt token, khóa client hoặc chấm dứt session đăng nhập, AS có thể cần cơ chế quản trị và chính sách revoke theo grant/chủ thể riêng.

## 2. Revocation endpoint nằm ở đâu trong OAuth?

Các thành phần:

| Thành phần | Trách nhiệm |
| --- | --- |
| **OAuth Client** | Giữ credential được cấp và yêu cầu AS thu hồi token mình được phép quản lý |
| **Authorization Server (AS)** | Xác thực caller, xác minh quyền thu hồi, cập nhật trạng thái token/grant và trả kết quả theo RFC 7009 |
| **Revocation Endpoint** | Giao diện HTTP do AS cung cấp cho yêu cầu thu hồi |
| **Token/Grant Store** | Nguồn trạng thái hoặc một phần nguồn có thẩm quyền về token, thời hạn và quyết định revoked |
| **Introspection Endpoint** | Giao diện AS cho RS hỏi token còn active không, theo RFC 7662 |
| **Resource Server (RS)** | Kiểm tra token và quyền tài nguyên; có thể cache introspection theo giới hạn |
| **Gateway/Replica/Cache** | Có thể tăng hiệu năng nhưng phải kiểm soát trạng thái cũ và quyền đọc/ghi |

**Revocation endpoint khác introspection endpoint.** Client được phép gọi revocation để **yêu cầu thay đổi trạng thái**; RS dùng introspection để **đọc trạng thái** phục vụ xác thực request.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token / Grant Store
    participant RS as Resource Server

    C->>AS: POST /oauth2/revoke + token + client auth
    AS->>AS: Xác thực caller, kiểm tra quyền thu hồi
    AS->>DB: Cập nhật token hoặc grant sang trạng thái revoked
    DB-->>AS: Commit trạng thái
    AS-->>C: 200 OK (không tiết lộ token tồn tại hay không)

    C->>RS: API request nếu còn bản sao token cũ
    RS->>AS: POST /oauth2/introspect khi cần kết quả mới
    AS->>DB: Đánh giá trạng thái, expiry, revocation
    DB-->>AS: Token không hoạt động
    AS-->>RS: 200 OK + active=false
    RS-->>C: 401 invalid_token
```

Sơ đồ minh họa trường hợp introspection **đọc được trạng thái mới**. Nếu RS hoặc AS đang dùng cache/replica cũ thì có thể tồn tại **cửa sổ chấp nhận token đã thu hồi**, được phân tích ở các phần sau.

## 3. Chuẩn RFC 7009 quy định request như thế nào?

RFC 7009, mục 2.1, quy định client gửi **HTTP POST** tới revocation endpoint với payload **`application/x-www-form-urlencoded`**.

Một request minh họa:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_AUTHENTICATION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_TOKEN>&token_type_hint=access_token
```

Trong request thật, placeholder phải được thay bằng dữ liệu đã được **form-encode chính xác**. Các trường:

| Tham số | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| `token` | **REQUIRED** | Giá trị access token hoặc refresh token mà caller muốn thu hồi |
| `token_type_hint` | **OPTIONAL** | Gợi ý loại credential để AS tra cứu, chẳng hạn `access_token` hoặc `refresh_token` |
| Client authentication | Theo loại client và hợp đồng AS | Chứng minh caller là client được phép yêu cầu thao tác |

**Không dùng HTTP GET để thu hồi token.** Không đặt token vào query string vì URL dễ đi vào access log, browser history, tracing hoặc các thành phần trung gian.

### 3.1. Revocation endpoint dùng TLS

Client phải truy cập AS qua **TLS** và kiểm tra chứng chỉ/danh tính máy chủ. Đây là request chứa credential nhạy cảm. Không cho client tự thay endpoint revocation bằng URL đến từ một trang web, một token opaque hoặc một header không tin cậy.

AS có thể công bố URL revocation qua **Authorization Server Metadata theo RFC 8414**, nếu hỗ trợ. Chỉ sử dụng metadata của **issuer đã được chấp nhận và xác minh**; không coi discovery từ một URL bất kỳ là nguồn tin cậy.

### 3.2. Form encoding là yêu cầu bảo mật và tương thích

Không ghép chuỗi bằng cách cộng trực tiếp raw token:

```typescript
// SAI nếu token chứa +, &, = hoặc ký tự cần escape:
const bodyWrong = "token=" + rawAccessToken;
```

Đặc biệt trong `application/x-www-form-urlencoded`, dấu `+` được giải mã thành dấu cách. Một token opaque chứa `+` có thể bị thay đổi nếu không form-encode.

Nên dùng thư viện encoding chuẩn:

```typescript
const body = new URLSearchParams();
body.set("token", rawAccessToken);
body.set("token_type_hint", "access_token");

// Dấu + trong raw token sẽ được form-encode thành %2B.
const encodedBody = body.toString();
```

**Raw token phải được bảo toàn chính xác từ client tới AS.** Token là chuỗi phân biệt hoa/thường, không được trim, lowercase, Unicode-normalize hoặc decode/re-encode tùy ý.

### 3.3. Chỉ revocation token thuộc quyền caller

Revocation không phải công cụ để client vô hiệu token của **mọi** người dùng hoặc ứng dụng. AS phải xác định caller được quyền thu hồi credential nào theo đăng ký client và policy. Việc gắn `client_id` vào request **không phải bằng chứng sở hữu token**; AS phải xác thực và kiểm tra phía server.

## 4. Client authentication khi gọi revocation endpoint

RFC 7009 yêu cầu áp dụng xác thực client khi thích hợp, phù hợp với mô hình của RFC 6749.

### 4.1. Confidential client

Một backend/workload có thể dùng các phương thức được AS hỗ trợ:

- `client_secret_basic` qua HTTP Authorization khi cấu hình phù hợp.
- `private_key_jwt`: ký client assertion bằng private key.
- `tls_client_auth` hoặc `self_signed_tls_client_auth`: xác thực bằng mTLS, theo RFC 8705.
- Phương thức khác theo profile và metadata đã đăng ký.

Ví dụ `client_secret_basic` dùng Basic header qua TLS. **Basic header này chứa credential xác thực OAuth client**, không phải bearer access token bị thu hồi.

### 4.2. Public client

Public client như ứng dụng browser hoặc mobile không thể giữ client secret dài hạn như backend confidential client. AS áp dụng yêu cầu nhận dạng và kiểm soát quyền phù hợp với public client và loại token được cấp. **Không gắn một client secret công khai trong SPA/mobile rồi coi request revoke đã được xác thực mạnh.**

Việc AS hỗ trợ revocation cho public client, cách gắn token với client và các biện pháp chống lạm dụng cần được định nghĩa trong hợp đồng bảo mật của AS.

### 4.3. AS phải kiểm tra cả quyền sở hữu token

Hai bước cần phân biệt:

1. **Caller authentication/identification:** ai đang gọi?
2. **Revocation authorization:** caller đó có được thu hồi **token này** không?

Nếu client A cố gửi token do client B sở hữu:

```text
caller client_id = orders-web
token issued_to  = billing-worker

=> Không được thu hồi token của billing-worker
   chỉ vì orders-web biết chuỗi token.
```

Nếu chỉ cần biết một token là có thể thu hồi token của client khác, revocation endpoint trở thành công cụ **denial of service**.

**Không dùng token được nộp trong tham số `token` làm credential xác thực caller khi policy yêu cầu client authentication độc lập.** Token cần thu hồi và credential chứng minh quyền thu hồi có vai trò khác nhau.

## 5. `token_type_hint`: gợi ý tra cứu, không phải bằng chứng

RFC 7009 định nghĩa `token_type_hint` là tham số tùy chọn. Giá trị thường gặp:

- `access_token`: client đang gửi access token.
- `refresh_token`: client đang gửi refresh token.

Ví dụ:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_TOKEN>&token_type_hint=refresh_token
```

**`token_type_hint` không tương đương với `token_type` trong token response.**

| Trường | Nơi xuất hiện | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `token_type_hint` | Revocation request, introspection request | `access_token`, `refresh_token` | Gợi ý AS nên tìm credential ở đâu |
| `token_type` | Token endpoint response | `Bearer`, `DPoP` | Cơ chế client trình bày access token |
| `token_type` | Introspection response nếu có | `Bearer` | Metadata về token type theo RFC 6749 |
| `active` | Introspection response | `true` / `false` | Trạng thái token theo AS |

AS **có thể bỏ qua hint** và tra cứu theo quy tắc của mình. Hint không chứng minh token đã được cấp, còn hiệu lực hoặc thuộc client đang gọi. Với giá trị hint không đúng nhưng token hợp lệ, AS vẫn cần áp dụng chính sách tìm kiếm theo RFC và cách hỗ trợ token types thực tế.

**Không phân quyền dựa trên `token_type_hint=refresh_token`.** Đó là dữ liệu do caller tự khai; AS phải xác định credential thực từ trạng thái có thẩm quyền.

## 6. Phản hồi thành công: `200 OK` ngay cả với token không hợp lệ

Điểm quan trọng nhất của RFC 7009: revocation endpoint trả **HTTP `200 OK`** khi token đã được thu hồi thành công **hoặc** khi client gửi một token không hợp lệ/không còn được biết tới trong ngữ cảnh được phép.

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Length: 0
```

**Không nên trả một JSON mô tả token có tồn tại, thuộc ai, trước đó active hay không.**

### Vì sao cùng mã `200`?

Nếu response khác nhau cho token thật và token không tồn tại, bên gọi có thể sử dụng endpoint như một **oracle dò token**. Việc giữ kết quả giống nhau giúp hạn chế tiết lộ thông tin.

| Đầu vào của client | Kết quả thường thấy khi request hợp lệ và caller được xử lý | Có thể suy ra điều gì từ 200? |
| --- | --- | --- |
| Token active, caller được phép revoke | `200 OK` | Yêu cầu đã được xử lý; không nhận metadata |
| Token đã revoke trước đó | `200 OK` | Không biết token từng tồn tại |
| Token đã hết hạn/không được AS nhận ra | `200 OK` | Không biết token từng tồn tại |
| Token ngẫu nhiên không hợp lệ | `200 OK` | Không có bằng chứng token đã tồn tại |
| Credential client không hợp lệ | Lỗi client authentication | Không phải revocation thành công |
| Loại token không được hỗ trợ | Có thể lỗi `unsupported_token_type` | Cần sửa tích hợp, không giả định đã revoke |

**`200` xác nhận thao tác được AS xử lý theo ngữ nghĩa revocation, không phải bằng chứng token đã active trước đó.** Không có chuyện client phải introspect lại mọi token để chứng minh chúng từng hợp lệ.

### Tính idempotent đối với phía caller

Gọi thu hồi cùng một token nhiều lần **không nên làm token hồi sinh**, và các request hợp lệ có thể cùng nhận `200`. Điều này giúp client retry an toàn khi không chắc response đầu tiên đã đến.

Tuy nhiên, **idempotent về kết quả trạng thái** không thay thế xác thực/ủy quyền caller: một client không hợp lệ hoặc request sai hợp đồng vẫn có thể bị AS từ chối.

## 7. Phản hồi lỗi: phân biệt lỗi request với trạng thái token

Một số trường hợp không phải revocation thành công:

| Tình huống | Hành vi cần hiểu |
| --- | --- |
| Thiếu tham số `token` bắt buộc | Request sai, thường lỗi `invalid_request` |
| Confidential client xác thực sai | Lỗi `invalid_client` hoặc từ chối ở tầng TLS/mTLS |
| AS không hỗ trợ thu hồi loại token được gửi | `unsupported_token_type` theo RFC 7009 |
| AS bị outage, quá tải hoặc không ghi được trạng thái | HTTP 5xx, có thể `503 Service Unavailable` |
| Revocation URL sai hoặc TLS certificate không đáng tin | Lỗi kết nối/cấu hình; không coi đã revoke |
| HTTP 200 với response rỗng | Kết quả revocation endpoint bình thường |
| HTTP 200 với token đã không tồn tại | Không phải lỗi; tránh tiết lộ sự tồn tại |

### Lỗi `unsupported_token_type`

RFC 7009 bổ sung mã lỗi `unsupported_token_type` khi AS không hỗ trợ thu hồi loại token được yêu cầu.

Ví dụ minh họa:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_token_type"
}
```

**Không suy rằng giá trị `token_type_hint` đơn lẻ luôn quyết định lỗi này**. AS phải dựa trên khả năng hỗ trợ và xử lý token thực tế theo chuẩn/hợp đồng, không mặc định từ chối chỉ vì hint của caller không trùng với token được lưu.

### Trường hợp `503 Service Unavailable`

RFC 7009 thảo luận tình huống server không thể xử lý revocation tạm thời. Khi nhận `503`, client **không được giả định token đã bị thu hồi**; token có thể vẫn tồn tại và còn hiệu lực tại AS/RS. Có thể retry sau một khoảng trễ thích hợp, có giới hạn và tuân thủ chỉ dẫn `Retry-After` nếu có.

**Đừng đồng nhất “mạng timeout” với “AS đã xác nhận revoke thất bại”.** Có thể request đã được commit nhưng response bị mất. Client cần xử lý trạng thái **không chắc chắn** thay vì khẳng định đã revoked hoặc vẫn active.

## 8. Thu hồi access token và refresh token: tác động không hoàn toàn giống nhau

Một OAuth grant có thể tạo nhiều credential:

```text
Authorization Grant G
   |
   +-- Refresh Token R
   |
   +-- Access Token A1 (lifetime 15 phút)
   +-- Access Token A2 (nếu sau đó được cấp/rotate)
```

**Thu hồi một token có thể ảnh hưởng token khác tùy loại token và chính sách AS.** Đây là khác biệt quan trọng để không tạo ra kỳ vọng bảo mật sai.

### 8.1. Khi thu hồi refresh token

Nếu client thu hồi `R`, AS phải ngăn `R` được sử dụng để xin token mới. Theo **RFC 7009**, khi AS hỗ trợ thu hồi access token, AS **SHOULD** cũng vô hiệu hóa các access token dựa trên cùng authorization grant trong trường hợp refresh token bị revoke.

Cần lưu ý:

- `SHOULD` là khuyến nghị chuẩn có trọng lượng, không có nghĩa **mọi AS triển khai đều thực hiện cascade như nhau trong mọi cấu hình**.
- Quan hệ token–grant phải được AS lưu hoặc tái dựng tin cậy.
- Cache/replica có thể tạo **độ trễ quan sát** tại RS sau khi AS đã cập nhật trạng thái.
- Client phải kiểm thử chính sách cascade thực tế thay vì tự cho rằng logout/revoke refresh token làm mọi access token mất hiệu lực tức thì ở mọi API.

### 8.2. Khi thu hồi access token

Nếu client thu hồi access token `A1`, AS phải làm `A1` không thể tiếp tục được chấp nhận theo chính sách. Với refresh token liên quan, **RFC 7009 cho phép AS MAY thu hồi refresh token tương ứng**, nhưng không bắt buộc mọi AS phải làm như vậy.

Hệ quả: `A1` bị revoke **không nhất thiết** ngăn client dùng refresh token `R` còn hiệu lực để xin `A2`.

### Bảng quan hệ

| Thao tác | Kết quả chính | Tác động tới token khác |
| --- | --- | --- |
| Revoke access token `A1` | `A1` inactive theo AS | AS **MAY** revoke refresh token tương ứng, tùy policy |
| Revoke refresh token `R` | `R` không thể refresh | AS hỗ trợ revoke access token **SHOULD** vô hiệu access token cùng grant |
| Revoke toàn bộ grant `G` bằng cơ chế quản trị | Grant không còn được sử dụng theo policy | Cần quy định rõ token nào bị vô hiệu và khi nào |
| Đăng xuất phiên ứng dụng | Client xóa trạng thái sử dụng credential | Không tự bảo đảm AS revoke mọi token nếu chưa gọi và được xử lý |
| Khóa OAuth client | Có thể chặn cấp token mới | Hiệu lực của access token đã cấp phụ thuộc AS policy |

**Chú ý:** một response `200 OK` của revocation endpoint không tự cung cấp danh sách những token liên quan đã bị thu hồi. Cần tài liệu hóa và kiểm thử server-side policy.

## 9. Revocation không đồng nghĩa logout, expiry hay introspection

| Cơ chế | Chức năng | Ai thường gọi? | Có làm thay đổi trạng thái token? |
| --- | --- | --- | --- |
| **Expiry** | Token hết thời hạn dự kiến | AS/RS áp dụng theo thời gian | Có về mặt hiệu lực, không cần thao tác ghi |
| **Revocation (RFC 7009)** | Yêu cầu token bị vô hiệu trước hạn | OAuth client được phép | Có, theo trạng thái/policy AS |
| **Introspection (RFC 7662)** | Hỏi token active không và lấy metadata | RS được xác thực/ủy quyền | **Không**, là giao diện xác minh đọc |
| **OAuth token endpoint** | Cấp access token hoặc dùng refresh token | OAuth client | Cấp credential mới; có thể rotation theo policy |
| **Ứng dụng logout** | Kết thúc session local của client | User/client | Không tự revoke token tại AS |
| **OIDC RP-Initiated Logout** nếu có | Điều phối logout phiên của OpenID Provider | RP/client theo OIDC | Không tự đồng nghĩa mọi access token bị thu hồi |
| **Admin grant/session revoke** | Chính sách quản trị vô hiệu nhiều credential | Operator/AS | Tùy hợp đồng hệ thống |

### Một lỗi nghiệp vụ phổ biến

User bấm “Logout”; frontend chỉ xóa access token khỏi memory. Người cầm bản sao token trước đó **vẫn có thể sử dụng** nếu token còn active và RS chấp nhận.

Biện pháp bảo vệ phụ thuộc mô hình:

- Thu hồi token thích hợp qua AS khi policy yêu cầu.
- Xóa credential local và session/cookie liên quan.
- Thu hồi refresh token/grant để ngăn xin token mới.
- Kiểm tra cache/invalidation và thời hạn token còn lại.
- Bảo đảm RS vẫn kiểm tra scope/audience/quyền object khi bearer token bị lộ.

**Xóa credential khỏi trình duyệt không có nghĩa AS đã revoke nó.**

## 10. Nguồn sự thật về trạng thái thu hồi

Với opaque access token, AS thường lưu hoặc truy xuất:

- Định danh tra cứu token không tiết lộ raw bearer token.
- Issuer, client, subject/service principal và grant.
- Scope và audience đã cấp.
- `issued_at`, `expires_at`, `not_before` nếu có.
- Dấu `revoked_at` hoặc trạng thái thu hồi tương đương.
- Version/epoch để ngăn các bản sao ghi đè trạng thái mới.
- Metadata sender constraint khi token bound với mTLS/DPoP.

Một mô hình trạng thái logic:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành hợp lệ
    Issued --> Active: Đến thời gian bắt đầu
    Active --> Expired: Hết expires_at
    Active --> Revoked: Revocation/Policy
    Issued --> Revoked: Revoke trước lúc có hiệu lực
    Issued --> Expired: Hết thời hạn
    Expired --> [*]
    Revoked --> [*]
```

Đây là **sơ đồ trạng thái logic**, không bắt buộc có tất cả giá trị trong một cột. `Expired` có thể là điều kiện tính theo đồng hồ; `Revoked` có thể là tombstone hoặc dấu timestamp trong token/grant store.

### Bất biến quan trọng

**Một token đã bị revoke không được tự chuyển trở lại active vì replica cũ, failover hoặc cleanup.** Nếu muốn cấp quyền lại, client phải xin **token mới** qua flow hợp lệ.

Tương tự, một token đã hết hạn không được active chỉ vì record chưa bị dọn khỏi database.

## 11. Lưu token và revocation an toàn ở AS

AS có thể tạo opaque access token bằng CSPRNG và lưu **định danh tra cứu một chiều**, thay vì raw token trong database/log.

Ví dụ thiết kế:

```text
raw_access_token = base64url_no_padding(CSPRNG(32 bytes))
token_lookup_id  = HMAC_SHA256(token_lookup_secret, raw_access_token)
```

Đây là **lựa chọn kiến trúc minh họa**, không phải RFC 7009 bắt buộc sử dụng HMAC. Khóa tra cứu phải được bảo vệ và quản lý rotation; HMAC domain/issuer nên được ràng buộc đúng để tránh nhầm kho.

### Schema tối giản

```sql
CREATE TABLE oauth_tokens (
    token_lookup_id BYTEA PRIMARY KEY,
    issuer_id       TEXT NOT NULL,
    client_id       TEXT NOT NULL,
    grant_id        TEXT,
    token_kind      TEXT NOT NULL,
    subject_id      TEXT,
    issued_at       TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    state_version   BIGINT NOT NULL DEFAULT 1
);

CREATE INDEX oauth_tokens_by_grant
    ON oauth_tokens (issuer_id, grant_id);

CREATE INDEX oauth_tokens_by_expiration
    ON oauth_tokens (expires_at);
```

`token_kind` có thể là `access_token` hoặc `refresh_token` theo model nội bộ. Nó **không** thay thế `token_type` như `Bearer` trong token endpoint response.

AS thực tế có thể dùng cơ sở dữ liệu quan hệ, key–value store, event log hoặc token registry khác. Mục tiêu là **ra được quyết định có thẩm quyền và nhất quán**, không phải bắt buộc dùng một schema duy nhất.

### Không lưu raw token trong log

Từ request revocation, AS nhận giá trị `token` đủ để tra cứu. Không log body, không lưu raw token vào metric label hoặc error stack. Nếu cần tương quan sự kiện, dùng `token_lookup_id` với quyền truy cập chặt hoặc một audit ID/fingerprint không có tính chất credential.

## 12. Xử lý revocation atomically và không để token “hồi sinh”

Một phương án thu hồi có điều kiện:

```sql
-- :lookup_id được AS tính từ token nhận qua request.
-- :issuer_id và :authenticated_client_id đến từ cấu hình/xác thực
-- đáng tin cậy, không chỉ từ tham số client_id tự khai.

UPDATE oauth_tokens
SET revoked_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE token_lookup_id = :lookup_id
  AND issuer_id = :issuer_id
  AND client_id = :authenticated_client_id
  AND revoked_at IS NULL
RETURNING token_kind, grant_id, state_version;
```

Nếu không có hàng nào cập nhật, có thể token đã revoke, không tồn tại, không thuộc client, hoặc đã bị dọn; **không nên trả chi tiết sự tồn tại của token cho caller chỉ qua response công khai**. AS vẫn phải thực thi authentication/authorization và audit phù hợp.

### Những điều còn thiếu trong SQL ví dụ

- Kiểm tra quyền thu hồi theo **grant, client registration và delegated policy**, không nhất thiết chỉ `client_id`.
- Nếu token là refresh token, thực hiện **cascade policy** trên các access token cùng grant khi áp dụng.
- Kiểm soát transaction isolation, concurrent revoke, failover và replication.
- Đảm bảo không có một retry/consumer cũ **ghi đè `revoked_at` thành NULL**.
- Hỗ trợ token được quản lý ở kho khác hoặc xác thực qua profile khác.
- Giới hạn thời gian giữ tombstone để phục vụ replication/audit mà không lộ credential.

### Sơ đồ transaction khi có cascade theo grant

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Revocation Endpoint
    participant DB as Authoritative Token/Grant Store
    participant EV as Invalidation Channel
    C->>R: POST token=R + client authentication
    R->>R: Xác thực và kiểm tra quyền thu hồi R
    R->>DB: Begin transaction
    R->>DB: Mark refresh token R revoked
    opt Policy revoke access tokens cùng grant
        R->>DB: Mark linked access tokens revoked
    end
    DB-->>R: Commit thành công
    R-->>C: HTTP 200 OK
    R-->>EV: Phát sự kiện invalidate cache (nếu thiết kế)
```

Mô hình commit và xuất sự kiện cần tránh **mất sự kiện giữa transaction và publish**. Có thể dùng **transactional outbox** hoặc cơ chế tương đương. Sự kiện invalidation nên mang ID đã được bảo vệ và version; không phát raw bearer token qua event bus.

**Lưu ý tính tức thời:** quyết định revoke tại nguồn có thẩm quyền có thể commit ngay, nhưng các AS replica và RS cache vẫn có độ trễ. Không tuyên bố “thu hồi tức thì ở mọi RS” khi kiến trúc chưa bảo đảm điều đó.

## 13. Introspection sau revocation: `active=false`

Khi RS nhận một opaque token, RS có thể hỏi AS qua RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ACCESS_TOKEN>&token_type_hint=access_token
```

Nếu AS đã ghi revoked và introspection nhìn thấy trạng thái mới, response thường là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Cần phân biệt hai phản hồi HTTP 200:**

| Endpoint | HTTP 200 nói điều gì? | Nội dung có ý nghĩa gì? |
| --- | --- | --- |
| **Revocation** `/revoke` | AS đã xử lý yêu cầu revocation theo hợp đồng | Thường không có body; không chứng minh token từng tồn tại |
| **Introspection** `/introspect` | AS đã xử lý yêu cầu hỏi trạng thái | `active:false` là **token inactive**, dù HTTP 200 |
| **Resource Server** `/reports` | API request nghiệp vụ thành công | Chỉ khi RS đã xác minh token và quyền |

**Lỗi phổ biến:** thấy introspection trả HTTP 200 rồi coi bearer token hợp lệ. Điều quyết định là trường boolean **`active`** và các kiểm tra tiếp theo, không phải HTTP status 200.

### RS cần kiểm tra những gì?

Ngay cả nếu introspection trả `active:true`, RS phải kiểm tra:

1. Kết quả đến từ **AS đáng tin cậy**, ràng buộc đúng issuer/tenant.
2. Audience phù hợp API hiện tại.
3. Scope đủ cho method và route.
4. `exp`/`nbf` khi có và theo hợp đồng, không dùng token hết hạn.
5. Principal/client có quyền trên **object/tenant**.
6. Sender constraint mTLS/DPoP khi profile yêu cầu.

**Một token active không tự cấp quyền với mọi tài nguyên.** Revocation và authorization là các lớp kiểm soát khác nhau.

## 14. Cache introspection và độ trễ thực thi revocation

Đây là một vấn đề trung tâm của opaque token.

Giả sử:

```text
10:00:00  RS introspect T:
          active=true, exp=10:15:00
          RS cache TTL=30 giây

10:00:05  AS revoke T và commit trạng thái mới
10:00:10  Client gửi T tới RS
          RS vẫn có thể dùng cache active cũ

10:00:30  Cache ở RS hết hạn
          RS introspect lại và nhận active=false
```

**Revocation thành công ở AS không đồng nghĩa mọi RS đã biết ngay.** Khi RS giữ một kết quả `active:true` còn hạn trong cache, nó có thể tiếp tục cho qua những request phù hợp policy cho tới lúc cache được invalidate hoặc hết TTL.

### Công thức TTL active cache

Nếu introspection trả `exp` là Unix seconds:

```text
remaining = exp - trusted_now - safety_margin
effective_ttl = max(0, min(configured_cache_ttl, remaining))
```

Với token chỉ còn 7 giây mà TTL cấu hình 30 giây, RS không được giữ cache active quá expiry. Nếu `exp` thiếu, RS cần một TTL ngắn và hợp đồng rõ, **không suy token không có hạn**.

### Những nguồn làm revoke chậm hơn cache tại RS

1. AS ghi revoke vào primary nhưng **introspection đọc replica chưa đồng bộ**.
2. AS có **cache nội bộ** token/grant state.
3. RS có **cache introspection** chưa hết TTL.
4. Invalidation event đến trễ, mất hoặc xử lý sai thứ tự.
5. API Gateway có lớp token validation cache riêng trước RS.
6. Nhiều vùng triển khai có clock skew, failover hoặc partition.

Độ trễ cuối cùng thường phải đo bằng **thời gian từ revoke commit tới request cuối cùng RS còn chấp nhận token**, không chỉ nhìn một giá trị TTL.

### Bảng chiến lược giảm stale state

| Chiến lược | Lợi ích | Đánh đổi |
| --- | --- | --- |
| RS cache TTL ngắn | Giảm cửa sổ stale active | Tăng tải và latency introspection |
| Không cache trên route nhạy cảm | Kiểm tra trạng thái mới thường xuyên | Phụ thuộc mạnh vào AS availability |
| Invalidation event từ AS | Giảm trễ khi cache có TTL dài hơn | Mất event/đảo thứ tự cần xử lý |
| AS đọc primary hoặc quorum | Giảm replica lag sau revoke | Chi phí và latency cao hơn |
| Token lifetime ngắn | Giảm thời gian tối đa có thể dùng token bị lộ | Tăng nhu cầu xin token mới |
| Sender-constrained token | Giảm khả năng lạm dụng khi chỉ lộ token | Tăng phức tạp mTLS/DPoP |
| Đánh dấu grant/client epoch | Dễ vô hiệu cả nhóm token theo policy | Phải lan truyền epoch và kiểm tra ở mọi đường đọc |

**Không có một tham số TTL đơn lẻ nào bảo đảm “revocation tức thời” cho hệ thống phân tán mà không có contract consistency cụ thể.**

## 15. Negative cache, tombstone và phiên bản trạng thái

### 15.1. Cache `active:false`

RS hoặc AS có thể muốn cache kết quả inactive ngắn để giảm tải khi bị spam token ngẫu nhiên. Nhưng:

- Token **vừa phát hành** có thể bị AS replica trả false inactive do read-after-write lag.
- Cache âm tính quá dài làm trải nghiệm client bị lỗi nhiều hơn.
- Không cache timeout/HTTP 5xx như một kết luận **token inactive đã được AS xác minh**.

Phải phân biệt **negative evidence có thẩm quyền** và **không thể xác minh do hạ tầng**.

### 15.2. Tombstone revocation

Khi xóa token record ngay lúc thu hồi, một replica hoặc event replay lỗi có thể đưa bản ghi active cũ trở lại. Hệ thống có thể lưu **revocation tombstone** hoặc trạng thái `revoked_at` để các read path hội tụ về inactive.

Tombstone cần tồn tại đủ lâu theo TTL token, replication window và recovery policy. Đây là lựa chọn thiết kế; mục tiêu là **token đã revoke không được hồi sinh**.

### 15.3. Version và invalidation

Ví dụ:

```text
token state_version = 8  -> active
revoke commit        -> state_version = 9, revoked=true

Một consumer đến muộn gửi version 8:
  không được ghi đè version 9
```

Version giúp phát hiện cập nhật cũ, nhưng **không thay thế** nguồn đọc nhất quán: replica chưa nhìn thấy version 9 vẫn có thể trả version 8. Cần theo dõi propagation lag và xử lý failover.

## 16. Client nên làm gì khi gọi revoke?

Client cần quản lý **trạng thái local** khác với **trạng thái tại AS**.

### 16.1. Trình tự đề xuất khi logout/disconnect

1. Xác định token/refresh token và grant cần thu hồi theo policy.
2. Ngừng dùng credential đó cho **request mới** tại client ngay khi user/operator yêu cầu hủy.
3. Gửi yêu cầu tới **revocation endpoint đã cấu hình tin cậy**; xác thực client phù hợp.
4. Nếu AS trả `200 OK`, ghi nhận revocation đã được xử lý; **không cần AS tiết lộ token có tồn tại**.
5. Nếu lỗi tạm thời, **không khẳng định đã revoke**; có thể retry có giới hạn theo chính sách, đồng thời không dùng token ở phía client.
6. Xóa credential local theo chính sách sau khi xử lý (hoặc duy trì tối thiểu trong hàng đợi revoke bảo mật nếu cần retry).
7. Nếu cần bảo vệ ngay vì credential bị lộ, thực hiện quy trình incident/admin revoke, không chỉ chờ background retry.

### 16.2. Không giữ token bí mật trong một retry queue không kiểm soát

Để retry khi mạng lỗi, hệ thống có thể cần tạm giữ giá trị token để gửi lại. Token vẫn là **credential** trong khoảng thời gian đó; không đưa vào queue có thể xem bằng dashboard chung, DLQ công khai hoặc message payload không mã hóa/không giới hạn quyền.

Nếu hệ thống có AS-side token ID/grant ID và admin API có thẩm quyền, một số luồng incident có thể revoke bằng định danh nội bộ, tránh phân phát raw token. Điều này phụ thuộc AS, **không phải chuẩn RFC 7009 bắt buộc**.

### 16.3. Không phân biệt success theo trạng thái token cũ

Client không nên tự động gửi introspection bằng một credential không được phép chỉ để xác nhận “token có tồn tại trước khi revoke không?”. Nếu cần kiểm tra hiệu lực thực thi, dùng quy trình monitoring hoặc security test có quyền tại RS/AS.

## 17. Ví dụ TypeScript gọi revocation endpoint an toàn

Đoạn code dưới đây minh họa **HTTP request đúng định dạng** cho một confidential OAuth client dùng Basic client authentication. Trong production, credential cần được cung cấp từ secret manager, không hardcode. Đối với mTLS hoặc `private_key_jwt`, HTTP client phải được cấu hình cơ chế xác thực tương ứng.

```typescript
type TokenKind = "access_token" | "refresh_token";

type RevokeResult =
  | { status: "acknowledged" }
  | { status: "retryable"; httpStatus?: number }
  | { status: "rejected"; httpStatus: number };

type RevokeInput = {
  token: string;                 // Không bao giờ log giá trị này
  tokenTypeHint?: TokenKind;
  revocationEndpoint: string;    // URL tin cậy đã cấu hình
  clientBasicAuthorization: string; // "Basic ..." từ secrets bảo mật
  signal?: AbortSignal;
};

async function revokeToken(input: RevokeInput): Promise<RevokeResult> {
  if (
    !input.revocationEndpoint.startsWith("https://") ||
    input.token.length === 0 ||
    !input.clientBasicAuthorization.startsWith("Basic ")
  ) {
    throw new Error("Invalid revocation configuration");
  }

  // Form encoder chuẩn giữ đúng token, kể cả dấu + / = &.
  const form = new URLSearchParams();
  form.set("token", input.token);
  if (input.tokenTypeHint) {
    form.set("token_type_hint", input.tokenTypeHint);
  }

  let response: Response;
  try {
    response = await fetch(input.revocationEndpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": input.clientBasicAuthorization,
        "Accept": "application/json"
      },
      body: form.toString(),
      redirect: "error",
      cache: "no-store",
      signal: input.signal
    });
  } catch {
    // Network error/timeout: không biết AS đã commit revoke hay chưa.
    // Caller phải ngừng dùng token local và retry theo policy.
    return { status: "retryable" };
  }

  if (response.status === 200) {
    // Cả token không tồn tại và token vừa revoke đều nhận 200.
    return { status: "acknowledged" };
  }

  if (response.status === 503 || response.status >= 500) {
    return {
      status: "retryable",
      httpStatus: response.status
    };
  }

  // invalid_client, invalid_request, unsupported_token_type...
  // Không in request body, Authorization hoặc raw token khi báo lỗi.
  return {
    status: "rejected",
    httpStatus: response.status
  };
}
```

### Giới hạn cần bổ sung trong production

- URL tin cậy phải được lấy từ **issuer configuration/metadata đã xác minh và allowlist**, không chỉ kiểm tra prefix HTTPS. Chặn redirect là biện pháp phụ để không rò token tới endpoint khác.
- Cần **timeout hữu hạn** và xử lý hủy request, bounded retries/backoff/jitter, rate limits, và xử lý `Retry-After` khi phù hợp.
- Validate runtime type và kích thước token/credential; không truyền nguyên `RevokeInput` cho logger.
- `fetch` mặc định không biểu diễn cấu hình mTLS cho mọi runtime. Khi dùng mTLS, cấu hình certificate/key theo HTTP transport hỗ trợ và TLS trust policy.
- `acknowledged` nghĩa request được AS xử lý theo semantics 200, **không phải bằng chứng token từng active**, và không phải bảo đảm mọi RS cache đã invalidated.
- Trong ứng dụng nhiều instance, trạng thái logout và hàng đợi retry phải được đồng bộ/kiểm soát phù hợp.
- **Không** dùng HTTP status của revocation response để suy quyền truy cập của một API resource.

### Ví dụ cách dùng

```typescript
const outcome = await revokeToken({
  token: tokenToRevoke,
  tokenTypeHint: "refresh_token",
  revocationEndpoint: trustedIssuerRevocationUrl,
  clientBasicAuthorization: secureClientAuthHeader
});

if (outcome.status === "acknowledged") {
  // Ngừng dùng credential đã chọn. Dữ liệu local xóa theo policy.
} else if (outcome.status === "retryable") {
  // Không dùng token local nữa; ghi nhận pending revocation an toàn.
} else {
  // Báo lỗi cấu hình/quyền với thông tin không chứa secret.
}
```

Các biến `tokenToRevoke`, `trustedIssuerRevocationUrl` và `secureClientAuthHeader` là dữ liệu được ứng dụng cung cấp từ nguồn tin cậy; ví dụ không tự triển khai quản lý secret.

## 18. Lỗi mạng, timeout và retry: không được báo revoke thành công quá sớm

Một failure mode quan trọng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Revocation Endpoint
    participant DB as Token Store
    C->>AS: POST /revoke token T
    AS->>DB: Ghi T revoked và commit
    DB-->>AS: OK
    AS--xC: Response bị mất do mạng
    Note over C: Client không biết server đã commit hay chưa
    C->>AS: Retry cùng request theo policy
    AS->>AS: T đã revoked hoặc không còn tồn tại
    AS-->>C: 200 OK
```

Nhờ hành vi `200` giống nhau cho token đã revoke/không hợp lệ, client có thể retry mà không cần biết trạng thái trước đó. Nhưng retry cần:

- Số lần có giới hạn.
- Backoff và jitter phù hợp khi AS quá tải.
- Không dùng token đã bị người dùng yêu cầu hủy để gọi API mới.
- Không log token hoặc credential client trong lỗi HTTP.
- Không liên tục retry request sai `invalid_client` hoặc `unsupported_token_type` như lỗi tạm thời.
- Có phương án cảnh báo/quản trị khi không thể xác nhận revocation và token đang có nguy cơ lộ.

**Một HTTP 503 hoặc network timeout không được ghi vào audit thành “revoked confirmed”.** Trạng thái nên là `pending` hoặc `unconfirmed` cho tới khi có kết quả theo chính sách.

## 19. Bảo mật revocation endpoint khỏi lạm dụng

Revocation endpoint nhận credential nhạy cảm và có quyền làm chúng mất hiệu lực. AS cần phòng thủ:

### 19.1. Tránh dùng endpoint làm công cụ dò token

- Trả `200` cho token không hợp lệ/đã revoke theo RFC 7009.
- Không trả metadata issuer, subject, client, scope hoặc expiry của token trong response.
- Không phân biệt token tồn tại qua thông báo lỗi chi tiết cho caller.
- Không làm lộ thông tin qua audit/dashboard mà client không được phép truy cập.

Có thể vẫn tồn tại **side channel thời gian** do các đường xử lý khác nhau. Cần giới hạn khả năng dò bằng rate limiting, monitoring và thiết kế tra cứu; không dựa riêng vào cùng một HTTP status để tuyên bố chống enumeration tuyệt đối.

### 19.2. Ngăn thu hồi token của client khác

- Xác thực confidential client đúng phương thức.
- Với public client, áp dụng ràng buộc token–client/authorization policy có thể kiểm chứng.
- Dùng token lookup + issuer/client/grant context làm điều kiện cập nhật.
- Không cho caller tùy ý chọn `client_id` đích để thu hồi.
- Chỉ admin API được ủy quyền mới có thể làm thao tác revoke cross-client/hàng loạt theo policy.

### 19.3. Chống denial of service

- Giới hạn tần suất request và kích thước token input.
- Cấu hình timeout và concurrency giới hạn trên token store.
- Không quét toàn bộ database với mọi token rác; dùng lookup có chỉ mục.
- Phân biệt traffic bình thường khi logout với lượng request lạ.
- Không phát sự kiện cache invalidation cho mọi chuỗi token ngẫu nhiên không tồn tại.
- Bảo vệ credential và certificate của AS clients, có kế hoạch luân chuyển.

### 19.4. Không tự do chuyển hướng request mang token

Nếu reverse proxy trả redirect từ `https://auth.example.test/revoke` sang URL khác, HTTP client tự follow có thể làm lộ raw token hoặc credential xác thực client. Revocation endpoint phải được cấu hình rõ và thay đổi thông qua quy trình tin cậy; client nên **không follow redirect không được xác minh** khi gửi credential.

## 20. Log, tracing và quyền riêng tư

Một request revocation có thể chứa **hai nhóm bí mật**:

1. **Token cần thu hồi** trong tham số form `token`.
2. **Client authentication credential** trong header Basic, JWT assertion hoặc TLS key/cert context.

Cả hai đều không được ghi vào log, APM, distributed trace hoặc ticket hỗ trợ.

### Những nguồn rò rỉ phổ biến

| Nguồn | Dữ liệu không nên ghi |
| --- | --- |
| AS access log | Raw request body `token=...` |
| API gateway / WAF | Header Authorization và form body |
| HTTP client exception | `request.config.headers`, request data |
| Structured logger | Object request/response nguyên vẹn |
| APM trace | Form body hoặc `http.request.header.authorization` |
| Metrics labels | Raw token, client secret, fingerprint có cardinality lớn |
| Redis/cache debug | Raw bearer token dùng làm key |
| Incident ticket | Token copy/paste từ log |

### Ví dụ audit an toàn

```json
{
  "event": "oauth.token_revocation_processed",
  "request_id": "req-584",
  "caller_client_ref": "inventory-worker-prod",
  "requested_kind_hint": "access_token",
  "http_status": 200,
  "duration_ms": 24
}
```

Đây là **schema minh họa**; `caller_client_ref` cũng cần áp dụng quyền riêng tư. Không ghi một trường như `token_found:true` vào log có thể được xuất cho caller, vì nó có thể phá mục tiêu hạn chế oracle.

Nếu cần tương quan theo credential, cân nhắc **audit ID nội bộ** hoặc HMAC fingerprint giới hạn quyền/retention, chứ không dùng raw bearer token.

## 21. Thu hồi token và sender-constrained access token

Một access token có thể là:

- **Bearer thuần túy**: bên giữ chuỗi có thể dùng trong giới hạn quyền nếu RS chấp nhận.
- **mTLS certificate-bound** theo RFC 8705: RS kiểm tra certificate thumbprint/binding.
- **DPoP-bound** theo RFC 9449: RS kiểm tra proof và khóa liên kết token.

**Sender constraint làm giảm khả năng lạm dụng chỉ bằng bản sao token**, nhưng không loại bỏ nhu cầu revocation:

- Private key hoặc certificate cũng có thể bị lộ.
- Quyền của client có thể bị rút trước hạn.
- Grant có thể bị hủy.
- Token có thể cần vô hiệu khi người dùng ngắt kết nối.
- AS/RS vẫn phải xử lý token hết hạn và đúng audience/scope.

Với opaque certificate-bound token, introspection có thể trả `cnf.x5t#S256`. Sau revoke, AS phải trả inactive khi trạng thái mới đã có hiệu lực; trước đó RS vẫn phải kiểm tra sender binding với **mỗi request**. **Đừng chỉ dựa vào loại `Bearer` hoặc chứng chỉ đúng để bỏ qua `active`.**

## 22. Opaque token và JWT khác gì khi bị thu hồi?

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| RS xác minh trạng thái qua đâu? | Thường qua AS introspection và cache | Thường kiểm chứng chữ ký/claims cục bộ; có thể kết hợp state check |
| AS có thể đánh dấu revoke? | Có, vì AS quản lý trạng thái token/grant | Có thể có denylist/grant state, nhưng claims JWT đã ký không tự đổi |
| Có thể mất hiệu lực trước `exp`? | Có, khi RS nhận biết trạng thái mới | Có, nếu RS áp dụng thêm cơ chế thu hồi/denylist/introspection phù hợp |
| Delay do RS cache | Có thể | Có thể nếu dùng cache trạng thái/denylist |
| Sửa chuỗi token sau revoke? | Không cần | Không thể sửa claims đã ký để “đổi `exp`”; phải áp dụng kiểm tra trạng thái ngoài |
| Audience/scope/object policy | Luôn cần | Luôn cần |

**RFC 7009 là giao diện yêu cầu AS thu hồi token; nó không tự biến mọi JWT access token đã phát hành thành token có revocation tức thì tại mọi RS.** Nếu RS chỉ xác minh JWT offline đến `exp`, AS cần một giải pháp bổ sung để RS biết token đã bị revoke trước hạn.

Ngược lại, **opaque không tự bảo đảm revoke tức thì** nếu introspection và cache có độ trễ.

## 23. Tình huống thực tế A: người dùng ngắt kết nối ứng dụng

**Bối cảnh:** Web App sử dụng Authorization Code + PKCE, có refresh token `R` và access token `A1`. AS cấp opaque access token audience `orders-api`, scope `orders:read`, TTL 15 phút.

### Diễn biến

1. User cấp quyền cho Web App đọc đơn hàng qua AS.
2. AS phát hành `A1`, đồng thời có thể cấp `R` theo policy.
3. Web App lưu token trong cơ chế phù hợp với mô hình client, không ghi raw token vào log.
4. User chọn **Ngắt kết nối**.
5. Client ngừng dùng token local và gửi `POST /revoke` cho `R` qua client authentication phù hợp.
6. AS xử lý revocation; nếu hỗ trợ revoke access tokens, theo RFC 7009 AS **SHOULD** vô hiệu các access token cùng grant.
7. Client nhận `200 OK`; xóa credential/sessions cục bộ theo chính sách.
8. RS Orders API có thể vẫn giữ cache introspection active trước revoke; khi cache hết hoặc được invalidated, token cũ bị từ chối.
9. Nếu response revocation bị mất do mạng, client **không khẳng định revoked đã được xác nhận** và xử lý retry/alert theo policy.

### Điểm cần kiểm tra trong hợp đồng

- Một refresh token thuộc grant nào và liên kết tới những access token nào?
- AS áp dụng cascade như thế nào khi revoke refresh token?
- RS chấp nhận stale introspection cache tối đa bao lâu?
- Ngắt kết nối có đồng thời kết thúc OIDC session hoặc chỉ ngăn OAuth grant?
- Nếu refresh token rotation đang được dùng, phải revoke credential hiện tại hoặc grant như thế nào?

**Không có một câu trả lời duy nhất được bảo đảm cho tất cả các AS** ngoài những quy tắc và khuyến nghị của chuẩn; đây là hành vi triển khai phải kiểm thử.

## 24. Tình huống thực tế B: access token bị lộ trong log

**Bối cảnh:** Inventory Worker dùng Client Credentials để xin opaque access token `T`, audience `reports-api`, scope `reports:read`, hạn 15 phút. Reports API cache introspection tối đa 20 giây.

### Diễn biến

| Thời điểm | Sự kiện | Ý nghĩa |
| --- | --- | --- |
| 09:00:00 | AS cấp T | Token có thể dùng với Reports API |
| 09:02:00 | Reports API introspect T, nhận active | Cache có bằng chứng tối đa theo TTL |
| 09:02:05 | Đội vận hành phát hiện T trong log | Credential đã có nguy cơ lộ |
| 09:02:10 | Client/admin có quyền gọi revoke T | AS ghi trạng thái revoked |
| 09:02:11 | RS vẫn có thể còn cache active | Cửa sổ stale tùy TTL/invalidation |
| 09:02:20 | Cache RS hết hoặc được invalidate | Request mới cần trạng thái mới |
| 09:02:21 | Introspection trả active=false | RS từ chối T, thường 401 |

### Phòng vệ nhiều lớp

- **Cắt nguồn rò rỉ:** sửa logger/gateway/APM không ghi token.
- **Thu hồi:** AS cập nhật trạng thái token có thẩm quyền, theo đúng client/grant policy.
- **Giảm cửa sổ tiếp tục dùng:** cache invalidation và read consistency theo threat model.
- **Giới hạn tác động:** audience và scope hẹp, TTL phù hợp, object/tenant authorization.
- **Điều tra:** dùng audit có kiểm soát, không copy raw token sang ticket.
- **Khả năng chịu lỗi:** AS outage không làm RS tự chấp nhận token đã hết cache.

**Đừng chỉ xóa bản ghi log rồi kết luận token đã an toàn.** Revocation và xử lý các bản sao log là hai công việc riêng.

## 25. Monitoring và SLO cho revocation endpoint

Các chỉ số nên theo dõi:

- Tỷ lệ request `POST /revoke`, độ trễ p50/p95/p99, lỗi HTTP 4xx/5xx.
- Tỷ lệ `invalid_client`, `invalid_request`, `unsupported_token_type`, `503`.
- Thời gian **revocation commit** ở nguồn trạng thái có thẩm quyền.
- **Propagation lag** tới AS introspection replicas và cache nội bộ.
- **End-to-end enforcement lag**: từ revoke commit tới request cuối cùng RS còn chấp nhận token.
- Số cache entries bị invalidate và tỷ lệ invalidation events mất/trễ/đảo thứ tự.
- Tỷ lệ introspection `active:true`/`active:false` sau sự kiện revoke có kiểm soát.
- Phân bố access token lifetime, TTL cache và số token đã hết hạn.
- Tỷ lệ client retry revocation và số lần retry vượt budget.
- Hoạt động bất thường: nhiều token ngẫu nhiên, một client cố revoke token ngoài quyền.

### Phân biệt metric vận hành và dữ liệu nhạy cảm

Không ghi `token`, `refresh_token`, client secret hay token lookup HMAC key vào metric. Sử dụng metric labels có **cardinality thấp** như route template, HTTP status, reason enum, issuer ID nội bộ đã kiểm soát.

### Diễn giải SLO

Một SLO có thể được tài liệu hóa bằng:

```text
Mục tiêu ví dụ (không phải chuẩn OAuth):
- Revocation endpoint p99 latency < 300 ms trong cùng vùng.
- Khi AS đã commit revoke, 99.9% các đường xác minh
  dừng chấp nhận token trong <= 15 giây.
- Route quản trị nhạy cảm không cho phép stale cache.
```

Các con số trên chỉ minh họa. Cần **đo ở RS thực tế**, qua nhiều vùng và trong điều kiện replica lag, chứ không chỉ đo thời gian API `/revoke` trả `200`.

## 26. Ma trận kiểm thử endpoint thu hồi

| Tình huống | Kỳ vọng |
| --- | --- |
| Client hợp lệ gửi `POST` có token thuộc quyền | AS xử lý thu hồi theo policy, thường `200 OK` |
| Request dùng `GET` thay vì `POST` | Không dùng làm revocation request hợp lệ |
| Request thiếu `token` | Lỗi request, không revoke token khác |
| Token có `+`, `/`, `=` | Form encoding bảo toàn credential |
| Token đã revoked, cùng client gọi lại | `200 OK`, không hồi sinh token |
| Token không tồn tại | `200 OK` theo semantics RFC 7009, không tiết lộ |
| Client credential sai | Không thu hồi, lỗi client authentication |
| Client A cố revoke token của B | Không được phép làm mất hiệu lực token B |
| `token_type_hint=access_token`, token thật thuộc loại khác | AS xử lý theo chính sách tra cứu/hint, không tin hint làm bằng chứng |
| Token thuộc loại AS không hỗ trợ revocation | `unsupported_token_type` khi phù hợp |
| AS trả HTTP 503 | Client không khẳng định đã revoke, có thể retry hợp lệ |
| Mất response sau commit | Retry an toàn, phản hồi vẫn không tiết lộ sự tồn tại |
| Revoke access token khi refresh token còn active | Kiểm tra có hay không cascade theo policy |
| Revoke refresh token có các access token cùng grant | Kiểm tra chính sách RFC 7009 SHOULD/cascade của AS |
| Revoke grant bằng admin API | Các token liên quan được vô hiệu theo hợp đồng riêng |
| User logout nhưng client không gọi revoke | Không tự giả định mọi token inactive |
| AS token record đã hết hạn | Introspection inactive dù record chưa dọn |
| Revocation commit thành công | Introspection mới thấy inactive theo consistency contract |
| AS replica chưa thấy revoked | Phát hiện và đo stale response |
| RS cache `active:true` trước revocation | Không vượt TTL/invalidation policy |
| Cache TTL vượt `exp` | Test phải phát hiện và từ chối thiết kế |
| Invalidation event bị mất/đảo thứ tự | Token không hồi sinh do replay/cũ |
| RS cache hết hạn và AS outage | RS fail closed, không cho qua |
| Revoke token từ issuer khác | Không gửi token cho endpoint ngoài trust model |
| Raw token xuất hiện trong logs, traces hoặc retry queue | Test thất bại; sửa redaction/storage |
| Sender-constrained token bị revoke | RS vẫn từ chối sau khi trạng thái inactive |
| Token active nhưng audience/scope/tenant sai | RS từ chối dù chưa revoke |
| Client retry song song cùng token | Idempotency, concurrency và không double side-effect nguy hiểm |
| Token vừa phát hành nhưng AS replica chưa đồng bộ | Không dùng negative cache kéo dài lỗi |
| Caller cố dò token ngẫu nhiên số lượng lớn | Hạn chế oracle, rate limiting và audit |

### Given–When–Then: kịch bản mẫu

```gherkin
Feature: Thu hồi opaque access token theo RFC 7009

  Scenario: Client thu hồi token thuộc quyền
    Given AS đã cấp access token T cho client C
    And client C đã xác thực hợp lệ tại revocation endpoint
    When client C POST token=T để yêu cầu thu hồi
    Then AS không cho T tiếp tục active theo policy
    And AS trả HTTP 200
    And introspection mới phản ánh T inactive khi trạng thái đã hội tụ

  Scenario: Thu hồi lại token đã không hợp lệ
    Given token T đã revoked hoặc không được AS nhận ra
    And caller được xử lý theo hợp đồng revocation
    When caller POST token=T
    Then AS trả HTTP 200
    And response không tiết lộ T đã từng tồn tại hay không

  Scenario: Access token bị thu hồi nhưng RS còn cache active
    Given AS đã commit revoke cho T
    And RS có cache active=true từ trước đó
    When request mang T tới RS trước khi cache bị invalidated
    Then hệ thống đo được cửa sổ stale cache theo policy
    And RS không dùng cache sau TTL hoặc sau exp
    And sau cache expiry/invalidation, T bị từ chối

  Scenario: Authorization Server không xử lý được revocation
    Given client gửi request thu hồi hợp lệ
    And AS trả HTTP 503
    When client xử lý response
    Then client không khẳng định token đã revoked
    And client ngừng sử dụng token local
    And client chỉ retry có giới hạn theo chính sách
```

`gherkin` ở đây minh họa hành vi cần kiểm thử, không phải tệp test tự chạy.

## 27. Sai lầm phổ biến và cách phòng tránh

| Sai lầm | Rủi ro | Thiết kế đúng |
| --- | --- | --- |
| Gửi `GET /revoke?token=...` | Token lộ qua URL/log | Dùng POST form body qua TLS |
| Không xác thực/ủy quyền caller | Bất kỳ ai biết token có thể DoS client khác | Xác minh client và quyền thu hồi |
| Trả 404 “token chưa tồn tại” | Tạo oracle dò token | `200` theo RFC 7009 khi xử lý token không hợp lệ |
| Coi `200` là token chắc chắn từng active | Diễn giải sai semantics | Chỉ xác nhận request đã được xử lý |
| Coi `503` hoặc timeout là đã revoke | Token có thể vẫn active | Trạng thái unconfirmed/retry, ngừng dùng local |
| Coi `token_type_hint` là bằng chứng token type | Nhầm token hoặc bypass policy | AS tra cứu có thẩm quyền |
| Revoke access token là refresh token chắc chắn cũng revoked | Client có thể xin token mới | Kiểm tra cascade AS policy |
| Revoke refresh token là mọi RS dừng ngay | Cache/replica có độ trễ | Thiết kế revoke propagation, đo enforcement |
| Xóa refresh token local thay vì gọi AS khi cần revoke | Grant/token có thể còn sống | Gọi revocation hoặc admin policy phù hợp |
| Token đã expired nhưng record còn -> vẫn active | Vi phạm thời hạn | AS tính expiry độc lập cleanup |
| Dùng cache introspection không TTL | Revoked token vẫn qua RS lâu dài | TTL giới hạn, invalidation |
| Bỏ qua audience và scope vì AS trả active | Cross-resource replay và vượt quyền | RS kiểm tra từng lớp độc lập |
| Dùng client header để chọn AS revocation URL | SSRF/rò credential | Endpoint từ issuer config tin cậy |
| Log toàn bộ request body `token` | Lộ bearer/refresh token | Structured allowlist/redaction |
| Phát raw token trong invalidation event | Tạo bề mặt rò rỉ mới | Dùng định danh an toàn/version |
| Không kiểm thử failure sau DB commit trước HTTP 200 | Client ghi trạng thái sai hoặc retry kém | Retry idempotent có giới hạn |
| Coi sender-bound token không cần thu hồi | Key có thể lộ, grant có thể bị hủy | Revocation + proof checks |

## 28. Checklist triển khai RFC 7009 trong hệ thống opaque token

### Authorization Server

- [ ] Revocation endpoint dùng **HTTPS**, chỉ định danh tin cậy, hỗ trợ **POST** và form encoding chuẩn.
- [ ] Yêu cầu tham số `token`, xử lý `token_type_hint` chỉ như gợi ý.
- [ ] Xác thực caller theo loại OAuth client và hợp đồng đăng ký.
- [ ] Xác minh token thuộc quyền thu hồi của caller; không cho client A revoke client B.
- [ ] Trả `200 OK` cho token đã revoke/không hợp lệ theo semantics RFC 7009, không tiết lộ tồn tại.
- [ ] Xử lý `unsupported_token_type` và lỗi client authentication/request phù hợp.
- [ ] Khi trả 503, không báo đã revoke; có chỉ dẫn retry hợp lệ khi cần.
- [ ] Revocation là chuyển tiếp trạng thái **đơn điệu**, tránh token bị hồi sinh.
- [ ] Quy tắc cascade access/refresh/grant được tài liệu hóa và kiểm thử.
- [ ] Token/grant state đủ nhất quán để introspection sớm phản ánh revoked.
- [ ] Có cơ chế cache invalidation/outbox/version nếu yêu cầu.
- [ ] Không log raw token, client secret hoặc body của revocation request.
- [ ] Có rate limit, kiểm soát concurrency và chống token enumeration.

### OAuth Client

- [ ] Lấy revocation URL từ cấu hình/metadata của issuer **đã xác minh**.
- [ ] Gửi `POST application/x-www-form-urlencoded` và form-encode token đúng.
- [ ] Sử dụng client authentication theo phương thức đã đăng ký.
- [ ] Ngừng dùng token local ngay khi user/operator yêu cầu hủy.
- [ ] Không suy `200` nghĩa token đã active trước đó hoặc cascade theo ý muốn.
- [ ] Không suy timeout/503 là revoke thành công; retry có giới hạn.
- [ ] Không retry vô hạn khi `invalid_client` hoặc `unsupported_token_type`.
- [ ] Không lưu raw token trong logs, queue retry không được bảo vệ hay support ticket.
- [ ] Khi logout, phân biệt xóa session local và thu hồi token/grant tại AS.

### Resource Server và vận hành

- [ ] RS introspect token opaque với **AS tin cậy**, dùng credential của RS.
- [ ] `active:false` luôn bị từ chối; HTTP 200 introspection không đủ để cho qua.
- [ ] RS kiểm tra issuer, audience, scope, expiry, sender binding và quyền object/tenant.
- [ ] Introspection cache có TTL bị giới hạn bởi `exp` khi có và policy revocation.
- [ ] Có giới hạn trễ từ AS revoke commit tới mọi RS không còn chấp nhận token.
- [ ] Khi cache hết hạn và AS lỗi, RS **fail closed**.
- [ ] Có monitoring về propagation lag, stale cache, revocation errors và abuse.
- [ ] Cache key và telemetry không tiết lộ raw bearer token.
- [ ] Có diễn tập revoke access, refresh, grant và key compromise trong nhiều vùng.

## 29. Câu hỏi tự kiểm tra

1. Vì sao một access token đã có `exp` vẫn cần endpoint thu hồi?
2. Theo RFC 7009, request revocation dùng HTTP method và content type nào?
3. `token_type_hint` có bắt buộc không? Vì sao không được tin nó làm bằng chứng token type?
4. Vì sao `200 OK` không chứng minh token từng tồn tại?
5. Khi token đã revoke, gọi lại revocation endpoint nên làm token active trở lại không?
6. Một confidential OAuth client cần chứng minh điều gì trước khi AS cho thu hồi token?
7. Vì sao chỉ có `client_id` trong form body là chưa đủ để xác thực?
8. Trong những trường hợp nào AS có thể trả `unsupported_token_type`?
9. Khi revoke refresh token, RFC 7009 khuyến nghị gì về access token cùng grant?
10. Revoke access token có bắt buộc làm refresh token liên quan inactive không?
11. Revocation endpoint và introspection endpoint khác nhau về mục đích và caller thế nào?
12. Tại sao introspection trả HTTP 200 + `active:false` không phải thành công của API resource?
13. Vì sao RS có thể còn chấp nhận token sau khi AS đã commit revoke?
14. Vì sao TTL cache RS không đủ để khẳng định toàn bộ revoke lag của hệ thống?
15. AS timeout/503 sau request revoke: client có được kết luận token đã bị thu hồi không?
16. Nếu mạng làm mất response sau commit, retry cùng request có ý nghĩa gì?
17. Vì sao logout local không tự làm access token ở AS inactive?
18. Tại sao cần kiểm tra quyền revocation trên từng token/client thay vì chỉ xác thực API caller?
19. Khi nào token bound với mTLS/DPoP vẫn cần được thu hồi?
20. Những thông tin nào có thể log để điều tra revoke mà không làm lộ credential?

## 30. Ghi nhớ

**Endpoint thu hồi theo RFC 7009 là giao diện có thẩm quyền để OAuth client yêu cầu Authorization Server làm một token mất hiệu lực trước hạn.** Request sử dụng **HTTP POST**, **`application/x-www-form-urlencoded`**, tham số **`token` bắt buộc**, `token_type_hint` tùy chọn, qua **TLS**, cùng cơ chế xác thực/ủy quyền caller phù hợp.

**HTTP `200 OK` của revocation không chứng minh token từng hợp lệ**: AS trả cùng kết quả cho token đã thu hồi hoặc không được nhận ra để tránh lộ sự tồn tại. Nếu AS lỗi hoặc trả `503`, **không được giả định đã thu hồi thành công**. Thu hồi **refresh token** và **access token** cũng có các quy tắc tác động tới credential liên quan khác nhau theo RFC 7009 và AS policy.

Với **opaque access token**, AS quản lý trạng thái, còn RS đọc qua **introspection RFC 7662**. Một quyết định revoke ở AS chỉ bảo vệ API hiệu quả khi hệ thống kiểm soát **replica, cache, TTL, expiry và invalidation**, đồng thời RS vẫn kiểm tra **issuer, audience, scope và quyền trên từng tài nguyên**. Khi không có bằng chứng token còn hiệu lực, **không tự mở quyền truy cập**.

### Tài liệu chuẩn tham khảo

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation request, response, lỗi `unsupported_token_type` và các yêu cầu bảo mật.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client authentication, access/refresh token, grants và token endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): phản hồi `active` và xác minh opaque token tại RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credential, lỗi `invalid_token` và `insufficient_scope`.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `revocation_endpoint` và thông tin AS được công bố.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication mTLS và certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, proof-of-possession.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành hiện đại về bearer token, access token, client và bảo mật OAuth.
