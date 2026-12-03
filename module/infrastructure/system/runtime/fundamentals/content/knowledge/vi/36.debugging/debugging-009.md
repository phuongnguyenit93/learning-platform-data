# Giới hạn khi gỡ lỗi mã tối ưu hoặc chuỗi xử lý bất đồng bộ

## 1. Vì sao hai tình huống này khó gỡ lỗi?

Debugger thường giúp người phát triển dừng chương trình, xem biến, đọc call stack và đi từng bước qua mã. Nhưng những thao tác đó dựa trên giả định rằng trạng thái đang chạy có thể ánh xạ tương đối rõ tới cấu trúc mã nguồn và thứ tự gọi hàm.

Hai trường hợp làm giả định này yếu đi:

- **Mã đã tối ưu:** compiler hoặc JIT có thể inline hàm, loại bỏ biến, gộp biểu thức, giữ giá trị trong register, đổi thứ tự lệnh hoặc tạo mã máy không còn tương ứng một-một với dòng nguồn.
- **Xử lý bất đồng bộ:** công việc có thể bắt đầu ở một hàm, chờ I/O, tiếp tục trên callback hoặc worker thread khác, rồi hoàn tất qua nhiều task. Call stack tại một thời điểm chỉ cho thấy một đoạn của chuỗi xử lý.

Bài học thuộc chương **Gỡ lỗi** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** khi gỡ lỗi mã tối ưu, cần hiểu khoảng cách giữa source-level view và machine-level execution. Khi gỡ lỗi bất đồng bộ, cần tái dựng quan hệ nhân quả giữa các công việc qua thời gian, thread, queue và hệ thống. Một breakpoint hoặc stack trace đơn lẻ thường không đủ.

## 2. Source code không phải lúc nào cũng tương ứng một-một với mã máy

Compiler chuyển mã nguồn qua nhiều bước: phân tích, tối ưu, sinh mã trung gian, register allocation, instruction selection và phát sinh mã máy. JIT có thể thực hiện thêm một số bước khi chương trình đang chạy dựa trên profile thực tế.

Một đoạn nguồn:

~~~text
value = calculate(input)
if value > threshold:
    publish(value)
~~~

có thể trở thành mã máy đã:

- Inline hàm calculate.
- Giữ value trong register thay vì memory.
- Loại bỏ nhánh nếu compiler chứng minh điều kiện luôn đúng hoặc luôn sai.
- Gộp phép tính hoặc đổi thứ tự thao tác độc lập.
- Dùng vector instruction hoặc intrinsic.
- Tạo nhiều phiên bản code path theo CPU feature.

Debugger phải dựa vào debug metadata để ánh xạ vị trí mã máy về source location và variable location. Ánh xạ này có thể không đầy đủ hoặc không duy nhất.

## 3. Debug build và optimized build

Debug build thường ưu tiên khả năng quan sát, symbol và trải nghiệm stepping. Optimized build ưu tiên hiệu năng, kích thước hoặc mức tiêu thụ tài nguyên.

| Khía cạnh | Debug-oriented build | Optimized build |
| --- | --- | --- |
| Optimization | Thường giảm hoặc giới hạn | Có thể bật nhiều tối ưu |
| Variable visibility | Thường dễ xem hơn | Có thể bị register hóa hoặc loại bỏ |
| Source stepping | Thường gần thứ tự nguồn hơn | Có thể nhảy, lặp hoặc bỏ qua dòng |
| Inlining | Có thể hạn chế | Thường được áp dụng |
| Code layout | Ít biến đổi hơn | Có thể reorder, split hoặc merge |
| Performance | Có thể khác đáng kể production | Gần cấu hình chạy thực tế hơn |

Debug build giúp hiểu logic nhưng không luôn tái hiện lỗi chỉ xuất hiện trong optimized build. Ngược lại, optimized build khó quan sát hơn nhưng có thể cần thiết để tái hiện race, timing hoặc memory layout.

## 4. Compiler optimization có thể làm thay đổi cách quan sát

Tối ưu hóa thường bảo toàn hành vi được định nghĩa bởi contract của chương trình, không nhất thiết bảo toàn từng bước trung gian mà người đọc thấy trong source.

Một số biến đổi phổ biến:

- Constant folding và constant propagation.
- Dead code elimination.
- Common subexpression elimination.
- Loop unrolling và loop vectorization.
- Function inlining và devirtualization.
- Register allocation và spill.
- Tail-call optimization.
- Code motion và instruction scheduling.

Do đó, thứ tự source line trong debugger không phải lúc nào cũng là thứ tự instruction thực tế. Một biến có thể biến mất vì giá trị đã được gộp vào phép tính khác hoặc không còn cần thiết.

