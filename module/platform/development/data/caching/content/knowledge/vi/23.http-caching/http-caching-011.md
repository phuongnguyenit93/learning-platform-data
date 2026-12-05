# Phục vụ dữ liệu cũ với stale-while-revalidate và stale-if-error

## 1. Tình huống: cache hết hạn nhưng người dùng vẫn đang chờ

Giả sử API công khai trả danh mục sản phẩm trên trang chủ. Response trước đó đã được cache trong CDN, edge proxy hoặc browser. Sau 60 giây, response không còn được coi là *fresh*. Nếu mọi request sau mốc này đều chờ ứng dụng gọi database, cache có thể tạo hai vấn đề:

- **Độ trễ đột biến:** request đầu tiên sau TTL phải chờ origin tải lại nội dung.
- **Cache stampede:** hàng nghìn request đến cùng lúc có thể cùng nạp một tài nguyên, làm quá tải origin.

Một cách giải quyết là **có điều kiện cho phép trả bản cache cũ (stale)** trong một khoảng thời gian ngắn, đồng thời làm mới nền hoặc trong trường hợp origin lỗi. HTTP cung cấp hai chỉ thị phản hồi thường dùng:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
ETag: "catalog-v43"
Vary: Accept-Language
```

Ý nghĩa chính:

- `max-age=60`: response được coi là fresh trong khoảng 60 giây theo tuổi HTTP của nó.
- `stale-while-revalidate=30`: cache có thể phục vụ bản stale trong **30 giây tiếp theo** trong lúc kích hoạt revalidation nền theo chính sách/hỗ trợ.
- `stale-if-error=600`: nếu xảy ra lỗi phù hợp trong lúc kiểm tra lại hoặc lấy dữ liệu, cache có thể phục vụ bản cũ trong **tối đa 600 giây sau khi hết freshness**.

Các cửa sổ này không cộng nối thành một hàng duy nhất `60 + 30 + 600`. Chúng là **hai quyền sử dụng stale cho những điều kiện khác nhau**, cùng đo từ khi response trở thành stale. Bài sẽ diễn giải chính xác ở phần dòng thời gian.

Nội dung thuộc chương **Cache HTTP** của module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn trong khi kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành TTL, invalidation, chống stampede, cache phân tán; áp dụng Caffeine, Redis và Spring Cache rồi đo hiệu quả vận hành. Bài tập trung vào **HTTP cache ở browser/CDN/reverse proxy** và cách phối hợp lớp ứng dụng, không nhầm hai chỉ thị HTTP với API TTL của Redis.

Sau bài học, bạn cần:

1. Phân biệt **fresh**, **stale**, revalidation, response age và cache retention.
2. Tính đúng cửa sổ `max-age`, `stale-while-revalidate`, `stale-if-error` và điều kiện được phục vụ stale.
3. Hiểu `ETag`, `If-None-Match`, phản hồi `304 Not Modified` và quy trình thay thế entry sau `200 OK`.
4. Chọn chính sách cho tài nguyên công khai/riêng tư, xét `Vary`, `Authorization`, `no-store` và mức độ rủi ro của dữ liệu.
5. Triển khai header HTTP trong Spring và mô hình ứng dụng với Caffeine/Redis có giới hạn stale, load concurrency và lỗi nguồn.
6. Kiểm thử thời gian, lỗi mạng, 5xx, cache stampede, xóa cache, cập nhật revision và đo hiệu quả vận hành.

## 2. Các lớp cache khác nhau: ai phục vụ bản stale?

```mermaid
flowchart LR
    U["Browser"] --> CDN["CDN / reverse proxy"]
    CDN --> API["Spring Boot origin"]
    API --> L1["Caffeine L1"]
    API --> L2["Redis L2"]
    API --> DB["Database / source"]
    L1 -. "miss" .-> L2
    L2 -. "miss" .-> DB
```

Có hai khái niệm cần tách rõ:

**HTTP caching:** một browser hoặc shared cache nhận các HTTP response headers, quyết định có dùng lại response, khi nào revalidate và khi nào có thể trả stale. `stale-while-revalidate` và `stale-if-error` là **HTTP Cache-Control response directives**, được cache tuân thủ theo hỗ trợ và chính sách.

**Application caching:** Spring service có thể dùng Caffeine L1 hoặc Redis L2 để cache DTO/data snapshot. Các cache này **không tự hiểu** chuỗi `Cache-Control` trên HTTP response. Ứng dụng muốn tương tự SWR/SIE ở data layer phải chủ động thiết kế **soft expiry, hard stale limit, background refresh và fallback**.

Không nên thấy browser trả `Age: 75` rồi kết luận Redis có key TTL 75 giây: HTTP age và Redis expiration là hai thước đo khác nhau. Cũng không xem việc đặt `@Cacheable` là đã kích hoạt SWR cho mọi CDN.

### 2.1. Ai chịu trách nhiệm về dữ liệu?

| Tầng | Đối tượng cache | Điều khiển độ mới | Lưu ý |
| --- | --- | --- | --- |
| Browser/private cache | HTTP response theo URL và các điều kiện liên quan | `Cache-Control`, `Age`, validators | Phụ thuộc browser và request cache mode |
| CDN/shared HTTP cache | Response cho nhiều client | Headers + CDN policy | Phải tránh chia sẻ response riêng tư |
| Reverse proxy HTTP | Response từ upstream | HTTP caching semantics + cấu hình proxy | SWR/SIE support khác giữa sản phẩm/version |
| Caffeine JVM | Java object/snapshot | Expiration/refresh API hoặc logic service | Mỗi pod có bản riêng |
| Redis L2 | Bytes/objects theo key | Redis TTL và application policy | Replication/failover có thể stale |
| Database | Bản ghi có thẩm quyền | Transaction, revision, policy nghiệp vụ | Không phải một cache |

**Một chỉ thị chỉ có tác dụng khi tầng nhận response có hỗ trợ và cấu hình phù hợp.** Nếu CDN bỏ qua `stale-while-revalidate`, header vẫn hợp lệ nhưng thực tế không có background refresh ở edge.

## 3. Freshness, staleness và lưu trữ entry là ba khái niệm

Một response được cache không mặc nhiên *fresh* suốt thời gian nó còn trong RAM/disk. Trong HTTP:

- **Fresh:** tuổi response chưa vượt freshness lifetime được tính.
- **Stale:** response không còn fresh; chỉ được dùng lại trong điều kiện cache protocol và directive cho phép.
- **Evicted/absent:** response không còn trong cache. Không có gì để trả stale, dù `stale-if-error` vẫn còn hiệu lực theo lý thuyết.

Để phục vụ stale, cache **phải giữ bản cũ** qua thời điểm hết freshness. Nếu backend xóa ngay khi hết TTL soft thì SWR/SIE chỉ có tên, không có value để trả.

Ví dụ một response với freshness 60 giây có thể được giữ trong nội bộ cache dài hơn để phục vụ lúc stale theo các điều kiện phù hợp. Nhưng **không phải mọi HTTP cache đều cam kết giữ entry tới hết stale window**: eviction do áp lực dung lượng hoặc policy vẫn có thể xóa sớm.

### 3.1. Tuổi HTTP không chỉ là thời gian từ lần ghi vào Redis

Các HTTP cache sử dụng mô hình **Age** tính từ thời điểm response được tạo/nhận và thông tin về thời gian tồn tại qua các hop. Ví dụ:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Age: 20
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

Khi một cache nhận response đã có `Age: 20`, không được coi bản đó còn đủ **60 giây fresh mới** từ lúc nhận. Về cơ bản, chỉ còn khoảng 40 giây freshness nếu không có yếu tố điều chỉnh khác. Trong giao thức HTTP còn có phép tính current age dựa trên `Date`, `Age` và thời gian lưu tại cache; ví dụ ở đây chỉ rút gọn để dễ hiểu.

### 3.2. Công thức tư duy

Gọi:

- `F`: freshness lifetime hợp lệ của HTTP response, ví dụ 60 giây.
- `A`: current age của response, đã tính theo thuật toán HTTP cache.
- `SWR`: số giây cho phép stale trong lúc revalidate.
- `SIE`: số giây cho phép stale khi có lỗi phù hợp.

```text
Fresh:                      A < F
Stale:                      A >= F
SWR window:                 F <= A < F + SWR
SIE window nếu gặp lỗi:      F <= A < F + SIE
Quá cả hai cửa sổ:          A >= F + max(SWR, SIE)
                            => không có quyền stale từ hai chỉ thị này.
```

Đây là **mô hình tính tuổi đơn giản hóa**, không thay thế toàn bộ quy tắc HTTP freshness/revalidation, các directive có mức ưu tiên khác nhau, hoặc cache policy cụ thể. Dấu biên đúng tuyệt đối tại giây hết hạn còn phụ thuộc cách làm tròn; khi kiểm thử, nên tránh khẳng định exact millisecond tại boundary mà không theo đúng thuật toán của cache đang dùng.

## 4. `stale-while-revalidate`: giảm thời gian người dùng phải chờ

Một request tới khi response không còn fresh nhưng vẫn nằm trong SWR window có thể:

1. Nhận response stale **ngay** từ HTTP cache.
2. Kích hoạt hoặc tham gia một công việc **revalidation nền** để cập nhật cached response.
3. Request sau dùng response đã được làm mới nếu revalidation thành công.

```mermaid
sequenceDiagram
    participant C as Browser/client
    participant E as HTTP cache/CDN
    participant O as Spring origin
    C->>E: GET /catalog (Age > max-age)
    Note over E: Stale nhưng trong SWR window
    E-->>C: 200 với body cũ, Age cho biết độ tuổi
    E->>O: Background conditional GET + If-None-Match
    O-->>E: 304 Not Modified hoặc 200 nội dung mới
    Note over E: Cập nhật metadata hoặc thay cached response
    C->>E: GET /catalog lần sau
    E-->>C: Response đã revalidate nếu thành công
