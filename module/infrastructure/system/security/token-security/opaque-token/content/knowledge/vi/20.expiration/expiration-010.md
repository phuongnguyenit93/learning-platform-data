# Kiểm thử thời hạn của opaque access token

**Chương:** Expiration  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **thời hạn access token là một ranh giới bảo mật**: token có thể được sử dụng trước thời điểm hết hạn nếu các điều kiện khác đúng, nhưng phải bị từ chối khi hết hiệu lực. Với **opaque access token**, Client và Resource Server (RS) không thể tự đọc thời hạn từ chuỗi token. **Authorization Server (AS)** giữ trạng thái có thẩm quyền; RS thường xác minh token qua **introspection (RFC 7662)**, đồng thời có thể dùng cache trong giới hạn chính sách.

Một hệ thống trông như hoạt động đúng ở “giữa vòng đời” vẫn có thể sai ngay tại ranh giới `exp`, lúc đồng hồ AS–RS lệch nhau, lúc cache chưa hết TTL hoặc khi token vừa bị thu hồi. Vì vậy, **kiểm thử thời hạn** không chỉ là chạy một request sau khi ngủ vài phút rồi mong HTTP 401; cần **đặt đồng hồ, trạng thái token, cache và lỗi hạ tầng trong các điều kiện có thể tái lập**.

Trong bài này, chúng ta xây dựng chiến lược test từ đơn vị đến tích hợp và end-to-end: kiểm `exp`, `nbf`, `expires_in`, response `active`, ranh giới đồng hồ, TTL cache, refresh/revocation, các tình huống đồng thời và mất kết nối. Mục tiêu cuối cùng là chứng minh hệ thống **không cấp quyền khi thiếu bằng chứng token đang hợp lệ**, nhưng cũng không nhầm lỗi AS với một token của Client đã hết hạn.

## 1. Xác định những bất biến cần chứng minh

Trước khi viết test case, tách các bất biến của hệ thống:

1. **AS không công nhận token đã hết hạn:** nếu metadata quy định `expires_at`, thời điểm kiểm tra `now >= expires_at` phải khiến token không còn hoạt động, bất kể bản ghi còn tồn tại trong database.
2. **RS không chấp nhận token quá hạn:** nếu introspection chứa `exp` đáng tin và token đã hết hạn theo chính sách, RS không cấp quyền dù một giá trị `active` hoặc cache bị lỗi.
3. **`active: false` luôn bị từ chối:** expired, revoked, chưa có hiệu lực hoặc không được AS công nhận đều không vượt kiểm tra chỉ nhờ scope/audience.
4. **Không đánh đồng timeout với expired:** lỗi kết nối/AS/DB không có nghĩa AS xác nhận token inactive; RS phải **fail closed**, với mã lỗi dịch vụ phù hợp.
5. **Cache dương không vượt `exp`:** khi dùng kết quả `active: true`, TTL cache bị giới hạn bởi hạn token, chính sách AS và mục tiêu độ trễ thu hồi.
6. **Client không thể gia hạn token cũ:** refresh hay xin token mới tạo credential/hiệu lực mới theo quyết định AS; chuỗi access token đã expired không tự “sống lại”.
7. **Thời hạn không thay thế phân quyền:** một token chưa hết hạn nhưng sai audience, thiếu scope hoặc thiếu quyền trên tài nguyên vẫn bị từ chối.

Các kiểm tra này thuộc **nhiều thành phần**. Unit test của hàm so sánh thời gian không đủ chứng minh kho token, introspection, API Gateway và Client đã xử lý cùng một quy tắc.

### Chọn đúng lớp kiểm thử

| Lớp | Thành phần được kiểm tra | Sai sót cần bắt |
|---|---|---|
| **Unit** | Hàm đánh giá `expires_at`, `nbf`, `active`, tính TTL và parse thời gian. | So sánh sai ranh giới, nhầm giây/millisecond, sai kiểu dữ liệu. |
| **Component** | Token Store + logic AS; middleware RS + introspection stub. | Còn bản ghi thì cho phép, sai xử lý cache, thiếu `active` vẫn cấp quyền. |
| **Integration** | AS thực với kho trạng thái, RS gọi introspection thật trong môi trường test. | Không đồng bộ issuance/readback, URL/certificate/credential sai, phản hồi không đúng schema. |
| **End-to-end** | Client → Gateway/RS → AS → API, có refresh nếu áp dụng. | Token expired vẫn qua route, retry 401 vô hạn, cache giữ quyền cũ. |
| **Chaos/resilience** | AS timeout/5xx, DB unavailable, replica lag, clock drift. | Fail open, trả sai loại lỗi, chấp nhận kết quả đã quá TTL. |

**Thước đo quan trọng:** test phải khẳng định **API không trả dữ liệu** khi token đã hết hạn, không chỉ khẳng định một hàm trả Boolean `false`.

## 2. Các mốc thời gian phải hiểu trước khi test

**RFC 7662** định nghĩa `active` kiểu Boolean là trường bắt buộc trong phản hồi introspection hợp lệ. Các trường như `exp`, `nbf` và `iat` là metadata **tùy chọn**, nhưng hợp đồng AS–RS có thể yêu cầu chúng cho một API cụ thể.

| Trường/khái niệm | Ý nghĩa | Cần kiểm trong test |
|---|---|---|
| **`exp`** | Thời điểm hết hiệu lực tuyệt đối, Unix epoch **giây**. | `now < exp` còn vượt kiểm thời hạn; **`now >= exp` là hết hạn**. |
| **`nbf`** | Not before; thời điểm token bắt đầu được chấp nhận nếu dùng. | `now < nbf` chưa hợp lệ; `now == nbf` có thể hợp lệ về thời gian. |
| **`iat`** | Issued at; thời điểm phát hành. | Không tự dùng `iat` như hạn; kiểm tính nhất quán theo hợp đồng. |
| **`expires_in`** | Thời lượng hiệu lực **tính bằng giây** trong token response. | Client ước tính mốc làm mới; không phải Unix timestamp và không tự chứng minh token vẫn active. |
| **`expires_at`** | Trường nội bộ thường dùng trong Token Store. | AS đánh giá dựa trên đồng hồ và trạng thái có thẩm quyền; không lệ thuộc job cleanup. |
| **TTL cache** | Thời gian được phép dùng kết quả introspection đã xác minh. | Không vượt giới hạn AS/RS, không sống sau `exp` hoặc ngoài chính sách thu hồi. |