## 5. Inlining và call stack bị thay đổi

Inlining thay lời gọi hàm bằng phần thân hàm tại call site. Nó giảm chi phí call/return và tạo cơ hội tối ưu liên hàm.

Ví dụ:

~~~text
main()
  -> validate()
       -> normalize()
~~~

Sau khi inline, machine code có thể không có frame riêng cho validate hoặc normalize. Debugger có thể hiển thị một **inline frame** tổng hợp dựa trên debug information, nhưng frame đó không phải stack frame vật lý độc lập.

### Hệ quả khi gỡ lỗi

- Breakpoint trong hàm inline có thể gắn vào nhiều call site.
- Stack trace có thể hiển thị logical frame hoặc bỏ frame tùy công cụ.
- Một hàm có thể được inline ở nơi này nhưng không inline ở nơi khác.
- Địa chỉ instruction trong inline function có thể trỏ về nhiều source location.

Khi đọc stack trace, cần phân biệt physical frame với inline/logical frame.

## 6. Tail-call optimization

Tail-call optimization có thể biến một lời gọi hàm ở vị trí kết thúc thành chuyển điều khiển trực tiếp, tái sử dụng frame hiện tại thay vì tạo frame mới.

Ví dụ:

~~~text
function process(item):
    return next_stage(item)
~~~

Nếu lời gọi next_stage ở tail position, compiler có thể bỏ frame process.

Điều này có lợi cho hiệu năng và độ sâu stack nhưng làm call stack khi crash ngắn hơn so với chuỗi hàm trong source. Một số debugger hoặc runtime có thể giữ thông tin logical stack, nhưng không phải lúc nào cũng có.

## 7. Dead code elimination và biến không tồn tại ở runtime

Compiler có thể loại bỏ phép tính hoặc biến nếu kết quả không ảnh hưởng hành vi quan sát được theo contract.

Ví dụ:

~~~text
temporary = expensive_calculation()
return final_result
~~~

Nếu temporary không được dùng và phép tính không có side effect được bảo vệ bởi semantics, compiler có thể loại bỏ cả phép tính lẫn biến.

Khi debugger cố xem temporary, có thể báo:

- Optimized out.
- Variable unavailable.
- No location information.
- Value cannot be reconstructed.

Đây không nhất thiết là lỗi debugger. Giá trị có thể không còn tồn tại trong machine state.

## 8. Register allocation và variable location

Biến nguồn có thể được lưu ở:

- CPU register.
- Stack slot.
- Memory location.
- Một biểu thức có thể tính lại.
- Nhiều vị trí khác nhau ở các đoạn code khác nhau.

Register allocator có thể đổi vị trí một giá trị theo thời gian. Debug information thường mô tả location range: tại địa chỉ mã máy nào, giá trị nguồn nằm ở register hoặc stack slot nào.

Nếu debugger đang dừng ở instruction mà location metadata thiếu hoặc không thể biểu diễn, nó có thể không hiển thị giá trị biến.

Không nên suy ra biến đã bị mất hoặc bị ghi đè chỉ vì cửa sổ Variables không hiển thị nó.

## 9. Instruction reordering và source stepping

Compiler và CPU có thể sắp xếp lại các thao tác độc lập nếu vẫn giữ semantics được quy định.

Debugger stepping thường ánh xạ một instruction hoặc nhóm instruction tới source line. Một source line có thể tương ứng:

- Không có instruction.
- Một instruction.
- Nhiều instruction.
- Instruction xen kẽ với thao tác của dòng khác.

Vì vậy, Step Over có thể nhảy qua nhiều dòng; Step Into có thể đi vào hàm đã inline hoặc không tạo frame; một breakpoint source có thể đặt trên địa chỉ gần nhất chứ không đúng instruction mà người đọc tưởng tượng.

## 10. Debug symbols và debug information

Debug symbols/debug information cung cấp dữ liệu để debugger ánh xạ binary tới tên hàm, source file, line, type và location của biến.

Thông tin có thể gồm:

- Symbol table.
- Source line mapping.
- Function/type metadata.
- Inline call-site information.
- Variable location ranges.
- Unwind information.
- Optimized code mapping.

Tên định dạng phụ thuộc toolchain và nền tảng, ví dụ DWARF, PDB hoặc format debug khác.

### Binary và symbol phải khớp

Nếu dùng symbol từ một build khác, địa chỉ và line mapping có thể sai. Cần bảo đảm binary, debug symbols và build identifier tương ứng cùng một artifact.

## 11. Stripped binary và symbol server