```

Điểm mạnh: request đầu tiên sau expiration **không bị cộng thẳng chi phí DB/origin** vào latency cảm nhận khi cache hỗ trợ stale response. Nhưng response của request đó có thể cũ.

### 4.1. SWR không phải cron job

Một hiểu nhầm phổ biến: `stale-while-revalidate=30` có nghĩa “cứ 30 giây tự tải lại một lần”. **Không đúng.** SWR là **quyền sử dụng stale trong thời gian revalidation được kích hoạt**, thường bởi request tới lúc response đã stale.

Nếu **không có request** trong cửa sổ SWR, cache không bắt buộc chạy một tác vụ nền trước đó. Request đầu tiên tới khi SWR window đã hết thường phải xử lý theo nhánh thông thường (chờ revalidation hoặc dùng fallback khác nếu có điều kiện).

### 4.2. Không phải client nào cũng hiểu SWR giống nhau

CDN, reverse proxy, browser và service worker có thể:

- Không hỗ trợ directive này;
- Có chế độ cache/revalidation riêng;
- Gộp revalidation cùng key, hoặc không;
- Chỉ giữ entry stale khi còn capacity;
- Tuân thủ request cache directives/authorization theo chính sách riêng.

**Không hứa latency cố định chỉ từ response header.** Hãy kiểm chứng qua một cache thật đang sử dụng, bằng log origin và response Age/Cache-Status nếu được xuất.

## 5. `stale-if-error`: khả dụng khi origin gặp lỗi

`stale-if-error` cho phép cache phục vụ response đã stale **khi xảy ra lỗi phù hợp**, thay vì chuyển thẳng lỗi lên người dùng, miễn response còn trong cửa sổ cho phép.

Các ví dụ lỗi thường được xét:

- Origin tạm không kết nối được;
- DNS/network/connection failure hoặc timeout tới origin, theo chính sách cache;
- HTTP 500/502/503/504 hoặc những lỗi server tương ứng được cache coi là phù hợp.

```mermaid
sequenceDiagram
    participant U as Client
    participant E as CDN/cache
    participant O as Spring origin
    U->>E: GET /catalog
    Note over E: Cached response stale, SIE vẫn hợp lệ
    E->>O: Revalidation / fetch
    O-->>E: 503 Service Unavailable
    E-->>U: 200 stale cached body (nếu được phép)
    Note over E: Ghi nhận stale-if-error fallback
```

**SIE khác SWR:** SIE không nhất thiết làm request trả ngay ở thời điểm đầu. Khi cache cần thử origin để biết có lỗi hay không, người dùng có thể đợi tới khi origin lỗi/timeout rồi mới nhận stale. Do đó SIE cải thiện **availability** trong sự cố, nhưng có thể vẫn ảnh hưởng p95/p99 nếu origin timeout dài.

### 5.1. Không che mọi kết quả khác thành lỗi server

Một response mới `404 Not Found`, `410 Gone` hoặc một quyết định phân quyền `403 Forbidden` có thể là **thông tin nghiệp vụ mới và hợp lệ**, không phải origin outage. Không nên trả bản stale `200 OK` chỉ vì kết quả mới là 4xx, trừ khi hệ thống có hợp đồng đặc biệt đã được đánh giá an toàn và phù hợp chuẩn/cache policy.

Nhất là khi dữ liệu bị xóa hoặc quyền bị thu hồi, trả stale có thể lộ nội dung không còn được phép.

### 5.2. Fallback stale không nên thay đổi status lỗi nguồn trong monitoring

Nếu origin trả 503 nhưng CDN phục vụ stale 200, dashboard chỉ nhìn status client có thể thấy 100% thành công, trong khi origin đang hỏng.

Cần đo riêng:

```text
edge_client_2xx_rate         // user-facing availability
origin_5xx_rate              // lỗi thật ở nguồn
stale_if_error_served_total  // số lần dùng bản cũ vì lỗi
stale_age_seconds            // độ tuổi response cũ phục vụ user
origin_revalidation_timeout  // số timeout ở đường kiểm tra lại
```

Đây là **tên metric gợi ý**, không phải tất cả CDN/HTTP cache xuất sẵn.

## 6. Dòng thời gian khi dùng cả hai directive

Giả sử response được cache từ lúc current age = 0, với:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
```


```text
Tuổi response A (giây):

0                    60          90                          660
|--------------------|-----------|----------------------------|
        FRESH          SWR         Chỉ có thể SIE nếu lỗi phù hợp
                       window      (khi response còn giữ và được phép)

0 <= A < 60:       fresh => có thể trả ngay không hỏi origin.
60 <= A < 90:      stale => có thể trả ngay và revalidate nền (SWR).
90 <= A < 660:     stale => không còn SWR, nhưng có thể SIE nếu lỗi.
A >= 660:         hai stale window đã hết => không dùng stale dựa trên chúng.
```

**SIE bắt đầu từ mốc hết freshness, không bắt đầu ở cuối SWR.** Ví dụ `stale-if-error=600` cho phép stale tới `60 + 600 = 660` giây theo current age, không phải `60 + 30 + 600 = 690`.

### 6.1. Bảng quyết định theo age và tình trạng origin

| Age | Trạng thái | Quyết định điển hình |
| ---: | --- | --- |
| 20 s | Fresh | Dùng cached response theo policy; chưa cần origin |
| 75 s | Stale, trong SWR | Có thể trả stale ngay, đồng thời revalidate |
| 75 s | Origin lỗi | Có thể trả stale theo SWR/SIE khi điều kiện phù hợp |
| 110 s | Stale, ngoài SWR | Thường cần đợi revalidation; nếu origin lỗi, có thể dùng SIE |
| 500 s | Origin 503 | Có thể dùng stale-if-error nếu response còn và directive hợp lệ |
| 500 s | Origin trả 200 mới | Không tự che response mới bằng stale; cập nhật cache |
| 700 s | Origin 503 | Không còn được dùng stale chỉ dựa trên hai cửa sổ này |

**Bảng không thay thế chính sách của cache implementation.** Một shared cache có thể chọn evict entry trước 500 giây hoặc áp giới hạn stale thấp hơn, khi đó không còn response để fallback.

### 6.2. Đo Age thay vì so giờ hệ thống một cách tùy ý

HTTP có cơ chế tính current age; một response qua nhiều proxy có thể đã “già” trước khi vào cache cuối. Khi ứng dụng tự triển khai tại data layer, phải có `loadedAt` hoặc `validUntil` được chuẩn hóa và cách xử lý clock skew/monotonic time; không suy từ `Redis TTL` rằng body chắc chắn đã được tải từ DB đúng N giây trước.

## 7. Revalidation bằng `ETag` và `304 Not Modified`

SWR/SIE hiệu quả hơn khi origin hỗ trợ **conditional request**. Một response có ETag:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
ETag: "catalog-v43"
Vary: Accept-Language

{"revision":43,"items":[...]}
```

Khi response stale, cache có thể gửi:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v43"
Accept-Language: vi-VN
```

Nếu representation chưa thay đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v43"
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=600
Vary: Accept-Language
```

Cache **không cần tải lại toàn body**: nó cập nhật thông tin liên quan theo quy tắc HTTP rồi có thể phục vụ nội dung đã lưu với freshness mới. Nếu representation thay đổi, origin trả `200 OK` và body/ETag mới, cache thay entry.

### 7.1. ETag là validator, không phải TTL

ETag cho phép xác định representation có thay đổi hay không. Nó **không chỉ định entry còn fresh bao lâu**. Freshness vẫn dựa vào `Cache-Control`, `Expires` và quy tắc HTTP tương ứng.

Một ETag ổn định cần phản ánh representation thực sự được cache. Nếu body thay đổi theo `Accept-Language`, ETag/`Vary` phải cho cache phân biệt biến thể. Nếu service đưa JSON khác nhau theo quyền user, không được phát một ETag “chung toàn hệ thống” rồi biến variant cá nhân thành public cache.

### 7.2. `Last-Modified` là một validator khác

Khi không có ETag, có thể sử dụng `Last-Modified` với `If-Modified-Since`, nhưng độ chính xác thời gian và mô hình update có thể kém hơn một version validator đáng tin. Không dùng timestamp tải ở cache `loadedAt` làm `Last-Modified` nếu không phản ánh thời điểm resource thực sự thay đổi.

### 7.3. `304` không phải response lỗi

`304 Not Modified` nghĩa là **conditional request được xử lý thành công và representation không thay đổi**. Không tính nó vào origin error rate hoặc kích hoạt `stale-if-error` như một 5xx. Khi cập nhật cached response sau 304, cache phải tuân theo metadata/revalidation rules của HTTP chứ không tự coi response là hoàn toàn mới mà bỏ các header quan trọng.

## 8. Những directive xung đột hoặc cần đặc biệt thận trọng

Không phải có `stale-while-revalidate` là cache được phép phục vụ stale trong mọi trường hợp. Các directive khác có thể yêu cầu nghiêm ngặt hơn:

| Directive/đặc tính | Tác động | Nguyên tắc |
| --- | --- | --- |
| `no-store` | Chỉ thị không lưu response theo HTTP caching | Không thiết kế SWR/SIE trên response không được lưu |
| `no-cache` | Response đã lưu cần revalidate trước khi tái sử dụng theo quy tắc | Tránh giả định được phục vụ stale không cần xác minh |
| `must-revalidate` | Yêu cầu nghiêm ngặt khi response đã stale | Không trộn vô tư với SWR/SIE; đánh giá tương tác theo chuẩn/cache thực |
| `proxy-revalidate` | Ràng buộc revalidation cho shared cache | Không giả định shared CDN được tự ý trả stale |
| `private` | Shared cache không được lưu nội dung như response public | Nếu cache tại browser, vẫn phải xét tính nhạy cảm và độ mới |
| `s-maxage` | Freshness lifetime dành cho shared cache | Có thể khác `max-age` của browser; tính cửa sổ stale theo tầng |
| `Vary` | Chỉ dùng lại response cho request phù hợp các field nêu | Không dùng bản vi-VN cho en-US khi representation khác |
| `Authorization`/`Set-Cookie` | Có yêu cầu đặc biệt về cache shared và rủi ro cá nhân hóa | Không đặt `public` cho dữ liệu riêng tư chỉ vì muốn CDN hit |

**Ưu tiên không kết hợp `must-revalidate` hoặc `no-cache` với mong muốn trả stale** khi chưa kiểm chứng chính xác ngữ nghĩa và support của hệ thống. Nếu nghiệp vụ yêu cầu không bao giờ trả stale, cấu hình directive và application policy nhất quán với yêu cầu đó, thay vì bật cả SWR lẫn chế độ cấm stale.

### 8.1. Không dùng SWR/SIE cho mọi endpoint

Các ví dụ thường **không phù hợp để phục vụ stale không kiểm chứng**:

- Quyền truy cập vừa bị thu hồi; dữ liệu chứa thông tin cá nhân của caller khác.
- Giá chốt đơn, số dư, hạn mức hoặc trạng thái thanh toán cần bảo đảm hiện thời.
- Thông báo bảo mật, quyết định access control hoặc metadata tuân thủ quy định.
- Kết quả `404/410` sau khi xóa nội dung cần được phản ánh ngay.

Các ví dụ thường **có thể cân nhắc** SWR/SIE theo business stale budget:

- Danh mục bài viết công khai, footer, cấu hình giao diện ít đổi.
- Dữ liệu thống kê tổng hợp có thời gian cập nhật rõ.
- Trang thông tin sản phẩm công khai nơi độ cũ vài phút đã được chấp nhận, nhưng **không dùng giá cache làm giá chốt giao dịch**.

## 9. `max-age` và `s-maxage`: browser và CDN có thể thấy hai cửa sổ khác nhau

`max-age` áp dụng cho freshness của response theo cache policy thông thường; `s-maxage` cho phép quy định một freshness lifetime riêng cho **shared cache** như CDN. Ví dụ:

```http
Cache-Control: public, max-age=0, s-maxage=120, stale-while-revalidate=30, stale-if-error=300
ETag: "public-home-v17"
```

Với một **shared cache tuân thủ `s-maxage`**, freshness lifetime có thể là 120 giây; cửa sổ SWR sau đó đến 150 giây và SIE đến 420 giây tính theo current age. Với **private cache/browser**, `max-age=0` không cho một freshness window tương tự; việc sử dụng stale và revalidation phụ thuộc ngữ nghĩa directive được hỗ trợ ở tầng đó.

```text
CDN:     fresh 0–120s; SWR 120–150s; SIE tới 420s khi có lỗi
Browser: fresh lifetime = 0s; cần tuân thủ request/response rules
```

Đây là cách diễn giải để **lập kế hoạch theo từng tầng**, không phải cam kết hành vi browser/CDN của một sản phẩm cụ thể. Một số CDN có TTL override, bypass và stale-on-error policy riêng; có thể tách `Surrogate-Control` hoặc cơ chế vendor-specific khi cần, nhưng phải kiểm thử chính sản phẩm đó.

### 9.1. Đừng dùng `s-maxage` để “chữa” API cá nhân hóa

Nếu response phụ thuộc user/tenant/role mà CDN không có cơ chế partition và authorization đúng, `public`/`s-maxage` có thể khiến shared cache lưu response mà user khác nhìn thấy.

Một danh mục **thật sự công khai** có thể dùng shared cache; một giỏ hàng/đơn đặt hàng thường cần `private` hoặc `no-store` tùy hợp đồng, và xác thực/ủy quyền ở origin. Header HTTP không thay việc kiểm tra phân quyền.

## 10. `Vary` và cache key: stale không được lấy nhầm biến thể

Giả sử cùng URL `/catalog` trả hai ngôn ngữ:

```http
GET /catalog HTTP/1.1
Accept-Language: vi-VN
```

và:

```http
GET /catalog HTTP/1.1
Accept-Language: en-US
```

Nếu response thay đổi theo header, origin nên khai báo điều kiện chọn biến thể:

```http
Vary: Accept-Language
```

Shared HTTP cache phải xét `Vary` theo quy tắc reuse response; không được vô tư dùng body tiếng Việt cho request tiếng Anh. Ngược lại, thêm quá nhiều field vào `Vary` có thể làm **tăng số variants**, giảm hit rate và tăng chi phí edge.

### 10.1. Vary khác với key của Caffeine và Redis

`Vary` làm việc ở **HTTP representation layer**. Spring `@Cacheable(key="#sku")` trong service **không tự thêm ngôn ngữ**, cho dù HTTP response đã có `Vary: Accept-Language`. Nếu DTO service cũng phụ thuộc locale, cache key ứng dụng phải chứa **locale đã canonicalize**:

```java
@Cacheable(
    cacheNames = "catalogTranslationsV2",
    key = "#p0 + ':' + #p1"
)
public CatalogSnapshot getCatalog(
        String tenantId, String canonicalLanguageTag) {
    return repository.loadCatalog(tenantId, canonicalLanguageTag);
}
```

Đây chỉ là ví dụ vùng data cache; cần key encoding tránh delimiter collision khi input không được validate. `Vary` bảo vệ HTTP variants, còn `KeyGenerator`/SpEL bảo vệ variants trong application cache.

### 10.2. Tránh nổ cardinality của `Accept-Language`

Các header có thể rất dài:

```text
vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7
vi-VN,vi;q=0.8,en-US;q=0.6
```

Nếu origin chỉ hỗ trợ hai ngôn ngữ, có thể chuẩn hóa đầu vào thành `vi-VN`/`en-US` và dùng đường URL/edge key có namespace canonical tương ứng. Nhưng **đừng chỉ chuẩn hóa value tại origin mà quên HTTP cache đang key theo raw `Vary` request headers**: cần thiết kế đường routing/cache policy nhất quán, kiểm chứng trên CDN thật.

## 11. Cấu hình header HTTP trong Spring Boot

`Cache-Control` của response là metadata HTTP. Với Spring MVC, có thể đặt header rõ ràng từ controller/service boundary. Ví dụ public catalog:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class PublicCatalogController {
    private static final String PUBLIC_CACHE_POLICY =
        "public, max-age=60, stale-while-revalidate=30, " +
        "stale-if-error=600";

    private final CatalogService catalogService;

    public PublicCatalogController(CatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @GetMapping(
        value = "/public/catalog",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<CatalogSnapshot> catalog(
            @RequestHeader(
                value = HttpHeaders.ACCEPT_LANGUAGE,
                defaultValue = "vi-VN") String acceptLanguage) {

        String localeTag =
            catalogService.resolveAllowedLocale(acceptLanguage);
        CatalogSnapshot snapshot =
            catalogService.loadPublishedCatalog(localeTag);

        // ETag là định danh representation, không chỉ timestamp load.
        String etag = "catalog-" + localeTag + "-" +
            snapshot.dataRevision();

        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, PUBLIC_CACHE_POLICY)
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT_LANGUAGE)
            .eTag(etag)
            .body(snapshot);
    }
}
```

