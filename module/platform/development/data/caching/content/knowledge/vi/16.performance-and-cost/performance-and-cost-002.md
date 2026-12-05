# Ước lượng độ trễ trung bình từ chi phí trúng và trượt cache

## Mục tiêu học tập

Trong chương **Hiệu năng và chi phí** của module **DATA_CACHING**, bài học này hướng dẫn cách trả lời một câu hỏi cốt lõi khi thiết kế cache: **với tỷ lệ trúng cache hiện tại, hệ thống thực sự tiết kiệm được bao nhiêu thời gian phản hồi?** Để trả lời đúng, cần quan sát cả **những request trúng cache (hit)**, **những request trượt cache (miss)**, các tầng **Caffeine L1 – Redis L2 – nguồn dữ liệu**, và những khoản chi phí phát sinh khi kiểm tra, tải hoặc làm mới cache.

Sau bài học, bạn có thể:

- Xây mô hình **kỳ vọng độ trễ trung bình** từ tỷ lệ hit/miss và chi phí end-to-end của từng đường đi.
- Phân biệt **chi phí hit**, **chi phí miss**, **miss penalty**, **lookup overhead**, **origin latency** và **chi phí ghi lại cache**.
- Tính độ trễ trung bình của **cache một tầng**, **cache nhiều tầng** và các trường hợp **bypass, lỗi, fallback, refresh nền** bằng phép trung bình có trọng số.
- Giải thích vì sao **tỷ lệ hit cao** không bảo đảm p95/p99 tốt, nguồn dữ liệu giảm tải hoặc dữ liệu được trả đúng.
- Tính mức hit rate tối thiểu để có lợi về **độ trễ trung bình**, và định lượng lợi ích khi cải thiện hit rate hoặc giảm miss penalty.
- Đo bằng **Caffeine**, **Redis**, **Spring Cache**, ứng dụng Java/Micrometer và PromQL mà không nhầm lẫn đơn vị quan sát.
- Đối chiếu latency với **origin QPS, CPU, network, bộ nhớ, TTL, eviction, invalidation và freshness** trước khi tối ưu.
- Thiết kế thử nghiệm thực tế, ma trận kiểm thử và bài tập tính toán để ra quyết định từ số liệu.

## 1. Trúng cache nhanh hơn nhưng không phải miễn phí

Một request đọc thông tin `SKU-123` có hai đường đi đơn giản:

```text
                  +-- HIT  --> đọc cached value --> trả response
API --> cache GET |
                  +-- MISS --> đọc database --> ghi cache --> trả response
```

```mermaid
flowchart TD
    A[Logical lookup] --> B[Kiểm tra cache]
    B -->|HIT| C[Đọc, giải mã value]
    C --> D[Trả kết quả]
    B -->|MISS| E[Gọi nguồn dữ liệu]
    E --> F[Đọc, xây DTO]
    F --> G[Ghi hoặc không ghi cache theo chính sách]
    G --> D
```

Ngay cả khi hit, ứng dụng vẫn có thể phải trả chi phí:

- Tính và chuẩn hóa cache key; xác định tenant, locale, quyền truy cập.
- Tra Caffeine trong bộ nhớ hoặc gọi Redis qua network.
- Deserialize payload, kiểm tra version, TTL logic, quyền hoặc generation.
- Sao chép/chuyển đổi dữ liệu thành response, có thể gồm nén và serialize JSON.
- Chờ thread/connection pool hoặc lock nếu hệ thống có contention.

Khi miss, thường **vẫn phải trả chi phí kiểm tra cache trước khi xuống nguồn**; ngoài ra còn chi phí đọc database/search/API, tính toán kết quả và có thể ghi lại cache.

**Điểm đầu tiên cần ghi nhớ:** khi đặt tên `tHit` và `tMiss` trong công thức, phải nói rõ chúng là **độ trễ toàn đường đi của logical lookup**, không chỉ thời gian riêng của Redis GET hoặc database SELECT.

## 2. Định nghĩa đơn vị đo và các biến

Giả sử một lớp cache một tầng có hai kết quả loại trừ nhau:

- `HIT`: value đủ điều kiện được đọc từ cache.
- `MISS`: không có value hợp lệ, hệ thống phải đi đường tải từ nguồn.

Đặt:

| Ký hiệu | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `N` | lượt | Số **logical lookups** trong khoảng đo, cùng phạm vi và loại workload |
| `H` | lượt | Số lookup trúng cache hợp lệ |
| `M` | lượt | Số lookup trượt cache |
| `h` | tỷ lệ từ 0 đến 1 | Hit rate, `h = H/N` |
| `m` | tỷ lệ từ 0 đến 1 | Miss rate, `m = M/N = 1-h` |
| `tH` | ms/lookup | Độ trễ trung bình **end-to-end** của những lookup thuộc nhánh HIT |
| `tM` | ms/lookup | Độ trễ trung bình **end-to-end** của những lookup thuộc nhánh MISS |
| `Tavg` | ms/lookup | Độ trễ trung bình của toàn bộ lookup thuộc cùng population |

Khi không có lỗi, bypass hoặc nhánh riêng:

```text
N = H + M
h = H / N
m = M / N = 1 - h
```

**Logical lookup** là một lần ứng dụng cần lấy một kết quả theo cache key. Một HTTP request có thể chứa nhiều logical lookup; không mặc định một request bằng một thao tác cache. Nếu mục tiêu đo **API latency**, phải đo riêng request end-to-end, nhất là khi các cache lookup chạy song song hoặc có nhiều lời gọi khác.

### 2.1. Phân biệt thời gian và xác suất

`h` là tỷ lệ **không có đơn vị**, ví dụ `0,80`, không phải `80`. `tH` và `tM` phải cùng đơn vị (ms), cùng ranh giới đo và cùng phân bố workload. Nếu dùng giây ở một nhánh và mili giây ở nhánh khác, phép tính sẽ sai.

Khi báo 80%, trong công thức phải thay bằng `0,80`.

### 2.2. Điều kiện không đủ dữ liệu

- Nếu `N=0`, hit rate không xác định: hiển thị **N/A**, không tự gán 0%.
- Nếu `H=0`, `tH` không có mẫu; nhưng có thể tính trung bình từ nhánh MISS có dữ liệu.
- Nếu `M=0`, `tM` không có mẫu; không suy diễn miss latency bằng 0 ms.
- Khi samples quá ít hoặc tỷ lệ thay đổi mạnh theo thời gian, cần ghi độ tin cậy của ước lượng, không chỉ một con số.

## 3. Công thức cơ bản: trung bình có trọng số

Với hai nhánh HIT và MISS loại trừ nhau, kỳ vọng độ trễ:

```text
Tavg = h × tH + (1 - h) × tM
```

Đây là **định luật kỳ vọng toàn phần** cho một phép phân hoạch kết quả của lookup. Công thức không yêu cầu hit latency và miss latency phải là hằng số; `tH` và `tM` có thể là **trung bình quan sát** của mỗi nhóm trong cùng khoảng thời gian.

Có thể viết trực tiếp từ số lượt:

```text
Tavg = (H × tH + M × tM) / (H + M)
```

Hai cách giống nhau khi `h = H/(H+M)`.

### 3.1. Ví dụ với 80% hit

Giả sử:

