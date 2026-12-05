# Nhận diện đầu độc cache (cache poisoning)

## 1. Cache poisoning là gì và tại sao khó phát hiện?

Trong phần **Bảo mật** của module **DATA_CACHING**, chúng ta không chỉ thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, mà còn phải bảo đảm một bản sao **đúng đối tượng, đúng phạm vi quyền, đúng biến thể và đúng nội dung**. Một cache có hit rate rất cao vẫn có thể là nguyên nhân phát tán sai lệch cho hàng nghìn người dùng nếu nó đã lưu một response bị thao túng.

**Cache poisoning (đầu độc cache)** là tình huống một giá trị hoặc response không đúng, không đáng tin hoặc do tác nhân không được phép gây ảnh hưởng được **lưu vào cache dưới một khóa có thể được người dùng/yêu cầu khác tái sử dụng**. Khi cache hit, những yêu cầu sau nhận bản đã bị đầu độc thay vì kết quả hợp lệ từ nguồn. Trong HTTP, điều này thường liên quan đến chênh lệch giữa **đầu vào ảnh hưởng response** và **đầu vào được dùng tạo cache key**; trong application cache, có thể là key thiếu scope, source không đáng tin, ghi cache trước commit hoặc serialize nhầm projection.

Ví dụ dễ hình dung trong môi trường thử nghiệm:

~~~text
GET /public/catalog
  -> Request A có một header ảnh hưởng tiêu đề HTML.
  -> Origin tạo một response khác với bản public chuẩn.
  -> Shared cache lưu response đó theo key chỉ chứa URL.
GET /public/catalog từ Request B không có header tương ứng
  -> Shared cache HIT và trả response của A.
~~~

Ở đây, **không nhất thiết cần sửa database**. Lỗi nằm ở đường đi input → representation → cache key → shared reuse. Một biến thể khác xảy ra khi hai tenants có cùng product ID và cache key chỉ là `product:P123`, khiến hệ phục vụ dữ liệu tenant A cho tenant B.

### 1.1. Những kết quả học tập

Sau bài này, người học có thể:

- Nhận diện sự khác nhau giữa **poisoning**, stale data, cache pollution, cache deception và cache key collision.
- Tìm các dấu hiệu một request input **không được gắn vào cache key/`Vary`** nhưng lại thay đổi output.
- Kiểm tra an toàn các lớp browser, shared proxy, CDN, Caffeine L1, Redis L2 và Spring Cache.
- Xác định rủi ro từ host/forwarded headers, query normalization, locale, currency, cookies, quyền và tenant scope.
- Viết các phép thử **differential/cross-request** trong môi trường test, không làm ô nhiễm cache production.
- Thiết kế log/metric và quy trình ứng phó: cô lập route, purge đúng scope, sửa key, kiểm origin/DB và chứng minh đã khắc phục.

### 1.2. Ba đặc tính khiến cache poisoning nguy hiểm

1. **Khuếch đại:** một response sai tạo ra bởi một request có thể được tái sử dụng cho nhiều người dùng trong thời gian freshness/retention.
2. **Bền hơn request ban đầu:** sau khi input độc hại không còn xuất hiện, cached value vẫn có thể tồn tại cho tới TTL, eviction, purge hoặc version change.
3. **Ẩn khỏi origin log:** khi CDN hoặc Caffeine hit, nhiều request không đi tới origin/repository; chỉ kiểm log DB/backend có thể bỏ sót phạm vi ảnh hưởng.

**Giới hạn phạm vi:** các thao tác tái hiện trong bài chỉ thực hiện trên **ứng dụng và tài khoản giả lập do bạn kiểm soát**. Không thử lây response bằng tài khoản thật, request công khai hay CDN production; mục đích là phát hiện và phòng vệ.

## 2. Threat model: tài sản, điểm tin cậy và người có thể ảnh hưởng dữ liệu cache

Trong hệ bán hàng minh họa có **8 pods Spring Boot**, Caffeine L1 tại mỗi JVM, Redis L2 dùng chung, một CDN phía trước API công khai và PostgreSQL làm nguồn chân lý. Người dùng có thể nhập filter/search, gửi các HTTP headers hoặc thuộc các tenants và price tiers khác nhau.

~~~mermaid
flowchart LR
    C["HTTP client không tin cậy"] --> G["CDN / reverse proxy"]
    G --> A["Spring Boot controller"]
    A --> L["Caffeine L1 trên từng pod"]
    L --> R["Redis L2 shared"]
    R --> D["DB / search index là nguồn"]
    W["Domain writer và events"] --> D
    W -.-> R
    W -.-> L
~~~

Sơ đồ là khái niệm, không có nghĩa mọi request đi qua tất cả các tầng khi cache hit. Các **điểm cần đánh giá tin cậy**:

| Điểm | Input có thể bị kiểm soát/ảnh hưởng | Vấn đề cần kiểm |
| --- | --- | --- |
| Browser → CDN | URL, path, query, một số request headers, cookies | Những biến thể nào ảnh hưởng response nhưng không thuộc cache key? |
| CDN → origin | Headers đã normalize, forwarding context, routing và cache rules | CDN/origin có diễn giải khác nhau về key, host, encoding hoặc `Vary`? |
| Controller → Spring Cache | Method args, authenticated context, projection | `@Cacheable` key có đủ tenant/locale/currency/role không? |
| Caffeine → Redis | Schema, TTL, source revision, scope | L1 có dùng lại snapshot sai scope/hết hạn dù L2 đã đổi? |
| Redis → source | Cache miss/fallback và negative results | Timeout có bị ghi thành NOT_FOUND/success? |
| Writer → event consumer | Domain event, outbox, revision, key invalidation | Event sai thứ tự có tái đưa phiên bản cũ vào cache? |
| External services/read models | Search index, price feed, catalog import | Response chưa được xác minh có bị lưu như bản đáng tin không? |

### 2.1. Các tài sản phải bảo vệ

- **Tính bí mật:** dữ liệu cá nhân, giá theo hợp đồng, thông tin tenant, internal-only fields.
- **Tính toàn vẹn:** HTML/JSON, links, nội dung catalog, kết quả truy vấn, quyết định authorization.
- **Độ mới:** source revision, membership của danh sách, quyền đã bị thu hồi và dữ liệu mới commit.
- **Tính sẵn sàng:** nguồn không bị quá tải khi purge hàng loạt, cache miss storm hoặc retry amplification.
- **Khả năng truy vết:** biết entry nào đã bị lưu, bởi request class nào, ở PoP/pod nào và bao nhiêu lượt hit.

### 2.2. Ai có thể là tác nhân?

Không phải lúc nào cũng là người ngoài internet. Cache poisoning có thể bắt nguồn từ:

- Client bên ngoài gửi một input bất thường mà origin đưa vào output nhưng cache không phân biệt.
- User đã đăng nhập ở **tenant A** có thể thao túng representation được vô tình chia sẻ với tenant B.
- Một service trong hệ thống ghi vào Redis theo key chung hoặc dùng serializer sai.
- External feed/search index trả nội dung bị sai, sau đó cache khuếch đại.
- Operator đổi CDN cache rule, stripping `Vary` hoặc ép `public` cho endpoint cá nhân hóa.
- Một race concurrent writer/reader làm cache quay lại bản cũ sau invalidation — đây có thể là lỗi nhất quán, không nhất thiết có attacker.

Không phải mọi lỗi cache đều là tấn công. Trong incident report nên phân biệt **poisoning được quan sát** với **khả năng có thể bị lợi dụng** và **nguyên nhân đã xác nhận**.

## 3. Phân biệt poisoning với những hiện tượng nhìn giống nhau

| Hiện tượng | Bản chất | Dấu hiệu phân biệt |
| --- | --- | --- |
| **Cache poisoning** | Response/value không đáng tin được lưu và tái sử dụng cho yêu cầu không phù hợp | Một input/response sai **được lặp lại qua cache hits** ở những requests khác |
| **Cache pollution** | Cache bị lấp bởi keys ít giá trị hoặc có cardinality lớn | Eviction/hit rate xấu và source QPS tăng; không bắt buộc body bị sửa |
| **Web cache deception** | Một URL/ngữ cảnh private bị quy tắc shared-cache hiểu nhầm là tài nguyên được phép lưu | Private data có thể bị lưu do path/extension/routing mismatch; có thể dẫn đến leak |
| **Normal staleness** | Bản sao từng đúng nhưng chưa nhận update mới | Source đã đổi; key/scope vốn đúng, dữ liệu cũ theo TTL/event lag |
| **Cache key collision** | Hai logical identities bị ánh xạ sang cùng physical key | Có thể gây poisoning/cross-tenant leak, thường từ key encoder thiếu scope/escaping |
| **Cache stampede** | Nhiều requests cùng load source sau miss/expiry | Source QPS tăng; không đồng nghĩa giá trị sai |
| **Origin compromise/dirty feed** | Nguồn đã sai trước khi cache | Cache khuếch đại sai lệch nguồn; chỉ purge không giải quyết gốc |
| **CDN revalidation 304 hợp lệ** | Đã xác thực response vẫn phù hợp | Dùng body đã lưu đúng representation, không phải dấu hiệu poisoning tự thân |

### 3.1. Ví dụ phân biệt thực tế

~~~text
Case A:
  Browser thấy sản phẩm v21, DB đã commit v22.
  Nguyên nhân có thể là TTL/event lag => staleness.

Case B:
  Request có locale=vi lại nhận mô tả tiếng Anh,
  CDN HIT sau khi một request locale=en đã đi qua.
  Nghi cache key/Vary sai => poisoning/variant mixing.

Case C:
  Redis có 10 triệu keys duy nhất từ query random,
  mọi response vẫn đúng nội dung.
  Nghi cache pollution/DoS, không nhất thiết poisoning.

Case D:
  User B nhận JSON chứa accountId của User A khi CDN HIT.
  Đây là sự cố confidentiality nghiêm trọng, có thể do poisoning
  hoặc cache deception/scope mismatch.
~~~

### 3.2. Dấu hiệu không đủ để kết luận

Một `X-Cache: HIT` không tự chứng minh poisoning. Một body khác ở hai requests cũng có thể do A/B testing hợp lệ, feature flag, locale hoặc thay đổi nguồn. Một `Age` lớn nói response có tuổi, không nói ai tạo response hay tính hợp lệ của dữ liệu DB. Phải xác định **tính tương đương của requests, cache key matching, variant dimensions và nguồn output dự kiến**.

## 4. Bất biến trung tâm: cache key phải phản ánh mọi input ảnh hưởng representation

Gọi `R(q)` là selected response/value khi ứng dụng xử lý request `q`, còn `K(q)` là cache key vật lý/logical dùng để tái sử dụng kết quả đó. Với những requests có thể được phục vụ từ cùng một entry:

\[
K(q_1)=K(q_2)
\;\Longrightarrow\;
\operatorname{Reusable}(R(q_1),q_2)
\]

`Reusable` mạnh hơn “cùng JSON một lần”: response phải **đúng tenant, quyền, locale, currency, projection, status, version và freshness** cho request thứ hai. Nếu một input làm thay đổi response nhưng **không đổi cache key** hoặc không được đánh dấu biến thể bằng cơ chế hợp lệ, đó là một **tín hiệu thiết kế có thể bị poisoning**.

### 4.1. Keyed input và unkeyed input

- **Keyed input:** ảnh hưởng selection/matching của cache entry, ví dụ URL path hoặc query component mà cache thực sự dùng.
- **Unkeyed input:** được origin sử dụng để quyết định output nhưng **không thuộc cache key/matching rule** ở tầng cache đang xét.
- **Header variation:** `Vary` của HTTP chỉ định các request header fields ảnh hưởng việc chọn stored response; một CDN override/canonical key riêng có thể xử lý khác.

Một request header không có trong cache key **không tự là lỗi** nếu origin không dùng nó để tạo ra nội dung khác. Lỗi xảy ra tại **điểm giao** giữa dữ liệu tác động representation và khả năng reuse không được phân biệt.

### 4.2. Minh họa đơn giản

~~~text
Request A: GET /public/greeting
           X-Demo-Locale: vi
Origin:    {"greeting":"Xin chào"}

Request B: GET /public/greeting
           X-Demo-Locale: en
Origin:    {"greeting":"Hello"}

Shared cache key (giả định sai): GET + host + path

K(A) == K(B), R(A) != R(B)
=> Shared cache có thể phục vụ lời chào của A cho B.
~~~

Sửa có thể là **bỏ dependency vào header tùy ý**, canonicalize locale vào URI/cache key, dùng `Vary` phù hợp nếu HTTP cache hỗ trợ, hoặc tắt shared caching. Lựa chọn nào đúng phụ thuộc endpoint; không phải cứ thêm càng nhiều `Vary` thì càng an toàn, vì header có cardinality lớn có thể khiến cache churn.

