# Tính tỷ lệ trúng, tỷ lệ trượt và tỷ lệ tránh truy cập nguồn

> **Chương:** Hiệu năng và chi phí  
> **Module:** `DATA_CACHING`

## 1. Ba chỉ số tưởng giống nhau nhưng trả lời ba câu hỏi khác nhau

Một API sản phẩm dùng **Caffeine L1** trên từng JVM và **Redis L2** dùng chung. Khi có cache hit, API trả nhanh; khi cache miss, ứng dụng đọc database hoặc gọi một dịch vụ nguồn. Dashboard cho biết Redis hit rate 90%, nhưng database vẫn quá tải. Liệu cấu hình cache có đang hoạt động tốt?

Chưa thể kết luận. **Redis hit rate 90%** chỉ nói rằng 90% **lượt tra cứu thực sự gửi đến Redis và thuộc phạm vi bộ đếm** đã trúng. Nó không cho biết số request hit ngay ở Caffeine, số request bypass cache, số lần đọc nguồn do refresh hay số lượt retry từ loader.

Trong chương **Hiệu năng và chi phí**, chúng ta cần phân biệt:

1. **Tỷ lệ trúng (cache hit rate):** trong những lượt **tra cứu cache**, bao nhiêu lượt tìm được entry có thể sử dụng?
2. **Tỷ lệ trượt (cache miss rate):** trong những lượt tra cứu đó, bao nhiêu lượt không tìm được entry có thể sử dụng?
3. **Tỷ lệ tránh truy cập nguồn (source-access avoidance rate):** hệ thống tránh được bao nhiêu **lượt gọi nguồn** hoặc bao nhiêu **request phải đi qua nguồn**, theo một định nghĩa và mẫu số được nêu rõ?

Ba chỉ số có liên quan, nhưng **không phải lúc nào cộng hoặc trừ trực tiếp cho nhau được**. Một cache miss có thể chờ một loader khác nhờ single-flight; một cache hit có thể được trả bằng dữ liệu stale không hợp lệ; còn refresh-ahead có thể gọi database **mặc dù request vừa hit cache**.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này xây dựng cách tính và cách đo phù hợp cho cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis và Spring Cache.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa một **lookup**, một **hit**, một **miss**, một **source call** và phạm vi đo.
- Tính hit/miss rate với mẫu số nhất quán, gồm cache nhiều tầng L1/L2.
- Phân biệt **tỷ lệ request phục vụ không cần nguồn** với **tỷ lệ giảm số lần gọi nguồn so với baseline**.
- Tính đúng tác động của bypass, negative cache, single-flight, refresh, retry và fan-out.
- Suy ra tải nguồn và độ trễ **trung bình ước tính**, nhưng không suy sai p95/p99 từ số trung bình.
- Thu thập metric từ Caffeine, Redis và Spring Cache mà không trộn những bộ đếm khác phạm vi.
- Thiết kế bài kiểm thử, dashboard, cảnh báo và báo cáo chi phí có khả năng kiểm chứng.

## 2. Đếm sự kiện nào trước khi tính tỷ lệ?

Giả sử một request `GET /products/P42` đến ứng dụng. Nó có thể đi qua nhiều bước:

```mermaid
flowchart TD
    A[Request đọc sản phẩm] --> B{Có đủ điều kiện dùng cache?}
    B -- Không --> C[Bypass theo chính sách]
    C --> D[(Nguồn có thẩm quyền)]
    B -- Có --> E{Caffeine L1 hit hợp lệ?}
    E -- Có --> F[Trả L1]
    E -- Không --> G{Redis L2 hit hợp lệ?}
    G -- Có --> H[Trả L2 và có thể điền L1]
    G -- Không --> I[Loader / single-flight]
    I --> J[(Nguồn có thẩm quyền)]
    J --> K[Điền cache và trả kết quả]
```

### 2.1. Bảng thuật ngữ quan sát

| Thuật ngữ | Đơn vị đếm | Ý nghĩa |
| --- | --- | --- |
| Request | Một request nghiệp vụ đến API | Không đồng nghĩa với một lần GET Redis |
| Cache-eligible request | Request được phép dùng cache theo hợp đồng | Mẫu số hữu ích cho chỉ số đầu cuối |
| Cache lookup | Một lần kiểm tra một tầng/cache | Một request có thể tạo nhiều lookup |
| Cache hit | Lookup trả entry **hợp lệ theo chính sách đo** | Có thể gồm LIVE hoặc negative hit nếu được định nghĩa rõ |
| Cache miss | Lookup không có entry dùng được | Có thể do key chưa từng có, TTL, eviction, invalidation hoặc version cũ |
| Cache bypass | Đường đọc được thiết kế bỏ qua cache | Không nên âm thầm cộng thành miss |
| Cache error | Provider timeout/lỗi, không nhận kết quả cache | Cần metric riêng; không mặc nhiên coi là miss |
| Loader invocation | Một công việc nạp dữ liệu được khởi chạy | Single-flight có thể gộp nhiều request vào một loader |
| Origin call | Một lần gọi thật tới database/API nguồn được định nghĩa | Một loader có thể gọi nguồn nhiều lần hoặc không gọi lần nào |
| Warm/refresh call | Lượt gọi nguồn do preload/refresh nền | Có thể phát sinh không gắn với request |

**Quan trọng:** một `GET` Redis được dùng chỉ để kiểm tra lock hoặc metric không phải lookup kết quả sản phẩm. Phải xác định **phạm vi đo** trước khi đọc con số `keyspace_hits` toàn Redis server.

### 2.2. Thế nào là hit “hợp lệ”?

Một Redis `GET product:P42` trả chuỗi không rỗng là **hit kỹ thuật** của Redis. Nhưng ứng dụng có thể phải bỏ kết quả nếu:

- Cache key thiếu tenant, locale hoặc phạm vi quyền và value không phù hợp request.
- Entry đã vượt **hard stale limit** hoặc chưa đạt `minVersion`.
- Dữ liệu đã bị xóa ở nguồn nhưng cache còn giá trị cũ.
- Value không giải mã được hoặc không đáp ứng schema mới.

Vì vậy nên đo **raw/provider hit** và **valid/application hit** riêng. Chỉ tính valid hits là lượt phục vụ thành công nếu hợp đồng nghiệp vụ đòi độ mới và tính đúng đắn.

## 3. Công thức tỷ lệ trúng và tỷ lệ trượt

Trong **cùng một cache/tầng, cùng loại lookup và cùng cửa sổ**, đặt:

- `H`: số lookup hit.
- `M`: số lookup miss.
- `N = H + M`: số lookup có kết quả phân loại **hit hoặc miss**.

```text
Hit rate (%)  = H / (H + M) × 100
Miss rate (%) = M / (H + M) × 100
              = 100% − Hit rate
```

Ví dụ Redis cache sản phẩm ghi nhận `H = 8.400`, `M = 1.600` trong 10.000 lookup hợp lệ:

```text
Hit rate  = 8.400 / 10.000 × 100 = 84%
Miss rate = 1.600 / 10.000 × 100 = 16%
```

Hai tỷ lệ cộng đúng 100% **chỉ khi tất cả lookup trong mẫu số được phân loại vào đúng hai nhóm hit/miss, không lẫn error/bypass và không đếm trùng**.

### 3.1. Tránh chia cho 0

Nếu `H + M = 0` trong một cửa sổ, **tỷ lệ không xác định**. Không nên báo “hit rate = 100%” vì không có miss, cũng không tự báo 0% rồi coi đó là suy giảm. Hiển thị `N/A` kèm số lookup, hoặc bỏ điểm dữ liệu theo cách dashboard đã thống nhất.

### 3.2. Mẫu số luôn đi cùng thời gian và phạm vi

Một báo cáo đúng nên ghi:

```text
cache=products
tier=L2-Redis
scope=all product lookups actually reaching L2
window=2026-12-05 09:00–09:05 (múi giờ vận hành)
hits=8.400, misses=1.600, errors=12 (errors báo riêng)
hit_rate=84% trên 10.000 lượt hit/miss được phân loại
```

Không lấy hit trong 5 phút gần nhất chia cho tổng lookup của cả ngày. Không lấy cache hit của cả Redis server chia cho request của riêng endpoint sản phẩm.

### 3.3. Các dạng miss cần phân loại

| Loại miss | Nguyên nhân | Biện pháp điều tra |
| --- | --- | --- |
| Cold miss | Key chưa được nạp sau restart/scale-out | Warm-up chọn lọc, single-flight |
| Expiration miss | Entry hết TTL | TTL, refresh-ahead, độ mới |
| Eviction miss | Entry bị loại do capacity | Working set, `maximumWeight`, Redis `maxmemory` |
| Invalidation miss | Key bị xóa do nguồn cập nhật | Load coordination, burst, version guard |
| Key-design miss | Cache key có cardinality quá cao/sai normalization | Tenant, locale, tham số query, tính tái sử dụng |
| Negative miss | Key không tồn tại trong nguồn và chưa có negative entry | Negative caching, Bloom filter khi phù hợp |
| Provider failure | Cache timeout/unavailable | **Metric lỗi riêng** và đường fallback có giới hạn |

Không suy từ miss rate cao rằng tăng memory luôn là đáp án. Nếu phần lớn query là one-hit, cache lớn hơn có thể không cải thiện được nhiều.

## 4. Hit và miss ở nhiều tầng không có cùng mẫu số

Giả sử 10.000 request **đều đủ điều kiện dùng cache**, không bypass, không lỗi; mọi request kiểm tra Caffeine L1 trước rồi Redis L2 nếu L1 miss.

| Tầng | Lookup đến tầng | Hit | Miss | Hit rate riêng tầng |
| --- | ---: | ---: | ---: | ---: |
| Caffeine L1 | 10.000 | 6.000 | 4.000 | 60% |
| Redis L2 | 4.000 | 2.800 | 1.200 | 70% |
| Nguồn, nếu không gộp/refresh/retry | 1.200 lượt miss L2 | — | — | — |

**Redis L2 hit rate = 2.800 / 4.000 = 70%**, không phải 2.800/10.000 = 28%.

### 4.1. Tỷ lệ hit tổng của đường đọc hai tầng

Vì một request chỉ tới L2 khi L1 miss:

```text
h1 = H1 / N1
h2 = H2 / N2  (với N2 = M1)

Hit end-to-end = H1 + H2 = 6.000 + 2.800 = 8.800
Miss cả hai tầng = M2 = 1.200

Effective hit rate = (H1 + H2) / N1
                   = 8.800 / 10.000 = 88%

End-to-end miss rate = M2 / N1
                     = 1.200 / 10.000 = 12%
```

Trong mô hình tra L1 rồi L2 tuần tự và không có bypass/error:

```text
Effective hit rate = h1 + (1 − h1) × h2
                   = 0,60 + (1 − 0,60) × 0,70
                   = 0,88

End-to-end miss rate = (1 − h1) × (1 − h2)
                     = 0,40 × 0,30
                     = 0,12
```

### 4.2. Đừng cộng phần trăm của hai tầng

`60% + 70% = 130%` **không phải hit rate toàn hệ thống**. Hai tỷ lệ có mẫu số khác nhau: 70% ở L2 chỉ tính trên 4.000 request đã miss L1.

Ngược lại, `60% + 28% = 88%` có thể được cộng **trong ví dụ cụ thể** vì 60% và 28% đều đã quy về **10.000 request ban đầu**, và một request không thể đồng thời hit ở cả hai tầng trong luồng tuần tự này. Cần ghi tên metric rõ: `l1_hits_per_request` và `l2_hits_per_request`, không gọi 28% là `L2 hit rate`.

### 4.3. Các lớp cache khác còn làm phức tạp mẫu số

CDN, HTTP client cache, gateway cache, Caffeine L1 và Redis L2 có thể cùng tham gia. Một request không tới backend vì CDN hit sẽ **không xuất hiện** trong bộ đếm request ứng dụng. Khi nói hit rate “toàn hệ thống”, phải xác định **điểm vào**: end-user requests ở edge hay backend requests sau CDN.

Nếu có fallback, multi-get, batch, parallel reads hoặc không phải mọi request đi cùng đường, không được áp máy móc công thức L1/L2 ở trên; cần **đếm theo đường đọc thực tế**.

## 5. “Tỷ lệ tránh truy cập nguồn” phải định nghĩa theo điều gì?

Đây là phần dễ gây hiểu nhầm nhất.

Có ít nhất **hai chỉ số hữu ích nhưng khác nhau**:

### 5.1. Tỷ lệ request được phục vụ không cần gọi nguồn — đường request

Nếu một request được phục vụ bằng cache hit hợp lệ, có thể phân loại nó là **source-free response** trên đường request của chính nó.

Trong mô hình **một request → tối đa một lượt đọc nguồn, không background work, không bypass, không coalescing**, ta có:

```text
Source-free response rate =
    request được trả từ cache hợp lệ, không đọc nguồn
    ------------------------------------------------ × 100
              tổng cache-eligible requests
```

