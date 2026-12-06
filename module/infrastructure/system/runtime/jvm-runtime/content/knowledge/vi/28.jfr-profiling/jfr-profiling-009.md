# Giới hạn độ chính xác, sai lệch lấy mẫu và chi phí của profiler

## Mục tiêu bài học

Profiler giúp tìm phần code tiêu thụ CPU, tạo allocation, chờ lock hoặc thực hiện I/O. Tuy nhiên, profiler không phải một chiếc đồng hồ ghi chính xác mọi lệnh và mọi method call. Nhiều profiler hiện đại dùng sampling: định kỳ lấy mẫu stack của các thread đang hoạt động rồi suy luận xu hướng từ tập mẫu. Cách này thường có overhead thấp hơn việc instrument mọi lần gọi, nhưng kết quả là ước lượng thống kê.

Nếu đọc flame graph như một phép đo thời gian tuyệt đối, hoặc coi số sample là số lần method được gọi, ta có thể đưa ra kết luận sai. Sampling có thể bỏ sót đoạn code ngắn, thiên lệch về thread đang chạy, không phản ánh thời gian chờ nếu chỉ dùng CPU samples, và bị ảnh hưởng bởi sample period, JIT, stack depth, native frames, workload phase và số lượng mẫu.

Bài học này tập trung vào giới hạn độ chính xác, sampling bias và chi phí của profiler, đặc biệt khi dùng Java Flight Recorder (JFR) để phân tích JVM. Bạn sẽ học cách chọn loại profiling theo câu hỏi, hiểu dữ liệu được đo và chưa được đo, thiết kế phép thử lặp lại, kiểm tra overhead và báo cáo kết quả với mức độ tin cậy phù hợp.

Sau bài học, bạn có thể:

- Phân biệt sampling profiler, instrumentation profiler và event-based recording.
- Giải thích vì sao sample count không phải số lần gọi method hoặc thời gian chính xác.
- Nhận diện bias do sample interval, workload ngắn, thread state, native code và stack truncation.
- Phân biệt CPU profiling với wall-clock/latency profiling.
- Hiểu giới hạn của JFR execution, allocation, lock, thread và I/O events.
- Chọn event settings, threshold, stack trace và recording duration phù hợp.
- Đọc flame graph, self time và inclusive time đúng cách.
- Đánh giá overhead CPU, allocation, memory, safepoint coordination và I/O.
- Thiết kế baseline/A-B benchmark và kiểm tra độ ổn định của kết quả.
- Viết kết luận profiling có nêu uncertainty, phạm vi và giới hạn.

## 1. Profiler đo điều gì?

Profiler là công cụ thu thập bằng chứng về hoạt động của chương trình để xác định nơi sử dụng tài nguyên hoặc gây chậm. Các nhóm phổ biến:

- **CPU profiler:** tìm code path tiêu thụ CPU.
- **Wall-clock profiler:** quan sát thời gian thực trôi qua trong operation, kể cả lúc thread chờ.
- **Allocation profiler:** xác định nơi tạo object hoặc lượng allocation ước tính.
- **Lock/contention profiler:** quan sát thời gian chờ monitor, lock hoặc park.
- **I/O profiler:** quan sát file/socket operation và thời gian chờ.
- **Method tracing/instrumentation:** ghi nhận các lần method được gọi trong phạm vi đã instrument.
- **Event recorder:** ghi event runtime theo timestamp, như JFR.

Một profiler có thể hỗ trợ nhiều loại dữ liệu nhưng không có nghĩa mọi dữ liệu đều được thu cùng độ chính xác hoặc cùng overhead.

### 1.1. Sampling profiler

Sampling profiler định kỳ quan sát trạng thái của một tập thread. Với CPU profiling, công cụ thường lấy stack của thread đang thực thi tại các thời điểm lấy mẫu. Stack được ghi nhận nhiều lần sẽ có trọng số lớn hơn trong kết quả.

Ví dụ:

~~~text
Sample 1: RequestHandler -> parse -> normalize -> tokenize
Sample 2: RequestHandler -> parse -> normalize -> tokenize
Sample 3: RequestHandler -> databaseCall -> driverRead
Sample 4: RequestHandler -> parse -> normalize -> tokenize
~~~

Trong tập bốn mẫu, nhánh parse xuất hiện ba lần. Điều này gợi ý nhánh parse tiêu thụ nhiều CPU trong khoảng quan sát. Nó không chứng minh method parse được gọi đúng ba lần hoặc dùng chính xác 75% CPU.

### 1.2. Instrumentation profiler

Instrumentation profiler chèn probe hoặc wrapper vào method, bytecode, native boundary hoặc API được theo dõi. Mỗi lần đi qua probe có thể được ghi nhận.

Ưu điểm:

- Có thể đếm số lần gọi trong phạm vi instrument.
- Có thể đo thời gian vào/ra method.
- Có thể ghi tham số hoặc context nếu cấu hình cho phép.

