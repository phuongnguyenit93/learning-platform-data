# Kiểm tra not-before (`nbf`) khi xác minh opaque access token

> **Chương:** Token validation  
> **Bài học:** Kiểm tra not-before  
> **Phạm vi:** OAuth 2.0, opaque access token, phản hồi introspection theo RFC 7662, thời gian hiệu lực token và quyết định của Resource Server.  
> **Mục tiêu:** Hiểu chính xác `nbf`, kiểm tra đúng ranh giới thời gian, phân biệt `nbf` với `iat`/`exp`, xử lý clock skew và caching, không chấp nhận token sớm hoặc bỏ qua lỗi xác minh.

## 1. Not-before bảo vệ điều gì?

Một access token không nhất thiết được phép sử dụng ngay tại thời điểm nó được phát hành. Hệ thống có thể chuẩn bị token trước cho một đợt kích hoạt, một cửa sổ truy cập hoặc một cơ chế cấp quyền có hiệu lực trong tương lai. Trường **`nbf` (not before)** diễn đạt **thời điểm sớm nhất token được phép chấp nhận để xử lý**.

Ví dụ Authorization Server (AS) tạo một opaque access token lúc 10:00 UTC, nhưng quyền đọc Orders API chỉ bắt đầu lúc 10:05 UTC. Khi đó:

```text
Token được phát hành: 2030-01-01 10:00:00 UTC
Not-before (nbf):    2030-01-01 10:05:00 UTC
Expiration (exp):    2030-01-01 11:00:00 UTC

10:04:59 UTC  -> chưa được phép sử dụng
10:05:00 UTC  -> đã đạt not-before, tiếp tục kiểm các điều kiện khác
11:00:00 UTC  -> đã hết hạn, không được sử dụng
```

Vì opaque token thường chỉ là một **chuỗi bí mật dùng làm reference**, `nbf` không cần nằm trong các ký tự token. AS lưu hoặc tính thời điểm này theo trạng thái cấp quyền rồi có thể trả metadata qua **OAuth 2.0 Token Introspection**. Resource Server (RS) cần xem xét thời gian **cùng** hiệu lực, audience, scope và quyền tài nguyên trước khi cho request chạy.

**Điểm quan trọng:** vượt qua mốc `nbf` **không** đồng nghĩa được phép gọi API. Token vẫn có thể bị thu hồi, hết hạn, sai issuer, sai audience, thiếu scope hoặc không có quyền với tài nguyên được yêu cầu.

## 2. Chuẩn RFC định nghĩa `nbf` như thế nào?

Theo [RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2), `nbf` trong **introspection response** là trường **tùy chọn (OPTIONAL)**, có kiểu **integer timestamp**, đo bằng số **giây** kể từ 1970-01-01 00:00:00 UTC, chỉ thời điểm token chưa được sử dụng trước đó.

[RFC 7519, mục 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) định nghĩa claim `nbf` cho JWT với quy tắc: thời gian hiện tại phải **lớn hơn hoặc bằng** thời điểm not-before. RFC 7519 cho phép một độ dung sai nhỏ để bù sai lệch đồng hồ, nhưng mức dung sai phải được thiết kế và kiểm soát.

Có ba điểm cần nhớ:

1. **`nbf` là ranh giới bắt đầu hiệu lực**, không phải thời điểm hết hạn.
2. **`nbf` không bắt buộc có** trong mọi phản hồi introspection RFC 7662. Hợp đồng AS–RS có thể chặt hơn tiêu chuẩn.
3. **Không diễn giải `nbf` như chuỗi ngày giờ, phút hoặc mili giây** trong phản hồi RFC 7662: định dạng chuẩn là số nguyên giây Unix time.

Ví dụ phản hồi introspection có trường `nbf`:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "nbf": 1893492300,
  "exp": 1893495600
}
```

Ví dụ này chỉ hợp lý khi AS và RS đang kiểm tra **sau thời điểm `nbf`**, các điều kiện khác vẫn hợp lệ và AS đã quyết định token `active: true`. Nếu thời gian hiện tại chưa đạt `nbf`, phản hồi `active: true` sẽ mâu thuẫn với mục đích không được sử dụng sớm của token; RS phải bảo đảm không chấp nhận sớm theo chính sách của mình.

### `nbf` trong introspection khác `nbf` trong JWT ở đâu?

**Ngữ nghĩa thời gian giống nhau**, nhưng nguồn dữ liệu mà RS kiểm tra khác:

- Với **opaque reference token**, AS giữ trạng thái và có thể đưa `nbf` vào kết quả introspection; AS có thể trả `active: false` nếu token chưa đến giờ có hiệu lực.
- Với **JWT access token được RS xác minh cục bộ**, RS kiểm chữ ký và claim `nbf` được bảo vệ bởi chữ ký, không phải hỏi AS trên mỗi request theo mặc định.
- Với **JWT cũng được introspect**, RS phải tuân thủ chính sách kết hợp: kiểm kết quả từ AS và những claim hoặc ràng buộc bắt buộc theo hợp đồng.

Không được dựa vào việc chuỗi token “trông giống JWT” hay “trông ngẫu nhiên” để tự bỏ qua kiểm thời gian.

## 3. Ba mốc `iat`, `nbf`, `exp`: đừng nhầm lẫn

| Trường | Ý nghĩa | Quy tắc kiểm thời gian |
| --- | --- | --- |
| `iat` (*issued at*) | Thời điểm token **được phát hành** | Là metadata về tuổi token; không tự làm token active |
| `nbf` (*not before*) | Thời điểm **sớm nhất được chấp nhận** | Theo so sánh nghiêm ngặt: `now >= nbf` |
| `exp` (*expiration time*) | Thời điểm token **không còn được chấp nhận** | Theo so sánh nghiêm ngặt: `now < exp` |

Giả sử các mốc được AS cấp phù hợp với nhau:

```text
             iat                nbf                    exp
              |                  |                      |
