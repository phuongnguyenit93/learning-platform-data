# Cache phía trình duyệt, proxy dùng chung và CDN

## 1. Tại sao HTTP cache không chỉ có một nơi lưu?

Trong chương **Cache HTTP** của module **DATA_CACHING**, giả sử một API Spring Boot trả thông tin sản phẩm, một website phục vụ JavaScript/CSS và người dùng truy cập từ nhiều quốc gia. Khi nhận một HTTP response, **không chỉ server ứng dụng** có thể tái sử dụng dữ liệu. Trình duyệt có thể lưu response cục bộ; một proxy dùng chung có thể phục vụ nhiều clients; CDN có thể giữ bản sao tại các điểm hiện diện gần người dùng.

~~~mermaid
flowchart LR
    U["Người dùng"] --> B["Browser HTTP cache<br/>private/client"]
    B --> P["Shared proxy / reverse proxy"]
    P --> E["CDN edge PoP"]
    E --> O["Origin web/API"]
    O --> R["Redis / Caffeine / database"]
    E -.->|Hit ở edge| B
    P -.->|Hit ở proxy| B
    B -.->|Hit ở browser| U
~~~

Đây là **sơ đồ logic**. Thứ tự thực tế phụ thuộc tuyến mạng: trình duyệt có thể kết nối **trực tiếp tới CDN**, CDN chính là reverse proxy dùng chung, và doanh nghiệp không nhất thiết có một shared proxy riêng nằm trước CDN. Browser cache nằm trên thiết bị người dùng; CDN edge nằm tại các PoP của nhà cung cấp; origin có thể dùng Caffeine/Redis ở phía ứng dụng.

Ba câu hỏi cốt lõi:

1. **Ai được tái sử dụng response?** Một browser cụ thể hay nhiều người dùng khác nhau?
2. **Được tái sử dụng trong bao lâu?** Response còn *fresh*, phải revalidate hay có thể phục vụ *stale* theo policy?
3. **Khi nội dung thay đổi, bản sao nào cần bị vô hiệu hóa?** Browser, từng proxy, nhiều CDN PoPs hay cache ở origin?

Mục tiêu **DATA_CACHING** là giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. HTTP caching giải quyết việc tái sử dụng **response** trên đường truyền, bổ sung — không thay thế — cache dữ liệu Caffeine/Redis bên trong service.

### 1.1. Kết quả học tập

Sau bài, bạn có thể:

- Phân biệt **browser/private cache**, **shared proxy/reverse proxy** và **CDN edge cache**.
- Thiết kế `Cache-Control` với `private`/`public`, `max-age`/`s-maxage`, `no-cache`/`no-store`, `must-revalidate` và stale directives.
- Giải thích `Age`, `Date`, `Expires`, freshness, validators `ETag`/`Last-Modified` và response `304 Not Modified`.
- Hiểu cache key của URL/query/method và `Vary`, tránh trộn representation hoặc leak response cá nhân.
- Chọn policy cho static hashed assets, HTML, public API, authenticated API và các dữ liệu cần nhất quán mạnh.
- Thiết kế **purge/invalidation** qua nhiều PoPs, versioned URLs, revalidation và sự cố origin.
- Viết Spring Boot response headers và kiểm thử đường browser → CDN → origin bằng DevTools, `curl`, metrics và fault injection.

## 2. Browser, shared proxy và CDN: ba phạm vi tin cậy

| Tầng | Ai quản lý? | Ai có thể hưởng lợi từ hit? | Đặc điểm chính | Rủi ro cần kiểm |
| --- | --- | --- | --- | --- |
| **Browser HTTP cache** | User agent/browser trên thiết bị | Chủ yếu chính browser/context đó | Có thể phục vụ không cần lên mạng, phụ thuộc browser policy | Dữ liệu cá nhân còn lưu trên thiết bị; logout không tự bảo đảm xóa mọi response |
| **Forward shared proxy** | Tổ chức/ISP/mạng doanh nghiệp | Nhiều clients được phép qua proxy | Cache chung trên luồng outbound traffic | Không được lưu/tiết lộ response private/auth sai policy |
| **Reverse proxy cache** | Chủ website/hệ thống trước origin | Nhiều visitors của website | Quy tắc định tuyến, key, TTL/eviction có thể cấu hình | Cache poisoning, sai key, stale invalidation |
| **CDN edge cache** | CDN trên nhiều PoPs | Nhiều users đi qua edge/PoP | Giảm RTT đến origin, giảm băng thông origin | Bản sao ở nhiều PoPs; propagation của purge, cache variation |
| **Origin Caffeine/Redis** | Application team | Requests đi tới origin | Cache kết quả tính toán/DB, độc lập với HTTP response cache | Cache key nghiệp vụ, transaction và source staleness |

**Private** và **shared** là thuật ngữ quan trọng của HTTP caching. `Cache-Control: private` không có nghĩa “response được mã hóa”; nó chỉ giới hạn việc **shared cache** lưu response. `Cache-Control: public` không có nghĩa response đã được kiểm tra không chứa thông tin cá nhân; lập trình viên vẫn phải đảm bảo nội dung thực sự an toàn để dùng chung.

### 2.1. Forward proxy và reverse proxy

- **Forward proxy** nhận yêu cầu thay mặt client và truy cập internet/origin; chính sách của proxy có thể ảnh hưởng nhiều clients.
- **Reverse proxy** là điểm vào trước application origin, ví dụ Nginx/Varnish hoặc một CDN; nó nhận yêu cầu tới tên miền của website.
- Cả hai **có thể** là shared HTTP caches, nhưng chỉ khi có caching được bật/cho phép. Một reverse proxy chỉ làm load balancing không mặc nhiên cache.
- CDN thường là **mạng reverse proxies phân tán** với nhiều PoPs, có thể có thêm tầng regional cache hoặc origin shield; topology và behavior phụ thuộc nhà cung cấp.

### 2.2. L1/L2 của HTTP khác L1/L2 của Caffeine/Redis

~~~text
HTTP hit ở browser:
  Request có thể KHÔNG rời khỏi thiết bị.

HTTP hit ở CDN:
  Request rời thiết bị, nhưng có thể KHÔNG chạm origin.

HTTP miss ở CDN, Redis hit tại origin:
  Request vẫn đi tới backend nhưng có thể KHÔNG chạm database.

HTTP miss ở tất cả tầng:
  Source có thể cần nạp dữ liệu, trả response và cho phép cache các tầng.
~~~

Vì vậy một con số “cache hit rate 95%” không đủ: phải biết **hit ở tầng nào**, có giảm network/CPU/DB QPS thực sự không và dữ liệu còn đúng freshness contract hay không.

## 3. Luồng HTTP cache: fresh hit, stale revalidation và miss

Một cache nhìn vào request và response để quyết định có thể lưu và tái sử dụng không. Với một **GET** cacheable thông thường:

~~~mermaid
flowchart TD
    A["GET /products/P123"] --> B{"Cache có response phù hợp key/Vary?"}
    B -->|Không| O["Forward request tới origin/tầng tiếp theo"]
    B -->|Có| C{"Response còn fresh?"}
    C -->|Có| H["Trả cached representation"]
    C -->|Không| D{"Có validator ETag/Last-Modified?"}
    D -->|Có| E["Conditional request If-None-Match / If-Modified-Since"]
    D -->|Không| O
    E --> F{"Upstream response?"}
    F -->|304 Not Modified| G["Cập nhật metadata, tái sử dụng body đã lưu"]
    F -->|200 hoặc response thay đổi| N["Cập nhật/thay cached response nếu được phép"]
    G --> H
    N --> H
    O --> N
~~~

### 3.1. Fresh hit

Nếu cache có response hợp lệ và **current age nhỏ hơn freshness lifetime** (sau khi áp các ràng buộc request/response), cache có thể trả từ bản lưu mà không gọi upstream. Browser hit tiết kiệm mạng; CDN hit tiết kiệm origin round trip.

### 3.2. Stale nhưng revalidation thành công

Khi response đã stale, cache có thể gửi **conditional GET** dựa trên validator. Nếu origin xác nhận không thay đổi, response `304 Not Modified` **không có representation body**; cache cập nhật metadata tương ứng rồi phục vụ **body đã lưu**. Người dùng vẫn nhận response nội dung như GET thành công thông thường, chứ không nhất thiết nhìn thấy “một trang 304”.

### 3.3. Cache miss hoặc response không được lưu

Khi không có bản copy sử dụng được, request đi tiếp tới shared cache/CDN/origin. Một response có `Cache-Control: no-store` là ví dụ không được cố tình lưu vào HTTP cache. Một response có `private` không được shared cache lưu nhưng browser cache có thể lưu nếu các điều kiện khác cho phép.

### 3.4. Không phải mọi request là GET đơn giản

Các quy tắc HTTP caching phụ thuộc **method, status, response headers, request directives và shared/private context**. Không giả định mọi POST/PUT/PATCH đều được cache như GET, hoặc tất cả status 200 đều mặc nhiên có TTL dài. Một số method/status có các quy tắc đặc biệt và có thể được cache khi có các điều kiện phù hợp, nhưng **GET/HEAD** là điểm xuất phát thông dụng nhất.

## 4. `Cache-Control`: cùng header, các tầng áp dụng khác nhau

`Cache-Control` là cơ chế chính để response và request mô tả chính sách caching. Các directives là **chỉ dẫn giao thức**, không phải một cron yêu cầu xóa object đúng tại giây thứ N. Cache cũng phải thỏa các điều kiện HTTP khác như authorization và representation matching.

### 4.1. Response directives thường gặp

| Directive | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `public` | Cho phép lưu ở shared cache khi các điều kiện HTTP tương ứng thỏa | Không tự kiểm PII/tenant isolation |
| `private` | Shared cache không được lưu response (không có field-name form) | Private/browser cache có thể lưu nếu không bị directive khác cấm |
| `no-store` | Cache không được cố tình lưu request/response tương ứng | Không đồng nghĩa xóa ngay mọi bản sao đã tồn tại trước đó |
| `no-cache` | Có thể lưu, nhưng **phải xác thực lại trước mỗi lần tái sử dụng** | **Không** đồng nghĩa “không được lưu” |
| `max-age=N` | Freshness lifetime N giây cho cache nói chung | Dựa trên response age, không phải luôn tính từ lúc client vừa nhận |
| `s-maxage=N` | Freshness lifetime dành cho **shared caches**, có ưu tiên hơn `max-age`/`Expires` ở shared cache | Không định TTL riêng cho browser |
| `must-revalidate` | Khi stale, không được tái sử dụng nếu chưa revalidate thành công, trừ trường hợp giao thức cho phép khác | Quan trọng trong sự cố upstream |
| `proxy-revalidate` | Ràng buộc revalidation khi stale cho shared caches | Không áp dụng giống hệt cho browser |
| `stale-while-revalidate=N` | Cho phép phục vụ stale trong cửa sổ N giây **sau khi stale** khi tiến hành revalidation | Mức hỗ trợ và cách revalidate phụ thuộc cache |
| `stale-if-error=N` | Cho phép dùng stale trong một số lỗi trong cửa sổ quy định | Không bảo đảm CDN nào cũng bật; không dùng bừa cho dữ liệu nhạy cảm |
| `immutable` | Gợi ý representation không đổi trong freshness lifetime | Hữu ích cho URL chứa content hash, không dành cho HTML có nội dung thay đổi cùng URL |
| `no-transform` | Hạn chế proxy thay đổi representation theo semantics directive | Khác với cấm lưu cache |

### 4.2. Ba ví dụ quan trọng

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
~~~

Một **browser cache** có thể giữ response trong 60 giây nếu điều kiện phù hợp; **shared proxy/CDN HTTP cache tuân thủ chuẩn không được lưu** response này. Điều đó không làm response an toàn khi browser dùng chung thiết bị, hoặc khi request không kiểm authorization đúng.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
~~~

Browser có freshness lifetime 30 giây; shared caches có thể xem response fresh 120 giây khi không bị directive/ràng buộc khác chi phối. **Đó không phải cam kết phản hồi luôn có tuổi tối đa 120 giây tính từ DB commit.** Phải phân biệt tuổi response, propagation, revalidation và dữ liệu nguồn.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "product-P123-r21"
~~~

Browser/proxy có thể giữ một bản copy nhưng **phải revalidate** trước khi tái sử dụng. Nếu không đổi, upstream trả `304` và body không phải tải lại. Điều này khác `no-store`: không cố tình lưu response.

