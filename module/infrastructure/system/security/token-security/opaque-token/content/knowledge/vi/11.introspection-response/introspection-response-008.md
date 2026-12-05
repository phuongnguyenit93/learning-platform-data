# Trường `nbf` trong introspection response

## 1. Tại sao cần quan tâm đến `nbf`?

Trong OAuth 2.0, **Authorization Server (AS)** cấp access token cho Client; **Resource Server (RS)** nhận token khi Client gọi API. Một token có thể đã **được phát hành** nhưng **chưa đến thời điểm được phép sử dụng**. Trường `nbf` (*not before*) diễn đạt mốc thời gian đó.

Ví dụ: hệ thống chuẩn bị cấp quyền truy cập API báo cáo từ 09:00. AS phát một access token từ 08:55 nhưng gắn thời điểm bắt đầu hiệu lực lúc 09:00. Nếu token đến API lúc 08:57, nó **không được chấp nhận**, dù token đã tồn tại, chưa bị thu hồi và chưa tới hạn hết hiệu lực.

Đối với module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, ta quan tâm đặc biệt đến **opaque access token**: RS không thể đọc `nbf` từ chuỗi token. RS gọi **OAuth 2.0 Token Introspection** theo RFC 7662 để AS xác nhận trạng thái `active` và, nếu AS cung cấp, metadata thời gian gồm `nbf`, `iat`, `exp`.

Bài này tập trung vào **trường `nbf` trong introspection response** và giải đáp những câu hỏi thiết kế:

- `nbf` có nghĩa chính xác là gì và khác `iat`, `exp` ra sao?
- AS trả `active=false` thế nào khi token chưa đến giờ hiệu lực?
- RS có cần kiểm lại `nbf` nếu đã nhận `active=true`?
- Caching, clock skew, thu hồi và sự cố introspection ảnh hưởng ra sao?
- Có thể kiểm thử ranh giới thời gian mà không làm lỏng audience, scope và quyền truy cập không?

> **Nguyên tắc cốt lõi:** Token **đã được cấp** chưa chắc **đang hoạt động**. Điều kiện `now >= nbf` là một phần của cửa sổ thời gian cho phép; nó **không thay thế** kiểm tra `active`, `exp`, audience, scope và chính sách nghiệp vụ.

## 2. Định nghĩa theo tiêu chuẩn

RFC 7662 định nghĩa `nbf` là **thuộc tính tùy chọn** trong introspection response, chứa một thời điểm mà **trước đó token không được chấp nhận để xử lý**, thể hiện bằng timestamp đo theo **số giây kể từ 1970-01-01T00:00:00Z UTC**.

Theo RFC 7662:

- `nbf` là metadata **không bắt buộc** phải xuất hiện trong mọi response.
- Khi được trả, nó diễn đạt **mốc bắt đầu sử dụng hợp lệ** của token.
- `active` mới là trường **bắt buộc** của response, mang giá trị Boolean.
- AS đánh giá `active` dựa trên trạng thái token và thời gian có hiệu lực của nó, có thể kèm các chính sách khác.

RFC 7519 (JWT) cũng định nghĩa claim `nbf` với nghĩa **Not Before**. Đối với JWT, giá trị thời gian là **NumericDate**. Tuy ngữ nghĩa thời gian tương tự, đường tin cậy khác nhau: JWT cần **xác minh chữ ký và claims**; opaque token cần **xác minh trạng thái qua nguồn AS tin cậy**, thường là introspection.

### 2.1. Từ vựng liên quan

| Thuật ngữ | Ý nghĩa | Có thể suy ra từ chuỗi opaque token? |
|---|---|---|
| **`nbf` — Not Before** | Thời điểm **sớm nhất** token có thể được chấp nhận. | **Không**. |
| **`iat` — Issued At** | Thời điểm AS phát hành token. | **Không**. |
| **`exp` — Expiration Time** | Thời điểm token **hết hạn**; ở mốc này và sau đó token không được chấp nhận. | **Không**. |
| **`active`** | Đánh giá của AS rằng token có đang hoạt động theo trạng thái/chính sách hay không. | **Không**. |
| **`expires_in`** | Thời lượng access token được AS thông báo cho Client khi phát hành, **tính bằng giây**. | **Không**. |
| **`scope`** | Phạm vi hành động được cấp. | **Không**. |
| **`aud`** | API/tài nguyên đích của token. | **Không**. |

**Phân biệt quan trọng:** `iat` chỉ diễn đạt *token được tạo khi nào*; `nbf` diễn đạt *token được chấp nhận từ khi nào*. Không mặc định hai thời điểm giống nhau.

## 3. Cửa sổ thời gian: `nbf`, `iat` và `exp`

Một trường hợp thông thường:

```text
AS phát token          Token bắt đầu hợp lệ          Token hết hạn
       |                        |                        |
       v                        v                        v
     iat                       nbf                      exp
08:55:00                   09:00:00                  09:05:00
       |---- Chưa được dùng ----|---- Được xét dùng -----|
```

Trong khoảng từ `iat` đến trước `nbf`, token đã được phát hành nhưng chưa đủ điều kiện thời gian. Từ `nbf` đến trước `exp`, token **có thể** được chấp nhận nếu chưa bị thu hồi và thỏa các chính sách khác.

**Quy tắc tại ranh giới** nếu không áp dụng dung sai đồng hồ:

```text
time_window_valid =
    (nbf is absent OR now >= nbf)
    AND
    (exp is absent OR now < exp)

token_authorized =
    active == true
    AND time_window_valid
    AND issuer_is_trusted
    AND audience_matches_api
    AND required_scope_present
    AND business_permission_granted
```

