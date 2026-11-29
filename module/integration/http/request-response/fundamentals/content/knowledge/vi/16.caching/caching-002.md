# Bộ nhớ đệm riêng (private cache) và dùng chung (shared cache)

Một trình duyệt đã tải trang đơn hàng của người dùng A. Lần xem tiếp theo, trình duyệt **có thể** dùng bản HTTP response từng lưu mà không cần gửi request mới. Nhưng nếu một CDN giữ chính response ấy rồi trả cho người dùng B, đó có thể là **rò rỉ dữ liệu nghiêm trọng**. Sự khác biệt không chỉ nằm ở nơi đặt cache: nó nằm ở **ai được phép dùng lại response, trong điều kiện nào và với request nào**.

Bài học này thuộc chương **Bộ nhớ đệm** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình HTTP request–response từ URL, method, status code, headers, body tới HTTP/1.1, HTTP/2, HTTP/3 và kết nối, cache có thể kết thúc một request sớm tại browser hoặc tại proxy/CDN. Ta tập trung vào **private cache và shared cache**, hiểu chính xác `Cache-Control: private`, `public`, `no-store`, `no-cache`, sự khác nhau giữa `max-age` và `s-maxage`, vai trò của `Authorization`/`Cookie`, `Vary`/validator, và cách tránh chia sẻ nhầm thông tin giữa các người dùng.

**Mục tiêu sau bài:** có thể đọc một response và giải thích **browser cache được phép lưu hay không**, **CDN/shared proxy cache được phép lưu hay không**, **khi nào mỗi bên được tái sử dụng**, **khi nào phải revalidate**, và **cần quan sát/thử nghiệm gì trước khi bật cache production**.

## 1. Private và shared là phạm vi tái sử dụng, không phải kiểu ổ đĩa

HTTP cache lưu **response và metadata** để một request sau có thể được đáp ứng mà không phải lấy lại full representation từ upstream. Hai loại cache quan trọng:

- **Private cache:** cache dành cho một người dùng hoặc một ngữ cảnh sử dụng riêng, ví dụ **HTTP cache của browser**. Nó không được dùng để đáp ứng tùy tiện các requests của người dùng khác.
- **Shared cache:** cache được thiết kế có thể phục vụ **nhiều người dùng/clients**, ví dụ **CDN edge**, forward caching proxy của tổ chức hoặc caching reverse proxy.

“Private” **không có nghĩa dữ liệu chắc chắn đã được mã hóa**, và “shared” **không có nghĩa mọi response của nó đều được chia sẻ vô điều kiện**. Cả hai phải tuân theo rules về cacheability, freshness, validation, request matching và các chính sách bảo mật liên quan.

### 1.1. Vị trí trong hành trình request

```mermaid
flowchart LR
    U["Người dùng A"] --> BA["Browser A / private HTTP cache"]
    V["Người dùng B"] --> BB["Browser B / private HTTP cache"]
    BA -->|"MISS hoặc cần revalidate"| CDN["CDN edge / shared HTTP cache"]
    BB -->|"MISS hoặc cần revalidate"| CDN
    CDN -->|"MISS hoặc revalidate"| O["Origin application"]
    O --> DB[("Database")]
    BA -. "Local fresh HIT" .-> U
    BB -. "Local fresh HIT" .-> V
    CDN -. "Shared fresh HIT" .-> BA
    CDN -. "Shared fresh HIT" .-> BB
```

Từ sơ đồ:

1. Browser A có thể giữ dữ liệu phù hợp với ngữ cảnh A trong private cache.
2. Browser B có private cache khác; response đã lưu ở A **không tự xuất hiện** ở B.
3. CDN dùng một shared cache để trả các **public representations** phù hợp cho A và B.
4. Nếu CDN có fresh HIT, nó **không cần gọi origin** cho exchange ấy, nhưng vẫn phải gửi HTTP response về browser.
5. Nếu browser có fresh local HIT, nó **có thể không cần một HTTP request mạng nào** cho resource đó.
6. Nếu endpoint riêng tư không cho shared-cache, CDN phải tôn trọng chính sách ngay cả khi việc lưu chung giúp giảm tải hơn.

Một số browser phân vùng HTTP cache theo top-level site, network isolation key hoặc các yếu tố riêng tư khác. Chi tiết partition phụ thuộc sản phẩm/phiên bản và **không làm thay đổi** ý nghĩa chuẩn của `private`/`public`. Tương tự, một CDN có thể có nhiều edge locations, nhiều tiers hoặc cache partitions riêng.

### 1.2. So sánh tổng quan

| Câu hỏi | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Ví dụ | Browser memory/disk HTTP cache | CDN, caching forward/reverse proxy |
| Phục vụ ai? | Một người dùng/ngữ cảnh riêng theo mô hình cache | Nhiều clients/người dùng phù hợp |
| Có được lưu response `Cache-Control: private` không? | **Có thể**, nếu không có điều kiện khác cấm lưu | **Không** được lưu response private theo quy tắc áp dụng |
| Có được lưu `Cache-Control: no-store` không? | Không | Không |
| Có thể lưu public asset không? | Có, nếu cacheable | Có, nếu cacheable |
| Dùng `max-age`? | Có, nếu directive áp dụng | Có, trừ khi `s-maxage` ưu tiên ở shared cache |
| Dùng `s-maxage`? | Không dùng nó để thiết lập freshness riêng của private cache | Có, nếu điều kiện áp dụng |
| Mất network RTT? | Local fresh HIT có thể tránh mạng cho tài nguyên | Shared HIT tránh upstream RTT; vẫn có client–edge network |
| Rủi ro đặc thù | Cache lưu cục bộ trên máy dùng chung, dữ liệu còn sau logout, stale UI | Rò rỉ response giữa user/tenant, cache poisoning, cache key sai |
| Quan sát | Browser DevTools/cache diagnostics | CDN/proxy `Cache-Status`, access logs, origin logs |

**Cacheability** (có được lưu hay không) khác **reusability** (lúc nào được trả từ stored response). Ví dụ `no-cache` thường cho phép lưu, nhưng yêu cầu **successful validation trước khi reuse**.

### 1.3. HTTP cache không phải mọi hình thức cache

| Cơ chế | Đối tượng lưu | Có tự bỏ request origin? |
| --- | --- | --- |
| Browser HTTP cache | HTTP responses, headers, validators | Có thể bỏ request mạng khi local HIT |
| CDN/reverse-proxy HTTP cache | HTTP responses và cache metadata | Có thể bỏ upstream origin request |
| Service Worker Cache API | Request/Response objects theo logic service worker | Có thể, nhưng **không phải cùng cơ chế tự động** của HTTP cache |
| Redis/in-memory application cache | Dữ liệu domain, kết quả truy vấn | Thường request HTTP vẫn tới app |
| Database buffer cache | Pages/index nội bộ DB | Không tự tránh HTTP request |

**Connection reuse cũng không phải response caching:** HTTP/2/HTTP/3 có thể truyền nhiều requests trên một connection mà không bắt tay TLS mới, nhưng server vẫn nhận và xử lý HTTP requests trừ khi một cache trả thay.

## 2. Đọc request–response theo hai vòng quyết định

Với `GET https://api.example.com/v1/catalog`, một browser cache và một CDN có thể cùng xem xét response. Tại **mỗi cache**, nên tách hai câu hỏi:

1. **Được lưu không?** Method/status/directives/authentication/policy có cho phép cache store response?
2. **Được dùng cho request này ngay không?** Có entry matching, freshness/validation có hợp lệ, `Vary` có khớp và có ràng buộc an toàn không?

```mermaid
flowchart TD
    R["Nhận GET mới"] --> M{"Có stored response matching URL/method/Vary?"}
    M -- "Không" --> U["MISS: gọi hop upstream"]
    U --> S{"Response mới có được phép lưu tại cache loại này?"}
    S -- "Có" --> STORE["Lưu response + metadata"]
    S -- "Không" --> DIRECT["Chỉ chuyển response về client"]
    STORE --> RETURN["Trả response"]
    DIRECT --> RETURN
    M -- "Có" --> F{"Response đủ fresh và không cần validation?"}
    F -- "Có" --> H["HIT: dùng stored representation"]
    F -- "Không" --> V["Revalidate khi có validator / policy cho phép"]
    V --> X{"Upstream trả gì?"}
    X -- "304" --> Y["Dùng body cũ + cập nhật metadata"]
    X -- "Response mới" --> Z["Xử lý representation/status mới"]
```

