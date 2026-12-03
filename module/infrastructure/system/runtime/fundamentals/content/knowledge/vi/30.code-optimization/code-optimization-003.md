# Thu thập hồ sơ thực thi và chi phí theo dõi

Muốn cải thiện hiệu năng của một chương trình, trước hết cần biết thời gian và tài nguyên đang được tiêu thụ ở đâu. **Profiling** thu thập dữ liệu về hành vi thực thi để tìm các vùng tốn CPU, chờ I/O, cấp phát bộ nhớ hoặc tranh chấp tài nguyên. **Tracing** ghi lại đường đi của một operation qua các thành phần để giải thích độ trễ và quan hệ nhân quả. **Metrics** tổng hợp các đại lượng theo thời gian, còn **logs** lưu các sự kiện hoặc thông tin chẩn đoán có ngữ cảnh.

Việc thu thập dữ liệu cũng tiêu tốn tài nguyên. Mỗi lần lấy mẫu, ghi timestamp, tạo span, cập nhật counter, lưu stack trace, serialize event hoặc gửi dữ liệu ra ngoài đều có chi phí. Nếu theo dõi quá dày, công cụ quan sát có thể làm thay đổi chính hành vi đang được đo: CPU tăng, latency dài hơn, bộ nhớ phình ra, lock contention xuất hiện hoặc event bị drop khi buffer đầy.

Vì vậy, một quy trình đo tốt cần trả lời hai câu hỏi song song: **hệ thống đang tiêu tốn tài nguyên ở đâu?** và **bản thân việc đo đang tiêu tốn bao nhiêu?** Không có một chế độ profiling duy nhất phù hợp mọi workload. Cần chọn phương pháp theo câu hỏi, độ chính xác cần thiết, môi trường chạy và ngân sách overhead cho phép.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các nguyên tắc áp dụng cho process native, managed runtime, service, worker, ứng dụng desktop, container và hệ thống phân tán; công cụ cụ thể phụ thuộc OS, runtime, phần cứng và kiến trúc triển khai.

## 1. Profiling, tracing, metrics và logging

Bốn hình thức quan sát thường bổ sung cho nhau:

| Hình thức | Đơn vị quan sát | Trả lời câu hỏi | Ví dụ dữ liệu |
| --- | --- | --- | --- |
| **Profiling** | Mẫu hoặc thống kê trên một khoảng chạy | CPU, memory, wait hoặc allocation tập trung ở đâu? | Stack samples, allocation profile |
| **Tracing** | Một operation và các span liên quan | Request đi qua đâu, chờ ở bước nào? | Trace ID, span duration, parent-child |
| **Metrics** | Giá trị tổng hợp theo thời gian | Hệ thống đang khỏe hay quá tải? | CPU utilization, request rate, p99 |
| **Logging** | Bản ghi sự kiện có ngữ cảnh | Điều gì đã xảy ra và vì sao? | Error, state transition, diagnostic detail |

Profiling thường giúp tìm vùng nóng trong một workload. Tracing giúp nối các bước trong một request. Metrics cho biết xu hướng và ngưỡng cảnh báo. Logs giải thích các sự kiện cụ thể.

Không nên kỳ vọng một loại dữ liệu trả lời mọi câu hỏi. Một CPU profile có thể chỉ ra hàm tốn CPU nhưng không cho biết request nào gọi nó; trace có thể cho thấy span chậm nhưng không chỉ ra stack nào tiêu thụ CPU trong span đó.

## 2. Bắt đầu từ câu hỏi đo lường

Trước khi bật profiler hoặc thêm instrumentation, hãy xác định giả thuyết và đại lượng cần quan sát.

Ví dụ:

- CPU tăng sau một bản phát hành: cần CPU profile và call stack.
- Request p99 tăng: cần latency distribution và trace theo request.
- Memory tăng theo thời gian: cần heap/allocation profile và dữ liệu lifetime.
- Worker ít làm việc nhưng throughput thấp: cần wait/off-CPU profile, queue depth và lock contention.
- Một operation gọi nhiều service: cần distributed trace để phân rã latency.
- Bật telemetry làm throughput giảm: cần đo riêng overhead của collector/exporter.

Một câu hỏi tốt có phạm vi rõ, ví dụ: “Trong workload X, tỷ lệ CPU inclusive của nhóm xử lý JSON thay đổi thế nào giữa bản A và B?” Câu hỏi “ứng dụng có chậm không?” quá rộng để chọn phương pháp đo.

