# Điều kiện phù hợp để lưu phản hồi và rủi ro lưu dữ liệu cá nhân

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể lưu bản sao response từ backend vào một vùng cache dùng chung để phục vụ những request tương tự ở lần sau. Khi cache hit, Nginx có thể trả response mà không cần gọi ứng dụng, giúp giảm độ trễ, giảm tải backend và tận dụng hiệu quả tài nguyên mạng.

Tuy nhiên, một response chỉ nên được lưu khi có thể dùng lại an toàn cho request khác. Nội dung trang chủ công khai, file JavaScript có tên kèm hash hoặc danh mục sản phẩm công khai thường phù hợp hơn dữ liệu tài khoản, lịch sử đơn hàng, kết quả tìm kiếm riêng tư hoặc response phụ thuộc cookie/token.

Rủi ro lớn nhất của shared cache là **trả dữ liệu của người này cho người khác**. Nếu backend tạo response theo user, tenant, quyền truy cập hoặc session nhưng cache key không phân biệt các ngữ cảnh đó, Nginx có thể lưu response của request đầu tiên rồi trả lại cho request tiếp theo. Việc response được phục vụ nhanh và có HTTP 200 không chứng minh dữ liệu đã được phân phối đúng người.

Bài học này giúp bạn quyết định điều kiện lưu response, thiết kế cache key, kiểm soát request có cookie/Authorization, tôn trọng chỉ thị cache từ backend và bảo vệ dữ liệu cá nhân. Nội dung gắn với Nginx reverse proxy, upstream, virtual host, static content, TLS/HTTPS, logging và chẩn đoán backend.

Sau bài này, bạn có thể:

- Phân biệt browser cache, shared proxy cache và cache nghiệp vụ của ứng dụng.
- Đánh giá response theo method, status, freshness, header và tính cá nhân hóa.
- Giải thích vai trò của `proxy_cache_path`, `proxy_cache`, `proxy_cache_key` và `proxy_cache_valid`.
- Thiết kế cache key có phân tách scheme, host, URI, query string và các biến thể representation cần thiết.
- Phân biệt `proxy_cache_bypass` với `proxy_no_cache` và cấu hình cả hai cho request nhạy cảm.
- Xử lý Cookie, Authorization, `Set-Cookie`, `Vary`, `Cache-Control` và `X-Accel-Expires`.
- Nhận diện cache leakage, cache poisoning, stale personal data và rủi ro đa tenant.
- Dùng cache lock, revalidation và stale serving cho nội dung công khai.
- Quan sát `$upstream_cache_status` và đối chiếu access log với backend.
- Xây dựng lab Nginx có public cache và private route để kiểm tra MISS, HIT, BYPASS và chính sách không lưu dữ liệu cá nhân.

## 1. Cache ở đâu trong luồng reverse proxy?

Khi Nginx nhận request, nó có thể phục vụ file tĩnh, gọi backend hoặc lấy response từ proxy cache. Với shared proxy cache, Nginx lưu response nhận được từ upstream trên storage được cấu hình và dùng metadata trong shared memory để tìm các cache entries.

```mermaid
flowchart TD
    A["Client gửi request"] --> B["Nginx chọn virtual host và location"]
    B --> C{"Có được phép đọc cache?"}
    C -->|Có| D{"Cache entry còn hợp lệ?"}
    D -->|HIT| E["Trả response đã lưu"]
    D -->|MISS / EXPIRED| F["Gửi request tới upstream"]
    C -->|BYPASS| F
    F --> G["Nhận response từ backend"]
    G --> H{"Response có đủ điều kiện lưu?"}
    H -->|Có| I["Ghi response vào cache"]
    H -->|Không| J["Không lưu response"]
    I --> K["Trả response cho client"]
    J --> K
    E --> L["Kết thúc"]
    K --> L
```

Có hai quyết định độc lập:

1. **Cache lookup:** request hiện tại có được phép đọc một response đã lưu hay phải gọi upstream?
2. **Cache storage:** response mới có được phép ghi vào cache hay không?

Nginx cung cấp hai directive tương ứng là `proxy_cache_bypass` và `proxy_no_cache`. Với request mang danh tính hoặc session, thường cần kiểm soát cả hai chiều.

### 1.1. Browser cache và shared proxy cache

| Loại cache | Nơi lưu | Ai có thể dùng lại? | Cơ chế thường gặp |
|---|---|---|---|
| Browser/private cache | Trình duyệt hoặc thiết bị của một người dùng | Chủ yếu cùng người dùng/thiết bị | `Cache-Control: private`, `max-age` |
| Shared proxy cache | Nginx/CDN/reverse proxy | Nhiều client cùng dùng một cache | `proxy_cache`, shared cache policy |
| Application cache | Redis, Memcached hoặc cache trong ứng dụng | Tùy key và logic nghiệp vụ | Cache key do ứng dụng thiết kế |

Một response phù hợp với browser cache chưa chắc phù hợp với shared cache. Ví dụ, trang tài khoản có thể được cache riêng trên thiết bị người dùng theo policy phù hợp, nhưng không nên được lưu trong cache Nginx dùng chung cho nhiều người.

### 1.2. Cache hit và cache miss

- **HIT:** Nginx tìm thấy cache entry phù hợp và có thể dùng response đã lưu.
- **MISS:** Không có entry phù hợp; Nginx gọi upstream.
- **EXPIRED:** Có entry nhưng đã hết thời gian freshness; Nginx cần lấy/revalidate response mới.
- **BYPASS:** Request được cấu hình bỏ qua cache lookup.
- **STALE:** Nginx dùng response cũ theo chính sách stale đã cho phép.
- **UPDATING:** Có thể đang phục vụ bản cũ trong khi một request cập nhật cache.
- **REVALIDATED:** Cache entry cũ đã được xác nhận còn hợp lệ qua conditional request.

Tên trạng thái cụ thể cần đối chiếu với biến `$upstream_cache_status` và phiên bản Nginx. Không suy ra dữ liệu an toàn chỉ từ một trạng thái HIT.

### 1.3. Cache giảm công việc lặp lại, không sửa logic backend

Nếu backend trả dữ liệu sai cho user A, cache có thể lưu và phân phối lỗi đó nhanh hơn. Cache không thay thế authorization, kiểm tra tenant hoặc validation trong ứng dụng. Các kiểm soát này phải đúng trước khi response được coi là nội dung công khai có thể chia sẻ.

## 2. Điều kiện để một response phù hợp với shared cache

Trước khi bật cache, hãy trả lời: **nếu request tương tự đến từ một client khác, response này có còn đúng và được phép chia sẻ không?**

Một response thường phù hợp khi:

- Nội dung không chứa thông tin cá nhân hoặc dữ liệu theo phiên.
- Kết quả giống nhau đối với mọi client thuộc cùng cache key và cùng biến thể representation.
- Backend/ứng dụng cho phép lưu và tái sử dụng response.
- Method và status phù hợp với policy cache.
- Freshness được xác định rõ bằng response headers hoặc cấu hình Nginx.
- Cache key chứa mọi chiều dữ liệu có thể làm response khác nhau.
- Thời gian lưu phù hợp với mức độ thay đổi và hậu quả khi dữ liệu cũ được trả lại.

### 2.1. Bảng đánh giá theo loại nội dung

| Nội dung | Shared cache? | Điều kiện/ghi chú |
|---|---|---|
| CSS/JS có content hash | Thường phù hợp | URL thay đổi khi nội dung thay đổi; có thể dùng TTL dài |
| Ảnh/logo công khai | Thường phù hợp | Không phụ thuộc user/session |
| Trang giới thiệu công khai | Có thể phù hợp | Kiểm soát ngôn ngữ, hostname và campaign nếu làm thay đổi nội dung |
| Danh mục sản phẩm công khai | Có thể phù hợp | TTL theo độ mới dữ liệu; cache key đủ biến thể |
| Giá riêng theo khách hàng | Không nên dùng cache chung mặc định | Phụ thuộc tenant, hợp đồng hoặc quyền |
| Trang hồ sơ tài khoản | Không | Dữ liệu cá nhân/session |
| Lịch sử đơn hàng | Không | Gắn với danh tính và quyền truy cập |
| API trả thông tin thanh toán | Không | Dữ liệu nhạy cảm và trạng thái thay đổi |
| Search results công khai | Có thể, có điều kiện | Query, locale, filter và quyền phải nằm trong policy/key |
| Response chứa token hoặc secret | Không | Không lưu trong shared cache |
| Health check nội bộ | Thường không cần | Có thể trả trực tiếp, tránh cache trạng thái cũ |
| Response lỗi tạm thời | Chỉ khi có policy rõ | Cache 404 có thể hợp lý trong vài trường hợp; không cache lỗi nhạy cảm tùy tiện |

