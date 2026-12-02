# Điều kiện lưu một phản hồi và điều kiện tái sử dụng

Một client gọi `GET /catalog` và nhận:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
ETag: "catalog-v7"
Content-Type: application/json

{"version":7,"items":[]}
```

Một CDN có thể **lưu** response này và dùng nó cho lần GET kế tiếp. Nhưng nếu response là `Cache-Control: no-cache`, cache **vẫn có thể lưu** mà **không được dùng lại trước khi xác thực thành công**. Nếu response là `Cache-Control: private`, browser có thể lưu nhưng shared cache thường **không được lưu**. Nếu request thứ hai chọn ngôn ngữ khác mà response có `Vary: Accept-Language`, entry tiếng Việt **không phù hợp** để dùng cho request tiếng Anh, dù entry còn fresh.

Điểm mấu chốt của HTTP caching là **hai quyết định độc lập theo thứ tự**:

1. **Có được lưu phản hồi này không?** (*storage eligibility*)
2. **Nếu đã lưu, có được dùng nó để trả lời request hiện tại không?** (*reuse eligibility*)

Đây là bài thuộc chương **Bộ nhớ đệm** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, với mục tiêu hiểu hành trình HTTP request–response qua URL, method, status code, headers, body, phiên bản giao thức, kết nối, cache, redirect, content negotiation và lỗi truyền tải. Chủ đề **“Điều kiện lưu một phản hồi và điều kiện tái sử dụng”** kết nối tất cả các yếu tố đó: response cần đủ điều kiện để vào cache; một request sau chỉ được nhận stored response khi **đúng tài nguyên, đúng biến thể, đúng quyền dùng, đúng độ mới hoặc đã revalidate đúng**.

Sau bài học, bạn có thể:

- Phân biệt các bước **cacheability → store → select matching response → freshness/revalidation → reuse**.
- Biết vì sao `public`, `private`, `no-store` và `no-cache` không thể hoán đổi cho nhau.
- Xét ảnh hưởng của **request method, response status, Authorization, Cookie, TTL và cache key/Vary**.
- Giải thích trường hợp **fresh HIT**, **stale revalidation trả 304**, **stale response được dùng có điều kiện**, **MISS** và **không được cache**.
- Phân biệt **private browser cache** với **shared CDN/reverse-proxy cache** khi quyết định store/reuse.
- Thực hành đọc headers, gửi conditional GET và đối chiếu kết quả bằng `curl`/Java, không nhầm revalidation với cache HIT.
- Chẩn đoán sự cố **rò rỉ dữ liệu, sai variant, stale data, redirect/404 bị giữ lại và giảm tải không đạt kỳ vọng**.

## 1. Hai cánh cửa của HTTP cache

### 1.1. Cửa thứ nhất: lưu (store)

Một HTTP cache có thể được nghĩ như kho các **stored responses** cùng metadata:

- Request method và **target URI** mà response tương ứng.
- HTTP response status và các fields cần thiết.
- Representation/body nếu có; một số status/response không mang body.
- Headers như `Cache-Control`, `Date`, `Age`, `ETag`, `Last-Modified`, `Vary`, `Expires`.
- Thời điểm nhận và metadata riêng để tính tuổi, kiểm soát dung lượng, cache key và validation.

Khi response mới về, cache phải hỏi: *“Method/status có cho phép caching không? Có chỉ thị cấm lưu không? Shared cache có gặp `private` hoặc request `Authorization` cần áp điều kiện riêng không? Có cơ sở cacheability/freshness hợp lệ không?”* Chỉ khi đủ điều kiện mới xem xét lưu.

**Lưu được không bảo đảm đã lưu:** cache có thể bỏ qua một response cacheable vì hết storage quota, quy tắc cấu hình, kích thước quá lớn, định dạng không hỗ trợ, hoặc eviction strategy. Header `Cache-Control: public` không buộc CDN phải có HIT.

### 1.2. Cửa thứ hai: tái sử dụng (reuse)

Khi request mới đến, một response đã lưu **chưa đủ** để được chọn. Cache phải hỏi thêm:

- Request **đúng target URI/method** và phù hợp cache key chưa?
- Các fields trong `Vary` có matching không?
- Request/response directives có cấm reuse trước validation không?
- Stored response **fresh** theo `current_age` và freshness lifetime chưa?
- Nếu stale hoặc `no-cache`, có **successful validation** hoặc ngoại lệ stale được phép không?
- Có điều kiện authorization, request preconditions, Range, status và policy của cache implementation phải áp dụng không?

**Reusability** là quyết định cho **một request cụ thể tại một thời điểm cụ thể**, không phải thuộc tính bất biến của entry.

### 1.3. Sơ đồ quyết định tổng quan

```mermaid
flowchart TD
    A["Response mới từ upstream"] --> B{"Đủ điều kiện STORE ở cache này?"}
    B -- "Không" --> C["Forward response; không tạo stored entry"]
    B -- "Có" --> D["Cache có thể lưu response + metadata"]
    D --> E["Request tiếp theo"]
    E --> F{"Có stored response matching method, URI, Vary và policy?"}
    F -- "Không" --> G["MISS: hỏi upstream"]
    F -- "Có" --> H{"Được reuse trực tiếp? Fresh và không bị buộc validate?"}
    H -- "Có" --> I["Fresh HIT: đáp từ cache"]
    H -- "Không" --> J{"Có ngoại lệ dùng stale được phép?"}
    J -- "Có" --> K["Stale served theo giới hạn/policy"]
    J -- "Không" --> L["Revalidate hoặc fetch mới"]
    L --> M{"Upstream response"}
    M -- "304 hợp lệ" --> N["Cập nhật metadata, dùng stored body"]
    M -- "200/khác" --> O["Xử lý response mới và xét STORE lại"]
```

Sơ đồ là mô hình học tập, không thay thế toàn bộ thứ tự kiểm tra trong chuẩn. Một caching proxy còn có thể phải xét authorization, request `Cache-Control`, `Range`, lựa chọn representation, transformations và policy của operator. **Dùng stale** không tự động được phép mỗi khi hết freshness; phải có cơ sở hợp lệ và không vi phạm các ràng buộc khác.

### 1.4. Ví dụ “lưu được nhưng không trả ngay”

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "v12"
Content-Type: application/json

{"version":12}
```

Một cache có thể giữ body và ETag. Nhưng `no-cache` ở **response** buộc cache **không reuse stored response để thỏa request khác nếu chưa validate thành công với origin**. Với validator phù hợp, nó có thể gửi `If-None-Match: "v12"`; nếu nhận `304 Not Modified` hợp lệ, cache tiếp tục dùng body cũ. Như vậy `no-cache` **không đồng nghĩa `no-store`**.

## 2. Tầng cache nào đang quyết định?

### 2.1. Private và shared cache là những đối tượng có quyền khác nhau

```mermaid
flowchart LR
    U["User / browser"] --> P["Private HTTP cache"]
    P -->|"Local MISS hoặc revalidation"| S["CDN / shared HTTP cache"]
    S -->|"Shared MISS hoặc revalidation"| O["Origin HTTP server"]
    O --> DB[("Database")]
    P -. "Fresh local HIT" .-> U
    S -. "Shared fresh HIT" .-> P
```

| Thuộc tính | Private HTTP cache | Shared HTTP cache |
| --- | --- | --- |
| Ví dụ | Browser memory/disk cache | CDN, forward/reverse caching proxy |
| Người dùng phục vụ | Một user/ngữ cảnh riêng theo mô hình cache | Nhiều clients có response matching |
| Response `private` | Có thể lưu nếu điều kiện khác cho phép | **Không được lưu** toàn response theo quy tắc áp dụng |
| Response `no-store` | Không được lưu theo semantics | Không được lưu theo semantics |
| `s-maxage` | Không đặt freshness cho private cache | Dùng khi applicable, ưu tiên hơn `max-age` |
| HIT tiết kiệm gì? | Có thể bỏ network request cho tài nguyên | Bỏ một hoặc nhiều upstream origin hops |
| Rủi ro | Nội dung còn trên thiết bị/logout, dữ liệu cũ | Chia sẻ sai giữa user/tenant, cache poisoning |

**Private cache không có nghĩa encrypted storage.** `private` là caching directive, không thay HTTPS, authentication, authorization hay việc xóa state ứng dụng lúc logout.

### 2.2. Cache ở hop nào thì quyết định ở hop đó

Client có thể dùng HTTPS/HTTP/3 tới CDN, CDN dùng HTTP/2 tới gateway và gateway HTTP/1.1 tới app. **HTTP caching semantics vẫn liên quan response metadata**, không thay đổi chỉ vì QUIC, HPACK, QPACK hoặc TLS termination.

- **Browser fresh HIT:** có thể không tạo request HTTP qua mạng.
- **CDN fresh HIT:** browser vẫn gửi GET, CDN trả body nhưng không gọi origin cho request đó.
- **CDN revalidation:** CDN có thể gửi conditional request upstream rồi dùng cached body.
- **App/Redis cache HIT:** app vẫn nhận HTTP request; đây không nhất thiết là HTTP response cache.

**Giữ TCP/QUIC connection** và **giữ HTTP response** là hai chuyện khác nhau. Connection reuse giảm handshake overhead; response caching có thể bỏ cả origin request/processing.

### 2.3. Luôn ghi rõ điểm quan sát

