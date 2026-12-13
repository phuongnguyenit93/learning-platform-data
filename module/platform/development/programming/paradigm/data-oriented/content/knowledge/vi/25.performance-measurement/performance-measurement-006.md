# Đo thông lượng, độ trễ, cấp phát và mức sử dụng bộ nhớ

Trong chương **Đo hiệu năng** của module **DATA_ORIENTED_PROGRAMMING**, chúng ta đi từ câu hỏi “cách bố trí dữ liệu này có vẻ nhanh hơn không?” sang “cách biểu diễn và xử lý này **có thực sự đáp ứng mục tiêu của hệ thống không**, và bằng số đo nào?”. Đây là bước thiết yếu khi cân nhắc Data-Oriented Programming (DOP) và Data-Oriented Design (DOD): tách xử lý khỏi cấu trúc dữ liệu, dùng hợp đồng rõ, giảm trạng thái biến đổi, rồi mới đánh giá tác động của bố cục bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD.

Giả sử một dịch vụ xử lý các sự kiện vị trí của thực thể. Một lập trình viên đổi mảng object thành các cột `Float64Array`/`Uint8Array` để quét liên tục. Benchmark vòng lặp cho thấy mỗi lượt nhanh hơn, nhưng request thật lại chậm hơn vì phải chuyển object sang cột và sao chép kết quả. Ở một tình huống khác, xử lý theo batch làm thông lượng tăng gấp đôi nhưng khiến những sự kiện đến đầu batch phải chờ lâu hơn. Một pool buffer giảm allocation count nhưng giữ hàng trăm MiB sau thời điểm tải đỉnh.

Ba ví dụ đều chỉ ra cùng một nguyên tắc: **không có một chỉ số hiệu năng duy nhất đủ để kết luận**. Cần đo ít nhất bốn nhóm có liên hệ nhưng khác nhau: **thông lượng, độ trễ, cấp phát và mức sử dụng bộ nhớ**; đồng thời duy trì tính đúng đắn và cùng hợp đồng đầu vào/đầu ra.

**Kết quả học tập:** sau bài này, bạn có thể thiết kế một phép đo có phạm vi rõ; tính thông lượng đúng đơn vị; phân biệt latency trung bình và p50/p95/p99; nhận diện queueing, backpressure và coordinated omission; phân biệt allocation rate với heap live set, RSS và direct memory; viết benchmark TypeScript/Node.js có kiểm tra tính đúng; sử dụng công cụ phù hợp trên JVM; và đưa ra quyết định tối ưu dựa trên workload thật thay vì một kết quả microbenchmark riêng lẻ.

## 1. Đo để trả lời một câu hỏi, không chỉ tạo một con số

Một thử nghiệm có giá trị bắt đầu từ **giả thuyết có thể bác bỏ**. Ví dụ:

> “Ở workload gồm 100.000 thực thể, mật độ active 25%, chuyển kernel cập nhật sang SoA sẽ giảm thời gian xử lý một tick mà không tăng quá ngân sách bộ nhớ, không thay đổi kết quả và không làm độ trễ p99 end-to-end xấu đi.”

Giả thuyết này có:

- **Đối tượng đo:** tick cập nhật trạng thái và request bao quanh tick.
- **Dữ liệu:** số lượng thực thể, mật độ, phân bố active, kích thước batch.
- **Biến thay đổi:** layout AoS hay SoA.
- **Đường baseline:** triển khai hiện tại đúng chức năng.
- **Tiêu chí thành công:** cùng kết quả, cải thiện latency hay throughput theo ngưỡng, memory trong ngân sách.
- **Điều kiện phản chứng:** giảm thời gian kernel nhưng làm tệ hơn end-to-end hoặc giữ quá nhiều RAM.

Nếu không nêu phạm vi, câu “SoA nhanh hơn 30%” có thể chỉ nói về một vòng `for` trong khi ứng dụng dành phần lớn thời gian ở I/O, validation, chuyển đổi và lưu kết quả.

### Chu trình đo và tối ưu

```mermaid
flowchart TD
    A["Xác định mục tiêu và hợp đồng đúng đắn"] --> B["Chọn metric và phạm vi đo"]
    B --> C["Dựng baseline có thể tái lập"]
    C --> D["Profile để tìm chi phí chi phối"]
    D --> E["Chỉ thay đổi một giả thuyết chính"]
    E --> F["So sánh correctness + throughput + latency + memory"]
    F --> G{"Đạt mục tiêu trên workload đại diện?"}
    G -->|"Không"| D
    G -->|"Có"| H["Giữ cải tiến, ghi lại số đo và regression"]
```

**Độ chính xác của chức năng là điều kiện tiên quyết.** Một phiên bản “nhanh” hơn vì bỏ qua 20% bản ghi, thay đổi đơn vị thời gian hoặc không kiểm tra input **không phải cùng phép đo**.

## 2. Bốn nhóm chỉ số: đơn vị và ý nghĩa

| Nhóm | Câu hỏi | Đơn vị thường dùng | Cảnh báo |
|---|---|---|---|
| **Throughput** | Trong một khoảng thời gian, xử lý thành công bao nhiêu công việc? | request/s, record/s, tick/s, byte/s | Phải định nghĩa “đã xử lý” và kích thước công việc |
| **Latency** | Một công việc phải chờ bao lâu từ điểm A tới điểm B? | ms, µs; p50/p95/p99 | Mean không nói hết đuôi phân bố |
| **Allocation** | Mỗi công việc tạo mới bao nhiêu bộ nhớ? Tốc độ cấp phát? | byte/op, MB/s, allocs/s | Không suy từ heap delta |
| **Memory usage** | Hệ thống đang giữ hoặc chiếm bao nhiêu tài nguyên bộ nhớ? | MiB heap, RSS, external, direct, peak | Không đồng nghĩa tổng bytes từng được cấp phát |

Cần phân biệt **kích thước đầu vào**, **đơn vị công việc hoàn thành** và **đơn vị tài nguyên**. Ví dụ 10.000 request/s, mỗi request có 1 record, không tương đương 10.000 request/s, mỗi request có 10.000 records. Nếu xét khả năng xử lý dữ liệu, phải ghi thêm `records/s` và phân bố `records/request`.

Những metric phụ giúp giải thích bốn nhóm chính:

- Số request đang xử lý (*in-flight*) và độ dài queue.
- Tỷ lệ thành công, timeout, retry và backpressure.
- CPU utilization, scheduling time, GC pause, heap live set.
- Băng thông mạng/đĩa, cache miss, page faults.
- Thời gian nhập/chuyển đổi dữ liệu và xuất/serialize kết quả.

Metric nào không liên quan giả thuyết có thể để ngoài dashboard chính; nhưng khi gặp bất thường, chúng giúp **giải thích nguyên nhân**, không chỉ quan sát kết quả.

## 3. Thông lượng: định nghĩa mẫu số và tử số

Với một khoảng đo ổn định từ `t_0` đến `t_1`:

\[
\text{Throughput} = \frac{\text{số đơn vị công việc hoàn thành hợp lệ}}{t_1-t_0}.
\]

Nếu 20.000 request được hoàn thành **thành công** trong 10 giây, thông lượng thành công là 2.000 request/s. Nếu có 1.000 request lỗi trong cùng thời gian, có thể báo riêng **attempt rate** 2.100 request/s và **success rate** 2.000 request/s; không trộn các định nghĩa.

### Những nhãn cần định nghĩa rõ

| Nhãn | Cách đếm |
|---|---|
| `offered_rate` | Công việc tải giả lập hoặc nguồn bên ngoài đã tạo/đưa vào |
| `accepted_rate` | Công việc dịch vụ chấp nhận, chưa chắc hoàn thành |
| `completed_rate` | Công việc kết thúc, có thể gồm cả lỗi |
| `success_rate` | Công việc kết thúc và đáp ứng hợp đồng thành công |
| `records_per_second` | Tổng bản ghi **thực sự xử lý** chia thời gian |
| `bytes_per_second` | Bytes có nghĩa theo chiều/điểm đo đã định nghĩa |

Một dịch vụ từ chối 50% yêu cầu lúc quá tải vẫn có thể hiển thị số “request đã nhận” rất cao. Vì vậy, **throughput phải đi cùng error rate và độ trễ**.

### Batch không tự làm throughput có thể so trực tiếp

Ví dụ hệ thống A xử lý 100 batch/s, mỗi batch 1.000 records. Hệ thống B xử lý 500 batch/s, mỗi batch 100 records:

- A: 100.000 records/s.
- B: 50.000 records/s.

**Batch/s không cùng đơn vị với record/s.** Khi so kích thước batch khác nhau, hãy báo cả `batch/s`, `record/s`, kích thước batch, latency mỗi record/request và peak memory.

## 4. Độ trễ: phải chỉ ra bắt đầu và kết thúc ở đâu

Một hệ thống có thể có nhiều định nghĩa latency:

```text
Sự kiện phát sinh
   |
   v
[Đợi trong queue] → [Xác thực/parse] → [Chuyển đổi dữ liệu]
   |                                     |
   +------→ [Kernel xử lý] → [Serialize] → [I/O gửi trả]
                                               |
                                               v
                                         Kết quả được nhận

End-to-end latency: từ sự kiện/request được phát đến kết quả hoàn thành.
Service time:       thời gian thực sự xử lý trên một worker.
Queue wait:         thời gian chờ trước khi worker bắt đầu.
Kernel time:        chỉ phần tính toán đã chọn.
```

Một cách phân rã gần đúng:

\[
L_{\text{end-to-end}}
=L_{\text{queue}}+L_{\text{service}}+L_{\text{transport/other}}.
\]

**Không được cộng p99 của từng thành phần rồi gọi đó là p99 end-to-end.** Percentile của tổng không bằng tổng percentile, vì phân bố và tương quan giữa các giai đoạn có thể khác nhau. Công thức phân rã hữu ích cho **thời gian của từng request** hoặc mean trên cùng tập quan sát; muốn p99 end-to-end phải đo trực tiếp end-to-end.

### Định nghĩa SLI/SLO trước khi đo

Ví dụ một mục tiêu có thể là:

- ≥ 99,9% request thành công trong cửa sổ được xác định.
- p99 **end-to-end** không vượt 200 ms ở mức tải mục tiêu.
- P95 queue wait không vượt một ngân sách cụ thể.
- Peak RSS không vượt ngân sách container.

Các ngưỡng này **chỉ là ví dụ cách định nghĩa**, không phải mức phù hợp cho mọi ứng dụng. Một pipeline ETL theo batch có thể ưu tiên `records/s` và memory footprint, trong khi API tương tác ưu tiên latency đuôi và lỗi timeout.

## 5. Mean, p50, p95 và p99 đo những điều khác nhau

Giả sử có 100 request, 99 request mất 10 ms và một request mất 1.000 ms:

\[
\bar{L}=\frac{99\times10+1\times1000}{100}=19{,}9\text{ ms}.
\]

Giá trị mean 19,9 ms không cho thấy rõ có một request mất **1 giây**. Với quy ước percentile **nearest-rank**:

- p50 = 10 ms.
- p95 = 10 ms.
- p99 = 10 ms nếu có 100 mẫu sắp tăng và 99 mẫu đầu là 10 ms.
- max = 1.000 ms.

Ví dụ này cũng giải thích vì sao **p99 không phải lúc nào cũng hiển thị outlier lớn nhất** trong một mẫu nhỏ. Khi gọi p99, phải nêu số lượng quan sát và thuật toán percentile; nếu chỉ có 20 mẫu, p99 gần như một thống kê biên rất thiếu ổn định.

### Các thống kê nên báo cùng nhau

| Thống kê | Ý nghĩa |
|---|---|
| Mean | Trung bình số học; dễ dùng trong mô hình tổng chi phí |
| Median/p50 | Trải nghiệm điển hình của một nửa mẫu |
| p90/p95 | Đuôi chậm, phần đáng kể request bị ảnh hưởng |
| p99/p99.9 | Đuôi sâu; cần nhiều quan sát và thời gian đo |
| Min/max | Ranh giới của mẫu, nhạy với nhiễu và cỡ mẫu |
| Count | Số quan sát; không thể thiếu khi báo percentile |
| Histogram | Phân bố để phân tích, tổng hợp nhiều cửa sổ đúng cách |

Nếu thiết bị đo/lưu sử dụng histogram theo bucket, percentile thường là **ước lượng**. Khi so hai môi trường, cần ghi cấu hình bucket/resolution. **Trung bình cộng p99 từ các phút khác nhau thường không tạo được p99 của toàn bộ tập dữ liệu**; nên gộp histogram hoặc các mẫu theo phương pháp phù hợp.

## 6. Một hàm percentile có chính sách rõ trong TypeScript

Đoạn mã dưới dùng nearest-rank với `p` trong `[0,1]`, trả `null` cho tập rỗng. Đây là helper cho **bộ test và phép đo nhỏ**, không phải hệ thống histogram production.

```ts
type LatencySummary = Readonly<{
  count: number;
  meanMs: number | null;
  p50Ms: number | null;
  p95Ms: number | null;
  p99Ms: number | null;
  maxMs: number | null;
}>;

function percentile(
  sortedAscending: ReadonlyArray<number>,
  p: number
): number | null {
  if (!Number.isFinite(p) || p < 0 || p > 1) {
    throw new Error("Percentile must be in [0,1]");
  }
  if (sortedAscending.length === 0) return null;
  const rank = Math.max(
    0, Math.ceil(p * sortedAscending.length) - 1
  );
  return sortedAscending[rank];
}

function summarizeLatencies(
  samplesMs: ReadonlyArray<number>
): LatencySummary {
  if (!samplesMs.every((ms) =>
    Number.isFinite(ms) && ms >= 0)) {
    throw new Error("Latency samples must be finite and nonnegative");
  }
  if (samplesMs.length === 0) {
    return {
      count: 0, meanMs: null, p50Ms: null,
      p95Ms: null, p99Ms: null, maxMs: null
    };
  }
  const sorted = [...samplesMs].sort((a, b) => a - b);
  const meanMs = samplesMs.reduce((s, v) => s + v, 0)
    / samplesMs.length;
  return {
    count: samplesMs.length,
    meanMs,
    p50Ms: percentile(sorted, 0.5),
    p95Ms: percentile(sorted, 0.95),
    p99Ms: percentile(sorted, 0.99),
    maxMs: sorted[sorted.length - 1]
  };
}
```

Kiểm thử các trường hợp biên:

```ts
import assert from "node:assert/strict";

assert.deepStrictEqual(summarizeLatencies([]), {
  count: 0, meanMs: null, p50Ms: null,
  p95Ms: null, p99Ms: null, maxMs: null
});
assert.equal(summarizeLatencies([7]).p99Ms, 7);
assert.equal(summarizeLatencies([3, 1, 2]).p50Ms, 2);
assert.equal(summarizeLatencies(
  [...Array(99).fill(10), 1000]
).p99Ms, 10);
assert.equal(summarizeLatencies(
  [...Array(99).fill(10), 1000]
).maxMs, 1000);
assert.throws(() => summarizeLatencies([NaN]));
assert.throws(() => percentile([1], 1.1));
```

Hàm chỉ nhận các mẫu đã thu thập và **không làm thay đổi input**. Nó sort một bản sao, nên cần `O(M \log M)` thời gian và `O(M)` bộ nhớ cho M samples. Với hàng triệu request, không nên giữ mọi latency trong một array vô hạn: dùng histogram có ngân sách, sampling được mô tả rõ hoặc công cụ quan sát đã được thiết kế cho hệ thống production.

**Lưu ý về so sánh số thực:** median/p99 theo mẫu không phải lời hứa mọi request sẽ nằm dưới đó. Các metric này chỉ mô tả **phân bố quan sát được** tại các điều kiện được ghi lại.

## 7. Tail latency và “coordinated omission”

Một benchmark có thể vô tình **bỏ qua khoảng thời gian hệ thống tắc nghẽn**. Ví dụ load generator gửi request mới **chỉ sau khi request trước hoàn thành**. Khi service bị treo 1 giây, generator cũng ngừng gửi; không có các request mới đến trong khoảng đó để “ghi nhận” thời gian chờ. Sau khi service phục hồi, generator lại gửi như thường.

Hiện tượng này thường được gọi là **coordinated omission**: phép đo bỏ sót hoặc đánh giá thấp latency mà một lịch đến độc lập có thể đã trải nghiệm. Điều đó **không có nghĩa mô hình closed-loop luôn sai**. Nếu người dùng thực sự chỉ gửi request kế tiếp sau khi nhận kết quả, closed-loop có thể là mô hình đúng. Nhưng nếu mục tiêu là đo một dịch vụ nhận yêu cầu liên tục từ nhiều nguồn ngoài, phải kiểm soát **arrival schedule** độc lập với tốc độ phản hồi.

### Những câu hỏi cần hỏi load generator

- Tải **open-loop** (lịch đến dự kiến theo thời gian) hay **closed-loop** (mỗi client chờ xong mới gửi)?
- Latency bắt đầu từ **thời gian dự kiến đến**, lúc enqueue thực tế hay lúc worker bắt đầu?
- Nếu generator bị nghẽn và gửi muộn, phần thời gian chờ đó có được tính không?
- Request timeout/error có được ghi vào phân bố hay bị bỏ khỏi thống kê?
- Queue có giới hạn, có backpressure, reject hoặc drop không?
- Người phát tải có đủ CPU/network để duy trì offered rate không?

Không có một cách sửa coordinated omission cho mọi workload. **Thời gian đến và chính sách timeout phải xuất phát từ hành vi thật**; phương pháp hiệu chỉnh thống kê cần được công bố, không tự cộng một latency giả vào mỗi mẫu.

## 8. Concurrency, saturation và định luật Little

**Concurrency** là số công việc đang chờ/được xử lý đồng thời; **parallelism** là số công việc có thể thực sự tiến triển song song trên tài nguyên tính toán. Tăng concurrency có thể tăng throughput khi workload đang đợi I/O; với kernel CPU-bound một event loop, nó không tự tạo thêm CPU.

Trong hệ thống ổn định, định luật Little:

\[
L=\lambda W
\]

với:

- `L`: số công việc trung bình trong hệ thống (bao gồm queue nếu định nghĩa bao gồm queue);
- `\lambda`: tốc độ đến/hoàn thành trung bình ở trạng thái ổn định, không tích lũy backlog;
- `W`: **thời gian trung bình** một công việc ở trong cùng phạm vi hệ thống.

Ví dụ minh họa: với 1.000 request/s và end-to-end mean 20 ms = 0,02 s, số request trong hệ thống trung bình xấp xỉ `1.000 × 0,02 = 20`. Đây **không phải công thức dùng p99 để tính concurrency**, và không áp dụng thẳng nếu arrival rate khác completion rate trong giai đoạn queue tăng vô hạn.

### Saturation

Khi nguồn tải tăng:

1. Throughput có thể tăng gần tuyến tính.
2. Tới ngưỡng CPU, I/O, lock hoặc memory bandwidth, throughput **bắt đầu bão hòa**.
3. Nếu offered rate tiếp tục tăng mà không có admission control, queue wait tăng mạnh.
4. Latency p95/p99 có thể tăng trong khi throughput gần như không đổi.
5. Nếu reject/drop, throughput của request **được xử lý thành công** phải tính riêng lỗi.

Vì vậy, một hệ thống “xử lý 50.000 record/s” chưa chắc tốt nếu phải chờ queue 30 giây để được xử lý. **Throughput luôn cần đặt bên cạnh latency, độ dài queue và tỷ lệ thành công.**

## 9. Open-loop, closed-loop và burst test

| Mô hình | Công việc được sinh khi nào? | Đo được điều gì? | Cần lưu ý |
|---|---|---|---|
| **Closed-loop** | Client hoàn thành một request rồi mới tạo request tiếp | Hành vi client tương tác, số client cố định | Offered rate phụ thuộc độ trễ phản hồi |
| **Open-loop** | Theo lịch đến độc lập của nguồn tải | Khả năng chịu arrival rate, queueing | Load generator phải giữ được lịch và đo thời gian gửi muộn |
| **Burst/backlog** | Đẩy một lượng lớn công việc vào queue cùng lúc | Drain time, backpressure, peak queue | Queue wait của job cuối có thể rất lớn theo thiết kế |
| **Steady-state** | Sau warm-up, tải và tài nguyên gần ổn định | So throughput/latency có thể tái lập | Cần tránh trộn thời gian khởi động |
| **Soak/endurance** | Tải kéo dài sau khi ổn định | Retention, leak, GC và tail dài hạn | Cần monitor nhiều loại memory và lỗi |

Không nên gọi một phép đo với một batch tất cả request enqueue ở `t=0` là “open-loop arrival test”. Nó là **burst test**. Không nên gọi một vòng đồng bộ `for` trên CPU một nhân là “test 16 worker” chỉ vì tạo 16 Promise.

Đối với batch analytics, **tải theo lô** có thể là kịch bản thực; đối với API, cần thêm steady load và burst để quan sát cả latency thông thường lẫn tình trạng quá tải.

## 10. Cấp phát (allocation) khác mức sử dụng bộ nhớ

Giả sử một pipeline cấp phát 100 MB dữ liệu tạm mỗi giây rồi giải phóng nhanh. Heap sau GC có thể ổn định ở 50 MB, nhưng **allocation rate vẫn là 100 MB/s**. Ngược lại, một pool chỉ cấp phát một lần rồi giữ 500 MB trong nhiều giờ có thể có **allocation rate gần 0** ở trạng thái ổn định nhưng memory footprint rất cao.

Hai khái niệm:

\[
\text{Allocation rate}
=\frac{\text{tổng số byte mới cấp phát}}{\Delta t}.
\]

\[
\text{Live/retained memory tại }t
=\text{bộ nhớ vẫn có thể được tham chiếu hoặc giữ bởi runtime ở thời điểm }t.
\]

**`heapUsed_{after} - heapUsed_{before}` không phải tổng bytes allocated.** GC có thể thu hồi trong khoảng đo; một object tạo rồi chết không còn nằm ở heap snapshot sau; allocator có thể giữ vùng memory đã reserve để tái sử dụng. Với V8/JVM, code còn có tối ưu loại bỏ allocation tùy tình huống.