------------- 10:00 ------------ 10:05 ---------------- 11:00 -------->
              |  CHƯA ĐƯỢC DÙNG  |    CỬA SỔ CÓ THỂ DÙNG |
                                 (nếu các điều kiện khác thỏa)
```

Điều kiện thời gian thường dùng cho một token có `nbf` và `exp` là:

```text
now >= nbf && now < exp
```

Tức cửa sổ thời gian hợp lệ là **[`nbf`, `exp`)**: bao gồm đúng thời điểm `nbf`, nhưng không bao gồm đúng thời điểm `exp`.

`iat` **không thay thế** `nbf`. Chẳng hạn token được phát hành lúc 10:00 nhưng có `nbf` là 10:05. Nếu code dùng `iat` để kiểm hiệu lực bắt đầu, token có thể được dùng sớm 5 phút.

### Có bắt buộc `iat <= nbf < exp` không?

Đây là **ràng buộc dữ liệu hợp lý cho ví dụ token được chuẩn bị trước**, và AS nên kiểm các mốc để tránh cấp token không thể sử dụng. Tuy nhiên, không được khẳng định ba trường luôn phải tồn tại hoặc có cùng quan hệ như một yêu cầu bắt buộc của mọi token OAuth: các trường đều là metadata tùy chọn trong RFC 7662, các AS có chính sách khác nhau.

Ví dụ `nbf >= exp` làm cửa sổ sử dụng rỗng nếu dùng kiểm tra nghiêm ngặt. AS nên phát hiện cấu hình sai này khi cấp token hoặc khi tính hiệu lực, thay vì cố chấp nhận token bằng cách nới điều kiện.

## 4. Hiểu chính xác ranh giới thời gian

Xét token có `nbf = 1893492300` (2030-01-01 10:05:00 UTC) và `exp = 1893495600` (11:00:00 UTC).

| Đồng hồ RS (UTC) | Quan hệ với `nbf` | Trạng thái riêng của kiểm `nbf` | Quyết định tổng thể |
| --- | --- | --- | --- |
| 10:04:58 | `now < nbf` | Chưa đạt | Từ chối, dù scope/audience đúng |
| 10:04:59 | `now < nbf` | Chưa đạt | Từ chối |
| **10:05:00** | **`now == nbf`** | **Đã đạt** | Có thể tiếp tục kiểm các điều kiện khác |
| 10:05:01 | `now > nbf` | Đã đạt | Có thể tiếp tục kiểm |
| 10:59:59 | Đã qua `nbf` | Đã đạt | Nếu chưa hết hạn và còn quyền thì có thể chấp nhận |
| **11:00:00** | Đã qua `nbf` | Đã đạt | **Từ chối vì `exp`**, dù `nbf` đúng |

Với điều kiện `now >= nbf`, sai lầm off-by-one phổ biến là dùng `now > nbf`. Điều này từ chối sai ở đúng giây `nbf`. Ngược lại, dùng `now > nbf - 60` sẽ chấp nhận token **sớm tới 60 giây**, cần được xem là một quyết định bảo mật có chủ đích chứ không phải chỉnh sửa vô hại.

### `nbf` là ngưỡng thời gian, không phải một công việc theo lịch

AS không nhất thiết phải chạy job chuyển trạng thái từ `pending` sang `active` đúng giây `nbf`. Nó có thể lưu timestamp rồi đánh giá thời gian hiện tại khi introspect. Điều quan trọng là **mọi điểm ra quyết định** dùng cách kiểm nhất quán; một replica hoặc cache không được giữ trạng thái cũ quá lâu khiến token bị chấp nhận sớm hoặc bị từ chối quá hạn.

## 5. Cách kiểm Unix timestamp và đơn vị giây

Một trong những lỗi nguy hiểm nhất là so sánh **mili giây** với **giây**.

Trong JavaScript:

```javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(Date.now() / 1000);

// Ví dụ phản hồi RFC 7662:
// nbf = 1893492300 (giây Unix)
const nbf = 1893492300;

// ĐÚNG: cùng đơn vị giây.
const mayStart = nowSeconds >= nbf;

// SAI: trộn milliseconds với seconds.
// Giá trị Date.now() thường lớn hơn nbf rất nhiều lần.
const incorrectlyAllowed = nowMilliseconds >= nbf;
```

So sánh sai đơn vị có thể khiến token chưa đạt `nbf` bị cho phép ngay. Đừng dùng `new Date(nbf)` vì constructor `Date` của JavaScript diễn giải số này là **mili giây**; nếu cần biểu diễn thời gian cho audit, hãy dùng `new Date(nbf * 1000)`.

Theo RFC 7662, `nbf` là **integer**. Một số lỗi dữ liệu phải được xử lý rõ:

```json
{"active": true, "nbf": 1893492300}
```

Phù hợp về kiểu. Ngược lại:

```json
{"active": true, "nbf": "1893492300"}
```

Sai kiểu trong hợp đồng RFC 7662. Và:

```json
{"active": true, "nbf": 1893492300000}
```

Đây có vẻ là **mili giây** được đặt nhầm vào một trường quy định giây. Không tự chia 1.000 dựa trên phỏng đoán nếu hợp đồng không cho phép: hành vi “tự sửa” dữ liệu sai có thể che lỗi tích hợp.

**Khuyến nghị thực thi:** với phản hồi introspection JSON, kiểm `Number.isSafeInteger(nbf)` trong JavaScript khi trường có mặt; không ép kiểu `"1893492300"` thành số và cũng không mặc định `null` là 0.

## 6. Authorization Server cần tính hiệu lực như thế nào?

Trong mô hình opaque reference token, AS nắm trạng thái: token tồn tại, grant có còn hiệu lực, token đã revoked chưa, và các mốc thời gian như `not_before` hoặc `expires_at`.

Một mô hình logic đơn giản:

```text
token_active =
    token_exists
    AND token_not_revoked
    AND grant_is_usable
    AND (not_before_is_absent OR now >= not_before)
    AND now < expires_at
    AND other_AS_policy_conditions
