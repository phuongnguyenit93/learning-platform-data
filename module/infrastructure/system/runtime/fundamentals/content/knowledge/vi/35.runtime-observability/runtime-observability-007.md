# Các sự kiện tùy chọn của GC, JIT và bộ lập lịch

Runtime có thể phát ra các sự kiện chẩn đoán để mô tả điều đang xảy ra bên trong quá trình thực thi. Một số sự kiện liên quan tới quản lý bộ nhớ như bắt đầu và kết thúc chu kỳ garbage collection (GC); một số mô tả quá trình biên dịch hoặc chuyên biệt hóa mã như JIT compilation và deoptimization; một số khác ghi lại việc task được đưa vào hàng chờ, worker bắt đầu chạy hoặc công việc bị tạm dừng. Khi được bật và thu thập đúng cách, các sự kiện này giúp giải thích vì sao ứng dụng có pause, warm-up chậm, queue tăng hoặc latency biến động.

Những sự kiện này thường là **tùy chọn** vì việc phát, ghi và truyền chúng có thể tiêu tốn CPU, bộ nhớ, I/O và dung lượng lưu trữ. Một runtime có thể không có GC hoặc JIT; một runtime khác có thể hỗ trợ nhưng chỉ phát một phần sự kiện, yêu cầu bật provider riêng hoặc chỉ cung cấp ở một chế độ chẩn đoán. Vì vậy cần hiểu nguồn sự kiện, điều kiện bật, mức chi tiết, chi phí và giới hạn diễn giải trước khi dùng chúng để kết luận nguyên nhân.

Bài học thuộc chương **Quan sát runtime** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. GC, JIT và scheduler được trình bày như các loại dịch vụ có thể xuất hiện trong một runtime hoặc nền tảng thực thi; không phải mọi chương trình đều có đủ cả ba.

## 1. Sự kiện runtime là gì?

Sự kiện runtime (runtime event) là một bản ghi mô tả một điều đã xảy ra hoặc một mốc trong quá trình thực thi. Sự kiện thường có tên, thời điểm, nguồn phát, process/thread hoặc execution context liên quan và một tập thuộc tính.

Ví dụ:

- Một chu kỳ GC bắt đầu hoặc hoàn tất.
- Một vùng nhớ được thu gom hoặc compact.
- Một hàm được đưa vào hàng chờ biên dịch JIT.
- Một đoạn mã được biên dịch thành công hoặc thất bại.
- Một guard bị thất bại và runtime deoptimize về đường chạy tổng quát.
- Một task được enqueue, dequeue, bắt đầu chạy hoặc bị suspend.
- Một worker bị đánh thức hoặc một task được chuyển sang worker khác.

Sự kiện giúp trả lời “điều gì đã xảy ra và khi nào?”. Nó thường bổ sung cho metric, trace, log và profile thay vì thay thế các nguồn quan sát đó.

### 1.1. Event, metric, trace và log

| Loại dữ liệu | Mô tả | Ví dụ |
| --- | --- | --- |
| Event | Một sự kiện hoặc mốc cụ thể | GC pause bắt đầu lúc T và kết thúc lúc T+12 ms |
| Metric | Giá trị được tổng hợp theo thời gian | GC pause time mỗi phút, queue depth hiện tại |
| Trace | Chuỗi span mô tả đường đi của một operation | Request đi qua API, queue, worker và database |
| Log | Bản ghi thông điệp do thành phần phát ra | Runtime báo compilation thất bại |
| Profile | Mẫu thống kê về nơi CPU/thời gian được sử dụng | Hàm nào chiếm nhiều CPU trong một khoảng |

Một event stream có thể được tổng hợp thành metric hoặc liên kết với trace. Nhưng nếu chỉ lưu metric tổng hợp, ta có thể mất chi tiết về thứ tự và ngữ cảnh của từng sự kiện.

### 1.2. Sự kiện không phải lúc nào cũng là một sự thật đầy đủ

Event có thể bị lấy mẫu, lọc, mất do buffer đầy hoặc chỉ phát khi provider được bật. Một chuỗi event thiếu không chứng minh rằng hoạt động tương ứng không xảy ra. Trước khi suy luận, cần biết cấu hình thu thập và khả năng mất sự kiện.

## 2. Vì sao các sự kiện này thường là tùy chọn?

Runtime có thể cung cấp mức telemetry khác nhau:

- Chỉ metric tổng hợp có chi phí thấp.
- Event mức cơ bản như chu kỳ GC hoặc compilation summary.
- Event chi tiết theo từng task, object, method hoặc phase.
- Trace/profile có stack, call site hoặc execution context.
- Diagnostic mode có thêm thông tin nội bộ và buffer lớn hơn.

Mức chi tiết càng cao thường càng có chi phí. Ví dụ, phát event cho mọi allocation hoặc mọi lần chuyển task có thể tạo hàng triệu bản ghi trong thời gian ngắn.

### 2.1. Các lý do không bật mặc định

