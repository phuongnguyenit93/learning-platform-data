# Hành vi quan sát trên một lần chạy không phải bảo đảm của mọi môi trường

## 1. Một lần chạy thành công chứng minh điều gì?

Giả sử một chương trình chạy thành công mười lần trên máy phát triển. Điều đó chứng minh chương trình đã chạy thành công trong mười lần thử với những input, trạng thái, phiên bản phần mềm, cấu hình, tài nguyên và điều kiện môi trường cụ thể. Nó chưa chứng minh lần chạy tiếp theo sẽ có cùng kết quả, cũng chưa chứng minh chương trình sẽ hoạt động giống vậy trên máy khác, dưới tải khác hoặc sau khi cập nhật hệ thống.

**Hành vi quan sát được (observed behavior)** là điều thực sự xảy ra trong một lần chạy hoặc một tập lần chạy. **Bảo đảm (guarantee)** là điều mà một contract, specification, protocol, API hoặc policy cam kết trong phạm vi và điều kiện được nêu rõ.

Hai khái niệm có liên quan nhưng không đồng nhất. Một chi tiết có thể lặp lại rất nhiều lần vì implementation hiện tại tình cờ luôn hoạt động như vậy. Nếu contract không bảo đảm chi tiết đó, phiên bản khác, scheduler khác, filesystem khác hoặc một timing khác có thể làm nó thay đổi mà vẫn không vi phạm contract.

Bài học thuộc chương **Ngộ nhận thường gặp** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là phân biệt quan sát với cam kết, nhận diện các biến số ảnh hưởng runtime và thiết kế kiểm thử dựa trên invariant thay vì dựa vào một kết quả tình cờ.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Observed behavior** | Hành vi thực tế được ghi nhận trong lần chạy cụ thể |
| **Guarantee** | Cam kết được định nghĩa trong contract/specification |
| **Contract** | Quy định đầu vào, đầu ra, trạng thái và điều kiện mà thành phần phải tuân theo |
| **Invariant** | Điều kiện phải luôn đúng trong phạm vi được xác định |
| **Implementation detail** | Chi tiết nội bộ có thể thay đổi nếu contract không cam kết |
| **Nondeterminism** | Kết quả hoặc thứ tự có thể thay đổi theo timing, scheduling hoặc trạng thái |
| **Environment** | OS, runtime, phần cứng, cấu hình, dependency, quyền và tài nguyên khi chạy |
| **Reproducibility** | Khả năng tái tạo kết quả theo một tập điều kiện và input xác định |
| **Flaky test** | Kiểm thử có thể lúc pass, lúc fail dù code/input có vẻ không đổi |
| **Compatibility** | Mức độ một thành phần tiếp tục hoạt động đúng với phiên bản hoặc môi trường khác |

## 2. Quan sát, quy luật thực nghiệm và bảo đảm là ba mức khác nhau

Khi thấy một hành vi, cần hỏi bằng chứng đang hỗ trợ kết luận ở mức nào:

1. **Một lần quan sát:** điều đó đã xảy ra trong một lần chạy.
2. **Quy luật thực nghiệm:** hành vi lặp lại trong một tập điều kiện và mẫu thử đã quan sát.
3. **Bảo đảm theo contract:** hành vi được tài liệu/specification cam kết trong phạm vi điều kiện xác định.

Ví dụ, một thư mục luôn được liệt kê theo thứ tự tên trên máy hiện tại. Đây có thể là quy luật của filesystem hoặc công cụ đang dùng, nhưng nếu API không cam kết thứ tự thì chương trình không nên dựa vào nó.

### 2.1. Lặp lại nhiều lần không tự biến hành vi thành contract

Một race condition có thể không xuất hiện trong hàng nghìn lần chạy vì timing hiện tại ít tạo ra interleaving nguy hiểm. Việc chưa quan sát thấy lỗi không chứng minh lỗi không tồn tại.

### 2.2. Một lần thất bại cũng không tự xác định root cause

Một request timeout có thể do network, scheduler delay, queueing, dependency hoặc cấu hình. Quan sát timeout là bằng chứng về outcome, không phải kết luận về nguyên nhân.

### 2.3. Mẫu thử chỉ đại diện cho phạm vi đã thử

Test trên một OS, một loại CPU, một bộ input và một mức tải chỉ cung cấp bằng chứng trong phạm vi đó. Muốn mở rộng kết luận, cần xác định những biến số nào có thể ảnh hưởng và kiểm tra các tổ hợp quan trọng.

## 3. Tìm contract trước khi suy ra bảo đảm

Một runtime hoặc hệ thống phần mềm có thể chịu ảnh hưởng của nhiều lớp contract:

- Specification hoặc protocol mà thành phần phải tuân theo.
- API contract của OS hoặc runtime service.
- Contract của thư viện và dependency.
- Schema/configuration contract.
- Deployment policy và resource limit.
- Application-level invariant.