**Quyền lưu không đồng nghĩa quyền trả ngay:** response có thể được lưu với `no-cache` nhưng phải validate mỗi lần. Response có `private` có thể được lưu ở browser, nhưng **shared cache không được coi đó là public HIT**. Ngay cả response public cacheable vẫn phải khớp đúng URI, method, variants, authorization/policy và freshness.

### 2.1. Một ví dụ hai requests có cùng URL

**Public catalog**:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
Vary: Accept-Language
ETag: "catalog-vi-v12"

{"version":12,"items":[]}
```

Trong điều kiện khác đều cho phép cache:

- **Browser/private cache** dùng `max-age=60` để xét freshness.
- **CDN/shared cache** dùng `s-maxage=300` để xét freshness của shared entry.
- Nếu A và B đều gửi `Accept-Language: vi`, shared CDN có thể dùng cùng representation vì đây là dữ liệu public.
- Nếu B gửi `Accept-Language: en`, cached variant tiếng Việt không mặc nhiên phù hợp, do `Vary`.

**User profile**:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer <demo-token>

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"displayName":"Người dùng A"}
```

Browser cache có thể lưu response nếu không có điều kiện khác cấm; shared cache **không được lưu** response private. Tuy vậy browser còn phải kiểm soát việc thoát tài khoản, chuyển tài khoản trên một thiết bị và cách request được match. Với dữ liệu thật sự nhạy cảm, **`no-store` thường phù hợp hơn `private, max-age=30`**.

## 3. Chỉ thị Cache-Control có ý nghĩa gì với từng loại cache?

### 3.1. Bảng quyết định

| Response directive | Browser/private cache | CDN/shared cache | Ghi nhớ |
| --- | --- | --- | --- |
| `public` | Có thể lưu/reuse nếu đủ điều kiện | Có thể lưu/reuse nếu đủ điều kiện | Không đảm bảo content an toàn để công khai; do người phát response quyết định đúng. |
| `private` | Có thể lưu nếu không bị cấm khác | **Không được lưu** response private | Không thay thế TLS, auth hay xóa cache lúc logout. |
| `no-store` | Không lưu response trong HTTP cache | Không lưu response trong HTTP cache | Không phải cam kết mọi logs/local storage bị xóa. |
| `no-cache` | Có thể lưu, phải validate trước reuse | Có thể lưu, phải validate trước reuse | “Must validate”, **không phải** “do not store”. |
| `max-age=60` | Freshness 60 giây theo cách tính tuổi | Áp dụng khi không có directive ưu tiên dành cho shared | Tuổi phản hồi/`Age` có thể làm freshness còn lại ít hơn 60. |
| `s-maxage=300` | Không quyết định freshness cho private cache | Shared freshness 300 giây khi áp dụng | Có thể khác browser TTL. |
| `must-revalidate` | Hạn chế dùng stale nếu validation không thành công | Tương tự theo phạm vi áp dụng | Không phải buộc validation của entry **đang fresh**. |
| `proxy-revalidate` | Không áp dụng cho private cache | Hạn chế dùng stale ở shared cache | Dùng theo chính sách cần rõ. |
| `immutable` | Hint rằng representation fresh không đổi | Tùy mức hỗ trợ/policy | Thường gắn với asset có content hash. |
| `stale-while-revalidate=30` | Nếu hỗ trợ và không bị policy cấm | Nếu hỗ trợ và không bị policy cấm | Cho phép stale có giới hạn, không vô hạn. |

Một số directives có dạng mở rộng và được các browser/CDN hỗ trợ không đồng nhất. **Đừng chỉ đọc bảng rồi suy CDN cụ thể chắc chắn làm y hệt**; cần xác minh nền tảng, rules cấu hình và các điều kiện HTTP khác.

### 3.2. `private` không phải `no-store`

Đây là khác biệt dễ gây sự cố nhất.

```http
Cache-Control: private, max-age=120
```

Nghĩa là response không dành cho shared cache, **nhưng một private cache được phép lưu** nếu còn thỏa những điều kiện khác. Một browser có thể dùng lại representation trong thời gian fresh mà không hỏi origin.

```http
Cache-Control: no-store
```

Nghĩa là HTTP cache tuân thủ không được lưu response để tái sử dụng. Đây là lựa chọn đáng cân nhắc cho token, số dư nhạy cảm hoặc response mà việc giữ lại trên thiết bị người dùng cũng không phù hợp.

**Không có directive nào tự mã hóa dữ liệu, tự thu hồi quyền truy cập hoặc buộc phần mềm độc hại tôn trọng nó.** Ví dụ browser history, ứng dụng tự ghi file, logs, backups và các công cụ khác nằm ngoài bảo đảm xóa dữ liệu của chỉ thị HTTP caching.

### 3.3. `no-cache` khác `no-store`, bất kể private/shared

Một response có:

```http
Cache-Control: private, no-cache
ETag: "profile-v5"
```

Private cache **có thể lưu** body và ETag, nhưng phải hỏi lại server bằng validator trước khi dùng stored representation. Nếu response là `304 Not Modified`, nó dùng body cũ. Shared cache **vẫn không được lưu** vì có `private`.

Một response có:

```http
Cache-Control: no-store, max-age=3600
```

Không nên hiểu “fresh một giờ” để bỏ qua `no-store`. Việc phát directives mâu thuẫn là thiết kế tệ; `no-store` có ý nghĩa cấm lưu trong HTTP cache theo phạm vi áp dụng.

### 3.4. `public` không tự biến dữ liệu bí mật thành an toàn

```http
Cache-Control: public, s-maxage=600
```

Có thể thích hợp cho catalog công khai. Nhưng nếu body chứa đơn hàng riêng, số dư, email hoặc nội dung phụ thuộc bearer token, việc gắn `public` có thể cho phép shared caching trong những điều kiện mà nhà phát triển **không mong muốn**.

**Nguyên tắc:** chỉ dùng `public` khi representation **thực sự có thể sử dụng chung** trên mọi request matches theo cache key, `Vary` và authorization rules. Không thêm nó chỉ để tăng hit ratio.

### 3.5. `s-maxage` không phải TTL bắt buộc cho browser

```http
Cache-Control: public, max-age=30, s-maxage=600
```

Lựa chọn phổ biến: browser chỉ giữ fresh khoảng **30 giây**, shared CDN có thể giữ fresh **600 giây**. Khi browser cần request mạng sau 30 giây, CDN có thể vẫn trả fresh HIT từ entry của chính nó mà không hỏi origin. Hai thời hạn này tính theo **response age** tại mỗi cache, không đơn giản “đồng hồ bắt đầu lại mỗi lần một bên nhận body”.

### 3.6. Qualified `private` field names: biết để tránh sai

HTTP định nghĩa một dạng `private="field-name"` giới hạn **những header fields cụ thể** không được shared cache giữ lại, với các quy tắc chặt chẽ. Tuy nhiên **không nên dựa vào khả năng này nếu chưa kiểm chứng cache implementation**, vì hỗ trợ có thể không đầy đủ. Trong đa số API trả dữ liệu theo user, lựa chọn rõ ràng và an toàn hơn là `private` cho cả response hoặc `no-store` theo độ nhạy.
## 4. Authentication và Cookie: không được chia sẻ nhầm response

### 4.1. `Authorization` ảnh hưởng shared caching

Một client gọi:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-user-a

