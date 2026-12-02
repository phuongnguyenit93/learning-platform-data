# must-revalidate và điều kiện dùng lại dữ liệu đã cũ

Một cache đang giữ JSON danh mục với `Cache-Control: public, max-age=60, must-revalidate`. Ở giây thứ 30, HTTP response có thể còn **fresh** và được dùng ngay nếu không có yêu cầu validation nào khác. Ở giây thứ 90, response đã **stale**. Đúng lúc đó origin mất kết nối. Cache có được lấy JSON cũ trên disk rồi trả cho client “đỡ lỗi” không?

**Không.** Khi `must-revalidate` có hiệu lực, cache **không được tái sử dụng response đã stale nếu chưa có successful validation theo quy tắc HTTP**. Nếu cache không thể liên hệ nơi cần validation, nó phải trả một error response phù hợp thay vì tùy tiện phục vụ bản cũ; trường hợp không có status lỗi phù hợp hơn thường dùng `504 Gateway Timeout` ở tầng cache.

Đây là khác biệt quan trọng giữa **“cache vẫn còn body”**, **“response còn fresh”** và **“được phép dùng response đã cũ”**. Một file còn tồn tại trên disk không tự cho HTTP cache quyền dùng lại, và việc origin gặp lỗi không tự vô hiệu hóa `must-revalidate`.

Ví dụ:

```http
GET /catalog HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v5"
Content-Type: application/json

{"version":5,"items":[]}
```

Ở 09:01:30, cache có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v5"
```

Nếu nhận `304 Not Modified` hợp lệ, cache được cập nhật stored response và dùng body cũ. Nếu origin trả `200` với version mới, cache dùng response mới theo các điều kiện. **Nếu validation không thành công, không được biến stale v5 thành một fresh HIT bằng cách bỏ qua directive.**

Bài thuộc chương **Bộ nhớ đệm**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, với phạm vi tìm hiểu toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Chủ đề trực tiếp: **“must-revalidate và điều kiện dùng lại dữ liệu đã cũ”**.

## 1. Mục tiêu và bốn thuật ngữ phải phân biệt

Sau bài học, bạn có thể:

1. Giải thích **fresh**, **stale**, **storage** và **reuse** của HTTP cached response.
2. Nêu chính xác khi nào `Cache-Control: must-revalidate` bắt đầu ràng buộc cache.
3. Phân tích kết quả khi origin trả `304`, `200`, `503`, timeout hoặc hoàn toàn không liên lạc được.
4. Phân biệt `must-revalidate` với `no-cache`, `no-store`, `max-age=0`, `proxy-revalidate` và `s-maxage`.
5. Giải thích vì sao request `max-stale` không cho phép vượt qua `must-revalidate` có hiệu lực.
6. Hiểu các extension `stale-while-revalidate`, `stale-if-error` và giới hạn khi trộn với directives cấm reuse stale.
7. Xác định browser/private và CDN/shared cache phải xét tuổi, authority, URI, `Vary`, authorization và validator thế nào.
8. Dùng curl, Java HttpServer, Java HttpClient và logging để mô phỏng revalidation, origin outage và lỗi fallback.
9. Thiết kế TTL, fail-closed/fail-open phù hợp business correctness, bảo mật và availability.

### 1.1. Storage khác reuse

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Store** | Cache có được giữ status, headers và body không? | `no-store` ngăn HTTP cache lưu |
| **Select/match** | Stored entry có đúng method + target URI + `Vary` cho request mới không? | GET tiếng Việt không tự matching variant tiếng Anh |
| **Freshness** | Độ tuổi response còn trong freshness lifetime không? | `max-age=60`, current age 30 giây → có thể fresh |
| **Reuse** | Entry matching có được đáp request mới ngay không? | Khi stale, `must-revalidate` buộc validation |
| **Revalidate** | Stored representation còn hợp lệ không? | Conditional GET + `304` |
| **Evict/purge** | Stored entry còn tồn tại trong cache storage không? | Một entry stale có thể được giữ để validation; purge xóa entry |

**`must-revalidate` không cấm storage.** Cache có thể lưu response với body và ETag. Nó giới hạn **reuse khi response đã stale**, không phải lệnh xóa cached response ngay lúc TTL hết.

### 1.2. Fresh vs stale vs validated

Giả sử response có:

```http
Cache-Control: public, max-age=120, must-revalidate
ETag: "article-v8"
```

- **Fresh:** current age chưa tới freshness lifetime 120 giây, các điều kiện request khác không buộc validation. Cache có thể trả stored response nếu matching và được phép.
- **Stale:** current age đã chạm/vượt giới hạn freshness 120 giây. Cache còn body nhưng `must-revalidate` **cấm reuse trước successful validation**.
- **Validated:** cache thực hiện HTTP validation phù hợp. Nếu thành công, metadata của stored response được cập nhật và cache có thể dùng representation sau khi thỏa lại các điều kiện.
- **Not stored:** cache không hề có entry, hoặc entry đã bị purge/evict. Phải fetch/đáp lỗi; không có stored body để revalidate.
- **Revalidation failed:** origin lỗi/timeout hoặc preconditions không thể giải quyết. Cache không được coi đó là validation thành công.

### 1.3. Tại sao cần ràng buộc stale?

Một số dữ liệu **có thể chịu được bản cũ**: logo public, ảnh minh họa, bài blog không quan trọng. Một số khác **không nên phục vụ dữ liệu cũ khi không thể xác nhận**: giá hiển thị với yêu cầu nhất quán, thông báo quan trọng, danh sách tính năng có thay đổi thường xuyên hoặc metadata cần chính xác.

`must-revalidate` giúp origin nói: *“Khi response đã hết fresh, đừng đánh đổi tính đúng để phục vụ stale chỉ vì origin không sẵn sàng.”* Nhưng directive này **không làm response trở thành dữ liệu mới nhất trong freshness window**, không bảo đảm database mạnh nhất quán và không thay authorization.

### 1.4. Sơ đồ quyết định tổng quan

```mermaid
flowchart TD
    R["Client GET"] --> S{"Có stored entry matching và được phép dùng?"}
    S -- "Không" --> M["MISS → upstream"]
    S -- "Có" --> F{"Response còn fresh?"}
    F -- "Có" --> Q{"Request/response có buộc validation khác?"}
    Q -- "Không" --> H["Có thể trả fresh stored response"]
    Q -- "Có" --> V["Validate qua upstream"]
    F -- "Không" --> K{"must-revalidate hoặc constraint cấm stale?"}
    K -- "Có" --> V
    K -- "Không" --> P["Xét quyền phục vụ stale theo rule khác"]
    P --> V
    P --> ST["Chỉ serve stale nếu thật sự được cho phép"]
    V --> O{"Kết quả validation?"}
    O -- "304 phù hợp" --> U["Cập nhật metadata + dùng stored body"]
    O -- "200 representation mới" --> N["Dùng response mới, xét lưu lại"]
    O -- "Lỗi/không liên lạc được" --> E["Không serve stale nếu bị cấm; trả lỗi phù hợp"]
```

**Điểm phân nhánh:** `must-revalidate` **không buộc validation khi response còn fresh**, trừ khi có request/response directive khác. Nó **buộc validation trước reuse khi response đã stale**.

## 2. `must-revalidate` trên response: semantics cốt lõi

### 2.1. Cú pháp

```http
Cache-Control: max-age=60, must-revalidate
```

`must-revalidate` là **response directive** không có tham số thời gian. `max-age=60` đặt freshness lifetime 60 giây; `must-revalidate` điều chỉnh điều kiện reuse sau khi stale. Hai directives bổ sung cho nhau.

Với một HTTP cache tuân chuẩn:

1. Nếu response còn fresh và request matching, không có directive khác buộc validation, **có thể reuse**.
2. Nếu response đã stale, **không được reuse** trước khi validated thành công theo quy tắc HTTP.
3. Nếu cache bị mất kết nối với nguồn cần validation, **phải phát error response thích hợp**, không phục vụ bản stale bị cấm. `504 Gateway Timeout` thường là lựa chọn cho trường hợp cache không thể đáp do không liên lạc được upstream, trừ khi mã lỗi khác phù hợp hơn.
4. Một stored entry có thể giữ lại để validation sau khi kết nối khôi phục, nhưng không được dùng sai policy khi chưa validation.
5. Directive không bắt cache phải lưu response; storage vẫn phụ thuộc method, status, `no-store`, `private`, auth, `Vary`, quota và implementation.

### 2.2. Một response còn fresh không cần revalidate chỉ vì must-revalidate

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=300, must-revalidate
ETag: "catalog-v3"

{"version":3}
```

Nếu cache còn matching và current age ~90 giây, entry **có thể fresh HIT**. `must-revalidate` không có nghĩa “mỗi request phải hỏi lại origin”. Điều đó gần với chức năng của response `no-cache`.

Tuy nhiên, nếu **request** có `Cache-Control: no-cache`, ngay cả entry fresh vẫn cần successful validation trước reuse. Phải xem **cả request và response directives**.

### 2.3. Khi TTL hết mà origin vẫn sẵn sàng

Giả sử response fresh trong 60 giây; ở giây 75, cache có ETag `"v5"`:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "v5"
```

Origin xác nhận chưa thay đổi:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:01:15 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "v5"
```

`304` **không có response content**. Cache cập nhật metadata của stored response phù hợp và có thể dùng body cũ sau validation thành công. Không phải tải lại JSON bytes nếu body không đổi.

Nếu content đã đổi, origin có thể gửi `200` cùng representation/ETag mới. Cache xét store/reuse theo policy mới; không giữ stale v5 làm mặc định.

### 2.4. Khi TTL hết nhưng origin lỗi hoặc mất mạng

```text
t=0s    Cache lưu response, max-age=60, must-revalidate
t=45s   GET matching → có thể fresh HIT
t=90s   GET matching → đã stale; phải validation
t=90s   Origin unreachable/timeout
         → Không được serve stale body vì must-revalidate
         → Error response phù hợp, thường 504 khi không liên lạc được
```

Một cache không thể nói “origin đang lỗi, vậy cứ cho client bản cũ để cải thiện uptime” khi điều đó vi phạm `must-revalidate`. Nếu nghiệp vụ muốn **stale-on-error**, phải chọn **policy khác có chủ đích**, chấp nhận hậu quả và không phát directive cấm reuse stale theo cách mâu thuẫn.

### 2.5. HTTP status lỗi không tương đương successful validation

- `304 Not Modified` hợp lệ cho stored representation matching → validation thành công, cache có thể dùng body đã lưu.
- `200 OK` với representation mới → dùng response mới và đánh giá storing; không tự coi stale entry cũ valid.
- `503 Service Unavailable`, timeout, kết nối bị đóng → **không phải** successful validation của old body.
- `401/403` hoặc redirect từ origin → cần xử lý response theo protocol/authorization/redirect semantics, không “dùng body cũ vì origin không trả 304”.
- Error do cache tự tạo khi upstream không thể truy cập → không làm stale body hợp pháp.

### 2.6. Tính bảo thủ của must-revalidate là có chủ đích

`must-revalidate` có thể làm người dùng **thấy lỗi** khi origin gặp sự cố mặc dù edge vẫn còn body cũ. Đó là trade-off có chủ ý: **không trình bày representation đã stale như thể nó còn hợp lệ**. Nếu product thực sự chấp nhận nội dung cũ để duy trì availability, hãy định nghĩa rõ thời gian stale tolerance và policy khác thay vì thêm `must-revalidate` “cho an toàn” rồi cố vượt qua khi lỗi.

## 3. Độ tuổi response: khi nào chính xác là stale?