### 2.2. Phân biệt nội dung công khai và nội dung cá nhân hóa

Một endpoint có thể trông giống nhau nhưng response thay đổi theo người gọi.

Ví dụ:

- `GET /products/42` trả tên và mô tả công khai: có thể cache nếu mọi người đều thấy cùng dữ liệu.
- Cùng endpoint trả thêm giá riêng theo membership: response không còn đồng nhất.
- `GET /account` trả profile theo cookie session: không được dùng chung cache.
- `GET /orders` trả lịch sử theo Authorization token: không được dùng chung cache.

Không quyết định cacheability chỉ dựa trên HTTP method hoặc URI. Phải hiểu response được tạo từ dữ liệu nào và danh tính nào.

### 2.3. Đánh giá theo thời gian freshness

Một trang công khai thay đổi mỗi ngày có thể chấp nhận TTL 5 phút hoặc 15 phút tùy yêu cầu. Một file JS được build với content hash có thể cache nhiều tháng vì URL mới được tạo khi nội dung đổi.

Freshness cần cân bằng:

- Độ mới dữ liệu cần thiết.
- Tần suất backend thay đổi response.
- Tác động của dữ liệu cũ tới người dùng.
- Khả năng invalidation/versioning.
- Tải backend khi cache hết hạn.
- Rủi ro khi phục vụ stale trong lúc backend lỗi.

Không đặt TTL dài chỉ vì muốn tăng HIT ratio. HIT ratio cao trên dữ liệu sai hoặc nhạy cảm là một kết quả xấu.

## 3. Method, status và header quyết định khả năng cache

Nginx proxy cache có các điều kiện mặc định và directive cho phép điều chỉnh. Cần xem request method, response status và các header điều khiển cache cùng nhau.

### 3.1. HTTP methods

Mặc định, proxy cache xử lý các method GET và HEAD. Có thể cấu hình rõ:

```nginx
proxy_cache_methods GET HEAD;
```

POST, PUT, PATCH và DELETE thường làm thay đổi trạng thái hoặc phụ thuộc body/auth; không nên thêm vào cache methods nếu chưa có thiết kế idempotency và cache semantics cụ thể.

Với HEAD, Nginx mặc định có thể chuyển HEAD thành GET để dùng cùng cache entry thông qua `proxy_cache_convert_head`. Nếu tắt chuyển đổi, cần xem xét cache key và method để tránh dùng nhầm representation.

### 3.2. Response status

Nginx có thể đặt freshness theo status:

```nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 1m;
```

Ví dụ trên lưu response 200/301/302 trong 10 phút và 404 trong 1 phút nếu các điều kiện cache khác cho phép. Chỉ cache 404 khi nội dung public và việc một tài nguyên vừa được tạo nhưng còn bị cache 404 là chấp nhận được.

Không mặc định cache mọi lỗi 500/502/503/504. Nếu cần stale-on-error, đó là một policy riêng, không phải quyết định cache tất cả response lỗi.

### 3.3. Response headers điều khiển cache

Nginx xem xét các response headers như:

- `X-Accel-Expires`: chỉ thị thời gian cache dành cho Nginx.
- `Cache-Control`: policy cache theo HTTP.
- `Expires`: thời điểm hết hạn.
- `Set-Cookie`: response có cookie thường không được cache theo mặc định.
- `Vary`: chỉ ra request headers có thể làm representation khác nhau.

Response headers từ upstream có thể quyết định freshness và khả năng cache. Không nên bỏ qua các header này để ép cache response khi chưa hiểu lý do backend đặt chúng.

### 3.4. Cache-Control: public, private, no-store và no-cache

| Directive | Ý nghĩa HTTP | Cách dùng an toàn |
|---|---|---|
| `public` | Cho phép shared cache lưu response trong những điều kiện phù hợp | Chỉ dùng cho nội dung thực sự có thể chia sẻ |
| `private` | Response dành cho một người dùng; shared cache không nên lưu như response chung | Dùng cho response gắn với user |
| `no-store` | Cache không được lưu response | Dùng cho dữ liệu nhạy cảm hoặc response không được lưu |
| `no-cache` | Có thể lưu nhưng phải xác thực lại trước khi dùng lại theo semantics HTTP | Dùng khi không được tái sử dụng bản cũ mà chưa revalidate |
| `max-age=N` | Freshness lifetime trong cache theo giây | Đặt TTL phù hợp độ mới |
| `s-maxage=N` | Freshness lifetime dành cho shared cache | Phân biệt policy proxy/CDN với private cache |
| `must-revalidate` | Khi stale, phải revalidate trước khi dùng lại theo policy | Hữu ích khi không được dùng stale tùy tiện |

Theo HTTP caching semantics, `no-cache` không đồng nghĩa `no-store`: no-cache cho phép lưu nhưng yêu cầu xác thực lại trước khi reuse; no-store cấm lưu. Nginx có xử lý các chỉ thị cache upstream theo module/version; hãy giữ mặc định tôn trọng response headers và kiểm tra behavior thực tế. Không dùng `proxy_ignore_headers` để vô hiệu hóa `Cache-Control`, `Expires`, `Set-Cookie` hoặc `Vary` chỉ nhằm tăng cache hit.

### 3.5. Set-Cookie và Vary

Nginx mặc định không cache response upstream có header `Set-Cookie`. Response có `Vary: *` cũng không được cache. Với các giá trị Vary khác, Nginx có thể dùng các request header tương ứng để phân biệt biến thể.

Ví dụ:

```http
Cache-Control: public, max-age=300
Vary: Accept-Encoding
```

Response gzip và response không nén có thể là các representation khác nhau. `Vary` cho cache biết header nào ảnh hưởng đến representation. Không xóa `Vary` chỉ để tăng HIT ratio; điều đó có thể khiến client nhận sai định dạng.

### 3.6. X-Accel-Expires

Backend có thể gửi:

```http
X-Accel-Expires: 60
```

Nginx hiểu đây là chỉ thị thời gian cache 60 giây. Giá trị `0` có thể tắt cache cho response đó. Header này hữu ích khi ứng dụng biết dữ liệu nào có thể cache và trong bao lâu.

Chỉ backend đáng tin cậy mới nên kiểm soát header nội bộ này. Không cho phép client tự gửi header request có tên tương tự để quyết định cache policy.

## 4. Cache key: response nào được xem là cùng một nội dung?

Cache key xác định request nào dùng chung một cache entry. Nếu key không phân biệt một chiều làm response thay đổi, cache có thể trả sai nội dung. Nếu key phân biệt quá nhiều chiều không cần thiết, cache phân mảnh và giảm HIT ratio.

### 4.1. Cache key mặc định

Nginx proxy cache mặc định dùng key tương đương:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

Key mặc định bao gồm:

- Scheme của request, ví dụ HTTP hay HTTPS.
- Host upstream được proxy tới.
- Request URI, bao gồm query string.

Nếu hai virtual hosts dùng cùng một upstream name nhưng backend tạo response khác nhau theo Host, key mặc định có thể chưa phân tách hai host như mong muốn. Khi đó cân nhắc thêm `$host`.

### 4.2. Key có hostname rõ ràng

Ví dụ:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Key này phân biệt:

- HTTP với HTTPS.
- Hostname/virtual host.
- URI và query string.

Dùng delimiter rõ ràng giúp dễ đọc log/chẩn đoán. Cache key phải ổn định và không chứa dữ liệu bí mật.

### 4.3. Query string là một phần của URI

Các request:

```text
/catalog?page=1
/catalog?page=2
```

có `$request_uri` khác nhau và thường tạo cache entries riêng. Điều này đúng nếu query parameter thực sự làm thay đổi response.

