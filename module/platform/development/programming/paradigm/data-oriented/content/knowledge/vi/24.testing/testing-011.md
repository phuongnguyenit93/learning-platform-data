# Giữ dữ liệu thử sát với phân bố và mẫu truy cập thực tế

> **Chương:** Kiểm thử  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Chủ đề:** Thiết kế dữ liệu thử và workload mô phỏng đúng những đặc điểm quyết định tính đúng đắn, tính cục bộ bộ nhớ và hiệu năng: kích thước, phân bố, tương quan, khóa nóng, nhịp thời gian, thao tác đọc/ghi và quyền sở hữu.

Một benchmark dùng một triệu entity có thể trông rất “lớn”, nhưng vẫn đánh lừa chúng ta. Ví dụ, dữ liệu thử được tạo bằng cách đặt các entity liên tục trong mảng và đọc lần lượt từ đầu đến cuối. Khi chạy thật, hệ thống lại dành phần lớn lượt truy cập cho một nhóm entity nhỏ, xen kẽ những cú quét theo batch và thao tác thêm/xóa component trong ECS. Kết quả benchmark tuần tự có thể cho thấy SoA nhanh vượt trội, trong khi ứng dụng production còn bị ảnh hưởng bởi cache misses, nhánh rẽ, tranh chấp khóa nóng, GC và truy vấn database.

Ngược lại, tạo mỗi ID bằng random độc lập cũng không chắc “thực tế” hơn: thế giới thật thường có **độ lệch (skew)**, **tương quan giữa các field**, **tính cục bộ theo thời gian (temporal locality)**, các khoảng cao điểm và những trạng thái hiếm nhưng ảnh hưởng mạnh đến thuật toán.

Bài học tập trung vào một nguyên tắc:

> **Dữ liệu thử đủ đại diện khi nó giữ những đặc điểm có ảnh hưởng đến hành vi cần đánh giá — không phải khi nó trông giống dữ liệu thật bằng mắt thường.**

Với **DATA_ORIENTED_PROGRAMMING**, nguyên tắc này đặc biệt quan trọng vì lựa chọn giữa object graph, AoS, SoA, ECS, xử lý theo lô và SIMD phụ thuộc trực tiếp vào **phần dữ liệu nào được đọc/ghi, với tần suất nào, ở vị trí nào, trong khoảng thời gian nào**. Giữ hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi và tách phép tính khỏi biểu diễn chỉ có giá trị khi kiểm thử được cả ngữ nghĩa lẫn workload thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dữ liệu chức năng** (functional fixtures), **dữ liệu thử hiệu năng** và **workload truy cập**.
2. Nhận diện các biến quyết định tính đại diện: volume, cardinality, marginals, joint distributions, key skew, payload size, nullability, thời gian và thứ tự thao tác.
3. Giải thích vì sao `uniform random`, `all active`, `all contiguous` hoặc một kích thước cố định có thể dẫn tới kết luận sai.
4. Thiết kế tập dữ liệu với **khóa nóng/lạnh** và **tương quan giữa trạng thái, khóa và cường độ truy cập**.
5. Đánh giá working set, độ trễ tái sử dụng, spatial/temporal locality, stride và tỷ lệ scan so với random lookup.
6. Tạo generator có seed xác định để có thể tái hiện lỗi và so sánh benchmark công bằng.
7. Xây **workload fingerprint** từ metrics phân bố, thao tác và kết quả, không chỉ ghi mỗi số record.
8. Kiểm thử SoA/ECS/SIMD với tỷ lệ component, active mask, kích thước chunk và các đuôi không chia hết vector width.
9. Xây workload database có selectivity, join multiplicity, cache hit, khóa nóng và concurrency gần điều kiện thực.
10. Tách **kiểm thử bất biến** khỏi **benchmark hiệu năng** mà vẫn dùng chung profile dữ liệu.
11. So sánh output và confidence của nhiều phương án trong cùng một workload, không suy ra chân lý từ một lần đo.
12. Duy trì hồ sơ workload khi dữ liệu và hành vi production thay đổi, có quy tắc riêng về quyền riêng tư và dữ liệu nhạy cảm.

## 2. Dữ liệu có “giống” không: phải hỏi giống điều gì

Một fixture đơn giản:

```typescript
const users = [
  { id: 1, active: true, score: 10 },
  { id: 2, active: true, score: 20 },
  { id: 3, active: true, score: 30 },
];
```

đủ để kiểm tra một số phép biến đổi: score được cộng đúng, ID không đổi, active filtering hoạt động. Nhưng nó **không** chứng minh một thuật toán sẽ chạy tốt với một triệu users khi:

- Phần lớn users chưa hoạt động.
- Một số ít users tạo phần lớn sự kiện.
- Trường score có nhiều giá trị zero, outlier hoặc ràng buộc đặc thù.
- Truy cập theo thời gian có các đợt dồn vào một khóa.
- Mỗi event có payload size khác nhau nhiều bậc.
- Nhiều worker cùng cập nhật resource chung.
- Các user records không nằm gần nhau trong bộ nhớ.

**Dữ liệu giống về schema không đồng nghĩa giống về workload.**

### 2.1. Ba khái niệm cần tách

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Dataset** | Trạng thái dữ liệu có thể được đọc/ghi | 100.000 entity có Position, Velocity và Active |
| **Operation stream** | Trình tự thao tác chạy trên dataset | 1 triệu thao tác lookup/update trong 10 giây |
| **Execution context** | Môi trường và điều kiện xử lý | 8 workers, cache, memory pressure, DB latency, GC |

Cùng dataset có thể cho kết quả rất khác nếu chạy một vòng scan tuần tự so với một triệu random lookups. Cùng operation stream cũng có thể khác khi chạy trên bộ dữ liệu 100 MB so với 10 GB hoặc đổi mức song song.

### 2.2. Hai hướng đánh giá

**Functional correctness** hỏi: “Với dữ liệu đầu vào này, phép tính có giữ bất biến và tạo đúng output không?”

**Workload realism/performance** hỏi: “Đầu vào và thứ tự truy cập có đại diện cho các giới hạn làm thuật toán nhanh/chậm hoặc gây tranh chấp trong vận hành thực tế không?”

Cần cả hai. Workload sát thực tế nhưng không có oracle về kết quả có thể đo rất nhanh một thuật toán sai; fixture đúng nhưng quá đơn giản có thể bỏ sót suy giảm hiệu năng nghiêm trọng.

## 3. Bản đồ độ trung thực của workload

Ta có thể lập một **workload profile** trước khi viết generator.

| Trục | Cần mô tả | Ví dụ minh họa, không phải số liệu đo |
| --- | --- | --- |
| **Volume** | Record/byte, mỗi request và toàn hệ | 100.000 entity, 1 triệu operations |
| **Cardinality** | Số khóa khác nhau, tỷ lệ lặp | 500 product IDs có 70% request |
| **Marginal distribution** | Phân bố của từng trường | 5% payload trên 64 KiB |
| **Joint distribution** | Tương quan giữa các trường | Khóa nóng có active probability cao |
| **Key popularity** | Nhóm hot/cold, Zipf-like skew | 1% entity nhận 80% lượt đọc |
| **Temporal locality** | Lượt truy cập có quay lại khóa mới đọc? | 60% lần tiếp theo truy cập cùng user |
| **Spatial locality** | Các địa chỉ/row tiếp cận gần nhau? | Quét chunk liên tiếp 1024 rows |
| **Operation mix** | Read/write/scan/delete/insert | 70% read, 25% update, 5% mutation |
| **Burstiness** | Tốc độ có tăng đột biến không? | 10 lần tải nền trong peak 30 giây |
| **Concurrency** | Số worker, partition, conflict | 8 workers, một số khóa dùng chung |
| **Lifecycle** | TTL, object churn, entity move | 15% entity thay archetype mỗi phút |
| **Invalid/edge data** | Null, missing, trùng, outlier | 0,1% invalid records ở biên |
| **Environment** | Runtime/CPU/DB/index/cache | Heap budget, NIC, ổ đĩa, JIT warm-up |

Không cần mô phỏng **mọi** đặc điểm trong **mọi** bài test. Phải ưu tiên những trục ảnh hưởng trực tiếp tới thuật toán và mục tiêu đo.

### 3.1. Bộ dữ liệu thử cần có “hộ chiếu”

Mỗi lần chạy nên ghi tối thiểu:

```yaml
profileId: hot-entities-demo-v1
datasetVersion: 1
generatorVersion: 1
seed: 123456789
entityCount: 100000
operationCount: 1000000
hotEntityFraction: 0.01
hotTrafficFraction: 0.80
activeProbabilityHot: 0.90
activeProbabilityCold: 0.20
# Những giá trị này là GIẢ ĐỊNH DEMO, không phải production.
```

Không cần lưu “đầu vào ngẫu nhiên” thành một tập data khổng lồ nếu seed, generator version và profile đủ để tái tạo; nhưng **seed đơn độc không đủ** nếu generator algorithm/logic thay đổi giữa các bản. Ngoài ra cần lưu hash/checksum của artifact dữ liệu nếu muốn kiểm tra tái tạo byte-for-byte.

## 4. Phân bố đều thường là một giả định mạnh, không phải trạng thái trung tính

Giả sử có \(N=100\,000\) entity và \(M=1\,000\,000\) operations.

**Workload đều:** mỗi lần chọn một entity bất kỳ với xác suất tương tự. Trung bình một entity nhận khoảng 10 operations.

**Workload lệch:** một tập \(H=1\,000\) entity (1%) nhận 80% lượt truy cập. Trung bình mỗi entity nóng nhận \(800\,000/1\,000=800\) operations; 99.000 entity còn lại chia 200.000 operations, khoảng 2 lượt/entity.

Cùng \(N\) và \(M\), nhưng:

- Cùng một số cache lines của nhóm nóng được tái sử dụng thường xuyên hơn.
- Những counters/locks gắn với khóa nóng có thể thành điểm tranh chấp.
- Lựa chọn cấu trúc index và cache có kết quả khác.
- Load balancing theo số entity có thể rất lệch so với load balancing theo số operations.
- Tỷ lệ active thực sự **trong tập các operation** có thể rất khác tỷ lệ active trong dataset.

### 4.1. “1% tạo 80%” chỉ là một ví dụ, không phải quy luật

Các phân bố thực có thể:

- Gần đều.
- Có một hoặc vài hot keys.
- Lệch theo nhóm sản phẩm/tenant.
- Có đuôi dài (*long tail*).
- Gần Zipf theo hạng trong một khoảng nhưng không hoàn toàn tuân Zipf.
- Chuyển từ một hot set này sang hot set khác theo thời gian.

Một generator hot/cold hai nhóm là **mô hình tối giản**. Đừng gọi nó là “Zipf thực tế” nếu nó chỉ chọn đồng đều trong hai nhóm.

### 4.2. Hot entities không nhất thiết nằm ở đầu mảng

Nếu generator luôn gán entity ID 0..999 là nhóm nóng và thuật toán dùng ID làm index, nó có thể vô tình cho nhóm nóng **spatial locality rất tốt**. Trong production, hot keys có thể phân bố khắp các chunk/archetype hoặc gắn với hash table riêng.

Vì vậy cần ít nhất hai biến thể:

- **Clustered hot set:** ID nóng nằm gần nhau.
- **Scattered hot set:** ID nóng được rải theo permutation xác định.

Giữ cùng **popularity distribution** để cô lập hiệu ứng bố trí bộ nhớ.

## 5. Marginal distribution và joint distribution không thay thế nhau

Một lỗi tinh vi là generator giữ đúng tỷ lệ của từng field riêng lẻ nhưng **phá tương quan**.

Ví dụ dữ liệu thực được mô hình hóa:

\[
P(active\mid hot)=0.90,\qquad
P(active\mid cold)=0.20.
\]

Nếu 1% entity là hot, tỷ lệ active trung bình theo **entity** là:

\[
0.01\times0.90 + 0.99\times0.20 = 0.207.
\]

Tức khoảng **20,7% entity active** trong kỳ vọng của ví dụ.

Nhưng nếu 80% **operations** hướng vào nhóm hot:

\[
P(active\mid access)
\approx 0.80\times0.90+0.20\times0.20=0.76.
\]

Tức khoảng **76% lượt truy cập** gặp active entity trong kỳ vọng, dù chỉ khoảng 20,7% entity active.

Nếu test generator tạo 20,7% active **độc lập với độ nóng**, nhánh `if(active)` chỉ được đi vào khoảng 20,7% trong cả dữ liệu và operation stream. Nó đã làm sai đáng kể *branch mix* của workload.

