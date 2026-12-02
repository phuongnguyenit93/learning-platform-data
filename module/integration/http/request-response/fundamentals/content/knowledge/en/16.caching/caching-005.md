# Cache-Control: max-age, s-maxage và thời gian còn mới

Một server trả danh mục sản phẩm với:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Content-Type: application/json
ETag: "catalog-v12"

{"version":12,"items":[]}
```

Nếu browser tải lại danh mục sau một phút, có phải nó cần hỏi origin? Nếu CDN đã giữ response hai phút, có phải browser vừa nhận qua CDN vẫn được coi là có **60 giây mới nguyên**? Nếu giá sản phẩm thay đổi ở giây thứ 20, server có phải lập tức phát lại body mới cho mọi client?

Muốn trả lời đúng, cần tách **thời gian còn mới của stored response** (*freshness*) và **tuổi thực tế của response** (*current age*). `Cache-Control: max-age` và `s-maxage` không đếm ngược từ lần đọc cuối của mỗi người dùng. Chúng đặt **freshness lifetime**, còn cache dùng `Date`, `Age` và thời gian lưu để quyết định response có còn được phép tái sử dụng mà chưa revalidate hay không.

Bài thuộc chương **Bộ nhớ đệm**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình HTTP request–response qua URL, method, status code, header, body và các phiên bản HTTP/1.1–HTTP/3, freshness quyết định browser/CDN có thể trả representation đã lưu mà tránh network hoặc tránh origin processing. Đề tài trực tiếp: **“Cache-Control: max-age, s-maxage và thời gian còn mới”**.

**Sau bài học, bạn có thể:**

1. Phân biệt **response `max-age`**, **response `s-maxage`** và **request `max-age`**.
2. Tính và lý giải **freshness lifetime**, **current age** và **remaining freshness** qua `Date`, `Age`, `Expires`.
3. Giải thích vì sao **browser (private cache)** và **CDN (shared cache)** có thể có thời gian fresh khác nhau cho cùng một response.
4. Phân biệt **fresh HIT**, **stale**, **revalidation bằng ETag/304**, **MISS**, **stale được phép** và **không được lưu**.
5. Hiểu tương tác giữa `max-age`/`s-maxage` với `no-cache`, `no-store`, `private`, `must-revalidate`, `immutable` và request directives.
6. Đọc được các ví dụ nhiều HTTP hops, tính tuổi khi upstream response đã lưu 90 giây và tránh “reset TTL” sai.
7. Dùng `curl`/DevTools và lab Java tự chứa để kiểm tra headers, thời gian và conditional requests mà không nhầm `304` là cache HIT.
8. Đặt freshness phù hợp business correctness, bảo mật user/tenant và giảm tải origin.

## 1. Freshness là gì và khác gì thời gian lưu trữ?

### 1.1. Hai đồng hồ khác nhau

Một HTTP cache có thể giữ một stored response trong bộ nhớ/disk, nhưng **không phải lúc nào cũng được dùng ngay**.

- **Freshness lifetime:** khoảng tuổi mà response được coi là đủ mới theo policy áp dụng. Ví dụ `max-age=120` quy định 120 giây tính theo **tuổi response**.
- **Current age:** tuổi ước lượng của stored response **ở thời điểm quyết định reuse**. Tuổi này tích lũy qua upstream caches, thời gian vận chuyển và thời gian nằm trong cache hiện tại.
- **Remaining freshness:** phần tuổi còn lại trước khi response hết fresh, thường có thể hình dung `freshness_lifetime - current_age`.
- **Storage retention:** cache có thể vẫn giữ một stale response để revalidate; nó cũng có thể evict một fresh response do hết quota. Thời gian lưu trên disk **không phải** freshness lifetime.
- **Origin freshness/data actuality:** tình trạng thật tại database/origin có thể thay đổi **trước khi** cache entry hết fresh. HTTP freshness là **chính sách chấp nhận dùng bản trước**, không chứng minh dữ liệu origin chưa đổi.

Ví dụ response ở cache được phép fresh 120 giây nhưng đã có tuổi 80 giây thì remaining freshness **xấp xỉ 40 giây**, không phải “120 giây kể từ lần người dùng vừa nhận”.

### 1.2. Fresh, stale, validated, evicted

| Trạng thái | Mô tả | Cache có được đáp request ngay không? |
| --- | --- | --- |
| **Fresh** | Current age nằm trong freshness lifetime thích hợp | Có thể, nếu entry matching và không bị directive buộc validation |
| **Stale** | Current age đã chạm/vượt giới hạn freshness | Thường phải revalidate/fetch mới; ngoại lệ stale chỉ khi được cho phép |
| **Validated** | Cache vừa kiểm tra một stored response bằng conditional request hợp lệ | Có thể dùng stored body nếu `304` phù hợp và đáp các điều kiện khác |
| **Evicted** | Entry bị xóa khỏi storage do quota/purge/policy | Không có stored response để reuse |
| **Not stored** | Policy như `no-store` hoặc điều kiện khác không cho lưu | Không tồn tại cache HIT hợp lệ từ entry đó |
| **Bypassed** | Cache bỏ qua lookup/storage theo rule/request | Request đi upstream; không suy body không cacheable |

**Fresh không đủ để reuse** nếu `Vary`/URI không khớp hoặc `no-cache` yêu cầu validation. **Stale không có nghĩa entry đã bị xóa**.

### 1.3. Browser và CDN cùng thấy một response

```mermaid
flowchart LR
    B["Browser / private HTTP cache"] -->|"MISS hoặc cần validation"| E["CDN edge / shared HTTP cache"]
    E -->|"MISS hoặc cần validation"| O["Origin server"]
    O --> DB[("Data source")]
    B -. "Fresh local HIT" .-> B
    E -. "Fresh shared HIT" .-> E
    O -->|"Cache-Control: max-age=60, s-maxage=300"| E
    E -->|"Age + stored response"| B
```

Với một public catalog:

- Browser có thể áp **`max-age=60`**.
- CDN có thể áp **`s-maxage=300`**.
- Browser fresh local HIT có thể tránh HTTP request mạng cho tài nguyên đó.
- CDN fresh shared HIT vẫn trả HTTP response về browser, nhưng không cần gọi origin.
- CDN giữ entry càng lâu thì **`Age` của response trả xuống browser càng lớn**. Browser không có quyền tự biến response ấy thành mới tạo.

### 1.4. Không nhầm freshness với kết nối HTTP

HTTP/1.1 có persistent TCP connections; HTTP/2 multiplex requests trên TCP/TLS; HTTP/3 dùng QUIC/UDP streams. Những cơ chế ấy có thể giảm handshake và vận chuyển, nhưng **không đổi nghĩa `max-age`/`s-maxage`**.

- **Connection reuse:** vẫn có thể gửi GET mới tới origin, chỉ tiết kiệm tạo connection.
- **Response reuse:** một HTTP cache dùng lại representation đã lưu, có thể bỏ origin request.
- **Application/Redis cache:** app nhận HTTP request rồi lấy dữ liệu từ RAM/Redis; không đồng nghĩa browser/CDN HTTP cache HIT.

Khi đo độ trễ, cần ghi rõ **cache tier** và **upstream request có thật sự xảy ra không**, không chỉ thấy GET thứ hai nhanh hơn.

## 2. Response `max-age`: độ tuổi tối đa ở cache phù hợp

### 2.1. Cú pháp và đơn vị

```http
Cache-Control: max-age=120
```

Ở **response**, `max-age=N` đặt freshness lifetime là **N giây** theo quy tắc tuổi của HTTP. Ví dụ:

| Header response | Định hướng hành vi khi các điều kiện khác cho phép |
| --- | --- |
| `max-age=0` | Response không có khoảng fresh hữu ích; muốn reuse thường cần validation |
| `max-age=30` | Fresh trong khoảng tuổi 30 giây |
| `max-age=120` | Fresh trong khoảng tuổi 120 giây |
| `max-age=3600` | Fresh trong khoảng tuổi một giờ |
| `max-age=86400` | Fresh trong khoảng tuổi một ngày |

Các ví dụ trên không có nghĩa cache **bắt buộc phải lưu** response hoặc origin cam kết representation sẽ không đổi. `max-age` là freshness directive, không thay thế method/status cacheability, `Vary`, `Authorization`, storage policy hay invalidation.

### 2.2. Một GET public với max-age

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=120
Content-Type: application/json
ETag: "catalog-v12"

{"version":12,"items":[]}
```

Nếu browser nhận khi response vừa tạo, không có đáng kể transfer delay và entry còn fresh, một GET matching sau khoảng 20 giây **có thể** là browser local HIT. Sau 125 giây, entry thường stale và browser cần validation hoặc fetch mới.

**Chú ý:** client nhấn reload/hard reload có thể gửi request directives buộc revalidation dù entry còn fresh. `max-age=120` không bắt buộc mọi browser phải bỏ qua reload request.

### 2.3. `max-age=0` khác `no-cache`

Ví dụ:

```http
Cache-Control: public, max-age=0
ETag: "catalog-v12"
```

Cache có thể lưu response, nhưng vì freshness lifetime bằng 0, entry sẽ không đủ fresh cho những lần reuse về sau; thường cần revalidate trước khi dùng.

```http
Cache-Control: public, no-cache
ETag: "catalog-v12"
```

`no-cache` ở **response** trực tiếp yêu cầu cache **không dùng stored response để đáp request sau nếu chưa validation thành công**, kể cả nếu một freshness directive khác cho thấy entry vẫn fresh.

Trong thực tế cả hai có thể dẫn tới conditional GET, nhưng **chúng không có semantics đồng nhất**. Đừng dùng hai header như từ đồng nghĩa ở mọi tình huống, đặc biệt khi xét request directives, thời gian tính tuổi và stale handling.

### 2.4. `max-age` không đảm bảo server giữ dữ liệu y nguyên

Catalog cập nhật giá ở giây thứ 25 nhưng CDN/browser còn response `max-age=120`. Một cache tuân thủ policy có thể tiếp tục phục vụ bản trước cho đến khi nó stale hoặc có invalidation/validation phù hợp.

Điều đó không tự là “cache bug”: **freshness contract có thể không phù hợp business contract**. Cần phân biệt:

- Nội dung **chịu stale** được (ảnh, bài giới thiệu, catalog để xem).
- Nội dung **cần chính xác ngay** (giá dùng để charge, số dư, quyền truy cập, trạng thái giao dịch ràng buộc).
- Dữ liệu có **read-your-writes requirement** khi client vừa thay đổi tài nguyên và phải đọc lại bản mới.

Nếu không chấp nhận stale trong khoảng policy, cần chọn TTL ngắn, `no-cache`/revalidation, `no-store`, purge/versioned URLs hoặc cơ chế consistency khác theo ngữ cảnh.

## 3. Response `s-maxage`: freshness riêng cho shared cache

### 3.1. Chữ “s” đại diện shared

```http
Cache-Control: public, max-age=60, s-maxage=300
```

`s-maxage=N` là **response directive dành cho shared caches** như CDN hoặc caching proxy. Khi áp dụng, nó **ưu tiên hơn `max-age` và `Expires`** để xác định freshness lifetime ở shared cache. Với private/browser cache, `s-maxage` **không đặt freshness lifetime**; browser dùng những rules applicable khác, thường là `max-age` trong ví dụ này.

| Cache tier | Freshness directive áp dụng trong ví dụ |
| --- | --- |
| Browser/private HTTP cache | `max-age=60` |
| CDN/shared HTTP cache | `s-maxage=300` |
| Origin application data cache | Không tự chịu các directives này; có contract/cache riêng |

Nếu `s-maxage` có mặt mà không có `max-age`, browser **không được coi `s-maxage` là TTL của mình**; nó xét các chỉ thị còn lại, `Expires` hoặc heuristic freshness khi được phép. Ví dụ `public, s-maxage=600` **không hứa browser fresh 600 giây**.

### 3.2. Chọn hai TTL theo hai nhu cầu khác nhau

Ví dụ CDN muốn phục vụ public catalog gần người dùng trong 10 phút để giảm origin load; browser nên kiểm tra mới hơn sau 1 phút:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=600
Vary: Accept-Language
ETag: "catalog-vi-v12"
Content-Language: vi