Chi phí và giới hạn:

- Probe chạy trên mỗi invocation nên overhead tăng theo call frequency.
- Có thể làm thay đổi inlining, JIT compilation và code layout.
- Có thể tạo allocation, lock contention hoặc I/O.
- Có thể không bao phủ code native hoặc code không được instrument.
- Có thể làm thay đổi timing và che/mở race condition.

Instrumentation không mặc nhiên là phép đo tuyệt đối. Clock resolution, nested calls, async handoff và phần code ngoài phạm vi instrument vẫn ảnh hưởng kết quả.

### 1.3. Event-based recording

JFR ghi event từ JVM và các thành phần đã instrument. Event có thể là một lần GC, thread park, monitor contention, allocation sample hoặc I/O operation tùy JDK và recording settings.

Event-based recording có thể cung cấp timestamp, duration, thread và stack trace. Tuy nhiên:

- Không phải mọi hoạt động đều có event.
- Một số event có threshold.
- Một số dữ liệu là sample thay vì ghi mọi lần xảy ra.
- Stack trace có thể bị giới hạn.
- Event có thể bị mất hoặc bị loại theo buffer/recording policy.
- Event detail cao hơn có thể tăng overhead và file size.

## 2. Sampling là ước lượng thống kê

### 2.1. Sample count không phải invocation count

Giả sử method A được gọi một triệu lần nhưng mỗi lần chỉ mất vài microsecond. Method B chỉ được gọi một nghìn lần nhưng mỗi lần chạy 5 ms. CPU samples có thể cho thấy B chiếm nhiều hơn A vì profiler quan sát thời gian thread ở B nhiều hơn.

Vì vậy:

- Số sample ở một frame không phải số lần method được gọi.
- Tỷ lệ sample không tự động bằng tỷ lệ wall-clock latency.
- Tỷ lệ CPU samples thường ước lượng phân bố CPU execution trong phạm vi được sample.
- Không dùng CPU flame graph để suy ra số request hoặc invocation nếu không có instrumentation/counter riêng.

### 2.2. Vì sao sampling hoạt động?

Nếu các sample được lấy đủ nhiều, phân bố sample có thể xấp xỉ phân bố thời gian thread dành cho các code path. Một code path tiêu thụ nhiều CPU có xác suất được bắt gặp cao hơn.

Độ tin cậy tăng khi:

- Workload đại diện và ổn định.
- Recording đủ dài để có nhiều mẫu.
- Sample frequency phù hợp.
- Không có một phase ngắn chi phối kết quả.
- Có nhiều lần chạy độc lập.
- Các stack frame được phân giải đúng.

Đây là ước lượng, không phải bảo đảm. Những đoạn code ngắn hoặc hiếm có thể không xuất hiện dù chúng quan trọng với một request cụ thể.

### 2.3. Sample size và uncertainty

Với ít sample, một vài quan sát có thể làm thay đổi phần trăm đáng kể. Khi sample count tăng, kết quả thường ổn định hơn, nhưng không sửa được bias có hệ thống như chỉ sample thread đang chạy khi câu hỏi thực tế là thời gian chờ.

Ví dụ:

| Số mẫu | Mẫu của method X | Tỷ lệ quan sát |
|---:|---:|---:|
| 20 | 8 | 40% |
| 100 | 37 | 37% |
| 1.000 | 365 | 36,5% |
| 10.000 | 3.590 | 35,9% |

Các tỷ lệ trên minh họa sự ổn định khi tăng mẫu, không phải ngưỡng đảm bảo thống kê. Nếu workload thay đổi hoặc sample bị thiên lệch, thêm mẫu có thể chỉ làm kết quả sai lệch trở nên ổn định hơn.

## 3. Các dạng sampling bias

### 3.1. Đoạn code ngắn và hiếm

Một method chỉ chạy trong 200 microsecond mỗi request có thể hiếm khi được bắt gặp bởi CPU sampling có chu kỳ vài millisecond. Nếu method đó là bước xác thực quan trọng nhưng chạy trên mỗi request, nó có thể ít xuất hiện trong flame graph.

Nếu cần đo invocation count hoặc latency của operation ngắn, dùng application metric, tracing hoặc instrumentation có phạm vi hẹp. Không tăng sample frequency vô hạn để cố bắt mọi method.

### 3.2. Periodic workload và aliasing

Nếu workload lặp theo chu kỳ gần với sample interval, sample có thể thường xuyên rơi vào cùng pha hoặc bỏ qua một pha khác. Đây là dạng aliasing.

Ví dụ, một task chạy 2 ms mỗi 100 ms và profiler sample theo một lịch cố định có thể không bắt đúng task nếu hai lịch luôn lệch nhau. Thay đổi duration, sample period hoặc dùng nhiều lần chạy có thể giúp phát hiện hiện tượng này.

