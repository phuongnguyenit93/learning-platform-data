# Xác định ngưỡng mà cache làm hệ thống chậm hơn

> **Chương:** Hiệu năng và chi phí  
> **Module:** `DATA_CACHING`

## 1. Cache là một đường đi bổ sung, không phải “tăng tốc miễn phí”

Một API tra cứu thông tin sản phẩm đang đọc database trực tiếp và có thời gian phản hồi trung bình 20 ms. Nhóm phát triển thêm Redis để giảm tải nguồn. Sau triển khai, một số request trả về trong 5 ms khi hit Redis, nhưng các request miss mất tới 26 ms vì phải tra Redis trước rồi mới gọi database và điền lại cache.

Nếu hầu hết request đều hit, cache cải thiện latency. Nhưng khi ít request hit, **mỗi cache miss đều phải trả thêm chi phí cho thao tác tra cache**. Latency trung bình có thể **cao hơn đường không dùng cache**, dù một lượt cache hit riêng lẻ rất nhanh.

Đây là câu hỏi trọng tâm của bài: **Tỷ lệ hit, chi phí của một lượt miss và những điều kiện tải nào khiến việc có cache trở nên chậm hơn?** Ngưỡng đó không phải một số cố định như 80% hoặc 95%. Nó phụ thuộc vào:

- Thời gian đọc nguồn trực tiếp, so với thời gian truy vấn cache.
- Chi phí tạo cache key, serialization/deserialization, kết nối mạng, lock, version check và ghi lại entry sau miss.
- Hit rate **hợp lệ**, phân bố request và cơ chế đồng thời.
- CPU, memory, GC, connection pool, Redis network, eviction, TTL, refresh và các lần retry.
- Mục tiêu đánh giá: **latency trung bình, p95/p99, throughput, tải database, chi phí tiền hay tính đúng đắn**.

Trong module **DATA_CACHING**, chúng ta học thiết kế cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; áp dụng Caffeine, Redis và Spring Cache để giảm độ trễ và tải nguồn **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Cache chỉ đáng dùng khi lợi ích đo được vượt chi phí và đáp ứng hợp đồng nghiệp vụ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân rã latency của đường **không cache**, **cache hit** và **cache miss**.
2. Suy ra công thức **hit rate hòa vốn** cho latency trung bình dưới các giả định cụ thể.
3. Tính ngưỡng bằng số liệu và nhận biết trường hợp cache không thể cải thiện latency.
4. Hiểu vì sao p99, queueing, contention và cache outage có thể khiến cache chậm dù hit rate cao.
5. Đánh giá **hòa vốn chi phí** độc lập với hòa vốn độ trễ.
6. Đo thực tế trên Caffeine, Redis, Spring Cache và đường đọc nguồn.
7. Thiết kế thử nghiệm đối chứng, phân nhóm workload, fault injection và quyết định giữ, bỏ, chuyển tầng hoặc giới hạn cache.

## 2. “Chậm hơn” là chậm theo chỉ số nào?

Trước khi tính công thức, xác định **đơn vị và mục tiêu so sánh**.

| Mục tiêu | Câu hỏi phải trả lời | Cạm bẫy |
| --- | --- | --- |
| Latency trung bình | Trung bình request có cache thấp hơn đường trực tiếp không? | Có thể tốt về trung bình nhưng p99 xấu |
| p95/p99 | Những request chậm nhất có bị kéo dài bởi miss/lock/GC không? | Không suy percentile từ latency trung bình |
| Throughput | Dưới cùng SLO, hệ thống chịu được bao nhiêu RPS? | Hit nhanh nhưng Redis/connection pool tắc |
| Tải nguồn | Cache giảm DB/API source QPS, CPU, I/O, bytes bao nhiêu? | Hit rate không bằng tỷ lệ tránh mọi source calls |
| Chi phí tiền | Tiền Redis/RAM/network/vận hành có thấp hơn chi phí nguồn tránh được? | Không phải mọi DB query có giá cận biên tuyến tính |
| Độ mới/đúng đắn | Dữ liệu trả có đáp ứng consistency, freshness và quyền truy cập không? | Tăng TTL để “đẹp hit rate” có thể trả sai |
| Độ tin cậy | Khi cache lỗi, request có timeout/burst vào DB không? | Một tầng bổ sung tạo dependency mới |

Ví dụ, Redis làm **latency trung bình tăng 1 ms** nhưng giảm tải DB 60% và bảo vệ nguồn khi peak có thể vẫn là một đánh đổi được chấp thuận. Ngược lại, cache hit 99% nhưng 1% request miss khiến p99 vượt SLO hoặc trả phiên bản sai cũng không thể gọi là thành công.

**Không dùng một ngưỡng chung cho mọi KPI.** Bài sẽ tính ngưỡng cho **latency trung bình** trước, rồi bổ sung đánh giá tail latency, tải và cost.

## 3. Mô hình đường đi của một request

Giả sử mỗi request thuộc cùng một nhóm sản phẩm, cùng phạm vi tenant/locale, và được phép tra cache.

```mermaid
flowchart TD
    A[Request API] --> B{Chiến lược?}
    B -- Không cache --> C[Đọc nguồn trực tiếp]
    C --> D[Trả kết quả]
    B -- Có cache --> E[Chuẩn hóa key, lookup cache]
    E --> F{Hit hợp lệ?}
    F -- Có --> G[Decode, version check, trả]
    F -- Miss --> H[Loader / coordination]
    H --> I[Đọc nguồn]
    I --> J[Encode + put cache, hoặc skip theo policy]
    J --> K[Trả kết quả]
```

Đặt các đại lượng latency cho **cùng một loại request và cùng điều kiện tải**:

- `T0`: latency trung bình khi **đọc nguồn trực tiếp, không sử dụng cache**.
- `Th`: latency trung bình **đầu cuối trên một cache hit hợp lệ**; tính cả tạo key, lookup, network, decode và validation liên quan.
- `Tm`: latency trung bình **đầu cuối trên một cache miss**, gồm lookup thất bại, load nguồn, coordination và phần ghi cache nằm trên critical path.
- `h`: xác suất/tỷ lệ cache hit hợp lệ trên các request đủ điều kiện tra cache, trong cửa sổ đo.

**Quan trọng:** `Th` và `Tm` là thời gian **toàn đường của nhánh**, không phải chỉ `GET` Redis hoặc chỉ SQL query. Nếu `Tm` đã bao gồm đọc DB, không cộng `T0` thêm lần nữa.

### 3.1. Phân rã sâu để tìm chỗ cache gây chậm

Một biểu diễn hữu ích:

```text
T0 ≈ API overhead + direct source access + response processing

Th ≈ API overhead + cache-key work + cache lookup
   + decode + freshness/permission checks + response processing

Tm ≈ API overhead + cache-key work + cache lookup miss
   + lock/queue wait + source access
   + cache serialization/write-on-miss (nếu đồng bộ)
   + response processing
```

Không coi các thành phần trong công thức là những số luôn **cộng tuyến tính ngoài đời**: prefetch, async writes, batching hoặc overlap có thể khiến critical path khác đi. Hãy đo nhánh request thật qua tracing và timing.