## 3. Xác định baseline và workload đại diện

Profile chỉ có ý nghĩa trong bối cảnh workload tạo ra nó. Một bài benchmark nhỏ, một request tổng hợp hoặc một lần chạy lúc cache nóng có thể không đại diện cho production.

Trước khi thu thập, cần ghi:

- Phiên bản ứng dụng, build ID và cấu hình.
- OS, architecture, CPU, memory limit và runtime.
- Input, dataset, request mix và concurrency.
- Warm-up, cache state và thời gian chạy.
- Số lần lặp và cách tổng hợp kết quả.
- Background load và các process cạnh tranh tài nguyên.
- Trạng thái profiling/tracing đang bật hay tắt.

Baseline nên được thu thập trong điều kiện có thể lặp lại. Khi so sánh hai phiên bản, giữ workload và cấu hình tương đương, hoặc ghi rõ khác biệt có chủ ý.

## 4. Sampling profiling: quan sát theo mẫu

Sampling profiler định kỳ lấy mẫu trạng thái thực thi, thường là instruction pointer và call stack của thread đang chạy hoặc trạng thái được hỗ trợ. Các mẫu được tổng hợp để ước lượng nơi chương trình tiêu thụ thời gian.

~~~mermaid
flowchart TD
    A["Process đang chạy"]
    A --> S["Profiler lấy mẫu theo chu kỳ"]
    S --> T["Instruction pointer / stack"]
    T --> G["Gom mẫu theo function và call path"]
    G --> P["Profile: tỷ lệ mẫu, hotspot"]
~~~

Ưu điểm của sampling:

- Không cần chèn instrumentation vào mọi lời gọi hàm.
- Có thể quan sát binary hoặc process đang chạy nếu OS cho phép.
- Overhead thường có thể kiểm soát bằng sampling frequency.
- Phù hợp để tìm hotspot tổng thể trong workload dài.

Giới hạn:

- Không ghi lại mọi lời gọi hàm.
- Hàm rất ngắn hoặc hiếm có thể không xuất hiện.
- Kết quả là ước lượng thống kê, không phải phép đếm chính xác.
- Stack unwinding, symbolization và thu thập mẫu vẫn có chi phí.
- Sampling có thể bị bias nếu chu kỳ lấy mẫu tương quan với nhịp workload.

## 5. Sampling frequency và độ phân giải

Sampling frequency cao hơn có thể tăng khả năng quan sát các vùng thực thi ngắn, nhưng cũng tăng chi phí thu thập, kích thước profile và áp lực xử lý dữ liệu.

Nếu lấy mẫu quá thưa, một hotspot ngắn có thể không được quan sát. Nếu lấy mẫu quá dày, profiler có thể tiêu tốn CPU đáng kể và làm tăng nhiễu.

Không có tần số tối ưu chung. Hãy bắt đầu ở mức thấp, kiểm tra overhead, sau đó tăng dần nếu câu hỏi cần độ phân giải cao hơn. Cần đo trên workload thực tế thay vì chỉ dựa vào thông số profiler công bố.

Sampling frequency cũng không đồng nghĩa với accuracy. Một triệu mẫu không tự bảo đảm profile đúng nếu stack không được unwind chính xác, workload không đại diện hoặc phần lớn mẫu bị thu thập trong một giai đoạn đặc biệt.

## 6. Sampling bias và sai số thống kê

Sampling profiler ước lượng tỷ lệ thời gian từ những mẫu quan sát được. Kết quả có thể lệch nếu:

- Chu kỳ lấy mẫu đồng bộ với vòng lặp hoặc timer của ứng dụng.
- Workload thay đổi mạnh theo thời gian nhưng chỉ lấy mẫu trong một đoạn.
- Một số thread hoặc process không được profiler quan sát.
- Stack unwinding thất bại ở một số frame.
- Runtime JIT thay đổi code layout trong lúc thu thập.
- Thread bị block hoặc sleep nhưng profiler chỉ lấy mẫu CPU-running state.
- Mẫu bị drop do buffer overflow hoặc collector quá tải.

Có thể giảm bias bằng cách chạy đủ lâu, lặp lại nhiều lần, dùng sampling interval phù hợp, so sánh nhiều profile và kết hợp nguồn dữ liệu khác. Khi cần ước lượng tỷ lệ, nên xem số mẫu và độ ổn định giữa các lần chạy, không chỉ nhìn một flame graph.

