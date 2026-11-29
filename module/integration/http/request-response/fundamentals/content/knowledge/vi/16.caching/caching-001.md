# Lưu đệm HTTP (HTTP caching) và lợi ích giảm độ trễ, giảm tải

Khi một người dùng mở trang sản phẩm, trình duyệt có thể tải logo, CSS, JavaScript và dữ liệu từ máy chủ. Lần mở tiếp theo, một số nội dung **không cần tải lại từ origin**: trình duyệt dùng dữ liệu đã lưu, hoặc CDN edge trả response từ bộ nhớ đệm gần người dùng. Cơ chế đó gọi là **HTTP caching (lưu đệm HTTP)**.

HTTP caching không chỉ là mẹo “giữ file trong RAM để nhanh hơn”. Đây là một phần của **ngữ nghĩa giao thức HTTP**, dựa vào URL, method, status code, response headers, điều kiện của request, tuổi của response và những quy tắc xác thực lại với server. Cache đúng giúp **giảm thời gian chờ, giảm băng thông và giảm số request origin phải xử lý**. Cache sai có thể gây dữ liệu cũ, hiển thị nhầm nội dung giữa người dùng hoặc che khuất thay đổi mới của hệ thống.

Bài thuộc chương **Bộ nhớ đệm** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Ta sẽ liên hệ HTTP caching với toàn bộ hành trình request–response: URL làm cơ sở định danh tài nguyên; GET/HEAD và các method khác có tính cache khác nhau; `200`/`304` mang ý nghĩa khác nhau; `Cache-Control`, `ETag`, `Vary` và `Age` quyết định sử dụng dữ liệu cũ; HTTP/1.1, HTTP/2 và HTTP/3 ảnh hưởng đường truyền nhưng không thay đổi nguyên tắc caching. Trọng tâm là **cơ chế và lợi ích giảm độ trễ, giảm tải**, kèm ví dụ đo lường và cấu hình an toàn.

## 1. Mục tiêu học tập và các khái niệm nền

Sau bài học, bạn có thể:

1. Giải thích **cache HIT**, **cache MISS**, **fresh**, **stale**, **revalidation**, **cache key** và **origin server**.
2. Phân biệt **browser/private cache** với **shared cache** như reverse proxy/CDN và với application/database cache.
3. Đọc các response headers quan trọng: `Cache-Control`, `ETag`, `Last-Modified`, `Expires`, `Date`, `Age`, `Vary`.
4. Phân biệt `max-age`, `s-maxage`, `public`, `private`, `no-cache`, `no-store` và ý nghĩa `304 Not Modified`.
5. Phân tích vì sao cache có thể giảm **RTT, TTFB, bytes truyền qua mạng, CPU, truy vấn DB và lưu lượng upstream**, nhưng không phải lúc nào cũng nhanh hơn.
6. Tự quan sát response và conditional request bằng `curl`; biết giới hạn khi thử cache bằng Java `HttpClient` hoặc khi chưa có một cache thực thụ.
7. Nhận diện lỗi cache sai người dùng, stale data, cache key không đầy đủ, cache stampede và cache poisoning.

### 1.1. Cache là gì?

**HTTP cache** là một thành phần lưu các HTTP responses có thể cache và sử dụng chúng để đáp ứng những requests sau đó **theo quy tắc của HTTP caching**.

Nó thường lưu cùng nhau:

- **Representation/content**: HTML, CSS, JSON, ảnh, file nhị phân hoặc dữ liệu liên quan.
- **Response metadata**: status code, headers, validators, thời điểm nhận và thông tin phục vụ tính tuổi/freshness.
- **Thông tin lookup**: URI/method và các request headers được `Vary` chỉ định để phân biệt biến thể.

Ví dụ request:

```http
GET /assets/app.6b72a1.js HTTP/1.1
Host: static.example.com
Accept-Encoding: gzip, br

```

Một response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Content-Encoding: br
Cache-Control: public, max-age=31536000, immutable
ETag: "asset-6b72a1"
Vary: Accept-Encoding

...nội dung JavaScript sau khi mã hóa Brotli...
```

Đoạn trên minh họa thông điệp, đã lược bỏ framing `Content-Length`/chunked. Với tên file chứa content hash và nội dung thực sự không đổi, việc cho phép cache dài hạn thường hợp lý. Nếu thay byte của file mà giữ nguyên URL và long TTL, người dùng có thể tiếp tục dùng phiên bản cũ.

### 1.2. Những thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa | Không nên hiểu thành |
| --- | --- | --- |
| **Origin** | Server/tầng gốc có thẩm quyền tạo representation theo kiến trúc đang xét. | Nhất thiết là máy nhận TCP connection trực tiếp từ browser. |
| **Cache HIT** | Cache có stored response phù hợp và có thể dùng để đáp ứng request theo quy tắc áp dụng. | Mọi HIT đều không có network (CDN HIT vẫn có client–CDN traffic). |
| **Cache MISS** | Cache không có response dùng được cho request đó. | Origin chắc chắn chậm hoặc request bị lỗi. |
| **Fresh response** | Stored response còn được dùng theo freshness lifetime mà không cần revalidate. | Dữ liệu đảm bảo không đổi ngoài đời thực. |
| **Stale response** | Tuổi stored response vượt giới hạn freshness áp dụng. | Bắt buộc trả về ngay hoặc vĩnh viễn không thể dùng nữa. |
| **Validation/revalidation** | Hỏi server xem cached representation còn hợp lệ qua conditional request. | Tải lại toàn bộ content. |
| **Cache key** | Thông tin để xác định request nào phù hợp stored response. | Chỉ path, bỏ qua host/query/`Vary`. |
| **Eviction** | Cache xóa entry theo quota/chính sách/áp lực tài nguyên. | Chắc chắn entry đã hết TTL. |

Một entry **fresh** vẫn có thể bị loại khỏi cache do hết dung lượng. Một response **stale** có thể được revalidate bằng `304` và tiếp tục được dùng mà không tải lại body. Những hiện tượng này khác nhau.

## 2. Cache có thể nằm ở đâu trong hành trình HTTP?

Có thể có nhiều lớp cache cho cùng một URL:

```mermaid
flowchart LR
    U["Người dùng"] --> B["Browser HTTP cache"]
    B -->|"MISS hoặc cần revalidate"| E["CDN edge / shared cache"]
    E -->|"MISS hoặc cần revalidate"| G["Gateway / reverse proxy"]
    G -->|"forward nếu cần"| O["Origin application"]
    O --> DB[("Database")]
    B -. "HIT: trả tại trình duyệt" .-> U
    E -. "HIT: trả tại edge, không gọi origin" .-> B
```

Ở mỗi hop, phải phân biệt **cache của HTTP responses** với những cơ chế cache khác.

### 2.1. Browser/private cache

Trình duyệt có thể giữ responses trong memory/disk cache, thường theo chính sách HTTP và các cơ chế phân tách bảo mật của trình duyệt. Ví dụ `GET /assets/logo.svg` lần đầu tải từ server, lần sau được lấy từ cache mà không cần HTTP request mạng mới nếu entry còn fresh và phù hợp.

- Giảm hoặc bỏ **network RTT** khi dùng local response.
- Tiết kiệm bytes tải xuống thiết bị.
- Giảm tải trực tiếp cho CDN và origin khi không cần revalidation.
- Bị ảnh hưởng bởi reload semantics, cache partitioning, storage pressure, privacy và trình duyệt.

**`Cache-Control: private` không có nghĩa “giữ bí mật dữ liệu bằng mã hóa”**. Nó là chỉ thị rằng response dành cho private cache, **không được lưu trong shared cache**. Dữ liệu nhạy cảm vẫn cần TLS, authentication, authorization và kiểm soát thiết bị.

### 2.2. Shared cache: CDN, forward cache và reverse proxy

Một **shared cache** phục vụ nhiều người dùng, ví dụ CDN edge hoặc caching reverse proxy.

- Browser có thể vẫn phải kết nối tới CDN và nhận response body qua mạng.
- Nhưng CDN **không cần gọi tới origin** cho fresh HIT.
- Nhiều clients khác nhau có thể nhận cùng một public representation theo policy.
- Origin giảm số requests, query DB, serialize response, TLS/connection work upstream và bandwidth egress.
- Shared cache phải đặc biệt cẩn thận với `Authorization`, `Cookie`, dữ liệu cá nhân và `Vary`.

### 2.3. Application cache khác HTTP cache

Ứng dụng có thể cache dữ liệu SQL/Redis hoặc in-memory objects để tăng tốc handler, nhưng **HTTP request vẫn có thể tới origin** rồi origin trả `200` nhờ ứng dụng tìm được dữ liệu trong Redis.

| Cơ chế | Có thể bỏ request tới origin? | Lưu đối tượng gì? |
| --- | --- | --- |
| Browser HTTP cache HIT | Có, ở hop browser–network | HTTP response/representation |
| CDN shared HTTP cache HIT | Có, ở hop CDN–origin; browser vẫn hỏi CDN | HTTP response/representation |
| Reverse proxy cache HIT | Có, ở hop proxy–app | HTTP response/representation |
| Application in-memory/Redis cache HIT | Thường **không** bỏ HTTP request tới app | Dữ liệu ứng dụng/query/result |
| Database buffer cache | Không tự thay thế HTTP request | Database pages/index data |

**Service worker cache** hoặc các APIs offline của browser là cơ chế khác có thể can thiệp fetch. Nó có thể đáp ứng request theo logic ứng dụng, nhưng không đồng nghĩa với HTTP cache tự động và không phải mọi quy tắc HTTP caching đều được áp y hệt.

### 2.4. HTTP version không quyết định có cache hay không

HTTP/1.1, HTTP/2 và HTTP/3 đều có thể chuyển **cùng response semantics** về freshness/validation:

- HTTP/1.1 dùng status line, headers dạng text, `Content-Length`/chunked.
- HTTP/2 dùng `:status`, HEADERS/DATA frames qua TCP/TLS và HPACK cho headers.
- HTTP/3 dùng `:status`, HEADERS/DATA trên QUIC streams, QPACK cho headers.

HTTP/2/3 multiplexing hoặc QUIC có thể làm requests mạng nhanh hơn, **nhưng vẫn không tốt bằng tránh gửi request khi browser đã có fresh response hợp lệ**. Cache HIT ở CDN thường vẫn cần network client–edge, còn browser HIT có thể không cần network mới.

## 3. Vòng đời một response trong cache: MISS → HIT → stale → revalidation

Một response thường đi qua những trạng thái logic sau:

```mermaid
flowchart TD
    A["Client GET URL"] --> B{"Cache có stored response phù hợp?"}
    B -- "Không" --> C["MISS: gửi tới origin/next hop"]
    C --> D["Nhận response và xét có cache được không"]
    D --> E["Lưu nếu policy/khả năng cho phép"]
    E --> F["Trả response cho client"]
    B -- "Có" --> G{"Entry còn fresh?"}
    G -- "Có" --> H["HIT: dùng cached representation"]
    G -- "Stale" --> I{"Có thể sử dụng stale theo policy?"}
    I -- "Có, khi được phép" --> J["Phục vụ stale / revalidate theo cơ chế áp dụng"]
    I -- "Không" --> K["Gửi conditional request nếu có validator"]
    K --> L{"Response từ origin"}
    L -- "304 Not Modified" --> M["Cập nhật metadata, tái sử dụng body cũ"]
    L -- "200 hoặc status khác" --> N["Xử lý response mới theo HTTP semantics"]