Khối trên là **mô hình tư duy** cho hợp đồng đầy đủ, không phải khuyến nghị bỏ qua `exp` khi thiếu: trường nào là **bắt buộc theo chính sách RS** vẫn phải được yêu cầu. Nếu profile yêu cầu `nbf`/`exp` nhưng response thiếu, RS không được âm thầm coi điều kiện đó luôn đúng.

### 3.1. Ví dụ Unix timestamp chính xác

Xét các mốc UTC sau:

| Trường | Giá trị | Diễn giải |
|---|---:|---|
| `iat` | `1893456000` | 2030-01-01 00:00:00 UTC |
| `nbf` | `1893456060` | 2030-01-01 00:01:00 UTC |
| `exp` | `1893456360` | 2030-01-01 00:06:00 UTC |

Tại **00:00:59 UTC**, token chưa đến `nbf`. Tại **00:01:00 UTC**, điều kiện Not Before được thỏa. Tại **00:06:00 UTC**, token đã hết hạn.

```text
00:00:00  issued at (iat)
00:00:30  CHƯA hợp lệ vì now < nbf
00:00:59  CHƯA hợp lệ vì now < nbf
00:01:00  Đã tới nbf; tiếp tục kiểm active, aud, scope...
00:03:00  Trong cửa sổ thời gian, nếu không revoked
00:05:59  Trong cửa sổ thời gian, nếu không revoked
00:06:00  Hết hạn vì now >= exp
```

`exp - iat = 360` giây, nhưng **khoảng token có thể được dùng** sau `nbf` chỉ dài **300 giây**. Đừng nhầm thời lượng token được cấp với khoảng hoạt động sau mốc Not Before khi token có độ trễ kích hoạt.

### 3.2. Những quan hệ thời gian không nên tự giả định

- `iat = nbf` là tình huống phổ biến khi token dùng được ngay, **không phải một đồng nhất thức bắt buộc**.
- `nbf > iat` có nghĩa token được phát trước thời điểm hiệu lực; hợp lý trong nghiệp vụ có lịch.
- `nbf < iat` không tự động chứng minh có tấn công; có thể do chính sách, lịch sử chuyển đổi hoặc nguồn đồng hồ, nhưng cần hợp đồng AS rõ ràng.
- `nbf >= exp` không tạo ra khoảng thời gian hợp lệ theo quy tắc cửa sổ chuẩn; RS phải từ chối nếu có metadata như vậy và báo sai hợp đồng.
- `iat` không thay cho `nbf`, và `expires_in` không phải Unix timestamp.

## 4. Ví dụ introspection response có `nbf`

### 4.1. Resource Server gửi request

Client trước hết gửi opaque bearer token đến API:

```http
GET /v1/reports HTTP/1.1
Host: reports-api.example.com
Authorization: Bearer opq_R72_example
```

RS có thể gọi endpoint RFC 7662 của AS đã cấu hình, tự xác thực bằng credential dành cho RS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_R72_example&token_type_hint=access_token
```

Giá trị Bearer và Basic trong ví dụ là placeholder, không phải token/secret thật. `token_type_hint` chỉ là gợi ý loại token; AS vẫn phải xác minh token. RS không lấy URL introspection từ input tùy ý do Client cung cấp.

### 4.2. Khi token đã đến `nbf`

Giả sử thời điểm AS xác minh là **2030-01-01 00:01:30 UTC**, token còn hạn, chưa bị revoke, đúng chính sách. AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "reports:read",
  "client_id": "reports-web",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://reports-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893456000,
  "nbf": 1893456060,
  "exp": 1893456360
}
```

**Cách đọc đúng:**

1. `active=true` cho biết AS đánh giá token hoạt động ở thời điểm kiểm tra.
2. `nbf=1893456060` cho biết không được dùng token **trước 00:01:00 UTC**.
3. `exp=1893456360` cho biết không được dùng token **từ 00:06:00 UTC trở đi**.
4. `aud` phải khớp định danh của Reports API theo cấu hình RS.
5. `scope=reports:read` phải đủ cho endpoint.
6. RS vẫn kiểm tra quyền trên **báo cáo hoặc tenant cụ thể**.

Trường `nbf` thuộc metadata **có thể có**, không được định nghĩa là trường bắt buộc của mọi introspection response. Khi quyết định triển khai bắt buộc nhận `nbf`, nhóm AS/RS phải thống nhất điều đó trong hợp đồng tích hợp.

### 4.3. Khi token chưa đến `nbf`

Giả sử AS đánh giá token tại **2030-01-01 00:00:30 UTC**. Token chưa nằm trong cửa sổ hiệu lực. Kết quả bình thường có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Không bắt buộc AS trả `nbf` đi kèm `active=false`.** Để hạn chế lộ thông tin, RFC 7662 khuyến nghị không cung cấp thêm metadata cho token không hoạt động. Vì vậy RS thường **không thể biết từ response này** token đang chờ thời điểm bắt đầu, đã hết hạn, bị thu hồi hay không tồn tại.

**HTTP 200 + `active=false` không phải lỗi endpoint.** Đó là một phản hồi introspection hợp lệ có quyết định token không hoạt động. RS từ chối access token; không biến `false` thành quyền truy cập tạm thời.

### 4.4. Khi endpoint gặp lỗi

```text
AS timeout / TLS error / HTTP 5xx / response JSON sai schema
                           !=
                 {"active": false}
```

Lỗi hạ tầng có nghĩa **không xác minh được token**, khác với AS xác nhận token không hoạt động. RS phải **fail closed**; có thể trả lỗi dịch vụ như `503` khi không có cache còn hợp lệ. Không suy ra token đang chờ `nbf` từ lỗi mạng.

## 5. `nbf` ảnh hưởng thế nào đến `active`?

RFC 7662 yêu cầu AS cho biết token đang hoạt động hay không. Trạng thái này phụ thuộc nhiều yếu tố, ví dụ token có tồn tại, không bị thu hồi và còn nằm trong cửa sổ thời gian. `nbf` là một phần của cửa sổ đó khi được áp dụng.