## 7. Instrumentation profiling: đo bằng cách chèn điểm ghi nhận

Instrumentation profiler chèn điểm đo vào code hoặc runtime để ghi nhận sự kiện như function entry/exit, allocation, lock acquire/release hoặc I/O operation.

Ưu điểm:

- Có thể đếm số lần gọi hoặc ghi thời gian từng vùng.
- Hữu ích khi cần theo dõi một operation cụ thể.
- Có thể thu thập metadata tùy chỉnh.
- Có thể đo các sự kiện không dễ suy ra từ CPU sampling.

Đánh đổi:

- Mỗi điểm instrumentation thêm lệnh và nhánh.
- Ghi timestamp ở entry/exit có chi phí.
- Ghi event vào buffer có thể tạo memory traffic.
- Nhiều điểm đo có thể làm thay đổi scheduling và lock behavior.
- Instrumentation dày có thể làm profile phản ánh overhead của chính profiler.

Instrumentation phù hợp khi cần quan sát có mục tiêu. Tránh chèn đo đạc vào mọi function trong một workload nhạy latency nếu chưa đánh giá overhead.

## 8. CPU profile, wall-clock profile và off-CPU profile

Không phải mọi thời gian đều là CPU time.

- **CPU profile:** lấy mẫu hoặc đo thời gian thread thực sự chạy trên CPU.
- **Wall-clock profile:** quan sát thời gian thực trôi qua trong operation, có thể bao gồm cả chờ.
- **Off-CPU/wait profile:** ghi nhận thời gian thread không chạy vì block, sleep, I/O, lock hoặc chờ scheduler.
- **Thread/process CPU time:** tổng thời gian CPU tiêu thụ theo semantics của OS.

Một request có wall time 2 giây nhưng CPU time chỉ 50 ms có thể dành phần lớn thời gian chờ network, lock hoặc downstream. CPU profile đơn thuần có thể không giải thích được độ trễ đó.

~~~mermaid
flowchart LR
    A["Operation bắt đầu"]
    A --> C["CPU chạy 20 ms"]
    C --> W["Chờ I/O 900 ms"]
    W --> C2["CPU chạy 30 ms"]
    C2 --> E["Operation kết thúc"]
    E --> T["Wall time 950 ms; CPU time 50 ms"]
~~~

Chọn profile theo đại lượng cần giải thích. Khi latency cao mà CPU thấp, cần quan sát wait, queue, lock, scheduler và dependency bên ngoài.

## 9. Allocation profile và memory profile

Allocation profiling ghi nhận nơi bộ nhớ được cấp phát, kích thước, số lần và đôi khi cả stack tại thời điểm allocation.

Các dạng dữ liệu:

- Tổng bytes được cấp phát.
- Số allocation.
- Allocation theo call stack.
- Live objects hoặc live bytes tại snapshot.
- Object lifetime và retention path.
- Heap growth theo thời gian.
- Native allocation ngoài managed heap nếu công cụ hỗ trợ.

Allocation rate cao không đồng nghĩa memory leak. Một chương trình có thể allocate nhiều nhưng giải phóng nhanh. Ngược lại, leak có thể có allocation rate thấp nhưng object sống mãi do reference bị giữ.

Allocation instrumentation có thể thêm overhead lớn vì phải ghi nhận mỗi allocation. Sampling allocation giảm chi phí nhưng chỉ ước lượng và có thể bỏ qua object nhỏ/hiếm. Heap snapshot có thể làm pause, tăng memory hoặc thay đổi GC behavior tùy runtime.

## 10. I/O, lock và scheduler profiling

Ngoài CPU và memory, có thể cần quan sát:

- **I/O profile:** số lần đọc/ghi, byte count, latency, queueing và syscall.
- **Lock profile:** thời gian chờ lock, số lần contention và call path giữ lock.
- **Scheduler profile:** runnable queue, context switch, preemption và thread starvation.
- **Network profile:** connect, TLS handshake, send/receive, retransmission và wait time.
- **GC profile:** pause, allocation pressure, collection frequency và time spent collecting.

Một thread có thể tiêu tốn ít CPU nhưng giữ lock lâu, khiến nhiều thread khác bị block. Nếu chỉ xem CPU profile, phần thời gian chờ đó không được quy về hàm đang giữ lock một cách đầy đủ.

