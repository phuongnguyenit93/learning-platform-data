# Cache-Control: public, private và phạm vi được phép lưu

Một người dùng gọi `GET /v1/me` và nhận JSON chứa tên, email, tài khoản của chính họ. Nếu server trả `Cache-Control: public, max-age=300`, một **shared cache** (CDN hoặc reverse proxy) có thể được phép lưu response để phục vụ nhiều clients theo HTTP caching rules. Nhưng **được phép lưu theo giao thức không có nghĩa nội dung được phép chia sẻ về nghiệp vụ**. Nếu cấu hình cache key hoặc authorization sai, người khác có thể nhìn thấy thông tin của người dùng đầu tiên.

Với response:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json

{"displayName":"User A"}
```

browser/private HTTP cache **có thể** lưu response khi các điều kiện khác cho phép, còn shared cache **không được lưu toàn bộ response private**. Nếu server muốn ngăn cả browser HTTP cache lưu dữ liệu đó, chỉ thị phù hợp là `no-store`, không phải `private`.

Điểm trọng tâm: **`public` và `private` nói về phạm vi được phép lưu tại các loại HTTP cache; chúng không chứng minh dữ liệu thực sự công khai, không tự thực hiện authorization và không thay thế các điều kiện tái sử dụng response.**

Bài học thuộc chương **Bộ nhớ đệm** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và xử lý lỗi truyền tải đúng ngữ nghĩa client–server. Chủ đề trực tiếp: **“Cache-Control: public, private và phạm vi được phép lưu”**.

Sau bài này, bạn sẽ:

1. Phân biệt **private cache** (ví dụ browser HTTP cache) và **shared cache** (ví dụ CDN/reverse proxy).
2. Giải thích chính xác `Cache-Control: public` và `private` là **response directives**, ai được phép lưu và những giới hạn của chúng.
3. Biết khi nào chọn `no-store` hoặc `no-cache` thay vì `private`; phân biệt **store**, **reuse**, freshness và validation.
4. Hiểu hạn chế với request mang `Authorization`, các tình huống `Cookie`/`Set-Cookie`, dữ liệu theo user/tenant và logout.
5. Đọc đúng các tổ hợp `public`/`private` với `max-age`, `s-maxage`, `Vary`, `ETag` và `304`.
6. Phân tích qualified `private="field-name"` mà không nhầm với phạm vi private của response body.
7. Kiểm thử headers bằng `curl`, Java HttpServer và Browser DevTools; phân biệt **có thể được lưu** với **đã thực sự HIT**.
8. Thiết kế chính sách caching vừa giảm origin load vừa tránh rò rỉ dữ liệu.

## 1. HTTP cache được phân loại theo phạm vi người nhận

### 1.1. Private cache và shared cache

```mermaid
flowchart LR
    U1["User A / browser A"] --> B1["Private HTTP cache A"]
    U2["User B / browser B"] --> B2["Private HTTP cache B"]
    B1 --> C["CDN / shared HTTP cache"]
    B2 --> C
    C --> O["Origin HTTP server"]
    O --> D[("Business data")]
```

| Khái niệm | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Ví dụ | Browser disk/memory HTTP cache; private intermediary dành riêng một user | CDN edge, caching reverse proxy, forward proxy nhiều clients |
| Đối tượng phục vụ | Một người dùng/ngữ cảnh riêng theo mô hình cache | Có thể phục vụ **nhiều clients** |
| Response `Cache-Control: public` | Có thể lưu nếu các điều kiện khác thỏa | Có thể lưu nếu các điều kiện khác thỏa |
| Response `Cache-Control: private` | Có thể lưu nếu các điều kiện khác thỏa | **Không được lưu full response** dạng `private` thông thường |
| Response `Cache-Control: no-store` | Không được lưu trong HTTP cache | Không được lưu trong HTTP cache |
| Hậu quả nếu trả sai | User cũ thấy dữ liệu sau logout, stale local data | Dữ liệu user/tenant A bị phát cho B — **cross-user leak** |
| HIT có thể tiết kiệm | Browser bỏ request mạng tới CDN/origin | CDN bỏ upstream origin request; vẫn truyền response cho browser |

Phân biệt này dựa trên **ngữ nghĩa của cache**, không chỉ việc cache đang nằm ở đâu: một proxy có cache phục vụ duy nhất một user có thể có semantics khác một proxy dùng chung; browser HTTP cache trong cùng profile cũng không nên được coi là kho an toàn có phân quyền cho mọi người dùng luân phiên đăng nhập.

### 1.2. Ba quyết định độc lập

Với bất kỳ HTTP exchange nào, đừng hỏi mỗi “response có cache được không?”; hãy tách:

1. **Storage eligibility:** Cache này có được **lưu** request/response theo method, status, response/request directives, `Authorization` và những điều kiện khác không?
2. **Stored response selection:** Nếu có stored entry, nó có **matching** method + target URI + request headers được `Vary` chỉ định và cache partition thích hợp không?
3. **Reuse eligibility:** Entry đã chọn có **fresh** theo `Age`/`max-age`/`s-maxage` hoặc đã revalidate đúng chưa? Có directives buộc validation hay cấm reuse không?

```mermaid
flowchart TD
    A["Origin response mới"] --> B{"Cache này được STORE?"}
    B -- "Không" --> X["Forward response, không lưu ở cache này"]
    B -- "Có" --> S["Có thể lưu body + status + metadata"]
    S --> R["Request mới"]
    R --> M{"Method, URI, Vary, phạm vi matching?"}
    M -- "Không" --> MISS["MISS: cần upstream"]
    M -- "Có" --> F{"Fresh và không bị buộc validation?"}
    F -- "Có" --> HIT["Reuse stored response hợp lệ"]
    F -- "Không" --> V["Revalidate hoặc fetch mới"]
    V --> N{"Validation 304 đúng entry?"}
    N -- "Có" --> U["Cập nhật metadata, giữ stored body"]
    N -- "Không" --> T["Xử lý response upstream, xét lưu lại"]
```

**`public` và `private` chủ yếu ảnh hưởng bước 1 — loại cache nào được lưu response.** Chúng không tự bảo đảm bước 2 và 3. Một public response vẫn có thể sai ngôn ngữ, quá hạn hoặc phải revalidate.

### 1.3. HTTP caching khác connection reuse và application data caching

- HTTP/1.1 có persistent TCP connections; HTTP/2 multiplex nhiều streams trên TCP/TLS; HTTP/3 dùng QUIC/UDP. Chúng giúp giảm chi phí kết nối/truyền, **không sửa semantics của `public`/`private`**.
- `java.net.http.HttpClient` có thể reuse connection khi gọi nhiều GET nhưng không vì thế tự tạo HTTP response cache như browser.
- Redis hoặc in-process application cache nằm **sau HTTP handler**: dù HTTP response có `no-store`, ứng dụng vẫn có thể chủ động dùng Redis cho business data; hai lớp có phạm vi và rủi ro riêng.
- Service worker Cache API, SPA query cache, localStorage, browser back-forward cache cũng không đồng nhất với HTTP response cache do `Cache-Control` điều khiển.

Phân biệt cache tier giúp hiểu chính xác **ai giữ dữ liệu và ai được phép dùng lại**.

## 2. `Cache-Control: public` có nghĩa gì?

### 2.1. Cú pháp và hiệu lực

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42}]}
```

`public` là **response directive** thể hiện rằng một shared cache **có thể** lưu response, kể cả trong một số trường hợp response bình thường không được phép shared-cache, nếu **tất cả điều kiện khác của HTTP caching vẫn được đáp ứng**.

Đọc đúng:

- “Shared cache được **phép xét lưu** response này khi hợp lệ.”
- Không phải “CDN **bắt buộc** lưu” hoặc “mỗi request sau sẽ có HIT”.
- Không phải “server đã kiểm tra JSON không có PII”.
- Không phải “client nào cũng được **authorization** để đọc tài nguyên”.
- Không phải “response giữ nguyên mãi” — freshness/revalidation vẫn theo metadata.
- Không phải “HTTP cache có thể bỏ qua `no-store`, sai method, `Vary` hoặc authentication policy”.

### 2.2. `public` không cần xuất hiện trên mọi response public

HTTP cho phép caching đối với một số method/status combinations ngay cả khi response **không** có `public`, khi những điều kiện cacheability khác được đáp ứng. Vì vậy **không có `public` chưa chắc là không cacheable**.

Tuy nhiên, với static assets hoặc public GET APIs có freshness rõ ràng, `Cache-Control: public, max-age=...` diễn đạt ý định rõ ràng hơn và hữu ích với nhiều caches. Hãy xem `public` như **tín hiệu shared-cache eligibility**, không như một cờ “public data classification” của business.

### 2.3. Ví dụ public-safe: assets có content hash

```http
GET /assets/app.a71d2.js HTTP/1.1
Host: static.example.com

```

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
Vary: Accept-Encoding
ETag: "app-a71d2-gzip"

...JavaScript bytes...
```

Đây có thể là ứng viên tốt cho shared caching nếu:

- Asset **không chứa thông tin theo user/tenant**.
- URL **đổi khi bytes đổi**, thay vì ghi đè nội dung tại URL cũ.
- Variants theo `Accept-Encoding` được xử lý đúng (gzip/br/identity).
- CDN lưu theo đúng URI/`Vary` và TTL, không bỏ qua response policy.
- Các cơ chế access control khác không bị bypass qua cache.

`immutable` không tự tạo TTL; `max-age` mới đặt freshness lifetime tương ứng. Một CDN HIT vẫn gửi body xuống browser; browser local HIT mới có thể tránh request mạng.

### 2.4. Public API chưa chắc mọi trường đều giống nhau

Ví dụ `GET /catalog` có thể public về mặt **danh sách sản phẩm**, nhưng origin tùy theo `Accept-Language`, `Accept`, địa lý hoặc feature flag. Khi cache được phép lưu:

```http
Cache-Control: public, max-age=60, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
```

Shared cache phải chọn đúng variant; không chỉ nhìn URL và `public`. Với content theo tenant/experiment có tính nhạy cảm, đôi khi **không nên shared-cache** dù nó được truy cập bằng GET.

## 3. `Cache-Control: private` có nghĩa gì?

### 3.1. `private` không đồng nghĩa “cấm browser lưu”

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Content-Type: application/json

{"displayName":"User A"}
```

Với dạng **unqualified `private`** thông thường:

- **Shared cache:** không được lưu full private response để có thể reuse giữa clients.
- **Private cache:** **có thể** lưu nếu method/status, request directives, storage policy và điều kiện khác cho phép.
- **Freshness:** `max-age=60` có thể cho browser dùng stored response trong khoảng tuổi phù hợp nếu request matching.
- **Revalidation:** sau khi stale hoặc bị buộc validation, browser cần xét `ETag`/`Last-Modified`, `304` hoặc fetch mới.

**Không suy từ `private` rằng browser không lưu, không còn dữ liệu sau logout hoặc đã mã hóa data trên disk.**

### 3.2. `private` không phải user identity partition

Giả sử user A dùng browser profile, logout, user B đăng nhập trên **cùng browser profile**. Một response `private, max-age=600` có thể vẫn được browser HTTP cache lưu trong phạm vi profile/partition hiện có. Tùy URL, request headers, browser behavior và client app state, dữ liệu cũ có thể còn xuất hiện nếu không xử lý đúng.

