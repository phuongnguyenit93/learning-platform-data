# Vô hiệu hóa nội dung CDN và đổi phiên bản tài nguyên

> **Chương:** Cache HTTP  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế vòng đời nội dung qua browser, CDN, reverse proxy và Spring Boot origin; sử dụng purge/invalidation, surrogate tags và URL có phiên bản để đảm bảo khi nguồn đổi thì người dùng nhận được tài nguyên đúng, trong khi vẫn tối ưu hit rate, độ trễ, tải DB và chi phí vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **purge**, **invalidation**, **hard purge**, **soft purge**, **revalidation**, **expiration** và **đổi URL/versioned resource**.
2. Giải thích vì sao CDN purge xong vẫn có thể tiếp tục trả nội dung cũ hoặc ngay lập tức cache lại bản cũ.
3. Chọn giữa purge theo URL, theo tag/surrogate key, theo prefix, theo hostname và purge toàn bộ; kiểm soát blast radius.
4. Thiết kế tên tài nguyên có **content hash** hoặc **revision** để triển khai frontend/static assets an toàn với TTL dài và khả năng rollback.
5. Đồng bộ chuỗi DB commit → cache L1/L2 → origin → CDN → browser bằng revision/generation, outbox, invalidation và các kiểm tra đọc phù hợp.
6. Thiết lập Cache-Control, ETag, Last-Modified, Vary và chính sách stale để purge và revalidation hoạt động theo ý định.
7. Nhận biết rủi ro từ query variants, multi-tenant, Cookie/Authorization, cached 404, CDN origin shield và cache poisoning.
8. Dự toán số lượng purge, tác động lên hit rate/origin QPS, batch rate limits, stampede và SLO độ mới.
9. Vận dụng Spring Boot, Caffeine và Redis trong đường publication, kiểm thử canary/fault injection, đo propagation lag và viết runbook phục hồi.

## 1. Vì sao bài toán “xóa cache CDN” không đơn giản?

Một website thương mại điện tử có ba nhóm nội dung:

- Ảnh sản phẩm và bundle JavaScript/CSS gần như bất biến sau khi build.
- Trang danh mục và API công khai thay đổi theo cập nhật hàng hóa.
- Tài khoản, giá quyết định hoặc quyền truy cập chỉ được trả cho một người dùng cụ thể.

Khi DB commit giá trị mới, người dùng đôi khi vẫn thấy bản cũ mặc dù API origin đã cập nhật. Nguyên nhân có thể nằm tại:

```mermaid
flowchart LR
    B["Browser HTTP cache"] --> E["CDN edge POP"]
    E --> S["CDN shield / proxy"]
    S --> A["Spring Boot origin"]
    A --> C["Caffeine L1"]
    C --> R["Redis L2"]
    R --> DB["DB nguồn"]
    UP["DB commit / outbox"] -. "Invalidation / publication" .-> C
    UP -. "Invalidation / publication" .-> R
    UP -. "Purge / version switch" .-> E
```

Sơ đồ là mô hình khái niệm; các tầng L1/L2 không phải luôn truy cập theo đường thẳng hoặc tự giao tiếp với DB. Origin quyết định khi nào truy cập cache hay nguồn.

**Một thao tác purge ở CDN không xóa browser cache, không tự sửa Redis và không làm DB commit trở thành atomic với HTTP cache.** Hơn nữa, CDN có thể có nhiều edge locations và một origin shield cache riêng.

Bài học tập trung vào **quản lý thay đổi nội dung xuyên tầng**, không chỉ lệnh xóa một key.

## 2. Sáu khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Có đổi URL không? |
| --- | --- | --- |
| **Expiration / TTL** | Một cached response hết khoảng thời gian còn fresh | Không |
| **Revalidation** | Cache hỏi origin qua ETag/Last-Modified; origin trả 304 hoặc 200 | Không |
| **Invalidation** | Làm entry không còn được dùng theo trạng thái cũ; phạm vi tùy cơ chế | Không bắt buộc |
| **Hard purge** | Xóa/loại mapping khỏi cache theo thao tác của provider | Không |
| **Soft purge** | Thường đánh dấu entry stale để có thể revalidate/refresh và có thể phục vụ stale theo policy provider | Không |
| **Versioned URL** | Thay đường dẫn/tên tài nguyên khi representation đổi | Có |

**Purge/invalidation là hành động về trạng thái của cache.** **Versioned URL là thay đổi identity của tài nguyên HTTP**, khiến URL mới không match bản đang được cache dưới URL cũ.

Một số vendor đặt tên tính năng khác nhau; không có **một API purge CDN phổ quát** áp dụng cho mọi nhà cung cấp. Khi triển khai phải đối chiếu route, API, trạng thái job và semantics với dịch vụ thực tế.

## 3. TTL chỉ quyết định freshness, không báo dữ liệu đã đổi

Origin có thể phát:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
ETag: "catalog-rev-42"
Content-Type: application/json

{"revision":42,"items":[...]}
```

Trong ví dụ:

- Browser/private cache có thể dùng `max-age=30` khi response đủ điều kiện.
- Shared CDN có thể dùng `s-maxage=300`, tùy các điều kiện cacheability và cấu hình provider.
- ETag hỗ trợ revalidation, không tự phát sự kiện khi DB đổi.
- Khi DB commit revision 43 ngay sau lúc response rev42 được lưu, CDN vẫn có thể xem rev42 là **fresh** suốt phần thời gian còn lại của 300 giây.

**HTTP freshness không đồng nghĩa data freshness từ DB commit.**

Có ba cách xử lý tùy yêu cầu:

1. TTL đủ ngắn để mức stale tiềm ẩn phù hợp nghiệp vụ.
2. Chủ động purge/invalidate các cached representations liên quan khi nội dung đổi.
3. Dùng versioned URL hoặc versioned pointer để request tài nguyên mới sau publication.

Trong hệ thống thực, thường phối hợp cả ba.

## 4. Quy trình request khi CDN cache hit

```mermaid
sequenceDiagram
    participant U as Browser
    participant E as CDN edge
    participant O as Spring Boot origin
    U->>E: GET /public/catalog
    alt Fresh cache hit
        E-->>U: 200 từ cache, Age tăng
    else Miss hoặc cần validation
        E->>O: GET /public/catalog [If-None-Match]
        alt Content chưa đổi
            O-->>E: 304 Not Modified
            E-->>U: Body đã lưu + metadata cập nhật
        else Content đổi
            O-->>E: 200 body rev mới
            E-->>U: 200 body mới
        end
    end
```

Một hit CDN có thể không chạm tới Spring Boot, Caffeine, Redis hay DB. Do đó, **chỉ invalidate Redis không đảm bảo user nhìn thấy bản mới** nếu CDN vẫn giữ HTTP response fresh.

Ngược lại, chỉ purge CDN có thể làm nhiều edge cùng đổ tới origin, nhưng origin Redis vẫn chưa có revision mới.

### Hai dạng “độ trễ”

- **Latency của request:** browser nhận response trong bao nhiêu ms.
- **Lag của publication:** sau khi source commit, mất bao lâu response trên mọi đường đọc đạt revision mới.

Một response CDN HIT dưới 10 ms vẫn có thể vi phạm freshness SLO; một CDN MISS 200 ms vẫn có thể trả đúng bản mới.

## 5. Purge theo URL: chính xác nhưng dễ bỏ sót biến thể

Một purge-by-URL thường yêu cầu provider xóa/đánh dấu stale các cached representations tương ứng với một URL hoặc cache key.

Ví dụ tài nguyên:

```text
https://shop.example.com/public/products/p17
```

Khi DB cập nhật product p17, ứng dụng có thể yêu cầu purge URL đó sau publication, tùy CDN.

Nhưng URL có thể có nhiều representations:

```text
/public/products/p17?locale=vi&currency=VND
/public/products/p17?locale=en&currency=USD
/public/products/p17?locale=vi&currency=USD
```

Thêm vào đó, output có thể thay đổi theo:

- `Accept-Language` hoặc `Accept`.
- `Accept-Encoding` (compressed variants).
- Hostname hoặc subdomain.
- Device type, edge geolocation hoặc A/B experiment nếu policy hỗ trợ.
- Header/custom cache key ở CDN.
- Query canonicalization và sort/filter/page parameters.

**Purge một URL có thể không phủ tất cả variants** tùy vendor, cache-key configuration và API purge mode. Cần hiểu chính xác provider định nghĩa “URL” và “all variants”.

### Checklist purge URL

1. URL và hostname có được normalize giống edge cache key không?
2. Query parameters nào được giữ, bỏ hoặc sắp xếp lại?
3. Có variants theo headers/Vary không?
4. CDN có tách HTTP và HTTPS hoặc các host aliases không?
5. Có origin shield hoặc nhiều CDNs phải invalidate riêng không?
6. Purge API trả “job accepted” hay đã hoàn thành propagation?
7. Cache của browser có thể vẫn giữ fresh copy không?

## 6. Purge theo tag hoặc surrogate key: xóa nhóm phụ thuộc

Một bản ghi nguồn có thể xuất hiện trên nhiều URLs:

```text
/public/products/p17
/public/categories/laptops?page=1
/public/search?q=ultrabook
/public/home/trending
/public/sellers/s7/items
```

Nếu cập nhật p17, việc chỉ purge product detail URL không loại bản cũ từ category, search hoặc homepage.

Nhiều CDN cung cấp **cache tags**, **surrogate keys** hoặc cơ chế tương đương để nhóm các representations theo dependency. Các header và API purge là **vendor-specific**.

Ví dụ ý tưởng:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Surrogate-Key: product-p17 category-laptops seller-s7
```

Đây là minh họa của **một quy ước header trên một số hệ thống**, không phải yêu cầu tất cả CDN hiểu `Surrogate-Key`. Provider khác có thể dùng tên header khác hoặc purge API khác.

### Quy trình

1. Khi origin render response, gắn những dependency tags được cho phép.
2. CDN ghi nhận association tag → cached objects.
3. Khi DB commit thay đổi dependency, event ghi rõ tag(s).
4. Invalidation worker gọi purge-by-tag theo API CDN.
5. Worker xác nhận job và theo dõi propagation/visibility.
6. Sau đó cần kiểm tra **actual response revision**, không chỉ HTTP 2xx từ purge API.

