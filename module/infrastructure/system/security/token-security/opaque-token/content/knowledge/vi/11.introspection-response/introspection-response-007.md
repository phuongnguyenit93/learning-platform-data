# Trường `iat` trong OAuth 2.0 introspection response

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của **`iat` (issued at)** trong phản hồi **OAuth 2.0 Token Introspection** và vì sao trường này **không bắt buộc** theo RFC 7662.
- Đọc đúng `iat` dưới dạng **mốc thời gian tính bằng giây từ Unix epoch**, phân biệt với milliseconds, thời gian địa phương và thời gian tồn tại của token.
- Phân biệt `iat` với **`exp`**, **`nbf`**, **`expires_in`**, **`auth_time`** và thời gian tạo bản ghi ở cơ sở dữ liệu.
- Mô tả cách Authorization Server (AS) lưu và trả thời điểm phát hành của **opaque access token**, còn Resource Server (RS) dùng dữ liệu đó theo một chính sách tin cậy.
- Biết khi nào có thể dùng `iat` để hỗ trợ **giới hạn tuổi token**, **kiểm toán** hoặc **xử lý sự cố**, và khi nào **không được** dùng `iat` để thay kiểm tra trạng thái, scope hay audience.
- Thiết kế cách phân tích, cache và xử lý lỗi cho introspection response khi có hoặc thiếu `iat`, bao gồm trường hợp đồng hồ lệch và token bị thu hồi.

## 1. `iat` là gì?

Trong OAuth 2.0, **Client** được **Authorization Server (AS)** cấp access token để gửi đến **Resource Server (RS)**. Khi access token là **opaque**, RS thường không thể tự đọc metadata từ chuỗi token. Thay vào đó, RS có thể dùng endpoint **introspection** của AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).

Trường **`iat`** là viết tắt của **issued at**: **thời điểm token được phát hành**. Trong introspection response, RFC 7662 mô tả `iat` là **một timestamp số nguyên, tính bằng số giây từ ngày 01/01/1970 UTC**, tham chiếu khái niệm *issued at* của JWT trong [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519).

Ví dụ một phản hồi introspection minh họa:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iat": 1700000000,
  "exp": 1700000600,
  "token_type": "Bearer"
}
~~~

Trong ví dụ này, `iat = 1700000000` tương ứng **14/11/2023 22:13:20 UTC**; `exp = 1700000600` là mốc **10 phút sau đó**. Hai mốc chỉ dùng để minh họa cách tính, **không phải token đang hoạt động vào ngày hiện tại**. Giá trị **`active: true`** ở đoạn JSON là ví dụ giả định tại thời điểm token còn hiệu lực.

**Điểm cốt lõi:** `iat` cho biết **token được phát hành khi nào**. Nó **không** tự trả lời **token còn hiệu lực không**, **đã bị thu hồi chưa**, **Client có đủ scope không**, hay **RS có được phép phục vụ tài nguyên hiện tại không**.

### `iat` có bắt buộc không?

**Không.** Theo RFC 7662, phản hồi introspection thành công cần chứa trường **`active`** kiểu Boolean; **`iat` là metadata tùy chọn**.

Một phản hồi hợp lệ có thể đơn giản là:

~~~json
{"active": true}
~~~

hoặc:

~~~json
{"active": false}
~~~

Vì thế, hệ thống **không được giả định mọi AS đều trả `iat`**. Nếu RS cần `iat` để thực thi một chính sách bắt buộc, nhóm tích hợp phải thỏa thuận với AS về sự hiện diện, kiểu dữ liệu, ý nghĩa và cách xử lý trường bị thiếu. Nếu chỉ dùng `iat` để audit hoặc hiển thị nội bộ, có thể cho phép không có trường này.

## 2. `iat` nằm ở đâu trong luồng opaque token?

Hãy xét hệ thống ví dụ:

| Vai trò | Thành phần | Trách nhiệm |
|---|---|---|
| **Client** | shopping-web | Xin access token và gửi token tới API. |
| **Authorization Server** | auth.example.test | Cấp token, lưu metadata như `iat`, `exp`, scope, audience, trạng thái. |
| **Resource Server** | orders-api | Nhận Bearer token, hỏi introspection, rồi kiểm tra quyền. |
| **Resource Owner** | user-42 | Người dùng có thẩm quyền đối với đơn hàng khi luồng yêu cầu ủy quyền của người dùng. |

Một thiết kế AS có thể phát hành **opaque token handle** khó đoán và lưu metadata ở kho trạng thái riêng:

~~~text
access_token  = opq_8Gk2aN7vT4mP9qX1  # chỉ là dữ liệu giả
client_id     = shopping-web
subject       = user-42
scope         = orders:read
audience      = orders-api
issued_at     = 2023-11-14T22:13:20Z
expires_at    = 2023-11-14T22:23:20Z
status        = active
~~~

AS có thể không lưu Bearer token dạng rõ mà lưu khóa tra cứu mật mã của token. **Cách lưu bản ghi, tên cột và định dạng token không do RFC 7662 bắt buộc**. Thời điểm `issued_at` trong bản ghi có thể được AS chuyển thành `iat` khi trả introspection.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client (shopping-web)
    participant AS as Authorization Server
    participant TS as Token Store
    participant RS as Resource Server (orders-api)

    C->>AS: Xin access token qua grant được phép
    AS->>AS: Ghi nhận thời điểm phát hành
    AS->>TS: Lưu token/lookup key, iat, exp, quyền và trạng thái
    AS-->>C: Opaque access token + expires_in
    C->>RS: Authorization: Bearer <opaque-token>
    RS->>AS: Introspection (RS được xác thực)
    AS->>TS: Tra cứu token và trạng thái
    TS-->>AS: Metadata + iat của token
    AS-->>RS: active: true, iat, scope, aud, exp... nếu được phép
    RS->>RS: Kiểm tra trạng thái, thời gian và quyền
    RS-->>C: Trả dữ liệu hoặc từ chối
