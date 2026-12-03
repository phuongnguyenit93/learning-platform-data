# Đăng ký công việc và nhận thông báo khi hoàn thành

Một thao tác có thể cần chờ mạng, đĩa, thiết bị hoặc một thành phần khác. Nếu luồng gọi phải đứng chờ cho tới khi thao tác kết thúc, thời gian chờ đó có thể chiếm worker và làm giảm khả năng phục vụ công việc khác. Với mô hình **thực thi bất đồng bộ (asynchronous execution)**, bên gọi đăng ký công việc, nhận một định danh hoặc đối tượng theo dõi, rồi tiếp tục làm việc khác. Khi thao tác hoàn tất hoặc thất bại, runtime thông báo kết quả để chương trình xử lý tiếp.

Điểm cốt lõi của mô hình này là tách **thời điểm khởi tạo thao tác** khỏi **thời điểm nhận kết quả**. Việc đăng ký thành công chỉ cho biết hệ thống đã tiếp nhận hoặc bắt đầu theo hợp đồng API; nó không có nghĩa thao tác đã hoàn tất. Chương trình phải theo dõi vòng đời, gắn kết quả với đúng yêu cầu và giữ dữ liệu cần thiết cho tới khi không còn bên nào sử dụng.

Bài học thuộc chương **Bất đồng bộ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các khái niệm áp dụng cho I/O, worker pool, event loop, tác vụ nền, tiến trình và thiết bị; cách đăng ký và nhận completion tùy hệ điều hành hoặc runtime.

## 1. Vì sao cần đăng ký rồi nhận thông báo?

Giả sử một dịch vụ cần đọc dữ liệu từ mạng:

- Request A gửi yêu cầu đọc và phải chờ mạng phản hồi.
- Trong lúc A chờ, request B và C vẫn có thể được xử lý.
- Khi dữ liệu của A đến, runtime thông báo để chương trình tiếp tục xử lý A.

Nếu mỗi request phải giữ một worker bị block trong suốt thời gian I/O, số worker cần thiết có thể tăng rất nhanh khi thời gian chờ dài. Mô hình bất đồng bộ cho phép worker khởi tạo thao tác rồi nhường quyền thực thi.

Một quy trình khái quát:

1. Chuẩn bị dữ liệu và trạng thái cần cho thao tác.
2. Đăng ký/submit công việc cho runtime, hệ điều hành hoặc dịch vụ.
3. Nhận mã trạng thái tiếp nhận, operation ID, handle hoặc future.
4. Tiếp tục công việc khác thay vì chờ kết quả ngay.
5. Khi có completion, runtime phát callback, event hoặc completion record.
6. Chương trình lấy kết quả, xử lý dữ liệu/lỗi và hoàn tất vòng đời operation.

## 2. Đồng bộ và bất đồng bộ khác nhau ở đâu?

**Đồng bộ (synchronous)** thường có nghĩa caller nhận kết quả ngay trong luồng điều khiển hiện tại và có thể phải chờ thao tác hoàn tất. **Bất đồng bộ (asynchronous)** tách việc khởi tạo khỏi việc nhận kết quả; caller có thể tiếp tục trước khi thao tác hoàn tất.

| Khía cạnh | Đồng bộ | Bất đồng bộ |
| --- | --- | --- |
| Khởi tạo | Gọi thao tác và chờ kết quả | Submit/đăng ký thao tác |
| Luồng gọi | Có thể bị block | Có thể tiếp tục công việc khác |
| Kết quả | Trả trực tiếp khi hoàn tất | Đến sau qua callback, event, future hoặc completion queue |
| Quản lý trạng thái | Thường nằm trên call stack hiện tại | Cần giữ operation state qua nhiều thời điểm |
| Lỗi | Có thể trả trực tiếp hoặc qua exception | Có thể đến khi nhận completion |
| Hủy | Caller có thể dừng chờ hoặc yêu cầu hủy tùy API | Cần giao thức cancellation riêng và xử lý completion muộn |

Không phải mọi API có tên async đều bảo đảm không block trong mọi giai đoạn. Việc tạo request, cấp buffer, lấy khóa hoặc submit tới hệ điều hành vẫn có thể thực hiện một số công việc đồng bộ. Cần đọc hợp đồng API.

