# Đánh giá độ biến động, độ tin cậy và khả năng tái lập

Một nhóm phát triển engine xử lý tiến độ học tập thử chuyển dữ liệu từ danh sách object sang các mảng primitive theo **Structure of Arrays (SoA)**. Lần chạy đầu, phiên bản SoA “nhanh hơn 28%”. Lần thứ hai, nó chỉ nhanh hơn 5%. Khi chạy trên CI, nó thậm chí chậm hơn. Vậy tối ưu có thực sự hiệu quả? Kết quả nào nên được tin, và làm thế nào để người khác tái hiện thí nghiệm?

Câu trả lời không nằm ở một con số `System.nanoTime()` duy nhất. Mọi phép đo hiệu năng đều chịu ảnh hưởng của **biến động** (*variability*): lịch CPU, JIT compiler, garbage collector, bộ nhớ đệm, vị trí cấp phát, nhiệt độ máy, workload, network, I/O, cách thu thập mẫu và chính thứ tự chạy benchmark. Một kết luận có giá trị phải trình bày **điều kiện thí nghiệm, hiệu ứng quan sát được và mức bất định**, thay vì chọn một lần chạy có kết quả đẹp nhất.

Trong module **DATA_ORIENTED_PROGRAMMING**, hiệu năng liên quan đến biểu diễn dữ liệu rõ ràng, giảm mutation, locality, bố trí bộ nhớ, ECS, xử lý theo lô và SIMD. Nhưng **thiết kế có vẻ phù hợp phần cứng không tự bảo đảm nhanh hơn**. Chúng ta cần kiểm thử cùng một hợp đồng dữ liệu, giữ tính đúng đắn, kiểm soát yếu tố gây nhiễu và đo cả kernel lẫn pipeline thực tế.

Bài thuộc chương **Đo hiệu năng**, tập trung vào ba yêu cầu:

1. **Độ biến động:** Kết quả thay đổi bao nhiêu, vì đâu?
2. **Độ tin cậy:** Bằng chứng có đủ để ủng hộ một kết luận với mức sai số và rủi ro đã nêu?
3. **Khả năng tái lập:** Người khác có thể chạy lại với dữ liệu, mã, cấu hình và phương pháp được ghi rõ để kiểm chứng kết luận?

Một bài đo tốt **có thể kết luận chưa đủ bằng chứng**. Đó là kết quả kỹ thuật có ích, không phải thất bại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa metric với **đơn vị, phạm vi, chiều tốt/xấu và hợp đồng correctness** rõ ràng.
2. Phân biệt biến động trong một lượt đo, giữa các lượt đo, giữa process/fork, giữa máy và giữa môi trường.
3. Nhận diện những nguồn gây nhiễu: JIT/warmup, GC, scheduler, thermal throttling, CPU frequency, NUMA, cache, I/O và nhiễu tải.
4. Giải thích tại sao **một triệu phép tính trong một vòng lặp chưa chắc là một triệu mẫu độc lập**.
5. Tính và diễn giải trung bình, trung vị, độ lệch chuẩn mẫu, IQR, percentile và hệ số biến thiên khi phù hợp.
6. Dùng **cặp đo baseline–candidate**, đổi thứ tự A/B và tính speedup trên **log-ratio**.
7. Phân biệt confidence interval, effect size, statistical significance và tác động có ý nghĩa về mặt vận hành.
8. Hiểu các giới hạn của P95/P99, coordinated omission, tail latency và tải đại diện.
9. Thiết kế warmup, measurement, fork, sample size, seed và benchmark manifest để tăng khả năng tái lập.
10. Viết chương trình Java 17 đo một kernel AoS và SoA theo cặp, kiểm tra kết quả và in kết quả thống kê minh bạch.
11. Biết khi nào phải dùng JMH, profiler, JFR và end-to-end load test thay cho một harness tự viết.
12. Đánh giá hiệu quả theo throughput, latency, allocation/GC, memory bandwidth, tail latency và correctness thay vì chỉ một con số nhanh/chậm.
13. Kiểm tra các thay đổi về batch size, concurrency, ECS layout và SIMD mà không nhầm khác biệt ngữ nghĩa thành cải thiện hiệu năng.
14. Trình bày một **báo cáo benchmark có thể kiểm toán và tái chạy**.

## 2. Bắt đầu bằng câu hỏi hiệu năng có thể kiểm chứng

Câu hỏi mơ hồ:

> “SoA có nhanh hơn AoS không?”

Câu hỏi rõ hơn:

> “Với 80.000 entity được khởi tạo từ cùng seed, kernel chỉ đọc `x` và `vx`, trên JDK 17 và một CPU cụ thể, khi dữ liệu đã nằm sẵn trong RAM và không tính thời gian chuyển layout, độ trễ mỗi lượt quét của SoA có thấp hơn AoS ít nhất 10% hay không?”

Câu hỏi thứ hai định nghĩa:

- **Workload:** 80.000 entity, truy cập hai trường.
- **Baseline:** AoS object layout.
- **Candidate:** SoA primitive arrays.
- **Phạm vi đo:** chỉ kernel quét, không gồm conversion.
- **Metric:** thời gian mỗi lượt quét.
- **Điều kiện chạy:** JDK/hardware cụ thể.
- **Ngưỡng quan trọng:** ít nhất 10%, không chỉ khác 0.
- **Correctness:** hai kernel tạo cùng kết quả theo hợp đồng.

Nếu câu hỏi thực tế là *“Toàn service có đáp ứng SLA tốt hơn sau khi đổi layout?”*, thì kernel microbenchmark chỉ là **một bằng chứng thành phần**; cần đo cả conversion, I/O, queue, GC, retry và hiệu năng dưới tải.

### 2.1. Giả thuyết và tiêu chí chấp nhận

Ví dụ:

```text
H0 (phục vụ quyết định):
  Chưa có bằng chứng đủ mạnh rằng SoA
  giảm ít nhất 10% latency của kernel.

Mục tiêu kỹ thuật:
  SoA cải thiện latency >= 10%
  với correctness giữ nguyên.

Điều kiện an toàn:
  Không tăng peak memory vượt ngân sách;
  không làm P99 service xấu hơn;
  không thay ngữ nghĩa output.
```

Ngưỡng 10% ở đây là **giả định học tập**, cần thay bằng ngưỡng có cơ sở từ SLA, công sức bảo trì và rủi ro triển khai.

Không nên coi một kết quả `p < 0.05` là đủ để triển khai nếu hiệu quả chỉ 0,1% và không giải quyết bottleneck thật.

## 3. Định nghĩa đúng metric, đơn vị và mẫu

| Metric | Đơn vị | Chiều tốt hơn | Chú ý |
| --- | --- | --- | --- |
| Thời gian một operation | ns/op, µs/op, ms/op | Thấp hơn | Phải định nghĩa operation |
| Throughput | ops/s, records/s, bytes/s | Cao hơn | Phụ thuộc mix/tải |
| P50/P95/P99 latency | ms/request | Thấp hơn | Phụ thuộc cách lấy request |
| Allocation rate | bytes/op, MiB/s | Thường thấp hơn | Heap khác native memory |
| GC pause / allocation pressure | ms, count, bytes/s | Tùy mục tiêu | Phải xét tail latency |
| Peak live memory | MiB/GiB | Thấp hơn dưới cùng workload | Định nghĩa heap/RSS/native |
| CPU utilization | % cores / CPU-seconds | Không đơn giản | CPU thấp có thể do đang nghẽn I/O |
| Memory bandwidth | GiB/s | Tùy kernel và budget | Cao có thể là làm việc thừa |
| Cache misses | events/op hoặc tỷ lệ | Thường thấp hơn | Cần chuẩn hóa và diễn giải |
| Energy per operation | J/op | Thường thấp hơn | Thiết bị đo và môi trường quan trọng |

**Thông số phải có mẫu số hợp lý.** Một lần “quét 80.000 entity” là một operation cấp kernel; một request API có thể chứa nhiều lần quét, serialize và database call. Không được so `ns/entity` của kernel với `ms/request` rồi suy ra speedup end-to-end.

### 3.1. Latency và throughput không tự quy đổi

Mô hình lý tưởng một worker xử lý tuần tự các operation giống nhau:

\[
\mathrm{throughput} \approx \frac{1}{\mathrm{time/op}}
\]

Nhưng với nhiều worker, batching, pipelining, queue, I/O hoặc workload khác nhau, throughput và latency có thể chuyển động không cùng chiều.

Ví dụ batch lớn giảm syscalls và tăng records/s nhưng làm item đầu chờ lâu hơn; P99 latency có thể xấu đi dù throughput tăng.

### 3.2. Đơn vị và tên operation

Một benchmark báo:

```text
A: 10 ns/op
B: 8 ns/op
```

chưa đủ nếu A tính một record còn B tính 100 records. Phải ghi:

```text
op = một lần xử lý đủ N record
N = 80.000
input = cùng một dataset logic
outputs = cùng ngữ nghĩa và kiểm tra correctness
```

**Báo cáo càng chính xác về mẫu số, càng ít nguy cơ so táo với cam.**

## 4. Độ biến động đến từ nhiều tầng

### 4.1. Biến động trong một quá trình chạy

- CPU scheduler chuyển thread sang core khác.
- GC pause xen giữa các sample.
- Cache và TLB thay đổi trạng thái.
- JIT compilation, deoptimization hoặc uncommon traps.
- CPU frequency thay đổi do nhiệt độ và giới hạn điện năng.
- Background processes chia sẻ CPU/memory bandwidth.

### 4.2. Biến động giữa các lần khởi động JVM

- Mã được JIT optimize ở thời điểm và trạng thái khác.
- Memory allocation, heap layout và object placement khác.
- Class loading và static initialization xảy ra khác.
- Address-space layout và NUMA placement có thể khác.
- GC cycles và warmup history khác.

### 4.3. Biến động giữa các môi trường

- CPU architecture, số core, cache hierarchy, SMT.
- JDK vendor/build/version và JVM flags.
- OS, kernel, scheduler và container resource limits.
- BIOS/power policy hoặc turbo boost.
- Memory bandwidth, NUMA, storage/network.
- Cloud instance noisy neighbors.
- Dataset size, skew và tần suất hot keys.

### 4.4. Biến động thật của workload

Không phải mọi biến động đều là “nhiễu phải loại bỏ”. Nếu production có:

```text
80% request nhỏ
15% request vừa
5% request rất lớn
```

thì hiệu năng của request rất lớn và P99 là **một phần hiện thực cần đo**, không phải outlier nên xóa để biểu đồ đẹp hơn.

Phải phân biệt:

**Measurement noise** — do quá trình đo hoặc môi trường.

**Workload variation** — khác biệt có thật của input, tải và đường xử lý.

**Systematic bias** — sai lệch do thiết kế thí nghiệm, như luôn chạy B sau A khi CPU đã nóng.

## 5. Đơn vị mẫu độc lập: lỗi *pseudoreplication*

Giả sử trong một vòng lặp:

```text
for 1_000_000 times:
    run kernel A
```

Bạn đo một lần elapsed time cho cả vòng, rồi chia cho 1.000.000.

Đây là **một observation của một measurement window**, không phải 1.000.000 quan sát thời gian độc lập. Các iteration chia sẻ:

- Cùng process.
- Cùng JIT state.
- Cùng cache và CPU frequency.
- Cùng GC/OS conditions.
- Cùng measurement clock.
- Cùng input.

Nếu lấy từng iteration làm mẫu rồi dùng công thức confidence interval với \(n=1.000.000\), có thể **đánh giá quá thấp bất định**.

### 5.1. Phân tầng phép đo

Một cấu trúc hợp lý:

```text
Machine / environment
  └── JVM fork / process
       └── measurement block
            ├── A measurement window
            └── B measurement window
                 └── nhiều operation lặp lại
```

Phân loại:

- **Operation:** đơn vị công việc cần tính `ns/op`.
- **Measurement window:** nhiều operation được gộp để giảm overhead clock.
- **Paired block:** một so sánh A/B trong điều kiện gần nhau.
- **Fork:** JVM process độc lập với warmup/JIT riêng.
- **Machine/run day:** cấp độ khác để đánh giá độ tái lập xuyên môi trường.

Không nên đối xử với mọi operation trong cùng một window như **các lần lặp độc lập của toàn thí nghiệm**.

### 5.2. Autocorrelation

Nếu sample nhanh/chậm theo các giai đoạn liên tiếp do nhiệt độ hoặc GC, các sample gần nhau có thể tương quan.

Với correlation dương, công thức:

\[
SE=\frac{s}{\sqrt n}
\]

áp dụng như thể n mẫu độc lập có thể **quá lạc quan**. Một cách khắc phục ở mức thiết kế là lấy nhiều fork độc lập, chia block hợp lý, quan sát time series, hoặc dùng bootstrap/block bootstrap có mô hình phụ thuộc thích hợp.

**Không dùng công thức thống kê như một máy đóng dấu độ tin cậy khi giả định không đúng.**

## 6. Thống kê mô tả: nhìn toàn phân phối

Cho các sample thời gian:

```text
100, 101, 99, 100, 103, 98, 180  (µs)
```

Một sample 180 µs làm mean tăng đáng kể; median vẫn gần 100 µs. Hai thống kê trả lời hai câu hỏi khác nhau.

### 6.1. Trung bình và trung vị

Trung bình số học:

\[
\overline x=\frac{1}{n}\sum_{i=1}^n x_i
\]

Thích hợp để nói về **chi phí kỳ vọng mỗi operation** hoặc tổng công việc khi phân bố và sampling được xác định.

Trung vị (median) chia phân phối tại mốc 50%. Nó bền hơn trước vài sample cực đoan nhưng **không thể hiện toàn tail**. Một service có median 10 ms và P99 800 ms vẫn có thể gây trải nghiệm rất tệ.

### 6.2. Phương sai và độ lệch chuẩn mẫu

\[
s^2=\frac{\sum_{i=1}^{n}(x_i-\overline x)^2}{n-1}
\]

\[
s=\sqrt{s^2}
\]

`n-1` là công thức **sample variance** thông dụng khi ước lượng phương sai từ các quan sát theo những giả định phù hợp. Độ lệch chuẩn \(s\) có cùng đơn vị với metric, ví dụ µs.

Không nhầm:

- **SD:** độ biến động của các sample.
- **SE:** độ bất định của một ước lượng như sample mean, dưới giả định cụ thể.

SD lớn không có nghĩa mọi ước lượng đều vô dụng; SE nhỏ cũng không có nghĩa workload production ít biến động.

### 6.3. Hệ số biến thiên (CV)

\[
CV=\frac{s}{\overline x}
\]

CV có thể giúp so tương đối độ phân tán của **metric dương có thang đo ratio** như thời gian/op. Khi mean bằng 0 hoặc quá gần 0, CV không ổn định hoặc không có ý nghĩa.

Không nên dùng CV để so mọi loại số đo, đặc biệt khi mẫu có giá trị âm hoặc đơn vị không có điểm 0 mang ý nghĩa tỷ lệ.

### 6.4. IQR và percentile

**IQR**:

\[
IQR=Q_{75}-Q_{25}
\]

là khoảng trải giữa tứ phân vị thứ nhất và thứ ba; hữu ích mô tả vùng trung tâm ít nhạy với giá trị cực đoan.

**Percentile P95/P99** diễn giải theo một phân phối quan sát được: khoảng 95%/99% request có latency không vượt mức tương ứng, tùy cách ước lượng quantile.

Với mẫu hữu hạn, các thư viện có **quy ước tính quantile khác nhau** (nearest-rank, interpolation...). Ghi rõ cách tính khi cần tái lập con số chính xác.

## 7. Bảng thống kê không nên chỉ có một ô “nhanh nhất”

Một báo cáo tối thiểu cho mỗi phương án:

| Trường | Ví dụ |
| --- | --- |
| Workload | Quét 80.000 entity, chỉ trường x/vx |
| Số JVM forks | 5 |
| Số measurement blocks/fork | 20 |
| Operation/window | 40 lượt quét |
| Mean ns/scan | Có đơn vị và khoảng tin cậy |
| Median ns/scan | Có đơn vị |
| SD/IQR | Mô tả biến động |
| So sánh A/B | Paired log-ratio theo block/fork |
| Correctness | Kết quả kernel đã đối chiếu |
| Giới hạn | Không gồm conversion/GC startup |
| JDK/CPU/flags | Ghi từ manifest |

Ví dụ số trong bảng là **thiết kế thí nghiệm minh họa**, không phải số đo thực tế.

### 7.1. Nhìn time series trước khi gộp

Nếu sample:

```text
block 1..10:    ~120 ns/op
block 11..20:   ~95 ns/op
block 21..30:  ~150 ns/op
```

có thể JVM vẫn warmup, máy bị throttling hoặc workload đổi. Gộp thành một mean có thể che mất **điều kiện gây chuyển trạng thái**.

Nên vẽ hoặc xem sample theo thời gian/sequence, xem GC/JIT/CPU logs nếu có, và giải thích drift trước khi kết luận.

## 8. Confidence interval không phải khoảng chứa 95% sample

Giả sử cần ước lượng **trung bình** của một metric. Với các block/fork đủ độc lập và những giả định thích hợp, một khoảng confidence interval kiểu t có thể viết:

\[
CI_{\text{mean}}:
\quad
\overline x \pm
t_{1-\alpha/2,n-1}\,\frac{s}{\sqrt{n}}
\]

Ở mức ý tưởng, nếu lặp rất nhiều thí nghiệm theo cùng phương pháp, khoảng được xây bằng quy tắc này sẽ bao phủ tham số cố định theo tỷ lệ danh định, **khi các giả định thống kê hợp lệ**.

Cách diễn giải sai:

> “Có 95% xác suất trung bình thật nằm trong khoảng CI cụ thể này.”

Trong diễn giải frequentist chuẩn, tham số thật được xem là cố định và interval tính từ dữ liệu là ngẫu nhiên. Cách nói ngắn gọn an toàn hơn:

> “Đây là khoảng tin cậy 95% được xây theo phương pháp và giả định đã nêu.”

### 8.1. CI hẹp không tự chứng minh đúng

Một benchmark chạy 10.000 lần trên **cùng workload không đại diện production** có thể cho CI cực hẹp, nhưng kết quả không áp dụng cho request có payload lớn hoặc nhiều tenant.

Đó là **bias/khả năng khái quát** không được sửa bằng việc tăng số lần đo.

### 8.2. Khoảng tin cậy của mean khác khoảng của P99

Công thức t nêu trên dành cho trung bình trong điều kiện thích hợp. **Không dùng nó trực tiếp để tính CI cho percentile P99**; phân phối quantile, sự phụ thuộc, số tail samples và sampling method đòi phương pháp riêng.

Đối với tail latency, có thể dùng bootstrap theo **đơn vị độc lập thích hợp** hoặc các phương pháp ước lượng quantile được thiết kế cho loại dữ liệu đang có, kèm caveat.

## 9. Thiết kế so sánh theo cặp A/B

Hai cách bố trí dữ liệu:

- **A:** AoS — `Point[]`, mỗi phần tử chứa `x`, `vx`.
- **B:** SoA — `double[] xs`, `double[] vxs`.

Một thiết kế thiếu kiểm soát:

```text
A chạy cả sáng
B chạy cả chiều
```

Nếu buổi chiều máy bị nóng hoặc có background load, khác biệt có thể do môi trường thay vì code.

Thiết kế **paired blocks**:

```text
block 1: A, B
block 2: B, A
block 3: A, B
block 4: B, A
...
```

Trong mỗi block, cùng input và điều kiện gần nhau, đổi thứ tự để giảm bias của **order effect**.

### 9.1. Vì sao phải xem cặp?

Giả sử cùng một ngày:

| Block | A (µs) | B (µs) | B/A | Speedup A/B |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 110 | 100 | 0,909 | 1,100 |
| 2 | 122 | 113 | 0,926 | 1,080 |
| 3 | 98 | 92 | 0,939 | 1,065 |
| 4 | 140 | 128 | 0,914 | 1,094 |

Mỗi cặp có thể cùng chịu drift về CPU frequency. Tỷ số trong cặp giúp **triệt bớt nhiễu chung**, dù không triệt hết mọi nhiễu, đặc biệt khi A/B ảnh hưởng nhau qua cache và thermal state.

### 9.2. Pairing không hợp lệ khi hai variant khác workload

Nếu A xử lý 100.000 record, B xử lý 80.000 record thì tỷ số ns/scan là so sánh khập khiễng trừ khi metric đã quy đổi theo semantics được định nghĩa rõ.

Một cặp đúng phải có:

- Cùng logical input.
- Cùng output/correctness contract.
- Cùng scope đo.
- Không dùng trạng thái đã bị A mutate làm input khác cho B, trừ khi đây là chủ đích của workload.
- Cùng quota/tải/điều kiện liên quan.

## 10. Tỷ lệ tốc độ và log-ratio

Với latency **thấp hơn là tốt**:

\[
r_i=\frac{T_{A,i}}{T_{B,i}}
\]

\(r_i>1\) nghĩa là B nhanh hơn A trong block i.

Để tổng hợp nhiều cặp, có thể dùng log:

\[
d_i=\ln(r_i)
=\ln(T_{A,i})-\ln(T_{B,i})
\]

\[
\overline d=\frac{1}{n}\sum_{i=1}^{n}d_i
\]

**Geometric mean speedup**:

\[
G=\exp(\overline d)
\]

Lý do:

- Ratio có tính nhân; log biến chúng thành hiệu có tính cộng.
- `1.2x` và `1/1.2x` có log đối xứng.
- Geometric mean mô tả hiệu ứng nhân trung tâm, **không phải** mean của tất cả thời gian cộng lại.
- So sánh theo cặp giữ thông tin A và B trong cùng block.

### 10.1. Khoảng tin cậy minh họa cho log-speedup

Nếu các \(d_i\) có thể xem là **các đơn vị quan sát độc lập** và ước lượng mean log-difference bằng mô hình t phù hợp:

\[
s_d=\sqrt{\frac{\sum(d_i-\overline d)^2}{n-1}}
\]

\[
SE_d=\frac{s_d}{\sqrt n}
\]

\[
CI_{95\%,G}
=
\left[
\exp(\overline d-t_{.975,n-1}SE_d),
\exp(\overline d+t_{.975,n-1}SE_d)
\right]
\]

Đây là một **mô hình ước lượng đơn giản**, không tự giải quyết autocorrelation, cross-fork dependencies hoặc selection bias. Nếu có nhiều fork và block, nên xem fork là đơn vị tái lập độc lập hoặc dùng phân tích phân cấp/phù hợp hơn, thay vì mặc định tất cả block độc lập.

### 10.2. Ngưỡng ra quyết định

Ví dụ kết quả:

```text
Estimated geometric speedup: 1.12x
95% CI: [1.04x, 1.20x]
```

Theo mô hình và giả định đã chọn, dữ liệu **ủng hộ B nhanh hơn A** ở kernel này; nhưng **chưa chứng minh chắc đạt mức tối thiểu 10%**, vì cận dưới 1.04x vẫn thấp hơn 1.10x.

Nếu:

```text
95% CI: [0.96x, 1.18x]
```

thì bằng chứng **chưa phân biệt rõ nhanh hơn hay chậm hơn**. Không được diễn giải là “A và B bằng nhau”.

Nếu:

```text
95% CI: [0.99x, 1.01x]
```

và dự án định nghĩa khác biệt trong ±2% là tương đương chấp nhận được, có thể đặt bài toán **equivalence/non-inferiority** với biên đã chọn. Đây là một câu hỏi thống kê khác với “không bác bỏ khác biệt”.