**Đây chính là kiểu sai lệch có thể đảo kết luận giữa các layout hoặc các cách giảm nhánh.**

### 5.1. Các tương quan thường quan trọng

- Khóa nóng thường có payload nhỏ hay lớn?
- Các account giao dịch nhiều có nhiều trạng thái đặc biệt không?
- Dòng có `NULL` thường nằm trong phân nhóm hoặc phiên bản schema nào?
- Một entity có component Velocity có đồng thời có Health hoặc Render không?
- Những đơn nhiều lines có thường thuộc tenant lớn không?
- Trạng thái “PAID” tương quan với ngày tạo, số lượng và tiền?
- Sự kiện update có khả năng liên tiếp trên cùng khóa cao hơn read không?

Không thể tái tạo các hành vi này chỉ bằng việc lấy từng field từ một generator random độc lập.

### 5.2. Không biến tương quan quan sát được thành quy luật nghiệp vụ

Một profile workload có thể cho biết \(P(active\mid hot)\) quan sát được trong một khoảng, nhưng không có nghĩa **mọi entity nóng về mặt nghiệp vụ phải active**. Dùng phân bố để kiểm thử hiệu năng; dùng validation/domain contract để định nghĩa dữ liệu *hợp lệ*.

## 6. Phân bố đuôi dài, outlier và cardinality

Chỉ dùng average rất dễ che đuôi phân bố.

Ví dụ payload size:

```text
90% messages:  0.5–2 KiB
9% messages:   2–64 KiB
1% messages:  64 KiB–1 MiB
```

Một generator tạo mọi message đúng **12 KiB** có thể có average xấp xỉ một tập khác, nhưng:

- Không tạo allocation spikes.
- Không tạo buffer vượt cache.
- Không thử serialization chunk size và limits.
- Không kiểm tra slow requests ở p99.
- Không phát hiện size-dependent algorithmic path.

### 6.1. Cần có phân vị, không chỉ mean

Các thống kê phù hợp có thể gồm:

- Min, max và count.
- Mean và median.
- p50, p90, p95, p99, p99.9 tùy số mẫu.
- Tỷ lệ vượt các ngưỡng quan trọng.
- Số giá trị duy nhất (*cardinality*).
- Frequency của null/empty/outlier.
- Phân bố có điều kiện theo tenant, loại operation, phiên bản schema.

Phân vị có cách ước lượng khác nhau giữa thư viện. Khi so với production, phải dùng cùng định nghĩa hoặc ghi rõ phương pháp.

### 6.2. Các nhóm hiếm có thể quyết định chi phí

Một branch xử lý loại event chiếm 0,1% có thể cấp phát rất nhiều object, gây GC pause hoặc mở một query đắt. Nếu chỉ benchmark 1.000 events, kỳ vọng một event hiếm có thể chưa đủ để đo ổn định. Cần:

- Representative mix để tính hiệu năng toàn hệ.
- **Stratified test** tăng có chủ ý những trường hợp hiếm để kiểm tra correctness/latency riêng.
- Sau đó cân bằng lại theo tỷ trọng thật khi dự báo tải toàn hệ.

Không trộn kết quả stratified over-sampling với tỷ lệ production mà không trọng số.

## 7. Thời gian là một chiều của dữ liệu thử

Một list các ID không mô tả **thứ tự** chúng được truy cập.

Ví dụ hai dãy có cùng histogram:

```text
Sequence A:
A A A A B B B B C C C C

Sequence B:
A B C A B C A B C A B C
```

Tần suất A/B/C giống nhau, nhưng **reuse distance** khác. Với một cache nhỏ, chuỗi A thường dễ giữ key hiện tại hơn; chuỗi B có thể cần cả ba keys nếu muốn hit rate tương tự.

### 7.1. Temporal locality

**Temporal locality** là xu hướng dùng lại dữ liệu đã truy cập gần đây. Có thể mô tả qua:

- Tỷ lệ consecutive accesses trỏ cùng key.
- Khoảng cách theo số operations giữa hai lần truy cập cùng key.
- Working set gồm bao nhiêu distinct keys trong cửa sổ 1.000/10.000 operations.
- Cache hit rate đo theo cấu hình cache cụ thể.
- Thời gian sống của hot set.

Các chỉ số này khác với việc “bao nhiêu % traffic là hot”, vì cùng tỷ lệ hot nhưng trộn thứ tự khác có thể cho hit/miss khác.

### 7.2. Bursts và autocorrelation

Một workload có tốc độ trung bình 1.000 ops/s có thể:

- Đều 1.000 ops/s mỗi giây.
- Xen kẽ 9 giây 100 ops/s với 1 giây 9.100 ops/s.
- Có peak theo giờ/ngày.
- Có đợt retry dồn khi upstream timeout.

Các kiểu này có **queueing và p99 latency khác nhau**, dù average bằng nhau.

Nếu benchmark chỉ chạy ở QPS trung bình, không thể dự báo tác động của burst lên:

- Connection pool/DB queue.
- Worker scheduling và load imbalance.
- Object allocation rate/GC.
- Memory pressure/backpressure.
- Lock/atomic contention.
- Batch formation và cache warming.

## 8. Reuse distance và working set

Gọi *working set* trong một cửa sổ thao tác là số lượng và lượng byte dữ liệu khác nhau thực sự bị truy cập, bao gồm những index, metadata và cấu trúc phụ cần thiết.

Ví dụ một SoA có:

```text
entity ID: 4 byte
x, y:     8 byte
vx, vy:   8 byte
active:   1 byte
----------------
payload khoảng 21 byte/entity,
chưa tính headers, alignment, index và cache metadata.
```

Nếu chỉ quét `x`, `vx` và `active`, payload thuộc các cột cần đọc khoảng 9 byte/entity trong mô hình; cache lines thực có thể chứa thêm những giá trị sát cạnh.

Nếu có 1.000 entity nóng, payload 21 KB cho toàn bộ các cột trong giả định, nhưng 1 triệu entity là 21 MB. CPU cache có thể xử lý rất khác; **không được coi các ngưỡng cache L1/L2/LLC là đơn vị chứa hữu dụng toàn bộ 100% theo một phép cộng đơn giản**. Associativity, các dữ liệu khác đang sống, TLB, prefetch và topology có ảnh hưởng.

### 8.1. Working set khác tổng dataset

Một triệu entity có thể tồn tại trong RAM, nhưng 80% lượt truy cập chỉ chạm một phần nhỏ. Ngược lại, một vòng full scan mỗi frame làm working set của frame lớn gần cả dataset, dù các operation random khác chỉ chạm hot set.

**Phải kiểm thử phối hợp giữa random hot-key lookups và full/chunk scans** nếu ứng dụng có cả hai.

### 8.2. Reuse distance khác địa chỉ nhảy

- *Reuse distance:* bao nhiêu dữ liệu khác được truy cập kể từ lần trước dùng một key/cache line.
- *Spatial distance/stride:* khoảng cách vị trí giữa hai lần truy cập liên tiếp.

Một dãy có bước nhảy lớn có thể vẫn dùng lặp 10 keys nóng. Một dãy tăng tuần tự có spatial locality tốt nhưng temporal reuse của cùng phần tử rất ít trong một pass. Chúng ảnh hưởng cache theo cơ chế khác.

## 9. Spatial locality: cùng thuật toán, thứ tự truy cập khác

Xét một mảng `Float32Array`:

```typescript
function scanSequential(x: Float32Array): number {
  let result = 0;
  for (let i = 0; i < x.length; i++) {
    result += x[i];
  }
  return result;
}

function scanByIndex(
  x: Float32Array,
  accessIndices: Uint32Array
): number {
  let result = 0;
  for (const id of accessIndices) {
    if (id >= x.length) {
      throw new RangeError("Index ngoài mảng");
    }
    result += x[id];
  }
  return result;
}
```

Hai hàm **không mặc định làm cùng lượng công việc**, vì `scanByIndex` có thể đọc lặp và số operations khác `x.length`. Muốn so locality công bằng, cần:

- Cùng số reads và phép toán có thể so sánh.
- Trình tự index đã được công bố.
- Cùng kích thước dataset và kiểu dữ liệu.
- Chấm đúng theo output kỳ vọng của mỗi stream.
- Tách overhead bounds checks/index decoding khỏi tác động locality nếu mục tiêu chỉ là cache.

Không thể lấy một benchmark tuần tự quét cả mảng để kết luận về workload random lookup.

### 9.1. Những chế độ truy cập cần kiểm tra

| Chế độ | Access indices | Dễ phát lộ |
| --- | --- | --- |
| Sequential | 0,1,2,... | Bandwidth/prefetch, scan throughput |
| Strided | 0,16,32,... | Cache line utilization, TLB |
| Random uniform | ID độc lập, đều | Cache/TLB misses với working set lớn |
| Hot/cold random | 80% vào hot set | Cache reuse và hash hot keys |
| Batched by key | Các ID cùng nhóm đi liền | Tính cục bộ sau sort/partition |
| Sliding window | ID gần window gần nhất | Temporal + spatial locality |
| Mixed scan/lookup | Full scan mỗi vài nghìn ops | Cache eviction và interference |

Một workload phải **mô tả tỷ lệ giữa các chế độ**, không chọn duy nhất kiểu dễ thắng benchmark.

## 10. Bố trí object và SoA phụ thuộc những cột thực sự được dùng

Một dataset logic gồm:

```typescript
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
  label: string;
}>;
```

Có thể biểu diễn bằng array of objects hoặc các cột SoA.

Nếu một kernel chỉ đọc `x` và `vx`, SoA có thể không cần đưa `label` và các field lạnh vào đường truy cập. Nếu một API cần serialize từng record đầy đủ, array of objects có thể tự nhiên hơn. Nếu cùng dữ liệu vừa được parse từ DB thành objects vừa pack sang SoA rồi project ra DTO ngay, chi phí copy có thể vượt lợi ích kernel.

### 10.1. Độ lệch dữ liệu ảnh hưởng hot columns

Các biến thể nên có:

- 100% entity active.
- 10% entity active **đều theo index**.
- 10% active **gom thành vùng**.
- Active correlated với hot keys hoặc component signature.
- Tỷ lệ field lạnh `label` dài/ngắn khác nhau.
- Nhiều entity có giá trị zero, vài entity có outliers.

Một benchmark chỉ dùng tất cả `active=true` loại bỏ nhánh và làm khác workload có bitmap/mask không đồng đều.

### 10.2. So sánh phải tính cả chuyển đổi representation

Báo cáo hiệu năng nên phân biệt:

\[
T_{\mathrm{end-to-end}}
=
T_{\mathrm{parse}}
+
T_{\mathrm{pack}}
+
F T_{\mathrm{kernel}}
+
T_{\mathrm{project}}.
\]

Nếu SoA nhanh hơn 30% trong kernel nhưng có chi phí pack/project lớn, chỉ khi cùng layout được tái sử dụng đủ lượt \(F\) mới có khả năng thắng end-to-end.

## 11. ECS: component signatures là một phân bố, không phải vài ví dụ thủ công

Một ECS lưu entity theo component/archetype có thể có profile:

```text
Archetype A: Position + Velocity           55% entities
Archetype B: Position + Render            25%
Archetype C: Position + Velocity + Health 15%
Archetype D: Other                         5%
```

Nhưng distribution theo **số entity** chưa đủ. Cần thêm:

- Bao nhiêu entity trong mỗi chunk?
- Kích thước component và mức occupancy/padding?
- System nào đọc/ghi archetype nào và tần suất?
- Các entity hot nằm trong archetype nào?
- Tỷ lệ spawn/despawn và add/remove component?
- Thời điểm structural changes diễn ra so với system updates?
- Chunk có bị churn/fragmentation theo thời gian không?
- Có bao nhiêu worker xử lý các chunk khác nhau?

### 11.1. Một fixture ECS “100% có đủ component” dễ làm sai đánh giá

Nếu mọi entity đều có Position+Velocity+Health, một system chỉ duyệt duy nhất archetype dày đặc. Trong thực tế, nhiều archetype và sparse components có thể làm:

- Nhiều chunk nhỏ với occupancy thấp.
- Scheduler phải duyệt/filter archetypes.
- Cần di chuyển entity khi signature thay đổi.
- Mapping `entityId → archetype/chunk/row` cần cập nhật.
- Cache working set phức tạp hơn.

### 11.2. Bảo toàn identity khi phát sinh test churn

Khi swap-and-pop một row:

```text
Before: chunk [E1,E2,E3,E4]
Remove E2
After:  chunk [E1,E4,E3]
```

Các cột Position/Velocity/Health phải được chuyển đồng bộ và location mapping của E4 phải đổi sang row 1. Entity ID E4 **không biến thành E2**. Generator/test nên tạo chuỗi add/remove thực có cả trường hợp swap vào giữa chunk, không chỉ thêm ở cuối.

### 11.3. Workload ECS cần hai loại thử nghiệm

- **Static phase:** layout ổn định, benchmark kernel theo chunk, SIMD và locality.
- **Dynamic lifecycle:** nhiều frame có spawn, despawn, add/remove component, structural barriers và serialization snapshot.

Chỉ đo static kernel không đủ kết luận toàn bộ ECS engine có lợi.

## 12. SIMD, nhánh và tail: phân bố quyết định đường chạy

SIMD xử lý nhiều lane dữ liệu trong một thao tác phần cứng, khi phần cứng/compiler/API hỗ trợ. Tốc độ còn phụ thuộc:

- Tỷ lệ lane active.
- Dữ liệu có liên tiếp/aligned với kiểu truy cập cần thiết không?
- Các lane có rẽ nhánh khác nhau không?
- Kích thước dữ liệu có là bội của vector width không?
- Tail/edge cases được xử lý ra sao?
- Độ rộng số và precision được bảo toàn không?
- Có nhiều gather/scatter tới địa chỉ ngẫu nhiên không?
- Việc tạo mask có tốn nhiều hơn lợi ích không?

### 12.1. Ba profile active cùng tỷ lệ

Giả sử cùng 50% active:

```text
Pattern 1: 1111111100000000  (grouped)
Pattern 2: 1010101010101010  (alternating)
Pattern 3: 1100011010010110  (scattered)
```

Các pattern có cùng số bit active nhưng khác branch predictability, số mask transitions và khả năng gom lane theo chunk.

**Test đủ cả ba**, thay vì chỉ tạo `i % 2 === 0` rồi xem nó là phân bố đại diện.

### 12.2. Kích thước không chia hết độ rộng vector

Nếu vector width là \(W\), test:

- \(N=0\), \(N=1\), \(N<W\).
- \(N=W-1\), \(N=W\), \(N=W+1\).
- \(N=kW-1\), \(kW\), \(kW+1\).
- \(N\) rất lớn, nhưng cũng có nhiều chunks ngắn.

Chúng giúp bắt lỗi tail, overread/overwrite và sai index. **Performance benchmark** có thể chủ yếu đo kích thước phổ biến, nhưng **correctness test** phải có các biên này.

## 13. Concurrency: độ lệch khóa và false sharing

Một workload 8 workers, mỗi worker ghi vùng riêng, thường có thể chạy không mutex trong hot loop nếu quyền sở hữu đúng. Nhưng production có thể có một số thao tác cập nhật cùng key/row/cache line.

Cần mô tả:

- Tỷ lệ read:write và read-modify-write.
- Xác suất nhiều worker chọn cùng key.
- Phân vùng theo key/ID/chunk hay dynamic claiming.
- Tỷ lệ truy cập resource chung (counter, queue, index).
- False sharing giữa những vị trí logic độc lập.
- Thời gian barrier/merge và mức lệch công việc.
- Tỷ lệ retry và worker failure.

### 13.1. Dữ liệu đều có thể che contention

Trong 1 triệu operations chia 8 workers, nếu mọi worker đều chọn khóa gần đều trong một triệu keys, đụng độ thường hiếm hơn so với việc 80% traffic dồn vào 100 keys.

Không được dùng benchmark uniform để kết luận một `AtomicInteger`, mutex hoặc shared counter sẽ không nghẽn trong workload skewed.

### 13.2. False sharing không phải data race

Hai worker ghi hai giá trị trên cùng cache line có thể có false sharing (coherence overhead) dù không ghi cùng một ô. Nếu hai worker ghi cùng ô thiếu đồng bộ, vấn đề là data race/logic race tùy mô hình ngôn ngữ.

Một test cần vừa chứng minh **tính đúng đắn của phân quyền** vừa đo hiệu năng cache coherence. Không dùng padding như giải pháp thay thế ownership.

## 14. Database workload: cardinality, selectivity và join fanout

Một truy vấn được đo trên dữ liệu toàn bộ khóa duy nhất có thể dùng plan rất khác với production có nhiều bản ghi cùng khóa.

Ví dụ bảng orders và lines:

```text
Production-like profile (giả định):
  1% customers chứa 30% orders
  90% orders có 1–3 lines
  9% orders có 4–20 lines
  1% orders có hơn 20 lines
  Phần lớn orders mới tập trung ở 7 ngày gần nhất
```

Một generator tạo chính xác 2 lines/order và 10 orders/customer không có:

- Join skew và fanout dài.
- Nhiều groups nhỏ và vài groups rất lớn.
- Index hot ranges cho thời gian mới.
- Selectivity thay đổi theo tenant.
- Những truy vấn hash/sort spill ở nhóm có quá nhiều rows.

### 14.1. Thử nhiều selectivity, không chỉ một query parameter

| Bộ thử | Tỷ lệ rows sau filter (minh họa) | Loại plan có thể xuất hiện |
| --- | ---: | --- |
| Tenant hiếm, time window nhỏ | 0,01% | Index/range access có thể hiệu quả |
| Tenant trung bình | 5% | Nhiều lựa chọn cost-dependent |
| Tenant rất lớn, time window dài | 80% | Scan/parallel plan có thể hợp lý |

Không tự khẳng định DB chắc chắn chọn plan nào; hãy kiểm tra `EXPLAIN (ANALYZE, BUFFERS)` ở môi trường test, với dữ liệu có phân bố đại diện.

### 14.2. Những tương quan DB quan trọng

- `tenant_id` và số order không độc lập.
- `status` và `created_at` thường không độc lập.
- `customer_id` và line count có thể lệch theo nhóm.
- Một SKU nóng có thể xuất hiện trong nhiều orders lớn.
- Cardinality của `JOIN` phụ thuộc uniqueness và foreign keys.

Nếu sinh mọi cột độc lập, thống kê query planner và cardinality estimate có thể rất khác thực tế, dù số row tổng đúng.

### 14.3. Tránh tạo dữ liệu lỗi không có chủ ý

Một generator workload “thực tế” không có nghĩa tạo foreign keys ngẫu nhiên không tồn tại. Lỗi referential integrity nên là **một tập negative tests có nhãn**; workload hiệu năng hợp lệ phải tuân schema và business invariants trừ khi đang kiểm thử đường xử lý dữ liệu lỗi.

## 15. Serialization và payload distribution

Với dịch vụ nhận JSON/binary events, phải quan sát thêm:

- Kích thước UTF-8 và độ sâu nesting.
- Độ dài arrays, strings và blobs.
- Tỷ lệ optional/missing/null.
- Compression ratio.
- Tần suất version cũ/mới và unknown fields.
- Số lượng tham chiếu tới các ID khác.
- Tỷ lệ malformed/oversized payload trong các bài thử lỗi riêng.
- Burstiness của message arrival.

### 15.1. Những bộ dữ liệu “tất cả 1 KB” bỏ sót gì?

- Allocator paths cho buffer lớn.
- Chunking/streaming boundaries.
- Decompression limits.
- Kiểm tra tối đa kích thước/độ sâu.
- GC pause do những object tạm rất lớn.
- Hiệu năng encode Unicode/decimal strings dài.

### 15.2. Độ dài chuỗi tính bằng byte, không phải code unit

`String.length` ở JavaScript là số UTF-16 code units. Số byte UTF-8 có thể khác. Nếu profile thực ghi payload size bằng **byte**, generator cũng nên đo bằng byte sau encode hoặc quy định rõ metric.

### 15.3. Schema version cũng là một biến phân bố

Nếu production có 30% messages phiên bản cũ cần upcast, benchmark chỉ dùng schema mới có thể đánh giá thiếu đáng kể CPU/allocations và lỗi migration. Cần profile theo version, đồng thời kiểm chứng các bước migration không làm sai ID/amount/time.

## 16. Thu thập phân bố thực tế mà không sao chép tùy tiện dữ liệu người dùng

“Giữ gần production” **không** đồng nghĩa đem raw production database, event logs chứa PII hoặc secret vào môi trường test.

Ưu tiên một **bảng thống kê tổng hợp** được duyệt:

```text
dataset_type: ECS Position+Velocity
sample_window: 7 ngày đã xác định
entity_count_p50/p95
hot_key_share theo từng traffic bucket
ops_per_second_p50/p95/p99
read/write/scan mix
active fraction, theo nhóm hot/cold
component_signature shares
payload_byte_size_quantiles
null/invalid counts theo schema version
```

### 16.1. Những lưu ý riêng tư và bảo mật

- **Data minimization:** chỉ thu những metrics cần cho câu hỏi thử nghiệm.
- **Aggregation thresholds:** tránh các ô thống kê có quá ít chủ thể khiến có thể suy ngược.
- **Sampling và retention:** giới hạn thời gian lưu, quản lý quyền đọc.
- **Không giữ token, email, session ID, địa chỉ hoặc payload nhạy cảm** khi không cần.
- **ID mapping:** dùng synthetic IDs mới trong generator, không reuse production identifiers.
- **Liên kết dữ liệu:** khi cần bảo toàn quan hệ giữa các bảng, dùng mapping/pseudonymization được duyệt; pseudonymization không tự biến dữ liệu thành hoàn toàn vô danh.
- **Quy tắc nội bộ và pháp lý:** người có thẩm quyền phải phê duyệt dữ liệu/metrics được sử dụng.

Nếu không có quyền truy cập phân bố production, có thể viết **scenario assumptions** và báo rõ là giả định; không tự mô tả dữ liệu tổng hợp như kết quả đo thật.

### 16.2. Chú ý sampling bias

Một mẫu chỉ lấy request đã thành công có thể bỏ sót:

- Request timeout.
- Payload quá lớn bị từ chối.
- Hot keys gây lỗi.
- Queue saturation.
- Batches fail hoặc retry.
- Trạng thái khi có peak.

Nếu mục tiêu là nghiên cứu performance dưới lỗi, chọn sampling có chú ý tới cả thành công và thất bại; tách workload hợp lệ với workload lỗi có nhãn.

## 17. Chọn profile: đại diện và thử thách là hai mục đích khác nhau

Một bộ thử đáng tin nên có nhiều profile thay vì cố nén mọi thứ vào một tập dữ liệu duy nhất.

| Profile | Mục đích | Đặc điểm |
| --- | --- | --- |
| **Typical** | Ước lượng vận hành thường ngày | Volume/shape/mix gần quan sát |
| **Peak/burst** | Queueing và tài nguyên ở tải cao | Arrival rate tăng, hot set tập trung |
| **Long-tail** | Chi phí các payload/records hiếm | Nhiều outliers có kiểm soát |
| **Worst-case hợp lệ** | Giới hạn algorithmic complexity | Cardinality/fanout cao nhưng đúng schema |
| **Adversarial invalid** | Validator và an toàn | Duplicate IDs, malformed payload, limits |
| **Small/edge** | Tính đúng đắn, tail và off-by-one | N=0,1, chunk cuối, thiếu component |
| **Cold-start** | JIT/DB cache/GC/initialization | Chưa warm cache theo định nghĩa |
| **Steady-state** | Throughput dài hạn | Warm runtime, memory/GC ổn định |

Cần ghi rõ profile nào là **đại diện** và profile nào là **stress có chủ ý**. Không lấy p99 từ một workload cố tình cực đoan để gọi là p99 production.

### 17.1. Phân tầng kích thước

Nên thử theo các ngưỡng liên quan hardware và allocator, không chỉ các lũy thừa 10:

- Tập nằm gọn trong cache nhỏ.
- Tập vượt một cấp cache.
- Tập lớn hơn nhiều so với last-level cache.
- Tập gây áp lực GC/memory bandwidth.
- Tập lớn hơn RAM budget phải stream/chunk.
- Tập có N không chia hết chunk/vector width.

Không nên suy cứng rằng cùng giá trị N trên hai máy có working set tương tự nếu kích thước object, runtime và layout khác nhau.

## 18. Thiết kế generator: deterministic nhưng không tạo ảo tưởng

Một generator hợp lý cho bài học sẽ:

1. Nhận profile có tên và seed.
2. Validate các tham số trước khi cấp phát.
3. Sinh **dataset** và **operation stream** riêng.
4. Bảo đảm ID hợp lệ và mapping ổn định.
5. Sinh trạng thái `active` có điều kiện theo hot/cold.
6. Sinh nhiều lượt truy cập tới hot set theo tỷ lệ định nghĩa.
7. Có giới hạn entityCount/operationCount để tránh OOM trong demo.
8. Xuất metadata có thể tái lập.
9. Cho phép benchmark khác nhau dùng **cùng exact operation sequence**.
10. Không tự nhận đạt đúng tỷ lệ kỳ vọng cho từng seed nếu chưa đo.

### 18.1. Vì sao phải có seed?

Với seed và generator version cố định, cùng profile có thể tạo lại workload để:

- Tái hiện một regression.
- Chạy A/B trên cùng data.
- So output sau refactor AoO → SoA.
- Phân tích trường hợp lỗi cụ thể.
- Chạy trong CI với thời gian có giới hạn.

Nhưng seed có thể không đủ nếu code generator hoặc cách diễn giải tham số thay đổi. Để có khả năng tái lập mạnh, lưu cả **hash của artifact hoặc golden checksum** ở môi trường được phép.

### 18.2. Pseudorandom không phải cryptographic random

PRNG nhỏ cho benchmark có thể tái lập và nhanh, nhưng không phù hợp để tạo token bảo mật, session IDs, salts hay bí mật. **Dữ liệu giả cho test và dữ liệu nhạy cảm cần randomness bảo mật là hai bài toán khác nhau.**

## 19. Generator TypeScript: seed, hot/cold và tương quan trạng thái

Để so sánh hai representation, ta cần **cùng dataset và cùng operation stream**, tái tạo được bằng seed. Mô hình sau chọn một tập hot IDs phân tán thay vì luôn dùng những ID đầu mảng. Mỗi entity có Position, Velocity và Active; trạng thái active được lấy mẫu **có điều kiện theo hot/cold**.

### 19.1. Contract của profile và dữ liệu sinh

```typescript
type AccessProfile = Readonly<{
  entityCount: number;
  operationCount: number;
  hotEntityFraction: number;       // (0, 1]
  hotTrafficFraction: number;      // [0, 1]
  activeProbabilityHot: number;    // [0, 1]
  activeProbabilityCold: number;   // [0, 1]
  seed: number;                    // uint32
}>;

type Workload = Readonly<{
  profile: AccessProfile;
  hotCount: number;
  isHot: Uint8Array;
  active: Uint8Array;
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  accesses: Uint32Array;
}>;
```

Trong mô hình demo, entity ID là dense index `0..N-1`. Điều này phù hợp benchmark truy cập array theo index, nhưng **không tự đại diện** cho ECS có stable entity handles khác dense rows.

### 19.2. PRNG nhỏ, deterministic

```typescript
class XorShift32 {
  private state: number;

  constructor(seed: number) {
    if (
      !Number.isSafeInteger(seed) ||
      seed < 0 ||
      seed > 0xffff_ffff
    ) {
      throw new RangeError("seed phải là uint32");
    }
    // Xorshift32 không được khởi tạo bằng state=0.
    this.state = (seed >>> 0) || 0x9e37_79b9;
  }

  nextUint32(): number {
    let x = this.state;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.state = x >>> 0;
    return this.state;
  }

  unit(): number {
    return this.nextUint32() / 0x1_0000_0000;
  }

  index(boundExclusive: number): number {
    if (
      !Number.isSafeInteger(boundExclusive) ||
      boundExclusive < 1
    ) {
      throw new RangeError("boundExclusive");
    }
    return Math.floor(this.unit() * boundExclusive);
  }
}
```

`unit()` trả số trong `[0,1)`. Phép chọn `index(bound)` có một chút sai lệch lượng tử khi `bound` không chia hết \(2^{32}\); phù hợp ví dụ mô phỏng có dung sai, không dùng nó làm crypto random hoặc làm phép chọn uniform tuyệt đối trong một test thống kê nhạy cảm.

### 19.3. Kiểm soát cấu hình trước khi cấp phát

```typescript
function validateProfile(p: AccessProfile): void {
  if (
    !Number.isSafeInteger(p.entityCount) ||
    p.entityCount < 1 ||
    p.entityCount > 1_000_000 ||
    !Number.isSafeInteger(p.operationCount) ||
    p.operationCount < 0 ||
    p.operationCount > 5_000_000
  ) {
    throw new RangeError("Quy mô workload ngoài giới hạn demo");
  }

  if (
    !Number.isSafeInteger(p.seed) ||
    p.seed < 0 ||
    p.seed > 0xffff_ffff
  ) {
    throw new RangeError("seed không hợp lệ");
  }

  if (
    !Number.isFinite(p.hotEntityFraction) ||
    p.hotEntityFraction <= 0 ||
    p.hotEntityFraction > 1
  ) {
    throw new RangeError("hotEntityFraction phải ở (0,1]");
  }

  for (const x of [
    p.hotTrafficFraction,
    p.activeProbabilityHot,
    p.activeProbabilityCold,
  ]) {
    if (!Number.isFinite(x) || x < 0 || x > 1) {
      throw new RangeError("Xác suất không hợp lệ");
    }
  }
}
```

Các ngưỡng 1 triệu entity và 5 triệu operations chỉ là **hàng rào demo**; việc cấp phát thật có thể thất bại vì giới hạn RAM của môi trường. Trong sản phẩm còn cần memory budget, per-request limits và lifecycle cụ thể.

### 19.4. Sinh dataset và access stream riêng

```typescript
function generateWorkload(p: AccessProfile): Workload {
  validateProfile(p);

  const rng = new XorShift32(p.seed);
  const n = p.entityCount;
  const m = p.operationCount;

  const hotCount = Math.max(
    1,
    Math.min(n, Math.ceil(n * p.hotEntityFraction))
  );

  // Fisher–Yates: hot keys không cố định ở đầu mảng.
  const shuffled = new Uint32Array(n);
  for (let i = 0; i < n; i++) shuffled[i] = i;

  for (let i = n - 1; i > 0; i--) {
    const j = rng.index(i + 1);
    const tmp = shuffled[i];
    shuffled[i] = shuffled[j];
    shuffled[j] = tmp;
  }

  const hotIds = shuffled.slice(0, hotCount);
  const coldIds = shuffled.slice(hotCount);

  const isHot = new Uint8Array(n);
  for (const id of hotIds) isHot[id] = 1;

  const active = new Uint8Array(n);
  const x = new Float32Array(n);
  const y = new Float32Array(n);
  const vx = new Float32Array(n);
  const vy = new Float32Array(n);

  for (let id = 0; id < n; id++) {
    const pActive = isHot[id]
      ? p.activeProbabilityHot
      : p.activeProbabilityCold;

    active[id] = rng.unit() < pActive ? 1 : 0;

    // Tọa độ là mẫu DEMO, không phải mô hình vật lý thực.
    x[id] = (id % 2048) * 0.125 + rng.unit() * 0.01;
    y[id] = Math.floor(id / 2048) * 0.125
          + rng.unit() * 0.01;
    vx[id] = 2 * rng.unit() - 1;
    vy[id] = 2 * rng.unit() - 1;
  }

  const accesses = new Uint32Array(m);

  for (let k = 0; k < m; k++) {
    const chooseHot =
      coldIds.length === 0 ||
      rng.unit() < p.hotTrafficFraction;

    const pool = chooseHot ? hotIds : coldIds;
    accesses[k] = pool[rng.index(pool.length)];
  }

  return {
    profile: p,
    hotCount,
    isHot,
    active,
    x, y, vx, vy,
    accesses,
  };
}
```

**Bảo đảm:** mọi access index nằm trong phạm vi entity; các cột có cùng độ dài; tỷ trọng access hot và active được **lấy mẫu theo xác suất**; seed và code version giống nhau tạo cùng dữ liệu.

**Chưa mô phỏng:** temporal bursts, operation kind, một hot set thay đổi theo thời gian, worker concurrency, ECS lifecycle, payload outliers. Muốn thêm những đặc điểm đó phải định nghĩa profile mở rộng và đo lại fingerprint.

### 19.5. Profile mẫu

```typescript
const demoProfile: AccessProfile = {
  entityCount: 100_000,
  operationCount: 1_000_000,
  hotEntityFraction: 0.01,
  hotTrafficFraction: 0.80,
  activeProbabilityHot: 0.90,
  activeProbabilityCold: 0.20,
  seed: 123456789,
};

const workload = generateWorkload(demoProfile);
```

Kỳ vọng mô hình: 1.000 hot entities nhận khoảng 80% accesses; tỷ lệ active trung bình theo entity khoảng 20,7%, nhưng theo **lượt truy cập** khoảng 76%. Đây là số theo giả định, không phải quan sát production.

## 20. Kiểm thử generator trước khi dùng để benchmark

Một generator sai có thể làm kết luận sai dù harness đo tốc độ hoàn toàn đúng.

### 20.1. Kiểm tra shape và giới hạn ID

```typescript
import { strict as assert } from "node:assert";

function assertShape(w: Workload): void {
  const n = w.profile.entityCount;

  for (const column of [
    w.isHot, w.active, w.x, w.y, w.vx, w.vy
  ]) {
    assert.equal(column.length, n);
  }

  assert.equal(
    w.accesses.length,
    w.profile.operationCount
  );

  let hotCount = 0;
  for (let id = 0; id < n; id++) {
    assert.ok(w.active[id] === 0 || w.active[id] === 1);
    assert.ok(w.isHot[id] === 0 || w.isHot[id] === 1);
    hotCount += w.isHot[id];

    assert.ok(Number.isFinite(w.x[id]));
    assert.ok(Number.isFinite(w.y[id]));
    assert.ok(Number.isFinite(w.vx[id]));
    assert.ok(Number.isFinite(w.vy[id]));
  }

  assert.equal(hotCount, w.hotCount);
  for (const id of w.accesses) {
    assert.ok(id < n);
  }
}

const one = generateWorkload(demoProfile);
const two = generateWorkload(demoProfile);

assertShape(one);
assertShape(two);

assert.deepEqual(one.accesses, two.accesses);
assert.deepEqual(one.active, two.active);
assert.deepEqual(one.x, two.x);

// Hai seed khác không được giả định khác cho mọi PRNG/trường
// hợp theo toán học; test này kiểm tra một cặp cụ thể.
const changed = generateWorkload({
  ...demoProfile,
  seed: 123456790,
});
assert.notDeepEqual(one.accesses, changed.accesses);
```

### 20.2. Không kiểm tra xác suất bằng so sánh tuyệt đối

Không viết:

```typescript
// Sai đối với một generator lấy mẫu xác suất:
assert.equal(observedHotShare, 0.8);
```

Với \(M\) phép chọn, tỷ lệ quan sát có dao động. Tốt hơn:

- Dùng giới hạn dung sai từ phân bố và số mẫu.
- Kiểm tra nhiều seed cố định.
- Báo observed values để dễ chẩn đoán.
- Dùng một bộ **functional invariants** chính xác riêng.
- Nếu profile đòi **chính xác** 800.000 accesses hot, phải dùng cách phân phối đúng số lượng, không phải coin flip.

## 21. Fingerprint: đo đúng workload đã tạo

Đừng chỉ in `entityCount` và `operationCount`. Một **workload fingerprint** giúp nhận diện sai lệch lớn trước khi đo hiệu năng.

### 21.1. Định nghĩa những số cần theo dõi

```typescript
type Fingerprint = Readonly<{
  uniqueTouched: number;
  hotAccessShare: number;
  activeEntityShare: number;
  activeAccessShare: number;
  consecutiveSameShare: number;
  adjacentIndexShare: number;
  p50Hits: number;
  p99Hits: number;
  maxHits: number;
}>;

function nearestRank(
  sorted: readonly number[],
  q: number
): number {
  if (sorted.length === 0) return 0;
  const rank = Math.max(
    1,
    Math.ceil(q * sorted.length)
  );
  return sorted[
    Math.min(rank - 1, sorted.length - 1)
  ];
}

function fingerprint(w: Workload): Fingerprint {
  const n = w.profile.entityCount;
  const m = w.accesses.length;
  const hits = new Uint32Array(n);

  let hotOps = 0;
  let activeOps = 0;
  let same = 0;
  let adjacent = 0;

  for (let k = 0; k < m; k++) {
    const id = w.accesses[k];
    hits[id]++;

    hotOps += w.isHot[id];
    activeOps += w.active[id];

    if (k > 0) {
      const prev = w.accesses[k - 1];
      if (id === prev) same++;
      if (Math.abs(id - prev) === 1) adjacent++;
    }
  }

  let activeEntities = 0;
  let unique = 0;
  let maxHits = 0;

  for (let i = 0; i < n; i++) {
    activeEntities += w.active[i];
    if (hits[i] > 0) unique++;
    if (hits[i] > maxHits) maxHits = hits[i];
  }

  // O(n log n) do sort; đo ở ngoài vùng benchmark.
  const sorted = Array.from(hits).sort((a,b) => a - b);

  return {
    uniqueTouched: unique,
    hotAccessShare: hotOps / (m || 1),
    activeEntityShare: activeEntities / n,
    activeAccessShare: activeOps / (m || 1),
    consecutiveSameShare: same / (m > 1 ? m - 1 : 1),
    adjacentIndexShare: adjacent / (m > 1 ? m - 1 : 1),
    p50Hits: nearestRank(sorted, 0.5),
    p99Hits: nearestRank(sorted, 0.99),
    maxHits,
  };
}
```

