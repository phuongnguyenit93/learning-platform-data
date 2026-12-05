# Định cỡ bộ nhớ theo tập dữ liệu hoạt động và phần dự phòng

Một cache có thể đạt hit rate 99% trong môi trường thử nghiệm rồi liên tục eviction khi triển khai thật, dù số lượng key không thay đổi quá nhiều. Nguyên nhân thường không phải do TTL “sai một chút”, mà vì hệ thống đã định cỡ bộ nhớ theo **toàn bộ dữ liệu**, **kích thước trung bình đơn giản** hoặc **số key ở một thời điểm yên tĩnh**, thay vì theo **tập dữ liệu thực sự cần được giữ để phục vụ lưu lượng** cùng các khoản **dự phòng cho biến động và sự cố**.

Ví dụ, một dịch vụ catalog có 10 triệu sản phẩm trong PostgreSQL nhưng người dùng thường chỉ đọc lại khoảng vài trăm nghìn sản phẩm trong giờ cao điểm. Không nhất thiết phải đưa đủ 10 triệu sản phẩm vào Redis. Ngược lại, nếu 500.000 key đang nóng nhưng có đuôi kích thước lớn, số lượng key một mình không cho biết cần bao nhiêu GiB. Khi Redis reshard, thay primary hoặc khi một ứng dụng Caffeine mới khởi động, bộ nhớ và tải nạp có thể tăng đột biến dù giá trị trung bình trong ngày vẫn thấp.

Bài thuộc chương **Hiệu năng và chi phí** của module **DATA_CACHING**. Ta sẽ học cách đo **working set**, lập ngân sách **Caffeine L1 / Redis L2**, tính số bản sao trong cache phân tán, dự phòng cho **eviction, fragmentation, replication, fork/copy-on-write, failover, scale-out, phiên bản key cũ và tăng trưởng**, rồi kiểm chứng bằng hit-rate curve, canary và stress test. Mục tiêu là **giảm độ trễ và tải nguồn** trong khi kiểm soát **tính đúng đắn, độ mới và dung lượng**, không tối ưu bộ nhớ bằng cách làm dữ liệu không đáng tin.

## 1. Vì sao “bao nhiêu key” không phải câu trả lời về dung lượng?

Hãy so ba tình huống:

```text
A. 1.000.000 key × 300 byte/value
B. 1.000.000 key × 10 KiB/value
C.   100.000 key × 500 KiB/value
```

Chỉ riêng payload lần lượt xấp xỉ:

- A: khoảng **286 MiB**, trước key và overhead.
- B: khoảng **9,54 GiB**, trước key và overhead.
- C: khoảng **47,68 GiB**, trước key và overhead.

Cùng một triệu key nhưng chi phí bộ nhớ chênh lệch hàng chục lần. Một tập chỉ 100.000 key cũng có thể đắt hơn nhiều.

Ngoài kích thước, cần hỏi **bao nhiêu key thật sự được đọc lại trước khi bị expire/evict**. Một báo cáo 20 MiB chỉ được tải một lần có thể không đáng giữ trong Redis, trong khi một cấu hình 2 KiB được truy cập hàng nghìn lần mỗi giây rất đáng cache.

Ba câu hỏi bắt đầu:

1. **Tập dữ liệu nào phải đồng thời hiện diện để đạt hit rate và latency mục tiêu?**
2. **Mỗi key chiếm bao nhiêu byte tại tầng cache cụ thể?**
3. **Ngoài dung lượng làm việc ổn định, còn cần dự phòng cho những biến động nào?**

Trả lời câu thứ ba là điểm thường bị bỏ sót khi chọn `maxmemory` Redis hay `maximumWeight` Caffeine.

## 2. Định nghĩa working set theo hành vi đọc lại

**Working set (tập dữ liệu hoạt động)** là phần dữ liệu có nhu cầu truy cập đủ gần và đủ thường xuyên để đáng giữ trong một tầng cache trong **khoảng thời gian và mục tiêu hiệu năng được xác định**.

Nó **không tự đồng nghĩa** với:

- Tổng số hàng ở cơ sở dữ liệu.
- Tổng số khóa từng được tạo trong Redis.
- Số key duy nhất người dùng chạm tới trong cả tháng.
- Số entry hiện đang có ở cache khi vừa khởi động.
- Các key thường xuyên nhất trên **toàn cụm**, nếu đang tính ngân sách **L1 cho một JVM**.

Working set phụ thuộc vào **cửa sổ quan sát, TTL, khả năng tái sử dụng, pattern truy cập, chính sách admission và eviction**.

### Hai tập hoạt động khác nhau trong L1 và L2

Giả sử 20 API instance nhận tổng 10.000 GET/s:

```text
L1 Caffeine:
  cần key được đọc lại trên cùng một JVM trước khi hết hạn

L2 Redis:
  cần key được đọc lại trên toàn cụm, kể cả request từ JVM khác
```

Một key có 20 GET/phút toàn cụm nhưng mỗi GET rơi vào JVM khác có thể **ít có lợi cho L1**, trong khi Redis L2 vẫn giúp tránh những lần truy vấn DB lặp lại.

**Không lấy working set toàn cụm rồi nhân vô điều kiện thành working set của từng JVM.** Hãy đo locality theo instance để biết bao nhiêu bản sao L1 thật sự mang lại lợi ích.

## 3. Phải chọn cửa sổ đo và mục tiêu hit rate

Tập hoạt động ở giờ cao điểm có thể khác rất xa lúc 3 giờ sáng. Cửa sổ đo nên phản ánh:

- Khoảng thời gian người dùng thường **truy cập lại cùng key**.
- TTL/refresh và thời điểm invalidation dự kiến.
- Chu kỳ traffic theo ngày/tuần, đợt flash sale, batch job.
- Thay đổi số instance sau autoscale.
- Các đợt cold start sau deploy hoặc failover.

Ví dụ:

| Cửa sổ đo | Thứ thường thấy | Ý nghĩa |
| --- | --- | --- |
| 1 phút | Hot keys và burst ngắn | Đánh giá tải đỉnh, cache stampede |
| 15 phút | Tập key được truy cập lại trong một phiên ngắn | Ước lượng locality cho nhiều endpoint |
| 1 giờ | Chu kỳ hoạt động và TTL dài hơn | Đánh giá retention/hit rate |
| 24 giờ | Chu kỳ ngày, báo cáo và người dùng theo múi giờ | Xác định tăng trưởng/lệch tải |
| 7 ngày | Dao động ngày thường/cuối tuần | Chuẩn bị dự phòng và capacity review |

**Đếm unique keys trong 15 phút chưa bằng số key cần nằm đồng thời trong cache.** Nếu TTL chỉ 30 giây, các key chạm ở đầu cửa sổ có thể đã hết hạn từ lâu. Tốt hơn là tái hiện *trình tự đọc* bằng mô phỏng cache có TTL/admission/eviction thật, hoặc đo **resident working set** trong các khoảng trượt gần với thời gian giữ mục.

### Mục tiêu phải đo được

Thay vì “càng nhiều key càng tốt”, hãy định nghĩa:

> Vùng `productSummary` cần đạt ít nhất 95% cache hit hợp lệ ở giờ cao điểm, trong khi Redis không vượt ngân sách memory, DB QPS dưới ngưỡng an toàn và thay đổi sản phẩm hiển thị trong giới hạn freshness đã công bố.

Một key hit nhưng quá hạn hoặc không đúng tenant **không được tính là thành công nghiệp vụ**. Định cỡ bộ nhớ phải phục vụ **cache hit hợp lệ**, không chỉ đếm lệnh `GET` trả value.

## 4. Đo working set từ access trace thay vì đo cảm tính

Một trace đầu vào tối thiểu có thể có:

```text
timestamp | region | key-id-hashed | tenant-tier | instance | result-bytes
---------------------------------------------------------------------------
10:00:00  | summary| h001          | standard    | app-1    | 1,024
10:00:01  | summary| h002          | standard    | app-2    | 4,096
10:00:02  | summary| h001          | standard    | app-1    | 1,024
10:00:03  | detail | h777          | enterprise  | app-4    | 98,304
```