### 10.3. Throughput phải đảo chiều ratio

Với throughput **cao hơn là tốt**, speedup có thể định nghĩa:

\[
r_i=\frac{\mathrm{throughput}_{B,i}}
{\mathrm{throughput}_{A,i}}
\]

Không dùng cùng công thức ratio của latency rồi ghi nhãn “speedup” mà không kiểm tra chiều metric.

## 11. Độ tin cậy khác “có ý nghĩa thống kê”

**Effect size:** độ lớn tác động, ví dụ speedup 1.12x.

**Statistical uncertainty:** mức bất định do sample, phương pháp và giả định; có thể mô tả bằng CI.

**Engineering significance:** tác động có đáng đổi code, tăng memory, tăng risk hoặc tăng chi phí vận hành hay không.

**External validity:** kết quả có áp dụng cho workload/máy/JDK/số worker thật hay không.

Một p-value rất nhỏ có thể đi cùng hiệu ứng rất nhỏ, không đáng triển khai. Một hiệu ứng rất lớn với chỉ hai fork có thể còn độ bất định cao.

### 11.1. Tránh chọn kết quả sau khi xem dữ liệu

Một cách làm dễ tự lừa:

```text
Chạy 20 benchmark.
Chọn 3 benchmark mà B nhanh nhất.
Chỉ công bố 3 kết quả đẹp.
```

Nếu thực hiện nhiều so sánh, xác suất tìm ra khác biệt “đẹp” do ngẫu nhiên tăng. Cần:

- Xác định trước metric và phép so sánh chính.
- Ghi cả kết quả không thuận lợi.
- Có chiến lược cho multiple comparisons khi muốn kết luận thống kê trên nhiều giả thuyết.
- Dùng holdout/replication runs khi khám phá nhiều cấu hình.
- Không tiếp tục thêm sample chỉ đến khi CI/p-value vừa đủ đẹp mà không có stopping rule phù hợp.

### 11.2. Một cải thiện kernel chưa chắc cải thiện service

Nếu kernel chiếm 10% thời gian end-to-end, tăng tốc kernel 2x tạo giới hạn speedup toàn hệ theo Amdahl:

\[
S_{\text{overall}}
=
\frac{1}{(1-f)+f/s}
\]

Với \(f=0.10\), \(s=2\):

\[
S_{\text{overall}}=\frac{1}{0.90+0.05}
\approx 1.053
\]

Tức khoảng **5,3%** trong mô hình đơn giản, bỏ qua tương tác/overlap. Nếu chuyển layout còn thêm conversion và peak memory, lợi ích thực có thể nhỏ hơn hoặc âm.

## 12. Tail latency: P95/P99 không phải phép trang trí

Một API có thể có:

```text
P50 = 10 ms
P95 = 40 ms
P99 = 500 ms
```

Một số ít request rất chậm ảnh hưởng SLA, timeout hoặc người dùng cuối. Vì vậy không chỉ đo `ops/s` ở hot loop.

### 12.1. P99 cần đủ tail observations

Nếu thu 100 request độc lập theo một phép ước lượng nearest-rank, P99 gần sát giá trị lớn nhất; ước lượng rất không ổn định.

Với 10.000 request, vùng tail 1% có khoảng 100 quan sát **theo kỳ vọng** nếu sample đại diện và độc lập. Nhưng request trong cùng một đợt GC/network incident có thể **tương quan**, làm lượng thông tin thực thấp hơn.

Không có quy tắc đơn giản “N request là đủ” cho mọi P99. Phải xét mức chính xác mong muốn, phân phối tail và sự phụ thuộc.

### 12.2. Đừng trộn histogram tùy tiện

Gộp các percentile sẵn có:

```text
P99 của server A
P99 của server B
-> trung bình hai con số
```

không tạo P99 của toàn hệ.

Để có P99 của toàn bộ request, cần **phân phối/histogram hoặc raw observations** và trọng số đúng theo số request, cửa sổ và định nghĩa metric.

### 12.3. Coordinated omission

Một load generator kiểu:

```text
gửi request
đợi response
gửi request tiếp theo
```

sẽ **giảm tốc độ phát request khi service chậm**. Nó có thể bỏ sót thời gian chờ mà người dùng gặp nếu traffic thực vẫn đến với tốc độ định trước.

Trong open-loop workload, request arrival schedule độc lập thời gian hoàn thành có thể phơi bày queueing latency. Nhưng nếu tải vượt capacity, queue có thể tăng nhanh và cần giới hạn thí nghiệm để không làm sập môi trường.

**Phải ghi rõ request arrival model**: closed-loop, open-loop, arrival rate, concurrency cap và cách thống kê request chưa hoàn tất.

### 12.4. Timeout và request bị bỏ

Nếu chỉ ghi latency của **request thành công**, còn request timeout bị loại khỏi histogram, P99 có thể “đẹp lên” đúng lúc hệ xấu nhất.

Cần báo riêng:

```text
completed successes
errors
timeouts
dropped/rejected
outstanding at test end
latency distribution of observed outcomes
```

Với SLA, error rate và timeout rate là thành phần của kết luận, không phải dữ liệu nên giấu.

## 13. Warmup và JIT: đo đúng trạng thái hệ thống

Java HotSpot có thể thực thi code bằng interpreter, rồi biên dịch/optimize khi thấy method được gọi nhiều. Những giai đoạn khác nhau có thể tạo latency khác nhau.

Một benchmark micro dùng JDK 17 thường cần:

1. Cấp phát và khởi tạo input **trước** measurement, nếu mục tiêu chỉ là kernel.
2. Warmup đủ để các hot methods được biên dịch và runtime tiến gần trạng thái ổn định cần nghiên cứu.
3. Không giả định warmup cố định 3 lần là đủ cho mọi benchmark.
4. Ghi JDK build, VM flags và GC.
5. Tách startup/cold-path thành một **thí nghiệm khác** nếu sản phẩm quan tâm startup.

### 13.1. Hot path và cold path là hai bài toán

Ví dụ service server chạy liên tục thường quan tâm steady-state throughput/P99. Một CLI chạy 50 ms rồi thoát có thể quan tâm startup+classloading, không được loại chúng khỏi phép đo.

Nếu bạn cần đo startup, **warmup bỏ qua startup** là sai mục tiêu chứ không phải benchmark tốt hơn.

### 13.2. JIT và dead-code elimination

Benchmark nguy hiểm:

```java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    int x = i * 2; // Không dùng x.
}

long elapsed = System.nanoTime() - start;
```

JIT có thể loại bỏ phép tính không quan sát được. Kết quả rất nhanh không phản ánh chi phí thuật toán mong muốn.

Giải pháp là buộc kết quả có đường sử dụng hợp lệ, như return value hoặc `Blackhole` trong JMH. Tuy nhiên **chỉ gán một biến volatile không đảm bảo mọi phép đo đều miễn nhiễm compiler optimization**; cần kiểm tra benchmark logic và output.

### 13.3. Constant folding và input quá đơn giản

Nếu tất cả input là số 0 hay compile-time constants, JIT có thể tạo code khác workload thực. Nên dùng input được xây tại runtime với seed cố định và phân bố đại diện.

Input deterministic để tái lập **không có nghĩa** nó phải là hằng số biết được tại compile time.

## 14. GC, memory pressure và native resources

Trong DOP, một thay đổi có thể:

- Giảm số Java object bằng primitive arrays.
- Tăng kích thước các buffer trung gian.
- Giảm allocation rate nhưng tăng retained memory.
- Giảm GC frequency nhưng làm một số long-lived snapshots tồn tại lâu.
- Chuyển heap allocation sang direct/native memory mà tổng RSS không giảm.

Do đó có thể đo song song:

```text
ns/op hoặc records/s
heap allocated bytes/op
GC count / pause times
heap used / committed
direct buffer capacity
RSS/native memory
peak in-flight bytes
```

### 14.1. `gc.alloc.rate.norm` không đo mọi native allocation

Nếu dùng JMH GC profiler, một số metric phản ánh heap allocation per operation theo phạm vi profiler. Không tự suy rằng direct `ByteBuffer`/JNI/FFM allocation không xuất hiện trong metric đó là “không có chi phí cấp phát”.

Cần native memory/RSS tooling phù hợp và kiểm tra phạm vi coverage của tool/runtime.

### 14.2. So sánh peak memory đúng thời điểm

Một pipeline chuyển AoS → SoA có thể giữ:

```text
AoS source:       50 MiB
SoA destination:  25 MiB
Temporary index:   8 MiB
```

Peak trong lúc conversion có thể cao hơn cả trước và sau. Nếu production cần xử lý nhiều batch in-flight, thêm yếu tố concurrency.

Đo chỉ steady-state heap sau GC có thể bỏ qua **đỉnh cấp phát** gây OOM hoặc latency spikes.

### 14.3. GC là một phần workload, không mặc nhiên là outlier

Nếu GC pause xảy ra trong production khi phục vụ request, loại tất cả GC-affected samples khỏi end-to-end latency sẽ làm mất hiện tượng đang cần đo.

Chỉ tách GC khỏi kernel microbenchmark **khi phạm vi nghiên cứu được định nghĩa rõ** và ghi riêng hiệu năng dưới điều kiện GC thực.

## 15. Reproducibility: một thí nghiệm phải có “manifest”

Để người khác tái chạy, một báo cáo nên lưu:

```yaml
experiment: aos-vs-soa-x-projection
hypothesis: soa-reduces-scan-time
codeRevision: "git-commit-or-build-id"
datasetVersion: "generated-v1"
seed: 20261213
logicalEntityCount: 80000
recordFields: "x,vx"
operation: "one full scan"
scope: "kernel only; exclude layout conversion"
warmupWindows: 12
measurementBlocks: 40
repetitionsPerWindow: 40
order: "balanced AB/BA"
jdk: "exact vendor/build from run"
jvmFlags: "record all non-default flags"
gc: "record collector and heap config"
cpu: "model/core/cache info from run"
os: "name/version"
isolation: "record CPU affinity or sharing policy"
backgroundLoad: "record concurrent load"
measurementTool: "manual JDK17 harness; limitations recorded"
correctnessOracle: "AoS and SoA numeric result equality"
statisticalUnit: "paired block; within-process dependence noted"
primaryMetric: "ns/full-scan"
primaryEffect: "geometric speedup AoS/SoA"
acceptanceCriterion: "lower CI bound >= 1.10x"
```

Đây là **mẫu manifest**, không phải kết quả thực nghiệm; các trường môi trường phải được điền bằng số liệu máy chạy, không suy từ ví dụ.

### 15.1. Cần lưu raw samples

Chỉ lưu:

```text
B nhanh hơn A 12%
```

khiến người khác không thể kiểm tra outlier, drift, ratio hoặc công thức CI.

Nên lưu:

```text
fork, block, order, seed,
A_ns_per_op, B_ns_per_op,
elapsed, correctnessStatus,
environmentMetadata
```

Nếu có request production, cần kiểm soát PII/secrets, sampling policy và quyền truy cập raw trace.

### 15.2. Repeatability, reproducibility và replication

Trong nhiều hướng dẫn đo lường:

- **Repeatability:** chạy lại theo cùng setup/điều kiện gần tương đương.
- **Reproducibility:** người khác hoặc setup khác tái tạo hiệu ứng theo phương pháp đã mô tả.
- **Replication:** thực hiện một thí nghiệm độc lập khác để xem kết luận có đứng vững.

Thuật ngữ cụ thể có thể được dùng khác trong từng ngành; **ghi định nghĩa của báo cáo** để tránh nhầm.

### 15.3. Giữ nguyên logic và điều kiện so sánh

Khi so AoS/SoA:

- Cùng dữ liệu `x`, `vx` và cùng công thức.
- Cùng số entity.
- Không để một implementation bỏ qua validation mà bên kia phải làm nếu mục tiêu là end-to-end.
- Input/preparation ngoài timing nếu chỉ đo kernel; phải đưa vào timing nếu product thật phải trả chi phí đó.
- Không thay cả layout, algorithm, concurrency và batch size trong **một** thử nghiệm rồi gán mọi lợi ích cho layout.

## 16. Thiết kế ví dụ xuyên suốt: AoS so với SoA

Dữ liệu logic:

```text
entity[i]:
  x   = vị trí trên một trục
  vx  = vận tốc trên trục đó

kernel:
  sum += x[i] + vx[i] * dt
```

Hai representation:

**Array of Structures (AoS):**

```java
record Point(double x, double vx) {}

Point[] points;
```

**Structure of Arrays (SoA):**

```java
double[] xs;
double[] vxs;
```

Cùng một công thức trên cùng thứ tự index. Do đó, trong ví dụ này, có thể so trực tiếp kết quả `double` theo **bitwise equality** trên cùng JDK nếu hai kernel giữ thứ tự và các phép toán như nhau; code sẽ thực hiện kiểm tra.

Đây không phải kết luận rằng AoS luôn chậm hơn SoA:

- `Point[]` trong Java là array tham chiếu đến các object records, còn SoA có primitive arrays liên tiếp.
- Nếu toàn bộ trường của một object được dùng cùng lúc, AoS có thể hợp lý.
- Nếu chỉ quét một vài cột, SoA thường thuận lợi hơn về locality.
- JIT, kích thước dataset, cache, vectorization, object layout và alignment tác động kết quả.
- Nếu source ban đầu là AoS và mỗi request phải convert sang SoA, **phải tính conversion vào end-to-end**.

**Điều cần xác minh bằng phép đo** là hiệu năng của **workload, runtime và scope cụ thể**; không định sẵn phương án chiến thắng.

## 17. Java 17: chương trình đo biến động có thể đọc lại

Để thấy rõ một thí nghiệm có tính tái lập, ta xây **`PerformanceVariabilityDemo.java`** bằng JDK 17 thuần. Nó đo kernel AoS và SoA trên **cùng dữ liệu logic**, kiểm tra output, warmup và so sánh theo cặp.

Thiết kế minh họa:

```text
N = 80.000 entity
seed dữ liệu = 20261213
warmup = 12 cửa sổ mỗi variant
measurement = 40 cặp A/B
mỗi cửa sổ = 40 lượt quét
thứ tự AB/BA = xáo trộn có seed, cân bằng 20/20
đơn vị observation = ns / một lượt quét đủ N entity
```

Một lần quét tính:

\[
\mathrm{sum}=\sum_{i=0}^{N-1}(x_i+v_{x,i}\,dt)
\]

Trong chương trình, `dt` đổi nhẹ theo lượt quét để hạn chế một số tối ưu hóa dựa trên phép tính hằng; mỗi phiên bản dùng cùng chuỗi `dt`. Kết quả được tiêu thụ qua `volatile` sink.

**Quan trọng:** đây là **harness dạy học**, không phải JMH hay thí nghiệm độc lập nhiều process. Khoảng tin cậy in ra chỉ mang tính **minh họa khi giả định các cặp đủ độc lập**, vì các cặp chạy trong một JVM có thể tương quan.

### 17.1. Mã Java đầy đủ

```java
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.SplittableRandom;

public final class PerformanceVariabilityDemo {
    private PerformanceVariabilityDemo() {}

    private static final long SEED = 20261213L;
    private static final int N = 80_000;
    private static final int WARMUP = 12;
    private static final int BLOCKS = 40;
    private static final int REPEATS = 40;

    private static volatile double observed;

    private record Point(double x, double vx) {}

    private record Data(
            Point[] aos, double[] xs, double[] vxs
    ) {}

    private record Stats(
            double mean, double median, double sd,
            double p95, double min, double max
    ) {}

    private static Data createData(int n, long seed) {
        SplittableRandom random =
                new SplittableRandom(seed);

        Point[] aos = new Point[n];
        double[] xs = new double[n];
        double[] vxs = new double[n];

        for (int i = 0; i < n; i++) {
            double x = random.nextDouble(
                    -1000.0, 1000.0
            );
            double vx = random.nextDouble(
                    -10.0, 10.0
            );

            aos[i] = new Point(x, vx);
            xs[i] = x;
            vxs[i] = vx;
        }

        return new Data(aos, xs, vxs);
    }

    private static double scanAos(
            Point[] points, double dt
    ) {
        double sum = 0.0;

        for (Point point : points) {
            sum += point.x() + point.vx() * dt;
        }

        return sum;
    }

    private static double scanSoa(
            double[] xs, double[] vxs, double dt
    ) {
        double sum = 0.0;

        for (int i = 0; i < xs.length; i++) {
            sum += xs[i] + vxs[i] * dt;
        }

        return sum;
    }

    private static void verifySameResult(Data data) {
        for (int i = 0; i < 8; i++) {
            double dt = 0.125 + i * 0.000001;

            double a = scanAos(data.aos(), dt);
            double b = scanSoa(
                    data.xs(), data.vxs(), dt
            );

            if (Double.doubleToLongBits(a)
                    != Double.doubleToLongBits(b)) {
                throw new AssertionError(
                        "Kết quả không giống tại dt=" + dt
                );
            }
        }
    }

    private static double measureAos(
            Data data, int repetitions
    ) {
        double result = 0.0;
        long started = System.nanoTime();

        for (int k = 0; k < repetitions; k++) {
            double dt = 0.125 + (k % 8) * 0.000001;
            result += scanAos(data.aos(), dt);
        }

        long elapsed = System.nanoTime() - started;
        observed = result;

        if (elapsed <= 0L) {
            throw new AssertionError(
                    "Measurement window quá ngắn"
            );
        }
        return (double) elapsed / repetitions;
    }

    private static double measureSoa(
            Data data, int repetitions
    ) {
        double result = 0.0;
        long started = System.nanoTime();

        for (int k = 0; k < repetitions; k++) {
            double dt = 0.125 + (k % 8) * 0.000001;

            result += scanSoa(
                    data.xs(), data.vxs(), dt
            );
        }

        long elapsed = System.nanoTime() - started;
        observed = result;

        if (elapsed <= 0L) {
            throw new AssertionError(
                    "Measurement window quá ngắn"
            );
        }
        return (double) elapsed / repetitions;
    }

    private static boolean[] balancedOrders(
            int blocks, long seed
    ) {
        if (blocks < 2 || blocks % 2 != 0) {
            throw new IllegalArgumentException(
                    "Số blocks phải chẵn và >= 2"
            );
        }

        boolean[] aosFirst = new boolean[blocks];

        for (int i = 0; i < blocks / 2; i++) {
            aosFirst[i] = true;
        }

        SplittableRandom random =
                new SplittableRandom(seed);

        // Fisher-Yates: seed quyết định order.
        for (int i = blocks - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            boolean temp = aosFirst[i];
            aosFirst[i] = aosFirst[j];
            aosFirst[j] = temp;
        }

        return aosFirst;
    }

    private static double percentile(
            double[] sorted, double fraction
    ) {
        if (sorted.length == 0
                || fraction <= 0.0
                || fraction > 1.0) {
            throw new IllegalArgumentException(
                    "Percentile không hợp lệ"
            );
        }

        // Quy ước nearest-rank.
        int index = (int) Math.ceil(
                fraction * sorted.length
        ) - 1;

        return sorted[index];
    }

    private static Stats summarize(double[] samples) {
        if (samples.length < 2) {
            throw new IllegalArgumentException(
                    "Ít nhất hai samples"
            );
        }

        double sum = 0.0;
        for (double sample : samples) {
            if (!Double.isFinite(sample)
                    || sample <= 0.0) {
                throw new IllegalArgumentException(
                        "Sample không hợp lệ"
                );
            }
            sum += sample;
        }

        double mean = sum / samples.length;
        double squares = 0.0;

        for (double sample : samples) {
            double d = sample - mean;
            squares += d * d;
        }

        double sd = Math.sqrt(
                squares / (samples.length - 1)
        );

        double[] sorted = samples.clone();
        Arrays.sort(sorted);

        int n = sorted.length;
        double median = n % 2 == 0
                ? (sorted[n / 2 - 1] + sorted[n / 2]) / 2
                : sorted[n / 2];

        return new Stats(
                mean, median, sd,
                percentile(sorted, 0.95),
                sorted[0], sorted[n - 1]
        );
    }

    private static void printStats(
            String name, Stats stats
    ) {
        System.out.printf(
                Locale.ROOT,
                "%s: mean=%.3f ns/scan, "
                + "median=%.3f, sd=%.3f, "
                + "p95=%.3f, min=%.3f, max=%.3f%n",
                name,
                stats.mean(), stats.median(),
                stats.sd(), stats.p95(),
                stats.min(), stats.max()
        );
    }

    public static void main(String[] args) {
        Data data = createData(N, SEED);

        // Correctness trước benchmark.
        verifySameResult(data);

        for (int i = 0; i < WARMUP; i++) {
            measureAos(data, REPEATS);
            measureSoa(data, REPEATS);
        }

        boolean[] aosFirst =
                balancedOrders(BLOCKS, SEED + 1L);

        double[] aNs = new double[BLOCKS];
        double[] bNs = new double[BLOCKS];
        double[] logRatios = new double[BLOCKS];

        System.out.println(
                "block,order,aos_ns_per_scan,"
                + "soa_ns_per_scan,log_speedup"
        );

        for (int block = 0; block < BLOCKS; block++) {
            if (aosFirst[block]) {
                aNs[block] = measureAos(data, REPEATS);
                bNs[block] = measureSoa(data, REPEATS);
            } else {
                bNs[block] = measureSoa(data, REPEATS);
                aNs[block] = measureAos(data, REPEATS);
            }

            logRatios[block] =
                    Math.log(aNs[block] / bNs[block]);

            System.out.printf(
                    Locale.ROOT,
                    "%d,%s,%.3f,%.3f,%.8f%n",
                    block,
                    aosFirst[block] ? "AB" : "BA",
                    aNs[block], bNs[block],
                    logRatios[block]
            );
        }

        printStats("AoS", summarize(aNs));
        printStats("SoA", summarize(bNs));

        double meanLog = 0.0;
        for (double d : logRatios) {
            meanLog += d;
        }
        meanLog /= BLOCKS;

        double squares = 0.0;
        for (double d : logRatios) {
            double deviation = d - meanLog;
            squares += deviation * deviation;
        }

        double sdLog =
                Math.sqrt(squares / (BLOCKS - 1));
        double seLog = sdLog / Math.sqrt(BLOCKS);

        // t(.975, 39) ~ 2.023: minh họa, cần
        // kiểm chứng tính độc lập của blocks.
        double critical = 2.023;

        System.out.printf(
                Locale.ROOT,
                "Geometric speedup AoS/SoA: %.4fx%n",
                Math.exp(meanLog)
        );

        System.out.printf(
                Locale.ROOT,
                "Illustrative 95%% interval: "
                + "[%.4fx, %.4fx]%n",
                Math.exp(meanLog - critical * seLog),
                Math.exp(meanLog + critical * seLog)
        );

        System.out.println(
                "seed=" + SEED
                + ", N=" + N
                + ", warmupWindows=" + WARMUP
                + ", blocks=" + BLOCKS
                + ", repetitionsPerWindow=" + REPEATS
        );

        System.out.println(
                "java.version="
                + System.getProperty("java.version")
                + ", vm="
                + System.getProperty("java.vm.name")
                + ", os="
                + System.getProperty("os.name")
                + ", CPUs="
                + Runtime.getRuntime()
                        .availableProcessors()
        );

        System.out.println(
                "jvmArguments="
                + ManagementFactory.getRuntimeMXBean()
                        .getInputArguments()
        );

        System.out.println(
                "observed=" + observed
        );
        System.out.println(
                "Kernel correctness: passed"
        );
    }
}
```