## 3. Bất đồng bộ không đồng nghĩa chạy song song

Ba khái niệm thường bị nhầm:

- **Asynchronous:** caller không cần chờ thao tác hoàn tất trước khi tiếp tục.
- **Concurrent:** nhiều công việc có vòng đời chồng lấn và có thể tiến triển xen kẽ.
- **Parallel:** nhiều công việc thực sự chạy cùng thời điểm trên các đơn vị xử lý khác nhau.

Một event loop đơn luồng có thể xử lý nhiều thao tác bất đồng bộ: nó submit I/O, xử lý công việc khác, rồi nhận completion sau. Các thao tác có vòng đời chồng lấn nhưng callback có thể lần lượt chạy trên một thread duy nhất.

Ngược lại, một worker pool có thể xử lý completion hoặc tác vụ nền trên nhiều thread và chạy song song. Bất đồng bộ không tự quyết định số thread hay mức song song.

## 4. Vòng đời của một asynchronous operation

Một thao tác bất đồng bộ thường có các trạng thái khái niệm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Created | Đã tạo mô tả công việc và dữ liệu cần thiết |
| Submitted | Đã gửi yêu cầu tới runtime/OS/dịch vụ |
| Pending | Đang chờ thực hiện hoặc chờ tài nguyên |
| Completing | Kết quả đang được chuyển giao hoặc xử lý |
| Completed | Hoàn tất thành công |
| Failed | Hoàn tất với lỗi |
| Cancellation requested | Đã yêu cầu hủy nhưng chưa chắc đã dừng |
| Cancelled | Hệ thống xác nhận thao tác đã hủy theo hợp đồng |

Sơ đồ:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Submitted: Submit
    Submitted --> Pending: Được tiếp nhận
    Submitted --> Failed: Submit thất bại
    Pending --> Completing: Có completion
    Pending --> CancellationRequested: Request cancel
    CancellationRequested --> Cancelled: Hủy được xác nhận
    CancellationRequested --> Completing: Hoàn tất thắng cuộc đua
    Completing --> Completed: Kết quả thành công
    Completing --> Failed: Kết quả lỗi
    Completed --> [*]: Consume và cleanup
    Failed --> [*]: Consume và cleanup
    Cancelled --> [*]: Cleanup
```

Đây là mô hình tổng quát. API cụ thể có thể gộp một số trạng thái, trả kết quả đồng bộ ngay khi submit, hoặc báo completion ngay cả khi thao tác đã hoàn tất rất nhanh.

### 4.1. Submit thành công không phải completion

Một lời gọi submit có thể trả về:

- Đã tiếp nhận yêu cầu; kết quả sẽ đến sau.
- Thao tác đã hoàn tất ngay và kết quả có sẵn.
- Không thể đăng ký do lỗi tham số, tài nguyên hoặc trạng thái handle.

Caller phải phân biệt **lỗi khi đăng ký** với **lỗi khi thực hiện**. Nếu submit thất bại ngay, có thể không có completion record nào được phát. Nếu submit thành công nhưng thao tác I/O thất bại sau đó, lỗi thường xuất hiện trong completion.

## 5. Đăng ký công việc: cần lưu những gì?

Để xử lý completion đúng, runtime hoặc ứng dụng cần giữ đủ ngữ cảnh liên quan tới operation. Một cấu trúc mô tả khái niệm có thể gồm:

```text
Operation:
    operation_id
    resource_handle
    operation_type
    input_buffer
    output_buffer
    requested_length
    deadline
    cancellation_state
    completion_handler
    user_context