```

Đây là **quy tắc triển khai minh họa**, không phải một công thức bắt buộc cho mọi Authorization Server. AS có thể còn ràng buộc theo client, chủ thể, phiên, thiết bị và chính sách cấp quyền. Nếu đặt thời điểm `nbf` trong tương lai, AS nên đảm bảo token **không được coi là đang hoạt động trước mốc đó**.

### Khi token chưa tới `nbf`, AS trả gì?

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), trường `active` là boolean **bắt buộc**; token chưa nằm trong cửa sổ được phép sử dụng nên thông thường có phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Quan trọng: phản hồi này **không nhất thiết cho RS biết lý do**. Token có thể chưa tới `nbf`, đã hết hạn, bị thu hồi, không tồn tại hoặc không được caller introspection biết trạng thái. RFC 7662 định hướng **không tiết lộ thêm metadata** trong phản hồi inactive để tránh bị khai thác dò thông tin.

Vì vậy, RS **không được kỳ vọng** nhận `nbf` trong response `active: false` để hiển thị cho client “hãy thử lại lúc 10:05”. Việc trả mốc hiệu lực nhạy cảm ra ngoài cần một hợp đồng riêng, đánh giá rủi ro tiết lộ và không được phá ngữ nghĩa introspection.

### Pseudocode phía AS

```javascript
async function introspectOpaqueAccessToken(rawToken, authenticatedRs) {
  // Giả định caller introspection đã được xác thực và phân quyền.
  // tokenStore và grantStore là nguồn dữ liệu tin cậy.
  const token = await tokenStore.findBySecretHandle(rawToken);
  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);

  if (
    token.revokedAt !== null ||
    (token.notBefore !== null && now < token.notBefore) ||
    now >= token.expiresAt
  ) {
    return { active: false };
  }

  const grant = await grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt !== null) {
    return { active: false };
  }

  if (!canInspectToken(authenticatedRs, token)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    nbf: token.notBefore ?? undefined,
    exp: token.expiresAt
  };
}
```

Đây chỉ là pseudocode để thấy nơi **so sánh thời gian**. `findBySecretHandle` trong thực tế có thể dùng hash/HMAC lookup thay vì lưu token thô; hàm không thể thay thế logic xác thực OAuth, input validation, TLS, auditing và xử lý lỗi. Nếu kho token/grant bị timeout, **không được trả `active: true`**. Khi không xác minh được do lỗi hạ tầng, nên phân biệt lỗi vận hành với kết quả inactive đã được AS xác định.

## 7. Resource Server phải làm gì với `nbf` trong introspection response?

RS gửi opaque token đến AS qua endpoint introspection đã cấu hình và được bảo vệ:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Nếu AS trả `{"active": false}`, RS **từ chối request API ngay**; không giả định token sẽ sớm hợp lệ rồi cho phép trước. Với một token active, RS tiếp tục kiểm các trường bắt buộc theo hợp đồng triển khai:

1. `active` phải là boolean `true` đúng nghĩa.
2. Nếu `nbf` có mặt, kiểm kiểu số nguyên và thời gian hiện tại **không sớm hơn `nbf`**, trừ một clock-skew leeway nhỏ được chính sách cho phép.
3. `exp` còn hợp lệ, token đúng issuer và audience.
4. Scope đủ cho endpoint; các ràng buộc sender nếu có được kiểm chứng.
5. Quyền trên đối tượng cụ thể (owner, tenant, ACL) tiếp tục phải được đánh giá.

```mermaid
flowchart TD
    A[RS nhận opaque access token] --> B[Gọi introspection hoặc đọc cache còn hợp lệ]
    B --> C{Có kết quả xác minh đáng tin?}
    C -->|Không| D[Từ chối, thường 503 nếu lỗi hạ tầng]
    C -->|Có| E{active === true?}
    E -->|Không| F[401 invalid_token]
    E -->|Có| G{nbf có mặt?}
    G -->|Có| H{nbf đúng kiểu và đã đến giờ?}
    H -->|Không| F
    H -->|Có| I[Kiểm exp, iss, aud, scope, binding]
    G -->|Không| I
    I -->|Không đạt| J[401/403 tùy lý do]
    I -->|Đạt| K{Quyền đối tượng hợp lệ?}
    K -->|Không| L[403 hoặc 404 theo chính sách]
    K -->|Có| M[Cho phép xử lý request]
```

Một chi tiết quan trọng: nếu AS trả `active: true` **trong khi `nbf` vẫn ở tương lai**, RS không nên bỏ qua mâu thuẫn đó. Với chính sách nghiêm ngặt, RS từ chối token; đồng thời phát tín hiệu vận hành để kiểm tra đồng hồ hoặc logic AS.

### Trường `nbf` không có trong response

`nbf` là OPTIONAL theo RFC 7662 nên việc thiếu nó **không tự động làm response sai chuẩn**. Có hai mô hình:

- **Hợp đồng A:** AS chịu trách nhiệm áp dụng mọi điều kiện kích hoạt trước khi đặt `active: true`; RS không yêu cầu `nbf` được trả. Nếu không có `nbf`, RS vẫn phải kiểm `active`, expiry/audience/scope và quyền nghiệp vụ theo policy.
- **Hợp đồng B:** RS bắt buộc kiểm mốc `nbf` cục bộ do yêu cầu kiểm toán hoặc phân quyền. AS phải cam kết trả `nbf` theo schema; nếu trường thiếu, RS phải **fail closed** và báo lỗi tích hợp.

Không được thay `nbf` bị thiếu bằng `iat`, `exp`, thời điểm nhận request hay giá trị do client gửi. Cũng không được ép `nbf: null` thành `0` rồi xem là hợp lệ.

## 8. Clock skew: vì sao hai máy có thể bất đồng về thời gian?

**Clock skew** là sai lệch giữa đồng hồ tại AS, RS, gateway hoặc máy chủ khác. Ví dụ:

```text
Thời gian chuẩn thực tế: 10:05:00
AS clock:             10:05:00
RS clock:             10:04:58  (chậm 2 giây)

