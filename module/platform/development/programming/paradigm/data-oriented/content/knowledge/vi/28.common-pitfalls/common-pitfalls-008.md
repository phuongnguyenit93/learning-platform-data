# Chia nhỏ công việc quá mức hoặc tạo false sharing

> **Chương:** Lỗi thường gặp  
> **Module:** DATA_ORIENTED_PROGRAMMING — lập trình lấy dữ liệu làm trung tâm: mô hình dữ liệu rõ hợp đồng, kiểm soát trạng thái biến đổi, tách xử lý khỏi biểu diễn dữ liệu; cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD theo workload thực.  
> **Trọng tâm:** Hai lỗi tối ưu hóa song song dễ bị nhầm lẫn: **tạo quá nhiều đơn vị công việc nhỏ** và **để các luồng/worker ghi vào những biến khác nhau nhưng nằm trên cùng cache line** (*false sharing*).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt overhead lập lịch/chuyển giao task với chi phí đồng bộ bộ nhớ do false sharing.
2. Giải thích vì sao nhiều worker hoặc nhiều task hơn không đồng nghĩa chạy nhanh hơn.
3. Dựng mô hình chi phí đơn giản để ước tính khi nào chia việc thành chunk là hợp lý.
4. Chọn cách phân vùng theo **dải liên tiếp**, **khối nhỏ động** hoặc **work stealing** tùy khối lượng và độ lệch dữ liệu.
5. Phân biệt concurrency, parallelism, task, thread, process và SIMD lane.
6. Hiểu cách cache line/coherence làm hai biến logic độc lập vẫn ảnh hưởng nhau khi cùng bị ghi.
7. Nhận diện **false sharing**, **true sharing**, **data race** và **memory bandwidth bottleneck**.
8. Áp dụng các biện pháp tránh false sharing như per-worker state, padding/alignment, local reduction và ownership partition.
9. Hiểu rủi ro của false sharing trong SoA, ECS, counter arrays, job queues và shared buffers.
10. Viết ví dụ C++ với atomic counters, đối chiếu các ô liền nhau và các ô được tách theo cache line.
11. Viết ví dụ Node.js `worker_threads` + `SharedArrayBuffer` + `Atomics` để minh họa cơ chế ghi nhiều worker.
12. Kiểm tra tính đúng đắn khi thay phân vùng, bao gồm phần dư cuối, total, identity, aliasing, lỗi partial và retry.
13. Đo đúng throughput, p95/p99, CPU, allocation/GC, memory bandwidth và thời gian lập lịch trên workload đại diện.
14. Biết khi nào tăng granularity, giảm số worker, thay layout hay quay lại xử lý tuần tự là lựa chọn tốt hơn.
15. Giải thích đánh đổi của chunking/padding đối với bộ nhớ, locality, NUMA và chi phí bảo trì.
16. Xây dựng thí nghiệm có thể tái lập và tiêu chí giữ/bỏ tối ưu, thay vì kết luận từ một microbenchmark.

## 2. Hai lỗi khác nhau có thể tạo cùng triệu chứng: CPU cao mà ít việc hoàn thành

Một service xử lý một triệu số theo lô. Nhóm phát triển muốn tận dụng nhiều lõi CPU nên tạo một task cho từng phần tử. Mỗi task chỉ thực hiện vài phép cộng rồi ghi kết quả.

Kết quả có thể **chậm hơn một vòng lặp tuần tự**, vì:

- Mỗi task phải được tạo, đưa vào queue, lấy ra, theo dõi completion hoặc trả kết quả.
- Các task có thể tranh chấp worker pool, allocator, queue lock và scheduling.
- Chi phí điều phối lớn hơn chi phí tính toán trong task.
- Việc truy cập dữ liệu rải rác phá locality, tăng cache misses.
- Kết quả trung gian có thể được ghi vào các vùng nhớ có chung cache line, gây coherence traffic.

**Lỗi 1 — Quá nhỏ:** Một task làm quá ít công việc so với chi phí tạo/sắp xếp/chuyển giao nó.

**Lỗi 2 — False sharing:** Các worker ghi **các ô nhớ logic khác nhau**, nhưng các ô cùng nằm trên một đơn vị coherence của cache, khiến cache line liên tục chuyển trạng thái sở hữu giữa các lõi.

Hai lỗi có thể xuất hiện cùng lúc, nhưng phương án sửa không giống nhau. Gộp task giúp giảm scheduling overhead; tách các vùng ghi hoặc dùng per-worker accumulators giúp giảm false sharing.

### 2.1. Hình dung

```text
THIẾT KẾ XẤU (minh họa)
Task 1 -> update result[0]  ┐
Task 2 -> update result[1]  ├─ rất nhiều task
Task 3 -> update result[2]  ┤
...                         ┘

Worker A writes result[0] ──┐
Worker B writes result[1] ──┴─ có thể cùng một cache line
                                      |
                                      v
                         coherence invalidation/ping-pong


THIẾT KẾ CẦN THỬ
Worker A -> xử lý dải [0, 4096)       -> local sum A
Worker B -> xử lý dải [4096, 8192)    -> local sum B
Worker C -> xử lý dải [8192, 12288)   -> local sum C
...
Sau khi tất cả xong: reduce local sums theo hợp đồng.
```

Đây là mô hình tư duy, không phải cam kết mọi dải 4.096 phần tử đều tối ưu. Kích thước chunk, số worker và vị trí dữ liệu phải được chọn bằng số đo.

## 3. Đặt vấn đề trong tư duy Data-Oriented Programming

DOP không chỉ “viết dữ liệu vào mảng liên tục”. Khi có xử lý song song, ta còn phải thiết kế:

- **Data shape:** phần tử, cột và kích thước vùng nhớ.
- **Access pattern:** đọc tuần tự, ghi riêng, đọc/ghi giao nhau hoặc truy cập ngẫu nhiên.
- **Ownership:** worker nào có quyền ghi vào vùng nào, trong bao lâu.
- **Mutation boundary:** khi nào kết quả chuyển từ scratch state sang committed state.
- **Workload:** tổng khối lượng, độ lệch công việc, tỉ lệ đọc/ghi, số worker thực sự chạy.
- **External contract:** input/output, count, stable IDs, precision, error policy và order nếu có.
- **Bottleneck:** CPU compute, memory bandwidth, cache coherence, queue, I/O hay GC.

Một data layout tốt cho scan tuần tự trên một lõi chưa chắc tốt khi nhiều lõi cùng ghi. Tương tự, một thiết kế tăng throughput khi mảng rất lớn có thể làm p99 của những request nhỏ tệ hơn.

### 3.1. Ba cấp độ song song dễ bị đánh đồng

| Cấp độ | Ví dụ | Chi phí quan trọng |
| --- | --- | --- |
| **SIMD** trong một core | Vector xử lý 4–16 phần tử/lượt tùy kiểu và ISA | Layout, alignment, tail, precision |
| **Task concurrency** | Promise/task queue, async jobs | Scheduling, I/O, backpressure |
| **CPU parallelism** | Nhiều OS threads/workers trên nhiều cores | Worker startup, synchronization, cache coherence, bandwidth |

Một `Promise` đơn thuần trong JavaScript không tự biến vòng lặp CPU-bound thành nhiều luồng song song; cần worker threads/processes hoặc cơ chế thực thi song song tương đương. Ngược lại, một vòng SIMD chạy trong một thread có thể hiệu quả mà không cần tạo nhiều tasks.

## 4. Granularity: đơn vị công việc lớn đến đâu?

*Granularity* (độ hạt) là lượng công việc một task xử lý trước khi cần điều phối hoặc đồng bộ tiếp.

- **Fine-grained:** nhiều task nhỏ, dễ cân bằng tải nhưng chi phí scheduling lớn.
- **Coarse-grained:** ít task lớn, amortize overhead tốt nhưng có thể khó cân bằng nếu tasks không đều.
- **Chunked:** gom nhiều phần tử liên tiếp thành một task, chọn kích thước đủ lớn để compute thắng overhead.

### 4.1. Mô hình chi phí đơn giản

Giả sử:

- `N`: số phần tử.
- `c`: thời gian xử lý trung bình của một phần tử khi chạy một luồng.
- `g`: số phần tử mỗi task.
- `h`: chi phí phụ thuộc vào số task (tạo, enqueue, bookkeeping).
- `P`: số worker hiệu dụng.

Số task xấp xỉ:

\[
K = \left\lceil \frac{N}{g} \right\rceil
\]

Một mô hình định hướng (không phải dự báo chính xác):

\[
T_{\text{parallel}} \approx
T_{\text{setup}} +
\frac{Nc}{P} +
Kh +
T_{\text{sync}} +
T_{\text{memory}} +
T_{\text{imbalance}}
\]

`T_sync` gồm coordination/reduction, `T_memory` gồm chi phí locality/coherence/traffic, `T_imbalance` phản ánh worker chờ phần việc dài nhất. Trong thực tế, các thành phần có thể chồng lấp; công thức chỉ giúp nghĩ về các nguồn chi phí.

### 4.2. Khi task quá nhỏ

Nếu `g=1`, số task bằng `N`. Với một triệu phần tử, phải quản lý khoảng một triệu task. Ngay cả khi h rất nhỏ, tổng chi phí điều phối có thể đáng kể.

Ví dụ **giả định để tính nhẩm**, không phải số đo máy thật:

- `h = 20 µs/task`.
- `c = 100 ns/phần tử`.
- Task chỉ có 10 phần tử, compute chỉ khoảng 1 µs.
- Scheduling 20 µs lớn hơn compute 20 lần.

Như vậy nhân thêm worker không sửa được việc giao quá ít việc cho mỗi task.

### 4.3. Điều kiện thô để amortize overhead

Nếu muốn overhead/task không quá một phần `ε` so với compute/task:

\[
\frac{h}{gc} \le \varepsilon
\quad\Rightarrow\quad
g \ge \frac{h}{\varepsilon c}
\]

Với `h=20 µs`, `c=100 ns` và mục tiêu overhead tối đa 10% compute:

\[
g \ge \frac{20\,000\,ns}{0.1\times100\,ns}=2000
\]

2.000 phần tử/task chỉ là ước lượng ban đầu. Nó chưa xét số cores, cache, tốc độ memory, độ lệch workload và số mẫu. Đừng hard-code 2.000 chỉ vì phép tính này.

### 4.4. Khi task quá lớn

Nếu chia một triệu phần tử thành đúng một task, việc xử lý vẫn tuần tự. Nếu có 8 cores nhưng chỉ tạo 2 tasks, tối đa 2 workers có việc trong đa số thời gian. Nếu task đầu xử lý vùng rất nặng còn task sau rất nhẹ, worker thứ hai có thể phải chờ.

Điểm cân bằng phụ thuộc **chi phí một task** và **độ chênh khối lượng giữa các task**, không chỉ số lượng phần tử.

## 5. Dấu hiệu task quá nhỏ trong profiler và telemetry

Một vài triệu chứng điển hình:

- CPU ở mức cao nhưng throughput không tăng khi thêm threads.
- Thời gian đáng kể ở scheduler, task queue, alloc/free hoặc các callbacks completion.
- Rất nhiều task có runtime nhỏ hơn chi phí dispatch.
- Context switches, lock contention hoặc queue synchronization tăng.
- GC/allocation tăng do tạo Promise/closure/job objects.
- P95/p99 tăng khi có nhiều requests cùng dùng worker pool.
- Cùng logic chạy tuần tự nhanh hơn với batch nhỏ.
- Tăng batch size cải thiện performance dù số phép tính không đổi.

Tuy nhiên, một số triệu chứng trên cũng do contention ở database, bandwidth hoặc false sharing. Cần đối chiếu profiler/hardware counters và thí nghiệm thay đổi từng biến.

### 5.1. Đừng suy ra bottleneck từ CPU % duy nhất

CPU 100% không nói rõ compute hữu ích hay cache-coherence stalls. CPU utilization thấp cũng không chứng minh code hiệu quả: có thể worker đang chờ I/O hoặc lock. Cần latency, throughput, run queue, stall counters hoặc tracing phù hợp.

### 5.2. Đo “thời gian thực sự làm việc”

Tách các mốc:

```text
received job
    |
    v
enqueue
    |
    v
worker dequeues       (queue wait)
    |
    v
start compute
    |
    v
finish compute        (compute duration)
    |
    v
merge / commit        (coordination)
    |
    v
ACK / response        (end-to-end duration)
```

Nếu compute mỗi task chỉ 2 µs nhưng enqueue/dequeue/merge tốn 50 µs, nên xem lại granularity. Nếu worker compute chiếm đa số nhưng vẫn chậm khi thêm cores, hãy xem coherence, cache, bandwidth và load balance.

## 6. Chia công việc theo dải liên tiếp

Khi mọi phần tử có chi phí gần như nhau, chia theo dải liên tiếp thường đơn giản và có locality tốt.

### 6.1. Quy tắc bao phủ

Với tổng `N` và chunk size `g>0`:

\[
C_i = [i\cdot g,\;\min((i+1)g,N))
\]

Các chunk không giao nhau theo index, phủ toàn bộ `[0,N)` và chunk cuối có thể ngắn.

### 6.2. Code TypeScript tạo kế hoạch

```ts
type Range = Readonly<{ begin: number; end: number }>;

function splitIntoRanges(
  length: number,
  chunkSize: number
): Range[] {
  if (
    !Number.isSafeInteger(length) || length < 0 ||
    !Number.isSafeInteger(chunkSize) || chunkSize <= 0
  ) {
    throw new RangeError("Invalid length or chunk size");
  }

  const ranges: Range[] = [];

  for (let begin = 0; begin < length; begin += chunkSize) {
    ranges.push({
      begin,
      end: Math.min(length, begin + chunkSize)
    });
  }

  return ranges;
}
```

`length=0` trả mảng rỗng, phù hợp với không có việc. Nếu một hệ thống muốn tạo đúng một empty task, đó phải là contract khác.

### 6.3. Assertion không mất hoặc xử lý trùng index

```ts
function assertExactCoverage(
  length: number,
  ranges: readonly Range[]
): void {
  let cursor = 0;

  for (const range of ranges) {
    if (
      range.begin !== cursor ||
      !Number.isSafeInteger(range.end) ||
      range.end <= range.begin ||
      range.end > length
    ) {
      throw new Error("Missing, overlapping or invalid range");
    }
    cursor = range.end;
  }

  if (cursor !== length) {
    throw new Error("Tail was not processed");
  }
}
```

Assertion yêu cầu ranges được sắp theo begin. Nếu scheduler trả ranges theo thứ tự hoàn thành bất kỳ, hãy sort **metadata ranges** hoặc dùng occurrence counters, không yêu cầu output hoàn thành đúng thứ tự nếu domain không cần.

### 6.4. Test kích thước ranh giới

```ts
for (const n of [0, 1, 7, 8, 9, 63, 64, 65, 127]) {
  for (const g of [1, 2, 8, 32, 64, 1000]) {
    const ranges = splitIntoRanges(n, g);
    assertExactCoverage(n, ranges);
  }
}
```

Khi `N` không chia hết `g`, tail phải được xử lý. Đây là nguyên nhân lỗi thường gặp khi kết hợp chunking với SIMD.

## 7. Static partitioning, dynamic scheduling và work stealing

### 7.1. Chia tĩnh

Mỗi worker nhận một dải tương đối lớn được xác định trước.

**Phù hợp:** mỗi phần tử tốn thời gian gần bằng nhau, dữ liệu liên tục, số worker cố định và ít thay đổi.

**Ưu điểm:** ít scheduling, memory locality dễ dự đoán, ownership rõ.

**Nhược điểm:** worker được giao chunk nặng có thể trở thành bottleneck, những worker khác idle.

### 7.2. Dynamic queue

Task được chia thành các chunk vừa phải, workers lấy chunk tiếp theo khi rảnh.

**Phù hợp:** chi phí xử lý biến thiên theo phần tử/partition.

**Ưu điểm:** cân bằng tải tốt hơn nếu có nhiều chunk hơn worker.

**Nhược điểm:** queue contention và scheduling overhead tăng; chunk quá nhỏ thì trở về lỗi ban đầu.

### 7.3. Work stealing

Mỗi worker thường có queue riêng; worker rảnh có thể lấy việc từ worker bận. Nó có thể giảm mất cân bằng và global queue contention trong một số runtime.

Nhưng work stealing không miễn phí: task bookkeeping, stealing, cache misses và data migration vẫn có chi phí. Không chắc nó tốt hơn static partition trên workload đồng đều, truy cập liên tục.

### 7.4. Quy tắc thực nghiệm

| Workload | Bắt đầu thử | Rủi ro cần đo |
| --- | --- | --- |
| Mỗi phần tử cùng số phép tính | Static contiguous ranges | Cores không được dùng hết |
| Mỗi item có chi phí không đều | Dynamic chunks đủ lớn | Queue pressure |
| Nhiều tasks độc lập lớn | Worker pool/work stealing | Task transfer/stealing |
| Mỗi phần tử vài phép tính | Sequential hoặc SIMD trên một worker | Overhead lớn hơn compute |
| Nhiều người dùng cùng gửi job | Bounded pool + backpressure | Oversubscription, p99 |
| Thao tác IO-bound | Async I/O có quota | Queue/memory, không phải cache core |

Đừng chọn scheduling policy theo tên gọi hấp dẫn; chọn theo sự phân bố chi phí công việc và tài nguyên thật.

## 8. Worker count, oversubscription và giới hạn tải

### 8.1. Số workers không bằng số cores hữu dụng

Máy có 16 logical CPUs không đồng nghĩa 16 worker CPU-bound luôn nhanh hơn 8. Hyperthreading/SMT, bộ nhớ, container CPU quota và công việc khác cùng chạy đều ảnh hưởng throughput.

Một service có 8 request đồng thời, mỗi request tự tạo 16 threads, có thể tạo 128 workers tranh chấp cùng vài cores. Khi đó context switching, cache thrash và p99 có thể xấu hơn rõ rệt.

### 8.2. Giới hạn pool và bytes in flight

Cần xác định:

- Worker pool có bao nhiêu CPU workers.
- Số job đang chạy và job đang chờ tối đa.
- Mỗi job sở hữu bao nhiêu scratch memory.
- Deadline/cancellation của request.
- Chính sách từ chối, xếp hàng hoặc giảm tốc khi queue đầy.
- Các job có độc lập hay tranh shared counters/state.

Một queue không giới hạn không tự trở nên an toàn nhờ các job nhỏ. Nếu producer nhanh hơn consumer trong thời gian dài, memory backlog sẽ tăng.

### 8.3. Khi nào nên giữ tuần tự?

- `N` nhỏ, compute per-element thấp.
- Phần lớn latency nằm ở parse/network/DB.
- Việc phối hợp workers phức tạp hơn lợi ích.
- Dữ liệu phải cập nhật một nguồn trạng thái có transaction mạnh.
- Numeric determinism bị ảnh hưởng đáng kể bởi parallel reduction.
- Thử nghiệm cho thấy p95/p99 hoặc peak memory xấu hơn.

Một vòng lặp tuần tự có locality tốt là baseline nghiêm túc, không phải “chưa tối ưu”.

## 9. False sharing: nhiều biến độc lập vẫn tranh cùng cache line

CPU thường đưa dữ liệu giữa memory hierarchy và cache theo **cache line** chứ không từng biến riêng. Trên nhiều CPU phổ biến, kích thước cache line là 64 byte, nhưng đây **không phải cam kết chung cho mọi CPU và runtime**.

Giả sử có hai bộ đếm 8 byte:

```text
Cache line giả định 64 B:
+---------+---------+------------------------------------------+
| countA  | countB  |          các byte khác                   |
| 8 B     | 8 B     |                                          |
+---------+---------+------------------------------------------+
   Core 0     Core 1
   writes     writes
```

Về logic:

- Core 0 chỉ cập nhật `countA`.
- Core 1 chỉ cập nhật `countB`.
- Không worker nào đọc/ghi biến của worker kia.
- Hai counters không có data race nếu từng worker sở hữu vùng riêng hoặc sử dụng atomic thích hợp.

Nhưng nếu hai biến cùng cache line, ghi của một core có thể khiến các bản copy cache line của core khác bị invalidated/đổi trạng thái ownership. Hai core “giành” cùng line dù chúng không chia sẻ biến logic.

**False sharing** là tranh chấp ở cấp cache/coherence đối với dữ liệu **không thực sự cần chia sẻ về mặt logic**.

### 9.1. Vì sao từ “false” không có nghĩa không có tác hại?

Nó *false* ở mức ý nghĩa chương trình: các biến độc lập. Nhưng coherence traffic, stalls và performance regression có thể rất thật.

### 9.2. Đây không nhất thiết là lỗi kết quả

Nếu mỗi worker tăng một `std::atomic` riêng hoặc chỉ ghi một vị trí riêng được phân vùng an toàn, kết quả vẫn đúng. Hệ thống chỉ chậm vì cache line ping-pong. Không nhầm false sharing với data race hoặc lost update.

### 9.3. Không phải mọi hai biến liền nhau đều gây false sharing

Cần điều kiện:

1. Các vị trí nằm cùng đơn vị coherence trên phần cứng đang chạy.
2. Có nhiều core/threads liên tục **ghi** vào các vị trí đó trong khoảng thời gian chồng lấp.
3. Coherence traffic ảnh hưởng đáng kể đến performance.

Chỉ đọc chung một line thường không gây ping-pong theo cùng cách. Việc có hai biến kề nhau mà chỉ một thread ghi cũng không phải nguyên nhân false sharing giữa threads.

## 10. Cache coherence dưới góc nhìn người viết ứng dụng

Nhiều hệ thống CPU dùng giao thức coherence có trạng thái gần với các mô hình MESI/MOESI. Không cần ghi nhớ hết trạng thái để nhận diện lỗi.

### 10.1. Diễn biến khái niệm

```text
Core A                         Core B
  |                               |
  | owns line L to write countA   |
  |------ invalidate L ---------->|
  |                               |
  |                               | wants to write countB
  |<------ ownership request -----|
  | loses write ownership of L    |
  |                               | writes countB
  | wants to update countA        |
  |------ ownership request ----->|
  |                               |
  |  ... lặp lại khi hai core liên tục ghi ...
```

Tên trạng thái thực tế khác nhau theo kiến trúc, chính sách cache, topology và compiler. Sơ đồ mô tả **cơ chế có thể tạo ping-pong**, không phải trace chính xác của mọi chip.

### 10.2. Coherence granularity khác object boundary

C++ struct fields, elements của typed array hoặc component columns có thể nằm trên cùng line dù trong source code chúng là hai đối tượng riêng. Bộ nhớ vật lý không hiểu “entity A” hay “counter của worker B”.

### 10.3. Cache line size có thể khác nhau

Padding giả định 64 B là phép thử hay dùng, nhưng không phải portability contract. Trên C++, `std::hardware_destructive_interference_size` (C++17, khi triển khai hỗ trợ) có thể cung cấp gợi ý cho việc tách object để tránh destructive interference; nó không bảo đảm một benchmark nhanh hơn trên mọi máy.

### 10.4. Coherence khác bộ nhớ nhất quán của ngôn ngữ

Padding giúp tránh tranh line; nó **không** sửa data race hoặc thiếu đồng bộ. Một phép ghi không atomic vào cùng biến từ hai threads vẫn có thể sai dù mỗi biến được canh hàng. Phải giải quyết correctness bằng ownership/atomics/locks trước, rồi mới tối ưu false sharing.


## 11. Phân biệt false sharing, true sharing, data race và các bottleneck khác

Các khái niệm dễ bị dùng lẫn nhau dù nguyên nhân và cách sửa khác nhau.

| Hiện tượng | Các worker thực sự đụng vùng dữ liệu nào? | Vấn đề chính | Hướng xử lý |
| --- | --- | --- | --- |
| **False sharing** | Ghi các biến riêng nhưng cùng cache line | Coherence traffic ngoài ý muốn | Tách vùng ghi, padding, local reduction |
| **True sharing** | Đọc/ghi **cùng biến** có chủ đích | Cần chia sẻ/synchronization thật | Sharding, giảm tần suất ghi, thuật toán khác |
| **Data race** | Truy cập xung đột không đồng bộ hợp lệ | Sai/không xác định theo memory model | Ownership, atomics, locks, transactions |
| **Lock contention** | Chờ cùng mutex/critical section | Serialization và blocking | Giảm critical section, sharding |
| **Memory bandwidth** | Nhiều workers đọc/ghi các line riêng | Băng thông DRAM/cache giới hạn | Giảm bytes, locality, nén/layout |
| **Cache capacity misses** | Working set vượt cache | Dữ liệu liên tục bị đẩy khỏi cache | Tiling, batching, giảm working set |
| **Task overhead** | Quá nhiều đơn vị công việc nhỏ | Enqueue/dequeue/callback/alloc | Gộp chunk, giảm số tasks |
| **Load imbalance** | Worker có lượng việc không bằng nhau | Worker rảnh chờ worker nặng | Dynamic chunks/work stealing |