{"title":"Danh mục"}
```

Sau 90 giây:

- **CDN** có thể còn fresh theo `s-maxage=600`.
- **Browser** không thể coi bản 90 giây tuổi là fresh theo `max-age=60`.
- Browser có thể gửi conditional GET đến CDN.
- CDN có thể xử lý request theo stored response của nó khi HTTP semantics cho phép, **không nhất thiết phải gọi origin**.
- Nếu CDN forward revalidation tới origin và nhận `304`, CDN có thể giữ body, update metadata rồi trả `200` với content cho browser chưa có bản cũ.

Không nhầm “browser revalidate” với “origin luôn được gọi”. Một cache ở giữa có thể chính là upstream hợp lệ cho trao đổi bên dưới.

### 3.3. `s-maxage` còn có ràng buộc revalidation cho shared cache

`s-maxage` không chỉ là một TTL override. Theo HTTP caching, với shared caches nó còn có các tác dụng liên quan **yêu cầu revalidation khi stale**, tương tự những hạn chế liên quan `proxy-revalidate` trong phạm vi áp dụng.

Ngoài ra, với các điều kiện khác được đáp ứng, **`s-maxage` thuộc nhóm response directives có thể cho phép shared caching cho một request mang `Authorization`** theo các quy tắc của HTTP. Đây là điều **rất quan trọng về bảo mật**:

- Đừng gắn `s-maxage` vào JSON theo bearer token chỉ để “cho CDN giữ lâu hơn” nếu response không thật sự được phép dùng chung.
- `Authorization` không tự là partition key đủ an toàn cho mọi CDN.
- Với profile, order, balance, kết quả theo user, ưu tiên `private` hoặc `no-store` theo dữ liệu và hợp đồng.
- Nếu có thiết kế cache shared cho dữ liệu theo tenant/user, phải chứng minh key, quyền, token handling, invalidation và edge policy đúng end-to-end.

**Đừng hiểu `s-maxage` là “cache CDN lâu hơn nhưng tuyệt đối không ảnh hưởng chính sách caching của authorized requests”.**

### 3.4. So sánh các chính sách điển hình

| Response header | Browser/private cache | Shared/CDN cache |
| --- | --- | --- |
| `public, max-age=120` | Freshness 120 giây | Freshness 120 giây nếu applicable |
| `public, max-age=60, s-maxage=600` | Freshness 60 giây | Freshness 600 giây |
| `public, s-maxage=600` | Không lấy 600 làm private TTL; xét directive/heuristics khác | Freshness 600 giây |
| `private, max-age=60` | Có thể lưu/fresh 60 giây | Không được lưu full private response |
| `no-store` | Không lưu response trong HTTP cache | Không lưu response trong HTTP cache |
| `no-cache, max-age=300` | Có thể lưu, phải validate trước reuse | Có thể lưu nếu policy cho phép, phải validate trước reuse |
| `public, max-age=0, s-maxage=300` | Thường cần validation khi reuse | Có thể fresh 300 giây |
| `public, max-age=300, s-maxage=0` | Có thể fresh 300 giây | Shared entry không có thời gian fresh hữu ích |

Bảng giả định method/status/cacheability và các ràng buộc khác đều phù hợp. **Có thể cache** không có nghĩa cache implementation đã lưu, cũng không có nghĩa được reuse ngay khi `Vary`/URI không khớp.
## 4. `Date`, `Age` và phép tính current age

Một freshness lifetime chỉ có nghĩa khi biết response đã tồn tại bao lâu. HTTP caching mô tả một cách ước lượng **tuổi response** gồm thời gian trước khi cache nhận, thời gian truyền và thời gian ở trong cache.

### 4.1. `Date` là HTTP-date, `Age` tính bằng giây

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
Content-Type: application/json

{"version":12}
```

- `Date` cho biết thời điểm liên quan đến việc tạo message theo semantics HTTP; định dạng là **HTTP-date dùng GMT**, không phải múi giờ địa phương.
- `Age: 90` cho biết **tuổi ước lượng tính bằng giây** của response theo thông tin cache.
- `Age` không phải “90 ms TTFB”, không phải thời gian chạy DB query và không tự là “chắc chắn cache HIT tại hop vừa xét”.
- Một response qua **nhiều shared caches** có thể đến với `Age` đã phản ánh tuổi từ upstream. Cache downstream cần **không xóa tuổi này** khi gửi tiếp.
- `Age` có thể bị thiếu hoặc bị điều chỉnh bởi implementation/intermediaries; phân tích thực tế phải kết hợp `Date`, timing và logs.

### 4.2. Bốn thời điểm và sáu đại lượng

Để hình dung thuật toán tính `current_age`, đặt:

| Ký hiệu | Nghĩa | Dữ liệu đến từ đâu? |
| --- | --- | --- |
| `request_time` | Thời điểm cache bắt đầu gửi request đi upstream | Clock của cache |
| `response_time` | Thời điểm cache nhận response upstream | Clock của cache |
| `now` | Thời điểm cache đang xét reuse | Clock của cache |
| `date_value` | `Date` của response, nếu có | Response metadata |
| `age_value` | Giá trị `Age` của response, nếu có, mặc định theo rules | Response metadata |
| `freshness_lifetime` | Khoảng tuổi còn fresh theo policy | `s-maxage`/`max-age`/`Expires`/heuristics |

Theo mô hình thuật toán tuổi trong HTTP caching, các đại lượng được tính theo thứ tự:

```text
apparent_age = max(0, response_time - date_value)

response_delay = response_time - request_time

corrected_age_value = age_value + response_delay

corrected_initial_age =
    max(apparent_age, corrected_age_value)

resident_time = now - response_time

current_age = corrected_initial_age + resident_time
```

Mô hình trên giả định đã có giá trị `Date`/`Age` theo cách cache xử lý chuẩn; những trường hợp metadata thiếu, clock skew hoặc message framing lỗi đòi hỏi implementation tuân đầy đủ HTTP, không nên tự viết một bộ cache production chỉ từ công thức minh họa.

**Vì sao cộng response delay?** Một response có thể mất thời gian đi từ upstream tới cache. `Age` mà upstream cung cấp phản ánh thông tin nó biết ở thời điểm gửi, nên cache downstream còn phải tính khoảng request–response và thời gian nó tự giữ entry.

### 4.3. Bài toán số 1 — origin mới, một cache local

Giả sử:

```text
request_time  = 09:00:00.000
response_time = 09:00:00.120
Date          = 09:00:00.000
Age           = 0
now           = 09:00:20.120
max-age       = 60
```

Để minh họa, giả sử `Date` có độ phân giải đủ gần các thời điểm này (HTTP-date trên wire chỉ thể hiện giây):

```text
apparent_age        = 0.120 s
response_delay      = 0.120 s
corrected_age_value = 0.120 s
corrected_initial_age = 0.120 s
resident_time       = 20.000 s
current_age         ≈ 20.120 s

freshness_lifetime  = 60 s
remaining_freshness ≈ 39.880 s
```

Nếu entry còn matching và không bị `no-cache` hay điều kiện khác buộc validation, cache **có thể** dùng representation lúc này.

**Lưu ý độ chính xác:** Wire `Date` theo giây, còn `request_time`/`response_time` từ clock có thể phân giải cao hơn; vì vậy phép tính chi tiết chỉ là minh họa. Không dựa vào chênh lệch vài millisecond để xác định một HTTP cache thực “đúng/sai” mà chưa xem toàn bộ timestamp handling.

### 4.4. Bài toán số 2 — CDN đã giữ 90 giây trước khi browser nhận

Origin phát `Cache-Control: public, max-age=60, s-maxage=300`. CDN nhận response gần lúc tạo và sau 90 giây trả xuống browser:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
Age: 90
ETag: "catalog-v12"

{"version":12}
```

Khi browser nhận:

- **Tuổi response ít nhất xấp xỉ 90 giây**, cộng timing/downstream delays.
- **Browser freshness lifetime 60 giây**, nên entry **không fresh** đối với browser theo `max-age`.
- **CDN freshness lifetime 300 giây**, nên entry **có thể còn fresh tại CDN**.
- Browser có thể giữ body để revalidate, nhưng **không được coi fresh thêm 60 giây từ lúc vừa tải**.

Đây là điểm rất dễ nhầm:

```text
Sai: Browser vừa nhận → reset max-age=60 → fresh thêm 60 s

Đúng: Browser xét current_age≈90 s;
      max-age=60 s; entry đã stale theo private policy.
```

### 4.5. Bài toán số 3 — hai caches nối tiếp

Giả sử origin → CDN tầng 1 → regional proxy tầng 2 → browser.

```mermaid
sequenceDiagram
    participant O as Origin
    participant C1 as CDN shield
    participant C2 as CDN edge
    participant B as Browser
    O-->>C1: 200, Date 09:00, max-age=60, s-maxage=300
    Note over C1: Giữ response 40 s
    C1-->>C2: Cached body, Age khoảng 40
    Note over C2: Giữ tiếp 50 s
    C2-->>B: Cached body, Age khoảng 90
    Note over B: Browser xét tuổi ~90, không reset 60
```

Tầng 2 **không có thêm 300 giây từ lúc nhận** nếu `s-maxage=300` là lifetime trên current age. Nó phải kế thừa tuổi đã có. Nếu cả hai tầng còn fresh theo policy, mỗi tầng có thể trả HIT theo ngữ nghĩa; nhưng **tổng thời gian tuổi được tích lũy**.

### 4.6. Phép trừ remaining freshness có giới hạn

Để dự đoán tương đối:

```text
remaining_freshness ≈ freshness_lifetime - current_age
```

Nếu `current_age >= freshness_lifetime`, response stale. Nếu remaining freshness gần 0, cache có thể phải validate ở request kế tiếp. Nhưng phép trừ không thay được:

- Request directives như `no-cache`, `max-age`, `min-fresh`.
- Response directives `no-cache`, `must-revalidate`.
- Matching theo `Vary`/URI và authentication.
- Exceptional stale policies.
- HTTP clock/timing rules, age calculations, stale warnings/metadata.

**Tính fresh là điều kiện cần cho một fresh HIT; nó không luôn là điều kiện đủ để reuse.**

## 5. Thứ tự ưu tiên freshness: `s-maxage`, `max-age`, `Expires` và heuristics

### 5.1. Thuật toán chọn freshness lifetime

Khi xác định freshness lifetime cho một response đủ điều kiện lưu, mô hình quyết định:

```mermaid
flowchart TD
    A["Response đã đủ điều kiện cache"] --> B{"Đây là shared cache và có s-maxage hợp lệ?"}
    B -- "Có" --> S["freshness_lifetime = s-maxage"]
    B -- "Không" --> C{"Có max-age hợp lệ?"}
    C -- "Có" --> M["freshness_lifetime = max-age"]
    C -- "Không" --> D{"Có Expires hợp lệ?"}
    D -- "Có" --> E["freshness_lifetime từ Expires và Date theo rules"]
    D -- "Không" --> H["Có thể dùng heuristic freshness khi status/context cho phép"]
    S --> Q["So current_age với freshness_lifetime"]
    M --> Q
    E --> Q
    H --> Q
```

Đây là thứ tự khái niệm cho explicit/heuristic freshness, không phải toàn bộ quy trình cacheability. Cache vẫn phải kiểm tra `no-store`/`private`, method/status, `Authorization` và `Vary`; không được tự tạo stored response chỉ vì thấy `Expires`.

### 5.2. `Expires`: absolute HTTP-date

Trước khi `Cache-Control: max-age` phổ biến, origin có thể định thời gian hết fresh bằng:

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 09:02:00 GMT
```

Trong điều kiện hợp lệ, đây là khoảng freshness khoảng **120 giây**. Nhưng nếu thêm:

```http
Cache-Control: max-age=30
```

thì freshness directive `max-age` được ưu tiên tương ứng; `Expires` không khiến private cache được giữ fresh 120 giây. Với shared cache có `s-maxage` hợp lệ, `s-maxage` còn ưu tiên hơn `max-age`.

**Không trộn các HTTP-date ở múi giờ khác nhau hoặc coi `Expires` là timestamp client-side JavaScript với millisecond precision.** HTTP-date trên wire có semantics và định dạng cụ thể.

### 5.3. Câu hỏi “nếu response không có max-age thì sao?”

Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Wed, 25 Nov 2026 09:00:00 GMT
Content-Type: text/html

<html>...</html>
```

Một cache có thể sử dụng **heuristic freshness** trong những điều kiện được HTTP cho phép, ví dụ căn cứ vào khoảng thời gian từ `Last-Modified` tới `Date`. Nhưng:

- Heuristic lifetime **không có một con số mặc định bắt buộc** như “tất cả GET 200 đều fresh 1 giờ”.
- Một số status mặc định có thể cache heuristic; những status/context khác thì không.
- Nếu origin muốn hành vi dự đoán được qua nhiều browser/CDN, nên phát explicit freshness phù hợp.
- Không override `no-store`, `private`/shared, auth constraints hoặc các directives khác bằng heuristic.

Một số caches có thể dùng một tỷ lệ của tuổi tài nguyên để ước lượng, nhưng **tỷ lệ cụ thể là policy/implementation**, không phải một công thức chung áp dụng mù quáng.

### 5.4. Negative caching và redirects cũng có freshness

Caching không chỉ cho body `200`. Response `301`/`308` redirect hoặc `404 Not Found` có thể được lưu/tái sử dụng trong điều kiện thích hợp:

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=60
Content-Type: application/problem+json

{"title":"Not Found"}
```

Nếu resource được tạo 5 giây sau response này, một cache còn fresh có thể tiếp tục phát stored `404` tới khi cần revalidate/invalidate. Đây là **negative caching**; freshness chính xác về HTTP không đồng nghĩa đáp kỳ vọng nghiệp vụ “file mới đã xuất hiện”.

Tương tự, một cached redirect có TTL dài có thể khiến client tiếp tục tới URL đích cũ sau khi origin thay đổi `Location`. Phải cân nhắc TTL/rollback, không chỉ tối ưu `200`.