Có thể hình dung logic nội bộ của AS:

```text
function determineActive(record, now):
    if record does not exist:
        return false
    if record.revoked:
        return false
    if record.notBefore is defined and now < record.notBefore:
        return false
    if record.expiresAt is defined and now >= record.expiresAt:
        return false
    if clientOrGrantIsDisabled(record):
        return false
    return true  // Còn phải thỏa những chính sách AS khác
```

Đây là pseudocode minh họa cho **AS**, không phải cách RS tự suy đoán từ chuỗi token.

### 5.1. Hai lỗi trái chiều

**Sai lầm A — chỉ so `exp`:** “Token chưa hết hạn nên dùng được ngay”. Nếu `nbf` ở tương lai, kết luận sai.

**Sai lầm B — chỉ so `nbf`:** “Đã đến giờ `nbf` nên chắc chắn hợp lệ”. Token có thể hết hạn, bị thu hồi, sai audience hoặc thiếu scope.

**Đúng:** RS yêu cầu `active=true` từ introspection đáng tin, đồng thời kiểm các metadata và chính sách bắt buộc. Nếu `active=true` nhưng `nbf` rõ ràng ở tương lai và policy không cho phép dung sai, đây là **response mâu thuẫn**: RS phải từ chối và ghi nhận bất thường, không tự sửa dữ liệu AS.

### 5.2. Nếu `nbf` không xuất hiện

Không có `nbf` trong response **không chứng minh** AS không áp dụng giới hạn thời gian bắt đầu. AS có thể đã kiểm điều kiện đó khi tính `active` nhưng không tiết lộ metadata.

RS cần một trong hai hợp đồng rõ ràng:

- **Dựa vào `active` cho điều kiện not-before:** AS cam kết chỉ trả `active=true` khi đã đáp ứng cửa sổ hiệu lực. RS vẫn kiểm các trường bắt buộc khác.
- **Yêu cầu `nbf` để kiểm độc lập:** AS phải trả trường này cho response hoạt động. Nếu thiếu hoặc sai schema, RS từ chối và báo lỗi tích hợp.

Không nên thêm default `nbf=0` hoặc `nbf=iat` chỉ vì code parser không muốn xử lý giá trị thiếu. Hai lựa chọn đó có thể làm khác nghĩa chính sách AS.

## 6. Trường `nbf` có bắt buộc với opaque token không?

**Không.** RFC 7662 chỉ yêu cầu `active` ở response. `nbf` là metadata tùy chọn.

| Tình huống | Đánh giá phù hợp |
|---|---|
| AS không phát token có mốc kích hoạt trễ; introspection không trả `nbf`. | RS có thể dựa vào `active` và các metadata yêu cầu theo hợp đồng. |
| AS có token kích hoạt trễ; introspection chưa đến `nbf` trả `active=false`. | RS từ chối; không cần biết chính xác lý do. |
| AS trả `active=true` kèm `nbf` ở quá khứ hoặc bằng hiện tại. | Kiểm tiếp `exp`, issuer, audience, scope và quyền nghiệp vụ. |
| AS trả `active=true` kèm `nbf` ở tương lai ngoài dung sai chính sách. | Từ chối và ghi nhận response mâu thuẫn. |
| AS không trả `nbf` dù hợp đồng RS yêu cầu. | Từ chối theo hợp đồng; không tự sinh timestamp. |
| RS nhận chuỗi `"1893456060"` thay vì kiểu số đã thống nhất. | Từ chối schema sai nếu không có quy tắc tương thích được phê duyệt. |

Nên có **contract test** giữa AS và RS: không chỉ “có hay không có `nbf`”, mà còn xét kiểu số, đơn vị, trạng thái `active` trước/sau mốc và tác động của revocation.

## 7. Kết hợp `nbf` với issuer, audience và scope

Token chỉ có thể được API chấp nhận nếu thỏa **đầy đủ**:

| Điều kiện | Trường/thông tin | Vì sao vẫn cần dù đã đến `nbf`? |
|---|---|---|
| Nguồn tin cậy | AS/`iss` theo hợp đồng | Token phát bởi AS khác không tự có quyền vào API này. |
| Hiệu lực token | `active=true` | AS có thể đã thu hồi hoặc chặn token. |
| Thời điểm bắt đầu | `nbf` nếu có/bắt buộc | Token chưa tới giờ thì không được chấp nhận. |
| Thời điểm kết thúc | `exp` nếu có/bắt buộc | Token hết hạn không được dùng lại. |
| Tài nguyên đích | `aud` | Token của Billing API không được dùng ở Reports API. |
| Phạm vi thao tác | `scope` | `reports:read` không tự cấp `reports:write`. |
| Quyền nghiệp vụ | Ownership/tenant/policy | Người dùng chỉ được xem báo cáo có quyền. |
| Ràng buộc người gửi (nếu có) | mTLS/DPoP proof | Hạn chế việc ai giữ token cũng có thể dùng token. |

Ví dụ `active=true`, `nbf` đã qua, `exp` còn hạn và `scope=reports:read`, nhưng `aud=https://billing-api.example.com`. **Reports API vẫn phải từ chối** vì token không dành cho nó.

Không lấy `nbf` từ `X-Not-Before` hay tham số Client tự gửi. Điều kiện thời gian phải đến từ **AS đáng tin cậy** hoặc hợp đồng xác minh chính thức, không phải dữ liệu người gọi tự khai.

## 8. Kiểm tra `nbf` ở Resource Server

RS nên tổ chức quá trình xác minh thành hai phần: **lấy thông tin đã được AS xác nhận** và **áp dụng chính sách API**.

