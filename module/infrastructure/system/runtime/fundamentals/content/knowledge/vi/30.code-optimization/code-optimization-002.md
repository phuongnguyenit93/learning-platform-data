# Phát hiện đoạn mã được thực thi thường xuyên

Trong một chương trình lớn, không phải mọi hàm hoặc đoạn lệnh đều chạy với tần suất như nhau. Một số đường thực thi chỉ xuất hiện khi khởi động hoặc xử lý tình huống hiếm; những đường khác được chạy hàng nghìn hoặc hàng triệu lần trong một workload. Các đoạn được thực thi lặp lại thường xuyên có thể ảnh hưởng lớn tới tổng thời gian CPU, độ trễ và mức tiêu thụ tài nguyên. Tuy nhiên, tần suất cao tự nó chưa chứng minh một đoạn mã là bottleneck: một hàm rất nhỏ có thể được gọi nhiều lần nhưng chỉ chiếm ít thời gian, trong khi một thao tác hiếm nhưng rất đắt có thể làm chậm một request quan trọng.

Bài thuộc chương **Tối ưu mã** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích cách phát hiện hot code/hot path bằng workload đại diện, profiling, sampling, instrumentation và dữ liệu thực thi; cách đọc số lần gọi, thời gian inclusive/exclusive và flame graph; đồng thời chỉ ra cách phân biệt đoạn chạy thường xuyên với đoạn thực sự chi phối hiệu năng.

Sau bài học, bạn có thể:

- Giải thích hot code, hot function, hot loop và hot path.
- Phân biệt tần suất thực thi với tổng chi phí và mức độ ảnh hưởng tới latency.
- Chọn workload và kịch bản đo đại diện.
- Phân biệt sampling profiler, instrumentation profiler, tracing và code coverage.
- Đọc call count, sample count, inclusive time, exclusive time và flame graph.
- Nhận diện CPU-bound, I/O-bound, lock contention và chi phí do cấp phát bộ nhớ.
- Hiểu overhead, sai lệch và giới hạn của từng cách đo.
- Tìm hot path trong chương trình đa luồng hoặc runtime có JIT.
- Lập thứ tự ưu tiên tối ưu dựa trên dữ liệu và kiểm chứng kết quả sau thay đổi.

## 1. Hot code và hot path là gì?

**Hot code** là phần mã được thực thi thường xuyên hoặc tiêu thụ tỷ lệ đáng kể tài nguyên trong workload đang xét. **Hot path** là đường đi qua nhiều thao tác mà chương trình thường xuyên sử dụng để hoàn thành một công việc quan trọng.

Các khái niệm liên quan:

- **Hot function:** hàm hoặc routine được gọi nhiều lần hoặc chiếm nhiều thời gian.
- **Hot loop:** vòng lặp chạy nhiều iteration hoặc tiêu thụ phần lớn thời gian trong một tác vụ.
- **Hot basic block:** đoạn lệnh liên tục không có nhánh rẽ vào giữa, được thực thi với tần suất cao.
- **Hot path:** chuỗi thao tác thường xuyên xảy ra trong một kịch bản, có thể đi qua nhiều module.
- **Hot data path:** đường xử lý dữ liệu thường gặp, ví dụ parse, transform, filter và serialize.

“Hot” luôn gắn với workload và môi trường cụ thể. Một đoạn mã nóng trong batch processing có thể không nóng trong ứng dụng tương tác; đường xử lý nóng ở giờ cao điểm có thể khác lúc tải thấp.

### 1.1. Tần suất không đồng nghĩa chi phí

Giả sử hai đoạn mã có số liệu:

| Đoạn mã | Số lần chạy | Thời gian trung bình mỗi lần | Tổng thời gian ước tính |
|---|---:|---:|---:|
| A | 1.000.000 | 2 microsecond | 2 giây |
| B | 100 | 15 millisecond | 1,5 giây |

A chạy thường xuyên hơn rất nhiều và chiếm tổng thời gian lớn hơn một chút. Nhưng B có thể gây ra độ trễ lớn cho từng request đi qua nó. Nếu mục tiêu là throughput tổng thể, A có thể đáng xem trước; nếu mục tiêu là latency của một request đặc biệt, B có thể quan trọng hơn.

Tổng chi phí có thể được ước lượng bằng:

\[
\text{Tổng chi phí} \approx \text{Số lần thực thi} \times \text{Chi phí trung bình mỗi lần}
\]

Đây là phép xấp xỉ. Với concurrency, cache, batching và overlap I/O, không thể luôn cộng thời gian từng hàm để suy ra thời gian thực của toàn hệ thống.

### 1.2. Hot path phụ thuộc câu hỏi tối ưu

Trước khi profiling, hãy xác định mục tiêu:

- Tăng throughput: tìm phần chiếm nhiều CPU hoặc giới hạn số operation hoàn tất.
- Giảm latency: tìm đoạn nằm trên critical path của request.
- Giảm CPU: tìm phần có CPU time lớn hoặc nhiều instruction.
- Giảm memory pressure: tìm allocation rate, object churn và dữ liệu được giữ lâu.
- Giảm tail latency: tìm contention, pause, queueing và thao tác chậm bất thường.
- Giảm năng lượng: tìm hoạt động CPU/I/O không cần thiết và thời gian idle bị phá vỡ.

