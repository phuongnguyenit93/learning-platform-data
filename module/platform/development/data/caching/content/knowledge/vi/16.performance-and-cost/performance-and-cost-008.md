# Định cỡ năng lực nguồn khi cache lạnh hoặc mất toàn bộ cache

## 1. Vấn đề: cache làm hệ thống nhanh hơn nhưng che giấu tải gốc

Trong một hệ thống dùng cache, hầu hết request có thể trả kết quả từ Caffeine trong JVM hoặc Redis dùng chung. Nhờ vậy, database và API phía sau chỉ phải xử lý một phần nhỏ lưu lượng. **Nhưng năng lực chịu tải của nguồn dữ liệu không tự tăng khi cache hit rate tăng.**

Khi triển khai một cụm ứng dụng mới, thay namespace, mất Redis, xóa toàn vùng cache hoặc các mục đồng loạt hết TTL, phần lưu lượng mà cache từng hấp thụ có thể đột ngột chuyển đến nguồn. Một database thường chỉ xử lý 200 truy vấn/giây ở mức độ trễ mục tiêu không thể tự xử lý 5.000 truy vấn/giây chỉ vì các request trước đó đều đã được cache phục vụ.

**Định cỡ năng lực nguồn khi cache lạnh** (*cold-cache capacity planning*) là ước tính, kiểm chứng và kiểm soát tải lên database/API khi tỷ lệ miss tăng đột ngột hoặc cache ngừng phục vụ. Mục tiêu không nhất thiết là xây một database đủ lớn để hấp thụ **100% traffic** trong mọi trường hợp. Một thiết kế hợp lý có thể kết hợp năng lực dự phòng với admission control, single-flight, giảm chức năng có kiểm soát, làm nóng theo đợt và giới hạn phục hồi.

Bài học thuộc chương **Hiệu năng và chi phí** của module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Ta sẽ dùng các mô hình số, kịch bản L1 Caffeine/L2 Redis, cấu hình Spring Cache, giới hạn nguồn và kiểm thử lỗi để xác định **ngân sách năng lực** thực tế.

Sau bài học, bạn cần:

1. Quy đổi **request/giây → cache miss → tác vụ nạp thật → truy vấn nguồn/giây**.
2. Phân biệt **cache lạnh**, **cache bị xóa sạch**, **cache không truy cập được**, và **lỗi một tầng**.
3. Tính gần đúng concurrency từ thông lượng và thời gian phục vụ, rồi hiểu vì sao phải đo ngưỡng bão hòa thực tế.
4. Lập ngân sách cho live traffic, warm-up, refresh, retry, nhiều replica và các tải khác cùng sử dụng nguồn.
5. Thiết kế phương án fallback khi nhu cầu cold-cache lớn hơn năng lực DB/API an toàn.
6. Đánh giá hiệu quả bằng SLO, hit/miss theo tầng, tải nguồn, chi phí, thời gian phục hồi và phép thử có tái tạo.

## 2. "Cache lạnh" có nhiều hình thái và chi phí khác nhau

Giả sử API truy vấn qua L1 Caffeine trong ứng dụng, L2 Redis phân tán và database:

```mermaid
flowchart LR
    U["Request"] --> LB["Load balancer"]
    LB --> A["App A"]
    LB --> B["App B"]
    A --> L1A["Caffeine L1 A"]
    B --> L1B["Caffeine L1 B"]
    L1A --> R["Redis L2"]
    L1B --> R
    R --> DB["Database / nguồn dữ liệu"]
    W["Warm-up / refresh"] -. "Cũng dùng ngân sách nguồn" .-> DB
```

Các tình huống:

| Sự kiện | Trạng thái L1 | Trạng thái L2 | Nguồn có thể chịu gì? |
| --- | --- | --- | --- |
| Một pod mới khởi động | L1 của pod đó trống | Redis vẫn ấm | Phần lớn miss L1 được L2 hấp thụ |
| Scale-out hàng chục pod | Nhiều L1 mới trống | Redis ấm | Redis chịu đợt đọc lớn, DB ít bị ảnh hưởng nếu L2 đủ hit |
| Redis vừa bị xóa toàn bộ dữ liệu | L1 ở pod cũ có thể còn ấm | L2 trống | DB phải phục vụ miss của cả hai tầng |
| Redis mất kết nối nhưng chưa mất dữ liệu | L1 có thể còn một phần | L2 không đọc được | Nhu cầu DB/fallback tăng, dù các khóa Redis vẫn còn |
| Đồng loạt khởi động app và Redis | Mọi L1 trống | L2 trống | Trường hợp cold-cache gần toàn phần |
| Đổi phiên bản namespace/schema | Một số L1 cũ không còn hợp lệ | Các khóa mới chưa có | Logic mới có thể tạo miss toàn hệ thống |
| TTL của nhiều khóa hết cùng lúc | Một số mục hết hạn | Một số mục hết hạn | Spike tải nguồn theo cửa sổ thời gian |
| Chỉ một vùng cache bị clear | Các vùng khác giữ nguyên | Chỉ một namespace bị mất | Tăng tải có chọn lọc theo dữ liệu bị ảnh hưởng |

**Mất cache** và **mất kết nối cache** cần phân biệt. Khi Redis chỉ tạm không kết nối được, dữ liệu có thể còn nguyên, và phục hồi có thể nhanh. Nếu Redis đã mất keyspace do sự cố, việc khôi phục dữ liệu phải đi qua đường nạp lại. Tương tự, xóa L1 ở một pod khác xa với xóa tất cả L1 và L2.

Vì vậy, một con số "hit rate tổng 95%" chưa đủ cho capacity planning. Cần biết hit rate **theo tầng và theo kịch bản**.

## 3. Từ request đến tải nguồn: công thức gốc

Trước tiên, đo hoặc ước tính:

- `Q`: lưu lượng request đầu vào mỗi giây tại **mức đỉnh cần thiết kế**, không chỉ trung bình ngày.
- `p`: tỷ lệ request có đường truy cập nguồn đi qua cache đang xét. Một số endpoint không cache hoặc bỏ qua cache vì tính đúng đắn.
- `h1`: hit rate L1 trên những request có thể tra L1.
- `h2`: hit rate L2 **có điều kiện trên số request đã miss L1 và thực sự tra L2**.
- `c`: tỷ lệ **tác vụ nạp riêng biệt** còn lại sau single-flight, tính trên các request miss L1 và L2. Ví dụ `c=0,5` nghĩa là trung bình hai miss dùng chung một loader, với điều kiện đo và phạm vi rõ ràng.
- `f`: số thao tác nguồn trung bình cho mỗi loader (query SQL, gọi downstream, truy vấn shard); đây là **fan-out**.
- `Q_other`: tải nguồn đến từ các đường khác không đi qua vùng cache được tính, bao gồm report, batch, transaction, refresh và các service khác.

Trong một mô hình đơn giản với tất cả lookup đi theo đúng L1 → L2 → nguồn:

```text
Q_miss_L1    = Q × p × (1 - h1)
Q_miss_L2    = Q_miss_L1 × (1 - h2)
Q_loader     ≈ Q_miss_L2 × c
Q_origin_ops ≈ Q_loader × f + Q_other
```