~~~

**Hai thời điểm quan trọng trong sơ đồ:**

1. **Lúc AS cấp token:** xác định `iat` theo thời điểm phát hành.
2. **Lúc RS introspect:** AS trả về metadata token tại thời điểm kiểm tra, có thể gồm `iat` **đã được ghi nhận từ lúc phát hành**.

Do đó, khi RS introspect token lúc 10:05 và lại introspect lúc 10:06, **`iat` của cùng một token thường không đổi**. Giá trị này **không phải thời điểm AS trả lời truy vấn introspection**.

Nếu Client được cấp **một access token mới** sau khi refresh hoặc thực hiện một grant mới, token mới có thời điểm phát hành riêng. Không được giữ nguyên `iat` của token cũ làm `iat` của token mới nếu hợp đồng định nghĩa issued-at theo từng token.

## 3. Cách biểu diễn thời gian của `iat`

### 3.1. Unix timestamp tính bằng giây

Unix epoch bắt đầu lúc **1970-01-01T00:00:00Z**. Với `iat`, AS và RS trao đổi số giây tính từ epoch, không gửi một ngày tháng dạng chuỗi thông thường như `"14/11/2023"`.

Ví dụ:

~~~json
{"iat": 1700000000}
~~~

Tương ứng:

~~~text
UTC:              2023-11-14T22:13:20Z
Asia/Ho_Chi_Minh: 2023-11-15T05:13:20+07:00
~~~

Đây là **cùng một thời điểm**, chỉ hiển thị bằng hai múi giờ. Timestamp không thay đổi theo múi giờ của RS; chỉ **cách trình bày** thay đổi.

**Không nhầm giây với mili giây (milliseconds):**

~~~text
iat đúng đơn vị giây:      1700000000
Mốc đó nếu viết mili giây: 1700000000000
~~~

Dùng nhầm milliseconds làm giây sẽ đẩy thời điểm tới tương lai rất xa; dùng giây như milliseconds khiến token trông được phát hành từ thập niên 1970.

### 3.2. Chuyển đổi trong JavaScript

Một ví dụ thuần JavaScript để hiển thị thời điểm `iat`:

~~~javascript
const response = { active: true, iat: 1700000000 };

if (
  response.active === true &&
  Number.isSafeInteger(response.iat)
) {
  const issuedAtUtc = new Date(response.iat * 1000);
  console.log(issuedAtUtc.toISOString());
  // "2023-11-14T22:13:20.000Z"
}
~~~

**`Date` trong JavaScript nhận milliseconds**, nên phải nhân `iat` với 1.000 trước khi chuyển đổi. Trong ngôn ngữ khác, hãy dùng hàm chuyển thời gian nhận đúng đơn vị **seconds**.

Ví dụ trên để **hiển thị thời gian**, không phải đoạn mã cấp quyền cho API. Trước khi dựa vào `iat` cho bảo mật, RS cần kiểm tra response từ AS tin cậy, quy tắc kiểu dữ liệu, phạm vi thời gian và hợp đồng nghiệp vụ.

### 3.3. Kiểu dữ liệu và giá trị bất thường

Trong **introspection response**, RFC 7662 mô tả `iat` là **integer timestamp**. Không nên tùy ý chấp nhận các chuỗi JSON như `"1700000000"`, các giá trị Boolean hoặc object để thay thế mà không có hợp đồng chuyển đổi minh bạch.

| Dữ liệu nhận được | Cách đánh giá |
|---|---|
| `"iat": 1700000000` | Số nguyên theo đơn vị giây; kiểm tra phạm vi và ngữ cảnh. |
| `"iat": "1700000000"` | **Chuỗi**, không theo kiểu số nguyên được mô tả; không âm thầm coi là hợp lệ cho chính sách bảo mật. |
| `"iat": 1700000000000` | Có vẻ là **milliseconds** hoặc giá trị bất thường; không tự sửa bằng phép chia để cấp quyền. |
| `"iat": null` | Không tương đương `iat` hợp lệ; kiểm tra hợp đồng hoặc coi trường không dùng được. |
| Không có `iat` | Hợp lệ với RFC 7662 nếu chính sách không yêu cầu trường này. |
| `"iat": -1` | Số giây trước epoch có thể biểu diễn được về mặt toán học, nhưng rất bất thường với access token hiện đại; chính sách RS phải kiểm tra. |
| `"iat": 999999999999` | Mốc thời gian bất thường; xem xét giới hạn hệ thống, kiểu dữ liệu và rủi ro sai đơn vị. |

**Phân biệt chuẩn:** RFC 7519 định nghĩa *NumericDate* trong JWT là dạng số biểu thị giây từ epoch và có thể có phần không nguyên theo ngữ nghĩa chung; **RFC 7662 mô tả riêng `iat` của introspection là timestamp số nguyên**. Không nên trộn lẫn hai schema khi xây dựng parser.

## 4. `iat` khác gì với `exp`, `nbf`, `expires_in` và `auth_time`?

Đây là phần quan trọng nhất để tránh suy ra kết luận bảo mật sai từ một mốc thời gian.