nbf của token:        10:05:00
```

Ở thời điểm thực tế 10:05:00, AS có thể xem token active, nhưng RS chậm 2 giây kiểm nghiêm ngặt sẽ thấy `now < nbf` và từ chối thêm 2 giây. Đó là **false negative** do sai lệch thời gian. Trường hợp nguy hiểm hơn là RS **chạy nhanh**: nếu AS không áp dụng `nbf` trong `active`, RS có thể cho phép token **sớm hơn thời gian chuẩn**.

### Leeway nhỏ giúp gì và đánh đổi gì?

Nếu chính sách cho phép clock-skew leeway `L` giây, quy tắc ở RS có thể là:

```text
now + L >= nbf
```

Với `L = 2`, RS có thể chấp nhận token **sớm tối đa 2 giây theo đồng hồ của nó**. Điều đó giảm false negative ở ranh giới, nhưng cũng làm giảm độ nghiêm ngặt của thời điểm kích hoạt. **Leeway không phải quyền mặc định để luôn mở sớm**: với token chỉ được mở sau một sự kiện bảo mật/quy định chặt chẽ, chọn `L = 0` hoặc cơ chế xác minh thời gian tập trung phù hợp hơn.

| Chính sách | Điều kiện | Tác động |
| --- | --- | --- |
| **Nghiêm ngặt** | `now >= nbf` | Không tự cho phép sớm; có thể từ chối ngắn nếu đồng hồ RS chậm |
| **Leeway 2 giây** | `now + 2 >= nbf` | Giảm từ chối do skew nhỏ, chấp nhận tối đa 2 giây sớm theo đồng hồ RS |
| **Leeway 5 phút** | `now + 300 >= nbf` | Có thể cho phép sớm nhiều phút; rủi ro nếu mốc kích hoạt là bắt buộc nghiêm ngặt |

[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) thừa nhận leeway nhỏ để bù clock skew trong kiểm JWT. Với introspection, cách AS và RS dùng leeway phải được **thỏa thuận rõ**. Nếu AS trả `active: false`, RS không được tự bỏ qua chỉ vì đồng hồ local cho thấy đã tới `nbf` hoặc vì đã cấu hình leeway.

**Cách ưu tiên:** đồng bộ đồng hồ bằng hệ thống thời gian đáng tin cậy, giám sát skew, dùng UTC/Unix timestamp và giới hạn leeway theo threat model. Không dùng leeway lớn để che giấu lỗi đồng bộ đồng hồ kéo dài.

## 9. Phân biệt từ chối vì chưa đạt `nbf` và lỗi introspection

Các trạng thái này **không giống nhau**:

| Tình huống | AS trả gì? | RS nên làm gì? |
| --- | --- | --- |
| Token chưa đến `nbf`, AS đã xác minh trạng thái | Thường HTTP `200`, JSON `{"active": false}` | Từ chối token, thường `401 invalid_token` |
| AS trả `active: true` nhưng metadata `nbf` lớn hơn giờ RS và không được leeway cho phép | Metadata mâu thuẫn với chính sách chấp nhận | RS từ chối như token chưa thể dùng; ghi nhận bất đồng thời gian/policy |
| `nbf` có mặt nhưng kiểu sai, ví dụ chuỗi hoặc `null` | Phản hồi không đúng schema trường tùy chọn | Từ chối; ghi lỗi hợp đồng/tích hợp nếu cần |
| AS trả HTTP `401` vì credential của RS sai | Lỗi xác thực bên **gọi introspection** | RS fail closed, xử lý như lỗi cấu hình/hạ tầng, không kết luận token người dùng sai |
| AS trả `5xx`, timeout hoặc TLS lỗi | Không có kết quả trạng thái tin cậy | RS fail closed, thường `503` nếu không có cache hợp lệ theo chính sách |
| AS trả `200` nhưng không có `active` | Phản hồi sai hợp đồng RFC 7662 | Không cho phép; báo lỗi tích hợp |

Mẫu phản hồi của RS cho một access token không được AS công nhận là đang hoạt động:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không nên công bố chi tiết `nbf` hoặc lý do thu hồi cho client khi AS chỉ nói `active: false`, tránh biến API thành công cụ dò trạng thái token. Hệ thống có thể có kênh quản trị riêng để giải thích mốc kích hoạt cho người có quyền, nhưng đó là hợp đồng khác với RFC 7662.

## 10. Cache introspection trước và sau thời điểm `nbf`

Caching có thể tạo **hai vấn đề khác nhau** với token chưa tới thời điểm kích hoạt.

### 10.1. Cache `active: false` quá lâu làm token bị chặn sau khi đã tới giờ

Ví dụ:

```text
10:00:00  AS cấp opaque token, nbf=10:05:00.
10:04:50  RS introspect -> active=false.
          RS cache kết quả inactive trong 30 giây.