Cần phân biệt thời gian chờ lock với thời gian giữ lock. Một profile chỉ ghi stack lúc acquire thất bại không nhất thiết cho biết thread nào hoặc đoạn code nào giữ lock lâu.

## 11. Tracing: theo dõi đường đi của một operation

Trace ghi lại các span hoặc event có quan hệ với cùng operation. Một span thường có start time, duration, operation name, attributes và quan hệ parent-child hoặc link.

Ví dụ request đi qua gateway, application, database và cache. Distributed trace giúp thấy mỗi bước tiêu tốn bao lâu và bước nào nằm trên critical path.

~~~mermaid
flowchart TD
    R["Request span"]
    R --> G["Gateway span"]
    G --> A["Application span"]
    A --> D["Database span"]
    A --> C["Cache span"]
    D --> E["Response"]
    C --> E
~~~

Trace không tự động chứng minh nguyên nhân gốc. Một span chậm có thể do downstream, queueing, retry, scheduler hoặc instrumentation sai. Cần đối chiếu span với metrics, logs và profile.

## 12. Trace context và correlation

Để nối các span qua nhiều process/service, cần truyền context như trace ID, span ID và sampling flags theo protocol phù hợp.

Context propagation giúp biết các operation thuộc cùng một trace. Tuy nhiên:

- Không phải mọi boundary đều tự động truyền context.
- Queue hoặc background job cần mang context qua message metadata nếu muốn nối trace.
- Một process có thể nhận nhiều request đồng thời; không dùng global variable cho trace context.
- Async task cần giữ parent/link semantics phù hợp.
- Context propagation không nên làm lộ dữ liệu nhạy cảm.
- Trace ID không phải credential hay identity proof.

Khi thiếu context, trace có thể bị tách thành nhiều phần và khó xác định end-to-end latency.

## 13. Event tracing và function-level instrumentation

Ngoài span cấp request, tracing có thể ghi event ở mức hệ thống như syscall, context switch, file access, network packet metadata, scheduler event hoặc module load.

Event tracing giúp điều tra các câu hỏi như:

- Thread bị block ở syscall nào?
- Process mở file hoặc socket nào?
- Context switch xảy ra dày ở thời điểm nào?
- Một request chờ trong queue bao lâu?
- Module nào được load ngay trước crash?
- I/O completion đến lúc nào?

Thu thập event mức thấp có thể tạo volume dữ liệu rất lớn. Cần lọc theo process, PID, thread, event type, duration threshold hoặc time window. Không nên bật mọi event trên toàn host nếu chưa có ngân sách storage và CPU.

## 14. Chi phí của việc đo: observer effect

**Observer effect** là việc phép đo làm thay đổi đối tượng được đo. Trong profiling/tracing, overhead có thể đến từ:

- CPU để đọc clock, lấy stack và ghi event.
- Memory cho buffer, metadata và profile data.
- Lock/atomic contention trong collector.
- Cache pollution và memory bandwidth.
- Context switch hoặc wake-up do exporter.
- Serialization, compression và network I/O.
- Disk write và flush.
- Stack unwinding, symbol lookup và JIT metadata processing.

~~~mermaid
flowchart TD
    A["Bật profiling / tracing"]
    A --> C["CPU overhead"]
    A --> M["Memory và buffer"]
    A --> L["Lock / cache contention"]
    A --> I["I/O / export"]
    C --> O["Thay đổi hành vi workload"]
    M --> O
    L --> O
    I --> O
~~~

Overhead không chỉ làm ứng dụng chậm hơn. Nó có thể thay đổi thứ tự scheduling, làm race condition khó tái hiện hoặc tạo contention mới khiến bottleneck khác xuất hiện.

## 15. Các thành phần tạo overhead

Một pipeline quan sát thường có nhiều bước:

1. Instrumentation hoặc sampling trigger.
2. Đọc timestamp, stack hoặc hardware counter.
3. Ghi dữ liệu vào thread-local/ring buffer.
4. Gom và chuẩn hóa event.
5. Symbolization hoặc stack unwinding.
6. Serialize và nén.
7. Export qua network hoặc ghi file.
8. Backend ingest, index và query.