| Trường | Nghĩa | Đơn vị/nguồn thường dùng | Có thể suy ra gì? |
|---|---|---|---|
| **`iat`** | Thời điểm **token được phát hành**. | Unix seconds; metadata AS trả trong introspection nếu có. | Token đã được cấp từ khi nào, tuổi token theo đồng hồ hiện tại. |
| **`exp`** | Thời điểm **token hết hạn**. | Unix seconds; optional trong introspection. | Không được dùng token ở hoặc sau mốc hết hạn theo chính sách. |
| **`nbf`** | *Not before*: thời điểm sớm nhất token **được phép sử dụng**. | Unix seconds; optional. | Không được chấp nhận token trước thời điểm cho phép. |
| **`expires_in`** | Số giây token còn hiệu lực tại thời điểm phản hồi **token endpoint**. | Thời lượng tương đối, ví dụ `600`. | Client có cơ sở tính lúc cần xin token mới. |
| **`auth_time`** | Thời điểm **người dùng xác thực**, được dùng trong ngữ cảnh OIDC khi áp dụng. | Thường Unix seconds theo OIDC; không phải trường introspection bắt buộc của RFC 7662. | Hỗ trợ kiểm tra độ mới xác thực người dùng khi hệ thống có yêu cầu. |
| **`created_at` nội bộ** | Thời điểm **hệ thống tạo bản ghi** lưu trữ. | Tùy cơ sở dữ liệu và ứng dụng. | Không nhất thiết trùng thời điểm token phát hành. |
| **Thời điểm introspect** | Lúc RS hỏi AS và nhận phản hồi. | Đồng hồ hệ thống RS/AS. | Không phải `iat` của token. |

### Ví dụ `iat`, `nbf` và `exp`

Giả sử:

~~~json
{
  "active": true,
  "iat": 1700000000,
  "nbf": 1700000060,
  "exp": 1700000600
}
~~~

Một cách diễn giải trong tình huống minh họa:

- **22:13:20 UTC** — token được **phát hành** (`iat`).
- **22:14:20 UTC** — token **bắt đầu được phép sử dụng** theo `nbf`.
- **22:23:20 UTC** — token **hết hạn** theo `exp`.

Token được phát hành **không đồng nghĩa nó đã có hiệu lực sử dụng ngay** nếu `nbf` hoặc chính sách AS áp đặt hạn chế. Ngược lại, một access token có `iat` từ năm trước không đương nhiên hết hạn chỉ vì nó “cũ” nếu chưa có chính sách giới hạn tuổi và chưa kiểm tra `exp`/trạng thái; tuy nhiên đây là dấu hiệu nên xem xét thiết kế TTL.

**Không mặc định có một quy tắc chuẩn buộc mọi trường hợp `iat <= nbf < exp`.** Nhiều AS tạo các mốc theo thứ tự logic này, nhưng RS không nên tự phát minh quan hệ thứ tự bắt buộc cho mọi hệ thống. Thay vào đó, thực thi quy tắc AS/RS đã thỏa thuận và từ chối metadata không phù hợp với chính sách của chính mình.

### Phân biệt `iat` và `auth_time`

Giả sử người dùng đăng nhập lúc **09:00**, sau đó hệ thống cấp một access token mới lúc **09:30**:

~~~text
auth_time = 09:00  # lần người dùng xác thực
iat       = 09:30  # lần phát hành access token này
~~~

Nếu RS cần bảo đảm **người dùng vừa xác thực lại gần đây** trước một thao tác nhạy cảm, `iat` **không chứng minh điều đó**. Một Client có thể lấy access token mới thông qua refresh token mà người dùng không đăng nhập lại. Với yêu cầu tái xác thực, cần một cơ chế OIDC/AS và chứng cứ phù hợp, chẳng hạn `auth_time` hoặc bước **step-up authentication** được bảo vệ đúng cách.

## 5. `iat` có thể hỗ trợ những quyết định nào?

### 5.1. Kiểm toán và phân tích vòng đời token

Nhìn vào `iat`, đội vận hành có thể điều tra:

- Token được phát hành trước hay sau một đợt cập nhật chính sách?
- Vì sao Client dùng một token đã được phát hành từ lâu?
- Tuổi trung bình của token khi RS nhận request là bao nhiêu?
- Có một nhóm token bất thường được cấp tập trung trong khoảng thời gian xảy ra sự cố không?
- Sự khác nhau giữa **thời gian phát hành** và **thời gian lần đầu token được sử dụng** là bao lâu?

Tuy nhiên, không ghi **Bearer token thô** vào log để truy vết `iat`. Nên dùng request ID, Client ID, metadata đã được cho phép và định danh nội bộ được bảo vệ. Nếu cần tương quan token trên nhiều request, dùng khóa nhận diện dẫn xuất an toàn và giới hạn quyền truy cập.

### 5.2. Giới hạn tuổi token (maximum token age)

Một số API nhạy cảm có thể đặt chính sách bổ sung: token không được quá **N giây kể từ lúc phát hành**, dù AS vẫn trả `active: true`.

Ví dụ:

~~~text
now = 1700000240
iat = 1700000000
tokenAgeSeconds = now - iat = 240  # 4 phút

policyMaxAge = 300  # 5 phút
=> token đạt điều kiện tuổi tối đa
~~~

Nếu `now` là `1700000360`, tuổi token bằng **360 giây**, vượt mức 300 và **không đạt chính sách độ tuổi**.

Giới hạn tuổi token có thể hữu ích khi:

- API áp dụng thời gian sử dụng tối đa ngắn hơn lifetime do AS đặt.
- Chính sách muốn tránh dùng lại token đã phát hành quá lâu trước một hoạt động quan trọng.
- Hệ thống có hợp đồng rõ ràng rằng `iat` đáng tin cậy và sẽ được trả cho RS.

**Điều kiện quan trọng:** Đây là **quy tắc riêng của Resource Server**, không phải chức năng `iat` tự cung cấp. RS vẫn bắt buộc kiểm tra **active**, audience, scope, thời hạn và phân quyền dữ liệu. Giới hạn tuổi token **không chứng minh người dùng vừa đăng nhập** và cũng không thay thế thu hồi token.

### 5.3. Hỗ trợ các quy tắc “phát hành trước mốc sự cố”

Giả sử một tổ chức đổi chính sách bảo mật lúc **12:00** và muốn RS từ chối token được cấp trước mốc đó. Một cách thực hiện có thể là so sánh `iat` với một mốc tin cậy:

~~~text
if iat < policyEffectiveAt:
    rejectByLocalPolicy()
~~~

Tuy nhiên, cách này chỉ khả thi nếu:

- AS cấp `iat` đúng và RS nhận được từ nguồn tin cậy.
- Tất cả RS dùng chung mốc chính sách, đồng hồ, phiên bản quy tắc và cơ chế đồng bộ.
- Có quy tắc cho trường hợp `iat` **bị thiếu**, **sai kiểu**, **tương lai** hoặc **bằng đúng mốc**.
- Hệ thống hiểu rõ phạm vi của chính sách: theo Client, theo người dùng, theo tenant hay toàn bộ issuer.

**Không dùng `iat` như cơ chế thu hồi token đơn lẻ mặc định.** Một mốc thời gian phát hành không tự cho biết token nào bị đánh cắp hay đã bị thu hồi. Nếu cần thu hồi chọn lọc, ưu tiên trạng thái token/phiên, phiên bản quyền, denylist hoặc introspection phản ánh thu hồi đúng chính sách.

### 5.4. Giám sát bất thường về đồng hồ và cấu hình

Nếu AS trả `iat` xa trong tương lai so với RS, có thể có:

- Đồng hồ AS/RS không đồng bộ.
- Nhầm **milliseconds** với **seconds**.
- Quy trình chuyển dữ liệu hoặc thư viện thời gian sai.
- Metadata lỗi hoặc token chưa hợp lệ theo chính sách.
- Một request đọc nhầm dữ liệu của issuer/tenant khác.

RS không nên tự sửa một giá trị bất thường theo cách cho phép token. Với hệ thống có quy tắc về tuổi token, nên định nghĩa **ngưỡng lệch đồng hồ cho phép** và cách báo lỗi rõ ràng. Giới hạn dung sai này phải có lý do, không được biến thành cửa sổ dùng token quá hạn hoặc thu hồi kéo dài vô hạn.

## 6. Những điều `iat` không thể chứng minh

**Một `iat` hợp lệ không bảo đảm:**

1. Token **đang active**: AS có thể đã thu hồi token trước thời điểm `exp`.
2. Token **chưa hết hạn**: cần `exp` hoặc chính sách hiệu lực đáng tin cậy.
3. Token **đang được phép dùng**: cần xét `nbf` và các điều kiện AS/RS áp dụng.
4. Token **có scope phù hợp**: `iat` không mang thông tin quyền.
5. Token **đúng audience**: token có thể được cấp cho API khác.
6. Chủ thể **có quyền đối với tài nguyên**: phải kiểm tra chính sách nghiệp vụ.
7. Người dùng **vừa xác thực lại**: `iat` của access token khác với `auth_time`.
8. Token **chưa bị đánh cắp**: kẻ tấn công có thể cầm một Bearer token rất mới và vẫn dùng nó nếu token hợp lệ.
9. Client **thật sự là bên gửi**: Bearer credential có thể bị phát lại; sender-constrained token cần thêm chứng cứ ràng buộc.
10. Một AS **không bao giờ thay đổi quyền**: dữ liệu quyền có thể thay đổi trong vòng đời token theo chính sách.

Trong hệ thống opaque token, AS có thể dùng `iat` cho metadata, nhưng **`active` và các ràng buộc chính sách mới là đầu vào cần thiết** để RS xem xét token.

## 7. Quy trình xử lý tại Resource Server

Một RS an toàn không nên thực hiện `if (iat < now) allow()`. Thay vào đó, `iat` chỉ được dùng **sau khi có introspection response tin cậy** và như **một phép kiểm tra bổ sung**.

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B{"Có đúng credential?"}
    B -->|"Không"| C["401 hoặc lỗi cú pháp phù hợp"]
    B -->|"Có"| D["Introspection / cache còn hạn"]
    D --> E{"Có phản hồi tin cậy?"}
    E -->|"Không"| F["503 hoặc lỗi phụ thuộc<br/>Không cấp quyền"]
    E -->|"Có"| G{"active là Boolean true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng audience, thời hạn?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Cần kiểm tra iat theo policy?"}
    J -->|"Có"| K{"iat hợp lệ và token đủ mới?"}
    K -->|"Không"| L["Từ chối theo policy<br/>Không tự cấp quyền"]
    J -->|"Không"| M["Kiểm tra scope và quyền dữ liệu"]
    K -->|"Có"| M
    M -->|"Không đạt"| N["403 hoặc 404 phù hợp"]
    M -->|"Đạt"| O["Xử lý request"]
~~~