`CatalogService`, `CatalogSnapshot` và các method domain chưa được định nghĩa trong snippet. `resolveAllowedLocale` phải map/validate header thành một ngôn ngữ hỗ trợ và `loadPublishedCatalog` chỉ trả dữ liệu **công khai, được phép chia sẻ**. Mã trên minh họa phát header; nó **chưa tự tối ưu `If-None-Match` thành 304**, và cũng chưa khởi tạo một CDN hay một job background refresh.

### 11.1. Thêm conditional GET để giảm tải body

Luồng pseudo Spring:

```text
GET /public/catalog + If-None-Match: "catalog-vi-VN-43"
  -> Xác định revision hiện tại của representation phù hợp.
  -> Nếu validator request khớp:
       trả 304 Not Modified cùng metadata phù hợp.
     Ngược lại:
       lấy representation mới và trả 200 + body + ETag.
```

Spring MVC có các helper như `WebRequest.checkNotModified` để xử lý conditional request theo ngữ nghĩa framework. Khi dùng, phải test `If-None-Match`, biến thể `Vary`, 304 headers, weak validators và thứ tự kiểm tra điều kiện HTTP; **không** chỉ dùng `String.equals` với raw header vì `If-None-Match` có thể chứa danh sách ETag và quy tắc so sánh đặc thù.

Để ETag validation thật sự giảm tải nguồn, origin cần có đường lấy **revision/metadata rẻ hơn việc tính toàn bộ body**. Nếu để xây ETag vẫn phải query/tính toàn bộ payload rồi mới trả 304, chỉ tiết kiệm băng thông response chứ chưa giảm được công việc backend tương ứng.

### 11.2. Với endpoint riêng tư

```http
Cache-Control: private, no-store
```

Ví dụ trên chủ ý thể hiện một quyết định **không lưu** cho tài nguyên nhạy cảm; kết hợp `private` và `no-store` hơi dư nhưng nêu rõ ý định. Không dùng bản public `stale-if-error` của catalog cho hồ sơ thanh toán hay thông tin quyền. Với dữ liệu cá nhân ít nhạy hơn có thể có policy private caching khác, nhưng cần xác định rõ threat model và thời điểm quyền thay đổi.

## 12. HTTP header không tự bật SWR ở Redis hoặc Caffeine

Giả sử service đang dùng:

```java
@Cacheable(cacheNames = "catalog", key = "#localeTag")
public CatalogSnapshot catalog(String localeTag) {
    return repository.load(localeTag);
}
```

Nếu cấu hình Caffeine `expireAfterWrite(60s)`, entry thường **không được dùng sau expiry** theo lookup thông thường. Response controller có `stale-while-revalidate=30` không khiến `@Cacheable` tự trả một DTO đã hết TTL.

Tương tự, Redis `SET key value EX 60` sẽ làm key hết hạn sau 60 giây; nếu ứng dụng muốn giữ stale 10 phút cho `stale-if-error` ở **data cache**, phải có **một retention policy dài hơn freshness** và tách rõ điều kiện phục vụ.

### 12.1. Thiết kế soft TTL và hard retention

```text
CacheEntry {
    payload
    dataRevision
    loadedAt
    freshUntil             = loadedAt + 60s
    swrUntil               = freshUntil + 30s
    staleIfErrorUntil      = freshUntil + 600s
}

Physical retention:
    giữ entry ít nhất tới staleIfErrorUntil khi policy cho phép,
    có thể evict sớm vì capacity nhưng không phục vụ quá hạn.
```

Với Redis, có thể đặt TTL vật lý khoảng `60 + 600` giây hoặc hơn một biên an toàn, nhưng **thời gian còn nằm trong Redis không có nghĩa entry vẫn fresh**. Với Caffeine có thể giữ entry bằng expiration dài hơn soft TTL và tự kiểm tra `freshUntil/swrUntil/staleIfErrorUntil` ở service. Các mốc phải được cập nhật chỉ khi nạp/kiểm chứng hợp lệ, không tự gia hạn do request hit stale.

### 12.2. Cảnh báo: hai bộ TTL độc lập làm khó vận hành

```text
HTTP CDN freshness 60s
Application data cache freshness 300s
DB data revision đổi tại t=100s
```

Khi CDN revalidate ở t=120s, origin có thể trả data cũ từ Caffeine/Redis vẫn coi là fresh 300s, rồi CDN cấp tiếp một vòng `max-age=60`. Như vậy revalidation HTTP thành công **không chứng minh đã đọc dữ liệu mới nhất của DB**.

Phải định nghĩa **staleness budget end-to-end**, không đơn thuần cộng TTL của từng lớp rồi hy vọng độ mới đáp ứng SLO.

## 13. Caffeine `refreshAfterWrite` và HTTP SWR: giống mục tiêu, khác bảo đảm

Caffeine có `refreshAfterWrite` cho `LoadingCache`/`AsyncLoadingCache`, nhưng nó là cơ chế **refresh của Java cache**, không phải việc parsing `Cache-Control` HTTP.

Ví dụ:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, CatalogSnapshot> catalog = Caffeine.newBuilder()
    .maximumSize(5_000)
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(12))
    .recordStats()
    .build(localeTag ->
        repository.loadWithTimeout(localeTag));
