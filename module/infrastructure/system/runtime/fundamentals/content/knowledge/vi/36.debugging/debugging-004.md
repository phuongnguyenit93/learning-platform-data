# Đọc stack trace và phân biệt trạng thái đang chạy với đang chờ

## 1. Stack trace cho biết điều gì?

Khi chương trình gặp lỗi hoặc khi người vận hành chụp trạng thái process, runtime có thể cung cấp **stack trace**: danh sách các frame mô tả chuỗi lời gọi đang dẫn tới vị trí được ghi nhận. Mỗi frame thường chỉ ra một function/method, module hoặc file, vị trí source nếu có symbol/debug information, cùng một phần thông tin về execution context.

Stack trace giúp trả lời: **luồng điều khiển đã đi qua những lời gọi nào và hiện đang ở đâu?** Nó không tự trả lời đầy đủ: thread có đang dùng CPU không, đang chờ lock nào, đang đợi I/O hay chỉ đang được scheduler tạm dừng?

Để chẩn đoán runtime, cần kết hợp stack trace với **execution state**:

- **Running:** execution context đang thực sự được CPU thực thi tại thời điểm quan sát.
- **Runnable/Ready:** đã sẵn sàng chạy nhưng đang chờ scheduler cấp CPU.
- **Blocked/Waiting:** đang chờ một điều kiện, tài nguyên, sự kiện hoặc thao tác khác.
- **Timed waiting/Sleeping:** đang chờ tới khi hết thời gian hoặc tới một deadline.
- **Terminated:** execution context đã kết thúc.

Tên state và cách phân loại khác nhau giữa OS, runtime và công cụ quan sát. Một thread có thể ở trạng thái OS `Running` nhưng task logic bên trong đang xử lý callback; một coroutine có thể `Waiting` trong khi OS thread thực thi coroutine khác. Vì vậy phải xác định đang xem state của OS thread, runtime task, fiber, coroutine hay process.

Bài học thuộc chương **Gỡ lỗi** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là đọc stack trace có hệ thống, hiểu giới hạn của snapshot, phân biệt CPU execution với waiting và dùng nhiều bằng chứng để tìm nguyên nhân.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Stack trace / call stack** | Danh sách frame thể hiện chuỗi lời gọi tại một thời điểm hoặc tại điểm lỗi |
| **Stack frame** | Một activation/call context của function hoặc routine |
| **Program counter / instruction pointer** | Vị trí instruction đang thực thi hoặc sẽ tiếp tục |
| **Thread dump** | Snapshot trạng thái và stack của nhiều thread trong process |
| **Running** | Đang được CPU thực thi |
| **Runnable / Ready** | Có thể chạy nhưng đang chờ scheduler |
| **Blocked** | Đang chờ một điều kiện như lock hoặc tài nguyên |
| **Waiting** | Đang chờ event, completion hoặc tín hiệu |
| **Timed waiting** | Đang chờ có giới hạn thời gian |
| **Parked** | Tạm dừng cho tới khi có tín hiệu/unpark theo runtime primitive |
| **In-flight task** | Công việc đã bắt đầu nhưng chưa hoàn tất |
| **Sampling** | Lấy mẫu trạng thái tại các thời điểm để quan sát xu hướng |

## 2. Stack, frame và chuỗi lời gọi

Khi một function gọi function khác, runtime/ABI thường duy trì thông tin để có thể tiếp tục lời gọi trước sau khi lời gọi mới hoàn tất. Thông tin này thường được biểu diễn qua stack frame hoặc một cơ chế tương đương.

Một frame có thể chứa hoặc được liên kết với:

- Return address: vị trí tiếp tục sau khi function kết thúc.
- Saved registers hoặc thông tin khôi phục execution context.
- Tham số và local variables, tùy ABI/compiler.
- Frame pointer hoặc metadata unwind.
- Thông tin exception/unwind hoặc runtime metadata.

Không phải mọi biến local đều nằm trên stack. Compiler có thể giữ biến trong register, tối ưu bỏ biến hoặc chuyển dữ liệu sang nơi khác. Vì vậy stack trace thường cho thấy call path, không phải bản dump đầy đủ mọi biến và trạng thái chương trình.

### 2.1. Ví dụ về call stack