### 4.3. Các response directives không có nghĩa “always cache”

Ngay cả khi response có `public` hoặc `max-age`, shared cache còn phải kiểm **request Authorization**, method, status, `Vary` và các điều kiện khác. CDN có thể áp chính sách riêng bỏ qua hoặc thay đổi các header theo cấu hình, nhưng khi đó phải được ghi nhận như một **hành vi CDN cụ thể**, không phải bảo đảm của HTTP.

## 5. `Age`, `Date`, `Expires` và tính độ mới đúng ở nhiều tầng

Một sai lầm phổ biến là **cấp lại nguyên TTL mỗi khi response chuyển tầng**, ví dụ origin trả TTL 120 giây, CDN giữ 110 giây, rồi browser lại được tính 120 giây mới. HTTP caching có cơ chế tính **response age** và freshness nhằm tránh hiểu rằng cứ vừa nhận response là bản thân nội dung vừa được tạo.

### 5.1. Freshness lifetime khác current age

Khái niệm:

\[
\text{fresh khi } \text{currentAge} < \text{freshnessLifetime}
\]

Với `Cache-Control: max-age=120`, freshness lifetime thường là 120 giây (khi không có directive ưu tiên hơn ở cache đó). Cache sử dụng `Date`, `Age`, thời điểm gửi/nhận và thời gian resident để đánh giá tuổi theo thuật toán HTTP caching. **Không chỉ lấy `now - Date` một cách ngây thơ** khi có network delay, đồng hồ lệch và nhiều hops.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Cache-Control: public, max-age=120
Age: 70
ETag: "catalog-v21"
~~~

Nếu `Age: 70` là tuổi response tại lúc nhận và bỏ qua ít giây network/processing để minh họa, response còn khoảng **50 giây fresh**, **không phải 120 giây mới**. Khi CDN nhận response từ một shared cache trước đó và phục vụ lại, nó phải tính tuổi tích lũy theo quy tắc HTTP.

### 5.2. `Age` nói về tuổi của response, không nói “giá sản phẩm chắc chắn đúng”

`Age` là ước lượng tuổi của response tính từ khi origin tạo/xác thực response theo giao thức, **không phải thời gian kể từ lần commit cuối trong PostgreSQL**. Một API có thể tự đọc từ Redis snapshot đã 2 phút tuổi, tạo HTTP response mới với `Age: 0`; response vẫn có thể chứa dữ liệu nguồn cũ.

Vì vậy với hợp đồng freshness nghiêm ngặt, cần metadata như `sourceRevision`, `sourceReadAt` hoặc validation tại nguồn, ngoài các HTTP headers.

### 5.3. `Expires` và mức ưu tiên

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Expires: Sat, 05 Dec 2026 02:05:00 GMT
~~~

`Expires` chỉ thời điểm hết freshness dưới dạng HTTP-date. Khi response có `max-age` hợp lệ, `max-age` có ưu tiên so với `Expires`; tại shared cache, `s-maxage` phù hợp sẽ có ưu tiên hơn. `Expires` vẫn hữu ích với một số clients/cấu hình cũ nhưng không nên để các giá trị mâu thuẫn khó lý giải.

### 5.4. Heuristic freshness không phải hợp đồng TTL nghiệp vụ

Nếu response không có freshness directive rõ ràng, một cache đôi khi có thể tính **heuristic freshness** cho những response/status đủ điều kiện, có thể dựa trên `Last-Modified` hoặc chính sách provider. Điều này làm các response tưởng “không cấu hình cache” vẫn có thể được giữ trong một số tình huống.

Đối với dữ liệu có yêu cầu độ mới, **gửi `Cache-Control` rõ ràng** thay vì trông chờ heuristic của browser, proxy hoặc CDN. Đừng coi việc thiếu `max-age` là tương đương `no-store`.

### 5.5. Request directives cũng ảnh hưởng việc tái sử dụng

Client có thể gửi:

~~~http
GET /products/P123 HTTP/1.1
Host: shop.example
Cache-Control: no-cache
~~~

Ý nghĩa cơ bản: yêu cầu các cache **không dùng stored response để đáp ứng mà chưa revalidate** với upstream. `Cache-Control: max-age=0` thường được browser sử dụng để thúc đẩy revalidation, nhưng không giống hoàn toàn `no-store`.

Các request directives khác như `only-if-cached`, `min-fresh` và `max-stale` có semantics riêng và không phải tất cả browser/CDN đều hỗ trợ như nhau; `max-stale` cũng không thể vượt qua mọi response restriction như `must-revalidate`. Không thiết kế tính đúng đắn chỉ trên giả định một extension directive được mọi hop hiểu.

## 6. ETag, Last-Modified và conditional requests: tiết kiệm bytes khi stale

Nếu response đã stale nhưng representation **không đổi**, việc tải lại toàn bộ body là lãng phí. HTTP có **validators** để kiểm tra xem có cần gửi body mới không.

### 6.1. Vòng đời ETag/304

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as CDN / proxy
    participant O as Origin API
    B->>C: GET /products/P123
    C->>O: GET /products/P123
    O-->>C: 200 + body + ETag "P123-v21" + max-age=30
    C-->>B: 200 + body + ETag
    Note over B: Sau khi response stale
    B->>C: GET + If-None-Match: "P123-v21"
    C->>O: Conditional GET nếu cần upstream validation
    O-->>C: 304 Not Modified
    C-->>B: 304 hoặc response được phục vụ theo policy
    Note over B: Sử dụng body đã lưu, cập nhật metadata
~~~

Sơ đồ thể hiện một tuyến **có thể xảy ra**. CDN cũng có thể tự phục vụ một response còn fresh mà không hỏi origin; cache trung gian có thể revalidate thay mặt browser. Không phải mọi lần browser gửi điều kiện đều bắt buộc đi đến origin.

### 6.2. Strong ETag và weak ETag

~~~http
ETag: "product-P123-body-sha256-abc"
ETag: W/"product-P123-r21"
~~~

- **Strong ETag** biểu thị điều kiện tương đương byte-for-byte của representation theo HTTP validator semantics; nên phát khi origin xác định strong representation version thực sự.
- **Weak ETag** (tiền tố `W/`) thích hợp cho semantic equivalence trong cache revalidation khi bytes có thể khác nhưng representation vẫn đủ tương đương.
- `If-None-Match` với GET/HEAD thường dùng **weak comparison** để kiểm representation chưa đổi cho mục đích cache.
- `If-Match` dùng trong optimistic concurrency updates đòi **strong comparison**; một weak ETag không thay thế version guard cho update giao dịch.

Không tự lấy một DB revision rồi tuyên bố đó là strong ETag nếu output thực tế thay đổi theo locale, compression, field visibility, feature flags hoặc serialization mà revision không phản ánh.

### 6.3. Conditional GET

~~~http
GET /products/P123 HTTP/1.1
Host: shop.example
If-None-Match: "product-P123-r21"
~~~

Nếu selected representation vẫn khớp validator theo quy tắc HTTP, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-P123-r21"
Cache-Control: public, max-age=30, s-maxage=90
Date: Sat, 05 Dec 2026 02:01:00 GMT
~~~

Không gửi body representation trong `304`. Cache cập nhật metadata của stored response theo quy tắc giao thức. `304` tiết kiệm **response body bytes**, nhưng vẫn có một round trip đến hop xác thực. Browser fresh hit không gửi request mới còn tiết kiệm hơn về mạng.

### 6.4. Last-Modified và If-Modified-Since

~~~http
Last-Modified: Fri, 04 Dec 2026 09:30:00 GMT
~~~

Khi revalidate:

~~~http
If-Modified-Since: Fri, 04 Dec 2026 09:30:00 GMT
~~~

`Last-Modified` dễ sinh từ timestamp của file hoặc source record, nhưng độ phân giải thời gian/đồng hồ có thể không đủ để phân biệt hai updates rất gần nhau. Với API có revision chắc chắn, ETag được xây dựng đúng theo selected representation thường đáng tin cậy hơn cho validation. Nếu request gửi cả `If-None-Match` và `If-Modified-Since`, origin phải áp dụng thứ tự ưu tiên của HTTP preconditions, không tự coi hai điều kiện độc lập bắt buộc cùng đạt.

### 6.5. Validators không thay thế TTL

`ETag` cho biết **cách hỏi lại xem representation có đổi không**; `max-age` quyết định **bao lâu cache có thể dùng response mà không hỏi lại**. Có thể:

~~~http
Cache-Control: no-cache
ETag: "price-P123-r21"
~~~

Mỗi lần tái sử dụng cần xác thực, dù body chỉ gửi lại khi cần. Hoặc:

~~~http
Cache-Control: public, max-age=300
ETag: "asset-sha256-abc"
~~~

Trong freshness window, cache có thể phục vụ ngay, dù origin đã phát bản mới tại cùng URL sau 10 giây. Với URL content-hashed bất biến, điều này là chủ đích; với dữ liệu động, cần policy phù hợp và invalidation.

## 7. Cache key của HTTP: URL chưa chắc đã đủ

Trong hệ Caffeine/Redis, cache key thường là tenant + ID + phiên bản. Với HTTP, cache thường bắt đầu từ **request method, target URI** và các khía cạnh request được `Vary` hoặc cấu hình cache key yêu cầu; một CDN có thể tùy biến thêm theo host, protocol, headers, cookies, query parameters và device class.

### 7.1. Các URL gần giống không mặc định là một cache item

~~~text
https://shop.example/products/P123?locale=vi&currency=VND
https://shop.example/products/P123?currency=VND&locale=vi
https://shop.example/products/P123?locale=en&currency=USD
https://shop.example/products/P123?locale=vi&currency=VND&debug=true
~~~

Một số query permutations có thể đại diện cùng semantics nhưng khác chuỗi URI, tạo **cache fragmentation**. Ngược lại, bỏ qua tham số `currency` hoặc `locale` vì muốn tăng hit rate có thể trả sai giá/ngôn ngữ. Chỉ canonicalize nếu ứng dụng có một định nghĩa chuẩn về equivalence (thứ tự params, duplicate keys, encoding, default values).

### 7.2. `Vary` chọn representation theo request headers

~~~http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=120, max-age=30
Vary: Accept-Language
Content-Language: vi
~~~

`Vary: Accept-Language` báo cho cache rằng một stored response chỉ được dùng lại cho những request có header tương ứng thỏa matching rules. Nếu origin trả tiếng Việt hoặc tiếng Anh theo `Accept-Language` mà bỏ `Vary`, shared cache có thể trộn hai variants.

Ví dụ:

~~~http
Vary: Accept-Encoding
~~~

Giúp phân biệt các encoding representations theo HTTP semantics. Proxy/CDN thường xử lý nén gzip/br và `Vary`, nhưng behavior thực còn phụ thuộc cấu hình nén/normalization. ETag strong cũng phải gắn đúng selected representation.

### 7.3. `Vary` không tự bổ sung mọi dimension

Nếu nội dung phụ thuộc `X-Tenant-ID` mà cache key/CDN không phân biệt tenant, hoặc origin không tuyên bố header variation phù hợp, có thể rò dữ liệu chéo tenant. Đối với nội dung riêng tư, **`Cache-Control: private/no-store` thường là điểm khởi đầu an toàn hơn** so với cố tạo hàng nghìn variants bằng `Vary: Authorization, Cookie`.

`Vary: *` báo selected representation không thể được dùng để đáp ứng request sau bằng phép so khớp thông thường; không phải cách “cache mọi variation”. Tránh `Vary` theo header có giá trị biến thiên quá lớn như request ID hay token ngẫu nhiên vì sẽ **nổ cardinality** và làm hit ratio gần zero.

### 7.4. CDN cache key tùy chỉnh phải thống nhất với origin

Một số CDN cho phép **bỏ query params tracking** (ví dụ `utm_source`) khỏi cache key để cải thiện hit ratio. Chỉ làm nếu origin response thật sự **không đổi** theo params đó. Nếu bỏ `preview=true`, `userSegment` hoặc `currency`, đó có thể là cache poisoning hoặc data leak.

Các thay đổi CDN cache key có thể không giống cache key của browser; phải kiểm từng layer. Không giả định `Vary` và customized CDN key luôn được CDN tự hiểu giống nhau khi có các rules override.

## 8. Browser HTTP cache: nhanh nhất cho người dùng nhưng khó “purge” từ xa

