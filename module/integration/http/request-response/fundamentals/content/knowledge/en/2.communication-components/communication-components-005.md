# Bộ nhớ đệm (cache) ở trình duyệt, máy chủ trung gian và ứng dụng

Trong một hành trình HTTP request–response, không phải lần `GET` nào cũng đi đến origin server và không phải mỗi lần server cần dữ liệu đều phải truy vấn database. **Cache (bộ nhớ đệm)** giữ lại dữ liệu đã có để phục vụ những yêu cầu tiếp theo nhanh hơn, giảm băng thông và giảm tải cho các tầng phía sau.

Tuy nhiên, “cache” không phải một thành phần duy nhất. Cùng một request có thể đi qua **HTTP cache riêng của trình duyệt**, **shared cache ở CDN/reverse proxy**, rồi đến **cache nội bộ hoặc phân tán của ứng dụng**. Ba lớp này khác nhau về chủ thể quản lý, cách nhận biết dữ liệu còn hợp lệ và rủi ro bảo mật. Hiểu ranh giới từng lớp là điều kiện để dùng đúng URL, method, status code, header, body, redirect và content negotiation trong giao tiếp HTTP.

## 1. Ba nơi có thể lưu dữ liệu tạm

| Lớp cache | Lưu ở đâu? | Đơn vị dữ liệu thường được lưu | Ai kiểm soát? | Ví dụ |
| --- | --- | --- | --- | --- |
| **Browser HTTP cache** (*private cache*) | Trên thiết bị/client, có thể dùng RAM hoặc đĩa | HTTP response hoặc representation cùng metadata cần thiết | Trình duyệt, chính sách HTTP và cấu hình request/response | CSS, ảnh, JSON công khai |
| **Intermediary/shared HTTP cache** | CDN edge, caching reverse proxy, caching gateway | HTTP response có thể dùng chung cho nhiều client theo quy tắc cache | Trung gian, origin qua HTTP header và cấu hình hạ tầng | Ảnh sản phẩm, trang công khai, API danh mục |
| **Application/data cache** | Bộ nhớ tiến trình, Redis hoặc hệ thống cache do ứng dụng dùng | Đối tượng, kết quả truy vấn hoặc phần tính toán | Logic ứng dụng; TTL, invalidation và quyền do ứng dụng thiết kế | `product:42`, kết quả aggregate, metadata lookup |

**Browser HTTP cache và shared HTTP cache** hoạt động dựa trên ngữ nghĩa HTTP caching, đặc biệt các field `Cache-Control`, `ETag`, `Last-Modified`, `Vary` và `Age`. **Application cache** thường lưu *dữ liệu nghiệp vụ* và không tự động tuân theo các HTTP header đó; ứng dụng phải tự kiểm soát TTL, tính nhất quán và quyền truy cập.

Một số khái niệm cần nắm:

- **Cache HIT:** lớp cache tìm được dữ liệu có thể sử dụng cho yêu cầu hiện tại.
- **Cache MISS:** không có bản sao phù hợp, thường phải tiếp tục tới tầng sau.
- **Fresh:** bản lưu vẫn được phép dùng mà không cần hỏi origin, theo quy tắc hiện hành.
- **Stale:** bản lưu không còn fresh. Nó có thể cần xác thực lại (*revalidation*), hoặc chỉ được dùng stale trong những trường hợp được chính sách cho phép.
- **Revalidation:** kiểm tra với server xem representation đã lưu còn phù hợp hay đã thay đổi.
- **Eviction:** loại dữ liệu để lấy chỗ hoặc theo chính sách, kể cả khi thời gian fresh chưa hết.
- **Invalidation:** làm một bản cache không còn được dùng như bản đúng sau khi dữ liệu gốc đã thay đổi.

> **Phân biệt:** Cache “còn trong RAM” không đồng nghĩa “còn hợp lệ”; cache “hết thời hạn fresh” cũng không có nghĩa phải tải lại toàn bộ body ngay. HTTP có cơ chế xác thực lại để tránh truyền dữ liệu không cần thiết.

## 2. Nhìn toàn bộ hành trình qua ba lớp

Giả sử người dùng mở danh sách sản phẩm tại `https://shop.example.test`. JavaScript gửi `GET https://api.example.test/v1/products/42`:

```mermaid
flowchart LR
    C["Browser HTTP cache\nprivate"] -->|"MISS hoặc cần revalidate"| E["CDN / Reverse proxy\nshared HTTP cache"]
    E -->|"MISS hoặc cần revalidate"| O["Product API\norigin server"]
    O --> A["Application cache\nin-memory / Redis"]
    A -->|"MISS"| D[("Database")]
    D --> A
    A --> O
    O --> E
    E --> C
```

Các đường mũi tên cho thấy *hành trình có thể diễn ra*, không bắt buộc mọi request đều qua đầy đủ tầng:

1. **Browser cache HIT còn fresh:** trình duyệt có thể trả dữ liệu đã lưu cho ứng dụng, không phát network request đến CDN.
2. **Browser cần đi mạng, CDN cache HIT:** CDN trả HTTP response từ cache; origin không nhận request mới.
3. **CDN cache MISS, ứng dụng cache HIT:** origin nhận HTTP request nhưng lấy dữ liệu từ cache ứng dụng, chưa cần truy vấn database.
4. **Tất cả đều MISS:** origin truy vấn database, tạo representation và phản hồi. Từng lớp có thể giữ bản lưu theo **quy tắc riêng**.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN / Reverse proxy
    participant O as Origin API
    participant A as Application cache
    participant D as Database
    B->>E: GET /v1/products/42 (browser MISS)
    E->>O: GET /v1/products/42 (CDN MISS)
    O->>A: lookup product:42
    alt Application cache HIT
        A-->>O: Product object đã cache
    else Application cache MISS
        A->>D: SELECT dữ liệu sản phẩm
        D-->>A: Product object
        Note over A: Lưu object theo TTL
        A-->>O: Product object
    end
    O-->>E: 200 OK + JSON + Cache-Control
    E-->>B: 200 OK + JSON
    Note over B,E: Những lần sau có thể HIT trước origin