Ví dụ L1/L2 ở phần 4, có 8.800 request được trả trực tiếp từ cache:

```text
Source-free response rate = 8.800 / 10.000 = 88%
```

Đây là **tỷ lệ phục vụ**, không phải một phép đo chắc chắn rằng hệ thống đã tiết kiệm 8.800 DB calls. Một request hit vẫn có thể gây một lượt refresh nền, hoặc nếu không có cache, nguồn có thể xử lý bằng batch/conditional query khác.

Nếu một request **chờ kết quả loader đang chạy** nhờ single-flight, bản thân nó không khởi tạo một lượt đọc nguồn riêng, nhưng phản hồi vẫn **phụ thuộc** vào lượt gọi nguồn của leader. Với metric `source-free response` theo nghĩa chặt “được trả từ bản cache sẵn có”, hãy **không cộng follower đang chờ loader vào hit**. Đo follower/coalesced riêng.

### 5.2. Tỷ lệ giảm số lần gọi nguồn so với baseline — chi phí hạ tầng

Khi muốn biết **cache làm giảm bao nhiêu thao tác ở database/API nguồn**, phải có một baseline đáng tin cậy:

```text
Origin-call avoidance rate (%) =
    (BaselineOriginCalls − ActualOriginCalls)
    ----------------------------------------- × 100
               BaselineOriginCalls

ActualOriginCalls =
    tất cả lời gọi nguồn trong scope và thời gian đo
    (demand loads + refresh + warm-up + retries + bypass, ...)
```

Đây là **tỷ lệ giảm số lượng lời gọi nguồn so với baseline được định nghĩa rõ**, không tự động bằng cache hit rate. Nếu `BaselineOriginCalls = 0`, tỷ lệ không xác định. Nếu actual lớn hơn baseline, avoidance là **âm** — tức cache/refresh đã làm tăng số lần gọi nguồn so với đối chứng.

Baseline có thể là:

- **Đối chứng thực nghiệm:** một nhóm không cache nhưng có traffic và logic gọi nguồn tương đương.
- **Counterfactual đơn giản:** với 10.000 request, giả định nếu không cache thì mỗi request gọi nguồn đúng một lần, không batching, không lọc hay retry khác.
- **Trace replay:** phát lại workload trên đường không cache với mức sai số được ghi rõ.

Chỉ dùng công thức khi **đơn vị gọi nguồn tương đương**. Một DB query batch cho 100 key không tương đương 100 lần gọi HTTP riêng lẻ về CPU/I/O. Muốn tính **chi phí**, còn cần query time, CPU, bytes, connection occupancy, tiền tài nguyên và thời điểm chạy.

### 5.3. Không dùng “miss rate = tỷ lệ nguồn bị truy cập” trong mọi kiến trúc

Hit/miss đo **lookup**; origin call đo **công việc thực sự gửi tới nguồn**. Chúng tách nhau trong những trường hợp:

- Nhiều request miss **cùng key** được single-flight gộp thành một loader.
- Một cache miss gọi **nhiều downstream services** (fan-out).
- Một lần load thất bại rồi **retry**.
- Refresh-ahead hoặc prewarm gọi nguồn **không do request miss**.
- Request **bypass** cache do nghiệp vụ, permission hoặc consistency.
- Negative hit trả `NOT_FOUND` mà không đọc nguồn.
- Cache miss được trả lỗi vì circuit breaker mở, **không gọi nguồn nhưng cũng không phục vụ thành công**.

Vì vậy đặt tên metric rõ: `cache_hit_rate`, `cache_miss_rate`, `source_free_response_rate`, `origin_call_avoidance_vs_baseline`. Đừng dùng một dashboard label “offload %” mà không giải thích mẫu số và scope.

## 6. Ví dụ hoàn chỉnh: hit rate 88% nhưng tránh được 94,7% lượt gọi nguồn

Dùng lại 10.000 request phần 4. Cả hai tầng cache miss ở **1.200 request**.

Giả sử:

- Nhờ single-flight và một số request dùng chung công việc, **1.200 cache-miss requests** được phục vụ qua **400 lượt gọi nguồn thực sự** (bao gồm leader; các follower chỉ chờ).
- Refresh nền tạo thêm **100 lượt gọi nguồn** trong cùng cửa sổ.
- Retry do lỗi nguồn tạo thêm **30 lượt gọi nguồn**.
- Không có bypass và warm-up trong cửa sổ, không có fan-out thêm.
- Baseline giả định **10.000 nguồn calls** nếu 10.000 request đều đọc nguồn một lần.

```text
L1 hit:                         6.000
L2 hit:                         2.800
L1 + L2 hit:                    8.800
Miss cả hai tầng:               1.200

Effective cache hit rate:       8.800 / 10.000 = 88,0%
Effective cache miss rate:      1.200 / 10.000 = 12,0%
Source-free response rate:      8.800 / 10.000 = 88,0%

Actual origin calls:            400 + 100 + 30 = 530
Origin-call avoidance:          (10.000 − 530) / 10.000
                               = 94,7%
```

Không mâu thuẫn khi **88% khác 94,7%**:

- 88% request được phục vụ từ cache sẵn có.
- Nhờ **gộp request miss** nên 1.200 cache misses không đòi 1.200 origin calls.
- Refresh và retry **cộng thêm** origin calls vào tổng thực tế.
- 94,7% phụ thuộc hoàn toàn vào giả định baseline **mỗi request = một source call**.

**Quan trọng:** 800 follower không được tính thành cache hit. Chúng có thể phải chờ loader 400 lượt nguồn đang thực thi, nên p95/p99 vẫn có thể cao. Single-flight giảm **tải nguồn**, không nhất thiết biến request đang chờ thành request nhanh.

### 6.1. Chuyển sang QPS có cùng cửa sổ

Nếu toàn bộ 10.000 request diễn ra trong **10 giây** với tốc độ tương đối đều:

```text
Request RPS                = 10.000 / 10 = 1.000 RPS
Demand-miss request RPS    = 1.200 / 10  = 120 RPS
Actual origin QPS          = 530 / 10    = 53 QPS
Baseline origin QPS        = 10.000 / 10 = 1.000 QPS
```

Không kết luận nguồn chỉ cần xử lý tối đa 53 QPS vì đây là **trung bình 10 giây**. Trong 200 ms đầu sau khi một hot key hết TTL, origin load có thể bùng lên; phải đo QPS ngắn hạn, concurrent calls và connection pool.

### 6.2. Nếu không có single-flight?