```text
N = 10.000 logical lookups
H = 8.000  -> h = 0,8
M = 2.000  -> m = 0,2

tH = 2 ms  (toàn đường hit)
tM = 80 ms (toàn đường miss, kể cả cache lookup và nguồn)
```

Khi đó:

```text
Tavg = 0,8 × 2 + 0,2 × 80
     = 1,6 + 16
     = 17,6 ms/lookup
```

**Dù 80% lookup chỉ tốn 2 ms, trung bình toàn hệ thống vẫn là 17,6 ms**, vì 20% nhánh miss đắt hơn rất nhiều.

Tổng thời gian phục vụ theo mô hình (tổng **thời lượng từng lookup**, không phải wall-clock elapsed time khi chạy song song):

```text
H × tH = 8.000 × 2  = 16.000 ms
M × tM = 2.000 × 80 = 160.000 ms
Tổng = 176.000 ms
Trung bình = 176.000 / 10.000 = 17,6 ms
```

### 3.2. Bảng tác động khi thay đổi hit rate

Giữ `tH=2 ms` và `tM=80 ms` không đổi chỉ để thấy độ nhạy:

| Hit rate `h` | Miss rate `1-h` | Độ trễ trung bình |
| ---: | ---: | ---: |
| 0% | 100% | 80,0 ms |
| 20% | 80% | 64,4 ms |
| 50% | 50% | 41,0 ms |
| 80% | 20% | 17,6 ms |
| 90% | 10% | 9,8 ms |
| 95% | 5% | 5,9 ms |
| 99% | 1% | 2,78 ms |
| 100% | 0% | 2,0 ms |

**Lưu ý thực tế:** tăng hit rate có thể làm thay đổi `tH` và `tM` vì CPU, contention, mạng, garbage collection, Redis QPS và tải nguồn thay đổi. Bảng trên là **thí nghiệm giả định giữ chi phí mỗi nhánh cố định**, không phải dự báo production khi thay cache capacity/TTL.

## 4. Miss penalty: chi phí của việc trượt cache

Đặt:

```text
P = tM - tH
```

Nếu `tM > tH` thì `P` là **miss penalty**: phần thời gian tăng thêm trung bình khi một lookup đi nhánh MISS thay vì HIT.

Biến đổi công thức:

```text
Tavg = tH + (1 - h) × (tM - tH)
     = tH + m × P
```

Với ví dụ `tH=2 ms` và `tM=80 ms`:

```text
P = 80 - 2 = 78 ms
Tavg = 2 + 0,2 × 78 = 17,6 ms
```

Biểu thức này giúp hình dung **độ trễ nền** của nhánh hit cộng với **chi phí phạt vì miss**.

### 4.1. Độ nhạy với hit rate

Nếu `tH` và `tM` cố định:

```text
Thay đổi Tavg khi h tăng thêm Δh
= Δh × (tH - tM)
= -Δh × P
```

Ví dụ tăng hit rate từ 80% lên 81%, tức `Δh=0,01`:

```text
ΔTavg = -0,01 × 78 = -0,78 ms
```

Trên cùng workload và giả định chi phí không đổi, cải thiện **1 điểm phần trăm** hit rate làm giảm trung bình khoảng **0,78 ms**.

**Đừng nhầm:** tăng từ 80% lên 81% là **1 điểm phần trăm**, không phải tăng 1% tương đối so với 80%. Khi tính cần dùng `Δh=0,01`.

### 4.2. Hai hướng tối ưu

Từ:

```text
Tavg = h × tH + (1 - h) × tM
```

ta có thể cải thiện theo ba trục:

1. **Tăng `h`:** tối ưu key, admission, capacity, TTL, working set, nhưng vẫn tôn trọng freshness.
2. **Giảm `tH`:** giảm serialize/deserialize, network, lock contention, object allocation, kiểm tra metadata không cần thiết.
3. **Giảm `tM`:** tối ưu query nguồn, batching, giảm round-trip, single-flight, kết nối, pool, tránh refresh/ghi cache quá đắt.

Nếu miss penalty rất lớn, cải thiện hit rate có thể mang lại lợi ích đáng kể. Nếu `tM≈tH`, cố tăng hit rate có thể **ít ảnh hưởng đến latency**, dù vẫn có thể giảm chi phí nguồn.

## 5. Không cộng trùng chi phí của đường miss

Một lỗi mô hình phổ biến:

```text
tM = lookup cache + origin latency + ghi cache + xử lý response
```

Nếu đo `tM` bằng cách bọc **toàn bộ hàm cache-aside** cho những lookup miss, nó **đã bao gồm** các phần trên. Không cộng thêm `tCacheLookup` lần thứ hai.

Nếu thay vì đo toàn đường, bạn chỉ có các thành phần, có thể ước lượng:

```text
tH ≈ tLookup + tDeserialize + tValidate + tBuildResponse

tM ≈ tLookupMiss
   + tOrigin
   + tTransform
   + tWriteCache
   + tBuildResponse
```

Giá trị thực tế của từng thành phần có thể phụ thuộc vào:

- Cache hit từ bộ nhớ hay Redis network.
- Có thực hiện phân quyền, generation lookup, checksum, version validation không.
- Nguồn dùng connection pool nào; có phải chờ permit/semaphore không.
- Có query DB nhiều lần hoặc gọi thêm search/API không.
- Ghi cache có nằm trên critical path, bất đồng bộ hay thất bại và bỏ qua.
- Kích thước value, nén, serialize, timeout, retry.

**Nên ưu tiên đo end-to-end theo nhánh**, rồi dùng breakdown để giải thích, thay vì cộng các giá trị trung bình không cùng thời điểm hay không cùng population.

### 5.1. Khi ghi cache nằm ngoài critical path

Nếu response trả ngay sau khi đọc nguồn, còn ghi L2 được gửi tới background worker, thì `tM` của request **không bao gồm thời gian hoàn tất ghi L2** (trừ overhead đẩy task). Nhưng hệ thống vẫn trả chi phí CPU/network/Redis trong nền, có thể ảnh hưởng request sau và tính đúng đắn.

Nếu muốn phân tích **tổng chi phí tài nguyên**, phải tính phần background riêng, tránh nhầm nó với latency trực tiếp của request.

### 5.2. Chi phí validation cũng là chi phí hit

Một hệ thống yêu cầu mỗi hit phải kiểm tra version ở Redis có thể có:

```text
Caffeine L1 GET       ≈ 0,1 ms
Redis generation GET  ≈ 1,5 ms
Deserialize/validate  ≈ 0,4 ms
Tổng hit path         ≈ 2,0 ms
```

Các con số chỉ là minh họa. Khi có thêm Redis lookup, L1 hit về mặt *giá trị* không còn là “không network” nữa. Cần đo đúng đường đi và SLA, đồng thời cân bằng độ mới với chi phí kiểm chứng.

## 6. So sánh với trường hợp không dùng cache

Để quyết định cache có mang lại lợi ích độ trễ, cần một **baseline** có cùng workload, chẳng hạn gọi trực tiếp nguồn với trung bình `t0`.

```text
Không cache:   t0
Có cache:      Tavg = h × tH + (1-h) × tM
```

Cache giúp giảm độ trễ trung bình nếu:

```text
h × tH + (1-h) × tM < t0
```

Giả sử `tH < t0 < tM`, suy ra ngưỡng hit rate:

```text
h > (tM - t0) / (tM - tH)
```