```

**Nơi nào tạo response?** Nếu CDN trả dữ liệu từ cache, HTTP response tới client có thể do CDN phát ra dựa trên representation đã lưu. Nếu origin trả `200`, nó vẫn có thể đã lấy dữ liệu từ Redis thay vì database. Không thể đoán mức cache HIT chỉ từ body JSON hoặc status `200 OK`.

## 3. HTTP cache quyết định có được lưu và dùng lại như thế nào?

Một HTTP cache phải xác định ít nhất ba điều: **request và response có đủ điều kiện lưu không, bản lưu có khớp request mới không, và bản lưu có đủ fresh để sử dụng không**.

### 3.1. Điều kiện lưu cơ bản

Ví dụ thường gặp: response thành công cho `GET`, có header cho phép lưu trữ, có cách nhận diện cache key và không vi phạm hạn chế dành cho shared/private cache. Một số response có thể cache mặc định theo quy tắc HTTP ngay cả khi không có `Cache-Control` rõ ràng, nếu đáp ứng đầy đủ điều kiện của HTTP caching; vì vậy không nên mặc định rằng “không ghi header nghĩa là không cache”.

Một cache thông thường **không tùy ý lưu và phát lại mọi response của `POST`**. `GET` và `HEAD` có ngữ nghĩa cache phổ biến; `POST` chỉ có một số trường hợp cache được khi đáp ứng các yêu cầu cụ thể của chuẩn và metadata, nhưng không nên coi đó là mặc định cho API tạo dữ liệu.

### 3.2. Cache key

Một cache nhận request mới phải tìm đúng bản lưu tương ứng. Thành phần khóa thường liên quan **method và target URI**, sau đó có thể phân biệt biến thể qua `Vary` hoặc chính sách cache.

Ví dụ:

| Request | Vì sao có thể là bản cache khác? |
| --- | --- |
| `GET /v1/products/42` | Tài nguyên sản phẩm `42` |
| `GET /v1/products/43` | URI khác; không dùng body của sản phẩm `42` |
| `GET /v1/products/42?locale=vi` | Query là một phần của target URI |
| `GET /v1/products/42?locale=en` | URI/query khác với bản tiếng Việt |
| Cùng URL, `Accept-Language: vi` và `Accept-Language: en` | Nếu response có `Vary: Accept-Language`, phải phân biệt bản lưu |
| Cùng URL, hai người dùng đăng nhập khác nhau | Chỉ dùng chung khi có cơ chế phân vùng và chính sách đúng; không được để lộ response riêng của người A cho B |

Cache implementation có thể có khóa riêng, ví dụ CDN tùy chỉnh cache key. **Phải hiểu chính sách đó** để tránh vô tình bỏ qua query hoặc header thật sự làm thay đổi representation.

### 3.3. Freshness và current age

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product-42-v7"

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

`max-age=60` cho phép representation được coi là **fresh tối đa 60 giây** theo quy tắc tính tuổi HTTP, chứ không có nghĩa server giữ kết nối mở 60 giây. Cache xác định *current age* từ nhiều thông tin như thời gian response được tạo/nhận, header `Date` và `Age` nếu có.

Ví dụ đơn giản: nếu shared cache chuyển response với `Age: 20`, một cache tiếp theo **không nên tự tính lại thành 60 giây mới hoàn toàn**; thời gian đã tồn tại ở tầng trước phải được tính đến. Tuổi thực tế có thể lớn hơn con số `Age` do trễ truyền tải/thời gian cư trú; không được lấy `60 - Age` làm thuật toán đầy đủ trong production.

**Freshness là quyền dùng lại theo chính sách, không phải bảo đảm dữ liệu không thay đổi ở database.** Nếu cần phản ánh thay đổi gần như tức thì, phải thiết kế thời hạn và invalidation tương ứng.

## 4. Các chỉ thị Cache-Control quan trọng

`Cache-Control` có thể xuất hiện ở **request** và **response**, nhưng mỗi bên biểu đạt mục đích khác nhau. Bảng dưới chủ yếu nói về **response directives**:

| Response header | Ý nghĩa thực tế |
| --- | --- |
| `Cache-Control: public` | Cho biết response có thể được lưu trong shared cache nếu các điều kiện còn lại cho phép; **không** có nghĩa “dữ liệu chắc chắn vô hại” |
| `Cache-Control: private` | Shared cache không được lưu response; private cache của người dùng có thể lưu theo quy tắc |
| `Cache-Control: no-store` | Cache tuân chuẩn không được lưu request/response tương ứng; **không phải** cơ chế xóa dữ liệu đã lưu trước đó hoặc bảo đảm hệ thống không lưu dữ liệu ở nơi khác |
| `Cache-Control: no-cache` | **Có thể lưu**, nhưng trước khi dùng lại phải **xác thực lại** với origin/đầu mối có thẩm quyền; tên gọi dễ gây nhầm |
| `Cache-Control: max-age=60` | Thời gian freshness tối đa 60 giây theo current age của response |
| `Cache-Control: s-maxage=120` | Quy định freshness dành cho **shared cache**; có thể ghi đè `max-age`/`Expires` ở shared cache và cho phép dùng lại trong những điều kiện bổ sung được chuẩn quy định |
| `Cache-Control: must-revalidate` | Khi stale, cache không được tùy tiện sử dụng lại mà không revalidate thành công, ngay cả trong một số trường hợp mất kết nối |
| `Cache-Control: immutable` | Thông báo representation không thay đổi trong vòng đời fresh; hữu ích cho tài nguyên mang tên fingerprint và thời hạn dài |
| `Cache-Control: stale-while-revalidate=30` | Trong phạm vi được phép, cache có thể dùng bản stale một thời gian ngắn khi đồng thời revalidate |
| `Cache-Control: stale-if-error=60` | Trong phạm vi được phép, cache có thể phục vụ bản stale khi gặp lỗi thuộc điều kiện áp dụng |
| `Expires` | Chỉ thời điểm hết freshness theo ngày; thường nhường ưu tiên cho `max-age`/`s-maxage` khi có chỉ thị tương ứng |

Hai ví dụ đặc biệt dễ nhầm:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
Content-Type: application/json

{"greeting":"Xin chào"}
```