### 3.2. Ví dụ các loại cache

| Tầng | Lợi thế kỳ vọng | Overhead có thể làm chậm |
| --- | --- | --- |
| Caffeine local L1 | Không qua network, đọc thường rất nhanh | Heap/GC, lock/contention, object weight, key construction |
| Redis remote L2 | Chia sẻ giữa JVM, giảm nhiều lượt DB read | Network RTT, TLS, connection pool, serialization, cluster redirect |
| CDN/API gateway cache | Trả gần client, giảm request vào backend | Cache-control sai, invalidation, miss qua nhiều tầng |
| Nhiều tầng L1 + L2 | Giảm cả lượt Redis và lượt DB | Mỗi miss có thêm lookup, bất đồng bộ L1/L2, dung lượng trùng |

Điều cần so sánh là **đường đọc end-to-end**, không phải đặc tính marketing như “Redis trả trong dưới 1 ms” vì request thực còn có proxy, network và decode.

## 4. Công thức ngưỡng hòa vốn của latency trung bình

Với mô hình đơn giản **mỗi request hit hoặc miss, không có bypass/error, điều kiện tải ổn định**:

```text
E[T_cache] = h × Th + (1 − h) × Tm
           = Tm − h × (Tm − Th)

Đường không cache: E[T_no_cache] = T0

Cache nhanh hơn về trung bình khi:
E[T_cache] < T0
```

Nếu `Tm > Th` (miss chậm hơn hit), chuyển vế:

```text
Tm − h × (Tm − Th) < T0

h × (Tm − Th) > Tm − T0

Hit-rate break-even:
h* = (Tm − T0) / (Tm − Th)

Nếu h > h*, cache nhanh hơn về trung bình.
Nếu h = h*, hai đường bằng nhau về trung bình.
Nếu h < h*, cache chậm hơn về trung bình.
```

Đây là **ngưỡng có điều kiện**, không phải một SLO hoặc chứng minh cache an toàn trong mọi tải.

### 4.1. Trường hợp đặc biệt khi áp dụng công thức

| Điều kiện | Diễn giải đúng |
| --- | --- |
| `Th < T0 < Tm` | Có một ngưỡng `h*` nằm giữa 0 và 1; hit rate phải vượt ngưỡng |
| `Tm ≤ T0` và `Th < Tm` | Cả hit lẫn miss không chậm hơn đường trực tiếp trong mô hình; không cần hit rate dương để cải thiện latency trung bình |
| `Th ≥ T0` và `Tm > Th` | Ngay cả hit cũng không nhanh hơn direct; **không có h trong [0,1]** giúp cache nhanh hơn |
| `Th = Tm` | Hit rate không đổi latency nhánh; so trực tiếp `Th` với `T0` |
| `Th > Tm` | Mô hình “hit nhanh hơn miss” không áp dụng; cần xem lại đường đi và bất đẳng thức theo dấu mẫu số |
| `T0`, `Th`, `Tm` đổi theo traffic | Ngưỡng cũng đổi; không lấy số đo off-peak áp vào peak |

**Không làm tròn tỷ lệ hòa vốn để rồi coi kết quả xấp xỉ là chắc chắn.** Nếu điểm đo gần ngưỡng, sai số mạng/GC và sự thay đổi workload có thể đảo chiều kết quả; cần biên an toàn và thử nghiệm đối chứng.

## 5. Ví dụ tính toán: cache bắt đầu nhanh hơn ở khoảng 28,6% hit

Giả sử benchmark trong cùng điều kiện có:

```text
T0 = 20 ms   # direct DB read, không lookup Redis
Th =  5 ms   # Redis hit end-to-end
Tm = 26 ms   # Redis miss, DB read rồi put cache
```

Áp dụng công thức:

```text
h* = (26 − 20) / (26 − 5)
   = 6 / 21
   ≈ 0,2857 = 28,57%
```

Với những giả định trên, **hit rate hợp lệ vượt khoảng 28,6%** mới giúp cache cải thiện **latency trung bình**.

| Hit rate `h` | Tính `E[T_cache]` | Latency trung bình có cache | So với direct 20 ms |
| --- | --- | ---: | --- |
| 0% | `0 × 5 + 1 × 26` | 26,00 ms | Chậm hơn 6,00 ms |
| 15% | `0,15 × 5 + 0,85 × 26` | 22,85 ms | Chậm hơn 2,85 ms |
| 28,57% | `0,2857 × 5 + 0,7143 × 26` | ≈ 20,00 ms | Gần hòa vốn |
| 30% | `0,30 × 5 + 0,70 × 26` | 19,70 ms | Nhanh hơn 0,30 ms |
| 50% | `0,50 × 5 + 0,50 × 26` | 15,50 ms | Nhanh hơn 4,50 ms |
| 75% | `0,75 × 5 + 0,25 × 26` | 10,25 ms | Nhanh hơn 9,75 ms |
| 95% | `0,95 × 5 + 0,05 × 26` | 6,05 ms | Nhanh hơn 13,95 ms |

### 5.1. Vì sao miss lại chậm hơn direct?

Trong ví dụ, `Tm − T0 = 6 ms` là overhead gộp của một lần đi qua cache nhưng không lấy được dữ liệu: tạo key, Redis lookup, network, lock/load coordination và write-back nằm trên critical path. Tăng hit rate có thể bù overhead đó; nhưng nếu nguồn vốn đã rất nhanh, overhead cache chiếm tỷ trọng lớn và hòa vốn khó hơn.

### 5.2. Minh họa ngưỡng

```mermaid
flowchart LR
    A["Hit rate thấp hơn 28,57%"] --> B["Cache chậm hơn direct về trung bình"]
    C["Hit rate xấp xỉ 28,57%"] --> D["Hai đường hòa vốn"]
    E["Hit rate cao hơn 28,57%"] --> F["Cache nhanh hơn direct về trung bình"]
```

Đây là **kết quả của một bộ số giả định**, không phải mục tiêu hit rate chung của Redis/Caffeine.

## 6. Trường hợp cache làm chậm hệ thống dù hit rate là 100%

Giả sử dữ liệu đã ở một bộ nhớ local/tầng nguồn rất gần và truy cập trực tiếp chỉ mất:

```text
T0 = 4 ms
Th = 6 ms
Tm = 11 ms
```

Ngay cả mọi request đều hit:

```text
E[T_cache] khi h = 1 = Th = 6 ms > T0 = 4 ms
```

Ở đây **không tồn tại tỷ lệ hit nào** giúp giảm latency trung bình trong khoảng 0–100%. Nguyên nhân có thể là Redis được đặt xa qua network, payload nhỏ nhưng serialization/TLS tốn chi phí, hoặc việc tạo cache key/phân quyền tốn hơn truy vấn nguồn.

**Tuy nhiên**, cache vẫn có thể giảm số lần truy cập nguồn, bảo vệ một dependency có tài nguyên hạn chế, hoặc tăng khả dụng theo hợp đồng. Hãy đánh giá **độ trễ và lợi ích tải nguồn riêng biệt**, đừng vội xóa cache chỉ vì một số đo microbenchmark.

