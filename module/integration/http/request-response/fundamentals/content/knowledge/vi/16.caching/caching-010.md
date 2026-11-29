# Vary và nguy cơ trả nhầm biểu diễn giữa các yêu cầu

Hai người dùng cùng truy cập `GET /catalog`. Người đầu gửi `Accept-Language: vi` và muốn nhận nội dung tiếng Việt; người thứ hai gửi `Accept-Language: en` và muốn nhận tiếng Anh. URL giống nhau, method giống nhau, status có thể đều là `200 OK` — **nhưng biểu diễn (representation) được chọn phải khác nhau**.

Một origin có thể trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
ETag: "catalog-vi-v2"
Content-Type: application/json

{"title":"Danh mục","version":2}
```

Header `Vary: Accept-Language` báo cho HTTP cache rằng **không thể chỉ nhìn URL để chọn stored response cho request sau**. Trước khi tái sử dụng, cache phải so sánh request header `Accept-Language` của request mới với request đã tạo stored response, theo quy tắc matching HTTP. Nếu một CDN lưu phiên bản tiếng Việt rồi trả cho người cần tiếng Anh chỉ vì path `/catalog` giống nhau, đó là **lỗi chọn nhầm biểu diễn (variant mismatch)**.

Mức độ nghiêm trọng tăng mạnh khi biến thể phụ thuộc `Origin`, cookie, phiên đăng nhập hoặc tenant: lựa chọn sai có thể không chỉ hiển thị sai ngôn ngữ mà còn **lộ dữ liệu người dùng khác hoặc phát sai CORS metadata**. `Vary` là **cơ chế lựa chọn representation trong HTTP caching**, nhưng tuyệt đối không phải cơ chế xác thực hoặc phân quyền.

Bài nằm trong chương **Bộ nhớ đệm**, thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Chủ đề trực tiếp ở đây là **“Vary và nguy cơ trả nhầm biểu diễn giữa các yêu cầu”**.

## 1. Mục tiêu học tập và vấn đề thực sự cần giải

Sau bài này, bạn có thể:

1. Giải thích `Vary` là **response header** dùng mô tả request fields ảnh hưởng lựa chọn representation.
2. Phân biệt **primary cache key** (thường method + target URI) với **secondary matching** dựa trên `Vary`.
3. Dự đoán trường hợp cached response có thể reuse khi các request headers **giống, khác hoặc vắng mặt**.
4. Giải thích `Vary: *`, cách cache xử lý nhiều field names, tên header không phân biệt hoa/thường và các chuẩn hóa được phép.
5. Chọn `Vary` hợp lý cho `Accept-Language`, `Accept-Encoding`, `Origin` và những chiều content negotiation khác.
6. Nhận diện nguy cơ **wrong-language**, **wrong-encoding**, **CORS metadata mix-up** và **cross-user/tenant cache leak**.
7. Hiểu vì sao `Vary: Cookie` hay `Vary: Authorization` **không phải giải pháp bảo mật thay `private`/`no-store` và authorization**.
8. Áp dụng `Cache-Control`, `ETag`/`If-None-Match`/`304`, status/method, redirect và cache tuổi cho đúng selected variant.
9. Đọc `curl`, Browser DevTools, `Cache-Status` và origin/edge logs để chẩn đoán Vary mismatch.
10. Thực hành Java HttpServer/HttpClient với bốn variants language × encoding và một response CORS theo Origin.

### 1.1. Ba câu hỏi độc lập của HTTP cache

| Câu hỏi | Ví dụ | `Vary` có giải quyết không? |
| --- | --- | --- |
| **Có được lưu response?** | `no-store`, `private`, `Authorization`, method/status | **Không**; đây là *storage eligibility* |
| **Stored response nào phù hợp request mới?** | Cùng URI nhưng `Accept-Language` khác | **Có**; secondary matching |
| **Stored response đã chọn có được dùng lại lúc này?** | `Age`, `max-age`, `no-cache`, `must-revalidate` | **Không trực tiếp**; đây là *freshness/reuse* |
| **Người gọi có được xem nội dung này?** | User A vs B, tenant và token | **Không**; đây là authentication/authorization |

**Một cached response “fresh” nhưng sai `Vary` vẫn không được dùng cho request khác.** Tương tự, `Vary` matching đúng không biến một response `no-store` thành được phép lưu, không biến user B thành user A và không bỏ qua việc kiểm tra quyền.

### 1.2. Nhìn bằng sơ đồ

```mermaid
flowchart TD
    A["GET /catalog, Accept-Language: vi"] --> O["Origin: chọn representation vi"]
    O --> R["200 body vi, Vary: Accept-Language"]
    R --> C["Cache có thể store entry"]
    B["GET /catalog, Accept-Language: en"] --> K{"Có stored entry đúng URI/method?"}
    C --> K
    K -- "Không" --> F["MISS/forward upstream"]
    K -- "Có" --> V{"Vary fields có match request mới?"}
    V -- "Không: vi vs en" --> F
    V -- "Có" --> T{"Freshness và các policy cho reuse?"}
    T -- "Có" --> H["Có thể dùng stored body"]
    T -- "Không" --> Q["Revalidate/fetch hoặc lỗi theo rules"]
```

Một cache có thể lưu **nhiều variants** dưới cùng primary key. Việc một variant không match **không đồng nghĩa resource không cacheable**; cache có thể chọn variant khác hoặc forward request để lấy representation cần thiết.

## 2. Representation, negotiation và vai trò `Vary`

### 2.1. “Cùng resource” không nhất thiết “cùng bytes”

Một resource `/docs/start` có thể được biểu diễn thành:

- HTML tiếng Việt khi `Accept-Language: vi`.
- HTML tiếng Anh khi `Accept-Language: en`.
- JSON khi `Accept: application/json` (nếu server hỗ trợ).
- HTML gzip khi `Accept-Encoding: gzip`.
- HTML br khi `Accept-Encoding: br`.
- Response với `Access-Control-Allow-Origin` cụ thể tùy `Origin`.

**Representation** là nội dung/metadata của resource được lựa chọn cho một HTTP exchange. `Content-Type`, `Content-Language` và `Content-Encoding` cho biết **biểu diễn đã chọn**; `Vary` cho cache biết **những request header fields nào đã tham gia lựa chọn**.

### 2.2. `Vary` là response field, không phải request chỉ thị cache

```http
GET /docs/start HTTP/1.1
Host: docs.example.test
Accept-Language: vi

HTTP/1.1 200 OK
Vary: Accept-Language
Content-Language: vi
Cache-Control: public, max-age=120
```

- **Request** mang `Accept-Language`, gợi ý khả năng/lựa chọn của client.
- **Origin response** mang `Vary`, mô tả chiều negotiation.
- **HTTP cache** dùng Vary field names để kiểm tra request sau có matching với request đã gắn với stored response hay không.
- **Client** vẫn cần hiểu `Content-Language`/body phù hợp; Vary không bắt origin phục vụ mọi ngôn ngữ được yêu cầu.

Nếu request tự thêm `Vary: Accept-Language`, **đó không phải authoritative response policy**. Nguồn tạo response phải phát `Vary` đúng theo cơ chế lựa chọn thực tế.

### 2.3. `Vary` không chứa các giá trị variant

```http
Vary: Accept-Language, Accept-Encoding
```

Header này chứa **tên request fields**, không chứa:

```text
Vary: vi, gzip     # SAI: không phải tên header fields
```

Các giá trị `vi`/`gzip` nằm trong **request đã tạo stored response** và được cache dùng khi so request mới. `Vary` chỉ liệt kê request headers cần đối chiếu.

### 2.4. Đừng nhầm `Vary` và `Content-Language`

```http
Content-Language: vi
Vary: Accept-Language
```

`Content-Language: vi` mô tả ngôn ngữ của selected representation; `Vary: Accept-Language` mô tả request field tạo sự khác biệt.

Một origin có thể trả tiếng Anh mặc định dù request không gửi `Accept-Language`; khi đó nên nghĩ về **một variant riêng cho request absent header**. Không tự coi “không gửi header” và “gửi en” luôn matching chỉ vì cả hai hiện tại cho body tiếng Anh.

### 2.5. Khi nào không cần `Vary`?

Nếu origin trả **chính xác cùng selected representation và headers có ý nghĩa cache** cho mọi giá trị của một request header, không cần liệt kê header đó chỉ để trang trí. Ví dụ endpoint `/health` luôn trả JSON cố định, không có content negotiation, không nên thêm `Vary: User-Agent` chỉ vì có User-Agent.

Ngược lại, nếu resource thật sự thay đổi representation theo `Accept-Encoding` mà response thiếu `Vary: Accept-Encoding`, một cache có thể chọn nhầm gzip bytes cho request không chấp nhận gzip. **Phát Vary đúng phản ánh selection logic thực**.

## 3. Primary key và secondary matching: cách cache chọn entry

### 3.1. Primary key trước, `Vary` sau

HTTP caching mô tả primary cache key thường gồm **method và target URI**. Trong nhiều implementations, GET là trường hợp phổ biến, và key có thể bao gồm scheme/authority/path/query như một URI đầy đủ. Đừng tự rút key còn pathname rồi bỏ query/scheme/host.

Ví dụ:

```text
GET https://api.example.test/catalog?page=1
GET https://api.example.test/catalog?page=2
GET https://other.example.test/catalog?page=1
```

Đây là các target URIs khác nhau. `Vary` **không thay thế** primary key và **không làm query string tự bị bỏ qua**.

Một cache có thể áp custom key/partitioning được phép, nhưng phải bảo đảm không đánh đồng những requests cho representations hoặc security contexts khác nhau.

### 3.2. Secondary matching dựa trên request đã tạo stored response

Giả sử cache lưu:

```text
Primary key:
  GET https://api.example.test/catalog

Stored request fields:
  Accept-Language: vi
  Accept-Encoding: gzip

Stored response:
  Vary: Accept-Language, Accept-Encoding
  ETag: "catalog-vi-gzip-v2"
  Content-Language: vi
  Content-Encoding: gzip
```

Request mới:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
```

Có thể **Vary-match** nếu cache thực hiện đúng các quy tắc field comparison và các ràng buộc khác. Nếu request mới thay `Accept-Language: en`, `Vary` không match và không được reuse stored vi body.

### 3.3. Một URI có thể có nhiều stored variants

| Variant | Stored request `Accept-Language` | Stored request `Accept-Encoding` | Body metadata |
| --- | --- | --- | --- |
| A | `vi` | `gzip` | Tiếng Việt, gzip |
| B | `vi` | không có | Tiếng Việt, identity |
| C | `en` | `gzip` | Tiếng Anh, gzip |
| D | `en` | không có | Tiếng Anh, identity |

Hai request fields với hai lựa chọn mỗi field tạo tối đa bốn combinations trong ví dụ này. Với hàng chục ngôn ngữ, encodings, A/B tests và header values khác, số variants có thể tăng mạnh.

**“Một URI” không phải “một cached response duy nhất”.** Ngược lại, không phải mọi cache phải lưu tất cả variants; cache có quyền từ chối lưu/evict theo policy và tài nguyên.

### 3.4. Freshness là điều kiện sau matching

Giả sử cache có **variant A fresh** và **variant C stale**. Request en+gzip phải chọn **variant C** hoặc fetch/revalidate phù hợp; không được trả A chỉ vì A còn fresh.

```text
Request: GET /catalog, Accept-Language: en, Accept-Encoding: gzip

A: vi + gzip, fresh  -> KHÔNG matching Vary
C: en + gzip, stale  -> matching nhưng phải xét validation/stale rules
```

`Date`, `Age`, `Expires` và `Cache-Control` chỉ giúp quyết định **có được dùng selected variant hay không**, không biến variant A thành C.

### 3.5. Cache key và fingerprinting không phải chuyện nhỏ

Một custom CDN key kiểu:

```text
cacheKey = pathOnly
```

bỏ `scheme`, `host`, query params và mọi variation có thể gây sai representation. Một key khác:

```text
cacheKey = URI + raw Authorization token + all Cookie headers
```

có thể làm **cardinality bùng nổ**, ghi secrets vào logs/metadata và vẫn **không thay authorization**. Không khuyến khích hai cách trên. Thiết kế key phải dựa vào representation contract, trusted identity partitioning và quy tắc HTTP.

## 4. Quy tắc matching `Vary`: những chi tiết hay bị bỏ qua

### 4.1. Phải đối chiếu **từng request field** được Vary liệt kê

Response:

```http
Vary: Accept-Language, Accept-Encoding
```

Để stored response match request mới, cả hai chiều phải phù hợp theo HTTP field-matching rules. Không thể chỉ match ngôn ngữ rồi bỏ encoding. Không thể chọn variant có ETag giống nhau mà bỏ Vary, vì ETag không thay cơ chế lựa chọn variant.

| Stored request | Request mới | Có thể match? | Giải thích |
| --- | --- | --- | --- |
| `vi` / `gzip` | `vi` / `gzip` | Có | Cùng hai dimensions, nếu các conditions khác hợp lệ |
| `vi` / `gzip` | `en` / `gzip` | Không | Khác language |
| `vi` / `gzip` | `vi` / không có encoding | Không theo so sánh thông thường | Khác presence/value của Accept-Encoding |
| không có language / `gzip` | không có language / `gzip` | Có | Cả hai không có field language |
| không có language / `gzip` | `en` / `gzip` | Không mặc định | Absent không tự tương đương en |
| `vi` / không có encoding | `vi` / `gzip;q=0` | Không mặc định | Vắng header khác header hiện diện |

Bảng dùng requests đơn giản, không dùng những phép normalization đặc biệt. Trong production, matching có thể áp **các phép chuẩn hóa được HTTP cho phép** trước khi so sánh; không được tự chuẩn hóa theo cảm tính.

### 4.2. Tên header không phân biệt hoa/thường

```http
Vary: accept-language, ACCEPT-ENCODING
```

Tên HTTP fields là case-insensitive. Do đó `accept-language` và `Accept-Language` chỉ cùng một request field. Không tạo hai dimensions chỉ vì khác chữ hoa/thường. HTTP/2 và HTTP/3 chuẩn hóa tên fields thành lowercase trên wire, nhưng semantics Vary không đổi.

### 4.3. Header vắng mặt: một trường hợp riêng

Stored response được tạo khi request:

```http
GET /catalog HTTP/1.1
Host: api.example.test
```

không có `Accept-Language`, origin trả default English và `Vary: Accept-Language`. Request mới có:

```http
Accept-Language: en
```

**Đừng tự coi hai requests là variant matching** chỉ vì origin có thể chọn English cho cả hai. Matching vắng/mặt và semantic normalization phải theo HTTP rules. Vắng field trong cả hai requests có thể match; hiện diện ở một bên nhưng vắng ở bên kia thông thường không match.

### 4.4. Giá trị header có thể được chuẩn hóa, nhưng có giới hạn

HTTP caching cho phép một số biến đổi khi kiểm tra Vary matching, chẳng hạn:

- Thêm/bỏ optional whitespace nơi semantics không đổi.
- Kết hợp nhiều field lines cùng tên theo quy tắc của field đó.
- Chuẩn hóa được **field definition** cho phép và được cache hiểu, ví dụ những giá trị list có thể được chuẩn hóa theo semantics phù hợp.

**Không được mặc định mọi header values đều case-insensitive hoặc mọi list items có thể đảo thứ tự.** `Accept-Language` có quality weights; `Accept-Encoding` có preference/coding semantics; `Origin` mang scheme/host/port; `Cookie` có session context. Nếu cache không hiểu phép biến đổi là tương đương, phương án an toàn thường là không match và fetch/validate variant phù hợp.

### 4.5. Hai dòng `Vary` và thứ tự names

Response có thể có:

```http
Vary: Accept-Language
Vary: Accept-Encoding
```

hoặc combined form:

```http
Vary: Accept-Language, Accept-Encoding
```

Về ý nghĩa, cả hai nêu hai request fields; cache phải xử lý field-list semantics theo HTTP. Thứ tự liệt kê names không phải cách đặt ưu tiên “language trước encoding” để bỏ qua field thứ hai.

### 4.6. `Vary: *` có ý nghĩa đặc biệt

```http
HTTP/1.1 200 OK
Vary: *
Cache-Control: public, max-age=300
```

Dấu `*` nghĩa origin không thể hoặc không muốn mô tả các dimensions selection bằng danh sách fields. Theo HTTP caching rules, **Vary matching luôn thất bại** đối với `Vary: *`: một cache không được dùng stored response đó để đáp request khác theo cách thông thường.

**Phân biệt cẩn thận:**

- `Vary: *` **không đồng nghĩa chính xác `Cache-Control: no-store`**. Nó ngăn reuse vì selection matching không thể thành công, chứ không phải một storage prohibition giống `no-store`.
- `max-age=300` không biến `Vary: *` thành variant match được.
- Không dùng `Vary: *` thay authorization, no-store hoặc purge.
- Đặt `Vary: *` bừa bãi làm giảm khả năng HTTP cache reuse.

### 4.7. Vary có thể thay đổi theo response

Origin từng trả:

```http
Vary: Accept-Language
```

sau deploy lại trả:

```http
Vary: Accept-Language, Accept-Encoding
```

Cached entries với metadata cũ có thể còn được dùng theo constraints của chúng cho tới khi được cập nhật, hết fresh, purge hoặc gặp validation/new response phù hợp. **Sửa origin response header không tự cập nhật tất cả stored entries đang fresh ở browser/CDN**.

Khi thay đổi negotiation logic, hãy nghĩ tới versioning/invalidation, cache rules và rollout tests ở các variants hiện có.

### 4.8. Vary không nhất thiết phải liệt kê mọi header trong request

Ví dụ:

```http
GET /catalog HTTP/1.1
Host: api.example.test
User-Agent: ExampleClient/1.0
Accept-Language: vi
Accept-Encoding: gzip
X-Request-Id: demo-123
```

Nếu origin chỉ thay representation theo language và encoding, Vary thích hợp có thể là:

```http
Vary: Accept-Language, Accept-Encoding
```

Không nên thêm `User-Agent` hoặc `X-Request-Id` chỉ vì chúng có mặt. `Vary` nên phản ánh **fields thực sự ảnh hưởng selection**; thêm quá nhiều chiều làm giảm HIT và tăng storage/metadata.

## 5. `Accept-Language`: sai một biến thể có thể thành sai nội dung

### 5.1. Content negotiation bằng ngôn ngữ

Hai requests:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi
```

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: en
```

Origin:

```http
HTTP/1.1 200 OK
Content-Language: vi
Vary: Accept-Language
Cache-Control: public, max-age=120
Content-Type: text/html; charset=utf-8

<h1>Hướng dẫn</h1>
```

Một response en tương ứng có `Content-Language: en` và body tiếng Anh. Nếu CDN chỉ key theo URL, client en có thể nhận trang vi (hoặc ngược lại). Đây là lỗi biến thể, ngay cả khi cả hai đều là public content.

### 5.2. Quality values: đừng lấy substring máy móc

Request thực có thể là:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.6
```

Header này diễn đạt preference weights, không chỉ một string ngắn. Một server production cần xử lý syntax/selection semantics, fallback và locale policy phù hợp. Không dùng `header.contains("vi")` làm parser chính xác: nó có thể gặp values khác ý nghĩa, whitespace, q-values và regional subtags.

Trong Java lab ở phần sau, để dễ quan sát cache matching, **chúng ta cố ý chỉ dùng hai giá trị exact `vi` và `en`** và công bố rõ parser hạn chế. Không dùng demo đó để claim hỗ trợ đầy đủ HTTP language negotiation.

### 5.3. Default language khi không gửi header

```http
GET /help HTTP/1.1
Host: docs.example.test
```

Origin có thể chọn English default. Vẫn cần response `Vary: Accept-Language` nếu selection có phụ thuộc Accept-Language trên những requests khác. Cache phải theo dõi **absence** của field trong original request, không tự coi absent matching English cho mọi trường hợp.

### 5.4. Ngôn ngữ ở URI hay header?

Hai thiết kế:

```text
/help?lang=vi
/help?lang=en
```

và:

```text
/help
Accept-Language: vi hoặc en
```

Với query-based URLs, target URI đã khác nên primary cache key có thể phân biệt. Với header-based negotiation, **Vary** thường là chiều secondary matching thiết yếu.

Dù vậy, nếu cả URI query **và** request header cùng ảnh hưởng representation, origin phải chọn contract nhất quán và cache key phù hợp. Đừng tự bỏ `?lang=vi` khỏi key vì nghĩ đã có Vary.

### 5.5. User language preference qua cookie có khác?

Một ứng dụng có thể lấy ngôn ngữ từ `Cookie: locale=vi` thay vì `Accept-Language`. Nếu response public-cacheable và selection phụ thuộc Cookie, một CDN cần chính sách key/partitioning phù hợp; `Vary: Accept-Language` **không bao quát logic cookie**.

Tuy nhiên, `Vary: Cookie` có thể tạo cực nhiều variants và có rủi ro session metadata. Thường hiệu quả hơn là **đưa lựa chọn ngôn ngữ vào URL đã được chuẩn hóa**, tách cookie cá nhân khỏi public representation hoặc dùng policy không shared-cache nếu body personalized.

### 5.6. Cách test regression

| Request | Dự kiến | Sai phạm cần bắt |
| --- | --- | --- |
| `Accept-Language: vi` | `Content-Language: vi` và body vi | Body en |
| `Accept-Language: en` | `Content-Language: en` và body en | Body vi |
| Không gửi Accept-Language | Default theo origin contract | Reuse bất kỳ variant không matching |
| `Accept-Language: vi-VN,...` | Negotiation đúng theo server thực | Parser substring nhận sai |
| Lặp requests vi/en xen kẽ | Không trộn variants | Edge key chỉ URI |
| Sau đổi content ETag vi | Revalidate đúng vi | Dùng ETag/304 của en |
| Mỗi response GET cacheable | `Vary` nhất quán | Có nhánh thiếu Vary |

## 6. `Accept-Encoding`: variant sai có thể không giải mã được

### 6.1. Representation gzip và identity

Client A:

```http
GET /bundle.js HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Origin/CDN có thể trả:

```http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
ETag: "bundle-gzip-v12"
Content-Type: application/javascript
```

Client B không gửi `Accept-Encoding: gzip`, có thể muốn/nhận representation identity:

```http
HTTP/1.1 200 OK
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
ETag: "bundle-identity-v12"
Content-Type: application/javascript
```

**Không được** trả compressed bytes `gzip` cho client không chấp nhận coding đó chỉ vì cùng URI và cached body fresh.

### 6.2. `Content-Encoding` khác `Accept-Encoding`

- `Accept-Encoding`: request cho biết codings client có thể nhận/ưu tiên.
- `Content-Encoding`: response metadata mô tả coding đã áp dụng lên selected representation.
- `Vary: Accept-Encoding`: cache phải so chiều negotiation đó trước reuse.

HTTP/2 HPACK và HTTP/3 QPACK nén **headers trên wire**, không phải `Content-Encoding: gzip` của JSON/HTML body. Đừng thấy h2/h3 là bỏ Vary encoding.

### 6.3. Identity và gzip có thể khác bytes, khác strong ETag

`gzip` là transformation của representation bytes. Nếu strong ETags được dùng cho selected coded representations, origin phải quản lý validators phù hợp: **không tái sử dụng bừa một strong ETag cho hai byte representations khác nhau**.

```http
ETag: "bundle-identity-v12"
```

và:

```http
ETag: "bundle-gzip-v12"
```

là một thiết kế minh họa dễ kiểm thử. Weak validators có semantics khác, nhưng không có nghĩa mọi byte-range requests có thể ghép lẫn gzip và identity.

### 6.4. `gzip;q=0` nghĩa gì?

```http
Accept-Encoding: gzip;q=0, identity;q=1
```

`gzip;q=0` diễn đạt coding gzip **không được chấp nhận**. Một server không được dùng `header.contains("gzip")` rồi trả gzip bytes; phải parse quality values và negotiation. Ở Java lab, để tránh ngộ nhận, demo chỉ chấp nhận giá trị **exact** `Accept-Encoding: gzip`; các values còn lại được xử lý theo mô hình đơn giản, **không phải implementation đầy đủ của Accept-Encoding**.

### 6.5. Compression ở reverse proxy có thể thay Vary cần thiết

Origin có thể trả identity JSON, nhưng CDN/reverse proxy tự động gzip nếu client hỗ trợ. Lúc đó chính intermediary đã tạo **different coded representations** và phải đảm bảo response metadata, cache variants, ETag và downstream negotiation phù hợp.

Nếu CDN cache key bỏ Accept-Encoding nhưng cũng nén/giải nén có kiểm soát trước khi trả, implementation có thể tối ưu theo representation model riêng; **không tự kết luận một CDN vi phạm chỉ vì internal key không chứa raw string gzip**, mà phải kiểm tra bytes/status/metadata/HTTP semantics cuối cùng.

### 6.6. Vary mismatch và partial content

Một client yêu cầu `Range: bytes=0-999` trên resource lớn. Cached `206 Partial Content` có thể liên quan strong validators và content coding; không ghép partial bytes từ variants có encoding khác nhau hoặc ETags không phù hợp. `Vary` matching đúng là điều kiện cần trước khi dùng stored partial representation.

## 7. `Vary: Origin` và CORS: nhầm variant có thể làm sai quyền đọc trong browser

### 7.1. Dynamic `Access-Control-Allow-Origin`

Giả sử một public API cho phép JavaScript từ **hai web origins**:

```text
https://app-a.example.test
https://app-b.example.test
```

Khi request:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Origin: https://app-a.example.test
```

Origin API có thể trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Access-Control-Allow-Origin: https://app-a.example.test
Vary: Origin
Content-Type: application/json

{"category":"public"}
```

Khi browser từ app B gọi, origin có thể trả `Access-Control-Allow-Origin: https://app-b.example.test` thay vì app A. **Body JSON giống nhau, nhưng response metadata khác nhau theo request Origin** — vì thế vẫn có biến thể cần cache phân biệt hoặc cơ chế đảm bảo CORS metadata đúng ở hop trả xuống.

### 7.2. Cache key chỉ URL khiến gì xảy ra?

Một CDN cache response có `Access-Control-Allow-Origin: https://app-a.example.test` rồi dùng nó cho app B nếu không xét `Origin`. Có thể dẫn tới:

- App B nhận response nhưng **browser CORS kiểm tra thất bại**, làm API không sử dụng được mặc dù backend trả `200`.
- Một origin không được cho phép có thể nhận metadata CORS sai nếu cache key/normalization hỏng.
- Bất đồng giữa CDN logs, browser console và origin logs: CDN báo cache HIT nhưng JavaScript bị browser chặn.
- Nghiêm trọng hơn nếu hệ thống echo Origin không có allowlist, dùng credentials và cache behavior không kiểm soát: CORS misconfiguration có thể góp phần làm lộ dữ liệu khi kết hợp thiếu authentication/authorization controls.

**`Vary: Origin` là một biện pháp đúng khi response lựa chọn header CORS theo Origin**; nhưng không thay server-side allowlist hoặc access control.

### 7.3. `Access-Control-Allow-Origin: *` khác dynamic echo

Nếu resource thật sự công khai, không dùng credentialed CORS và origin luôn phát:

```http
Access-Control-Allow-Origin: *
```

thì nội dung `Access-Control-Allow-Origin` không đổi theo `Origin`. Trong trường hợp này `Vary: Origin` có thể không cần chỉ để mô tả CORS header selection. Nhưng nếu origin **đôi khi** trả wildcard, **đôi khi** echo/không cho phép tùy Origin, phải quản lý variations đúng.

**Không dùng wildcard để cấp quyền đọc credentialed responses**, và không xem CORS là bằng chứng authentication. Browser CORS checks không tự bảo vệ API khỏi các HTTP clients khác ngoài browser.

### 7.4. Dynamic Origin allowlist an toàn phải có gì?

1. Parse `Origin` theo đúng origin semantics: scheme + host + port và các rules liên quan.
2. Chỉ cho phép những web origins thực sự được cấu hình, không dùng substring như `endsWith("example.test")` một cách thiếu chặt chẽ.
3. Nếu allowlist match, phát đúng `Access-Control-Allow-Origin` tương ứng.
4. Nếu response thay metadata theo `Origin` và có thể được shared-cache, phát `Vary: Origin`.
5. Với credentialed requests, cấu hình `Access-Control-Allow-Credentials` và cookie/auth controls đúng; không coi CORS là authorization.
6. Đọc cached variants tại CDN và thử request có `Origin` **khác/không có**.
7. Chú ý opaque Origin `null` và các trường hợp preflight nếu có.
8. Không đưa raw token/cookie vào URLs để “tiện cache key”.

