# Dọn dẹp khi có lỗi và bảo toàn trạng thái hợp lệ

Khi một thao tác thất bại, chương trình không chỉ cần báo lỗi. Nó còn phải đưa tài nguyên và trạng thái về một tình huống mà các phần còn lại của hệ thống có thể hiểu và tiếp tục xử lý an toàn. Một tệp đã mở cần được đóng; một khóa đã lấy cần được nhả; một giao dịch chưa commit cần được rollback; một worker đã khởi tạo dở cần được dừng; một file tạm cần được xử lý; và một phần trạng thái đã thay đổi cần được khôi phục hoặc đánh dấu rõ là chưa hoàn tất.

**Cleanup (dọn dẹp)** giải phóng hoặc kết thúc những tài nguyên đã được tạo trong quá trình thực hiện. **Recovery (phục hồi)** đưa chương trình hoặc hệ thống trở lại trạng thái hợp lệ sau lỗi. Hai việc thường đi cùng nhau nhưng không giống nhau: đóng một handle là cleanup; khôi phục dữ liệu về phiên bản nhất quán là recovery.

Bài học thuộc chương **Lỗi và phục hồi** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ dùng pseudocode và mô hình phổ biến; cơ chế exception, cleanup scope, transaction, cancellation và resource ownership cụ thể phụ thuộc ngôn ngữ, runtime, hệ điều hành và dịch vụ được sử dụng.

## 1. Vì sao cần cleanup khi có lỗi?

Một tác vụ thường sử dụng nhiều tài nguyên:

- Bộ nhớ và buffer.
- File handle, socket và kết nối.
- Mutex, semaphore và các tài nguyên đồng bộ.
- Transaction, cursor hoặc session với database.
- Worker, thread, process và task.
- File tạm, lock file hoặc tài nguyên trên thiết bị.
- Reservation, lease hoặc tài nguyên do dịch vụ ngoài cấp.

Nếu một nhánh lỗi thoát khỏi hàm mà không dọn dẹp, hệ thống có thể gặp:

- Rò rỉ bộ nhớ, handle, thread hoặc kết nối.
- Khóa không được nhả, khiến worker khác bị block.
- Transaction còn mở hoặc giữ lock lâu.
- Dữ liệu mới chỉ được ghi một phần nhưng lại bị xem là hoàn chỉnh.
- Worker tiếp tục truy cập object đã bị giải phóng.
- File tạm hoặc trạng thái trung gian bị nhầm là kết quả chính thức.
- Tác vụ retry tạo thêm side effect vì lần chạy trước chưa được kết thúc rõ ràng.

Cleanup không chỉ là việc “đóng các thứ đã mở”. Nó phải bảo toàn những invariant mà chương trình yêu cầu.

## 2. Trạng thái hợp lệ và invariant

**Invariant (bất biến)** là điều kiện phải luôn đúng tại những điểm mà hệ thống công bố trạng thái hoặc cho phép thành phần khác quan sát.

Ví dụ:

- Một handle chỉ có một owner chịu trách nhiệm đóng.
- Một giao dịch chỉ được commit khi tất cả bước xác thực đã thành công.
- Một đơn hàng không thể vừa ở trạng thái PAID vừa ở trạng thái CANCELLED.
- Một worker không được dùng buffer sau khi buffer đã được giải phóng.
- Một file cấu hình chính thức luôn là bản đầy đủ, không phải file đang ghi dở.
- Một tài nguyên được đánh dấu AVAILABLE chỉ khi không còn worker nào sở hữu nó.

Khi lỗi xảy ra, câu hỏi quan trọng là: **trạng thái nào đang được bảo đảm, trạng thái nào có thể đã thay đổi, và hệ thống có thể công bố điều gì là hợp lệ?**

### 2.1. Cleanup không tự động khôi phục mọi trạng thái

Đóng socket giải phóng một tài nguyên, nhưng không hoàn tác một thông điệp đã gửi qua socket. Đóng file giải phóng handle, nhưng không xóa các byte đã ghi. Nhả mutex cho phép worker khác tiếp tục, nhưng không tự sửa dữ liệu đã bị cập nhật sai.

Vì vậy cần phân biệt:

| Công việc | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Cleanup** | Kết thúc ownership và giải phóng tài nguyên | Close file, release lock, stop worker |
| **Rollback** | Hủy thay đổi chưa commit trong một phạm vi có thể hoàn tác | Rollback database transaction |
| **Compensation** | Tạo hành động đối ứng cho side effect đã xảy ra | Hoàn tiền sau khi đặt dịch vụ thất bại |
| **Recovery** | Đưa hệ thống về trạng thái hợp lệ hoặc có thể tiếp tục | Phục hồi từ journal hoặc snapshot |
| **Reporting** | Ghi nhận lỗi và trạng thái kết quả | Log lỗi chính và lỗi cleanup |

Một quy trình tốt có thể cần cả năm việc.

## 3. Vòng đời tài nguyên

Tài nguyên thường có vòng đời:

1. Chưa được tạo hoặc chưa được cấp.
2. Được yêu cầu hoặc cấp phát.
3. Được khởi tạo và trở thành hợp lệ.
4. Được sử dụng.
5. Được đóng, nhả hoặc trả lại.
6. Không còn được tham chiếu và có thể thu hồi.

~~~mermaid
stateDiagram-v2
    [*] --> Unacquired
    Unacquired --> Acquiring
    Acquiring --> Active: acquire thành công
    Acquiring --> Failed: acquire thất bại
    Active --> Releasing: bắt đầu cleanup
    Releasing --> Released: release thành công
    Releasing --> CleanupFailed: release thất bại
    CleanupFailed --> Releasing: retry / recovery nếu phù hợp
    Released --> [*]
    Failed --> [*]
~~~

Trạng thái thực tế có thể phức tạp hơn. Một thao tác acquire có thể thất bại sau khi đã tạo ra một phần tài nguyên; một thao tác release có thể hoàn tất một phần rồi báo lỗi. Vì vậy, chương trình cần biết resource đang ở trạng thái nào trước khi quyết định cleanup.

### 3.1. Ownership phải rõ ràng

**Ownership (quyền sở hữu)** trả lời ai chịu trách nhiệm kết thúc lifetime của tài nguyên.

Ví dụ:

- Hàm mở file và trả handle cho caller có thể chuyển ownership cho caller.
- Worker pool sở hữu các worker mà nó tạo ra và chịu trách nhiệm stop/join chúng.
- Một request scope sở hữu buffer tạm chỉ dùng trong request.
- Một session sở hữu connection cho tới khi session đóng.

Nếu không rõ owner, hai lỗi đối nghịch thường xuất hiện:

- **Leak:** không thành phần nào nhận trách nhiệm cleanup.
- **Double release:** nhiều thành phần cùng nghĩ mình là owner và cùng đóng/giải phóng tài nguyên.

### 3.2. Borrowed resource và owned resource

- **Owned resource:** thành phần hiện tại có trách nhiệm giải phóng hoặc chuyển ownership rõ ràng.
- **Borrowed resource:** thành phần chỉ mượn để sử dụng; không được tự ý giải phóng.

Một hàm nhận borrowed handle không nên đóng handle đó trừ khi hợp đồng API nói rõ quyền sở hữu được chuyển giao. Quy tắc này cần áp dụng cho cả memory buffer, file handle, lock, connection và object.

## 4. Cleanup theo scope

Cleanup nên gắn với phạm vi lifetime của tài nguyên:

| Scope | Ví dụ | Thời điểm cleanup |
| --- | --- | --- |
| **Expression / operation** | Buffer tạm cho một phép biến đổi | Ngay sau thao tác |
| **Block / function** | File handle hoặc lock cục bộ | Khi rời block hoặc kết thúc hàm |
| **Request / task** | Context, transaction và cancellation registration | Khi request hoàn tất hoặc bị hủy |
| **Session / connection** | Socket, subscription và session state | Khi session đóng |
| **Worker / component** | Queue, worker thread, timer | Khi component dừng |
| **Process / service** | Listener, global pool, runtime subsystem | Khi service shutdown |
| **System / external lease** | Reservation hoặc tài nguyên thuê từ dịch vụ | Khi release hoặc lease hết hạn |

Tài nguyên có scope ngắn nên được cleanup ở scope ngắn nhất có thể. Giữ một file hoặc lock lâu hơn nhu cầu làm tăng khả năng rò rỉ, contention và lỗi khi shutdown.

## 5. Thứ tự cleanup: thường giải phóng theo thứ tự ngược

Nếu tài nguyên B phụ thuộc vào A, chương trình thường phải tạo A trước rồi mới tạo B. Khi cleanup, cần kết thúc B trước A.

Ví dụ:

1. Tạo connection.
2. Tạo transaction trên connection.
3. Tạo cursor trong transaction.
4. Đọc dữ liệu qua cursor.

Thứ tự cleanup hợp lý:

1. Đóng cursor.
2. Commit hoặc rollback transaction theo kết quả.
3. Đóng connection nếu owner hiện tại chịu trách nhiệm.

~~~mermaid
flowchart TD
    A["Acquire connection"] --> B["Begin transaction"]
    B --> C["Open cursor"]
    C --> D["Perform operation"]
    D --> E["Close cursor"]
    E --> F["Commit hoặc rollback"]
    F --> G["Close connection"]
~~~

Đây là nguyên tắc **last acquired, first released** (tài nguyên được lấy sau thường được giải phóng trước). Nó phù hợp khi dependency tạo thành một chuỗi hoặc stack. Với dependency graph phức tạp, phải xác định thứ tự topological phù hợp thay vì áp dụng máy móc.

### 5.1. Vì sao phải giữ dependency tới cuối?

Không thể rollback transaction nếu connection đã đóng theo cách khiến transaction kết thúc ngoài ý muốn. Không thể dừng worker trước khi gửi tín hiệu dừng nếu worker đang chờ queue. Không thể giải phóng buffer trước khi I/O bất đồng bộ hoàn tất.

Cleanup phải theo dependency:

- Dừng việc tạo thêm công việc.
- Chờ hoặc hủy công việc đang dùng tài nguyên.
- Giải phóng tài nguyên phụ thuộc.
- Cuối cùng giải phóng tài nguyên nền tảng mà các thành phần khác cần.

## 6. Cleanup khi khởi tạo thất bại giữa chừng

Một component có thể cần nhiều bước khởi tạo:

~~~text
initialize():
    allocate buffer
    open file
    create worker
    register event subscription
    load configuration
    mark component ready
~~~

Nếu đăng ký event subscription thất bại, buffer, file và worker đã được tạo. Chương trình phải dọn những tài nguyên đã acquire thành công; không được giả định toàn bộ initialization hoặc không có gì được tạo.

### 6.1. Theo dõi tiến độ khởi tạo

Một cách tổng quát là lưu trạng thái hoặc owner cho từng tài nguyên:

~~~text
state = {
    buffer: NOT_ACQUIRED,
    file: NOT_OPEN,
    worker: NOT_STARTED,
    subscription: NOT_REGISTERED
}

try:
    buffer = allocate_buffer()
    state.buffer = ACQUIRED

    file = open_file()
    state.file = OPEN

    worker = start_worker()
    state.worker = RUNNING

    subscription = subscribe()
    state.subscription = REGISTERED

    state.component = READY
catch error:
    cleanup_acquired_resources(state)
    report_initialization_failure(error)
~~~

Đây là pseudocode minh họa. Một runtime có thể biểu diễn ownership bằng object, scope guard, cleanup stack hoặc trạng thái nội bộ thay vì các cờ thủ công.

### 6.2. Chỉ đánh dấu READY sau cùng

Component chỉ nên công bố trạng thái READY sau khi mọi điều kiện bắt buộc đã thành công. Nếu một worker khác có thể nhìn thấy component trong lúc khởi tạo dở, nó có thể gọi vào một trạng thái chưa hợp lệ.

Có thể dùng trạng thái rõ ràng:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> INITIALIZING
    INITIALIZING --> READY: mọi bước bắt buộc thành công
    INITIALIZING --> CLEANING_UP: một bước thất bại
    CLEANING_UP --> FAILED: cleanup hoàn tất
    CLEANING_UP --> DEGRADED: còn tài nguyên cần xử lý
    READY --> STOPPING
    STOPPING --> CLOSED
    FAILED --> [*]
    DEGRADED --> [*]
    CLOSED --> [*]
~~~

FAILED và DEGRADED có ý nghĩa khác nhau: một component có thể thất bại khi khởi tạo nhưng cleanup đầy đủ; hoặc vẫn còn một số tài nguyên chưa thể giải phóng và cần theo dõi/retry.

## 7. Cleanup tự động theo scope