### 6.1. Chọn tầng phù hợp

Nếu Redis remote hit chậm hơn direct query cho một nhóm dữ liệu, có thể:

- **Bỏ cache** cho nhóm ít được đọc lại và nguồn rẻ.
- Thử **Caffeine L1** nếu có working set nhỏ, nhiều lượt đọc lặp trong một JVM, và chi phí heap/GC phù hợp.
- Di chuyển Redis gần ứng dụng hoặc tối ưu connection pooling, TLS, serialization và round trips.
- Đổi cache key để giảm cardinality và tăng reuse **mà không làm sai scope**.
- Tách nhóm dữ liệu thay đổi nhanh khỏi nhóm ổn định thay vì kéo dài TTL của mọi key.

Không lấy một endpoint nhanh rồi áp cùng chính sách cho tất cả endpoints: payload lớn, fan-out tốn nhiều dịch vụ và nguồn bị quá tải có điểm hòa vốn khác.

## 7. Ngưỡng hòa vốn thay đổi khi có nhiều loại request

Trong thực tế, một API trả:

- Sản phẩm phổ biến và sản phẩm hiếm gặp.
- Payload nhỏ và payload lớn.
- Request local cùng vùng và request qua nhiều region.
- Đường đọc được phép stale và đường đọc phải có version mới.

Giả sử có hai nhóm với lưu lượng `wA` và `wB = 1 − wA`. Mỗi nhóm có `T0,i`, `Th,i`, `Tm,i` và `hi`:

```text
E[T_cache] =
    wA × [hA × Th,A + (1−hA) × Tm,A]
  + wB × [hB × Th,B + (1−hB) × Tm,B]

E[T_direct] = wA × T0,A + wB × T0,B
```

Vì các nhóm có chi phí khác nhau, **một hit rate tổng duy nhất có thể che việc cache làm chậm một nhóm quan trọng**.

### 7.1. Ví dụ nhóm request ít tái sử dụng

Giả sử:

| Nhóm | Tỷ trọng requests | Direct `T0` | Hit `Th` | Miss `Tm` | Hit rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hot catalog | 80% | 20 ms | 5 ms | 26 ms | 90% |
| One-hit search query | 20% | 8 ms | 5 ms | 14 ms | 5% |

```text
Hot catalog:    0,90×5 + 0,10×26 = 7,10 ms
One-hit search: 0,05×5 + 0,95×14 = 13,55 ms

Cache trung bình toàn bộ:
  0,80×7,10 + 0,20×13,55 = 8,39 ms

Direct trung bình toàn bộ:
  0,80×20 + 0,20×8 = 17,60 ms
```

Cache **cải thiện trung bình toàn hệ thống**, nhưng làm nhóm one-hit search **chậm hơn 5,55 ms**. Nếu các request search có SLO riêng 10 ms, không thể viện dẫn con số 8,39 ms toàn hệ thống để nói chúng đạt yêu cầu.

**Quyết định tốt hơn** có thể là cache nhóm hot catalog và bypass cache cho query chỉ xuất hiện một lần, hoặc tối ưu key/admission cho nhóm query.

### 7.2. Latency còn phụ thuộc nguồn có bị cache làm thay đổi tải

`T0` đo lúc không cache có thể **tăng mạnh khi nguồn phải phục vụ toàn bộ traffic**. Ngược lại, cache giảm source QPS khiến DB đỡ queue và lượt miss đọc DB có thể **nhanh hơn**. Vì thế lấy `T0`/`Tm` từ hai thời điểm tải khác nhau rồi tính hòa vốn là **so sánh không công bằng**.

Để so đúng, chạy đối chứng có workload tương đương, theo dõi DB CPU/IO, connection pool, read replicas, số query concurrent và xử lý sự ảnh hưởng giữa hai nhóm thử nghiệm.

## 8. Cache nhiều tầng: một công thức hòa vốn khác

Giả sử request đi theo thứ tự **Caffeine L1 → Redis L2 → nguồn**.

Đặt:

- `h1`: xác suất hit hợp lệ tại L1 trên request đủ điều kiện.
- `h2`: xác suất hit hợp lệ tại L2 **có điều kiện đã miss L1**.
- `T1`: latency đầu cuối nếu hit L1.
- `T2`: latency đầu cuối nếu miss L1 nhưng hit L2.
- `T12m`: latency đầu cuối nếu miss cả L1 và L2, bao gồm lần nạp nguồn và việc điền cache trên critical path.

```text
E[T_L1_L2] =
      h1 × T1
    + (1 − h1) × h2 × T2
    + (1 − h1) × (1 − h2) × T12m
```

Ví dụ minh họa:

```text
h1 = 60%; h2 = 70% (trên những lượt đã miss L1)
T1 = 1 ms; T2 = 6 ms; T12m = 30 ms

E[T_L1_L2] =
  0,60×1 + 0,40×0,70×6 + 0,40×0,30×30
= 0,60 + 1,68 + 3,60
= 5,88 ms
```

Nếu đường direct có `T0 = 18 ms` trong điều kiện tương đương, hai tầng cải thiện latency trung bình. Nhưng nếu việc nạp/GC của Caffeine hoặc Redis timeout tăng, `T1/T2/T12m` đổi và kết quả phải tính lại.

### 8.1. Không cộng hit rate của L1 với hit rate điều kiện của L2

`60% + 70% = 130%` là sai vì **hai mẫu số khác nhau**. Với đường đi tuần tự:

```text
Effective hit rate = h1 + (1−h1)×h2
                   = 0,60 + 0,40×0,70 = 88%

Effective miss rate = (1−h1)×(1−h2)
                    = 0,40×0,30 = 12%
```

Đây là hit/miss **theo các request qua cả hai tầng**, không thay thế công thức latency. Hai cache có cùng effective hit rate vẫn có thể khác xa về độ trễ vì `T1` và `T2` khác nhau.

### 8.2. Khi L1 khiến hệ thống chậm hơn

Caffeine L1 thường có lookup rẻ nhưng không phải miễn phí. Với payload nặng, cache local có thể tăng heap pressure, tần suất GC hoặc chi phí copy/deserialize. Nếu mỗi hit L1 dùng object lớn dẫn tới GC stop-the-world, p99 có thể xấu dù hầu hết hit chỉ tốn microseconds.

Quyết định giữ L1 cần dựa trên **đo request end-to-end, heap/GC, allocation rate và Redis QPS**, không chỉ microbenchmark `cache.get`.

## 9. p95/p99: vì sao công thức trung bình không đủ?

Giả sử một cache có:

```text
Hit rate = 95%
Hit latency = 2 ms (giả định cố định)
Miss latency = 150 ms (giả định cố định)
```

Latency trung bình:

```text
E[T] = 0,95×2 + 0,05×150
     = 1,9 + 7,5 = 9,4 ms
```

Mặc dù trung bình chỉ 9,4 ms, **5% request miss mất 150 ms**. Phân vị 99 của toàn bộ phân bố này là **150 ms**. Nếu SLO p99 yêu cầu dưới 100 ms, hệ thống **vi phạm SLO dù hit rate 95%**.

