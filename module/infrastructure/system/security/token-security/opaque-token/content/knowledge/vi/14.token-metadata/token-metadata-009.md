# Not-before time trong metadata của opaque access token

> **Chương:** Token metadata  
> **Bài học:** Not-before time  
> **Bối cảnh:** OAuth 2.0 sử dụng opaque access token; Authorization Server (AS) quản lý metadata và trạng thái token, Resource Server (RS) tra cứu hiệu lực bằng introspection.  
> **Mục tiêu:** Hiểu ý nghĩa và cách biểu diễn mốc *not-before*, thiết kế nơi lưu và nguồn cấp metadata, chuyển đổi chính xác sang trường `nbf` theo RFC 7662, xử lý giá trị tùy chọn, tính nhất quán, caching và những rủi ro khi thời gian giữa các thành phần sai lệch.

## 1. Not-before time là metadata gì?

**Not-before time** là mốc thời gian **sớm nhất** mà một access token được phép đem ra sử dụng. Tên trường thường gặp trong mô hình lưu trữ là `not_before` hoặc `not_before_at`; khi đưa vào phản hồi OAuth 2.0 Token Introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), nó có tên **`nbf`**.

Giả sử Authorization Server tạo một opaque token để đọc báo cáo, với lịch:

```text
Thời điểm phát hành:      2030-01-01 10:00:00 UTC
Thời điểm được phép dùng:  2030-01-01 10:05:00 UTC
Thời điểm hết hạn:        2030-01-01 10:30:00 UTC
```

Metadata tương ứng có thể được lưu như sau:

```json
{
  "token_ref": "internal-token-913",
  "client_id": "analytics-client",
  "scope": "reports:read",
  "audience": "https://api.example.com/reports",
  "issued_at": 1893492000,
  "not_before": 1893492300,
  "expires_at": 1893493800,
  "revoked_at": null
}
```

Đây là **bản ghi nội bộ minh họa**, không phải phản hồi introspection nguyên văn. `token_ref` chỉ là ID nội bộ; bearer token thực tế là bí mật khác, thường là chuỗi ngẫu nhiên đủ entropy được liên kết với bản ghi qua khóa tra cứu an toàn.

Tại **10:04:59**, token đã được phát hành nhưng chưa được phép dùng. Tại **10:05:00**, token **có thể** bắt đầu được chấp nhận nếu chưa bị thu hồi và các điều kiện khác thỏa mãn. Tại **10:30:00**, token đã hết hạn.

**Điểm cốt lõi:** not-before chỉ xác định **ranh giới bắt đầu**. Nó không tự nói token còn active, có scope gì, dành cho RS nào hay chủ thể có quyền trên một đối tượng cụ thể.

## 2. Opaque token không cần chứa `nbf` trong chuỗi

Một **opaque reference access token** thường là secret handle khó đoán, chẳng hạn:

```text
Token client nhận:
  access_token = "mQp3T...wE71"       # Chỉ là giá trị minh họa

Authorization Server giữ:
  lookup_key    = HMAC(token)
  not_before_at = 2030-01-01T10:05:00Z
  expires_at    = 2030-01-01T10:30:00Z
  scopes        = ["reports:read"]
  audiences     = ["https://api.example.com/reports"]
```

Client **không** được cắt chuỗi token để suy `nbf`. Resource Server cũng không nên giải mã ký tự ngẫu nhiên để tìm claim thời gian. Thay vào đó, AS là nơi có nguồn trạng thái đáng tin cậy và có thể công bố metadata thông qua introspection.

```mermaid
flowchart LR
    C[OAuth Client]
    AS[Authorization Server]
    S[(Token/Grant Metadata Store)]
    RS[Resource Server]
    C -->|Xin access token| AS
    AS -->|Ghi lookup, not_before, exp, scope| S
    AS -->|Opaque token| C
    C -->|Authorization: Bearer token| RS
    RS -->|Authenticated introspection| AS
    AS -->|Tra metadata| S
    AS -->|active và metadata nếu được phép| RS
```

**Opaque** mô tả cách những bên sử dụng token đối xử với nội dung của nó, còn **not-before** là một thuộc tính cấp quyền theo thời gian. Chúng độc lập về khái niệm: JWT cũng có thể có claim `nbf`, và một opaque token có thể không có mốc not-before riêng.

Đừng nhầm `nbf` với việc bảo vệ bearer token khỏi bị đánh cắp. Một token bị lộ **sau khi đã tới `nbf`** vẫn có thể bị trình lại nếu không có các biện pháp như TTL ngắn, hạn chế scope/audience, thu hồi hoặc ràng buộc người trình (DPoP/mTLS).

## 3. Chuẩn hóa mốc `nbf` trong RFC 7662

[RFC 7662, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) mô tả trường `nbf` trong **introspection response**:

| Thuộc tính | Định nghĩa |
| --- | --- |
| Tên trường | `nbf` |
| Mức bắt buộc | **OPTIONAL** — tùy chọn |
| Kiểu dữ liệu | **Integer timestamp** |
| Đơn vị | **Giây** kể từ 1970-01-01 00:00:00 UTC (Unix time) |
| Ngữ nghĩa | Token không được sử dụng trước thời điểm được chỉ ra |
| Nguồn tin cậy | AS phát hành token và cung cấp metadata cho caller được phép |

Ví dụ JSON khi token đang hoạt động:

```json
{
  "active": true,
  "client_id": "analytics-client",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "nbf": 1893492300,
  "exp": 1893493800
}
```

Trong phản hồi này, `nbf` là **số nguyên JSON**; không phải chuỗi ISO 8601, không phải chuỗi chứa timestamp và không phải milliseconds.

Những ví dụ **sai kiểu hoặc sai đơn vị**:

```json
{"active": true, "nbf": "1893492300"}
```

```json
{"active": true, "nbf": "2030-01-01T10:05:00Z"}
```

```json
{"active": true, "nbf": 1893492300000}
```

Ví dụ cuối có hình dạng milliseconds; không được tự suy “hệ thống chắc định gửi mili giây” rồi âm thầm sửa khi chưa có hợp đồng. Lỗi đơn vị là lỗi tích hợp cần được phát hiện.

**Chỉ trường `active` là bắt buộc trong phản hồi theo RFC 7662.** `nbf`, `exp`, `scope`, `aud`, `iss` và các metadata khác là tùy chọn theo chuẩn. Nếu RS bắt buộc cần `nbf` để kiểm chính sách, đó phải là **hợp đồng chặt hơn giữa AS và RS**, không phải giả định RFC tự yêu cầu mọi token có mốc này.