```

Không phải API nào cũng yêu cầu caller tự tạo cấu trúc này; một số runtime đóng gói phần lớn trạng thái trong task/future hoặc đối tượng request. Tuy vậy, các thông tin cần thiết vẫn phải tồn tại ở đâu đó cho tới khi completion được xử lý.

### 5.1. Operation ID và correlation ID

**Operation ID** dùng để nhận diện một thao tác bất đồng bộ cụ thể. Khi có nhiều thao tác cùng chờ, completion cần được ghép với đúng operation.

**Correlation ID** có thể gắn thao tác với request nghiệp vụ lớn hơn, chẳng hạn một yêu cầu tạo đơn có nhiều bước I/O. Một request có thể tạo nhiều operation ID nhưng cùng correlation ID.

Hai loại ID giúp:

- Tìm đúng buffer và trạng thái cần xử lý.
- Ghép completion với request ban đầu.
- Ghi log và trace xuyên qua nhiều worker/dịch vụ.
- Phát hiện completion trùng hoặc đến muộn.
- Tránh nhầm kết quả giữa các thao tác cùng loại.

Không nên dùng một chỉ số mảng có thể tái sử dụng mà không có generation/version; completion cũ có thể tới sau khi slot đã được gán cho operation mới.

## 6. Những cách nhận thông báo hoàn thành

Runtime và hệ điều hành cung cấp nhiều kiểu giao tiếp completion. Các kiểu phổ biến:

### 6.1. Callback

Caller đăng ký một hàm xử lý sẽ được gọi khi thao tác hoàn tất:

```text
submit_read(handle, buffer, on_complete)

function on_complete(result):
    if result.success:
        process(buffer, result.bytes_read)
    else:
        handle_error(result.error)
```

Callback giúp nối trực tiếp completion với xử lý tiếp theo. Tuy nhiên, cần biết callback chạy ở đâu:

- Trên event loop thread.
- Trên worker pool.
- Trên thread do hệ điều hành hoặc thư viện quản lý.
- Ngay trong lời gọi submit nếu thao tác hoàn tất đồng bộ theo một nhánh API.

Nếu callback chạy trên event loop thread, xử lý quá lâu có thể chặn mọi handler khác. Nếu callback chạy trên thread khác, cần chú ý đồng bộ trạng thái dùng chung.

### 6.2. Future và promise

**Future** là đối tượng đại diện cho kết quả sẽ có trong tương lai. **Promise** hoặc completion source là phía có trách nhiệm đặt kết quả thành công hoặc lỗi.

```text
future = submit_async_operation()