### 4.3. Poisoning không đòi cache lưu vô thời hạn

Một response chỉ có `s-maxage=10` vẫn có thể bị phục vụ sai **hàng nghìn lần trong mười giây** nếu endpoint rất nóng. TTL thấp giảm độ dài cửa sổ nhưng **không sửa được key/scope mismatch**; thời gian một đối tượng tồn tại cũng có thể khác vì stale grace, negative caching, custom CDN rules và L1/L2.

## 5. Dạng HTTP cache poisoning thường gặp: response thay đổi theo header không được key

Với shared proxy/CDN, một dấu hiệu quan trọng là **request có một header được origin dùng khi tạo output**, nhưng edge lại lưu response dưới một key không tính đến header đó.

### 5.1. Header tùy biến quyết định nội dung

Trong **lab có kiểm soát**, một demo controller trả lời theo `X-Demo-Locale`:

~~~http
GET /lab/public/greeting HTTP/1.1
Host: lab.example.invalid
X-Demo-Locale: vi
~~~

Origin có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=0, s-maxage=30

{"greeting":"Xin chào","locale":"vi"}
~~~

Nếu shared cache của lab lưu theo `host + path` nhưng bỏ `X-Demo-Locale`, request với `X-Demo-Locale: en` có nguy cơ nhận cached Vietnamese response. Sự cố **không phụ thuộc header có tên cụ thể nào**; điểm cần kiểm là **header nào thực sự ảnh hưởng origin response**.

Những dấu hiệu có giá trị:

- Direct origin trả hai representations khác nhau theo header, trong khi CDN cache key/matching không phân biệt.
- Response `Vary` thiếu chiều header cần thiết, hoặc CDN cấu hình bỏ qua `Vary`.
- Truy vấn không có header thử nghiệm nhận body đúng với biến thể đã được cache trước.
- Lỗi chỉ xảy ra khi **edge HIT** hoặc sau một request “mở đường” tại cùng PoP.

**Lưu ý:** các ví dụ này chỉ dùng tên miền và tài nguyên lab. Không gửi request gây cache pollution tới website không thuộc quyền quản lý.

### 5.2. `Host` và các forwarding headers

Một số ứng dụng dùng thông tin host/scheme để sinh absolute URL trong response:

~~~text
request metadata
   -> computed publicBaseUrl
   -> canonical link, redirect Location, image URL, password reset link
~~~

Các trường thường cần audit bao gồm `Host`, `Forwarded`, `X-Forwarded-Host` và `X-Forwarded-Proto`. Nếu origin **tin header forwarding do client tự gửi** và dùng nó tạo response, nhưng CDN lại cache theo hostname hợp lệ khác, một request không đáng tin có thể ảnh hưởng URL mà các lượt HIT sau thấy.

Biện pháp thiết kế:

1. Chỉ tin forwarding headers từ **proxy/gateway nằm trong trust boundary** và được cấu hình rõ.
2. Tại gateway, strip/replace forwarding headers do client tự tạo theo một danh sách allowlist.
3. Dùng cấu hình canonical public origin/base URL hợp lệ thay vì dựng từ untrusted input.
4. Redirect/canonical links phải validate hostname/scheme; giá trị không hợp lệ phải bị từ chối hoặc chuẩn hóa.
5. Cache key ở CDN phải phản ánh host/variant thực sự, nhưng **keying không thay input validation**.

Không cố tái hiện tấn công thật vào link đặt lại mật khẩu; đây là ví dụ để phân tích **taint flow của untrusted input**, không phải hướng dẫn khai thác.

### 5.3. `Origin` và CORS variations

Ứng dụng có thể trả:

~~~http
Access-Control-Allow-Origin: https://client-a.example.invalid
Vary: Origin
~~~

Nếu origin thay header `Access-Control-Allow-Origin` theo request `Origin`, cơ chế caching cần xử lý variant phù hợp. **CORS không bảo vệ nội dung private khỏi CDN shared cache**: nó quy định khi nào browser JavaScript được đọc cross-origin response, không quyết định liệu proxy được lưu body theo URI hay không.

Một lỗi `Vary: Origin` có thể gây lỗi CORS hợp lệ hoặc làm policy header sai; nguy cơ dữ liệu phụ thuộc **body, credentials, CDN rules và quyền kiểm soát input**. Không suy mọi sai lệch CORS đều là lộ dữ liệu, nhưng phải test đúng các origin variants.

### 5.4. `Accept-Language`, `Accept-Encoding` và những biến thể quen thuộc

Nếu response đổi theo ngôn ngữ, `Vary: Accept-Language` hoặc URL/query chứa locale là các giải pháp phổ biến. Với compression (gzip/br), cache/proxy phải match đúng `Accept-Encoding` và representation validators. Một CDN có thể tự normalize encoding; cần kiểm các **cache key và response headers sau khi CDN rewrite**, không chỉ headers do controller phát.

Sai khác thường có ba biểu hiện:

- Ngôn ngữ hoặc currency không khớp request.
- Dữ liệu/headers của biến thể A phục vụ cho B.
- Một response body nén/ETag của một variant được áp nhầm sang variant khác.

### 5.5. Khi nào `Vary` không đủ?

`Vary` là một phần của HTTP caching rules, nhưng:

- CDN có thể có custom cache-key/override policy.
- Nhiều query, role, price-tier dimensions không nằm trong headers mà ứng dụng tuyên bố đúng.
- Một header như `X-Request-ID` có cardinality rất cao; đưa vào `Vary` tạo gần như mọi request một variant, che lỗi thiết kế thay vì giải quyết.
- Dữ liệu **cá nhân hóa** không nên mặc định shared-cache chỉ vì có `Vary: Cookie` hay `Vary: Authorization`; các token/headers là bí mật và rotation, logout, access revocation phức tạp.

Đối với endpoint private, `Cache-Control: private, no-store` và CDN bypass theo route thường an toàn hơn việc cố chia mọi user thành cached variants.

## 6. URL, query parameters và normalization mismatch

Một cache có thể chọn key bằng URL đã normalize, trong khi origin đọc request thô hoặc xử lý query params theo quy tắc khác. **Hai requests được edge xem là tương đương nhưng origin trả kết quả khác** là tín hiệu cần kiểm.

### 6.1. Query params bị bỏ khỏi CDN key

~~~text
GET /public/products/P123?currency=VND
GET /public/products/P123?currency=USD
~~~

Nếu origin dùng `currency` để tính display price, nhưng CDN cấu hình bỏ toàn bộ query string để tăng hit rate, response cho VND có thể được tái sử dụng với USD. Dữ liệu trả sai này không nhất thiết do người dùng cố tình tấn công; **nhưng cùng primitive có thể bị khai thác** bằng input được kiểm soát.

Không phải query param nào cũng cần vào key: `utm_source` chỉ dùng analytics và không đổi response có thể được bỏ, **nếu origin thật sự độc lập với nó**. Cache key normalization phải được review dựa trên hàm representation thực, không chỉ dựa trên tên param.

### 6.2. Duplicate parameters và precedence

~~~text
?currency=VND&currency=USD
?currency=USD&currency=VND
~~~

Các frameworks có thể chọn giá trị đầu, cuối hoặc list, còn CDN có thể sort/deduplicate hoặc giữ nguyên. Nếu origin và CDN chọn cách diễn giải khác nhau, attacker có thể tạo một biến thể **được cache như request hợp lệ khác**.

Quy tắc phòng vệ trong ingress:

- Từ chối các duplicate parameters không được cho phép rõ ràng.
- Định nghĩa parser duy nhất với precedence ổn định cho multi-valued filters.
- Normalize locale/currency/case/Unicode/percent-encoding theo cùng schema ở key builder và business logic.
- Với query filters kiểu set, chỉ sort/deduplicate khi thứ tự không có nghĩa nghiệp vụ.

### 6.3. Path canonicalization và route normalization

Các lớp có thể hiểu khác nhau về case sensitivity, percent-decoding, slash, dot segments hoặc trailing slash. Không cần dựng payload khai thác để nhận diện rủi ro: **so sánh normalized route/authorized resource tại origin với normalized cache key ở edge**, rồi viết unit tests cho những dạng được hỗ trợ.

Một rule “cache mọi URL trông như static assets” có thể xung đột với router app cho phép đường dẫn động giống tên file. Khi private content bị lưu vì rule static, đó thường được mô tả là **cache deception**; có thể kéo theo leak tương tự poisoning.

### 6.4. Cache key hash collision và ambiguous encoding

Đối với Redis/Caffeine app cache:

~~~text
key = tenantId + ":" + productId
~~~

Nếu cả hai segments có thể chứa `:`, hai tuples khác nhau có thể tạo cùng chuỗi. Tương tự, serialization từ map không có thứ tự canonical, default/null values không nhất quán hoặc hash quá ngắn có thể khiến cache identity không ổn định.

Key builder nên:

1. Dùng typed descriptor thay vì nối tham số tự do ở nhiều call sites.
2. Có schema version và encode segments không mơ hồ (length-prefix, escaped canonical form hoặc hash đủ mạnh của canonical bytes).
3. Bao phủ tenant, scope, locale, currency, price tier, filter, sort và pagination khi ảnh hưởng output.
4. Kiểm collision, stable serialization và cùng logical request → cùng key qua nhiều pods.

Hash an toàn **không sửa được một descriptor cố ý thiếu tenant hoặc quyền**. Đây là nguyên tắc quan trọng nhất để nhận diện lỗi thiết kế.

## 7. Cross-user và cross-tenant poisoning: một lỗi cache có thể trở thành sự cố bảo mật

Một trường hợp nguy hiểm nhất là **response cho một danh tính được lưu dưới shared key** và phục vụ cho danh tính khác.

### 7.1. Ví dụ API tài khoản riêng

~~~text
User A -> GET /api/me -> {"account":"A","tier":"gold"}
User B -> GET /api/me -> {"account":"B","tier":"basic"}

CDN/cache key sai = GET:/api/me
~~~

Nếu endpoint không được bypass shared cache, một stored response A có thể được trả cho B. Cần kiểm **HTTP cache directives**, CDN override, `Authorization`, cookies và business authorization ở origin. `Set-Cookie` **không phải một bảo đảm phổ quát** rằng mọi CDN không lưu response.

### 7.2. Vì sao `private` không phải encryption?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
~~~

`private` giới hạn shared caches; `no-store` chỉ thị cache không cố tình lưu response theo HTTP semantics. Hai directives không thay thế TLS, authentication hoặc server-side authorization. Với tài nguyên nhạy cảm, **phải cấu hình CDN không override quy tắc bảo vệ** và có integration tests thực.

### 7.3. Spring key thiếu principal/tenant

~~~java
// SAI nếu kết quả phụ thuộc tenantId hoặc quyền của người gọi.
@Cacheable(cacheNames = "productDetails", key = "#productId")
public ProductDetail getProduct(
    String tenantId, String productId, AccessContext access
) {
    return repository.findVisibleProduct(tenantId, productId, access);
}
~~~

Nếu `P123` tồn tại ở tenant 42 và tenant 99, cache có thể phục vụ kết quả tenant 42 cho tenant 99; ngay cả khi ID toàn cục, representation có thể khác theo quyền, vùng, locale, giá riêng hoặc feature flags. Không tự động thêm raw access token vào key — thường tốt hơn **cache public projection đúng scope** hoặc bypass cache private sensitive response.

### 7.4. Không được dựa vào cached authorization để bỏ xác minh

Nếu cache value chứa `"allow":true` và quyền vừa bị thu hồi, một key có TTL 60 giây không phải **revocation barrier**. Với endpoint nhạy cảm, phải có current authorization policy/version/source validation phù hợp. Nếu nguồn kiểm quyền unavailable, thường cần **fail closed** thay vì dùng cached allow stale để ra quyết định.

### 7.5. Kiểm thử hai tài khoản là một smoke test thiết yếu

Sử dụng **hai tài khoản/tenants giả lập** có dữ liệu khác biệt rõ ràng:

~~~text
Session A: GET /api/me -> A
Session B: GET /api/me -> B
Session A: GET /api/me -> A

Assert:
    B không thấy body/headers thuộc A.
    L1/L2/CDN không dùng chung key cho private variants.
    Source authorization được kiểm tại điểm cần thiết.
~~~

Một test chỉ so HTTP status `200` sẽ **không phát hiện** cross-user leak. Test phải so identity marker giả, scope, value projection, cache status và origin hit/miss.

## 8. Poisoning qua response status, redirects và negative cache