### 3.1. Freshness lifetime không phải thời gian nằm trong cache

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120, must-revalidate
Age: 50
```

Một cache nhận response đã có `Age: 50` **không được tự tính lại đủ 120 giây từ lúc vừa nhận**. Tuổi response đã được tích lũy ở upstream. Nếu current age khoảng 50 giây, remaining freshness chỉ khoảng 70 giây.

Đối với `must-revalidate`, ranh giới quan trọng là **current_age so với freshness_lifetime**, không phải số phút file nằm trên ổ đĩa của riêng cache hiện tại.

### 3.2. Công thức tuổi khái niệm theo HTTP caching

Các đại lượng:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `request_time` | Thời điểm cache gửi upstream request |
| `response_time` | Thời điểm cache nhận response upstream |
| `date_value` | Timestamp từ `Date` trong response |
| `age_value` | Giá trị `Age` upstream khai báo, tính bằng giây |
| `now` | Thời điểm cache xét reuse |
| `freshness_lifetime` | Tuổi response được coi là fresh theo policy |

Cách HTTP cache ước lượng current age trong mô hình chuẩn:

```text
apparent_age         = max(0, response_time - date_value)
response_delay       = response_time - request_time
corrected_age_value  = age_value + response_delay
corrected_initial_age = max(apparent_age, corrected_age_value)
resident_time        = now - response_time
current_age          = corrected_initial_age + resident_time

fresh (về tuổi)      = current_age < freshness_lifetime
stale                = current_age >= freshness_lifetime
```

Đây là **mô hình minh họa** cho các timestamps hợp lệ; HTTP-date, `Age`, clock skew, metadata không có và round-off có rules/edge cases. Đừng tự viết một production cache chỉ dựa trên phép trừ đơn giản.

### 3.3. Bài tính: TTL 120 giây, upstream Age 50

Giả sử network delays không đáng kể để dễ hiểu:

```text
max-age                120 s
Age tại lúc cache nhận  50 s
Thời gian nằm cache    40 s

current_age ≈ 50 + 40 = 90 s
remaining freshness ≈ 120 - 90 = 30 s
→ Entry có thể còn fresh; must-revalidate chưa bắt buộc.
```

Sau khi cache giữ thêm 31 giây:

```text
current_age ≈ 121 s
→ Stale
→ must-revalidate: phải validate trước reuse.
```

Nếu origin mất mạng, response đã stale **không được serve** dù body còn nguyên.

### 3.4. `Date`, `Expires` và `s-maxage`

Trong các response đủ điều kiện cache:

- `max-age=N` đặt freshness lifetime N giây cho cache áp dụng.
- `s-maxage=N` dành cho **shared cache**, ưu tiên hơn response `max-age`/`Expires` và có semantics revalidation khi stale cho shared cache.
- `Expires` là mốc HTTP-date tuyệt đối khi không có freshness directive ưu tiên.
- Khi không có explicit freshness, heuristic freshness chỉ có thể áp dụng trong điều kiện chuẩn cho phép; không mặc định một TTL duy nhất cho mọi GET.
- `Age` (giây) phản ánh tuổi tích lũy, không đo request latency.

Ví dụ:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300, must-revalidate
Age: 90
```

Browser/private cache có freshness lifetime 60 giây → response đã stale theo tuổi. CDN/shared cache có lifetime 300 giây → có thể còn fresh. `must-revalidate` ràng buộc **mỗi cache khi response stale theo policy applicable của chính cache đó**.

### 3.5. Hai tầng cache, không reset tuổi

```mermaid
sequenceDiagram
    participant O as Origin
    participant S as CDN shield
    participant E as CDN edge
    participant B as Browser
    O-->>S: 200, Date 09:00, max-age=60, s-maxage=300
    Note over S: Lưu ~40 giây
    S-->>E: 200 cached, Age khoảng 40
    Note over E: Lưu thêm ~70 giây
    E-->>B: 200 cached, Age khoảng 110
    Note over B: Browser nhận tuổi ~110 > max-age 60
    Note over E: Shared lifetime 300, entry có thể còn fresh
```

Tầng cache downstream không được “cộng thêm 300 giây” mà quên `Age` từ upstream. Khi shared entry stale, `must-revalidate` (và ràng buộc từ `s-maxage` nếu applicable) yêu cầu validation trước reuse.

### 3.6. Status không chỉ quyết định freshness

Status `200`, `301/308` hoặc `404` có thể có caching semantics trong những điều kiện thích hợp; độ fresh không thể suy ra từ status riêng lẻ. Một cached `404` stale có `must-revalidate` cũng không được phục vụ tùy tiện khi origin unreachable, và redirect stale không được giữ `Location` cũ khi policy buộc validation.

**Freshness calculation đi trước quyết định stale reuse; storage eligibility và variant selection vẫn phải đúng.**

## 4. So sánh `must-revalidate` với `no-cache`, `no-store` và `max-age=0`

Tất cả có thể khiến cache **không được dùng stored response trong một tình huống nào đó**, nhưng nguyên nhân và thời điểm khác nhau.

### 4.1. Bảng so sánh chính

| Response directive | Có được store? | Khi fresh | Khi stale | Origin mất kết nối |
| --- | --- | --- | --- | --- |
| `public, max-age=60` | Có thể | Có thể reuse nếu matching | Cần xét rules; một số trường hợp stale được phép | Có thể có ngoại lệ stale nếu không bị cấm |
| `public, max-age=60, must-revalidate` | Có thể | Có thể reuse nếu matching | **Phải successful validation trước reuse** | **Không serve stale bị cấm**; trả lỗi phù hợp |
| `public, no-cache` | Có thể | **Phải validate trước reuse**, dù còn fresh | Phải validate | Không reuse stored body chưa validated |
| `no-store` | **Không** | Không có stored body hợp lệ | Không có stored body hợp lệ | Không có stored response để fallback |
| `public, max-age=0` | Có thể | Lifetime 0 nên thường không fresh sau khi lưu | Xét stale rules nếu không có must-revalidate | Không mặc nhiên đồng nghĩa `must-revalidate` |
| `private, max-age=60, must-revalidate` | Có thể ở private cache | Private cache có thể fresh HIT | Private cache phải validate | Private cache không serve stale bị cấm |
| `public, s-maxage=300` | Có thể ở shared cache khi đủ điều kiện | Shared lifetime 300 giây | Shared cache chịu ràng buộc revalidation giống proxy-revalidate | Shared cache không tùy tiện serve stale |
| `public, max-age=60, proxy-revalidate` | Có thể | Có thể reuse khi fresh | **Shared cache** phải validate; private cache theo rules khác | Shared cache không được dùng stale bị cấm |

Bảng giả định các điều kiện khác (method/status/URI/`Vary`/Authorization/request headers) phù hợp. **“Có thể store” không có nghĩa cache bắt buộc phải store.**

### 4.2. `no-cache`: validation kể cả khi còn fresh

```http
Cache-Control: public, max-age=600, no-cache
```

Dù current age chỉ 10 giây, cache **vẫn phải successful validation trước reuse** vì `no-cache`. Điều này khác:

```http
Cache-Control: public, max-age=600, must-revalidate
```

Entry ở tuổi 10 giây có thể fresh HIT mà không validation; chỉ sau khi stale mới bị ràng buộc `must-revalidate`.

**Không dùng `must-revalidate` khi ý định “mỗi lượt truy cập đều kiểm tra origin/upstream”**. Để có semantics ấy, cần `no-cache` và validator phù hợp.

### 4.3. `no-store`: cấm storage, khác hoàn toàn reuse

```http
Cache-Control: no-store
```

Một HTTP cache tuân thủ không được lưu response này, nên không tồn tại stored entry của exchange để phục vụ stale hoặc revalidate. `must-revalidate` cho phép lưu body và dùng lại khi fresh; **`no-store` cấm lưu từ đầu**.

Đặt:

```http
Cache-Control: no-store, must-revalidate, max-age=60
```

tạo ý định khó hiểu: cache vẫn phải tôn trọng `no-store`, không có entry hợp lệ để apply must-revalidate. Nên sửa thành một policy ngắn gọn rõ ràng.

### 4.4. `max-age=0`: freshness bằng 0 không tự cấm mọi stale allowance

```http
Cache-Control: public, max-age=0
```

Freshness lifetime bằng 0 khiến response thường stale ngay khi dùng lần sau. Nhưng đây là **giới hạn tuổi**, không tự áp một prohibition đối với mọi tình huống stale được phép theo HTTP rules như `must-revalidate`.

```http
Cache-Control: public, max-age=0, must-revalidate
```

Trong nhiều lần GET sau, cache sẽ cần validation trước reuse. Tuy nhiên **không coi cấu hình này là từ đồng nghĩa tuyệt đối của `no-cache`** vì các directives có scope và semantics độc lập; khi cần “validation trước mọi reuse” nên phát `no-cache` rõ ràng.

### 4.5. `private`: giới hạn cache tier, không làm stale được dùng

```http
Cache-Control: private, max-age=60, must-revalidate
```

- **Shared cache:** unqualified `private` ngăn lưu full response.
- **Browser/private cache:** có thể lưu và dùng fresh response trong giới hạn.
- Khi private stored response stale, `must-revalidate` buộc successful validation trước reuse.
- `private` không tự xóa browser cache khi logout hoặc thay tài khoản.

`private` và `must-revalidate` bổ sung cho nhau: một quyết định **nơi được lưu**, một quyết định **khi nào được dùng lại**.

### 4.6. `must-revalidate` không thay authorization

Một origin không nên trả personalized JSON với:

```http
Cache-Control: public, max-age=60, must-revalidate
```

rồi tin rằng mọi cache sẽ kiểm tra token khi bản cũ stale. **Trước khi stale**, shared cache có thể trả stored body nếu đã được phép lưu và matching theo thiết kế; thiếu identity partition/access control có thể gây cross-user leak ngay lúc fresh. `must-revalidate` không là một biện pháp phân quyền.

## 5. `proxy-revalidate` và `s-maxage`: giới hạn ở shared cache

### 5.1. `proxy-revalidate` là gì?

```http
Cache-Control: public, max-age=60, proxy-revalidate
```

Đây là response directive yêu cầu **shared caches** revalidate khi stale trước khi reuse. `proxy-revalidate` có tác dụng gần với `must-revalidate`, nhưng **phạm vi là shared cache**.

| Directive | Private/browser HTTP cache | Shared/CDN HTTP cache |
| --- | --- | --- |
| `must-revalidate` | Ràng buộc stale reuse | Ràng buộc stale reuse |
| `proxy-revalidate` | Không áp cùng ràng buộc chuyên biệt như shared cache | Ràng buộc stale reuse |
| `s-maxage=N` | Không dùng làm private freshness lifetime | Đặt shared freshness lifetime N và có hiệu lực revalidation khi stale |
| `max-age=N` | Freshness lifetime N khi applicable | Freshness lifetime N nếu không có `s-maxage` ưu tiên |

Nếu một CDN đang nhận `proxy-revalidate` hoặc `s-maxage`, đừng tự cho phục vụ stale chỉ vì private browser cache có thể có một policy khác.

### 5.2. `s-maxage` không chỉ là TTL dài hơn

```http
Cache-Control: public, max-age=30, s-maxage=300
```

- Private/browser cache xét `max-age=30`.
- Shared/CDN cache xét `s-maxage=300`.
- `s-maxage` còn mang **ràng buộc validation khi stale** ở shared caches, tương tự phạm vi của `proxy-revalidate`.
- Tại CDN, khi current age >= 300 giây, không dùng stale response mà chưa successful validation theo restriction áp dụng.

Vì vậy trong shared cache, thêm `proxy-revalidate` khi đã có `s-maxage` thường là **dư thừa về yêu cầu stale revalidation**. Tuy nhiên vẫn phải xét cacheability, methods, authorization và policies khác.