### 5.5. `immutable` không tăng freshness lifetime

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` là extension/hint cho biết representation không thay đổi **khi nó còn fresh**. Nó không tự tạo một TTL nếu thiếu freshness policy phù hợp, và không ngăn entry bị evict. Dùng tốt nhất với **asset có content hash trong URL**, ví dụ `/assets/app.6b4d.css`. Nếu thay bytes tại chính URL ấy, cache dài hạn có thể giữ bản cũ lâu.

### 5.6. Expires trong quá khứ và max-age=0

```http
Date: Sun, 29 Nov 2026 09:00:00 GMT
Expires: Sun, 29 Nov 2026 08:59:00 GMT
```

Khi không có explicit freshness directive ưu tiên, mốc `Expires` trong quá khứ thường cho freshness lifetime không còn hữu ích. Nhưng `Expires` bị ưu tiên bởi `max-age`/`s-maxage` hợp lệ trong phạm vi tương ứng. Không phát những chỉ thị mâu thuẫn và hy vọng mọi CDN/browser tự diễn giải giống nhau.

### 5.7. Date, Last-Modified và ETag không cùng vai trò

| Field | Vai trò |
| --- | --- |
| `Date` | Metadata thời gian response; tham gia tính current age và freshness |
| `Expires` | Freshness lifetime dạng absolute time khi applicable |
| `Age` | Tuổi ước lượng do cache khai báo |
| `Cache-Control: max-age` | Response freshness lifetime bằng delta-seconds |
| `Cache-Control: s-maxage` | Shared-cache freshness lifetime bằng delta-seconds |
| `Last-Modified` | Validator dựa trên mốc sửa đổi; có thể là tín hiệu heuristic freshness trong điều kiện phù hợp |
| `ETag` | Validator của representation, **không phải TTL** |
| `If-None-Match` / `If-Modified-Since` | Request preconditions dùng cho validation |
| `304 Not Modified` | Validation response **không mang content**, dùng để cập nhật stored response phù hợp |

**ETag không làm một response fresh thêm 300 giây.** Nó giúp kiểm tra representation có đổi hay không khi validation cần thiết.
## 6. Request `Cache-Control: max-age` không giống response `max-age`

Hai headers có **cùng tên directive** nhưng xuất hiện ở hai phía khác nhau của HTTP exchange:

- **Response `Cache-Control: max-age=N`:** origin/response source xác định freshness lifetime của response cho caches.
- **Request `Cache-Control: max-age=N`:** client yêu cầu cache **không đáp bằng stored response có tuổi lớn hơn N giây** theo semantics áp dụng.

Chúng không phải hai cách viết của cùng hành động.

### 6.1. Client yêu cầu một bản không quá 30 giây tuổi

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=30

```

Giả sử CDN có stored response với freshness lifetime `s-maxage=300` và current age 90 giây. Entry vẫn có thể **fresh theo chính sách shared-cache của response**, nhưng **không thỏa yêu cầu max-age=30 của request này**. Cache phải xử lý request theo các rules (thường đi upstream/revalidate/fetch phù hợp), không bỏ qua client request chỉ vì CDN TTL còn.

Trong trường hợp khác, một stored response tuổi 20 giây, response lifetime 300 giây, và `Vary`/URI phù hợp, cache có thể dùng lại vì **20 không lớn hơn 30** và những điều kiện khác đều thỏa.

### 6.2. `max-age=0` ở request và reload

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: max-age=0

```

Request này ràng buộc tuổi chấp nhận của stored response. Trong thực tế, nhiều browser/proxies dùng nó khi tải lại để tránh nhận một representation đã có tuổi đáng kể; tuy nhiên **không thể khẳng định nó luôn đồng nhất với `Cache-Control: no-cache`** trong mọi tình huống.

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-cache

```

Request `no-cache` yêu cầu cache **không dùng stored response để đáp mà chưa thành công với validation**, kể cả khi response vẫn có tuổi nhỏ theo `max-age`. Browser normal reload, hard reload và “Disable cache” có thể tạo các request/lookup khác nhau tùy product/version. Phải đọc headers thực trong DevTools.

### 6.3. `min-fresh=N`: yêu cầu response còn đủ thời gian mới

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: min-fresh=30

```

Client nói nó muốn một response còn **ít nhất khoảng 30 giây freshness** theo policy. Ví dụ:

```text
Stored response freshness lifetime = 120 s
current_age                         = 100 s
remaining freshness                 ≈ 20 s

Request min-fresh=30
→ Không thỏa yêu cầu remaining freshness.
```

Dù entry **chưa stale**, nó vẫn có thể không đáp được yêu cầu cụ thể của client. Cache cần xử lý validation/fetch phù hợp.

### 6.4. `max-stale`: client chấp nhận stale có giới hạn

```http
GET /public-news HTTP/1.1
Host: api.example.com
Cache-Control: max-stale=30

```

Client thể hiện khả năng chấp nhận stored response đã stale trong khoảng tối đa 30 giây, **nếu những ràng buộc khác cho phép**. Điều này không buộc CDN phải phục vụ stale, và không được override `must-revalidate` hoặc những chính sách khác cấm.

Ví dụ:

```text
freshness_lifetime = 60 s
current_age        = 75 s
staleness          ≈ 15 s
request max-stale=30
→ Có thể nằm trong tolerance, nếu policy cho phép.
```

Nhưng nếu `must-revalidate` áp dụng, không tự dùng stale theo ví dụ này mà bỏ qua yêu cầu validation.

### 6.5. `only-if-cached`: không hỏi upstream

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: only-if-cached

```

Directive này yêu cầu cache chỉ dùng stored response khi có thể đáp ứng request theo rules, **không forward lên upstream**. Nếu không thể đáp ứng bằng cached response phù hợp, một cache xử lý directive có thể trả `504 Gateway Timeout` thay vì đi origin. Nó hữu ích cho một số chế độ client, nhưng **không khiến response bị `no-store` bỗng được lưu**, và hỗ trợ/bối cảnh triển khai có thể khác nhau.

### 6.6. Request `no-store` ảnh hưởng việc lưu exchange

```http
GET /catalog HTTP/1.1
Host: api.example.com
Cache-Control: no-store

```

Request `no-store` hướng dẫn caches **không lưu request hoặc response tương ứng** theo semantics của exchange đó. Nó **không bắt origin tự thay response header** thành `Cache-Control: no-store`, và cũng không phải lệnh purge toàn bộ các entries từ trước trên mọi CDN.

### 6.7. Bảng so sánh request directives

| Request directive | Yêu cầu đối với stored response | Không có nghĩa |
| --- | --- | --- |
| `max-age=30` | Không đáp từ response có tuổi vượt 30 giây | Origin response TTL chắc chắn chỉ 30 giây |
| `max-age=0` | Chấp nhận response có tuổi tối đa 0 giây theo semantics | Hoàn toàn đồng nghĩa `no-cache` trong mọi trường hợp |
| `min-fresh=30` | Còn tối thiểu 30 giây freshness | Tăng freshness lifetime của stored entry |
| `max-stale=30` | Cho phép một khoảng stale nếu mọi policy cho phép | Override mọi `must-revalidate` |
| `no-cache` | Phải successful validation trước khi dùng stored response | Xóa stored entry hoặc không được lưu |
| `no-store` | Không lưu request/response của exchange | Tự purge cache cũ hoặc thay response headers |
| `only-if-cached` | Không yêu cầu đi upstream | Bắt origin luôn trả `200` |

**Muốn debug đúng, luôn xem `Cache-Control` của cả request và response.** Chỉ đọc response header chưa đủ để dự đoán hành vi khi user reload hoặc client gửi một request directive đặc biệt.

## 7. `no-cache`, `no-store`, `must-revalidate` và stale extensions

`max-age`/`s-maxage` **không tồn tại một mình**. Khi cùng xuất hiện với directives khác, phải xem tất cả để quyết định storage và reuse.

### 7.1. `no-cache` không cấm lưu nhưng cấm reuse chưa validated

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "article-v8"
Content-Type: text/html

<html>Article v8</html>
```

Cache có thể lưu body và validator. Lần GET tiếp theo, dù entry chưa quá lâu, nó phải revalidate trước khi trả body cũ:

```http
GET /article HTTP/1.1
Host: example.com
If-None-Match: "article-v8"

```

Nếu origin trả `304` hợp lệ, cache có thể dùng body cũ mà không tải lại HTML. Nếu validator không match, origin có thể gửi `200` với representation mới.

**Điểm cần nhớ:** `no-cache` không phải directive “luôn GET lại full body”. Nó thường dẫn tới **conditional GET** khi cache có validator.

### 7.2. `no-store` và quyền riêng tư

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"balance":"demo"}
```

HTTP caches tuân thủ không được lưu response để reuse. Đây là một policy phù hợp khi response chứa thông tin nhạy cảm, nhưng:

- Không thay HTTPS/TLS.
- Không xác thực hay phân quyền.
- Không xóa mọi logs, application state, backups, browser history hoặc memory khác ngoài HTTP response cache theo directives.
- Không ngăn client application tự ghi body vào file sai chỗ.

`no-store` là một **HTTP caching constraint**, không phải toàn bộ cơ chế bảo vệ dữ liệu.

### 7.3. `private` khác `no-store`

```http
Cache-Control: private, max-age=60
```

Một **private cache** như browser có thể lưu và xem fresh theo `max-age=60` nếu các điều kiện khác cho phép. Một **shared cache** như CDN không được lưu full private response. Dùng cho nội dung ít nhạy cảm theo user chỉ khi thiết kế logout/đổi tài khoản và local-state management phù hợp.

Với profile nhạy cảm, số dư, token, quyết định quyền, `no-store` thường là lựa chọn thận trọng hơn. **`private` không hứa browser tự xóa dữ liệu sau logout.**

### 7.4. `must-revalidate`: không dùng stale tùy tiện

```http
Cache-Control: public, max-age=60, must-revalidate
```

Trong thời gian fresh và nếu không bị yêu cầu khác, cache vẫn có thể HIT. Khi entry đã stale, cache **không được** reuse trước successful validation theo semantics của `must-revalidate`. Nếu upstream tạm lỗi, cache không được nói “vẫn còn body trên disk nên cứ trả” mà bỏ qua policy.

`proxy-revalidate` có ràng buộc revalidation tương ứng cho shared caches. `s-maxage` cũng kéo theo hạn chế stale reuse ở shared caches khi áp dụng. Không sử dụng một extension stale tùy tiện để vượt qua directives có hiệu lực cấm reuse stale.

### 7.5. `stale-while-revalidate`

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Một cache hỗ trợ extension này **có thể** phục vụ stored response stale trong khoảng bổ sung được phép và đồng thời làm revalidation/update ở background theo implementation. Điều này giúp giảm latency khi entry hot vừa hết freshness, nhưng:

- Nó **không** kéo dài `max-age` thành 90 giây “fresh”.
- Nó **không** cho phục vụ stale vô thời hạn.
- Không phải mọi browser/CDN hỗ trợ giống nhau.
- Ràng buộc khác, đặc biệt `no-store` hoặc những yêu cầu không cho stale, vẫn phải được tôn trọng.
- Với giá giao dịch/quyền truy cập, dữ liệu cũ có thể không chấp nhận được theo business contract.

### 7.6. `stale-if-error`

```http
Cache-Control: public, max-age=60, stale-if-error=300
```

Một cache hỗ trợ có thể chọn stored response đã stale trong khoảng được phép nếu origin/upstream xảy ra lỗi thuộc điều kiện áp dụng. Với nội dung public và chịu stale tốt, tính năng có thể giúp tăng availability; với account balance hoặc quyền truy cập, nó có thể biến tình trạng lỗi thành **dữ liệu sai nguy hiểm**.

**Không kết hợp các stale extensions và `must-revalidate` rồi giả định có thể bỏ qua revalidation bắt buộc.** Khi hai policies có vẻ mâu thuẫn, cần thiết kế lại rõ ràng và xem semantics + implementation thực tế.

### 7.7. `immutable`

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` giúp một số clients tránh revalidation không cần thiết trong khoảng fresh của một asset đã content-hash trong URL. Nó **không** override `no-store`, không tạo infinite TTL, không thay rule của shared/private cache.

Nếu nội dung ở URL cũ có thể thay, dùng `immutable` + TTL dài là thiết kế dễ gây stale dài hạn. Khi deploy, **đổi URL theo content hash** thay vì hy vọng purge CDN sẽ xóa mọi bản browser local.

### 7.8. Ma trận policies

| Response policy | Cache có thể store? | Có thể reuse trước validation? | Khi stale |
| --- | --- | --- | --- |
| `public, max-age=60` | Có thể ở private/shared | Có thể nếu matching và fresh | Validate/fetch hoặc ngoại lệ stale phù hợp |
| `public, max-age=60, s-maxage=300` | Có thể private/shared | Browser ~60 s; shared ~300 s theo tuổi | Xét rules riêng từng tier |
| `private, max-age=60` | Chỉ private cache nếu đủ điều kiện | Có thể fresh HIT tại private | Revalidate/fetch theo policy |
| `public, no-cache` | Có thể | **Không** trước successful validation | Validation bắt buộc |
| `no-store` | **Không** | Không có stored entry hợp lệ | Không có body cache để reuse |
| `max-age=60, must-revalidate` | Có thể nếu khác không cấm | Có thể khi fresh | Không reuse trước successful validation |
| `max-age=60, stale-while-revalidate=30` | Có thể nếu khác không cấm | Có thể khi fresh | Stale có giới hạn nếu extension được hỗ trợ |
| `max-age=60, stale-if-error=300` | Có thể nếu khác không cấm | Có thể khi fresh | Stale khi lỗi phù hợp và được phép |
| `max-age=31536000, immutable` | Có thể cho asset bất biến | Có thể khi fresh, tùy client support | Revalidation hoặc versioned URL mới |

Mọi dòng “có thể” đều giả định **method/status, cache key, `Vary`, Authorization và eligibility** được xử lý đúng. Một HTTP cache có thể **chọn không lưu** response cacheable do quota hoặc vendor policy.

## 8. Revalidation có làm “mới lại” response không?

Revalidation không chỉ là gửi `If-None-Match`; nó là quá trình cache kiểm tra stored representation còn hợp lệ theo trạng thái hiện tại hay không.

### 8.1. `ETag` và `If-None-Match`

Origin đã trả:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

Khi shared cache có entry stale, nó gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

```