Muốn an toàn cần xem:

1. Nội dung có nhạy cảm đến mức nên `no-store` không?
2. Logout có xóa **application state**, service worker caches và dữ liệu local theo session không?
3. API có luôn kiểm tra authentication/authorization khi có request mạng không?
4. Client có xử lý user switch, Back/Forward, offline và navigation history đúng không?
5. Response `Vary`/request context có tránh reuse nhầm trong private cache không?

`private` là **quy tắc không chia sẻ tại HTTP cache**, không phải cơ chế session revocation hay xóa toàn bộ dữ liệu của browser.

### 3.3. `private` không có nghĩa origin không được dùng Redis

Một controller có thể phát:

```http
Cache-Control: private, max-age=30
```

trong khi chính app lấy product/user data từ Redis. `private` không trực tiếp cấm Redis lưu **application objects**; các object đó phải được phân tách theo tenant/user và có authorization riêng. Một lỗi Redis key bỏ tenant ID vẫn có thể khiến user B nhận dữ liệu A **dù HTTP response mang `private` đúng**.

### 3.4. Qualified `private="field-name"`: một ngoại lệ chuyên biệt

HTTP còn có cú pháp qualified dạng:

```http
Cache-Control: private="Set-Cookie"
```

Ý định theo chuẩn là shared cache **không lưu những response header fields được liệt kê**, nhưng có thể lưu phần còn lại của response khi mọi điều kiện khác cho phép. Đây **không phải** cú pháp để nói “chỉ một field JSON là private” hoặc “chỉ body chứa PII là private”!

Cần phân biệt:

- Unqualified `private`: shared cache **không được lưu toàn response**.
- Qualified `private="Set-Cookie"`: có semantics loại trừ field được chỉ định, **nếu cache triển khai đúng quy tắc**, và chỉ khi phần còn lại thực sự được phép share.
- Caching implementations có mức hỗ trợ khác nhau cho qualified form. **Không dựa vào dạng này khi chưa kiểm chứng đầy đủ behavior của CDN/proxy**.
- Không dùng qualified `private` để giấu một thuộc tính nhạy cảm trong JSON body: **response body không phải response header field**, dữ liệu người dùng vẫn có thể bị chia sẻ.

Với phần lớn personalized APIs, lựa chọn rõ và an toàn hơn là **`private` cho toàn response** hoặc **`no-store`** theo yêu cầu nhạy cảm.

## 4. So sánh `public`, `private`, `no-store` và `no-cache`

Cùng xuất hiện trong `Cache-Control` nhưng bốn directives giải quyết **những câu hỏi khác nhau**:

| Response directive | Private HTTP cache | Shared HTTP cache | Có thể reuse ngay nếu đã lưu? |
| --- | --- | --- | --- |
| `public` | Có thể lưu khi đủ điều kiện | Có thể lưu khi đủ điều kiện | Chỉ nếu matching, fresh và không có ràng buộc validation |
| `private` | Có thể lưu khi đủ điều kiện | **Không được lưu full response** ở dạng unqualified | Private cache vẫn phải matching/fresh/validated |
| `no-store` | **Không được lưu response** theo semantics | **Không được lưu response** | Không có stored response hợp lệ để reuse |
| `no-cache` | Có thể lưu nếu đủ điều kiện | Có thể lưu nếu đủ điều kiện | **Không** trước successful validation |
| `public, max-age=60` | Có thể lưu, fresh theo tuổi ~60 giây | Có thể lưu, fresh theo tuổi ~60 giây | Có thể HIT trong freshness window |
| `private, no-cache` | Có thể lưu, phải validate trước reuse | Không được lưu full response | Có thể dùng body cũ sau `304` hợp lệ |
| `public, s-maxage=300` | Không dùng s-maxage làm private freshness lifetime | Shared freshness lifetime 300 giây | Còn phải xét tuổi, key và constraints khác |
| `no-store, public` | Không lưu | Không lưu | Directives mâu thuẫn; `public` không hợp thức hóa store |
| `private, s-maxage=300` | Có thể theo private policy/freshness khác | Unqualified `private` vẫn ngăn shared storage | Phát mâu thuẫn về mục đích, nên sửa policy |

Đây là mô tả **khả năng theo HTTP**, không bảo đảm mọi cache triển khai lưu response. Một CDN có thể từ chối lưu do quota, method/status, request credentials, `Vary`, cấu hình vendor hoặc response size, dù `public` xuất hiện.

### 4.1. `no-store`: không cho HTTP caches lưu

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accessToken":"<demo-only>"}
```

Theo semantics HTTP, `no-store` trong response **cấm cache lưu response**. Với thông tin nhạy cảm, đây là lựa chọn thường thích hợp hơn `private` vì `private` vẫn có thể cho browser lưu.

Nhưng `no-store` không có nghĩa:

- Dữ liệu **không thể xuất hiện** trong logs, server memory, crash report, screenshots, browser JavaScript state hoặc storage không thuộc HTTP cache.
- Response được mã hóa trên đường truyền; điều đó do HTTPS/TLS.
- Server đã kiểm tra authentication/authorization.
- Client không thể cố ý sao chép bytes sang nơi khác.
- Browser sẽ xóa mọi dữ liệu lịch sử từ những response đã nhận trước khi policy thay đổi.

**`no-store` là HTTP cache storage policy, không phải hệ thống bảo mật toàn diện.**

### 4.2. `no-cache`: được lưu, nhưng reuse phải validate

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v8"
Content-Type: application/json

{"displayName":"User A"}
```

Browser có thể lưu response/ETag, nhưng lần muốn dùng lại phải revalidate theo HTTP rules, ví dụ:

```http
GET /profile HTTP/1.1
Host: api.example.com
If-None-Match: "profile-v8"

```

Nếu validation hợp lệ và origin/upstream trả `304 Not Modified`, browser có thể dùng lại stored body, không cần tải lại JSON đầy đủ. **Shared cache vẫn không được lưu** vì `private`.

Nếu profile cực kỳ nhạy cảm và không nên nằm trong browser HTTP cache, **`no-cache` không đủ**: xem `no-store`.

### 4.3. `max-age`/`s-maxage` không biến dữ liệu thành public

```http
Cache-Control: private, max-age=30
```

Trong điều kiện phù hợp, browser có thể coi response fresh trong khoảng tuổi 30 giây; CDN không được lưu vì `private`.

```http
Cache-Control: public, max-age=30, s-maxage=300
```

Browser có thể coi response fresh khoảng 30 giây, shared cache khoảng 300 giây theo `current_age`. **Nhưng shared cache chỉ được store/reuse nếu dữ liệu thật sự phù hợp sử dụng chung**, method/status, auth constraints và cache-key/`Vary` cho phép.

### 4.4. `must-revalidate` là reuse constraint, không phải private

```http
Cache-Control: public, max-age=60, must-revalidate
```

Khi response stale, cache không được reuse nếu chưa successful validation theo rules. Nó **không** mang ý nghĩa “chỉ browser được lưu”; `must-revalidate` có các semantics riêng và còn liên quan đến xử lý shared caching trong trường hợp request có `Authorization` theo HTTP caching rules.

Đừng dùng `must-revalidate` thay `private` để chặn shared caching; cũng đừng dùng `private` thay `must-revalidate` để yêu cầu validation khi stale. Hai directives có trách nhiệm khác nhau.

### 4.5. Request `no-store` và response `no-store` khác chiều

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

Đây là **request directive** yêu cầu caches không lưu request/response tương ứng theo semantics của exchange đó. Nó **không tự buộc origin đổi response Cache-Control**, không phải thao tác purge toàn bộ stored entries và không tự xác định resource có private hay public.

Ngược lại:

```http
HTTP/1.1 200 OK
Cache-Control: no-store

...
```

là **response directive** ngăn HTTP caches lưu response. Khi điều tra lỗi cache, phải đọc **cả request lẫn response headers**.

## 5. `Authorization`: giới hạn đặc biệt với shared caching

### 5.1. Response của authenticated request không tự động public-safe

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

```

Giả sử server trả:

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json

{"user":"A","plan":"premium"}
```

Shared cache **không được lưu** full private response. Đây là một chính sách dễ hiểu cho resource được bảo vệ theo user.

HTTP caching cũng có **hạn chế đặc biệt** với response của request chứa `Authorization`: shared cache không được tùy tiện dùng stored response của exchange đó, trừ khi response có những directives cho phép shared caching theo các điều kiện HTTP liên quan.

Các directives có thể đóng vai trò cho phép trong những trường hợp được chuẩn quy định bao gồm **`public`**, **`s-maxage`** và **`must-revalidate`**. **Việc có một directive như vậy không xác minh thông tin trong body được chia sẻ an toàn.** Đó vẫn là trách nhiệm của application/security design.

### 5.2. Sai lầm: thêm `public` để chữa CDN MISS cho `/me`

Cấu hình nguy hiểm:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300

{"user":"A","email":"a@example.test"}
```

Nếu CDN chấp nhận storing và key chỉ phân biệt method + URI mà không bảo vệ auth/identity scope, request sau từ user B có thể nhận lại response của A. **Đây là rò rỉ dữ liệu giữa users, không phải lỗi hiệu năng nhỏ.**

Không sửa bằng cách nói “CDN chỉ giữ 10 giây thì an toàn”: **cross-user leak xảy ra ngay cả với TTL rất ngắn**.

### 5.3. Có khi nào request mang Authorization mà response được shared-cache?

Có thể, nếu resource thật sự là **công khai và dùng chung**, dù client gửi token vì SDK mặc định gắn header:

```http
GET /public/regions HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: application/json

{"regions":["north","south"]}
```

Một thiết kế shared caching **có thể** đúng nếu:

1. Representation **không phụ thuộc user, token, tenant, quyền riêng hoặc feature flags bí mật**.
2. Bất kỳ client nào được phép lấy resource đều nhận cùng response theo selected variants.
3. Cache configuration, key, `Vary`, credentials handling và invalidation đều tuân quy tắc.
4. Endpoint không chứa response headers personalized như session cookie cần bảo vệ.
5. Có tests với nhiều identities, authenticated/unauthenticated requests và kiểm tra shared cache thực.

Trong thực tế, **tách public resources khỏi authenticated personalized APIs** thường giúp caching dễ kiểm chứng và an toàn hơn.

### 5.4. Cần phân biệt không gửi Authorization với gửi token

Hai requests:

```http
GET /public/catalog HTTP/1.1
Host: api.example.com

```

và:

```http
GET /public/catalog HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-b