### 3.1. Đọc rõ phạm vi bảo đảm

Một contract có thể bảo đảm thứ tự trong một queue, nhưng không bảo đảm thứ tự giữa hai queue. Một API có thể bảo đảm operation trả về sau khi dữ liệu được chấp nhận vào buffer, nhưng không bảo đảm dữ liệu đã durable trên thiết bị. Một service có thể bảo đảm response khi transaction commit thành công, nhưng không bảo đảm client luôn nhận được response nếu connection bị ngắt.

### 3.2. Điều kiện và ngoại lệ cũng là một phần của contract

Bảo đảm có thể chỉ đúng khi:

- Input hợp lệ.
- Resource limit chưa bị vượt.
- Dependency còn khả dụng.
- Caller có permission.
- Phiên bản protocol tương thích.
- Operation không bị cancellation hoặc timeout.
- Hệ thống đáp ứng giả định về durability/consistency.

Không nên trích một câu trong tài liệu mà bỏ qua điều kiện đi kèm.

### 3.3. Contract khác implementation

Implementation có thể dùng lock, cache, thread pool, polling hoặc một thuật toán cụ thể. Nếu contract không yêu cầu chi tiết đó, caller nên xem nó là nội bộ. Thay đổi implementation vẫn có thể giữ nguyên contract.

## 4. Các lớp bảo đảm trong runtime

Khi đánh giá một hành vi, có thể phân loại:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Application contract | Ứng dụng hứa gì với caller? | Một operation trả kết quả hoặc lỗi đã định nghĩa |
| Runtime/API contract | Runtime/OS cam kết gì? | Semantics của timer, file, socket hoặc synchronization API |
| Protocol contract | Hai đầu giao tiếp hiểu gì giống nhau? | Ordering, acknowledgment, retry semantics |
| Environment policy | Nền tảng giới hạn điều gì? | CPU quota, memory limit, filesystem permission |
| Implementation behavior | Bản hiện tại đang làm thế nào? | Chọn worker theo một heuristic |
| Accidental observation | Lần chạy này tình cờ ra sao? | Thread A luôn in log trước thread B trên máy thử |

Không phải lớp nào cũng có mức bảo đảm như nhau. Cần xác định nguồn có thẩm quyền và phiên bản áp dụng.

## 5. Scheduler không bảo đảm một thứ tự thực thi tình cờ

Trong chương trình nhiều thread hoặc nhiều process, scheduler quyết định execution context nào được chạy và khi nào. Thứ tự có thể thay đổi theo:

- Số core và topology CPU.
- Mức tải của máy.
- Priority và policy scheduling.
- CPU quota hoặc container throttling.
- Interrupt và hoạt động kernel.
- Lock contention và thời gian critical section.
- Timing của I/O và timer.
- Runtime scheduler và thread pool.

### 5.1. Thứ tự log không phải thứ tự logic được bảo đảm

Hai worker có thể xử lý hai job độc lập. Trên một máy, log của worker A thường xuất hiện trước B; trên máy khác, B có thể xuất hiện trước. Nếu yêu cầu nghiệp vụ cần thứ tự, phải dùng sequence, partition ordering, synchronization hoặc protocol phù hợp.

### 5.2. Priority không nhất thiết tạo thứ tự tuyệt đối

Priority có thể ảnh hưởng scheduler, nhưng không tự động bảo đảm một thread luôn chạy trước thread khác. OS policy, quota, blocking và runtime scheduling vẫn ảnh hưởng kết quả.

### 5.3. Thread chạy trước không có nghĩa thread đó nhanh hơn

Một thread có thể được schedule sớm hơn do timing chứ không phải do code nhanh hơn. Để so sánh performance cần workload, warm-up, resource và measurement boundary được kiểm soát.

## 6. Race condition có thể bị che giấu bởi timing hiện tại

Race condition xuất hiện khi kết quả phụ thuộc thứ tự xen kẽ của các thao tác đồng thời mà không có synchronization phù hợp.

Ví dụ:

~~~text
Thread A: read balance = 100
Thread B: read balance = 100
Thread A: write balance = 80
Thread B: write balance = 70
~~~

Nếu hai thao tác đọc/ghi không được phối hợp, một cập nhật có thể ghi đè cập nhật còn lại. Trên máy thử, scheduler có thể thường chạy A xong rồi mới chạy B nên lỗi khó xuất hiện. Dưới tải hoặc số core khác, interleaving có thể thay đổi.

### 6.1. “Chưa từng xảy ra” không phải bằng chứng an toàn

Race có thể hiếm và phụ thuộc timing. Cần xác định shared state, invariant, synchronization boundary và các interleaving có thể xảy ra.