Response trên **có thể được private cache giữ lại** nhưng phải revalidate trước khi dùng lại; `private` ngăn shared cache lưu. Nếu dữ liệu cực kỳ nhạy cảm, chính sách thường phù hợp hơn là:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"accountBalanceVnd":1500000}
```

**Không dùng `public` tùy tiện cho thông tin riêng tư.** `public` chỉ là tín hiệu cho cache, không tự kiểm tra quyền truy cập của nội dung.

### Request directives khác gì?

Client có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Cache-Control: no-cache

```

`Cache-Control: no-cache` trong **request** chỉ đạo cache không trả bản lưu mà chưa xác thực lại theo quy tắc. Nó không yêu cầu origin tự động bỏ qua Redis/application cache. Tương tự, request `Cache-Control: no-store` hướng các cache xử lý request không lưu theo chỉ thị; **không thể coi nó là lệnh xóa toàn bộ bản cache trước đó**.

Bên cạnh đó, `Pragma: no-cache` tồn tại để tương thích một số môi trường HTTP/1.0; với hệ thống hiện đại, ưu tiên thiết kế rõ ràng bằng `Cache-Control`.

## 5. HTTP revalidation bằng ETag và 304 Not Modified

Một response đang stale không nhất thiết phải tải lại toàn bộ body. Cache có thể **hỏi server xem biểu diễn đã đổi chưa**, dùng *conditional request*.

### 5.1. Lượt đầu: lưu bản có ETag

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "p42-v7"

{"id":42,"name":"Bình giữ nhiệt"}
```

`ETag` là một **entity tag** do server cung cấp để nhận diện phiên bản của representation. Cache giữ body và validator; giá trị ETag trong ví dụ là chuỗi minh họa, không nhất thiết là checksum.

### 5.2. Lượt sau: gửi điều kiện

Khi cần revalidate, cache hoặc client có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

Nếu representation dùng để đáp ứng `GET` vẫn khớp điều kiện, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` **không có response body**. Cache cập nhật metadata thích hợp và sử dụng body đã lưu. Khi cache trả response thường cho một client không yêu cầu có điều kiện, client có thể nhận **`200 OK` kèm body**, dù trên chặng cache ↔ origin vừa có `304`.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as HTTP cache
    participant O as Origin
    C->>K: GET /v1/products/42
    Note over K: Có body đã lưu nhưng stale
    K->>O: GET + If-None-Match: "p42-v7"
    O-->>K: 304 Not Modified, không body
    Note over K: Cập nhật metadata; giữ body đã lưu
    K-->>C: 200 OK + body từ cache
```

Nếu representation **đã thay đổi**, origin thường trả `200 OK` với body và validator mới. Với conditional GET trực tiếp từ client, chính client có thể nhận `304`; ứng dụng phải có bản lưu tương ứng nếu muốn dùng lại dữ liệu.

### 5.3. ETag mạnh, yếu và Last-Modified

- **Strong ETag** (ví dụ `"p42-v7"`) phù hợp với các yêu cầu đòi hỏi so sánh byte representation chặt chẽ.
- **Weak ETag** (ví dụ `W/"p42-v7"`) chỉ ra mức tương đương yếu hơn, có thể đủ cho việc revalidate cache khi thay đổi không ảnh hưởng ý nghĩa biểu diễn.
- **`Last-Modified`** và **`If-Modified-Since`** cung cấp một cách kiểm tra khác dựa trên mốc thời gian, thường có giới hạn về độ phân giải.
- Nếu request GET có cả `If-None-Match` và `If-Modified-Since`, điều kiện `If-None-Match` có mức ưu tiên theo quy tắc HTTP; không nên tự áp dụng cả hai như hai điều kiện bắt buộc độc lập.

`If-Match` hoặc precondition khác phục vụ trường hợp **tránh ghi đè thay đổi đồng thời** khi cập nhật tài nguyên; đó là bài toán khác với `If-None-Match` trong revalidation GET. Dù đều liên quan ETag, không được nhầm cách dùng.

## 6. Cache trong trình duyệt: private nhưng không phải chỉ một loại

Trình duyệt quản lý HTTP cache cho các response phù hợp, thường kết hợp **memory cache** và **disk cache** tùy trình duyệt, kích thước, chính sách và môi trường. Đối với trang web, cache có thể tăng tốc HTML, CSS, JavaScript, ảnh, font và một số GET API.

### 6.1. Ví dụ: tải CSS có phiên bản

```http
GET /assets/app.4f82b1.css HTTP/1.1
Host: static.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable

/* style của bản build 4f82b1 */
```

Tài nguyên đặt tên theo **content hash/fingerprint** giúp tránh stale quá lâu: khi CSS đổi, build sẽ tạo tên khác, chẳng hạn `app.a91c2d.css`. Trình duyệt tải URL mới, trong khi asset cũ có thể giữ cache lâu mà không làm sai giao diện mới. Cần bảo đảm HTML/manifest tham chiếu đúng tên mới khi deploy.

Không nên áp dụng `max-age=31536000, immutable` cho tài nguyên luôn giữ nguyên URL nhưng **nội dung thường xuyên thay đổi**, vì người dùng có thể tiếp tục nhìn thấy phiên bản cũ trong thời gian dài.

### 6.2. Ví dụ: API hồ sơ cá nhân

Với `GET /v1/me`, response chứa thông tin riêng theo tài khoản. Một chính sách dễ hiểu khi **không muốn lưu response ở HTTP cache**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"Người dùng A"}
```

