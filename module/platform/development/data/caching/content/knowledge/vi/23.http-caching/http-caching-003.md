# Điều khiển khả năng lưu và độ mới bằng Cache-Control

> **Chương:** Cache HTTP  
> **Module:** DATA_CACHING  
> **Phạm vi:** Hiểu và áp dụng Cache-Control giữa browser, proxy, CDN và origin/Spring Boot để giảm độ trễ, giảm tải nguồn mà vẫn kiểm soát khả năng lưu trữ, thời gian sử dụng response, độ mới, quyền riêng tư, invalidation và chi phí.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Đọc và giải thích các directive `Cache-Control` phổ biến: `public`, `private`, `no-cache`, `no-store`, `max-age`, `s-maxage`, `must-revalidate`, `immutable`, `stale-while-revalidate`, `stale-if-error`.
2. Phân biệt **khả năng được lưu** (*cacheability*), **độ mới HTTP** (*freshness*), **tái xác thực** (*validation/revalidation*) và **độ mới nghiệp vụ** tính từ DB commit.
3. Hiểu hành vi khác nhau của browser cache, shared reverse proxy/CDN và cache nội bộ như Caffeine/Redis.
4. Thiết kế HTTP caching cho static assets, HTML, API public, API cá nhân hóa, dữ liệu quyền truy cập và dữ liệu quyết định giao dịch.
5. Kết hợp `Cache-Control` với `ETag`/`Last-Modified`, conditional GET và HTTP 304 để giảm payload hoặc tránh xử lý tốn kém.
6. Đánh giá rủi ro khi phản hồi có `Authorization`/`Cookie`/`Set-Cookie` được cache sai, khi `Vary` thiếu hoặc cache key CDN không khớp.
7. Sử dụng Spring MVC/Spring Boot để thiết lập header phù hợp và kiểm thử bằng curl, browser DevTools, reverse proxy hoặc CDN.
8. Tính toán TTL, hit rate, request volume, revalidation cost, stale window, nguy cơ stampede và kế hoạch invalidation/rollout.

## 1. Cache-Control nằm ở đâu trong hệ thống DATA_CACHING?

Một request GET có thể qua nhiều tầng, mỗi tầng có semantics riêng:

```mermaid
flowchart LR
    U["Browser / Mobile HTTP client"] --> CDN["CDN / shared proxy"]
    CDN --> GW["Gateway / reverse proxy"]
    GW --> APP["Spring Boot origin"]
    APP --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["DB / upstream source"]
```

Một response có thể được giữ lại ở browser hoặc CDN nếu HTTP policy cho phép. Phía trong Spring Boot, Caffeine hoặc Redis có thể cache **object/dữ liệu** trước khi tạo HTTP response. Hai nhóm cache này không phải cùng một chính sách:

- `Cache-Control` điều khiển cách HTTP caches được phép **lưu, tái sử dụng và tái xác thực response**.
- `@Cacheable`, Caffeine TTL và Redis EXPIRE điều khiển cache trong **ứng dụng**.
- Một HTTP response còn fresh không có nghĩa Redis đang fresh so với DB.
- Một Redis entry đã expire không làm browser ngay lập tức quên response còn fresh.
- Một DB UPDATE không tự purge mọi CDN/browser caches.

**Tư duy đúng:** mỗi tầng có một hợp đồng thời gian/phiên bản, phải được thiết kế và quan sát xuyên tầng.

## 2. HTTP caching có bốn câu hỏi độc lập

| Câu hỏi | Ví dụ | Tránh nhầm lẫn |
| --- | --- | --- |
| **Có được lưu không?** | Response có `private`, `public`, `no-store`? | Được lưu không đồng nghĩa đang fresh |
| **Lưu được bao lâu mà không hỏi origin?** | `max-age=60`, `s-maxage=300` | TTL HTTP không đo từ DB commit |
| **Khi không còn fresh thì sao?** | Gửi conditional request, nhận 304/200; có được phép serve stale? | Stale không tự đồng nghĩa bị xóa |
| **Ai được tái sử dụng?** | Browser cá nhân, shared CDN, request khác cùng cache key? | Dữ liệu cá nhân không được chia sẻ vì một header sai |

Một HTTP cache có thể **lưu** response nhưng **phải revalidate trước mỗi lần tái sử dụng**. Đó là trường hợp điển hình của `Cache-Control: no-cache`.

Ngược lại `no-store` yêu cầu cache không lưu response theo phạm vi directive; không phải một biến thể “TTL bằng 0”.

## 3. Cache-Control là gì?

`Cache-Control` là HTTP header chứa các directive áp dụng cho **request** hoặc **response**. Một response thường có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "product-list-v42"

{"products":[...]}
```

Trong ví dụ:

- `public` nêu rõ response có thể được cache bởi shared cache nếu không có ràng buộc khác cấm.
- `max-age=60` cho phép response được xem là fresh tới khoảng 60 giây từ HTTP age khi các điều kiện khác thỏa.
- `s-maxage=300` đặt freshness lifetime **300 giây cho shared caches**, có thể ghi đè `max-age` tại các shared caches.
- `ETag` là validator để hỏi origin khi cần.
- Response thực tế có thể qua nhiều proxy và có thêm `Date`, `Age`, `Vary`, `Via` hoặc CDN-specific headers.

**Không có nghĩa:** DB đã không thay đổi trong 300 giây, hoặc CDN đang lưu đúng response này. Cache key, status code, Authorization, server config, client behavior và các policy khác vẫn quyết định thực tế.

## 4. Request directive khác response directive

Hai header cùng tên nhưng điều khiển khác tầng.

### Response từ origin

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
```

Origin thông báo response có thể được lưu/tái sử dụng theo các điều kiện. Caching intermediary không được tự bỏ qua những directive bắt buộc theo giao thức; nhưng thực tế CDN có thể có cấu hình riêng hoặc lớp policy cụ thể cần được kiểm tra.

### Request từ client

```http
GET /catalog HTTP/1.1
Host: shop.example.com
Cache-Control: no-cache
```

Client muốn các cache trong đường đi **không trả bản đã lưu nếu chưa revalidate thành công**. Đây không phải lời yêu cầu origin bật `no-store` cho response tương lai.

Các request directives thường gặp:

- `no-cache`: yêu cầu validation trước khi dùng response đã lưu.
- `no-store`: yêu cầu cache không lưu request/response liên quan.
- `max-age=N`: chỉ chấp nhận response đã cache có age không vượt mức.
- `min-fresh=N`: muốn response còn fresh ít nhất N giây.
- `max-stale[=N]`: caller sẵn sàng nhận response quá hạn trong giới hạn (nếu các chính sách khác cho phép).
- `only-if-cached`: yêu cầu tìm trong cache, không gửi origin; có thể nhận 504 khi không thể đáp ứng theo semantics.

**Bẫy:** thấy DevTools request chứa `Cache-Control: no-cache` không đồng nghĩa server response có `no-store` hoặc browser không hề lưu bản trước đó.

## 5. no-store: không được lưu response trong HTTP caches

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

`no-store` chỉ thị HTTP caches không lưu response theo chuẩn. Thích hợp khi nội dung nhạy cảm không nên tồn tại trong cache HTTP thông thường:

- Dữ liệu tài khoản cá nhân.
- Kết quả xác thực nhạy cảm.
- Số dư/hạn mức hiện hành nếu chính sách yêu cầu không lưu.
- Response mang thông tin riêng tư, token hoặc dữ liệu giao dịch nhạy cảm.
- Các response mà lưu bản cũ có thể gây hậu quả bảo mật/tính đúng đắn.

**Nhưng lưu ý:**

1. `no-store` không chứng minh không có bản sao trong log, browser memory, extension độc hại hoặc hệ thống không tuân thủ chuẩn.
2. Nó không phải encryption hay access control.
3. Response header mới không tự xóa các bản **đã lưu trước đó** ở mọi cache/CDN.
4. Nó không tự xóa Caffeine/Redis entry nội bộ.
5. Nó không làm server nguồn xử lý nhanh hơn; mọi request có thể cần đi tiếp qua HTTP caches.

### Không nhầm no-store với private

`private` cho browser private cache lưu response, còn `no-store` yêu cầu cache không lưu. Khi yêu cầu tuyệt đối tránh HTTP caching, dùng `no-store`; nếu cho phép browser lưu nhưng không cho shared caches, cân nhắc `private` với TTL/validation phù hợp.

## 6. no-cache: có thể lưu nhưng phải tái xác thực

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "product-42"
```

Dù tên là “no-cache”, response **vẫn có thể được lưu**. Điều kiện là cache không được tái sử dụng response cho request tiếp theo mà không revalidate thành công với origin.

Ví dụ:

```mermaid
sequenceDiagram
    participant B as Browser
    participant O as Origin / Spring Boot
    B->>O: GET /catalog
    O-->>B: 200, ETag "v42", Cache-Control: no-cache
    B->>O: GET /catalog, If-None-Match: "v42"
    O-->>B: 304 Not Modified (khi chưa đổi)
    Note over B: Dùng lại body đã lưu, cập nhật metadata
    B->>O: GET /catalog, If-None-Match: "v42"
    O-->>B: 200 body rev43 khi nội dung đã thay đổi