Nhiều runtime và ngôn ngữ cung cấp cơ chế tự động gọi cleanup khi rời khỏi phạm vi thực thi:

- Destructor hoặc deterministic disposal.
- finally block.
- defer hoặc scope guard.
- Resource context hoặc structured resource management.
- Cleanup stack do runtime quản lý.

Tên và semantics khác nhau, nhưng mục tiêu chung là gắn hành động release với lifetime của một scope để tránh quên cleanup trên nhánh lỗi.

### 7.1. Nguyên tắc của finally

Một finally-style construct được dùng để chạy cleanup khi luồng điều khiển rời khỏi một vùng xử lý, dù thành công hay lỗi, theo semantics của runtime.

~~~text
resource = acquire()

try:
    perform_operation(resource)
finally:
    release(resource)
~~~

Nếu acquire thất bại trước khi có resource hợp lệ, cleanup không nên gọi release trên một handle chưa tồn tại. Cần đặt phạm vi try/finally sau bước acquire thành công hoặc kiểm tra trạng thái resource.

### 7.2. RAII và deterministic disposal

**RAII (Resource Acquisition Is Initialization)** là mô hình gắn quyền sở hữu tài nguyên với lifetime của một object. Khi object sở hữu rời lifetime theo semantics của runtime, cleanup được thực hiện.

Mô hình này giúp:

- Thể hiện ownership trong cấu trúc chương trình.
- Giảm các nhánh cleanup thủ công.
- Cleanup theo thứ tự lồng scope.
- Hạn chế leak khi exception hoặc return sớm.

RAII là tên một mô hình phổ biến trong một số hệ sinh thái; ý tưởng tương đương tồn tại dưới dạng using, context manager, disposable scope hoặc scope guard ở các nền tảng khác.

### 7.3. defer và cleanup stack

Một cơ chế defer ghi nhận hành động sẽ chạy khi rời scope:

~~~text
file = open_file(path)
defer close_file(file)

lock = acquire_lock(state)
defer release_lock(lock)

perform_work(file, state)
~~~

Nếu các hành động được đăng ký theo thứ tự trên và runtime thực thi theo thứ tự ngược, lock được nhả trước rồi file được đóng. Đây là thứ tự thường mong muốn nếu thao tác trong vùng khóa còn cần file.

Tuy nhiên, không phải mọi defer hoặc cleanup registry đều có cùng quy tắc. Cần biết thời điểm thực thi, thứ tự, cách xử lý exception trong cleanup và việc cleanup có chạy khi process bị kill hay không.

## 8. Cleanup khi return, exception và nhiều nhánh lỗi

Một hàm có thể rời khỏi scope qua nhiều đường:

- Hoàn tất bình thường.
- Return sớm.
- Exception hoặc lỗi được propagate.
- Cancellation.
- Timeout.
- Break/continue hoặc chuyển điều khiển tương đương.

Nếu cleanup chỉ nằm ở cuối hàm, các đường thoát sớm có thể bỏ qua nó. Cơ chế scope cleanup giúp tập trung trách nhiệm release.

~~~mermaid
flowchart TD
    A["Acquire resource"] --> B["Perform operation"]
    B --> C{"Kết quả"}
    C -- "Thành công" --> D["Tạo kết quả"]
    C -- "Return sớm" --> E["Rời scope"]
    C -- "Exception / error" --> E
    C -- "Cancellation / timeout" --> E
    D --> E
    E --> F["Cleanup đã đăng ký"]
    F --> G["Trả kết quả hoặc propagate lỗi"]
~~~

Điều quan trọng là cleanup được thực hiện trên mọi đường thoát mà runtime và loại lỗi có thể xử lý. Một process bị kill cưỡng bức, mất điện hoặc kernel crash có thể không chạy được cleanup code.

## 9. Cleanup không được làm mất lỗi ban đầu

Một thao tác chính thất bại, sau đó cleanup cũng thất bại. Chương trình cần giữ được cả hai thông tin.

Ví dụ:

1. Ghi dữ liệu thất bại vì thiết bị lưu trữ hết dung lượng.
2. Khi cleanup, đóng hoặc flush handle cũng báo lỗi.
3. Nếu lỗi cleanup ghi đè lỗi ghi ban đầu, người vận hành có thể mất nguyên nhân chính.

Một chính sách thường hữu ích:

- Giữ **primary error** (lỗi khiến thao tác thất bại).
- Ghi nhận các **cleanup errors** riêng.
- Tiếp tục cleanup những tài nguyên độc lập nếu an toàn.
- Tổng hợp lỗi hoặc đính kèm lỗi cleanup như thông tin phụ.
- Chỉ trả thành công khi mọi điều kiện cần thiết đã được đáp ứng.

~~~text
primary_error = operation()

for cleanup_action in cleanup_actions:
    try:
        cleanup_action()
    catch cleanup_error:
        record_secondary_error(cleanup_error)

if primary_error exists:
    report(primary_error, secondary_errors)
else if secondary_errors not empty:
    report_cleanup_failure(secondary_errors)
else:
    report_success()
~~~

Pseudocode thể hiện ý tưởng. Có cleanup action phụ thuộc vào action trước; nếu action trước thất bại, chương trình có thể phải dừng chuỗi cleanup liên quan hoặc chuyển sang recovery khác.

### 9.1. Không dừng toàn bộ cleanup sau lỗi đầu tiên

Nếu đóng một resource thất bại, không có nghĩa mọi resource độc lập còn lại đều phải bị bỏ mặc. Ví dụ, nếu flush file lỗi, vẫn có thể cần đóng socket, release lock và dừng worker.

Ngược lại, nếu cleanup bước sau phụ thuộc vào bước trước, không nên tiếp tục một cách mù quáng. Cần phân loại:

- Cleanup độc lập: có thể tiếp tục.
- Cleanup phụ thuộc: chỉ chạy khi điều kiện tiên quyết đạt.
- Cleanup nguy hiểm khi trạng thái không rõ: ghi nhận và chuyển sang recovery.

### 9.2. Cleanup không nên phát sinh exception không kiểm soát

Cleanup thường chạy khi chương trình đã ở đường lỗi. Nếu cleanup phát sinh lỗi mới và làm luồng unwind dừng giữa chừng, tài nguyên khác có thể không được release. Một số runtime/construct có quy tắc riêng cho exception trong destructor hoặc finally.

