# Hồ sơ lấy mẫu và hồ sơ theo sự kiện

## Mục tiêu học tập

Trong chương **Hiệu năng** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích profiling và phân biệt hồ sơ lấy mẫu với hồ sơ theo sự kiện.
2. Hiểu sampling profiler quan sát instruction, thread và call stack theo những thời điểm được chọn như thế nào.
3. Hiểu event-based profiler ghi nhận sự kiện, cặp bắt đầu/kết thúc và khoảng thời gian ra sao.
4. Đánh giá độ chính xác, overhead, dữ liệu bị bỏ lỡ và sai lệch do cách thu thập.
5. Phân biệt CPU time, wall-clock time, on-CPU và off-CPU profiling.
6. Đọc call tree, flame graph, timeline và các chỉ số được tổng hợp từ profile.
7. Chọn phương pháp phù hợp với câu hỏi hiệu năng và đặc điểm runtime.
8. Kết hợp sampling với event tracing để tìm hotspot và giải thích nguyên nhân.
9. Thiết kế một lần đo có thể lặp lại, so sánh và kiểm chứng sau tối ưu.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Profiling có thể quan sát process, thread, instruction, system call, allocation, lock, I/O, scheduler, garbage collection hoặc các sự kiện do ứng dụng phát ra. Công cụ và mức chi tiết phụ thuộc hệ điều hành, phần cứng, runtime, compiler và cơ chế instrumentation.

## 1. Profiling dùng để trả lời câu hỏi gì?

Profiling là quá trình thu thập và phân tích dữ liệu khi chương trình thực thi để hiểu cách chương trình sử dụng thời gian hoặc tài nguyên.

Một số câu hỏi thường gặp:

- Hàm hoặc module nào tiêu thụ nhiều CPU nhất?
- Thread đang chạy hay đang chờ?
- Vì sao một request có latency cao?
- Thời gian bị tiêu tốn ở application code hay system call?
- Có nhiều thời gian dành cho allocation, garbage collection hoặc lock contention không?
- Một thao tác I/O mất bao lâu và chờ dependency nào?
- Hot path có thay đổi sau một bản release không?
- Một tối ưu hóa có cải thiện throughput và latency thực tế không?

Không có một kiểu profile phù hợp với mọi câu hỏi. Cách thu thập quyết định loại bằng chứng có thể quan sát.

Hai nhóm phương pháp chính:

- **Sampling profiling (hồ sơ lấy mẫu):** lấy một mẫu trạng thái tại những thời điểm được chọn, thường lặp lại theo chu kỳ hoặc theo sự kiện phần cứng.
- **Event-based profiling (hồ sơ theo sự kiện):** ghi nhận các sự kiện cụ thể khi chúng xảy ra, chẳng hạn function entry/exit, allocation, lock wait, system call hoặc request start/finish.

Hai phương pháp có thể bổ sung cho nhau. Sampling thường giúp tìm vùng tiêu tốn tài nguyên trên diện rộng; event data giúp hiểu thứ tự và thời lượng của các hoạt động cụ thể.

## 2. Hồ sơ lấy mẫu là gì?

**Sampling profiler** định kỳ hoặc theo một điều kiện lấy mẫu, quan sát trạng thái của chương trình tại một thời điểm. Một mẫu có thể chứa:

- Process và thread ID.
- Instruction pointer hoặc program counter.
- Call stack nếu công cụ có thể thu thập.
- CPU/core hoặc trạng thái scheduler.
- Timestamp.
- Một hoặc nhiều hardware counter.

Ví dụ, profiler lấy mẫu thread đang chạy theo chu kỳ. Nếu nhiều mẫu liên tiếp cho thấy instruction pointer nằm trong cùng một vùng code, vùng đó có khả năng đang tiêu thụ đáng kể CPU.

~~~mermaid
flowchart TD
    A["Chương trình đang chạy"] --> B["Sampling trigger"]
    B --> C["Ghi trạng thái tại thời điểm lấy mẫu"]
    C --> D["Lưu instruction pointer / stack / thread"]
    D --> E["Lặp lại nhiều lần"]
    E --> F["Tổng hợp mẫu thành profile"]
    F --> G["Hotspot / call tree / flame graph"]
~~~

Sampling không ghi lại mọi instruction hoặc mọi function call. Nó quan sát một tập thời điểm, rồi dùng số lượng và trọng số mẫu để ước lượng nơi tài nguyên được sử dụng.

### Một ví dụ đơn giản

Giả sử profiler lấy 1.000 mẫu CPU trong một khoảng đo:

| Vùng code | Số mẫu |
| --- | ---: |
| Hàm parse | 500 |
| Hàm validate | 250 |
| Hàm render | 150 |
| Runtime/system code | 100 |

Nếu các mẫu có trọng số tương đương và cách thu thập không có sai lệch lớn, parse chiếm khoảng một nửa số mẫu CPU được quan sát. Đây là ước lượng mức sử dụng CPU trong khoảng đo, không phải phép đếm chính xác số lần hàm parse được gọi.

## 3. Sampling profiler lấy mẫu bằng cách nào?

Một số cách phổ biến:

- **Timer-based sampling:** dùng timer hoặc cơ chế định kỳ để yêu cầu lấy trạng thái.
- **CPU sampling:** chỉ lấy mẫu khi thread đang chạy trên CPU.
- **Wall-clock sampling:** lấy mẫu theo thời gian thực, có thể ghi cả thread đang chờ.
- **Hardware-counter sampling:** phần cứng đếm một loại sự kiện rồi tạo sample khi đạt ngưỡng.
- **Scheduler sampling:** quan sát trạng thái thread hoặc lần chuyển trạng thái theo cơ chế hệ điều hành.

Các phương pháp không cho cùng một loại dữ liệu. Một profile chỉ lấy mẫu thread đang chạy có thể không giải thích được thời gian request bị chờ network hoặc lock.

### Tần suất lấy mẫu

Tần suất cao thường tạo nhiều mẫu hơn và có thể giúp phân giải hotspot tốt hơn, nhưng cũng có thể:

- Tăng overhead.
- Tạo nhiều dữ liệu.
- Tăng chi phí stack unwinding và symbolization.
- Làm thay đổi timing của chương trình.

Tần suất thấp giảm chi phí nhưng có thể bỏ qua đoạn code ngắn hoặc hoạt động hiếm.

Không có một tần suất đúng cho mọi ứng dụng. Hãy chọn dựa trên độ dài workload, overhead chấp nhận được và câu hỏi cần trả lời.

## 4. Sampling là ước lượng thống kê

Một mẫu chỉ cho biết trạng thái tại một thời điểm. Tập hợp nhiều mẫu giúp ước lượng phân bố thời gian hoặc mức sử dụng tài nguyên.

Nếu một hàm xuất hiện trong nhiều mẫu CPU, điều đó gợi ý hàm tiêu tốn nhiều CPU. Tuy nhiên, số mẫu không đồng nghĩa số lần gọi hàm.

Ví dụ:

- Hàm A được gọi một lần nhưng chạy 5 giây.
- Hàm B được gọi 10.000 lần, mỗi lần 10 microsecond.

Hàm A có thể nhận nhiều CPU samples hơn dù số lần gọi thấp hơn nhiều.

### Sai số và độ tin cậy

Kết quả phụ thuộc:

- Tổng số mẫu.
- Thời lượng đo.
- Tính đại diện của workload.
- Phân bố thời gian thực thi.
- Cách chọn thời điểm lấy mẫu.
- Khả năng thu thập stack.
- Overhead và dữ liệu bị mất.

Với ít mẫu, chênh lệch nhỏ giữa hai hàm có thể chỉ là nhiễu thống kê. Khi cần so sánh, hãy chạy đủ lâu, lặp lại nhiều lần và xem độ biến thiên thay vì chỉ nhìn một lần đo.

## 5. Sampling bias và aliasing

Sampling có thể bị sai lệch nếu thời điểm lấy mẫu tương quan với chu kỳ hoạt động của chương trình.

Ví dụ, một loop có chu kỳ đều và profiler cũng lấy mẫu với chu kỳ cố định gần trùng nhau. Profiler có thể liên tục quan sát cùng một vị trí và bỏ qua phần còn lại.

Các nguyên nhân sai lệch:

- Sampling interval đồng bộ với chu kỳ workload.
- Workload quá ngắn so với khoảng lấy mẫu.
- Thread hoặc process chỉ chạy trong các burst ngắn.
- Stack thu thập thất bại ở một số vùng code.
- Mẫu chỉ lấy trên CPU nên bỏ qua thời gian chờ.
- Một số module hoặc symbol không được nhận diện.

Một số profiler dùng jitter hoặc sampling period thay đổi để giảm hiện tượng đồng bộ chu kỳ. Cách xử lý cụ thể tùy công cụ.

Không nên diễn giải một profile sampling như bản ghi đầy đủ mọi hành động đã xảy ra.

## 6. Hồ sơ theo sự kiện là gì?

**Event-based profiling** ghi nhận các sự kiện được xác định trước khi chúng xảy ra hoặc khi chúng kết thúc. Ví dụ:

- Function entry và function exit.
- Request start và request finish.
- Memory allocation và deallocation.
- Lock acquire, lock wait và unlock.
- System call bắt đầu và kết thúc.
- I/O submit và I/O completion.
- Context switch.
- Garbage collection start/stop.
- Thread create/exit.
- Timer fire hoặc callback invocation.
- Queue enqueue/dequeue.

Một event record có thể chứa:

- Loại sự kiện.
- Timestamp.
- Process/thread/task identity.
- Resource hoặc object ID.
- Operation/request/correlation ID.
- Payload hoặc metadata được chọn.
- Duration hoặc liên kết tới event đối ứng.

~~~mermaid
sequenceDiagram
    participant P as Process
    participant C as Collector
    P->>C: RequestStart(id)
    P->>C: DependencyCallStart(id)
    P->>C: DependencyCallEnd(id)
    P->>C: RequestEnd(id)
    C->>C: Ghép cặp và tính duration
    C->>C: Tổng hợp profile/timeline
~~~

Event profiler có thể đếm event, tổng hợp duration, xây dựng call tree hoặc giữ timeline. Ghi event không nhất thiết đồng nghĩa giữ toàn bộ trace chi tiết; công cụ có thể tổng hợp hoặc lọc dữ liệu trước khi lưu.

## 7. Event profile khác event trace như thế nào?

Hai khái niệm gần nhau nhưng mục tiêu có thể khác:

- **Event profiling:** dùng các sự kiện để đo tần suất, duration, chi phí hoặc phân bố tài nguyên; thường có tổng hợp theo hàm, loại event hay nhóm.
- **Event tracing:** giữ thứ tự và mối quan hệ của sự kiện theo thời gian, thường để theo dõi một request hoặc chuỗi hoạt động qua nhiều thành phần.

Một hệ thống có thể vừa tạo profile từ event vừa cung cấp trace. Ranh giới không tuyệt đối; điểm quan trọng là biết dữ liệu đã được tổng hợp, lọc hay giữ lại ở mức chi tiết nào.

Ví dụ:

| Dữ liệu | Câu hỏi trả lời tốt |
| --- | --- |
| Tổng số lần gọi hàm | Hàm được gọi bao nhiêu lần? |
| Histogram duration | Thời lượng thường gặp và tail latency ra sao? |
| Event timeline | Sự kiện nào xảy ra trước/sau? |
| Distributed trace | Request đi qua service/dependency nào? |
| Aggregated event profile | Loại operation nào chiếm tổng thời gian lớn? |

## 8. Đo thời lượng bằng event pair

Nhiều thao tác được biểu diễn bằng cặp sự kiện bắt đầu/kết thúc:

~~~text
OperationStart(timestamp = 100)
OperationEnd(timestamp = 145)
Duration = 45 time units
~~~

Để tính duration chính xác, cần:

- Ghép đúng start với end.
- Dùng clock có semantics phù hợp.
- Xử lý event bị thiếu hoặc trùng.
- Xác định operation có thể lồng nhau hay chạy đồng thời không.
- Xác định cancellation và timeout tạo event kết thúc nào.

### Ghép cặp bằng ID

Nếu nhiều request cùng chạy, chỉ dựa vào tên event là không đủ. Cần request ID, operation ID hoặc span ID để ghép đúng:

~~~text
Start(id=R1)
Start(id=R2)
End(id=R2)
End(id=R1)
~~~

Không ghép theo thứ tự toàn cục đơn giản nếu các operation có thể overlap hoặc hoàn tất không theo thứ tự bắt đầu.

## 9. Event loss, buffer và backpressure

Event-based collection có thể tạo lượng dữ liệu lớn. Collector thường dùng buffer trong memory hoặc cơ chế ghi theo batch.

Event có thể bị mất khi:

- Buffer đầy.
- Consumer ghi dữ liệu chậm hơn producer.
- Process bị crash trước khi flush.
- Hệ thống lọc hoặc sampling event.
- Collector bị giới hạn CPU hoặc I/O.
- Event source không thể phát trong một số ngữ cảnh.

Một profile thiếu event có thể làm duration, count hoặc causal sequence bị sai.

### Kiểm tra dấu hiệu mất dữ liệu

Hãy kiểm tra:

- Dropped/lost event counter.
- Buffer utilization.
- Collector throughput.
- Số event đầu vào và đầu ra.
- Timestamp gap bất thường.
- Cặp start không có end hoặc end không có start.
- Warning từ kernel/runtime tracing subsystem.

Không giả định event trace đầy đủ chỉ vì file trace được tạo thành công.

## 10. Overhead và observer effect

Ghi event thường cần thực hiện công việc tại mỗi điểm instrumentation:

- Đọc clock.
- Tạo event record.
- Lấy thread/context ID.
- Ghi vào buffer.
- Có thể lấy stack hoặc metadata.
- Đồng bộ collector nếu buffer dùng chung.

Nếu event xảy ra rất thường xuyên, chi phí instrumentation có thể đáng kể. Việc đo có thể làm chương trình chậm hơn, thay đổi contention hoặc thay đổi lịch thread.

Sampling thường có overhead thấp hơn khi mục tiêu là tìm hotspot rộng, nhưng không phải luôn luôn. Hardware sampling, stack unwinding và profiler mode vẫn có thể tạo chi phí đáng kể.

### Đo overhead của chính profiler

So sánh:

1. Workload không bật profiler.
2. Workload với sampling.
3. Workload với event collection.
4. Workload với cấu hình lọc hoặc sampling event khác nhau.

So sánh throughput, latency, CPU, memory và thời gian chạy. Dùng cùng input và điều kiện, chạy lặp lại.

Nếu instrumentation làm thay đổi đáng kể workload, kết quả cần được xem như hành vi dưới điều kiện đo, không phải hiệu năng nguyên bản.

## 11. Sampling và event-based profiling: so sánh

| Khía cạnh | Sampling | Event-based |
| --- | --- | --- |
| Cách thu thập | Quan sát trạng thái tại các thời điểm lấy mẫu | Ghi sự kiện khi event xảy ra |
| Dữ liệu chính | Instruction pointer, stack, thread, counter | Event type, timestamp, ID, payload, duration |
| Tần suất | Theo chu kỳ hoặc counter overflow | Theo số lần event phát sinh |
| Hotspot CPU | Rất phù hợp | Có thể làm được nếu instrument đúng điểm |
| Call count chính xác | Không trực tiếp | Có thể đếm event entry |
| Duration từng operation | Cần kỹ thuật bổ sung | Tốt nếu có cặp start/end đầy đủ |
| Thứ tự sự kiện | Thường không đầy đủ | Có thể giữ timeline |
| Overhead | Thường thấp hơn với sampling thưa | Có thể cao nếu event rất dày |
| Event hiếm/ngắn | Có thể bỏ lỡ | Có thể ghi nếu event được instrument |
| Dữ liệu lớn | Thường gọn hơn | Có thể tăng rất nhanh |
| Sai lệch chính | Sampling bias và statistical noise | Instrumentation overhead và event loss |
| Phù hợp | Tìm nơi tiêu tốn tài nguyên | Giải thích operation, lifecycle và thứ tự |