Một đoạn có call count cao chưa chắc liên quan tới mục tiêu đang cần cải thiện.

## 2. Vì sao cần đo trước khi tối ưu?

Trong chương trình thực tế, thời gian có thể nằm ở nhiều nơi:

- Tính toán trong CPU.
- Chờ đọc/ghi file hoặc mạng.
- Chờ lock hoặc tài nguyên dùng chung.
- Cấp phát và thu hồi bộ nhớ.
- Copy, encode/decode hoặc parse dữ liệu.
- Scheduler, context switch hoặc queue.
- Runtime pause, JIT compilation hoặc garbage collection.

Quan sát mã nguồn thường không đủ để biết phần nào chiếm nhiều thời gian trong workload thật. Một đoạn nhìn phức tạp có thể hiếm khi chạy; một thao tác ngắn trong vòng lặp có thể tạo ra chi phí lớn vì được lặp lại liên tục.

### 2.1. Tối ưu theo cảm giác dễ sai

Các giả định thường gặp:

- Vòng lặp dài nhất chắc chắn là bottleneck.
- Hàm có nhiều dòng code chắc chắn tốn thời gian.
- Một lần gọi API hệ thống luôn đắt hơn phép tính trong bộ nhớ.
- Hàm được gọi nhiều nhất chắc chắn chiếm CPU nhiều nhất.
- Đổi thuật toán nhìn có vẻ nhanh hơn chắc chắn cải thiện end-to-end latency.

Profiling giúp thay giả định bằng bằng chứng. Nó không tự quyết định cách sửa, nhưng chỉ ra nơi cần điều tra sâu hơn.

### 2.2. Đo baseline

Trước thay đổi, cần lưu baseline có thể so sánh:

- Workload và input.
- Phiên bản binary/configuration.
- Môi trường phần cứng và hệ điều hành.
- Số worker/thread và concurrency.
- Warm-up state nếu runtime có JIT hoặc cache.
- Throughput, latency percentiles và resource usage.
- Profile hoặc trace cần thiết.

Nếu không giữ điều kiện đo, chênh lệch sau tối ưu có thể đến từ input, tải, cache hoặc môi trường chứ không phải code change.

## 3. Chọn workload đại diện

Profiler chỉ mô tả những gì được thực thi trong thời gian quan sát. Nếu workload không đại diện, kết luận về hot code cũng có thể sai.

### 3.1. Những loại workload cần cân nhắc

- **Typical workload:** hoạt động phổ biến trong điều kiện thường ngày.
- **Peak workload:** tải cao hoặc số request đồng thời lớn.
- **Large-input workload:** dữ liệu lớn, nhiều record hoặc file lớn.
- **Small-input/high-frequency workload:** nhiều thao tác nhỏ lặp lại.
- **Cold-start workload:** process vừa khởi động, cache còn lạnh.
- **Warm workload:** cache, connection pool hoặc JIT đã ổn định.
- **Error/recovery workload:** retry, timeout, reconnect hoặc fallback.
- **Long-running workload:** process chạy đủ lâu để thấy memory growth và periodic work.

Không cần mọi bài đo đều bao phủ mọi trường hợp. Chọn kịch bản phù hợp với mục tiêu và ghi rõ phạm vi kết luận.

### 3.2. Tránh workload giả tạo

Microbenchmark cô lập một hàm có thể hữu ích để so sánh hai cách triển khai, nhưng nó có thể bỏ qua:

- Chi phí gọi qua nhiều lớp.
- Cache và locality của dữ liệu.
- Allocation và garbage collection.
- Contention giữa các worker.
- I/O và queueing.
- Tương tác với các dependency.

Hãy dùng microbenchmark để trả lời câu hỏi hẹp, rồi xác nhận bằng workload tích hợp gần thực tế.

### 3.3. Đủ thời gian và đủ mẫu

Một lần chạy ngắn có thể không đủ để quan sát:

- Code path hiếm.
- JIT tiering hoặc warm-up.
- Periodic background task.
- Garbage collection.
- Cache eviction.
- Tải biến động theo thời gian.

Thời lượng đo cần đủ để thu được số mẫu có ý nghĩa, nhưng không nên kéo dài hơn mức cần thiết nếu profiler tạo overhead đáng kể.

## 4. Các cách phát hiện đoạn mã thường xuyên được thực thi

Có nhiều cách thu thập thông tin thực thi. Mỗi cách trả lời một loại câu hỏi và có chi phí đo khác nhau.

| Cách đo | Dữ liệu chính | Phù hợp khi |
|---|---|---|
| Sampling profiler | Mẫu stack hoặc instruction tại các thời điểm lấy mẫu | Tìm phần tiêu thụ CPU/thời gian trong workload |
| Instrumentation profiler | Số lần gọi, thời gian vào/ra, branch hoặc block count | Cần count chính xác hơn trong phạm vi được instrument |
| Runtime counters | Counter do runtime hoặc ứng dụng cung cấp | Theo dõi allocation, GC, JIT, task, queue hoặc operation |
| Tracing | Timeline/span của một operation hoặc request | Tìm latency, dependency và critical path |
| Hardware performance counters | CPU cycles, instructions, cache miss, branch miss và sự kiện phần cứng khác | Phân tích nguyên nhân ở tầng CPU/memory |
| Coverage | Mã đã được thực thi hay chưa | Xác nhận độ phủ test, không đo trực tiếp chi phí |