- **CPU overhead:** runtime cần kiểm tra điều kiện, tạo payload và phát event.
- **Memory overhead:** event buffer và metadata chiếm bộ nhớ.
- **I/O overhead:** ghi file hoặc truyền event có thể gây contention.
- **Data volume:** event chi tiết tạo lượng dữ liệu lớn.
- **Timing perturbation:** instrumentation có thể làm thay đổi timing và che hoặc tạo ra triệu chứng.
- **Privacy:** event có thể chứa tên module, đường dẫn, symbol, tenant ID hoặc thông tin nhạy cảm nếu cấu hình không cẩn thận.
- **Compatibility:** tên event, field và semantics có thể thay đổi theo runtime/provider version.

### 2.2. Không có một công tắc chung cho mọi runtime

Một số runtime dùng event provider; một số dùng diagnostic API, tracing session, logging category, profiler hoặc hệ thống telemetry của nền tảng. Tên và cách bật phụ thuộc implementation.

Không nên giả định rằng bật một tùy chọn chung sẽ thu được toàn bộ GC, JIT và scheduler events. Hãy kiểm tra provider, event catalog, version và quyền cần thiết của runtime cụ thể.

## 3. Các nguồn phát sự kiện

Sự kiện có thể đến từ nhiều lớp:

- Runtime memory manager hoặc garbage collector.
- JIT compiler hoặc execution engine.
- Task scheduler, thread pool hoặc event loop.
- Hệ điều hành và kernel tracing.
- Thư viện hoặc framework sử dụng runtime.
- Agent giám sát hoặc profiler gắn vào process.
- Application instrumentation.

Một event scheduler của runtime có thể mô tả task được đưa vào worker queue; một event scheduler của OS có thể mô tả thread được schedule lên CPU. Hai sự kiện cùng nói về scheduling nhưng ở hai tầng khác nhau.

### 3.1. Provider và event catalog

Provider là thành phần công bố các event có thể thu thập. Event catalog thường mô tả:

- Event name hoặc identifier.
- Provider/source.
- Field và kiểu dữ liệu.
- Đơn vị của giá trị.
- Event bắt đầu/kết thúc hay event tức thời.
- Điều kiện phát.
- Version hoặc compatibility level.

Nên lưu lại provider version và cấu hình session cùng dữ liệu thu thập để lần phân tích sau hiểu được schema đã dùng.

## 4. Vòng đời thu thập event

Một pipeline thu thập thường gồm:

1. Chọn provider và nhóm event cần quan sát.
2. Cấu hình filter, sampling và threshold.
3. Bật session hoặc diagnostic listener.
4. Runtime phát event vào buffer hoặc consumer.
5. Consumer đọc, enrich và liên kết event.
6. Ghi ra file, stream hoặc hệ thống observability.
7. Tổng hợp, truy vấn và phân tích.
8. Tắt session hoặc giảm mức thu thập khi không còn cần.

```mermaid
flowchart LR
    A["GC / JIT / Scheduler"] --> B["Runtime event providers"]
    B --> C["Filter / sampling / thresholds"]
    C --> D["Event buffer"]
    D --> E["Collector / agent"]
    E --> F["Storage / trace / analytics"]
    F --> G["Metrics and diagnosis"]
    H["Configuration and permissions"] --> C
```

Buffer giúp tách producer khỏi consumer, nhưng không làm event miễn phí. Nếu consumer chậm hơn producer, buffer có thể đầy và event bị drop, block hoặc làm producer chịu backpressure tùy implementation.

### 4.1. Bật trước hay bật khi có sự cố?

Có thể dùng hai chiến lược:

- **Continuous low-cost collection:** thu một tập event/metric cơ bản liên tục để giữ baseline và phát hiện bất thường.
- **On-demand detailed capture:** chỉ bật event chi tiết khi điều tra một process, instance hoặc khoảng thời gian cụ thể.

Một số runtime hỗ trợ bật/tắt provider động; một số yêu cầu cấu hình lúc startup hoặc restart. Cần xác minh trước khi thiết kế quy trình vận hành.

## 5. Sự kiện liên quan đến garbage collection

GC là cơ chế quản lý lifetime của một số vùng nhớ/object trong runtime. Không phải mọi runtime đều có GC; một số dùng cấp phát/giải phóng tường minh, reference counting hoặc cơ chế khác.

Khi có GC, event có thể mô tả các phase và kết quả của quá trình thu gom:

- Chu kỳ GC bắt đầu, kết thúc hoặc bị hủy.
- Lý do kích hoạt, nếu runtime cung cấp.
- Generation/heap region được xử lý.
- Thời gian pause hoặc thời gian phase concurrent.
- Dung lượng heap trước và sau.
- Số byte được cấp phát hoặc thu hồi.
- Promotion giữa các vùng/generation.
- Compaction, relocation hoặc pinning statistics.
- Finalization/cleanup queue nếu được cung cấp.
- Allocation failure hoặc memory pressure event.

### 5.1. Event bắt đầu và kết thúc chu kỳ

Event bắt đầu có thể chứa cycle ID, loại GC và reason. Event kết thúc có thể chứa duration, heap size sau thu gom hoặc kết quả.

Khi ghép cặp, cần dùng identifier hoặc correlation field nếu provider cung cấp. Không nên chỉ ghép theo thứ tự dòng log nếu nhiều chu kỳ hoặc phase có thể xen kẽ.

### 5.2. Stop-the-world pause và concurrent phase

Một số collector cần tạm dừng một phần hoặc toàn bộ mutator threads trong một phase; một số phase khác có thể chạy đồng thời với ứng dụng. Event có thể báo:

- Thời điểm bắt đầu/kết thúc pause.
- Pause reason.
- Phase concurrent bắt đầu/kết thúc.
- Thời gian tổng của chu kỳ.

**Thời gian một chu kỳ GC không đồng nghĩa với thời gian ứng dụng bị pause.** Một chu kỳ có thể kéo dài hàng trăm millisecond nhưng chỉ có một hoặc vài pause ngắn; ngược lại, một pause ngắn nhưng trùng request nhạy latency vẫn có thể gây spike rõ rệt.

### 5.3. Allocation và heap events

Event allocation chi tiết có thể giúp xác định workload tạo nhiều object hoặc buffer. Tuy nhiên, event cho từng allocation thường rất nhiều và có overhead. Một số runtime chỉ cung cấp allocation sample hoặc thống kê theo khoảng.

Các số liệu cần phân biệt:

- Allocation rate: lượng dữ liệu được cấp phát trong một đơn vị thời gian.
- Live heap: lượng object còn được xem là sống tại một thời điểm.
- Reclaimed bytes: lượng dữ liệu được thu hồi.
- Committed/reserved memory: vùng nhớ runtime đã commit hoặc reserve.
- Process RSS: bộ nhớ resident của process theo accounting OS.

Allocation rate cao không nhất thiết có nghĩa memory leak. Live heap tăng bền vững có thể đáng điều tra hơn, nhưng vẫn cần xem workload, cache và thời điểm lấy mẫu.

### 5.4. Promotion, compaction và pinned objects

Collector có thể di chuyển object hoặc chuyển object sang vùng/generation khác. Event promotion/compaction có thể giúp giải thích:

- Vì sao một số object tồn tại qua nhiều chu kỳ.
- Vì sao thời gian compact tăng.
- Vì sao pinned region hoặc fragmentation ảnh hưởng hiệu quả thu gom.
- Vì sao heap size sau GC thay đổi.

Ý nghĩa cụ thể của generation, region và pinning phụ thuộc collector; không nên so sánh trực tiếp số liệu giữa hai runtime khác nhau nếu semantics không tương đương.

## 6. Diễn giải GC events đúng cách

Một số lỗi diễn giải thường gặp:

- Thấy một GC cycle dài rồi kết luận ứng dụng pause suốt thời gian đó.
- Thấy nhiều GC event rồi kết luận chắc chắn có memory leak.
- So sánh heap size trước/sau mà bỏ qua allocation giữa hai lần đo.
- Xem mọi allocation là chi phí xấu dù workload cần tạo object tạm.
- Bỏ qua concurrent phase, pinned object và native memory.
- Coi event bị thiếu là không có GC.

### 6.1. Liên kết GC với latency

Để xác định GC có liên quan tới request chậm hay không, đối chiếu:

- Timestamp pause với request latency spike.
- Process/thread hoặc worker bị ảnh hưởng.
- GC reason và phase.
- Allocation rate trước pause.
- Heap/live set và memory pressure.
- CPU throttling hoặc host contention cùng thời điểm.

Tương quan thời gian là dấu hiệu để điều tra, chưa tự chứng minh quan hệ nhân quả. Một host đang quá tải có thể vừa làm GC chậm vừa làm request chậm.

### 6.2. Event GC bị thiếu

Nếu event start có nhưng không có event end, có thể:

- Process bị crash hoặc terminate.
- Collector/consumer bị dừng.
- Buffer bị overflow.
- Filter chỉ giữ một loại event.
- Event end chưa được flush trước khi capture kết thúc.

Cần kiểm tra session status, drop counter và process lifecycle trước khi suy ra chu kỳ bị treo.

## 7. Sự kiện liên quan đến JIT và compilation

JIT (Just-in-Time compilation) là một lựa chọn của một số runtime. Runtime có JIT có thể biên dịch hoặc chuyên biệt hóa một phần mã khi chương trình đang chạy. Runtime khác có thể chỉ thông dịch, chạy mã đã biên dịch trước hoặc dùng một execution engine khác.

Khi JIT được hỗ trợ, event có thể mô tả:

- Method/function hoặc code region được yêu cầu compile.
- Compile request được enqueue, bắt đầu và kết thúc.
- Tier hoặc optimization level.
- Thời gian biên dịch.
- Kích thước mã máy được tạo.
- Kết quả thành công/thất bại và lý do.
- Inline decision hoặc optimization summary.
- Code cache usage hoặc pressure.
- Guard failure, invalidation và deoptimization.

### 7.1. Compile request và compile completion

Một event compile request chỉ cho biết runtime đã yêu cầu biên dịch. Nó không có nghĩa mã đã sẵn sàng để chạy. Cần ghép với event bắt đầu/kết thúc hoặc trạng thái code publication.

Nếu compilation chạy bất đồng bộ, request có thể tiếp tục dùng interpreter hoặc mã tier thấp trong khi compiler worker xử lý bản tối ưu hơn.

### 7.2. Tiered compilation

Một runtime có thể tạo nhiều phiên bản mã:

- Đường chạy ban đầu để bắt đầu nhanh.
- Tier trung gian dựa trên profile.
- Tier tối ưu hơn sau khi thu thập đủ thông tin.