**Chỉ dùng công thức khi các mẫu số tương thích.** `h2` là hit rate trên những lần **đã tới L2**, không phải hit rate của toàn bộ request. Nếu không tất cả miss L1 đều đọc L2 (do bypass/error policy), hãy mô hình hóa từng nhánh riêng.

### 3.1. Ví dụ số: cache khỏe và mất toàn bộ cache

Giả định:

```text
Lưu lượng đỉnh có liên quan:      Q = 2.400 request/s
Tỷ lệ đi qua cache:              p = 100%
L1 hit rate khi khỏe:            h1 = 75%
L2 conditional hit rate:         h2 = 80%
Gộp loader khi bình thường:       c = 1 (chưa tính lợi ích single-flight)
Trung bình query SQL mỗi loader: f = 2,5
Tải khác:                        Q_other = 0 (để minh họa)

Khi cache khỏe:
  L1 miss    = 2.400 × 0,25 = 600/s
  L2 miss    = 600 × 0,20   = 120/s
  DB queries = 120 × 2,5    = 300/s

Khi cả L1 và L2 đều trống, trước khi cache được nạp lại:
  L1 miss    ≈ 2.400/s
  L2 miss    ≈ 2.400/s
  DB queries ≈ 2.400 × 2,5 = 6.000/s

Hệ số khuếch đại tải DB ≈ 6.000 / 300 = 20 lần
```

Các tỷ lệ, fan-out và lưu lượng ở đây là **số liệu giả định để học cách tính**, không phải số đo của một hệ thống thực. Trạng thái `h1=h2=0` chỉ gần đúng **giai đoạn đầu** khi mất toàn bộ dữ liệu; sau khi nạp lại, hit rate sẽ tăng theo phân bố khóa, mức đồng thời và thời gian tải.

**Cảnh báo:** nếu nhiều request cho một khóa hot cùng miss, single-flight có thể làm `c` nhỏ hơn 1. Nhưng nếu 10 pod có single-flight **cục bộ**, cùng khóa hot vẫn có thể được nạp 10 lần trên cụm. Không được lấy hệ số coalescing của một JVM rồi giả định nó áp dụng cho toàn cụm.

### 3.2. Một phép đo khác: phần traffic không cache được

Nếu `p=0,8`, 20% request còn lại có thể trực tiếp dùng DB. Tải ấy **không biến mất** khi tính warm-up hoặc suy luận từ hit rate của 80% còn lại. Nên tách:

```text
Q_total_origin =
    Q_cacheable_origin
    + Q_noncacheable_origin
    + Q_background
    + Q_other_services
```

Phép tính chỉ đúng khi đã tránh **đếm trùng**. Một lời gọi API có thể đồng thời thực hiện thao tác không cache được và một truy cập cache; mô hình thực tế nên tính **số thao tác nguồn theo loại tài nguyên**, thay vì cố gán mọi thứ vào một tỷ lệ request duy nhất.

## 4. Đo fan-out theo đường đọc và loại tài nguyên

Một cache miss không nhất thiết tương đương **một** SQL query.

Ví dụ một lần nạp thông tin sản phẩm có thể:

```text
loader productDetails:
  1 query đọc product
  1 query đọc inventory
  1 query đọc active promotion
  1 HTTP call tới pricing service
```

Nếu chỉ đo "120 cache misses/s", bạn sẽ bỏ qua **360 query SQL/s và 120 HTTP call/s** theo giả định trên.

| Đường miss | SQL queries / load | API calls / load | Đặc điểm chi phí |
| --- | ---: | ---: | --- |
| `productDetails` | 3 | 1 | DB + mạng, có thể mở nhiều kết nối |
| `userPreferences` | 1 | 0 | Query nhỏ, phụ thuộc index |
| `searchResults` | 1 | 0 | Query có thể nặng CPU/IO theo filter |
| `recommendations` | 2 | 2 | Fan-out sang nhiều dịch vụ; độ trễ cao |

**Không cộng tất cả query vào một ngân sách như thể chúng có giá thành bằng nhau.** Query scan lớn và query index nhỏ có thể dùng CPU/IO rất khác; API downstream có quota và p99 riêng. Nên xây **ma trận tải theo nguồn**:

```text
originDemand[source_j] =
    sum_over_load_types(
        cacheLoads[type] × opsPerLoad[type, source_j]
    )
    + nonCacheTraffic[source_j]
```

Từ đó bạn có thể nhận ra database chịu quá tải trước Redis, hoặc pricing API là nút thắt trước database, dù một request miss gọi cả hai.

## 5. Định nghĩa "năng lực nguồn an toàn" bằng phép đo

**Năng lực nguồn an toàn** không phải số query/s cao nhất từng thấy trong dashboard. Cần đo tại điểm mà nguồn vẫn đáp ứng:

1. **Độ trễ p95/p99** theo SLO của tuyến đọc và giao dịch.
2. **Tỷ lệ lỗi, timeout, deadlock và retry** chấp nhận được.
3. **CPU, IOPS, băng thông, queue, lock wait và connection pool** không ở trạng thái bão hòa kéo dài.
4. **Tài nguyên còn dự phòng** cho ghi giao dịch, batch quan trọng và tải tăng ngắn hạn.
5. **Giới hạn downstream**: quota/API rate limit, số worker, số kết nối cho từng dịch vụ phụ thuộc.

Một quy tắc thực hành:

```text
Q_safe = Q_sustainable_at_SLO × utilization_budget
```

Trong đó `Q_sustainable_at_SLO` là thông lượng thực nghiệm **mà nguồn có thể duy trì với latency/error đạt chuẩn**, còn `utilization_budget` là tỷ lệ dự phòng được chọn theo rủi ro.

Ví dụ, nếu load test cho thấy database chịu **1.000 query/s** ở p99 và error mục tiêu, đội vận hành chọn **70%** để chừa headroom:

```text
Q_safe = 1.000 × 0,70 = 700 query/s
```

**70% không phải hằng số bắt buộc.** Hệ thống có tải đột biến, transaction dài, nguồn chia sẻ nhiều ứng dụng hoặc yêu cầu khắt khe có thể cần headroom lớn hơn. Mục tiêu phải được chốt từ tải đo được và sự thay đổi thực tế theo giờ/ngày.

### 5.1. So nhu cầu cold-cache với nguồn an toàn

Quay lại ví dụ:

```text
Q_origin_cold  = 6.000 query/s
Q_safe         =   700 query/s

Demand / Safe  = 6.000 / 700 ≈ 8,57 lần
Gap            = 6.000 - 700 = 5.300 query/s
```

Như vậy, **không thể** đồng thời:

- Cho mọi request lúc cache lạnh đi thẳng tới DB;
- Giữ tổng query/s không quá 700;
- Và trả tất cả request thành công ngay trong cùng khoảng thời gian,

trừ khi có cơ chế giảm số lần gọi nguồn (coalescing, batch, tăng hit từ cache khác), tăng năng lực nguồn hoặc thay đổi hợp đồng phục vụ (queue hữu hạn, trả stale được phép, từ chối/giảm chất lượng có kiểm soát).

**Queue chỉ dời tải theo thời gian, không tự tạo công suất.** Nếu đầu vào liên tục 6.000 query/s còn năng lực chỉ 700 query/s, queue sẽ tăng vô hạn nếu không có admission hoặc giảm nhu cầu.

## 6. Từ QPS đến concurrency và giới hạn kết nối

