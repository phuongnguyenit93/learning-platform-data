# Cookie phiên, cookie tồn tại lâu dài, Max-Age và Expires

**Cookie phiên (*session cookie*)** và **cookie tồn tại lâu dài (*persistent cookie*)** khác nhau ở **thời hạn lưu trữ mà user agent áp dụng**, không phải ở việc cookie có dùng để đăng nhập hay không. Một cookie không có `Max-Age` hoặc `Expires` hữu hiệu được xem là cookie phiên, có vòng đời gắn với *browsing session* theo chính sách trình duyệt. Cookie có thời hạn hữu hiệu từ `Max-Age` hoặc `Expires` là cookie tồn tại lâu dài, nhưng vẫn có thể bị xóa trước hạn.

Ví dụ response từ `https://app.example.com`:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store

```

`theme` và `__Host-sid` ở ví dụ là **session cookies** vì không có Max-Age/Expires; `locale` yêu cầu tồn tại **2.592.000 giây, khoảng 30 ngày**. Tuy nhiên, **session cookie không chắc bị xóa khi đóng một tab**, và **persistent cookie không tự bảo đảm phiên đăng nhập sống đến ngày hết hạn**. Server có thể thu hồi SID hoặc áp dụng timeout riêng.

Bài thuộc chương **Cookie và trạng thái** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Theo phạm vi module, bài đặt lifetime cookie trong hành trình HTTP request–response: URL, method, status code, headers, body, phiên bản giao thức, kết nối; từ đó phân tích cache, redirect, content negotiation và lỗi truyền tải.

Sau bài học, bạn có thể:

1. Nhận diện session cookie và persistent cookie trong `Set-Cookie`.
2. Tính `Max-Age` đúng đơn vị **giây**, khác `Expires` là mốc tuyệt đối GMT.
3. Giải thích **Max-Age ưu tiên Expires** khi cả hai hợp lệ, kể cả khi mâu thuẫn.
4. Hiểu cookie bị xóa sớm, browser session restore, clock skew và expiry sau restart.
5. Xóa, làm mới cookie với đúng tên, Domain, Path, prefix và partition scope khi có.
6. Phân biệt cookie TTL với session idle/absolute timeout, token expiry và logout.
7. Chẩn đoán lỗi expiry trong browser, cURL, Java HTTP client và server.
8. Không dùng sự tồn tại cookie như bằng chứng caller còn quyền.

## 1. Hai đồng hồ độc lập: browser cookie và session server

HTTP không tự định nghĩa một user session bắt buộc xuyên request. Browser có thể giữ cookie SID, còn backend giữ session state:

```text
Browser / Cookie jar
  __Host-sid = opaque-random-id
        |
        | Request Cookie: __Host-sid=opaque-random-id
        v
App server → Session store
             userId=u42
             createdAt=...
             lastActivityAt=...
             absoluteExpiresAt=...
             revoked=false
```

Hai bộ đếm khác nhau:

- **Cookie lifetime:** browser còn lưu và được phép gửi SID hay không.
- **Server session lifetime:** backend còn công nhận SID, chưa hết hạn/thu hồi, có quyền truy cập resource hay không.

| Tình trạng | Client gửi SID? | Backend có cấp quyền? |
|---|---|---|
| Cookie còn hạn, session hợp lệ | Có thể | Còn tùy authorization |
| Cookie còn, session đã hết TTL | Có thể | Không |
| Cookie còn, SID đã revoke | Có thể | Không |
| Cookie bị xóa, session record còn | Thường không | Thiếu credential của phiên |
| Cookie Path/Domain không khớp URL | Không gửi cookie đó | Thường cần credential khác |
| Cookie còn, user thiếu quyền tài nguyên | Có thể | Không |

**TTL cookie khác TTL Redis/session database.** Một cookie còn 7 ngày không có nghĩa session server sẽ sống 7 ngày.

### 1.1. “Session” trong các ngữ cảnh khác nhau

| Tên gọi | Nghĩa | Có phụ thuộc Max-Age/Expires? |
|---|---|---|
| **Session cookie** | Cookie không có persistent expiry hữu hiệu | Có, đây là cách phân loại |
| **Server-side authentication session** | Phiên xác thực gắn với một credential | Không trực tiếp; server tự quản TTL/expiry |
| **TLS session** | Trạng thái bảo mật vận chuyển | Không |
| **HTTP/2 connection/stream** | Trạng thái kết nối/truyền tải | Không |
| **Checkout/business workflow** | Tiến trình nghiệp vụ lưu ở DB | Không trực tiếp |

Session cookie **không đồng nghĩa** session server, và TCP/TLS/QUIC connection **không là danh tính ứng dụng**.

## 2. Hai header: Set-Cookie tạo/chỉnh lifetime, Cookie chỉ gửi giá trị

Response:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

Request phù hợp về sau:

```http
GET /settings HTTP/1.1
Host: app.example.com
Cookie: locale=vi; theme=dark

```

| Khía cạnh | `Set-Cookie` response | `Cookie` request |
|---|---|---|
| Hướng | Server → client | Client → server |
| Cấu trúc | Một cookie-pair và attributes | Nhiều cookie-pairs phù hợp |
| Có `Max-Age`/`Expires`? | Có thể có | **Không** gửi lại như attributes |
| Có `Path`/`Domain`? | Có thể có | **Không** gửi lại |
| Tác dụng lifetime | Lưu, cập nhật, xóa cookie | Không tự làm mới cookie |
| Có chứng minh login hợp lệ? | Không | Không; server phải xác minh |

Browser dùng `Max-Age` và `Expires` để quyết định **có còn gửi cookie không**, nhưng request không mang thời hạn. Server không thể đọc `Cookie: locale=vi` rồi suy ra cookie được đặt hôm qua hay 10 giây trước.

### 2.1. Nhiều cookie phải là nhiều Set-Cookie fields

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly
Set-Cookie: locale=vi; Path=/; Max-Age=3600
```

Không gộp các `Set-Cookie` bằng dấu phẩy. Cú pháp `Expires=Wed, 09 Jun 2027 10:18:14 GMT` tự chứa dấu phẩy, nên `Set-Cookie` khác các HTTP list-valued headers thông thường.

### 2.2. Cookie name/value không là metadata expiry

Nếu request mang:

```http
Cookie: expiresAt=2099-01-01
```

đó chỉ là một giá trị do client gửi, **không phải thuộc tính Expires** và không xác minh được server session. Tránh dùng cookie plaintext `role=admin` hoặc `loginUntil=...` để quyết định authorization.

## 3. Session cookie: không có expiry hữu hiệu

Ví dụ:

```http
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

Không có `Max-Age` hoặc `Expires`, cookie được xử lý theo vòng đời browsing session của user agent. **Không có TTL mặc định 30 phút được HTTP quy định**, cũng không có yêu cầu “đóng một tab là cookie biến mất”.

Session cookie có thể được đặt cho SID:

```http
Set-Cookie: __Host-sid=unguessable-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Đây vẫn là session cookie về mặt **lưu trữ trình duyệt**, dù backend có thể áp dụng idle timeout 20 phút hoặc absolute timeout 8 giờ.