```

Ở đây, entry đến ngưỡng 60 giây có thể được **refresh khi có truy cập** và trong một số trường hợp được phục vụ bằng giá trị cũ trong lúc reload. Nhưng **không tự đặt giới hạn HTTP SWR 30 giây hoặc SIE 600 giây**:

- `refreshAfterWrite` không phải lịch timer định kỳ làm mới mọi key dù không có request.
- Nếu refresh thất bại, Caffeine có thể tiếp tục giữ giá trị cũ theo chính sách, chưa chắc chặn ở `maxStaleAge` nghiệp vụ.
- `expireAfterWrite` là chính sách eviction khác; không đồng nghĩa soft expiry 60 giây.
- Không tự sinh `Age`/`ETag`/`Vary` HTTP.
- Nếu source chậm hoặc mất kết nối, phải đo refresh failure, tuổi value và số request dùng stale.

Muốn “stale tối đa 10 phút” là **hard rule**, service phải kiểm tra tuổi/phiên bản thật và từ chối trả value vượt budget dù Caffeine còn giữ object.

## 14. Redis TTL và chiến lược giữ stale qua outage

Redis có thể dùng làm L2 cache chung cho nhiều pod; một cách thiết kế là lưu:

```json
{
  "schemaVersion": 3,
  "dataRevision": 43,
  "loadedAt": "2026-12-05T03:00:00Z",
  "payload": {
    "locale": "vi-VN",
    "categories": ["Sách", "Điện tử"]
  }
}
```

Key có retention dài hơn freshness; mọi reader phải phân loại state theo mốc thời gian và version:

```text
FRESH             -> dùng ngay
STALE_IN_SWR      -> có thể dùng, thử refresh bất đồng bộ
STALE_IN_SIE      -> chỉ dùng khi xác nhận lỗi phù hợp từ origin/source
TOO_OLD           -> không dùng dù Redis GET còn payload
WRONG_REVISION    -> không dùng nếu minRevision/generation không đạt
MISSING           -> nạp nguồn nếu còn quota
```

Nếu loader refresh thành công, ghi đè entry với `loadedAt`/revision mới và TTL vật lý mới. **Không cập nhật `loadedAt` chỉ vì một request đã phục vụ stale** — như vậy sẽ tạo “stale vĩnh viễn” khi nguồn lỗi kéo dài.

### 14.1. Redis replication/failover có thể làm stale lâu hơn dự kiến

Một replica được promote có thể chứa version cũ hơn primary trước failover. Tại Redis data cache, chỉ dựa vào `loadedAt` không biết DB đã commit revision mới nhưng sự kiện invalidation bị lỡ. Khi cần không ghi lùi, phối hợp **version/fencing** và đường đọc nguồn đủ thẩm quyền.

### 14.2. Không clear Redis L2 hàng loạt khi origin vừa gặp sự cố

Khi outage, cache stale có thể là **lớp bảo vệ cuối cùng** để trả trang công khai. Nếu deployment automation `FLUSHALL` hoặc clear toàn region ngay trước lúc origin hỏng, SIE không có body cũ để phục vụ. Quản lý namespace, invalidation từng key và rollback có kiểm soát.

## 15. Chọn chính sách theo dữ liệu và “stale budget” nghiệp vụ

| Dữ liệu | SWR/SIE có phù hợp? | Ghi chú |
| --- | --- | --- |
| Danh mục nội dung công khai | Thường có thể | Cho phép vài chục giây stale khi refresh; vài phút trong outage nếu hợp đồng |
| Tin tức/tổng hợp cập nhật nhanh | Có thể, stale window ngắn | Cần ngày/giờ cập nhật và ràng buộc độ mới rõ |
| Trang ảnh/asset đã version hóa | Thường dùng cache dài/immutable thay vì SWR ngắn | Đổi URL theo hash khi nội dung đổi |
| Gợi ý sản phẩm công khai | Có thể | Fallback giảm tải recommendation service |
| Giá tham khảo | Phải phân biệt với giá giao dịch | Bước checkout cần xác minh nguồn |
| Stock availability | Phụ thuộc nghiệp vụ | Hiển thị có thể stale, reservation không được chỉ dựa vào đó |
| User profile riêng tư | Rất thận trọng | Không dùng shared public cache; quyền/cookie và TTL |
| Quyền truy cập/thu hồi token | Thường không phù hợp | Fail-closed hoặc kiểm tra nguồn có thẩm quyền |
| Số dư/đã thanh toán | Không dùng stale để quyết định giao dịch | Tính đúng đắn được ưu tiên |

Quy tắc tốt là đặt hai giới hạn riêng:

1. **Normal freshness budget:** độ cũ tối đa khi mọi hệ thống khỏe.
2. **Degraded stale budget:** độ cũ tối đa **khi có lỗi nguồn** mà nghiệp vụ chấp nhận.

Không đặt `stale-if-error=86400` cho mọi API vì “muốn luôn trả 200”. Một ngày stale có thể vô hại với footer nhưng nguy hiểm với giá, quyền hoặc thông báo sự cố.

## 16. Lỗi nguồn kéo dài: khi nào nên ngừng trả stale?

Một hệ thống có thể chuyển qua các pha:

```mermaid
flowchart TD
    A["HTTP/data cache có entry"] --> B{"Fresh?"}
    B -->|Có| C["Trả fresh"]
    B -->|Không| D{"Trong SWR?"}
    D -->|Có| E["Trả stale; schedule revalidate có giới hạn"]
    D -->|Không| F["Chờ revalidation/load theo deadline"]
    F --> G{"Nguồn?"}
    G -->|304/200 thành công| H["Cập nhật cache; trả response hợp lệ"]
    G -->|Lỗi phù hợp| I{"Trong SIE & stale hợp lệ?"}
    I -->|Có| J["Trả stale-if-error, báo telemetry"]
    I -->|Không| K["Trả 503/degraded theo hợp đồng"]
    F --> L{"Client đã hết deadline?"}
    L -->|Có| M["Không chờ vô hạn"]
```

**Trả stale mãi mãi là một lựa chọn business riêng**, không thể suy ra chỉ từ hai chỉ thị HTTP có cửa sổ hữu hạn. Khi đã quá `SIE` hoặc bản stale không còn hợp lệ (sai tenant, sai revision, có yêu cầu thu hồi), service phải **trả lỗi/degraded**, hoặc có một fallback khác được phê duyệt, chứ không tiếp tục gán lại `loadedAt` để hợp thức hóa bản cũ.

### 16.1. Revalidation timeout phải được tính vào tổng deadline

Nếu client có deadline 500 ms nhưng origin fetch timeout 2 giây, chờ đủ 2 giây trước khi SIE có thể trả stale sẽ phá p99 của client. Cần:

- Timeout connect/read/request ở HTTP/JDBC client;
- Budget dành cho refresh/revalidate khác với budget user-facing request;
- Circuit breaker và giới hạn concurrent requests tới origin;
- Không retry nhiều tầng cùng lúc;
- Stale fallback chỉ khi còn trong hard budget và được business cho phép.

Đối với CDN, những deadline và hành vi fallback được xác định bởi cấu hình CDN/proxy, không phải code Java controller.

## 17. Refresh đồng thời: chống cache stampede khi nhiều request đụng một key

SWR giảm độ trễ **chỉ khi revalidation được điều phối**. Nếu một triệu request cùng thấy response vừa stale và mỗi request tự tạo một fetch nền, “background” vẫn có thể làm origin quá tải.

```text
10.000 request/s cùng /catalog
Age vừa vượt max-age=60

Thiết kế sai:
  10.000 request nhận stale
  10.000 background fetch tới origin
  Origin bị quá tải, refresh fail liên tục

Thiết kế tốt hơn:
  Nhiều request nhận stale theo policy
  Cùng resource/variant được gộp vào ít revalidation flights
  Loader có concurrency + rate limit và deadline
```

### 17.1. Per-key single-flight

Một *flight* là công việc làm mới đang chạy cho một key cụ thể. Khi request khác cùng key tới:

- Nếu đã có flight, không tự tạo loader nữa.
- Trong cửa sổ SWR, có thể trả stale theo policy mà không cần đợi flight.
- Ngoài SWR, request có thể đợi flight nếu còn deadline, hoặc đi theo nhánh SIE/error.
- Khi flight kết thúc, dọn registry đúng key/future, không xóa nhầm flight thay thế.

```mermaid
flowchart TD
    A["Request tới key K, stale trong SWR"] --> B{"Có in-flight refresh(K)?"}
    B -->|Có| C["Trả stale; không tạo loader khác"]
    B -->|Không| D{"Được admission nguồn?"}
    D -->|Không| E["Trả stale nếu được phép; đo rejected refresh"]
    D -->|Có| F["Tạo đúng một flight(K)"]
    F --> G["Refresh với timeout nguồn"]
    G --> H{"Kết quả?"}
    H -->|304 / dữ liệu không đổi| I["Cập nhật freshness metadata phù hợp"]
    H -->|200 / dữ liệu mới| J["Publish version hợp lệ"]
    H -->|Lỗi| K["Giữ bản cũ theo stale budget; ghi metric"]
    I --> L["Dọn flight"]
    J --> L
    K --> L
    C --> M["Trả response stale ngay theo SWR"]
    E --> M
```

### 17.2. Per-key single-flight chưa đủ cho nhiều key khác nhau

Nếu deploy đổi cache namespace, 100.000 key khác nhau có thể đồng thời miss. Per-key single-flight không giảm được **số key độc nhất** đang nạp. Bổ sung:

1. **Global load concurrency limit** theo JVM/process.
2. **Source rate limit** theo QPS hoặc token budget; concurrency limit không đủ nếu loader rất nhanh.
3. **Bounded executor/queue**, không tích task nền vô hạn.
4. **Deadline và timeout thật** ở HTTP/JDBC driver.
5. **Ưu tiên request thật** trước warm-up/refresh background khi nguồn khan hiếm.
6. **Distributed coordination** nếu nhiều edge/replica/pod cùng refresh key hot, nhưng không hứa mọi instance chỉ một loader khi không có cơ chế xuyên node.

**Lỗi nghiêm trọng:** cấp semaphore permit cho **mỗi waiter cùng key** rồi mới quyết định join flight. Hàng nghìn waiter có thể chiếm hết slot mà không tạo thêm công việc hữu ích. Gộp theo key trước khi lấy nguồn lực loader.

### 17.3. Timeout waiter không tương đương hủy loader

Một request user có thể bỏ cuộc ở 250 ms, nhưng việc tải DB/HTTP source vẫn đang chạy 2 giây. Không trả permit nguồn ngay khi waiter timeout nếu I/O thật chưa dừng; như vậy số connection thực tế có thể vượt giới hạn.

Nếu nhiều request cùng chờ một future, **không gắn `orTimeout` trực tiếp lên future chung** nếu timeout của request A không được phép làm request B thất bại. Tạo future view riêng và đặt timeout theo từng waiter.

## 18. Java: quyết định soft TTL và stale budget một cách có thể kiểm thử

Một service data cache có thể bắt chước **ý tưởng** SWR/SIE bằng soft TTL và hard stale window. Để tránh nhầm lẫn, đoạn mã dưới là **logic ứng dụng**, không phải implementation đầy đủ của HTTP RFC cache.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum ServeDecision {
    FRESH,
    STALE_WHILE_REVALIDATE,
    STALE_IF_ERROR,
    FETCH_REQUIRED
}

record CacheSnapshot<T>(
    T payload,
    long dataRevision,
    Instant loadedAt
) {}

record StalePolicy(
    Duration freshness,
    Duration swr,
    Duration sie
) {
    StalePolicy {
        Objects.requireNonNull(freshness);
        Objects.requireNonNull(swr);
        Objects.requireNonNull(sie);
        if (freshness.isNegative() ||
            swr.isNegative() || sie.isNegative()) {
            throw new IllegalArgumentException(
                "Durations must not be negative");
        }
    }

    ServeDecision evaluate(
            CacheSnapshot<?> snapshot,
            Instant now,
            boolean qualifyingSourceError) {
        if (snapshot == null) {
            return ServeDecision.FETCH_REQUIRED;
        }
        Duration age = Duration.between(snapshot.loadedAt(), now);
        if (age.isNegative()) {
            // Tránh coi clock skew là bằng chứng freshness.
            return ServeDecision.FETCH_REQUIRED;
        }

        if (age.compareTo(freshness) < 0) {
            return ServeDecision.FRESH;
        }
        if (age.compareTo(freshness.plus(swr)) < 0) {
            return ServeDecision.STALE_WHILE_REVALIDATE;
        }
        if (qualifyingSourceError &&
            age.compareTo(freshness.plus(sie)) < 0) {
            return ServeDecision.STALE_IF_ERROR;
        }
        return ServeDecision.FETCH_REQUIRED;
    }
}
```