Mỗi bước có thể nằm ở process được đo, sidecar, collector hoặc backend. Nếu exporter chạy đồng bộ trên thread xử lý request, network chậm có thể trực tiếp kéo latency request tăng. Nếu dùng buffer bất đồng bộ, buffer có thể đầy và drop dữ liệu.

Nên xác định chính xác phần nào chạy trong critical path và phần nào được chuyển ra background.

## 16. Đo overhead của profiler/tracer

Không nên mặc định overhead bằng 0 hoặc tin một con số chung. Hãy đo chênh lệch giữa chế độ quan sát bật và tắt trong cùng điều kiện.

Một quy trình cơ bản:

1. Chạy workload baseline khi profiling/tracing tắt.
2. Chạy cùng workload khi bật công cụ với cấu hình dự kiến.
3. Lặp lại nhiều lần và giữ warm-up/cache tương đương.
4. So sánh throughput, latency distribution, CPU, memory và I/O.
5. Thử nhiều sampling rate hoặc mức instrumentation.
6. Ghi cả dữ liệu bị drop và collector utilization.
7. Tách chi phí thu thập khỏi chi phí export/analysis nếu có thể.

Một ước lượng đơn giản cho overhead tương đối:

~~~text
overhead_percent =
    (metric_enabled - metric_disabled)
    / metric_disabled * 100
~~~

Công thức chỉ phù hợp khi metric là đại lượng mà giá trị tăng biểu thị chi phí tăng, ví dụ CPU time hoặc latency. Với throughput, hướng diễn giải phải đảo lại hoặc dùng một metric phù hợp hơn. Cần xem phân bố và sai số giữa các lần chạy, không chỉ một phép trừ.

## 17. Baseline, control và phép đo A/B

Để đánh giá công cụ quan sát, cần có control run và treatment run:

- **Control:** workload chạy với telemetry tắt hoặc ở mức tối thiểu.
- **Treatment:** workload chạy với cấu hình profiler/tracer đang đánh giá.

Nên giữ nguyên input, concurrency, machine class, runtime flags và các điều kiện ảnh hưởng khác. Nếu có thể, luân phiên thứ tự chạy để giảm bias do nhiệt độ CPU, cache hoặc tải nền.

Không nên so sánh một lần chạy buổi sáng với một lần chạy lúc host đang quá tải rồi kết luận toàn bộ chênh lệch là overhead của profiler. Lặp lại và xem median, percentile, confidence interval hoặc độ phân tán phù hợp.

Với production, có thể dùng canary hoặc một nhóm instance có instrumentation khác nhau, nhưng phải tính tới khác biệt traffic và routing.

## 18. Buffering, event loss và backpressure

Profiler/tracer thường ghi dữ liệu vào buffer trước khi flush. Buffer hữu hạn giúp giới hạn memory nhưng có thể overflow nếu producer tạo event nhanh hơn collector tiêu thụ.

Các chính sách có thể gồm:

- Drop event mới.
- Drop event cũ.
- Block producer.
- Coalesce hoặc sample.
- Flush theo batch.
- Spill to disk.
- Tăng buffer trong giới hạn cho phép.
- Tắt một nhóm event khi vượt ngân sách.

Block producer có thể làm sai phép đo nghiêm trọng vì instrumentation trực tiếp dừng workload. Drop event giảm perturbation nhưng profile/traces có thể thiếu dữ liệu. Do đó cần metric về buffer utilization, dropped events, flush latency và export failure.

Nếu trace bị drop, backend có thể hiển thị một trace thiếu span. Không nên kết luận request không đi qua service đó chỉ vì span không xuất hiện.

## 19. Sampling trong distributed tracing

Distributed tracing thường không thể ghi mọi request ở tải lớn. Sampling giảm lượng trace được lưu.

Các cách phổ biến:

- **Head-based sampling:** quyết định lấy trace tại lúc bắt đầu request.
- **Tail-based sampling:** quyết định sau khi đã quan sát một phần hoặc toàn bộ trace, ví dụ ưu tiên lỗi hoặc latency cao.
- **Probabilistic sampling:** chọn theo xác suất.
- **Rate-limited sampling:** giới hạn số trace mỗi giây.
- **Adaptive sampling:** thay đổi tỷ lệ theo tải hoặc điều kiện.

Head sampling đơn giản và giảm overhead sớm nhưng có thể bỏ lỡ request chậm/lỗi nếu quyết định trước khi biết kết quả. Tail sampling giữ được trace quan trọng hơn nhưng cần buffer và state để chờ quyết định, làm tăng memory và độ phức tạp.