`expires_in` trong token response **không bắt buộc xuất hiện trong mọi trường hợp theo RFC 6749** (trường được khuyến nghị); nếu AS không trả, Client cần tài liệu/hợp đồng để biết cách ứng xử. Ngược lại, nếu một RS bắt buộc `exp` trong introspection nhưng AS không cung cấp, thiếu trường phải trở thành **lỗi hợp đồng hoặc lý do không cấp quyền**, không được tự hiểu là token vô hạn.

### Ví dụ cố định để mọi bài test tái lập được

Ta dùng một tập mốc Unix epoch **minh họa**, không gắn với thời gian hiện tại:

```text
T0  = 2_000_000_000            # token được phát hành
NBF = 2_000_000_000            # bắt đầu hiệu lực
EXP = 2_000_000_060            # hết hạn sau 60 giây

T0 - 1      -> chưa đến NBF
T0          -> có thể hợp lệ nếu chưa revoked và đủ quyền
EXP - 1     -> còn 1 giây
EXP         -> expired
EXP + 1     -> expired
```

Giá trị `2_000_000_000` là số Unix epoch giây cố định. Khi viết test, phải tạo **token/bản ghi trong môi trường kiểm thử bằng đồng hồ điều khiển được**, thay vì sử dụng token thật rồi chờ tới thời điểm hết hạn.

## 3. Dùng fake clock thay vì `sleep`

Kiểm thử thời hạn bằng `sleep(60)` có ba vấn đề: chạy chậm, không kiểm đúng ranh giới, và dễ flaky vì scheduler/CI/load mạng. Cách tiếp cận tốt hơn là **tiêm phụ thuộc đồng hồ (*clock injection*)** vào logic đánh giá thời gian.

### Thiết kế clock có thể thay thế

```typescript
interface Clock {
  nowSeconds(): number;
}

class SystemClock implements Clock {
  nowSeconds(): number {
    return Math.floor(Date.now() / 1000);
  }
}

class FakeClock implements Clock {
  constructor(private currentSeconds: number) {}

  nowSeconds(): number {
    return this.currentSeconds;
  }

  set(seconds: number): void {
    this.currentSeconds = seconds;
  }

  advance(seconds: number): void {
    this.currentSeconds += seconds;
  }
}
```

Logic production dùng `SystemClock`; unit test dùng `FakeClock`. Test có thể đặt đồng hồ **đúng giây token hết hạn** mà không phải chờ thực.

### Đồng hồ của AS và RS có thể khác nhau

Đừng chỉ mock `Date.now()` tại RS nếu AS vẫn chạy theo thời gian thật. Một integration test cần kiểm soát hoặc **ghi rõ thời gian của cả AS và RS**:

```text
AS clock = T0 + 59
RS clock = T0 + 59       -> trạng thái nhất quán

AS clock = T0 + 61
RS clock = T0 + 59       -> AS đã coi token expired

AS clock = T0 + 59
RS clock = T0 + 61       -> RS có thể thấy exp đã qua
```

Mục tiêu là xác định **chính sách clock skew** đã được chọn, không mặc định hai server có cùng thời gian. Khi không có dung sai, lựa chọn bảo thủ là `now >= exp` thì RS không cấp quyền. Nếu hệ thống có leeway, phải kiểm riêng ranh giới leeway và tác động đến thời gian hiệu lực; không ngầm cộng phút vào `exp`.

**Phân biệt đồng hồ thực và monotonic:** so sánh với Unix `exp` cần đồng hồ thời gian thực UTC; đo **thời gian cache/timeout đã trôi** nên dùng monotonic clock để tránh lỗi khi đồng hồ hệ điều hành được điều chỉnh. Trong test harness, có thể cung cấp **hai nguồn thời gian độc lập**.

## 4. Unit test trạng thái token ở Authorization Server

Với opaque token, AS thường có bản ghi metadata thay vì JWT claims. Hàm thuần dưới đây thể hiện logic cốt lõi, để minh họa cách kiểm thử:

```typescript
type TokenRecord = {
  notBefore?: number;
  expiresAt: number;
  revoked: boolean;
};

function isActiveAt(record: TokenRecord | null, nowSeconds: number): boolean {
  if (record === null) return false;
  if (record.revoked) return false;
  if (record.notBefore !== undefined && nowSeconds < record.notBefore) {
    return false;
  }
  return nowSeconds < record.expiresAt;
}
```

Ở môi trường thật, AS phải **kiểm định kiểu và tính hợp lệ của metadata** trước khi gọi hàm này, đồng thời đánh giá trạng thái grant/account, loại token, quyền bên introspect và chính sách khác. Đoạn trên chỉ là lõi **thời hạn** để dễ chứng minh ranh giới.

### Ví dụ Vitest kiểm đúng giây ranh giới

```typescript
import { describe, expect, it } from "vitest";

const T0 = 2_000_000_000;
const EXP = T0 + 60;
const token: TokenRecord = {
  notBefore: T0,
  expiresAt: EXP,
  revoked: false
};

describe("AS token expiration boundary", () => {
  it("không active trước nbf", () => {
    expect(isActiveAt(token, T0 - 1)).toBe(false);
  });

  it("active đúng nbf nếu các điều kiện khác đúng", () => {
    expect(isActiveAt(token, T0)).toBe(true);
  });

  it("active ở giây ngay trước exp", () => {
    expect(isActiveAt(token, EXP - 1)).toBe(true);
  });

  it("inactive đúng exp, không chờ thêm một giây", () => {
    expect(isActiveAt(token, EXP)).toBe(false);
  });

  it("inactive sau exp", () => {
    expect(isActiveAt(token, EXP + 1)).toBe(false);
  });

  it("revoked trước exp cũng inactive", () => {
    expect(isActiveAt({ ...token, revoked: true }, T0 + 10)).toBe(false);
  });

  it("token không tìm thấy là inactive", () => {
    expect(isActiveAt(null, T0 + 10)).toBe(false);
  });
});
```