### 3.3. Thread state bias

CPU sampling thường tập trung vào thread đang thực thi. Thread đang chờ monitor, park trên lock, ngủ, chờ socket/file I/O hoặc chờ queue/future có thể không đóng góp vào CPU execution samples trong thời gian chờ.

Nếu vấn đề là request mất 800 ms vì chờ database, CPU flame graph có thể không cho thấy database wait chiếm 800 ms. Để phân tích latency, cần kết hợp event có duration như socket read, file read, monitor enter, thread park, application trace hoặc wall-clock profiling.

### 3.4. Workload phase bias

Nếu recording bao gồm startup, warm-up và steady state, các phase có hành vi rất khác nhau có thể bị trộn vào cùng flame graph.

Ví dụ:

- Startup: class loading, verification và JIT compilation.
- Warm-up: tiered compilation và profile collection.
- Steady state: request processing.
- Shutdown: cleanup, executor termination và resource close.

Tách phase bằng timestamp, recording riêng hoặc custom event. Không so sánh hai profile nếu một profile có startup còn profile kia chỉ có steady state.

### 3.5. Native code và boundary

Stack sample có thể không phân giải đầy đủ native frames nếu symbol thiếu, frame unwinding không hỗ trợ hoặc profiler settings không thu native stack. Một Java method gọi native function có thể xuất hiện như một boundary mà phần CPU trong native library không được thể hiện chi tiết.

Khi nghi native CPU:

- Xác minh native method sampling hoặc native stack support của profiler.
- Cài đặt debug symbols phù hợp nếu công cụ cần.
- Dùng OS profiler/native profiler khi cần.
- Correlate với JFR native events và library metrics nếu có.

Không kết luận native code không tốn CPU chỉ vì flame graph Java không có frame chi tiết.

### 3.6. Stack truncation và inlining

Stack depth limit có thể cắt mất caller hoặc callee. JIT inlining có thể làm stack biểu diễn khác source-level call tree. Một số profiler có thể tái dựng logical frames, một số hiển thị compiled frames hoặc frame đã bị inline theo cách riêng.

Khi đọc stack:

- Xem profiler có hiển thị inlined frames không.
- Kiểm tra stack depth limit.
- Đối chiếu source, JIT compilation log hoặc profiler metadata.
- Tránh so sánh flame graph từ công cụ khác nhau nếu stack reconstruction khác nhau.

### 3.7. Safepoint và runtime activity

Một số profiler operation có thể chịu ảnh hưởng từ safepoint, thread suspension, runtime scheduling hoặc collector behavior. Không mặc định mọi sample được lấy trong điều kiện giống hệt nhau.

Nếu profile xuất hiện nhiều runtime/VM frames, phân biệt chi phí của application, GC, compiler, class loading và runtime support. Kiểm tra event settings và cách profiler lấy sample trước khi gán toàn bộ CPU cho business code.

## 4. CPU time và wall-clock time không giống nhau

### 4.1. CPU profiling

CPU profile trả lời: “Thread đang dùng CPU ở đâu?”

Nó hữu ích khi CPU process cao, throughput thấp do tính toán, một code path tiêu thụ nhiều cycles, hoặc có hot loop, parsing, compression, serialization hay hashing.

CPU profile không trực tiếp cho biết thời gian request bị block.

### 4.2. Wall-clock profiling

Wall-clock profile trả lời: “Thời gian thực trôi qua của operation nằm ở đâu?”

Nó có thể bao gồm CPU execution, monitor/lock wait, thread park, socket/file I/O, scheduler delay, queue wait, sleep hoặc timer wait.

Wall-clock profile cần định nghĩa rõ cách lấy mẫu thread và cách tính trạng thái. Không phải mọi profiler hoặc JFR recording mặc định đều cung cấp wall-clock flame graph hoàn chỉnh.

### 4.3. Ví dụ request chậm vì chờ I/O

Một request mất 500 ms:

~~~text
CPU work             35 ms
Database/socket wait 420 ms
Queue/scheduler       25 ms
Total                480 ms
Other/measurement     20 ms
~~~

CPU flame graph có thể cho thấy parse và serialization chiếm phần lớn 35 ms CPU. Nó không cho thấy 420 ms chờ database nếu profiler chỉ sample executing stacks.

Để giải thích latency, kết hợp request trace, socket read events, connection pool wait và CPU profile.

### 4.4. Không cộng các loại thời gian sai cách

CPU time của nhiều thread có thể cộng vượt wall-clock duration vì các thread chạy song song. Wall-clock latency của một request có thể chứa thời gian chờ và overlap với operation khác. Không cộng CPU time toàn process rồi gọi đó là request duration.

## 5. JFR và các nhóm event

JFR là event recorder tích hợp trong nhiều JDK HotSpot distribution. Các event và settings cụ thể phụ thuộc JDK vendor/version.