## 4. Mối quan hệ giữa `iat`, `nbf` và `exp`

Ba metadata thời gian thường xuất hiện cùng nhau, nhưng biểu thị **ba sự kiện khác nhau**:

| Trường | Tên đầy đủ | Ý nghĩa | Điều kiện thời gian điển hình |
| --- | --- | --- | --- |
| `iat` | Issued at | Token được AS cấp lúc nào | Thông tin về tuổi token; không phải quyền bắt đầu |
| **`nbf`** | Not before | Không chấp nhận token **trước** lúc nào | `now >= nbf` |
| `exp` | Expiration time | Không chấp nhận token **từ** lúc nào | `now < exp` |

Với ví dụ 10:00–10:05–10:30:

```text
  10:00                 10:05                          10:30
    |---------------------|------------------------------|
   iat                   nbf                            exp
    |   CHƯA ĐƯỢC DÙNG    |   CÓ THỂ DÙNG NẾU ĐỦ QUYỀN   |
                         [bao gồm nbf, loại trừ exp)
```

Nếu token có cả `nbf` và `exp`, cửa sổ thời gian được phép là:

```text
nbf <= now < exp
```

Cửa sổ đó **bao gồm** đúng giây `nbf`, nhưng **không bao gồm** đúng giây `exp`. Quy tắc này tương ứng với ngữ nghĩa thời gian của [RFC 7519, Sections 4.1.4–4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html), được dùng để giải thích những claim tương ứng.

### `iat` và `nbf` có bắt buộc giống nhau không?

Không. Có ít nhất ba tình huống:

1. **Token hiệu lực ngay:** AS cấp token lúc 10:00, không đặt `nbf` riêng hoặc đặt `nbf=10:00`.
2. **Token có hiệu lực trong tương lai:** AS cấp token lúc 10:00, đặt `nbf=10:05`.
3. **Hệ thống có policy riêng về bắt đầu hiệu lực:** AS có thể cấp token khi một điều kiện đã được xác minh, hoặc gắn thời điểm bắt đầu được policy phê duyệt; không cần suy nó từ `iat`.

Không dùng `iat` để thay thế `nbf`. Một phép kiểm `now >= iat` có thể cho phép token dùng sớm hơn dự định.

### Ràng buộc dữ liệu hữu ích

Khi có cả `nbf` và `exp`, AS nên kiểm:

```text
nbf < exp
```

Nếu `nbf >= exp`, token không có cửa sổ nào có thể dùng được theo các điều kiện thời gian thông thường. Đây là một **quy tắc nhất quán dữ liệu có ích cho hệ thống**, không nên trình bày như schema bắt buộc của mọi implementation OAuth.

## 5. Vì sao hệ thống muốn lưu not-before time?

Not-before thường không xuất hiện trong mọi bài toán. Nó phù hợp khi **thời điểm bắt đầu sử dụng** khác với **thời điểm tạo token**:

| Tình huống | Cách dùng metadata | Lưu ý |
| --- | --- | --- |
| Chuẩn bị trước quyền đọc một báo cáo | Token được tạo trước, `nbf` đặt theo giờ bắt đầu kỳ báo cáo | Không tự cấp thêm quyền khi tới giờ; scope/audience vẫn giữ nguyên |
| Cấp quyền truy cập cho đối tác theo lịch | AS phê duyệt token nhưng khóa thời điểm sử dụng trước giờ hợp đồng | Cần đồng bộ đồng hồ và xác định múi giờ của lịch |
| Kích hoạt một chiến dịch | Access token cho API chiến dịch chỉ active từ thời điểm mở | Negative-cache `active: false` có thể làm chậm lần dùng đầu |
| Chuyển đổi hạ tầng có ngày hiệu lực | Token được cấp với mốc sử dụng rõ ràng tại hệ thống mới | Cần đảm bảo AS/RS nhất quán cấu hình issuer/audience |
| Khóa hành động trước một sự kiện đã xác nhận | AS hoặc policy yêu cầu mốc thời gian mới đạt thì token được dùng | Nếu điều kiện không chỉ là thời gian, vẫn phải kiểm state/event riêng |

Không nên dùng `nbf` như một **scheduler thực hiện công việc**: đạt mốc `nbf` không tự gọi API, phát webhook hoặc cấp scope mới. Nó chỉ tham gia quyết định **có được chấp nhận token ở thời điểm đó không**.

Đối với các thao tác rủi ro cao, một mốc thời gian cũng không thay thế bước phê duyệt nghiệp vụ, xác thực lại hoặc kiểm quyền đối tượng tại RS.

## 6. Ai được chọn giá trị not-before?

Authorization Server phải kiểm soát metadata có ý nghĩa bảo mật. Có thể có nhiều nguồn đề xuất mốc bắt đầu:

- **Chính sách AS:** ví dụ một client chỉ được truy cập API báo cáo từ ngày triển khai.
- **Grant được phê duyệt:** thời điểm bắt đầu của quyền mà resource owner hoặc quản trị viên chấp nhận.
- **Yêu cầu nghiệp vụ đã xác thực:** ví dụ hợp đồng đối tác có `valid_from` đã được phê duyệt.
- **Client gửi yêu cầu lịch dùng:** nếu hệ thống cho phép tham số mở rộng, AS phải **kiểm tra và giới hạn** đề xuất này trước khi ghi vào token.

Không nên để một client tự khai `nbf=0` hoặc `nbf=now` để bỏ qua lịch kích hoạt do AS quyết định. Tương tự, Resource Server không được tin `X-Token-Not-Before` hoặc một tham số request từ phía client như nguồn quyền.

Một quy trình minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant P as Grant/Policy Service
    participant S as Token Metadata Store

    C->>AS: Xin access token theo grant hợp lệ
    AS->>P: Kiểm client/grant và lịch bắt đầu
    P-->>AS: Approved scope, audience, valid_from
    AS->>AS: Quy đổi valid_from thành UTC và giây Unix
    AS->>AS: Kiểm not_before < expires_at
    AS->>AS: Sinh opaque secret đủ entropy
    AS->>S: Ghi token + not_before + expiry (atomic)
    S-->>AS: Commit thành công
    AS-->>C: access_token và response OAuth hợp lệ
