# Hàm dọn dẹp cuối vòng đời và các trường hợp không được thực thi

Một chương trình thường cần giải phóng tài nguyên khi một operation kết thúc, một object hết vòng đời, một worker dừng hoặc toàn bộ process shutdown. Hàm dọn dẹp có thể đóng file, trả connection về pool, giải phóng lock, hủy subscription, flush buffer hoặc thông báo cho dependency rằng công việc đã hoàn tất.

Tuy nhiên, **không phải mọi đường kết thúc đều chạy qua hàm dọn dẹp**. Một process có thể bị terminate cưỡng bức, crash, hết memory, mất điện hoặc bị hệ điều hành kết thúc trước khi runtime có cơ hội gọi cleanup hook. Ngay cả khi cleanup function được gọi, nó cũng có thể thất bại, bị timeout hoặc chỉ hoàn thành một phần. Vì vậy, cleanup là một phần quan trọng của quản lý vòng đời, nhưng không thể là cơ chế duy nhất bảo đảm dữ liệu và trạng thái bên ngoài luôn đúng.

Bài học thuộc chương **Dừng và dọn dẹp** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các khái niệm áp dụng cho process, thread, task, object, module, service và tài nguyên do hệ điều hành hoặc dịch vụ bên ngoài quản lý. Cơ chế hook và bảo đảm cụ thể phụ thuộc runtime, hệ điều hành và API của tài nguyên.

## 1. Cleanup trong vòng đời chương trình là gì?

**Cleanup (dọn dẹp)** là nhóm thao tác đưa tài nguyên hoặc trạng thái về một trạng thái hợp lệ khi một phạm vi công việc hoặc một thành phần kết thúc.

Ví dụ:

- Đóng file và flush buffer.
- Trả connection về pool hoặc đóng connection.
- Giải phóng memory được quản lý thủ công.
- Nhả lock, semaphore hoặc reservation.
- Hủy timer và callback.
- Unsubscribe khỏi event source.
- Dừng thread hoặc worker do thành phần tạo ra.
- Xóa temporary file.
- Flush log/telemetry buffer.
- Hoàn tất hoặc rollback transaction.
- Thông báo shutdown tới dependency.

Cleanup có thể diễn ra ở nhiều phạm vi:

| Phạm vi | Ví dụ | Thời điểm |
| --- | --- | --- |
| Operation | Đóng file sau khi đọc | Khi operation kết thúc |
| Scope/task | Hủy subscription hoặc trả resource | Khi scope/task rời đi |
| Object | Giải phóng resource object sở hữu | Khi object được dispose/finalize |
| Worker/thread | Ngừng nhận job, drain hoặc cancel task | Khi worker dừng |
| Module/component | Hủy callback, đóng pool riêng | Khi module unload |
| Process/runtime | Đóng listener, flush dữ liệu, dừng background worker | Khi ứng dụng shutdown |

Một hệ thống có thể có nhiều cleanup function ở các tầng khác nhau. Chúng cần có ownership và thứ tự thực thi rõ ràng.

## 2. Cleanup function và finalization hook

Một **cleanup function** là thao tác được gọi để giải phóng hoặc kết thúc một resource/lifecycle. **Finalization hook** là cơ chế runtime gọi khi một object, module hoặc process đi tới một mốc kết thúc theo quy tắc của nền tảng.

Các hình thức phổ biến:

- Explicit close/dispose/release.
- Scope-exit hoặc deferred cleanup.
- Destructor hoặc object finalizer.
- Module unload callback.
- Worker shutdown hook.
- Process exit handler.
- Runtime shutdown callback.
- Operating-system resource reclamation.

Tên gọi không đồng nghĩa với cùng một guarantee. Một explicit close do chương trình gọi có thể có semantics xác định; một GC finalizer có thể chạy muộn hoặc không chạy trước khi process kết thúc; process exit handler có thể chỉ chạy trong một số kiểu exit nhất định.

### 2.1. Deterministic cleanup

**Deterministic cleanup (dọn dẹp có thời điểm xác định)** xảy ra khi chương trình chủ động gọi cleanup tại một điểm rõ ràng, chẳng hạn cuối operation hoặc khi rời scope.

Ví dụ khái niệm:

~~~text
resource = acquire_resource()
try:
    perform_work(resource)
finally:
    release_resource(resource)
~~~

Nếu luồng điều khiển đi qua cơ chế finally hoặc scope cleanup tương đương, chương trình có thể dự đoán thời điểm release tốt hơn. Nhưng guarantee vẫn phụ thuộc đường thoát và semantics của runtime; một process bị terminate cưỡng bức có thể bỏ qua cả cleanup scope.

### 2.2. Nondeterministic finalization

Một số runtime phát hiện object không còn reachable rồi lên lịch finalizer. Thời điểm thực thi thường do garbage collector hoặc runtime quyết định.

Finalizer có thể:

- Chạy sau một khoảng thời gian không xác định.
- Chạy trên thread riêng của runtime.
- Không chạy trước khi process kết thúc.
- Bị trì hoãn vì GC chưa hoạt động.
- Gặp lỗi hoặc bị giới hạn bởi runtime.
- Giữ object sống lâu hơn dự kiến nếu finalization cần chạy.

Vì vậy, finalizer không phù hợp để giải phóng resource khan hiếm đúng thời hạn hoặc thực hiện side effect quan trọng.

## 3. Cleanup khác với garbage collection

**Garbage collection (GC)** thu hồi vùng nhớ của object không còn được tham chiếu theo quy tắc của runtime. **Cleanup** xử lý tài nguyên và trạng thái có vòng đời cần kết thúc.

GC không đồng nghĩa với:

- Đóng file ngay khi object không còn dùng.
- Đóng network connection đúng thời điểm.
- Commit hoặc rollback transaction.
- Hủy timer hoặc subscription ở hệ thống ngoài.
- Xóa temporary file.
- Gửi thông báo shutdown tới service khác.
- Bảo đảm dữ liệu đã được ghi bền vững.