Browser cache giúp thiết bị tái sử dụng response khi tải lại trang, chuyển route hoặc sử dụng nhiều trang có chung assets. Khi browser hit fresh response, **không cần gửi request tới CDN hoặc origin**.

### 8.1. Memory cache và disk cache không phải hợp đồng API

DevTools có thể hiển thị những mô tả như `from memory cache`, `from disk cache` hoặc `304`. Đây là chi tiết triển khai tùy browser, session, bộ nhớ và policy. Ứng dụng **không nên dựa vào việc một response nhất định sẽ nằm trong RAM hay đĩa**, mà dựa trên HTTP caching semantics.

Một response có `Cache-Control: private, max-age=60` có thể được browser lưu, nhưng browser còn chịu quota, privacy settings, người dùng xóa dữ liệu, browsing mode, network policy hoặc partitioning. **max-age là thời gian có thể xem fresh khi đã lưu, không phải lời hứa browser chắc chắn giữ bản copy suốt 60 giây**.

### 8.2. Cache partitioning và các ranh giới bảo mật hiện đại

Nhiều browser triển khai các cơ chế **network cache partitioning** theo site hoặc ngữ cảnh riêng tư để hạn chế theo dõi xuyên website. Vì thế một static asset cùng URL xuất hiện trên hai website khác nhau **không nhất thiết** chia sẻ đúng một cache entry vật lý. Behavior thay đổi giữa browsers/versions; không thiết kế capacity estimate dựa trên giả định mọi trang trên internet đều chia sẻ một response cache.

### 8.3. Browser HTTP cache khác Service Worker Cache API

~~~text
Browser HTTP cache:
    Điều khiển chủ yếu qua HTTP headers, cache algorithm của browser.

Service Worker Cache API:
    Script ứng dụng có thể chủ động lưu/đọc/delete Response objects.
    Có thể tồn tại riêng với cơ chế HTTP cache của browser.

Back/forward cache (bfcache):
    Browser có thể lưu trạng thái một trang để quay lại nhanh,
    không đồng nghĩa HTTP response cache.
~~~

Thêm `Cache-Control: no-store` không được xem là một “lệnh xóa mọi bản sao trong Service Worker Cache API” do application tạo; logout flow cần quản lý cả storage do ứng dụng kiểm soát, session/token, service worker và các lớp dữ liệu client theo security requirements. Behavior bfcache cũng là phạm vi riêng của browser và có thể thay đổi; không suy từ response HTTP cache headers một cách đơn giản.

### 8.4. Reload, hard reload và chế độ “Disable cache”

Browser reload thông thường có thể phát conditional request hoặc dùng policy phù hợp. Hard reload/DevTools `Disable cache` có thể bypass HTTP cache trong phạm vi nhất định tùy trình duyệt, làm kết quả quan sát khác thực tế người dùng.

Khi đo browser hit:

1. Dùng phiên thường và phiên DevTools để phân biệt.
2. Xem **request headers và response headers**, không chỉ cột `Size`.
3. Kiểm response có `Age` hoặc `304` ở tuyến proxy/CDN không.
4. Phân biệt browser hit không gửi request với CDN hit vẫn có network request.
5. Lưu ý service worker có thể intercept requests và thay đổi luồng.

### 8.5. Browser không tự nhận CDN purge

Nếu một CDN purge key `/assets/app.js`, browser đang giữ **fresh copy** của `/assets/app.js` có thể tiếp tục sử dụng mà không gửi request, nên **CDN purge không thu hồi được bản browser đã lưu**. Đây là lý do static assets nên có **URL mang content hash** thay vì ghi đè file tại một URL dài hạn.

## 9. Shared proxy cache: cache chung đòi ranh giới dữ liệu rõ ràng

Shared cache có thể phục vụ nhiều người dùng; vì vậy một sai lầm cache key hoặc header có thể dẫn tới **rò dữ liệu xuyên tài khoản**. Redis origin cache có key tenant-aware chưa đủ nếu HTTP layer phía trước dùng chung URL mà không phân biệt response variations.

### 9.1. Những gì shared cache phải cân nhắc

Một shared cache HTTP tuân thủ chuẩn chỉ được lưu/tái sử dụng khi method/status/headers và **yêu cầu Authorization** đáp ứng điều kiện caching. Đặc biệt, response cho request có `Authorization` thông thường **không được dùng như shared cache entry** trừ khi response chứa một directive cho phép phù hợp theo HTTP caching rules, chẳng hạn `public` hoặc `s-maxage` trong bối cảnh thích hợp. Đây là một **quy tắc bảo vệ**, không phải lý do tự động gắn `public` vào authenticated endpoints.

~~~http
GET /api/me HTTP/1.1
Host: shop.example
Authorization: Bearer [redacted]
~~~

Phản hồi chứa hồ sơ riêng không nên được shared proxy/CDN lưu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

Hai directives có phần trùng mục tiêu và `no-store` là lựa chọn mạnh hơn về **không lưu response**; việc ghi cả hai có thể làm ý định bảo vệ dễ nhận biết. Tuy nhiên headers không thay authorization/transport security đúng, và bản copy đã bị lưu sai trước đó có thể cần biện pháp xử lý riêng.

### 9.2. Cookie và Set-Cookie không tự tạo một lớp bảo vệ hoàn chỉnh

Header `Cookie` ở request hoặc `Set-Cookie` ở response **không phải lúc nào cũng tự động cấm lưu response** theo mọi trường hợp của HTTP. Hành vi shared cache/CDN còn chịu ràng buộc HTTP và các bypass/cache rules cụ thể.

Ví dụ nguy hiểm:

~~~http
GET /dashboard HTTP/1.1
Cookie: session=...

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=600
Set-Cookie: session=...
~~~

Nếu body hoặc headers thay đổi theo người dùng và CDN bị cấu hình lưu/phục vụ chung theo URL, có thể rò profile, giỏ hàng hoặc cookie. **Không coi việc CDN “mặc định bypass có Cookie” là một bảo đảm bảo mật** nếu chưa test đúng product/configuration.

### 9.3. Proxy không thể sửa key thiếu ngữ nghĩa một cách thần kỳ

~~~text
GET /api/product/P123      -> payload phụ thuộc tenant 42
GET /api/product/P123      -> payload phụ thuộc tenant 99
~~~

Nếu hai requests dùng URL giống nhau nhưng response khác theo identity, phải **cấm shared caching** hoặc xây một cache key có scope đúng và một hợp đồng authorization an toàn. Chọn `Vary: Authorization` chỉ để “cho phép shared caching tài khoản” tạo rủi ro lớn về token cardinality, misconfiguration và dữ liệu tồn tại sau logout; với dữ liệu private, dùng `private/no-store` thường đơn giản và đáng tin hơn.

### 9.4. Forward proxy không còn là tầng bắt buộc của mọi kết nối

Không phải mọi request đi qua một forward proxy cache. HTTPS/TLS, HTTP/2/3, thiết lập mạng và browser privacy có thể hạn chế vị trí proxy có thể quan sát nội dung. Reverse proxy/CDN do website điều khiển thường nằm ở **điểm kết thúc TLS được ủy quyền** nếu muốn cache response HTTPS. Không giả định một proxy ngẫu nhiên trên mạng có thể nhìn và cache nội dung HTTPS đã mã hóa.

### 9.5. Shared cache lưu được không có nghĩa “luôn được phục vụ”

Sau khi response được lưu, cache vẫn phải kiểm:

- Freshness (`Age` so với `s-maxage`/`max-age`).
- `Vary`/request matching và các constraints của status/method.
- Request `Cache-Control` và conditional headers.
- Revalidation khi `no-cache` hoặc stale theo contract.
- Các quy tắc bảo vệ authenticated responses và headers.
- Provider override rules, error handling và cache key policy.

Vì vậy một response có thể được lưu nhưng **không được phép phục vụ cho request hiện tại**.

## 10. CDN edge caching: đưa bản sao tới gần user và giảm origin load

CDN thường đặt nhiều **PoPs (points of presence)** ở các vùng địa lý. Khi user truy cập `shop.example` qua CDN, edge có thể trả nội dung từ local cache hoặc đi tới tầng cache khác/origin. Cùng một URL có thể đang hit ở PoP A nhưng miss ở PoP B.

~~~mermaid
flowchart TD
    A["Người dùng vùng A"] --> EA["CDN edge A"]
    B["Người dùng vùng B"] --> EB["CDN edge B"]
    EA --> S["Regional cache / Origin shield (nếu cấu hình)"]
    EB --> S
    S --> O["Origin Spring Boot"]
    O --> D["Caffeine / Redis / DB"]
~~~

### 10.1. Hit/miss là trạng thái theo PoP và cache key

~~~text
PoP A: /assets/app.abc123.js -> HIT, Age 30
PoP B: /assets/app.abc123.js -> MISS, fetch from origin
PoP C: /assets/app.abc123.js -> STALE, revalidate
~~~

“CDN hit ratio 90%” là số liệu tổng hợp. Nó có thể giấu một PoP liên tục miss vì traffic nhỏ, một variant `Accept-Language` ít dùng, hay một URL có query params ngẫu nhiên làm key fragmentation.

### 10.2. Origin shield / hierarchical caching

Một số CDN cung cấp **origin shield**, regional cache hoặc tầng trung gian để nhiều edge misses cùng được phục vụ bởi một shared tier trước khi chạm origin:

~~~text
Edge A MISS ─┐
Edge B MISS ─┼─> Regional cache HIT -> không gọi origin.
Edge C MISS ─┘
~~~

Đây là một lựa chọn cấu hình/kiến trúc, **không phải tính năng bắt buộc của mọi CDN**. Thêm tầng giúp giảm origin requests nhưng có thể tăng độ phức tạp của revalidation/purge, cache age và tail latency ở một số tuyến. Đo trên traffic thật.

### 10.3. CDN không chỉ là storage

CDN có thể cung cấp:

- TLS termination và HTTP/2/3, connection reuse.
- Compression, image optimization/transformation theo cấu hình.
- Request routing, edge functions, security controls.
- Custom cache key, bypass, stale on error, purge APIs.

Nhưng mỗi khả năng có **semantics và giới hạn cụ thể theo nhà cung cấp**. Đừng suy từ một CDN rằng CDN khác hỗ trợ cùng `Surrogate-Control`, soft purge, cache tags hoặc origin shield.

### 10.4. CDN chỉ giúp khi nội dung cacheable và đúng key

Một endpoint `/api/me` luôn trả nội dung riêng tư thì CDN có thể vẫn hữu ích về TLS/network routing, nhưng **không nên cache body dùng chung**. Trong khi đó một tệp JS content-hashed được truy cập hàng triệu lần phù hợp để cache lâu ở edge và browser. Giá trị của CDN không đồng nghĩa mọi endpoint nên `public, s-maxage=86400`.

### 10.5. Multi-PoP làm invalidation phức tạp

Khi origin product revision đổi:

~~~text
DB commit v22
CDN PoP A vẫn giữ v21
CDN PoP B vẫn giữ v21
CDN PoP C đã lấy v22
Browser X vẫn giữ v21 với max-age chưa hết
~~~

Một purge request tới CDN có thể cần propagation qua nhiều PoPs và cache tiers. **Không mặc định purge hoàn tất ở mọi PoP cùng thời điểm**; kiểm provider SLA, APIs, retry behavior và status thật. Browser cache không nhận purge signal trực tiếp chỉ vì CDN đã xóa.

## 11. Chọn policy theo loại nội dung: tài nguyên tĩnh, HTML, API và dữ liệu riêng

Không có một `Cache-Control` dùng tốt cho mọi URL. Các response có **tần suất thay đổi, rủi ro, key cardinality và khả năng invalidation** khác nhau.

### 11.1. Static assets có content hash

~~~http
GET /assets/app.9f0c2a4e.js HTTP/1.1
Host: shop.example

HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
ETag: "app-9f0c2a4e"
~~~

**Điều kiện tiên quyết:** URL chứa content hash **thực sự đổi khi bytes của asset đổi**; deployment không ghi đè bytes khác tại cùng URL cũ. Một năm TTL là ví dụ thường dùng cho **immutable assets**, không phải quy tắc cho mọi file JS.

Khi deploy phiên bản mới:

~~~text
Trước: /assets/app.9f0c2a4e.js
Sau:   /assets/app.a7b3d1c9.js
~~~

HTML mới tham chiếu URL mới; browser còn giữ bản cũ tại URL cũ cũng không gây sai representation. Đây là **cache busting bằng URL versioning**, thường hiệu quả hơn cố purge trình duyệt.