### 5.3. Tình huống browser stale trong khi CDN còn fresh

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300, must-revalidate
Age: 90
ETag: "catalog-v5"
```

- Browser nhận response khoảng 90 giây tuổi: **stale** đối với private max-age 60.
- CDN có thể còn fresh theo shared s-maxage 300.
- Browser cần validation trước khi reuse vì must-revalidate; nó có thể gửi conditional request đến CDN.
- Nếu CDN có stored representation matching và có thể giải quyết conditional request theo HTTP rules, **không nhất thiết phải liên hệ origin**.
- CDN khi còn fresh không vi phạm must-revalidate của chính nó; browser phải đánh giá metadata/validation theo chính sách của browser.

**Không kết luận “must-revalidate luôn phải chạm origin server cuối cùng ở mọi request”**. HTTP cache upstream/intermediary có thể xử lý conditional requests theo các quy tắc riêng nếu có stored representation phù hợp và điều kiện đáp ứng.

### 5.4. Phạm vi ràng buộc không giống quyền riêng tư

`proxy-revalidate` **không phải** `private`. Một response `public, proxy-revalidate` vẫn có thể được CDN lưu nếu đủ điều kiện. `s-maxage` cũng không có nghĩa “chỉ dành cho dữ liệu nội bộ CDN”; nó liên quan khả năng shared caching và freshness, không phải phân loại dữ liệu theo sensitivity.

### 5.5. Authorization: một điểm ít được chú ý

HTTP caching đặt restrictions đặc biệt với responses cho requests chứa `Authorization`. Trong những trường hợp được chuẩn quy định, **`must-revalidate`**, **`public`** hoặc **`s-maxage`** là những directives có thể cho phép shared caching khi các điều kiện còn lại được đáp ứng.

Đây là **cảnh báo bảo mật**: `must-revalidate` không phải một chỉ thị “đảm bảo shared cache không lưu dữ liệu theo token”. Với body theo user/tenant hoặc chứa PII:

- Không tự gắn `public`/`s-maxage` để tăng edge HIT.
- Xem `private` hoặc `no-store` theo độ nhạy và requirement.
- Không coi `Vary: Authorization` là authorization engine.
- Nếu có thiết kế partitioning theo identity, identity phải được xác thực và scope/key phải được kiểm chứng end-to-end.
- Test ít nhất hai users/tenants, logout, token rotation và edge config changes.

Một shared cache đáp đúng revalidation nhưng **sai người nhận** vẫn là sự cố nghiêm trọng.

## 6. Request directives: client muốn nhận stale có được vượt `must-revalidate`?

### 6.1. Request `max-stale`

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=60
```

Client thể hiện rằng nó **có thể chấp nhận** stored response quá fresh giới hạn tối đa 60 giây, nếu HTTP rules và response constraints cho phép. Nhưng request `max-stale` **không override** một response `must-revalidate` đang cấm dùng stale.

Ví dụ:

```text
Response: Cache-Control: public, max-age=120, must-revalidate
current_age: 145 s
staleness:   25 s
Request:     Cache-Control: max-stale=60

→ Dù stale 25 < 60, cache KHÔNG được reuse nếu chưa validation.
```

Nếu response không có constraint cấm stale và các điều kiện khác hợp lệ, `max-stale` có thể cho phép phục vụ stale trong tolerance của client. Cache cũng có thể quyết định không làm vậy.

### 6.2. Request `no-cache`: buộc validation cả khi fresh

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache
```

Dù stored response là:

```http
Cache-Control: public, max-age=300, must-revalidate
```

và current age chỉ 20 giây, request `no-cache` **buộc validation trước reuse**. `must-revalidate` ở response tự nó chưa bắt buộc vì entry còn fresh, nhưng request directive tạo thêm ràng buộc.

### 6.3. Request `min-fresh`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30
```

Client muốn response còn **ít nhất khoảng 30 giây freshness**. Stored response max-age 120 và current age 100 có remaining freshness ~20 giây, nên có thể không thỏa client dù response chưa stale theo origin policy. Cache cần đáp yêu cầu này theo HTTP rules; không tự nới lifetime từ 120 lên 150.

### 6.4. Request `max-age=0`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=0
```

Client ràng buộc tuổi response được chấp nhận. Trong thực tế có thể dẫn tới validation, nhưng **request max-age=0 không phải response must-revalidate** và cũng không tự đổi response headers của origin.

### 6.5. Request `only-if-cached`

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached
```

Client yêu cầu cache không gửi request upstream. Nếu cache **không thể đáp ứng từ stored response một cách hợp lệ**, implementation xử lý directive có thể trả `504 Gateway Timeout` theo rules. Khi stored entry đã stale và `must-revalidate` cấm reuse trước validation, `only-if-cached` **không biến stale body thành hợp lệ**.

### 6.6. Request `no-store` không phải yêu cầu revalidation

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store
```

Request `no-store` cấm lưu request/response của exchange này theo semantics, **không mặc nhiên cùng nghĩa với request `no-cache`**. Nếu mục tiêu là bắt validation trước reuse, cần request no-cache. Cũng không nên coi request no-store là lệnh purge mọi cached entries đã tồn tại.

### 6.7. Kết luận về quyền cho phép stale

**Client có thể bày tỏ chấp nhận stale, nhưng không thể đơn phương vượt một response directive rõ ràng cấm stale.** Tương tự, CDN vendor setting không nên làm `must-revalidate` vô hiệu chỉ vì muốn tăng availability mà không có contract/protocol semantics phù hợp.

## 7. `stale-while-revalidate`, `stale-if-error` và chính sách khi origin lỗi

Đôi khi product muốn **khả dụng hơn** thay vì luôn báo lỗi khi origin không phản hồi. HTTP có các cơ chế cho phép stale reuse có giới hạn trong những điều kiện được xác định, nhưng phải phân biệt chúng với `must-revalidate`.

### 7.1. Stale không tự được phép

Một response stale chỉ có thể được dùng khi có **căn cứ cho phép** trong HTTP/cache policy và không bị directive ràng buộc ngăn cấm. Những bối cảnh có thể liên quan:

- Client gửi `max-stale` và response không có prohibition.
- Origin phát extension `stale-while-revalidate` trong cache hỗ trợ.
- Origin phát extension `stale-if-error` trong điều kiện lỗi được hỗ trợ.
- Một số trường hợp cache disconnected được các rules cho phép **nếu không có explicit prohibition**.
- Vendor-specific policies phải không vượt qua restrictions bắt buộc.

Nếu response mang `must-revalidate` mà đã stale, **không được coi chỉ việc origin lỗi là giấy phép dùng stored body**.

### 7.2. `stale-while-revalidate`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "news-v8"
```

Một cache hỗ trợ có thể, trong một khoảng stale được phép, **phục vụ body cũ** cho request đồng thời thực hiện revalidation cập nhật. Điều này có thể giảm latency cho hot resources khi TTL vừa hết.

Ví dụ timeline lý tưởng:

```text
t=0      Response được tạo, max-age=60
t=40     Fresh: có thể HIT
t=65     Stale 5 s: có thể serve stale theo extension nếu conditions cho phép
          Đồng thời revalidate ở background
t=88     Stale 28 s: vẫn có thể trong window nếu policy/implementation cho phép
t=95     Stale 35 s: vượt window 30 s; không tự phục vụ stale theo extension này
```

`stale-while-revalidate=30` **không biến max-age=60 thành freshness lifetime=90**. Entry ở t=65 vẫn stale; extension có thể cho phép stale response với caveats, không tuyên bố nó mới.

### 7.3. `stale-if-error`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=300
ETag: "article-v8"
```

Một cache hỗ trợ có thể dùng stale response trong khoảng được phép khi gặp điều kiện lỗi phù hợp, giảm mức gián đoạn cho nội dung public chịu stale tốt.

Ví dụ một trang hướng dẫn công khai đã có tuổi 200 giây, `max-age=60` nên stale 140 giây. Nếu origin tạm trả `503` và `stale-if-error=300` áp dụng hợp lệ, có thể dùng stored body. Nhưng nếu policy có prohibition khác, không được suy đơn giản rằng mọi lỗi đều cho phép fallback.

### 7.4. Đừng trộn extension stale với `must-revalidate` rồi tự chọn quyền lợi

Header dễ gây hiểu nhầm:

```http
Cache-Control: public, max-age=60, must-revalidate, stale-if-error=300
```

`must-revalidate` quy định stale response **không được reuse trước successful validation**. `stale-if-error` lại nhắm cho stale reuse khi có lỗi. Khi thiết kế, **không được mặc định extension stale vượt ràng buộc `must-revalidate`**; không dùng cấu hình mâu thuẫn như một cơ chế “vừa bắt buộc validation vừa bỏ qua khi origin lỗi”.

Tương tự:

```http
Cache-Control: public, max-age=60, must-revalidate, stale-while-revalidate=30
```

Không nên hiểu stale-while-revalidate “ghi đè” prohibition của must-revalidate. Nếu business muốn stale grace period, phát policy **nhất quán** và kiểm tra cache implementation, source of truth, outage behavior.

### 7.5. `s-maxage` và stale extensions ở CDN

`s-maxage` dành cho shared cache và có ràng buộc stale revalidation đi kèm. Vì vậy không cấu hình một CDN “luôn serve stale on error” rồi mặc nhiên bỏ qua `s-maxage`/`must-revalidate`. Xem chuẩn semantics và vendor behavior trước khi đưa ra SLA availability dựa trên stale responses.

### 7.6. Ba lựa chọn nghiệp vụ

| Mục tiêu | Policy minh họa | Trade-off |
| --- | --- | --- |
| Không dùng stale khi không xác nhận được | `public, max-age=60, must-revalidate` | Có thể lỗi khi origin downtime |
| Có thể phục vụ stale có giới hạn trong khi refresh | `public, max-age=60, stale-while-revalidate=30` | Có thể trả nội dung cũ trong grace window |
| Có thể phục vụ bản cũ khi origin lỗi và vẫn trong giới hạn | `public, max-age=60, stale-if-error=300` | Tăng availability nhưng data có thể cũ |
| Không lưu response trong HTTP cache | `no-store` | Không có HTTP cached body để fallback |
| Lưu nhưng buộc kiểm tra trước mỗi reuse | `public, no-cache` + validator | Mỗi reuse cần successful validation |

Các policy là ví dụ cho **public data phù hợp**; personalized/sensitive endpoints cần đánh giá riêng. Không chọn stale fallback cho số dư, permission decisions, token validity hoặc checkout charge chỉ để tránh hiển thị lỗi.

### 7.7. Nếu thực sự muốn fail-open, phải công khai contract

Nếu dịch vụ đồng ý “news feed có thể cũ tối đa 5 phút khi origin lỗi”:

1. Ghi rõ **stale tolerance** của nội dung.
2. Chọn response directives **không mâu thuẫn** với hành vi mong muốn.
3. Thử cụ thể `503`, timeout, connection reset, DNS/proxy outage và expired stale window.
4. Xem caching tier nào được phép stale (browser, edge, shield).
5. Theo dõi số requests served stale, tuổi cao nhất và duration của outage.
6. Cung cấp UI/cảnh báo “dữ liệu có thể cũ” khi phù hợp.
7. Không bỏ qua access control, `Vary` hoặc constraints của `Authorization`.
8. Có kế hoạch hết grace period: lỗi, degrade function hoặc nguồn dữ liệu thay thế.

## 8. Các kiểu revalidation và xử lý phản hồi bất thường

### 8.1. Revalidation bằng ETag

Origin có stored representation:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, must-revalidate
ETag: "product-v10"
Content-Type: application/json

{"version":10,"name":"Example"}
```

Khi stale, cache gửi conditional GET:

```http
GET /product/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-v10"
```