```mermaid
flowchart TD
    A[Nhận request và Bearer token] --> B{Có token đúng dạng?}
    B -->|Không| X[401 invalid_token]
    B -->|Có| C[Đọc cache hợp lệ hoặc gọi AS introspection]
    C --> D{Kết quả introspection đáng tin?}
    D -->|Lỗi/timeout và không có cache| Z[Fail closed - lỗi dịch vụ]
    D -->|Có| E{active là Boolean true?}
    E -->|Không| X
    E -->|Có| F{nbf/exp và token type đạt policy?}
    F -->|Không| X
    F -->|Có| G{Issuer và audience đúng?}
    G -->|Không| X
    G -->|Có| H{Scope và quyền trên tài nguyên đủ?}
    H -->|Không| Y[403 hoặc 404 theo policy]
    H -->|Có| J[Cho thực hiện request]
```

### 8.1. Pseudocode có kiểm tra ranh giới

```text
function authorizeWithIntrospection(bearerToken, routePolicy):
    result = introspectOrReadFreshTrustedCache(
        bearerToken, routePolicy.trustedAuthorizationServer
    )

    if result.unavailable:
        return TEMPORARILY_UNAVAILABLE   // Không được cho qua

    metadata = parseStrictJsonObject(result.body)

    if metadata.active is not Boolean:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.active != true:
        return INVALID_TOKEN

    if routePolicy.requiresNbf and metadata.nbf is absent:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.nbf exists:
        if not isValidNumericDate(metadata.nbf):
            return INVALID_INTROSPECTION_RESPONSE
        if trustedNowSeconds() < metadata.nbf - allowedClockLeewaySeconds:
            return INVALID_TOKEN

    if routePolicy.requiresExp and metadata.exp is absent:
        return INVALID_INTROSPECTION_RESPONSE
    if metadata.exp exists:
        if not isValidNumericDate(metadata.exp):
            return INVALID_INTROSPECTION_RESPONSE
        if trustedNowSeconds() >= metadata.exp + allowedClockLeewaySeconds:
            return INVALID_TOKEN

    if both nbf and exp exist and metadata.nbf >= metadata.exp:
        return INVALID_INTROSPECTION_RESPONSE

    if not issuerAudienceAndTokenTypeAreAcceptable(metadata, routePolicy):
        return INVALID_TOKEN
    if not exactScopesAllowAction(metadata.scope, routePolicy.action):
        return INSUFFICIENT_SCOPE
    if not businessPolicyAllows(metadata, routePolicy.resource):
        return FORBIDDEN

    return AUTHORIZED
```

**Lưu ý quan trọng về leeway:** biểu thức trong ví dụ mô tả **dung sai có giới hạn theo chính sách**, không có nghĩa RS nên chấp nhận token sớm. Với yêu cầu kích hoạt chính xác, đặt `allowedClockLeewaySeconds=0`; nếu cho phép khác 0, cần đánh giá thời điểm bắt đầu được nới sớm tối đa bao nhiêu. AS vẫn phải trả `active=true`; RS **không bao giờ** được dùng leeway để biến `active=false` thành true.

Phân biệt phản hồi:

- **`401 invalid_token`**: token thiếu, không hoạt động, sai audience hoặc không hợp lệ với RS.
- **`403 insufficient_scope`**: token được xác minh nhưng không đủ scope/quyền cho hành động.
- **`503` hoặc lỗi dịch vụ tương đương**: AS introspection lỗi và RS không có xác minh còn hiệu lực; đây không phải bằng chứng token bị thu hồi.

Khi có lỗi JSON/schema ở response, RS phải **fail closed và ghi nhận lỗi tích hợp**, thay vì tự ép kiểu để cho phép.

### 8.2. Tại sao không dùng riêng `nbf` của response?

Giả sử AS trả `active=false` nhưng metadata vô tình cũng chứa `nbf` đã qua. Nếu RS chỉ kiểm `nbf` rồi cho phép, nó đã **bỏ qua quyết định hoạt động** của AS. Trong mọi trường hợp `active=false`, RS từ chối dù timestamp trông hợp lý.

## 9. Chênh lệch đồng hồ (*clock skew*) và đơn vị thời gian

AS và RS có thể chạy trên nhiều máy, vùng địa lý và nền tảng lập trình. Đọc sai đơn vị hoặc đồng hồ lệch sẽ khiến `nbf` bị kiểm quá sớm/quá muộn.

### 9.1. Giây hay mili-giây?

Trường `nbf` theo introspection response được diễn đạt bằng **giây kể từ Unix epoch**. Nhiều runtime lại cung cấp thời gian mili-giây:

```javascript
// Ví dụ minh họa cách thống nhất đơn vị, không thay thư viện OAuth.
const nowSeconds = Math.floor(Date.now() / 1000);
const nbfSeconds = 1893456060;
const expSeconds = 1893456360;

const inTimeWindow = nowSeconds >= nbfSeconds && nowSeconds < expSeconds;
```

Không so trực tiếp `Date.now()` với `nbf` vì sẽ so mili-giây với giây. Không biến `nbf` thành chuỗi ngày tháng không xác định timezone rồi so bằng thời gian local.

### 9.2. Dung sai đồng hồ

RFC 7519 cho phép bên xử lý JWT áp dụng một khoảng **leeway nhỏ** để xử lý chênh lệch đồng hồ đối với các điều kiện thời gian. Với introspection response, RS có thể kiểm metadata theo hợp đồng và vận dụng dung sai tương ứng **nếu chính sách bảo mật cho phép**. Tuy nhiên:

- **AS là nguồn chính** quyết định `active` đối với opaque token. Không nới `active=false` thành hợp lệ vì đồng hồ RS khác AS.
- Với nghiệp vụ cấm truy cập trước mốc chính xác (ví dụ dữ liệu công bố theo lịch), nên dùng kiểm soát giờ ở **nguồn dữ liệu/API** hoặc nguồn thời gian đáng tin và chính sách nghiêm ngặt, không chỉ dựa vào một leeway rộng.
- Đặt leeway bằng số giây nhỏ được phê duyệt, theo dõi NTP/độ lệch; không dùng vài phút “cho an toàn” khi yêu cầu chỉ sai số nhỏ.
- Nếu `nbf` vượt xa thời gian hiện tại mà introspection vẫn báo `active=true`, đó là bất thường tích hợp/đồng hồ; từ chối theo policy và cảnh báo.

**Không có một con số leeway bắt buộc cho mọi hệ thống.** Cần quyết định theo thời gian hợp lệ ngắn nhất, SLA bảo mật và độ chính xác đồng hồ thực tế.

### 9.3. Ranh giới `nbf` và `exp`

Với điều kiện nghiêm ngặt:

```text
now == nbf  -> đã thỏa Not Before
now <  nbf  -> chưa được dùng
now == exp  -> đã hết hạn
now >  exp  -> đã hết hạn
```

Vì thế cách diễn đạt thường dùng là **cửa sổ nửa mở `[nbf, exp)`**. Cửa sổ thời gian chỉ là một trong các điều kiện; token có thể bị từ chối ngay cả khi `now` nằm bên trong cửa sổ.

## 10. `nbf` và caching introspection: trường hợp đặc biệt của `active=false`

Caching giúp RS giảm gọi AS, nhưng quyết định trạng thái trước `nbf` cần đặc biệt thận trọng.

### 10.1. Rủi ro khi cache `active=false` quá lâu

Giả sử:

```text
00:00:00  AS phát token (iat)
00:00:30  RS introspect, AS trả {"active":false} vì chưa đến nbf
00:00:30  RS cache kết quả âm 120 giây
00:01:00  Đến nbf, token có thể trở thành active ở AS
00:01:10  Client gọi API lần nữa
00:01:10  RS vẫn trả 401 từ cache âm cũ
00:02:30  Cache âm hết hạn, RS mới kiểm tra AS trở lại
```

Token có thể hợp lệ từ 00:01:00 nhưng RS vẫn từ chối tới 00:02:30. Đây là **lỗi độ tươi của quyết định** nếu sản phẩm yêu cầu quyền bắt đầu đúng lịch.

**Điểm khó:** response `active=false` thường **không tiết lộ `nbf`**, nên RS không biết khi nào trạng thái có thể chuyển sang true. Vì vậy thiết kế có token kích hoạt tương lai nên:

- Không cache `active=false`, **hoặc** cache âm với TTL ngắn/giới hạn rõ theo yêu cầu sản phẩm.
- Có rate limiting và kiểm soát cache size để token ngẫu nhiên không làm cạn tài nguyên.
- Không cho phép request trước `nbf`; khi cache âm hết hạn, phải introspect lại để nhận quyết định mới.
- Đảm bảo Client hiểu cơ chế chờ kích hoạt qua hợp đồng ứng dụng/AS; không khuyến khích retry dồn dập.
- Không suy đoán nguyên nhân `active=false` để tự bỏ cache trước giờ; mọi quyết định allow mới cần bằng chứng mới.

### 10.2. Rủi ro của cache `active=true`

Khi token đã active, RS có thể cache metadata trong thời gian giới hạn. Nếu AS thu hồi token hoặc thay đổi quyền, cache cũ có thể tiếp tục cho phép request.

Giới hạn TTL minh họa khi metadata có `exp` hợp lệ:

```text
positive_cache_ttl = max(
    0,
    min(max_ttl_by_policy, exp - now - safety_margin)
)
```

Hạn cache dương phải phù hợp **độ trễ thu hồi** và không vượt expiration. Nếu `exp` không được trả nhưng hợp đồng cho phép, RS cần TTL thận trọng độc lập và không bao giờ cache vô hạn.

**Không lưu cache `token → allowed=true` dùng chung cho mọi API.** Nên cache metadata đã xác minh, phân tách theo AS/tenant/ngữ cảnh bên gọi introspection và kiểm **audience, scope, quyền theo object** ở mỗi request.

### 10.3. Vô hiệu hóa cache và race condition

Khi AS thu hồi token, AS có thể gửi sự kiện invalidation để RS xóa cache. Nhưng có thể xảy ra:

1. RS gửi introspection khi token còn active.
2. AS revoke token và đẩy sự kiện invalidation.
3. RS đã xóa entry cũ.
4. Một response `active=true` cũ về muộn và bị RS ghi lại cache.

Cần version/epoch, cache generation hoặc chiến lược chống race phù hợp, kết hợp TTL ngắn làm hàng rào cuối. **`nbf` không giải quyết revocation race**: đó là hai ràng buộc khác nhau.

### 10.4. Giới hạn cache theo cả thời điểm bắt đầu và kết thúc

Nếu RS nhận một response đáng tin `active=true` cùng `nbf`, trước khi sử dụng metadata hoặc cache, RS phải bảo đảm `nbf` đã được thỏa theo policy. Một entry có `exp` gần hết hạn không được giữ lâu chỉ vì `nbf` nằm ở quá khứ.

Khi nhận `active=false`, RS không có quyền dựa vào `nbf` giả định để biến cache âm thành cache dương tại một thời điểm nào đó. **Chỉ introspection mới hoặc bằng chứng trạng thái được thiết kế tin cậy mới có thể cho phép token.**

## 11. Chọn thời điểm cấp token: nên dùng `nbf` hay cấp “đúng lúc”?

`nbf` hữu ích cho cơ chế trì hoãn hiệu lực, nhưng không phải mọi bài toán lịch trình nên giải bằng token phát trước.