### 5.1. Execution samples

Event như §jdk.ExecutionSample§ ghi nhận stack sample của thread đang thực thi. Nó hữu ích để ước lượng nơi CPU execution tập trung.

Giới hạn:

- Là sample, không phải record mọi method invocation.
- Không đại diện đầy đủ thời gian thread đang blocked/parked.
- Phụ thuộc sample period, recording duration và workload.
- Có thể bị ảnh hưởng bởi native frame visibility và stack depth.
- Không phải phép đo CPU cycle chính xác cho từng method.

### 5.2. Allocation events

JFR có event allocation dạng sample và một số event liên quan TLAB/outside-TLAB tùy JDK/settings. Cần phân biệt:

- **Allocation sample:** mẫu thống kê để ước lượng nơi allocation xảy ra và trọng số byte.
- **Allocation event theo TLAB:** event gắn với hoạt động cấp phát hoặc refill TLAB theo semantics của event/JDK.
- **Object count chính xác:** không thể suy ra từ mọi allocation sample.
- **Retained heap:** không được xác định chỉ từ allocation profile; object có thể được thu hồi ngay hoặc được giữ lâu.

Dùng allocation profiling để tìm code path tạo nhiều bytes hoặc object, rồi dùng heap analysis nếu cần biết object nào còn sống và ai giữ chúng.

### 5.3. Lock và thread events

Các event như monitor contention, thread park, sleep hoặc thread lifecycle có thể giúp giải thích chờ đợi. Event availability và threshold phụ thuộc JDK.

Một event có threshold có thể chỉ ghi operation dài hơn ngưỡng. Nếu threshold là 10 ms, hàng nghìn lần chờ 1 ms có thể không xuất hiện. Đặt threshold thấp hơn làm tăng event volume và overhead.

### 5.4. File và socket I/O

JFR có thể ghi một số file/socket I/O events tùy JDK, event settings và threshold. Các event này giúp xác định operation chậm, nhưng không thay thế distributed tracing hoặc server-side database telemetry.

Không giả định JFR ghi mọi syscall hoặc toàn bộ network packet. Event có thể chỉ ghi metadata và duration của operation được runtime instrument.

### 5.5. GC và safepoint events

GC events mô tả collection và phase; safepoint events mô tả thời gian đạt/thoát safepoint hoặc các khoảng liên quan theo event có sẵn. Dùng chúng để phân biệt thời gian chờ đạt safepoint, thời gian operation tại safepoint, concurrent GC work và application execution bị ảnh hưởng.

Tên và chi tiết event thay đổi theo JDK. Kiểm tra metadata của recording trước khi viết parser phụ thuộc schema.

## 6. JFR settings: độ chi tiết và chi phí

### 6.1. Default và profile settings

JDK thường cung cấp recording configuration như §default§ và §profile§. Tên, event và threshold cụ thể có thể thay đổi theo JDK.

Thông thường, profile settings thu nhiều dữ liệu chi tiết hơn default settings. Điều đó có thể giúp tìm nguyên nhân nhanh hơn nhưng tăng event volume, stack trace collection và file size.

Không giả định profile settings có cùng overhead ở mọi JDK hoặc mọi workload.

### 6.2. Event enablement

Bật một event chỉ khi nó giúp trả lời câu hỏi. Ví dụ:

- CPU hotspot: execution sampling.
- Allocation pressure: allocation sampling.
- Lock wait: monitor contention và thread park events.
- I/O latency: file/socket events.
- GC pause: GC và safepoint events.

Bật tất cả event với stack trace ở mức chi tiết nhất có thể tạo nhiều dữ liệu mà không tăng giá trị điều tra tương ứng.

### 6.3. Threshold

Threshold lọc event duration hoặc điều kiện theo event settings. Threshold cao giảm volume nhưng có thể bỏ qua operation ngắn. Threshold thấp tăng visibility nhưng có thể tăng overhead và file size.

Chọn threshold theo SLA và câu hỏi. Nếu request SLA 100 ms, threshold 1 giây không hữu ích để tìm wait ảnh hưởng request; nhưng threshold 1 microsecond cho mọi I/O có thể tạo lượng event rất lớn.

### 6.4. Stack trace

Stack trace giúp xác định call path nhưng tốn chi phí thu thập và lưu trữ. Không cần stack trace cho mọi event nếu chỉ cần tổng số hoặc duration.

Có thể bắt đầu với profile tiêu chuẩn, xem event nào có ích, rồi chỉ tăng detail ở event cần thiết.

### 6.5. Sample period và duration

Sample period ngắn hơn thường tạo nhiều mẫu hơn và tăng khả năng quan sát đoạn ngắn, nhưng cũng tăng overhead và event volume. Sample period dài hơn giảm chi phí nhưng tăng sai số và nguy cơ bỏ sót.