```

**Ghi token trước khi trả token** là điều quan trọng với reference token. Nếu việc ghi `not_before` thất bại nhưng AS vẫn trả chuỗi secret, RS có thể nhận một token không tra cứu được hoặc bị xử lý sai thời gian.

## 7. Thiết kế schema lưu not-before an toàn

Tên cột và công nghệ lưu trữ không bị RFC 7662 bắt buộc. Một hệ thống có thể chọn **Unix integer seconds** hoặc kiểu timestamp có múi giờ, miễn việc chuyển đổi và tính hiệu lực là nhất quán.

### Phương án A: lưu số nguyên giây Unix

```text
token_lookup_key:  "hmac-key..."
issued_at:         1893492000
not_before:        1893492300
expires_at:        1893493800
revoked_at:        null
```

Ưu điểm là khớp trực tiếp với kiểu `nbf` trong introspection và dễ so sánh. Nhược điểm là hệ thống cần các helper định dạng thời gian khi audit, yêu cầu chặt về đơn vị và dễ bị lỗi nếu có bên khác gửi milliseconds.

### Phương án B: lưu timestamp với múi giờ

Ví dụ PostgreSQL:

```sql
CREATE TABLE access_tokens (
  token_lookup_key TEXT PRIMARY KEY,
  client_id        TEXT NOT NULL,
  issued_at        TIMESTAMPTZ NOT NULL,
  not_before_at    TIMESTAMPTZ NULL,
  expires_at       TIMESTAMPTZ NOT NULL,
  revoked_at       TIMESTAMPTZ NULL,
  CHECK (expires_at > issued_at),
  CHECK (not_before_at IS NULL OR not_before_at < expires_at)
);
```

Các constraint chỉ minh họa **quy tắc dữ liệu của một sản phẩm**. Database có thể có thêm grant, subject, audience, scope, tenant, sender binding và audit fields. `TIMESTAMPTZ` biểu diễn một mốc thời gian tuyệt đối; nó không có nghĩa AS được bỏ qua chính sách chuyển đổi múi giờ tại biên API.

Khi trả introspection, AS phải chuyển `not_before_at` thành **integer Unix seconds**. Nếu timestamp lưu với phần thập phân của giây, nên có chính sách làm tròn rõ ràng và chuẩn hóa độ chính xác ngay tại lúc phát hành để không vô tình **làm sớm hơn mốc cấp quyền**. Một phương án đơn giản là thống nhất ngay từ đầu mọi mốc token ở độ chính xác **một giây**.

Ví dụ truy vấn PostgreSQL để chuyển một timestamp đã chuẩn hóa thành giây:

```sql
SELECT
  FLOOR(EXTRACT(EPOCH FROM not_before_at))::BIGINT AS nbf
FROM access_tokens
WHERE token_lookup_key = :lookup_key;
```

Nếu AS chấp nhận thời điểm có phần lẻ giây mà cần **không kích hoạt sớm**, phải quy định rõ làm tròn phù hợp thay vì mặc định dùng `FLOOR` cho mọi trường hợp. Ví dụ mốc `10:05:00.900` mà bị floor về `10:05:00` sẽ mở sớm 0,9 giây. Tốt nhất là validate/canonicalize dữ liệu đầu vào theo độ chính xác mà hệ thống cam kết.

### Không lưu ngày giờ “không có múi giờ”

Một chuỗi như `2030-01-01 10:05` **không nói rõ đó là 10:05 UTC hay 10:05 theo giờ địa phương**. Nếu cùng một giá trị được diễn giải ở hai vùng khác nhau, token có thể được sử dụng trước hoặc sau dự kiến nhiều giờ.

Lưu **instant tuyệt đối**, và nếu cần bảo toàn ý định lịch của người dùng, lưu thêm *timezone identifier* ở bản ghi lịch nghiệp vụ (ví dụ `Asia/Ho_Chi_Minh`) để có thể kiểm toán/chuyển đổi chính xác. Không dùng timezone thay cho Unix timestamp trong phản hồi `nbf`.

## 8. Múi giờ, DST và những thời điểm mơ hồ

Giả sử một lịch đối tác bắt đầu lúc **17:05 ngày 01/01/2030 theo giờ Việt Nam (UTC+07:00)**. Đó chính là **10:05 UTC** cùng ngày, tương ứng:

```text
Local schedule: 2030-01-01T17:05:00+07:00
UTC instant:    2030-01-01T10:05:00Z
Unix seconds:   1893492300
```

Khi AS tính `nbf`, hệ thống nên:

1. Nhận thời điểm với offset hoặc timezone đã được quy định trong hợp đồng.
2. Giải quyết các tình huống giờ địa phương mơ hồ/không tồn tại ở vùng có **daylight saving time (DST)**.
3. Chuyển về một instant UTC được phê duyệt.
4. Chuẩn hóa độ chính xác giây và lưu dữ liệu.
5. Trả đúng **integer Unix seconds** trong introspection nếu trường `nbf` được công bố.

Đừng dùng `getHours()`, timezone của máy triển khai hoặc timezone của trình duyệt người dùng để quyết định hiệu lực token. Một AS triển khai ở Singapore, Frankfurt và Việt Nam phải cho cùng kết quả thời gian khi nguồn trạng thái và đồng hồ được đồng bộ.

### Đừng nhầm “ngày bắt đầu” với “thời điểm bắt đầu”

Nếu policy chỉ ghi “bắt đầu ngày 01/01/2030”, chưa đủ để tạo `nbf` chính xác khi khách hàng hoạt động ở nhiều timezone. Cần quy định bắt đầu theo UTC hay timezone nghiệp vụ nào, và mốc 00:00 đó được tính ra sao.

## 9. Metadata tùy chọn: thiếu, null và kiểu sai

Trong RFC 7662, `nbf` là **OPTIONAL**, tức AS có thể **không đưa trường này vào response**, ví dụ:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"]
}
```

Không thể kết luận response trên sai RFC chỉ vì không có `nbf`.

Cần phân biệt các trường hợp sau:

| Dữ liệu nhận được | Ý nghĩa | Cách xử lý phù hợp |
| --- | --- | --- |
| Không có khóa `nbf` | AS không cung cấp mốc này trong response | Theo hợp đồng: có thể dựa vào `active`, hoặc fail closed nếu RS yêu cầu bắt buộc |
| `"nbf": 1893492300` | Giá trị integer giây Unix đúng dạng | Có thể kiểm thời gian sau khi xác thực nguồn response |
| `"nbf": null` | Khóa có mặt nhưng giá trị không phải integer | Không tự coi là “vắng mặt hợp lệ”; xử lý lỗi schema/hợp đồng |
| `"nbf": "1893492300"` | Chuỗi, không phải integer | Không tự ép kiểu để cho phép |
| `"nbf": 1893492300.5` | Số thực, không đúng kiểu integer của RFC 7662 | Từ chối theo hợp đồng |
| `"nbf": 1893492300000` | Trông như milliseconds | Không tự chia cho 1000 theo phỏng đoán |
| `"nbf": []` | Kiểu JSON sai | Không dùng cho kiểm quyền |