Giả sử cùng traffic/cache hit nhưng cả **1.200 miss** đều tự gọi nguồn; refresh/retry giữ như trên:

```text
Actual calls = 1.200 + 100 + 30 = 1.330
Avoidance    = (10.000 − 1.330) / 10.000 = 86,7%
```

**Cache hit rate vẫn 88%**, nhưng tỷ lệ giảm nguồn từ 94,7% xuống 86,7% vì cơ chế điều phối loader thay đổi. Đây là ví dụ cho thấy metric hit/miss riêng lẻ không đánh giá đủ hiệu quả vận hành.

## 7. Bypass, lỗi cache và các kết quả không tìm thấy

### 7.1. Bypass cần có denominator riêng

Giả sử 12.000 request đến endpoint, trong đó:

- 10.000 request hợp lệ để tra cache.
- 2.000 request phải **bypass cache** vì cần dữ liệu có consistency mạnh hơn.

Trong 10.000 request được tra cache, 8.800 request hit.

```text
Eligible cache hit rate = 8.800 / 10.000 = 88%

Tỷ lệ request tổng được cache phục vụ trực tiếp
    = 8.800 / 12.000 ≈ 73,33%
```

Hai tỷ lệ đều đúng với **hai mẫu số khác nhau**. Nếu dashboard chỉ hiển thị 88%, người đọc có thể tưởng toàn bộ 12.000 request đều được phục vụ với hiệu quả đó. Nếu mục tiêu là giảm tải nguồn cho **toàn endpoint**, phải cộng các lượt bypass vào actual origin calls.

### 7.2. Cache timeout không phải miss bình thường

Ví dụ Redis không phản hồi trong 50 ms. Service sau timeout quyết định đọc DB:

- Từ phía Redis, đây là **error/timeout**, không phải một miss do key không tồn tại.
- Từ phía người dùng, request có thể mất thêm 50 ms và có một origin call.
- Nếu trộn mọi error thành miss, tỷ lệ cache miss tăng nhưng che khuất **sự cố availability của cache**.

Theo dõi riêng: `lookup_hit`, `lookup_miss`, `lookup_error`, `bypass`, `origin_fallback_after_error`. Với endpoint nhạy cảm, nếu không thể truy cập nguồn đủ tin cậy, hệ thống có thể phải từ chối thay vì trả stale.

### 7.3. Negative caching: một hit vẫn có thể là 404

Giả sử `product:P99` không tồn tại. Lượt đầu đọc DB, xác nhận 404, lưu `NOT_FOUND` TTL ngắn. Các lượt sau hit negative entry và trả 404 **không cần đọc DB**.

Một negative cache hit có thể là **hit hợp lệ về mặt tránh tải nguồn**, dù không phải HTTP 200.

Tuy nhiên phải:

- Phân biệt `negative_hit` với `positive_hit`.
- Không cache timeout/5xx như `NOT_FOUND`.
- Invalidate negative entry khi object mới được tạo theo hợp đồng freshness.
- Phân biệt tombstone có version của đối tượng bị xóa với negative cache thông thường.
- Không tính một HTTP 404 bị tạo do **Bloom filter chưa đồng bộ** là một lượt tránh tải nguồn thành công về correctness.

### 7.4. Dữ liệu stale có được tính vào hit?

Nếu cache trả `v7` trong khi nguồn là `v8`:

- Redis `GET` có thể vẫn ghi nhận raw hit.
- Ứng dụng có thể ghi nhận `stale_hit_served` nếu trả theo chính sách stale-while-revalidate cho phép.
- Nếu `v7` **không hợp lệ** theo yêu cầu độ mới/nhất quán, không tính nó là **valid hit**.

Mục tiêu không phải tối đa hóa hit rate bằng mọi giá. Hit rate cao nhưng sai giá thanh toán, tồn kho hoặc quyền truy cập là thất bại.

## 8. Refresh, prewarm và write-through có thể làm sai phép ước lượng

### 8.1. Refresh-ahead: hit request nhưng nguồn vẫn bị đọc

Giả sử một entry đang còn usable ở cache. Request hit trả ngay `v7`, đồng thời hệ thống khởi động refresh nền để lấy `v8`. Cách đếm:

```text
User cache lookup:   1 hit
User demand origin:  0 call
Background refresh:  1 origin call
```

Nếu tính avoidance chỉ từ miss ratio, sẽ **bỏ qua** chi phí refresh. Ngược lại, nếu đánh giá latency user request, việc trả hit trước khi refresh hoàn tất có thể vẫn hữu ích, miễn độ cũ đáp ứng hợp đồng.

### 8.2. Prewarming: chuyển thời điểm, không tự làm biến mất mọi truy vấn

Trước giờ peak, warm-up job có thể đọc 50.000 sản phẩm để nạp cache. Trong giờ peak, hit rate tốt hơn và demand origin QPS giảm. Nhưng để tính **tổng chi phí nguồn**, phải tính 50.000 lượt warm-up (hoặc chi phí truy vấn batch tương ứng).

Đặt riêng:

```text
OriginCallsTotal =
    DemandLoads + RefreshLoads + WarmupLoads
    + RetryCalls + BypassCalls + các nguyên nhân khác
```

Khi tổng hợp, mỗi lời gọi nguồn chỉ có **một nhãn nguyên nhân chính** để không đếm trùng; có thể dùng các thuộc tính phụ cho parent/child tracing.

### 8.3. Write-through/write-behind cần đo đọc và ghi riêng

Nếu cache strategy ghi source đồng thời khi update hoặc đẩy bản ghi nền, những source writes này không nên bị cộng nhầm với **read origin calls** khi tính tỷ lệ tránh truy cập **nguồn đọc**. Ngược lại, khi ước lượng tổng tải dịch vụ nguồn/chi phí, phải cộng lưu lượng ghi theo nhóm rõ ràng.

Một dashboard nên có:

```text
origin_read_calls_total
origin_write_calls_total
origin_read_latency
origin_write_latency
```

Không ghép mọi hoạt động nguồn thành một “miss cost” duy nhất.

## 9. Fan-out, batch và retry khiến “một miss = một DB call” sai

### 9.1. Fan-out

Một cache miss cho `GET /product-detail/P42` có thể:

1. Đọc product từ PostgreSQL.
2. Gọi pricing service.
3. Gọi inventory service.

Một **cache miss request** tạo **ba downstream calls**. Nếu có 100 misses, không thể kết luận nguồn chỉ nhận 100 calls. Cần đo mỗi dependency hoặc thống nhất một đơn vị **logical origin operation** phù hợp.