Ví dụ:

```java
StalePolicy policy = new StalePolicy(
    Duration.ofSeconds(60),
    Duration.ofSeconds(30),
    Duration.ofSeconds(600));

Instant loadedAt = Instant.parse("2026-12-05T03:00:00Z");
CacheSnapshot<String> snapshot =
    new CacheSnapshot<>("catalog-v43", 43L, loadedAt);

assert policy.evaluate(snapshot, loadedAt.plusSeconds(20), false)
    == ServeDecision.FRESH;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(75), false)
    == ServeDecision.STALE_WHILE_REVALIDATE;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(110), true)
    == ServeDecision.STALE_IF_ERROR;
assert policy.evaluate(snapshot, loadedAt.plusSeconds(700), true)
    == ServeDecision.FETCH_REQUIRED;
```

Đây là **ví dụ ở mức service** để dạy state classification:

- `qualifyingSourceError` chỉ được `true` khi đã phân loại lỗi hợp lệ (timeout/5xx theo policy); không dùng cho 403/404 thông thường.
- Code chưa tự gọi origin, chưa enqueue refresh, chưa implement Redis/Caffeine, `Vary`, authentication hoặc HTTP Age algorithm.
- Nếu request yêu cầu `minRevision` lớn hơn snapshot, phải **từ chối value trước bước đánh giá stale**; một bản dữ liệu không đạt correctness không được “hợp thức hóa” bằng SIE.
- Dùng `Instant` qua các pod cần đồng bộ đồng hồ và phân tích clock skew. Trong cùng JVM, có thể dùng monotonic ticker cho việc đo TTL ngắn; với Redis/envelope chia sẻ, cần timestamp và quy tắc version nhất quán.
- Các dấu biên `<` chỉ mang tính mô hình hóa theo duration ở application; cache HTTP thực phải theo age/freshness calculation của giao thức.

## 19. Pseudocode end-to-end với kiểm tra revision và admission

```text
serve(key, tenant, requestedLocale, minRevision, now):
    assert caller authorized for tenant
    canonical = normalize(key, tenant, requestedLocale)

    snapshot = cache.get(canonical)
    if snapshot exists and violates schema/generation/minRevision:
        snapshot = NOT_USABLE

    state = classifyByFreshness(snapshot, now)
    if state == FRESH:
        return 200(snapshot, freshness="fresh")

    if state == SWR_ELIGIBLE:
        scheduleRefreshSingleFlight(canonical,
            maxConcurrentLoaders, sourceRateLimit, boundedExecutor)
        return 200(snapshot, freshness="stale-swr")

    // Ngoài SWR hoặc không có entry phù hợp:
    try:
        fresh = waitForOrStartOneLoad(canonical,
            requestDeadline, sourceTimeout, admissionBudget)
        if fresh.revision < minRevision or generationInvalid(fresh):
            throw CONSISTENCY_UNAVAILABLE

        publishIfNotOlder(canonical, fresh)
        return 200(fresh, freshness="fresh")

    catch qualifyingSourceError e:
        if snapshot valid for this caller and in staleIfErrorBudget(now):
            recordFallbackCause(e)
            return 200(snapshot, freshness="stale-if-error")
        return 503(or endpoint-specific degraded/error response)

    catch AUTH_OR_VALIDATION_ERROR:
        do not return stale from unrelated user/tenant
        return appropriate 4xx
```

**Quan trọng:** ví dụ này điều phối data cache **bên trong ứng dụng**, không tái thực hiện trọn bộ HTTP cache semantics. Nếu tầng CDN đã thực hiện SWR/SIE, ứng dụng có thể chỉ cần phát HTTP headers và cung cấp ETag/304 đúng. Tránh làm hai bộ refresh chồng lên nhau khi không rõ ai chịu trách nhiệm.

### 19.1. Nếu background refresh bị từ chối?

Trong SWR window, nếu dữ liệu vẫn hợp lệ về quyền/version, có thể **trả stale** và ghi một metric `refresh_rejected` thay vì mở thêm thread không giới hạn. Nhưng khi qua SWR, không nên coi việc “chưa được schedule refresh” là nguyên nhân để gia hạn SWR mãi. Phải xử lý theo SIE nếu origin thật sự lỗi, hoặc báo degraded khi không thể cung cấp bản mới trong ngân sách.

### 19.2. SIE không phải circuit breaker

SIE là chính sách **sử dụng bản đã lưu trong tình huống lỗi**. Circuit breaker giới hạn/thay đổi việc thử origin khi nguồn bất ổn. Hai cơ chế có thể kết hợp, nhưng không tương đương:

```text
Circuit open -> không gọi nguồn theo policy
Stale cache vẫn có -> SIE fallback nếu lỗi/điều kiện được chấp nhận
Stale cache hết window -> vẫn phải trả degraded/503
```

Ở HTTP cache chuẩn, điều kiện lỗi cụ thể và việc circuit-open có được tính như qualifying error cần được xác minh theo implementation; ở application cache, đây là **quyết định domain** phải ghi rõ.

## 20. Refresh đến muộn và invalidation sau database commit

Đây là race dễ phá tính đúng đắn ngay cả khi SWR/SIE triển khai tốt về latency:

```mermaid
sequenceDiagram
    participant A as Refresh cũ
    participant DB as Database
    participant W as Writer
    participant C as Redis/Caffeine cache
    A->>DB: SELECT K -> revision 41
    Note over A: Refresh bị chậm trước publish
    W->>DB: UPDATE K -> revision 42, COMMIT
    W->>C: Invalidate K / nâng revision floor
    A->>C: Publish K = revision 41 (đến muộn)
    Note over C: Nếu PUT không kiểm tra, bản 41 sống lại!
```

Một cơ chế revalidation “thành công về mặt HTTP” có thể vẫn làm hồi sinh **data cũ** nếu source load đọc replica DB trễ hoặc kết quả bị xếp hàng quá lâu.

### 20.1. Bảo vệ bằng revision/generation

- Mỗi snapshot có `dataRevision` từ nguồn có thẩm quyền và `schemaVersion`.
- Sau commit, writer phát invalidation với revision mới; khi cần không mất event, dùng **transactional outbox**.
- Tại điểm publish vào Redis/L1, chỉ chấp nhận snapshot nếu revision không thấp hơn mốc đã biết và generation hiện còn hợp lệ.
- Trong Redis có thể dùng Lua/CAS để **kiểm tra và ghi nguyên tử trong phạm vi key/slot phù hợp**.
- Với Caffeine L1 có thể dùng atomic map update theo version, không tự đặt entry thấp hơn vào cache khi refresh cũ kết thúc sau.
- Nếu yêu cầu read-your-writes, request mang `minRevision` để từ chối bản cũ ngay cả khi event invalidation chưa lan truyền.

**Lưu ý:** Redis failover có thể làm mất version floor chưa replicate. Không xem một watermark chỉ tồn tại trong Redis không bền như một chứng cứ vĩnh viễn của DB commit; cần thiết kế vòng đời và khả năng phục hồi tùy mức nhất quán.

### 20.2. Purge CDN không tự hủy loader ở ứng dụng

Khi DB thay đổi, có thể cần purge/invalidate **HTTP response ở edge** cùng với **data cache ở ứng dụng**. Purge CDN rồi một loader ở origin publish lại revision cũ sẽ khiến CDN lần tiếp theo cache bản sai với freshness window mới.

Một invalidation end-to-end cần xem:

```text
DB commit
  -> event/revision fence
  -> application Caffeine/Redis invalidation
  -> HTTP CDN purge/revalidation/namespace change
  -> browser cache vẫn tuân policy đã nhận trước đó
```

Không có HTTP directive nào tự biến bốn bước này thành một transaction nguyên tử. Với dữ liệu cần cập nhật ngay cho mọi client, phải cân nhắc TTL rất ngắn, cache busting URL, server push/reload hoặc không dùng stale theo contract.

## 21. Negative caching, lỗi 404 và các status code cần phân loại

Một HTTP cache có thể lưu một số phản hồi non-200 theo chính sách/chuẩn, nhưng **không nên coi `stale-if-error` là một “bộ đệm 404” tự động**.

### 21.1. Phân biệt ba trường hợp

```text
GET /public/article/42

Case A: origin 200, bài viết tồn tại.
Case B: origin 404, bài viết đã bị xóa hợp lệ.
Case C: origin 503, backend tạm thời gặp lỗi.
```

Nếu cache có bài viết từ Case A, Case C có thể dùng **stale-if-error** trong cửa sổ cho phép đối với nội dung công khai. Nhưng Case B có thể là một thay đổi thật: tiếp tục trả bài viết cũ mà không xét chính sách sẽ làm người dùng nhìn thấy nội dung đã bị gỡ.

### 21.2. 404 được negative-cache theo một chính sách riêng

```http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=15
```

Nếu nghiệp vụ cho phép, một 404 xác nhận từ origin có thể được cache ngắn để tránh lặp request cho tài nguyên không tồn tại. Nhưng **không gộp 404 với timeout**: timeout không chứng minh resource absent.

Khi tài nguyên mới được tạo hoặc phục hồi, cần invalidate/cache-bust negative 404 theo policy. Với URL chứa ID chưa phân phối, negative caching quá dài có thể làm tài nguyên mới bị “ẩn” cho tới khi TTL hết.

### 21.3. HTTP 429 cần tách khỏi lỗi hệ thống

`429 Too Many Requests` biểu thị giới hạn tốc độ, không nên tự coi tương đương 5xx để trả một nội dung stale của user khác. Một số proxy có chính sách riêng với 429/Retry-After; phải xem hợp đồng endpoint và implementation, không gom mọi non-200 vào SIE.

## 22. Bảo mật: SWR/SIE làm tăng thời gian tồn tại của thông tin cũ

Hai directive này là một **đánh đổi freshness lấy latency/availability**. Khi response chứa dữ liệu riêng hoặc có thể thay đổi quyền truy cập, rủi ro tăng theo stale window.