10:05:00  Token đạt nbf; AS giờ có thể trả active=true.
10:05:05  RS vẫn dùng cache active=false -> từ chối.
10:05:20  Cache hết; RS introspect lại -> active=true.
```

Đây là **false negative do negative cache**. Nếu hệ thống phải cho phép sử dụng gần sát mốc `nbf`, có thể chọn **không cache `active: false`** hoặc chỉ cache rất ngắn. Khi AS không tiết lộ lý do inactive và không trả `nbf`, RS **không thể tính chính xác** khi nào token sẽ chuyển sang active. Không được suy đoán `nbf` từ cấu trúc token để tối ưu cache.

### 10.2. Cache `active: true` nhưng bỏ qua kiểm thời gian cục bộ

Nếu AS trả metadata có `nbf`, RS không được biến toàn bộ dữ liệu cache thành một cờ `authorized=true` sử dụng vô thời hạn. RS vẫn phải áp dụng `nbf`, `exp`, audience, scope và quyền nghiệp vụ phù hợp tại **thời điểm mỗi request**.

Tình huống `active: true` với `nbf` tương lai là tín hiệu bất thường và cần bị từ chối theo chính sách; việc cache một phản hồi như vậy không biến nó thành một bằng chứng được phép dùng sớm.

### 10.3. Cache liên quan thu hồi và expiry

Ngay cả khi token đã qua `nbf`, AS có thể thu hồi trước `exp`. RS có thể tiếp tục dùng cache `active: true` đến hết TTL nếu không có invalidation, tạo **cửa sổ trạng thái cũ**.

Đối với response active có `exp`, giới hạn TTL thường được thiết kế như:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Không cache quá hạn `exp`, không gia hạn TTL vô hạn do AS outage. Với mức thu hồi yêu cầu nhanh, cần TTL ngắn hoặc cơ chế invalidation đáng tin cậy. **`nbf` giải quyết lúc bắt đầu**, **`exp` giải quyết lúc kết thúc**, còn **revocation** thay đổi hiệu lực động; cả ba phải được đánh giá theo ngữ cảnh.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant X as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Gọi API trước nbf
    RS->>X: Tra cache
    X-->>RS: Miss
    RS->>AS: Introspect
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
    Note over RS,AS: Nếu cache inactive thì phải TTL ngắn theo policy
    C->>RS: Gọi lại sau nbf
    RS->>X: Tra cache (miss/hết TTL)
    RS->>AS: Introspect lại
    AS-->>RS: active=true, nbf, exp, scope, aud
    RS->>RS: Kiểm đầy đủ và quyền đối tượng
    RS-->>C: Kết quả theo phân quyền
```

## 11. Pseudocode kiểm `nbf` phía Resource Server

Đoạn JavaScript sau tập trung vào **kiểm tra mốc thời gian** và các điều kiện tối thiểu của một API. Nó giả định `info` là response introspection **đã lấy từ AS tin cậy và parse thành công**; các lỗi mạng, HTTP `401` tại introspection, timeout và schema không hợp lệ phải được xử lý riêng ở lớp gọi.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

// Chọn 0 nếu chính sách yêu cầu không sử dụng sớm.
// Không tự đặt leeway lớn để sửa lỗi đồng hồ.
const NBF_LEEWAY_SECONDS = 0;

function validateOrdersReadToken(info, nowSeconds) {
  if (!info || info.active !== true) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  if (!Number.isSafeInteger(nowSeconds)) {
    throw new Error("nowSeconds must be integer Unix seconds");
  }

  // nbf OPTIONAL theo RFC 7662. Nếu được trả phải là integer.
  const hasNbf = Object.prototype.hasOwnProperty.call(info, "nbf");
  if (hasNbf && !Number.isSafeInteger(info.nbf)) {
    return {
      allowed: false,
      status: 503,
      code: "invalid_introspection_contract"
    };
  }

  if (hasNbf && nowSeconds + NBF_LEEWAY_SECONDS < info.nbf) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];
  if (
    info.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isSafeInteger(info.exp) ||
    nowSeconds >= info.exp
  ) {
    return { allowed: false, status: 401, code: "invalid_token" };
  }

  if (typeof info.scope !== "string") {
    return {
      allowed: false,
      status: 503,
      code: "invalid_introspection_contract"
    };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allowed: false, status: 403, code: "insufficient_scope" };
  }

  // Chưa phải quyết định cuối: cần kiểm owner, tenant, ACL.
  return {
    allowed: true,
    principal: info.sub ?? null,
    clientId: info.client_id ?? null
  };
}

const now = Math.floor(Date.now() / 1000);
// const decision = validateOrdersReadToken(introspectionResponse, now);
```

Trong pseudocode, `503 invalid_introspection_contract` chỉ là **lựa chọn của hợp đồng API minh họa** nhằm phân biệt lỗi tích hợp với token đã được xác minh là không hoạt động. Các hệ thống có thể chọn mã lỗi hạ tầng phù hợp khác, nhưng tuyệt đối không biến trường sai kiểu thành “cho phép”.

**Giới hạn cần nhớ:**

- Không thể coi hàm là toàn bộ OAuth middleware: còn xác thực RS đến AS, timeout, bảo vệ token, kiểm loại token, ràng buộc mTLS/DPoP nếu áp dụng và phân quyền nghiệp vụ.
- Nếu ứng dụng **bắt buộc `nbf` phải có**, thêm kiểm tra `hasNbf` và fail closed khi thiếu. Với hợp đồng chỉ dựa vào `active`, việc thiếu `nbf` có thể chấp nhận.
- `active: false` phải dẫn tới từ chối trước mọi leeway. Leeway không được dùng để bỏ qua quyết định inactive của AS.
- `nbf` là số nguyên giây Unix theo RFC 7662; không chấp nhận chuỗi, null, milliseconds hoặc tự dùng `iat` thay thế.
- Code không thực thi tác vụ nghiệp vụ khi chưa hoàn tất các bước authorization.

### Ví dụ test nhỏ cho ranh giới

```javascript
const base = {
  active: true,
  iss: "https://auth.example.com",
  aud: ["https://api.example.com/orders"],
  scope: "orders:read",
  sub: "customer-42",
  nbf: 1893492300,  // 10:05:00
  exp: 1893495600   // 11:00:00
};