**Không phải RS nào cũng cần giới hạn tuổi token.** Sơ đồ minh họa một API lựa chọn áp dụng policy này; nếu không áp dụng, `iat` có thể dùng thuần túy cho audit hoặc không dùng.

### 7.1. Mã giả có chính sách tuổi token

~~~text
authorizeOrderRead(request):
    token = extractBearerToken(request)
    if token missing:
        return 401 Unauthorized

    try:
        metadata = introspectOrUseValidCache(token, trustedAS, "orders-api")
        requireValidIntrospectionSchema(metadata)
    catch timeout, as_auth_error, invalid_json, dependency_failure:
        return 503 Service Unavailable  // không có xác minh tin cậy

    if metadata.active is not exactly true:
        return 401 invalid_token

    if not matchesTrustedAudience(metadata, "orders-api"):
        return 401 invalid_token

    if metadata.exp exists and nowSeconds() >= metadata.exp:
        return 401 invalid_token

    if metadata.nbf exists and nowSeconds() < metadata.nbf:
        return 401 invalid_token

    // Chính sách bổ sung chỉ áp dụng cho endpoint nhạy cảm.
    if requiresMaxTokenAge(request.endpoint):
        if metadata.iat missing or not integerSeconds(metadata.iat):
            return rejectAccordingToMandatoryMetadataPolicy()

        age = nowSeconds() - metadata.iat
        if age < -allowedClockSkewSeconds:
            return rejectAccordingToTimePolicy()

        if age > maxTokenAgeSeconds:
            return rejectAccordingToTokenAgePolicy()

    if not hasScope(metadata.scope, "orders:read"):
        return 403 insufficient_scope

    if not isAllowedToReadOrder(metadata.sub, request.orderId):
        return 403 Forbidden

    return processRequest()
~~~

Mã là **pseudocode**, không phải API/framework có thể chạy nguyên vẹn. Nó minh họa ba quyết định độc lập:

- **Token validity:** `active` đúng kiểu, trạng thái và ràng buộc thời gian.
- **Token age policy (tùy chọn):** `iat` đạt tuổi tối đa nếu endpoint yêu cầu.
- **Authorization:** audience, scope và quyền dữ liệu được RS thực thi.

**Đặc biệt khi `iat` là metadata bắt buộc**, nếu trường bị thiếu/sai kiểu thì **không cho phép request**. Việc trả HTTP 401, 403 hay lỗi phụ thuộc phải được định nghĩa theo nguyên nhân và hợp đồng API; không biến lỗi JSON do AS trả thành kết luận “Client cố tình dùng token bị thu hồi”.

### 7.2. Không lấy `iat` từ nguồn không tin cậy

RS chỉ nên dùng `iat` từ **AS tin cậy** qua introspection có xác thực và TLS, hoặc từ token đã qua một cơ chế xác minh tương đương. **Không dùng**:

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer opq_example
X-Token-Issued-At: 1700000000
~~~

trong đó `X-Token-Issued-At` được Client tự đặt để quyết định hiệu lực. Kẻ tấn công có thể tự sửa header đó để token trông mới hơn. Nếu gateway chuyển ngữ cảnh đã xác minh xuống RS bằng header nội bộ, kênh gateway–RS phải được bảo vệ và Client không được phép giả mạo các header đó.

## 8. `iat` có liên quan gì đến caching introspection?

**`iat` không phải TTL cache.** Nó chỉ ghi nhận thời điểm phát hành token. TTL cache phải dựa vào **chính sách cache** và **thời hạn token**, không tự tính bằng cách lấy “một thời hạn bất kỳ trừ `iat`”.

Ví dụ một RS có cache introspection:

~~~text
AS phát hành:     10:00:00  -> iat
RS introspect:    10:04:00  -> active: true
RS cache:         10:04:00 tới 10:04:20 (TTL 20 giây)
AS thu hồi token: 10:04:05
RS thấy thu hồi:  khi cache hết hạn và introspect lại
~~~

`iat` của token vẫn là **10:00:00** trong toàn bộ quá trình. RS không cập nhật `iat` mỗi khi đọc cache hoặc mỗi khi introspect lại.

Khi response có `exp`, RS nên giới hạn cache kết quả active sao cho không vượt quá thời hạn token:

~~~text
remaining = max(0, exp - currentTimeSeconds)
cacheTTL = min(configuredMaxTTL, remaining)
~~~

Nếu endpoint có giới hạn tuổi token **maxAge**, giới hạn cache có thể cần chặt hơn:

~~~text
remainingUnderAgePolicy = max(0, (iat + maxAge) - currentTimeSeconds)
cacheTTL = min(configuredMaxTTL, remainingUnderExp, remainingUnderAgePolicy)
~~~

Trong đó `remainingUnderExp` phải được xác định từ `exp` nếu có. Nếu AS **không trả `exp`**, RS phải có cơ chế giới hạn TTL hữu hạn được thỏa thuận; không tự suy ra ngày hết hạn chỉ từ `iat`.

**Cache `active: true` tạo cửa sổ thu hồi chậm:** nếu RS cache 30 giây và AS thu hồi token ngay sau khi RS cache, RS có thể vẫn chấp nhận token cũ gần 30 giây. `iat` không giúp RS tự phát hiện việc AS đã thu hồi token trong thời gian cache còn hạn.

Khóa cache cần xét **AS/issuer, Resource Server, tenant và ngữ cảnh introspection** khi dữ liệu trả về khác nhau giữa các bên hỏi. Không lưu token nguyên văn ở log/metric hoặc cache key có thể lộ ra ngoài.