### 11.2. HTML entry point / index page

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: no-cache
ETag: W/"homepage-deploy-r42"
~~~

Một HTML entry point có thể giữ để conditional revalidation, nhưng cần được kiểm lại trước khi dùng, giúp user sớm thấy asset URLs mới. Với trang có nội dung cá nhân, thêm ràng buộc **private/no-store** theo mức nhạy cảm, không áp cùng policy của landing page công khai.

### 11.3. Public catalog API có stale budget rõ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=20, s-maxage=60
ETag: W/"product-P123-r21-locale-vi"
Vary: Accept-Language
~~~

Ví dụ cho phép browser giữ 20 giây, shared caches giữ 60 giây. Chỉ dùng khi response **thực sự giống nhau giữa mọi viewers thuộc cùng variant**, không chứa session/cart/discount cá nhân. Nếu display price phải cập nhật trong 5 giây, `s-maxage=60` là sai policy dù HTTP hợp lệ.

### 11.4. API cho tài khoản đã đăng nhập

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

Đường `/api/me`, payment status, permissions và thông tin tài chính cá nhân thường đòi chính sách không lưu ở shared cache, và có thể cần `no-store` cả ở browser vì nhạy cảm. Không coi `private` là encryption hay token revocation.

### 11.5. 404, redirect và response lỗi cũng cần policy

Không chỉ `200 OK` mới có khả năng được cache theo HTTP. Một số status (ví dụ `301`, `404` hoặc các status có cacheability rules phù hợp) có thể được cache trong những điều kiện nhất định, kể cả heuristic.

Nếu entity `P404` chưa tồn tại nhưng sắp được tạo, một `404` bị giữ lâu ở CDN có thể tạo **negative caching stale**: người dùng vẫn thấy “not found” dù DB đã có dữ liệu. Đặt policy rõ, TTL ngắn hoặc no-store cho lỗi có tính tạm thời, và purge khi tạo entity nếu shared cache đã lưu 404.

Đừng gửi `public, s-maxage=600` cho response `500` chứa lỗi nội bộ, request IDs hoặc dữ liệu nhạy cảm. Một CDN có thể có **error caching** riêng: kiểm config thay vì suy mọi `5xx` đều không được cache.

### 11.6. Bảng policy gợi ý để thảo luận

| Resource | Browser | Shared proxy/CDN | Invalidation |
| --- | --- | --- | --- |
| JS/CSS/image URL content-hashed | Fresh dài, `immutable` | Fresh dài | URL mới khi bytes đổi |
| Public HTML entry page | `no-cache` + validator | Revalidate hoặc TTL ngắn nếu phù hợp | Thay HTML/deploy, có thể purge CDN |
| Public product details | `max-age` ngắn theo budget | `s-maxage` riêng nếu được phép | ETag/revision, purge theo product/event |
| Search result query | TTL ngắn hoặc no-cache | Chỉ khi query/user scope được xác định đúng | Query key, index change, tag/dependency |
| Profile/cart/payment | `private, no-store` tùy mức nhạy cảm | Không shared-store | Authorization + session management |
| Temporary 404/5xx | Policy rõ, thường rất ngắn/không lưu | Hết sức thận trọng với negative/error caching | Tạo entity hoặc service hồi phục |

Các số giây chỉ nên được quyết định **sau khi chốt freshness/consistency contract và có measurements**. Với endpoint có giỏ hàng, giá theo từng khách hoặc permission, “CDN hit ratio cao hơn” không phải ưu tiên hơn tính đúng đắn.

## 12. Invalidation và purge: cache ở nhiều PoPs không tự cập nhật sau DB commit

### 12.1. TTL là hạn tự nhiên, purge là yêu cầu chủ động

Khi source thay đổi:

~~~text
Database product P123: revision 21 -> 22
Origin Caffeine/Redis: có thể vẫn giữ revision 21
CDN PoPs: có thể đang giữ HTTP response revision 21
Browser: có thể đang giữ một bản fresh revision 21
~~~

**TTL expiration** khiến mỗi tầng ngừng coi bản lưu fresh khi quá hạn. **Purge/invalidation** yêu cầu xóa hoặc làm stale những bản đã lưu trước hạn. Cả hai không tự chứng minh tất cả requests sau DB commit đã thấy revision 22.

### 12.2. Purge theo URL, theo tag và purge toàn bộ

Các kiểu thao tác phổ biến ở CDN (tùy nhà cung cấp):

| Cách purge | Lợi điểm | Nguy cơ |
| --- | --- | --- |
| **URL** `/products/P123` | Nhắm một target cụ thể | Có thể bỏ sót query/locale/currency/headers variants |
| **Cache tag / surrogate key** | Invalidate nhóm URL cùng phụ thuộc product/category | Provider-specific, phải gắn tags đúng ở tất cả variants |
| **Prefix/path** | Tiện cho deploy/namespace cụ thể | Không phải CDN nào hỗ trợ; phạm vi có thể rộng |
| **Purge all** | Đơn giản về ý nghĩa | Cold miss đồng loạt, tăng origin QPS, thời gian phục hồi dài |
| **Soft purge / mark stale** | Có thể cho phép revalidation/fallback từ bản cũ | Phụ thuộc CDN; giới hạn stale và origin error phải rõ |

`Surrogate-Key`, `Cache-Tag`, `CDN-Cache-Control` hoặc `Surrogate-Control` là các cơ chế/header có mức hỗ trợ **tùy CDN/ứng dụng**; không phải mọi nhà cung cấp đều cùng parse, ưu tiên hay bảo đảm propagation như nhau. Phải dựa trên tài liệu và version thực tế của provider khi triển khai.

### 12.3. Sự kiện nguồn nên bắt đầu sau commit

Một chuỗi kiến trúc:

~~~mermaid
sequenceDiagram
    participant W as Writer service
    participant D as PostgreSQL
    participant O as Outbox relay
    participant C as Cache invalidator
    participant E as CDN provider
    W->>D: UPDATE product revision 22 + INSERT outbox
    D-->>W: COMMIT
    O->>D: Fetch committed event
    D-->>O: ProductChanged(P123, revision 22)
    O->>C: Publish event (at least once)
    C->>C: Invalidate Caffeine/Redis với version guard
    C->>E: Purge URLs/tags liên quan
    E-->>C: Accepted / operation status
~~~

**Ghi cùng transaction** bản cập nhật và outbox event tránh trường hợp DB commit nhưng process chết trước khi phát event. Tuy nhiên relay/consumer/CDN APIs có thể retry, duplicate, out-of-order hoặc bị chậm; cần idempotency key, retry/backoff, dead-letter handling, event lag và reconciliation.

### 12.4. “Purge accepted” không nhất thiết là “mọi PoP đã cập nhật”

API purge có thể xác nhận đã nhận yêu cầu chứ chưa cam kết toàn bộ PoPs đã xóa. Không tạo SLO zero-staleness chỉ dựa trên HTTP 202/200 của purge endpoint. Dùng provider status nếu có, synthetic probes ở nhiều khu vực và điều khoản propagation latency.

### 12.5. Tại sao browser vẫn stale sau CDN purge?

~~~text
T0 Browser GET /products/P123: 200, Cache-Control max-age=120.
T+20s DB commit revision mới, CDN purge URL thành công.
T+30s Browser GET lại cùng URL: browser response vẫn fresh.
       Không có request tới CDN, vẫn có thể hiển thị bản cũ.
~~~

Muốn browser không giữ quá 20 giây thì **không gửi `max-age=120`** cho browser ngay từ đầu, hoặc thiết kế URL/versioning/revalidation phù hợp. Purge ở edge **không thu hồi được bytes đã có ở browser**. Với cập nhật do chính user thực hiện, client có thể chủ động bỏ local state, dùng version token hoặc re-fetch với cache bypass/revalidation theo contract.

### 12.6. Purge toàn bộ dễ gây stampede

Sau `purge all`:

~~~text
20 PoPs × 1.000 hot URLs đồng thời miss = nhiều origin fetches.
Origin Redis miss -> database source loads tăng đột ngột.
~~~

Một CDN có thể có collapsed forwarding/request coalescing hoặc origin shield, nhưng **không mặc định tính năng ấy được bật và bảo vệ mọi key**. Phối hợp per-key load coalescing, source bulkhead, TTL jitter, prewarm giới hạn tốc độ và cache tag/prefix targeted invalidation.

### 12.7. Phân biệt deploy static asset và update product

- **Static assets hashed URLs:** không cần purge mỗi lần deploy; thay tên file và cập nhật HTML refs. Có thể cần giữ file cũ để HTML/browser cũ còn hoạt động.
- **Dynamic product endpoint:** URL không thay khi giá/mô tả đổi; cần TTL/ETag/revalidation, CDN purge hoặc version-aware client flows.
- **Private API:** tránh shared caching; invalidation tập trung vào application state, auth/session và cache đúng scope.

Không ép cả ba vào một cơ chế purge duy nhất.

## 13. Bảo mật HTTP cache: data leak, cache poisoning và cache deception

HTTP cache nằm trước authentication logic của origin ở nhiều thiết kế. Nếu shared cache phục vụ một stored response **mà không hỏi backend**, nó phải có đủ thông tin để quyết định response ấy **an toàn và đúng** cho người yêu cầu hiện tại.

### 13.1. Lộ dữ liệu cá nhân khi response bị cache dùng chung

~~~text
Request A: GET /api/account/profile, Cookie=sessionA
Origin response: {"name":"User A","balanceMinor":...}
CDN: cache nhầm response với key chỉ gồm URL

Request B: GET /api/account/profile, Cookie=sessionB
CDN: HIT body của User A -> data leak
~~~

Lỗi thường xuất hiện khi một rule ép cache `/api/*` hoặc ghi đè origin `private/no-store` mà không hiểu identity. Không bao giờ coi `Authorization` hay `Cookie` đơn lẻ là yếu tố an toàn nếu rule CDN đã bỏ qua, strip hoặc normalize chúng sai.

**Phòng ngừa:** response private nên trả `private, no-store` khi nhạy cảm, CDN bypass theo authenticated route với rule rõ, và kiểm thực tế bằng hai tài khoản khác nhau. Token/session phải được xác minh ở điểm truy cập dữ liệu; caching không được thay thế authorization.

### 13.2. Cache poisoning: attacker điều khiển variant nhưng cache key không phân biệt

Giả sử origin thay đổi response HTML theo header `X-Preview-Mode` nhưng CDN chỉ lấy `path` làm key:

~~~text
Attacker: GET /home, X-Preview-Mode: debug
Origin: trả HTML debug, nhúng nội dung ngoài kỳ vọng
CDN: cache dưới key /home
Visitor: GET /home, CDN HIT HTML debug
~~~

Đây là một dạng **key normalization mismatch**: dữ liệu đầu vào ảnh hưởng representation nhưng không có trong cache key/`Vary`. Nên:

- Định nghĩa một danh sách input ảnh hưởng response có thể chấp nhận.
- Canonicalize query/host/headers ở origin và CDN thống nhất.
- Không dùng untrusted forwarding headers để tạo absolute URL hoặc HTML nếu chưa validate.
- Với debug/preview modes, **không shared-cache** hoặc tách route/host được kiểm soát.
- Có integration tests cho request “thêm/đổi header/query nhưng CDN vẫn cùng key”.

### 13.3. Cache deception: URL trông giống static asset nhưng trả private content

Một CDN có thể có rule cache mạnh các đường dẫn kết thúc bằng `.css`, `.js` hoặc `.jpg`. Nếu router origin lại trả **nội dung tài khoản** cho một path “giống static” do attacker tạo, CDN có thể cache nhầm dữ liệu riêng tư.

**Phòng ngừa:** chỉ cache theo danh sách static directory/route được whitelist, không chỉ theo extension người dùng điều khiển; kiểm origin `Content-Type`, headers và route semantics. Private endpoints luôn phát no-store phù hợp; CDN rules không được override bảo vệ ấy một cách tùy tiện.

### 13.4. Signed URLs, token ở query và quyền truy cập

Một URL có chữ ký, expiry hoặc token trong query không tự động có nghĩa response an toàn để shared-cache. Tùy thiết kế, edge cần **xác minh chữ ký trước khi đáp ứng bằng cached body**, kể cả trên HIT; không được bỏ tham số token khỏi key mà bỏ luôn bước authorization.