Production binary có thể được strip để giảm kích thước hoặc giảm thông tin symbol công khai. Debug symbols có thể được lưu riêng trong symbol server hoặc artifact store.

Khi điều tra:

- Lưu đúng binary đã triển khai.
- Lưu debug symbols tương ứng.
- Lưu build ID, UUID hoặc identifier tương đương.
- Lưu source revision và build configuration.
- Kiểm tra symbol server đang trả đúng phiên bản.

Không nên rebuild từ source hiện tại rồi dùng symbol mới để giải mã crash của binary cũ nếu không chứng minh artifact trùng khớp.

## 12. JIT code và mã máy được tạo lúc chạy

JIT compiler tạo mã máy trong quá trình thực thi. Code address có thể được cấp phát và thay đổi theo thời gian:

- Method được compile khi lần đầu gọi.
- Hot code được tối ưu lại sau khi có profile.
- Code cache có thể chứa nhiều phiên bản.
- Deoptimization có thể chuyển execution về interpreter hoặc phiên bản ít tối ưu hơn.
- Code cũ có thể bị invalidated và thu hồi.

Debugger cần runtime integration để biết mapping từ JIT code address về method/source location. Nếu không có metadata hoặc runtime không expose nó, stack trace có thể chỉ hiện địa chỉ máy hoặc tên nội bộ.

## 13. Deoptimization và thay đổi code version

JIT có thể tối ưu dựa trên giả định về type, branch hoặc call target. Khi giả định không còn đúng, runtime có thể deoptimize:

1. Dừng ở safepoint hoặc điểm có thể chuyển trạng thái.
2. Đọc metadata ánh xạ machine state về virtual/source state.
3. Dựng lại frame, biến và vị trí thực thi.
4. Chuyển sang interpreter hoặc code version khác.

Một stack trace lấy trước và sau deoptimization có thể khác nhau dù cùng một logical operation đang được xử lý.

Khi điều tra, nên ghi nhận runtime version, JIT mode, optimization tier và sự kiện deoptimization nếu có.

## 14. CPU feature dispatch và nhiều code path

Một binary có thể chứa nhiều implementation cho cùng chức năng:

- Baseline path.
- SIMD/vector path.
- Crypto-accelerated path.
- Fallback path.

Runtime hoặc loader chọn code path dựa trên CPU feature và cấu hình. Lỗi có thể chỉ xuất hiện trên một model CPU hoặc một feature combination.

Khi debug, cần ghi nhận CPU architecture và feature flags, code path được chọn, runtime dispatch decision, compiler flags và binary build.

Một test trên máy phát triển không chứng minh mọi path đã được kiểm thử.

## 15. Undefined behavior và giả định tối ưu

Trong một số ngôn ngữ/ABI, hành vi không được định nghĩa (undefined behavior) cho phép compiler giả định rằng trường hợp đó không xảy ra. Khi chương trình vi phạm giả định, optimized build có thể có kết quả bất ngờ.

Các ví dụ thường gặp tùy contract:

- Truy cập bộ nhớ ngoài lifetime.
- Data race không được phép theo memory model.
- Signed integer overflow nếu semantics không định nghĩa.
- Dùng pointer/reference không hợp lệ.
- Vi phạm aliasing/alignment rule.

Debugger ở debug build có thể tình cờ che giấu lỗi vì layout, timing hoặc tối ưu khác. Việc tắt optimization có thể làm lỗi biến mất nhưng không sửa nguyên nhân.

## 16. Heisenbug và debugger effect

**Heisenbug** là lỗi thay đổi hoặc biến mất khi quan sát, thường do debugger làm thay đổi timing, scheduling, memory layout hoặc cách thực thi.

Ví dụ:

- Breakpoint làm thread khác có thêm thời gian chạy.
- Logging bổ sung làm race condition biến mất.
- Debug build đổi allocation pattern.
- Instrumentation thay đổi latency hoặc lock contention.
- Attach debugger làm JIT chuyển tier hoặc runtime thay đổi behavior.

Nếu lỗi chỉ xuất hiện khi không attach debugger, cần dùng observability ít xâm lấn hơn như metrics, sampled tracing, ring buffer hoặc core dump.

## 17. Breakpoint trong mã tối ưu

Breakpoint source-level có thể:

- Không được bind vì source line không có instruction.
- Được đặt tại instruction gần nhất.
- Được bind nhiều địa chỉ do inlining hoặc code duplication.
- Bị invalidated khi JIT thay code version.
- Dừng ở một logical location khác với dòng nguồn dự kiến.

Khi breakpoint không hoạt động, hãy kiểm tra symbol/build ID, source mapping, inline status, code version và disassembly.