### 7.5. Preflight cache khác HTTP response cache

CORS preflight thường là `OPTIONS` có các request fields:

```http
OPTIONS /v1/items HTTP/1.1
Host: api.example.test
Origin: https://app-a.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

Browser có cơ chế **CORS-preflight cache** riêng với `Access-Control-Max-Age`, không đồng nhất với HTTP caching của `GET`. Không giải quyết mọi preflight issue bằng `Cache-Control: max-age` trên response GET, và không xem `Vary: Origin` của GET là cache-key đầy đủ cho preflight. Nếu một HTTP intermediary có lưu OPTIONS trong các điều kiện riêng, cần xem method/response semantics và header dimensions thích hợp, không đánh đồng với GET.

### 7.6. Test CORS với curl chưa chứng minh browser cho đọc

```bash
curl -i \
  -H 'Origin: https://app-a.example.test' \
  https://api.example.test/public/catalog
```

`curl` có thể hiển thị response headers và body, nhưng **không tự áp browser CORS checks như JavaScript fetch**. Dùng curl để đọc `Vary`/`Access-Control-Allow-Origin`, kết hợp Browser DevTools để kiểm chứng tác động trong browser. Kết quả HTTP `200` qua curl không chứng minh một web origin bất kỳ được phép truy cập response qua browser JavaScript.

## 8. `Vary: Cookie` và `Vary: Authorization` không phải cơ chế bảo mật

### 8.1. Mức độ nguy hiểm khi dữ liệu thuộc người dùng

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Authorization
Content-Type: application/json

{"user":"A","account":"demo"}
```

Một developer có thể nghĩ: “Đã Vary theo Authorization nên CDN sẽ không bao giờ trả user A cho B”. Kết luận này **không đủ an toàn**:

- `Vary` chỉ là **HTTP request-header matching** trong cache, không kiểm chứng bearer token thuộc user nào.
- Response `public` có thể mở shared caching cho authorized exchanges trong những điều kiện được chuẩn cho phép.
- Một reverse proxy/CDN có thể dùng custom cache key sai, bỏ Vary, normalize sai hoặc reuse response ở một tầng khác.
- Token có thể bị log/cache key metadata làm lộ bí mật nếu cấu hình không cẩn thận.
- Token rotation, logout, revoke quyền và tenant isolation không được Vary tự giải quyết.
- Nếu origin auth sai, cache matching đúng cũng không sửa được việc trả body của user khác.

**Nếu response có dữ liệu theo user/tenant, mặc định thiết kế tránh shared caching trừ khi đã có mô hình phân tách và kiểm toán rõ ràng.**

### 8.2. `private` và `no-store` giải quyết những câu hỏi khác

```http
Cache-Control: private, no-cache
Vary: Authorization
ETag: "profile-user-a-v7"
```

Một private browser cache có thể lưu nếu đủ điều kiện, nhưng shared cache **không được lưu full unqualified private response**. `no-cache` yêu cầu validation trước reuse. `Vary: Authorization` có thể thêm chiều request matching ở private cache; **không biến nó thành shared-cache-safe**.

Nếu response quá nhạy cảm để browser lưu:

```http
Cache-Control: no-store
```

HTTP caches không được store. Không cần dùng `Vary: Authorization` như một phương tiện “mã hóa” dữ liệu. Server-side authentication/authorization và client state hygiene vẫn bắt buộc.

### 8.3. `Vary: Cookie` gây variant explosion

Cookie header thường gồm nhiều cookie không liên quan representation:

```http
Cookie: session=demo-a; theme=dark; analytics=abc; ab_bucket=2
```

Nếu response mang `Vary: Cookie`, những requests có tracking cookies khác nhau có thể tạo rất nhiều combinations, giảm cache HIT và làm tăng metadata/storage. Với nội dung thật sự public, cân nhắc thiết kế **path/query đã version hóa hoặc chuẩn hóa** cho các variations có ý nghĩa; không nhét toàn bộ Cookie vào shared cache key nếu không có yêu cầu.

**Không log nguyên Cookie hoặc Authorization** để debug Vary cache keys; dùng redaction/opaque IDs theo chính sách bảo mật.

### 8.4. `Set-Cookie` không tự cấm caching theo HTTP một cách tuyệt đối

`Set-Cookie` trong response không là một `Cache-Control: no-store` ngầm định phổ quát. CDN vendors có thể bypass theo mặc định, nhưng behavior khác nhau. Nếu một cached response cá nhân có `Set-Cookie` được phát lại cho người dùng khác, hậu quả có thể nghiêm trọng.

Vì vậy phải phân loại body và response metadata: login/session-specific responses thường dùng `no-store` hoặc policy private phù hợp, không hy vọng mọi caches đều “đoán” ý định từ cookie.

### 8.5. CORS và authorization là hai ranh giới khác nhau

Một response:

```http
Access-Control-Allow-Origin: https://app-a.example.test
Vary: Origin
```

không tự xác minh người dùng. Nó điều khiển **web browser cross-origin read restrictions** trong các tình huống CORS. Authorization phải được kiểm tra tại application/server/API gateway. Ngược lại, một API có auth đúng vẫn có thể làm browser app gặp lỗi nếu `Vary: Origin`/ACAO sai.

### 8.6. Tenant isolation không chỉ là Vary theo `X-Tenant-Id`

Một request:

```http
GET /reports/latest HTTP/1.1
Host: api.example.test
X-Tenant-Id: tenant-a
```

không có nghĩa `X-Tenant-Id` do client gửi là trusted identity. Nếu origin tin header không được gateway xác thực và CDN key theo raw value, attacker có thể điều khiển lựa chọn tenant.

Phải dùng **authenticated tenant context** tại trust boundary, rồi thiết kế cache partitioning tương ứng hoặc không shared-cache resource. `Vary: X-Tenant-Id` không cấp quyền và không xác minh nguồn của header.

### 8.7. Chọn nhầm variant là một sự cố bảo mật khi có PII

Nếu CDN trả profile của user A cho user B, dù vì missing Vary, key normalization sai hoặc auth forwarding lỗi, hãy xử lý như **security incident**: tạm bypass cache route, purge entries có liên quan, phân tích phạm vi ảnh hưởng, sửa authorization/response policy, thêm tests nhiều identities.

Đừng tiếp tục tối ưu HIT ratio trên một route đang có nguy cơ cross-user leakage.

## 9. `Vary` không thay `Cache-Control`, freshness hay validators

### 9.1. Vary-match không đồng nghĩa cacheable

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: no-store
Content-Language: vi

{"title":"Danh mục"}
```

Dù request mới cũng có `Accept-Language: vi`, cache **không được lưu** response `no-store`. Matching rules chỉ có ý nghĩa khi có stored response hợp lệ.

### 9.2. `private` giới hạn shared storage

```http
Cache-Control: private, max-age=60
Vary: Accept-Language
```

Browser/private cache có thể store và chọn variant theo language, nếu đủ điều kiện. Shared cache không được store full unqualified private response. `Vary` không override `private`.

### 9.3. `no-cache` cho store, nhưng buộc validation

```http
Cache-Control: public, no-cache
Vary: Accept-Language
ETag: "catalog-vi-v2"
```

Một CDN có thể lưu variant vi nếu eligible, nhưng trước reuse phải **successful validation**. Với request en, trước tiên cần match variant en: **không được dùng validator của vi để coi en đã validated**.

### 9.4. `max-age` và `Age` áp dụng cho selected variant

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 30
Cache-Control: public, max-age=120
Vary: Accept-Language
```

Nếu request mới match variant, current age khoảng 30 giây có thể fresh. Nếu không match `Vary`, TTL còn ~90 giây **không cấp quyền dùng bản này**.

Độ tuổi response và freshness lifetime phải được tính theo HTTP caching rules, không chỉ `max-age−Age` trong mọi trường hợp nhiều hops/clock skew. Và entry fresh nhưng chưa thỏa request `Cache-Control: no-cache` vẫn cần validation.

### 9.5. `must-revalidate` không sửa selection sai

```http
Cache-Control: public, max-age=60, must-revalidate
Vary: Accept-Language
```

Khi variant đã stale, cache phải successful validation trước reuse theo restriction. Nhưng **ngay cả lúc fresh**, nó vẫn phải match đúng Vary. `must-revalidate` không có nghĩa “cache sẽ kiểm tra ngôn ngữ/tenant ở origin trước mọi HIT”.

### 9.6. `Vary: *` với max-age dài

```http
Cache-Control: public, max-age=86400
Vary: *
```

`max-age` không làm Vary-match thành công. Cache không được dùng stored response này cho request tiếp theo theo cơ chế reuse thường. Nhưng `Vary: *` **không phải equivalent no-store**, không phải invalidation API.

### 9.7. Bộ lọc tổng thể để reuse

```mermaid
flowchart TD
    A["HTTP request tới cache"] --> B{"Có stored response với primary key phù hợp?"}
    B -- "Không" --> M["MISS: forward/fetch"]
    B -- "Có" --> C{"Storage scope và auth policy hợp lệ?"}
    C -- "Không" --> M
    C -- "Có" --> D{"Vary fields match request đã lưu?"}
    D -- "Không" --> M
    D -- "Có" --> E{"Request/response directives cho reuse?"}
    E -- "Không" --> V["Validate/fetch hoặc lỗi theo rules"]
    E -- "Có" --> F{"Response fresh theo Age/lifetime?"}
    F -- "Có" --> H["Có thể trả stored response"]
    F -- "Không" --> S{"Stale allowance hợp lệ?"}
    S -- "Có" --> T["Có thể serve stale theo policy"]
    S -- "Không" --> V
```

Sơ đồ là khái niệm; thực tế các checks có thể phối hợp và thứ tự triển khai khác nhau, nhưng **không được bỏ qua một điều kiện bắt buộc** chỉ vì điều kiện khác đã đạt.

## 10. Revalidation: `ETag`, `304` và Vary phải nói về cùng một representation

### 10.1. Ba variants có thể có ba validators

Giả sử cùng `GET /catalog`:

| Stored variant | Request tạo variant | `ETag` |
| --- | --- | --- |
| Việt, gzip | `Accept-Language: vi` + `Accept-Encoding: gzip` | `"catalog-vi-gzip-v3"` |
| Việt, identity | `Accept-Language: vi`, không có Accept-Encoding | `"catalog-vi-identity-v3"` |
| Anh, gzip | `Accept-Language: en` + `Accept-Encoding: gzip` | `"catalog-en-gzip-v3"` |

Cả ba có thể có:

```http
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=60
```

Nhưng **conditional request phải ứng với selected representation**, không đơn thuần URI.

### 10.2. Conditional GET đúng cho variant vi+gzip

Stored response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
ETag: "catalog-vi-gzip-v3"
```

Khi stale, cache có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept-Language: vi
Accept-Encoding: gzip
If-None-Match: "catalog-vi-gzip-v3"
```

Origin xác nhận unchanged:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-gzip-v3"
```

`304` **không mang representation content**. Cache cập nhật metadata của stored response **đúng variant** theo HTTP rules, rồi có thể dùng stored encoded body nếu còn các conditions phù hợp.

### 10.3. Không dùng ETag của vi để kiểm tra en

Sai lầm:

```text
Request mới: Accept-Language=en, Accept-Encoding=gzip
Stored body: vi, gzip
Stored ETag: "catalog-vi-gzip-v3"

Cache forward: If-None-Match: "catalog-vi-gzip-v3"
Cache nhận: 304 hoặc status nào đó
Cache trả: body vi cho request en
```

Cache đã sai **ngay ở bước variant selection**. Không có status `304` nào có thể tự “hợp thức hóa” việc dùng body khác ngôn ngữ khi selection/validator không phù hợp. Origin cũng phải chọn representation đúng trước khi đánh giá preconditions.

### 10.4. `304` và response `Vary` thay đổi

Giả sử sau deploy, server bắt đầu biến thể theo `Accept-Encoding` nhưng trước đây chỉ theo `Accept-Language`. Cache có thể nhận `304` với metadata khác trước.

**Không áp một phép merge headers tùy ý rồi dùng lại mọi stored variant.** Caches phải tuân các rules về updating stored responses sau validation, bao gồm identifier/ETag matching, fields được cập nhật, representation selection và Cache-Control. Một response `304` không phải tuyên bố “mọi variant của URI này đều unchanged”.

Trong rollout lớn, purge/versioning và regression tests giúp tránh các stored entries theo negotiation contract cũ tiếp tục được chọn không phù hợp.

### 10.5. Strong/weak ETag và content codings

`ETag: "v1"` là strong validator; `ETag: W/"v1"` là weak validator. `If-None-Match` trong conditional GET áp dụng weak comparison theo HTTP semantics. Khi byte-level identity và Range/`If-Range` quan trọng, weak validators có giới hạn.

Gzip bytes khác identity bytes; một cách dễ an toàn để học là **strong ETag khác nhau theo encoding**. Một implementation thực có thể dùng weak validators và representation semantics hợp lệ, nhưng không lấy cùng một strong ETag cho compressed và uncompressed bytes bất chấp các quy tắc.

### 10.6. `Last-Modified` và content variants

Nếu origin dùng `Last-Modified`/`If-Modified-Since`, nó vẫn phải chọn representation theo Vary. Một timestamp chung giữa ngôn ngữ/encoding có thể không đủ làm strong identity, dù HTTP có semantics cho validator thời gian.

Nếu request gửi cả `If-None-Match` và `If-Modified-Since`, server phải áp **precondition precedence** của HTTP. Không tự đánh giá “một trong hai match thì 304” bất kể quy tắc.

### 10.7. Origin trả `200` mới sau validation

Nếu version đổi và origin trả:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-en-gzip-v4"
Content-Language: en
Content-Encoding: gzip
```

cache phải xử lý representation mới đúng key/scope/metadata. Không tiếp tục phục vụ stale variant cũ chỉ vì body có cùng path.

### 10.8. 304 ở origin nhưng 200 ở client