### 3.1. Browser đóng, crash và session restore

Browser có thể có tùy chọn khôi phục cửa sổ/tabs sau restart hoặc crash. Một số trình duyệt **khôi phục cả session cookies** nhằm tiếp tục browsing session. Vậy nên:

- Đóng tab không cam kết xóa cookie.
- Đóng toàn bộ browser cũng không phải bảo đảm xóa SID ngay trong mọi cấu hình.
- Người dùng có thể xóa cookie trước khi browser định xóa.
- Private/incognito contexts có chính sách lưu trữ và kết thúc riêng.

**Không dùng session cookie làm cơ chế logout duy nhất hoặc security timeout duy nhất.** Server phải kiểm tra SID expiry/revocation độc lập.

### 3.2. Session cookie không tự an toàn hơn

`Session cookie` là phân loại lifetime, không phải thuộc tính bảo mật. Không có `Secure` thì cookie có thể bị gửi qua HTTP không bảo mật; không có `HttpOnly` thì JavaScript ở origin có thể đọc khi đủ điều kiện. Với SID, cần thiết kế security riêng.

## 4. Persistent cookie: thời hạn hữu hiệu không phải bảo đảm sống mãi

Hai cách tạo:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

- `locale` có thời hạn tương đối khoảng **30 ngày** từ lúc xử lý Set-Cookie.
- `theme` có hạn theo một **thời điểm tuyệt đối**.

Persistent cookie có thể bị xóa **sớm hơn** vì: người dùng xóa site data, browser profile/private mode, chính sách chống theo dõi, giới hạn số lượng/kích thước cookies, cài đặt bảo mật, cookie được set lại hoặc xóa, cookie jar bị thu hồi và các rule của user agent.

**Persistent cookie không đồng nghĩa “Remember me” hay một đăng nhập dài hạn.** Một cookie `theme=dark` có thể kéo dài nhiều tháng mà hoàn toàn không xác thực user. Một SID persistent có thể bị backend revoke ngay.

## 5. Max-Age: thời hạn tương đối với đơn vị giây

Cú pháp:

```http
Set-Cookie: name=value; Path=/; Max-Age=<seconds>
```

Các ví dụ:

| Max-Age | Thời gian yêu cầu |
|---|---|
| `10` | Khoảng 10 giây |
| `30` | Khoảng 30 giây |
| `60` | Khoảng 1 phút |
| `1800` | Khoảng 30 phút |
| `3600` | Khoảng 1 giờ |
| `86400` | Khoảng 1 ngày |
| `604800` | Khoảng 7 ngày |
| `2592000` | Khoảng 30 ngày |
| `31536000` | Khoảng 365 ngày, không phải chính xác “một năm lịch” |
| `0` | Hết hạn ngay; thường dùng xóa cookie |
| `-1` | Hết hạn ngay theo quy tắc |

### 5.1. Max-Age là giây, không phải milliseconds

Sai nếu muốn 30 giây:

```http
Set-Cookie: challenge=1; Max-Age=30000
```

`30000` là **30.000 giây**, khoảng 8 giờ 20 phút. Đúng:

```http
Set-Cookie: challenge=1; Path=/; Max-Age=30
```

JavaScript `Date.now()` tính milliseconds, nhưng `Max-Age` là seconds. Đừng copy phép tính từ JS mà không đổi đơn vị.

### 5.2. GET request không tự kéo dài Max-Age

Ví dụ 10:00 browser nhận:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=600
```

Cookie yêu cầu hết hạn khoảng **10:10**. Nếu người dùng gửi GET vào 10:05:

```http
GET /help HTTP/1.1
Host: app.example.com
Cookie: locale=vi

```

cookie **không tự được gia hạn** đến 10:15. Server muốn refresh cookie thì phải trả một `Set-Cookie` mới.

### 5.3. Refresh có thể gia hạn lifetime

```http
HTTP/1.1 200 OK
Set-Cookie: locale=vi; Path=/; Max-Age=600

```

Nếu response này được browser chấp nhận cập nhật cookie hiện có, thời hạn được tính lại. Không có chuẩn yêu cầu mọi response tự refresh. Việc “sliding cookie” là một chính sách ứng dụng riêng, có thể tạo overhead và thay đổi cache behavior.

### 5.4. Giá trị âm, 0 và giá trị không hợp lệ

`Max-Age=0` hoặc số âm thể hiện hết hạn ngay. `Max-Age=1.5` không phải số nguyên hợp lệ; trình duyệt có thể bỏ qua thuộc tính sai, dùng Expires hợp lệ nếu có, hoặc xử lý cookie như session nếu không có expiry khác.

Không dựa vào các giá trị cực lớn, overflow, dấu hoặc khoảng trắng bất thường để bảo đảm cookie tồn tại trong nhiều thập kỷ. User agent có thể giới hạn lifetime.

## 6. Expires: thời điểm tuyệt đối

```http
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

`Expires` thể hiện một mốc thời gian theo định dạng ngày cookie/HTTP tương thích, thường viết GMT. Nó **không biểu diễn khoảng giây**. Khi đến hoặc quá mốc đó, cookie không nên còn được chọn gửi.

### 6.1. Đồng hồ server và client không giống nhau

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Wed, 09 Jun 2027 10:00:00 GMT
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 11:00:00 GMT

```

Server muốn cookie hết hạn sau khoảng 1 giờ theo đồng hồ của mình. Tuy nhiên, client có thể có clock skew. Một số browser sử dụng `Date` để bù sai lệch khi tính expiry, nhưng **đây không phải bảo đảm mọi user agent/HTTP library xử lý giống nhau**. Khi cần thể hiện một duration, `Max-Age` thường rõ hơn.

### 6.2. Expires trong quá khứ

```http
Set-Cookie: theme=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT
```

Yêu cầu xóa cookie có cùng scope. Với trình duyệt hỗ trợ, `Max-Age=0` thường dễ dùng hơn. Có thể kết hợp với Expires trong quá khứ để hỗ trợ một số client cũ.

### 6.3. Expires dùng GMT, không phải timezone trên UI

Dù người dùng ở Việt Nam hoặc múi giờ khác, mốc `Expires` vẫn được biểu diễn theo GMT/UTC. Không tự thay ký hiệu `GMT` thành timezone địa phương khi phát header.

### 6.4. Date header khác Expires

`Date` là timestamp của HTTP message; `Expires` trong `Set-Cookie` là expiry của cookie; **`Expires` response header độc lập** lại liên quan cache freshness HTTP ở những điều kiện nhất định. Ba ý nghĩa không được trộn lẫn.

## 7. Khi có Max-Age và Expires: ưu tiên Max-Age

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

Khi `Max-Age` **hợp lệ**, browser áp dụng thời hạn theo Max-Age. `Expires` không được cộng thêm hay chọn làm mốc xa hơn.

| Thuộc tính trong một Set-Cookie | Kết quả dự kiến |
|---|---|
| `Max-Age=3600; Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Khoảng 1 giờ |
| `Max-Age=0; Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Xóa ngay, dù Expires ở tương lai |
| `Max-Age=120; Expires=Thu, 01 Jan 1970 00:00:00 GMT` | Khoảng 120 giây |
| Chỉ `Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Đến mốc tuyệt đối |
| Không có thuộc tính expiry hữu hiệu | Session cookie |