```

HTTP caching có **hạn chế đặc biệt** với shared caches khi request mang `Authorization`. Cache không được tùy tiện reuse stored response đó chỉ vì method là GET và status là `200`; các điều kiện caching, bao gồm response directives cho phép shared caching trong trường hợp phù hợp, phải được đáp ứng.

- `Cache-Control: private` **không cho shared cache lưu** response.
- `Cache-Control: no-store` **không cho HTTP caches lưu** ở cả browser lẫn CDN.
- `Cache-Control: public` hoặc một số response directives khác có thể cho phép shared caching theo quy tắc HTTP; chỉ dùng khi representation **thực sự được phép chia sẻ**.
- `Authorization` không phải cache key partition hoặc cơ chế kiểm soát quyền **tự động và đáng tin** của mọi CDN.
- Một response được phép cache theo giao thức vẫn có thể không an toàn để share theo luật nghiệp vụ hoặc tenant boundary.

Nếu không có thiết kế được kiểm chứng, endpoints `/v1/me`, `/v1/orders`, `/account/balance` nên tránh shared caching.

### 4.2. Cookie và Set-Cookie không tự quyết định cache policy

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Response có thể thay đổi theo session. Nếu proxy cache theo URL và bỏ qua user identity, người dùng B có thể nhìn thấy dashboard của A.

**Không có quy tắc HTTP phổ quát “hễ có Cookie thì mọi cache tự từ chối lưu” hoặc “Cookie tự được thêm vào mọi cache key”.** Cần explicit `private`/`no-store`, chính sách CDN/reverse proxy phù hợp và kiểm tra dữ liệu không được share qua user.

Cũng vậy, `Set-Cookie` trong response **không tự động** khiến mọi HTTP cache theo tiêu chuẩn bị cấm lưu. Một số implementations mặc định tránh caching response chứa `Set-Cookie`, nhưng đây không phải bảo đảm bảo mật của giao thức. Với personalized HTML/JSON, đánh dấu chính sách rõ ràng; không chỉ tin vào giá trị mặc định của vendor.

### 4.3. `Vary: Cookie` không thay thế authorization

Một ý tưởng có vẻ tiện là:

```http
Cache-Control: public, max-age=300
Vary: Cookie
```

Trên một trang cá nhân, điều này **không phải biện pháp an toàn mặc định**:

- Cookie có thể chứa session tokens và tạo rất nhiều variants khó quản lý.
- Một số proxy/CDN có custom cache-key rules không giống suy đoán từ `Vary`.
- Response có thể còn phụ thuộc auth headers, tenant identity hoặc dữ liệu khác.
- Authentication/authorization phải thực thi đúng, không dựa trên việc cache so khớp chuỗi header.

`Vary` giúp chọn representation phù hợp trong một cache **đã được phép lưu/reuse**; nó không biến nội dung cá nhân thành public data.

### 4.4. Logout và chuyển tài khoản trên cùng browser

Giả sử browser A nhận:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=600
Content-Type: application/json

{"displayName":"User A"}
```

Người dùng A logout, người dùng B dùng cùng browser profile. **`private` không cam kết browser xóa dữ liệu cũ khi logout.** Cần quản lý:

1. Dữ liệu nhạy cảm nên có `no-store` khi private caching không phù hợp.
2. SPA state, service worker Cache API, local/session storage là các tầng riêng phải được quản lý.
3. Kiểm thử chuyển tài khoản, Back/Forward, reload, offline và cache partitioning theo browser.
4. Không dựa vào việc đổi cookie để kết luận representation A không còn có thể xuất hiện ở mọi tầng.

`Clear-Site-Data` hoặc cơ chế xóa lưu trữ browser-specific có phạm vi và hỗ trợ riêng; không phải một giải pháp thay thế thiết kế cache/access control.

### 4.5. Private cache không phải private data store

Một API có thể gửi `private` để CDN không lưu response, trong khi chính ứng dụng lại dùng Redis key sai và rò rỉ dữ liệu tenant. HTTP response caching không tự bảo vệ **application caches**, logs hoặc object storage. Cũng không thể dùng `private` thay TLS, authentication và authorization.

## 5. Cache key, Vary và phân biệt representation

### 5.1. Đừng chỉ xem path

```text
GET https://api.example.com/catalog?page=1
GET https://api.example.com/catalog?page=2
```

Hai requests có thể trả nội dung khác nhau. Cache cần phân biệt **method, target URI, request headers được `Vary` chỉ định**, rồi kiểm tra policy/credentials/partition phù hợp. Đừng bỏ query, hostname hoặc request field ảnh hưởng response chỉ để tăng hit ratio.

### 5.2. `Vary` phục vụ content negotiation

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language
Content-Language: vi
Content-Type: application/json

{"title":"Danh mục"}
```

Request tiếng Anh `Accept-Language: en` không mặc nhiên được dùng bản vi.

| Request field | Biến thể cần phân biệt khi origin sử dụng |
| --- | --- |
| `Accept-Language` | Nội dung ngôn ngữ vi/en/fr |
| `Accept-Encoding` | gzip/br/identity |
| `Accept` | JSON/HTML/XML |
| Field riêng theo hợp đồng | Representation khác; cần `Vary` và cache-key policy phù hợp |

**`Vary: *` không có nghĩa “cache mọi biến thể”**; nó ngăn chọn stored response bằng cách so khớp các fields xác định theo quy tắc HTTP.

`Content-Encoding: gzip` nén response body. HTTP/2 HPACK và HTTP/3 QPACK nén **headers trên wire**, không có cùng ý nghĩa với content coding và không thay thế `Vary: Accept-Encoding`.

### 5.3. Multi-tenant shared cache cần ranh giới đã xác thực

Trong SaaS có `GET /api/settings` khác nhau theo tenant, shared cache chỉ dùng URL có thể khiến tenant A nhận config B. Hãy xác định:

- Tenant ID có từ token/certificate/host đã được validate hay chỉ một header tự khai?
- Có lý do nghiệp vụ hợp lệ để dùng chung response giữa các tenants không?
- Nếu không, có nên dùng application cache phân tách tenant thay vì shared HTTP response cache?
- Nếu có, key, authentication, invalidation và negative tests có chứng minh đúng ranh giới không?

**Không ghi raw bearer token vào cache key hoặc logs một cách tùy tiện**, và không coi một chuỗi request header là danh tính bảo mật đã được kiểm chứng.

## 6. Freshness, Age và conditional requests qua từng lớp

### 6.1. Hai tuổi fresh khác nhau, không có nghĩa hai representation khác

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

Browser xét freshness theo `max-age=60`, shared cache theo `s-maxage=300`, khi đủ điều kiện. Nếu CDN trả response đã có:

```http
Age: 90
```

browser không được coi đó là representation mới bắt đầu TTL 60 giây. `Age`, `Date`, thời gian truyền/lưu tham gia tính **current age**. `Age` không phải database query duration và không phải bằng chứng cache HIT tuyệt đối.

### 6.2. Browser stale nhưng CDN còn fresh

```mermaid
sequenceDiagram
    participant B as Browser / private cache
    participant E as CDN / shared cache
    participant O as Origin
    B->>E: GET /catalog + If-None-Match: "catalog-v12"
    E->>E: Stored representation còn đủ fresh theo shared policy
    E-->>B: 304 Not Modified khi điều kiện khớp
    B->>B: Dùng body cũ + metadata mới
    Note over E,O: Không nhất thiết có origin request ở lần này
```

CDN có thể đáp conditional GET theo stored response của nó khi đủ điều kiện. Khi CDN cũng stale, nó có thể forward validation lên origin. **Không suy origin đã chạy chỉ từ việc browser gửi `If-None-Match`.**

### 6.3. `304` là validation, không có body

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

Response nếu representation vẫn phù hợp:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60, s-maxage=300
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

`304` **không mang content**; cache phải có stored body tương ứng rồi cập nhật metadata theo quy tắc. Một CDN nhận `304` từ origin có thể trả `200` với body cached cho browser **không có representation cũ**. Status ở hai hop khác nhau là hai HTTP exchanges khác nhau.

`Last-Modified`/`If-Modified-Since` cũng hỗ trợ revalidation. `ETag` có strong (ví dụ `"v12"`) và weak (ví dụ `W/"v12"`) semantics; conditional comparisons phải tuân chuẩn. Không dùng weak ETag như bằng chứng byte identity trong mọi Range/resume use cases.

### 6.4. Request `no-cache` khác response `no-cache`

- **Response `Cache-Control: private, no-cache`:** private cache có thể giữ body nhưng **phải validate trước khi reuse**; shared không lưu do `private`.
- **Request `Cache-Control: no-cache`:** client yêu cầu caches không dùng stored response nếu chưa successful validation cho request ấy, **không phải lệnh purge** mọi stored entries.
- **Request `Cache-Control: max-age=0`:** tương tác với tuổi stored response; không coi luôn tương đương `no-cache` trong mọi chi tiết triển khai.

### 6.5. Invalidation không tự truyền từ CDN đến browser

Một CDN purge entry khi origin thay đổi, nhưng browser có thể còn private fresh entry. Nếu URL giữ nguyên và đã phát `max-age=31536000` cho immutable static asset, purge CDN **không làm mọi browser tự tải mới**. Với asset bất biến, **URL versioning/content hashing** là chiến lược cập nhật phù hợp.
## 7. Chính sách thực tế cho từng nhóm endpoint

Không có một header cache duy nhất phù hợp toàn hệ thống. Hãy bắt đầu từ câu hỏi: **Ai được phép xem representation? Nội dung được thay đổi thường xuyên tới mức nào? Điều gì xảy ra nếu client dùng bản cũ?**

### 7.1. Static asset với URL có content hash

```http
GET /assets/app.9f3c21.js HTTP/1.1
Host: static.example.com

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "app-9f3c21"
Vary: Accept-Encoding