**Trong database**, `not_before_at = NULL` có thể là cách biểu diễn hợp lệ của **“không có mốc not-before riêng”**. **Trong phản hồi introspection**, nếu không có mốc, AS nên **bỏ hẳn thuộc tính `nbf`**, chứ không gửi `nbf: null`.

Quyết định xử lý khi thiếu `nbf` phải thống nhất:

- **AS đảm nhiệm mọi điều kiện kích hoạt:** RS chấp nhận việc `nbf` vắng mặt, nhưng vẫn kiểm `active`, các metadata bắt buộc khác và quyền nghiệp vụ.
- **RS phải kiểm not-before cục bộ:** AS phải cam kết cung cấp `nbf` cho nhóm token/endpoint đó; nếu thiếu, RS không được đoán giá trị.

Đừng tự suy `nbf` từ `iat`, `exp`, `client_id`, tên scope hoặc tiền tố của opaque token.

## 10. AS xây dựng response introspection từ metadata như thế nào?

Khi RS hỏi AS, AS kiểm token, trạng thái grant/client, thời hạn, khả năng sử dụng và quyền bên gọi introspection. Với token chưa tới mốc `nbf`, AS thường trả **`active: false`**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant TS as Token Metadata Store

    C->>RS: Bearer opaque token trước nbf
    RS->>AS: POST /introspect (RS xác thực)
    AS->>TS: Tra trạng thái và not_before
    TS-->>AS: Tồn tại, nbf ở tương lai
    AS-->>RS: HTTP 200, {"active":false}
    RS-->>C: 401 invalid_token
    Note over C,AS: Đã đến mốc nbf, token chưa bị thu hồi và chưa hết hạn
    C->>RS: Gửi lại token theo luồng được phép
    RS->>AS: POST /introspect
    AS->>TS: Tra trạng thái mới
    TS-->>AS: Đã đạt nbf
    AS-->>RS: active=true, nbf, exp, scope, aud...
    RS->>RS: Kiểm thời gian, audience, scope và ACL
    RS-->>C: Kết quả theo quyền thực tế
```

RFC 7662 định nghĩa `active` là boolean bắt buộc. Nó có thể là `false` do token không tồn tại, bị thu hồi, hết hạn, chưa được sử dụng hoặc caller không được AS cho phép biết trạng thái. **AS không nên gửi metadata chi tiết về token không hoạt động.**

Phản hồi khi chưa thể sử dụng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Phản hồi sau khi đã đạt mốc, nếu các điều kiện khác hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "analytics-client",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "nbf": 1893492300,
  "exp": 1893493800
}
```

**HTTP 200 của introspection không có nghĩa token hợp lệ.** RS phải đọc trường `active` đúng kiểu boolean và áp dụng đầy đủ các điều kiện bảo vệ. Nếu AS không thể đọc token/grant store vì lỗi mạng, đó là **lỗi hạ tầng**, không phải cơ sở để trả `active: true`.

## 11. Pseudocode phía Authorization Server: lưu và công bố `nbf`

Ví dụ JavaScript sau minh họa cách AS chuẩn hóa metadata trước khi cấp reference token. Các hàm `verifyGrant`, `approvedScopes`, `approvedAudience`, `schedulePolicy`, `tokenStore` và `hmacLookup` là thành phần giả định; triển khai thực tế phải xử lý xác thực client, giao thức grant và bảo mật endpoint đầy đủ.

```javascript
import { randomBytes } from "node:crypto";

async function issueOpaqueToken(request, deps) {
  const client = await deps.authenticateClient(request);
  const grant = await deps.verifyGrant(request, client);
  const scopes = await deps.approvedScopes(client, grant, request.scope);
  const audience = await deps.approvedAudience(client, grant, request.resource);

  const now = Math.floor(Date.now() / 1000);
  const expiresAt = now + 1800; // 30 phút, chỉ là ví dụ.
  const plannedStart = await deps.schedulePolicy(client, grant);

  // plannedStart trả null hoặc integer Unix seconds đã được phê duyệt.
  if (plannedStart !== null && !Number.isSafeInteger(plannedStart)) {
    throw new Error("Invalid not-before metadata");
  }
  if (plannedStart !== null && plannedStart >= expiresAt) {
    throw new Error("No usable token interval");
  }

  const rawToken = randomBytes(32).toString("base64url");
  const lookupKey = deps.hmacLookup(rawToken);

  await deps.tokenStore.insertUnique({
    lookupKey,
    clientId: client.id,
    grantId: grant.id,
    subjectId: grant.subjectId ?? null,
    scopes,
    audiences: [audience],
    issuedAt: now,
    notBefore: plannedStart,
    expiresAt,
    revokedAt: null
  });

  // Không tiết lộ secret trước khi trạng thái được lưu thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: expiresAt - now,
    scope: scopes.join(" ")
  };
}
```

**Chú ý:** `expires_in` trong response token endpoint thể hiện thời gian sống còn lại tính từ lúc phản hồi theo hợp đồng OAuth, **không nhất thiết là tổng thời gian có thể sử dụng** nếu `nbf` ở tương lai. Trong ví dụ, token phát hành lúc 10:00, bắt đầu dùng 10:05, hết hạn 10:30: TTL từ lúc cấp là 30 phút nhưng cửa sổ sử dụng tối đa chỉ 25 phút.

OAuth token endpoint theo RFC 6749 **không mặc nhiên có trường chuẩn `nbf` trong token response**. Nếu client cần lịch bắt đầu sử dụng, cần một hợp đồng mở rộng hoặc kênh lịch nghiệp vụ riêng đã được xác thực. Không nên để client phụ thuộc vào việc parse opaque token hay suy mốc từ `expires_in`.

### Biểu diễn metadata trong introspection

```javascript
function buildActiveIntrospection(record, issuer) {
  // Chỉ gọi sau khi AS đã xác minh token đang active
  // và caller được phép xem metadata.
  const result = {
    active: true,
    client_id: record.clientId,
    scope: record.scopes.join(" "),
    aud: record.audiences,
    iss: issuer,
    exp: record.expiresAt
  };

  if (record.notBefore !== null) {
    result.nbf = record.notBefore;
  }

  return result;
}
```

**Không** gọi hàm xây response active khi AS đã biết token bị thu hồi, hết hạn hoặc chưa đạt `nbf`. Với token inactive, trả `{"active": false}` và không đính kèm `nbf`, `sub`, `client_id` hay metadata nhạy cảm. Các hàm minh họa cũng chưa bao gồm validation loại token, credential introspection, giới hạn dữ liệu theo RS hoặc sender binding.