### 6.2. Thêm log có thể làm lỗi biến mất

Logging, breakpoint hoặc debug mode làm thay đổi timing. Một race có thể biến mất khi bật debug vì thread bị chậm lại; đây là hiệu ứng quan sát, không phải bằng chứng bug đã được sửa.

### 6.3. Dùng synchronization theo invariant

Lock, atomic operation, message passing hoặc ownership model phải bảo vệ invariant thực tế. Chỉ thêm delay hoặc sleep để “ép” thứ tự không tạo ra bảo đảm đồng bộ.

## 7. Async completion không bảo đảm thứ tự bắt đầu

Trong hệ thống bất đồng bộ, hai operation có thể được gửi theo thứ tự A rồi B nhưng hoàn tất theo thứ tự B rồi A:

~~~text
submit A
submit B

complete B
complete A
~~~

Điều này có thể xảy ra vì dependency, network, queue hoặc workload của A và B khác nhau.

### 7.1. Submission order, execution order và completion order khác nhau

- **Submission order:** thứ tự caller gửi operation.
- **Execution order:** thứ tự operation thực sự được thực thi.
- **Completion order:** thứ tự operation kết thúc.

Một API chỉ bảo đảm một trong ba thứ tự thì không thể suy rộng sang hai thứ tự còn lại.

### 7.2. Khi cần thứ tự, biểu diễn nó rõ ràng

Có thể dùng sequential chain, ordered queue, partition key, sequence number hoặc dependency graph. Nếu hai operation độc lập, cho phép hoàn tất không theo thứ tự có thể tăng throughput.

### 7.3. Retry làm thay đổi thứ tự quan sát

Operation A thất bại rồi retry có thể hoàn tất sau B dù A được gửi trước. Nếu nghiệp vụ cần thứ tự, retry phải giữ sequence/causal relation hoặc được xử lý qua một coordinator phù hợp.

## 8. Timing và timeout phụ thuộc môi trường

Một timeout 100 ms có thể đủ trên máy local nhưng không đủ khi chạy qua network hoặc dưới tải. Thời gian thực tế chịu ảnh hưởng của:

- Scheduler delay.
- Queue wait.
- CPU throttling.
- Garbage collection hoặc memory pressure nếu có runtime quản lý memory.
- I/O và network latency.
- Dependency load.
- Clock/timer resolution.
- Runtime pause hoặc host suspension.

### 8.1. Timeout là giới hạn chờ, không phải bảo đảm hoàn tất

Timeout 5 giây không có nghĩa operation sẽ hoàn tất trong 5 giây. Nó chỉ quy định caller sẽ chờ tối đa theo semantics của API; operation nền có thể tiếp tục nếu cancellation không được truyền hoặc không được thực thi.

### 8.2. Sleep không bảo đảm thức dậy đúng thời điểm

Yêu cầu sleep 100 ms thường có nghĩa thread không chạy trước khoảng thời gian đó theo API semantics; nó có thể được schedule muộn hơn. Không nên dùng sleep như cơ chế đồng bộ chính xác giữa thread.

### 8.3. Timer và clock khác nhau

Wall clock có thể được điều chỉnh; monotonic clock phù hợp hơn để đo elapsed duration. Timer resolution và scheduling cũng có thể làm callback chạy muộn hơn deadline.

### 8.4. Đừng chọn timeout chỉ từ một lần đo nhanh

Timeout nên dựa trên latency distribution, SLO, retry budget và deadline end-to-end. Một giá trị quá ngắn tạo retry storm; quá dài giữ resource và làm recovery chậm.

## 9. Memory address và layout không cố định

Một lần chạy có thể cho thấy object hoặc allocation thường xuất hiện ở một địa chỉ hoặc layout nhất định. Điều đó không tạo ra bảo đảm rằng lần chạy sau sẽ giống vậy.

Các yếu tố ảnh hưởng:

- Address space layout randomization (ASLR).
- Allocator strategy và fragmentation.
- Process start order.
- Memory pressure và allocation history.
- Runtime/JIT/GC behavior.
- Build optimization và binary layout.
- CPU architecture và ABI.

### 9.1. Không suy luận identity từ địa chỉ

Địa chỉ memory là vị trí trong address space của một process tại một thời điểm. Nó không phải ID bền vững giữa process, lần chạy hoặc máy khác.

### 9.2. Layout nội bộ có thể đổi

Padding, alignment, object layout và field ordering có thể phụ thuộc compiler, ABI, build flags hoặc runtime version. Chỉ dựa vào layout quan sát được là nguy hiểm nếu contract không quy định.

### 9.3. Memory còn hoạt động không có nghĩa pointer/reference còn hợp lệ

Một lần chạy có thể tình cờ không ghi đè vùng memory đã giải phóng. Trên môi trường khác, allocator có thể tái sử dụng vùng đó ngay lập tức. Hành vi “vẫn đọc được” không chứng minh lifetime hợp lệ.