Ngược lại, nếu query chỉ chứa tracking parameter không ảnh hưởng nội dung, cache có thể bị phân mảnh bởi nhiều URL gần giống nhau. Có thể chuẩn hóa key, nhưng chỉ sau khi xác nhận parameter nào không làm thay đổi response và không chứa dữ liệu cá nhân.

Không loại bỏ mọi query string khỏi cache key một cách tùy tiện. `?user_id=42` hoặc `?tenant=acme` có thể là chiều phân quyền/dữ liệu; bỏ nó khỏi key có thể gây rò rỉ.

### 4.4. Các chiều representation cần xét

Response có thể thay đổi theo:

- Host/tenant.
- Scheme hoặc chính sách redirect.
- Query string.
- `Accept-Language`.
- `Accept-Encoding`.
- Header version/API.
- Cookie/session.
- Authorization/role.
- Geo/region hoặc feature flags.
- Client device hoặc user agent.

Không phải mọi chiều đều nên đưa vào cache key. Với dữ liệu cá nhân, thường an toàn hơn là bypass/no-store thay vì lưu token/cookie trong key. Với biến thể công khai, dùng `Vary` hoặc key dimension được kiểm soát.

### 4.5. Vary và cache key

Nếu backend trả `Vary: Accept-Language`, Nginx có thể tách biến thể theo request header đó. Tuy nhiên, cần kiểm tra toàn bộ headers làm thay đổi response và bảo đảm upstream thực sự khai báo đúng Vary.

Nếu ứng dụng thay đổi response theo một header tùy biến nhưng không gửi Vary, cache có thể không phân biệt. Khi đó cần sửa backend để phát Vary đúng hoặc điều chỉnh key/bypass ở Nginx.

### 4.6. Không đưa token thô vào cache key

Không nên cấu hình:

```nginx
proxy_cache_key "$scheme|$host|$request_uri|$http_authorization";
```

Authorization token là bí mật. Cache key có thể được lưu trong metadata/cache files hoặc xuất hiện trong log/chẩn đoán. Việc đưa token vào key còn tạo nhiều entries, tăng storage và làm việc thu hồi token khó hơn.

Với request có Authorization, policy mặc định an toàn thường là bypass cache và không lưu response. Nếu có use case đặc biệt cần cache theo principal, phải dùng một định danh nội bộ đã xác minh, có thiết kế isolation/retention rõ ràng và được review bảo mật.

## 5. Cookie và Authorization: hai chiều phải kiểm soát

Request có cookie hoặc Authorization thường biểu thị session, user hoặc quyền. Nginx không thể tự hiểu mọi ý nghĩa nghiệp vụ của các giá trị đó. Vì vậy, nếu cache zone dùng chung cho nhiều người, hãy tạo policy rõ ràng.

### 5.1. Vì sao chỉ dựa vào Set-Cookie là chưa đủ?

Nginx mặc định không cache response có `Set-Cookie`, nhưng một request có cookie có thể nhận response cá nhân hóa mà backend không gửi Set-Cookie trong response đó. Ví dụ session cookie đã được cấp từ trước.

Nếu Nginx chỉ nhìn response header, nó có thể không nhận ra response phụ thuộc cookie request. Vì vậy cần kiểm soát request trước khi đọc cache.

### 5.2. Vì sao chỉ dùng proxy_cache_bypass là chưa đủ?

`proxy_cache_bypass` ngăn request lấy response từ cache khi điều kiện đúng. Nó không tự ngăn response mới từ upstream được ghi vào cache.

`proxy_no_cache` ngăn lưu response nhận được khi điều kiện đúng. Nó không tự ngăn request đọc một cache entry đã có.

Đối với request nhạy cảm, dùng cả hai:

```nginx
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
```

### 5.3. Map để bỏ qua request có Authorization hoặc Cookie

Khai báo trong HTTP context:

```nginx
http {
    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }
}
```

Giải thích:

- Không có Authorization header → biến skip auth là 0.
- Có bất kỳ Authorization header nào → biến skip auth là 1.
- Không có Cookie header → biến skip cookie là 0.
- Có bất kỳ Cookie header nào → biến skip cookie là 1.

Đây là policy bảo thủ: request có cookie nào cũng bỏ qua shared cache. Có thể giảm HIT ratio, nhưng tránh phải hiểu từng cookie có tác động tới response hay không.

### 5.4. Áp dụng policy trong location

```nginx
location /public/ {
    proxy_cache public_cache;

    proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
    proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

    proxy_pass http://public_backend;
}
```

Nếu client gửi cookie hoặc Authorization, Nginx gọi upstream và không lấy response từ shared cache; response nhận về cũng không được ghi vào cache theo các điều kiện trên.

### 5.5. Private route nên tắt cache rõ ràng

```nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Backend cũng nên gửi policy phù hợp, ví dụ:

```http
Cache-Control: private, no-store
```

Tắt cache ở Nginx và đặt response header bảo vệ phía backend/browser giúp policy rõ ràng ở nhiều lớp. Đừng chỉ dựa vào một header nếu cấu hình Nginx có thể bị thay đổi hoặc cache layer khác nằm phía trước.

### 5.6. Cookie nào cũng bypass hay chỉ cookie session?

Nếu đã có danh sách cookie được chứng minh không ảnh hưởng response, có thể cân nhắc policy tinh hơn. Tuy nhiên, nhận diện cookie session bằng regex phức tạp dễ bỏ sót tên mới hoặc biến thể viết hoa/thường.

Chỉ bỏ qua một số cookie khi có hợp đồng rõ với ứng dụng, test đầy đủ và chủ sở hữu backend cam kết response không phụ thuộc các cookie còn lại. Nếu chưa chắc, bypass tất cả request có Cookie.

## 6. Cache-Control và policy từ backend

Backend thường hiểu dữ liệu nghiệp vụ tốt hơn Nginx, vì vậy nên để backend phát cache headers chính xác cho từng loại response.

### 6.1. Nội dung công khai

Ví dụ response cho danh mục công khai:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v42"
Vary: Accept-Encoding
```

Private/browser cache có thể dùng max-age 60 giây; shared cache có thể dùng s-maxage 300 giây theo semantics HTTP. Nginx cũng cần cấu hình proxy cache và tôn trọng response policy.

### 6.2. Nội dung cá nhân

Ví dụ response profile:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Authorization
```

Response này không nên được lưu trong shared proxy cache. Header Vary không thay thế authorization và không nên dùng như biện pháp duy nhất để phân tách user.

### 6.3. Không dùng proxy_ignore_headers để ép cache

Directive `proxy_ignore_headers` có thể vô hiệu hóa việc xử lý một số response headers như `X-Accel-Expires`, `Expires`, `Cache-Control`, `Set-Cookie` và `Vary`.

Ví dụ sau có thể phá các bảo vệ cache:

```nginx
proxy_ignore_headers Cache-Control Set-Cookie Vary;
```

Không dùng cách này chỉ để tăng HIT ratio. Nếu backend gửi `Cache-Control: private` hoặc `Set-Cookie`, cần hiểu lý do và sửa hợp đồng cache tại nguồn thay vì bỏ qua bảo vệ.

### 6.4. X-Accel-Expires và quyền kiểm soát cache

`X-Accel-Expires` là header điều khiển nội bộ dành cho Nginx. Hãy bảo đảm chỉ backend tin cậy có thể quyết định giá trị này. Nếu một upstream không tin cậy có thể gửi response/header tùy ý, nó có thể ảnh hưởng freshness hoặc cache behavior.

### 6.5. Client request Cache-Control

Client có thể gửi request directives như `Cache-Control: no-cache` để yêu cầu không dùng response cũ mà chưa xác thực lại theo semantics HTTP. Nginx có hỗ trợ các quy tắc liên quan request cache headers; hành vi cụ thể cần được kiểm tra với phiên bản và cấu hình hiện tại.

Không để client tự gửi một header tùy ý làm tắt mọi cache policy cho toàn hệ thống nếu điều đó có thể bị lạm dụng gây tải backend. Nếu cần hỗ trợ force-refresh, giới hạn theo endpoint, identity và rate.

## 7. Cấu hình proxy_cache cơ bản

Một cache zone cần được khai báo trong HTTP context bằng `proxy_cache_path`:

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream public_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name www.example.test;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 5m;
            proxy_cache_min_uses 1;

            proxy_pass http://public_backend;
        }
    }
}
```