```

có thể được origin xử lý khác (giá thành viên, feature flag, catalog theo tenant). Nếu có, bạn **không thể coi chúng cùng public representation** mà bỏ qua khác biệt credentials.

`Vary: Authorization` có thể tham gia secondary matching của một response được phép lưu, nhưng **không thay thế** quy tắc shared caching với `Authorization`, access control hoặc việc quyết định có nên shared-cache nội dung theo user hay không.

### 5.5. User identity không phải một cache key đáng tin chỉ vì client gửi header

Không dựa vào client tự gửi `X-User-Id: A` hay `X-Tenant: 42` để cho phép share content giữa users. Nếu tenant/user thật sự ảnh hưởng representation và có chiến lược caching theo scope, danh tính phải được **xác thực ở trust boundary** trước khi dùng làm cache partition. Tuy vậy, đối với phần lớn dữ liệu cá nhân, **`private` hoặc `no-store`** đơn giản và an toàn hơn.

Không nên lưu raw bearer tokens hoặc session cookies vào cache keys có thể xuất hiện trong diagnostics/logs. Dùng identifiers đã xác thực và opaque/redacted theo security policy nếu một thiết kế chuyên biệt bắt buộc cần partitioning.

## 6. Cookie, Set-Cookie và nội dung theo session

### 6.1. Cookie có thể thay response nhưng không tự cấm caching

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Origin trả HTML chứa tên user A. Một CDN key theo URL nhưng bỏ qua Cookie có thể trả stored response của A cho client B nếu response bị public-cache sai.

**Không có một quy tắc HTTP tổng quát rằng mọi request có Cookie tự động bị cấm lưu trong mọi shared caches.** Một số browsers/CDNs/proxies có defaults riêng, nhưng không dựa vào chúng làm bảo đảm authorization. Với HTML/JSON theo session, phát **`private` hoặc `no-store` thích hợp** và kiểm tra edge policy.

### 6.2. `Set-Cookie` trong response không phải một `no-store` ngầm định

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Set-Cookie: experiment=demo; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html

<html>...</html>
```

Theo HTTP caching semantics, chỉ riêng sự hiện diện của `Set-Cookie` **không tạo lệnh cấm lưu phổ quát** giống `Cache-Control: no-store`. Một số CDN vendors mặc định tránh caching responses có `Set-Cookie` vì lý do an toàn; đó là **vendor policy**, không nên mặc định có mặt ở mọi triển khai.

Nếu response có session cookie gắn với một người dùng, **đừng cho shared cache vô tình phát lại field ấy cho người khác**. Cần đánh giá body, headers, cookie semantics, cache configuration và access control. Nhiều hệ thống nên tách public static shell khỏi response thiết lập session.

### 6.3. Vì sao `Vary: Cookie` không phải lời giải mặc định?

```http
Cache-Control: public, max-age=300
Vary: Cookie
```

Ở một trang theo session, cấu hình này có nhiều rủi ro:

- `Cookie` có thể chứa rất nhiều giá trị độc nhất, làm cache variants tăng mạnh.
- Cookie thay đổi thường xuyên gây MISS/eviction và có thể tạo cache key chứa dữ liệu nhạy cảm.
- Một số CDN custom key rules hoặc transformations không dùng `Vary` như team giả định.
- Server còn có thể phụ thuộc bearer token, tenant, authorization state hoặc data khác ngoài Cookie.
- Khi logout/revoke, stored personalized content vẫn có thể tồn tại trên shared storage.

**`Vary` chỉ giúp variant matching trong một cache đã được phép lưu response; nó không xác minh quyền người nhận.** Với trang cá nhân, ưu tiên `private`/`no-store` thay vì cố biến Cookie thành một khóa shared cache.

### 6.4. CORS, Origin và thông tin phiên

Nếu server phát `Access-Control-Allow-Origin` thay đổi theo request `Origin`, một response cacheable thường cần xét `Vary: Origin` để tránh dùng nhầm CORS headers cho websites khác nhau. Nhưng **CORS không phải authorization**: cho phép một browser origin đọc response không đồng nghĩa API đã kiểm tra người dùng được phép xem data.

Một resource chứa dữ liệu theo user vẫn phải có caching policy phù hợp dù đã xử lý CORS đúng. Đừng cho `Access-Control-Allow-Credentials` hoặc `Vary: Origin` làm lý do biến profile thành public.

## 7. `public`/`private` không bỏ qua các điều kiện lưu HTTP khác

Một cache không được chỉ kiểm tra xem response chứa chuỗi “public” hay “private” rồi quyết định tất cả. HTTP caching còn chịu **method**, **status**, request/response directives, thông tin xác thực, quyền của resource và khả năng triển khai của cache.

### 7.1. Request method

| Method | Cache cần hiểu |
| --- | --- |
| **GET** | Retrieval phổ biến nhất, response có thể store và reuse theo conditions |
| **HEAD** | Có semantics để dùng/cập nhật metadata stored GET trong điều kiện phù hợp; không gửi body của GET thành HEAD body |
| **POST** | Có quy tắc caching đặc biệt; **không mặc nhiên cache mọi POST như GET** chỉ vì response có `public` |
| **PUT/DELETE** | Unsafe methods thường gắn với invalidation semantics khi qua cache; không dùng cached GET body để giả thực thi mutation |
| **PATCH** | Update semantics; không coi `200` + `public` là lệnh shared-cache một mutation |
| Khác/extension method | Cache phải hiểu semantics; không giả định method tùy ý luôn cacheable |

Nếu user gửi `DELETE /orders/42`, shared cache không được lấy body cũ của `GET /orders/42` và coi DELETE đã hoàn tất. HTTP response caching không thay thế **idempotency key** của POST hoặc xử lý giao dịch phía server.

### 7.2. Response status

Một số status responses có caching semantics theo chuẩn, không chỉ `200 OK`:

| Status | Bài học liên quan `public`/`private` |
| --- | --- |
| `200 OK` | Có thể cache theo điều kiện, vẫn phải đúng quyền/representation |
| `203` / `204` | Có semantics caching khi phù hợp; `204` không có response content |
| `206 Partial Content` | Cache partial representations theo rules chặt; không ghép các ranges thuộc versions khác nhau |
| `301` / `308` | Redirect response có thể được lưu; cache cũ khiến clients tới `Location` cũ |
| `304 Not Modified` | Validation response **không có content**; update stored entry phù hợp, không phải JSON mới |
| `404 Not Found` | Có thể negative-cache; tài nguyên vừa tạo có thể vẫn nhận cached 404 |
| `401 Unauthorized` / `403 Forbidden` | Response/metadata có thể theo quyền user; không mặc nhiên public-safe |
| `5xx` | Error-handling, stale exceptions và caching policy cần xét riêng; không cho stale tùy tiện |

`1xx` informational responses như `100 Continue`/`103 Early Hints` **không phải final response representation** để lưu và reuse thay một `200` sau đó.

Một status được phép cache theo trường hợp của HTTP **không có nghĩa mọi response với status đó đều fresh hay public**.

### 7.3. Response `private` dù status vốn cacheable

```http
HTTP/1.1 404 Not Found
Cache-Control: private, max-age=30
Content-Type: application/problem+json

{"title":"Not found in your account"}
```

Nếu lỗi `404` chứa thông tin theo tài khoản, `private` ngăn shared HTTP caching full response, dù `404` có thể có heuristic/explicit caching semantics trong trường hợp khác. Browser có thể lưu nếu đủ điều kiện; user khác không được nhận lỗi của tài khoản A từ CDN.

### 7.4. Cache không nhất thiết giữ response dù `public`

Những lý do hợp lệ khiến `public` vẫn MISS/bypass:

- `no-store` trong request hoặc response.
- Method/status/response không đáp điều kiện caching khác.
- CDN không hỗ trợ cache response theo size, status, method hoặc policy riêng.
- `Set-Cookie`, Authorization hoặc query variations làm vendor cấu hình bypass (cần xác minh).
- Cache-key/`Vary` tạo nhiều variants, entry bị evict hoặc chưa warm.
- Người vận hành cố ý tắt cache route vì dữ liệu liên tục đổi hoặc rủi ro bảo mật.
- Request mới có `Cache-Control: no-cache` buộc validation trước reuse.

**“Cacheable” là đủ điều kiện được xem xét lưu, không phải chứng chỉ “đã được lưu và sẽ luôn HIT”.**

### 7.5. Không phát directives mâu thuẫn

Tránh:

```http
Cache-Control: public, private, max-age=600
```

Một thiết kế như vậy truyền hai ý định trái nhau về shared caching. Không dựa vào thứ tự hay giả định một vendor sẽ chọn đúng ý team. Dùng một chính sách rõ: public cho representation được phép dùng chung; private cho response chỉ dành cho private cache; no-store cho data không muốn nằm trong HTTP caches.

Tương tự:

```http
Cache-Control: public, no-store
```

`no-store` ngăn storing; `public` không được dùng để vượt qua lệnh cấm. Việc phát hai directives mâu thuẫn nên được coi là vấn đề cấu hình cần sửa.

## 8. Khi đã lưu, còn phải đúng cache key, freshness và validation

### 8.1. `Vary` không biến private response thành public

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language
Content-Language: vi

{"title":"Danh mục"}
```

Request `Accept-Language: en` không tự được dùng stored Vietnamese representation nếu `Vary` đòi phân biệt. **Shared cache được phép lưu** vẫn phải **chọn đúng variant**. Cũng vậy với `Vary: Accept-Encoding` để tránh trả gzip/br bytes cho client không chấp nhận content coding.

`Content-Encoding: gzip` mô tả body coding; HTTP/2 HPACK và HTTP/3 QPACK nén header blocks, **không thay thế `Vary: Accept-Encoding`**.

### 8.2. Primary identity gồm method và target URI

Hai requests:

```text
GET https://api.example.com/catalog?page=1
GET https://api.example.com/catalog?page=2
```

có thể trả dữ liệu khác; cache không được gộp theo path nếu query ảnh hưởng resource. Likewise, authority/host, scheme, port và method có thể quyết định identity. `#fragment` không đi vào HTTP request target theo cách app/server nhìn thấy.

Một CDN có thể tùy chỉnh cache keys để bỏ tracking params, nhưng **chỉ khi những params đó không ảnh hưởng body, status, redirects, authorization hoặc response metadata quan trọng**. Signed URLs cần đặc biệt thận trọng.

### 8.3. `max-age` và `s-maxage`: freshness hai cache tiers

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

- Browser/private cache dùng `max-age=60` theo freshness rules; với `Age: 90`, response **không fresh** tại browser khi nhận.
- Shared CDN cache dùng `s-maxage=300` khi áp dụng; response **có thể còn fresh** tại CDN.
- `Age` là **tuổi ước lượng tính bằng giây**, không phải 90 ms latency hoặc thời gian DB query.
- Cache downstream không reset tuổi về 0 chỉ vì vừa nhận response từ upstream.
- `Date`, `Age`, response/request timings và residence time tham gia tính `current_age`.

Một browser đã giữ stale body có thể gửi conditional request lên CDN, trong khi CDN đang còn fresh và có thể xử lý theo cached representation nếu điều kiện cho phép, **không phải lúc nào cũng cần hỏi origin**.

### 8.4. `private, max-age=60` không phải “chỉ lưu 60 giây trên disk”

Freshness lifetime khác **storage retention**. Browser có thể xóa entry sớm vì quota; cũng có thể còn giữ body sau khi stale để conditional validation. Vì thế:

- Entry còn trên disk **không bảo đảm được reuse ngay**.
- Entry đã stale **không bảo đảm đã bị xóa**.
- `private` chỉ quy định shared-cache storage restriction, không tự đặt TTL.
- `max-age` đặt freshness lifetime, không đặt lifetime của session/token.

### 8.5. `ETag`, `If-None-Match` và `304`

Một browser đã lưu private response:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v5"
Content-Type: application/json

{"displayName":"User A"}
```

Lần muốn dùng lại, browser có thể gửi:

```http
GET /profile HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a
If-None-Match: "profile-v5"