### 9.1. Độ trễ thực không có hai giá trị cố định

Trong sản phẩm thật, `Th` và `Tm` là **phân bố**:

- Một Redis hit đôi khi phải chờ connection pool, network hoặc redirect cluster.
- Một miss có thể gặp lock contention, DB queue hoặc nhiều lần retry.
- GC pause ảnh hưởng cả hit lẫn miss trong JVM.
- Cache outage tạo nhóm timeout, fallback lâu hơn cả miss thông thường.

Muốn đo p99, hãy giữ histogram/trace của **request đầu cuối** trong cửa sổ thực tế, thay vì tính p99 từ `p99_hit`, `p99_miss` hoặc công thức trung bình.

### 9.2. Không cộng percentile của từng chặng

Không thể suy:

```text
p99(API) = p99(Redis GET) + p99(DB query) + p99(serialization)
```

Các percentile riêng có thể đến từ các request khác nhau và thời điểm khác nhau. Cần tracing end-to-end hoặc histogram của toàn request, phân nhóm theo cache result/hit/miss/timeout để tìm nguyên nhân.

### 9.3. Đo cold start và failure riêng

Một cache ấm ở tải nhẹ có thể có p99 tốt, nhưng lúc deployment đồng loạt:

1. Caffeine L1 mới khởi động rỗng.
2. Redis L2 thiếu hot key do TTL hoặc invalidation.
3. Hàng trăm request cùng miss.
4. DB queue đầy, khiến `Tm` tăng.
5. Cache càng chậm được điền, cửa sổ miss càng kéo dài.

Ngưỡng hòa vốn đo lúc steady-state **không bảo đảm** vẫn đúng trong cold-start/failover. Đây là lý do cần kiểm thử cache stampede và fallback load.

## 10. Bão miss và queueing: khi cache làm nguồn nghẽn hơn

Giả sử 2.000 request/giây, hit rate ổn định 95%:

```text
Miss-request rate ≈ 2.000 × (1 − 0,95)
                  = 100 request/s
```

Nhưng nếu Redis outage hoặc key nóng bị xóa đồng loạt và mọi request miss, nguồn có thể phải nhận gần **2.000 lượt load/giây** trước khi cache kịp ấm lại — **20 lần** so với 100 request/s ở steady-state (giả định một request miss gọi nguồn một lần).

Nếu DB chỉ xử lý bền vững 500 QPS cho loại truy vấn này, hàng đợi sẽ tăng, tạo timeout và làm `Tm` cao hơn nhiều so với mô hình ban đầu.

### 10.1. Single-flight và global bulkhead xử lý hai vấn đề khác nhau

- **Single-flight theo key:** gộp nhiều request cùng miss `P42` vào một loader trong phạm vi hỗ trợ.
- **Global loader concurrency limit:** giới hạn tổng số key khác nhau được nạp đồng thời, bảo vệ DB/connection pool.
- **Rate limit/circuit breaker:** cắt hoặc trì hoãn tải khi nguồn không chịu nổi.
- **TTL jitter / refresh có kiểm soát:** giảm nhiều key cùng hết hạn tại một thời điểm.

Một Caffeine `LoadingCache.get` có thể gộp load cùng key **trong một JVM**, nhưng không tự gộp qua mọi JVM. Redis `GET` chung không tự tạo single-flight trên toàn cluster. Dùng distributed lock có lease chỉ như một phần giao thức điều phối; cần xét loader cũ ghi muộn và version guard.

### 10.2. Cache miss vì lỗi khác miss do key không có

Nếu Redis timeout trong 80 ms rồi service mới fallback DB, nhánh lỗi có thể:

```text
T_errorFallback ≈ 80 ms cache timeout + 20 ms DB + xử lý khác
                > Tm thông thường
```

Không gộp `cache_error` vào `cache_miss` rồi dùng chung `Tm = 26 ms`. Khi đánh giá ngưỡng, tách thêm nhánh **provider error/fallback**, có tỷ trọng và latency riêng.

## 11. Mô hình mở rộng: bypass, lỗi và nhánh request

Giả sử trong toàn bộ request:

- `b`: tỷ lệ request **bypass cache** do policy.
- Trong nhóm đủ điều kiện cache, `e`: tỷ lệ **cache error**.
- Trong nhóm không lỗi, `h`: tỷ lệ hit hợp lệ.
- `Tb`: thời gian của nhánh bypass.
- `Te`: thời gian của nhánh cache error/fallback.

Với cách phân loại loại trừ nhau, mô hình kỳ vọng:

```text
E[T] =
    b × Tb
  + (1 − b) × [
        e × Te
      + (1 − e) × (h × Th + (1 − h) × Tm)
    ]
```

Công thức giúp tránh sai lầm lấy **hit rate trên eligible healthy lookups** làm tỷ lệ hit trên toàn bộ request. `b` và `e` tăng có thể làm hiệu năng cuối thay đổi dù `h` không đổi.

Nếu request bị circuit breaker từ chối và không có latency nguồn, phải tính đó là **phản hồi thất bại hoặc degraded** theo contract; không thưởng cho việc trả lỗi nhanh như thể một cache hit thành công.

### 11.1. Khi cache có background refresh

Một cache hit có thể kích hoạt refresh bất đồng bộ. Nếu refresh **không nằm trên critical path** của request, không cộng một thời gian refresh nguyên vẹn vào `Th`; thay vào đó đo:

- Latency người dùng theo đường hit.
- Origin QPS từ refresh.
- CPU/network/bộ nhớ tăng do refresh cạnh tranh tài nguyên.
- Staleness và deadline của refresh.

Refresh nền vẫn có thể khiến `Th` tăng gián tiếp khi chiếm hết connection pool/CPU. Khi đó số đo mới của `Th` ở cùng workload đã phản ánh contention; **không được cộng overhead hai lần**.

## 12. Hòa vốn chi phí vận hành khác hòa vốn latency

Độ trễ là đơn vị **ms/request**; chi phí có thể là **tiền, CPU-seconds, DB I/O, network bytes hoặc RAM-month**. Không cộng thẳng một GB RAM vào 1 ms latency.

Đặt theo một cửa sổ có `N` request:

- `Co`: chi phí đơn vị một request nguồn trực tiếp trong baseline (mô hình lý tưởng hóa).
- `Cl`: chi phí lookup cache cho mỗi request trong mô hình.
- `Cf`: chi phí ghi/điền cache cho mỗi miss.
- `F`: chi phí cố định cache: máy Redis, memory, vận hành, replication, monitoring.
- `Bg`: tổng chi phí warm-up/refresh/retry nền **chưa được tính** trong các thành phần kia.
- `h`: tỷ lệ hit hợp lệ trong `N` request.

### 12.1. Mô hình chi phí đơn giản

```text
Không cache:
    Cost_direct ≈ N × Co

Có cache:
    Cost_cache ≈ N × Cl
               + N × (1 − h) × (Co + Cf)
               + F + Bg
```

Điều kiện cache rẻ hơn:

```text
N × Co > N × Cl + N × (1 − h) × (Co + Cf) + F + Bg

h × (Co + Cf) > Cl + Cf + (F + Bg)/N

Cost break-even hit rate:
h_cost* = [Cl + Cf + (F + Bg)/N] / (Co + Cf)
```

**Giới hạn:** công thức giả định mỗi miss gọi đúng một nguồn, mỗi hit không gọi nguồn và các chi phí cận biên có thể cộng tuyến tính. Trong thực tế:

- Database có capacity theo tầng/instance; tiết kiệm 10% QPS không chắc giảm hóa đơn 10%.
- Batch, retry, fan-out và single-flight làm thay đổi số source calls.
- Replica tăng RAM/network và chi phí failover.
- Cache network egress/cross-region, TLS, backup/persistence và đội vận hành có chi phí riêng.
- Giá trị business của p99/availability không quy đổi trực tiếp thành một giá mỗi query.

Vì vậy đây là **công cụ suy luận**, không thay thế tính ngân sách thực tế bằng metric/hóa đơn.

### 12.2. Một ví dụ chi phí minh họa

Giả sử trong một ngày:

```text
N = 1.000.000 requests
Co = 0,020 đơn vị chi phí / source request
Cl = 0,002 đơn vị chi phí / cache lookup
Cf = 0,001 đơn vị chi phí / cache fill
F + Bg = 5.000 đơn vị chi phí / ngày
```

Ngưỡng chi phí:

```text
h_cost* = [0,002 + 0,001 + 5.000 / 1.000.000]
          / (0,020 + 0,001)
        = (0,003 + 0,005) / 0,021
        ≈ 0,38095 = 38,10%
```

Trong ví dụ này, **ngưỡng hòa vốn chi phí khoảng 38,1%**, **khác ngưỡng hòa vốn latency 28,6%** ở phần 5. Các con số “đơn vị chi phí” là giả định để luyện tính, không phải đơn giá cloud/Redis thực tế. Với dữ liệu thật, phải dùng chi phí trong **cùng cửa sổ, cùng loại nguồn, cùng đơn vị và chi phí cố định phân bổ minh bạch**.

### 12.3. Vì sao chi phí có thể tăng khi cache mở rộng?

Một cache phân tán cần nhiều Redis shards để tăng capacity, rồi thêm replicas cho khả dụng. Tổng RAM vật lý, network replication và overhead tăng. Nếu working set thực không được dùng, tỷ lệ hit chỉ tăng chút ít, cache có thể **đắt hơn** giải pháp đọc nguồn trực tiếp dù đã giảm một phần DB QPS.

Hãy đo memory/eviction per shard, hot-key distribution và byte-weighted utilization; không tăng `maxmemory` hoặc số replica chỉ vì nhìn thấy miss rate cao.

## 13. Caffeine, Redis và Spring Cache: đo latency ở đâu?

### 13.1. Caffeine: local hit nhanh nhưng chú ý GC

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView value = products.get("P42");
```

`ProductView` và `repository` là kiểu/biến của ứng dụng. `LoadingCache.get` có thể gộp concurrent loads cho cùng key trong **cùng cache instance**. `recordStats()` giúp quan sát hit/miss/load/eviction, **không tự đo request end-to-end p99 hoặc GC overhead đầy đủ**.

Hãy đo:

- p50/p95/p99 của API, phân theo L1 hit/miss.
- Caffeine hit/miss, load success/failure, load time.
- Heap allocation, live set, GC pause, eviction.
- Chi phí xây cache key, so version và copy object.

### 13.2. Redis: RTT, decode, connection pool và shard

```redis
INFO stats
INFO memory
INFO keyspace
```

Redis có bộ đếm `keyspace_hits` và `keyspace_misses` theo server. **Chúng không trực tiếp là tỷ lệ hit của riêng endpoint**, và không có request nào hit L1 Caffeine gửi Redis lookup. Trong Redis Cluster, các shard/replica có traffic và latency khác nhau.

Ở ứng dụng, instrument toàn bộ `cacheClient.get(key)`, decode/validation và `put` sau miss. Trong Redis, kiểm tra network throughput, latency, connections, used memory, eviction, timeouts và các lần `MOVED/ASK`/topology refresh phù hợp triển khai. Không dùng `KEYS *` trên production chỉ để tính số key truy cập.

### 13.3. Spring Cache: annotation không chứng minh cache nhanh

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public ProductView getProduct(String id) {
        return repository.loadView(id);
    }
}
```

`@Cacheable` bỏ qua method body khi hit theo cache implementation; thời gian đo riêng repository sẽ **không bao gồm cache hit**. Cần đo ở API/service boundary và cache provider, không chỉ tính average của method `repository.loadView`.

Chú ý:

- `CacheManager` có thể là Caffeine local, Redis remote hoặc adapter nhiều tầng; độ trễ không giống nhau.
- Spring proxy thông thường có thể bỏ qua cache interception khi **self-invocation** cùng bean.
- `@Cacheable(sync = true)` yêu cầu provider điều phối loader nếu hỗ trợ; không mặc nhiên là distributed single-flight.
- `@CacheEvict` không bảo đảm Redis/Caffeine invalidation nguyên tử với DB commit.
- Key chứa tenant/locale/query params sai sẽ tạo hit rate “đẹp” nhưng dữ liệu sai hoặc làm cardinality bùng nổ.

### 13.4. Ví dụ instrument ở boundary (giả mã Java)

```java
// ObservedRead<T> và CacheOutcome do ứng dụng định nghĩa.
record ObservedRead<T>(T value, CacheOutcome cacheOutcome) {}

ProductView getProductObserved(String id) {
    long start = System.nanoTime();
    CacheOutcome outcome = CacheOutcome.UNKNOWN;
    try {
        ObservedRead<ProductView> result = productReader.readWithOutcome(id);
        outcome = result.cacheOutcome(); // hit_l1, hit_l2, miss, bypass...
        return result.value();
    } finally {
        long elapsed = System.nanoTime() - start;
        metrics.recordApiLatency("products", outcome,
            elapsed, TimeUnit.NANOSECONDS);
    }
}
```

Đây là **phác thảo để đặt trong class ứng dụng**, chưa có imports hoặc định nghĩa `CacheOutcome`, `productReader` và `metrics`; `readWithOutcome` phải trả wrapper `ObservedRead<ProductView>` chứa `value` và `cacheOutcome`. Trong implementation thật, dùng timer/tracing của hệ thống đo (ví dụ Micrometer), ghi outcome ở nơi đọc cache được phân loại rõ, và bảo đảm cả nhánh exception/timeout được gắn label hợp lệ.

Không dùng `System.currentTimeMillis()` để đo đoạn rất ngắn nếu đã có monotonic timer; không gắn mỗi `productId`, `userId` hay cache key làm label metric gây nổ cardinality.

## 14. Đo lường đủ để tính lại ngưỡng ở production

### 14.1. Chia theo các nhánh hit, miss, bypass và error