Một origin log không thấy request có thể do browser/CDN HIT, nhưng cũng có thể do WAF, routing khác hoặc log sampling. Một response client nhìn thấy `200` có thể được trả từ browser/CDN/origin. Khi báo cáo “HIT”, chỉ rõ **cache nào**, **tại hop nào**, và **có đi upstream không**.

## 3. Điều kiện lưu: nhóm kiểm tra căn bản

Để lưu một response theo HTTP caching, không đủ chỉ nhìn `status=200`. Dưới đây là một checklist khái niệm dựa trên các ràng buộc cốt lõi của HTTP caching; một cache implementation có thể còn từ chối lưu vì policy riêng.

### 3.1. Method request phải được hiểu và hỗ trợ cho việc lưu

**GET** là phương thức retrieval phổ biến nhất với HTTP response cache. **HEAD** có semantics phục vụ metadata và có thể ảnh hưởng cached GET response. HTTP có điều kiện cho một số **POST responses** được cache, nhưng không tự động coi mọi POST response là cacheable như GET. Đừng nghĩ `PUT`/`PATCH`/`DELETE` trả `200` thì cache có thể lưu và dùng để trả thay cho mọi mutations sau.

Một cache không hiểu method không được tự tùy tiện store response theo một quy tắc giả định. Khi request không safe thay đổi resource và đi qua cache, còn có **invalidation semantics** để tránh lưu bản cũ sai.

### 3.2. Response status và tính final

Một HTTP response chứa **final status** mới là đối tượng xét lưu. Các `1xx` informational responses như `100 Continue` hoặc `103 Early Hints` **không phải stored representation cuối** để tái sử dụng thay cho `200`.

Những status có thể có caching semantics theo chuẩn hoặc explicit controls bao gồm `200 OK`, `203 Non-Authoritative Information`, `204 No Content`, `206 Partial Content`, `300 Multiple Choices`, `301 Moved Permanently`, `308 Permanent Redirect`, `404 Not Found` và một số mã khác theo điều kiện. **Không phải tất cả đều có cùng quy tắc**, đặc biệt với partial content và các status lỗi.

Trạng thái `304 Not Modified` là một **validation response không chứa content**, dùng cập nhật stored response phù hợp; không coi nó là bản JSON mới để ghi đè body cũ.

### 3.3. Không bị directives cấm lưu

Những điều kiện cấm lưu rõ ràng:

- **Request `Cache-Control: no-store`:** cache không được lưu request hoặc response tương ứng theo semantics áp dụng.
- **Response `Cache-Control: no-store`:** cache không được lưu response; không tự “ghi đè” bằng TTL lớn hơn.
- **Shared cache gặp response `private`:** không được lưu **full private response** để dùng chung. Qualified field form tồn tại nhưng cần xử lý chính xác và hỗ trợ của implementation.
- **Shared cache và request chứa `Authorization`:** có hạn chế đặc biệt; không được bỏ qua chỉ vì URL công khai trông giống GET.

Nếu một response có cả `Cache-Control: no-store, max-age=3600`, không dùng `max-age` để hợp thức hóa store. Phát directives mâu thuẫn là thiết kế API cần sửa.

### 3.4. Phải có căn cứ cho phép caching theo quy tắc

Những dấu hiệu như explicit freshness (`max-age`, `s-maxage`, `Expires`), `public`, một số trường hợp `private` với private cache, cache extensions hoặc status code cho phép heuristic freshness có thể tạo căn cứ để cache xét lưu. **`ETag` riêng lẻ là validator, không phải một TTL tự động**; cache cần xét toàn bộ điều kiện cho phép storing/reuse.

Một response **có thể lưu** mà chưa có thời hạn freshness tường minh; cache có thể phải revalidate hoặc dùng heuristic freshness khi status/context cho phép. Không áp “mỗi 200 không có max-age đều mặc định giữ 1 giờ” như một luật HTTP.

### 3.5. Table: lưu hay không lưu? (giả định GET status 200)

| Response/request ví dụ | Browser private cache | CDN shared cache | Lưu ý |
| --- | --- | --- | --- |
| Response `public, max-age=120`, dữ liệu public, GET không credentials | Có thể lưu | Có thể lưu | Còn phải xét policy, key và các điều kiện khác |
| Response `private, max-age=120` | Có thể lưu | **Không lưu** | Không chứng minh browser đã lưu |
| Response `no-store` | Không lưu | Không lưu | Không thay thế bảo mật ngoài HTTP cache |
| Request `Cache-Control: no-store` | Không lưu response của request đó | Không lưu response của request đó | Request directive áp dụng cho exchange |
| Response `no-cache, ETag: "v1"` | Có thể lưu; phải validate trước reuse | Có thể lưu; phải validate trước reuse nếu không bị cấm khác | Không đồng nghĩa no-store |
| Response `public, max-age=60, s-maxage=300` | Có thể lưu, freshness theo max-age | Có thể lưu, freshness theo s-maxage | Tuổi hiện có ảnh hưởng phần fresh còn lại |
| GET với `Authorization` + response `private` | Có thể lưu theo chính sách | **Không lưu** | Kiểm soát dữ liệu theo user |
| GET với `Authorization` + response `public` hợp lệ, tài nguyên thật sự share được | Có thể lưu | Có thể lưu **nếu tất cả điều kiện shared caching được đáp ứng** | Không suy public = an toàn dữ liệu |
| Response `404` có heuristic freshness được phép | Tùy điều kiện | Tùy điều kiện | Có nguy cơ stale negative cache |
| Response `Set-Cookie` + dữ liệu user, không có policy rõ | Không suy chắc chắn | Không suy chắc chắn | Cần explicit policy; một số vendor từ chối |

Bảng mô tả **khả năng xét lưu**, không phải cam kết cache sẽ tạo entry. Số lượng cache khác nhau có thể **chọn không lưu** một response vẫn cacheable vì storage capacity hay vendor policy, nhưng không được lưu response mà protocol/policy cấm.
## 4. Điều kiện tái sử dụng, lớp 1: chọn đúng stored response

Sau khi đã lưu, cache không được dùng response bất kỳ chỉ vì nó là `200 OK` và chưa hết hạn. Trước hết phải chọn **stored response phù hợp request mới**.

### 4.1. Request method và target URI

Với cache HTTP, lookup căn bản dựa vào **request method và target URI**, cùng secondary matching theo `Vary`. Các requests sau có thể khác nhau:

```http
GET /products?page=1 HTTP/1.1
Host: api.example.com

```

```http
GET /products?page=2 HTTP/1.1
Host: api.example.com

```

`https://api.example.com/products?page=1` và `https://api.example.com/products?page=2` không được tùy tiện dùng cùng cached body nếu query phân trang ảnh hưởng representation. Tương tự:

- `https://api.example.com/v1/items` khác `https://other.example.com/v1/items` dù DNS có trỏ về cùng IP.
- `http://example.com/a` và `https://example.com/a` là URLs khác scheme; redirect từ HTTP sang HTTPS không khiến chúng có một cached representation duy nhất.
- `#section` trong URL là fragment **không truyền trong request target**, nên không tạo biến thể độc lập mà origin nhìn thấy.
- URL normalization, query ordering, host canonicalization có thể có policies riêng ở CDN; **không bỏ thành phần có ý nghĩa nghiệp vụ hoặc bảo mật** chỉ để tăng hit ratio.

Mô hình đơn giản để học:

```text
Candidate lookup:
  request.method
  request.targetURI

Secondary matching:
  request header fields mà stored response Vary liệt kê

Eligibility constraints:
  freshness/validation, credentials, directives, status, cache policy
```

Không coi đây là cấu trúc dữ liệu bắt buộc của mọi CDN. Một implementation có thể partition cache theo top-level site/tenant/edge region hoặc điều chỉnh lookup, nhưng phải tuân ranh giới cacheability và reuse của HTTP.

### 4.2. `Vary`: một URI có nhiều representations

Origin có thể chọn representation theo ngôn ngữ:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Language: vi
Vary: Accept-Language
Content-Type: application/json

{"title":"Danh mục"}
```

Client khác:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: en

```

Không thể mặc định dùng cached body tiếng Việt, dù `max-age=300` vẫn fresh: request field `Accept-Language` khác với request ban đầu được `Vary` khai báo.

| Field làm origin chọn content | `Vary` thường dùng | Nguy cơ khi bỏ qua |
| --- | --- | --- |
| `Accept-Encoding` | `Vary: Accept-Encoding` | Gửi compressed body cho client không chấp nhận coding đó |
| `Accept-Language` | `Vary: Accept-Language` | Trả nhầm ngôn ngữ |
| `Accept` | `Vary: Accept` | Trả HTML khi client yêu cầu JSON hoặc ngược lại |
| Header riêng ảnh hưởng representation | `Vary` phù hợp và cache-key policy nhất quán | Sai representation hoặc lộ thông tin |
| Session/auth/tenant context | Ưu tiên private/no-store trừ khi có thiết kế shared-safe chứng minh được | Rò rỉ giữa users/tenants |

**`Vary` không phải cơ chế cấp quyền.** Nó chỉ tham gia lựa chọn **variant của một response vốn đã được phép store/reuse**. Thêm `Vary: Authorization` vào JSON chứa số dư rồi bật `public` không tự biến dữ liệu thành an toàn để chia sẻ.

### 4.3. `Vary: *` có tác dụng đặc biệt

```http
Vary: *
```

Giá trị `*` báo rằng matching không thể được xác định bằng cách so sánh các request fields đã liệt kê. Theo ngữ nghĩa HTTP caching, cache **không được chọn stored response có `Vary: *` để dùng như matching response** trong quy trình lựa chọn thông thường.