### 6.1. Ví dụ ngưỡng hòa vốn

Một API không dùng cache có trung bình **60 ms**. Sau khi thêm Redis:

- Nhánh HIT: `tH = 5 ms`.
- Nhánh MISS: `tM = 90 ms`, do thêm Redis miss lookup và ghi cache.
- Baseline không cache: `t0 = 60 ms`.

Hit rate tối thiểu để **trung bình có cache thấp hơn baseline**:

```text
h > (90 - 60) / (90 - 5)
  > 30 / 85
  > 0,35294...

=> Cần hơn khoảng 35,3% hit rate.
```

Nếu hit rate chỉ 20%:

```text
Tavg = 0,2 × 5 + 0,8 × 90 = 73 ms
```

Cache **làm tăng** trung bình so với 60 ms baseline. Nếu hit rate là 80%:

```text
Tavg = 0,8 × 5 + 0,2 × 90 = 22 ms
```

Cache có lợi rõ rệt về trung bình trong mô hình này.

### 6.2. Khi công thức hòa vốn không áp dụng trực tiếp

- Nếu `tM=tH`, mẫu số bằng không: hit rate không làm thay đổi latency trong mô hình hai nhánh.
- Nếu `tH≥t0` và `tM≥t0`, cache khó thắng baseline về **trung bình độ trễ** theo các nhánh đã đo.
- Nếu `tM<t0`, nhánh miss cũng có thể nhanh hơn baseline do thay đổi kiến trúc hoặc nguồn; cần kiểm tra đang so sánh những hệ thống thực sự tương đương.
- Baseline và cache có thể khác tải lên nguồn, từ đó làm `t0` và `tM` đổi; phép ngưỡng hòa vốn là **ước tính**, không phải định luật hiệu năng bất biến.
- Hệ thống cache có thể vẫn có lợi về **origin CPU, IO, quota hoặc chi phí tiền** ngay cả khi không giảm nhiều latency.

Cần đo A/B hoặc so sánh có kiểm soát thay vì dùng một số latency lấy từ môi trường khác làm baseline.

## 7. Mở rộng lên Caffeine L1 và Redis L2

Xét đường đọc tuần tự:

```text
API -> Caffeine L1 -> Redis L2 -> database
            HIT          HIT        SOURCE
```

Đặt:

- `h1`: tỷ lệ hit L1 trên tổng lookup vào L1.
- `h2`: tỷ lệ hit **có điều kiện của L2**, chỉ trên những lookup mà L1 miss.
- `t1`: thời gian end-to-end **của lookup được phục vụ từ L1**.
- `t2`: thời gian end-to-end **của lookup L1 miss nhưng L2 hit**.
- `tO`: thời gian end-to-end **của lookup miss cả hai tầng rồi phục vụ từ origin**.

Như vậy, ba nhánh có trọng số:

```text
P(L1 path)     = h1
P(L2 path)     = (1-h1) × h2
P(origin path) = (1-h1) × (1-h2)
```

Và:

```text
Tavg = h1 × t1
     + (1-h1) × h2 × t2
     + (1-h1) × (1-h2) × tO
```

**Quan trọng:** `t2` đã gồm thời gian tra L1 miss và L2 hit; `tO` đã gồm L1 miss, L2 miss và đường nguồn. Không cộng thêm L1 lookup vào `t2/tO` lần nữa.

### 7.1. Ví dụ hai tầng bằng số lượt thực

Trong 100.000 logical lookups:

```text
L1 hit:          70.000 lookup
L1 miss:         30.000 lookup
L2 hit:          24.000 lookup trong 30.000 L1 miss
L2 miss:          6.000 lookup -> origin
```

Ta có:

```text
h1 = 70.000 / 100.000 = 70%
h2 = 24.000 /  30.000 = 80%  (conditional)
L2 absolute share = 24%
Origin-path share = 6%
```

Giả định thời gian toàn đường trung bình của từng nhánh:

| Nhánh | Tỷ trọng trên tổng lookup | Latency trung bình toàn đường |
| --- | ---: | ---: |
| Caffeine L1 HIT | 70% | 1 ms |
| L1 MISS → Redis L2 HIT | 24% | 9 ms |
| L1 MISS → L2 MISS → origin | 6% | 95 ms |

Khi đó:

```text
Tavg = 0,70 × 1
     + 0,24 × 9
     + 0,06 × 95
     = 0,70 + 2,16 + 5,70
     = 8,56 ms
```

Nếu Redis conditional hit 80% bị cộng thẳng với L1 hit 70% thì tổng tỷ lệ lên 150%, rõ ràng vô lý. Đầu tiên phải đổi L2 sang **24% absolute served share**.

### 7.2. Tách hit rate tổng thể và chi phí từng tầng

Trong ví dụ trên:

```text
Overall cache hit rate = 70% + 24% = 94%
Origin-path fraction   = 6%
```

Nếu tối ưu làm L1 tăng hit từ 70% lên 85% nhưng L2 conditional hit giảm từ 80% xuống 60%:

```text
L1 absolute share     = 85%
L2 absolute share     = 15% × 60% = 9%
Origin-path fraction  = 15% × 40% = 6%
Overall hit rate      = 94%
```

Tính trung bình với cùng `t1=1, t2=9, tO=95 ms`:

```text
Trước: 0,70 × 1 + 0,24 × 9 + 0,06 × 95 = 8,56 ms
Sau:   0,85 × 1 + 0,09 × 9 + 0,06 × 95 = 7,36 ms
```

**Overall hit rate không đổi** nhưng trung bình giảm **1,20 ms** vì nhiều lookup được phục vụ từ tầng nhanh hơn. Do đó chỉ nhìn overall hit rate không đủ để đánh giá giá trị của L1.

### 7.3. Công thức dạng chi phí tăng thêm

Khi đo **chi phí từng bước**, có thể phác thảo:

```text
Tavg ≈ tL1
     + (1-h1) × tL2
     + (1-h1) × (1-h2) × tOrigin
     + expected cache-population/validation overhead
```

Trong đó `tL1` là chi phí kiểm tra L1 cho mọi lookup, `tL2` là chi phí kiểm tra L2 khi đã L1 miss, `tOrigin` là phần chi phí nguồn **sau khi hai tầng miss**. Các thành phần cần đại diện cho cùng workload và không chứa lẫn nhau.

Đây là **mô hình xấp xỉ**: thời gian lookup có thể khác giữa hit/miss, nguồn chịu queueing, và các bước có thể overlap. Khi có dữ liệu thật, mô hình **theo ba nhánh end-to-end** thường đáng tin hơn.

## 8. Các nhánh lỗi, bypass và fallback

Trong thực tế, không phải mọi lookup đều thuộc HIT/MISS sạch. Có thể xảy ra:

- L1 hit nhưng value stale vượt hard TTL → không được phục vụ như hit hợp lệ.
- Redis L2 timeout/error → fallback tới origin.
- Cache bị bypass theo quyền hoặc yêu cầu nhất quán mạnh.
- Origin lỗi → trả stale fallback được phép hoặc response 503.
- Negative cache hit → trả NOT_FOUND đã được xác nhận.
- Request chờ single-flight leader đang nạp → không phải hit L1/L2 mới.

Khi đó dùng công thức tổng quát:

```text
Tavg = Σ [P(path_i) × E(T | path_i)]
```

