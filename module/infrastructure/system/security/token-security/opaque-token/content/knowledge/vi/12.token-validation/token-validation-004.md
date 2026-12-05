# Kiểm tra thời hạn của opaque access token

**Chương:** Token validation  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **access token chỉ được sử dụng trong khoảng thời gian mà Authorization Server (AS) cho phép**. Một opaque access token là chuỗi không tự tiết lộ metadata có thể giải mã như thời điểm phát hành hoặc hết hạn. Vì vậy, **Resource Server (RS)** không được suy luận thời hạn từ hình dạng chuỗi token; thông thường nó hỏi AS qua **token introspection (RFC 7662)** để biết token còn hoạt động hay không và, khi được cung cấp, những mốc thời gian liên quan.

**Kiểm tra thời hạn** là một phần của việc xác minh token, không phải quyết định cấp quyền hoàn chỉnh. Token có thể chưa hết hạn nhưng đã bị thu hồi, sai audience, thiếu scope hoặc không còn phù hợp với quyền trên tài nguyên cụ thể. Ngược lại, một phản hồi introspection có `active: true` nhưng chứa `exp` đã qua phải được RS xử lý thận trọng như một kết quả không nhất quán, **không tự động cấp quyền**.

Bài này tập trung vào `exp`, `nbf`, `iat`, `expires_in`, đồng hồ, tính toán thời hạn cache, thu hồi, khả năng chịu lỗi và các tình huống biên khi triển khai xác minh **opaque access token**.

## 1. Vì sao token phải có thời hạn?

Giả sử ứng dụng `orders-web` nhận một opaque access token và dùng nó để gọi `orders-api`. Nếu access token là **bearer token**, bên nào nắm được token hợp lệ cũng có thể thử sử dụng nó trong phạm vi quyền được cấp. Giới hạn thời hạn làm giảm khoảng thời gian một token bị lộ có thể bị lạm dụng.

Thời hạn hỗ trợ một số mục tiêu:

- **Giới hạn rủi ro khi bị lộ**: token hết hạn không thể được tiếp tục sử dụng chỉ vì kẻ tấn công biết chuỗi.
- **Buộc đánh giá lại điều kiện cấp quyền** ở lần cấp token tiếp theo, tùy grant và chính sách AS.
- **Kiểm soát phiên và chính sách vận hành**: có thể dùng thời hạn ngắn hơn với quyền nhạy cảm hoặc môi trường rủi ro cao.
- **Giới hạn vòng đời cache**: RS không được tiếp tục sử dụng một quyết định introspection vượt thời điểm token hết hạn.

Nhưng thời hạn **không thay thế thu hồi**. Nếu một token bị đánh cắp và còn hạn 10 phút, người nắm token vẫn có thể thử sử dụng nó trong khoảng thời gian đó nếu không có biện pháp khác (ví dụ thu hồi hoặc token ràng buộc người gửi).

### Các thực thể liên quan

| Thành phần | Trách nhiệm về thời hạn |
|---|---|
| **Authorization Server** | Quyết định thời hạn khi cấp token; quản lý thời điểm hết hạn, trạng thái thu hồi và kết quả introspection. |
| **OAuth Client** | Theo dõi `expires_in` từ token response để lên lịch sử dụng/làm mới; không tự gia hạn hiệu lực token. |
| **Resource Server** | Xác minh trạng thái token và các ràng buộc thời gian/ủy quyền khi nhận request; từ chối token không còn hợp lệ. |
| **Kho trạng thái token** | Lưu hoặc tra cứu trạng thái, `expires_at` và metadata khác dưới quyền kiểm soát của AS. |

## 2. Phân biệt `exp`, `nbf`, `iat` và `expires_in`

Bốn tên trường thường xuất hiện cùng chủ đề thời gian nhưng có ngữ nghĩa khác nhau:

| Trường | Thường gặp ở đâu? | Ý nghĩa |
|---|---|---|
| **`exp`** | Introspection response hoặc claims JWT. | **Thời điểm hết hạn tuyệt đối**, biểu diễn bằng số giây Unix epoch theo RFC 7662. |
| **`nbf`** | Introspection response hoặc claims JWT. | **Not before**: token chưa có hiệu lực trước mốc này, nếu AS dùng ràng buộc đó. |
| **`iat`** | Introspection response hoặc claims JWT. | **Issued at**: thời điểm token được phát hành. Không tự thay thế `exp`. |
| **`expires_in`** | Token endpoint response của OAuth 2.0. | **Khoảng thời gian hiệu lực tính bằng giây** trong phản hồi cấp token; giúp Client ước tính khi nào cần làm mới. |