```

**Ưu điểm:** có thể tránh truyền lại body lớn qua mạng nếu chưa đổi, đồng thời yêu cầu origin xác nhận.

**Chi phí:** mỗi lần tái sử dụng vẫn phát sinh validation request/network RTT, có thể cần tra cứu revision ở nguồn.

**Không dùng `no-cache` cho dữ liệu riêng tư chỉ vì “nó không lưu”.** Nếu dữ liệu không được lưu ở HTTP cache, dùng `no-store` thay vì ngộ nhận tên directive.

## 7. private và public: cache nào có quyền lưu?

### private

```http
Cache-Control: private, max-age=60
```

Theo nghĩa chính:

- Browser/private cache có thể lưu response và coi fresh tới 60 giây, nếu các điều kiện khác thỏa.
- Shared cache như CDN/proxy **không được lưu response private** để tái sử dụng chung.

Thích hợp với response cá nhân hóa mà chính sách cho phép browser giữ ngắn hạn. Với dữ liệu bảo mật cao, `no-store` thường phù hợp hơn.

### public

```http
Cache-Control: public, max-age=60
```

Nêu rõ response được phép cache bởi các caches, kể cả shared cache, trong giới hạn policy và các điều kiện giao thức.

**Rủi ro:** chỉ đặt `public` lên response có nội dung khác nhau theo Authorization/Cookie có thể khiến một user nhận dữ liệu của user khác nếu cache key/config không tách biệt.

Không được suy rằng một endpoint `GET` tự là public. “Public” là **phân loại dữ liệu và khả năng tái sử dụng**, không phải lựa chọn để tăng hit rate.

## 8. max-age: tuổi HTTP được chấp nhận

```http
Cache-Control: public, max-age=120
```

`max-age=120` biểu diễn freshness lifetime **120 giây**, không phải 120 ms hay mốc Unix timestamp.

Một response được cache tại thời điểm nhận không nhất thiết bắt đầu “tuổi bằng 0”. Nếu đã qua upstream cache, giá trị Age và Date có thể cho thấy response đã được phục vụ trước đó.

### Ví dụ đơn giản

```text
Origin trả response tại t=00s, max-age=120.
Browser nhận trực tiếp lúc t≈00s, Age≈0.
t=80s: entry thường còn fresh.
t=121s: entry đã stale theo freshness lifetime,
        cần validate hoặc phục vụ stale nếu policy cho phép.
```

Độ mới *HTTP* được tính từ response age. Nếu DB commit revision mới ngay sau lúc response được phát, response đó vẫn có thể được xem là fresh cho tới khi hết 120 giây.

### max-age=0

```http
Cache-Control: max-age=0
```

Nó không yêu cầu “không được lưu”. Response có freshness lifetime 0; khi tái sử dụng như một bản cached response, cache thường phải validate, trừ những ngoại lệ được phép bởi policy.

So với `no-cache`:

- `no-cache` là yêu cầu **revalidate trước mỗi reuse**.
- `max-age=0` khiến response gần như ngay lập tức stale, nhưng không hoàn toàn đồng nghĩa directive no-cache trong mọi trường hợp.

Nếu mục tiêu chính là không cho reuse nếu chưa xác nhận, dùng `no-cache` rõ ràng, không trông chờ mọi cache hiểu “max-age=0” như “no-store”.

## 9. s-maxage: chính sách dành riêng cho shared caches

Một response có thể có TTL khác nhau ở browser và CDN:

```http
Cache-Control: public, max-age=30, s-maxage=300
```

Diễn giải:

- Browser/private cache sử dụng freshness lifetime 30 giây.
- Shared cache có thể sử dụng `s-maxage=300` làm freshness lifetime 300 giây thay cho `max-age`, nếu response được phép cache và cache tuân thủ chuẩn.
- `s-maxage` có thể ảnh hưởng yêu cầu validation trên shared cache khi đã stale và không nên bị xem đơn thuần như một alias cho TTL browser.

**Không suy ngược:** `s-maxage=300` không có nghĩa browser sẽ chờ 300 giây, cũng không có nghĩa Redis L2 đang có TTL 300 giây.

### Khi nào hợp lý?

Ví dụ trang catalog public, ít thay đổi, được phép stale ở CDN lâu hơn browser theo hợp đồng hiển thị.

### Khi nào nguy hiểm?

Nếu cập nhật phải hiển thị toàn cầu trong 10 giây nhưng bạn đặt `s-maxage=300`, yêu cầu freshness 10 giây không thể dựa vào TTL đó. Cần CDN purge/versioned URLs, phân loại path hoặc validation phù hợp.

**Bẫy an toàn:** `s-maxage` là một trong những directive có thể khiến shared cache được phép dùng response của request có Authorization theo điều kiện của chuẩn. Không thêm nó vào tài nguyên cá nhân hóa mà không kiểm soát phân quyền và cache key.

## 10. must-revalidate, proxy-revalidate và ranh giới stale

```http
Cache-Control: public, max-age=60, must-revalidate
```

`must-revalidate` yêu cầu cache **không dùng response đã stale** nếu không revalidate thành công, ngay cả khi origin không liên hệ được theo semantics chuẩn. Điều này đặc biệt quan trọng khi dữ liệu không được phục vụ quá hạn.

`proxy-revalidate` có ý nghĩa tương tự cho **shared caches**, không áp lên private cache như `must-revalidate`. Trong nhiều tình huống có `s-maxage`, shared-cache revalidation requirement đã được bao hàm theo chuẩn; không cần xếp directive vô hạn để “càng chặt”.

Nếu origin bị outage sau TTL:

- Với `must-revalidate`, cache không nên phục vụ stale chỉ để đáp ứng nhanh theo cách vi phạm directive.
- Với các freshness extensions khác, cần xét ưu tiên và hành vi thực của CDN; không giả định `stale-if-error` luôn được quyền ghi đè `must-revalidate`.
- Dữ liệu quyết định giao dịch không nên dùng stale fallback trái hợp đồng, dù header không cấm.

**Quan trọng:** `must-revalidate` không yêu cầu revalidate khi response còn fresh; nếu cần validation ở mỗi reuse, dùng `no-cache`.

## 11. Age, Date và Expires: tuổi response khác thời điểm nhận

Ngoài Cache-Control, HTTP có các header:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Age: 90
Cache-Control: public, max-age=300
Expires: Sat, 05 Dec 2026 03:05:00 GMT
```

Trong một ví dụ lý tưởng, `Age: 90` cho biết response đã có khoảng 90 giây tuổi theo tính toán của cache chuyển tiếp. Nếu `max-age=300`, freshness remaining gần 210 giây, chưa tính delay và thuật toán tuổi chính xác.

Các nguyên tắc:

- `Date` là timestamp response phát sinh và tham gia tính tuổi.
- `Age` giúp intermediary báo tuổi response khi phục vụ từ cache.
- `Expires` là thời điểm tuyệt đối dùng làm freshness lifetime ở một số trường hợp.
- `Cache-Control: max-age` thường có ưu tiên hơn `Expires` khi cả hai được cung cấp hợp lệ.
- Cần tính network delay, apparent age và resident time theo HTTP caching algorithm; đừng chỉ lấy `Date.now - Date` nếu đang viết một HTTP cache chuyên dụng.
- `Age` không cho biết source DB revision hoặc khoảng cách từ DB commit.

**Không dùng `Expires` với đồng hồ server cấu hình sai** rồi kỳ vọng client/CDN không bị ảnh hưởng. Với TTL tương đối, `max-age` thường dễ áp dụng hơn.

## 12. Revalidation bằng ETag và If-None-Match

ETag là validator được origin gắn vào một representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-rev-42"
Cache-Control: no-cache

{"revision":42,"items":[...]}
```

Lần đọc kế tiếp:

```http
GET /api/catalog HTTP/1.1
Host: shop.example.com
If-None-Match: "catalog-rev-42"
```

Nếu representation tương ứng không thay đổi, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-rev-42"
Cache-Control: no-cache
```

Cache dùng body đã lưu cùng metadata được cập nhật từ phản hồi validation.

### Những điểm không được suy sai

1. `304` thường **không chứa representation body mới**, không phải một 200 body rỗng.
2. Nếu chưa có body được lưu mà chỉ nhận 304, client không có representation đầy đủ để hiển thị; phải xử lý đúng conditional request lifecycle.
3. ETag phải tương ứng với **representation thực**. Một JSON payload có fields/locale/authorization khác không được dùng chung ETag chỉ vì product ID giống.
4. Weak ETag như `W/"rev42"` phục vụ semantic equivalence trong validation; strong ETag cần cho một số thao tác byte-level như range.
5. Không lấy ETag là **source revision** mặc định. ETag có thể là hash representation, compression variant, content version hoặc opaque token.
6. Khi content thay đổi mà ETag không đổi, cache có thể tin 304 sai. Cần kiểm tra cách tạo ETag và mọi dữ liệu phụ thuộc.
7. Nếu không dùng CDN/browser cache, ETag vẫn có thể hỗ trợ conditional requests nhưng không tự làm DB query miễn phí.

