# Date, Age và Expires trong tính toán độ mới

Một trình duyệt nhận response từ CDN lúc 09:01:30. Trong headers có:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:02:00 GMT
Content-Type: application/json

{"catalogVersion":12}
```

Response này **còn mới (fresh) hay đã cũ (stale)**? Nếu nhìn `Expires`, hạn là 09:02:00 GMT; nếu chỉ nhìn thời điểm browser vừa nhận, có người sẽ tưởng còn đầy đủ hai phút. Nhưng **`Age: 90` nghĩa response đã có tuổi ước lượng khoảng 90 giây**, không phải vừa sinh ra ở CDN. Khi freshness lifetime là 120 giây, ở thời điểm nhận có thể chỉ còn **khoảng 30 giây freshness**.

Trong một response khác:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:02:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
```

Browser/private cache dùng `max-age=60` nên response **đã stale theo private policy**, trong khi CDN/shared cache có thể **còn fresh** theo `s-maxage=300`. Cùng một body, nhưng hai cache tiers có chính sách freshness khác nhau. **`Date`, `Age` và `Expires` phải được đọc trong bối cảnh Cache-Control, request directives và cách tính tuổi của HTTP**, không dùng từng header một cách tách rời.

Bài này thuộc chương **Bộ nhớ đệm**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Chủ đề trực tiếp: **“Date, Age và Expires trong tính toán độ mới”**.

## 1. Mục tiêu học tập và bản đồ thuật ngữ

Sau bài học, bạn có thể:

1. Giải thích vai trò chính xác của **`Date`, `Age` và `Expires`** trong một HTTP response.
2. Phân biệt **tuổi hiện tại** (*current age*), **thời gian được coi là còn mới** (*freshness lifetime*) và **phần thời gian còn lại** (*remaining freshness*).
3. Tính `current_age` từ `Date`, `Age`, thời điểm request/response và thời gian lưu trong cache.
4. Tính `freshness_lifetime` theo thứ tự ưu tiên của `s-maxage`, `max-age`, `Expires` và heuristic freshness.
5. Hiểu cách đồng hồ origin/cache lệch nhau, các proxy/CDN nối tầng và sự cố thiếu/sai HTTP-date ảnh hưởng phép tính.
6. Đọc đúng các directive `no-cache`, `no-store`, `must-revalidate`, `private`, `max-stale`, `min-fresh` và `max-age` ở request.
7. Phân tích các tình huống `ETag`/`304`, redirect, `404`, content negotiation, browser/private cache và CDN/shared cache.
8. Dùng `curl`, Browser DevTools và Java HttpServer/HttpClient để kiểm tra headers, validators và phép tính freshness mà không nhầm với HTTP cache HIT.
9. Thiết kế, đo và xử lý lỗi caching trong hệ thống thật mà không làm sai bảo mật hoặc business consistency.

### 1.1. Ba headers, ba câu hỏi

| Header | Hướng | Ý nghĩa chính | Điều **không** được suy ra |
| --- | --- | --- | --- |
| `Date` | Response | Thời điểm HTTP message được khởi tạo theo đồng hồ của nguồn tạo response, biểu diễn dạng HTTP-date | Dữ liệu DB được cập nhật đúng thời điểm đó hoặc body luôn mới |
| `Age` | Response | Tuổi ước lượng của response tính bằng **giây** khi truyền từ cache; tích lũy theo các hop | Thời gian mạng/TTFB tính bằng milliseconds hoặc có HIT chắc chắn |
| `Expires` | Response | Thời điểm tuyệt đối mà response được coi là hết fresh, **khi áp dụng** theo thứ tự ưu tiên caching rules | Hạn tuyệt đối luôn được ưu tiên hơn `Cache-Control: max-age` |
| `Cache-Control: max-age=N` | Response | Đặt freshness lifetime N giây cho cache áp dụng | Đồng nghĩa file sẽ tồn tại trên disk N giây |
| `Cache-Control: s-maxage=N` | Response | Freshness lifetime riêng cho **shared caches** | TTL của browser/private cache |
| `ETag` | Response | Validator của selected representation cho conditional requests | Freshness lifetime hoặc quyền lưu |
| `Cache-Control: no-cache` | Response | Có thể lưu, **phải validation trước reuse** | Cấm lưu như `no-store` |
| `Cache-Control: no-store` | Response | Ngăn HTTP cache lưu response | Không có logs/application memory hay đảm bảo authorization |

**Ba phép kiểm tra độc lập** trước khi trả một cached response: *được phép lưu?*, *stored representation có matching request?*, *được phép reuse ở tuổi hiện tại?* `Date`/`Age`/`Expires` chủ yếu tham gia phép kiểm tra thứ ba; chúng **không thay** storage eligibility hoặc access control.

### 1.2. Freshness khác thời gian lưu trên disk

```mermaid
flowchart TD
    A["Origin tạo response + Date/Expires/Cache-Control"] --> B{"HTTP cache được phép store?"}
    B -- "Không" --> X["Không có stored response để reuse"]
    B -- "Có" --> C["Giữ body + status + headers + timestamps"]
    C --> R["Request matching mới"]
    R --> D["Tính freshness_lifetime"]
    D --> E["Tính current_age"]
    E --> F{"current_age < freshness_lifetime?"}
    F -- "Có" --> G{"Có yêu cầu validation khác?"}
    G -- "Không" --> H["Có thể reuse fresh response"]
    G -- "Có" --> V["Validate"]
    F -- "Không" --> S["Entry stale"]
    S --> T{"Stale reuse có được cho phép?"}
    T -- "Có" --> U["Có thể serve stale theo điều kiện"]
    T -- "Không" --> V
    V --> N["304/200 mới hoặc lỗi upstream"]
```

Một entry có thể **vẫn còn trên disk nhưng stale**, và một entry fresh có thể bị evict do quota. **`Expires` là deadline của freshness**, không phải lệnh tự xóa mọi bản sao đúng vào giây đó.

## 2. Header `Date`: mốc thời gian của HTTP message

### 2.1. Cú pháp chuẩn

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
```

`Date` mang giá trị **HTTP-date**, thường theo dạng IMF-fixdate (`day-name, DD Mon YYYY HH:MM:SS GMT`). Khi tạo response, origin có nghĩa vụ và ngoại lệ cụ thể theo HTTP semantics; một số server/intermediaries có thể thêm hoặc xử lý `Date` khi thiếu theo quy tắc áp dụng.

Về diễn giải thực tế:

- `Date` là mốc thời gian source phát response/message, không phải thời điểm browser nhận body.
- `Date` không phải timestamp của database row, object creation time, token expiration hay lúc người dùng bấm nút.
- `Date` nên dựa trên đồng hồ đủ chính xác và đồng bộ; đồng hồ lệch sẽ ảnh hưởng age/freshness estimates.
- Một intermediary không được tùy tiện viết lại `Date` để làm response trông trẻ hơn khi chuyển cached content.
- `Date` có thể giống nhau trong nhiều responses nếu server phát trong cùng một giây; không phải unique request ID.

### 2.2. Vì sao `Date` quan trọng với `Expires`?

Giả sử:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Khi không có applicable `s-maxage`/`max-age` ưu tiên hơn, freshness lifetime từ Expires được xác định bằng chênh lệch:

\[
\text{freshness\_lifetime}=\max(0,\ \text{Expires}-\text{Date})
\]

Tại đây là 120 giây. **Không lấy giờ trên máy client trừ trực tiếp Expires rồi bỏ qua `Date`/`Age`**, vì server và cache clocks có thể khác nhau, response có thể đã nằm trong CDN trước đó.

### 2.3. `Date` mới không đồng nghĩa body mới

Một origin có thể tạo response lúc 09:00:00 GMT:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60
Content-Type: application/json

{"inventoryFromReplica":"old"}
```

Body vẫn có thể đến từ Redis/application cache hoặc database replica chậm. `Date` mới chỉ phản ánh HTTP response mới, **không chứng minh dữ liệu nghiệp vụ mới nhất**.

### 2.4. Đồng hồ lệch và `Date` trong tương lai

Nếu origin clock nhanh 5 phút, `Date` có thể ở tương lai so với cache đang nhận. HTTP age calculation dùng `max(0, response_time - date_value)` để tránh **apparent_age âm**. Nhưng chỉ vì apparent age bị chặn ở 0 **không có nghĩa clock skew vô hại**: `Expires`, tuổi được suy ra, correlation logs và monitoring có thể bị ảnh hưởng.

Biện pháp:

1. Đồng bộ clock bằng hạ tầng time synchronization thích hợp.
2. Lưu request/response timestamps bằng clock phù hợp cho duration.
3. Quan sát chênh `Date` với proxy receive time.
4. Không reset `Age` khi chuyển qua cache hop chỉ để “sửa” đồng hồ.
5. Nếu response metadata bất thường, đo ở từng hop trước khi chọn TTL.

## 3. Header `Age`: tuổi ước lượng tích lũy của response

### 3.1. Cú pháp và đơn vị

```http
Age: 75
```

`Age` biểu thị một số nguyên không âm, đơn vị **giây**. Nó giúp receiver ước lượng response đã được tạo/validated cách đây bao lâu khi qua cache. Đây là **thời lượng tuổi**, không phải HTTP-date và không phải latency đo bằng milliseconds.

Ví dụ `Age: 75` nghĩa tuổi được ước tính khoảng 75 giây; không phải browser đã chờ 75 giây để nhận HTTP headers.

### 3.2. Vì sao cache phải truyền tuổi đã tích lũy?

```mermaid
sequenceDiagram
    participant O as Origin
    participant S as CDN shield
    participant E as CDN edge
    participant B as Browser
    O-->>S: 200, Date 09:00, max-age=180
    Note over S: Giữ 40 giây
    S-->>E: Stored response + Age ≈ 40
    Note over E: Giữ 50 giây nữa
    E-->>B: Stored response + Age ≈ 90
    Note over B: Freshness không reset theo lúc vừa nhận
```

Nếu `max-age=180`, khi browser nhận với `Age≈90`, chỉ còn khoảng 90 giây freshness trong ví dụ lý tưởng, **không phải 180 giây mới hoàn toàn**.

### 3.3. `Age` không có hoặc bằng 0 không chứng minh MISS

- Response **không có `Age`**: có thể là origin response, intermediary không phát, hoặc các trường hợp khác; **không đủ dữ kiện khẳng định không có cache hop**.
- Response **`Age: 0`**: response mới hoặc tuổi được làm tròn theo giây; vẫn có thể đã đi qua cache.
- Response **`Age: 120`**: là một quan sát về tuổi; có thể cho thấy intermediary/cache xử lý metadata, nhưng **không đủ để chứng minh chính request này được fresh HIT**.
- `Via`, `Cache-Status` và vendor cache headers/logs có thể giúp xác định hop, nhưng mỗi công cụ có phạm vi và độ tin cậy khác nhau.

### 3.4. Tại sao tuổi ở browser có thể vượt `max-age` dù CDN vẫn trả `200`?

Origin:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

CDN có `s-maxage=300` nên ở tuổi 90 giây vẫn có thể fresh và trả stored body. Browser nhận `Age: 90` nhưng chỉ có private freshness lifetime 60 giây → **stale khi vừa nhận**. Điều này không tự là lỗi CDN: **hai cache types dùng hai lifetime khác nhau**.

### 3.5. Tuổi không được làm mới bởi hop mạng mới

Nếu một proxy nhận response cached ở tuổi 150 giây rồi chuyển ngay, nó không được xem response là 0 giây chỉ vì socket vừa nhận headers. Cache downstream phải tính corrected age dựa trên `Age` đã có, `Date` và những timestamps liên quan.

Trong một chain multi-CDN, **Age tăng theo thời gian và hop**; khi cache revalidate hợp lệ bằng `304`, metadata có thể được cập nhật theo rules, không phải tùy tiện xóa tuổi không điều kiện.

### 3.6. `Age` và `time_starttransfer`

`curl` có thể hiển thị:

```text
Age: 60
time_starttransfer: 0.024
```

`Age=60`: response đã có tuổi khoảng một phút. `time_starttransfer=0.024`: thời gian đo từ đầu request tới byte đầu phản hồi khoảng 24 ms. **Chúng đo hai trục khác nhau.**

## 4. Header `Expires`: deadline tuyệt đối, khi nào còn hiệu lực?

### 4.1. `Expires` là HTTP-date, không phải số giây

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
```

`Expires` cho biết **mốc thời gian tuyệt đối** sau đó response được coi là stale, **nếu không có freshness directive khác được ưu tiên**. Trong ví dụ, khoảng cách giữa Expires và Date là 300 giây.

Đây không phải:

- Một timestamp tự động xóa file khỏi browser disk.
- Giá trị TTL tính bằng số giây (khác `max-age`).
- Quyền được phép lưu, bỏ qua method/status/authorization.
- Một ngày có thể override `Cache-Control: no-store`.
- Cam kết mọi thiết bị đồng hồ đúng hoặc mọi cache có cùng current age.

### 4.2. Tính freshness lifetime từ Expires

Khi `Expires` hợp lệ và không bị `s-maxage`/`max-age` ưu tiên, với Date hợp lệ, dùng:

```text
Date:    Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT

freshness_lifetime = max(0, 09:05:00 - 09:00:00)
                   = 300 giây