Trong **RFC 7662**, `active` là trường bắt buộc của phản hồi introspection hợp lệ; `exp`, `iat`, `nbf` và những metadata khác là **tùy chọn**. Do đó, RS không thể giả định mọi AS đều trả `exp` chỉ vì token đang hoạt động. RS phải có **hợp đồng bảo mật rõ ràng** về những trường bắt buộc cho từng API.

### Ví dụ: mốc thời gian tuyệt đối và khoảng thời gian

AS cấp access token có TTL minh họa **600 giây**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

`expires_in: 600` nghĩa là **600 giây**, không phải một thời điểm Unix epoch. AS có thể lưu `issued_at` và `expires_at` trong kho trạng thái. Khi RS introspect token, AS có thể trả metadata thời gian dạng epoch:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1893455400,
  "nbf": 1893455400,
  "exp": 1893456000
}
```

Trong ví dụ, `exp - iat = 600` giây. Các giá trị epoch được chọn để **minh họa phép tính**, không mô tả token đang hoạt động tại thời điểm đọc bài. Với hệ thống thật, `expires_in` và các mốc tuyệt đối có thể được làm tròn hoặc chịu độ trễ mạng; Client không nên tự suy ra chắc chắn một bản ghi introspection từ token response.

**Lưu ý:** `iat` mô tả thời điểm tạo token, **không bắt buộc là mốc bắt đầu có hiệu lực** trong mọi hợp đồng. Nếu AS dùng `nbf`, cần kiểm `nbf` theo chính sách. `exp` xác định thời điểm kết thúc hiệu lực, không phải gợi ý để RS kéo dài token thêm.

## 3. AS xác định token còn hạn như thế nào?

Với opaque token, AS thường giữ metadata thời gian riêng với chuỗi token. Một bản ghi khái niệm:

```json
{
  "token_lookup_digest": "HMAC_LOOKUP_DEMO",
  "client_id": "orders-web",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": "2030-01-01T00:10:00Z",
  "not_before": "2030-01-01T00:10:00Z",
  "expires_at": "2030-01-01T00:20:00Z",
  "revoked": false
}
```

Đây là **schema nội bộ minh họa**, không phải định dạng bắt buộc của OAuth 2.0. Một triển khai có thể dùng SQL, kho key-value hoặc một nguồn dữ liệu có thẩm quyền khác. Token nên được tạo bằng CSPRNG đủ entropy; việc lưu dấu tra cứu thay vì token thô có thể giúp giảm nguy cơ lộ bearer token từ kho dữ liệu.

### Phép kiểm tra thời gian ở AS

Với đồng hồ server được quản lý đúng, điều kiện khái niệm là:

```text
now = trusted_AS_clock_utc()

time_valid =
    (not_before is absent or now >= not_before)
    and now < expires_at

active =
    token_exists
    and not_revoked
    and grant_or_account_policy_allows_token
    and time_valid
```

Khi `now == expires_at`, token đã **hết hạn**; không có một khoảng cho phép mặc định sau mốc `exp`. Nếu AS quyết định áp dụng dung sai đồng hồ trong một thiết kế cụ thể, dung sai đó phải có **giới hạn và chính sách minh bạch**, không làm token có hiệu lực vô hạn.

Điều kiện `active` còn phụ thuộc vào cách AS triển khai. Có hệ thống thu hồi token khi tài khoản bị khóa; có hệ thống chỉ áp dụng thay đổi chính sách khi phát hành token mới. Không mặc định rằng mọi sự kiện đăng xuất hoặc thay đổi vai trò sẽ tự động biến mọi token thành `active: false`.

## 4. Luồng Resource Server kiểm tra thời hạn qua introspection

RS không đọc được `exp` trực tiếp từ opaque token. Nó nhận bearer token, gọi AS và quyết định dựa trên **phản hồi đáng tin cậy** cùng chính sách API.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server (orders-api)
    participant AS as Authorization Server
    participant S as Token Store
    C->>RS: GET /orders với Bearer opaque token
    RS->>RS: Tìm cache introspection còn hợp lệ nếu được phép
    alt Không có kết quả cache hợp lệ
        RS->>AS: POST /introspect qua HTTPS, xác thực RS
        AS->>S: Tra token, thời hạn và trạng thái thu hồi
        S-->>AS: Metadata token
        AS-->>RS: active, exp, nbf, scope, aud...
    end
    RS->>RS: Kiểm active, thời gian và dữ liệu bắt buộc
    alt Token còn hiệu lực, audience/scope/quyền phù hợp
        RS-->>C: 200 OK
    else Token inactive, hết hạn hoặc không đủ quyền
        RS-->>C: 401 hoặc 403 theo nguyên nhân
    else AS lỗi, kết quả không đáng tin
        RS-->>C: Không cấp quyền, có thể 503
    end
```