| Phương án | Khi phù hợp | Điều cần chú ý |
|---|---|---|
| **Phát token trước, `nbf` ở tương lai** | AS hỗ trợ rõ token chưa hoạt động và hệ thống có lý do cần chuẩn bị credential sớm. | Bảo vệ token trước giờ kích hoạt, tránh negative cache kéo dài, cung cấp thông tin lịch cho Client. |
| **Phát token ngay trước khi cần dùng** | Service có thể gọi token endpoint ổn định khi bắt đầu công việc. | Cần xử lý outage, retry, clock skew, token acquisition burst. |
| **Dùng quy tắc nghiệp vụ tại RS** | Mốc thời gian liên quan quyền truy cập **một báo cáo cụ thể**, phiên bản dữ liệu hoặc lịch công bố. | Kiểm quyền trên object tại thời điểm thực hiện, không dùng riêng `nbf` làm chính sách công bố. |
| **Dùng scope/audience/consent phù hợp** | Mục tiêu là hạn chế thao tác hoặc API đích, không phải giờ bắt đầu. | `nbf` không thay thế authorization policy. |

**Ví dụ:** một báo cáo tài chính chỉ được xuất bản lúc 09:00. Nếu RS nhận token với `nbf=09:00`, token đó vẫn không đảm bảo rằng báo cáo có thể được công bố lúc 09:00 cho mọi người có scope đọc. RS cần chính sách phân quyền và thời gian công bố **theo báo cáo**. Nếu công bố dời lịch, có thể phải thay đổi policy, không mong rằng tất cả token đã phát tự cập nhật.

### 11.1. Client có biết `nbf` không?

Theo RFC 7662, introspection chủ yếu dành cho RS hoặc bên được AS cho phép; **Client thông thường không có quyền gọi endpoint để đọc metadata token**. Token response chuẩn có `expires_in` nhưng không bắt buộc cung cấp `nbf`.

Nếu AS phát token trước giờ có hiệu lực, hệ thống nên có **hợp đồng ứng dụng riêng** để Client biết thời điểm bắt đầu dự kiến hoặc sử dụng cơ chế đợi cấp token đúng lúc. Không yêu cầu Client đoán `nbf` từ opaque token và không khuyên Client gửi token liên tục vào API để “thử xem đã active chưa”.

## 12. `nbf` có liên quan gì đến `expires_in`?

`expires_in` là **thời lượng** thông báo trong token response, thường là số giây tính từ lúc AS tạo phản hồi; `nbf` là **timestamp tuyệt đối** ở metadata token/introspection.

Ví dụ token được phát ở 00:00:00:

```json
{
  "access_token": "opq_R72_example",
  "token_type": "Bearer",
  "expires_in": 360,
  "scope": "reports:read"
}
```

AS áp dụng `nbf=00:01:00`, `exp=00:06:00` cho ví dụ này. Client thấy `expires_in=360` có thể biết token hết hạn sau khoảng 6 phút, **không chứng minh token đã dùng được ngay**. Nếu cần dùng token trước 00:01, AS có thể trả `active=false` khi RS introspect.

**Không dùng công thức `nbf = iat + expires_in`.** Đây là hai giá trị có mục đích khác nhau. Không dùng `iat` như một cách thay thế `nbf`. Khi có `nbf` ở tương lai, khoảng sử dụng thực tế có thể ngắn hơn thời lượng tính từ lúc phát hành đến hết hạn.

## 13. `nbf` khi so sánh opaque token với JWT

Cả JWT access token và opaque access token đều có thể có ràng buộc “not before”, nhưng cách RS biết điều đó khác nhau:

| Đặc điểm | Opaque token + introspection | JWT access token |
|---|---|---|
| Nhận metadata `nbf` | AS có thể trả trường `nbf` trong introspection response. | Claim `nbf` có thể nằm trong JWT đã ký. |
| Xác thực nguồn | RS dùng kết nối tin cậy, credential introspection và response của AS. | RS xác minh chữ ký với khóa của issuer đáng tin cùng profile token. |
| Quyết định trạng thái | `active` là tín hiệu bắt buộc trong introspection. | JWT validator kiểm claims, không có `active` bắt buộc nếu chỉ xác minh offline. |
| Điều kiện thời gian | AS thường áp dụng cửa sổ hiệu lực; RS có thể kiểm thêm `nbf` nếu được trả. | RS kiểm `nbf` và `exp` trong claims theo profile/thư viện. |
| Thu hồi trước hạn | Lần introspection mới có thể nhận `active=false`; cache tạo trễ. | JWT vẫn có thể kiểm chữ ký thành công tới `exp` nếu không có denylist/trạng thái online. |
| Bảo mật đầu vào | Không đọc `nbf` từ chuỗi opaque. | Không đọc `nbf` từ payload JWT chưa xác minh rồi quyết định cấp quyền. |

**JWT có `nbf` hợp lệ không tự động là token truy cập API hợp lệ.** RS phải kiểm issuer, audience, expiration, JWT profile/type, signature và scope. Đặc biệt, **ID token** OpenID Connect không phải access token cho RS, dù có `nbf`/`exp` và cùng issuer.

Nếu hệ thống đang chuyển đổi opaque ↔ JWT, kiểm thử **cùng một mốc `nbf`** ở cả hai nhánh, với chính sách leeway rõ ràng, tránh nhánh này cho phép trước giờ còn nhánh kia từ chối. Không tự động chuyển JWT sai chữ ký sang introspection như đường vòng xác minh.