Các metric thường cần cùng theo dõi:

| Metric | Giúp trả lời | Không tự trả lời |
|---|---|---|
| `bytes_allocated/op` | Mỗi tác vụ tạo mới bao nhiêu bytes? | Giữ lại bao lâu? |
| `allocation_rate_MBps` | Có tạo nhiều object tạm không? | RAM peak hiện tại? |
| `heap_used_after_GC` | Có nhiều object còn sống không? | Tổng RSS hoặc native memory? |
| `heap_committed/reserved` | Runtime đã giữ vùng heap bao nhiêu? | Tất cả đều chứa object đang dùng? |
| `RSS` | OS thấy process giữ bao nhiêu resident memory? | Mọi byte đều do JS/Java object? |
| `external/direct/native` | Buffer ngoài managed heap đang dùng bao nhiêu? | Tự động đã trả lại OS khi không còn reference? |
| `peak memory` | Có vượt ngân sách ở tải đỉnh không? | Dùng bao nhiêu memory trong cả vòng đời? |

Không nên tối ưu allocation count bằng cách giữ object sống lâu mãi. Cần xem cả **allocation churn và retention**.

## 11. Bộ nhớ của một process gồm nhiều vùng

Các loại footprint có thể cùng xuất hiện:

```text
Process RSS (mức resident ở OS, không đồng nghĩa heapUsed)
 ├─ Managed heap: object/arrays của runtime
 ├─ Code, JIT-compiled code và stack
 ├─ Native runtime, allocator và metadata
 ├─ Direct/off-heap / external buffers
 ├─ Memory-mapped pages, shared regions...
 └─ Phân mảnh và vùng được allocator giữ lại

Heap used: phần managed heap đang được tính là đã sử dụng.
RSS: số trang resident của process theo OS/runtime.
Peak RSS: đỉnh được quan sát trong thời gian đo.
```

**RSS không bằng phép cộng đơn giản của vài trường API.** Một số nhóm metric có thể lồng nhau hoặc được phân loại khác nhau theo runtime. Ví dụ Node.js `arrayBuffers` thường là một phần của `external`, nên cộng `external + arrayBuffers` sẽ đếm đôi vùng ấy.

Với container, có thể tồn tại giới hạn tài nguyên và cách tính memory khác với số liệu nhìn từ process. Khi đo memory budget, cần biết **giới hạn cgroup/container, số process/worker và memory native** chứ không chỉ một tham số heap.

### Lưu lượng bộ nhớ và footprint là hai thứ khác

Một kernel có thể chỉ giữ 100 MB dữ liệu nhưng mỗi giây quét lại 10 GB (đọc/ghi nhiều lượt). Ngược lại, một cache 2 GB có thể hầu như không được truy cập. **Memory bandwidth/cache locality** không được suy trực tiếp từ `heapUsed` hay RSS; chúng cần số đo về lượng dữ liệu truy cập, cache misses hoặc thời gian kernel trên phần cứng.

## 12. Công cụ quan sát trong Node.js và trên JVM

**Node.js/V8** và **JVM** có cách báo memory khác nhau; cần chọn công cụ theo runtime, không so một số `heapUsed` của Node với `RSS` của JVM như cùng chỉ số.

| Mục tiêu | Node.js/V8 | Java/JVM |
|---|---|---|
| Đo đồng hồ monotonic | `performance.now()` hoặc `process.hrtime.bigint()` | `System.nanoTime()` trong harness; JMH cho microbench |
| CPU hot path | CPU profiler/DevTools, profiling sampling | JFR, async-profiler, JMH profiler |
| Allocation hot path | Allocation sampling/heap profiler, V8 instrumentation | JFR allocation events, JMH `-prof gc` |
| Heap/live set | Heap snapshots, `process.memoryUsage()` | JFR, heap dump, GC logs, MXBeans |
| GC pause/tần suất | GC events/instrumentation theo Node version và cấu hình | GC logs, JFR GC events |
| Native/direct footprint | `external`, `arrayBuffers`, RSS, công cụ OS | Native Memory Tracking, direct buffer metrics, RSS |
| Độ trễ request | Timer + tracing/histogram | Timer + tracing/histogram |
| Throughput hệ thống | Completed units/wall-clock | Completed units/wall-clock |

**JMH** giải quyết nhiều vấn đề thường gặp của microbenchmark JVM như warm-up, fork, JIT, dead-code elimination và cách thu mẫu — nhưng kết quả JMH vẫn phải có **đúng workload và semantic contract**. **JFR** giúp quan sát allocation, GC và các sự kiện runtime với overhead tùy cấu hình; không nên xem một sự kiện allocation sampling như bảng kê tuyệt đối mọi object nếu chế độ thu thập không hỗ trợ điều đó.

Trong Node.js, `process.memoryUsage()` thường có các trường như `rss`, `heapTotal`, `heapUsed`, `external` và `arrayBuffers`. Kiểu và hành vi đo phụ thuộc phiên bản Node và cấu hình runtime. Để đo **allocation rate thực**, hãy dùng profiler/allocation sampling thích hợp; không dùng chênh lệch heap trước/sau làm số bytes allocated.

### 12.1. Ví dụ JMH trên JVM: đo đúng đơn vị công việc

Với Java, **JMH** là lựa chọn phù hợp cho benchmark một kernel nhỏ. Mẫu sau đo một lượt quét mảng đã được cấp phát ở `@Setup`, vì vậy metric được gắn nhãn **kernel-only**, không tự bao gồm parse dữ liệu hoặc allocation đầu vào:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class ColumnScanBenchmark {
    @Param({"1024", "65536"})
    public int length;

    private double[] column;

    @Setup(Level.Trial)
    public void prepare() {
        column = new double[length];
        for (int i = 0; i < length; i++) {
            column[i] = (i % 11) - 5;
        }
    }

    @Benchmark
    public double scanColumn() {
        double total = 0;
        for (int i = 0; i < column.length; i++) {
            total += column[i];
        }
        return total;
    }
}
```

Khi dùng JMH thực tế, thêm dependency/annotation processor qua hệ thống build của project, đặt code trong source set benchmark và chạy cùng nhiều iteration/fork. Profiler `gc` của JMH có thể báo `gc.alloc.rate.norm` (đơn vị **bytes/op** theo cách JMH định nghĩa). **Không suy ra từ kết quả của kernel-only rằng toàn request cấp phát 0 bytes**: decode, chuyển đổi, projection và I/O chưa nằm trong phạm vi đo. JIT có thể thay đổi code sinh ra theo dữ liệu, vòng lặp và phiên bản JVM; vẫn phải so kết quả với reference và đo end-to-end.

## 13. Thiết kế workload AoS/SoA có thể kiểm tra đúng đắn

Ta dùng bài toán: một lô gồm các đối tượng có `id`, `value` và `active`. Kernel cần tính `count` và `sum` của những bản ghi active, **giữ nguyên đầu vào và thứ tự duyệt**, và không đọc giá trị inactive. `value` được chọn là số nguyên nhỏ để dễ so kết quả chính xác ở ví dụ đo.

Hai cách biểu diễn:

**Array of Structures (AoS):**

```text
rows:
  [{id:1, value:10, active:true},
   {id:2, value:NaN, active:false},
   {id:3, value:-4, active:true}]
```

**Structure of Arrays (SoA):**

```text
ids:       [ 1,   2,  3 ]
values:    [10, NaN, -4 ]
active:    [ 1,   0,  1 ]
```

SoA có thể thuận lợi khi kernel cần quét các cột số liên tục, nhưng chuyển đổi AoS→SoA tốn thời gian và bộ nhớ. **Ta sẽ đo cả đường kernel-only và đường có chuyển đổi**, không coi cải thiện kernel là kết luận cuối.

### Bộ dữ liệu và hai implementation

Các đoạn TypeScript ở mục 13–18 có thể được đặt trong **cùng một tệp**. Cần import `assert` của mục 6 và `performance`/`process` ở những mục bên dưới một lần. Tất cả ví dụ chạy trong môi trường Node.js có TypeScript toolchain phù hợp; file Markdown không tự cấu hình package/build.

```ts
type DomainRow = Readonly<{
  id: number;
  value: number;
  active: boolean;
}>;

type Columns = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

type CountAndSum = Readonly<{
  count: number;
  sum: number;
}>;

function makeRows(n: number, density: number): DomainRow[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      n > 1_000_000 ||
      !Number.isFinite(density) ||
      density < 0 || density > 1) {
    throw new Error("Invalid fixture arguments");
  }
  const activeOutOf100 = Math.round(density * 100);
  return Array.from({ length: n }, (_, i) => {
    // Phân bố xác định để benchmark có thể tái lập.
    const active = ((i * 37) % 100) < activeOutOf100;
    return {
      id: i + 1,
      value: active ? (i % 11) - 5 : Number.NaN,
      active
    };
  });
}

function toColumns(rows: ReadonlyArray<DomainRow>): Columns {
  const n = rows.length;
  const ids = new Int32Array(n);
  const values = new Float64Array(n);
  const active = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const row = rows[i];
    ids[i] = row.id;
    values[i] = row.value;
    active[i] = row.active ? 1 : 0;
  }
  return { ids, values, active };
}

function sumRows(rows: ReadonlyArray<DomainRow>): CountAndSum {
  let count = 0;
  let sum = 0;
  for (const row of rows) {
    if (!row.active) continue;
    count++;
    sum += row.value;
  }
  return { count, sum };
}

function sumColumns(columns: Columns): CountAndSum {
  const n = columns.active.length;
  if (columns.ids.length !== n ||
      columns.values.length !== n) {
    throw new Error("SoA columns have different lengths");
  }
  let count = 0;
  let sum = 0;
  for (let i = 0; i < n; i++) {
    if (columns.active[i] !== 1) continue;
    count++;
    sum += columns.values[i];
  }
  return { count, sum };
}
```

**Giới hạn của ví dụ:** `makeRows` chỉ tạo dữ liệu hợp lệ đã được kiểm soát; trong production, ranh giới input phải kiểm tra `id`, mask, value hữu hạn và uniqueness theo schema. `sumRows` và `sumColumns` không phải parser cho dữ liệu chưa tin cậy. Nếu kernel đọc từ file/DB bên ngoài, phải validation trước khi đo hot path hoặc tính cả validation trong phép đo end-to-end. `id` chỉ dùng để minh họa layout; phép tính tổng không dùng ID, nên nếu tối ưu thực tế bỏ hẳn cột ID thì memory footprint phải được báo trung thực.

## 14. Test tương đương trước khi đo tốc độ

Nếu một phiên bản bỏ qua các bản ghi inactive khác với baseline, hoặc đọc giá trị `NaN` ở slot inactive, kết quả có thể sai. Với giá trị nguyên nhỏ và số lượng tối đa một triệu trong fixture, tổng nằm trong miền chính xác của `number` nên phép so nghiêm ngặt phù hợp.

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 10_001]) {
  for (const density of [0, 0.01, 0.25, 0.5, 1]) {
    const rows = makeRows(n, density);
    const columns = toColumns(rows);
    assert.deepStrictEqual(sumColumns(columns), sumRows(rows));
  }
}

assert.deepStrictEqual(sumRows([]), { count: 0, sum: 0 });
assert.deepStrictEqual(
  sumColumns(toColumns(makeRows(1, 1))),
  sumRows(makeRows(1, 1))
);
assert.deepStrictEqual(
  sumColumns(toColumns(makeRows(1, 0))),
  { count: 0, sum: 0 }
);
```