| Metric | Đơn vị/phạm vi | Dùng để |
| --- | --- | --- |
| `cache_lookup_total{tier,result}` | lookup/tầng | Hit/miss/error và tỷ lệ ở từng tầng |
| `api_request_duration_seconds` | histogram/request | p95/p99 đầu cuối |
| `cache_hit_request_duration_seconds` | histogram/valid hit | Ước lượng `Th`, không dùng raw RTT |
| `cache_miss_request_duration_seconds` | histogram/miss | Ước lượng `Tm` gồm load/fill |
| `api_direct_request_duration_seconds` | histogram/đối chứng | Ước lượng `T0` |
| `cache_bypass_total` | request | Không trộn bypass vào miss |
| `cache_provider_errors_total` | error/tầng | Timeout/outage |
| `origin_read_calls_total{reason,dependency}` | source call | Thực tế giảm tải hay tăng tải |
| `cache_loader_inflight`, `coalesced_waiters` | request/loader | Queue và single-flight |
| `cache_evictions_total`, `used_memory`, GC | entry/byte/time | Chi phí capacity |
| `stale_response_total` hoặc version check | request | Tính đúng đắn/độ mới |

Histogram p99 phải được đo từ **cùng một cửa sổ và cùng phân loại traffic**; phân vị đo của cache hit và miss riêng giúp chẩn đoán, nhưng không thể tự cộng lại thành p99 API.

### 14.2. Công thức kiểm tra ngưỡng qua một cửa sổ đo

Với mỗi nhóm request tương đối đồng nhất:

```text
1. Đo h = valid_hits / (valid_hits + valid_misses)
2. Đo T0 = mean latency của nhóm đối chứng direct
3. Đo Th = mean latency của nhánh valid cache hit
4. Đo Tm = mean latency của nhánh cache miss
5. Tính h* = (Tm − T0)/(Tm − Th) khi Tm > Th
6. So h thực với h* và tính E[T_cache] dự đoán
7. Đối chiếu E[T_cache] với mean latency đo trực tiếp
8. Đo p95/p99, errors, origin QPS và freshness riêng
```

Nếu số đo dự đoán lệch đáng kể với thực, kiểm tra:

- Có nhánh bypass/error bị bỏ quên không?
- Có refresh/prewarm cạnh tranh tài nguyên làm thay đổi `Th`/`Tm` không?
- Có phân loại hit/miss thiếu hoặc kết quả stale bị coi là valid hit không?
- Có workload/hot keys khác nhau giữa nhóm cache và nhóm đối chứng không?
- Có sai khác về số instance, network route, GC hoặc tải nguồn không?

### 14.3. Không dùng riêng Prometheus counter cho p99

Hit/miss là counter, có thể tính `rate()/increase()` trong cùng cửa sổ. p99 cần **histogram** hoặc hệ thống quantile phù hợp. Với histogram bucket chuẩn, ví dụ truy vấn mô hình:

```promql
sum(rate(cache_lookup_total{result="hit",cache="products"}[5m]))
/
sum(rate(cache_lookup_total{result=~"hit|miss",cache="products"}[5m]))
```

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(api_request_duration_seconds_bucket{endpoint="products"}[5m])
  )
)
```

Đây là **ví dụ theo tên metric tùy ứng dụng**, chưa phải dashboard có sẵn. Nếu tổng hit+miss bằng 0, tỷ lệ không xác định và dashboard phải xử lý; nếu có nhiều cache tiers, `cache_lookup_total` cần lọc `tier` trước khi tính để tránh trộn mẫu số. Với Prometheus native histograms hoặc framework khác, cú pháp quantile có thể khác.

## 15. Thử nghiệm A/B để xác định ngưỡng thực tế

Microbenchmark `cache.get` thường không đại diện toàn API. Nên đo **đường đi thực dưới traffic tương đương**.

### 15.1. Thiết kế thí nghiệm

1. Chọn một nhóm key/endpoint đủ đồng nhất, giữ nguyên quy tắc quyền, TTL và freshness.
2. Tạo **nhóm đối chứng không cache** và **nhóm thử có cache**; cùng phiên bản nghiệp vụ, hạ tầng nguồn và traffic profile tương đương.
3. Tránh để cache Redis dùng chung của nhóm thử vô tình làm ấm nhóm đối chứng; cần cô lập đúng mức, không làm lẫn tenant.
4. Chạy theo các pha **cold start → warm-up → steady state → peak → degraded**.
5. Đo `T0`, `Th`, `Tm`, hit rate hợp lệ, origin QPS, p95/p99, lỗi, CPU, GC, Redis memory/eviction.
6. Thay đổi có kiểm soát mức độ hot-key reuse hoặc cache admission/TTL để quan sát điểm giao giữa hai đường.
7. Đánh giá thêm version/freshness; **không** hy sinh tính đúng đắn để giảm latency.

Nếu nhóm cache làm DB nhẹ đi, nhóm đối chứng chia sẻ DB có thể hưởng lợi một phần. Điều này làm ước lượng effect bị nhiễu; ghi rõ các dependency chung và dùng canary, replay hoặc mô hình tải độc lập khi cần.

### 15.2. Tính ngưỡng bằng lưu lượng thật, không chỉ synthetic hot keys

Nếu benchmark chỉ đọc lặp `P42`, hit rate có thể gần 100% và cache trông rất tốt. Nhưng production có nhiều key chỉ được đọc một lần:

- Chia traffic thành hot keys, long-tail keys, query-result cache và negative-cache requests.
- Giữ đúng phân bố key cardinality và payload size.
- Thử thêm invalidation theo tần suất cập nhật thật.
- Cho Redis/Caffeine chạy dưới áp lực dung lượng gần production để thấy eviction.
- Đo network và source latency ở cả trạng thái bình thường và nguồn gần giới hạn.

Điểm hòa vốn cho một tập 100 hot keys không áp được cho hàng triệu query với key gần như duy nhất.

### 15.3. Không điều chỉnh TTL tùy ý để ép hit rate vượt ngưỡng

TTL dài thường tăng khả năng hit, nhưng có thể:

- Trả dữ liệu cũ vượt SLO.
- Giữ payload nhạy cảm/quyền đã thay đổi.
- Chiếm bộ nhớ và đẩy key nóng khác bị eviction.
- Làm các event invalidation bị mất trở nên nghiêm trọng hơn.

Muốn nâng hit rate, trước hết kiểm tra cache key có tái sử dụng được và phân nhóm dữ liệu hợp lý, rồi cân nhắc refresh/invalidation/version. **Freshness và correctness là ràng buộc**, không phải những chỉ số tùy chọn.

## 16. Đặt ngưỡng quyết định có biên an toàn

Một đội kỹ thuật có thể đặt **chính sách quyết định** theo nhiều chiều:

| Trạng thái quan sát | Quyết định có thể phù hợp | Điều phải xác minh |
| --- | --- | --- |
| `h < h*` rõ rệt, nguồn rẻ và đủ capacity | Bypass/bỏ cache cho nhóm đó | Không làm nguồn quá tải khi chuyển |
| `h≈h*` trong biên sai số | Thử canary, giữ cấu hình ổn định | p99, cost, độ mới quan trọng hơn chênh lệch mean nhỏ |
| `h > h*` nhưng p99 miss quá cao | Thêm single-flight, bulkhead, refresh/hard TTL phù hợp | Không che lỗi bằng stale không hợp lệ |
| Remote cache hit chậm hơn direct | Tối ưu vị trí Redis/serialization hoặc dùng L1 local có kiểm soát | GC/memory, consistency L1 |
| Cache giảm DB QPS nhưng tăng latency nhẹ | Đánh giá mục tiêu tổng: bảo vệ nguồn, khả dụng, chi phí | Có được phê duyệt trade-off không? |
| Cache lỗi gây fallback storm | Circuit breaker, deadline, giới hạn concurrency, giảm dependency | Tỷ lệ lỗi, availability của nguồn |
| Hit rate cao nhưng stale/authorization sai | Sửa correctness hoặc bypass cache endpoint nhạy cảm | Không chấp nhận “nhanh nhưng sai” |
| Cache chiếm RAM cao, nhiều key ít dùng | Admission, size/weight budget, tách nhóm | Memory per shard và hit trên working set |

Ngưỡng trong công thức là **điểm hòa vốn kỳ vọng**. Trong thực tế nên yêu cầu **biên cải thiện** đủ lớn so với sai số đo và rủi ro deployment, chẳng hạn:

```text
Giữ cache cho một nhóm nếu đồng thời:
  mean/p95/p99 latency đạt SLO của nhóm
  source QPS và concurrency nằm trong ngân sách
  error/fallback không gây mất khả dụng nghiêm trọng
  freshness/consistency đúng hợp đồng
  chi phí và memory phù hợp với lợi ích