| Rủi ro | Ví dụ | Cách phòng tránh |
| --- | --- | --- |
| Lộ dữ liệu giữa user | CDN cache hóa response profile có cookie | Không `public` với response riêng; key/ACL đúng |
| Revoked access nhưng vẫn thấy nội dung | Token/entitlement bị thu hồi trong lúc SIE | Không serve stale cho quyết định quyền |
| Nội dung đã gỡ vẫn hiện | Bài bị xóa nhưng CDN trả stale | Purge và không dùng stale cho removal critical |
| Giá/giỏ hàng cũ | Checkout dùng body price cache | Xác minh giá/tồn kho tại transaction |
| Sai ngôn ngữ/tenant | `Vary` thiếu hoặc app key thiếu locale | Canonicalized variants, authorization |
| Metadata nhạy cảm qua header/log | Full URL/key chứa token, cache status chi tiết | Không log key/PII trong nhãn metric |

### 22.1. Không chỉ dựa vào `private` để bảo đảm đúng quyền

`private` chỉ cho biết shared cache không được lưu response theo ngữ nghĩa chuẩn; nó không thay cơ chế auth của ứng dụng, cũng không tự quản lý browser profile dùng chung hoặc browser history. Với tài nguyên thật sự nhạy cảm, `no-store` thường là hướng phù hợp hơn.

### 22.2. Lỗi nguồn không được dùng như lý do vô hiệu hóa policy quyền

Nếu service authorization không truy cập được, không được tự động trả “đã cho phép” cũ bằng SIE khi hợp đồng yêu cầu revocation tức thì. Một policy **fail-closed** có thể làm giảm availability nhưng vẫn đúng về bảo mật. Phải ghi rõ loại dữ liệu nào được stale và giới hạn bao lâu.

## 23. Kiểm soát tuổi dữ liệu end-to-end qua nhiều lớp cache

Một response có thể đi qua:

```text
Database revision 43 (t0)
  ↓
Redis L2 cached at t0+10s
  ↓
Caffeine L1 cached at t0+12s
  ↓
Spring response emitted at t0+20s
  ↓
CDN caches response at t0+21s, max-age=60
  ↓
Browser reads response at t0+70s
```

Nếu ứng dụng tính `ETag` hoặc `Age` chỉ từ lúc response ra khỏi Spring mà bỏ qua độ cũ của snapshot trong Redis, **HTTP response có thể trông fresh trong khi business data đã cũ**.

### 23.1. Hai định nghĩa tuổi không thay thế nhau

- **HTTP current age:** tuổi của HTTP response theo chuẩn; quyết định fresh/stale của HTTP representation cache.
- **Data age/revision:** thời gian và phiên bản của snapshot so với nguồn có thẩm quyền; quyết định mức độ đúng/mới của nội dung.

Một HTTP `304` có thể làm mới freshness metadata của response vì representation **không thay đổi** theo validator, nhưng nếu logic validator dựa trên một L1/replica stale không thấy DB commit mới, nó có thể tuyên bố “không thay đổi” không đúng với thực tế nguồn.

### 23.2. Budget không được cộng ngây thơ

```text
Redis data cache TTL       = 300s
Caffeine L1 TTL            = 120s
CDN max-age                = 60s
CDN stale-if-error         = 600s
```

Không thể kết luận “maximum stale chắc chắn bằng 300 + 120 + 60 + 600”. Cũng không thể kết luận “chỉ bằng 600”. Giá trị cũ có thể được re-publish qua nhiều tầng nếu không có source revision/generation và không bị giới hạn hard age. Cần vẽ đường đọc, điều kiện refresh và **cam kết độ mới thực tế**, đo bằng revision hoặc timestamp tin cậy từ DB.

### 23.3. Nên có hai tín hiệu trong response công khai quan trọng

Có thể hiển thị **ngày giờ dữ liệu được cập nhật** từ nguồn (`updatedAt`) hoặc một version có ý nghĩa nghiệp vụ, bên cạnh cache metrics. Đừng để người dùng tự đoán từ response time rằng dữ liệu là real-time. Không phát revision nội bộ nhạy cảm nếu điều đó tạo rủi ro lộ thông tin.

## 24. Kiểm thử theo thời gian: đừng đợi 10 phút bằng `Thread.sleep`

Để chứng minh SWR/SIE đúng, cần test **cả trạng thái time window và side effect tới origin**. Nên tách:

1. **Unit test thuần:** quyết định fresh/SWR/SIE theo mốc thời gian giả.
2. **Integration test với HTTP cache/proxy thật:** xác minh header, Age, 304, background revalidation và lỗi 5xx.
3. **Load/concurrency test:** xác minh số request tới origin, tải DB, queue/backpressure khi nhiều user đồng thời.
4. **Fault injection:** timeout, network partition, crash, stale value sai phiên bản và cache eviction.

### 24.1. Unit test cho decision policy

Trong ví dụ `StalePolicy` ở mục 18, có thể dùng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class StalePolicyTest {
    private final StalePolicy policy = new StalePolicy(
        Duration.ofSeconds(60),
        Duration.ofSeconds(30),
        Duration.ofSeconds(600));

    private final Instant start =
        Instant.parse("2026-12-05T03:00:00Z");

    private final CacheSnapshot<String> entry =
        new CacheSnapshot<>("V43", 43L, start);

    @Test
    void coversFreshSWRAndSIEWindows() {
        assertEquals(ServeDecision.FRESH,
            policy.evaluate(entry, start.plusSeconds(20), false));

        assertEquals(ServeDecision.STALE_WHILE_REVALIDATE,
            policy.evaluate(entry, start.plusSeconds(75), false));

        assertEquals(ServeDecision.STALE_IF_ERROR,
            policy.evaluate(entry, start.plusSeconds(110), true));

        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(entry, start.plusSeconds(110), false));

        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(entry, start.plusSeconds(700), true));
    }

    @Test
    void missingEntryCanNeverBeServedStale() {
        assertEquals(ServeDecision.FETCH_REQUIRED,
            policy.evaluate(null, start.plusSeconds(75), true));
    }
}
```

Đây chỉ là kiểm thử **state machine ở data layer**, chưa chứng minh semantics của CDN/browser. Đối với HTTP cache thật, phải dùng current age calculation của cache và các directive/request validators liên quan.

### 24.2. Test boundary hợp đồng

```text
Policy: F=60, SWR=30, SIE=600

Age=59   -> fresh
Age=61   -> stale, eligible SWR
Age=89   -> stale, eligible SWR
Age=91   -> ngoài SWR; nếu origin lỗi thì có thể SIE
Age=659  -> eligible SIE khi origin lỗi
Age=661  -> không eligible SIE
```

Với `Age` trên HTTP, không dựa vào `sleep(59s)` để tạo boundary chính xác trong CI; dùng proxy test có thể điều khiển thời gian/synthetic response age theo cách hợp lệ, hoặc test trên request/log/clock được tiêm vào application layer.

### 24.3. Kiểm tra HTTP header bằng curl trên môi trường test

```bash
# Chỉ trỏ vào môi trường thử nghiệm đã cấu hình CDN/proxy.
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi-VN' \
  'https://staging.example.test/public/catalog'

# Gửi revalidation có điều kiện.
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi-VN' \
  -H 'If-None-Match: "catalog-vi-VN-43"' \
  'https://staging.example.test/public/catalog'
```

Quan sát: `Cache-Control`, `ETag`, `Vary`, `Age`, `Cache-Status` hoặc header cache status của CDN nếu có. Không nên tự khẳng định `Age` bắt buộc có ở mọi origin response: nhiều giá trị do cache trung gian sinh, và không phải mọi cache triển khai/hiển thị cùng header debug.

### 24.4. Test revalidation `304`

```text
Setup:
  Origin có representation revision 43 và ETag tương ứng.
  Edge giữ response đã stale trong SWR window.

Action:
  Gửi request khiến edge revalidate có điều kiện.
  Origin xác nhận body không đổi.

Assert:
  Edge gửi If-None-Match đúng representation/variant.
  Origin trả 304 khi validator khớp.
  Response user không mất body đã cache.
  Cache metadata/freshness được cập nhật theo chuẩn.
  Không có DB payload rebuild không cần thiết nếu version lookup rẻ.
```

### 24.5. Test revalidation trả `200` mới

```text
Setup: edge có revision 43, origin đã có revision 44.
Action: refresh/revalidation trong SWR window.
Assert:
  request đã được phép phục vụ stale 43 có thể nhận 43.
  Sau khi refresh thành công, request tiếp theo nhận 44.
  ETag của variant mới phản ánh đúng revision 44.
  Không tồn tại đường stale-loader ghi lùi về 43 sau đó.
```

**Thứ tự thời điểm rất quan trọng.** Trong lúc refresh chưa hoàn tất, người dùng có thể nhận 43 nếu policy cho phép. Test không nên đòi mọi response đã nhận trước refresh đều là 44.

## 25. Fault injection: lỗi origin, cache eviction và cập nhật quyền

### 25.1. Origin trả 503 trong SIE window

```text
Setup:
  Cache giữ public catalog V43, Age=180.
  F=60, SWR=30, SIE=600.
  Origin bắt đầu trả 503.

Action:
  GET qua HTTP cache.

Assert:
  Cache có thể trả stale V43 với status hợp lệ theo policy.
  Telemetry stale-if-error tăng.
  Origin 503 vẫn được ghi nhận.
  Không reset vô điều kiện Age/loadedAt thành "vừa nạp".
```

### 25.2. Origin 503 nhưng đã quá stale budget

```text
Cache Age=700, không còn SWR/SIE.
Origin trả 503.

Assert:
  Không trả stale chỉ dựa trên hai directive.
  User nhận error/degraded response theo hợp đồng.
  Hệ thống không ghi đè timestamp để "kéo dài" Age.
```

### 25.3. Không có entry stale

```text
Cache entry bị evict vì capacity hoặc namespace vừa mới.
Origin timeout.

Assert:
  Không có stale body để fallback dù SIE window được cấu hình.
  Retry/load budget không làm DB/API nguồn quá tải.
  Endpoint xử lý degraded/error rõ ràng.
```

### 25.4. 404 và thay đổi quyền

```text
Case A:
  Bài viết công khai trước đây là 200, sau đó bị gỡ (404).
  Assert cache không che 404 mới thành 200 stale vô hạn.

Case B:
  Quyền của user bị thu hồi trong lúc origin lỗi.
  Assert policy bảo mật không dùng SIE để trả dữ liệu cấm.

Case C:
  Request tenant-B không lấy được response tenant-A
  kể cả khi cùng URL path/ID và proxy đang có entry stale.