Ma trận test bao gồm **mảng rỗng, singleton, all-active, all-inactive, mật độ thưa và ranh giới 31/32/33**. Với workload tính số thực tùy ý, phép cộng theo thứ tự khác có thể cho khác biệt làm tròn; cần dung sai hoặc reduction xác định đã được hợp đồng chấp thuận.

**Quan trọng:** so sánh cả count và sum, không chỉ sum. Hai dữ liệu có thể đều có sum 0 nhưng số phần tử active khác nhau. Trong ứng dụng dùng ECS, phải kiểm tra thêm **ID↔offset, thứ tự và mapping component**, vì cùng count/sum vẫn có thể gắn giá trị cho sai thực thể.

## 15. Đồng hồ monotonic và một bộ đo đồng bộ

Trong Node.js, `performance.now()` cung cấp đồng hồ có độ phân giải cao dựa trên mốc monotonic phù hợp để đo khoảng thời gian. Không dùng `Date.now()` để suy đoán một kernel chỉ mất vài micro-giây, và không dùng wall-clock lịch để so khi đồng hồ hệ thống có thể được điều chỉnh.

Hàm sau đo **mỗi lần gọi một kernel đồng bộ**. Nó ghi nhận wall-clock throughput, phân bố thời gian từng lần gọi và một checksum quan sát kết quả:

```ts
import { performance } from "node:perf_hooks";

type SyncBenchmark = Readonly<{
  name: string;
  operations: number;
  wallMs: number;
  throughputOpsPerSecond: number;
  latency: LatencySummary;
  checksum: number;
}>;

function measureSync(
  name: string,
  operation: () => number,
  warmup = 200,
  operations = 1_000
): SyncBenchmark {
  if (!Number.isSafeInteger(warmup) || warmup < 0 ||
      !Number.isSafeInteger(operations) || operations <= 0) {
    throw new Error("Invalid benchmark size");
  }

  let checksum = 0;
  for (let i = 0; i < warmup; i++) {
    checksum += operation();
  }

  const durationsMs: number[] = [];
  const runStart = performance.now();
  for (let i = 0; i < operations; i++) {
    const start = performance.now();
    checksum += operation();
    durationsMs.push(performance.now() - start);
  }
  const wallMs = performance.now() - runStart;
  if (!Number.isFinite(checksum) || !(wallMs > 0)) {
    throw new Error("Invalid benchmark measurement");
  }
  return {
    name,
    operations,
    wallMs,
    throughputOpsPerSecond: operations / (wallMs / 1000),
    latency: summarizeLatencies(durationsMs),
    checksum
  };
}
```

Chạy với cùng một bộ dữ liệu:

```ts
const rows = makeRows(20_000, 0.25);
const columns = toColumns(rows);
const expected = sumRows(rows);
assert.deepStrictEqual(sumColumns(columns), expected);

const aosHot = measureSync(
  "AoS kernel",
  () => sumRows(rows).sum
);
const soaHot = measureSync(
  "SoA kernel (columns built once)",
  () => sumColumns(columns).sum
);
const soaWithImport = measureSync(
  "SoA including AoS-to-SoA conversion",
  () => sumColumns(toColumns(rows)).sum,
  30,
  200
);

console.log(aosHot);
console.log(soaHot);
console.log(soaWithImport);
// Không có số ms/s nào được dự đoán trước:
// Kết quả phụ thuộc Node/V8, JIT, CPU, load và dữ liệu.
```

### Cách diễn giải đúng

- `aosHot`: đo quét mảng object đã tồn tại.
- `soaHot`: đo quét cột đã tạo một lần; **không tính chi phí import**.
- `soaWithImport`: tính chuyển đổi vào trong mỗi operation; nếu pipeline thực import cho từng request, đây là comparison gần end-to-end hơn.
- `throughputOpsPerSecond` đếm **số lượt gọi kernel**, không phải request/s thật. Vì mỗi lượt xử lý 20.000 rows, có thể tính `records/s` theo số row thực sự duyệt và thời gian đo, nhưng cần ghi rõ `rows/operation`.
- `latency.p99Ms` là thời gian **mỗi lượt gọi đồng bộ trong harness**, không phải latency request bao gồm queue, I/O và serialization.

**Giới hạn của harness:** `performance.now()` có overhead và độ phân giải hữu hạn; mỗi iteration đang đo một operation có thể rất nhanh. Với kernel vài nanosecond/microsecond, nên đo theo nhóm nhiều operations và chuẩn hóa theo tổng, hoặc dùng framework benchmark chuyên dụng. Không có kỹ thuật bấm giờ nào tự loại bỏ tác động JIT, optimizer, GC, CPU scheduling hay nhiễu hệ điều hành. `checksum` được sử dụng để làm kết quả có thể quan sát, nhưng không phải bằng chứng JIT không tối ưu những phần không cần thiết.

**Không so số lần operations khác nhau như thể chúng có cùng độ tin cậy thống kê.** `soaWithImport` sử dụng ít lần đo hơn để tránh lãng phí cấp phát, nên sai số và mức tin cậy có thể khác; đối với kết luận nghiêm túc cần lặp nhiều process/fork và phân tích phân bố các đợt chạy.

## 16. Vì sao cần benchmark kernel-only lẫn end-to-end?

Đường thực có thể bao gồm:

```text
Input JSON / database rows
      |
      v
Validation + parsing + normalization
      |
      v
AoS-to-SoA conversion / batch materialization
      |
      v
Hot kernel: scan / simulation / aggregation
      |
      v
SoA-to-domain projection / serialization
      |
      v
Output I/O, network, persistence
```

Đặt:

\[
T_{\mathrm{SoA}}(k)
=T_{\mathrm{import}}+kT_{\mathrm{kernel,SoA}}+T_{\mathrm{export}}
\]

\[
T_{\mathrm{AoS}}(k)
=kT_{\mathrm{kernel,AoS}}
\]

trong một mô hình đơn giản mà dữ liệu đầu vào đã là AoS, cùng được xử lý `k` lượt và chỉ cần import/export một lần. Đây là **mô hình chi phí, không phải số đo**; validation, I/O và buffer lifetime có thể cần thêm vào cả hai vế.

Nếu import/export tốn nhiều nhưng dữ liệu được quét lặp lại 100 tick, chi phí chuyển đổi có thể được khấu hao. Nếu chỉ quét một lần, nó có thể làm SoA **chậm hơn end-to-end** dù kernel nhanh hơn.

### Ví dụ số học giả định

Giả sử:

| Thành phần | Thời gian giả định |
|---|---:|
| Một lượt AoS kernel | 5 ms |
| Một lượt SoA kernel | 3 ms |
| Chuyển AoS→SoA | 8 ms |
| Chuyển SoA→output | 2 ms |

Với `k=1`: AoS = 5 ms, SoA = 13 ms → SoA **chậm hơn**. Với `k=10`: AoS = 50 ms, SoA = 40 ms → SoA **nhanh hơn trong mô hình này**. Điểm hòa vốn khi:

\[
8+3k+2<5k \implies k>5.
\]

Không dùng bảng số học minh họa làm benchmark thực. Quyết định triển khai cần đo **đường thực và phân bố k**, bao gồm cả bộ nhớ giữ giữa các tick, schema cập nhật và chi phí đồng bộ giữa workers.

## 17. Đo độ trễ queue, service và end-to-end riêng

Nếu chỉ đo kernel đồng bộ, ta không nhìn thấy các request phải chờ trong queue. Ví dụ sau mô phỏng một **burst**: toàn bộ `jobs` được coi là đã enqueue tại cùng thời điểm; tối đa `concurrency` worker bất đồng bộ lấy lần lượt công việc. Đây **không phải open-loop rate-controlled generator**.

```ts
type BurstReport = Readonly<{
  offered: number;
  succeeded: number;
  failed: number;
  wallMs: number;
  successThroughputPerSecond: number;
  queueLatency: LatencySummary;
  serviceLatency: LatencySummary;
  endToEndLatency: LatencySummary;
}>;

async function runBurst(
  jobs: number,
  concurrency: number,
  task: (jobId: number) => Promise<void>
): Promise<BurstReport> {
  if (!Number.isSafeInteger(jobs) || jobs < 0 ||
      !Number.isSafeInteger(concurrency) ||
      concurrency <= 0) {
    throw new Error("Invalid load parameters");
  }

  const queuedAt = performance.now();
  const queueWaits: number[] = [];
  const serviceTimes: number[] = [];
  const endToEndTimes: number[] = [];
  let nextJob = 0;
  let succeeded = 0;
  let failed = 0;

  async function worker() {
    for (;;) {
      const jobId = nextJob++;
      if (jobId >= jobs) return;

      const startedAt = performance.now();
      const queueMs = startedAt - queuedAt;
      try {
        await task(jobId);
        const finishedAt = performance.now();
        queueWaits.push(queueMs);
        serviceTimes.push(finishedAt - startedAt);
        endToEndTimes.push(finishedAt - queuedAt);
        succeeded++;
      } catch {
        failed++;
        // Production còn phải ghi latency và reason cho job lỗi,
        // không chỉ loại chúng khỏi histogram của success.
      }
    }
  }

  // Worker cùng event loop, phù hợp mô phỏng I/O bất đồng bộ;
  // KHÔNG tự tạo parallelism cho CPU-bound JS.
  const workers = Array.from(
    { length: Math.min(concurrency, jobs) },
    () => worker()
  );
  await Promise.all(workers);

  const wallMs = performance.now() - queuedAt;
  return {
    offered: jobs,
    succeeded,
    failed,
    wallMs,
    successThroughputPerSecond:
      wallMs > 0 ? succeeded / (wallMs / 1000) : 0,
    queueLatency: summarizeLatencies(queueWaits),
    serviceLatency: summarizeLatencies(serviceTimes),
    endToEndLatency: summarizeLatencies(endToEndTimes)
  };
}
```

Ví dụ chạy:

```ts
const report = await runBurst(
  100, 8,
  async () => {
    await new Promise<void>((resolve) => setTimeout(resolve, 2));
  }
);
assert.equal(report.offered, 100);
assert.equal(report.succeeded + report.failed, 100);
assert.equal(report.endToEndLatency.count, 100);
console.log(report);
```

### Diễn giải kết quả cẩn thận