Các test trên giả định **không áp dụng leeway**. Nếu AS có chính sách dung sai khác, test phải mô tả rõ kỳ vọng tương ứng. Không thay toàn bộ bài test thành phép so sánh mơ hồ “đại khái token hết hạn sau một phút”.

### Đừng dùng `iat` thay `exp`

Một lỗi thường gặp là viết `now - iat < configured_TTL` thay vì dùng metadata hết hạn có thẩm quyền. Hai công thức chỉ tương đương nếu AS đảm bảo TTL và `iat` theo một hợp đồng cố định. Nếu AS thu hồi hoặc điều chỉnh thời hạn của token, suy từ `iat` có thể sai. Test nên thay đổi `expiresAt` độc lập với `issuedAt` để chứng minh logic không phụ thuộc nhầm.

## 5. Bảng test ranh giới `exp`, `nbf` và dữ liệu sai kiểu

Với `NBF=T0`, `EXP=T0+60` và không có leeway:

| Điều kiện | Kỳ vọng AS | Lý do |
|---|---|---|
| `now=NBF-1` | `active: false`. | Chưa tới thời điểm có hiệu lực. |
| `now=NBF` | Có thể `active: true` nếu mọi điều kiện khác đúng. | Ranh giới bắt đầu bao gồm NBF. |
| `now=EXP-1` | Có thể `active: true`. | Chưa đến hạn. |
| **`now=EXP`** | **`active: false`**. | Đến đúng thời điểm hết hạn. |
| `now=EXP+1` | `active: false`. | Quá hạn. |
| `revoked=true` tại `now=EXP-30` | `active: false`. | Thu hồi trước hạn. |
| Không có bản ghi token | `active: false`. | Không có token được AS công nhận. |
| Grant/Client bị vô hiệu theo chính sách | `active: false` nếu AS thiết kế liên kết trạng thái này. | Chính sách có thể làm token inactive trước `exp`. |

Những test trên kiểm **trạng thái**, nhưng còn phải kiểm **schema và tính nhất quán** của metadata:

| Dữ liệu đầu vào | Điều phải kiểm |
|---|---|
| `exp=2_000_000_060` là số nguyên epoch giây. | Được diễn giải đúng đơn vị. |
| `exp="2000000060"` là chuỗi JSON. | Không ép kiểu âm thầm thành số nếu hợp đồng yêu cầu number. |
| `exp=null`, âm, không nguyên hoặc vượt giới hạn số an toàn. | Từ chối dữ liệu sai định dạng; không cấp quyền theo phỏng đoán. |
| `nbf > exp`. | Phát hiện cấu hình bất hợp lý; token không thể có cửa sổ hợp lệ trong mô hình này. |
| Thiếu `exp` khi hợp đồng bắt buộc có. | Phát hiện vi phạm hợp đồng, không coi token vô hạn. |
| `iat > exp` nếu hệ thống không cho phép. | Cảnh báo/từ chối metadata mâu thuẫn theo policy. |
| `active` là chuỗi `"true"` hoặc số `1`. | Không được chấp nhận như Boolean `true`. |

**Chú ý:** JSON không hỗ trợ giá trị `NaN` hoặc `Infinity` hợp lệ; test cần xem bộ parser/adapter có vô tình tạo những giá trị đó trong bộ nhớ hay không. Các quy tắc “bắt buộc `exp`”, “không cho `iat > exp`” là **hợp đồng hệ thống** khi áp dụng, không phải mọi trường introspection đều bắt buộc theo RFC 7662.

## 6. Kiểm thử phát hành token và `expires_in`

Phía Client thường nhận thời lượng `expires_in` ở **token endpoint response**. Ví dụ AS phát token có vòng đời 60 giây:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_RANDOM_VALUE",
  "token_type": "Bearer",
  "expires_in": 60,
  "scope": "orders:read"
}
```

Token response không nhất thiết trả `exp`. AS có thể lưu `expires_at=T0+60` và khi introspect sẽ trả `exp=2_000_000_060` nếu hợp đồng cho phép. **Đừng lấy `expires_in` từ token response gửi tới Client làm dữ liệu xác minh trực tiếp tại RS**.

### Bộ test phát hành cần có

1. **Đúng TTL được cấu hình:** token mới có `expires_at > issued_at`, phù hợp chính sách AS và đơn vị thời gian.
2. **`expires_in` đúng kiểu và ý nghĩa:** nếu trả trường này, nó biểu diễn giây, không phải milliseconds hay epoch.
3. **Không phát token trước commit:** kho metadata và index đã được ghi nhất quán trước khi trả token; introspection ngay sau cấp có thể tìm bản ghi.
4. **TTL theo chính sách Client/scope/audience:** token quyền nhạy cảm có thể có thời hạn khác, nhưng phải kiểm bằng cấu hình thật chứ không đoán.
5. **Thời gian phản hồi mạng:** Client không xem `received_at + expires_in` là phép tính tuyệt đối chính xác bằng `exp` nội bộ; phải dành biên làm mới phù hợp.
6. **Giá trị góc:** TTL quá ngắn/không hợp lệ; thời gian hết hạn trong quá khứ; vượt giới hạn cấu hình; AS xử lý theo policy.
7. **Log và caching:** token endpoint trả chỉ thị `no-store` phù hợp và không ghi raw bearer token trong log, trace hay analytics.

### Test tránh nhầm giây với milliseconds

```typescript
const expiresInSeconds = 60;
const receivedAtMilliseconds = 2_000_000_000_000;

// Client chỉ ước lượng hạn theo đồng hồ cục bộ:
const estimatedExpiryMs =
  receivedAtMilliseconds + expiresInSeconds * 1000;