```

Ở current age 100 giây, remaining freshness khoảng 200 giây; ở 300 giây, entry stale.

**Không tính đơn giản “Expires – giờ đang hiện ở browser”** rồi coi như chuẩn khi có proxy/CDN, clock skew và `Age`. Điểm so sánh là **tuổi response với lifetime**, không phải sự gần nhau của hai đồng hồ có thể lệch.

### 4.3. Expires đã qua hoặc bằng Date

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

`Expires` trước `Date` ⇒ freshness lifetime hiệu dụng bằng 0. Response có thể được **lưu nhưng stale**, nếu storage eligibility cho phép. Nó không đồng nghĩa `no-store`.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:00:00 GMT
```

Cũng là freshness lifetime 0. Lúc response vừa đến, current age không âm và do đó không còn fresh theo phép so sánh `current_age < freshness_lifetime`.

### 4.4. Expires không hợp lệ

Ví dụ:

```http
Expires: tomorrow at noon
```

Đây **không phải HTTP-date hợp lệ**. Theo caching rules, cache phải xử lý invalid Expires như thời điểm đã qua theo những yêu cầu tương ứng — **không được tự đoán “ngày mai trưa” để lấy TTL**. Khi `Expires` xuất hiện, không tự dùng heuristic freshness để thay thế một giá trị invalid làm response fresh.

Tương tự, `Expires: 0` là giá trị legacy thường gặp để buộc stale nhưng **không phải HTTP-date hợp lệ**. Trong hệ thống hiện đại, ưu tiên `Cache-Control: no-cache`/`no-store`/`max-age=0` tùy ý định, thay vì hy vọng mọi clients hiểu một chuỗi non-date theo cùng cách.

### 4.5. Expires ở rất xa không có nghĩa giữ dữ liệu vô hạn

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Mon, 29 Nov 2027 09:00:00 GMT
```

Một freshness deadline dài chỉ có thể hữu ích cho asset ổn định hoặc URL versioned; cache vẫn có thể evict do quota và policy. Nếu body/URL đổi trong khi browser đang giữ fresh entry, user có thể thấy nội dung cũ đến hết freshness lifetime. Với assets immutable, **đổi URL khi bytes thay đổi** là chiến lược quan trọng.

Các hướng dẫn HTTP khuyến nghị origin không đặt Expires vô lý xa trong tương lai; việc vận hành lâu dài thường dùng explicit `max-age` và URL versioning phù hợp.

### 4.6. Expires vắng mặt có nghĩa “không được cache”?

**Không.** Một response có thể được cache theo method/status và directives khác; freshness có thể đến từ `max-age`/`s-maxage` hoặc **heuristic freshness khi HTTP cho phép**.

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Content-Type: image/svg+xml

<svg xmlns="http://www.w3.org/2000/svg"></svg>
```

Response có thể có freshness 120 giây mà **không cần Expires**. Mặt khác, một `200` không có cả Cache-Control, Expires và Last-Modified không được giả định “mặc định fresh 1 giờ” cho mọi cache.

### 4.7. Expires áp dụng được cho một response không có body?

Một số responses như redirect `301`/`308` có thể có caching semantics và deadline freshness; browser/CDN có thể lưu **redirect response** chứ không phải body JSON. Cache sau đó phục vụ redirect còn fresh để client tạo **request mới tới Location**.

`Expires` trên `404` cũng có thể khiến negative response còn fresh trong một khoảng; tài nguyên vừa được tạo có thể bị che bởi cached 404. Vì vậy deadline cần xét **theo resource lifecycle**, không chỉ assets.

## 5. Thứ tự ưu tiên: `s-maxage`, `max-age`, `Expires`, heuristic

### 5.1. Quy tắc áp dụng freshness lifetime

Với response có thể store và các metadata hợp lệ, cache cần chọn freshness lifetime theo ưu tiên tương ứng:

1. **Shared cache** có response `s-maxage=N` áp dụng ⇒ dùng N giây.
2. Nếu không có bước 1 và có response `max-age=N` áp dụng ⇒ dùng N giây.
3. Nếu không có hai bước trên và có `Expires` hợp lệ ⇒ dùng độ chênh `Expires – Date` (không âm).
4. Nếu không có explicit freshness và response thuộc trường hợp HTTP cho phép heuristic ⇒ tính **heuristic freshness**.
5. Nếu không có căn cứ phù hợp ⇒ không tự suy một khoảng fresh dương.

```mermaid
flowchart TD
    A["Response có thể cache/store?"] --> B{"Là shared cache và có s-maxage áp dụng?"}
    B -- "Có" --> S["freshness_lifetime = s-maxage"]
    B -- "Không" --> M{"Response max-age áp dụng?"}
    M -- "Có" --> X["freshness_lifetime = max-age"]
    M -- "Không" --> E{"Expires field có mặt?"}
    E -- "Có, hợp lệ" --> V["max(0, Expires - Date)"]
    E -- "Có, không hợp lệ" --> Z["Expires là quá khứ / không fresh nhờ Expires"]
    E -- "Không" --> H{"Heuristic freshness được phép?"}
    H -- "Có" --> T["Tính heuristic lifetime"]
    H -- "Không" --> N["Không tự đặt fresh lifetime dương"]
```

**Thứ tự trên xử lý lifetime, không quyết định tất cả.** Response `no-cache` vẫn đòi successful validation trước reuse ngay cả khi tuổi còn nhỏ; `no-store` vẫn cấm storage; `private` giới hạn shared storage; request `Cache-Control` có thể thêm constraints.

### 5.2. Ví dụ cả ba headers xuất hiện

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 11:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=600
Age: 90
```

| Cache tier | Lifetime áp dụng | Current age giả định | Fresh? | Lý do |
| --- | ---: | ---: | --- | --- |
| Browser/private | 60 s | ~90 s | **Stale** | `max-age` ưu tiên Expires |
| CDN/shared | 600 s | ~90 s | **Fresh** | `s-maxage` ưu tiên cả max-age và Expires |

Sai lầm thường gặp: lấy `Expires=11:00` để nói response fresh 2 giờ **ở cả hai cache tiers**, trong khi `Cache-Control` đã xác định lifetime rõ hơn.

### 5.3. `Expires` khi có `max-age`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: max-age=30
```

Response freshness lifetime theo `max-age` là 30 giây, **không phải** 3.600 giây. Expires vẫn là metadata được truyền, nhưng không được ưu tiên khi tính lifetime trong tình huống này.

### 5.4. `s-maxage` khi có authorization

```http
GET /v1/me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, max-age=30, s-maxage=300

{"user":"A"}
```

Đây là **cảnh báo về bảo mật**, không phải một cấu hình gợi ý. Trong HTTP caching, `s-maxage` và `public` có thể liên quan điều kiện shared caching của responses cho requests mang `Authorization`. Nếu body thực sự theo user/tenant, cache-key/authorization sai có thể khiến A bị phát cho B.

**Đừng thêm `s-maxage` để “cứu hit ratio” cho personalized API**. Với dữ liệu riêng, cân nhắc `private` hoặc `no-store` và cơ chế phân quyền đúng; ưu tiên bảo mật hơn lifetime dài.

### 5.5. `private` không phải TTL

```http
Cache-Control: private, max-age=60
```

Browser có thể dùng lifetime 60 giây, còn shared cache không được lưu full private response. `private` quyết định **loại cache được phép store**, không tự cấp freshness lifetime. Nếu chỉ có `private` mà không có `max-age`/`Expires`, cache cần xét những điều kiện khác chứ không suy “private luôn 60 giây”.

### 5.6. `no-cache` khác `no-store` khi Date/Age/Expires có mặt

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, no-cache
ETag: "article-v4"
```

Cache có thể lưu khi đủ điều kiện nhưng **mỗi lần reuse phải validation thành công**; Expires còn hạn không làm mất yêu cầu này.

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: no-store
```

Cache **không được lưu response**; Expires không thể biến response bị cấm thành cacheable.

### 5.7. `must-revalidate` và `proxy-revalidate`

```http
Cache-Control: public, max-age=60, must-revalidate
```

Khi response **stale**, cache bị cấm tái sử dụng nếu chưa successful validation theo quy tắc. `must-revalidate` khác `no-cache`: nó **không buộc validation khi entry còn fresh**.

`proxy-revalidate` có stale-reuse restriction dành cho shared caches. `s-maxage` còn mang shared-cache stale revalidation semantics. Không dùng các directives này để override phương pháp tính tuổi hoặc làm response có dữ liệu riêng trở thành public-safe.

### 5.8. Heuristic freshness và `Last-Modified`

Một response có `Last-Modified` nhưng thiếu explicit lifetime có thể được cache **ước lượng** freshness trong những trường hợp HTTP cho phép, dựa trên tuổi tương đối của resource. Một số implementations dùng tỷ lệ của thời gian từ `Last-Modified` tới `Date` làm heuristic, nhưng **không có một con số bắt buộc áp dụng cho mọi resource/status**.

Ví dụ giả định (chỉ minh họa một heuristic cache có thể chọn):

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sat, 28 Nov 2026 09:00:00 GMT
```

Nếu cache chọn quy tắc heuristic 10% của 24 giờ, nó thu được 2,4 giờ (8.640 giây), nhưng chính sách implement và yêu cầu HTTP có thể khác. **Không viết “HTTP mặc định max-age bằng 10%” như quy tắc phổ quát**.

Khi `Expires` có mặt nhưng không hợp lệ, đừng dùng heuristic để bỏ qua sự hiện diện của Expires.

## 6. Ba công thức: lifetime, current age, remaining freshness

### 6.1. Bài toán tổng quát

Mỗi cache cần biết:

- `freshness_lifetime`: giới hạn tuổi áp dụng tại **cache tier này**.
- `current_age`: tuổi ước lượng hiện tại của response.
- `remaining_freshness`: `freshness_lifetime − current_age`, nếu dương.
- Nếu `current_age < freshness_lifetime`, response **fresh về mặt tuổi**.
- Nếu `current_age >= freshness_lifetime`, response **stale về mặt tuổi**.

```text
freshness_lifetime = chọn theo s-maxage / max-age / Expires / heuristic
current_age        = corrected_initial_age + resident_time
remaining          = freshness_lifetime - current_age