Nếu representation không đổi theo condition:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:05:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"

```

`304` **không chứa response content**. Cache phải có stored body matching, cập nhật metadata theo quy tắc HTTP và xét lại freshness/age cho stored response đã được validated. **Không coi body của 304 là JSON mới rỗng**, và không tùy tiện reset tuổi chỉ vì một request nào đó về `200`.

### 8.2. Timeline trước và sau `304`

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN
    participant O as Origin
    O-->>E: 200, Date 09:00, ETag v12, s-maxage=300
    Note over E: Sau 5 phút entry stale
    B->>E: GET /catalog
    E->>O: GET + If-None-Match: v12
    O-->>E: 304, Date 09:05, ETag v12
    E->>E: Cập nhật metadata theo validation
    E-->>B: 200 + stored body v12
    Note over E,B: Content bytes không phải tải lại từ origin
```

Sau successful validation, metadata mới của response có thể cung cấp cơ sở freshness mới. Nhưng quy tắc cập nhật dựa trên **headers của response 304, stored response matching và current age**, không đơn giản “mỗi 304 lúc nào cũng cộng thêm chính xác 300 giây từ đồng hồ local”.

Nếu origin đổi resource, nó trả response mới phù hợp, ví dụ `200` với body và ETag `"catalog-v13"`. Cache xét store/reuse theo policy của response mới.

### 8.3. `Last-Modified` và `If-Modified-Since`

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Last-Modified: Sun, 29 Nov 2026 08:58:00 GMT
Content-Type: text/plain

catalog version 12
```

Cache có thể gửi:

```http
GET /catalog.txt HTTP/1.1
Host: api.example.com
If-Modified-Since: Sun, 29 Nov 2026 08:58:00 GMT

```

`Last-Modified` thường có precision giới hạn; hai thay đổi gần nhau có thể khó phân biệt nếu implementation không quản lý đúng. `ETag` linh hoạt hơn cho nhiều kiểu representation versioning.

Khi request có cả `If-None-Match` và `If-Modified-Since`, server phải xét **precedence của HTTP preconditions**, không lấy một phép AND/OR tùy ý.

### 8.4. Strong và weak ETag

- **Strong ETag:** ví dụ `"v12-bytes"`, dùng khi cần sự tương đồng mạnh theo semantics representation.
- **Weak ETag:** ví dụ `W/"v12"`, cho phép xem versions tương đương về ngữ nghĩa dù bytes có thể khác.

`If-None-Match` dùng weak comparison theo rules của conditional GET/HEAD. Nhưng cases như `If-Range` và partial content có yêu cầu strong validation riêng; **không dùng weak ETag làm bằng chứng binary identity**.

### 8.5. Request không có stored body nhận 304 thì sao?

Một bare `304` **không thể thay thế response body** cho client chưa có bản cache tương ứng. Nếu client tự gửi `If-None-Match` thủ công bằng `curl` nhưng không lưu body cũ, nó sẽ nhận `304` và **không có JSON để hiển thị**. Điều đó đúng giao thức, nhưng client không có cache để dựng representation.

Ngược lại, một CDN có stored body có thể nhận `304` upstream rồi trả `200` + cached body cho browser chưa từng lưu dữ liệu. Phải phân biệt **status theo từng hop** khi đọc logs.

### 8.6. Khi nào revalidation hiệu quả?

`304` giúp tránh gửi full body khi unchanged, nhưng vẫn cần một conditional HTTP exchange tới upstream **được chọn để validation**. Nếu một JSON 100 byte nằm xa origin, RTT có thể chiếm phần lớn thời gian; nếu một file 30 MB unchanged, tiết kiệm bytes có thể rất đáng kể. Theo dõi:

- **Revalidation request rate** và origin CPU/DB cost.
- **304 vs 200** trên hop được validate.
- **Upstream bytes offload**.
- **Client TTFB/total time**.
- **Tỷ lệ fresh HIT** không cần validation.

**Revalidation không tương đương fresh HIT**: fresh HIT có thể bỏ upstream request; `304` validation vẫn thường phải hỏi một upstream thích hợp.
## 9. Timeline hai tầng: khi browser stale nhưng CDN fresh

Xét một hệ thống có browser → CDN edge → origin, với public catalog:

```http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Vary: Accept-Language
```

Giả định resource không đổi, request vi và cache storage được phép.

### 9.1. Dòng thời gian minh họa

| Thời điểm GMT | Tuổi xấp xỉ từ origin `Date=09:00` | Browser/private | CDN/shared |
| --- | ---: | --- | --- |
| 09:00:00 | ~0 s | Chưa có entry hoặc vừa nhận, có thể fresh | Vừa lưu, fresh |
| 09:00:30 | ~30 s | Nếu đã lưu bản mới gần 09:00, còn fresh | Fresh |
| 09:01:00 | ~60 s | Đã chạm giới hạn freshness | Fresh |
| 09:01:30 | ~90 s | Entry stale, cần xét validation/request directives | Fresh theo `s-maxage=300` |
| 09:04:00 | ~240 s | Không thể dùng như fresh theo `max-age=60` | Có thể vẫn fresh |
| 09:05:00 | ~300 s | Stale | Shared entry chạm giới hạn |
| 09:05:10 | ~310 s | Stale trừ khi được validated mới | Shared entry cần validation hoặc response mới |

Bảng dùng **thời gian lý tưởng** để thấy hai giới hạn 60/300; trong vận hành thật, `current_age` còn gồm network delay, residence time, upstream `Age` và xử lý metadata. Tại mốc đúng bằng freshness lifetime, một cache không nên coi response fresh nếu current_age không còn nhỏ hơn giới hạn.

### 9.2. Browser gửi conditional request lúc 09:01:30

Browser đã giữ body `catalog-v12` nhưng response hiện stale theo private freshness:

```http
GET /catalog HTTP/1.1
Host: api.example.com
Accept-Language: vi
If-None-Match: "catalog-v12"

```

CDN có thể còn fresh theo `s-maxage=300`. Nếu đủ điều kiện xử lý `If-None-Match` dựa trên stored representation, nó có thể xác nhận cho browser bằng `304` mà **không gọi origin**. Browser tiếp tục dùng body cũ. Dù vậy, metadata và freshness mà browser áp dụng vẫn cần đúng HTTP rules; `304` không cho phép bỏ qua age hoặc tạo bản nội dung mới.

### 9.3. Browser không có body nhưng CDN HIT

Một browser mới GET cùng URI tại 09:01:30. CDN có fresh stored response, trả:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 90
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v12"
Content-Type: application/json

{"version":12}
```

Browser nhận đủ body, nhưng theo `max-age=60` và `Age: 90`, **không được nghĩ rằng body fresh thêm 60 giây**. Một lần dùng lại sau có thể phải revalidate. CDN vẫn đạt **origin offload** cho GET này.

### 9.4. CDN cũng stale lúc 09:05:10

Khi current age vượt shared freshness 300 giây, nếu không có stale exception hợp lệ, CDN revalidate với origin:

```http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"
Accept-Language: vi

```

Nếu origin trả `304` hợp lệ, CDN cập nhật stored response metadata, duy trì body và có thể dùng lại theo fresh policy mới. Nếu origin trả `200` với v13, CDN dùng body mới và xét lưu với policy/ETag mới.

**Bẫy quan sát:** Trong origin logs có `304`, nhưng browser mới tải page có thể nhìn thấy `200` + body. Không dùng status ở một hop để suy status ở hop khác.

### 9.5. Origin thay giá trước khi entry stale

Giả sử giá thay lúc 09:00:20 trong khi CDN có `s-maxage=300`. Đến 09:02, CDN vẫn có thể trả catalog cũ vì **response freshness policy được cho phép**, dù dữ liệu gốc đã đổi.

Tùy business requirement:

- **Catalog tham khảo:** stale vài phút có thể chấp nhận.
- **Giá thanh toán cuối:** phải được kiểm tra lại khi tạo giao dịch; không lấy cached catalog làm dữ liệu quyết định charge.
- **Số dư/quyền truy cập:** thường không phù hợp với shared stale response.
- **Dữ liệu vừa chỉnh sửa:** nếu yêu cầu read-your-writes, có thể cần purge, private bypass, revalidation hoặc versioning.
- **Asset immutable:** đổi URL mỗi khi bytes đổi, ví dụ `/assets/app.ab42.js`.

## 10. Chọn TTL: hiệu năng, tính nhất quán và bảo mật

### 10.1. TTL dài giúp gì?

Nếu response công khai, ổn định và được nhiều người yêu cầu, shared `s-maxage` dài hơn có thể:

- Giảm số upstream requests.
- Giảm origin CPU, DB queries và serialize/templating work.
- Giảm upstream bandwidth.
- Cải thiện TTFB của clients khi CDN edge có fresh HIT.
- Giảm tải spike khi nhiều browsers gọi cùng public resource.

Nhưng response cũ có thể được dùng lâu hơn trước khi cache phát hiện origin đã đổi, trừ khi có invalidation/update flow.

### 10.2. TTL ngắn giúp gì và tốn gì?

TTL ngắn làm giảm thời gian stale theo policy trong các điều kiện thông thường. Tuy nhiên:

- Tăng revalidation requests hoặc MISS.
- Tăng origin CPU/network latency nếu validators chưa tối ưu.
- Có thể gây **cache stampede** khi hot entry cùng hết freshness.
- Browser vẫn có thể lưu response nhưng phải hỏi lại thường xuyên.
- CDN có thể có hit ratio cao trong traffic rất lớn dù TTL ngắn, nhưng cần đo thực tế.

**Một TTL ngắn không tự tạo strong consistency.** CDN multi-region có thể vẫn có propagation delay; ứng dụng có thể tự caching ở Redis/state layer; validators có thể sai.

### 10.3. Gợi ý phân loại theo dữ liệu

| Loại nội dung | Policy tham khảo | Rủi ro cần quản lý |
| --- | --- | --- |
| Asset có hash trong URL | `public, max-age=31536000, immutable` | Không thay bytes tại URL cũ; versioned HTML references |
| Public blog giới thiệu | `public, max-age=60, s-maxage=600` | Nội dung vừa sửa có thể stale |
| Public catalog | `public, max-age=30, s-maxage=300` + ETag | Giá/stock hiển thị stale; không dùng làm nguồn giao dịch cuối |
| Public status page ít thay đổi | `public, max-age=10, s-maxage=30` | Status bị trễ; có thể cần shorter TTL/validation |
| User profile ít nhạy cảm | `private, max-age=30` khi cho phép local cache | Logout/đổi tài khoản/read-your-writes |
| Profile yêu cầu kiểm tra mới | `private, no-cache` + ETag | Vẫn cần successful validation; không shared-cache |
| Số dư, token, quyết định truy cập | `no-store` | Bảo vệ TLS/auth/logging và các storage khác |
| Redirect public có thể thay đích | TTL có chủ đích, ví dụ `max-age=300` | Cached Location cũ |
| URL báo cáo đang được tạo | Policy cho trạng thái pending/404 phù hợp | Negative caching che file vừa xuất hiện |

Đây là **các lựa chọn minh họa**, không phải số SLA/TTL mặc định từ chuẩn HTTP. Phải xác định được **tolerance to stale**, response visibility và tác động khi dữ liệu sai.

### 10.4. Nguồn gốc TTL và quyền sở hữu

Một tổ chức nên xác định:

- **Product/business owner:** dữ liệu có thể cũ bao lâu?
- **Backend owner:** origin phát `Cache-Control`, `ETag`, `Last-Modified` đúng không?
- **CDN/platform owner:** có override `s-maxage`/TTL, key, cache bypass, stale policies hoặc vendor-specific caching rules không?
- **Frontend owner:** browser reload, SPA query cache và offline state có tương tác thế nào?
- **Security owner:** user/tenant isolation, Authorization/Cookie và incident runbook?

**CDN TTL override không có nghĩa origin hết trách nhiệm freshness semantics.** Nếu CDN cấu hình khác header, phải có contract rõ và tests; không nên “kéo TTL dài lên” bất chấp tính đúng và quyền truy cập.

### 10.5. Phân biệt TTL HTTP và TTL ứng dụng

Một endpoint có thể đi qua:

```text
Browser HTTP cache (max-age=30)
→ CDN HTTP cache (s-maxage=300)
→ API application cache (Redis TTL=600)
→ Database
```

Nếu CDN MISS rồi origin handler lấy data từ Redis đã cũ, response có thể được tạo “mới” về mặt HTTP nhưng body vẫn cũ từ application cache. **HTTP freshness không chứng minh DB freshness**.

Khi điều tra dữ liệu stale, cần xem **TTL ở tất cả layers** và có thể đánh giá invalidation end-to-end, không chỉ giảm `max-age` trên response.

### 10.6. Revalidation stampede

Một catalog rất hot có freshness 60 giây. Ngay khi entry stale, hàng nghìn requests tới edge có thể kéo theo nhiều upstream requests nếu cache không gom/concurrency-control revalidation.

```mermaid
flowchart TD
    H["Hot catalog key"] --> E["Hết freshness"]
    E --> R["Nhiều requests cùng lúc"]
    R --> D{"Cache có request collapsing / refresh lock?"}
    D -- "Có" --> C["Gom upstream validation và phát đáp phù hợp"]
    D -- "Không" --> O["Dồn nhiều revalidations/MISS tới origin"]
    O --> L["Origin CPU/DB queue tăng, p99 xấu"]
```