với các `path_i` **không giao nhau và phủ toàn bộ population** bạn đang đo.

Ví dụ hệ thống có bốn nhánh:

| Nhánh | Tỷ lệ | Mean path latency |
| --- | ---: | ---: |
| L1 hit hợp lệ | 60% | 1 ms |
| L2 hit hợp lệ | 25% | 9 ms |
| Origin success | 10% | 90 ms |
| Redis lỗi → fallback origin | 5% | 150 ms |

```text
Tavg = 0,60 × 1 + 0,25 × 9 + 0,10 × 90 + 0,05 × 150
     = 0,60 + 2,25 + 9 + 7,50
     = 19,35 ms
```

Tỷ lệ cache hit hợp lệ tổng thể trên toàn population là `60%+25%=85%`, nhưng đường Redis lỗi có chi phí cao. Nếu gộp 5% lỗi Redis vào “L2 miss bình thường”, dashboard vừa **đánh lừa về độ tin cậy của Redis**, vừa có thể dùng sai `tO` và dự đoán latency thấp hơn thực tế.

### 8.1. Bypass phải có mẫu số riêng

Một request cập nhật quyền có thể chủ động bỏ qua cache để lấy nguồn. Nếu mục tiêu là **hit rate của read path đủ điều kiện cache**, nên loại bypass khỏi mẫu số và báo tỷ lệ bypass riêng.

Nếu mục tiêu là **tổng latency của mọi logical read API**, cần đưa bypass thành một nhánh riêng trong `Σ p_i t_i`. Không lấy h của population A và t của population B rồi ghép.

### 8.2. Tính latency lỗi như thế nào?

Có hai đại lượng có ý nghĩa khác nhau:

1. **Latency của tất cả lookup, kể cả thất bại**, để hiểu thời gian client phải chờ.
2. **Latency của lookup thành công**, để đo chất lượng đường phục vụ kết quả.

Một lỗi 503 trả rất nhanh có thể làm trung bình “all requests” giảm, nhưng **không phải cải thiện hiệu năng dịch vụ**. Phải báo tỷ lệ thành công/thất bại bên cạnh mean và p95/p99.

## 9. Vì sao thời gian trung bình không mô tả được p95/p99?

Giả sử 95% lookup hoàn tất trong 1 ms và 5% phải gọi database mất 300 ms:

```text
Tavg ≈ 0,95 × 1 + 0,05 × 300
     = 0,95 + 15
     = 15,95 ms
```

Trung bình khoảng 16 ms nghe có vẻ tốt; nhưng **5% request còn lại** vẫn phải chờ 300 ms. Tùy cách định nghĩa percentile và phân bố, p99 của toàn tuyến có thể nằm trong nhóm miss rất chậm.

### 9.1. Không cộng percentile theo trọng số

Không dùng:

```text
p99_overall
    = h × p99_hit + (1-h) × p99_miss   # SAI
```

Giá trị này không đúng vì percentile của **phân bố hỗn hợp** không bằng trung bình trọng số percentile của từng nhánh. Công thức kỳ vọng có trọng số chỉ áp dụng trực tiếp cho **mean**.

Cần đo histogram/quan sát end-to-end của **toàn bộ logical lookup hoặc request API** rồi tính p95/p99 theo population đó.

### 9.2. Vì sao p99 có thể xấu dù hit rate tăng?

- Miss ít đi nhưng trở thành những request phức tạp/giá trị lớn, có chi phí cao hơn.
- Redis L2 gặp network tail latency.
- Caffeine L1 nạp lại sau GC pause hoặc lock contention.
- Một hot key hết TTL khiến nhiều request chờ một loader duy nhất.
- TTL/invalidation tạo burst; origin bị hàng đợi kéo dài.
- L2 timeout khiến fallback chờ cả Redis và database.

Theo dõi **hit rate + branch-specific mean + end-to-end p95/p99 + error rate + origin QPS**, không suy p99 từ công thức mean.

## 10. Single-flight và cache stampede làm mô hình thay đổi

Nếu 1.000 lookup cùng miss một hot key trong 100 ms, một single-flight leader có thể thực hiện **một** origin call và 999 waiter cùng chờ kết quả.

Có thể có:

```text
Logical lookups:          1.000
Cache misses theo lookup: 1.000
Origin RPC thực sự:           1
```

Tỷ lệ cache hit ở giai đoạn đó có thể là **0%** theo định nghĩa phục vụ trực tiếp từ cache, nhưng single-flight vẫn tiết kiệm **999 origin RPC**. Ngược lại, nhiều waiter có thể cùng chịu latency cao của leader.

Vì vậy cần đo riêng:

- `cache_lookup_total`: lượt tra cache logic.
- `singleflight_joined_total`: lookup chờ loader đang chạy.
- `origin_rpc_attempts_total`: lượt gọi nguồn thật sự.
- `loader_duration` và `waiter_duration`: độ trễ của leader và waiter.
- `source_concurrent_calls`: mức đồng thời tới nguồn.

**Không dùng** `misses × average origin latency` để ước lượng tổng RPC cost khi có single-flight. Số miss logic có thể lớn hơn nhiều số origin calls.

### 10.1. Rate và concurrency limiting có làm trung bình giảm không?

Limiter có thể **làm tăng thời gian chờ** của một số lookup, vì request phải chờ permit; nhưng nó có thể **giảm overload**, làm origin latency và timeout giảm khi tải được giữ trong giới hạn.

Do đó khi mô hình hóa:

```text
tM = tCacheMissLookup
   + tAdmissionWait
   + tOriginResponse
   + tWriteAndBuildResponse
```

và phải đo lại `tM` khi thay đổi số permit/token, không giữ nguyên một con số từ trước khi có limiter.

### 10.2. Background refresh có lợi gián tiếp

Refresh nền có thể làm tỷ lệ cache hit trên đường người dùng tăng, giảm miss latency của request. Nhưng nó cũng tiêu nguồn và cache capacity; nếu quá nhiều refresh, origin QPS tăng dù request hit cao.

Báo **user-visible lookup latency** và **background work cost** riêng; tổng chi phí nguồn cần tính cả hai.

## 11. TTL, eviction và invalidation tác động tới phép tính

Mỗi thay đổi chính sách cache có thể làm `h`, `tH` và `tM` cùng đổi:

| Thay đổi | Tác động khả dĩ lên tỷ lệ hit | Tác động khác cần đo |
| --- | --- | --- |
| Tăng Caffeine L1 capacity | L1 hit có thể tăng nếu working set vừa hơn | Heap/RSS/GC tăng, eviction giảm, Redis QPS thay đổi |
| Tăng L2 Redis capacity | L2 conditional hit có thể tăng | Chi phí RAM và network, Redis eviction |
| Kéo dài TTL | Hit rate có thể tăng | Dữ liệu stale lâu hơn; phải tôn trọng freshness SLA |
| TTL jitter | Giảm đồng bộ hết hạn giữa nhiều key | Có thể dời thời điểm miss, không làm miss biến mất |
| Chủ động invalidation | Hit rate tạm giảm | Giảm nguy cơ trả dữ liệu sai, có thể gây origin burst |
| Dùng generation/versioned keys | Key cũ không còn được dùng | Cache lạnh theo thế hệ, old-key bytes tăng nếu không dọn |
| Caching null/NOT_FOUND hợp lệ | Giảm repeated query không tồn tại | Cần TTL ngắn và invalidation sau CREATE |
| Prefetch/refresh-ahead | Giảm user-visible miss | Thêm origin calls nền, memory và write cost |
| Compression payload | Giảm network bytes | Thêm CPU nén/giải nén, có thể tăng tH |