Yêu cầu RS gửi đến introspection endpoint đã được AS cấu hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_TOKEN&token_type_hint=access_token
```

Yêu cầu sử dụng `application/x-www-form-urlencoded` với tham số bắt buộc `token`; `token_type_hint` là gợi ý không bắt buộc. RS phải được AS xác thực/phân quyền cho phép introspect. Các chuỗi credential trong ví dụ chỉ là placeholder. Không lấy địa chỉ introspection từ input Client vì có thể gây nhầm issuer hoặc tạo đường SSRF.

### Trường hợp A: Token còn hạn

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "nbf": 1893455400,
  "exp": 1893456000
}
```

Nếu thời điểm RS kiểm tra còn **trước** `exp` và **không trước** `nbf`, token vượt qua phần kiểm tra thời hạn cục bộ. RS vẫn kiểm đúng audience, scope, loại token nếu cần, ràng buộc người gửi và quyền trên từng đơn hàng. **`active: true` không đồng nghĩa cho phép mọi endpoint**.

### Trường hợp B: Token hết hạn hoặc bị thu hồi

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

HTTP 200 chỉ xác nhận AS đã xử lý truy vấn introspection. **`active: false` có nghĩa token không được chấp nhận**; RS thường từ chối Bearer token với HTTP 401. AS không cần công bố token hết hạn hay thu hồi vì lý do gì, tránh làm lộ thông tin nhạy cảm.

### Trường hợp C: `active: true` nhưng `exp` đã qua

Một phản hồi có `active: true` mà `exp` nhỏ hơn hoặc bằng thời điểm kiểm tra (theo đồng hồ/giới hạn chính sách) là **mâu thuẫn giữa trạng thái và metadata thời hạn**.

RS **không nên cho phép truy cập** rồi phớt lờ `exp`. Đây có thể là lỗi đồng hồ, cache, dữ liệu AS hoặc hợp đồng tích hợp; phải được giám sát và điều tra. Nếu chính sách yêu cầu `exp`, việc trường này sai kiểu hoặc vắng mặt cũng phải khiến RS không cấp quyền dựa trên phỏng đoán.

### Trường hợp D: `active: true` nhưng không có `exp`

Vì `exp` là **tùy chọn theo RFC 7662**, đây không tự động là phản hồi sai chuẩn. Có hai cách thiết kế rõ ràng:

- **RS/AS có hợp đồng bắt buộc `exp`:** coi việc thiếu là lỗi hợp đồng; không cấp quyền và cảnh báo cấu hình.
- **RS tin trạng thái active do AS đánh giá và hợp đồng không yêu cầu `exp`:** có thể sử dụng kết quả online cho request hiện tại nếu các ràng buộc khác thỏa; **không tự suy ra TTL cache vô hạn** khi không có mốc hết hạn.

Không được tự coi thiếu `exp` đồng nghĩa token không bao giờ hết hạn.

## 5. Thuật toán kiểm thời hạn ở Resource Server

RS cần phân biệt **hai lớp thời gian**:

1. **Thời gian có hiệu lực của token** theo AS (ví dụ `active`, `exp`, `nbf`).
2. **Thời gian còn được dùng một kết quả introspection đã lưu cache** theo chính sách AS/RS.

Kiểm tra thời hạn có thể thực hiện theo thứ tự:

1. Nhận một bearer token hợp lệ về dạng từ header `Authorization`; không lấy token từ nguồn mơ hồ.
2. Gọi introspection hoặc lấy **kết quả cache còn trong TTL và được phép cache**.
3. Chỉ chấp nhận response có `active` đúng kiểu Boolean `true` từ AS đáng tin cậy.
4. Nếu `exp` có mặt, kiểm **kiểu số hữu hạn đúng định dạng và giới hạn**; từ chối khi token đã đến hoặc vượt mốc hết hạn theo chính sách.
5. Nếu `nbf` có mặt, không cho phép dùng token trước thời điểm được phép.
6. Nếu `exp` bắt buộc theo hợp đồng mà bị thiếu, sai kiểu hoặc không đáng tin, không cấp quyền.
7. Kiểm độc lập audience, scope và quyền trên tài nguyên; sau đó mới xử lý request.

### TypeScript minh họa phép kiểm thời hạn

```typescript
type TimeClaims = {
  active?: unknown;
  exp?: unknown;
  nbf?: unknown;
  iat?: unknown;
};

type TimeDecision =
  | { ok: true; expiresAt?: number }
  | { ok: false; reason: string };

function isEpochSeconds(value: unknown): value is number {
  return typeof value === "number"
    && Number.isSafeInteger(value)
    && value >= 0;
}

function checkTimeClaims(
  claims: TimeClaims,
  nowSeconds: number,
  requireExp: boolean
): TimeDecision {
  if (claims.active !== true) {
    return { ok: false, reason: "inactive" };
  }

  if (claims.exp !== undefined) {
    if (!isEpochSeconds(claims.exp)) {
      return { ok: false, reason: "invalid_exp" };
    }
    if (nowSeconds >= claims.exp) {
      return { ok: false, reason: "expired" };
    }
  } else if (requireExp) {
    return { ok: false, reason: "missing_exp" };
  }

  if (claims.nbf !== undefined) {
    if (!isEpochSeconds(claims.nbf)) {
      return { ok: false, reason: "invalid_nbf" };
    }
    if (nowSeconds < claims.nbf) {
      return { ok: false, reason: "not_yet_valid" };
    }
  }

  if (claims.iat !== undefined &&
      !isEpochSeconds(claims.iat)) {
    return { ok: false, reason: "invalid_iat" };
  }

  return {
    ok: true,
    ...(claims.exp !== undefined ? { expiresAt: claims.exp as number } : {})
  };
}

// Dùng đồng hồ UTC ở server, epoch giây.
const nowSeconds = Math.floor(Date.now() / 1000);
const decision = checkTimeClaims(
  { active: true, nbf: 1893455400, exp: 1893456000 },
  nowSeconds,
  true
);
```

**Giới hạn ví dụ:** hàm chỉ kiểm thời hạn của **phản hồi introspection đã xác thực**, không tự gọi AS, không parse toàn bộ JSON/HTTP, không kiểm audience/scope/issuer và không xác minh sender-constraining. Giá trị epoch trong ví dụ có thể đã qua hoặc chưa tới tùy thời điểm chạy; không dùng nó làm dữ liệu kiểm thử “phải thành công” bất biến.

Các quyết định `inactive`, `expired` hoặc `not_yet_valid` đều dẫn tới **không cấp quyền**, nhưng thông báo cho Client nên tránh rò rỉ metadata token. Trong production, kiểu thời gian có thể cần chính sách bổ sung cho giới hạn xa bất thường và chống sai lệch đồng hồ.

## 6. Đồng hồ, đơn vị thời gian và clock skew

Lỗi kiểm thời hạn thường phát sinh từ **đồng hồ không đồng bộ hoặc nhầm đơn vị**.

### Unix epoch giây khác milliseconds

Trong introspection, `exp` và `nbf` được biểu diễn theo thời gian Unix epoch **tính bằng giây**. Nhiều ngôn ngữ lại cung cấp đồng hồ hệ thống **tính bằng milliseconds**.

```typescript
// JavaScript Date.now() trả về milliseconds.
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

// ĐÚNG: so sánh hai giá trị cùng đơn vị.
const expired = nowSeconds >= introspection.exp;

// SAI: so milliseconds với exp tính bằng giây.
// const expired = Date.now() >= introspection.exp;
```