### 11.1. Ví dụ true sharing

Mọi worker đều cập nhật cùng một biến `globalCount` qua `fetch_add`. Đây là true sharing: có một counter logic duy nhất và mọi worker thật sự cùng viết vào nó.

Padding counter đó không sửa được việc tất cả vẫn ghi **cùng địa chỉ**. Cần phân chia counter theo worker/partition, cộng local rồi merge hoặc thay mô hình aggregation.

### 11.2. Ví dụ false sharing

Mỗi worker có một atomic riêng trong `counters[workerId]`, các vị trí liền nhau. Logic không cần synchronization giữa workers khi tăng counters riêng, nhưng cache line chứa nhiều counters có thể di chuyển liên tục giữa cores.

### 11.3. Ví dụ data race

Hai C++ threads cùng thực hiện `plainCounter++` trên một biến `int` không được đồng bộ. Đây không phải vấn đề “chỉ chậm”: theo C++ memory model, việc truy cập xung đột không có quan hệ happens-before gây **undefined behavior**. Phải sửa correctness trước.

Trong JavaScript, một `SharedArrayBuffer` có thể được truy cập từ nhiều worker. Hãy dùng `Atomics` với typed arrays phù hợp cho shared read-modify-write, hoặc phân vùng độc quyền và giao thức đồng bộ rõ. Không suy ra “hai worker không data race” chỉ từ việc code chạy không lỗi.

### 11.4. Chẩn đoán khác nhau như thế nào?

- Gộp 1.000 tasks thành 10 mà throughput cải thiện → overhead dispatch có thể là vấn đề.
- Giữ nguyên số tasks và thuật toán nhưng pad per-worker counters, throughput cải thiện → false sharing là giả thuyết đáng kiểm tra.
- Thay shared global counter bằng local reduction, throughput cải thiện → có thể đang sửa true sharing **và** coherence contention.
- Đọc dữ liệu nhiều hơn và worker thêm không cải thiện → bandwidth/capacity có thể là giới hạn.
- Kết quả không ổn định hoặc sai khi chạy nhiều threads → nghi vấn data race, lost update hoặc visibility/lifecycle.

Không thể kết luận chính xác chỉ từ một phép so thời gian; cần thí nghiệm kiểm soát và công cụ profiling/hardware counters khi có sẵn.

## 12. Ví dụ C++: hai atomic counters nằm sát nhau

C++ phù hợp minh họa vì cho phép quản lý bố trí object và `std::atomic` rõ ràng. Demo dùng relaxed atomic increments: mỗi counter được cập nhật riêng bởi một thread; `join` là ranh giới đồng bộ trước khi đọc kết quả.

### 12.1. Hai counters liên tiếp

```cpp
#include <atomic>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <thread>

using Clock = std::chrono::steady_clock;

struct PackedCounters {
    std::atomic<std::uint64_t> a{0};
    std::atomic<std::uint64_t> b{0};
};

template <class A, class B>
double runCounters(
    A& a,
    B& b,
    std::uint64_t iterations
) {
    a.store(0, std::memory_order_relaxed);
    b.store(0, std::memory_order_relaxed);

    const auto start = Clock::now();

    std::thread workerA([&] {
        for (std::uint64_t i = 0; i < iterations; ++i) {
            a.fetch_add(1, std::memory_order_relaxed);
        }
    });

    std::thread workerB([&] {
        for (std::uint64_t i = 0; i < iterations; ++i) {
            b.fetch_add(1, std::memory_order_relaxed);
        }
    });

    workerA.join();
    workerB.join();

    const auto stop = Clock::now();

    if (a.load(std::memory_order_relaxed) != iterations ||
        b.load(std::memory_order_relaxed) != iterations) {
        throw std::runtime_error("Counter mismatch");
    }

    return std::chrono::duration<double, std::milli>(
        stop - start
    ).count();
}
```

Bổ sung `#include <stdexcept>` khi biên dịch đoạn này; cùng ví dụ ở mục 13 sẽ cho file `main` hoàn chỉnh. Hai atomic là hai biến logic khác nhau, nên kết quả đúng và không có data race đối với increments. Nếu `a` và `b` cùng một coherence line, nhiều lần `fetch_add` có thể chậm do false sharing.

### 12.2. Vì sao memory_order_relaxed vẫn có thể chậm?

`std::memory_order_relaxed` vẫn cung cấp atomicity cho biến đó, nhưng không áp đặt thứ tự liên biến như acquire/release. Trên phần cứng coherent multicore, atomic write vẫn cần tương tác với cache coherence. Relaxed không làm cache line ping-pong biến mất.

### 12.3. Cẩn thận với một lần đo

Nếu hai threads chạy trên cùng một physical core, hoặc hệ điều hành không đặt chúng trên các cores riêng, bạn có thể không quan sát thấy false sharing rõ. Nếu mỗi thread chỉ tăng 100 lần, thread startup có thể chiếm phần lớn thời gian. Bench cần đủ iterations, nhiều lần đo và môi trường có ít tác vụ khác.

## 13. Padding/alignment: tách counters ra các line khác nhau

Một biện pháp là tách mỗi counter để không chia sẻ destructive-interference region với counter khác.

### 13.1. C++ minh họa với `alignas(64)`

```cpp
#include <atomic>
#include <chrono>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <thread>

using Clock = std::chrono::steady_clock;

struct PackedCounters {
    std::atomic<std::uint64_t> a{0};
    std::atomic<std::uint64_t> b{0};
};

struct alignas(64) PaddedCounter {
    std::atomic<std::uint64_t> value{0};
};

template <class A, class B>
double runCounters(
    A& a,
    B& b,
    std::uint64_t n
) {
    a.store(0, std::memory_order_relaxed);
    b.store(0, std::memory_order_relaxed);
    const auto start = Clock::now();

    std::thread left([&] {
        for (std::uint64_t i = 0; i < n; ++i) {
            a.fetch_add(1, std::memory_order_relaxed);
        }
    });

    std::thread right([&] {
        for (std::uint64_t i = 0; i < n; ++i) {
            b.fetch_add(1, std::memory_order_relaxed);
        }
    });

    left.join();
    right.join();

    const auto stop = Clock::now();

    if (a.load(std::memory_order_relaxed) != n ||
        b.load(std::memory_order_relaxed) != n) {
        throw std::runtime_error("Incorrect counter");
    }

    return std::chrono::duration<double, std::milli>(
        stop - start
    ).count();
}

int main() {
    constexpr std::uint64_t n = 5'000'000;

    PackedCounters packed;
    PaddedCounter padded[2];

    const double tPacked = runCounters(
        packed.a, packed.b, n
    );

    const double tPadded = runCounters(
        padded[0].value, padded[1].value, n
    );

    std::cout << "packed ms: " << tPacked << "\n";
    std::cout << "padded ms: " << tPadded << "\n";
    std::cout << "results: "
              << packed.a.load() << ", "
              << packed.b.load() << "; "
              << padded[0].value.load() << ", "
              << padded[1].value.load() << "\n";
}
```

Đây là chương trình độc lập để minh họa; kết quả performance phụ thuộc CPU, compiler, OS scheduling và cách đặt thread. `alignas(64)` làm địa chỉ mỗi `PaddedCounter` phù hợp alignment 64 và `sizeof(PaddedCounter)` là bội số alignment, giúp tách hai phần tử mảng theo khoảng 64 byte trở lên. Nhưng nếu coherence unit thực lớn hơn hoặc cách triển khai đặc biệt, padding 64 byte chưa chắc đủ.

### 13.2. Cách đánh giá có trách nhiệm

- Biên dịch tối ưu và ghi rõ compiler/flags/architecture.
- Chạy nhiều lượt, đảo thứ tự packed/padded để giảm warm-up bias.
- Thử thêm workload đọc, batch và local accumulator.
- Kiểm tra kết quả counters luôn đúng.
- Theo dõi latency distribution, không chỉ một con số đẹp.
- Dùng CPU profiling/hardware counters về cache-line contention khi có thể.
- Không tự khẳng định `tPadded < tPacked` trên mọi máy.

### 13.3. `hardware_destructive_interference_size` trong C++17

```cpp
#include <new>

constexpr std::size_t separation =
    std::hardware_destructive_interference_size;
```

Khi chuẩn thư viện/triển khai hỗ trợ, giá trị này có thể giúp chọn khoảng tách cho các object có ghi độc lập. Không coi nó là phép đo runtime về cache line trên mọi hệ thống. Build flags và target architecture cũng có thể ảnh hưởng giá trị. Nếu tính portability quan trọng, kiểm tra khả năng triển khai và có fallback được đo.

### 13.4. Padding không miễn phí

Nếu mỗi counter cần 8 byte mà padded thành 64 byte, footprint tăng khoảng 8 lần cho những object đó. Với 8 counters, chi phí nhỏ; với 10 triệu counters, thêm hàng trăm MiB có thể gây mất locality, cache capacity misses và memory bandwidth pressure.

**Chỉ pad những trạng thái có ghi đồng thời thường xuyên**, không pad mọi trường trong mọi record.

## 14. Per-worker accumulation: tốt hơn việc tăng shared counter liên tục

Trước khi pad, hỏi: ta có thật sự cần mỗi phần tử ghi vào một counter shared hay không?

### 14.1. Mẫu local reduction

```text
Worker 0: localCount = 0; process chunk 0 -> localCount++
Worker 1: localCount = 0; process chunk 1 -> localCount++
Worker 2: localCount = 0; process chunk 2 -> localCount++
... after join/barrier ...
Main: total = sum(localCount of all workers)
```

Trong vòng xử lý, counter ở thanh ghi/stack riêng của worker; khi hoàn tất mới ghi một kết quả. Điều này giảm cả số atomic operations và tranh cache line.

### 14.2. Mẫu C++ với partials

```cpp
#include <cstddef>
#include <cstdint>
#include <thread>
#include <vector>

std::uint64_t countPositiveParallel(
    const std::vector<int>& data,
    std::size_t workers
) {
    if (workers == 0) {
        throw std::invalid_argument("workers must be > 0");
    }

    std::vector<std::uint64_t> partials(workers, 0);
    std::vector<std::thread> threads;
    threads.reserve(workers);

    for (std::size_t w = 0; w < workers; ++w) {
        threads.emplace_back([&, w] {
            const std::size_t begin =
                data.size() / workers * w +
                std::min(w, data.size() % workers);

            const std::size_t end =
                data.size() / workers * (w + 1) +
                std::min(w + 1, data.size() % workers);

            std::uint64_t local = 0;

            for (std::size_t i = begin; i < end; ++i) {
                if (data[i] > 0) {
                    ++local;
                }
            }

            partials[w] = local; // Một lần ghi/worker.
        });
    }

    for (auto& thread : threads) {
        thread.join();
    }

    std::uint64_t total = 0;

    for (std::uint64_t value : partials) {
        total += value;
    }

    return total;
}
```

Cần thêm headers `<algorithm>` và `<stdexcept>` cho `std::min`/`std::invalid_argument` khi biên dịch độc lập. Hàm minh họa giả định `workers` có giới hạn hợp lý, dữ liệu `data` không bị ghi đồng thời và count không overflow `uint64_t`. Khi partitions quá nhỏ, overhead tạo threads vẫn có thể lớn; production nên dùng pool hoặc fallback tuần tự.

### 14.3. Vì sao `partials[w]` có thể vẫn cùng line mà không nghiêm trọng?

Mỗi worker chỉ **ghi một lần** sau khi tính xong, thay vì tăng partials[w] hàng triệu lần. Hai stores gần nhau có thể vẫn chia sẻ line, nhưng chi phí coherence thường nhỏ hơn rất nhiều so với mỗi iteration ghi vào line đó.

