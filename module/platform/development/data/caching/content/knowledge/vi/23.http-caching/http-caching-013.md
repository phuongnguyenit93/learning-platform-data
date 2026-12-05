# Tránh xung đột giữa TTL HTTP và TTL cache trong ứng dụng

> **Chương:** Cache HTTP  
> **Module:** DATA_CACHING

Một API Spring Boot dùng **Caffeine L1** trong mỗi JVM và **Redis L2** dùng chung để cache thông tin sản phẩm. Khi cơ sở dữ liệu cập nhật, ứng dụng xóa key Redis và phát event invalidation tới Caffeine. Kiểm tra bằng curl thấy API đã trả giá mới. Nhưng một số người dùng vẫn thấy giá cũ nhiều phút vì **trình duyệt hoặc CDN giữ response HTTP trước đó** theo `Cache-Control: max-age=600`. Xóa Redis thành công không gửi một lệnh xóa tương ứng tới hàng nghìn browser cache đã nhận response.

Một lỗi đối xứng cũng xảy ra: Caffeine lấy một bản từ Redis đã tồn tại 4 phút 50 giây, rồi đặt TTL Caffeine mới 5 phút; controller trả response đó với `max-age=300`. Mỗi tầng đã **khởi động lại đồng hồ của mình**, khiến một snapshot có thể được phục vụ lâu hơn giới hạn tuổi dữ liệu mong muốn. Có hit rate cao, có TTL ở mọi nơi, nhưng **không có một ràng buộc freshness thống nhất**.

Bài học thuộc **DATA_CACHING**, module học thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Trong chương **Cache HTTP**, trọng tâm là **tránh xung đột giữa thời hạn HTTP response tại browser/CDN/reverse proxy và TTL cache bên trong ứng dụng**. Mục tiêu không phải làm mọi TTL giống nhau một cách máy móc, mà là chọn **hợp đồng độ mới** rồi bảo đảm từng tầng không phá vỡ hợp đồng ấy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi của một response qua **browser cache, CDN/reverse proxy, Spring web layer, Caffeine L1, Redis L2 và database**.
2. Phân biệt `Cache-Control: max-age`, `s-maxage`, `no-cache`, `no-store`, `private`, `public`, `must-revalidate` và các extension stale.
3. Giải thích `Age`, `Date`, validators `ETag`/`Last-Modified`, request `If-None-Match`/`If-Modified-Since` và response `304 Not Modified`.
4. Chỉ ra vì sao **HTTP max-age không đặt Redis TTL**, còn Redis/Caffeine eviction không tự hủy bản sao HTTP đã gửi.
5. Thiết kế **hard freshness deadline** hoặc source version để tránh reset tuổi snapshot khi qua các tầng.
6. Tính **HTTP freshness còn lại** từ tuổi dữ liệu nguồn, đồng thời tách chính sách browser và shared cache.
7. Chọn header phù hợp cho **public product catalog, response phụ thuộc user/tenant, nội dung quyền nhạy cảm và URL versioned immutable**.
8. Kiểm thử after-commit invalidation, Pub/Sub gap, race của loader, conditional request và CDN stale behavior.
9. Đo cache hit theo từng tầng, độ tuổi snapshot, stale responses, origin load và p95/p99.

## 2. Sơ đồ các lớp cache: nhiều đồng hồ khác nhau

~~~mermaid
flowchart LR
    U[User] --> B[Browser HTTP cache]
    B --> C[CDN / reverse proxy HTTP cache]
    C --> W[Spring MVC / WebFlux]
    W --> L1[Caffeine L1 / JVM]
    L1 --> L2[(Redis L2)]
    L2 --> DB[(Database / API nguồn)]
    DB --> L2
    L2 --> L1
    L1 --> W
    W --> C
    C --> B
~~~

Mỗi tầng có thể có một chính sách lưu giữ khác:

| Tầng | Đơn vị cache | Cách điều khiển độ mới thường gặp | Ai sở hữu? |
| --- | --- | --- | --- |
| Browser | HTTP response cho URL + representation key | HTTP `Cache-Control`, validators, revalidation | User agent |
| CDN/shared reverse proxy | HTTP response cho cache key phù hợp | `s-maxage`/`max-age`, CDN rules, purge | CDN/proxy operator |
| Spring web/controller | Có thể quyết định response headers/ETag | Business freshness policy, response metadata | Ứng dụng |
| Caffeine L1 | Java cache key/value trong từng JVM | `expireAfterWrite`, `expireAfterAccess`, `Expiry`, capacity | JVM/application |
| Redis L2 | Redis key/value dùng chung | `EX`/`PX`, TTL, eviction, invalidation | Redis/application |
| Source | Dữ liệu có thẩm quyền | Commit/version, replica position, business rule | DB/source owner |

Một browser cache hit có thể **không gửi HTTP request tới Spring**. Một CDN hit có thể **không gọi tới origin**. Một L1 hit có thể **không gọi Redis**. Vì vậy, đo Redis hit rate hoặc Java repository call count không giải thích toàn bộ tuổi dữ liệu người dùng đang nhìn thấy.

### Từ khóa phân biệt

- **Retention / thời gian tồn tại:** entry còn nằm trong một tầng lưu trữ.
- **Freshness / độ mới:** entry có được phép trả mà không xác minh lại hay không.
- **Validity / tính đúng đắn nghiệp vụ:** giá trị phù hợp với commit, quyền, version và yêu cầu đọc.
- **Availability:** có thể phục vụ response khi nguồn/cache gặp sự cố hay không.

Một entry còn tồn tại không có nghĩa nó còn fresh. Một entry fresh theo HTTP cũng không tự chứng minh dữ liệu chưa thay đổi ở database.

## 3. Hai tình huống xung đột TTL đối xứng

### Tình huống A — Redis đã xóa, browser vẫn trả bản cũ

~~~text
10:00:00  Browser nhận product v18.
          Cache-Control: public, max-age=600
10:01:00  DB commit product v19.
10:01:01  Spring xóa Redis L2, invalidate Caffeine L1.
10:02:00  Browser đọc lại cùng URL.
          Browser trả cache HIT v18, không gửi request.
10:10:00  HTTP freshness window của response v18 mới hết.
~~~

Đường invalidation **chỉ chạm server-side caches**, không chạm bản sao browser. Nếu hợp đồng API yêu cầu “mọi người dùng thấy giá mới trong 30 giây”, `max-age=600` cho browser là **xung đột trực tiếp**, cho dù Redis TTL chỉ 30 giây.

### Tình huống B — Cache ứng dụng reset thời hạn của snapshot cũ

~~~text
10:00:00  Source snapshot version 18 được xác minh.
          Hard freshness deadline là 10:05:00.
10:04:50  App B lấy snapshot v18 từ Redis, còn 10 giây.
10:04:50  App B đặt Caffeine expireAfterWrite(300 giây).
10:04:50  Spring trả Cache-Control: max-age=300.
10:09:50  Một số client còn có thể dùng snapshot v18.
~~~

Không có cơ chế tính tuổi chung, 10 giây còn hợp lệ ở nguồn đã bị **biến thành 5 phút ở tầng khác**.

### Bài học trước khi chọn số TTL

Không bắt đầu bằng câu “Redis TTL bao nhiêu phút, browser max-age bao nhiêu phút?”. Bắt đầu bằng **dữ liệu này được phép cũ tối đa bao lâu, từ mốc nào, đối với nhóm request nào?** Sau đó mới chọn TTL ở mỗi tầng, giới hạn thời gian được trả trực tiếp và cách revalidate.

## 4. Hai lớp TTL có semantics khác nhau

HTTP response freshness và application cache expiration là hai cơ chế độc lập:

| Cơ chế | Điều gì xảy ra khi hết hạn? | Có xóa bản sao ở tầng khác? |
| --- | --- | --- |
| Browser `max-age` | Browser không còn được coi response fresh theo directive đó; thường cần revalidate/fetch | Không xóa Redis/Caffeine |
| Shared cache `s-maxage` | Proxy/CDN cần tái xác minh hoặc fetch theo các directive liên quan | Không xóa Redis/Caffeine |
| Caffeine `expireAfterWrite` | Entry được coi expired trong L1, read miss | Không xóa browser/CDN/Redis |
| Redis `EX/PX` | Key hết thời hạn và lookup miss | Không xóa browser/CDN/Caffeine |
| Redis eviction | Key có thể bị loại **trước TTL** khi thiếu RAM | Không xóa browser/CDN/Caffeine |
| Application invalidation sau commit | Xóa/đổi namespace ở những cache được thiết kế nhận lệnh | Không tự xóa mọi HTTP cached copy |

**Đừng đánh đồng thời gian lưu với thời gian đảm bảo được giữ:** Redis/Caffeine có thể eviction sớm. Ngược lại, HTTP cache có thể giữ response **stale** để revalidate hoặc theo directive cho phép dùng stale; giữ object chưa chắc đồng nghĩa được phép phục vụ nó không điều kiện.

## 5. Cache-Control: max-age và s-maxage

Một response ví dụ:

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
ETag: "product-42-v19-repr-a"

{"id":42,"price":149000,"version":19}
~~~

- `max-age=60`: giới hạn freshness theo response age cho cache sử dụng directive này, ví dụ browser.
- `s-maxage=300`: trong một **shared cache** hỗ trợ HTTP semantics, nó ưu tiên hơn `max-age` cho shared caching.
- `public`: tín hiệu response có thể được lưu bởi shared cache theo các điều kiện caching HTTP khác; **không phải quyền truy cập dữ liệu**.

Do đó response trên có thể fresh **60 giây ở browser**, nhưng **300 giây ở CDN/shared proxy**, tùy các directive khác, headers request và cấu hình cache. Không thể chỉ nhìn `max-age=60` rồi tuyên bố toàn bộ edge sẽ làm mới trong 60 giây.

### `s-maxage` không đặt TTL cho Redis

Redis không đọc header HTTP để tự cấu hình `EX` trên entry nghiệp vụ, trừ khi **ứng dụng chủ động viết một adapter** làm điều đó. `RedisCacheManager.entryTtl(Duration)` của Spring Data Redis cũng không mặc định cập nhật theo `Cache-Control` controller trả về.

### Một lưu ý về tiêu chuẩn và implementation

Các chỉ thị HTTP có ngữ nghĩa được chuẩn hóa, nhưng CDN/reverse proxy có thể có **cache rules, status code policy, authenticated request rules và purge API riêng**. Khi kiểm thử phải xác minh **cấu hình thực tế** của proxy, không chỉ header mà Spring dự định gửi.

## 6. `no-cache` khác `no-store` và `private`

| Directive | Ý nghĩa thực hành | Nhầm lẫn thường gặp |
| --- | --- | --- |
| `no-store` | Cache tuân thủ không lưu response/request tương ứng theo quy tắc directive | “Đã xóa hết bản copy cũ tại mọi nơi” — **không** |
| `no-cache` | Có thể lưu, nhưng không được tái sử dụng để đáp ứng request nếu chưa revalidate thành công với origin | “Tuyệt đối không cache” — **sai** |
| `private` | Response dành cho private cache; shared cache tuân thủ không lưu nó | “Browser cũng không cache” — **sai** |
| `public` | Cho phép shared caching trong các điều kiện HTTP phù hợp | “Được công khai dữ liệu theo quyền nghiệp vụ” — **sai** |
| `max-age=0` | Response nhanh chóng không còn fresh theo age | Không phải tương đương hoàn toàn của `no-store` |
| `must-revalidate` | Khi stale, không được tái sử dụng mà không revalidate thành công, trừ các quy tắc chuẩn cụ thể | Không ép DB refresh trong một HTTP response đang fresh |

### Khi dữ liệu phụ thuộc tài khoản

~~~http
Cache-Control: private, no-store
~~~

Đây thường là điểm xuất phát bảo thủ cho thông tin cá nhân, quyền truy cập, phiên đăng nhập, dữ liệu thanh toán hoặc response chứa bí mật. Không coi header là toàn bộ chính sách bảo mật: vẫn cần authorization trên mỗi request, kiểm soát logging, CDN rules, cookies và cache keys.

### Khi muốn tận dụng ETag nhưng luôn kiểm tra lại

~~~http
Cache-Control: private, no-cache
ETag: "profile-user42-v7"
~~~