### 7.1. Khi nào gửi cả hai?

Server có thể phát `Max-Age` cùng `Expires` cho mục tiêu tương thích với các client cũ. Nên làm hai giá trị **nhất quán với cùng ý định** và kiểm thử client sử dụng. **Không dùng Expires để “ghi đè” Max-Age hợp lệ**.

### 7.2. Không tính thành Max-Age cộng Expires

`Max-Age=3600; Expires=...` không có nghĩa “đến ngày Expires rồi cộng thêm 1 giờ”, cũng không có nghĩa browser chọn giá trị lớn hơn. Chỉ là hai cách diễn tả expiry với một thứ tự ưu tiên rõ.

## 8. Sơ đồ xử lý lifetime

```mermaid
flowchart TD
    A["Response Set-Cookie"] --> B{"Cookie hợp lệ/được user agent chấp nhận?"}
    B -->|Không| X["Không lưu"]
    B -->|Có| C{"Max-Age hợp lệ?"}
    C -->|Có| D{"Max-Age lớn hơn 0?"}
    D -->|Không| X
    D -->|Có| E["Lưu với expiry tương đối"]
    C -->|Không| F{"Expires hợp lệ?"}
    F -->|Có| G{"Expires còn ở tương lai?"}
    G -->|Không| X
    G -->|Có| H["Lưu với expiry tuyệt đối"]
    F -->|Không| I["Cookie phiên theo browser"]
    E --> J["Cookie jar"]
    H --> J
    I --> J
    J --> K{"Chưa hết hạn và URL/policy phù hợp?"}
    K -->|Có| L["Request Cookie: name=value"]
    K -->|Không| M["Không gửi"]
    L --> N{"Response Set-Cookie mới?"}
    N -->|Có| A
```

Sơ đồ chỉ minh họa quyết định lifetime; Domain, Path, Secure, SameSite, partition, storage eviction và chính sách privacy còn quyết định cookie có được lưu/gửi hay không.

## 9. Browser restart, private mode và quota

| Tình huống | Session cookie | Persistent cookie |
|---|---|---|
| Đóng một tab | Không chắc bị xóa | Thường có thể còn |
| Đóng browser, mở lại | Phụ thuộc session restore/policy | Có thể còn nếu chưa hết hạn |
| Browser crash rồi khôi phục | Có thể được khôi phục | Có thể còn |
| Xóa cookies/site data | Có thể mất | Có thể mất |
| Chế độ private/incognito kết thúc | Theo policy chế độ riêng tư | Theo policy chế độ riêng tư |
| Server invalidate SID | Cookie có thể vẫn hiện trong jar | Cookie có thể vẫn hiện trong jar |
| Cookie vượt quota | Có thể bị evict | Có thể bị evict |

Không hứa “cookie phiên biến mất khi đóng Chrome” hoặc “Max-Age=365 ngày chắc tồn tại 365 ngày”. User agent có quyền xóa sớm, hạn chế persistent duration hay thay đổi policy theo version.

### 9.1. Partitioning và third-party restrictions

Một số browser hỗ trợ partitioned cookies (`Partitioned`) và chính sách chặn third-party cookies. Vì thế **có Expires/Max-Age hợp lệ chưa chắc cookie được lưu hoặc gửi trong cross-site iframe**. Kiểm tra context, site, Secure, SameSite, partition key và browser policy riêng.

### 9.2. Cookie expiry không phải cơ chế kết thúc giao dịch

Một checkout đang dở có thể nằm trong database lâu hơn cookie. Nếu browser mất SID, ứng dụng có thể yêu cầu login lại rồi khôi phục draft theo user ID, tùy policy. Không lưu toàn bộ workflow quan trọng chỉ trong cookie rồi kỳ vọng browser bảo đảm lifetime.


## 10. Xóa cookie: Max-Age=0 không đủ nếu sai phạm vi

Để yêu cầu xóa một cookie, server có thể phát:

```http
Set-Cookie: locale=; Path=/; Max-Age=0; SameSite=Lax
```

Hoặc kết hợp expiry quá khứ cho một số client cũ:

```http
Set-Cookie: locale=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT
```

**Đặt giá trị rỗng mà không có expiry không bảo đảm xóa**. `Set-Cookie: locale=; Path=/` có thể tạo hoặc cập nhật một cookie mang giá trị rỗng.

### 10.1. Tên, Domain, Path phải phù hợp

Cookie cũ:

```http
Set-Cookie: draft=abc; Path=/checkout; Max-Age=3600; Secure
```

Lệnh này **không nhất thiết** xóa bản `Path=/checkout`:

```http
Set-Cookie: draft=; Path=/; Max-Age=0; Secure
```

Phải dùng scope phù hợp:

```http
Set-Cookie: draft=; Path=/checkout; Max-Age=0; Secure
```

Tương tự với cookie `Domain=example.com`: phải xác định domain scope đã lưu trước khi xóa. Với partitioned cookies, xét thêm partition key và context.

### 10.2. Xóa __Host- vẫn phải tuân ràng buộc prefix

Đã đặt:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Yêu cầu xóa:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Browser hỗ trợ `__Host-` yêu cầu cookie từ secure origin, có Secure, Path=/ và **không có Domain**, kể cả khi xóa. Nếu lệnh xóa vi phạm, browser có thể từ chối.

### 10.3. Xóa cookie không đồng nghĩa thu hồi session

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: POST /logout + Cookie sid
    A->>S: Invalidate SID
    S-->>A: Không còn hợp lệ
    A-->>B: 303 + Set-Cookie sid=; Max-Age=0
    B->>A: GET /account, không còn SID cũ
    A-->>B: 401 hoặc redirect /login
```

Nếu SID cũ đã bị lộ, một client khác có thể thử sử dụng nó dù browser user đã xóa cookie. **Server phải revoke/expire credential**, không chỉ rely vào Max-Age=0.

## 11. Gia hạn cookie khác gia hạn phiên server

Có ba hành động khác nhau:

1. **Renew cookie:** server trả lại `Set-Cookie` với Max-Age/Expires mới.
2. **Gia hạn TTL session store:** server kéo dài expiry record backend theo policy.
3. **Rotate session/token:** phát credential mới và thay thế/thu hồi credential cũ.

Chỉ thấy một request `Cookie: sid=...` **không tự chứng minh** bất kỳ hành động nào ở trên đã xảy ra.

### 11.1. Ví dụ sliding idle timeout

```text
10:00  Login
       Browser nhận sid=S1; Max-Age=1800
       Server tạo session idle deadline 10:30

10:15  GET /account + sid=S1
       Server kiểm tra session
       Theo policy: gia hạn server deadline tới 10:45
       Có thể trả Set-Cookie sid=S1; Max-Age=1800