Không phải lúc nào cũng cần pad `partials` nếu đã local-reduce hiệu quả. **Giảm tần suất shared writes** thường là hướng đơn giản hơn pad mọi thứ.

### 14.4. True sharing cũng được giải quyết

Nếu trước đó mọi worker tăng một `globalCounter`, local reduction loại contention ở cùng địa chỉ. Nếu trước đó mỗi worker tăng counter riêng nhưng adjacent, local reduction cũng giảm false sharing. Đây là ví dụ thay **thuật toán dữ liệu** hiệu quả hơn thay layout đơn thuần.

## 15. False sharing trong AoS, SoA và ECS

False sharing không chỉ xảy ra ở một mảng counters. Bất kỳ hot writes nào từ các cores vào cùng line đều có thể gây ra hiện tượng này.

### 15.1. Array of Structures (AoS)

```cpp
struct Particle {
    float x, y, vx, vy; // Minh họa: 16 byte trên hệ phổ biến.
};

Particle particles[1000];
```

Nếu worker A liên tục cập nhật entity ở index 0, worker B liên tục cập nhật entity ở index 1, hai records có thể cùng line. Nếu mỗi worker ghi các entity thuộc những chunk lớn liên tiếp, false sharing thường chỉ có nguy cơ gần **ranh giới chunk**, thay vì mọi phần tử, miễn mỗi entity chỉ có một owner trong pass.

Điều này cho thấy cách chia task có thể quan trọng hơn việc “AoS hay SoA” đơn độc.

### 15.2. Structure of Arrays (SoA)

```text
x:  [x0 x1 x2 x3 x4 x5 x6 x7 ...]
y:  [y0 y1 y2 y3 y4 y5 y6 y7 ...]
vx: [...]
vy: [...]
```

SoA giúp scan một cột liên tục nhưng nếu worker A ghi `x[0]` và worker B ghi `x[1]` lặp đi lặp lại, chúng có thể cùng line. Nếu các worker ghi các dải liên tiếp lớn, nhiều lines thuộc riêng mỗi worker; chỉ boundaries có khả năng chia sẻ.

### 15.3. Chunk boundaries và kích thước cache line

Với 64 B/line và `Float64Array` 8 B/phần tử, khoảng 8 phần tử nằm trên một line khi base aligned phù hợp. Đặt boundary đúng bội số 8 phần tử có thể giảm trường hợp hai worker cùng ghi line ở ranh giới.

Tuy nhiên:

- Base address và cache-line size không được API JavaScript hứa hẹn theo một con số cố định.
- Một core có thể ghi nhiều cột cùng lúc, và từng cột có alignment khác.
- Nếu worker không chỉ ghi tuần tự một lần mà cập nhật lặp một phần tử biên, impact có thể lớn hơn.
- Padding thêm giữa chunks có thể làm scan kém locality và tăng memory.

Không áp dụng “bội số của 8” như invariant chung mọi nền tảng. Nếu cần, dùng aligned allocation/partition logic của môi trường cho phép kiểm soát và đo lại.

### 15.4. ECS archetype chunks

ECS thường chia entities theo archetype/chunk. Một system có thể phân công mỗi worker một **nhóm chunks độc quyền**:

- Không thay membership/structural layout trong lúc system đang ghi component views.
- Những chunks được ghi không giao nhau.
- Tránh cùng lúc hai systems ghi cùng component vùng memory.
- Chỉ merge structural commands ở phase có barrier.
- Giữ entity index/generation mapping đúng sau move/swap-remove.

Một ECS không tự giải quyết false sharing. Nếu hai systems ghi các fields khác nhau nhưng cùng line ở một AoS component, vẫn có thể xảy ra coherence traffic. Nếu system thực sự cùng ghi một field, đó là vấn đề true sharing/data race cần ownership/synchronization.

### 15.5. Padding và compact layout có thể xung đột

DOP thường cố làm dữ liệu compact, giảm bytes đọc. False sharing mitigation đôi khi đề xuất padding các counters. Hai mục tiêu không mâu thuẫn nếu **tách lớp dữ liệu**:

- Bulk read-mostly fields: giữ compact cho locality.
- Các hot per-worker writable counters: shard/pad khi cần.
- Output kết quả: reduce/gộp sau barrier.
- Không để một layout duy nhất buộc mọi hot path phải dùng chung trade-off.

## 16. Ví dụ Node.js: `SharedArrayBuffer` và `Atomics`

JavaScript chạy nhiều OS threads qua `node:worker_threads`. `SharedArrayBuffer` cho phép các workers tham chiếu cùng vùng nhớ; `Atomics` trên các integer typed arrays hỗ trợ thao tác nguyên tử.

### 16.1. Hai counters liền nhau so với tách xa

Ta mô phỏng hai workers, mỗi worker tăng một counter riêng một triệu lần:

- **Adjacent:** worker 0 dùng index 0, worker 1 dùng index 1 của `Int32Array`, hai vị trí cách nhau 4 byte.
- **Separated:** worker 0 dùng index 0, worker 1 dùng index 16, khoảng cách 64 byte.

Trên nhiều máy cache line 64 B, adjacent dễ nằm chung line; separated có xu hướng tránh cùng 64 B line. Nhưng Node/JS không bảo đảm cách đặt line theo phần cứng và kết quả không phải proof độc lập.

### 16.2. Chương trình chạy bằng Node ESM

Lưu đoạn sau thành `false-sharing-demo.mjs` nếu muốn thử ở máy có Node.js hỗ trợ `worker_threads`:

```js
import {
  isMainThread,
  Worker,
  workerData,
  parentPort
} from "node:worker_threads";

import { performance } from "node:perf_hooks";

const ITERATIONS = 1_000_000;

if (!isMainThread) {
  const slots = new Int32Array(workerData.buffer);

  for (let i = 0; i < workerData.iterations; i++) {
    Atomics.add(slots, workerData.slot, 1);
  }

  parentPort?.postMessage("done");
} else {
  async function trial(indices) {
    const buffer = new SharedArrayBuffer(64 * 4);
    const counters = new Int32Array(buffer);

    const start = performance.now();

    const workers = indices.map(
      (slot) => new Worker(new URL(import.meta.url), {
        workerData: {
          buffer,
          slot,
          iterations: ITERATIONS
        }
      })
    );

    await Promise.all(workers.map(
      (worker) => new Promise((resolve, reject) => {
        worker.once("message", resolve);
        worker.once("error", reject);
        worker.once("exit", (code) => {
          if (code !== 0) {
            reject(new Error("Worker exited " + code));
          }
        });
      })
    ));

    const elapsedMs = performance.now() - start;

    for (const slot of indices) {
      if (Atomics.load(counters, slot) !== ITERATIONS) {
        throw new Error("Incorrect counter result");
      }
    }

    return elapsedMs;
  }

  console.log(
    "adjacent ms:",
    await trial([0, 1])
  );

  console.log(
    "separated ms:",
    await trial([0, 16])
  );
}
```

### 16.3. Giới hạn của phép đo này

- Mỗi trial tạo workers mới: thời gian startup cũng được tính, có thể lấn át coherence effects.
- Một lượt adjacent rồi separated không đủ chống bias; cần warm-up, đảo thứ tự và nhiều samples.
- `Atomics.add` của JS có memory ordering và runtime cost riêng, không giống mọi cập nhật C++ relaxed atomic.
- Worker placement, core topology, cache line width, thermal state và phiên bản runtime ảnh hưởng mạnh.
- `Int32Array` là số nguyên 32-bit có wraparound; demo một triệu lần không bị tràn, nhưng counter lớn cần representation phù hợp.
- Trên môi trường browser, sử dụng `SharedArrayBuffer` có những điều kiện bảo mật/cross-origin isolation riêng; demo này dành cho Node worker threads.

Để đo production-like steady-state, nên reuse worker pool và gửi nhiều lượt xử lý với `SharedArrayBuffer` có lifecycle rõ. Nhưng đừng sửa demo bằng cách gửi workers ghi chung một plain array rồi bỏ `Atomics`: đó là thay correctness model.

### 16.4. Biện pháp thuật toán tốt hơn

Thay vì mỗi worker gọi `Atomics.add` một triệu lần:

1. Tăng một `localCount` trong worker.
2. Trả về count một lần qua message, hoặc store vào per-worker slot sau khi tính.
3. Main thread cộng các counts.

Cách này thường giảm coordination/coherence work đáng kể. Nếu task rất nhỏ, chi phí message/worker vẫn có thể quá lớn; gộp nhiều phần tử trong mỗi task trước.

## 17. Shared-buffer ownership và phân vùng ghi

Tách counters không đủ nếu hai workers còn đụng nhau trong output mảng lớn.

### 17.1. Ownership theo dải

Một chính sách an toàn:

```text
worker 0 owns output[0 .. 4096)
worker 1 owns output[4096 .. 8192)
worker 2 owns output[8192 .. 12288)
...
workers report completion
main thread reads/reduces output after barrier
```

Mỗi worker chỉ ghi các vị trí của mình. Dải không giao nhau tránh data race ở các phần tử, còn phân tách theo cache line hoặc ít ghi tại boundary giúp giảm false sharing.

### 17.2. Code minh họa kernel có ranh giới rõ

```ts
type ChunkJob = Readonly<{
  begin: number;
  end: number;
}>;

function processOwnedRange(
  source: Float64Array,
  destination: Float64Array,
  job: ChunkJob
): void {
  if (
    job.begin < 0 ||
    job.end < job.begin ||
    job.end > source.length ||
    job.end > destination.length
  ) {
    throw new RangeError("Invalid owned range");
  }

  for (let i = job.begin; i < job.end; i++) {
    destination[i] = source[i] * 2;
  }
}
```

Nếu `source` và `destination` cùng buffer hoặc chồng nhau qua views với offset khác, phép xử lý có thể phụ thuộc thứ tự. Một pipeline parallel phải nêu rõ aliasing rules: source immutable trong pass, destination có ownership riêng, không chồng lấn trái hợp đồng.

### 17.3. Barrier là một phần correctness

Sau khi workers xong, main thread mới đọc/reduce dữ liệu. Trong Node, chờ completion message hoặc synchronization phù hợp. Với C++, `join` bảo đảm thread hoàn thành trước khi đọc non-atomic local result theo memory model.

Không dùng padding để bỏ barrier. Padding xử lý contention, không chứng minh dữ liệu đã được ghi xong.

### 17.4. Partial failure và retry

Giả sử worker 1 crash sau khi ghi nửa dải:

- Nếu kết quả trong destination đã được công bố, caller có thể thấy một nửa giá trị mới, một nửa cũ.
- Nếu retry ghi lại dải có side effects, có thể lặp effects.
- Nếu job phải atomic, cần scratch buffer riêng và commit/swap sau khi toàn bộ chunks thành công, hoặc một giao thức transaction tương đương.
- Nếu job cho phép partial, trả receipts per chunk và xác định retry/idempotency.

Tối ưu granularity không được âm thầm đổi error/commit semantics của pipeline.

## 18. False sharing có phải luôn ảnh hưởng đến hai phần tử nằm cạnh nhau?

**Không.** Mức độ ảnh hưởng phụ thuộc **tần suất ghi đồng thời** và pattern.

### 18.1. Một lần ghi cuối chunk

Worker A ghi `output[4095]` một lần, worker B ghi `output[4096]` một lần. Dù hai vị trí gần nhau, thời gian line ownership chuyển giao có thể rất nhỏ so với hàng nghìn phần tử còn lại.

### 18.2. Liên tục tăng per-worker counters

Worker A tăng `count[0]` hàng triệu lần, worker B tăng `count[1]` hàng triệu lần. Nếu chung line, ping-pong xảy ra lặp đi lặp lại và có thể rất đáng kể.

### 18.3. Hai vòng lặp ghi hết cùng cột nhưng khác index

Nếu mỗi thread chạy dải liên tục lớn, hầu hết line chỉ do một worker ghi. False sharing chủ yếu ở boundary; memory bandwidth/cache capacity có thể là bottleneck lớn hơn.

### 18.4. Không nên pad mọi phần tử array

Nếu pad mỗi phần tử 4 byte thành 64 byte, working set tăng ~16 lần. Điều đó có thể làm cache misses/bandwidth nhiều hơn, triệt tiêu mọi lợi ích giảm contention. Hãy thay **tần suất ghi, ownership và vị trí partition**, không pad bulk data bừa bãi.