Recording duration dài tăng sample count và khả năng bắt workload hiếm, nhưng cũng trộn nhiều phase và tạo file lớn. Chọn cửa sổ steady-state hoặc chia recording theo phase.

## 7. Chi phí của profiler

### 7.1. CPU cost

Profiler có thể dùng CPU cho sampling timer, stack walking, event generation, stack trace collection, filtering, aggregation và serialization.

Overhead tăng theo sample frequency, số thread, stack depth, số event được bật, tỷ lệ event xảy ra, số stack trace được ghi và cách profiler xử lý native frames.

### 7.2. Allocation và GC cost

Profiler hoặc agent có thể tạo object để lưu sample, metadata, trace context và event payload. Nếu telemetry được export liên tục, serialization và queueing cũng có thể tạo allocation.

Allocation do profiler có thể làm tăng GC activity, từ đó ảnh hưởng chính workload đang được đo. Theo dõi allocation rate, heap, GC frequency và profiler-specific metrics nếu có.

### 7.3. Memory và buffer cost

JFR sử dụng recording buffers và có thể ghi chunk ra disk. Profiler khác có thể giữ sample buffer, symbol table, call tree hoặc trace queue.

Buffer quá nhỏ có thể làm mất dữ liệu hoặc ghi đè dữ liệu cũ theo policy; buffer quá lớn tăng memory footprint. Kiểm tra recording mode, retention và buffer settings của runtime.

### 7.4. I/O và storage

Disk recording, export profile và ghi flame graph có thể tạo I/O. File size phụ thuộc event rate, stack trace, duration và compression.

Nếu recording liên tục, cần rotation/retention. Nếu recording theo incident, giới hạn duration và xác minh free space.

### 7.5. Safepoint và pause

Một số profiler operation cần phối hợp với JVM hoặc thu stack theo cơ chế có thể tương tác với safepoint. Một số sampling profiler dùng cơ chế khác và có thể tránh một số loại pause. Không áp dụng một tuyên bố chung cho mọi profiler.

Phân biệt:
- Overhead CPU liên tục.
- Pause do JVM coordination.
- Thời gian command/capture.
- Thời gian ghi file.
- Latency tăng do contention trên CPU/I/O.

Đo từng loại nếu công cụ và runtime expose.

### 7.6. Observer effect

Profiler làm thay đổi hệ thống được đo. Nếu profiler tăng CPU 5%, application có thể nhận ít CPU hơn; nếu thêm instrumentation vào hot method, thời gian method có thể tăng đáng kể; nếu tăng allocation, GC behavior có thể đổi.

Kết quả profile có thể khác production behavior khi profiler tắt. Báo cáo phải ghi profiler, settings và overhead quan sát được.

## 8. Flame graph và cách đọc đúng

Flame graph thường biểu diễn stack frames được gộp từ sample. Chiều ngang biểu thị trọng số sample, không phải thứ tự thời gian. Chiều dọc biểu thị call stack.

### 8.1. Self weight và inclusive weight

- **Self weight:** sample được quy cho frame đó mà không tính các descendant frames.
- **Inclusive weight:** tổng trọng số của frame và các descendant trong stack.

Một method có inclusive weight lớn có thể chỉ là caller của nhiều method tốn CPU. Xem self weight để xác định frame thực sự tiêu thụ CPU trong cách aggregate của công cụ.

### 8.2. Chiều ngang không phải timeline

Hai frame nằm cạnh nhau không có nghĩa chúng chạy liên tiếp theo thời gian. Flame graph gộp stack theo cấu trúc call tree.

Dùng JFR event timeline hoặc trace view để biết thứ tự sự kiện.

### 8.3. Width là trọng số sample

Nếu một nhánh chiếm 40% chiều ngang, cách diễn giải an toàn là nhánh đó chiếm khoảng 40% trọng số sample trong profile đã lọc. Không kết luận nó chiếm chính xác 40% request latency hoặc 40% wall-clock time toàn hệ thống.

### 8.4. Caller không nhất thiết là bottleneck

Một frame trên cùng có inclusive weight cao nhưng self weight thấp có thể chỉ là entry point. Tìm các descendant có self weight cao và kiểm tra source/algorithm.

### 8.5. So sánh flame graph

Khi so sánh hai profile, dùng cùng JDK/vendor/version, profiler/settings, workload, concurrency, data set, thời lượng, phase, filter, stack depth và cách tính weight.

Nếu một profile có sample count thấp hơn nhiều, khác biệt width có thể chỉ do noise.

## 9. Chọn profiler theo câu hỏi