### Giới hạn

- Giới hạn số tags, độ dài và ký tự có thể khác theo nhà cung cấp.
- Tags có cardinality cao gây overhead lưu/index.
- Một tag quá rộng tạo purge avalanche.
- Tag phải phản ánh dependency thật; thiếu tag gây stale, thêm quá nhiều tag gây hit rate thấp.
- Đừng gắn tenant ID hoặc dữ liệu nhạy cảm vào public header xuất tới client khi không cần; dùng identifier đã được đánh giá bảo mật.

## 7. Purge theo prefix, hostname và toàn bộ cache: blast radius

Một số nhà cung cấp hỗ trợ purge theo prefix/path, hostname hoặc toàn bộ cache:

```text
URL:       /public/products/p17
Tag:       product-p17
Prefix:    /public/products/
Hostname:  shop.example.com
Purge all: toàn bộ vùng/zone/distribution liên quan
```

Mức độ rộng có thể tăng rất nhanh:

| Phạm vi | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Một URL/variant | Ít mất hit, đúng mục tiêu | Bỏ sót dependency |
| Một product tag | Gom nhiều URLs có liên quan | Tag thiếu/sai logic |
| Path prefix | Thuận tiện cho nhóm route | Có thể purge hàng nghìn URLs |
| Hostname/zone | Dùng cho migration lớn | Origin thình lình nhận nhiều miss |
| Purge all | Dễ mô tả khi khẩn cấp | Cache avalanche, DB/outage và cost spike |

**Purge all không phải thao tác sửa lỗi mặc định.** Cần phê duyệt blast radius, giới hạn refill QPS và chuẩn bị source headroom. Một lần purge toàn vùng có thể làm cache stampede theo nhiều key, dù từng key có single-flight tại một JVM.

## 8. Hard purge: mất bản cũ và có thể gây miss storm

Hard purge được hiểu ở đây là provider loại cached mapping hoặc khiến nó không còn sẵn sàng để serve từ cache như bản đã lưu.

Timeline:

```text
t0 CDN có /catalog rev41, fresh.
t1 DB COMMIT rev42.
t2 Worker gọi hard purge /catalog.
t3 Edge A nhận purge, xóa rev41.
t4 10.000 clients GET đồng thời.
t5 Edge A phải hỏi origin; origin/Redis/DB chịu thêm tải.
```

Ưu điểm:

- Giảm khả năng edge tiếp tục dùng cached copy cũ sau propagation.
- Thích hợp cho nội dung không được phục vụ stale sau một thay đổi quan trọng **nếu** toàn tuyến có nguồn mới.

Nhược điểm:

- Đánh mất khả năng trả bản cũ trong lúc origin lỗi.
- Nhiều edge cùng refill gây burst.
- Không sửa bản stale tại origin.
- Không xóa bản đã lưu ở browser hoặc downstream private caches.
- Purge propagation có thể không đồng thời ở mọi POP.

**Không coi successful purge HTTP response là bằng chứng tất cả users đã nhận revision mới.** Cần đo propagation và đường đọc.

## 9. Soft purge: đánh dấu stale, trade-off availability và freshness

Một số CDN có thao tác *soft purge* đánh dấu cached object stale thay vì loại bỏ vật lý ngay. Khi request mới tới, CDN có thể:

1. Cho phép trả bản stale theo policy.
2. Revalidate hoặc fetch lại từ origin.
3. Thay thế object khi origin trả bản mới.
4. Trong một số điều kiện lỗi, tiếp tục dùng stale trong cửa sổ được cấu hình.

```text
Hard purge: old mapping bị loại -> request có thể MISS.
Soft purge: old mapping thành STALE -> request có thể REVALIDATE,
            hoặc serve stale trong giới hạn được hỗ trợ.
```

**Đây là khái niệm vận hành, không phải một HTTP-standard purge primitive.** Provider có semantics khác nhau về TTL, validator, stale windows và việc purge áp cho shield/edge.

Dùng soft purge khi:

- Dữ liệu public chấp nhận stale ngắn để tránh peak latency.
- Origin cần được bảo vệ khi nhiều URLs đồng loạt cập nhật.
- Stale response đã được phân loại an toàn khi phục vụ.

Không dùng soft purge cho:

- Thu hồi quyền truy cập yêu cầu không còn được phép.
- Session/token và dữ liệu cá nhân nhạy cảm.
- Giá hoặc hạn mức tại bước chốt giao dịch.
- Bất kỳ response nào mà business contract cấm stale.

## 10. Versioned URL: thay identity thay vì xóa cache

Thay vì giữ cùng tên file:

```text
/assets/app.js
```

mỗi build có thể tạo URL gắn content hash:

```text
/assets/app.9f8d12a4.js
/assets/app.b31ec970.js
```

Khi JS đổi bytes, hash đổi, nên browser/CDN request **URL mới**. URL cũ vẫn có thể cache lâu vì nội dung cũ không thay đổi.

Thông thường:

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
```

**Điều kiện an toàn:** URL chứa hash phải thật sự bất biến. Nếu bạn thay bytes tại cùng URL fingerprinted, client có thể giữ nội dung sai trong thời gian rất dài mà không revalidate.

### Lợi ích

- Không cần purge hàng triệu asset URLs mỗi lần frontend build.
- Cache hit cao, băng thông origin thấp.
- Triển khai song song phiên bản cũ/mới dễ hơn.
- Rollback có thể chuyển HTML manifest sang URLs cũ.
- CDN/browser có thể cache dài mà không lo URL mới trùng bản cũ.

### Chi phí

- Cần build manifest và mapping từ logical name tới fingerprinted URL.
- Tăng số artifacts giữ trên CDN/storage trong retention window.
- HTML/entrypoint phải nhận manifest mới.
- Deploy thiếu asset hoặc dọn quá sớm tạo 404 cho clients cũ.
- Assets reference nhau cần bảo đảm dependency graph đồng nhất.

## 11. Fingerprint, semantic version và revision: không giống nhau

| Chiến lược | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Content hash** | `app.3d4c9a2.js` | Tên đổi khi bytes/representation đổi theo thuật toán build |
| **Build ID** | `/assets/build-451/app.js` | Một nhóm artifacts thuộc một build |
| **Semantic version** | `/static/v2.4.1/app.js` | Version phát hành do pipeline quản lý |
| **Source revision** | `/public/config/rev-128.json` | Snapshot dữ liệu nghiệp vụ ở revision |
| **Query version** | `/assets/app.js?v=451` | Query như một phần identity nếu cache-key policy giữ nó |

### Trường hợp query-string versioning

Một số CDN có thể:

- Bỏ qua query string trong cache key.
- Chỉ allowlist một số query params.
- Normalize/sort query.
- Sử dụng custom cache key bỏ `v`.

Vì vậy, `app.js?v=451` **không tự được bảo đảm là key mới** trên mọi CDN. File path với content hash thường rõ ràng hơn cho static assets.

### Semantic version cũng cần immutable convention

Nếu release `v2.4.1` bị ghi đè bằng bytes khác, URL `/static/v2.4.1/app.js` không còn bất biến. Content hash giúp giảm rủi ro, nhưng vẫn phải kiểm soát pipeline không publish hai nội dung khác nhau dưới cùng một URL.

## 12. HTML shell và manifest phải dùng policy khác assets

Một frontend thường có:

```text
/index.html
/asset-manifest.json
/assets/app.9f8d12a4.js
/assets/app.113bd92c.css
```

Assets fingerprinted có thể cache dài; nhưng **HTML shell hoặc manifest trỏ tới chúng phải có khả năng đổi nhanh**.

Ví dụ:

```http
GET /index.html
Cache-Control: no-cache
ETag: "html-build-451"
```

`no-cache` cho phép lưu HTML body nhưng yêu cầu revalidation trước reuse. Nếu trang HTML cá nhân hóa hoặc nhạy cảm, dùng `private`/`no-store` theo policy tương ứng.

### Deploy hai giai đoạn

1. Upload toàn bộ assets mới với hash URLs mới.
2. Kiểm tra assets mới phục vụ 200 và đúng bytes.
3. Publish HTML shell/manifest mới tham chiếu URLs mới.
4. Invalidate hoặc revalidate HTML/manifest theo policy.
5. Giữ assets cũ trong giai đoạn clients cũ và rollback còn cần.
6. Chỉ dọn old assets sau retention window được đo và xác nhận.

**Không đảo thứ tự** thành “deploy HTML mới trước rồi upload JS mới”, vì users có thể thấy HTML tham chiếu một URL chưa tồn tại và nhận 404.

## 13. Tại sao asset cũ cần được giữ khi rollback?

Giả sử:

```text
t0 Browser A có HTML build 450 -> app.old.js.
t1 Deploy build 451, HTML mới -> app.new.js.
t2 Browser B tải HTML 451.
t3 Phát hiện lỗi và rollback HTML về 450.
t4 Browser B còn trang/worker của build 451, vẫn request app.new.js.
```

Nếu quá trình rollback xóa toàn bộ assets build 451 ngay, Browser B có thể gặp 404 khi lazy-load chunks. Ngược lại, nếu deploy mới xóa build 450, Browser A có thể không load được phần còn thiếu.

Cần:

- Giữ old/new assets trong một retention window phù hợp session, service worker và lazy loading.
- Xem asset paths là immutable/content-addressed.
- Tách **rollback HTML pointer** khỏi **xóa artifact**.
- Đảm bảo chunk manifests nhất quán theo build.
- Đo 404 theo asset URL và referer/build.
- Với service worker, có update/activation policy riêng; không đồng nhất Service Worker Cache Storage với browser HTTP cache.

Một code rollback đơn giản không đủ nếu browser đã giữ một dependency graph của phiên bản khác.

## 14. Cache-Control, ETag và 304 sau khi purge

Một response công khai:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300
ETag: "product-p17-rev42"
Content-Type: application/json

{"productId":"p17","revision":42}
```

Khi CDN soft-purged hoặc response hết fresh, nó có thể gửi:

```http
GET /public/products/p17 HTTP/1.1
If-None-Match: "product-p17-rev42"
```

Nếu origin đã có rev43, phải trả 200 với ETag/body mới. Nếu origin trả 304 vì kiểm validator trên Redis L2 còn rev42 dù DB đã rev43, CDN có thể hợp pháp **làm tươi lại cached body rev42** — lỗi nằm ở origin freshness, không phải vì 304 sai protocol.

**ETag phải phản ánh representation thực, và validator path phải đủ dữ liệu để kết luận representation chưa thay đổi.**

### Những giới hạn

- 304 không chứa body representation mới; CDN/browser phải có body cũ để tái sử dụng.
- ETag không mặc nhiên bằng DB revision; có thể là content hash hoặc opaque representation ID.
- Nếu response khác theo locale/currency/variant, ETag phải nhận diện biến thể đó hoặc sử dụng cơ chế validators phù hợp.
- Weak ETag dùng cho semantic validation; byte-for-byte/range cần xem strong validators.
- Một origin tính ETag bằng cách render toàn bộ DB payload có thể giảm băng thông nhưng không giảm source QPS.


## 15. Vary và CDN cache key: purge phải đúng biến thể

Cùng một URL có thể sinh nhiều representations:

```http
GET /public/catalog HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
```

Khi tiếng Anh, tiếng Việt, gzip, Brotli hoặc query parameters làm output khác nhau, HTTP cache phải phân biệt phù hợp. CDN có thể dùng custom cache key hoặc normalizing rules nên cần kiểm tra:

- Purge-by-URL có xóa mọi biến thể theo `Vary` không?
- Query `page=2&sort=price` có nằm trong cache key không?
- CDN có bỏ một số query keys, khác chữ hoa/thường hoặc normalizing path không?
- ETag có phản ánh **representation variant** chứ không chỉ record ID không?
- Có cache ở origin shield, regional edge và nhiều hostnames không?
- CDN có cho phép purge đúng một variant hay cả nhóm, và job API báo trạng thái nào?

**Không sử dụng `Vary: Authorization` hoặc `Vary: Cookie` như một biện pháp thay cho access control.** Một tài nguyên cá nhân hóa thường nên dùng `private` hoặc `no-store` và CDN bypass theo chính sách bảo mật.

## 16. DB commit tới CDN: bốn cửa sổ độ trễ

Một thay đổi product có thể đi qua chuỗi:

```text
t0: DB COMMIT revision 52.
t1: Outbox consumer nhận event.
t2: Redis/Caffeine/origin có thể phục vụ revision 52.
t3: CDN edges/origin shields áp purge hoặc nhận URL version mới.
t4: Browser/client bắt đầu nhận revision 52.
```

Có nhiều độ trễ độc lập:

\[
L_{\text{publication}} = t_2 - t_0
\]

\[
L_{\text{cdn-propagation}} = t_3 - t_2
\]

\[
L_{\text{visible}} = t_4 - t_0
\]

Chỉ cộng các khoảng này thành upper bound nếu từng chặng **được giới hạn thật** và không có đường nạp khác trả stale. Outbox event thất lạc, CDN API lỗi, edge chưa nhận purge hoặc browser còn fresh response đều có thể làm độ mới kéo dài hơn dự kiến.

### Các mốc cần có trong trace và metrics

- DB commit event ID/source revision.
- Độ tuổi outbox event, số retry.
- Source revision origin thực trả.
- Redis/Caffeine revision hoặc generation được trả.
- Purge job ID và trạng thái accepted/completed nếu provider hỗ trợ.
- CDN response revision ở nhiều edge locations.
- Age/Cache-Control trên browser/proxy đường đi thật.

**CDN purge accepted không phải bằng chứng end-to-end freshness.**

## 17. Race purge trước khi origin cập nhật

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB
    participant C as CDN
    participant O as Spring origin
    participant R as Redis L2
    W->>DB: COMMIT rev53
    W->>C: Purge /public/products/p17
    C-->>W: Accepted
    C->>O: Refill sau purge
    O->>R: GET p17
    R-->>O: rev52 (invalidation chưa tới)
    O-->>C: 200 rev52, s-maxage=300
    Note over C: CDN lại cache bản cũ thêm 300s
    W->>R: Invalidate rev52 / publish rev53
```

**Đây là lỗi về thứ tự publication**, không phải bằng chứng purge thất bại.

Biện pháp:

1. DB commit phải hoàn tất trước khi thực hiện invalidation.
2. Đảm bảo origin khi refill có thể đọc rev53 hoặc reject rev52 theo source revision floor.
3. Chỉ gửi CDN purge sau bước nguồn đã sẵn sàng, hoặc thiết kế read guard cho mọi lần refill.
4. Đường ETag/304 không được xác nhận “unchanged” nếu origin chỉ nhìn Redis rev52 khi DB đã rev53 và request cần rev53.
5. Khi event xử lý trùng/đảo thứ tự, dùng source revision và conditional publication.
6. Có reconciliation để phát hiện origin/CDN vẫn rev cũ sau purge.

**Không chỉ “gọi Redis DEL trước rồi CDN PURGE” để khẳng định tính đúng đắn**, vì các L1 ở JVM khác hoặc loader đang chạy vẫn có thể tái nạp rev52.

## 18. Transactional outbox cho CDN invalidation

Không thể gộp DB commit và HTTP purge API thành một giao dịch ACID chỉ bằng Spring `@Transactional`.

Một mẫu đáng tin cậy hơn:

1. Trong cùng DB transaction, cập nhật product và ghi event `ProductChanged(rev54)` vào outbox.
2. Commit.
3. Worker claim outbox event với lease/retry.
4. Worker invalidate hoặc publish Redis/Caffeine version-aware, và xác minh điều kiện origin-ready.
5. Worker gửi purge-by-tag/URL qua adapter nhà cung cấp.
6. Worker ghi lại kết quả accepted/completed theo semantics của provider.
7. Cảnh báo và reconcile khi job lỗi hoặc stale vượt SLO.

```mermaid
flowchart TD
    T["DB transaction"] --> U["Update product rev54"]
    T --> E["Insert outbox ProductChanged rev54"]
    U --> K["Commit"]
    E --> K
    K --> W["Worker idempotent"]
    W --> R["Origin L1/L2 invalidation + revision fencing"]
    R --> P["CDN purge URL/tag"]
    P --> V["Visibility probe / reconcile"]
    V --> M["Record metrics và trạng thái"]
```

**Giới hạn outbox:** atomicity chỉ giữa DB update và outbox row. Việc invalidate Redis, phát purge, đồng bộ POPs và làm browser refresh vẫn là hoạt động downstream có thể lỗi, lặp và đảo thứ tự.

## 19. Idempotency, out-of-order events và generation fencing

Ví dụ:

```text
DB COMMIT rev54
DB COMMIT rev55
Worker B xử lý rev55 trước
Worker A xử lý rev54 muộn
```

Nếu A ghi cache rev54 bằng unconditional `SET` sau khi B đã publish rev55, Redis có thể quay về dữ liệu cũ và CDN sau purge sẽ nạp bản sai.

Cần:

- Source revision monotonic theo aggregate hoặc generation/incarnation ID.
- Cached value có source revision/schema version.
- Atomic version-aware update tại Redis; không ghi revision thấp hơn.
- Bảo vệ khi key bị evict/DEL mà loader cũ vẫn sống (revision floor/versioned key).
- Read path L1/L2 reject revision thấp hơn minimum floor khi nghiệp vụ yêu cầu.
- ETag được xây từ representation mới, không dùng revision sai.
- Mỗi purge có `operationId` để dedupe/batch và retry idempotent.

Một purge lặp lại thường không gây lỗi correctness nhưng có thể làm hit rate giảm và tăng origin QPS. Deduplication giảm chi phí, còn **revision fencing bảo vệ dữ liệu**.

## 20. Một DB update ảnh hưởng nhiều HTTP representations

Một product p17 có thể xuất hiện ở:

```text
/public/products/p17
/public/categories/laptops?page=1
/public/search?q=ultrabook
/public/sellers/s7/items
/public/home/trending
```

Bên trong có thể có thêm Redis keys và Caffeine entries tương ứng. Purge detail URL không bảo đảm category/search/home đã hết stale.

### Dependency strategy

- Chi tiết sản phẩm dùng tag theo product.
- Category page dùng tag theo category hoặc projection version.
- Search results khó liệt kê toàn bộ dependencies có thể dùng index generation, TTL ngắn và controlled invalidation.
- Homepage dùng tag theo slot/content campaign.
- Một thay đổi có thể purge nhiều tags, nhưng **không** dùng tag global quá rộng cho mọi product update.
- Event cần chứa đủ tenant/scope/category/revision để xác định tags/keys.
- Không mang PII hoặc credentials trực tiếp vào public tag headers.

### Bảng gợi ý

| Representation | Dependency gợi ý | Cách invalidation |
| --- | --- | --- |
| Product p17 | product:p17 | Purge tag/URL detail |
| Category laptops | category:laptops, index:rev | Tag hoặc generation |
| Seller listing | seller:s7 | Tag hoặc narrow TTL |
| Search results | search-index-generation | Version/pointer/short TTL |
| Public site configuration | config:rev129 | Immutable version URL + current pointer |

**Dependency graph là trách nhiệm ứng dụng.** CDN không thể suy từ một DB row update rằng những URLs nào cần purge nếu bạn không cung cấp logic/metadata.

## 21. Tag quá rộng và quá hẹp đều gây lỗi

Một tag như `all-products` đơn giản để purge, nhưng cứ mỗi price update lại xóa cả catalog, gây hàng nghìn edge misses.

Một tag `product:p17` chỉ ảnh hưởng detail nếu list pages không gắn tag đó hoặc không tham chiếu dependency khác. Để chọn granularity cần đo:

- Số representations trung bình bị invalidate/update.
- Số requests/s đổ về origin sau purge.
- Độ phức tạp và tính đầy đủ của dependency graph.
- Quota tags/object và purge calls.
- Tần suất source updates và burst.
- Độ mới yêu cầu của các loại pages.
- Tỷ lệ stale phản ánh lỗi khi bỏ sót tag.

Có thể dùng một bộ tag theo projection, không nhất thiết provider hỗ trợ tag hierarchy:

```text
catalog:global
category:laptops
seller:s7
product:p17
```

Một HTML page có thể mang nhiều tags hoặc một service ánh xạ event → tags. Mọi tag cần canonical form, schema version và kiểm thử collisions.

## 22. CDN purge API là vendor-specific

Ví dụ minh họa một **internal invalidation adapter**, không phải endpoint chuẩn của CDN:

```http
POST /internal/cdn-purge/jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <service-credential>