Nếu representation không thay đổi:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "product-v10"
Cache-Control: public, max-age=60, must-revalidate
```

Kết quả đúng: cache **cập nhật stored response metadata theo HTTP rules** và dùng body cũ nếu matching, không parse `304` như JSON body.

### 8.2. ETag phải thuộc selected representation

Origin có hai representations theo `Accept-Language`:

```http
Cache-Control: public, max-age=60, must-revalidate
Vary: Accept-Language
Content-Language: vi
ETag: "product-vi-v10"
```

Request `Accept-Language: en` không được lấy body tiếng Việt sau khi validate “theo ETag nào đó”. Cache phải chọn đúng variant theo method/target URI/`Vary` và validator phù hợp.

Với `Accept-Encoding: gzip` và `identity`, việc quản lý coded bytes, ETag và `Vary: Accept-Encoding` cũng cần nhất quán. HTTP/2 HPACK hoặc HTTP/3 QPACK **không** thay thế content coding và không xóa requirement matching.

### 8.3. `Last-Modified` thay ETag

```http
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: public, max-age=60, must-revalidate
```

Khi stale, cache có thể gửi:

```http
GET /public-notes HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT
```

Nếu origin xác nhận chưa đổi, `304` là validation response. `Last-Modified` thường có độ phân giải theo giây, nên có thể không đủ để phân biệt những thay đổi nhanh nếu hệ thống xử lý kém. `ETag` thường biểu diễn version tốt hơn cho nhiều use cases.

Nếu request gửi cả `If-None-Match` và `If-Modified-Since`, server cần tuân **precondition precedence** của HTTP, không đơn giản đánh giá hai điều kiện bằng phép OR tùy ý.

### 8.4. Weak và strong validators

- **Strong ETag** `"v10"`: hữu ích khi strong comparison và byte representation identity là quan trọng.
- **Weak ETag** `W/"v10"`: dùng cho equivalence theo semantics trong những trường hợp HTTP cho phép; không phải bằng chứng mọi bytes giống hệt nhau.
- `If-None-Match` đối với GET/HEAD sử dụng weak comparison theo HTTP rules.
- `If-Range` và partial content có các giới hạn riêng về strong validation.

Một Java lab đơn giản chỉ so string chính xác **không phải conditional HTTP parser production**.

### 8.5. `304` sau validation không có body mới

```mermaid
sequenceDiagram
    participant B as Browser chưa có local body
    participant E as CDN có stale entry
    participant O as Origin
    B->>E: GET /product/42
    E->>O: Conditional GET + If-None-Match v10
    O-->>E: 304 Not Modified, headers
    E->>E: Match stored representation + update metadata
    E-->>B: 200 OK + stored body v10
    Note over B,O: Origin không truyền lại JSON bytes
```

**Origin trả 304 nhưng browser nhìn thấy 200 là hợp lệ** khi browser chưa có stored body mà CDN có. Đó là hai HTTP exchanges khác nhau.

Nếu browser có private stored body, browser có thể nhận `304` từ upstream rồi dùng body local. Không dựa trên status của một hop để suy cache behavior ở hop khác.

### 8.6. Nếu origin gửi `200` mới

Ví dụ ETag chuyển từ `"product-v10"` sang `"product-v11"` và body đổi. Cache phải:

1. Dùng response mới cho exchange hiện tại theo semantics.
2. Đánh giá lại eligibility của response: `no-store`? `private`? status/method/auth?
3. Cập nhật/ghi entry theo đúng cache key/`Vary`/metadata nếu được phép.
4. Không giữ bản v10 làm “đã validated” vì origin vừa nói representation đổi.

### 8.7. Nếu origin trả `500`/`503` hoặc không kết nối được

Cache đang giữ stale response `must-revalidate`. Origin trả lỗi:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Temporarily unavailable"}
```

Response 503 **không phải validation thành công** của body cũ. Cache có thể chuyển tiếp/generate lỗi phù hợp với role của nó và constraints, nhưng **không được lấy stored v10 ra để đáp `200`** khi stale reuse bị must-revalidate cấm.

Nếu không liên lạc được upstream, cache có thể generate `504` hoặc mã lỗi thích hợp theo rules. Không gọi một response 503 “đã validated” chỉ vì upstream có trả byte về.

### 8.8. Nếu revalidation bị redirect hoặc 401

Conditional GET có thể nhận `301/302/307/308` hoặc `401/403` tùy origin/session. Cache cần xử lý response mới theo HTTP/authorization semantics. Nó không được coi tất cả những status khác `304` là lý do dùng stored body.

Một redirect có `Location` tạo **request mới** khi client follow, với target URI/cache key riêng. Một `401 Unauthorized` có thể cho biết credential đã hết hạn; **cached protected content stale không được dùng để vượt lỗi auth**.

### 8.9. Stale partial response và Range

Một cache có thể giữ `206 Partial Content` cho Range requests, nhưng reassembly/validation phải tuân HTTP caching rules để không ghép các byte ranges từ **khác phiên bản representation**.

`If-Range` có yêu cầu validator mạnh phù hợp; không tự dùng weak ETag của v10 và một Range v11 rồi coi file hợp lệ. `must-revalidate` không làm `206` trở nên an toàn nếu validator/Range management sai.

## 9. Timeline tổng hợp: từ fresh HIT đến lỗi khi origin outage

### 9.1. Một response, bốn request

Giả sử:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, must-revalidate
ETag: "catalog-v5"
```

| Lúc GMT | Current age lý tưởng | Origin | Cache nên làm |
| --- | ---: | --- | --- |
| 09:00:10 | ~10 s | Up | Có thể fresh HIT nếu entry matching |
| 09:00:50 | ~50 s | Down | Có thể fresh HIT vì chưa stale và không có request directive khác |
| 09:01:10 | ~70 s | Up, content unchanged | Revalidate → nhận 304 → dùng stored body |
| 09:01:30 | Phụ thuộc metadata sau 304 | Down | Không tự kết luận: phải tính age sau successful validation; nếu fresh có thể HIT, nếu stale thì không serve khi chưa revalidate |

Mốc 09:01:30 **không thể** đơn giản tính là stale 90 giây từ original Date nếu cache đã successful validation ở 09:01:10 và metadata được cập nhật đúng. Tương tự, không được tự cộng thêm “60 giây từ lúc nhìn thấy 304” mà bỏ qua các metadata/timing rules.

### 9.2. Khi response đã stale nhưng có request max-stale

```text
Response: max-age=60, must-revalidate
Current age: 90 s
Request: max-stale=600
Result: Không reuse stale body trước successful validation.
```

Client chấp nhận dữ liệu cũ **không vô hiệu hóa** restriction của origin.

### 9.3. Khi origin không có validator

Cache có stale body nhưng response không có `ETag`/`Last-Modified`. Nó có thể cần gửi GET bình thường để lấy representation mới. `must-revalidate` không bắt buộc origin phát ETag, nhưng **không có validator thì không thể tự tạo một 304 hợp lệ**.

### 9.4. Khi proxy đi qua CDN shield

```text
Browser → CDN edge → CDN shield → Origin
```

Edge stale theo policy, nhưng shield có thể còn fresh và đáp conditional request theo HTTP rules; origin không nhất thiết nhìn thấy mỗi validation từ edge. Cần quan sát **cache tier và hop cụ thể** trước khi nói request có chạm database.

### 9.5. Khi cache chưa từng store response

Nếu CDN trước đó bypass do `no-store`, `private` hoặc quota, một GET mới là MISS. `must-revalidate` trên response cũ không tạo magically stored entry. Cache có thể fetch upstream và trả response mới; không có stored body để serve stale.

### 9.6. Khi client muốn offline snapshot

Nếu business thật sự muốn xem bản cũ ngay cả khi upstream không thể validate, hãy thiết kế **offline snapshot mode riêng** có nhãn age/source rõ ràng, chứ không tuyên bố đó là HTTP cache reuse đáp ứng `must-revalidate`. Với sensitive data, offline storage còn cần encryption, authentication và retention policy riêng.

## 10. Vận hành: cân bằng correctness, availability và hiệu năng

### 10.1. Chi phí khi không được serve stale

Giả sử một public catalog có traffic 2.000 GET/giây. CDN cache response `max-age=60, must-revalidate`:

- Khi fresh: edge có thể trả nhiều HIT, giảm origin load.
- Khi stale: phải validation/fetch trước reuse.
- Khi origin outage kéo dài: cache không có quyền trả stale body vì `must-revalidate`, nên lỗi có thể xuất hiện ở nhiều users.
- Khi origin phục hồi: validators/`304` có thể giảm bytes so với tải lại full JSON, nhưng vẫn tạo upstream validation work.

Không có một policy tối ưu cho cả hai mục tiêu “không bao giờ stale” và “không bao giờ lỗi khi origin unavailable”. **Đây là trade-off, không phải cấu hình CDN tự giải quyết được chỉ bằng tăng hit ratio.**

### 10.2. Request collapsing khi hot key stale

Một edge có hot key `/catalog?lang=vi` hết freshness cùng lúc hàng nghìn requests tới. Nếu cache không gom các validations, origin có thể chịu **thundering herd**.

```mermaid
flowchart TD
    A["Hot cached key"] --> B["Entry trở nên stale"]
    B --> C["Nhiều GET đồng thời"]
    C --> D{"Cache có request collapsing?"}
    D -- "Có" --> E["Gom validation upstream"]
    E --> F["Phân phối response hợp lệ theo kết quả"]
    D -- "Không" --> G["Nhiều conditional GETs"]
    G --> H["Tăng origin load / latency"]
    H --> F