### 17.2. Chạy chương trình

```bash
javac PerformanceVariabilityDemo.java
java PerformanceVariabilityDemo
```

Đầu ra có dạng:

```text
block,order,aos_ns_per_scan,soa_ns_per_scan,log_speedup
0,AB,...,...,...
1,BA,...,...,...
...
AoS: mean=... ns/scan, median=..., sd=...
SoA: mean=... ns/scan, median=..., sd=...
Geometric speedup AoS/SoA: ...x
Illustrative 95% interval: [...x, ...x]
seed=20261213, N=80000, ...
Kernel correctness: passed
```

Không có giá trị `...` nào được tiên đoán trước: các con số đo thực phụ thuộc JDK/CPU/tải/JIT/GC.

### 17.3. Cách hiểu từng đơn vị

- **Một operation** = một lượt quét toàn bộ 80.000 entity.
- **Một measurement window** = 40 operation, đo một elapsed time rồi chia 40.
- **Một paired block** = một window A và một window B.
- **Một execution** = toàn bộ 40 paired blocks trong **cùng một JVM**.

Như vậy `P95` do chương trình in là P95 của **thời gian trung bình mỗi window**, không phải P95 latency của từng entity hoặc request production.

### 17.4. Vì sao code không dùng `Thread.sleep()` hoặc `System.gc()`?

Sleep có thể giúp hạ tải trong vài loại workload nhưng không khắc phục sample bias và không bảo đảm một điều kiện JIT/cache/CPU nào.

`System.gc()` không bảo đảm GC ngay và có thể làm biến dạng tiến trình cần đo. Nếu nghiên cứu ảnh hưởng GC, hãy đo nó như một thành phần của workload, không biến mỗi phép đo thành một yêu cầu GC tùy tiện.

### 17.5. Các giới hạn của ví dụ

- Không dùng fork/JMH: block có autocorrelation, time drift, shared cache.
- Không cô lập CPU hay kiểm tra CPU affinity.
- Không đo cost tạo AoS/SoA hay chuyển đổi layout.
- Không đo end-to-end I/O, GC tail latency, throughput concurrent.
- Không loại bỏ mọi khả năng JIT tối ưu benchmark.
- Chỉ kiểm tra equality theo cùng biểu thức, cùng thứ tự; nếu đổi reduction order phải xét numeric contract.
- Khoảng tin cậy được in là **mô hình minh họa**, không chứng minh population CI đạt mức 95% khi assumptions không đúng.
- Chỉ chạy trên **một workload có seed**, cần thêm distribution/size/edge cases đại diện.

**Chương trình giúp học phương pháp**, không nên lấy trực tiếp con số để quyết định kiến trúc sản phẩm.

## 18. JMH: công cụ cho microbenchmark JVM có cấu trúc

**Java Microbenchmark Harness (JMH)** hỗ trợ tổ chức warmup/measurement, JVM forks, parameterization và các mode đo như average time/throughput/sampling.

Nó giảm nhiều lỗi phổ biến của harness tự viết nhưng **không tự bảo đảm workload đại diện** và không thay các thử nghiệm end-to-end.

### 18.1. Ví dụ JMH cho hai representation

Ví dụ này yêu cầu **dependency JMH Core và annotation processor được cấu hình trong một dự án Maven/Gradle**, không thể biên dịch chỉ bằng `javac` từ JDK 17.

Đặt file `LayoutJmh.java` dưới package `demo`:

```java
package demo;

import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class LayoutJmh {
    @Param({"16384", "80000"})
    public int size;

    private record Point(double x, double vx) {}

    private Point[] aos;
    private double[] xs;
    private double[] vxs;

    @Setup(Level.Trial)
    public void prepare() {
        SplittableRandom random =
                new SplittableRandom(20261213L);

        aos = new Point[size];
        xs = new double[size];
        vxs = new double[size];

        for (int i = 0; i < size; i++) {
            double x =
                    random.nextDouble(-1000, 1000);
            double vx =
                    random.nextDouble(-10, 10);

            aos[i] = new Point(x, vx);
            xs[i] = x;
            vxs[i] = vx;
        }
    }

    // Một benchmark op là toàn bộ một scan.
    @Benchmark
    public double scanAos() {
        double sum = 0.0;

        for (Point point : aos) {
            sum += point.x() + point.vx() * 0.125;
        }

        return sum;
    }

    @Benchmark
    public double scanSoa() {
        double sum = 0.0;

        for (int i = 0; i < xs.length; i++) {
            sum += xs[i] + vxs[i] * 0.125;
        }

        return sum;
    }
}
```

`@Setup(Level.Trial)` tách initialization khỏi hot kernel. Giá trị trả về giúp JMH quan sát kết quả. Benchmark này kiểm tra **chi phí quét**, không trả lời câu hỏi về chi phí tạo array, chuyển layout, GC khi ingest hoặc chi phí network.

### 18.2. JMH mode và đơn vị

| Mode | Câu hỏi | Điều cần tránh |
| --- | --- | --- |
| `AverageTime` | Mỗi operation mất bao lâu? | Nhầm một scan với một entity |
| `Throughput` | Bao nhiêu operation/đơn vị thời gian? | So số trực tiếp với ns/op |
| `SampleTime` | Phân phối thời gian mẫu như thế nào? | Coi nó là P99 của request thật |
| `SingleShotTime` | Một thao tác/lần chạy tốn bao lâu? | Bỏ qua startup/buffer prep khi cần đo |

Các mode có overhead và mục tiêu khác nhau; cần đọc kết quả và cấu hình tương ứng.

### 18.3. Fork chưa tự tạo paired experimental design

Hai `@Benchmark` có thể được JMH chạy ở những process/warmup khác nhau tùy cấu hình. Không được giả định chúng tự trở thành 40 cặp **AB/BA** như harness dạy học.

Nếu muốn kết luận paired speedup, phải tổ chức đối chiếu fork/máy/điều kiện đúng và phân tích đúng cấp mẫu. Ghi raw results và runner configuration.

## 19. Micro, meso và end-to-end: ba lớp cần phân biệt

| Tầng | Phạm vi | Cho biết | Chưa trả lời |
| --- | --- | --- | --- |
| Micro | Vòng quét AoS/SoA | Cache/JIT/local kernel | Toàn service |
| Meso | Decode → transform → aggregate một batch | Conversion, intermediate buffers | Network/DB/cạnh tranh ngoài process |
| End-to-end | Ingest → queue → process → persist → query | Throughput/SLA/P99/overload | Nguyên nhân instruction-level duy nhất |

Một giải pháp có thể **thắng micro, thua end-to-end** nếu thêm copy/encode/queue hoặc tăng bộ nhớ đỉnh.

### 19.1. Amdahl là giới hạn trực giác

Nếu kernel chiếm 10% latency end-to-end và nhanh 2 lần:

\[
S_{\mathrm{overall}}=\frac{1}{(1-f)+f/s}
=\frac{1}{0.90+0.05}\approx1.053
\]

Tổng cải thiện lý tưởng khoảng 5,3% nếu các bước nối tiếp và những điều kiện khác giữ nguyên. Nếu thêm conversion/GC hoặc pipeline overlap, con số có thể khác.

### 19.2. Không gắn microbenchmark trực tiếp vào SLA

Một `ns/op` ổn định ở JMH không bảo đảm P99 request ổn định khi queue đầy hoặc DB chậm.

SLA phải đo ở boundary nghiệp vụ thực với tải đại diện, error/timeout rate và một định nghĩa request outcome.

## 20. Fork, block và những cấp độ tái lập

Một kế hoạch nhiều cấp:

```text
Machine / ngày chạy
  └── Fork JVM mới
       └── Warmup
            └── Paired blocks AB/BA
                 ├── Window A
                 └── Window B
                      └── nhiều operation
```

**Operation** không phải sample thống kê độc lập ở cấp process. Nhiều blocks trong một fork cũng có thể cùng chịu JIT, GC, CPU power, cache và autocorrelation.

Khi nghiên cứu **run-to-run variability**, một lựa chọn là tính một log-speedup trên mỗi fork rồi so nhiều fork. Nếu nghiên cứu khác biệt giữa các máy, cần nhiều máy hoặc model/hierarchy tương ứng.

### 20.1. Fork không khắc phục mọi nhiễu

Nhiều JVM forks cùng chạy trên một host có thể đều bị noisy neighbor, thermal throttling hoặc cgroup CPU quota. Chúng **độc lập hơn về JVM state** nhưng chưa chắc độc lập về môi trường.

### 20.2. Đừng dùng số operation để làm n trong CI

Một fork có 40 blocks, mỗi block đo 40 scans, mỗi scan 80.000 entity:

```text
40 * 40 * 80.000 = 128.000.000 entity visits
```

Điều đó không cho phép nói “có 128 triệu mẫu độc lập”. Số entity visits là **lượng công việc**, không phải số đơn vị tái lập của hiệu ứng A/B.

### 20.3. Nếu chỉ có một fork

Có thể trình bày mean/median/SD, time series và paired effect **mang tính thăm dò**. Tránh đưa ra tuyên bố mạnh về generalization hoặc một CI hẹp như bằng chứng qua nhiều process.

## 21. Chọn số mẫu và quy tắc dừng

Một pilot có thể:

1. Kiểm tra semantics và kích thước operation.
2. Ước lượng thời gian/window để overhead đồng hồ nhỏ.
3. Xem warmup đã ổn định chưa.
4. Quan sát biến động giữa block/fork.
5. Chọn số forks và độ chính xác mong muốn.
6. Đặt hiệu ứng tối thiểu đáng quan tâm.
7. Chốt tiêu chí đánh giá trước đợt xác nhận.

### 21.1. Precision và statistical power

- **Precision:** CI có đủ hẹp để phân biệt 1.08x và 1.12x?
- **Power:** thiết kế có khả năng phát hiện một effect size theo giả định đến mức nào?

Tăng sample không tự sửa bias do workload sai, ordering cố định hoặc JIT chưa warmup.

### 21.2. Không chạy đến khi p-value “đẹp”

Một cách sai:

```text
Sau mỗi block xem p-value.
Nếu p < 0.05 thì dừng, ngược lại chạy tiếp.
```

Nếu chưa có sequential design/stopping rule phù hợp, cách này có thể làm error rates khác với kiểm định cố định ban đầu.

Nếu muốn theo dõi liên tục, dùng phương pháp sequential đã chọn trước hoặc ghi rõ kết quả mang tính thăm dò.

## 22. Outlier, drift và những lý do hợp lệ để loại mẫu

Một sample chậm bất thường có thể là:

- GC pause.
- CPU preemption hoặc throttling.
- Page fault.
- Một input thật sự đắt.
- Network retransmission.
- Kernel bug/retry loop.

**Không xóa sample chỉ vì nó làm B chậm.**

### 22.1. Chính sách xử lý

- Lưu raw samples và thứ tự chạy.
- Đối chiếu GC/JIT/CPU events.
- Định nghĩa trước trường hợp dữ liệu đo **không hợp lệ về mặt thiết bị/thí nghiệm**, không dựa vào giá trị đẹp/xấu.
- Ghi số mẫu bị loại và lý do.
- Có thể làm sensitivity analysis với/không có các sample đã giải thích.
- Với latency production, giữ cả request thật sự chậm trong phân phối và đếm errors/timeouts.

### 22.2. Trimming có thể đổi câu hỏi

Nếu bỏ top 1% request latency, bạn không còn đo P99 hoặc mean latency của toàn workload nữa. Trimming/winsorizing chỉ phù hợp khi **estimand** đã định nghĩa khác, và phải công bố.

### 22.3. Order effect và cache carryover

Nếu B luôn chạy sau A, B có thể được hưởng cache đã warm. Ngược lại, A có thể làm bẩn cache cần cho B. Đổi thứ tự AB/BA là một biện pháp giảm bias, không loại bỏ mọi carryover.