### 7.1. proxy_cache_path

| Tham số | Ý nghĩa |
|---|---|
| Path | Thư mục lưu cache files trên disk |
| `levels=1:2` | Tổ chức file cache theo các cấp thư mục hash |
| `keys_zone=public_cache:100m` | Shared memory zone chứa cache keys và metadata |
| `max_size=5g` | Mục tiêu giới hạn dung lượng cache trên disk |
| `inactive=60m` | Entry không được truy cập trong khoảng này có thể bị loại bỏ |
| `use_temp_path=off` | Dùng trực tiếp cache path cho file tạm theo cơ chế cache |

`inactive` không phải freshness lifetime. Một response có thể hết hạn sau 5 phút nhưng vẫn còn file trên disk; hoặc entry chưa hết freshness nhưng bị loại nếu không được truy cập trong khoảng inactive. Cache manager dọn dẹp theo policy và hoạt động nền.

`max_size` là giới hạn quản lý dung lượng, không nên xem như một quota đồng bộ cứng ở mọi thời điểm. Nginx cache manager có thể cần thời gian để xóa entries nhằm đưa cache về giới hạn.

### 7.2. keys_zone

`keys_zone` tạo shared memory zone để các worker chia sẻ metadata cache. Response body nằm trên filesystem cache; shared memory không chứa toàn bộ body.

Tên zone phải được tham chiếu nhất quán:

```nginx
proxy_cache_path /var/cache/nginx/public keys_zone=public_cache:100m;
proxy_cache public_cache;
```

Không dùng một zone chưa được khai báo hoặc khai báo path/zone ở sai context.

### 7.3. Quyền truy cập cache directory

Nginx worker cần quyền ghi/đọc cache path theo user chạy worker. Nếu directory không tồn tại hoặc permission sai, cache có thể không hoạt động và error log sẽ ghi lỗi filesystem.

Không dùng chmod 777 để xử lý. Tạo thư mục và owner/group đúng với service account, giới hạn quyền truy cập cache vì file có thể chứa response dữ liệu nhạy cảm nếu policy bị cấu hình sai.

### 7.4. proxy_cache

`proxy_cache public_cache;` bật cache zone cho location. Có thể đặt ở http/server/location theo phạm vi directive và kế thừa tương ứng.

Không bật cache ở toàn server rồi giả định mọi route đều public. Nên bắt đầu bằng các location có nội dung công khai đã xác nhận, sau đó mở rộng theo policy rõ ràng.

### 7.5. proxy_cache_valid

`proxy_cache_valid` đặt thời gian cache theo status code nếu response không cung cấp chỉ thị freshness có ưu tiên cao hơn.

```nginx
proxy_cache_valid 200 301 302 10m;
proxy_cache_valid 404 30s;
```

Ví dụ 404 ngắn hạn có thể tránh gọi backend lặp lại cho một file không tồn tại. Nhưng nếu file vừa được deploy, người dùng có thể tiếp tục nhận 404 trong 30 giây. Chỉ cache lỗi khi tác động đó được chấp nhận.

### 7.6. proxy_cache_min_uses

```nginx
proxy_cache_min_uses 2;
```

Một cache key cần được request ít nhất hai lần trong khoảng freshness/inactive tracking phù hợp trước khi response được lưu. Điều này có thể giảm cache entries cho URL ít được truy cập nhưng thêm một số lần gọi backend trước khi cache được tạo.

## 8. Cache key và cách tránh cache leakage

Một cache key tốt phải tách các response khác nhau và gom các request tương đương. Hãy lập danh sách tất cả input làm backend tạo response khác nhau trước khi chọn key.

### 8.1. Cùng URI nhưng khác virtual host

Giả sử hai host cùng proxy tới một upstream group:

- `shop-a.example.test/products` trả danh mục của tenant A.
- `shop-b.example.test/products` trả danh mục của tenant B.

Nếu cache key chỉ dùng scheme, upstream name và URI, hai host có thể chia sẻ entry vì cùng upstream group và cùng path. Thêm `$host` để tách:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

### 8.2. Cùng host nhưng khác tenant header

Nếu backend xác định tenant bằng header `X-Tenant-ID`, Host có thể không đủ. Nhưng không nên đưa trực tiếp một header client tùy ý vào key rồi coi nó là tenant đã xác thực.

Tốt hơn:

1. Xác thực tenant tại một tầng tin cậy.
2. Nếu nội dung thực sự public theo tenant, tạo biến tenant đã xác minh.
3. Đưa biến đó vào cache key.
4. Nếu response chứa dữ liệu riêng tư, bypass cache thay vì dùng shared cache theo tenant nếu chưa có yêu cầu và review bảo mật.

### 8.3. Cookie và Authorization không phải cache key mặc định an toàn

Không dùng cache key chung cho response phụ thuộc session. Đưa toàn bộ cookie/token vào key có thể lưu secret trong cache metadata và làm cache cardinality tăng mạnh.

Policy bảo thủ:

```nginx
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
```

### 8.4. Vary và representation

Nếu response thay đổi theo `Accept-Language` hoặc `Accept-Encoding`, backend nên gửi `Vary` tương ứng. Nếu backend không gửi, cache có thể trả sai ngôn ngữ hoặc encoding.

Ví dụ:

```http
Vary: Accept-Language, Accept-Encoding
```

Không tự thêm Vary một cách máy móc nếu backend không thật sự tạo biến thể theo header đó; Vary thừa làm cache phân mảnh.

### 8.5. Cache poisoning

Cache poisoning xảy ra khi một request làm cache lưu response chứa dữ liệu bị ảnh hưởng bởi input không được đưa vào cache key hoặc không được kiểm soát.

Ví dụ rủi ro:

- Backend tạo absolute URL theo `X-Forwarded-Host` nhưng cache key không phân biệt header đó.
- Response phụ thuộc `Accept-Language` nhưng thiếu Vary.
- Một query parameter thay đổi nội dung nhưng bị loại khỏi key.
- Host header không được xác thực và backend dùng nó tạo redirect hoặc link.
- Một request gửi header đặc biệt làm backend trả response bất thường, sau đó response được dùng lại cho client khác.

Giảm rủi ro bằng cách chuẩn hóa Host, tin cậy đúng proxy headers, xác định đầy đủ biến thể, dùng allowlist và bypass cache cho request không đáng tin.

## 9. Dữ liệu cá nhân và rủi ro shared cache

### 9.1. Kịch bản rò rỉ dữ liệu

Giả sử:

1. User A đăng nhập và gọi `GET /account/profile`.
2. Backend trả tên, email và thông tin profile của A.
3. Nginx lưu response theo key chỉ gồm host và URI.
4. User B gọi cùng URI.
5. Cache trả response đã lưu của A.

Đây là rò rỉ dữ liệu giữa người dùng. Không cần backend bị xâm nhập; chỉ cần cache policy và key sai.

### 9.2. Các nguồn cá nhân hóa thường gặp

- Session cookie.
- Authorization bearer token.
- Client certificate identity.
- Tenant/customer ID.
- Role/permission.
- Subscription plan.
- Locale hoặc region.
- Feature flag theo user.
- A/B experiment assignment.
- IP-based personalization.
- Query parameter chứa user/account ID.

Hãy hỏi backend owner: “Response có thay đổi theo danh tính hoặc quyền không?” Nếu có, không đưa vào shared cache chung theo URI.

### 9.3. Cache riêng tư và no-store

Với profile, account, payment, order history hoặc token response, có thể dùng:

```nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;
}
```

Và để backend trả:

```http
Cache-Control: private, no-store
```

`proxy_cache off` ngăn Nginx dùng zone cache trong location đó. Header response giúp browser và các shared cache khác hiểu policy. Hai lớp này bổ trợ nhau.

### 9.4. Không cache response chỉ vì method là GET

GET thường được dùng cho thao tác đọc và có thể cache theo HTTP semantics, nhưng GET không có nghĩa response là public. `GET /account` vẫn là dữ liệu riêng tư. Phải xem auth, response headers và nghiệp vụ.

### 9.5. Không cache POST theo thói quen