```

Các biện pháp phù hợp:

1. **Request collapsing/coalescing:** gom nhiều requests cho cùng selected representation để chia sẻ kết quả validation hợp lệ.
2. **Origin shield:** giảm số lượt revalidation đi tới origin cuối, nếu cache layers được cấu hình đúng.
3. **Validators hiệu quả:** ETag/Last-Modified không đòi query database đắt hơn việc tạo body khi có thể.
4. **Hạn chế TTL synchronization:** phân tán lifecycle của nhiều keys khi phù hợp với business, không tự ý thay HTTP semantics của một entry.
5. **Scaling/rate control:** chuẩn bị origin chịu revalidation bursts và không trả 304 sai.
6. **Availability policy có chủ đích:** chỉ phục vụ stale khi response policy thực sự cho phép, không bỏ qua `must-revalidate`.

### 10.3. Metric cần tách theo tier

| Metric | Cần đo gì | Dễ nhầm với |
| --- | --- | --- |
| **Fresh HIT ratio** | Tỷ lệ requests được đáp bằng stored body còn fresh | Response status 200 |
| **Stale served ratio** | Tỷ lệ requests phục vụ body quá freshness window khi có quyền | Fresh HIT |
| **Revalidation rate** | Lượt conditional requests đi upstream | CDN MISS full fetch |
| **304 ratio** | Validation result không đổi tại hop cụ thể | Cache HIT tại browser |
| **Origin request offload** | Requests tránh đi origin nhờ cache | Connection reuse |
| **Origin bytes offload** | Body bytes tránh truyền lại | Client–edge bytes |
| **Error rate** | 5xx/timeout khi validation không được | Dữ liệu cũ từ cache |
| **Current age** | Tuổi response lúc xét reuse | Time-to-first-byte |
| **p50/p95/p99 TTFB** | Độ trễ phản hồi theo cache path | Freshness lifetime |
| **Authorization mismatch incidents** | Rủi ro cross-user/tenant | Hit ratio cao |

**Với `must-revalidate`, tỷ lệ stale served sai bằng 0** là mục tiêu tuân thủ; tỷ lệ errors khi origin outage có thể cao hơn một thiết kế cho phép stale fallback.

### 10.4. `Cache-Status` và vendor diagnostics

Một caching proxy có thể phát `Cache-Status` hoặc headers riêng như `X-Cache`/`CF-Cache-Status` để thể hiện HIT, forwarding, TTL hoặc reasons. Nhưng:

- Không phải mọi browser/proxy/CDN hỗ trợ cùng fields.
- Một chain nhiều caches có thể có nhiều hop với trạng thái khác nhau.
- `Age` cho biết tuổi response ước lượng, **không phải** binary HIT/MISS.
- `304` ở origin không có nghĩa browser cũng nhận 304.
- Status `200` ở client có thể là origin response hoặc cached body sau revalidation.

Khi điều tra, ghi **method + target URI + `Vary`/selected variant + current age + origin status + downstream status + cache tier**.

### 10.5. Những loại lỗi cần ghi log

```text
request_id
cache_tier
request_method, target_uri (query đã redact)
selected_variant, vary_fields
origin_response_policy
current_age_seconds, freshness_lifetime_seconds
revalidation_attempted
validator_type, upstream_status
served_fresh | served_stale | validated_304 | fetched_200 | error
origin_request_count, origin_bytes
downstream_status, ttfb_ms
```

**Không log raw `Authorization`, session cookie, signed URL hoặc PII** chỉ để chẩn đoán cache key. Dùng opaque IDs/redaction theo security policy. Một cached `200` đúng TTL nhưng sai identity là sự cố bảo mật, không phải tối ưu thành công.

### 10.6. Hiểu đúng 504 ở cache

Nếu cache có stale entry `must-revalidate` và không thể upstream validation, cache **không được dùng body cũ để trả 200**. Khi không có response nào khác phù hợp, nó có thể cần tạo error, thường `504 Gateway Timeout` trong tình huống không kết nối được; không nên mô tả `504` như một **đáp án duy nhất bắt buộc ở mọi nguyên nhân**.

- Upstream timeout, proxy mất đường đi → `504` thường có ý nghĩa.
- Origin trả `503` thật → có thể chuyển tiếp `503` phù hợp; không coi 503 là validator của old body.
- Access denied vì credential → xử lý `401/403` và authorization rules, không stale fallback.
- Client hủy request → xử lý cancel/connection semantics; không tạo 200 từ stale body để che lỗi.

### 10.7. HTTP connection reuse không phải cached response reuse

Một HTTP/1.1 keep-alive TCP connection có thể gửi GET mới tới origin; HTTP/2 có streams đồng thời; HTTP/3 dùng QUIC. Chúng có thể giảm handshake latency hoặc cải thiện multiplexing, nhưng **không cho phép một HTTP cache vi phạm `must-revalidate`**.

`java.net.http.HttpClient` cũng có thể reuse connection giữa các requests, nhưng nếu chưa triển khai HTTP response caching, **vẫn có network request** khi `send` được gọi.

## 11. Hướng dẫn chẩn đoán khi thấy dữ liệu cũ hoặc lỗi 504

### 11.1. Bảng triệu chứng thực tế

| Hiện tượng | Nguyên nhân cần xét | Kiểm tra trước |
| --- | --- | --- |
| CDN trả body cũ dù `must-revalidate` stale | Cache sai semantics, vendor stale override, `Age`/clock tính sai | Response Cache-Control, Age, cache logs, upstream status |
| Browser thấy 504 dù có cached body | Stored entry đã stale và validation không thể thực hiện | Current age, must-revalidate, network origin |
| Origin trả 304 mà browser thấy 200 | Intermediary giữ body và validated upstream | Origin vs downstream logs |
| CDN revalidate mỗi request dù TTL dài | Response `no-cache` hoặc request `no-cache`, key/validation policy | Cả request và response headers |
| Browser GET mạng khi CDN vẫn fresh | Browser private TTL nhỏ hơn `s-maxage` | `max-age`, `s-maxage`, `Age` |
| Cached `404` không biến mất sau job | Negative caching, invalidation/policy thiếu | 404 Cache-Control, Age, purge |
| Một user thấy profile của người khác | Shared-cache isolation hoặc app cache bug | **Ưu tiên security; bypass/purge** |
| 304 luôn xảy ra dù origin đã đổi data | ETag/Last-Modified logic sai | So origin body/version và validator |
| 5xx tăng đột biến ngay sau TTL | Hot-key stampede, origin unavailable | Revalidation rate, request coalescing |
| Stale data dù Age gần 0 | Application Redis/DB cache cũ | Origin direct và backend source |
| CDN MISS dù response cacheable | `no-store`, `private`, auth, Vary, quota, vendor bypass | Store eligibility và cache logs |
| `Age` không đổi dù qua CDN | Cached header, rounding hoặc vendor behavior | Actual cache status, Date, timing |

### 11.2. Quy trình điều tra sáu bước

1. **Xác định đúng resource:** method + scheme/authority/path/query, response status, `Vary` và selected representation.
2. **Đọc policy response được lưu:** `max-age`/`s-maxage`/`Expires`/`must-revalidate`/`no-cache`/`private`/`no-store`. Không chỉ xem origin response **hiện tại** nếu edge còn metadata cũ.
3. **Tính current age:** `Date`, `Age`, timing và residence time; xác định fresh/stale ở đúng cache tier.
4. **Xem request directives:** `no-cache`, `max-age=0`, `min-fresh`, `max-stale`, `only-if-cached` có ảnh hưởng không?
5. **Theo dõi validation:** cache có gửi `If-None-Match`/`If-Modified-Since` lên đúng upstream? Nhận `304`/`200`/5xx/timeout?
6. **Đối chiếu kết quả:** downstream response có đúng policy không? Có serve stale bị cấm hay lỗi session/tenant/validator?

### 11.3. Phân biệt lỗi HTTP caching và lỗi dữ liệu nguồn

```text
Browser private HTTP cache
    ↓
CDN edge/shared HTTP cache
    ↓
Origin HTTP handler
    ↓
Application in-memory/Redis cache
    ↓
Database/replica
```

Nếu origin tạo một `200` “mới” từ Redis đang stale, response `Date` gần hiện tại nhưng **dữ liệu nghiệp vụ cũ**. `must-revalidate` chỉ ràng buộc HTTP cache reuse, không làm Redis invalidate hoặc chọn replica mới nhất.

### 11.4. Khi production đang outage

Đừng tự tắt `must-revalidate` ở CDN để chữa mọi 504 nếu business chưa chấp nhận stale; điều đó có thể phát giá/quyền truy cập/dữ liệu giao dịch cũ. Tốt hơn:

- Xác định class dữ liệu nào có stale tolerance.
- Nếu có policy response trước đó cấm stale, xử lý outage theo contract đúng.
- Khôi phục upstream, scale validators hoặc chuyển traffic sang origin hợp lệ.
- Quan sát error rate, retry surge, origin readiness.
- Nếu thay chính sách cho các responses **tương lai**, nhớ rằng stored entries cũ có thể vẫn mang headers cũ.
- Với rủi ro cross-user/tenant, ưu tiên bypass/purge và điều tra scope, không dùng stale fallback.

## 12. Thực hành với curl và Browser DevTools

### 12.1. Đọc response Cache-Control, Date, Age và ETag

Khi kiểm tra một endpoint **được phép truy cập**, trước tiên đọc headers:

**Linux/macOS:**

```bash
# GET cả headers và body.
curl -i https://example.com/

# HEAD thật, không phải GET rồi ẩn body.
curl -I https://example.com/

# Theo dõi HTTP version, status, TTFB và thời gian tổng.
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

`example.com` chỉ là domain ví dụ, **không bảo đảm** trả `must-revalidate`, `ETag` hay `Age`. Để có kết quả kiểm chứng được, dùng local Java lab ở mục tiếp theo hoặc một staging CDN do bạn quản trị.

### 12.2. Phải đọc Cache-Control của cả request và response

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/

curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: max-stale=60' \
  https://example.com/
```

Các headers trên là **request directives**, không thay đổi `Cache-Control` của response một cách tự động.

Nếu response còn fresh với `must-revalidate`, request `no-cache` vẫn có thể buộc validation. Nếu response stale với `must-revalidate`, request `max-stale=60` không hợp thức hóa việc serve stale trước validation.

### 12.3. Conditional GET bằng tay

Khi biết ETag thật của selected representation:

```bash
curl -i -H 'If-None-Match: "article-v1"' \
  https://example.com/article