## 9. `iat` và sự cố đồng bộ đồng hồ

Một hệ thống thực tế có nhiều đồng hồ: AS, RS, API gateway, kho dữ liệu và máy chạy Client. Khi dùng `iat` để đánh giá tuổi token, cần xác định đồng hồ nào đáng tin cậy và dung sai cho sai lệch.

### Tình huống A — AS nhanh hơn RS 20 giây

~~~text
Thời gian thực:  10:00:00
AS clock:        10:00:20
RS clock:        10:00:00
iat do AS cấp:   10:00:20
RS thấy:         iat nằm trong tương lai 20 giây
~~~

Không nên ngay lập tức suy luận token bị giả mạo chỉ vì `iat > now`; có thể do lệch đồng hồ. Nếu chính sách cho phép sai lệch tối đa 30 giây, RS có thể chấp nhận chênh lệch này cho **phép kiểm tra tuổi token**, **sau khi** token đã được AS xác minh và các kiểm tra khác đều đạt.

Tuy nhiên, **dung sai đồng hồ không phải quyền được bỏ qua `active:false`, `exp` hoặc `nbf`**. Với `exp`/`nbf`, cần chính sách kiểm tra thời gian riêng, phù hợp hợp đồng AS và mức rủi ro API.

### Tình huống B — Mili giây bị hiểu thành giây

AS (hoặc lớp chuyển đổi) trả:

~~~json
{"active": true, "iat": 1700000000000}
~~~

RS tưởng đó là seconds, dẫn tới timestamp bất thường. **Không nên tự đoán và chia cho 1.000 để cho phép request** trong một chính sách bảo mật; hãy sửa hợp đồng dữ liệu/tích hợp và kiểm thử lại.

### Tình huống C — Mốc sự cố có độ phân giải tới giây

Giả sử người quản trị muốn thu hồi mọi token được cấp **trước 10:00:00**. Hai token cùng có `iat = 10:00:00` nhưng một token thực tế được cấp **trước** và một token **sau** mốc sự kiện trong cùng giây. So sánh `iat < cutoff` không tách được chúng.

Muốn có quyết định thu hồi chính xác, nên dùng **trạng thái phiên/token hoặc phiên bản bảo mật**, thay vì chỉ so sánh timestamp giây. Nếu chính sách chấp nhận một cửa sổ bất định, cần ghi rõ phạm vi và đo kiểm.

### Tình huống D — Giữ `iat` cũ sau khi cấp token mới

Một hệ thống refresh có thể cấp **access token mới** mà người dùng không cần đăng nhập lại. `iat` của **access token mới** nên phản ánh lúc token mới được phát hành theo hợp đồng; **không được lẫn với thời điểm xác thực người dùng** hoặc thời điểm cấp refresh token ban đầu.

Nếu API cần “người dùng xác thực trong 5 phút gần đây”, dùng `iat` của access token mới sẽ cho kết quả sai. Cần chứng cứ xác thực/step-up chuyên biệt của hệ thống danh tính.

## 10. Phân biệt `iat` trong introspection của opaque token và JWT

Cùng tên **`iat`** có thể xuất hiện ở hai nơi:

1. **JWT access token:** `iat` là một claim tùy chọn nằm trong payload JWT, do issuer đặt. Resource Server có thể đọc claim **sau khi xác minh JWT tin cậy** theo chính sách.
2. **Introspection response:** `iat` là một trường metadata tùy chọn do **AS trả về** khi RS introspect một token, có thể là opaque **hoặc JWT** nếu AS hỗ trợ.

| Tiêu chí | Opaque access token + introspection | JWT access token tự xác minh |
|---|---|---|
| RS lấy `iat` ở đâu? | Từ metadata **AS trả qua introspection** nếu có. | Từ claim JWT **sau khi xác minh chữ ký/issuer** nếu có. |
| Có bắt buộc có `iat`? | Không, RFC 7662 coi là optional. | Không, RFC 7519 coi claim `iat` là optional. |
| RS có nên tin thời gian do Client tự nói? | Không. | Không; chỉ tin claim trong JWT sau khi xác minh và áp dụng chính sách. |
| `iat` tự biết token bị thu hồi không? | Không; dùng `active`/trạng thái AS. | Không; cần cơ chế trạng thái thu hồi ngoài việc xác minh chữ ký và `iat`. |
| Nếu không có `iat`? | Xử lý theo hợp đồng và chính sách RS. | Xử lý theo profile JWT và chính sách RS. |
| Kiểm tra quyền API? | Vẫn cần scope, audience và quyền nghiệp vụ. | Vẫn cần scope, audience và quyền nghiệp vụ. |

**Một JWT có thể có `iat` hợp lệ, `exp` chưa tới nhưng đã bị AS thu hồi.** Nếu RS chỉ xác minh JWT cục bộ mà không có denylist, trạng thái phiên hoặc introspection, nó có thể tiếp tục chấp nhận JWT trước khi hết hạn. **`iat` không phải cơ chế thu hồi.**

Ngược lại, opaque token có `iat` rất mới cũng có thể bị thu hồi ngay sau khi phát hành. RS phải dựa vào `active` từ AS hoặc cơ chế xác minh được thiết kế để từ chối token đã thu hồi.

## 11. Xử lý lỗi và khả năng chịu lỗi liên quan đến `iat`

Để bảo đảm cả an toàn lẫn khả năng vận hành, RS phải **phân biệt thiếu `iat` với lỗi introspection** và **phân biệt lỗi metadata với token inactive**.