Sampling policy cần nhất quán hoặc có metadata rõ để trace được phân tích đúng. Không nên so sánh tỷ lệ lỗi từ tập trace đã sample như thể đó là toàn bộ traffic nếu chưa hiệu chỉnh.

## 20. Sampling profiler và trace sampling không giống nhau

Hai khái niệm cùng dùng từ sampling nhưng lấy mẫu ở hai cấp khác nhau:

| Khía cạnh | Sampling profiler | Trace sampling |
| --- | --- | --- |
| Đối tượng được chọn | Thời điểm/thread/stack sample | Request hoặc trace |
| Mục tiêu | Ước lượng phân bố thời gian/tài nguyên | Giảm số operation được ghi đầy đủ |
| Đơn vị kết quả | Stack sample, profile period | Trace gồm span/event |
| Bias thường gặp | Sampling interval, stack visibility | Sampling policy, request mix |
| Overhead chính | Sample collection và stack processing | Context propagation, span recording, buffering/export |

Không nên dùng trace sampling rate để suy ra sampling frequency của CPU profiler. Chúng điều khiển hai cơ chế khác nhau.

## 21. Hardware performance counters

CPU và một số thiết bị cung cấp performance monitoring counters (PMU) để đếm sự kiện phần cứng như cycles, instructions, cache misses, branch mispredictions hoặc memory stalls.

Các counter giúp giải thích vì sao một vùng code chậm: nhiều cache miss, branch misprediction hoặc instruction count tăng.

Nhưng cần thận trọng:

- Counter có số lượng hữu hạn và có thể multiplex.
- Event có thể khác giữa CPU generation.
- Virtualization có thể hạn chế hoặc ảo hóa PMU.
- Sampling theo counter overflow có thể có skid.
- Counter không phải lúc nào cũng tương ứng một cách đơn giản với source line.
- Một số event có semantics riêng theo kiến trúc.

Cần ghi model CPU, counter event, tool configuration và cách multiplex. Không so sánh raw counter giữa hai CPU khác thế hệ mà không xem định nghĩa sự kiện.

## 22. Managed runtime, JIT và garbage collector

Trong managed runtime, profiler cần hiểu code được JIT compile, inline, deoptimize hoặc move trong bộ nhớ. Stack có thể chứa frame của managed code, native code và runtime internals.

Một số vấn đề:

- Symbol hoặc method name có thể chỉ có sau khi JIT tạo code.
- Inlining làm stack không phản ánh một-to-một lời gọi source.
- JIT tiering khiến cùng method chạy qua nhiều phiên bản machine code.
- Garbage collection có thể tạo pause hoặc thay đổi timing.
- Allocation profiler có thể làm tăng chi phí mỗi allocation.
- Async/continuation có thể làm call stack vật lý khác logical call chain.
- Runtime có thể cần profiler API hoặc diagnostic interface riêng.

Khi đọc profile, phân biệt source-level frame, JIT code frame và runtime/internal frame. Một profile managed không có symbol đầy đủ có thể gom mẫu vào địa chỉ hoặc stub, làm kết luận sai.

## 23. Stack unwinding và symbolization

Để nhóm mẫu theo hàm, profiler cần tái dựng call stack và ánh xạ địa chỉ thành symbol.

Stack unwinding có thể dùng frame pointer, unwind metadata hoặc cơ chế runtime. Nó có thể thất bại nếu binary thiếu symbol/unwind data, stack bị corrupt, code JIT thay đổi hoặc profiler không hỗ trợ ABI.

Symbolization cần debug symbols hoặc symbol server tương ứng chính xác với binary. Nếu dùng symbol của build khác, tên hàm hoặc source line có thể sai.

Nên lưu build ID, module path/hash, debug symbol identity và runtime version cùng profile. Không xóa symbol artifact trước khi hoàn tất điều tra release tương ứng.

## 24. Flame graph và cách đọc profile

Flame graph trực quan hóa stack samples theo call path. Chiều rộng thường biểu diễn số mẫu hoặc trọng số mẫu; chiều dọc biểu diễn quan hệ caller-callee. Khung rộng cho thấy call path chiếm tỷ lệ lớn trong tập mẫu.

Cần phân biệt:

- **Inclusive cost:** chi phí của hàm cộng cả phần chi phí trong các hàm con.
- **Exclusive/self cost:** chi phí trực tiếp nằm trong hàm, không tính hàm con.
- **Sample count:** số mẫu quan sát được.
- **Weight:** trọng số được gán cho mẫu, ví dụ thời gian hoặc counter value.

Một frame rộng không tự động có nghĩa hàm đó có lỗi. Nó có thể là công việc chính của ứng dụng. Cần so sánh với mục tiêu nghiệp vụ, baseline và workload.

Flame graph CPU cũng không cho biết trực tiếp wall-clock latency nếu phần lớn thời gian request đang chờ I/O. Hãy chọn đúng loại profile.

## 25. Chi phí của metrics và cardinality

Metrics thường nhẹ hơn trace chi tiết nhưng vẫn có chi phí:

- Cập nhật counter/histogram.
- Lock hoặc atomic contention.
- Bộ nhớ cho time series.
- Serialization và export.
- Storage/indexing ở backend.
- Query cost và retention.

**Cardinality** tăng khi một metric có quá nhiều tổ hợp label, ví dụ gắn user ID, request ID hoặc URL đầy đủ. Điều này có thể làm số time series tăng rất lớn, tốn memory và storage ở cả client lẫn backend.

Dùng label có tập giá trị giới hạn như service, operation hoặc status class. ID duy nhất nên nằm trong trace/log nếu cần, không nên biến thành label metric không giới hạn.

## 26. Chọn mức độ theo dõi theo môi trường

Mức quan sát nên phù hợp với mục đích và ngân sách:

- **Development:** có thể dùng instrumentation chi tiết và profile dài để tìm hotspot.
- **Test/benchmark:** cần cấu hình lặp lại được, baseline và đo overhead rõ.
- **Staging:** kiểm tra gần production, xác minh exporter và sampling policy.
- **Production:** ưu tiên sampling, bounded buffer, trigger theo điều kiện và giới hạn dữ liệu.
- **Incident response:** có thể tăng tạm thời độ chi tiết cho process/instance/operation cụ thể, với thời hạn và ngưỡng dừng.

Không nên bật tracing toàn phần hoặc stack sampling tần suất cao trên toàn fleet nếu chưa kiểm tra tác động. Dùng canary hoặc một tỷ lệ instance để đo trước khi mở rộng.

## 27. Continuous profiling và trigger-based profiling

**Continuous profiling** thu thập profile liên tục hoặc định kỳ ở mức overhead thấp để quan sát xu hướng theo thời gian và so sánh release.

**Trigger-based profiling** chỉ bắt đầu khi có điều kiện, ví dụ latency vượt ngưỡng, CPU tăng, memory growth bất thường hoặc operator yêu cầu.

Continuous profiling giúp có baseline và phát hiện regression, nhưng cần quản lý retention, sampling rate và storage. Trigger-based profiling giảm dữ liệu thường ngày nhưng có thể bỏ lỡ nguyên nhân trước khi trigger xảy ra; trigger cũng có thể đến khi hệ thống đã quá tải.

Một chiến lược kết hợp là giữ profile nhẹ liên tục, rồi tăng mức chi tiết có giới hạn khi phát hiện anomaly.

## 28. Bảo mật và quyền riêng tư của dữ liệu profile

Profile và trace có thể chứa thông tin nhạy cảm:

- URL, query parameter hoặc endpoint.
- User/tenant ID.
- SQL statement hoặc query metadata.
- File path và tên module nội bộ.
- Function name, symbol và source path.
- Payload, exception message hoặc request attribute.
- Topology và địa chỉ hạ tầng.

Không nên ghi payload hoặc secret vào span/log mặc định. Cần redact dữ liệu, giới hạn quyền truy cập, retention, encryption và audit access. Công cụ profiler cấp hệ thống cũng có thể cần quyền cao; chỉ cấp quyền cần thiết và kiểm soát ai có thể attach vào process.

Profile có thể tiết lộ cấu trúc nội bộ của sản phẩm dù không chứa dữ liệu người dùng trực tiếp.

## 29. Quy trình thu thập hồ sơ thực thi an toàn