`Vary: *` **không có nghĩa “hãy lưu mọi variant”** và cũng không phải cách thay thế `no-store` cho mọi use case. Phải hiểu cả storage và reuse requirements.

### 4.4. So khớp không chỉ là so raw bytes của headers

HTTP có quy tắc matching `Vary` với phép chuẩn hóa thích hợp cho giá trị field (ví dụ thứ tự/whitespace tương đương theo semantics cụ thể). Một caching proxy production không nên tự làm `String.equals()` cho mọi field rồi tuyên bố tương thích chuẩn. Trong lab đơn giản có thể dùng so khớp thu hẹp nhưng phải nói rõ giới hạn.

**Nếu origin thay đổi response theo field nào mà cache không biết**, nội dung có thể bị chọn sai. Nếu cache key quá rộng (ví dụ bao gồm toàn bộ `User-Agent` hoặc một session ID luôn đổi), hit ratio có thể giảm mạnh. Mục tiêu là **key đủ chính xác, nhưng không chứa input vô ích hoặc nhạy cảm**.

## 5. Điều kiện tái sử dụng, lớp 2: freshness và tuổi của response

**Freshness** quyết định stored response còn được phép dùng lại mà không cần liên hệ upstream để xác minh hay không, trong bối cảnh không có chỉ thị bắt buộc validation khác.

### 5.1. `max-age`, `s-maxage` và `Expires`

| Chỉ thị / field | Ý nghĩa | Đối tượng lưu ý |
| --- | --- | --- |
| `Cache-Control: max-age=120` | Freshness lifetime 120 giây theo cách tính age | Private và shared nếu không có ưu tiên khác |
| `Cache-Control: s-maxage=600` | Freshness lifetime riêng của shared cache; ưu tiên hơn max-age/Expires ở shared cache theo quy tắc | CDN, caching reverse proxy |
| `Expires: <HTTP-date>` | Mốc thời gian hết fresh khi chỉ thị freshness ưu tiên không hiện diện | Cả hai loại khi áp dụng |
| `Date: <HTTP-date>` | Metadata thời gian response được tạo | Dùng trong tính age |
| `Age: 90` | Tuổi ước lượng của response theo thông tin từ cache, đơn vị giây | Không phải latency/request duration |
| Heuristic freshness | Cache suy freshness trong những trường hợp và status được phép theo HTTP | Không tùy tiện gán TTL cho mọi status |

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v7"
Content-Type: application/json

{"version":7}
```

Giả sử CDN còn đủ freshness theo `s-maxage=300`, nhưng browser thấy response đã có tuổi `Age: 90`. Browser **không được tự coi content mới có tuổi 0**. Với `max-age=60`, response này thường đã stale đối với browser ngay tại thời điểm nhận, cho dù CDN vẫn có fresh HIT.

### 5.2. `current_age` không phải “giây từ lần nhận này”

Một cache cần tính tuổi qua các thành phần, không đơn giản reset đồng hồ mỗi hop. Mô hình của HTTP caching dùng các đại lượng như:

```text
apparent_age
response_delay
corrected_age_value
corrected_initial_age
resident_time
current_age
```

Minh họa: origin gửi response lúc 09:00:00 GMT, CDN giữ trong 90 giây rồi gửi tới browser, browser nhận gần 09:01:30 GMT. Browser không thể cộng thêm 60 giây fresh chỉ vì “vừa tải”. Cần xét `Date`, `Age`, thời gian truyền và residence time.

Một cách tư duy rút gọn (chỉ minh họa):

```text
freshness_remaining ≈ freshness_lifetime - current_age
```

Trong production, **đừng tự thay HTTP cache library bằng phép trừ duy nhất này**. Clock skew, `Age` bị thiếu, nhiều intermediaries, `Date` và network delay có thể ảnh hưởng kết quả.

### 5.3. Fresh HIT

Entry fresh, matching và không bị directive buộc validate có thể được trả trực tiếp từ cache:

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Key + Vary match; current_age trong freshness
    K-->>C: 200 + stored body
    Note over K,O: Không có origin exchange mới cho request này
```

Với **browser local HIT**, client có thể không gửi network request. Với **CDN HIT**, client vẫn có RTT và download bytes từ CDN; chỉ phần upstream được tiết kiệm.

### 5.4. Fresh nhưng vẫn phải validate

Một stored response có:

```http
Cache-Control: public, no-cache, max-age=600
ETag: "v7"
```

Dù `max-age=600` có thể khiến tuổi nằm trong freshness window, `no-cache` yêu cầu **successful validation trước reuse**. Không bỏ qua `no-cache` chỉ vì “TTL chưa hết”.

Tương tự, **request directive `Cache-Control: no-cache`** có thể yêu cầu validation cho chính request đang được xử lý, kể cả entry còn fresh. Phải xét **cả request directives và response directives**.

### 5.5. Heuristic freshness: khi không có explicit TTL

Không phải mọi response thiếu `max-age` đều “tuyệt đối không cache được”. Một cache có thể xác lập **heuristic freshness** cho một số response có status/semantics cho phép, dựa trên metadata như `Last-Modified`, theo constraints chuẩn.

Nhưng:

- Không lấy một công thức “10% tuổi tài nguyên” làm TTL bắt buộc cho mọi server/caching proxy.
- Không áp heuristic freshness tùy ý cho response chứa dữ liệu riêng tư hoặc thuộc status/method không cho phép.
- Nếu không đủ điều kiện để reuse fresh, cache có thể cần revalidation trước khi dùng stored response.
- Explicit `no-store`, `private` ở shared cache hoặc những ràng buộc khác **không biến mất** chỉ vì có `Last-Modified`.

### 5.6. Expiry khác eviction

Một stored entry hết fresh **có thể vẫn nằm trong storage** để phục vụ revalidation và trả lại body sau `304`. Ngược lại, entry còn fresh vẫn có thể bị evict vì quota/cache policy. Câu “entry đang có trên disk” không chứng minh **được reuse ngay**; câu “TTL hết” không chứng minh **body đã bị xóa**.

## 6. Điều kiện tái sử dụng, lớp 3: revalidation

Revalidation là giải pháp để dùng lại content đã lưu **sau khi xác thực nó vẫn phù hợp** với trạng thái của resource, thay vì tải lại toàn bộ bytes.

### 6.1. ETag → If-None-Match → 304

Lần đầu:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: "catalog-v7"
Content-Type: application/json

{"version":7,"items":[]}
```

Sau khi entry stale hoặc request yêu cầu validation:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v7"

```

Nếu selected representation chưa đổi theo điều kiện, origin/upstream hợp lệ có thể trả:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "catalog-v7"
Cache-Control: public, max-age=60

```

**`304 Not Modified` không mang response content**. Cache giữ body đã lưu, cập nhật metadata theo các quy tắc về validated stored responses, rồi có thể dùng lại body cho request phù hợp. Nếu representation đã thay đổi, origin thường trả `200 OK` cùng body mới, cache phải đánh giá lại khả năng storing.

```mermaid
sequenceDiagram
    participant C as Browser
    participant K as CDN cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Stored response stale + ETag v7
    K->>O: GET + If-None-Match: "catalog-v7"
    O-->>K: 304 + cache metadata
    K->>K: Cập nhật entry, giữ body cũ
    K-->>C: 200 + cached JSON body
    Note over K,O: Không tải lại full representation từ origin
```

**Hai status có thể khác nhau theo hop:** origin trả `304` cho CDN, CDN trả `200` với cached body cho client chưa có copy. Nếu chính browser đã có body và tự revalidate, công cụ có thể hiển thị `304` hoặc kết quả từ cache tùy tầng quan sát.

### 6.2. Last-Modified → If-Modified-Since

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Last-Modified: Sun, 29 Nov 2026 08:59:00 GMT
Content-Type: text/plain

version seven
```

Cache có thể gửi:

```http
GET /notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:59:00 GMT

```

Nếu chưa thay đổi theo điều kiện, server có thể trả `304`. `Last-Modified` có độ chính xác thời gian và giới hạn riêng; `ETag` thường linh hoạt hơn cho versioning. Khi có cả `If-None-Match` và `If-Modified-Since`, server phải áp **precedence theo HTTP**, không tự diễn giải rằng hai điều kiện ngang nhau.

### 6.3. Strong/weak validators

| Validator | Ví dụ | Ý nghĩa chính |
| --- | --- | --- |
| Strong ETag | `"version-7"` | Thể hiện nhận diện representation với yêu cầu equivalence mạnh theo semantics |
| Weak ETag | `W/"version-7"` | Có thể coi equivalent về ngữ nghĩa ngay cả khi không byte-identical |
| Last-Modified | `Sun, 29 Nov 2026 08:59:00 GMT` | Thời điểm sửa đổi do server công bố |

`If-None-Match` dùng weak comparison theo quy tắc validation cho GET/HEAD. Nhưng các use cases cần byte identity chặt hơn, như conditional range với `If-Range` dựa ETag, có yêu cầu riêng; **không dùng weak ETag để khẳng định bytes hoàn toàn giống nhau**.

### 6.4. Không có validator thì sao?

Nếu entry đã stale và không có usable validator, cache có thể phải gửi **unconditional request** và nhận full representation mới. Khi đó vẫn có thể store response mới nếu đủ điều kiện, nhưng **không có phép 304 tiết kiệm body** cho lần đó.