## 19. Cách lập thí nghiệm xác định nguyên nhân

Khi thấy parallel code chậm bất thường, thay từng yếu tố một.

### 19.1. Bộ thực nghiệm 2×2

Hai chiều:

- **Granularity:** nhiều tasks nhỏ vs ít chunks lớn.
- **Counter layout:** adjacent vs padded/local.

| Kịch bản | Task granularity | Counter layout | Điều được khảo sát |
| --- | --- | --- | --- |
| A | Fine-grained | Adjacent | Baseline có cả hai nguy cơ |
| B | Coarse-grained | Adjacent | Ảnh hưởng giảm scheduling |
| C | Fine-grained | Separated | Ảnh hưởng giảm false sharing |
| D | Coarse-grained | Separated | Tương tác của hai thay đổi |

Giữ input, algorithm, số threads, thời gian quan sát và outputs tương đương. So kernel-only và end-to-end riêng; test assertions phải pass ở cả bốn.

### 19.2. Đo tối thiểu

- Tổng thời gian end-to-end.
- Throughput items/s hoặc ops/s.
- Median/p95/p99 khi có đủ samples.
- Số tasks được tạo và duration distribution.
- Queue wait / dispatch overhead.
- CPU utilization và scheduling context switches khi có nguồn đo.
- Cache miss/coherence/c2c counters nếu profiler/hardware hỗ trợ.
- Peak RSS, allocation rate/GC khi chạy trên managed runtime.
- Count, ID và value correctness.

### 19.3. Đo nhiều `N` và số workers

Thử `N` rất nhỏ, vừa và lớn. Với mỗi `N`, thử `P=1,2,4,8...` trong ngân sách cores, rồi thay chunk size theo lũy thừa 2 hoặc các mốc log. Vẽ speedup vs P và throughput vs chunk size nếu muốn.

Nếu parallel speedup tăng đến P=4 rồi giảm tại P=8, có thể là bandwidth, scheduling, memory topology hoặc contention. Cần profile, không khẳng định ngay “false sharing”.

### 19.4. Profile cùng mức quyền và phần cứng

Công cụ như system profiler, CPU counters, cache-to-cache analysis có thể hỗ trợ chẩn đoán, nhưng chi tiết khả dụng phụ thuộc OS, CPU và quyền thực thi. Nếu không có counters, một controlled A/B experiment với padding/chunking và correctness gates vẫn hữu ích, song kết luận nên ghi là **giả thuyết có bằng chứng**, không “chứng minh tuyệt đối”.

### 19.5. Chuẩn hóa kết quả

Ghi: CPU/ISA, số logical/physical cores, runtime/compiler version, build flags, memory capacity, workload seed, N, P, chunk size, layout, warm-up, số samples và mức nhiễu. Không đưa dữ liệu nhạy cảm vào benchmark report.

## 20. Cân bằng tải và locality có thể xung đột

### 20.1. Static contiguous vs work-stealing

Static partition giúp mỗi worker xử lý data gần nhau, locality tốt, ít queue traffic. Nhưng nếu các item rất chênh lệch chi phí, một worker có thể chậm hơn và trở thành critical path.

Dynamic chunking/stealing giúp cân bằng tải hơn nhưng có thể khiến dữ liệu được chuyển giữa cores/caches và tăng overhead.

### 20.2. Ví dụ skew

```text
Chunk 0: 1000 items nhẹ      → 2 ms
Chunk 1: 1000 items nhẹ      → 2 ms
Chunk 2: 1000 items nặng     → 50 ms
Chunk 3: 1000 items nhẹ      → 2 ms

Static with 4 workers: gần 50 ms + overhead.
Dynamic small-enough chunks: có cơ hội chia công việc nặng.
```

Nếu item nặng là một unit không thể chia, chunking thêm không phá được critical path đó. Cần thay thuật toán/đơn vị chia ở mức phù hợp hơn.

### 20.3. Cách tìm cân bằng

- Bắt đầu bằng vài chunks/worker khi chi phí phân tử không đồng đều.
- Tăng chunk size đến khi scheduling overhead giảm nhưng imbalance chưa quá lớn.
- Nếu mỗi task có nhiều memory bytes, kiểm tra cache locality và NUMA.
- Nếu hot keys nhiều, xem phân vùng theo key để giảm true sharing.
- Nếu output cần stable ordering, dùng sourceIndex rồi merge theo index; không ép workers commit theo thứ tự nếu có cách merge sau cùng.

**Một “chunk size tối ưu” chỉ đúng cho workload, hardware, runtime và data distribution đã đo.**


## 21. Memory bandwidth, NUMA và các giới hạn ngoài false sharing

Không phải mọi regression khi thêm workers đều đến từ cache line ping-pong.

### 21.1. Memory bandwidth saturation

Một kernel chỉ đọc một mảng rất lớn và ghi mảng output có thể nhanh đến mức giới hạn là tốc độ chuyển bytes. Thêm cores không thể vượt quá bandwidth hữu hạn của memory subsystem. Khi đó:

- CPU instructions per item có thể giảm nhưng throughput không tăng.
- P8 không nhanh hơn P4 dù không có shared writes.
- Padding data còn làm tăng bytes phải đọc/ghi.
- Tối ưu representation, tiling hoặc giảm số pass có thể hiệu quả hơn tăng workers.

Nếu per-worker counters được pad mà throughput không đổi, chưa chắc false sharing “không tồn tại”; có thể nó không phải bottleneck chi phối.

### 21.2. NUMA

Trên hệ thống Non-Uniform Memory Access, thời gian truy cập memory có thể phụ thuộc vùng RAM được cấp và vị trí core đang chạy. Worker xử lý dữ liệu “xa” có thể chậm hơn worker xử lý dữ liệu “gần”.

Các quyết định liên quan:

- First-touch placement hoặc policy allocation trên nền tảng có hỗ trợ.
- Phân vùng data theo NUMA node.
- Hạn chế di chuyển task liên tục giữa các node nếu locality quan trọng.
- Thiết kế work stealing cân bằng giữa cân bằng tải và data locality.
- Không nhân bản dữ liệu nếu memory budget không cho phép.

NUMA khác false sharing: một worker có thể chỉ đọc vùng riêng nhưng vẫn chịu latency cao do vị trí memory. Cần profile topology/memory access theo môi trường cụ thể.

### 21.3. CPU cache và false sharing không độc lập hoàn toàn

Padding counters có thể giảm invalidations nhưng tăng cache footprint. Tương tự, chia chunks quá nhỏ có thể phá locality và tăng scheduling traffic. Một tối ưu tốt xét **tổng hệ thống**: coherence, cache capacity, bandwidth, task granularity, SLO và peak memory.

### 21.4. Amdahl và phần không song song hóa được

Nếu phần việc song song hóa được chiếm tỷ lệ `p` trong thời gian chạy tuần tự và tăng tốc `P` lần lý tưởng:

\[
S_{\mathrm{max}}\approx\frac{1}{(1-p)+p/P}
\]

Ví dụ 80% workload có thể song song (`p=0,8`), tối đa 8 workers:

\[
S\approx \frac{1}{0,2+0,8/8}
=\frac{1}{0,3}\approx3,33
\]

Tốc độ lý thuyết không phải 8×. Thực tế còn worker setup, scheduling, coherence và merge; tốc độ thường thấp hơn mô hình lý tưởng. Nhưng khi tăng khối lượng công việc cùng số cores (scaled workload), mô hình phân tích có thể khác; đừng dùng Amdahl như dự đoán cứng mọi trường hợp.

## 22. Parallel reduction và tính đúng đắn số học

Tối ưu granularity thường dẫn đến thiết kế:

```text
chunk 0 → subtotal 0
chunk 1 → subtotal 1
chunk 2 → subtotal 2
...
reduce(subtotals)
```

Điều này giảm ghi shared counter, nhưng thay đổi thứ tự phép cộng.

### 22.1. Số nguyên và tràn

Nếu mỗi item là `int32` và tổng có thể rất lớn, đừng dùng `Int32Array` làm accumulator cuối. Trong JavaScript, một `number` có thể mất tính chính xác với integer tổng lớn hơn `Number.MAX_SAFE_INTEGER`. Dùng `bigint` hoặc kiểu integer đủ rộng theo domain, kiểm tra overflow ở boundary.

Trong C++, `signed integer overflow` là undefined behavior. Nếu cần giá trị lớn, chọn kiểu/big integer phù hợp và phân tích miền giá trị. Padding không cứu được sai số học.

### 22.2. Số thực không kết hợp đúng như đại số vô hạn

Với floating-point:

\[
(a+b)+c \neq a+(b+c)
\]

trong một số trường hợp do rounding. Chia mảng thành chunks và cộng subtotals theo thứ tự khác có thể đổi vài bits cuối dù mọi item đều được xử lý đúng.

Vì vậy:

- Nếu cần bitwise deterministic replay, thiết kế reduction order cố định hoặc thuật toán số học phù hợp.
- Nếu domain cho phép sai số, kiểm tra absolute/relative tolerance theo căn cứ.
- Với các bài toán nhạy cancellation error, cân nhắc compensated summation và phân tích error bound.
- Không dùng tolerance cho mất bản ghi hoặc sai ID.

### 22.3. Một phép reduction có thể đúng về tổng nhưng sai identity

Input có hai events khác nhau có cùng amount; output bị bỏ một ID và nhân đôi ID khác thì tổng có thể vẫn đúng. Nếu pipeline xử lý records, test phải kiểm tra count/multiset IDs và per-ID value theo contract bên cạnh aggregate total.

### 22.4. Deterministic merge

Nếu output yêu cầu giữ thứ tự, mỗi chunk có thể trả `{begin, end, data}` rồi main thread merge theo `begin`. Nếu chỉ cần tổng/commutative aggregate, merge có thể độc lập thứ tự với integer addition không overflow; không tự giả định điều tương tự với mọi floating-point operation hoặc side effect.

## 23. Cancellation, lỗi partial và side effects khi chia việc

Một task nhỏ dễ retry, nhưng nếu mỗi task trực tiếp ghi database hoặc phát event, tăng số tasks cũng tăng số failure points.

### 23.1. Hai kiểu hợp đồng

**Atomic batch:** tất cả chunks tạo kết quả riêng, chỉ commit khi mọi chunks thành công; nếu một chunk thất bại, không công bố output partial.

**Partial batch:** mỗi chunk có receipt thành công/thất bại và caller biết chính xác dải/ID nào đã commit hoặc đang retry.

Thay một vòng lặp tuần tự có side effects bằng parallel tasks có thể đổi thứ tự side effects và số bản ghi đã commit trước một lỗi. Đó là thay đổi hợp đồng, không phải chỉ tối ưu lịch chạy.

### 23.2. Code mẫu kết quả per chunk

```ts
type ChunkReceipt = Readonly<{
  begin: number;
  end: number;
  status: "SUCCESS" | "FAILED_RETRYABLE" | "REJECTED";
  processedCount: number;
}>;

function assertReceiptsCoverInput(
  n: number,
  receipts: readonly ChunkReceipt[]
): void {
  const ranges = receipts.map(({ begin, end }) => ({
    begin,
    end
  })).sort((a, b) => a.begin - b.begin);

  assertExactCoverage(n, ranges);

  for (const receipt of receipts) {
    const size = receipt.end - receipt.begin;

    if (
      !Number.isSafeInteger(receipt.processedCount) ||
      receipt.processedCount < 0 ||
      receipt.processedCount > size
    ) {
      throw new Error("Invalid processed count");
    }

    if (
      receipt.status === "SUCCESS" &&
      receipt.processedCount !== size
    ) {
      throw new Error("Incomplete successful chunk");
    }
  }
}
```

`assertReceiptsCoverInput` kiểm tra mỗi dải đầu vào có **receipt đúng một lần** sau sắp theo begin; nó không chứng minh mỗi record được commit đúng một lần vào storage. Cần per-ID receipts/unique constraints hoặc idempotency khác ở persistence boundary.

### 23.3. Timeout và retry

Nếu một task timeout rồi worker tiếp tục ghi dữ liệu trong background, việc retry cùng task có thể gây hai writers chạm một vùng memory hoặc hai lần side effect. Cần cancellation/lease/epoch kiểm soát ownership, commit idempotent và receipt phân biệt:

- Attempt đã bắt đầu.
- Attempt chưa hoàn thành.
- Attempt đã commit.
- Attempt bị hủy hoặc bị supersede.
- Retry mới có quyền ghi/commit hay chưa.

Không dùng “task nhỏ nên retry vô hại” như giả định chung.

### 23.4. Backpressure là giới hạn cùng lúc

Một producer có thể tạo 100.000 chunks trong vài mili giây dù worker pool chỉ có 8 threads. Nếu mỗi task giữ input/output buffer hoặc closure lớn, queue gây memory pressure. Đặt giới hạn **queued tasks, bytes in flight và deadline**; yêu cầu producer chờ hoặc giảm tốc khi chạm ngưỡng.

### 23.5. Mỗi worker có thể xử lý một batch nhưng không được publish trực tiếp từng record

Trong các hệ thống cần atomic event+data, có thể cho workers tính toán thuần theo chunks, sau đó application layer merge và thực hiện transaction/outbox. Nếu phải commit partial, cần idempotency key theo event hoặc chunk/revision và một audit trail. Phân vùng memory không tự thay thế transaction boundaries.

## 24. Case study: tăng tốc bộ đếm sự kiện theo loại

Giả sử mỗi ngày hệ thống xử lý hàng triệu sự kiện đã validate:

```ts
type Event = Readonly<{
  eventId: string;
  category: "READ" | "WRITE" | "ERROR";
}>;
```

Hợp đồng:

- Mỗi event logic được tính đúng một lần theo `eventId`.
- Tổng ba categories bằng số event accepted unique.
- Mỗi event thuộc đúng một category đã công bố.
- Không nhân đôi count khi queue retry.
- Nếu kết quả lưu vào DB, số count báo cáo chỉ tính events đã commit theo checkpoint.
- Order của event không ảnh hưởng kết quả nếu không có conflict cùng ID.
- Khi category mới chưa hỗ trợ, decoder phải reject/route theo version policy; không âm thầm coi là READ.

### 24.1. Thiết kế A: global atomic counters

```text
Workers all update:
    global[READ]++
    global[WRITE]++
    global[ERROR]++
```

Đây chủ yếu là **true sharing** khi nhiều workers cùng tăng một category rất phổ biến. Nếu counters liên tiếp trong cùng cache line, các category khác nhau cũng có thể false-share. Task per event lại tạo overhead khổng lồ.

### 24.2. Thiết kế B: một counter array cho mỗi worker

```text
worker 0: local [read0,write0,error0]
worker 1: local [read1,write1,error1]
...
merge after each chunk/batch
```

Dùng biến local (register/stack) trong vòng xử lý, không liên tục ghi vào một shared array. Mỗi worker chỉ công bố một bộ subtotal khi chunk hoàn tất. Hình dạng dữ liệu nhỏ và dễ kiểm thử.

### 24.3. Thiết kế C: count theo từng source ID ngay trong shared Map

Nếu nhiều workers phải cập nhật một Map keyed theo ID, cần xử lý concurrency hoặc partition ownership. Nếu `eventId` đã unique ở upstream, có thể partition theo hash cho một owner xử lý ID; nếu không, duplicate crossing partitions vẫn có thể bị tính lặp. Đừng dùng per-chunk Set thay global idempotency.

### 24.4. TypeScript sequential oracle

```ts
type EventCounts = Readonly<{
  READ: number;
  WRITE: number;
  ERROR: number;
  accepted: number;
  replayed: number;
}>;

function countEventsReference(
  events: readonly Event[]
): EventCounts {
  const seen = new Map<string, Event["category"]>();
  let READ = 0;
  let WRITE = 0;
  let ERROR = 0;
  let replayed = 0;

  for (const event of events) {
    if (!event.eventId || ![
      "READ", "WRITE", "ERROR"
    ].includes(event.category)) {
      throw new Error("Invalid event");
    }

    const previous = seen.get(event.eventId);

    if (previous !== undefined) {
      if (previous !== event.category) {
        throw new Error("Conflicting eventId");
      }
      replayed++;
      continue;
    }

    seen.set(event.eventId, event.category);

    switch (event.category) {
      case "READ": READ++; break;
      case "WRITE": WRITE++; break;
      case "ERROR": ERROR++; break;
    }
  }

  if (READ + WRITE + ERROR !== seen.size) {
    throw new Error("Conservation failed");
  }

  return {
    READ, WRITE, ERROR,
    accepted: seen.size, replayed
  };
}
```

### 24.5. Không chia dedup theo chunk rồi cộng mù

Nếu `E-1` xuất hiện ở chunk 0 và chunk 7, mỗi worker local Set sẽ coi nó mới. Cộng subtotals sẽ đếm hai lần.

Giải pháp tùy bài toán:

- Pre-dedup ở một boundary có thẩm quyền.
- Partition theo event ID để mọi delivery cùng ID đến cùng owner, có policy về conflict/retry.
- Unique constraint/transaction ở store khi số count gắn business effect.
- Merge sets/receipts có kiểm soát trước khi công bố tổng.

Đây là correctness gate quan trọng: tăng throughput bằng cách bỏ dedup toàn cục là thay nhiệm vụ, không phải tối ưu hợp lệ.

### 24.6. Thí nghiệm minh họa có số giả định

Giả sử `N=1.000.000`, mỗi event compute rất nhẹ, `P=8`:

| Thiết kế | Số tasks | Hot shared writes | Điều cần kỳ vọng và đo |
| --- | ---: | --- | --- |
| 1 task/event, global atomics | ~1.000.000 | Mỗi event | Scheduling + true/false sharing cao |
| 1 task/event, adjacent per-worker counters | ~1.000.000 | Mỗi event | Task overhead và false sharing còn |
| 250 chunks × 4.000 events | 250 | Một lần/chunk | Ít dispatch; giảm hot shared writes |
| 8 static chunks | 8 | Một lần/worker | Ít overhead, nhưng có thể imbalance |
| Sequential oracle | 1 vòng lặp | Không cross-core write | Baseline chính xác, có thể rất nhanh |

Không có giá trị latency nào trong bảng vì không được đo trên một máy cụ thể. Cần xét skewed categories, duplicate rate, batch size và persistence overhead khi chọn.

### 24.7. Quyết định phù hợp

Nếu per-event work cực nhỏ, một vòng scan tuần tự có thể tốt nhất. Nếu dataset đủ lớn và chi phí per-item đáng kể, dùng số worker bounded và chunk đủ lớn. Nếu categories lệch nhiều, dynamic chunks có thể cân bằng; nếu ID dedup phức tạp, thiết kế ownership/unique logic trước tối ưu counter layout.

## 25. Kiểm thử correctness trước và sau thay đổi granularity/layout

Một benchmark nhanh mà bỏ phần tử hoặc đếm lặp không đáng dùng.

### 25.1. Invariant chính

Với partition 1–1 theo index:

\[
N_{\mathrm{input}} =
\sum_{\mathrm{chunks}} (end-begin)
\]

Mỗi input index phải xuất hiện đúng một lần trong dải được giao. Nếu có filter/dedup hợp lệ, output count có thể khác, nhưng receipt/accepted/rejected/replay counts phải phản ánh đầy đủ.

Với một tổng nguyên cùng đơn vị:

\[
\sum_{\mathrm{workers}} localTotal_w
= \sum_{\mathrm{accepted}} value_i
\]

Với entity IDs:

- Không bỏ/trùng ID ngoài hợp đồng.
- Mỗi ID giữ giá trị tương ứng.
- Không đọc slot stale khi ECS compaction.
- Reorder không làm mất sourceIndex nếu output cần stable order.

### 25.2. Test oracle theo nhiều chunk size

```ts
function countPositiveSequential(
  source: readonly number[]
): number {
  let count = 0;

  for (const value of source) {
    if (!Number.isFinite(value)) {
      throw new RangeError("Non-finite input");
    }
    if (value > 0) {
      count++;
    }
  }
  return count;
}

function countPositiveByRanges(
  source: readonly number[],
  chunkSize: number
): number {
  const ranges = splitIntoRanges(source.length, chunkSize);
  assertExactCoverage(source.length, ranges);

  let total = 0;

  for (const range of ranges) {
    let local = 0;

    for (let i = range.begin; i < range.end; i++) {
      const value = source[i];

      if (!Number.isFinite(value)) {
        throw new RangeError("Non-finite input");
      }
      if (value > 0) {
        local++;
      }
    }

    total += local;
  }
  return total;
}

const sample = [-2, 3, 0, 10, -5, 1, 8];

for (const size of [1, 2, 3, 4, 8, 64]) {
  if (
    countPositiveByRanges(sample, size) !==
    countPositiveSequential(sample)
  ) {
    throw new Error("Chunking changed result");
  }
}
```

Đây là test partition/reduction tuần tự; nó không chứng minh thread-safety. Worker implementation cần test ownership, synchronization, failure và end-to-end riêng.

### 25.3. Dữ liệu thử ranh giới

- `N=0,1,2`.
- `N=g-1,g,g+1`.
- `N=w-1,w,w+1` với SIMD width w.
- Hàng triệu items nhưng rất ít unique IDs.
- Event trùng cùng ID/payload qua nhiều chunks.
- Event trùng ID nhưng payload khác qua chunks.
- Skewed work: một số item tốn thời gian gấp 100 lần.
- Shared counters cập nhật cao tần.
- Snapshot/structural changes khi workers chạy.
- Worker crash, cancellation và timeout.
- Buffer capacity lớn hơn activeCount.
- Memory pressure, worker oversubscription.

### 25.4. So baseline và candidate

Dùng một oracle tuần tự cho logic nghiệp vụ, so:

- Count/tổng chính xác khi domain yêu cầu.
- Set/multiset ID và per-ID value.
- Error category và thời điểm commit.
- Thứ tự output nếu được hứa.
- Replay/idempotency semantics.
- Không ghi tràn/đọc ngoài range.
- Kết quả không phụ thuộc lịch chạy nếu contract cho phép deterministic result.

Nếu một test phải dùng tolerance cho float, ghi ngưỡng và cơ sở; không nới tolerance cho số event mất hoặc tiền.

### 25.5. Mutation tests

Cố tình tạo các lỗi và yêu cầu test fail:

1. Bỏ chunk cuối.
2. Xử lý ranh giới `end` như inclusive thay vì exclusive.
3. Hai ranges overlap ở index cuối.
4. Ghi vào counter chung bằng non-atomic increment không đồng bộ.
5. Phân vùng ID sai khiến duplicate across chunks.
6. Đảo vị trí hai cột SoA.
7. Reuse ECS slot mà không tăng generation.
8. Dùng `Float32Array` cho tiền lớn.
9. ACK trước khi kết quả commit.
10. Retried chunk commit side effect hai lần.

False sharing **không nhất thiết tạo sai kết quả**, nên correctness tests có thể pass cả trước và sau padding. Trong trường hợp đó, chỉ performance evidence mới xác định padding có đáng giữ.


## 26. Quy trình chẩn đoán từng bước khi parallel code chậm

Một quy trình giúp không sửa nhầm nguyên nhân:

### Bước 1 — Chốt hợp đồng và baseline

Viết phiên bản tuần tự rõ ràng. Xác định input nào hợp lệ, output có bắt buộc giữ thứ tự không, integer/float tolerance, idempotency và side effects. Test trên các fixture nhỏ tính tay.

### Bước 2 — Đo end-to-end và kernel-only

Phân biệt:

- Parse/validate.
- Tạo tasks, enqueue, worker startup.
- Compute trên dữ liệu đã chuẩn bị.
- Sync/merge.
- Serialize/commit.
- Thời gian chờ queue và tail latency.

Nếu kernel chỉ chiếm 5% thời gian, tối ưu multi-thread cho kernel có giới hạn lợi ích tổng thể.

### Bước 3 — Thử xử lý tuần tự theo batch lớn

Nếu cùng dữ liệu chạy tuần tự nhanh, đó là một mốc quan trọng. Tăng số worker không phải câu trả lời mặc định.

### Bước 4 — Giữ số worker, chỉ tăng granularity

Từ task per element → chunk 64 → chunk 512 → chunk 4096 → chunk lớn hơn; đo thời gian điều phối, throughput và latency. Nếu cải thiện nhiều, scheduling overhead có vai trò lớn.