Trong production, **không nhất thiết lưu raw key hoặc PII**. Có thể lấy mẫu key đã hash theo quy trình bảo mật, thống kê theo cache region, kích thước và tần suất.

Một quy trình hữu ích:

1. Chọn lưu lượng đại diện cả giờ thường và giờ đỉnh.
2. Ghi lại timestamp, region, identity an toàn của key, instance, kích thước value và sự kiện update/expire.
3. Tái hiện nhiều dung lượng giả định: 256 MiB, 512 MiB, 1 GiB, 2 GiB...
4. Mô phỏng admission/eviction/TTL đúng loại cache.
5. Vẽ **hit rate theo dung lượng** và **DB/source load theo dung lượng**.
6. Chọn vùng “lợi ích biên bắt đầu giảm”, nhưng chỉ nếu đạt freshness và latency SLO.

Nếu không có trace đầy đủ, có thể kết hợp sampling, thống kê cardinality, top-K hot keys, memory snapshot và thử nghiệm canary. Những ước lượng này cần nêu độ không chắc chắn, không giả vờ biết chính xác working set.

### Phân bố độ nóng thường lệch mạnh

```text
Top 1% key:    65% GET
Top 9% tiếp:   25% GET
90% key còn lại: 10% GET
```

Đây là **ví dụ giả định**, không phải quy luật cố định. Với phân bố lệch, một cache chỉ đủ chứa phần hot có thể giải quyết phần lớn request; nạp cả dữ liệu lạnh có thể làm eviction key nóng và giảm hiệu quả.

Tuy nhiên, đừng chỉ giữ top-K của tuần trước. Độ nóng có thể thay đổi theo flash sale, nội dung mới và người dùng mới; cần admission/eviction thích ứng và dự phòng cho **hot set migration**.

## 5. Ước tính kích thước entry: payload chưa phải resident memory

Một key Redis có nhiều khoản chiếm bộ nhớ:

```text
Key name bytes
+ Value bytes và cách biểu diễn value (string/hash/list/...)
+ Redis object/dictionary/expire metadata
+ Allocator overhead, fragmentation và các cấu trúc nội bộ
+ Chi phí liên quan replication/AOF/persistence trong hoạt động
```

Kích thước một DTO Java trong Caffeine lại khác:

```text
Java object headers, references, String, Collection
+ Key object và cache node/metadata
+ Object graph được giữ trong heap
+ Temporary allocations khi load/deserialize/refresh
+ GC/headroom của JVM
```

Vì vậy:

- Đo **serialized value bytes** bằng serializer thực sự của Redis.
- Đo/ước lượng **key bytes**, encoding và cấu trúc dữ liệu Redis.
- Lấy mẫu `MEMORY USAGE` trên Redis với nhiều nhóm key để ước lượng **resident footprint**, thay vì đồng nhất nó với độ dài JSON.
- Với Caffeine, dùng profiler/heap dump hoặc công cụ ước lượng phù hợp trong môi trường kiểm thử để hiệu chỉnh **weigher**.
- Quan sát **p50/p95/p99/max**, không chỉ average; size distribution thường có đuôi dài.
- Tính cả **số bản sao** trong Caffeine nhiều JVM và trong replica Redis.

**Một hệ số overhead “+30%” không phải hằng số Redis hoặc Caffeine.** Nó chỉ có thể là giả định kế hoạch sau khi đo một workload tương tự; phải hiệu chỉnh bằng dữ liệu thực.

## 6. Mô hình định lượng dung lượng working set

Giả sử working set đủ để đạt mục tiêu hit rate được chia thành các nhóm có kích thước tương đối ổn định.

Với nhóm \(i\):

- \(N_i\): số key cần đồng thời được giữ.
- \(\overline{S}_{i,\text{value}}\): serialized value bytes trung bình.
- \(\overline{O}_{i,\text{entry}}\): key + cấu trúc + metadata trung bình được đo/ước lượng.

Dung lượng resident gần đúng:

\[
B_{\text{working}}
\approx\sum_i N_i
\left(\overline{S}_{i,\text{value}}+\overline{O}_{i,\text{entry}}\right)
\]

Dùng **trung bình có trọng số theo số entry cần giữ**, không dùng trung bình kích thước của mọi loại value như thể chúng xuất hiện với tỷ lệ bằng nhau.

Nếu có đuôi dữ liệu lớn, nên phân nhóm theo region/size bucket thay vì lấy một average toàn hệ thống.

### Một số đại lượng khác

\[
\text{HeadroomRatio}
=\frac{B_{\text{budget}}-B_{\text{used}}}{B_{\text{budget}}}
\]

\[
\text{Utilization}
=\frac{B_{\text{used}}}{B_{\text{budget}}}
\]

Cần nêu rõ `B_budget` là **ngân sách nào**: `maxmemory` của Redis, RAM host/container hay ngân sách weight của Caffeine. Những đại lượng này **không thay thế nhau**.

Nếu đặt mục tiêu occupancy làm việc không quá \(u\) của budget cache, ước lượng ban đầu là:

\[
B_{\text{budget}}\gtrsim\frac{B_{\text{working,peak}}}{u}
\]

Ví dụ \(u=0{,}80\) nghĩa là chừa khoảng 20% **bên trong budget cache** cho biến động. Nó **không tự chừa RAM hệ điều hành** cho Redis fork/copy-on-write hoặc heap ngoài cache của JVM.

## 7. Ví dụ đầy đủ: tính working set từ phân bố size

Giả sử **mô phỏng từ access trace** cho thấy cần giữ đồng thời khoảng **1.000.000 key** trên **Redis L2** để đạt target hit rate. Tập này gồm:

| Nhóm | Số key \(N_i\) | Value trung bình | Payload |
| --- | ---: | ---: | ---: |
| A — summary nhỏ | 400.000 | 0,5 KiB | 195,31 MiB |
| B — detail vừa | 500.000 | 2 KiB | 976,56 MiB |
| C — view lớn hơn | 100.000 | 8 KiB | 781,25 MiB |
| **Tổng** | **1.000.000** | — | **1.953,12 MiB** |

Đây là cách tính **payload**, chưa gồm key và overhead:

\[
B_{\text{payload}}=
400.000\times512+
500.000\times2.048+
100.000\times8.192
\]

\[
B_{\text{payload}}=2.048.000.000\ \text{byte}
\approx1.953{,}12\ \text{MiB}\approx1{,}91\ \text{GiB}
\]

Giả sử benchmark/sampling cho workload hiện tại gợi ý thêm **200 byte/entry** trung bình cho key và một số overhead resident:

\[
B_{\text{entry overhead}}
=1.000.000\times200
=200.000.000\ \text{byte}
\approx190{,}73\ \text{MiB}
\]

\[
B_{\text{working}}\approx
1.953{,}12+190{,}73
=2.143{,}85\ \text{MiB}
\approx2{,}09\ \text{GiB}
\]

**Tất cả con số overhead và phân bố trong ví dụ là giả định đã đo cho một workload minh họa**, không phải thông số mặc định của Redis.

### Chừa tăng trưởng working set 25%

Nếu dự báo working set có thể tăng 25% trước đợt mở rộng tiếp theo:

\[
B_{\text{growth}}
=2{,}09\times1{,}25
\approx2{,}62\ \text{GiB}
\]

Giả sử có **hai primary Redis**, phân bố lý tưởng mỗi primary giữ một nửa:

\[
B_{\text{even per primary}}\approx2{,}62/2=1{,}31\ \text{GiB}
\]

Nhưng kích thước/key và slot assignment có thể lệch. Nếu mô phỏng cho thấy **primary nóng nhất chứa 1,4 lần mức phân bố đều**:

\[
B_{\text{hottest primary}}\approx1{,}31\times1{,}4
=1{,}83\ \text{GiB}
\]

Muốn working set sau tăng trưởng chiếm **tối đa khoảng 80% budget cache** của primary nóng nhất:

\[
B_{\text{cache budget, hottest}}
\gtrsim1{,}83/0{,}8
\approx2{,}29\ \text{GiB}
\]