Event tier/level giúp nhận biết khi nào code được nâng cấp. Tên tier và số cấp không giống nhau giữa các runtime.

### 7.3. Inlining và optimization events

Một số provider có thể báo hàm được inline hoặc một optimization được áp dụng/từ chối. Những event này giúp giải thích code size và performance, nhưng không phải runtime nào cũng công bố chi tiết quyết định optimizer.

Không nên kết luận “không có event inline” nghĩa là không có inlining; có thể provider không phát loại event đó hoặc capture không bật nó.

## 8. Deoptimization và code invalidation

JIT có thể tối ưu dựa trên giả định runtime như kiểu dữ liệu thường gặp, shape/layout object hoặc nhánh thường được chọn. Khi giả định không còn đúng, runtime có thể:

- Fail guard và chuyển sang đường thực thi tổng quát.
- Invalidate compiled code.
- Deoptimize về trạng thái có thể tiếp tục.
- Biên dịch lại theo profile mới.

Event deoptimization thường có thể chứa code region, reason, guard hoặc metadata liên quan. Nó không nhất thiết là lỗi ứng dụng; đó có thể là cơ chế bảo đảm tính đúng đắn khi giả định chuyên biệt không còn đúng.

### 8.1. Deoptimization và performance

Deoptimization lặp lại có thể làm tăng chi phí nếu runtime liên tục chuyển giữa code path chuyên biệt và tổng quát. Tuy nhiên một event đơn lẻ không đủ kết luận vấn đề. Cần xem tần suất, reason, code region, compilation lại và latency liên quan.

### 8.2. Warm-up

Trong runtime có JIT/profile, thời gian đầu có thể chậm hơn do:

- Nạp module và resolve dependency.
- Thu thập profile.
- Compile các đoạn mã thường dùng.
- Tạo cache hoặc code metadata.
- Chuyển tier sau một số lần gọi.

Khi đo hiệu năng, cần tách startup, warm-up và steady-state. Một capture chỉ gồm giai đoạn warm-up không đại diện cho trạng thái ổn định; ngược lại, chỉ đo steady-state có thể bỏ qua chi phí khởi động quan trọng.

## 9. Code cache và tài nguyên của JIT

JIT cần tài nguyên để biên dịch, lưu mã và quản lý metadata. Một số event/metric có thể báo:

- Compile queue depth.
- Compiler worker activity.
- Compile duration.
- Code cache size/usage.
- Allocation hoặc eviction của code region.
- Compilation failure.
- Recompile/invalidation count.

Code cache pressure có thể khiến runtime phải thu hồi hoặc biên dịch lại mã, tùy implementation. Không nên coi code cache giống application heap; chúng có lifecycle và cách accounting khác nhau.

## 10. Sự kiện liên quan đến scheduler

Scheduler quyết định task hoặc thread nào được chạy, ở đâu và khi nào. Trong runtime, có thể có scheduler cấp task/fiber/coroutine; hệ điều hành có scheduler cấp thread/process; hypervisor có scheduler cấp vCPU.

Các event scheduler tùy runtime/nền tảng có thể gồm:

- Task/job được enqueue.
- Task được dequeue hoặc bắt đầu chạy.
- Worker/thread được đánh thức.
- Task yield, suspend, resume hoặc complete.
- Task bị chuyển worker hoặc execution context.
- Work stealing.
- Queue wait hoặc scheduler delay.
- Thread bị block/unblock.
- Worker pool tăng/giảm.
- Task bị hủy hoặc hết deadline.

### 10.1. Runtime scheduler và OS scheduler

Một runtime có thể xếp nhiều task lên một nhóm OS thread. Event runtime mô tả task chờ hoặc được chạy trên worker; event OS mô tả thread được schedule trên CPU.

Một task có thể đã được runtime dequeue nhưng thread chứa worker chưa được OS cấp CPU ngay. Vì vậy cần phân biệt:

- Queue wait của task trong runtime.
- Thời gian worker/thread runnable nhưng chờ OS scheduler.
- Thời gian thực sự chạy trên CPU.
- Thời gian task bị block chờ I/O hoặc lock.

### 10.2. Event enqueue, start và completion

Nếu provider phát đủ các mốc, có thể ước lượng:

- Queue delay = start time - enqueue time.
- Execution interval = completion time - start time.
- End-to-end task time = completion time - creation/enqueue time.

Các khoảng này chỉ chính xác nếu timestamp cùng clock domain, event không bị mất và semantics của từng mốc đã được xác định. Execution interval có thể bao gồm cả thời gian task block hoặc suspend, không đồng nghĩa CPU time.

### 10.3. Work stealing và task migration

Một số scheduler chuyển task giữa worker để cân bằng tải. Event migration/work stealing có thể giúp tìm worker mất cân bằng hoặc task bị chuyển quá thường xuyên.

Migration không nhất thiết là vấn đề. Nó có thể là hành vi bình thường của scheduler. Cần xem chi phí chuyển context, locality, lock contention và queue delay trước khi kết luận.

## 11. Diễn giải scheduler events

Một số tình huống:

- Queue delay tăng nhưng execution time ổn định: có thể thiếu worker hoặc admission vượt capacity.
- Worker bận nhưng throughput không tăng: có thể lock contention, blocking hoặc downstream wait.
- Task liên tục suspend/resume: có thể là I/O bình thường hoặc polling không hiệu quả.
- Thread runnable nhưng ít CPU: có thể host contention, quota hoặc priority.
- Một worker có queue dài trong khi worker khác rảnh: có thể partitioning hoặc scheduling policy chưa cân bằng.

Event runtime không nhất thiết cho biết nguyên nhân OS-level. Để xác định thread có bị preempt hoặc CPU throttling hay không, có thể cần OS/hypervisor metrics hoặc tracing tương ứng.

### 11.1. Queue delay không đồng nghĩa CPU starvation

Task có thể chờ vì:

- Chưa có worker phù hợp.
- Concurrency limit.
- Admission control.
- Lock hoặc resource dependency.
- Scheduler policy.
- Worker đang bị OS scheduler trì hoãn.

Phải đối chiếu event của runtime với trạng thái worker, thread và tài nguyên liên quan.

## 12. Schema event và các field cần quan tâm

Một event hữu ích thường có một số field chuẩn:

| Field | Mục đích |
| --- | --- |
| timestamp | Thời điểm event được ghi nhận |
| provider/source | Thành phần phát event |
| event_name/id | Loại sự kiện |
| process_id | Process phát hoặc sở hữu hoạt động |
| thread_id/worker_id | Thread/worker liên quan nếu có |
| activity_id/correlation_id | Liên kết các event thuộc cùng hoạt động |
| duration | Thời lượng và đơn vị nếu event mô tả interval |
| reason/status | Lý do hoặc kết quả |
| version | Schema/provider/runtime version |
| payload fields | Heap size, generation, code region, queue depth... |

Không phải event nào cũng có đủ các field trên. Khi thiếu field, cần biết liệu provider không hỗ trợ hay filter đã loại bỏ nó.

### 12.1. Timestamp và clock domain

Event có thể dùng:

- Wall clock để liên hệ với log và thời gian thực.
- Monotonic clock để đo duration không bị ảnh hưởng bởi chỉnh giờ.
- Timestamp tương đối từ process start.
- Clock riêng của tracing provider hoặc thiết bị.

Không nên lấy hai timestamp thuộc clock domain khác nhau rồi trừ trực tiếp nếu chưa chuyển đổi. Clock wall có thể bị điều chỉnh; monotonic phù hợp hơn cho duration trong cùng clock domain.

### 12.2. Event ordering

Trong hệ thống nhiều thread, event có thể được buffer rồi flush bất đồng bộ. Thứ tự nhận ở collector có thể khác thứ tự phát. Một event từ worker A có timestamp trước event từ worker B nhưng tới collector sau.

Khi phân tích quan hệ nhân quả, ưu tiên activity/correlation ID, sequence number và timestamp nguồn nếu có. Không suy ra thứ tự chỉ từ thứ tự dòng trong file đã merge.

### 12.3. Duration và đơn vị

Duration có thể tính bằng tick, nanosecond, microsecond hoặc millisecond. Cần đọc schema/provider metadata. Không nên mặc định mọi field tên duration đều dùng cùng đơn vị hoặc cùng cách làm tròn.

## 13. Ghép event thành một câu chuyện thực thi

Một event đơn lẻ thường chỉ cho biết một mốc. Khi kết hợp các nguồn, có thể hiểu mối quan hệ:

1. Request được nhận.
2. Task được enqueue.
3. Worker bắt đầu chạy sau một khoảng queue wait.
4. Runtime phát GC pause.
5. Task tiếp tục.
6. JIT compile hoàn tất và code tier mới được dùng.
7. Task kết thúc.

### 13.1. Correlation ID

Nếu runtime/provider hỗ trợ activity ID hoặc context propagation, nên liên kết event với request/job/trace. Tránh dùng payload nhạy cảm làm correlation ID.

Nếu không có correlation trực tiếp, có thể đối chiếu process/thread, time window và operation metadata, nhưng kết luận sẽ kém chắc chắn hơn.

### 13.2. Phân biệt event toàn process với event theo request

GC cycle hoặc JIT compilation có thể ảnh hưởng nhiều request cùng lúc; không nhất thiết được phát riêng cho từng request. Scheduler event có thể thuộc task cụ thể nhưng không chứa request identity.

Một request chậm trong khoảng GC pause là bằng chứng về sự trùng thời gian; để xác định tác động, cần xem worker bị pause, task nào đang chạy và latency distribution của các request cùng thời điểm.

## 14. Filter, sampling và threshold

Event collection cần được giới hạn theo mục tiêu:

- Chỉ bật provider cần thiết.
- Chọn event name/category thay vì thu tất cả.
- Lọc theo process, instance, worker hoặc time window.
- Chỉ phát allocation chi tiết khi vượt threshold nếu runtime hỗ trợ.
- Sampling event tần suất cao.
- Giới hạn kích thước buffer và thời gian capture.
- Dùng ring buffer giữ phần dữ liệu gần nhất khi có sự cố.

### 14.1. Sampling làm thay đổi cách diễn giải

Nếu chỉ lấy một phần event, count quan sát được không bằng tổng count thực. Có thể ước lượng theo sampling ratio nếu cơ chế sampling và phân phối phù hợp, nhưng không nên coi số sample là số chính xác.