Đừng diễn giải `exp: 600` là “600 giây từ bây giờ”: đó là kiểu giá trị mà `expires_in` thường biểu diễn, còn `exp` là **mốc thời gian tuyệt đối**.

### Đồng hồ của AS và RS có thể lệch nhau

AS có thể phát hành và introspect theo đồng hồ của nó, trong khi RS dùng đồng hồ máy của mình để kiểm thêm `exp`. Nếu RS chạy nhanh vài giây, nó có thể từ chối token sớm; nếu chạy chậm, nó có thể chấp nhận một token đã hết hạn theo AS nếu không kiểm tra thời gian đúng.

Thiết kế phù hợp:

- **Đồng bộ đồng hồ của các nút** bằng hạ tầng thời gian được quản lý và theo dõi độ lệch.
- **Chọn chính sách dung sai có giới hạn** nếu cần, tài liệu hóa tác động lên cửa sổ hiệu lực. Không dùng clock skew như cách kéo dài token vô hạn.
- **Bảo thủ ở ranh giới hết hạn** khi rủi ro cao; có thể từ chối sớm vài giây để tránh cho phép quá hạn, chấp nhận đánh đổi về trải nghiệm.
- **Giám sát mâu thuẫn** như AS báo `active: true` trong khi `exp` đã qua theo đồng hồ RS; cần phân biệt lỗi đồng hồ, dữ liệu và cache.

Trong phạm vi cơ chế kiểm tra ở bài này, lựa chọn bảo thủ là **`now >= exp` → không chấp nhận**. Nếu triển khai dung sai, phải đánh giá rủi ro và thống nhất hành vi giữa AS/RS; không tự thêm dung sai lớn vào middleware chỉ để giảm lỗi.

### Thời gian thực và đồng hồ đơn điệu

Để so sánh với Unix timestamp tuyệt đối, RS cần **đồng hồ thời gian thực UTC đáng tin**. Để đo **khoảng thời gian đã trôi qua** cho TTL cache/timeout, đồng hồ **monotonic** giúp tránh ảnh hưởng khi đồng hồ hệ thống bị điều chỉnh. Không thay `Date.now()` bằng đồng hồ monotonic rồi trực tiếp so với Unix epoch; chúng có **gốc thời gian khác nhau**.

## 7. Cache introspection không được sống lâu hơn token

RS có thể cache phản hồi introspection để giảm độ trễ và tải lên AS. Nhưng nếu một token hết hạn trong 15 giây mà RS cache `active: true` trong 60 giây, RS có nguy cơ sử dụng kết quả cũ sau hạn token.

Đây là quy tắc quan trọng:

> **TTL của cache dương không được vượt quá thời gian hiệu lực còn lại của token, và phải tôn trọng chỉ thị cache của AS.**

Với `exp` hợp lệ và AS cho phép cache:

```text
remaining = max(0, exp - now)
effective_cache_ttl = min(
    local_cache_policy_ttl,
    AS_permitted_cache_ttl,
    remaining
)

if response_has_cache_control_no_store:
    do_not_cache()
```

Trong đó `AS_permitted_cache_ttl` là giới hạn thực tế nếu AS cung cấp/chính sách cho phép; **không phải trường bắt buộc trong RFC 7662**. Nếu AS không trả `exp`, RS cần một TTL hữu hạn và hợp đồng có thẩm quyền hoặc truy vấn trực tiếp; tuyệt đối không mặc định cache vô thời hạn.

### Ví dụ tính TTL tại một thời điểm

Giả sử RS introspect lúc `now = 1893455940`, nhận:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Token còn `1893456000 - 1893455940 = 60` giây. Nếu chính sách cache tối đa 30 giây và AS cho phép, **TTL hiệu dụng tối đa là 30 giây**. Nếu chính sách cache là 90 giây thì TTL hiệu dụng tối đa **chỉ là 60 giây**, chưa tính biên an toàn cho độ trễ và sai lệch đồng hồ.

Ở gần thời điểm `exp`, RS có thể chọn một biên an toàn:

```text
effective_cache_ttl = max(
    0,
    min(local_policy_ttl, AS_permitted_ttl, exp - now)
    - safety_margin_seconds
)
```

Biên an toàn **làm giảm** thời gian cache chứ không kéo dài thời gian được AS cấp. Nếu kết quả `active: true` đã quá hạn cache, RS cần introspect lại hoặc từ chối khi không thể xác minh.