### Khi nào ETag thực sự giảm tải?

- Nếu origin kiểm revision rất rẻ mà body tạo/truyền tốn kém, 304 tiết kiệm serialization/network.
- Nếu muốn tính ETag phải render toàn bộ response từ DB mỗi lần, nó giảm payload nhưng có thể **không giảm DB load**.
- Nếu CDN xử lý validation bằng cách đi origin một lần cho nhiều clients, có thể giảm upstream bandwidth tùy CDN.

## 13. Last-Modified và If-Modified-Since

Ngoài ETag:

```http
HTTP/1.1 200 OK
Last-Modified: Fri, 04 Dec 2026 09:00:00 GMT
Cache-Control: no-cache
```

Client có thể gửi:

```http
GET /assets/config.json HTTP/1.1
If-Modified-Since: Fri, 04 Dec 2026 09:00:00 GMT
```

Nếu representation chưa thay đổi so với mốc đó, origin có thể trả 304.

### Hạn chế Last-Modified

- HTTP date có độ phân giải giây; nhiều thay đổi trong cùng giây có thể khó phát hiện nếu mốc không đủ tốt.
- Đồng hồ lệch và timestamp lấy từ máy ứng dụng không cùng nguồn có thể làm validation sai.
- Không mã hóa đầy đủ biến thể content theo locale/authorization.
- Với nội dung versioned, ETag là validator thường thuận tiện hơn.

Khi request có cả `If-None-Match` và `If-Modified-Since`, `If-None-Match` có ưu tiên trong conditional request evaluation theo HTTP semantics. Không trộn hai validator mâu thuẫn rồi tự định nghĩa ưu tiên khác chuẩn.

## 14. Fresh, stale, validated, invalidated không cùng nghĩa

```mermaid
flowchart TD
    A["Origin phát HTTP response"] --> B["Cache lưu response nếu được phép"]
    B --> C{"HTTP age <= freshness lifetime?"}
    C -- "Có" --> D["FRESH: được tái sử dụng nếu policy cho phép"]
    C -- "Không" --> E["STALE: cần revalidate hoặc một exception hợp lệ"]
    E --> F{"Origin trả gì?"}
    F -- "304" --> G["Dùng body cũ + cập nhật metadata"]
    F -- "200" --> H["Thay body bằng representation mới"]
    F -- "Lỗi/không tới origin" --> I["Stale extension chỉ khi được phép"]
    D --> J["Response tới user"]
    G --> J
    H --> J
    I --> J
```

**Fresh** nói về tuổi HTTP response. **Validated** nghĩa origin đã kiểm theo validator trong một lần tái xác thực. **Stale** nghĩa response vượt freshness lifetime. **Invalidated/purged** nghĩa mapping bị loại hoặc bị cấm dùng do thao tác cụ thể.

Độ mới của dữ liệu nghiệp vụ là một trục khác: một fresh HTTP response có thể mang source revision cũ vì origin lấy từ Redis L2 lag hoặc vì sự kiện DB invalidation chưa tới.

### Ví dụ từ DB commit

```text
t=0  CDN nhận response product revision 10, max-age=300.
t=10 DB COMMIT product revision 11.
t=20 Browser GET, CDN trả revision 10 như fresh hit.
t=300 Gần hết HTTP freshness; CDN có thể revalidate.
```

Nếu nghiệp vụ yêu cầu thay đổi hiển thị trong 30 giây, `max-age=300` không đủ nếu không có purge/versioning/hợp đồng khác.


## 15. stale-while-revalidate: phục vụ stale trong khi refresh nền

Directive extension `stale-while-revalidate=N` cho phép một HTTP cache đã lưu response, trong một cửa sổ nhất định **sau khi hết thời gian fresh**, có thể phục vụ bản stale trong lúc thử tái xác thực bất đồng bộ.

Ví dụ cho nội dung công khai chấp nhận stale:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "catalog-v42"
```

Timeline khái niệm:

```text
t=0       Cache nhận response.
t=0..60   Response còn fresh.
t=60..90  Trong cửa sổ SWR:
          Cache có thể trả body cũ nhanh và trigger validation nền.
          Nếu 304: cập nhật metadata và giữ body.
          Nếu 200: thay body mới.
t>90      Không còn được dựa riêng vào stale-while-revalidate
          để tiếp tục phục vụ stale.
```

**Cảnh báo quan trọng:**

- SWR là **cơ chế được phép**, không phải lời hứa mọi browser/CDN đều luôn làm refresh nền.
- Nếu traffic vắng, không có gì bảo đảm refresh xảy ra đúng giây 60.
- Một số cache không hỗ trợ, bỏ qua hoặc giới hạn directive theo cấu hình.
- Nếu response có `no-cache` hoặc chính sách cấm tái sử dụng stale, không được suy rằng SWR cho phép bỏ qua validation bắt buộc.
- Cửa sổ 30 giây là sau freshness lifetime trong mô hình minh họa, không phải “thêm 30 giây vào DB TTL”.
- Nếu origin đã stale so với DB, SWR có thể tiếp tục giữ **một nguồn dữ liệu đã cũ từ trước**.

### Phân biệt Caffeine refreshAfterWrite

Caffeine `refreshAfterWrite` là chính sách của in-process loading cache; SWR là semantics HTTP response trong HTTP caches. Cả hai có thể đem lại “trả bản hiện có, làm mới nền”, nhưng không đồng bộ TTL hay loader với nhau.

## 16. stale-if-error: fallback khi origin lỗi

`stale-if-error=N` cho phép cache trong một cửa sổ nhất định phục vụ response stale thay vì lỗi khi gặp lỗi thích hợp từ origin theo HTTP semantics/cache support.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

Một ví dụ lý tưởng:

```text
t=0     Response public đã được lưu.
t=60    Freshness kết thúc.
t=80    Origin trả 503. Cache có thể dùng stale response nếu
        chính sách cho phép và vẫn trong stale-if-error window.
t=181   Vượt max-age + stale-if-error theo giả định tính tuổi,
        cache không còn dựa vào directive này để trả stale.
```

Các điều kiện:

1. Chỉ áp dụng cho response **đã được cache hợp lệ** trước đó.
2. Cần lỗi origin thuộc loại được cache nhận diện theo semantics.
3. Không có nghĩa cache được trả stale vô thời hạn khi origin lỗi.
4. Không thay thế retry budget/circuit breaker tại application.
5. Không được dùng cho dữ liệu không cho phép stale vì an toàn, quyền truy cập hoặc giao dịch.
6. Cần kiểm thử CDN cụ thể có hỗ trợ directive, cách tính Age và precedence hay không.

**Không ghép `must-revalidate` với stale extensions rồi suy chúng bổ trợ nhau.** Một directive nghiêm ngặt về revalidation khi stale có thể cấm stale reuse; cần lựa chọn một policy nhất quán và test provider.

### Phân loại dữ liệu trước khi bật

| Dữ liệu | SWR/SIE có thể phù hợp? | Điều kiện |
| --- | --- | --- |
| Catalog public | Có thể | Giới hạn stale, nguồn cập nhật, purge |
| Trang marketing | Có thể | Chấp nhận nội dung trễ |
| Ảnh/versioned asset | Thường không cần SWR nếu URL bất biến | Dùng max-age dài + immutable |
| Quyền truy cập | Thường không | Không được cho phép bằng trạng thái cũ |
| Giá chốt đơn | Không nên dùng như quyết định cuối | Kiểm tra giá nguồn giao dịch |
| Session/token | Không | Header no-store/nguồn đáng tin |

## 17. immutable và URL có fingerprint

Một static asset như:

```text
/assets/app.62b19e8a.js
/assets/site.82d7c3f1.css
/images/banner.1f2e9a.webp
```

có thể được tạo theo **content hash**. Khi nội dung đổi, tên file/URL cũng đổi. Nhờ đó có thể dùng:

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` là hint/cache extension cho biết representation sẽ không đổi trong freshness lifetime; client hỗ trợ có thể tránh revalidate thừa trong khoảng còn fresh, kể cả một số thao tác reload.

**Điều kiện sống còn:** URL phải thực sự bất biến. Nếu bạn ghi đè `app.62b19e8a.js` bằng nội dung khác, các client giữ bản cũ trong thời gian dài có thể không tải bản mới.

### Chiến lược deploy

1. Build phát hành assets với hash mới.
2. Upload assets versioned trước.
3. Deploy HTML manifest tham chiếu URLs mới.
4. Duy trì các URLs cũ trong khoảng rollback/clients cũ còn dùng.
5. Dọn assets cũ theo retention policy, không xóa ngay khi deploy.
6. Gắn `no-cache` hoặc TTL ngắn cho HTML shell/manifest cần nhận URL mới.

**Không áp `immutable` cho `/api/product/17` hoặc `/index.html` nếu cùng URL thường đổi nội dung.**

## 18. Vary: cùng URL nhưng nhiều representation