~~~text
main
  -> handle_request
      -> load_document
          -> read_file
              -> operating_system_read
~~~

Nếu snapshot được chụp khi `operating_system_read` đang chờ I/O, các frame phía trên cho biết request nào đã dẫn tới thao tác đó. Nhưng chỉ từ tên frame chưa thể kết luận I/O đang chờ bình thường hay bị treo; cần xem state, thời gian chờ, resource và các thread liên quan.

### 2.2. Frame trên cùng thường là vị trí gần nhất

Trong nhiều stack trace, frame đầu tiên là vị trí hiện tại hoặc frame gần điểm lỗi nhất; các frame sau là caller. Tuy nhiên, format và hướng hiển thị phụ thuộc công cụ. Cần kiểm tra quy ước của output trước khi đọc từ trên xuống hoặc từ dưới lên.

### 2.3. Stack trace không nhất thiết là toàn bộ lịch sử

Stack trace thường là snapshot của một call chain đang tồn tại hoặc call chain tại thời điểm exception. Nó không ghi lại mọi function đã chạy trước đó. Muốn biết lịch sử sự kiện, cần log, trace, profiler hoặc event recording.

## 3. Cách đọc một stack trace theo thứ tự

Một quy trình đọc hữu ích:

1. Xác định thread/task hoặc request liên quan.
2. Tìm frame gần vị trí hiện tại/điểm lỗi theo quy ước công cụ.
3. Xác định module, function và source location.
4. Đọc các caller để hiểu đường đi nghiệp vụ.
5. Tìm boundary nơi chương trình đi vào OS, runtime engine, driver hoặc dependency.
6. Xác định frame nào đang chờ, frame nào chỉ là caller giữ context.
7. Đối chiếu state, timestamp, CPU usage và các stack khác.

### 3.1. Bắt đầu từ frame có ý nghĩa

Một stack trace có thể chứa nhiều frame của runtime, scheduler, dispatcher, event loop hoặc native library. Không nên bỏ qua chúng, nhưng hãy tìm frame đầu tiên thuộc code ứng dụng để hiểu công việc nghiệp vụ.

### 3.2. Đọc ngược qua boundary

Nếu stack kết thúc ở một system call hoặc native wait primitive, hãy lần ngược lên caller để biết ứng dụng yêu cầu thao tác đó ở đâu. Ví dụ, `poll`, `epoll_wait`, `select`, `read`, `futex` hoặc một wait API có thể là vị trí chờ hợp lệ, nhưng ý nghĩa phụ thuộc caller và điều kiện chờ.

### 3.3. Một frame quen thuộc không tự chứng minh bug

Frame như `sleep`, `park`, `wait`, `accept`, `read` hoặc `lock` có thể xuất hiện trong hoạt động bình thường. Cần biết thread đó có nhiệm vụ gì, thời gian chờ có hợp lý không và hệ thống có tiến triển không.

## 4. Symbol, debug information và source location

Stack trace chỉ hữu ích tới mức công cụ có thể giải mã địa chỉ thành tên có ý nghĩa.

### 4.1. Symbol

Symbol map địa chỉ hoặc tên nội bộ với function, module và đôi khi source location. Nếu thiếu symbol, output có thể chỉ có địa chỉ, offset hoặc tên đã bị rút gọn.

### 4.2. Debug information

Debug information có thể chứa mapping giữa machine code và source line, type, variable location hoặc unwind metadata. Binary production có thể tách debug symbols thành artifact riêng để giảm kích thước và hạn chế lộ thông tin không cần thiết.

### 4.3. Source line không phải lúc nào cũng chính xác tuyệt đối

Một source line có thể tương ứng với nhiều instruction; compiler có thể inline, reorder hoặc gộp instruction. Khi tối ưu mạnh, debugger có thể hiển thị line gần đúng hoặc biến local unavailable/optimized out.

### 4.4. Build ID và đúng phiên bản symbol

Symbol phải khớp đúng binary đã chạy. Dùng symbol của build khác có thể tạo function name hoặc line number sai. Nên lưu build ID, debug artifact và source revision cùng release.

### 4.5. Native stack và managed stack