Một object không còn reachable có thể vẫn giữ file handle hoặc connection cho tới khi finalizer chạy. Nếu lượng object như vậy lớn, process có thể cạn handle dù memory collector vẫn hoạt động bình thường.

### 3.1. Memory lifetime và resource lifetime

Memory lifetime và resource lifetime có thể khác nhau:

- Memory có thể được thu hồi khi object không còn reachable.
- File handle cần được đóng khi operation kết thúc.
- Connection cần được trả về pool ngay sau khi sử dụng.
- Lease cần được renew hoặc release theo thời hạn.
- Transaction cần commit/rollback trước khi caller nhận kết quả cuối.

Nên quản lý resource bằng API explicit hoặc scope-bound ownership, không chờ GC quyết định thời điểm.

## 4. Các kiểu kết thúc chương trình không giống nhau

Cleanup hook chỉ được thực thi nếu đường kết thúc đi qua cơ chế gọi hook đó.

| Kiểu kết thúc | Cleanup ứng dụng có thể chạy? | Lưu ý |
| --- | --- | --- |
| Function return bình thường | Thường có scope cleanup tương ứng | Theo control flow và semantics của runtime |
| Explicit close/dispose | Có, nếu lời gọi được thực hiện và hoàn tất | Cần xử lý lỗi release |
| Graceful shutdown | Có cơ hội chạy shutdown sequence | Có thể bị deadline hoặc lỗi giới hạn |
| Unhandled exception | Tùy runtime và cách process kết thúc | Một số scope cleanup chạy khi stack unwind |
| Immediate/fast exit | Có thể bỏ qua nhiều hook | Không nên dựa vào cleanup handler |
| Abort/fail-fast | Thường bỏ qua cleanup thông thường | Runtime ưu tiên kết thúc process |
| Forced termination/kill | Không bảo đảm application cleanup | Hệ điều hành thu hồi tài nguyên process |
| Crash hoặc memory corruption | Không bảo đảm | Runtime có thể không còn trạng thái an toàn |
| OOM termination | Có thể không đủ memory để cleanup | Handler có thể không được gọi hoặc không cấp phát được |
| Power loss/machine reset | Không có cơ hội chạy code | Chỉ dữ liệu đã được lưu bền vững mới có thể tồn tại |

~~~mermaid
flowchart TD
    A["Chương trình cần kết thúc"] --> B{"Có thể shutdown có kiểm soát?"}
    B -- "Có" --> C["Stop admission và drain"]
    C --> D["Cleanup theo thứ tự"]
    D --> E["Exit"]
    B -- "Không" --> F["Crash / kill / power loss / fail-fast"]
    F --> G["Cleanup ứng dụng có thể không chạy"]
    G --> H["OS thu hồi tài nguyên process"]
~~~

Bảng trên mô tả xu hướng chung. Guarantee thực tế cần kiểm tra theo loại exit, runtime và nền tảng cụ thể.

## 5. Function return và scope exit

Khi function return bình thường, runtime hoặc ngôn ngữ có thể thực hiện cleanup gắn với scope:

- Local resource wrapper được đóng.
- Lock guard nhả lock.
- Deferred callback được gọi.
- Temporary state được khôi phục.
- Stack frame được tháo dỡ.

Nếu function có nhiều nhánh return, cần bảo đảm mọi nhánh đều đi qua cleanup tương ứng.

### 5.1. Exception và stack unwinding

Một số runtime thực hiện stack unwinding khi exception đi lên call stack. Trong quá trình đó, cleanup gắn với các scope đã rời đi có thể được thực hiện.

Tuy nhiên:

- Không phải mọi kiểu exception đều unwind theo cùng cách.
- Fatal error hoặc fail-fast có thể bỏ qua unwind.
- Cleanup function có thể tự phát sinh lỗi.
- Process termination có thể xảy ra trước khi unwind hoàn tất.
- Runtime có thể có cấu hình khác nhau cho exception và termination.

Không nên suy luận rằng có exception luôn đồng nghĩa mọi cleanup đã chạy.

### 5.2. Cleanup không được phụ thuộc vào một nhánh return duy nhất

Nếu resource được acquire ở đầu function, mọi đường thoát phải có cách release:

- Return sớm.
- Exception.
- Cancellation.
- Timeout.
- Error khi acquire resource thứ hai.
- Partial initialization.

Scope-based cleanup hoặc một ownership abstraction có thể giúp tránh bỏ sót, nhưng vẫn cần kiểm tra những đường kết thúc không chạy qua scope cleanup.

## 6. Explicit close/dispose và ownership

**Explicit cleanup** là việc caller hoặc owner chủ động gọi API đóng/giải phóng resource.

Một ownership contract nên trả lời:

- Ai acquire resource?
- Ai chịu trách nhiệm release?
- Có thể chuyển ownership cho component khác không?
- Resource có được share giữa nhiều consumer không?
- Release có idempotent không?
- Nếu release thất bại thì ai xử lý?
- Resource có thể được dùng sau close không?

### 6.1. Single owner và shared ownership

Với single owner, một thành phần chịu trách nhiệm release resource. Đây là mô hình dễ hiểu và dễ kiểm tra.

Với shared ownership, nhiều thành phần có thể giữ reference hoặc lease. Cần quy tắc xác định thời điểm cuối cùng resource được release, ví dụ reference count, lease hoặc explicit coordinator.

Không nên để nhiều thành phần cùng nghĩ mình là owner duy nhất và cùng close một resource nếu API không hỗ trợ thao tác đó.

### 6.2. Borrowed resource

Một thành phần có thể mượn resource mà không sở hữu vòng đời của nó. Borrower không được tự ý đóng resource của owner trừ khi contract cho phép.

Ví dụ, một hàm nhận file handle do caller cấp chỉ đọc dữ liệu rồi trả về; nếu contract nói caller vẫn sở hữu handle, hàm không nên đóng handle đó.

## 7. Thứ tự cleanup và dependency

Nếu resource A phụ thuộc resource B, thứ tự đóng thường cần ngược với thứ tự tạo.

Ví dụ:

1. Tạo event loop.
2. Tạo connection pool dùng event loop.
3. Tạo worker dùng connection pool.
4. Nhận request.

Khi shutdown, thường cần:

1. Ngừng nhận request mới.
2. Dừng hoặc drain worker.
3. Đóng connection pool.
4. Dừng event loop.

Nếu đóng event loop trước khi worker và pool hoàn tất, cleanup của các thành phần phụ thuộc có thể thất bại.

~~~mermaid
flowchart TD
    A["Create event loop"] --> B["Create connection pool"]
    B --> C["Start workers"]
    C --> D["Accept work"]
    D --> E["Stop admission"]
    E --> F["Drain / stop workers"]
    F --> G["Close connection pool"]
    G --> H["Stop event loop"]
~~~

### 7.1. Dependency graph thay vì chỉ dựa vào thứ tự đăng ký

Trong hệ thống lớn, cleanup order nên dựa trên dependency graph:

- Component nào cần component nào để cleanup?
- Component nào có thể đóng song song?
- Component nào cần còn hoạt động để gửi telemetry?
- Component nào phải tồn tại tới bước cuối?

Thứ tự ngược với initialization là quy tắc hữu ích khi dependency được tạo theo chuỗi, nhưng graph thực tế có thể phức tạp hơn và có nhánh độc lập.

### 7.2. Cleanup song song

Có thể cleanup song song những component độc lập để giảm thời gian shutdown. Nhưng cần:

- Xác nhận không có dependency chéo.
- Giới hạn concurrency.
- Thu thập lỗi từng component.
- Có deadline chung.
- Không đóng shared infrastructure khi component khác vẫn cần dùng.

Không nên dùng parallel cleanup chỉ để rút ngắn thời gian nếu nó làm thứ tự phụ thuộc không còn an toàn.

## 8. Partial initialization và cleanup

Initialization có thể thất bại giữa chừng. Một component có thể đã:

- Mở file.
- Cấp phát memory.
- Tạo thread.
- Đăng ký callback.
- Mở connection.

nhưng chưa đạt trạng thái READY.

Cleanup phải biết những bước nào đã thành công. Có thể dùng state hoặc resource registry để chỉ release phần đã acquire.

~~~mermaid
flowchart TD
    A["NEW"] --> B["Acquire resource A"]
    B --> C["Acquire resource B"]
    C --> D["Register callback"]
    D --> E["READY"]
    C --> X["B thất bại"]
    D --> Y["Registration thất bại"]
    X --> R["Cleanup phần đã acquire"]
    Y --> R
    R --> Z["FAILED / CLOSED"]
~~~

### 8.1. Không giả định constructor/init hoàn tất

Nếu khởi tạo thất bại trước khi object vào trạng thái fully initialized, destructor/finalizer có thể không chạy theo cách bạn mong đợi hoặc object chưa có đủ invariant để cleanup.

Thiết kế nên:

- Khởi tạo từng bước có thể kiểm tra.
- Ghi nhận resource đã acquire.
- Dùng helper có ownership rõ ràng.
- Chỉ publish component sau khi READY.
- Rollback phần đã acquire khi bước sau thất bại.

### 8.2. Cleanup phải xử lý state chưa hoàn chỉnh

Một cleanup function có thể được gọi khi:

- Chưa acquire resource nào.
- Chỉ acquire một phần.
- Đã cleanup một phần.
- Một resource đã tự hết hạn.
- Một resource đã bị component khác đóng.

Nó cần xử lý những state hợp lệ này mà không làm hỏng thêm hệ thống.

## 9. Idempotent cleanup

**Idempotent cleanup (dọn dẹp có tính lặp an toàn)** có nghĩa gọi cleanup nhiều lần không gây hỏng trạng thái hoặc tạo side effect sai lặp lại.

Ví dụ:

~~~text
close():
    if state == CLOSED:
        return

    state = CLOSING
    release_owned_resources()
    state = CLOSED
~~~

Pseudocode trên chỉ minh họa ý tưởng. Trong hệ thống đa luồng, state transition và release cần được đồng bộ; việc đặt CLOSED trước khi release hoàn tất có thể che giấu failure.

Idempotence hữu ích khi:

- Shutdown signal có thể đến nhiều lần.
- Retry cleanup sau lỗi tạm thời.
- Caller và owner cùng có thể yêu cầu close theo contract.
- Recovery worker chạy lại một bước.
- Process shutdown được kích hoạt bởi nhiều nguồn.

### 9.1. Idempotent không có nghĩa bỏ qua lỗi

Nếu lần đầu close thất bại, lần gọi sau không nên mặc định báo thành công chỉ vì state đã chuyển sang CLOSED. Cần phân biệt:

- OPEN.
- CLOSING.
- CLOSED.
- CLEANUP_FAILED hoặc PARTIALLY_CLOSED.

Policy retry cần dựa vào loại resource và semantics của API.

## 10. Reentrancy và cleanup lồng nhau

**Reentrancy** xảy ra khi cleanup bị gọi lại trong lúc một lần cleanup trước vẫn đang thực hiện, trực tiếp hoặc gián tiếp.

Ví dụ:

- Shutdown handler gọi component A.
- A cleanup và callback của A lại gọi shutdown coordinator.
- Coordinator gọi cleanup A lần nữa.

Nếu không có state guard, hệ thống có thể double-free, close hai lần hoặc deadlock.

Biện pháp:

- Dùng state machine rõ ràng.
- Đánh dấu CLOSING một cách đồng bộ.
- Không giữ lock rộng khi gọi callback bên ngoài.
- Xác định callback nào được phép gọi ngược.
- Thiết kế cleanup idempotent.
- Phát hiện recursion hoặc shutdown re-entry nếu cần.

## 11. Cleanup function có thể thất bại

Cleanup không phải thao tác luôn thành công. Có thể gặp:

- Flush buffer thất bại.
- Network peer đã mất.
- File system trả lỗi.
- Transaction rollback timeout.
- Resource đã bị đóng.
- Permission bị thu hồi.
- Dependency không còn hoạt động.
- Thread không dừng trong deadline.