Cache key của HTTP thường dựa vào URL/method cùng các yếu tố policy khác. Khi response thay đổi theo một **request header**, origin cần khai báo `Vary` phù hợp.

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
```

Request:

```http
GET /public/articles/17 HTTP/1.1
Accept-Language: vi
```

Không nên trả representation tiếng Việt cho request sau:

```http
GET /public/articles/17 HTTP/1.1
Accept-Language: en
```

nếu response thực sự khác theo Accept-Language.

### Các Vary thường gặp

| Header trong Vary | Dùng khi | Chú ý |
| --- | --- | --- |
| `Accept-Encoding` | Có response nén và không nén | Cache/ETag phải xử lý variants |
| `Accept-Language` | Representation được dịch theo request | Normalize ngôn ngữ để tránh variant bùng nổ |
| `Origin` | CORS response phản ánh Origin theo allowlist | Cần phù hợp Access-Control-Allow-Origin |
| `Accept` | JSON/HTML/content negotiation | Có thể tạo nhiều variants |
| `Cookie` | Response thay đổi theo Cookie | Cực kỳ dễ bùng cache key; với private data, nên private/no-store |
| `Authorization` | Response phụ thuộc thông tin xác thực | Không nên coi Vary một mình là chiến lược bảo mật shared-cache |

**Vary không tự là access control.** Một shared cache cấu hình bỏ qua Vary, custom cache key hoặc normalize headers sai vẫn có thể phục vụ nhầm. Dữ liệu cá nhân hóa nên dùng `private`/`no-store` và security checks rõ ràng.

### Vary: *

`Vary: *` biểu thị cache không thể xác định matching response bằng các request header có tên; các cache theo chuẩn không thể chọn response đã lưu để tái sử dụng như một match bình thường. Đây không phải cách thay thế phổ quát cho `no-store`.

## 19. Authorization, Cookie, Set-Cookie: vùng rủi ro cao

### Authorization

Một request:

```http
GET /api/me HTTP/1.1
Authorization: Bearer example-token
```

không nên được đánh dấu public cache chỉ vì response code là 200. Theo HTTP shared-cache rules, response cho request có Authorization có những hạn chế riêng; một số **explicit response directives** như `public`, `s-maxage` hoặc `must-revalidate` có thể ảnh hưởng điều kiện cho shared cache tái sử dụng. Vì vậy không dựa vào sự xuất hiện của Authorization như **bảo đảm tuyệt đối** rằng CDN sẽ không lưu.

Với dữ liệu tài khoản:

```http
Cache-Control: no-store
```

là lựa chọn rõ ràng hơn, cùng với kiểm soát CDN/routing.

### Cookie

HTTP Cookie có thể làm response cá nhân hóa. **Có Cookie trong request không tự buộc mọi shared cache không lưu response.** Một số CDN mặc định bypass cache khi có cookie, nhưng đó là behavior do nhà cung cấp/config quyết định, không phải một chứng minh giao thức cho mọi triển khai.

### Set-Cookie

Response có `Set-Cookie` cũng **không phải tự động được bảo vệ khỏi mọi shared caching chỉ nhờ header đó**. Tùy policy và CDN config, response vẫn có thể được lưu nếu không có directive hạn chế đúng.

**Ví dụ sai nguy hiểm:**

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Set-Cookie: session=...
Content-Type: application/json

{"name":"User A","role":"admin"}
```

Nếu shared cache ghi nhận response này rồi phục vụ cho user khác, có nguy cơ lộ session/data. Không giải bằng cách chỉ thêm `Vary: Cookie` khi việc chia sẻ dữ liệu không được phép; hãy đặt `no-store` hoặc `private` thích hợp và kiểm tra toàn bộ CDN config.

## 20. Những tình huống “không có Cache-Control” vẫn có thể được cache

Một nhầm lẫn khác:

> Không trả Cache-Control thì browser/CDN sẽ chắc chắn không lưu.

Sai. HTTP caches có thể sử dụng **explicit freshness** từ các header khác hoặc **heuristic freshness** khi response đủ điều kiện theo status/semantics. Một số loại response, bao gồm một số `404`, có thể bị cache theo heuristic trong trường hợp phù hợp.

Ví dụ một endpoint `GET /api/items/new-id` trả 404 vì item chưa có. Nếu không kiểm soát caching, một cached 404 có thể làm user vẫn thấy NOT_FOUND sau khi item được tạo.

### Bài học cho API

- Với endpoint nhạy cảm, phát directive chủ động, thường `no-store`.
- Với public cacheable data, đặt TTL có chủ đích và validators.
- Với negative response, xác định TTL và invalidation CREATE/RESTORE.
- Với response thay đổi theo query/headers, đặt key/Vary chính xác.
- Với 404 do timeout DB hay permission error, không biến nó thành negative cache một cách ngẫu nhiên.

**Không bỏ qua 3xx/4xx/5xx** khi review caching. Caching behavior phụ thuộc status code, request method, explicit cache directives và quy tắc chuẩn.

## 21. Các method và status codes: đừng cache mù mọi response

GET và HEAD là nơi HTTP caching phổ biến nhất. Một số response của methods/status khác có thể cacheable theo những điều kiện cụ thể của HTTP semantics, nhưng không nên tự động cache POST/PUT/DELETE hoặc response có side effects theo giả định của GET.

| Response | Chính sách xuất phát hợp lý | Lưu ý |
| --- | --- | --- |
| GET static hashed asset 200 | `public, max-age=31536000, immutable` | URL bất biến |
| GET HTML shell 200 | `no-cache` + validator | Cần nhận asset URLs mới |
| GET public catalog 200 | `public` + TTL ngắn/CDN TTL có kiểm soát | Invalidation khi nguồn đổi |
| GET user profile 200 | `no-store` hoặc `private` theo chính sách | Không public |
| GET item not found 404 | Directive rõ, negative TTL ngắn nếu phù hợp | CREATE/RESTORE |
| HTTP 304 | Metadata cho conditional validation | Không có body representation mới |
| Redirect 301/308 | Có thể được cache theo semantics | URL đổi phải tính migration/TTL |
| Response lỗi tạm 500/503 | Không biến lỗi tạm thành cached business data | Cân nhắc stale-if-error đúng domain |

**Không định nghĩa một global filter “mọi response 200 public, mọi response 404 cache 1 giờ”** cho hệ thống có nhiều tenant, authentication và dữ liệu thay đổi.

## 22. no-transform và rủi ro thay đổi representation

```http
Cache-Control: public, max-age=300, no-transform
```

`no-transform` yêu cầu intermediaries không biến đổi payload representation theo cách bị directive cấm, ví dụ image transcoding hay các tối ưu hóa nội dung phù hợp với định nghĩa protocol.

Có thể quan trọng khi:

- Byte representation cần ổn định.
- Signature/hash ở tầng ứng dụng dựa trên bytes cụ thể.
- Data format không cho phép proxy tự sửa.
- Việc thay đổi content encoding/format tác động validator/ETag.

Nó không cấm một application server tự sinh nhiều representation theo content negotiation; để kiểm soát variants, vẫn cần `Vary` và ETag đúng.

**Không nên thêm no-transform một cách mù quáng** nếu bạn đang chủ động muốn CDN tối ưu ảnh hoặc nén phù hợp. Đánh giá trade-off bandwidth/CPU và correctness.

## 23. Cache-Control cùng CDN-specific policies

Một số CDN/reverse proxies có policy riêng, chẳng hạn:

- CDN edge TTL override.
- Cache by query/headers/cookies.
- Bypass/force-cache theo route.
- Purge theo URL/tag/surrogate key.
- Origin shield/collapsed forwarding.
- Stale while revalidate/stale on error theo tính năng của nhà cung cấp.
- Các header hướng CDN như `CDN-Cache-Control` hoặc `Surrogate-Control` trên những hệ thống hỗ trợ.

Ví dụ định hướng cho CDN hiểu `CDN-Cache-Control`:

```http
Cache-Control: public, max-age=30
CDN-Cache-Control: public, max-age=300
```

Cần kiểm tra CDN/proxy cụ thể hiểu header này hay không, nó áp cho loại cache nào và precedence so với `Cache-Control`/custom rules. **Không tự khẳng định mọi CDN sẽ dùng 300 giây** chỉ vì origin phát header.

### Ràng buộc source freshness

Nếu product update cần xuất hiện trên mọi client trong 30 giây, một CDN edge TTL 300 giây chỉ an toàn khi có purge/versioning đáng tin và đường read được đo, hoặc khi hợp đồng nghiệp vụ cho phép cũ tới 300 giây. Một quy tắc edge override có thể phá hỏng policy được review trong Spring Boot.

## 24. Cache key CDN không nhất thiết giống key của Redis

Một URL:

```text
https://shop.example.com/products?tenant=t42&locale=vi&sort=price
```

có thể bị CDN cấu hình:

- Bỏ qua tất cả query parameters.
- Chỉ chọn một số query parameters.
- Normalize query order.
- Phân biệt hoặc không phân biệt một số headers.
- Bypass cache khi Cookie có mặt.
- Normalize request path/trailing slash.

Nếu origin trả kết quả khác nhau theo `tenant`/`locale`/`sort`, việc bỏ bất kỳ input nào khỏi CDN cache key có thể dẫn tới trả sai response, thậm chí lộ dữ liệu.