QPS là **số thao tác mỗi giây**, còn concurrency là **số thao tác đang xử lý tại cùng một thời điểm**. Theo định luật Little, trong hệ ổn định với phạm vi và thời gian đo tương thích:

```text
L ≈ λ × W

L = số tác vụ đang ở trong hệ trung bình
λ = số tác vụ hoàn thành mỗi giây ở trạng thái ổn định
W = thời gian trung bình mỗi tác vụ ở trong hệ (giây)
```

Ví dụ giả định DB phải nhận 700 query/s và mỗi query mất trung bình 80 ms **bao gồm thời gian trong phạm vi đang đo**:

```text
Concurrency trung bình ≈ 700 × 0,080 = 56 query đang ở hệ
```

Nếu độ trễ tăng lên 300 ms trong tình trạng quá tải:

```text
Concurrency trung bình ≈ 700 × 0,300 = 210
```

Con số này là **ước lượng trung bình**, không phải thông số để đặt thẳng `maximumPoolSize=56`. Số kết nối cần thiết còn phụ thuộc thời gian giữ kết nối, transaction, query multiplexing, pool wait, biến động p99 và các tác vụ khác.

### 6.1. Kết nối là một trong nhiều nút thắt

| Tài nguyên | Dấu hiệu đang chạm trần | Hành động có thể xét |
| --- | --- | --- |
| Connection pool | Active gần max, wait queue, timeout lấy connection | Giới hạn loader, kiểm tra transaction kéo dài; không chỉ tăng max pool |
| CPU DB | CPU cao, p99 tăng dù có connection | Tối ưu query/index, giảm QPS và chi phí mỗi query |
| Disk IOPS / buffer | Read IO và storage latency tăng | Tối ưu working set, index và mẫu truy vấn |
| Lock contention | Lock wait/deadlock tăng | Giảm transaction xung đột, không dùng cache làm lý do mở thêm writer |
| API downstream | 429/503, connection limit, rate cap | Rate limit và backoff tại caller |
| Network | Egress/throughput cao, retransmit, TLS overhead | Giảm payload, batch, cache đúng tầng |

Mỗi pod có 40 kết nối DB nhưng cụm có 30 pod có thể tạo **tới 1.200 kết nối** từ riêng ứng dụng đó nếu pool được mở đầy. Nguồn có thể không chịu nổi, ngay cả khi mỗi pod tưởng là cấu hình "vừa phải". Định cỡ phải xét **tổng số pod và số service dùng chung nguồn**.

### 6.2. P95 và p99 quan trọng hơn thời gian trung bình

Hai workload có cùng trung bình 80 ms nhưng phân bố khác nhau; workload có một phần truy vấn 2 giây sẽ chiếm slot lâu hơn và có nguy cơ timeout hàng loạt. Không lấy `QPS × p99 latency` làm một công thức chính xác cho concurrency **trung bình**; p99 được dùng để kiểm tra biên và mô phỏng tải đuôi, còn định luật Little dùng **thời gian trung bình tương ứng**.

**Đừng chỉ tăng timeout để che tình trạng queue.** Timeout dài hơn có thể giữ thêm connection và waiter, làm đợt hồi phục khó hơn.

## 7. Tại sao không thể "scale DB cho đủ 100% cold misses" một cách mù quáng?

Có những hệ thống cần dự phòng đủ lớn để duy trì hoàn toàn chức năng khi cache hỏng; nhưng điều đó đòi chi phí cao và cần xác minh toàn bộ đường phụ thuộc. Trong nhiều hệ thống, lựa chọn kinh tế hơn là **khôi phục từng phần và giới hạn tải nguồn**.

Đặt câu hỏi trước khi mua thêm máy:

- Mất cache toàn phần diễn ra thường xuyên hay là sự kiện hiếm?
- Có vùng dữ liệu nào **bắt buộc** được phục vụ khi cache mất không?
- Có thể giữ một L1 độc lập, replica hoặc dữ liệu stale **được nghiệp vụ chấp nhận** không?
- Những request nào có thể được trả 503 với retry-after, xếp hàng ngắn hoặc giảm chức năng?
- Có thể nạp trước tập hot keys để đạt phần lớn hit rate bằng ít tải hơn không?
- Fan-out nguồn có thể giảm bằng batch, tối ưu SQL hoặc materialized view không?
- Có thể giảm thời gian khôi phục bằng một cache dự phòng, snapshot hoặc khôi phục dữ liệu Redis thích hợp không?

**Nguồn cacheable và nguồn quyết định giao dịch không nên dùng cùng ngân sách không phân biệt ưu tiên.** Database có thể vừa phải phục vụ request xem sản phẩm (có thể tạm giảm) vừa xử lý thanh toán (cần bảo toàn năng lực).

## 8. Thiết kế ngân sách tải nguồn trước khi mất cache

Một ngân sách nên chia theo **loại công việc** và **độ ưu tiên**, không chỉ một con số tổng.

Giả sử nguồn có `Q_safe=700` query/s:

| Loại | Ngân sách minh họa | Mục tiêu |
| --- | ---: | --- |
| Giao dịch và query không cache được | 250 query/s | Bảo vệ nghiệp vụ thiết yếu |
| Cache miss do request thật | 300 query/s | Phục vụ một phần traffic khi cache lạnh |
| Warm-up/refresh background | 100 query/s | Khôi phục hit rate có kiểm soát |
| Dự phòng đột biến/chuyển trạng thái | 50 query/s | Hấp thụ biến động ngắn |
| **Tổng** | **700 query/s** | Không vượt ngân sách theo giả định |

Đây là **phân bổ minh họa**, không phải tỷ lệ mặc định. Nếu nhu cầu transaction cao hơn 250 trong giờ cao điểm, ngân sách cho warm-up phải giảm. Khi nguồn bắt đầu chậm, ưu tiên giảm **tải warm-up** và các đường không thiết yếu thay vì để transaction bị đẩy vào timeout.

### 8.1. Bảo vệ theo loại query, không chỉ số request

Nếu `productDetails` tốn 2,5 SQL query/loader trung bình, ngân sách 300 SQL query/s chỉ tương ứng:

```text
300 / 2,5 = 120 product loaders/giây
```

Nếu một loader khác tốn 10 query, nó không thể được tính như cùng một "slot chi phí" với loader một query. Có thể dùng **weighted rate limiter**, quota theo nguồn hoặc những nhóm adapter riêng. Với query có chi phí biến động, tải test thực nghiệm quan trọng hơn phép quy đổi lý tưởng.

### 8.2. Giới hạn đồng thời, rate limit và admission

```mermaid
flowchart TD
    A["Cache miss hoặc warm-up"] --> B{"Đã có flight cùng khóa?"}
    B -->|Có| W["Join flight; chờ theo deadline riêng"]
    B -->|Không| C["Tạo owner mới theo khóa"]
    C --> D{"Trong quota QPS và concurrency?"}
    D -->|Có| E["Thực hiện loader với timeout thật"]
    D -->|Không| F["Queue hữu hạn / stale hợp lệ / từ chối"]
    E --> G{"Kết quả còn đúng version?"}
    G -->|Có| H["Publish cache và hoàn tất flight"]
    G -->|Không| I["Bỏ kết quả cũ, retry có giới hạn"]
    H --> J["Giải phóng nguồn lực; dọn in-flight"]
    I --> J
    F --> J
```