| Câu hỏi | Loại dữ liệu phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Code path nào tiêu thụ CPU? | CPU sampling/JFR execution samples | Không cho biết toàn bộ wait time |
| Request chậm vì chờ đâu? | Wall-clock profile, trace, duration events | Cần instrumentation/event coverage |
| Method được gọi bao nhiêu lần? | Counter/instrumentation có phạm vi rõ | Probe có overhead và chỉ đếm scope được instrument |
| Allocation đến từ đâu? | JFR allocation samples/profiler | Sample/weight không phải mọi object count chính xác |
| Object nào còn sống? | Heap dump và heap analysis | Snapshot có chi phí; không phải allocation profile |
| Lock nào gây chờ? | JFR contention/park events, thread dump | Threshold có thể bỏ qua wait ngắn |
| Native library dùng CPU ở đâu? | Native-aware profiler/JFR native sampling nếu hỗ trợ | Cần symbols và stack support |
| GC ảnh hưởng latency thế nào? | JFR GC/safepoint events, GC logs | Event semantics tùy collector/JDK |

Không chọn công cụ theo mức độ phổ biến. Chọn theo câu hỏi và độ chính xác cần thiết.

## 10. Quy trình profiling có thể tái hiện

### Bước 1: Viết câu hỏi và giả thuyết

Ví dụ:
- “JSON parser chiếm CPU trong request path.”
- “Request p99 tăng do thread chờ connection pool.”
- “Một code path tạo quá nhiều temporary objects.”
- “Native compression library tiêu thụ CPU.”

Giả thuyết phải chỉ rõ metric nào sẽ xác nhận hoặc bác bỏ nó.

### Bước 2: Xác định môi trường

Ghi JDK vendor/full version/VM, OS/architecture/container limits, CPU quota/memory limit/GC collector, application/dependency/profiler version, JVM flags/JFR settings và workload/concurrency/duration.

### Bước 3: Tạo baseline không profiler

Chạy workload đại diện khi profiler tắt hoặc ở mức tối thiểu. Ghi throughput, latency distribution, CPU, allocation, GC và memory.

Baseline này dùng để đo overhead của profiler.

### Bước 4: Warm-up và tách phase

Chờ class loading/JIT warm-up theo quy trình cố định. Không gộp startup và steady state nếu câu hỏi chỉ liên quan steady state.

Ghi timestamp khi bắt đầu workload, warm-up kết thúc và recording bắt đầu/kết thúc.

### Bước 5: Chọn loại profile tối thiểu

- CPU: execution samples.
- Allocation: allocation sampling.
- Wait/lock: duration events và thread states.
- I/O: file/socket events.
- Full request latency: tracing hoặc wall-clock instrumentation.

Chỉ bật event cần thiết.

### Bước 6: Chọn sample period, threshold và duration

Chọn period đủ chi tiết nhưng không tạo overhead quá lớn. Chọn threshold theo SLA và tần suất event. Chạy đủ lâu để có số mẫu có ý nghĩa, nhưng tách phase và không ghi vô hạn.

### Bước 7: Chạy nhiều lượt

Lặp lại ít nhất vài lượt độc lập. So sánh phân bố sample, throughput và latency. Nếu kết quả thay đổi lớn giữa các lượt, tìm nguyên nhân noise/workload drift trước khi kết luận.

### Bước 8: Kiểm tra overhead

So sánh baseline và profiler-on: CPU utilization, throughput, p50/p95/p99, allocation rate và GC, RSS và recording buffer, disk I/O và file growth, application error rate.

Nếu profiler làm thay đổi workload vượt ngưỡng chấp nhận, giảm detail/frequency hoặc dùng phương pháp khác.

### Bước 9: Đọc profile và xác minh độc lập

Tìm hot frames, kiểm tra self/inclusive weight, xác minh source code và dùng metric/trace khác để xác nhận. Không sửa code chỉ vì một frame rộng trong một lần profile.

### Bước 10: Ghi giới hạn và kết luận

Ghi số mẫu, thời lượng, sample period, event threshold, profiler settings, overhead, workload và những gì công cụ không đo được.

## 11. Ví dụ thu JFR và kiểm tra dữ liệu

### 11.1. Recording có thời hạn

Ví dụ trên JDK có hỗ trợ JFR command tương ứng:

~~~bash
jcmd <pid> JFR.start name=cpu-profile settings=profile duration=90s filename=cpu-profile.jfr
~~~

Trước khi chạy, kiểm tra:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Tên settings, option và command behavior phụ thuộc JDK. Không giả định mọi vendor build có cùng cấu hình.

### 11.2. Xem summary và event metadata

~~~bash
jfr summary cpu-profile.jfr
jfr metadata cpu-profile.jfr
~~~

Summary giúp xem recording duration, event counts và metadata tổng quát. Metadata cho biết event type và fields của recording đó.

### 11.3. In một nhóm event

~~~bash
jfr print --events jdk.ExecutionSample cpu-profile.jfr
~~~

Cú pháp jfr print và event names cần kiểm tra theo tool version. Output có thể lớn; lọc theo event, thread hoặc thời gian nếu công cụ hỗ trợ.

### 11.4. Phân tích trong Java Mission Control