**Thiết kế key end-to-end:**

| Tầng | Key logic | Cần kiểm tra |
| --- | --- | --- |
| Browser cache | URL + Vary matching, policy | Locale/content negotiation |
| CDN | Custom normalized URL/header key | Tenant, query, auth, edge rules |
| Spring Cache | Cache region + SpEL key | Tenant, locale, permissions |
| Redis | Service/schema/region/key prefix | Collision, serial/version, TTL |
| DB | Source identity/revision | Row/transaction consistency |

Tất cả key phải chứa những chiều dữ liệu thực sự ảnh hưởng response. Nhưng đưa user-specific input vào shared key **không tự làm dữ liệu private an toàn để share**; access control vẫn cần xét độc lập.

## 25. Thiết kế policy mẫu cho bốn loại nội dung

### A. Static assets fingerprinted

```http
Cache-Control: public, max-age=31536000, immutable
```

Điều kiện: URL thay khi bytes thay; deploy/rollback vẫn giữ file cũ đủ lâu.

### B. HTML shell có thể đổi

```http
Cache-Control: no-cache
ETag: "index-build-451"
```

Browser có thể lưu nhưng revalidate; 304 khi build chưa đổi. Nếu chứa data user nhạy cảm, chuyển sang `no-store`/`private` theo trường hợp.

### C. Public catalog API

```http
Cache-Control: public, max-age=20, s-maxage=90, stale-while-revalidate=15
ETag: "catalog-v128-vi"
Vary: Accept-Language, Accept-Encoding
```

Chỉ dùng nếu catalog thực sự không cá nhân hóa, key/variant đúng và nghiệp vụ chịu được khoảng stale; nếu update cần phản ánh nhanh, bổ sung CDN purge/revalidation.

### D. User account API

```http
Cache-Control: no-store
```

Không dựa vào CDN Vary/cookies để bảo vệ response cá nhân. Nếu quyết định cho browser caching vì performance, cần tài liệu privacy/security rõ và chọn `private`/validation đúng thay vì mặc định public.

### E. Quyết định thanh toán

```http
Cache-Control: no-store
```

Header ngăn HTTP caching theo chuẩn, nhưng server vẫn phải xác minh giá, hạn mức, promotion, authorization và DB transaction từ nguồn có thẩm quyền. **no-store không tạo ACID.**

## 26. Tương tác giữa HTTP Cache-Control với Caffeine/Redis

Giả sử:

```text
CDN: s-maxage=120
Spring Redis L2: expireAfterWrite tương đương TTL 30s
Caffeine L1: TTL 10s
DB: product đổi theo thời gian thực
```

Request có thể dừng tại CDN trong 120 giây, nên việc Caffeine/Redis hết hạn ở 10/30 giây **không khiến CDN tự refresh**. Ngược lại khi CDN hết hạn, origin có thể dùng Redis L2 vừa được nạp lại bằng một source read replica đang lag.

Hỏi ba câu:

1. HTTP freshness ở edge/browser dài tối đa bao lâu?
2. Source revision được đưa tới từng tầng trong bao lâu khi DB commit?
3. Nếu event invalidation bị mất hoặc một loader publish bản cũ, có đường reconcile/version guard nào?

**Không cộng/trừ TTL một cách cơ học** rồi tuyên bố một giới hạn stale tuyệt đối. Freshness từ DB commit phụ thuộc publication/invalidation lag, replication lag, số tầng, retry, mọi đường refill và chính sách lỗi.

## 27. CDN purge và versioned URL: tránh chờ TTL khi có cập nhật

Một hệ thống cần đưa bản cập nhật public content lên CDN nhanh có thể sử dụng:

- **Versioned URL:** đổi URL khi representation đổi, rất phù hợp static assets.
- **Purge/invalidate theo URL:** thông báo CDN loại cached response liên quan.
- **Purge theo cache tags/surrogate keys:** dùng khi provider hỗ trợ, phù hợp một thay đổi ảnh hưởng nhiều URLs.
- **Soft purge/SWR:** tùy CDN, có thể phục vụ stale trong lúc refresh và phải phù hợp business.
- **Short TTL:** giảm stale tối đa trong điều kiện đơn giản nhưng tăng validation/traffic nguồn.

### Ví dụ race nguồn

```text
t0 DB COMMIT rev21.
t1 Purge CDN /product/17.
t2 CDN request origin để refill.
t3 Origin Redis L2 vẫn rev20 (event chưa tới).
t4 CDN cache lại rev20 với s-maxage=300.
```

Purge **một mình** không bảo đảm CDN lấy được giá trị mới. Cần DB → origin cache publication/invalidation ordering, source revision guard hoặc source-authoritative read khi refill sau update.

### Không flush toàn bộ cache

Global purge có thể khiến hàng nghìn edge locations đồng thời hit origin, Redis, DB, gây cache avalanche. Hãy định nghĩa blast radius và cách warm-up/traffic ramp theo source load budget.

## 28. Vary không thể sửa một cơ chế auth bị cache sai

Một nhóm đề xuất:

```http
Cache-Control: public, s-maxage=300
Vary: Authorization, Cookie
```

cho `GET /api/me` và tin rằng mỗi user sẽ có variant riêng.

Vấn đề:

- Cache key theo auth headers/cookie có thể quá lớn và giữ token/PII.
- CDN/custom Vary normalization có thể không hoạt động như đội ngũ giả định.
- Một số proxies có policy bỏ qua hoặc tùy chỉnh Authorization/Cookie.
- Credential rotation và logout không tự purge mọi variant.
- Quyền truy cập được cập nhật nhưng response vẫn fresh theo HTTP.
- Chỉ một bug chia sẻ variant có thể làm lộ dữ liệu nghiêm trọng.

**Phương án an toàn hơn:** response cá nhân hóa/authorization-sensitive dùng `private` hoặc `no-store` theo phân loại dữ liệu; chỉ cache những projection thật sự public đã được xác định rõ.

Một public endpoint có thể yêu cầu đăng nhập vì network gateway, nhưng nội dung response hoàn toàn giống nhau cho mọi user. Trong trường hợp đó, shared caching có thể được thiết kế có điều kiện — phải kiểm tra response independence, Authorization handling, Cache-Control và CDN rules cụ thể; không tự bật public trên toàn bộ endpoints có auth.

## 29. HTTP caching và cache poisoning

Cache poisoning xảy ra khi cache giữ một representation dựa trên input mà cache key không phân biệt đủ, rồi phục vụ representation đó cho request khác.

Ví dụ:

- Origin dùng `X-Forwarded-Host` để tạo absolute links.
- CDN không đưa header đó vào cache key.
- Một request được điều khiển tạo redirect/link sai.
- Shared cache giữ response, phục vụ lại cho users khác.

Hoặc:

- Origin dùng query `locale=vi` để trả tiếng Việt.
- CDN được cấu hình bỏ qua query.
- Edge cache hit trả sai ngôn ngữ.

### Biện pháp phòng ngừa

1. Normalize URL/query trước khi cache.
2. Allowlist trusted forwarding headers; không tin client tự gửi.
3. Đảm bảo cache key chứa mọi input làm thay đổi public representation.
4. Với dữ liệu user-specific, không shared-cache response.
5. Không dùng wildcard caching cho endpoints phản chiếu untrusted input.
6. Test với hai users/tenants/cookies/headers khác nhau.
7. Theo dõi CDN `HIT/MISS` và cache key debugging theo cách không lộ bí mật.
8. Kiểm tra response header `Vary` và cấu hình CDN sau mỗi thay đổi routing.

**Độ nguy hiểm của cache poisoning không giảm vì TTL ngắn.** Ngay cả vài giây cũng có thể ảnh hưởng lượng lớn request ở một hot path.


## 30. Spring Boot: thiết lập Cache-Control cho public API