Thiết kế cleanup nên có hợp đồng rõ: lỗi được trả về, ghi nhận hay propagate; không để một lỗi cleanup vô tình che khuất lỗi chính hoặc bỏ qua các bước release còn lại.

## 10. Idempotent cleanup

**Idempotent cleanup** là cleanup có thể được gọi lặp lại mà không tạo hỏng hóc thêm hoặc giải phóng nhầm tài nguyên khác.

Ví dụ, một component có thể nhận hai yêu cầu shutdown gần như đồng thời. Nếu cả hai cùng gọi close trên cùng handle, kết quả phụ thuộc API; có thể xảy ra double-close hoặc handle đã được tái sử dụng.

Một thiết kế idempotent có thể:

1. Chuyển trạng thái từ ACTIVE sang STOPPING bằng thao tác đồng bộ.
2. Chỉ một caller trở thành owner thực hiện cleanup.
3. Những caller khác quan sát trạng thái STOPPING/CLOSED và không lặp lại thao tác release.
4. Sau khi cleanup xong, công bố CLOSED hoặc CLEANUP_FAILED.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> STOPPING: caller đầu tiên nhận ownership cleanup
    STOPPING --> CLOSED: release thành công
    STOPPING --> CLEANUP_FAILED: có lỗi cleanup
    CLEANUP_FAILED --> STOPPING: retry có kiểm soát
    CLOSED --> CLOSED: yêu cầu close lặp lại
~~~

Idempotent không có nghĩa mọi lệnh release đều an toàn khi gọi nhiều lần. Nó có nghĩa API hoặc wrapper quản lý trạng thái để lời gọi lặp không tạo tác động sai.

### 10.1. Tránh double-close và handle reuse

Một số hệ thống tái sử dụng giá trị handle sau khi đóng. Nếu hai luồng cùng giữ bản sao số nguyên, luồng A đóng handle; hệ thống cấp lại cùng giá trị cho tài nguyên khác; luồng B đóng bản sao cũ thì có thể vô tình đóng tài nguyên mới.

Giải pháp là quản lý ownership tập trung, đồng bộ việc close và vô hiệu hóa handle theo đúng quy tắc. Chỉ đặt handle về giá trị sentinel không đủ nếu nhiều luồng đang truy cập bản sao không đồng bộ.

## 11. Rollback: hoàn tác thay đổi chưa commit

**Rollback** đưa một giao dịch hoặc phạm vi thay đổi trở về trạng thái trước commit, nếu cơ chế hỗ trợ hoàn tác.

Ví dụ transaction database:

~~~text
begin transaction

try:
    debit account A
    credit account B
    write transfer record
    commit
catch error:
    rollback
    report error
~~~

Nếu một bước thất bại trước commit, rollback có thể hủy các thay đổi trong transaction để tài khoản không bị trừ mà chưa được cộng tương ứng.

### 11.1. Commit point

**Commit point** là thời điểm thay đổi được công bố là hoàn tất theo hợp đồng của hệ thống. Trước commit, thay đổi có thể còn ở trạng thái tạm; sau commit, hệ thống phải coi nó là kết quả chính thức và có quy tắc durability tương ứng.

Không phải mọi thao tác đều có một commit point duy nhất. Một quy trình nhiều dịch vụ có thể gồm nhiều commit độc lập.

### 11.2. Rollback có giới hạn

Rollback chỉ có thể hoàn tác những thay đổi mà hệ thống còn kiểm soát. Một transaction database thường có thể rollback các thay đổi chưa commit trong phạm vi transaction. Nhưng nếu chương trình đã gửi email, gửi thông điệp tới hệ thống ngoài hoặc kích hoạt thiết bị, database rollback không tự thu hồi các side effect đó.

Cần xác định ranh giới transaction trước khi tuyên bố một thao tác có thể rollback hoàn toàn.

## 12. Compensation cho side effect không thể rollback

**Compensation (hành động bù)** là hành động nghiệp vụ được thực hiện để đối ứng với một side effect đã xảy ra nhưng không thể hoàn tác vật lý.

Ví dụ quy trình đặt dịch vụ:

1. Giữ chỗ thành công.
2. Thanh toán thành công.
3. Gửi yêu cầu cấp tài nguyên thất bại.

Không thể giả định rollback database sẽ tự hoàn tiền hoặc hủy giữ chỗ ở dịch vụ ngoài. Quy trình có thể cần:

- Gửi yêu cầu hoàn tiền.
- Hủy reservation.
- Ghi trạng thái COMPENSATION_PENDING.
- Retry compensation cho tới khi xác nhận.
- Báo vận hành nếu compensation không thể hoàn tất.

Đây là một phần của mô hình saga hoặc workflow nhiều bước.

### 12.1. Compensation không phải rollback ngược thời gian

Một email đã gửi không thể bị thu hồi khỏi hộp thư người nhận. Một thông điệp đã được consumer xử lý không thể tự biến mất chỉ vì producer rollback. Compensation tạo hành động mới để giảm hoặc cân bằng tác động cũ.

Do đó compensation có thể thất bại, đến trễ hoặc chỉ khôi phục gần đúng trạng thái nghiệp vụ. Cần theo dõi trạng thái của compensation như một công việc riêng.

~~~mermaid
flowchart TD
    A["Bước 1: giữ chỗ"] --> B["Bước 2: thanh toán"]
    B --> C["Bước 3: cấp tài nguyên"]
    C --> D{"Thành công?"}
    D -- "Có" --> E["Hoàn tất workflow"]
    D -- "Không" --> F["Đánh dấu cần compensation"]
    F --> G["Hoàn tiền"]
    G --> H["Hủy giữ chỗ"]
    H --> I["Ghi nhận trạng thái bù hoàn tất"]
~~~

Thứ tự compensation thường đi ngược các bước đã thành công, nhưng quy tắc nghiệp vụ có thể khác. Cần thiết kế rõ bước nào có thể bù và bước nào cần can thiệp thủ công.

## 13. Bảo toàn trạng thái khi cập nhật dữ liệu

Một thao tác có thể ghi dữ liệu từng phần. Nếu lỗi xảy ra giữa chừng, hệ thống không nên để người đọc nhìn thấy một trạng thái nửa cũ nửa mới mà không có quy tắc.

Một số kỹ thuật:

- **Temporary state:** xây dựng kết quả ở vùng tạm rồi công bố sau khi hoàn tất.
- **Copy-on-write:** tạo phiên bản mới, giữ phiên bản cũ cho tới khi phiên bản mới sẵn sàng.
- **Atomic replace:** thay một tên/entry bằng kết quả hoàn chỉnh qua primitive có semantics phù hợp.
- **Transaction:** nhóm thay đổi thành một đơn vị commit/rollback.
- **Journal/WAL:** ghi ý định hoặc thay đổi theo thứ tự để phục hồi sau crash.
- **Versioning:** gắn phiên bản để phát hiện dữ liệu cũ hoặc cập nhật xung đột.

### 13.1. Ghi file qua file tạm

Thay vì ghi trực tiếp lên file chính, ứng dụng có thể:

1. Tạo file tạm trong cùng filesystem/volume nếu cần rename nguyên tử.
2. Ghi đầy đủ nội dung mới.
3. Kiểm tra dữ liệu và flush/sync theo yêu cầu durability.
4. Rename file tạm để thay thế tên chính thức.
5. Đồng bộ thư mục nếu hợp đồng nền tảng yêu cầu.
6. Cleanup file tạm nếu quy trình thất bại trước commit.

~~~mermaid
flowchart TD
    A["File chính hợp lệ"] --> B["Tạo file tạm"]
    B --> C["Ghi và xác thực nội dung mới"]
    C --> D{"Đã sẵn sàng commit?"}
    D -- "Chưa" --> E["Xóa/giữ file tạm theo recovery policy"]
    D -- "Rồi" --> F["Rename / atomic replace"]
    F --> G["File chính trỏ tới bản mới"]
~~~

Atomic rename và durability sau mất điện là hai thuộc tính khác nhau. Cần hiểu filesystem và API cụ thể trước khi dựa vào quy trình này.

## 14. Cleanup tài nguyên trong chương trình đồng thời

Trong chương trình nhiều luồng, cleanup cần phối hợp với những luồng có thể vẫn đang dùng tài nguyên.

Ví dụ, một component sở hữu:

- Queue nhận task.
- Worker pool xử lý task.
- Buffer được worker dùng chung.
- Event subscription nhận công việc mới.

Nếu giải phóng buffer trước khi worker kết thúc, worker có thể truy cập vùng nhớ đã hết lifetime. Nếu đóng queue trong khi producer vẫn enqueue, có thể phát sinh race hoặc mất task.

### 14.1. Thứ tự shutdown an toàn

Một quy trình thường gặp:

1. Chuyển component sang STOPPING.
2. Ngừng nhận công việc mới hoặc hủy subscription.
3. Chặn producer enqueue thêm task.
4. Drain, cancel hoặc persist task đang chờ theo policy.
5. Báo worker dừng.
6. Chờ worker kết thúc hoặc hết timeout.
7. Giải phóng buffer và state mà worker sử dụng.
8. Đóng queue, connection và tài nguyên nền tảng.
9. Công bố CLOSED.

~~~mermaid
flowchart TD
    A["STOPPING"] --> B["Ngừng producer / unsubscribe"]
    B --> C["Drain hoặc cancel queue"]
    C --> D["Signal worker dừng"]
    D --> E["Join / await worker"]
    E --> F["Giải phóng state và buffer"]
    F --> G["Đóng tài nguyên nền"]
    G --> H["CLOSED"]
~~~

Thứ tự cụ thể phụ thuộc mô hình queue và worker. Có hệ thống cần giữ queue mở để worker xử lý item cuối; có hệ thống cần đánh thức worker bằng sentinel; có hệ thống phải hủy I/O trước khi join.

### 14.2. Không giải phóng tài nguyên khi còn borrower

Trước khi giải phóng shared resource, phải biết không còn worker, callback, I/O request hoặc subscription nào sử dụng nó. Có thể cần:

- Join thread hoặc await task.
- Reference counting.
- Ownership transfer.
- Cancellation và completion acknowledgment.
- Quiescence period hoặc grace period.
- Read-copy-update hoặc cơ chế tương đương trong hệ thống đặc thù.

Chỉ đặt cờ STOPPED không chứng minh mọi worker đã dừng sử dụng tài nguyên.

## 15. Cleanup khi cancellation và timeout

Cancellation là một đường thoát hợp lệ của tác vụ, không nhất thiết là lỗi hệ thống. Nhưng cancellation có thể xảy ra tại thời điểm bất kỳ mà API cho phép.

Một tác vụ có thể đang:

- Giữ lock.
- Có transaction mở.
- Chờ I/O.
- Sở hữu buffer được kernel sử dụng.
- Đã gửi một side effect ra ngoài.
- Đang cập nhật trạng thái nhiều bước.

Khi cancellation đến, chương trình cần xác định điểm an toàn để dừng, cleanup tài nguyên và báo kết quả.

### 15.1. Cooperative cancellation

Với cooperative cancellation, tác vụ định kỳ kiểm tra cancellation request tại các điểm phù hợp và tự kết thúc có kiểm soát.

~~~text
while work_remaining:
    if cancellation_requested:
        cleanup_local_resources()
        return CANCELLED

    process_next_chunk()
~~~

Kiểm tra giữa các chunk giúp giới hạn thời gian phản hồi cancellation mà vẫn tránh ngắt một thao tác không an toàn ở giữa.

### 15.2. Cancellation trong I/O bất đồng bộ

Gửi yêu cầu cancel không nhất thiết có nghĩa I/O đã ngừng ngay. Có thể cần đợi completion/cancellation acknowledgment trước khi tái sử dụng buffer hoặc đóng handle.

Trạng thái có thể gồm:

- SUBMITTED: yêu cầu đã được gửi.
- CANCEL_REQUESTED: đã yêu cầu hủy.
- COMPLETED: thao tác đã hoàn tất.
- CANCELLED: hệ thống xác nhận đã hủy.
- FAILED: thao tác thất bại.

Một yêu cầu cancel có thể đến quá muộn nếu thao tác đã hoàn tất. Ứng dụng cần xử lý race giữa completion và cancellation theo hợp đồng API.

### 15.3. Timeout không tự giải phóng tài nguyên

Timeout chỉ nói rằng một giới hạn thời gian đã hết. Nó không tự đóng socket, rollback transaction hoặc dừng worker. Ứng dụng cần gắn timeout với hành động cancellation/cleanup phù hợp và xác định side effect đã xảy ra tới đâu.

## 16. Lỗi xảy ra ngay trong cleanup

Cleanup cũng là một thao tác có thể thất bại:

- Đóng hoặc flush file báo lỗi.
- Rollback transaction mất kết nối.
- Gửi yêu cầu release lease thất bại do mạng.
- Worker không dừng trước deadline.
- Hủy subscription nhưng callback vẫn đang chạy.
- Xóa file tạm bị từ chối vì quyền hoặc trạng thái filesystem.

Không nên giả định cleanup luôn thành công chỉ vì nó nằm trong finally hoặc destructor. Cơ chế tự động gọi cleanup bảo đảm cơ hội thực hiện; nó không bảo đảm kết quả release.

### 16.1. Phân loại lỗi cleanup

| Loại | Cách xử lý có thể phù hợp |
| --- | --- |
| Tạm thời, có thể retry | Retry có backoff và giới hạn |
| Đã hoàn tất nhưng phản hồi bị mất | Kiểm tra trạng thái trước khi retry để tránh lặp side effect |
| Không thể retry an toàn | Ghi nhận trạng thái cần recovery |
| Tài nguyên cục bộ còn giữ | Giữ reference/owner để retry hoặc chuyển sang cleanup supervisor |
| Không rõ kết quả | Đánh dấu UNKNOWN/RECONCILIATION_REQUIRED thay vì giả định thành công |

### 16.2. Cleanup supervisor

Một số hệ thống giao tài nguyên khó giải phóng cho một thành phần quản lý lâu sống hơn, chẳng hạn cleanup supervisor hoặc reaper. Thành phần này có thể retry release, theo dõi lease, dọn temporary file hoặc thu hồi worker đã chết.

Điều này hữu ích khi request ngắn hạn không thể ở lại đủ lâu để retry. Tuy nhiên, supervisor cần danh sách ownership rõ ràng, giới hạn retry, metric và cơ chế tránh cleanup nhầm tài nguyên đã được cấp lại.

## 17. Cleanup khi process bị crash hoặc bị kill

Code cleanup thông thường chỉ chạy khi runtime còn cơ hội thực thi. Các tình huống sau có thể bỏ qua cleanup:

- Process bị kill cưỡng bức.
- Máy mất điện hoặc reset.
- Kernel crash.
- Runtime bị dừng đột ngột.
- Thiết bị hoặc máy chủ mất kết nối.

Hệ điều hành thường thu hồi một số tài nguyên gắn với process như address space và handle khi process kết thúc, nhưng không tự đảo ngược mọi side effect bên ngoài. Một transaction chưa commit có thể được database rollback khi connection/session mất, nhưng một thông điệp đã gửi hoặc một lệnh thiết bị đã thực hiện không tự biến mất.

### 17.1. Recovery sau restart

Nếu trạng thái phải sống qua crash, cleanup trong RAM là không đủ. Cần cơ chế phục hồi bền vững:

- Write-ahead log hoặc journal.
- Transaction log và recovery của database.
- Checkpoint/snapshot.
- Durable queue.
- Lease có thời hạn để tài nguyên tự hết hiệu lực.
- Idempotency key để retry an toàn.
- Reconciliation job để đối chiếu trạng thái giữa các dịch vụ.

### 17.2. Ghi trạng thái trước khi side effect

Một workflow có thể ghi nhận ý định trước khi gọi dịch vụ ngoài:

~~~text
persist operation = PENDING
call external service with idempotency key
persist operation = SUCCEEDED or FAILED
~~~

Nếu process crash sau khi dịch vụ ngoài đã thực hiện nhưng trước khi ghi SUCCEEDED, khi restart hệ thống có thể đối chiếu bằng idempotency key hoặc query trạng thái để tránh thực hiện side effect lần nữa.

Nếu không có cơ chế idempotency hoặc tra cứu trạng thái, kết quả có thể không xác định và cần reconciliation thay vì retry mù quáng.

## 18. Transactional cleanup và trạng thái nhiều bước

Một quy trình nhiều bước có thể có trạng thái:

~~~text
NEW
  -> PREPARING
  -> PREPARED
  -> COMMITTING
  -> COMMITTED
~~~

Khi lỗi:

~~~text
PREPARING / PREPARED -> ABORTING -> ABORTED
COMMITTING -> UNKNOWN / RECONCILIATION_REQUIRED
~~~

UNKNOWN quan trọng khi hệ thống không biết dịch vụ ngoài đã commit hay chưa. Đánh dấu FAILED ngay có thể sai nếu side effect thực tế đã thành công.

### 18.1. Hai pha prepare/commit

Một số workflow dùng giai đoạn prepare để xác minh tài nguyên và điều kiện, sau đó mới commit. Trong hệ phân tán, các protocol như two-phase commit có coordinator và participant, nhưng có chi phí và failure mode riêng.

Không nên áp dụng transaction phân tán chỉ vì cần cleanup. Với nhiều quy trình nghiệp vụ, saga và compensation có thể phù hợp hơn; lựa chọn phụ thuộc consistency requirement, latency và khả năng của dịch vụ.

## 19. Bảo toàn trạng thái khi một bước thất bại

Khi thiết kế một thao tác nhiều bước, có thể dùng bảng trạng thái:

| Bước | Trạng thái trước | Thành công | Thất bại |
| --- | --- | --- | --- |
| Acquire resource | NOT_ACQUIRED | OWNED | Giữ NOT_ACQUIRED hoặc PARTIAL nếu API có side effect |
| Validate input | OWNED | VALIDATED | Cleanup resource và báo lỗi |
| Perform change | VALIDATED | CHANGED | Rollback nếu có thể; nếu không, ghi trạng thái không chắc chắn |
| Commit | CHANGED | COMMITTED | Xác định commit có thể đã xảy ra hay chưa |
| Release | COMMITTED hoặc FAILED | RELEASED | Ghi cleanup failure và recovery action |

Bảng trạng thái giúp không nhầm một thao tác đã bắt đầu với thao tác đã hoàn tất. Nó cũng làm rõ điểm nào có thể retry, rollback hoặc cần reconciliation.

## 20. Ví dụ: ghi file an toàn khi có lỗi

Một ứng dụng cần cập nhật file cấu hình. Nếu ghi trực tiếp lên file hiện hành rồi lỗi giữa chừng, người đọc có thể thấy nội dung bị cắt cụt.

Một quy trình an toàn hơn:

~~~text
temp = create_temp_file(next_to_destination)