Biện pháp khi được hỗ trợ: request collapsing/coalescing, TTL jitter **cho các keys khác nhau**, background refresh, stale-while-revalidate **khi đúng policy** và origin rate limiting. Không nên dùng stale cho những endpoint mà dữ liệu cũ gây thiệt hại nghiệp vụ.

### 10.7. Hit ratio chưa đủ để chọn TTL

Một CDN có 95% request HIT nhưng 5% MISS là các file 100 MB hoặc các requests DB đắt. **Byte hit ratio, origin egress và latency tail** có thể vẫn kém.

Với browser cache, một fresh HIT có thể tránh hoàn toàn network request. Với CDN shared HIT, browser vẫn nhận bytes qua client–edge. Với revalidation `304`, vẫn có upstream request nhưng tránh full representation body. Đo riêng:

- Fresh HIT ratio theo tier và theo endpoint.
- Stale revalidation rate; `304` ratio.
- Origin request offload và bytes offloaded.
- TTFB p50/p95/p99, total response/download time.
- Eviction rate, cache size, variant count, purge/refresh frequency.
- Mismatch/stale incidents, privacy failures và unexpected shared caching.

### 10.8. TTL và tính bảo mật

**Một response không trở thành “public” vì TTL ngắn**. Nếu nó chứa dữ liệu theo user, shared caching dù chỉ 10 giây vẫn có thể gây leak. Ngược lại, `private` cho phép browser lưu trong một số trường hợp, nhưng không thay session management.

Ví dụ nguy hiểm:

```http
GET /account/balance HTTP/1.1
Authorization: Bearer <demo-user-a>

HTTP/1.1 200 OK
Cache-Control: public, s-maxage=10

{"balance":"demo"}
```

Việc đặt `s-maxage` có thể làm shared cache được phép xử lý responses liên quan `Authorization` theo những điều kiện giao thức đặc biệt. Nếu body thực chất theo user, đó là **thiết kế cache policy sai**. Không cố biến data nhạy cảm thành shared cacheable bằng cách rút TTL.

### 10.9. Signed URLs và token expiry

Với file tải xuống có URL chữ ký giới hạn thời gian, một shared response fresh lâu hơn hiệu lực authorization có thể trở thành rủi ro nếu cache reuse mà không kiểm soát quyền.

- Thiết kế cache key, signed URL validation và TTL tương thích.
- Không bỏ `signature`/`expires` khỏi key tùy tiện.
- Giới hạn cache scope nếu content cá nhân.
- Không log raw tokens hoặc ký tự signature nhạy cảm.
- Kiểm tra revocation policy; purge một CDN edge không chắc xóa browser cache.

**Fresh theo HTTP không có nghĩa quyền truy cập vẫn hợp lệ theo business security contract.**

## 11. Chẩn đoán: nhìn đúng freshness, đúng cache tier

### 11.1. Headers hữu ích khi điều tra

| Field | Cho biết | Không chứng minh |
| --- | --- | --- |
| `Cache-Control` | Freshness, storage/reuse restrictions | Response đã được cache lưu |
| `Age` | Tuổi response ước lượng theo cache | HTTP request latency hoặc bản vừa tạo |
| `Date` | Metadata thời gian response | Dữ liệu trong DB còn mới |
| `Expires` | Absolute freshness deadline nếu applicable | Override `max-age`/`s-maxage` |
| `ETag` | Representation validator | Cache hit hoặc TTL |
| `Last-Modified` | Time-based validator; có thể liên quan heuristic | Byte identity ở mọi trường hợp |
| `Vary` | Request fields chọn variants | User authorization đã được xử lý |
| `Cache-Status` | Cache behavior nếu implementation phát (hit, forward, ttl...) | Tất cả caches đều phát hoặc cùng format |
| `Via` | Dấu vết proxies theo HTTP semantics | Fresh HIT chắc chắn |
| `X-Cache`, `CF-Cache-Status` và fields riêng | Vendor-defined cache diagnostics | Có nghĩa đồng nhất giữa mọi provider |
| `Server-Timing` | Metrics server/edge công bố | Latency origin mà browser tự xác thực được |

### 11.2. Phân biệt năm trường hợp

| Browser thấy gì? | Điều có thể đã xảy ra | Cần kiểm chứng |
| --- | --- | --- |
| Resource từ memory/disk cache | Browser fresh local HIT | DevTools Network, cache source |
| HTTP `200` với `Age` lớn | CDN có thể dùng stored response | CDN cache logs/status và current age |
| HTTP `304` | Conditional request/validation | Cache có stored body không, hop nào trả 304 |
| HTTP `200` sau origin `304` | CDN validated rồi trả cached body | Upstream/downstream status riêng |
| HTTP `200` rất nhanh, không có Age | Origin nhanh hoặc cache vendor/connection reuse | Không suy HIT nếu thiếu telemetry |

### 11.3. Bảng triệu chứng

| Triệu chứng | Nguyên nhân cần xét | Kiểm tra đầu tiên |
| --- | --- | --- |
| Browser gọi mạng lại trước TTL | Request `no-cache`, hard reload, `Age` đã lớn, eviction | DevTools request directives, `Date/Age` |
| CDN giữ response lâu hơn browser | `s-maxage > max-age` | Response headers, shared/private policy |
| Browser nhận response từ CDN đã stale | `Age` vượt browser max-age, CDN còn shared fresh | Tính current age từng tier |
| Response stale dù origin đã cập nhật | TTL dài, purge chậm, validator sai, app Redis cache | Direct origin vs CDN vs browser |
| Origin bị dồn GET mỗi phút | Short TTL, revalidation stampede, no-cache | CDN revalidation logs, 304 ratio |
| `304` bị parse JSON lỗi | Client cố đọc body 304 | Stored representation/validator |
| `Age: 0` dù nghi CDN HIT | Cache vừa lưu/age rounding/vendor handling | Không kết luận MISS từ Age một mình |
| Profile user B thấy data A | Shared-cache leak hoặc SPA/application-state bug | Ưu tiên tắt route/purge và kiểm tra auth |
| CDN HIT nhưng download chậm | Client network/large body | TTFB vs total time, size_download |
| CDN MISS dù `s-maxage=600` | Eligibility/key/Vary/auth/vendor config | `private`, `no-store`, `Authorization`, `Set-Cookie` |

### 11.4. `Age` và thời gian thực: tránh suy diễn nhầm

Nếu `Age: 120`, đó là **120 giây**, không phải 120 ms. Không đọc `Age` bằng cách so nó trực tiếp với số `time_starttransfer` từ curl (thường đơn vị giây dạng thập phân) rồi kết luận response chậm 120 giây.

`Date`/`Expires` là HTTP-date GMT; chuyển múi giờ khi hiển thị chỉ phục vụ đọc, **không đổi freshness lifetime**. Một số browsers hoặc proxies có clock skew, nên dùng các công thức tuổi của HTTP thay vì so đồng hồ máy người dùng với server một cách trực tiếp.

### 11.5. Một `200` không là bằng chứng fresh HIT

Status `200` có thể do:

- Origin xử lý request thật.
- CDN trả stored body fresh.
- CDN revalidate `304` upstream, sau đó trả `200` body cũ downstream.
- Browser hiển thị cached response trong DevTools theo cách UI cụ thể.
- Reverse proxy ứng dụng tạo response mới từ Redis data cache.

Muốn chứng minh cache có **HIT và bỏ origin request**, phải xem **cache tier telemetry** và logs correlation. `Cache-Status` là một công cụ có thể hữu ích, nhưng không có một header diagnostic được mọi provider phát giống hệt.

## 12. Thực hành với curl và Browser DevTools

Trước khi viết code, hãy luyện đọc response metadata của một endpoint **được phép truy cập**. `https://example.com` bên dưới chỉ là URI minh họa; không có cam kết site này phát các headers bạn mong đợi.

### 12.1. Đọc headers và status

**Linux/macOS:**

```bash
# GET đầy đủ headers và body
curl -i https://example.com/

# Gửi một HEAD request thật, không tải GET body
curl -I https://example.com/

# Đo status, HTTP version, TTFB và total time
curl -sS -o /dev/null \
  -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -i "https://example.com/"
curl.exe -I "https://example.com/"
curl.exe -sS -o NUL -w 'http=%{http_version} status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' "https://example.com/"
```

Ghi lại:

- `Cache-Control`: `max-age`? `s-maxage`? `no-cache`? `private`?
- `Date` và `Age`: response có tuổi bao nhiêu?
- `Expires`: nếu không có directive ưu tiên, absolute expiry là lúc nào?
- `ETag`/`Last-Modified`: có validator để revalidate không?
- `Vary`: cần request field nào matching để reuse?
- `Cache-Status`/`Via`/vendor headers: có thông tin cache tier nào không?
- Body size, status, HTTP version và TTFB/total time.

**`curl -I` là HEAD request**, nên không được suy nó luôn đi cùng caching path như GET. Một CDN/proxy có thể xử lý HEAD khác GET. Tránh dùng HEAD là bằng chứng duy nhất cho GET cache HIT.

### 12.2. Quan sát request `no-cache`

```bash
curl -i -H 'Cache-Control: no-cache' \
  https://example.com/
```

Đây là **request directive**. Cache nhận request phải xử lý yêu cầu validation trước khi dùng stored response theo rules. Nó không buộc origin trả header `Cache-Control: no-cache` trong response, cũng không phải lệnh purge toàn bộ CDN.

Nếu một CDN tự revalidate upstream rồi trả `200` với body, client **không nhất thiết nhìn thấy `304`**. Nếu origin không có cache layer ở trước, request vẫn có thể là `200` bình thường.

### 12.3. Request `max-age=0` và `min-fresh`

```bash
curl -i -H 'Cache-Control: max-age=0' \
  https://example.com/

curl -i -H 'Cache-Control: min-fresh=30' \
  https://example.com/
```

Các requests này thể hiện yêu cầu của client với stored response, nhưng **không trực tiếp thiết lập response freshness lifetime**. Để biết cache thực hiện đúng, cần một HTTP cache hỗ trợ, telemetry và response có dữ liệu để phân tích.

### 12.4. Conditional GET thủ công

Giả sử một endpoint đã trả ETag thật `"catalog-v12"` và bạn có quyền thử:

```bash
curl -i -H 'If-None-Match: "catalog-v12"' \
  https://example.com/catalog
```

Nếu selected representation không đổi và condition phù hợp, server/upstream có thể trả `304`. Nếu thay đổi, có thể nhận `200` cùng body mới.

**Quan trọng:** một lần chạy `curl` thông thường **không tự lưu response body vào HTTP cache để lần sau tái sử dụng**. Gửi `If-None-Match` bằng tay chỉ kiểm tra **conditional request**, không chứng minh đã có browser/CDN cache HIT. `/catalog` trên `example.com` cũng chỉ là minh họa, không cam kết URI đó tồn tại.

### 12.5. Browser DevTools để quan sát local HIT

1. Chọn một tài nguyên public có `Cache-Control: max-age=...` hoặc asset content-hashed.
2. Mở DevTools → Network; **tắt Disable cache** khi muốn quan sát normal caching.
3. Tải resource lần đầu; ghi `Cache-Control`, `Date`, `Age`, `ETag`, transferred bytes, status.
4. Tải lại trong freshness window **theo ngữ cảnh tương đương**; xem “memory cache/disk cache” hoặc network transfer.
5. Thử normal reload/hard reload; đọc request `Cache-Control` và `If-None-Match` xem browser có buộc validation không.
6. Nếu CDN tham gia, xem `Cache-Status`/vendor logs và origin logs để tách browser HIT khỏi CDN HIT.
7. Sau khi entry stale, xem browser/edge có conditional request, `304` hay full `200`.
8. Ghi cả **cache tier, age, method, URL/query, vary dimensions, response size, timing**.

Service worker Cache API, bfcache, browser partitioning, application state và connection reuse có thể tạo kết quả khác. Không đồng nhất mọi loại cache của browser với **HTTP response cache tự động**.

### 12.6. Phân biệt Age từ CDN và đồng hồ máy

Một bảng ghi mẫu:

| Observation | Ghi lại | Ý nghĩa |
| --- | --- | --- |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | HTTP-date của response |
| `Age` | `90` | Response có tuổi ước lượng 90 giây |
| Response `max-age` | `60` | Private freshness lifetime 60 giây |
| Response `s-maxage` | `300` | Shared freshness lifetime 300 giây |
| Request `Cache-Control` | `no-cache` hoặc absent | Có buộc validation cho request này không |
| `ETag` | `"catalog-v12"` | Có validator cho selected representation |
| `Cache-Status` | Nếu có, ghi chính xác field | Cache tier báo hành vi gì |
| TTFB | Ví dụ 0.045 s | Không phải tuổi của response |

Ở ví dụ này, browser nhận response đã hơn 60 giây tuổi, nên không coi fresh theo private policy, dù CDN có thể còn fresh theo shared policy.

### 12.7. So sánh HTTP/1.1, HTTP/2 và HTTP/3

Nếu server hỗ trợ và curl build có tính năng tương ứng, bạn có thể xem HTTP version thật bằng:

```bash
curl -sS -o /dev/null \
  -w 'http_version=%{http_version} status=%{http_code}\n' \
  https://example.com/
```