```

Nếu representation được chọn chưa đổi, origin có thể gửi:

```http
HTTP/1.1 304 Not Modified
ETag: "profile-v5"
Cache-Control: private, no-cache
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

`304` **không chứa response content**. Private cache phải có stored body matching để áp metadata validation rồi reuse. Nếu user/session thay đổi, client/cache không được áp ETag cũ của A để xác nhận representation của B mà không có lựa chọn/auth context đúng.

### 8.6. `private` không chống reused stale data

Nếu user A chỉnh profile nhưng browser còn fresh cached response `private, max-age=600`, người dùng có thể thấy tên cũ trong tối đa thời gian freshness phù hợp trừ khi client invalidates/revalidates.

Nếu business yêu cầu **read-your-writes**, thiết kế cần client state update, revalidation, invalidation, versioning hoặc no-store/no-cache theo hợp đồng. **`private` không có nghĩa “luôn mới nhất”.**

### 8.7. Shared HIT và browser HIT khác nhau

```mermaid
sequenceDiagram
    participant A as Browser A
    participant C as CDN shared cache
    participant O as Origin
    A->>C: GET public /catalog
    C->>O: Cache MISS → GET upstream
    O-->>C: 200 public + body
    C-->>A: 200 public + body
    Note over C: Stored response fresh
    A->>C: GET public /catalog (sau browser MISS)
    C-->>A: 200 cached body (shared HIT)
    Note over C,O: Không gọi origin trong lần thứ hai
    Note over A: Nếu browser local fresh HIT, có thể không tạo request mạng
```

Chỉ dựa vào status `200` không biết response từ origin hay cache. Cần DevTools (local HIT), CDN cache logs hoặc `Cache-Status`/vendor metadata khi triển khai.

## 9. Mẫu chính sách theo loại endpoint

Chọn chính sách bằng cách hỏi: **ai được phép xem representation, và được chấp nhận cũ bao lâu?** Đừng chọn header chỉ theo mục tiêu hit ratio.

### 9.1. Public static asset với URL bất biến

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
Vary: Accept-Encoding

/* ... CSS bytes ... */
```

Dùng cho tài nguyên public, có URL content-hashed như `/assets/main.6a39.css`. Khi bytes đổi, **đổi URL**. CDN purge không buộc browser local cache lập tức quên response còn fresh.

### 9.2. Public catalog có variants

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
Vary: Accept-Language, Accept-Encoding
ETag: "catalog-vi-v12"
Content-Type: application/json

{"title":"Danh mục"}
```

Có thể browser fresh ngắn và CDN fresh dài hơn. Nhưng origin/edge phải trả đúng language/content coding, revalidation phải đúng ETag variant, và giá thanh toán cuối cần được xác minh ở backend tại checkout.

### 9.3. Public HTML shell và private API

Một thiết kế thường hữu ích:

- `GET /assets/app.123.js`: `public`, content-hashed URL, TTL dài.
- `GET /index.html`: public nếu HTML shell **không nhúng thông tin theo user**; TTL/versioning theo rollout.
- `GET /api/me`: `private` hoặc `no-store` tùy độ nhạy và yêu cầu logout.
- `GET /api/orders`: thường `private/no-store`, không shared-cache khi không có kiến trúc an toàn chứng minh được.

Nếu server-side rendering chèn tên user hoặc tenant config vào HTML shell, **HTML đó không còn public-identical** chỉ vì path có tên `index.html`.

### 9.4. Profile ít nhạy cảm cho private caching

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=30
Content-Type: application/json
ETag: "profile-user-a-v2"

{"displayName":"Demo A"}
```

Browser có thể reuse response mới đủ tuổi, nhưng phải kiểm tra user switch/logout/client state. Tên ETag mang user chỉ minh họa; **không ghi PII hoặc token bí mật vào validators/logs**. Nếu dữ liệu nhạy hơn, `no-store` có thể phù hợp.

### 9.5. Profile cần revalidate mỗi lần

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "profile-v2"
Content-Type: application/json

{"displayName":"Demo A"}
```

Private cache có thể lưu body, nhưng phải revalidate trước reuse. Shared cache không được lưu full private response. Cần xử lý `304` đúng mà không parse body rỗng hoặc trộn identities.

### 9.6. Số dư, token, dữ liệu tài chính/nhạy cảm

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"105000","currency":"VND"}
```

Không cho HTTP caches lưu body. Vẫn cần HTTPS, authorization, logging hygiene, CSRF/cookie security theo ứng dụng và bảo vệ application data stores. **`no-store` không thay thế biện pháp bảo mật khác.**

### 9.7. Login/logout và responses thiết lập session

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Set-Cookie: session=<demo>; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json

{"authenticated":true}
```

Đây là chính sách tham khảo để tránh HTTP caches lưu response session-sensitive; cookie value chỉ placeholder. Trong hệ thống thật, server còn phải xử lý CSRF/session rotation/logout, cookie attributes và authentication security phù hợp.

### 9.8. Bảng quyết định nhanh

| Resource | Policy gợi ý | Browser/private | CDN/shared | Điều kiện đi kèm |
| --- | --- | --- | --- | --- |
| JS/CSS có hash trong URL | `public, max-age=31536000, immutable` | Có thể lưu | Có thể lưu | URL mới khi bytes thay |
| Public catalog | `public, max-age=30, s-maxage=300` | Có thể lưu | Có thể lưu | `Vary`/validators/giá hiển thị đúng |
| Public article thường đổi | `public, max-age=60, s-maxage=600` | Có thể lưu | Có thể lưu | Cần update/invalidation policy |
| Profile ít nhạy cảm | `private, max-age=30` | Có thể lưu | Không lưu full response | Logout/user switch/TTL phù hợp |
| Profile luôn phải validate | `private, no-cache` + ETag | Có thể lưu, validate | Không lưu full response | Conditional semantics đúng |
| Số dư/credential | `no-store` | Không lưu trong HTTP cache | Không lưu trong HTTP cache | Authentication/security độc lập |
| Login/session exchange | `no-store` | Không lưu | Không lưu | Tránh cookie/session leak |
| Personalized SSR HTML | `private` hoặc `no-store` | Tùy độ nhạy | Không lưu nếu private/no-store | Không coi suffix .html là public |
| Redirect public | Freshness có chủ đích | Có thể lưu | Có thể lưu | Đích/rollback an toàn |
| `404` theo account | `private/no-store` tùy dữ liệu | Tùy policy | Không lưu full private response | Tránh negative cache leak |

**Đây là mẫu lựa chọn**, không phải yêu cầu mọi API phải dùng đúng số TTL minh họa. Business tolerance, độ nhạy, quyền và architecture quyết định cuối cùng.

## 10. Khi chia sẻ sai: cache leak, poisoning và invalidation

### 10.1. Cross-user cache leak

Một shared CDN được cấu hình “cache mọi `200` theo URL”, không tôn trọng response `private`. User A gọi:

```text
GET /v1/me
Authorization: Bearer demo-a

→ 200 {"user":"A","email":"a@example.test"}
```

Sau đó user B gọi cùng URL. Nếu CDN trả stored body của A, đây là **rò rỉ dữ liệu giữa người dùng**, không phải chỉ “response chưa fresh”. Có thể xảy ra khi:

- Shared cache đã **lưu** response vốn không được phép lưu.
- Key/matching bỏ qua tenant/user context và authorization constraints.
- Origin phát `public` cho personalized response.
- CDN custom “cache everything” overrides quá rộng.
- Response HTML/JSON thực chất theo session nhưng team nhầm là static/public.

Hành động ưu tiên: **bypass/tắt cached route có rủi ro, purge theo scope có kiểm soát, điều tra keys và người dùng bị ảnh hưởng**, sửa response/cache policy và thêm tests đa identity. Không chờ TTL tự hết mới xử lý sự cố rõ ràng.

### 10.2. Cache poisoning do unkeyed input

Giả sử origin dùng `X-Forwarded-Host` do client tự gửi để tạo links trong HTML. CDN shared-cache page theo authority thật nhưng **không đưa input ấy vào key**. Một request có giá trị header không đáng tin có thể tạo body sai rồi được lưu cho những users khác.

Biện pháp:

1. Chỉ tin `Forwarded`/`X-Forwarded-*` từ trusted reverse proxies.
2. Validate `Host`/`:authority` và những fields ảnh hưởng response.
3. Đảm bảo shared cache key/`Vary` phân biệt inputs quan trọng hoặc **không cache** response chịu input không đáng tin.
4. Chuẩn hóa URL/path/query nhất quán giữa edge và app.
5. Có tests xem cùng key có thể sinh hai response khác nhau không.

`Cache-Control: public` không được dùng để bỏ qua những rủi ro ấy. Một response public body bị poisoning có thể phát cho rất nhiều clients.

### 10.3. Cache deception do phân loại URL sai

Một CDN rule cache tất cả URLs có đuôi `.css` hoặc `.png` như public static. Nhưng application route động có thể trả **dữ liệu cá nhân** ở URL trông giống static do rewrite hoặc path normalization.

**File extension không phải bằng chứng resource public.** Edge cần tuân scope route/response policy, không biến `private` thành public chỉ vì URL có suffix; kiểm tra encoded paths, rewrites và routing thực.

### 10.4. Cached `404` và redirect không nhạy cảm cũng có rủi ro correctness

- `404` được cache quá lâu có thể che tài nguyên vừa mới tạo.
- `301`/`308` được cache có thể tiếp tục redirect tới URL cũ sau khi đổi định tuyến.
- `206 Partial Content` bị ghép ranges sai ETag/version có thể tạo file hỏng.
- Public `200` cho catalog có giá cũ có thể ảnh hưởng quyết định mua hàng nếu business không kiểm tra lại ở checkout.

Đây là lỗi freshness/representation, **không nhất thiết cross-user leak**, nhưng vẫn phải có TTL/invalidation và validation phù hợp.

### 10.5. Purge CDN không buộc browser xóa private entries

Giả sử origin đổi từ `Cache-Control: private, max-age=600` sang `no-store`. Những browser đã lưu response **trước khi đổi policy** có thể vẫn còn stored copy; CDN purge không thể tự đi tới mọi browser xóa nó.

Cần kế hoạch bao gồm local application state, browser behavior, session logout và versioning. HTTP cache headers là chính sách cho exchanges và stored responses theo quy tắc, **không phải API xóa từ xa tuyệt đối**.

### 10.6. Shared cache vẫn có thể giảm tải hợp lệ mà không lưu dữ liệu riêng

Thiết kế thường tốt:

```text
GET /assets/app.8e3c.js     → public + immutable
GET /catalog?lang=vi       → public + Vary/TTL phù hợp
GET /api/me                → private hoặc no-store
GET /api/orders            → private hoặc no-store
POST /checkout             → xử lý nghiệp vụ, không thay bằng cached GET
```

Bằng cách caching **những response thật sự được phép dùng chung**, CDN giảm origin load mà không phải giữ token/user data. Nếu cần cache các phép tính theo user, cân nhắc application cache phía origin có key theo **authenticated identity** và access control đúng, thay vì cố shared-cache một HTTP response personalized.

## 11. Quan sát đúng: `public`/`private` là policy, không phải hit indicator