try:
    write_all(temp, new_configuration)
    validate_written_content(temp)
    flush_and_sync_if_required(temp)
    close_or_prepare_for_replace(temp)
    atomic_replace(temp, destination)
    sync_parent_directory_if_required()
catch error:
    preserve_primary_error(error)
    remove_temp_if_safe(temp)
    report_failure()
~~~

Các điểm cần chú ý:

- File tạm nên ở cùng filesystem nếu cần atomic rename.
- write_all phải xử lý partial write.
- File mới cần được xác thực trước khi công bố.
- Nếu rename đã thành công nhưng bước sync thư mục thất bại, trạng thái namespace và durability có thể khác nhau; không được báo đơn giản rằng “không có gì thay đổi”.
- Cleanup file tạm chỉ nên xóa đúng file do tác vụ sở hữu.

## 21. Ví dụ: transaction database và lỗi giữa chừng

Một tác vụ chuyển tiền có thể gồm:

~~~text
begin transaction

try:
    validate source account
    validate destination account
    debit source
    credit destination
    insert transfer record
    commit
catch error:
    rollback
    record failure
finally:
    close cursor
    release connection if owned_here
~~~

Nếu credit destination thất bại trước commit, rollback có thể hủy debit source. Nhưng nếu hệ thống đã gọi một dịch vụ thanh toán bên ngoài trong transaction, rollback database không thể tự hoàn tác dịch vụ đó.

Cần xác định transaction boundary và thứ tự side effect. Một thiết kế có thể ghi outbox record cùng transaction rồi một worker gửi thông điệp sau commit; consumer cần idempotency để xử lý retry.

## 22. Ví dụ: shutdown worker pool sau lỗi

Một worker xử lý dữ liệu phát hiện lỗi nghiêm trọng. Component cần ngừng nhận task mới, cho worker khác dừng và giải phóng buffer dùng chung.

~~~text
on_fatal_error(error):
    atomically_transition(ACTIVE, STOPPING)
    stop_accepting_new_tasks()
    unsubscribe_from_sources()
    request_worker_cancellation()
    wait_for_workers_with_deadline()
    resolve_pending_tasks()
    release_shared_buffers()
    close_queue_and_resources()
    publish_terminal_state(error)
~~~

Nếu worker không dừng trước deadline:

- Không giải phóng buffer mà worker có thể vẫn đang truy cập.
- Ghi nhận worker chưa kết thúc.
- Có thể chuyển ownership cleanup cho supervisor hoặc chấm dứt process theo policy.
- Không công bố CLOSED nếu tài nguyên vẫn đang được sử dụng hoặc trạng thái chưa được xác minh.

## 23. Kiểm thử cleanup và recovery

Một đường thành công không chứng minh cleanup đúng. Cần kiểm tra lỗi tại nhiều điểm trong vòng đời.

### 23.1. Fault injection

Chủ động làm từng bước thất bại:

- Cấp phát bộ nhớ thất bại.
- Mở file thất bại.
- Tạo worker thất bại sau khi một số worker đã chạy.
- Đăng ký event subscription thất bại.
- Đọc/ghi chỉ hoàn tất một phần.
- Commit transaction mất kết nối.
- Release resource báo lỗi.
- Worker không phản hồi cancellation.
- Process crash sau side effect nhưng trước khi ghi nhận kết quả.

### 23.2. Kiểm tra invariant sau lỗi

Sau mỗi test, xác minh:

- Không còn handle hoặc lock bị rò rỉ.
- Không có worker dùng vùng nhớ đã giải phóng.
- Queue và subscription không còn phát công việc cho component đã đóng.
- Transaction không ở trạng thái mở ngoài ý muốn.
- File chính vẫn là bản hợp lệ.
- Side effect đã xảy ra được ghi nhận hoặc có compensation.
- Lỗi ban đầu vẫn được giữ trong báo cáo.
- Cleanup failure có trạng thái và metric riêng.

### 23.3. Kiểm thử crash recovery

Với trạng thái bền vững, cần mô phỏng crash tại các ranh giới quan trọng:

1. Trước khi ghi intent.
2. Sau khi ghi intent nhưng trước side effect.
3. Sau side effect nhưng trước khi ghi kết quả.
4. Sau commit nhưng trước acknowledgment.
5. Trong khi cleanup hoặc compensation đang chạy.

Khi restart, hệ thống phải phân loại được operation đã hoàn tất, chưa bắt đầu, có thể retry hoặc cần reconciliation.

## 24. Chẩn đoán lỗi cleanup

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Handle tăng dần sau mỗi request | Nhánh lỗi không close hoặc ownership không rõ | Theo dõi acquire/release theo request và owner |
| Worker pool không dừng | Worker đang block hoặc không kiểm tra cancellation | Xem wait state, cancellation point và deadline |
| Hệ thống treo sau exception | Lock hoặc transaction không được release | Trace lock owner, transaction và cleanup path |
| Lỗi cleanup che mất lỗi chính | Exception trong finally/destructor ghi đè primary error | Tách primary và secondary error |
| Double-close hoặc invalid handle | Nhiều owner cùng release hoặc handle bị tái sử dụng | Theo dõi ownership, state transition và close count |
| File chính bị rỗng sau crash | Ghi trực tiếp, commit không nguyên tử hoặc thiếu durability | Kiểm tra temp-file replace, sync và recovery |
| Database có dữ liệu nửa chừng | Transaction boundary không bao trùm các thay đổi | Kiểm tra commit/rollback và side effect ngoài |
| Side effect bị lặp sau retry | Không có idempotency hoặc trạng thái kết quả chưa rõ | Dùng idempotency key và reconciliation |
| Tài nguyên vẫn tồn tại sau process crash | Tài nguyên ngoài process hoặc lease không hết hạn | Kiểm tra external ownership, lease và cleanup supervisor |
| Callback truy cập object đã hủy | Chưa unsubscribe/wait callback trước release state | Kiểm tra subscription lifetime và in-flight work |

### 24.1. Log và metric cần có

Nên ghi nhận:

- Resource ID và owner.
- Thời điểm acquire, release bắt đầu và kết thúc.
- Operation/request/correlation ID.
- Trạng thái trước và sau cleanup.
- Primary error và cleanup errors.
- Số lần retry và kết quả.
- Worker/callback còn đang chạy.
- Transaction ID, commit state hoặc compensation state.
- Thời gian cleanup và số tài nguyên còn giữ.