### 21.2. Đối chiếu profile bằng dung sai

```typescript
const signature = fingerprint(workload);

assert.ok(
  Math.abs(
    signature.hotAccessShare -
    demoProfile.hotTrafficFraction
  ) < 0.02
);

assert.ok(
  Math.abs(signature.activeEntityShare - 0.207) < 0.03
);

assert.ok(
  Math.abs(signature.activeAccessShare - 0.76) < 0.05
);

console.log({ profile: demoProfile, signature });
```

**Giải thích giới hạn:**

- Ngưỡng `0.02/0.03/0.05` chỉ minh họa cho kích thước demo; không phải chuẩn thống kê chung.
- `p99Hits` là phân vị **theo entity**, kể cả entity không được truy cập; **không phải p99 latency**.
- `consecutiveSameShare` và `adjacentIndexShare` là indicators về chuỗi index, **không phải tỷ lệ cache hit phần cứng**.
- Khi \(M=0\), các tỷ lệ theo access trả 0 theo convention của helper nhưng phải ghi **N/A** trong báo cáo phân bố.
- Các lần truy cập lặp tới cùng entity làm trạng thái `active` phụ thuộc nhau; không thể lấy \(M\) làm số quan sát Bernoulli độc lập để tính confidence interval của `activeAccessShare`.

Một fingerprint quan trọng phải được lưu cạnh kết quả benchmark. Có thể so với **profile metrics đã được duyệt** mà không cần lưu raw production IDs.

## 22. Temporal locality: giữ histogram nhưng thay thứ tự

Generator ở phần 19 chọn hot/cold độc lập cho mỗi operation. Muốn biết kết quả có nhạy với **thứ tự** không, có thể tạo những biến thể từ cùng một stream.

### 22.1. Hoán vị nhưng giữ đúng multiset

```typescript
function shuffledCopy(
  source: Uint32Array,
  seed: number
): Uint32Array {
  const rng = new XorShift32(seed);
  const result = source.slice();

  for (let i = result.length - 1; i > 0; i--) {
    const j = rng.index(i + 1);
    const tmp = result[i];
    result[i] = result[j];
    result[j] = tmp;
  }

  return result;
}

function groupedById(
  source: Uint32Array
): Uint32Array {
  const values = Array.from(source);
  values.sort((a, b) => a - b);
  return Uint32Array.from(values);
}
```

Hai biến thể dùng **chính xác cùng các IDs với cùng số lần xuất hiện**; chỉ thứ tự khác. So sánh sẽ cô lập phần nào tác động temporal/spatial locality, nhưng grouped-by-ID chỉ đại diện cho production nếu có bước batching/sorting tương tự.

### 22.2. Lặp một khóa theo xác suất

```typescript
function withConsecutiveReuse(
  source: Uint32Array,
  repeatProbability: number,
  seed: number
): Uint32Array {
  if (
    !Number.isFinite(repeatProbability) ||
    repeatProbability < 0 ||
    repeatProbability > 1
  ) {
    throw new RangeError("repeatProbability");
  }

  const rng = new XorShift32(seed);
  const output = new Uint32Array(source.length);
  if (source.length === 0) return output;

  output[0] = source[0];

  for (let i = 1; i < source.length; i++) {
    output[i] = rng.unit() < repeatProbability
      ? output[i - 1]
      : source[i];
  }

  return output;
}
```

Khác với permutation, phép này **có thể thay đổi histogram của một mẫu hữu hạn**. Phải đo lại `hotAccessShare`, active mix và reuse metrics trước khi so sánh. Dùng seed riêng cho bước tạo temporal pattern và lưu cả generator version trong báo cáo.

### 22.3. Trình tự stateful không được hoán vị bừa

Nếu operations là **reads** thuần, thứ tự có thể được thay đổi để thử locality. Nếu gồm:

```text
create account
deposit
withdraw
close account
```

thì thứ tự có **nghĩa nghiệp vụ**. Không được sort theo key hoặc shuffle tùy tiện khiến kết quả sai rồi đổ cho “thuật toán chậm”. Với stateful workload, chỉ reorder những thao tác đã chứng minh độc lập/commutative, hoặc giữ đúng event order theo aggregate.

## 23. Operation mix khác phân bố ID

Một workload còn có loại thao tác: read, write và scan. Ví dụ 70% read, 25% write, 5% scan **theo số request** không đồng nghĩa các loại chiếm tỷ lệ CPU tương ứng.

### 23.1. Sinh một stream loại thao tác

```typescript
// 0 = READ, 1 = WRITE, 2 = SCAN
type OperationKind = 0 | 1 | 2;

function generateKinds(
  count: number,
  readShare: number,
  writeShare: number,
  seed: number
): Uint8Array {
  if (
    !Number.isSafeInteger(count) ||
    count < 0 ||
    count > 5_000_000 ||
    !Number.isFinite(readShare) ||
    !Number.isFinite(writeShare) ||
    readShare < 0 ||
    writeShare < 0 ||
    readShare + writeShare > 1
  ) {
    throw new RangeError("Operation mix không hợp lệ");
  }

  const rng = new XorShift32(seed);
  const kinds = new Uint8Array(count);

  for (let i = 0; i < count; i++) {
    const p = rng.unit();
    kinds[i] = p < readShare
      ? 0
      : p < readShare + writeShare
        ? 1
        : 2;
  }

  return kinds;
}
```

**Cần định nghĩa thêm:** một `SCAN` đọc 100 rows hay 1 triệu rows? Nó chỉ đọc cột Position hay cả object graph? Có ghi output không? Một thao tác scan có chi phí khác một point lookup nhiều bậc.

### 23.2. Burst cần timestamps và chính sách arrival

Một stream có đủ một triệu IDs nhưng không có timestamps không phân biệt tải dàn đều 1 giờ với dồn hết trong 1 giây.

```typescript
type TimedOperation = Readonly<{
  atMs: number;
  entityId: number;
  kind: OperationKind;
}>;

const burstDemo: readonly TimedOperation[] = [
  { atMs: 0,   entityId: 1, kind: 0 },
  { atMs: 100, entityId: 2, kind: 0 },
  { atMs: 200, entityId: 3, kind: 1 },
  { atMs: 201, entityId: 1, kind: 1 },
  { atMs: 201, entityId: 1, kind: 1 },
  { atMs: 202, entityId: 1, kind: 0 },
];
```

Một load generator thật còn cần phân biệt **open-loop arrivals** (theo lịch cố định) và **closed-loop clients** (chờ response rồi mới gửi request tiếp theo). Closed-loop có thể tự giảm tải khi server chậm, che latency tail dưới overload.

## 24. So sánh AoO và SoA bằng cùng access stream

Muốn thử bố trí bộ nhớ, **không được** để phiên bản AoO làm random lookup còn SoA chạy sequential scan; đó là hai tác vụ khác.

### 24.1. Hai representation của cùng dữ liệu

```typescript
type ParticleObject = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
  active: boolean;
}>;

function toObjects(w: Workload): readonly ParticleObject[] {
  const rows: ParticleObject[] = [];

  for (let id = 0; id < w.profile.entityCount; id++) {
    rows.push({
      x: w.x[id],
      y: w.y[id],
      vx: w.vx[id],
      vy: w.vy[id],
      active: w.active[id] === 1,
    });
  }
  return rows;
}

function sumObjectsAtAccesses(
  objects: readonly ParticleObject[],
  accesses: Uint32Array
): number {
  let total = 0;

  for (const id of accesses) {
    const p = objects[id];

    if (p === undefined) {
      throw new RangeError("ID ngoài objects");
    }
    if (p.active) total += p.x * 0.5 + p.vx * 0.25;
  }

  return total;
}

function sumColumnsAtAccesses(w: Workload): number {
  let total = 0;

  for (const id of w.accesses) {
    if (w.active[id]) {
      total += w.x[id] * 0.5 + w.vx[id] * 0.25;
    }
  }

  return total;
}
```

`toObjects` có chi phí copy/projection, nhưng hai kernels trên đọc **cùng entity IDs theo cùng thứ tự** và tính cùng biểu thức. Nếu cần đánh giá API end-to-end, phải tính cả chi phí tạo object/SoA, ID mapping và serialization.

### 24.2. Correctness oracle trước benchmark

```typescript
const objectData = toObjects(workload);

const objectSum = sumObjectsAtAccesses(
  objectData,
  workload.accesses
);
const columnSum = sumColumnsAtAccesses(workload);

assert.equal(
  objectSum,
  columnSum,
  "AoO/SoA phải giữ nguyên kết quả theo cùng input/order"
);
```

Vì cả hai đọc cùng các giá trị float32 (đã được chuyển thành JavaScript `number`) và cộng theo cùng thứ tự, kết quả có thể so bằng exact equality trong ví dụ. Với phép tính có reorder, SIMD hoặc reduction song song, cần hợp đồng sai số/tolerance rõ.

### 24.3. Những khác biệt overhead còn cần nhớ

- Object kernel có một check `p===undefined`; SoA giả định index đã được generator chứng minh hợp lệ. Để so micro-ops thật nhỏ, cần kiểm soát chênh lệch validation.
- Các JavaScript objects có layout/GC/JIT phụ thuộc runtime; `ParticleObject[]` không phải C AoS inline.
- Typed arrays giữ các phần tử numeric liên tiếp, nhưng không tự bảo đảm vectorization.
- Hot IDs đã được rải theo `shuffled`; có thể tạo profile clustered riêng để thử spatial locality.
- Nếu thật có cả full scans, benchmark thêm **full-scan path**; random accesses không đại diện mọi kernel.

### 24.4. Thử full scan riêng

```typescript
function fullScanObjects(
  objects: readonly ParticleObject[]
): number {
  let total = 0;

  for (const p of objects) {
    if (p.active) total += p.x;
  }

  return total;
}

function fullScanColumns(w: Workload): number {
  let total = 0;

  for (let i = 0; i < w.x.length; i++) {
    if (w.active[i]) total += w.x[i];
  }

  return total;
}
```

Hai full-scan functions là một **tác vụ khác** với random access functions. Nên báo kết quả theo từng workload profile thay vì ghép mọi số thành một “tốc độ layout”.

## 25. Đo đúng kernel và đo cả chi phí end-to-end

Có thể dùng một harness tối giản với `performance.now()` trên Node.js để học cách thu thập phép đo. Nhưng **benchmark một lần không tạo ra định luật hiệu năng**.

### 25.1. Warm-up và nhiều lượt đo

```typescript
import { performance } from "node:perf_hooks";

type Timing = Readonly<{
  medianMs: number;
  minMs: number;
  maxMs: number;
  result: number;
}>;

function measureKernel(
  fn: () => number,
  warmupRuns = 5,
  measuredRuns = 15
): Timing {
  if (
    !Number.isSafeInteger(warmupRuns) ||
    warmupRuns < 0 ||
    !Number.isSafeInteger(measuredRuns) ||
    measuredRuns < 3
  ) {
    throw new Error("Số lượt đo không hợp lệ");
  }

  let lastResult = 0;

  for (let i = 0; i < warmupRuns; i++) {
    lastResult = fn();
  }

  const times: number[] = [];

  for (let i = 0; i < measuredRuns; i++) {
    const start = performance.now();
    lastResult = fn();
    const end = performance.now();
    times.push(end - start);
  }

  times.sort((a, b) => a - b);

  return {
    medianMs: times[Math.floor(times.length / 2)],
    minMs: times[0],
    maxMs: times[times.length - 1],
    result: lastResult,
  };
}

const objectTiming = measureKernel(() =>
  sumObjectsAtAccesses(objectData, workload.accesses)
);

const columnTiming = measureKernel(() =>
  sumColumnsAtAccesses(workload)
);

assert.equal(objectTiming.result, columnTiming.result);

console.log({
  profile: demoProfile,
  fingerprint: fingerprint(workload),
  objectTiming,
  columnTiming,
});
```