Một process có thể có managed frames và native frames đan xen. Khi đi qua FFI hoặc native extension, stack trace có thể cần symbol cho cả hai phía. Nếu thiếu native symbols, phần quan trọng nhất của call path có thể chỉ hiện địa chỉ hoặc tên thư viện chung.

## 5. Inlining, optimization và frame bị thiếu

Compiler có thể inline function, loại bỏ frame hoặc biến đổi call path để tối ưu. Vì vậy source code có 5 function không có nghĩa stack trace luôn hiện đủ 5 frame.

Các trường hợp thường gặp:

- Function được inline vào caller.
- Tail-call optimization loại bỏ frame trung gian.
- Function bị loại bỏ hoặc gộp.
- Frame pointer bị omit nhưng unwind metadata vẫn có thể khôi phục stack.
- Local variable không còn tồn tại tại instruction hiện tại.
- Runtime/JIT thay code version khi chương trình chạy.

Khi đọc stack trace, không nên kết luận function chưa chạy chỉ vì không thấy frame của nó. Cần xem compiler/runtime metadata và chế độ build.

## 6. Exception stack trace, thread dump và sampled stack

Ba loại output này có mục đích khác nhau:

| Loại | Thời điểm/nguồn | Câu hỏi chính |
|---|---|---|
| **Exception stack trace** | Khi exception/error được tạo hoặc ghi nhận | Lỗi phát sinh qua call path nào? |
| **Thread dump** | Snapshot process tại thời điểm lấy | Các thread đang ở đâu và state gì? |
| **Sampled stack/profile** | Lấy mẫu lặp lại theo thời gian | CPU time hoặc execution tập trung ở đâu? |

### 6.1. Exception stack trace

Exception trace thường phản ánh call path tại điểm exception được tạo hoặc throw. Nó có thể được lưu lại rồi log muộn hơn, nên thời điểm log không nhất thiết là thời điểm lỗi xảy ra.

### 6.2. Thread dump

Thread dump thường ghi nhiều thread cùng một thời điểm gần nhau. Nó hữu ích để tìm deadlock, blocked thread, pool starvation hoặc nhiều worker cùng chờ một dependency.

### 6.3. Sampled stack

Profiler lấy mẫu stack ở nhiều thời điểm. Nếu một function xuất hiện thường xuyên trong mẫu CPU, nó có thể tiêu thụ nhiều CPU. Nhưng nếu profiler chỉ lấy CPU samples, các thread đang ngủ/chờ I/O có thể không xuất hiện nhiều. Cần phân biệt CPU profiling với wall-clock profiling.

## 7. Phân biệt Running, Runnable và Waiting

Các state thường được hiểu khái quát như sau:

| State | Ý nghĩa | CPU usage tại thời điểm đó |
|---|---|---|
| **Running** | Đang được CPU thực thi | Có thể đang tiêu thụ CPU |
| **Runnable/Ready** | Sẵn sàng chạy nhưng chờ scheduler | Chưa thực thi trong khoảng đang chờ |
| **Blocked** | Chờ điều kiện/tài nguyên, ví dụ lock | Thường không tiêu thụ CPU trong lúc block |
| **Waiting** | Chờ event, completion hoặc signal | Thường không tiêu thụ CPU trong lúc chờ |
| **Timed waiting** | Chờ có timeout/deadline | Thường không tiêu thụ CPU trong lúc chờ |
| **Terminated** | Đã kết thúc | Không còn được scheduler chạy |

Đây là mô hình khái niệm. OS có thể đặt tên state khác, gộp một số trạng thái hoặc hiển thị trạng thái tại một granularity khác. Runtime có thể có task state riêng trên một OS thread.

### 7.1. Running không có nghĩa toàn bộ process đang chạy

Một process đa thread có thể có một thread running, nhiều thread runnable và nhiều thread waiting cùng lúc. Trạng thái process tổng hợp không mô tả đủ trạng thái của từng execution context.

### 7.2. Runnable không giống Running

Runnable thread có thể chưa được CPU cấp thời gian. Nếu nhiều thread runnable nhưng CPU quota thấp hoặc scheduler contention cao, thread có thể chờ lâu dù không bị block trên lock.

### 7.3. Waiting không nhất thiết là lỗi