## 12. RS diễn giải not-before metadata như thế nào?

RS thường nhận opaque token qua:

```http
GET /reports/summary HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Sau đó RS gọi endpoint introspection của AS bằng **credential riêng**:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Nếu `active: false`, RS từ chối; không dùng `nbf` mà tự đoán token có thể sắp hợp lệ. Nếu `active: true` và `nbf` có mặt, RS có thể kiểm lại mốc thời gian trong policy của mình, đồng thời kiểm các metadata bắt buộc còn lại.

Một bộ điều kiện ví dụ:

```text
active === true
AND trusted_issuer
AND expected_audience IN token_audiences
AND (nbf không có OR now >= nbf)
AND now < exp
AND required_scope IN token_scopes
AND subject_or_client_allowed_for_resource
```

Đây là mô hình triển khai cho **một API có hợp đồng metadata đầy đủ**, không có nghĩa RFC 7662 bắt buộc mọi AS trả `aud`, `exp`, `scope` hoặc `iss` trong mọi response.

### Đoạn mã kiểm schema và ranh giới

```javascript
function checkTokenStart(introspection, nowSeconds) {
  if (!introspection || introspection.active !== true) {
    return { usable: false, reason: "inactive_token" };
  }

  const hasNbf = Object.prototype.hasOwnProperty.call(introspection, "nbf");

  if (hasNbf && !Number.isSafeInteger(introspection.nbf)) {
    return { usable: false, reason: "invalid_introspection_schema" };
  }

  if (hasNbf && nowSeconds < introspection.nbf) {
    return { usable: false, reason: "not_yet_valid" };
  }

  return { usable: true };
}

const nowSeconds = Math.floor(Date.now() / 1000);
// Trường hợp này chỉ kiểm điều kiện not-before.
// Kiểm issuer, audience, expiry, scope và ACL phải diễn ra riêng.
```

Tại **đúng `now === nbf`**, kiểm not-before đạt. Nhưng việc này **không cấp quyền** nếu token hết hạn, sai audience hay không có quyền nghiệp vụ.

Nếu chính sách AS trả `active: false` trước `nbf`, RS không được dùng clock-skew leeway để **biến `active: false` thành `true`**. Đây là dữ kiện xác minh từ AS, không phải một claim thời gian có thể tùy ý nới lỏng.

## 13. Clock skew và độ chính xác thời gian

**Clock skew** là sai lệch giữa các đồng hồ AS, RS, gateway và token store. Trường `nbf` đặc biệt nhạy ở thời điểm token vừa bắt đầu được dùng.

```text
Thời gian thực tế: 10:05:00
AS clock:           10:05:00
RS clock:           10:04:58   (chậm 2 giây)
not_before:         10:05:00
```

AS có thể vừa trả `active: true`, trong khi RS kiểm `now < nbf` và từ chối thêm hai giây. Ngược lại, nếu RS chạy nhanh và một hệ thống thiếu kiểm `nbf` ở AS, RS có thể chấp nhận token **trước** mốc thực tế.

[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5) cho phép một lượng leeway nhỏ khi xử lý JWT `nbf` nhằm bù clock skew. Với hệ thống introspection, mức leeway **nếu có** phải được quy định ở policy AS–RS; nó không phải quyền mặc định cho phép mở sớm.

| Policy | Điều kiện kiểm `nbf` | Đánh đổi |
| --- | --- | --- |
| Nghiêm ngặt | `now >= nbf` | Không cố ý chấp nhận sớm; có thể từ chối thêm một ít khi RS chậm |
| Leeway `L` giây | `now + L >= nbf` | Giảm false negative nhưng có thể cho phép sớm tới `L` giây theo đồng hồ RS |
| Mốc kích hoạt bắt buộc chính xác | AS kiểm trạng thái đáng tin cậy và toàn hệ thống kiểm theo mô hình nhất quán | Cần thiết kế thời gian, hạ tầng và chính sách lỗi chặt chẽ |

**Ưu tiên:** dùng UTC, đồng bộ đồng hồ, giám sát drift và lựa chọn leeway nhỏ theo threat model. Với quyền “không được mở trước giờ”, `L=0` hoặc một cơ chế kích hoạt trạng thái tập trung thường phù hợp hơn. Đừng dùng leeway nhiều phút để che lỗi đồng bộ giờ.

### Độ chính xác giây

Trong JavaScript, `Date.now()` trả milliseconds:

```javascript
const nowMilliseconds = Date.now();
const nowSeconds = Math.floor(nowMilliseconds / 1000);

// nbf trong RFC 7662 là integer giây.
const nbf = 1893492300;
const correct = nowSeconds >= nbf;

// SAI: milliseconds luôn lớn hơn rất nhiều so với nbf giây.
const wrong = nowMilliseconds >= nbf;
```

Nếu hệ thống lưu timestamp độ chính xác milliseconds, cần chuyển đổi có chủ đích trước khi tính và công bố `nbf`. Không sửa bằng cách so sánh lẫn lộn hai đơn vị.

## 14. Caching: metadata `nbf` ảnh hưởng độ mới ra sao?

Introspection có thể tốn round trip nên RS thường cache kết quả. Với not-before, cần xét cả **cache trạng thái chưa hoạt động** và **cache trạng thái đã hoạt động**.

### 14.1. Cache `active: false` trước lúc kích hoạt

```text
10:04:55  RS introspect token: active=false do chưa tới nbf.
          RS cache inactive 30 giây.
10:05:00  AS có thể xem token active.
10:05:05  RS vẫn dùng cache active=false -> từ chối.
10:05:25  Cache inactive hết TTL; RS hỏi AS và thấy trạng thái mới.
```

Đây là một **false negative**: token đã đến giờ nhưng vẫn bị từ chối ở RS vì dữ liệu cũ. AS thường **không trả `nbf` trong response `active: false`**, vì việc tiết lộ metadata của token inactive có thể gây rủi ro. Vì thế RS không thể dựa trên response inactive chuẩn để tính chính xác lúc nên hết cache.

Nếu hệ thống cần token sử dụng ngay gần mốc kích hoạt, cân nhắc **không cache inactive** hoặc đặt TTL rất ngắn, có rate limit để chống dò token và làm rõ chi phí introspection.

### 14.2. Cache `active: true` sau lúc kích hoạt

Khi `active: true` và đã có `nbf`, RS có thể cache metadata theo policy. Tuy nhiên các kiểm tra thời gian vẫn cần thực hiện tại **mỗi request**. Không chuyển một response thành `authorized=true` bất biến và bỏ qua `exp`, audience, scope hoặc quyền đối tượng.

Nếu AS bị lỗi nhưng RS có cache còn hạn và chính sách cho phép sử dụng, nó có thể dùng dữ liệu cũ trong giới hạn đã cam kết. Không kéo dài cache hết hạn chỉ vì AS tạm ngừng hoạt động.

### 14.3. Cache và revocation

Not-before quy định **lúc bắt đầu được sử dụng**, còn revocation có thể chấm dứt quyền **trước expiry**. Sau khi AS thu hồi token, cache `active: true` ở RS vẫn có thể còn hiệu lực đến khi hết TTL hoặc nhận được sự kiện invalidation đáng tin cậy.

Một TTL giới hạn bởi expiry:

```text
ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Không để TTL vượt `exp`; đồng thời phải tính cửa sổ revocation cho phép. Nếu token có `nbf` ở tương lai nhưng AS vẫn trả `active: true`, RS cần **từ chối** theo kiểm `nbf` và giám sát sự không nhất quán, không lợi dụng cache để hợp thức hóa token dùng sớm.