## 10. Cache và hiệu năng warm/cold

Một lần chạy sau có thể nhanh hơn lần đầu vì:

- File/page cache đã nóng.
- CPU cache đã chứa dữ liệu.
- DNS hoặc connection đã được cache/reuse.
- JIT hoặc runtime đã warm-up.
- Dependency đã được khởi tạo.
- Database buffer/cache đã nóng.
- Code path đã được tối ưu theo profile.

### 10.1. Warm run không đại diện cold start

Benchmark chỉ đo sau warm-up có thể không phản ánh startup latency, cold cache hoặc lần truy cập đầu tiên. Cần đo riêng cold-start và steady-state nếu cả hai quan trọng.

### 10.2. Cache hit không phải bảo đảm

Cache có thể bị eviction, invalidation, restart hoặc thay đổi capacity. Chương trình phải đúng cả khi cache miss và cache cold.

### 10.3. Cache làm che giấu dependency failure

Một service có thể hoạt động khi dữ liệu còn trong cache dù dependency đang lỗi. Khi cache hết hạn hoặc bị xóa, lỗi mới xuất hiện. Test cần kiểm tra cả hit, miss, stale và dependency unavailable.

## 11. Filesystem và thứ tự liệt kê

Filesystem có thể khác nhau về:

- Thứ tự trả về khi liệt kê directory.
- Case sensitivity.
- Path separator và reserved names.
- Symlink và hard link semantics.
- Permission và ownership.
- Atomic rename và durability.
- Timestamp resolution.
- File locking.
- Mount và network filesystem behavior.

### 11.1. Không dựa vào thứ tự directory enumeration nếu contract không nói

Nếu chương trình cần thứ tự ổn định, hãy sort theo key được định nghĩa hoặc dùng manifest/sequence. Thứ tự file nhìn thấy trên một filesystem không phải thứ tự nghiệp vụ.

### 11.2. Permission trên máy phát triển khác production

Developer có thể đọc/ghi file nhờ quyền rộng; service account trên production có thể bị từ chối. Test cần dùng identity và mount policy gần với deployment.

### 11.3. Atomic operation và durability phụ thuộc filesystem

Một thao tác rename có thể atomic trong phạm vi filesystem và điều kiện nhất định nhưng không tự bảo đảm dữ liệu bền vững sau power loss. Cần kiểm tra contract của OS/filesystem và storage stack.

## 12. Network và dependency không có latency cố định

Một lần gọi service mất 20 ms không chứng minh mọi lần gọi sau sẽ mất 20 ms. Network và dependency thay đổi theo:

- Routing và network congestion.
- DNS cache/TTL và endpoint selection.
- TLS handshake hoặc connection reuse.
- Load balancing và service discovery.
- Queueing ở remote service.
- Rate limit và quota.
- Retry và timeout.
- Region, zone và khoảng cách địa lý.
- Packet loss hoặc connection reset.

### 12.1. Local success không bảo đảm remote success

Test trên localhost có thể bỏ qua DNS, TLS, firewall, proxy, service identity và network policy. Integration test nên đi qua boundary thực tế hoặc môi trường tương đương.

### 12.2. Connection reuse không phải lúc nào cũng xảy ra

Một lần chạy có thể dùng connection pool đã warm. Sau restart hoặc idle timeout, request phải tạo connection mới và chịu DNS/connect/TLS cost.

### 12.3. Remote side effect có thể xảy ra dù caller timeout

Caller timeout không chứng minh remote operation đã dừng. Cần operation ID, idempotency hoặc API query status nếu retry có thể tạo side effect trùng.

## 13. Locale, timezone và cấu hình môi trường

Một chương trình có thể cho kết quả khác khi environment thay đổi:

- Locale khác làm format số/ngày khác.
- Timezone khác làm timestamp hiển thị khác.
- Encoding khác làm text parse khác.
- Environment variable khác làm endpoint hoặc feature flag khác.
- Working directory khác làm relative path trỏ nơi khác.
- Certificate store khác làm TLS validation khác.
- User/group khác làm permission khác.

### 13.1. Không dùng implicit default khi dữ liệu cần ổn định

Protocol và storage format nên xác định encoding, timezone và format. Không nên parse `01/02/2026` mà không biết convention ngày/tháng.

### 13.2. Config phải được quan sát cùng kết quả

Khi so sánh hai lần chạy, cần biết config revision, profile, feature flags, dependency version và identity. Nếu không, có thể quy nhầm khác biệt do environment thành bug code.

## 14. Resource limit và tải hệ thống

Một chương trình có thể chạy tốt khi có 16 core, 32 GB RAM và không bị giới hạn file descriptor, nhưng thất bại trong container có quota thấp hơn.