Ngược lại, đưa cả signed token ngẫu nhiên vào cache key có thể tạo cardinality khổng lồ và làm hit ratio gần 0. Cách tối ưu chỉ được áp dụng sau khi chứng minh **edge authorization và cache isolation** đều đúng. Không log raw signed URLs hoặc tokens vào metrics/traces công khai.

### 13.5. Response headers và dữ liệu cần cân nhắc đồng thời

Nếu body là public nhưng header `Set-Cookie` thay theo user, shared caching có thể vẫn gây vấn đề. Một số CDN có thể strip `Set-Cookie` trên cached objects theo rule; đây là provider configuration cần test, không phải tính năng mặc định của HTTP. Tương tự, `Vary` quá rộng tạo bypass không mong muốn; `Vary` thiếu lại tạo leak.

### 13.6. CORS không phải ranh giới của cache confidentiality

`Access-Control-Allow-Origin` và các CORS headers điều khiển **browser JS có được đọc response cross-origin hay không**, không tự quy định cách CDN lưu body. Với response CORS thay theo `Origin`, `Vary: Origin` có thể cần thiết để caches không trả sai CORS policy, nhưng **không biến dữ liệu nhạy cảm thành safe shared cache**.

### 13.7. Invalidation của quyền và dữ liệu nhạy cảm

Khi một user bị thu hồi quyền, body HTTP cache cũ chứa quyết định quyền có thể vẫn fresh cho tới hạn nếu application thiết kế sai. Với hành động nhạy cảm, **điểm quyết định phải kiểm authorization hiện hành theo policy**; không dựa vào edge/browser TTL để “tự hết quyền” sau N giây. Thời hạn ngắn giảm cửa sổ rủi ro nhưng không thay security invariant.

## 14. Stale-while-revalidate và stale-if-error: cân bằng latency với độ mới

Khi một cached response hết hạn, việc chờ origin revalidate có thể tăng p99; nếu origin chậm/hỏng, người dùng có thể nhận lỗi. Một số cache hỗ trợ phục vụ bản **stale** trong thời hạn cho phép, với các directives mở rộng được tiêu chuẩn hóa và mức hỗ trợ tùy hệ.

### 14.1. Một policy minh họa

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=60, stale-while-revalidate=20, stale-if-error=120
ETag: W/"product-P123-r21"
~~~

Ở shared cache hỗ trợ đầy đủ:

- Trong **freshness window 60 giây** theo `s-maxage`, có thể phục vụ response ngay.
- Sau khi stale, trong cửa sổ `stale-while-revalidate=20` phù hợp, cache có thể trả bản cũ **đồng thời revalidate** ở nền thay vì bắt request chờ.
- Khi có lỗi hợp lệ ở upstream, `stale-if-error=120` có thể cho phép dùng bản stale trong cửa sổ quy định nếu các điều kiện khác cho phép.
- Nếu thêm `must-revalidate` hoặc các restrictions khác, tương tác cần được đánh giá theo giao thức và provider; không suy rằng luôn được phục vụ stale dù có chỉ dẫn bắt buộc revalidate.

**Không nên tính tổng 60 + 20 + 120 thành “luôn phục vụ 200 giây”.** Hai stale windows được áp dụng theo những điều kiện khác nhau, mức hỗ trợ khác nhau và có thể bị override.

### 14.2. Stale-while-revalidate không phải “background refresh định kỳ”

~~~text
T0: Cache lưu product v21, fresh 60 giây.
T+61: Một GET tới edge khi response stale.
T+61: Edge có thể trả stale v21 và khởi động revalidation.
T+62: Origin trả 200 v22 hoặc 304; edge cập nhật cache.
~~~

Nếu **không có request sau T+60**, cache không nhất thiết chủ động refresh đúng T+60. Đây là điểm giống nhau về mặt ý tưởng với refresh theo truy cập ở Caffeine, nhưng **implementation và guarantees khác**; không đồng nhất HTTP cache extension với Caffeine `refreshAfterWrite`.

### 14.3. Stale-if-error có thể giúp availability, nhưng có hạn

Một trang tin công khai có thể chấp nhận ảnh bìa cũ trong vài phút khi origin gặp sự cố. Giá chốt đơn, quyền truy cập hoặc thông tin tài chính có thể **không được phép** phục vụ stale ngay cả khi backend lỗi. Phải phân loại endpoint theo mức độ sai lệch có thể chấp nhận.

### 14.4. Ứng dụng phải phân biệt lỗi nguồn và cache miss

~~~text
CDN MISS:
  Không có stored response phù hợp, cần fetch upstream.

CDN STALE:
  Có stored response cũ; chỉ dùng nếu policy cho phép.

ORIGIN ERROR:
  Upstream timeout/5xx/connection failure;
  không phải bằng chứng dữ liệu không tồn tại.

ORIGIN 404:
  Có thể là entity thật sự không tồn tại
  hoặc negative-cache/error path; cần contract riêng.
~~~

Đừng biến origin `500` hoặc Redis timeout thành JSON `{"notFound":true}` để “dễ cache”, vì nó làm hệ giữ một kết luận nghiệp vụ sai sau khi source phục hồi.

### 14.5. “Serve stale” không có nghĩa cache tự xác minh đúng transaction

Nếu DB commit v22 ở T+5 nhưng CDN vẫn giữ v21 tới T+60, response v21 đang **fresh theo HTTP** nhưng có thể stale theo domain. `stale-while-revalidate` chỉ quản lý sau mốc HTTP freshness, không biết ngay lúc DB commit. Để đáp ứng freshness SLO tính từ DB update, cần kết hợp purge/event, version validation hoặc TTL phù hợp và đo thời gian propagation.

### 14.6. Các ràng buộc về intermediary

Một số CDN cung cấp “serve stale on origin error” như một **rule riêng** ngay cả khi origin không gửi `stale-if-error`, hoặc có thể bỏ qua directive nếu CDN configuration không hỗ trợ. Ghi rõ chính sách thực tế tại edge; kiểm các tình huống 5xx, timeout, 429, authorization và conditional requests **theo provider**. Không tuyên bố header một mình bắt buộc mọi edge phải cache/stale.

## 15. Spring Boot: phát HTTP cache headers theo endpoint

Trong service Java, Caffeine/Redis cache một `ProductSnapshot` **bên trong ứng dụng**; còn HTTP cache headers cho biết trình duyệt, shared proxy/CDN có thể làm gì với **HTTP response**. Hai chính sách phải được thiết kế cùng nhau nhưng là **hai lớp khác nhau**.

### 15.1. API công khai: response metadata và validator

Ví dụ một endpoint chỉ trả **public product details**, không cá nhân hóa:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

record PublicProductDto(
    String productId,
    String locale,
    long sourceRevision,
    long displayPriceMinor,
    String currency
) {}

interface PublicProductQuery {
    PublicProductDto find(String productId, String locale);
}

@RestController
@RequestMapping("/public/products")
final class PublicProductController {
    private final PublicProductQuery query;

    PublicProductController(PublicProductQuery query) {
        this.query = query;
    }

    @GetMapping("/{id}")
    ResponseEntity<PublicProductDto> find(
        @PathVariable String id,
        @RequestParam(defaultValue = "vi") String locale
    ) {
        PublicProductDto dto = query.find(id, locale);

        // Weak validator: revision phải bao phủ MỌI thay đổi ngữ nghĩa
        // của representation (giá, tên, flags, locale, v.v.).
        String etag = "W/\"product-" + dto.productId()
            + "-loc-" + dto.locale()
            + "-rev-" + dto.sourceRevision() + "\"";

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                "public, max-age=20, s-maxage=60")
            .eTag(etag)
            .body(dto);
    }
}
~~~

**Giải thích:**

- `locale` nằm trong query URL nên tạo những resource targets khác nhau; **nếu representation thay theo request header `Accept-Language` thay vì query**, origin phải gửi `Vary: Accept-Language` phù hợp.
- Dùng **weak ETag** minh họa revision-level semantic equivalence, không cam kết bytes giống nhau nếu JSON serialization/compression thay đổi.
- `sourceRevision` chỉ có ích nếu nó đổi khi **mọi field ảnh hưởng representation** đổi. Nếu locale, price tier, feature flag hoặc schema tác động body mà không được phản ánh, validator có thể sai. Một approach khác là hash canonical representation.
- `max-age=20` và `s-maxage=60` là **ví dụ**; dùng `public` chỉ sau khi chứng minh response không chứa personalization và stale budgets thực sự cho phép.
- Spring MVC có thể xử lý conditional requests liên quan `ResponseEntity`/ETag tùy pipeline/framework version; phải test một request `If-None-Match` thực sự nhận `304` đúng điều kiện. Không mặc định code này tự giải quyết source staleness hay ETag theo từng variant.

### 15.2. Profile cá nhân: no-store ở HTTP

~~~java
@GetMapping("/me")
ResponseEntity<AccountProfileDto> myProfile(
    Authentication authentication
) {
    AccountProfileDto profile =
        accountService.loadAuthorizedProfile(authentication);

    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
        .body(profile);
}
~~~

Đây là **đoạn method minh họa** đặt trong một Spring REST controller, với `AccountProfileDto`/`accountService` do ứng dụng định nghĩa. Nó không tự cung cấp authentication; `loadAuthorizedProfile` phải kiểm scope đúng. Không coi việc gắn `private, no-store` là thay cho authorization, CSRF protection hoặc bảo vệ token.

### 15.3. Static asset resources có content hash

~~~java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.ResourceHandlerRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class StaticAssetCacheConfiguration implements WebMvcConfigurer {
    @Override
    public void addResourceHandlers(ResourceHandlerRegistry registry) {
        registry.addResourceHandler("/assets/**")
            .addResourceLocations("classpath:/static/assets/")
            .setCacheControl(
                CacheControl.maxAge(Duration.ofDays(365))
                    .cachePublic()
                    .immutable()
            );
    }
}
~~~

Code minh họa chính sách cho **đường dẫn chỉ chứa assets có URL gắn hash**. Nếu trong `/assets/**` còn file thay đổi tại cùng URL, phải tách path/rule hoặc dùng TTL ngắn hơn. Spring Framework version phải hỗ trợ các methods được dùng; kiểm chính sách resource chain, compression, ETag và static resource mapping trong project thật.

### 15.4. HTML entry page phải cho phép nhận deploy mới

~~~java
@GetMapping(value = "/", produces = "text/html")
ResponseEntity<String> homepage() {
    String html = renderer.renderPublicIndex();
    return ResponseEntity.ok()
        .header(HttpHeaders.CACHE_CONTROL, "no-cache")
        .body(html);
}
~~~

Ví dụ này cần `renderer` của ứng dụng. Nếu muốn revalidation tiết kiệm bytes, cung cấp `ETag` hoặc `Last-Modified` phù hợp; không phát ETag cố định khi HTML đã thay. Nếu page chứa account-specific data, dùng chính sách private/no-store riêng.

### 15.5. Phân biệt HTTP headers với `@Cacheable`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot findCached(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
~~~

`@Cacheable` ở đây có thể lưu value vào **Caffeine hoặc Redis** theo CacheManager của application; TTL xuất phát từ provider config. Nó **không tự đặt** `Cache-Control` lên HTTP response. Ngược lại, controller gửi `s-maxage` cho CDN **không cấu hình `expireAfterWrite` của Caffeine hay TTL Redis**.

### 15.6. Thứ tự response filter/gateway có thể đổi header

Một Spring controller đã trả `Cache-Control: private, no-store` nhưng API gateway/reverse proxy lại rewrite thành `public, s-maxage=300` là lỗi nghiêm trọng. Kiểm **headers cuối cùng tới browser và response tại CDN/origin**, không chỉ unit test controller. Security headers/cookies cũng có thể bị thêm ở filter chain sau khi controller tạo response.

### 15.7. ETag không thay transaction consistency

Nếu query đọc Redis snapshot revision 21 dù DB đã commit 22, controller phát `ETag: W/"...r21"` và HTTP caches có thể revalidate bản 21 là “không đổi” **so với origin cache stale**. Để đáp ứng source freshness SLO, cần invalidation/DB revision guard ở trong application, không chỉ ETag ở HTTP layer.

## 16. Proxy/CDN cache policy như một hợp đồng cấu hình

Trong hệ production, một `Cache-Control` từ origin có thể được CDN áp dụng, bị giới hạn hoặc được override. Thay vì giả định “mọi edge đều làm đúng theo header”, nhóm nên viết một **cache policy contract** kiểm thử được.