Một hệ thống có thể kết hợp nhiều phương pháp: sampling để tìm vùng nóng, tracing để hiểu đường đi của request, rồi instrumentation để đếm chính xác một đoạn nghi vấn.

## 5. Sampling profiler

**Sampling profiler** lấy mẫu trạng thái thực thi theo chu kỳ hoặc khi một sự kiện xảy ra. Mẫu có thể ghi lại instruction pointer, call stack, thread, process và một số metadata. Sau khi thu đủ mẫu, công cụ tổng hợp nơi CPU dành nhiều thời gian.

### 5.1. Cách hoạt động khái quát

~~~mermaid
flowchart TD
    A["Chương trình chạy workload"] --> B["Profiler lấy mẫu theo chu kỳ/sự kiện"]
    B --> C["Ghi instruction và call stack"]
    C --> D["Tổng hợp mẫu theo function/module/thread"]
    D --> E["Bảng hot functions / call tree"]
    D --> F["Flame graph"]
    E --> G["Chọn vùng cần điều tra"]
    F --> G
~~~

Ví dụ, profiler lấy mẫu mỗi vài millisecond. Nếu một hàm xuất hiện trong nhiều mẫu CPU, nhiều khả năng CPU dành đáng kể thời gian trong hàm đó hoặc các hàm được nó gọi.

### 5.2. Sample count là ước lượng

Sampling không đếm mọi lần gọi. Một hàm chạy hàng triệu lần nhưng mỗi lần rất ngắn có thể không xuất hiện nhiều trong mẫu. Một hàm ít lần gọi nhưng mỗi lần chiếm CPU lâu có thể xuất hiện nổi bật.

Sample count thường là ước lượng tỷ lệ thời gian CPU trong khoảng đo, không phải số invocation chính xác.

### 5.3. Sampling period và độ phân giải

- Lấy mẫu dày hơn có thể phát hiện đoạn ngắn tốt hơn nhưng tăng overhead và dữ liệu.
- Lấy mẫu thưa hơn giảm overhead nhưng có thể bỏ sót hoạt động ngắn hoặc hiếm.
- Lấy mẫu theo timer có thể đồng bộ với pattern định kỳ và tạo sai lệch.
- Sampling dựa trên hardware event có thể phù hợp câu hỏi về cycles/cache/branch, nhưng phụ thuộc CPU và OS.

Khi một hàm chỉ xuất hiện trong vài mẫu, không nên kết luận quá mạnh. Hãy tăng thời gian quan sát hoặc dùng phương pháp khác để xác nhận.

### 5.4. Sampling CPU không đo đầy đủ thời gian chờ

Một thread đang chờ network, disk hoặc lock có thể không tiêu thụ CPU nên không xuất hiện nổi bật trong CPU profile. Nếu mục tiêu là latency, cần wall-clock profiling, tracing hoặc đo thời gian chờ/queue riêng.

## 6. Instrumentation profiler và bộ đếm thực thi

**Instrumentation** chèn hoặc gắn mã đo tại function, block hoặc event cần quan sát. Mỗi lần đi qua điểm đo, hệ thống có thể tăng counter, ghi timestamp hoặc cập nhật histogram.

### 6.1. Đếm số lần gọi

Mã giả:

~~~text
function process_record(record):
    counter.process_record_calls += 1
    ...
~~~

Counter cho biết số lần đi qua điểm đo trong phạm vi quan sát. Nếu nhiều thread cùng cập nhật một counter, cần cơ chế đồng bộ hoặc counter per-thread; atomic increment có thể tạo contention và ảnh hưởng kết quả.

### 6.2. Đo thời gian mỗi lần gọi

~~~text
function process_record(record):
    start = monotonic_clock()
    result = do_processing(record)
    duration = monotonic_clock() - start
    histogram.process_record_duration.observe(duration)
    return result
~~~

Đây là mã giả. Đồng hồ monotonic phù hợp để đo khoảng thời gian vì không bị nhảy lùi/tiến do chỉnh đồng hồ hệ thống. Đo từng lần gọi có thể tốn chi phí đáng kể; có thể dùng sampling, histogram hoặc aggregation theo batch.

### 6.3. Function count và basic-block count

Function count cho biết số lần hàm được gọi. Basic-block count cho biết tần suất một block hoặc nhánh cụ thể được thực thi. Hai loại dữ liệu giúp trả lời các câu hỏi khác nhau:

- Hàm có được gọi quá nhiều lần không?
- Nhánh nào thường được chọn?
- Vòng lặp trung bình chạy bao nhiêu iteration?
- Một fallback path có đang xảy ra thường xuyên hơn dự kiến không?

Instrumentation ở mức block thường có chi phí và độ phức tạp cao hơn. Chỉ instrument sâu khi câu hỏi cần độ phân giải đó.

### 6.4. Overhead của instrumentation

Đo timestamp, ghi log hoặc tăng counter trong đường nóng có thể tự làm thay đổi đường nóng. Hãy:

- Dùng counter nhẹ và cập nhật theo batch/per-thread khi phù hợp.
- Tránh ghi log cho mỗi iteration.
- Sampling instrumentation nếu số sự kiện rất lớn.
- So sánh kết quả có và không bật instrumentation.
- Giới hạn phạm vi và thời gian thu thập.

## 7. Runtime counters và telemetry