Một trường hợp khác cho phép **private cache** nhưng không chia sẻ giữa người dùng sẽ dùng `Cache-Control: private` và thời hạn/revalidation phù hợp. Lựa chọn dựa vào độ nhạy cảm, yêu cầu hiển thị mới và cách hệ thống quản lý đăng nhập/đăng xuất. **`private` không có nghĩa là mã hóa dữ liệu trên ổ đĩa; nó chỉ nói về loại cache được phép lưu theo HTTP.**

### 6.3. Fetch API và browser cache mode

JavaScript có thể điều khiển một phần cách trình duyệt dùng **HTTP cache**:

```javascript
const url = "/v1/products/42";

// Theo chính sách cache mặc định của trình duyệt và HTTP headers:
const a = await fetch(url, { cache: "default" });

// Không sử dụng bản cache trước khi xác thực lại phù hợp:
const b = await fetch(url, { cache: "no-cache" });

// Bỏ qua browser HTTP cache cho request này; không lưu response vào đó:
const c = await fetch(url, { cache: "no-store" });

for (const response of [a, b, c]) {
  if (!response.ok) {
    console.error("HTTP status:", response.status);
    continue;
  }
  console.log(await response.json());
}
```

Ở ví dụ này, `fetch()` có thể resolve thành `Response` ngay cả khi nhận `404`/`500`; ứng dụng cần kiểm tra status. Lỗi DNS/TLS/mạng có thể khiến promise reject **không có response HTTP** để đọc.

Cần phân biệt `fetch(..., {cache: "no-store"})` là cấu hình **browser HTTP cache mode**; nó không phải cách bảo đảm tất cả CDN/proxy trên đường đi không cache. Chính sách server response và cấu hình shared cache vẫn rất quan trọng.

### 6.4. Service Worker và Cache Storage

Trình duyệt hiện đại còn có **Service Worker** có thể chặn request thuộc phạm vi quản lý và dùng **Cache Storage API** (ví dụ `caches.open(...)`). Kho lưu này **khác HTTP cache tự động của trình duyệt**: ứng dụng tự code quy tắc *cache first*, *network first*, invalidation và quyền truy cập.

Chẳng hạn một PWA có thể chủ động lưu một số ảnh để dùng offline. Cần tự đảm bảo không giữ response riêng của người dùng quá lâu, xóa khi đổi account/đăng xuất nếu cần và giải quyết việc cập nhật phiên bản. Không nên suy rằng `Cache-Control: no-store` sẽ tự dọn mọi bản sao mà code ứng dụng có thể đã ghi vào Cache Storage.

## 7. Shared cache tại CDN và reverse proxy

Shared cache có thể phục vụ **nhiều client khác nhau**, vì vậy tối ưu hóa rất tốt cho dữ liệu công khai và cũng có rủi ro lớn hơn nếu cấu hình sai.

### 7.1. Thực tế một CDN cache HIT

```mermaid
sequenceDiagram
    autonumber
    participant A as Browser A
    participant E as CDN edge
    participant O as Product origin
    participant B as Browser B

    A->>E: GET /v1/products/42
    E->>O: GET /v1/products/42 (MISS)
    O-->>E: 200 + JSON + Cache-Control: public
    E-->>A: 200 + JSON

    B->>E: GET /v1/products/42
    Note over E: HIT còn fresh
    E-->>B: 200 + JSON từ cache
    Note over O: Không nhận GET từ Browser B
```

Người dùng B nhận dữ liệu nhanh hơn và origin không phải xử lý request mới. Nhưng nếu server vô tình cache `GET /v1/me` như **public** với cùng cache key cho mọi user, B có thể nhận dữ liệu của A. Vì vậy shared cache phải kiểm tra đúng **cacheability, cache key, variant và phạm vi dữ liệu**.

### 7.2. Authorization và Cookie

Một shared cache HTTP **không được mặc nhiên dùng lại** response của request có `Authorization`; chuẩn HTTP có những điều kiện/chỉ thị cụ thể cho phép shared reuse, chẳng hạn một số explicit response directives. Trong API riêng theo người dùng, cách an toàn và rõ ràng thường là **không cho shared cache dùng lại**, hoặc thiết kế cache key/phân vùng chuyên biệt với kiểm soát chặt.

`Cookie` không tự động khiến **mọi** response bị cấm cache theo mọi quy tắc HTTP, nhưng nội dung thay đổi theo session/cookie là rủi ro thực tế nghiêm trọng khi shared cache không phân biệt các phiên. Đừng dùng `Vary: Cookie` như giải pháp duy nhất cho mọi dữ liệu nhạy cảm; nó có thể làm nổ số bản lưu và vẫn đòi chính sách bảo mật, quyền truy cập và khóa cache đúng.

### 7.3. s-maxage và thời hạn ở các lớp

Origin có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "catalog-v12"

{"items":[{"id":42,"name":"Bình giữ nhiệt"}]}
```

Trong điều kiện response đủ khả năng cache, **private cache** thường dùng `max-age=30`, còn **shared cache** sử dụng `s-maxage=120` cho freshness. Không có nghĩa mọi cache phải giữ dữ liệu đúng khoảng đó: nó có thể **evict** sớm vì giới hạn bộ nhớ hoặc chính sách vận hành.

Trường hợp có nhiều CDN/reverse proxy nối tiếp, mỗi tầng cần tính đúng tuổi response và điều kiện tái sử dụng; việc cache tại tầng gần client **không đồng nghĩa** tầng sau sẽ thấy một request mới.

### 7.4. Cache key, Vary và content negotiation

Giả sử origin trả nội dung tiếng Việt hoặc tiếng Anh theo header request:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language

{"message":"Xin chào"}
```