fresh về tuổi   <=> current_age < freshness_lifetime
stale về tuổi   <=> current_age >= freshness_lifetime
```

Giá trị `remaining <= 0` chỉ cho biết đã hết freshness; có thể vẫn giữ stored body và revalidate, hoặc phục vụ stale trong **những trường hợp riêng được phép**. Không suy “hết thời gian ⇒ xóa khỏi disk” hay “origin lỗi ⇒ được serve stale”.

### 6.2. Những yếu tố không nằm trong công thức nhưng vẫn quyết định reuse

Ngay cả khi `fresh` về tuổi, cache phải kiểm tra:

- Method/status có được phép store/reuse không?
- Target URI/query/host/scheme và `Vary` có matching không?
- `Authorization`, `Cookie` hoặc tenant/session context có ảnh hưởng selected representation không?
- Response `no-cache` có bắt buộc validation không?
- Request `Cache-Control: no-cache`, `max-age`, `min-fresh` có constraints gì?
- Có `no-store` hoặc `private` cấm storage ở tier này không?
- Có Range/`206`, redirect hoặc conditional semantics riêng không?

**Freshness là điều kiện cần trong đường fresh HIT, không phải giấy phép vượt qua HTTP caching/security rules.**

## 7. Tính `current_age` chuẩn từ các mốc thời gian

### 7.1. Vì sao không chỉ lấy `now − Date`?

Một response đi qua nhiều intermediaries. Nó có thể đã ở cache upstream, sau đó mất thời gian gửi qua mạng và tiếp tục nằm ở cache downstream. Chỉ lấy `now − Date` có thể bỏ sót thông tin `Age` có từ upstream hoặc bị ảnh hưởng bởi đồng hồ các hosts không đồng bộ.

HTTP caching sử dụng **mốc request/response tại cache** cùng `Date` và `Age` để ước lượng độ tuổi hợp lý hơn.

### 7.2. Năm đầu vào cốt lõi

| Biến | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `request_time` | Thời điểm cache bắt đầu gửi request upstream tương ứng | Mốc thời gian |
| `response_time` | Thời điểm cache nhận response upstream | Mốc thời gian |
| `date_value` | Giá trị parse từ response `Date` | Mốc thời gian HTTP-date |
| `age_value` | Số giây trong response `Age`, hoặc giá trị mặc định thích hợp nếu vắng mặt | Giây |
| `now` | Thời điểm cache đang đánh giá entry | Mốc thời gian |

Các mốc thời gian trên phải được triển khai với chiến lược clocks/timing phù hợp. Trong phần minh họa chúng dùng giây làm đơn vị tính.

### 7.3. Sáu phép tính theo HTTP caching

```text
apparent_age          = max(0, response_time - date_value)
response_delay        = response_time - request_time
corrected_age_value   = age_value + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time         = now - response_time
current_age           = corrected_initial_age + resident_time
```

**Giải thích từng thành phần:**

1. **`apparent_age`** — khoảng chênh giữa lúc response tới cache và `Date`. Nếu `Date` từ tương lai, dùng 0 thay vì tuổi âm.
2. **`response_delay`** — thời gian giữa khi cache gửi request upstream và nhận response; không nên coi response là trẻ hơn chỉ vì đang truyền qua mạng.
3. **`corrected_age_value`** — tuổi đã được upstream khai báo (`Age`) cộng thêm delay để response tới cache này.
4. **`corrected_initial_age`** — chọn giá trị lớn hơn giữa apparent age và corrected age để **không đánh giá response trẻ quá** khi hai nguồn tuổi khác nhau.
5. **`resident_time`** — thời gian response đã nằm trong cache local kể từ lần nhận/validation phù hợp.
6. **`current_age`** — tuổi ước lượng tại thời điểm ra quyết định reuse.

**Đừng nhầm `response_delay` với `time_starttransfer` đo riêng ở một client khác**; thời điểm đo, đường đi và exchange có thể khác. Đây là tính toán tại **cache đang quản lý stored response**.

### 7.4. Ví dụ A: origin phản hồi, không có Age

Giả sử một cache gửi request lúc 09:00:00.100, nhận response lúc 09:00:00.300:

```text
request_time  = 09:00:00.100
response_time = 09:00:00.300
Date          = 09:00:00.000
Age           = absent -> 0
now           = 09:00:30.300
max-age       = 60
```

Tính:

```text
apparent_age          = max(0, 0.300)       = 0.300 s
response_delay        = 0.300 - 0.100       = 0.200 s
corrected_age_value   = 0 + 0.200           = 0.200 s
corrected_initial_age = max(0.300, 0.200)  = 0.300 s
resident_time         = 30.000 s
current_age           = 0.300 + 30.000     = 30.300 s
remaining             = 60.000 - 30.300    = 29.700 s
```

Entry **fresh về tuổi** tại `now`, nếu các điều kiện khác cho reuse đều hợp lệ.

### 7.5. Ví dụ B: CDN upstream đã báo `Age: 50`

```text
request_time  = 09:01:00.000
response_time = 09:01:00.250
Date          = 09:00:00.000
Age           = 50 s
now           = 09:01:20.250
max-age       = 120 s
```

Tính:

```text
apparent_age          = max(0, 60.250)       = 60.250 s
response_delay        = 0.250 s
corrected_age_value   = 50 + 0.250          = 50.250 s
corrected_initial_age = max(60.250, 50.250) = 60.250 s
resident_time         = 20.000 s
current_age           = 80.250 s
remaining             = 120 - 80.250       = 39.750 s
```

Ở đây `Date`/local timing báo response đã ~60.25 giây, **lớn hơn** upstream `Age+delay` (~50.25 giây). Công thức chọn số lớn hơn để tránh coi response quá trẻ.

### 7.6. Ví dụ C: `Age` lớn hơn khoảng cách tới Date

```text
request_time  = 09:01:00.000
response_time = 09:01:00.400
Date          = 09:00:30.000
Age           = 90 s
now           = 09:01:10.400
max-age       = 120 s
```

Tính:

```text
apparent_age          = 30.400 s
response_delay        = 0.400 s
corrected_age_value   = 90 + 0.400 = 90.400 s
corrected_initial_age = 90.400 s
resident_time         = 10.000 s
current_age           = 100.400 s
remaining             = 19.600 s
```

Ở đây `Age` là nguồn lớn hơn; không được bỏ qua `Age` chỉ vì `Date` “mới hơn”.

### 7.7. Ví dụ D: `Date` nằm trong tương lai

Giả sử origin clock nhanh và response tới cache lúc 09:00:00.200, còn `Date` nói 09:05:00:

```text
request_time  = 09:00:00.000
response_time = 09:00:00.200
Date          = 09:05:00.000  (future relative to cache clock)
Age           = 0
now           = 09:00:10.200
max-age       = 60
```

```text
apparent_age          = max(0, negative) = 0 s
response_delay        = 0.200 s
corrected_age_value   = 0.200 s
corrected_initial_age = 0.200 s
resident_time         = 10.000 s
current_age           = 10.200 s
```

**Đây không phải lý do bỏ qua clock synchronization.** Nếu `Expires` và `Date` cùng từ origin lệch clock, phép chênh của chúng có thể vẫn nhất quán, nhưng logs, request timing và cache age estimates cần được kiểm tra.

### 7.8. Sai lầm cộng `Age` và `now − Date`

Một cách tính sai:

```text
current_age = Age + (now - Date)
```

Công thức này có thể **đếm trùng tuổi**: Age vốn đã bao gồm một phần thời gian từ khi response được tạo/validated. Quy tắc đúng dùng `max(apparent_age, corrected_age_value) + resident_time`, không cộng hai nguồn tuổi một cách tùy tiện.

Tương tự, không cộng `Age=60` vào `Expires−Date=120` để nói lifetime 180 giây. **Age là tuổi đã trải qua; lifetime là giới hạn cho phép.**

### 7.9. Ranh giới dấu bằng

Nếu `freshness_lifetime=60` và `current_age=59.9`, response **fresh về tuổi**. Nếu `current_age=60.0`, nó **stale** vì điều kiện fresh đòi `current_age < freshness_lifetime`.

**Đừng dùng `<=`** để cho phép extra seconds khi đã chạm deadline. Trên hệ thống thực, timestamps, round-off, độ phân giải giây và corrected age cần được xử lý nhất quán.

## 8. Các bài toán kết hợp `Date`, `Age` và `Expires`

### 8.1. Bài 1: response chỉ có `Expires`

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 40
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Giả sử corrected age lúc nhận ~40 giây, cache đã giữ thêm 25 giây:

```text
freshness_lifetime = 120 s
current_age        ≈ 40 + 25 = 65 s
remaining          ≈ 55 s
→ Fresh nếu được phép store/reuse và không bị buộc validation.
```

### 8.2. Bài 2: Expires đã qua

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

`Expires−Date=-60` ⇒ lifetime 0. Stored response có thể tồn tại nhưng stale ngay. `Expires` đã qua **không tự là `no-store`**; cache có thể revalidate nếu đủ điều kiện.

### 8.3. Bài 3: Expires dài hơn max-age

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 30
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

Freshness lifetime = **60 giây**, không phải 3.600 giây. Ở age ~30, còn khoảng 30 giây (trước residence time và delay), không phải gần một giờ.

### 8.4. Bài 4: s-maxage dài hơn max-age

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Expires: Sun, 29 Nov 2026 09:10:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
```

| Cache tier | Lifetime | Current age giả định | Kết luận |
| --- | ---: | ---: | --- |
| Browser/private | 60 s | ~90 s | Stale |
| CDN/shared | 300 s | ~90 s | Có thể fresh |
| Một CDN khác sau thêm 250 s | 300 s | ~340 s | Stale; cần xét validation/reuse rules |

**`s-maxage` có shared-cache revalidation restriction khi stale**, không được serve stale tùy ý chỉ vì một tầng khác có lifetime ngắn hơn.

### 8.5. Bài 5: `no-cache` với Expires ở tương lai

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, no-cache
ETag: "article-v10"
```

Dù metadata Expires cho lifetime một giờ, **response `no-cache` vẫn phải được validation trước khi reuse**, kể cả nếu tuổi chưa tới một giờ.

### 8.6. Bài 6: `no-store` với Age = 0

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 0
Cache-Control: no-store
```

Dù tuổi rất nhỏ, HTTP cache không được lưu response. **Fresh về tuổi không tạo storage permission**.

### 8.7. Bài 7: `must-revalidate` khi upstream lỗi

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v7"
```

Ở current age 90 giây, response stale. Nếu origin unreachable, cache không được serve stale body chưa validated. Nó cần error response phù hợp (thường `504` trong trường hợp không liên lạc upstream), thay vì tự phát lại `200` cached body.

### 8.8. Bài 8: `Age: 0` từ CDN không chứng minh origin MISS

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 0
Cache-Control: public, max-age=300
```

Response có thể vừa được CDN store, hoặc Age bị làm tròn xuống theo giây. Muốn biết HIT/MISS cần `Cache-Status`/vendor logs, origin correlation và cache tier metadata.

### 8.9. Bài 9: tính tuổi của cached redirect

```http
HTTP/1.1 308 Permanent Redirect
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:10:00 GMT
Location: https://new.example.com/v2
```

Nếu redirect được phép cache và chưa bị ràng buộc khác, lifetime từ Expires là 10 phút. Khi client follow `Location`, đó là **một request mới** tới URL đích với cache key/lifetime riêng. Cached redirect quá lâu có thể gây migration lỗi sau rollback.

### 8.10. Bài 10: error/negative caching

```http
HTTP/1.1 404 Not Found
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Content-Type: application/problem+json

{"title":"Not found"}
```

Nếu response cacheable, browser/CDN có thể giữ `404` fresh trong window; tài nguyên vừa xuất hiện tại origin có thể chưa hiện cho client. `Date`/`Age` chỉ giúp tính freshness; **business workflow** quyết định TTL có hợp lý không.

### 8.11. Bài 11: server gửi `Expires` không hợp lệ

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: next Monday
```

Không được coi `next Monday` là HTTP-date hợp lệ rồi tự tính 8 ngày. Cache phải coi Expires invalid tương đương past, không tự dùng heuristic để sửa. Cần fix response generation.

### 8.12. Bài 12: `Date` mới nhưng representation cũ

Origin trả `Date` hiện tại và `max-age=60`, nhưng lấy body từ Redis cache chưa invalidated. HTTP response có thể fresh về tuổi dù **data cũ về nghiệp vụ**.

Giải pháp nằm ở Redis/app/cache invalidation, replica consistency và data contract; không thể sửa chỉ bằng tính `Age` hoặc giảm `Expires`.

## 9. Revalidation và `304`: tuổi response thay đổi như thế nào?

### 9.1. Stored representation và validator

Một response được lưu:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-v4"
Content-Type: application/json

{"id":42,"version":4}
```

Sau khi entry stale, cache có thể gửi:

```http
GET /products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-v4"
```

Nếu representation không thay đổi, upstream có thể trả:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "product-v4"
Cache-Control: public, max-age=60, must-revalidate
```

`304` **không có response content**. Cache phải match đúng stored response và áp metadata update theo HTTP rules, rồi tính lại freshness/age tương ứng. Body v4 được giữ để dùng nếu validation hợp lệ; không cần tải lại JSON đầy đủ.

### 9.2. Đừng tự coi `304` là một body mới

```mermaid
sequenceDiagram
    participant B as Browser chưa có local body
    participant E as CDN giữ stale product v4
    participant O as Origin
    B->>E: GET /products/42
    E->>O: If-None-Match: "product-v4"
    O-->>E: 304, Date mới, ETag v4, không body
    E->>E: Update metadata của đúng stored entry
    E-->>B: 200 + stored JSON body v4
```

Origin log có `304`, browser có thể nhìn thấy `200`. Đây là **hai exchanges khác nhau**, không mâu thuẫn. Nếu browser cũng có stored body hợp lệ, browser có thể nhận `304` và dùng local body.

### 9.3. Vì sao sau `304` không nhất thiết tính TTL từ “bây giờ” một cách máy móc?

Validation metadata từ 304 được **kết hợp với stored response theo quy tắc**; cache cần tính tuổi response cập nhật dựa trên các metadata và timing mới áp dụng. Không có lệnh chung “set Age=0 và cộng max-age từ thời điểm nhận 304” cho mọi tình huống.

Ví dụ `304` có `Date` mới và Age hợp lệ có thể làm cached representation coi như được xác nhận lại, nhưng request/response delays, cache hop và corrected age vẫn quan trọng. Đừng viết Java code:

```java
// SAI: mô hình rút gọn thiếu nhiều điều kiện HTTP
boolean fresh = System.currentTimeMillis() <
        last304Millis + maxAgeSeconds * 1000;
```

rồi coi đó là HTTP cache chuẩn. Để chạy production cần đúng metadata merge/current-age algorithm.

### 9.4. `200` mới có thể thay chính sách

Nếu origin đổi body và gửi:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:02:00 GMT
Cache-Control: no-store
ETag: "product-v5"
Content-Type: application/json

{"id":42,"version":5}
```

Response mới là một representation khác và **không được lưu** theo `no-store`. Cache phải đánh giá policy của response mới, không kế thừa TTL v4 để tiếp tục reuse v5.

### 9.5. `304` với request mà cache không có body

Nếu client tự gửi `If-None-Match` qua curl và nhận 304, nó **không tự có body v4** từ một HTTP response cache. Conditional request là một tính năng protocol; stored representation phải thực sự tồn tại và matching để cache dùng lại.

Ví dụ:

```bash
curl -i -H 'If-None-Match: "product-v4"' \
  https://example.com/products/42
```

Endpoint minh họa không được bảo đảm tồn tại. Nếu chỉ có 304 headers, **đừng parse JSON body trên 304**.

### 9.6. `Last-Modified` và `If-Modified-Since`