{
  "operationId": "product-p17-rev55",
  "scope": "public-catalog",
  "mode": "tag",
  "tags": ["product:p17", "category:laptops"],
  "minimumRevision": 55
}
```

Adapter cần:

1. Validate caller, zone, domain và danh sách tags/URLs theo allowlist.
2. Normalize URL/query giống CDN cache key thực.
3. Call provider API với token trong secret manager.
4. Phân biệt HTTP response accepted và propagation completed nếu API có job tracking.
5. Có retry budget, backoff+jitter, rate limit và circuit breaker.
6. Batch purge đúng limits; không làm nổ job count khi source update burst.
7. Dedupe operationId, tránh purge trùng không cần thiết.
8. Ghi metrics/trace không log secret, raw PII hoặc user access tokens.
9. Có visibility probes kiểm tra value thực được trả.
10. Không tự fallback `purge-all` khi một tag sai tên.

**API purge thành công về vận chuyển không chứng minh CDN đã đạt source revision mới.**

## 23. Java worker pseudocode: bất biến thực thi

```java
public record ProductChanged(
    String tenantId,
    String productId,
    long sourceRevision,
    String eventId
) {}

public interface CdnInvalidationPort {
    void purgeTags(String operationId, List<String> tags);
}

public final class ProductCdnInvalidationWorker {
    private final OriginCacheCoordinator origin;
    private final CdnInvalidationPort cdn;
    private final OutboxStore outbox;

    public void handle(OutboxMessage message) {
        ProductChanged event = parseEvent(message);

        // Chặn loader cũ và chỉ đánh dấu origin ready khi điều kiện đạt.
        origin.ensurePublishedOrInvalidated(event);

        // Gửi qua adapter provider với quota, deadline và idempotency.
        cdn.purgeTags(event.eventId(), origin.tagsFor(event));

        // Đánh dấu handled theo semantics delivery đã thỏa thuận.
        outbox.markHandled(message.id());
    }
}
```

Code là **pseudocode kiến trúc**: classes/interfaces/methods do ứng dụng hiện thực, phải bổ sung import/config, retry/leases, transaction state và crash recovery.

### “Origin ready” có nghĩa gì?

- Redis invalidation thành công và DB loader tiếp theo chắc chắn đọc nguồn version hợp lệ; **hoặc**
- Read path có minimumRevision/generation guard đủ tin cậy; **hoặc**
- Versioned representation được publish immutable dưới URL mới trước khi pointer đổi.

Nếu worker chỉ “gửi thông báo invalidate tới 12 JVM” mà không biết các JVM đã nhận, chưa thể tuyên bố origin ready hoàn toàn. Một L1 cũ hoặc loader hoàn tất muộn vẫn có thể trả dữ liệu cũ.

## 24. Spring Boot: public versioned resource endpoint

Đối với snapshot public bất biến theo revision:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicConfigController {
    private final PublicConfigSource source;

    public PublicConfigController(PublicConfigSource source) {
        this.source = source;
    }

    @GetMapping("/public/config/{revision}")
    public ResponseEntity<ConfigSnapshot> byRevision(
            @PathVariable long revision) {
        ConfigSnapshot snapshot =
            source.loadImmutableSnapshot(revision);

        return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofDays(365))
                    .cachePublic()
                    .immutable())
            .eTag("\"config-rev-" + revision + "\"")
            .body(snapshot);
    }
}
```

`PublicConfigSource`/`ConfigSnapshot` là types ứng dụng. Kiểm tra API theo Spring Framework version thực; production cần 404 policy, auth/public classification, serializer/content variants và source timeout.

**Điều kiện:** URL `/public/config/128` luôn trả cùng representation, không tự truy vấn “latest config” rồi trả revision 129 dưới URL 128. Nếu nội dung thực còn thay theo locale/tenant, cần đưa vào URL/key hoặc Vary + đúng phân loại private/public.

## 25. Current pointer: nơi phải nhận phiên bản mới

Có thể dùng:

```text
/public/config/current
/public/config/128
/public/config/129
```

Response cho current pointer:

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "config-pointer-129"
Content-Type: application/json

{"revision":129,"url":"/public/config/129"}
```

Browser có thể lưu pointer nhưng cần revalidate trước reuse. Khi nhận revision 129, nó request URL mới; rev128 vẫn có thể ở browser/CDN.

Nếu `current` có CDN TTL 10 phút, client có thể không biết revision mới trong 10 phút dù snapshot URL có hash/revision. **Một URL mới không tự “push” tới người dùng**.

### Lưu ý

- Pointer phải được publish **sau khi artifact revision mới đã sẵn sàng**.
- ETag của pointer đổi khi mapping đổi.
- Rollback pointer không nhất thiết xóa bản mới.
- Có thể cần explicit CDN purge pointer URL/tag khi revision update có deadline ngắn.
- Nếu pointer chứa tenant-private config, không dùng public caching mặc định.
- Event/order generation phải ngăn pointer bị worker cũ ghi lùi.

## 26. Static assets: manifest và quy trình release an toàn

Một build manifest có thể là:

```json
{
  "buildId": "451",
  "entry": "/assets/app.a3fbc121.js",
  "styles": ["/assets/app.91d33fb2.css"],
  "chunks": {
    "checkout": "/assets/checkout.09ce46de.js",
    "catalog": "/assets/catalog.c77d5318.js"
  }
}
```

Quy trình:

1. Build deterministic theo dependency lockfile/pipeline.
2. Gắn hash từ content (hoặc build ID với tính bất biến được kiểm soát).
3. Upload toàn bộ JS/CSS/chunks/icons mới trước.
4. Verify HTTP 200, bytes, content-type và cache headers của các URLs mới.
5. Publish HTML/manifest trỏ các hashed assets mới.
6. Purge hoặc force revalidation **HTML/manifest**, không purge mọi hashed assets.
7. Canary và quan sát JS errors, 404, edge hit/miss và origin QPS.
8. Giữ old assets qua rollback/clients cũ; cleanup theo retention policy.
9. Khi rollback, đổi HTML pointer về build cũ, tránh xóa build mới ngay.

**Không phát HTML mới trước khi tất cả referenced assets có thể truy cập**, vì một edge MISS của new JS có thể cache 404 và phá trải nghiệm cho các clients đầu tiên.

## 27. Dynamic API: kết hợp CDN và Redis/Caffeine revision

Ví dụ:

```text
GET /public/products/p17
  CDN -> Spring Boot
          Caffeine L1 -> Redis L2 -> DB
  HTTP 200, ETag "p17-rev56", body.sourceRevision=56