console.assert(
  validateOrdersReadToken(base, 1893492299).allowed === false,
  "Trước nbf một giây phải từ chối"
);
console.assert(
  validateOrdersReadToken(base, 1893492300).allowed === true,
  "Đúng tại nbf đạt điều kiện thời gian"
);
console.assert(
  validateOrdersReadToken(base, 1893495600).allowed === false,
  "Đúng tại exp phải từ chối"
);
console.assert(
  validateOrdersReadToken({ ...base, nbf: "1893492300" }, 1893492400)
    .allowed === false,
  "Sai kiểu nbf phải từ chối"
);
```

Những `console.assert` này chỉ kiểm logic thuần của hàm trong ví dụ, **không chạy trong hệ thống hiện tại**. Một kiểm thử tích hợp thật còn cần AS, RS, cache, đồng hồ có thể giả lập và các trường hợp lỗi mạng.

## 12. Kịch bản thực tế: token dùng cho phiên báo cáo bắt đầu lúc 10:05

Giả sử hệ thống có:

```text
AS:                 https://auth.example.com
RS:                 https://api.example.com/reports
Client:             analytics-client
Scope:              reports:read
Token được cấp:     10:00 UTC
Kích hoạt:          10:05 UTC
Hết hạn:            10:30 UTC
Loại:               opaque bearer access token
```

AS có thể trả token tại 10:00 nhưng lưu `not_before = 10:05`. Trong cửa sổ 10:00–10:05, client vẫn có thể gửi request, song RS phải **từ chối**. Khi client thử lại lúc 10:05, AS có thể trả `active: true` và metadata; RS vẫn kiểm đúng audience, scope, expiry và policy báo cáo.

| Thời điểm | Phản hồi introspection theo thiết kế ví dụ | Phản ứng của RS |
| --- | --- | --- |
| 10:04:59 | `{"active": false}` | `401 invalid_token`, không tiết lộ chi tiết `nbf` |
| **10:05:00** | `active: true` và metadata khi điều kiện khác hợp lệ | Tiếp tục kiểm đầy đủ |
| 10:10:00 | `active: true`, còn hạn | Có thể cho phép nếu đúng scope/audience/quyền |
| 10:20:00, token vừa bị thu hồi | `active: false` nếu AS đã nhận trạng thái mới | Từ chối khi RS thấy trạng thái mới |
| **10:30:00** | `active: false` do hết hạn | Từ chối |
| AS không phản hồi lúc 10:15 | Không có kết quả tin cậy | Fail closed hoặc dùng cache còn hiệu lực nếu policy cho phép |

Nếu client tự dùng retry vô hạn từ 10:00, nó tạo tải không cần thiết. Ứng dụng có thể biết lịch quyền được công bố theo một **API quản lý riêng** để lên lịch gọi phù hợp, nhưng không nên dựa vào phản hồi `active: false` rồi yêu cầu AS tiết lộ mốc `nbf` của mọi token bất kỳ.

## 13. Token validation khi hệ thống có nhiều vùng và đồng hồ lệch

Một hệ thống đa vùng có thể có nhiều AS replica, RS replica và gateway. Những tình huống dễ gặp:

| Sự cố | Hệ quả | Biện pháp |
| --- | --- | --- |
| AS replica chạy nhanh hơn thời gian chuẩn | Có thể đánh giá token đã tới `nbf` sớm | Đồng bộ thời gian; kiểm time drift và chính sách leeway |
| RS replica chạy chậm | RS có thể từ chối thêm vài giây dù AS đã active | Đồng bộ đồng hồ; leeway nhỏ nếu rủi ro cho phép |
| Cùng token được introspect bởi hai AS replica với thời gian khác nhau | Response active có thể khác nhau gần `nbf` | Giám sát đồng bộ giờ; áp dụng chính sách nhất quán |
| RS cache inactive quá thời điểm kích hoạt | Token được phép nhưng vẫn bị `401` | TTL negative cache ngắn hoặc không cache inactive |
| RS cache active nhưng token bị revoked ở vùng khác | Vẫn có thể cho phép trong TTL | TTL tối đa, invalidation và đo độ trễ thu hồi |
| Không đọc được token/grant state do phân vùng mạng | AS không đủ dữ kiện xác minh | Không trả `active: true` khi chưa có bằng chứng; lỗi hạ tầng |
| Dùng `Date.now()` cùng dữ liệu `nbf` milliseconds | Kiểm sai ranh giới | Chuẩn hóa schema integer Unix seconds, validate input |

Nếu cần bảo đảm **không bao giờ cho sử dụng trước một mốc toàn cục nghiêm ngặt**, việc chỉ đồng bộ đồng hồ là chưa đủ để tạo một cam kết tuyệt đối không có sai lệch. Phải xác định mô hình tin cậy về thời gian, chính sách chấp nhận skew, và có thể yêu cầu AS kiểm tập trung hoặc một điều kiện kích hoạt có trạng thái riêng được thiết kế chặt chẽ.

Một `nbf` trong JWT tự kiểm cục bộ cũng có rủi ro lệch đồng hồ tương tự. Khác biệt là RS không nhất thiết có thêm quyết định `active` từ AS làm lớp bảo vệ.

## 14. Các lỗi triển khai not-before phổ biến

### Lỗi 1: dùng `iat` thay `nbf`

```javascript
// SAI: token có thể được cấp sớm và chỉ có hiệu lực sau.
const valid = nowSeconds >= info.iat;