Có thể đặt breakpoint theo function/address hoặc event runtime nếu source breakpoint không đủ chính xác. Tuy nhiên, địa chỉ JIT có thể thay đổi sau khi recompile.

## 18. Watchpoint và giới hạn quan sát biến

Watchpoint theo dõi truy cập tới một memory address hoặc data location. Nhưng biến tối ưu có thể chỉ nằm trong register, chuyển location theo từng instruction, bị loại bỏ hoặc được biểu diễn bằng nhiều giá trị tạm.

Do đó, watchpoint không phải lúc nào cũng có thể đặt trực tiếp trên biến source. Có thể cần theo dõi địa chỉ cụ thể sau khi xác định location, hoặc dùng hardware/runtime instrumentation phù hợp.

## 19. Disassembly và machine-level debugging

Khi source mapping không đủ, disassembly giúp xem instruction thực tế:

- Địa chỉ instruction.
- Opcode và operand.
- Register được đọc/ghi.
- Branch target.
- Call/return.
- Memory access.
- Inline hoặc code sequence đã tối ưu.

Machine-level debugging hữu ích khi điều tra illegal instruction, memory corruption, ABI mismatch, crash trong native code hoặc lỗi chỉ xuất hiện ở optimized build.

Nó đòi hỏi kiến thức ISA, calling convention, register state và binary format. Cần đối chiếu disassembly với đúng binary và symbol.

## 20. Async execution không có một call stack liên tục

Trong xử lý đồng bộ, một lời gọi hàm thường tạo chuỗi call stack từ caller tới callee. Trong xử lý bất đồng bộ, công việc có thể tạm dừng rồi tiếp tục sau một event:

~~~text
request handler
    |
    v
start async operation
    |
    +----> return to event loop
                 |
                 v
             wait for I/O
                 |
                 v
             completion event
                 |
                 v
             continuation/task
                 |
                 v
             response handler
~~~

Khi I/O đang chờ, stack của thread có thể không còn chứa request handler ban đầu. Continuation được lưu trong heap, task object, callback queue hoặc runtime scheduler.

Vì vậy, stack trace tại thời điểm completion có thể chỉ hiển thị event loop và callback hiện tại.

## 21. Task, future, promise và continuation

Các runtime có thể biểu diễn công việc bất đồng bộ bằng task hoặc coroutine, future hoặc promise, callback/completion handler, continuation, event/message handler, workflow hoặc job state.

Các khái niệm này có API khác nhau nhưng đều cần giữ trạng thái công việc qua thời gian.

Một future có thể đại diện kết quả sẽ có sau này; continuation mô tả việc cần làm khi kết quả sẵn sàng. Chúng không nhất thiết giữ một thread trong suốt thời gian chờ.

Khi debug, cần tìm nơi task được tạo, nơi nó được schedule, nơi chờ, nơi tiếp tục và nơi kết quả được tiêu thụ.

## 22. Event loop và callback queue

Event loop thường lấy event từ queue rồi dispatch tới handler. Một event có thể đến từ socket readiness hoặc I/O completion, timer, user input, message broker, internal task completion, signal hoặc OS notification.

Callback có thể schedule thêm callback hoặc task khác. Chuỗi xử lý vì vậy không nhất thiết nằm trên một stack.

### Cần quan sát

- Event source và event type.
- Queue depth và queue wait time.
- Callback start/end.
- Handler duration.
- Event enqueue/dequeue timestamp.
- Callback failure và retry.

Queue depth tăng liên tục có thể cho thấy handler chậm, event loop bị block hoặc producer tạo event nhanh hơn consumer.

## 23. Thread pool và thread hopping

Một tác vụ async có thể tiếp tục trên worker thread khác sau khi chờ I/O. Hiện tượng này thường được gọi là thread hopping.

~~~text
Task T starts on worker-3
    |
    v
await network I/O
    |
    v
worker-3 runs another task
    |
    v
I/O completes
    |
    v
Task T resumes on worker-8
~~~

Thread ID thay đổi không nhất thiết là lỗi. Nhưng code giả định thread-local state, thread affinity hoặc lock ownership có thể gặp vấn đề nếu không theo đúng contract runtime.

Khi đọc log, không nên dùng thread ID làm định danh duy nhất cho một request/task xuyên suốt thời gian.

## 24. Logical context và thread-local state

Thread-local storage gắn dữ liệu với một OS thread. Async context có thể tồn tại xuyên qua nhiều thread.

Nếu correlation ID, security principal hoặc transaction context chỉ được lưu trong thread-local state, nó có thể không đi theo task khi thread hopping.