Không có phương pháp nào tự động chính xác hơn trong mọi trường hợp. Chất lượng phụ thuộc câu hỏi, cách instrument, độ đầy đủ của dữ liệu và môi trường đo.

## 12. CPU profiling và wall-clock profiling

Một nhầm lẫn phổ biến là coi CPU time và wall-clock time là một.

- **CPU time:** thời gian thread thực sự được CPU thực thi.
- **Wall-clock time:** thời gian thực tế trôi qua từ lúc bắt đầu đến lúc kết thúc một operation.

Một request có thể mất 2 giây wall-clock nhưng chỉ dùng 100 ms CPU. Phần còn lại có thể là chờ network, disk, lock, queue hoặc scheduler.

### On-CPU sampling

On-CPU sampling lấy mẫu khi thread đang chạy trên CPU. Nó trả lời tốt:

- CPU đang thực thi code nào?
- Hot function nằm ở đâu?
- Có nhiều thời gian trong runtime, kernel hoặc thư viện không?

Nó không trực tiếp giải thích toàn bộ thời gian thread chờ.

### Off-CPU profiling

Off-CPU profiling quan sát thời gian thread không chạy trên CPU và cố gắng phân loại trạng thái chờ:

- I/O wait.
- Lock contention.
- Sleep/timer.
- Scheduler delay.
- Page fault hoặc memory wait.
- Wait trên condition/event.

Off-CPU data có thể được thu từ scheduler events hoặc các điểm chuyển trạng thái. Cần phân biệt thread blocked với thread runnable nhưng chưa được schedule.

### Wall-clock sampling

Wall-clock sampling có thể lấy mẫu thread ở cả trạng thái running và waiting, tùy công cụ. Nó giúp nhìn thấy nơi một request hoặc thread dành thời gian, nhưng cần hiểu stack thu được tại thời điểm chờ có thể là stack đang giữ operation hoặc stack của điểm block.

## 13. Event profiling cho latency và lifecycle

Event data phù hợp khi cần hiểu một operation đi qua các giai đoạn:

~~~text
Request received
  -> Queue wait
  -> Worker start
  -> Database query
  -> Remote API call
  -> Serialize response
  -> Response sent
~~~

Với timestamp và request ID, có thể tính:

- Queue wait duration.
- Worker processing duration.
- Database duration.
- Remote API duration.
- Serialization duration.
- End-to-end latency.

Điều này giúp phân biệt CPU-bound với I/O-bound và xác định dependency nào đóng góp vào tail latency.

### Inclusive và exclusive duration

- **Inclusive duration:** thời gian của operation bao gồm các operation con.
- **Exclusive duration:** phần thời gian không nằm trong các operation con được đo.

Ví dụ request mất 500 ms và trong đó database call mất 300 ms. Nếu không có overlap và event nesting được ghép đúng, request exclusive duration còn khoảng 200 ms.

Với operation chạy song song, không thể đơn giản trừ tổng duration con khỏi duration cha vì các operation con có thể overlap. Cần dùng timeline và semantics phù hợp.

## 14. Sampling call stack và stack unwinding

Sampling profiler thường cần thu call stack để gán mẫu cho chuỗi caller/callee.

Các cách lấy stack có thể gồm:

- Walk frame pointer.
- Dùng unwind metadata.
- Dùng cơ chế stack walking của runtime.
- Dùng cơ chế lấy stack riêng của nền tảng.

Khả năng lấy stack phụ thuộc:

- Binary có debug/unwind metadata không.
- Compiler có giữ frame pointer không.
- Code đã inline hoặc tail-call chưa.
- Stack có đi qua native/JIT/managed boundary không.
- Thread đang ở trạng thái có thể unwind an toàn không.

Nếu stack không đầy đủ, mẫu vẫn có thể xác định instruction pointer nhưng attribution theo caller có thể thiếu hoặc sai.

### Symbolization

Địa chỉ máy cần được ánh xạ sang module, symbol và source location. Cần đúng binary/debug symbols, load address và module identity. Dùng symbol của build khác có thể làm profile hiển thị sai tên hàm.

Sampling profile chất lượng cần giữ thông tin module và định danh artifact để có thể symbolicate về sau.

## 15. Flame graph và cách đọc profile

Flame graph là một cách trực quan hóa stack samples hoặc dữ liệu stack đã được tổng hợp.

Thông thường:

- Trục ngang biểu diễn lượng mẫu hoặc trọng số tích lũy, không nhất thiết là thời gian theo timeline.
- Mỗi khối biểu diễn một frame/hàm.
- Khối rộng hơn thường đại diện cho nhiều mẫu hơn.
- Trục dọc biểu diễn độ sâu call stack.
- Một frame nằm phía trên frame khác thường là callee trong stack được tổng hợp.