Không chỉ body `200 OK` có thể được lưu. Tùy HTTP caching rules và CDN configuration, một số redirects, 404/negative responses và error objects cũng có thể được cache.

### 8.1. Redirect bị ảnh hưởng bởi untrusted input

Nếu origin tạo header `Location` từ một nguồn host/path không đáng tin rồi shared-cache lưu response redirect, requests sau có thể bị dẫn tới URL ngoài ý muốn. Dấu hiệu là **redirect target khác canonical origin**, xuất hiện lặp lại trên edge HIT dù request sau không chứa input ban đầu.

Kiểm tra:

- Header forwarding nào được trust và strip ở gateway?
- Location/canonical link có được tạo từ configured public base URL không?
- Redirect path/host đã validate allowlist chưa?
- Status/TTL redirect có bị CDN cache override không?

Tái hiện bằng lab redirect tới **hostname thử nghiệm do bạn kiểm soát**, tuyệt đối không dùng trang thu thập credential hoặc tên miền người khác.

### 8.2. Poisoning bằng cached 404/empty result

~~~text
T0: Query kết quả rỗng do request context sai hoặc source lỗi.
T1: App ghi EMPTY vào query cache với TTL 5 phút.
T2: Users khác cùng logical key nhận EMPTY dù source có dữ liệu.
~~~

**Phân biệt**:

- `NOT_FOUND` phải do source xác nhận cho đúng tenant/visibility scope.
- `UNAVAILABLE` từ DB/Redis/search timeout **không phải** NOT_FOUND.
- Cached query empty cũng có dependency: insert một sản phẩm mới có thể làm query kết quả không rỗng.
- `404` có thể được shared cache lưu tùy HTTP rules và cấu hình; đặt policy rõ cho negative response.

### 8.3. Error-page caching

Một gateway/CDN có thể cache fallback HTML/error body theo rule riêng. Nếu error template đưa request-supplied data vào body không an toàn và shared-cache lưu nó theo public key, user sau có thể thấy bản lỗi chứa nội dung khác thường. Với dữ liệu nhạy cảm, error bodies phải **không tiết lộ details nội bộ**, không reflect uncontrolled HTML, và tránh shared caching khi không phù hợp.

### 8.4. `ETag` và `304` không chứng minh nội dung sạch

`ETag` mô tả validator của selected representation; `304 Not Modified` có thể khiến cache **tiếp tục dùng body đã lưu**. Nếu cached body bị đầu độc nhưng origin validator hoặc variant matching không đúng, một revalidation `304` không tự khôi phục nội dung đúng. Khi điều tra, đối chiếu **origin body canonical, ETag, Vary và source revision**, không chỉ thấy `304` rồi kết luận không có vấn đề.

### 8.5. Stale grace có thể kéo dài cửa sổ ảnh hưởng

`stale-while-revalidate`/`stale-if-error` hoặc CDN-specific “serve stale on error” có thể khiến stored object tiếp tục được dùng sau freshness lifetime trong điều kiện cho phép. Đối với response bị nghi đầu độc, **không coi TTL expiry là đã thu hồi hoàn toàn** nếu còn stale retention, Caffeine L1, regional shield hoặc browser fresh copies.

## 9. Application-cache poisoning: Spring Cache key thiếu scope hoặc projection sai

Không có CDN vẫn có thể xảy ra cache poisoning. Trong Spring Boot, `@Cacheable` có thể lưu kết quả method trong Caffeine/Redis và trả lại **mà không gọi method**, dẫn tới cache bypass một số kiểm tra nếu kiến trúc sai.

### 9.1. Phân biệt authentication, authorization và cache reuse

~~~text
Request
  -> Authentication: caller là ai?
  -> Authorization: caller có được xem resource này?
  -> Method/cache proxy: key được tạo từ những đối số nào?
  -> Cache hit: method body có thể KHÔNG được chạy.
~~~

Nếu authorization chỉ nằm **bên trong method bị `@Cacheable` bỏ qua khi cache hit**, và key không phân biệt quyền, một user có thể nhận value được tạo khi user khác có quyền. Trường hợp này nguy hiểm hơn stale hiển thị thông thường vì nó phá security boundary.

### 9.2. Ví dụ sai và nguyên nhân

~~~java
@Cacheable(cacheNames = "invoice", key = "#invoiceId")
public InvoiceDto getInvoice(
    String tenantId,
    String invoiceId,
    Authentication user
) {
    authorization.checkCanView(user, tenantId, invoiceId);
    return repository.loadInvoice(tenantId, invoiceId);
}
~~~

**Sai ở đâu?**

1. Key chỉ chứa `invoiceId`; thiếu tenant và scope.
2. Khi entry đã tồn tại, method body không chạy → `checkCanView(...)` nằm trong method có thể bị skip.
3. User có access ban đầu có thể làm cache lưu response mà user khác lấy lại, tùy entry routing và key.
4. TTL/eviction chỉ giới hạn duration/capacity, không đảm bảo authorization.

### 9.3. Kiến trúc an toàn hơn

~~~text
controller/service entry:
    validate request identity and authorization
    validate tenant from server-side trusted context
    then call public-projection lookup (if cacheable)

public-projection lookup:
    key = canonical(tenant, locale, schema, productId)
    value = immutable DTO không chứa private fields

private/sensitive lookup:
    bypass shared cache or use rigorously scoped policy
    with required authorization/version checks on every request
~~~

Với quyền có thể thay đổi nhanh, **không chỉ thêm user ID vào key rồi kết luận an toàn**. Authorization phải được thực thi đúng lúc và đủ version semantics. Cache per-user có thể vẫn giữ dữ liệu sau logout/revocation.

### 9.4. Key generator đúng phạm vi phải đến từ trusted context

Một request header `X-Tenant-ID` do client tự nhập **không tự đại diện tenant đã được xác thực**. Nếu service dùng header đó tạo key và query source, attacker có thể đổi tenant trong input. Phải derive tenant/scope từ **trusted authenticated principal/session/policy**, rồi so với route resources và owner metadata.

Một typed key:

~~~java
record PublicCardKey(
    String tenantId,
    String locale,
    String currency,
    String productId,
    int schemaVersion
) {}
~~~

Key builder cần deterministic, encode không collision và được dùng **đồng nhất trong get/put/evict**. Không trộn `String productId` với `ProductKey` có `equals/hashCode` khác nhau giữa JVMs hoặc JSON serializers.

### 9.5. Spring Cache với nhiều regions

~~~java
@Cacheable(cacheNames = "publicProductCards",
           key = "@cacheKeys.publicCard(#tenant, #locale, #currency, #id)")
public PublicProductCard findPublicCard(
    String tenant, String locale, String currency, String id
) {
    return repository.findPublicProjection(tenant, locale, currency, id);
}
~~~

`cacheKeys` là bean tự định nghĩa; code chỉ minh họa identity của cache. Trong production, `tenant` phải được cấp từ **trusted auth context**, không lấy thẳng query parameter không kiểm. Không trả private fields trong `PublicProductCard`, kể cả khi key đã phân biệt tenant.

### 9.6. Cache annotation có thể không được gọi vì self-invocation

Trong Spring proxy mode phổ biến, một call `this.findPublicCard(...)` từ cùng bean có thể bỏ qua cache interceptor. Lỗi này thường gây **không cache** thay vì poisoning, nhưng làm dấu hiệu hit/miss đánh lừa người điều tra. Luôn xác minh runtime `CacheManager`, cache names, key expressions và execution path; không suy từ việc annotation xuất hiện trong source.

### 9.7. `unless`/`condition` không phải lớp kiểm quyền tự động

`@Cacheable(condition=..., unless=...)` có thể giúp không cache những kết quả nhất định, nhưng SpEL có thể thiếu scope hoặc chỉ kiểm một trạng thái khi method chạy. Khi **cache hit**, method không chạy; vì thế những kiểm tra chỉ đặt trong method và không nằm ở boundary trước cache không tạo bảo vệ ổn định.

## 10. Caffeine L1 + Redis L2: những chỗ dữ liệu sai có thể lan hoặc tồn tại

Một lỗi poisoning trong **shared Redis L2** có thể được nhiều pods nạp vào Caffeine L1. Sau đó, dù Redis key đã bị xóa, các pods vẫn có thể phục vụ local poisoned value tới hết TTL hoặc cho tới khi nhận invalidation.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant P as Pod A + Caffeine
    participant R as Redis shared L2
    participant Q as Pod B + Caffeine
    participant B as Request B
    A->>P: Request biến thể A
    P->>R: PUT response A vào key chung K
    B->>Q: Request biến thể B
    Q->>R: GET K
    R-->>Q: HIT response A
    Q-->>B: Trả response A (sai scope)
    Note over Q: Sau đó L1 vẫn giữ bản A
~~~

### 10.1. Redis DEL không thu hồi Caffeine L1

Một `DEL K` trong Redis chỉ thay đổi Redis key. Nó không tự xóa mọi bản sao L1 trên 8 pods. Những cơ chế thường cần được cân nhắc:

- Invalidation fanout tới từng pod với độ tin cậy và reconciliation.
- Local TTL ngắn cùng **absolute `freshUntil`** gắn từ nguồn.
- Trusted generation/revision guard để pod nhận biết version mới.
- Clear hoặc mark local cache untrusted sau mất kết nối sự kiện.

Redis Pub/Sub có thể mất messages khi pod offline; Redis Streams với **một consumer group chung** thường chia messages giữa consumers, không broadcast cùng event tới mọi L1. Nếu mỗi pod cần xử lý mọi invalidation, phải thiết kế delivery topology tương ứng.

### 10.2. TTL reset có thể kéo dài tác động poisoning

~~~text
T0 Redis lưu poisoned snapshot, business freshUntil = T0+60s.
T+55s Pod B GET Redis và PUT Caffeine TTL=30s mới.
T+70s Pod B vẫn HIT Caffeine nếu chỉ kiểm expireAfterWrite.
~~~

Không được “trẻ hóa” dữ liệu bằng timestamp cache put; mỗi snapshot phải mang source/event version và absolute `freshUntil`. Với dữ liệu poisoning đã được xác nhận, **bypass/purge toàn bộ relevant tiers** có thể cần ngay trước khi TTL tự hết.

### 10.3. Replica lag và failover không giống tấn công nhưng có thể tái nhiễm

Trong Redis replication bất đồng bộ, khi primary failover, replica được promote có thể chưa nhận hết những writes mới; cached state có thể **lùi revision**. Một API vừa xóa hoặc sửa poisoning ở primary cũ có thể thấy value cũ sau failover nếu topology/persistence chưa đồng bộ.

Không kết luận có attacker chỉ vì value “hồi sinh”: xác minh timeline failover, replica lag, event version, source revision và logs. Nhưng với security impact, vẫn phải **chặn phục vụ value sai**, đồng thời điều tra nguyên nhân thực.

### 10.4. Capacity eviction có thể che dấu biểu hiện

Khi Caffeine `maximumSize` hoặc Redis `maxmemory-policy` evict poisoned key, lỗi có thể tự biến mất trước khi điều tra, khiến tests khó tái hiện. Ngược lại, nếu key rất hot, nó có thể được giữ lâu hơn những keys ít dùng tùy eviction/admission policy. **Không dùng “không còn entry lúc kiểm tra” làm bằng chứng sự cố chưa từng xảy ra.**

### 10.5. So sánh source revision và cache revision

Nếu Redis chứa `ProductCard(P123, revision=11)` nhưng DB authoritative đã ở revision 12, đó là dấu hiệu stale/regression. Tuy nhiên một poisoned HTML response có thể mang cùng DB revision nhưng sai `Host`/locale. Vì vậy metadata cần bao gồm **scope, projection version, key fingerprint, source revision và response variant** — không chỉ một số tăng.

### 10.6. Race read–invalidate–put có thể tái tạo poisoned value

~~~text
T0 Loader A đọc ProductCard v11 với scope hợp lệ.
T1 Loader A tạm dừng trước khi ghi Redis/Caffeine.
T2 Writer commit ProductCard v12 và invalidator DEL key.
T3 Loader A tiếp tục put v11 vào key đã bị xóa.
T4 Requests khác HIT v11 dù invalidation đã chạy.
~~~

Đây là lỗi race **read–invalidate–put**, không cần attacker chủ động. Với dữ liệu nhạy cảm, một stale value có thể tương đương sự cố toàn vẹn; nếu quyền/projection cũng thay đổi, hậu quả có thể là leak. Dùng revision floor, generation/epoch token và **conditional publish nguyên tử** tương ứng với cache tier để loại bỏ put cũ; không coi một `if (revision < current)` nằm tách rời `cache.put` là an toàn trước concurrency.