Worker idle chờ queue, event loop chờ I/O, timer chờ deadline và thread chờ condition đều có thể là trạng thái bình thường. Cần xem điều kiện được chờ có thể xảy ra không và thời gian chờ có phù hợp không.

## 8. Blocked, Waiting, Sleeping và Parked

Tên gọi giữa các runtime có thể khác nhau:

- **Blocked:** thường chỉ thread không thể tiếp tục cho tới khi một điều kiện được đáp ứng, ví dụ mutex được mở.
- **Waiting:** chờ một event, condition, future hoặc completion.
- **Sleeping:** chủ động tạm dừng tới một thời điểm hoặc khoảng thời gian.
- **Parked:** runtime scheduler tạm dừng execution context tới khi được unpark/resume.
- **I/O wait:** chờ thao tác I/O hoặc readiness/completion từ OS/device.

Không nên coi các nhãn này là một enum chuẩn áp dụng cho mọi runtime. Một tool có thể hiển thị `WAITING` cho cả condition wait và một số primitive khác; một OS tool có thể chỉ hiển thị state kernel-level.

### 8.1. Sleep khác chờ lock

Sleep thường không yêu cầu một thread khác giải phóng tài nguyên; nó chờ timer/deadline. Lock wait phụ thuộc owner hoặc state của lock. Nếu stack cho thấy `sleep`, cần xem đó là backoff có chủ đích hay một workaround đang che giấu lỗi.

### 8.2. I/O wait khác CPU-bound execution

Thread đang chờ socket/file completion thường không dùng CPU đáng kể. Nếu thread đang chạy liên tục trong parser/loop và CPU cao, vấn đề có thể là computation hoặc spin chứ không phải I/O wait.

### 8.3. Parked task có thể không sở hữu OS thread

Trong runtime async, coroutine/task có thể parked trong khi OS thread được trả về scheduler để chạy task khác. Thread dump của OS có thể chỉ thấy event loop đang chờ; runtime-specific dump mới cho thấy task nào đang parked.

## 9. State của OS thread khác state của task/coroutine

Một runtime có thể multiplex nhiều task lên một tập OS thread:

~~~mermaid
flowchart TD
    A["OS thread pool"] --> B["Scheduler / event loop"]
    B --> C["Task A: running"]
    B --> D["Task B: waiting for I/O"]
    B --> E["Task C: runnable"]
    D --> F["I/O completion event"]
    F --> B
~~~

Task B chờ I/O không nhất thiết giữ một OS thread riêng. OS thread có thể tiếp tục chạy task khác. Vì vậy:

- OS thread count thấp không có nghĩa task count thấp.
- Một OS thread có thể lần lượt thực thi nhiều coroutine.
- Một task waiting không nhất thiết làm thread waiting.
- Blocking call trong event loop có thể làm nhiều task khác không tiến triển.

### 9.1. Blocking call trong async runtime

Nếu callback/event-loop thread gọi thao tác blocking lâu, scheduler không thể chạy task khác trên thread đó trong thời gian block. Stack có thể cho thấy một call như synchronous file read hoặc lock wait; task state riêng có thể không hiển thị trong OS thread dump.

### 9.2. Thread pool starvation

Nếu mọi worker thread đều bị block chờ công việc khác cần chạy trên cùng pool, task mới không được schedule. Stack của các worker có thể đều nằm trong wait/join/acquire. Đây là starvation dù không có deadlock lock truyền thống.

## 10. Đọc stack để nhận biết CPU-bound hay waiting

Một stack snapshot cho biết vị trí, nhưng muốn phân biệt CPU-bound và waiting cần kết hợp:

- Thread/task state.
- CPU time và wall-clock time.
- Nhiều stack sample theo thời gian.
- Wait reason hoặc blocking primitive.
- Queue depth và in-flight count.
- Lock owner hoặc dependency latency nếu có.

### 10.1. Dấu hiệu CPU-bound

- Thread thường xuyên ở running/runnable.
- CPU time tăng nhanh.
- Nhiều sample CPU lặp lại cùng function/loop.
- Không có wait primitive rõ ràng ở top frame.
- Throughput có thể tăng theo CPU capacity cho tới khi bottleneck khác xuất hiện.

### 10.2. Dấu hiệu waiting