Private cache có thể giữ representation và gửi conditional request trước khi tái sử dụng. Nhưng `304 Not Modified` chỉ được trả sau khi **origin có đủ bằng chứng representation hiện tại phù hợp validator**, không chỉ so ETag với một stale value trong Redis.

## 7. Các directive stale-while-revalidate và stale-if-error

Ví dụ:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=120
~~~

Trong cache hiểu các extension này, response có thể được phép phục vụ stale theo **các điều kiện được chỉ định**, ví dụ revalidate nền trong cửa sổ stale-while-revalidate, hoặc phục vụ stale khi gặp lỗi theo stale-if-error.

### Vì sao dễ vi phạm freshness contract?

Nếu nghiệp vụ nói **hard maximum age = 60 giây**, nhưng edge có thể phục vụ stale thêm 30 hoặc 120 giây, hợp đồng đã bị mở rộng. Cần phân biệt:

- **Soft TTL:** khuyến khích kiểm tra lại sau tuổi này.
- **Stale grace:** có thể trả bản cũ có kiểm soát khi refresh/error.
- **Hard deadline:** tuyệt đối không được trả như hợp lệ sau giới hạn đó.

Ví dụ `max-age=60, stale-while-revalidate=30` có thể tương thích với sản phẩm **cho phép tuổi tối đa 90 giây** trong cửa sổ refresh; nó **không tương thích** với dữ liệu mà quá 60 giây là sai nghiệp vụ. `stale-if-error` phải được xét riêng: độ tuổi có thể còn dài hơn nếu nguồn lỗi và cache tuân theo extension.

### Không tự suy hỗ trợ từ header

Một số browser, CDN và reverse proxy xử lý các directive này khác nhau theo phiên bản/config. Test qua **proxy thật**, đo `Age`, response version và các header debug (nếu có), thay vì chỉ assert String header từ controller.

## 8. `Age` và `Date`: response đã bao nhiêu tuổi?

~~~http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=300
Age: 240
ETag: "catalog-v19"
~~~

`Age: 240` biểu thị ước lượng tuổi response trong hệ thống HTTP caching, thường do shared cache thêm/cập nhật. Với `max-age=300`, response này **không có thêm 300 giây freshness từ lúc browser nhận**: nó chỉ còn **khoảng 60 giây** theo cách tính freshness age ở ví dụ đơn giản.

### Một phản ví dụ phổ biến

Gateway nhận response từ CDN với `Age: 240`, sau đó xóa header Age và tạo `Date` mới rồi phát lại `max-age=300`. Gateway đã có nguy cơ **đặt lại đồng hồ** của response nếu không đóng vai trò tái xác minh có thẩm quyền. HTTP caches theo chuẩn phải tính current age qua Date/Age/response delay/resident time theo quy tắc tương ứng; không chỉ trừ hai con số một cách máy móc trong mọi tình huống.

### Tuổi HTTP khác tuổi dữ liệu nguồn

Một response `Age: 0` có thể vừa được controller phát nhưng chứa **snapshot Redis đã được nạp 4 phút trước**. Vì thế:

~~~text
HTTP response age = thời gian kể từ response generation/validation HTTP.
Source snapshot age = thời gian kể từ lần xác minh dữ liệu nguồn.
~~~

Chúng có thể khác nhau lớn. Khi yêu cầu business hardDeadline, cần truyền **source metadata** qua các tầng; không thay bằng `Date` mới.

## 9. Expires là mốc HTTP, không phải Redis expiry

~~~http
Expires: Sat, 05 Dec 2026 03:05:00 GMT
Date: Sat, 05 Dec 2026 03:00:00 GMT
~~~

HTTP `Expires` là cơ chế biểu đạt thời điểm freshness HTTP; `Cache-Control: max-age` thường ưu tiên khi cùng hiện diện. Đồng hồ/proxy và age semantics cần được xem theo HTTP caching rules. Nó **không có quan hệ tự động** với timestamp expiration của Redis `PEXPIRE/EXPIRE` hoặc `expireAfterWrite` trong Caffeine.

Ví dụ Spring controller trả một `Expires` ở tương lai không có nghĩa Redis entry vừa được giữ lại tới thời điểm đó. Nếu Redis TTL thấp hơn, backend có thể miss/nạp lại trong khi client vẫn tiếp tục trả browser hit response cũ.

## 10. Validators: ETag và Last-Modified

Hai loại validator được dùng trong HTTP conditional requests:

~~~http
ETag: "product-42-v19-json-en"
Last-Modified: Sat, 05 Dec 2026 02:59:12 GMT
~~~

Client có thể gửi:

~~~http
GET /public/products/42 HTTP/1.1
If-None-Match: "product-42-v19-json-en"
~~~

Nếu representation **hiện tại** của resource phù hợp validator theo quy tắc HTTP, origin có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-42-v19-json-en"
Cache-Control: public, max-age=60
Date: Sat, 05 Dec 2026 03:01:00 GMT
~~~

`304` không có response body biểu diễn resource và cho phép cache tái sử dụng body đã giữ với metadata được cập nhật theo quy tắc. Một `304` có thể kéo dài thời gian response được coi fresh **sau khi đã tái xác minh đúng**, chứ không cho phép origin tùy tiện gia hạn snapshot cũ chưa kiểm tra.

### ETag không phải đồng hồ

ETag xác định một representation/version theo semantics validator; nó **không mang thông tin thời gian tự nhiên** nếu ứng dụng không thiết kế như vậy. ETag từ `sourceVersion` chỉ hợp lệ nếu version tăng mỗi khi **representation có thể quan sát được** thay đổi, bao gồm locale, view, schema/serialization hoặc quyền ảnh hưởng nội dung.

### Weak và strong validators

- Strong ETag biểu thị độ tương đương representation mạnh hơn, thường yêu cầu các byte representation tương ứng không thay đổi theo quy tắc HTTP.
- Weak ETag có tiền tố `W/`, dùng cho semantic equivalence khi phù hợp, không áp dụng cho các điều kiện yêu cầu strong comparison như `If-Match`.
- `If-None-Match` có quy tắc so sánh weak với mục đích cache validation, còn conditional mutation dùng semantics khác.

**Không tự viết logic `ifNoneMatch.equals(currentEtag)` cho mọi trường hợp**: header có thể chứa danh sách tag, wildcard `*` và weak validators. Dùng helper/framework HTTP chuẩn hoặc parser đã kiểm thử.

## 11. Vì sao 304 cũng có thể khiến người dùng thấy stale?

~~~text
10:00  DB version 18, Redis cache v18, origin trả ETag "v18".
10:01  DB commit version 19; invalidation Redis thất bại.
10:02  Browser gửi If-None-Match: "v18".
10:02  Controller lấy Redis v18 (stale), so ETag rồi trả 304.
10:02  Browser gia hạn dùng lại body v18 theo HTTP metadata.
~~~

Thay vì làm mới, conditional request đã **xác nhận sai** sự hợp lệ của snapshot cũ. Lỗi gốc là validator được kiểm tra so với một cache không đủ mới, không phải bản thân status `304`.

### Điều kiện để trả 304 đúng

1. Resource/representation **hiện tại** phải được xác định theo freshness/consistency contract.
2. Nếu lấy từ L1/L2, entry phải có **sourceVersion/hardDeadline** phù hợp và không bị invalidate/generation cũ.
3. Nếu contract yêu cầu biết commit hiện tại, phải revalidate với nguồn hoặc một **version/watermark đáng tin**; chỉ thấy L1 hit không đủ.
4. Chỉ sau đó mới đánh giá `If-None-Match`/`If-Modified-Since` và quyết định `304` hay `200`.
5. Headers trên `304` cần phản ánh metadata caching của representation đang hợp lệ; không đặt `max-age` dài hơn phần freshness còn lại nếu có hardDeadline nguồn.

Một `304` đúng là kết quả **revalidation có căn cứ**, không phải shortcut bỏ qua đọc nguồn.

## 12. Chọn một nguồn sự thật về freshness: source version và hardDeadline

Thay vì mỗi tầng coi thời điểm nhận entry là “lúc dữ liệu mới được tạo”, dùng một **CacheEnvelope** đi cùng bản sao:

~~~java
record CacheEnvelope<T>(
    T payload,
    long sourceVersion,
    Instant sourceValidatedAt,
    Instant hardDeadline,
    String representationVersion
) {}
~~~

Ý nghĩa:

- `payload`: dữ liệu trả về, chẳng hạn `ProductDto`.
- `sourceVersion`: version đáng tin của resource tại nguồn, không phải số lần cache hit.
- `sourceValidatedAt`: thời điểm thông tin được xác minh theo hợp đồng nguồn.
- `hardDeadline`: mốc sau đó **không được tiếp tục công bố snapshot là fresh**.
- `representationVersion`: hỗ trợ phân biệt schema/locale/format của HTTP representation; có thể kết hợp vào ETag.

Một bản sao được nạp ở Redis lúc 10:00 với hardDeadline 10:05, rồi promote lên Caffeine lúc 10:04:50, **phải giữ hardDeadline 10:05**, không tự đặt lại thành 10:09:50. Một browser response được tạo lúc 10:04:50 cũng chỉ có thể được advertised fresh **tới hạn 10:05**, trừ khi đã thực sự revalidate nguồn và có metadata mới.

### Không có một hardDeadline duy nhất cho mọi sản phẩm

Ví dụ:

| Dữ liệu | Contract giả định | Cách thiết kế |
| --- | --- | --- |
| Mô tả sản phẩm public | Có thể cũ tối đa 5 phút | Hard age 300s, HTTP TTL ≤ remaining |
| Giá hiển thị chưa đặt hàng | Có thể cũ 30s | Hard age 30s, hoặc no-cache/revalidate |
| Giá để chốt đơn | Phải xác minh tại lúc commit order | Không dùng public HTTP cache để quyết định giá cuối |
| Quyền truy cập/revocation | Không thể chấp nhận stale trong một số thao tác | Private no-store + authorization/source checks |
| Fingerprinted JS/CSS | URL đổi khi nội dung đổi | Long HTTP freshness + immutable nếu đã version URL |

HardDeadline là **chính sách tuổi dữ liệu từ mốc xác minh**, không phải bằng chứng tuyệt đối không có update mới trong khoảng đó. Nếu nghiệp vụ đòi “không được trả version cũ ngay sau mọi commit”, cần **invalidation có bảo đảm, version barrier hoặc revalidation ở nguồn đủ mới** ngoài TTL.

## 13. Công thức phân bổ freshness budget

Giả sử contract cho bản snapshot **được phép giữ tối đa `F=300` giây tính từ lần xác minh nguồn**.

Gọi:

- `t_v` = lúc snapshot được xác minh hợp lệ.
- `D=t_v+F` = hardDeadline.
- `t_r` = lúc ứng dụng chuẩn bị response HTTP.
- `ε` = safety margin cho clock skew, transport delay và thời gian xử lý.

Freshness budget còn lại:

\[
B_{\mathrm{remaining}} =
\max(0,\ D-t_r-\varepsilon)
\]

Nếu muốn browser cache tối đa `B_b=60` giây và shared cache tối đa `B_s=120` giây:

\[
T_{\mathrm{browser}} =
\min(B_b,\ B_{\mathrm{remaining}})
\]

\[
T_{\mathrm{shared}} =
\min(B_s,\ B_{\mathrm{remaining}})
\]

**Ví dụ số:** snapshot xác minh lúc 10:00:00, `D=10:05:00`. App tạo response lúc 10:04:30, còn 30 giây; nếu chưa trừ safety margin, browser chỉ nên được `max-age≤30` và shared cache `s-maxage≤30`, dù cấu hình mặc định là 60/120 giây. Nếu còn 25 giây sau margin, chọn không quá 25 giây.

### Các TTL phải không vượt hardDeadline

Với dữ liệu được lưu qua Redis/Caffeine:

\[
T_{\mathrm{L1,effective}} =
\max(0,\min(T_{\mathrm{L1,configured}},D-t_{\mathrm{put}}))
\]

\[
T_{\mathrm{L2,effective}} =
\max(0,\min(T_{\mathrm{L2,configured}},D-t_{\mathrm{put}}))
\]

Đây là giới hạn thời hạn entry **khi đặt vào tầng cache**; khi đọc, vẫn phải kiểm tra version và hardDeadline nếu correctness quan trọng. TTL của provider không bảo đảm mọi cập nhật/transaction được nhận biết.

### Không cộng nhầm TTL như chuỗi thời gian độc lập