### Bước 5 — Giữ granularity, thay cách ghi shared state

So:

- Global counter.
- Per-worker adjacent counters.
- Per-worker padded counters.
- Local registers + một lần merge.

Nếu per-worker local reduction thắng, giảm shared writes là hướng tốt. Padding chỉ giúp rõ khi line contention đáng kể.

### Bước 6 — Đo trên nhiều số worker

Thử 1, 2, 4, 8 hoặc số core cho phép; không vượt container quota. Nếu speedup đột ngột giảm, xem bandwidth, core topology, coherence và imbalance.

### Bước 7 — Thay dữ liệu để kiểm tra độ nhạy

- Dữ liệu sorted và shuffled.
- Working set vừa hoặc lớn hơn caches.
- Hot keys/sparse groups.
- Per-element work nặng nhẹ.
- N ngay trước/sau chunk/lane boundaries.

Một kết luận chỉ đúng với “một triệu lần tăng cùng counter” chưa chắc đúng cho query scan read-only.

### Bước 8 — Kiểm tra memory/GC/NUMA

Nếu padding làm RSS tăng vượt budget hoặc local shards quá lớn, lựa chọn khác có thể tốt hơn. Với pipeline managed runtime, đừng bỏ allocation rate, retained buffers và GC spikes.

### Bước 9 — Thử canary có guardrails

Chỉ rollout khi correctness gate đạt và lợi ích có ý nghĩa hơn nhiễu. Có fallback để quay lại sequential/coarser-grained path nếu regression.

### Bước 10 — Ghi quyết định và điều kiện xem xét lại

Báo cáo phải nêu **workload, hardware, code version, chunk size, worker count, layout, metrics, noise, memory tradeoff và assumptions**. Nếu workload hoặc runtime đổi, đo lại thay vì tin mãi vào con số cũ.

## 27. Bảng lựa chọn: sửa bottleneck nào trước?

| Quan sát đã xác minh | Giả thuyết ưu tiên | Thử nghiệm/biện pháp | Guardrail |
| --- | --- | --- | --- |
| Mỗi task làm ít hơn chi phí dispatch | Quá fine-grained | Gom contiguous chunks | Tail/coverage và p99 |
| Queue wait tăng khi request concurrency tăng | Oversubscription | Giới hạn pool/bytes in flight | Deadline/backpressure |
| Hai per-worker counters adjacent chậm hơn padded | False sharing | Local reduce, padded hot counters | Peak memory, đúng tổng |
| Mọi worker cập nhật cùng key/counter | True sharing | Sharding/local aggregate | Merge correctness |
| P4≈P8 với read-heavy scan lớn | Bandwidth/cache limit | Giảm bytes/pass, tiling | Value equality |
| Static chunks có vài workers idle lâu | Load imbalance | Dynamic chunks/work stealing | Scheduling cost |
| C++ non-atomic shared increment sai khi P>1 | Data race | Atomic/lock/ownership | Exact final count |
| SoA scan nhanh nhưng request chậm | Packing overhead | Giữ layout lâu hơn hoặc bỏ conversion | E2E latency |
| Pool giảm allocation nhưng RSS tăng | Retention | Bounded pool/shorter lifetimes | Peak RSS |
| ECS entity đọc nhầm sau destroy/spawn | Stale handle | Generation và ownership | Identity correctness |
| Kết quả khác nhau giữa số workers | Reduction order/race | Deterministic merge, debug race | Numeric contract |
| Chỉ chậm khi chạy nhiều processes | Cache/NUMA/quota/contending services | Kiểm tra topology và tải chung | Service SLO |

### 27.1. Quyết định dựa trên ràng buộc cứng

Một ứng viên không được giữ chỉ vì throughput tốt nếu:

- Bỏ/trùng business events.
- Thay ID→value mapping.
- Tràn số hoặc thay numeric precision ngoài hợp đồng.
- Vi phạm p99 SLO.
- Vượt peak memory limit.
- Không có lifecycle/transaction an toàn.
- Tăng độ phức tạp quá lớn so với lợi ích trên workload mục tiêu.

Sau khi correctness và SLO đạt, mới so tốc độ, CPU, memory và chi phí bảo trì.

### 27.2. Ưu tiên giải pháp đơn giản trước

Một thứ tự thử thường hữu ích:

1. Giữ baseline tuần tự làm oracle.
2. Tăng granularity và giới hạn concurrency.
3. Local accumulation thay hot shared updates.
4. Chỉ pad đúng các hot independent counters khi cần.
5. Tối ưu layout/NUMA sau khi profiling.
6. Dùng custom scheduler hoặc lock-free queue khi chi phí được chứng minh.

Không bắt buộc theo đúng thứ tự nếu profiler đã chỉ ra bottleneck khác; mục tiêu là tránh thêm complexity chưa cần.

## 28. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Tạo một task cho mỗi phép cộng nhỏ | Dispatch overhead lớn | Chunk nhiều phần tử/task |
| Tạo một worker OS cho mỗi record | Startup/context switching lớn | Reusable bounded pool |
| “N cores ⇒ N× speedup” | Serial part, bandwidth, coherence | Amdahl + benchmark |
| Tự tạo pool riêng cho mỗi request | Oversubscription | Shared pool có quota |
| Queue không giới hạn | Backlog và OOM | Backpressure |
| Tăng số threads khi đã bandwidth-bound | Tăng contention mà không tăng bytes/s | Giảm memory traffic |
| Atomic global counter cho mỗi item | True sharing | Per-worker local reduction |
| Atomic counters liền nhau ghi liên tục | False sharing | Pad/shard/local state |
| Pad toàn bộ row/array | Working set quá lớn | Pad hot write metadata có chọn lọc |
| Tin `memory_order_relaxed` loại false sharing | Atomic vẫn gây coherence traffic | Giảm shared writes |
| Dùng padding để sửa data race | Padding không tạo happens-before | Atomics/locks/ownership |
| Chỉ nhìn CPU utilization | Không thấy cache stalls/queue wait | CPU counters + tracing |
| Không xét cache line size thực | Padding cố định có thể sai | Đo/target-aware layout |
| Dynamic chunks quá nhỏ | Queue contention | Chọn grain bằng số đo |
| Static partition cho skew rất lớn | Worker idle chờ tail nặng | Dynamic scheduling |
| Work stealing với hot mutable data | Data migration/locality xấu | Locality-aware scheduling |
| Hai worker ghi chung một SoA column segment | Race/false sharing | Dải ownership không overlap |
| Sort một cột SoA độc lập | Sai ID/value mapping | Cùng permutation |
| Quên tail khi N không chia hết chunk/lane | Mất hàng | Range coverage tests |
| Local dedup mỗi chunk là đủ | Duplicate qua chunks vẫn đếm lặp | Global idempotency |
| Retry task có side effect không có key | Nhân hiệu ứng nghiệp vụ | Transaction/receipts |
| Dùng Float32 cho tổng tiền lớn | Mất precision | BigInt/decimal |
| So result sum mà không so ID | Bỏ/trùng vẫn có thể cùng tổng | Multiset/per-ID equality |
| Benchmark một lượt có startup | Nhiễu/kết luận sai | Repeated trials + warmed workers |
| Chỉ đo kernel, bỏ merge/copy | Speedup ảo | End-to-end benchmark |
| Chọn padding dù memory limit bị vượt | OOM hoặc regression khác | Memory guardrail |
| Shadow benchmark chạy side effects hai lần | Duplicate writes/events | Shadow compute-only |
| Để worker cũ giữ view sau buffer reuse | Aliasing và data corruption | Lease/lifetime protocol |

## 29. Bài tập thực hành

### Bài 1 — Chọn granularities

Một triệu item, tính toán mỗi item mất giả định 100 ns và mỗi task có overhead giả định 20 µs. Nếu tạo một task/item, tổng scheduling overhead cộng dồn lý tưởng là bao nhiêu? Nếu gộp 4.000 item/task, còn bao nhiêu tasks và overhead cộng dồn? Tại sao đây chưa phải runtime dự đoán chính xác?

### Bài 2 — Tính ngưỡng chunk size

Với `h=10 µs/task` và `c=200 ns/item`, muốn overhead/task không quá 5% compute/task. Dùng công thức `g≥h/(εc)` để ước tính `g`. Nêu hai lý do phải benchmark thêm.

### Bài 3 — Static vs dynamic

Có 8 workers và 8 chunks; một chunk tốn 100 ms, bảy chunk mỗi cái tốn 2 ms. Vì sao static assignment có imbalance? Liệu chia chunk nặng thành nhiều subchunks có luôn giúp được không?

### Bài 4 — True sharing hay false sharing?

Hai threads cùng cập nhật `globalCount` bằng atomic. Đây là sharing loại gì? Nếu chuyển sang `counts[0]` và `counts[1]` liền nhau, loại contention nào có thể còn?

### Bài 5 — Khắc phục per-worker counters

Mỗi worker xử lý 10 triệu records và tăng `counts[workerId]` mỗi record. Đề xuất hai giải pháp tránh ghi shared line ở mỗi iteration và so chi phí memory/merge.

### Bài 6 — Cache line 64 byte

Giả định `std::atomic<uint64_t>` chiếm 8 B và không có padding giữa 8 counters. Chúng có thể nằm trên bao nhiêu line 64 B nếu bắt đầu đúng boundary? `alignas(64)` trên mỗi counter thay footprint thế nào? Vì sao không pad mọi item?

### Bài 7 — Atomics không sửa mọi thứ

C++ có hai threads ghi cùng một `int` không atomic. Một người đề xuất thêm `alignas(64)` vào biến. Có giải quyết data race không? Phải làm gì trước?

### Bài 8 — Node.js demo

Trong ví dụ `SharedArrayBuffer`, tại sao `Atomics.add` được dùng cho `Int32Array`? Vì sao một lần `adjacent vs separated` gồm cả worker startup chưa đủ chứng minh false sharing?

### Bài 9 — Chia range không mất tail

Với `N=103`, `g=16`, liệt kê các ranges `[begin,end)` và tổng số phần tử. Viết một assertion bắt được nếu chunk cuối bị bỏ.

### Bài 10 — SIMD widths

Một SIMD kernel xử lý 8 phần tử/lượt và bỏ remainder. Với N=17, kernel xử lý bao nhiêu, bỏ bao nhiêu? Các N nào quanh lane width cần test?

### Bài 11 — SoA hai cột

IDs `[A,B]`, amounts `[30,70]`; một thread làm sai offset và output amount `[70,30]`. Count và tổng vẫn khớp. Cần invariant nào?

### Bài 12 — Local dedup across chunks

Một event E-1 xuất hiện hai lần trong hai chunks khác nhau. Mỗi worker dùng local Set. Tổng unique accepted tính bằng cộng local Set sizes có đúng không? Nêu hai cơ chế sửa.

### Bài 13 — Memory tradeoff

Một triệu counters dùng 8 B mỗi counter. Nếu mỗi counter được pad thành 64 B, footprint tăng từ bao nhiêu MiB lên bao nhiêu MiB (bỏ overhead allocator)? Giải thích tác động có thể xảy ra tới cache.

### Bài 14 — Câu hỏi profiler

Khi tăng workers từ 4 lên 8, throughput không đổi, CPU cao, p99 tăng. Liệt kê ít nhất bốn nguyên nhân có thể và một phép thử cô lập cho mỗi nguyên nhân.

### Bài 15 — Backpressure

Producer tạo 100.000 tasks, mỗi task giữ 8 KiB dữ liệu, pool chỉ có 8 workers. Ước lượng memory trực tiếp do payload của tasks nếu tất cả queue cùng lúc; chưa tính những overhead nào? Đề xuất giới hạn.

### Bài 16 — Atomic batch

Một phép chuyển đổi song song ghi chung destination. Worker 3 fail sau khi ghi nửa dải. Nếu API hứa atomic output, cần kiến trúc commit nào để không lộ partial state?

### Bài 17 — Numeric reduction

Một phép cộng float song song trả kết quả khác vài bit cuối so sequential. Có chắc là data race không? Khi nào cần exact và khi nào có thể dùng tolerance?

### Bài 18 — Lựa chọn DOP