Một cache có thể không biết entry stale có còn đúng hay không; **không tự dùng body stale nếu không có căn cứ cho phép**. Sự khác biệt giữa “được lưu để kiểm tra lại” và “được reuse ngay” càng rõ ở tình huống này.
## 7. Stale response: ngoại lệ tái sử dụng phải có giới hạn

Khi stored response **stale**, cache thường phải revalidate hoặc lấy representation mới trước khi reuse. Tuy vậy HTTP cho phép một số trường hợp **phục vụ stale có kiểm soát**, tùy request/response directives, lỗi upstream và hỗ trợ thực tế.

### 7.1. `max-stale` là request directive

Ví dụ client:

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=30

```

Trong những điều kiện khác đều phù hợp, client cho biết có thể chấp nhận response stale thêm một khoảng tối đa 30 giây theo directive. **Không có nghĩa shared cache buộc phải trả stale**, và những ràng buộc như `must-revalidate` có thể ngăn cách reuse ấy.

Request `min-fresh=60` mang ý tưởng ngược lại: client muốn response còn ít nhất một khoảng freshness phù hợp. `max-age=0` ở request có thể hạn chế dùng response đã có tuổi; không đồng nhất nó tuyệt đối với `no-cache` trong mọi tình huống.

### 7.2. `must-revalidate` không cho tự “cứu” bằng stale tùy tiện

```http
Cache-Control: public, max-age=60, must-revalidate
```

Khi response stale, cache không được reuse trước khi thành công với validation theo quy tắc. Ngay cả khi upstream bị lỗi/mất kết nối, **không thể tự xem stale là hợp lệ chỉ vì nó vẫn nằm trên disk**. `s-maxage` còn kéo theo các ràng buộc tái xác thực dành cho shared cache theo semantics của nó.

So sánh:

- `max-age=60`: response có thể fresh tới tuổi cho phép; sau đó cần revalidation hoặc ngoại lệ stale hợp lệ.
- `max-age=60, must-revalidate`: stale không được dùng nếu chưa validate đúng.
- `no-cache`: cần validation **mỗi lần muốn reuse**, kể cả khi tuổi vẫn fresh.
- `no-store`: không được lưu entry để có chuyện reuse.

### 7.3. `stale-while-revalidate`

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Một cache hỗ trợ extension này có thể phục vụ stale trong khoảng được cho phép đồng thời khởi tạo background revalidation. Đây **không phải** cam kết rằng client nhận phiên bản mới ngay và cũng không phải quyền dùng stale vô thời hạn. Khi response không còn trong stale window hoặc policy cấm, cache cần thực hiện đường xử lý khác thích hợp.

### 7.4. `stale-if-error`

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

Một cache hỗ trợ có thể dùng stored response stale trong giới hạn khi upstream gặp lỗi phù hợp. Với nội dung public như tin giới thiệu sản phẩm, chính sách có thể giúp giảm lỗi nhìn thấy bởi user; nhưng với quyền truy cập, số dư, trạng thái thanh toán hoặc kết quả cần chính xác, stale có thể **vi phạm hợp đồng nghiệp vụ**.

### 7.5. `no-cache` với offline: có thể hiển thị cached copy không?

Nếu response có `no-cache` và browser mất mạng, một HTTP cache tuân thủ **không được đơn giản trả stored response chưa được validated chỉ vì offline**. Ứng dụng có thể thiết kế một **offline-first feature** sử dụng service worker/other storage theo một contract riêng, nhưng không được nói nó là reuse `no-cache` hợp lệ trong HTTP cache. Nếu UI muốn hiển thị “bản đã xem lần trước”, phải báo rõ **stale/offline data** và xử lý ranh giới bảo mật.

### 7.6. Bảng stale usage

| Trạng thái entry | Có thể trả ngay? | Cần nhớ |
| --- | --- | --- |
| Matching, fresh, không buộc validate | **Có thể** | Cache HIT hợp lệ theo các điều kiện còn lại |
| Matching, fresh nhưng response `no-cache` | **Không**, trước validation | TTL không thắng no-cache |
| Matching, stale, có ETag | Thường phải validate | `304` giúp dùng body cũ |
| Matching, stale, không validator | Thường phải fetch mới | Không tự đoán nội dung chưa đổi |
| Stale + request `max-stale` | **Có thể**, nếu mọi ràng buộc cho phép | Không override must-revalidate |
| Stale + `stale-while-revalidate` | **Có thể**, trong window và khi được hỗ trợ | Background refresh không tự bảo đảm ở mọi cache |
| Stale + `must-revalidate` | Không trước successful validation | Không dùng stale khi bị lỗi upstream |
| Response `no-store` | Không có stored response hợp lệ để reuse | Cấm lưu ngay từ đầu |

## 8. Authorization, Cookie và dữ liệu cá nhân: đúng người trước khi nhanh

### 8.1. Shared cache phải xét `Authorization`

Request:

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-token-a

```

Shared HTTP caches có hạn chế đặc biệt khi request chứa `Authorization`; chỉ những điều kiện và response directives thích hợp mới có thể cho phép storing/reuse theo protocol. Không nên hiểu “request GET, origin trả 200” là đủ.

- `private`: shared cache không được lưu response.
- `no-store`: cả private lẫn shared cache không được lưu.
- `public` hoặc một số directives khác có thể cho phép shared caching theo quy tắc, **nhưng không xác nhận rằng dữ liệu thật sự công khai về nghiệp vụ**.
- `Vary: Authorization` không phải chứng cứ rằng CDN có thể xác thực user hoặc phân tách tenant một cách an toàn.

**Mặc định an toàn:** endpoints theo tài khoản như `/me`, `/orders/mine` hoặc `/account/balance` nên tránh shared HTTP caching trừ khi có thiết kế phân quyền/cache-key được kiểm chứng toàn diện.

### 8.2. Cookie không phải partition key tự động của mọi cache

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: session=demo-a

```

Origin có thể render dashboard theo session. Nhưng một shared cache có custom rule chỉ dùng URL làm key có thể trả response A cho B nếu không tôn trọng tính riêng tư. Không có quy tắc HTTP tổng quát rằng **mọi request có Cookie tự động vô hiệu hóa caching**. Cần explicit `private`/`no-store` cho nội dung user và policy CDN phù hợp.

`Set-Cookie` trong response cũng **không tự động cấm mọi HTTP cache theo chuẩn**. Một số vendor tránh cache response có cookie theo mặc định, nhưng không dựa vào đó làm bảo đảm an toàn.

### 8.3. `Vary: Cookie` không thay thế quyền

Chọn stored variant theo cookie có thể khiến cache lưu nhiều entry rất lớn và còn có thể giữ dữ liệu riêng tư trên shared storage. Dù variant matching đúng, **cache vẫn phải được phép store/reuse** response và access-control phải đúng. Không mở `Cache-Control: public` cho trang cá nhân chỉ nhờ thêm `Vary: Cookie` hoặc `Vary: Authorization`.

### 8.4. Chuyển tài khoản và logout

Browser private cache có thể lưu `Cache-Control: private, max-age=600`. Khi user A logout rồi user B dùng cùng browser profile, `private` **không hứa browser sẽ tự xóa stored body**. Ứng dụng cần:

- Xem dữ liệu có nên `no-store` ngay từ đầu không.
- Dọn client state/query caches và session-scoped data trên logout.
- Kiểm thử Back/Forward navigation, bfcache, service worker, offline và đổi tài khoản.
- Không giả định purge CDN xóa hết browser local cache.
- Giữ authentication/authorization ở origin và mọi API đọc dữ liệu.

### 8.5. Multi-tenant shared caching

Nếu một SaaS trả `GET /settings` khác theo tenant dù cùng URL, shared cache chỉ theo URL có thể gây rò rỉ.

Trước khi cho shared caching, hãy hỏi:

1. Tenant được xác định bằng thông tin **đã xác thực** hay một header do client tự nhập?
2. Response có được phép chia sẻ giữa tenants không?
3. Nếu chỉ chia sẻ trong tenant, cache key/partition có được kiểm tra end-to-end và bảo vệ chống giả mạo không?
4. CDN có custom rules bypass `Vary`/`Cache-Control` không?
5. Khi cập nhật một tenant, invalidation có đúng scope không?

Nếu không có câu trả lời chắc chắn, **không dùng shared HTTP cache cho response theo tenant**. Có thể cân nhắc application data cache có phân tách tenant và kiểm soát truy cập đúng, nhưng đó là lớp khác.

## 9. Tương tác với method, status, redirect và thay đổi tài nguyên

### 9.1. Caching không chỉ có `200`

Một số status code có khả năng cache theo semantics áp dụng, bao gồm cached redirects và negative responses. Không suy “chỉ 200 mới cache được”; cũng không suy “mọi status được liệt kê mặc nhiên fresh trong một giờ”.

| Trường hợp | Vấn đề storing | Vấn đề reuse |
| --- | --- | --- |
| GET `200` public | Có thể lưu nếu đủ điều kiện | Phải matching và fresh/validated |
| GET `404` | Có thể được negative-cache theo rules | Cẩn thận tài nguyên mới được tạo vẫn có cached 404 |
| `301` / `308` redirect | Redirect response có thể cache | Freshness/Location phải còn đúng; follow redirect tạo request mới |
| `206 Partial Content` | Cache partial representation có các điều kiện chặt | Không ghép các ranges của hai representations khác version |
| `304 Not Modified` | Validation result không có content | Cập nhật/reuse stored response matching |
| `204 No Content` | Không có body, có thể có caching semantics | Không parse JSON; đáp đúng semantics |
| `401` / `403` | Quyền và error body có thể theo user | Không tự shared-cache dưới URL chung |
| `503` / `504` | Lỗi upstream theo semantics | Không tự tái sử dụng stale nếu directives/policy cấm |

### 9.2. Cached redirect khác response của URL đích

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/docs
Cache-Control: public, max-age=3600

```