Giả sử browser `max-age=30` và CDN `s-maxage=120`. Theo HTTP caching chuẩn, `Age` của response tăng khi ở shared cache, vì vậy browser nhận từ CDN **không tự bắt đầu một tuổi response hoàn toàn mới**. Không đơn giản kết luận tuổi cuối bằng `120+30` cho một response được chuyển tiếp đúng chuẩn. Vấn đề xuất hiện khi **một origin/gateway tái tạo response từ snapshot cũ và đặt Date/TTL mới**, hoặc tầng trung gian xử lý Age/metadata sai, làm “trẻ hóa” dữ liệu.

## 14. Ví dụ Java: tính TTL còn lại an toàn

Một helper độc lập với Spring:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class FreshnessBudget {
    static long remainingSeconds(
            Instant hardDeadline,
            Clock clock,
            Duration safetyMargin) {
        Instant nowWithMargin = clock.instant().plus(safetyMargin);
        Duration remaining = Duration.between(
            nowWithMargin, hardDeadline);
        // Không round up một phần giây thành thêm một giây freshness.
        return Math.max(0, remaining.getSeconds());
    }

    static long cappedSeconds(long remaining, long configuredMax) {
        return Math.min(Math.max(0, remaining),
                        Math.max(0, configuredMax));
    }
}
~~~

Code minh họa giả định `hardDeadline` hợp lệ, `safetyMargin` không âm và không gây overflow thời gian; production phải validate tham số. `Duration.getSeconds()` giữ số giây nguyên và trong trường hợp duration dương sẽ không round up; với duration âm, kết quả vẫn bị clamp về 0.

### Bảng tính với hardDeadline 10:05

| Lúc chuẩn bị response | Tuổi snapshot | Budget còn lại (chưa margin) | HTTP max-age hợp lệ nếu default=60 |
| --- | --- | --- | --- |
| 10:00:00 | 0s | 300s | 60s |
| 10:02:00 | 120s | 180s | 60s |
| 10:04:30 | 270s | 30s | 30s |
| 10:04:55 | 295s | 5s | 5s |
| 10:05:00 | 300s | 0s | Không phục vụ như fresh |

Điểm cuối quan trọng: khi budget bằng 0, **không thể chỉ đặt `max-age=0` rồi trả một bản stale như thể hợp lệ**. Phải tái xác minh/reload nguồn, dùng stale response chỉ trong chính sách stale grace đã được phép, hoặc trả lỗi theo hợp đồng.

## 15. Spring MVC: xây HTTP response theo tuổi dữ liệu

Ví dụ controller dành cho **public catalog** có contract cho phép cache:

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/public/products")
class PublicProductController {
    private final ProductReadService products;
    private final Clock clock;

    PublicProductController(ProductReadService products, Clock clock) {
        this.products = products;
        this.clock = clock;
    }

    @GetMapping("/{id}")
    ResponseEntity<ProductDto> get(@PathVariable long id) {
        // readValidated() bắt buộc từ chối expired/stale metadata.
        CacheEnvelope<ProductDto> entry = products.readValidated(id);

        long remaining = FreshnessBudget.remainingSeconds(
            entry.hardDeadline(), clock, Duration.ofSeconds(2));
        if (remaining <= 0) {
            // Không phát ra 200 stale chỉ vì có DTO trong cache.
            throw new FreshnessUnavailableException();
        }

        long browserTtl = FreshnessBudget.cappedSeconds(remaining, 30);
        CacheControl cc = CacheControl
            .maxAge(Duration.ofSeconds(browserTtl))
            .cachePublic();

        return ResponseEntity.ok()
            .cacheControl(cc)
            .eTag(products.etagFor(entry))
            .body(entry.payload());
    }
}
~~~

`ProductReadService`, `FreshnessUnavailableException` và `etagFor` là abstraction minh họa; cần implement xác minh source version, serializer/representation và exception mapping. API cụ thể của `CacheControl`, `ResponseEntity` phụ thuộc phiên bản Spring, nên compile/integration test theo dependency thực tế.

### Shared cache TTL

Ở endpoint public có CDN, nếu cần cấu hình `s-maxage` riêng, dùng API Spring hoặc thêm `Cache-Control` header sau khi kiểm tra phiên bản API; không tạo **hai header mâu thuẫn** với giá trị khác nhau mà chưa biết cách proxy parse. Một định dạng mong muốn có thể là:

~~~http
Cache-Control: public, max-age=30, s-maxage=90
~~~

Nhưng cả 30 và 90 đều phải bị **cap bởi thời gian freshness thực còn lại** của snapshot. Mỗi route/representation nên có một nơi quyết định policy, tránh controller và gateway cùng đặt lại TTL mâu thuẫn.

### Không đưa header cache ở khắp nơi bằng default filter tùy tiện

Nếu global filter thêm `Cache-Control: public, max-age=600` vào mọi response, nó có thể vô tình biến trang hồ sơ, session hoặc giá giao dịch thành nội dung đủ điều kiện caching ở shared proxy. Quyết định public/private và TTL theo **contract endpoint**, rồi test header cuối cùng sau mọi filter, interceptor, API gateway và CDN.

## 16. Spring Cache: backend TTL vẫn cấu hình độc lập

Trong ứng dụng dùng Caffeine L1:

~~~java
Cache<ProductKey, CacheEnvelope<ProductDto>> l1 =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .build();
~~~

Redis L2 bằng Spring Data Redis:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(2))
        .computePrefixWith(name -> "app:v2:" + name + "::")
        .disableCachingNullValues();

RedisCacheManager manager = RedisCacheManager
    .builder(connectionFactory)
    .cacheDefaults(config)
    .build();
~~~

**Hai cấu hình này không tự tạo read-through multi-level cache.** `CompositeCacheManager` chủ yếu chọn một cache từ các managers theo tên, không tự thực hiện L1 → L2 → source rồi populate cả hai. Muốn hai tầng cần cache adapter/service rõ ràng.

### Chỗ dễ xung đột

- `Caffeine expireAfterWrite(30s)` có thể expire trước HTTP `max-age(300s)`; client tiếp tục dùng response cũ trong khi server đã load được bản mới.
- `Redis entryTtl(2m)` có thể tồn tại quá một hardDeadline còn 20 giây nếu ứng dụng promote entry có metadata cũ và không kiểm tra.
- `CacheManager` có TTL chung cho mọi entry; **per-entry remaining TTL** có thể cần `Expiry`/custom adapter hoặc kiểm tra hardDeadline ngay khi đọc.
- Backend invalidate sau commit **không tự gửi purge** tới CDN/browser.
- Backend cache hit có thể che DB update bị bỏ lỡ nếu app dựa vào TTL mà không có version barrier.

Vì thế, đừng chỉ so sánh `max-age ≤ Redis TTL` hoặc `Caffeine TTL ≤ Redis TTL`. Những bất đẳng thức này có thể phù hợp cho tối ưu một số đường, nhưng **không chứng minh freshness** nếu thời điểm source validation không được bảo toàn.

## 17. Chọn TTL cho từng loại endpoint

| Endpoint / resource | HTTP policy khởi đầu đáng cân nhắc | Backend cache | Rủi ro chính |
| --- | --- | --- | --- |
| `GET /public/catalog` thay đổi theo phút | Public, max-age ngắn, s-maxage phù hợp hard budget, ETag | Caffeine/Redis với version + TTL | CDN/browser stale sau cập nhật |
| `GET /public/products/{id}` | Public có thể cache theo contract, revalidate ETag | Product version/hardDeadline | 304 xác nhận nhầm Redis stale |
| `GET /me/profile` | `private, no-store` nếu nhạy cảm | Nếu backend cache, key/permission scope và invalidation riêng | Data leak / quyền bị thu hồi |
| `GET /account/balance` | Thường `no-store` + source consistency theo nghiệp vụ | Không dựa cache để quyết định số dư chốt | Stale financial data |
| `GET /search?q=...` | Ngắn/conditional hoặc không public nếu personalized | Admission, canonical query key, dependency | Cardinality cao, query membership |
| `GET /assets/app.3f7a.js` | Public, max-age dài, immutable với URL fingerprint | CDN/static storage, không cần Redis DTO | Deploy reuse URL cho content mới |
| `GET /permissions` | Thường private no-store/revalidate theo contract | Version/authorization checks | Revocation không hiệu lực |

Đây là **gợi ý thiết kế**, không phải hướng dẫn bắt buộc. Hợp đồng của từng sản phẩm, dữ liệu cá nhân và quy định tổ chức có thể khắt khe hơn. Khuyến nghị quan trọng nhất: **endpoint có quyền/người dùng khác nhau không được mặc định dùng chung HTTP cache key/public cache**.

## 18. Vary: một URL không nhất thiết là một representation

Một response có thể thay đổi theo `Accept-Language`:

~~~http
Vary: Accept-Language
Cache-Control: public, max-age=60
ETag: "product-42-en-v19"
~~~

Nếu request tiếng Việt:

~~~http
Accept-Language: vi
~~~

thì response có thể mang ETag riêng `"product-42-vi-v19"`. Shared/browser cache dùng `Vary` để biết những request headers nào ảnh hưởng lựa chọn cached representation.

### Những trường ảnh hưởng cache key

- `Accept-Language` hoặc ngôn ngữ trong URL.
- `Accept` (JSON/HTML hoặc dạng representation khác).
- Tenant/market/currency/region khi làm thay đổi nội dung.
- Authorization/permission scope nếu kết quả cá nhân hóa.
- Query parameters, path version và canonical URL.

`Vary` **không thay thế authorization** và cũng không bảo đảm CDN cấu hình key đúng trong mọi deployment. Với response phụ thuộc user/secret, thường an toàn hơn khi dùng `private, no-store` thay vì thử tạo shared cache key chứa raw bearer token hoặc cookie.

### Cookie và Authorization không tự bảo vệ khỏi cache sai

Đừng suy “có `Set-Cookie` hoặc request có `Authorization` thì mọi CDN chắc chắn không lưu”. HTTP caching có các quy tắc cho authenticated requests và các directive có thể cho phép shared storage trong những điều kiện nhất định; cấu hình CDN còn có thể can thiệp. Phải test đường **user A → shared proxy → user B**, không chỉ assert header ở controller.

## 19. Immutable + URL versioned: trường hợp TTL dài hợp lý

Nếu file tĩnh được phát qua URL có content fingerprint:

~~~text
/assets/main.82f3c5.js
/assets/main.91a7d2.js
~~~

thì deploy file mới tạo **URL khác**. Những resource này có thể dùng HTTP policy dài:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

**Điều kiện quan trọng:** không tái sử dụng URL cũ cho byte nội dung khác. Nếu đường dẫn chỉ là `/assets/main.js` nhưng file bị overwrite ở mỗi deploy, TTL một năm có thể giữ ứng dụng lỗi hàng tháng. Đây là mẫu khác hoàn toàn với `/products/42` thường thay đổi dưới cùng URL.

Không đem chính sách immutable của asset hashed áp sang endpoint dynamic chỉ để tăng hit rate.

## 20. Cache public và conditional revalidation khác nhau với dữ liệu theo user

Một cách phân tầng policy:

~~~text
Public, versioned, low-risk:
  Browser/CDN có thể cache, HTTP validator có thể giảm payload.

Personalized nhưng có thể cache riêng:
  Browser private cache theo contract, luôn revalidate khi cần.

Security/financial sensitive:
  Không store ở HTTP cache theo policy bảo thủ;
  backend nếu có cache phải áp quyền/version nhất quán.
~~~

Ngay cả `private, no-cache` vẫn cho phép browser giữ content và revalidate, khác `private, no-store`. Với quyền bị thu hồi, body có thể đã nằm ở cache riêng; quyết định lựa chọn phải dựa trên privacy/threat model, không chỉ độ trễ.

**Một endpoint trả tài liệu cá nhân không trở thành public chỉ vì ETag giống giữa hai user.** Dùng cache key/authorization isolation và headers tương thích với rủi ro dữ liệu.

## 21. HTTP conditional GET: thứ tự xử lý đúng