`Vary: Accept-Language` yêu cầu cache phân biệt các request theo giá trị header này khi chọn bản lưu. Nếu server dùng `Accept` để chọn JSON/PDF hoặc `Accept-Encoding` để chọn bản nén, policy cần bảo đảm các biến thể được phân biệt phù hợp. Không được trả JSON tiếng Việt cho request tiếng Anh chỉ vì URL giống nhau nếu representation thật sự phụ thuộc vào header đó.

CDN có thể có **custom cache key** khác mặc định HTTP. Một key bỏ qua query `?currency=USD` hoặc `?currency=VND` có thể phát nhầm giá/đơn vị nếu query ảnh hưởng response. Hãy xác định **mọi thành phần làm response khác nhau** trước khi tối ưu cache key.

### 7.5. CDN có thể trả redirect và lỗi từ cache/chính sách

Cache thường gắn với `GET`, nhưng response cacheable không nhất thiết có status `200`: một số response redirect hoặc lỗi có thể cache được theo quy tắc tương ứng và metadata. Ví dụ một response `301` hoặc `308` có thể được dùng lại theo chính sách, khiến client tiếp tục chuyển hướng ngay cả khi origin đã thay đổi đường đi.

Gateway/CDN cũng có thể trả `403` do policy, `429` do quota hoặc `503` khi quá tải. Một status do edge phát ra **không chứng minh origin đã nhận request**. Để điều tra, cần log/tracing từng chặng và phân biệt **cache HIT/MISS** với **policy reject**.

## 8. Application cache: lưu dữ liệu nghiệp vụ ở phía server

**Application cache** khác HTTP cache vì ứng dụng thường lưu *giá trị trước khi tạo response*: object sản phẩm, kết quả truy vấn, dữ liệu cấu hình hoặc kết quả tính toán. Nó có thể chạy:

- **In-memory per instance:** nhanh, đơn giản nhưng mỗi origin replica có bản riêng; restart mất dữ liệu và khó đồng bộ.
- **Distributed cache** như Redis: nhiều replica cùng dùng, dễ chia sẻ bản cập nhật hơn; đổi lại có độ trễ mạng, giới hạn kết nối, chính sách eviction và hạ tầng riêng.
- **Cache trong thư viện/ORM hoặc data access layer:** thường giúp tránh truy vấn lặp, nhưng phải hiểu transaction, identity, TTL và invalidation của công cụ.

Đừng nhầm `Cache-Control: max-age=60` của HTTP response với TTL của Redis. Hai giá trị có thể được thiết kế phối hợp nhưng **không tự động đồng bộ**.

### 8.1. Mẫu cache-aside

Mẫu phổ biến là **cache-aside (lazy loading)**: ứng dụng tra cache trước; nếu MISS thì đọc nguồn dữ liệu, sau đó ghi cache và trả kết quả.

```mermaid
flowchart TD
    R["Origin handler nhận GET /v1/products/42"] --> L{"App cache có product:42?"}
    L -->|"HIT"| V["Đọc object từ cache"]
    L -->|"MISS"| DB[("Đọc database")]
    DB --> W["Ghi object vào cache với TTL"]
    W --> V
    V --> HTTP["Tạo response HTTP + headers"]
```

Pseudocode dưới đây minh họa **logic**, không phải một thư viện Java cache cụ thể:

```java
// PSEUDOCODE: các interface cache/repository tự triển khai.
Product getProduct(long id) {
    String key = "product:" + id;

    Product cached = productCache.get(key);
    if (cached != null) {
        return cached;
    }

    Product fresh = productRepository.findById(id);
    if (fresh == null) {
        return null; // Controller quyết định 404
    }

    productCache.put(key, fresh, Duration.ofSeconds(60));
    return fresh;
}

// Khi cập nhật thành công, ứng dụng chủ động loại bỏ cache cũ.
void updateProduct(long id, UpdateProductCommand command) {
    productRepository.update(id, command);
    productCache.evict("product:" + id);
}
```

Mẫu trên diễn giải ý tưởng, **chưa giải quyết mọi race condition**. Ví dụ một request đọc dữ liệu cũ trước update rồi ghi cache sau khi request khác evict có thể khiến cache **bị tái điền bằng dữ liệu cũ**. Production cần chọn chiến lược consistency hợp lý, như version trong giá trị cache, kiểm soát thứ tự update/invalidation, transaction/outbox hoặc phương án khác phù hợp.

### 8.2. TTL và invalidation trong application cache

| Cơ chế | Ưu điểm | Điều cần đánh đổi |
| --- | --- | --- |
| TTL cố định | Triển khai dễ, dữ liệu tự hết hạn | Dữ liệu có thể stale đến hết TTL |
| Evict sau khi ghi dữ liệu | Giảm cửa sổ stale | Cần biết mọi cache key bị ảnh hưởng; có thể xảy ra race |
| Write-through | Cập nhật cache khi ghi dữ liệu | Phải xử lý nhất quán giữa cache và storage khi lỗi |
| Event-driven invalidation | Nhiều service/instance có thể nhận tín hiệu dữ liệu thay đổi | Trễ sự kiện, thứ tự, retry và trùng lặp phải xử lý |
| Versioned key/value | Giúp nhận biết hoặc tránh dùng bản cũ | Cần quản lý version, dữ liệu cũ và vòng đời key |
| Không cache nghiệp vụ nhạy cảm | Giảm rủi ro sai dữ liệu | Tăng tải database hoặc chi phí tính toán |

Nếu nhiều instance đều có cache RAM, thay đổi ở một instance **không tự động** xóa dữ liệu ở những instance khác. Cache phân tán hoặc cơ chế phát sự kiện có thể giúp, nhưng hệ thống vẫn cần xác định mức *eventual consistency* chấp nhận được.

### 8.3. Cache stampede và fallback