**Single-flight** gộp các request **cùng khóa**; **concurrency limit** bảo vệ số loader cùng chạy; **rate limit** bảo vệ tốc độ gọi nguồn; **bounded queue/deadline** ngăn chờ vô hạn. Một cơ chế không thay thế các cơ chế còn lại.

Nếu một request bị từ chối khỏi bộ giới hạn rồi lại **bypass cache để truy vấn database** ở một nhánh khác, cơ chế bảo vệ sẽ mất tác dụng. Mọi đường tải tới cùng nguồn quan trọng cần tuân thủ ngân sách phù hợp.

## 9. Kịch bản mất toàn bộ cache: không phải mọi miss đều có thể được cứu

Trong ví dụ `6.000 query/s` nhu cầu cold-cache so với `700 query/s` nguồn an toàn:

```text
Nguồn đủ ngân sách cho khoảng:
  700 / 2,5 = 280 loader/giây

Nếu dành 250 query/s cho transaction và 100 cho warm-up,
ngân sách 300 query/s cho request cache miss chỉ cho:
  300 / 2,5 = 120 loader/giây
```

Để phục vụ 2.400 request/giây khi cache lạnh, hệ thống cần những biện pháp giúp **một loader phục vụ nhiều request**, chấp nhận một số request bị từ chối hoặc tăng hit từ một cache/nguồn khác. Trong những giây đầu, nếu đa số request là **2.400 khóa khác nhau**, single-flight không tạo nhiều lợi ích; phải thiết kế đường quá tải từ trước.

### Bảng quyết định khi vượt ngân sách

| Quyết định | Khi nào có thể dùng? | Rủi ro/điều kiện |
| --- | --- | --- |
| Trả giá trị stale còn trong hard limit | Danh mục, nội dung công khai cho phép | Không dùng cho quyền truy cập/tính tiền yêu cầu dữ liệu mới |
| Dùng single-flight theo khóa | Nhiều request cùng khóa hot | Chỉ gộp trong phạm vi registry; cần deadline |
| Queue hữu hạn | Nguồn chỉ bị quá tải ngắn | Queue dài hơn deadline làm phản hồi vô ích |
| Trả 429/503 và retry hợp lý | Không còn slot hoặc nguồn lỗi | Client phải backoff/jitter; tránh retry herd |
| Giảm chức năng (degrade) | Có phần nội dung không thiết yếu | Fallback phải giữ đúng hợp đồng nghiệp vụ |
| Batch/multi-get | Nhiều mục có thể tải hiệu quả cùng lúc | Không phải lúc nào query batch cũng rẻ; đo thực tế |
| Warm-up có giới hạn | Có thể dự đoán khóa hot | Không tranh toàn bộ slot của request thật |
| Tăng năng lực nguồn | Nhu cầu bắt buộc vượt công suất hiện tại | Đắt, mất thời gian và vẫn cần bảo vệ khi nguồn bão hòa |

**Không cache timeout như "không tồn tại"**. Khi DB trả lỗi do quá tải, đó không phải bằng chứng sản phẩm/user không có. Negative caching chỉ phù hợp khi nguồn thực sự xác nhận trạng thái không tồn tại theo chính sách dữ liệu.

## 10. Khôi phục hit rate theo tập hot keys thay vì nạp cả database

Sau mất toàn bộ cache, rất nhiều mục có thể **không bao giờ được đọc lại**. Nạp toàn bộ không chỉ tốn thời gian mà còn làm đẩy các khóa hot ra khỏi bộ nhớ nếu chính sách eviction/maximumSize không đủ.

Một chiến lược:

1. Chọn **critical hot set** từ quan sát gần đây hoặc nhu cầu nghiệp vụ được biết.
2. Giới hạn số khóa và kích thước dữ liệu, tránh nạp dữ liệu theo tenant hoặc quyền sai phạm vi.
3. Nạp một phần nhỏ trước khi mở traffic (nếu readiness đòi hỏi), phần còn lại chạy background.
4. Dùng quota riêng để warm-up không chiếm hết nguồn dành cho request thật.
5. Theo dõi khi nào đạt hit rate và p95/p99 mong muốn, không chỉ số khóa đã load.

### 10.1. Tính thời gian tối thiểu để nạp một tập khóa

Giả sử:

```text
Hot set cần nạp:                   100.000 khóa
Ngân sách warm-up:                250 loaders/s
Mỗi loader ứng với một khóa:      giả định, không trùng

Thời gian lý tưởng để nạp hết:
  100.000 / 250 = 400 giây ≈ 6 phút 40 giây
```

Thực tế có thể lâu hơn do latency, queue, retry, query fan-out, phân bố khóa và lưu lượng trực tiếp. **250 loaders/s không tương đương 250 SQL query/s** nếu mỗi loader gọi nhiều query. Nếu ngân sách nguồn ở đơn vị query/s, phải quy đổi trước khi tính.

Và có thể **không cần nạp đủ 100.000 khóa**: nếu 5.000 khóa đầu chiếm 80% lượt đọc, nên warm nhóm ấy trước để giảm đỉnh miss sớm. Đây là vấn đề phân bố hotness, không phải một công thức số lượng mục cứng.

### 10.2. Dùng readiness để tránh đổ traffic quá sớm

Với cụm đang rollout:

```mermaid
flowchart TD
    A["Pod mới khởi động"] --> B["Kiểm tra health và nguồn cần thiết"]
    B --> C["Nạp critical set có deadline/quota"]
    C --> D{"Đạt ngưỡng readiness?"}
    D -->|Có| E["Nhận traffic theo ramp-up"]
    D -->|Không| F["Chưa ready hoặc degraded theo policy"]
    E --> G["Background warm tiếp trong hạn mức"]
    F --> G
    G --> H["Theo dõi hit rate, DB QPS, p99 và memory"]
```

Không để **liveness** phụ thuộc vào việc warm được mọi khóa và restart loop liên tục khi nguồn lỗi. **Readiness** có thể chờ nhóm thiết yếu, nhưng phải có deadline và phương án degrade rõ. Khi có nhiều pod, mở traffic **theo đợt** để không tạo một đỉnh cùng lúc.

## 11. L1 Caffeine, L2 Redis: tính tải theo từng tầng

Xét hai tầng:

```text
App A Caffeine L1 --+
                    +-- Redis L2 -- Database
App B Caffeine L1 --+
```

**Nếu chỉ L1 của App A lạnh**:

- Request từ App A tăng số lượt truy cập Redis.
- Nếu Redis L2 có hit rate cao, DB có thể ít chịu thêm tải.
- Redis vẫn phải xử lý network, serialization và command throughput; **L2 có thể thành bottleneck** trước DB.

**Nếu Redis L2 mất dữ liệu nhưng L1 của App A/B còn ấm**:

- Request hit L1 tiếp tục nhanh.
- Request miss L1 đổ xuống DB; đừng xóa L1 hàng loạt nếu không có lý do đúng đắn.
- Tuy nhiên, nếu L1 đã bỏ lỡ invalidation, giữ nó để giảm tải không đồng nghĩa luôn an toàn về độ mới.

**Nếu Redis L2 bị lỗi kết nối**:

- Một số request có thể trả L1; request khác vào đường fallback.
- Không nhầm lỗi Redis với một cache miss bình thường ở mọi endpoint.
- Không cho phép fallback DB vô hạn chỉ vì Redis lỗi; cần quota nguồn và chính sách stale/fail-closed.

### Redis có thể chịu được cold start không?

Khi nhiều pod mới khởi động với Caffeine trống, Redis phải chịu nhiều lượt `GET/MGET`. Định cỡ Redis dựa trên:

- Số operation/s và kích thước request/response;
- Network bandwidth và CPU dùng cho serialization, TLS, scripting;
- Hot key concentration, pipeline, phân bố shard/slot;
- Memory, eviction, expiration và replication overhead;
- Latency p95/p99, timeout của client và connection pool;
- Failover/recovery: Redis replica có theo kịp không, snapshot restore có tạo đỉnh I/O không.

**Đừng chỉ định cỡ database.** Trong hệ đa tầng, cả Redis và đường mạng cũng là nguồn lực cần capacity planning.

## 12. Spring Cache: annotation không tự áp ngân sách nguồn

Giả sử:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
public ProductDto getProduct(String sku) {
    return repository.findBySku(sku);
}
```

`@Cacheable(sync = true)` có thể giúp gộp nạp **cùng khóa** khi provider hỗ trợ. Nhưng nó **không**:

- Giới hạn tổng loader cho **các khóa khác nhau**;
- Giới hạn QPS tới database/API;
- Điều phối mọi JVM nếu provider chỉ có cơ chế cục bộ;
- Bảo đảm thời gian hoàn tất của JDBC/HTTP call;
- Cung cấp quota theo tenant hoặc ưu tiên nghiệp vụ.

Một ví dụ nhỏ về **bảo vệ nguồn ngay tại phương thức nạp**:

```java
import java.util.concurrent.Semaphore;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class ProductReader {
    private final ProductRepository repository;
    private final Semaphore dbLoadSlots = new Semaphore(30);

    ProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
    public ProductDto getProduct(String sku) {
        if (!dbLoadSlots.tryAcquire()) {
            throw new SourceOverloadedException("No capacity for cache load");
        }
        try {
            return repository.findBySkuWithQueryTimeout(sku);
        } finally {
            dbLoadSlots.release();
        }
    }
}
```

Trong đoạn minh họa, `ProductRepository`, `ProductDto` và `SourceOverloadedException` là kiểu do ứng dụng định nghĩa. Query timeout thực tại nguồn cần được cấu hình riêng; `Semaphore` không tự hủy JDBC query đang treo.

**Các giới hạn của cách viết này:**

1. `30` slot chỉ giới hạn tác vụ **trong JVM chứa bean**. Có 10 pod có thể có **300 lượt tải nguồn đồng thời**, chưa tính các service khác.
2. Với Spring proxy thông thường, lời gọi nội bộ `this.getProduct(...)` trong cùng bean có thể bỏ qua interceptor cache.
3. Provider/cache manager quyết định hành vi `sync=true`; không suy rằng đây là khóa phân tán toàn cụm.
4. Đường tải nguồn khác không đi qua bean này **không bị giới hạn**; nên đặt quota ở tầng adapter nguồn chung nếu cần.
5. `tryAcquire` từ chối ngay khi hết slot, không có queue. Ở hệ thống thật cần mapping lỗi thành phản hồi/fallback phù hợp, có metrics và hạn chế retry bùng nổ.
6. Đoạn mã không tự bảo vệ dữ liệu khỏi race invalidation hoặc stale fill; phải dùng version/generation khi cần.

Nếu Spring Cache dùng Redis phân tán, `CacheManager` cũng không tự biến mọi cache miss thành một lịch nạp có giới hạn trên toàn cụm. Phải kiểm tra hành vi thực tế của provider và quy định ngân sách ở đúng nơi.

## 13. Quản lý retry để không nhân hệ số khuếch đại

Khi nguồn chậm, nhiều caller có thể timeout và retry. Nếu mỗi loader thử lại ba lần:

```text
Nhu cầu ban đầu: 500 loader/s
Mỗi loader thực hiện tối đa 3 lượt gọi nguồn
Tải tối đa theo tình huống xấu: 500 × 3 = 1.500 lượt gọi nguồn/s
```

Đó là **upper bound đơn giản theo giả định**, không phải bảo đảm 1.500 lượt/s vì retry còn được phân tán theo thời gian và có thể kết thúc sớm. Nhưng nó cho thấy cần tính cả **retry amplification** vào ngân sách.

Thiết kế retry:

- Đặt **deadline toàn request/flight**, không cộng vô hạn timeout ở mỗi lớp.
- Giới hạn số retry, dùng exponential backoff và jitter để không tạo retry herd.
- Chỉ retry lỗi phù hợp; không retry một lỗi nghiệp vụ hoặc `not found` như lỗi mạng.
- Không để gateway, service và DB client **cùng retry độc lập** mà không tính tổng số lần gọi.
- Khi nguồn quá tải, giảm/tắt warm-up, mở circuit breaker hoặc trả lỗi overload thay vì tiếp tục retry.
- Với thao tác ghi, cần idempotency để tránh nhân đôi hiệu ứng nghiệp vụ khi phản hồi bị mất.

**Một timeout từ Redis không khẳng định lệnh trước chưa thực thi**; nhưng một retry đọc nhiều lần cũng tăng tải Redis và có thể làm thất bại lan rộng.

## 14. Vì sao queue không thể thay thế năng lực và admission control?

Ví dụ:

```text
Nguồn xử lý an toàn:         700 query/s
Nhu cầu cold-cache:        6.000 query/s
Phần còn đổ thêm vào queue: 5.300 query mỗi giây

Nếu kéo dài 10 giây mà không có giảm tải:
  backlog tăng xấp xỉ 53.000 query (mô hình đơn giản)
```

Trong thực tế, nguồn có thể chậm đi và throughput giảm thêm khi bão hòa; backlog còn tệ hơn. Việc tăng timeout từ 1 lên 10 giây chỉ cho thêm thời gian tích lũy waiter/thread/connection, không làm QPS nguồn tăng tương ứng.

Các điều kiện tối thiểu của bounded queue:

1. **Giới hạn kích thước:** không nhận thêm công việc khi queue đầy.
2. **Giới hạn thời gian chờ:** tác vụ hết deadline trước khi chạy phải bị bỏ hoặc hoàn tất với lỗi.
3. **Giới hạn số loader thực:** không giải phóng permit chỉ vì request hết thời gian chờ nếu I/O nguồn còn chạy.
4. **Ưu tiên có chủ đích:** traffic thật và transaction quan trọng không bị warm-up chặn toàn bộ.
5. **Cleanup an toàn:** một callback của flight cũ không xóa nhầm flight mới, tránh nạp trùng.

Một phép ước lượng tình huống queue có `100` tác vụ chờ và nguồn nhận thêm `500` tác vụ/s: chỉ riêng lượng công việc phía trước có thể tạo độ chờ cỡ `100/500 = 0,2 giây` **trong điều kiện công suất phục vụ ổn định và không có cạnh tranh ưu tiên**. Đó không phải dự báo p99; cần đo thời gian chờ thực tế dưới tải.

## 15. Nạp lại sau sự cố phải có thứ tự ưu tiên

Một kế hoạch phục hồi khả thi có thể gồm các pha:

```mermaid
flowchart TD
    A["Phát hiện L2 bị mất dữ liệu / cache outage"] --> B["Bảo vệ nguồn: circuit, quotas, rate/concurrency limits"]
    B --> C["Duy trì giao dịch thiết yếu; áp fallback hợp lệ"]
    C --> D["Phục hồi Redis / namespace / kết nối"]
    D --> E["Nạp critical hot set với budget nhỏ"]
    E --> F["Ramp traffic, quan sát p95/p99 và miss rate"]
    F --> G{"Nguồn còn headroom và SLO đạt?"}
    G -->|Có| H["Tăng dần warm-up / traffic"]
    G -->|Không| I["Giảm tốc, giữ degraded, tìm bottleneck"]
    I --> F
    H --> J["Đạt mục tiêu phục hồi; dọn backlog/metadata"]