Không đọc flame graph như biểu đồ thời gian chạy từ trái sang phải. Vị trí ngang thường không thể hiện thứ tự sự kiện theo thời gian.

### Self time và total time

- **Self time:** mẫu hoặc thời gian được gán trực tiếp cho frame.
- **Total/inclusive time:** gồm frame và các frame con trong stack.

Nếu hàm A gọi B, mẫu trong B có thể được tính vào total time của A. Không cộng total time của A và B như hai phần độc lập vì sẽ đếm trùng.

### Flame graph từ event data

Một số công cụ tạo flame graph từ event duration hoặc call trace. Khi đó ý nghĩa chiều ngang/trọng số có thể khác sampling flame graph. Hãy đọc chú giải của công cụ và xác định nó đang biểu diễn sample count, event count, duration hay byte allocation.

## 16. Event timeline và critical path

Timeline hiển thị sự kiện theo thời gian và có thể tách theo process, thread, CPU, request hoặc resource.

Nó hữu ích để nhìn:

- Thread nào chạy hoặc chờ.
- Operation nào overlap.
- Queue wait xảy ra trước hay sau dependency call.
- Lock được giữ trong bao lâu.
- Garbage collection hoặc pause xuất hiện lúc nào.
- Request nào nằm trên critical path.

**Critical path** là chuỗi phụ thuộc quyết định thời điểm hoàn tất của một công việc. Một operation có duration lớn nhưng chạy song song và không nằm trên critical path có thể không làm tăng end-to-end latency.

Khi phân tích timeline, hãy tìm dependency và quan hệ chờ, không chỉ chọn event có duration lớn nhất.

## 17. Clock và timestamp semantics

Event profiling cần timestamp để sắp xếp sự kiện và tính duration. Cần biết clock được dùng:

- Wall clock có ngày/giờ và timezone.
- Monotonic clock phù hợp đo khoảng thời gian.
- CPU cycle counter hoặc hardware clock.
- Clock của kernel/runtime.
- Clock riêng của thiết bị hoặc process.

Hai nguồn event có thể dùng clock domain khác nhau. Không so timestamp trực tiếp nếu chưa biết cách đồng bộ hoặc chuyển đổi.

### Clock drift và clock adjustment

Wall clock có thể được điều chỉnh. Nếu dùng nó để tính duration, một lần clock nhảy có thể tạo duration âm hoặc quá lớn. Với duration trong một process, monotonic clock thường phù hợp hơn.

Với distributed trace, clock giữa các host có thể lệch. Cần correlation ID, clock synchronization metadata hoặc cách phân tích quan hệ nhân quả không phụ thuộc hoàn toàn vào timestamp tuyệt đối.

## 18. Event instrumentation ở các tầng

Event có thể được phát ra từ nhiều lớp:

| Tầng | Ví dụ event |
| --- | --- |
| Application | Request start/end, business operation, queue enqueue |
| Runtime/VM | GC pause, JIT compile, task scheduling, allocation |
| Library | Connection acquire/release, cache hit/miss |
| OS/kernel | System call, context switch, page fault, I/O |
| Hardware | Cache miss, branch miss, CPU counter overflow |
| Distributed system | Span start/end, message publish/consume |

Khi kết hợp dữ liệu từ nhiều tầng, cần thống nhất process/thread identity, timestamp và correlation context.

Một event từ application có thể cho biết request bắt đầu; kernel event có thể cho biết thread bị block; runtime event có thể cho biết GC pause. Kết hợp chúng giúp giải thích nguyên nhân sâu hơn so với một tầng riêng lẻ.

## 19. Hardware performance counters và sampling

CPU hoặc phần cứng có thể cung cấp performance monitoring counters cho một số loại sự kiện:

- CPU cycles.
- Instructions retired.
- Cache references/misses.
- Branch instructions/mispredictions.
- TLB events.
- Memory stalls hoặc event đặc thù kiến trúc.

Profiler có thể lấy mẫu khi counter đạt một ngưỡng, từ đó liên kết sample với instruction pointer hoặc stack.

### Cần hiểu semantics của counter

Counter event không phải lúc nào cũng giống nhau giữa các CPU. Tên gần giống có thể được định nghĩa khác nhau theo microarchitecture. Một số event là ước lượng hoặc chỉ có ý nghĩa trong điều kiện nhất định.

Hãy:

- Ghi CPU model và kiến trúc.
- Dùng event được tài liệu phần cứng hỗ trợ.
- Kiểm tra multiplexing khi số counter yêu cầu vượt số counter vật lý.
- Xem scaled count và thời gian counter thực sự được active.
- Không so sánh trực tiếp counter khác kiến trúc mà không có chuẩn hóa.

Hardware counter sampling là một dạng sampling, không phải event tracing đầy đủ mọi thao tác của chương trình.

## 20. Allocation profiling và garbage collection events

Sampling hoặc event-based profiling đều có thể áp dụng cho memory:

- Allocation sampling lấy một mẫu trong các allocation.
- Allocation event ghi mỗi lần allocate/free nếu công cụ hỗ trợ.
- Heap snapshot ghi trạng thái object đang còn sống tại một thời điểm.
- GC events ghi collection start/end, pause và nguyên nhân.

Mỗi loại trả lời câu hỏi khác:

| Phương pháp | Câu hỏi |
| --- | --- |
| Allocation sampling | Vùng code nào có xu hướng tạo nhiều allocation? |
| Allocation event | Có bao nhiêu allocation và kích thước ra sao? |
| Heap snapshot | Object nào đang còn sống và giữ reference nào? |
| GC timeline | Collection diễn ra lúc nào và pause bao lâu? |

Allocation sampling có thể không ghi mọi object nhỏ. Event recording đầy đủ có thể rất tốn chi phí. Heap snapshot có thể làm tăng pause hoặc memory usage tùy runtime.

Đừng đồng nhất allocation rate với retained memory: object được cấp phát nhiều có thể được giải phóng nhanh; object được cấp phát ít có thể sống rất lâu và giữ nhiều memory.

## 21. Lock contention và thread profiling

CPU sampling có thể cho thấy thread đang chạy code nào, nhưng không nhất thiết giải thích vì sao thread khác bị chờ.

Event data có thể ghi:

- Lock request.
- Lock acquisition.
- Wait duration.
- Owner thread nếu công cụ hỗ trợ.
- Unlock.
- Contention count.

Từ đó có thể xác định:

- Lock nào bị tranh chấp.
- Thread nào giữ lock lâu.
- Critical section nào có duration lớn.
- Có lock ordering hoặc convoy behavior không.

Off-CPU profiling có thể bổ sung trạng thái thread đang block hoặc chờ scheduler. Khi điều tra contention, cần xem cả thời gian giữ lock lẫn thời gian chờ lock.

## 22. Asynchronous execution và distributed work

Trong hệ thống bất đồng bộ, một công việc có thể đi qua nhiều thread hoặc process. Call stack tại một thời điểm không luôn biểu diễn đầy đủ quan hệ nhân quả của công việc.

Event/tracing thường dùng:

- Request ID hoặc trace ID.
- Span ID và parent span.
- Task/coroutine identity.
- Queue message ID.
- Operation start/end.
- Context propagation.

~~~text
Request received (trace=T1)
  -> enqueue job (trace=T1, span=S1)
  -> worker consumes (trace=T1, span=S2)
  -> database call (trace=T1, span=S3)
  -> response completed (trace=T1, span=S4)
~~~

Sampling stack profile có thể cho biết worker tiêu tốn CPU ở đâu. Event trace cho biết request đã chờ trong queue bao lâu và dependency call nào kéo dài.

### Context propagation

Nếu trace context không được truyền qua queue, callback hoặc task boundary, event có thể bị tách khỏi request gốc. Hãy xác minh context propagation trước khi kết luận hai event không liên quan.

## 23. Chọn phương pháp theo câu hỏi

| Câu hỏi | Phương pháp khởi đầu phù hợp | Bổ sung khi cần |
| --- | --- | --- |
| Hàm nào tiêu thụ CPU? | CPU sampling | Hardware counters, call stack |
| Request chờ ở đâu? | Event timing hoặc wall-clock/off-CPU profile | Distributed trace |
| Thread đang block vì gì? | Off-CPU/scheduler events | Lock/I/O event tracing |
| Hàm được gọi bao nhiêu lần? | Entry/exit event hoặc counter instrumentation | Sampling để hiểu chi phí |
| Allocation hotspot ở đâu? | Allocation sampling | Allocation events/heap snapshot |
| GC pause ảnh hưởng request nào? | Runtime GC events kết hợp trace | Thread/CPU profile |
| Hai operation overlap ra sao? | Event timeline | Distributed trace |
| CPU cache miss đến từ đâu? | Hardware-counter sampling | Disassembly và workload analysis |
| Lỗi latency chỉ xảy ra hiếm? | Event tracing có lọc/trigger | Continuous sampling và targeted capture |

Một lựa chọn thực tế là bắt đầu với phương pháp ít gây ảnh hưởng và trả lời được câu hỏi tổng quát. Sau khi xác định vùng nghi vấn, dùng event instrumentation chi tiết hơn tại khu vực đó.

## 24. Kết hợp sampling và event profiling

Một quy trình kết hợp:

1. Dùng sampling trên workload đại diện để tìm hotspot hoặc thread tiêu tốn tài nguyên.
2. Xác định module/hàm hoặc giai đoạn nghi vấn.
3. Bổ sung event instrumentation có mục tiêu quanh operation đó.
4. Ghi start/end, request ID và các dependency liên quan.
5. Dùng timeline để hiểu wait, overlap và thứ tự.
6. Quay lại sampling để xem chi phí tổng thể có thay đổi không.

~~~mermaid
flowchart TD
    A["Workload đại diện"] --> B["Sampling profile"]
    B --> C["Xác định hotspot / thread / module"]
    C --> D["Event instrumentation có mục tiêu"]
    D --> E["Timeline / duration / dependency"]
    E --> F["Giả thuyết và thay đổi"]
    F --> G["Sampling lại để xác minh tổng thể"]
    G --> H["So sánh trước và sau"]
~~~

Không nên instrument mọi function entry/exit trong một ứng dụng lớn nếu không cần thiết. Hãy giới hạn phạm vi, lọc theo request hoặc chỉ bật trong một cửa sổ đo.

## 25. Thiết kế một lần profiling có thể so sánh

Trước khi đo, xác định:

- Câu hỏi cụ thể.
- Workload và input.
- Artifact/build identity.
- Môi trường, runtime và cấu hình.
- Thời lượng warm-up.
- Thời lượng đo.
- Sampling rate hoặc event filters.
- Metric chính và metric phụ.
- Overhead chấp nhận được.
- Điều kiện dừng và cách lưu dữ liệu.

### Giữ điều kiện ổn định

- Dùng cùng artifact hoặc ghi rõ khác biệt.
- Dùng cùng input và dataset.
- Giữ concurrency/load tương đương.
- Cố định cấu hình runtime.
- Ghi CPU model và resource limits.
- Kiểm soát background load nếu có thể.
- Tách warm-up khỏi steady-state measurement.
- Lặp lại nhiều lần.

Nếu workload có cache warm-up, JIT compilation hoặc lazy initialization, không trộn thời gian khởi động với steady-state nếu câu hỏi chỉ nhắm tới xử lý ổn định. Nếu startup performance là mục tiêu, đo riêng startup.

## 26. Đọc và so sánh kết quả

Khi phân tích profile, hãy xem:

- Sample count hoặc event count.
- Total/inclusive và self/exclusive time.
- CPU time so với wall-clock duration.
- Phân bố latency, không chỉ average.
- Thread/process/module attribution.
- Event loss và profiler overhead.
- Thời lượng và workload của từng lần đo.

### Không chỉ nhìn phần trăm

Một hàm chiếm 40% CPU trước tối ưu và 60% sau tối ưu không nhất thiết đã tốn CPU tuyệt đối nhiều hơn. Tổng workload có thể giảm ở các phần khác.

Hãy xem cả:

- Absolute CPU time hoặc cycles.
- Throughput.
- Wall-clock latency.
- CPU utilization.
- Tổng thời gian workload.
- Phân bố và độ biến thiên.

### Amdahl và phần có thể cải thiện

Nếu một phần chỉ chiếm tỷ lệ nhỏ trong tổng thời gian, tối ưu riêng phần đó sẽ có giới hạn đối với mức cải thiện tổng thể. Profile giúp xác định tỷ lệ thực tế, nhưng cần đo end-to-end sau thay đổi để xác nhận.

## 27. Sai lầm thường gặp khi profiling

| Sai lầm | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Coi sample count là function call count | Sample phản ánh trạng thái tại thời điểm lấy mẫu | Dùng event/counter cho call count |
| Dùng CPU profile để giải thích toàn bộ latency | CPU profile có thể bỏ qua thời gian chờ | Dùng wall-clock/off-CPU/event tracing |
| Coi flame graph là timeline | Chiều ngang thường là trọng số, không phải thời gian | Dùng event timeline cho thứ tự |
| Bật mọi event trong thời gian dài | Overhead và dữ liệu có thể quá lớn | Lọc event và giới hạn cửa sổ |
| Bỏ qua lost events | Duration và thứ tự có thể sai | Kiểm tra dropped-event counters |
| So profile của hai workload khác nhau | Khác biệt có thể do input/tải | Cố định workload và môi trường |
| Chỉ nhìn phần trăm | Tổng thời gian có thể đã thay đổi | Xem cả giá trị tuyệt đối |
| Dùng symbol từ build khác | Attribution có thể sai | Đối chiếu artifact identity |
| Không tính overhead của profiler | Instrumentation có thể làm đổi hành vi | Đo baseline và overhead |
| Kết luận từ một lần chạy | Có thể là nhiễu | Lặp lại và xem độ biến thiên |
| Coi mọi event là causal | Timestamp gần nhau không chứng minh quan hệ nhân quả | Dùng ID, parent-child và dependency |

## 28. Ví dụ thực tế

### Ví dụ A — Tìm CPU hotspot trong bộ xử lý dữ liệu

Sampling profile cho thấy nhiều CPU samples nằm trong hàm parse và một vòng lặp chuyển đổi. Nhóm phát triển tối ưu vòng lặp, sau đó lấy sampling profile lại trên cùng dataset để xác minh CPU cycles và throughput.

Event tracing không cần bật cho toàn bộ từng phép tính nhỏ nếu câu hỏi chỉ là hotspot CPU.

### Ví dụ B — Request chậm nhưng CPU thấp

Request mất 1,2 giây wall-clock nhưng CPU time chỉ 70 ms. CPU sampling không cho thấy hotspot lớn. Event trace cho thấy request chờ queue 500 ms và database call 600 ms.

Hướng điều tra chuyển sang queue capacity, connection pool và database latency thay vì tối ưu vòng lặp CPU.

### Ví dụ C — Lock contention

On-CPU profile cho thấy thread xử lý request tiêu thụ ít CPU. Off-CPU profile cho thấy nhiều thời gian chờ. Lock events cho thấy một mutex bị giữ lâu bởi thread cập nhật cache.

Timeline giúp xác định critical section và số request bị ảnh hưởng.

### Ví dụ D — Allocation hotspot

Allocation sampling cho thấy một hàm tạo nhiều object nhỏ. Heap snapshot lại cho thấy các object đó phần lớn được giải phóng nhanh, còn một cache khác giữ memory lâu dài.

Hai profile trả lời hai câu hỏi khác nhau: allocation rate và retained memory.

### Ví dụ E — Event bị mất

Profiler ghi function start nhưng một số function end không xuất hiện. Buffer collector báo dropped events khi tải tăng. Duration tổng hợp từ các cặp thiếu không đáng tin cậy.