// Sai: receivedAtMilliseconds + 60
// Sai: dùng expiresInSeconds như Unix epoch.
```

Đối với AS và RS, so sánh `exp` cần dùng **Unix epoch giây** (hoặc quy đổi tương đương). Kiểm cả chiều **giây → milliseconds** và **milliseconds → giây** trong test tránh những trường hợp code chạy được nhưng tất cả token bị coi hết hạn sớm hoặc muộn bất thường.

## 7. Integration test: cấp token → introspection → API

Một bài test tích hợp nên kiểm **đường đi đầy đủ** của opaque token:

```mermaid
sequenceDiagram
    autonumber
    participant Test as Test runner / fake clock
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    Test->>AS: Đặt đồng hồ T0 và TTL=60 (test config)
    C->>AS: Xin opaque access token bằng grant hợp lệ
    AS->>DB: Commit token + expires_at=T0+60
    AS-->>C: access_token + expires_in=60
    C->>RS: GET /orders, Bearer token ở T0+59
    RS->>AS: POST /introspect
    AS-->>RS: active=true, exp=T0+60, aud, scope
    RS-->>C: Cho phép nếu đủ quyền
    Test->>AS: Đặt đồng hồ T0+60
    Test->>RS: Đặt đồng hồ T0+60 và làm rõ policy cache
    C->>RS: GET /orders, cùng token
    RS->>AS: Introspect lại nếu cần
    AS-->>RS: active=false
    RS-->>C: 401 Unauthorized, không trả dữ liệu
```

**Điều kiện tiên quyết:** môi trường test có cách kiểm soát đồng hồ và TTL của AS/RS, hoặc một giao diện nội bộ chỉ dành cho thử nghiệm. **Không thêm endpoint chỉnh giờ công khai vào production**. Nếu không có clock injection ở AS, test tích hợp có thể dùng token TTL ngắn và quan sát cẩn thận, nhưng nên giữ phần ranh giới chính xác trong unit/component tests có đồng hồ giả.

### Request và response cần quan sát

RS gửi introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_RANDOM_VALUE&token_type_hint=access_token
```

Ở thời điểm token còn hiệu lực, AS có thể trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000060
}
```

Đúng `EXP`, phản hồi điển hình:

```json
{
  "active": false
}
```

**HTTP 200 từ introspection endpoint không chứng minh token hợp lệ.** Trường `active` kiểu Boolean mới là kết luận trạng thái cần kiểm; `active: false` phải bị từ chối. AS không cần tiết lộ metadata hoặc nguyên nhân cụ thể của token không hoạt động.

### Assertions tích hợp quan trọng

- Token **không tồn tại** hoặc đã expired → introspection trả `active: false` mà không tiết lộ thông tin riêng.
- Token vừa phát hành và commit thành công → introspection tìm được trạng thái theo cam kết **read-after-write**.
- Token có `active: true`, aud/scope đúng và còn hạn → RS có thể cho phép sau khi kiểm quyền nghiệp vụ.
- Token expired → RS **không trả dữ liệu**, thường HTTP 401 kèm `WWW-Authenticate: Bearer`.
- Token chưa hết hạn nhưng đã revoked → RS vẫn từ chối.
- Token đúng hạn nhưng sai audience/scope → RS từ chối đúng nguyên nhân.
- **Không đồng nhất token cũ với token mới** sau refresh; đối chiếu access token cụ thể đang được gửi.

## 8. Kiểm thử Resource Server khi introspection trả metadata bất nhất

Vì `exp` **tùy chọn theo RFC 7662**, test phải thể hiện **hợp đồng AS–RS**: API yêu cầu `exp` hay chấp nhận đánh giá `active` online mà không có mốc tuyệt đối.

### Ma trận phản hồi kiểm thử

| Introspection response / tình huống | Kỳ vọng ở RS |
|---|---|
| HTTP 200 + `{"active": false}`. | Từ chối token; thường 401. |
| HTTP 200 + `{"active": true, "exp": 2000000060}` tại `now=2000000059`, đủ metadata khác. | Vượt kiểm thời hạn, tiếp tục kiểm audience/scope/quyền. |
| Cùng phản hồi tại `now=2000000060`. | **Từ chối** do `exp` đã tới, không vì `active: true` mà cho qua. |
| `active: true`, `exp` là chuỗi, trong khi hợp đồng đòi number. | Không cấp quyền; đánh dấu lỗi dữ liệu/protocol. |
| `active: true`, thiếu `exp`, RS bắt buộc trường này. | Không cấp quyền; cảnh báo hợp đồng tích hợp. |
| `active: true`, thiếu `exp` nhưng RS được phép tin active online. | Có thể xử lý request hiện tại sau các kiểm tra khác; **không cache vô hạn**. |
| Thiếu `active` hoặc `active="true"`. | Không cấp quyền vì không có Boolean hợp lệ. |
| HTTP 401/403 từ AS do credential introspection của RS sai. | Không cấp quyền; phân loại lỗi RS↔AS, không khẳng định token Client expired. |
| HTTP 5xx, timeout, JSON hỏng. | Không cấp quyền; lỗi phụ thuộc có thể trả 503. |

Khi `active: true` nhưng `exp` đã qua, đây có thể là lỗi dữ liệu AS, cache hoặc lệch đồng hồ. **Không thể xử lý an toàn bằng cách tắt kiểm `exp` chỉ để test pass**. Hãy ghi nhận bất nhất và kiểm tra nguồn đồng hồ/chính sách.

### HTTP 401, 403 và 503 không được đánh đồng

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

401 phù hợp khi Bearer token không hợp lệ/expired; còn **403 Forbidden** phù hợp khi token hợp lệ nhưng thiếu scope hoặc quyền thao tác. **503 Service Unavailable** có thể phù hợp khi không thể liên lạc với AS để xác minh. Test nên kiểm **mã HTTP và việc không trả tài nguyên**, không chỉ nội dung thông báo lỗi.

## 9. Kiểm thử cache ở ranh giới hết hạn

Khi RS cache `active: true`, có hai câu hỏi độc lập:

1. Kết quả introspection đã lưu **còn trong TTL cache được AS/RS cho phép** hay không?
2. **Token có còn trong thời gian hiệu lực** tại request hiện tại hay không?

Một cache entry còn tồn tại trong bộ nhớ không đương nhiên trả lời “có” cho cả hai.

### Công thức TTL cần kiểm

Khi AS cho phép cache và `exp` đáng tin:

```text
remaining = max(0, exp - now)
effective_ttl = min(
    local_cache_ttl,
    AS_permitted_cache_ttl,
    remaining
)

if AS_response_has_no_store:
    do_not_cache()