Runtime có thể cung cấp counter về hoạt động nội bộ mà profiler CPU không giải thích đầy đủ.

Ví dụ:

- Số lần cấp phát và tổng byte được cấp phát.
- Allocation rate và object lifetime.
- Số lần garbage collection và thời gian pause.
- Số lần JIT compilation hoặc code tier transition.
- Số task được enqueue, hoàn tất hoặc chờ.
- Số thread đang chạy, blocked hoặc runnable.
- Queue depth và thời gian chờ.
- Cache hit/miss và eviction.

Các counter này có thể cho biết một hot path gây áp lực tài nguyên nào, hoặc runtime đang tiêu tốn công sức ở một hoạt động nền.

### 7.1. Đếm allocation khác đếm CPU

Một hàm có thể không chiếm nhiều CPU trong profile nhưng tạo rất nhiều object ngắn hạn. Hệ quả có thể xuất hiện sau đó ở garbage collection hoặc allocator contention. Vì vậy, khi nghi ngờ memory pressure, cần xem allocation profile và object lifetime bên cạnh CPU profile.

### 7.2. JIT và tiered execution

Trong runtime có JIT, cùng một function có thể được thực thi ở nhiều dạng code theo thời gian: interpreter, baseline code hoặc optimized code. Warm-up và tier transition có thể làm profile của giai đoạn đầu khác giai đoạn ổn định.

Khi đo, cần ghi rõ:

- Profile có bao gồm startup/warm-up không?
- Code đã đạt tier tối ưu chưa?
- Có compilation activity trong khoảng đo không?
- Workload có thay đổi shape khiến runtime deoptimize hoặc compile lại không?

Đây là đặc điểm của một số runtime, không phải điều kiện bắt buộc của mọi chương trình.

## 8. Tracing: nhìn đường đi của một operation

**Tracing** ghi nhận các sự kiện hoặc span có thời điểm bắt đầu/kết thúc để mô tả một operation đi qua những thành phần nào và mất thời gian ở đâu.

Tracing đặc biệt hữu ích khi:

- Request đi qua nhiều service.
- Task bị chia thành nhiều bước bất đồng bộ.
- Latency chủ yếu là chờ I/O hoặc queue.
- Cần biết một request cụ thể đi qua nhánh nào.
- Cần tìm critical path trong các tác vụ song song.

### 8.1. Span và timeline

~~~text
Request
  ├─ Parse input             2 ms
  ├─ Read database          18 ms
  ├─ Fetch remote metadata  70 ms
  └─ Serialize response      4 ms
Total                        94 ms
~~~

Trong ví dụ này, fetch remote metadata chiếm phần lớn thời gian. Nếu mục tiêu là giảm latency, đó có thể là nơi cần điều tra trước, dù số lần gọi hàm serialize có thể cao hơn.

### 8.2. Trace và profile bổ sung nhau

- Trace cho biết một operation mất bao lâu ở từng bước và phụ thuộc nào nằm trên critical path.
- CPU profile cho biết CPU đã dành thời gian ở function/module nào trong khoảng đo.
- Allocation profile cho biết nơi tạo nhiều object/byte.
- Queue metrics cho biết thời gian chờ trước khi worker bắt đầu xử lý.

Trace có thể chỉ ra bước remote call chậm; profile CPU có thể cho thấy process gần như không dùng CPU trong lúc đó. Điều này giúp phân biệt bottleneck CPU với bottleneck dependency.

### 8.3. Sampling trace

Tracing toàn bộ request có thể tốn dung lượng và overhead. Hệ thống có thể lấy mẫu theo tỷ lệ, ưu tiên lỗi hoặc latency cao, hoặc dùng head/tail sampling. Nếu trace bị sampling, cần lưu ý rằng không thấy trace không có nghĩa operation không xảy ra.

## 9. Code coverage không phải profiling

Coverage cho biết một dòng, branch hoặc function có được thực thi trong test hay không. Nó hữu ích để đánh giá độ phủ, nhưng không cho biết đoạn mã được chạy bao nhiêu lần hoặc mất bao lâu.

| Công cụ/dữ liệu | Trả lời |
|---|---|
| Line/function coverage | Đoạn mã có được chạy ít nhất một lần không? |
| Branch coverage | Các nhánh đã được đi qua chưa? |
| Call counter | Điểm đo được đi qua bao nhiêu lần? |
| Sampling profile | CPU dành tỷ lệ thời gian nào ở vùng mã? |
| Wall-clock trace | Operation chờ/mất thời gian ở bước nào? |

Một dòng code có coverage 100% nhưng chỉ chạy một lần trong startup. Một dòng khác có coverage 100% và chạy hàng triệu lần trong hot loop. Coverage không phân biệt hai trường hợp đó.

## 10. Đọc call count, time và cost

Khi đọc profile, không nên chỉ sắp xếp theo một cột.

### 10.1. Call count

Call count là số lần một function hoặc điểm đo được thực thi. Nó giúp phát hiện:

- Hàm được gọi trong loop ngoài dự kiến.
- Một phép tính có thể được tính lại nhiều lần.
- Một lookup hoặc parse nhỏ bị lặp.
- Callback/event được phát nhiều hơn dự kiến.
- Một retry hoặc polling loop chạy quá thường xuyên.

Call count không cho biết mỗi lần gọi đắt đến đâu.

### 10.2. Self time và inclusive time