```

**Freshness** và **validation** là hai ý tưởng khác nhau:

- **Freshness:** “Stored response còn trong khoảng được phép dùng lại mà chưa hỏi origin.”
- **Validation:** “Stored response đã stale hoặc cần revalidation; hỏi origin liệu cached representation còn hợp lệ.”

### 3.1. Lần đầu tiên: MISS

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /catalog
    E->>E: MISS
    E->>O: GET /catalog
    O-->>E: 200 OK + Cache-Control: public, max-age=120
    E->>E: Lưu response nếu đủ điều kiện
    E-->>C: 200 OK + representation
```

Lần này origin phải xử lý request. Việc response sẽ được lưu hay không còn tùy method, status, policy, authentication, cache key, dung lượng và quy tắc của từng cache.

### 3.2. Gọi lại khi fresh: HIT

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /catalog
    E->>E: Fresh HIT
    E-->>C: 200 OK + cached representation
    Note over E,O: Không gửi origin request ở lần này
```

**Từ góc nhìn client**, HTTP `200` vẫn có thể xuất hiện. **Từ góc nhìn origin**, lần GET thứ hai không tạo request mới. Tuy nhiên nếu **browser đã HIT local cache**, có thể **không xuất hiện GET tới CDN**, khác với hình minh họa CDN HIT ở trên.

### 3.3. Khi entry stale

Giả sử `Cache-Control: max-age=120`. Khi response không còn fresh theo tuổi đã tính, cache thường cần:

- **Revalidate** nếu có validator và chính sách phù hợp.
- **Fetch lại** full representation nếu không thể validate, hoặc response đã thay đổi.
- **Phục vụ stale** chỉ trong những trường hợp và giới hạn được HTTP semantics/chỉ thị mở rộng cho phép, ví dụ cấu hình `stale-while-revalidate`; không mặc nhiên trả mọi entry hết hạn.

**TTL hết không buộc cache xóa ngay entry**, và **cache entry còn nằm trên disk không có nghĩa được phép dùng ngay**. Cần phân biệt storage retention với freshness lifetime.
## 4. Cache-Control: bộ điều khiển chính của HTTP caching

`Cache-Control` là header dùng để truyền các **cache directives**. Response directives chủ yếu do server/intermediary có thẩm quyền gửi; request directives do client gửi để thể hiện cách cache nên xử lý request.

### 4.1. Các response directives quan trọng

| Response directive | Ý nghĩa thực tế | Ví dụ sử dụng |
| --- | --- | --- |
| `public` | Cho phép shared cache lưu response khi những điều kiện còn lại được đáp ứng. Không phải bảo đảm dữ liệu là công khai an toàn. | Static asset hoặc representation công khai. |
| `private` | Chỉ dành cho private cache, không cho shared cache lưu response. | Trang/JSON cá nhân, nếu vẫn cho phép cache ở thiết bị người dùng. |
| `no-store` | Cache tuân thủ HTTP không được lưu response (hoặc dùng nó để thỏa request khác). | Thông tin rất nhạy cảm, không muốn có bản sao HTTP cache. |
| `no-cache` | Có thể lưu, nhưng **phải revalidate với origin** trước khi dùng stored response cho request tiếp theo. | Nội dung có thể thay đổi, muốn tiết kiệm body khi không đổi. |
| `max-age=N` | Freshness lifetime tối đa N giây theo quy tắc tính tuổi. | `max-age=120` cho dữ liệu ít thay đổi. |
| `s-maxage=N` | Freshness dành riêng cho **shared cache**, ưu tiên hơn `max-age` ở shared cache theo quy tắc áp dụng. | CDN giữ dữ liệu 10 phút, browser chỉ 1 phút. |
| `must-revalidate` | Khi response stale, không được tái sử dụng nếu chưa validate thành công theo quy tắc. | Dữ liệu không được phục vụ quá hạn freshness. |
| `proxy-revalidate` | Tương tự hạn chế stale nhưng áp dụng cho shared caches. | Chính sách tái xác thực ở proxy. |
| `no-transform` | Intermediary không được biến đổi content theo ngữ nghĩa chỉ thị. | Nội dung đòi hỏi giữ representation nguyên vẹn. |
| `immutable` | Mở rộng cho biết representation fresh sẽ không đổi trong thời gian freshness. | Asset có content hash trong URL. |
| `stale-while-revalidate=N` | Phần mở rộng cho phép phục vụ stale tối đa một khoảng, đồng thời revalidate theo chính sách khi được hỗ trợ và không bị chỉ thị khác cấm. | Nội dung công khai ưu tiên latency thấp. |
| `stale-if-error=N` | Phần mở rộng cho phép dùng stale trong giới hạn khi upstream gặp các lỗi phù hợp, nếu cache hỗ trợ và policy cho phép. | Duy trì khả năng đọc nội dung công khai khi origin tạm lỗi. |

Một số chỉ thị là thành phần của chuẩn HTTP caching cốt lõi, một số là **extensions** được hỗ trợ khác nhau bởi browser/CDN/proxy. Không giả định mọi cache thực thi `immutable`, `stale-while-revalidate` hoặc `stale-if-error` giống nhau; kiểm tra tài liệu của chính nền tảng dùng.

**Lưu ý quan trọng:** `no-cache` **không có nghĩa “không được lưu”**. Ngữ nghĩa “không lưu” thuộc `no-store`. Ngay cả `no-store` là chỉ dẫn cho HTTP caches tuân chuẩn, không phải lời hứa rằng proxy độc hại, logs, browser history, OS swap, backups hoặc client code sẽ không giữ bất cứ bản sao nào.

### 4.2. Ví dụ ba chính sách phổ biến

**A. Asset được gắn content hash trong URL**

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "style-74a9"

...CSS...
```

Chỉ hợp lý khi asset `/assets/style.74a9.css` **không bị thay bytes mà giữ nguyên URL**. Khi cập nhật CSS, build system tạo tên mới và HTML tham chiếu tên mới. Cache dài hạn sẽ là rủi ro nếu server có thể thay nội dung của URL cũ.

**B. JSON công khai dùng cache ngắn ở browser, dài hơn ở CDN**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=600
ETag: "catalog-v42"
Vary: Accept-Language

{"version":42,"items":[]}
```

Private cache có thể coi freshness 60 giây; shared cache có thể áp `s-maxage=600` giây nếu đủ điều kiện. `ETag` cho phép revalidation khi cần. `Vary: Accept-Language` giúp tránh gửi ngôn ngữ sai cho request có header khác.

**C. Dữ liệu cá nhân nhạy cảm**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountBalance":"..."}
```

Trong các ngữ cảnh yêu cầu riêng tư nghiêm ngặt, `no-store` là một phần của chính sách bảo vệ. Nó không thay thế HTTPS và authorization, và không ngăn mã ứng dụng tự lưu dữ liệu sai chỗ.

### 4.3. `private`, `public` và `Authorization`

Một shared cache phải tuân thủ điều kiện lưu/reuse với **request chứa `Authorization`**. Có một số response directives cho phép shared caching trong trường hợp được thiết kế phù hợp, nhưng **đừng tự thêm `public` cho JSON cá nhân chỉ để tăng hit ratio**.

Ví dụ một endpoint `GET /v1/profile` trả nội dung theo bearer token:

```http
GET /v1/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>

```

Response an toàn thường cần chính sách **không shared-cache**, ví dụ `Cache-Control: private` hoặc `no-store` theo yêu cầu dữ liệu. Nếu dùng cache phía server, cache key và ranh giới người dùng/tenant phải được kiểm soát riêng. **`Vary: Authorization` không tự thay thế việc thiết kế an toàn cho dữ liệu được xác thực**, nhất là khi có các headers/credentials khác.

**`Set-Cookie` không tự động khiến mọi response trở thành “bị cấm cache theo HTTP”**. Nếu response chứa cookie và dữ liệu cá nhân, cần explicit policy như `private`/`no-store`; không dựa vào giả định các cache sẽ tự đoán nội dung nhạy cảm.

### 4.4. Request Cache-Control khác response Cache-Control

Client có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache

```

Ở **request**, `no-cache` yêu cầu caches không đáp ứng bằng stored response nếu chưa validation thành công. Đây là cách yêu cầu kiểm tra mới hơn mà **vẫn có thể nhận `304 Not Modified` khi representation không đổi**, không nhất thiết tải lại toàn bộ JSON.

`Cache-Control: max-age=0` ở request thường khiến cache tránh dùng một stored response có tuổi lớn hơn 0 giây, nhưng **không đồng nhất tuyệt đối** với mọi hành vi của `no-cache` trong mọi tình huống. Trình duyệt có thể đặt các headers khác nhau khi reload/force reload; cần đọc request thật trong DevTools.

### 4.5. `Expires`, `Date` và `Age`

HTTP còn hỗ trợ:

- **`Date`**: thời gian tạo message theo định dạng HTTP-date, giúp tính tuổi response.
- **`Expires`**: thời điểm hết freshness khi không có chỉ thị ưu tiên phù hợp như `max-age`.
- **`Age`**: ước lượng tuổi của response mà cache đã biết, tính bằng **giây**, dùng trong tính current age ở cache kế tiếp.

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Age: 35
Content-Type: application/json

{"items":[]}
```

Nếu cache trả response với `Age: 35`, **không nên tưởng còn trọn 120 giây freshness tính từ lúc client nhận**. Response đã có tuổi ước lượng, nên freshness còn lại có thể ít hơn. Thực tế việc tính `current_age` có xét `Date`, `Age`, thời gian vận chuyển và thời gian lưu; không lấy một phép trừ thủ công duy nhất thay cho quy tắc của cache.

Khi `max-age` hợp lệ và áp dụng, nó có ưu tiên tương ứng so với `Expires` trong tính freshness. Hệ thống không nên phát các chỉ thị mâu thuẫn nhau rồi hy vọng mọi cache chọn giống nhau.

## 5. Cache key, Vary và content negotiation

Muốn dùng lại response, cache phải xác định **request hiện tại phù hợp với response nào đã lưu**. Chỉ nhìn `path` là không đủ.

### 5.1. Primary cache key thường bao gồm URI và method

Hai requests:

```http
GET /products?page=1 HTTP/1.1
Host: api.example.com

```

và

```http
GET /products?page=2 HTTP/1.1
Host: api.example.com

```

không được tùy tiện trả chung một body nếu page khác. Tương tự, khác scheme/host/port có thể là các origin khác nhau. Cache implementation còn có thể có quy tắc normalization và custom cache key nhưng **phải bảo toàn các khác biệt ảnh hưởng representation và quyền truy cập**.

Một cache key minh họa có dạng:

```text
primary = (method, scheme, host, port, path, query)
secondary = những request header fields do response Vary chỉ định
```

Đây là cách hình dung để học, không phải mô tả bắt buộc về một cấu trúc dữ liệu nội bộ của mọi cache. Theo HTTP, **URI đích và method** là phần căn bản của lựa chọn stored response; `Vary` tham gia phân biệt variants. Fragment `#section` của URL **không được gửi trong HTTP request target** và không phải một biến thể độc lập của representation ở server.

### 5.2. `Vary` giải quyết điều gì?

Giả sử origin trả JSON tùy ngôn ngữ:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=120
Vary: Accept-Language

{"title":"Danh mục"}
```

Khi một client khác gọi `Accept-Language: en`, cache phải nhận ra stored response tiếng Việt **không mặc nhiên phù hợp**. Nó có thể tìm variant khác hoặc fetch/revalidate theo policy.

Các request headers thường ảnh hưởng representation:

| Request header | Dạng biến thể có thể tạo | Vary phù hợp khi origin chọn theo field đó |
| --- | --- | --- |
| `Accept-Encoding` | gzip, br, không nén | `Vary: Accept-Encoding` |
| `Accept-Language` | vi, en, fr | `Vary: Accept-Language` |
| `Accept` | JSON, HTML, XML theo contract | `Vary: Accept` |
| Các fields riêng có ảnh hưởng representation | Biến thể nội dung được phép cache | Phải thiết kế cache key và Vary an toàn |

Không phải mọi response đều cần `Vary`. Dùng một danh sách `Vary` quá rộng hoặc biến thiên liên tục có thể làm hit ratio rất thấp. **`Vary: *`** báo rằng cache không thể dùng một request header comparison đơn giản để reuse response đó theo quy tắc; không phải cách tạo “biến thể cho mọi giá trị”.

### 5.3. Content coding khác compression của HTTP/2/3 headers

Một response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

...bytes gzip...
```

`Content-Encoding: gzip` nói **representation body đã được nén**. Khi `Content-Length` hiện diện, nó mô tả byte của content được truyền theo quy tắc, thường là byte **sau nén**, không phải kích thước JSON sau giải nén.

**HPACK (HTTP/2) và QPACK (HTTP/3)** nén **header blocks trên wire**, không phải nén body JSON và không thay thế `Vary: Accept-Encoding`. Một CDN có thể phục vụ cùng resource qua HTTP/3 cho một client và HTTP/2 cho client khác; HTTP version không tự là request representation variant nếu content không phụ thuộc version.

### 5.4. Tránh dùng URL/query sai làm cache key

Các ví dụ rủi ro:

- Bỏ qua `tenantId` hoặc user scope khi cache JSON khác nhau theo tenant.
- Bỏ query `?page=` hoặc `?sort=` dù server trả dữ liệu khác.
- Cache theo path chung `/api/me` mà không phân tách người dùng và không dùng `private/no-store`.
- Không đưa thông tin ngôn ngữ/encoding vào variant selection khi server trả nội dung khác theo headers đó.
- Đưa raw access token vào cache key/log mà không bảo vệ, gây rò rỉ secrets.

**Tối ưu hit ratio không được ưu tiên hơn tính đúng và ranh giới bảo mật.** Nếu một endpoint trả dữ liệu theo phiên đăng nhập, tốt hơn là không shared-cache trừ khi có thiết kế riêng được kiểm chứng.

## 6. Conditional requests và `304 Not Modified`: tiết kiệm byte khi cache stale

Khi cache có một representation cũ và một **validator**, nó có thể hỏi origin liệu bản đó còn hợp lệ mà không yêu cầu tải cả body.

### 6.1. ETag và `If-None-Match`

Origin đã từng trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"

{"version":42,"items":[]}
```

Khi cần revalidation, client/cache gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v42"

```

Nếu representation đã chọn chưa thay đổi theo điều kiện, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
Cache-Control: public, max-age=60
Date: Sun, 29 Nov 2026 09:01:00 GMT

```

**`304` không có response content**. Cache tiếp tục dùng **body đã lưu**, cập nhật response metadata theo quy tắc và phục vụ người dùng. **`304` không phải “lỗi vì server quên JSON”**.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /catalog
    K->>K: Stored response đã stale, có ETag
    K->>O: GET + If-None-Match: "catalog-v42"
    O-->>K: 304 Not Modified + metadata
    K->>K: Revalidate, giữ body cũ
    K-->>C: 200 OK + cached JSON
    Note over K,O: Không tải lại full JSON từ origin
```

**Quan sát khác nhau theo hop:** Origin trả `304` cho CDN nhưng browser có thể nhận `200` đầy đủ từ CDN. Nếu chính browser làm conditional GET trực tiếp và xử lý cache, DevTools có thể hiển thị `304` hoặc trạng thái từ cache theo cách trình duyệt. Không lấy riêng một mã trong log để kết luận toàn bộ đường đi.

### 6.2. `Last-Modified` và `If-Modified-Since`

Nếu server trả:

```http
HTTP/1.1 200 OK
Last-Modified: Sun, 29 Nov 2026 08:55:00 GMT
Cache-Control: public, max-age=60
Content-Type: text/plain

version 42
```

Cache có thể hỏi:

```http
GET /notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:55:00 GMT

```

Nếu tài nguyên không được sửa sau mốc đó theo quy tắc áp dụng, server có thể trả `304 Not Modified`. `Last-Modified` có độ chính xác thời gian hạn chế và semantics riêng; `ETag` thường linh hoạt hơn cho versioning.

**Khi có cả `If-None-Match` và `If-Modified-Since`, server phải xét thứ tự ưu tiên của điều kiện theo HTTP**, không đơn giản AND hai điều kiện một cách tùy ý. Với GET/HEAD, `If-None-Match` có vai trò ưu tiên trong các trường hợp liên quan theo chuẩn.

### 6.3. Strong và weak ETag

- **Strong ETag** như `"v42-bytes"` được thiết kế phân biệt các representations có khác biệt byte có ý nghĩa theo điều kiện mạnh.
- **Weak ETag** như `W/"catalog-v42"` cho phép coi representations tương đương về ngữ nghĩa dù có thay đổi byte không quan trọng.

`If-None-Match` dùng **weak comparison** để đánh giá cache validation theo quy tắc, nên validator yếu có thể hữu ích. Nhưng các điều kiện yêu cầu byte identity chặt hơn, như `If-Range` trong các trường hợp dùng ETag, cần áp đúng quy tắc strong validator; **không dùng weak ETag như bằng chứng hai byte streams hoàn toàn giống nhau**.

### 6.4. Revalidation khác fresh HIT

| Trạng thái | Gửi network request tới origin? | Origin gửi full body? | Lợi ích |
| --- | --- | --- | --- |
| **Fresh cache HIT ở CDN** | Không, tại hop CDN→origin | Không | Tránh origin RTT và xử lý request |
| **Fresh browser cache HIT** | Có thể không có HTTP request network | Không | Tránh network transfer cho resource đó |
| **Stale, validator khớp: `304`** | **Có** request validation | **Không**, cache dùng body cũ | Giảm bytes, nhưng vẫn chịu round trip xử lý validation |
| **Stale, validator không khớp: `200` mới** | Có | Có | Nhận representation mới và có thể cập nhật cache |
| **MISS không có stored response** | Có | Thường có, nếu server trả representation | Có thể lưu để dùng lần sau |