Một vài builds hỗ trợ `--http2` hoặc `--http3`; không dùng flags nếu curl không hỗ trợ hoặc server không cung cấp giao thức đó. **Đổi HTTP version không thay nghĩa `Cache-Control`**, nhưng có thể thay timing do connection setup, multiplexing và đường đi CDN. Khi benchmark cache, ghi protocol để tránh nhầm với transport optimization.

## 13. Lab Java: phát policy và kiểm tra ETag/304 trên localhost

Lab dùng **JDK 11+** với `com.sun.net.httpserver.HttpServer`, bind `127.0.0.1:8095`. Nó giúp quan sát **response directives** và conditional GET, nhưng **không cài đặt HTTP cache thực**.

| Route | Response policy | Bài học |
| --- | --- | --- |
| `GET /catalog` | `public, max-age=10, s-maxage=60` + ETag | Browser/shared có freshness lifetime khác |
| `GET /validate` | `public, no-cache` + ETag | Có thể lưu; muốn reuse phải validate |
| `GET /expires` | `public` + `Expires` sau Date 30 giây | Absolute freshness khi thiếu max-age |
| `GET /private` | `private, max-age=10`, giả lập token A/B | Không cho shared cache lưu |
| `GET /sensitive` | `no-store` | HTTP cache không được lưu |
| Method không GET | `405`, `no-store` | Không coi response GET là kết quả mutation |

**Giới hạn bảo mật:** Bearer token `demo-a`/`demo-b` là hai chuỗi demo, **không phải authentication thật**. Server không có TLS, authorization production, database, rate limits hay hardening. Chỉ dùng loopback, không deploy public hoặc dùng dữ liệu cá nhân thật.

### 13.1. Tạo `FreshnessServer.java`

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
import java.util.concurrent.Executors;

public class FreshnessServer {
    private static final DateTimeFormatter HTTP_DATE =
            DateTimeFormatter.RFC_1123_DATE_TIME
                    .withZone(ZoneOffset.UTC);

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8095), 0);

        server.createContext("/", FreshnessServer::handle);
        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Freshness lab at http://127.0.0.1:8095");
    }

    private static void handle(HttpExchange x) throws IOException {
        try {
            if (!"GET".equals(x.getRequestMethod())) {
                x.getResponseHeaders().set("Allow", "GET");
                x.getResponseHeaders().set(
                        "Cache-Control", "no-store");
                sendJson(x, 405, "{\"error\":\"get_only\"}");
                return;
            }

            String path = x.getRequestURI().getPath();
            switch (path) {
                case "/catalog":
                    conditional(x, "public, max-age=10, s-maxage=60",
                            "\"catalog-v1\"",
                            "{\"catalog\":\"demo\",\"version\":1}");
                    break;
                case "/validate":
                    conditional(x, "public, no-cache",
                            "\"validate-v1\"",
                            "{\"message\":\"must_validate\"}");
                    break;
                case "/expires":
                    expiresExample(x);
                    break;
                case "/private":
                    profile(x);
                    break;
                case "/sensitive":
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 200, "{\"demo\":\"sensitive\"}");
                    break;
                default:
                    x.getResponseHeaders().set(
                            "Cache-Control", "no-store");
                    sendJson(x, 404, "{\"error\":\"not_found\"}");
            }
        } finally {
            x.close();
        }
    }

    private static void conditional(
            HttpExchange x, String policy,
            String etag, String body) throws IOException {
        x.getResponseHeaders().set("Cache-Control", policy);
        x.getResponseHeaders().set("ETag", etag);

        String condition = x.getRequestHeaders()
                .getFirst("If-None-Match");

        if (etag.equals(condition)) {
            // Chỉ mô phỏng một ETag chính xác: không phải parser đầy đủ.
            x.sendResponseHeaders(304, -1);
            return;
        }
        sendJson(x, 200, body);
    }

    private static void expiresExample(HttpExchange x)
            throws IOException {
        Instant now = Instant.now();
        x.getResponseHeaders().set("Date", HTTP_DATE.format(now));
        x.getResponseHeaders().set(
                "Expires", HTTP_DATE.format(now.plusSeconds(30)));
        x.getResponseHeaders().set("Cache-Control", "public");
        sendJson(x, 200, "{\"expires_in_seconds\":30}");
    }

    private static void profile(HttpExchange x) throws IOException {
        String token = x.getRequestHeaders()
                .getFirst("Authorization");

        String user;
        if ("Bearer demo-a".equals(token)) user = "A";
        else if ("Bearer demo-b".equals(token)) user = "B";
        else {
            x.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            sendJson(x, 401, "{\"error\":\"demo_auth_required\"}");
            return;
        }

        x.getResponseHeaders().set(
                "Cache-Control", "private, max-age=10");
        x.getResponseHeaders().set(
                "Vary", "Authorization");
        sendJson(x, 200, "{\"user\":\"" + user + "\"}");
    }

    private static void sendJson(
            HttpExchange x, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream stream = x.getResponseBody()) {
            stream.write(bytes);
        }
    }
}
```

### 13.2. Biên dịch và chạy

Trong thư mục thực hành, tạo file `FreshnessServer.java` rồi chạy:

```bash
javac FreshnessServer.java
java FreshnessServer
```

JDK phải hỗ trợ `jdk.httpserver`. Nếu môi trường module yêu cầu khai báo rõ, có thể dùng `--add-modules jdk.httpserver` phù hợp khi compile/run. Nếu port 8095 đang bận, đổi trong source và URLs của các lệnh thử.

### 13.3. Giới hạn của lab cần biết

1. `HttpServer` chỉ là **origin HTTP server**, không tự lưu/reuse HTTP response theo `Cache-Control`.
2. Java code không phát `Age` của cache vì **nó không đóng vai cache**; khi muốn xem `Age` thực, đặt một caching proxy được phép kiểm thử trước origin.
3. Server `/catalog` không thay đổi dữ liệu trong thời gian lab; nếu thử phiên bản mới, phải cập nhật cả ETag lẫn body để tránh trả `304` sai.
4. `If-None-Match` được xử lý bằng so sánh **một ETag chính xác**, không phân tích danh sách ETags, weak comparisons, wildcard `*` hoặc conditional precedence. Không copy logic này làm HTTP conditional parser production.
5. Token demo chỉ minh họa body có thể tùy user; `Vary: Authorization` **không làm response private thành shared-cacheable**.
6. `Expires` được tạo từ current Instant theo HTTP-date để minh họa absolute freshness; system clock và header library có thể ảnh hưởng quan sát.
7. HTTP body length dùng `bytes.length` UTF-8, không dùng số ký tự hoặc số lần socket read.
8. `304` được gửi **không có response content**, và lab không cài đặt CDN/client storage.
9. `Executors.newCachedThreadPool()` trong lab chỉ để chạy requests demo; không coi cấu hình này là production-grade resource control.

### 13.4. Dự kiến policy khi gọi trực tiếp

| Request | HTTP status | Response field đáng chú ý |
| --- | --- | --- |
| `GET /catalog` | 200 | `Cache-Control: public, max-age=10, s-maxage=60`; ETag |
| `GET /validate` | 200 | `Cache-Control: public, no-cache`; ETag |
| `GET /expires` | 200 | `Date`, `Expires` và `Cache-Control: public` |
| `GET /private` + demo-a | 200 | `private, max-age=10`, `Vary: Authorization` |
| `GET /private` + demo-b | 200 | `private, max-age=10`, body B |
| `GET /private` thiếu token | 401 | `no-store` |
| `GET /sensitive` | 200 | `no-store` |
| `GET /catalog` + matching If-None-Match | 304 | ETag, Cache-Control, **không content** |

**Đừng hiểu TTL trong headers là cam kết curl đã thực hiện fresh HIT.** Các lệnh curl sau gọi origin trực tiếp; muốn kiểm tra sự khác nhau giữa browser/shared cache phải có cache implementation ở đường đi.

## 14. Thực hành trên Java lab: TTL, validator và các loại cache

Mở terminal thứ hai khi `FreshnessServer` đang chạy. Các commands này không cần Internet hoặc tài khoản thật.

### 14.1. GET public catalog và đọc max-age/s-maxage

**Linux/macOS:**

```bash
curl -i http://127.0.0.1:8095/catalog
```

**Windows PowerShell:**

```powershell
curl.exe -i "http://127.0.0.1:8095/catalog"
```

Kỳ vọng status `200`, body JSON, ETag `"catalog-v1"` và:

```http
Cache-Control: public, max-age=10, s-maxage=60
```

Giải thích: nếu một browser HTTP cache được phép store response này, nó xét `max-age=10` cho freshness. Nếu một shared cache phù hợp nhận response, nó có thể xét `s-maxage=60`. **Không có caching proxy trong lab**, nên origin vẫn xử lý mỗi lần bạn chạy curl.

### 14.2. Gửi conditional GET để nhận `304`

```bash
curl -i -H 'If-None-Match: "catalog-v1"' \
  http://127.0.0.1:8095/catalog
```

Windows PowerShell:

```powershell
curl.exe -i -H 'If-None-Match: "catalog-v1"' "http://127.0.0.1:8095/catalog"
```

Server trả `304 Not Modified` không có response content. Nó không tự chứng minh cache đã lưu body; trong ví dụ, chính bạn gửi ETag. Một cache thực phải có representation từ `200` trước đó để tái sử dụng sau khi validation thành công.

Đổi ETag:

```bash
curl -i -H 'If-None-Match: "catalog-v0"' \
  http://127.0.0.1:8095/catalog
```

Trong lab, validator không khớp nên origin trả `200` và full JSON.

### 14.3. So sánh `max-age` với `no-cache`

```bash
curl -i http://127.0.0.1:8095/catalog
curl -i http://127.0.0.1:8095/validate
```

| Endpoint | Response policy | Một HTTP cache phù hợp sẽ hiểu |
| --- | --- | --- |
| `/catalog` | `public, max-age=10, s-maxage=60` | Có thể reuse fresh khi matching và không bị directive khác buộc validate |
| `/validate` | `public, no-cache` + ETag | Có thể store, nhưng **phải validation trước reuse** |
| `/sensitive` | `no-store` | Không được lưu |
| `/private` | `private, max-age=10` | Browser/private cache có thể lưu; shared cache không được lưu |

Một GET `/validate` thứ hai trực tiếp qua curl vẫn có thể trả `200` vì **curl không tự phát conditional GET từ stored ETag**. Để thấy `304`, gửi `If-None-Match: "validate-v1"` thủ công.

### 14.4. Kiểm tra Expires

```bash
curl -i http://127.0.0.1:8095/expires
```

Response có `Date` và `Expires` cách nhau xấp xỉ 30 giây, `Cache-Control: public` nhưng không có `max-age`/`s-maxage`. Một HTTP cache phù hợp có thể dùng `Expires` làm absolute freshness deadline theo rules.

Nếu origin bổ sung `Cache-Control: max-age=5`, private cache sẽ ưu tiên explicit max-age 5 giây thay vì giữ 30 giây vì `Expires`. Nếu thêm `s-maxage=60`, shared cache dùng s-maxage tương ứng. Lab không cố ý phát các directives mâu thuẫn; dòng này là **bài thử suy luận**, không phải output thực của route hiện tại.

### 14.5. `private` và `no-store`

```bash
curl -i -H 'Authorization: Bearer demo-a' \
  http://127.0.0.1:8095/private

curl -i -H 'Authorization: Bearer demo-b' \
  http://127.0.0.1:8095/private

curl -i http://127.0.0.1:8095/sensitive
```

- Hai GET `/private` trả body A/B khác nhau, cùng `Cache-Control: private, max-age=10`; shared cache không được store các responses ấy.
- `/sensitive` có `no-store`, nên cache HTTP không được tạo stored entry dù status `200`.
- Không cho response theo user `public, s-maxage=60` chỉ để đạt shared cache HIT.

### 14.6. Request directive không sửa header response của origin

```bash
curl -i -H 'Cache-Control: max-age=0' \
  http://127.0.0.1:8095/catalog