Sampling có thể bỏ lỡ event hiếm hoặc burst ngắn. Với sự kiện quan trọng như crash/termination, cần một kênh ghi nhận bền vững riêng nếu yêu cầu không được mất.

### 14.2. Threshold

Threshold giúp giảm event volume bằng cách chỉ ghi những operation vượt một mức duration, allocation size hoặc queue delay. Cần ghi rõ threshold và đơn vị trong metadata capture; nếu không, việc so sánh hai lần thu thập có thể gây hiểu nhầm.

## 15. Buffer, event loss và backpressure

Runtime có thể phát event nhanh hơn collector xử lý. Khi đó:

- Buffer có thể tăng bộ nhớ.
- Event có thể bị drop khi buffer đầy.
- Producer có thể bị block hoặc chịu backpressure.
- Collector có thể flush chậm.
- Disk/network sink có thể trở thành bottleneck.

### 15.1. Theo dõi dropped events

Nếu provider có counter cho dropped/lost events, cần lưu cùng capture. Khi event loss khác 0, các phép đếm, ghép cặp start/end và kết luận về thứ tự có thể không đầy đủ.

Không có lost-event counter cũng không chứng minh chắc chắn rằng không mất dữ liệu; một số provider không công bố hoặc collector không truyền metadata này.

### 15.2. Ring buffer và capture có thời hạn

Ring buffer giữ một cửa sổ event gần nhất và ghi đè dữ liệu cũ khi đầy. Nó hữu ích để giữ bằng chứng ngay trước một sự cố, nhưng cần chọn kích thước phù hợp và lưu buffer ra nơi bền vững trước khi process kết thúc.

Capture dài không giới hạn có thể làm tăng disk usage và ảnh hưởng hiệu năng. Nên đặt duration, maximum size và điều kiện dừng.

## 16. Overhead và tác động của instrumentation

Khi bật event, hệ thống có thể:

- Thêm branch hoặc counter vào đường chạy.
- Tạo payload và copy metadata.
- Lấy timestamp hoặc stack.
- Đồng bộ giữa producer và buffer.
- Ghi file hoặc truyền qua IPC/network.
- Làm tăng CPU và memory pressure.

Mức overhead phụ thuộc runtime, event category, sampling, consumer và workload. Không có một tỷ lệ cố định đúng cho mọi môi trường.

### 16.1. Đo overhead của chính công cụ

Có thể chạy so sánh:

1. Baseline khi không bật event chi tiết.
2. Bật event cơ bản.
3. Bật nhóm event cần điều tra.
4. Bật stack/sample chi tiết nếu thực sự cần.

So sánh throughput, latency, CPU, memory, event loss và output volume. Nếu instrumentation làm thay đổi đáng kể workload, cần ghi nhận điều đó khi diễn giải kết quả.

### 16.2. Observer effect

Instrumentation có thể thay đổi hệ thống đang quan sát. Ví dụ event scheduler quá chi tiết làm tăng lock contention; allocation tracing làm thay đổi allocation timing; file sink cạnh tranh I/O với workload.

Capture chẩn đoán là một phép đo có chi phí, không phải cửa sổ hoàn toàn trong suốt.

## 17. Quyền truy cập và dữ liệu nhạy cảm

Event có thể chứa:

- Đường dẫn file và module.
- Tên symbol hoặc function.
- Process/thread/tenant identifier.
- Endpoint và địa chỉ mạng.
- Stack trace.
- Metadata về workload hoặc dữ liệu nghiệp vụ.

Nên:

- Chỉ cấp quyền bật/đọc diagnostic provider cho người hoặc agent cần thiết.
- Giới hạn thời gian và phạm vi capture.
- Redact field nhạy cảm.
- Bảo vệ file/stream event bằng quyền phù hợp.
- Đặt retention và xóa dữ liệu theo policy.
- Không đưa payload, token hoặc secret vào event tự định nghĩa.

Stack trace và tên module có thể tiết lộ cấu trúc nội bộ. Event có ID tenant hoặc request cần được xử lý như telemetry có thể liên kết với người dùng.

## 18. Các kịch bản điều tra

### 18.1. Request latency tăng cùng lúc với GC pause

Kiểm tra:

- Pause duration và pause reason.
- Request latency histogram trong cùng time window.
- Worker/thread nào bị ảnh hưởng.
- Allocation rate và live heap.
- Host CPU/memory pressure.
- Event loss và timestamp quality.

Nếu pause ngắn nhưng trùng request rất nhạy latency, tác động có thể đáng kể. Nếu cycle dài nhưng phần lớn concurrent, không nên gán toàn bộ cycle duration cho pause.

### 18.2. Startup nhanh nhưng steady-state mới nhanh

Kiểm tra:

- JIT compile request/completion.
- Tier transition.
- Warm-up duration.
- Deoptimization/invalidation.
- Code cache usage.
- Request latency theo thời gian từ process start.

Nếu JIT không có trong runtime, tìm nguyên nhân khác như cache warm-up, connection pool initialization hoặc lazy loading.

### 18.3. Queue delay tăng nhưng task execution không đổi

Kiểm tra:

- Enqueue-to-start duration.
- Queue depth và worker utilization.
- Concurrency limit/admission control.
- OS thread scheduling và CPU throttling.
- Task migration/work stealing.
- Blocking worker và downstream wait.