| Tình huống | Điều RS biết | Hành vi tham khảo |
|---|---|---|
| **HTTP 200, `active:true`, không có `iat`** | Token được AS xác nhận active; `iat` optional theo chuẩn. | Tiếp tục nếu endpoint **không** yêu cầu iat; nếu yêu cầu, từ chối theo policy đã công bố. |
| **HTTP 200, `active:true`, `iat` hợp lệ** | Có mốc phát hành đáng tin theo phản hồi AS. | Có thể đánh giá tuổi token; vẫn kiểm tra scope/audience/quyền. |
| **HTTP 200, `active:false`** | Token không hoạt động trong ngữ cảnh kiểm tra. | Từ chối token, thường **401 invalid_token**, dù có/không có `iat`. |
| **HTTP 200, `active:true`, `iat` sai kiểu** | Metadata không đúng hợp đồng nếu policy dùng `iat`. | Không cấp quyền bằng `iat` sai; coi là lỗi schema/policy và điều tra. |
| **HTTP 200, thiếu `active`** | Phản hồi sai schema bắt buộc. | **Không cấp quyền**; xử lý lỗi xác minh. |
| **Introspection HTTP 401/403** | Có thể RS xác thực hoặc ủy quyền sai với AS. | Xử lý lỗi cấu hình/phụ thuộc; không tự gọi token inactive. |
| **HTTP 429/5xx, timeout hoặc TLS lỗi** | Không có kết quả mới tin cậy. | Fail closed nếu không có cache còn hạn; có thể trả **503**. |
| **Cache active còn hạn, iat hợp lệ** | Có metadata được xác minh trước đó trong TTL. | Sử dụng theo chính sách; kiểm tra lại tuổi token tại thời điểm request. |
| **Cache hết hạn, AS không khả dụng** | Không còn kết quả active đáng tin. | Không dùng cache vô hạn; trả lỗi phụ thuộc theo chính sách. |

Theo **[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)**, Bearer resource server thường trả **401** khi token không hợp lệ, **403** khi token hợp lệ nhưng thiếu scope và có thể dùng **503** cho sự cố phụ thuộc xác minh. Với một policy tuổi token, cần định nghĩa ý nghĩa và mã lỗi rõ ràng. Không nên trả **401 invalid_token** chỉ vì **AS trả JSON sai kiểu** nếu nguyên nhân thực tế là lỗi tích hợp.

**Bảo vệ log:** không ghi Bearer token, Client secret, credential introspection hoặc toàn bộ HTTP body nhạy cảm. Việc ghi `iat` để thống kê phải đi kèm kiểm soát dữ liệu và quyền riêng tư theo thiết kế của hệ thống.

## 12. Tình huống thực tế: thời điểm phát hành và chính sách API

Giả sử:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Audience:** orders-api.
- **Scope đọc:** orders:read.
- **Token:** opaque Bearer token được AS lưu trạng thái và metadata.
- **Endpoint nhạy cảm:** `POST /orders/{id}/confirm`, yêu cầu token được cấp **không quá 5 phút trước request** ngoài các kiểm tra hiệu lực/quyền bình thường.

AS trả một introspection response minh họa:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shopping-web",
  "scope": "orders:read orders:confirm",
  "aud": ["orders-api"],
  "iat": 1700000000,
  "exp": 1700000600
}
~~~

Ở đây, các mốc thời gian là **dữ liệu lịch sử để tính toán minh họa**; giả sử RS đang đánh giá tại một thời điểm tương ứng trong ví dụ, không phải ngày hiện tại.

| Mốc xét | Tuổi token | Chính sách tối đa 5 phút | Kết quả sau khi kiểm tra active, audience, scope và quyền |
|---|---:|---|---|
| `now=1700000120` | 120 giây | Đạt | Có thể cho phép nếu quyền nghiệp vụ cũng đạt. |
| `now=1700000300` | 300 giây | Đạt tại đúng ngưỡng nếu policy định nghĩa **age <= 300**. | Có thể cho phép theo quy tắc biên đã chọn. |
| `now=1700000360` | 360 giây | Không đạt | Từ chối theo policy tuổi token dù `exp` chưa đến. |
| `now=1700000610` | 610 giây | Không đạt; đồng thời đã qua `exp`. | Không được chấp nhận. |

Đây là **chính sách ví dụ của orders-api**, không phải quyền mới mà OAuth tự động cấp. Muốn kiểm tra người dùng xác thực lại trong vòng 5 phút, cần một nguồn thời gian xác thực đáng tin thay vì `iat` của access token.

### Bộ kiểm thử phải có