curl -i -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8095/catalog
```

Origin lab vẫn phát response `public, max-age=10, s-maxage=60` vì nó không phải caching proxy và không có logic đổi response policy theo request directives. Với một cache thật ở giữa, các request headers ấy ảnh hưởng **reuse eligibility** theo rules.

**Một client không thể thiết lập response TTL của origin chỉ bằng việc tự gửi `Cache-Control: max-age=3600` trên request.** Nó chỉ gửi một request directive với semantics riêng.

### 14.7. Bài thực hành tính tay

Cho các response (giả định request và variant phù hợp, không có ràng buộc khác):

| Trường hợp | Cache tier | Freshness directive | Current age | Kết luận |
| --- | --- | --- | ---: | --- |
| A | Browser | `max-age=60` | 20 s | Có thể fresh HIT |
| B | Browser | `max-age=60` | 90 s | Stale, cần xử lý validation |
| C | CDN | `s-maxage=300` | 90 s | Có thể fresh HIT |
| D | CDN | `s-maxage=300` | 310 s | Stale, cần validation/response mới theo policy |
| E | Browser | `no-cache, max-age=600` | 20 s | Vẫn phải validate trước reuse |
| F | CDN | `private, max-age=600` | 20 s | Không được shared-cache lưu response private |
| G | Browser | `no-store` | 0 s | Không được lưu, không có entry để reuse |

Từ bảng, **đừng** kết luận A/C luôn HIT: còn phải có stored entry, đúng URI/`Vary` và không có request directive buộc validation.

## 15. Java HttpClient: tự giữ ETag/body để hiểu `304`

JDK `java.net.http.HttpClient` không tự tạo một **persistent HTTP response cache** chỉ vì được khởi tạo. Nó có thể tái sử dụng network connections, nhưng vẫn gửi request khi `send(...)` được gọi. Đoạn demo sau tự giữ một ETag và body trong biến Java rồi gửi conditional GET.

### 15.1. Tạo `ManualFreshnessClient.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ManualFreshnessClient {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://127.0.0.1:8095/catalog");
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest initial = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                initial, HttpResponse.BodyHandlers.ofString());

        if (first.statusCode() != 200) {
            throw new IllegalStateException(
                    "Expected 200, got " + first.statusCode());
        }

        String savedBody = first.body();
        String savedEtag = first.headers()
                .firstValue("ETag")
                .orElseThrow(() ->
                        new IllegalStateException("Missing ETag"));

        System.out.println("First: " + first.statusCode());
        System.out.println("Cache-Control: "
                + first.headers()
                       .firstValue("Cache-Control").orElse("(none)"));
        System.out.println("Date: "
                + first.headers()
                       .firstValue("Date").orElse("(none)"));
        System.out.println("Age: "
                + first.headers()
                       .firstValue("Age").orElse("(none)"));
        System.out.println("ETag: " + savedEtag);

        HttpRequest conditional = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("If-None-Match", savedEtag)
                .GET()
                .build();

        HttpResponse<String> second = client.send(
                conditional, HttpResponse.BodyHandlers.ofString());

        if (second.statusCode() == 304) {
            System.out.println("304: dùng body từng lưu:");
            System.out.println(savedBody);
        } else if (second.statusCode() == 200) {
            savedBody = second.body();
            savedEtag = second.headers()
                    .firstValue("ETag").orElse("(none)");
            System.out.println("200: representation mới:");
            System.out.println(savedBody);
            System.out.println("New ETag: " + savedEtag);
        } else {
            System.out.println("Unexpected HTTP status: "
                    + second.statusCode());
        }
    }
}
```

Chạy sau khi `FreshnessServer` đã khởi động:

```bash
javac ManualFreshnessClient.java
java ManualFreshnessClient
```

### 15.2. Đừng gọi đoạn Java này là HTTP cache production

Đoạn demo dùng hai biến `savedBody` và `savedEtag` **do code ứng dụng tự giữ**. Nó chưa thực thi:

- Store eligibility theo method/status/`Cache-Control: no-store`.
- Freshness calculation theo `Date`, `Age`, request/response timings.
- Browser/shared cache distinction và `s-maxage`.
- `Vary`/URI/tenant/authorization matching.
- Metadata update từ `304` theo RFC.
- Partial responses `206`, ETag weak/strong rules đầy đủ.
- Eviction, cache partitioning, concurrency và disk persistence.

**Dùng cùng một `HttpClient` cho hai GET chỉ có thể cải thiện connection reuse, không biến GET thứ hai thành response cache HIT.** Client vẫn gửi conditional request qua mạng. Đây là bài học về validator/304, không phải một thư viện HTTP cache.

### 15.3. Vì sao client không tự tính remaining freshness từ một header?

Ví dụ bạn có:

```text
Cache-Control: max-age=60
Date: Sun, 29 Nov 2026 09:00:00 GMT
Age: 40
```

Bạn có thể *ước lượng sơ bộ* còn 20 giây freshness nếu không có timing khác. Nhưng một client/cache chuẩn phải tính `corrected_initial_age`/`resident_time` và xét request directives, `Vary`, cacheability, `no-cache`, clock handling, etc. **Không đưa công thức `60 - 40` vào Java rồi coi đó là HTTP cache đúng chuẩn**.

Nếu mục tiêu là sử dụng HTTP response caching production, ưu tiên một implementation được kiểm thử/tuân chuẩn và cấu hình rõ, thay vì tự phát triển một cache trong controller.

### 15.4. Muốn thấy `Age` và `s-maxage` thật ở đâu?

Vì local origin server không tự có shared cache, nó **không phát `Age` như một caching intermediary** để bạn quan sát các lần reuse. Để test thực tế:

1. Cấu hình một caching proxy/CDN staging **mà bạn được phép quản trị** trước origin.
2. Xác nhận proxy tuân origin directives, không override `no-store`/`private`/Authorization.
3. Gửi GET public nhiều lần trong shared freshness window.
4. Thu proxy logs/`Cache-Status`/`Age`, kiểm tra **HIT** sau MISS đầu tiên.
5. Đợi entry stale/revalidate, xác định origin có nhận conditional request hay không.
6. Gửi các requests `no-cache`/`max-age=0`, xác minh behavior theo rules.
7. Kiểm tra private/no-store endpoints **không có shared HIT**.
8. Đo TTFB, origin request rate và byte offload, không chỉ một response status `200`.

Không chỉnh production caches nếu chưa có quyền và kế hoạch rollback; dùng staging/dữ liệu giả lập để kiểm thử.
## 16. Case study: TTL đúng hoặc sai trong từng tình huống

### 16.1. CDN giữ catalog lâu, browser kiểm tra thường xuyên

Origin trả `Cache-Control: public, max-age=60, s-maxage=600`. Browser tải lần đầu ở t=0, CDN giữ bản public.

**Phân tích:** Browser có freshness lifetime 60 giây, CDN 600 giây. Khi browser gửi request mới sau 90 giây, CDN có thể vẫn có fresh HIT; nếu browser revalidate, không nhất thiết origin được gọi. Cần xem `Age`/`Date` thay vì bắt đầu lại 60 giây từ thời điểm CDN trả xuống.

### 16.2. CDN trả `Age: 90` trong khi max-age=60

Response có `max-age=60, s-maxage=300`, `Age: 90`.

**Phân tích:** Browser **không được coi entry fresh** theo max-age 60, nhưng CDN có thể còn fresh theo s-maxage 300. Đây không phải lỗi vì hai bên “khác nội dung”, mà là hai freshness limits cho cùng response có tuổi xấp xỉ 90 giây.

### 16.3. Origin đổi giá giữa TTL

Origin thay giá ở t=20 nhưng CDN response đang fresh tới t=300.

**Phân tích:** CDN có thể tiếp tục trả representation cũ trong giới hạn policy. Nếu business yêu cầu giá thanh toán chính xác, xác minh lại tại checkout, giảm TTL hoặc có invalidation/validation thích hợp. **HTTP fresh không đồng nghĩa DB chưa thay đổi**.

### 16.4. Response `no-cache` vẫn có validator

Origin trả `Cache-Control: public, no-cache` và `ETag: "article-v3"`. Cache lưu body; lần sau origin trả `304`.

**Phân tích:** Điều này phù hợp: **lưu được**, **reuse phải validate**. `304` giúp tiết kiệm bytes nhưng vẫn có conditional upstream exchange. Đừng thay `no-cache` bằng `no-store` nếu muốn giữ lợi ích conditional reuse và dữ liệu không nhạy cảm.

### 16.5. Asset có hash nhưng URL vẫn bị ghi đè

Website trả `/assets/app.ab34.css` với `public, max-age=31536000, immutable`. Một deploy ghi bytes mới vào đúng URL đó.

**Phân tích:** Browser có thể dùng bản cũ rất lâu theo policy. Không sửa bằng cách purge CDN rồi tin mọi browser sẽ tự tải lại. **Content hash phải thay khi bytes đổi**; HTML/build references cần trỏ tới URL mới.

### 16.6. Một user logout nhưng browser còn profile private

Response `Cache-Control: private, max-age=300` chứa profile user A. A logout và B dùng cùng browser profile.

**Phân tích:** `private` chỉ ngăn shared HTTP cache lưu; nó **không xóa browser/app state khi logout**. Dữ liệu nhạy cảm nên `no-store` khi thích hợp, và ứng dụng phải quản lý client caches/bfcache/logout.

### 16.7. Shared cache lưu response theo Authorization vì s-maxage

Một API trả JSON theo bearer token nhưng gắn `Cache-Control: public, s-maxage=60` mà không có thiết kế phân tách user an toàn.

**Phân tích:** `s-maxage` thuộc nhóm directives có thể cho phép shared caching cho authorized requests theo các điều kiện của HTTP. Nếu nội dung riêng người dùng, policy là rủi ro bảo mật dù chỉ 60 giây. Không dùng `s-maxage` trên dữ liệu nhạy cảm không có thiết kế được chứng minh.

### 16.8. CDN purge nhưng browser vẫn dùng stale-về-nghiệp-vụ

Origin đổi tên sản phẩm, operator purge CDN thành công, nhưng browser đã lưu fresh copy với `max-age=600`.

**Phân tích:** Browser không nhất thiết gửi request mới nên không biết CDN đã purge. Cần chọn browser TTL phù hợp, versioned asset URLs, client state invalidation hoặc business update mechanism.

### 16.9. Redirect 308 cũ gây migration sai

Endpoint cũ phát `308 Location: https://new.example.com/...` với TTL dài. Sau đó đích thay đổi, nhưng clients tiếp tục follow redirect đã lưu.

**Phân tích:** Redirect response cũng có cache semantics. Cần rollback/invalidation design và freshness phù hợp trước domain migration. Follow redirect tạo HTTP request mới ở URL đích; không xem đây là cùng response.

### 16.10. Cached 404 che báo cáo mới

Client gọi `/reports/42` trước khi job tạo file, nhận `404` được cache. Sau khi job hoàn tất, client vẫn thấy `404` còn fresh.

**Phân tích:** Negative caching có thể hợp lệ nhưng không phù hợp workflow async. Cần status resource, TTL ngắn, purge hoặc result URL/versioning; không dùng caching của 404 như một “trạng thái đang xử lý” nếu điều đó gây hiểu nhầm.

### 16.11. Origin outage đúng lúc `must-revalidate` stale

Cache giữ stored body có `max-age=60, must-revalidate`. Entry tuổi 100 giây, origin không kết nối được.

**Phân tích:** Không được tái sử dụng stale entry khi successful validation không thể thực hiện theo ràng buộc. Không có “cache đã có body thì cứ trả” trong trường hợp policy cấm.

### 16.12. Chỉ nhìn HTTP status `200` và tưởng có HIT

Browser tải response trong 20 ms, status `200`; developer suy CDN HIT vì TTFB thấp.

**Phân tích:** Origin cũng có thể rất nhanh hoặc reuse connection. Cần `Cache-Status`/vendor cache logs, origin correlation và `Age` khi có. `200` không phải hit indicator.

### 16.13. `Age: 0` và shared cache vẫn có thể đã lưu

Một CDN trả response với `Age: 0`.

**Phân tích:** Age bằng 0 không tự chứng minh MISS; entry có thể mới được cache hoặc tuổi được báo theo độ phân giải giây. Phải xem cache status/logs, không suy quá mức từ một trường.

### 16.14. `max-age=0` ở request bị hiểu như server TTL mới

Client gửi `Cache-Control: max-age=0` rồi thấy origin trả `Cache-Control: max-age=120`.

**Phân tích:** Hai headers có roles khác nhau. Request max-age giới hạn stored response client chấp nhận, còn response max-age đặt freshness lifetime. Origin không bắt buộc đổi policy chỉ vì client yêu cầu tuổi 0.

### 16.15. `s-maxage=600` nhưng shared cache luôn MISS

Response public có s-maxage dài, CDN vẫn MISS do rule không cache responses có `Set-Cookie` hoặc query key biến thiên.

**Phân tích:** Freshness lifetime chỉ hữu ích **sau khi response được lưu đúng**. Kiểm tra storage eligibility, Authorization, vendor policy, `Vary`/key cardinality, response size, redirects và CDN bypass flags. Không chỉ tăng s-maxage thêm nữa.

### 16.16. Cache HIT 99% nhưng total download lớn

CDN fresh HIT tệp video lớn và TTFB thấp, nhưng mạng client chậm.

**Phân tích:** CDN bỏ upstream transfer, nhưng vẫn truyền nhiều bytes client–edge. Đo request hit ratio, byte offload, TTFB **và total download**. Cân nhắc Range/`206` đúng semantics nếu phù hợp.

### 16.17. Browser gửi `min-fresh=30` với entry chỉ còn 10 giây

Entry response freshness lifetime 120 giây, current age 110 giây; client cần ít nhất 30 giây freshness.

**Phân tích:** Entry có thể còn fresh theo response policy nhưng không thỏa request `min-fresh=30`. Cache phải xử lý request theo directive, không chỉ thấy “chưa hết max-age”.

### 16.18. Header `Expires` nói 2 phút, `max-age` nói 20 giây

Response có `Date=09:00`, `Expires=09:02`, `Cache-Control: max-age=20`.

**Phân tích:** Explicit `max-age` được ưu tiên hơn `Expires` trong trường hợp áp dụng; không chọn mốc dài nhất để tăng HIT. Nếu shared cache còn `s-maxage=120`, s-maxage áp dụng riêng cho shared cache.

### 16.19. CDN stale-while-revalidate trả body cũ

Một public article có `max-age=60, stale-while-revalidate=30`. CDN hỗ trợ extension, entry tuổi 70 giây và đang background refresh.

**Phân tích:** Có thể phục vụ bản stale trong window theo policy, **nhưng không nên gọi nó là fresh HIT**. User có thể nhận content cũ, cần đo stale-served và xác định nghiệp vụ chấp nhận được. Ràng buộc như `no-store` hoặc revalidation bắt buộc phải được tôn trọng.

### 16.20. Dữ liệu stale dù HTTP Age rất nhỏ

Origin response có `Age: 0`, `Date` mới, nhưng body từ Redis cache chưa invalidated.