10:35  GET /account + sid=S1
       Chỉ thành công nếu cookie và server session vẫn hợp lệ
```

Nếu chỉ refresh session store mà **không** refresh cookie, browser có thể hết cookie trước. Nếu chỉ refresh cookie mà session store đã hết TTL, browser sẽ gửi SID nhưng nhận `401`.

### 11.2. Idle và absolute timeout

- **Idle timeout:** hết hạn sau một khoảng không có hoạt động được xác định.
- **Absolute timeout:** hết hạn sau khoảng cố định từ login/creation, không phụ thuộc user activity.
- **Revocation:** vô hiệu hóa trước timeout bình thường.
- **Cookie expiry:** có thể làm browser ngừng gửi credential mà server vẫn còn record.

Một hệ thống có thể dùng cookie Max-Age 7 ngày nhưng server absolute timeout 12 giờ và idle timeout 30 phút. User quay lại sau 2 ngày có thể vẫn còn cookie, nhưng backend yêu cầu login mới.

### 11.3. Cẩn trọng với tự động refresh trên mọi response

Refresh Set-Cookie ở mọi request có thể tạo overhead, biến động expiry do nhiều tab cạnh tranh, khó xử lý cache và khiến session sống vô hạn nếu thiếu absolute timeout. Hãy có ngưỡng refresh và kiểm tra server-side policy rõ ràng.

## 12. Remember me: không chỉ tăng Max-Age cho SID

Một checkbox “Ghi nhớ đăng nhập” thường giúp **khôi phục khả năng xác thực khi user quay lại**, nhưng không nên triển khai bằng cách tin:

```http
Set-Cookie: userId=u42; Max-Age=31536000
```

Vì caller có thể gửi `Cookie: userId=u43`. User ID tự khai không phải credential an toàn.

Một thiết kế khả thi có hai lớp:

- **Short-lived session SID:** session đã xác thực, có timeout/authorization theo policy.
- **Remember-me credential riêng:** token khó đoán, giới hạn thời hạn và scope, được backend xác minh, rotate/revoke khi cần.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Auth Store
    B->>A: GET /account + remember-token
    A->>S: Check token expiry/revocation/device policy
    S-->>A: Valid or invalid
    alt Valid, policy cho phép
        A->>S: Rotate remember token, tạo session mới
        A-->>B: Set-Cookie session SID mới
    else Invalid
        A-->>B: 401 hoặc redirect /login
    end
```

Đây là một **mẫu kiến trúc**, không phải hành vi tự sinh từ Max-Age. Với giao dịch nhạy cảm, hệ thống có thể yêu cầu MFA/reauthentication ngay cả khi remember-me hợp lệ.

### 12.1. Yêu cầu bảo mật remember-me token

- CSPRNG để tạo token khó đoán; không dùng user ID tuần tự.
- Secure, HttpOnly, SameSite và host-only/`__Host-` khi phù hợp.
- Check expiry ở backend, không chỉ trong cookie.
- Rotate/revoke khi logout, đổi password, nghi ngờ compromise theo policy.
- Giới hạn thiết bị và cung cấp tùy chọn đăng xuất mọi phiên.
- Không log token thật; không đưa token trong URL query.
- Không kéo dài thời hạn vô hạn chỉ vì background polling.

## 13. JWT exp, session TTL và cookie expiry là ba đồng hồ

Một cookie có thể chứa signed token, nhưng token có expiry riêng:

| Dữ liệu | Lifetime/validation |
|---|---|
| `Set-Cookie: auth=token; Max-Age=86400` | Browser cố lưu cookie khoảng một ngày |
| JWT có `exp` lúc 12:00 | Server từ chối token sau mốc exp theo validation |
| Server-side revocation list | Có thể thu hồi trước expiry của cả hai |
| `Authorization: Bearer ...` | Client gửi token không dùng Cookie; expiry do server/token validation |

Nếu cookie còn 1 ngày nhưng JWT hết hạn sau 15 phút, browser vẫn có thể gửi **token đã hết hạn**: server phải từ chối. Ngược lại, token còn hiệu lực nhưng browser xóa cookie thì client không gửi token qua cookie nữa.

**Signed không đồng nghĩa encrypted.** Payload JWT thông thường có thể đọc được, không nên chứa password/secret/PII không cần thiết.

## 14. Secure, HttpOnly, SameSite và lifetime độc lập

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

| Thuộc tính | Bảo vệ/điều khiển | Không làm được |
|---|---|---|
| `Max-Age=1800` | Thời hạn cookie khoảng 30 phút | Không xác thực SID |
| `Secure` | Hạn chế gửi qua kênh không bảo mật | Không mã hóa cookie khi lưu trên ổ đĩa |
| `HttpOnly` | Hạn chế JavaScript đọc bằng document.cookie | Không ngăn XSS thực hiện request |
| `SameSite=Lax` | Hạn chế một số cross-site contexts | Không thay CSRF protection |
| Không có `Domain` | Host-only scope | Không thay authorization |
| `Path=/` | Giới hạn request path phù hợp | Không phải security boundary |
| Prefix `__Host-` | Buộc Secure, Path=/, không Domain ở browser hỗ trợ | Không chứng minh session còn hạn |

Một cookie phiên không tự bảo mật; một cookie persistent có Secure/HttpOnly cũng không tránh được session hijacking nếu SID bị lộ ở server logs.

### 14.1. SameSite=Lax vẫn có thể mang cookie trên top-level GET

Browser có thể gửi cookie Lax khi user click cross-site link dẫn tới một top-level GET theo các điều kiện. Nếu `GET /orders/42/cancel` hủy đơn, đó là lỗi **GET có side effect** và có thể tạo CSRF exposure. Method GET/HEAD cần giữ safe; thao tác thay đổi phải dùng method/CSRF/authorization phù hợp.

### 14.2. Cửa sổ rủi ro của persistent credential

Cookie mang SID/token dài hạn làm tăng thời gian credential có thể bị tái sử dụng nếu lộ. Đừng đánh đồng persistent preference cookie `theme` với persistent authentication cookie. Bảo vệ credential theo mức nhạy cảm, không chỉ theo tên thuộc tính.

## 15. Cookie còn hạn nhưng Domain/Path không khớp

Giả sử response từ `app.example.com/auth/login`:

```http
Set-Cookie: sid=opaque-id; Max-Age=3600; Secure
```

Không có Path, browser tính **default-path** dựa trên request URL, thường là `/auth`. Do đó request `GET /account` **không gửi** SID dù cookie còn 1 giờ.

Các điều kiện độc lập:

- **Domain/host-only:** cookie của app không tự gửi tới api subdomain.
- **Path:** `Path=/docs` khớp `/docs` và `/docs/help`, không khớp `/docs2`.
- **Secure:** cookie Secure không gửi qua HTTP không bảo mật thông thường.
- **SameSite/partition:** có thể chặn cookie trong cross-site contexts.
- **Credentials mode:** browser fetch cross-origin cần cấu hình phù hợp.

Cookie `Max-Age=31536000` **không mở rộng host/path scope**.