| Kiểm thử | Kỳ vọng |
|---|---|
| `active:true`, iat hợp lệ, đủ scope/audience/quyền, tuổi token dưới ngưỡng | Cho phép thao tác. |
| `active:true`, iat hợp lệ, tuổi token vượt ngưỡng | Từ chối theo policy dù token chưa tới exp. |
| `active:true`, iat bị thiếu trên endpoint không yêu cầu iat | Không tự từ chối chỉ vì thiếu trường tùy chọn. |
| `active:true`, iat bị thiếu trên endpoint **bắt buộc** tuổi token | Không cấp quyền; trả lỗi có ngữ nghĩa theo policy. |
| `active:true`, `iat:"1700000000"` dạng chuỗi | Không chấp nhận giá trị này như số nguyên hợp lệ cho policy. |
| `active:true`, iat cao hơn hiện tại trong dung sai đã định nghĩa | Xử lý theo chính sách lệch đồng hồ; không bỏ qua các kiểm tra khác. |
| `active:true`, iat cao hơn hiện tại rất xa | Không cấp quyền theo policy, cảnh báo lỗi đồng hồ/schema. |
| `active:false`, iat cũ hoặc mới | Từ chối token; iat không thay đổi kết luận inactive. |
| `active:true`, iat mới nhưng sai audience | Từ chối do sai audience. |
| `active:true`, iat mới nhưng thiếu scope | Từ chối do thiếu scope, không tự tăng quyền. |
| Introspection timeout, cache đã hết hạn | Không cấp quyền; xử lý lỗi phụ thuộc. |
| Token mới được cấp khi refresh nhưng phiên người dùng rất cũ | Không dùng iat của token mới làm bằng chứng người dùng vừa đăng nhập. |
| AS đã thu hồi token nhưng RS còn cache active trong TTL | Độ trễ nhận biết thu hồi phải nằm trong giới hạn hệ thống chấp nhận; iat không tự phát hiện thu hồi. |
| Đồng hồ RS và AS khác múi giờ hiển thị | Cùng Unix timestamp; không cộng/trừ múi giờ khi tính tuổi token. |

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`iat` là thời điểm cuối cùng RS kiểm tra token.” | `iat` là thời điểm **phát hành token**; không đổi mỗi lần introspect. |
| “Có `iat` thì token chắc chắn còn active.” | Không; token có thể hết hạn, bị thu hồi hoặc không đáp ứng chính sách. |
| “RFC 7662 bắt buộc `iat`.” | Không; chỉ **`active`** là trường bắt buộc trong introspection response. |
| “`iat` = `expires_in`.” | `iat` là **mốc tuyệt đối**; `expires_in` là **thời lượng tương đối** trong token response. |
| “`iat` = thời điểm người dùng đăng nhập.” | Không; thời gian phát hành access token khác **`auth_time`**. |
| “`iat` trong JSON là milliseconds.” | Theo RFC 7662 là timestamp **giây** từ Unix epoch. |
| “JWT có `iat` nên không cần kiểm tra thu hồi.” | `iat` không biểu thị trạng thái thu hồi; cần cơ chế thu hồi riêng. |
| “Token mới phát hành luôn có mọi quyền.” | RS vẫn phải kiểm tra scope, audience và phân quyền dữ liệu. |
| “`iat` trong tương lai chắc chắn là token giả.” | Có thể do lệch đồng hồ/đơn vị sai; cần policy và kiểm tra từ nguồn tin cậy. |
| “Thiếu `iat` thì mọi introspection response sai RFC.” | `iat` optional; chỉ sai hợp đồng nếu hệ thống bắt buộc trường đó. |
| “Cache active có `iat` nghĩa là biết token vừa bị thu hồi.” | Không; cache cũ không tự nhận biết sự kiện thu hồi. |
| “AS bị timeout thì RS có thể tự xem token active vì iat hợp lý.” | Không có xác minh tin cậy thì phải xử lý lỗi an toàn; iat không thay thế active. |

## 14. Câu hỏi tự kiểm tra

1. **`iat`** trong introspection response có ý nghĩa gì và có bắt buộc theo RFC 7662 không?
2. `iat = 1700000000` là giây hay mili giây? Vì sao JavaScript cần nhân 1.000 khi chuyển sang `Date`?
3. AS trả `active:true` với `iat` cách đây 30 phút nhưng `exp` chưa tới. RS có tự kết luận token không hợp lệ được không?
4. Vì sao RS không được dùng `iat` thay cho kiểm tra **audience** hoặc **scope**?
5. Một access token được cấp lúc 09:30 sau khi Client dùng refresh token, còn người dùng đăng nhập lúc 09:00. **`iat`** và **`auth_time`** mô tả hai sự kiện khác nhau thế nào?
6. API yêu cầu token có tuổi tối đa 5 phút. Với `iat=1700000000`, `now=1700000360`, kết luận ra sao nếu `active:true`?
7. AS trả `{"active":true,"iat":"1700000000"}`. Một RS yêu cầu tuổi token bắt buộc nên xử lý kiểu dữ liệu thế nào?
8. Khi RS nhận `{"active":false,"iat":1700000000}`, quyết định về hiệu lực token là gì?
9. Vì sao `iat` không phải tín hiệu cho biết một phiên đã bị thu hồi?
10. Khi AS thu hồi token sau khi RS vừa cache `active:true` trong 30 giây, tại sao `iat` không làm RS từ chối ngay?
11. Trong kiến trúc nhiều vùng, RS cần xử lý lệch đồng hồ và cache như thế nào để kiểm tra tuổi token đúng mà không mở rộng cửa sổ thu hồi trái chính sách?
12. Nếu AS không trả `iat` nhưng một endpoint bắt buộc có quy tắc tuổi token, nhóm tích hợp cần làm rõ điều gì trước khi bật endpoint cho production?

**Ghi nhớ:** **`iat` là mốc phát hành token**, được biểu diễn bằng Unix timestamp tính theo **giây** và **không bắt buộc** trong introspection response theo RFC 7662. Nó hỗ trợ kiểm toán và các chính sách tuổi token **nếu được xác thực và quy định rõ**, nhưng **không chứng minh token còn hoạt động, chưa bị thu hồi, có đúng audience/scope hay được phép truy cập dữ liệu**. Resource Server phải dựa vào **`active`**, thời hạn và các ràng buộc quyền, đồng thời xử lý cache và lỗi AS một cách an toàn.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT), NumericDate và iat](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