- **Self time (exclusive time):** thời gian được quy cho chính hàm, không tính thời gian ở các hàm con.
- **Inclusive time:** thời gian của hàm cộng thời gian trong các hàm con được gọi từ nó.

Ví dụ:

~~~text
handle_request        inclusive 100 ms
  parse_input         inclusive  10 ms
    decode_text       self        7 ms
  query_database      inclusive  70 ms
    wait_for_socket   self       65 ms
  build_response      self       20 ms
~~~

handle_request có inclusive time lớn vì nó bao gồm các bước con. Nếu cộng inclusive time của cha và con, sẽ đếm trùng. Khi tổng hợp profile, cần biết công cụ hiển thị self hay inclusive.

### 10.3. Tổng thời gian và thời gian trung bình

Với function được gọi nhiều lần, xem cả:

- Invocation count.
- Total/self time.
- Average time.
- Percentile nếu có histogram.
- Variance hoặc độ phân tán.

Average có thể che giấu tail latency. Một function thường chạy nhanh nhưng thỉnh thoảng bị block rất lâu có thể không nổi bật ở average nhưng ảnh hưởng p99.

### 10.4. CPU time và wall-clock time

- **CPU time:** thời gian CPU thực sự chạy code của thread/process.
- **Wall-clock time:** thời gian thực trôi qua từ lúc bắt đầu tới lúc kết thúc, bao gồm chờ và bị scheduler trì hoãn.

Nếu wall-clock lớn nhưng CPU time nhỏ, hãy kiểm tra I/O, lock, queue, scheduler và dependency. Nếu cả hai đều lớn, có thể có tính toán CPU nặng hoặc nhiều CPU work đồng thời.

## 11. Flame graph và call tree

Flame graph là cách trực quan hóa các stack sample. Mỗi khung thường đại diện một function; chiều ngang thể hiện tỷ lệ mẫu hoặc trọng số; chiều dọc biểu diễn stack/call hierarchy. Ý nghĩa chính xác tùy loại flame graph và công cụ tạo.

### 11.1. Cách đọc cơ bản

- Khung rộng thường có nhiều sample hơn trong profile đang xem.
- Khung hẹp có ít sample hơn.
- Khung nằm phía trên là caller/callee theo hướng stack của biểu đồ; cần kiểm tra quy ước của công cụ.
- Nhánh rộng giúp tìm vùng chiếm nhiều CPU.
- Chọn một khung có thể lọc hoặc mở rộng stack liên quan.

Chiều ngang thường không biểu diễn thời gian chạy tuần tự từ trái sang phải. Nó biểu diễn trọng số hoặc tập mẫu được sắp xếp theo stack.

### 11.2. Flame graph không phải timeline

Flame graph giúp thấy tỷ lệ và cấu trúc stack, nhưng không nhất thiết cho biết thứ tự sự kiện theo thời gian. Muốn biết request chờ trước hay sau một thao tác, dùng trace/timeline.

### 11.3. Call tree

Call tree nhóm dữ liệu theo quan hệ caller/callee. Nó hữu ích để tìm:

- Caller nào gọi một hàm quá nhiều.
- Một hàm nóng do nhiều caller hay một caller duy nhất.
- Chi phí nằm trong hàm hay ở các hàm con.
- Đường gọi nào nên được điều tra trước.

## 12. Phân biệt CPU-bound, I/O-bound và contention

Hot code không phải lúc nào cũng là CPU hot code.

| Dấu hiệu | Khả năng | Dữ liệu nên xem |
|---|---|---|
| CPU utilization cao, CPU samples tập trung ở một số hàm | CPU-bound | CPU profile, cycles, instructions |
| Wall time cao, CPU time thấp | I/O-bound hoặc chờ | Trace, I/O latency, wait state |
| Nhiều thread chờ cùng lock | Lock contention | Lock profile, blocked time, wait graph |
| Queue depth tăng, worker idle hoặc bận không đều | Queue/scheduler bottleneck | Queue latency, runnable/blocked threads |
| Allocation rate cao, GC pause tăng | Memory/allocation pressure | Allocation profile, GC counters |
| Cache miss/branch miss cao | Memory hierarchy hoặc branch behavior | Hardware counters |

### 12.1. Hàm chờ có thể xuất hiện trong wall-clock profile

Một hàm chờ socket có thể chiếm nhiều wall-clock time nhưng không tiêu thụ CPU trong phần lớn thời gian. Nếu tối ưu vòng lặp CPU ở nơi khác, request vẫn chậm vì phụ thuộc mạng chưa thay đổi.

### 12.2. Lock contention làm thay đổi chi phí

Một critical section có thể rất ngắn khi chạy đơn luồng nhưng gây chờ lâu khi nhiều worker cùng tranh lock. Cần đo dưới concurrency đại diện, không chỉ benchmark một thread.

### 12.3. Queueing có thể tạo latency lớn trước khi code bắt đầu

Nếu task nằm lâu trong queue, function xử lý có thể nhanh nhưng request vẫn chậm. Cần đo enqueue time, dequeue time và execution time riêng.

## 13. Phát hiện hot loop và công việc lặp thừa

Một hot loop thường thực hiện cùng nhóm thao tác nhiều lần. Điều cần tìm không chỉ là số iteration, mà còn là công việc được lặp bên trong.

Ví dụ mã giả:

~~~text
for each item in items:
    config = load_config()
    rule = parse_rule(config)
    result = apply_rule(item, rule)
~~~

Nếu config và rule không đổi theo item, việc load/parse bên trong loop có thể là công việc lặp thừa. Nhưng cần xác nhận semantics: config có thể thay đổi, load có side effect hoặc parse có thể phụ thuộc item trong một số hệ thống.

### 13.1. Dấu hiệu cần điều tra

- Một hàm nhỏ có call count gần bằng số item nhân với số bước.
- Cùng một dữ liệu được parse/convert lặp lại.
- Lookup tuyến tính được thực hiện cho mỗi phần tử.
- Tạo object tạm trong mỗi iteration.
- Tính toán không phụ thuộc iteration nhưng nằm trong loop.
- Một nhánh fallback hiếm theo thiết kế lại xảy ra ở phần lớn input.

### 13.2. Xác định số iteration

Có thể đo:

- Số lần vào loop.
- Tổng iteration.
- Phân phối iteration trên mỗi request.
- Số lần chạy từng branch.
- Thời gian trung bình và percentile mỗi iteration.

Counter cần tránh gây contention. Có thể đếm theo thread rồi tổng hợp sau nếu mục tiêu không yêu cầu quan sát tức thời.

## 14. Hot path trong chương trình đa luồng

Trong chương trình đa luồng, dữ liệu tổng hợp có thể che giấu khác biệt giữa các thread.

Ví dụ:

- Một worker xử lý phần lớn request.
- Một thread bị lock contention.
- Một CPU core bị bão hòa trong khi core khác rảnh.
- Một nhóm thread bị block chờ cùng dependency.
- Một queue có consumer chậm hơn producer.

### 14.1. Xem theo process, thread và core

Khi có thể, profile nên cho biết:

- Process/module.
- Thread hoặc task.
- CPU core.
- Call stack.
- Context switch và trạng thái runnable/blocked.

Một hàm có thể chiếm 40% CPU tổng nhưng chỉ nóng trên một thread. Ngược lại, một hàm nhỏ trên mỗi thread có thể cộng lại thành chi phí lớn.

### 14.2. Per-thread counters

Counter dùng chung có thể cần atomic operation hoặc lock. Khi số thread tăng, chính counter có thể thành điểm contention. Per-thread counter hoặc local aggregation giảm tác động đo, sau đó tổng hợp khi đọc kết quả.

### 14.3. Work stealing và task migration

Trong runtime có scheduler task, task có thể chuyển giữa worker thread. Thread-local state không nhất thiết đại diện cho một task xuyên suốt. Khi phân tích hot path theo task, cần dùng task/trace context thay vì chỉ dựa vào thread ID.

## 15. Chọn công cụ profiling phù hợp

Không có một profiler duy nhất cho mọi câu hỏi. Có thể chọn theo tầng:

| Tầng quan sát | Loại công cụ | Câu hỏi |
|---|---|---|
| Process/OS | System profiler, performance recorder | Process nào dùng CPU, thread nào chờ, syscall nào xuất hiện? |
| CPU/hardware | Hardware-counter profiler | Có nhiều cache miss, branch miss hoặc instruction không? |
| Runtime | Runtime profiler/counters | JIT, GC, allocation, scheduler hoặc task nào đáng chú ý? |
| Application | Instrumentation và application metrics | Operation nào chạy nhiều, mất bao lâu, lỗi ra sao? |
| Distributed system | Tracing platform | Request đi qua service nào, chờ ở đâu? |

Tên công cụ cụ thể phụ thuộc OS, runtime và kiến trúc. Ví dụ, hệ thống có thể dùng profiler tích hợp của runtime, công cụ hiệu năng của OS hoặc bộ thu thập trace chuẩn hóa. Cần kiểm tra khả năng symbol resolution, stack unwinding và quyền thu thập trên môi trường mục tiêu.

### 15.1. Symbol và debug information

Nếu profiler chỉ hiển thị địa chỉ máy hoặc tên symbol không rõ, việc xác định hot function sẽ khó. Cần giữ đúng symbol/debug information tương ứng với binary đang chạy.

Với binary đã tối ưu, compiler có thể inline hoặc biến đổi hàm; profile có thể hiển thị frame đã inline, symbol bị gộp hoặc mã generated. Không nên giả định tên trong profile luôn ánh xạ một-một với hàm source.

### 15.2. Quyền và tác động môi trường

Một số công cụ cần quyền đặc biệt để thu thập hardware event, stack kernel hoặc process khác. Trong production, cần tuân thủ chính sách vận hành và giới hạn overhead, dữ liệu nhạy cảm cùng thời gian capture.

## 16. Sai lệch và giới hạn của dữ liệu đo

Profiler cung cấp bằng chứng nhưng không phải ảnh chụp hoàn hảo của mọi lần thực thi.

### 16.1. Observer effect

Bản thân việc đo có thể thay đổi chương trình:

- Instrumentation làm tăng số lệnh.
- Logging tạo I/O và lock.
- Sampling dày tăng interrupt/collection overhead.
- Stack capture và symbolization tốn CPU.
- Trace propagation tăng metadata và allocation.

Nên đo overhead của công cụ và chỉ thu thập chi tiết cần thiết.

### 16.2. Sampling bias