### Thu hồi xảy ra trước `exp`

Một token có thể bị thu hồi ngay sau khi RS cache `active: true`. Nếu RS cache trong 20 giây, thông tin thu hồi có thể không được áp dụng ngay cho mọi request trong khoảng này trừ khi có invalidation đáng tin cậy.

Do đó, **TTL cache introspection không chỉ bị giới hạn bởi `exp` mà còn bởi mục tiêu độ trễ thu hồi**. Các API nhạy cảm có thể cần cache cực ngắn, introspect mỗi request hoặc dùng sự kiện vô hiệu hóa cache. Mỗi lựa chọn đều ảnh hưởng độ trễ, lưu lượng AS và khả năng chịu lỗi.

### Kiểm lại thời hạn dù có cache hit

Ngay cả khi cache entry chưa bị xóa vì lỗi TTL, middleware nên **kiểm điều kiện thời gian mỗi lần sử dụng kết quả**. Đây là lớp bảo vệ bổ sung, không thay thế quản lý TTL.

Cache key không nên chứa token thô trong log/metrics; có thể dùng HMAC/digest với ngữ cảnh issuer, tenant và RS theo thiết kế. Kết quả introspection cũng chỉ được tiết lộ cho RS có quyền, tránh dùng chung metadata vượt ranh giới tin cậy.

## 8. Khi kết quả introspection hoặc đồng hồ không đáng tin

Một số lỗi có thể dẫn đến nhầm lẫn giữa “token đã hết hạn” và “chưa xác minh được token”:

| Tình huống | Bằng chứng hiện có | Hành vi RS phù hợp |
|---|---|---|
| AS trả HTTP 200 + `active: false`. | AS kết luận token không hoạt động. | Từ chối token, thường 401. |
| AS trả `active: true`, `exp` đã qua. | Metadata thời hạn mâu thuẫn hoặc token đã hết hạn theo RS. | Không cấp quyền; theo dõi lỗi dữ liệu/clock. |
| AS trả `active: true`, `exp` còn tương lai và các ràng buộc đúng. | Có bằng chứng token còn hoạt động tại thời điểm xác minh. | Tiếp tục kiểm audience/scope/quyền nghiệp vụ. |
| `exp` là chuỗi như `"1893456000"`, nhưng hợp đồng đòi số. | Sai kiểu dữ liệu. | Không ép kiểu âm thầm để cấp quyền. |
| Thiếu `exp`, nhưng API yêu cầu trường này. | Thiếu metadata bắt buộc theo hợp đồng. | Không cấp quyền; báo lỗi tích hợp. |
| AS trả HTTP 401/403 tại endpoint introspection. | RS có thể xác thực hoặc phân quyền truy vấn sai. | Không cấp quyền; sửa cấu hình RS–AS. |
| AS trả 5xx, timeout hoặc JSON không hợp lệ. | Không có bằng chứng trạng thái mới đáng tin. | Fail closed; có thể trả lỗi phụ thuộc 503. |
| Có cache hợp lệ trong TTL và chưa quá `exp`. | Bằng chứng đã được xác minh trước, trong cửa sổ được phép. | Chỉ sử dụng theo chính sách AS/RS; vẫn kiểm các quyền khác. |
| Cache đã hết TTL hoặc `exp` đã qua. | Không còn bằng chứng đủ mới. | Không kéo dài cache vô hạn để duy trì hoạt động. |

**Fail closed** nghĩa là không cấp quyền khi thiếu bằng chứng hợp lệ; không đồng nghĩa mọi lỗi đều phải trả 401. Khi không thể liên lạc với AS, **503 Service Unavailable** có thể phù hợp hơn vì chưa biết Client có token sai hay không.

Biện pháp vận hành nên bao gồm timeout, retry có giới hạn và backoff cho lỗi tạm thời, giới hạn concurrency, circuit breaker, đo độ lệch đồng hồ và giám sát tỷ lệ `active: false`/lỗi introspection. Đừng dùng cơ chế “fail open” cho phép request khi AS gặp sự cố.

## 9. Thời hạn token khác thời hạn phiên đăng nhập và refresh token

Một lỗi thiết kế là coi access token, refresh token và phiên đăng nhập ở AS là cùng một đối tượng thời gian.