- Thread thường ở blocked/waiting/sleeping.
- CPU time thấp trong khi wall-clock time tăng.
- Stack kết thúc tại lock, condition, I/O, future wait hoặc queue acquire.
- Nhiều thread chờ cùng một resource hoặc owner.
- Queue age, pool waiters hoặc dependency latency tăng.

### 10.3. Dấu hiệu runnable nhưng không được cấp CPU

- Thread có trạng thái runnable/ready trong thời gian dài.
- CPU quota hoặc host contention cao.
- CPU time của thread tăng ít so với wall time.
- Nhiều runnable thread cùng tranh một nhóm core.

Trường hợp này không giống waiting trên lock. Tăng timeout hoặc đổi lock không giải quyết được scheduler delay.

## 11. Wall-clock time và CPU time

Hai phép đo này trả lời hai câu hỏi khác nhau:

- **Wall-clock time:** thời gian thực trôi qua từ lúc bắt đầu tới lúc kết thúc.
- **CPU time:** thời gian CPU thực sự chạy code của execution context.

Ví dụ, một request mất 5 giây wall time nhưng chỉ dùng 20 ms CPU. Phần lớn thời gian còn lại có thể nằm ở queue, network, I/O, lock, scheduler hoặc dependency.

Một function có 2 giây CPU time có thể là hotspot computation dù wall time của request dài hơn. Ngược lại, function có 2 giây wall time nhưng rất ít CPU có thể đang chờ.

### 11.1. CPU utilization toàn process có thể che giấu thread nóng

Một process có 16 thread nhưng chỉ một thread quay vòng trên một core. CPU tổng có thể hiển thị khoảng một phần nhỏ tổng capacity máy, trong khi thread đó đã bão hòa một core. Cần xem per-thread CPU hoặc sampled stack.

### 11.2. Clock dùng để đo duration

Duration nên đo bằng monotonic clock/timer phù hợp. Wall clock có thể bị chỉnh giờ hoặc đồng bộ; timestamp lịch và elapsed time không phải cùng một khái niệm.

## 12. Lock contention và đọc stack của thread đang chờ

Khi thread chờ mutex/monitor/semaphore, stack có thể cho biết call path dẫn tới thao tác acquire. Nhưng để hiểu contention cần biết:

- Lock hoặc synchronization primitive nào?
- Thread nào đang sở hữu lock nếu có owner?
- Owner đang chạy hay cũng đang chờ?
- Critical section giữ lock trong bao lâu?
- Có lock ordering không nhất quán?
- Có I/O hoặc callback được thực hiện khi đang giữ lock?

### 12.1. Một thread waiting không chứng minh deadlock

Thread có thể chờ lock trong thời gian ngắn và owner đang tiến triển. Deadlock cần một chu trình phụ thuộc không thể tiếp tục, hoặc bằng chứng các participant không thể giải phóng điều kiện chờ.

### 12.2. Stack của waiter và owner phải được đọc cùng nhau

Nếu T1 chờ lock L, hãy tìm owner của L. Sau đó xem owner đang ở đâu. Nếu owner đang thực hiện công việc hữu hạn, đó có thể là contention. Nếu owner chờ một lock do T1 giữ, có thể tồn tại deadlock cycle.

### 12.3. Lock convoy

Nhiều thread có thể xếp hàng chờ cùng một lock. Khi lock được nhả, thread lần lượt giành lock rồi nhường lại. Throughput có thể giảm và context switch tăng dù không có deadlock.

## 13. Deadlock, livelock và starvation

Ba trạng thái này không giống nhau:

- **Deadlock:** các execution context chờ lẫn nhau theo chu trình hoặc phụ thuộc không thể phá vỡ; không participant nào tiến triển.
- **Livelock:** các participant vẫn hoạt động/đổi state nhưng không hoàn thành công việc hữu ích, ví dụ liên tục retry hoặc nhường nhau.
- **Starvation:** một participant liên tục không được cấp tài nguyên hoặc cơ hội chạy trong khi hệ thống khác vẫn tiến triển.

### 13.1. Deadlock cycle