```

Nếu endpoint tồn tại và ETag đúng, origin có thể trả `304`. Nhưng **curl thông thường không tự có persistent HTTP response cache giữa các lần gọi độc lập**. Gửi ETag bằng tay chỉ thử conditional protocol, không chứng minh cache đã store, HIT hoặc reuse body.

### 12.4. DevTools trên browser

1. Chọn một public URL có response `max-age` + `must-revalidate` hoặc chọn staging CDN tương đương.
2. Mở Network; **tắt “Disable cache”** khi muốn quan sát caching bình thường.
3. Lần tải đầu, ghi `Cache-Control`, `Date`, `Age`, `ETag`, `Vary`, response status và transferred bytes.
4. Tải lại khi response còn fresh với một normal fetch/revisit thích hợp; phân biệt local HIT, request mạng và reload directives.
5. Đợi qua freshness lifetime, kiểm tra conditional request và `304`/`200`.
6. Dùng một staging origin controllable để mô phỏng timeout/outage; xác định cache có phục vụ stale bị cấm không.
7. Nếu có CDN, đối chiếu `Cache-Status`/vendor fields với origin logs, không chỉ nhìn DevTools status.
8. Thử nhiều `Accept-Language`/encoding variants để tránh matching nhầm.
9. Với data nhạy cảm, chỉ dùng **tài khoản/tenant giả lập**, không thu real tokens/PII trong screenshots.

### 12.5. HEAD có thể đi đường khác GET

`curl -I` gửi **HEAD**, nên browser/proxy có thể xử lý khác GET. Không dùng duy nhất kết quả HEAD để chứng minh CDN có hoặc không có stored body GET. Một cached HEAD response có semantics để update metadata GET cache trong những điều kiện phù hợp, nhưng không bao giờ tự tạo JSON GET body từ HEAD.

### 12.6. Không suy HIT từ response nhanh

`curl` báo `time_starttransfer=0.020` giây không chứng minh cache HIT. Origin trên localhost cũng có thể trả rất nhanh; HTTP/2 multiplexing hoặc HTTP/3 connection reuse cũng giảm timing nhưng không tái sử dụng response.

## 13. Lab Java: origin thay dữ liệu hoặc tạm ngừng để thử revalidation

Lab dùng JDK 11+ `com.sun.net.httpserver.HttpServer`, bind duy nhất `127.0.0.1:8098`. Nó cung cấp:

- `GET /article`: public response `Cache-Control: public, max-age=5, must-revalidate` + ETag và `Vary: Accept-Language`.
- `POST /control/version-up`: tăng version và đổi ETag/body.
- `POST /control/offline-on`: chuyển origin giả lập sang trả `503` đối với GET `/article`.
- `POST /control/offline-off`: origin trở lại hoạt động.
- Các control routes trả `no-store` và chỉ dùng để điều khiển lab.

**Giới hạn bắt buộc:** Lab là **origin**, không phải một HTTP caching proxy. Nó **không tự implement cache lookup/store/reuse/current_age**. Muốn quan sát một cache thật sự quyết định không serve stale và trả lỗi, cần **đặt một caching proxy staging được phép kiểm thử** trước lab. Chỉ gọi curl trực tiếp không chứng minh browser/CDN tuân `must-revalidate`.

### 13.1. Tạo `MustRevalidateLab.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class MustRevalidateLab {
    private static final AtomicInteger VERSION =
            new AtomicInteger(1);
    private static final AtomicInteger REQUESTS =
            new AtomicInteger();
    private static final AtomicBoolean UNAVAILABLE =
            new AtomicBoolean(false);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8098), 0);
        server.createContext("/article", MustRevalidateLab::article);
        server.createContext("/control/", MustRevalidateLab::control);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab: http://127.0.0.1:8098");
    }

    private static void article(HttpExchange x)
            throws IOException {
        int count = REQUESTS.incrementAndGet();
        x.getResponseHeaders().set(
                "X-Lab-Origin-Count", Integer.toString(count));

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            if (UNAVAILABLE.get()) {
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 503,
                        "{\"error\":\"origin_unavailable_demo\"}");
                System.out.println("503 /article request#" + count);
                return;
            }

            String preferred = x.getRequestHeaders()
                    .getFirst("Accept-Language");
            boolean vi = preferred != null
                    && preferred.toLowerCase(Locale.ROOT)
                            .startsWith("vi");
            String language = vi ? "vi" : "en";
            int version = VERSION.get();
            String etag = "\"article-" + language +
                    "-v" + version + "\"";

            x.getResponseHeaders().set(
                    "Cache-Control",
                    "public, max-age=5, must-revalidate");
            x.getResponseHeaders().set(
                    "Vary", "Accept-Language");
            x.getResponseHeaders().set(
                    "Content-Language", language);
            x.getResponseHeaders().set("ETag", etag);

            String condition = x.getRequestHeaders()
                    .getFirst("If-None-Match");
            if (etag.equals(condition)) {
                x.sendResponseHeaders(304, -1);
                System.out.println("304 /article " + etag);
                return;
            }

            String json = "{\"language\":\"" + language +
                    "\",\"version\":" + version +
                    ",\"message\":\"demo\"}";
            sendJson(x, 200, json);
            System.out.println("200 /article " + etag);
        } finally {
            x.close();
        }
    }

    private static void control(HttpExchange x)
            throws IOException {
        try {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");

            if (!"POST".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "POST");
                sendJson(x, 405, "{\"error\":\"post_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/control/version-up":
                    int v = VERSION.incrementAndGet();
                    sendJson(x, 200,
                            "{\"new_version\":" + v + "}");
                    break;
                case "/control/offline-on":
                    UNAVAILABLE.set(true);
                    sendJson(x, 200,
                            "{\"origin_available\":false}");
                    break;
                case "/control/offline-off":
                    UNAVAILABLE.set(false);
                    sendJson(x, 200,
                            "{\"origin_available\":true}");
                    break;
                default:
                    sendJson(x, 404,
                            "{\"error\":\"unknown_control\"}");
            }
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

### 13.2. Biên dịch và khởi động

Tạo file `MustRevalidateLab.java` trong **thư mục thực hành riêng**:

```bash
javac MustRevalidateLab.java
java MustRevalidateLab
```

JDK cần module `jdk.httpserver`; trong môi trường module đặc thù có thể thêm `--add-modules jdk.httpserver` khi compile/run. Nếu port 8098 đã dùng, đổi source và URLs thử. Chạy trong terminal, dừng bằng `Ctrl+C`.

### 13.3. Những giới hạn của lab phải hiểu

1. Không có persistent storage hoặc HTTP cache lookup; mỗi curl trực tiếp tới lab là một **origin request mới**.
2. `X-Lab-Origin-Count` chỉ đếm origin GET; cached responses ở một proxy thật có thể replay giá trị đếm cũ.
3. `Accept-Language` chỉ kiểm tra prefix vi, **không parse đầy đủ q-values/regional locales**. Không dùng parser này trong production.
4. `If-None-Match` chỉ so **một ETag string chính xác**; không hỗ trợ lists, `*`, weak comparison hay conditional precedence đầy đủ.
5. ETag phân biệt **version và language** theo mô hình demo; khi body đổi, ETag đổi.
6. Khi UNAVAILABLE, origin trả **503**, không giả lập network timeout; 503 vẫn là **unsuccessful validation**.
7. Control operations dùng **POST** thay vì GET để tránh giả sử unsafe mutation là safe/cacheable.
8. Control endpoints **không có authentication production**: chỉ bind loopback, không cho bất kỳ hệ thống nào trên Internet truy cập.
9. Không có TLS, CSRF defense, rate limiting, production error handling, concurrency cap hoặc authentication trong lab.
10. `304` được gửi không content; code không tự merge metadata vào stored entry vì server không phải HTTP cache.
11. `Content-Length` được tính theo số byte UTF-8, không theo số ký tự.
12. `Date` có thể do server/framework sinh; origin lab không tự phát `Age` vì nó **không phải caching intermediary**.

## 14. Thực hành trên Java lab: thử 200, 304, v2 và outage

Giả sử `MustRevalidateLab` đang chạy ở `127.0.0.1:8098`. Các lệnh thay đổi **chỉ state trong RAM của lab**, không thao tác hệ thống production.

### 14.1. Lần đầu: response mới 200

**Linux/macOS:**

```bash
curl -i -H 'Accept-Language: vi' \
  http://127.0.0.1:8098/article
```

**Windows PowerShell:**

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=5, must-revalidate
Vary: Accept-Language
Content-Language: vi
ETag: "article-vi-v1"
Content-Type: application/json; charset=utf-8

{"language":"vi","version":1,"message":"demo"}
```

Các headers khác, chữ hoa/thường hoặc thứ tự có thể khác do Java HttpServer. Đây là **response policy từ origin**, chưa phải bằng chứng một cache đã store.

### 14.2. Conditional GET matching ETag

```bash
curl -i \
  -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

Kỳ vọng status `304 Not Modified`, vẫn có ETag/policy, **không có JSON body**. Curl tự gửi ETag theo lệnh chứ không lấy từ một persistent response cache.

### 14.3. Đổi selected representation

```bash
curl -i -H 'Accept-Language: en' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

Server chọn en, ETag `"article-en-v1"`, nên trả `200` với body en. `Vary: Accept-Language` yêu cầu cache phân biệt response variants.

### 14.4. Tăng version để thử response 200 mới

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/version-up

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v1"' \
  http://127.0.0.1:8098/article
```

Origin đã tăng lên v2. Conditional GET dùng ETag v1 **không match**, nên nhận `200` với body v2, ETag `"article-vi-v2"`. Cache stale phải nhận representation mới thay vì coi v1 đã validated.

### 14.5. Bật giả lập lỗi origin 503

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-on

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v2"' \
  http://127.0.0.1:8098/article
```

Origin trả `503 Service Unavailable`, `Cache-Control: no-store`. **503 không phải successful validation**. Nếu một caching proxy trước origin đang có stale v2 với `must-revalidate`, nó **không được serve stale v2 như response 200**. Proxy có thể chuyển tiếp lỗi 503, hoặc tạo lỗi thích hợp theo tình trạng; trường hợp unreachable/timeout thường liên quan 504.

### 14.6. Khôi phục và xác nhận 304

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-off

curl -i -H 'Accept-Language: vi' \
  -H 'If-None-Match: "article-vi-v2"' \
  http://127.0.0.1:8098/article
```

Origin hoạt động lại, v2 không đổi, nên có thể trả `304`. Trong caching proxy có stored body matching, successful validation cho phép cập nhật metadata và reuse theo rules.

### 14.7. Lệnh tương đương PowerShell

```powershell
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
curl.exe -i -H "Accept-Language: vi" -H 'If-None-Match: "article-vi-v1"' "http://127.0.0.1:8098/article"
curl.exe -i -X POST "http://127.0.0.1:8098/control/version-up"
curl.exe -i -X POST "http://127.0.0.1:8098/control/offline-on"
curl.exe -i -H "Accept-Language: vi" "http://127.0.0.1:8098/article"
curl.exe -i -X POST "http://127.0.0.1:8098/control/offline-off"
```

PowerShell dùng `curl.exe` thay `curl` khi `curl` là alias. Các control URLs chỉ là local demo, **không sao chép vào production**.

### 14.8. Muốn kiểm chứng một cache thật

Nếu có caching proxy staging được phép thử trước lab:

1. Xác minh proxy tuân origin `Cache-Control`, không có rule “serve stale always” trái `must-revalidate`.
2. GET lần đầu, quan sát MISS/forward origin.
3. GET khi entry còn fresh khoảng 5 giây, quan sát fresh HIT theo proxy telemetry.
4. Đợi entry stale và GET lần nữa; quan sát revalidation với ETag.
5. Bump version ở origin rồi revalidate; expected `200` mới.
6. Khi proxy giữ **stale stored body**, bật outage; thử GET và kiểm tra **không có stale 200**.
7. Gửi request `max-stale=600`; nó không override `must-revalidate`.
8. Kiểm tra `Age` khi có nhiều cache tiers; không reset tuổi.
9. Xác nhận error response không được lưu trái policy.
10. Đối chiếu origin logs và proxy `Cache-Status`/vendor diagnostics.

**curl trực tiếp luôn tới origin lab**, nên không thể tự chứng minh browser/CDN đã tuân `must-revalidate` chỉ từ chuỗi 200/304/503.

### 14.9. Phân biệt kết quả của lab

| Quan sát | Chứng minh | Không chứng minh |
| --- | --- | --- |
| `200` có `must-revalidate` | Origin phát policy | CDN đã store |
| Curl thứ hai trả `304` | Parser ETag demo xác nhận unchanged | Curl có stored response body |
| `200` mới sau version-up | Validator đổi khi body đổi | Tất cả caches đã invalidated |
| `503` trong outage | Origin giả lập lỗi | Cache đã fail closed |
| Origin counter tăng | Java handler nhận request | Số MISS ở mọi cache tiers |
| Thời gian GET thấp | Local origin phản hồi nhanh | Fresh HTTP response cache HIT |

## 15. Java HttpClient: validation thất bại thì không giả trả stale thành công

`java.net.http.HttpClient` của JDK có thể tái sử dụng network connections, nhưng **không tự tạo persistent HTTP response cache đầy đủ** khi gọi `send`. Ví dụ này tự giữ một body và ETag trong biến Java, thực hiện conditional GET rồi chỉ dùng body cũ khi nhận `304`.

### 15.1. Tạo `ManualMustRevalidateClient.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualMustRevalidateClient {
    private static final URI ARTICLE = URI.create(
            "http://127.0.0.1:8098/article");

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpResponse<String> initial = client.send(
                request(null), HttpResponse.BodyHandlers.ofString());

        if (initial.statusCode() != 200) {
            throw new IllegalStateException(
                    "Initial fetch must be 200, got " +
                    initial.statusCode());
        }

        String storedBody = initial.body();
        String storedEtag = initial.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("Initial: " + storedBody);
        System.out.println("ETag: " + storedEtag);
        System.out.println("Policy: " +
                initial.headers()
                       .firstValue("Cache-Control").orElse("(none)"));

        // Mô phỏng client có lý do cần validate.
        // Chưa tính current_age như HTTP cache production.
        HttpResponse<String> validation = client.send(
                request(storedEtag),
                HttpResponse.BodyHandlers.ofString());

        if (validation.statusCode() == 304) {
            System.out.println("Validated unchanged body:");
            System.out.println(storedBody);
        } else if (validation.statusCode() == 200) {
            storedBody = validation.body();
            storedEtag = validation.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("New body:");
            System.out.println(storedBody);
        } else {
            System.out.println("Validation unsuccessful: " +
                    validation.statusCode());
            System.out.println(
                    "Do not serve old body as fresh or validated");
        }
    }

    private static HttpRequest request(String etag) {
        HttpRequest.Builder builder =
                HttpRequest.newBuilder(ARTICLE)
                        .timeout(Duration.ofSeconds(5))
                        .header("Accept-Language", "vi")
                        .GET();

        if (etag != null) {
            builder.header("If-None-Match", etag);
        }
        return builder.build();
    }
}
```

Chạy sau khi Java origin lab hoạt động:

```bash
javac ManualMustRevalidateClient.java
java ManualMustRevalidateClient
```

Khi origin bình thường và version chưa đổi, response thứ hai là `304`, chương trình in lại `storedBody`. Đây là **application-held variable**, không phải HTTP cache đã được implement.

### 15.2. Mô phỏng revalidation failure với origin 503

Để thử nhánh lỗi trong cùng một chương trình, cần bật origin outage **giữa** initial fetch và validation. Ví dụ, trong thư mục thực hành, bổ sung một bước chờ người dùng vào Java client trước câu lệnh `client.send(request(storedEtag), ...)`; trong terminal khác chạy:

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-on
```