Ví dụ một endpoint Spring MVC đọc catalog public với cache policy rõ:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public class PublicCatalogController {
    private final CatalogService catalog;

    public PublicCatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/public/catalog/{id}")
    public ResponseEntity<ProductView> get(
            @PathVariable String id,
            @RequestHeader(value = "Accept-Language", required = false)
            String acceptLanguage,
            WebRequest webRequest) {

        String locale = normalizeLocale(acceptLanguage);
        ProductView view = catalog.loadPublicView(id, locale);

        // ETag phải nhận diện đúng representation thực tế.
        String etag = "\"catalog-" + locale + "-"
            + view.revision() + "-schema2\"";

        CacheControl policy = CacheControl
            .maxAge(Duration.ofSeconds(45))
            .cachePublic();

        if (webRequest.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .cacheControl(policy)
                .eTag(etag)
                .varyBy("Accept-Language")
                .build();
        }

        return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(etag)
            .varyBy("Accept-Language")
            .body(view);
    }

    private String normalizeLocale(String header) {
        return (header != null && header.startsWith("en"))
            ? "en" : "vi";
    }
}
```

`CatalogService`, `ProductView` là kiểu ứng dụng giả định. Cách normalize language đơn giản chỉ nhằm minh họa; production phải thực hiện content negotiation đúng danh sách locale hỗ trợ và cache key.

**Phải kiểm tra trên Spring Framework version thực** xem `WebRequest.checkNotModified` phối hợp với `ResponseEntity`/headers thế nào, đặc biệt khi có filters/security middleware ghi response.

### Tại sao đây chưa phải tối ưu origin hoàn chỉnh?

Trong code trên, `catalog.loadPublicView` chạy **trước khi** kiểm tra ETag. Vì vậy dù origin trả 304, request vẫn có thể mất chi phí đọc DB/render DTO.

Một thiết kế tối ưu hơn:

1. Lấy revision/representation validator rẻ từ cache nguồn có thẩm quyền.
2. So conditional headers.
3. Nếu Not Modified, trả 304 không cần build full body.
4. Nếu modified, build body và gửi 200.
5. Không được dùng revision quá cũ để trả 304 sai cho response đã thay đổi.
6. Revision token phải bao gồm các dependency ảnh hưởng output như locale, pricing scope hoặc projection schema.

**Lợi ích 304 phụ thuộc chỗ đặt validator, không chỉ sự tồn tại của ETag header.**

## 31. Spring Boot: response nhạy cảm phải đặt no-store

Một API profile cá nhân:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AccountController {
    private final AccountService accounts;

    public AccountController(AccountService accounts) {
        this.accounts = accounts;
    }

    @GetMapping("/api/me")
    public ResponseEntity<AccountView> me() {
        AccountView profile = accounts.currentAuthenticatedProfile();
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(profile);
    }
}
```

Tài khoản vẫn phải được authentication/authorization đúng; no-store chỉ xử lý HTTP cache reuse.

### Spring Security và security headers

Spring Security thường cung cấp default cache-control headers bảo thủ cho các response trong scope cấu hình bảo mật khi ứng dụng chưa ghi cache headers. Tuy nhiên:

- Điều kiện áp dụng và cách override phụ thuộc Spring Security version/config.
- Một endpoint public có explicit cache header có thể được cấu hình khác.
- Global security filter có thể override hoặc thêm headers, tạo xung đột.
- Không loại bỏ mặc định bảo vệ trên **mọi endpoint** chỉ để CDN cache một route public.
- Luôn kiểm tra **response sau toàn bộ filter chain/reverse proxy**, không chỉ xem code controller.

Kiểm thử phải xác nhận `/api/me` không bị shared cache, còn `/public/catalog/...` chỉ được public-cache khi response thực sự không cá nhân hóa.

## 32. Tách HTTP cache policy theo route, không theo tất cả GET

Một chiến lược rõ ràng:

| Route | Response data | Response Cache-Control |
| --- | --- | --- |
| `/assets/app.a1b2.js` | Versioned immutable bytes | `public, max-age=31536000, immutable` |
| `/index.html` | Shell tham chiếu asset mới | `no-cache` + ETag |
| `/public/catalog` | Catalog công khai | `public, max-age=30, s-maxage=90` |
| `/api/me` | Dữ liệu user | `no-store` |
| `/api/orders/{id}` | Trạng thái order cá nhân | `no-store` hoặc private theo policy đã duyệt |
| `/api/checkout/quote` | Giá quyết định hoặc sắp hết hạn | `no-store`, nguồn có thẩm quyền |
| `/public/feature-flags/v17` | Versioned public projection | Có thể TTL dài nếu content bất biến |

Không nhất thiết mọi endpoint cần Spring controller riêng để cấu hình; một filter/interceptor hoặc gateway có thể áp header theo allowlist routes. Nhưng cần tránh overwrite explicit policy từ endpoint nhạy cảm và phải kiểm tra thứ tự filters.

### Đừng quên các error responses

Một `404` hoặc `500` có thể đi qua error controller/filter và nhận header khác happy path. Hãy kiểm tra `200`, `304`, `404`, `500`/`503`, redirect và response lỗi auth nếu liên quan.

**Một route GET public vẫn có thể trả private data trong lỗi debug hoặc redirect**, nên security review phải xét mọi nhánh.

## 33. Kiểm thử bằng curl: quan sát header nhưng hiểu giới hạn

Ví dụ giả định origin:

```bash
curl -sS -D - -o /dev/null \
  "https://shop.example.com/public/catalog/17"

curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "catalog-vi-42-schema2"' \
  "https://shop.example.com/public/catalog/17"
```

Kỳ vọng tùy state:

- Request đầu nhận `200`, `Cache-Control`, `ETag`, `Vary` phù hợp.
- Conditional request nếu ETag đúng representation có thể nhận `304 Not Modified`.
- Nếu representation đã đổi, origin/CDN phải đưa `200` và ETag/body mới.
- Kiểm tra header khác như `Age` và CDN-specific hit indicators nếu có.
- Kiểm tra response code/headers cuối cùng qua gateway/CDN, không chỉ localhost.

**Rất quan trọng:** `curl` mặc định **không phải browser HTTP cache** và không tự duy trì một cache representation giữa các lệnh trong ví dụ. Chạy curl GET hai lần không chứng minh browser cache hit. Nó giúp quan sát origin/CDN response, conditional request và headers được phát.

### Kiểm tra request no-cache

```bash
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://shop.example.com/public/catalog/17"
```

Request này yêu cầu caches trên đường đi validate trước khi reuse cached response, nhưng không bắt origin trả `Cache-Control: no-store`.

### Kiểm tra private endpoints

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer TEST_TOKEN' \
  "https://shop.example.com/api/me"
```

Không dùng token thật trong lịch sử terminal, CI logs hoặc tài liệu. Trong production test có chứng thực, dùng secrets được quản lý và redact. Chỉ quan sát headers cần thiết, không xuất PII.

## 34. Browser DevTools: phân biệt memory/disk cache và CDN hit

Trong Chrome/Firefox developer tools, Network có thể cho thấy:

- Request được xử lý từ memory cache hoặc disk cache.
- Response 200 từ network.
- Conditional request dẫn tới 304.
- Request headers khi reload.
- CDN headers cho biết HIT/MISS theo provider.
- Transfer size khác resource size.

### Cạm bẫy khi test

1. Bật **Disable cache** trong DevTools sẽ làm hành vi browser cache khác người dùng thật.
2. Hard reload hoặc navigation reload có thể gửi request cache directives khác normal navigation.
3. Service Worker có thể can thiệp hoặc sử dụng Cache Storage, không hoàn toàn cùng semantics với HTTP cache thông thường.
4. Browser back/forward cache là một cơ chế khác, không đồng nhất với `Cache-Control` HTTP response cache.
5. Memory cache hit không chứng minh CDN/Redis đã không tham gia các request khác.
6. CDN HIT có thể do người dùng trước làm nóng, không chứng minh dữ liệu mới so với DB.

Để test production behavior: ghi lại trạng thái DevTools, cache settings, network path, user identity, request method và response headers. Không chỉ chụp một lần thấy `(from disk cache)` rồi kết luận policy an toàn.

## 35. Test privacy: hai users, nhiều tenants, nhiều variants

Một test bảo mật quan trọng cần ít nhất hai danh tính:

```text
User A, tenant A -> GET /api/me -> response A
User B, tenant B -> GET /api/me -> phải response B
User A -> GET /public/catalog?locale=vi -> public vi
User B -> GET /public/catalog?locale=en -> public en
```

Xác minh:

1. Shared CDN không phục vụ profile A cho B.
2. Response private có `private`/`no-store` thích hợp.
3. Không có public/s-maxage ngoài ý muốn trên endpoint authenticated.
4. Cache key CDN và `Vary` đúng khi locale/representation đổi.
5. CORS reflection có `Vary: Origin` khi applicable.
6. Query params/headers không bị CDN bỏ qua nếu làm thay đổi kết quả.
7. Logout/revoke/update không để browser/CDN dùng representation trái hợp đồng.
8. Redis/Spring cache key phía sau cũng chứa tenant/locale/permissions khi cần.
9. Không có secret/token nằm trong cache key, logs hoặc metrics labels.
10. Negative response 404/403 không bị shared-cache nhầm giữa users.

**Security test cần đánh giá dữ liệu thực sự được trả**, không chỉ kiểm tra có dòng `Cache-Control` hay không.

## 36. Test stale window và revalidation bằng fake origin/CDN

Một bài integration test có thể dùng fake origin và proxy/cache kiểm soát:

```text
T0:
  Origin version = 10
  GET -> 200 Cache-Control: max-age=10
  ETag: "rev10"

T5:
  Origin version = 11
  GET nếu cache còn fresh -> có thể nhận rev10

T11:
  GET -> revalidate
  If-None-Match: "rev10"
  Origin -> 200 rev11 với ETag: "rev11"

T22:
  GET -> revalidate
  Origin không đổi -> 304
  Cache dùng body rev11