Các giới hạn có thể thay đổi:

- CPU quota/weight.
- Memory và swap limit.
- PID/thread limit.
- File descriptor/handle limit.
- Disk quota và ephemeral storage.
- Connection pool capacity.
- Network bandwidth và rate limit.
- Queue capacity.
- Execution deadline.

### 14.1. Host còn tài nguyên không có nghĩa process được dùng

Container hoặc service manager có thể áp quota riêng. Process có thể bị throttled hoặc OOM-kill dù host vẫn còn tài nguyên tổng.

### 14.2. Throughput phụ thuộc workload mix

Một lần benchmark với request nhỏ không đại diện request có payload lớn, query phức tạp hoặc fan-out nhiều dependency. Capacity phải được mô tả cùng workload và giới hạn môi trường.

### 14.3. Overload có thể đổi hành vi

Khi tải cao, queue, timeout, retry, eviction và rejection bắt đầu xuất hiện. Không thể suy từ hành vi steady-state tải thấp rằng hệ thống sẽ tiếp tục hành xử giống vậy khi saturation.

## 15. Version, build và implementation detail

Hai bản build từ cùng source có thể khác do:

- Compiler/linker version.
- Optimization flags.
- Feature flags.
- Dependency versions.
- Build-time configuration.
- Target architecture/ABI.
- Generated code hoặc build metadata.

Hai runtime version có thể khác scheduling, garbage collection, JIT, loader, timer hoặc implementation strategy trong khi vẫn giữ contract tương thích.

### 15.1. Implementation detail có thể thay đổi

Một thư viện hôm nay dùng một worker thread, ngày mai có thể dùng pool. Một runtime hiện tại thực thi callback theo một thứ tự thường thấy, phiên bản mới có thể thay đổi scheduler. Nếu caller dựa vào chi tiết nội bộ không được cam kết, upgrade có thể làm lộ bug caller.

### 15.2. Pin version không thay thế contract

Pin dependency giúp tái tạo môi trường, nhưng không làm một behavior undocumented trở thành guarantee. Vẫn cần dựa trên contract và test đúng assumptions.

### 15.3. Compatibility không có nghĩa mọi chi tiết không đổi

Một phiên bản mới có thể giữ API contract nhưng thay latency, memory footprint, scheduling hoặc log format nội bộ. Chỉ những điều được contract cam kết mới nên được dùng làm assumption.

## 16. Startup, shutdown và failure path

Một lần chạy bình thường không chứng minh các lifecycle path khác cũng đúng:

- Cold start có thể thiếu cache hoặc dependency chưa sẵn sàng.
- Restart có thể gặp stale file hoặc state cũ.
- Graceful shutdown có thể khác forced termination.
- Crash có thể bỏ qua cleanup.
- Retry có thể tạo duplicate operation.
- Recovery có thể phải xử lý transaction hoặc job dở dang.

### 16.1. Startup order không nên dựa vào timing tình cờ

Nếu service A cần service B, việc B thường khởi động trước A trên máy phát triển không tạo dependency guarantee. Cần readiness check, retry/backoff có giới hạn hoặc orchestration dependency rõ.

### 16.2. Shutdown race

Một request có thể đến đúng lúc instance đóng admission gate. Cần atomic transition và in-flight tracking thay vì dựa vào một biến boolean được đọc ở nhiều nơi.

### 16.3. Failure path phải là một phần của thiết kế

Network partition, process crash, disk full và timeout không phải những trường hợp “không bao giờ xảy ra”. Chúng cần policy, observability và recovery.

## 17. Nondeterminism không đồng nghĩa lỗi

Một số hành vi được phép thay đổi:

- Thứ tự thread chạy.
- Thời điểm callback được dispatch.
- Địa chỉ memory.
- Cache hit/miss.
- Thứ tự request hoàn tất.
- Chọn replica hoặc endpoint.
- Thời điểm scheduler cấp CPU.

Nếu contract cho phép nhiều kết quả hợp lệ, test không nên yêu cầu đúng một thứ tự hoặc một giá trị tình cờ. Thay vào đó, kiểm tra tập kết quả hợp lệ và invariant.

### 17.1. Deterministic input chưa đủ bảo đảm deterministic execution

Cùng input có thể tạo kết quả khác nếu chương trình phụ thuộc race, random seed, clock, iteration order, external state hoặc concurrent update.

### 17.2. Có thể kiểm soát nondeterminism khi cần

Đối với test hoặc replay, có thể inject clock, seed random, fake dependency, scheduler control hoặc record/replay event. Nhưng môi trường được kiểm soát chỉ chứng minh hành vi trong mô hình đó; vẫn cần test tích hợp trên runtime thật.

### 17.3. Không nên loại bỏ concurrency chỉ để test luôn có một thứ tự