Đây là **harness minh họa**, không phải kết quả đo được thực hiện trong bài. Nó cũng chưa có nhiều process forks, đổi thứ tự A/B, thống kê khoảng tin cậy, kiểm soát GC, CPU frequency hoặc thermal throttling.

### 25.2. Những điều dễ làm benchmark sai

- **JIT warm-up:** lần chạy đầu có thể biên dịch/khởi tạo code.
- **Dead-code elimination:** code có thể bị tối ưu mất nếu kết quả không được dùng.
- **GC:** một nhịp thu gom có thể xuất hiện trong chỉ một phương án.
- **Cache warming:** chạy A trước có thể làm nóng dữ liệu dùng bởi B.
- **Allocation during measurement:** tạo input trong timer làm đo cả generator.
- **Clock granularity:** kernel quá ngắn khiến overhead đo chiếm đáng kể.
- **CPU contention:** hai benchmarks chạy song song trên cùng máy.
- **Different work:** một phiên bản validate field, một phiên bản bỏ check hoặc xử lý ít rows hơn.
- **Mutable input:** phương án A đã cập nhật data trước khi B chạy, nên B nhận trạng thái khác.
- **Precision:** một phép cộng float đổi thứ tự/kiểu có thể cho kết quả khác, nhưng benchmark chỉ so thời gian.

Với Java, có thể dùng JMH để đo microbenchmarks JIT-aware; với database, đo query plans và execution statistics trong môi trường phù hợp. Không suy runtime khác nhau cho kết quả giống nhau chỉ vì cùng source code logic.

### 25.3. Tách kernel-only khỏi end-to-end

Một phép đo kernel-only:

```text
Prepare once:
  generate workload
  construct objectData / SoA
Time:
  sumObjectsAtAccesses OR sumColumnsAtAccesses
```

Một phép đo end-to-end:

```text
Receive/parse DTO
  → validate
  → convert/pack to chosen layout
  → run F computation passes
  → project result
  → serialize
```

Nếu production chỉ có \(F=1\), chi phí pack/project có thể xóa lợi ích kernel. Nếu engine chạy \(F=10\,000\) frames trên cùng layout, chi phí pack có thể nhỏ hơn nhiều so với tổng compute.

### 25.4. Ví dụ điểm hòa vốn giả định

Giả sử:

- AoO kernel: 6 ms/lượt.
- SoA kernel: 4 ms/lượt.
- Pack+project SoA: 25 ms mỗi lần chuyển pipeline.

Điều kiện SoA thắng trong mô hình:

\[
25 + 4F < 6F \quad\Rightarrow\quad F > 12.5.
\]

Tức **từ 13 lượt** nếu \(F\) là số nguyên. Đây là ví dụ số học, không phải benchmark thực.

**Phân bố workload có thể đổi chính các số trên**: một nhóm hot rất nhỏ và một bản scan tuần tự rộng có working set khác; do đó cần đo nhiều profile.

## 26. Độ đại diện: khoảng sai lệch và độ tin cậy

Một “workload gần thực tế” nên có tiêu chí **có thể bác bỏ**. Ví dụ:

| Metric | Mục tiêu từ profile giả định | Kết quả test | Đánh giá |
| --- | ---: | ---: | --- |
| Hot traffic share | 0,80 | 0,79 | Trong tolerance 0,03 |
| Active entity share | 0,207 | 0,208 | Trong tolerance 0,03 |
| Active access share | 0,76 | 0,75 | Trong tolerance 0,05 |
| p99 payload bytes | 256 KiB | 32 KiB | Lệch lớn, cần điều tra |
| Peak-to-mean arrival | 10× | 1× | Thiếu burst |
| Scan share | 5% requests | 0% | Thiếu operation type |

Những con số ở bảng là **minh họa cách đọc báo cáo**, không phải quan sát từ generator vừa chạy.

### 26.1. Không biến một bộ thống kê thành “độ chính xác 100%”

Những biến khác có thể đã bị bỏ qua: row lifetime, external I/O, queueing, cache topology, các phương án phân vùng, false sharing hoặc mối quan hệ giữa các thời điểm. Một profile trùng các metric trên **chưa chứng minh** nó giống production theo mọi nghĩa.

### 26.2. Chọn tolerance theo đặc điểm mẫu

Nếu \(M\) phép chọn là Bernoulli iid, tần suất \(\hat p\) có độ lệch chuẩn xấp xỉ:

\[
\sigma_{\hat p} \approx \sqrt{\frac{p(1-p)}{M}}.
\]

Công thức này **không áp máy móc** khi:

- Các requests trong một session phụ thuộc nhau.
- Có hot-key reuse và bursts.
- Mẫu được lấy theo tenant không đồng đều.
- Trạng thái entity được tạo một lần rồi dùng lại ở nhiều accesses.
- Có sampling bias do chỉ thu requests thành công.

Khi dữ liệu có phụ thuộc, có thể dùng **block bootstrap**, phân tầng theo nhóm/time window hoặc phương pháp thống kê thích hợp. Mục tiêu bài học là biết phải **chứng minh sai số**, không chỉ chọn tolerance làm test luôn xanh.

### 26.3. So sánh phân bố toàn bộ

Ngoài phân vị, có thể cân nhắc:

- Histogram với buckets được thống nhất.
- Jensen–Shannon divergence cho các phân bố rời rạc đã chuẩn hóa, nếu cách chia bucket có ý nghĩa.
- KS statistic cho biến số liên tục khi giả định và tính chất mẫu phù hợp.
- Tail exceedance rates.
- Top-K frequency shares.
- Correlation matrices/conditional rates theo nhóm.
- Time-series autocorrelation và burst metrics.
- Distinct-key working set trên các cửa sổ operations.

Không nên chọn một chỉ số similarity duy nhất mà không liên hệ tới hành vi thuật toán đang đánh giá.

## 27. Cùng trung bình QPS, khác độ trễ hàng đợi

Nếu client tạo 1.000 requests/s, server xử lý trung bình 1.000 requests/s, điều gì xảy ra? Đáp án phụ thuộc variance, burst, concurrency và giới hạn phục vụ; rất dễ hình thành queue trong đỉnh tải.

### 27.1. Open-loop và closed-loop load

- **Open-loop:** các requests được lên lịch theo thời gian arrival, không giảm số request chỉ vì response chậm. Hữu ích để thấy overload và tail latency khi mô hình arrival tương ứng.
- **Closed-loop:** số client đồng thời gửi request kế tiếp khi request trước hoàn tất; throughput có thể tự giảm nếu server chậm.

Không lấy cùng số “100 users” hoặc “1.000 QPS” để coi hai load-generator mode là tương đương.

### 27.2. Little's Law dưới điều kiện phù hợp

Trong một hệ ổn định với cách đo cùng phạm vi:

\[
L = \lambda W
\]

trong đó:

- \(L\): số công việc trung bình đang ở trong hệ.
- \(\lambda\): throughput/arrival rate đã hoàn thành trung bình theo phạm vi ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ.

Nếu một hệ xử lý 500 requests/s và thời gian trung bình in-system là 0,2 s, thì số request đang trong hệ trung bình khoảng 100 **theo mô hình giả định**.

Không dùng công thức này để dự báo một queue đang tăng vô hạn dưới overload kéo dài. Khi arrival rate vượt capacity và không có backpressure, hệ không còn ổn định.

### 27.3. Một test chỉ có 1 client che gì?

- Connection pool saturation.
- DB row/lock contention.
- False sharing/atomic hotspots.
- GC bursts do nhiều concurrent allocations.
- Cancellation, timeout và retry storms.
- Tail latency khi các tài nguyên bị chia sẻ.

Vì vậy, test với dữ liệu gần thực nhưng **không có arrival/concurrency profile** vẫn chỉ kiểm chứng một phần workload.

## 28. Dữ liệu đọc/ghi và vòng đời thay đổi theo thời gian

Trong production, không chỉ đọc giá trị. Dữ liệu có thể được cập nhật, xóa, tạo lại, chuyển state, được cache hoặc giải phóng.

### 28.1. Operation mix ảnh hưởng kết luận

Ví dụ:

```text
read: 70% requests
update: 20%
insert: 7%
delete: 3%
```

Hai hệ có cùng read workload nhưng một hệ chịu nhiều insert/delete sẽ có:

- Churn trong heap/GC.
- Reallocation/compaction trong containers.
- B-tree/hash index maintenance.
- ECS archetype migration.
- Cache invalidation.
- Lock/transaction contention.
- Phiên bản snapshot khác nhau theo thời gian.

Một benchmark read-only không thể đại diện cho workload update-heavy.

### 28.2. Tính hợp lệ theo vòng đời

Test cần giữ state machine:

```text
NEW → ACTIVE → PAUSED → CLOSED
```

Nếu operation `update` chỉ hợp lệ khi ACTIVE, generator không thể random mọi operation và mọi status độc lập rồi coi kết quả là production-like. Nó phải:

1. Sinh initial state hợp lệ.
2. Chọn operation theo conditional distribution của state.
3. Áp state transition theo domain contract.
4. Ghi operation stream cùng expected result/error.
5. Phân biệt invalid operations có chủ đích.

### 28.3. Trạng thái bất biến ở biên, mutation có owner

DOP không cấm mutation trong hot loop. Nó khuyến khích:

- Input snapshot rõ version.
- Mỗi worker sở hữu vùng output không chồng lấp.
- Các phép transform thuần nơi có thể.
- Structural changes ở barrier.
- Công bố output sau khi mọi worker hoàn tất và invariant được kiểm tra.

Benchmark mutation nên chạy trên **bản sao input hoặc reset state tương đương cho mỗi trial**. Nếu không, phương án chạy sau dùng dữ liệu đã bị phương án trước thay đổi.

## 29. Database và multi-tenant workload: dữ liệu đúng shape vẫn có thể sai plan

Một DB query có thể nhanh trên dữ liệu thử với 100 orders/customer, nhưng chậm trên production khi một customer có 10 triệu events.

### 29.1. Sinh theo thứ tự phụ thuộc

Để tạo dataset hợp lệ:

```text
Tenants có phân bố kích thước khác nhau
   ↓
Customers thuộc từng tenant hợp lệ
   ↓
Orders theo popularity + thời gian
   ↓
Order lines theo phân bố count/order
   ↓
Payments/events có cardinality và trạng thái phù hợp
   ↓
Validate foreign keys, uniqueness, domain constraints
```

Không tạo mỗi bảng bằng random độc lập rồi hy vọng joins sẽ phản ánh cardinality production.

### 29.2. Đo selectivity và fanout

Một số truy vấn kiểm tra profile trong PostgreSQL:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
ORDER BY order_count DESC, customer_id
LIMIT 20;

SELECT line_count, COUNT(*) AS order_count
FROM (
  SELECT order_id, COUNT(*) AS line_count
  FROM order_lines
  GROUP BY order_id
) AS per_order
GROUP BY line_count
ORDER BY line_count;