Một cache có thể lưu **redirect response**. Client follow `Location` sẽ thực hiện **HTTP request mới** tới target URI khác; method/credentials/cache policy cho destination phải xét riêng. Nếu redirect target đổi sớm, stored redirect còn fresh có thể tiếp tục dẫn clients tới đích cũ.

### 9.3. Mutation và invalidation

Giả sử client từng GET `/v1/products/42` rồi gửi:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"price":199}
```

Khi một cache **được request unsafe method đi qua** và nhận non-error response thích hợp, HTTP có **invalidation rules** cho stored responses của target URI và một số URI liên quan theo các điều kiện. Nhưng:

- Không có bảo đảm mọi cache trong cả Internet sẽ tự biết thay đổi dữ liệu nếu mutation không đi qua chúng.
- Purge CDN không buộc browser local cache xóa ngay.
- DB update không tự đổi ETag nếu server làm validator sai.
- Nếu API yêu cầu “read-your-writes” mạnh, phải thiết kế cách đảm bảo clients nhìn thấy dữ liệu mới ngoài việc hy vọng TTL ngắn.

### 9.4. Cached response phải tuân semantics của request mới

Một GET có `Range`, `If-None-Match` hoặc những conditional fields khác có thể yêu cầu response `206`, `304` hoặc `200` theo các điều kiện tương ứng. Cache không được chỉ trả lại body cũ mà bỏ qua request semantics.

Tương tự, HEAD request không cần một response body GET đã lưu; một caching implementation đúng phải tạo response phù hợp **HEAD** (metadata, không content) nếu dùng stored response được phép. Không nhầm “GET và HEAD có cùng URI” thành “đều gửi body giống nhau”.

### 9.5. HTTP/2 và HTTP/3 không bỏ qua các điều kiện

HTTP/1.1 có text request/headers, HTTP/2 có `:method`/`:authority`/`:status` cùng HEADERS/DATA, HTTP/3 có QUIC streams và QPACK. Những khác biệt framing/transport **không cho phép shared cache bỏ qua `private`, `no-store` hoặc `Vary`**.

Cũng vậy, **HTTP connection reuse** có thể khiến request nhanh hơn nhưng vẫn phải gửi đến origin; **response reuse** mới có thể tránh origin exchange. Khi đánh giá hit ratio, cần phân biệt các cơ chế.
## 10. Quan sát một response có được lưu hoặc tái sử dụng không

**Response header không tự chứng minh cache HIT.** Nó cho biết khả năng và hạn chế; việc cache thực sự store hay reuse phải được quan sát tại cache tier tương ứng.

### 10.1. Những tín hiệu quan trọng

| Tín hiệu | Phục vụ quyết định nào? | Điều không suy ra được |
| --- | --- | --- |
| `Cache-Control: no-store` | **Store:** cấm lưu theo semantics | Dữ liệu không tồn tại ở logs hoặc application state |
| `Cache-Control: private` | **Store:** shared cache không được lưu | Browser chắc chắn đã cache |
| `Cache-Control: public` | **Store:** có thể cho shared caching khi đủ điều kiện | Dữ liệu đúng là public, CDN chắc chắn HIT |
| `Cache-Control: no-cache` | **Reuse:** phải validate trước khi reuse | Không được lưu |
| `max-age`/`s-maxage` | **Reuse:** freshness lifetime | Response còn fresh tính từ lúc client vừa nhận, bỏ qua `Age` |
| `Date`/`Age` | **Reuse:** góp phần tính current age | Server mất từng ấy giây xử lý |
| `ETag`/`Last-Modified` | **Revalidation:** chọn conditional request | Cache đã revalidate |
| `Vary` | **Reuse:** xác định secondary matching | Server đã phân quyền đúng |
| `Cache-Status` | Quan sát cache behavior nếu triển khai | Mọi cache tier đều có chung header |
| `Via`/vendor `X-Cache` | Dấu vết intermediary/implementation | Một status `HIT` có nghĩa giống nhau ở mọi nhà cung cấp |
| Browser DevTools cache source | Phân biệt local HIT với network transfer | CDN có HIT ở cùng lần đó |
| Origin access logs | Xem request nào thực tới origin | Không có origin log chắc chắn do cache HIT |

### 10.2. Ba lệnh curl, ba câu hỏi khác nhau

Giả sử bạn được phép gọi `https://example.com/` (địa chỉ dùng trong tài liệu, output phụ thuộc thực tế).

**Kiểm tra response headers (GET):**

```bash
curl -i https://example.com/
```

**Yêu cầu HEAD thay vì GET:**

```bash
curl -I https://example.com/
```

`-I` thật sự gửi `HEAD`; không mặc định HEAD có cùng đường xử lý hoặc cached behavior với GET.

**Đo TTFB và transfer time:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:** dùng `curl.exe` để tránh alias `curl` của một số bản PowerShell:

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} protocol=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

**Không kết luận**: hai lần chạy curl đều `200` và lần hai nhanh hơn thì đã có HTTP cache HIT. Tốc độ có thể khác do network, TLS session resumption, proxy pool, server load hoặc cache tier khác. `curl` thông thường **không tự giữ response cache** giữa các lần chạy như trình duyệt.

### 10.3. Gửi `If-None-Match` không phải tạo cache tự động

Giả sử một endpoint thật đã trả `ETag: "v7"`. Bạn có thể gửi:

```bash
curl -i -H 'If-None-Match: "v7"' \
  https://example.com/catalog
```

Server có thể trả `304` nếu ETag phù hợp và representation chưa đổi. Tuy nhiên `curl` không tự lấy ra body cũ cho bạn sau `304`; cần một cache implementation/client code **đã lưu representation** và có khả năng reuse hợp lệ. Địa chỉ `/catalog` chỉ là minh họa, không khẳng định endpoint này tồn tại trên `example.com`.

### 10.4. Browser DevTools để quan sát private cache

Một quy trình:

1. Mở DevTools → **Network**, không bật **Disable cache** khi muốn quan sát bình thường.
2. Chọn static asset cacheable; ghi `Cache-Control`, `Vary`, `Age`, `ETag`, transferred size và source.
3. Tải lại khi entry còn fresh; xem có dấu hiệu “from memory cache/disk cache” hay không.
4. Thử reload thường/hard reload và quan sát request directives/conditional headers; browser behavior có thể khác theo version.
5. Nếu có CDN, ghi cache status ở edge cho request browser **thực sự gửi qua mạng**, đối chiếu origin access log.
6. Với endpoint private/no-store, kiểm thử bằng tài khoản giả lập và tuyệt đối không chia sẻ token/log chứa dữ liệu nhạy cảm.

Service workers, bfcache, browser cache partitioning và connection reuse có thể làm số đo khác nhau. Đừng coi mọi loại cache của browser là **HTTP cache tự động**.

### 10.5. KPI tách storage và reuse

- **Store rate / eligibility:** bao nhiêu responses có thể lưu, bao nhiêu thực sự lưu được?
- **Fresh HIT ratio:** bao nhiêu requests matching được trả ngay mà không gọi upstream?
- **Revalidation rate và 304 ratio:** bao nhiêu requests cần upstream validation, bao nhiêu tránh tải lại body?
- **Byte hit ratio:** bao nhiêu bytes được phục vụ từ stored data theo định nghĩa cache?
- **Origin request offload:** bao nhiêu origin exchanges bị loại bỏ, tính cả tác động của cache tiers?
- **Latency p50/p95/p99:** TTFB, total download theo cache status và response size.
- **Eviction/expiry:** entry bị xóa vì quota khác entry stale nhưng còn giữ body.

Nếu GET profile có `no-store` và CDN HIT bằng 0, đó là **kết quả an toàn mong muốn**, không phải lỗi cần tăng hit ratio.

## 11. Lab Java: bốn chính sách store/reuse khác nhau

Lab dùng **JDK 11+** với `com.sun.net.httpserver.HttpServer`, bind `127.0.0.1:8093`. Đây là **origin server minh họa**, không phải caching proxy hoặc một implementation đầy đủ của RFC HTTP caching.

Bốn endpoints:

| Endpoint | Response policy | Điều cần thấy |
| --- | --- | --- |
| `GET /public` | `public, max-age=30, s-maxage=120` + `Vary: Accept-Language` + ETag | Có thể lưu ở cả private/shared; variant phải match |
| `GET /revalidate` | `public, no-cache` + ETag | Có thể lưu, nhưng muốn reuse phải validate |
| `GET /private` | `private, max-age=30` + `Vary: Authorization` | Private cache có thể lưu; shared không được lưu |
| `GET /no-store` | `no-store` | HTTP cache không được lưu |

Cảnh báo: `Bearer demo-a` và `demo-b` là hai **chuỗi giả lập** trong bài tập, không phải authentication production. Lab không có HTTPS, authorization thật, rate limiting, broker, database hoặc storage bền vững. Chỉ chạy trên loopback, không dùng dữ liệu thật.

### 11.1. Code `CacheStoreReuseLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;