## 16. Redirect sau login và Set-Cookie trên 303

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Browser có thể chấp nhận `Set-Cookie` ở response 303 rồi GET `/account`. Không cần đợi response `200`. Cookie lifetime vẫn theo attributes đã nhận.

Nếu response từ `auth.example.com` có host-only cookie rồi redirect `Location: https://app.example.com/account`, browser **không tự gửi** auth cookie sang app. Cần flow xác thực hợp lệ tạo session riêng ở app, không đưa SID vào query để lách.

| Redirect status | Hành vi method quan trọng |
|---|---|
| `301`/`302` | Có quy tắc tương thích lịch sử với POST |
| **`303`** | Thường dùng GET xem kết quả sau POST |
| **`307`** | Giữ method khi follow |
| **`308`** | Giữ method, chuyển lâu dài |

Request sau redirect chọn cookie **lại từ đầu theo URL đích**, không sao chép tất cả cookies từ request cũ.

## 17. Max-Age cookie khác max-age của HTTP cache

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, max-age=600
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

<html><body>Trang chủ</body></html>
```

- **`Set-Cookie: Max-Age=2592000`:** cookie yêu cầu khoảng 30 ngày.
- **`Cache-Control: max-age=600`:** freshness của HTTP response khoảng 10 phút khi áp dụng theo quy tắc cache.

Hai đồng hồ **không cộng dồn hoặc gia hạn lẫn nhau**.

### 17.1. Response Expires khác cookie Expires

```http
HTTP/1.1 200 OK
Expires: Wed, 09 Jun 2027 10:18:14 GMT
Set-Cookie: theme=dark; Expires=Wed, 09 Jun 2027 12:00:00 GMT; Path=/

<html><body>Demo</body></html>
```

`Expires` ở cấp response liên quan cache freshness; `Expires` trong `Set-Cookie` liên quan cookie lifetime. Không dùng cái này để tính cái kia.

### 17.2. Set-Cookie không tự cấm mọi cache

Response có Set-Cookie không mặc định uncacheable tuyệt đối. Với dữ liệu nhạy cảm:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

`private` hạn chế shared cache; `no-store` yêu cầu không lưu response/request trong HTTP cache. Một GET có header Cookie cũng không tự làm mọi shared cache bỏ qua; cần Cache-Control, Vary, cache key và cấu hình CDN đúng.

## 18. Cookie locale trong content negotiation

Một preference persistent:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Max-Age=2592000
```

Request tới `docs.example.com` nếu scope và browser policy cho phép:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

Server có thể ưu tiên cookie locale hoặc Accept-Language theo **API contract**, không có quy tắc mọi server phải ưu tiên cookie.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Hướng dẫn</body></html>
```

Cookie có Max-Age dài nhưng đặt **host-only tại app** không tự đi tới docs. Domain/Path và lifetime là các điều kiện khác nhau. Vary: Cookie có thể tạo nhiều cache variants; với tài liệu công khai, cân nhắc URI ngôn ngữ riêng.


## 19. Fetch/CORS: cookie chưa hết hạn vẫn có thể không được gửi

Frontend ở `https://app.example.com` gọi API `https://api.example.com`:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // User cần xác thực lại hoặc session đã hết hạn phía server.
}
```

`credentials: "include"` cho phép browser xem xét credentials trên cross-origin request nhưng **không bỏ qua** Domain/Path/Secure/SameSite/expiry, partition hoặc browser privacy policies.

Server cần CORS đúng để frontend được **đọc credentialed response**, ví dụ:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Không dùng `Access-Control-Allow-Origin: *` để script đọc credentialed response theo CORS thông thường. CORS thành công không chứng minh session còn hạn hay caller có quyền; API phải xác thực và ủy quyền từng request.

### 19.1. Same-site khác same-origin

Hai HTTPS subdomains có thể same-site nhưng cross-origin. Cookie host-only do `app.example.com` phát **không tự đi tới `api.example.com`**; một cookie host-only do chính `api.example.com` phát có thể đi tới API nếu credentials mode/policy cho phép.

### 19.2. Browser Fetch không cho script đọc Set-Cookie

`Set-Cookie` là forbidden response header đối với frontend JavaScript; `response.headers.get("Set-Cookie")` thường trả `null` trong browser dù cookie có thể được xử lý. Dùng DevTools Network/Storage để quan sát lifetime, không cố expose session credential qua JS.

### 19.3. CORS error có thể đến sau khi server xử lý POST

Nếu browser gửi POST thành công nhưng không được đọc response do CORS, JavaScript có thể thấy lỗi dù origin đã commit. **Đừng tự retry giao dịch chỉ vì frontend không nhận response**. Đối soát operation và dùng idempotency key khi API hỗ trợ.

## 20. HTTP/1.1, HTTP/2 và HTTP/3 không làm Max-Age gắn với socket

| Phiên bản | Cách truyền | Quan hệ với cookie |
|---|---|---|
| HTTP/1.1 | Request line, headers, optional body; keep-alive | Set-Cookie response, Cookie request |
| HTTP/2 | Pseudo-headers và nhiều streams trên TCP | Cookie lifetime do client quản lý, không phụ thuộc stream |
| HTTP/3 | HTTP streams trên QUIC | Cùng ngữ nghĩa cookie, không phụ thuộc QUIC connection |

Diễn giải một GET HTTP/2:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

Kết nối mới không tự xóa cookie; kết nối tái sử dụng không tự kéo dài cookie. HTTP/2 có cơ chế truyền Cookie fields hỗ trợ nén và quy tắc ghép liên giao thức, nhưng **không được gộp nhiều response Set-Cookie bằng dấu phẩy**.

### 20.1. HTTP status và lỗi transport

- `401 Unauthorized`: credential thiếu/không hợp lệ hoặc cần xác thực, **không nhất thiết cookie đã hết hạn**.
- `403 Forbidden`: caller không được phép thao tác theo authorization/policy.
- `419` ở một số framework là **status ứng dụng không chuẩn**, không phải mã chuẩn chung của HTTP để biểu thị session timeout.
- `502`/`504`: lỗi gateway/upstream; không tự chứng minh cookie expiry.
- DNS/TLS/TCP/QUIC exception trước response: **không có status HTTP** để đọc.

Client cần xem đủ URL, method, status, headers và body để phân loại lỗi thay vì quy mọi `401` cho `Max-Age`.

### 20.2. Cookie không chống POST tạo trùng sau timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Thành công
    S--xC: Response bị mất
    Note over C: Chưa biết giao dịch đã commit hay chưa
    C->>S: Retry POST với cùng Cookie sid
    S->>D: Có thể tạo Order O-102
```

SID đại diện caller/session, **không phải một operation ID**. Nếu API hỗ trợ `Idempotency-Key`, client cần dùng đúng hợp đồng và server phải lưu/đối soát kết quả. Cookie persistent hay session đều không tự bảo đảm idempotence.

## 21. Thực hành cURL: quan sát Set-Cookie và cookie jar