Có thể **thử nghiệm** ngân sách cỡ **2,3 GiB cache cho mỗi primary** ở thiết kế này, rồi kiểm chứng bằng tải thực và mức lệch slot. Đây mới là **ngân sách cache logic**, chưa phải cấu hình RAM host/container an toàn.

### Bảng tóm tắt ngân sách

| Bước | Kết quả xấp xỉ | Có bao gồm gì? |
| --- | ---: | --- |
| Serialized payload | 1,91 GiB | Value của 1 triệu key |
| Payload + 200 B overhead/key | 2,09 GiB | Working set ban đầu |
| Working set sau tăng trưởng 25% | 2,62 GiB | Tăng số/key size theo giả định |
| Trung bình trên 2 primary | 1,31 GiB/primary | Phân bố đều giả định |
| Primary lệch tải 1,4 lần | 1,83 GiB | Node có working set lớn hơn |
| Budget khi target utilization 80% | 2,29 GiB | Dự phòng **trong vùng cache** |
| Host/container RAM | **Chưa xác định** | Cần tính RSS, fork, buffer, OS, failover |

**Không cộng lại cùng một khoản dự phòng hai lần.** Trong ví dụ, 25% dùng cho tăng trưởng working set, hệ số 1,4 dùng cho lệch phân bố primary, và 20% dùng cho khoảng trống trong budget cache. Chúng có **ý nghĩa khác nhau**; nếu các hệ số được lấy từ cùng một đỉnh lưu lượng đã bao gồm tăng trưởng/lệch tải, nhân tiếp sẽ làm dự báo sai.

## 8. Redis: phân biệt `used_memory`, `maxmemory` và RAM thật

Redis có nhiều số đo bộ nhớ; gọi chung tất cả là “RAM Redis” sẽ dẫn tới dự toán sai.

| Chỉ số/khái niệm | Ý nghĩa thực tế | Không nên hiểu nhầm |
| --- | --- | --- |
| `used_memory` | Bộ nhớ Redis ghi nhận theo allocator cho cấu trúc/đối tượng mà nó quản lý | Không đồng nghĩa toàn bộ RAM tiến trình/host |
| `used_memory_rss` | Resident set size của tiến trình theo cách OS báo | Không chỉ là tổng byte value trong key |
| `maxmemory` | Ngưỡng/chính sách quản lý memory của Redis khi xét eviction/ghi | Không phải giới hạn cứng tuyệt đối cho RSS hoặc RAM host |
| `mem_fragmentation_ratio` | Một chỉ báo tương quan RSS và allocator-managed memory theo định nghĩa Redis | Không phải hệ số chính xác để nhân mọi payload |
| `mem_not_counted_for_evict` | Thành phần memory Redis báo là không tính vào xét eviction theo cơ chế hiện hành | Cần chừa RAM thực cho phần này nếu có |
| `used_memory_peak` | Đỉnh used memory từ lúc thống kê được duy trì | Không tự đại diện cho đỉnh trong các đợt sắp tới |
| `evicted_keys` | Số key bị eviction theo thống kê | Không cho biết **key nóng quan trọng** nào bị evict |
| `expired_keys` | Số key hết TTL | Không đồng nghĩa eviction vì thiếu memory |

Có thể khảo sát các nhóm chỉ số bằng lệnh Redis phù hợp:

```redis
INFO memory
INFO stats
INFO persistence
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Trong managed Redis, một số lệnh như `CONFIG GET` hoặc `MEMORY STATS` có thể bị hạn chế, đổi tên hoặc không được cấp quyền. Khi đó dùng telemetry của dịch vụ và client tương ứng.

### Lấy mẫu kích thước key

```redis
MEMORY USAGE catalog:product:v3:t:A:id:p-42
MEMORY USAGE catalog:category:v2:t:A:id:bags SAMPLES 5
```

`MEMORY USAGE` có thể cho kích thước resident được Redis ước lượng cho một key, với hành vi sampling cho một số cấu trúc dữ liệu phức tạp. **Không chạy `MEMORY USAGE` hàng triệu lần trên production trong một vòng quét không giới hạn.** Nên chọn mẫu có chủ đích, phân nhóm value và thực hiện ngoài giờ cao điểm khi cần.

Một kiểu quét có kiểm soát là `SCAN` theo batch với giới hạn, nhưng **`SCAN` cũng tạo tải** và không tự cho một snapshot nhất quán; key có thể được thêm/xóa trong khi quét. Không dùng `KEYS *` trên cụm production lớn để chỉ “đếm cho nhanh”.

## 9. `maxmemory` không phải RAM host còn trống

Giả sử một Redis node chạy trên máy/container có RAM budget **4 GiB**. Đặt `maxmemory=4 GiB` là cách làm nguy hiểm nếu ứng dụng còn cần:

- Redis binary và allocator overhead.
- Client/replication/AOF buffers.
- Fragmentation và các allocation không nằm trong logic eviction thông thường.
- Bộ nhớ copy-on-write khi fork để tạo RDB hoặc AOF rewrite.
- OS, TLS, giám sát và các tiến trình sidecar nếu cùng host.
- Thời điểm memory tăng nhanh do workload, command lớn và object mới.

### Hai ngân sách khác nhau

```text
Ngân sách dữ liệu cache trong Redis (liên quan maxmemory)
            +
Phần cần thiết cho runtime/buffer/RSS/fork/các tác vụ nền
            <=
Ngân sách RAM của node/container tại đỉnh vận hành
```

**Không có một tỷ lệ duy nhất** như “luôn đặt maxmemory=75% RAM” đúng cho mọi Redis. Một workload write-heavy có AOF rewrite, payload lớn và client buffer lớn khác hoàn toàn Redis đọc nhiều với các string nhỏ. Hãy đo **RSS peak/working-set peak** và thử những sự kiện vận hành làm memory tăng đột ngột.

### Ngưỡng đỉnh sau sự cố quan trọng hơn trung bình

Một node có `used_memory=2 GiB` và `RSS=2,6 GiB` lúc ổn định chưa chắc an toàn trên host 3 GiB nếu khi fork/rewrite và tải ghi tăng, RSS chạm 3,5 GiB.

Do đó, headroom **host** nên kiểm nghiệm bằng:

- Peak RSS trong benchmark có tải ghi thực tế.
- Persistence/rewrite/compaction nếu có bật.
- Client buffer tăng khi mạng/replica chậm.
- Chuyển node/failover và migration.
- Giới hạn container/cgroup và OOM kill thực tế.

Nếu cache chỉ mang tính tạm thời và không dùng persistence, headroom fork có thể khác; vẫn cần tính các buffer và fragmentation khác. Không giả định bỏ persistence nghĩa là Redis không còn có peak memory.

## 10. Dự phòng cho fork, copy-on-write và hoạt động nền

Trong một số cấu hình Redis, quá trình tạo snapshot RDB hoặc AOF rewrite có thể dùng **fork**. Sau fork, parent và child ban đầu có thể chia sẻ các trang bộ nhớ. Khi parent sửa các trang trong thời gian child tồn tại, cơ chế **copy-on-write (COW)** làm phát sinh thêm bộ nhớ vật lý.

```mermaid
flowchart TD
    A[Redis hoạt động bình thường] --> B[Bắt đầu RDB/AOF rewrite bằng fork]
    B --> C[Parent tiếp tục xử lý write]
    C --> D[Trang memory thay đổi -> copy-on-write]
    D --> E[Peak RSS/cgroup usage có thể tăng]
    E --> F{Đủ headroom host?}
    F -->|Có| G[Tác vụ hoàn tất]
    F -->|Không| H[Nguy cơ OOM hoặc gián đoạn]