Cần xác định chính sách:

- Dừng cleanup ngay hay tiếp tục cleanup resource khác?
- Retry bao nhiêu lần?
- Ghi lỗi ở đâu nếu logger đang shutdown?
- Trạng thái nào được trả về caller?
- Có cần đánh dấu resource cần reconciliation sau đó không?

### 11.1. Một cleanup failure không nên chặn mọi cleanup còn lại

Nếu đóng một file thất bại, hệ thống vẫn có thể cần nhả lock, dừng worker và đóng connection khác. Có thể thu thập lỗi theo component rồi tổng hợp sau.

Tuy nhiên, nếu một bước cleanup là prerequisite của bước tiếp theo, không thể luôn tiếp tục mù quáng. Cần dependency policy: fail-fast ở nhánh phụ thuộc, tiếp tục ở nhánh độc lập.

### 11.2. Không ném exception mới từ cleanup một cách tùy tiện

Cleanup thường chạy khi chương trình đã có một lỗi ban đầu. Nếu cleanup phát sinh exception thứ hai và ghi đè lỗi gốc, chẩn đoán sẽ khó hơn.

Nên:

- Giữ lỗi gốc.
- Ghi cleanup failure như lỗi phụ.
- Tránh để exception thoát khỏi destructor/finalizer nếu semantics nền tảng không hỗ trợ an toàn.
- Trả aggregate result từ explicit shutdown API nếu có thể.
- Không bỏ qua lỗi cleanup quan trọng một cách im lặng.

## 12. Cleanup và exception safety

Một operation có thể thay đổi state trước khi lỗi xảy ra. Cleanup cần đưa hệ thống về một trạng thái hợp lệ hoặc ghi nhận rõ phần nào đã hoàn tất.

Các mức guarantee khái niệm:

- **No-throw cleanup:** thao tác dọn dẹp không để exception thoát ra ngoài.
- **Basic guarantee:** sau lỗi, invariant cơ bản vẫn được giữ, dù state có thể đã thay đổi.
- **Strong guarantee:** thao tác thất bại không để lại thay đổi quan sát được, thường cần rollback/transaction.
- **No-fail guarantee:** thao tác được thiết kế để không thất bại trong điều kiện contract; cần dùng thận trọng vì I/O và external dependency vẫn có thể lỗi.

Không phải mọi resource có thể rollback. Đóng một socket không thể hoàn tác dữ liệu đã gửi. Xóa file không luôn khôi phục được. Cleanup cần phản ánh semantics thật của thao tác.

## 13. Finalizer và destructor: các giới hạn quan trọng

Destructor/finalizer có thể hữu ích cho việc thu hồi resource trong những tình huống explicit cleanup bị bỏ sót, nhưng có các giới hạn:

- Thời điểm gọi có thể không xác định.
- Thứ tự giữa các object không phải lúc nào cũng được bảo đảm.
- Finalizer có thể chạy trên thread đặc biệt.
- Runtime shutdown có thể không gọi finalizer.
- Finalizer có thể làm object sống lại hoặc tạo reference mới tùy runtime.
- Một finalizer chậm có thể ảnh hưởng hàng đợi finalization.
- Resource bên ngoài có thể đã hết hạn trước khi finalizer chạy.

### 13.1. Không dùng finalizer cho correctness-critical work

Không nên dựa vào finalizer để:

- Commit giao dịch.
- Ghi dữ liệu quan trọng.
- Gửi payment hoặc notification.
- Release lease đúng hạn.
- Đóng listener cần shutdown có thứ tự.
- Xác nhận job đã hoàn tất.

Những việc này cần explicit operation hoặc protocol có trạng thái xác nhận.

### 13.2. Destructor và finalizer không phải một khái niệm portable

Một số hệ thống có deterministic destructor; một số có finalizer gắn với GC; một số có cả hai. Không nên suy semantics của một ngôn ngữ hoặc runtime từ tên gọi. Hãy xem guarantee về thời điểm, thread, exception và process exit của nền tảng thực tế.

## 14. Process exit handler và runtime shutdown hook

Một số runtime cung cấp callback khi process hoặc runtime shutdown theo đường kết thúc bình thường. Hook có thể dùng để:

- Ngừng background service.
- Flush log.
- Đóng listener.
- Dừng worker.
- Ghi thống kê cuối.
- Giải phóng tài nguyên process-level.

Nhưng hook thường chỉ áp dụng cho một tập kiểu exit nhất định.

Có thể không chạy khi:

- Process bị kill cưỡng bức.
- Runtime abort/fail-fast.
- Process crash nghiêm trọng.
- OOM killer terminate process.
- Host mất điện hoặc reset.
- Một đường exit bỏ qua runtime shutdown sequence.

Không nên đặt bảo đảm dữ liệu quan trọng duy nhất trong process exit handler.

## 15. Signal và termination request

Một số hệ điều hành gửi signal hoặc termination notification để yêu cầu process dừng. Một số runtime chuyển tín hiệu đó thành callback hoặc cancellation event; một số signal handler có giới hạn rất nghiêm ngặt về thao tác được phép.

### 15.1. Signal handler phải tối giản

Trong môi trường có async-signal-safety rules, handler không nên:

- Gọi logging framework phức tạp.
- Cấp phát memory tùy tiện.
- Lấy mutex có thể đang bị giữ.
- Gọi API không async-signal-safe.
- Thực hiện network I/O hoặc cleanup dài.

Một pattern phổ biến là handler chỉ ghi nhận cờ hoặc gửi tín hiệu tới control loop bằng cơ chế an toàn; phần shutdown thực sự được thực hiện ở context bình thường của chương trình.

Cơ chế cụ thể tùy hệ điều hành và runtime. Không phải mọi callback được gọi khi nhận termination signal đều có cùng giới hạn.

### 15.2. Grace period và force kill

Orchestrator hoặc service manager có thể gửi yêu cầu shutdown, chờ một khoảng thời gian rồi terminate cưỡng bức nếu process chưa thoát.