Queue delay cao không tự chứng minh thiếu CPU; task có thể đang chờ slot, lock hoặc dependency.

### 18.4. GC/JIT/scheduler event có vẻ biến mất

Kiểm tra:

- Provider có được bật trên process đúng không.
- Event category có bị filter không.
- Sampling/threshold có loại event không.
- Capture có bắt đầu trước hoạt động không.
- Buffer overflow hoặc lost-event counter.
- Provider version/schema có thay đổi không.
- Process có kết thúc trước khi flush không.

## 19. Ví dụ: một capture có chọn lọc

Một service có latency spike ngắn. Thay vì thu mọi event trong thời gian dài, operator chọn:

- GC cycle và pause summary.
- JIT compile/deoptimization summary nếu runtime hỗ trợ JIT.
- Scheduler enqueue/start/complete và queue delay.
- Process/worker identity.
- Request trace ID nếu có thể liên kết an toàn.
- CPU throttling và memory pressure metrics từ nền tảng.

Capture được giới hạn theo process và thời gian, dùng ring buffer vừa đủ, đồng thời ghi provider version, filter, sampling ratio và dropped-event count.

Luồng phân tích:

```mermaid
flowchart TD
    A["Latency alert"] --> B["Select process and time window"]
    B --> C["Enable GC / JIT / scheduler providers"]
    C --> D["Collect with filters and bounded buffer"]
    D --> E["Check lost events and capture metadata"]
    E --> F["Correlate events with request traces and host metrics"]
    F --> G["Form hypotheses"]
    G --> H["Repeat with narrower capture or controlled test"]
    H --> I["Confirm or reject cause"]
```

Một giả thuyết có thể là GC pause trùng latency spike; một giả thuyết khác là task queue delay tăng do worker saturation. Cần đối chiếu dữ liệu và thử nghiệm kiểm soát trước khi thay đổi cấu hình runtime.

## 20. Đo lường và chẩn đoán

Các chỉ số nên ghi kèm event stream:

| Nhóm | Chỉ số/metadata |
| --- | --- |
| Capture | Session ID, provider/version, start/end time, filter |
| Event quality | Dropped/lost count, buffer utilization, sampling ratio |
| GC | Cycle count, pause duration, allocation rate, heap before/after, reclaimed bytes |
| JIT | Compile count/duration, tier, code cache usage, deoptimization count |
| Scheduler | Queue depth, enqueue-to-start delay, task duration, worker utilization |
| Process | Process ID, start time, restart count, runtime version |
| Correlation | Trace/activity ID, request ID đã được pseudonymize, thread/worker ID |
| Overhead | CPU, memory, I/O và latency khi capture |

### 20.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| GC cycle dài nhưng pause ngắn | Concurrent phase chiếm phần lớn cycle | Tách pause time khỏi total cycle duration |
| Latency spike trùng pause | Request bị ảnh hưởng bởi stop-the-world phase | Đối chiếu request/thread và pause interval |
| Allocation rate cao nhưng live heap ổn định | Nhiều object tạm được thu gom nhanh | Xem allocation source và GC frequency |
| JIT compile time cao lúc startup | Warm-up hoặc compile queue | Tách startup, warm-up và steady-state |
| Deoptimization lặp lại | Runtime assumptions/guards thường xuyên mất hiệu lực | Xem reason, code region và recompile |
| Queue delay cao, execution time ổn định | Worker saturation, admission limit hoặc OS scheduling delay | Đối chiếu runtime queue với thread/CPU metrics |
| Event start thiếu event end | Event loss, process termination hoặc capture kết thúc sớm | Kiểm tra session status và lost counter |
| Capture làm latency tăng | Instrumentation overhead hoặc sink contention | So sánh baseline và capture profile |
| Không thấy GC/JIT events | Runtime không có feature, provider chưa bật hoặc filter quá chặt | Kiểm tra capability/provider/version |
| Thứ tự event có vẻ sai | Buffering, multi-thread flush hoặc clock domain khác | Dùng timestamp nguồn, sequence và correlation ID |

### 20.2. Quy trình điều tra

1. Xác định câu hỏi cụ thể: GC pause, JIT warm-up hay scheduler queue delay.
2. Xác nhận runtime có cung cấp nhóm event cần thiết không.
3. Ghi lại runtime/provider version và cấu hình capture.
4. Chọn event tối thiểu, filter và time window phù hợp.
5. Theo dõi buffer, sampling và lost-event count.
6. Chuẩn hóa timestamp, duration và clock domain.
7. Liên kết event với request/trace, process/thread và host metrics.
8. Phân biệt thời gian queue, execution, pause và CPU time.
9. Đánh giá overhead của instrumentation.
10. Lặp lại capture có kiểm soát để xác minh giả thuyết.

## 21. Các nguyên tắc sử dụng an toàn