**“304 nhanh hơn 200” không phải định luật**. Với body 100 byte và origin rất xa, vẫn chịu RTT và server work; với body 20 MB, tránh transfer thường là lợi ích lớn. Cần đo theo nội dung và đường truyền thực.
## 7. Cache giảm độ trễ và giảm tải như thế nào?

Lợi ích của cache đến từ việc **tránh lặp lại công việc** ở một hoặc nhiều hop: kết nối mạng, round trip tới origin, parsing request, authentication/routing theo đường đi, truy vấn DB, render HTML/serialize JSON và chuyển bytes qua upstream.

### 7.1. Tác động đến latency

Xét ba đường đi khi client gọi một tài nguyên công khai:

```text
A. Browser cache HIT
   Browser → local cached response
   Không cần request tới CDN/origin cho resource đó

B. CDN edge HIT
   Browser → edge gần client → cached response
   Không đi tới origin; vẫn có network client–edge

C. Cache MISS
   Browser → edge → gateway → origin → DB
   Response đi ngược về client, có thể được lưu ở edge
```

**Trường hợp A** có thể tránh gần như toàn bộ network RTT cho tài nguyên, nhưng trình duyệt vẫn tốn công load/parse/render. **Trường hợp B** tránh RTT tới origin và phần lớn server-side work, nhưng vẫn phụ thuộc kết nối và throughput client–edge. **Trường hợp C** chịu đầy đủ chi phí trên miss path.

Một mô hình ước lượng đơn giản:

```text
L_avg ≈ hit_ratio × L_hit + (1 - hit_ratio) × L_miss
```

Giả sử tại CDN:

- 80% requests là fresh HIT.
- Cache HIT có latency trung bình **35 ms** ở hop client–edge.
- Cache MISS có latency trung bình **220 ms** do phải gọi origin.

Khi ấy:

```text
L_avg ≈ 0,80 × 35 ms + 0,20 × 220 ms
      ≈ 28 ms + 44 ms
      ≈ 72 ms
```

Nếu mọi request đi đường miss và đều mất 220 ms theo **đúng giả định mô hình**, giảm còn khoảng 72 ms là một khác biệt lớn. Đây **không phải dự báo SLA thực tế**: request sizes, địa điểm người dùng, hit ratio theo nhóm tài nguyên, queue, CDN, TLS/QUIC, payload và các tails có thể làm phân phối độ trễ rất khác.

### 7.2. Tác động đến số requests ở origin

Giả sử một website có **10.000 GET/phút** cho tài nguyên công khai, các requests tới CDN, và **80% là fresh HIT không cần revalidation**:

```text
Tổng requests tại CDN: 10.000 / phút
Fresh HIT:              8.000 / phút
MISS tới origin:        2.000 / phút

Requests không phải tới origin ≈ 8.000 / phút (80%)
```

Trong giả định này, origin giảm 80% số requests thuộc nhóm đó. Nếu GET từng lần đều kích hoạt truy vấn DB/serialize, lượng công việc tiết kiệm còn có thể lớn. Tuy nhiên:

- **Stale HIT được revalidate** vẫn có thể tạo upstream request `If-None-Match`.
- **Cache warming, purge, prefetch, retries** cũng có thể sinh requests origin.
- Một số responses như authenticated/private/no-store không được shared-cache.
- Trên một trang web, không phải mọi endpoint đều có cùng hit ratio.

Vì vậy **request hit ratio** không luôn bằng **origin request offload ratio**. Một hệ thống cần đo riêng fresh HIT, stale revalidation, MISS, coalesced requests và upstream retries.

### 7.3. Byte hit ratio khác request hit ratio

Giả sử 90% requests HIT nhưng phần lớn là những icon nhỏ, còn 10% MISS là video/file lớn. **Request hit ratio cao** vẫn có thể đi kèm **byte hit ratio thấp** và chi phí egress origin cao.

Ví dụ:

| Loại tài nguyên | Số requests | Kích thước mỗi response | Có cache HIT? |
| --- | ---: | ---: | --- |
| Icon | 900 | 2 KB | Có |
| Báo cáo lớn | 100 | 20 MB | Không |

Số requests HIT là 900/1000 = 90%. Nhưng phần byte lớn đến từ 100 báo cáo 20 MB đều MISS. Muốn tối ưu băng thông cần xem **bytes offloaded** và chính sách của các tài nguyên lớn, chứ không chỉ số requests.

### 7.4. Các KPI nên theo dõi

| KPI | Nó nói điều gì? | Cạm bẫy |
| --- | --- | --- |
| **Fresh request hit ratio** | Bao nhiêu requests được dùng stored response mà không hỏi origin? | Không cho biết size hay latency tail. |
| **Byte hit ratio** | Tỷ lệ byte được phục vụ từ cache theo định nghĩa hệ thống. | Cách tính có thể khác ở từng CDN/proxy. |
| **Origin offload** | Requests/bytes origin không phải phục vụ nhờ cache. | Revalidation và refresh nền vẫn tạo origin traffic. |
| **TTFB p50/p95/p99** | Trải nghiệm chờ response theo phân vị. | Cache HIT có thể làm p50 tốt nhưng p99 MISS vẫn xấu. |
| **Download/total latency** | Thời gian tới lúc response body hoàn chỉnh. | TTFB thấp nhưng file lớn vẫn lâu. |
| **Revalidation rate** | Tỷ lệ cache phải gửi conditional requests. | `304` tiết kiệm bytes nhưng origin vẫn làm việc. |
| **Eviction/expiry rate** | Mức entry bị loại/hết fresh. | Dung lượng cache và TTL là hai nguyên nhân khác nhau. |
| **Cache error rate** | Lỗi trả stale/sai biến thể/poisoned entries. | Có thể không phản ánh trong HTTP `5xx`. |

**Cache có thể làm tốt p50 nhưng không cải thiện p99** nếu 1% requests phải đi đường miss rất chậm. Khi báo cáo lợi ích, nên phân nhóm endpoint, địa điểm, kích thước và trạng thái cache.

### 7.5. Giảm tải origin không đồng nghĩa miễn phí

CDN/proxy cache tiêu tốn:

- Storage và memory cho entries, metadata, variants.
- CPU cho lookup, validation, compression và TLS tại edge.
- Băng thông client–edge và chi phí dịch vụ CDN.
- Logic purge/invalidation, security filtering và observability.
- Nỗ lực warm cache/cold start và dữ liệu nhất quán.

Nếu response thay đổi mỗi giây hoặc chứa dữ liệu riêng mỗi user, hit ratio thấp có thể không bù được chi phí phức tạp của shared caching. Cache hiệu quả khi **dữ liệu được phép dùng lại, có độ ổn định tương đối và có đủ lưu lượng lặp lại**.

## 8. Có phải mọi HTTP response đều được cache?

**Không.** HTTP caching phụ thuộc method, status, cache directives, điều kiện của request và khả năng triển khai của cache.

### 8.1. GET và HEAD là hai trường hợp chính

- **GET** là phương thức retrieval phổ biến nhất cho stored responses.
- **HEAD** có thể hỗ trợ cập nhật/đánh giá metadata của cached GET response theo quy tắc.
- **POST** không phải mặc nhiên cacheable như GET, dù HTTP có những điều kiện cho phép caching một số response POST khi có explicit freshness và thông tin phù hợp.
- **PUT/DELETE** thường thay đổi tài nguyên và có cơ chế invalidation ảnh hưởng các stored responses liên quan, không đơn thuần “cache response giống GET”.
- **PATCH** không được coi là GET chỉ vì server trả `200`.

### 8.2. Status có ảnh hưởng khả năng lưu

Một số status có thể được cache theo mặc định hoặc theo những điều kiện được HTTP định nghĩa; ví dụ **`200 OK`** cho GET là phổ biến. Những status như `301 Moved Permanently`, `308 Permanent Redirect` hoặc `404 Not Found` có thể có caching semantics đáng chú ý. **`304 Not Modified` là response validation không mang content**, dùng để cập nhật cached response phù hợp; không coi nó là bản JSON mới cần lưu thay cho representation.

| Response | Điều cần hiểu |
| --- | --- |
| `200 OK` từ GET public | Có thể cache nếu điều kiện cho phép; freshness theo headers. |
| `204 No Content` | Không có content, nhưng vẫn có semantics caching theo điều kiện; không tự parse JSON. |
| `206 Partial Content` | Có thể liên quan partial response/range caching với những điều kiện và validator chặt chẽ. |
| `301`/`308` redirect | Redirect response có thể cache theo semantics, khiến client tiếp tục sử dụng URL chuyển hướng. |
| `304 Not Modified` | Validation result; cache dùng body trước đó nếu phù hợp. |
| `404 Not Found` | Một số caching policies có thể lưu `404`; cẩn thận với tài nguyên vừa được tạo. |
| `401`/`403` và responses riêng tư | Không giả định shared-cache được; cần kiểm soát credentials/authorization. |
| `5xx` lỗi upstream | Không xem là representation mới có thể cache tùy tiện; xử lý stale-if-error phải theo policy rõ ràng. |

**Caching của lỗi `404`** có thể giảm tải khi nhiều clients dò một URL không tồn tại, nhưng cũng có thể gây “negative caching” khiến tài nguyên mới được tạo **vẫn có vẻ không tồn tại** cho đến khi cache revalidate/hết freshness/purge.

### 8.3. Cảnh báo với `Set-Cookie` và JSON theo user

Một endpoint `GET /dashboard` có `Set-Cookie` hoặc trả tên người dùng không nên được shared-cache bằng cách chỉ thêm `Cache-Control: public`. **Vulnerability thường không phải “cache hoạt động sai”, mà là người phát response tuyên bố response có thể được dùng chung khi nó thực ra khác theo user.**

Nên phân loại endpoint:

| Loại nội dung | Chính sách tham khảo | Ghi chú |
| --- | --- | --- |
| Static file có hash | `public, max-age=31536000, immutable` | Không đổi nội dung tại URL cũ. |
| Catalog công khai | `public, max-age=60, s-maxage=300` | Định nghĩa tolerance stale và `Vary` nếu có. |
| Trang cá nhân nhưng cho phép local cache | `private, max-age=60` | Không cho shared cache lưu. |
| Số dư, token, response nhạy cảm | `no-store` | Bổ sung HTTPS/auth và kiểm soát mọi lưu trữ khác. |
| Trạng thái đơn/operation thay đổi nhanh | `no-store` hoặc revalidation có chủ đích | Không làm người dùng hiểu trạng thái stale là mới nhất. |
| Redirect có giá trị lâu dài | Freshness phù hợp + giám sát invalidation | Redirect cũ có thể giữ người dùng ở URL sai. |

Các giá trị là **ví dụ thiết kế**, không phải chuẩn bắt buộc cho mọi tổ chức. Phải quyết định dựa trên độ nhạy, mức độ thay đổi và tác động khi stale.

## 9. Stale content: tối ưu độ trễ mà không che giấu thay đổi

Khi cache entry đã stale, mặc định không được trả lại nó mà bỏ qua quy tắc freshness/validation. Một số cơ chế mở rộng cho phép stale có kiểm soát.

### 9.1. `stale-while-revalidate`

Một response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
Content-Type: application/json

{"items":[]}
```

Khi response đã hết freshness 60 giây, một cache **hỗ trợ cơ chế này** có thể tiếp tục phục vụ stored response thêm một khoảng stale cho phép trong khi cố revalidate/update phía sau. Lợi ích là client có thể nhận response nhanh thay vì chờ origin RTT ở mọi lần refresh.

**Không phải mọi cache tự động thực hiện background revalidation**, và những directive khác có thể hạn chế việc sử dụng stale. Cần xem cách cache implementation xử lý để không biến `stale-while-revalidate` thành “bất kể sai dữ liệu vẫn được trả vĩnh viễn”.

### 9.2. `stale-if-error`

Với nội dung không nhạy cảm và chịu stale được, có thể có:

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

Cache hỗ trợ chỉ thị này có thể phục vụ stored response đã stale trong giới hạn khi origin gặp lỗi phù hợp, thay vì để nhiều người dùng thấy `5xx`. **Không dùng stale-if-error tùy tiện cho dữ liệu số dư, quyết định truy cập, giá thanh toán ràng buộc pháp lý hoặc trạng thái đơn cần chính xác tức thời.**

### 9.3. Cache stampede/thundering herd

Khi một entry hot hết freshness, hàng nghìn clients cùng request có thể kích hoạt **hàng nghìn upstream validation/miss requests** nếu cache không gom/chặn các refresh trùng.

```mermaid
flowchart TD
    A["Một public URL đang rất hot"] --> B["Entry hết freshness"]
    B --> C["1.000 requests tới CDN cùng lúc"]
    C --> D{"Có request collapsing / refresh lock?"}
    D -- "Có" --> E["Một/few upstream refresh; các request còn lại chờ/dùng stale khi policy cho phép"]
    D -- "Không" --> F["Nhiều MISS/revalidation dồn vào origin"]
    F --> G["Origin queue/DB tăng, TTFB p99 xấu"]
```

Các biện pháp thường gặp:

- **Request collapsing/coalescing:** gom requests đang đợi cùng một upstream response.
- **TTL jitter:** làm các key khác nhau không hết hạn đồng loạt, nếu hệ thống có thể thiết lập.
- **Background refresh/prefetch:** làm mới trước khi phổ biến hết hạn, phù hợp policy.
- **stale-while-revalidate/stale-if-error:** chỉ dùng khi semantics cho phép.
- **Origin rate limiting/bulkheads:** bảo vệ DB/backend khi cache miss burst.

Không phải cache nào cũng cung cấp tất cả các cơ chế; quan sát **origin request rate quanh thời điểm TTL expire** mới biết hệ thống thật có stampede không.

### 9.4. Thay đổi dữ liệu và invalidation

Ví dụ URL `/catalog` được cache 10 phút, nhưng quản trị viên thay giá một sản phẩm lúc phút thứ hai. Những clients nhận cached response vẫn có thể thấy giá cũ **trong giới hạn được phép của policy**.

Một số chiến lược:

1. **TTL ngắn** cho tài nguyên thay đổi thường xuyên hoặc tác động lớn.
2. **URL versioning / content hashing** cho immutable assets, thay URL khi bytes đổi.
3. **Purge/invalidation** ở CDN/reverse proxy khi có sự kiện cập nhật; phải hiểu latency lan truyền purge giữa edges.
4. **Revalidation bằng ETag/Last-Modified** để giảm byte trên các lần hỏi origin.
5. **Không cache hoặc private/no-store** khi dữ liệu cần chính xác và theo quyền người dùng.

**Purge chỉ ở CDN không xóa chắc chắn browser cache** của người dùng. Nếu một asset đã phát `max-age=31536000` mà giữ nguyên URL, việc purge CDN không buộc browser tải lại. Với asset immutable, **đổi URL** là cơ chế cập nhật hiệu quả nhất.

### 9.5. Eventual consistency và stale response

Dữ liệu nhiều replicas/services đôi khi đã eventual consistent. Cache thêm một tầng trễ quan sát, nhưng **không tạo ra quy tắc nghiệp vụ mới**. Nếu endpoint hứa “đọc lại sẽ thấy bản vừa ghi”, shared caching có thể vi phạm read-your-writes nếu không có invalidation/consistency design. Cần định nghĩa rõ:

- **Bao lâu stale là chấp nhận được?**
- **Endpoint nào có thể dùng stale?**
- **Sau write, các GET của user đó có phải thấy phiên bản mới ngay không?**
- **ETag/version nào chứng minh representation đúng?**
- **Thời điểm nào operation được xem là completed đối với các readers khác?**

Độ trễ thấp không đáng đổi lấy dữ liệu sai trong các chức năng kiểm soát quyền, thanh toán hoặc thay đổi trạng thái nhạy cảm.
## 10. HTTP caching và ranh giới bảo mật

Cache giảm tải bằng cách **dùng lại dữ liệu**, nên câu hỏi quan trọng là: **dữ liệu này có được phép đưa cho request kế tiếp không?** Một entry trả sai người nhận là sự cố bảo mật, không phải chỉ lỗi tối ưu hiệu năng.

### 10.1. Không shared-cache response theo user nếu thiếu hợp đồng rõ ràng

Ví dụ nguy hiểm:

```text
GET https://api.example.com/v1/me
Authorization: Bearer TOKEN_ALICE

→ 200 {"user":"alice","balance":100}
→ Proxy lưu dưới cache key chỉ gồm /v1/me

GET https://api.example.com/v1/me
Authorization: Bearer TOKEN_BOB

→ Proxy dùng lại response của Alice cho Bob  ❌
```

Lỗi nằm ở **việc lưu và lựa chọn response không phù hợp quyền truy cập**, không phải ở HTTP/2/HTTP/3 hay TLS. Tránh bằng cách:

- Không shared-cache endpoints cá nhân; dùng `Cache-Control: private` hoặc `no-store` tùy độ nhạy.
- Thiết lập chính sách cache tại **origin và intermediary** phù hợp, không để CDN override mặc định một cách nguy hiểm.
- Nếu thiết kế shared caching có phân tách tenant/user, phải có **cache key, authorization và invalidation** được kiểm chứng chặt chẽ; đây là giải pháp phức tạp, không phải mặc định.
- Không xem `Vary: Authorization` hoặc thêm một cookie vào key là đủ bảo mật khi còn nguồn biến thể khác.
- Kiểm tra responses có `Set-Cookie`, query tokens và nội dung riêng tư trước khi bật CDN caching.

### 10.2. Cache poisoning và cache deception

**Cache poisoning** xảy ra khi kẻ tấn công tác động vào response hoặc các thành phần lựa chọn representation, khiến cache lưu nội dung sai dưới một key mà nhiều người dùng cùng nhận. Một nguyên nhân thiết kế là **unkeyed input**: response phụ thuộc một request header hoặc tham số nhưng cache key bỏ qua nó.

Ví dụ một ứng dụng tạo link tuyệt đối từ `Host`/`X-Forwarded-Host` không tin cậy, trong khi proxy cache theo URI khác; một response bị tạo với hostname sai có thể bị lưu rồi phát cho người dùng khác. Cách phòng thủ là **validate authority, giới hạn trusted forwarded headers, tách cache key phù hợp và kiểm tra output**.

**Cache deception** liên quan việc nội dung nhạy cảm bị nhận diện sai như static/public content do quy tắc URL extension/path của proxy và ứng dụng không nhất quán. Cần thử các route edge cases, không đơn giản coi “URL kết thúc bằng .css là không chứa dữ liệu user”.

Bài học không yêu cầu tạo payload khai thác. Nguyên tắc thiết kế là **phân tích mỗi nguồn dữ liệu ảnh hưởng response và bảo vệ cùng ranh giới tại cache lẫn origin**.

### 10.3. Cache-Control không thay thế quyền truy cập

`Cache-Control` không:

- Mã hóa dữ liệu như TLS.
- Xác thực người đang gọi API.
- Phân quyền đọc order/profile.
- Đảm bảo mọi logs, service worker storage hay local app storage đều xóa theo `no-store`.
- Thay thế việc revoke signed URLs hoặc tokens.

Cần kết hợp **HTTPS, authentication, authorization, logging hygiene, policy retention và cache headers**. Nếu tài nguyên phải biến mất ngay sau revoke, TTL dài có thể làm hiệu lực revoke chậm hơn mong muốn; phải thiết kế invalidation và quyền truy cập cho từng trường hợp.

### 10.4. Caching của redirect cũng cần thận trọng

Một `301` hoặc `308` có thể được lưu và tái sử dụng theo HTTP caching semantics. Nếu cấu hình chuyển hướng sai sang hostname không an toàn, nó có thể tiếp tục ảnh hưởng client dù đã sửa origin. Do đó cần quản lý:

- TTL/freshness của redirect.
- Đích `Location` và danh tính HTTPS host.
- Chính sách không chuyển credentials sang origin ngoài ý muốn.
- Invalidation và kiểm thử khi migration domain.

**Cache có thể lưu chính redirect response**, còn một browser follow `Location` sẽ thực hiện HTTP request mới tới đích; hai trao đổi không phải một response duy nhất.

## 11. Quan sát cache HIT/MISS: đọc đúng các headers và metrics

Một câu hỏi vận hành hay gặp: **“Request này đến origin hay được trả từ cache?”** Không có một response header duy nhất luôn chứng minh điều đó trong mọi môi trường.

### 11.1. Những headers nên kiểm tra

| Header | Dùng để làm gì | Không nên suy ra |
| --- | --- | --- |
| `Cache-Control` | Xác định policy lưu/reuse/revalidation. | Header hiện diện nghĩa chắc chắn cache đã lưu. |
| `Age` | Chỉ báo tuổi ước lượng của response do cache tạo/truyền. | `Age: 0` nghĩa chắc chắn là MISS hoặc không có cache. |
| `Date` | Metadata thời điểm response, tham gia tính tuổi. | Đây là timestamp toàn bộ query DB hoàn thành. |
| `ETag` | Validator cho conditional request. | Cache đã làm revalidation. |
| `Last-Modified` | Validator dựa trên thời gian sửa đổi. | Đảm bảo nội dung không đổi từng byte. |
| `Vary` | Request headers cần dùng để lựa chọn variant. | Nội dung đã được cache an toàn cho mọi người dùng. |
| `Cache-Status` | Field chuẩn cho cache thông báo một số hành vi như hit/forward/ttl nếu triển khai. | Tất cả caches đều gửi hoặc cùng một layout. |
| `Via` | Thông tin chuyển tiếp qua proxies theo quy tắc. | Tự nó chứng minh HIT hoặc MISS. |
| `X-Cache`, `CF-Cache-Status`, field riêng | Metadata của nhà cung cấp/triển khai. | Có nghĩa đồng nhất ở mọi CDN/proxy. |
| `Server-Timing` | Metrics mà server/edge chủ động công bố. | Server latency mà browser có thể tự kiểm chứng. |

Ví dụ `Cache-Status` minh họa:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Age: 38
Cache-Status: ExampleCache; hit; ttl=82
Content-Type: application/json

{"version":42}
```