~~~mermaid
flowchart LR
    T1["Thread 1 owns Lock A"] -->|"waits for"| Lb["Lock B"]
    Lb --> T2["Thread 2 owns Lock B"]
    T2 -->|"waits for"| La["Lock A"]
    La --> T1
~~~

Stack trace có thể cho thấy cả T1 và T2 đang chờ lock, nhưng để xác nhận cycle cần owner/wait-for information hoặc thread dump có lock metadata.

### 13.2. Livelock thường trông như đang chạy

Thread có thể tiêu thụ CPU và stack liên tục xuất hiện ở retry/backoff/compare-and-swap loop. Throughput hữu ích thấp dù activity cao. Cần đo completed work, retry count và state changes, không chỉ CPU.

### 13.3. Starvation có thể xảy ra mà không có deadlock

Một worker ưu tiên thấp có thể không được scheduler cấp CPU, hoặc một request không lấy được connection vì pool luôn được request khác chiếm. Hệ thống vẫn hoàn tất công việc khác.

## 14. Event loop, queue và trạng thái chờ

Một event loop thường chờ sự kiện khi không có callback sẵn sàng. Stack có thể dừng ở poller như `epoll_wait`, `kqueue`, `IOCP` hoặc API tương đương. Đây thường là trạng thái idle bình thường.

Điều cần kiểm tra:

- Có event được đăng ký không?
- Event source có thực sự phát completion không?
- Callback queue có tăng không?
- Có callback block event loop không?
- Có task bị giữ trong trạng thái pending vô thời hạn không?
- Cancellation có giải phóng registration/handle không?

### 14.1. Event loop chờ và event loop bị block

Event loop chờ poller khi không có việc thường là tốt. Event loop bị block trong một handler đồng bộ lâu là vấn đề khác: nó không quay lại poller để xử lý event mới.

### 14.2. Queue depth và stack trace bổ sung nhau

Queue tăng trong khi worker stack đều ở dependency wait cho thấy consumer bị chậm tại dependency. Queue tăng trong khi worker CPU-bound cho thấy compute capacity có thể thiếu. Queue ổn định nhưng oldest age tăng có thể là một item bị kẹt hoặc partition nóng.

## 15. Async stack trace và logical call chain

Trong async execution, function có thể kết thúc phần đồng bộ rồi lưu continuation để tiếp tục khi event xảy ra. Vì vậy native call stack tại một thời điểm không chứa toàn bộ logical call chain từ lúc request bắt đầu.

Runtime có thể cung cấp async stack trace ghép các continuation/coroutine boundary để hiển thị đường đi logic:

~~~text
handle_request
  -> await load_profile
      -> await read_remote_store
          [suspended: waiting for response]
~~~

Đây là logical stack, không nhất thiết là stack frame đang nằm trên OS thread. Nó giúp lần theo request qua suspension point.

### 15.1. Async stack có thể bị cắt hoặc mất context

Nếu task được schedule mà không truyền context/correlation, async stack có thể không nối được caller. Một số runtime chỉ lưu một phần continuation chain để giảm overhead.

### 15.2. Callback và message boundary

Khi công việc chuyển qua queue, broker hoặc process khác, call stack đồng bộ không thể nối tự nhiên qua boundary. Distributed trace, correlation ID và message metadata giúp liên kết các đoạn xử lý.

## 16. Nhiều snapshot theo thời gian đáng tin hơn một snapshot

Một stack dump duy nhất là ảnh chụp tại một thời điểm. Thread có thể tình cờ đang chờ một lock ngắn hoặc vừa bị scheduler tạm dừng. Lấy nhiều snapshot cách nhau một khoảng phù hợp giúp phân biệt trạng thái nhất thời với trạng thái kéo dài.

### 16.1. Stack lặp lại không tự động là treo

Nếu cùng thread có cùng stack trong ba snapshot, có thể:

- Thread đang chờ một event hợp lệ chưa đến.
- Thread đang bị block lâu.
- Thread đang spin trong một loop.
- Thread không được scheduler cấp CPU.
- Snapshot quá gần nhau để thấy tiến triển.

Cần đối chiếu state, CPU time, wait reason và thay đổi dữ liệu.

### 16.2. Stack thay đổi cũng không tự động có tiến triển hữu ích