## 15. Có được sửa `not_before` của một token đã cấp không?

Về mặt database, metadata có thể sửa được; nhưng về mặt bảo mật, **đổi thời điểm bắt đầu của cùng bearer token** làm thay đổi quyền sử dụng một credential đã phát hành. Vì vậy nên xem đây là một **thay đổi chính sách cấp quyền**, không phải cập nhật trường tùy tiện.

Hai kiểu thay đổi có tác động khác nhau:

- **Đẩy `nbf` muộn hơn:** token từng được chấp nhận có thể trở nên chưa hợp lệ theo policy mới; những RS đang cache `active: true` có thể chưa nhìn thấy thay đổi.
- **Kéo `nbf` sớm hơn:** token vốn pending có thể được sử dụng trước mốc đã công bố ban đầu. Việc này có thể phá vỡ yêu cầu phê duyệt hoặc lịch hợp đồng.

Nếu cần đổi lịch nghiêm ngặt, một thiết kế thường dễ kiểm chứng hơn là **thu hồi token cũ và phát hành token mới** theo mốc được phê duyệt. Nếu sản phẩm buộc hỗ trợ chỉnh `not_before` tại chỗ, cần:

1. Xác thực/phân quyền người hoặc dịch vụ được phép đổi.
2. Dùng transaction/version để chống cập nhật cạnh tranh.
3. Ghi audit giá trị trước/sau và nguyên nhân (không log bearer token).
4. Invalidate cache AS/RS phù hợp, có giới hạn độ trễ.
5. Không tự làm token revoked/expired trở lại active chỉ bằng sửa timestamp.

Điều chỉnh `nbf` không tự tăng scope hay audience. Nếu quyền nghiệp vụ thay đổi, đó là một quyết định khác cần được kiểm soát riêng.

## 16. Tính nhất quán đa vùng và điểm lỗi chung

Hệ thống phân tán có thể có AS replica ở nhiều vùng, token store đọc qua replica và hàng trăm RS. Dù tất cả cùng đọc một `nbf`, quyết định active có thể khác vì:

- AS replica có **đồng hồ sai lệch**.
- Một bản sao token metadata chưa nhận thay đổi `not_before` hoặc revocation.
- Cache nội bộ AS hoặc RS còn giữ `active` cũ.
- Gateway đã kiểm token, nhưng backend áp policy khác.
- Một RS dùng nhầm milliseconds thay cho seconds.
- Một RS không yêu cầu `nbf`, RS khác lại đòi trường bắt buộc.

```mermaid
flowchart TB
    POLICY[Approved Not-before Policy]
    STORE[(Token Metadata Source)]
    POLICY --> STORE
    STORE --> AS1[AS Replica A]
    STORE --> AS2[AS Replica B]
    AS1 --> RS1[Orders API / Cache]
    AS2 --> RS2[Reports API / Cache]
    RS1 --> DEC1[Request decision]
    RS2 --> DEC2[Request decision]
```

Để các RS không tạo ra kết quả bất ngờ:

- Chuẩn hóa `nbf` ở nguồn dữ liệu theo integer Unix seconds hoặc instant UTC.
- Dùng schema/hợp đồng introspection thống nhất.
- Đồng bộ đồng hồ và giám sát sự lệch giờ giữa các node.
- Đo replication lag, cache TTL và thời gian thay đổi trạng thái truyền tới RS.
- Xác định tính nhất quán cần thiết với các API nhạy cảm; thao tác quan trọng có thể cần xác minh trạng thái mới hơn thay vì cache dài.
- Không trộn lỗi database/AS với trạng thái `active: false` đã xác minh; không fail open khi thiếu dữ kiện.

Một cam kết “token không được sử dụng **trước** 10:05:00 UTC” cần xét cả **nguồn đồng hồ**, **mức dung sai**, **nơi kiểm policy** và **các request đã được phê duyệt trước thời điểm thay đổi**, không chỉ giá trị một cột database.

## 17. Các lỗi thiết kế not-before metadata thường gặp

| Lỗi | Hậu quả | Giải pháp |
| --- | --- | --- |
| Gửi `nbf` dưới dạng string hoặc milliseconds | RS kiểm thời gian sai, có thể cho phép sớm | Chuẩn hóa integer seconds, validate schema |
| Lấy ngày giờ không có timezone làm `nbf` | AS ở các vùng hiểu thời điểm khác nhau | Dùng UTC instant, lưu timezone nghiệp vụ riêng nếu cần |
| Tự lấy `iat` thay `nbf` | Token bị mở ngay khi phát hành | Tách metadata cấp token và mốc bắt đầu |
| Dùng `now > nbf` thay vì `now >= nbf` | Từ chối sai đúng tại giây kích hoạt | Kiểm biên theo ngữ nghĩa chuẩn |
| Dùng `Date.now()` so trực tiếp với `nbf` | Trộn mili giây và giây, có thể chấp nhận token sớm | Đổi `Date.now()` sang seconds |
| Gửi `nbf: null` trong introspection | Vi phạm kiểu integer khi trường có mặt | Bỏ thuộc tính `nbf` nếu không được đặt |
| Coi thiếu `nbf` luôn là lỗi RFC | Từ chối token hợp lệ không cần mốc riêng | Phân biệt RFC OPTIONAL và hợp đồng RS riêng |
| Tin trường not-before từ client/gateway không xác thực | Client có thể tự điều chỉnh lúc được phép dùng | Dùng metadata đã xác thực từ AS |
| AS trả `active: true` trước mốc `nbf` | Một số RS có thể chấp nhận token sớm | AS áp dụng điều kiện thời gian khi tính active |
| Cache `active: false` quá lâu | Token đã tới giờ vẫn bị từ chối | Negative cache TTL ngắn hoặc không cache |
| Xem `nbf` thay thế thu hồi | Token sau `nbf` có thể vẫn bị lộ hoặc bị khóa | Kiểm revoked/grant/exp và các policy khác |
| Sửa `not_before` trực tiếp, không audit/invalidate | Các AS/RS bất đồng về thời điểm hiệu lực | Transaction, version, audit, invalidation hoặc reissue |