Ở đây cache **tự khai** đã hit và còn TTL, nhưng vì có thể có nhiều caches trong chuỗi, response tại một hop chỉ cung cấp thông tin theo cấu hình của hop đó. Khi điều tra sự cố, kết hợp **edge logs, origin access logs và request correlation ID** nếu có quyền.

### 11.2. Phân biệt hai cách quan sát: browser HIT và CDN HIT

Nếu browser HTTP cache HIT:

- DevTools có thể hiển thị nguồn “memory cache”, “disk cache” hoặc tương đương.
- Một số timing fields liên quan kết nối/TTFB có thể không có như request mạng thông thường.
- Origin và CDN có thể **không thấy HTTP request mới**.

Nếu CDN HIT nhưng browser MISS:

- Browser gửi HTTP request tới CDN.
- CDN trả response với status, headers và body từ cache.
- CDN→origin không có request mới, nhưng client vẫn thấy network transfer.
- Nếu browser và CDN đều HIT trong những lần khác nhau, kết quả đo latency không thể so trực tiếp mà không tách loại HIT.

### 11.3. Cache HIT không phải lúc nào cũng là `200`

Một cache có thể xử lý:

- Stored redirect `301`/`308`.
- Stored negative response như `404` trong điều kiện phù hợp.
- Conditional request dẫn đến `304`.
- Range/partial response nếu cache hỗ trợ và các điều kiện áp dụng.

Vì vậy **đếm số `200` không phải cách tính hit ratio**. Để đo đúng cần telemetry của cache, phân nhóm status và chính sách lookup/validation.

### 11.4. Phân tích TTFB và total download

**TTFB (Time to First Byte)** ở client thường bao gồm một phần hoặc nhiều phần của DNS/connect/TLS, gửi request, cache lookup/proxy, upstream processing và network. Nếu CDN HIT, origin processing biến mất ở exchange đó nhưng client–edge RTT vẫn tồn tại. Nếu browser HIT, có thể không có một network TTFB thông thường.

**Total transfer time** còn bao gồm response body download. Một cache HIT cho file 100 MB vẫn phải gửi 100 MB từ edge tới client; nếu mạng client chậm, total time vẫn dài dù TTFB thấp.

Phân biệt:

| Tình huống | TTFB client | Tải body | Origin load |
| --- | --- | --- | --- |
| Browser local HIT | Thường tránh network RTT cho resource | Đọc từ local storage/memory | Không có request mới |
| CDN fresh HIT | Có client–CDN RTT và edge work | Qua network client–CDN | Không có request upstream mới |
| CDN MISS | Thêm upstream RTT/processing | Qua edge từ origin | Có request/response origin |
| CDN revalidation `304` | Có upstream conditional request | Edge có body cached; gửi về client theo semantics | Có request validation, giảm origin bytes |
| No-cache/no-store endpoint | Có network mỗi lần (trừ các lớp khác) | Nhận response thực tế | Thường nhiều origin work hơn |

Không tự kết luận mỗi request khi có HTTP caching đều nhanh hơn: **cache MISS vẫn có overhead tra cứu**, cache revalidation vẫn có RTT, và stale responses có thể ảnh hưởng tính đúng nghiệp vụ.

## 12. Thực hành với curl và Browser DevTools

Các lệnh dưới đây dùng `https://example.com` làm địa chỉ minh họa. Header/status thực tế có thể thay đổi theo origin, CDN, kết nối hoặc thời điểm. **Chỉ thực hành trên API được phép truy cập** và không ghi secrets ra verbose log.

### 12.1. Kiểm tra response headers

**Linux/macOS:**

```bash
# In headers và content của GET
curl -i https://example.com/

# Chỉ yêu cầu HEAD (không tải GET body)
curl -I https://example.com/

# Lấy các mốc HTTP, status và protocol
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i https://example.com/
curl.exe -I https://example.com/
curl.exe -sS -o NUL -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' https://example.com/
```

Chú ý `-I` gửi **HEAD request**, không phải GET rồi chỉ ẩn body. Một CDN/origin có thể xử lý HEAD khác GET; không dùng HEAD duy nhất để chứng minh GET cache HIT.

**Các headers cần tìm:** `Cache-Control`, `ETag`, `Last-Modified`, `Date`, `Age`, `Vary`, `Cache-Status`, `Via` hoặc header riêng của CDN. Không phải endpoint nào cũng cung cấp chúng.

### 12.2. Gửi conditional GET thủ công

Giả sử server đã trả ETag thực tế `"catalog-v42"` cho một resource. Gửi:

**Linux/macOS:**

```bash
curl -i -H 'If-None-Match: "catalog-v42"' \
  https://example.com/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v42"' "https://example.com/catalog"
```

Nếu ETag phù hợp resource và không đổi, server có thể trả `304`. Nếu URI/ETag không tương ứng hoặc tài nguyên đã thay đổi, có thể nhận `200`/`404` hoặc response khác. **Đừng kỳ vọng ví dụ `example.com/catalog` có thật**; hãy dùng endpoint và ETag từ hệ thống mà bạn được phép kiểm tra.

**Quan trọng: `curl` không tự cung cấp một HTTP response cache thông thường giữa những lần gọi độc lập.** Gửi `If-None-Match` thủ công bằng curl là **thử conditional protocol**, không phải bằng chứng rằng curl đã lưu body từ lần trước hay rằng CDN HIT. Client phải tự giữ body/metadata nếu muốn tái sử dụng sau `304`.

### 12.3. Yêu cầu cache revalidation từ client

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

Đây là **request directive** yêu cầu cache không dùng stored response nếu chưa validation thành công. Server/CDN có thể chọn cách đáp theo cấu hình và HTTP semantics; không có bảo đảm bạn sẽ thấy `304` ở client hay origin đã chạy handler. Nếu cache đang revalidate upstream rồi trả full body, client có thể vẫn thấy `200`.

Đừng coi `curl -H 'Cache-Control: no-cache'` như một “lệnh purge mọi edge cache”. **Revalidate một request** và **xóa stored entries khỏi hệ thống** là hai hành động khác nhau.

### 12.4. Quan sát trực tiếp trong Browser DevTools

Một quy trình thực hành:

1. Mở một trang có static asset với `Cache-Control` phù hợp, vào tab **Network**.
2. Để **Disable cache** ở trạng thái **tắt** nếu muốn quan sát cache thông thường (ở một số browser, khi DevTools mở tùy chọn này có thể thay đổi hành vi).
3. Tải trang lần đầu, ghi status, `Size/Transferred`, `Timing`, `Cache-Control` và `ETag` của asset.
4. Tải lại một lần nữa, quan sát nguồn **memory/disk cache**, transfer size và xem có HTTP request mạng mới hay không.
5. Thử reload thường và hard reload; lưu ý browser có thể gửi `Cache-Control: no-cache` hoặc conditional headers khác.
6. Quan sát request thứ ba sau khi entry stale: có conditional `If-None-Match`/`If-Modified-Since` và `304` không?
7. So sánh **asset có content hash** với endpoint `Cache-Control: no-store`; ghi rõ khác biệt.
8. Với CDN, kết hợp log/headers tại edge để phân biệt browser HIT với CDN HIT.

Không coi giao diện DevTools của mọi phiên bản browser giống nhau. Service worker, cache partitioning và extension có thể thay đổi đường đi; phải xem nguồn dữ liệu thực tế.

### 12.5. Mẹo tránh kết luận sai khi benchmark