```

### 15.1. Không phải lúc nào cũng cần tắt traffic để warm

Nếu cache còn L1 ấm hoặc DB đủ dự phòng, có thể mở traffic với quota ngay và làm ấm nền. Nếu DB chỉ chịu rất ít miss, có thể cần chặn readiness hoặc ramp theo đợt để tránh đợt đầu phá hủy cả nguồn.

### 15.2. Không được nạp giá trị stale chỉ để khôi phục hit rate

Loader có thể đọc bản nguồn cũ ngay trước khi writer commit rồi publish kết quả **sau invalidation**. Một lần warm-up cũng có thể làm lỗi này:

```text
Preloader đọc V41 từ nguồn, bị chậm trước PUT.
Writer commit V42, invalidate cache.
Preloader PUT V41 muộn và bắt đầu TTL mới.
```

Cần version/generation hoặc điều kiện publish phù hợp để **chặn stale fill**. Các biện pháp bảo vệ nguồn không thay thế kiểm soát độ mới; giảm tải bằng dữ liệu sai có thể còn tốn kém hơn một lỗi có thể retry.

## 16. Đo chi phí và lợi ích bằng tổng chi phí sở hữu

Cache có chi phí riêng: RAM Caffeine, bộ nhớ Redis, cluster, replication, network, invalidation, thời gian triển khai và vận hành. Tăng cache size làm hit rate tăng có thể rẻ hơn mở rộng DB, nhưng cũng có thể không hiệu quả nếu data ít được dùng hoặc payload lớn.

Một mô hình chi phí:

```text
TotalCost =
    CacheMemoryAndComputeCost
  + CacheNetworkAndOperationsCost
  + SourceComputeStorageAndIOCost
  + RecoveryCapacityReserveCost
  + OperationalCost
```

Và lợi ích theo lưu lượng:

```text
AvoidedSourceOpsPerSecond =
    sourceOpsWithoutCache - sourceOpsWithCache

SavedSourceCostPerHour ≈
    AvoidedSourceOpsPerSecond × 3.600 × costPerSourceOp
```

Đây chỉ là **mô hình định hướng**. Giá theo thao tác có thể không phản ánh cách tính tiền thực tế (DB thường tính theo instance, vCPU, IOPS, dung lượng, bản sao, egress), và tiết kiệm query không luôn giảm hóa đơn ngay nếu phải giữ database dự phòng cho sự cố.

### 16.1. Chi phí dự phòng so với chế độ suy giảm

Giả sử để giữ tất cả request thành công khi mất cache phải xây DB có năng lực gấp nhiều lần bình thường. Có thể chọn:

- **Dự phòng lớn:** chi phí thường xuyên cao nhưng phục vụ được nhiều thao tác khi cache mất.
- **Dự phòng vừa + degraded mode:** chi phí thấp hơn, nhưng một phần endpoint được trả lỗi/fallback khi sự cố.
- **Cache dự phòng/khôi phục nhanh:** thêm chi phí cache/replica và vận hành, đổi lại giảm thời gian cold-cache.

Chọn phương án qua **SLO/SLA, tác động nghiệp vụ và tần suất sự cố**, không chỉ so sánh giá RAM với giá database.

### 16.2. Chi phí một lần warm-up cũng phải tính

Nếu mỗi lần deploy khởi động 20 pod, mỗi pod pre-load 5.000 khóa từ DB, bạn có thể tạo **100.000 lượt nạp** trong một đợt. Nếu Redis L2 đã ấm, phần lớn lần nạp từ DB là không cần thiết. Warm L1 từ Redis hoặc điều phối một job L2 chung có thể giảm chi phí nguồn, nhưng tăng traffic Redis; cần đo cả hai.

## 17. Capacity worksheet trước khi triển khai

Nên lập một bảng ngân sách theo **từng kịch bản**, không một dòng "cache hit 95%".

| Trường đo / giả định | Bình thường | Chỉ L1 lạnh | L2 mất dữ liệu | Cả L1/L2 lạnh |
| --- | --- | --- | --- | --- |
| Peak incoming request/s | Đo | Đo | Đo | Đo |
| L1 hit rate | Đo | Gần 0 ở pod mới | Có thể còn ấm | Gần 0 |
| L2 conditional hit rate | Đo | Có thể cao | Gần 0 ban đầu | Gần 0 ban đầu |
| Distinct loader/s | Đo sau coalescing | Dự báo | Dự báo | Dự báo |
| DB query / loader | Đo theo loại khóa | Tương tự hoặc đổi | Tương tự hoặc đổi | Tương tự hoặc đổi |
| DB query/s từ cache miss | Tính | Tính | Tính | Tính |
| DB query/s từ giao dịch/khác | Đo riêng | Đo riêng | Đo riêng | Đo riêng |
| Redis operations/s và bandwidth | Đo | Có thể tăng | Thay đổi theo recovery | Tăng mạnh khi nạp |
| Retry amplification | Đo | Dự báo | Dự báo | Dự báo |
| DB safe capacity tại SLO | Đo load test | Như giới hạn gốc | Như giới hạn gốc | Như giới hạn gốc |
| Mức tải vượt ngân sách | Có/không | Có/không | Có/không | Có/không |
| Stale/fallback/reject theo policy | Thống kê | Dự báo | Dự báo | Dự báo |
| Thời gian hội tụ/khôi phục hit rate | Không áp dụng | Đo | Đo | Đo |

**Các cột là mô hình kiểm tra**, không phải số đo có sẵn. Cần điền từ traffic replay, load test và môi trường thực gần production. Với workload có phân bố Zipf/hot keys mạnh, **key skew và số replica** ảnh hưởng lớn tới số loader thật; không chỉ dùng average hit rate.

### Mỗi kịch bản phải có một quyết định

Ví dụ:

```text
Scenario: L2 Redis cold toàn phần, 12 pod đang phục vụ
DB safe query budget:          700/s
Transaction reserved:          250/s
Live cache miss budget:        300/s
Warm-up budget:                100/s
Remaining headroom:            50/s

Nếu nhu cầu miss vượt live budget:
  chỉ dùng stale nếu nghiệp vụ cho phép,
  còn lại rate-limit/queue hữu hạn/reject hoặc giảm chức năng.