Livelock hoặc retry loop có thể thay đổi stack liên tục nhưng không hoàn thành công việc. Theo dõi completion counter và business outcome để biết tiến triển thực sự.

### 16.3. Sampling interval

Interval quá ngắn có thể tạo nhiều dữ liệu tương quan và overhead; quá dài có thể bỏ lỡ sự kiện ngắn. Chọn interval theo thời gian sự cố và chi phí công cụ, đồng thời giữ timestamp chính xác cho từng snapshot.

## 17. Từ stack trace tới nguyên nhân: một quy trình chẩn đoán

1. Xác định process, thread/task, request và thời điểm xảy ra vấn đề.
2. Lấy stack trace/thread dump bằng công cụ phù hợp.
3. Xác nhận symbol/debug information khớp build đang chạy.
4. Xác định state của đúng execution context.
5. Đọc frame hiện tại và caller tới boundary OS/runtime/dependency.
6. Đối chiếu CPU time, wall time và nhiều snapshot.
7. Nếu waiting, tìm wait reason, owner, queue hoặc dependency.
8. Nếu running/runnable, kiểm tra CPU hotspot, scheduler và contention.
9. Kiểm tra các thread/task liên quan để tìm cycle hoặc starvation.
10. Xác nhận bằng metric, log, trace hoặc reproduction trước khi sửa.

### 17.1. Phân loại ban đầu

| Quan sát | Hướng điều tra đầu tiên |
|---|---|
| Running + CPU cao | Hot loop, computation, spin, lock-free retry |
| Runnable + CPU time tăng ít | Scheduler contention, CPU quota, priority |
| Blocked + lock owner xác định | Critical section, lock ordering, owner progress |
| Waiting + future/event | Producer, completion path, cancellation |
| Timed waiting/sleep | Timer, backoff, polling interval, timeout |
| I/O wait | Device/network/storage, completion và timeout |
| Thread pool workers đều waiting | Pool starvation hoặc dependency bottleneck |
| Event loop nằm trong blocking call | Blocking operation trên event-loop thread |
| Nhiều thread cùng chờ một dependency | Dependency saturation hoặc pool exhaustion |

Đây là gợi ý phân luồng điều tra, không phải kết luận tự động. Một stack/state đơn lẻ không đủ để xác nhận root cause.

## 18. Ví dụ: request chậm vì chờ connection pool

Giả sử request có stack:

~~~text
handle_request
  -> load_customer
      -> connection_pool.acquire
          -> condition_wait
~~~

Thread state là `WAITING`, CPU time gần như không tăng. Pool metrics cho thấy mọi connection đều đang được mượn và số waiter tăng.

Diễn giải:

- Request chưa chạy query; nó đang chờ connection.
- CPU optimization trong `load_customer` không giải quyết điểm chờ.
- Cần xem connection borrower nào giữ lâu, transaction/cursor có được đóng không và pool capacity có phù hợp không.
- Nếu tăng worker mà pool không tăng capacity, số waiter có thể tăng thêm.

Stack trace xác định vị trí chờ; pool metrics và borrower stack xác định resource gây chờ.

## 19. Ví dụ: CPU cao do vòng lặp retry

Một thread có stack lặp lại:

~~~text
process_job
  -> update_shared_state
      -> compare_exchange_loop
          -> retry
~~~

Thread state thường xuyên `RUNNING`, CPU time tăng nhanh, nhưng completion throughput không tăng tương ứng. Nhiều thread cùng tranh một shared state.

Đây có thể là contention hoặc livelock-like retry behavior. Cần kiểm tra retry count, contention rate, success rate của atomic operation và khả năng giảm tranh chấp bằng sharding/batching/backoff phù hợp.

## 20. Ví dụ: event loop không xử lý event mới

Thread dump cho thấy event-loop thread nằm trong một synchronous call tới remote service. Queue callback tăng, latency của nhiều request tăng nhưng CPU tổng không cao.

Diễn giải:

- Event loop không ở trạng thái idle chờ poller.
- Nó đang block trong handler.
- Các event khác không được dispatch trên thread đó.
- Cần chuyển thao tác sang async/non-blocking API hoặc worker pool thích hợp, đồng thời có timeout và cancellation.

## 21. Giới hạn và rủi ro khi lấy stack dump