Các URL `https://app.example.com` chỉ là cú pháp minh họa; endpoint không được khẳng định tồn tại. **Chỉ thử trên hệ thống lab được phép**. Cookie jar có thể chứa SID thật, cần giới hạn quyền file và không đưa lên Git/ticket/chat.

### 21.1. Quan sát response Set-Cookie

```bash
curl -i 'https://app.example.com/login'
```

`-i` in status/headers/body. Xác định cookie nào không có Max-Age/Expires (session), cookie nào persistent, và có attributes bảo mật không. GET login có thể không đặt cookie, tùy API.

### 21.2. Login và ghi jar

```bash
# Credentials chỉ là dữ liệu giả cho lab.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường gửi POST; `--cookie-jar` ghi cookie được chấp nhận vào file. **Password thật trên dòng lệnh có thể lộ qua shell history/process list**; trong production cần phương thức nhập secret an toàn.

### 21.3. Gửi lại cookie jar

```bash
curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` đọc jar để client chọn cookie theo URL/scope. Nếu không có cookie trong request, kiểm tra cookie đã được nhận/lưu chưa, expiry, Domain/Path và HTTPS.

### 21.4. Cập nhật jar sau mỗi response

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

Client có thể nhận Set-Cookie mới để refresh lifetime. Nếu chỉ dùng `--cookie` mà không chỉ định jar output trong các lần sau, file jar có thể không phản ánh các cập nhật mới sau response.

### 21.5. Dùng verbose với sự thận trọng

```bash
curl -v --max-time 10 \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`-v` có thể in request/response headers bao gồm SID, do đó **không chia sẻ log thô**. Trước khi gửi bug report, che Cookie/Set-Cookie/Authorization values.

### 21.6. cURL không phải browser

cURL cookie jar không nhất thiết mô phỏng SameSite, session restore, partitioned cookies, third-party blocking hoặc browser privacy settings. Một lệnh cURL hoạt động không có nghĩa cookie tồn tại/gửi hệt như trong iframe của Chrome/Safari/Firefox.

Dấu `\` nối dòng ở ví dụ là cú pháp shell Unix; trong Windows PowerShell 5.1, dùng `curl.exe` nếu cần gọi cURL thật thay vì alias.

## 22. Java 11+ HttpClient và CookieManager

`java.net.http.HttpClient` có thể dùng `CookieManager` để lưu cookie nhận từ `Set-Cookie` và gắn `Cookie` vào request sau. Ví dụ:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CookieLifetimeClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"user\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Không log Set-Cookie, session ID hay password.

        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Session thiếu, hết hạn hoặc không hợp lệ.");
        } else if (result.statusCode() == 403) {
            System.out.println("Caller thiếu quyền.");
        } else if (result.statusCode() == 200) {
            System.out.println("GET thành công theo hợp đồng.");
        }
    }
}
```

**Giải thích:**

1. `CookieManager` là cookie jar của Java client; app không nên tự copy nguyên `Set-Cookie` sang `Cookie`.
2. `.cookieHandler(jar)` giúp nhiều requests dùng cùng jar; không cần cùng TCP connection.
3. `Redirect.NEVER` cho phép quan sát status redirect thay vì tự follow sang host khác.
4. `401`/`403` phải được phân biệt với lỗi cookie đã hết Max-Age.
5. `IOException`/`InterruptedException` có thể xảy ra khi chưa có HTTP status; không tự gán chúng thành `500`.
6. **Java CookieManager không phải browser** và không hứa tái hiện session restore, SameSite, CORS, third-party blocking, partitioned cookie hay giới hạn lifetime của browser cụ thể.

Đoạn code minh họa trên host giả định, không phải lời hứa endpoint tồn tại hay chương trình production đầy đủ.

### 22.1. Java HttpCookie có MaxAge theo giây

Trong Java standard library, `java.net.HttpCookie` có `setMaxAge(long)` và `getMaxAge()` để làm việc với tuổi cookie theo **giây**. Một đoạn đơn giản không phụ thuộc HTTP server:

```java
import java.net.HttpCookie;

public class CookieAgeExample {
    public static void main(String[] args) {
        HttpCookie c = new HttpCookie("locale", "vi");
        c.setMaxAge(3600L);
        System.out.println(c.getMaxAge()); // 3600 (giây)
        System.out.println(c.hasExpired()); // phụ thuộc thời điểm kiểm tra

        c.setMaxAge(0L);
        System.out.println(c.hasExpired()); // true: yêu cầu hết hạn ngay
    }
}
```

Không nhầm API `HttpCookie.setMaxAge` với những cấu hình framework nhận milliseconds hoặc duration object. **Luôn kiểm tra đơn vị của API đang dùng**.

### 22.2. CookieStore tự quản lý expiry là một phần, không phải authentication

Đọc được cookie trong Java jar không chứng minh SID được server chấp nhận. Phía server vẫn kiểm tra token/session store và quyền tài nguyên; còn Java jar chỉ quản lý dữ liệu client theo logic của nó.

## 23. Jakarta Servlet: cookie phiên và cookie persistent

Ví dụ một servlet helper đặt **preference** dưới `Path=/`:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class PreferenceCookies {
    public static void setSessionPreference(HttpServletResponse response) {
        Cookie cookie = new Cookie("theme", "dark");
        cookie.setPath("/");
        cookie.setSecure(true);
        // Không gọi setMaxAge: giữ mặc định session cookie.
        response.addCookie(cookie);
    }

    public static void setPersistentPreference(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000); // Giây: 30 ngày.
        cookie.setAttribute("SameSite", "Lax"); // Servlet 6.0+
        response.addCookie(cookie);
    }

    public static void deleteLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(0); // Yêu cầu xóa với scope tương ứng.
        response.addCookie(cookie);
    }
}
```

**Lưu ý:** `Cookie.setMaxAge(int)` của Servlet dùng **giây**; giá trị âm theo API có ý nghĩa session cookie, còn `0` biểu thị xóa ngay. Đây là API Servlet, không đồng nghĩa cần gửi `Max-Age=-1` trong HTTP Set-Cookie để tạo session cookie.

### 23.1. Session ID nên do container/framework quản lý

Một `HttpSession` thường được container quản lý qua session cookie như `JSESSIONID`. Hãy cấu hình `Secure`, `HttpOnly`, `SameSite`, `Path`, host-only/Domain scope theo phiên bản container/framework; rotate SID khi login, timeout/revoke ở backend.

**Không tự đặt một cookie `JSESSIONID` thủ công xung đột với container** hoặc suy rằng một cookie `JSESSIONID` persistent tự cho server session sống đến cùng ngày.

### 23.2. Logout phải xử lý hai nơi

Invalidate `HttpSession`/server session ở backend và trả lệnh xóa cookie phù hợp ở response. Với cookies của container, cách xóa và Path/Domain phụ thuộc cấu hình thực tế; không giả định mỗi framework cùng dùng một Path.

## 24. Kiểm tra trong browser DevTools

Một quy trình kiểm tra lifetime an toàn:

1. Mở **Network**, chọn request/response có `Set-Cookie`; ghi nhận URL, status, response Date nếu có.
2. Đọc riêng từng `Set-Cookie`: name, Domain, Path, Max-Age, Expires, Secure, HttpOnly, SameSite.
3. Vào **Application/Storage → Cookies** hoặc UI tương ứng; kiểm tra giá trị Expiration/Session, chú ý tùy browser cách hiển thị khác nhau.
4. Ghi thời điểm nhận Set-Cookie, so sánh với Max-Age hoặc Expires; không tự suy từ thời điểm hiển thị theo timezone.
5. Reload sau một khoảng test ngắn và kiểm tra request `Cookie` có cặp mong đợi không.
6. Kiểm tra login GET sau redirect tới host/path nào, tránh nhầm mất cookie do scope.
7. Nếu vẫn có cookie nhưng server trả `401`, kiểm tra backend TTL/revocation; nếu `403`, kiểm tra quyền.
8. Nếu cookie có mà JS `document.cookie` không thấy, xác minh `HttpOnly`; không bỏ bảo vệ chỉ để debug.
9. Nếu browser không lưu, xem blocked reason (Secure/SameSite/third-party/privacy/quota).
10. Không chụp/đưa SID thật vào ticket hoặc chat; dùng request ID và metadata đã được làm sạch.

### 24.1. Thí nghiệm hai cookie không cần login

Dùng hai response test trên một hệ thống lab:

```http
Set-Cookie: transient=1; Path=/; Max-Age=10
Set-Cookie: persistent=1; Path=/; Max-Age=120
```

Ngay sau response, request có thể gửi cả hai. Sau khoảng 11 giây, nếu không có Set-Cookie gia hạn và browser không có policy khác, cookie `transient` không nên được gửi, trong khi `persistent` có thể còn. Thử reload ở thời điểm khác nhau và so với Network request Cookie, không dùng riêng document.cookie nếu cookie có HttpOnly.

### 24.2. Thí nghiệm mâu thuẫn Expires/Max-Age

```http
Set-Cookie: precedence=1; Path=/; Max-Age=15; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