Khi một key hot hết hạn, rất nhiều request cùng MISS và đồng thời truy vấn database. Hiện tượng này thường gọi là **cache stampede**. Các biện pháp tùy tình huống gồm **single-flight/request coalescing**, TTL có jitter, chủ động làm mới, giới hạn tải, hoặc sử dụng stale trong phạm vi cho phép.

Nếu Redis đang lỗi, origin cần chính sách rõ: bỏ qua cache để đọc database, trả lỗi, hay có chế độ degraded phù hợp? **Không nên biến cache thành điểm hỏng duy nhất** mà không có kiểm soát tải và fallback. Nhưng cũng không được trả giá/tồn kho cũ nếu nghiệp vụ đòi tính chính xác tại thời điểm giao dịch.

## 9. Hai lớp cache không tự đồng bộ với nhau

Xét trình tự thời gian minh họa:

| Mốc | Dữ liệu origin/database | App cache | CDN cache | Browser cache |
| --- | --- | --- | --- | --- |
| `t=0` | Giá = 250.000 | MISS, sau đó lưu 250.000 | MISS, sau đó lưu JSON cũ | MISS, sau đó lưu JSON cũ |
| `t=10s` | Giá đổi thành 260.000 | Có thể đã evict | Bản 250.000 vẫn còn fresh nếu chưa purge/hết hạn | Bản 250.000 có thể vẫn còn fresh |
| `t=20s` | 260.000 | Có thể là 260.000 | Có thể phục vụ 250.000 | Có thể phục vụ 250.000 mà không đi mạng |
| Sau khi hết freshness và revalidate | 260.000 | Có thể là 260.000 | Hỏi lại origin, nhận biểu diễn/validator mới | Hỏi lại hoặc nhận bản cập nhật qua CDN |

Đây là **một kịch bản giả định** với TTL minh họa; thời điểm chính xác phụ thuộc `Cache-Control`, `Age`, chính sách CDN và browser. Bài học chính là: **xóa Redis sau update không đồng nghĩa xóa CDN/browser cache**. Ngược lại, purge CDN không tự xóa object cache bên trong tất cả origin replica.

Cần chọn mục tiêu nghiệp vụ trước:

- **Asset có fingerprint:** dùng TTL dài và URL mới mỗi lần build.
- **Dữ liệu công khai thay đổi chậm:** TTL vừa phải, `ETag` để revalidate.
- **Thông tin cá nhân:** hạn chế shared cache; cân nhắc `private`/`no-store` phù hợp.
- **Giá, khuyến mãi, số lượng tồn kho:** phân biệt dữ liệu để hiển thị và dữ liệu dùng để **xác nhận giao dịch**; bước đặt hàng phải dựa vào nguồn đáng tin, không chỉ dựa trên JSON vừa lấy từ cache.
- **Thanh toán/quyền truy cập:** ưu tiên kiểm tra chính xác tại nơi xử lý nghiệp vụ, tránh quyết định bảo mật từ bản lưu không còn hợp lệ.

## 10. Invalidation khi dữ liệu thay đổi

### 10.1. Phân biệt ba hành động

1. **Expiration:** chờ freshness/TTL hết hạn; đơn giản nhưng có cửa sổ stale.
2. **Revalidation:** giữ body và hỏi origin bằng validator; nếu chưa đổi, thường nhận `304`; nếu đổi, nhận `200` với body mới.
3. **Purge/invalidation:** chủ động làm bản cache không còn được dùng, theo API/cơ chế của CDN hoặc ứng dụng.

HTTP có quy tắc **invalidation đối với một số response thành công của unsafe method** như `POST`/`PUT`/`DELETE` tại các URI liên quan trong phạm vi chuẩn. Tuy nhiên, điều này **không đảm bảo mọi cache của mọi endpoint liên đới đã được làm mới**. Ví dụ cập nhật `PUT /v1/products/42` không tự xóa mọi cache `GET /v1/catalog`, `GET /v1/search?q=...` hoặc ứng dụng mobile đang offline.

### 10.2. Quy trình cập nhật sản phẩm

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin client
    participant O as Product origin
    participant D as Database
    participant R as Redis app cache
    participant E as CDN edge

    A->>O: PUT /v1/products/42 (giá mới)
    O->>D: Ghi thay đổi
    D-->>O: Thành công
    O->>R: Evict/version product:42
    O-->>A: 200 OK / 204 No Content
    Note over O,E: Sau commit có thể phát lệnh purge/invalidate theo cơ chế được thiết kế
    O->>E: Purge key/URL liên quan (nếu hệ thống hỗ trợ)
    E-->>O: Xác nhận xử lý purge theo API