```

### 25.5. Origin trả 304 nhưng source data thật đã đổi

Đây là **kiểm thử lỗi tích hợp nhiều tầng**, không phải 304 hợp lệ: giả lập Caffeine/Redis ở origin giữ revision 43 trong khi database đã commit 44, rồi xem ETag generation path có trả nhầm 304 không. Nếu có, cần sửa **validator/freshness contract giữa origin và DB**, không chỉ tăng thời gian SWR.

## 26. Kiểm thử tải: ưu tiên số refresh thực thay vì chỉ latency client

Giả sử có 5.000 request/giây tới một tập 100 URL nóng, SWR cho phép trả stale. Nếu refresh không gộp và bị mỗi request kích hoạt, nguồn có thể vẫn nhận 5.000 revalidation/giây dù client trả 200 rất nhanh.

### 26.1. Các kịch bản tối thiểu

| Kịch bản | Traffic | Điều cần đo |
| --- | --- | --- |
| Tất cả entry fresh | Nhiều request cùng key | Cache hit, origin QPS thấp |
| Vừa vào SWR | Nhiều request đồng thời cùng URL/variant | Số background flights/key, origin QPS |
| Ngoài SWR nhưng trong SIE | Origin nhanh/khỏe | Request phải có đường lấy/revalidate mới |
| Ngoài SWR và origin timeout | Origin lỗi | Fallback rate, p99 và deadline |
| Mất CDN cache | Nhiều URL khác nhau | Origin concurrency, queuing, DB pool |
| L1/L2 cùng lạnh | Nhiều pod app | Distributed load bound, rate limit |
| Rolling deploy đổi key schema | Traffic mixed version | Warm-up, source load, invalidation |
| Origin phục hồi | Request tiếp tục | Tốc độ chuyển từ stale về fresh, không bị retry storm |

### 26.2. Mô hình chi phí giả định

```text
Peak traffic:
  10.000 request/s vào CDN
  90% request có thể served từ cache
  10% phải liên hệ origin trong một khoảng
  -> ~1.000 origin requests/s (giả định đơn giản)

Trong một SWR window với 1 URL hot:
  nếu 5.000 request cùng URL đều tạo refresh
  -> lên tới hàng nghìn origin requests

  nếu edge đúng một refresh flight đang chạy cho variant đó
  -> có thể giảm về khoảng một nguồn load/đợt ở edge instance ấy
```

Không kết luận “toàn hệ thống chỉ một refresh” vì có thể nhiều POP/CDN cache instance, nhiều pod và nhiều variants theo `Vary`. Mỗi tầng có phạm vi single-flight riêng; tổng origin QPS phải đo thực.

### 26.3. Stale-served rate cao chưa chắc là thành công

Nếu SWR hit tăng nhưng **fresh content rate giảm**, origin refresh liên tục thất bại và người dùng luôn nhận dữ liệu cũ, một dashboard chỉ nhìn latency có thể báo xanh sai. Đo:

- Số response stale và độ tuổi stale p95/p99;
- Tỷ lệ refresh thành công/304/200/error;
- Lần cập nhật data revision cuối thành công;
- Source/DB error rate và circuit state;
- API p95/p99 cùng số request phải chờ;
- Số value vượt giới hạn freshness bị từ chối.

## 27. Dashboard và cảnh báo cho SWR/SIE

| Nhóm | Metric/quan sát gợi ý | Tín hiệu cần điều tra |
| --- | --- | --- |
| Client | p95/p99, error rate, cache-served latency | SIE fallback vẫn có thể chờ origin timeout |
| Freshness | `fresh_served_total`, `stale_swr_total`, `stale_sie_total` | Tăng stale bất thường |
| Age | `stale_age_seconds` histogram hoặc samples | Bản cũ gần hard stale limit |
| Revalidation | `revalidate_attempts_total`, `revalidate_304_total`, `revalidate_200_total` | Nhiều retry, ít thành công |
| Error | `origin_5xx_total`, `revalidate_timeout_total` | Origin yếu hoặc network lỗi |
| Admission | `refresh_inflight`, `refresh_queue_depth`, `refresh_rejected_total` | Executor/DB quota sắp hết |
| Cache capacity | `evictions_total`, bytes/items | Entry stale đã bị xóa, SIE không còn fallback |
| Variants | Distinct URL/variant count, cache hit/miss theo region | `Vary` hoặc key tạo quá nhiều biến thể |
| Correctness | `revision_mismatch_total`, `invalid_stale_rejected_total` | Trả/định phục vụ data không hợp lệ |
| Business | Số request dùng giá tham khảo, tỷ lệ lỗi checkout | Stale ở trang hiển thị có lan sang giao dịch không |

Tên metric là **gợi ý thiết kế**, không phải mọi CDN/Spring/Redis tự xuất các metric này. Khi cần phân tích CDN, có thể dùng header `Age` và cache diagnostics (`Cache-Status` khi được hỗ trợ) nhưng không biến raw URL, token hoặc user ID thành label cardinality rất cao.

### 27.1. Cảnh báo phải kết hợp nguyên nhân và tác động

Ví dụ:

```text
WARNING:
  stale-if-error served tăng > ngưỡng
  nhưng client p99/error vẫn ổn:
  -> kiểm tra origin health và revision age, chưa cần dừng cache.

CRITICAL:
  stale-if-error served tăng,
  origin 5xx/timeout tăng,
  stale age gần hard limit,
  API lỗi bắt đầu tăng:
  -> kích hoạt incident và degraded runbook.

CORRECTNESS:
  revision mismatch hoặc cross-tenant response:
  -> xử lý ưu tiên cao bất kể hit rate/p99.
```

Các ngưỡng cụ thể phải lấy từ SLO, nguồn traffic và stale budget thật; không mặc định “stale rate cao = lỗi” khi hệ thống đang trong window SWR bình thường sau TTL.

## 28. Runbook khi origin lỗi nhưng cache còn dữ liệu

### Pha A — Xác định bản stale có hợp lệ không

1. Phân loại endpoint: public hay private, có yêu cầu revocation hay không.
2. Xác định header `Cache-Control`, `Vary`, `ETag`, thời gian `Age` và policy của CDN/proxy.
3. Xác nhận response stale thuộc **đúng representation, tenant, locale và schema**.
4. Xác định error của origin là 5xx/network/timeout phù hợp, không phải 4xx hợp lệ hoặc sai auth.
5. Kiểm tra đã quá `F+SIE` hoặc hard business stale age chưa.

### Pha B — Bảo vệ origin và nguồn dữ liệu

1. Giữ khả năng phục vụ stale cho những endpoint đã được phép, nhưng **không kéo dài age tùy tiện**.
2. Dùng circuit breaker, retry có giới hạn, exponential backoff/jitter.
3. Giảm/tạm dừng warm-up hoặc background refresh nếu origin đang quá tải.
4. Giới hạn số nguồn loader theo key, theo pod và theo QPS cluster.
5. Theo dõi database connection pool, p99, 5xx và số request tới nguồn.

### Pha C — Phục hồi phiên bản mới

1. Khi origin khỏe lại, cho phép revalidate bằng ETag/Last-Modified hoặc tải representation mới.
2. Kiểm soát thứ tự publish: không để refresh cũ ghi đè revision mới.
3. Xác minh CDN/cache đi từ stale tới fresh với số refresh trong budget.
4. Đối với dữ liệu đã thay đổi, thực hiện invalidation/purge theo policy có kiểm soát.
5. Kiểm tra L1 Caffeine và L2 Redis không còn entry vi phạm revision/generation.

### Pha D — Khẳng định recovery

```text
Recovery không chỉ là:
  origin PING 200

Recovery cần:
  origin timeout/5xx trong ngưỡng
  revalidation thành công
  stale age giảm, fresh rate phục hồi
  user p95/p99/error đúng SLO
  DB/API origin QPS không quá quota
  data revision/schema/tenant scope đúng