SELECT tenant_id, status, COUNT(*) AS rows_count
FROM orders
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
```

Ví dụ trên **không có quyền hoặc mục đích khai thác production data**; chỉ là cấu trúc query dành cho database test được phép. Nếu xuất thống kê từ production, cần data minimization, aggregation thresholds và chính sách bảo mật.

### 29.3. Tránh kế hoạch thử nghiệm quá hẹp

Thử nhiều tenant sizes và selectivity:

- Tenant nhỏ, key ít.
- Tenant trung bình.
- Tenant cực lớn, long-tail lines/customer.
- Filter khoảng thời gian hẹp.
- Filter gần toàn bảng.
- Trạng thái NULL/optional theo đúng contract.
- Multiple joins với quan hệ 1:N.
- Write contention trên hot rows.

Đo `EXPLAIN (ANALYZE, BUFFERS)` ở môi trường thử nghiệm cho phép, thu rows estimated/actual và resource usage. Không khẳng định PostgreSQL sẽ chọn cùng plan trên mọi distribution.

## 30. Memory, GC, runtime và cold/warm scenarios

Hai dataset có cùng tổng số values nhưng khác **object graph** có thể gây footprint/GC khác.

### 30.1. Đừng chỉ so số phần tử

Ví dụ một triệu primitive values:

- Một `Float32Array` có payload xấp xỉ 4 MB cho giá trị số, cộng overhead representation/runtime.
- Một triệu JavaScript objects mỗi object chứa một field có thể dùng nhiều memory hơn do metadata, references, padding và quản lý heap.
- `Float64Array` lại cần 8 byte/giá trị.
- Một Map key→object có chi phí hash/index và allocation riêng.

Không dùng những con số 4/8 byte để suy toàn bộ process RSS hoặc cache footprint trong mọi runtime.

### 30.2. Cần tách steady-state và churn

Một frame simulation dùng 100.000 entity ổn định khác một API liên tục tạo 100.000 DTO mới rồi bỏ mỗi request. Cần đo:

- Live set.
- Allocation rate.
- GC pause frequency/duration.
- Object lifetime distribution.
- Working set theo kernel.
- Memory peak và copy/serialization.
- Số lần rebuild index/map.
- Cold start vs warm JIT/cache.

### 30.3. Cache warm và cold khác nhau

Một benchmark sau khi lặp cùng stream 100 lần sẽ có dữ liệu hot trong cache tốt hơn một request đầu tiên sau khi tải từ storage. Không nên chỉ báo “hot-cache latency” nếu workload thật chủ yếu cold reads.

Có thể tạo:

- **Cold-start test:** khởi tạo process/data theo quy trình được định nghĩa; không hứa mọi cache cấp phần cứng đều sạch chỉ vì một hàm được gọi một lần.
- **Steady-state test:** warm-up đủ, đo trong pha ổn định.
- **Eviction test:** xen kẽ một working set khác lớn để xem khả năng giữ cache.
- **Lifecycle test:** liên tục add/remove/reallocate, không chỉ scan tĩnh.

Ghi rõ phương pháp; không thể “flush CPU cache” một cách portable chỉ bằng một lệnh JavaScript.

## 31. Kiểm thử đúng đắn và kiểm thử đại diện bổ sung nhau

Một workload phải có hai lớp oracle:

### 31.1. Oracle tính đúng

- Data types và ranges hợp lệ.
- IDs unique theo hợp đồng.
- Referential integrity nếu có.
- Cột SoA cùng row tương ứng cùng entity.
- Total/order/financial invariants được giữ.
- Output giữa các implementations tương đương.
- Không có race hoặc partial publish.
- Error path hoạt động với invalid input.

### 31.2. Oracle phân bố

- Hot-key share thuộc tolerance.
- Active mix theo entity và theo access phù hợp.
- Payload size tail đúng buckets.
- Operation mix được tạo như khai báo.
- Reuse distance/temporal correlation có kiểm tra.
- Read/write contention tạo ra trạng thái kỳ vọng.
- Cardinality và fanout theo nhóm hợp lý.
- Working set các cửa sổ mô phỏng đúng mục đích.

Một test correctness không cần mọi metric phân bố phải giống production, miễn là nó kiểm tra bất biến quan trọng. Một benchmark performance cần đủ realism ở các trục ảnh hưởng tới kết luận, đồng thời vẫn kiểm tra đúng output.

### 31.3. Negative tests không nên làm bẩn workload hợp lệ

Malformed JSON, duplicate IDs, NaN/Infinity, overlarge payloads hay invalid state transitions cần được đưa vào **bộ invalid/adversarial riêng** với expected error handling.

Nếu không, một thuật toán có thể “chạy nhanh” chỉ vì bỏ qua records lỗi, hoặc một benchmark phản ánh overhead exceptions thay vì workload thông thường. Ngược lại, production có tỷ lệ invalid requests đáng kể thì **error path performance** cũng cần profile riêng và được đưa vào tổng workload theo tỷ lệ quan sát.

## 32. Regression test khi đổi layout, thuật toán hoặc phiên bản runtime

Một bộ dữ liệu tốt không phải tạo ra xong rồi không bao giờ thay đổi.

### 32.1. Bộ regression tối thiểu

1. Một fixture nhỏ có expected output tính tay.
2. Một bộ property-based với nhiều seed cho invariants.
3. Một **golden workload profile** có generator version và seed cố định.
4. Ít nhất một workload uniform và một workload skewed.
5. Một variant locality (sequential vs random, cùng semantics).
6. Một workload có tương quan field/operation.
7. Một long-tail/burst scenario.
8. Một scenario hot writes hoặc concurrency.
9. Một test chunk/tail/edge size.
10. Một integration test database thật nếu semantics phụ thuộc DB.
11. Một end-to-end benchmark có parse/pack/compute/project.
12. Một đường đo allocations/GC khi có object churn.

### 32.2. Phiên bản hóa cả dữ liệu, generator và benchmark

Một báo cáo nên ghi:

```yaml
scenario: movement-hot-scattered
scenarioVersion: 3
generatorAlgorithm: xorshift32-fisher-yates
generatorVersion: 1
seed: 123456789
workloadSignature: example-hash-from-generated-artifact
runtime: node-version-to-record
warmupPolicy: documented
measurementPolicy: documented
metricUnit: ms-per-1000000-accesses
# Các giá trị version/hash là nhãn minh họa.
```

Không bịa một `workloadSignature` hash cụ thể nếu chưa tính thực sự. Khi generator thay code, một seed cũ có thể tạo dataset mới; hãy giữ version hoặc lưu artifact/checksum được kiểm tra.

### 32.3. Đọc kết quả hồi quy cẩn thận

Nếu phiên bản mới chậm hơn 8% trên **hot-scattered** nhưng nhanh hơn 20% trên sequential scan:

- Workload thực có tỷ lệ hai kiểu truy cập nào?
- Sự thay đổi có ảnh hưởng p95/p99 không?
- Độ phân tán phép đo có lớn hơn 8% không?
- Có thay đổi GC, allocation, memory footprint không?
- Có đổi CPU/Node/JVM/config không?
- Tất cả outputs còn tương đương không?

Đừng chỉ chọn scenario mà phiên bản của mình thắng.

## 33. Khi production drift: cập nhật profile có kiểm soát

Workload không đứng yên. Có thể sau một bản phát hành:

- Số active entities tăng.
- Một tính năng tạo burst mới.
- Hot keys chuyển theo giờ trong ngày.
- Tỷ lệ payload phiên bản cũ giảm.
- Một customer lớn tăng 100 lần traffic.
- Một loại query mới tạo nhiều JOIN fanout.
- Số worker tăng làm false sharing rõ hơn.

### 33.1. Drift không đồng nghĩa generator trước đó “sai” trong quá khứ

Một profile có thể phản ánh đúng một giai đoạn nhưng đã cũ. Nên ghi thời gian quan sát và version, ví dụ:

```text
profile source: aggregate metrics
observation window: 2026-11-01 .. 2026-11-07
generator version: v3
approval: performance team
refresh rule: quarterly or after major release
```

Các giá trị là ví dụ về metadata, không chứng minh đã quan sát production thực.

### 33.2. Tránh “điều chỉnh profile cho benchmark xanh”

Nếu một thay đổi code thất bại ở hot-key scenario, không được bỏ profile ấy chỉ vì muốn giảm số regression. Cần:

1. Xác minh profile còn đại diện cho một lớp workload có ý nghĩa.
2. Nếu không còn đại diện, ghi bằng chứng drift và version profile mới.
3. Giữ scenario cũ như historical/stress regression khi hữu ích.
4. Ghi rõ impact của thay đổi profile lên kết luận.
5. Phân biệt **mục tiêu hiệu năng** với **cấu hình dữ liệu thử**.

### 33.3. Khi chưa có số liệu thực

Có thể dùng nhiều scenario ranges và sensitivity analysis:

```text
Hot-key traffic share: 20%, 50%, 80%, 95%
Active probability:   10%, 50%, 90%
Operation mix:        read-heavy / write-heavy / scan-heavy
Dataset size:         cache-fit / cache-spill / memory-pressure
```

Mục tiêu là biết **vùng nào thuật toán thắng/thua**, không khẳng định một profile giả định là production.

## 34. Mẫu báo cáo benchmark minh bạch

Một báo cáo hữu ích có thể có cấu trúc:

```text
MỤC TIÊU
  So AoO và SoA cho random hot-key lookup kernel.

HỢP ĐỒNG ĐÚNG ĐẮN
  Cùng IDs/active/float32 values/access order.
  Exact output equality checked before measurement.

DATASET
  Entity count: 100000
  Hot entities: 1000
  Operations: 1000000
  Active probabilities: hot 0.9, cold 0.2
  Seed/generator version: recorded
  NOTE: các giá trị trên là profile thử nghiệm.

OBSERVED FINGERPRINT
  Actual hotAccessShare: [đo]
  Actual activeAccessShare: [đo]
  Unique touched, p99Hits, reuse: [đo]

ENVIRONMENT
  OS / CPU / Node or JVM build / GC / memory: [ghi]
  Concurrency / cache state / warmup: [ghi]

RESULTS
  Kernel-only median, p95, spread: [đo]
  Pack/project allocations, end-to-end: [đo]
  Memory/GC: [đo]
  Correctness mismatches: [đo]

INTERPRETATION
  Chỉ áp dụng cho các profile đã đo.
  Nêu hạn chế, uncertainty, bottleneck và các scenario phản ví dụ.