**Phân tích:** HTTP freshness và application data freshness khác nhau. Kiểm tra Redis/application TTL, replication consistency và origin business logic; giảm CDN max-age không tự sửa dữ liệu cũ trong app cache.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Response `max-age=120` có nghĩa cache giữ response đúng 120 giây trên disk?

**Không.** Đây là freshness lifetime, không phải storage retention. Cache có thể evict trước hoặc giữ stale body để validation sau.

### Câu 2. Response `max-age=60, s-maxage=300` thì browser và CDN áp giới hạn nào?

Browser/private cache dùng `max-age=60`; CDN/shared cache dùng `s-maxage=300`, khi các điều kiện khác cho phép.

### Câu 3. `s-maxage` có mặt mà `max-age` không có, browser có TTL bằng s-maxage?

**Không.** `s-maxage` không đặt private cache freshness; browser xét `Expires` hoặc heuristic trong những trường hợp được phép và policy khác.

### Câu 4. `Age: 90` tính bằng millisecond?

**Không.** `Age` có đơn vị **giây**.

### Câu 5. CDN nhận response đã Age 40 rồi giữ thêm 50 giây. Age downstream có thể reset về 0?

**Không.** Tuổi ước lượng phải tích lũy qua hops; downstream có thể thấy age khoảng 90 giây cùng transport/residence adjustments.

### Câu 6. Browser nhận `Age: 90` với `max-age=60`, có được coi fresh thêm 60 giây?

**Không.** Entry đã vượt private freshness lifetime theo current age.

### Câu 7. Response còn fresh nhưng có `no-cache`, cache có thể reuse ngay?

**Không.** `no-cache` ở response yêu cầu successful validation trước reuse.

### Câu 8. `no-store` và `no-cache` có giống nhau?

**Không.** `no-store` cấm HTTP caching storage; `no-cache` có thể cho lưu nhưng bắt buộc validation trước reuse.

### Câu 9. `ETag` tự làm response fresh trong 5 phút?

**Không.** ETag là validator; freshness lifetime do cache directives/Expires/heuristics thích hợp.

### Câu 10. `304` có chứa JSON body mới?

**Không.** Cache dùng stored body cũ khi validation hợp lệ và cập nhật metadata.

### Câu 11. Origin trả `304` nhưng browser nhận `200` có mâu thuẫn?

**Không.** Origin có thể trả 304 cho CDN, CDN dùng stored body rồi trả 200 downstream cho browser chưa có body.

### Câu 12. Request `max-age=0` có tác dụng thiết lập response max-age=0 trên server?

**Không.** Request directive và response directive có roles khác nhau.

### Câu 13. Request `no-cache` có phải purge mọi CDN edge không?

**Không.** Nó yêu cầu validation trước khi reuse stored response cho request này, không xóa cache entries toàn mạng.

### Câu 14. `Expires` và `max-age` cùng có, cái nào ưu tiên?

`max-age` ưu tiên khi hợp lệ và áp dụng. Ở shared cache có `s-maxage` hợp lệ, s-maxage còn ưu tiên hơn.

### Câu 15. `max-age=60, must-revalidate` stale và origin down, cache có thể trả body cũ?

**Không** theo các ràng buộc `must-revalidate`, vì chưa có successful validation.

### Câu 16. `stale-while-revalidate` có nghĩa stale response tự fresh trở lại?

**Không.** Nó cho phép phục vụ stale có giới hạn khi policy/hỗ trợ cho phép, không đổi status của entry thành fresh.

### Câu 17. Response `private, max-age=60` có thể CDN shared cache lưu không?

**Không được lưu full private response** theo semantics, dù TTL còn dài. Private browser cache có thể lưu nếu điều kiện khác cho phép.

### Câu 18. Response `public, s-maxage=60` cho API theo bearer token có tự an toàn?

**Không.** `s-maxage` có tương tác đặc biệt với shared caching authorized requests; response theo user cần security/cache-key design nghiêm ngặt, thường nên private/no-store.

### Câu 19. `Date` mới có đảm bảo DB content mới nhất?

**Không.** Origin có thể tạo response mới từ một application/Redis cache cũ.

### Câu 20. Fresh CDN HIT có nghĩa client không tải body qua mạng?

**Không.** CDN HIT tránh origin hop, vẫn chuyển body CDN→client. Browser local HIT mới có thể tránh HTTP network request cho resource.

### Câu 21. Heuristic freshness áp mặc định một giờ cho tất cả `200`?

**Không.** HTTP cho heuristic trong những trường hợp được phép; con số tùy policy và metadata, không phải quy tắc mọi 200.

### Câu 22. Tại sao `Vary: Accept-Language` vẫn quan trọng khi response còn fresh?

Vì freshness không làm bản tiếng Việt phù hợp request tiếng Anh. Cache phải chọn **đúng representation** trước khi quyết định reuse.

### Câu 23. `immutable` có thể thay thế `max-age` không?

**Không.** Nó không tự định nghĩa freshness lifetime và không phải chỉ thị infinite TTL.

### Câu 24. `Age: 0` có chứng minh CDN MISS?

**Không.** Có thể response vừa được lưu hoặc có rounding/vendor behavior; cần telemetry ở cache tier.
## 18. Checklist triển khai và vận hành freshness

### 18.1. Trước khi phát `Cache-Control`

1. **Resource visibility:** response thực sự public hay theo user/tenant/session? Có chứa `Authorization`, `Cookie`, `Set-Cookie`, PII hoặc secrets không?
2. **Business tolerance:** response có thể cũ bao lâu mà vẫn đúng hợp đồng? Giá, quyền, trạng thái thanh toán có yêu cầu dữ liệu tức thời không?
3. **Cache tier:** browser/private, CDN/shared, reverse proxy hoặc Redis/application cache? Mỗi tầng có policies riêng.
4. **Method/status:** response từ GET/HEAD/redirect/404 hay operation mutate? Status có caching semantics tương ứng không?
5. **Storage eligibility:** có `no-store` hoặc `private` cấm lưu ở shared cache không? `Authorization` có giới hạn đặc biệt?
6. **Primary key/`Vary`:** method, scheme/host/path/query và các request headers chọn variant đã được phân biệt đúng?
7. **Private freshness:** `max-age` được chọn theo mức data stale tại browser chưa?
8. **Shared freshness:** `s-maxage` có cần khác browser TTL không, và có rủi ro với authorized requests không?
9. **Fallback freshness:** `Expires` có phù hợp khi thiếu max-age? Có heuristic behavior ngoài ý muốn không?
10. **Validators:** `ETag`/`Last-Modified` có đổi đúng khi representation thay đổi không? Compression/variants có validators phù hợp không?
11. **Stale rules:** có `must-revalidate`, `no-cache`, `stale-while-revalidate` hoặc `stale-if-error` không? Có mâu thuẫn business correctness?
12. **Invalidation:** khi resource thay đổi, cần purge CDN, URL versioning, browser/client invalidation hoặc app cache invalidation không?
13. **Performance:** đã đo HIT/MISS/revalidation, origin offload, bytes, TTFB p95/p99, cold/warm edge chưa?
14. **Security tests:** hai users/tenants, credentials, logout, signed URLs và cache key collision có được thử?
15. **Rollback:** nếu response sai/stale quá lâu, có thể bypass cache/purge đúng phạm vi và điều tra không?

### 18.2. Khi browser có vẻ không dùng cache

1. Response có `max-age > 0` phù hợp hay `no-store`/`no-cache`?
2. `Age` có sẵn đã vượt private `max-age` trước khi browser nhận không?
3. Entry có đúng URI, method, `Vary`/partition/context không?
4. Browser có bật Disable cache, hard reload hoặc service worker không?
5. Request có `Cache-Control: no-cache`, `max-age=0` hoặc `min-fresh` không?
6. Entry bị evict do quota/privacy partition không?
7. Resource có status/method phù hợp để store không?
8. DevTools hiển thị local HIT hay một HTTP request mạng đi CDN?
9. Có `ETag` để revalidate khi stale không?
10. Việc đo có nhầm connection reuse với HTTP response reuse không?

### 18.3. Khi CDN có vẻ không giảm origin load

1. Response có `s-maxage` hợp lệ và thực sự được CDN phép store không?
2. `private`/`no-store`/Authorization/`Set-Cookie` vendor policies có gây bypass không?
3. Có hit ratio thấp do query/key/`Vary` quá nhiều variants không?
4. `Age`/freshness lifetime có làm edge revalidate quá thường xuyên không?
5. Hot keys có stampede khi TTL hết không?
6. ETag/Last-Modified có giúp tránh full body trên revalidation không?
7. Logs có phân biệt **fresh HIT**, **304 upstream**, **MISS** và **bypass** không?
8. CDN có nhiều regions/tiers, origin shield hoặc prefetch tạo traffic upstream riêng không?
9. TTFB client và origin CPU/DB/bandwidth có cải thiện như mục tiêu không?
10. TTL dài hơn có vi phạm business/security requirements không?

### 18.4. Khi response stale gây lỗi nghiệp vụ

**Ưu tiên tính đúng và bảo mật.** Tạm ngừng cached route hoặc purge có kiểm soát theo runbook; phân biệt browser/CDN/application caches. Đối chiếu một request cùng URI, method, credentials và `Vary` ở:

- Origin trực tiếp và data source.
- CDN/edge đang phục vụ.
- Browser/private cache và application/SPA state.

Ghi `Date`/`Age`/`Cache-Control`/`ETag`, xác minh validator đã đổi khi representation đổi, xác định key/variant/region, kiểm tra invalidation propagation, rồi bổ sung regression tests. Không chỉ tăng `max-age` để đạt dashboard HIT tốt hơn.

### 18.5. Bảng quyết định nhanh

| Mục tiêu | Hướng chính sách cần xét | Điều dễ quên |
| --- | --- | --- |
| Static asset URL bất biến | `public, max-age` dài, `immutable` khi phù hợp | Phải đổi URL khi bytes đổi |
| Nội dung public có nhiều lượt đọc | `max-age` và có thể `s-maxage` dài hơn ở CDN | Origin update cần freshness/invalidation contract |
| Browser cần kiểm tra thường, CDN vẫn cần giảm tải | `max-age` ngắn, `s-maxage` dài hơn | `Age` không reset ở browser |
| Muốn dùng body cache nhưng kiểm tra mỗi lần | `no-cache` + ETag | `304` vẫn cần request, không phải fresh HIT |
| Không muốn HTTP cache lưu dữ liệu | `no-store` | Còn TLS, auth, logs, app state |
| Personalized nhưng local cache được phép | `private, max-age` phù hợp | Logout/switch-user và client state |
| Origin lỗi và public stale chấp nhận được | Stale extensions khi phù hợp, có giới hạn | Không vượt `must-revalidate`/security |
| Thấy cached 404/redirect cũ | TTL ngắn/purge/revalidation/URL version | Negative/redirect cache cũng ảnh hưởng UX |
| Cần read-your-writes | Invalidation, version, bypass/revalidation theo contract | TTL ngắn không tự là strong consistency |

## 19. Những điểm phải nhớ

**Freshness lifetime** là khoảng tuổi cho phép của representation; **current age** là tuổi thực tế ước lượng tại cache đang xét; **remaining freshness** là phần thời gian còn lại để có thể tái sử dụng như fresh trong những điều kiện khác phù hợp.

- **Response `max-age=N`:** đặt freshness lifetime N giây cho cache áp dụng.
- **Response `s-maxage=N`:** dùng cho **shared caches**, ưu tiên hơn max-age/Expires trong phạm vi shared cache; không phải TTL của browser.
- **`Date` và `Age`:** giúp cache tính tuổi tích lũy qua các hop; không reset TTL khi response đến một cache mới.
- **Request `max-age=N`:** ràng buộc tuổi stored response client chấp nhận, khác với response max-age; request `no-cache` buộc validation trước reuse.
- **`no-cache` khác `no-store`:** có thể lưu nhưng phải validate, so với không được lưu trong HTTP cache.
- **`private` khác `public`:** shared caching có ranh giới dữ liệu; `s-maxage` trên authorized response cần đặc biệt thận trọng.
- **`Expires` và heuristic freshness:** là những cơ chế khác khi không có directives ưu tiên tương ứng; không đặt một TTL “mặc định 1 giờ” tùy tiện.
- **`ETag`/`Last-Modified` và `304`:** kiểm tra representation còn hợp lệ và giúp tránh truyền lại body; `304` không chứa body mới.
- **`must-revalidate` và stale extensions:** quyết định khi nào được phép dùng entry quá freshness window; stale không tự được hợp lệ khi origin lỗi.
- **Browser fresh HIT khác CDN fresh HIT khác 304 revalidation:** tiết kiệm mạng, upstream requests và bytes ở các mức khác nhau.
- **HTTP/1.1, HTTP/2, HTTP/3 giữ nguyên ngữ nghĩa caching**, dù khác transport/framing và cách reuse connection.
- **TTL là lựa chọn sản phẩm và vận hành**, cần xét tính đúng, chi phí stale, bảo mật, invalidation và phép đo từ thực tế.

Hãy luôn hỏi: **“Response này đã bao nhiêu tuổi theo `Date`/`Age`?”, “Cache tier này phải dùng `max-age` hay `s-maxage`?”, “Entry có matching request và được phép reuse mà chưa validation hay không?”**. Khi trả lời đúng ba câu hỏi ấy, bạn sẽ thiết kế freshness giúp **giảm độ trễ, giảm tải origin và giữ giao tiếp HTTP client–server đúng ngữ nghĩa**.