```text
Origin calls bởi demand misses
    = Σ (số lần gọi nguồn thật từ từng miss)
```

Với số lời gọi mỗi miss trung bình `f` và không có coalescing/retry:

```text
Origin-call RPS ≈ Miss-request RPS × f
```

Nếu `f = 3` và có 120 miss requests/giây, hệ thống có thể tạo khoảng **360 downstream calls/giây** trên ba nguồn, dù miss rate chỉ là 12% của 1.000 request/giây.

### 9.2. Batch

Một loader dùng `SELECT ... WHERE id IN (...)` để tải **100 key** trong một query sẽ có:

- 100 key misses (theo định nghĩa lookup key).
- 1 query nguồn (theo định nghĩa **số query**).
- Chi phí I/O, bytes trả về và thời gian xử lý có thể khác query tải một key.

Nếu tối ưu chi phí DB, ngoài query count cần đo **row count, transferred bytes, DB CPU và latency**, không tuyên bố tránh 99% chi phí chỉ vì gộp 100 key vào một query.

### 9.3. Retry

Một miss có một loader nhưng request tới DB/API bị timeout và retry hai lần:

```text
Cache misses:         1
Loader attempts:      1
Origin HTTP attempts: 3
```

Nếu cache error còn kích hoạt retry ở nhiều JVM, origin load có thể tăng mạnh. Cần deadline tổng, backoff, jitter, circuit breaker và giới hạn concurrent loaders. Counter `loader_invocations` và `origin_calls_total` phải đo độc lập.

## 10. Liên hệ với độ trễ: hit rate cao không đồng nghĩa p99 thấp

Một mô hình đơn giản cho các nhóm request:

| Đường đi | Tỷ lệ request | Latency giả định |
| --- | ---: | ---: |
| Caffeine L1 hit | 60% | 2 ms |
| Redis L2 hit | 28% | 8 ms |
| Miss cả hai, đọc nguồn | 12% | 120 ms |

Nếu giả định các giá trị trên là **latency trung bình có điều kiện** của từng đường và bỏ qua biến động khác:

```text
E[Latency] ≈ 0,60 × 2 + 0,28 × 8 + 0,12 × 120
           = 1,20 + 2,24 + 14,40
           = 17,84 ms
```

Đây là **trung bình trọng số**, **không phải p95 hoặc p99**. Vì có 12% request đi nguồn, p99 có thể nằm trong nhóm miss; nếu DB bị stampede thì tail latency còn tăng.

Trong ví dụ single-flight, nhiều follower cùng chờ một lần đọc nguồn; origin calls giảm nhưng độ trễ follower có thể vẫn gần hoặc lớn hơn thời gian load. **Cần đo p95/p99 của toàn request**, không thay bằng phép tính trung bình hay chỉ nhìn hit rate.

### 10.1. Ba câu hỏi khi thay TTL

Giảm TTL thường làm tăng khả năng dữ liệu mới hơn, nhưng có thể làm miss tăng:

- **Hit/miss:** có nhiều request phải làm mới hơn không?
- **Origin avoidance:** có tạo thêm DB calls, burst cùng hết TTL và refresh ngoài giờ không?
- **Correctness/freshness:** tỷ lệ phục vụ bản cũ có giảm không; có giữ được SLO dữ liệu không?

Không tăng TTL chỉ để đạt KPI hit rate nếu nghiệp vụ yêu cầu dữ liệu mới hơn.

### 10.2. Hit rate không phản ánh đầy đủ dung lượng

Một cache có 95% hit rate nhưng chứa 80% byte của các entry hiếm dùng có thể tạo áp lực memory. Theo dõi:

- `maximumSize`/`maximumWeight` và eviction ở Caffeine.
- `used_memory`/RSS, `maxmemory`, eviction policy ở Redis.
- Kích thước entry, working set và số key chỉ được đọc một lần.
- Hit/miss theo nhóm dữ liệu/tenant có giới hạn cardinality.

Cache phân tán cần xem **theo shard**, không chỉ tổng cụm; một shard hot có thể hết memory trong khi shard khác còn nhiều headroom.

## 11. Caffeine: đo hit/miss thật trong một JVM

Caffeine hỗ trợ ghi thống kê bằng `recordStats()`. Ví dụ Java:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

public final class ProductCache {
    private final LoadingCache<String, ProductView> cache;

    public ProductCache(ProductRepository repository) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats()
            .build(repository::loadProduct);
    }

    public ProductView read(String id) {
        return cache.get(id);
    }

    public CacheStats stats() {
        return cache.stats();
    }
}
```

`ProductView` và `ProductRepository` là các kiểu do ứng dụng xây dựng. Code chỉ minh họa luồng lookup; repository cần timeout, xử lý lỗi, version và negative result theo hợp đồng.

Một snapshot stats có thể cung cấp `hitCount()`, `missCount()`, `loadSuccessCount()`, `loadFailureCount()`, `totalLoadTime()` và `evictionCount()` theo implementation/version đang dùng.

```java
CacheStats s = productCache.stats();
long hits = s.hitCount();
long misses = s.missCount();
double hitRate = (hits + misses) == 0
    ? Double.NaN
    : (double) hits / (hits + misses);
```

### 11.1. Giới hạn của stats local

- Số liệu thuộc **cache instance trong JVM hiện tại**, không tự là tổng cụm.
- Các metric hit/miss do Caffeine cung cấp chỉ phản ánh thao tác đi qua API cache/provider tương ứng; thao tác bypass không xuất hiện.
- `loadSuccessCount` là số lần loader hoàn thành theo thống kê provider, **không nhất thiết là số lệnh SQL/API nguồn thực tế**, nhất là khi repository fan-out, batch hoặc retry.
- Caffeine `LoadingCache.get` có thể gộp concurrent misses cùng key trong một cache instance, nhưng một JVM khác vẫn có loader riêng.
- Việc tính tỷ lệ từ **hai snapshot không cùng thời điểm** có thể tạo số liệu bất thường; nên xuất counter monotonic và tính rate/increase theo cùng cửa sổ.

### 11.2. CacheStats không đo freshness

Một hit Caffeine có thể giữ bản không còn đúng sau khi database commit; `expireAfterWrite` không tự cập nhật bản mới. Để có **valid hit rate**, ứng dụng cần instrument version/freshness ở read path và dùng cơ chế invalidation/refresh phù hợp.

## 12. Redis: hiểu `keyspace_hits` và `keyspace_misses`

Trong môi trường Redis được phép kiểm tra:

```redis
INFO stats
INFO keyspace
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Redis cung cấp thống kê như `keyspace_hits` và `keyspace_misses`. Chúng hữu ích để quan sát hành vi key lookup ở **Redis server/instance được hỏi**, nhưng cần hiểu các giới hạn:

1. Chúng là bộ đếm **của thao tác key lookup Redis theo semantics server**, không phải bộ đếm `GET /products` của riêng endpoint.
2. Chúng có thể bao gồm nhiều loại lệnh/cache/namespace mà cùng instance phục vụ.
3. Không thấy các request hit ngay ở Caffeine L1 vì những request đó **không gửi lookup tới Redis**.
4. Không đếm riêng các lần đọc database do demand load, refresh, prewarm hoặc retry.
5. Trên Redis Cluster, cần thu thập **nhiều node/shard** và tổng hợp đúng scope; một node không đại diện cho toàn cụm.
6. Counters có thể thay đổi khi restart/reset; cần quan sát và xử lý counter reset trong hệ thống metric.

### 12.1. Tính tỷ lệ từ chênh lệch bộ đếm

Giả sử trong hai thời điểm cách nhau 5 phút:

```text
Tại t0:
  keyspace_hits   = 1.000.000
  keyspace_misses =   200.000

Tại t1:
  keyspace_hits   = 1.084.000
  keyspace_misses =   216.000

Δhits   = 84.000
Δmisses = 16.000
Hit rate trong cửa sổ = 84.000 / (84.000 + 16.000)
                      = 84%
```

**Không dùng** `1.084.000 / (1.084.000 + 216.000)` để thay cho hit rate riêng 5 phút: đó là tỷ lệ tích lũy của những lần đếm từ trước, không phản ánh đúng cửa sổ cần phân tích.

### 12.2. Một Redis instance có nhiều nhóm dữ liệu

Nếu Redis đồng thời chứa cache sản phẩm, session, khóa điều phối và các key khác, số liệu toàn server có thể khác xa tỷ lệ hit của riêng `catalog:product:*`. Cần đo tại **adapter ứng dụng theo cacheName/group**, hoặc tách hạ tầng khi có yêu cầu cô lập mạnh. Không dùng `KEYS *` trên production để đếm metric chỉ vì muốn phân nhóm; thao tác quét không phù hợp có thể ảnh hưởng vận hành.

### 12.3. Redis Cluster và replica reads

Nếu client đọc một số shard qua replicas và một số shard qua primaries, số liệu theo node phải được gắn **role/route** và cách tính phải nhất quán. Một replica đang lag có thể cho raw hit một bản cũ: cần thêm metric stale/version từ ứng dụng. Lưu ý các replication/failover events có thể làm bộ đếm thay đổi/reset và gây gián đoạn; không suy từ hit rate server rằng origin QPS luôn thấp.

## 13. Spring Cache: không đo bằng số lần phương thức repository được gọi một cách đơn giản

Ví dụ:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public ProductView getProduct(String id) {
        return repository.loadProduct(id);
    }
}
```

Khi `@Cacheable` hoạt động qua Spring proxy, method body thường **không được chạy khi cache hit**. Vì vậy:

- Đếm số lần repository method chạy có thể giúp ước lượng **cache miss dẫn tới loader**, nhưng không là số lookup/hit.
- Một lời gọi repository có thể chạy retry, fan-out, SQL nhiều lần; không tự đồng nghĩa một origin call.
- Nếu phương thức được gọi trực tiếp **từ cùng bean** trong chế độ proxy thông thường, self-invocation có thể bỏ qua caching, khiến tỷ lệ khác dự đoán.
- `@Cacheable(sync = true)` có thể yêu cầu provider gộp computation cùng key nếu hỗ trợ, không mặc nhiên là distributed single-flight.
- CacheManager quyết định backend (Caffeine/Redis), TTL, serialization, stats; annotation không tự tạo metric source avoidance.

### 13.1. Nên instrument ở đâu?

Nên có các lớp đo độc lập:

```text
API boundary:
    request_total, cache_eligible, bypass, response_success/error

Cache adapter/provider:
    lookup_total{tier,cacheName,result=hit|miss|error}

Loader:
    load_started, load_coalesced, load_failed, load_duration

Source client/repository:
    origin_read_calls_total{dependency,reason}
    origin_read_latency, retries, timeouts

Correctness:
    valid_cache_served, stale_served, sourceVersion/servedVersion checks