Một response có thể có validator thời gian:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: public, max-age=60
```

Cache gửi:

```http
GET /articles/42 HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT
```

Nếu unchanged theo conditional semantics, origin có thể trả `304`. `Last-Modified` thường có độ phân giải giây, có thể kém chính xác với thay đổi rất nhanh. Nếu request mang cả `If-None-Match` lẫn `If-Modified-Since`, origin phải tuân **precondition precedence**, không xử lý OR tùy tiện.

### 9.7. Strong/weak ETag và content coding

- `ETag: "v4"` là strong validator.
- `ETag: W/"v4"` là weak validator.
- Với conditional GET, `If-None-Match` dùng weak comparison theo rules.
- Với Range/`206`/`If-Range`, cần những quy tắc strong validators và byte representations phù hợp.
- `Vary: Accept-Encoding` giúp cache phân biệt gzip, br, identity representations khi cần.
- HTTP/2 HPACK và HTTP/3 QPACK nén **header blocks**, không thay content coding hoặc nghĩa `ETag`.

### 9.8. Không có validator thì sao?

Cache có một stored entry stale nhưng response không có ETag/Last-Modified. Để lấy dữ liệu mới hợp lệ, cache có thể phải gửi GET bình thường, nhận `200` và full body; nó **không được tự chế một 304** chỉ vì URI giống.

Validation thiếu hiệu quả không có nghĩa response không cacheable. Đó là chi phí vận hành cần cân nhắc khi chọn TTL/validator strategy.

## 10. Request directives làm thay đổi điều kiện reuse

Response freshness không phải yếu tố duy nhất: **client có thể đưa thêm ràng buộc trong request**. Các headers dưới đây là request directives, không tự động viết lại response `Cache-Control` của origin.

### 10.1. Request `max-age=N`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=30
```

Client không muốn dùng stored response có tuổi lớn hơn giới hạn phù hợp của request. Response `max-age=300` không tự cho phép cache bỏ qua request `max-age=30`.

**Chú ý:** Request `max-age` và response `max-age` có **ý nghĩa khác chiều**: request giới hạn tuổi mà client chấp nhận, response đặt freshness lifetime của resource.

### 10.2. Request `no-cache`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
```

Cache không được reuse stored response cho request này **trước successful validation**, dù current age còn nhỏ hơn freshness lifetime. Đây không phải lệnh purge cache và không tự bắt origin phát response `no-cache`.

### 10.3. Request `min-fresh`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30
```

Client muốn stored response còn **ít nhất 30 giây freshness**. Nếu lifetime 120 giây, current age 100 giây, remaining chỉ 20 giây → không thỏa `min-fresh=30`, dù response chưa stale theo origin policy.

### 10.4. Request `max-stale`

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=60
```

Client có thể chấp nhận response stale tối đa 60 giây **nếu HTTP rules và response constraints cho phép**. Request này không override response `must-revalidate` hoặc `no-cache` bắt validation.

Không tự suy rằng client chấp nhận stale thì user được nhìn thấy dữ liệu thuộc người khác. Storage/authorization/`Vary` vẫn phải đúng.

### 10.5. Request `only-if-cached`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached
```

Client muốn cache không gọi upstream. Nếu không có cached representation **hợp lệ để đáp**, cache xử lý directive này có thể trả `504 Gateway Timeout`. `only-if-cached` không tự biến stale entry với `must-revalidate` thành reusable.

### 10.6. Request `no-store`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store
```

Yêu cầu cache không lưu request/response của exchange hiện tại theo semantics; **không phải lệnh xóa các entries đã tồn tại**. Nó cũng **không tự buộc** origin thay `Expires`/`Date`/`Age` hoặc response policy.

### 10.7. Bảng kết hợp phản ứng

| Response state | Request directive | Cache có thể xử lý |
| --- | --- | --- |
| Fresh, matching, không ràng buộc khác | Không có | Có thể reuse |
| Fresh, matching | `no-cache` | Revalidate trước reuse |
| Fresh còn 20 s | `min-fresh=30` | Không đáp từ entry hiện tại như fresh đáp ứng min-fresh |
| Fresh age 90 s, response lifetime 300 s | Request `max-age=60` | Không coi entry 90 s là thỏa request limit |
| Stale 20 s, không prohibition | `max-stale=30` | Có thể serve stale theo rules |
| Stale 20 s, `must-revalidate` | `max-stale=30` | Không serve stale trước validation |
| Stale, upstream unreachable | `only-if-cached` | Không gọi upstream; nếu không thể đáp hợp lệ, lỗi |
| Response `no-store` | Bất kỳ request | Không có stored entry hợp lệ từ response ấy |

### 10.8. Browser Reload/Hard Reload

Browser có thể gửi `Cache-Control: no-cache` hoặc các conditional headers khi người dùng reload, tùy browser/version/reload mode và cache state. Vì vậy thấy GET qua mạng dù response còn `max-age` **không nhất thiết do browser vi phạm**; cần đọc **request headers thực** và DevTools mode.

Khi quan sát natural caching, bảo đảm tùy chọn DevTools **Disable cache** không bật.

## 11. Các tầng cache, bảo mật và content negotiation

### 11.1. Browser private cache, CDN shared cache

```mermaid
flowchart LR
    U1["Browser A - private HTTP cache"] --> E["CDN edge - shared cache"]
    U2["Browser B - private HTTP cache"] --> E
    E --> S["CDN shield - shared cache"]
    S --> O["Origin"]
    O --> D[("App data")]
```

Một GET có thể đi qua ba tiers: private browser cache, CDN edge và CDN shield. Mỗi tier cần tính **current age của entry đang giữ** và **applicable freshness lifetime**; không nhất thiết có cùng policy nếu response chứa `max-age` và `s-maxage`.

### 11.2. `public`/`private` và `Authorization` quan trọng hơn TTL

```http
GET /me HTTP/1.1
Host: api.example.com
Authorization: Bearer demo-a

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=600
Date: Sun, 29 Nov 2026 09:00:00 GMT

{"user":"A"}
```

Đây là **cấu hình nguy hiểm** nếu body theo user nhưng shared cache lưu theo URL chung. `Date`/`Age`/`Expires` có tính chính xác đến đâu cũng **không tránh cross-user cache leak** khi storage scope/authorization sai.

Cần phân biệt:

- Unqualified `private`: shared cache không được lưu full private response; browser/private cache có thể lưu khi đủ điều kiện.
- `no-store`: HTTP caches không được lưu response.
- `public`/`s-maxage` có thể liên quan exceptions cho shared caching của responses với request `Authorization`; không bảo đảm body an toàn để dùng chung.
- `Cookie`/`Set-Cookie` không tạo một lệnh cấm HTTP caching phổ quát tự động; phải có response policy và vendor security config đúng.
- `Vary: Authorization`/`Vary: Cookie` chỉ là secondary matching, **không phải authorization engine**.

Đối với profile, orders, financial balance, login/session, thiết kế `private`/`no-store` theo độ nhạy thay vì cố tối ưu CDN HIT.

### 11.3. `Vary` chọn đúng language/encoding

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
Accept-Encoding: gzip

HTTP/1.1 200 OK
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=120
ETag: "catalog-vi-gzip-v5"
```

Một request `Accept-Language: en` hoặc không hỗ trợ gzip cần selected representation phù hợp. **Dù còn fresh theo Age/Date/Expires, body sai variant không được reuse cho request khác**.

### 11.4. Query strings và authority là một phần cache identity

Hai URLs:

```text
https://api.example.com/catalog?page=1
https://api.example.com/catalog?page=2
```

thường không được gộp stored response nếu query ảnh hưởng content. Cache key tùy chỉnh chỉ được bỏ những params **chắc chắn không ảnh hưởng representation/authorization**. Signed URLs và tenant routing là trường hợp rủi ro cao.

### 11.5. HTTP/1.1, HTTP/2, HTTP/3 không thay freshness semantics

HTTP/1.1 sử dụng message framing/connection reuse; HTTP/2 multiplex streams qua TCP/TLS; HTTP/3 dùng QUIC. **`Date`, `Age`, `Expires` và Cache-Control có cùng nghĩa ở HTTP layer**, dù header compression và connection setup khác.

Một response từ QUIC có TTFB thấp không chứng minh cache fresh HIT, và một HTTP/1.1 keep-alive connection không cho phép reuse stale body trái policy.

### 11.6. Origin 200 mới nhưng data vẫn cũ

Ngay cả khi HTTP cache MISS, origin có thể trả dữ liệu cũ từ Redis/DB replica. `Date` mới không sửa dữ liệu nghiệp vụ stale. Cần quan sát application caches, versioning, write/read consistency và invalidation ở origin.

### 11.7. CORS không thay access control

Nếu `Access-Control-Allow-Origin` phụ thuộc request `Origin`, response cacheable thường cần cân nhắc `Vary: Origin`. CORS quyết định browser origin nào được phép đọc response trong một số bối cảnh, **không phải authorization theo user**. Dữ liệu cá nhân không trở nên public-safe vì CORS headers và Age được xử lý đúng.

## 12. Quan sát và chẩn đoán `Date`, `Age`, `Expires`

### 12.1. Thu thập dữ liệu đúng thứ tự

Để biết một response fresh hay stale tại **một cache hop cụ thể**, thu thập:

1. Method và target URI, bao gồm scheme, authority, path, query.
2. Request headers quan trọng: `Cache-Control`, `If-None-Match`, `Accept-Encoding`, `Accept-Language`, credentials context.
3. Response status, `Date`, `Age`, `Expires` và `Cache-Control`.
4. `ETag`, `Last-Modified`, `Vary` và selected representation.
5. Request/response timestamps tại chính cache hop (nếu có).
6. `Cache-Status` hoặc vendor headers/logs phân biệt fresh HIT, MISS, revalidation, stale serve.
7. Origin logs để xác nhận có request upstream thật không.
8. Body/content source để phát hiện application data stale dù HTTP response mới.

**Đừng chỉ nhìn `Date` và thời điểm hiện tại của máy rồi tuyên bố CDN sai TTL**. Đồng hồ, `Age`, multi-tier cache và request directives có thể làm kết luận thay đổi.

### 12.2. `Cache-Status` và vendor-specific fields

Một số caches phát `Cache-Status` để diễn đạt việc lưu/forward và các metadata liên quan, trong khi vendors có `X-Cache`, `CF-Cache-Status` hoặc tên khác. Không có một trường chẩn đoán nào **mọi CDN/browsers đều phát theo cùng nghĩa**.

`Age` có thể là manh mối về stored response, nhưng **không có `Age` không chứng minh cache MISS**, và `Age: 0` không tự chứng minh origin fetch. Cần correlation logs theo cache tier.

### 12.3. Đo latency khác đo age

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `Age: 75` | Giây | Tuổi response ước lượng |
| `Cache-Control: max-age=120` | Giây | Freshness lifetime ở cache áp dụng |
| `Expires` | HTTP-date tuyệt đối | Mốc tính lifetime khi áp dụng |
| `Date` | HTTP-date tuyệt đối | Mốc thời gian của message |
| `curl time_starttransfer` | Giây | Thời gian từ đầu request tới byte đầu |
| `curl time_total` | Giây | Tổng thời gian request |
| Origin DB query duration | ms/s | Chi phí nghiệp vụ của origin |
| CDN hit ratio | % requests | Tỷ lệ requests được đáp theo phân loại hit cụ thể |

Không được lấy `Age=90` trừ cho `TTFB=0.2` để suy cache còn mới, vì hai metrics đo những đại lượng khác nhau.

### 12.4. Bảng chẩn đoán nhanh

| Triệu chứng | Giả thuyết | Bước xác minh |
| --- | --- | --- |
| Browser stale ngay khi nhận `200` từ CDN | `Age` lớn hơn private `max-age`; CDN có `s-maxage` dài hơn | So lifetime ở hai tiers |
| `Expires` còn xa nhưng response stale | `max-age`/`s-maxage` được ưu tiên | Đọc Cache-Control |
| `Age` nhảy rất lớn | Upstream already cached, origin clock, multi-hop, revalidation metadata | Timelines và Age ở từng hop |
| `Age: 0` nhưng vẫn CDN HIT | Entry mới/rounding | CDN Cache-Status/log |
| Date nằm ở tương lai | Origin/cache clock skew | So clocks/timing |
| Date mới nhưng body cũ | Redis/app cache/DB replica stale | Origin direct, data source |
| Expires không parse được | Server phát HTTP-date sai | Fix response generation |
| Browser luôn GET dù Expires future | Request `no-cache`, response `no-cache`, Vary mismatch hoặc DevTools Disable cache | Đọc request/response headers |
| `304` rồi TTL vẫn bất thường | Metadata merge/current age sai, validators sai | 304 headers + cache logs |
| CDN MISS dù public max-age dài | `Authorization`, `Set-Cookie` vendor policy, cache key, size/quota | Store eligibility |
| Shared cache phục vụ profile user khác | Scope/identity/cache key sai | **Bảo mật: bypass/purge và điều tra** |
| Cached 404 kéo dài | Negative caching TTL/Expires quá dài | 404 policy, Age, origin truth |
| Cached redirect sai đích | 301/308 freshness/invalidation | Location, Date/Age, purge |

### 12.5. Rủi ro đồng hồ và time zones

`Date`/`Expires` HTTP-date dùng GMT; khi trình bày UI địa phương, **không tự đổi văn bản header rồi tính theo máy**. Hãy parse thành timestamp timezone-aware rồi so sánh theo UTC/epoch hoặc thư viện thời gian thích hợp.