```

Không có con số 5% hay 10% cải thiện bắt buộc cho mọi hệ thống; mỗi nhóm phải đặt từ SLO, tải và chi phí thực.

## 17. Fault injection: tìm ngưỡng khi điều kiện xấu đi

| Tình huống | Thao tác thử ở môi trường an toàn | Quan sát |
| --- | --- | --- |
| Redis network chậm | Thêm delay có giới hạn | `Th`, `Tm`, API p99 có tăng vượt direct? |
| Redis timeout | Ngắt cache có kiểm soát | Timeout budget, error branch, fallback QPS |
| Caffeine cold | Khởi động instance mới | Hit rate giảm, DB load và GC của JVM |
| TTL đồng pha | Cho hot keys hết hạn cùng lúc | Stampede, loader in-flight, origin p99 |
| Cache memory gần đầy | Giảm ngân sách hoặc tăng working set trong test | Evictions, miss rate, latency |
| Source latency giảm mạnh | Dùng nguồn local/cache nội tại nhanh hơn | Ngưỡng hòa vốn của Redis remote có tăng? |
| Source latency tăng | Giảm năng lực DB có kiểm soát | Cache có bảo vệ DB không, có burst/fallback quá tải? |
| Hot key thành long-tail | Đổi phân bố workload | h thực giảm tới dưới h* khi nào? |
| Refresh quá dày | Tăng tần suất refresh trong test | CPU, origin QPS và hit latency contention |
| Version invalidation race | Pause loader cũ, ghi nguồn mới | Không công bố dữ liệu cũ chỉ để giữ hit rate |

**Không gây lỗi trên production một cách tùy tiện.** Dùng môi trường thử nghiệm hoặc canary có kiểm soát, có phương án rollback. Đối với cache phân tán, kiểm tra riêng hot shard, replica lag, failover, Redis reconnect và thay đổi topology.

## 18. Bài thực hành: tính ngưỡng và chọn chiến lược

### 18.1. Dữ liệu đầu vào

Một service có hai nhóm:

**Nhóm A — hot product view**

```text
T0 = 20 ms, Th = 5 ms, Tm = 26 ms
Hit rate quan sát = 15% lúc cold, 75% lúc warm
```

**Nhóm B — one-hit query**

```text
T0 = 4 ms, Th = 6 ms, Tm = 11 ms
Hit rate quan sát = 95%
```

### 18.2. Yêu cầu

1. Tính `h*` cho nhóm A.
2. Tính mean latency của nhóm A khi cold và khi warm, so với direct.
3. Giải thích vì sao nhóm B chậm hơn dù hit 95%.
4. Thử thêm Caffeine L1 cho nhóm A, với tham số minh họa `h1=60%`, `h2=70%`, `T1=1ms`, `T2=6ms`, `T12m=30ms`. Tính effective hit rate và mean latency.
5. Giả sử API A cần p99 dưới 100 ms nhưng 5% request miss mất 150 ms. Chứng minh vì sao mean 9,4 ms không đủ kết luận SLO.
6. Thử Redis outage; kiểm tra origin QPS và fallback không vượt sức chứa nguồn.
7. Đối chiếu cost-break-even với latency-break-even; không suy chi phí từ hit rate đơn lẻ.
8. Đề xuất chính sách theo nhóm, có giới hạn freshness, memory và khả năng phục hồi.

### 18.3. Đáp án tham khảo

```text
Nhóm A:
  h* = (26−20)/(26−5) = 28,57%
  Cold h=15%  → E[T] = 22,85 ms > 20 ms
  Warm h=75%  → E[T] = 10,25 ms < 20 ms

Nhóm B:
  Th=6ms > T0=4ms nên dù 100% hit vẫn chậm.
  Khi h=95%: E[T] = 0,95×6 + 0,05×11 = 6,25ms.

Hai tầng của nhóm A:
  effective hit = 0,60 + 0,40×0,70 = 88%
  mean latency = 0,60×1 + 0,40×0,70×6
               + 0,40×0,30×30 = 5,88ms