- Vì 100 công việc vào queue cùng lúc, job cuối có thể chờ lâu hơn job đầu; `queueLatency` là **thời gian chờ từ đầu burst** đến khi worker nhận việc.
- `serviceLatency` là thời gian từ nhận việc đến khi task giải quyết, **không bao gồm chờ trước khi được giao**.
- `endToEndLatency` là thời gian từ lúc enqueue burst đến khi task hoàn thành; cần so nó với SLO nếu đây là mô hình công việc thật.
- `successThroughputPerSecond` chỉ tính kết thúc thành công, còn số job lỗi được báo riêng.
- Các histogram chỉ chứa **thời gian của job thành công** trong ví dụ. Nếu task chậm thường timeout/thất bại, chỉ nhìn “success p99” sẽ quá lạc quan; production phải theo dõi **thời gian đến lỗi, timeout và loss/rejection**.
- `setTimeout(2)` không cam kết chính xác 2 ms. Thời gian thực phụ thuộc event loop, OS và tải.

**Đồng hồ và thời gian khởi tạo:** toàn bộ job được “enqueue” trong mô hình ngay khi hàm bắt đầu; nó không lập lịch từng job độc lập theo phút/giây. Với một phép test arrival rate, cần ghi `scheduledArrivalAt` của từng job, độ trễ load generator và kết quả khi offered rate vượt capacity.

## 18. Đo mức sử dụng bộ nhớ trong Node.js

Node.js cho phép đọc snapshot memory của process. Ví dụ dưới quy đổi theo **MiB = 1.048.576 bytes**, không nhầm với MB thập phân:

```ts
import process from "node:process";

const MIB = 1024 * 1024;

type MemorySnapshot = Readonly<{
  rssMiB: number;
  heapUsedMiB: number;
  heapTotalMiB: number;
  externalMiB: number;
  arrayBuffersMiB: number;
}>;

function snapshotMemory(): MemorySnapshot {
  const m = process.memoryUsage();
  return {
    rssMiB: m.rss / MIB,
    heapUsedMiB: m.heapUsed / MIB,
    heapTotalMiB: m.heapTotal / MIB,
    externalMiB: m.external / MIB,
    arrayBuffersMiB: m.arrayBuffers / MIB
  };
}

const beforeMemory = snapshotMemory();
const largeColumns = toColumns(makeRows(100_000, 0.5));
const afterMemory = snapshotMemory();

console.log({ beforeMemory, afterMemory });
console.log(sumColumns(largeColumns));
```

**Không nên kết luận `afterMemory.heapUsedMiB - beforeMemory.heapUsedMiB` là allocation của `toColumns`.** Trong lời gọi có cả hàng trăm nghìn row object mới từ `makeRows`, các typed array, runtime internals và hoạt động GC. Typed array backing storage có thể xuất hiện trong `arrayBuffers`/`external`. Để định lượng chính xác đường allocation, dùng profiler allocation sampling hoặc phép đo có kiểm soát hơn.

Nếu muốn tính **payload thô đã chủ động yêu cầu** khi tạo các cột:

\[
B_{\mathrm{columns}}=N(4+8+1)=13N\text{ bytes}
\]

vì `Int32Array` có 4 bytes/phần tử, `Float64Array` có 8 và `Uint8Array` có 1. Với 100.000 slot, tổng payload các cột khoảng **1.300.000 bytes**, chưa tính header, alignment, row objects và allocator. Đây là **phép tính theo schema**, không phải RSS hay tổng JVM/V8 allocation thực.

### Peak RSS quan sát được trong tác vụ bất đồng bộ

```ts
async function observeAsyncPeak<T>(
  task: () => Promise<T>,
  intervalMs = 25
): Promise<{
  result: T;
  startRssMiB: number;
  endRssMiB: number;
  observedPeakRssMiB: number;
}> {
  if (!Number.isFinite(intervalMs) || intervalMs <= 0) {
    throw new Error("Invalid sampling interval");
  }
  const startBytes = process.memoryUsage().rss;
  let peakBytes = startBytes;
  const timer = setInterval(() => {
    peakBytes = Math.max(
      peakBytes, process.memoryUsage().rss
    );
  }, intervalMs);

  try {
    const result = await task();
    const endBytes = process.memoryUsage().rss;
    peakBytes = Math.max(peakBytes, endBytes);
    return {
      result,
      startRssMiB: startBytes / MIB,
      endRssMiB: endBytes / MIB,
      observedPeakRssMiB: peakBytes / MIB
    };
  } finally {
    clearInterval(timer);
  }
}
```

**Caveat quan trọng:** `setInterval` chỉ chạy khi event loop có cơ hội xử lý callback. Nếu task là một vòng CPU-bound đồng bộ dài, timer có thể **không chạy trong lúc peak xảy ra**. Sampling mỗi 25 ms cũng có thể bỏ lỡ peak ngắn. Do đó tên `observedPeak` là có chủ đích: không được gọi đây là **peak RSS tuyệt đối**. Với test peak memory nghiêm ngặt, cần theo dõi process từ ngoài, profiler, OS/cgroup metrics hoặc chạy task trong worker/process riêng và lấy mẫu phù hợp.

## 19. Allocation rate: cách đo đúng và những phép đo sai

Ba kiểu con số thường bị lẫn:

1. **Requested payload bytes:** theo schema, ví dụ `13N` bytes cho ba typed arrays; không tính mọi overhead.
2. **Allocated bytes thực của runtime:** tổng cấp phát quan sát được qua profiler; có thể gồm wrapper object, temporary arrays, string, closure và native allocations.
3. **Retained bytes sau GC:** dữ liệu còn giữ tại một thời điểm; không phải tổng cấp phát.

Một hệ thống có thể cấp phát `2 GiB/s` trong các object ngắn hạn nhưng chỉ có live set `200 MiB`. Một pool có thể tạo rất ít object trong một phút nhưng giữ `800 MiB` sau peak. **Cả hai đều cần một chẩn đoán khác**.

### Phương pháp đề xuất

- Dùng **allocation profiler/sampling** để biết stack/site nào tạo object.
- Gắn tốc độ cấp phát với cùng khoảng đo throughput để tính `allocated bytes/op`, nếu công cụ cung cấp số bytes thích hợp.
- Trên JVM, JMH có thể báo `gc.alloc.rate.norm` cho workload microbenchmark; xem GC/JFR/async-profiler để phân biệt site tạo object và live set.
- Trên Node.js, theo dõi V8 allocation/heap profile; dùng `process.memoryUsage()` để hiểu footprint, **không dùng nó để suy ra allocation rate**.
- Với direct/native buffers, ghi cả bytes requested, số buffer đang giữ, release và memory dùng ngoài managed heap.
- Không ép GC ở giữa mọi operation được đo nếu ứng dụng production không hoạt động theo cách đó. Ép GC có thể thay đổi workload và hành vi bộ cấp phát.

**Allocation count cũng không bằng allocated bytes.** Tạo một mảng 8 MiB là một allocation lớn; tạo 100 object nhỏ là 100 allocations. Đánh đổi giữa tần suất, kích thước, lifetime và locality quan trọng hơn việc “số lần `new` đã giảm”.

## 20. Giới hạn memory và tính cục bộ của AoS/SoA

Đối với N slot ở dạng typed arrays:

\[
\text{Input payload}\approx 4N+8N+1N=13N\text{ bytes}.
\]

Nếu output có hai cột `positionX` và `positionY` kiểu `Float64Array`:

\[
\text{Output payload}\approx16N\text{ bytes}.
\]

Nếu cần double buffering cho hai cột vị trí:

\[
\text{Position buffers}\approx32N\text{ bytes}.
\]

Chưa tính IDs, masks, adjacency, index, object wrapper, padding, copy import/export, task descriptors và tài nguyên của runtime. Với AoS, một số phần tử có thể có object/header/reference overhead; nhưng **không có một overhead cố định cho mọi V8/JVM**. Phải đo thực tế thay vì khẳng định “SoA luôn dùng đúng 13N bytes tổng cộng”.

### Working set và cache locality

Mặc dù SoA có các cột liên tục, kernel chỉ quét `values` và `active` có thể tận dụng locality tốt hơn nếu object AoS chứa rất nhiều trường không cần. Nhưng nếu mỗi request phải đọc mọi trường của một object, AoS có thể đủ tốt hoặc thuận tiện hơn. CPU cache, prefetch, memory bandwidth và branch prediction đều ảnh hưởng kết quả.

**Heap/RSS không nói được cache hit rate.** Cần profile CPU/hardware counters khi chúng thực sự giúp giải thích nút thắt, rồi đo lại thời gian end-to-end. Không tự coi “ít bytes lưu trữ hơn” là “ít bytes truyền qua memory hierarchy hơn”.

## 21. Batch size: thông lượng tăng có thể làm latency tăng

Batching có thể giảm overhead fixed cost của dispatch, I/O, validation hoặc API call. Một mô hình đơn giản:

\[
T_{\mathrm{batch}}(B)=T_{\mathrm{fixed}}+B\,T_{\mathrm{per-item}}.
\]

Thông lượng lý thuyết của đường batch khi không có nút thắt khác:

\[
\frac{B}{T_{\mathrm{fixed}}+B\,T_{\mathrm{per-item}}}.
\]

Khi B tăng, fixed cost được chia cho nhiều item. Nhưng batch lớn:

- Có thể chờ gom đủ phần tử trước khi bắt đầu xử lý.
- Tăng thời gian chờ của item đầu batch.
- Tăng peak memory và lượng dữ liệu cần copy.
- Có thể gây cache pressure hoặc garbage collection lớn hơn.
- Khi một item sai, có thể làm cả batch phải retry nếu contract chưa có xử lý từng phần.

### Các điểm đo khi thay batch size

| Đo | Vì sao quan trọng |
|---|---|
| `batches/s` | Năng lực xử lý batch |
| `records/s` | Thông lượng dữ liệu thực |
| `first-item-to-result latency` | Độ trễ của item đến sớm |
| `last-item-to-result latency` | Item đến sát thời điểm flush |
| p95/p99 **request** latency | Tác động lên trải nghiệm/SLI |
| `batch_fill_ratio` | Batch có thực sự đầy như dự kiến không |
| peak buffer memory | Chi phí giữ batch trong queue |
| failure/retry rate | Batch lớn có làm lỗi tốn kém hơn không |

Một test chỉ đo thời gian xử lý **sau khi batch đã gom đủ dữ liệu** không thể chứng minh end-to-end latency của từng record. Phải tính **từ thời điểm record đến** nếu đó là hợp đồng.

## 22. ECS và xử lý theo pha: thời gian kernel chưa phải thời gian tick

Một ECS thường có nhiều system đọc/ghi các component, có thể chạy theo pha:

```text
Tick bắt đầu
  → Query/assemble component views
  → MovementSystem
  → CollisionSystem
  → Structural changes + compaction
  → Barrier/snapshot publication
  → Tick hoàn tất
```

Nếu chỉ đo `MovementSystem` rồi kết luận “tick nhanh hơn”, có thể bỏ qua:

- thời gian tìm entity match query và tạo view;
- chi phí chuyển archetype/chunk;
- đồng bộ khi các system có read/write conflict;
- copy hoặc swap double buffer;
- update mapping entity ID↔offset;
- serialization/snapshot cho networking;
- long-tail của worker chậm nhất ở barrier.

### Metric nên báo cho ECS