Nhóm giảm event volume, tăng buffer hoặc giới hạn instrumentation theo request để lấy trace đầy đủ hơn.

### Ví dụ F — Sampling bỏ lỡ operation ngắn

Một callback rất ngắn nhưng được gọi nhiều lần. Sampling thưa ít khi bắt đúng callback, khiến nó trông như không đáng kể. Event counter tại callback cho thấy call count rất cao; sampling có mục tiêu hoặc event duration giúp đánh giá chi phí tổng.

## 29. Nguyên tắc thực hành

1. **Bắt đầu từ câu hỏi:** chọn dữ liệu cần thiết để trả lời, không thu thập mọi thứ.
2. **Dùng sampling để tìm hotspot:** đặc biệt với CPU và workload lớn.
3. **Dùng event data để hiểu operation:** count, duration, lifecycle, wait và thứ tự.
4. **Phân biệt profile với trace:** biết dữ liệu đã được tổng hợp hay giữ theo timeline.
5. **Tách CPU time và wall-clock time:** chọn on-CPU, off-CPU hoặc wall-clock theo vấn đề.
6. **Hiểu sampling là thống kê:** ghi số mẫu, thời lượng và tính đại diện.
7. **Kiểm tra event loss:** buffer đầy hoặc dropped events có thể làm kết quả sai.
8. **Đo overhead:** profiler có thể thay đổi timing và contention.
9. **Dùng ID để ghép event:** không ghép start/end chỉ bằng tên hoặc thứ tự toàn cục.
10. **Dùng đúng clock:** ưu tiên monotonic clock cho duration trong cùng miền thời gian.
11. **Đối chiếu symbol đúng binary:** tránh attribution sai do artifact mismatch.
12. **Đọc đúng visualization:** flame graph không phải timeline.
13. **Kết hợp phương pháp:** sampling để khoanh vùng, event tracing để giải thích.
14. **Giữ workload ổn định:** cùng artifact, input, config và tải khi so sánh.
15. **Đo lại end-to-end:** xác minh throughput, latency và resource usage sau tối ưu.

## 30. Bài tập tự kiểm tra

**Câu 1.** Sampling profiler ghi lại điều gì?

**Gợi ý trả lời:** Trạng thái chương trình tại những thời điểm lấy mẫu, thường gồm instruction pointer, thread và call stack; tập mẫu được dùng để ước lượng mức sử dụng tài nguyên.

**Câu 2.** Vì sao sample count không phải function call count?

**Gợi ý trả lời:** Một call dài có thể nhận nhiều mẫu, còn nhiều call rất ngắn có thể không được lấy mẫu lần nào.

**Câu 3.** Event-based profiler cần gì để tính duration một operation?

**Gợi ý trả lời:** Event start/end được ghép đúng bằng operation ID và timestamp từ clock phù hợp; cần xử lý event thiếu hoặc trùng.

**Câu 4.** CPU profile có giải thích được request chờ network không?

**Gợi ý trả lời:** Không đầy đủ. Cần wall-clock, off-CPU hoặc event tracing để quan sát thời gian chờ và dependency.

**Câu 5.** Vì sao event-based collection có thể làm chương trình chậm?

**Gợi ý trả lời:** Mỗi event cần tạo record, lấy timestamp, ghi buffer và có thể đồng bộ hoặc thu stack; event dày làm overhead tăng.

**Câu 6.** Flame graph có biểu diễn thứ tự theo thời gian không?

**Gợi ý trả lời:** Thông thường không. Chiều ngang biểu diễn sample count hoặc trọng số; timeline mới biểu diễn thứ tự sự kiện.

**Câu 7.** Vì sao phải kiểm tra dropped events?

**Gợi ý trả lời:** Event bị mất có thể làm sai count, duration và quan hệ start/end.

**Câu 8.** Khi nào nên kết hợp sampling với event tracing?

**Gợi ý trả lời:** Khi sampling đã khoanh vùng hotspot nhưng cần biết operation, dependency, wait hoặc thứ tự cụ thể gây ra chi phí.

**Câu 9.** Cần giữ điều kiện nào để so sánh hai profile?

**Gợi ý trả lời:** Artifact, workload/input, config, môi trường, concurrency, warm-up và cửa sổ đo phải tương đương hoặc khác biệt phải được ghi rõ.

## 31. Ghi nhớ

**Sampling profiling** quan sát trạng thái chương trình tại các thời điểm được chọn và dùng tập mẫu để ước lượng nơi thời gian hoặc tài nguyên được tiêu thụ. Nó phù hợp để tìm hotspot trên workload rộng nhưng có thể bỏ lỡ event ngắn, phụ thuộc chất lượng stack và chịu sampling bias.

**Event-based profiling** ghi nhận các sự kiện cụ thể để đếm, đo duration và hiểu vòng đời hoặc thứ tự hoạt động. Nó cung cấp chi tiết tốt hơn cho operation được instrument nhưng có thể tạo overhead, dữ liệu lớn và event loss. Hãy phân biệt event profile với trace, CPU time với wall-clock time, flame graph với timeline. Bắt đầu bằng sampling để khoanh vùng khi phù hợp, bổ sung event data có mục tiêu để giải thích nguyên nhân, rồi đo lại trên cùng workload để xác nhận cải thiện.