Runtime có thể cung cấp async-local/context propagation abstraction để gắn dữ liệu với logical execution context. Cần hiểu context được capture lúc nào, được copy hay share, callback có kế thừa không, có thể rò rỉ giữa hai request dùng chung worker không và cleanup diễn ra khi task complete/cancel thế nào.

Không nên giả định mọi runtime tự động truyền mọi loại context.

## 25. Causal order khác timestamp order

Hai event có timestamp gần nhau hoặc thứ tự log khác nhau không đủ để xác định quan hệ nhân quả.

Ví dụ:

- Request A tạo task B.
- Task B gửi message tới service C.
- C xử lý và trả kết quả.
- B tiếp tục và hoàn tất A.

Timestamp trên các máy có thể lệch clock. Log có thể được flush bất đồng bộ hoặc ghi từ nhiều thread. Một event xuất hiện trước trong file log chưa chắc xảy ra trước trong causal chain.

### Dùng quan hệ nhân quả

- Trace/span parent-child.
- Correlation ID và request ID.
- Message ID và causation ID.
- Sequence number trong một stream.
- Explicit enqueue/dequeue event.
- Clock monotonic trong cùng process khi phù hợp.

Distributed trace giúp thể hiện quan hệ giữa các operation, nhưng cần instrumentation đúng và propagation context đầy đủ.

## 26. Correlation ID, trace ID và span

Các định danh giúp nối sự kiện:

- **Request/correlation ID:** liên kết log thuộc cùng một request hoặc workflow.
- **Trace ID:** định danh một distributed trace.
- **Span ID:** định danh một operation trong trace.
- **Parent span ID:** mô tả quan hệ cha/con.
- **Message/correlation metadata:** nối producer với consumer qua queue hoặc broker.

Không dùng một thread ID làm correlation ID. Một request có thể đi qua nhiều thread, process hoặc host.

Không đưa ID có cardinality cao vào metric label nếu không cần; dùng log/trace để lưu định danh cụ thể và metric để tổng hợp.

## 27. Distributed tracing và giới hạn của trace

Trace có thể cho thấy request đi qua service nào, operation nào gọi operation khác, thời gian mỗi span, queue/remote call latency, retry và lỗi được ghi nhận, hoặc context propagation bị đứt ở đâu.

Nhưng trace có thể thiếu span do sampling, instrumentation chưa đủ, propagation header bị mất hoặc process crash trước khi export. Span duration cũng không nhất thiết bằng CPU time; nó có thể gồm thời gian chờ I/O hoặc queue.

Không nên kết luận một operation không xảy ra chỉ vì trace không có span. Cần đối chiếu logs, metrics và service-side telemetry.

## 28. Async stack trace và logical stack

Một số runtime hỗ trợ async stack trace, nối logical call chain qua các điểm await/yield/callback.

Logical async stack có thể hiển thị hàm đã schedule operation, điểm await hoặc continuation, callback tiếp tục và task parent/child.

Nhưng đây là thông tin tổng hợp từ metadata runtime, không nhất thiết là stack vật lý đang tồn tại.

Các giới hạn:

- Context có thể bị mất khi đi qua native callback hoặc message broker.
- Một số continuation được tối ưu hoặc gộp.
- Stack có thể bị cắt để giảm chi phí.
- Nhiều task chia sẻ cùng worker nên physical stack không thể đại diện toàn bộ logical chain.

## 29. Race condition và lỗi phụ thuộc timing

Async execution thường làm lộ race condition:

- Hai callback cùng cập nhật state.
- Timeout và completion xảy ra gần đồng thời.
- Cancellation tới khi operation đang hoàn tất.
- Retry được schedule trước khi attempt cũ cleanup xong.
- Shared object bị truy cập từ nhiều worker.
- Message đến sai thứ tự hoặc lặp lại.

Race có thể không tái hiện khi debugger pause một thread, vì timing thay đổi.

### Điều tra race

- Xác định shared state và synchronization contract.
- Ghi nhận operation start/end và state transition.
- Gắn sequence/version cho state nếu phù hợp.
- Kiểm tra lock, atomic và memory ordering.
- Chạy stress test với concurrency khác nhau.
- Dùng deterministic scheduler/replay nếu runtime hỗ trợ.

## 30. Nondeterminism và lỗi khó tái hiện

Kết quả async có thể phụ thuộc thread scheduling, I/O completion order, timer resolution và clock, network latency, queue backlog, retry timing, external service behavior hoặc randomness.

Một lần chạy thành công không chứng minh race đã hết. Cần thu thập đủ event/state để tái dựng điều kiện gây lỗi.

Có thể dùng stress test, fault injection, controlled delay, fake clock hoặc deterministic event scheduler. Test giả lập cần giữ semantics gần với môi trường thật.

## 31. Cancellation và timeout