### 11.1. Những headers giúp chẩn đoán

| Tín hiệu | Điều có thể suy ra | Điều **không** chứng minh |
| --- | --- | --- |
| `Cache-Control: public` | Shared cache có thể lưu khi đủ điều kiện | CDN đã lưu hoặc data được public-authorized |
| `Cache-Control: private` | Shared cache không được lưu full response | Browser chắc chắn có local HIT |
| `Cache-Control: no-store` | HTTP caches không được lưu response | Logs/app memory không chứa dữ liệu |
| `Cache-Control: no-cache` | Revalidation cần trước reuse stored response | Không được lưu |
| `Age: 45` | Tuổi response ước lượng, giây | Server xử lý 45 ms hoặc HIT chắc chắn |
| `Date` | Metadata thời gian response | Body từ database mới nhất |
| `Vary` | Secondary matching theo request headers | User được phân quyền |
| `ETag` | Validator selected representation | TTL hoặc HIT |
| `304 Not Modified` | Conditional validation không có body | Cache tier downstream nhất thiết cũng trả 304 |
| `Cache-Status` | Một cache có thể báo hit/forward/TTL nếu triển khai | Mọi cache tiers đều phát trường này |
| `Via` | Dấu vết HTTP proxy forwarding khi có | Shared HIT chắc chắn |
| `X-Cache` / `CF-Cache-Status` | Vendor-specific diagnostics | Chuẩn chung với cùng nghĩa ở mọi vendor |
| Browser DevTools “memory/disk cache” | Local/private HTTP cache có thể đã serve response | CDN HIT trong chính lần không đi mạng |

**`Age` không phải request duration.** Khi một CDN đáp từ stored response, browser vẫn có RTT và download từ edge; chỉ ở fresh local browser HIT mới có thể không có HTTP network request.

### 11.2. Bảng tình huống thực tế

| Triệu chứng | Nguyên nhân có thể | Bước xác minh đầu |
| --- | --- | --- |
| CDN MISS liên tục dù response public | `Set-Cookie` vendor policy, key quá rộng, `Vary`, auth, no-store request, quota | CDN rule logs, request/response headers |
| CDN HIT với `/me` | Shared cache sai policy hoặc response được phát public không phù hợp | **Ưu tiên security:** tắt route, đối chiếu users |
| Browser vẫn thấy profile cũ sau logout | Private HTTP cache, SPA state, service worker hoặc bfcache | Test user switch, cache policy và client cleanup |
| Response có `private` nhưng edge dường như lưu | Vendor rule override, telemetry đo sai hop, app cache khác | Xem edge storage evidence và HTTP policy |
| Một user nhận sai language/encoding | `Vary`/cache key/transformations sai | Đối chiếu request headers và response Vary |
| `304` bị client parse JSON lỗi | Đọc body từ validation response | Dùng stored body đã phù hợp trước đó |
| CDN purge rồi browser vẫn hiện bản cũ | Browser fresh local entry hoặc app state | Kiểm tra DevTools nguồn response |
| HIT cao nhưng p99 xấu | Large-body MISS, stampede, client network | Phân nhóm latency theo HIT/MISS, bytes |
| Public article stale lâu | TTL/Expires/validator sai, purge chậm | `Age`/`Date`, origin direct vs edge |
| Private response bị ghi vào logs/analytics | `no-store` chỉ áp HTTP caches, logging vẫn bật | Audit logging, redaction, authorization |

### 11.3. Request HIT ratio và byte HIT ratio

Giả sử 10.000 requests dùng public asset:

- Browser private cache đáp 80% (**8.000 local HIT**, không tới CDN).
- Trong 2.000 requests tới CDN, shared cache HIT 75% (**1.500 edge HIT**).
- Còn khoảng 500 requests phải hỏi upstream trong mô hình đơn giản.

```text
Tổng lượt sử dụng public asset:       10.000
Browser local HIT:                     8.000
Requests tới CDN:                      2.000
CDN shared fresh HIT:                  1.500
Requests còn tới origin:                 500
Tỷ lệ origin requests / tổng ≈ 5%
```

Các số **giả định để học** và bỏ qua prefetch/revalidation/retries/request collapsing. Quan trọng: với `GET /api/me` phát `no-store`, **shared cache HIT bằng 0 là hành vi đúng**, không phải tỷ lệ cần nâng lên 75%.

Request hit ratio không nói rõ bytes offload: 900 icon 2 KB HIT nhưng 100 reports 20 MB MISS có thể khiến upstream egress vẫn rất cao. Nên đo **origin requests, origin bytes, response size và latency p50/p95/p99** theo cache tier.

### 11.4. Tách HTTP cache và TLS/QUIC route

Một CDN có thể kết nối browser bằng HTTP/3, nhưng tới origin qua HTTP/2 hoặc HTTP/1.1. Các cache directives có cùng semantics trong cả ba; `public` không thành “an toàn hơn” vì QUIC. **Connection reuse**/TLS session reuse giảm latency nhưng không làm stale response được phép dùng, cũng không biến `private` thành shared-cacheable.

### 11.5. Phân biệt `304` ở origin và `200` ở browser

```mermaid
sequenceDiagram
    participant B as Browser chưa lưu body
    participant E as CDN giữ stale public body
    participant O as Origin
    B->>E: GET /catalog
    E->>O: GET + If-None-Match: "catalog-v12"
    O-->>E: 304 Not Modified
    E->>E: Cập nhật metadata, giữ stored body
    E-->>B: 200 OK + cached JSON body
```

Không có mâu thuẫn khi origin log là `304` nhưng browser nhìn thấy `200`. Đây là **hai HTTP exchanges khác nhau**. Với response private, một shared cache tuân thủ **không được có full private body để thực hiện kiểu reuse tương tự**.

## 12. Thực hành curl và Browser DevTools

### 12.1. Đọc response Cache-Control

**Linux/macOS:**

```bash
# GET để xem response headers và body.
curl -i https://example.com/

# HEAD request thật, không phải GET ẩn body.
curl -I https://example.com/

# Đo status, version, time to first byte, total và bytes.
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`example.com` là domain dùng để minh họa, không bảo đảm có headers cache cụ thể. Muốn phân tích chính sách đúng chủ đề, dùng API/public asset được phép kiểm thử hoặc local Java lab ở mục tiếp theo.

**`curl -I` gửi HEAD**, do đó HEAD có thể có treatment khác GET; không lấy một response HEAD làm bằng chứng GET cache HIT.

### 12.2. Gửi request `no-cache` không phải lệnh purge

```bash
curl -i -H 'Cache-Control: no-cache' https://example.com/
```

Đây là **request directive**, yêu cầu cache không dùng stored response trước successful validation. Nó không buộc origin trả `Cache-Control: no-cache` trong response và không xóa mọi entries.

Để kiểm tra khả năng store/reuse, cần biết response `public/private/no-store`, matching key/`Vary` và trạng thái cache tier thực. Một request vẫn có thể được origin xử lý từ đầu nếu chưa có cached entry.

### 12.3. Gửi ETag thủ công không chứng minh curl có cache

Nếu endpoint trả ETag `"catalog-v12"`, client có thể thử:

```bash
curl -i -H 'If-None-Match: "catalog-v12"' \
  https://example.com/catalog
```

Server có thể trả `304` nếu selected representation chưa đổi. Nhưng `curl` thông thường **không tự lưu một persistent HTTP response cache giữa các lần gọi**. Tự gửi ETag chỉ thử protocol conditional request, không chứng minh browser/CDN HIT; `304` không có JSON body.

### 12.4. Quan sát private cache trong browser

1. Chọn asset public và một private endpoint **chỉ có dữ liệu giả lập**.
2. Mở DevTools → Network, bảo đảm **Disable cache** không bật khi muốn quan sát local cache bình thường.
3. Tải public asset lần đầu, ghi `Cache-Control`, `Age`, `ETag`, `Vary` và transfer bytes.
4. Tải lại khi còn fresh, xem “memory cache/disk cache” hoặc request mạng.
5. Quan sát CDN status qua `Cache-Status`/vendor headers nếu có, **chỉ đối với requests đã tới CDN**.
6. Với private endpoint, xác minh shared cache không có HIT/storage theo telemetry; đừng chỉ tin vào response header.
7. Thử logout, user A→B cùng browser profile và Back/Forward; xem browser/app/service worker state có dữ liệu cũ không.
8. Đối chiếu với origin logs để biết GET thực sự đã tới backend hay chưa.

Một bfcache snapshot hoặc SPA state không nhất thiết là HTTP response cache. Cần phân biệt chúng trước khi kết luận `private`/`no-store` có được tuân thủ.

### 12.5. Không thể làm response public bằng request header

```bash
curl -i -H 'Cache-Control: public, max-age=3600' \
  https://example.com/