```mermaid
sequenceDiagram
    participant B as Browser không có stored body
    participant C as CDN giữ variant vi+gzip
    participant O as Origin
    B->>C: GET /catalog, vi + gzip
    C->>C: Match đúng primary key và Vary
    C->>O: GET vi+gzip + If-None-Match v3
    O-->>C: 304, Vary và ETag phù hợp
    C->>C: Update metadata đúng stored variant
    C-->>B: 200 + stored gzip body
```

Không mâu thuẫn nếu CDN nhận `304` rồi trả `200` cached body cho client chưa có stored copy. Nếu browser có stored body của đúng variant, browser có thể tự xử lý 304. **Phải phân biệt upstream và downstream HTTP exchanges**.

## 11. Methods, status, redirect và HTTP versions không bỏ qua Vary

### 11.1. GET là ví dụ chính, nhưng method vẫn thuộc cache identity

| Method/status | Điều đáng chú ý |
| --- | --- |
| `GET 200` | Trường hợp phổ biến lưu full representations và Vary matching |
| `HEAD 200` | Không có body; metadata có thể liên quan stored GET theo điều kiện |
| `GET 206` | Partial representations cần quản lý Range/ETag/content coding/variants chặt chẽ |
| `GET 301/308` | Redirect response có thể lưu; Vary/Location có thể phụ thuộc request |
| `GET 404` | Negative caching có thể xảy ra; error language/authorization vẫn cần scope |
| `POST 200/201` | Caching chỉ trong những điều kiện đặc biệt; không coi mọi POST response là GET representation |
| `OPTIONS` | Method semantics riêng; CORS preflight cache khác HTTP GET cache |
| `401/403` | Error responses có thể chứa identity data; tránh shared-cache tùy tiện |
| `5xx` | Lỗi/serve-stale policy phải xét riêng; Vary không tự cho phép fallback |

Một cache không được thay response của `POST` bằng stored GET JSON chỉ vì URI trùng; Vary không thay method semantics. Với unsafe methods, HTTP caching còn có invalidation rules; đừng dùng Vary thay transaction/idempotency design.

### 11.2. Redirect có thể thay theo ngôn ngữ

Origin chọn redirect:

```http
HTTP/1.1 302 Found
Location: /vi/start
Vary: Accept-Language
Cache-Control: public, max-age=60
```

Nếu `Accept-Language: en`, origin có thể chọn `Location: /en/start`. Một cache bỏ Vary có thể khiến client en bị redirect nhầm tới vi. Khi client follow Location, nó tạo **request mới** với target URI riêng.

### 11.3. Negative caching và bản dịch lỗi

`GET /products/42` trả `404 Not Found` với `Content-Language: vi` và `Vary: Accept-Language`. Nếu cache hợp lệ lưu 404, response body error cũng là một selected representation. Không phục vụ thông báo lỗi tiếng Việt cho user tiếng Anh mà bỏ qua variation, và không dùng cached 404 của account A để rò rỉ trạng thái resource account B.

### 11.4. `Vary` với Range/`206`

Khi request có `Range` và server hỗ trợ partial content, representation theo `Accept-Encoding` có thể thay **số byte và ý nghĩa offsets**. Ghép partial ranges từ gzip và identity, hoặc từ hai strong validators khác nhau, có thể tạo response hỏng.

`Vary` matching là một phần của việc chọn representation, nhưng cache còn phải tuân `Content-Range`, validators, range merging và method/status constraints. Không lấy mọi `206` cùng URL ghép bừa thành một file.

### 11.5. HTTP/2 và HTTP/3 có thay nghĩa Vary?

**Không.** HTTP/1.1 dùng textual start line/headers; HTTP/2 có pseudo-headers như `:method`/`:authority` và HPACK; HTTP/3 dùng QUIC streams/QPACK. `Vary` vẫn liệt kê **HTTP request header fields** quyết định selection.

Tên header trên h2/h3 lowercase không làm `Vary: Accept-Language` khác `vary: accept-language`. Không nhầm HPACK/QPACK (header compression) với `Content-Encoding` (representation coding).

### 11.6. Proxy có thể biến đổi response

Một CDN có thể nén, đổi ảnh sang format hiện đại hoặc resize theo Client Hints. Khi intermediary tự tạo **representation variants**, nó phải duy trì metadata/cache keys/`Vary` và negotiation semantics phù hợp.

Ví dụ responsive image chọn format theo `Accept` hoặc `DPR`/`Width` Client Hints (khi áp dụng) cần selection và caching strategy tương ứng. Không thêm hàng chục Vary dimensions tùy tiện chỉ để ngăn mọi reuse; cần cân nhắc hiệu năng và bảo mật.

## 12. Hiệu năng và vận hành: Vary có thể nhân số entries

### 12.1. Variant cardinality

Nếu một resource có:

- 5 nhóm language.
- 3 content codings.
- 4 experiment buckets.
- 2 themes.

thì một cache có thể phải quản lý tối đa:

```text
5 × 3 × 4 × 2 = 120 variants / primary key
```

Đó là tính lý thuyết từ các dimensions; thực tế request distributions, cache policy, evictions và normalization quyết định số entries.

**Hậu quả:** HIT ratio giảm, memory/disk metadata tăng, origin MISS nhiều hơn, revalidation stampede dễ xảy ra hơn, và việc debug key trở nên phức tạp.

### 12.2. Những fields dễ bùng nổ cardinality

| Request field | Vì sao có thể nhiều giá trị? | Cân nhắc |
| --- | --- | --- |
| `Accept-Language` | Locale list/q-values rất nhiều tổ hợp | Chuẩn hóa vào ít ngôn ngữ thực sự hỗ trợ hoặc URI |
| `Accept-Encoding` | gzip/br/identity và preference combinations | CDN có thể chuẩn hóa codings an toàn |
| `User-Agent` | Rất nhiều phiên bản thiết bị/browser | Tránh Vary raw User-Agent nếu không cần |
| `Cookie` | Session, analytics, A/B, tracking | Không shared-cache user data; tránh raw Cookie in key/log |
| `Authorization` | Token gần như duy nhất | Không dùng như chiến lược shared caching mặc định |
| `Origin` | Nhiều web origins, ports | Allowlist và Vary hợp lý nếu dynamic ACAO |
| Client Hints | Device/DPR/Width/băng thông... | Chuẩn hóa buckets và storage budget |
| `X-Request-Id` | Mỗi request một giá trị | **Không Vary** nếu không ảnh hưởng representation |

### 12.3. Cách tối ưu mà không phá semantics

1. Chỉ Vary theo **đúng những fields thay selected representation**.
2. Nếu URL có thể encode language/format/variant contract rõ ràng, cân nhắc **distinct resource URLs**.
3. Chuẩn hóa values theo field semantics (không tự đảo thứ tự q-values hoặc xóa security context).
4. Tách public shared-cacheable body khỏi personalized metadata/session.
5. Dùng CDN capabilities đã được kiểm thử để nén/negotiation/variants đúng.
6. Theo dõi per-variant HIT/MISS, eviction, bytes, cache-key dimensions.
7. Có regression tests cho absent header, wildcard, q-values, encoding và two-user/tenant.
8. Khi thay Vary contract, có rollout/purge plan cho stored entries cũ.

### 12.4. Đừng tối ưu bằng cách bỏ Vary bừa bãi

Bỏ `Vary: Accept-Encoding` để tăng HIT có thể làm user nhận gzip bytes sai. Bỏ `Vary: Origin` khi ACAO động có thể gây CORS failures. Bỏ `Vary: Accept-Language` khiến user nhận sai ngôn ngữ.

**Đúng biến thể và đúng quyền truy cập quan trọng hơn HIT ratio.** Nếu cache key quá lớn, giải pháp phải thay representation strategy, không phải xóa những dimensions đang thực sự ảnh hưởng response.

### 12.5. `Vary: *` có thể là lựa chọn cố ý nhưng đánh đổi lớn

Với `Vary: *`, cache không thể Vary-match một stored response cho request tiếp theo. Điều này loại bỏ lợi ích reuse thông thường, khác với một Vary field có cardinality lớn. Không áp nó như một “fix bảo mật” thay xác thực, `no-store` hoặc `private`.

## 13. Chẩn đoán Vary mismatch: nhìn đúng hop và đúng biến thể

### 13.1. Vì sao chỉ nhìn HTTP status là không đủ?

Một browser nhận `200 OK` vẫn có thể nhận **sai body** (tiếng Việt thay vì tiếng Anh, gzip thay vì identity). Một CDN ghi `HIT` vẫn có thể chọn sai variant nếu custom key/normalization sai. Ngược lại, `MISS` liên tục chưa chắc là lỗi; có thể do nhiều variants, `Vary: *`, `no-store` hoặc vendor bypass.

Phải xem **request fields, selected representation metadata, stored entry, cache tier và policy** cùng nhau.

### 13.2. Bộ dữ liệu chẩn đoán tối thiểu

| Nhóm | Thu thập | Tránh nhầm |
| --- | --- | --- |
| Request | Method, full target URI, `Accept-Language`, `Accept-Encoding`, `Origin` | Chỉ pathname |
| Security | Auth state/tenant scope bằng identifier đã redact | Log raw tokens/Cookie |
| Response | Status, `Vary`, `Content-Language`, `Content-Encoding`, `Content-Type`, `ETag` | Chỉ body text |
| Cache | `Cache-Control`, `Age`, `Cache-Status`, custom key policy | HIT đồng nghĩa correct |
| Revalidation | Conditional request fields, upstream `304`/`200` | 304 áp cho mọi variant |
| Source | Origin handler được chọn, language/encoding selection, version | Date mới = data mới |
| Timing | TTFB, origin upstream latency, bytes | Age bằng milliseconds |

### 13.3. Một ví dụ lỗi thực tế

```text
Request 1:
  GET https://api.example.test/catalog
  Accept-Language: vi

Origin response 1:
  Vary: Accept-Language
  Content-Language: vi
  ETag: "catalog-vi-v1"
  Body: {"title":"Danh mục"}

Request 2:
  GET https://api.example.test/catalog
  Accept-Language: en

CDN response 2 (BUG):
  X-Cache: HIT
  Content-Language: vi
  ETag: "catalog-vi-v1"
  Body: {"title":"Danh mục"}
```

Điều cần điều tra:

1. Origin có thật sự trả `Vary: Accept-Language` ở **tất cả branches**?
2. CDN có cấu hình custom cache key bỏ language hoặc override `Vary` không?
3. Có shield/edge nhiều tiers với policy khác nhau không?
4. Có reverse proxy transform body/headers sau khi cache không?
5. Có stored entry cũ trước deploy thiếu `Vary` không?
6. Request en gửi đến đúng host/query/path, hay redirect sang URL khác?
7. Có service worker/browser local cache đang trả body cũ không?
8. `ETag` có phân biệt variants; nếu đã 304, preconditions/metadata merge có đúng không?

### 13.4. Các công cụ quan sát

- `curl -i`: đọc headers + body của một HTTP exchange.
- `curl -v`: xem request headers thực, redirects/proxies và connection details.
- `curl -w`: đo timings/bytes, **không trực tiếp báo HTTP cache freshness**.
- Browser DevTools Network: request fields, `Vary`, `Content-Language`/`Content-Encoding`, “from memory/disk cache”, response content.
- `Cache-Status` (nếu có): thông tin caching hop; vendors có thể dùng riêng `X-Cache`/`CF-Cache-Status`.
- Origin/edge logs: cache key/variant IDs đã redact, upstream status và request correlation.

Không phải mọi CDN/browsers hỗ trợ cùng headers chẩn đoán; **vắng `Age` hoặc `Cache-Status` không chứng minh không có cache**.

### 13.5. Browser cache và service worker khác nhau

Browser có thể dùng private HTTP cache; service worker có thể tự cài logic Cache API. Một service worker viết sai custom key có thể trả English request bằng Vietnamese body ngay cả khi origin phát Vary đúng.

Khi debug, kiểm tra **request được đáp từ tầng nào**: browser HTTP cache, service worker application cache, CDN edge, CDN shield, reverse proxy hay origin. `Vary` trong HTTP cache không tự sửa một application cache tự viết sai.

### 13.6. Cache poisoning và cache deception

Attacker có thể thử ảnh hưởng cache behavior bằng:

- Các request headers bất thường làm origin chọn representation khác nhưng cache key bỏ chiều đó.
- `Host`/forwarded headers không được validate khiến URL/redirect/content khác giữa origin và proxy.
- Cache deception: đường dẫn/resource trông như static public nhưng backend thực trả data authenticated.
- Header normalization bất đồng giữa frontend cache và backend.
- Query parameters hoặc content negotiation có ảnh hưởng output nhưng bị bỏ khỏi key.

**Không dùng `Vary` như biện pháp duy nhất chống cache poisoning**. Thiết kế cần trusted routing, HTTP message parsing nhất quán, query/key correctness, authentication/authorization, đúng `Cache-Control` và cache purge/incident response.

### 13.7. Khi phát hiện cross-user leak

Nếu user B nhận dữ liệu A từ cache, ưu tiên:

1. Tạm bypass hoặc ngừng shared caching route theo runbook.
2. Purge entries/variants/regions phù hợp; kiểm tra purge propagation.
3. Xác định scope users/tenants, thời gian, resource types, status codes.
4. Kiểm tra stored response policy **đã cache từ trước**, không chỉ headers mới ở origin.
5. So auth forwarding, trusted headers, Vary/URI/tenant key và CDN overrides.
6. Kiểm tra application-level caches như Redis, service worker và browser session state.
7. Sửa policy/authorization, thêm regression tests nhiều identities và valid/invalid credentials.
8. Không đưa tokens/PII vào log chẩn đoán; xử lý theo incident policy của tổ chức.

## 14. Thực hành với `curl` và Browser DevTools

### 14.1. Thử language variants trên endpoint được phép

**Linux/macOS**:

```bash
curl -i -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'Accept-Language: en' \
  https://example.com/catalog
```

**Windows PowerShell**:

```powershell
curl.exe -i -H "Accept-Language: vi" "https://example.com/catalog"
curl.exe -i -H "Accept-Language: en" "https://example.com/catalog"
```

`example.com/catalog` chỉ là URI minh họa, không cam kết endpoint tồn tại hoặc có Vary. Dùng localhost lab ở phần sau để có kết quả dự đoán được. Trong hệ thống được phép thử, so `Vary`, `Content-Language`, body và `ETag`.