Nếu chu kỳ lấy mẫu trùng với một tác vụ định kỳ, profiler có thể lấy mẫu cùng pha và phóng đại hoặc bỏ qua một số hoạt động. Có thể thử thời lượng khác, tần suất khác hoặc phương pháp đo độc lập để kiểm tra.

### 16.3. Workload bias

Profile chỉ phản ánh input, traffic mix, cache state, concurrency và thời điểm được quan sát. Không nên khái quát profile của một test nhỏ thành kết luận cho mọi production workload.

### 16.4. Optimization và inlining

Compiler/JIT có thể inline, specialize, vectorize hoặc loại bỏ code. Một source function có thể không còn tồn tại như frame độc lập trong binary. Cần đọc profile theo mã thực thi và hiểu cách symbol được ánh xạ về source.

### 16.5. Thống kê và độ tin cậy

Một chênh lệch nhỏ trong một lần chạy có thể chỉ là nhiễu. Nên:

- Lặp lại phép đo.
- Giữ workload và môi trường nhất quán.
- So sánh phân phối, không chỉ một giá trị trung bình.
- Ghi nhận sample count và thời gian capture.
- Xem khoảng biến động giữa các lần chạy.
- Kiểm tra thay đổi có lớn hơn noise nền không.

## 17. Quy trình tìm hot code thực tế

Một quy trình có thể áp dụng cho nhiều loại chương trình:

1. **Xác định mục tiêu:** latency, throughput, CPU, memory, startup hay năng lượng.
2. **Chọn workload:** đại diện cho input và concurrency cần tối ưu.
3. **Đo baseline:** lưu kết quả, phiên bản binary, config và môi trường.
4. **Chọn profiler:** sampling để tìm CPU hot spots; tracing cho latency; counters cho frequency/allocation/queue; instrumentation khi cần count cụ thể.
5. **Thu thập profile:** chạy đủ lâu và ghi rõ warm-up, cache state và phạm vi đo.
6. **Tìm vùng nổi bật:** xếp hạng theo self time, total cost, call count, allocation hoặc latency tùy mục tiêu.
7. **Mở rộng call path:** xem caller/callee, thread, dependency và dữ liệu liên quan.
8. **Đặt giả thuyết:** giải thích vì sao đoạn đó nóng và thay đổi nào có thể giảm chi phí.
9. **Thử thay đổi nhỏ:** giữ semantics, thêm kiểm thử tính đúng.
10. **Đo lại:** so sánh cùng workload, cả metric mục tiêu và metric phụ.
11. **Kiểm tra trade-off:** memory, startup, tail latency, concurrency và maintainability.
12. **Lưu kết quả:** ghi profile, baseline, thay đổi và phạm vi áp dụng.

### 17.1. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Chọn mục tiêu hiệu năng"] --> B["Tạo workload đại diện"]
    B --> C["Đo baseline"]
    C --> D["Chọn sampling / tracing / counters"]
    D --> E["Thu thập profile"]
    E --> F["Xác định hot path"]
    F --> G["Kiểm tra caller, cost và nguyên nhân"]
    G --> H["Đề xuất thay đổi"]
    H --> I["Test tính đúng"]
    I --> J["Đo lại cùng workload"]
    J --> K{"Có cải thiện ổn định?"}
    K -- "Có" --> L["Ghi nhận và theo dõi"]
    K -- "Không" --> F
~~~

## 18. Ưu tiên đoạn mã cần tối ưu

Khi có danh sách nhiều vùng nóng, cần xếp ưu tiên theo mục tiêu và khả năng cải thiện.

### 18.1. Một cách xếp hạng

Có thể đánh giá mỗi vùng theo:

- Tỷ lệ tổng CPU time hoặc wall-clock time liên quan.
- Số lần thực thi.
- Chi phí mỗi lần.
- Tác động lên critical path và p95/p99.
- Số workload bị ảnh hưởng.
- Khả năng thay đổi mà không phá semantics.
- Rủi ro tăng memory, contention hoặc complexity.

### 18.2. Amdahl's law và giới hạn cải thiện

Nếu một phần chỉ chiếm tỷ lệ nhỏ trong tổng thời gian, tối ưu nó dù rất nhiều cũng chỉ cải thiện tổng thể ở mức giới hạn.

\[
\text{Speedup tổng} = \frac{1}{(1-p)+\frac{p}{s}}
\]

Trong đó:

- \(p\) là tỷ lệ thời gian có thể tối ưu.
- \(s\) là hệ số tăng tốc của phần đó.

Ví dụ, nếu một đoạn chiếm 20% thời gian và được tăng tốc gấp đôi, speedup tổng chỉ khoảng 1,11 lần. Vì vậy, tìm đúng phần chiếm tỷ lệ lớn là quan trọng hơn việc làm một hàm riêng nhanh hơn rất nhiều.

### 18.3. Đừng tối ưu call count nếu không giảm cost

Giảm số lần gọi một hàm có thể không cải thiện nếu:

- Hàm vốn rất rẻ.
- Chi phí được chuyển sang nơi khác.
- Cache/memory footprint tăng.
- Thay đổi làm mất concurrency.
- Kết quả phải tính lại ở một tầng khác.

Sau tối ưu, hãy đo tổng chi phí của operation và các metric liên quan.

## 19. Ví dụ tổng hợp: tìm hot path trong xử lý request

Một service xử lý request bằng cách parse payload, tra cứu cấu hình, gọi database và serialize response.