```

DB commit rev57 cần:

- Source read path biết minimum revision 57 khi business yêu cầu.
- L1/L2 invalidate hoặc conditionally publish rev57.
- CDN purge URL/tag hoặc chờ freshness window phù hợp.
- Origin không trả 304 trên ETag rev56 sau khi representation đã đổi.
- Edge probing/metrics xác nhận rev57 được trả thực ở các routes/POPs.

Một **pseudocode** read guard:

```java
ProductSnapshot readWithFloor(ProductKey key, long minRevision) {
    ProductSnapshot a = caffeine.getIfPresent(key);
    if (acceptable(a, key, minRevision)) return a;

    ProductSnapshot b = redis.find(key);
    if (acceptable(b, key, minRevision)) return b;

    try (SourcePermit permit = sourceBudget.acquireOrReject()) {
        ProductSnapshot fresh = db.loadAtLeastRevision(key, minRevision);
        publishIfRevisionCurrent(key, fresh);
        return fresh;
    }
}
```

Đây không phải API framework hoàn chỉnh: phải phân biệt MISS/ERROR/NEGATIVE_HIT, deadlining, tenant auth, loader races và revision floor khi key không tồn tại.

## 28. Không dùng versioned URL cho mọi resource một cách máy móc

| Loại tài nguyên | Chiến lược phù hợp để thử |
| --- | --- |
| JS/CSS fingerprinted | URL content hash + TTL dài/immutable |
| Static image có version | URL hash hoặc upload path bất biến |
| HTML shell | no-cache + ETag / targeted purge |
| Public config snapshot | Version URL + current pointer |
| Product detail cập nhật liên tục | Same URL + ETag/TTL/purge |
| Category/search listing | Tags/generation + TTL |
| Account/permission | private/no-store, không shared cache tùy tiện |
| Checkout amount | Source-authoritative, không dùng CDN stale làm quyết định |

Một API thay đổi theo mỗi DB update có thể phát sinh vô số URLs phiên bản. Nếu client phải gọi một endpoint current version để tìm URL mỗi lần, chi phí không hề biến mất. Ngược lại, giữ một URL cố định mà gắn `?v=now()` mỗi request sẽ triệt tiêu cache hits; một số CDN còn bỏ query nên không đảm bảo versioning.

**Chọn versioned URLs khi tài nguyên thực sự immutable và có cách đáng tin để client nhận pointer mới.** Chọn purge/validation cho những resource có identity ổn định nhưng representation biến đổi.


## 29. Cache-Control và CDN stale behavior sau invalidation

Một response có thể phát:

```http
Cache-Control: public, max-age=20, s-maxage=120, stale-while-revalidate=30
ETag: "catalog-rev57"
```

Đối với shared CDN, `s-maxage=120` có thể đặt freshness lifetime 120 giây, khi đủ điều kiện. Khi hết fresh, `stale-while-revalidate=30` có thể cho cache phục vụ bản stale trong cửa sổ thích hợp khi background revalidation diễn ra, **nếu CDN hỗ trợ và policy không cấm**.

### Sau soft purge

Soft purge có thể đánh dấu item stale **trước TTL**. Việc cache vẫn phục vụ stale hay buộc đợi origin phụ thuộc provider config, các directive, trạng thái origin và cách provider triển khai soft purge. Không có một timeline “soft purge luôn serve stale đúng 30s” áp dụng cho mọi CDN.

### Sau hard purge

Nếu mapping đã bị loại, cache có thể không còn body cũ để phục vụ stale hoặc trả 304-based reuse trên mapping đó. Một refill nhiều edge gây origin load spike.

### must-revalidate / no-cache

- `no-cache`: không reuse stored response nếu chưa revalidate thành công.
- `must-revalidate`: không reuse stale response mà không revalidate thành công.
- `stale-while-revalidate` và `stale-if-error`: extensions cho phép stale trong những điều kiện nhất định, không nên giả định chúng được dùng để bỏ qua các directive cấm reuse stale.
- `no-store`: không lưu HTTP response, nên purge thường không có vai trò trên response tuân thủ chỉ thị này.

**Thiết kế stale policy phải đồng bộ với nghiệp vụ và kiểm thử trên CDN thực**, thay vì xếp nhiều directives “cho chắc”.

## 30. Cache negative responses: 404 cũng có thể được lưu

Một entity vừa được tạo:

```text
t0 CDN có GET /public/products/new -> 404 cached.
t1 DB COMMIT product new rev1.
t2 Origin trả 200 rev1.
t3 CDN vẫn coi 404 cached là fresh (nếu policy cho phép).
t4 User nhìn thấy 404 dù DB đã có.
```

Một số response `404` có thể được cache theo explicit hoặc heuristic freshness khi đủ điều kiện. Vì vậy không được chỉ thiết kế purge cho response 200.

### Những câu hỏi phải đặt

- Route có negative-cache policy rõ hay đang dựa vào default?
- CDN có edge TTL riêng cho 404/410/5xx không?
- Khi CREATE/RESTORE, event có purge URL/tags tương ứng không?
- Khi DELETE, các cached 200 listings/detail có được invalidated không?
- Negative 404 có kèm tenant/permission context không?
- Lỗi DB timeout có bị chuyển thành 404 rồi cache sai không?
- Browser có nhận Cache-Control phù hợp cho response lỗi không?

Đối với new asset URL, nếu HTML publish trước khi asset được upload, CDN có thể cache 404 cho asset theo config, khiến lần upload sau vẫn chưa được nhìn thấy ngay. **Thứ tự upload assets → publish HTML** là một biện pháp phòng ngừa.

## 31. DELETE, RESTORE và resource incarnation

Một API sản phẩm có thể trải qua:

```text
rev8:  product p17 tồn tại.
rev9:  product p17 bị DELETE.
rev10: product p17 được RESTORE hoặc tạo lại.
```

Nếu cache key chỉ có `product:p17` và một old-loader đang giữ rev8, nó có thể put lại rev8 sau khi rev9 đã bị xóa. Nếu DELETE được biểu diễn chỉ bằng `DEL` trong Redis, sau đó Redis không còn marker cho biết rev9 là minimum revision.

Cần cân nhắc:

- Tombstone hoặc generation token giữ đủ lâu theo load/retry window.
- Resource incarnation ID khi revision reset sau recreate.
- Conditional Redis/cache publication với revision/generation.
- After-commit invalidation cả detail, listing, search và cached 404.
- CDN tag/URL purge theo sự kiện DELETE và RESTORE.
- Không cho edge serve old 200 trái hợp đồng khi DELETE ảnh hưởng quyền riêng tư.
- Với tài nguyên nhạy cảm, no-store/authoritative validation thay vì chấp nhận stale stale-if-error.

**Một purge đúng nhưng origin revive rev8 từ loader cũ vẫn gây lỗi.** Đây là lý do invalidation cần đi cùng version fencing.

## 32. CDN purge propagation: eventual consistency giữa POPs

CDN có thể có nhiều Points of Presence (POPs), regional caches, shield layers và internal queues.

```text
Purge accepted at t0.
POP A applied at t0+0.1s.
POP B applied at t0+1.8s.
Shield C processed at t0+3.4s.
Browser D still has fresh private cache until its own policy forces revalidation.
```

Những thời điểm này **chỉ là ví dụ minh họa**, không phải SLA của bất kỳ nhà cung cấp nào.

Một purge request có thể có:

- Network acceptance time.
- Job queueing time.
- Edge propagation time.
- Refill/revalidation time.
- Time until **source revision mới thực sự được phục vụ**.

Đừng lấy HTTP `200 OK`/`202 Accepted` của purge API làm completion latency nếu provider trả về job ID chưa hoàn tất. Cũng đừng suy ra edge toàn cầu mới chỉ từ một GET ở cùng vùng mạng.

### SLO thực tế

Ví dụ: “99,9% public catalog updates phải được nhìn thấy trên một tập POPs đã xác định trong vòng 20 giây sau DB commit, với điều kiện data classification và failure policy đã công bố.”

Đo source revision trên response, không chỉ đọc header `Age` hay xem purge job thành công.

## 33. Multi-CDN và origin shield: nhiều lớp cần chính sách

Một kiến trúc có thể là:

```text
Browser -> CDN A hoặc CDN B
        -> regional shield
        -> reverse proxy
        -> Spring Boot origin
        -> Caffeine L1 / Redis L2 / DB
```

Nếu đổi traffic giữa CDN A và B mà chỉ purge A, CDN B có thể còn bản cũ. Nếu shield giữ cache theo rule khác edge, edge MISS có thể nhận rev cũ từ shield.

Để tránh lệch trạng thái:

1. Mọi CDN có cache-key schema và response policy tương thích.
2. Invalidation worker xác định tất cả providers/zones liên quan.
3. Ghi trạng thái purge độc lập cho từng provider.
4. Versioned assets được upload và có thể truy cập từ **mọi origin bucket/CDN** trước khi HTML trỏ tới.
5. Có recovery khi một provider API unreachable.
6. Có read probes qua từng route/provider.
7. Không thay traffic weight trước khi đảm bảo schema/version hiện hành phù hợp.

**Multi-CDN tăng khả năng dự phòng nhưng cũng tăng số cache copies và đường invalidation cần quản lý.**

## 34. Quota, rate limits và batch purge

CDN purge APIs thường có giới hạn theo API key, zone, số URLs/tags trong một batch hoặc số requests/phút. Các con số thay đổi theo vendor, plan và thời gian, nên phải lấy từ hợp đồng/dịch vụ hiện tại.

Nếu ứng dụng update 2.000 products/s và mỗi update tạo 5 purge requests:

\[
Q_{\text{purge-attempt}}=2.000\times5=10.000/s
\]

Đây có thể là tải lớn không cần thiết, tạo rate-limit errors và backlog ngay cả khi origin vẫn khỏe.

### Kỹ thuật điều tiết

- Dedupe `operationId` và đồng nhất các product events có revision tăng.
- Coalesce nhiều updates cùng dependency tag trong một cửa sổ nhỏ khi freshness SLO cho phép.
- Batch theo provider quota/size.
- Rate limit per-zone/per-provider, có bounded queue.
- Retry only retryable errors, exponential backoff với jitter.
- Ưu tiên correctness-critical invalidations hơn marketing content nếu chính sách phân loại cho phép.
- Theo dõi queue age và deadline; quá hạn phải alarm/escalate, không xóa event im lặng.
- Không dùng purge-all làm fallback mỗi khi API báo rate limit.

**Coalescing cũng cần revision guard:** nếu chỉ giữ event mới nhất, mọi dependency phát sinh từ các events trung gian phải được bao phủ, không làm mất danh sách affected URLs.

## 35. Purge-all có thể tạo cache avalanche

Giả sử:

- Traffic tới CDN: 40.000 GET/s.
- Bình thường edge hit rate 95%, origin thấy khoảng 2.000/s.
- Sau purge-all, trong 10 giây đầu edge hit rate tạm chỉ 30%.
- Source DB có ngân sách refill giới hạn.

Khi đó origin QPS có thể tăng:

\[
Q_{\text{origin,normal}}
=40.000(1-0{,}95)=2.000/s
\]

\[
Q_{\text{origin,after-purge}}
=40.000(1-0{,}30)=28.000/s
\]

Tức origin request rate trong ví dụ tăng **14 lần**. Nếu origin Redis L2 cũng miss do invalidation cùng lúc, DB có thể chịu tải gần 28.000/s thay vì mức baseline — một cache avalanche nghiêm trọng.

### Biện pháp bảo vệ

- Purge chính xác theo URL/tag, không global khi không cần.
- CDN origin shield/request collapsing nếu provider hỗ trợ.
- Prewarm hot URLs có ngân sách giới hạn.
- Caffeine L1/Redis L2 còn hợp lệ hoặc dùng version-aware refill.
- Per-key single-flight và global DB bulkhead/source QPS.
- TTL jitter khi thích hợp để tránh đồng loạt expiry.
- Retry limits, circuit breaker, load shedding.
- Chiến lược soft purge/stale chỉ khi domain cho phép.

**Không cố “sửa latency” bằng việc xóa hết cache liên tục.** Nhiều cache misses đồng loạt có thể làm p99 và error rate tăng mạnh.

## 36. Có thể giảm số purge bằng versioned resources

Nếu một frontend deployment tạo 2.000 asset files, purge từng asset URL qua API mỗi lần deploy là không cần thiết khi tất cả URLs là content-addressed immutable.

Thay vì:

```text
Purge /assets/app.js
Purge /assets/vendor.js
Purge /assets/style.css
...
```

hãy phát:

```text
/assets/app.9f8d.js
/assets/vendor.b771.js
/assets/style.aa23.css
```

rồi chỉ làm mới/purge:

```text
/index.html
/asset-manifest.json
```

Nếu 2.000 assets là immutable và manifest nằm trong hai URLs logic, có thể giảm thao tác invalidation từ hàng nghìn URLs xuống vài pointers, đồng thời giữ hit rate cao cho assets cũ và mới.

**Đổi URL không khiến HTML shell tự chuyển version.** Pointer URL vẫn cần short TTL/revalidation/targeted purge; đó là phần không thể bỏ qua.

### Versioning có cái giá khác

- Storage giữ nhiều generations.
- CDN miss cho lần đầu tải URL mới.
- Build system phải không phát file trùng tên mà khác bytes.
- Retention/rollback và dependency graph cần được quản lý.
- HTML manifest cần đọc được trong chế độ frontend offline/service worker nếu ứng dụng hỗ trợ.

## 37. Security: purge API là bề mặt quyền lực cao

Một endpoint nội bộ cho phép purge CDN có thể gây denial of service nếu bị lạm dụng:

- Purge toàn bộ zone khiến origin chịu miss storm.
- Purge tài nguyên user khác, làm mất hit rate hoặc lộ hoạt động.
- Gửi URL tùy ý có thể gây lỗi routing/proxy hoặc SSRF trong adapter tự viết.
- Dùng tags không được normalize có thể xóa nhầm nhóm dữ liệu.
- Lộ purge credential cho phép attacker ảnh hưởng nhiều domains.

### Cần bảo vệ

1. Scope credentials theo zone/provider, quyền hạn tối thiểu.
2. Phân quyền riêng cho purge-all (nếu cần), không cấp chung cho worker hàng ngày.
3. Allowlist hostname, path và tag schemas.
4. Validate/normalize URL; không tự fetch arbitrary user-provided URLs.
5. Có audit log operationId, scope, actor/service, số objects affected nếu provider trả thông tin.
6. Rate limits/bulkhead cho invalidation requests.
7. Rotate secrets và không log tokens.
8. Cảnh báo purge-all hoặc volume bất thường.
9. Có human review cho purge diện rộng.
10. Không biến một webhook hoặc public API thành một direct purge endpoint không xác thực.

**Một cache không chứa dữ liệu nhạy cảm vẫn có thể là mục tiêu để gây overload thông qua purge liên tục.**

## 38. Vary, Authorization, Cookie và cache poisoning

Một response cá nhân hóa:

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Set-Cookie: session=...
Content-Type: application/json

{"userId":"A","role":"admin"}
```