~~~mermaid
flowchart TD
    R[GET /products/42 với If-None-Match] --> A[Authorize / xác định representation]
    A --> B[Đọc cache envelope / revalidate nguồn nếu cần]
    B --> C{Version/hardDeadline đủ đúng?}
    C -->|Không| D[Revalidate hoặc load từ nguồn đủ mới]
    D --> E{Nguồn hợp lệ?}
    E -->|Không| X[Error/fallback theo contract]
    E -->|Có| F[Representation + ETag hiện tại]
    C -->|Có| F
    F --> G{HTTP condition phù hợp?}
    G -->|Có| H[304 với metadata cache đúng]
    G -->|Không| I[200 với body và metadata đúng]
~~~

Phải xác định **representation hiện tại và quyền truy cập** trước khi quyết định trả `304`. Nếu không, kẻ không có quyền có thể suy sự tồn tại/version resource qua validator, hoặc browser được xác nhận lại một body đã không còn hợp lệ.

### Ưu tiên If-None-Match và If-Modified-Since

Theo conditional HTTP semantics, `If-None-Match` thường được ưu tiên hơn `If-Modified-Since` khi cả hai xuất hiện cho GET/HEAD. Không được chỉ kiểm tra timestamp làm tròn tới giây nếu update xảy ra nhanh trong cùng giây; ETag dựa trên version representation rõ ràng thường dễ kiểm soát hơn.

### Không dùng ETag như source version nếu nó không thực sự biểu diễn version

Một ETag tạo bằng hash của output JSON có thể giúp so representation đã serialize, nhưng để **biết output hiện tại có đổi**, ứng dụng vẫn phải kiểm tra nguồn/version theo freshness contract. `ShallowEtagHeaderFilter` của Spring có thể tạo ETag từ nội dung response sau khi xử lý, nhưng **không tự bảo đảm data được đọc từ Redis đã mới** và không thay thế version-based invalidation.

## 22. Invalidation sau commit: không thể chỉ xóa Redis

Luồng ghi sản phẩm:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Spring App A
    participant DB as Database
    participant R as Redis L2
    participant B as App B / Caffeine L1
    participant C as CDN / Browser
    U->>A: PUT price 149000
    A->>DB: UPDATE product v19
    DB-->>A: COMMIT OK
    A->>R: DEL product key
    A-->>B: publish invalidation v19
    A-->>C: CDN purge/tag invalidation nếu có
    A-->>U: committedVersion=19
    Note over C: Browser copy có thể còn fresh tới max-age
~~~

Các bước xóa mỗi tầng không atomic với database. Ghi DB v19 rồi `DEL` Redis/emit Pub/Sub/purge CDN có thể gặp lỗi ở bất kỳ bước nào. Nếu một event mất, L1 hoặc edge có thể stale. Browser cache ngoài quyền quản lý trực tiếp của server **không phải** key-value store có thể xóa đồng loạt bằng Redis `DEL`.

### Ba lớp invalidation cần phân biệt

1. **Business/source commit:** bản nguồn v19 có thực sự commit và có source version.
2. **Server cache invalidation:** Redis và mọi JVM Caffeine holder được thông báo hoặc kiểm tra version.
3. **HTTP edge/client:** CDN purge, shortened max-age, revalidation, URL versioning và browser behavior.

Nếu contract yêu cầu ngay sau commit **mọi client** thấy v19, một response đã phát `max-age=600` trước đó là không tương thích. Cần thiết kế **trước khi phát response**: không public cache dài cho dữ liệu đổi nhanh/nhạy cảm, hoặc đưa version vào URL và có đường kiểm tra nguồn đáng tin.

### After-commit không tự bảo đảm delivery bền

Spring `@TransactionalEventListener(phase = AFTER_COMMIT)` giúp không phát từ transaction chưa commit, nhưng crash sau commit trước purge vẫn có thể làm mất thao tác. Khi không được bỏ sót event, cân nhắc **transactional outbox/CDC + reliable delivery + reconciliation**. Event cần tenant, aggregate/version, affected groups và phải chống loader cũ hoàn tất muộn.

## 23. CDN purge và hard deadline: hai công cụ khác nhau

CDN có thể purge theo URL, tag hoặc pattern tùy nhà cung cấp. Purge là công cụ **giảm stale window**, nhưng không bảo đảm mọi browser đã xóa bản copy.

| Công cụ | Tác động | Giới hạn |
| --- | --- | --- |
| `Cache-Control: max-age` ngắn | Giới hạn browser freshness | Tăng revalidation/fetch |
| `s-maxage` ngắn | Giới hạn shared cache freshness | Tăng traffic origin |
| CDN purge URL | Xóa response ở edge được quản lý | Propagation delay, API errors, không xóa browser |
| CDN surrogate-key/tag purge | Xóa nhóm kết quả dẫn xuất nếu provider hỗ trợ | Phải gắn tag đúng, phụ thuộc provider |
| ETag/conditional GET | Giảm payload khi xác minh representation chưa đổi | Không bắt client revalidate trong freshness window |
| URL content versioning | Resource mới có URL mới | Không áp dụng trực tiếp URL dynamic không có version |
| Redis/Caffeine invalidation | Server nạp lại version mới | Không điều khiển HTTP cached copy |
| Read-your-writes version barrier | Chặn origin trả thấp hơn commit version | Không chạy nếu browser trả fresh cache hit |

Nếu `max-age=0` và revalidation luôn tới origin có source version đúng, browser có thể nhận thay đổi ngay ở lần dùng sau; nhưng CDN cũng phải không xác nhận stale `304`. Với dữ liệu nhạy cảm, **private/no-store** có thể đơn giản hơn hệ thống purge phức tạp.

## 24. Lỗi dual-write: Redis đã xóa nhưng CDN purge thất bại

~~~text
T1 DB commit product v19.
T2 DEL Redis L2 thành công.
T3 App B Caffeine L1 bị invalidated.
T4 CDN purge timeout hoặc một edge chưa áp dụng.
T5 GET từ user được CDN trả v18.
~~~

T5 **không mâu thuẫn** với test Redis đã miss. Đường request thậm chí chưa đi tới Redis.

### Thiết kế theo hợp đồng

- Với public data chấp nhận stale giới hạn: đặt `s-maxage` trong cửa sổ được phép và coi purge là **fast path**, không phải bảo đảm correctness duy nhất.
- Với dữ liệu cần tức thời sau commit: đừng cho shared/browser cache dùng mà không xác minh; cân nhắc `no-store` hoặc source version validation.
- Với outbox/purge retry: event có ID/idempotency, đo outcome; retry purge phù hợp nhưng **không mặc định browser biết purge**.
- Với nhiều CDN/regions: test riêng propagation; request trực tiếp origin không chứng minh tất cả edges đã hết bản cũ.

### Bẫy 304 sau purge

Ngay cả khi CDN purge URL, request sau có `If-None-Match: "v18"` vẫn có thể nhận `304` sai nếu Spring lấy stale Redis v18 để so tag. Purge và conditional validation phải dựa trên **nguồn version/generation đáng tin**.

## 25. Stale repopulation lan thành HTTP cached response mới

~~~text
10:00  Loader A bắt đầu đọc DB product v18.
10:01  Writer B commit v19, invalidate Redis/Caffeine/CDN.
10:01  Loader A hoàn tất chậm, ghi v18 vào Redis.
10:01  Spring App C đọc v18, tạo HTTP 200 mới.
10:01  Spring đặt Date mới và max-age=300.
10:06  Browser/CDN vẫn có thể coi response v18 fresh.
~~~

Một bản stale đã được **nhân rộng dưới HTTP Date/TTL mới**. Chặn stale repopulation phải diễn ra **trước khi phát HTTP caching metadata**.

### Cần bảo vệ cả cache publish và response

- Loader bắt đầu ở generation cũ **không thể publish** sau invalidation, hoặc phải revalidate.
- Cache write cần sourceVersion comparison **nguyên tử** khi có concurrent writers.
- L1 không nhận version thấp hơn watermark mà node đã biết.
- Controller chỉ phát HTTP max-age còn lại nếu payload còn hợp lệ.
- Conditional `304` không được xác nhận v18 khi v19 là mốc bắt buộc.

**Single-flight theo key** giảm tải nguồn trùng, **không tự bảo đảm** loader đang tính version mới. Distributed lock/lease cũng cần fencing.

## 26. HTTP revalidation không đồng nghĩa source revalidation

Một browser revalidate khi HTTP response stale:

~~~text
Browser giữ response v18.
Browser -> GET If-None-Match: "v18".
Spring -> Redis L2 HIT v18, TTL còn 10 giây.
~~~

Nếu nghiệp vụ vẫn cho phép v18 tới hardDeadline, app có thể đúng khi trả `304`. Nhưng nếu DB đã commit v19 và request có `minVersion=19`/contract mạnh, **Redis hit v18 không đủ**, và `304` có thể sai.

### Hai nghĩa của “revalidation”

1. **HTTP revalidation:** origin xác định representation chưa đổi theo validator client.
2. **Source revalidation:** app xác minh cache entry đáp ứng source version/freshness contract.

HTTP revalidation không luôn phải query DB nếu có nguồn version/generation đáng tin khác, nhưng origin phải có đủ căn cứ. Cache hit không mang metadata đáng tin **không chứng minh** DB chưa đổi.

### If-Match cho conditional writes

PUT/PATCH có thể dùng `If-Match` với strong ETag để tránh lost update. Nếu precondition không thỏa, trả lỗi theo HTTP semantics (chẳng hạn `412 Precondition Failed`). Cơ chế này kiểm tra **trước khi thay đổi nguồn**, không thay thế TTL của GET. Không dùng weak validator như strong trong `If-Match`.

## 27. HEAD và 304: không có body vẫn phải có metadata đúng

### HEAD

`HEAD` trả những metadata tương ứng với GET theo quy tắc HTTP mà không truyền body. Nó có thể kiểm tra thông tin resource và ảnh hưởng cache metadata. Đừng implement HEAD bằng đường code trả ETag cũ mà không kiểm tra version chỉ vì “không gửi body”.

### 304 Not Modified

`304` không có representation body, nhưng nên mang metadata giúp cache cập nhật entry, như `Date`, `ETag` và `Cache-Control` phù hợp. **Quyết định representation còn giống validator client phải được chứng minh trước** khi chọn status.

### 200 với body mới

Khi source version đổi, trả `200` với body và ETag mới. Nếu locale/currency/content negotiation thay đổi representation, `ETag` và `Vary` phải đủ để không trộn những biến thể khác nhau.

## 28. 404 và negative caching: một tầng dễ bỏ sót

404 có thể được HTTP cache lưu theo semantics hoặc proxy policy:

~~~text
T1 GET /public/products/999 -> 404 được browser/CDN giữ.
T2 A INSERT product 999, DB commit.
T3 Redis negative cache được invalidated.
T4 Browser/CDN vẫn trả 404 cũ, không gửi request Spring.
~~~

- Với resource có thể xuất hiện nhanh sau INSERT, kiểm soát **HTTP caching policy của 404** riêng, không chỉ TTL Redis negative entry.
- Phân biệt `NOT_FOUND` được nguồn xác minh với `503`/timeout/Redis error; không cache lỗi tải thành “không tồn tại”.
- `404`, `410`, redirects và status codes khác có caching rules riêng; không mặc định mọi error đều không cache hoặc đều cache.
- Với dữ liệu phụ thuộc quyền, response lỗi có thể tiết lộ existence; dùng `private, no-store` nếu policy yêu cầu.
- Nếu proxy giữ 404 trong freshness window, `INSERT` không tự xóa nó; cần purge/revalidation/TTL đủ ngắn.

### Đừng biến 503 thành dữ liệu âm tính

~~~text
Redis timeout -> loader lỗi -> controller trả 503.
Một CDN cache generic error statuses có thể giữ response lỗi
nếu không kiểm soát caching policy đúng.
~~~

Lỗi hạ tầng phải được phân loại rõ, không được chuyển thành `ABSENT`/`EMPTY`. Khi test INSERT/DELETE, đo cả negative application caches lẫn HTTP cached 404.

## 29. stale-if-error phải có biên giới nghiệp vụ

Shared cache có thể phục vụ stale trong một số lỗi nếu `stale-if-error` và cấu hình cho phép. Đây là lựa chọn **tăng availability** với catalog ít nhạy cảm, nhưng nguy hiểm cho giá/stock cần đúng tại thời điểm giao dịch.

~~~text
Public catalog:
  Fresh tới tuổi 60 giây.
  Cho phép stale-if-error thêm cửa sổ có giới hạn.
  Hard business deadline phải xét toàn bộ tuổi được phục vụ.