| Cấp | Metric |
|---|---|
| **Per-system** | thời gian và memory traffic ước tính, số entity đã xử lý |
| **Per-phase** | tổng thời gian pha, barrier wait, scheduler overhead |
| **Per-tick** | tick/s, p50/p95/p99 tick latency, deadline misses |
| **Memory** | bytes/slot, active density, chunk occupancy, allocation, RSS |
| **Correctness** | số component/ID, snapshot version và tính xác định |

Với game/simulation, nếu mục tiêu 60 tick/s, ngân sách trung bình lý thuyết mỗi tick xấp xỉ `1000/60 ≈ 16,67 ms`. Đây **chỉ là ngân sách số học** và còn phụ thuộc thiết kế rendering/networking/scheduler. Không đủ để nói một system có thể dùng trọn 16,67 ms, hay p99 chắc chắn đạt.

**SIMD** và xử lý theo lô có thể cải thiện kernel, nhưng không tự loại bỏ conversion, synchronization và buffer ownership. Một phép đo đáng tin phải so cùng snapshot, cùng kết quả và cùng thời điểm công bố output.

## 23. Amdahl: giới hạn tăng tốc toàn hệ thống

Nếu một phần chiếm tỷ lệ `f` của tổng thời gian có thể tăng tốc `s` lần, và phần khác không đổi, hệ số tăng tốc tối đa theo mô hình Amdahl:

\[
S_{\mathrm{total}}=\frac{1}{(1-f)+f/s}.
\]

Giả sử kernel chiếm 20% request và được tăng tốc gấp 2:

\[
S_{\mathrm{total}}
=\frac{1}{0{,}8+0{,}2/2}
=\frac{1}{0{,}9}
\approx1{,}11.
\]

Tăng tốc kernel 2× ở ví dụ này chỉ tạo tăng tốc **tổng thể khoảng 1,11×** nếu những giả định của mô hình đúng. Nếu phép tối ưu còn thêm conversion, locking hoặc memory pressure, cải thiện thực tế có thể nhỏ hơn hoặc âm.

### Khi Amdahl không đủ để giải thích

Amdahl giả định work và tỷ trọng thời gian khá cố định. Trong hệ thống thật:

- Khi kernel nhanh hơn, bottleneck có thể chuyển sang I/O hoặc queue.
- Khi tăng throughput, phân bố concurrency và GC có thể thay đổi.
- Dữ liệu lớn hơn làm working set vượt cache, thay đổi chi phí mỗi item.
- Một số tối ưu giảm chi phí cấp phát nhưng tăng live set hoặc pause.

Vì thế, **dùng Amdahl để định hướng ưu tiên**, rồi đo end-to-end ở mức tải mục tiêu; không dùng nó như lời hứa một cải tiến chắc chắn đạt `S`.

## 24. Warm-up, cold start và working set

Một phép thử chạy lần đầu không nhất thiết phản ánh hiệu năng ổn định:

- **JIT warm-up:** V8/HotSpot có thể biên dịch và tối ưu các đường code thường chạy. Thời gian cold khác warm.
- **Class/module loading:** tải module, khởi tạo cấu trúc, cache hoặc kết nối ban đầu có chi phí riêng.
- **Page cache và I/O cache:** lần đầu đọc file có thể chậm hơn lần sau vì phải chạm đĩa.
- **CPU cache và TLB:** một working set nhỏ có thể nằm trong cache; working set lớn hơn gây thêm truy cập RAM.
- **GC và allocator state:** thời điểm GC hoặc kích thước vùng heap có thể khác giữa các lần đo.
- **Tối ưu đặc biệt của compiler:** code không dùng kết quả có thể bị loại bỏ; dữ liệu cố định lặp lại có thể cho hành vi khác dữ liệu thay đổi thật.

### Cold và warm là hai bài toán có thể đều quan trọng

| Kịch bản | Điểm đo phù hợp |
|---|---|
| Hàm chạy hàng triệu lần trong dịch vụ lâu sống | Warm steady-state kernel và end-to-end |
| CLI chạy một lần rồi thoát | Startup + parse + transform + exit |
| Serverless hoặc autoscaling worker | Cold start, khởi tạo tài nguyên và steady-state |
| Batch chạy theo giờ | Thời gian toàn job, import/export và memory peak |
| Game/simulation tick | Warm tick latency và long-tail khi structural change |

**Không loại warm-up khỏi phép đo khi mục tiêu thật là cold start.** Ngược lại, nếu muốn so kernel ổn định, cần warm-up công bằng và ghi rõ thời gian warm-up được loại ra. Dừng/dùng lại đúng một process cho mọi biến thể có thể khiến bản chạy sau hưởng cache/JIT khác bản chạy trước; nên thay đổi thứ tự và dùng nhiều process/fork độc lập.

### Hot cache vs cold cache

Nếu một microbenchmark lặp trên đúng một buffer `N=1024`, nó có thể đo đường cache-hot, trong khi production xử lý các buffer khác nhau có tổng working set vài GiB. Để kiểm chứng locality cần ít nhất hai tình huống:

1. **Repeated same data:** cùng buffer được quét nhiều lần, phản ánh các workload tái sử dụng dữ liệu qua nhiều tick.
2. **Changing batches:** nhiều vùng dữ liệu thay nhau được sử dụng, phản ánh stream/request độc lập.

Đừng cố “xóa cache CPU” bằng mẹo không kiểm chứng rồi khẳng định đã mô phỏng chính xác production; quan trọng là **định nghĩa truy cập và làm cho workload đại diện**.

## 25. Kiểm soát biến nhiễu trước khi đo

Một phép so có ý nghĩa cần ghi lại điều kiện:

| Trục | Những gì nên cố định hoặc ghi lại |
|---|---|
| Runtime | Phiên bản Node/JDK, V8/JIT, GC, flags |
| Hardware | CPU, số core/thread, RAM, NUMA nếu liên quan |
| Môi trường | OS, container limits, power mode, mức tải nền |
| Workload | N, density, distribution, schema, payload, batch size |
| Phạm vi đo | Kernel-only hay end-to-end; có validation/import/export không |
| Concurrency | Worker count, scheduling, in-flight, arrival model |
| Warm-up | Số lượt, thời gian, trạng thái dữ liệu/cache |
| Sampling | Cỡ mẫu, cửa sổ đo, histogram/percentile algorithm |
| Correctness | Golden/reference tests, lỗi/timeout và kết quả checksum |
| Memory | Heap, RSS, external/direct, peak, phương pháp lấy mẫu |

**Không đổi ba thứ cùng lúc** — ví dụ chuyển sang SoA, tăng concurrency từ 1 lên 8 và thay batch size từ 100 thành 10.000 — rồi kết luận phần cải thiện do SoA. Hãy dùng thí nghiệm kiểm soát từng biến, sau đó thử tương tác giữa các biến khi cần.

### So sánh A/B có đảo thứ tự

Một cách giảm thiên lệch thời gian:

```text
Run 1: Baseline A → Candidate B
Run 2: Candidate B → Baseline A
Run 3: Baseline A → Candidate B
Run 4: Candidate B → Baseline A

Mỗi run có setup, warm-up và input tương đương.
So cặp hoặc phân bố qua nhiều lần, không chỉ chốt
“B thắng lần đầu”.
```

Với microbenchmark JVM, JMH có cơ chế warm-up/measurement/forks; với Node/V8, một benchmark framework phù hợp hoặc harness có nhiều process/fork cũng giúp tránh phụ thuộc một đường JIT. Nhưng **benchmark framework không thể cứu một workload sai mục tiêu**.

## 26. Độ biến thiên, cỡ mẫu và ngưỡng quyết định

Không nên chốt tối ưu chỉ vì hai con số lần đầu khác nhau 2%. Mức chênh lệch có thể nhỏ hơn độ biến thiên tự nhiên do OS scheduler, CPU frequency, GC, JIT hoặc noise của load generator.

Một cách báo cáo có trách nhiệm:

- Chạy nhiều **lần thử độc lập** (có thể nhiều process/fork).
- Lưu kết quả thô hoặc histogram theo từng lần cùng thông tin môi trường.
- Tính median/mean throughput giữa các run, kèm khoảng biến thiên.
- So tail latency khi **offered rate và thành phần lỗi tương đương**, không chỉ so latency của một tập success chọn lọc.
- Dùng khoảng tin cậy hoặc phân tích thống kê nếu quyết định ảnh hưởng lớn; hiểu rằng mẫu có tương quan theo thời gian, không nhất thiết độc lập.
- Đặt **ngưỡng cải thiện có ý nghĩa** trước khi chạy benchmark, ví dụ cần giảm ít nhất 10% end-to-end latency với không quá 5% tăng peak memory. Các con số này chỉ là **mẫu thiết kế quyết định**, không phải SLO mặc định.

### Ví dụ kết quả giả định và cách đọc

| Phương án | p99 end-to-end giả định | Throughput giả định | Peak RSS giả định |
|---|---:|---:|---:|
| A — baseline | 180 ms | 6.000 records/s | 400 MiB |
| B — SoA kernel | 170 ms | 6.800 records/s | 650 MiB |
| C — reuse một buffer theo scope | 165 ms | 6.700 records/s | 430 MiB |

Nếu ngân sách RSS là 512 MiB, **B không đạt điều kiện triển khai dù throughput cao hơn**. Nếu C cải thiện p99 và nằm trong ngân sách, C là ứng viên cần kiểm thử sâu hơn. Bảng chỉ minh họa cách quyết định đa tiêu chí, **không phải kết quả đo trên máy nào**.

**Độ tin cậy còn phụ thuộc phân bố:** p99 là một ước lượng tail. Một khác biệt 10 ms ở p99 với 200 request và một khác biệt 10 ms ở p99 với hàng triệu request có ý nghĩa thống kê khác nhau. Cần xem số mẫu, tính ổn định, lỗi/timeout và thước đo quan sát.

## 27. CPU time, wall time và thời gian chờ tài nguyên

Một operation có thể có `wall time=200 ms` nhưng chỉ dùng 3 ms CPU, vì phần lớn thời gian đang đợi I/O, queue hoặc scheduler. Ngược lại, một kernel CPU-bound 20 ms wall trên một core có thể gần 20 ms CPU, tùy runtime và cách đo.

| Thời gian | Ý nghĩa | Khi dùng |
|---|---|---|
| **Wall-clock elapsed** | Từ lúc bắt đầu đến lúc kết thúc, gồm cả chờ | Latency người dùng, thời gian batch |
| **CPU user time** | Thời gian CPU chạy mã user | Xác định chi phí tính toán |
| **CPU system time** | Thời gian CPU làm việc trong kernel OS | Syscall/I/O overhead |
| **Queue wait** | Chưa được worker nhận | Scheduling, backpressure |
| **Blocked/waiting** | Đợi lock, disk, network, barrier | Giải thích khi CPU thấp nhưng latency cao |

Node.js có `process.cpuUsage()` để đọc user/system CPU time tích lũy của process. Số này **không thay thế latency của từng request** và có thể bao gồm nhiều hoạt động khác trong cùng process. Nếu process nhiều thread, tổng CPU time trong khoảng có thể lớn hơn wall time nhân một core.

Ví dụ đọc hai mốc CPU:

```ts
const cpuBefore = process.cpuUsage();
const wallBefore = performance.now();

// Công việc minh họa, không phải phép test CPU chính xác.
const dataForCpu = makeRows(50_000, 0.5);
const outputForCpu = sumRows(dataForCpu);

const cpuDelta = process.cpuUsage(cpuBefore);
const wallDeltaMs = performance.now() - wallBefore;
console.log({
  wallDeltaMs,
  cpuUserMs: cpuDelta.user / 1_000,
  cpuSystemMs: cpuDelta.system / 1_000,
  count: outputForCpu.count
});
```

Ở đây thời gian bao gồm **cấp phát fixture và xử lý**, không phải riêng `sumRows`. Số CPU time là **toàn process trong khoảng**, nên có thể chứa công việc phụ của runtime. Khi cần quy trách nhiệm từng hàm, hãy dùng profiler lấy mẫu hoặc trace ở phạm vi phù hợp.

## 28. GC, leak, fragmentation và pool: diễn giải memory theo thời gian

Một mẫu memory duy nhất ít khi đủ để giải thích hành vi. Nên quan sát ít nhất ba giai đoạn:

```text
1. Baseline khi rảnh  → memory nền
2. Tải tăng/peak      → live data + transient + runtime overhead
3. Tải giảm/idle      → memory sau tải đỉnh

Lặp lại chu kỳ 2→3 nhiều lần để quan sát xu hướng.
```

### Tín hiệu cần phân biệt

**Allocation churn:** heap/RSS có thể lên xuống theo GC, nhưng live set sau các lần GC ổn định; allocation rate có thể rất cao. Một pool không chắc giải quyết tốt hơn GC.

**Retention có chủ đích:** cache/object pool giữ dữ liệu sau peak, làm heap live set hoặc external memory không giảm theo nhu cầu. Có thể là thiết kế đúng, nhưng phải có ngân sách và chính sách thu nhỏ.

**Leak logic:** một cấu trúc liên tục giữ tham chiếu không cần thiết; live set sau những lần GC phù hợp tăng qua nhiều chu kỳ tải. Cần heap snapshot/dominator tree, không chỉ nhìn RSS.

**Fragmentation/reserved memory:** runtime/allocator có thể giữ các trang đã cấp dù object không còn dùng. RSS không giảm về mốc đầu **không tự chứng minh** còn reference leak.

**Direct/off-heap pressure:** `ByteBuffer.allocateDirect`, buffer native, typed array backing, mmap hoặc thư viện native có vòng đời khác managed heap. Java heap ổn không loại trừ process vượt memory limit.

### Cần đo điều gì theo thời gian?

| Metric | Cách diễn giải gợi ý |
|---|---|
| Heap used sau GC | Xu hướng live set có tăng không |
| Heap committed | Runtime có giữ thêm vùng heap không |
| RSS và peak RSS | Áp lực lên giới hạn process/container |
| External/direct/arrayBuffers | Nơi memory ngoài heap hoặc backing buffer |
| Allocation bytes/s | Mức churn, kể cả khi retained ổn |
| GC count/pause | Hậu quả latency của GC ở tải hiện tại |
| Idle pool bytes/in-use bytes | Retention do pool hay đang phục vụ công việc |
| Backlog/in-flight | Memory có tăng vì hàng đợi tích tụ không |

**Không gọi `global.gc()` một cách tùy ý trong benchmark.** Trên Node.js, việc expose và gọi GC cần flag/điều kiện runtime, và ép GC làm thay đổi đặc tính đo. Nó có thể là **một thí nghiệm chẩn đoán riêng** trong môi trường kiểm soát, không phải phép thay thế allocation profiler.

## 29. Theo dõi long-tail và memory pressure trong pipeline bất đồng bộ

Một pipeline có các giai đoạn:

```mermaid
flowchart LR
    A["Nguồn sự kiện"] --> B["Queue có hạn mức"]
    B --> C["Parse/validate"]
    C --> D["Batch builder"]
    D --> E["Compute SoA/ECS kernel"]
    E --> F["Serialize/I/O"]
    F --> G["ACK / công bố output"]
```

Nếu giai đoạn compute xử lý nhanh hơn, queue ở trước nó có thể ngắn hơn. Nhưng nếu serialization/I/O mới trở thành nút thắt, buffer đầu ra tích tụ và **peak memory tăng**. Do đó monitor phải nhìn **từng queue, số bytes đang chờ và thời điểm giải phóng buffer**, không chỉ throughput kernel.

### Giới hạn queue theo byte, không chỉ số job

Một queue chứa 1.000 job × 1 KiB khác rất nhiều 1.000 job × 10 MiB. Dùng:

\[
\text{queuedBytes}=\sum_{\text{job trong queue}}\text{retainedPayloadBytes(job)}
\]

và đặt budget tương ứng với hệ thống. Nếu job giữ một view tới backing buffer lớn, retained memory có thể lớn hơn payload logic của view; cần theo dõi **backing allocation/lifetime**, không chỉ `view.byteLength`.

### Đo khi có backpressure

Khi queue đầy, một hệ thống có thể:

- chờ trước khi chấp nhận thêm;
- từ chối hoặc trả 429/busy;
- drop theo policy;
- coalesce/dedupe theo key;
- ghi tạm ra đĩa;
- yêu cầu upstream giảm tốc.

Để đánh giá hiệu năng, phải ghi **offered rate, accepted rate, completed success rate, rejected/dropped count, queue wait, end-to-end latency và memory**. Một thuật toán “giữ queue luôn ngắn” bằng cách âm thầm drop request có thể cho latency đẹp nhưng không đáp ứng hợp đồng nghiệp vụ.

## 30. Những bẫy benchmark thường gặp

**“Một vòng lặp nhanh hơn nghĩa là API nhanh hơn.”** Không. End-to-end còn import/export, queue, I/O, validation và GC.

**“Throughput đã tăng nên mọi user đều nhanh hơn.”** Không. Queue wait và p99 có thể tăng ở mức tải bão hòa.

**“p99 của queue cộng p99 của service bằng p99 tổng.”** Không. Percentile không cộng tuyến tính.

**“p99 là request chậm nhất.”** Không. Tùy số mẫu và quy ước percentile, max có thể khác p99 rất nhiều.

**“Lấy trung bình p99 theo phút là p99 theo giờ.”** Không. Phải tổng hợp histogram/mẫu theo đúng phương pháp.

**“Tải closed-loop luôn đại diện arrival rate thật.”** Không. Chọn mô hình tải theo hành vi thực; coi chừng coordinated omission.

**“16 Promise tạo 16 luồng CPU tính toán.”** Không. Một event loop không tự parallelize kernel CPU-bound; cần worker threads/process hoặc runtime hỗ trợ song song.

**“Bộ nhớ trước trừ bộ nhớ sau bằng số bytes đã cấp.”** Không. Allocation và retained memory khác nhau; GC và allocator có thể xen vào.

**“RSS cao đồng nghĩa Java/JS heap leak.”** Không. External/direct/native, fragmentation, mmap và reserved memory có thể ảnh hưởng.

**“Ít allocation nghĩa là ít memory.”** Không. Pool/caches có thể giảm churn nhưng tăng live set hoặc peak RSS.

**“Direct buffer chắc chắn nhanh hơn heap buffer.”** Không. Tùy I/O, lifetime, allocation, copy và workload.

**“SoA luôn tốt hơn AoS.”** Không. Mẫu truy cập, chi phí chuyển đổi, cache và maintenance quyết định.

**“SIMD tự động xuất hiện vì dữ liệu liên tục.”** Không. Compiler/ISA, data type, alignment, stride và dependency ảnh hưởng khả năng vector hóa.

**“JIT đã warm thì cold start không quan trọng.”** Không nếu dịch vụ thường được khởi động lại hoặc scale out.

**“Một lần benchmark với kết quả đẹp là đủ.”** Không. Cần lặp có kiểm soát và ghi biến thiên.

**“Benchmark không dùng output vẫn đo đúng chi phí xử lý.”** Có thể compiler loại bỏ công việc không quan sát được; phải dùng kết quả và kiểm tra semantics.

**“Đo allocation chỉ cần chụp heap trước và sau.”** Không. Dùng allocation profiler hoặc công cụ runtime phù hợp.

**“Ngưỡng memory có thể bỏ qua nếu latency giảm.”** Không. Một tối ưu vượt giới hạn container có thể gây OOM kill.

**“Chỉ đo success latency là đủ.”** Không. Lỗi, timeout và rejected requests có thể làm thống kê lệch mạnh.

**“Tối ưu hiệu năng có thể bỏ validation để nhanh.”** Không công bằng nếu hợp đồng an toàn thay đổi; cần đo cùng chức năng hoặc ghi rõ thay đổi thiết kế được chấp nhận.

## 31. Bài tập và tình huống áp dụng

### Tình huống A — Batch/s đánh lừa thông lượng

Hệ A báo 200 batch/s, mỗi batch 250 records. Hệ B báo 100 batch/s, mỗi batch 1.000 records. Hệ nào xử lý nhiều records hơn?

> **Gợi ý:** A = 50.000 records/s, B = 100.000 records/s. Nhưng phải đo thêm thời gian chờ gom batch, độ trễ từng record, memory và error rate mới đánh giá đầy đủ.

### Tình huống B — Kernel nhanh nhưng request chậm

SoA giảm thời gian kernel từ 8 xuống 4 ms, nhưng import/export tốn 7 ms mỗi request. AoS không có import/export. Có nên dùng SoA?

> **Gợi ý:** Với một lần xử lý, AoS 8 ms so với SoA 11 ms theo mô hình đơn giản; SoA chậm hơn. Nếu dữ liệu được dùng nhiều tick, đo điểm hòa vốn và end-to-end.

### Tình huống C — p99 đẹp nhưng timeout tăng

Sau tối ưu, p99 của **thành công** giảm từ 190 xuống 120 ms; tuy nhiên timeout tăng từ 0,1% lên 4%. Kết luận “nhanh hơn” có đúng không?

> **Gợi ý:** Chưa thể. Latency thành công đang loại các request lỗi/chậm; phải xét success rate, timeout latency, offered rate, rejected work và SLO tổng thể.

### Tình huống D — Heap delta âm

Một test tạo nhiều buffer. `heapUsed` sau test thấp hơn trước test 10 MiB vì GC vừa chạy. Có thể kết luận thuật toán “giải phóng 10 MiB” và không cấp phát gì?

> **Gợi ý:** Không. Heap delta phản ánh retained/GC/allocator tại hai thời điểm, không phải allocation bytes. Dùng allocation profiler, quan sát heap/external/RSS và memory qua thời gian.

### Tình huống E — Pool giữ memory sau peak

Tải đỉnh cần 200 buffer × 4 MiB, sau đó idle pool giữ toàn bộ. Allocation rate lúc rảnh thấp, nhưng RSS không giảm. Vấn đề gì?

> **Gợi ý:** Pool giữ khoảng 800 MiB payload, chưa tính overhead. Cần idle budget/shrink và đo live set/retained bytes; GC không thu hồi buffer còn reachable.

### Tình huống F — Tổng hợp p99 sai

Hai cửa sổ 1 phút có 100 và 10.000 request. Người đo lấy trung bình cộng p99 của hai phút làm p99 toàn bộ. Vì sao sai?