```

Test này xác minh **HTTP policy**, không thay thế DB transaction test.

Nếu bật `stale-while-revalidate=5`, thêm test request trong 5 giây sau expiry có thể nhận stale và trigger validation nền theo hành vi CDN; test khi quá cửa sổ không được giả định tiếp tục trả stale không giới hạn.

Nếu bật `stale-if-error=30`, thử origin 503, 502, network timeout và kiểm tra provider có obey policy như mong đợi. Dùng clock/ticker giả hoặc test cache proxy điều khiển thời gian nếu có, tránh các test `Thread.sleep` sát ranh giới khó ổn định.

## 37. Số học: cache hit rate tiết kiệm bao nhiêu origin requests?

Giả sử:

- Public catalog nhận 12.000 GET/s ở CDN.
- Edge hit rate là 94% trên các GET đủ điều kiện cache.
- Mỗi response body 8 KiB nếu trả 200.
- Origin có Redis L2 với hit rate 90% trên các GET thực sự tới origin.
- Tạm bỏ qua revalidation 304, retries, refresh nền và cache bypass.

Số request đi origin:

\[
Q_{\text{origin}}=12.000(1-0{,}94)=720/s
\]

Số lượt đi DB trong mô hình đơn giản:

\[
Q_{\text{DB}}=720(1-0{,}90)=72/s
\]

Nếu không có CDN và Redis giữ cùng tỷ lệ hit 90%:

\[
Q_{\text{DB,noCDN}}=12.000(1-0{,}90)=1.200/s
\]

Theo mô hình này, CDN giúp giảm đáng kể request tới origin và DB. Nhưng **tỷ lệ hit giữa các tầng là conditional**, không được cộng 94% + 90%.

### Payload transfer

Nếu tất cả 12.000 request đều nhận body 8 KiB từ origin (mô hình không CDN):

\[
B_{\text{origin,noCDN}} =
12.000 \times 8\text{ KiB}
\approx 93{,}75\ \text{MiB/s}
\]

Với CDN 94% hit và 720 origin 200 responses/s:

\[
B_{\text{origin,CDN}} \approx
720 \times 8\text{ KiB}
\approx 5{,}625\ \text{MiB/s}
\]

**Giới hạn tính toán:** revalidation 304 vẫn tạo network request và headers nhưng không truyền body đầy đủ; CDN shield, compressed payload, stale-while-revalidate, misses, negative cache và user traffic skew làm con số thực khác.

## 38. Số học: tăng TTL giảm tải nhưng có thể tăng stale

Một public response với `max-age=300` được cache lúc `t=0`, DB update lúc `t=1`. Không có purge hoặc validator cho tới khi response hết fresh.

Trong mô hình một cache edge lý tưởng:

\[
S_{\text{potential}} \approx 300-1=299\ \text{giây}
\]

Nghĩa là cache có thể tiếp tục trả bản cũ trong gần 299 giây dù response “fresh” theo HTTP.

Nếu thêm `stale-while-revalidate=30`, một số request trong cửa sổ stale có thể vẫn nhận bản cũ trong lúc validation nền, tùy behavior của cache. Vì vậy không thể chỉ hạ Redis TTL còn 30 giây mà bảo đảm CDN không trả stale hơn 30 giây.

### Một policy được đề xuất

- Business yêu cầu catalog update được phản ánh trong 20 giây.
- CDN `s-maxage=10`, không có stale extension trái contract.
- Có event after-commit purge theo key hoặc versioned URL.
- Redis/Caffeine được invalidate hoặc dùng revision guard.
- SLO được đo DB commit → API/CDN response thực tế.

**Không khẳng định 10 giây là hard bound** khi event mất hoặc nguồn lag; cần thiết kế khi lỗi và kiểm thử để có giới hạn thật sự.

## 39. Bài toán cache stampede khi TTL đồng loạt hết

Giả sử nhiều HTTP responses có cùng:

```http
Cache-Control: public, s-maxage=60
```

và được cache gần cùng thời điểm sau deploy. Đến phút 60, nhiều hot URLs đồng loạt stale. Nếu CDN không coalesce validation/refill, có thể phát sinh hàng nghìn requests tới origin.

Ở origin, Redis TTL cũng có thể đồng loạt hết, tạo DB miss burst.

### Lớp bảo vệ

- CDN request collapsing/origin shield khi provider hỗ trợ.
- TTL jitter ở các cache nội bộ khi phù hợp; HTTP max-age có thể gắn policy theo content group hoặc staggered deployment, không đưa random TTL gây policy khó đo.
- Prewarm những hot URLs theo budget.
- Caffeine/Redis per-key single-flight ở đúng scope.
- Global DB source QPS budget và bounded fallback.
- Timeout/retry có backoff và jitter.
- Circuit breaker khi origin/DB quá tải.
- Không purge mọi URLs cùng lúc nếu không có warm-up plan.

Một edge cache policy “rất đúng TTL” vẫn có thể gây **availability issue** nếu nhiều key cùng đổi freshness state.

## 40. Metrics nào mới đánh giá được HTTP caching?

| Metric | Mục tiêu |
| --- | --- |
| `http_cache_hit_ratio` theo edge/browser route | Mức tiết kiệm origin requests |
| `http_cache_status` HIT/MISS/BYPASS/EXPIRED/REVALIDATED | Vì sao response đến origin |
| `http_response_age_seconds` | Tuổi HTTP response được phục vụ |
| `http_revalidation_304_total` | Có bao nhiêu conditional checks giữ body cũ |
| `http_200_body_bytes_total` | Payload từ origin tới edge/client |
| `origin_requests_per_sec` | Mức tải thực origin |
| `origin_api_latency_p95_p99` | Latency khi cache miss/validate |
| `db_load_qps` | Miss ở origin có tác động DB không |
| `cdn_purge_requests/errors/lag` | Invalidation có được thực hiện không |
| `source_revision_mismatch_total` | Response trả phiên bản thấp hơn yêu cầu |
| `stale_served_total / stale_age_seconds` | Độ cũ theo DB commit/nguồn nghiệp vụ |
| `cache_cross_tenant_violation_total` | Tín hiệu security incident; phải ưu tiên xử lý |
| `edge_5xx_rate / fallback_rate` | Ảnh hưởng khi origin lỗi |

**Đừng dùng HTTP Age để thay source staleness.** Age có thể thấp trong khi origin vừa render một Redis entry cũ hơn DB nhiều phút.

Không đưa user IDs, access tokens, raw URLs với PII hoặc raw cache keys vào metric labels. Chọn route templates/cache groups, status và variant categories có cardinality thấp.

## 41. Case study: catalog, tài khoản và static assets trên một website

Một nền tảng thương mại điện tử có:

- 15.000 GET/s vào trang public catalog.
- 4.000 GET/s vào API profile/account có Authorization.
- 8.000 GET/s tải static JS/CSS.
- CDN đứng trước Spring Boot origin.
- Origin dùng Caffeine L1 và Redis L2.
- Catalog được cập nhật nhiều lần/phút, phải hiển thị bản mới trong một ngân sách đã nêu.
- User profile có quyền truy cập và dữ liệu cá nhân.
- Assets có fingerprint trong URL.

### Phương án ban đầu

**Static assets**

```http
Cache-Control: public, max-age=31536000, immutable
```

Chỉ áp khi URL đổi nếu content đổi.

**HTML shell**

```http
Cache-Control: no-cache
ETag: "build-934"
```

Giúp nhận manifest mới, tái sử dụng body qua 304 khi chưa đổi.

**Catalog public**

```http
Cache-Control: public, max-age=15, s-maxage=30
ETag: "catalog-vi-rev123"
Vary: Accept-Language
```

Kèm publish/invalidation/versioning theo source revision. Nếu cần stale fallback khi lỗi phải xem business acceptance trước khi thêm SWR/SIE.

**Account**

```http
Cache-Control: no-store
```

Cần kiểm tra CDN bypass và không cache private response.

### Những điều phải xác minh

1. Catalog có thật sự không phụ thuộc user role/price tier?
2. Tenant có cần nằm trong URL/edge key? Nếu output thay theo tenant nhưng HTTP shared caching không an toàn, phải chuyển sang private.
3. Currency, language, filter, sort có ảnh hưởng representation và cache key không?
4. CDN s-maxage có phá freshness SLO khi DB update?
5. Revalidation ETag có đọc đúng revision hay chỉ dựa vào stale L2?
6. User profile có response Set-Cookie hoặc Authorization mà cache rule global đánh dấu public không?
7. Khi Redis L2 outage, origin có chuyển toàn tải tới DB không?
8. Khi deploy assets mới, HTML shell có tham chiếu URLs fingerprinted mới nhưng không xóa cũ quá sớm không?

**Một policy HTTP tốt là policy theo data class**, không phải một dòng global “cache everything for 5 minutes”.

## 42. Bài thực hành: đọc HTTP response và dự đoán hành vi

Xét sáu response độc lập:

```http
A) Cache-Control: no-store

B) Cache-Control: no-cache
   ETag: "v17"

C) Cache-Control: private, max-age=120

D) Cache-Control: public, max-age=30, s-maxage=180

E) Cache-Control: public, max-age=60,
                  stale-while-revalidate=20,
                  stale-if-error=100

F) Cache-Control: public, max-age=31536000, immutable
   URL: /assets/app.72af4d3a.js