```

COW **không nhất thiết sao chép toàn bộ dataset ngay lập tức**. Chi phí tùy lượng trang bị sửa trong quá trình tác vụ nền chạy, fragmentation và hành vi OS. Đừng ước lượng cố định “fork chắc chắn cần thêm đúng 100% used_memory”; cũng đừng coi COW gần bằng 0 cho workload write-heavy.

### Những khoản dự phòng cần định danh

| Khoản | Xuất hiện khi nào | Cách đo/kiểm nghiệm |
| --- | --- | --- |
| **COW của fork** | RDB save/AOF rewrite với cơ chế fork phù hợp | RSS/cgroup peak và thống kê persistence/COW nếu có |
| **Replication buffer** | Replica lag, reconnect, full sync | Buffer memory và replication backlog |
| **Client buffers** | Nhiều client hoặc consumer chậm | Client count, output buffer và traffic |
| **Reshard/migration** | Slot/key di chuyển giữa node | Memory/CPU/network peak tại nguồn và đích |
| **Rolling deploy key version** | Schema key mới cùng tồn tại bản cũ | Key count và bytes của các namespace |
| **Warmup/refresh burst** | Nhiều key được nạp hoặc thay thế cùng lúc | Insert rate, memory delta, eviction rate |
| **Fragmentation/allocator state** | Thay đổi phân bố size, overwrite/expire nhiều | `used_memory_rss`, allocator metrics |

Mỗi khoản có thể chồng nhau hoặc xảy ra ở thời điểm khác nhau. Với thiết kế quan trọng, thử **kịch bản trùng sự kiện** thực tế (ví dụ refresh tăng trong lúc replica reconnect), thay vì cộng tất cả đỉnh lý thuyết một cách tùy tiện.

## 11. Replication: tính dung lượng vật lý và failure domain

Giả sử Redis Cluster có **hai primary**, mỗi primary có **một replica**.

```text
Primary A  -> Replica A'
Primary B  -> Replica B'
```

Working set logic được chia cho hai primary. Mỗi replica thường phải lưu **bản sao dữ liệu mà primary tương ứng quản lý**, cộng overhead phục vụ replication và vận hành.

Nếu working set logic ban đầu toàn cụm là 2,09 GiB, tổng dữ liệu resident trên các primary xấp xỉ 2,09 GiB; trên hai replica, về nguyên tắc còn thêm một bản sao tương đương. Khi đó **tổng footprint dữ liệu được nhân gần hai**, trước overhead đặc thù và lệch phân bố.

### Dự toán tổng cho một cụm

\[
B_{\text{physical data}}
\approx B_{\text{logical data}}\times(1+R)
\]

với \(R\) là số replica **trên mỗi primary** nếu replication factor đồng đều. Đây là ước lượng **footprint dữ liệu** chứ không phải tổng ngân sách RAM của các máy: vẫn cần headroom cho node, buffer, fork và failover.

**Không lấy tổng RAM của replica cộng vào khả năng chứa thêm working set mới trên primary.** Replica đang dùng RAM để giữ bản sao; nó phục vụ mục tiêu availability/đọc theo policy, không phải một primary bổ sung có thể chứa dữ liệu độc lập mà không thay đổi topology.

### Tình huống failover

Nếu primary A chết, replica A' có thể được promote. Capacity planning phải đảm bảo node được promote có **RAM và cấu hình phù hợp để nhận write, load và persistence** của vai trò primary. Đừng size replica quá nhỏ vì nghĩ “nó chỉ đứng chờ”.

Nếu Redis replica đọc được dùng để tăng read throughput, phải tính thêm **replication lag và freshness policy**. Dùng replica không tự bảo đảm đọc phiên bản mới nhất sau commit; một read cũ có thể được nạp lại vào cache.

## 12. Redis Cluster: phân bố key không đảm bảo phân bố bytes đều

Redis Cluster phân phối theo hash slot, không chia bộ nhớ theo từng byte của value. Vì vậy:

- Một slot chứa ít key nhưng nhiều value lớn có thể chiếm nhiều memory.
- Một tenant nóng có thể tập trung nhiều value tại một số slot.
- Hash tag thiết kế quá thô có thể gom toàn bộ dữ liệu của một tenant vào một slot.
- Một node có thể nóng về **QPS**, node khác nóng về **memory**.
- Sau reshard, sự phân bố có thể đổi nhưng không chắc hoàn toàn cân bằng.

### Định cỡ theo primary tệ nhất

Nếu trung bình cần 1,31 GiB/primary sau tăng trưởng, nhưng primary lớn nhất quan sát hoặc mô phỏng đang giữ 1,83 GiB, hãy **size theo primary lớn nhất**, không theo trung bình.

Đo ít nhất:

- Memory used/peak theo từng primary.
- Số key và bytes theo region/slot/tenant tier ở mức sampling phù hợp.
- Hottest-slot memory và hottest-slot QPS, nếu có công cụ đo.
- Thời gian và lượng dữ liệu phải chuyển khi reshard.
- Memory/CPU/network ở cả source và destination khi di chuyển slot.
- Khả năng replica cùng nhóm theo kịp write và reshard.

**Thêm node không chia đôi một hot key đơn lẻ.** Một key vẫn thuộc một hash slot, nên nếu bottleneck là một key 128 KiB được đọc 10.000 lần/giây, cần cân nhắc Caffeine L1, giảm payload, phân phối đọc có kiểm soát hoặc CDN, chứ không chỉ nhân số primary.

## 13. Caffeine L1: giới hạn weight khác giới hạn heap

Caffeine thường lưu object Java trong heap JVM, nên memory của L1 ảnh hưởng trực tiếp **GC, latency và rủi ro OOM của API**.

Caffeine hỗ trợ:

- `maximumSize`: giới hạn xấp xỉ theo số entry, không phản ánh sự khác biệt kích thước value.
- `maximumWeight` kết hợp `weigher`: giới hạn theo **trọng số do ứng dụng cung cấp**.
- Expiration theo thời gian và eviction/admission của thư viện.
- `recordStats()` để thu thập hit/miss, eviction và thống kê liên quan.

### Mẫu cấu hình weighted cache

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record LocalValue(
    ProductView payload,
    long sourceRevision,
    java.time.Instant hardExpiresAt,
    long estimatedHeapBytes
) {}

Cache<String, LocalValue> localCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, LocalValue value) -> {
        long weight = value.estimatedHeapBytes() + estimatedKeyBytes(key);
        return (int) Math.max(1L, Math.min(weight, Integer.MAX_VALUE));
    })
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
```

Đoạn code là **khung minh họa**: `estimatedKeyBytes`, `ProductView`, các field và injection cần được bổ sung theo dự án. `weigher` trả về số nguyên, nên ứng dụng cần xử lý giá trị vượt dải và không đưa một entry quá lớn vào cache trước khi kiểm tra **trần kích thước từng entry**.

**`maximumWeight=64 MiB` không có nghĩa Caffeine được OS/JVM cấp chính xác 64 MiB heap.** Đây chỉ là tổng trọng số cache sử dụng cho eviction. Overhead metadata, object graph được ước lượng sai, garbage chưa thu gom, temporary buffers và các allocation của ứng dụng khác vẫn tiêu tốn RAM.

### Dữ liệu phải bất biến hoặc trọng số phải được quản lý đúng

Nếu cache lưu một `List` mutable rồi code sau đó thêm 10.000 phần tử mà không ghi lại entry, `weigher` có thể không được tính lại đúng theo nội dung mới. Cache đã “giữ” một value lớn hơn mức dự toán mà trọng số vẫn thấp.

Ưu tiên:

- Value immutable hoặc snapshot DTO.
- Đo kích thước đại diện khi tạo.
- Kiểm tra trần entry trước `put`.
- Dùng profiler/heap histogram theo một workload thật để hiệu chỉnh `estimatedHeapBytes`.
- Đo p95/p99 GC pause và heap utilization, không chỉ cache stats.

## 14. Working set Caffeine được nhân theo số JVM

Giả sử:

```text
24 API instance
Mỗi instance cần ~12.000 entry local nóng
Ước lượng heap/entry (gồm value + phần key/overhead đo được): 2,5 KiB
```

Payload/resident estimate cho mỗi JVM:

\[
12.000\times2{,}5\ \text{KiB}
=30.000\ \text{KiB}
\approx29{,}30\ \text{MiB}
\]

Trên 24 JVM:

\[
24\times29{,}30
\approx703{,}1\ \text{MiB}
\]

Nếu mỗi JVM đặt cache weight budget 64 MiB, tổng budget lý thuyết là:

\[
24\times64=1.536\ \text{MiB}=1{,}5\ \text{GiB}
\]

**Đây là ngân sách weight**, không phải cam kết tổng heap consumed. Và khi autoscale từ 24 lên 48 instance, tổng budget cache trên cụm có thể tăng gấp đôi dù tổng request không tăng.

### Locality thay đổi khi scale

Nếu cùng một hot key được truy cập 500 lần/giây trên 12 JVM, trung bình có nhiều cơ hội tái sử dụng trong từng JVM. Khi chuyển lên 48 JVM nhưng tổng traffic không tăng, lượt đọc/key/JVM giảm, khiến một số key **không còn nóng tại từng instance**.

Kết quả có thể là:

- L1 hit rate giảm.
- Nhiều instance cùng phải warm cache.
- Số refresh theo key tăng nếu không coalesce.
- Tổng RAM L1 tăng.
- Redis L2 được truy cập nhiều hơn trong giai đoạn warmup.

**Không dùng duy nhất tổng GET/key toàn cụm để quyết định admission L1.** Cần đo theo instance và xem lại chính sách khi scale.

## 15. L1 và L2: không tự động nhân đôi working set theo công thức đơn giản

Một mô hình hai tầng:

```text
Client -> Caffeine L1 -> Redis L2 -> PostgreSQL
```

Có hai câu hỏi riêng:

1. **Ở L1:** muốn tránh bao nhiêu phần trăm **GET Redis**, với bao nhiêu heap/JVM?
2. **Ở L2:** muốn tránh bao nhiêu phần trăm **DB miss** sau khi L1 không giải quyết được, với bao nhiêu Redis RAM?

Giả sử tổng traffic 10.000 req/s:

```text
L1 hit rate toàn request = 85%
L2 hit rate trên các request miss L1 = 90%
```

Khi đó:

\[
Q_{L2}=10.000(1-0{,}85)=1.500\ \text{req/s}
\]

\[
Q_{\text{source}}\approx1.500(1-0{,}90)=150\ \text{req/s}
\]

Tỷ lệ giải quyết trước nguồn là \(0{,}85+0{,}15\times0{,}90=98{,}5\%\).

Tuy nhiên, **chọn tăng dung lượng L1 có thể làm thay đổi mẫu request đến L2**, và tăng dung lượng L2 có thể giảm DB QPS với hiệu quả biên khác nhau. Cần đo cùng workload, không giả định các tỷ lệ hit độc lập với dung lượng.

### Không promotion mọi entry L2 lên L1

Nếu Redis giữ một báo cáo 1 MiB được truy cập vài lần/giờ, đưa nó vào Caffeine trên mọi JVM có thể gây GC và eviction các key nhỏ/nóng. L1 nên có **admission theo kích thước, local hit/reuse và freshness**.

Tương tự, nếu một key DB rẻ để tải, được gọi duy nhất một lần rồi không lặp lại, lưu nó ở L2 chỉ làm tăng cardinality và tốn bytes.

**Memory budgeting nhiều tầng là bài toán về lợi ích biên theo byte**, không phải công thức “mỗi tầng giữ toàn bộ dữ liệu tầng dưới”.

## 16. TTL, invalidation và eviction làm thay đổi working set cư trú

Một working set lý thuyết không tự tồn tại trong cache nếu TTL ngắn hoặc invalidation quá thường xuyên.

| Cơ chế | Tác động tới resident set | Tác động tới nguồn |
| --- | --- | --- |
| **TTL ngắn** | Ít key giữ lâu, giảm occupancy trong một số workload | Có thể tăng miss/load và stampede |
| **TTL dài** | Nhiều key có khả năng cư trú lâu | Giảm miss nhưng tăng risk stale/memory |
| **Expire-after-access** | Key nóng giữ rất lâu | Có thể làm dữ liệu cũ tồn tại nếu không invalidation |
| **Eviction vì memory** | Đẩy key ra trước TTL | Có thể tăng DB QPS khi key cần được nạp lại |
| **Invalidation sau commit** | Xóa entry liên quan | Gây miss burst nếu key nóng |
| **Refresh-ahead** | Có thể tạm tăng công việc và buffer | Giảm miss bắt buộc nếu thành công |
| **Versioned key/generation** | Nhiều thế hệ cùng tồn tại tới lúc cleanup | Giúp chuyển đổi nhưng tăng memory trong rollout |

**Không đặt TTL dài chỉ để đạt hit rate rồi chấp nhận trả dữ liệu quá cũ**. Với tính đúng đắn, TTL là giới hạn tái sử dụng, còn invalidation/version guard giúp xử lý thay đổi nguồn.

### “TTL càng thấp thì RAM càng ít” không luôn đúng về vận hành

Đúng là TTL ngắn thường giảm thời gian cư trú. Nhưng nó có thể:

- Tạo nhiều cache miss và source loads.
- Tăng tốc độ allocate/deallocate, gây fragmentation/GC.
- Làm tăng số buffer/lệnh Redis trong lúc refresh.
- Tạo stampede khi nhiều key hết hạn cùng lúc.
- Kéo p99 latency tăng, khiến autoscale thêm instance và tăng tổng RAM L1.

Cần đo **RAM + tải nguồn + p99 + freshness** sau khi thay TTL, thay vì chỉ nhìn `used_memory` thấp hơn.

## 17. Chọn chính sách eviction mà không phá hit rate

Redis có các nhóm policy như:

- `noeviction`: không chủ động evict key để nhận một số write khi đến giới hạn; lệnh có thể trả lỗi.
- `allkeys-lru`: chọn key để evict theo thông tin truy cập gần đây.
- `allkeys-lfu`: ưu tiên giữ key có tần suất sử dụng cao theo ước lượng LFU của Redis.
- `volatile-lru`, `volatile-lfu`, `volatile-ttl`: chỉ xem xét những key có TTL theo phạm vi policy.
- `allkeys-random` và các lựa chọn khác tùy phiên bản.

**Các tên policy mô tả xu hướng, không bảo đảm LRU/LFU chính xác tuyệt đối theo lý thuyết.** Redis có cơ chế sampling/ước lượng và cách triển khai thay đổi theo phiên bản.

### Cảnh báo về `volatile-*`

Nếu dùng policy chỉ evict key có TTL nhưng nhiều key lại được ghi **không có expire**, bộ key có thể không còn ứng viên eviction phù hợp khi chạm `maxmemory`. Một số write khi đó có thể thất bại dù hệ thống “có eviction policy”.

**Mọi đường ghi cache** phải nhất quán về TTL. Một lệnh `SET key value` không kèm expire thường có thể xóa TTL hiện có; chỉ dùng tùy chọn như `KEEPTTL` khi đúng mục đích.

### So sánh eviction với admission

- **Admission:** có cho entry mới vào cache hay không?
- **Eviction:** khi thiếu bộ nhớ, key nào nên nhường chỗ?
- **Expiration:** khi nào entry không còn hợp lệ theo thời gian?
- **Invalidation:** khi nguồn đổi, entry nào phải mất hiệu lực?

Một cache có eviction tốt nhưng vẫn có thể bị **scan pollution** nếu mọi kết quả truy vấn dùng một lần được đưa vào. Admission cho value lớn/lạnh giúp giảm áp lực eviction và bảo vệ key nóng.

## 18. Dung lượng dự phòng để chịu cold start, deploy và thay đổi schema

Một lần deploy có thể ảnh hưởng working set mà không làm lưu lượng API tăng:

- Nhiều instance restart → Caffeine L1 mất dữ liệu, Redis L2 nhận thêm GET.
- Cấu trúc value thay đổi → dùng key version `v3` và `v4` cùng tồn tại.
- Redis cache mới tạo → nhiều key cần warm cùng lúc.
- Một nhóm key nóng chuyển region → cache phải học lại độ nóng.
- Thay TTL/eviction policy → residency thay đổi tạm thời.
- Lệnh invalidation một danh mục lớn → số key cần nạp lại tăng.

### Hai phiên bản key tồn tại song song

```text
catalog:product:v3:t:A:id:p-42
catalog:product:v4:t:A:id:p-42
```