Cancellation không nhất thiết dừng công việc ngay lập tức. Nó có thể chỉ gửi tín hiệu yêu cầu task dừng tại điểm an toàn.

Các trạng thái cần phân biệt:

- Cancellation requested.
- Cancellation observed.
- Cleanup in progress.
- Task completed/cancelled.
- Underlying I/O actually cancelled hoặc vẫn đang chạy.

Timeout cũng có thể xảy ra ở nhiều tầng: request deadline, pool acquire timeout, socket timeout, server timeout hoặc caller timeout.

Nếu caller timeout nhưng operation bên dưới vẫn tiếp tục, resource có thể bị giữ và side effect vẫn xảy ra. Cần log rõ timeout layer và trạng thái operation sau timeout.

## 32. Retry và duplicate side effects

Retry có thể tạo nhiều attempt cho cùng một logical operation. Nếu attempt cũ chưa chắc chắn đã dừng, hai attempt có thể chạy đồng thời.

Ví dụ:

1. Client gửi yêu cầu tạo đơn.
2. Server xử lý nhưng response bị mất.
3. Client timeout và retry.
4. Server nhận request thứ hai.

Nếu operation không idempotent hoặc không có deduplication key, có thể tạo side effect trùng.

Khi debug, ghi nhận logical operation ID, attempt number, idempotency key, parent span và kết quả mỗi attempt.

## 33. Deadlock, starvation và thread pool exhaustion

Async system có thể gặp:

- **Deadlock:** các tác vụ chờ lẫn nhau theo chu trình.
- **Starvation:** một số task không được schedule đủ để tiến triển.
- **Thread pool exhaustion:** worker bị chiếm bởi tác vụ block hoặc chạy quá lâu, khiến task khác không có worker.
- **Event loop blocking:** một handler thực hiện công việc blocking lâu trên event loop.

Triệu chứng có thể là CPU thấp nhưng queue wait cao, task pending tăng, timer trễ hoặc request timeout.

### Quan sát cần thiết

- Worker busy/idle.
- Runnable queue depth.
- Blocked thread và wait reason.
- Event loop lag.
- Task age và queue wait.
- Lock wait graph hoặc dependency chain nếu có.

## 34. Blocking call trong async path

Một blocking operation trên worker hoặc event loop có thể giữ thread trong khi nhiều task khác chờ.

Ví dụ:

- Synchronous file/network I/O trong handler async.
- Chờ lock lâu.
- Sleep/blocking wait.
- Gọi native library không trả quyền điều khiển.
- Đợi task khác hoàn tất bằng synchronous wait.

Điều này có thể gây thread pool starvation hoặc event loop stall. Khi debug, xác định call stack của worker bị block và thời gian block; không chỉ nhìn task count.

## 35. Debugging tối ưu và async cùng lúc

Hai vấn đề có thể chồng lên nhau. Một async callback có thể được JIT inline; task state có thể được lưu trong object đã tối ưu; continuation có thể chuyển worker; stack trace vừa thiếu logical parent vừa thiếu variable do optimization.

Khi đó:

- Source stepping có thể không theo thứ tự kỳ vọng.
- Thread ID thay đổi qua các điểm await.
- Logical stack phụ thuộc async metadata.
- Biến có thể bị tối ưu khỏi machine state.
- JIT code address có thể thay đổi sau deoptimization.
- Log thiếu correlation context làm đứt causal chain.

Nên kết hợp đúng binary/symbol, runtime async diagnostics, trace context và resource snapshots.

## 36. Logging ít xâm lấn

Log hữu ích nên ghi sự kiện có ý nghĩa thay vì dump mọi biến liên tục:

- Operation/request ID.
- Task/attempt ID.
- Trace/span ID.
- Event type và state transition.
- Timestamp và monotonic elapsed time nếu phù hợp.
- Thread/worker ID như thuộc tính chẩn đoán, không phải identity duy nhất.
- Resource owner và duration.
- Error category và cancellation/timeout state.

Tránh ghi secret, payload nhạy cảm hoặc dữ liệu cá nhân không cần thiết. Log quá dày có thể làm thay đổi timing và tạo thêm tải.

## 37. Metrics cho async pipeline

Metrics giúp phát hiện xu hướng và điểm nghẽn:

- Queue depth và queue wait duration.
- Task active/pending/completed/failed.
- Worker utilization và event loop lag.
- In-flight request.
- Retry/cancellation/timeout count.
- I/O latency và completion rate.
- Resource pool active/idle/pending.
- End-to-end latency và error rate.

Metrics tổng hợp không giải thích đầy đủ một request cụ thể, nhưng giúp xác định khoảng thời gian, instance và subsystem cần điều tra.