Stack dump hữu ích nhưng có chi phí và có thể làm lộ dữ liệu:

- Dừng hoặc làm chậm thread trong lúc capture tùy công cụ.
- Tạo lượng output lớn với process nhiều thread.
- Có thể chứa path, query, argument hoặc dữ liệu nhạy cảm.
- Có thể không unwind được native frame nếu thiếu symbol.
- Snapshot có thể bỏ lỡ trạng thái ngắn.
- Stack có thể bị cắt vì giới hạn depth/output.
- Một số runtime chỉ cung cấp logical stack hoặc partial stack.

Nên dùng công cụ có mức xâm lấn phù hợp, bảo vệ output, redact dữ liệu nhạy cảm và ghi timestamp/build ID. Trong production, tuân theo policy vận hành và giới hạn quyền truy cập dump.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Stack trace cho biết thread đang dùng CPU.” | Nó cho biết call path; cần state và CPU-time evidence. |
| “Thread ở WAITING nghĩa là process bị treo.” | Waiting có thể là idle hoặc chờ event bình thường. |
| “Runnable nghĩa là đang chạy.” | Runnable chỉ sẵn sàng; scheduler có thể chưa cấp CPU. |
| “CPU thấp nghĩa mọi thread đều idle.” | Một thread có thể bão hòa một core; thread khác đang chờ. |
| “Một stack snapshot đủ chứng minh deadlock.” | Cần wait-for cycle/owner hoặc bằng chứng không thể tiến triển. |
| “Không thấy frame function nghĩa function chưa chạy.” | Inlining, optimization và tail-call có thể làm frame biến mất. |
| “Source line trong stack luôn là instruction chính xác.” | Mapping source-machine có thể gần đúng sau optimization. |
| “Exception stack trace và thread dump là một.” | Một cái mô tả call path lỗi; cái kia snapshot nhiều execution context. |
| “OS thread state chính là coroutine state.” | Runtime task có thể được multiplex trên OS thread. |
| “Event loop nằm trong poller nghĩa event loop bị treo.” | Chờ poller khi idle thường là bình thường. |
| “Cùng stack qua nhiều snapshot nghĩa chắc chắn deadlock.” | Có thể là wait hợp lệ; cần state, owner và progress. |
| “Stack thay đổi nghĩa công việc đang tiến triển.” | Retry/livelock có thể đổi stack mà không hoàn tất work. |
| “Percent CPU của process đủ để tìm thread nóng.” | Cần per-thread CPU hoặc sampled stack khi có nhiều thread. |
| “Timeout ở caller chứng minh operation đã dừng.” | Operation nền có thể vẫn in-flight theo API semantics. |

## 23. Cách tư duy khi đọc stack trace và execution state

~~~text
          IDENTIFY PROCESS / THREAD / TASK
                       |
                CAPTURE STACK
                       |
             RESOLVE SYMBOLS / BUILD
                       |
              READ CALL CHAIN
                       |
              CHECK EXECUTION STATE
                /            \
           RUNNING          WAITING
              |                |
        CPU / SAMPLES      WAIT REASON / OWNER
        HOT LOOP / SPIN    I/O / LOCK / EVENT / POOL
              \                /
               CORRELATE METRICS / TRACES
                       |
             VERIFY PROGRESS OR STALL
                       |
                 ROOT CAUSE
~~~

Stack trace cho biết execution context đang ở đâu trong call path; execution state cho biết nó đang chạy, sẵn sàng được chạy hay chờ một điều kiện. Cần phân biệt state của OS thread với state của task/coroutine, đọc symbol đúng phiên bản, xem nhiều snapshot và đối chiếu CPU time, wall time, wait reason, queue và dependency.

Khi gỡ lỗi runtime, hãy xác định **stack thuộc thread hay task nào, frame trên cùng có ý nghĩa gì, call path đi qua boundary nào, state có đúng cùng execution context không, CPU time có tăng không, nếu đang chờ thì chờ ai/điều gì và hệ thống có hoàn thành công việc hữu ích qua các snapshot hay không**. Kết hợp stack trace với state, metrics, logs và tracing giúp phân biệt CPU-bound, lock contention, I/O wait, scheduler delay, deadlock và starvation trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