| Đối tượng | Mục đích | Hết hạn ảnh hưởng thế nào? |
|---|---|---|
| **Opaque access token** | Client dùng để gọi RS trong phạm vi được cấp. | RS từ chối khi token không còn hoạt động/hết hạn. |
| **Refresh token** | Client gửi đến AS để xin access token mới nếu được cấp và cho phép. | Client có thể phải thực hiện một grant/xác thực mới; không gửi refresh token tới RS. |
| **Authorization code** | Bằng chứng ngắn hạn và dùng một lần để đổi token. | Hết hạn hoặc đã dùng khiến token endpoint từ chối, thường `invalid_grant`. |
| **Phiên SSO tại AS** | Lưu trạng thái đăng nhập người dùng để hỗ trợ xác thực/ủy quyền tiếp theo. | Có thể cần đăng nhập lại; access token đã cấp không tự động bị thu hồi nếu AS chưa liên kết trạng thái đó. |
| **Phiên của Client** | Giữ đăng nhập tại ứng dụng, có thể bằng session cookie. | Client có thể mất phiên dù access token từng cấp chưa hết hạn. |

AS có thể cấp opaque access token sống 10 phút nhưng refresh token sống lâu hơn theo chính sách. **Điều đó không có nghĩa RS được nhận refresh token hoặc kéo dài TTL access token**. Sau khi access token hết hạn, Client có thể xin token mới nếu grant và trạng thái phiên cho phép.

Đăng xuất hoặc khóa tài khoản cần được thiết kế rõ có **thu hồi token đang hoạt động** hay không, và RS sẽ biết trạng thái mới sau bao lâu qua introspection/cache.

## 10. Các lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Đọc opaque token rồi cố giải mã `exp` như JWT. | Không tìm được metadata hoặc tin dữ liệu không có thẩm quyền. | Dùng introspection/nguồn trạng thái đáng tin của AS. |
| So sánh Unix giây với `Date.now()` tính bằng milliseconds. | Token bị coi hết hạn từ rất sớm. | Quy đổi cùng đơn vị trước khi so sánh. |
| Coi `expires_in` là Unix timestamp. | Tính hạn hoàn toàn sai. | `expires_in` là số giây; `exp` là thời điểm tuyệt đối. |
| Kiểm `iat` thay `exp` để xác định hết hạn. | Token có thể tồn tại quá hạn mà không bị chặn. | Dùng `active` và `exp`/`nbf` theo hợp đồng. |
| Tin `active: true` ngay cả khi `exp` đã qua. | Chấp nhận token ngoài cửa sổ hợp lệ. | Kiểm ràng buộc thời gian nếu được cung cấp và phân tích mâu thuẫn. |
| Coi thiếu `exp` là token không bao giờ hết hạn. | Cấp quyền/cache vô hạn. | Định nghĩa hợp đồng AS–RS và TTL cache hữu hạn. |
| Cache `active: true` quá `exp` hoặc bỏ qua `no-store`. | Tiếp tục dùng token hết hạn hoặc vi phạm cache policy. | Giới hạn TTL và tôn trọng chỉ thị AS. |
| Đồng hồ server sai lệch nghiêm trọng. | Chấp nhận quá hạn hoặc từ chối sớm. | Đồng bộ, giám sát drift và chính sách clock skew có giới hạn. |
| Khi AS timeout, coi token chưa hết hạn là hợp lệ vì Client nói vậy. | Bỏ qua kiểm trạng thái/thu hồi. | Fail closed hoặc cache còn hạn được phép, không dùng dữ liệu Client tự khai. |
| Coi phiên SSO hết hạn là tất cả access token đã bị thu hồi. | Bỏ sót token vẫn active theo AS. | Thiết kế rõ việc thu hồi token theo phiên/grant và độ trễ cache. |

## 11. Kiểm thử và bài tập tình huống

Khi triển khai `orders-api` dùng introspection, có thể kiểm thử:

| Tình huống kiểm thử | Kỳ vọng |
|---|---|
| `active: true`, `exp > now`, `nbf <= now`, audience/scope và quyền nghiệp vụ đúng. | Cho phép theo policy API. |
| `active: true`, `exp == now`. | Từ chối vì đã đến thời điểm hết hạn. |
| `active: true`, `exp < now`. | Từ chối, ghi nhận mâu thuẫn dữ liệu/clock khi cần. |
| `active: true`, `nbf > now`. | Từ chối vì chưa tới thời điểm được dùng. |
| `active: false`, dù `exp` còn trong tương lai. | Từ chối vì token không hoạt động. |
| `active: true` nhưng `exp` sai kiểu hoặc thiếu khi hợp đồng bắt buộc. | Không cấp quyền; phát cảnh báo tích hợp. |
| Token còn 5 giây, cache policy tối đa 60 giây. | Cache dương không sống quá 5 giây, có thể trừ biên an toàn. |
| AS thu hồi token sau khi RS cache `active: true`. | Quan sát độ trễ thu hồi theo TTL/invalidation cam kết. |
| AS timeout, RS chỉ có cache quá TTL. | Không cấp quyền, trả lỗi phụ thuộc thích hợp. |
| RS có đồng hồ lệch +30 giây so với AS. | Test cho thấy tác động tới ranh giới thời hạn; hệ thống phát hiện drift. |
| Client gửi token dành cho `payments-api` tới `orders-api`. | Từ chối do sai audience dù token chưa hết hạn. |

### Câu hỏi tự kiểm tra

**1. Introspection trả `active: true`, `exp = 1893456000`, RS đang ở `now = 1893456000`. Có được cấp quyền không?**  
Không. Ngay tại mốc hết hạn, điều kiện `now < exp` không còn đúng.

**2. Một token còn 20 giây, chính sách cache tối đa 120 giây. Có thể cache `active: true` trong 120 giây không?**  
Không. TTL phải không vượt quá 20 giây, và còn phải tôn trọng chỉ thị từ AS cùng biên an toàn đã đặt.

**3. AS trả `active: true` nhưng không có `exp`. RFC 7662 có bị vi phạm không?**  
Không tự động. `exp` là metadata tùy chọn. Tuy nhiên RS phải tuân thủ hợp đồng: nếu API bắt buộc có `exp`, không được cho phép khi thiếu.

**4. Vì sao `expires_in` trong token response không đủ để RS cho phép token?**  
Vì đó là thông tin gửi cho Client khi cấp token, không chứng minh token **hiện** vẫn active, chưa bị thu hồi hoặc đúng audience/scope tại RS.

**5. AS tạm lỗi, Client nói “token này còn 5 phút”. RS có nên cho qua không?**  
Không. RS chỉ sử dụng bằng chứng có thẩm quyền từ AS hoặc cache còn hạn được phép; nếu không có thì fail closed.

## 12. Ghi nhớ

- **Thời hạn của opaque access token do AS quyết định**; RS không thể đọc `exp` từ chuỗi opaque và thường xác minh qua introspection.
- **`active` là Boolean bắt buộc** trong phản hồi introspection hợp lệ; `exp`, `nbf`, `iat` là metadata **tùy chọn**, cần hợp đồng RS–AS rõ ràng nếu API yêu cầu.
- **`exp` là Unix timestamp tính bằng giây; `expires_in` là số giây** kể từ phản hồi phát hành. Không nhầm đơn vị hoặc ý nghĩa.
- Với mốc hết hạn đã xác minh, **`now >= exp` → từ chối**; với `nbf`, **`now < nbf` → chưa có hiệu lực** theo chính sách.
- **`active: true` chưa đủ để cấp quyền**: vẫn phải kiểm audience, scope, loại token/ràng buộc người gửi và quyền nghiệp vụ.
- **Cache introspection phải có TTL hữu hạn, không vượt hạn token**, tuân thủ chỉ thị AS và giới hạn độ trễ thu hồi.
- **Không biến lỗi AS, đồng hồ lệch hoặc metadata thiếu thành quyết định cho phép**. Fail closed và giám sát thời gian là phần cốt lõi của hệ thống xác minh token an toàn.

### Tài liệu tiêu chuẩn

- [RFC 7662 — OAuth 2.0 Token Introspection (mục 2.2)](https://www.rfc-editor.org/rfc/rfc7662#section-2.2)
- [RFC 6749 — OAuth 2.0 Authorization Framework (mục 5.1)](https://www.rfc-editor.org/rfc/rfc6749#section-5.1)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