```

Nếu dữ liệu stale đã vượt business hard limit, tiếp tục trả 200 chỉ để che incident **không phải recovery**.

## 29. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`max-age=60` nghĩa cache xóa entry sau đúng 60 giây.” | Đó là freshness lifetime, không phải cam kết eviction vật lý. |
| “SWR 30 giây là cứ 30 giây tự refresh.” | SWR cho phép dùng stale trong một cửa sổ khi revalidation được kích hoạt; không phải cron. |
| “SIE 600 tính từ cuối SWR 30.” | Cửa sổ SIE tính từ khi freshness hết: `F+SIE`, không phải `F+SWR+SIE`. |
| “Có SIE thì mọi lỗi đều trả stale.” | Chỉ lỗi phù hợp, khi còn stale entry hợp lệ và trong window. |
| “Origin trả 404 nên cache nên trả 200 cũ.” | 404/410 có thể là thay đổi đúng; không tự xem là 5xx. |
| “Response `304` là lỗi.” | 304 là xác nhận representation chưa đổi cho conditional request. |
| “`ETag` thay `Cache-Control`.” | Validator và freshness lifetime là hai chức năng riêng. |
| “Có `Cache-Control` trong Spring tức Redis có SWR.” | Caffeine/Redis không tự hiểu HTTP directives. |
| “`@Cacheable` tự refresh nền theo SWR.” | Annotation không tự triển khai giao thức stale HTTP. |
| “`refreshAfterWrite` của Caffeine chính là SWR/SIE chuẩn.” | Nó có cơ chế refresh riêng, cần hard stale limit/domain logic. |
| “Response có `Age: 20` khi vào CDN thì còn 60 giây fresh mới.” | Freshness phải trừ tuổi response đã có. |
| “Stale luôn trả tức thì khi origin lỗi.” | SIE có thể cần đợi thử origin/timeout mới biết lỗi. |
| “Trả stale 200 chứng minh origin khỏe.” | Edge có thể đang che 503; đo origin error riêng. |
| “Key Redis TTL 60 giây vẫn phục vụ stale sau 600 giây.” | Entry có thể đã bị Redis xóa; cần retention khác soft TTL. |
| “Có nhiều cache manager tự tạo multi-level SWR.” | Phải thiết kế điều phối giữa HTTP/CDN và app data cache. |
| “Bật SWR sẽ loại bỏ mọi stampede.” | Nếu mỗi request tự tạo refresh, vẫn quá tải origin; cần coalescing/quota. |
| “Single-flight một pod đủ cho toàn cluster.” | Nhiều edge POP/pod/variants có thể có nhiều flights. |
| “Timeout waiter làm I/O loader dừng ngay.” | Underlying load có thể tiếp tục; cần timeout thật ở nguồn. |
| “Reload thành công nghĩa dữ liệu luôn mới nhất.” | Nguồn replica có thể lag; late refresh có thể ghi lùi. |
| “Purge CDN sẽ xóa Caffeine/Redis ở origin.” | Mỗi tầng có invalidation riêng. |
| “`Vary` sửa được key thiếu locale trong Spring.” | Vary là HTTP layer; app cache key vẫn cần đủ chiều. |
| “Dùng `public` cho mọi GET để tăng cache hit.” | GET có thể chứa dữ liệu riêng tư; phải phân loại và authorize. |
| “SWR không tăng rủi ro stale vì origin chạy nền.” | Trong cửa sổ, user được phép nhận bản cũ; có rủi ro đã định. |
| “Tăng SIE vô hạn bảo đảm 100% availability.” | Nếu thiếu entry hoặc bản quá cũ, không có fallback an toàn; correctness có thể bị phá. |

## 30. Câu hỏi tự kiểm tra

**Câu 1.** Response có `max-age=60`, `stale-while-revalidate=30` và `stale-if-error=600`. Tại current age 75 giây, cache được phép làm gì khi request tới?

**Câu 2.** Cùng cấu hình, tại current age 110 giây, origin trả 503. Có thể phục vụ bản cũ không? Request có chắc trả ngay không?

**Câu 3.** Tại current age 700 giây, origin trả 503. Chỉ dựa trên hai directive SWR/SIE, có thể dùng bản stale không?

**Câu 4.** Vì sao `stale-if-error=600` không cho phép phục vụ stale tới 690 giây trong ví dụ?

**Câu 5.** Một response có `Age: 20` và `max-age=60` khi edge nhận. Nó còn fresh đủ 60 giây mới không?

**Câu 6.** SWR có đảm bảo HTTP cache chạy background refresh đều mỗi 30 giây nếu không ai truy cập không?

**Câu 7.** ETag giúp gì? Khi origin trả 304, cached body có bắt buộc tải lại không?

**Câu 8.** Nếu catalog khác theo `Accept-Language`, vì sao cần `Vary`? Cache key bên trong Spring có tự được sửa theo `Vary` không?

**Câu 9.** Một response `Cache-Control: no-store` có nên giữ lại để SIE khi origin lỗi không?

**Câu 10.** Một CDN nhận `s-maxage=120`, `max-age=0`, SWR 30. Shared cache và browser có thể có freshness lifetime giống nhau không?

**Câu 11.** Vì sao `@Cacheable` với Redis `TTL=60s` không tự cung cấp body stale tới 660 giây?

**Câu 12.** `Caffeine.refreshAfterWrite(60s)` có thực thi lại loader cho mọi key đúng phút thứ 60 dù không có truy cập không?

**Câu 13.** Origin trả 404 vì bài viết bị gỡ. Có nên áp `stale-if-error` để phục vụ bản 200 cũ như với origin 503 không?

**Câu 14.** Nhiều request đồng thời nhận SWR stale cùng một URL. Vì sao vẫn cần single-flight và global loader limit?

**Câu 15.** HTTP client A timeout lúc 250 ms trong khi client B chờ 800 ms trên cùng một refresh flight. Timeout A nên gắn vào future nào?

**Câu 16.** Refresh đọc DB revision 41, writer commit revision 42, refresh tới Redis muộn. Vì sao TTL/ETag đúng vẫn chưa đủ?

**Câu 17.** CDN luôn trả 200 nhờ stale-if-error, nhưng origin thực tế trả 503 toàn bộ. Cần thêm metric gì để phát hiện?

**Câu 18.** Response catalog đang được CDN cache nhưng đã bị eviction vì hết memory. SIE có tự lấy lại cached body trong lúc origin lỗi không?

**Câu 19.** Khi nào `Cache-Control: private` vẫn chưa đủ để bảo đảm quyền truy cập? Kịch bản nào nên cân nhắc `no-store`?

**Câu 20.** Vì sao phải đo `dataRevision`/`updatedAt` từ nguồn thay vì chỉ nhìn HTTP `Age` để xác minh freshness end-to-end?

### Đáp án gợi ý

1. Response stale nhưng còn SWR; cache hỗ trợ có thể trả bản cũ ngay và kích hoạt revalidation nền.
2. Có thể dùng SIE nếu lỗi phù hợp, entry vẫn còn và không vi phạm policy. Nhưng request có thể đã phải chờ origin timeout/revalidation.
3. **Không.** `F+SIE=660` giây; quá stale budget này phải xử lý lỗi/degraded hoặc policy khác, không dùng SWR/SIE.
4. SWR và SIE cùng bắt đầu từ lúc freshness hết; không cộng tuần tự 30 rồi 600.
5. **Không.** Response đã già 20 giây; tuổi hiện tại còn tiếp tục tăng và chỉ có khoảng 40 giây fresh trong mô hình giản lược.
6. **Không.** Nó không phải scheduler/cron; có thể được kích hoạt bởi request tới khi stale.
7. ETag là validator representation. `304` cho cache cập nhật metadata và dùng lại body đã có theo quy tắc HTTP, không cần tải body mới.
8. `Vary` phân biệt HTTP variants; `@Cacheable` key là một cơ chế riêng và phải chứa locale khi data phụ thuộc nó.
9. **Không.** `no-store` yêu cầu không lưu response theo HTTP caching; không thể dựa vào bản đã lưu để dùng stale.
10. **Không.** `s-maxage` có thể quyết định freshness cho shared cache, còn private cache tuân `max-age=0` và request/cache rules khác.
11. Redis key đã hết hạn/xóa ở 60 giây. Muốn stale ở data layer phải dùng soft TTL + retention khác, giữ metadata và điều kiện fallback.
12. **Không.** Caffeine refresh thường được kích hoạt bởi truy cập vào entry đủ tuổi, không phải chạy lịch cho mọi key không được đọc.
13. **Không tự động.** 404 có thể là thay đổi nghiệp vụ hợp lệ, không phải outage 5xx.
14. SWR giảm latency nhưng không tự bảo đảm một refresh trên toàn hệ thống; không gộp loader tạo stampede nền, nhiều key tạo quá nhiều tác vụ.
15. Timeout riêng của A phải gắn vào **future view/waiter riêng**, không trực tiếp làm lỗi future shared mà B cần.
16. Refresh đến muộn có thể ghi lùi data; cần version/fencing và invalidation sau commit, HTTP metadata không tự giải quyết race.
17. Origin 5xx/timeout, stale-if-error served count, age distribution, revalidation success/error, source QPS và circuit status.
18. **Không.** Khi entry đã bị evict, không còn body để phục vụ stale.
19. `private` không tự làm phân quyền; với payment/profile/token revocation nhạy cảm, `no-store` thường phù hợp hơn.
20. Age chỉ là tuổi **HTTP response** từ cache perspective; payload có thể đã stale từ Redis/Caffeine/DB replica trước khi response được tạo.

## 31. Checklist triển khai production

- [ ] Phân loại mỗi endpoint là public, private hay không được lưu; không đặt `public` theo thói quen.
- [ ] Có **freshness budget bình thường** và **degraded stale budget** được chủ sở hữu nghiệp vụ phê duyệt.
- [ ] Đặt đúng `max-age`, `s-maxage`, `stale-while-revalidate` và `stale-if-error` theo loại cache.
- [ ] Không cộng SWR và SIE tuần tự; tính cửa sổ từ lúc response trở thành stale.
- [ ] Xử lý `no-store`, `no-cache`, `must-revalidate`, `private` và auth đúng ngữ nghĩa, không tạo directive xung đột.
- [ ] `Vary` phân biệt đúng representation theo locale/encoding; application key cũng đủ tenant/locale/currency khi cần.
- [ ] ETag/Last-Modified phản ánh đúng representation; revalidation `304` và `200` được test.
- [ ] Client/cache thật hỗ trợ SWR/SIE theo policy mong đợi; không chỉ kiểm tra origin phát header.
- [ ] Cache giữ stale entry đủ lâu nếu policy yêu cầu fallback, nhưng có eviction/size budget rõ.
- [ ] Không để cache application `expireAfterWrite` xóa body trước khi cần SIE mà không có thiết kế retention khác.
- [ ] Soft freshness và hard stale limit được đánh giá ở **data layer** nếu tự triển khai; không reset loadedAt trên stale hit.
- [ ] Revalidation nền dùng single-flight theo key và **bounded concurrency/rate/queue**, tránh stampede nền.
- [ ] Timeout thật ở origin HTTP/DB, timeout waiter không phá shared loader.
- [ ] Phân loại 5xx/network/timeout với 4xx và confirmed not found; không che lỗi quyền bằng stale.
- [ ] Redis/Caffeine multi-layer có version/generation guard và không publish late result ghi lùi.
- [ ] Writer có invalidation/purge sau commit; có outbox/replay khi không được mất sự kiện.
- [ ] Key/URL/variant không chứa token/secrets trong log/metrics; shared cache không trộn response cá nhân.
- [ ] Có test theo fake clock/controlled Age, SWR/SIE boundaries, `304`, `200`, `503`, `404` và eviction.
- [ ] Có fault/load test origin outage, CDN cold start, nhiều variants và nhiều pod refresh đồng thời.
- [ ] Dashboard tách client success, origin errors, SWR/SIE served, stale age, source QPS, p95/p99 và correctness.
- [ ] Có runbook: khi stale budget hết, xử lý 503/degraded rõ, không kéo dài dữ liệu cũ vô hạn.

## 32. Tóm tắt tư duy chọn cơ chế

| Mục tiêu | Cơ chế chính | Điều không được quên |
| --- | --- | --- |
| Giảm latency sau TTL | `stale-while-revalidate` | Background fetch có quota; người dùng có thể nhận bản cũ |
| Duy trì API công khai khi origin lỗi | `stale-if-error` | Phải có cached body, lỗi phù hợp, hard stale limit |
| Giảm băng thông revalidation | `ETag` + `If-None-Match` + `304` | Validator đúng representation; 304 không chứng minh DB mới nếu source cache stale |
| Khác chính sách browser/CDN | `max-age`, `s-maxage` | Tính tuổi từng tầng; xác minh support thật |
| Phân biệt ngôn ngữ/variant | `Vary` + canonical keys | App cache key cũng phải đủ chiều |
| Tránh stale vô hạn tại data layer | Soft TTL + hard max age | Retention khác freshness; không reset timestamp khi fallback |
| Tránh thundering herd | Per-key single-flight + global load limit | Nhiều key/pod/POP còn tạo nhiều loader |
| Tránh ghi lùi sau write | Data revision/generation + fencing | DB commit và cache invalidation không atomic |
| Bảo vệ dữ liệu nhạy cảm | Authorization, `private`/`no-store`, fail-closed | Availability không được vượt quyền và tính đúng đắn |

**Kết luận:** Trong **DATA_CACHING**, `stale-while-revalidate` và `stale-if-error` là hai công cụ quan trọng để **đánh đổi độ mới lấy độ trễ và khả dụng có giới hạn**. SWR cho phép một HTTP cache dùng bản cũ ngắn hạn trong lúc revalidate nền; SIE cho phép fallback bản cũ khi origin lỗi trong cửa sổ đã định. Chúng không biến TTL Redis/Caffeine thành cơ chế HTTP, không tự giải quyết distributed cache stampede, không thay kiểm tra quyền hay revision và không bảo đảm dữ liệu đúng sau invalidation. Thiết kế tốt phải tính **HTTP age và hai stale window chính xác**, hỗ trợ validator/304, giữ retention riêng với freshness, giới hạn loader, chặn kết quả đến muộn và đo **user latency cùng origin health, stale age, data correctness**. Khi stale vượt hard budget, từ chối phục vụ dữ liệu không còn hợp lệ cũng là một phần thiết yếu của hệ thống cache đáng tin cậy.