là cấu hình nguy hiểm nếu CDN lưu và phục vụ cho người dùng khác. `Cookie` hoặc `Set-Cookie` không tự là bằng chứng mọi shared caches sẽ không lưu; explicit public directives, edge rules hoặc custom cache key có thể thay đổi thực tế.

Với dữ liệu private:

```http
Cache-Control: no-store
```

hoặc `private` khi cho phép private browser cache theo policy được duyệt.

### Cache poisoning khi key bỏ input

Origin có thể dựng link từ `X-Forwarded-Host` hoặc query `locale`, nhưng CDN không đưa input đó vào cache key. Một request chứa input độc hại hoặc biến thể không phù hợp làm CDN giữ response sai rồi phục vụ cho nhiều người.

Giải pháp:

- Trusted proxy header handling và canonical host allowlist.
- Cache key bao gồm mọi input thực sự ảnh hưởng public representation.
- `Vary` và edge config được kiểm tra cùng nhau.
- Kiểm tra hai users/tenants/locales khác nhau.
- Không public-cache response có auth/permission differences.
- Không chỉ purge sau cache poisoning: **phải sửa key/response policy** để lỗi không tái diễn.

### Dữ liệu đã bị shared-cache nhầm

Khi có nghi ngờ lộ dữ liệu, ưu tiên chặn shared reuse, targeted purge theo khả năng, kiểm tra truy cập và điều tra sự cố bảo mật. CDN purge không xóa được mọi bản copy đã phát tới client hoặc logs.


## 39. Kiểm tra bằng curl: biết mình đang đo tầng nào

Một response public có thể kiểm tra qua CDN:

```bash
curl -sS -D - -o /dev/null \
  "https://shop.example.com/public/products/p17"

curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "product-p17-rev57"' \
  "https://shop.example.com/public/products/p17"

curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://shop.example.com/public/products/p17"
```

Quan sát:

- HTTP status `200`/`304`.
- `Cache-Control`: `max-age`/`s-maxage`/`no-cache`.
- `ETag`, `Date`, `Age`, `Vary`.
- CDN-specific `HIT/MISS/REVALIDATED/BYPASS` indicators nếu provider có.
- Header nguồn cho biết public revision khi được phép để phục vụ test.
- Host/route thực sự đi qua CDN hay đang bypass origin.

**Quan trọng:** curl mặc định **không duy trì browser HTTP cache giữa các lệnh**. Hai lệnh curl liên tiếp không chứng minh browser hit, nhưng có thể cho thấy behavior tại CDN và conditional request. Muốn test browser, dùng DevTools hoặc automation có cache thật, tắt/bật “Disable cache” đúng mục đích test.

### Trước và sau purge

1. Gửi một GET để CDN cache URL, ghi ETag/Age/body revision.
2. Cập nhật nguồn tới revision R trong staging.
3. Xác nhận origin bypass CDN đã có R.
4. Gửi purge job và lưu operationId/job state.
5. Thử GET qua CDN ở nhiều điểm đo nếu có.
6. Assert không tiếp tục trả revision dưới R ngoài cửa sổ SLA.
7. Kiểm tra hit rate và source QPS sau purge.
8. Không để test chạy purge-all vào zone production.

## 40. Kiểm thử deterministic: không dùng sleep để đo propagation

Một test như sau dễ flaky:

```text
Update DB rev58
sleep(100ms)
GET CDN
assert rev58
```

Vì propagation, outbox delivery, edge refill và network không có bound 100 ms mặc định.

### Cấu trúc kiểm thử tốt hơn

- **Unit test invalidation planner:** từ `ProductChanged(rev58)` sinh đúng tags/URLs, có tenant and variant scope.
- **Outbox integration test:** DB UPDATE và event trong cùng commit; rollback không tạo event committed.
- **Worker idempotency:** cùng event được gửi hai lần, không làm downgrade Redis và không tạo purge storm.
- **Out-of-order:** event rev59 xử lý trước rev58; source/cache revision không lùi.
- **Origin readiness:** CDN refill sau purge phải nhìn thấy rev tối thiểu hoặc fail theo policy.
- **Cached 404 CREATE:** trước CREATE có 404, sau CREATE phải có đường invalidation trả 200 đúng.
- **HTML-before-assets protection:** manifest chỉ publish khi mọi referenced assets tồn tại.
- **Rollback:** HTML/manifest quay về build cũ mà cả old/new assets còn truy cập được.
- **Provider failure:** purge API timeout/429/5xx; worker retry/bounded queue và còn event.
- **Edge propagation:** đo theo cửa sổ/hạn mức được công bố; không assert một số ms tùy tiện.
- **Security variants:** hai users/tenants/locales không nhận lẫn response.
- **Cache avalanche:** batch purge hoặc purge diện rộng được mô phỏng dưới nguồn có capacity giới hạn.

Với race giữa loader và DB write, dùng `CountDownLatch`/controlled Future để khóa loader rev58, commit rev59, rồi cho loader hoàn tất; assert revision vẫn không lùi.

### Định nghĩa pass có ý nghĩa

Một test **purge HTTP 200** không đủ. Cần xác minh:

- Invalidation được gửi đúng scope.
- Origin đáp ứng minimum source revision.
- CDN đọc lại đúng representation.
- API vẫn trong source load/latency budget.
- Mọi failure path giữ hoặc report event cho retry/reconcile.

## 41. Đo “đã purge” khác “đã fresh”

Có ít nhất ba loại metric:

| Nhóm | Ví dụ | Diễn giải |
| --- | --- | --- |
| **Control plane** | Purge requests/accepted/completed/failed; provider job queue age | Invalidation control plane hoạt động? |
| **Data plane** | CDN HIT/MISS/BYPASS, Age, 304, origin fetches, response bytes | Response được phục vụ theo con đường nào? |
| **Business freshness** | Source commit→response revision visibility, stale-served age, mismatch | Người dùng có nhận bản nghiệp vụ mới không? |

Metric đề xuất:

- `cdn_purge_requested_total`, `cdn_purge_failed_total` theo scope/mode.
- `cdn_purge_api_latency_seconds`; retry/rate-limit counters.
- `cdn_purge_outbox_age_seconds` và backlog size.
- `cdn_propagation_seconds` khi đo được từ provider/probe.
- `cdn_http_hit_ratio` và origin request rate.
- `cdn_304_revalidation_total`/response body bytes.
- `cdn_response_source_revision` ở probes kiểm soát, không high-cardinality labels.
- `source_commit_to_visible_seconds` theo region/cache group.
- `cache_origin_stale_rejected_total`.
- `redis_l2_hit_ratio`, `caffeine_l1_hit_ratio` (conditional).
- `db_fallback_qps`, DB pool wait/timeout, API p95/p99.

**Không dùng Age làm nguồn dữ liệu duy nhất để đo stale sau DB commit.** Một edge response có Age=0 vẫn có thể chứa rev cũ nếu origin vừa trả một value stale và CDN mới cache.

### Phân loại nhãn có cardinality thấp

Dùng cache group, route template, invalidation mode, provider, zone class, outcome. Không đưa raw cache key, email/user ID, token hoặc hàng triệu product IDs vào metric labels.

## 42. Tính toán cost: từ hit rate tới origin QPS

Một website có:

- 25.000 GET/s qua CDN.
- Edge HIT rate 96% bình thường.
- Redis L2 HIT rate 90% trong số requests thực sự tới origin.
- Một batch invalidation khiến edge HIT rate còn 40% trong 30 giây.
- DB chỉ chịu được 2.000 additional source reads/s trong cửa sổ sự cố.

Bình thường:

\[
Q_{\text{origin}}=25.000(1-0{,}96)=1.000/s
\]

\[
Q_{\text{DB}}=1.000(1-0{,}90)=100/s
\]

Sau batch invalidation:

\[
Q_{\text{origin,batch}}=25.000(1-0{,}40)=15.000/s
\]

Nếu Redis L2 vẫn đạt 90% HIT:

\[
Q_{\text{DB,batch}}=15.000(1-0{,}90)=1.500/s
\]

Mức này còn dưới 2.000/s **additional budget** theo cách diễn giải đơn giản, nhưng CPU/network của Spring Boot/Redis vẫn phải phục vụ 15.000 origin requests/s. Nếu cùng lúc Redis cũng cold và HIT rate còn 50%:

\[
Q_{\text{DB,both-cold}}=15.000(1-0{,}50)=7.500/s
\]

Lúc này DB vượt ngân sách rất lớn. Cần test **đồng thời CDN purge và L2 miss**, không chỉ edge cache warm.

Đây là mô hình đơn giản bỏ qua 304, prefetch, refresh, per-key contention và dynamic variants. Benchmark production-like phải dựa trên distribution thực tế.

## 43. Case study: thay đổi catalog nhiều URLs

Bối cảnh:

- Product p17 được cập nhật 50 lần/ngày.
- P17 xuất hiện trong detail, category, seller listing và search.
- API public có Redis L2 và Caffeine L1.
- CDN `s-maxage=300` cho category.
- Nghiệp vụ muốn thay đổi hiển thị trong khoảng thời gian đã được công bố.
- Một số người dùng có price tier riêng.

### Phân tích

1. Detail public không được trộn price tier riêng trong body cache shared.
2. Origin cache envelope chứa source revision và schema/tenant/locale.
3. DB commit tạo outbox event revision mới.
4. Consumer invalidate/update origin và gửi CDN purge theo product/category tags.
5. Read path reject old loader results.
6. Search index có lag riêng: purge search trước khi index cập nhật có thể chỉ cache lại kết quả cũ.
7. Nếu category cần được revalidate nhanh, cân nhắc TTL ngắn hoặc index-generation pointer.
8. Price tier/private response dùng private/no-store hoặc route riêng, không gắn public CDN policy.

### Kết quả mong muốn

- Một update chỉ ảnh hưởng những URLs/projections có dependency.
- CDN purge không refill từ Redis stale.
- Không cross-user/tenant leak.
- Trường hợp outbox/purge failure có retry và được phát hiện trước khi SLO vi phạm nghiêm trọng.
- DB QPS không tăng đột biến khi nhiều products cùng update.

**Điểm khó nhất thường là dependency graph + thứ tự publication**, không phải cú pháp lệnh purge.

## 44. Case study: frontend deployment và rollback

Một SPA build 451 dùng:

```text
/index.html -> /assets/app.a3fbc121.js
             /assets/catalog.c77d5318.js
```

Build 452 dùng:

```text
/index.html -> /assets/app.6d920f11.js
             /assets/catalog.19ea50bc.js
```

### Release an toàn

1. Upload mọi assets 452.
2. Verify mọi URL mới tồn tại, bytes match hash.
3. Publish HTML 452 và purge/revalidate `/index.html`.
4. Theo dõi 404/chunk load errors/HTTP HIT rate.
5. Giữ assets 451 phục vụ clients vẫn có HTML 451.

### Rollback

1. Repoint HTML/manifest về 451.
2. Purge/revalidate HTML/manifest.
3. **Không xóa assets 452 ngay**, vì clients đang chạy 452 có thể lazy-load chunks.
4. Theo dõi client-version distribution và lỗi.
5. Dọn generations theo retention window đã định.

### Các lỗi dễ bỏ sót

- CDN đã cache 404 asset 452 vì publish HTML trước assets.
- Service Worker giữ HTML/assets không theo policy HTTP mong đợi.
- Browser back/forward cache hiển thị state cũ, không phải HTTP cache stale.
- HTML chứa một JS chunk URL cũ đã bị xóa.
- Query-string cache key bị CDN ignore nếu build dùng `?v=452` thay content-hash path.

**Versioned assets là chiến lược tránh purge hiệu quả nhưng vẫn cần quản lý pointer và retention.**

## 45. Bài tập tổng hợp

Giả sử:

- CDN nhận 30.000 GET/s.
- Edge HIT rate bình thường 95%.
- Spring Boot origin dùng Caffeine L1 hit 75% trên origin requests.
- Redis L2 hit 90% trên những lần L1 miss.
- DB an toàn với 500 additional reads/s.
- CDN có một product tag `product:p17` và một category tag `category:laptops`.
- DB commit product p17 revision 81 ở t=0.
- Redis vẫn revision 80 đến t=2s; một L1 pod giữ 80 đến t=10s nếu không có version guard.
- CDN purge tag được accepted t=1s.
- 2.000 JS assets dùng content hash; HTML shell được thay mỗi deploy.

### Câu hỏi

1. Origin nhận bao nhiêu requests/s bình thường?
2. DB nhận bao nhiêu source loads/s trong mô hình lý tưởng?
3. Nếu purge lúc t=1s và CDN refill ở t=1,5s, có thể cache rev80 lại không?
4. Chỉ đặt Redis TTL 1 giây có sửa L1 rev80 và CDN re-cache cũ không?
5. Nếu edge HIT giảm xuống 30% sau purge-all, origin requests/s là bao nhiêu?
6. Giả sử L1/L2 hit rates giữ nguyên, DB reads/s khi đó là bao nhiêu? Có vượt budget không?
7. Khi product p17 xuất hiện trong category page, purge chỉ product tag có chắc đủ không?
8. Vì sao việc ETag còn `"p17-rev80"` và origin trả 304 sau DB commit có thể gây lỗi?
9. Để publish 2.000 JS assets build mới, có nên purge 2.000 URLs mỗi deploy không?
10. Nếu HTML mới được phát nhưng chunk mới 404, cần kiểm tra thứ tự deploy nào?
11. Nếu purge API trả 202 Accepted, có thể đánh dấu visibility SLO đạt ngay không?
12. Nếu product page chứa giá riêng theo user, phải thay đổi policy CDN ra sao?

### Gợi ý đáp án

**1. Origin QPS:**

\[
30.000(1-0{,}95)=1.500/s
\]

**2. DB loads qua hai tầng:**

\[
1.500(1-0{,}75)(1-0{,}90)=37{,}5/s
\]

Đây là mức trung bình theo giả định xác suất/hit rates, không phải số nguyên request trong một giây cụ thể.

**3. Re-cache rev80:** có. Redis rev80 đến t=2s; origin cũng có thể đọc rev80 từ L1 đến t=10s. CDN purge accepted không đảm bảo origin fresh.

**4. TTL Redis:** không đủ. L1 và CDN có TTL/phiên bản riêng; cần source revision, invalidation ordering và read guard.

**5. Origin sau purge-all:**

\[
30.000(1-0{,}30)=21.000/s
\]

**6. DB loads nếu L1/L2 hit giữ nguyên:**

\[
21.000(1-0{,}75)(1-0{,}90)=525/s
\]

So với baseline 37,5/s, lượng *tăng thêm* ≈487,5/s, gần ngân sách **500 additional reads/s**; nếu một tầng cũng cold thì dễ vượt. Quan sát p99/CPU/network vẫn cần ngay cả trước khi DB hết budget.

**7. Tag:** không chắc. Category page phải có dependency tag đúng hoặc generation/TTL khác đảm bảo invalidation.

**8. 304:** nếu validator dựa trên origin stale rev80, CDN có thể giữ body cũ dù source đã rev81.

**9. Assets:** nên dùng content-hash URL + TTL dài/immutable, chỉ revalidate/purge HTML/manifest pointer khi cần.

**10. Thứ tự:** phải upload/verify assets trước khi publish HTML mới; cached 404 có thể cần targeted invalidation.

**11. 202:** thường chỉ xác nhận job được nhận; cần theo dõi completion và visibility thực theo vendor.

**12. Private pricing:** không shared-cache personalized response; dùng `private` hoặc `no-store` theo contract, tách route/projection công khai và kiểm tra authorization.


## 46. Runbook khi CDN vẫn phục vụ nội dung cũ

Khi người dùng báo đã cập nhật DB nhưng trang chưa đổi, **không bắt đầu bằng purge-all**.

### Bước 1 — Xác nhận trạng thái nguồn

1. Xác minh DB transaction đã commit revision nào.
2. Kiểm tra nghiệp vụ: response cần latest, read-your-writes hay chấp nhận stale trong một cửa sổ?
3. Đọc/trace origin ở đường bypass CDN với authorization phù hợp.
4. So source revision trong DB, Redis L2 và Caffeine L1 trên pod thực.
5. Kiểm tra outbox/event publication delay, loader race hoặc nguồn read replica DB lag.

Nếu origin vẫn trả revision cũ, purge CDN có thể **refill lại nội dung sai**. Phải xử lý nguyên nhân tại nguồn trước.

### Bước 2 — Xác minh CDN cache state

1. Lấy exact URL, host, query, normalized cache key và request headers.
2. Xem `Cache-Control`, `Age`, `ETag`, `Vary` và provider HIT/MISS/REVALIDATED.
3. Xác định CDN zone/POP/origin shield và các CDN providers đang phục vụ.
4. Kiểm tra purge operationId, API response, job state và quota/rate-limit errors.
5. Đối chiếu scope URL/tag/prefix với dependency graph của response.
6. Kiểm tra variant như language, currency, content encoding hoặc 404 cache.

Nếu một CDN job accepted nhưng POP khác vẫn trả rev cũ, cần kiểm tra propagation/visibility và vendor support trước khi lặp purge vô hạn.

### Bước 3 — Phục hồi có giới hạn

1. Bảo vệ DB/source bằng circuit breaker, source QPS budget và single-flight.
2. Sửa origin stale source/ETag và source revision guards.
3. Gửi targeted purge theo đúng URL/tag/variant cần sửa.
4. Nếu cần purge rộng, ước lượng origin QPS, chuẩn bị prewarm/traffic ramp và phê duyệt blast radius.
5. Đo response revision qua nhiều routes/POPs sau purge.
6. Nếu không đạt freshness SLO, giảm cached TTL hoặc bypass CDN **chỉ route cần thiết** cho tới khi ổn định.
7. Không bật stale-if-error cho dữ liệu cấm stale để che sự cố.
8. Ghi rõ kết quả remediation, thời gian stale và affected scope.

### Bước 4 — Hậu kiểm

- Root cause nằm ở DB publication, L1/L2, validator, CDN cache key, purge API hay browser?
- Có phải một biến thể bị bỏ sót khi purge không?
- Có duplicate/out-of-order event không?
- Có 404 negative-cache hoặc stale content bị refill không?
- Source capacity có đủ khi purge rộng không?
- Test nào phải thêm để lỗi không lặp lại?