1. Viết câu hỏi đo và giả thuyết cụ thể.
2. Chọn loại dữ liệu: CPU, wall, off-CPU, allocation, I/O, lock, trace hoặc metrics.
3. Chọn process, workload và time window đại diện.
4. Ghi baseline khi công cụ tắt hoặc ở mức tối thiểu.
5. Chọn sampling rate/instrumentation scope thấp nhất đủ trả lời câu hỏi.
6. Bật buffer có giới hạn và xác định overflow policy.
7. Thu thập profile/trace kèm build ID, runtime và cấu hình.
8. Theo dõi overhead, buffer usage, dropped event và collector health.
9. Lặp lại hoặc dùng canary/control để định lượng tác động.
10. Phân tích hotspot, critical path và wait state; đối chiếu metrics/logs.
11. Tăng độ chi tiết có mục tiêu nếu dữ liệu chưa đủ.
12. Tắt hoặc hạ mức thu thập sau khi đủ bằng chứng.
13. Lưu artifact, symbol và metadata để có thể tái phân tích.
14. Redact và xóa dữ liệu theo retention policy.

## 30. Những nhầm lẫn cần tránh

**“Profiler không làm chậm chương trình.”** Không. Sampling, stack unwind, instrumentation và export đều có chi phí.

**“Lấy mẫu càng nhiều càng chính xác.”** Không nhất thiết. Có thể tăng overhead, bias hoặc noise mà không cải thiện kết luận.

**“CPU profile giải thích mọi latency.”** Không. Thời gian chờ I/O, lock, queue và downstream cần nguồn dữ liệu khác.

**“Một flame graph cho biết hàm nào cần tối ưu ngay.”** Không. Cần hiểu workload, inclusive/self cost và mục tiêu sản phẩm.

**“Trace đầy đủ luôn tốt hơn trace được sample.”** Không. Volume và chi phí có thể quá lớn; sampling phù hợp giúp quan sát ở quy mô production.

**“Không thấy span nghĩa là operation không xảy ra.”** Không. Trace sampling, drop hoặc propagation failure có thể làm span vắng mặt.

**“Queue lớn loại bỏ event loss.”** Không. Queue lớn hơn có thể tăng memory và latency; producer vượt consumer lâu dài vẫn gây overflow.

**“Metrics có cardinality cao càng hữu ích.”** Không. Label không giới hạn có thể làm hệ thống metrics quá tải.

**“Profile từ hai build có thể so trực tiếp.”** Không nếu binary, symbol, workload, CPU hoặc cấu hình khác mà không kiểm soát.

**“Overhead chỉ là CPU.”** Không. Memory, I/O, lock, cache, network, storage và perturbation scheduling cũng quan trọng.

**“Có thể bật profiler chi tiết vô thời hạn.”** Không. Cần ngân sách, retention, quyền truy cập và policy dừng.

## 31. Ghi nhớ

Profiling, tracing, metrics và logging cung cấp những góc nhìn khác nhau về hành vi thực thi. Muốn tìm bottleneck, cần chọn đúng công cụ và workload. Muốn tin kết quả, cần đo cả chi phí mà công cụ quan sát tạo ra.

Hãy nhớ:

1. **Bắt đầu từ câu hỏi:** xác định CPU, wall time, wait, allocation, I/O, lock hay request path cần giải thích.
2. **Chọn đúng phương pháp:** sampling ít xâm lấn hơn trong nhiều trường hợp; instrumentation cho chi tiết nhưng có thể tốn kém.
3. **Đo overhead:** so sánh control/treatment với workload tương đương, lặp lại và xem phân bố.
4. **Giữ dữ liệu có thể diễn giải:** build ID, symbol, runtime, clock domain và sampling policy phải đi cùng profile.
5. **Quản lý buffer và sampling:** có giới hạn, drop metric, backpressure và cảnh báo collector.
6. **Kết hợp nhiều tín hiệu:** profile chỉ ra hotspot, trace cho thấy critical path, metrics cho xu hướng, logs cung cấp ngữ cảnh.
7. **Giới hạn production collection:** sampling, trigger, canary, retention và quyền truy cập cần được thiết kế.
8. **Không nhầm dữ liệu quan sát với sự thật đầy đủ:** profile là mẫu, trace có thể thiếu span, metric là aggregate và log chỉ ghi những gì được instrument.

Một hệ thống quan sát tốt cung cấp đủ bằng chứng để giải thích hành vi runtime trong khi giữ chi phí đo trong ngân sách có thể chấp nhận. Việc thu thập profile và trace cần được thiết kế, hiệu chỉnh và kiểm tra như một phần của vận hành phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