// ĐÚNG HƯỚNG: tách riêng mốc phát hành với mốc kích hoạt.
const startReached = info.nbf == null || nowSeconds >= info.nbf;
```

Đây chỉ là minh họa phép so sánh; trong production còn phải kiểm **kiểu của `nbf`**, không coi `null` là thiếu hợp lệ nếu nó đã được trả sai schema và hợp đồng không cho phép.

### Lỗi 2: dùng toán tử sai ở biên

```javascript
// SAI: từ chối tại đúng thời điểm nbf.
const valid = nowSeconds > info.nbf;

// ĐÚNG: tại nbf được phép bắt đầu (nếu điều kiện khác thỏa).
const validStart = nowSeconds >= info.nbf;
```

### Lỗi 3: so mili giây với giây

```javascript
// SAI
const valid = Date.now() >= info.nbf;

// ĐÚNG
const nowSeconds = Math.floor(Date.now() / 1000);
const validStart = nowSeconds >= info.nbf;
```

### Lỗi 4: suy `active: false` nghĩa “chờ nbf”

`active: false` còn có thể do token bị thu hồi, hết hạn, không tồn tại hoặc caller không được phép truy vấn. RS không thể kết luận chắc chắn token sẽ hợp lệ sau một khoảng thời gian. Nếu cần giao diện chờ kích hoạt, phải có **nguồn lịch/chính sách riêng** dành cho client hợp lệ.

### Lỗi 5: trả `active: true` trước khi kiểm `nbf`

Nếu AS đặt `active: true` chỉ vì token có bản ghi trong database và chưa revoked, nó bỏ qua cửa sổ thời gian. Khi đó những RS chỉ dựa vào `active` có thể chấp nhận sớm. AS cần coi thời gian hiệu lực là một phần trong quyết định active.

### Lỗi 6: cache kết quả inactive quá lâu

Token chưa tới `nbf` có thể trở thành active sau vài giây, nhưng RS tiếp tục trả `401` vì cache `active: false` 5 phút. Cần cân nhắc negative caching riêng, không dùng TTL của cache active cho mọi trạng thái.

### Lỗi 7: cho phép leeway lớn mà không ghi nhận trong yêu cầu an ninh

Một hệ thống quảng cáo “quyền bắt đầu lúc 10:05” nhưng cấu hình `nbf` leeway 5 phút có thể cho phép từ 10:00. Nếu yêu cầu không được sử dụng trước giờ, leeway lớn là vi phạm mục tiêu.

### Lỗi 8: coi `nbf` là nguồn quyết định quyền duy nhất

Token có `nbf` đã qua vẫn có thể thiếu scope, sai audience hoặc không có quyền với tài nguyên. Không được thay authorization toàn diện bằng một phép so sánh thời gian.

## 15. Ma trận kiểm thử tối thiểu

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| `now = nbf - 1` | Từ chối nếu leeway nghiêm ngặt bằng 0 |
| **`now = nbf`** | Đạt kiểm not-before; vẫn cần các kiểm khác |
| `now = nbf + 1` | Đạt kiểm not-before |
| `now = exp - 1` | Chưa hết hạn nếu các điều kiện khác hợp lệ |
| **`now = exp`** | Từ chối vì hết hạn |
| `nbf` là chuỗi, `null` hoặc số thực trong response RFC 7662 | Từ chối schema sai nếu trường có mặt |
| `nbf` nằm ở mili giây trong field giây | Không tự sửa; từ chối và cảnh báo contract |
| Thiếu `nbf`, RS không bắt buộc trường này | Có thể tiếp tục theo `active` và các điều kiện khác |
| Thiếu `nbf`, RS bắt buộc trường này | Fail closed và báo lỗi hợp đồng |
| AS trả `active: false` trước mốc kích hoạt | RS trả `401 invalid_token` |
| AS trả `active: true` với `nbf` tương lai | RS từ chối theo chính sách và giám sát lệch thời gian |
| Cache `active: false` trước `nbf`, request lại sau `nbf` | Không bị chặn quá negative-cache TTL được chấp nhận |
| Token bị revoked sau khi đã đạt `nbf` | RS từ chối khi trạng thái mới có hiệu lực |
| AS timeout, cache đã hết hạn | Fail closed, không suy token active |
| RS clock nhanh/chậm 1–3 giây | Kết quả đúng theo leeway được cấu hình và tài liệu hóa |
| Token đúng `nbf` nhưng sai audience | Từ chối |
| Token đúng `nbf` nhưng thiếu scope hoặc sai owner | Từ chối đúng tầng phân quyền |

Các test thời gian nên dùng **đồng hồ giả lập được tiêm vào logic** thay vì bắt kiểm thử ngủ chờ `nbf`. Điều này giúp tái hiện chính xác các điểm `nbf - 1`, `nbf`, `nbf + 1` và ngăn test flaky do đồng hồ hệ điều hành.

## 16. Checklist triển khai

### Authorization Server

- [ ] Định nghĩa rõ khi nào token được sử dụng; nếu dùng mốc chờ kích hoạt, lưu `not_before` nhất quán.
- [ ] `nbf` trả qua RFC 7662 là **số nguyên giây Unix**; không dùng timestamp milliseconds hoặc ISO string trong cùng trường.
- [ ] Tính `active` với cả thời điểm bắt đầu, expiry, thu hồi và các ràng buộc grant/policy.
- [ ] Khi token không active, trả `active: false` mà không tiết lộ metadata nhạy cảm.
- [ ] Kiểm tra `nbf` và `exp` khi cấp token để tránh cửa sổ thời gian mâu thuẫn.
- [ ] Xác thực/phân quyền caller introspection, dùng TLS và bảo vệ log/secret.
- [ ] Đồng bộ đồng hồ giữa các replica, theo dõi drift và sự nhất quán trạng thái.

### Resource Server

- [ ] Phân biệt phản hồi `active: false` với lỗi HTTP/TLS/timeout khi introspect.
- [ ] Nếu `nbf` có mặt, kiểm đúng kiểu **integer** và dùng điều kiện `now >= nbf` theo chính sách.
- [ ] Không dùng `iat` hoặc mốc nhận request thay thế `nbf`.
- [ ] Không mặc nhiên chấp nhận `active: true` nếu `nbf` còn ở tương lai và chính sách không cho phép.
- [ ] Nếu thiếu `nbf`, xử lý theo hợp đồng AS–RS; không tự suy hay tự ép kiểu.
- [ ] Clock-skew leeway được đặt có chủ đích, nhỏ và được đo; không dùng leeway để bỏ qua `active: false`.
- [ ] Tiếp tục kiểm issuer, audience, expiry, scope, binding và quyền tài nguyên.
- [ ] Negative cache TTL ngắn hoặc không cache nếu token có thể sắp được kích hoạt.
- [ ] Cache active không vượt `exp` và thời gian thu hồi tối đa được chấp nhận.
- [ ] Không thực hiện nghiệp vụ khi thiếu bằng chứng xác minh; dùng fail closed khi upstream lỗi.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Token có `nbf = 1893492300`. Tại `now = 1893492299`, RS được chấp nhận token không?

**Trả lời:** Không nếu chính sách leeway bằng 0. Thời gian hiện tại chưa đạt `nbf`.

**Câu 2.** Tại đúng `now = nbf`, phép kiểm not-before có đạt không?

**Trả lời:** Có, vì ranh giới được tính **lớn hơn hoặc bằng**. Token vẫn phải vượt qua các kiểm tra khác.

**Câu 3.** `iat = 10:00`, `nbf = 10:05`, `exp = 11:00`. Client gọi API lúc 10:03, token có hiệu lực chưa?

**Trả lời:** Chưa. `iat` chỉ đánh dấu thời điểm phát hành, không thay `nbf`.

**Câu 4.** RFC 7662 có bắt buộc AS luôn trả `nbf` không?

**Trả lời:** Không, `nbf` là OPTIONAL. Nếu RS cần kiểm cục bộ, nó phải định nghĩa hợp đồng yêu cầu trường này.

**Câu 5.** AS trả `HTTP 200 {"active": false}` trước giờ kích hoạt. RS có thể cho phép vì `nbf` chỉ còn 2 giây không?

**Trả lời:** Không. `active: false` nghĩa AS không xem token đang hoạt động. Độ gần mốc thời gian không cho phép bỏ qua quyết định đó.

**Câu 6.** AS trả `active: true`, `nbf` tương lai và `exp` còn hạn. Nếu chính sách RS nghiêm ngặt, phải làm gì?

**Trả lời:** Từ chối vì chưa tới `nbf`; ghi nhận bất đồng giữa kết quả active và mốc thời gian để điều tra đồng hồ/chính sách AS.

**Câu 7.** Vì sao việc cache `active: false` trong 5 phút có thể không phù hợp?

**Trả lời:** Một token chưa đến `nbf` có thể bắt đầu hợp lệ trong vài giây, nhưng cache inactive kéo dài khiến RS vẫn từ chối sau thời điểm kích hoạt.

**Câu 8.** Dùng `Date.now() >= nbf` trong JavaScript có đúng không khi `nbf` theo RFC 7662?

**Trả lời:** Không. `Date.now()` là mili giây, còn `nbf` là giây. Cần chuyển thời gian hiện tại sang giây trước khi so sánh.

**Câu 9.** Cho leeway `L = 30` giây có tác dụng gì?

**Trả lời:** Điều kiện `now + 30 >= nbf` có thể chấp nhận token sớm 30 giây theo đồng hồ RS. Chỉ dùng khi mức sai lệch này đáp ứng yêu cầu bảo mật.

**Câu 10.** Token qua `nbf` nhưng có scope đúng mà audience sai thì có được dùng không?

**Trả lời:** Không. Đạt `nbf` chỉ là điều kiện thời gian; audience, scope và các bước phân quyền khác vẫn bắt buộc.

## 18. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): `active` bắt buộc, `nbf` tùy chọn dưới dạng integer timestamp giây Unix.
- [RFC 7519 — JSON Web Token, mục 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5): ngữ nghĩa `nbf`, ranh giới `now >= nbf` và dung sai nhỏ cho clock skew.
- [RFC 7519 — JSON Web Token, mục 4.1.4 và 4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html): phân biệt `exp` và `iat` với `nbf`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, access token và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách RS tiếp nhận bearer token và phản hồi `invalid_token`, `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token có thể bị thu hồi trước khi hết hạn, độc lập với mốc `nbf`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): xác định resource/audience mà token được dùng.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): trường hợp access token được biểu diễn bằng JWT và xác minh tại RS.

> **Ghi nhớ:** `nbf` là **mốc bắt đầu chấp nhận token**, không phải mốc cấp token hay hết hạn. Theo RFC 7662, nó là trường tùy chọn kiểu **số nguyên giây Unix**; nếu có mặt, RS phải áp dụng so sánh đúng ranh giới thời gian và chính sách clock skew. Với opaque token, Authorization Server cần phản ánh trạng thái chưa tới giờ qua `active`, còn Resource Server vẫn kiểm `nbf` (khi có), issuer, audience, expiry, scope và quyền nghiệp vụ. Caching, đồng hồ lệch và lỗi introspection đều phải được thiết kế để **không cho phép sử dụng token sớm hoặc không có bằng chứng hợp lệ**.