```

Với nhóm A, nếu warm-up có thể được thực hiện đúng thời điểm, không làm nguồn quá tải và dữ liệu đúng version, cache có lợi ở steady-state. Với nhóm B, cân nhắc bypass Redis hoặc dùng đường đọc khác rẻ hơn. Nhưng nếu cache ở B cần thiết để giảm tải nguồn trong một điều kiện khác, hãy đo throughput/cost và SLO trước khi quyết định bỏ.

### 18.4. Checklist thực nghiệm

- [ ] Dùng đúng **valid cache hits** theo freshness/tenant/schema, không chỉ raw Redis GET hit.
- [ ] Đo `T0`, `Th`, `Tm` ở cùng workload, phân biệt cold/warm/peak.
- [ ] Tính `h*` với điều kiện áp dụng, xử lý các trường hợp không có điểm hòa vốn.
- [ ] Đo mean và p95/p99 bằng request end-to-end, không suy percentile từ mean.
- [ ] Tách bypass/cache error, negative hit, single-flight follower, refresh/prewarm.
- [ ] Đo source QPS, retries, fan-out và DB connection occupancy.
- [ ] Theo dõi memory/GC/eviction và hotspot theo shard/JVM.
- [ ] Đo chi phí hạ tầng cùng cửa sổ, gồm fixed overhead và chi phí nền.
- [ ] Chạy failover/cold-start test trong môi trường có kiểm soát.
- [ ] Không tối ưu hit rate bằng cách vi phạm TTL/freshness/consistency.

## 19. Những hiểu lầm thường gặp

**Hiểu lầm 1: “Có cache luôn nhanh hơn vì cache hit rất nhanh.”** Cache miss thêm network/lookup/put; hit quá thấp có thể làm mean latency tăng.

**Hiểu lầm 2: “Hit rate hòa vốn luôn là 80%.”** Ngưỡng phụ thuộc `T0`, `Th`, `Tm` và workload; ví dụ đã có ngưỡng 28,57%.

**Hiểu lầm 3: “Redis GET mất 1 ms thì API hit mất 1 ms.”** Phải cộng/đo key work, network, decode, proxy, validation và response path thực.

**Hiểu lầm 4: “Hit rate 95% đủ để khẳng định p99 tốt.”** 5% misses chậm có thể chi phối p99; phải đo phân bố.

**Hiểu lầm 5: “Single-flight làm miss biến thành hit.”** Follower vẫn chờ loader/source, dù số origin calls giảm.

**Hiểu lầm 6: “Cache miss luôn gọi nguồn một lần.”** Retry, fan-out, batch, circuit breaker và coalescing khiến quan hệ khác đi.

**Hiểu lầm 7: “Cache có lợi về mean thì chắc có lợi về chi phí.”** Memory, Redis replicas, network, refresh và vận hành có thể làm cost-break-even cao hơn.

**Hiểu lầm 8: “Chỉ cần một benchmark lúc cache đã ấm.”** Cold start, eviction, failover và peak có hit/latency khác xa steady-state.

**Hiểu lầm 9: “Tăng TTL đến khi h vượt h* là tối ưu.”** Dữ liệu có thể stale và làm sai nghiệp vụ, phải tuân theo freshness.

**Hiểu lầm 10: “Mọi request đều thuộc hai nhóm hit/miss.”** Bypass, error và policy rejection cần nhánh riêng.

**Hiểu lầm 11: “Cache chậm hơn lúc DB rảnh nghĩa nó luôn vô ích.”** Khi source quá tải, cache có thể ngăn queueing và tăng throughput; cần benchmark tải thật.

**Hiểu lầm 12: “Hit rate tổng cao đủ để áp cache cho mọi nhóm.”** Hot catalog có thể hưởng lợi trong khi one-hit query chậm và tốn RAM.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Với `T0=20ms`, `Th=5ms`, `Tm=26ms`, hit-rate hòa vốn của latency trung bình bằng bao nhiêu?

*Gợi ý:* `(26−20)/(26−5)=28,57%`.

**Câu 2.** Ở cùng bộ số trên, nếu hit 15%, mean latency có cache là bao nhiêu?

*Gợi ý:* `0,15×5+0,85×26=22,85ms`, chậm hơn direct 20ms.

**Câu 3.** Nếu `Th > T0` và `Tm > Th`, việc đạt hit rate 100% có làm cache nhanh hơn direct không?

*Gợi ý:* Không; khi 100% hit, mean cache là `Th`, vẫn lớn hơn `T0`.

**Câu 4.** Tại sao công thức ngưỡng hòa vốn ở phần 4 không tự tính đúng khi Redis timeout?

*Gợi ý:* Có một nhánh cache error với latency/fallback riêng; phải đo `e` và `Te` hoặc phân nhóm request.

**Câu 5.** Một cache hit mất 2ms, miss mất 150ms, tỷ lệ hit 95%. Mean latency và p99 của mô hình hai điểm này là gì?

*Gợi ý:* Mean 9,4ms; p99 là 150ms trong giả định giá trị cố định.

**Câu 6.** Vì sao không thể lấy `p99(L1) + p99(Redis) + p99(DB)` làm p99 cuối API?

*Gợi ý:* Các percentile là phân vị của những mẫu khác nhau, không cộng tuyến tính được.

**Câu 7.** Khi có 2.000 RPS và 95% cache hit, bao nhiêu request miss/giây theo mô hình đơn giản? Nếu outage khiến tất cả miss, độ khuếch đại so với bình thường là bao nhiêu?

*Gợi ý:* 100 miss/s; tối đa khoảng 2.000 lượt load/s trước coalescing, tức 20 lần.

**Câu 8.** Thêm Caffeine L1 làm Redis QPS giảm nhưng JVM GC pause tăng. Nên đo gì để biết có lợi thực sự không?

*Gợi ý:* API p95/p99, allocation/GC, L1 hit/miss, Redis QPS, origin QPS và correctness.

**Câu 9.** Vì sao nhóm one-hit search nên được xem xét riêng dù hit rate tổng của ứng dụng rất cao?

*Gợi ý:* Nó có thể có hit rate thấp và direct source rẻ; cache miss overhead làm nhóm đó chậm hơn.

**Câu 10.** Cache refresh nền gọi DB dù request vừa hit. Điều này ảnh hưởng ngưỡng latency và cost ra sao?

*Gợi ý:* Không cộng nguyên thời gian refresh vào critical path nếu async; nhưng cần tính nguồn/CPU contention và chi phí refresh.

**Câu 11.** Với `N=1.000.000`, `Co=0,020`, `Cl=0,002`, `Cf=0,001`, `F+Bg=5.000` đơn vị chi phí, tính ngưỡng hòa vốn chi phí.

*Gợi ý:* `(0,002+0,001+0,005)/(0,020+0,001)≈38,10%`.

**Câu 12.** Đang đo `T0` vào lúc DB chịu tải 20% nhưng `Tm` lúc DB chịu tải 95%. Có thể lấy hai số đó để tính một ngưỡng đáng tin không?

*Gợi ý:* Không. Điều kiện nguồn khác nhau khiến so sánh không công bằng; cần cùng workload/tải và mô hình/đối chứng phù hợp.

## Ghi nhớ

**Cache có thể làm hệ thống chậm hơn khi tỷ lệ hit quá thấp để bù chi phí lookup và write-back, hoặc khi ngay cả cache hit cũng tốn hơn đọc nguồn trực tiếp.** Trong mô hình request chỉ có hit/miss và `Tm > Th`, ngưỡng hòa vốn latency trung bình là `h*=(Tm−T0)/(Tm−Th)`, với `T0` là thời gian direct, `Th` là thời gian hit và `Tm` là thời gian miss **đầu cuối**. Ngưỡng không cố định và cần xét trường hợp không có hòa vốn trong khoảng 0–100%.

Trong **DATA_CACHING**, đừng dừng ở một công thức hoặc một hit rate. Hãy đo **p95/p99, cache error/bypass, cold miss, stampede, nguồn QPS, refresh/prewarm, Redis network, Caffeine heap/GC, Spring Cache interception, memory/eviction, độ mới và đúng đắn**. Ngưỡng **hòa vốn chi phí** có thể khác ngưỡng **latency**. Chọn giữ, giới hạn, tối ưu hoặc bỏ cache **theo từng nhóm dữ liệu và SLO**, với đối chứng đo được, biên an toàn và phương án fallback không làm nguồn quá tải. Mục tiêu cuối không phải có thật nhiều cache hits, mà là **phục vụ đúng dữ liệu, nhanh hơn hoặc rẻ hơn theo tiêu chí đã cam kết**.