Lỗi nào cũng cần được thử với request thật qua AS–RS, không chỉ kiểm một hàm so sánh thời gian cục bộ.

## 18. Kịch bản thực tế: đối tác đọc báo cáo theo lịch

Giả sử một nhà cung cấp mở quyền báo cáo cho đối tác:

```text
Issuer:              https://auth.example.com
Resource audience:   https://api.example.com/reports
Client:              partner-analytics
Scope:               reports:read
Cấp token:           2030-01-01 10:00 UTC
Bắt đầu sử dụng:     2030-01-01 10:05 UTC
Hết hạn:             2030-01-01 10:30 UTC
Token:               opaque reference bearer token
```

AS lưu:

```json
{
  "client_id": "partner-analytics",
  "scopes": ["reports:read"],
  "audiences": ["https://api.example.com/reports"],
  "issued_at": 1893492000,
  "not_before": 1893492300,
  "expires_at": 1893493800,
  "revoked_at": null
}
```

Kết quả qua các thời điểm:

| Thời điểm UTC | Tình trạng metadata và state | Kết quả mong đợi tại RS |
| --- | --- | --- |
| 10:00 | Token đã cấp; `nbf` ở tương lai | `401 invalid_token` nếu client gọi sớm |
| 10:04:59 | Chưa đạt `nbf` | Từ chối |
| **10:05:00** | Đạt đúng `nbf` | Có thể được sử dụng sau đủ các kiểm tra |
| 10:10 | `nbf` đã đạt, token chưa revoked | Có thể chấp nhận nếu đúng audience/scope/quyền |
| 10:15, AS thu hồi token | `revoked_at` được ghi | RS phải từ chối khi nhận trạng thái mới; cache có thể gây trễ |
| **10:30:00** | Đã tới `exp` | Từ chối ngay cả khi bearer secret vẫn còn ở client |
| AS outage trước 10:05 | Không có kết quả introspection tin cậy | Fail closed; không cho dùng sớm để tránh gián đoạn |

### Những câu hỏi phải chốt trong thiết kế

- Đối tác có cần biết trước 10:05 không? Nếu có, **lịch hiệu lực** nên được công bố qua giao diện quản lý có quyền, không dựa vào `active: false` để rò metadata token.
- Nếu đối tác gọi lại đúng 10:05, cache inactive có làm họ bị từ chối thêm 30 giây không?
- Nếu `nbf` chuyển từ 10:05 sang 10:10, có nên thu hồi và cấp token mới thay vì sửa bản ghi tại chỗ?
- AS và RS ở những vùng nào, đồng hồ và replica lag được giám sát ra sao?
- Khi token đến giờ, scope `reports:read` có đủ cho báo cáo cụ thể và tenant được yêu cầu không?

Những câu hỏi này giúp biến một timestamp thành **hợp đồng hành vi có thể kiểm thử**.

## 19. Ma trận kiểm thử metadata not-before

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Token không cần mốc bắt đầu riêng | AS có thể bỏ `nbf`; RS theo hợp đồng |
| Token có `not_before` ở tương lai | AS không trả `active: true` trước thời điểm sử dụng |
| `now = nbf - 1` | Không đạt điều kiện not-before nếu leeway bằng 0 |
| **`now = nbf`** | Đạt điều kiện not-before, vẫn phải kiểm các điều kiện khác |
| `now = nbf + 1` | Đạt điều kiện not-before |
| `now = exp - 1` | Chưa hết hạn nếu mọi điều kiện còn hợp lệ |
| **`now = exp`** | Hết hạn |
| `nbf >= exp` tại bước phát hành | AS phát hiện cấu hình không có cửa sổ sử dụng |
| `nbf` dạng string, null, số thực hoặc mảng | RS từ chối schema sai nếu field được trả |
| `nbf` bị gửi nhầm milliseconds | Phát hiện lỗi hợp đồng, không âm thầm sửa |
| `nbf` không có, endpoint bắt buộc cần | Fail closed; báo lỗi AS–RS contract |
| `nbf` không có, endpoint không cần | Tiếp tục theo `active` và các điều kiện khác |
| AS trả `active: false` do chưa tới giờ | RS không suy ra `nbf` hoặc tiết lộ lịch token |
| AS trả `active: true` kèm `nbf` ở tương lai | RS từ chối và giám sát bất đồng |
| RS lệch đồng hồ ±2 giây | Theo đúng leeway đã cấu hình và yêu cầu bảo mật |
| AS trả token nhưng lưu `not_before` thất bại | Token không được coi là cấp thành công |
| AS update `not_before` trong khi RS cache | Đo cache invalidation và cửa sổ policy cũ |
| Thu hồi token sau khi tới `nbf` | Từ chối khi trạng thái thu hồi được quan sát |
| Token đúng `nbf` nhưng sai audience | Không chấp nhận tại RS khác |
| Token đúng `nbf` nhưng thiếu scope | Từ chối phân quyền |
| Introspection timeout, cache không hợp lệ | Fail closed, không suy token active |
| Lịch đầu vào thay đổi timezone/DST | Chuyển về cùng instant UTC đã phê duyệt |

Dùng **đồng hồ giả lập** và input JSON fixtures để kiểm các điểm `nbf-1`, `nbf`, `nbf+1` chính xác; tránh test `sleep()` phụ thuộc tốc độ máy. Thử nghiệm tích hợp nên bao gồm cả nơi phát hành, nơi lưu, introspection và RS, vì lỗi đơn vị giây/milliseconds thường chỉ bộc lộ khi dữ liệu đi qua nhiều lớp.

## 20. Checklist đưa not-before metadata vào production

### Hợp đồng dữ liệu

- [ ] Not-before có ý nghĩa nghiệp vụ rõ: bắt đầu được dùng lúc nào và do ai phê duyệt.
- [ ] Nguồn của mốc thời gian là policy/grant tin cậy, không phải field client tự khai không kiểm soát.
- [ ] Lưu instant UTC hoặc integer Unix seconds; thống nhất độ chính xác và cách làm tròn.
- [ ] Kiểm `nbf < exp` cho token có cả hai mốc; không nhầm `nbf` với `iat`.
- [ ] Nếu không có mốc riêng, phân biệt `NULL` ở database với việc **bỏ trường `nbf`** ở introspection.
- [ ] `nbf` được công bố theo RFC 7662 dưới dạng **integer Unix seconds**.
- [ ] AS và RS thống nhất liệu `nbf` là metadata tùy chọn hay bắt buộc theo endpoint.