Trong một môi trường phù hợp và khi nhận cookie trước mốc tuyệt đối, sau khoảng hơn 15 giây cookie không nên tiếp tục gửi do **Max-Age được ưu tiên**. Nếu browser có giới hạn khác, cần ghi rõ điều kiện; không suy mọi client có hành vi tuyệt đối giống nhau.

## 25. Bảng chẩn đoán lỗi lifetime

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Cookie biến mất ngay sau Set-Cookie | `Max-Age=0`/âm, Expires quá khứ, browser chặn | Kiểm tra response thực và blocked reason |
| Cookie sống 8 giờ thay vì 30 giây | Max-Age bị tính theo milliseconds | Đổi sang giây |
| Cookie sống khoảng 1 giờ dù Expires năm sau | Max-Age ưu tiên Expires | Đọc cả hai attributes |
| Cookie không mất khi đóng tab | Browsing session chưa kết thúc | Đừng dùng đóng tab làm logout |
| Cookie vẫn còn sau browser restart | Session restore hoặc persistent cookie | Kiểm tra expiry/policy và server validation |
| Persistent cookie mất sớm | User/site data cleanup, privacy caps, eviction | Kiểm tra browser version/storage policy |
| Cookie còn nhưng `401` sau 30 phút | Server idle timeout | Kiểm tra session store/backend TTL |
| Cookie còn nhưng `401` sau logout | SID đã revoke ở backend | Đây có thể là hành vi đúng |
| Cookie hết hạn nhưng Redis session còn | Hai TTL không được đồng bộ | Thiết kế cleanup/expiry độc lập |
| GET hoạt động rồi đột ngột `401` | Cookie hết hạn hoặc token exp, revoke | Phân loại bằng request Cookie và backend logs |
| Sau redirect sang app thiếu SID | Cookie host-only của auth host | Cần app session/SSO đúng |
| Cookie còn nhưng GET /cart thiếu | Path/Domain không khớp | Kiểm tra scope, default-path |
| Xóa cookie không hết | Xóa sai Domain/Path/partition | Xóa scope đã đặt, kiểm tra prefix |
| Cookie `__Host-sid` không xóa được | Response xóa thiếu Secure/Path=/ | Giữ prefix constraints |
| Cookie từ browser khác cURL | Privacy/SameSite/partition differences | Kiểm thử browser thật |
| Cookie persistent gây quá nhiều header | Lưu state lớn hoặc số lượng nhiều | Giảm cookie payload/count |
| Proxy trả `431` | Request header quá lớn | Giảm cookie và scope |
| Account của user A xuất hiện cho B | Shared cache sai policy/key | Private/no-store, CDN config, authorization |
| `504` sau thanh toán | Gateway timeout, origin có thể đã xử lý | Đối soát operation trước retry |
| Browser JS không thấy Set-Cookie | Forbidden response header | Xem Network/Storage thay vì Fetch headers |
| `419` trên framework | Status tùy ứng dụng, có thể liên quan CSRF/session | Đọc contract framework, không coi là mã chuẩn chung |
| Expires hiển thị lệch giờ địa phương | UI timezone khác GMT | Quy đổi đúng timezone và clock |

### 25.1. Checklist debug theo đúng lớp

1. **URL nào phát Set-Cookie?** Host, Path, HTTPS, redirect?
2. **Cookie được set loại gì?** Session hay persistent? Max-Age/Expires hợp lệ?
3. **Nếu có cả hai:** Max-Age có ưu tiên không? Có bằng 0/âm không?
4. **Kiểm tra đơn vị:** seconds hay milliseconds?
5. **Cookie đã được lưu?** Browser blocked reason/quotas/session restore?
6. **Request sau có Cookie?** Domain/Path/Secure/SameSite/partition/credentials?
7. **Nếu cookie còn và được gửi:** server session/token còn hiệu lực hay đã revoke?
8. **Nếu logout:** server đã invalidate/revoke và browser đã xóa đúng scope?
9. **Nếu sai giữa nhiều tabs/devices:** có refresh, rotation hoặc race không?
10. **Nếu response stale:** xem HTTP Cache-Control/Expires, không trộn với cookie lifetime.
11. **Nếu cross-origin:** CORS preflight, actual request, credentials mode và privacy?
12. **Nếu lỗi mạng:** đã có HTTP status chưa? Không suy từ timeout ra cookie expiration.
13. **Không log credential:** chỉ dùng cookie name, metadata và request ID đã làm sạch.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** `Set-Cookie: theme=dark; Path=/` là session cookie hay persistent cookie?

*Đáp án:* Session cookie vì không có Max-Age/Expires hữu hiệu.

**Câu 2.** `Set-Cookie: locale=vi; Max-Age=3600` có lifetime yêu cầu bao lâu?

*Đáp án:* Khoảng 1 giờ, vì Max-Age tính theo giây.

**Câu 3.** Max-Age trong HTTP là milliseconds hay seconds?

*Đáp án:* Seconds. `Max-Age=30000` không phải 30 giây mà là 30.000 giây.

**Câu 4.** `Max-Age=0` có nghĩa cookie phiên không?