## 38. Snapshot, dump và crash artifact

Khi lỗi xảy ra, có thể thu thập:

- Core dump hoặc process dump.
- Thread dump.
- Heap snapshot.
- Runtime task/async dump.
- JIT code/symbol metadata.
- Resource/handle snapshot.
- Event loop/queue snapshot.
- Trace và log window quanh sự cố.

Mỗi artifact trả lời một loại câu hỏi. Thread dump cho thấy thread đang ở đâu; task dump có thể cho thấy logical work đang chờ; heap snapshot giúp tìm object giữ state; core dump hỗ trợ điều tra crash.

Dump có thể chứa secret và dữ liệu nhạy cảm. Cần kiểm soát quyền, nơi lưu và retention.

## 39. Deterministic replay và record/replay

Deterministic replay cố gắng tái tạo execution bằng cách ghi nhận input và các sự kiện ảnh hưởng tới thứ tự thực thi:

- Input và message.
- Scheduling decision.
- I/O result.
- Timer event.
- Random value hoặc seed.
- External response.
- Một số synchronization event.

Chỉ lưu request payload hoặc snapshot memory thường không đủ. Nếu không ghi lại các event nondeterministic, replay có thể đi theo một đường khác.

Record/replay có thể tạo overhead và cần hỗ trợ runtime/OS cụ thể. Khi không có, có thể tái hiện gần đúng bằng traffic capture, fake clock, controlled scheduling và fault injection.

## 40. Quy trình gỡ lỗi mã tối ưu

1. Xác định binary chính xác đang lỗi và build identifier.
2. Thu thập compiler/runtime version, optimization flags và target CPU feature.
3. Lấy đúng debug symbols/source revision tương ứng.
4. Xác định lỗi xảy ra ở source logic, native boundary hay generated code.
5. Kiểm tra inline frame, optimized-out variable và location mapping.
6. Dùng disassembly/register state khi source view không đủ.
7. Kiểm tra JIT tier, code version và deoptimization event nếu có.
8. So sánh optimized build với debug build nhưng không coi debug-only success là bằng chứng đã sửa.
9. Tạo reproduction nhỏ và kiểm thử trên đúng CPU/OS target.
10. Kiểm tra undefined behavior, data race, lifetime và ABI contract.

## 41. Quy trình gỡ lỗi chuỗi bất đồng bộ

1. Xác định logical operation/request ID và trace ID.
2. Tìm nơi tạo task/message và nơi enqueue.
3. Theo dõi dequeue, handler start/end và continuation.
4. Ghi nhận thread/worker ID ở từng bước như metadata phụ.
5. Xác định queue wait, I/O wait và dependency latency.
6. Kiểm tra context propagation qua thread, callback, process và broker.
7. Đối chiếu parent/child span và causation/message ID.
8. Kiểm tra timeout, cancellation và retry attempt.
9. Xác định shared state, lock và race window.
10. Thu thập task/thread/resource snapshot khi backlog hoặc lỗi xảy ra.
11. Dùng replay/stress/fault injection để tái hiện.
12. Xác nhận cleanup và side effect sau khi operation kết thúc hoặc bị hủy.

## 42. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Một source line luôn tương ứng một instruction.” | Tối ưu có thể gộp, bỏ, reorder hoặc inline code. |
| “Biến không thấy trong debugger nghĩa là biến chưa được gán.” | Biến có thể đã bị tối ưu khỏi machine state hoặc không có location mapping. |
| “Call stack luôn hiển thị đầy đủ hàm đã gọi.” | Inlining và tail-call optimization có thể làm thay đổi physical frame. |
| “Debug build chạy đúng thì release build cũng đúng.” | Timing, memory layout và optimization khác nhau có thể che lỗi. |
| “Tắt optimization là cách sửa lỗi.” | Nó có thể chỉ che undefined behavior, race hoặc lifetime bug. |
| “Thread ID định danh một request.” | Async task có thể chuyển worker/thread; dùng request/trace ID. |
| “Async operation luôn có một stack liên tục.” | Continuation có thể được lưu và chạy lại sau event trên thread khác. |
| “Timestamp log xác định causal order.” | Clock skew, buffering và concurrency làm thứ tự log khác quan hệ nhân quả. |
| “Timeout nghĩa operation đã dừng.” | Caller có thể timeout trong khi I/O hoặc side effect bên dưới vẫn tiếp tục. |
| “Retry chỉ gửi lại cùng một thao tác vô hại.” | Retry có thể tạo duplicate side effect nếu không idempotent/deduplicated. |
| “CPU thấp nghĩa hệ thống không bị nghẽn.” | Queue, lock, I/O hoặc pool có thể làm task chờ dù CPU thấp. |
| “Một trace thiếu span chứng minh operation không xảy ra.” | Sampling hoặc propagation gap có thể làm trace không đầy đủ. |