### 16.1. Ma trận endpoint và hành vi kỳ vọng

| Đường dẫn | Origin header | CDN policy | Browser policy |
| --- | --- | --- | --- |
| `/assets/hash.js` | `public, max-age=31536000, immutable` | Cache lâu theo immutable key | Cache lâu |
| `/` public HTML | `no-cache` + ETag | Revalidate theo policy hoặc rule ngắn có chủ đích | Revalidate |
| `/public/products/P123` | `public, max-age=20, s-maxage=60` | Shared freshness tối đa 60 giây nếu đầy đủ điều kiện | 20 giây |
| `/public/search?q=ssd` | `public` với TTL rất ngắn/condition | Query key bao gồm params ảnh hưởng content | Theo `max-age` |
| `/api/me` | `private, no-store` | Bypass shared-store | Không cố tình lưu |
| `/api/checkout` | `no-store` | Bypass shared-store | Không cố tình lưu |

Hãy đưa **kết quả test hai user khác nhau**, **cache key canonicalization**, **Vary variants**, **status/error policy**, **purge strategy**, **TTL/age limits** và **fallback khi origin lỗi** vào contract.

### 16.2. Một reverse proxy cache không tự có vì cài Nginx

Nginx/Varnish hoặc gateway chỉ phục vụ HTTP cache nếu cache storage, cache zone, key, TTL/revalidation và bypass rules được cấu hình thích hợp. Không phải cứ reverse proxy nằm trước Spring Boot là nó tự lưu response theo `s-maxage`.

Với proxy có cấu hình explicit, hãy kiểm:

1. **Key** có dùng scheme/host/URI/query, những request headers có ảnh hưởng response hay không?
2. **Authorized requests** và private responses có bypass đúng?
3. **Set-Cookie, Cookie và Vary** được xử lý thế nào?
4. **Freshness** lấy từ origin `Cache-Control` hay policy override?
5. **Eviction capacity/disk** có khiến entry mất trước TTL?
6. **Purging** có xóa đúng key variants và cache tiers?
7. **Request collapsing** có giúp khi một hot key hết hạn?
8. **Error policy** có phục vụ stale đúng budget/permission không?

### 16.3. Cấu hình CDN theo tên route, không theo “cache everything”

Một policy an toàn thường phân loại routes cụ thể:

~~~text
Route: /assets/*  (chỉ files content-hashed)
  Edge cache: enabled, obey long immutable freshness
  Browser: honor origin max-age
  Purge: URL versioning on deploy

Route: /public/products/*
  Edge cache: enabled with bounded TTL
  Key: host + path + query + allowed language/currency variants
  Authorization/cookies: reject or bypass personalized requests
  Purge: affected product URLs/tags after commit

Route: /api/me, /api/cart, /api/checkout
  Edge shared storage: bypass
  Browser: private/no-store by sensitivity
  Security: authentication/authorization always enforced
~~~

Đây là **pseudoconfiguration**, không phải file cấu hình của một CDN cụ thể. Mỗi sản phẩm có syntax và quy tắc precedence khác; không bê nguyên nội dung trên vào Terraform/provider API mà chưa xác minh.

### 16.4. ETag/304 xuyên intermediary phải giữ variant đúng

Nếu CDN nén lại response hoặc phục vụ variants, validators phải tương ứng **selected representation** theo HTTP. Weak validator có thể phù hợp revalidation khi bytes khác nhau nhưng ngữ nghĩa tương đương; strong validator phải tôn trọng byte identity. Nếu một proxy strip `Vary` hoặc trả `304` không phù hợp variant, browser có thể giữ body cũ sai representation.

### 16.5. Cấu hình URL cache key có thể ảnh hưởng bảo mật hơn performance

Bỏ qua `utm_*` khỏi cache key có thể hợp lý nếu origin không đổi theo tracking params. Bỏ qua `preview`, `locale`, `currency`, `authorization` hoặc session scope có thể gây leak hoặc correctness defect. Hãy dùng **allowlist những tham số không ảnh hưởng representation** và test các biến thể, thay vì tùy tiện bỏ toàn bộ query string chỉ để tăng hit rate.

## 17. Kiểm thử bằng curl, DevTools và các client có cache thật

### 17.1. Xác nhận response headers của một GET

Trong môi trường test với URL thật được phép, dùng:

~~~bash
curl -i 'https://shop.example/public/products/P123?locale=vi'
~~~

Quan sát:

~~~http
HTTP/2 200
cache-control: public, max-age=20, s-maxage=60
etag: W/"product-P123-loc-vi-rev-21"
content-type: application/json
date: Sat, 05 Dec 2026 02:00:00 GMT
~~~

Đây là **response minh họa**, không phải kết quả chạy thực tế. Dùng `curl -I` gửi HEAD, có thể khác GET về routing/configuration; khi muốn quan sát headers của chính GET mà không in body, dùng:

~~~bash
curl -sS -D - -o /dev/null 'https://shop.example/public/products/P123?locale=vi'
~~~

`curl` đơn giản không tự giữ HTTP response cache bền giữa hai lệnh như browser; **gửi GET hai lần bằng curl không chứng minh browser cache hit**. Nó có thể đo CDN/proxy hit khi gọi qua cùng tuyến, nhưng phải kiểm headers/metrics provider.

### 17.2. Gửi conditional request với ETag

Lấy ETag từ response ban đầu rồi gửi:

~~~bash
curl -i \
  -H 'If-None-Match: W/"product-P123-loc-vi-rev-21"' \
  'https://shop.example/public/products/P123?locale=vi'
~~~

Nếu selected representation khớp và upstream thực hiện conditional validation đúng, response có thể là `304 Not Modified` với headers phù hợp, không có body. Nếu nguồn đã đổi hoặc validator khác, có thể trả `200 OK` với body mới và ETag mới.

**Lưu ý kiểm thử:** nếu CDN đang giữ bản fresh và tự xử lý conditional request, `304` không nhất thiết do origin phát. Cần phối hợp log/tracing/headers của CDN và origin để biết hop nào xác thực.

### 17.3. Xem Age để đo shared-cache behavior

~~~http
HTTP/2 200
age: 45
cache-control: public, max-age=20, s-maxage=60
~~~

Ở một shared cache, `Age: 45` và `s-maxage=60` (giả định không có restriction khác) gợi ý response còn khoảng **15 giây fresh** tại thời điểm đó. Browser có thể đánh giá freshness theo `max-age=20` và received age, nên có thể coi response **stale ngay khi vừa nhận**. Hai tầng có freshness policies khác nhau; đây là một behavior cần chủ động đánh giá, không phải bug hiển thị Age.

Header do CDN cung cấp như `X-Cache: HIT`, `CF-Cache-Status` hoặc một header vendor-specific khác **không thuộc hợp đồng chuẩn chung**; tên, giá trị, nhiều tầng hit và cách ghi metrics khác nhau. Không viết test chỉ pass khi thấy một tên header bất biến ở mọi CDN.

### 17.4. DevTools: kiểm browser có thực sự dùng local cache không

1. Mở một trang trong browser bình thường, Network panel ghi nhận resource URLs và headers.
2. Tải trang lần đầu, xác nhận response `Cache-Control`, `ETag` và status.
3. Tải lại khi response fresh và **không bật Disable cache**, quan sát resource có được trả từ memory/disk cache hoặc request có bị bỏ qua không.
4. Tăng thời gian vượt freshness, kiểm conditional request `If-None-Match` / `If-Modified-Since` và response `304` nếu server hỗ trợ.
5. So sánh với hard reload/Disable cache để tránh nhầm một phép thử bypass với behavior người dùng.
6. Nếu website có Service Worker, kiểm xem worker có intercept request và tự lưu response qua Cache API không.

### 17.5. Kiểm private API bằng hai phiên độc lập

Trong test environment với **hai tài khoản test**:

~~~text
Session A -> GET /api/me -> profile A
Session B -> GET /api/me -> profile B
Session A -> GET /api/me lần nữa -> profile A
~~~

Assert:

- Responses có `Cache-Control: private, no-store` hoặc policy bảo vệ tương ứng.
- CDN không trả HIT từ response A cho request B.
- Khi session logout/revoke, app không phục vụ lại profile hay quyền sai từ local storage.
- Logs/metrics không chứa raw access tokens, cookies hoặc PII.

Test **không chỉ so status 200**; so nội dung, identity scope, response headers và cache provider behavior.

### 17.6. Test Vary theo ngôn ngữ

~~~bash
curl -i -H 'Accept-Language: vi' \
  'https://shop.example/public/catalog'

curl -i -H 'Accept-Language: en' \
  'https://shop.example/public/catalog'
~~~

Nếu origin trả bản khác theo `Accept-Language`, response cần `Vary: Accept-Language` và edge must match đúng variant. Nếu CDN có normalized language cache key, kiểm rõ nhóm ngôn ngữ/fallback; không cache tiếng Việt rồi trả cho request tiếng Anh chỉ vì URL giống nhau.

### 17.7. Test TTL và purge qua nhiều PoPs

~~~text
1. GET URL public từ một hoặc nhiều vùng test.
2. Xác định response revision và Age/hit status.
3. Cập nhật source rồi commit revision mới.
4. Gửi purge đúng URL/tag theo provider test API.
5. Theo dõi accepted -> propagation (nếu có status).
6. GET từ các vùng: trả revision mới theo freshness SLA.
7. Kiểm browser cũ chưa hết max-age có còn dùng bản cũ không.
~~~

Việc test **nhiều vùng** cần hạ tầng probe/định tuyến được phép; không suy một request qua local PoP đã đại diện mọi PoPs trên thế giới.

### 17.8. Test lỗi origin và stale directives

~~~text
Given: CDN đã cache một public response với stale-if-error
       trong phạm vi provider hỗ trợ.
When: origin trả 5xx hoặc timeout.
Then: CDN có thể phục vụ stale nếu đúng directive/provider policy.
      Khi quá stale allowance phải tuân thủ hợp đồng lỗi/revalidation.
And: Private/auth endpoint không được bất ngờ trả bản stale của user khác.
~~~

Đo **served response age** và **origin error rate**, không chỉ thấy CDN HTTP 200 rồi kết luận phục hồi tốt.

## 18. Đo hiệu quả: browser hit không xuất hiện trong log CDN

Một dashboard chỉ lấy log origin sẽ thấy lưu lượng giảm, nhưng không thể biết bao nhiêu request bị loại ở browser, bao nhiêu ở CDN, và bao nhiêu ở Redis/Caffeine. Cần **số liệu theo tầng**.

### 18.1. Phễu lưu lượng theo các tầng

~~~text
User navigations/resource requests
       |
       | Browser fresh hits (không gửi network)
       v
Requests ra mạng tới CDN/Proxy
       |
       | CDN/proxy hits, conditional 304
       v
Requests tới origin Spring Boot
       |
       | Caffeine/Redis hits
       v
Database/source loads
~~~

Không thể lấy `edgeRequests - originRequests` rồi gọi đó là **browser hit count**; browser hits không xuất hiện ở edge. Browser telemetry/real-user monitoring cần được thiết kế có quyền riêng tư và sampling, thường không cung cấp chính xác mọi browser cache nội bộ.

### 18.2. Các chỉ số theo tầng

| Tầng | Metrics hữu ích | Cảnh báo khi phân tích |
| --- | --- | --- |
| Browser | Transfer size, resource timing, real-user p75/p95, navigation latency | RUM sampling, Service Worker và cache partitioning ảnh hưởng số liệu |
| CDN edge | HIT/MISS/REVALIDATED/STALE theo provider, origin fetches, bandwidth, p95/p99 | Một request có thể đi qua nhiều cache tiers, định nghĩa HIT thay đổi |
| Shared proxy | Cache lookup result, Age, key cardinality, disk/memory usage | Không phải mọi proxy báo metrics giống nhau |
| Origin | HTTP request rate, latency, status, conditional request/304 rate | Origin không nhìn thấy browser/CDN hits |
| Caffeine L1 | Hit/miss, eviction, heap, GC | L1 hit không nói response HTTP đang ở edge |
| Redis L2 | GET/s, keyspace hits/misses, evictions, expired keys, network | Redis hit không phải CDN hit |
| Source DB | QPS, p95/p99, connection pressure, retries | Miss burst có thể làm QPS tăng ngoài dự báo |
| Correctness | Source revision mismatch, stale age, purge propagation, cache key violations | HTTP Age khác business data age |

### 18.3. Công thức sơ bộ của origin offload

Giả sử trong một khoảng đo có `R_e` requests đến CDN edge và `R_o` requests thực sự đi tới origin do những edge requests đó:

\[
\text{Origin offload ratio} \approx 1 - \frac{R_o}{R_e}
\]

Ví dụ `R_e=100.000` và `R_o=15.000` thì khoảng **85% edge requests** không cần origin fetch theo phép phân loại này, **nếu số đếm và cửa sổ đo phù hợp**. Cần loại trừ hoặc định nghĩa rõ prefetch, revalidation, background refresh, origin shield, multiple origins và retries; phép tính không đo browser hits.

### 18.4. Cách tính lợi ích end-to-end

Một tài nguyên 300 KiB được tải 50.000 lần/ngày:

- Browser fresh hit tránh cả network request và transfer.
- CDN hit vẫn truyền bytes tới browser nhưng không truyền từ origin đến edge.
- Conditional `304` vẫn tốn request/RTT và một số headers nhưng tránh tải lại body.
- Redis/Caffeine hit ở origin có thể giảm DB QPS, nhưng user vẫn chịu HTTP round trip đến origin.

Không cộng bừa “browser 80% hit + CDN 80% hit + Redis 80% hit = 240%”. Các tỷ lệ hit thường **có mẫu số khác nhau**. Với chuỗi điều kiện đơn giản và giả định mỗi request một lookup, có thể mô hình:

\[
R_{\mathrm{DB}} \approx
R_{\mathrm{user}}
(1-H_{\mathrm{browser}})
(1-H_{\mathrm{CDN}})
(1-H_{\mathrm{originCache}})
\]

Ở đây `H_browser` là hit ratio trên resource requests của user, `H_CDN` là hit ratio trong requests thực sự **đến CDN**, còn `H_originCache` là hit ratio của source-data cache trong requests tới origin. Công thức xấp xỉ chỉ dùng khi mỗi request tương ứng một source load tiềm năng; bỏ qua refresh, retries, conditional revalidation, request coalescing và routes không cacheable. Khi có multi-key operations/background refresh, kiểm **actual DB attempts** thay vì áp công thức máy móc.

### 18.5. Độ mới thực tế cần đo từ sự kiện nguồn

Nếu DB commit tại `t_c` và một user vẫn nhận revision cũ ở `t_s`, độ trễ quan sát:

\[
\text{Observed stale propagation lag} = t_s - t_c
\]

Có thể đo bằng synthetic probes đọc revision từ nhiều PoPs/browser contexts sau commit. Với response thiếu revision, phải có cách correlate hợp lệ và không lộ dữ liệu nhạy cảm. **Cache Age=0 không chứng minh stale lag=0**.

### 18.6. Tối ưu hit ratio có thể làm correctness tệ hơn

Các thay đổi thường thấy:

| Thay đổi | Lợi ích có thể có | Rủi ro |
| --- | --- | --- |
| Tăng browser `max-age` | Giảm network, tải trang nhanh | CDN purge không làm browser re-fetch trước expiry |
| Tăng CDN `s-maxage` | Giảm origin bandwidth/QPS | Cửa sổ stale response tăng nếu không purge |
| Bỏ query params khỏi cache key | Hit ratio tăng | Trộn currency/locale/preview variants |
| Bật stale-if-error | Availability tốt hơn khi origin lỗi | Có thể phục vụ response quá tuổi nghiệp vụ |
| Purge all thường xuyên | Cố gắng giảm stale | Edge misses đồng loạt, origin stampede |
| Cache private response dưới public key | Hit ratio giả tạo rất cao | Rò dữ liệu người dùng nghiêm trọng |

**Không tối ưu chỉ bằng hit rate.** Đích là độ trễ tốt, origin/source offload thực, memory/network budget ổn và tính đúng đắn/độ mới được chứng minh.

## 19. Bài thực hành: thiết kế cache HTTP cho một website thương mại điện tử

### 19.1. Bối cảnh

Hệ thống có:

- Website SPA với HTML entry page, JavaScript/CSS/image assets dùng content hashes.
- 8 pod Spring Boot trả `/public/products/{id}`, `/public/search`, `/api/me` và `/api/checkout`.
- PostgreSQL là nguồn chân lý; origin dùng Caffeine L1 + Redis L2.
- CDN có nhiều PoPs và có thể có origin shield tùy cấu hình; browser của người dùng lưu HTTP responses.
- 50.000 products, 1.000 hot products chiếm 70% traffic.
- Product description cho phép stale tối đa 60 giây theo hợp đồng từ lần đọc source, giá hiển thị cho phép 10 giây; **checkout price/inventory/permissions** không quyết định chỉ dựa vào cache.
- Mỗi lần writer sửa product, DB tăng `sourceRevision` và ghi outbox event trong cùng transaction; event consumer invalidates origin cache/CDN.

Bạn là người thiết kế HTTP caching. Hãy giải thích policy ở **mỗi tầng** và chứng minh end-to-end freshness, không chỉ khai báo một số `max-age`.

### Nhiệm vụ A — phân loại các loại response

Đối với từng resource, điền:

| Resource | Browser cache | Shared proxy/CDN | Key/validator/invalidation |
| --- | --- | --- | --- |
| `/assets/app.hash.js` | Dài + immutable | Dài + immutable | URL content-hashed; file mới có URL mới |
| `/` HTML entry | Revalidate với `no-cache` | Revalidate/TTL ngắn nếu phù hợp | ETag theo deploy; tham chiếu asset hash mới |
| `/public/products/P123?locale=vi` | TTL nhỏ theo hợp đồng | Shared TTL theo stale budget | ETag/revision+variant, purge theo product |
| `/public/search?q=ssd&page=1` | TTL nhỏ/validator | Chỉ khi query key chuẩn và content public | Search revision/dependency invalidation |
| `/api/me`, `/api/checkout` | `private, no-store` theo mức nhạy cảm | Bypass shared-store | Authentication và source validation |

Với price display chỉ cho phép stale 10 giây, hãy **không** mặc định dùng `s-maxage=60` chỉ vì bảng ví dụ public product phía trên có số ấy. Nếu một endpoint trộn mô tả và giá, freshness budget phải tuân theo **trường dữ liệu chặt nhất** hoặc tách representation/endpoint đúng nghĩa.

### Nhiệm vụ B — viết headers và giải thích 304

Chọn một product public:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=5, s-maxage=10
ETag: W/"product-P123-rev22-loc-vi"
Vary: Accept-Language
~~~

Giả sử variant thật được lựa chọn theo `Accept-Language`; nếu locale đã nằm trong URL và response không phụ thuộc header, `Vary` cần được chỉnh cho đúng, không copy máy móc. Trả lời:

1. Browser có thể giữ fresh bao lâu kể từ response age thích hợp?
2. CDN có thể giữ fresh bao lâu nếu `s-maxage` được tuân thủ?
3. Khi stale, browser hoặc CDN gửi `If-None-Match` thế nào?
4. Nếu upstream trả `304`, body nào được dùng?
5. Nếu DB đã commit revision 23 nhưng Redis origin vẫn trả v22, ETag v22 giúp và **không giúp** được gì?
6. Nếu một user có giá riêng theo segment, tại sao `public` trên URL dùng chung có thể sai?

### Nhiệm vụ C — thực nghiệm bằng browser và curl

Trong môi trường test (không thao tác production):

~~~text
T1: GET asset hashed 2 lần trong browser.
    Kiểm lần hai có browser fresh hit hay không.

T2: GET public product qua CDN, ghi Cache-Control, ETag, Age.
    Gửi If-None-Match; kiểm 304 hoặc 200 theo revision.

T3: Gửi Accept-Language=vi và en trên endpoint phụ thuộc header.
    Kiểm không trộn hai language variants.

T4: Dùng hai test accounts gọi /api/me.
    Kiểm CDN không bao giờ trả data A cho B.

T5: Thêm query params dùng để track analytics.
    Kiểm canonicalization không làm rơi currency/locale.

T6: Reload browser khi Disable cache OFF và khi ON.
    Đối chiếu browser hits với CDN cache status.
~~~

Chạy `curl` qua CDN chỉ chứng minh những gì xảy ra ở tuyến CDN/proxy, **không chứng minh browser memory/disk cache**. Cần một browser thực và các dấu hiệu request/response tương ứng.

### Nhiệm vụ D — thử cập nhật và purge

~~~text
1. CDN PoP A và PoP B đều đã cache product v22.
2. Browser X giữ một bản fresh v22 với max-age=5.
3. Writer commit DB v23 + outbox event.
4. Consumer invalidate Redis/Caffeine và purge CDN URL/tag.
5. Kiểm purge accepted vs propagation tới các PoPs.
6. Kiểm Browser X có thể còn hiển thị v22 trước max-age hết.
7. Xác nhận cuối cùng Browser X, PoP A và B đều thấy v23
   theo freshness budget đã chọn.
~~~

Thử thêm:

- Relay chậm 10 giây, có retries và event duplicate.
- CDN purge API tạm trả lỗi rồi hồi phục.
- Một PoP được update trước PoP khác.
- Browser offline hoặc không phát request mới.
- Caffeine L1 còn v22 dù Redis L2 đã xóa v22.
- Redis failover làm origin trả snapshot v22 sau khi DB v23.

Kết quả phải ghi **source commit time, revision trong response, HTTP Age, CDN purge status và observed stale lag**, không chỉ “purge endpoint trả 200”.

### Nhiệm vụ E — origin outage và stale policy

Thiết kế một policy cho trang catalog **được phép phục vụ stale ngắn** khi origin hỏng. Sau đó inject:

~~~text
CDN có public response v23 vừa stale.
Origin timeout / trả 503.
CDN có stale-if-error budget được hỗ trợ và cấu hình.
~~~

Đo client response body, status, Age và thời gian stale thật. Nếu quá allowance, CDN phải theo error contract tương ứng. Lặp test trên `/api/checkout`: tuyệt đối không copy stale catalog policy sang giao dịch đòi nguồn nhất quán.

### Nhiệm vụ F — đo baseline và kết quả

| Thước đo | Trước HTTP caching | Sau browser/proxy/CDN caching |
| --- | --- | --- |
| Browser transfer bytes/resource timing | Baseline | Có giảm bytes và RTT không? |
| CDN edge requests/HITs | Baseline | Hit theo PoP/key variants |
| Origin requests/s | Baseline | Origin offload thật |
| Redis GET/s | Baseline | Origin vẫn có thể dùng cache dữ liệu |
| Database queries/s | Baseline | Không tăng vọt sau purge/expiry |
| End-to-end API/page p75/p95/p99 | Baseline | Người dùng có nhanh hơn không? |
| Served sourceRevision/stale age | Baseline | Không vượt hợp đồng |
| 304 rate/bandwidth | Baseline | Body bytes tiết kiệm được bao nhiêu? |
| Purge propagation duration | Chưa có/khác | Bao lâu các PoPs nhận revision mới? |
| Private response cache safety | Test hai accounts | Không cross-user data leak |

Chọn một giả định workload rõ ràng (request rate, tỷ lệ browser hits, CDN hit rate trong remaining requests, query variants, writes/s, bytes per response). Tính dự báo origin offload rồi **so với measurements**. Không cộng các hit ratios của các tầng với nhau.

### Nhiệm vụ G — viết ADR về cache HTTP

Một Architectural Decision Record ngắn:

~~~text
Context:
  Loại nội dung, public/private, nguồn chân lý, latency,
  read/write distribution, freshness/SLO, PoPs.

Decision:
  Browser max-age, shared s-maxage, validators,
  Vary/cache key, private bypass, CDN purge policy.

Consistency:
  Business sourceRevision/sourceReadAt, outbox events,
  purge propagation, stale fallback, browser residual window.

Risks:
  Cross-user cache leak, poisoning/deception, stale prices,
  multi-PoP lag, cold miss storm và provider override.

Validation:
  Two-account tests, conditional GET/304, Age,
  browser vs CDN hit measurements, fault injection.

Rollback:
  Disable risky edge rule, shorten shared TTL,
  purge targeted cache, restore safe private/no-store policy.
~~~

**Kết quả mong đợi:** không chỉ một bảng “URL nào cache 60 giây”, mà là policy có thể **kiểm chứng bằng HTTP requests, source revisions và user-facing metrics**.

## 20. Runbook: khi người dùng vẫn thấy dữ liệu cũ hoặc CDN không hit

### 20.1. Phân biệt “browser cũ” và “CDN cũ”

Trình tự điều tra:

~~~text
1. Reproduce với browser có cache ON, ghi response revision/headers.
2. Dùng curl GET cùng URL qua CDN, không dùng cache browser.
3. Xem Cache-Control, Age, ETag và provider cache status.
4. Nếu curl thấy v23 nhưng browser thấy v22:
      kiểm browser max-age, service worker, local app state.
5. Nếu curl qua CDN thấy v22 nhưng direct origin thấy v23:
      kiểm CDN TTL, PoP, purge propagation, key variants.
6. Nếu direct origin vẫn thấy v22:
      kiểm Redis/Caffeine/source revision, transaction/outbox.
~~~

**Chú ý:** “direct origin” chỉ là đường kiểm thử **được tổ chức cấp quyền**. Không bypass CDN/security layer tùy tiện trên production; có thể dùng internal synthetic endpoint/test environment/observability được phép.

### 20.2. Có hit ratio thấp dù `max-age` rất dài?

Nguyên nhân khả dĩ:

- Query params chứa nonce/timestamp → mỗi URL thành key mới.
- `Vary` theo header có cardinality cao hoặc cookie/token.
- CDN rule bypass khi có Cookie/Authorization.
- Mỗi PoP có traffic riêng, hot set không đủ để warm đều.
- Key bị evict do capacity/disk pressure trước TTL.
- Origin response có `private/no-store/no-cache` hoặc status không đáp ứng cacheability.
- Cache key bị thay đổi do redirect, host, scheme hoặc path normalization.
- Reload/debug tools gửi request `no-cache` hoặc bypass.
- `Set-Cookie`/response cookies bị rule CDN loại khỏi cache.

Không “sửa” bằng cách force `public` mọi response hoặc bỏ `Vary`; phải tìm **điều kiện key và security thật**.

### 20.3. CDN hit nhưng source QPS vẫn cao?

Nghe có vẻ mâu thuẫn nhưng có thể do:

- `CDN HIT` chỉ cho static resources; public APIs vẫn miss.
- Background refresh/revalidation tại edge vẫn gọi origin/Redis.
- Một số variants/query URLs còn bị miss nhiều.
- Source loader ngoài HTTP request path vẫn hoạt động (prefetch, batch jobs).
- Request khác từ internal services bỏ qua CDN và trực tiếp gọi origin.
- Origin cache key quá phân mảnh, Redis/Caffeine không hợp nhất loads.
- Cache stampede khi nhiều keys expire gần nhau.

Đối chiếu **origin fetches theo route**, Spring API traffic, Redis gets và DB queries thay vì nhìn tổng hợp hit ratio từ dashboard CDN.

### 20.4. Purge xong mà một PoP vẫn trả bản cũ

Kiểm:

1. Lệnh purge nhắm **URL physical key** nào; có query/case/encoding variants không?
2. Có tầng regional cache/origin shield riêng chưa được purge không?
3. Provider trả **accepted** hay **completed**; propagation delay thực tế bao nhiêu?
4. Origin có đang giữ snapshot cũ và **nạp lại bản cũ** vào CDN sau purge không?
5. Một loader/read-revalidate race có tái đưa dữ liệu cũ vào edge hoặc origin L2 không?
6. Có response stale-if-error được phục vụ trong đúng allowance hay edge rule vượt hợp đồng?
7. Browser có sử dụng bản local mà **không hề gửi request tới PoP** không?

Không purge all ngay lần đầu. Chọn targeted URL/tag và theo dõi các khu vực bị ảnh hưởng; tránh tạo origin miss storm.

### 20.5. Response trả sai người dùng

Đây là **sự cố bảo mật**, không chỉ tối ưu cache. Ngay khi xác định shared cache đang phục vụ body của người dùng này cho người khác:

- Chặn/bypass cache ở route có vấn đề theo quy trình ứng phó sự cố.
- Khôi phục origin `private/no-store`, kiểm CDN override/key policies.
- Purge các cached objects bị ảnh hưởng theo khả năng/provider.
- Kiểm token/session, phạm vi dữ liệu đã lộ và thực hiện xử lý incident theo quy định.
- Viết regression test hai tài khoản và các biến thể headers/query.

Không cho phép thay đổi tối ưu hit rate trở lại production cho tới khi đã chứng minh cách tách identity/authorization đúng.

### 20.6. Khi origin timeout và cache phục vụ stale quá lâu

Kiểm `stale-if-error`, `stale-while-revalidate`, `must-revalidate`, CDN stale rules, Age, retry attempts và error response handling. **Độ tuổi tính từ HTTP response khác tuổi dữ liệu DB**; nếu source cache đã stale trước khi tạo response HTTP, phải đo revision/sourceReadAt. Với loại dữ liệu không cho phép stale, lựa chọn đúng có thể là trả lỗi an toàn thay vì hiển thị bản cũ.

## 21. Checklist vận hành và câu hỏi tự kiểm tra

### 21.1. Checklist trước khi phát hành policy HTTP caching

| Hạng mục | Cần xác minh |
| --- | --- |
| Resource classification | URL nào public/static, URL nào personalized hoặc nhạy cảm? |
| Browser policy | `max-age`/`no-cache`/`no-store` có phù hợp với freshness và privacy? |
| Shared policy | `public`/`private`/`s-maxage` có được dùng an toàn ở proxy/CDN? |
| Status/method | GET/HEAD, 301/404/5xx và request directives có policy rõ? |
| Validators | `ETag`/`Last-Modified` thật sự đổi khi selected representation đổi? |
| Conditional GET | `If-None-Match`/`304` hoạt động, response body/metadata phù hợp? |
| Freshness | `Age`, `Date`, `Expires` được hiểu đúng; không cấp lại tuổi nguồn? |
| Cache key | Host/path/query/method, tenant/locale/currency/variant không bị trộn? |
| Vary | Những request headers ảnh hưởng representation có được declare/match đúng? |
| CDN overrides | Gateway/proxy có đang rewrite `Cache-Control` hoặc strip `Vary`? |
| Static URL versioning | Hashed asset URL có đổi khi bytes đổi; HTML trỏ đúng URL mới? |
| Personalization | Cookie/Authorization/Set-Cookie, CORS và cross-user tests an toàn? |
| Origin consistency | Caffeine/Redis, sourceRevision/freshUntil và transaction/outbox đúng? |
| Invalidation | Cache tags/URL variants, purge retries/status và PoP propagation có quan sát? |
| Browser residual state | Purge CDN không tự xóa browser, Service Worker Cache API đã được xét? |
| Stale fallback | SWR/SIE chỉ dùng khi business budget cho phép và provider hỗ trợ? |
| Capacity | Browser quota, proxy disk/memory, CDN PoP cache eviction và origin budget? |
| Stampede | Cold miss, purge-all, origin outage có request coalescing/bulkhead/rate limit? |
| Observability | Browser/CDN/origin/Redis/DB metrics tách riêng; p95/p99, bytes, stale age? |
| Security incident | Có quy trình bypass/purge/test ngay khi phát hiện cross-user cache leak? |

### 21.2. Những khẳng định sai cần tránh

1. **“Cache-Control: no-cache nghĩa là không được lưu.”** Sai; được lưu nhưng phải revalidate trước khi tái sử dụng.
2. **“Cache-Control: private mã hóa dữ liệu.”** Sai; chỉ giới hạn shared caching, không mã hóa.
3. **“Cache-Control: public chứng minh body không chứa PII.”** Sai; chính application phải chứng minh response an toàn dùng chung.
4. **“max-age tính lại từ đầu khi CDN truyền response sang browser.”** Sai; current age/HTTP caching rules cần được áp dụng.
5. **“s-maxage điều khiển browser giống max-age.”** Sai; nó nhắm shared caches.
6. **“ETag tự bảo đảm dữ liệu DB luôn mới.”** Sai; validator chỉ hữu ích nếu origin representation/metadata đúng.
7. **“304 là response có toàn bộ JSON body.”** Sai; `304` không gửi representation body, cache dùng body đã lưu.
8. **“Vary không cần nếu URL giống nhau.”** Sai khi response thay theo headers.
9. **“CDN purge tự xóa browser HTTP cache.”** Sai; browser fresh hit có thể không gửi request mới.
10. **“CDN cache luôn giống Redis cache phía origin.”** Sai; khác key, scope, TTL, eviction và failure modes.
11. **“Có Cookie thì mọi CDN đều tự bypass.”** Không được giả định; còn provider rules/overrides.
12. **“Signed URL cho phép bỏ qua authorization khi CDN hit.”** Sai; phải bảo đảm authorization gate đúng cho từng request.
13. **“Content-hashed URL vẫn có thể ghi đè bytes thoải mái.”** Sai; đó là vi phạm immutable URL contract.
14. **“Stale-if-error luôn cho phép phục vụ dữ liệu cũ không giới hạn.”** Sai; có cửa sổ và điều kiện/provider support.
15. **“Hit ratio 99% có nghĩa không có data leak/stale.”** Sai; phải đo security và freshness theo nguồn.
16. **“@Cacheable ở Spring đặt cùng TTL cho browser và CDN.”** Sai; Spring data cache và HTTP cache là các lớp khác nhau.

### 21.3. Câu hỏi tự kiểm tra

1. Browser fresh hit tiết kiệm phần network nào so với CDN edge hit?
2. Shared forward proxy khác reverse proxy/CDN ở luồng request và ownership ra sao?
3. Vì sao `private` và `public` là quyết định về **phạm vi chia sẻ**, không phải trạng thái mã hóa?
4. `no-cache` và `no-store` khác nhau về lưu body và revalidation thế nào?
5. Trong `public, max-age=20, s-maxage=60`, browser và shared cache có thể chọn freshness lifetime nào?
6. Nếu shared cache nhận response `Age: 45` với `s-maxage=60`, còn bao lâu fresh xấp xỉ?
7. Vì sao HTTP `Age=0` không chứng minh product revision đã mới nhất?
8. ETag strong khác weak ra sao, và vì sao `If-Match` không thay thế bằng weak ETag?
9. `304 Not Modified` xuất hiện khi nào, và browser/cache dùng body từ đâu?
10. Khi nào cần `Vary: Accept-Language` và tại sao `Vary: *` không làm cache mạnh hơn?
11. Một CDN custom key bỏ query params có thể gây cache poisoning trong tình huống nào?
12. Vì sao HTML entry nên có policy khác hashed JS bundle?
13. Tại sao một CDN purge có thể thành công nhưng browser vẫn hiển thị snapshot cũ?
14. Cache tag purge khác URL purge ở những dependency nào và rủi ro gì?
15. Tại sao `Set-Cookie` không phải một bảo đảm rằng response không bị shared-cache?
16. Redis/Caffeine origin hit làm giảm tầng chi phí nào, còn CDN hit tiết kiệm tầng nào?
17. `stale-while-revalidate` có phải một cron tự refresh URL khi không ai truy cập không?
18. Vì sao nội dung authorization/checkout không nên sử dụng stale-if-error theo policy catalog?
19. Cách thử một CDN ở nhiều PoPs để quan sát purge propagation mà không suy từ một node duy nhất?
20. Nếu edge hit ratio tăng nhưng `sourceRevision` sai và DB QPS tăng sau purge, policy có thành công không?

### 21.4. Kết luận

**Cache phía trình duyệt** giảm yêu cầu đi ra mạng; **shared proxy** tái sử dụng response cho nhiều clients với ràng buộc bảo mật chặt; **CDN edge** phân phối bản sao tới nhiều PoPs để giảm RTT và giảm tải origin. HTTP headers như `Cache-Control`, `Age`, `ETag`, `Last-Modified` và `Vary` điều khiển freshness, validation và representation matching, nhưng **không tự giải quyết** DB commit, dữ liệu riêng tư, invalidation nhiều tầng hoặc nguồn đã stale.

Khi triển khai trong **DATA_CACHING**, hãy phân loại public/private trước, dùng immutable content-hashed URLs cho static assets, chọn browser `max-age` và CDN `s-maxage` theo budget, phát validators đúng, kiểm cache key/`Vary`, thiết kế purge theo URL/tag cùng domain events/outbox, và bảo vệ origin trước stampede. Quan trọng nhất, đo riêng **browser hits, CDN/proxy hits, origin requests, Redis/Caffeine hits, DB QPS, p95/p99 và source revision/stale age**. Thiết kế chỉ đạt mục tiêu khi nó **giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**.