### 10.7. Phân biệt CacheLookup: HIT, MISS và UNAVAILABLE

~~~text
CacheLookup.HIT:
    Có value; phải kiểm scope, schema, revision và freshUntil.

CacheLookup.MISS:
    Không có value phù hợp; có thể bounded-load từ source.

CacheLookup.UNAVAILABLE:
    Redis timeout/network/codec failure; không kết luận NOT_FOUND,
    không ghi EMPTY/negative cache như một success.

SourceResult.NOT_FOUND:
    Chỉ được tạo khi nguồn đáng tin xác nhận đúng scope;
    nếu cache negative thì TTL/invalidation riêng.
~~~

Một `CacheLookup` typed result như trên là **mẫu hợp đồng ứng dụng**, không phải kiểu mặc định có sẵn trong Spring Cache. Nhiều incidents “cached 404” thật ra bắt đầu từ việc handler biến mọi exception thành `null` rồi vô tình ghi negative result. Quan sát phải phân loại nguyên nhân chứ không chỉ đếm miss.

## 11. Dữ liệu nguồn và serialization: poisoning không chỉ đến từ HTTP request

Một cache có thể lưu **kết quả sai ngay từ loader**, trước khi bất kỳ shared HTTP proxy nào tham gia. Nguồn có thể là external feed, file import, search index, message broker hoặc một serializer không kiểm schema.

### 11.1. Dữ liệu không đáng tin từ feed/import

Ví dụ một public catalog importer nhận `displayName` từ bên thứ ba. Nếu ứng dụng đưa nội dung thô vào HTML mà không encode đúng context, cache có thể phục vụ một representation nguy hiểm cho nhiều người xem. Cần:

- Validate schema/type/length và business constraints khi ingest.
- Context-appropriate output encoding, không xem caching là một sanitizer.
- Chỉ cache projection đã được xử lý theo policy.
- Ghi nguồn dữ liệu và version để có thể truy vết khi phát hiện anomaly.

Đây là **nguồn-to-cache contamination**. Nếu đầu vào không đáng tin chưa được lọc, xóa cache mà không sửa nguồn sẽ chỉ làm origin tái tạo cùng value sai.

### 11.2. Không deserialize Redis data bằng cấu hình tùy tiện chấp nhận type nguy hiểm

Nếu attacker hoặc một service không đủ quyền có thể **ghi bytes tùy ý vào Redis key**, deserialization không an toàn có thể biến cache read thành lỗ hổng sâu hơn. Dùng typed DTOs, serializers hạn chế polymorphic types, không bật default typing/Java native deserialization cho untrusted cache bytes một cách tùy tiện.

Nguyên tắc vận hành:

- Redis ACL/network segmentation: chỉ service cần thiết được đọc/ghi đúng namespace.
- Tách trusted cache keys khỏi shared keys có thể bị ảnh hưởng bởi user input.
- Không coi cache storage là một nguồn được tin hoàn toàn; validate schema version và required fields.
- Tránh lưu secrets/passwords/tokens trong raw cache payload hoặc logs trừ khi có lý do và bảo vệ đầy đủ.
- Test codec failure như một **lỗi**, không diễn giải thành `NOT_FOUND`.

### 11.3. Serializer version và rolling deployments

Pod A dùng schema v3, Pod B dùng schema v4; nếu cả hai chung physical key nhưng representation thay đổi, một pod có thể deserialize sai, bỏ qua required scope hoặc trả default fields không hợp lệ. Version namespace trong key (`card:v4:...`), schema marker trong value, migration/backward compatibility và tests liên phiên bản giúp ngăn “poison” do deploy.

### 11.4. Object mutability ở Caffeine

Nếu Caffeine lưu một mutable object rồi các requests sửa trực tiếp object ấy, một request có thể làm thay đổi giá trị mà requests khác đọc, **không cần gọi `cache.put`**. Đây là dạng shared-state contamination:

~~~java
// Rủi ro: trả một Map mutable đang được giữ trong cache.
Map<String, Object> cached = cache.getIfPresent(key);
cached.put("visibleToPublic", true); // thay state chia sẻ!
~~~

Dùng immutable DTO/records, defensive copies khi cần và không đưa JPA entities/lazy proxies có mutable collections vào shared cache. Đặc biệt không để một request áp dụng “discount tùy user” bằng cách mutate ProductCard được cache cho public traffic.

### 11.5. Cache poisoning và stored content injection là hai lớp khác nhau

Nếu nội dung HTML do source không đáng tin và không được encode, đó có thể là stored content injection/XSS. Nếu response ấy còn được shared-cache dùng sai cho những users/variants khác, cache làm **khuếch đại phạm vi tác động**. Phân tích hai nguyên nhân riêng: kiểm input/output encoding và sửa cache key/visibility/cacheability.

## 12. Nhận diện poisoning từ triệu chứng: dấu hiệu nào mạnh, dấu hiệu nào yếu?

Khi có báo cáo “người dùng thấy nội dung lạ”, không nên xóa toàn bộ cache trước khi thu thập bằng chứng tối thiểu nếu chưa cần containment ngay. Một số dấu hiệu có giá trị cao:

| Dấu hiệu | Cách diễn giải có thể | Việc xác minh tiếp |
| --- | --- | --- |
| Hai requests khác tenant/locale/currency nhận **cùng body** nhưng expected khác | Nghi cache key thiếu scope/variant | So source output, normalized cache key và hit trace |
| Lỗi xuất hiện **chỉ khi CDN HIT**, origin bypass trả đúng | Nghi shared HTTP cache chứa bản sai | Kiểm `Vary`, keyed/unkeyed inputs, CDN rules và PoP |
| Lỗi tồn tại khi request ban đầu đã kết thúc | Nghi cached value được tái sử dụng | Correlate entry creation, Age/TTL, request group |
| Một PoP sai, PoP khác đúng | Nghi edge-local entry hoặc purge propagation | Synthetic probes nhiều PoPs và origin baseline |
| Chỉ pod B sai, pod A đúng | Nghi local Caffeine L1 stale/poisoned | So local entry revision, event listener, key version |
| JSON body có tenant/user marker khác request | Sự cố bảo mật cần ưu tiên | Bypass shared cache, kiểm identity boundaries và impact |
| Cached redirect trỏ host ngoài allowlist | Nghi untrusted host/forwarding dependency | So canonical redirect origin và forwarding trust config |
| Cached 404/empty khi source có entity | Negative cache sai hoặc outdated | Kiểm source timeout vs NotFound, create event, TTL |
| Sau deploy schema, một số pods trả defaults kỳ lạ | Nghi serialization/schema mismatch | Key prefix, codec, deploy versions và payload metadata |
| Source QPS tăng, Redis key count lớn, response vẫn đúng | Nghi cache pollution/eviction | Key cardinality, TTL, admission và attack traffic rate |

### 12.1. Thứ bậc bằng chứng

**Yếu:** một screenshot người dùng, một response lạ hoặc một header `X-Cache: HIT`.

**Trung bình:** tái hiện trên một route test ở cùng PoP; content thay đổi theo request variation nhưng cache header/key có dấu hiệu không phân biệt.

**Mạnh:** cùng input và source version, **origin baseline đúng**; hai request variants phải khác nhưng shared cache dùng chung entry; response của biến thể A xuất hiện ở B **chỉ sau khi cache được nạp**; purge/bypass khiến sai lệch biến mất rồi tái hiện khi config sai được bật trong lab.

**Kết luận điều tra:** cần chứng minh **request class A → shared entry K → request class B nhận value của A**. Nếu chưa đủ, ghi “suspected cache poisoning” cùng hypotheses và bằng chứng, tránh tuyên bố đã có attacker.

### 12.2. Những nguyên nhân gây dương tính giả

- A/B testing hoặc feature flags phân bổ động nhưng không được ghi trong log.
- CDN PoP khác nhau dẫn tới freshness và rollout khác nhau.
- Browser/service worker cache giữ response cũ dù CDN đã purge.
- L1 local entries chưa nhận invalidation dù Redis L2 đã thay đổi.
- Search index/read replica lag hoặc source không cùng transaction snapshot.
- Redirect có điều kiện hoặc locale selection rules chưa rõ.
- Request `Cache-Control: no-cache` hoặc DevTools Disable cache đã thay đổi luồng.
- Provider header “HIT” có định nghĩa riêng hoặc response đi qua nhiều cache tiers.

Trước khi kết luận, tạo **một bảng giả thuyết** nêu dữ kiện hỗ trợ/phản bác mỗi hướng.

### 12.3. Dấu hiệu ở source log có thể rất ít

Khi CDN đã có poisoned entry, các requests HIT không tới origin. Khi Caffeine L1 hit, Redis/DB cũng không nhận GET. Muốn xác định phạm vi, cần **edge access logs, per-region hits/keys metadata, sampled request/response fingerprints và synthetic probes**; chỉ đọc PostgreSQL audit log không đủ.

## 13. Quy trình kiểm chứng an toàn: differential requests và cache-hit observation

Mục tiêu của phép thử là phát hiện **một biến thể không được key nhưng ảnh hưởng output**, không phải đầu độc tài nguyên thật. Dùng route lab không có dữ liệu người dùng, hostname `*.example.invalid`, test-tenant và cache namespace riêng.

### 13.1. Lập bảng trước khi gửi request

| Biến được thay | Canonical A | Canonical B | Expected output | Expected cache identity |
| --- | --- | --- | --- | --- |
| Locale | `vi` | `en` | Lời chào khác | Key/Vary phân biệt |
| Currency | `VND` | `USD` | Giá khác | Key khác |
| Tenant | `test42` | `test99` | Data khác | Không được shared cache cùng key |
| Price tier | `retail` | `partner` | Giá/discount khác | Key/projection khác |
| Tracking parameter | `utm_source=a` | `utm_source=b` | Giống nhau nếu analytics-only | Có thể cùng key nếu origin output như nhau |
| Dummy request ID | `req-a` | `req-b` | Giống nhau nếu chỉ dùng tracing | Không nhất thiết key khác |
| Accepted language | `vi` | `en` | Nếu representation phụ thuộc header thì khác | `Vary`/custom key phù hợp |

**Nguyên tắc:** chỉ test một dimension mỗi lần trong một test fixture có source state cố định. Không gửi đồng thời nhiều inputs rồi không biết yếu tố nào làm response khác.

### 13.2. Chuỗi thử có kiểm soát

~~~text
Step 0: Bảo đảm hostname/tenant/namespace là lab riêng.
Step 1: Lấy baseline từ origin qua đường được phép,
        ghi body fingerprint/ETag và sourceRevision.
Step 2: Xác định expectation:
        A != B ở origin; A và B có được dùng chung cache không?
Step 3: Dùng test-only purge/bypass để tạo cache state ban đầu sạch.
Step 4: Gửi variant A qua test CDN/shared cache.
Step 5: Gửi variant B qua cùng route test, ghi body/headers.
Step 6: Đổi thứ tự B rồi A trong lần test độc lập.
Step 7: So identity/currency/locale/schema, cache key diagnostics,
        HIT/MISS/Age, origin request count và source version.
Step 8: Chỉ đánh dấu confirmed khi behavior khớp một mismatch
        có thể giải thích bằng cache state; dọn namespace test.
~~~

**Không** dùng `purge all` trên production, không thử thay đổi account thật và không chạy các requests tự động trên các site không thuộc quyền kiểm soát.

### 13.3. Các biến cần giữ ổn định

Giữ source revision, test account permissions, response compression, cookies, User-Agent, feature flags và CDN PoP routing ổn định hết mức có thể. Nếu source update giữa hai lần thử, output khác là hợp lệ và sẽ làm sai kết luận.

Nếu CDN dùng edge PoPs khác nhau, cùng một key có thể có trạng thái HIT/MISS khác nhau; kiểm probe location hoặc dùng lab reverse proxy đơn vùng. Thử trên nhiều PoPs **sau khi** đã hiểu hành vi một PoP.

### 13.4. Không nhầm browser cache với CDN cache

`curl` cơ bản không tự lưu persistent HTTP response cache như browser khi chạy hai lần. Gửi hai request bằng `curl` qua CDN có thể quan sát CDN behavior nhưng **không chứng minh browser local hit**.

Trong browser:

1. Kiểm DevTools Network với cache ON.
2. Xem `from memory/disk cache`, `Age`, `ETag`, conditional `304`.
3. Kiểm Service Worker intercept/Cache API nếu ứng dụng dùng.
4. Lặp bằng browser profile test độc lập với cookies test giả.

Một browser đang giữ poisoned response có thể tiếp tục dùng nó dù CDN đã purge; đó là điểm cần ghi vào incident blast-radius.