Chỉ tăng warm-up khi DB latency, error và connections
vẫn dưới ngưỡng của kịch bản.
```

Đây là chính sách **minh họa**; việc đặt quota theo SQL query/s thực tế có thể đòi adapter đo query hoặc quy đổi theo cost units, không thể chỉ đặt semaphore trên HTTP request rồi coi đã kiểm soát toàn DB.

## 18. Thử nghiệm mất cache mà không phá môi trường production

Không nên dùng `FLUSHALL` trên một Redis dùng chung để "thử cold-cache" nếu thao tác đó có thể xóa session, cache dịch vụ khác hoặc dữ liệu không thuộc bài test. Chọn **namespace test**, environment tách biệt hoặc tạo một vùng cache mới có chủ đích.

### 18.1. Các kịch bản thử nghiệm

| Test | Thiết lập | Điều cần kiểm tra |
| --- | --- | --- |
| Cache ấm | L1/L2 chứa tập hot keys | Baseline hit rate, DB QPS, API p95/p99 |
| L1 cold | Restart một nhóm pod hoặc cache region test | Redis chịu tải thêm, DB không bị tăng bất thường |
| L2 cold | Sử dụng namespace L2 mới trong môi trường thử | DB QPS, coalescing, tốc độ warm, nguồn có vượt ngưỡng? |
| Cả hai tầng cold | Tạo L1/L2 trống có chủ đích | Đỉnh origin QPS, latency, overload policy |
| Redis outage | Chặn truy cập Redis tại môi trường kiểm thử | Phân biệt cache miss và lỗi, quota fallback DB |
| TTL expiration đồng loạt | Cho một tập khóa test hết hạn cùng lúc | Single-flight, jitter và chống stampede |
| Nhiều pod cùng khởi động | Scale-out/load replay | Aggregate loader/connections không vượt quota |
| Nguồn chậm hoặc 503 | Inject latency/error ở DB/API test double | Retry, circuit breaker, bounded queue và deadline |
| Khôi phục Redis | Mở lại kết nối/namespace test | Warm-up không tạo spike mới, version hội tụ |

### 18.2. Tải kiểm thử phải giống traffic thực

Một test dùng 100.000 khóa phân bố đều có thể làm single-flight gần như vô dụng, trong khi traffic thật có 20 khóa chiếm nửa lượt đọc. Ngược lại, test chỉ dùng một khóa hot có thể đánh giá quá cao lợi ích single-flight khi production có nhiều khóa khác nhau.

Nên đo và replay:

- Peak request/s theo cửa sổ giây và phút, không chỉ trung bình giờ.
- Tần suất truy cập khóa, tỷ lệ truy cập theo tenant/endpoint, số unique keys.
- Mix đọc/ghi, fan-out và độ đắt query.
- Thời gian nguồn p50/p95/p99 và tỷ lệ lỗi.
- Số pod, chia traffic trên pod, số region.
- Các batch/report/transaction cùng dùng database.

### 18.3. Tiêu chí thành công

```text
Trong kịch bản cold-cache và outage đã chọn:
  - Tổng origin QPS/IO dưới ngân sách an toàn theo SLO;
  - Active connections và queue không tăng vô hạn;
  - p95/p99 API, error rate nằm trong giới hạn của degraded policy;
  - Warm-up không chiếm ngân sách transaction thiết yếu;
  - Không có stale fill bị publish khi version/generation đã đổi;
  - Recovery time đo được tới hit rate/SLO mục tiêu;
  - Không cần xóa dữ liệu ngoài namespace thử nghiệm.