...JavaScript bytes...
```

**Lý do:** file được xây theo content hash; thay byte tạo **URL mới**. Browser lẫn CDN có thể dùng lại trong thời gian dài mà không cần hỏi origin. `immutable` được hỗ trợ khác nhau giữa clients; hãy bảo đảm ứng dụng không thay body của URL cũ.

Không đặt `max-age=31536000` cho cùng một path `/app.js` nếu deployment thường xuyên thay nội dung tại path đó mà không có invalidation/versioning hợp lệ.

### 7.2. Catalog công khai: browser ngắn, CDN dài

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-v42"
Content-Type: application/json

{"version":42,"items":[]}
```

Trong điều kiện response cacheable và cache hỗ trợ:

- Browser có thể xem fresh tới khoảng 30 giây theo current age.
- Shared CDN có thể xem fresh tới khoảng 300 giây.
- Sau khi browser không còn fresh, một request mạng mới có thể được CDN đáp từ entry **còn fresh**.
- `Vary` phân biệt ngôn ngữ và content coding khi server thực sự chọn theo các fields đó.
- `ETag` giúp conditional request tránh chuyển body nếu representation không đổi.

**Đánh đổi:** nội dung catalog có thể thay tại origin trước khi cache hết freshness; người dùng sẽ tiếp tục thấy bản cũ trong giới hạn policy. Nếu giá cuối cùng phải chính xác khi checkout, server cần xác minh lại giá tại thao tác nghiệp vụ, **không lấy cached catalog làm nguồn xác thực thanh toán**.

### 7.3. Hồ sơ người dùng không quá nhạy cảm: private cache tùy hợp đồng

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json
ETag: "profile-v15"

{"displayName":"User A"}
```

Lựa chọn này có thể hợp lý với dữ liệu riêng nhưng ít nhạy cảm, nếu ứng dụng **đã kiểm soát** đổi tài khoản/logout/local state. Shared CDN không được lưu response private. Browser có thể giữ response fresh để giảm network request.

Nếu ứng dụng cần lấy bản mới ngay sau khi user tự chỉnh tên, cần invalidation/versioning/revalidation hoặc một cách cập nhật client state. **`private` không bảo đảm read-your-writes**.

### 7.4. Số dư, thông tin thanh toán hoặc token: no-store

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"105000","currency":"VND"}
```

Khi độ nhạy cao hoặc yêu cầu dữ liệu mới chính xác, tránh để browser/shared HTTP caches lưu response. Vẫn cần HTTPS, authentication, authorization, logging hygiene và bảo vệ storage phía ứng dụng. **Không coi no-store là bảo đảm dữ liệu không xuất hiện ở logs hoặc bộ nhớ runtime.**

### 7.5. Trang login/logout và phản hồi có session cookie

Một endpoint login có thể đặt session cookie qua `Set-Cookie`. Không có nghĩa shared cache tự cấm lưu toàn bộ response; chính sách an toàn nên được định nghĩa rõ, chẳng hạn:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: session=<demo>; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
```

Thông tin placeholder trong `Set-Cookie` chỉ minh họa. Không đưa token thật vào tài liệu hoặc log. Cần bảo vệ CSRF khi dùng cookies theo mô hình web, và không dùng cache headers thay cho cơ chế session security.

### 7.6. HTML shell công khai + API dữ liệu riêng

Một kiến trúc hữu ích: HTML/CSS/JS shell là nội dung public/immutable, còn `GET /api/me`, `GET /api/orders` là private/no-store. Nhờ đó CDN cache được **tài nguyên dùng chung** mà không lưu thông tin cá nhân.

**Điều kiện:** HTML shell thực sự không chứa thông tin cá nhân, feature flags theo tenant hoặc dữ liệu auth mà cache key không kiểm soát. Nếu server-side rendering chèn tên user trực tiếp vào HTML, shell không còn public theo nghĩa đó.

### 7.7. Bảng chọn nhanh

| Tài nguyên | Chính sách tham khảo | Browser | Shared CDN | Điều kiện tiên quyết |
| --- | --- | --- | --- | --- |
| Asset có hash trong URL | `public, max-age=31536000, immutable` | Lưu dài | Lưu dài | URL thay khi byte đổi |
| Catalog public | `public, max-age=30, s-maxage=300` | Fresh ngắn | Fresh dài hơn | Không có dữ liệu theo user; `Vary` đúng |
| Profile ít nhạy cảm | `private, max-age=30` | Có thể lưu | Không lưu | Chuyển tài khoản/logout được kiểm soát |
| Profile cần revalidation | `private, no-cache` + validator | Có thể lưu, phải validate | Không lưu | Validator đúng; dữ liệu không quá nhạy |
| Số dư/credential | `no-store` | Không HTTP-cache | Không HTTP-cache | TLS/auth vẫn bắt buộc |
| Login/session exchange | `no-store` | Không HTTP-cache | Không HTTP-cache | Không phát response public chứa cookie cá nhân |
| Trạng thái job theo user | `no-store` hoặc `private, no-cache` | Theo hợp đồng | Không lưu nếu private | Không làm stale thành “job finished” |
| Redirect public lâu dài | Freshness có chủ đích | Có thể lưu | Có thể lưu | Đích đã xác minh, có kế hoạch rollback |

Đây là **các mẫu thiết kế**, không phải bộ luật bắt buộc cho mọi API. Trước khi dùng, phải rà soát tính nhạy cảm, SLA nhất quán và cấu hình thực của intermediary.

## 8. Lợi ích hiệu năng ở đúng hop: private HIT khác shared HIT

### 8.1. Private cache HIT bỏ được gì?

Giả sử browser đã lưu fresh CSS. Khi trang khác tham chiếu CSS đó, browser có thể dùng file từ disk/memory:

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant E as CDN edge
    participant O as Origin
    U->>U: Lookup private HTTP cache
    U->>U: Fresh HIT, dùng stored CSS
    Note over U,E: Có thể không có HTTP network request mới
    Note over E,O: Không có upstream request cho lần dùng này
```

Browser vẫn phải parse CSS và render UI, nhưng có thể tránh network round trip, TLS connection acquisition và download bytes của resource này. Nếu response `no-cache` hoặc stale, vẫn có thể phải gửi conditional request.

### 8.2. Shared cache HIT bỏ được gì?

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant E as CDN edge
    participant O as Origin
    U->>E: GET /assets/logo.svg
    E->>E: Shared fresh HIT
    E-->>U: 200 OK + stored content
    Note over E,O: Không có origin request mới
```

Client vẫn chịu **network client–CDN** và phải nhận body (trừ cache local/browser khác). CDN giúp giảm origin RTT, origin request rate, DB/serialization work khi có và upstream egress.

### 8.3. Mô hình định lượng hai lớp cache

Giả sử có **10.000 yêu cầu GET tài nguyên công khai** trong một khoảng:

- Browser/private caches đáp ứng **80%** ngay tại thiết bị.
- Trong **2.000 yêu cầu còn gửi tới CDN**, CDN shared cache đáp ứng **75%** từ fresh entries.
- Còn lại phải gọi origin (bỏ qua retries/prefetch/revalidation để minh họa).

```text
Tổng lượt cần resource:       10.000
Browser HIT (80%):             8.000
Requests tới CDN:              2.000
CDN HIT (75% của 2.000):       1.500
Requests tới origin:             500