### 19.1. Quan sát ban đầu

Metric cho thấy CPU cao khi throughput tăng. Sampling profile ghi nhận:

| Vùng | Tỷ lệ CPU samples |
|---|---:|
| Parse và validate payload | 28% |
| Lookup cấu hình | 24% |
| Serialize response | 18% |
| Database client processing | 12% |
| Runtime/GC và phần khác | 18% |

Đây là tỷ lệ mẫu minh họa, không phải số liệu của một hệ thống thực tế.

### 19.2. Mở rộng lookup path

Call tree cho thấy lookup cấu hình được gọi một lần cho mỗi item trong request. Cấu hình thực tế không đổi trong suốt request. Điều này gợi ý có thể lấy snapshot một lần rồi tái sử dụng.

Trước khi sửa, cần xác nhận:

- Cấu hình có thể reload giữa request không?
- Snapshot có semantics nhất quán không?
- Lookup có side effect hoặc quyền theo từng item không?
- Cache có làm tăng memory hoặc stale data không?

### 19.3. Kiểm chứng

Sau thay đổi, đo lại cùng workload:

- Số lần lookup trên mỗi request giảm.
- CPU samples của lookup giảm.
- Throughput tăng.
- p95/p99 không xấu đi.
- Memory usage và config freshness vẫn trong giới hạn.

Nếu chỉ nhìn CPU profile mà không kiểm tra memory/freshness, có thể bỏ sót trade-off.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Hàm được gọi nhiều nhất luôn là bottleneck.” | Cần xét cả chi phí mỗi lần và mục tiêu hiệu năng. |
| “Sample count là call count.” | Sampling ước lượng tỷ lệ thời gian; instrumentation mới có thể đếm invocation trong phạm vi đo. |
| “CPU profile giải thích mọi latency.” | CPU profile không mô tả đầy đủ thời gian chờ I/O, lock hoặc queue. |
| “Coverage cao nghĩa là biết hot code.” | Coverage chỉ cho biết code đã được chạy, không cho biết tần suất/chi phí. |
| “Flame graph là timeline.” | Nó thường biểu diễn trọng số stack, không phải thứ tự thời gian. |
| “Inclusive time của các hàm có thể cộng lại.” | Inclusive time của caller chứa thời gian callee nên cộng sẽ đếm trùng. |
| “Một microbenchmark đại diện cho production.” | Nó cô lập một trường hợp; cần xác nhận bằng workload tích hợp. |
| “Instrumentation càng chi tiết càng tốt.” | Đo quá dày có thể làm thay đổi hot path và gây overhead. |
| “Một lần chạy đủ để kết luận.” | Cần lặp lại và xét nhiễu, sample count cùng phân phối kết quả. |
| “Hot path giống nhau ở mọi tải.” | Input, concurrency, cache và trạng thái runtime có thể làm hot path thay đổi. |
| “Một hàm nóng chắc chắn cần viết lại.” | Có thể nguyên nhân là caller gọi quá nhiều, dữ liệu, lock hoặc dependency. |
| “Tối ưu CPU luôn giảm latency.” | Request có thể bị giới hạn bởi I/O, queue hoặc dependency khác. |
| “Tên hàm trong profile luôn khớp source.” | Inlining, optimization và generated code có thể làm mapping khác đi. |

## 21. Ghi nhớ và áp dụng

Khi cần phát hiện đoạn mã được thực thi thường xuyên, hãy tự hỏi:

1. **Mục tiêu là gì?** Giảm CPU, latency, memory, startup hay tăng throughput?
2. **Workload có đại diện không?** Input, concurrency, warm-up và cache state có giống môi trường cần tối ưu?
3. **Đang đo điều gì?** Call count, CPU samples, wall-clock time, allocation, queue hay I/O wait?
4. **Công cụ có overhead nào?** Sampling, instrumentation và tracing có làm thay đổi hành vi không?
5. **Đoạn mã có thật sự đắt?** Số lần chạy, self time, inclusive time và chi phí mỗi lần nói lên điều gì?
6. **Caller và dependency nào liên quan?** Hàm nóng do chính nó, do vòng lặp gọi lặp hay do chờ thành phần khác?
7. **Kết quả có ổn định?** Nhiều lần đo có cùng xu hướng và lớn hơn noise nền không?
8. **Sau thay đổi có trade-off?** Memory, tail latency, concurrency, startup và tính đúng có được kiểm tra?

**Hot code** là mã thường được thực thi hoặc chiếm phần đáng kể tài nguyên trong một workload. Sampling giúp tìm nơi CPU dành thời gian; instrumentation và counters giúp đếm invocation/iteration; tracing cho thấy latency trên đường đi của operation; runtime và hardware counters giải thích các loại chi phí khác. Kết hợp đúng dữ liệu giúp xác định hot path cần điều tra thay vì tối ưu theo cảm giác.

Trong **RUNTIME_FUNDAMENTALS**, phát hiện đoạn mã thường xuyên được thực thi là bước đầu của tối ưu có cơ sở. Runtime và chương trình có thể vận hành qua nhiều luồng, process, thiết bị và loại workload; vì vậy, cần đo trong điều kiện đại diện, hiểu giới hạn của profiler và xác nhận cải thiện end-to-end sau mỗi thay đổi — độc lập với ngôn ngữ lập trình.