- Dùng `Instant` và `DateTimeFormatter.RFC_1123_DATE_TIME` ở Java.
- Không dùng `LocalDateTime` không timezone để tính RFC HTTP-date.
- Đồng bộ clock giữa origin, reverse proxies, CDN analytics và observability.
- Phân biệt **wall-clock timestamps** và **monotonic elapsed duration** để tránh điều chỉnh đồng hồ làm thời lượng âm.

### 12.6. Khi `Age` lớn hơn `Expires−Date`

```text
Date    09:00:00
Expires 09:02:00
Age     150
```

Lifetime từ Expires là 120 giây, nhưng current age ít nhất khoảng 150 giây (còn cộng timing/residence): entry **stale**. Nếu origin revalidation thành công có thể được reuse tiếp theo metadata mới; nếu không, chỉ các stale allowances phù hợp mới có thể cho phục vụ.

### 12.7. Nếu server đổi `Expires` trên cùng URL

Origin có thể cập nhật policy ở response mới, nhưng một browser/CDN đang giữ **stored response cũ** vẫn có metadata cũ cho tới khi có exchange/validation/purge phù hợp. Đổi code để phát Expires mới **không xóa từ xa** mọi fresh entries đã lưu trước đó.

Khi thay policy từ public long TTL sang private/no-store vì dữ liệu nhạy cảm, cần **bypass/purge ngay theo incident procedure**, không chỉ chờ browser/CDN tự học header mới.

## 13. Thực hành với `curl` và Browser DevTools

### 13.1. Đọc headers GET

**Linux/macOS:**

```bash
# GET cả response headers và body.
curl -i https://example.com/

# HEAD thật, không phải GET giấu body.
curl -I https://example.com/

# Chỉ hiện headers qua -D, bỏ body cho dễ đọc.
curl -sS -D - -o /dev/null https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -D - -o NUL "https://example.com/"
```

`example.com` chỉ là domain minh họa, không cam kết phát `Expires`/`Age` cụ thể. Để test có đầu ra dự đoán được, dùng Java lab ở mục tiếp theo hoặc endpoint staging do bạn được phép quản trị.

### 13.2. Đo version, TTFB và total time

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

Windows:

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

Lệnh đo **timing của một exchange**, không đo `current_age` của stored response. Đọc response `Date`, `Age`, `Cache-Control`, `Expires` riêng để tính freshness.

### 13.3. Gửi request no-cache

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

Request directive buộc validation trước reuse một stored response đáp request ấy. Nó **không** bắt origin phát response `Cache-Control: no-cache` hay tự purge CDN. Response vẫn có thể mang `max-age=600`; đó là **hướng response**, không cùng vai trò.

### 13.4. Gửi request max-age=0, min-fresh và max-stale

```bash
curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: min-fresh=30' \
  https://example.com/

curl -i -H 'Cache-Control: max-stale=60' \
  https://example.com/
```

Đây là những yêu cầu của client về tuổi/freshness có thể chấp nhận; không đặt TTL của response do origin phát. `max-stale` không override restrictions của response như `must-revalidate`.

### 13.5. Gửi ETag thủ công

Nếu endpoint thực sự trả validator, bạn có thể kiểm tra:

```bash
curl -i -H 'If-None-Match: "demo-v1"' \
  https://example.com/catalog
```

Endpoint minh họa có thể không tồn tại; chỉ dùng ETag thật của tài nguyên thử nghiệm. **curl không tự giữ một persistent HTTP response cache giữa các lần chạy độc lập**, nên nhận `304` không có body không chứng minh cache HIT hay đã có JSON để dùng lại.

### 13.6. Browser DevTools

1. Chọn một public resource có `Cache-Control: max-age=...` hoặc `Expires` cụ thể.
2. Mở DevTools → Network và **tắt Disable cache** nếu muốn quan sát natural caching.
3. Tải lần đầu, ghi `Date`, `Expires`, `Cache-Control`, `Age` và `ETag`.
4. Tải lại trong freshness window bằng một lượt truy cập phù hợp; kiểm tra “from memory cache/disk cache” hay network request.
5. Sau khi entry stale, kiểm tra conditional `If-None-Match`/`If-Modified-Since` và status `304`/`200`.
6. Nếu có CDN, ghi cache tier diagnostics và origin logs để tách browser HIT khỏi CDN HIT.
7. Thử `Accept-Language`/`Accept-Encoding` khác nhau để kiểm tra `Vary`.
8. Thử normal reload và hard reload, đọc **request Cache-Control**; browser behavior có thể khác theo phiên bản/mode.
9. Đối chiếu clock/time zone, đặc biệt nếu Date/Expires chênh bất thường.

**Bfcache, service worker Cache API và SPA state không đồng nhất với HTTP response cache tự động.** Nếu thấy UI cũ sau logout hoặc Back/Forward, kiểm tra tầng lưu đúng thay vì chỉ nhìn HTTP `Age`.

### 13.7. Vì sao `curl -I` chưa đủ?

`curl -I` gửi một **HEAD request**. Server/CDN có thể xử lý HEAD khác GET; HEAD không mang GET body và có thể tương tác cập nhật metadata của stored GET trong một số điều kiện. **Không dùng một HEAD response làm chứng cứ duy nhất rằng GET đã HIT/miss**.

### 13.8. Cách lập worksheet bằng tay

Cho mỗi GET, ghi:

| Field | Giá trị ví dụ | Cách dùng |
| --- | --- | --- |
| Target URI | `/catalog?lang=vi` | Cache primary key/context |
| Request Cache-Control | `no-cache` hoặc absent | Có buộc validation không |
| Date | `09:00:00 GMT` | Message time |
| Age | `90` | Upstream age, giây |
| Expires | `09:02:00 GMT` | Lifetime nguồn khi áp dụng |
| Response Cache-Control | `max-age=60, s-maxage=300` | Lifetime ưu tiên theo tier |
| request_time | `09:01:29.800` | Tính response_delay |
| response_time | `09:01:30.000` | Tính apparent_age |
| now | `09:01:40.000` | Tính resident_time |
| Vary | `Accept-Language` | Variant selection |
| ETag | `"catalog-vi-v1"` | Conditional validation |
| Cache tier | Browser/CDN edge/shield | Chọn private/shared lifetime |

Với ví dụ trên:

```text
response_delay        = 0.2 s
apparent_age          = 90.0 s
corrected_age_value   = 90.2 s
corrected_initial_age = 90.2 s
resident_time         = 10.0 s
current_age           = 100.2 s
browser lifetime      = 60 s   → stale
shared lifetime       = 300 s  → fresh về tuổi
```

Vì request `no-cache` trong worksheet, **ngay cả shared entry còn fresh về tuổi cũng phải validation trước reuse cho request này**.

## 14. Java HttpServer lab: phát `Date`, `Expires` và các TTL cạnh tranh

Lab dùng **JDK 11+**, `com.sun.net.httpserver.HttpServer` trên `127.0.0.1:8099`. Mục tiêu: tạo những HTTP responses có metadata khác nhau để học cách **chọn freshness lifetime** và kiểm tra conditional requests.

**Quan trọng:** Đây là **origin HTTP server**, **không phải HTTP cache**, nên lab **không tự tạo `Age` như CDN** và không lưu/reuse responses theo Cache-Control. `Age` thường xuất hiện từ một caching intermediary. Muốn quan sát Age thật từ cache, cần một HTTP caching proxy staging có quyền quản trị và tuân semantics.

### 14.1. Các routes minh họa

| Route | Response headers chính | Điều muốn học |
| --- | --- | --- |
| `GET /expires` | `Date`, `Expires=Date+90s`, `Cache-Control: public` | Freshness lifetime từ Expires |
| `GET /max-age` | `max-age=30`, `Expires=Date+3600s` | max-age ưu tiên Expires |
| `GET /shared` | `max-age=30, s-maxage=180`, `Expires=Date+3600s`, `Vary: Accept-Language` | Browser/CDN khác lifetime và variant |
| `GET /validate` | `no-cache`, ETag, Expires ở tương lai | Revalidate trước reuse dù Expires còn hạn |
| `GET /expired` | `Expires=Date−60s`, `Cache-Control: public` | Không có fresh lifetime dương từ Expires |
| `GET /no-store` | `Cache-Control: no-store` | Không được lưu dù JSON không đổi |
| `POST /control/version-up` | `no-store` | Đổi ETag/body của các routes demo |

**Cảnh báo:** Control endpoint không có production authentication. Chỉ bind loopback, không dùng Internet/public deployment, không dùng token hoặc dữ liệu người dùng thật.

### 14.2. Tạo `DateAgeExpiresLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class DateAgeExpiresLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger REQUEST_COUNT =
            new AtomicInteger();

    private static final DateTimeFormatter HTTP_DATE =
            DateTimeFormatter.RFC_1123_DATE_TIME
                    .withZone(ZoneOffset.UTC);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8099), 0);
        server.createContext("/", DateAgeExpiresLab::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8099");
    }

    private static void handle(HttpExchange x) throws IOException {
        int count = REQUEST_COUNT.incrementAndGet();
        Instant now = Instant.now()
                .truncatedTo(ChronoUnit.SECONDS);

        x.getResponseHeaders().set(
                "Date", HTTP_DATE.format(now));
        x.getResponseHeaders().set(
                "X-Lab-Origin-Count", Integer.toString(count));

        try {
            String path = x.getRequestURI().getPath();

            if ("/control/version-up".equals(path)) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");

                if (!"POST".equals(x.getRequestMethod())) {
                    x.getResponseHeaders().set("Allow", "POST");
                    sendJson(x, 405, "{\"error\":\"post_required\"}");
                    return;
                }

                int next = VERSION.incrementAndGet();
                sendJson(x, 200,
                        "{\"new_version\":" + next + "}");
                return;
            }

            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_required\"}");
                return;
            }

            String policy;
            long expiresOffset = 0;
            boolean hasExpires = true;

            switch (path) {
                case "/expires":
                    policy = "public";
                    expiresOffset = 90;
                    break;

                case "/max-age":
                    policy = "public, max-age=30";
                    expiresOffset = 3600;
                    break;

                case "/shared":
                    policy = "public, max-age=30, s-maxage=180";
                    expiresOffset = 3600;
                    break;

                case "/validate":
                    policy = "public, no-cache";
                    expiresOffset = 300;
                    break;

                case "/expired":
                    policy = "public";
                    expiresOffset = -60;
                    break;

                case "/no-store":
                    policy = "no-store";
                    hasExpires = false;
                    break;

                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"unknown_route\"}");
                    return;
            }

            x.getResponseHeaders().set("Cache-Control", policy);
            if (hasExpires) {
                x.getResponseHeaders().set(
                        "Expires",
                        HTTP_DATE.format(now.plusSeconds(expiresOffset)));
            }

            if ("/no-store".equals(path)) {
                sendJson(x, 200, "{\"demo\":\"do_not_store\"}");
                return;
            }

            String language = "en";
            if ("/shared".equals(path)) {
                String requestedLanguage = x.getRequestHeaders()
                        .getFirst("Accept-Language");
                if (requestedLanguage != null
                        && requestedLanguage.toLowerCase(Locale.ROOT)
                                .startsWith("vi")) {
                    language = "vi";
                }
                x.getResponseHeaders().set(
                        "Vary", "Accept-Language");
                x.getResponseHeaders().set(
                        "Content-Language", language);
            }

            int version = VERSION.get();
            String etag = "\"" + path.substring(1) +
                    "-" + language + "-v" + version + "\"";
            x.getResponseHeaders().set("ETag", etag);

            if (etag.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                // Chỉ so một ETag exact, KHÔNG phải RFC parser đầy đủ.
                x.sendResponseHeaders(304, -1);
                return;
            }

            String json = "{\"route\":\"" + path +
                    "\",\"language\":\"" + language +
                    "\",\"version\":" + version + "}";
            sendJson(x, 200, json);

        } finally {
            x.close();
        }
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

### 14.3. Biên dịch và chạy

Trong **thư mục thực hành riêng của người học**, tạo file `DateAgeExpiresLab.java`, sau đó:

```bash
javac DateAgeExpiresLab.java
java DateAgeExpiresLab
```

JDK phải có module `jdk.httpserver`; trong môi trường modular đặc thù có thể cần `--add-modules jdk.httpserver` khi compile/run. Dừng bằng `Ctrl+C`. Nếu port 8099 đã dùng, đổi port trong source và mọi URL thử.

### 14.4. Chú ý về Date trong Java HTTP server

Lab đặt `Date` theo clock hiện tại cùng mốc `Expires` để **minh họa freshness từ HTTP-date một cách nhất quán**. HTTP server/framework cũng có thể tự sinh hoặc chuẩn hóa Date theo implementation. Khi chạy, hãy **đọc header thực** thay vì tin hoàn toàn một ví dụ tĩnh.

Chương trình **không tự phát `Age`** vì nó chỉ đóng vai origin. Nếu bạn thấy `Age` khi truy cập qua một proxy thật, cần xem proxy/cache hop nào thêm và đã tính age ra sao.

### 14.5. Giới hạn và cảnh báo kỹ thuật