Tỷ lệ origin requests ≈ 500 / 10.000 = 5%
```

Ở mô hình này, private cache tránh 8.000 client–CDN requests; shared cache tránh thêm 1.500 CDN–origin requests. **Nếu endpoint là dữ liệu private mà CDN không được cache**, tỷ lệ CDN HIT trong mô hình này phải là **0 cho loại response ấy**; không thể áp 75% như tài nguyên public.

Con số chỉ là **giả định để phân tách vai trò cache**, không phải phép tính thực nghiệm. Revalidation, background refresh, CDN request collapsing, redirects, retries và eviction có thể làm origin load khác.

### 8.4. Request hit ratio và byte hit ratio

900 icon kích thước 2 KB đều HIT, nhưng 100 báo cáo 20 MB đều MISS:

- Request hit ratio: 900/1.000 = **90%**.
- Origin bytes vẫn chủ yếu đến từ 100 báo cáo lớn.
- Shared HIT file 100 MB vẫn có **100 MB client–edge transfer**, chỉ tránh 100 MB upstream.

Nên đo **request HIT, byte HIT, origin request/byte offload và TTFB/total latency p50/p95/p99**, có phân nhóm theo path, user geography và cache tier. Một cache giúp p50 tốt hơn nhưng p99 vẫn chậm nếu tail là cache MISS hoặc download lớn.

### 8.5. Cache có overhead và rủi ro consistency

Cache không luôn nhanh hơn:

- MISS vẫn tốn lookup/route/buffer ở proxy.
- Stale revalidation vẫn có upstream RTT.
- Cache có `Vary` quá rộng có thể có hit ratio thấp.
- Entry bị evict do dung lượng dù TTL còn.
- Proxy có thể làm chậm phản hồi do compression/disk I/O.
- Stale content có thể vi phạm yêu cầu nghiệp vụ dù giảm TTFB.

**Thành công của cache = giảm công việc lặp lại trong giới hạn dữ liệu được phép dùng chung, không phải tăng hit ratio bằng mọi giá.**

## 9. Stale, invalidation và cache ownership

### 9.1. Invalidate shared cache không phải invalidate private cache

Một operator gọi purge API của CDN sau deploy. CDN edge xóa entry, nhưng browser của người dùng vẫn giữ private response có `max-age=600`. Khi browser không gửi request mạng, purge CDN không tác động tức thì tới bản browser đã lưu.

Các phương án:

- **Versioned URL/content hash** cho immutable assets.
- **TTL ngắn** cho response động.
- **ETag/Last-Modified** và revalidation.
- **Purge** cho shared CDN/proxy khi cần và có khả năng thực hiện.
- **Client-state invalidation** cho SPA/data fetching layer khi người dùng thay đổi dữ liệu.

Mỗi chiến lược tác động đến một **loại cache và một phạm vi**. Đừng hứa “purge CDN là mọi client nhìn thấy bản mới ngay”.

### 9.2. Stale-while-revalidate và stale-if-error

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Một cache hỗ trợ có thể phục vụ stale trong khoảng được phép khi revalidate background, nếu không bị directives/policy khác cấm. `stale-if-error` có thể cho phép response stale khi upstream lỗi trong giới hạn đã khai báo.

**Không dùng stale policies cho tài nguyên nhạy cảm hoặc trạng thái giao dịch cần chính xác** nếu điều đó mâu thuẫn business contract. Với shared cache, phải đánh giá security của nội dung cũ; với private cache, phải đánh giá thao tác logout/đổi tài khoản.

### 9.3. Cache stampede và cache tiering

Một catalog public hot hết TTL, hàng nghìn clients cùng request. Shared CDN có thể áp request collapsing/refresh locking hoặc stale-while-revalidate để giảm upstream burst. Nhưng nếu nhiều browser caches cùng hết freshness, CDN vẫn phải phục vụ nhiều client requests dù có thể chỉ gọi một lần origin.

Các biện pháp:

- Request collapsing/coalescing cho cùng cache key.
- TTL jitter cho các keys khác nhau theo khả năng nền tảng.
- Background refresh/prefetch khi hợp đồng và tài nguyên cho phép.
- Rate limits/bulkheads ở origin khi MISS burst.
- Theo dõi revalidation rate và requests origin quanh expiry.

### 9.4. Cache phân tán ở nhiều regions

Một purge có thể được nhân bản tới nhiều CDN edges nhưng không hoàn tất tức thì tại mọi nơi. Nếu dữ liệu bắt buộc đồng bộ mạnh, một hệ thống shared cache phân tán có TTL/purge asynchronous không nên là nguồn sự thật duy nhất. Cần business consistency rules, operation/version IDs và xác minh khi ghi dữ liệu.
## 10. Rủi ro bảo mật của private và shared caching

### 10.1. Shared-cache leak: người dùng B nhìn thấy dữ liệu A

Một gateway/CDN được cấu hình cache mọi HTTP `200` theo URL. User A gọi:

```text
GET /v1/me + Authorization: Bearer demo-a
→ 200 {"user":"A","email":"a@example.test"}
```

User B gọi cùng URL, CDN trả stored response của A. Đây là **rò rỉ dữ liệu**, dù HTTP status là `200` và TTFB rất thấp.

Biện pháp:

1. Origin phát `private` hoặc `no-store` phù hợp cho response theo user.
2. CDN tuân các directives và **không có override cache-everything nguy hiểm**.
3. Bảo vệ authentication/authorization; đừng giả định response key tự bao gồm danh tính user.
4. Thử hai users/tenants khác nhau với cùng URL và kiểm tra response, cache status, logs.
5. Có quy trình tắt cached route, purge và điều tra phạm vi ảnh hưởng khi sai.

### 10.2. Cache poisoning và cache deception

**Cache poisoning** xảy ra khi stored response bị tác động bởi input mà cache key/validation không nhận diện đầy đủ, khiến những requests sau nhận nội dung sai. Ví dụ ứng dụng tạo absolute URLs từ `X-Forwarded-Host` không đáng tin, trong khi proxy cache response theo host khác. Cần validate authority, chỉ tin forwarded headers từ trusted proxies và thống nhất cache key với representation.

**Cache deception** có thể xuất hiện khi CDN xem một URL có đuôi `.css` là static/public, nhưng application route đó thực tế trả HTML/JSON cá nhân. Không dùng file extension hoặc path regex đơn giản thay cho hiểu biết về **loại nội dung và quyền truy cập**.

### 10.3. Browser private cache vẫn có rủi ro

Private HTTP cache không phải “kho lưu trữ mã hóa chỉ user đã đăng nhập đọc được”. Trên thiết bị dùng chung, dữ liệu có thể còn trong browser profile hoặc các storage khác sau logout. Khi cần tránh lưu dữ liệu nhạy cảm, dùng `no-store`, quản lý state ứng dụng và thử luồng **A → logout → B**, Back/Forward, offline.

`private` và `no-store` cũng không thay thế HTTPS, authentication, authorization, giới hạn logging hay việc giữ secrets khỏi analytics/crash reports.

### 10.4. Bảng ranh giới bảo mật

| Cơ chế | Bảo vệ gì? | Không tự bảo vệ |
| --- | --- | --- |
| HTTPS/TLS | Byte trên connection được bảo vệ | Cache đã được phép đọc HTTP phát nhầm response |
| Authentication | Ai đang gọi | Cache key và stored data phù hợp user |
| Authorization | Ai được đọc tài nguyên | Cache ngoài app tôn trọng quyền |
| `private` | Ngăn shared HTTP cache lưu response | Browser xóa entry sau logout |
| `no-store` | Ngăn HTTP caches lưu response theo semantics | Logs, app state, OS storage ngoài HTTP cache |
| `Vary` | Chọn đúng variant theo request fields | Identity hoặc access-control proof |
| Purge CDN | Loại bỏ entry tại CDN scope | Mọi browser local cache tự bị xóa |

## 11. HTTP method, status và version không làm mất ranh giới private/shared

### 11.1. GET/HEAD so với mutation methods

- **GET** là trường hợp lưu cached response phổ biến nhất.
- **HEAD** có khả năng cập nhật metadata cho stored response theo quy tắc.
- **POST** không tự cacheable như GET trong mọi trường hợp; muốn cache POST cần các điều kiện rõ của HTTP.
- **PUT/DELETE** có thể làm invalidation cached responses liên quan khi đi qua cache theo semantics; không dùng stored GET để giả vờ mutation đã thành công.
- **PATCH** không trở thành GET chỉ vì server trả `200`.

Phải kiểm tra **method, status, cache directives, request credentials và policy**. Đừng bật shared caching toàn bộ API dựa vào status `200`.

### 11.2. Những status dễ nhầm

| Status | Điều cần lưu ý |
| --- | --- |
| `200 OK` | Có thể do origin, browser hoặc CDN tạo/trả; không chứng minh HIT. |
| `204 No Content` | Không có response content; cache semantics tùy điều kiện. |
| `206 Partial Content` | Range caching cần bảo đảm `Content-Range` và validators đúng, không trộn versions. |
| `301`/`308` | Redirect có thể được cache theo policy, gây stale redirect nếu đích đổi. |
| `304 Not Modified` | Revalidation result, không có body mới, có thể cập nhật metadata. |
| `404 Not Found` | Có thể bị negative caching; tài nguyên mới tạo có thể vẫn thấy 404 cũ. |
| `401`/`403` | Response liên quan auth/quyền; tránh shared caching không kiểm soát. |
| `5xx` | Không tự cache tùy tiện; `stale-if-error` chỉ khi policy/hỗ trợ cho phép. |

### 11.3. HTTP/1.1, HTTP/2 và HTTP/3 giữ nguyên ý nghĩa

HTTP/1.1 gửi headers dạng text, HTTP/2 gửi HEADERS/DATA trên TCP/TLS, HTTP/3 gửi qua QUIC streams trên UDP. **`private` vẫn cấm shared cache lưu**, `s-maxage` vẫn dành cho shared cache, `304` vẫn không có body. Một CDN có thể dùng HTTP/3 với browser nhưng HTTP/2 với origin; cache lookup/response eligibility không thay đổi chỉ vì ALPN khác.

**Connection reuse khác response reuse:** hai GET trên cùng h2 connection vẫn có thể gọi origin hai lần; một browser local HIT có thể không tạo h2/h3 stream mạng nào.

### 11.4. Content negotiation và redirect

Nếu origin chọn response theo `Accept-Language`, `Accept`, `Accept-Encoding` thì `Vary` giúp cache phân biệt variants. `Content-Encoding: gzip` nén body, không giống HTTP/2 HPACK hoặc HTTP/3 QPACK nén headers.

Một `308 + Location` có thể được cache, nhưng việc follow `Location` là **request mới** tới URL đích. Phải xét domain/credentials/cache policy của đích riêng; redirect cache cũ có thể tồn tại sau khi origin sửa route.

## 12. Quan sát và chẩn đoán đúng cache tier

### 12.1. Dấu hiệu trong response

| Tín hiệu | Diễn giải có cơ sở | Điều không được kết luận |
| --- | --- | --- |
| DevTools “memory/disk cache” | Browser có thể dùng local stored response | CDN HIT ở lần ấy |
| `Cache-Control: private` | Shared HTTP cache không được lưu response | Browser chắc chắn đã cache |
| `Cache-Control: public` | Shared caching có thể hợp lệ khi đủ điều kiện | Dữ liệu chắc chắn an toàn để share |
| `Age: 45` | Response có tuổi ước lượng | DB query mất 45 ms hoặc cache HIT được chứng minh |
| `Cache-Status` | Một cache có thể khai báo hit/forward/ttl nếu triển khai | Tất cả proxies cùng báo đủ |
| `Via` | Dấu vết chuyển tiếp giữa một số HTTP proxies | Shared cache HIT chắc chắn |
| `X-Cache: HIT` | Vendor khai báo trạng thái theo quy tắc riêng | Header chuẩn/đồng nghĩa ở mọi nhà cung cấp |
| `304` | Conditional validation | Browser/CDN tự lưu body trong lần này |
| Origin log không thấy GET | Có thể browser hoặc CDN HIT | Không thể là WAF block/route khác/log sampling |

`Cache-Status` là một header có cấu trúc cho cache diagnostics khi triển khai; headers vendor như `CF-Cache-Status` hoặc `X-Cache` không nên được xem là chuẩn chung có cùng nội dung.

### 12.2. Bảng triệu chứng

| Triệu chứng | Nguyên nhân cần xét | Điều cần kiểm tra |
| --- | --- | --- |
| Browser không local HIT | `no-store`, `no-cache`, hard reload, eviction, Disable cache | DevTools request/response headers |
| CDN luôn MISS | `private`, credentials, policy, `Set-Cookie` vendor defaults, variants quá nhiều | CDN cache rule logs, `Cache-Control`, `Vary` |
| GET public trả sai ngôn ngữ | Thiếu `Vary: Accept-Language` hoặc custom key sai | Request headers và CDN key |
| Browser đã logout nhưng còn thấy profile | Local HTTP/application cache hoặc bfcache state | Logout flow, `no-store`, client state |
| User khác nhận cùng response riêng | Shared cache leak hoặc app cache tenant bug | Vô hiệu cached route, đối chiếu từng identity |
| Origin đã đổi nhưng body cũ | TTL, cached redirect, purge chậm, validator không đổi | ETag/Age/Date, CDN và browser state |
| p99 cao dù CDN HIT nhiều | MISS spike, file lớn, cache stampede | Phân nhóm HIT/MISS và bytes |
| Response `304` bị JSON parser báo lỗi | Client lấy body từ `304` thay vì stored representation | Conditional flow |

### 12.3. Đừng chỉ đo một hit ratio

Một báo cáo tốt nên phân biệt **local browser hit ratio**, **CDN hit ratio tính trên requests tới CDN**, **origin request offload**, **byte hit ratio**, latency p50/p95/p99 và số upstream revalidations. Với private endpoint `no-store`, **0 shared HIT là hành vi đúng** chứ không phải thất bại tối ưu.
## 13. Thực hành curl và Browser DevTools

Các phép thử sau giúp **đọc chính sách caching và quan sát dấu vết cache**. `curl` thông thường **không tự lưu HTTP response cache giữa các lần chạy**: một `304` do gửi `If-None-Match` thủ công chưa phải bằng chứng CDN hoặc browser HIT.

### 13.1. Đọc headers public

**Linux/macOS:**

```bash
curl -i https://example.com/
curl -I https://example.com/
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i https://example.com/
curl.exe -I https://example.com/
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' https://example.com/
```

`-I` tạo **HEAD request**, không phải GET rồi ẩn body. `example.com` là domain tài liệu, có thể không phát các headers cache bạn mong muốn; dùng endpoints được phép kiểm thử. Nên tìm `Cache-Control`, `ETag`, `Age`, `Vary`, `Cache-Status`, `Via` nếu hiện diện.

### 13.2. Revalidation không phải purge

```bash
# Khi đã biết ETag thực tế của endpoint cho phép thử
curl -i -H 'If-None-Match: "catalog-vi-v1"' \
  http://127.0.0.1:8092/catalog