```

`AS_permitted_cache_ttl` là giới hạn từ HTTP cache directive/hợp đồng nếu được AS cung cấp, **không phải một field bắt buộc của RFC 7662**. Nếu không có `exp`, chỉ được cache theo TTL hữu hạn từ chính sách có thẩm quyền, hoặc không cache.

### Bảng test TTL với `now=2000000040`, `exp=2000000060`

| Local TTL | AS cho phép | Token còn | TTL hiệu dụng tối đa |
|---|---|---|---|
| 60 giây | 60 giây | 20 giây | **20 giây**. |
| 10 giây | 60 giây | 20 giây | **10 giây**. |
| 60 giây | 5 giây | 20 giây | **5 giây**. |
| 60 giây | `Cache-Control: no-store` | 20 giây | **Không cache**. |
| 60 giây | 60 giây | 0 giây | **0 giây**; không dùng cache active. |

Nếu RS áp dụng biên an toàn 2 giây, TTL có thể **ngắn hơn** bảng trên. Biên an toàn không phải “gia hạn” thêm vào `exp`.

### Những test cache không được bỏ sót

- Cache hit tại `exp - 1` có thể được sử dụng **nếu** kết quả còn hợp lệ theo chính sách và ràng buộc khác đúng.
- Tại đúng `exp`, cache hit **không được** cho phép token.
- AS trả `no-store` → không có positive cache entry sau request.
- Kết quả timeout/HTTP 5xx/JSON sai schema **không được cache thành `active: true`**.
- Cache của token dành cho `orders-api` không được tự cấp quyền ở `payments-api`; **mỗi route phải kiểm audience và scope**.
- Cache key không ghi raw bearer token ra log; phải cô lập issuer/tenant và ngữ cảnh RS theo thiết kế.
- Cache entry dương chỉ được tái sử dụng trong cửa sổ đã định nghĩa; không “stale-while-error” vô hạn khi AS gặp sự cố.
- Nếu RS dùng monotonic time để đo TTL, test cả khi đồng hồ thời gian thực bị điều chỉnh để phát hiện sai lệch khi kiểm `exp`.

### Ví dụ mô phỏng một cache bug

```text
T0+40: AS -> active=true, exp=T0+60
T0+40: RS đặt cache TTL=60 giây (SAI)
T0+61: Client gọi lại API, RS lấy cache active và trả 200 (SAI)