Ứng dụng cần biết deadline này và đặt internal cleanup deadline ngắn hơn một chút để còn thời gian hoàn tất và exit. Nếu cleanup kéo dài quá thời gian cho phép, process có thể bị kill trước khi hoàn tất.

## 16. Graceful shutdown

**Graceful shutdown (dừng có kiểm soát)** là quy trình cho phép ứng dụng kết thúc công việc đang xử lý, ngừng nhận công việc mới và dọn dẹp tài nguyên theo thứ tự.

Một trình tự điển hình:

1. Chuyển state sang STOPPING.
2. Ngừng nhận request/job mới.
3. Trả trạng thái not-ready hoặc deregister khỏi routing.
4. Drain request đang xử lý trong giới hạn thời gian.
5. Hủy hoặc trì hoãn công việc nền không thiết yếu.
6. Dừng worker và scheduler.
7. Flush/close dependency và resource.
8. Flush telemetry cần thiết.
9. Ghi trạng thái cuối và exit.

~~~mermaid
flowchart TD
    A["RUNNING"] --> B["STOPPING"]
    B --> C["Stop admission / mark not-ready"]
    C --> D["Drain in-flight work"]
    D --> E["Cancel remaining work at deadline"]
    E --> F["Close workers and dependencies"]
    F --> G["Flush critical state"]
    G --> H["CLOSED"]
~~~

### 16.1. Readiness và liveness

Trong service được điều phối, readiness thường cho biết instance có nên nhận traffic mới hay không; liveness thường cho biết process còn hoạt động theo tiêu chí kiểm tra.

Khi shutdown:

- Có thể chuyển readiness sang false trước khi drain.
- Không nhất thiết làm liveness fail ngay lập tức.
- Cần tránh nhận request mới trong thời gian deregistration lan truyền.
- Phải tính độ trễ của load balancer/service discovery.

Tên probe và semantics phụ thuộc nền tảng triển khai.

### 16.2. Drain không có nghĩa chờ vô hạn

Một request có thể bị treo vì dependency. Shutdown cần:

- Deadline tổng.
- Deadline theo operation.
- Cancellation policy.
- Cách xử lý request còn dang dở.
- Quy tắc trả hoặc requeue job.

Chờ vô hạn làm process không bao giờ shutdown; force kill có thể xảy ra và bỏ qua cleanup còn lại.

## 17. Cancellation và cleanup

Cancellation yêu cầu một operation dừng. Nó không tự động giải phóng mọi resource.

Khi nhận cancellation:

- Ngừng tạo task con mới.
- Truyền cancellation xuống dependency.
- Không bắt đầu side effect mới nếu không cần.
- Đợi operation con dừng trong giới hạn.
- Release resource đã acquire.
- Ghi nhận công việc đã hoàn thành tới đâu.

Một task có thể không phản ứng với cancellation nếu đang ở đoạn blocking không hỗ trợ cancel hoặc code không kiểm tra token/cờ dừng.

### 17.1. Cancellation là một đường thoát

Mọi operation giữ resource cần xem cancellation như một đường kết thúc có thể xảy ra tại nhiều điểm. Nếu cancellation đến sau acquire nhưng trước khi operation hoàn tất, cleanup vẫn phải release phần resource đã sở hữu.

### 17.2. Không che cancellation bằng catch-all

Nếu cleanup bắt mọi exception rồi tiếp tục như không có gì, cancellation có thể bị nuốt và task tiếp tục chạy ngoài ý muốn. Cần phân biệt cancellation với lỗi thông thường và giữ nguyên semantics của caller.

## 18. Thread và worker shutdown

Một worker pool có thể có nhiều thread/task đang xử lý. Dừng pool cần:

- Ngừng enqueue công việc mới.
- Xác định job đang chạy.
- Drain job đã nhận hoặc requeue theo contract.
- Gửi stop request tới worker.
- Chờ worker dừng trong deadline.
- Release queue, lock và resource pool.

### 18.1. Join và timeout

Join/wait cho worker kết thúc giúp xác nhận thread đã dừng trước khi giải phóng resource mà thread đó dùng.

Không nên:

- Giải phóng shared object trong khi worker còn truy cập.
- Join vô hạn nếu worker có thể bị kẹt.
- Giữ lock mà worker cần để kết thúc trong lúc chờ join.
- Giả định stop flag đồng nghĩa worker đã dừng.

Nếu hết deadline, cần policy: terminate process, bỏ component, giữ resource cho tới process exit hoặc đánh dấu shutdown incomplete.

### 18.2. Thread không thể luôn bị dừng an toàn từ bên ngoài

Forcefully terminating một thread đang chạy có thể để lại lock, invariant hoặc shared state ở trạng thái hỏng. Nhiều runtime không cung cấp safe thread kill. Nên dùng cooperative cancellation và process boundary cho công việc không thể tin cậy.

## 19. Async cleanup và resource cần await

Một số resource cần thao tác đóng bất đồng bộ:

- Network stream có shutdown handshake.
- Database client cần flush/close session.
- Message consumer cần acknowledge hoặc release lease.
- Storage client cần hoàn tất upload multipart.
- Worker cần chờ task con kết thúc.

Explicit async cleanup cần được await hoặc theo dõi tới khi hoàn tất. Nếu gọi cleanup rồi bỏ qua future/promise, process có thể exit trước khi operation kết thúc.

### 19.1. Deadline cho async cleanup

Một shutdown coordinator có thể:

- Tạo deadline chung.
- Phân bổ budget cho từng nhóm resource.
- Chạy song song những bước độc lập.
- Thu thập kết quả và lỗi.
- Cancel bước quá hạn nếu semantics cho phép.
- Ghi rõ cleanup nào chưa hoàn tất.

Không nên dùng timeout rồi giả định operation đã dừng; cancellation và completion cần được xác nhận.

## 20. Flush, close và durability

Ba thao tác thường bị nhầm:

- **Flush:** đẩy dữ liệu từ buffer của tầng hiện tại sang tầng tiếp theo.
- **Close:** kết thúc handle/session và giải phóng resource liên quan.
- **Durability:** dữ liệu vẫn tồn tại sau crash hoặc mất điện theo guarantee của storage system.