### 11.1. Freshness là ràng buộc, không phải biến tùy tiện

Tăng TTL từ 30 giây lên 30 phút có thể nâng hit rate từ 75% lên 99%, nhưng nếu giá, quyền hoặc tồn kho yêu cầu mới trong 30 giây, cấu hình đó **không hợp lệ**. Một mô hình latency tốt phải tối ưu **trong tập cấu hình đáp ứng correctness/freshness**, không tối ưu hit rate bằng cách bỏ qua hợp đồng nghiệp vụ.

### 11.2. Invalidation có thể làm trung bình xấu trong ngắn hạn nhưng đúng hơn

Sau một sự kiện thay đổi nhóm sản phẩm, L1/L2 bị vô hiệu hóa, nhiều lookup chuyển từ hit sang miss. `Tavg` tăng tạm thời là cái giá có thể cần để tránh trả dữ liệu cũ. Cần đánh giá theo cửa sổ vừa đủ, so thời gian phục hồi cache và số vi phạm stale, không chỉ kết luận “invalidation làm hệ thống chậm nên bỏ đi”.

## 12. Đo đúng chi phí hit/miss với Java và Micrometer

Ví dụ dưới đây minh họa cách đo **end-to-end latency của từng logical lookup** được phân loại theo nhánh phục vụ. Giả định có `Cache<String, Product>` là Caffeine L1, `RedisProductStore` làm L2 và `ProductRepository` là nguồn. Các kiểu này (trừ `Cache` và `MeterRegistry`) là abstraction nghiệp vụ, chưa có sẵn trong thư viện.

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class MeasuredProductReader {
    private final Cache<String, Product> l1;
    private final RedisProductStore l2;
    private final ProductRepository origin;
    private final MeterRegistry registry;

    public MeasuredProductReader(Cache<String, Product> l1,
                                 RedisProductStore l2,
                                 ProductRepository origin,
                                 MeterRegistry registry) {
        this.l1 = l1;
        this.l2 = l2;
        this.origin = origin;
        this.registry = registry;
    }

    public Product load(String key) {
        long startNanos = System.nanoTime();
        String servedBy = "failure";

        try {
            Product p = l1.getIfPresent(key);
            if (p != null) {
                servedBy = "l1";
                return p;
            }

            p = l2.read(key);  // nếu lỗi: ghi nhãn failure hoặc fallback rõ
            if (p != null) {
                l1.put(key, p);
                servedBy = "l2";
                return p;
            }

            registry.counter("cache.origin.rpc",
                    "source", "product_db").increment();

            p = origin.find(key); // có thể trả null = NOT_FOUND hợp lệ
            if (p != null) {
                l2.write(key, p);
                l1.put(key, p);
            }

            servedBy = "origin";
            return p;
        } finally {
            long elapsedNanos = System.nanoTime() - startNanos;
            Timer.builder("cache.logical.lookup.duration")
                    .tag("cache", "product")
                    .tag("served_by", servedBy)
                    .register(registry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }
}
```

### 12.1. Những giả định của ví dụ

- Mỗi lần gọi `load(key)` đại diện **một logical lookup**; nếu API gọi nó nhiều lần, các lần được tính độc lập.
- `servedBy` chỉ được đặt sau khi nhánh tương ứng thành công theo code; nếu `l2.write` throw, method có thể ghi `served_by="failure"` dù origin đã trả dữ liệu. Đây là hành vi code giản lược; production có thể xử lý write best-effort để response vẫn thành công.
- Khi `origin.find` trả null thật sự là NOT_FOUND, vẫn ghi `served_by="origin"`; cần thêm `result_type` để tách outcome.
- Lỗi Redis chưa có fallback trong code; nếu bổ sung fallback, hãy đặt nhãn `redis_error_origin_fallback` riêng.
- Không dùng raw key làm metric tag: cardinality rất lớn và có nguy cơ chứa thông tin nhạy cảm.
- Chưa có `sourceVersion`, invalidation, timeout, single-flight và policy freshness; đây là ví dụ **instrumentation**, không phải mẫu production đầy đủ.
- `Timer` được ghi một lần ở `finally` cho cả thành công/thất bại, do đó biểu thức trung bình “mọi lookup” sẽ gồm lỗi. Cần tách nhãn `outcome` nếu muốn mean của chỉ request thành công.
- `cache.origin.rpc` là ví dụ tên đo trong Micrometer; khi xuất qua registry Prometheus, tên/suffix thường được chuẩn hóa theo quy ước như `cache_origin_rpc_total`. Cần kiểm tra **endpoint metrics thực** trước khi sao chép PromQL.

### 12.2. Thu thập hit rate riêng

Có thể dùng `recordStats()` của Caffeine:

```java
import com.github.benmanes.caffeine.cache.Caffeine;

var l1 = Caffeine.newBuilder()
        .maximumSize(10_000)
        .recordStats()
        .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double hitRate = stats.hitRate();
```

Các số này phản ánh **những lookup mà cache object Caffeine quan sát được**, không tự tương đương tỷ lệ HTTP request. Cần kiểm tra:

- Có request nào bỏ qua L1 không?
- Có refresh/prewarm tạo lookup nền không?
- Một API gọi nhiều key hay một key?
- Có nhiều cache object/pod đang ghi stats khác nhau không?
- Các thao tác được chọn có ghi stats theo semantics kỳ vọng không?

Để tính ba nhánh L1/L2/origin cho toàn tuyến, nên instrument tầng orchestration hoặc các adapter đọc cache theo **một logical lookup ID**; chỉ dùng Caffeine stats hoặc Redis INFO đơn lẻ không đủ mô tả toàn bộ tuyến.

## 13. Redis và Spring Cache: đo latency đúng phạm vi

### 13.1. Redis INFO không phải latency của riêng nhánh L2

Redis có các thống kê như `keyspace_hits`, `keyspace_misses`, `evicted_keys`, `used_memory` và chỉ số vận hành khác. Chúng giúp hiểu hoạt động server, nhưng:

- Có thể gộp nhiều dịch vụ/tenant hoặc nhiều loại lệnh Redis.
- Một logical lookup có thể thực hiện nhiều lệnh Redis (đọc payload, generation, metadata).
- `keyspace_hits` không mô tả **end-to-end L1 miss → L2 hit path**.
- Không tự bao gồm thời gian deserialize trong ứng dụng, network client hay thời gian chờ pool theo cùng ranh giới.

Muốn đo `t2` (đường L2 hit), cần Timer quanh **toàn bộ logical lookup** được phân loại `served_by="l2"`, không thay bằng latency nội bộ Redis server.

### 13.2. Spring Cache annotation không chứng minh tuyến nhiều tầng

```java
@Cacheable(cacheNames = "product-detail",
           key = "#tenantId + ':' + #sku")
public ProductDetail find(String tenantId, String sku) {
    return repository.find(tenantId, sku);
}
```

`@Cacheable` chỉ khai báo lookup/ghi cache theo cấu hình `CacheManager`. Nó **không tự đảm bảo** có Caffeine L1 rồi Redis L2 theo thứ tự. Cần xem kiến trúc triển khai thực:

- Một `CaffeineCacheManager` có thể chỉ là cache local.
- Một `RedisCacheManager` có thể chỉ là Redis cache.
- Bộ điều phối nhiều tầng cần code hoặc adapter phù hợp và đo ở từng điểm.
- Trong cơ chế proxy Spring thường gặp, self-invocation `this.find(...)` có thể bỏ qua cache interceptor.
- `@Cacheable(sync = true)` có thể giúp gộp loader theo phạm vi provider, nhưng **không phải** distributed single-flight mặc định.

Không đặt tên nhánh `l2` chỉ vì tên CacheManager có Redis; phải dựa vào đường đi thực sự.

### 13.3. Phân biệt metric của ứng dụng và provider

| Nguồn metric | Hữu ích cho | Không đủ cho |
| --- | --- | --- |
| Caffeine stats | Hit/miss/load/eviction của một cache object | API mean latency toàn tuyến hoặc fleet nếu chưa tổng hợp |
| Redis INFO | Memory/eviction/keyspace, sức khỏe Redis | Hit rate L2 của riêng logical workload nếu Redis dùng chung |
| Spring cache instrumentation | Cache operations theo tên/provider | Bảo đảm đường L1→L2 và phân loại served_by không có adapter |
| Micrometer ở boundary logical lookup | Mean/p95/p99 của các nhánh phục vụ | Nguồn root cause khi chưa có trace theo từng bước |
| DB/search telemetry | Origin RPC latency, QPS, CPU/IO | Tỷ lệ hit tổng thể nếu không đối chiếu app metric |

**Một biểu đồ chính xác cần nguồn dữ liệu và mẫu số chính xác**, không chỉ tên metric nghe có vẻ đúng.

## 14. Tính mean latency từ histogram/counter trong Prometheus

Nếu ứng dụng xuất Micrometer Timer `cache.logical.lookup.duration` qua Prometheus, thông thường có các series tương tự:

```text
cache_logical_lookup_duration_seconds_count
cache_logical_lookup_duration_seconds_sum
```

Tên thực có thể khác theo registry/configuration; phải kiểm tra endpoint scrape. Để tính **mean latency tổng thể** trong 5 phút:

```promql
1000 *
sum(rate(cache_logical_lookup_duration_seconds_sum[5m]))
/
sum(rate(cache_logical_lookup_duration_seconds_count[5m]))
```

Tỷ số `seconds_sum/seconds_count` trả mean **giây**; nhân 1000 để được **ms**. Phép tổng nên lấy cùng scope (service, environment, route hoặc domain) ở tử/mẫu.

### 14.1. Mean latency riêng từng nhánh

Một nhánh `served_by="l1"`:

```promql
1000 *
sum(rate(cache_logical_lookup_duration_seconds_sum{served_by="l1"}[5m]))
/
sum(rate(cache_logical_lookup_duration_seconds_count{served_by="l1"}[5m]))
```

Tương tự cho `served_by="l2"` hoặc `served_by="origin"`. Lưu ý nhánh lỗi hoặc fallback có thể có tên riêng; không tự loại khỏi tổng nếu mục tiêu đo tất cả lookup.

### 14.2. Tính trọng số từ counts

Nếu muốn kiểm tra mô hình:

```text
p_l1     = count_l1 / count_all
p_l2     = count_l2 / count_all
p_origin = count_origin / count_all
...
Tavg = Σ (p_i × mean_i)
```

Định nghĩa các nhánh cần **mutually exclusive**, và tổng `Σ count_i = count_all` trên cùng population. Vì dữ liệu có thể đến từ nhiều pod và bộ đếm reset khi restart, dùng các hàm `rate/increase` phù hợp thay cho phép chia raw counter tại hai thời điểm không đồng bộ.

### 14.3. Mẫu số 0 và bucket percentile

Khi một nhánh không có sample, không hiển thị mean nhánh là `0 ms`. Cần N/A hoặc kiểm tra `count > 0`.

Nếu muốn p95/p99, cấu hình histogram phù hợp và dùng `histogram_quantile` trên dữ liệu bucket, **không tính bằng cách nhân tỷ lệ hit với từng percentile**. Cách tổng hợp histogram phải xét các nhãn `le`, pod và cùng population.

## 15. Trung bình theo nhiều pod và nhiều nhóm workload

Một lỗi tổng hợp hay gặp là **lấy trung bình các trung bình** khi mỗi pod phục vụ số lookup rất khác nhau.

Ví dụ:

| Pod | Số logical lookup | Mean latency |
| --- | ---: | ---: |
| A | 9.000 | 5 ms |
| B | 1.000 | 50 ms |

Trung bình đơn giản của hai số mean:

```text
(5 + 50) / 2 = 27,5 ms
```

**Sai cho fleet** nếu mục tiêu là trung bình của 10.000 lookup. Giá trị đúng:

```text
Tavg_fleet = (9.000 × 5 + 1.000 × 50) / 10.000
           = (45.000 + 50.000) / 10.000
           = 9,5 ms
```

**Nguyên tắc:** tổng `latency sum` của từng pod chia cho tổng `request count`, không bình quân các mean theo pod khi traffic khác nhau.

### 15.1. Chia theo loại truy vấn để tránh che giấu thay đổi

Ví dụ một hệ thống có:

- Lookup chi tiết sản phẩm đơn giản: 95% traffic, mean 2 ms.
- Search result phức tạp: 5% traffic, mean 200 ms.

Trung bình:

```text
Tavg = 0,95 × 2 + 0,05 × 200
     = 1,9 + 10
     = 11,9 ms
```

Nếu traffic chuyển thành 80% chi tiết và 20% search, dù mean từng loại **không đổi**:

```text
Tavg = 0,80 × 2 + 0,20 × 200
     = 1,6 + 40
     = 41,6 ms
```

Trung bình tăng từ 11,9 lên 41,6 ms chỉ do **workload mix thay đổi**. Đừng quy kết sai cho cache hit policy. Nên báo mean/hit rate theo domain hoặc query class trước, rồi weighted average cho fleet.

### 15.2. Rolling deploy và cold cache

Một pod mới có L1 lạnh có thể có miss rate cao và mean latency cao tạm thời. Nếu đổi traffic giữa pod đồng thời khi đo, số liệu fleet có thể khác do cache warmup chứ không phải code regression. Cần phân tích riêng:

- Pod cold vs warm.
- Time since deploy.
- Caffeine capacity/eviction.
- Redis L2 availability.
- Tỷ trọng key nóng và key hiếm.

## 16. Mô hình trung bình không thay thế chi phí vận hành

Độ trễ tính bằng ms chỉ là **một trục chi phí**. Cache có thể làm người dùng nhanh hơn nhưng tăng đáng kể:

- Chi phí Redis RAM, network, TLS, Redis CPU.
- Heap/RSS/GC của các JVM có Caffeine.
- Chi phí lưu nhiều thế hệ key do invalidation/generation.
- Serialization, compression, memory allocation.
- Chi phí prewarm/refresh nền và số event invalidation.
- Công sức vận hành/cấu hình, sự cố consistency, chi phí giám sát.

### 16.1. Một mô hình chi phí đơn giản

Giả sử hệ thống có `N` logical lookups/tháng. Trong mô hình một tầng:

```text
Expected origin-path lookups = N × (1-h)
```

Nếu **mỗi origin-path lookup gây đúng một origin RPC**, tổng lượt RPC tránh được so với phương án không cache:

```text
Origin RPC avoided ≈ N × h
```

Nhưng với retry, single-flight, bypass, refresh nền hoặc loader thực hiện nhiều query, hai biểu thức trên **không còn đại diện chính xác** số RPC thực. Phải đo trực tiếp:

```text
origin_rpc_attempts_total
background_refresh_origin_rpc_total
origin_bytes / origin_cpu / origin_query_cost
```

### 16.2. Mỗi hit tiết kiệm một lượng tiền khác nhau

Một cache hit cho query tổng hợp phức tạp có thể tránh CPU và I/O lớn; một hit cho `SELECT by primary key` đơn giản chỉ tránh vài ms. Nên phân tích thêm:

| Yếu tố | Câu hỏi |
| --- | --- |
| Tỷ lệ hit theo loại truy vấn | Key/query nào chiếm phần lớn lưu lượng? |
| Origin CPU/IO cost | Miss nào đắt nhất ở nguồn? |
| Value size/byte hit ratio | Value nào chiếm RAM và network nhiều nhất? |
| Cache operation cost | Redis lookup hay deserialize có đang là bottleneck? |
| Hit freshness | Hit có hợp lệ theo SLA, hay là stale? |
| Invalidation frequency | Cache có đủ thời gian ấm lên trước khi bị xóa? |

Khi đưa ra quyết định tăng dung lượng Redis hoặc Caffeine, tính **lợi ích biên**: thêm mỗi GiB RAM tạo thêm bao nhiêu hit hợp lệ, giảm bao nhiêu origin cost và latency? Không tối ưu chi phí chỉ từ request hit rate.

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Tính `Tavg = h × Redis.GET + (1-h) × DB.SELECT` | Miss path còn Redis miss lookup, pool wait, transform, cache write | Dùng latency end-to-end theo nhánh hoặc breakdown đầy đủ |
| Dùng `h=80` cho tỷ lệ 80% | Nhân sai do phần trăm chưa đổi về số 0–1 | Dùng `h=0,80` |
| Lấy L1 hit 70% + L2 conditional hit 80% | Hai tỷ lệ khác mẫu số | Đổi L2 thành absolute share `0,3×0,8=24%` |
| Đếm mọi HTTP request như một lookup | Một request có thể tra nhiều key | Chọn và ghi rõ unit of observation |
| Coi Redis ERROR là MISS hợp lệ | Giấu lỗi hạ tầng, làm sai mô hình path latency | Ghi error/fallback riêng |
| Coi single-flight waiter là Redis HIT | Waiter chia sẻ loader, không nhận trực tiếp từ cache | Metric riêng cho coalescing |
| Suy p99 bằng weighted average của p99 nhánh | Percentile không tuyến tính | Đo histogram end-to-end |
| Bình quân mean giữa pod không theo traffic | Mẫu số khác nhau | Tổng latency sums / tổng counts |
| Dùng Redis INFO làm app-specific L2 hit rate | Server đếm nhiều workload và lệnh khác nhau | Instrument adapter L2 theo logical lookup |
| Tăng TTL để hit cao nhất | Có thể vi phạm freshness/correctness | Tối ưu trong ngân sách stale hợp lệ |
| So benchmark cache nóng với baseline nguồn đang quá tải | Hai workload/bối cảnh không tương đồng | A/B có kiểm soát, đối chiếu source saturation |
| Quên cache population cost | Miss có thể chậm hơn trực tiếp gọi nguồn | Đo full miss path |
| Quên error/timeout latency | Mean thành công che request thất bại | Báo cả outcome/error rate |
| Không đo refresh/prewarm nền | Origin QPS thực tăng dù user-visible hit cao | Metric background riêng |
| Cộng thời gian của các bước chạy song song | Tổng nhiều bước không bằng wall-clock latency | Đo trực tiếp response elapsed time |

## 18. Checklist thiết kế đo lường trước khi benchmark

1. **Xác định câu hỏi:** muốn giảm API mean latency, origin QPS hay chi phí RAM/CPU?
2. **Chọn đơn vị đo:** logical lookup, HTTP request hoặc origin RPC; không trộn.
3. **Vẽ chính xác đường đi:** Caffeine L1, Redis L2, nguồn, refresh nền, fallback.
4. **Định nghĩa outcome loại trừ nhau:** `l1`, `l2`, `origin`, `error`, `bypass`, `stale_fallback`.
5. **Đếm hit/miss đúng mẫu số:** L2 hit conditional khác L2 absolute served share.
6. **Đo end-to-end time từng nhánh:** không dùng riêng latency Redis hoặc DB thay full path.
7. **Thu thập histograms:** mean và p95/p99 toàn tuyến, không suy tail latency từ mean.
8. **Đo thành phần nguồn:** RPC attempts, retries, pool wait, CPU/IO, memory.
9. **Kiểm soát confounders:** traffic mix, hot set, cache warmup, deployment, pod count.
10. **Đặt giới hạn correctness:** TTL, invalidation, negative cache, version và hard freshness.
11. **Tổng hợp bằng sums/counts:** không trung bình percentages/means của pod một cách tùy tiện.
12. **Thử trong điều kiện lỗi:** Redis timeout, eviction, origin slow, cache miss storm.
13. **Tính lợi ích biên:** thay đổi một yếu tố và đo lại `h, tH, tM`, không giả sử hai chi phí giữ nguyên.
14. **Báo cả kết quả và chi phí:** latency tiết kiệm, origin RPC tránh được, RAM tăng và stale violations.

## 19. Ma trận kiểm thử và quan sát hệ thống

| Tình huống | Điều kiện cần xác minh |
| --- | --- |
| 100% L1 hit | `Tavg≈t1` của cùng workload; không lấy mẫu L2 khi không có attempt |
| 0% hit, mọi lookup xuống nguồn | `Tavg≈tM` gồm cả cache lookup overhead |
| 80% hit, tH=2 ms, tM=80 ms | `Tavg=17,6 ms` theo công thức |
| L1 70%, L2 conditional 80% | L2 absolute share=24%, overall=94% |
| L1 85%, L2 conditional 60% | Overall vẫn 94%; latency có thể giảm do L1 tăng |
| Không có lượt hỏi L2 | L2 conditional hit rate=N/A, không chia 0 |
| L2 timeout 5% lookup | Có nhánh lỗi/fallback riêng, không gọi là miss thường |
| Miss có retry 3 lần | Một logical miss có thể sinh nhiều origin attempts |
| 100 concurrent miss cùng key | Single-flight giảm origin calls nhưng waiter latency vẫn được đo |
| Refresh nền lớn | Không lẫn với mean user-visible, origin QPS vẫn tính đầy đủ |
| Caffeine L1 eviction hàng loạt | L1 hit giảm, Redis QPS tăng; đo L2 và nguồn |
| Redis L2 thiếu RAM/eviction | L2 hit giảm, origin load tăng, p99 có thể xấu |
| TTL tăng vượt SLA | Hit tốt hơn nhưng tính đúng đắn FAIL |
| A/B khác tỷ trọng search vs detail | Tách query class, tránh kết luận do mix |
| Pod A 9.000 request vs B 1.000 | Fleet mean tính theo số mẫu |
| Origin trả lỗi nhanh | Mean overall có thể giảm, nhưng error rate tăng — không coi là tốt |
| L1 hit trả giá cũ | Đếm stale served và invalidation lag, không chỉ hit |
| Metric counter reset khi restart | Dùng rate/increase đúng công cụ, không so raw counters |
| Nhiều cache lookup song song trong một API | Đo API latency riêng, không cộng các lookup elapsed times một cách mù quáng |

### 19.1. Chạy thử nghiệm

Trong một môi trường tải được kiểm soát:

1. Đo baseline **không cache**: số request, mean/p95/p99, origin QPS, CPU.
2. Bật cache với L1/L2, để ổn định sau warmup; ghi lại `N,H1,H2,M2`.
3. Đo `t1,t2,tO` end-to-end theo ba nhánh và tính `Tavg` dự đoán.
4. Đối chiếu với **mean đo trực tiếp** của toàn bộ logical lookup.
5. Giảm/đổi cache capacity, TTL, workload hot set; đo lại mọi biến.
6. Chèn eviction, invalidate và Redis timeout để thấy miss penalty thay đổi.
7. Bật single-flight và limiter; đo waiter/leader latency và origin RPC thực.
8. Kiểm tra error rate và stale-served budget trước khi coi cải tiến hợp lệ.
9. Tổng hợp theo pod, query class và toàn fleet bằng số lượt và latency sums.
10. Chỉ kết luận cache tối ưu khi lợi ích mean/tail latency tương xứng chi phí và không phá SLA độ mới.

## 20. Bài tập tình huống

Một nền tảng thương mại điện tử dùng **Caffeine L1**, **Redis L2** và database. Nhóm có số liệu 10 phút với **200.000 logical lookups**; giả định mỗi lookup đi tuần tự qua L1→L2→origin nếu miss, không có bypass/lỗi trong phần A.

| Nhánh | Số lượt | Mean latency end-to-end |
| --- | ---: | ---: |
| L1 HIT | 150.000 | 1 ms |
| L1 MISS → L2 HIT | 40.000 | 11 ms |
| L1 MISS → L2 MISS → origin | 10.000 | 120 ms |
| **Tổng** | **200.000** | **Cần tính** |

Baseline API cùng loại khi **không cache** có mean 75 ms, trong giả định workload/tải nguồn có thể so sánh trực tiếp. Sau đó nhóm quan sát thêm:

- Khi Redis quá tải, 5% tổng lookup trở thành nhánh **L2 timeout → origin**, mean 170 ms.
- Ở một đợt khác, **single-flight** khiến 10.000 logical misses chỉ phát sinh 2.000 origin RPC.
- Một số lookup giá sản phẩm trả cache hit nhưng có version cũ hơn hợp đồng dữ liệu.
- Nhóm đang cân nhắc tăng L1 RAM, tăng TTL hoặc giảm round-trip Redis.

**Câu hỏi:**

1. Hit rate L1 trên tổng lookup là bao nhiêu?
2. L2 conditional hit rate trên tập L1 miss là bao nhiêu?
3. L2 absolute hit share và overall cache hit rate là bao nhiêu?
4. Hãy tính `Tavg` theo trung bình có trọng số của ba nhánh.
5. Trung bình được tiết kiệm bao nhiêu ms so với baseline 75 ms trong mô hình này?
6. Nếu nhánh origin có mean tăng từ 120 lên 180 ms, còn các tỷ lệ và chi phí khác giữ nguyên, `Tavg` tăng bao nhiêu?
7. Tại sao không được lấy p99 của L1, Redis và origin rồi dùng cùng trọng số để suy p99 toàn API?
8. Khi 5% request thuộc nhánh Redis timeout, cần sửa mô hình như thế nào? Có nên coi 5% này là L2 miss bình thường không?
9. Khi single-flight làm 10.000 miss chỉ còn 2.000 origin RPC, số `origin RPC per logical lookup` là bao nhiêu nếu tổng lookup vẫn 200.000? Có bằng tỷ lệ đi đường origin trước coalescing không?
10. Để tăng hit rate bằng TTL dài hơn, nhóm phải kiểm tra điều kiện nào về dữ liệu và invalidation?
11. Khi L1 capacity tăng, chỉ số nào giúp đánh giá chi phí RAM/GC so với lợi ích giảm Redis QPS?
12. Hãy đề xuất dashboard tối thiểu gồm hit rate L1/L2/overall, end-to-end mean/p95/p99, origin QPS và độ mới.
13. Một phương án cache mới có hit rate cao hơn nhưng p99 và stale violations tăng. Có nên kết luận phương án mới tốt hơn không? Vì sao?

**Gợi ý đối chiếu:**

- L1 hit rate `150.000/200.000 = 75%`.
- L1 miss là 50.000; L2 conditional hit `40.000/50.000=80%`.
- L2 absolute share `40.000/200.000=20%`; overall hit `75%+20%=95%`.
- `Tavg = 0,75×1 + 0,20×11 + 0,05×120 = 0,75+2,20+6=8,95 ms`.
- Tiết kiệm trung bình `75−8,95=66,05 ms`/lookup, nếu baseline thực sự so sánh được.
- Chỉ riêng nhánh origin tăng 60 ms trên 5% tổng lookup → `ΔTavg=0,05×60=3 ms`, nên `Tavg≈11,95 ms`.
- Percentile không tuyến tính; cần histogram/quan sát end-to-end của toàn bộ lookup.
- Thêm nhánh `redis_error_origin_fallback` có tỷ lệ 5%, mean 170 ms; cập nhật các tỷ lệ nhánh **còn lại sao cho tổng bằng 100%**. Đây là lỗi Redis, không phải L2 miss hợp lệ.
- `2.000/200.000=1%` origin RPC per logical lookup trong giả định; khác 5% origin-path share của mô hình cơ bản, do coalescing.
- TTL không được vượt hard freshness; cần xét quyền, giá, tồn kho, event invalidation, version và negative cache.
- Đo Redis QPS giảm, Caffeine size/weight, heap/GC, eviction, end-to-end latency và chi phí RAM.
- Đo counts theo served_by, conditional/absolute hit, mean/p95/p99 tổng, DB RPC attempts, error/timeout, memory và stale served.
- Không. Cần so p95/p99, error, origin load, correctness/freshness và chi phí; hit rate riêng lẻ không đủ.

## Ghi nhớ

**Độ trễ trung bình của cache là trung bình có trọng số của các đường phục vụ thực tế**, không phải tổng tùy ý của Redis latency và database latency. Với một tầng, `Tavg = h×tH + (1−h)×tM`; với Caffeine L1 và Redis L2, dùng tỷ lệ hit **có điều kiện đúng mẫu số** và chi phí end-to-end của từng nhánh. **Miss penalty** cho thấy mỗi điểm phần trăm hit rate mang lại lợi ích bao nhiêu khi chi phí nhánh không đổi; **điểm hòa vốn** cho biết khi nào cache nhanh hơn nguồn trực tiếp. Nhưng công thức mean **không thể suy p95/p99**, và cache hit cao vẫn có thể che giấu origin retries, single-flight waiters, Redis errors hoặc dữ liệu stale. Hãy đo trực tiếp histogram, origin QPS, memory/eviction, TTL/invalidation và version/freshness, rồi đánh giá **độ trễ, tính đúng đắn và chi phí cùng nhau**.