- Không so lần đầu **cold browser cache** với lần sau **warm CDN + warmed connection** rồi quy toàn bộ lợi ích cho một nguyên nhân.
- Với HTTPS, request thứ hai có thể nhanh hơn chỉ vì **TCP/TLS/QUIC connection reuse**, dù response không cache.
- Cache HIT cho một URL khác query hoặc khác `Accept-Language` có thể là variant khác; đối chiếu `Vary`.
- Test ở một edge geography không chứng minh mọi CDN locations đã warm.
- Trong các phép đo, ghi **cache status + HTTP version + connection reuse + body size + latency** thay vì chỉ một số `time_total`.
- `Age` chỉ là một dấu hiệu về stored response, không thay cho origin request logs.
## 13. Lab Java: ETag, conditional GET và giới hạn của HTTP client

Lab sau minh họa **server cung cấp cache metadata/validator** và **client tự gửi revalidation**. Nó **không triển khai một CDN hoặc HTTP response cache thực thụ**. Java `java.net.http.HttpClient` không tự tạo persistent HTTP response cache chỉ vì đã khởi tạo client; việc **tái sử dụng TCP connection khác với tái sử dụng response body**.

### 13.1. Server trả `200` hoặc `304`

Tạo file `CacheValidationServer.java` với JDK 11+:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class CacheValidationServer {
    private static final String ETAG = "\"catalog-v1\"";
    private static final byte[] BODY =
            "{\"version\":1,\"items\":[\"coffee\",\"tea\"]}"
                    .getBytes(StandardCharsets.UTF_8);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8090), 0);
        server.createContext("/catalog", exchange -> {
            try {
                serveCatalog(exchange);
            } finally {
                exchange.close();
            }
        });
        server.start();
        System.out.println("GET http://127.0.0.1:8090/catalog");
    }

    private static void serveCatalog(HttpExchange exchange)
            throws IOException {
        if (!"/catalog".equals(exchange.getRequestURI().getPath())) {
            exchange.sendResponseHeaders(404, -1);
            return;
        }
        if (!"GET".equals(exchange.getRequestMethod())) {
            exchange.getResponseHeaders().set("Allow", "GET");
            exchange.sendResponseHeaders(405, -1);
            return;
        }

        exchange.getResponseHeaders().set(
                "Cache-Control", "public, max-age=30");
        exchange.getResponseHeaders().set("ETag", ETAG);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        String condition = exchange.getRequestHeaders()
                .getFirst("If-None-Match");

        if (ETAG.equals(condition)) {
            exchange.sendResponseHeaders(304, -1);
            System.out.println("Conditional GET -> 304");
            return;
        }

        exchange.sendResponseHeaders(200, BODY.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(BODY);
        }
        System.out.println("GET -> 200, body bytes=" + BODY.length);
    }
}
```

Chạy:

```bash
javac CacheValidationServer.java
java CacheValidationServer
```

**Giải thích:**

- `BODY.length` là số byte UTF-8 thực sự gửi, phù hợp với độ dài response, không đếm số ký tự.
- Server trả `ETag: "catalog-v1"` và `Cache-Control: public, max-age=30` để hỗ trợ freshness/validation ở một cache phù hợp.
- `304` được gửi **không có response content**; client/cache phải có body của response cũ.
- Lab so sánh **một chuỗi ETag duy nhất** để dễ học. Production phải parse đúng danh sách ETags, weak comparison, wildcard `*`, các request conditions và phương thức.
- Nếu `BODY` thay đổi, ETag phải được cập nhật. Nếu tiếp tục báo cùng validator trong khi body khác, server có thể trả `304` sai và khiến client dùng dữ liệu cũ.
- Server local này là lab HTTP/1.1 trên loopback, không có TLS, authentication, CDN hay durable storage.

### 13.2. Kiểm tra bằng curl

Trong terminal thứ hai:

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8090/catalog

curl -i -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8090/catalog

curl -i -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8090/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8090/catalog"

curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8090/catalog"

curl.exe -i -H 'If-None-Match: "catalog-v0"' "http://127.0.0.1:8090/catalog"
```

Kỳ vọng:

| Request | HTTP status | Body |
| --- | --- | --- |
| GET không có condition | `200 OK` | JSON đầy đủ |
| `If-None-Match: "catalog-v1"` | `304 Not Modified` | Không có content |
| `If-None-Match: "catalog-v0"` | `200 OK` | JSON đầy đủ |

**Đừng nhầm:** các lệnh curl trên **đều gửi request tới server**; `304` chỉ chứng minh server xử lý conditional GET và validator khớp, **không chứng minh curl tự cache**. Curl thông thường không tự giữ response body/metadata giữa các lần chạy như browser HTTP cache.

### 13.3. Java HttpClient giữ body cũ khi nhận 304

Tạo file `CacheValidationClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CacheValidationClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8090/catalog");
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest initial = HttpRequest.newBuilder(uri)
                .GET()
                .build();
        HttpResponse<String> first = client.send(
                initial, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String savedBody = first.body();
        String etag = first.headers().firstValue("ETag")
                .orElseThrow(() -> new IllegalStateException("Missing ETag"));

        HttpRequest conditional = HttpRequest.newBuilder(uri)
                .header("If-None-Match", etag)
                .GET()
                .build();
        HttpResponse<String> second = client.send(
                conditional, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println("304; reuse saved body: " + savedBody);
        } else if (second.statusCode() == 200) {
            System.out.println("200; new body: " + second.body());
        } else {
            System.out.println("Unexpected status: "
                    + second.statusCode());
        }
    }
}
```

Chạy:

```bash
javac CacheValidationClient.java
java CacheValidationClient
```

Trong code, hai biến `savedBody` và `etag` **do chính ứng dụng giữ**, không phải một HTTP cache tự động. Một cache production cần xử lý đầy đủ key/`Vary`, freshness, `Age`, metadata, ETag comparisons, response status, method, authorization, dung lượng, eviction và storage.

Việc dùng **cùng một HttpClient** có thể cho phép connection reuse, nhưng request thứ hai vẫn đi qua mạng. Khi nhận `304`, client **phải dùng body cũ**; `second.body()` không chứa JSON mới.

### 13.4. Quan sát browser HTTP cache với lab

Vì server trả `max-age=30`, bạn có thể mở `http://127.0.0.1:8090/catalog` trên browser, rồi thử:

1. Mở DevTools Network và bảo đảm **Disable cache** không bật.
2. Tải lần đầu, ghi `ETag`, `Cache-Control`, `Size` và HTTP status.
3. Điều hướng/fetch lại khi entry còn fresh, kiểm tra có dấu hiệu local HIT hay không.
4. Thử reload và sau khi stale để xem conditional `If-None-Match`/`304`, nếu browser thực hiện.
5. So sánh với việc bật Disable cache hoặc force reload.

Browser có thể áp reload semantics, cache partitioning hoặc eviction riêng, nên **không bảo đảm mọi lần reload đều local HIT**. Muốn kiểm tra CDN HIT, cần một caching reverse proxy thật cùng telemetry của nó; Java server trong lab chỉ cung cấp response headers/validators.
## 14. Case study: hiệu năng và tính đúng của HTTP cache

### 14.1. Static asset có hash: TTL dài nhưng cập nhật vẫn đúng

Một website phát `/assets/app.6b72a1.js` với `Cache-Control: public, max-age=31536000, immutable`. Lần deploy mới tạo `/assets/app.c91f32.js` và HTML trỏ đến URL mới.

**Phân tích:** URL đổi tạo cache key mới; bản cũ vẫn có thể được dùng ở những trang còn tham chiếu nó. Đây là cách phổ biến để cache dài hạn mà không cần xóa dữ liệu tại URL cũ. Điều kiện là **không thay bytes khi giữ nguyên tên asset có hash**.

### 14.2. CDN HIT, browser vẫn gửi request

Browser chưa có entry local nhưng CDN có fresh `GET /catalog`. Client nhận `200`, origin không ghi nhận GET lần này.

**Phân tích:** Có thể là CDN HIT chứ không phải browser HIT; vẫn có network client–edge. Phải xem telemetry CDN hoặc cache status, không chỉ status `200` để kết luận.

### 14.3. Trả sai ngôn ngữ vì thiếu `Vary`

Server chọn tiếng Việt khi `Accept-Language: vi` và tiếng Anh khi `Accept-Language: en`, nhưng response không có `Vary: Accept-Language`.

**Phân tích:** Cache có thể dùng nhầm variant. Cần sửa `Vary` và cache key, sau đó invalidate entry sai đã lưu. Không được sửa bằng cách tắt toàn bộ content negotiation nếu API vẫn cần đa ngôn ngữ.

### 14.4. `no-cache` bị hiểu lầm là “không lưu”

Origin trả `Cache-Control: no-cache` và `ETag: "v8"`. Browser lưu body, GET sau gửi `If-None-Match` rồi nhận `304`.

**Phân tích:** Có thể đúng hoàn toàn: cache đã revalidate trước khi reuse. Nếu dữ liệu cần cấm lưu HTTP cache, dùng `no-store` và kiểm soát những tầng lưu dữ liệu khác.

### 14.5. `/v1/me` của Alice bị cache rồi trả cho Bob

Gateway/CDN cache response có `Authorization` hoặc cookie theo một URL chung, không phân tách người dùng, khiến response riêng bị dùng lại.

**Phân tích:** Đây là sự cố bảo mật. Phải chặn shared caching của endpoint, purge stored entries, rà soát phạm vi ảnh hưởng, sửa auth/policy/cache key và thêm negative tests. **Không tăng hit ratio bằng cách thêm `public` lên JSON cá nhân**.

### 14.6. Cập nhật giá nhưng người dùng còn thấy giá cũ

Catalog dùng `s-maxage=600`. Hai phút sau origin cập nhật giá, shared cache vẫn giữ representation fresh theo TTL.