Thiết kế đúng:
T0+40: TTL hiệu dụng <= 20 giây
T0+60: Token phải bị từ chối, dù cache chưa bị dọn vật lý
```

Test nên giả lập cả **cache TTL** và việc **sử dụng cache entry**. Nếu chỉ test job xóa cache chạy đúng lịch mà không test middleware check hạn, vẫn có thể để lọt một request sát ranh giới.

## 10. Kiểm thử thu hồi trước hạn và tương tác với expiration

**Expired** là trạng thái do thời gian; **revoked** là trạng thái AS chủ động vô hiệu token. Một token có thể còn hạn nhưng đã bị thu hồi.

### Ma trận thu hồi

| Thời điểm / trạng thái | Kỳ vọng |
|---|---|
| Token có `exp=T0+60`, được thu hồi lúc `T0+10`. | Introspection về sau trả inactive theo chính sách thu hồi. |
| Token có `exp=T0+60` nhưng không revoked, kiểm lúc `T0+60`. | Inactive vì expired. |
| Token đã revoked rồi đến `exp`. | Vẫn inactive, không “đổi lại” thành active. |
| Token expired nhưng bản ghi vẫn còn trong kho. | Inactive; cleanup không quyết định hiệu lực. |
| Thu hồi xảy ra khi RS đang cache active. | Độ trễ nhận biết phụ thuộc TTL/invalidation; phải đáp ứng **cam kết thu hồi** đã định nghĩa. |

**Không đặt kỳ vọng thu hồi tức thời tại RS nếu thiết kế cho phép positive introspection cache 30 giây mà không có invalidation.** Test đúng phải khẳng định thời gian trễ tối đa cho phép hoặc chọn kiến trúc khác khi cần phản ứng nhanh hơn.

### Kiểm thử RFC 7009

Với endpoint revocation, test xác thực/phân quyền của bên gọi, token thuộc Client/grant phù hợp, kết quả không tiết lộ token không tồn tại, và sự kiện thu hồi cập nhật đúng trạng thái trong Token Store. Đừng để Client dùng một ID nội bộ hoặc refresh token của bên khác nhằm thu hồi token ngoài phạm vi được phép.

Sau khi thu hồi, AS không được trả `active: true` chỉ vì bản ghi token chưa bị xóa. Ở RS, nếu có cache dương, thử trường hợp cache còn hạn và hết hạn để đo **độ trễ thu hồi thực tế**.

## 11. Kiểm thử refresh và token mới sau khi token cũ expired

**Access token đã expired không tự sống lại**. Client có thể xin access token mới bằng refresh token hợp lệ nếu grant/chính sách AS hỗ trợ, hoặc thực hiện grant khác. **Refresh token không gửi tới RS**.

### Trình tự test hợp lệ

```text
1. AS phát access_token_A: exp=T0+60.
2. Ở T0+59, RS có thể chấp nhận A nếu đủ audience/scope.
3. Ở T0+60, RS từ chối A.
4. Client dùng refresh_token hợp lệ tại AS nếu được phép.
5. AS cấp access_token_B với thời hạn và metadata riêng.
6. RS chấp nhận B nếu đang active và đủ quyền.
7. RS vẫn từ chối A, kể cả sau khi B được cấp.
```

### Các test Client cần có

- **Làm mới sớm:** Client lên lịch dựa trên `expires_in` và biên an toàn, không dùng token đến tận giây cuối mà không xử lý race.
- **Single-flight refresh:** nhiều request đồng thời gặp token gần hết hạn không tạo một loạt refresh đồng thời gây reuse refresh token rotation.
- **Refresh token hết hạn/thu hồi:** token endpoint từ chối đúng grant; Client không tiếp tục gửi access token A đã expired.
- **Lost response sau rotation:** AS có thể đã dùng refresh token cũ nhưng response chứa token mới bị mất; test cách Client xử lý không retry mù quáng.
- **Token mới có scope/audience thay đổi:** không mặc định B giữ đúng mọi quyền của A nếu chính sách AS đã thay đổi.
- **HTTP 401 vs 503:** Client không bắt đầu refresh/đăng nhập lại vô hạn mỗi lần AS introspection tạm không sẵn sàng.

### Race ở ranh giới

Client có thể gửi request tại `T0+59` nhưng request đến RS ở `T0+60`. Nếu RS/AS đánh giá token lúc đã expired, **request bị từ chối là hợp lệ**, dù Client nghĩ mình gửi trước hạn.

Test nên điều khiển chính xác **thời điểm RS xác minh**, không dùng timestamp khi Client bắt đầu gửi làm phán quyết cuối. Không đặt giả định rằng một request bắt đầu trước expiration luôn phải được hoàn thành thành công sau expiration; yêu cầu đó là chính sách riêng nếu hệ thống có thiết kế tương ứng.

## 12. Kiểm thử đồng hồ lệch và cửa sổ leeway

Một hệ thống có AS, RS và gateway chạy trên nhiều node cần test cả **clock drift** và **clock adjustment**.

| Mô phỏng | Rủi ro được phát hiện | Kỳ vọng thiết kế |
|---|---|---|
| Đồng hồ AS chạy nhanh hơn RS 10 giây. | AS trả inactive khi RS còn nghĩ token chưa tới `exp`. | RS tôn trọng kết luận AS; không tự cấp quyền. |
| Đồng hồ RS chạy nhanh hơn AS 10 giây. | RS thấy `exp` đã qua dù AS có thể trả active. | Áp dụng kiểm bảo thủ/leeway theo chính sách rõ; không mặc định cho qua. |
| Đồng hồ AS bị chỉnh lùi đáng kể. | AS có thể coi token expired là chưa tới hạn nếu chỉ dựa đồng hồ sai. | Giám sát đồng hồ và kiểm bất thường; test cảnh báo vận hành. |
| Đồng hồ RS bị chỉnh tiến. | RS từ chối sớm, cache wall-clock xử lý sai. | Sử dụng clock thích hợp cho TTL, kiểm drift. |
| Clock skew đúng bằng mức dung sai cho phép. | Lỗi dấu `<` / `<=` ở ranh giới. | Test ngay trước, đúng và ngay sau giới hạn cấu hình. |
| Chuyển múi giờ/giờ mùa hè. | Lỗi khi dùng local time thay Unix epoch UTC. | So `exp` theo UTC epoch; không dùng chuỗi thời gian locale. |

**Ví dụ:** nếu hệ thống **không** cho leeway thì `now >= exp` dẫn đến từ chối. Nếu policy cho phép một leeway nhỏ để xử lý sai lệch, bài kiểm thử phải mô tả chính xác “được phép bao lâu, ở thành phần nào, ảnh hưởng thế nào đến thu hồi”, không suy diễn rằng RFC 7662 tự cấp một khoảng “grace period” cố định cho opaque token.

### Test phải phân biệt hai loại clock

Một lỗi có thể xảy ra nếu ứng dụng lấy **monotonic clock** rồi so trực tiếp với `exp` Unix epoch; hai đại lượng có gốc khác nhau. Ngược lại, dùng wall-clock để đo TTL có thể bị ảnh hưởng bởi NTP adjustment. Test nên tạo clock abstraction riêng cho:

```text
wallClock.nowEpochSeconds() -> dùng kiểm exp/nbf
monoClock.elapsedSeconds()  -> dùng đo TTL/timeout
```

Khi thay đổi wall clock giữa test, **elapsed time** không nên tự nhảy nếu chỉ đang mô phỏng chỉnh giờ. Điều này giúp phát hiện cache hoạt động sai khi đồng hồ hệ điều hành bị đồng bộ lại.

## 13. Kiểm thử consistency, concurrency và downtime

### 13.1. Token mới nhưng replica chưa thấy bản ghi

AS vừa commit opaque token vào primary và trả về Client, nhưng introspection đọc từ replica bị trễ:

```text
T0:        token row được commit ở primary
T0+0.01s:  Client gọi RS bằng token mới
T0+0.02s:  Introspection đọc replica cũ -> không thấy row
T0+0.50s:  Replica mới đồng bộ
```

Nếu hệ thống có yêu cầu **token sử dụng được ngay sau phát hành**, test phải chứng minh luồng đọc đáp ứng **read-after-write** hoặc có cơ chế nhất quán tương đương. Không sửa bằng cách AS trả `active: true` khi không tìm thấy token hoặc RS bỏ kiểm token cho request đầu tiên.

### 13.2. Thu hồi nhưng replica còn dữ liệu active

Ngược lại, AS vừa đánh dấu revoked trên primary nhưng introspection đọc replica cũ. RS có thể tiếp tục thấy active. Test cần đo độ trễ và kiểm cách định tuyến đọc, invalidation, replication hoặc cache đáp ứng **SLA thu hồi**.

### 13.3. Nhiều request đồng thời sát `exp`

Tạo một loạt request trong khoảng `EXP-1` tới `EXP+1`, dùng fake clock và barrier để điều khiển lúc AS/RS thực hiện xác minh. Assertions:

- Không có request nào **được xác minh sau `EXP`** nhận quyết định cho phép dựa trên token đã hết hạn.
- Không tạo “cửa sổ sống thêm” do một node cache active lâu hơn chính sách.
- Không có race giữa cập nhật thời hạn/thu hồi với đọc trạng thái làm mất tính nhất quán đã cam kết.
- Không có lỗi cộng/nhân thời gian gây overflow hoặc so sai đơn vị.

Việc **request đã được xác minh trước `exp` rồi tiếp tục xử lý nghiệp vụ qua `exp`** cần một chính sách riêng về thời điểm authorization: thường kiểm tại lúc bắt đầu xử lý request, nhưng không thể suy ra mọi dịch vụ sẽ kiểm lại giữa tác vụ dài. Hãy viết test theo **thời điểm quyết định cấp quyền** mà hệ thống cam kết, không dựa vào thời điểm response gửi về.

### 13.4. AS, database hoặc introspection endpoint tạm không sẵn sàng

| Lỗi được tiêm | AS/RS phải làm gì? |
|---|---|
| Token Store timeout. | Không tạo `active: true` từ dữ liệu thiếu; báo lỗi phụ thuộc và quan sát được. |
| AS trả HTTP 5xx cho introspection. | RS fail closed nếu không có cache còn hạn được phép; có thể trả 503. |
| AS từ chối credential introspection của RS. | Không cấp quyền; phân loại lỗi cấu hình RS↔AS thay vì token expired. |
| Phản hồi JSON bị cắt hoặc `active` sai kiểu. | Không cấp quyền; ghi lỗi giao thức, không ép kiểu. |
| Cache còn một entry active hợp lệ và chính sách cho phép khi AS lỗi. | Có thể dùng trong TTL; vẫn kiểm `exp` và quyền khác. |
| Cache đã hết TTL, token cũ trông còn hạn theo Client. | Không cấp quyền; không dùng lời khai của Client. |

**Fail closed** nghĩa là không cấp tài nguyên khi thiếu bằng chứng xác minh hợp lệ, **không có nghĩa mọi sự cố phải trả 401**. Test nên phân biệt 401 cho credential không hợp lệ, 403 cho thiếu quyền và 503 cho phụ thuộc introspection không sẵn sàng.

## 14. Kiến trúc bộ kiểm thử có thể tái lập

Một test harness tốt tách bốn thứ thay vì dùng chung một đồng hồ và một stub “trả active”:

```text
TestHarness
  ├── asClock (wall-clock epoch seconds)
  ├── rsClock (wall-clock epoch seconds)
  ├── cacheClock (monotonic elapsed time)
  ├── tokenStore (in-memory / ephemeral database)
  ├── fakeIntrospectionTransport (success, timeout, 5xx, malformed)
  ├── authorizationPolicy (audience, scope, tenant, object permission)
  └── requestRecorder (status, leaked headers, AS call count)