### 14.2. Thử Accept-Encoding

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'Accept-Encoding: identity' \
  https://example.com/catalog
```

`curl --compressed` yêu cầu response coding mà curl có thể giải mã, rồi thường tự giải nén body để hiển thị. Đừng lấy output đã giải nén từ curl làm bằng chứng server không truyền `Content-Encoding: gzip`. Đọc response headers và bytes/telemetry thích hợp để phân biệt.

Không gửi `Accept-Encoding: gzip` rồi đọc bytes binary như JSON text nếu client chưa decompress.

### 14.3. Test `Origin` và CORS metadata

```bash
curl -i \
  -H 'Origin: https://app-a.example.test' \
  https://example.com/api/public

curl -i \
  -H 'Origin: https://app-b.example.test' \
  https://example.com/api/public
```

Quan sát `Vary: Origin` và `Access-Control-Allow-Origin`. `curl` không áp CORS browser policy; test browser JavaScript riêng nếu mục tiêu là web-app behavior.

### 14.4. Đo timing không đồng nghĩa cache HIT

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

Lệnh đo thời gian/bytes, không tự tiết lộ CDN key hay Vary matching. Một origin nhanh hoặc HTTP/3/QUIC connection có thể làm TTFB thấp dù không có cached response reuse.

### 14.5. Đọc request no-cache và ETag

```bash
curl -i -H 'Cache-Control: no-cache' \
  -H 'Accept-Language: vi' \
  https://example.com/catalog

curl -i -H 'If-None-Match: "catalog-vi-v1"' \
  -H 'Accept-Language: vi' \
  https://example.com/catalog
```

Request `no-cache` yêu cầu validation trước reuse. `If-None-Match` thủ công tạo conditional GET nhưng **curl thông thường không giữ persistent HTTP response cache giữa các lần chạy độc lập**, nên nhận 304 không có nghĩa curl có stored body để dựng JSON.

### 14.6. Browser DevTools checklist

1. Tắt “Disable cache” khi muốn xem natural browser caching.
2. Load cùng URI với ngôn ngữ vi và en trong các test contexts phù hợp.
3. Ghi request `Accept-Language`/`Accept-Encoding`/`Origin` thực, không suy từ browser locale.
4. Ghi response `Vary`, `Content-Language`, `Content-Encoding`, `Access-Control-Allow-Origin` và ETag.
5. So transferred bytes, initiator, “from disk/memory cache” với network request.
6. Thử requests có/vắng header cần Vary và kiểm tra không trộn.
7. Nếu CDN có cache, xem `Cache-Status`/vendor metrics và origin logs.
8. Test normal reload và hard reload; chúng có thể thêm request Cache-Control/conditional headers khác nhau.
9. Kiểm tra service worker có intercept requests không.
10. Dùng identity giả lập; không chụp raw cookies/tokens vào screenshot được chia sẻ.

### 14.7. `HEAD` không thay GET

`curl -I` gửi HEAD, không phải GET rồi ẩn body. HEAD response có semantics riêng và có thể cập nhật metadata stored GET trong những điều kiện phù hợp, nhưng **không chứng minh GET body variant đã được cache hoặc reuse**. Để kiểm tra nội dung/encoding hãy dùng GET.

### 14.8. Worksheet chẩn đoán một entry

| Field | Stored entry | Request mới |
| --- | --- | --- |
| Method + URI | `GET https://api.example.test/catalog` | Cùng URI |
| `Vary` | `Accept-Language, Accept-Encoding` | Được đọc từ stored response |
| `Accept-Language` | `vi` | `en` |
| `Accept-Encoding` | `gzip` | `gzip` |
| `ETag` | `"catalog-vi-gzip-v2"` | Không có hoặc khác |
| `Age` / `max-age` | 30 / 120 giây | Chưa quyết định |
| Security scope | Public | Public |

**Kết luận:** Không Vary-match vì language vi ≠ en. **Tuổi 30 giây nhỏ hơn TTL 120 giây không cứu được việc chọn nhầm variant**. Cache phải tìm variant en phù hợp hoặc forward/fetch/validate theo rules.

## 15. Java HttpServer lab: bốn variants và CORS theo Origin

Lab dùng **JDK 11+** và `com.sun.net.httpserver.HttpServer`, chạy duy nhất trên `127.0.0.1:8100`. Nó tạo bốn selected representations của cùng `/catalog`, minh họa `Vary` và ETag theo từng variant. Các endpoints:

| Route | Policy | Nội dung |
| --- | --- | --- |
| `GET /catalog` | `public, max-age=60`; `Vary: Accept-Language, Accept-Encoding` | 2 language × 2 content coding variants |
| `GET /cors` | `public, max-age=60`; `Vary: Origin` | Body public cố định, ACAO chỉ cho origin allowlisted |
| `GET /profile` | `no-store` | JSON profile theo fake bearer token, không shared-cache |
| `POST /control/version-up` | `no-store` | Tăng version và thay body/ETag của catalog |
| Unauthorized, route lạ, method không đúng | `401`/`404`/`405`, `no-store` | Không cố lưu lỗi demo |

**Giới hạn bắt buộc:** `Bearer demo-a` và `Bearer demo-b` chỉ là strings để học, **không phải authentication production**. Server không có TLS, real authorization, session management, persistent storage, rate limits hay HTTP negotiation parser đầy đủ. **Chỉ chạy loopback**, không publish Internet, không dùng dữ liệu cá nhân/token thật.

### 15.1. Tạo file `VaryLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.zip.GZIPOutputStream;

public class VaryLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger ORIGIN_REQUESTS =
            new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8100), 0);
        server.createContext("/", VaryLab::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8100");
    }

    private static void handle(HttpExchange x) throws IOException {
        int n = ORIGIN_REQUESTS.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Requests", Integer.toString(n));

        try {
            String path = x.getRequestURI().getPath();
            String method = x.getRequestMethod();

            if ("/control/version-up".equals(path)) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                if (!"POST".equals(method)) {
                    x.getResponseHeaders().set("Allow", "POST");
                    sendJson(x, 405, "{\"error\":\"post_only\"}");
                    return;
                }
                int version = VERSION.incrementAndGet();
                sendJson(x, 200,
                        "{\"new_version\":" + version + "}");
                return;
            }

            if (!"GET".equals(method)) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            switch (path) {
                case "/catalog":
                    catalog(x);
                    break;
                case "/cors":
                    cors(x);
                    break;
                case "/profile":
                    profile(x);
                    break;
                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void catalog(HttpExchange x)
            throws IOException {
        String requestedLanguage = x.getRequestHeaders()
                .getFirst("Accept-Language");
        String requestedEncoding = x.getRequestHeaders()
                .getFirst("Accept-Encoding");

        // Chỉ nhận chính xác vi/en và gzip/identity cho lab.
        // KHÔNG phải parser Accept-* với q-values đầy đủ.
        boolean vi = requestedLanguage != null
                && "vi".equalsIgnoreCase(requestedLanguage.trim());
        boolean gzip = requestedEncoding != null
                && "gzip".equalsIgnoreCase(requestedEncoding.trim());

        String language = vi ? "vi" : "en";
        String coding = gzip ? "gzip" : "identity";
        int version = VERSION.get();
        String etag = "\"catalog-" + language + "-" +
                coding + "-v" + version + "\"";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60");
        x.getResponseHeaders().set(
                "Vary", "Accept-Language, Accept-Encoding");
        x.getResponseHeaders().set("ETag", etag);

        // Chỉ minh họa exact single ETag comparison.
        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            x.sendResponseHeaders(304, -1);
            return;
        }

        String title = vi ? "Danh mục" : "Catalog";
        String json = "{\"language\":\"" + language +
                "\",\"title\":\"" + title +
                "\",\"version\":" + version + "}";
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.getResponseHeaders().set("Content-Language", language);

        if (gzip) {
            bytes = compressGzip(bytes);
            x.getResponseHeaders().set(
                    "Content-Encoding", "gzip");
        }
        sendBytes(x, 200, bytes);
    }

    private static void cors(HttpExchange x)
            throws IOException {
        String origin = x.getRequestHeaders()
                .getFirst("Origin");
        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60");
        x.getResponseHeaders().set("Vary", "Origin");

        if ("https://app-a.example.test".equals(origin)
                || "https://app-b.example.test".equals(origin)) {
            x.getResponseHeaders().set(
                    "Access-Control-Allow-Origin", origin);
        }

        // Public body không chứa user/tenant data.
        sendJson(x, 200, "{\"category\":\"public-demo\"}");
    }

    private static void profile(HttpExchange x)
            throws IOException {
        String bearer = x.getRequestHeaders()
                .getFirst("Authorization");
        x.getResponseHeaders().set(
                "Cache-Control", "no-store");

        if ("Bearer demo-a".equals(bearer)) {
            sendJson(x, 200, "{\"user\":\"A\",\"demo\":true}");
        } else if ("Bearer demo-b".equals(bearer)) {
            sendJson(x, 200, "{\"user\":\"B\",\"demo\":true}");
        } else {
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
        }
    }

    private static byte[] compressGzip(byte[] input)
            throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(bytes)) {
            gzip.write(input);
        }
        return bytes.toByteArray();
    }

    private static void sendJson(
            HttpExchange x, int code, String json)
            throws IOException {
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        sendBytes(x, code,
                json.getBytes(StandardCharsets.UTF_8));
    }

    private static void sendBytes(
            HttpExchange x, int status, byte[] body)
            throws IOException {
        // Content length là số bytes thật trên wire.
        x.sendResponseHeaders(status, body.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(body);
        }
    }
}
```

### 15.2. Biên dịch và chạy

Lưu source vào `VaryLab.java` **trong thư mục bài tập riêng của người học**, không cần tạo file source trong thư mục lesson Markdown.

```bash
javac VaryLab.java
java VaryLab
```

Dừng process bằng `Ctrl+C`. JDK phải có module `jdk.httpserver`; một số môi trường modular có thể cần `--add-modules jdk.httpserver` khi compile/run. Nếu port 8100 đã có service, đổi port trong code và các URL thử.

### 15.3. Vì sao code có bốn catalog variants?

Các requests tối giản:

```text
Accept-Language: vi + Accept-Encoding: gzip  -> vi / gzip
Accept-Language: vi + no Accept-Encoding     -> vi / identity
Accept-Language: en + Accept-Encoding: gzip  -> en / gzip
Accept-Language: en + no Accept-Encoding     -> en / identity
```

Body tiếng Việt/tiếng Anh khác nhau; gzip/identity bytes cũng khác nhau. `ETag` tách theo cả language và coding, giúp test conditional request đúng **selected representation**.

**Chú ý:** Server mặc định en và identity cho những values không exactly match `vi` hoặc `gzip`. Đây là **hạn chế được công bố**, không phải parser production của `Accept-Language`/`Accept-Encoding`. Ví dụ `Accept-Encoding: gzip;q=0` sẽ không được dùng gzip. Nhưng các valid lists khác cũng bị xử lý như default; không copy logic này vào production.

### 15.4. Vì sao route `/cors` có `Vary: Origin`?

Response body luôn public và giống nhau, nhưng `Access-Control-Allow-Origin` thay đổi theo request `Origin` nếu origin thuộc allowlist. `Vary: Origin` bảo cache phân biệt metadata CORS. Với request Origin không nằm allowlist, lab không phát ACAO; **đây không phải endpoint authentication**.

Không có credentialed CORS trong lab; không dùng `Access-Control-Allow-Credentials` hoặc token/cookie thật. CORS trong browser không thay thế server-side authorization.

### 15.5. Vì sao route `/profile` dùng `no-store` thay vì chỉ Vary Authorization?

Response chứa demo user A/B, do đó ta **không muốn HTTP caches lưu body**. `no-store` thể hiện trực tiếp storage policy. `Vary: Authorization` không tự chứng minh cache key/isolation an toàn; một shared cache key sai vẫn có nguy cơ trả nhầm người dùng.

Trong production, profile endpoint cần authentication/authorization thật, TLS, session safety, logging redaction và data retention policy. Token demo chỉ là strings, không an toàn ngoài loopback.

### 15.6. Những giới hạn của lab

1. **Đây là origin server, không phải HTTP cache**: không lưu, chọn hay reuse cached entries.
2. Nó không phát `Age`, `Cache-Status` hay tự ghi hit/miss: những việc đó thuộc caching intermediaries/browsers.
3. `X-Lab-Origin-Requests` chỉ đếm GET/POST tới origin; một cache có thể replay giá trị header cũ trên response HIT.
4. `If-None-Match` chỉ được so với **một strong ETag string exact**, không parse ETag lists, `*`, weak comparisons hay precedence đầy đủ.
5. `304` không có body; lab để `Vary`, `Cache-Control` và ETag thích hợp cho validation demo.
6. Không parse đầy đủ `Accept-Language`, `Accept-Encoding`, q-values, wildcard codings hoặc content negotiation.
7. `gzip` bytes được tạo thật bằng `GZIPOutputStream`; không chỉ gắn một header Content-Encoding vào JSON identity.
8. `sendResponseHeaders(status, body.length)` dùng số **bytes** sau nén, không phải `String.length()`.
9. `/cors` chỉ minh họa allowlist của hai origins giả lập, không có preflight/credentialed CORS logic production.
10. Chương trình không có TLS, rate limiting, auth production, input limits, persistent storage hoặc request collapsing.
11. Version-up dùng **POST** vì nó thay state; gọi GET không được dùng để mutate version.
12. Chỉ dùng sample data và fake bearer tokens; không deploy Internet và không nhập credentials thật.

## 16. Thực hành trên lab: đối chiếu body, ETag, Vary và CORS

Giả sử `VaryLab` đang chạy `http://127.0.0.1:8100` trong terminal thứ nhất. Mở terminal thứ hai để gọi `curl`. **Mọi GET trực tiếp ở đây đều đến Java origin**; lab chưa có browser/CDN HTTP response cache. Vì vậy không kết luận HIT/MISS chỉ từ kết quả.

### 16.1. Tiếng Việt, identity encoding

**Linux/macOS:**

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:8100/catalog
```

Kỳ vọng body UTF-8 đọc được:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
ETag: "catalog-vi-identity-v1"
Content-Type: application/json; charset=utf-8

{"language":"vi","title":"Danh mục","version":1}
```