JMC có thể hiển thị event timeline, threads, hot methods, allocation và GC. Các tab/visualization phụ thuộc JMC/JDK version và event data có trong recording.

Đọc metadata và recording settings trước khi diễn giải một chart trống; event có thể chưa được bật hoặc không xuất hiện trong workload.

## 12. Ví dụ: CPU hotspot hay latency bottleneck?

Một API có p99 900 ms nhưng CPU trung bình chỉ 35%.

1. Thu request latency histogram và distributed trace.
2. Lấy JFR execution samples để xem CPU hot path.
3. Thu socket read, thread park và monitor events nếu cần.
4. So sánh thread đang chạy với thread đang chờ.
5. Kiểm tra connection pool pending/acquire wait.
6. Xác định phần lớn 900 ms nằm ở CPU, lock, I/O hay queue.
7. Chọn cách sửa theo phần thời gian đã xác nhận.

Nếu CPU profile cho thấy JSON serialization chiếm 20% CPU, tối ưu serializer có thể giảm CPU nhưng không nhất thiết giải quyết 700 ms chờ database. Cần phân biệt bottleneck CPU với bottleneck latency.

## 13. Ví dụ: allocation sample và retained heap

Một JFR allocation profile cho thấy method buildResponse có trọng số allocation lớn.

Điều đó gợi ý method tạo nhiều bytes hoặc object trong cửa sổ profile. Nó chưa cho biết bao nhiêu object còn sống sau GC, object nào được giữ bởi cache, có memory leak hay không, retained heap chính xác của method, hoặc object có được escape analysis/TLAB xử lý theo cách nào.

Bước tiếp theo:

1. Xác nhận allocation sample đủ lớn và lặp lại qua nhiều lượt.
2. Xem object types và allocation weight.
3. Kiểm tra code path và lifetime dự kiến.
4. Nếu nghi retention, thu heap dump có kế hoạch.
5. Dùng dominator/GC roots để tìm owner giữ object.
6. So sánh heap sau GC và retained size.

Allocation pressure và retained heap là hai câu hỏi khác nhau.

## 14. Ví dụ: chọn threshold cho lock contention

Giả sử SLA request p99 là 200 ms và nghi một lock gây wait.

- Threshold 100 ms giúp tập trung vào các wait lớn có khả năng ảnh hưởng SLA.
- Threshold 10 ms có thể tìm nhiều wait vừa nhưng tạo event nhiều hơn.
- Threshold 1 ms có thể làm recording dày và khó phân tích nếu lock được dùng thường xuyên.

Bắt đầu với threshold có ý nghĩa đối với SLA, sau đó giảm nếu cần phân tích wait ngắn. Kết hợp thread dump để xem owner và JFR event timeline để xem duration.

Threshold chỉ lọc event theo điều kiện đã cấu hình; nó không chứng minh các wait ngắn hơn không tồn tại.

## 15. Đo overhead bằng A/B

### 15.1. Thiết kế thử nghiệm

- **A:** profiler tắt hoặc dùng cấu hình tối thiểu.
- **B:** profiler bật với settings dự kiến triển khai.

Giữ nguyên JDK, flags, workload, CPU quota, memory limit, dataset, concurrency và thời gian chạy.

### 15.2. Metric cần so sánh

| Metric | Điều cần quan sát |
|---|---|
| Throughput | Có giảm khi profiler bật không? |
| p50/p95/p99 | Có tăng latency không? |
| CPU process | Profiler chiếm thêm bao nhiêu CPU? |
| Allocation rate | Profiler có tạo thêm object không? |
| GC frequency/pause | Monitoring làm GC behavior thay đổi không? |
| RSS/heap | Recording buffer hoặc agent có tăng memory không? |
| Disk I/O | Recording có gây storage contention không? |
| File size | Event volume có vượt budget không? |
| Error rate | Profiler có làm timeout hoặc overload không? |

### 15.3. Lặp lại và kiểm soát noise

Chạy nhiều lượt A/B theo thứ tự thay đổi hoặc xen kẽ để giảm ảnh hưởng drift. Warm-up giống nhau. Không chạy A vào giờ thấp điểm và B vào giờ cao điểm rồi quy toàn bộ khác biệt cho profiler.

### 15.4. Đặt ngân sách overhead

Đặt tolerance trước khi thử nghiệm: throughput không giảm quá mức cho phép, p99 không tăng vượt budget, CPU headroom vẫn đủ, RSS và disk growth nằm trong giới hạn, và không tăng error rate đáng kể.

Ngưỡng phải do SLA và capacity của service quyết định; không dùng một tỷ lệ chung cho mọi ứng dụng.

## 16. Tối ưu độ chi tiết mà vẫn giữ khả năng quan sát

### 16.1. Bắt đầu bằng profile nhẹ