```

### Ví dụ test TTL bằng đồng hồ giả

```typescript
type CacheInput = {
  exp: number;
  now: number;
  localTtl: number;
  asPermittedTtl: number;
  noStore: boolean;
};

function positiveCacheTtlSeconds(input: CacheInput): number {
  if (input.noStore) return 0;
  const remaining = Math.max(0, input.exp - input.now);
  return Math.max(0, Math.min(
    remaining,
    input.localTtl,
    input.asPermittedTtl
  ));
}

// Ví dụ cho một phản hồi đã được xác minh thành công:
import { expect, it } from "vitest";

it("TTL không được vượt thời gian còn lại", () => {
  expect(positiveCacheTtlSeconds({
    exp: 2_000_000_060,
    now: 2_000_000_040,
    localTtl: 60,
    asPermittedTtl: 60,
    noStore: false
  })).toBe(20);
});

it("AS no-store thì không cache", () => {
  expect(positiveCacheTtlSeconds({
    exp: 2_000_000_060,
    now: 2_000_000_040,
    localTtl: 60,
    asPermittedTtl: 60,
    noStore: true
  })).toBe(0);
});
```

**Lưu ý:** hàm là **ví dụ rút gọn** chỉ tính TTL khi `exp`, các hạn TTL và chính sách cho phép cache đã được validate. Production phải kiểm loại dữ liệu, giá trị âm/bất thường, các cache directive thực tế, clock skew và cách tính độ trễ mạng. Không đưa giá trị do Client cung cấp vào `exp` rồi coi là hạn token có thẩm quyền.

### Test không phụ thuộc thời gian thật

Không nên viết:

```text
issue token TTL 60s
sleep(61s)
assert 401
```

Thay bằng:

```text
set AS clock = T0
issue token TTL = 60s
set AS clock = T0 + 59; set RS clock = T0 + 59
assert active and authorized if other policies pass
set AS clock = T0 + 60; set RS clock = T0 + 60
assert inactive and API denies access
assert no cache hit can override expiration
```

Kết quả vừa chạy nhanh vừa có thể tìm ra lỗi **đúng tại ranh giới bằng** mà một bài test dùng sleep dễ bỏ sót.

## 15. Ma trận end-to-end tối thiểu trước production

Một bộ test gọn nhưng đủ rủi ro cho `orders-api`, expected audience `api://orders`, required scope `orders:read`:

| Nhóm | Test | Kết quả mong đợi |
|---|---|---|
| **Ranh giới exp** | Trước, đúng, sau `exp`. | Chỉ được chấp nhận trước `exp` nếu các điều kiện khác đúng. |
| **Ranh giới nbf** | Trước, đúng, sau `nbf`. | Trước `nbf` bị từ chối; từ `nbf` xét tiếp điều kiện khác. |
| **Inactive** | `active: false` khi chưa tới `exp`. | Từ chối token. |
| **Schema** | `active="true"`, `exp` kiểu chuỗi, thiếu trường bắt buộc theo hợp đồng. | Không cấp quyền. |
| **Thiếu exp** | AS không trả `exp` nhưng hệ thống cho phép tin active online. | Xử lý request theo policy; không cache vô hạn. |
| **Audience** | Token còn hạn nhưng `aud=api://payments`. | Từ chối sai API. |
| **Scope** | Token còn hạn nhưng thiếu `orders:read`. | Từ chối thiếu quyền. |
| **Đối tượng** | Đúng scope/audience nhưng không có quyền với order 42. | Từ chối nghiệp vụ. |
| **Cache** | Cache active khi token còn ít thời gian. | Không cache vượt `exp`. |
| **Cache policy** | AS trả `Cache-Control: no-store`. | Không cache introspection. |
| **Thu hồi** | Revoked trước hạn. | AS inactive; RS từ chối theo cam kết TTL/invalidation. |
| **Refresh** | Token A expired, cấp token B hợp lệ. | A tiếp tục bị từ chối, B được đánh giá riêng. |
| **Client clock** | Client làm mới trước hạn, request đang bay qua ranh giới. | Không dựa vào thời gian bắt đầu request ở Client. |
| **Drift** | AS/RS lệch đồng hồ có kiểm soát. | Phù hợp chính sách leeway, không fail open. |
| **Hạ tầng** | AS timeout/HTTP 5xx/credential sai. | Không cấp quyền; phân biệt lỗi dịch vụ và lỗi token. |
| **Storage** | Replica lag sau phát hành/thu hồi. | Phát hiện và đáp ứng cam kết consistency/SLA. |
| **Concurrency** | Nhiều request tại `exp` và cache invalidation đồng thời. | Không có request được xác minh quá hạn vẫn cho phép. |
| **Bảo vệ secret** | Log/trace/error và cache key khi token hết hạn/lỗi. | Không lộ raw bearer token, refresh token hay credential introspection. |