Nếu production cần concurrent execution, test cần kiểm tra invariant dưới interleaving khác nhau. Một test tuần tự hoàn toàn có thể bỏ sót lỗi chỉ xuất hiện khi chạy đồng thời.

## 18. Reproducibility và điều kiện để tái tạo một lần chạy

Muốn tái tạo hành vi, cần lưu đủ context:

- Artifact/build ID và dependency versions.
- OS/kernel/runtime version.
- CPU architecture và feature baseline.
- Configuration/profile/feature flags.
- Input và initial state.
- Random seed nếu có.
- Clock/timezone/locale.
- Resource limits và workload.
- External dependency version/state.
- Scheduling/trace context nếu vấn đề liên quan concurrency.

### 18.1. Reproduce không chỉ là chạy lại cùng command

Cùng command nhưng khác file, environment variable, network endpoint, database state hoặc process identity vẫn là một lần chạy khác về điều kiện.

### 18.2. Giữ dữ liệu mà không làm lộ secret

Có thể lưu config revision, redacted effective config, dependency identity và secret version/reference. Không nên lưu raw password/token chỉ để tái tạo lỗi.

### 18.3. Production issue có thể không tái tạo trên máy phát triển

Khác biệt về tải, quota, topology, permission, timing và dữ liệu có thể làm lỗi biến mất. Dùng staging gần production, captured trace và controlled replay giúp thu hẹp khoảng cách.

## 19. Thiết kế test dựa trên invariant thay vì chi tiết tình cờ

Một test bền vững xác minh điều contract yêu cầu, không khẳng định một thứ tự hoặc timing không được cam kết.

### 19.1. Test invariant

Ví dụ:

- Tổng tiền sau các cập nhật đồng thời vẫn bằng kết quả hợp lệ theo transaction contract.
- Mỗi job chỉ tạo một side effect nghiệp vụ theo idempotency key.
- Request đã admit trước shutdown được tính vào in-flight.
- Không có request mới được admit sau khi gate đóng.
- File output chỉ được coi là hoàn tất sau khi manifest được publish.
- Resource được release sau khi owner kết thúc theo lifecycle contract.

### 19.2. Tránh assert timing tuyệt đối khi không có guarantee

Test `sleep(100 ms)` rồi khẳng định callback chắc chắn đã chạy là mong manh. Tốt hơn là chờ condition/future/event với deadline, hoặc dùng synchronization primitive cho test.

### 19.3. Tránh assert thứ tự không được cam kết

Nếu hai job độc lập, test nên kiểm tra cả hai hoàn tất và output đúng, không nên bắt buộc A phải log trước B trừ khi contract yêu cầu ordering.

### 19.4. Property-based và stress testing

Property-based test tạo nhiều input để kiểm tra invariant; stress/concurrency test thay đổi scheduling và tải để tăng khả năng lộ race. Chúng bổ sung cho unit test nhưng không tự chứng minh mọi interleaving đã được thử.

## 20. Ma trận kiểm thử theo môi trường

Không nhất thiết thử mọi tổ hợp có thể có. Hãy chọn chiều có khả năng ảnh hưởng contract:

| Chiều | Biến thể cần cân nhắc |
|---|---|
| OS/runtime | Phiên bản được hỗ trợ, kernel baseline |
| CPU | Architecture và feature baseline |
| Resource | CPU/memory/PID/FD quota thấp và cao |
| Load | Idle, steady, burst, saturation |
| Cache | Cold, warm, eviction |
| Network | Normal, latency cao, timeout, partition |
| Dependency | Healthy, slow, unavailable, version skew |
| Concurrency | Một worker, nhiều worker, race/stress |
| Lifecycle | Cold start, restart, graceful stop, force kill |
| Identity | Quyền đầy đủ theo contract, permission bị từ chối |
| Locale/time | Locale/timezone khác nhau, clock adjustment |
| Storage | Permission, full disk, restart, partial write |

### 20.1. Ưu tiên theo rủi ro

Chọn tổ hợp có thể làm thay đổi correctness, security, durability hoặc availability. Ví dụ service xử lý tiền cần test concurrency, idempotency và ambiguous commit; worker xử lý file cần test partial write, permission và disk full.

### 20.2. Compatibility matrix phải có phạm vi hỗ trợ

Không cần tuyên bố hỗ trợ mọi OS/CPU. Hãy nêu rõ target được hỗ trợ, baseline và trường hợp không hỗ trợ. Test matrix xác minh cam kết đó.

## 21. Flaky test và cách đọc kết quả

Flaky test là test có thể pass hoặc fail không ổn định trong điều kiện tưởng như giống nhau. Nguyên nhân có thể gồm:

- Race condition.
- Sleep-based synchronization.
- Shared test data hoặc port.
- Test phụ thuộc thứ tự chạy.
- External service không ổn định.
- Resource contention trong CI.
- Clock/timezone hoặc locale.
- Cleanup thiếu sau test trước.
- Random seed không được lưu.

### 21.1. Retry test không sửa root cause

Chạy lại cho tới khi pass có thể che giấu race hoặc external dependency flakiness. Retry có thể hữu ích để thu thập tần suất, nhưng cần điều tra và sửa nguyên nhân.

### 21.2. Test isolation

Mỗi test nên có resource namespace riêng, dữ liệu khởi tạo rõ, cleanup có thể lặp và không phụ thuộc thứ tự. Nếu test cần shared resource, phải serialize hoặc dùng coordination rõ ràng.

### 21.3. Ghi lại context của failure

Lưu seed, build ID, runtime version, test order, timing, resource metrics và relevant trace. Không ghi secret hoặc dữ liệu nhạy cảm.

## 22. Observability giúp phân biệt hành vi với nguyên nhân

Một log “request completed in 2 seconds” là quan sát. Để giải thích vì sao, cần thêm:

- Request/correlation ID.
- Queue wait và service time.
- CPU time và wall time.
- Dependency spans.
- Retry/timeout count.
- Runtime/OS/build/config version.
- Resource utilization và quota.
- Lifecycle state.

### 22.1. Correlation không phải causation

Hai metric cùng tăng không tự chứng minh metric này gây ra metric kia. Trace, controlled experiment và thay đổi có kiểm soát giúp xác định quan hệ nhân quả.

### 22.2. Sampling có thể bỏ lỡ sự kiện hiếm

Trace/log sampling giảm chi phí nhưng có thể không ghi lại failure hiếm. Với sự kiện quan trọng, dùng error-triggered sampling, event counters hoặc durable audit phù hợp.

### 22.3. Một snapshot không đại diện toàn bộ lifecycle

Snapshot tại thời điểm khỏe mạnh không chứng minh process chưa từng bị stall; snapshot tại thời điểm lỗi không cho biết toàn bộ lịch sử. Cần kết hợp time series, event và trace.

## 23. Ví dụ: thứ tự file tình cờ ổn định

Một batch processor đọc directory và xử lý file theo thứ tự filesystem trả về. Trên workstation, file luôn xuất hiện theo tên tăng dần nên output có vẻ ổn định. Khi chuyển sang filesystem khác, thứ tự thay đổi và kết quả tổng hợp khác.

Nguyên nhân không nhất thiết là filesystem sai. Ứng dụng đã dựa vào một thứ tự không được contract cam kết.

Cách sửa:

1. Xác định thứ tự nghiệp vụ có thực sự cần thiết không.
2. Nếu cần, sort theo key ổn định hoặc đọc manifest có sequence.
3. Nếu file độc lập, thiết kế xử lý không phụ thuộc thứ tự.
4. Test trên filesystem/OS khác và với thứ tự đầu vào xáo trộn.

## 24. Ví dụ: request luôn hoàn tất theo thứ tự trên máy test

Một test gửi request A rồi B và luôn thấy response A trước B. Trong production, A gọi database chậm còn B dùng cache nên B hoàn tất trước.

Nếu client cần kết quả theo thứ tự, phải dùng sequence hoặc serialize operation theo contract. Nếu không cần, client phải chấp nhận completion order khác submission order.

Không nên thêm sleep vào B để tái tạo thứ tự quan sát trên test; điều đó chỉ che giấu thiếu contract.

## 25. Ví dụ: benchmark warm cache tạo kỳ vọng sai

Benchmark chạy cùng input nhiều lần trên một process. Lần đầu đọc dữ liệu từ storage; các lần sau lấy từ page cache hoặc application cache. Báo cáo chỉ lấy kết quả các lần sau nên production cold start có latency cao hơn dự kiến.

Cách kiểm tra:

- Đo cold start và warm steady-state riêng.
- Xác định cache layer nào đang nóng.
- Test cache miss/eviction và dependency chậm.
- Ghi rõ warm-up protocol trong benchmark.
- So sánh cùng workload, resource và measurement boundary.

## 26. Ví dụ: một lần timeout không chứng minh server đã dừng

Client gửi yêu cầu tạo resource, chờ 5 giây rồi timeout. Client retry với request mới. Server có thể đã tạo resource sau 5,1 giây và tiếp tục xử lý request thứ hai, dẫn tới hai resource.

Timeout chỉ cho biết client không nhận được kết quả trong deadline. Nó không chứng minh server chưa thực hiện side effect.

Cách thiết kế:

- Dùng stable operation ID/idempotency key.
- Cho phép tra cứu trạng thái operation.
- Truyền deadline/cancellation theo contract.
- Thiết kế server xử lý duplicate an toàn.
- Ghi rõ outcome ambiguous và recovery policy.