public class CacheStoreReuseLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8093), 0);
        server.createContext("/", CacheStoreReuseLab::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8093");
    }

    private static void handle(HttpExchange exchange)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(exchange, 405, "{\"error\":\"use_get\"}");
                return;
            }

            String path = exchange.getRequestURI().getPath();
            switch (path) {
                case "/public":
                    publicCatalog(exchange);
                    break;
                case "/revalidate":
                    mustValidate(exchange);
                    break;
                case "/private":
                    privateProfile(exchange);
                    break;
                case "/no-store":
                    noStore(exchange);
                    break;
                default:
                    exchange.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(exchange, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            exchange.close();
        }
    }

    private static void publicCatalog(HttpExchange exchange)
            throws IOException {
        String acceptLanguage = exchange.getRequestHeaders()
                .getFirst("Accept-Language");
        boolean vi = acceptLanguage != null
                && acceptLanguage.toLowerCase(Locale.ROOT)
                                 .startsWith("vi");
        String etag = vi ? "\"catalog-vi-v1\"" : "\"catalog-en-v1\"";
        String json = vi
                ? "{\"title\":\"Danh muc\",\"items\":[]}"
                : "{\"title\":\"Catalog\",\"items\":[]}";

        exchange.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30, s-maxage=120");
        exchange.getResponseHeaders().set(
                "Vary", "Accept-Language");
        exchange.getResponseHeaders().set("ETag", etag);

        if (etag.equals(exchange.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            exchange.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(exchange, 200, json);
    }

    private static void mustValidate(HttpExchange exchange)
            throws IOException {
        String etag = "\"always-validate-v1\"";
        exchange.getResponseHeaders().set(
                "Cache-Control", "public, no-cache");
        exchange.getResponseHeaders().set("ETag", etag);

        if (etag.equals(exchange.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            exchange.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(exchange, 200, "{\"mode\":\"must_validate\"}");
    }

    private static void privateProfile(HttpExchange exchange)
            throws IOException {
        String token = exchange.getRequestHeaders()
                .getFirst("Authorization");
        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(exchange, 401, "{\"error\":\"unauthorized_demo\"}");
            return;
        }

        exchange.getResponseHeaders().set(
                "Cache-Control", "private, max-age=30");
        exchange.getResponseHeaders().set(
                "Vary", "Authorization");
        sendJson(exchange, 200,
                "{\"user\":\"" + user + "\",\"profile\":\"demo\"}");
    }

    private static void noStore(HttpExchange exchange)
            throws IOException {
        exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");
        sendJson(exchange, 200, "{\"value\":\"demo-sensitive\"}");
    }

    private static void sendJson(
            HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

Chạy trong terminal của người học:

```bash
javac CacheStoreReuseLab.java
java CacheStoreReuseLab
```

Nếu JDK modular environment cần, thêm `--add-modules jdk.httpserver` khi compile/run theo cấu hình. Nếu cổng 8093 bị chiếm, đổi port trong source và các URL thử.

### 11.2. Điều lab chứng minh và không chứng minh

Code origin có thể trả `304` khi `If-None-Match` **bằng chính xác một ETag của lab**. Đây là deliberately simplified conditional parser. HTTP production phải xử lý danh sách ETags, weak comparisons, wildcard `*`, preconditions precedence, method semantics và representation selection chính xác.

Lab **không triển khai một cache**. Nó không tự quyết định browser/CDN thực sự store response hoặc HIT. `Cache-Control` là lời hướng dẫn theo giao thức, còn cache thực hiện lưu/reuse mới là nơi cần kiểm chứng implementation.

`Content-Length` được server library xác định từ `bytes.length` khi gửi body; `304` dùng no-body path. Không lấy số ký tự Unicode hay số lần socket read làm content framing chuẩn.
## 12. Thực hành bốn nhánh: store, validate, deny và variant mismatch

Khi Java lab đang chạy, mở terminal khác. Dùng **`curl.exe` trên Windows PowerShell** để tránh alias `curl` của một số versions.

### 12.1. Public response: được xét lưu, nhưng chưa chứng minh HIT

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8093/public

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8093/public
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8093/public"
curl.exe -i -H "Accept-Language: en" "http://127.0.0.1:8093/public"
```

Kỳ vọng:

- Cả hai có HTTP `200 OK` và `Cache-Control: public, max-age=30, s-maxage=120`.
- Response vi có `ETag: "catalog-vi-v1"`; en có `ETag: "catalog-en-v1"`.
- `Vary: Accept-Language` báo rằng không được tự chọn body vi cho request en.
- Đây là **hai exchanges tới origin lab**; không có CDN trong kiến trúc, nên không thể đo shared cache HIT từ hai lệnh này.

### 12.2. `no-cache`: được lưu nhưng không được reuse trước validation

**Linux/macOS:**

```bash
# Lần đầu: response 200, body và ETag
curl -i http://127.0.0.1:8093/revalidate

# Conditional GET: response 304 vì ETag đúng
curl -i -H 'If-None-Match: "always-validate-v1"' \
  http://127.0.0.1:8093/revalidate
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8093/revalidate"
curl.exe -i -H 'If-None-Match: "always-validate-v1"' "http://127.0.0.1:8093/revalidate"
```

**Giải thích cặn kẽ:**

- `Cache-Control: public, no-cache` không cấm store.
- Để một cache tuân thủ reuse stored body cho request sau, **cần validation thành công**.
- Lab đáp `304` vì validator khớp; body `304` không phải body JSON rỗng cần parse.
- `curl` **không tự lưu representation** giữa hai commands. Bạn tự gửi ETag trong command thứ hai; nó là phép thử **conditional request**, chưa phải HTTP caching end-to-end.
- Khi một cache thật nhận `304` và đang giữ stored body phù hợp, nó cập nhật metadata rồi mới reuse theo rules.

### 12.3. `private`: cùng URI nhưng hai users

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8093/private

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8093/private

curl -i http://127.0.0.1:8093/private
```

Trên Windows, đổi thành `curl.exe` và dùng double quotes cho URL/headers theo ví dụ ở phần trước.

Kỳ vọng:

| Request | Status | Policy | Ý nghĩa |
| --- | --- | --- | --- |
| `Bearer demo-a` | `200` | `private, max-age=30` | Response của A, shared cache không được lưu |
| `Bearer demo-b` | `200` | `private, max-age=30` | Response của B, shared cache không được lưu |
| Không bearer | `401` | `no-store` | Response từ chối, không lưu ở HTTP cache |

`Vary: Authorization` hỗ trợ matching trong những caches **được phép lưu** response, **không làm cho `private` thành public**. Ví dụ này tuyệt đối không mô tả một mô hình authentication production.

### 12.4. `no-store`: không được tạo stored response

```bash
curl -i http://127.0.0.1:8093/no-store
```

Response có:

```http
Cache-Control: no-store
```

Dù content body ổn định trong lab, một HTTP cache tuân thủ **không được lưu** nó chỉ vì method GET và status `200`. HTTP cache không đánh giá “nội dung này không đổi” để override `no-store`.

### 12.5. Request `Cache-Control: no-store` cũng liên quan storing

```bash
curl -i -H 'Cache-Control: no-store' \
  http://127.0.0.1:8093/public
```

Origin vẫn có thể trả `200` cùng `Cache-Control: public, max-age=30, s-maxage=120`, vì lab **không triển khai cache**. Nhưng request directive `no-store` có nghĩa cache tuân thủ **không được lưu request/response của exchange đó** theo semantics. Không nói rằng origin đã bị buộc trả `Cache-Control: no-store`: request và response Cache-Control nằm ở **hai thông điệp khác nhau**.

### 12.6. Expected result matrix

| Bài thử | Có thể store ở browser? | Có thể store ở shared CDN? | Có thể reuse trực tiếp không? |
| --- | --- | --- | --- |
| `/public` GET bình thường, variant matching | Có thể | Có thể | Chỉ nếu entry stored, fresh, không bị directive khác buộc validate |
| `/public` GET vi nhưng stored variant en | Stored en vẫn tồn tại | Stored en vẫn tồn tại | **Không dùng en cho vi** khi `Vary` không matching |
| `/revalidate` GET đầu | Có thể | Có thể | **Không** trước successful validation khi dùng lại |
| `/revalidate` GET conditional, nhận `304` | Có thể update stored entry | Có thể update stored entry | Có thể dùng body cũ đúng validator |
| `/private` bearer A | Có thể | **Không** | Browser phải match đúng request context/policy |
| `/no-store` | **Không** | **Không** | Không có stored entry hợp lệ |
| `/public` request gửi `no-store` | Không cho response của exchange này vào cache | Không cho response của exchange này vào cache | Không dùng storage kết quả exchange này để đáp request sau |

**Chú ý:** “Có thể store” trong bảng vẫn phải đáp ứng đầy đủ conditions, storage policy và không bị hạn chế bổ sung. Một response có thể được phép lưu nhưng thực tế bị bỏ qua do cache không hỗ trợ, hết quota hoặc bị cấu hình bypass.

## 13. Java HttpClient: mô phỏng manual validation chứ không tự có HTTP cache

Java 11+ `java.net.http.HttpClient` có connection pooling và HTTP/1.1/2 support theo client/server, nhưng **không tự cung cấp một persistent HTTP response cache kiểu browser** chỉ vì đã tạo object `HttpClient`. Đoạn sau tự lưu một body và ETag trong biến ứng dụng, rồi thực hiện conditional GET.

Tạo file `ManualValidationClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualValidationClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "http://127.0.0.1:8093/revalidate");

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                firstRequest, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String storedBody = first.body();
        String etag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("Initial status: " + first.statusCode());
        System.out.println("Stored ETag: " + etag);
        System.out.println("Stored body: " + storedBody);

        HttpRequest validationRequest = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> next = client.send(
                validationRequest, HttpResponse.BodyHandlers.ofString());

        if (next.statusCode() == 304) {
            System.out.println("304: reuse previous stored body");
            System.out.println(storedBody);
        } else if (next.statusCode() == 200) {
            storedBody = next.body();
            System.out.println("200: new representation");
            System.out.println(storedBody);
        } else {
            System.out.println("Unexpected status: "
                    + next.statusCode());
        }
    }
}
```

Chạy:

```bash
javac ManualValidationClient.java
java ManualValidationClient
```

**Giới hạn và bài học:**

1. Biến `storedBody` và `etag` là manual storage của **chính code**, không phải một cache chuẩn.
2. `304` không chứa content JSON mới; program in lại `storedBody`.
3. Nếu server đổi resource và ETag, nó phải trả `200` cùng representation mới theo condition; code cần update cả ETag/metadata để thực sự có cache hợp lệ (đoạn demo chỉ in body mới).
4. Một HTTP cache production còn cần `Vary`, `Date`/`Age`, freshness, status/method, `Authorization`, `no-store`, content coding, eviction, validators và concurrency control. Không copy demo hai biến thành HTTP cache cho nhiều users.
5. Dùng cùng một `HttpClient` có thể tái sử dụng connection, nhưng request thứ hai **vẫn đi qua network tới server lab**. Connection reuse không phải response reuse.
6. Server lab xử lý ETag bằng exact string equality cho **một validator**, không hỗ trợ đầy đủ weak/list/wildcard; đó là giới hạn được công bố để tránh nhầm protocol production.

### 13.1. Nếu cần một cache thực sự

Để kiểm chứng cache HIT và behavior khác giữa private/shared, phải dùng browser HTTP cache hoặc triển khai/đặt một **caching proxy được phép** ở trước origin lab. Khi đó kiểm tra telemetry của từng layer, ví dụ `Cache-Status` nếu có hoặc vendor HIT/MISS logs, rồi đối chiếu origin access log. Không tuyên bố `curl -i` đơn thuần đã tạo shared cache vì response có `public`.
## 14. Case study: vì sao “đã lưu” vẫn có thể “không được trả”?

### 14.1. Response có ETag nhưng `no-store`

```http
HTTP/1.1 200 OK
Cache-Control: no-store
ETag: "secret-v1"
Content-Type: application/json

{"note":"demo"}
```

**Phân tích:** `ETag` chỉ là validator; nó không hợp thức hóa việc store một response bị `no-store` cấm. Một cache HTTP tuân thủ không tạo stored entry cho exchange ấy.

### 14.2. `no-cache` vẫn tiết kiệm byte khi 304

Browser có một response `Cache-Control: private, no-cache` và `ETag: "profile-v3"` đã lưu. GET sau revalidate và origin trả `304`.

**Phân tích:** **Store được** tại private cache, **reuse phải validate trước**. Khi validation hợp lệ, có thể dùng stored body cũ và tránh tải lại toàn bộ. Shared cache vẫn không được lưu vì có `private`.

### 14.3. Fresh public entry nhưng khác ngôn ngữ

CDN giữ `/catalog` tiếng Việt, `max-age=300` còn hiệu lực, response có `Vary: Accept-Language`. Request mới gửi `Accept-Language: en`.

**Phân tích:** Entry vẫn fresh nhưng **không matching** request. Không được trả bản tiếng Việt chỉ vì cùng URL; phải tìm variant en hoặc hỏi upstream.

### 14.4. Browser stale, CDN còn fresh

Origin phát `Cache-Control: public, max-age=60, s-maxage=600`. CDN gửi response với `Age: 120`.

**Phân tích:** CDN có thể còn fresh theo `s-maxage` trong khi browser coi response stale theo `max-age`. Không reset tuổi về 0 khi chuyển từ CDN sang browser. Một GET/revalidation mới có thể do CDN đáp mà không cần origin.

### 14.5. Request `no-cache` gặp stored entry đang fresh

CDN có entry `max-age=300` tuổi 20 giây, nhưng client gửi `Cache-Control: no-cache`.

**Phân tích:** Cache phải xét directive **trong request** và validation semantics, không thể chỉ nhìn TTL response rồi trả entry chưa validated. Đây **không phải lệnh purge cache**; entry có thể vẫn được giữ.

### 14.6. CDN có HIT với hồ sơ người dùng A

Một caching proxy được cấu hình bỏ qua `Cache-Control: private` và lưu `GET /v1/me` theo URL. User B gọi cùng URL, nhận body A.

**Phân tích:** Vi phạm cả store/reuse và ranh giới user, là sự cố bảo mật. Dừng cached route, purge entries, điều tra phạm vi ảnh hưởng, sửa auth/cache policy và test nhiều identities.

### 14.7. Server đổi body nhưng quên đổi ETag

Origin sửa JSON phiên bản 7 thành 8 nhưng vẫn phát ETag `"v7"`. Cache revalidate stored v7 rồi nhận `304` sai.

**Phân tích:** Cache có thể tiếp tục dùng body stale vì origin cung cấp validator sai. Phải cập nhật ETag/version đúng khi representation đổi; cache không tự biết dữ liệu ở DB đã thay.

### 14.8. Cached `404` sau khi file được tạo

Client GET `/reports/42` trước khi job xong, origin trả `404` và cache lưu theo quy tắc. Vài giây sau file xuất hiện nhưng cache vẫn trả negative response còn fresh.

**Phân tích:** Status 404 có thể có caching semantics; nếu resource được tạo sau, cần TTL thấp, invalidation hoặc một job-status contract rõ. Đừng suy cached 404 nghĩa origin hiện tại chắc chắn chưa có file.

### 14.9. `301` hoặc `308` vẫn chuyển tới đích cũ

Origin từng trả cached redirect `Location: /old-target`, sau đó chuyển sang đích khác.

**Phân tích:** **Redirect response** có thể là stored response. Cache được phép reuse khi đủ điều kiện, còn client follow tạo HTTP request mới tới đích. Cần freshness và kế hoạch rollback/invalidation.

### 14.10. Shared HIT nhưng file vẫn tải lâu

CDN fresh HIT tệp 500 MB với TTFB tốt nhưng mạng client chậm.

**Phân tích:** Shared caching tránh origin transfer, không loại bỏ bytes truyền CDN→client. Phải đo TTFB **và** total download; cân nhắc HTTP Range/`206` đúng conditions thay vì chỉ tăng TTL.

### 14.11. Stale entry `must-revalidate` khi origin down

Entry quá hạn freshness, response có `must-revalidate`, upstream hiện mất kết nối.

**Phân tích:** Không được dùng bản stale như fresh khi chưa successful validation. Việc cache còn giữ body trên disk không tạo quyền reuse.

### 14.12. Curl đo nhanh trên HTTP/3 dù response `no-store`

Client dùng QUIC/HTTP/3 tới CDN và nhận `200` trong 40 ms; response có `Cache-Control: no-store`.

**Phân tích:** Kết nối/route nhanh **không chứng minh cache HIT**. HTTP/3 không thay đổi điều kiện store/reuse, phải kiểm tra telemetry của cache thực.

## 15. Câu hỏi tự kiểm tra

### Câu 1. Cache đã lưu response thì GET sau luôn được phép lấy ra?

**Không.** Phải matching method/URI/`Vary`, đúng quyền và fresh hoặc successful validation/ngoại lệ stale hợp lệ.

### Câu 2. `no-cache` có nghĩa “không lưu”?

**Không.** Có thể lưu nhưng phải validate trước reuse.

### Câu 3. `no-store` có thể bị ghi đè bởi `max-age=3600`?

**Không.** Không được store response bị cấm lưu chỉ vì nó có TTL khác.

### Câu 4. `private` cho phép CDN lưu response cho đúng một user?

**Không theo ngữ nghĩa shared HTTP cache thông thường.** `private` ngăn shared cache lưu full response; private browser cache có thể lưu nếu đủ điều kiện.

### Câu 5. `public` bảo đảm dữ liệu không có PII?

**Không.** Đây là caching directive, không phải kết quả audit bảo mật.

### Câu 6. `Vary: Accept-Language` có nghĩa cache được dùng bản vi cho request en?

**Không.** Nó yêu cầu matching variant theo field ấy.

### Câu 7. `Vary: *` nghĩa là tự động cache mọi request header combination?

**Không.** Nó ngăn lựa chọn stored response như matching variant thông thường.

### Câu 8. `ETag` là một TTL?

**Không.** ETag là validator để revalidation, không phải freshness lifetime.

### Câu 9. `304 Not Modified` có JSON body mới?

**Không.** Cache dùng stored body phù hợp sau khi validation hợp lệ.

### Câu 10. Fresh response có `no-cache` vẫn reuse ngay được?

**Không.** Validation vẫn bắt buộc trước reuse.

### Câu 11. Stale response có `must-revalidate` được trả khi origin down?

**Không tùy tiện.** Phải thành công với validation theo ràng buộc của directive.

### Câu 12. `404 Not Found` có thể cache?

**Có thể** theo điều kiện áp dụng, nhưng cần cẩn trọng với tài nguyên được tạo sau.

### Câu 13. `Set-Cookie` tự động cấm mọi HTTP cache lưu response?

**Không có quy tắc chung tuyệt đối như vậy.** Vendor policy có thể hạn chế; dữ liệu riêng cần explicit policy phù hợp.

### Câu 14. Request `Cache-Control: no-store` bắt origin phải phát response `no-store`?

**Không.** Request directive ràng buộc hành vi cache của exchange, không tự sửa response header.

### Câu 15. Browser HIT và CDN HIT đều bỏ client–CDN network transfer?

**Không.** Browser HIT có thể không ra mạng; CDN HIT vẫn truyền response tới browser.

### Câu 16. HTTP/2 connection reuse có nghĩa response reuse?

**Không.** Connection pooling là transport-level; response caching là HTTP content-level.

### Câu 17. `Age: 90` với `max-age=60` nghĩa browser có thêm 60 giây từ lúc nhận?

**Không.** Response đã có tuổi, browser phải xét current age.

### Câu 18. Gửi thủ công `If-None-Match` qua curl chứng minh curl đã lưu body?

**Không.** Đó là conditional request; code/caching layer cần giữ body và metadata riêng.

### Câu 19. Shared caching dữ liệu theo tenant an toàn chỉ nhờ `Vary: Authorization`?

**Không.** Cần kiểm soát eligibility, identity, key, backend authorization và isolation; mặc định nên private/no-store khi chưa chứng minh an toàn.

### Câu 20. Purge CDN xóa được browser local cache?

**Không bảo đảm.** Mỗi cache tier có lifecycle riêng; versioned URLs hữu ích cho immutable assets.

### Câu 21. Response cacheable chắc chắn được cache lưu?

**Không.** Cache có thể bỏ vì dung lượng, policy hoặc capability.

### Câu 22. Cache entry còn trên disk nghĩa nó được reuse ngay?

**Không.** Entry stale hoặc `no-cache` có thể cần successful validation trước reuse.
## 16. Checklist vận hành theo thứ tự STORE → REUSE

### 16.1. Khi response mới đến: kiểm tra STORE

1. **Cache tier:** đây là private browser cache hay shared CDN/reverse proxy?
2. **Method:** request method được hiểu và có semantics caching phù hợp không?
3. **Final status:** status code có thuộc những trường hợp cho phép caching theo điều kiện áp dụng không?
4. **Request directive:** có `Cache-Control: no-store` cấm lưu exchange này không?
5. **Response directive:** có `Cache-Control: no-store` không?
6. **Private/shared:** shared cache có gặp response `private` không?
7. **Authorization:** request có `Authorization` đòi hạn chế shared caching không?
8. **Nội dung:** response có cookie, tài khoản cá nhân, tenant scope hoặc token cần `private/no-store` không?
9. **Căn cứ cacheability:** có explicit directive, Expires hoặc status/heuristic cho phép phù hợp không?
10. **Biến thể:** `Vary`, URI/query và content negotiation có được phản ánh đúng không?
11. **Implementation:** cache có thể lưu nhưng bị quota, kích thước, vendor policy hoặc bypass rule ngăn không?
12. **Bằng chứng:** đã có telemetry xác nhận entry thật sự được lưu chưa, hay mới chỉ thấy response `public`?

### 16.2. Khi request mới đến: kiểm tra REUSE

1. Stored response có matching **method và target URI** không?
2. `Vary`, scheme, authority, query và partition có matching request mới không?
3. Credentials/identity/tenant có khiến response không phù hợp người nhận không?
4. Request có `no-cache`, `max-age`, `min-fresh` hoặc preconditions riêng không?
5. Stored response có `no-cache` hoặc directive buộc validation không?
6. `current_age` còn trong freshness theo `max-age`/`s-maxage`/`Expires` không?
7. Nếu fresh, đã đủ điều kiện reuse trực tiếp chưa?
8. Nếu stale, có một **ngoại lệ stale được phép** hay phải validate/fetch mới?
9. Nếu cần validation, có `ETag`/`Last-Modified` usable không?
10. `304` có áp dụng đúng stored representation và metadata đã được cập nhật chưa?
11. Nếu upstream trả representation mới, đã kiểm tra lại **điều kiện STORE** chưa?
12. Nếu request là HEAD, Range hoặc conditional, response cache tạo ra có đúng semantics không?
13. Nếu body transfer thất bại, có tránh đánh dấu một response chưa hoàn chỉnh là cache HIT thành công không?
14. Cache tier có logs/`Cache-Status`/DevTools chứng minh HIT, MISS hay revalidation thực tế không?

### 16.3. Bảng chọn policy cho những endpoint phổ biến

| Loại nội dung | Response policy tham khảo | Điều kiện store | Điều kiện reuse |
| --- | --- | --- | --- |
| JS/CSS với hash trong URL | `public, max-age=31536000, immutable` | Có thể private/shared | Fresh và đúng URL; đổi URL khi bytes đổi |
| Catalog công khai | `public, max-age=30, s-maxage=300, Vary: Accept-Language` | Có thể private/shared | Đúng variant và freshness/validation |
| Profile ít nhạy cảm | `private, max-age=30` | Có thể private, **không shared** | Matching đúng ngữ cảnh browser và còn fresh |
| Profile cần cập nhật mỗi lượt | `private, no-cache` + ETag | Private có thể lưu | Phải validate trước reuse |
| Số dư hoặc token | `no-store` | Không lưu ở HTTP caches | Không có stored response hợp lệ |
| Public JSON luôn validation | `public, no-cache` + ETag | Có thể private/shared | Validation trước reuse |
| `404` negative caching có chủ đích | TTL phù hợp + kiểm soát cập nhật | Có thể nếu đủ điều kiện | Tránh cached 404 che tài nguyên vừa tạo |
| `Vary: *` | Tùy mọi điều kiện storage khác | Không suy mặc nhiên cấm store | Không được chọn lại như matching variant thông thường |
| Entry stale `must-revalidate` | Có thể còn ở storage | Không phải vấn đề xóa entry | Không reuse trước successful validation |

Mọi ô “có thể” đều hàm ý **phải thỏa các điều kiện HTTP và policy cụ thể**, không phải cache được phép bỏ qua bảo mật.

### 16.4. Điều tra cache trả sai dữ liệu

1. Tạm ngừng cached route nghi vấn/purge theo runbook; ưu tiên **tính đúng và bảo mật**.
2. So sánh origin trực tiếp, CDN edge, browser local cho **cùng request identity và URI**.
3. Kiểm tra key/`Vary`/query/authority và các inputs chưa được kiểm soát.
4. Kiểm tra `private`/`no-store` có bị CDN rule override không.
5. Kiểm tra ETag/Last-Modified thay đổi đúng khi representation đổi không.
6. Tìm cached `301`/`308` và `404` có TTL gây stale không.
7. Xem browser logout/switch user và multi-tenant isolation.
8. Viết regression tests với nhiều users, variants, requests và statuses.

### 16.5. Điều tra cache không đủ nhanh

Đo riêng **fresh HIT, stale revalidation, MISS, bypass, response body bytes, origin request offload, TTFB và p95/p99**. Có thể entry store nhiều nhưng không có requests matching; cũng có thể CDN HIT mà client vẫn tải file lớn lâu. Không quy kết tốc độ có được từ TCP/TLS/QUIC reuse là HTTP cache HIT.

## 17. Tổng kết: hai quyết định theo đúng thứ tự

**Điều kiện lưu (store)** xác định một HTTP response có được đặt vào cache này không. Nó chịu ảnh hưởng của request method, response status, request/response cache directives, private/shared scope, authorization, dữ liệu cá nhân và policy implementation. **Response cacheable không có nghĩa cache đã lưu thật.**

**Điều kiện tái sử dụng (reuse)** xác định có thể trả stored response nào cho request hiện tại. Nó yêu cầu đúng method/URI/`Vary`, đúng phạm vi quyền, đủ freshness hoặc successful validation, cùng các ràng buộc stale và message semantics. **Stored response không đồng nghĩa có thể dùng ngay.**

Những nguyên tắc cần ghi nhớ:

- **`no-store` cấm lưu; `no-cache` cho phép lưu trong điều kiện phù hợp nhưng buộc validation trước reuse.**
- **`private` ngăn shared caching; `public` không tự bảo đảm dữ liệu thật sự công khai.**
- **Entry fresh nhưng sai URI/variant/identity không được reuse.**
- **Entry stale có thể còn trong storage để revalidate; `304` không gửi body JSON mới.**
- **`max-age`, `s-maxage`, `Date` và `Age` tạo ngữ nghĩa tuổi**, không reset TTL mỗi khi đi qua một hop.
- **Stale chỉ được dùng trong điều kiện cho phép; `must-revalidate` và request `no-cache` phải được tôn trọng.**
- **Browser HIT, CDN HIT, connection reuse và application cache là những cơ chế khác nhau.**
- **HTTP/1.1, HTTP/2 và HTTP/3 không thay đổi quy tắc store/reuse cốt lõi.**
- **Cacheability khác actual storage; storage khác reuse.** Cần đo và kiểm chứng cả hai.

Để tối ưu mà không tạo lỗi, luôn hỏi lần lượt: **“Phản hồi này có được lưu tại cache này không?”** và **“Phản hồi đã lưu có được dùng để đáp request cụ thể này ngay lúc này không?”**. Khi trả lời rõ hai câu hỏi, bạn có thể giảm độ trễ và giảm tải origin mà vẫn tránh stale data, sai representation và rò rỉ thông tin trong hành trình HTTP client–server.