**Phân tích:** Cache có thể đang làm đúng header; chính policy không đáp ứng yêu cầu nghiệp vụ. Giảm TTL, purge theo event, revalidate hoặc không cache phần giá cần tính chính xác. Không suy cache freshness là lời hứa dữ liệu origin không đổi.

### 14.7. Origin trả `304`, client nhận `200`

CDN có response stale, gửi conditional GET tới origin, nhận `304`; CDN dùng body đã lưu và trả `200` đầy đủ cho browser.

**Phân tích:** Status ở **hai hop khác nhau** có thể khác mà vẫn đúng. `304` không có JSON body; cache phải có stored representation tương ứng.

### 14.8. Cached `404` che khuất tài nguyên mới

Một URL báo cáo chưa có file nên server trả `404`; cache lưu negative response. Sau đó worker tạo file nhưng client vẫn thấy `404` trong khoảng freshness.

**Phân tích:** Một số status như `404` có thể được cache theo semantics phù hợp. Tác vụ async nên có operation state/result URL rõ ràng và policy cho status chưa sẵn sàng, không mặc định để stale `404` che kết quả.

### 14.9. Stampede sau expiry

Một public key rất hot hết TTL đúng lúc có hàng nghìn GET, khiến origin bị dồn nhiều revalidation/miss.

**Phân tích:** Đo origin request spikes và thử request collapsing, refresh lock, TTL jitter hoặc stale-while-revalidate khi chính sách cho phép. Hit ratio trung bình cao không loại trừ spike ở p99.

### 14.10. TTFB thấp nhưng file 500 MB vẫn lâu

CDN HIT file lớn với TTFB 30 ms, nhưng mạng client tải mất nhiều phút.

**Phân tích:** Cache bỏ origin hop, không bỏ bytes client cần nhận. Đánh giá throughput, `Content-Length`, `Content-Encoding`, download/resume và `206 Partial Content` với `Content-Range`/validators phù hợp.

## 15. Câu hỏi tự kiểm tra

### Câu 1. Cache HIT có đồng nghĩa không dùng mạng?

**Không.** Browser local HIT có thể không có request mạng, CDN HIT vẫn có client–CDN transfer nhưng không gọi origin.

### Câu 2. `no-cache` và `no-store` có giống nhau?

**Không.** `no-cache` cho phép lưu nhưng yêu cầu validation trước reuse; `no-store` yêu cầu HTTP caches không lưu theo semantics.

### Câu 3. `private` nghĩa dữ liệu được mã hóa?

**Không.** Đây là chỉ thị về phạm vi cache, không phải TLS hoặc quyền truy cập.

### Câu 4. `max-age=120` nghĩa origin chắc chắn không đổi 120 giây?

**Không.** Nó là freshness policy; nếu origin thay đổi sớm, cached clients vẫn có thể thấy dữ liệu cũ cho đến khi cần revalidate/purge.

### Câu 5. `304` có body JSON mới để parse không?

**Không.** Nó không mang response content; cache sử dụng body đã lưu và cập nhật metadata theo quy tắc.

### Câu 6. `Vary: Accept-Encoding` giải quyết điều gì?

Giúp phân biệt representation được trả theo content coding như gzip/br/identity, tránh dùng sai variant.

### Câu 7. Có thể bỏ qua `?page=2` trong cache key để tăng HIT?

**Không**, khi query ảnh hưởng response. Gộp các representations khác nhau sẽ trả dữ liệu sai.

### Câu 8. 90% request HIT có chắc 90% bytes offloaded?

**Không.** Các MISS có thể là những file lớn. Đo thêm byte hit ratio và origin egress.

### Câu 9. HTTP/3 làm response tự động cacheable?

**Không.** Transport/framing khác, caching semantics vẫn dựa vào method, status, headers và policy.

### Câu 10. Hai lần curl đều `200` chứng minh lần hai cache HIT?

**Không.** Curl thông thường không tự lưu HTTP response cache giữa các lần chạy; cần browser/CDN/proxy telemetry.

### Câu 11. `If-None-Match` trả `304` có chứng minh CDN HIT?

**Không.** Nó chỉ cho thấy điều kiện validator được xử lý; có thể do chính origin trả trực tiếp.

### Câu 12. `Age: 35` và `max-age=120` nghĩa freshness mới bắt đầu lúc client nhận?

**Không.** Response đã có tuổi, còn freshness phải tính theo `Date`, `Age` và các quy tắc liên quan.

### Câu 13. Purge CDN bảo đảm xóa local browser cache của URL cũ?

**Không.** Browser có thể giữ fresh entry riêng. Asset versioning/content hash giúp chuyển sang URL mới.

### Câu 14. Có `Set-Cookie` thì mọi HTTP cache tự cấm lưu?

**Không có quy tắc chung như vậy.** Response chứa dữ liệu riêng cần explicit `private`/`no-store` hoặc thiết kế an toàn tương đương.

### Câu 15. Cache HIT 95% mà TTFB p99 vẫn xấu có hợp lý?

**Có.** Những MISS khó/đường upstream chậm có thể chi phối latency tail; cần đo riêng HIT/MISS và phân vị.

### Câu 16. `stale-while-revalidate` cho phép phục vụ stale mãi mãi?

**Không.** Đây là cơ chế giới hạn theo thời gian, support và policy; không làm dữ liệu nhạy cảm được phép stale vô hạn.

### Câu 17. HTTP cache có thể làm lộ thông tin dù giảm latency?

**Có.** Shared cache sai quyền hoặc cache key thiếu biến thể user/tenant có thể phát dữ liệu người này cho người khác.

### Câu 18. Vì sao `304` thường tiết kiệm bandwidth mà không loại bỏ origin work?

Conditional request vẫn có thể đi tới origin để kiểm tra validator; chỉ **body đầy đủ** được tránh truyền lại khi representation không đổi.

## 16. Checklist và tổng kết

### 16.1. Trước khi bật HTTP cache

1. **Loại tài nguyên:** static/public GET hay dữ liệu cá nhân/trạng thái nghiệp vụ?
2. **Phạm vi:** browser/private hay CDN/shared; có Authorization, Cookie, Set-Cookie không?
3. **Key/variant:** đầy đủ scheme, authority, path/query, method và request headers trong `Vary`?
4. **Freshness:** chấp nhận stale bao lâu? `max-age`, `s-maxage` phù hợp không?
5. **Validators:** ETag/Last-Modified có thay đổi đúng khi representation đổi?
6. **Invalidation:** TTL, purge, versioned asset URLs và tác động tới browser cache?
7. **Stale policy:** có cho stale-while-revalidate hoặc stale-if-error không, với dữ liệu nào?
8. **Hiệu năng:** có đo request HIT, byte HIT, origin offload, TTFB p50/p95/p99?
9. **Tài nguyên:** cache capacity, eviction, stampede, hot keys và origin protection?
10. **Bảo mật:** đã kiểm tra user/tenant isolation, authority, unkeyed inputs và cache poisoning?
11. **Phép thử:** browser cache, CDN cache, conditional requests và response statuses có được kiểm chứng riêng?
12. **Rollback:** khi cache sai, có cơ chế tắt policy/purge và khôi phục dữ liệu đúng?

### 16.2. Khi cache không đạt hiệu năng kỳ vọng

Đừng chỉ nhìn `HTTP 200`. Hãy kiểm tra **HIT/MISS/revalidation theo từng layer**, cache key, `Vary`, freshness, request directives, browser Disable cache, response body size, HTTP version và connection reuse. Đo số origin requests/bytes trước–sau và latency theo phân vị. Một CDN HIT vẫn có client–edge RTT; một browser HIT có thể không cần request mạng.

### 16.3. Khi cache trả dữ liệu sai

Ưu tiên **tính đúng và bảo mật**: hạn chế phục vụ entry lỗi, kiểm tra cache key và authority, auth/user scope, `Vary`, ETag, stale policy, purge và edge–browser propagation. Test lại các trường hợp user khác, ngôn ngữ khác, query khác, response đã cập nhật và `no-store`/`private` trước khi mở lại shared cache.

### 16.4. Những điểm cần nhớ

- **HTTP caching lưu và tái sử dụng responses có điều kiện**, giúp giảm network RTT, upstream bytes và công việc origin.
- **Browser HIT, CDN HIT và application data cache HIT là ba cơ chế khác nhau**; lợi ích ở các hop khác nhau.
- **Freshness không phải validation**: `max-age`/`s-maxage` quản lý độ mới, `ETag`/`If-None-Match`/`304` giúp tránh gửi lại body khi cần hỏi origin.
- **`no-cache` khác `no-store`**, `private` khác `public`; không dùng các headers này thay cho auth/TLS.
- **Cache key, `Vary` và content negotiation quyết định representation nào đúng với request**; thiếu một thành phần có thể gây sai nội dung hoặc rò rỉ dữ liệu.
- **Request hit ratio khác byte hit ratio**; phải xem origin offload, bandwidth, TTFB và latency tail.
- **Expiry, invalidation, versioned URLs và stale policies** quyết định độ trễ quan sát bản cập nhật.
- **HTTP/1.1, HTTP/2 và HTTP/3 giữ nguyên các ngữ nghĩa HTTP caching cốt lõi** dù cách truyền frames/streams khác nhau.
- **`304` không mang content**; curl gửi conditional GET không tự chứng minh có HTTP cache HIT.
- **Bảo mật và ngữ nghĩa nghiệp vụ phải đúng trước khi tăng hit ratio**.

Tư duy cuối cùng là ba câu hỏi: **“Response này có được phép dùng lại cho request hiện tại không?”, “Nó còn fresh hoặc đã được validation đúng chưa?”, “Nếu dùng lại, ta thật sự bỏ được bao nhiêu round trip, byte và công việc ở hop nào?”**. Trả lời rõ ba câu hỏi đó giúp áp dụng HTTP caching để **giảm độ trễ, giảm tải và giữ giao tiếp client–server đúng ngữ nghĩa**.