Tránh ghi dữ liệu nhạy cảm hoặc payload đầy đủ chỉ để chẩn đoán. Resource ID, trạng thái và correlation ID thường đủ để nối các sự kiện trong lifecycle.

## 25. Những ngộ nhận thường gặp

**“Có finally hoặc destructor thì chắc chắn cleanup chạy.”** Không. Process kill, crash, mất điện hoặc runtime abort có thể ngăn cleanup code chạy; cleanup cũng có thể tự thất bại.

**“Cleanup và rollback là một việc.”** Không. Cleanup giải phóng tài nguyên; rollback hoàn tác thay đổi chưa commit trong phạm vi hỗ trợ.

**“Rollback database sẽ hoàn tác mọi side effect.”** Không. Email, thông điệp, thanh toán hoặc lệnh thiết bị đã thực hiện cần compensation hoặc reconciliation.

**“Chỉ cần cleanup ở cuối hàm.”** Không. Return sớm, exception, cancellation và nhiều nhánh lỗi có thể bỏ qua đoạn cuối nếu không có cơ chế scope phù hợp.

**“Mọi tài nguyên đều có thể release theo thứ tự bất kỳ.”** Không. Tài nguyên phụ thuộc nhau cần được giải phóng theo thứ tự phù hợp, thường ngược với thứ tự acquire.

**“Cleanup lỗi đầu tiên thì dừng tất cả.”** Không nhất thiết. Các cleanup action độc lập vẫn có thể cần chạy; action phụ thuộc phải tuân thủ điều kiện tiên quyết.

**“Gọi close hai lần luôn an toàn.”** Không. Handle có thể đã được tái sử dụng hoặc API có thể báo lỗi; cần quản lý ownership và state.

**“Timeout tự dừng công việc.”** Không. Timeout chỉ báo hết thời gian; cần cancellation, chờ completion và cleanup phù hợp.

**“Gửi yêu cầu cancel nghĩa là I/O đã dừng.”** Không. Phải chờ trạng thái completion/cancellation theo hợp đồng API trước khi tái sử dụng buffer.

**“Xóa file tạm luôn an toàn sau lỗi.”** Không. File tạm có thể đã trở thành file chính qua rename hoặc có thể đang được thành phần khác sử dụng; cần kiểm tra trạng thái và ownership.

**“Retry luôn khôi phục được thao tác.”** Không. Nếu side effect đã xảy ra nhưng phản hồi bị mất, retry có thể tạo tác động trùng.

**“Cleanup thành công nghĩa trạng thái nghiệp vụ đã được phục hồi.”** Không. Có thể đã giải phóng mọi handle nhưng dữ liệu hoặc side effect vẫn ở trạng thái cần reconciliation.

## 26. Câu hỏi tự kiểm tra

**Tình huống 1.** Một hàm mở file, tạo worker rồi đăng ký subscription. Bước đăng ký thất bại. Chương trình cần làm gì?

Dừng worker đã tạo, đóng file và giải phóng mọi tài nguyên đã acquire thành công theo thứ tự dependency ngược. Chỉ cleanup những resource thực sự thuộc ownership của hàm.

**Tình huống 2.** Một thao tác chính thất bại và close cũng báo lỗi. Lỗi nào nên được giữ?

Giữ lỗi thao tác chính làm primary error, đồng thời ghi nhận lỗi close như secondary cleanup error. Không để lỗi cleanup che mất nguyên nhân ban đầu.

**Tình huống 3.** Vì sao nên release tài nguyên theo thứ tự ngược với acquire?

Tài nguyên được tạo sau thường phụ thuộc vào tài nguyên tạo trước. Release theo thứ tự ngược giúp kết thúc dependency trước khi giải phóng nền tảng mà nó cần.

**Tình huống 4.** Một worker vẫn đang dùng buffer khi component bắt đầu shutdown. Có thể giải phóng buffer ngay sau khi đặt cờ STOPPING không?

Không. Cần ngừng producer, cancel hoặc chờ worker kết thúc và xác nhận không còn borrower trước khi giải phóng buffer.

**Tình huống 5.** Database transaction rollback thành công nhưng dịch vụ thanh toán ngoài đã thu tiền. Trạng thái đã được phục hồi hoàn toàn chưa?

Chưa. Side effect ngoài transaction không được rollback tự động. Cần compensation như hoàn tiền, theo dõi trạng thái và retry/reconciliation.

**Tình huống 6.** Process crash sau khi dịch vụ ngoài thực hiện yêu cầu nhưng trước khi ứng dụng lưu kết quả. Vì sao retry mù quáng nguy hiểm?

Yêu cầu có thể đã thành công. Retry có thể tạo side effect lần thứ hai. Cần idempotency key, truy vấn trạng thái hoặc reconciliation.

**Tình huống 7.** Một cleanup function được gọi hai lần. Điều gì cần bảo đảm?

Cleanup phải có ownership và state transition rõ ràng để lời gọi lặp không double-release hoặc ảnh hưởng tài nguyên mới. Nếu API không idempotent, wrapper phải kiểm soát chỉ một lần release.

**Tình huống 8.** Vì sao không thể dựa vào destructor/finalizer để đảm bảo ghi dữ liệu bền vững?

Thời điểm finalizer có thể không xác định và nó có thể không chạy khi process crash. Durability cần thao tác commit/sync rõ ràng trước khi báo thành công.

## Tổng kết

Cleanup giải phóng tài nguyên; rollback hoàn tác thay đổi chưa commit; compensation đối ứng side effect đã xảy ra; recovery đưa hệ thống về trạng thái hợp lệ hoặc có thể tiếp tục. Muốn các bước này đáng tin cậy, chương trình phải xác định ownership, scope, invariant, dependency và commit point. Cleanup thường diễn ra theo thứ tự ngược với acquire, phải xử lý cả khởi tạo dở, return sớm, exception, cancellation và lỗi ngay trong cleanup.

Trong hệ thống đồng thời, cần ngừng producer, xử lý công việc đang chạy và xác nhận không còn borrower trước khi giải phóng shared resource. Trong hệ thống bền vững hoặc phân tán, cleanup trong RAM không đủ cho crash recovery; cần journal, transaction, idempotency, compensation hoặc reconciliation. **Một đường lỗi chỉ được xử lý hoàn chỉnh khi lỗi được giữ lại, tài nguyên được kết thúc đúng ownership và trạng thái được công bố rõ là hợp lệ, đã phục hồi hay còn cần xử lý tiếp.**