Sau đó tiếp tục Java client để nó nhận `503`. Nhánh `else` **không in body cũ như response thành công**. Cuối cùng đưa lab về trạng thái bình thường:

```bash
curl -i -X POST \
  http://127.0.0.1:8098/control/offline-off
```

Nếu không bổ sung bước chờ, chương trình thường hoàn thành hai GET quá nhanh để bạn bật outage giữa chúng. Đừng khẳng định ví dụ mặc định sẽ tự thể hiện nhánh `503`.

### 15.3. Chưa phải production HTTP cache

Đoạn client **không** implement:

- Store eligibility theo method/status và request/response `Cache-Control`.
- Primary key method + target URI, secondary `Vary`/selected representation.
- Private/shared cache partitions, `Authorization`, tenant isolation.
- `Date`/`Age` và corrected age/timing logic.
- Freshness lifetime `max-age`/`s-maxage`/`Expires`/heuristics.
- `must-revalidate`/`proxy-revalidate`/`no-cache`/stale extensions đầy đủ.
- Response `304` metadata merging theo HTTP rules.
- Weak/strong ETag, lists, `If-Range` và partial responses `206`.
- Concurrent requests, request collapsing, eviction, persistence, limits.
- Origin 503/504, disconnect, redirects, retry/cancel/error handling đầy đủ.

Ví dụ chỉ minh họa một nguyên tắc: **khi đã quyết định validation là bắt buộc, không biến thất bại thành reuse body cũ**. Khi cần production caching, ưu tiên implementation đã được kiểm thử đúng chuẩn và cấu hình dữ liệu/quyền cẩn thận.

### 15.4. Hai request nhanh không có nghĩa body cache

Cùng `HttpClient` có thể reuse connection HTTP/1.1 hoặc HTTP/2, giảm network overhead, nhưng mỗi `client.send(...)` vẫn gửi một request. Không nhầm **connection reuse**, **application-held body**, **private HTTP response cache** và **shared CDN cache**.

## 16. Case study: must-revalidate trong hệ thống thật

### 16.1. Origin timeout khi response đã stale

CDN giữ `public, max-age=60, must-revalidate`; current age 95 giây và origin không liên lạc được.

**Phân tích:** Không được dùng stale body làm response `200` nếu chưa successful validation. Cache phải trả lỗi thích hợp, thường 504 trong tình huống unreachable/timeout.

### 16.2. Origin down nhưng cached response vẫn fresh

Entry có current age 30 giây, `max-age=60, must-revalidate`; request không buộc validation khác.

**Phân tích:** Có thể fresh HIT nếu matching/eligibility đầy đủ. `must-revalidate` chỉ kích hoạt restriction khi **stale**; không buộc network request ở mọi GET.

### 16.3. Client gửi `max-stale=600`

Response stale 20 giây và mang `must-revalidate`.

**Phân tích:** Request max-stale không override prohibition. Cache vẫn phải validation thành công trước reuse.

### 16.4. Dùng must-revalidate thay `no-cache`

Team muốn mỗi request kiểm tra catalog mới, nhưng phát `max-age=600, must-revalidate`.

**Phân tích:** Trong 600 giây fresh, cache có thể reuse mà không validate. Muốn validation trước **mỗi reuse** thì cần `no-cache`.

### 16.5. Dùng `max-age=0` thay must-revalidate

Team muốn cấm mọi stale reuse nhưng chỉ phát `max-age=0`.

**Phân tích:** Freshness lifetime bằng 0 không tự bao gồm tất cả restrictions của `must-revalidate`. Phải chọn directive theo semantics mong muốn.

### 16.6. Origin đổi data nhưng giữ ETag

Cache gửi ETag v5, origin đã tạo v6 nhưng trả `304`.

**Phân tích:** Validator bug có thể làm cache giữ body sai dù revalidation đã xảy ra. Cần kiểm thử origin ETag/versioning.

### 16.7. CDN “serve stale on any 5xx”

Proxy đang giữ stale entry `must-revalidate` và vendor override cố trả stale `200` sau origin `503`.

**Phân tích:** Không tuân ràng buộc nếu prohibition áp dụng. Đổi policy nhất quán hoặc disable override, không xem stale fallback này mặc nhiên hợp lệ.

### 16.8. Origin 304, browser 200

CDN revalidate stale entry, nhận `304` rồi trả `200` body cho browser chưa có bản sao.

**Phân tích:** Hợp lệ vì hai HTTP exchanges khác nhau; 304 không chứa content, cache dùng stored body matching.

### 16.9. Browser stale trong khi CDN còn fresh

Response `max-age=30, s-maxage=300, must-revalidate` với `Age: 90`.

**Phân tích:** Browser stale theo 30 giây; CDN có thể fresh theo 300 giây. Browser conditional request có thể được CDN xử lý theo HTTP rules mà không chạm origin cuối.

### 16.10. User profile được public-cache cùng must-revalidate

Origin phát `public, max-age=60, must-revalidate` cho `/me` theo bearer token.

**Phân tích:** Must-revalidate không chặn storage hoặc làm authorization. Cần `private/no-store` và đúng identity scope; cache leak khi entry fresh vẫn có thể xảy ra.

### 16.11. Cached `404` che file vừa tạo

Một `404` đã được lưu và còn fresh, dù resource đã xuất hiện tại origin.

**Phân tích:** Must-revalidate không yêu cầu validation **trong freshness window**. Dùng TTL, invalidation hoặc `no-cache` theo workflow.

### 16.12. Cached redirect 308 đã stale

CDN có `308 Location: /old-target` và must-revalidate, origin unreachable.

**Phân tích:** Không được serve stale redirect nếu chưa validation. Redirect response cũng có cache semantics; không xem Location cũ mãi là đúng.

### 16.13. Trộn stale-if-error với must-revalidate

Response phát `max-age=60, must-revalidate, stale-if-error=300`.

**Phân tích:** Không tự coi extension stale override explicit prohibition. Cần policy nhất quán và xác minh implementation/semantics thay vì hy vọng cả hai mục tiêu trái nhau cùng đúng.

### 16.14. Offline snapshot của trình duyệt

Browser có stored body stale nhưng không thể validate.

**Phân tích:** Không được HTTP reuse trái must-revalidate. Ứng dụng offline riêng có thể hiển thị bản cũ với nhãn source/age, nhưng phải quản lý data/security riêng.

### 16.15. Cache key bỏ query page

CDN dùng entry `/catalog?page=1` để trả `?page=2` rồi validation với wrong ETag.

**Phân tích:** Trước khi xét freshness, phải matching method + target URI + `Vary`. Validation không hợp thức hóa response sai resource.

### 16.16. Tiếng Việt và tiếng Anh bị trộn

Origin có `Vary: Accept-Language`, proxy chọn body vi cho request en.

**Phân tích:** Sai variant matching; sửa `Vary`/custom key, purge và kiểm tra ETag theo representation.

### 16.17. CDN shield còn fresh, edge đã stale

Edge gửi conditional request tới shield. Shield có stored representation thích hợp, còn fresh.

**Phân tích:** Origin cuối không nhất thiết nhận request. Quan sát từng hop thay vì khẳng định mọi validation phải vào database.

### 16.18. Cache vẫn giữ stale body trên SSD

Team thấy stale response còn trên disk và cho là vi phạm must-revalidate.

**Phân tích:** Directive không cấm giữ stale entry để validation; nó cấm **reuse trước successful validation**. Storage retention khác freshness.

### 16.19. `only-if-cached` gặp entry stale

Client cấm cache forward upstream nhưng cached entry stale và mang must-revalidate.

**Phân tích:** Không thể serve stale bị cấm. Cache có thể trả lỗi, thường 504 trong trường hợp không thể đáp yêu cầu bằng cache hợp lệ.

### 16.20. Redis stale nhưng HTTP Date mới

Origin tạo `200` mới từ Redis chưa invalidated; response `Date` hiện tại, `must-revalidate` hợp lệ.

**Phân tích:** Directive không kiểm soát data freshness của Redis, DB replicas hoặc app caches. Cần xử lý consistency tầng nghiệp vụ.

### 16.21. 304 cho gzip variant bị dùng cho identity bytes

Cache không matching `Vary: Accept-Encoding`, ETag/strong validator quản lý sai giữa coded representations.

**Phân tích:** Revalidation sai representation có thể tạo body hỏng. Phải áp caching/ETag/content-coding/Range semantics đúng.

### 16.22. 504 còn tồn tại sau khi origin phục hồi

Một proxy/vendored application cache giữ error status ngoài ý muốn, khiến người dùng tiếp tục nhận lỗi.

**Phân tích:** Kiểm tra HTTP error caching policy, CDN defaults, browser local cache và actual origin health. Không mặc định mọi 504 có thể cache lâu như public content.

### 16.23. Hot key hết TTL gây stampede

Hàng nghìn requests đồng thời buộc validation khi `must-revalidate` stale.

**Phân tích:** Dùng request collapsing, origin shield, efficient validators và capacity planning mà vẫn tuân nghĩa “validate trước reuse”.

### 16.24. HTTP/3 nhanh nhưng không có cache HIT

Client dùng QUIC đến edge, stale entry được validated upstream rồi trả nhanh.

**Phân tích:** HTTP version/connection reuse và response cache reuse khác nhau. Cần cache telemetry và origin correlation, không suy từ TTFB thấp.

## 17. Câu hỏi tự kiểm tra và đáp án

### Câu 1. `must-revalidate` có cấm HTTP cache lưu body không?

**Không.** Cache có thể store nếu đủ điều kiện; directive cấm **reuse stale response trước successful validation**.

### Câu 2. Response còn fresh có `must-revalidate` có phải hỏi origin ở mỗi GET?

**Không.** Có thể fresh HIT nếu URI/`Vary` matching và không có request/response directive khác buộc validation.

### Câu 3. Khi nào `must-revalidate` thực sự ràng buộc?

Khi selected stored response đã **stale** theo applicable freshness policy của cache và có yêu cầu reuse.

### Câu 4. Entry stale còn body trên disk, origin down: cache có thể trả `200` body cũ?

**Không** nếu `must-revalidate` có hiệu lực và chưa successful validation.

### Câu 5. Khi origin unreachable, cache luôn bắt buộc dùng đúng status 504?

**Không tuyệt đối.** Nó phải trả lỗi phù hợp thay vì stale body bị cấm; `504` thường thích hợp cho cache không thể liên lạc upstream, trừ khi status khác phù hợp hơn.

### Câu 6. Origin trả `503` có tính là validation thành công?

**Không.** `503` là lỗi, không xác nhận stored representation unchanged.

### Câu 7. `304 Not Modified` có JSON body mới không?

**Không.** Cache dùng stored body matching rồi cập nhật metadata theo validation rules.

### Câu 8. Origin trả 304 nhưng browser nhận 200 là sai?

**Không.** CDN có thể validated upstream rồi trả stored body `200` downstream; hai exchanges khác nhau.

### Câu 9. `must-revalidate` khác `no-cache` ra sao?

`must-revalidate` buộc successful validation **khi stale**; `no-cache` yêu cầu validation **trước mỗi reuse**, kể cả khi còn fresh.