```

Sơ đồ này minh họa một quy trình có thể triển khai. Trong thực tế, việc phát lệnh purge và xử lý bất đồng bộ cần kiểm soát lỗi/retry; response thành công từ API purge **không nhất thiết đồng nghĩa mọi điểm edge đã xóa dữ liệu ngay lập tức**. Với browser HTTP cache không có kênh purge tổng quát cho mọi thiết bị, nên kết hợp URL có phiên bản, TTL và revalidation.

### 10.3. Cache consistency không thay thế transaction

Đơn hàng, thanh toán hoặc xuất kho phải được xác nhận trên nguồn dữ liệu có ràng buộc nhất quán phù hợp. Client có thể nhìn thấy thông tin tồn kho cũ qua cache; server vẫn cần kiểm tra điều kiện nghiệp vụ khi thực thi `POST`. Nếu client timeout sau một thao tác ghi, việc retry phải xét **idempotency key** và kết quả có thể đã xảy ra; cache không giải quyết được vấn đề “không nhận response nhưng server đã ghi”.

## 11. Cache và redirect, content negotiation, HTTP version

### Redirect

Một số response redirect có thể được cache theo HTTP, tùy status và metadata. Ví dụ `301`/`308` có thể giữ kết quả redirect lâu hơn dự kiến, khiến người dùng tiếp tục tới URL cũ/mới ngay cả khi cấu hình origin đã đổi. Khi di chuyển API, phải tính tới TTL và cách rollback redirect.

`307`/`308` yêu cầu client giữ method/body khi tự động theo redirect; `303` thường chuyển sang `GET` (trừ `HEAD`). **Cache response redirect** và **chuyển tiếp request tới upstream bởi proxy** là hai cơ chế khác nhau.

### Content negotiation

Origin có thể sinh JSON hoặc PDF theo `Accept`, tiếng Việt hoặc tiếng Anh theo `Accept-Language`, và response nén theo `Accept-Encoding`. Shared cache phải bảo đảm biến thể phù hợp với request qua `Vary` hoặc cơ chế tương đương đúng chuẩn.

Nếu gateway biến đổi body (nén, thay đổi ngôn ngữ, chuyển đổi media type), metadata như `Content-Type`, `Content-Encoding`, độ dài và validator phải nhất quán. Không được dùng một `ETag` mô tả representation cũ một cách sai lệch sau khi byte body đã thay đổi.

### HTTP/1.1, HTTP/2 và HTTP/3

HTTP cache là **ngữ nghĩa ở tầng HTTP**, không bị giới hạn vào định dạng dòng văn bản HTTP/1.1. Browser có thể nói HTTP/3 với CDN, CDN dùng HTTP/2 với proxy và origin dùng HTTP/1.1; các field `Cache-Control`, `ETag`, `Vary` vẫn có ý nghĩa qua những chặng phù hợp.

**Kết nối được tái sử dụng** không đồng nghĩa **response được lấy từ cache**. Keep-alive, connection pool và HTTP/2 multiplexing tiết kiệm chi phí kết nối; caching tiết kiệm việc tải/xử lý lại representation. Hai tối ưu hóa này độc lập dù thường được dùng cùng nhau.

## 12. Thực hành đọc cache với curl

Các URL `*.example.test` chỉ là minh họa; cần thay bằng host có API hoạt động trong môi trường thực hành.

### 12.1. Quan sát headers và status

```bash
# Hiển thị status, headers và body của GET
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Quan sát chi tiết chặng client mà curl giao tiếp
curl --verbose \
  https://api.example.test/v1/products/42
```

Tìm các header như `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, `Age`. Một số CDN cung cấp header riêng như `X-Cache` hoặc `CF-Cache-Status` để gợi ý HIT/MISS, nhưng **không phải chuẩn chung**, và header công khai không thay thế log/cache metrics nội bộ.

### 12.2. Gửi conditional GET

Giả sử response đầu tiên cung cấp `ETag: "product-42-v7"`:

```bash
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

Nếu bản tương ứng chưa đổi và điều kiện được đáp ứng, có thể nhận `304 Not Modified` không có body. Nếu nội dung đổi hoặc server không thực hiện conditional response theo tình huống, có thể nhận `200 OK` và body. Hãy kiểm tra **status thực nhận**, đừng cố parse JSON từ body của `304`.

### 12.3. Yêu cầu revalidation

```bash
curl --include \
  --header 'Cache-Control: no-cache' \
  https://api.example.test/v1/products/42
```

Header request này thông báo cache phải xác thực lại thay vì dùng bản chưa xác thực. Tuy vậy, không chứng minh ứng dụng origin đã bỏ qua Redis hoặc database cache; đó là một cơ chế khác.

### 12.4. Quan sát ảnh hưởng của Vary

```bash
curl --include \
  --header 'Accept-Language: vi' \
  https://api.example.test/v1/products/42

curl --include \
  --header 'Accept-Language: en' \
  https://api.example.test/v1/products/42