Quan sát ratio theo block/order; nếu B chỉ thắng ở vị trí chạy thứ hai, cần thí nghiệm bổ sung.

## 23. Biểu đồ và log giúp nhìn thấy điều số tổng hợp che khuất

Một báo cáo có thể dùng:

1. **Time series** ns/op theo block, đánh dấu order AB/BA.
2. **Distribution plot** cho A/B: median, IQR, tail, sample count.
3. **Paired effect plot**: log-speedup của từng block/fork.
4. **CI/effect size** với cách ước lượng rõ.
5. **P95/P99 end-to-end** với error/timeout rates.

Đừng lấy P99 của từng server rồi **trung bình các P99** như P99 của toàn service. Cần raw observations hoặc mergeable histograms với trọng số và độ phân giải đúng.

### 23.1. Có được cắt trục y không?

Cắt trục có thể hữu ích để thấy khác biệt nhỏ, nhưng phải làm rõ scale. Một trục từ 99 đến 101 ns làm thay đổi 1% trông rất lớn.

Cần ghi **absolute metric, relative effect, uncertainty** cùng nhau để tránh trực quan hóa gây ngộ nhận.

## 24. Profiling để giải thích nguyên nhân

Nếu SoA nhanh hơn ở kernel, có thể kiểm tra:

- Cache/TLB miss và memory bandwidth.
- Số instruction, branch misprediction, vectorization.
- GC/allocation pressure.
- JIT compilation, inlining, deoptimization.
- CPU frequency, cgroup throttling và context switches.
- JFR hoặc CPU profiler theo environment.
- Native memory nếu có direct buffers.

**Không kết luận “do cache locality” chỉ vì SoA nhanh hơn.** Cần số đo phù hợp và hiểu độ chính xác của profiler/hardware counters.

### 24.1. Instrumentation overhead

Tracing allocation chi tiết hoặc ghi mọi method event có thể làm thay đổi latency. Thường nên:

```text
Benchmark ít instrumentation -> đo hiệu ứng
Profiling run riêng          -> gợi ý cơ chế
Cross-check                  -> kiểm chứng cùng workload
```

### 24.2. Chuẩn hóa counters theo khối lượng công việc

`cacheMisses=1000000` không có nghĩa rõ nếu một bài xử lý 1 triệu record, bài kia xử lý 100 triệu.

Cần `misses/record`, `CPU cycles/record`, `allocated bytes/op` hoặc metric khác đúng phạm vi. Nhiều hardware metrics có thể là ước lượng được lấy mẫu; không mặc định mọi số đều chính xác tuyệt đối.

## 25. Khả năng khái quát qua kích thước và phần cứng

Một layout có thể thắng khi dataset lớn hơn LLC nhưng không thắng khi toàn bộ dữ liệu vừa cache. Nên thử một dải kích thước:

```text
N = 1024
N = 16384
N = 80000
N = 1000000
```

Cùng phép đo cần nêu:

- JDK vendor/build và JVM flags.
- CPU model/cache, số core, SMT.
- OS/kernel/containers.
- Heap/GC.
- Memory bandwidth và NUMA.
- Input distribution/hot-key skew.
- Số worker hoặc request concurrency.

**Không tuyên bố AoS/SoA/ECS/SIMD tốt tuyệt đối** chỉ từ một máy và một bộ dữ liệu. Một kết luận có điều kiện (“SoA cải thiện kernel quét hai cột khi N lớn trên môi trường X”) là kết luận khoa học và hữu ích hơn.

## 26. Độ biến động khi có nhiều worker

Một kernel chạy đơn luồng có thể có số đo ổn định, nhưng service thật chạy nhiều worker, chia sẻ cache và memory bandwidth.

Ví dụ:

```text
1 worker  -> 10.000 records/s, P99=20 ms
2 workers -> 18.000 records/s, P99=28 ms
4 workers -> 25.000 records/s, P99=85 ms
8 workers -> 24.000 records/s, P99=300 ms
```

Các số là **giả định minh họa**. Chúng cho thấy throughput có thể đạt đỉnh rồi giảm, trong khi P99 tăng do contention và queueing.

### 26.1. Concurrency không giống load

- **Concurrency:** số operation đang được xử lý hoặc chờ cùng lúc.
- **Offered load:** tốc độ request đến hệ thống.
- **Completed throughput:** tốc độ request hoàn tất.
- **Queue depth:** số request chưa được phục vụ.
- **In-flight bytes:** bộ nhớ đang giữ bởi các request/lô chưa xong.

Hai benchmark cùng 8 threads nhưng offered load, request mix và queue policy khác nhau **không phải thí nghiệm tương đương**.

### 26.2. Oversubscription

Nếu máy cấp 4 logical CPUs nhưng dùng 64 worker CPU-bound, context switching và cache eviction có thể tăng. Một số workloads I/O-bound cần nhiều task đang chờ, nhưng giới hạn concurrency vẫn phải được đo.

Không suy “nhiều thread luôn nhanh hơn” hoặc “thread nhiều luôn chậm hơn”. Đánh giá theo throughput–latency curve và resource saturation.

### 26.3. False sharing

Hai worker ghi **những field độc lập về logic** nhưng nằm trên cùng cache line có thể khiến cache coherence traffic tăng.

Điều này có thể làm performance tệ dù code không có data race, nếu các vị trí thực sự khác nhau và thread synchronization đúng. Để chứng minh false sharing, cần thêm profiling/controlled layout experiment chứ không chỉ thấy CPU dùng nhiều.

### 26.4. Thí nghiệm concurrency cần correctness

Bên cạnh speedup:

```text
expected total records processed
no lost update
no duplicate commit
per-entity ordering
snapshot invariants
bounded queue and memory
```

Nếu 8 workers “nhanh hơn” vì bỏ qua kiểm tra dữ liệu, làm mất event hoặc retry không đúng, đó **không phải cải thiện hiệu năng hợp lệ**.

## 27. Batch size: throughput và latency có thể đi ngược

Một hệ gửi mỗi batch gồm \(B\) record, với chi phí cố định per-call \(F\) và xử lý mỗi record \(c\):

\[
T_{\mathrm{batch}}(B)\approx F+B\,c
\]

Khi chia theo record:

\[
T_{\mathrm{avg}}(B)\approx\frac{F}{B}+c
\]

Mô hình cho thấy batch lớn giúp giảm fixed cost trên mỗi record. Nhưng nó **chưa tính**:

- Chờ đủ record.
- Working set vượt cache.
- Peak memory và số in-flight batches.
- Copy/serialization.
- Lock hold time.
- Retry cả batch.
- Head-of-line blocking.
- CPU/GPU/device command constraints.

### 27.1. Bộ metric nên đo theo batch size

| Batch size | Throughput records/s | P95/P99 item latency | Peak bytes | Errors/retries |
| ---: | --- | --- | --- | --- |
| 16 | Đo | Đo | Đo | Đo |
| 64 | Đo | Đo | Đo | Đo |
| 256 | Đo | Đo | Đo | Đo |
| 1024 | Đo | Đo | Đo | Đo |

Bảng là **mẫu thí nghiệm**, không có kết quả cố định. Mỗi size cần cùng logical workload và chính sách flush/in-flight rõ.

### 27.2. Flush theo số item, byte và thời gian

Một policy thường có:

```text
maxItems = B
maxBytes = M
maxWait = D
```

Một batch được gửi khi gặp **một trong các giới hạn**, không nhất thiết luôn chứa đúng \(B\) item. Nếu workload có item lớn nhỏ khác nhau, đo chỉ “batch count” mà bỏ actual bytes/batch có thể gây hiểu sai.

### 27.3. Tách transport batch và CPU tile

Một transport batch có thể chứa 1.000 records, nhưng compute tile phù hợp cache chỉ 128 records. Hai tham số tối ưu **hai tầng khác nhau**.

Nếu cố dùng một `batchSize` cho cả transport, vectorization và DB write, kết quả có thể dao động khó giải thích. Đổi từng chiều có kiểm soát hoặc dùng thiết kế factorial khi thực sự muốn đo tương tác.

## 28. SIMD: kiểm tra cả kết quả và chi phí chuyển layout

SIMD thực hiện cùng phép toán trên nhiều phần tử khi phần cứng/JIT/API hỗ trợ. SoA thường thuận lợi cho việc quét các primitive columns, nhưng:

- Vectorization **không tự xảy ra** với mọi vòng lặp.
- Các điều kiện bounds, branches và aliasing có thể cản trở tối ưu.
- Chuyển từ AoS sang SoA có chi phí.
- Kernel có thể trở nên memory-bandwidth-bound.
- Phép reduction floating-point có thể thay đổi thứ tự cộng.
- Dữ liệu `NaN`, `Infinity`, `-0.0` và overflow có contract riêng.

### 28.1. So sánh đúng semantics

Nếu baseline tính:

```java
for (int i = 0; i < n; i++) {
    total += values[i];
}
```

còn candidate dùng reduction tree khác, hai kết quả `double` có thể khác bitwise dù không có data race.

Tùy miền dữ liệu, chọn:

- **Bitwise reproducibility:** cùng representation bits.
- **Numeric tolerance:** absolute/relative error được chứng minh phù hợp.
- **Exact arithmetic:** dùng integer/decimal/loại tích lũy rộng hơn khi bắt buộc.

Không dùng tolerance lớn chỉ để làm benchmark nhanh hơn được chấp nhận.

### 28.2. Kiểm tra kết quả trên input khó

Test ít nhất:

```text
all zeros
near overflow/underflow
mixed positive/negative
high dynamic range
NaN/Infinity nếu protocol cho phép
length không chia hết cho vector width
empty/tiny arrays
very large arrays
```

Những case cuối mảng thường làm lộ lỗi xử lý remainder/tail loop.

### 28.3. Conversion break-even

Giả sử:

```text
AoS -> SoA conversion: 18 ms
AoS scan:             5 ms/lượt
SoA scan:             2 ms/lượt
```

Chuyển đổi chỉ thắng nếu:

\[
18+2K<5K
\Rightarrow K>6
\]

tức ít nhất **7 lượt scan** theo mô hình. Nếu production chỉ scan một lần, riêng kernel SoA nhanh hơn không đủ để kết luận cần đổi layout.

Đừng xem thời gian conversion là “noise” rồi xóa khỏi end-to-end nếu ứng dụng thực phải trả chi phí ấy.

## 29. ECS, memory locality và tính đúng của ID

Trong Entity–Component–System (ECS), dữ liệu có thể được lưu theo chunk hoặc SoA:

```text
entityIds[]  positionX[]  positionY[]
velocityX[]  velocityY[]
```

Khi so benchmark layout ECS:

1. Dùng **cùng danh sách entity IDs**.
2. Ghi rõ các components được truy cập.
3. Giữ đúng mapping `entityId -> slot/chunk`.
4. Không tính một layout trên 90% entity nhưng layout khác trên 100%.
5. Nếu có swap-remove/sort, đảm bảo mọi cột dùng cùng hoán vị.
6. Kiểm thử snapshot/ownership trước khi chạy nhiều worker.
7. Tách thời gian migration giữa archetype khỏi thời gian hot kernel nếu mục tiêu là kernel.
8. Đưa migration vào end-to-end test nếu đó là một phần workload thật.

### 29.1. Tính xác định của output

Hai layout có thể lưu entity ở thứ tự khác. Nếu API chỉ hứa **tập kết quả theo ID**, nên canonicalize theo ID trước khi so.

Nếu API hứa một order cụ thể, phải kiểm tra order đúng. Không được chọn equality bỏ qua thứ tự chỉ để làm test pass.

### 29.2. Đo locality khác đo thuật toán

Nếu AoS dùng tìm kiếm O(N²), còn SoA dùng index O(N), benchmark không tách được lợi ích của **layout** khỏi lợi ích của **algorithm**.