Checkout:
  Giá và tồn kho phải xác minh tại lúc tạo giao dịch.
  Không lấy stale CDN response làm giá chốt đơn.
~~~

Nếu hardDeadline từ source validation là 90 giây nhưng config `max-age=60, stale-if-error=120` có thể cho stale tới tuổi 180 giây: policy đã **mâu thuẫn**. Cần rút grace, giảm tuổi fresh hoặc tắt stale-serving.

Timeout mạng, origin unreachable, 5xx, `must-revalidate` và cấu hình CDN có thể tác động khác nhau lên stale serving. **Kiểm thử proxy/CDN thực**, không suy behavior chỉ từ String header Spring phát ra.

## 30. Cache stampede tại ranh giới HTTP và ứng dụng

Khi nhiều browser responses cùng hết hạn, CDN có thể tạo nhiều revalidations; nếu L1/L2 đồng thời miss, DB chịu tải:

~~~mermaid
flowchart LR
    U[10.000 browser reads] --> C[CDN revalidation]
    C --> A[Spring 20 JVM]
    A --> L1[Caffeine MISS]
    L1 --> L2[Redis MISS]
    L2 --> D[(Database)]
~~~

| Biện pháp | Phạm vi bảo vệ |
| --- | --- |
| Staggered refresh/TTL jitter khi phù hợp | Nhiều keys expire đồng loạt |
| CDN request collapsing | Trùng HTTP revalidation cùng cache key tại edge |
| `stale-while-revalidate` nếu contract cho phép | Giảm latency trong stale grace |
| Caffeine single-flight | Trùng backend load cùng key trong một JVM |
| Redis shared L2 | Nhiều JVM reuse value đã nạp |
| Distributed coordination | Giảm duplicate source loads giữa JVM với lease/fencing |
| Source semaphore/rate budget | Nhiều distinct keys miss |
| Retry budget/circuit breaker | Ngăn retries khuếch đại lỗi Redis/DB |

Không cho `stale-while-revalidate` tự hợp thức hóa response quá hardDeadline. CDN coalesce một URL cũng không hạn chế hàng nghìn URL/tenant/query keys khác nhau.

### TTL jitter và hard freshness

Với business limit 300 giây, subtractive jitter `240..300` dàn expiry mà không vượt hạn. Additive jitter `300..360` có thể tạo entry quá deadline nếu policy không cho phép. Với HTTP phải xét `Age` và revalidation rules, không tạo response “trẻ lại” từ snapshot cũ.

## 31. HTTP revalidation: giảm byte chứ không luôn giảm source work

Một browser gửi conditional request:

~~~http
GET /public/products/42 HTTP/1.1
If-None-Match: "product-42-v19-json-vi"
~~~

Nếu origin có nguồn version authoritative rẻ, `304` có thể **giảm payload và serialization** đáng kể. Nhưng nếu muốn biết DB đang v19 hay v20 mà vẫn phải truy vấn DB, số lượt source checks có thể **không giảm** cùng tỷ lệ 304.

| Metric | Ý nghĩa |
| --- | --- |
| HTTP `200`/`304` rate | Tỷ lệ conditional revalidation không phải gửi body |
| Response bytes/network egress | Chi phí truyền tải |
| Source version checks/s | Có bao nhiêu lượt xác minh source/DB |
| Caffeine L1/Redis L2 hit rates | Có thật giảm source load không |
| HTTP p95/p99 | Revalidation có làm client chậm hơn không |
| Stale validator rejects | Có tránh `304` trên version đã bị invalidated không |

`304` trả rẻ nhưng xác nhận sai Redis stale là **không đạt correctness**. `200` từ nguồn mới có thể tốn byte hơn nhưng đúng.

## 32. Header từ gateway/filter có thể ghi đè policy

Giả sử controller phát:

~~~http
Cache-Control: private, no-store
~~~

nhưng gateway có rule:

~~~text
All GET /api/* -> force public max-age=300 at CDN.
~~~

Response cuối có thể khác ý định service, gây nguy cơ lộ dữ liệu giữa users nếu cache key thiếu authorization scope. Ngược lại, filter thêm `no-store` cho mọi route làm public CDN không hit, tăng tải Redis/DB.

### Kiểm tra response cuối ở đúng hop

1. **Spring controller/filter:** header sau xử lý cuối là gì?
2. **Ingress/reverse proxy:** có override/strip/add `Cache-Control`, `Age`, `ETag`, `Vary`?
3. **CDN:** cache key, TTL override, authenticated path, status policy và purge semantics?
4. **Browser:** có trả từ memory/disk HTTP cache, không gửi request ra mạng?

Một unit test chỉ assert `ResponseEntity.getHeaders()` **không chứng minh** edge policy đã đúng. Cần HTTP integration test qua đường thực.

## 33. DevTools và curl: mỗi công cụ quan sát một tầng

Kiểm tra HTTP headers tại origin:

~~~bash
curl -i http://localhost:8080/public/products/42
curl -i -H 'If-None-Match: "product-42-v19-json-vi"' \
  http://localhost:8080/public/products/42
~~~

`curl` thông thường **không giữ browser HTTP cache giữa các lần gọi**. Hai lệnh liên tiếp không chứng minh browser sẽ revalidate như production. Muốn kiểm tra browser cache phải dùng browser hoặc client có HTTP caching behavior thực.

### Quan sát đường CDN

Qua URL có CDN, ghi:

~~~text
HTTP status: 200 / 304 / lỗi.
Cache-Control, Age, Date, ETag, Vary.
Version trong response body nếu có.
CDN-specific cache status khi được provider cung cấp.
Origin request count cùng cửa sổ.
~~~

CDN-specific status là debug metadata, **không phải bằng chứng duy nhất**. CDN có thể HIT và Spring không thấy request; đó là hành vi bình thường của HTTP caching, nhưng là thách thức khi kiểm tra source freshness.

### Request Cache-Control: no-cache từ client

Một client có thể yêu cầu revalidation theo semantics của request directive:

~~~http
Cache-Control: no-cache
~~~

Điều này không bảo đảm một proxy misconfigured luôn hành xử đúng, và cũng không có nghĩa controller phải xóa Redis. Nó giúp phân biệt **đường cached HTTP** và **đường có revalidation HTTP**, vẫn phải kiểm tra source version ở backend theo contract.

### Disable cache trong DevTools

Chế độ “Disable cache” trong browser DevTools hữu ích khi thử network path nhưng **không đại diện cho người dùng bình thường**. Test một lượt cache như production, một lượt bypass/revalidate để định vị bản stale ở browser, CDN hay app.

## 34. Cache key, Vary và response phiên bản khác nhau

Một API nhận cùng URL nhưng có nhiều representation:

~~~text
GET /products/42 Accept-Language: vi
  -> Tên sản phẩm tiếng Việt, ETag "p42-v19-vi".

GET /products/42 Accept-Language: en
  -> Tên sản phẩm tiếng Anh, ETag "p42-v19-en".
~~~

Nếu server đặt `Vary: Accept-Language` nhưng Redis L2 key chỉ là `product:42` và lưu sẵn DTO/rendered JSON theo locale, vấn đề vẫn có thể xảy ra **bên trong** ứng dụng. Ngược lại, Redis key đã phân biệt locale nhưng CDN cache key bỏ qua `Vary` cũng có thể trộn representation **bên ngoài** ứng dụng.

### Hai phạm vi key cần song song

- **Application cache key:** tenant, ID, locale/market, schema, permission scope và các yếu tố ảnh hưởng kết quả.
- **HTTP cache key:** URL, method phù hợp, những request headers theo `Vary` và CDN configuration; không trộn người dùng riêng tư.

Nếu chỉ cache **raw domain product độc lập locale** trong Redis, việc localization có thể được thực hiện sau cache hit; lúc đó Redis key không nhất thiết cần locale. Nhưng **ETag** phải phản ánh output representation thực tế, không chỉ domain product version.

### Không biến token thành cache key

Tránh gắn raw `Authorization`/cookie/token/PII vào Redis keys, CDN debug logs hay metric labels. Với response theo user, thường chọn private/no-store và ranh giới auth đơn giản hơn shared cache với key phức tạp dễ sai.

## 35. Đo lường: đừng chỉ xem Redis hit rate

Một service có thể có Redis hit rate 99% mà user vẫn thấy response cũ vì **browser HTTP hit**; hoặc CDN hit rate 98% nhưng số lần source revalidation quá lớn khi expiry đồng loạt.

| Metric | Nguồn | Câu hỏi trả lời |
| --- | --- | --- |
| Browser memory/disk cache hit | Browser/RUM/devtools test | Có request nào **không ra mạng** không? |
| CDN shared cache hit/miss/expired | CDN/proxy | Edge có phục vụ bản cũ không? |
| CDN `Age` p50/p95/p99 | Response observation | Response HTTP đã sống bao lâu tại edge? |
| HTTP response `200`/`304` | Ingress/app/CDN | Conditional validation giảm bao nhiêu body bytes? |
| `Cache-Control` policies by route | HTTP integration tests | Có nhầm public/private/no-store không? |
| L1 Caffeine hit/miss/eviction | JVM metrics | Có bao nhiêu request còn xuống L2? |
| L2 Redis hit/miss/expiration/eviction | Redis/client metrics | L1 miss có reuse được Redis không? |
| `origin_loads_total` | Repository adapter/DB | Cache thật sự giảm bao nhiêu DB calls? |
| `source_version_check_total` | Version service | 304 có cần nhiều DB checks không? |
| `cache_envelope_age_seconds` | L1/L2 read adapter | Source snapshot đã được xác minh bao lâu? |
| `freshness_remaining_seconds` | Controller/policy | Response có được cấp quá nhiều max-age không? |
| `stale_version_reject_total` | RYW/validator path | Có hit cũ bị chặn đúng không? |
| `invalidation_applied_total` | Redis/Caffeine/CDN pipeline | Mỗi tầng có nhận thao tác sau commit không? |
| `cdn_purge_failures_total` | Publisher/purge relay | Purge có rơi vào dual-write gap không? |
| HTTP p95/p99, 5xx, bytes | Gateway/application | Revalidation có làm SLO xấu hơn không? |
| JVM CPU/GC, Redis RSS/CPU | Runtime metrics | Thêm cache có đang tăng resource cost không? |

### Không nhầm mẫu số hit rate

Gọi:

- `Q` là tổng lượt đọc của user.
- `h_B` là tỷ lệ browser tự phục vụ mà không gửi network request.
- `h_C` là tỷ lệ CDN HIT trong số request đã ra mạng.
- `h_1` là tỷ lệ L1 HIT trong số request đến Spring.
- `h_2` là tỷ lệ L2 HIT trên số L1 miss.

Trong mô hình đơn giản (mỗi miss tạo một source call, không retry/coalescing/conditional checks):

\[
Q_{\mathrm{DB}} =
Q(1-h_B)(1-h_C)(1-h_1)(1-h_2)
\]

Đây là **mô hình ước lượng**, không phải công thức chính xác khi có `304`, background refresh, TTL jitter, multiple representations, retries hoặc một số request không sử dụng cache. Dù vậy nó giải thích vì sao một Redis-level hit rate riêng lẻ không nói hết chi phí nguồn và độ mới.

### Freshness cần được đo riêng hiệu năng

Một response HTTP có `Age=20` nhưng source snapshot đã cũ 240 giây. Đo `Age` thôi sẽ đánh giá sai. Cần đo version/hardDeadline ở origin và có thể dùng **test-only debug headers** (không chứa PII) để so:

~~~http
X-Test-Source-Version: 19
X-Test-Snapshot-Age-Seconds: 240
X-Test-Cache-Tier: redis
~~~

Các header `X-Test-*` chỉ minh họa cho môi trường test; đừng công bố internal identifiers/metadata nhạy cảm ra public production response. Chỉ số freshness trong APM hoặc test harness cũng phải tính đến clock skew và snapshot validation semantics.

## 36. Test tích hợp: phải đi qua HTTP cache thật

Một topology test đáng tin:

~~~mermaid
flowchart LR
    T[Browser test / HTTP cache-capable client] --> P[CDN emulator / reverse proxy]
    P --> A[Spring Boot A]
    P --> B[Spring Boot B]
    A --> L1A[(Caffeine L1 A)]
    B --> L1B[(Caffeine L1 B)]
    A --> R[(Redis L2)]
    B --> R
    A --> DB[(PostgreSQL DB)]
    B --> DB
~~~

### Nguyên tắc

- Dùng hai **JVM/container** nếu muốn kiểm chứng local cache invalidation nhiều instance; không thay bằng hai threads trong cùng context.
- Dùng **một HTTP caching proxy thực** hoặc test environment mô phỏng đúng HTTP semantics, không chỉ fake response header.
- Browser/client phải có caching behavior thật; `curl` mặc định không giữ browser cache.
- Mỗi test run có namespace/fixture riêng; không dùng Redis hay CDN production.
- Lưu response status, body/version, `Age`, `Cache-Control`, `Date`, `ETag`, `Vary` và origin request counts.
- Kiểm thử cả đường **qua CDN** và **đi thẳng origin** để định vị stale ở tầng nào.

### Không đánh đồng test hiện header với test hiệu lực

Một test `@WebMvcTest` assert `Cache-Control: max-age=60` hữu ích, nhưng chỉ chứng minh Spring controller đã đặt header. Nó không biết CDN override sang 600, browser có fresh cached copy, hay Redis chứa source snapshot quá hardDeadline.

### Tạo đồng hồ có thể kiểm soát

Trong service code, inject `Clock`/ticker khi phù hợp để kiểm thử phép tính remaining TTL không phụ thuộc thời gian thật. Nhưng **Age/Date của proxy** phải được kiểm tra qua HTTP cache implementation hoặc test clock của chính proxy nếu hỗ trợ. Không đơn giản dùng `Thread.sleep(60_000)` trên CI cho mọi TTL.

## 37. Test 1 — Caffeine/Redis mới nhưng browser còn v18

~~~text
Given:
  Browser tải GET /public/products/42 lúc 10:00.
  Response v18, Cache-Control: public, max-age=600.
  Source DB v18; L1/L2 có thể giữ v18.
When:
  10:01 DB commit v19.
  10:01 Redis L2 và Caffeine L1 được invalidate.
  Browser đọc URL cũ lúc 10:02, chưa hết freshness.
Then:
  Browser có thể trả v18 mà không request origin.
  Test phải ghi nhận chính sách HTTP không phù hợp
  nếu requirement là thấy v19 trước 10:01:30.
~~~

**Sau sửa:** giảm HTTP freshness window theo business contract, dùng revalidation/no-store nếu cần. Test lại trong browser caching mode bình thường, không bật Disable cache.

### Tránh assertion sai

`GET` đi thẳng tới origin sau PUT trả v19 **không chứng minh** browser đang giữ v18 đã được sửa. Cần quan sát đường **browser cache → CDN → origin** với cùng URL/headers/identity như user.

## 38. Test 2 — Đừng gia hạn snapshot qua nhiều tầng

Thiết lập:

~~~text
Source validation at T0 = 10:00:00.
HardDeadline = 10:05:00.
Redis L2 chứa envelope v18 và hardDeadline.
L1 A trống.
T=10:04:50: A GET, lấy envelope từ Redis.
~~~

Kỳ vọng:

1. L1 A chỉ được coi valid tới 10:05:00, **không** tới 10:09:50.
2. Controller không cấp `max-age=300`; chỉ cấp tối đa budget còn lại sau margin.
3. Nếu response đi qua CDN, `Age` và cache freshness còn lại phải được áp đúng khi browser nhận.
4. Lúc 10:05:00, snapshot phải được revalidate/replace hoặc bị từ chối theo contract.
5. Nếu dữ liệu có RYW/minVersion, mọi response cũng phải thỏa sourceVersion tương ứng.

### Unit test công thức và integration test đường end-to-end

~~~java
Clock clock = Clock.fixed(
    Instant.parse("2026-12-05T10:04:50Z"), ZoneOffset.UTC);
Instant deadline = Instant.parse("2026-12-05T10:05:00Z");

long remaining = FreshnessBudget.remainingSeconds(
    deadline, clock, Duration.ofSeconds(1));
assertEquals(9L, remaining);
assertEquals(9L, FreshnessBudget.cappedSeconds(remaining, 300));
~~~

Đây là unit test helper trong môi trường có imports tương ứng. Integration test phải xác minh **actual HTTP headers**, cache adapter behavior và giá trị nguồn; helper test riêng chưa bảo đảm CDN/proxy xử lý đúng.

## 39. Test 3 — HTTP 304 phải biết version nguồn

~~~text
Given:
  Browser có response v18 và ETag "v18".
  Redis có thể còn v18 do missed invalidation.
  DB commit version 19.
When:
  Browser gửi If-None-Match: "v18".
Then:
  Origin không được trả 304 nếu requirement bắt buộc
  dùng representation version 19.
  Phải trả 200 v19 hoặc lỗi hợp lệ theo source contract.
~~~

Biến thể:

- **Không đổi source:** origin đã xác minh version vẫn v18 thì `304` có thể đúng và giảm bytes.
- **Mất Redis invalidation:** origin không được chỉ nhìn stale Redis v18 để quyết định `304` nếu contract đòi biết commit v19.
- **Locale khác:** ETag vi và en không thể bị dùng thay nhau nếu representation khác.
- **If-None-Match chứa nhiều tags/weak tag:** parser phải theo HTTP conditional semantics, không so string thô đơn giản.
- **HEAD:** metadata cũng phải dựa trên resource/version hợp lệ.

**Một test chỉ assert HTTP 304 khi cache HIT không đủ**; cần kiểm tra 304 đúng khi nguồn không đổi và **không** 304 khi nguồn đã đổi.

## 40. Test 4 — 404 HTTP và negative cache sau INSERT

~~~text
T0  GET /public/products/999 -> 404.
    Browser/CDN giữ response theo policy test.
    Redis L2 lưu ABSENT với negative TTL.
T1  App A INSERT product 999 và commit v1.
    Redis negative entry được invalidated.
T2  Browser/CDN vẫn có thể trả HTTP 404 đã cache.
~~~

Kiểm tra **hai vòng đời**:

1. Application negative cache: `ABSENT` bị xóa sau INSERT; Redis/Caffeine lookup mới thấy `FOUND(v1)`.
2. HTTP response cache: `404` cũ còn freshness hay phải revalidate/purge?

Nếu test fail, kiểm tra **HTTP status caching policy**, không chỉ giảm negative Redis TTL. Với RYW, client không được tiếp tục thấy 404 vì một browser cached response không được xác minh.

Test thêm Redis/DB timeout: backend phải trả lỗi hạ tầng, **không cache như `404`/`ABSENT`** ở bất kỳ tầng nào. Với dữ liệu phụ thuộc quyền, kiểm tra `private, no-store` phù hợp cả success/error response.

## 41. Test 5 — CDN purge không xóa browser đã cache

~~~text
1. Browser A/B nhận response v18, còn trong freshness window.
2. Edge CDN và Redis/Caffeine cũng đã warm.
3. Writer commit v19, invalidate Redis/Caffeine.
4. CDN purge URL thành công.
5. Browser A đọc URL cũ trước khi hết HTTP max-age.
~~~

Browser A vẫn có thể thấy **v18** vì không cần gửi request tới CDN. Do đó:

- Purge successful không có nghĩa mọi browser thấy v19 ngay.
- Browser `max-age` cần ngắn/conditional/no-store theo business contract từ **trước khi phát response**.
- URL versioned muốn chuyển sang bản mới thì client phải biết URL mới.
- Derived cache URLs phải được xử lý theo dependency/tag hoặc revalidation, không chỉ detail URL.
- Nếu CDN purge API lỗi, retry có idempotency giúp hồi phục nhưng vẫn không xóa private cached copies ngoài quyền CDN.

## 42. Test 6 — Public response có thể lộ dữ liệu giữa hai user

~~~text
User A GET /api/me -> trả profile riêng.
Gateway nhầm thiết lập public max-age=300.
Shared CDN lưu response với cache key thiếu auth scope.
User B GET /api/me với identity khác.
~~~

Test qua proxy thật phải chứng minh:

1. B **không** nhận body/ETag/metadata nhạy cảm của A.
2. Policy đáp ứng mức nhạy cảm, thường `private, no-store` cho profile.
3. `Vary`, cookies, Authorization và CDN cache rules không tạo shared entry sai.
4. Redis/Caffeine keys cũng cô lập tenant/permission.
5. Cache hit không bypass authorization đặt sai trong method body.

Không ghi raw token, cookie, email hay user ID thật vào debug headers hoặc metric labels.

## 43. Test 7 — Read-your-writes xuyên browser, CDN và Spring

~~~text
PUT App A /products/42 -> committedVersion=19.
GET App B /products/42?minVersion=19.
~~~

Điều kiện pass:

- Không response HTTP 200 với version 18.
- Browser không thể tự trả cached copy v18 cho một request yêu cầu consistency mới; thiết kế URL/header/cache policy phải đưa request qua đường validation.
- L1/L2 version 18 không được trả cho `minVersion=19`.
- Nếu DB replica chỉ v18, route/chờ bounded nguồn đủ watermark hoặc trả lỗi hợp lệ.
- `If-None-Match: "v18"` không được biến thành `304` nếu contract yêu cầu v19.

Đổi query parameter sang `minVersion=19` có thể tạo một URL khác, nhưng **không tự tạo source version barrier**. Server phải xác minh mốc nguồn có thẩm quyền.

## 44. Runbook khi user thấy dữ liệu cũ

### Bước 1 — Thu bằng chứng

Ghi endpoint/representation, thời điểm, response version/test ID, `ETag`/`Date`/`Age`/`Cache-Control`/`Vary`, proxy cache status nếu có và region, **không lấy token/cookie thô**.

### Bước 2 — Xác minh nguồn và contract

- Database đã commit version nào?
- Request là eventual read hay RYW/ngay lập tức?
- Có read replica lag không?
- Query membership hoặc permissions có vừa đổi không?

### Bước 3 — Đi ngược từ browser về DB

~~~text
Browser HIT?         -> max-age, private/public, Vary.
CDN HIT?             -> Age, s-maxage, purge, edge rule.
Spring origin HIT?   -> ETag, 200/304, authorize, response headers.
Caffeine L1 HIT?     -> sourceVersion, hardDeadline, invalidation.
Redis L2 HIT?        -> TTL, key, value version, load race.
DB read?             -> committed version, replica watermark.
~~~

### Bước 4 — Kiểm tra invalidation và race

- `@CacheEvict` có bị self-invocation bypass?
- Event chỉ phát sau commit hay có race pre-commit?
- App B có bỏ lỡ Pub/Sub/reconnect gap?
- CDN purge có fail/propagation delay?
- Loader v18 có hoàn tất sau v19 và publish lại?
- Controller có cấp lại `max-age` đầy đủ từ snapshot v18?

### Bước 5 — Sửa đúng tầng

Tùy contract, điều chỉnh browser/CDN TTL, revalidation, version invalidation hoặc adapter bảo toàn hardDeadline. Nếu cần, purge **có chọn lọc**, không xóa toàn bộ Redis/edge gây stampede. Với lỗi lộ cross-user, ưu tiên ngừng shared caching route theo quy trình bảo mật.

### Bước 6 — Xác minh phục hồi

Test qua browser và CDN như người dùng thật, **không chỉ curl origin**. Đo stale age, source query count, p95/p99, cache hits và 304 errors; không chữa stale bằng cách làm mọi request đánh vào DB vượt capacity.

## 45. Bài toán thiết kế số: phân chia TTL nhưng giữ deadline chung

**Giả định bài toán:** catalog sản phẩm public chấp nhận snapshot tối đa **300 giây từ lần xác minh nguồn**, không yêu cầu linearizable read; sản phẩm vừa đổi giá được phép stale trong cửa sổ đó đối với màn hình duyệt thông thường, còn lúc đặt hàng phải kiểm tra giá nguồn mới.

Chọn các TTL cấu hình *trần*:

| Thành phần | TTL cấu hình tối đa | Lý do |
| --- | ---: | --- |
| Caffeine L1 | 30 giây | Local hit nhanh, ít giữ bản quá lâu |
| Redis L2 | 120 giây | Chia sẻ bản sao giữa JVM, giảm DB tải |
| Browser `max-age` | 15 giây | Browser thường hỏi lại tương đối sớm |
| CDN `s-maxage` | 60 giây | Shared edge hấp thụ traffic lớn |
| Business hard age | 300 giây | Trần tuổi snapshot từ source validation |

**Những con số trên chỉ minh họa.** Cần đo workloads thật, chi phí source, tốc độ update, TTL của derived cache và nhu cầu bảo mật. Không có tỷ lệ TTL mặc định nào giải quyết mọi kiến trúc.

### Tại T0, dữ liệu vừa được xác minh

~~~text
T0 = 10:00:00, source version 18.
hardDeadline = 10:05:00.

L1 put  -> tối đa 30s.
L2 put  -> tối đa 120s.
HTTP    -> max-age=15, s-maxage=60.
~~~

Nếu một browser đã nhận response từ CDN sau 40 giây, Age sẽ phản ánh thời gian resident/response age theo HTTP semantics; browser không tự hưởng thêm 15 giây từ đồng hồ mới theo cách bỏ qua Age.

### Khi source snapshot đã 290 giây tuổi

Giả sử một cache adapter lấy **envelope vẫn được phép dùng** với `hardDeadline=10:05:00` lúc 10:04:50 (ví dụ bản từ nguồn replica đã được xác minh theo chính sách tại T0 và một tầng đã giữ envelope tới gần deadline). Kế hoạch TTL phải bị giới hạn:

~~~text
Remaining source freshness = 10s (trước safety margin).

Caffeine effective TTL <= 10s, không dùng nguyên 30s.
Redis effective TTL    <= 10s, không dùng nguyên 120s.
Browser max-age        <= 10s, không dùng nguyên 15s.
CDN s-maxage           <= 10s, không dùng nguyên 60s.
~~~

**Nếu adapter tự đổi `sourceValidatedAt` thành 10:04:50 chỉ vì cache read, bài toán đã bị phá ngay từ nguồn metadata**. Ngay cả TTL được giới hạn hoàn hảo ở từng provider cũng không bảo vệ một timestamp do code tự “trẻ hóa”.

### Vừa có update v19 trước hard deadline thì sao?

HardDeadline từ T0 chỉ bảo đảm trần tuổi snapshot, **không tự biết v19 đã commit**. Nếu hợp đồng eventual cho phép stale trong phần còn lại, v18 có thể tạm hợp lệ đến hạn. Nếu request của người vừa ghi yêu cầu `minVersion=19`, v18 phải bị chặn **ngay**, không chờ 10 giây. Trách nhiệm này thuộc sourceVersion/RYW và HTTP request validation, không chỉ bảng TTL.

### Bộ quy tắc được kiểm thử

\[
\begin{aligned}
T_{\mathrm{L1}}&\leq D-t_{\mathrm{put,L1}}\\
T_{\mathrm{L2}}&\leq D-t_{\mathrm{put,L2}}\\
T_{\mathrm{HTTP,browser}}&\leq D-t_{\mathrm{response}}-\varepsilon\\
T_{\mathrm{HTTP,shared}}&\leq D-t_{\mathrm{response}}-\varepsilon
\end{aligned}
\]

Các bất đẳng thức áp dụng khi entry phải tuân **hard freshness deadline D** và không có stale serving được phép ngoài D. Trên proxy HTTP tuân chuẩn, còn phải tính `Age`/resident time; nếu có stale grace được chấp nhận, nó cần được tính riêng trong toàn bộ business deadline.

## 46. Case study: backend đã cập nhật nhưng edge vẫn bán giá cũ trên màn hình

**Mô hình giả định:**

~~~text
8 Spring Boot pods.
Caffeine L1 expireAfterWrite 60s.
Redis L2 TTL 300s.
Browser Cache-Control max-age=600.
CDN s-maxage=900.
Spring @CacheEvict sau cập nhật giá.
Database giữ product version tăng theo commit.
~~~

### Sự cố

~~~text
09:00 Client X nhận product v18, giá 159000.
09:01 DB commit product v19, giá 149000.
09:01 Redis được DEL, Caffeine nhận event invalidate.
09:02 Backend trực tiếp trả v19, test integration xanh.
09:04 Client X đọc cùng public URL, vẫn thấy v18.
09:05 Người vận hành tăng Redis TTL để cải thiện hit rate.
~~~

**Nguyên nhân:** response `max-age=600` đã cho browser giữ bản v18, còn `s-maxage=900` cho phép edge giữ bản lâu hơn nếu cache policy áp dụng. Xóa Redis không ảnh hưởng các HTTP caches đã nhận response. Tăng Redis TTL không chữa lỗi, còn có thể tăng thời gian Redis giữ snapshot khi invalidation thất bại.

### Phân tích theo trách nhiệm

| Lớp | Tình trạng | Kết luận |
| --- | --- | --- |
| DB | v19 đã commit | Nguồn đúng |
| Caffeine | Đã invalidated | L1 không phải nguồn response của client X lúc HIT browser |
| Redis | Đã DEL | L2 không phải nguồn response khi browser không gửi request |
| Spring origin | Trả v19 khi được gọi | Test origin đơn lẻ chưa đủ |
| CDN | Có thể giữ v18 theo s-maxage | Cần kiểm tra Age/purge/rules |
| Browser | v18 còn fresh theo max-age | Không có network request để học v19 |

### Thiết kế lại

1. Phân biệt **giá hiển thị tham khảo** với **giá chốt đơn**. Chốt đơn phải xác minh nguồn/version.
2. Chọn HTTP max-age/s-maxage đủ ngắn cho cửa sổ eventual được phép; không cấp 600/900 chỉ vì Redis TTL đang 300.
3. Spring dùng envelope có sourceVersion/hardDeadline và tính remaining freshness khi phát response.
4. Có ETag đúng representation, trả `304` chỉ khi validator hợp lệ theo freshness/version contract.
5. Xóa Redis/Caffeine sau commit và purge CDN **có chọn lọc** khi hỗ trợ, nhưng không dựa browser purge là giải pháp duy nhất.
6. Với người vừa cập nhật, dùng version barrier hoặc route HTTP không cache tùy consistency contract.
7. Test qua browser/CDN, không chỉ qua `curl` vào origin.

### Tiêu chí thành công

- Browser/CDN không giữ stale vượt policy sau khi được phát response mới hoặc khi deadline đến.
- GET cần `minVersion=19` không trả v18/304 xác nhận nhầm v18.
- Không có cache entry version cũ được loader muộn publish lại thành HTTP response mới.
- Origin QPS, bandwidth và p95/p99 nằm trong ngân sách sau khi giảm HTTP TTL.
- Những response cá nhân hóa không bị shared cache lưu sai.

### Điều cần tránh

Không chọn `no-store` toàn bộ hệ thống ngay khi thấy một bug, vì nó có thể loại bỏ lợi ích của HTTP cache và dồn traffic vào Redis/DB. Cũng không chọn “tăng TTL mọi tầng” để đạt hit rate nếu dữ liệu đã không đáp ứng freshness contract. Quyết định dựa trên **mức độ nhạy cảm của từng route**, rồi benchmark chi phí mới.

## 47. Ma trận kiểm chứng HTTP và application TTL

| Kịch bản | Điều kiện pass | Lỗi phát hiện |
| --- | --- | --- |
| Browser hit trong freshness window | Không vượt chính sách HTTP endpoint | Browser giữ bản cũ quá lâu |
| CDN hit sau browser request | `Age`/`s-maxage` phản ánh tuổi, không reset | Edge gia hạn metadata sai |
| CDN purge sau DB commit | Edge cập nhật/purge trong policy; client cache có contract riêng | Tưởng CDN purge cũng xóa browser |
| Redis/Caffeine đã invalidate | Origin nạp version mới khi request tới | L1/L2 không nhận evict hoặc loader stale |
| Redis hit với snapshot gần deadline | HTTP max-age ≤ remaining budget | Origin cấp TTL mới đầy đủ cho bản cũ |
| L2→L1 promotion | Giữ sourceValidatedAt/hardDeadline | Reset TTL sau cache promotion |
| HTTP 304 khi source không đổi | 304 có metadata đúng, không tải body | Tái truyền body không cần thiết |
| HTTP conditional khi DB version đã đổi | Không 304 dựa vào validator stale | Gia hạn response cũ sai |
| GET với `minVersion` sau PUT | Không 200 với version thấp hoặc 304 sai | Thiếu read-your-writes barrier |
| `If-None-Match` weak/list/wildcard | Tuân conditional semantics | So raw string sai |
| `Vary: Accept-Language` | Không trộn vi/en representations | HTTP/cache key thiếu biến thể |
| User A/B cùng URL `/me` | Không shared cross-user body/metadata | Rò dữ liệu qua public caching |
| 404 → INSERT | Client không giữ 404 trái contract | Negative caching ở HTTP tier |
| Redis timeout/DB timeout | Không cache exception như absent/404 | Lỗi tải biến thành data |
| CDN stale-while-revalidate | Stale grace không vượt business hard deadline | Stale phục vụ quá tuổi cho phép |
| CDN stale-if-error | Grace đúng dữ liệu/risk policy | Giá giao dịch lấy bản stale |
| Redis eviction trước TTL | Ứng dụng có cache miss/reload path đúng | Tưởng key tồn tại đủ TTL |
| Hai JVM + một CDN edge | Không cache hit cũ trái contract | Tưởng Spring L1 là cache dùng chung |
| Mixed old/new app serializer | ETag/key/version đúng representation | 304 false-positive hoặc JSON sai |
| Thay đổi query membership | Search results được invalidate/revalidate đủ | Chỉ xóa product detail |
| Thay đổi permission | Không dùng response cached đã mất quyền | Authorization ở sai boundary |
| TTL hết đồng loạt | Origin QPS không vượt budget | Stampede từ CDN đến DB |
| CDN/ingress override header | Response cuối đúng route policy | Controller unit test xanh nhưng edge sai |

### Hai loại kết quả cần ghi

**Correctness pass:** data/version/tenant và age hợp lệ, conditional response chính xác, không tiết lộ dữ liệu. **Performance pass:** tiết kiệm byte/nguồn tải trong giới hạn CPU/GC, memory, latency và retry. Không được công bố một route “cache tốt” chỉ vì hit rate cao nếu correctness fail; cũng không gọi việc tắt toàn bộ cache là tối ưu thành công khi QPS nguồn không đáp ứng.

## 48. Bài tập tình huống có hướng giải

### Bài A — Redis TTL ngắn hơn browser TTL

Redis giữ product trong 30 giây nhưng Spring trả `Cache-Control: max-age=600`. Sau 1 phút DB cập nhật và Redis invalidated, browser có thể tiếp tục thấy bản cũ không?

**Gợi ý:** có. Browser có cached HTTP response fresh và không phải hỏi origin. Redis TTL không tự đổi response browser đã nhận.

### Bài B — `s-maxage` dài hơn `max-age`

Response có `max-age=30, s-maxage=300`. Cùng một response, browser và CDN có thể áp freshness khác nhau thế nào?

**Gợi ý:** browser thường theo max-age 30; shared cache theo s-maxage 300 trong HTTP semantics phù hợp. Browser nhận từ CDN phải tính `Age` chứ không reset 30 giây bất kể response age.

### Bài C — Budget còn 10 giây

Snapshot được xác minh 10:00, hardDeadline 10:05. Lúc 10:04:50, Caffeine có TTL 60s, Redis cấu hình 120s và HTTP cấu hình 300s. Có thể cấp TTL thực bao nhiêu?

**Gợi ý:** tối đa 10 giây cho mỗi trường hợp nếu không tính margin, thường thấp hơn sau safety margin; không phát response fresh khi remaining bằng 0.

### Bài D — `no-cache` và `no-store`

Để client giữ body nhưng phải xác minh trước mỗi lượt dùng, chọn directive nào? Để cache tuân thủ không lưu response, chọn directive nào?

**Gợi ý:** `no-cache` cho phép store nhưng bắt revalidation trước reuse; `no-store` cấm store theo semantics. `private` chỉ cấm shared storage, không cấm browser giữ.

### Bài E — ETag của Redis v18

DB commit v19, Redis vẫn có v18 vì invalidation bị mất. Browser gửi `If-None-Match: "v18"`, controller đọc Redis và trả 304. Sai ở đâu?

**Gợi ý:** origin xác nhận validator bằng snapshot không đủ mới. Cần sourceVersion/generation/validation đáng tin; không coi ETag như magic freshness.

### Bài F — ETag theo locale

Product id 42 và source version 19 không đổi, nhưng JSON tiếng Việt và tiếng Anh khác bytes. Có thể dùng cùng strong ETag `"p42-v19"` cho cả hai không?

**Gợi ý:** không nên nếu representations khác nhau; strong validator phải phù hợp representation bytes/semantics. Dùng ETag theo representation và `Vary`/URL language phù hợp.

### Bài G — `Age=240`

CDN trả response `max-age=300, Age=240`. Browser có thể coi còn nguyên 300 giây fresh từ lúc nhận không?

**Gợi ý:** không. Trong mô hình đơn giản còn khoảng 60 giây, thực tế cần HTTP current age computation có Date/delay/resident time.

### Bài H — CDN purge đã chạy

Redis và CDN đã được purge sau commit, nhưng browser A vẫn fresh cached response theo `max-age=600`. Purge có buộc browser A bỏ response không?

**Gợi ý:** không. Browser cache là tầng khác, không do Redis/CDN purge trực tiếp điều khiển.

### Bài I — 404 sau INSERT

Product 999 trước đó chưa tồn tại, CDN giữ 404. A INSERT product 999 và xóa negative Redis key. Vì sao B vẫn 404?

**Gợi ý:** HTTP 404 cache chưa hết freshness/purge; kiểm soát policy cho negative HTTP response riêng.

### Bài J — stale-if-error

Business hard age 90s, response dùng `max-age=60, stale-if-error=120`. Cấu hình có luôn đáp ứng hard age không?

**Gợi ý:** không. Stale-if-error có thể mở cửa sổ tuổi tới mức vượt 90s theo cấu hình/implementation. Cần giảm hoặc bỏ grace khi contract không cho phép.

### Bài K — Caffeine promote từ Redis

Redis trả envelope đã 4m50 tuổi, Caffeine `expireAfterWrite(300s)`. Việc put vào L1 theo TTL cố định có an toàn cho hard age 5 phút?

**Gợi ý:** không nếu không kiểm tra hardDeadline và cap TTL/đường đọc. Có thể trả snapshot quá 5 phút.

### Bài L — HTTP Cache-Control và RedisCacheManager

Controller phát `s-maxage=300`. RedisCacheManager `entryTtl(Duration.ofMinutes(2))` có tự đổi sang 5 phút không?

**Gợi ý:** không. Hai tầng cấu hình độc lập, trừ khi ứng dụng viết cơ chế phối hợp rõ ràng.

### Bài M — Public cache trên /me

Gateway đặt `Cache-Control: public, max-age=300` cho `/api/me`. User A/B cùng gọi qua CDN. Rủi ro nào?

**Gợi ý:** cached response của A có thể được phục vụ cho B nếu shared cache key/policy sai. Dùng private/no-store và kiểm thử authorization/cache keys end-to-end.

### Bài N — Source version và HTTP 304

Spring có `ShallowEtagHeaderFilter` và Redis cache DTO. Có thể kết luận ETag filter sẽ tự đảm bảo body là DB version mới không?

**Gợi ý:** không. Filter có thể hash output mà app vừa phát; output stale vẫn có ETag ổn định. Cần source validity.

### Bài O — Curl không thấy stale

`curl` gọi trực tiếp origin luôn trả v19, nhưng browser user vẫn v18. Nên kiểm tra bước nào?

**Gợi ý:** browser memory/disk cache và CDN, headers `Age`/`Date`/`Cache-Control`/`ETag`, route qua edge, không chỉ endpoint origin.

### Bài P — Cache hit rate cao nhưng DB QPS tăng

CDN hit rate giảm từ 95% xuống 50% sau khi giảm `s-maxage`. Redis L2 vẫn hit 95%, DB QPS tăng hay giảm chắc chắn không?

**Gợi ý:** không suy chỉ từ hai tỷ lệ. Phải xét browser hit, L1 hit, revalidation version checks, coalescing, retries, QPS và key distribution; dùng counters nguồn thực.

### Bài Q — Trả sai 304 cho request RYW

User PUT v19 rồi GET với `minVersion=19` kèm `If-None-Match: "v18"`. Backend L1 v18 và trả 304. Vì sao là lỗi?

**Gợi ý:** 304 xác nhận client tiếp tục dùng body v18, thấp hơn version đã commit. Server cần validate version trước điều kiện HTTP, có thể trả 200 v19 hoặc lỗi bounded.

### Bài R — Jitter của TTL

TTL backend cơ sở 300s và hardDeadline đúng 300s. Dùng jitter đều `[-60,+60]` có hợp lệ không?

**Gợi ý:** không nếu không cap hardDeadline; một số entry có TTL tới 360s. Dùng subtractive jitter hoặc cap remaining freshness.

### Bài S — Dữ liệu dẫn xuất

Search page có [42,51,63], INSERT product 77 làm đổi sort/page. CDN vẫn giữ search result dù `DEL product:77` ở Redis. Cần xử lý gì?

**Gợi ý:** invalidation query/derived group, version/snapshot membership, CDN URL/tag policy và business freshness; xóa một product detail key không đủ.

## 49. Checklist triển khai production

### Contract và cache policy

- [ ] Mỗi route định nghĩa mức độ nhạy cảm, quyền truy cập, freshness bound và eventual/RYW requirements.
- [ ] Phân biệt **tuổi snapshot nguồn** với **HTTP response age** và thời gian entry được lưu.
- [ ] Có `sourceVersion` và `hardDeadline` hoặc nguồn xác minh tương đương cho dữ liệu cần freshness chặt.
- [ ] Không tự reset `sourceValidatedAt` khi Redis L2 HIT, Caffeine L1 HIT hoặc promote giữa tầng.
- [ ] `max-age` cho browser không vượt freshness còn lại của snapshot theo business contract.
- [ ] `s-maxage` cho shared cache không vượt freshness còn lại; không chỉ nhìn browser max-age.
- [ ] Trừ safety margin khi cần xét network latency/clock skew; không round up thời gian còn lại.
- [ ] Không phục vụ entry như fresh khi hardDeadline đã qua; stale grace phải được định nghĩa riêng.
- [ ] `stale-while-revalidate`/`stale-if-error` được cộng vào phân tích business maximum age nếu cho phép.
- [ ] Với URL content-hashed immutable, bảo đảm nội dung của URL cũ không bị overwrite.

### Spring, Caffeine và Redis

- [ ] `RedisCacheManager.entryTtl`, Caffeine `expireAfterWrite` và HTTP `Cache-Control` được hiểu là **cấu hình khác nhau**.
- [ ] `CompositeCacheManager` không được xem là tự tạo hai tầng L1→L2.
- [ ] Spring `@Cacheable` thực sự đi qua proxy, không bị self-invocation bỏ qua.
- [ ] `@CacheEvict`/`@CachePut` sau ghi dùng đúng key, cache name và CacheManager.
- [ ] L1 Caffeine ở các JVM có invalidation/reconciliation phù hợp, không phụ thuộc Redis `DEL` tự cập nhật RAM local.
- [ ] Redis TTL và eviction được xử lý như cache miss hợp lệ, không đồng nhất với business invalidation.
- [ ] Trường hợp loader cũ hoàn tất sau commit có fencing/version-aware publication.
- [ ] Không ghi đè version mới bằng version cũ từ source replica hoặc async refresh.
- [ ] Không cache timeout/exception như `ABSENT`/`EMPTY` hoặc 404 hợp lệ.
- [ ] Negative/derived caches có TTL và invalidation sau INSERT/UPDATE/DELETE phù hợp.

### HTTP semantics và bảo mật

- [ ] Chọn đúng `public`, `private`, `no-cache`, `no-store` theo từng route và người dùng.
- [ ] Không đặt `public` chỉ vì route là GET, đặc biệt với hồ sơ, phiên hay quyền.
- [ ] `Vary`/cache key phản ánh những header và representation variants thực sự ảnh hưởng body.
- [ ] ETag phù hợp representation, locale/schema/content negotiation và source version.
- [ ] `If-None-Match` được parse theo HTTP semantics, không so raw string đơn giản.
- [ ] `304` chỉ được trả khi current representation đã được xác minh đủ mới.
- [ ] Response `304` có metadata cache đúng; không phát body representation.
- [ ] HTTP caching policy của `404`/`503`/redirect và những status liên quan được kiểm soát.
- [ ] Request có `minVersion` hoặc hợp đồng RYW không bị browser/CDN trả version thấp khi chưa tới origin.
- [ ] Authorization được kiểm tra trên mỗi request tại boundary đúng, không chỉ trong method bị cache hit bỏ qua.
- [ ] Không log token, cookie, PII, raw key hoặc user ID cardinality cao vào shared metrics/debug headers.

### Gateway/CDN và vận hành

- [ ] Test headers **sau** Spring filters, ingress và CDN rules; không chỉ `ResponseEntity`.
- [ ] CDN `Age`/`Date`/`Cache-Control` không bị xóa/đặt lại một cách tạo freshness giả.
- [ ] CDN purge/tag invalidation có phạm vi đúng, retry/idempotency và metrics; không coi purge là browser invalidation.
- [ ] Pub/Sub event gap/reconnect có reconciliation hoặc TTL/version fallback phù hợp contract.
- [ ] Outbox/CDC được dùng khi DB commit và invalidation event không được phép tách rời về mặt durability.
- [ ] Giới hạn tải khi HTTP/CDN/backend caches cùng hết hạn, có single-flight/coalescing và source load budget.
- [ ] Có retry budget/backpressure, không dồn thẳng mọi Redis outage vào database.
- [ ] Đo browser/CDN/L1/L2 hit riêng, HTTP `200/304`, origin QPS, p95/p99 và network bytes.
- [ ] Đo actual source snapshot age/version và những lần stale bị từ chối, không chỉ HTTP `Age`.
- [ ] Chạy test ít nhất một lần qua **HTTP cache thực** và một lần đi thẳng origin để định vị khác biệt.
- [ ] Có test browser stale sau server invalidation, 304 stale, 404 sau INSERT, CDN purge fail và cross-user isolation.
- [ ] Có test backend TTL promotion, Redis eviction, delayed loader và stale-if-error.
- [ ] Với multi-JVM/Redis Cluster, test invalidation/failover/topology tương ứng; không chỉ một JVM mock.
- [ ] Có runbook truy vết browser → CDN → Spring → L1 → L2 → DB và kế hoạch rollback TTL/purge rules.
- [ ] Không dùng `FLUSHALL`, mass CDN purge hoặc làm Redis/DB overload trên production làm test tùy tiện.

## Tổng kết

**TTL HTTP và TTL cache trong ứng dụng không phải hai tên gọi cho cùng một đồng hồ.** `Cache-Control: max-age` tác động freshness của HTTP response ở browser, `s-maxage` tác động shared caches như CDN/reverse proxy; `Age` phản ánh tuổi response trong HTTP caching. Caffeine `expireAfterWrite` và Redis `EX/PX` giới hạn entry ở hai tầng lưu trữ khác, còn source commit/version mới quyết định dữ liệu có hợp đồng đúng hay không. Redis bị xóa không tự xóa browser copy, và Caffeine được làm mới không buộc CDN ngừng trả một response đã fresh theo header cũ.

Để tránh xung đột, hãy **bắt đầu từ freshness/consistency contract**, gắn **sourceVersion, sourceValidatedAt và hardDeadline** vào các bản sao có độ mới quan trọng, rồi cấp **TTL còn lại** cho Caffeine, Redis và HTTP response thay vì reset thời gian từ mỗi cache hit. `ETag`, `If-None-Match` và `304` giúp tái xác minh tiết kiệm bytes, nhưng chỉ đúng nếu server có bằng chứng version hiện tại phù hợp; `304` không được gia hạn bản Redis stale. Với dữ liệu personalized/nhạy cảm, chọn private/no-store và authorization isolation thay vì cố tăng shared cache hit rate.

Cuối cùng, coi after-commit invalidation, CDN purge, Pub/Sub/Streams/outbox, TTL và read-your-writes version barrier là **các công cụ bổ sung với phạm vi khác nhau**. Kiểm thử qua browser/CDN thật và nhiều Spring JVM nếu hệ thống được scale; đo **source version/age, HTTP Age, hit/miss từng tầng, origin QPS, số 200/304, p95/p99, CPU/GC và cache stale bị chặn**. Chỉ khi đồng thời **đúng dữ liệu, có giới hạn độ mới và giảm tải nguồn** thì chiến lược HTTP cache và application cache mới thực sự tương thích.