```

Nếu API thực sự thương lượng ngôn ngữ bằng header này, response cần ghi metadata tương ứng và cache phải chọn bản phù hợp. Nếu API dùng `?locale=...` thay vì header, chính URL/query có thể phân biệt dữ liệu; không tự thêm `Vary` không cần thiết chỉ vì có nhiều ngôn ngữ.

### 12.5. Tìm cache trong DevTools

Trong tab **Network** của trình duyệt, kiểm tra method, status, response headers, `Size/Transferred`, thời gian và các dấu hiệu *memory cache/disk cache* nếu trình duyệt hiển thị. Cần nhớ:

- Tùy DevTools, bật **Disable cache** thường chỉ ảnh hưởng khi DevTools đang mở và thay đổi hành vi quan sát; không đại diện cho hành vi người dùng bình thường.
- `304` có thể nằm trong request revalidation nhưng giao diện vẫn hiển thị representation từ cache.
- Một request đi mạng đến CDN có thể là **CDN cache HIT**, dù Network tab không hiển thị dấu hiệu browser memory cache.
- Service Worker có thể can thiệp riêng; nên kiểm tra trạng thái Service Worker/Cache Storage khi thấy dữ liệu trái với HTTP headers dự kiến.

## 13. Chẩn đoán một response “cũ” theo từng lớp

Giả sử người dùng vừa sửa giá sản phẩm nhưng trang vẫn hiển thị giá trước đó. Đừng xóa mọi cache ngay lập tức trước khi xác định tầng gây ra vấn đề.

| Bước | Cần kiểm tra | Ý nghĩa |
| --- | --- | --- |
| 1. Browser | Request có phát đi không? Response từ memory/disk/service worker? `Cache-Control` và thời gian? | Xác định browser có tự trả bản cũ không |
| 2. Edge/CDN | Cache key, `Age`, HIT/MISS, `Vary`, TTL, purge status, log edge | Xác định bản sao cũ ở shared cache |
| 3. Gateway/reverse proxy | Có cache, response transform, redirect hoặc route khác không? | Tránh nhìn nhầm dịch vụ/đích |
| 4. Origin | Request có tới handler không, handler trả body/validator nào? | Xác định dữ liệu gốc trong response |
| 5. App cache | Key, TTL, version, invalidation, replica nào xử lý? | Tìm object stale ở bộ nhớ/Redis |
| 6. Database | Transaction đã commit, replica/read lag, truy vấn đúng dữ liệu? | Xác minh nguồn dữ liệu phục vụ nghiệp vụ |
| 7. Đường response | Có thay `ETag`, `Vary`, `Content-Encoding` hay áp dụng stale fallback? | Kiểm tra biến thể/metadata bị lệch |

Chỉ dựa vào **`HTTP 200`** không thể phân biệt cache HIT với MISS. Khi cần điều tra xuyên hệ thống, gắn **request/trace ID đáng tin** và so sánh log của edge, gateway, origin và application cache. Tránh ghi token, cookie, dữ liệu cá nhân hoặc toàn bộ body nhạy cảm vào log.

### Một số lỗi cấu hình thường gặp

- **Quên `Vary`:** shared cache trả representation sai ngôn ngữ/định dạng.
- **Cache key bỏ query:** mọi loại tiền tệ hoặc filter dùng chung một body.
- **Cache dữ liệu riêng như public:** rò rỉ thông tin người dùng/tenant.
- **Chỉ xóa Redis:** CDN/browser vẫn giữ bản cũ.
- **Đặt TTL quá dài cho URL nội dung biến đổi:** người dùng không thấy bản cập nhật.
- **Dùng `no-cache` và tưởng không lưu:** response vẫn có thể được lưu, chỉ cần revalidate trước khi dùng lại.
- **Dùng `no-store` và tưởng đã xóa dữ liệu cũ ở mọi nơi:** đây là chỉ thị không lưu đối với xử lý tương ứng, không phải lệnh purge hệ thống.
- **Đánh đồng `304` với JSON rỗng:** `304` không có body; phải dùng representation đã lưu hoặc tải dữ liệu mới trong tình huống phù hợp.
- **Đánh đồng browser HTTP cache với Service Worker Cache Storage:** hai cơ chế có quyền điều khiển và invalidation khác nhau.
- **Nhầm cache với connection pooling:** một kết nối được tái sử dụng vẫn có thể gửi request mới tới origin.

## 14. Bài tập tự kiểm tra

**Tình huống A.** Browser nhận `Cache-Control: private, max-age=60` cho trang đơn hàng. CDN có được lưu response trong shared cache không? Browser có được dùng bản lưu ngay trong thời gian còn fresh không?

**Tình huống B.** Origin trả `Cache-Control: no-cache`. Có phải cache tuyệt đối không được giữ body? Khi request kế tiếp tới, cache cần làm gì?

**Tình huống C.** CDN có bản `ETag: "p42-v7"` đã stale. Nó gửi `If-None-Match: "p42-v7"` và origin trả `304`. CDN có cần tải lại JSON không? Client cuối có thể nhận status nào?

**Tình huống D.** Một ứng dụng đã xóa key `product:42` trong Redis sau khi cập nhật giá, nhưng trình duyệt vẫn thấy giá cũ. Hãy nêu ít nhất hai lớp khác có thể đang giữ dữ liệu.

**Tình huống E.** Response `GET /v1/report` thay đổi giữa tiếng Việt và tiếng Anh tùy `Accept-Language`. Tại sao shared cache cần xét `Vary`?

**Tình huống F.** Origin gửi `Cache-Control: public, max-age=30, s-maxage=120`. Vì sao browser và CDN có thể đánh giá freshness khác nhau?

**Tình huống G.** Một trang có `/assets/app.abc123.js` với TTL dài và `immutable`. Khi JavaScript thay đổi trong lần deploy kế tiếp, có cách nào cập nhật an toàn mà không phải xóa cache trên mọi máy?

**Tình huống H.** Request `POST /v1/payments` timeout sau khi gửi. Có thể dựa vào cache để quyết định gửi lại an toàn không? Điều gì cần kiểm tra ở phía server?

### Gợi ý đáp án

1. A: `private` cấm shared cache lưu. Private cache của browser có thể dùng lại khi còn fresh và các điều kiện cache khác thỏa mãn.
2. B: `no-cache` vẫn cho lưu nhưng cần xác thực lại trước khi dùng bản đã lưu.
3. C: Khi `304` xác nhận representation chưa đổi, CDN có thể dùng body đã lưu và gửi `200` + body cho client không yêu cầu có điều kiện; nếu client tự gửi điều kiện phù hợp, client có thể nhận `304`.
4. D: Browser HTTP cache, Service Worker Cache Storage hoặc CDN/reverse proxy. Mỗi lớp có cơ chế TTL/invalidation riêng.
5. E: `Vary: Accept-Language` giúp cache không dùng nhầm bản tiếng Việt cho request tiếng Anh và ngược lại.
6. F: `s-maxage` dành cho shared cache; `max-age` chi phối private cache theo điều kiện tương ứng. Current age vẫn phải được tính đúng.
7. G: Xuất bản asset với **tên fingerprint mới** rồi cập nhật HTML/manifest tham chiếu URL mới.
8. H: Không. Server có thể đã tạo thanh toán dù client không nhận response; cần **idempotency key**, tra cứu kết quả và quy trình retry theo hợp đồng.

---

**Ghi nhớ:** HTTP cache ở **trình duyệt** có phạm vi riêng của client; shared HTTP cache tại **CDN/reverse proxy** có thể phục vụ nhiều client; **application cache** giữ dữ liệu nghiệp vụ trước khi origin tạo HTTP response. Các lớp khác nhau về khóa cache, thời hạn, quyền truy cập và invalidation. Để tránh dữ liệu cũ hoặc lộ dữ liệu riêng tư, hãy thiết kế `Cache-Control`, `ETag`/`304`, `Vary`, cache key, TTL và chính sách làm mới cho **từng lớp**, đồng thời lần theo request–response để biết lớp nào thực sự phục vụ yêu cầu.