POST thường có body và có thể tạo thay đổi trạng thái. Nếu thêm POST vào `proxy_cache_methods` mà key không bao gồm mọi input body, các request khác nhau có thể chia sẻ cache entry sai. Tránh cache POST trừ khi API được thiết kế đặc biệt cho cache và đã kiểm chứng semantics.

### 9.6. Dữ liệu nhạy cảm trong query string

Không đưa bearer token, session ID hoặc dữ liệu cá nhân vào URL query. Query string có thể xuất hiện trong cache key, access log, browser history, monitoring và referrer. Nếu query chứa bí mật, hãy xử lý như dữ liệu nhạy cảm và bypass cache; tốt hơn là đổi thiết kế API để dùng header/body an toàn hơn.

### 9.7. Stale data sau logout hoặc đổi quyền

Một user vừa logout, bị thu hồi quyền hoặc chuyển tenant có thể vẫn nhận response cũ nếu cache entry được dùng lại. Với dữ liệu phụ thuộc authorization, TTL ngắn không phải biện pháp đủ. Cần bypass/no-store và kiểm tra quyền tại backend trên mỗi request.

## 10. Cache-Control và Set-Cookie trong response

### 10.1. Set-Cookie

Nginx mặc định không cache response có `Set-Cookie`. Điều này giúp tránh lưu một số response khởi tạo session hoặc thay đổi cookie.

Tuy nhiên, không dựa vào Set-Cookie để nhận diện mọi response cá nhân hóa. Một response có thể phụ thuộc cookie request mà không gửi Set-Cookie. Hãy dùng request bypass policy và response Cache-Control phù hợp.

### 10.2. Vary: *

Response có `Vary: *` không được cache theo quy tắc proxy cache. Đây là dấu hiệu backend không muốn response được dùng lại theo một tập request headers thông thường.

Không xóa `Vary` để ép cache. Nếu response có Vary cụ thể, Nginx cần giữ khả năng phân biệt representation theo các request headers tương ứng.

### 10.3. Cache-Control private/no-store

Với response cá nhân:

```http
Cache-Control: private, no-store
Set-Cookie: session=...
```

Đây là policy rõ ràng để không lưu response trong shared cache. Nếu Nginx được cấu hình bỏ qua header này, policy có thể bị phá.

### 10.4. X-Accel-Expires: 0

Backend có thể gửi `X-Accel-Expires: 0` để yêu cầu Nginx không cache response đó. Cơ chế này hữu ích khi ứng dụng có thể quyết định cacheability dựa trên dữ liệu nghiệp vụ.

### 10.5. proxy_hide_header không giống proxy_ignore_headers

- `proxy_hide_header` điều khiển response header nào Nginx không gửi tới client.
- `proxy_ignore_headers` điều khiển việc Nginx không xử lý một số response headers cho các chức năng như cache hoặc redirect.

Ẩn `Set-Cookie` khỏi client không đồng nghĩa xóa tác động của nó khỏi cache processing. Ngược lại, bỏ qua header điều khiển cache có thể thay đổi khả năng lưu response. Không dùng hai directive này thay thế nhau.

## 11. Revalidation và phục vụ stale response

Cache không nhất thiết phải tải lại toàn bộ response khi hết hạn. HTTP conditional requests cho phép Nginx hỏi backend xem representation có thay đổi không.

### 11.1. ETag và Last-Modified

Backend có thể trả:

```http
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

Sau khi cache entry hết hạn, Nginx có thể gửi conditional request dùng `If-None-Match` hoặc `If-Modified-Since` nếu bật revalidation:

```nginx
proxy_cache_revalidate on;
```

Nếu backend trả 304 Not Modified, Nginx có thể tiếp tục dùng body cache đã lưu và cập nhật freshness theo response mới. Nếu backend trả nội dung mới, cache được cập nhật.

### 11.2. proxy_cache_lock và thundering herd

Khi một cache entry hết hạn, nhiều request đồng thời có thể cùng gọi upstream để lấy cùng một nội dung. Hiện tượng này tạo tải đột biến gọi là thundering herd.

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Cache lock giúp giới hạn số request cùng lúc đi upstream để tạo một cache entry mới. Các request khác có thể chờ entry được tạo; khi timeout/age đạt giới hạn, hành vi phụ thuộc directive và request có thể tiếp tục tới upstream. Hãy đo latency và upstream load khi điều chỉnh.

### 11.3. Dùng stale khi backend lỗi

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

Cấu hình này cho phép Nginx dùng response stale trong các tình huống được liệt kê. Đây là lựa chọn cho nội dung công khai có thể chấp nhận cũ trong thời gian ngắn, ví dụ trang giới thiệu hoặc catalog.

Không dùng stale để phục vụ profile, giá riêng, số dư tài khoản, quyền truy cập hoặc trạng thái giao dịch. Một response stale có thể sai về nghiệp vụ và gây hậu quả lớn.

### 11.4. Background update

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating;
```

Khi được cấu hình cùng policy stale phù hợp, Nginx có thể phục vụ response stale trong khi một subrequest nền cập nhật cache entry. Backend vẫn cần đủ capacity cho việc refresh và cần theo dõi lỗi update.

### 11.5. Stale không phải cache invalidation

Stale serving cho phép dùng response cũ theo điều kiện; nó không xóa dữ liệu hoặc đảm bảo mọi cache entry được cập nhật ngay khi nghiệp vụ thay đổi.

Nếu dữ liệu cần invalidation tức thời, thiết kế versioned URL, TTL phù hợp, cơ chế purge được hỗ trợ hoặc cache ở tầng ứng dụng có invalidation rõ ràng.

## 12. Invalidation, versioning và vận hành cache

### 12.1. Versioned assets

Với static assets, tên file có content hash là cách invalidation đơn giản:

```text
/app.7c21a9.js
/app.4d19ef.js
```

Khi nội dung thay đổi, build tạo URL mới. URL cũ có thể tiếp tục cache dài hạn mà không làm người dùng nhận bản mới sai.

### 12.2. TTL cho nội dung cập nhật thường xuyên

Catalog, tin tức hoặc dữ liệu công khai thay đổi thường xuyên có thể dùng TTL ngắn hơn, kết hợp revalidation. TTL nên dựa trên SLA freshness và tần suất update.

### 12.3. Purge cache

Không giả định mọi bản Nginx OSS đều có directive purge cache tích hợp. Khả năng purge phụ thuộc edition/module/package; một số giải pháp dùng module riêng hoặc API/controller quản lý cache.

Trước khi triển khai purge, kiểm tra module thực sự có trong binary và quyền gọi purge được giới hạn. Một endpoint purge mở có thể bị lạm dụng để xóa cache liên tục hoặc gây tải backend.

### 12.4. Cache manager và inactive

Cache manager quản lý dung lượng disk và loại bỏ entries theo policy. `inactive` đo thời gian entry không được truy cập, không phải thời gian response còn fresh. Đừng dùng inactive như TTL nội dung.

### 12.5. Disk capacity và quyền truy cập

Cache files có thể chứa response body, bao gồm dữ liệu không mong muốn nếu policy sai. Hãy:

- Dùng thư mục cache riêng cho từng mục đích/nhóm dữ liệu.
- Giới hạn user/group có thể đọc cache.
- Theo dõi dung lượng disk và inode.
- Có retention và cleanup policy.
- Tránh backup cache chứa response nhạy cảm như dữ liệu ứng dụng.
- Xem xét encryption at rest theo yêu cầu hệ thống.
- Không ghi cache directory vào web root.

## 13. Logging và đo hiệu quả cache

Biến `$upstream_cache_status` cho biết trạng thái cache của request.

Có thể ghi log:

```nginx
http {
    log_format cache_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'host="$host" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/cache-access.log cache_trace;
}
```

### 13.1. Hiển thị cache status trong response

Trong môi trường kiểm thử, có thể thêm:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Header này giúp curl/browser devtools quan sát HIT/MISS/BYPASS. Cân nhắc không công khai chi tiết nội bộ trong production nếu không cần; có thể chỉ bật trong staging hoặc monitoring nội bộ.