- **Bắt đầu từ câu hỏi:** chỉ bật event cần thiết để kiểm tra một giả thuyết.
- **Xác minh capability:** không giả định mọi runtime có GC, JIT hoặc cùng scheduler model.
- **Ghi provider/version:** event schema và semantics có thể thay đổi.
- **Giới hạn capture:** đặt filter, sampling, threshold, buffer và duration.
- **Theo dõi event loss:** không xem stream thiếu là bằng chứng hoạt động không xảy ra.
- **Dùng clock phù hợp:** monotonic cho duration trong cùng clock domain; wall clock để liên hệ thời gian thực.
- **Tách các loại thời gian:** GC cycle, pause, queue wait và CPU time không đồng nghĩa.
- **Liên kết context:** dùng process/thread/activity/trace ID khi có thể.
- **Đo overhead:** so sánh baseline với mức instrumentation đang bật.
- **Bảo vệ telemetry:** giới hạn quyền, redact secret và đặt retention.
- **Không kết luận từ một event:** kết hợp event, metric, trace, log và controlled reproduction.
- **Tắt hoặc giảm capture sau điều tra:** tránh giữ chế độ chi tiết không cần thiết trong thời gian dài.

## 22. Những nhầm lẫn thường gặp

**“Mọi runtime đều có GC và JIT.”** Không đúng. Đây là các dịch vụ tùy thuộc kiến trúc runtime; có môi trường không dùng GC hoặc JIT.

**“Event là đầy đủ mọi thứ đã xảy ra.”** Không đúng. Provider có thể filter, sample, drop hoặc không phát một loại event.

**“GC cycle duration chính là pause time.”** Không đúng. Chu kỳ có thể gồm nhiều phase concurrent và một hoặc nhiều pause.

**“Allocation rate cao nghĩa là memory leak.”** Không đúng. Allocation cao có thể là object tạm được thu gom nhanh; cần xem live heap và retention.

**“Deoptimization luôn là lỗi.”** Không đúng. Nó có thể là cơ chế bình thường khi giả định JIT không còn đúng.

**“Task start nghĩa là task đã chạy CPU liên tục.”** Không đúng. Task có thể block, suspend hoặc bị OS scheduler trì hoãn sau khi bắt đầu.

**“Queue delay cao chứng minh thiếu CPU.”** Không đúng. Task có thể chờ worker slot, lock, admission policy hoặc dependency.

**“Thứ tự dòng event là thứ tự thực tế.”** Không chắc chắn. Buffering và flush bất đồng bộ có thể đổi thứ tự nhận.

**“Bật mọi event sẽ giúp chẩn đoán tốt hơn.”** Không nhất thiết. Event volume và overhead lớn có thể làm thay đổi workload hoặc làm mất event do buffer quá tải.

**“Không thấy event nghĩa là không có hoạt động.”** Không đúng nếu provider chưa bật, runtime không hỗ trợ hoặc capture bị mất dữ liệu.

## 23. Tự kiểm tra

**Câu 1.** Vì sao GC, JIT và scheduler events thường là tùy chọn?

**Trả lời:** Thu thập chi tiết có thể tốn CPU, memory, I/O và tạo dữ liệu lớn; một số runtime cũng không có GC hoặc JIT.

**Câu 2.** Event khác metric thế nào?

**Trả lời:** Event ghi một sự kiện/mốc cụ thể; metric tổng hợp giá trị theo thời gian hoặc tập mẫu.

**Câu 3.** Vì sao GC cycle duration không bằng pause duration?

**Trả lời:** Chu kỳ có thể gồm phase chạy đồng thời với ứng dụng và nhiều pause riêng biệt.

**Câu 4.** Allocation rate cao có chứng minh memory leak không?

**Trả lời:** Không. Cần xem live heap, object retention, reclaimed bytes và xu hướng theo thời gian.

**Câu 5.** Deoptimization có phải lúc nào cũng là lỗi runtime?

**Trả lời:** Không. Nó có thể xảy ra khi guard hoặc giả định JIT không còn đúng và runtime quay về đường thực thi tổng quát.

**Câu 6.** Queue delay của task có thể bao gồm những gì?

**Trả lời:** Thời gian chờ worker, concurrency slot, admission policy hoặc scheduler; không nhất thiết là thời gian chờ CPU.

**Câu 7.** Vì sao cần lost-event counter?

**Trả lời:** Khi buffer đầy hoặc consumer chậm, event có thể bị drop; thiếu event có thể làm sai phép đếm và ghép cặp start/end.

**Câu 8.** Vì sao cần phân biệt monotonic clock và wall clock?

**Trả lời:** Monotonic clock phù hợp đo duration không bị chỉnh giờ; wall clock giúp liên hệ với thời gian thực và log hệ thống.

**Câu 9.** Làm sao giảm observer effect?

**Trả lời:** Chỉ bật provider cần thiết, giới hạn time window, sampling và buffer; đo overhead so với baseline và tắt capture chi tiết sau điều tra.

**Ghi nhớ:** GC, JIT và scheduler events là các nguồn chẩn đoán tùy chọn, tùy thuộc runtime và provider. Chúng giúp quan sát chu kỳ thu gom, pause, compilation, deoptimization, queue và worker activity; nhưng event có thể bị filter, sample hoặc drop. Cần phân biệt GC cycle với pause, allocation với live heap, task queue delay với CPU time và runtime scheduler với OS scheduler. Ghi provider/version, timestamp/clock domain, correlation context và lost-event count; giới hạn capture để kiểm soát overhead và bảo vệ dữ liệu. Kết luận nên dựa trên nhiều nguồn quan sát và thử nghiệm có kiểm soát trong runtime của chương trình và phần mềm nói chung.