Trong rolling deployment, cả v3 và v4 có thể cùng được dùng. Nếu kích thước payload tương tự, footprint của **phần key được nhân bản theo version** có thể gần gấp đôi trong cửa sổ chuyển đổi.

Vì vậy, headroom phải tính **peak overlap của schema/version**, hoặc chuẩn bị dọn/giới hạn retention có kiểm soát. Không xóa v3 quá sớm nếu vẫn còn instance cũ đang cần nó; cũng không giữ vô hạn sau khi mọi consumer đã chuyển sang v4.

### Cache warming nên có ngân sách

Đừng nạp toàn bộ 10 triệu record sau deploy chỉ để “chắc chắn hit cao”. Chọn **top hot keys**, có concurrency limit, giới hạn byte/giây và version/TTL phù hợp. Prewarm thường cần ưu tiên:

1. Key nhỏ, nóng và có chi phí miss cao.
2. Key có nguồn đủ mới.
3. Key được phép phục vụ theo chính sách phân quyền.
4. Value không vượt memory budget đã chọn.

Warmup cần được tính như một **đợt tải đỉnh riêng**, không phải thời điểm cache yên tĩnh.

## 19. Version floor, tombstone và negative cache cũng chiếm bộ nhớ

Một cache có tính nhất quán tốt có thể lưu thêm metadata:

```text
product:{t-A:p-42}:value -> payload rev=18
product:{t-A:p-42}:floor -> minimumKnownRevision=18
product:{t-A:p-42}:refresh-lock -> owner token tạm thời
```

Từng key phụ tốn bộ nhớ, metadata, TTL và thêm thao tác. Với hàng triệu đối tượng, **floor/tombstone không TTL** có thể tăng cardinality lâu dài ngay cả khi payload bị eviction.

### Phải đặt ngân sách riêng

| Đối tượng | Vì sao cần | Rủi ro bộ nhớ |
| --- | --- | --- |
| Payload cache | Phục vụ GET nhanh | Size/TTL/eviction |
| Version floor | Chặn stale fill sau invalidation | Tăng lâu dài nếu không cleanup |
| Tombstone | Không để bản cũ hồi sinh sau DELETE | Retention và ID reuse |
| Refresh lock | Coalesce load giữa instance | Lock leak hoặc TTL không đúng |
| Negative entry | Tránh DB miss liên tục cho ID không tồn tại | Hàng triệu ID ngẫu nhiên có thể lấp cache |
| Generation pointer | Đổi namespace cache dẫn xuất | Key cũ/new cùng tồn tại |

**Không giải quyết vấn đề bằng cách bỏ version floor tùy tiện** nếu nó là phần bắt buộc của bảo đảm nhất quán. Thay vào đó, lựa chọn nơi lưu có độ bền phù hợp, retention có chứng minh và capacity budget riêng.

Với negative cache, nên có **TTL ngắn, admission/giới hạn cardinality** và phân biệt `NOT_FOUND` thật với `FORBIDDEN`, timeout hoặc lỗi nguồn. Không cache mọi ID random không tồn tại nếu chúng gần như không được hỏi lại.

## 20. Dự phòng cho cache stampede và sự cố Redis

Khi Redis bị eviction mạnh hoặc không sẵn sàng, source load không chỉ tỷ lệ thuận với số key bị mất. Nó phụ thuộc vào **tần suất truy cập của những key bị mất** và **số request cùng nạp lại**.

Ví dụ:

```text
API QPS:                20.000/s
L1 hit khi ổn định:     80%
Redis GET còn lại:       4.000/s
Redis L2 unavailable:   có tới ~4.000 lượt/s cần fallback
DB load an toàn:           400 lượt/s
```

Nếu ứng dụng cho mọi Redis failure trở thành DB load, **nguồn có thể nhận gấp 10 lần mức an toàn**. Không được dùng “cache chỉ là tối ưu” làm lý do bỏ qua thiết kế overload.

Các biện pháp:

- **Single-flight theo key** tại từng instance, và phối hợp phân tán khi thật sự cần.
- **Bulkhead/semaphore** cho lượt load DB đang chạy.
- **Bounded queue** cho follower, không chờ vô hạn.
- **Timeout tổng**, retry có backoff và jitter.
- **Admission/priority** cho key nóng và endpoint quan trọng.
- **Stale fallback** chỉ khi dữ liệu còn trong giới hạn được phép.
- **Fail-closed/error** nếu yêu cầu phải xác minh giá/tồn kho/quyền tại nguồn mà nguồn không sẵn sàng.

**Thêm RAM Redis chỉ làm giảm một số miss**, không thay thế thiết kế chịu sự cố toàn cụm hoặc workload bùng nổ. Capacity planning cần có **ngân sách nguồn dữ liệu khi cache không đạt kỳ vọng**.

## 21. Tính lợi ích biên: thêm 1 GiB có đáng tiền không?

Tăng cache từ 4 GiB lên 8 GiB có thể nâng hit rate từ 95% lên 96%; tăng tiếp lên 16 GiB có thể chỉ cải thiện thêm 0,2 điểm phần trăm. Phải so **lợi ích biên của mỗi GiB** với chi phí RAM, replica, vận hành và rủi ro.

Ví dụ giả định:

| Ngân sách L2 | Hit rate L2 quan sát | Tải nguồn còn lại ở 10.000 lượt đến L2/s |
| --- | ---: | ---: |
| 2 GiB | 80% | ~2.000 load/s |
| 4 GiB | 92% | ~800 load/s |
| 8 GiB | 96% | ~400 load/s |
| 16 GiB | 96,2% | ~380 load/s |

Các load/giây là **ước lượng một miss dẫn tới một load**, chưa tính single-flight, refresh và retry. Đây là dữ liệu minh họa cho *hit-rate curve*, không phải benchmark thực tế.

**Kết luận từ ví dụ:** nâng từ 2 lên 4 GiB giảm tải nguồn lớn; nâng 8 lên 16 GiB chỉ giảm thêm khoảng 20 load/s, có thể không đáng chi phí. Nhưng nếu nguồn có latency cực cao hoặc mức chịu tải thấp, 20 load/s vẫn có thể quan trọng. Quyết định còn phụ thuộc **p99, QPS nguồn, availability và giá hạ tầng**.

### Công thức ROI định hướng

\[
\text{NetBenefit}
\approx
\text{SourceCostAvoided}
+\text{LatencyValue}
-\text{CacheInfraCost}
-\text{OperationalRiskCost}
\]

Các thành phần như `LatencyValue` và `OperationalRiskCost` không phải lúc nào có thể đo bằng tiền chính xác; có thể thay bằng SLO và ràng buộc vận hành. Không lấy một con số ROI giả để bỏ qua freshness hoặc bảo mật.

**Nếu thêm RAM để giữ dữ liệu cũ lâu hơn mà vượt freshness SLO thì phương án đó không hợp lệ**, dù giá hạ tầng rẻ.

## 22. Telemetry: những số đo phải có trước khi mua thêm RAM

| Nguồn | Metric/nhóm số đo | Câu hỏi |
| --- | --- | --- |
| **API** | Request QPS theo endpoint, p95/p99 | Có burst hay latency tăng theo cache miss? |
| **Caffeine L1** | Hit/miss, weighted size, eviction, loading time | L1 có thực sự giảm Redis GET? |
| **JVM** | Heap used/committed/max, GC pause, allocation rate | Cache có làm API thiếu headroom? |
| **Redis** | `used_memory`, `used_memory_peak` | Dataset/allocator đã chạm mức nào? |
| **Redis/OS** | `used_memory_rss`, container memory/cgroup peak | RSS có tiến sát giới hạn host không? |
| **Redis** | `mem_fragmentation_ratio` và allocator metrics | Memory ngoài giá trị cache có tăng? |
| **Redis** | `mem_not_counted_for_evict` và buffers | Eviction có che giấu buffer memory không? |
| **Redis** | `evicted_keys`, `expired_keys`, key count | Miss do thiếu RAM hay TTL? |
| **Redis Cluster** | Memory/QPS theo primary, slot distribution | Node tệ nhất có lớn hơn trung bình nhiều? |
| **Replication** | Replica lag, sync count, backlog/buffer | Có thêm memory khi failover/resync? |
| **Persistence** | RDB/AOF rewrite, COW/RSS peak nếu có | Background operation có vượt RAM? |
| **Cache app** | Admitted/rejected bytes, oversized entries | Admission có bảo vệ bộ nhớ? |
| **Cache app** | Hit rate theo size/heat bucket | Tăng RAM giúp key quan trọng hay key lạnh? |
| **Source DB** | QPS, p99 query, connection pool | Eviction làm tải nguồn tăng mức nào? |
| **Correctness** | Commit-to-visible, stale read, version gap | Tăng hit có làm dữ liệu cũ hơn? |