Dùng cấu hình tiêu chuẩn ít chi tiết để tìm khu vực nghi vấn. Sau đó tăng event/stack detail có mục tiêu. Đây là cách giảm event volume và giúp phân tích tập trung.

### 16.2. Thu theo trigger

Có thể bật recording khi CPU vượt ngưỡng trong nhiều cửa sổ, p99 tăng, GC pause vượt SLA, allocation rate bất thường, hoặc thread count/lock wait tăng.

Trigger phải có cooldown, rate limit và giới hạn recording duration. Tránh tự kích hoạt recording mới liên tục khi hệ thống đang quá tải.

### 16.3. Rotation và retention

Recording dài cần chính sách giữ file/chunk. Xác định tổng dung lượng tối đa, số recording đồng thời, thời gian giữ, nơi lưu, quyền truy cập, cách chuyển artifact ra khỏi host và cách xác minh file hoàn chỉnh.

### 16.4. Giảm stack trace khi không cần

Nếu chỉ cần count hoặc duration, không nhất thiết bật stack trace cho mọi event. Stack trace giúp attribution nhưng tăng CPU, memory và file size.

### 16.5. Lọc và aggregate đúng chỗ

Lọc event theo thread, package hoặc duration nếu công cụ hỗ trợ. Không lọc quá sớm nếu chưa biết hot path; nhưng cũng không giữ toàn bộ event raw vô hạn.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| 100 sample nghĩa method chạy 100 lần | Sample là quan sát tại thời điểm lấy mẫu |
| 40% flame graph nghĩa 40% request latency | Thường là tỷ lệ sample weight trong profile |
| CPU profile giải thích mọi latency | Thread chờ I/O/lock có thể không xuất hiện trong CPU samples |
| Không thấy native frame nghĩa native code không tốn CPU | Có thể thiếu native stack/symbol support |
| Sample period càng ngắn càng chính xác miễn phí | Tăng sample rate có thể tăng overhead và event volume |
| Recording càng dài càng tốt | Có thể trộn phase và làm file lớn |
| JFR profile luôn có cùng event ở mọi JDK | Event và settings phụ thuộc JDK/version |
| Allocation sample là số object chính xác | Sampling/weight chỉ ước lượng allocation |
| Allocation profile chứng minh memory leak | Retention cần heap analysis và GC root evidence |
| Frame rộng nhất luôn là method cần tối ưu | Có thể là inclusive caller; xem self weight |
| Flame graph là timeline | Chiều ngang biểu thị trọng số, không phải thứ tự thời gian |
| Instrumentation không làm thay đổi chương trình | Probe có thể ảnh hưởng JIT, timing và contention |
| JFR không có overhead | Event, stack, buffer và disk đều có chi phí |
| Một lần profile đủ để kết luận | Cần workload đại diện và nhiều lần chạy |

## 18. Checklist trước khi kết luận từ profiler

- Câu hỏi profiling là CPU, wall-clock, allocation, lock hay I/O?
- Profiler dùng sampling, instrumentation hay event recording?
- JDK/vendor/version và profiler version đã được ghi chưa?
- Workload có đại diện production không?
- Startup, warm-up và steady state đã được tách chưa?
- Sample count có đủ và kết quả có ổn định qua nhiều lượt không?
- Sample period, event threshold và stack depth có được ghi không?
- Thread đang blocked/parked có được quan sát bằng dữ liệu phù hợp không?
- Native stack và symbols có được hỗ trợ không?
- Có nhầm sample count với invocation count không?
- Có nhầm CPU samples với wall-clock latency không?
- Có phân biệt self weight và inclusive weight không?
- Có kiểm tra event bị lọc/mất hoặc recording buffer không?
- Overhead CPU, allocation, GC, RSS và I/O đã được đo chưa?
- Có baseline A/B và acceptance criteria không?
- Kết luận có nêu uncertainty và giới hạn của profile không?

## Ghi nhớ

Profiler cung cấp bằng chứng có phạm vi và độ chính xác riêng. Sampling profiler ước lượng phân bố hoạt động từ các mẫu, không đếm mọi invocation và không đo chính xác thời gian từng method. CPU samples chủ yếu mô tả nơi thread thực thi, nên có thể bỏ sót thời gian chờ lock, I/O hoặc queue. Sample period, workload phase, đoạn code ngắn, native frame, stack depth và số mẫu đều có thể tạo bias. JFR bổ sung event về execution, allocation, lock, thread, I/O, GC và safepoint tùy JDK/settings, nhưng event threshold, stack trace, buffer và duration quyết định độ chi tiết cùng overhead. Hãy chọn profiler theo câu hỏi, tách CPU khỏi wall-clock, đọc self/inclusive weight đúng cách, chạy workload đại diện nhiều lần và đo A/B khi profiler bật. Kết luận phải ghi settings, số mẫu, thời lượng, overhead và những gì công cụ không thể quan sát; không biến một flame graph thành số đo tuyệt đối.