future.then(function(result):
    process(result)
).catch(function(error):
    handle_error(error)
```

Future giúp ghép nhiều bước bất đồng bộ thành chuỗi xử lý. Một future thường chỉ hoàn tất một lần với một kết quả hoặc lỗi; nhiều consumer có thể quan sát tùy hợp đồng API.

### 6.3. Completion queue

Với completion queue, runtime hoặc hệ điều hành đưa một record vào hàng đợi khi operation hoàn tất. Worker lấy record rồi tra operation state tương ứng.

Một completion record có thể chứa:

- Operation ID hoặc user context.
- Handle liên quan.
- Loại completion.
- Số byte hoặc kết quả.
- Mã lỗi/trạng thái.

Completion queue phù hợp khi có nhiều thao tác I/O đang hoạt động và muốn tập trung xử lý kết quả qua một hoặc nhiều worker.

### 6.4. Event hoặc notification

Một sự kiện có thể báo rằng trạng thái đã thay đổi. Handler cần đọc trạng thái hoặc lấy kết quả từ nơi lưu trữ tương ứng. Notification không nhất thiết mang toàn bộ payload kết quả.

Điều quan trọng là hiểu API báo **readiness** (có thể thử thao tác) hay **completion** (thao tác đã kết thúc). Hai mô hình này không thể hoán đổi tùy tiện.

## 7. Callback, future và completion queue khác nhau thế nào?

| Cơ chế | Cách nhận kết quả | Điểm mạnh | Điều cần quản lý |
| --- | --- | --- | --- |
| Callback | Runtime gọi handler | Trực tiếp, ít bước lấy kết quả | Callback context, thời gian chạy, reentrancy, lỗi trong handler |
| Future/promise | Consumer quan sát kết quả tương lai | Dễ ghép chuỗi và tổng hợp nhiều kết quả | Future lifetime, exception propagation, cancellation semantics |
| Completion queue | Worker lấy completion record | Xử lý tập trung nhiều operation | Ghép ID, queue draining, backpressure, record lifetime |
| Event/notification | Nhận tín hiệu trạng thái đổi rồi đọc trạng thái | Tách tín hiệu khỏi dữ liệu | Không bỏ lỡ trạng thái, đồng bộ và predicate |

Một runtime có thể kết hợp nhiều cơ chế. Ví dụ, hệ điều hành đưa completion record vào queue; runtime lấy record rồi hoàn tất future; future tiếp tục gọi callback hoặc continuation.

## 8. Completion có thể đến rất nhanh hoặc theo thứ tự khác lúc submit

Không nên giả định:

- Completion luôn đến sau khi hàm submit đã trả về.
- Các operation hoàn tất theo thứ tự submit.
- Callback luôn chạy trên cùng thread.
- Mỗi notification chỉ chứa một kết quả.
- Một operation chỉ có thể hoàn tất sau một khoảng chờ đáng kể.

Một thao tác có thể hoàn tất ngay vì dữ liệu đã nằm trong cache hoặc thao tác không cần chờ. Một operation submit sau có thể hoàn tất trước operation submit trước nếu tài nguyên và thời gian xử lý khác nhau.

### 8.1. Completion out of order

Ví dụ submit ba yêu cầu:

```text
Submit: A -> B -> C
Complete: B -> C -> A
```

Nếu chương trình cần kết quả theo thứ tự ban đầu, nó phải lưu kết quả theo ID/sequence rồi chỉ phát ra khi các phần trước đã sẵn sàng. Không được dựa vào thứ tự completion để suy ra thứ tự submit.

### 8.2. Inline completion và reentrancy

Một số API có thể gọi callback ngay trong lời gọi submit nếu thao tác hoàn tất tức thì. Nếu caller chưa hoàn tất khởi tạo trạng thái hoặc đang giữ lock, callback có thể chạy lại vào cùng thành phần và gây reentrancy hoặc deadlock.

Đọc hợp đồng API để biết callback có thể chạy inline hay luôn được dispatch sau. Nếu cần, thiết kế handler an toàn với reentrancy hoặc chuyển callback sang executor/queue phù hợp.

## 9. Xử lý kết quả và lỗi

Một completion cần phân biệt ít nhất:

- Thành công và có dữ liệu/kết quả.
- Thành công nhưng chỉ xử lý một phần.
- Lỗi thao tác.
- Hủy đã được xác nhận.
- Timeout theo hợp đồng API.
- Trạng thái trung gian hoặc cần tiếp tục thao tác.

Với I/O, thành công không nhất thiết đồng nghĩa đã xử lý toàn bộ yêu cầu. Một lần đọc có thể trả ít byte hơn độ dài mong muốn; caller cần tiếp tục đọc nếu giao thức yêu cầu đủ dữ liệu.

### 9.1. Lỗi submit và lỗi completion

Hai nhóm lỗi:

| Thời điểm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Submit/register | Handle không hợp lệ, thiếu tài nguyên, tham số sai | Xử lý ngay; có thể không có completion |
| Completion | Mất kết nối, lỗi thiết bị, đọc/ghi thất bại | Tra operation state, giải phóng tài nguyên và quyết định retry/fail |

Không được giả định submit trả về “accepted” đồng nghĩa thao tác chắc chắn thành công.

### 9.2. Partial completion

Một thao tác có thể hoàn tất một phần, chẳng hạn đọc được 512 byte trong khi caller cần 2 KiB. Cần kiểm tra số byte thực tế, trạng thái còn lại và quy tắc tiếp tục. Với write, một phần dữ liệu có thể đã được gửi trước khi lỗi xảy ra; retry toàn bộ mà không có idempotency có thể tạo dữ liệu trùng.

### 9.3. Error propagation qua chuỗi bất đồng bộ

Nếu operation A tạo B rồi B tạo C, lỗi của C phải được truyền về đúng chuỗi hoặc được xử lý tại một ranh giới rõ ràng. Nếu callback nuốt lỗi hoặc future bị bỏ quên, hệ thống có thể mất thông tin thất bại.

Mỗi chuỗi cần xác định:

- Thành phần sở hữu lỗi.
- Lỗi nào được retry và số lần tối đa.
- Timeout/deadline áp dụng cho từng operation hay toàn request.
- Cách cleanup khi một bước thất bại.
- Cách ghi log/trace để truy ra operation gốc.

## 10. Giữ buffer và dữ liệu đủ lâu

Một lỗi nghiêm trọng trong bất đồng bộ là giải phóng hoặc tái sử dụng buffer trước khi thao tác hoàn tất.

Ví dụ:

```text
function start_read():
    buffer = allocate_buffer()
    submit_async_read(handle, buffer)
    free(buffer)  // nguy hiểm nếu I/O chưa hoàn tất
```

Hệ điều hành hoặc thiết bị có thể vẫn đang ghi vào buffer sau khi hàm submit trả về. Nếu buffer đã được giải phóng hoặc dùng cho operation khác, dữ liệu có thể bị hỏng hoặc ghi đè bộ nhớ không còn thuộc về request.

Nguyên tắc:

- Buffer phải còn hợp lệ tới khi completion hoặc cancellation được xác nhận theo hợp đồng API.
- Handle và operation context không được đóng/hủy quá sớm.
- Callback không được tham chiếu object đã hết vòng đời.
- Nếu nhiều operation dùng chung buffer, cần quản lý ownership và đồng bộ.
- Sau completion, chỉ tái sử dụng buffer khi không còn operation hoặc consumer nào giữ nó.

Đây là vấn đề **lifetime/ownership**, không chỉ là vấn đề nhận callback.

## 11. Cancellation và completion có thể chạy đua

Yêu cầu hủy một operation không nhất thiết làm operation dừng ngay. Trong lúc cancellation đang được xử lý, thao tác có thể hoàn tất bình thường.

Các tình huống:

1. Cancel được chấp nhận và completion báo đã hủy.
2. Operation hoàn tất trước khi cancel có hiệu lực; completion thành công vẫn đến.
3. Cancel request bị từ chối vì thao tác đã hoàn tất hoặc không hỗ trợ hủy.
4. Caller ngừng chờ nhưng operation nền vẫn tiếp tục.

Do đó, **cancellation requested không đồng nghĩa cancelled**. Chỉ khi API xác nhận trạng thái cuối mới có thể quyết định giải phóng buffer/handle theo hợp đồng.

### 11.1. Tránh xử lý completion hai lần

Nếu cancellation handler và completion handler đều có thể chạy, chúng cần phối hợp để chỉ một bên chuyển operation sang trạng thái terminal và thực hiện cleanup.

Có thể dùng state machine có chuyển trạng thái nguyên tử, một owner duy nhất hoặc một completion gate. Không nên để cả cancel path và normal completion path cùng release buffer, permit hoặc handle.

## 12. Timeout khác cancellation

**Timeout** thường giới hạn thời gian caller chờ kết quả. **Cancellation** là yêu cầu dừng thao tác nền. Hai việc có thể liên quan nhưng không đồng nghĩa.

Ví dụ:

- Request HTTP hết deadline và trả timeout cho client.
- DNS lookup hoặc thao tác mạng vẫn đang chạy nếu API không hủy nó.
- Completion có thể đến sau khi request phía trên đã kết thúc.

Khi timeout:

- Đánh dấu request nghiệp vụ đã hết hạn.
- Yêu cầu hủy operation nếu API hỗ trợ và chính sách cho phép.
- Giữ operation context/buffer tới khi biết chắc không còn bên sử dụng.
- Bỏ qua hoặc ghi nhận completion muộn theo correlation ID.
- Không gửi kết quả muộn cho client nếu hợp đồng request đã kết thúc.

## 13. Backpressure: không đăng ký công việc vô hạn

Bất đồng bộ giúp caller không phải block, nhưng điều đó không có nghĩa có thể submit số lượng operation không giới hạn.

Nếu producer tạo operation nhanh hơn tốc độ completion:

- Pending operation tăng liên tục.
- Buffer và operation context chiếm nhiều RAM.
- Completion queue có thể tăng độ sâu.
- Downstream bị quá tải.
- Độ trễ và timeout tăng dây chuyền.

**Backpressure** là cơ chế điều tiết producer khi hệ thống phía sau không theo kịp:

- Giới hạn số operation đang pending.
- Dùng bounded queue.
- Dừng nhận hoặc giảm tốc độ submit.
- Trả BUSY/overloaded hoặc yêu cầu retry sau.
- Dùng semaphore để giới hạn concurrency.
- Batch hoặc coalesce các operation có thể gộp.
- Ưu tiên deadline và loại bỏ công việc đã hết hạn.

Semaphore giới hạn số operation đang giữ permit; bounded queue giới hạn số công việc chờ. Hai giới hạn thường cần phối hợp.

## 14. Event loop, executor và completion dispatch

Completion cần một nơi thực thi handler/continuation:

- **Event loop:** nhận event rồi gọi handler trên một thread hoặc nhóm thread điều phối.
- **Executor/worker pool:** đưa callback hoặc continuation vào hàng đợi để worker chạy.
- **Completion port/queue:** nhận record từ hệ điều hành, sau đó worker xử lý.
- **Dedicated thread:** một thread chuyên nhận completion và phân phối công việc.

### 14.1. Callback chạy trên đâu rất quan trọng

Nếu callback chạy trên event loop thread:

- Không nên thực hiện xử lý CPU lâu.
- Tránh gọi API blocking.
- Chuyển việc nặng sang worker pool nếu phù hợp.
- Giữ handler ngắn để event loop tiếp tục nhận completion khác.

Nếu callback chạy trên worker pool:

- Cần bảo vệ trạng thái dùng chung.
- Có thể xảy ra callback chạy đồng thời.
- Cần tránh chiếm hết worker bằng các callback đang block chờ nhau.
- Cần giới hạn queue và backpressure.

Không nên suy đoán callback thread từ tên API. Hợp đồng runtime phải nói rõ hoặc cần kiểm tra hành vi được hỗ trợ.

## 15. Đăng ký nhiều operation và ghép kết quả

Một request nghiệp vụ có thể cần nhiều thao tác độc lập, ví dụ đọc cấu hình, tra cứu hồ sơ và kiểm tra tồn kho. Chương trình có thể submit nhiều operation rồi tiếp tục khi tất cả hoàn tất hoặc khi một điều kiện đủ được đáp ứng.

### 15.1. Chờ tất cả

Mô hình tương đương all-of:

```text
f1 = submit(read_profile)
f2 = submit(check_inventory)
f3 = submit(load_policy)

when_all(f1, f2, f3).then(function(results):
    build_response(results)
)
```

Kết quả chỉ được tổng hợp khi mọi operation hoàn tất theo hợp đồng. Nếu một operation lỗi, chính sách cần quyết định hủy các operation còn lại hay vẫn chờ kết quả.

### 15.2. Chờ operation đầu tiên phù hợp

Mô hình tương đương race/any-of có thể tiếp tục khi operation đầu tiên hoàn tất. Ví dụ lấy dữ liệu từ nhiều replica và dùng kết quả hợp lệ đầu tiên.

Nhưng những operation còn lại có thể vẫn chạy. Cần yêu cầu hủy, bỏ qua completion muộn và giữ tài nguyên tới khi từng operation thực sự kết thúc.

### 15.3. Không giả định completion theo thứ tự submit

Mỗi kết quả phải được ghép bằng operation ID hoặc vị trí đã lưu. Nếu kết quả cần thứ tự nghiệp vụ, ứng dụng phải tự sắp xếp hoặc giữ sequence number.

## 16. Ví dụ xuyên suốt: dịch vụ tải hồ sơ khách hàng

Một API cần trả hồ sơ gồm thông tin tài khoản, lịch sử đơn hàng và trạng thái giao hàng. Ba nguồn dữ liệu có thể được truy vấn độc lập.

### 16.1. Submit

API tạo correlation ID cho request, sau đó đăng ký ba operation:

```text
profile_op = submit_async(load_profile, customer_id)
orders_op = submit_async(load_orders, customer_id)
delivery_op = submit_async(load_delivery_status, customer_id)
```

Mỗi operation có operation ID riêng nhưng cùng correlation ID.

### 16.2. Nhận completion

Khi một operation hoàn tất, runtime đưa callback/future completion về executor. Handler xác định operation, kiểm tra lỗi và lưu kết quả vào request context tương ứng.

### 16.3. Tổng hợp

Khi cả ba kết quả đã có, API kiểm tra tính hợp lệ, dựng response và hoàn tất request. Nếu một nguồn lỗi, API áp dụng chính sách: trả lỗi, dùng dữ liệu dự phòng hoặc trả response một phần nếu hợp đồng cho phép.

### 16.4. Deadline và completion muộn

Nếu request hết deadline trước khi cả ba operation hoàn tất:

- API đánh dấu request hết hạn.
- Yêu cầu hủy operation còn chạy nếu có thể.
- Không gửi response muộn.
- Vẫn giữ context và buffer cần thiết cho đến khi mọi operation đạt trạng thái cuối.
- Ghi nhận completion muộn theo correlation ID để quan sát tài nguyên bị giữ lâu.

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Client/API
    participant R as Runtime
    participant P as Profile service
    participant O as Order service
    participant D as Delivery service
    C->>R: Đăng ký 3 operation
    R->>P: Submit load profile
    R->>O: Submit load orders
    R->>D: Submit load delivery
    P-->>R: Completion profile
    O-->>R: Completion orders
    D-->>R: Completion delivery
    R->>R: Ghép theo operation ID
    R-->>C: Trả response khi đủ điều kiện
```

## 17. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Submit rate | Số operation được đăng ký mỗi giây |
| Pending operation count | Số operation đã submit nhưng chưa terminal |
| Completion rate | Số operation hoàn tất mỗi giây |
| Submit-to-completion latency | Thời gian từ submit tới completion |
| Queueing delay | Thời gian chờ trước khi operation thực sự được xử lý |
| Completion dispatch delay | Thời gian từ completion được ghi nhận tới khi handler chạy |
| Completion status distribution | Tỷ lệ thành công, lỗi, partial, timeout và cancelled |
| Cancellation success/late completion | Kết quả hủy và số completion đến sau cancel request |
| Buffer/context bytes in flight | Bộ nhớ đang giữ cho operation chưa kết thúc |
| Completion queue depth | Số completion record đang chờ xử lý |
| Callback duration | Thời gian handler chiếm executor/event loop |
| Orphan/duplicate completion | Completion không ghép được hoặc bị xử lý lặp |

### 17.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pending operation tăng liên tục | Submit nhanh hơn completion hoặc thiếu backpressure | So sánh submit/completion rate, queue depth và downstream latency |
| Completion đã đến nhưng xử lý chậm | Executor bận hoặc callback queue dài | Đo dispatch delay, worker utilization và callback duration |
| Kết quả gắn nhầm request | Operation ID/correlation mapping sai hoặc slot bị tái sử dụng | Kiểm tra ID, generation và lifecycle |
| Buffer bị hỏng sau I/O | Buffer bị giải phóng/tái sử dụng trước completion | Kiểm tra ownership và thời điểm cleanup |
| Request timeout nhưng tài nguyên vẫn tăng | Operation nền chưa hủy hoặc completion muộn | Đo pending sau timeout và cancellation result |
| Callback chạy lồng nhau gây lỗi | Inline completion/reentrancy | Kiểm tra callback dispatch contract và lock đang giữ |
| Lỗi submit không có callback xử lý | Nhầm submit failure với completion error | Xử lý kết quả đăng ký ngay tại caller |
| Một operation xử lý hai lần | Cancel path và completion path cùng cleanup | Dùng state transition/gate để terminal handling đúng một lần |
| Event loop phản hồi chậm | Callback thực hiện việc nặng hoặc blocking | Đo handler duration và chuyển việc nặng sang executor |

### 17.2. Quy trình điều tra

1. Ghi operation ID và correlation ID tại thời điểm submit.
2. Ghi nhận kết quả submit riêng với kết quả completion.
3. Theo dõi timestamp cho submit, bắt đầu xử lý, completion và handler dispatch.
4. Kiểm tra completion có đúng operation, đúng request và đúng generation không.
5. Kiểm tra buffer/handle còn sống tới khi operation terminal.
6. Đếm pending, completion queue depth và callback duration.
7. Kiểm tra timeout/cancellation và completion muộn.
8. Thử tải cao, completion out of order, lỗi submit, partial I/O và shutdown.

## 18. Nguyên tắc thiết kế an toàn

- **Tách submit khỏi completion:** không coi tiếp nhận là hoàn tất.
- **Xử lý lỗi submit ngay:** không chờ callback nếu API không phát completion cho submit thất bại.
- **Ghép bằng định danh:** không dựa vào thứ tự completion.
- **Giữ lifetime:** buffer, handle và context phải sống tới khi operation không còn sử dụng chúng.
- **Xử lý terminal đúng một lần:** success, failure và cancellation không được cleanup trùng.
- **Phân biệt timeout với cancellation:** caller hết thời gian chờ không có nghĩa thao tác nền đã dừng.
- **Biết callback chạy ở đâu:** tránh block event loop hoặc làm cạn worker pool.
- **Có backpressure:** giới hạn pending operation, queue và buffer in-flight.
- **Theo dõi completion muộn:** không gửi kết quả cho request đã kết thúc nhưng vẫn cleanup đúng.
- **Thiết kế shutdown:** ngừng submit mới, xử lý hoặc hủy operation đang chạy, drain completion và giải phóng tài nguyên.

## 19. Những nhầm lẫn thường gặp

**“Submit thành công nghĩa là công việc đã hoàn tất.”** Không đúng. Submit thường chỉ xác nhận yêu cầu đã được tiếp nhận.

**“Bất đồng bộ luôn chạy trên thread khác.”** Không đúng. Event loop đơn luồng có thể quản lý nhiều operation bất đồng bộ; callback có thể được dispatch trên cùng thread.

**“Completion đến theo thứ tự submit.”** Không đúng. Operation hoàn tất theo thời gian và trạng thái tài nguyên riêng; cần ghép bằng ID.

**“Cancel trả về là thao tác đã dừng.”** Không nhất thiết. Cancel có thể chỉ là yêu cầu; operation có thể hoàn tất trong lúc hủy.

**“Caller timeout thì có thể giải phóng buffer.”** Không đúng nếu I/O hoặc thiết bị vẫn dùng buffer. Phải đợi trạng thái cuối theo hợp đồng.

**“Callback luôn chạy sau khi submit trả về.”** Không phải API nào cũng bảo đảm điều đó; inline completion có thể gây reentrancy.

**“Future làm lỗi tự biến mất.”** Không đúng. Lỗi cần được quan sát hoặc truyền tiếp; bỏ quên future có thể làm lỗi không được xử lý.

**“Có thể submit không giới hạn vì không block.”** Không đúng. Pending operation và buffer in-flight vẫn tiêu thụ tài nguyên; cần backpressure.

## 20. Tự kiểm tra

**Câu 1.** Submit một thao tác I/O thành công có chứng minh dữ liệu đã đọc xong không?

**Trả lời:** Không. Nó thường chỉ cho biết thao tác đã được tiếp nhận. Kết quả đọc và số byte thực tế chỉ có khi completion được nhận.

**Câu 2.** Vì sao cần operation ID khi có nhiều thao tác cùng chờ?

**Trả lời:** Để ghép completion với đúng buffer, trạng thái, handler và request ban đầu, nhất là khi completion đến không theo thứ tự submit.

**Câu 3.** Một callback có thể chạy ngay trong lời gọi submit không?

**Trả lời:** Tùy hợp đồng API. Nếu có inline completion, caller phải chuẩn bị trạng thái trước submit và tránh giữ lock gây reentrancy/deadlock.

**Câu 4.** Caller timeout khi I/O vẫn đang chạy. Có thể giải phóng buffer ngay không?

**Trả lời:** Không. Buffer phải còn hợp lệ cho tới khi operation hoàn tất hoặc cancellation được xác nhận và không còn bên nào sử dụng.

**Câu 5.** Future và completion queue khác nhau thế nào?

**Trả lời:** Future là đối tượng đại diện cho kết quả tương lai; completion queue là nơi nhận các record hoàn tất. Runtime có thể dùng completion queue để hoàn tất future.

**Câu 6.** Vì sao cần backpressure dù thao tác bất đồng bộ không block caller?

**Trả lời:** Pending operation, buffer, context và queue vẫn tiêu thụ bộ nhớ/tài nguyên. Submit nhanh hơn completion có thể làm hệ thống quá tải.

**Câu 7.** Một operation nhận cancel request rồi completion thành công đến sau. Chương trình nên làm gì?

**Trả lời:** Tuân theo state machine và hợp đồng API: chỉ một đường chuyển operation sang terminal và cleanup; ghi nhận completion muộn, không xử lý kết quả như request còn hoạt động nếu request đã hết hạn.

**Ghi nhớ:** **Đăng ký** tạo ra một operation đang chờ; **completion** mới cho biết kết quả thực tế. Callback, future/promise, event và completion queue là những cách chuyển kết quả về chương trình. Hãy ghép completion bằng operation ID, phân biệt lỗi submit với lỗi thực thi, giữ buffer và context đủ lâu, xử lý cancellation/timeout như những trạng thái riêng và đặt backpressure để số operation đang chờ không tăng vô hạn. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