**Đo theo region, size bucket, instance và shard**, không tạo metric label theo mọi raw key hoặc user/tenant ID. Để tìm hot keys, dùng top-K/sampling có giới hạn và quy trình bảo vệ dữ liệu.

### Cần đo tổng thể, không chỉ `used_memory`

- Redis không bị eviction nhưng RSS gần giới hạn → rủi ro OOM ngoài cache budget.
- Redis còn RAM nhưng một shard nóng → p99 có thể tăng vì CPU/network chứ không phải thiếu memory.
- Redis RAM giảm do TTL ngắn → DB QPS có thể tăng và làm tổng chi phí đắt hơn.
- Caffeine L1 nhiều RAM nhưng không tạo hit → cache pollution và GC không có lợi ích.
- Hit rate cao, commit-to-visible xấu → cache sai mục tiêu tính đúng đắn.

## 23. Cảnh báo và ngưỡng: nhìn xu hướng thay vì một con số

Một hệ thống nên có **nhiều ngưỡng cảnh báo** theo từng loại rủi ro:

1. **Cache occupancy tiến gần target** kéo dài, đặc biệt ở primary có working set lớn nhất.
2. **RSS/cgroup memory peak** giảm headroom host dưới mức đã kiểm chứng trong stress test.
3. **Eviction rate tăng**, cùng lúc hit rate giảm và source QPS tăng.
4. **Memory growth slope** bất thường ở key count, floor/tombstone hoặc versioned namespace.
5. **L1 weight/heap/GC** tăng sau autoscale hoặc release.
6. **Replication lag hoặc buffer growth** cao, đe dọa headroom failover.
7. **p95/p99 API latency** tăng theo miss hoặc GC.
8. **Stale-read/commit-to-visible** vượt SLO dù hit rate vẫn đẹp.

Không nên đặt một ngưỡng chung “cảnh báo khi used_memory=80% RAM” rồi coi đó là toàn bộ capacity planning. **80% của maxmemory** khác với **80% RSS của container**; event fork, buffer và memory fragmentation có thể làm phần RAM vật lý còn trống thấp hơn dự kiến.

### Capacity runway

Nếu working set tăng theo thời gian, có thể ước lượng số ngày đến ngưỡng bằng:

\[
\text{RunwayDays}
\approx
\frac{B_{\text{threshold}}-B_{\text{current}}}
{\text{daily net growth}}
\]

Công thức chỉ hữu ích khi tăng trưởng tương đối ổn định; workload theo sự kiện/flash sale có thể khiến slope bình quân đánh lừa. Nên bổ sung **kịch bản đột biến** và ngưỡng hành động trước khi đầy.

## 24. Quy trình định cỡ an toàn theo từng bước

### Bước 1 — xác định SLO và ranh giới đúng đắn

Ghi rõ:

- Hit rate hợp lệ mục tiêu cho L1 và L2.
- API p95/p99 latency và DB QPS tối đa.
- Freshness SLO cho từng cache region.
- Quy định về dữ liệu nhạy cảm, tenant scope, negative caching.
- Behavior khi Redis/Caffeine/nguồn lỗi hoặc failover.

**Không tối ưu RAM trước khi biết điều gì là hit hợp lệ.** Dữ liệu quá hạn hoặc sai tenant không thể là phương án tối ưu.

### Bước 2 — đo phân bố kích thước và truy cập

Tập hợp:

- Tần suất GET/key và reuse per JVM/toàn cụm.
- Serialized bytes p50/p95/p99/max.
- Redis resident bytes qua sampling/`MEMORY USAGE`.
- Caffeine heap footprint/weights.
- Tần suất update/invalidate/expire.
- Số lượng key theo region/tenant tier, tránh PII.

### Bước 3 — tái hiện hit-rate curve theo dung lượng

Chạy trace hoặc canary với nhiều budget và eviction/admission policy tương ứng. Đo:

```text
Cache budget -> L1/L2 hit -> Redis/DB QPS -> API p99
             -> eviction -> memory/GC -> freshness
```

Chọn điểm mà việc tăng bộ nhớ còn **giảm đáng kể tải nguồn hoặc latency** và không vượt freshness.

### Bước 4 — thêm các khoản dự phòng có tên

Dự báo:

- Working set growth.
- Skew theo primary/instance.
- Overlap schema version và warming.
- Replica physical copies.
- Redis RSS/fragmentation/buffers/persistence.
- Redis failover/reshard.
- JVM heap/GC và object allocation peak.

Không coi một hệ số “headroom 30%” là thay thế cho việc định danh rủi ro.

### Bước 5 — kiểm nghiệm ở tải đỉnh

Thử cả workload ổn định và các sự kiện:

- 2–3 lần peak QPS theo dự báo.
- Cold start và rolling deploy.
- Key expiry/invalidation burst.
- Redis primary failover và reshard.
- Replica reconnect/full sync.
- Persistence rewrite nếu có dùng.
- Tăng key size do schema đổi.
- Một hot tenant hoặc một key rất nóng.

### Bước 6 — canary và theo dõi thực tế

So cùng một traffic representative với baseline. Không để hai version ứng dụng ghi **cùng namespace Redis bằng serializer/TTL khác nhau** mà không có kế hoạch migration. Đo trước/sau cho memory, hit rate, QPS, p99 và độ mới.

## 25. Runbook khi bộ nhớ cache tiến sát giới hạn

Khi Redis `used_memory` hoặc RSS tăng gần ngưỡng, **không lập tức tăng TTL hoặc `FLUSHALL`**. Hãy phân loại nguyên nhân:

| Dấu hiệu | Nguyên nhân nghi vấn | Hành động nên xem xét |
| --- | --- | --- |
| Key count tăng đều, hit không tăng | Cache pollution, nhiều filter/key âm | Giảm admission, rút TTL phù hợp, giới hạn cardinality |
| Payload p99 tăng sau deploy | DTO thêm trường/serialize khác | Projection, size cap, schema/version và rollback |
| RSS tăng mạnh, used_memory ít đổi | Buffer/fragmentation/fork/COW | Kiểm tra OS, persistence, replica/client metrics |
| Một primary gần đầy, primary khác dư | Slot/data skew | Phân tích slot/tenant, reshard có kiểm soát |
| Eviction cao, DB QPS tăng | Working set vượt budget | Tối ưu admission, thêm RAM/shard nếu có lợi ích |
| L1 heap tăng, GC p99 tăng | Value lớn hoặc weight đánh giá thấp | Hạ per-entry cap, tune L1, đo heap thực |
| Tăng số floor/tombstone | Metadata consistency giữ quá lâu | Rà retention có căn cứ, không xóa phá fencing |
| Nhiều version key cùng tồn tại | Rolling deployment/schema migration | Cleanup version cũ theo kế hoạch |
| Redis outage làm DB tăng tải | Fallback thiếu giới hạn | Bật bulkhead/single-flight/rate limit/degrade |
| Hit cao nhưng freshness SLO sai | TTL/invalidation quá chậm | Chỉnh consistency, không chỉ điều chỉnh RAM |

### Thứ tự xử lý an toàn