```

Các nhãn `[đo]` là **ô cần điền bằng phép đo thật**, không phải dữ liệu đã được thu thập trong bài. Không phát hành một báo cáo hiệu năng có số liệu tự suy đoán.

## 35. Những ngộ nhận thường gặp

**“Một triệu bản ghi ngẫu nhiên là dữ liệu thực tế.”** Không. Volume đúng chưa giữ skew, correlation, temporal locality, payload tails hoặc operations.

**“Random đều là một lựa chọn trung lập.”** Không. Đây là một phân bố cụ thể và có thể khác production rất nhiều.

**“Chỉ cần đúng histogram từng field.”** Không. Joint distributions và thứ tự operations có thể quyết định branch mix, cache reuse và contention.

**“1% hot entities là 1% hot accesses.”** Không. Tỷ lệ entity và tỷ lệ traffic là hai đại lượng khác.

**“20% entity active nghĩa là 20% operations gặp active.”** Không khi active tương quan với key popularity.

**“Cùng số operations thì cùng lượng công.”** Không. Một full scan và một point lookup khác chi phí.

**“Cùng histogram IDs thì cùng cache locality.”** Không. Trình tự/reuse distance có thể thay đổi.

**“Một benchmark full scan chứng minh random lookups nhanh.”** Không. Spatial/temporal locality và working set khác nhau.

**“Generator có seed thì chắc chắn giống production.”** Không. Seed chỉ giúp tái lập mô hình **đã chọn**, không chứng minh mô hình đúng.

**“Seed là đủ để tái lập mãi mãi.”** Không nếu thuật toán generator, runtime hoặc defaults thay đổi.

**“Một tỷ lệ quan sát phải bằng đúng tỷ lệ xác suất cấu hình.”** Không trừ khi generator cố tình áp exact counts.

**“Mọi samples độc lập nên tính confidence interval đơn giản.”** Không với hot-key reuse, burst và trạng thái được lấy mẫu theo entity.

**“Dữ liệu được nhóm/sort sẽ luôn cải thiện mọi thuật toán.”** Không khi sort có cost hoặc operation order mang nghĩa nghiệp vụ.

**“SoA luôn thắng vì contiguous memory.”** Không. Random hot lookups, pack/project và object access patterns có thể thay kết luận.

**“Chạy `Object.freeze` là data immutable sâu.”** Không. Typed arrays/views, nested Maps/objects và aliases cần quản lý ownership riêng.

**“ECS test đầy đủ components đại diện cho world thật.”** Không nếu production có nhiều archetypes, sparse chunks và structural churn.

**“Mọi SIMD kernel đều nhanh khi active share cao.”** Không. Tail, mask, memory access, gather/scatter và CPU/JIT đều ảnh hưởng.

**“Không có data race thì không có contention.”** Không. False sharing và shared bandwidth vẫn có thể làm chậm.

**“Bộ thử database có số dòng đúng thì optimizer chọn plan thực.”** Không. Cardinality, selectivity, skew và correlations còn quan trọng.

**“Streaming nghĩa là luôn dùng O(1) memory.”** Không khi phải giữ per-key aggregation hoặc cả graph state.

**“Benchmark average QPS đủ để dự báo p99.”** Không. Bursts, queuing, failure và concurrency có thể thống trị tail.

**“Chép raw production data là cách duy nhất giữ realism.”** Không. Synthetic generators có thể dùng aggregate metrics đã được phê duyệt mà không mang theo PII.

**“Nếu dữ liệu test có dữ liệu lỗi, kết quả càng thực tế.”** Không nhất thiết; nên tách workload hợp lệ và negative/adversarial scenarios có nhãn.

**“Một lần chạy nhanh hơn 5% chắc chắn tốt hơn.”** Không. Độ biến thiên, cache, GC và môi trường có thể lớn hơn chênh lệch ấy.

**“Có thể đổi profile khi benchmark xấu mà không ghi lại.”** Không. Làm vậy khiến số liệu không còn so sánh được.

## 36. Checklist trước khi tin một kết quả

| Nhóm | Câu hỏi kiểm tra |
| --- | --- |
| **Mục tiêu** | Đo correctness, throughput, latency hay memory/GC? |
| **Nguồn profile** | Số liệu thật đã được phép dùng hay giả định công bố rõ? |
| **Dataset** | N, bytes, field distributions, cardinality, null/outlier? |
| **Tương quan** | Joint/conditional distributions có được giữ? |
| **Hot keys** | Top-K shares, hot/cold placement, tenant skew? |
| **Thời gian** | Reuse distance, bursts, arrivals, peak-to-mean ratio? |
| **Access mix** | Random/sequential/scan, reads/writes, batch sizes? |
| **Representation** | AoO/AoS/SoA/ECS, object allocation, ID mapping? |
| **Working set** | Cache-fit/spill, hot/cold và full scans? |
| **SIMD** | Active masks, tail cases, precision? |
| **Concurrency** | Workers, contention, false sharing, barriers? |
| **Database** | Join fanout, selectivity, index stats, plans? |
| **Serialization** | UTF-8 bytes, payload tails, schema versions? |
| **Correctness** | Reference oracle, IDs, invariants, error policy? |
| **Reproducibility** | Seed, generator code version, dataset checksum? |
| **Timing** | Warmup, GC, run order, forks, outliers? |
| **End-to-end** | Pack/project/network/validation có được tính? |
| **Observability** | Workload fingerprint và môi trường được ghi? |
| **Privacy** | Data đã được phép dùng, không có PII/secrets? |
| **Drift** | Profile còn đại diện cho giai đoạn hiện tại? |

Một benchmark không cần mô phỏng mọi yếu tố. Nhưng **bất kỳ yếu tố quan trọng nào bị cố tình bỏ qua cần được nêu như một giới hạn của kết luận**.

## 37. Bài tập thực hành

### Bài tập 1: Uniform và skewed

Có 100.000 entities và 1.000.000 accesses. Giả sử 1% entities nhận 80% accesses.

**Yêu cầu:** Tính số lượt trung bình trên một hot entity và một cold entity, so với workload uniform.

**Gợi ý:** Hot: \(800\,000/1\,000=800\). Cold: \(200\,000/99\,000\approx2.02\). Uniform: 10 lượt/entity.

### Bài tập 2: Tương quan trạng thái

Cho \(P(active\mid hot)=0.9\), \(P(active\mid cold)=0.2\), hot entities = 1%, hot traffic = 80%.

**Yêu cầu:** Tính active share theo entity và theo access. Giải thích vì sao hai con số khác.

**Gợi ý:** Khoảng 20,7% và 76% trong mô hình kỳ vọng.

### Bài tập 3: Generator có seed

Dùng `generateWorkload`, tạo hai bộ với cùng profile/seed và một bộ có seed khác.

**Yêu cầu:** Kiểm tra byte sequence của `accesses` và `active` cho hai bộ giống nhau; giải thích vì sao không nên dùng `Math.random` không kiểm soát khi cần tái hiện regression.

**Gợi ý:** Assert typed array equality, ghi generator version.

### Bài tập 4: Kiểm tra hot-share

Tạo 1.000.000 accesses với `hotTrafficFraction=0.8`.

**Yêu cầu:** Tính observed hot share, chọn tolerance có lý do; nêu vì sao không phải luôn đúng tuyệt đối 0,8.

**Gợi ý:** Phân biệt random sampling và exact-count generation.

### Bài tập 5: Cùng histogram, khác thứ tự

Dùng `[A,A,A,B,B,B,C,C,C]`.

**Yêu cầu:** Tạo một sequence grouped và một sequence interleaved có cùng histogram, tính tỷ lệ consecutive equal. Tại sao locality có thể khác?

**Gợi ý:** Reuse/order khác dù frequency giống.

### Bài tập 6: Working set

Một entity có khoảng 21 byte payload cột, chưa tính overhead. Hot set 1.000 entity, full dataset 1.000.000 entity.

**Yêu cầu:** Ước lượng working set payload của hai phạm vi và nêu vì sao không thể suy chính xác cache hit rate chỉ từ số byte.

**Gợi ý:** 21 KB so với 21 MB theo đơn vị thập phân; còn cache metadata, associativity và các cột không dùng.

### Bài tập 7: Stride

Cho mảng 1.000.000 `float32`. Một phép scan đọc mỗi phần tử, một phép đọc mỗi phần tử thứ 16.

**Yêu cầu:** Vì sao không được so latency tổng rồi kết luận stride-16 nhanh hơn/chậm hơn per element nếu số reads khác? Thiết kế so sánh công bằng.

**Gợi ý:** Chuẩn hóa số accesses/bytes hữu ích và nêu mục tiêu đo.

### Bài tập 8: AoO và SoA

Dùng `toObjects` cùng `sumObjectsAtAccesses` và `sumColumnsAtAccesses`.

**Yêu cầu:** So đúng output trên cùng access stream, rồi đo cả kernel-only và conversion cost.

**Gợi ý:** Không tạo đầu vào trong vùng đo kernel-only; end-to-end phải tính pack/project.

### Bài tập 9: Tính điểm hòa vốn

SoA pack/project mất 25 ms, AoO kernel 6 ms/lượt, SoA 4 ms/lượt.

**Yêu cầu:** Tính số lượt nguyên tối thiểu để SoA thắng theo mô hình.

**Gợi ý:** \(25+4F<6F\Rightarrow F>12.5\), nên \(F\ge13\).

### Bài tập 10: SIMD tail

Một kernel SIMD xử lý W=8 lanes.

**Yêu cầu:** Liệt kê testcase N=0,1,7,8,9,15,16,17; kiểm chứng không ghi vượt buffer và kết quả giống scalar reference.

**Gợi ý:** N không chia hết W cần tail handling.

### Bài tập 11: ECS signatures

Một world có bốn archetypes như phần 11, và 30% events là add/remove components.

**Yêu cầu:** Thiết kế profile về chunk occupancy, structural migration và system access thay vì chỉ số entity của từng archetype.

**Gợi ý:** Có trạng thái theo frame, mapping ID, barrier và churn.

### Bài tập 12: False sharing và hot writes

Hai workers cập nhật hai counters khác field nhưng có thể cùng cache line; một trường hợp khác là cả hai cùng update một counter non-atomic.

**Yêu cầu:** Phân biệt false sharing với data race, nêu cách thiết kế test và cách giảm contention.

**Gợi ý:** Per-worker partial counters + merge; atomics/ownership cho cùng state.

### Bài tập 13: Join fanout

Một order có 3 lines và 4 payment records.

**Yêu cầu:** Nếu join trực tiếp cả hai quan hệ 1:N, có thể có bao nhiêu joined rows? Vì sao `SUM(lineAmount)` bị nhân?

**Gợi ý:** 12 joined rows; aggregate riêng theo order trước khi join summaries.

### Bài tập 14: Long-tail payload

90% messages 1 KiB, 9% 32 KiB, 1% 1 MiB.

**Yêu cầu:** Tạo generator theo bucket và đo p50/p99/max. Nêu việc cố tạo một payload “đúng mean” sẽ bỏ sót đường xử lý nào.

**Gợi ý:** Buffer/GC spikes, chunking, size limit và p99.

### Bài tập 15: Burst và queue

Hai workload cùng 1.000 ops/s trung bình: một đều, một có peak 10×.

**Yêu cầu:** Thiết kế arrival trace và đo p95/p99, pool queue wait, retry rate. Vì sao average throughput chưa đủ?

**Gợi ý:** Độ trễ hàng đợi phi tuyến ở đỉnh tải và backpressure.

### Bài tập 16: Stratified tests

0,1% requests có payload rất lớn và gây một nhánh parser đặc biệt.

**Yêu cầu:** Vì sao lấy 100 requests random có thể không gặp nhánh? Thiết kế bộ test tăng tỷ lệ các trường hợp hiếm mà không báo kết quả như tỷ lệ production.

**Gợi ý:** Functional edge corpus riêng; performance mix dùng weights tương ứng quan sát.

### Bài tập 17: Database multi-tenant

Một tenant chiếm 70% orders và nhiều khách có 1 order, một khách có 1 triệu orders.

**Yêu cầu:** Thiết kế test data giữ skew/foreign keys. Nêu query/filter parameter cần thử và cách so `EXPLAIN`.

**Gợi ý:** Cardinality và parameter selectivity ảnh hưởng index/join plan.

### Bài tập 18: Workload drift

Sau ba tháng, hot access share thay từ 0,8 xuống 0,5 và scan share tăng.

**Yêu cầu:** Khi nào cần version profile? Làm sao giữ regression lịch sử mà vẫn cập nhật đại diện?

**Gợi ý:** Lưu windows/metrics, tạo profile version mới, giữ old profile như stress scenario khi còn ý nghĩa.

### Bài tập 19: Privacy

Nhóm muốn copy raw production logs có email, token và device IDs để test.

**Yêu cầu:** Đề xuất pipeline thu thập aggregate metrics và sinh synthetic IDs; liệt kê những thông tin không được đưa vào fixture công khai.

**Gợi ý:** Data minimization, aggregation thresholds, quyền truy cập và retention.

### Bài tập 20: Thiết kế báo cáo A/B

So một kernel AoO với SoA. SoA nhanh hơn 8% trên full scan nhưng chậm hơn 10% trên hot random lookups.

**Yêu cầu:** Những thông tin nào cần có trước khi chọn? So kết quả theo workload mix, run-to-run variation, memory/GC, pack/project, correctness và môi trường.

**Gợi ý:** Không chỉ chọn scenario mà một giải pháp thắng; xây sensitivity analysis.

## 38. Ghi nhớ

**Giữ dữ liệu thử sát với thực tế** không có nghĩa chép nguyên dữ liệu production. Nó nghĩa là **xác định, bảo tồn và kiểm chứng những đặc trưng phân bố và mẫu truy cập quyết định hành vi của hệ thống**.

Các nguyên tắc quan trọng:

- **Tách dataset, operation stream và môi trường:** cùng số records nhưng thứ tự và loại operations khác có thể tạo kết quả hiệu năng khác.
- **Không mặc định uniform random:** hot keys, long tails và tenant skew có thể thay cache, lock contention và query plans.
- **Giữ tương quan:** tỷ lệ active theo entity khác tỷ lệ active theo access nếu key popularity và trạng thái liên quan nhau.
- **Giữ tính thời gian:** reuse distance, sliding windows, bursts, peak arrivals và read/write phases quyết định tail latency.
- **Đo working set và locality:** full scans, random lookups, strides và chunk access không thay thế nhau trong benchmark.
- **So cùng bài toán:** AoO và SoA phải dùng cùng input, cùng access order, cùng output contract; đo pack/project khi quyết định end-to-end.
- **Kiểm thử dynamic data:** ECS archetypes/churn, SIMD masks/tails, concurrent ownership và DB join fanout cần các profile chuyên biệt.
- **Có fingerprint và seed/version:** một workload phải tái tạo được và xác minh được nó có những phân bố nào.
- **Không đánh đổi quyền riêng tư:** dùng aggregate metrics được phép và synthetic generators thay vì sao chép dữ liệu nhạy cảm tùy tiện.
- **Luôn phân biệt tính đúng với tính đại diện:** functional oracle bảo vệ bất biến; workload profile bảo vệ ý nghĩa của phép đo hiệu năng.

Trong **DATA_ORIENTED_PROGRAMMING**, biểu diễn rõ hợp đồng, giảm mutation chia sẻ và tách xử lý khỏi mô hình dữ liệu chỉ phát huy đầy đủ khi ta kiểm thử **đúng hình dạng dữ liệu và đúng cách dữ liệu được sử dụng**. Một benchmark tốt không hứa một layout luôn thắng; nó chỉ ra **layout hoặc thuật toán nào hoạt động tốt trong những điều kiện được đo, điều kiện nào gây giới hạn và bằng chứng nào giúp người khác tái kiểm chứng kết luận**.