Flush vào kernel hoặc library buffer không nhất thiết đồng nghĩa dữ liệu đã được ghi bền vững lên thiết bị. Durability có thể cần fsync, transaction commit, replication acknowledgment hoặc cơ chế riêng của storage.

### 20.1. Log và telemetry

Khi shutdown:

- Dừng tạo log mới ở các component đã đóng.
- Flush buffer theo deadline.
- Đóng exporter và file handle theo thứ tự.
- Có fallback khi backend không reachable.

Không nên để logger bị shutdown trước khi các component khác còn cần ghi cleanup error.

### 20.2. File và dữ liệu quan trọng

Nếu dữ liệu cần tồn tại sau crash, hãy dùng protocol ghi an toàn:

- Write temporary file.
- Flush theo guarantee cần thiết.
- Atomic rename/replace khi nền tảng hỗ trợ.
- Đồng bộ directory metadata nếu cần.
- Ghi checkpoint hoặc journal.

Chỉ gọi close trong finalizer không bảo đảm file đã bền vững.

## 21. Database transaction và external side effect

Cleanup không thể tự đảo ngược mọi side effect. Một transaction database có thể rollback khi connection đóng bất thường theo semantics của database, nhưng side effect đã gửi tới API ngoài có thể không được rollback.

Nên:

- Commit rõ ràng khi operation thành công.
- Rollback rõ ràng khi thất bại.
- Dùng idempotency key cho operation có thể retry.
- Ghi trạng thái operation để reconciliation.
- Dùng outbox/inbox hoặc workflow bền vững khi cần phối hợp nhiều hệ thống.
- Không xem connection close là bằng chứng transaction đã commit đúng ý.

### 21.1. Compensation thay vì giả định rollback

Trong hệ thống phân tán, một số side effect không thể rollback vật lý. Có thể cần một **compensating action** để đưa business state về trạng thái chấp nhận được, ví dụ hủy reservation đã tạo hoặc phát lệnh hoàn tiền theo workflow riêng.

Compensation là một operation mới, có thể thất bại và cần retry/idempotence; nó không phải phép undo tức thời.

## 22. Cleanup khi crash, abort hoặc fail-fast

Khi runtime phát hiện memory corruption nghiêm trọng, invariant không thể phục hồi hoặc fatal error, nó có thể chọn fail-fast để dừng process.

Trong trường hợp đó:

- Cleanup hook có thể không chạy.
- Heap hoặc lock state có thể không còn đáng tin.
- Logger có thể không hoạt động.
- Thread khác có thể giữ lock.
- Cấp phát memory mới có thể thất bại.

Cố chạy cleanup phức tạp trong trạng thái process đã hỏng có thể làm lỗi nặng hơn hoặc treo vô hạn.

### 22.1. Crash handler phải có mục tiêu hẹp

Crash handler, nếu nền tảng hỗ trợ, nên tập trung vào thao tác an toàn và tối thiểu như lưu crash metadata/dump theo cơ chế được hỗ trợ rồi kết thúc. Không nên cố thực hiện toàn bộ graceful shutdown trong crash handler.

## 23. Cleanup khi OOM hoặc resource exhaustion

Khi process gần hết memory hoặc tài nguyên, cleanup có thể cần memory, lock, thread hoặc I/O mà hệ thống không còn cấp được.

Ví dụ:

- Logger cần allocate để tạo error record.
- Cleanup cần mở connection mới.
- Handler chờ lock đang bị thread khác giữ.
- GC finalizer queue bị backlog.
- Temporary file không thể ghi metadata đóng.

Biện pháp:

- Giữ reserve nhỏ cho control path nếu nền tảng hỗ trợ.
- Cleanup theo thao tác ít cấp phát.
- Không tạo thêm task không giới hạn.
- Có hard timeout.
- Đóng resource trực tiếp bằng handle đã có.
- Ghi metric/event tối thiểu qua đường riêng nếu có.

Không thể bảo đảm cleanup hoàn chỉnh trong mọi trường hợp exhaustion. Correctness cần dựa vào protocol bền vững và recovery.

## 24. Forced termination và những gì hệ điều hành làm

Khi process bị terminate, operating system thường thu hồi tài nguyên gắn với process như:

- Virtual memory mappings.
- File descriptors/handles.
- Socket ownership.
- Process/thread scheduling state.
- Một số kernel object có lifetime theo handle.

Nhưng việc thu hồi ở cấp OS không tương đương application cleanup.

OS không thể tự biết:

- Transaction nghiệp vụ nào cần commit.
- Temporary file nào nên xóa.
- Job nào cần requeue.
- Subscription nào cần thông báo.
- Lease nào cần release ngay.
- Message nào đã xử lý nhưng chưa acknowledge.
- Dữ liệu nào đang nằm trong user-space buffer.

Một số resource ngoài process có thể tự timeout/expire, nhưng thời gian và semantics phụ thuộc dịch vụ. Không nên giả định chúng được giải phóng ngay khi client process biến mất.

## 25. Lease, lock và distributed resource

Một process chết bất ngờ có thể để lại trạng thái bên ngoài:

- Distributed lock.
- Lease.
- Job reservation.
- Message visibility timeout.
- Leader election record.
- Temporary cloud resource.

Explicit cleanup có thể release chúng khi shutdown bình thường. Nhưng crash có thể bỏ qua release.

Các cơ chế recovery:

- Lease có expiration.
- Heartbeat/renewal.
- Fencing token để ngăn owner cũ tiếp tục ghi.
- Lock timeout.
- Reconciliation job.
- Idempotent release.
- Ownership record có TTL.

Không nên dựa duy nhất vào process exit hook để nhả distributed lock. Nếu process mất điện, hook không có cơ hội chạy.

## 26. Temporary file và artifact cleanup

Temporary file có thể bị bỏ lại khi:

- Process crash.
- Upload bị hủy.
- Worker bị kill.
- Cleanup thất bại.
- Host reboot.

Nên:

- Dùng tên/namespace có ownership.
- Lưu metadata đủ để nhận diện file stale.
- Có TTL hoặc cleanup job định kỳ.
- Không xóa file chỉ dựa vào tuổi nếu nó có thể đang được dùng.
- Dùng lock/lease hoặc ownership marker.
- Đặt quota để temp data không lấp đầy disk.
- Dọn sau recovery theo trạng thái operation.

Temp cleanup nên có thể chạy lại và tránh xóa nhầm dữ liệu hợp lệ.

## 27. Process exit và thứ tự shutdown hook

Một runtime có thể cung cấp nhiều loại handler:

- Handler theo thứ tự đăng ký.
- Handler theo thứ tự ngược đăng ký.
- Callback theo priority.
- Component lifecycle interface.
- Module unload callback.

Không nên giả định thứ tự nếu tài liệu runtime không bảo đảm.

### 27.1. Tránh phụ thuộc vòng giữa các hook

Nếu handler A cần logger, handler B đóng logger, thứ tự B chạy trước A có thể làm log cleanup thất bại. Nếu A cần event loop nhưng hook khác đã dừng event loop, A không thể hoàn tất.

Nên dùng shutdown coordinator duy nhất quản lý dependency order thay vì để mỗi component tự đăng ký hook độc lập và ngầm giả định thứ tự.

### 27.2. Hook không phải nơi khởi tạo công việc mới

Khi process đã vào STOPPING, shutdown hook nên kết thúc công việc đang có. Tạo thread, timer hoặc request mới trong hook có thể kéo dài shutdown hoặc tạo resource không còn ai cleanup.

## 28. Shutdown coordinator và state machine

Một coordinator tập trung có thể quản lý trạng thái:

~~~text
RUNNING
  -> STOPPING
  -> DRAINING
  -> CLEANING
  -> CLOSED

Failure/timeout:
  -> SHUTDOWN_INCOMPLETE
~~~

Coordinator cần:

- Chống shutdown bị gọi lặp.
- Ngừng admission.
- Phân loại critical và best-effort cleanup.
- Tuân theo dependency graph.
- Có deadline tổng và deadline từng component.
- Thu thập lỗi.
- Không block vô hạn.
- Công bố trạng thái cuối.

### 28.1. Critical và best-effort cleanup

**Critical cleanup** cần hoàn tất để giữ correctness hoặc tránh rò rỉ trạng thái quan trọng theo contract. **Best-effort cleanup** cải thiện hygiene nhưng có thể được giao cho recovery job nếu process không còn đủ thời gian.

Ví dụ:

- Dừng nhận job mới và ghi checkpoint có thể là critical.
- Xóa cache tạm có thể best-effort nếu có TTL cleanup.
- Release lease có thể critical nếu có API; nhưng vẫn cần TTL/fencing cho crash path.

Phân loại phải dựa vào semantics thực tế của hệ thống.

## 29. Observability cho cleanup và shutdown

Nên ghi nhận:

- Shutdown requested time.
- Shutdown reason/source.
- State transition.
- Admission stopped time.
- In-flight request/job count.
- Drain duration.
- Per-component cleanup start/end.
- Cleanup success/failure/timeout.
- Remaining worker/thread.
- Resource release result.
- Final exit status.

Metrics hữu ích:

- shutdown_duration_seconds
- cleanup_failures_total
- cleanup_timeouts_total
- inflight_work_at_shutdown
- workers_remaining
- resources_released_total

Event có thể ghi shutdown_started, component_cleanup_failed, drain_deadline_reached và shutdown_completed.

Không nên dựa vào logger duy nhất để ghi mọi cleanup result; logger có thể là một trong các component đang được shutdown. Cần giữ một đường telemetry tối thiểu tới cuối hoặc ghi trạng thái cuối qua supervisor.

## 30. Kiểm thử cleanup và các đường kết thúc

Một bài test chỉ gọi explicit close rồi xác nhận thành công chưa đủ. Cần kiểm tra nhiều đường thoát:

- Return bình thường.
- Exception giữa operation.
- Cancellation.
- Timeout.
- Partial initialization.
- Cleanup function được gọi lặp.
- Hai thread cùng yêu cầu shutdown.
- Cleanup dependency thất bại.
- Shutdown deadline hết.
- Process bị terminate cưỡng bức.
- Process crash/restart.

### 30.1. Kiểm thử graceful shutdown

Xác minh:

- Không nhận công việc mới sau STOPPING.
- Request đang chạy được drain theo deadline.
- Worker kết thúc hoặc được xử lý theo policy.
- Dependency đóng đúng thứ tự.
- Telemetry cần thiết được flush.
- Process exit trong giới hạn thời gian.

### 30.2. Kiểm thử abnormal termination

Có thể mô phỏng crash/kill trong môi trường test để kiểm tra:

- OS resource được thu hồi.
- Lease/lock tự hết hạn hoặc được recovery.
- Job chưa acknowledge được giao lại.
- Transaction có trạng thái xác định.
- Temporary artifact được dọn bởi recovery job.
- Process restart không xử lý trùng side effect.

Không nên kỳ vọng cleanup function của ứng dụng chạy trong forced termination test. Mục tiêu là xác minh recovery path khi cleanup không có cơ hội thực thi.

## 31. Troubleshooting khi resource bị rò rỉ sau shutdown

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| File handle tăng theo thời gian | Thiếu explicit close hoặc cleanup bị bỏ qua | Theo dõi owner và mọi đường thoát |
| Worker còn chạy sau shutdown | Stop signal không được truyền hoặc join timeout | Kiểm tra cancellation, blocked state và deadline |
| Queue còn job sau restart | Job chưa ack hoặc không có recovery policy | Kiểm tra visibility timeout và idempotency |
| Temp file tích lũy | Cleanup chỉ chạy ở normal exit | Thêm TTL và recovery sweeper |
| Transaction ở trạng thái không rõ | Client chết giữa commit/ack | Dùng transaction state và reconciliation |
| Shutdown treo | Cleanup chờ vô hạn hoặc deadlock | Xem dependency graph, lock và timeout |
| Logger không ghi cleanup error | Logger đóng quá sớm hoặc buffer chưa flush | Điều chỉnh shutdown order và fallback channel |
| Finalizer backlog | Dựa vào finalization để release resource | Chuyển sang explicit cleanup |
| Double close hoặc double free | Reentrancy hoặc nhiều owner | Xác định ownership và idempotent state |
| External lease còn tồn tại | Process bị kill trước release | Dùng TTL, heartbeat và fencing |
| Cleanup chỉ chạy ở một số exit | Exit path bỏ qua hook | Xem guarantee từng loại termination |
| Dữ liệu mất sau crash dù đã close | Flush không đồng nghĩa durability | Kiểm tra sync/commit/replication guarantee |