```

Đây là header **ở request**, không phải response directive do origin phát; nó không buộc CDN coi body origin là public-cacheable. Client không thể tự định nghĩa response scope một cách có thẩm quyền bằng việc thêm một header vào request.

## 13. Lab Java: một origin, bốn chính sách lưu khác nhau

Lab chạy **HTTP origin server** trên `127.0.0.1:8096` bằng JDK 11+ `com.sun.net.httpserver.HttpServer`. Mục tiêu là tạo và quan sát những response headers thích hợp cho từng phạm vi cache. **Lab không tự cài đặt CDN, browser HTTP cache hay caching proxy**.

Các endpoints minh họa:

| Route | Policy | Điều muốn thấy |
| --- | --- | --- |
| `GET /public` | `public, max-age=30, s-maxage=120`, `Vary: Accept-Language`, ETag | Có thể lưu ở private/shared; phân biệt language |
| `GET /public-with-auth` | `public, max-age=30, s-maxage=120` | Body công khai, giống hệt bất kể demo token; **không** có dữ liệu user |
| `GET /profile` | `private, max-age=30`, `Vary: Authorization` | Private cache có thể lưu; shared cache không được lưu |
| `GET /profile-validate` | `private, no-cache`, ETag theo demo user | Private có thể lưu nhưng phải validate trước reuse |
| `GET /sensitive` | `no-store` | HTTP caches không được lưu |
| Unauthorized/unknown/method khác | `401`/`404`/`405` + `no-store` | Không tự cache error/login riêng tư |

**Cảnh báo:** `Bearer demo-a`/`demo-b` chỉ là **chuỗi thử nghiệm**, không phải authentication thật; server không có TLS, production authorization, session security, rate limits, input validation đầy đủ hay persistence. Chỉ chạy trên loopback. Không dùng dữ liệu người dùng thật hay deploy ra Internet.

### 13.1. Tạo `PublicPrivateCacheLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class PublicPrivateCacheLab {
    private static final AtomicInteger RECEIVED = new AtomicInteger();

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8096), 0);
        server.createContext("/", PublicPrivateCacheLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8096");
    }

    private static void handle(HttpExchange x) throws IOException {
        int number = RECEIVED.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Request-Count",
                Integer.toString(number));

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set("Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/public":
                    publicCatalog(x);
                    break;
                case "/public-with-auth":
                    x.getResponseHeaders().set(
                            "Cache-Control",
                            "public, max-age=30, s-maxage=120");
                    sendJson(x, 200,
                            "{\"category\":\"public-demo\",\"id\":42}");
                    break;
                case "/profile":
                    profile(x, false);
                    break;
                case "/profile-validate":
                    profile(x, true);
                    break;
                case "/sensitive":
                    sensitive(x);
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

    private static void publicCatalog(HttpExchange x)
            throws IOException {
        String acceptLanguage = x.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = acceptLanguage != null
                && acceptLanguage.toLowerCase(Locale.ROOT)
                        .startsWith("vi");

        String etag = vi ? "\"catalog-vi-v1\""
                         : "\"catalog-en-v1\"";
        x.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        x.getResponseHeaders().set("Vary", "Accept-Language");
        x.getResponseHeaders().set("ETag", etag);
        x.getResponseHeaders().set(
                "Content-Language", vi ? "vi" : "en");

        if (etag.equals(x.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            // Demo chỉ so một ETag, không phải full HTTP parser.
            x.sendResponseHeaders(304, -1);
            return;
        }

        String json = vi
                ? "{\"title\":\"Danh muc\",\"version\":1}"
                : "{\"title\":\"Catalog\",\"version\":1}";
        sendJson(x, 200, json);
    }

    private static void profile(HttpExchange x, boolean validate)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");
        String user;

        if ("Bearer demo-a".equals(token)) {
            user = "A";
        } else if ("Bearer demo-b".equals(token)) {
            user = "B";
        } else {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set("Vary", "Authorization");

        if (validate) {
            String etag = "\"profile-" + user + "-v1\"";
            x.getResponseHeaders().set(
                    "Cache-Control", "private, no-cache");
            x.getResponseHeaders().set("ETag", etag);

            if (etag.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                x.sendResponseHeaders(304, -1);
                return;
            }
        } else {
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=30");
        }

        sendJson(x, 200,
                "{\"user\":\"" + user + "\",\"profile\":\"demo\"}");
    }

    private static void sensitive(HttpExchange x)
            throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");

        if (!"Bearer demo-a".equals(token)
                && !"Bearer demo-b".equals(token)) {
            x.getResponseHeaders().set("Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set("Cache-Control", "no-store");
        sendJson(x, 200, "{\"balance\":\"demo-only\"}");
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

### 13.2. Biên dịch và khởi động

Lưu source vào một file `PublicPrivateCacheLab.java` trong **thư mục bài tập riêng của người học** rồi chạy:

```bash
javac PublicPrivateCacheLab.java
java PublicPrivateCacheLab
```

JDK 11+ cần có module `jdk.httpserver`; trong môi trường modular đặc thù có thể phải dùng `--add-modules jdk.httpserver` khi compile/run. Nếu port 8096 đã có process khác, đổi port trong source và các URL kiểm tra. Mở terminal thứ hai để chạy curl.

### 13.3. Ý nghĩa của `X-Lab-Origin-Request-Count`

Mỗi request **đến Java origin lab** đều tăng counter và response mang `X-Lab-Origin-Request-Count`.

- Nếu chạy curl trực tiếp hai lần, counter tăng vì cả hai requests đến origin; **không có HTTP response cache ở giữa**.
- Nếu đặt một caching proxy đúng trước route `/public`, proxy có thể trả stored response khi HIT; origin không nhận request thứ hai. Nhưng cached response có thể vẫn mang **counter value được lưu từ request đầu**, không tự tăng trên cache HIT.
- Counter là **header tự định nghĩa chỉ để quan sát**, không phải chuẩn HTTP cache diagnostic.
- Với `/profile`/`/sensitive`, shared cache tuân thủ không được store, nên không nên có shared cache HIT.
- Không dùng counter làm chứng minh độc lập của bảo mật; cần xem actual proxy configuration, cache status/logs và auth behavior.

### 13.4. Giới hạn protocol và production của code

- Token demo chỉ được so bằng chuỗi; **không phải cơ chế auth production**.
- `/public-with-auth` trả body public **giống nhau dù có token**, nhằm minh họa rằng quyết định data publicity và HTTP authorization constraints là hai lớp riêng. Không sao chép mẫu này cho endpoints thật nếu chúng có output theo user.
- `If-None-Match` chỉ so **một strong ETag string chính xác**. Production phải xử lý weak comparisons, ETag lists, wildcard `*`, conditional priority và các method khác theo HTTP.
- `Vary: Authorization` ở private endpoints minh họa variant matching trong những cache có quyền lưu; **không biến profile thành shared-cacheable**.
- `Date` có thể được HTTP server/framework cấp; không dùng một timestamp tùy ý thay cache age algorithm.
- `304` dùng no-content path, không viết JSON body.
- Body `Content-Length` được xác định bằng số **bytes UTF-8**, không phải số ký tự.
- Không có caching proxy, disk storage, key lookup, invalidation, freshness calculation hoặc production hardening trong chương trình.
- `Executors.newCachedThreadPool()` chỉ dùng lab đơn giản, không phải resource-control phù hợp mọi server production.

## 14. Thực hành trên lab: phân biệt public, private và no-store

### 14.1. Public GET theo ngôn ngữ

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8096/public

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8096/public
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8096/public"
curl.exe -i -H "Accept-Language: en" "http://127.0.0.1:8096/public"
```

Kỳ vọng hai response `200` có:

```http
Cache-Control: public, max-age=30, s-maxage=120
Vary: Accept-Language
```

Body và `ETag` khác giữa vi/en. Một caching proxy được đặt trước origin **có thể** lưu cả hai variants khi đủ điều kiện, nhưng không được dùng body vi để trả request en chỉ vì URI giống nhau.

### 14.2. Public body với request mang Authorization

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/public-with-auth

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/public-with-auth
```

Body của endpoint demo này **giống nhau theo thiết kế**, không chứa dữ liệu của người dùng. Response có `Cache-Control: public, max-age=30, s-maxage=120`.

**Cách hiểu đúng:** HTTP có điều kiện cho shared caching của exchanges chứa `Authorization` khi response directives cho phép. Trong production phải chứng minh representation **thật sự dùng chung được**; một số CDN defaults vẫn có thể bypass requests mang Authorization. Lab không có CDN nên **hai lệnh vẫn tới origin handler**.

**Không được suy:** “Có `Authorization` thì cứ thêm `public` là cache mọi API an toàn.”

### 14.3. Profile A và B là private

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/profile

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/profile

curl -i http://127.0.0.1:8096/profile
```

Kết quả dự kiến:

| Request | Status | Cache-Control | Body |
| --- | --- | --- | --- |
| Bearer demo-a | `200` | `private, max-age=30` | JSON user A |
| Bearer demo-b | `200` | `private, max-age=30` | JSON user B |
| Không bearer | `401` | `no-store` | Error JSON |

Hai GET đầu **cùng URI nhưng khác identity**. `private` ngăn shared cache lưu full response, còn browser phải quản lý local cache state theo user. Nếu shared proxy trả body A cho B, đó là **lỗi nghiêm trọng**.

### 14.4. `private, no-cache` và `304`

```bash
# Response đầu tiên 200, ETag theo user A.
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/profile-validate

# Tự gửi validator A: nhận 304 no-content trong lab.
curl -i -H 'Authorization: Bearer demo-a' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8096/profile-validate

# Dùng ETag A với user B: selected representation khác.
curl -i -H 'Authorization: Bearer demo-b' \
  -H 'If-None-Match: "profile-A-v1"' \
  http://127.0.0.1:8096/profile-validate
```

Kỳ vọng:

- Đầu tiên: `200`, `Cache-Control: private, no-cache` và `ETag: "profile-A-v1"`.
- A và matching ETag: `304` không có content.
- B với ETag của A: `200` với body B và `ETag: "profile-B-v1"` trong parser đơn giản của lab.

**`304` không chứa JSON**; một private cache thực cần **body A đã lưu phù hợp** để kết hợp với validation result. Không dùng body A để trả người dùng B.

### 14.5. Endpoint `no-store`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8096/sensitive

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8096/sensitive
```

Response có `Cache-Control: no-store`. Dù lab trả chuỗi “demo-only” không có số dư thật, ý nghĩa policy là **HTTP caches không được lưu response**. `no-store` không tự xóa data nếu ứng dụng cố tình ghi vào logs hoặc JavaScript state.

### 14.6. PowerShell cho các bài theo user

```powershell
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8096/profile"
curl.exe -i -H "Authorization: Bearer demo-b" "http://127.0.0.1:8096/profile"
curl.exe -i -H "Authorization: Bearer demo-a" -H 'If-None-Match: "profile-A-v1"' "http://127.0.0.1:8096/profile-validate"
curl.exe -i -H "Authorization: Bearer demo-a" "http://127.0.0.1:8096/sensitive"
```

Chỉ dùng những demo tokens trong source, không thay bằng token thật khi ghi hình hoặc chia sẻ terminal output.

### 14.7. Request no-cache/no-store không sửa origin policy

```bash
# Request directive yêu cầu validation trước reuse stored response.
curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8096/public

# Request directive không cho cache lưu exchange này.
curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8096/public
```

**Java origin không phải cache**, nên vẫn trả response `public, max-age=30, s-maxage=120`. Request directives không tự buộc origin sửa response headers. Cache trung gian mới là nơi áp các yêu cầu lookup/store/reuse theo rules.

### 14.8. Origin request counter và HIT

```bash
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8096/public
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8096/public
```

`X-Lab-Origin-Request-Count` tăng vì **origin nhận hai requests**. Không có cache HIT ở giữa.

Muốn kiểm chứng shared HIT thật, đặt caching proxy staging được phép thử trước lab, tôn trọng origin directives, rồi quan sát:

1. Public GET lần đầu có thể MISS và đến origin.
2. Public GET sau cùng variant, khi cache fresh, có thể HIT và **không tăng origin counter**.
3. Private/no-store endpoints **không có shared storage/HIT**.
4. Token A/B và language vi/en không gây nhầm body.
5. Revalidation/conditional request được xử lý đúng.
6. Origin logs và proxy cache telemetry xác nhận, không chỉ nhìn response body.

Một proxy có thể replay cả `X-Lab-Origin-Request-Count` từ stored response, nên **counter không đổi chỉ là manh mối, không phải chứng cứ đầy đủ**. Đối chiếu với actual cache logs.

## 15. Java HttpClient: kết nối được tái sử dụng không có nghĩa response được cache

JDK `java.net.http.HttpClient` có thể reuse connections, nhưng việc gọi `send(...)` **không tự tạo một HTTP response cache persistent như browser**. Để chứng minh bốn routes phát chính sách khác nhau, dùng chương trình sau.

Tạo file `PublicPrivateClient.java` trong thư mục thực hành của người học:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class PublicPrivateClient {
    private static final String BASE = "http://127.0.0.1:8096";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        fetch(client, "/public", null);
        fetch(client, "/profile", "Bearer demo-a");
        fetch(client, "/profile", "Bearer demo-b");
        fetch(client, "/sensitive", "Bearer demo-a");
    }

    private static void fetch(
            HttpClient client, String path, String demoToken)
            throws Exception {
        HttpRequest.Builder builder = HttpRequest.newBuilder(
                URI.create(BASE + path))
                .timeout(Duration.ofSeconds(5))
                .GET();

        if (demoToken != null) {
            builder.header("Authorization", demoToken);
        }

        HttpResponse<String> response = client.send(
                builder.build(), HttpResponse.BodyHandlers.ofString());

        System.out.println("URI: " + path);
        System.out.println("Status: " + response.statusCode());
        System.out.println("Cache-Control: " +
                response.headers().firstValue("Cache-Control")
                        .orElse("(absent)"));
        System.out.println("Vary: " +
                response.headers().firstValue("Vary")
                        .orElse("(absent)"));
        System.out.println("Origin counter: " +
                response.headers()
                        .firstValue("X-Lab-Origin-Request-Count")
                        .orElse("(absent)"));
        System.out.println("Body: " + response.body());
        System.out.println("---");
    }
}
```

Chạy sau khi đã khởi động `PublicPrivateCacheLab`:

```bash
javac PublicPrivateClient.java
java PublicPrivateClient
```

Các requests đi đến **origin Java server**; trong lab không có shared/private HTTP cache được implement. Kết nối có thể được reuse, nhưng đó chỉ là transport optimization.

**Không log token/body như demo với dữ liệu thật.** Bài chỉ dùng fake credentials và fake JSON.

Một HTTP cache production còn cần store eligibility, method/URI/`Vary` matching, freshness, `Date`/`Age`, `ETag`/`304`, `Authorization`, `Range`/`206`, private/shared scope, eviction, concurrency và an toàn dữ liệu. Đừng dùng `Map<URI, String>` đơn giản làm một cache chung cho nhiều users.

## 16. Case study: sai phạm vi lưu gây hậu quả gì?

### 16.1. CDN HIT với `GET /v1/me`

Shared cache có rule cache-everything và trả dữ liệu user A cho B.

**Phân tích:** Không phải cache performance win. Đây là lỗi storage/reuse eligibility và authentication boundary. Ngừng shared caching route, purge, điều tra ảnh hưởng, sửa response `private/no-store` và CDN rules; test hai users.

### 16.2. Server phát `private` nhưng browser vẫn lưu profile

Một GET `/profile` trả `Cache-Control: private, max-age=300` và browser hiển thị “from disk cache” sau khi dùng lại.

**Phân tích:** Hợp lý khi các điều kiện khác thỏa. `private` **không cấm private HTTP cache lưu**, chỉ ngăn shared cache lưu full response. Nếu dữ liệu quá nhạy cảm để lưu trên máy, cần cân nhắc `no-store`.

### 16.3. Profile vẫn xuất hiện sau logout

User A logout, B dùng cùng browser profile; UI còn hiển thị dữ liệu cũ.

**Phân tích:** Có thể từ browser HTTP cache, SPA state, service worker hoặc bfcache. `private` không cam kết dọn sạch khi logout. Test identity transitions và thiết kế cleanup/no-store phù hợp.

### 16.4. Response có `Set-Cookie` nhưng CDN lại HIT

Một public landing page có `Set-Cookie: experiment=...`. CDN configuration cho phép storing.

**Phân tích:** HTTP không có quy tắc tổng quát cấm caching chỉ vì `Set-Cookie`; vendor defaults có thể khác. Phải kiểm tra cookie có tạo session/personalization hoặc bị phát lại cho user khác không. Nếu nhạy cảm, không shared-cache response đó.

### 16.5. CDN MISS với public asset có `public`

Origin phát `public, max-age=3600`, nhưng CDN vẫn báo MISS cho mọi request.

**Phân tích:** Kiểm tra storage eligibility, `Vary`/cache-key cardinality, `Set-Cookie` vendor bypass, Authorization, TTL, status/size, capacity, request directives và edge logs. `public` không buộc cache phải lưu.

### 16.6. `Vary: Authorization` được xem là cách bảo mật profile

Team phát `Cache-Control: public, Vary: Authorization` cho `/account` chứa số dư.

**Phân tích:** `Vary` là secondary matching, **không phải authorization**. Shared caching data nhạy cảm cần isolation end-to-end được chứng minh; mặc định `private/no-store` tốt hơn. Không dùng raw token làm key/log mà không kiểm soát.

### 16.7. Public status page biến thành personalized sau deploy

Ban đầu `/status` luôn trả cùng nội dung public và được CDN lưu 10 phút. Release mới chèn tên tenant/feature flag theo request.

**Phân tích:** Representation contract đổi nhưng cache rule cũ vẫn shared. Cần review data classification, key/`Vary`/auth, purge và rollout tests trước khi cho response tiếp tục public-cacheable.

### 16.8. Dữ liệu nội bộ ở Redis bị lộ dù HTTP `private` đúng

CDN không cache profile, nhưng application dùng Redis key `profile:42` thiếu tenant ID; tenant khác cũng có user ID 42.

**Phân tích:** `private` chỉ kiểm soát HTTP response caches, không sửa app caching bug. Redis phải key theo authenticated tenant/scope và kiểm tra quyền.

### 16.9. Qualified `private="Set-Cookie"` bị hiểu là chặn body

Origin phát qualified `private` cho page có JSON user info; team tưởng shared cache không lưu phần body private.

**Phân tích:** Qualified form nói về **header fields được liệt kê**, không tự redaction JSON body. Shared cache có thể lưu remainder nếu đủ điều kiện. Không dùng cho personalized body; dùng unqualified `private` hoặc `no-store`.

### 16.10. Origin phát `public, no-store`

Một response mang cả hai directives.

**Phân tích:** `no-store` cấm lưu; `public` không làm vô hiệu lệnh đó. Policy là tín hiệu mâu thuẫn nên sửa để không gây hiểu nhầm giữa teams/caches.

### 16.11. Cached `404` lộ việc resource theo account tồn tại hay không

Một `404` của `/account/reports/42` khác theo user, nhưng proxy shared-cache như một 404 public.

**Phân tích:** Negative responses vẫn có thể nhạy cảm hoặc thuộc authorization boundary. Đặt `private/no-store` thích hợp; đánh giá cả status/error bodies, không chỉ `200`.

### 16.12. Browser nhận bản catalog tiếng Việt dù yêu cầu tiếng Anh

CDN lưu public catalog nhưng bỏ `Vary: Accept-Language`.

**Phân tích:** Storage có thể hợp lệ nhưng **selection/reuse sai variant**. Sửa `Vary`/cache key, purge variants sai và kiểm tra content negotiation của origin.

### 16.13. User có `Age: 90` và browser `max-age=60`

CDN shared entry fresh theo `s-maxage=300`, nhưng browser nhận response đã có tuổi 90 giây.

**Phân tích:** Browser không reset TTL 60 giây khi vừa nhận từ CDN. Freshness là quyền reuse ở từng cache tier, không phải một con số “mới kể từ lúc tải”.

### 16.14. CDN purge rồi browser vẫn thấy asset cũ

Asset có `public, max-age=31536000, immutable` dưới URL không đổi dù bytes đã thay.

**Phân tích:** CDN purge không làm browser local fresh entry tự biến mất. Dùng content-hashed URLs và đổi references khi deploy.

### 16.15. Origin gửi `304` nhưng browser thấy `200`

CDN đã lưu public body, revalidate với origin và nhận `304`; browser chưa có body nên CDN trả `200` kèm body cũ.

**Phân tích:** Hai HTTP exchanges khác nhau, không mâu thuẫn. `304` không chứa JSON content mới; cache phải cập nhật metadata theo rules rồi dùng stored representation phù hợp.

### 16.16. User tưởng HTTP/3 tự bảo vệ shared cache

Client dùng QUIC/HTTP/3 và HTTPS, CDN có response `public` chứa user data.

**Phân tích:** TLS/QUIC bảo vệ transport, **không ngăn cache chọn sai user response**. `public/private/no-store` vẫn có cùng semantics trong HTTP/1.1, HTTP/2, HTTP/3.

### 16.17. Shared cache `public` làm stale redirect

Origin `308 Location: /new` có TTL dài; sau rollback cần quay lại `/old` nhưng CDN còn stored redirect.

**Phân tích:** Redirect responses có caching semantics, và follow tạo request mới tới URL đích. Cần TTL/purge/rollback policy, không coi `public` là quyền reuse mãi.

### 16.18. CDN HIT file lớn nhưng user vẫn tải chậm

Shared cache HIT file 500 MB, TTFB tốt, nhưng client connection rất chậm.

**Phân tích:** CDN giảm origin hop/bytes upstream, không tránh download từ edge. Đo TTFB/total time/bytes; hỗ trợ Range/`206` đúng semantics khi phù hợp.

### 16.19. User B nhìn thấy tên A sau khi app không đổi HTTP cache

SPA lưu thông tin user A trong global state sau logout; API `no-store` vẫn đúng.

**Phân tích:** Không mặc định kết luận HTTP cache sai; kiểm tra client state và service worker. `no-store` không tự clear ứng dụng JavaScript trong RAM.

### 16.20. Shared cache policy thay đổi nhưng old entries vẫn tồn tại

CDN có stored public response trước khi backend đổi thành private/no-store. Chỉ sửa response header ở origin nhưng không purge/hủy các entries cũ.

**Phân tích:** Cache có thể tiếp tục dùng **stored response theo metadata cũ** khi fresh, cho đến khi nó revalidate/fetch mới hoặc được purge. Với policy chuyển từ public sang private vì phát hiện dữ liệu nhạy cảm, cần **bypass/purge khẩn cấp** theo runbook, không chỉ sửa header ở origin.

## 17. Câu hỏi tự kiểm tra

### Câu 1. `Cache-Control: public` có nghĩa mọi người đã được cấp quyền đọc dữ liệu?

**Không.** Nó là response directive về khả năng shared caching theo điều kiện, không phải authorization hoặc data classification. Server phải đảm bảo body và headers thật sự phù hợp dùng chung.

### Câu 2. `Cache-Control: private` có cấm browser lưu response không?

**Không.** Private HTTP cache có thể lưu khi đủ điều kiện. Unqualified `private` ngăn **shared cache** lưu full response.

### Câu 3. Muốn không lưu thông tin nhạy cảm vào cả browser HTTP cache lẫn CDN thì chọn gì?

Thường chọn **`Cache-Control: no-store`**. Vẫn cần TLS/auth, logging hygiene và bảo vệ các storage khác.

### Câu 4. `no-cache` có đồng nghĩa `no-store`?

**Không.** `no-cache` có thể cho store nhưng phải successful validation trước reuse; `no-store` cấm HTTP cache lưu response.

### Câu 5. Có `public` là CDN bắt buộc phải có HIT?

**Không.** Method/status, `Authorization`, cache key, `Vary`, storage quota, vendor policies và freshness vẫn ảnh hưởng. Cache cũng có thể chọn không lưu.

### Câu 6. Response `private, max-age=60` thì CDN có được lưu không?

**Không được lưu full private response** ở dạng unqualified `private`. Browser có thể xét freshness 60 giây nếu response cacheable ở private tier.

### Câu 7. `Vary: Cookie` là cơ chế authorization cho shared cache?

**Không.** `Vary` hỗ trợ variant matching trong những caches được phép lưu, không xác minh identity hay access control.

### Câu 8. Request có `Authorization`, response có `public`: shared caching luôn an toàn?

**Không.** HTTP có quy tắc đặc biệt cho authorized requests và một số response directives cho phép caching, nhưng application phải chứng minh body thật sự có thể dùng chung. Không áp cho profile/balance cá nhân một cách máy móc.

### Câu 9. `s-maxage` có thể liên quan shared caching của response mang Authorization?

**Có**, trong những điều kiện được HTTP quy định. Đây là lý do không vô ý gắn `s-maxage` cho personalized response chỉ để tăng edge HIT.

### Câu 10. Response có `Set-Cookie` thì mọi CDN chuẩn tuyệt đối không cache?

**Không có quy tắc HTTP chung cấm toàn bộ chỉ vì `Set-Cookie`.** Vendor defaults có thể tránh caching. Phải phát explicit policy và kiểm tra session safety.

### Câu 11. Unqualified `private` khác `private="Set-Cookie"` thế nào?

Unqualified `private` ngăn shared cache lưu full response. Qualified form điều chỉnh việc lưu **những response header fields cụ thể** trong các cache triển khai đúng semantics; **không che dữ liệu riêng trong JSON body**.

### Câu 12. `private` có xóa HTTP cache cũ khi user logout?

**Không.** Browser local cache và application state cần được quản lý theo session/user; private directive không phải remote delete command.

### Câu 13. `Cache-Control: no-store` bảo đảm không còn secrets trong logs?

**Không.** HTTP cache policy không tự kiểm soát application logs, memory, backups hoặc analytics.

### Câu 14. `public, max-age=60, s-maxage=300` cho browser và CDN thời gian fresh khác nhau?

**Có thể.** Browser/private cache dùng `max-age=60`; shared cache dùng `s-maxage=300` trong điều kiện phù hợp, dựa trên `current_age`.

### Câu 15. Một entry public còn fresh nhưng `Vary: Accept-Language` không matching thì dùng được không?

**Không.** Freshness không khiến bản tiếng Việt trở thành representation phù hợp request tiếng Anh.

### Câu 16. `304 Not Modified` chứa full JSON body?

**Không.** `304` là validation response không có content; cache cần body đã lưu đúng validator/request context.

### Câu 17. Origin trả `304` mà browser nhận `200` có nhất thiết lỗi?

**Không.** CDN có thể revalidate upstream, giữ stored body rồi trả `200` với content downstream. Hai HTTP exchanges khác nhau.

### Câu 18. Public cached response có thể là `404` hoặc redirect không?

**Có thể** theo HTTP caching rules. `404` có thể negative-cache và `301/308` có thể tạo stale redirect; cần TTL/invalidation đúng.

### Câu 19. Đặt TTL 10 giây cho personalized public response có loại bỏ cross-user leak?

**Không.** Nếu shared cache phát dữ liệu user A cho B, sự cố xảy ra ngay cả trong 10 giây. Phải bảo vệ storage scope, auth và cache key.

### Câu 20. Một HTTP/3 connection mới có thay đổi nghĩa `private`?

**Không.** HTTP/1.1, HTTP/2 và HTTP/3 khác framing/transport, nhưng cache directives có cùng semantics HTTP.

### Câu 21. Cache HIT trên CDN có nghĩa browser không sử dụng mạng?

**Không.** Browser vẫn nhận response từ CDN qua network; browser local HIT mới có thể tránh request mạng cho tài nguyên đó.

### Câu 22. `Age: 90` nghĩa origin xử lý 90 ms?

**Không.** `Age` tính bằng giây, mô tả tuổi ước lượng response theo cache, không phải latency.

### Câu 23. Response `public, no-store` có thể được cache vì public đứng trước?

**Không.** `no-store` cấm lưu; thứ tự không biến response thành cacheable. Nên sửa cấu hình mâu thuẫn.

### Câu 24. Cache thật sự không lưu profile có thể vẫn có dữ liệu stale từ Redis?

**Có.** HTTP caching và application data caching khác nhau. Redis cần partition theo authenticated scope và invalidation riêng.

## 18. Checklist thiết kế, kiểm tra và ứng phó

### 18.1. Trước khi phát `public`

1. **Data classification:** Body và response headers có thật sự như nhau giữa users/tenants không?
2. **Credentials:** Request có `Authorization`/`Cookie`; origin có thay đổi response theo chúng không?
3. **Session:** Response có `Set-Cookie` hoặc thông tin thiết lập phiên không?
4. **Audience:** Người dùng khác có được phép nhận cùng representation theo authorization rules không?
5. **Method/status:** Response có cacheability theo method/status phù hợp không?
6. **Cache key:** Method, target URI, host, query, `Vary` và trusted partitions có đúng không?
7. **Freshness:** `max-age`/`s-maxage` có hợp business stale tolerance không?
8. **Validator:** `ETag`/`Last-Modified` có thay đổi khi representation thay đổi không?
9. **Security:** Cache poisoning/deception, CORS và forwarded headers đã được kiểm tra?
10. **Operational:** Có logs, cache status, purge/rollback và tests hai users/tenants không?

### 18.2. Trước khi phát `private`

1. Chúng ta **thực sự muốn browser được phép lưu response** hay nên `no-store`?
2. Dữ liệu có nhạy cảm không? Có secrets, balance hoặc access decisions không?
3. User logout/đổi tài khoản có thể vẫn thấy local response cũ không?
4. Request headers/URI/`Vary` có phân biệt identity khi cần trong private cache không?
5. `max-age`/`no-cache` có phù hợp read-your-writes và data freshness không?
6. CDN/reverse proxies có tôn trọng unqualified `private` không, hay có override cache-everything?
7. Cách quản lý application state, service worker, bfcache và local storage đã được test?
8. Nếu shared caching bị cấu hình sai, có runbook để bypass và purge không?

### 18.3. Trước khi chọn `no-store`

1. HTTP caching có thực sự phải bị cấm ở **cả private lẫn shared cache** không?
2. Mức nhạy cảm hoặc yêu cầu consistency nào dẫn đến quyết định này?
3. Có thể chấp nhận network/origin load tăng so với `private/no-cache` không?
4. Backend có validator/caching ở các tầng application data khác không và chúng có authorization đúng không?
5. Có logging, telemetry, error-reporting hoặc browser state nào vẫn lưu data không?
6. Có cần bổ sung HTTP security headers/cookie attributes và CSRF protections theo app?
7. Đã test direct response lẫn CDN forwarded response không?
8. Có endpoint phụ khác tiết lộ cùng data nhưng không phát `no-store` không?

### 18.4. Bảng chọn nhanh

| Nếu câu hỏi là... | Câu trả lời/cache policy cần xem |
| --- | --- |
| “Mọi client có thể dùng chung response này?” | `public` nếu thật sự public-safe, đủ điều kiện storing/reuse |
| “Chỉ trình duyệt/ngữ cảnh riêng được lưu?” | `private`, đồng thời kiểm tra logout/user switch |
| “Không muốn HTTP cache nào lưu?” | `no-store` |
| “Có thể giữ body nhưng cần kiểm tra trước khi dùng lại?” | `no-cache` + validator phù hợp |
| “Browser và CDN cần freshness khác nhau?” | `max-age` cho private, `s-maxage` cho shared, nếu public-safe |
| “Có nhiều ngôn ngữ/content codings?” | `Vary`/cache key đúng, không chỉ `public` |
| “Request có Authorization?” | Áp shared caching constraints, auth và data classification; đừng tự mở public |
| “CDN HIT bất ngờ với profile?” | Ưu tiên security, bypass/purge và điều tra phạm vi ảnh hưởng |
| “Browser còn thấy profile sau logout?” | Xem HTTP private cache, bfcache, service worker và application state |
| “CDN không HIT dù public?” | Xem storage policy, key, variants, credentials, vendor rules và quota |
| “Tài nguyên mới vẫn 404?” | Negative caching, TTL, validation/invalidation |
| “Origin trả 304 nhưng client nhận 200?” | Phân biệt upstream/downstream exchanges và stored body |

### 18.5. Điều tra một sự cố shared cache leak

Nếu phát hiện response của user/tenant A có thể xuất hiện ở B:

1. **Ưu tiên bảo vệ dữ liệu:** theo runbook, tạm bypass/tắt shared cache ở route ảnh hưởng.
2. Purge đúng keys/variants/regions theo khả năng platform, và kiểm tra propagation.
3. Khoanh vùng thời gian, URLs, response types, identities/tenants bị ảnh hưởng.
4. Đối chiếu origin response, edge response, stored key/`Vary` và request credentials.
5. Kiểm tra `Cache-Control` của **response đã được lưu từ trước**, không chỉ headers của version mới ở origin.
6. Kiểm tra CDN overrides, signed URLs, host forwarding, response `Set-Cookie` và Authorization constraints.
7. Xác minh authorization backend cùng application data caches không có lỗi tương tự.
8. Sửa policy và regression tests cho nhiều users/tenants/languages/status codes.
9. Đảm bảo observability nhưng **không đưa PII/tokens vào logs chẩn đoán**.
10. Thực hiện quy trình thông báo/đánh giá sự cố theo yêu cầu của tổ chức.

### 18.6. Đo thành công nhưng không hy sinh tính đúng

Các phép đo nên tách **private browser HIT**, **shared CDN HIT**, **upstream 304 revalidation**, **origin MISS**, request offload, byte offload và latency p50/p95/p99. Với `no-store` hoặc `private` endpoint có dữ liệu người dùng, shared HIT bằng **0** thường là hành vi đúng. Không dùng một mục tiêu hit ratio chung để ép mọi route thành `public`.

## 19. Những điểm phải nhớ

- **`public` là tín hiệu có thể shared-cache khi đủ điều kiện, không phải quyền truy cập hay chứng chỉ dữ liệu an toàn.**
- **Unqualified `private` ngăn shared cache lưu full response**, nhưng private/browser HTTP cache có thể lưu nếu đáp các ràng buộc khác.
- **`no-store` cấm HTTP caches lưu response; `no-cache` có thể cho lưu nhưng buộc validation trước reuse.**
- **`Authorization` có quy tắc shared caching riêng**; `public`/`s-maxage`/`must-revalidate` liên quan những trường hợp cho phép theo chuẩn nhưng không tự chứng minh body share-safe.
- **Cookie và Set-Cookie không tự tạo lệnh cấm cache phổ quát**; cần explicit response policy và xem vendor config.
- **`Vary` chỉ giúp chọn representation đúng, không thực hiện authorization.**
- **Qualified `private="field-name"` liên quan header fields, không tự bảo vệ trường dữ liệu trong JSON body.**
- **Freshness, ETag/304, Cache key và request directives vẫn cần được áp dụng**, kể cả sau khi response được phép store.
- **Browser HIT, CDN HIT, upstream 304 và connection reuse là những cơ chế khác nhau** về network/origin offload.
- **HTTP/1.1, HTTP/2 và HTTP/3 không đổi ngữ nghĩa caching;** thay transport không sửa sai policy.
- **`private` không tự xóa dữ liệu lúc logout; `no-store` không ngăn logging và application state.**
- **Tính đúng và bảo mật quan trọng hơn HIT ratio**, nhất là cross-user/tenant leaks.

Hãy đặt ba câu hỏi theo đúng thứ tự: **“Ai được phép xem representation này?”, “Loại HTTP cache nào được phép lưu nó?”, “Stored response có được phép dùng lại cho request cụ thể này không?”**. Khi trả lời rõ cả ba, bạn có thể dùng `public` để giảm tải những tài nguyên thật sự công khai và dùng `private`/`no-store` để giữ đúng phạm vi dữ liệu cá nhân trong hành trình HTTP request–response.