### Câu 10. `must-revalidate` khác `no-store` ra sao?

`no-store` ngăn HTTP cache **lưu** response; `must-revalidate` cho lưu nhưng giới hạn **reuse stale**.

### Câu 11. `max-age=0` có nghĩa hoàn toàn giống must-revalidate?

**Không.** `max-age=0` đặt freshness lifetime bằng 0; không tự mang mọi restrictions của `must-revalidate`.

### Câu 12. `proxy-revalidate` áp dụng ở cache tier nào?

Nó ràng buộc stale reuse **shared caches**. `must-revalidate` ràng buộc cả private và shared caches khi applicable.

### Câu 13. `s-maxage=N` có chỉ là TTL dài hơn cho CDN?

**Không chỉ TTL.** Nó đặt shared freshness lifetime và mang giới hạn stale revalidation tương tự `proxy-revalidate` ở shared caches.

### Câu 14. Browser nhận `Age: 90` với `max-age=60, s-maxage=300` có fresh không?

**Không** theo private freshness lifetime 60 giây, dù shared CDN có thể còn fresh theo s-maxage 300.

### Câu 15. Cache downstream có reset Age về 0 khi vừa nhận response từ CDN upstream?

**Không.** Tuổi response tích lũy qua hops và resident time; không khởi động TTL lại từ đầu.

### Câu 16. Request `max-stale=600` có override response must-revalidate?

**Không.** Client stale tolerance không vượt explicit prohibition của origin.

### Câu 17. Request `no-cache` có buộc validation khi response `must-revalidate` còn fresh?

**Có.** Request directive có ràng buộc riêng cho request này.

### Câu 18. Request `only-if-cached` gặp stale entry must-revalidate có thể phục vụ body cũ?

**Không** nếu chưa validation. Cache không thể forward upstream theo request, nên cần xử lý không thể đáp ứng, thường bằng lỗi phù hợp.

### Câu 19. `stale-if-error` có được coi mặc nhiên ghi đè must-revalidate?

**Không.** Không thiết kế hoặc đọc các directives mâu thuẫn như vậy. Muốn fail-open cần policy nhất quán và kiểm tra semantics.

### Câu 20. `stale-while-revalidate=30` có biến max-age=60 thành lifetime 90 giây fresh?

**Không.** Response sau 60 giây là stale; extension chỉ có thể cho phục vụ stale trong window khi được phép.

### Câu 21. Với `Vary: Accept-Language`, có thể revalidate vi rồi trả en?

**Không.** Phải matching selected representation đúng theo `Vary` và validator.

### Câu 22. HTTP/3 có thay meaning must-revalidate?

**Không.** HTTP caching semantics giữ nguyên qua HTTP/1.1, HTTP/2 và HTTP/3.

### Câu 23. Có ETag trên response là cache bắt buộc có stored body?

**Không.** ETag chỉ là validator; cache có thể chưa lưu hoặc đã evict, và `no-store` có thể cấm lưu.

### Câu 24. Origin trả fresh `200` nhưng body lấy từ Redis cũ, must-revalidate có sửa được không?

**Không.** Directive quản lý HTTP response reuse, không tự làm application/Redis cache hoặc DB nhất quán.

### Câu 25. Vì sao revalidation khi origin lỗi có thể gây p99 spike?

Hot entries stale cùng lúc, nhiều requests phải hỏi upstream, có thể tạo stampede/timeout. Cần request collapsing, shield, validators và capacity phù hợp.

### Câu 26. `must-revalidate` có bảo vệ user data nếu response `public` và CDN key sai không?

**Không.** Revalidation không làm authorization và không phân tách identities. Personalized data cần scope/policy/authorization đúng.

## 18. Checklist vận hành và thiết kế

### 18.1. Trước khi phát `must-revalidate`

1. **Business need:** Sau khi hết fresh, dữ liệu có bắt buộc được xác nhận mới được dùng không?
2. **Outage behavior:** Product có chấp nhận users thấy `503/504` nếu origin không reachable không?
3. **TTL:** `max-age`/`s-maxage` phù hợp stale tolerance và latency không?
4. **Cache tier:** Browser/private, CDN/shared hay caching proxy nào thực thi policy?
5. **Authorization:** Có token/cookie/tenant data không? Response có thực sự shared-safe không?
6. **Storage:** `no-store`/`private`/method/status có ngăn storing ở tier mong muốn không?
7. **Key:** Method, target URI, host/query và `Vary` có đúng không?
8. **Validators:** ETag/Last-Modified thay đổi đúng theo representation và content coding không?
9. **304 handling:** Cache có merge metadata cho đúng stored response không?
10. **Origin failure:** 503, timeout, unreachable, retry và circuit-breaker được xử lý thế nào?
11. **Stale extensions:** Có cấu hình nào mâu thuẫn hoặc cố override explicit prohibition không?
12. **Operational load:** Có request collapsing, origin shield và validation capacity cho hot keys không?
13. **Monitoring:** Có log fresh HIT, revalidation, 304, stale served, errors và upstream bytes không?
14. **Rollout:** Đã thử trên staging nhiều status/method/language/tenants chưa?
15. **Rollback:** Khi policy gây lỗi tăng, có thay đổi được contract an toàn thay vì tắt kiểm tra bừa bãi không?

### 18.2. Khi thấy cache trả stale body sai

1. Xác minh response từ **cache tier cụ thể** mang `must-revalidate` hoặc `s-maxage/proxy-revalidate`.
2. Tính **current_age**, không chỉ thời gian file lưu tại edge.
3. Ghi request method, URI, query, `Vary`, Authorization context.
4. Kiểm tra request `Cache-Control: max-stale/no-cache`.
5. Xem có validation thành công thật không (304 matching hoặc response mới).
6. Xem `Cache-Status`/vendor logs có stale-on-error override không.
7. Kiểm tra shield/edge policy đồng nhất, không reset Age.
8. Nếu có rò rỉ user/tenant, **bypass/purge và điều tra scope ngay**.
9. Không log raw PII/token để chứng minh key collision.
10. Thêm tests regression cho stale/outage path sau sửa.

### 18.3. Khi `must-revalidate` gây quá nhiều errors

1. Response đã stale hay user thực tế bị request no-cache buộc validation?
2. Origin đang 503/timeout hay validator service lỗi?
3. CDN có thể request-collapse thay vì hàng nghìn upstream GETs không?
4. Có ETag hiệu quả để origin trả 304 rẻ không?
5. Có khả năng chuyển sang origin khác hợp lệ mà giữ cùng representation contract không?
6. Browser, CDN edge và shield có TTL riêng đang hoạt động đúng không?
7. Data type có thật sự cần fail-closed khi stale không?
8. Nếu chấp nhận stale-on-error, có approval/business contract và policy mới nhất quán không?
9. Trước khi đổi `must-revalidate`, đã cân nhắc ảnh hưởng response **đã lưu với metadata cũ** chưa?
10. Sau rollout, errors/p95/p99/bytes/offload có cải thiện mà không có stale mismatch hoặc data leak không?

### 18.4. Test matrix staging tối thiểu

| Tình huống | Dự kiến với `max-age=60, must-revalidate` |
| --- | --- |
| Entry fresh, correct URI/Vary | Có thể serve ngay |
| Entry fresh, request `no-cache` | Phải validation trước reuse |
| Entry stale, origin trả 304 matching | Update metadata, dùng stored body |
| Entry stale, origin trả 200 mới | Dùng representation mới, xét store lại |
| Entry stale, origin trả 503 | Không serve stale body bị cấm |
| Entry stale, upstream timeout | Không serve stale body bị cấm; lỗi phù hợp |
| Entry stale, request `max-stale=3600` | Vẫn phải successful validation |
| Entry stale, request `only-if-cached` | Không reuse trái policy, có thể lỗi |
| Same URI, khác `Accept-Language` | Chỉ selected variant matching |
| Same path, khác query page | Không gộp sai target URI |
| Private user A/B | Không cross-user cache reuse |
| CDN shield fresh, edge stale | Edge có thể validation qua upstream tier theo rules |
| Origin stored body absent | MISS/fetch, không có body để revalidate |
| Response `no-store` | Không được tạo stored entry |
| Origin tạo 304 sai ETag | Test phải phát hiện validator bug |

### 18.5. Bảng chọn policy ngắn

| Mục tiêu | Hướng nên cân nhắc |
| --- | --- |
| Fresh HIT trong một thời gian, **không stale khi không validate được** | `max-age=N, must-revalidate` |
| Store body nhưng validate trước mọi reuse | `no-cache` + validator |
| Không lưu trong HTTP cache | `no-store` |
| Chỉ private browser được lưu | `private`, kết hợp freshness/validation cần thiết |
| Shared cache có freshness riêng và stale restriction | `s-maxage=N` |
| Shared cache cấm stale nhưng private theo rules riêng | `proxy-revalidate` |
| Public data có thể stale ngắn trong lúc refresh | `stale-while-revalidate` khi không có prohibition khác và cache hỗ trợ |
| Public data có thể stale khi origin lỗi | `stale-if-error` khi phù hợp, không mâu thuẫn restrictions |
| Dữ liệu account/permission/financial nhạy cảm | `private/no-store` và authorization/security contract riêng |

## 19. Tổng kết: đã stale thì phải xác nhận lại

**`Cache-Control: must-revalidate` không cấm HTTP cache lưu response.** Cache có thể lưu body, headers và validators; khi entry còn fresh và request/representation phù hợp, nó có thể phục vụ fresh HIT. Nhưng **ngay khi entry trở thành stale, cache không được dùng response cũ để đáp request khác trước khi successful validation**.

Nếu origin trả `304` hợp lệ, cache có thể giữ body và cập nhật metadata. Nếu origin trả representation mới `200`, cache xử lý nội dung mới. Nếu origin `503`, timeout hoặc unreachable, **không được biến stale body bị cấm thành response thành công**; một lỗi HTTP phù hợp, thường `504` trong trường hợp không liên lạc upstream, sẽ phản ánh rằng validation không thể thực hiện.

Những nguyên tắc quan trọng:

- **Freshness** được tính bằng current age và freshness lifetime, không reset `Age` qua mỗi hop.
- **`no-cache`** buộc validation trước mọi reuse; **`must-revalidate`** chỉ ràng buộc khi stale; **`no-store`** cấm HTTP storage.
- **`max-age=0`** không tự là must-revalidate; **`proxy-revalidate`** là restriction cho shared caches; **`s-maxage`** có shared TTL và stale revalidation semantics.
- **Request `max-stale` không override `must-revalidate`**; extension stale không được mặc nhiên vượt explicit prohibition.
- **ETag/`304`** chỉ có ích nếu cache đã giữ đúng stored representation; `304` không mang response content.
- **`Vary`, URI và authorization** phải đúng trước khi xét reuse; revalidation không thay access control.
- **HTTP/1.1, HTTP/2 và HTTP/3** không thay ngữ nghĩa stale/revalidation dù transport khác nhau.
- **Origin uptime, request collapsing và validation performance** là các vấn đề vận hành cần thiết kế phù hợp policy.
- **Availability và correctness có trade-off rõ ràng**: nếu sản phẩm cần stale fallback, hãy chọn policy nhất quán cho dữ liệu thật sự chịu stale, thay vì lờ `must-revalidate`.

Khi nhìn thấy một cached response đã cũ, hãy hỏi: **“Nó stale ở cache tier nào?”, “Có directive nào cấm reuse trước validation?”, “Có successful validation cho đúng representation hay chưa?”**. Trả lời đủ ba câu hỏi sẽ giúp bạn xử lý HTTP caching khi origin chậm hoặc lỗi mà vẫn giữ đúng ngữ nghĩa request–response và phạm vi dữ liệu.