1. Lab **không phải caching proxy**: không lưu status/body, không lookup key, không tính current age hay quyết định HIT.
2. `Date`/`Expires` theo `Instant.now()` và `DateTimeFormatter.RFC_1123_DATE_TIME`; clock vẫn cần chính xác.
3. `ETag` đổi khi `VERSION` thay đổi và có suffix language cho route `/shared`, nhưng validator demo chỉ so **một ETag exact string**.
4. Production HTTP conditional parser phải xử lý weak comparison, ETag lists, `*`, precondition precedence và method semantics.
5. Route `/shared` chỉ hỗ trợ tiếng Việt bằng prefix đơn giản; **không parse đầy đủ Accept-Language quality values**.
6. `304` không có response content; lab không cập nhật stored cache metadata vì không có HTTP cache.
7. `Expires` âm ở route `/expired` là bài tập về freshness lifetime 0, **không phải no-store**.
8. `X-Lab-Origin-Count` là header tự đặt để quan sát origin requests; nếu một proxy cache replay header, giá trị cũ có thể được phục vụ nguyên vẹn.
9. Không có production authentication, HTTPS, CSRF protection, rate limits, request collapsing, disk persistence hoặc CDN integration.
10. Java thread pool bốn threads là lựa chọn demo, không phải tài nguyên production được sizing.
11. JSON body lengths dùng `bytes.length` UTF-8, không phải Java `String.length()`.
12. Tất cả endpoints chỉ dùng dữ liệu giả lập. Đừng đưa bearer tokens, PII hay secrets thật vào log/thực hành.

## 15. Thực hành `curl` trên Java lab: kiểm tra từng chính sách

Mở terminal thứ hai khi `DateAgeExpiresLab` chạy trên `127.0.0.1:8099`. Các lệnh sau **không cần Internet** và chỉ truy cập local origin demo.

### 15.1. `Date` và `Expires` cách nhau 90 giây

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8099/expires
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8099/expires"
```

Kiểm tra headers thực:

```http
Cache-Control: public
Date: <HTTP-date gần thời điểm request>
Expires: <HTTP-date cách Date khoảng 90 giây>
ETag: "expires-en-v1"
```

Đây là **ví dụ có placeholder**, không phải output JSON chính xác mọi thời điểm. Vì không có `max-age`/`s-maxage`, freshness lifetime có thể tính từ `Expires−Date≈90 giây` trong điều kiện khác cho phép.

**Không thấy `Age` là bình thường** khi gọi origin trực tiếp. `curl` không biến mỗi GET thành HTTP response cache tự động.

### 15.2. `max-age=30` ưu tiên `Expires=Date+3600`

```bash
curl -i http://127.0.0.1:8099/max-age
```

Quan sát:

```http
Cache-Control: public, max-age=30
Date: <now>
Expires: <now + 3600 seconds>
```

Một HTTP cache phù hợp xét **freshness lifetime 30 giây** từ max-age, không 3600 giây từ Expires. Với current age 35 giây, response stale ngay cả khi absolute Expires chưa tới.

### 15.3. `s-maxage=180` khác private `max-age=30`

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8099/shared

curl -i -H 'Accept-Language: en' \
  http://127.0.0.1:8099/shared
```

Expected policy:

```http
Cache-Control: public, max-age=30, s-maxage=180
Vary: Accept-Language
```

Body và ETag có language khác nhau. **Private/browser cache** dùng max-age 30; **shared/CDN cache** dùng s-maxage 180. Nếu response đã `Age≈60`:

- Browser: stale theo tuổi.
- CDN: có thể fresh theo tuổi.
- Cache vẫn phải chọn **đúng variant** theo `Vary: Accept-Language`.

### 15.4. Expires ở quá khứ nhưng response vẫn có thể store

```bash
curl -i http://127.0.0.1:8099/expired
```

Headers:

```http
Cache-Control: public
Date: <now>
Expires: <now - 60 seconds>
```

Lúc nhận, lifetime từ Expires là 0. Stored response không có fresh lifetime dương theo Expires nhưng vẫn **có thể lưu** nếu storage conditions hợp lệ, chẳng hạn để validation sau. Không nhầm `Expires` đã qua với `Cache-Control: no-store`.

### 15.5. `no-cache` dù Expires ở tương lai

```bash
curl -i http://127.0.0.1:8099/validate
```

Response có:

```http
Cache-Control: public, no-cache
Expires: <now + 300 seconds>
ETag: "validate-en-v1"
```

Cache có thể lưu khi đủ điều kiện, nhưng **phải validation trước reuse**. Gửi conditional request bằng tay:

```bash
curl -i -H 'If-None-Match: "validate-en-v1"' \
  http://127.0.0.1:8099/validate
```

Origin lab trả `304` không có JSON body. Một HTTP cache thực cần có stored body matching mới kết hợp metadata và dùng lại.

### 15.6. Thay version: ETag cũ không match

```bash
# Bump version qua POST control, không dùng GET để mutate.
curl -i -X POST \
  http://127.0.0.1:8099/control/version-up

# Dùng validator cũ sau khi content đã đổi.
curl -i -H 'If-None-Match: "validate-en-v1"' \
  http://127.0.0.1:8099/validate
```

Nếu trước đó version=1 và chỉ bump một lần, origin trả `200` với `ETag: "validate-en-v2"` và body version=2. Nếu đã bump nhiều lần, version lớn hơn; **đọc ETag/body thật**, không giả định luôn v2.

### 15.7. `no-store`: Age/Expires không cứu storage

```bash
curl -i http://127.0.0.1:8099/no-store
```

Policy `Cache-Control: no-store` ngăn HTTP caches lưu response. Dù server trả JSON giả lập không đổi, curl trực tiếp vẫn nhận body để xử lý request hiện tại; **đọc response không đồng nghĩa tạo stored HTTP cache entry**.

### 15.8. Windows PowerShell tổng hợp

```powershell
curl.exe -i "http://127.0.0.1:8099/expires"
curl.exe -i "http://127.0.0.1:8099/max-age"
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8099/shared"
curl.exe -i "http://127.0.0.1:8099/validate"
curl.exe -i -H 'If-None-Match: "validate-en-v1"' "http://127.0.0.1:8099/validate"
curl.exe -i "http://127.0.0.1:8099/expired"
curl.exe -i "http://127.0.0.1:8099/no-store"
curl.exe -i -X POST "http://127.0.0.1:8099/control/version-up"
```

Trên PowerShell, dùng `curl.exe` thay vì `curl` nếu shell có alias. Các control endpoints **chỉ dành cho lab localhost**.

### 15.9. Điều không chứng minh được bằng curl trực tiếp

| Quan sát trên origin lab | Chứng minh | Không chứng minh |
| --- | --- | --- |
| Date/Expires cách 90 giây | Origin phát HTTP-date consistent | Browser đã lưu response |
| max-age=30 và Expires +3600 | Có hai metadata cạnh tranh | CDN đã chọn đúng TTL |
| 304 sau If-None-Match thủ công | Origin conditional code cho ETag exact match | Curl có body cache/HIT |
| X-Lab-Origin-Count tăng | Origin nhận thêm request | CDN HIT ratio |
| Age không có | Lab là origin, không tự làm cache | Không có proxy nào trên mọi đường đi |
| TTFB thấp | Local server/mạng nhanh | HTTP response được fresh HIT |
| no-store response | Origin phát storage prohibition | Mọi application logs không giữ data |

**Muốn kiểm chứng `Age` tích lũy và HIT/MISS thật**, đặt caching proxy staging tuân thủ chuẩn ở trước lab, kiểm tra proxy config và telemetry, hoặc dùng browser HTTP cache với DevTools. Không cần giả mạo Age header ở origin để làm bài.

## 16. Java: mô phỏng công thức tuổi và đọc headers với HttpClient

### 16.1. Vì sao dùng hai ví dụ Java riêng?

`DateAgeExpiresLab` là origin nên không biết thời gian một response đã nằm ở CDN trước đó. Trong khi đó, một công cụ **tính toán thuần túy** có thể nhận `request_time`, `response_time`, `Date`, `Age`, `now` giả định và tính current age theo công thức.

Tách chúng giúp tránh một lỗi dạy học: **bắt origin giả lập `Age: 90` rồi coi đó là CDN thật**. Age được quản lý bởi caching intermediaries theo caching semantics.

### 16.2. Tạo `AgeCalculationDemo.java`

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