```

Đặt các nhãn `tier`, `cacheName`, `dependency` và `reason` theo danh sách giá trị có kiểm soát. **Không** gắn mọi cache key, user ID, product ID hoặc tenant ID tùy ý làm nhãn metric vì cardinality có thể làm Prometheus/monitoring quá tải và lộ thông tin nhạy cảm.

### 13.2. Các loại source calls nên tách

| `reason` | Nguồn gọi bởi | Vì sao cần tách |
| --- | --- | --- |
| `demand_load` | Cache miss cần tải cho request | Đánh giá khả năng phục vụ cache |
| `refresh` | Refresh-ahead/refresh nền | Chi phí để giữ freshness |
| `warmup` | Job nạp trước | Chi phí cold-start prevention |
| `bypass` | Request không dùng cache | Đánh giá phạm vi áp dụng cache |
| `retry` | Thử lại sau lỗi | Tác động lỗi và retry storm |
| `other` | Tác vụ nguồn khác trong scope | Tránh bỏ sót tải không thuộc các nhóm trên |

Mỗi **lượt gọi thật** cần được gán **một reason chính** hoặc đếm theo mô hình event nhất quán; không cộng `retry` vào tổng rồi lại cộng các retry như thành phần của `demand_load` lần nữa.

## 14. Dashboard nào giúp ra quyết định đúng?

| Metric | Công thức/phạm vi | Cảnh báo diễn giải |
| --- | --- | --- |
| L1 hit rate | `L1_hits / (L1_hits + L1_misses)` | Không gồm request không vào JVM |
| L2 hit rate | `L2_hits / (L2_hits + L2_misses)` | Mẫu số chỉ là lookup thực sự tới L2 |
| Effective hit rate | `valid cache-served requests / eligible requests` | Chỉ dùng khi đường phục vụ được instrument rõ |
| Effective miss rate | `requests miss mọi tầng / eligible requests` | Bypass/error phải được báo riêng |
| Source-free response rate | `valid request served without source dependency / eligible requests` | Coalesced wait không tự là cache hit |
| Origin-call avoidance | `1 − actual origin calls / baseline calls` | Baseline phải tương đương; có thể âm |
| Demand origin QPS | `demand origin calls / thời gian` | Không tự bao gồm refresh/prewarm |
| Total origin QPS | `all origin read calls / thời gian` | So với giới hạn của từng dependency |
| Loader amplification | `origin loads / distinct miss episodes` theo định nghĩa | Phải đo/ước lượng miss episode |
| Cache error/bypass rate | `errors hoặc bypass / request hoặc lookup scope` | Không giấu trong miss |
| Stale/invalid response rate | `responses không đạt freshness/consistency / relevant responses` | Hit rate đẹp không bù được dữ liệu sai |
| p95/p99 API latency | Phân vị thực đo của request | Không suy từ latency trung bình |

Nên có **cùng dashboard** cho hit/miss, origin QPS, p95/p99, freshness và dung lượng. Nếu chỉ xem một tỷ lệ phần trăm, dễ đưa ra quyết định tăng TTL hoặc cache size sai.

### 14.1. Alert theo nhóm và shard

Ví dụ các tín hiệu cần điều tra:

- L1 hit rate giảm trên JVM mới sau scale-out, Redis QPS tăng.
- L2 miss rate tăng ở một shard nhưng tổng cụm vẫn ổn.
- Origin QPS tăng mà hit rate không đổi: refresh/retry/bypass hoặc fan-out đã đổi.
- Hit rate tăng nhưng p99 xấu hơn: lock wait, GC, serialization hoặc Redis network bottleneck.
- Cache raw hits cao nhưng valid hits giảm do stale/schema/permission mismatch.
- Eviction tăng ở một nhóm dữ liệu do payload phình to hoặc cardinality tăng.
- Redis outage khiến fallback dồn tải nguồn, connection pool bắt đầu timeout.

**Ngưỡng cảnh báo phải gắn với baseline và SLO cụ thể**, không có “hit rate chuẩn 95%” cho mọi nhóm. Một cache chứa key chỉ đọc một lần có thể hit thấp nhưng vẫn được thiết kế đúng.

## 15. Bài thực hành: đo cả hit, miss và avoidance trên một workload

### 15.1. Bối cảnh

Xây một API thử nghiệm với hai tầng:

- L1 Caffeine trên **hai JVM**.
- L2 Redis dùng chung.
- Nguồn là PostgreSQL hoặc một service giả lập có thể điều chỉnh latency.
- Cache key chứa đúng scope của sản phẩm/tenant, TTL ngắn cho bài test, version hợp lệ.
- Traffic gồm hot keys, one-hit keys, nonexistent keys, burst và đường bypass có kiểm soát.

Không dùng dữ liệu nhạy cảm hay thao tác làm thay đổi cấu hình Redis production để thực hành.

### 15.2. Chuẩn bị bộ đếm

Ghi nhận:

```text
requests_total
requests_cache_eligible_total
requests_bypass_total
l1_hits_total, l1_misses_total, l1_errors_total
l2_hits_total, l2_misses_total, l2_errors_total
positive_hits_total, negative_hits_total
loader_started_total, loader_coalesced_total
origin_read_calls_total (reason/dependency)
origin_read_duration, api_response_duration
cache_evicted_total, invalidated_total
stale_or_invalid_served_total
```

Đo trực tiếp tại nguồn hoặc qua client instrumented để xác nhận `origin_read_calls_total`. Bảo đảm không cộng dồn cùng một event từ cả lớp repository và HTTP client như hai calls nếu chúng là một request nguồn.

### 15.3. Năm phép chạy

| Lần chạy | Thay đổi | Điều cần quan sát |
| --- | --- | --- |
| A — Không cache | Bypass mọi cache cho các request đọc phù hợp | Baseline origin calls, latency, CPU nguồn |
| B — Cache-aside đơn giản | Bật L1/L2, không gộp concurrent load | Hit/miss, source calls và stampede ở hot key |
| C — Single-flight | Gộp load cùng key ở L1 hoặc adapter được hỗ trợ | Hit rate có thể gần như giữ nguyên nhưng origin calls giảm |
| D — Refresh-ahead | Thêm refresh nền cho key nóng | Latency có thể tốt hơn; total origin calls gồm refresh |
| E — Lỗi/partial outage | Redis timeout, nguồn chậm, retry | Tách error với miss; giới hạn origin QPS và thời gian chờ |

Với mỗi lần chạy, giữ cùng traffic profile, cửa sổ, cấu hình nguồn và giả định consistency. Nếu prewarm, phải xác định có tính vào chi phí tổng không; không so cache đã ấm với đối chứng lạnh mà bỏ qua khác biệt này.

### 15.4. Bài tính bắt buộc

Cho kết quả lần chạy C:

```text
Eligible requests:                10.000
L1 hits:                          6.000
L1 misses:                        4.000
L2 hits:                          2.800
L2 misses:                        1.200
Demand origin calls:                400
Refresh origin calls:               100
Retry origin calls:                  30
Baseline origin calls:           10.000
```

Tính và giải thích:

1. Hit rate và miss rate L1.
2. Hit rate và miss rate L2 **trên lượt đi đến L2**.
3. Effective cache hit/miss rate trên request đầu vào.
4. Source-free response rate.
5. Origin-call avoidance so với baseline, đã gồm refresh/retry.
6. Tác động đến origin-call avoidance nếu không có single-flight và demand calls tăng từ 400 lên 1.200.
7. Vì sao 94,7% origin-call avoidance **không bảo đảm** p99 request thấp?

**Đáp số:** L1 60%/40%; L2 70%/30%; end-to-end 88%/12%; source-free 88%; origin-call avoidance 94,7%; không single-flight còn 86,7%. p99 vẫn có thể cao vì các follower và miss phải đợi nguồn, lock hoặc retry.

### 15.5. Tiêu chí nghiệm thu

- Các bộ đếm có scope/mẫu số rõ và không tính trùng một request giữa các tầng.
- Trường hợp không có lookup được hiển thị `N/A` thay vì tự báo 100% hit.
- Các bộ đếm origin calls khớp trace/log nguồn trong giới hạn sai số đo.
- Single-flight giảm duplicate loads nhưng không bị đếm nhầm thành cache hit.
- Refresh, retry, prewarm, bypass và negative cache được tách riêng.
- Khi cache lỗi, metric error phản ánh đúng và fallback không gây retry storm.
- Không tăng tỷ lệ hit bằng cách phục vụ dữ liệu sai version/không đúng tenant.
- p95/p99, QPS nguồn, heap/GC và Redis memory đều đáp ứng ngân sách đã đặt.

## 16. Sai lầm thường gặp

**Sai lầm 1: “Hit rate 95% nghĩa 95% DB queries được tránh.”** Chưa chắc: miss có thể fan-out, hit có refresh nền, request có bypass và coalescing.

**Sai lầm 2: “L1 hit 60%, L2 hit 70%, vậy hit toàn hệ thống 130%.”** Hai tỷ lệ có mẫu số khác nhau; trong mô hình tuần tự, effective hit rate là 88%.

**Sai lầm 3: “Cache miss nào cũng gọi nguồn đúng một lần.”** Single-flight, negative result, retry, batch, circuit breaker và fan-out phá vỡ tương đương đó.

**Sai lầm 4: “Redis `keyspace_hits` chính là số request API hit.”** Đây là bộ đếm theo Redis server/instance và các thao tác key lookup được tính, không bao gồm Caffeine L1 hits.

**Sai lầm 5: “Cache lỗi thì cộng vào miss để dashboard gọn.”** Timeout/provider failure là nguyên nhân vận hành khác với missing key; cần đo riêng.

**Sai lầm 6: “HTTP 404 luôn là cache miss.”** Negative cache hit hợp lệ vẫn có thể trả 404 mà không gọi database.

**Sai lầm 7: “Chỉ cần nhìn `cache.stats().loadSuccessCount` để biết DB QPS.”** Một loader có thể gọi nhiều nguồn hoặc retry; metrics provider không thay cho instrumentation tại nguồn.

**Sai lầm 8: “Hit rate cao đồng nghĩa p99 thấp.”** Các request miss/follower có thể tạo tail latency lớn; Redis network/GC cũng có thể khiến hit chậm.

**Sai lầm 9: “Thay đổi TTL để hit cao hơn luôn tốt.”** TTL dài có thể làm dữ liệu stale; phải đo đúng đắn/freshness.

**Sai lầm 10: “Prewarm làm nguồn tiết kiệm tất cả hit sau đó.”** Warm-up có chi phí tải trước; nhiều request sau lần demand load đầu vốn đã hit dù không warm.

**Sai lầm 11: “Tổng memory còn dư tức mọi shard đều đủ dung lượng.”** Một shard Redis đầy vẫn eviction dù shard khác còn nhiều RAM.

**Sai lầm 12: “Đọc counter tích lũy một lần là hit rate của 5 phút gần nhất.”** Phải lấy chênh lệch/rate trong cùng cửa sổ, xử lý reset.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Cache có 9.000 hit và 1.000 miss trong cùng cửa sổ, không có lỗi. Hit/miss rate là bao nhiêu?

*Gợi ý:* 90% và 10%.

**Câu 2.** Trong 10.000 request, L1 hit 6.000, L2 nhận 4.000 lookup và hit 2.800. L2 hit rate và effective hit rate lần lượt là bao nhiêu?

*Gợi ý:* 70% của lượt tới L2; 88% của request đầu vào.

**Câu 3.** 1.200 request miss cả hai tầng nhưng chỉ 400 origin calls vì single-flight. Có được cộng 800 follower vào cache hits không?

*Gợi ý:* Không; chúng phải chờ loader. Đo coalesced/follower riêng.

**Câu 4.** Baseline 10.000 origin calls, thực tế 530 calls gồm demand, refresh, retry. Tỷ lệ tránh gọi nguồn là bao nhiêu?

*Gợi ý:* `(10.000 − 530) / 10.000 = 94,7%` theo đúng giả định baseline.

**Câu 5.** 2.000 request bypass cache trong tổng 12.000, 8.800 request hit hợp lệ. Vì sao 88% không phải tỷ lệ hit trên toàn bộ endpoint?

*Gợi ý:* 88% có mẫu số 10.000 eligible lookups; trên 12.000 request, tỷ lệ served-from-cache là khoảng 73,33%.

**Câu 6.** Nếu `H + M = 0` trong một phút, nên báo hit rate là bao nhiêu?

*Gợi ý:* Không xác định/`N/A`; không có mẫu để tính.

**Câu 7.** Một cache hit trả giá cũ không đáp ứng yêu cầu đặt đơn. Có nên tính nó là valid hit?

*Gợi ý:* Không; raw provider hit khác valid application hit.

**Câu 8.** Redis `GET` timeout nhưng API fallback DB. Vì sao không nên coi đây là một missing-key event?

*Gợi ý:* Đây là provider error; nguyên nhân và cách xử lý khác cache miss bình thường.

**Câu 9.** Một miss tải product, pricing và inventory. Origin QPS có thể khác miss QPS như thế nào?

*Gợi ý:* Một miss có thể tạo nhiều downstream calls; cần đếm theo dependency.

**Câu 10.** Tại sao prewarm làm hit rate cao hơn nhưng total origin-call avoidance vẫn có thể thấp hoặc âm?

*Gợi ý:* Warm-up đọc rất nhiều key không được dùng, cộng thêm chi phí trước giờ peak.

**Câu 11.** Một cache hit ở Caffeine L1 có được phản ánh trong `keyspace_hits` của Redis không?

*Gợi ý:* Không, request này không tra Redis.

**Câu 12.** Giảm TTL khiến miss tăng nhưng stale response giảm. Nên đánh giá bằng những nhóm metric nào?

*Gợi ý:* Hit/miss, origin calls, latency p95/p99, freshness/correctness và tài nguyên.

## Ghi nhớ

**Hit rate và miss rate** phải tính trên **cùng tập lookup**: `H/(H+M)` và `M/(H+M)`, đồng thời xử lý riêng lỗi/bypass. Với cache hai tầng tuần tự, hit của Redis L2 có mẫu số là **request miss L1**, còn tỷ lệ hit đầu cuối là `h1 + (1−h1)×h2`. Không cộng các tỷ lệ khác mẫu số và không đồng nhất HTTP success/404 với hit/miss.

**Tỷ lệ tránh truy cập nguồn** cần định nghĩa rõ: tỷ lệ request được phục vụ từ cache hợp lệ **không cần nguồn**, hay tỷ lệ **giảm số lần gọi nguồn so với baseline** `(baseline−actual)/baseline`. Cache miss không luôn tương ứng một origin call vì single-flight, fan-out, batch và retry; refresh/prewarm/bypass cũng tạo source calls ngoài cache miss. Trong **DATA_CACHING**, kết luận chỉ đáng tin khi số liệu được đo từ đúng tầng **Caffeine, Redis, Spring Cache và nguồn**, có cùng cửa sổ/đơn vị, đi kèm **p95/p99, origin QPS, freshness, consistency và chi phí bộ nhớ**. Tối ưu cache là giảm tải **mà không làm sai kết quả**, không chỉ nâng một phần trăm hit rate.