### 13.2. Các trạng thái thường gặp

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| `MISS` | Không tìm thấy entry phù hợp; gọi upstream |
| `HIT` | Dùng response từ cache |
| `BYPASS` | Request được cấu hình bỏ qua cache lookup |
| `EXPIRED` | Entry cũ đã hết hạn; cần lấy/revalidate |
| `STALE` | Dùng entry cũ theo stale policy |
| `UPDATING` | Dùng entry trong khi cache update đang diễn ra |
| `REVALIDATED` | Entry được xác thực lại |
| `-` | Không có trạng thái cache áp dụng hoặc cache không được dùng |

Giá trị có thể khác theo tình huống và phiên bản. Xem error log, upstream log và config cùng lúc.

### 13.3. Đo cache hit ratio đúng cách

Hit ratio có thể tính từ số request HIT chia cho tổng request đủ điều kiện cache trong một khoảng thời gian. Không nên gộp request BYPASS/private/API vào mẫu số rồi kết luận cache kém hiệu quả.

Theo dõi thêm:

- Upstream requests giảm bao nhiêu.
- Response time p50/p95/p99.
- Cache disk usage và eviction.
- Tỷ lệ MISS/EXPIRED/REVALIDATED.
- Tỷ lệ BYPASS theo route/reason.
- Lỗi cache storage/permission.
- Stale responses và backend error rate.
- Tính đúng đắn của response theo tenant/user.

Hit ratio cao không phải mục tiêu duy nhất. Tính đúng và an toàn của response quan trọng hơn.

### 13.4. Không log token hoặc cookie để debug cache

Cache key, request URI và headers có thể chứa dữ liệu nhạy cảm. Không thêm Authorization, session cookie hoặc request body vào log chỉ để tìm nguyên nhân cache hit. Dùng request ID, route, cache status, host, upstream và metadata đã được làm sạch.

## 14. Cấu hình tham khảo: cache public, bypass private

Ví dụ sau minh họa cấu hình có ranh giới rõ giữa public content và private account routes.

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    upstream public_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    upstream app_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name www.example.test;

        ssl_certificate /etc/nginx/tls/www/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/www/privkey.pem;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 302 5m;
            proxy_cache_min_uses 1;
            proxy_cache_lock on;
            proxy_cache_revalidate on;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_pass http://public_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /account/ {
            proxy_cache off;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;

            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

### 14.1. Vì sao public location vẫn bypass Cookie/Authorization?

Một URL dưới `/public/` có thể được gọi từ một client đã đăng nhập. Backend có thể thay đổi response theo session dù route mang tên public. Bypass request có Cookie/Authorization là biện pháp bảo thủ để không dùng chung cache cho response chưa được chứng minh là public.

Nếu endpoint public thực sự không phụ thuộc cookie/token, có thể thiết kế policy chi tiết hơn sau khi kiểm thử. Không bỏ bypass chỉ vì path có chữ public.

### 14.2. Vì sao private route tắt cache rõ ràng?

`/account/` được coi là dữ liệu theo user. `proxy_cache off` ngăn Nginx dùng shared cache tại location này; response header `private, no-store` giúp các cache khác cũng hiểu dữ liệu không được chia sẻ/lưu.

### 14.3. Lưu ý khi dùng add_header

`add_header` có quy tắc kế thừa riêng. Nếu server/location đã khai báo add_header ở cấp khác, hãy kiểm tra toàn bộ header policy sau khi thêm cấu hình. Header chẩn đoán `X-Cache-Status` không thay thế policy Cache-Control do backend phát.

### 14.4. Đừng cache toàn server nếu chưa phân loại route

Một location cache rộng như `location /` có thể bao phủ route tài khoản, API, callback, file private và các endpoint mới được thêm sau này. Bắt đầu bằng allowlist route công khai sẽ dễ review hơn. Khi ứng dụng thêm route mới, route đó không tự động được đưa vào cache.

## 15. Lab: kiểm tra public cache và private bypass

Lab dựng một static backend và một Nginx reverse proxy. Nginx cache route public, bỏ qua request có cookie/Authorization và tắt cache cho private route.

**Mục tiêu:**

- Request đầu tới public file có trạng thái MISS.
- Request lặp lại cùng key có trạng thái HIT.
- Request public có Cookie hoặc Authorization có trạng thái BYPASS và không ghi response vào cache.
- Private route trả Cache-Control private/no-store và không dùng cache.
- Query string khác nhau tạo cache key khác nhau.
- Quan sát cache status và backend access log.

**Yêu cầu:** Linux thử nghiệm có Nginx hỗ trợ proxy cache, Python 3 và curl. Lab dùng loopback, frontend port 18080, backend port 19000 và thư mục riêng dưới /tmp. Không dùng cache path, PID hoặc port của Nginx production.

### 15.1. Tạo nội dung backend

```bash
mkdir -p /tmp/nginx-cache-lab/backend/public
mkdir -p /tmp/nginx-cache-lab/backend/private
mkdir -p /tmp/nginx-cache-lab/cache
mkdir -p /tmp/nginx-cache-lab/logs
```

Tạo file public:

```bash
cat > /tmp/nginx-cache-lab/backend/public/hello.txt <<'EOF'
Public catalog response v1
EOF
```

Tạo file private:

```bash
cat > /tmp/nginx-cache-lab/backend/private/profile.txt <<'EOF'
Private profile placeholder for lab
EOF
```

File private chỉ là dữ liệu giả lập để kiểm tra route không cache. Không dùng thông tin cá nhân thật trong lab.

### 15.2. Khởi động static backend

Trong terminal riêng:

```bash
python3 -m http.server 19000 \
  --bind 127.0.0.1 \
  --directory /tmp/nginx-cache-lab/backend
```

Backend phục vụ file và log mỗi request. Nếu môi trường không có Python 3, dùng một static HTTP server thử nghiệm tương đương; giữ nguyên port/path hoặc điều chỉnh config đồng bộ.

### 15.3. Cấu hình Nginx lab

Lưu file `/tmp/nginx-cache-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-cache-lab/nginx.pid;
error_log /tmp/nginx-cache-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab/cache
        levels=1:2
        keys_zone=lab_public:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    log_format cache_lab
        'request="$request" '
        'host="$host" '
        'cache="$upstream_cache_status" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status"';

    access_log /tmp/nginx-cache-lab/logs/access.log cache_lab;

    upstream static_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name cache-lab.local;

        location /public/ {
            proxy_cache lab_public;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 30s;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_pass http://static_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /private/ {
            proxy_cache off;
            proxy_pass http://static_backend;

            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

Lab không cần TLS để kiểm tra proxy cache semantics. Production nên dùng HTTPS ở frontend và cân nhắc TLS tới upstream theo mô hình mạng.

### 15.4. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

Nếu cấu hình hợp lệ và cổng chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

`nginx -t` chỉ kiểm tra cấu hình, không khởi động instance. Dùng đúng `-c` và `-p` khi start/reload/stop để không tác động Nginx production.

### 15.5. Request public lần đầu: MISS

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Kết quả mong đợi:

- HTTP 200.
- Header `X-Cache-Status: MISS`.
- Body `Public catalog response v1`.
- Backend nhận một request.

### 15.6. Request lặp lại: HIT

Gửi lại cùng URL:

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Kết quả mong đợi là `X-Cache-Status: HIT`. Backend không cần xử lý lại request nếu entry còn fresh.

### 15.7. Cookie: BYPASS

```bash
curl -i \
  -H 'Cookie: session=lab-user' \
  http://127.0.0.1:18080/public/hello.txt
```

Kết quả mong đợi là `BYPASS`. Nginx không dùng shared cache cho request có cookie và `proxy_no_cache` ngăn response từ request này được lưu.

Gửi lại request không có cookie. Nó vẫn có thể nhận cache entry public đã tạo trước đó; request có cookie không được dùng entry và không ghi đè entry chung.

### 15.8. Authorization: BYPASS

```bash
curl -i \
  -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18080/public/hello.txt