## 43. Tự kiểm tra

**Câu 1.** Vì sao source stepping trong optimized build có thể nhảy hoặc bỏ qua dòng?

**Câu 2.** Inlining ảnh hưởng physical call stack như thế nào?

**Câu 3.** Vì sao debugger có thể báo một biến đã bị optimized out?

**Câu 4.** Debug symbols cần khớp với binary theo thông tin nào?

**Câu 5.** Vì sao JIT deoptimization có thể làm stack trace thay đổi?

**Câu 6.** Vì sao async operation không có một call stack liên tục?

**Câu 7.** Thread hopping ảnh hưởng correlation và thread-local state thế nào?

**Câu 8.** Vì sao timestamp log không đủ để tái dựng causal order?

**Câu 9.** Timeout và cancellation khác nhau ra sao?

**Câu 10.** Khi điều tra lỗi chỉ xuất hiện trong optimized async path, cần thu thập những artifact nào?

### Gợi ý đáp án

1. Compiler có thể bỏ/gộp/reorder instruction và nhiều instruction có thể ánh xạ tới cùng source line hoặc không có source line.
2. Hàm inline có thể không tạo physical frame; debugger chỉ có thể dựng inline/logical frame từ metadata.
3. Biến có thể bị loại bỏ, giữ trong register hoặc chỉ tồn tại dưới dạng biểu thức mà debugger không thể khôi phục tại vị trí đó.
4. Build ID/UUID hoặc identifier tương đương, compiler output, source revision và artifact phải thuộc cùng một build.
5. Runtime dựng lại virtual/source state và chuyển sang interpreter hoặc code version khác; logical execution giữ nguyên nhưng physical frames có thể khác.
6. Task có thể suspend, lưu continuation và resume sau I/O/event trên worker khác; stack vật lý cũ đã được dùng cho công việc khác.
7. Thread ID có thể đổi; thread-local data không tự động theo task. Cần logical context propagation và correlation ID.
8. Clock có thể lệch, log được buffer và nhiều thread ghi đồng thời; dùng trace parent-child, message ID, sequence và monotonic timing.
9. Timeout là hết thời gian chờ theo một tầng; cancellation là yêu cầu dừng. Underlying operation có thể chưa dừng hoặc cần cleanup.
10. Binary và symbols đúng build, disassembly/core dump, JIT/deopt metadata, thread/task dump, trace/log, queue/resource metrics, runtime/CPU configuration và input/event sequence.

## 44. Ghi nhớ

Khi gỡ lỗi mã tối ưu hoặc chuỗi xử lý bất đồng bộ, hãy hỏi:

1. **Binary nào đang chạy?** Build ID, optimization flags, runtime/JIT version và CPU feature?
2. **Source mapping có đáng tin không?** Symbol có khớp, biến có location, frame có inline/tail-call không?
3. **Trạng thái thực nằm ở đâu?** Register, stack, heap, JIT code cache hay runtime continuation?
4. **Logical operation được định danh thế nào?** Request ID, trace ID, task ID, message/causation ID?
5. **Công việc đã đi qua những bước nào?** Enqueue, wait, resume, retry, cancel và completion?
6. **Quan hệ nhân quả được thể hiện ra sao?** Parent/child span, sequence và event metadata có đầy đủ không?
7. **Có yếu tố timing hoặc concurrency nào?** Lock, thread hopping, queue backlog, timeout hoặc race?
8. **Artifact nào cần thu thập?** Symbols, disassembly, dump, task snapshot, trace và resource metrics?

Mã tối ưu có thể không còn ánh xạ một-một với source: biến có thể bị loại bỏ, hàm được inline, frame bị bỏ hoặc giá trị chuyển qua register. Xử lý bất đồng bộ lại tách logical call chain khỏi physical thread stack: task có thể chờ, resume trên worker khác, retry hoặc bị cancel trong khi I/O vẫn tiếp tục. Vì vậy, gỡ lỗi cần đúng binary/symbol, hiểu compiler/JIT mapping, đồng thời dùng correlation ID, causal trace, task/thread snapshot, queue metrics và event timeline.

Đối với **runtime của chương trình và phần mềm nói chung**, nhận biết các giới hạn này giúp tránh diễn giải sai debugger, tái dựng được chuỗi xử lý xuyên thread/service, phân biệt timeout với cancellation và tìm nguyên nhân thật của lỗi chỉ xuất hiện trong optimized hoặc async execution.