Để xác định tác động layout, cố gắng giữ thuật toán/semantics và thay riêng representation, hoặc ghi rõ đang đo **tổng thiết kế mới** chứ không quy mọi phần cải thiện cho locality.

## 30. Off-heap, serialization và memory copy

Một pipeline có thể:

```text
Java records
  -> serialize
  -> heap byte[]
  -> copy direct ByteBuffer
  -> I/O
  -> decode
```

Chuyển dữ liệu ra ngoài heap có thể giúp một số đường native I/O, nhưng không tự loại bỏ encode, copy giữa các vùng độc lập, TLS/compression hoặc decode.

Do đó khi benchmark:

- **Allocation:** heap vs direct/native.
- **Preparation:** xây frame, encode, convert.
- **Transport:** I/O calls, bytes transmitted, partial writes.
- **Consumption:** decode, materialize, validation.
- **Lifetime:** buffer retention và native RSS.
- **Retries:** số bytes bị chuyển lại khi lỗi.

Nếu chỉ đo `ByteBuffer.getDouble()` rồi tuyên bố “toàn pipeline zero-copy”, kết luận vượt ngoài dữ liệu.

### 30.1. Memory pressure có thể đổi thứ hạng A/B

Một layout có thể nhanh trong vòng quét vì ít pointer chasing, nhưng giữ thêm nhiều bản snapshot/queue buffers. Dưới tải, nó gây GC/native pressure và P99 tăng.

**Đo memory footprint và concurrency ở cùng mức tải với performance claims.**

## 31. Quy trình đánh giá hiệu năng có thể tái lập

Một quy trình thực tế gồm chín bước.

### Bước 1 — Chốt hợp đồng

- Input, output, correctness và numerical tolerance.
- Workload distribution.
- Metric chính và chiều tốt/xấu.
- SLA/ràng buộc memory.
- Minimum effect size worth implementing.

### Bước 2 — Chọn baseline

Chụp revision/build và cấu hình của **A**; tránh thay logic baseline trong khi so.

### Bước 3 — Cố định dữ liệu

- Seed và generator version.
- Dataset size, hot-key skew, field distribution.
- Cách tái tạo dữ liệu hoặc hash/canonical snapshot.
- Không dùng toàn số 0 nếu production không như vậy.

### Bước 4 — Chọn ranh giới đo

- Micro, meso hay end-to-end?
- Bao gồm/exclude allocation, conversion, I/O, GC, warmup?
- Operation và denominator có giống nhau không?

### Bước 5 — Kiểm soát môi trường

- JVM/JDK/GC/heap flags.
- OS/CPU/resources.
- Background load/cgroup quotas.
- CPU affinity nếu thí nghiệm yêu cầu và môi trường hỗ trợ.
- Đồng hồ đo và profiler overhead.

### Bước 6 — Lập lịch đo

- Warmup.
- A/B order counterbalancing.
- N measurement blocks.
- Số JVM forks.
- Dừng theo rule đã chốt.
- Retry/timeout và failed-run policy.

### Bước 7 — Thu raw samples

Lưu dữ liệu gốc theo `fork/block/order`, correctness outcomes và environment manifest; không chỉ lưu chart đã chọn lọc.

### Bước 8 — Phân tích

- Mean, median, SD/IQR, time-series drift.
- Paired log-ratios nếu thiết kế có cặp hợp lệ.
- CI/uncertainty theo **đơn vị độc lập phù hợp**.
- Effect size vs practical threshold.
- Tail latency và errors nếu liên quan.

### Bước 9 — Xác minh trên workload thật

Nếu candidate đáng triển khai:

- Chạy meso/end-to-end regression.
- Đo P95/P99, throughput, GC/RSS và lỗi.
- Chạy ở nhiều mức concurrency/input size.
- Giữ kết quả có lợi và bất lợi.
- Ghi giới hạn khái quát và điều kiện rollback.

**Cải thiện được chấp nhận khi lợi ích có ý nghĩa và không phá hợp đồng correctness, latency hoặc memory của hệ.**

## 32. Tình huống ra quyết định minh họa

Nhóm thử một phiên bản SoA:

```text
Kernel:
  estimated speedup = 1.12x
  illustrative 95% CI = [1.04x, 1.20x]

Toàn service:
  P50 gần như không đổi
  P99 tăng khi concurrency cao
  Peak memory tăng do conversion buffer

Ngưỡng đã chốt:
  kernel tối thiểu 1.10x
  service P99 không được tăng
```

Đây là **bộ số giả định để tập đọc**, không phải số đo của chương trình ở mục 17.

### 32.1. Kết luận đúng

- Bằng chứng kernel gợi ý SoA nhanh hơn **trung bình** theo mô hình, nhưng cận dưới CI là 1.04x nên **chưa đủ ủng hộ ngưỡng 1.10x**.
- CI ấy còn cần kiểm tra **đơn vị mẫu và độc lập**, nếu chỉ 40 blocks cùng JVM thì chưa đủ để tuyên bố tác động qua nhiều deployments.
- P99 service xấu đi là một **regression cần điều tra**, không được bỏ qua vì microbenchmark thắng.
- Peak memory tăng có thể do giữ cả AoS và SoA trong pipeline; có thể cần xử lý conversion/ownership hoặc bỏ chiến lược đổi layout.

### 32.2. Hướng thí nghiệm tiếp

1. Profile service để biết bottleneck thật.
2. Đo thời gian chuyển layout và số in-flight buffers.
3. Lặp nhiều forks/hosts theo giả thuyết đã chốt.
4. Kiểm tra P99 theo offered load, không chỉ completed throughput.
5. Cân nhắc giữ SoA ở nguồn thay vì convert mỗi request.
6. Thử compute tile/batch riêng, không thay mọi tham số cùng lúc.
7. Chỉ rollout khi correctness và giới hạn latency/memory được giữ.

**Không thể lấy một con số nhanh hơn ở tầng thấp để phủ quyết dữ liệu xấu ở tầng sản phẩm.**

## 33. Mẫu báo cáo benchmark

Một báo cáo ngắn nhưng có thể kiểm toán:

```text
Experiment:
  Tên và mục tiêu rõ ràng

Hypothesis:
  Candidate B giảm metric chính >= X%
  và giữ correctness/SLA.

Workload:
  N, dataset version/seed, input distribution,
  concurrency, request mix.

Environment:
  CPU/OS, JDK build, flags, GC, memory,
  resource quota, background load.

Method:
  micro/meso/end-to-end scope,
  op definition, warmup, forks, blocks,
  order randomization, timeout policy.

Correctness:
  independent oracle / invariants,
  numeric tolerance / byte equality.

Raw results:
  location trong hệ lưu trữ nghiên cứu,
  fork/block/order/timestamps,
  sample values và diagnostics.

Analysis:
  effect size, mean/median/SD/IQR,
  paired comparisons/CI assumptions,
  tail latency/errors/memory.

Limitations:
  điều gì chưa đo, sample independence,
  platform/workload coverage.

Decision:
  ACCEPT / REJECT / INCONCLUSIVE,
  nguyên nhân, bước xác minh,
  rollback/monitoring plan.
```

### 33.1. Bằng chứng là tổ hợp nhiều lớp

Một kết luận đáng tin thường dựa trên:

- **Correctness:** không mất dữ liệu, invariants đúng.
- **Measurement validity:** clock, window, sample units đúng.
- **Statistical evidence:** uncertainty, effect size được trình bày.
- **Causal explanation:** profile hỗ trợ cơ chế cải thiện.
- **External validity:** workload và runtime đại diện.
- **Operational viability:** memory, tail latency, reliability trong giới hạn.

Chỉ một lớp tốt chưa làm các lớp khác tự tốt theo.

## 34. Những sai lầm thường gặp

**1 — Chọn lần chạy nhanh nhất.** Đó là selection bias, không phải typical performance.

**2 — Một phép đo rồi viết “nhanh hơn 30%”.** Chưa biết variability.

**3 — Một triệu iteration được coi là một triệu sample độc lập.** Pseudoreplication làm SE quá nhỏ.

**4 — Chạy toàn A rồi toàn B, bỏ qua thermal/JIT drift.** Thiếu counterbalancing.

**5 — Lấy mean của ratios mà không ghi method.** Ratio không đối xứng; log-ratio có ý nghĩa khác.

**6 — Dùng `A/B` cho throughput như latency mà không đảo chiều.** Nhãn speedup sai.

**7 — CI cắt qua 1 rồi tuyên bố “không có khác biệt”.** Không đủ bằng chứng không đồng nghĩa tương đương.

**8 — Dùng p-value để quyết định thay vì xem effect size/SLA.** Statistical significance không bằng engineering value.

**9 — Tiếp tục chạy đến khi CI vừa đẹp.** Thay đổi coverage khi stopping không có rule đúng.

**10 — Chỉ công bố những case candidate thắng.** Multiple comparisons/selection bias.

**11 — Xóa outlier không có lý do.** Có thể xóa chính GC pause hoặc tail latency thật.

**12 — Chỉ báo median khi P99 xấu.** Che tail của service.

**13 — Lấy trung bình P99 từ nhiều server.** Không tạo P99 của toàn traffic.

**14 — Chỉ ghi request hoàn thành, bỏ timeout.** Coordinated omission và survivorship bias.

**15 — Trộn closed-loop với open-loop load.** Latency/throughput không so được.

**16 — Không warmup JVM khi đo steady state.** Trộn JIT startup.

**17 — Warmup bỏ hết startup dù workload là CLI ngắn.** Đo sai mục tiêu.

**18 — Benchmark kết quả không được sử dụng.** JIT có thể xóa code.

**19 — Cho tất cả input bằng 0.** Workload có thể không đại diện.

**20 — Không lưu seed/generator version.** Khó tái lập input.

**21 — Chỉ lưu mean, không lưu raw windows.** Không kiểm chứng drift/outlier.

**22 — Gộp mọi sample trong một JVM thành bằng chứng đa môi trường.** Không đúng đơn vị suy luận.

**23 — Tin profiler counters hoàn toàn không overhead.** Instrumentation có thể đổi workload.

**24 — Cho rằng SoA luôn nhanh.** Phụ thuộc fields/working set/JIT.

**25 — Chỉ đo kernel, quên cost chuyển AoS→SoA.** Có thể thua end-to-end.

**26 — Đổi thuật toán và layout cùng lúc rồi quy mọi lợi ích cho layout.** Confounding.

**27 — Benchmark 1 worker rồi kết luận cho 32 workers.** Memory bandwidth và contention khác.

**28 — Tăng batch vô hạn để giảm fixed calls.** Chờ gom/P99/memory tăng.

**29 — Dùng `gc.alloc.rate.norm` để phủ định native allocation.** Phạm vi metric không bao phủ mọi native memory.

**30 — Chỉ so hash output mà không kiểm tra correctness.** Collision/canonicalization/semantic mismatch.

**31 — Dùng tolerance rất lớn để chấp nhận sai số SIMD.** Tối ưu nhanh nhưng sai.

**32 — Không xem JDK/GC/CPU/flags khi báo reproducibility.** Thiếu metadata quan trọng.

**33 — Coi một kết quả JMH là SLA production.** Micro vs end-to-end khác.

**34 — Chỉ test dữ liệu nhỏ vừa L1/L2.** Bỏ mất điểm gãy cache/DRAM.

**35 — Gọi “ổn định” vì mean gần nhau trong khi tail và error rate tăng.** Định nghĩa ổn định chưa đầy đủ.

**36 — Tự khẳng định benchmark đủ mạnh khi không có acceptance criterion trước.** Khó đánh giá đủ bằng chứng.

## 35. Bài tập thực hành

### 35.1. Bài 1 — Định nghĩa metric

Một API cập nhật tiến độ 100 record/lần gọi. Có hai báo cáo:

```text
A: 4 ms/request
B: 10 µs/record
```