### 13.5. Cách dùng `curl` để quan sát, không phải làm ô nhiễm

~~~bash
# Chỉ sử dụng tên miền và route lab do nhóm sở hữu.
curl -sS -D - -o /dev/null \
  'https://lab.example.invalid/public/greeting'

curl -sS -i \
  -H 'X-Demo-Locale: vi' \
  'https://lab.example.invalid/public/greeting'

curl -sS -i \
  -H 'X-Demo-Locale: en' \
  'https://lab.example.invalid/public/greeting'
~~~

Các ví dụ trên là **lệnh kiểm thử minh họa**, không phải dữ liệu đầu ra thực tế. Ghi cả `Date`, `Age`, `Cache-Control`, `Vary`, vendor cache status, `ETag` và body fingerprint. Provider-specific headers như `X-Cache` không được xem là chuẩn chung; giải thích theo chính CDN đang chạy.

## 14. Công thức kiểm định: response equivalence, scope và cache key

Một bài test tự động nên diễn đạt rõ tính đúng đắn **không chỉ bằng cache hit ratio**.

### 14.1. Reuse equivalence

Với một tập requests `Q` và thông tin source snapshot cố định, nếu hai requests ánh xạ vào cùng cache entry, cached response phải phù hợp với cả hai:

\[
\forall q_1,q_2\in Q:
\quad K(q_1)=K(q_2)
\Rightarrow
\operatorname{EquivalentForReuse}(R(q_1),R(q_2))
\]

`EquivalentForReuse` không nhất thiết bằng bytes nếu response có những headers hop-by-hop, `Date` hoặc metadata thay đổi hợp lệ. Nó kiểm **business output, authorization, representation selection, schema và freshness**, tránh false positives do những khác biệt không có ý nghĩa.

### 14.2. Scope isolation

Nếu response được tạo cho `tenant42` và request cho `tenant99` không được quyền xem:

\[
\operatorname{CanReuse}(\text{response}_{42},\text{request}_{99})
=\mathrm{false}
\]

Không nên phụ thuộc việc product IDs “thường là globally unique” nếu query/price/permission vẫn tenant-specific. Test rõ cả **key distinction** và **authorization outcome**, vì chỉ một trong hai chưa phải bảo vệ đầy đủ.

### 14.3. Source-of-truth check

Giả sử source có `revision=22` và cache chứa `revision=21`, đó là **revision mismatch** có thể do stale. Nếu output còn chứa tenant/locale marker sai, nguyên nhân có thể là key collision/poisoning. Đo **cả source revision, scope fingerprint và projection hash** để phân loại.

### 14.4. Tính lặp lại có kiểm soát

Một poisoning bug tốt nhất nên tái hiện với:

~~~text
clean lab cache -> A -> B = wrong result
clean lab cache -> B -> A = wrong result đối xứng/khác expected
disabled cache  -> A/B = đều đúng
fixed key/Vary  -> A/B = đều đúng qua cache
~~~

Không bắt mọi lỗi đều cho kết quả đối xứng; một số CDN có bypass, admission hoặc status caching khác nhau giữa biến thể. Quan trọng là mô tả **đúng điều kiện HIT/MISS và nguồn value**.

## 15. Spring Boot lab: chứng minh header variation và kiểm tra ở hai tầng

Ví dụ dưới đây dùng một public greeting **không có dữ liệu cá nhân**. Nó cho phép thấy sự khác nhau giữa **origin trả đúng theo header** và **shared proxy/CDN có chọn đúng representation không**.

### 15.1. Controller đáp ứng đúng `Vary`

~~~java
import java.util.Map;
import java.util.Set;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class LabGreetingController {
    @GetMapping("/lab/public/greeting")
    ResponseEntity<Map<String, String>> greeting(
        @RequestHeader(name = "X-Demo-Locale",
                       defaultValue = "en") String locale
    ) {
        if (!Set.of("vi", "en").contains(locale)) {
            return ResponseEntity.badRequest().build();
        }
        String value = "vi".equals(locale) ? "Xin chào" : "Hello";

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL,
                    "public, max-age=0, s-maxage=30")
            .header(HttpHeaders.VARY, "X-Demo-Locale")
            .body(Map.of("locale", locale, "greeting", value));
    }
}
~~~

Đây là một **lab-only controller** với header giới hạn hai giá trị và response không có sensitive data. `Vary: X-Demo-Locale` yêu cầu shared HTTP cache hỗ trợ chuẩn phải phân biệt variants. `s-maxage=30` áp cho shared cache, `max-age=0` khiến browser không có positive freshness lifetime theo directive chung.

**Không coi ví dụ là khuyến nghị nên dùng custom header locale trên mọi API.** Trong ứng dụng thực, URL/`Accept-Language` với normalization và cache policy rõ thường dễ quản trị hơn; một CDN có thể bỏ qua `Vary` do custom edge rules và cần integration test riêng.

### 15.2. Unit/integration test origin không chứng minh CDN đúng

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LabGreetingControllerTest {
    @Autowired MockMvc mvc;

    @Test
    void responseVariesByLocaleAndAdvertisesVary() throws Exception {
        mvc.perform(get("/lab/public/greeting")
                .header("X-Demo-Locale", "vi"))
           .andExpect(status().isOk())
           .andExpect(header().string("Vary", "X-Demo-Locale"))
           .andExpect(jsonPath("$.greeting").value("Xin chào"));

        mvc.perform(get("/lab/public/greeting")
                .header("X-Demo-Locale", "en"))
           .andExpect(status().isOk())
           .andExpect(header().string("Vary", "X-Demo-Locale"))
           .andExpect(jsonPath("$.greeting").value("Hello"));
    }
}
~~~

Test xác minh **origin contract** khi request đi qua Spring MVC, không giả lập edge PoP hoặc CDN cache key. Một CDN misconfiguration vẫn có thể phục vụ nhầm variant mặc dù unit test pass. Cần **test qua CDN test zone** và so cache status/variant ở bước tiếp theo.

### 15.3. Ví dụ shared-cache bug dưới dạng logic mô phỏng

~~~text
// INSECURE lab pseudocode, KHÔNG triển khai ra route thật:
cacheKey(request) = request.method + ":" + request.path
originResponse(request) depends on X-Demo-Locale

1. clear lab cache
2. request locale=vi -> origin returns "Xin chào", cache under GET:/lab/public/greeting
3. request locale=en -> cache returns "Xin chào", instead of "Hello"

Fix:
    selected variants = method + canonical URI + normalized locale
    OR rely on correct HTTP Vary semantics with provider validation
    OR mark route not shared-cacheable.
~~~

Chỉ cần mô phỏng key ở test harness; không phải tạo một CDN production misconfiguration để kiểm hiện tượng.

### 15.4. Key builder an toàn hơn cho public product projection

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Locale;

record PublicCardScope(
    String tenantId, String locale, String currency,
    String productId, int schemaVersion
) {}

final class PublicCardCacheKeys {
    static String key(PublicCardScope scope) {
        return "publicCard:v" + scope.schemaVersion()
            + ":t:" + enc(scope.tenantId())
            + ":l:" + enc(scope.locale().toLowerCase(Locale.ROOT))
            + ":c:" + enc(scope.currency().toUpperCase(Locale.ROOT))
            + ":p:" + enc(scope.productId());
    }