**Một câu “CDN cache cleared” không đủ cho báo cáo sự cố** nếu chưa xác minh user-visible revision và quyền riêng tư.

## 47. Bảng ra quyết định: purge hay versioned URL?

| Trường hợp | Chọn cách thử trước | Lý do |
| --- | --- | --- |
| JS/CSS có content hash | Immutable URL + TTL dài | Không cần purge từng asset |
| HTML shell và asset manifest | `no-cache`/ETag + targeted purge | Pointer đến build mới |
| Public image có version rõ | Versioned URL hoặc path bất biến | Tránh image cache cũ |
| Public API same URL update theo DB | Tags/URL purge + TTL/ETag | Identity ổn định, data thay đổi |
| Category/search chứa nhiều entities | Dependency tags hoặc generation + TTL | Nhiều URLs bị ảnh hưởng |
| Public config snapshot | Immutable revision URL + current pointer | Dễ rollback và version validation |
| Dữ liệu tài khoản/phiên đăng nhập | No-store/private theo data policy | Không shared caching |
| Quyền truy cập bị thu hồi | Authoritative policy, fail closed | Không phục vụ stale |
| Khẩn cấp sửa dữ liệu công khai sai | Targeted purge theo dependency | Giảm blast radius |
| Cache poisoning do key thiếu tenant | Chặn shared reuse, sửa key/config, purge bị ảnh hưởng | Purge đơn thuần sẽ tái lỗi |
| Chuyển CDN/zone khác | Multi-CDN version/invalidations + probes | Nhiều bản cache tồn tại |

Một quyết định có thể kết hợp nhiều kỹ thuật. Ví dụ HTML manifest dùng ETag/no-cache; hashed assets cache dài; catalog dùng purge tags; Redis/Caffeine dùng revision fencing. **Không đặt một policy toàn cục cho toàn bộ HTTP GET**.

## 48. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Purge CDN ngay sau DB commit mà origin còn stale | CDN cache lại bản cũ | Origin readiness + revision guard |
| Nhận HTTP 202 từ purge API rồi báo “đã fresh” | POPs có thể chưa áp dụng | Track job và visibility |
| Purge product detail nhưng bỏ category/search | Data stale ở representations liên quan | Dependency tags/generation |
| Purge all cho mỗi update | Origin/DB avalanche | Targeted purge, batching |
| Thêm Redis replica để tự sửa CDN stale | Replication không điều khiển HTTP cache | HTTP invalidation/TTL phù hợp |
| Tăng Caffeine/Redis TTL khi thấy CDN p99 xấu | Kéo dài stale từ nguồn | Đo bottleneck, source revision |
| Dùng chung URL app.js nhưng ghi đè bytes với immutable | Clients giữ code cũ rất lâu | Content-hash URLs |
| Publish HTML trước khi upload JS chunks | Cached 404/lỗi tải trang | Assets trước, pointer sau |
| Xóa old assets ngay khi deploy | Clients cũ/lazy-load 404 | Retention/rollback policy |
| Query `?v=build` nhưng CDN ignore query | Versioned key không có tác dụng | Path fingerprint hoặc verify cache key |
| Dùng timestamp random mỗi request | Cache hit gần bằng 0 | Deterministic content version |
| Chỉ so ETag theo product ID, không theo locale/schema | 304 sai representation | Validator theo output variant |
| `Vary: Cookie` là đủ cho private data | Có thể leak do CDN config | No-store/private + security checks |
| Purge API token xuất hiện trong logs | Rò quyền phá cache | Secret manager/redaction |
| Worker không idempotent khi retry | Purge storm/ghi lùi cache | Operation ID + source revision |
| Cache DELETE chỉ bằng DEL mà bỏ generation | Old loader hồi sinh entity | Tombstone/revision fencing |
| CDN purge và Redis invalidation song song vô điều kiện | Refill race | Ordered publication/read guard |
| SWR/SIE dùng cho quyền truy cập/checkout | Phục vụ stale trái nghiệp vụ | Fail closed/source authoritative |
| Chỉ test một POP và tuyên bố global propagation | Kết luận thiếu bằng chứng | Representative probes + provider job |
| Dựa vào curl hai lần để đo browser cache | curl mặc định không giữ HTTP cache | Browser DevTools/integration proxy |
| Không kiểm thử cached 404 | Entity mới vẫn bị 404 | Negative-cache policy + CREATE purge |
| Không đo DB QPS sau purge | Cache avalanche chưa phát hiện | Source budget/metrics |
| Mọi failure purge tự chuyển thành purge-all | Blast radius rất lớn | Retry/escalate đúng scope |

## 49. Checklist nghiệm thu vô hiệu hóa CDN và đổi phiên bản tài nguyên

### Hợp đồng nội dung và bảo mật

- [ ] Mỗi HTTP route được phân loại public, private, nhạy cảm hoặc transaction-related.
- [ ] Không shared-cache response có dữ liệu cá nhân hóa không được phép.
- [ ] Authorization/Cookie/Set-Cookie/Vary đã được kiểm tra với hai users và tenants.
- [ ] Có source of truth, revision/generation và max-staleness contract rõ.
- [ ] TTL HTTP `max-age/s-maxage` được phân biệt với TTL Redis/Caffeine.
- [ ] `no-cache`, `no-store`, `private`, `public` được dùng đúng nghĩa.
- [ ] SWR/SIE/soft purge chỉ dùng khi domain cho phép stale.
- [ ] ETag/Last-Modified/304 phản ánh đúng representation variants.

### Kế hoạch purge

- [ ] Đã xác định chính xác hostname, route, query và cache-key rules.
- [ ] Biết purge theo URL có tác động tới các variants/Vary nào.
- [ ] Tags/surrogate keys hoặc dependency mapping đầy đủ theo source changes.
- [ ] Đã chọn phạm vi nhỏ nhất đủ đáp ứng update.
- [ ] Purge API credentials được scope/rotate, không log.
- [ ] Worker idempotent, có rate limit, batch, retry/backoff và bounded queue.
- [ ] Có phân biệt accepted/in-progress/completed khi nhà cung cấp hỗ trợ.
- [ ] Có thể đối soát job và kiểm tra user-visible source revision.
- [ ] Purge rộng cần phê duyệt và dự báo origin/DB load.
- [ ] Đã tính CDN shields, nhiều POPs và multi-CDN khi có.
- [ ] Browser cache còn fresh được xử lý qua chính sách hợp lệ, không giả định CDN purge xóa browser.

### Đổi phiên bản assets

- [ ] Static assets dùng deterministic fingerprint/content hash hoặc immutable build path.
- [ ] Cùng versioned URL không bị ghi đè bằng bytes khác.
- [ ] Cache-Control TTL dài/immutable chỉ áp với tài nguyên thật sự bất biến.
- [ ] HTML shell và manifest có revalidation/targeted purge đủ nhanh.
- [ ] Upload và verify assets trước khi publish pointer/HTML.
- [ ] Tất cả referenced chunks có mặt trên mọi origin/CDN cần thiết.
- [ ] Retention cho old/new artifacts bao phủ rollback và lazy loading.
- [ ] Đã test asset 404, negative caching và service worker behavior khi có.
- [ ] Query-string versioning được kiểm tra thực tế với CDN cache key.

### Origin, Redis và Caffeine

- [ ] DB commit phát outbox event có revision đủ tin cậy.
- [ ] Origin read path có thể lấy minimum revision khi nghiệp vụ cần.
- [ ] Caffeine L1/Redis L2 không ghi lùi revision khi loader hoàn tất muộn.
- [ ] CDN purge không bắt đầu khi origin vẫn chắc chắn trả bản cũ mà không có guard.
- [ ] ETag/304 không dựa vào cache entry stale trái source contract.
- [ ] CREATE/DELETE/RESTORE có xử lý cached 404 và old 200 responses.
- [ ] Cache timeout không bị chuyển thành MISS/NOT_FOUND.
- [ ] Có per-key coalescing và global source load budget.

### Vận hành và thử nghiệm

- [ ] Có metrics purge API/job queue, failures, propagation và visibility.
- [ ] Theo dõi CDN HIT/MISS, Age, 304, origin QPS, Redis/Caffeine hit, DB QPS, p95/p99.
- [ ] Có cảnh báo source commit→response freshness vượt SLO.
- [ ] Đã test job duplicate, event đảo thứ tự và lỗi purge API.
- [ ] Đã test race purge trước khi origin fresh.
- [ ] Đã test multi-POP/multi-CDN behavior trong phạm vi có thể kiểm soát.
- [ ] Đã thử purge rộng dưới tải mô phỏng, có circuit breaker/source bulkhead.
- [ ] Đã kiểm tra canary, rollback manifest và retention assets.
- [ ] Có runbook targeted purge, không cần `FLUSHALL` hay purge-all theo mặc định.
- [ ] Có quy trình xử lý cache poisoning/cross-user data incident.
- [ ] Đã lưu quyết định kiến trúc, giả định, giới hạn và kế hoạch đo thực tế.

## Kết luận

**Vô hiệu hóa CDN và đổi phiên bản tài nguyên giải quyết hai dạng thay đổi khác nhau.** Purge/invalidation hữu ích khi **cùng URL** phải nhận representation mới; versioned/content-hash URLs đặc biệt hiệu quả với **tài nguyên bất biến**, cho phép cache lâu mà không cần xóa hàng loạt assets mỗi lần deploy. HTML/manifest hoặc current pointer vẫn cần cập nhật/validation để client biết phiên bản mới đã tồn tại.

Trong DATA_CACHING, quy trình đáng tin cần gắn **DB commit và source revision**, **outbox và version-aware invalidation ở Caffeine/Redis**, **CDN purge đúng URL/tag/variant**, **Cache-Control/ETag và chính sách browser** cùng **source-load budgets và đo propagation thực**. Khi phối hợp đúng, hệ thống có thể giảm latency, băng thông và tải nguồn mà vẫn kiểm soát độ mới, dung lượng, quyền riêng tư và rủi ro của những lần triển khai hoặc rollback.