> **Gợi ý:** Khác trọng số và percentile là phi tuyến. Cần gộp histogram/mẫu theo quy ước phù hợp rồi tính percentile cho tập hợp.

### Tình huống G — Coordinated omission

Load generator gửi một request, chờ response rồi mới gửi request tiếp theo. Trong lúc server đứng 2 giây, không có request mới được tạo. Nếu traffic production vẫn đến đều, phép đo có thể sai ra sao?

> **Gợi ý:** Nó có thể bỏ qua thời gian chờ mà các request thực đã gặp. Dùng arrival schedule độc lập khi mô hình tải là open-loop; ghi thời điểm dự kiến, gửi thực tế, queue và timeout.

### Tình huống H — Tăng concurrency làm queue dài

Throughput không tăng sau 8 worker nhưng p99 tăng mạnh ở 32 worker. Nguyên nhân nào cần kiểm tra?

> **Gợi ý:** CPU/memory bandwidth/lock/GC/DB đã bão hòa, queueing và contention tăng. Thử đo utilization, queue wait, saturation curve và giới hạn concurrency phù hợp.

### Tình huống I — Cùng N nhưng mật độ active khác

Hai benchmark SoA cùng N=1 triệu: một bộ active 1%, một bộ 99%. Kết quả khác nhiều. Vì sao?

> **Gợi ý:** Số lần đọc/ghi field, branch prediction, compaction K và lượng output khác. Ghi cả N, K/N, phân bố mask và chi phí conversion.

### Tình huống J — “Peak RSS” từ timer không thấy spike

Một tác vụ CPU-bound đồng bộ chiếm RAM rất lớn trong 100 ms rồi giải phóng; `setInterval(25)` trên cùng event loop không báo peak. Vì sao?

> **Gợi ý:** Event loop không chạy timer callback trong khi tác vụ đồng bộ đang chặn. Dùng process/worker quan sát ngoài, công cụ OS hoặc profiler thích hợp; gọi số đo theo interval là *observed peak*.

### Tình huống K — ECS movement nhanh nhưng tick không đổi

MovementSystem nhanh hơn 2× nhưng tick/s không thay đổi. Nên làm gì?

> **Gợi ý:** Đo scheduler, các system khác, query assembly, barrier, compaction và snapshot. Dùng Amdahl để kiểm tra phần trăm thời gian movement; tránh tối ưu phần không còn chi phối.

### Tình huống L — Kết quả đo thiếu correctness

Phiên bản SIMD bỏ qua các phần tử cuối khi N không chia hết vector width, nhờ đó benchmark nhanh hơn 12%. Phải xử lý thế nào?

> **Gợi ý:** Đây là bug, không phải tối ưu. Test N=0,1, width-1, width, width+1; kết quả phải tương đương reference rồi mới benchmark cùng workload.

### Tình huống M — Allocation giảm nhưng p99 tăng

Một object pool giảm allocations/s nhưng giữ nhiều buffer và dùng lock chung cho 16 worker. p99 tăng. Nên đo gì để chẩn đoán?

> **Gợi ý:** Contention/lock wait, reset cost, idle/in-use memory, GC live set, RSS và throughput; so với cấp mới hoặc reuse theo owner mà không cần pool toàn cục.

### Tình huống N — Công cụ đo làm thay đổi chương trình

Profiling allocation rất chi tiết khiến service chậm hơn rõ rệt; kết quả throughput khác khi profiler tắt. Có thể công bố số đo nào?

> **Gợi ý:** Ghi overhead/cấu hình profiler. Dùng profile để tìm nguồn allocation, đo hiệu năng cuối trên môi trường instrumentation nhẹ và lặp lại; không trộn các mức overhead như cùng điều kiện.

## 32. Quy trình thí nghiệm end-to-end có thể lặp lại

Một quy trình đề xuất cho bài toán DOP/DOD:

1. **Đóng băng semantics:** input schema, valid/invalid cases, output, units và các bất biến.
2. **Chọn mục tiêu:** ví dụ throughput ổn định, p99 tại offered load, bytes allocated/op, peak RSS.
3. **Chuẩn bị workload:** N, active density, pattern, kích thước batch, concurrency và dữ liệu thật được ẩn danh phù hợp.
4. **Chạy correctness suite** cho AoS và SoA, kể cả empty/singleton/sparse/large và output tail.
5. **Thu baseline end-to-end** ở mức tải hiện tại, cùng p95/p99, error và memory.
6. **Profile bottleneck:** CPU, allocation sites, queue wait, GC, I/O.
7. **Đo riêng kernel** để hiểu lý do một biểu diễn có thể tốt hơn.
8. **Đo conversion và integration**, không bỏ các chi phí “lạnh” nhưng xuất hiện ở mỗi request.
9. **Chạy warm-up và nhiều lượt độc lập** trên môi trường ghi rõ phiên bản/runtime.
10. **Thử các mức offered rate** để tìm saturation và knee của latency.
11. **Thử các kích thước batch/worker count** dưới ngân sách memory.
12. **Đo allocation bằng profiler**, không suy từ heap delta.
13. **Theo dõi peak RSS và live set** qua tải đỉnh và giai đoạn idle.
14. **Đo error/timeout/rejected requests** cùng latency, không chỉ thống kê success.
15. **So cùng miền chức năng và phạm vi đo**, gồm validation, snapshot, barrier và I/O nếu có.
16. **Tổng hợp nhiều run** với metric có định nghĩa, tránh lấy trung bình các p99.
17. **Ra quyết định đa tiêu chí:** cải thiện có ý nghĩa, không phá SLO/giới hạn RAM và chi phí bảo trì hợp lý.
18. **Ghi kết quả và thiết lập regression** để phát hiện suy giảm ở lần thay code/runtime kế tiếp.

### Mẫu báo cáo benchmark nên lưu

```text
Experiment ID: perf-soa-scan-v3
Hypothesis: SoA giảm p99 của tick khi active density=25%.
Runtime: <Node/JDK version>, <GC flags>
Hardware: <CPU>, <RAM>, <OS/container limit>
Input: N=100000, K/N=25%, pattern=deterministic-distributed
Work unit: one complete tick (validation/import/kernel/export)
Load: 8 concurrent workers, offered schedule=<được mô tả>
Warm-up: <số lượt/thời gian>
Measurement: <số run, số mẫu, phương pháp percentile>
Correctness: PASS, golden/reference checksum=<id>

Baseline:
  success throughput <...> records/s
  p50/p95/p99 end-to-end <...> ms
  allocation <...> bytes/op
  peak RSS <...> MiB
  error/timeout <...> %
Candidate:
  cùng các metric, cùng điều kiện

Decision:
  <ACCEPT / REJECT / INVESTIGATE>
Evidence:
  profiler/run ID, histograms, environment, source revision
```

**Không tự điền “số đẹp” vào những chỗ trống trên báo cáo.** Trong tổ chức có CI benchmarking, lưu provenance của kết quả (code commit, binary, dataset version, runtime và hạ tầng) giúp phân biệt regression do code với thay đổi môi trường.

## 33. Checklist đo thông lượng, độ trễ, cấp phát và bộ nhớ

1. **Có giả thuyết cụ thể**, không tối ưu chỉ vì “sẽ nhanh”.
2. **Có baseline đúng chức năng** và reference test trước khi đo.
3. **Định nghĩa work unit:** request, record, batch, entity hay tick.
4. **Định nghĩa success/error/retry** trong tử số throughput.
5. **Dùng wall-clock khoảng đo chính xác** cho completed units/s.
6. **Đo latency từ đúng ranh giới**: enqueue, service, response hay công bố snapshot.
7. **Báo cả p50/p95/p99, mean, count, max** khi phù hợp.
8. **Không cộng percentile của từng pha** để tạo percentile tổng.
9. **Không lấy trung bình p99 từ nhiều cửa sổ** khi thiếu histogram/mẫu đúng.
10. **Chọn mô hình tải phù hợp**: open-loop, closed-loop, burst, steady, soak.
11. **Kiểm tra coordinated omission**, scheduling và load generator saturation.
12. **Ghi offered/accepted/success/error rates** khi có backpressure.
13. **Đo queue length/wait và concurrency** cùng throughput.
14. **So workload tương đương:** N, K/N, phân bố, batch size, schema.
15. **Tách kernel-only và end-to-end**, công bố cả import/export.
16. **Tính đúng đắn và validation phải tương đương** giữa các biến thể.
17. **Phân biệt bytes allocated với heap delta/retained bytes.**
18. **Dùng allocation profiler** để xác định site và bytes/op.
19. **Đo heap, RSS, external/direct và peak** theo runtime.
20. **Không cộng chồng các metric memory** nếu chúng có quan hệ bao hàm.
21. **Theo dõi live set và GC** qua nhiều chu kỳ tải/idle.
22. **Kiểm tra pool/cache/ThreadLocal** có giữ memory sau peak không.
23. **Ghi rõ sampling peak và hạn chế của timer/event loop.**
24. **Không ép GC trong hot benchmark** khi production không có điều kiện đó.
25. **Kiểm soát warm-up, JIT, cold start và cache state.**
26. **Dùng nhiều run/fork và đảo thứ tự A/B** để giảm thiên lệch.
27. **Báo biến thiên/cỡ mẫu**, đặc biệt với p99/p99.9.
28. **Không suy SIMD/cache locality từ tên layout**; kiểm chứng bằng profile.
29. **Đo barrier/queue/structural changes trong ECS**, không chỉ hot system.
30. **Đặt ngân sách RAM, CPU, timeout và backpressure** trước stress test.
31. **Ghi phiên bản code/runtime/hardware/dataset** để tái lập.
32. **Ra quyết định theo nhiều tiêu chí**, kể cả độ dễ bảo trì và rủi ro.
33. **Thiết lập regression tests và monitoring** sau khi triển khai.

## Kết luận

**Đo thông lượng, độ trễ, cấp phát và mức sử dụng bộ nhớ** là cách kết nối các lựa chọn biểu diễn dữ liệu với hiệu quả thật của hệ thống. Thông lượng cho biết lượng công việc hoàn thành mỗi đơn vị thời gian; độ trễ phải có ranh giới đo và phân bố p50/p95/p99 rõ ràng; allocation rate mô tả số byte mới được tạo, trong khi heap live set/RSS/direct memory mô tả những dạng footprint khác nhau. **Không chỉ số nào trong bốn nhóm có thể thay thế ba nhóm còn lại.**

Với DOP, hãy giữ hợp đồng dữ liệu, tính đúng đắn và phạm vi đo tường minh. Với DOD, hãy thử AoS/SoA, batching, ECS, tính cục bộ và SIMD ở **nút thắt đã được đo**, rồi tính cả chi phí chuyển đổi, queue, đồng bộ và vòng đời buffer. So sánh kernel-only giúp hiểu nguyên nhân, nhưng **end-to-end throughput, tail latency, allocation và memory budget mới cho biết tối ưu có ích trong sản phẩm hay không**. Một quyết định tốt là quyết định có thể tái lập, có bằng chứng về lợi ích và không đánh đổi tính đúng đắn hoặc độ ổn định lấy một con số benchmark đẹp.