Hãy đưa cả hai về cùng phạm vi/đơn vị **nếu giả định mỗi request thực sự xử lý đúng 100 record**. Vì sao vẫn cần biết request overhead, concurrency và phân phối records/request trước khi kết luận?

### 35.2. Bài 2 — Mean và median

Sample latency (µs):

```text
100, 102, 101, 99, 198
```

1. Tính mean và median.
2. Giải thích vì sao chúng khác.
3. Tính SD mẫu.
4. Nếu 198 µs là một request thật, có được bỏ nó khỏi end-to-end SLA analysis không?
5. Nếu 198 µs do profiler bị treo, cần chứng cứ gì trước khi loại?

**Gợi ý:** mean là `120 µs`, median là `101 µs`.

### 35.3. Bài 3 — Pseudoreplication

Một measurement window chạy 100.000 operation và trả tổng 15 ms.

1. Đơn vị mẫu thực sự là gì?
2. Có thể tính 150 ns/op không?
3. Có thể kết luận đã có 100.000 observation độc lập không?
4. Đề xuất cách chia windows/forks để đo biến động.
5. Khi nào clock overhead trở nên đáng kể?

### 35.4. Bài 4 — Đọc paired samples

Dữ liệu (µs):

| Cặp | AoS | SoA |
| ---: | ---: | ---: |
| 1 | 110 | 100 |
| 2 | 122 | 113 |
| 3 | 98 | 92 |
| 4 | 140 | 128 |

1. Tính ratio \(A_i/B_i\).
2. Tính log-ratio từng cặp.
3. Tính geometric mean speedup.
4. Giải thích vì sao hai series cùng chậm đi chưa chắc làm ratio thay mạnh.
5. Có được kết luận chắc chắn với n=4 và một fork không?

### 35.5. Bài 5 — Confidence interval và ngưỡng

Kết quả giả định:

```text
Geometric speedup = 1.12x
95% CI = [1.04x, 1.20x]
minimum meaningful speedup = 1.10x
```

1. Có bằng chứng B nhanh hơn theo mô hình không?
2. Cận dưới có đủ vượt 1.10x không?
3. Vì sao không được nói “95% xác suất speedup thực ở đây” theo diễn giải frequentist chuẩn?
4. Nếu các block tương quan, CI có thể sai ở đâu?
5. Nên làm thêm những fork/thí nghiệm nào?

### 35.6. Bài 6 — Chạy Java 17

Với `PerformanceVariabilityDemo`:

1. Biên dịch/chạy theo hướng dẫn.
2. Lưu raw output/seed/JDK flags.
3. Đổi `N` giữa 1024, 16384, 80000.
4. Đổi số warmup windows và quan sát drift.
5. Phân nhóm paired ratios theo thứ tự AB/BA.
6. Chạy các JVM processes độc lập và so hiệu ứng theo process.
7. Giải thích tại sao CI trong cùng JVM không đủ làm CI production.

### 35.7. Bài 7 — JMH và scope

Với `LayoutJmh`:

1. Nêu dependency cần có để compile benchmark.
2. Mỗi operation đang đo gì?
3. `@Setup(Level.Trial)` loại chi phí nào khỏi timing?
4. Nếu production luôn convert AoS sang SoA mỗi request, nên đo thêm gì?
5. Vì sao `@Fork(3)` chưa đủ chứng minh kết quả trên mọi CPU?

### 35.8. Bài 8 — Tail latency và coordinated omission

Load generator chỉ gửi request sau khi nhận response trước. Server chậm lại trong 2 giây.

1. Generator có thể gửi ít request hơn trong thời gian nghẽn không?
2. Phân phối latency đo được có thể bỏ sót điều gì?
3. Một open-loop test khác ở chỗ nào?
4. Nếu hệ trả timeout thay vì response thành công, cần báo thêm gì?
5. Vì sao P99 cần sample và arrival model được mô tả?

### 35.9. Bài 9 — Batch size

Thử batch sizes 16, 64, 256, 1024.

1. Chọn metric throughput, P99 per item và peak memory.
2. Mô tả ảnh hưởng batch fill wait.
3. Nếu item sizes biến động, vì sao cần maxBytes?
4. Khi nhiều batches in-flight, peak memory có thể tăng như thế nào?
5. Tại sao compute tile không nhất thiết bằng transport batch size?

### 35.10. Bài 10 — Floating-point và SIMD

Một reduction dùng:

```text
[1e16, -1e16, 1.0]
```

1. Tính hai cách group.
2. Xác định bitwise và tolerance contract.
3. Cố định chunk boundaries/reduction tree.
4. Đổi số worker mà không đổi cây reduction.
5. Nếu SIMD làm nhanh nhưng sai khác ngoài tolerance, có chấp nhận không?

### 35.11. Bài 11 — ECS locality

Một ECS lưu 1 triệu entity. Một kernel chỉ cần Position và Velocity.

1. So AoS, SoA và chunked archetype.
2. Giữ cùng entity IDs và output semantics.
3. Đo riêng hot loop và entity migration.
4. Test ID-to-slot sau swap-remove/sort.
5. Đề xuất metrics cache misses/record và memory per entity.

### 35.12. Bài 12 — GC và RSS

Một tối ưu chuyển dữ liệu từ object graph sang direct buffers. Heap allocation giảm nhưng RSS tăng.

1. Vì sao hai quan sát không mâu thuẫn?
2. Những bản copy trung gian nào có thể vẫn còn?
3. Đo peak direct/native memory thế nào theo tool thích hợp?
4. Vì sao không dùng heap-only metrics để kết luận RAM đã giảm?
5. Thí nghiệm end-to-end nào kiểm tra P99 và memory budget?

### 35.13. Bài 13 — Tạo experiment manifest

Tạo một manifest chứa:

- Code revision.
- Seed và dataset/generator version.
- JDK/flags/GC/CPU/OS.
- Workload scope và operation.
- Warmup/fork/block/order.
- Raw samples và failure policy.
- Correctness oracle.
- Primary metric và acceptance criterion.
- Giới hạn của thí nghiệm.

Giải thích trường nào cần để **người khác tái chạy** và trường nào cần để **đánh giá khả năng khái quát**.

### 35.14. Bài 14 — Chốt quyết định triển khai

Một candidate:

```text
Kernel throughput: +25%
Service throughput: +2%
Service P99 latency: +30% (xấu hơn)
Heap allocation: -20%
Peak RSS: +40%
```

1. Có đủ cơ sở để triển khai ngay không?
2. Metric nào đụng SLA?
3. Nguyên nhân nào cần profile tiếp?
4. Nếu có thể giữ SoA ở nguồn, cần đo lại phạm vi nào?
5. Viết quyết định `ACCEPT`, `REJECT` hoặc `INCONCLUSIVE` với điều kiện đo tiếp.

## 36. Câu hỏi tự kiểm tra

1. Một phép đo nhanh nhất có đại diện typical performance không?
2. Vì sao các lần đo cùng JVM có thể tương quan?
3. Đơn vị operation khác đơn vị statistical observation ở đâu?
4. Biến động workload khác measurement noise thế nào?
5. Bias khác variance ở điểm nào?
6. Trung bình khác median trong diễn giải latency ra sao?
7. SD và SE phản ánh hai thứ gì?
8. Tại sao CV không phù hợp khi mean gần 0?
9. Percentile calculation có thể khác giữa thư viện thế nào?
10. Vì sao P99 cần đủ tail observations?
11. Confidence interval của mean có phải khoảng chứa 95% sample không?
12. Khi nào CI của paired log-speedup có thể quá lạc quan?
13. Vì sao thiết kế AB/BA giúp giảm order bias?
14. Một cặp A/B đúng phải giống nhau ở những yếu tố nào?
15. Với latency thấp hơn tốt hơn, speedup A/B lớn hơn 1 nghĩa là gì?
16. Với throughput cao hơn tốt hơn, công thức ratio đổi thế nào?
17. Tại sao dùng geometric mean speedup qua paired ratios?
18. Nếu CI nằm hoàn toàn trên 1 nhưng dưới ngưỡng thực tiễn, kết luận gì?
19. Nếu CI cắt qua 1, có chứng minh hai variant bằng nhau không?
20. Statistical significance khác engineering significance thế nào?
21. Multiple comparisons có thể làm kết luận sai ra sao?
22. Vì sao chạy đến khi p-value nhỏ rồi dừng có thể sai?
23. Coordinated omission xuất hiện trong loại load generator nào?
24. Timeout/error rates cần được báo cùng P99 vì sao?
25. Tại sao không thể lấy trung bình P99 của các server?
26. Warmup có phù hợp khi đo CLI cold start không?
27. Vì sao JIT có thể loại bỏ dead code trong microbenchmark?
28. `volatile` sink có bảo đảm benchmark hoàn toàn đúng không?
29. `@Setup(Level.Trial)` loại chi phí gì khỏi JMH timing?
30. JMH fork giải quyết được những dạng biến động nào?
31. Một fork có 1 triệu iteration có phải 1 triệu trial độc lập không?
32. SoA có cần nhanh hơn AoS với mọi access pattern không?
33. Chi phí conversion ảnh hưởng break-even thế nào?
34. SIMD có thể thay đổi floating-point reduction order không?
35. Batch lớn có thể tăng throughput và P99 cùng lúc không?
36. False sharing khác data race thế nào?
37. Vì sao direct buffer không đồng nghĩa không có copy?
38. SoA/ECS cần kiểm thử invariant nào khi sort/swap-remove?
39. Nếu kernel nhanh hơn nhưng service P99 xấu đi, nên làm gì?
40. Metrics native memory có thể thiếu gì nếu chỉ nhìn heap GC?
41. Một experiment manifest cần thông tin gì để chạy lại?
42. Khi nào cần phân tích theo fork thay vì gộp windows?
43. Outlier có phải luôn là sample đo sai không?
44. Profiling overhead ảnh hưởng kết quả thế nào?
45. Một conclusion nên có effect size, uncertainty và caveat gì?
46. Tại sao một chương trình có thể deterministic nhưng benchmark vẫn biến động?
47. Sự khác biệt giữa repeatability và reproducibility là gì?
48. Vì sao benchmark accuracy phụ thuộc hợp đồng correctness?

## 37. Tổng kết

**Đánh giá độ biến động, độ tin cậy và khả năng tái lập** là bước quyết định biến một phép đo thành bằng chứng kỹ thuật. Một con số `ns/op` hoặc `records/s` không đủ nếu không biết operation là gì, mẫu được lấy thế nào, JVM đã warmup hay chưa, những lần đo có độc lập không, môi trường thay đổi ra sao và ứng dụng có giữ đúng kết quả hay không.

Hãy định nghĩa **workload và correctness**, thu các **measurement windows** có cấu trúc, dùng **paired A/B comparisons** khi thích hợp, phân tích mean/median/SD/IQR và log-speedup, rồi công bố confidence interval **cùng giả định**. Tách hiệu ứng **trong một JVM** với biến thiên **giữa forks/máy**; xem time series, tail latency, timeout/error rate, GC, RSS và bottleneck trước khi kết luận. Giữ raw samples, seed, code revision, JDK/CPU/flags và experiment manifest để có thể tái lập.

Trong **DATA_ORIENTED_PROGRAMMING**, AoS/SoA, ECS, batching, SIMD và off-heap đều là các lựa chọn thiết kế có đánh đổi. Chúng chỉ là tối ưu thật sự khi **giải quyết đúng workload, không đổi ngữ nghĩa, không phá memory/latency budget và lợi ích vẫn đứng vững qua các phép đo lặp được thiết kế đúng**. Một báo cáo hiệu năng tốt không chỉ nói **phương án nào nhanh hơn**, mà còn nói **nhanh hơn bao nhiêu, độ chắc chắn đến đâu, trong điều kiện nào, và người khác có thể kiểm chứng bằng cách nào**.