## 14. Các lỗi tích hợp với `nbf` thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Coi `nbf` và `iat` là một. | Cho phép token chưa tới giờ hoặc từ chối token hợp lệ. | Xử lý từng trường đúng ngữ nghĩa. |
| Chỉ kiểm `exp`. | Token có `nbf` tương lai vẫn được dùng sớm. | Yêu cầu `active=true`, kiểm `nbf` khi được trả/theo hợp đồng. |
| Chỉ kiểm `nbf`, bỏ `active`. | Token đã revoke có thể được chấp nhận. | `active` là điều kiện bắt buộc cho mô hình introspection. |
| Coi `active=false` là token bị thu hồi vĩnh viễn. | Cache âm quá lâu và chặn token có thể hợp lệ sau `nbf`. | Không đoán lý do; TTL cache âm ngắn hoặc không cache. |
| Chấp nhận `"nbf":"1893456060"` như số không kiểm tra. | Schema bị biến đổi tùy tiện và có thể tạo lỗi thời gian. | Strict parser với định dạng đã thống nhất. |
| So `nbf` theo giây với `Date.now()` theo mili-giây. | Tất cả token bị từ chối hoặc nhận sai giờ. | Quy đổi đơn vị rõ ràng. |
| Nới clock skew vài phút dù cần kích hoạt đúng giờ. | Token được chấp nhận sớm ngoài chính sách. | Leeway nhỏ hoặc bằng 0, đồng bộ đồng hồ. |
| Tin header `X-Not-Before` từ Client. | Client tự sửa giờ hiệu lực. | Chỉ dùng metadata từ AS đáng tin cậy. |
| Thấy `active=true` là bỏ audience/scope. | Token của API khác được chấp nhận. | Kiểm issuer, audience, scope và quyền object. |
| Không phân biệt lỗi introspection với `active=false`. | 401 sai ngữ nghĩa, che giấu sự cố AS hoặc lỡ cho qua. | Fail closed, phân loại lỗi mạng/HTTP/schema riêng. |
| Cache `token → allowed=true` trên gateway chung. | Token có thể được dùng nhầm API/tenant. | Cache metadata theo nguồn, kiểm policy ở từng route. |
| Dùng `nbf` để thay business calendar. | Báo cáo/tài nguyên có thể bị mở sai lịch. | Thêm kiểm soát thời gian/permission ở nghiệp vụ. |

## 15. Ma trận kiểm thử trường `nbf`

Một bộ test cần kiểm tra **phản hồi thực từ AS** lẫn **quyết định tại RS**. Cần chủ động dịch chuyển đồng hồ trong môi trường test có kiểm soát hoặc dùng clock abstraction, không sửa giờ toàn máy production.

| Kịch bản | Dữ liệu/trạng thái | Kỳ vọng |
|---|---|---|
| Trước `nbf` 1 giây | `now = nbf - 1`. | Token chưa được chấp nhận theo chính sách không leeway. |
| Đúng `nbf` | `now = nbf`. | Thỏa ràng buộc Not Before; vẫn phải kiểm `active` và quyền khác. |
| Sau `nbf` 1 giây | `now = nbf + 1`. | Thỏa ràng buộc thời gian bắt đầu. |
| Đúng `exp` | `now = exp`. | Token hết hạn, không được chấp nhận. |
| `nbf` lớn hơn `exp` | `nbf > exp`. | Response không tạo cửa sổ hợp lệ, phải từ chối. |
| `nbf` bằng `exp` | `nbf = exp`. | Không có cửa sổ hợp lệ; từ chối. |
| Chưa đến `nbf`, introspection | AS trả `{"active":false}`. | RS từ chối; không tự suy token bị revoke. |
| Đã đến `nbf`, introspection | AS trả `active=true` và metadata hợp lệ. | RS có thể chấp nhận nếu issuer/aud/scope/quyền đạt. |
| `active=true` nhưng `nbf` tương lai | Response AS mâu thuẫn với policy thời gian. | RS fail closed, cảnh báo. |
| Không có `nbf` | Trường optional, contract không yêu cầu. | RS dựa vào `active` và các kiểm tra khác. |
| Thiếu `nbf` nhưng contract bắt buộc | Response thiếu trường. | Từ chối và báo lỗi tích hợp. |
| `nbf` là chuỗi | `"nbf":"1893456060"`. | Từ chối sai kiểu theo schema kiểm chặt. |
| `nbf` là null/mảng/object | JSON không phù hợp. | Từ chối sai schema. |
| AS trả HTTP 5xx | Chưa có response hợp lệ. | Fail closed; dùng cache còn hiệu lực chỉ khi policy cho phép. |
| AS trả `active=false` do token bị revoke | Token chưa tới/đã qua `nbf` không liên quan. | Từ chối token. |
| Cache `active=false` trước `nbf` | Negative cache TTL 120 giây, `nbf` đến sau 30 giây. | Nhận diện độ trễ kích hoạt; điều chỉnh policy cache. |
| Cache `active=true` gần `exp` | Token còn 5 giây, policy cache 30 giây. | Cache dương không vượt expiration. |
| Sai audience | `active=true`, `nbf` đã qua, `aud` là API khác. | `401 invalid_token`. |
| Thiếu scope | `active=true`, `nbf` đã qua, scope không đủ. | `403 insufficient_scope`. |
| Tenant không hợp lệ | `active=true`, `nbf` đã qua, sai tenant. | Từ chối theo quyền nghiệp vụ/tenant. |
| Đồng hồ RS lệch | RS chậm hoặc nhanh vài giây so AS. | Theo chính sách leeway đã duyệt; không bỏ qua `active=false`. |
| JWT/opaque song song | Cùng ngữ nghĩa Not Before, hai cơ chế xác minh. | Không có nhánh nào chấp nhận trước giờ ngoài chính sách. |

**Test ở mốc giây chính xác** nên dùng clock được tiêm vào (dependency injection) hoặc mock time trong AS/RS test. Cần kiểm cả trường hợp gửi introspection ngay trước `nbf`, response đến sau `nbf`: nếu response là `active=false`, RS **không tự đổi nó thành true** vì đồng hồ lúc nhận đã qua mốc; phải gọi lại AS theo chính sách.

## 16. Case study: token xem báo cáo được kích hoạt theo lịch

**Bối cảnh giả định:**