    private static String enc(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing key dimension");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

Ví dụ tạo key deterministically từ **trusted typed scope**; Base64 URL-safe giúp từng component không chứa dấu `:` làm lẫn ranh giới. Nó **không tự đảm bảo** input đã được authorize, schema version tương thích hoặc source projection không lộ thông tin. `locale` cần canonicalization theo danh sách locales được hỗ trợ, không tùy tiện coi mọi case/region là tương đương.

### 15.5. Một test key invariant bằng JUnit

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PublicCardCacheKeysTest {
    @Test
    void isolatesTenantCurrencyAndLocale() {
        var base = new PublicCardScope("tenant42", "vi", "VND", "P123", 4);
        var otherTenant =
            new PublicCardScope("tenant99", "vi", "VND", "P123", 4);
        var otherCurrency =
            new PublicCardScope("tenant42", "vi", "USD", "P123", 4);
        var otherLocale =
            new PublicCardScope("tenant42", "en", "VND", "P123", 4);

        assertNotEquals(PublicCardCacheKeys.key(base),
                        PublicCardCacheKeys.key(otherTenant));
        assertNotEquals(PublicCardCacheKeys.key(base),
                        PublicCardCacheKeys.key(otherCurrency));
        assertNotEquals(PublicCardCacheKeys.key(base),
                        PublicCardCacheKeys.key(otherLocale));
        assertEquals(PublicCardCacheKeys.key(base),
                     PublicCardCacheKeys.key(base));
    }
}
~~~

Thêm test về delimiter, default/null, filter order và serialization across language/runtime nếu dùng Redis shared. Không nhầm test “hai keys khác nhau” với test **end-to-end authorization**.

### 15.6. Đặt authorization ở đường vào trước lookup

~~~java
@Service
final class SecureProductFacade {
    private final AuthorizationService permissions;
    private final PublicProductCardReader cards;

    SecureProductFacade(
        AuthorizationService permissions,
        PublicProductCardReader cards
    ) {
        this.permissions = permissions;
        this.cards = cards;
    }

    public PublicProductCard forCurrentUser(
        AuthenticatedUser caller, String productId
    ) {
        String tenant = caller.verifiedTenantId();
        permissions.requireCanRead(caller, tenant, productId);
        return cards.findPublicCard(tenant, caller.locale(),
                                    caller.currency(), productId);
    }
}
~~~

`AuthorizationService`, `PublicProductCardReader`, `AuthenticatedUser` và DTO ở đây là **domain interfaces do ứng dụng định nghĩa**. Cách tổ chức này giúp kiểm quyền ở facade cho **mỗi request trước khi vào cache reader**, nhưng không thay permission/version checks ở các nguồn nhạy cảm; các đường gọi khác phải không bypass facade trái phép. Đối với **private** data, thường tốt hơn bỏ shared caching hoàn toàn.

## 16. Observability: dấu vết đủ để nhận biết poisoned entry mà không lộ dữ liệu

Để nhận diện poisoning, cần liên kết được:

~~~text
request variant -> normalized cache key -> HIT/MISS
  -> stored representation scope/version
  -> origin response/source revision
  -> consumer requests bị ảnh hưởng
~~~

### 16.1. Metadata quan sát nên có

| Metadata | Mục đích | Giới hạn |
| --- | --- | --- |
| `routeTemplate`, `cacheRegion` | Tìm endpoint/region bị ảnh hưởng | Không log toàn URL nếu chứa tokens/PII |
| `cacheTier`: browser/edge/L1/L2 | Phân biệt poisoning ở tầng nào | Browser hits thường không xuất hiện trong edge/origin logs |
| `cacheStatus`: HIT/MISS/REVALIDATED/STALE | Xác định đường đi | Vendor labels khác nhau |
| `keySchemaVersion` và safe key fingerprint | Detect collision/rollout mismatch | Tránh hashed identifier làm metric label high-cardinality |
| `requestScopeClass` và `valueScopeClass` | Xác định cross-tenant/role mismatch | Không log raw user ID, token, full tenant dataset |
| `sourceRevision`/`valueRevision` | Detect version regression/stale | Nguồn phải cấp revision đáng tin |
| `variantFieldsClass` | Biết locale/currency/tier dùng cho selected representation | Chỉ log giá trị non-sensitive/allowlisted |
| `originFetchCount`, `cacheWriteCause` | Correlate entry creation | Cần sampled traces, không đoán mỗi HIT một write |
| `Age`, `freshUntil`/remaining TTL | Phân tích cửa sổ phục vụ | HTTP Age khác business source age |
| `edgePoP`, `podId` | Khoanh vùng local poisoned entry | Không suy một PoP là toàn CDN |
| `eventId`/`invalidationLag` | Kiểm bản đã được purge/revalidated chưa | At-least-once event có duplicates |

**Không** ghi raw `Authorization`, `Cookie`, `Set-Cookie`, signed URLs, credit card data, credentials hoặc full HTML body vào logs. Dùng giá trị test giả và safe fingerprints theo policy bảo mật, thời gian retention có giới hạn.

### 16.2. Các metrics cảnh báo

~~~text
cache_scope_mismatch_total{region,tier}
cache_variant_mismatch_total{routeTemplate,tier}
cache_unexpected_shared_hit_total{routeTemplate}
cache_revision_regression_total{region}
cache_decode_reject_total{schemaVersion,region}
cache_invalidation_lag_seconds{region}
cache_poisoning_suspected_total{pattern,tier}
cache_bypass_due_to_security_total{routeTemplate}
cache_refill_after_purge_total{region}
~~~

Đây là **tên metric gợi ý do ứng dụng tự instrument**, không phải metrics mặc định có sẵn trong Caffeine/Redis/Spring Cache/CDN. Không dùng raw user/tenant/key làm label. Mỗi metric cần định nghĩa false-positive budget, threshold và owner alert.

### 16.3. Điểm đặt invariant guard

Một cache envelope có thể mang:

~~~json
{
  "schemaVersion": 4,
  "scopeFingerprint": "safe-token",
  "projection": "publicProductCard",
  "sourceRevision": 22,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:00:20Z",
  "value": {"productId": "P123", "currency": "VND"}
}
~~~

Trước khi serve một value, kiểm **schema**, **scopeFingerprint**, `freshUntil` và (khi cần) **minimum revision floor**. Nếu mismatch, **không phục vụ body**; emit metric, evict/mark suspect và bounded source reload hoặc error. Một fingerprint chỉ có ích nếu được tạo từ **trusted scope** và phù hợp key builder.

### 16.4. Không biến telemetry thành bề mặt lộ dữ liệu mới

Ghi full cache key có user email, signed token hoặc query cá nhân vào metrics có thể vô tình rò dữ liệu. Áp sampling, structured logging redaction, per-route metadata và giới hạn retention. Khi forensic cần preserve một payload nhạy cảm, dùng kênh incident evidence riêng với kiểm soát truy cập, không thêm body vào application logs chung.

## 17. Incident response runbook: phát hiện, cô lập, sửa gốc và kiểm chứng

Cache poisoning cần được xử lý như **sự cố tính toàn vẹn hoặc bí mật** khi có khả năng cross-user data leak, redirect sai hoặc nội dung độc hại. Mục tiêu không chỉ là làm biến mất một cached object, mà là **ngăn nó được tạo lại**.

### 17.1. Pha 1 — phân loại mức độ và containment

Khi thấy cross-tenant/user data hoặc nội dung không đáng tin được shared-cache tái sử dụng:

1. Xác định **route/region** bị nghi: `/api/me`, `/public/catalog`, `publicProductCards` hay `queryPages`.
2. Nếu rủi ro đang tiếp diễn, **bypass cache route** hoặc disable một cache rule sai theo runbook, ưu tiên bảo vệ người dùng.
3. Không làm production `FLUSHALL`/`FLUSHDB` hoặc purge all khi chưa cần thiết; nó có thể làm toàn bộ nguồn cold miss/stampede.
4. Với private response, bảo đảm origin gửi `private, no-store` và **edge thực sự tôn trọng**, đồng thời kiểm authorization ở request boundary.
5. Áp rate limits/source bulkheads khi bypass để không gây sự cố thứ hai do DB overload.

Không chờ đủ forensic evidence nếu đã có bằng chứng mạnh rằng **dữ liệu người dùng đang bị phát tán sai**. Containment có thể đi trước điều tra sâu; ghi timeline từng thay đổi để vẫn truy vết được.

### 17.2. Pha 2 — ghi nhận bằng chứng tối thiểu, bảo vệ PII

~~~text
Incident ID:
Detected at (UTC + timezone):
Route template / cache region:
Cache tier: browser / CDN PoP / proxy / Caffeine pod / Redis:
First suspected entry creation time:
Last observed affected cache hit time:
Key schema version / safe fingerprint:
Request variant classes:
Response body safe fingerprint / scope marker:
Source revision and canonical source output:
TTL / Age / remaining freshness:
CDN rule/config version:
Event lag and recent deployments:
Evidence storage location with access controls:
~~~

Chỉ lưu **safe fingerprints và dữ liệu test** trong báo cáo thông thường; nếu bắt buộc giữ một bản response có PII làm bằng chứng, dùng secure incident store và giới hạn người truy cập. Không phát tán raw tokens/cookies trong chat hoặc logs.

### 17.3. Pha 3 — xác định nơi đầu tiên output sai

~~~mermaid
flowchart TD
    A["Client nhận response sai"] --> B{"Origin direct baseline đúng?"}
    B -->|Không| O["Kiểm source, rendering, auth, feed, version"]
    B -->|Có| C{"CDN/proxy bypass đúng?"}
    C -->|Không| G["Kiểm gateway transforms/routing"]
    C -->|Có| D{"CDN HIT trả sai?"}
    D -->|Có| E["Kiểm edge key/Vary/PoP/purge"]
    D -->|Không| F{"Spring L1 hit trả sai?"}
    F -->|Có| L["Kiểm Caffeine scope/revision/fanout"]
    F -->|Không| R["Kiểm Redis L2, loader & source consistency"]
~~~

Sơ đồ là **hướng đặt câu hỏi** chứ không phải một quyết định đơn giản tuyệt đối: browser local cache có thể là nơi duy nhất còn poisoned response; response origin direct có thể đi qua nhiều cache upstream khác nhau; một app bug có thể xuất hiện trước hoặc sau CDN. Dùng trace/correlation và test route nội bộ được cấp quyền để xác nhận.

### 17.4. Pha 4 — thu hồi bản sai ở đủ các tầng

| Tầng | Hành động có thể | Cảnh báo |
| --- | --- | --- |
| CDN PoPs | Targeted purge URL/variants/cache tags, disable bad rule | Purge accepted không nhất thiết complete tại mọi PoP |
| Regional cache/origin shield | Purge/tag/version đúng tier | Một tier chưa clear có thể tái nạp edge |
| Reverse proxy | Bypass/cache invalidation theo key | Key normalization có thể khác CDN |
| Redis L2 | `DEL` targeted keys hoặc versioned namespace | Redis failover, replica lag, bulk-delete load |
| Caffeine L1 | Fanout evict / mark L1 untrusted / restart có kiểm soát | Xóa Redis không tự xóa mọi pod |
| Browser HTTP cache | Thu ngắn future max-age, versioned URLs hoặc revalidation client | Không thể chủ động purge mọi browser đã giữ fresh copy |
| Service Worker Cache API | Ứng dụng chủ động invalidate do app quản lý | Không tự xóa vì CDN purge |
| Source/feed | Sửa dữ liệu gốc và renderer/key policy | Nếu nguồn vẫn sai, cache sẽ lại chứa value sai |

**Purge trước khi sửa nguyên nhân** có thể làm response sai xuất hiện lại ngay trên miss kế tiếp. Với sự cố nghiêm trọng, thứ tự thường là **bypass/contain → sửa/disable rule → targeted purge/rollout → verify → bật lại cache có kiểm soát**.

### 17.5. Pha 5 — xác minh không tái nhiễm

Trong môi trường được cấp phép:

1. So **source canonical output** với edge/pod/Redis outputs.
2. Chạy test variants A/B đảo thứ tự, cả fresh/cold cache.
3. Kiểm private endpoints với hai test accounts/tenants.
4. Kiểm pod offline/reconnect và Redis failover.
5. Kiểm từ nhiều PoPs/regions nếu có CDN.
6. Xác minh cache HIT/304/stale paths vẫn đúng sau hot warmup.
7. Quan sát scope mismatch, revised key schemas, origin QPS và error rate sau rollout.

Đừng kết luận “hết poisoning” chỉ vì một lần request sau purge là MISS rồi đúng: sai lệch có thể chỉ xuất hiện **khi key đã ấm hoặc sau request biến thể đặc biệt**.

### 17.6. Pha 6 — đánh giá phạm vi ảnh hưởng và phòng ngừa tái diễn

Đối với security incidents, ước lượng:

- Thời điểm entry sai được tạo đầu tiên và lần cuối được phục vụ.
- Bao nhiêu hits theo PoP/pod/region nếu provider logs còn.
- Loại dữ liệu đã rò/biến đổi và các account scopes có thể bị ảnh hưởng.
- Một request input nào ảnh hưởng output trong khi không được key?
- Vì sao review/test không phát hiện? CDN rule rollout, proxy header trust, SpEL key, schema transition?
- Có cần notify theo chính sách tổ chức/luật áp dụng hay không?

Theo dõi postmortem thành những đầu việc cụ thể: key contract test, route policy, schema gate, alert, change review và drill tái diễn.

## 18. Phòng vệ nhiều tầng: sửa primitive, không chỉ rút TTL

### 18.1. Ma trận nguyên nhân → kiểm soát

| Nguyên nhân chính | Dấu hiệu nhận diện | Phòng vệ ưu tiên | Phép thử xác minh |
| --- | --- | --- | --- |
| Origin dùng unkeyed header | Body khác theo header, edge key giống | Bỏ dependency, `Vary`/custom key đúng, hoặc no-store | Differential A/B khi cache ấm |
| Host/forwarded header không đáng tin | Redirect/canonical link sai host | Strip/rewrite forwarding ở trusted gateway; validate host | Request forwarding values giả ở lab |
| Query key bỏ currency/filter | Biến thể query nhận cùng body | Canonicalize URI/key từ typed spec | VND/USD, duplicate params, filter order |
| Private response bị cache public | Tenant/user marker xuất hiện chéo | `private/no-store`, CDN bypass, auth mỗi request | Two-account integration test |
| Spring `@Cacheable` key thiếu scope | HIT skip permission check method | Trusted scope key + auth outside cache | Tenant/role swap trước và sau warm cache |
| Redis writer khác dùng chung namespace | Value schema/projection sai | ACL, namespace isolation, typed codec | Unauthorized write denied, schema rejected |
| Mutable object trong Caffeine | Request sau thấy field bị mutate | Immutable DTO/copy-on-read | Concurrent mutation regression test |
| Stale-fill sau invalidate | Old revision reappears after commit | Generation/revision floor + guarded publish | Barrier-controlled reader/writer race |
| Negative error cached như NotFound | 404/empty sau source timeout | Typed Result; do not cache unavailable | Fault-injected DB timeout |
| CDN purge chưa tới mọi PoP | Một số vùng vẫn HIT bản cũ | Targeted purge + propagation probes | Multi-PoP freshness validation |

### 18.2. Một security policy cho cacheability theo route

~~~text
/assets/content-hash.*:
    public and immutable nếu URL đúng content hash

/public/catalog:
    shared-cache only if all variants/scope are public,
    correct key/Vary and bounded freshness

/api/me, /api/cart, /api/billing:
    private/no-store; CDN shared-store bypass

/auth/roles or sensitive decisions:
    always enforce current authorization version/source
    according to security contract; no stale cached allow

/lab/public/greeting:
    only test namespace; Vary X-Demo-Locale;
    no real user data
~~~

Đây là **policy pseudocode**, không phải file cấu hình cho mọi CDN. Không tin các mặc định “có Cookie sẽ tự bypass” hoặc “Set-Cookie khiến response không cache được” nếu chưa kiểm sản phẩm và rules cụ thể.

### 18.3. “Vary tất cả headers” không phải phương án an toàn

Một giải pháp phòng vệ tệ là thêm mọi request header vào key. Điều này làm key cardinality tăng vô hạn, gây cache pollution, tăng source QPS và vẫn có thể bỏ sót input khác như authenticated session state, external feature flags hoặc DB row versions.

Đúng hơn là:

1. Liệt kê những inputs thật sự ảnh hưởng **representation**.
2. Loại bỏ những dependencies không nên có từ untrusted input.
3. Chọn canonical key hoặc `Vary` có ý nghĩa và có bounds.
4. Nếu response mang thông tin private, **không shared cache**.
5. Đo key cardinality, memory, hit ratio và correctness sau thay đổi.

### 18.4. TTL ngắn là giảm tác động, không là sửa lỗi

Poisoned value có `max-age=1` vẫn có thể làm sai vô số requests trên endpoint nóng, và bản lưu trong browser/CDN/L1 có thể có TTL khác. **Fix gốc** là bỏ logic phản chiếu input không an toàn, sửa scope/key, chọn cacheability đúng và chỉ publish source-validated values.

### 18.5. Isolation: key prefix chưa đủ nếu Redis vẫn cho mọi service WRITE

Một key prefix như `app:catalog:public:...` giúp tổ chức namespace nhưng **không là ACL**. Nếu mọi service có cùng Redis credentials và WRITE mọi keys, một compromised process có thể sửa cache mà service khác tin. Dùng Redis ACL/secret management, tách workloads/instances khi cần, network access restrictions và kiểm integrity metadata. Đừng hiển thị credentials trong code examples, key names hoặc logs.

### 18.6. Content Security Policy và HTML escaping là lớp riêng

Nếu poisoning chứa HTML không đáng tin, áp context-aware escaping và CSP giúp giảm một số hậu quả client-side. Nhưng CSP không sửa việc CDN phục vụ sai user data; same-origin private data leak vẫn nguy hiểm. **Content validation, authorization, cache key matching và client security** là các lớp bổ sung nhau.

### 18.7. Review CDN/Redis/Spring config như một thay đổi có rủi ro bảo mật

Những thay đổi cần security review/test:

- CDN `cache everything`, query ignore list, `Vary`/Cookie handling, authorization bypass.
- Reverse proxy forwarding trust, path normalization và cache key overrides.
- Spring `@Cacheable`/`@CacheEvict` key expressions, method args, condition/unless.
- CacheManager/serializer changes, key schema migration và Redis ACL.
- New personalization dimensions: price tier, entitlement, feature flags, locale.
- Stale grace, error caching, negative caching và purge scope.

Một change có thể tăng hit rate nhưng mở cross-user leak; **performance A/B test không thay security regression test**.


## 19. Ma trận kiểm thử bảo mật cache: kiểm cả hit, miss, origin và biến thể

Mỗi ca dưới đây phải chạy trên **lab data và cache namespace riêng**, có khả năng reset/clear có kiểm soát. Kết quả không chỉ là HTTP status; cần đối chiếu **body identity, scope, source revision, cache tier/status và hành vi khi đã warm**.

### 19.1. Test A — request header ảnh hưởng output nhưng CDN bỏ key

~~~text
Given:
    /lab/public/greeting thay response theo X-Demo-Locale.
    Source fixed và có Vary đúng.
When:
    Trên test proxy mô phỏng key sai, gửi vi -> en.
Then:
    Test phải phát hiện output en sai khi cache đã warm.
After fix:
    Proxy tuân thủ Vary/key đúng, vi/en trả đúng.
~~~

Quan trọng: để test **không thành công giả**, origin test phải xác nhận A và B khác body trước, rồi mới kiểm shared cache. Không dùng attack payload hay khách hàng thật.

### 19.2. Test B — currency và price tier không thể dùng chung key

~~~text
product P123:
    tenant42/VND/retail -> 100000
    tenant42/USD/retail -> 4
    tenant42/VND/partner -> 90000

Assert:
    cached key/representation của ba request không bị trộn.
    Trả đúng currency và price tier khi cache HIT.
~~~

Nếu value đã cached theo một tier, test request khác **sau** khi entry đã warm. Đo Redis/Caffeine key identities chứ không chỉ response lần đầu.

### 19.3. Test C — tenant/account isolation khi origin có private data

~~~text
Tenant A và Tenant B đều có productId=P123.
A được xem invoice IA, B chỉ được xem IB.

Send A -> B -> A after cache warming.
Assert:
    Không có body/headers private từ A ở response B.
    Authorization chạy mỗi request theo contract.
    CDN không shared-store /api/me hoặc /invoices.
~~~

Đây là security-critical. Khi test fail, không dùng stale grace để “sửa” output; phải dừng/bypass cache route và điều tra key/authorization.

### 19.4. Test D — duplicate query parameter/normalization

~~~text
Requests khác nhau bởi:
    duplicate currency parameter order,
    case/Unicode normalization,
    default values, filter set order.

Assert:
    Invalid duplicate requests bị reject theo input policy,
    hoặc origin/cache thống nhất interpretation.
    Logical requests khác output không có cùng cache identity.
~~~

Kiểm ở cả app parser, CDN cache-key normalization và typed application key builder. Một layer tự sort query còn layer khác chọn “first wins” có thể phá invariant.

### 19.5. Test E — forwarded header không được client điều khiển

~~~text
Given:
    Lab gateway configured canonical host lab.example.invalid.
When:
    Client gửi một forwarded-host value giả ở lab.
Then:
    Gateway strip/replace theo trusted policy.
    Origin generated canonical URLs/redirects luôn thuộc allowlist.
    Response không lưu dưới shared key với host ngoài ý muốn.
~~~

Không kiểm bằng cách tạo password reset links thật. Chỉ assert hostname giả và response marker an toàn trong test environment.

### 19.6. Test F — `Vary` and CORS

~~~text
Given:
    Public demo returns Access-Control-Allow-Origin
    cho hai allowed origin test values.
When:
    Warm origin A rồi gửi request origin B.
Then:
    HTTP cache không trả header variant của A như B.
    CDN custom key/rules giữ matching semantics đúng.
~~~

Đồng thời kiểm body **không chứa private data**; `Vary` đúng không tự làm response cá nhân hóa thành public.

### 19.7. Test G — negative-result cache không lưu source timeout

~~~text
T0 Source tìm P999 trả timeout/UNAVAILABLE.
T1 Cache adapter phải báo UNAVAILABLE hoặc safe fallback.
T2 Source hồi phục và trả FOUND(P999).

Assert:
    Không có cached NOT_FOUND được tạo từ timeout.
    Request T2 thấy source data theo freshness contract.
~~~

Thử thêm một `404` HTTP/error page ở test CDN: rule không được giữ một error response vượt negative TTL đã được xác định.

### 19.8. Test H — mutable value contamination trong Caffeine

~~~text
1. Cache PublicProductCard immutable cho P123.
2. Request A muốn decorate response với trường riêng của user.
3. Assert decoration tạo một response DTO riêng,
   không mutate object đang nằm trong Caffeine.
4. Request B không thấy personalization của A.
~~~

Nếu application lưu mutable Map/List, test snapshot copy và isolation bằng concurrency barrier thay vì dựa vào timing ngẫu nhiên.

### 19.9. Test I — Redis serializer/schema mismatch

~~~text
Pod A ghi schemaVersion=3 vào namespace v3.
Pod B chỉ hỗ trợ schemaVersion=4.
When B đọc entry v3 ngoài expected schema:
    Reject/evict/bounded source reload theo policy.
    Không dùng default/missing scope fields.
    Không diễn giải decode error thành NotFound.
~~~

Đây là một bài kiểm tra quan trọng khi rolling deploy nhiều phiên bản Spring app dùng chung Redis.

### 19.10. Test J — race giữa read, invalidate và put

~~~text
T0 Loader A đọc source revision20, pause trước cache.put.
T1 Writer commit revision21 và event invalidate đã xử lý.
T2 Loader A tiếp tục put revision20.

Assert:
    Guard version/generation từ chối stale fill hoặc
    reader không dùng key version cũ.
~~~

Dùng latch/barrier xác định thứ tự. Nếu cache lại chứa bản cũ, không nhất thiết là attacker poisoning, nhưng nó **tái tạo cùng hiệu ứng contaminated shared entry** và cần xử lý theo consistency policy.

### 19.11. Test K — Redis L2 bị purge nhưng Caffeine L1 còn bản cũ

~~~text
Pod A và B đã có entry cùng key K.
Redis DEL K, event invalidation được phát.
Pod B offline, không nhận event.

Assert:
    B reconnect phải clear/revalidate/mark L1 untrusted
    trước khi phục vụ request đòi version mới.
    Không giả định Redis DEL tự xóa local cache.
~~~

Kiểm TTL/absolute deadline và public vs sensitive endpoint behavior.

### 19.12. Test L — CDN purge, PoP propagation và stale grace

~~~text
PoP A/B của test CDN có một response giả phiên bản cũ.
Invoke targeted purge URL/cache tag.
Check:
    Accepted status vs propagation completion.
    Cả hai PoPs không còn phục vụ poisoned version
    sau thời điểm hợp đồng bảo đảm.
    Stale-if-error không bất ngờ phục vụ bản suspect.
~~~

Đặt route test không có PII. Kiểm browser local cache riêng: purge edge có thể **không** xóa response fresh ở browser.

### 19.13. Test M — request coalescing sau khi cô lập cache

~~~text
Disable shared cache for one risky public route in lab.
Simulate 100 concurrent requests; origin slow.
Assert:
    Source loader concurrency bị giới hạn,
    retry budget không khuếch đại thành hundreds of DB calls,
    user nhận safe response/error theo contract.
~~~

Containment đúng về bảo mật nhưng thiếu bulkhead có thể gây **availability incident**; kiểm cả source QPS và p99.

### 19.14. Test N — cross-tier freshness và source revision

~~~text
T0 Redis L2 nhận snapshot revision20, freshUntil=T0+20s.
T+18s Pod C nạp vào Caffeine expireAfterWrite=30s.
T+22s Pod C nhận request.

Assert:
    Không trả revision20 như fresh sau hard freshUntil.
    Source revision floor/scope validation được áp dụng.
~~~

Kiểm cả trường hợp Redis failover làm value regression và một header `ETag` được tính từ origin snapshot cũ.

### 19.15. Test O — cached redirect và response status

~~~text
Lab origin trả redirect tới canonical allowlisted host.
Send requests với forwarding metadata test bất thường.
Warm proxy cache, sau đó gửi request sạch.

Assert:
    Không có cached Location ngoài allowlist.
    404/5xx không bị cache dài ngoài configured policy.
~~~

Test này tập trung vào **response headers/status**, không chỉ body JSON.

### 19.16. Test P — confirmed poisoning khác false positive

~~~text
Scenario 1: DB update revision21->22, cache trả v21 trong TTL.
    Expected classification: bounded staleness nếu contract cho phép.

Scenario 2: source không đổi; A/B output khác theo locale;
            CDN key trộn hai variants sau A warms.
    Expected classification: cache poisoning/variant mixing.

Scenario 3: 1 triệu one-off query keys, contents đều đúng.
    Expected classification: cache pollution/high cardinality.

Scenario 4: shared-cache trả tenant A body cho tenant B.
    Expected classification: severe cache isolation/security incident.
~~~

Một bộ test nhận diện tốt phải phân loại đúng **nguyên nhân và mức độ**, không coi mọi stale response là một cuộc tấn công.

## 20. Bài thực hành tổng hợp: phân tích poisoning trên catalog và API nhiều tenant

### 20.1. Bối cảnh lab

Nhóm vận hành một website thử nghiệm:

- Origin: 8 Spring Boot pods, PostgreSQL là source of truth.
- Caffeine L1 per pod, Redis L2 dùng chung.
- Một shared reverse proxy/CDN **test zone** phía trước các route công khai.
- `/lab/public/greeting` trả locale demo theo `X-Demo-Locale`.
- `/public/products/{id}` trả ProductCard theo tenant/locale/currency đã xác thực.
- `/api/me` và `/api/invoices/{id}` là private/authenticated.
- Search kết quả có query filters, sort và pagination.
- Product descriptions có thể thay đổi; changes phát domain events/outbox.

Không dùng real accounts, production endpoints hoặc body PII; mọi markers đều là giá trị giả như `tenant42`, `tenant99`, `P123`.

### Nhiệm vụ A — lập danh sách input ảnh hưởng representation

Điền bảng:

| Route | Những input thay output | Cache key/matching cần có | Shared-cache được phép? |
| --- | --- | --- | --- |
| `/lab/public/greeting` | Locale demo header | Header variation được `Vary` xử lý đúng | Có trong lab khi đúng key |
| `/public/products/P123` | Tenant, locale, currency, schema | Canonical URI/allowed variants | Chỉ khi output thực sự public cùng scope |
| `/public/search` | Tenant, filters, sort, page/cursor, search-index generation | Canonical query descriptor | Có điều kiện, freshness giới hạn |
| `/api/me` | Authenticated user/session | Không shared-store | Không |
| `/api/invoices/{id}` | Tenant, caller permissions, invoice ID | Authorization mỗi request | Không shared-store mặc định |
| `/assets/app.hash.js` | URL content hash/version | Immutable URL | Có nếu bytes không đổi tại URL |

Tự bổ sung price tier, feature flags hoặc visibility nếu chúng ảnh hưởng body. Không gộp tất cả vào một chuỗi key tùy tiện mà không có validation/canonicalization.

### Nhiệm vụ B — dựng một lỗi lab có thể quan sát nhưng không gây hại

Dùng local fake shared-cache adapter **chỉ trong unit test**, với quy tắc sai:

~~~text
K(request) = method + path
R(request) = greeting localized from X-Demo-Locale

warm(vi) -> read(en)
~~~

Yêu cầu:

1. Chứng minh origin trả `vi != en`.
2. Chứng minh cache key của hai requests giống nhau trong fake adapter.
3. Chứng minh sau `warm(vi)`, `read(en)` nhận sai.
4. Sửa fake cache để phân biệt locale hoặc honor `Vary`.
5. Chạy lại cả hai thứ tự `vi→en` và `en→vi`, không còn sai.

Không triển khai adapter sai lên shared proxy production. Bài tập nhằm chứng minh **key/output invariant**.

### Nhiệm vụ C — audit Spring Cache key và authorization

Kiểm method giả định:

~~~java
@Cacheable(cacheNames = "invoice", key = "#invoiceId")
public InvoiceDto readInvoice(String tenant, String invoiceId,
                              Authentication caller) {
    authorization.requireRead(caller, tenant, invoiceId);
    return repository.readInvoice(tenant, invoiceId);
}
~~~

Trả lời:

- Vì sao authorization nằm trong method có thể không chạy khi cache hit?
- Vì sao `invoiceId` không chắc là identity đầy đủ?
- Thêm tenant vào key liệu đã đủ nếu role bị revoke không?
- Khi nào bỏ shared caching và kiểm current policy là lựa chọn hợp lý?
- Cần test hai tenants, hai roles và một revoke event theo thứ tự nào?

Đề xuất refactor thành **authorized entry facade + cached public projection** cho dữ liệu an toàn, còn invoice private theo source/auth policy phù hợp.

### Nhiệm vụ D — điều tra một triệu chứng giả lập

~~~text
Incident: users locale=en thấy greeting "Xin chào".
Facts:
    origin direct en -> "Hello"
    CDN HIT en -> "Xin chào"
    CDN MISS vi -> "Xin chào"
    response Vary header bị edge rule loại bỏ
    1 PoP bị ảnh hưởng, các PoP khác chưa thấy
~~~

Viết:

1. **Hypothesis chính:** variant selection/cache-key mismatch.
2. Bằng chứng cần bổ sung: edge rule version, cache-key components, Age, initial cache fill, request logs test.
3. Cách containment: bypass test route hoặc sửa edge rule trước targeted purge.
4. Cách chứng minh fix: A/B đảo thứ tự, origin vs edge, nhiều PoPs.
5. Các giả thuyết đối chứng: browser local cache, source rollout, replica lag, feature flag.

Đây là tình huống **giả định**. Khi lập incident thật, không gán trách nhiệm attacker nếu chưa có bằng chứng request cố ý.

### Nhiệm vụ E — kiểm cross-tenant secrecy

Hai test tenants cùng có `productId=P123` nhưng khác giá/visibility:

~~~text
Tenant42: publicPrice=100000 VND, visible=true
Tenant99: publicPrice=150000 VND, visible=false
~~~

Yêu cầu test:

- Scope derive từ trusted principal, không từ header tùy ý.
- Tenant42 request trước rồi Tenant99 request sau trên warm cache.
- Không trả body/price/visibility của Tenant42 cho Tenant99.
- Redis key/entry scope fingerprint không trộn.
- Caffeine L1 của pod khác cũng thực thi boundary.
- Authorization đối với hidden product được kiểm theo current policy.

Nếu test phát hiện cross-tenant response, đây là **blocker release** cần xử lý trước bất kỳ tối ưu hit rate nào.

### Nhiệm vụ F — phân biệt stale do invalidation với poisoning do key

Hai timeline:

~~~text
Timeline A:
  T0 DB revision20, cached product revision20.
  T1 Writer COMMIT revision21.
  T2 Event chưa đến, response revision20 còn trong TTL.
  -> Investigate staleness and freshness contract.

Timeline B:
  T0 Tenant42 và Tenant99 có dữ liệu khác.
  T1 Tenant42 warms shared key "product:P123".
  T2 Tenant99 nhận Tenant42 body khi HIT.
  -> Investigate poisoning/key-scope and security incident.
~~~

Hãy mô tả mỗi timeline theo **source, cache key, phiên bản, chủ sở hữu event, thời gian và security consequence**. Đừng dùng một cơ chế “TTL thấp hơn” làm câu trả lời duy nhất cho B.

### Nhiệm vụ G — thử xử lý sự cố không tạo nguồn overload

Trong test environment:

~~~text
1. Mark route/region suspect, bypass targeted cache.
2. Inject 100 simultaneous requests to simulate post-purge misses.
3. Enforce bounded source concurrency/single-flight.
4. Fix key/schema or invalidation source.
5. Purge affected key variants at L1/L2/edge in controlled scope.
6. Re-enable cache with canary tests.
7. Observe cache hit/miss, source QPS, p99, scope mismatches.
~~~

Mục tiêu: **chặn phát tán response sai** mà không gây stampede làm database hỏng theo.

### Nhiệm vụ H — viết Security ADR/incident playbook

Một bản tóm tắt có thể dùng để review:

~~~text
Assets:
  Confidentiality, response integrity, availability,
  tenant isolation, source-of-truth revision.

Trust boundaries:
  Client -> CDN/proxy -> controller -> L1 -> L2 -> source.

Cache identity:
  Canonical route/key dimensions, Vary, scope fingerprint,
  schema version, permission and public/private separation.

Poisoning signals:
  Cross-variant body reuse, wrong Location/CORS headers,
  source-vs-cache mismatch, wrong tenant, stale negative entries.

Containment:
  Safe bypass, targeted purge, L1 fanout, source protection,
  secure evidence retention.

Corrective actions:
  Reject untrusted forwarded metadata,
  fix key/serialization/authorization and source validation.

Validation:
  Differential A/B, two-tenant warm cache tests,
  multi-PoP/pod tests, race/failover and stale-grace tests.

Remaining risk:
  Browser caches, missed events, CDN propagation,
  source lag and conditional revalidation limitations.
~~~

**Kết quả mong đợi:** một bản báo cáo chỉ ra **primitive bị sai, bằng chứng, tác động, fix gốc, phạm vi purge và phép thử ngăn tái diễn**. Không chấp nhận báo cáo chỉ có “đã flush Redis, hiện người dùng thấy đúng”.

## 21. Checklist nhận diện và câu hỏi tự kiểm tra

### 21.1. Checklist audit caching security trước khi triển khai

| Câu hỏi | Bằng chứng tối thiểu |
| --- | --- |
| **Origin representation** có phụ thuộc input nào? | Typed request/response contract, output variant tests |
| **HTTP key** có chứa method, canonical URI và đúng variations? | CDN/reverse proxy rule, normalized key test |
| **Vary** có đúng với headers ảnh hưởng output? | Response headers qua origin và edge test |
| Có dùng **Host/Forwarded** từ client tạo response? | Trusted gateway config, allowlist host tests |
| Query normalization có nhất quán? | Duplicate/order/default/percent-encoding tests |
| Private/auth API có bị shared cache không? | `private/no-store` và CDN bypass verification |
| Authz có chạy **trước** cache hit? | Two-account warm-hit test và explicit policy boundary |
| Spring Cache key có đủ tenant/scope/locale/currency/role? | Key unit test và controlled cache inspection |
| Redis namespaces/ACL có tránh writes không được phép? | ACL permission test, isolated credentials |
| Cache DTO có immutable và đúng projection? | Mutation/serialization schema tests |
| Negative cache có phân biệt NOT_FOUND và UNAVAILABLE? | DB timeout + create event tests |
| L1/L2 có **freshUntil** và revision/scope guard? | TTL reset, stale-fill, failover tests |
| Invalidation có tới mọi pods/PoPs? | Offline subscriber, multi-region purge probes |
| Có cách cô lập/purge mà không flood DB? | Targeted bypass, load limits và fault drills |
| Có telemetry đủ phân biệt poisoning và staleness? | Key schema, scope mismatch, Age, source revision |
| Bằng chứng forensic có bảo vệ PII? | Redacted logs, incident store, retention policy |

### 21.2. Những nhầm lẫn cần tránh

1. **“Cache hit cao nghĩa response an toàn.”** Không; một poisoned entry có thể tạo hit rate rất cao.
2. **“Cache poisoning chỉ có ở CDN.”** Không; Spring Cache, Redis, Caffeine và mutable objects đều có thể bị contamination.
3. **“Vary luôn được mọi CDN custom rule tuân thủ.”** Không tự giả định; phải test provider thực.
4. **“Thêm mọi headers vào key là an toàn tuyệt đối.”** Không; làm nổ cardinality mà vẫn thiếu permission/source state.
5. **“Có Set-Cookie thì response chắc chắn không bị shared cache.”** Không phải bảo đảm chung.
6. **“Cache-Control: private mã hóa dữ liệu.”** Sai; chỉ quy định phạm vi shared-cache lưu theo HTTP.
7. **“Một Redis key có tenant prefix nghĩa chỉ tenant đó có thể ghi.”** Không; key prefix không thay ACL.
8. **“TTL 1 giây sửa được cross-tenant leak.”** Sai; sửa key/authorization/projection mới là gốc.
9. **“Purging Redis xóa luôn Caffeine và browser.”** Sai; các tầng có invalidation/TTL riêng.
10. **“ETag/304 chứng minh cached body không bị đầu độc.”** Sai; validator không chứng minh origin/content trust.
11. **“Redis timeout là NOT_FOUND.”** Sai; không thể ghi negative cache từ failure.
12. **“Mọi stale response đều là tấn công poisoning.”** Sai; cần phân biệt normal eventual consistency.
13. **“Không còn poisoned key sau eviction nghĩa chưa từng có sự cố.”** Sai; evidence có thể nằm trong edge logs/sampled traces.
14. **“Authorization bên trong @Cacheable method sẽ luôn chạy.”** Sai trên cache hit vì method body có thể bị bỏ qua.
15. **“Bỏ cache là đủ để hết sự cố.”** Không nếu source/renderer vẫn sinh content sai hoặc bypass gây overload.
16. **“Cache deception, pollution và poisoning là một.”** Khác nguyên nhân dù có thể cùng gây tác động.

### 21.3. Câu hỏi tự kiểm tra

1. Định nghĩa cache poisoning bằng **entry creation và cross-request reuse** như thế nào?
2. Hai điều kiện nào khiến unkeyed request input tạo ra một poisoning primitive?
3. `K(q1)=K(q2)` phải kéo theo invariant gì về scope, output và freshness?
4. Cache poisoning khác normal staleness và cache pollution ra sao?
5. Phân biệt cache deception với shared-cache key mismatch như thế nào?
6. Vì sao `Host` và `X-Forwarded-Host` cần trust boundary?
7. Khi origin trả variants theo `Accept-Language`, `Vary` giúp gì và giới hạn nào?
8. CDN bỏ query currency để tăng hit rate có thể gây hậu quả gì?
9. Vì sao duplicate query parameters là nguồn normalization mismatch?
10. Khi cache method có `@Cacheable`, đặt authorization trong method body có rủi ro gì?
11. Key có tenant/currency chưa đủ trong trường hợp permission revoke nào?
12. Vì sao Caffeine L1 có thể tiếp tục phục vụ poisoned entry sau Redis DEL?
13. HTTP `Age` và cache source revision giúp phân biệt những loại sai lệch nào?
14. Khi nào `304` vẫn có thể duy trì một cached body bị nghi sai?
15. Tại sao Redis ACL và serialization schema validation cùng quan trọng?
16. Mutation trực tiếp cached Map/DTO có thể khiến requests khác nhận sai dữ liệu ra sao?
17. Muốn chứng minh poisoning, vì sao cần baseline origin và A/B tests trên cache ấm?
18. Vì sao một PoP đúng chưa chứng minh mọi PoPs đã được purge?
19. Khi phát hiện cross-user body leak, cần containment theo thứ tự ưu tiên nào?
20. Những metrics nào nên instrument mà không log raw tokens/PII?
21. Poisoned 404 do timeout khác negative caching hợp lệ thế nào?
22. Làm sao kiểm một bản cached sai không tái xuất hiện sau fix/purge và Redis failover?

### 21.4. Kết luận

**Nhận diện cache poisoning** bắt đầu bằng việc tìm một sự không khớp: **input không đáng tin ảnh hưởng representation nhưng cache vẫn dùng lại giá trị đó cho những yêu cầu không tương đương**. Ở HTTP/CDN, cần phân tích `Vary`, URL/query/header normalization, forwarding trust và public/private rules. Ở Spring Cache, Caffeine và Redis, phải kiểm canonical key, tenant/role scope, thứ tự authorization, schema/value integrity và invalidation giữa các pods.

Trong module **DATA_CACHING**, cache key đúng giúp bảo vệ tính tương đương của dữ liệu; TTL/eviction giới hạn vòng đời và dung lượng nhưng **không chữa sai key**; event invalidation, versioning và fallback bảo vệ dữ liệu trước thay đổi và sự cố; observability và fault tests chứng minh một response chỉ được tái sử dụng khi an toàn. Khi một bản cache bị nghi sai, hãy **cô lập phạm vi, thu bằng chứng an toàn, sửa nguyên nhân, purge đúng tầng và kiểm chứng lại trên cache ấm**. Chỉ khi đó mục tiêu giảm độ trễ và tải nguồn mới đi cùng **tính đúng đắn, độ mới, dung lượng và bảo mật dữ liệu**.