Đây là mẫu minh họa các headers quan trọng; Java server có thể thêm `Date` và đổi chữ hoa/thường thứ tự headers. **`Content-Encoding` không xuất hiện cho identity variant**.

### 16.2. Tiếng Anh, identity encoding

```bash
curl -i \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:8100/catalog
```

Kỳ vọng body English:

```http
Content-Language: en
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-en-identity-v1"

{"language":"en","title":"Catalog","version":1}
```

Cùng URI và content type, nhưng selected representation khác vì request language. Đây là điều `Vary: Accept-Language` phải giúp HTTP cache phân biệt.

### 16.3. Tiếng Việt, gzip encoding thật

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:8100/catalog
```

Dự kiến response headers có:

```http
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-gzip-v1"
```

`--compressed` yêu cầu curl giải nén coding được hỗ trợ để hiển thị body dễ đọc. **Trên wire lab truyền gzip bytes thật**, khác variant identity. `Content-Length` được server xác định theo **bytes sau nén**, có thể khác độ dài JSON đã giải nén hiển thị.

Nếu dùng `-H 'Accept-Encoding: gzip'` mà không có cơ chế giải nén, đừng parse raw binary như JSON text.

### 16.4. Tiếng Anh, gzip encoding

```bash
curl -i --compressed \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:8100/catalog
```

Kỳ vọng `ETag: "catalog-en-gzip-v1"` và body English đã được curl giải nén. Đây là **variant thứ tư**. Thử luân phiên bốn variants để xem ETag luôn phản ánh selected representation của request trực tiếp.

### 16.5. Không gửi language hoặc encoding

```bash
curl -i http://127.0.0.1:8100/catalog
```

Server lab mặc định en + identity, nên ETag `"catalog-en-identity-v1"`. Nhưng trong một HTTP cache thật, **request absent headers không tự được Vary-match với request đã gửi `Accept-Language: en`/`Accept-Encoding: identity`** chỉ vì demo origin chọn cùng body. Đây là lý do rất đáng thử cả requests **vắng mặt** lẫn **hiện diện**.

### 16.6. Thử giá trị `gzip;q=0`

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip;q=0' \
  http://127.0.0.1:8100/catalog
```

Lab sẽ chọn identity, vì chỉ string exact `gzip` mới kích hoạt gzip. Trong HTTP negotiation thật, `gzip;q=0` từ chối gzip; đây cũng là ví dụ vì sao `contains("gzip")` là parser **nguy hiểm**. Demo không hỗ trợ đầy đủ các Accept-Encoding values hợp lệ khác.

### 16.7. Revalidate đúng ETag của vi+gzip

```bash
curl -i --compressed \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: gzip' \
  -H 'If-None-Match: "catalog-vi-gzip-v1"' \
  http://127.0.0.1:8100/catalog
```

Origin trả `304 Not Modified`, không JSON body, với `Vary` và ETag. **Đây không phải cache HIT ở curl**; bạn đã tự gửi validator. Một HTTP cache thực cần stored compressed body matching để tái sử dụng sau successful validation.

### 16.8. Dùng ETag của vi+gzip với en+gzip

```bash
curl -i --compressed \
  -H 'Accept-Language: en' \
  -H 'Accept-Encoding: gzip' \
  -H 'If-None-Match: "catalog-vi-gzip-v1"' \
  http://127.0.0.1:8100/catalog
```

Origin chọn representation en+gzip với ETag khác, nên trong parser đơn giản của lab sẽ trả `200` body en và ETag `"catalog-en-gzip-v1"`. Đây là kiểm tra **variant-specific validation**, không thay cho full HTTP conditional parser.

### 16.9. Tăng version để thay representation và ETag

```bash
curl -i -X POST \
  http://127.0.0.1:8100/control/version-up

curl -i \
  -H 'Accept-Language: vi' \
  -H 'Accept-Encoding: identity' \
  -H 'If-None-Match: "catalog-vi-identity-v1"' \
  http://127.0.0.1:8100/catalog
```

Nếu server mới khởi động và chỉ bump một lần, version thành 2, request dùng validator v1 nhận `200`, ETag `"catalog-vi-identity-v2"`. Nếu đã bump nhiều lần, đọc version thực thay vì giả định v2.

### 16.10. Kiểm tra dynamic ACAO và `Vary: Origin`

```bash
curl -i -H 'Origin: https://app-a.example.test' \
  http://127.0.0.1:8100/cors

curl -i -H 'Origin: https://app-b.example.test' \
  http://127.0.0.1:8100/cors

curl -i -H 'Origin: https://untrusted.example.test' \
  http://127.0.0.1:8100/cors

curl -i http://127.0.0.1:8100/cors
```

| Request Origin | `Vary` | ACAO trong response |
| --- | --- | --- |
| App A allowlisted | `Origin` | `https://app-a.example.test` |
| App B allowlisted | `Origin` | `https://app-b.example.test` |
| Không allowlisted | `Origin` | Không phát ACAO |
| Không có Origin | `Origin` | Không phát ACAO |

**Body JSON không đổi**, nhưng CORS metadata thay. Một caching proxy bỏ Vary có thể phát ACAO của app A cho app B hoặc một request không có Origin. Browser CORS outcomes phụ thuộc metadata đó; curl đơn thuần không enforce browser policy.

### 16.11. Profile fake users và `no-store`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8100/profile

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8100/profile

curl -i http://127.0.0.1:8100/profile
```

Kỳ vọng: user A `200` JSON A, user B `200` JSON B, không bearer `401`. Tất cả responses mang `Cache-Control: no-store`. **HTTP caches không được lưu**, bất kể có hay không `Vary: Authorization`.

Chỉ dùng token demo. Không lưu/copy bearer token thật trong command history, logs hay screenshots.

### 16.12. Windows PowerShell: chuỗi tương đương

```powershell
curl.exe -i -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i -H "Accept-Language: en" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i --compressed -H "Accept-Language: vi" -H "Accept-Encoding: gzip" "http://127.0.0.1:8100/catalog"
curl.exe -i --compressed -H "Accept-Language: en" -H "Accept-Encoding: gzip" "http://127.0.0.1:8100/catalog"
curl.exe -i -H 'If-None-Match: "catalog-vi-identity-v1"' -H "Accept-Language: vi" -H "Accept-Encoding: identity" "http://127.0.0.1:8100/catalog"
curl.exe -i -H "Origin: https://app-a.example.test" "http://127.0.0.1:8100/cors"
curl.exe -i -H "Origin: https://app-b.example.test" "http://127.0.0.1:8100/cors"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8100/profile"
```

PowerShell thường dùng `curl.exe` thay vì alias `curl`. Các values giả lập không đại diện cho production authentication/cors configuration.

### 16.13. `X-Lab-Origin-Requests` có chứng minh Vary cache HIT?

Không. `X-Lab-Origin-Requests` tăng trên **mọi request tới Java origin**. Vì đang gọi trực tiếp nên mỗi request tăng counter. Nếu đặt một caching proxy thật trước lab:

- Fresh HIT có thể không gửi GET vào origin.
- Một cached response có thể **replay chính header count cũ** từ stored entry.
- Vary mismatch có thể gây cache MISS đúng ngữ nghĩa và làm counter tăng.
- CDN might normalize Accept-Encoding/Language theo policy riêng nhưng vẫn phải trả đúng representation.
- Chỉ counter không đủ chứng minh shared cache đã store/reuse đúng.

Muốn kiểm tra end-to-end, cần **cache diagnostics + origin logs + request/response fields**. Không dùng TTFB thấp hay counter không đổi làm bằng chứng độc lập duy nhất.

## 17. Java HttpClient: cùng URI nhưng request fields chọn body khác

`java.net.http.HttpClient` (JDK 11+) cho phép bạn gửi các request headers khác nhau, đọc `Vary`/`ETag`/`Content-Encoding`, và thực hiện conditional GET. **Nó không tự trở thành một persistent HTTP response cache tiêu chuẩn** chỉ vì dùng chung instance hoặc kết nối.

### 17.1. Tạo `VaryClient.java`

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPInputStream;

public class VaryClient {
    private static final URI CATALOG =
            URI.create("http://127.0.0.1:8100/catalog");
    private static final URI CORS =
            URI.create("http://127.0.0.1:8100/cors");

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        getCatalog(client, "vi", "identity", null);
        getCatalog(client, "en", "identity", null);

        String viGzipEtag =
                getCatalog(client, "vi", "gzip", null);
        getCatalog(client, "en", "gzip", null);

        // Đúng variant vi + gzip: lab sẽ trả 304.
        getCatalog(client, "vi", "gzip", viGzipEtag);

        // ETag của vi + gzip không thuộc en + gzip.
        getCatalog(client, "en", "gzip", viGzipEtag);

        getCors(client, "https://app-a.example.test");
        getCors(client, "https://app-b.example.test");
    }

    private static String getCatalog(
            HttpClient client, String language,
            String encoding, String condition)
            throws Exception {
        HttpRequest.Builder builder =
                HttpRequest.newBuilder(CATALOG)
                        .timeout(Duration.ofSeconds(5))
                        .header("Accept-Language", language)
                        .header("Accept-Encoding", encoding)
                        .GET();

        if (condition != null && !condition.isEmpty()) {
            builder.header("If-None-Match", condition);
        }

        HttpResponse<byte[]> response = client.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofByteArray());

        String vary = response.headers()
                .firstValue("Vary").orElse("(none)");
        String etag = response.headers()
                .firstValue("ETag").orElse("");
        String contentEncoding = response.headers()
                .firstValue("Content-Encoding").orElse("identity");

        System.out.println(language + "/" + encoding +
                ": HTTP " + response.statusCode());
        System.out.println("  Vary=" + vary);
        System.out.println("  ETag=" + etag);
        System.out.println("  Content-Encoding=" + contentEncoding);

        if (response.statusCode() == 304) {
            System.out.println(
                    "  304: không có body mới; cần stored body matching");
        } else if (response.statusCode() == 200) {
            byte[] decoded = response.body();

            if ("gzip".equalsIgnoreCase(contentEncoding)) {
                try (GZIPInputStream gz = new GZIPInputStream(
                        new ByteArrayInputStream(decoded))) {
                    decoded = gz.readAllBytes();
                }
            }

            System.out.println("  Body=" +
                    new String(decoded, StandardCharsets.UTF_8));
        } else {
            System.out.println(
                    "  Unexpected status: " + response.statusCode());
        }

        return etag;
    }

    private static void getCors(
            HttpClient client, String origin)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder(CORS)
                .timeout(Duration.ofSeconds(5))
                .header("Origin", origin)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Origin=" + origin +
                " status=" + response.statusCode());
        System.out.println("  Vary=" +
                response.headers().firstValue("Vary")
                        .orElse("(none)"));
        System.out.println("  ACAO=" +
                response.headers()
                        .firstValue("Access-Control-Allow-Origin")
                        .orElse("(absent)"));
    }
}
```

### 17.2. Chạy chương trình

Trong khi `VaryLab` đang chạy:

```bash
javac VaryClient.java
java VaryClient
```

Dự kiến bốn request đầu có `200` với body thích hợp. Request thứ năm vi+gzip với đúng ETag sẽ có `304`; request thứ sáu en+gzip nhưng dùng ETag vi+gzip sẽ có `200`. Hai requests `/cors` nhận ACAO khác nhau theo allowlisted Origins.

Nếu origin lab đã tăng `VERSION` từ trước, ETag không nhất thiết kết thúc bằng `v1`; chương trình đọc ETag trả về của variant vi+gzip trong runtime. Vì vậy demo vẫn có thể hoạt động sau version-up.

### 17.3. Vì sao dùng `BodyHandlers.ofByteArray()`?

Body của `Content-Encoding: gzip` là bytes đã được nén; code đọc `Content-Encoding` rồi giải nén bằng `GZIPInputStream` để render JSON. **Không decode gzip bytes trực tiếp bằng `new String(...)`**, và không dùng decoded byte length làm ví dụ chính xác của Content-Length trên wire.

Nếu một HTTP client/library có transparent decompression khác, phải xem semantics của handler nó cung cấp. Với JDK lab này, chúng ta chủ động gửi/đọc gzip representation và giải mã trong ví dụ.

### 17.4. `304` không có body trong Java HttpClient

Trong nhánh status `304`, code cố ý **không** parse response bytes thành JSON. Một cache thực muốn dùng lại body phải có đúng stored representation, matching `Vary` và validator, rồi cập nhật metadata theo HTTP rules.

Chương trình cũng không lưu `viGzipEtag` như một global/shared cache entry; đó chỉ là string giúp minh họa conditional GET. Không dùng cách này làm HTTP cache production.

### 17.5. Chương trình không thực thi browser CORS policy

`HttpClient` là HTTP client Java, không tự enforce browser `fetch` CORS restrictions. Nó có thể đọc body và ACAO dù `Origin` không allowlisted. Ví dụ `getCors` **chỉ quan sát headers**, không kiểm thử đầy đủ trình duyệt. Muốn kiểm chứng web app, dùng browser DevTools/JavaScript từ origins được phép.

### 17.6. Những thành phần còn thiếu để tạo một HTTP cache production

Một HTTP response cache đầy đủ còn phải:

1. Đánh giá storage eligibility theo method/status, `Cache-Control` và `Authorization`.
2. Dùng primary key method + target URI với context thích hợp.
3. Lưu original request fields được `Vary` chỉ định, chuẩn hóa theo field semantics.
4. Xử lý absent fields, combined headers, case-insensitive field names và `Vary: *`.
5. Lựa chọn đúng representation/validator giữa gzip, identity, languages và CORS metadata.
6. Tính `Date`/`Age`, `max-age`/`s-maxage`/`Expires` và freshness.
7. Hỗ trợ conditional GET/HEAD, `304` metadata update và `206` ranges đúng.
8. Phân biệt private/shared HTTP caches, security/session partitioning và CORS effects.
9. Evict/store/revalidate đồng thời, giới hạn variants, request collapsing và quota.
10. Tránh cache poisoning, cross-user/tenant leaks và raw-token logs.

**Không biến ví dụ Java thành `Map<URI, byte[]>` shared cache**, vì nó sẽ bỏ qua gần như toàn bộ những ràng buộc khiến Vary quan trọng.

## 18. Case study: những lỗi Vary dễ xảy ra khi vận hành

### 18.1. CDN trả tiếng Việt cho request tiếng Anh