Một hệ thống scan 2 triệu entities, mỗi entity chỉ cần một phép cộng, memory bandwidth đã bão hòa ở 4 cores. Team đề xuất 16 workers + padding mọi entity. Bạn đánh giá thế nào và thử giải pháp nào trước?

### Bài 19 — EPC/metrics

Bạn có 8 workers xử lý 1 triệu events, 2% delivery trùng và một số events invalid. Vì sao `received.length===sum(localAccepted)` không phải invariant đúng? Hãy đề xuất partition equation và business correctness checks.

### Bài 20 — Decision record

Soạn một ADR ngắn cho ứng viên “dynamic chunks + per-worker local reduction”: workload, correctness invariants, số đo, memory budget, maintenance cost, rollout, fallback và điều kiện đo lại.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Một triệu tasks ×20 µs ≈ 20 giây tổng overhead cộng dồn (các chi phí thực có thể chồng lấp). Với g=4.000 có 250 tasks; 250×20 µs=5 ms tổng overhead giả định. Công thức chưa xét concurrency, queue/worker scheduling, coherence, memory và load imbalance.

**Bài 2.** `g≥10.000ns/(0,05×200ns)=1.000` items/task. Phải đo vì per-item cost thay theo cache/data distribution và overhead h không cố định theo pool/hardware.

**Bài 3.** Một worker giữ task 100 ms trong khi workers khác hoàn thành sớm. Nếu chunk nặng chia được, nhiều subchunks giúp phân phối; nếu một item không thể chia hoặc có lock/critical path, chia nhỏ không làm critical section nhanh.

**Bài 4.** Ghi cùng biến là true sharing. Chuyển sang per-worker adjacent counters loại cùng-address sharing nhưng có thể gây false sharing nếu cùng cache line.

**Bài 5.** Dùng local variable rồi ghi một subtotal/worker; hoặc pad hot counters thành các line riêng khi cần ghi liên tục. Local reduction giảm số writes; padding tăng footprint và chưa loại atomic cost.

**Bài 6.** Với alignment đúng và kích thước mỗi counter 8 B, 8 counters có thể vừa một line 64 B. Pad mỗi counter ít nhất 64 B làm 8 counters chiếm ít nhất 512 B, tăng ~8 lần; nếu hàng triệu records, footprint/cache misses có thể tăng mạnh.

**Bài 7.** Không. `alignas` chỉ ảnh hưởng placement, không tạo synchronization. Dùng atomic, mutex hoặc ownership độc quyền/happens-before theo memory model.

**Bài 8.** `Atomics.add` cung cấp atomic read-modify-write trên shared integer typed array. Demo tính cả worker startup, chưa kiểm soát placement, warm-up và sample size, nên cần đo lại với pool tái sử dụng và nhiều trials.

**Bài 9.** Ranges: `[0,16),[16,32),[32,48),[48,64),[64,80),[80,96),[96,103)`. Tổng 103. `assertExactCoverage(103,ranges)` fail nếu thiếu tail.

**Bài 10.** Xử lý 16, bỏ 1. Test `N=0,1,7,8,9,15,16,17`; nếu chunking thêm, test ranh giới chunk và lane cùng nhau.

**Bài 11.** So amount theo stable ID và sourceIndex; count/Set IDs/sum không đủ. Áp cùng permutation cho các cột và cập nhật ID→index mapping.

**Bài 12.** Không. Mỗi chunk có thể đếm E-1 một lần nên total trùng. Pre-dedup toàn cục hoặc partition theo eventId tới một owner, hoặc durable unique/idempotency ở persistence.

**Bài 13.** 8.000.000 B ≈ 7,63 MiB; 64.000.000 B ≈ 61,04 MiB. Khoảng 8 lần; cache capacity giảm hiệu quả, memory traffic tăng, có thể làm toàn hệ thống chậm hơn.

**Bài 14.** Các giả thuyết: bandwidth saturation (giảm bytes/test streaming), oversubscription (giảm pool), false sharing (pad/local counters A/B), true sharing/lock (shard hot key), imbalance (dynamic chunks), NUMA (pin/data locality), queue contention (tăng chunk). Không kết luận chỉ từ CPU%.

**Bài 15.** 100.000×8 KiB≈800.000 KiB≈781,25 MiB payload, chưa tính Promise/closure, queue metadata, parsed objects, duplicates, GC/native buffers. Đặt max queued tasks/bytes-in-flight và backpressure để producer chờ.

**Bài 16.** Workers ghi vào scratch/output chưa công bố, chờ barrier tất cả thành công, rồi atomic swap/commit theo contract; khi fail thì discard scratch hoặc rollback transaction. Không trả reference tới destination partial.

**Bài 17.** Chưa chắc data race; floating-point addition đổi thứ tự rounding. Exact nếu deterministic replay bit-for-bit hoặc số nguyên/tiền; tolerance nếu domain cho phép và có error budget, vẫn giữ ID/count đúng tuyệt đối.

**Bài 18.** Thêm workers khó cải thiện khi bandwidth đã bão hòa. Padding mọi entity tăng working set, có thể tệ hơn. Thử giảm passes/bytes, giữ compact SoA cho read-heavy data, tối ưu tiling và đo ở 4 cores trước.

**Bài 19.** Received có replay/invalid, không bằng unique accepted. Cần `N(raw)=N(acceptedCandidates)+N(replay)+N(invalid)+N(conflict)` theo nhóm loại trừ; sau commit còn phải đối soát unique IDs và totals theo business contract, không cộng attempts hai lần.

**Bài 20.** ADR nêu baseline và workload, size/worker sweep, oracle count+ID+value, p95/p99/throughput/CPU/peak, scheduler/local reduction design, rủi ro skew và queue, owner/runbook, canary/fallback tuần tự, điều kiện đo lại khi CPU/workload đổi.

</details>

## 30. Checklist chống chia task quá nhỏ và false sharing

### 30.1. Thiết kế trước khi song song hóa

- [ ] Có baseline tuần tự đúng và đủ nhanh trên workload nhỏ.
- [ ] Xác định nhiệm vụ mỗi phần tử, chi phí trung bình và độ skew.
- [ ] Chọn granularity theo compute/task, không chỉ số cores.
- [ ] Có bounded worker pool và giới hạn queued jobs/bytes in flight.
- [ ] Số workers phù hợp CPU quota và workload service chung.
- [ ] Không tạo worker OS mới cho từng item nhỏ.
- [ ] Cân nhắc static contiguous vs dynamic scheduling theo phân bố việc.
- [ ] Biết rõ input/output, ownership và mutation boundary.

### 30.2. Layout và cache coherence

- [ ] Phân biệt true sharing, false sharing, lock contention và data race.
- [ ] Không có unsynchronized writes tới cùng vùng dữ liệu.
- [ ] Tìm các hot per-worker counters/flags nằm sát nhau.
- [ ] Ưu tiên local accumulation trước shared atomic per item.
- [ ] Chỉ pad/align các hot writable fields khi đã có bằng chứng.
- [ ] Kiểm tra cache line assumption và portability trên target.
- [ ] Không pad bulk arrays gây tăng footprint vô ích.
- [ ] SoA/ECS chunks có vùng ghi độc quyền, boundary rõ.
- [ ] Buffer/view không được reuse khi worker khác vẫn sử dụng.

### 30.3. Correctness

- [ ] Range partition phủ hết `[0,N)`, không overlap, xử lý tail.
- [ ] Count, stable ID và giá trị theo ID được kiểm tra.
- [ ] Batch/dedup không tạo duplicate crossing chunks.
- [ ] Reduction dùng numeric type và order/tolerance đúng hợp đồng.
- [ ] Có barrier/transaction trước khi công bố output.
- [ ] Error/retry/cancellation có receipts hoặc atomic rollback.
- [ ] Không đổi side-effect order ngoài hợp đồng.
- [ ] Test `N=0,1,g-1,g,g+1` và SIMD `w-1,w,w+1`.
- [ ] Có multi-worker stress tests, negative tests và seeded fixtures.

### 30.4. Đo lường và bảo trì

- [ ] Đo dispatch/queue wait và compute duration riêng.
- [ ] Đo throughput, p50/p95/p99 và end-to-end latency.
- [ ] Thử nhiều worker counts, chunk sizes, layouts và distributions.
- [ ] Đo peak RSS, GC, memory bandwidth khi liên quan.
- [ ] So adjacent/padded/local counters ở cùng workload.
- [ ] Có warm-up, repeated samples và thông tin hardware/runtime.
- [ ] Không suy “false sharing” chỉ từ CPU high hoặc một biểu đồ.
- [ ] Có correctness gate trước performance comparison.
- [ ] Có owner, runbook, fallback và thời điểm cần benchmark lại.
- [ ] Lợi ích đủ lớn để bù code phức tạp/footprint/maintenance.

## 31. Thuật ngữ và kết luận

- **Task granularity:** kích thước đơn vị công việc mỗi lần scheduler giao.
- **Fine-grained task:** task quá nhỏ khi overhead gần hoặc lớn hơn compute.
- **Coarse-grained task:** task lớn giúp amortize overhead nhưng có thể imbalance.
- **Chunk:** một dải/nhóm items được xử lý như một đơn vị.
- **Scheduler overhead:** chi phí tạo, xếp hàng, điều phối và thu kết quả task.
- **Oversubscription:** tạo nhiều runnable workers hơn năng lực cores/quota hữu hiệu.
- **Work stealing:** worker rảnh lấy task từ queue của worker khác.
- **Load imbalance:** phân bố công việc không đều khiến worker phải chờ.
- **False sharing:** các dữ liệu logic độc lập được nhiều cores ghi trên cùng coherence line.
- **True sharing:** nhiều worker thực sự truy cập cùng dữ liệu/biến.
- **Data race:** truy cập xung đột không có synchronization hợp lệ theo memory model.
- **Cache line:** khối dữ liệu truyền/đồng bộ trong cache hierarchy, kích thước phụ thuộc nền tảng.
- **Cache coherence:** cơ chế nhất quán các bản copy cache line giữa cores.
- **Cache-line ping-pong:** quyền ghi/sở hữu line qua lại giữa các cores.
- **Padding:** thêm khoảng trống giữa dữ liệu để thay vị trí lưu, không phải phép đồng bộ.
- **Alignment:** ràng buộc địa chỉ của object/buffer theo bội số byte.
- **Atomic operation:** thao tác có atomicity theo memory model, vẫn có chi phí coherence.
- **Per-worker accumulation:** tính local rồi merge, giảm hot shared writes.
- **Barrier/join:** mốc bảo đảm worker hoàn thành trước khi đọc/commit kết quả.
- **Memory bandwidth:** tốc độ chuyển dữ liệu hữu hạn của memory subsystem.
- **NUMA:** độ trễ truy cập memory khác nhau tùy vùng nhớ/core.
- **Backpressure:** điều tiết producer để queue/buffer không tăng không giới hạn.
- **SoA/AoS:** Structure of Arrays / Array of Structures, hai cách bố trí dữ liệu.
- **ECS:** Entity–Component–System, hệ thống tách entity, components và systems.
- **SIMD:** một instruction xử lý nhiều lane dữ liệu, không đồng nghĩa nhiều OS threads.
- **Correctness gate:** điều kiện đúng đắn trước khi chấp nhận một tối ưu.
- **End-to-end benchmark:** đo toàn đường xử lý, gồm scheduling và merge/commit.
- **Amdahl’s law:** mô hình giới hạn speedup khi chỉ một phần việc song song hóa được.

**Kết luận:** Hai sai lầm “chia nhỏ công việc quá mức” và “false sharing” thường xuất hiện trong các tối ưu data-oriented có nhiều workers, nhưng phải được chẩn đoán riêng. Nếu task quá nhỏ, gộp các phần tử thành chunks có đủ compute và giới hạn pool/queue. Nếu các cores ghi liên tục vào những vị trí khác nhau nhưng cùng cache line, hãy ưu tiên **per-worker local reduction, ownership phân vùng và chỉ padding khi có bằng chứng**. Dù sửa loại bottleneck nào, không được làm mất/trùng dữ liệu, đổi identity, thay kết quả số học ngoài hợp đồng hoặc phá transaction/lifetime. Hiệu năng đúng nghĩa là lợi ích đo được **sau** correctness gate, trên workload thật và trong giới hạn bộ nhớ, độ trễ cùng chi phí bảo trì.