## 32. Những ngộ nhận thường gặp

**“Process kết thúc thì mọi cleanup function đều chạy.”** Không. Forced termination, crash, fail-fast, OOM và mất điện có thể bỏ qua application cleanup.

**“OS giải phóng file handle nên không cần đóng file.”** OS thu hồi handle khi process kết thúc, nhưng explicit close vẫn cần để release đúng thời điểm, flush theo contract và xử lý lỗi.

**“GC sẽ đóng resource khi object không còn dùng.”** Không nên dựa vào GC finalizer cho resource cần release đúng hạn.

**“Destructor và finalizer luôn chạy khi object hết vòng đời.”** Không. Timing, ordering và guarantee phụ thuộc runtime; process exit có thể bỏ qua finalizer.

**“Có finally nghĩa là cleanup luôn hoàn tất.”** Không. finally chỉ có cơ hội chạy trên các đường điều khiển đi qua semantics đó; process termination hoặc fatal failure có thể ngắt nó.

**“Close file đồng nghĩa dữ liệu đã bền vững.”** Không. Flush, close và durability là những guarantee khác nhau.

**“Shutdown hook có thể làm mọi việc còn dang dở.”** Không. Hook bị giới hạn bởi thời gian, dependency, thread state và loại exit.

**“Có thể kill một thread để ép cleanup kết thúc.”** Không an toàn. Thread bị dừng giữa critical section có thể để shared state và lock ở trạng thái hỏng.

**“Cleanup gọi hai lần chỉ là vấn đề nhỏ.”** Không. Double release có thể gây crash hoặc corruption nếu API không idempotent.

**“Cleanup failure có thể bỏ qua vì process sắp thoát.”** Không. Failure có thể để lại transaction, lease hoặc external resource cần recovery.

**“Force kill chỉ khác graceful shutdown ở tốc độ.”** Không. Nó có thể bỏ qua toàn bộ application-level cleanup và để lại trạng thái cần reconciliation.

**“Finalizer là nơi phù hợp để ghi dữ liệu quan trọng.”** Không. Thời điểm và việc thực thi finalizer không đủ chắc chắn cho correctness-critical work.

## 33. Câu hỏi tự kiểm tra

**Tình huống 1.** Một file handle được giữ trong object không còn reachable, nhưng process vẫn chạy. Có thể trông đợi GC đóng file ngay không?

Không. GC quản lý memory; finalizer có thể chạy muộn hoặc không chạy. Cần explicit close/dispose theo ownership contract.

**Tình huống 2.** Service nhận shutdown request, nhưng worker vẫn xử lý job mới. Bước nào cần xảy ra sớm?

Chuyển sang STOPPING và ngừng admission trước khi drain công việc đang chạy. Nếu không, queue có thể tiếp tục tăng trong khi shutdown.

**Tình huống 3.** Process bị forced kill trước khi shutdown hook chạy. Điều gì vẫn được OS xử lý và điều gì cần application recovery?

OS thu hồi tài nguyên gắn với process như memory mapping và handle. Transaction nghiệp vụ, lease, job state và temporary artifact cần protocol hoặc recovery riêng.

**Tình huống 4.** Cleanup của component A cần event loop, nhưng component B dừng event loop trước. Lỗi thiết kế là gì?

Shutdown order không tôn trọng dependency. Cần coordinator và thứ tự cleanup phù hợp, thường đóng component phụ thuộc trước infrastructure mà nó cần.

**Tình huống 5.** Một cleanup function có thể được gọi đồng thời từ hai thread. Cần bảo vệ điều gì?

State transition và release operation phải được đồng bộ; cleanup cần xử lý reentrancy và double release, thường qua state machine/idempotent contract.

**Tình huống 6.** Cleanup async được gọi nhưng future/promise không được await. Rủi ro là gì?

Process có thể exit trước khi cleanup hoàn tất. Cần theo dõi completion và áp dụng deadline/cancellation có kiểm soát.

**Tình huống 7.** Một file đã close nhưng dữ liệu mất sau mất điện. Có thể thiếu guarantee nào?

Durability. Close/flush có thể chỉ đẩy dữ liệu tới tầng buffer tiếp theo; cần cơ chế sync/commit theo guarantee của filesystem hoặc storage.

**Tình huống 8.** Một distributed lease không được release vì worker crash. Làm sao tránh resource bị giữ mãi?

Dùng TTL/lease expiration, heartbeat/renewal, fencing token và reconciliation; không phụ thuộc duy nhất vào cleanup hook.

## Tổng kết

Cleanup có nhiều cấp từ operation, scope và object tới worker, module và toàn process. Explicit close/dispose hoặc scope-bound cleanup cho thời điểm release dễ dự đoán hơn finalizer; shutdown coordinator cần ngừng admission, drain công việc và đóng dependency theo thứ tự. Cleanup phải xét partial initialization, idempotence, reentrancy, lỗi, concurrency và deadline.

Quan trọng nhất, **không có bảo đảm rằng cleanup function sẽ được thực thi trên mọi đường kết thúc**. Crash, forced kill, fail-fast, OOM và mất điện có thể bỏ qua code cleanup. Hệ thống cần dựa vào transaction, durability protocol, lease expiration, idempotency và recovery/reconciliation để giữ correctness khi cleanup không chạy hoặc chỉ hoàn tất một phần.