```

Kết quả mong đợi là `BYPASS`. Token giả lập chỉ dùng để kiểm tra điều kiện; không dùng token thật trong lệnh/log lab.

### 15.9. Private route: không dùng cache

```bash
curl -i http://127.0.0.1:18080/private/profile.txt
```

Kết quả mong đợi:

- Body từ backend.
- Header `Cache-Control: private, no-store`.
- Không có trạng thái HIT cho private route vì `proxy_cache off`.

Gửi lại request nhiều lần và quan sát backend log; mỗi request vẫn tới backend.

### 15.10. Query string tạo key khác

```bash
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=one'
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=two'
curl -i 'http://127.0.0.1:18080/public/hello.txt?edition=one'
```

Với cache key chứa `$request_uri`, hai query string tạo hai entries riêng. Lần thứ ba với `edition=one` có thể là HIT nếu entry vẫn fresh.

Trong lab static server bỏ qua query string, nên body có thể giống nhau dù key khác. Đây là minh họa cache key; trong ứng dụng thật, chỉ giữ query dimension nếu nó phản ánh semantics response.

### 15.11. Hết hạn cache

Cache TTL lab là 30 giây. Sau khi chờ hơn 30 giây, gọi lại:

```bash
curl -i http://127.0.0.1:18080/public/hello.txt
```

Nginx cần lấy response mới hoặc revalidate tùy headers/cấu hình. Trạng thái có thể là EXPIRED/MISS theo tình huống.

### 15.12. Đọc log

```bash
tail -n 30 /tmp/nginx-cache-lab/logs/access.log
```

So sánh:

- Request không cookie đầu tiên: MISS.
- Request lặp lại: HIT.
- Request có Cookie: BYPASS.
- Request có Authorization: BYPASS.
- Private route: không dùng cache.
- Query khác: entry khác.

Backend log từ Python server giúp xác nhận request nào thực sự tới upstream. Không chỉ dựa vào header cache status nếu cần chứng minh tải backend đã giảm.

### 15.13. Dọn lab

Dừng đúng Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-cache-lab/nginx.conf \
  -p /tmp/nginx-cache-lab/
```

Kết thúc static backend process trong terminal lab. Xác nhận cả hai process đã dừng trước khi dọn cache/files. Không dùng lệnh stop mặc định để dừng Nginx production.

## 16. Các lỗi cấu hình cache thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Luôn MISS | Cache zone chưa bật, key thay đổi, TTL bằng 0, response không cacheable | `$upstream_cache_status`, Cache-Control, key, status |
| Luôn BYPASS | Map bypass luôn khác 0 hoặc request có Cookie/Authorization | Log điều kiện skip, kiểm tra header |
| Request private nhận HIT | Location private thừa kế cache hoặc policy bypass thiếu | `proxy_cache off`, bypass/no_cache, config hiệu lực |
| User A thấy dữ liệu user B | Cache key thiếu identity/tenant dimension hoặc response cá nhân bị cache | Tắt cache route, kiểm tra Cookie/Auth/Vary |
| Host A nhận nội dung Host B | Key thiếu $host trong khi upstream response phụ thuộc Host | `proxy_cache_key` và virtual hosts |
| Ngôn ngữ sai | Backend không gửi Vary hoặc key thiếu dimension | `Vary: Accept-Language`, backend behavior |
| Response cũ lâu hơn dự kiến | TTL/Cache-Control, stale policy hoặc inactive bị hiểu nhầm | `proxy_cache_valid`, response headers, stale directives |
| Cache-Control no-store vẫn bị cache | `proxy_ignore_headers` vô hiệu hóa policy hoặc cache khác ở phía trước | Kiểm tra ignore headers và toàn bộ cache layers |
| Set-Cookie response bị cache | Đã bỏ qua Set-Cookie hoặc một cache layer khác không tôn trọng | `proxy_ignore_headers`, cache status, response headers |
| Backend vẫn nhận mọi request | Request BYPASS, response không cacheable hoặc key khác nhau | Backend log, query, Vary, status, TTL |
| Disk cache tăng quá nhanh | Key cardinality cao, TTL/inactive dài hoặc nhiều biến thể | Cache path, query, host, metrics |
| Disk đầy | max_size/manager, quota hoặc cache path storage | Disk usage, cache manager, log |
| Cache lock không giảm tải | Lock timeout/age hoặc request key không giống nhau | `proxy_cache_lock_timeout`, key, concurrency |
| Stale response không được dùng | Chưa cấu hình stale conditions hoặc response không có entry | `proxy_cache_use_stale` và cache state |
| Purge không hoạt động | Module/edition không hỗ trợ hoặc endpoint sai | Kiểm tra build/module và quyền purge |
| Nginx không ghi cache file | Permission, directory hoặc filesystem issue | Error log, worker user, mount |
| 404 vẫn tồn tại sau deploy | 404 đã được cache theo policy | TTL 404, invalidation/versioned URL |
| Cache HIT nhưng backend vừa đổi | Entry còn fresh hoặc invalidation chưa chạy | TTL, ETag, revalidation, versioning |

### 16.1. Luôn kiểm tra cả request và response

Cacheability không chỉ nằm trong một directive. Kiểm tra:

1. Request method và request headers.
2. Cache key sau khi tính.
3. Bypass conditions.
4. Upstream response status.
5. Cache-Control, Expires, X-Accel-Expires, Set-Cookie và Vary.
6. proxy_cache_valid và các cache directives.
7. Cache zone/path và trạng thái disk.
8. Cache status, upstream log và response thực tế.

### 16.2. Dùng nginx -T có kiểm soát

`nginx -T` giúp xem cấu hình sau khi include, đặc biệt các directive cache có thể được khai báo ở nhiều context. Output có thể chứa đường dẫn nội bộ, hostname, credentials hoặc secret. Chỉ chia sẻ trong phạm vi tin cậy và che thông tin nhạy cảm.

## 17. Bài tập vận dụng có đáp án

### Bài 1. Public hay private?

`GET /products/42` trả mô tả công khai giống nhau cho mọi người. Có thể cache không?

**Đáp án:** Có thể, nếu response không phụ thuộc cookie/auth/tenant hoặc các chiều khác chưa có trong key, backend cho phép cache và TTL phù hợp.

### Bài 2. Profile endpoint

`GET /account/profile` trả thông tin theo session cookie. Có nên bật shared proxy cache chung không?

**Đáp án:** Không. Tắt cache hoặc bypass cả lookup và storage; backend nên trả `Cache-Control: private, no-store`.

### Bài 3. proxy_cache_bypass khác proxy_no_cache?

**Đáp án:** `proxy_cache_bypass` ngăn request đọc response từ cache khi điều kiện đúng. `proxy_no_cache` ngăn response mới được lưu. Với request nhạy cảm cần cả hai.

### Bài 4. Cookie request nhưng không có Set-Cookie response

Backend nhận session cookie và trả profile nhưng không phát Set-Cookie. Nginx có thể cache không?

**Đáp án:** Có nguy cơ nếu policy request không bypass. Việc response không có Set-Cookie không chứng minh nội dung public. Cần kiểm tra Cookie request và tắt lookup/storage.

### Bài 5. Authorization header

Một endpoint có Authorization Bearer token nhưng cùng URI cho mọi user. Có nên mặc định cache?

**Đáp án:** Không. Token có thể thay đổi quyền hoặc dữ liệu. Policy bảo thủ là bypass và không lưu response; chỉ thiết kế cache theo principal đã xác minh sau review riêng.

### Bài 6. Cache key thiếu Host

Hai virtual host dùng chung upstream name và cùng URI nhưng trả nội dung tenant khác nhau. Key mặc định có thể gặp rủi ro gì?

**Đáp án:** Hai host có thể dùng chung cache entry nếu các thành phần key còn lại giống nhau. Thêm $host hoặc tách cache zone/route phù hợp; dữ liệu riêng tư vẫn nên bypass.

### Bài 7. Query string

`/catalog?page=1` và `/catalog?page=2` tạo response khác nhau. Có nên bỏ query string khỏi key không?

**Đáp án:** Không, trừ khi đã chuẩn hóa các tham số một cách chính xác và chứng minh chúng không ảnh hưởng response. Nếu bỏ page, cache có thể trả nhầm trang.

### Bài 8. Vary

Backend trả response theo Accept-Language nhưng không gửi Vary. Rủi ro là gì?

**Đáp án:** Cache có thể dùng chung representation giữa các ngôn ngữ. Sửa backend để gửi `Vary: Accept-Language` hoặc thiết kế key/bypass phù hợp.

### Bài 9. Cache-Control no-store

Backend trả `Cache-Control: no-store`. Có nên dùng `proxy_ignore_headers Cache-Control` để ép lưu không?