```

**Không nên chỉ kết luận test đạt khi máy không crash.** Một nguồn vẫn sống nhưng p99 tăng hàng chục lần và toàn bộ transaction timeout thì hệ thống đã không đạt mục tiêu phục vụ.

## 19. Dashboard và cảnh báo cần có

| Metric gợi ý | Tín hiệu muốn quan sát |
| --- | --- |
| `api_request_rate` theo endpoint | Peak traffic tới hệ thống |
| `cache_l1_hit_rate`, `cache_l2_hit_rate` | Tầng nào lạnh/miss và biến động sau lỗi |
| `cache_origin_loads_total` / `inflight` | Số loader thật, không chỉ số miss |
| `cache_singleflight_join_total` | Coalescing giảm được bao nhiêu công việc |
| `cache_origin_admission_rejected_total` | Có bao nhiêu loader vượt ngân sách |
| `source_query_rate` theo loại query | DB/APIs thực sự chịu bao nhiêu thao tác |
| `db_active_connections` / `pool_wait_ms` | Connection pool có bão hòa không |
| `db_cpu`, `db_iops`, `db_lock_wait_ms` | Nút thắt ở CPU/disk/lock |
| `origin_latency_p95_p99` và `errors_total` | Nguồn có đạt SLO khi tăng tải không |
| `retry_attempts_total` | Có retry amplification không |
| `warmup_loaded_total` / `warmup_queue_depth` | Khôi phục có tiến triển không |
| `cache_stale_fallback_total` / `stale_age_ms` | Độ cũ trả cho người dùng có nằm trong hợp đồng? |
| `redis_memory_bytes` / `evictions` / `ops_per_second` | Redis có đủ năng lực trong quá trình warm L1/L2 không |
| `time_to_recover_hit_rate_seconds` | Mất bao lâu đạt lại hit rate mục tiêu |
| `business_transaction_error_rate` | Đường quan trọng có bị cold-cache làm hỏng không |

Đây là **tên metric được đề xuất**, không phải toàn bộ metric mặc định của Redis, Caffeine hay Spring Cache. Tránh label theo từng cache key hoặc user ID gây cardinality cao. Để đánh giá outage, ghi event với **thời điểm mất cache, thay namespace, bắt đầu warm, đạt readiness và phục hồi hit rate**, liên kết với các đồ thị nguồn.

### Những tín hiệu cần cảnh báo sớm

- Hit rate L2 tụt nhanh trong khi QPS nguồn tăng nhanh.
- Redis có lỗi timeout hoặc memory eviction tăng không mong muốn.
- DB connection wait / p99 tăng cùng tốc độ retry.
- Warm-up queue tăng liên tục dù job vẫn đánh dấu “running”.
- Lượng stale fallback hoặc overload rejection vượt ngưỡng nghiệp vụ.
- Đợt recovery kéo dài hơn thời gian cam kết, hoặc các pod liên tục chuyển ready/not-ready.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Lấy hit rate trung bình làm năng lực nguồn | Không thấy hệ số khuếch đại khi cache mất | Tính riêng kịch bản cache lạnh và peak traffic |
| Coi một miss = một SQL query | Đánh giá thấp fan-out | Đo query/API calls cho từng loader |
| Đếm miss mà không đếm loader | Không thấy lợi ích hoặc giới hạn single-flight | Đo in-flight và source operations thật |
| Chỉ nhìn mỗi pod | Aggregate connection/load toàn cụm vượt mức DB | Tính số pod/service và quota toàn nguồn |
| Lấy max QPS từng thấy làm safe QPS | Không chừa headroom, p99 cao | Đo sustainable throughput tại SLO và reserve |
| Chỉ dùng concurrency limit | Loader nhanh vẫn có thể vượt rate quota | Thêm rate limit khi cần |
| Chỉ dùng single-flight | Nhiều khóa độc lập vẫn dồn tải | Giới hạn loader, queue và admission |
| Queue vô hạn, tăng timeout khi quá tải | Tồn backlog lớn và resource leak | Bounded queue, deadline và từ chối sớm |
| Bypass DB không giới hạn khi Redis lỗi | Cache outage trở thành database outage | Bảo vệ chung mọi đường fallback |
| Warm-up nạp toàn bộ dữ liệu ngay | Tốn DB QPS, RAM, tăng eviction | Ưu tiên hot set và giới hạn tốc độ |
| Retry không kiểm soát ở nhiều tầng | Nhân tải nguồn trong lúc nguồn yếu nhất | Backoff/jitter, retry budget đầu-cuối |
| Trả cache stale để giữ availability bất kể nghiệp vụ | Trả giá/quyền truy cập sai | Hard stale limit, fail-closed khi cần |
| Nạp lại không có version fence | Giá trị cũ ghi muộn sau invalidation | Bảo vệ publish theo revision/generation |
| Đo số mục warm mà không đo hiệu quả | Nạp khóa không được dùng | Đo cold-start hit, p99 và saved origin ops |
| Thử bằng cách xóa Redis production toàn bộ | Gây gián đoạn nhiều dịch vụ | Namespace test và môi trường cô lập |

## 21. Bài tập tự kiểm tra

**Câu 1.** API có 2.400 request/s, mọi request đi qua cache, L1 hit 75%, L2 hit 80% **trên số miss L1**, mỗi loader gọi trung bình 2,5 SQL query. Nếu chưa tính coalescing, nguồn chịu bao nhiêu query/s khi cache khỏe?

**Câu 2.** Trong cùng giả định, nếu L1/L2 đều trống hoàn toàn và chưa nạp lại, số query/s lý thuyết là bao nhiêu? Hệ số khuếch đại so với bình thường?

**Câu 3.** Database load test chịu 1.000 query/s ở latency/error mục tiêu. Đội vận hành dành utilization budget 70%. `Q_safe` là bao nhiêu? Nếu nhu cầu cold-cache là 6.000 query/s, chỉ dùng queue có giải quyết được không?

**Câu 4.** Nguồn xử lý 700 query/s với thời gian trong hệ trung bình 80 ms. Theo Little's law, số tác vụ trung bình đang ở hệ xấp xỉ bao nhiêu? Có thể đặt max DB connections bằng đúng số ấy mà không đo gì thêm không?

**Câu 5.** Có 10 pod, mỗi pod có semaphore 30 loader. Nếu các pod không chia sẻ quota, có thể có bao nhiêu loader đồng thời từ cụm này? Điều gì còn phải tính?

**Câu 6.** Redis L2 mất kết nối nhưng các Caffeine L1 ở pod cũ vẫn còn mục. Có nhất thiết mọi request phải truy vấn database không? Điều kiện nào quyết định được dùng L1?

**Câu 7.** Warm-up 100.000 khóa với tốc độ tối đa 250 loader/s. Thời gian lý tưởng để nạp hết là bao nhiêu? Vì sao có thể không cần nạp toàn bộ?

**Câu 8.** Một cache miss gọi 3 SQL query và 1 HTTP call. Nếu có 200 distinct loader/s, tải đến từng loại nguồn tăng bao nhiêu theo giả định?

**Câu 9.** Một preloader đọc `V41`, writer commit `V42` và invalidate, rồi preloader mới PUT `V41`. Tăng CPU/RAM nguồn hay tăng TTL có sửa được lỗi đúng đắn này không?

**Câu 10.** Một phép thử Redis outage cho thấy hit rate L1 cao, CPU DB thấp nhưng 20% giao dịch bị timeout. Có thể coi kết quả đạt chỉ vì DB không crash không?

### Đáp án gợi ý

1. `2.400 × (1 − 0,75) × (1 − 0,80) × 2,5 = 300 SQL query/s`.
2. `2.400 × 2,5 = 6.000 query/s`; khuếch đại khoảng **20 lần**.
3. `Q_safe = 1.000 × 0,70 = 700 query/s`. Queue không tạo thêm công suất; khi vào 6.000 liên tục mà xử lý 700, backlog tăng vô hạn nếu không giảm nhu cầu.
4. `700 × 0,080 = 56` tác vụ trung bình. Không thể dùng 56 như cấu hình kết nối tuyệt đối; cần đo thời gian giữ connection, p99, pool wait và tải khác.
5. Tối đa khoảng `10 × 30 = 300` loader theo cấu hình cục bộ, chưa kể dịch vụ khác. Cần định cỡ DB, quota cụm, rate limit và tải không qua bộ giới hạn.
6. Không. L1 có thể phục vụ một số request nếu dữ liệu còn hợp lệ theo TTL, version, tenant/quyền và chính sách stale; đường cần xác minh có thể fail-closed.
7. `100.000 / 250 = 400 giây` trong giả định lý tưởng. Có thể chỉ cần hot subset để lấy phần lớn lợi ích sớm.
8. `200 × 3 = 600 SQL query/s` và `200 × 1 = 200 HTTP calls/s`.
9. Không. Đây là **stale fill**; cần version/generation fence hoặc publish có kiểm soát, không chỉ thêm năng lực/tăng TTL.
10. Không. SLO nghiệp vụ và tỷ lệ thành công là tiêu chí; không crash chỉ là điều kiện rất yếu.

## 22. Checklist triển khai

- [ ] Có bảng tải theo **peak request/s**, region, endpoint và số pod, không chỉ trung bình.
- [ ] Đo hit rate **L1**, **L2 conditional**, distinct loader và fan-out tới từng nguồn.
- [ ] Đã mô hình hóa ít nhất **L1 cold, L2 loss, cả hai cold, Redis outage và TTL đồng loạt**.
- [ ] Biết **sustainable throughput tại p95/p99/error mục tiêu** của database/API nguồn.
- [ ] Chừa headroom cho transaction, batch quan trọng, background và đột biến.
- [ ] Giới hạn **concurrency**, **QPS**, queue, deadline và retry trên mọi đường tải nguồn.
- [ ] Single-flight gộp cùng khóa đúng phạm vi; không nhầm per-JVM với cluster-wide.
- [ ] Có chính sách stale fallback/fail-closed khác nhau theo dữ liệu nghiệp vụ.
- [ ] Có cold-start warm-up hot set theo quota, readiness và ramp-up theo đợt.
- [ ] Version/invalidation ngăn loader cũ ghi cache sai khi phục hồi.
- [ ] Đo DB/Redis/HTTP downstream, không chỉ cache hit rate; alert rõ khi cold-cache.
- [ ] Đã diễn tập loss/outage trong namespace/môi trường an toàn và ghi lại **thời gian phục hồi**.
- [ ] Đã lượng hóa chi phí DB dự phòng, Redis/L1 memory và chi phí vận hành theo SLO.

**Kết luận:** Trong **DATA_CACHING**, không thể định cỡ nguồn bằng hiệu năng lúc cache đang ấm. Phải tính được **mỗi giây hệ thống cần bao nhiêu loader thật và bao nhiêu thao tác lên từng nguồn** khi L1, L2 hoặc toàn bộ cache không còn phục vụ. Từ năng lực nguồn đã đo tại SLO, thiết kế cần đặt headroom, chia ngân sách, giới hạn tải, khôi phục hot set có ưu tiên và chấp nhận fallback/từ chối khi nhu cầu vượt công suất. Đó là cách cân bằng **hiệu năng, chi phí và tính đúng đắn** thay vì chỉ cố đạt hit rate cao trong điều kiện lý tưởng.