## 27. Checklist trước khi biến một quan sát thành giả định

Trước khi dựa vào một hành vi, hãy hỏi:

1. Hành vi này được contract nào cam kết?
2. Guarantee áp dụng cho phiên bản và môi trường nào?
3. Điều kiện và ngoại lệ của guarantee là gì?
4. Đây có thể là implementation detail không?
5. Có phụ thuộc timing, scheduler, concurrency hoặc random seed không?
6. Có phụ thuộc OS, filesystem, CPU, locale, clock hoặc resource limit không?
7. Có dependency hoặc external state nào thay đổi không?
8. Một lần chạy khác có thể cho kết quả khác mà vẫn đúng contract không?
9. Test đang kiểm tra invariant hay một chi tiết tình cờ?
10. Có thể ghi lại context để tái tạo failure không?

Nếu không tìm thấy guarantee, hãy coi hành vi là không được bảo đảm cho tới khi contract được xác nhận hoặc thiết kế được sửa để không phụ thuộc vào nó.

## 28. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Chạy thành công một lần nghĩa là chương trình đúng.” | Chỉ chứng minh một outcome trong điều kiện của lần chạy đó. |
| “Lặp lại hàng nghìn lần không lỗi nghĩa là không có race.” | Interleaving nguy hiểm có thể hiếm hoặc chưa xuất hiện. |
| “Log luôn theo thứ tự thread chạy.” | Log order còn phụ thuộc buffering, flush và collector. |
| “Thread A luôn chạy trước B trên máy test.” | Scheduler không nhất thiết bảo đảm thứ tự đó. |
| “Submit A trước B nghĩa A hoàn tất trước.” | Submission, execution và completion order khác nhau. |
| “Sleep 100 ms nghĩa callback chạy đúng sau 100 ms.” | Scheduler/timer có thể làm callback chạy muộn. |
| “Timeout nghĩa remote operation đã dừng.” | Remote side effect có thể tiếp tục hoặc đã commit. |
| “Địa chỉ memory ổn định giữa các lần chạy.” | ASLR, allocator và build layout có thể thay đổi địa chỉ. |
| “Directory enumeration luôn có thứ tự.” | Chỉ dựa vào thứ tự nếu API/filesystem contract cam kết. |
| “Cache hit trong test sẽ có ở production.” | Cache có thể cold, evicted hoặc invalidated. |
| “CPU còn rảnh nghĩa process có thể dùng thêm.” | Quota/container policy có thể giới hạn riêng process. |
| “Chạy trên localhost tương đương chạy qua network.” | DNS, TLS, routing, proxy và remote queue tạo điều kiện khác. |
| “Debug mode tái hiện lỗi tốt hơn.” | Debugging có thể thay đổi timing và che giấu race. |
| “Pin dependency biến undocumented behavior thành guarantee.” | Pin chỉ cố định phiên bản; contract vẫn là căn cứ. |
| “Retry test tới khi pass là đủ.” | Retry có thể che giấu flaky behavior và race chưa được xử lý. |
| “Cùng input luôn tạo cùng output.” | External state, concurrency, clock và nondeterminism có thể ảnh hưởng kết quả. |

## 29. Cách tư duy về observed behavior và guarantee

~~~text
                ONE OBSERVED RUN
                       |
             RECORD CONDITIONS
      INPUT / BUILD / OS / CONFIG / LOAD
                       |
             FIND THE GOVERNING CONTRACT
                       |
             IS BEHAVIOR GUARANTEED?
                 /             \
               YES              NO
                |                |
        CHECK CONDITIONS     TREAT AS VARIABLE
        AND VERSION           / IMPLEMENTATION DETAIL
                |                |
                +-------+--------+
                        |
              DEFINE INVARIANTS
                        |
             TEST ACROSS VARIATIONS
                        |
              OBSERVE AND REPRODUCE
~~~

Hành vi quan sát được là bằng chứng về một lần chạy trong điều kiện cụ thể. Bảo đảm chỉ đến từ contract có thẩm quyền và chỉ áp dụng trong phạm vi điều kiện, phiên bản và boundary được nêu. Scheduler, concurrency, timing, memory layout, cache, filesystem, network, locale, configuration, resource limit và dependency đều có thể khiến lần chạy khác cho kết quả khác.

Khi thiết kế hoặc gỡ lỗi runtime, hãy xác định **điều gì thực sự được cam kết, điều kiện nào đi kèm, chi tiết nào chỉ là implementation hiện tại, biến môi trường nào có thể thay đổi và invariant nào phải luôn đúng**. Test qua nhiều điều kiện có ý nghĩa, kiểm soát nondeterminism khi cần và lưu đủ context để tái tạo failure giúp tránh biến một quan sát tình cờ thành giả định sai trong runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