1. **Xác minh giới hạn đang tiến tới:** `maxmemory`, RSS/container hay JVM heap?
2. **Xác định bytes đến từ đâu:** payload, key overhead, replica/persistence buffer, floor/tombstone hay bản schema cũ?
3. **Bảo vệ nguồn dữ liệu:** không để eviction/miss storm làm DB quá tải.
4. **Chọn biện pháp ít rủi ro:** giảm cache pollution, giới hạn value lớn, scale/reshard hoặc tăng budget theo dữ liệu.
5. **Giữ freshness/authorization:** không lưu dữ liệu trái policy hoặc dùng stale vượt deadline để tiết kiệm miss.
6. **Đo hậu quả:** hit rate, DB QPS, p99, eviction và commit-to-visible.
7. **Cập nhật kế hoạch dung lượng:** ghi lại nguyên nhân và headroom thực cần thiết cho lần sau.

**Xóa hàng loạt key** có thể giải phóng RAM nhanh nhưng tạo một đợt cold miss cực lớn. Chỉ dùng khi có runbook, nguồn đủ năng lực hoặc các hàng rào tải phù hợp.

## 26. Bài tập định lượng: catalog có Redis Cluster và Caffeine

Một hệ thống giả định có:

```text
API: 24 JVM
Caffeine L1 budget: 64 MiB weight/JVM
Redis L2: 2 primary + 1 replica/primary
PostgreSQL: nguồn có thẩm quyền

Working set cần đồng thời giữ ở Redis (từ trace):
  400.000 key × 0,5 KiB/value
  500.000 key × 2 KiB/value
  100.000 key × 8 KiB/value

Overhead cư trú trung bình từ phép đo mẫu:
  200 byte/key

Dự báo:
  Working set tăng 25%
  Primary giữ nhiều nhất có 1,4 lần bytes so với chia đều
  Target cache utilization của primary nóng nhất: 80%

Vận hành:
  Có rolling deployment đổi schema v3 -> v4
  Redis có thể chạy persistence/rewrite và replication
  Một hot key có thể nhận 10.000 GET/s
  Freshness: giá hiển thị phản ánh thay đổi trong giới hạn nghiệp vụ
```

### Câu hỏi

1. Tính serialized value bytes của ba nhóm, đơn vị MiB/GiB.
2. Với 200 byte overhead/key, tổng working set của Redis L2 là bao nhiêu GiB?
3. Sau dự báo tăng 25%, tổng bytes cần giữ là bao nhiêu?
4. Với hai primary chia đều, primary trung bình cần bao nhiêu GiB? Nếu primary lớn nhất có 1,4 lần, cần bao nhiêu?
5. Với target utilization 80%, cache budget tối thiểu trên primary nóng nhất **xấp xỉ** bao nhiêu GiB?
6. Có thể đặt RAM host đúng bằng con số câu 5 không? Hãy liệt kê ít nhất bốn khoản dự phòng bên ngoài budget cache.
7. Với một replica/primary, vì sao **tổng footprint dữ liệu vật lý** lớn hơn working set logic? Replica có cần đủ RAM khi được promote không?
8. Nếu v3 và v4 cùng tồn tại khi rolling deploy, phương án nào làm tăng peak memory? Làm sao kiểm soát retention?
9. Một value 8 KiB được đọc 1 lần/ngày và một value 1 KiB được đọc 500 lần/giây: key nào đáng được ưu tiên L1? Cần kiểm tra yếu tố gì thêm?
10. Nếu Redis gần đầy, có thể hạ TTL xuống 1 giây để giảm RAM không? Hệ quả với DB QPS và freshness là gì?
11. Nếu một primary chưa đầy RAM nhưng p99 GET tăng vì hot key, thêm memory có chắc giải quyết vấn đề không?
12. Khi `used_memory` chỉ 70% maxmemory nhưng RSS tiến sát cgroup limit, nên điều tra những gì?
13. Nếu cache miss burst sau invalidation, nguồn chỉ chịu 200 load/s, biện pháp nào không phụ thuộc vào việc mua thêm RAM?
14. Những metric/test nào chứng minh dung lượng đề xuất đáp ứng cả **hiệu năng, chi phí và độ mới**?

### Hướng giải có số

**Working set ban đầu:**

\[
B_{\text{payload}}\approx1.953{,}12\ \text{MiB}
\]

\[
B_{\text{overhead}}\approx190{,}73\ \text{MiB}
\]

\[
B_{\text{working}}\approx2.143{,}85\ \text{MiB}
\approx2{,}09\ \text{GiB}
\]

Sau tăng trưởng 25%:

\[
B_{\text{growth}}\approx2{,}62\ \text{GiB}
\]

Hai primary chia đều: khoảng \(2{,}62/2=1{,}31\) GiB mỗi primary. Hottest primary với lệch 1,4 lần: khoảng \(1{,}31\times1{,}4=1{,}83\) GiB. Ở 80% target utilization, ngân sách cache cần khoảng \(1{,}83/0{,}8\approx2{,}29\) GiB cho node nóng nhất, **chưa phải host RAM**.

**Replica** giữ bản sao dữ liệu của primary; nếu có một replica cho mỗi primary, cần tính thêm gần một bản sao working set trên các replica và headroom tương ứng.

**Caffeine L1** chọn theo reuse per JVM, kích thước object thật và hạn mức heap. Nhóm key nóng, nhỏ thường đáng ưu tiên hơn key lớn/lạnh. Không nhân toàn bộ Redis L2 sang 24 JVM.

**Trường hợp lỗi:** nếu Redis outage, giới hạn source loads, single-flight, timeout và fallback theo policy. Nếu hot key gây nghẽn network/CPU, local L1 hoặc giảm payload có thể hiệu quả hơn tăng RAM Redis.

### Checklist triển khai

- [ ] Đã định nghĩa working set theo cửa sổ truy cập, reuse và SLO; không lấy tổng row count DB.
- [ ] Có phân bố p50/p95/p99/max serialized bytes và ước lượng overhead/key.
- [ ] Đã đo hit-rate curve theo memory budget và chính sách eviction thực tế.
- [ ] Có ngân sách Redis cache tách khỏi RAM host/container và các buffer/persistence.
- [ ] Có dự phòng tăng trưởng, skew, replication, reshard, failover, schema version overlap và warmup.
- [ ] Đã size theo Redis primary lớn nhất, không chỉ trung bình toàn cụm.
- [ ] Caffeine `maximumWeight` không bị nhầm với giới hạn heap cứng; đã đo GC.
- [ ] Có admission cho key lạnh/lớn, negative cache và giới hạn cardinality.
- [ ] TTL/invalidation/version guard không bị hy sinh để đạt hit rate.
- [ ] Có backpressure/single-flight khi eviction hoặc outage làm nguồn tăng tải.
- [ ] Đã diễn tập peak RSS/COW, Redis failover, rolling deploy và cold start.
- [ ] Theo dõi eviction, RSS, buffers, DB QPS, API p99 và commit-to-visible.
- [ ] Có canary/rollback và chu kỳ capacity review theo tốc độ tăng working set.

## Kết luận

**Định cỡ bộ nhớ cache nên bắt đầu từ tập dữ liệu thực sự được truy cập lại để đáp ứng mục tiêu hiệu năng, không bắt đầu từ tổng số hàng trong database hoặc một giá trị “RAM trung bình”.** Với mỗi tầng, cần biết **số entry cần giữ đồng thời, phân bố kích thước value và key overhead, tần suất reuse, TTL/eviction và chi phí cache miss**. Caffeine L1 cần ngân sách **heap và bản sao theo JVM**, còn Redis L2 cần ngân sách **per-primary theo phân bố slot và giá trị thực**, cộng chi phí replication và RAM ngoài `maxmemory`.

**Headroom phải được đặt tên và kiểm nghiệm**: tăng trưởng, primary skew, schema version overlap, warmup, fork/copy-on-write, buffer, fragmentation, resharding và failover. Thêm bộ nhớ chỉ có giá trị khi làm giảm **source QPS, latency hoặc rủi ro hết dung lượng** đủ nhiều so với chi phí, mà **không làm sai freshness hay phân quyền**. Capacity planning đáng tin là một chu trình đo **working set → mô phỏng hit-rate theo bytes → chọn budget → kiểm tra đỉnh tải/sự cố → đo lại và điều chỉnh**, chứ không chỉ chỉnh `maxmemory` cho đến khi biểu đồ “hết đỏ”.