**Đáp án:** Không. No-store là chỉ thị cấm lưu. Bỏ qua nó có thể làm lộ dữ liệu hoặc vi phạm hợp đồng cache.

### Bài 10. no-cache và no-store

Hai directive khác nhau thế nào?

**Đáp án:** Theo HTTP semantics, no-cache cho phép lưu nhưng yêu cầu revalidate trước khi reuse; no-store cấm lưu. Cần kiểm tra cách Nginx version xử lý response directives và không vô hiệu hóa bảo vệ.

### Bài 11. Set-Cookie

Nginx mặc định xử lý response có Set-Cookie thế nào?

**Đáp án:** Response có Set-Cookie mặc định không được cache. Tuy nhiên, vẫn cần bypass request có session cookie vì response cá nhân hóa có thể không phát Set-Cookie.

### Bài 12. Vary: *

Response có `Vary: *`. Có nên xóa Vary để cache không?

**Đáp án:** Không. Vary * biểu thị response không thể được tái sử dụng dựa trên một tập request headers thông thường; bỏ qua nó có thể trả sai representation.

### Bài 13. Cache hit ratio

Một hệ thống đạt 95% HIT nhưng profile user bị cache nhầm. Cache có được xem là thành công không?

**Đáp án:** Không. Độ đúng và an toàn quan trọng hơn hit ratio. Cần dừng cache route nhạy cảm, xử lý cache entries sai và review key/policy.

### Bài 14. Cache lock

Nhiều request đồng thời cùng cần một object vừa hết hạn. Directive nào giúp hạn chế nhiều request cùng đi upstream để populate cache?

**Đáp án:** `proxy_cache_lock on` cùng timeout/age phù hợp. Cần kiểm tra latency và backend load.

### Bài 15. Revalidation

Backend có ETag và response đã hết hạn. Directive nào cho phép Nginx dùng conditional requests để xác thực entry?

**Đáp án:** `proxy_cache_revalidate on`. Nginx có thể dùng If-None-Match/If-Modified-Since và nhận 304 khi nội dung chưa đổi.

### Bài 16. Stale khi backend lỗi

Có nên bật stale serving cho endpoint số dư tài khoản để tránh lỗi 502?

**Đáp án:** Không nên. Số dư là dữ liệu nhạy cảm và freshness quan trọng. Trả stale có thể làm người dùng ra quyết định sai. Stale phù hợp hơn với nội dung public chấp nhận cũ.

### Bài 17. Inactive và freshness

`inactive=60m` có nghĩa response được cache đúng 60 phút không?

**Đáp án:** Không. Inactive là khoảng không được truy cập trước khi entry có thể bị loại bỏ. Freshness do response headers hoặc `proxy_cache_valid` quyết định.

### Bài 18. Versioned asset

File `app.a1b2.js` thay đổi thành `app.c3d4.js` sau build. Vì sao có thể dùng TTL dài?

**Đáp án:** URL mới đại diện nội dung mới. Client/cache dùng URL cũ không nhầm với phiên bản mới; file hash giúp invalidation qua URL versioning.

### Bài 19. Cache-Control và X-Accel-Expires

Backend gửi `X-Accel-Expires: 0` nhưng Nginx vẫn cache. Cần kiểm tra gì?

**Đáp án:** Xem `proxy_ignore_headers`, cache zone/location, cache status và các cache layer khác. Đảm bảo Nginx không bị cấu hình bỏ qua header nội bộ.

### Bài 20. Private route và cache inheritance

Một location `/account/` nằm trong server có cache ở cấp trên. Cần làm gì?

**Đáp án:** Đặt `proxy_cache off` rõ ràng cho private location, bảo đảm không có cấu hình proxy_cache khác được bật lại ở cấp phù hợp, và backend trả private/no-store.

## 18. Checklist quyết định cache

### Nội dung và quyền truy cập

- [ ] Đã xác định response có chứa dữ liệu cá nhân, tài chính, session hoặc secret không.
- [ ] Đã xác định response có thay đổi theo user, tenant, role, token, cookie hoặc client identity không.
- [ ] Đã có xác nhận của owner ứng dụng rằng nội dung có thể chia sẻ giữa các client cùng key.
- [ ] Endpoint private/account/payment/order không nằm trong public cache zone.
- [ ] Request có Cookie/Authorization được bypass và không được lưu, trừ khi có policy đã review.

### HTTP cache semantics

- [ ] Method được phép cache, mặc định chỉ GET/HEAD theo policy.
- [ ] Status được cấu hình rõ bằng proxy_cache_valid khi cần.
- [ ] Backend gửi Cache-Control/Expires/X-Accel-Expires phù hợp.
- [ ] Set-Cookie và Vary được xử lý đúng.
- [ ] No-store/private không bị vô hiệu hóa bằng proxy_ignore_headers.
- [ ] No-cache được hiểu theo semantics revalidation.
- [ ] Không cache POST hoặc lỗi nghiệp vụ nếu chưa có thiết kế rõ.

### Cache key và biến thể

- [ ] Cache key có scheme, host, URI/query và mọi dimension công khai cần thiết.
- [ ] Multi-tenant routing được tách bằng key/zone hoặc bypass.
- [ ] Vary phản ánh đúng request headers làm response thay đổi.
- [ ] Không đưa token/cookie thô vào cache key.
- [ ] Không bỏ query parameter có tác động tới response hoặc quyền.
- [ ] Host và forwarded headers được chuẩn hóa từ nguồn tin cậy.

### Storage và vận hành

- [ ] Cache path, keys_zone, max_size và inactive phù hợp dung lượng.
- [ ] Worker có quyền filesystem tối thiểu cần thiết.
- [ ] Có kế hoạch TTL, revalidation, invalidation/versioning.
- [ ] Cache lock/stale/background update được dùng có chủ đích.
- [ ] Stale chỉ áp dụng cho nội dung chấp nhận cũ.
- [ ] Cache directory không nằm trong web root và được bảo vệ.
- [ ] Có theo dõi disk, inode, eviction và cache errors.

### Kiểm thử và giám sát

- [ ] Đã kiểm tra MISS rồi HIT cho public object.
- [ ] Đã kiểm tra Cookie/Authorization dẫn tới BYPASS và không storage.
- [ ] Đã kiểm tra private route không dùng shared cache.
- [ ] Đã kiểm tra Host/query/Vary tạo đúng variants.
- [ ] Đã kiểm tra response headers và status thực tế.
- [ ] Access log có cache status, upstream và latency cần thiết.
- [ ] Đã đối chiếu backend logs để xác nhận request giảm.
- [ ] Đã thử stale/revalidation và backend unavailable nếu dùng các tính năng đó.
- [ ] Đã chạy `nginx -t` và kiểm tra đúng instance sau thay đổi.

## 19. Tổng kết

Shared proxy cache chỉ phù hợp khi response có thể được chia sẻ an toàn giữa mọi request dùng chung cache key. Cần đánh giá method, status, freshness, response headers, request identity và tất cả biến thể representation. Nội dung public ổn định thường phù hợp; profile, order, payment, account và response phụ thuộc session cần được bypass hoặc tắt cache.

Cache key là ranh giới phân tách response. Thiếu host, tenant, query hoặc Vary dimension có thể làm một client nhận nội dung của client khác. Với request có Cookie/Authorization, dùng cả `proxy_cache_bypass` và `proxy_no_cache` để ngăn đọc lẫn ghi shared cache. Giữ các bảo vệ `Cache-Control`, `Set-Cookie` và `Vary` của backend; không vô hiệu hóa chỉ để tăng HIT ratio.

`proxy_cache_lock`, revalidation và stale serving có thể giảm tải backend, nhưng stale chỉ phù hợp với nội dung công khai có thể chấp nhận cũ. Theo dõi cache status, upstream traffic, disk usage và tính đúng của response. **Một cache tốt phải vừa giảm công việc lặp lại, vừa giữ đúng ranh giới dữ liệu giữa các người dùng và tenant.**

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module: proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
- [NGINX — ngx_http_proxy_module: proxy_cache_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key)
- [NGINX — ngx_http_proxy_module: proxy_cache_bypass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass)
- [NGINX — ngx_http_proxy_module: proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate)
- [NGINX — ngx_http_proxy_module: proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