Origin có `Vary: Accept-Language` và hai body vi/en, nhưng edge custom cache key chỉ theo path.

**Phân tích:** Sai variant matching; cached vi response không được reuse cho request en. Sửa cache policy, purge stored variants sai và thêm test xen kẽ ngôn ngữ.

### 18.2. Client không chấp nhận gzip nhận compressed bytes

Origin có `Content-Encoding: gzip` và `Vary: Accept-Encoding` nhưng proxy bỏ encoding dimension.

**Phân tích:** Client identity có thể parse JSON thất bại vì nhận gzip bytes. Sửa negotiation/coding metadata, kiểm tra ETags/ranges và test client chỉ hỗ trợ identity.

### 18.3. Origin không phát `Vary` dù body phụ thuộc language

Server trả vi/en theo `Accept-Language` nhưng response chỉ có `Cache-Control: public, max-age=600`.

**Phân tích:** Một shared cache có thể lưu một bản rồi dùng cho mọi request cùng primary key. Fix origin/header generation **ở tất cả code branches** và xử lý cached entries đã lưu trước khi sửa.

### 18.4. `Vary: *` với TTL một ngày

Team phát `Cache-Control: public, max-age=86400` và `Vary: *` vì “muốn cache an toàn”.

**Phân tích:** Vary matching luôn thất bại; HTTP cache không thể reuse stored response theo cơ chế thường. `Vary: *` không phải storage prohibition `no-store` hoặc authorization.

### 18.5. Default English và explicit English bị gộp

Stored request không có `Accept-Language`, origin trả en; request mới gửi `Accept-Language: en`.

**Phân tích:** Không được mặc định absent và present match chỉ vì origin hiện tại trả English ở cả hai. Phải theo HTTP matching/normalization semantics.

### 18.6. `accept-language` lowercase bị coi là header khác

HTTP/2 request có `accept-language: vi`; stored response liệt kê `Vary: Accept-Language`.

**Phân tích:** Field names case-insensitive. Không cần tạo hai dimensions chỉ do casing; nếu xảy ra là parser/cache implementation bug.

### 18.7. `gzip;q=0` bị server nén thành gzip

Server dùng `contains("gzip")` để chọn encoding, không parse q-value.

**Phân tích:** `q=0` nghĩa gzip không được chấp nhận. Đây là bug content negotiation trước cả caching; sửa parser, rồi test Vary/encoding behavior.

### 18.8. CORS app B nhận ACAO của app A

API dynamic ACAO theo `Origin`, nhưng shared cache trả cached header cho origin khác.

**Phân tích:** Thiếu hoặc bỏ `Vary: Origin`/custom key. Browser app B có thể thất bại CORS dù HTTP status 200. Sửa metadata selection và CDN policy.

### 18.9. Origin echo bất kỳ `Origin` với credentials

Backend dùng request Origin trực tiếp vào ACAO và bật credentialed CORS mà không allowlist.

**Phân tích:** Đây là vấn đề CORS/security không được Vary tự sửa. Cần allowlist chặt, credential controls, auth và kiểm tra cache behavior.

### 18.10. `Vary: Cookie` tạo hàng triệu variants

Public landing page thêm `Vary: Cookie` trong khi Cookie có session và analytics values khác nhau.

**Phân tích:** Variant cardinality nổ, HIT giảm và key/log có rủi ro secrets. Tách public body khỏi personalized state, thiết kế locale/experiment buckets an toàn.

### 18.11. `Vary: Authorization` được dùng làm “cơ chế phân quyền”

API `GET /me` trả user-specific data và `Cache-Control: public, Vary: Authorization`.

**Phân tích:** Vary không xác minh token, revoke permissions hoặc tenant scope. Ưu tiên `private/no-store` theo độ nhạy và authenticated access control; không mở shared caching mặc định.

### 18.12. `private` bị CDN override cache-everything

Origin phát `private, Vary: Accept-Language` cho profile nhưng CDN custom rule vẫn lưu full response.

**Phân tích:** Shared-cache response có thể rò rỉ dữ liệu. Đây là security incident; bypass/purge và kiểm tra vendor overrides. Vary đúng ngôn ngữ không thay scope private.

### 18.13. CDN bỏ query string khỏi key

`/catalog?page=1` và `?page=2` được gộp trong shared cache, response có Vary language đầy đủ.

**Phân tích:** Primary key đã sai, Vary không thể sửa. Query là một phần target URI; chỉ bỏ khi contract chắc chắn an toàn.

### 18.14. ETag tiếng Việt được dùng để revalidate tiếng Anh

Cache lấy `"catalog-vi-v2"` và gửi `If-None-Match` cho selected en representation.

**Phân tích:** Validator không thuộc variant được chọn. Sửa selection trước conditional request; `304` không cho phép dùng sai stored body.

### 18.15. Gzip/identity dùng cùng strong ETag bất kể bytes

Origin có compressed và identity bodies với cùng strong ETag không xét selected representation.

**Phân tích:** Strong validator cần tuân representation/byte identity semantics. Kiểm tra coded representations, `Vary: Accept-Encoding`, `206`/`If-Range` và metadata.

### 18.16. `206` bị ghép byte ranges của hai content codings

Cache nhận Range 0–999 từ gzip và Range 1000–1999 từ identity, ghép như cùng file.

**Phân tích:** Sai byte representation; có thể tạo corrupted response. Cần đúng strong validator/Range/content-coding rules và Vary matching.

### 18.17. Reverse proxy tự gzip nhưng quên sửa `Vary`

Origin gửi identity JSON, proxy nén cho clients hỗ trợ gzip nhưng không cập nhật metadata.

**Phân tích:** Intermediary đang tạo biến thể; phải đảm bảo Vary/coding/cache key/validators đúng ở downstream. Không đổ lỗi cho origin khi transformation diễn ra tại proxy.

### 18.18. Backend bổ sung language variant sau deploy

Phiên bản cũ trả một language và không có `Vary`, phiên bản mới bắt đầu trả vi/en với `Vary: Accept-Language`.

**Phân tích:** CDN/browser vẫn có thể giữ stored entries cũ trong freshness window. Cần rollout/invalidation/versioning và test với cached objects từ trước.

### 18.19. Cached `404` tiếng Việt cho mọi requests

Error handler tạo localized 404 nhưng response cacheable thiếu `Vary: Accept-Language`.

**Phân tích:** Negative caching cũng có representation selection; lỗi tiếng Việt có thể bị trả cho en. Không chỉ kiểm tra 200; 404/redirects/error pages cũng cần policy.

### 18.20. Redirect en bị đẩy tới `/vi/start`

Origin chọn `302 Location` theo request language nhưng response redirect thiếu Vary.

**Phân tích:** CDN có thể reuse redirect URL sai. Redirect response và destination request là hai exchanges; key/TTL/Vary đều cần đúng.

### 18.21. HTTP/3 request nhận sai variant dù Vary tên có uppercase

Một team nghĩ field names `Vary: Accept-Language` không matching với lowercase `accept-language` trong h3.

**Phân tích:** Header field names case-insensitive; giao thức framing không thay Vary semantics. Đây là bug parser/config, không phải đặc tính QUIC.

### 18.22. Service worker trả body cũ dù CDN Vary đúng

Browser chạy service worker có custom Cache API key chỉ dùng URL; app đổi language nhưng SW trả body vi.

**Phân tích:** Đây có thể là lỗi application cache layer, không nhất thiết HTTP cache/CDN. Debug nguồn response và implement đúng variant selection trong service worker nếu cố ý cache.

### 18.23. `Vary: X-Request-Id` khiến không bao giờ HIT

Mỗi request mang một unique ID, origin luôn trả cùng public JSON nhưng response Vary theo ID.

**Phân tích:** X-Request-Id không ảnh hưởng representation, không nên là Vary dimension. Tránh biến tracing metadata thành cache fragmentation.

### 18.24. CORS preflight được debug bằng cache headers của GET

Browser gặp OPTIONS preflight failure, team xem `Cache-Control: max-age=600` của GET và cho rằng preflight đã fresh.

**Phân tích:** CORS-preflight cache có semantics riêng, gồm `Access-Control-Max-Age`. HTTP GET response caching và preflight không là một; xem đúng method/hop.

### 18.25. CDN HIT rất cao nhưng một tenant thấy report tenant khác

Custom key bỏ authenticated tenant identity và origin trả data private; `Vary: X-Tenant-Id` có mặt nhưng tenant header do client tự gửi không đáng tin.

**Phân tích:** Đây là security incident. Vary không thay trusted tenant identity hoặc server authorization. Tắt shared caching route, purge, điều tra và sửa end-to-end access control.

### 18.26. Public image format phụ thuộc `Accept`

Origin trả AVIF/WebP/JPEG theo `Accept` nhưng chỉ phát `Vary: Accept-Encoding`.

**Phân tích:** Sai dimension: `Accept` quyết định media type/representation format, còn `Accept-Encoding` quyết định content coding. Phát Vary phù hợp với selection logic hoặc dùng URLs riêng cho formats.

### 18.27. Response `no-store` vẫn mang `Vary: Origin`

Origin phát `Cache-Control: no-store` và `Vary: Origin` vì ACAO dynamic.

**Phân tích:** `no-store` đã cấm HTTP cache lưu response. Vary có thể mô tả variation của response, nhưng không biến response cacheable hoặc cần lưu. Security vẫn cần allowlist/authorization đúng.

### 18.28. `Age` thấp nhưng wrong-language body

CDN trả `Age: 10`, `max-age=120`, ETag vi, trong khi request en.

**Phân tích:** Entry fresh về tuổi nhưng sai selection. Cần sửa Vary matching; freshness không cứu việc chọn sai variant.

### 18.29. `Vary: Accept-Language` xuất hiện chỉ trên nhánh English

Origin en trả Vary, origin vi quên Vary vì khác code path.

**Phân tích:** Stored vi response có thể được reuse sai cho en tùy cấu hình. Test mọi branches/statuses sau deploy, không chỉ một response happy path.

### 18.30. Cache key bị log raw session cookie

CDN engineer thêm Cookie vào cache key/logs để debug variant; monitoring vô tình ghi session identifiers.

**Phân tích:** Lỗi data protection dù cache trả đúng user. Dùng opaque cache-variant IDs, redaction/hashing phù hợp và access-controlled logs; tránh raw secrets trong telemetry.

## 19. Câu hỏi tự kiểm tra và lời giải

### Câu 1. `Vary` là request header hay response header?

**Response header.** Nó liệt kê request fields ảnh hưởng selected representation, để HTTP cache kiểm tra matching khi reuse.

### Câu 2. `Vary: Accept-Language` có nói origin phải trả tiếng Việt?

**Không.** Nó chỉ nói lựa chọn representation có phụ thuộc request `Accept-Language`. `Content-Language`/body cho biết representation thực sự được chọn.

### Câu 3. `Vary: vi, gzip` có đúng không?

**Không.** `Vary` chứa **tên request headers**, như `Accept-Language`, `Accept-Encoding`, không chứa giá trị `vi`/`gzip`.

### Câu 4. Cùng URL và GET có luôn cùng cached body không?

**Không.** Một URI có thể có nhiều variants theo `Vary`, và cache vẫn phải xét authentication, freshness, Cache-Control.

### Câu 5. Primary cache key và `Vary` khác nhau thế nào?

Primary key thường gồm method + target URI; `Vary` giúp secondary matching dựa trên các request fields của selected representation.

### Câu 6. Entry vi còn fresh có dùng cho request en được không?

**Không** nếu `Vary: Accept-Language` không match. TTL không hợp thức hóa variant mismatch.

### Câu 7. Tên `accept-language` lowercase có khác `Accept-Language`?

**Không.** HTTP field names case-insensitive; h2/h3 lowercase không làm Vary semantics thay đổi.

### Câu 8. Stored request không có `Accept-Language` có tự match request `Accept-Language: en`?

**Không mặc định.** Absent/present fields phải so theo HTTP matching rules; không tự coi chúng tương đương.

### Câu 9. `Vary: *` có cho cache reuse stored response như bình thường không?

**Không.** Vary matching luôn thất bại đối với `*`.

### Câu 10. `Vary: *` có tương đương `no-store`?

**Không.** `Vary: *` ngăn matching để reuse; `no-store` cấm HTTP cache lưu.

### Câu 11. Hai request fields trong Vary có thể bỏ một field nếu field kia match?

**Không.** Tất cả fields được liệt kê phải matching theo rules.

### Câu 12. `Content-Encoding: gzip` có nghĩa client đã gửi `Accept-Encoding: gzip`?

**Không nhất thiết.** Nó mô tả coding của selected representation; request negotiation và intermediary transformation phải được xét. Khi encoding phụ thuộc request, Vary thường cần thể hiện dimension tương ứng.

### Câu 13. Gzip bytes có thể trả cho client không chấp nhận gzip nếu cùng URI?

**Không.** Phải chọn representation/coding phù hợp với request.

### Câu 14. `gzip;q=0` nghĩa gzip được ưu tiên?

**Không.** `q=0` biểu thị coding không được chấp nhận.

### Câu 15. `Vary: Accept-Encoding` và `Vary: Accept-Language` có tác dụng giống nhau?

**Không.** Một dimension chọn content coding, một dimension liên quan ngôn ngữ; nếu cả hai ảnh hưởng representation, Vary cần liệt kê cả hai.

### Câu 16. `Vary: Origin` hữu ích khi nào?

Khi response metadata, ví dụ `Access-Control-Allow-Origin`, thay đổi theo request `Origin` và response có thể được cached/reused.

### Câu 17. ACAO của app A bị cached cho app B có thể gây gì?

Browser app B có thể bị CORS block hoặc nhận sai metadata; phải sửa Origin variation/cache key. CORS vẫn không thay auth.

### Câu 18. `Access-Control-Allow-Origin: *` luôn cần `Vary: Origin`?

**Không**, nếu ACAO và selected response hoàn toàn không thay theo Origin, Vary chiều đó có thể không cần. Với dynamic echo/allowlist, cần xử lý variation đúng.

### Câu 19. CORS là authorization cho user A/B?

**Không.** CORS liên quan browser cross-origin access restrictions; backend authorization phải độc lập xác thực identity/quyền.

### Câu 20. `Vary: Authorization` có thay `private/no-store` cho user profile không?