# Request no-cache yêu cầu validation khi dùng stored response
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8092/catalog
```

Nếu nhận `304`, server đang xác nhận conditional request. `304` không mang content; một cache client đúng sẽ dùng stored body trước đó. Request `Cache-Control: no-cache` **không xóa vĩnh viễn entries khỏi CDN** và không đảm bảo chính client nhìn thấy `304`.

### 13.3. Phân biệt browser và CDN

Trong Browser DevTools → Network:

1. Bỏ chọn **Disable cache** nếu muốn quan sát browser caching bình thường.
2. Tải asset public lần đầu, ghi status/headers/transfer bytes/timing.
3. Truy cập lại khi fresh; kiểm tra “from memory cache” hoặc “from disk cache” theo UI browser.
4. Kiểm tra một lần browser vẫn gửi request nhưng CDN có `Cache-Status` hoặc vendor metadata HIT.
5. So sánh endpoint `private` và `no-store`; không dùng tài khoản/data nhạy cảm khi ghi hình hoặc chia sẻ logs.
6. Kiểm tra reload, hard reload, cache partitioning/service worker và connection reuse để không gán toàn bộ giảm latency cho HTTP caching.

**Không có một header duy nhất chứng minh mọi hop cache đều HIT.** Origin access logs, CDN hit/miss logs và browser Network diagnostics phải được đọc theo từng vị trí.

## 14. Lab Java: origin phát public, private và no-store

Lab tạo **HTTP server ở localhost**, không có CDN/cache proxy. Nó minh họa origin có thể gửi ba chính sách cho ba endpoint, và `ETag/304` cho response công khai.

- `GET /catalog`: `public, max-age=60, s-maxage=300`, `Vary: Accept-Language` và ETag.
- `GET /profile`: dữ liệu demo theo header `Authorization: Bearer lab-a` hoặc `lab-b`, `private, max-age=30`, `Vary: Authorization`.
- `GET /wallet`: dữ liệu giả lập nhạy cảm, `no-store`.

**Cảnh báo:** header Bearer trong lab là **identity giả lập, không phải xác thực an toàn**. Server không có TLS, database, rate limits hoặc auth production. Chỉ bind `127.0.0.1` và không dùng thông tin thật.

### 14.1. Tạo file `PrivateSharedCacheLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public class PrivateSharedCacheLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8092), 0);
        server.createContext("/", PrivateSharedCacheLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8092");
    }

    static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                send(x, 405, "{\"error\":\"use_get\"}");
                return;
            }
            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/catalog": catalog(x); break;
                case "/profile": user(x, false); break;
                case "/wallet": user(x, true); break;
                default:
                    x.getResponseHeaders().set("Cache-Control", "no-store");
                    send(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    static void catalog(HttpExchange x) throws IOException {
        String accept = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = accept != null
                && accept.toLowerCase().startsWith("vi");
        String etag = vi
                ? "\"catalog-vi-v1\"" : "\"catalog-en-v1\"";
        String body = vi
                ? "{\"title\":\"Danh muc\",\"items\":[]}"
                : "{\"title\":\"Catalog\",\"items\":[]}";

        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=60, s-maxage=300");
        x.getResponseHeaders().set("Vary", "Accept-Language");
        x.getResponseHeaders().set("ETag", etag);

        String condition = x.getRequestHeaders()
                .getFirst("If-None-Match");
        if (etag.equals(condition)) {
            // Mô phỏng một validator; không phải RFC parser hoàn chỉnh.
            x.sendResponseHeaders(304, -1);
            return;
        }
        send(x, 200, body);
    }

    static void user(HttpExchange x, boolean sensitive)
            throws IOException {
        String auth = x.getRequestHeaders()
                .getFirst("Authorization");
        String identity;
        if ("Bearer lab-a".equals(auth)) identity = "A";
        else if ("Bearer lab-b".equals(auth)) identity = "B";
        else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            send(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        if (sensitive) {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            send(x, 200,
                    "{\"user\":\"" + identity + "\",\"balance\":\"100\"}");
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=30");
            x.getResponseHeaders().set("Vary", "Authorization");
            send(x, 200,
                    "{\"user\":\"" + identity + "\",\"name\":\"Demo "
                            + identity + "\"}");
        }
    }

    static void send(HttpExchange x, int code, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = x.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

Chạy bằng JDK 11+:

```bash
javac PrivateSharedCacheLab.java
java PrivateSharedCacheLab
```

Nếu môi trường module cần, có thể thêm `--add-modules jdk.httpserver` khi compile/run. Nếu cổng 8092 bận, thay ở code và URL kiểm thử.

### 14.2. Kiểm tra response policy

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8092/catalog

curl -i -H 'Authorization: Bearer lab-a' \
  http://127.0.0.1:8092/profile

curl -i -H 'Authorization: Bearer lab-b' \
  http://127.0.0.1:8092/profile

curl -i -H 'Authorization: Bearer lab-a' \
  http://127.0.0.1:8092/wallet
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8092/catalog"
curl.exe -i -H "Authorization: Bearer lab-a" "http://127.0.0.1:8092/profile"
curl.exe -i -H "Authorization: Bearer lab-b" "http://127.0.0.1:8092/profile"
curl.exe -i -H "Authorization: Bearer lab-a" "http://127.0.0.1:8092/wallet"
```

| Test | Response headers | Ý nghĩa |
| --- | --- | --- |
| `/catalog` | `public, max-age=60, s-maxage=300` | Có thể lưu ở private/shared nếu đủ điều kiện |
| `/profile` user A | `private, max-age=30` | Không được lưu ở shared; body giả lập A |
| `/profile` user B | `private, max-age=30` | Không được lưu ở shared; body giả lập B |
| `/wallet` | `no-store` | HTTP cache không được lưu |
| Thiếu bearer demo | `401` + `no-store` | Không coi error là bản public cacheable |

**Lưu ý:** Tất cả requests ở bảng **đều đi thẳng tới origin lab**. Headers chỉ diễn đạt policy, không có shared HIT trong lab. Không dùng `Vary: Authorization` như một lý do để mở public caching cho profile thật.

### 14.3. Public ETag và response `304`

```bash
curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "catalog-vi-v1"' \
  http://127.0.0.1:8092/catalog
```

Server trả `304` không có body khi ETag khớp. Nếu gửi `Accept-Language: en` cùng ETag vi, server trong lab trả `200` với variant en. Việc so sánh một ETag chính xác chỉ để học; production parser cần danh sách validators, weak matching, wildcard `*`, conditional priority và các rules khác của HTTP.

**Để quan sát CDN/shared HIT thật**, cần đặt một caching proxy hợp lệ trước lab và xem metrics/config của proxy ấy. Đừng kết luận `curl` đã tự cache khi server chỉ xử lý conditional GET.
## 15. Case study: dùng sai loại cache dẫn tới điều gì?

### 15.1. Catalog HIT ở CDN, không có request origin

Browser A chưa có stored response cho `GET /catalog`. CDN có fresh public response và trả `200` ngay.

**Phân tích:** Đây có thể là **shared HIT**, không phải browser local HIT. Browser vẫn gửi HTTP request và nhận content qua mạng; origin tránh exchange đó. Cần kiểm tra edge cache status/log nếu muốn chứng minh không có upstream request.

### 15.2. `/v1/me` bị phát nhầm cho người khác

Một caching proxy có rule bỏ qua response `private` và lưu theo path. Client B nhận thông tin user A từ shared stored response.

**Phân tích:** Đây là lỗi nghiêm trọng ở policy/triển khai cache. Dừng shared caching route, purge, điều tra ảnh hưởng, rà soát auth và thêm regression tests hai identities. **`private` không được override chỉ để đạt hit ratio cao.**

### 15.3. Trang profile có `private` vẫn xuất hiện sau logout

User A dùng một browser profile, đã lưu response `private, max-age=600`. Sau logout, ứng dụng chưa xóa local state, và người dùng B có thể thấy tên A khi điều hướng quay lại.

**Phân tích:** `private` nghĩa là không được lưu trong shared cache, **không phải đảm bảo browser xóa nội dung khi logout**. Dùng `no-store` cho thông tin nhạy cảm, quản lý browser state và thử logout/Back/Forward/đổi tài khoản.

### 15.4. CDN không có HIT dù origin phát `public`

Origin trả `Cache-Control: public, max-age=60`, nhưng CDN liên tục MISS. Response còn có `Set-Cookie` và CDN configuration mặc định không cache response mang field này.

**Phân tích:** Một số implementations chặn theo policy riêng, mặc dù `Set-Cookie` không mặc nhiên cấm caching theo HTTP semantics. Kiểm tra vendor rules, authentication, `Vary`, cache key, status và request directives. **Không xóa `Set-Cookie` một cách tùy tiện** nếu nó phục vụ chức năng security/session cần thiết.

### 15.5. Dùng `Vary: Cookie` rồi shared-cache trang riêng tư

Team tăng HIT bằng `Cache-Control: public, Vary: Cookie` cho dashboard. Một số proxies áp key khác nhau hoặc mất biến thể; rủi ro lộ data còn tồn tại.

**Phân tích:** `Vary` là matching metadata, **không phải chính sách phân quyền**. Trang cần auth nên tránh shared caching trừ khi một thiết kế isolation đầy đủ được chứng minh và kiểm thử.

### 15.6. Browser hết freshness, CDN còn fresh

Origin phát `max-age=30, s-maxage=300`. Sau 90 giây, browser phải truy cập mạng hoặc revalidate, nhưng CDN vẫn có entry đủ fresh theo shared policy.

**Phân tích:** Không mâu thuẫn. Browser/private và CDN/shared có freshness directives khác nhau. `Age` cùng `Date` cần được xét; CDN có thể xử lý conditional request nếu phù hợp mà không gọi origin.

### 15.7. Origin trả `304`, client nhận `200`

CDN stale gửi `If-None-Match` tới origin; origin xác nhận `304`. CDN dùng stored representation và trả `200` với body cho browser không có bản cũ.

**Phân tích:** `304` ở upstream và `200` ở downstream là **hai HTTP exchanges khác nhau**. Không parse JSON từ body của `304` vì response không có content.

### 15.8. Tài nguyên mới vẫn trả `404`

Một URL `/reports/42` chưa tồn tại tại thời điểm GET đầu; shared cache lưu `404` theo chính sách. Sau khi job tạo file, CDN vẫn trả cached `404` trong thời hạn freshness.

**Phân tích:** Negative caching có thể phù hợp cho một số URLs nhưng gây stale “chưa tồn tại” khi tài nguyên đang được sinh. Cần status resource, cache policy/TTL phù hợp cho giai đoạn tạo và invalidation sau khi file sẵn sàng.

### 15.9. CDN purge rồi nhưng browser chưa đổi ảnh logo

Logo có `public, max-age=31536000` với URL `/logo.png`, bị thay bytes mà URL không đổi. CDN purge, nhưng browser còn fresh private entry.

**Phân tích:** CDN purge không buộc browser local cache tải lại. Dùng URL versioning/content hashing như `/logo.a83c.png`, hoặc không phát immutable TTL dài cho URL có nội dung thay đổi.

### 15.10. Cache giảm TTFB nhưng file vẫn mất nhiều phút

CDN HIT file 500 MB; client TTFB 25 ms nhưng mạng di động download chậm.

**Phân tích:** Shared HIT bỏ origin RTT/egress, nhưng **không tránh client–CDN bytes**. Đo response size, throughput và total time; cân nhắc Range requests/resume đúng `206`/`Content-Range`/validator, thay vì chỉ tối ưu cache HIT.

## 16. Câu hỏi tự kiểm tra

### Câu 1. `private` có nghĩa response không được lưu ở bất kỳ cache nào?

**Sai.** Shared caches không được lưu response private, nhưng private cache như browser **có thể** lưu nếu còn đủ điều kiện. `no-store` mới chỉ thị HTTP caches không lưu.

### Câu 2. `public` nghĩa nội dung đã được kiểm chứng không chứa thông tin riêng tư?

**Sai.** Nó là cache directive về khả năng shared caching; người phát response phải bảo đảm đúng scope và authorization. Sai `public` có thể gây lộ dữ liệu.

### Câu 3. `max-age=30, s-maxage=300` có nghĩa CDN 30 giây và browser 300 giây?

**Sai.** `max-age` áp cho private cache; `s-maxage` điều chỉnh freshness của **shared cache**, khi áp dụng. Ví dụ trên thường là browser 30 giây, CDN 300 giây theo current age.

### Câu 4. `Cache-Control: no-cache` đồng nghĩa `no-store`?

**Sai.** `no-cache` cho phép lưu nhưng bắt buộc revalidate trước reuse; `no-store` không cho HTTP caches lưu.

### Câu 5. `private` đã đảm bảo browser xóa JSON tài khoản khi logout?

**Sai.** Browser cache, SPA state, service worker và bfcache có lifecycle riêng. Cần chính sách lưu dữ liệu và xử lý logout phù hợp.

### Câu 6. Một response có `Set-Cookie` thì mọi CDN chắc chắn không lưu?

**Sai.** HTTP không có quy tắc cấm chung tuyệt đối chỉ vì `Set-Cookie`. Vendor default có thể tránh cache; phải xem policy thực và bảo vệ nội dung theo user.

### Câu 7. Chỉ cần `Vary: Authorization` là có thể shared-cache mọi profile?

**Sai.** `Vary` hỗ trợ variant matching, không kiểm soát identity/authorization hoặc xử lý dữ liệu nhạy cảm theo mọi context.

### Câu 8. `Authorization` được HTTP caching xử lý như một request header bình thường?

**Không hoàn toàn.** Shared caching của những exchanges mang `Authorization` bị hạn chế đặc biệt, và cần những điều kiện/response directives thích hợp; không được tự mở caching theo URL.

### Câu 9. Browser local HIT và CDN shared HIT đều tránh request mạng?

**Sai.** Browser HIT có thể không có HTTP request mạng, còn CDN HIT vẫn trao đổi HTTP client–CDN nhưng thường bỏ origin hop.

### Câu 10. Nếu browser hết `max-age` nhưng CDN còn trong `s-maxage`, client phải gọi origin?

**Không nhất thiết.** CDN có thể trả fresh response hoặc xử lý conditional GET phù hợp mà không gọi origin.

### Câu 11. `304 Not Modified` chứa JSON representation mới?

**Sai.** `304` không có response content. Cache dùng stored body cũ sau validation thành công.

### Câu 12. `Age: 90` là request của client mất 90 ms?

**Sai.** `Age` tính bằng giây, thể hiện tuổi response theo ước lượng cache, không phải latency.

### Câu 13. Có thể bỏ query `?page=2` để tăng HIT?

**Không**, nếu query ảnh hưởng representation. Cache key thiếu biến thể gây trả sai dữ liệu.

### Câu 14. `HTTP/3` tự bảo đảm shared cache an toàn hơn HTTP/1.1?

**Không.** HTTP/3 khác transport/framing; cache eligibility, authorization, `private`/`public` vẫn là HTTP semantics và policy.

### Câu 15. Một request có HTTP `200` và TTFB nhanh chứng minh CDN HIT?

**Không.** Có thể origin nhanh, connection reuse, browser cache hay CDN HIT. Cần telemetry ở đúng tier.

### Câu 16. Tỷ lệ browser HIT 80% và CDN HIT 75% của phần còn lại khiến origin nhận 25% tổng lượt dùng?

**Sai với mô hình đó.** 20% tới CDN, 25% trong số đó MISS, nên origin nhận khoảng `0,20 × 0,25 = 0,05` tức **5%** tổng lượt, nếu bỏ qua các truy cập khác như revalidation/prefetch/retry.

### Câu 17. `no-store` thay thế TLS, authentication và authorization?

**Không.** Nó chỉ hướng dẫn HTTP caches không lưu response. Network, quyền và những storage khác phải được bảo vệ riêng.

### Câu 18. Purge CDN buộc browser xóa local fresh cache?

**Không.** Hai cache tier có lifecycle riêng. Immutable assets nên dùng content hash/versioned URL.

## 17. Checklist thiết kế private/shared caching

### 17.1. Trước khi phát response

1. **Đối tượng xem:** response public cho mọi users hay theo một identity/tenant/session?
2. **Độ nhạy:** dữ liệu nào không nên nằm trong browser HTTP cache? Cần `no-store` không?
3. **Cache tier:** browser/private, CDN/shared, service worker hay application data cache?
4. **Method/status:** GET/HEAD/response status có cache semantics phù hợp không?
5. **Directives:** `public`, `private`, `no-cache`, `no-store`, `max-age`, `s-maxage` chọn đúng?
6. **Credentials:** request có `Authorization`/`Cookie`; response có `Set-Cookie` hay dữ liệu riêng?
7. **Cache key/Vary:** method, URI/query, language, encoding, auth scope/tenant và custom CDN rules đã được đánh giá?
8. **Freshness:** bao lâu stale là chấp nhận được cho từng loại dữ liệu?
9. **Validators:** ETag/Last-Modified có thay đổi đúng khi representation thay đổi?
10. **Invalidation:** browser, CDN, các regions, versioned asset URLs, logout và write flows?
11. **Security tests:** user A/B, tenant A/B, logout, host/forwarded input và cache key conflicts?
12. **Observability:** local HIT vs shared HIT, bytes, TTFB, origin offload, stale revalidation và errors?

### 17.2. Khi điều tra shared cache có vẻ không hoạt động

Đọc response `Cache-Control`/`Vary`, request credentials và cache key rules. Kiểm tra `Set-Cookie` vendor defaults, TTL/current age, origin `ETag`, edge logs và `Cache-Status` nếu có. **Không tăng shared caching của dữ liệu riêng tư chỉ để chữa tỷ lệ MISS**.

### 17.3. Khi điều tra khả năng lộ dữ liệu

Ưu tiên dừng/restrict cached route và purge đúng scope, tìm stored response/key gây lộ, đối chiếu hai identities, xác minh auth/tenant boundary, quy tắc `Vary` và response `Cache-Control`. Sau khi sửa, tạo tests qua các user và variants thay vì chỉ thử một tài khoản.

## 18. Những điều phải nhớ

- **Private cache** dành cho một user/ngữ cảnh riêng; **shared cache** có thể dùng stored response phục vụ nhiều clients.
- **`private` cấm shared HTTP cache lưu nhưng có thể cho browser cache lưu**; `no-store` không cho HTTP cache lưu ở cả hai loại.
- **`no-cache` không phải no-store**: nó thường cho phép lưu nhưng yêu cầu validation trước reuse.
- **`public` chỉ phù hợp khi representation thật sự được phép dùng chung**, không phải khi backend muốn tăng hit ratio bất chấp dữ liệu theo user.
- **`max-age` và `s-maxage` phân tách freshness browser/shared cache**; tuổi của response phải xét `Age`/`Date`, không reset ở mỗi hop.
- **`Authorization`/`Cookie`/`Set-Cookie` cần chính sách rõ**; đừng giả định cache tự phân tách credentials hay chỉ một `Vary` là đủ bảo mật.
- **Browser HIT và CDN HIT tiết kiệm các chặng khác nhau**: browser có thể bỏ network request, CDN bỏ upstream origin request.
- **`Vary`/cache key và revalidation `ETag/304` giúp chọn và xác minh representation đúng**; `304` không chứa JSON body mới.
- **Purge CDN không có nghĩa mọi browser đã xóa cache**, và HTTP/2/3 không đổi private/shared semantics.
- **Tính đúng, ranh giới quyền và khả năng khôi phục dữ liệu phải được ưu tiên hơn hit ratio**.

Khi thiết kế một response, hãy trả lời lần lượt: **“Ai được phép dùng lại?”, “Cache nào được phép lưu?”, “Bao lâu được dùng mà chưa revalidate?”, “Request này có phù hợp representation đã lưu không?”**. Bốn câu hỏi đó là nền tảng để tận dụng cả private và shared HTTP cache **mà vẫn giảm độ trễ, giảm tải và giữ đúng ngữ nghĩa client–server**.