### Gợi ý assert ngoài HTTP status

Đừng chỉ kiểm `response.status === 401`. Nên kiểm thêm:

- **Không có dữ liệu được bảo vệ** hoặc side effect nghiệp vụ trái phép.
- Số lần RS gọi introspection theo cache policy; không có cache hit sai.
- Không có `active: true` giả khi AS không truy vấn được Token Store.
- Mức độ mới của trạng thái sau thu hồi theo mục tiêu đo được.
- Nội dung `WWW-Authenticate` phù hợp; không chuyển challenge credential nội bộ của AS cho Client.
- Log/audit có correlation ID nhưng **không chứa bearer token thô**.
- Mỗi route vẫn kiểm đúng audience/scope/tenant dù đã qua expiration test.

## 16. Các anti-pattern thường khiến test thời hạn đánh lừa

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chờ `sleep` rồi mong token expired. | Chậm, dễ lệch thời gian, không bắt đúng `now == exp`. | Dùng fake clock và test ranh giới. |
| Unit test pass nhưng không có integration test introspection. | Có thể bỏ lỗi commit/replica/schema và xử lý HTTP. | Thử từ phát hành đến RS, có database/transport test. |
| Dùng token JWT giả rồi gọi hàm parse `exp` của opaque token. | Test không phản ánh opaque token thực tế. | Lưu trạng thái ở AS, RS introspect và xử lý metadata. |
| Chỉ kiểm `active` mà bỏ `exp` bắt buộc theo hợp đồng. | Có thể cho token quá hạn vì response/cache bất nhất. | Kiểm đầy đủ metadata thời gian cần thiết. |
| So `Date.now()` milliseconds với `exp` giây. | Mọi token có thể bị đánh giá sai hạn. | Quy đổi đơn vị; test giá trị cố định. |
| Dùng cache TTL cố định bất kể `exp`. | Cho token sống quá hạn. | Min TTL theo hạn token, cache directive và policy. |
| Mock AS luôn `active: true` cho mọi token. | Không chứng minh xử lý expired/revoked. | Stub có trạng thái và đồng hồ kiểm soát được. |
| Giả định 401 từ introspection endpoint nghĩa token expired. | Credential RS hoặc AS có thể lỗi. | Phân tầng lỗi RS↔AS và Client↔RS. |
| Chỉ test đúng 401 mà không kiểm dữ liệu/side effect. | Có thể request đã tác động dữ liệu rồi trả lỗi. | Assert không có truy cập/thay đổi trái phép. |
| Giả định refresh làm token cũ hoạt động trở lại. | Bỏ sót reuse token expired. | Kiểm A và B là hai credential khác nhau. |
| Test thu hồi tức thì dù cache cho phép trễ. | Test sai yêu cầu kiến trúc hoặc che rủi ro thực. | Định nghĩa và đo SLA thu hồi. |
| Mock chung một clock cho mọi node. | Không phát hiện drift hoặc timezone bug. | Kiểm riêng AS clock, RS clock và monotonic cache. |
| Chạy test chỉ với quyền tối đa của một Client. | Không bắt trường hợp active nhưng thiếu scope/audience. | Tách test authorization khỏi expiration. |

## 17. Checklist hoàn thành và ghi nhớ

Trước khi đánh dấu một triển khai “đã kiểm thử thời hạn”, cần xác minh:

1. **Có bất biến rõ ràng:** token expired không được dùng; điều kiện ranh giới chính xác theo policy `now >= exp`.
2. **Có fake clock hoặc cơ chế điều khiển thời gian:** kiểm ngay trước/đúng/sau `exp` và `nbf`, không phụ thuộc `sleep`.
3. **Test được cả AS lẫn RS:** AS tính `active` từ trạng thái có thẩm quyền, RS đọc introspection đúng kiểu và fail closed.
4. **Phân biệt `expires_in` và `exp`:** Client xử lý thời lượng giây, RS kiểm thời điểm tuyệt đối khi được cung cấp.
5. **Test thiếu/sai schema:** `active` Boolean, metadata thời gian và những trường bắt buộc theo hợp đồng AS–RS.
6. **Test cache:** obey `no-store`, TTL hữu hạn, không dùng positive cache sau `exp`, đo độ trễ thu hồi.
7. **Test revoked độc lập với expired:** token còn hạn vẫn bị từ chối nếu AS đã thu hồi.
8. **Test refresh:** token cũ không sống lại; token mới có hiệu lực/phạm vi riêng, client không retry vô hạn.
9. **Test clock skew và concurrency:** ranh giới cùng giây, độ lệch giữa node, race với cache/invalidation và thời điểm xác minh request.
10. **Test chịu lỗi:** AS/DB timeout hoặc JSON hỏng không biến thành cho phép; lỗi phụ thuộc khác lỗi credential.
11. **Test policy khác expiration:** đúng audience, scope, issuer/tenant, sender-binding nếu có và quyền trên tài nguyên.
12. **Có quan sát an toàn:** metric latency/tỷ lệ từ chối, trace/correlation không chứa raw token hoặc credential nhạy cảm.

**Ghi nhớ cốt lõi:** Với opaque access token, **kiểm thử thời hạn là kiểm thử một quyết định phân tán**, không chỉ một phép so sánh số. AS có quyền xác định `active`; RS phải kiểm bằng chứng đáng tin cùng audience, scope và quyền nghiệp vụ; cache và đồng hồ có thể làm lệch thời điểm thấy trạng thái mới. Một bộ test tốt **điều khiển được thời gian, ép được lỗi, kiểm đúng ranh giới và chứng minh hệ thống không cấp quyền khi bằng chứng đã hết hiệu lực**.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT), time claims khi cần đối chiếu](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