```

**Câu hỏi:**

1. Response nào không nên được HTTP caches lưu theo directive?
2. Response nào có thể lưu nhưng phải validate trước mỗi reuse?
3. Response nào browser có thể lưu còn shared CDN không được?
4. Với D, browser và CDN có cùng TTL không?
5. Với E, tại tuổi 65 giây, khi origin khỏe và có request, cache có thể làm gì?
6. Với E, origin trả 503 tại tuổi 130 giây: cache có chắc trả stale không?
7. Với F, nếu deploy ghi đè cùng URL với bytes khác, lỗi gì xảy ra?
8. Nếu A là một user profile nhưng CDN config ép cache, phải xem đây là vấn đề gì?
9. Nếu E có thêm `must-revalidate`, có nên mặc định stale fallback vẫn hoạt động?
10. Nếu response D chứa tên user có Authorization, `public` và `s-maxage` có thể nguy hiểm thế nào?

### Đáp án tham khảo

1. **A:** `no-store` chỉ thị không lưu trong HTTP caches.
2. **B:** `no-cache` có thể lưu để dùng 304 nhưng phải validation trước reuse.
3. **C:** `private` cho private cache, không cho shared cache lưu response.
4. **D:** browser dùng `max-age=30`; shared cache dùng `s-maxage=180` theo semantics.
5. **E:** ở 65 giây (5 giây stale), nếu cache hỗ trợ SWR và không có directive cấm, nó có thể trả stale và validate nền.
6. **E:** không chắc; phụ thuộc support, loại lỗi, tuổi currentAge, các policy khác và availability.
7. **F:** client giữ asset cũ trong thời gian dài; filename fingerprint phải bất biến.
8. **A:** cache misconfiguration/privacy issue; kiểm tra/fix ngay, purge data đã cache và điều tra phạm vi ảnh hưởng theo quy trình.
9. **E + must-revalidate:** không mặc định; có xung đột về stale reuse cần chọn policy rõ và test.
10. **D với Authorization:** shared caching của personalized data có thể dẫn đến cross-user response leak. Không đặt public/s-maxage cho endpoint đó nếu chưa có policy và cache key an toàn.

## 43. Checklist kiểm thử trước khi bật cache HTTP production

- [ ] Đã phân loại response public, private, nhạy cảm và transaction-related.
- [ ] Không áp `public` cho response mang dữ liệu user/tenant không được phép chia sẻ.
- [ ] `no-cache` không bị hiểu nhầm là `no-store`.
- [ ] `max-age` và `s-maxage` có TTL phù hợp với từng loại cache.
- [ ] Edge/CDN overrides được review, không âm thầm kéo dài TTL.
- [ ] SWR/SIE chỉ dùng khi stale response được nghiệp vụ cho phép.
- [ ] `must-revalidate`/`no-cache` được kiểm tra khi origin unavailable.
- [ ] Static hashed assets dùng `immutable` và URL content-addressed đúng.
- [ ] HTML shell/manifest không bị giữ quá lâu khi deploy.
- [ ] ETag/Last-Modified thực sự thay đổi khi representation thay đổi.
- [ ] Conditional GET trả 304 đúng, có cached body để tái sử dụng.
- [ ] Có `Vary` phù hợp với locale/content encoding/content negotiation.
- [ ] CDN cache key không bỏ những query/headers ảnh hưởng public response.
- [ ] Authorization/Cookie/Set-Cookie và cross-tenant responses đã được security test.
- [ ] Error/404/redirect headers được đánh giá, không chỉ response 200.
- [ ] Redis/Caffeine cache TTL không bị đồng nhất với HTTP TTL.
- [ ] Có source revision/invalidation để đáp ứng freshness sau DB commit.
- [ ] CDN purge/versioned URL có thứ tự đúng với source publication.
- [ ] Có backpressure khi nhiều edge keys hết TTL/purge cùng lúc.
- [ ] Không biến cache outage thành DB avalanche.
- [ ] Đã test browser cache thật, CDN HIT/MISS và conditional requests riêng biệt.
- [ ] Biết curl mặc định không lưu HTTP cache qua nhiều lần chạy.
- [ ] Có metrics Age, 304, edge hit/miss, origin load, DB QPS, stale-served.
- [ ] Có runbook cache poisoning/privacy incident và rollback.

## 44. Runbook khi người dùng thấy dữ liệu cũ hoặc sai tài khoản

Khi nhận báo cáo “đã sửa DB nhưng trang vẫn cũ”:

1. **Xác minh nguồn:** record/revision mới đã commit chưa?
2. **Xác minh URL và cache key:** query, locale, tenant, content negotiation có đúng không?
3. **Quan sát CDN:** response là HIT, MISS, REVALIDATED, BYPASS hay stale fallback?
4. **Đọc Cache-Control thực tế:** browser TTL, shared TTL, SWR/SIE, Age, Expires.
5. **Xem CDN override rules:** có ép TTL, bỏ query, bỏ Vary hoặc cache authenticated path không?
6. **Kiểm tra origin revision:** Spring Boot có trả giá trị mới nhất khi bypass CDN không?
7. **Kiểm tra L1/L2:** Caffeine/Redis có stale do invalidation, replica lag hoặc loader race không?
8. **Kiểm tra ETag:** có trả 304 sai dù representation đổi?
9. **Kiểm tra event/purge:** DB commit → invalidate Redis/L1 → purge CDN có đúng thứ tự không?
10. **Giới hạn phạm vi remediation:** purge URLs/tags liên quan hoặc chuyển policy của route bị lỗi, tránh flush global.
11. **Nếu có cross-user leak:** ưu tiên ngăn shared reuse, thu hồi dữ liệu cache, điều tra logs/scope và xử lý theo quy trình sự cố bảo mật.
12. **Nếu origin quá tải:** bật source load shedding/circuit breaker, warm-up có giới hạn và kiểm tra p99/DB QPS.
13. **Sau sửa:** thêm regression test hai users, multi-tenant, conditional 304 và deploy migration.

Một phản ứng “tăng max-age để đỡ DB” trong khi dữ liệu sai revision có thể làm vấn đề nghiêm trọng hơn.

## 45. Các anti-pattern phải tránh

| Anti-pattern | Vì sao sai | Thay thế |
| --- | --- | --- |
| “no-cache nghĩa là không lưu” | Có thể lưu, phải revalidate | no-store khi không muốn lưu |
| “max-age=0 nghĩa là no-store” | Vẫn có thể lưu/validate | Chọn directive theo ý định |
| “s-maxage đặt TTL browser” | Chỉ shared caches | max-age cho browser |
| “HTTP Age chính là tuổi từ DB commit” | Origin có thể đã stale | Source revision/freshness metrics |
| “public cho mọi GET để tăng CDN HIT” | Lộ user/tenant data | Data classification và private/no-store |
| “Có Authorization/Cookie nên CDN chắc không cache” | Có explicit overrides/behavior khác | Cache policy rõ + security test |
| “Set-Cookie tự chống shared caching” | Không phải bảo đảm | no-store/private, đúng CDN config |
| “Vary: Cookie làm personalized data an toàn” | Cache key nổ và vẫn có config risk | Không shared-cache private data |
| “ETag không đổi khi locale/schema đổi” | 304 sai representation | Validator theo variant |
| “CDN TTL 5 phút nhưng Redis TTL 30s nên fresh trong 30s” | CDN có thể hit 5 phút | E2E freshness contract |
| “Purge CDN xong chắc origin trả bản mới” | Origin L2 có thể chưa invalidate | Source revision/order/read guard |
| “SWR = refresh theo cron” | Access/provider-triggered | Test thực tế và prewarm khi cần |
| “stale-if-error cho mọi API” | Trả stale gây lỗi nghiệp vụ | Chỉ data được phép stale |
| “Một key nóng thêm Redis nodes là đủ” | Hotspot không tự phân tán | L1/CDN, redesign, capacity |
| “curl chạy lại chứng minh browser cache” | curl không có local HTTP cache mặc định | Browser DevTools/proxy test |
| “Không có Cache-Control thì chắc không cache” | Có heuristic/status caching | Explicit response policy |
| “FLUSHALL để xóa một URL lỗi” | Tạo global miss storm | Targeted purge/versioning |

## Kết luận

**Cache-Control là công cụ điều khiển khả năng lưu và tái sử dụng HTTP response, không phải công cụ trực tiếp xác nhận dữ liệu mới nhất từ DB.** `no-store` yêu cầu HTTP caches không lưu; `no-cache` cho phép lưu nhưng đòi hỏi revalidation trước reuse; `private/public` xác định phạm vi cache; `max-age/s-maxage` quyết định freshness theo từng loại cache; các stale extensions chỉ được dùng trong giới hạn và khi nghiệp vụ cho phép.

Đối với DATA_CACHING, một hệ thống đáng tin cần phối hợp **Cache-Control, ETag/304, Vary, CDN cache key và purge/versioned URLs** với **Caffeine/Redis TTL, source revision, after-commit invalidation, ngân sách tải nguồn, metrics p95/p99 và security test multi-user/multi-tenant**. Khi hiểu rõ mỗi tầng cache kiểm soát điều gì, bạn có thể giảm network/DB load và độ trễ mà không đánh đổi tính đúng đắn, độ mới hoặc quyền riêng tư.