**Không.** Vary là matching, không ngăn shared storage theo sensitivity và không kiểm tra quyền.

### Câu 21. `Vary: Cookie` có thể làm performance tệ vì sao?

Cookie header có nhiều session/tracking values, tạo rất nhiều variants, làm giảm hit ratio và tăng key/metadata/logging risk.

### Câu 22. `Set-Cookie` tự động cấm caching trong mọi HTTP caches?

**Không có quy tắc phổ quát như vậy**. Vendor defaults có thể khác; cần explicit Cache-Control và security tests.

### Câu 23. Response `no-store` có cần Vary matching để cache reuse?

Không có stored HTTP response hợp lệ để reuse. `no-store` cấm HTTP cache lưu; Vary không override.

### Câu 24. Response `no-cache` có được store một variant không?

**Có thể**, nếu đủ điều kiện. Nhưng phải successful validation trước reuse.

### Câu 25. `ETag` có thay `Vary` không?

**Không.** ETag là representation validator, không phải request-header selection rule.

### Câu 26. Một `304` của variant vi có thể tái sử dụng body en?

**Không.** Cache phải match stored selected representation và validator phù hợp.

### Câu 27. Strong ETag của gzip/identity có được trùng bừa không?

**Không.** Strong validators cần phản ánh byte-level representation identity đúng HTTP semantics; coded bytes khác nhau phải được xử lý phù hợp.

### Câu 28. `Vary: Accept-Language` có tự phân biệt `/catalog?page=1` và `page=2`?

**Không.** Target URI/query thuộc primary key; Vary không thay primary key.

### Câu 29. HTTP/3 làm thay nghĩa `Vary`?

**Không.** HTTP field semantics/caching vẫn như nhau qua HTTP/1.1, HTTP/2 và HTTP/3.

### Câu 30. `curl --compressed` hiển thị JSON rõ ràng có nghĩa server gửi identity bytes?

**Không.** Curl có thể tự giải nén gzip response trước khi hiển thị. Đọc Content-Encoding/transfer bytes để phân biệt.

### Câu 31. `Vary: X-Request-Id` có tốt để debug cache không?

Thường **không** nếu request ID không ảnh hưởng representation. Nó làm mỗi request thành variant khác, giảm HIT nghiêm trọng.

### Câu 32. `Vary: User-Agent` có thể gây gì?

Raw User-Agent có cardinality rất lớn; nếu không thật sự chọn representation theo nó, không nên thêm dimension ấy.

### Câu 33. Origin sửa Vary hôm nay, có xóa stored response cũ không?

**Không.** Stored entries trước đó có thể còn metadata cũ; cần versioning/purge/validation/rollout strategy tùy ngữ cảnh.

### Câu 34. Browser local cache và service worker Cache API có giống nhau không?

**Không.** Service worker code có thể áp caching logic riêng. Một wrong-language body có thể đến từ SW, không phải CDN/HTTP cache.

### Câu 35. Fresh `Age: 10` có bảo đảm cache chọn đúng variant?

**Không.** Freshness và Vary selection là hai phép kiểm tra khác nhau.

### Câu 36. Nếu CDN báo HIT mà user B nhận profile A, đó là thành công?

**Không.** Đây có thể là **security incident cross-user cache leak**. Ưu tiên bypass/purge và điều tra identity/cache-key/authorization.

## 20. Checklist thiết kế, triển khai và ứng phó

### 20.1. Trước khi phát `Vary`

1. **Representation selection:** Origin thật sự chọn body/metadata theo những request headers nào?
2. **Names:** `Vary` có chứa đúng **field names**, không chứa values?
3. **Coverage:** Tất cả code branches, languages, errors và redirects có phát Vary nhất quán không?
4. **Absence:** Request không có header cần Vary cho representation nào?
5. **Content negotiation:** `Accept`/`Accept-Language`/`Accept-Encoding`/Client Hints có được parse đúng field semantics không?
6. **Encoding:** Content-Encoding có đúng bytes truyền; gzip/identity có strong ETag hợp lệ không?
7. **CORS:** ACAO dynamic theo `Origin` có `Vary: Origin` và allowlist chặt không?
8. **Identity:** Có requests mang Authorization/Cookie hoặc tenant scopes không?
9. **Policy:** Response có thực sự public-safe không, hay cần `private`/`no-store`?
10. **Key:** Target URI, query, host/scheme và custom CDN key có đúng không?
11. **Validators:** ETag/Last-Modified có phân biệt selected representations khi cần không?
12. **Freshness:** Cache-Control, Age, Date, Expires và revalidation rules có được áp sau matching không?
13. **Variants:** Số combinations có hợp budget storage/HIT rate không?
14. **Rollout:** Stored entries cũ có cần purge/versioning khi thay negotiation logic không?
15. **Tests:** Đã test nhiều headers có/vắng, values, languages, content codings, browser/CDN và identities chưa?

### 20.2. Khi triển khai hoặc cấu hình CDN

1. Xác định **primary key** thực tế: method/URI/scheme/host/query.
2. Xác nhận CDN tôn trọng `Vary` hoặc config equivalently correct; không bỏ dimension có ảnh hưởng representation.
3. Tránh dùng custom key chỉ theo pathname cho resource có query/authority variation.
4. Đừng normalize `Accept-Language`, `Accept-Encoding` hoặc `Origin` bằng substring không đúng semantics.
5. Phân biệt case-insensitive header names với case/value semantics của từng field.
6. Test `Vary: *`: không serve stored response như regular variant HIT.
7. Kiểm tra origin shield/edge nhiều tiers; cả chain phải giữ matching/scope đúng.
8. Kiểm tra compression/transformation của CDN và việc cập nhật `Vary`/ETag/Content-Encoding.
9. Kiểm tra `304` metadata updates không khiến variant A thành B.
10. Không shared-cache personalized responses chỉ bằng Vary cookie/token.
11. Không ghi raw Cookie/Authorization/PII trong cache key logs/analytics.
12. Theo dõi per-variant HIT, MISS, eviction, normalization và origin bytes.
13. Có purge/rollback policy khi Vary contract đổi.
14. Thử status `200`, `206`, `301/302/308`, `404` và error bodies khi relevant.
15. Với cross-user leak, **dừng shared caching bị ảnh hưởng ngay**, không trì hoãn vì hit ratio.

### 20.3. Matrix regression tối thiểu

| Test | Request A | Request B | Điều kiện đúng |
| --- | --- | --- | --- |
| Language | vi | en | Không trả body vi cho en |
| Encoding | gzip | identity | Không gửi gzip bytes cho identity |
| Two fields | vi+gzip | en+gzip | Vary-match thất bại |
| Two fields | vi+gzip | vi+identity | Vary-match thất bại |
| Absent/present | Không Accept-Language | Accept-Language en | Không mặc định match |
| Header names | accept-language | Accept-Language | Names case-insensitive |
| Wildcard | Response `Vary: *` | Request matching URI | Không regular reuse |
| CORS | Origin app A | Origin app B | ACAO đúng từng Origin |
| CORS unknown | Origin untrusted | App allowlisted | Không phát nhầm ACAO của app khác |
| No Origin | Absent | Origin app A | Không mặc định match nếu Vary Origin |
| Auth | Bearer demo-a | demo-b | Không shared-cache profile |
| Tenant | tenant A | tenant B | Không cross-user/tenant reuse |
| Cache Control | Response no-store | GET lặp | Không stored HTTP HIT |
| Revalidation | ETag vi | GET en | Không dùng 304 để trả vi cho en |
| Encoding ETag | Strong ETag gzip | identity | Validators hợp lệ với coded bytes |
| Query | page=1 | page=2 | Không gộp sai resource |
| Redirect | Language vi | Language en | Location đúng variant |
| Error | Localized 404 vi | 404 en | Không trộn error body |
| Deployment | Vary cũ | Vary mới | Invalidation/metadata đúng |
| HTTP versions | HTTP/1.1 | HTTP/3 | Semantics không đổi |

### 20.4. Khi đang có lỗi “người dùng nhận sai biểu diễn”

1. **Xác minh nguồn phản hồi:** browser cache, service worker, CDN edge, shield, proxy hoặc origin?
2. **Lấy request đầy đủ:** method, scheme/authority/path/query, language/encoding/Origin, credential context đã redact.
3. **Đọc stored response metadata:** `Vary`, Content-Language, Content-Encoding, ACAO, ETag và Cache-Control.
4. **So với request đã tạo stored response** trên những dimensions Vary thực sự liệt kê.
5. **Kiểm tra raw vs normalized cache keys** và policy của từng hop, không chỉ vendor UI.
6. **Tách freshness và matching:** Age/TTL đúng không bảo đảm variant đúng.
7. **Xem revalidation:** có `304` thuộc đúng selected representation không?
8. **Xem compression/transforms:** proxy có đổi bytes mà quên Vary/ETag không?
9. **Xem deploy/purge:** có entries cũ trước khi origin bắt đầu phát Vary mới không?
10. **Nếu có PII/tenant mismatch:** bypass/purge và chạy incident review, không chỉ sửa UI locale.
11. **Thêm tests hai users/tenants và browser origins**, không chỉ một request tốt.
12. **Đo lại:** đúng variant, đúng auth, HIT/MISS và error rate; không tăng performance bằng cách bỏ Vary cần thiết.

### 20.5. Bảng quyết định chọn chiến lược

| Nhu cầu | Hướng ưu tiên | Cảnh báo |
| --- | --- | --- |
| Nội dung public theo ngôn ngữ | `Vary: Accept-Language` hoặc URL language riêng | Test absent/default và q-values |
| Public gzip/identity | `Vary: Accept-Encoding` cùng correct Content-Encoding | Validators và bytes phải đúng |
| ACAO dynamic theo Origin | `Vary: Origin` + allowlist | CORS không phải authorization |
| Nội dung theo bearer token | `private` hoặc `no-store` | Vary Authorization không đủ |
| Profile cực nhạy cảm | `no-store` | Không ngăn logs/app state |
| Public format theo Accept | `Vary: Accept` hoặc URLs riêng | Không nhầm Accept với Accept-Encoding |
| A/B bucket với nhiều values | Stable URL/bucket strategy, đúng key | Tránh raw Cookie cardinality |
| Một URI không thể mô tả selection fields | `Vary: *` nếu thực sự cần semantics ấy | Không regular reuse |
| Nhiều clients nhưng same public JSON | Không thêm Vary dimension vô nghĩa | Vary quá nhiều giảm HIT |
| Có cached variants cũ sai | Purge/invalidate/versioning | Sửa origin chưa xóa old entries |

## 21. Tổng kết: đúng request mới được dùng đúng representation

**`Vary` giải quyết một câu hỏi rất cụ thể:** khi HTTP cache đã có stored response, **request mới có phù hợp với các request header fields đã ảnh hưởng lựa chọn representation ấy không?** Nếu không phù hợp, không được dùng stored body/metadata của variant cũ chỉ vì method, URL hoặc TTL giống nhau.

Cùng `GET /catalog` có thể có bốn variants:

```text
Accept-Language=vi, Accept-Encoding=gzip     → vi + gzip
Accept-Language=vi, Accept-Encoding=identity → vi + identity
Accept-Language=en, Accept-Encoding=gzip     → en + gzip
Accept-Language=en, Accept-Encoding=identity → en + identity
```

Response `Vary: Accept-Language, Accept-Encoding` cho cache biết phải đối chiếu **cả hai request fields**. `Content-Language`/`Content-Encoding` mô tả representation được gửi; `ETag` có thể giúp revalidation **đúng selected representation**. `Age`/`max-age` có thể xác nhận entry còn fresh, nhưng **freshness không biến variant sai thành variant đúng**.

Những nguyên tắc phải nhớ:

- **`Vary` là response header chứa *tên* request fields**, không phải `vi`/`gzip` hay token values.
- **Primary cache key** thường có method + target URI; `Vary` là **secondary matching**, không thay URI/query/host.
- **Header names case-insensitive**, nhưng values có semantics riêng; không normalize tùy tiện.
- **Absent request field** không tự tương đương request field có giá trị default.
- **`Vary: *` không cho reuse theo Vary matching thông thường**, nhưng không đồng nghĩa `no-store`.
- **`Accept-Language`** có thể chọn localized body; **`Accept-Encoding`** có thể chọn gzip/identity bytes; **`Origin`** có thể chọn CORS metadata.
- **`Vary: Authorization`/`Vary: Cookie` không là authentication/authorization**, và có thể làm cardinality/metadata security tệ hơn.
- **`private`/`no-store` quyết định phạm vi storage**; Vary không override storage prohibitions.
- **`ETag`/`304` phải thuộc đúng selected representation**; origin 304 không có content để dựng body mới từ không khí.
- **Reverse proxies/CDNs có thể tạo variants qua transformations**, nên phải giữ metadata, coding, key và validators đúng.
- **Service worker, browser HTTP cache và CDN shared cache** là những layers có thể gây lỗi khác nhau.
- **HTTP/1.1, HTTP/2 và HTTP/3 giữ nguyên Vary semantics**; transport nhanh không chứng minh cache matching đúng.
- **Sai Vary trên public content có thể gây lỗi hiển thị; sai cache isolation trên dữ liệu người dùng có thể gây rò rỉ thông tin**.
- **Tăng HIT ratio bằng cách bỏ một Vary dimension cần thiết là đánh đổi tính đúng lấy hiệu năng**, không phải tối ưu hợp lệ.

Khi gặp response được cache, hãy kiểm tra theo thứ tự:

1. **Có được phép lưu?** Method/status, `Cache-Control`, credentials và data classification.
2. **Đúng resource không?** Method + full target URI và trusted cache partition.
3. **Đúng variant không?** `Vary` fields, original request values, absent/present và phép normalization hợp lệ.
4. **Được phép reuse bây giờ không?** `Date`/`Age`/`Expires`/freshness, request directives và revalidation.
5. **Có đúng người nhận không?** Authenticated identity, tenant scope, CORS/browser context và logs.

**Chọn đúng representation trước khi xét nó còn mới hay không** là nguyên tắc mấu chốt. Khi thực hiện đúng cả Vary matching, freshness/revalidation và authorization boundaries, ứng dụng Java, browser và các HTTP intermediaries mới có thể dùng cache để tăng hiệu năng mà không làm sai giao tiếp request–response hoặc lộ dữ liệu giữa các yêu cầu.