### Luồng xác minh và bảo mật

- [ ] AS tính `active` xét `nbf`, `exp`, trạng thái thu hồi và điều kiện policy.
- [ ] Token chưa active trả `active: false` mà không rò `nbf` hoặc metadata nhạy cảm.
- [ ] RS xác thực introspection qua HTTPS, phân biệt lỗi AS với token inactive.
- [ ] RS kiểm thời điểm, issuer, audience, scope, sender binding nếu có và quyền đối tượng.
- [ ] Không cho phép token sớm chỉ vì `nbf` gần tới hoặc clock-skew leeway quá lớn.
- [ ] Không log bearer token, refresh token, client secret hoặc cookie phiên.

### Nhất quán và vận hành

- [ ] Có đồng bộ đồng hồ và metric clock drift giữa AS, RS và gateway.
- [ ] Negative-cache TTL phù hợp với token pending, tránh chặn quá mốc kích hoạt.
- [ ] Active-cache TTL không vượt `exp`; có cơ chế invalidation khi policy/thời gian bị cập nhật.
- [ ] Thay đổi `not_before` sau phát hành được phân quyền, audit và kiểm soát concurrency.
- [ ] Có kiểm thử đa vùng, replica lag, timeout và các ranh giới giây chính xác.
- [ ] Fail closed khi thiếu dữ liệu xác minh cần thiết.

## 21. Câu hỏi tự kiểm tra

**1. Trong phản hồi introspection RFC 7662, `nbf` bắt buộc hay tùy chọn?**

*Tùy chọn.* Chỉ `active` là trường bắt buộc. Một RS có thể yêu cầu `nbf` theo hợp đồng riêng với AS.

**2. Token cấp lúc 10:00, `nbf=10:05`. Có được dùng từ 10:00 chỉ vì client đã nhận chuỗi token không?**

*Không.* Token tồn tại chưa đồng nghĩa có hiệu lực. Trước `nbf`, AS phải áp dụng chính sách not-before khi tính `active`.

**3. Metadata `nbf` có nên được đưa trực tiếp vào chuỗi opaque reference token không?**

*Không cần.* Chuỗi opaque có thể là handle ngẫu nhiên; AS lưu metadata và trả cho bên được phép qua introspection.

**4. `nbf` có giá trị `"1893492300"` là chuỗi JSON. RS có nên tự ép về số không?**

*Không.* Theo RFC 7662, nếu có, `nbf` là integer timestamp. Sai kiểu cần xử lý như lỗi schema/hợp đồng.

**5. AS không đặt `not_before` ở database. Nên trả `"nbf": null` không?**

*Không nên.* Trường optional không có giá trị nên được bỏ khỏi response, tránh vi phạm kiểu khi `nbf` xuất hiện.

**6. `nbf=10:05`, `exp=10:30`. Đúng 10:05 thì điều kiện not-before có đạt không?**

*Có.* Cửa sổ thời gian chuẩn `nbf <= now < exp` bao gồm mốc bắt đầu, không bao gồm mốc hết hạn.

**7. `nbf=10:05`, `exp=10:30` và token bị thu hồi lúc 10:15. Đạt `nbf` có làm token hợp lệ lại không?**

*Không.* Revocation là điều kiện khác; một token đã thu hồi không được tự hồi sinh khi thời gian trôi qua.

**8. Vì sao cache `active: false` trong 60 giây có thể gây vấn đề với not-before?**

*Một token chưa tới giờ có thể trở thành active trong vài giây*, nhưng RS vẫn dùng bản cache inactive và từ chối sau khi mốc bắt đầu đã đạt.

**9. Dùng `Date.now() >= nbf` ở JavaScript có đúng không?**

*Không*, vì `Date.now()` trả milliseconds còn `nbf` của RFC 7662 là giây Unix; phải chuyển cùng đơn vị trước khi so.

**10. Not-before có thay thế kiểm `aud` và `scope` không?**

*Không.* Nó chỉ là điều kiện thời gian. Token sau `nbf` vẫn phải đúng audience, scope và quyền trên tài nguyên.

**11. Nếu muốn thay đổi `nbf` sớm hơn sau khi token đã được cấp, cần quan tâm điều gì?**

*Cần phê duyệt, audit, kiểm soát cache và tính nhất quán.* Phương án thu hồi token cũ rồi cấp token mới thường dễ kiểm chứng hơn cho những thay đổi lịch nhạy cảm.

**12. Vì sao một lịch bắt đầu lúc 10:05 không thể được lưu chỉ bằng chuỗi `"2030-01-01 10:05"`?**

*Vì thiếu timezone hoặc UTC offset.* Các hệ thống khác nhau có thể diễn giải mốc thành những instant khác nhau, làm token mở sai giờ.

## 22. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection, Section 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2): định nghĩa `nbf` optional, integer timestamp tính bằng giây Unix và cấu trúc `active`.
- [RFC 7519 — JSON Web Token, Section 4.1.5](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.5): ngữ nghĩa *Not Before* và clock-skew leeway nhỏ.
- [RFC 7519 — Sections 4.1.4 và 4.1.6](https://www.rfc-editor.org/rfc/rfc7519.html): phân biệt `exp` và `iat` với `nbf`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò client/AS/RS, access token, grant, scope, `expires_in` và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình bearer access token và phản hồi lỗi `invalid_token`, `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thay đổi hiệu lực bằng thu hồi trước thời hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): giới hạn token cho audience/resource mục tiêu.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): các thực hành bảo mật cho access token và grant.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): token ràng buộc người trình để giảm nguy cơ phát lại khi token bị đánh cắp.

> **Ghi nhớ:** **Not-before time là metadata về thời điểm bắt đầu được phép sử dụng opaque access token**, không phải một thuộc tính suy ra từ chuỗi token hoặc thời điểm phát hành `iat`. Trong RFC 7662, nó được biểu diễn bằng trường **`nbf` tùy chọn, kiểu integer giây Unix**. Thiết kế đúng cần chuẩn hóa múi giờ/độ chính xác ở AS, xử lý việc thiếu trường theo hợp đồng, kiểm thời gian cùng `active`, `exp`, scope/audience/quyền nghiệp vụ, và kiểm soát cache, clock skew, thay đổi policy để token không được sử dụng sớm.