public class AgeCalculationDemo {
    public static void main(String[] args) {
        String dateHeader = "Sun, 29 Nov 2026 09:00:00 GMT";
        String expiresHeader = "Sun, 29 Nov 2026 09:02:00 GMT";

        Instant date = ZonedDateTime.parse(
                dateHeader, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();
        Instant expires = ZonedDateTime.parse(
                expiresHeader, DateTimeFormatter.RFC_1123_DATE_TIME)
                .toInstant();

        Instant requestTime =
                Instant.parse("2026-11-29T09:01:29.800Z");
        Instant responseTime =
                Instant.parse("2026-11-29T09:01:30.000Z");
        Instant now =
                Instant.parse("2026-11-29T09:01:40.000Z");

        double ageValueSeconds = 90.0;

        double apparentAge = Math.max(
                0.0, secondsBetween(date, responseTime));
        double responseDelay =
                secondsBetween(requestTime, responseTime);
        double correctedAgeValue =
                ageValueSeconds + responseDelay;
        double correctedInitialAge = Math.max(
                apparentAge, correctedAgeValue);
        double residentTime =
                secondsBetween(responseTime, now);
        double currentAge = correctedInitialAge + residentTime;

        double fromExpires = Math.max(
                0.0, secondsBetween(date, expires));
        double privateLifetime = 60.0;
        double sharedLifetime = 300.0;

        System.out.printf("Expires lifetime: %.1f s%n",
                fromExpires);
        System.out.printf("apparent_age: %.1f s%n", apparentAge);
        System.out.printf("response_delay: %.1f s%n", responseDelay);
        System.out.printf("corrected_age_value: %.1f s%n",
                correctedAgeValue);
        System.out.printf("corrected_initial_age: %.1f s%n",
                correctedInitialAge);
        System.out.printf("resident_time: %.1f s%n", residentTime);
        System.out.printf("current_age: %.1f s%n", currentAge);
        System.out.printf("private fresh: %s%n",
                currentAge < privateLifetime);
        System.out.printf("shared fresh: %s%n",
                currentAge < sharedLifetime);
        System.out.printf("Expires fresh: %s%n",
                currentAge < fromExpires);
    }

    private static double secondsBetween(
            Instant earlier, Instant later) {
        return Duration.between(earlier, later)
                .toMillis() / 1000.0;
    }
}
```

Compile/run:

```bash
javac AgeCalculationDemo.java
java AgeCalculationDemo
```

Kết quả tính tay tương ứng:

```text
Expires lifetime: 120.0 s
apparent_age: 90.0 s
response_delay: 0.2 s
corrected_age_value: 90.2 s
corrected_initial_age: 90.2 s
resident_time: 10.0 s
current_age: 100.2 s
private fresh: false
shared fresh: true
Expires fresh: true
```

**Đọc đúng kết quả:** `Expires fresh: true` chỉ là một phép so sánh tuổi với *candidate lifetime* từ Expires. Nếu response thật sự còn có `max-age=60, s-maxage=300`, **cache không lấy Expires làm lifetime được ưu tiên**: private tier stale, shared tier có thể fresh về tuổi.

### 16.3. Những giả định của máy tính demo

1. Tất cả times là timestamps giả định, cùng đơn vị; không lấy sample từ một live cache hop.
2. `Duration.toMillis()/1000.0` đủ cho minh họa; một production cache cần cẩn thận precision/overflow/clock correction.
3. `Age` được giả định là 90 giây; **không phải** Java origin đã phát Age.
4. `Date` và `Expires` được parse bằng RFC 1123 format; không dùng `LocalDateTime` thiếu time zone.
5. `max-age/s-maxage` lifetime 60/300 được nhập thủ công; code **không phải parser/engine Cache-Control đầy đủ**.
6. Result `private fresh`/`shared fresh` mới chỉ là **freshness về tuổi**, không xét `no-cache`, storage eligibility, `Vary` hoặc authorization.
7. Nếu `current_age` âm vì sai data, cần kiểm tra clocks/timing; không âm thầm coi kết quả là cache HIT.
8. Một HTTP cache production còn cần `304` metadata update, request directives, stale allowances, resource keys và multihop behavior.

### 16.4. Tạo `HeaderReader.java` để đọc HTTP response thật

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeaderReader {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:8099/shared"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept-Language", "vi")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("Date: " +
                response.headers().firstValue("Date")
                        .orElse("(absent)"));
        System.out.println("Age: " +
                response.headers().firstValue("Age")
                        .orElse("(absent)"));
        System.out.println("Expires: " +
                response.headers().firstValue("Expires")
                        .orElse("(absent)"));
        System.out.println("Cache-Control: " +
                response.headers().firstValue("Cache-Control")
                        .orElse("(absent)"));
        System.out.println("Vary: " +
                response.headers().firstValue("Vary")
                        .orElse("(absent)"));
        System.out.println("ETag: " +
                response.headers().firstValue("ETag")
                        .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }
}
```

Chạy:

```bash
javac HeaderReader.java
java HeaderReader
```

`HttpClient` có thể reuse network connections nhưng **không tự tạo persistent HTTP response cache** chỉ vì chúng ta dùng cùng một instance. Vì vậy mỗi `send` trong demo vẫn tạo HTTP request; một `Date` mới từ origin không chứng minh response caching.

### 16.5. Muốn quan sát Age trong một cache thật

Một quy trình staging phù hợp:

1. Dựng/đặt một **HTTP caching proxy** trước origin lab ở môi trường bạn được phép quản trị.
2. Bảo đảm proxy tuân Cache-Control, `Vary`, method/status và authorization constraints.
3. Gửi GET public nhiều lần trong freshness window.
4. Dùng cache logs/`Cache-Status` và `Age` để xác nhận response stored/reused.
5. Đợi thời gian trôi; kiểm tra Age tăng và remaining freshness giảm.
6. Với `/shared`, kiểm tra private/shared lifetime khác nhau và language variants đúng.
7. Với `/validate`, kiểm tra conditional revalidation mỗi lần reuse.
8. Với `/no-store`, xác nhận không có shared stored response HIT.
9. Kiểm tra origin counter/logs: GET nào thực sự tới origin?
10. Không dùng traffic thật hoặc dữ liệu nhạy cảm để test caching behavior.

## 17. Case study: Date/Age/Expires sai dẫn tới hậu quả gì?

### 17.1. Browser được CDN giao response có Age lớn hơn private max-age

Response `max-age=60, s-maxage=300, Age: 90` từ CDN.

**Phân tích:** Shared cache có thể fresh theo 300 giây, browser stale theo 60. Đừng coi CDN sai chỉ vì browser không có fresh local HIT. Nếu browser muốn dùng cached body, nó cần xử lý validation theo policy.

### 17.2. CDN reset `Age` mỗi khi forward

Upstream shield giữ response 100 giây; edge nhận rồi phát `Age: 0` và xem TTL bắt đầu lại.

**Phân tích:** Tuổi response bị đánh giá trẻ hơn thực tế, có thể serve stale như fresh. Cần kiểm tra corrected age và không reset tuổi giữa hops.

### 17.3. Origin clock đi trước 5 phút

Origin phát `Date` ở tương lai. Cache nhìn `response_time−Date` là số âm.

**Phân tích:** `apparent_age=max(0, ...)` tránh tuổi âm; corrected_age_value vẫn có thể lớn hơn 0. Fix clock synchronization và xác minh metadata, không làm tuổi âm hay reset Age tùy tiện.

### 17.4. Expires trong tương lai nhưng max-age ngắn

Origin phát `Expires=Date+1h` và `max-age=30`. User thấy nội dung đổi mỗi phút.

**Phân tích:** `max-age` ưu tiên, lifetime 30 giây. Expires không biến nó thành một giờ fresh.

### 17.5. Shared s-maxage ngắn hơn private max-age

Response `max-age=300, s-maxage=30`; Age 45.

**Phân tích:** Browser có thể còn fresh theo 300, shared cache stale theo 30 và phải xử lý revalidation theo `s-maxage` restriction. Không giả định CDN luôn TTL dài hơn browser.

### 17.6. Expires đã qua nhưng cache vẫn giữ body

Cache giữ entry có `Expires` trước `Date`.

**Phân tích:** Storage retention khác freshness; stored entry có thể stale, hữu ích cho conditional revalidation nếu được phép. Không tự kết luận cache đã vi phạm `no-store`.

### 17.7. Response thiếu Age và browser đo TTFB 10 ms

Developer kết luận “origin nhanh 10 ms, không CDN”.

**Phân tích:** Không có Age không chứng minh MISS; TTFB thấp có thể do network/path/connection reuse. Cần cache logs và origin correlation.

### 17.8. `Age: 0` nhưng vendor cache báo HIT

CDN vừa cache asset, request sau trả Age 0 do tuổi dưới một giây.

**Phân tích:** Có thể hợp lệ; Age hiển thị theo giây/rounding. Không dùng một con số Age=0 để phủ nhận cache logs.

### 17.9. Origin phát Expires không hợp lệ

`Expires: next week`.

**Phân tích:** Không phải HTTP-date. Cache không được tự diễn giải ngôn ngữ tự nhiên rồi tăng TTL; sửa server/formatter để phát HTTP-date hợp lệ.

### 17.10. Expires quá xa trên URL static không versioned

`/assets/app.js` có TTL một năm nhưng deploy ghi bytes mới tại cùng URL.

**Phân tích:** Browser có thể dùng bản cũ rất lâu. Dùng **content-hashed URL** và thay references khi bytes đổi; CDN purge không xóa local browser entries đã fresh.

### 17.11. Cached 404 che resource vừa tạo

Một `404` có `Expires=Date+5min`. Job tạo file sau 30 giây nhưng browser vẫn thấy cached 404.

**Phân tích:** Negative caching có thể hợp lệ nhưng gây lỗi UX. Thiết kế freshness, status endpoint, validation/invalidation cho workflow.

### 17.12. Cached 308 giữ Location cũ sau rollback

Một permanent redirect có Expires dài. Team đổi đích nhưng cache chưa stale.

**Phân tích:** Redirect response có caching semantics. Xem TTL/Date/Age, purge/rollback plan, và nhớ client follow Location bằng **request mới**.

### 17.13. `Date` mới nhưng JSON cũ do Redis

HTTP response được tạo hôm nay với `Age: 0` nhưng body từ Redis chưa invalidated.

**Phân tích:** HTTP freshness không đồng nghĩa dữ liệu nguồn hiện hành. Debug Redis/application cache, replica lag và transaction/business consistency.

### 17.14. Cache cộng cả Age và now−Date

Đang có `Age=90`, `now−Date=90`; cache tính current age thành 180 giây.

**Phân tích:** Có thể đếm trùng tuổi. Dùng corrected_initial_age là **max** của apparent_age và corrected_age_value, rồi cộng resident_time.

### 17.15. Cache lấy Date trong tương lai làm tuổi âm

Origin Date vượt current local clock; cache giữ current_age = −120 giây rồi cho response fresh thêm 120 giây.

**Phân tích:** Age không được âm; apparent_age dùng max(0,...). Cần corrected age và clock hygiene.

### 17.16. `304` làm CDN reset TTL sai

Origin trả `304` nhưng CDN vứt metadata Age/Date hoặc update sai stored headers, khiến entry trông quá mới.

**Phân tích:** `304` metadata update phải theo HTTP rules và cache phải tính age đúng sau validation. Không reset tùy tiện vì có một response 304.

### 17.17. `304` cho tiếng Việt dùng cho body tiếng Anh

Origin phát `Vary: Accept-Language`; CDN chọn sai stored variant rồi dùng validator của en để xác nhận vi.

**Phân tích:** Matching key/`Vary`/selected representation phải đúng trước khi xét freshness hay 304. Không có một Age hợp lệ nào sửa được việc chọn sai body.

### 17.18. `max-age=0` bị hiểu là no-store

Response `Cache-Control: max-age=0` có ETag. Developer tuyên bố browser không thể lưu.

**Phân tích:** `max-age=0` làm response thường stale khi reuse, nhưng vẫn có thể **store** và revalidate. `no-store` mới cấm HTTP cache lưu.

### 17.19. `no-cache` nhưng Expires cách một giờ

Response `no-cache`, `Expires=Date+1h`. Một proxy chọn Expires để fresh HIT không validation.

**Phân tích:** Sai. `no-cache` buộc successful validation trước reuse dù freshness lifetime khác còn dương.

### 17.20. Must-revalidate stale và origin lỗi

Response max-age 60 đã 120 giây tuổi, có must-revalidate; origin mất kết nối.

**Phân tích:** Không được dùng stale body chưa validated. Lỗi phù hợp thay vì `200` cached body, kể cả client có gửi max-stale.

### 17.21. Cached response mang token nhưng TTL được tính đúng

Shared CDN có `Age=10`, `s-maxage=300` và body theo user A; CDN trả cho B do cache key sai.

**Phân tích:** Đây là **cross-user cache leak**. Freshness calculation chính xác không thay authentication; bypass/purge và điều tra, thiết kế `private/no-store`, keys/authorization đúng.

### 17.22. Có `Set-Cookie` nên team mặc định không cache

Origin phát public page kèm `Set-Cookie`. Team dựa vào default của một CDN để chắc chắn mọi shared caches không lưu.

**Phân tích:** HTTP không cấm phổ quát chỉ vì `Set-Cookie`; vendor defaults khác nhau. Nếu session/body nhạy cảm, dùng explicit response policy và kiểm chứng edge behavior.

### 17.23. CDN shield fresh, browser stale

Shield có `s-maxage=600`, browser nhận `Age=90` với `max-age=60`.

**Phân tích:** Browser cần validation, nhưng upstream shield có thể đáp conditional request theo HTTP rules mà **không chạm origin cuối**. Đo theo hop.

### 17.24. Tốc độ HTTP/3 bị nhầm với cached response

Client dùng QUIC/HTTP/3, TTFB thấp; đội vận hành cho rằng Age phải bằng 0 và có CDN HIT.

**Phân tích:** Transport latency và response age độc lập. HTTP/3 không đổi nghĩa `Date`/`Age`/`Expires`; xem metrics đúng tầng.

### 17.25. Browser chuyển tài khoản nhưng giữ private cache

User A logout, user B đăng nhập cùng browser profile. `Cache-Control: private, max-age=300` cho profile.

**Phân tích:** `private` ngăn shared storage nhưng không xóa browser/app state khi logout. Identity transition phải được xử lý; dữ liệu nhạy cảm thường cần `no-store`, session state clearing và authorization đúng.

### 17.26. Chỉ tối ưu hit ratio bằng cách tăng Expires

Product tăng `Expires` từ 5 phút lên một ngày, dù giá sản phẩm thay đổi thường xuyên.

**Phân tích:** Có thể tăng HIT nhưng làm business stale kéo dài. Xác định stale tolerance, invalidation, validator strategy và kiểm tra giá tại checkout. Hit ratio không là mục tiêu duy nhất.

## 18. Câu hỏi tự kiểm tra và lời giải

### Câu 1. `Date` trong HTTP response có nghĩa database row được cập nhật lúc đó?

**Không.** `Date` gắn với HTTP message, không trực tiếp là thời điểm cập nhật dữ liệu nguồn.

### Câu 2. `Age: 90` là 90 milliseconds hay 90 seconds?

**90 giây.** `Age` là một duration ở đơn vị giây.

### Câu 3. `Expires` chứa một TTL tính theo giây hay một mốc HTTP-date?

**HTTP-date tuyệt đối.** Nếu áp dụng, lifetime thường được tính bằng `max(0, Expires−Date)`.

### Câu 4. Nếu `Date=09:00`, `Expires=09:05`, lifetime từ Expires là bao nhiêu?

300 giây (5 phút), nếu Expires hợp lệ và không có applicable directive ưu tiên.

### Câu 5. `Date=09:00`, `Expires=08:59`; cache có bắt buộc xóa stored body ngay?

**Không.** Lifetime từ Expires bằng 0, entry stale. Nó vẫn có thể được lưu cho validation nếu storage eligibility cho phép.

### Câu 6. Response có cả `max-age=60` và `Expires=Date+600`; cái nào ưu tiên?

`max-age=60` khi áp dụng, nên lifetime 60 giây, không phải 600.

### Câu 7. Shared cache có `s-maxage=300`, `max-age=60`; dùng cái nào?

Shared cache dùng `s-maxage=300` khi hợp lệ/applicable; browser/private cache dùng `max-age=60`.

### Câu 8. `Age: 90` và `max-age=60`, response fresh ở browser không?

**Không** theo freshness về tuổi; current age thường ít nhất khoảng 90 giây và đã vượt 60.

### Câu 9. Có `Age: 0` thì chắc chắn request là MISS từ origin?

**Không.** Entry có thể vừa được lưu hoặc tuổi được báo theo độ phân giải giây. Cần cache telemetry.

### Câu 10. Không có `Age` chắc chắn không có proxy/CDN?

**Không.** Header absent không là chứng cứ tuyệt đối cho cache path.

### Câu 11. Công thức corrected_initial_age là cộng apparent_age với corrected_age_value?

**Không.** Lấy **`max(apparent_age, corrected_age_value)`**, sau đó cộng resident_time để tính current_age.

### Câu 12. Tại sao cần `response_delay`?

Response có thể mất thời gian truyền từ upstream; `corrected_age_value=Age+response_delay` tránh đánh giá response quá trẻ.

### Câu 13. `Date` nằm trong tương lai, `apparent_age` có thể âm không?

**Không theo công thức.** Dùng `max(0, response_time−date_value)`.

### Câu 14. Khi nào response stale theo công thức về tuổi?

Khi `current_age >= freshness_lifetime`.

### Câu 15. Nếu lifetime 120 s, current age 100 s, remaining freshness là bao nhiêu?

20 giây, trước khi xét những request directives và constraints khác.

### Câu 16. Response có `no-cache` và Expires ở tương lai, có thể fresh HIT bỏ validation không?

**Không.** `no-cache` yêu cầu successful validation trước reuse, dù lifetime từ Expires còn dương.

### Câu 17. Response có `no-store` và Age thấp, cache được lưu không?

**Không.** `no-store` cấm HTTP cache lưu; tuổi nhỏ không override storage prohibition.

### Câu 18. `must-revalidate` có buộc validation khi response còn fresh không?

**Không tự nó.** Nó cấm reuse khi stale trước successful validation. Request `no-cache` hoặc rule khác có thể buộc validation khi fresh.

### Câu 19. Request `max-stale=60` có override response `must-revalidate`?

**Không.** Request stale tolerance không vượt explicit stale prohibition.

### Câu 20. `ETag` có tự đặt freshness lifetime 60 giây không?

**Không.** ETag là representation validator, không là TTL.

### Câu 21. `304 Not Modified` có JSON body mới không?

**Không.** Cache phải có stored body matching và cập nhật metadata đúng rồi mới dùng.

### Câu 22. Browser nhận `200` nhưng origin log `304` có mâu thuẫn?

**Không.** CDN có thể nhận 304 từ origin rồi trả stored body 200 xuống browser; hai exchanges khác nhau.

### Câu 23. `Expires: tomorrow` có hợp lệ không?

**Không.** Không phải HTTP-date. Invalid Expires không được diễn giải bằng cảm tính thành một TTL dương.

### Câu 24. `Expires` vắng mặt nghĩa response không cacheable?

**Không.** Có thể có `max-age`/`s-maxage` hoặc heuristic freshness trong các trường hợp được phép, và storage còn phụ thuộc những conditions khác.

### Câu 25. Một response fresh về tuổi có thể vẫn không reuse được?

**Có.** `Vary` không matching, `no-cache`, request `no-cache`, `Authorization` scope hoặc `no-store` đều có thể ngăn reuse.

### Câu 26. Browser nhận Age 90 với max-age 60, CDN nhận Age 90 với s-maxage 300 — kết quả?

Browser stale; CDN có thể fresh về tuổi nếu shared caching và những điều kiện khác cho phép.

### Câu 27. Vì sao không dùng `now−Date` làm toàn bộ current age trong một multi-hop CDN?

Vì `Age` từ upstream, network delay và cache resident time có thể phản ánh tuổi khác; HTTP age algorithm dùng nhiều nguồn rồi lấy corrected age phù hợp.

### Câu 28. `Date` mới có đảm bảo giá sản phẩm được lấy từ dữ liệu vừa cập nhật?

**Không.** Origin có thể tạo response mới từ Redis/replica/application cache stale.

### Câu 29. HTTP/3 có đổi cách tính `Age` không?

**Không.** Date/Age/Expires giữ HTTP semantics dù QUIC/HTTP/3 transport khác.

### Câu 30. Vì sao phải tách `fresh HIT` và `revalidated 304`?

Fresh HIT có thể bỏ upstream exchange hoàn toàn; `304` revalidation vẫn tạo request/response upstream nhưng tiết kiệm body bytes. Hai tối ưu có cost profile khác.

## 19. Checklist triển khai, kiểm thử và chẩn đoán

### 19.1. Trước khi phát `Date` và `Expires`

1. **Clock:** origin dùng thời gian chính xác/đồng bộ? Time zone được chuyển thành HTTP-date/GMT đúng chưa?
2. **HTTP-date format:** sử dụng formatter chuẩn, không dùng một chuỗi ngày tháng locale tùy ý?
3. **Date semantics:** Date là thời điểm message, không phải DB updated_at?
4. **Expires policy:** tính theo business tolerance, không tăng theo mục tiêu hit ratio đơn thuần?
5. **Relative lifetime:** có `max-age`/`s-maxage` được ưu tiên hơn không?
6. **Invalid date:** server có thể phát `Expires: 0` hoặc chuỗi invalid do legacy code không?
7. **Public vs private:** response chứa user/tenant data không? Shared storage có được phép?
8. **Validators:** ETag/Last-Modified thay khi selected representation thay không?
9. **Release/invalidation:** URL versioning hoặc purge có được chuẩn bị cho TTL dài?
10. **Testing:** so actual response headers với những mốc thời gian dự kiến ở origin/staging.

### 19.2. Khi xây HTTP caching layer

1. Parse `Date` và `Expires` bằng thư viện HTTP-date phù hợp, giữ UTC/epoch timestamps.
2. Dùng response `Age` ở đơn vị giây; không diễn giải là milliseconds.
3. Lưu `request_time`/`response_time` chính xác tại cache đang xét.
4. Tính apparent_age, response_delay, corrected_age_value, corrected_initial_age và resident_time.
5. Tính `current_age`, không reset về 0 khi nhận từ một upstream cache.
6. Chọn lifetime theo shared `s-maxage` → `max-age` → `Expires` → heuristic khi được phép.
7. Nếu Expires invalid, không tự tạo positive heuristic freshness bằng cách bỏ qua trường ấy.
8. Dùng điều kiện fresh `current_age < freshness_lifetime`.
9. Áp thêm `Cache-Control: no-cache`, `must-revalidate`, `no-store`, request directives và stale rules.
10. Kiểm tra method + target URI + `Vary` trước khi reuse một stored entry.
11. Đảm bảo `Authorization`/tenant/session scope và cache key không gây leak.
12. Khi trả stored response, cập nhật `Age` theo HTTP rules cho đúng tuổi.
13. Khi nhận 304, merge metadata vào đúng stored representation và tính lại freshness/age.
14. Xử lý weak/strong ETag, Last-Modified, 206/Range và HEAD đúng protocol.
15. Đo clock skew, round-off/precision và invalid/tương lai Date.
16. Có test đầy đủ origin clock lệch, nhiều caches và revalidation errors.
17. Không xây một shared cache production chỉ với `Map<URL, Response>` mà bỏ qua rules.

### 19.3. Khi điều tra một response bị cho là stale sai

1. Xác nhận chính xác **cache tier** nào đang trả response (browser, edge, shield, proxy).
2. Ghi response policy được **stored từ trước**, không chỉ policy mới ở origin.
3. Ghi `Date`, `Age`, `Expires`, `max-age`, `s-maxage`.
4. Ghi request `Cache-Control`, `If-None-Match` và `Vary` context.
5. Tính `freshness_lifetime` cho **tier hiện tại**.
6. Tính `current_age` có upstream Age và residence time.
7. Xác định fresh/stale về tuổi, rồi áp các reuse restrictions.
8. Nếu 304, xác định stored body/ETag matching và metadata update.
9. Nếu origin 503/timeout, xác định có `must-revalidate`/`no-cache` cấm stale reuse không.
10. Nếu browser local HIT, không coi nó giống CDN HIT.
11. Nếu status 200 nhưng data cũ, kiểm tra application/Redis/DB freshness.
12. Nếu data theo user bị shared-cache, **ưu tiên bảo mật, bypass/purge và điều tra ảnh hưởng**.

### 19.4. Staging test matrix

| Test | Input giả lập | Điều cần kiểm chứng |
| --- | --- | --- |
| Fresh Expires | Date 09:00, Expires 09:02, Age 30 | Lifetime 120, có thể fresh |
| Stale Expires | Date 09:00, Expires 09:02, Age 150 | Stale |
| Max-age override | Date 09:00, Expires 10:00, max-age 30 | Lifetime 30 |
| Shared override | max-age 30, s-maxage 180, Age 90 | Private stale, shared fresh |
| Future Date | Date > response_time | apparent_age không âm |
| Upstream age lớn | Age > response_time−Date | Corrected initial dùng Age+delay |
| Network delay | response_delay 0.5 s | Corrected age không bỏ delay |
| Invalid Expires | Expires không phải HTTP-date | Không fresh dương nhờ invalid date |
| Negative Expires | Expires < Date | Lifetime 0 |
| Response no-cache | max-age 3600, no-cache | Phải validation trước reuse |
| Response no-store | Expires future, no-store | Không store |
| Request no-cache | Stored entry còn fresh | Vẫn phải validate trước reuse |
| Request min-fresh | Remaining 10s, min-fresh 30 | Không coi entry thỏa request |
| Request max-stale | Stale 20s, không prohibition | Có thể stale nếu rules cho |
| Must-revalidate | Stale, origin timeout | Không serve stale bị cấm |
| 304 update | Stored entry + matching validator | Metadata update đúng body |
| Vary mismatch | vi vs en | Không trả sai variant |
| Auth scopes | User A vs user B | Không cross-user response reuse |
| HTTP/3 | Cùng response qua h3 | Semantics unchanged |
| Cached 404 | Tài nguyên mới được tạo | Negative cache policy đúng |

### 19.5. Policy quick reference

| Mục tiêu | Hướng cấu hình | Lưu ý |
| --- | --- | --- |
| Public asset có version trong URL | `public, max-age` dài, `immutable` khi phù hợp | Đổi URL nếu bytes đổi |
| Public content mới trong 1 phút | `public, max-age=60` + validator | Chấp nhận stale-về-nghiệp-vụ trong TTL |
| Browser ngắn, CDN dài | `max-age=30, s-maxage=300` | Age tích lũy, không reset TTL |
| TTL theo HTTP-date tuyệt đối | `Date` và `Expires` hợp lệ | Cache-Control ưu tiên nếu có |
| Muốn verify mỗi lần reuse | `no-cache` + ETag/Last-Modified | Có thể vẫn store body |
| Không lưu HTTP response | `no-store` | Không loại bỏ logs/app state |
| Không reuse stale khi origin down | `must-revalidate` sau explicit TTL | Có thể trả lỗi khi validation không thành công |
| Public content chấp nhận stale-on-error | Stale extensions nhất quán, khi được phép | Không override explicit prohibition |
| User profile | `private` hoặc `no-store` tùy độ nhạy | Logout/tenant isolation |
| Cần read-your-writes | Invalidation/validation theo contract | TTL và Date không tự bảo đảm DB mới |

## 20. Tổng kết: freshness phải dựa trên **tuổi** và **lifetime**, không phải một header đơn lẻ

Ba câu hỏi quan trọng nhất:

1. **`Date` cho biết gì?** Một mốc HTTP-date liên quan lúc message được tạo; đó **không phải** lúc CDN/browser vừa nhận body và cũng không chứng minh database data mới nhất.
2. **`Age` cho biết gì?** Tuổi ước lượng của response tính bằng **giây**, gồm ảnh hưởng của những cache hops trước. Cache downstream không được coi response đã có tuổi là response mới hoàn toàn.
3. **`Expires` cho biết gì?** Một deadline tuyệt đối giúp xác định freshness lifetime **khi áp dụng**, không được ưu tiên hơn `s-maxage`/`max-age` phù hợp.

Công thức ghi nhớ:

```text
freshness_lifetime:
    shared cache + s-maxage → s-maxage
    otherwise max-age      → max-age
    otherwise Expires      → max(0, Expires - Date)
    otherwise heuristic    → chỉ khi HTTP cho phép

apparent_age          = max(0, response_time - Date)
response_delay        = response_time - request_time
corrected_age_value   = Age + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time         = now - response_time
current_age           = corrected_initial_age + resident_time

fresh về tuổi <=> current_age < freshness_lifetime
remaining     = freshness_lifetime - current_age
```

Nếu Age/Date/timing chưa đủ hoặc bị sai, **không tự tuyên bố response có một TTL hoàn toàn mới**. Hãy kiểm tra cache logs, metadata, clock synchronization và tầng nào chịu trách nhiệm. Công thức trên là nền tảng tuổi của HTTP cache; một implementation production cần tuân đầy đủ các trường hợp giới hạn của chuẩn.

Những nguyên tắc không được quên:

- **Age không phải latency**; `Age: 120` là khoảng 120 giây tuổi, không phải 120 ms TTFB.
- **Expires là HTTP-date tuyệt đối**; invalid Expires không được “đoán” thành ngày trong tương lai.
- **Cache-Control có ưu tiên** khi đặt freshness lifetime; `s-maxage` của CDN và `max-age` của browser có thể cho kết quả khác nhau.
- **Fresh không đồng nghĩa reusable trong mọi tình huống**; vẫn phải matching method/URI/`Vary` và tôn trọng `no-cache`, request directives, authorization và storage scope.
- **Stale không đồng nghĩa deleted**; cache có thể giữ body để revalidate bằng ETag/Last-Modified.
- **`304` không chứa JSON body mới**; nó xác nhận một stored representation phù hợp và giúp cập nhật metadata.
- **`no-store` cấm HTTP storage**, còn `must-revalidate` cấm reuse stale chưa validation; các directives khác nhau không thể thay nhau tùy tiện.
- **Clock skew và multi-hop caches ảnh hưởng tuổi**; không reset Age hoặc cộng trùng `Age + (now − Date)`.
- **HTTP/1.1, HTTP/2 và HTTP/3 cùng HTTP caching semantics**; transport/connection reuse không phải response cache HIT.
- **Fresh HTTP response không bảo đảm dữ liệu nghiệp vụ mới nhất** nếu application/Redis/DB replica đang stale.
- **Bảo mật có ưu tiên cao hơn hit ratio**; response chứa dữ liệu user/tenant không được shared-cache chỉ vì lifetime còn dương.

Khi đọc bất kỳ response cached nào, hãy tự hỏi theo thứ tự: **“Tôi đang ở browser hay shared cache?”, “Lifetime applicable đến từ s-maxage, max-age, Expires hay heuristic?”, “Current age đã tích lũy qua các hop là bao nhiêu?”, “Response có matching và được phép reuse cho request này không?”**. Trả lời đủ bốn câu đó là cách nền tảng để phân tích **Date, Age và Expires trong tính toán độ mới** mà vẫn giữ giao tiếp HTTP request–response đúng ngữ nghĩa.