*Đáp án:* Không. Nó biểu thị hết hạn/xóa ngay.

**Câu 5.** `Max-Age=-1` có nghĩa 1 giây trước rồi giữ cookie không?

*Đáp án:* Không. Giá trị âm biểu thị hết hạn ngay theo quy tắc.

**Câu 6.** `Expires=Wed, 09 Jun 2027 10:18:14 GMT` là duration hay timestamp?

*Đáp án:* Timestamp tuyệt đối theo GMT.

**Câu 7.** Nếu cùng có `Max-Age=60` và Expires rất xa tương lai, cookie giữ bao lâu?

*Đáp án:* Khoảng 60 giây; Max-Age hợp lệ được ưu tiên.

**Câu 8.** Nếu `Max-Age=0` và Expires năm sau thì sao?

*Đáp án:* Yêu cầu xóa ngay, vì Max-Age ưu tiên.

**Câu 9.** Một session cookie có chắc bị xóa ngay khi user đóng một tab không?

*Đáp án:* Không. Browser có browsing session/session restore và policy riêng.

**Câu 10.** Cookie persistent có chắc còn đến ngày Expires không?

*Đáp án:* Không. User agent/user có thể xóa sớm hoặc giới hạn thời hạn.

**Câu 11.** GET request mang Cookie có tự kéo dài Max-Age không?

*Đáp án:* Không. Cần Set-Cookie response mới để renew cookie.

**Câu 12.** Cookie SID còn hạn nhưng server session hết TTL, có được cấp quyền không?

*Đáp án:* Không. Backend cần xác minh phiên còn hiệu lực.

**Câu 13.** Server session còn hạn nhưng browser đã xóa cookie SID, request sau có tự được nhận diện không?

*Đáp án:* Không mặc định. Request thiếu SID, cần credential/flow phù hợp.

**Câu 14.** `Cookie: expiresAt=2099-01-01` có bắt server chấp nhận đăng nhập đến 2099 không?

*Đáp án:* Không. Đây là dữ liệu client, không phải expiry được xác minh.

**Câu 15.** Xóa cookie bằng giá trị rỗng mà không có Max-Age/Expires có chắc xóa không?

*Đáp án:* Không. Có thể tạo cookie giá trị rỗng.

**Câu 16.** Xóa `draft` ở Path=/ có chắc xóa bản `draft` Path=/checkout không?

*Đáp án:* Không. Cần đúng cookie identity/scope.

**Câu 17.** Xóa SID ở browser có làm SID cũ bị lộ không thể dùng ở client khác chưa?

*Đáp án:* Không. Cần revoke session/token ở backend.

**Câu 18.** Có Max-Age 30 ngày, backend có được áp dụng idle timeout 30 phút không?

*Đáp án:* Có. Hai cơ chế thời hạn độc lập.

**Câu 19.** JWT `exp` đã qua nhưng cookie chứa JWT còn, server có nhận token không?

*Đáp án:* Không nên. Token validation phải từ chối khi hết hạn.

**Câu 20.** SameSite=Lax có ngăn mọi cross-site GET mang cookie không?

*Đáp án:* Không. Một số top-level navigations dùng safe method có thể được gửi cookie.

**Câu 21.** Cookie host-only từ app.example.com có được gửi tới api.example.com nếu chưa hết hạn không?

*Đáp án:* Không. Domain/host scope vẫn phải khớp.

**Câu 22.** Response 303 có Set-Cookie thì browser có thể xử lý nó không?

*Đáp án:* Có, theo cookie policy; request redirect mới lại chọn Cookie theo URL đích.

**Câu 23.** `Cache-Control: max-age=60` có tự đặt lifetime cookie 60 giây không?

*Đáp án:* Không. Đó là freshness của HTTP response cache, khác Set-Cookie Max-Age.

**Câu 24.** Response `Expires` có đồng nghĩa với cookie Expires không?

*Đáp án:* Không. Một trường điều khiển cache, một attribute điều khiển cookie.

**Câu 25.** `credentials: "include"` có bắt browser gửi cookie hết hạn không?

*Đáp án:* Không. Cookie expiry và các policy khác vẫn áp dụng.

**Câu 26.** cURL gửi cookie được có chứng minh browser third-party iframe cũng gửi không?

*Đáp án:* Không. Browser có chính sách SameSite/third-party/partitioning riêng.

**Câu 27.** HTTP/3 QUIC connection còn mở có kéo dài Max-Age không?

*Đáp án:* Không. Cookie lifetime do user agent và Set-Cookie quyết định.

**Câu 28.** POST timeout, client gửi lại với cùng cookie có chắc không tạo đơn trùng không?

*Đáp án:* Không. Cookie không phải idempotency key/operation ID.

## 27. Ghi nhớ để áp dụng

**Cookie phiên** là cookie không có persistent expiry hữu hiệu; **cookie tồn tại lâu dài** có thời hạn từ Max-Age hoặc Expires. `Max-Age` dùng **giây tương đối**, `Expires` dùng **mốc GMT tuyệt đối**. Khi cùng có hai thuộc tính và Max-Age hợp lệ, **Max-Age được ưu tiên**. `Max-Age=0` hoặc âm yêu cầu hết hạn ngay; để xóa đúng phải xét name, Domain, Path và partition context khi có.

**Cookie lifetime không phải lifetime đăng nhập.** Browser có thể giữ session cookie sau session restore, xóa persistent cookie sớm, hoặc còn cookie trong khi backend đã revoke SID. Hãy kiểm tra server-side session/token expiry, idle/absolute timeouts, rotation và authorization; logout cần thu hồi credential và xóa cookie phù hợp.

**Set-Cookie đi trong response, Cookie đi trong request**; request Cookie không tự làm mới lifetime. `Secure`, `HttpOnly`, `SameSite`, host-only/Domain, Path, partition và credentials mode quyết định bảo mật/phạm vi nhưng **không thay expiry hoặc quyền**. HTTP cache `max-age` và response `Expires` là những cơ chế khác với cookie `Max-Age`/`Expires`.

Khi debug, theo dõi **URL + method + status + Set-Cookie response + cookie jar + Cookie request + server session store**, xét redirect, CORS, cache, content negotiation và lỗi transport. HTTP/1.1/2/3 khác framing nhưng không tự quyết định user session hay làm cookie sống lâu hơn.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie lifecycle, Expires, Max-Age, lưu trữ, domain/path và header Cookie.
- [RFC 6265 — mục 5.2.1 Expires Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.1): parsing Expires.
- [RFC 6265 — mục 5.2.2 Max-Age Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.2): parsing Max-Age và giá trị số nguyên.
- [RFC 6265 — mục 5.3 Storage Model](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.3): expiry, persistent flag và lưu trữ của user agent.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, methods, status, redirects và headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, freshness và Expires response.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Expires/Max-Age precedence, Session cookies, browser restrictions.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookie, session restore và privacy.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS và forbidden response headers.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): server session lifecycle, timeout, rotation và cookie flags.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): chống CSRF với cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): các phiên bản truyền cùng semantics HTTP.