- Authorization Server: `https://auth.example.com`.
- Resource Server: `https://reports-api.example.com`.
- Client: `reports-web`.
- Scope: `reports:read`.
- Token: opaque bearer access token.
- AS phát token lúc **00:00:00 UTC**, `nbf=00:01:00`, `exp=00:06:00` theo ví dụ ngày 2030-01-01.
- RS dùng introspection và có chính sách cache dương tối đa **10 giây**.
- RS còn kiểm tenant và quyền trên báo cáo.

### 16.1. Khi Client gọi API sớm

Tại 00:00:30, Client gọi `GET /v1/reports/42`. AS trả `active=false` vì chưa đến `nbf`. RS trả `401 invalid_token` hoặc mã lỗi token không được chấp nhận theo hợp đồng Bearer.

**Không trả dữ liệu**, dù bản báo cáo tồn tại và Client đang có chuỗi token. Không suy đoán lý do trạng thái để tiết lộ lịch kích hoạt cho người không được phép.

### 16.2. Khi đến thời gian bắt đầu

Tại 00:01:05, Client gọi lại theo lịch của ứng dụng. RS introspect mới; AS trả `active=true` và metadata `nbf`, `exp`, `aud`, `scope`.

RS kiểm:

1. Introspection response đến từ AS tin cậy và `active` đúng Boolean.
2. `nbf <= now < exp`.
3. Audience đúng `https://reports-api.example.com`.
4. Scope chứa chính xác `reports:read`.
5. Người dùng hoặc Client có quyền trên báo cáo 42/tenant đó.

Chỉ sau các kiểm tra trên RS mới trả dữ liệu.

### 16.3. Token bị thu hồi lúc 00:03:00

AS revoke token trước `exp`. Nếu RS vừa cache `active=true`, có thể cần tới **10 giây** hoặc cơ chế invalidation để phát hiện thu hồi. `nbf` đã qua **không giúp** phát hiện revoke. RS phải có policy cache phù hợp SLA và fail closed khi không có bằng chứng xác minh còn hiệu lực.

### 16.4. Hạn chế của giải pháp

Nếu báo cáo có lịch công bố riêng bị dời từ 00:01 sang 00:10, token `nbf=00:01` **không thể tự cập nhật lịch nghiệp vụ**. RS vẫn phải kiểm lịch công bố của bản báo cáo. Khi Client cần một token thật sự không được dùng trước lịch mới, AS phải xét lại issuance/revocation và áp dụng policy tương ứng.

## 17. Câu hỏi tự kiểm tra

**1.** `nbf` và `iat` khác nhau thế nào?  
**Trả lời:** `iat` là mốc token được phát hành; `nbf` là mốc sớm nhất token được chấp nhận. Có thể phát token trước khi được phép dùng.

**2.** Introspection lúc 08:59:59 trả `active=false` cho token `nbf=09:00:00`. Tới 09:00:00, RS có thể tự biến response đã cache thành `active=true` không?  
**Trả lời:** Không. Response `active=false` không tiết lộ chắc lý do và không thể được nâng thành true bằng tính toán thời gian. Phải có xác minh mới hoặc cơ chế trạng thái tin cậy khác.

**3.** Response có `active=true`, `nbf` đã qua nhưng `aud` là API thanh toán, còn RS là API báo cáo. API báo cáo có được nhận token không?  
**Trả lời:** Không. Cần audience đúng, scope và quyền nghiệp vụ ngoài điều kiện thời gian.

**4.** Tại `now == nbf`, token có được sử dụng không?  
**Trả lời:** Điều kiện Not Before được thỏa theo quy tắc nghiêm ngặt; nhưng token chỉ được chấp nhận nếu `active=true` và các điều kiện khác đạt.

**5.** AS không trả `nbf` trong response `active=true`. Đây có luôn là lỗi không?  
**Trả lời:** Không. `nbf` là trường tùy chọn theo RFC 7662. Nếu hợp đồng RS yêu cầu nó thì thiếu trường là lỗi tích hợp; nếu không, RS dựa vào `active` và policy đã thống nhất.

**6.** Tại sao không nên cache `active=false` 5 phút nếu hệ thống có token kích hoạt tương lai?  
**Trả lời:** Token có thể chuyển từ chưa hoạt động sang hoạt động ở mốc `nbf`; cache âm dài làm RS tiếp tục từ chối sau thời điểm hiệu lực.

**7.** Một token `nbf` đã qua, `exp` chưa tới, nhưng introspection timeout. RS có thể nhận token không?  
**Trả lời:** Không nếu không có cache còn hiệu lực theo chính sách. Chuỗi opaque không tự chứng minh trạng thái; RS phải fail closed.

## 18. Tài liệu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` và các metadata trong response, bao gồm `nbf`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): ngữ nghĩa claim `nbf`, `exp`, `iat` và NumericDate; dung sai clock skew đối với kiểm tra JWT.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): quyền và quá trình phát access token, `expires_in` và các grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách Client gửi bearer token và mã lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token trước khi hết hạn.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): cách kiểm JWT access token khi so sánh với opaque token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các thực hành bảo vệ token, chống sử dụng sai và giảm rủi ro bearer token.

**Ghi nhớ:** `nbf` nghĩa là **Not Before** — token không được chấp nhận trước một thời điểm UTC cụ thể. Trong introspection response RFC 7662, `nbf` là **metadata tùy chọn**, còn `active` là **Boolean bắt buộc**. Với opaque token, Resource Server phải dựa vào **AS đáng tin cậy**, kiểm cửa sổ `[nbf, exp)` khi có dữ liệu phù hợp và luôn đối chiếu **audience, scope, quyền nghiệp vụ**. Đặc biệt, **`active=false` trước `nbf` không được cache quá lâu hoặc tự nâng thành true**, và mọi lỗi xác minh phải được xử lý **fail closed**.
