# Cleanup tài nguyên khi có exception hoặc cancellation

Một thao tác thường sử dụng nhiều tài nguyên trong suốt vòng đời của nó: kết nối cơ sở dữ liệu, transaction, file, socket, lock, semaphore, temporary file, process con hoặc một tác vụ nền. Khi thao tác kết thúc bình thường, chương trình có thể giải phóng các tài nguyên theo luồng xử lý dự kiến. Nhưng khi có exception, timeout hoặc cancellation, luồng xử lý bị ngắt ở một thời điểm bất kỳ. Nếu tài nguyên không được giải phóng đúng cách, hệ thống có thể rò rỉ connection, giữ lock vô thời hạn, để lại file tạm, giữ transaction mở hoặc tiếp tục chạy công việc sau khi người gọi đã hủy.

**Cleanup** là các hành động kết thúc quyền sở hữu tài nguyên và đưa chúng về trạng thái an toàn sau khi thao tác không còn sử dụng. Cleanup cần được thiết kế cho cả đường thành công và đường thất bại. **Cancellation** là tín hiệu yêu cầu một thao tác đang chạy dừng lại; nó có thể xuất hiện tại một điểm chờ hoặc một điểm hợp tác trong quá trình thực thi. Vì cancellation có thể xảy ra giữa lúc cấp phát và sử dụng tài nguyên, cleanup phải tính đến trạng thái cấp phát một phần và các thao tác đang chờ.

Thiết kế test cho chủ đề này cần trả lời: tài nguyên nào đã được cấp, ai sở hữu nó, khi nào quyền sở hữu kết thúc, cleanup nào phải chạy, thứ tự ra sao, lỗi trong cleanup được xử lý thế nào và bằng chứng nào chứng minh tài nguyên đã thực sự được giải phóng. Test không chỉ xác minh exception đã được ném hoặc request đã bị hủy; cần kiểm tra trạng thái tài nguyên và side effect sau khi quá trình kết thúc.

## 1. Cleanup là gì và vì sao phải kiểm thử?

Cleanup là phần công việc đưa tài nguyên hoặc trạng thái tạm thời về một điều kiện an toàn khi một thao tác hoàn tất, thất bại hoặc bị hủy.

Ví dụ:

- Đóng file sau khi đọc hoặc ghi.
- Trả connection về pool sau khi sử dụng.
- Commit hoặc rollback transaction theo kết quả nghiệp vụ.
- Nhả mutex, semaphore hoặc distributed lock.
- Xóa file tạm và thư mục làm việc.
- Đóng socket và stream.
- Dừng process con và thu hồi pipe.
- Hủy các task con khi task cha bị hủy.
- Gỡ subscription hoặc listener.
- Xóa reservation tạm hoặc giải phóng lease theo contract.

Nếu cleanup không được thực hiện, hậu quả có thể xuất hiện lâu sau request gây lỗi:

- Connection pool cạn dần.
- Worker khác không lấy được lock.
- File tạm tích lũy và làm đầy disk.
- Transaction giữ lock, gây chờ hoặc deadlock.
- Task nền tiếp tục ghi dữ liệu sau khi người dùng đã hủy.
- Socket hoặc process con tồn tại ngoài dự kiến.
- Reservation không được giải phóng, làm giảm tài nguyên khả dụng.

### 1.1. Cleanup không đồng nghĩa với xóa mọi thứ

Mục tiêu cleanup là kết thúc đúng quyền sở hữu và giữ invariant. Không phải tài nguyên nào cũng cần xóa.

Ví dụ:

- Một transaction đã commit thành công thì cleanup chỉ đóng connection; không rollback dữ liệu đã commit.
- Một file đầu ra đã được công bố thành công có thể cần giữ lại.
- Một reservation đã được xác nhận thành booking chính thức không được giải phóng như reservation tạm.
- Một message đã được xử lý và commit có thể cần ACK thay vì đưa lại queue.

Vì vậy, cleanup phải dựa trên trạng thái và contract. Một thao tác cleanup sai có thể phá hủy kết quả hợp lệ hoặc hoàn tác dữ liệu đã được chấp nhận.

### 1.2. Cleanup và recovery khác nhau

| Khái niệm | Mục tiêu | Ví dụ |
|---|---|---|
| Cleanup | Giải phóng tài nguyên hoặc quyền sở hữu tạm thời | Đóng file, nhả lock, đóng connection |
| Rollback | Hoàn tác thay đổi chưa commit trong transaction | Hủy cập nhật trong transaction bị lỗi |
| Recovery | Đưa workflow hoặc dữ liệu về trạng thái có thể tiếp tục hoặc đối soát | Khôi phục job sau crash, đối soát payment |
| Compensation | Tạo một hành động nghiệp vụ bù trừ cho tác động đã commit | Hoàn tiền sau khi bước tiếp theo thất bại |
| Finalization | Hoàn tất trạng thái cuối theo contract | Commit, publish kết quả hoặc ghi audit |

Một quy trình có thể cần cả cleanup và recovery. Ví dụ khi thanh toán qua provider thành công nhưng server lỗi trước khi ghi kết quả nội bộ, đóng connection là cleanup; tra cứu giao dịch provider và cập nhật trạng thái payment là recovery.

## 2. Vòng đời tài nguyên

Một tài nguyên thường có vòng đời:

1. Chưa được cấp phát.
2. Đang được yêu cầu hoặc khởi tạo.
3. Đã được cấp và thuộc quyền sở hữu của một scope.
4. Đang được sử dụng.
5. Đang được giải phóng.
6. Đã giải phóng hoặc đã chuyển quyền sở hữu.

Test nên xác định các chuyển trạng thái hợp lệ và hành vi khi lỗi xảy ra ở mỗi điểm.

### 2.1. Mô hình vòng đời đơn giản

~~~text
UNACQUIRED
    |
    | acquire thành công
    v
ACQUIRED
    |
    | use
    v
IN_USE
    |
    | close / release
    v
RELEASED
~~~

Đường thất bại có thể xuất hiện tại lúc acquire, use hoặc release. Nếu acquire thất bại, tài nguyên chưa được cấp có thể không cần cleanup; nhưng những tài nguyên đã được cấp trước đó vẫn phải được giải phóng.

### 2.2. Xác định owner và scope

Mỗi tài nguyên cần có owner rõ ràng:

- Hàm hoặc method đang chạy.
- Request scope.
- Transaction scope.
- Task hoặc coroutine.
- Worker hoặc process.
- Session hoặc connection.

Owner xác định ai chịu trách nhiệm gọi cleanup và thời điểm quyền sở hữu kết thúc. Nếu ownership không rõ, nhiều thành phần có thể cùng đóng một tài nguyên hoặc không thành phần nào giải phóng.

Ví dụ, một hàm nhận connection do caller truyền vào không nhất thiết sở hữu connection đó. Hàm có thể chỉ mượn connection để chạy query. Nếu hàm tự đóng connection của caller, nó vi phạm contract ownership.

### 2.3. Phân biệt sở hữu và mượn tài nguyên

| Trường hợp | Ai sở hữu? | Hành vi kết thúc |
|---|---|---|
| Hàm tự mở file | Hàm hoặc scope mở file | Hàm đóng file |
| Hàm nhận file handle từ caller | Caller, trừ khi contract chuyển quyền sở hữu | Hàm không tự đóng nếu chỉ mượn |
| Hàm lấy connection từ pool | Scope lấy connection | Trả connection về pool |
| Transaction tạo trong service | Service hoặc transaction scope | Commit hoặc rollback rồi đóng scope |
| Task cha tạo task con | Task group hoặc task cha | Hủy và chờ task con kết thúc theo contract |
| Worker nhận lease | Worker trong thời hạn lease | Gia hạn, nhả hoặc để lease hết hạn theo policy |

Test ownership nên kiểm tra cả hai phía: tài nguyên do hàm sở hữu được giải phóng, còn tài nguyên chỉ được mượn vẫn sử dụng được sau khi hàm kết thúc.

## 3. Exception, cancellation, timeout và process termination

Các dạng kết thúc bất thường không giống nhau.

| Tình huống | Ý nghĩa | Cơ hội cleanup |
|---|---|---|
| Exception | Một thao tác thất bại và luồng điều khiển chuyển sang xử lý lỗi | Thường có thể chạy finally, disposer hoặc context manager |
| Cancellation | Caller hoặc hệ thống yêu cầu thao tác dừng | Cleanup chạy khi cancellation được xử lý và stack được unwind |
| Timeout | Một giới hạn thời gian bị vượt | Có thể kích hoạt cancellation hoặc lỗi timeout |
| Shutdown có kiểm soát | Ứng dụng nhận tín hiệu dừng | Có thời gian dừng task, flush và giải phóng |
| Process crash / kill cưỡng bức | Process kết thúc đột ngột | Không thể dựa vào cleanup trong process |
| Mất máy hoặc mất điện | Hệ thống dừng ngoài luồng điều khiển | Cần cơ chế phục hồi bên ngoài như lease, transaction recovery hoặc reconciliation |

### 3.1. Exception thường được xử lý trong cùng process

Khi exception làm stack unwind, các cơ chế cleanup theo scope có thể được gọi. Tuy nhiên cleanup có thể tự phát sinh exception, bị lỗi do dependency hoặc không hoàn tất vì tài nguyên đã hỏng.

Test cần xác minh:

- Cleanup có được gọi khi thao tác chính ném exception không.
- Tài nguyên đã cấp một phần có được giải phóng không.
- Exception ban đầu có còn được giữ để caller biết nguyên nhân không.
- Cleanup failure có được ghi nhận và không che mất lỗi chính ngoài ý muốn không.

### 3.2. Cancellation thường là hợp tác

Cancellation thường được biểu diễn bằng một tín hiệu mà thao tác phải quan sát hoặc xử lý tại các điểm hợp tác. Một task không nhất thiết dừng ngay tại thời điểm caller yêu cầu hủy.

Ví dụ một tác vụ bất đồng bộ có thể đang:

- Chờ network.
- Đọc file.
- Đợi semaphore.
- Chờ queue.
- Chạy một đoạn tính toán không có điểm kiểm tra cancellation.

Test cần biết cancellation có hiệu lực tại những điểm nào và contract cho phép độ trễ dừng bao lâu.

### 3.3. Process bị kill không bảo đảm chạy cleanup

Nếu process bị terminate cưỡng bức, không nên giả định finally, destructor hoặc callback shutdown sẽ chạy. Tài nguyên bên ngoài process cần cơ chế tự phục hồi:

- Database tự rollback transaction chưa commit khi connection bị mất.
- Lease hết hạn để worker khác có thể nhận việc.
- Temporary file có quy tắc dọn theo tuổi hoặc job metadata.
- Provider hỗ trợ idempotency và trạng thái tra cứu.
- Supervisor phát hiện process chết và khởi động lại worker.

Test cleanup trong process và test recovery sau crash là hai loại test khác nhau.

## 4. Dùng scope để bảo đảm cleanup

Cleanup đáng tin cậy thường được gắn với một scope sở hữu tài nguyên. Khi scope kết thúc, cleanup được gọi dù kết thúc bình thường hay do exception.

Các cơ chế theo ngôn ngữ:

- try/finally.
- Context manager hoặc async context manager.
- try-with-resources.
- using hoặc await using.
- RAII và deterministic destructor theo scope.
- defer hoặc scope guard.
- Task group quản lý vòng đời task con.

Tên và semantics cụ thể khác nhau giữa ngôn ngữ. Điều cần test là contract vòng đời, không phải chỉ sự tồn tại của một cú pháp.

### 4.1. Mẫu try/finally

~~~python
resource = acquire_resource()
try:
    use_resource(resource)
finally:
    release_resource(resource)
~~~

Khối finally được dùng để giải phóng tài nguyên sau khi scope kết thúc, kể cả khi use_resource ném exception. Tuy nhiên nếu acquire_resource thất bại trước khi trả về resource, biến resource chưa có tài nguyên hợp lệ để giải phóng.

### 4.2. Mẫu context manager

~~~python
with open(path, "w", encoding="utf-8") as stream:
    stream.write(content)
~~~

Khi scope kết thúc, context manager đóng stream. Test nên xác minh handle đã đóng sau cả đường thành công và đường exception trong phần thân.

### 4.3. Mẫu try-with-resources

~~~java
try (InputStream input = openInput();
     OutputStream output = openOutput()) {
    copy(input, output);
}
~~~

Các resource được đóng khi rời khỏi scope theo semantics của ngôn ngữ. Với nhiều resource, thứ tự đóng có ý nghĩa và cần được hiểu rõ.

### 4.4. Mẫu async context manager

~~~python
async with open_async_resource() as resource:
    await resource.process()
~~~

Async cleanup có thể cần await để flush, đóng socket hoặc chờ task kết thúc. Vì cleanup cũng có điểm chờ, nó có thể bị ảnh hưởng bởi cancellation tiếp theo hoặc timeout shutdown. Test phải xác minh cleanup bất đồng bộ được hoàn tất theo giới hạn và policy đã định.

## 5. Xử lý cấp phát một phần

Một thao tác có thể cấp phát nhiều tài nguyên theo thứ tự. Nếu bước thứ ba thất bại, hai tài nguyên đầu đã được cấp vẫn phải được giải phóng.

Ví dụ:

1. Mở file input.
2. Tạo file output tạm.
3. Mở connection.
4. Bắt đầu transaction.
5. Xử lý dữ liệu.

Nếu mở connection thất bại ở bước 3, file input và file output tạm vẫn cần cleanup.

### 5.1. Mô hình cấp phát nhiều tài nguyên

~~~text
Acquire input file       -> success
Acquire temp output      -> success
Acquire database         -> failure

Cleanup temp output      -> required
Cleanup input file       -> required
Database cleanup        -> no resource acquired, unless acquire was partial
~~~

### 5.2. Test từng điểm acquire thất bại

Với N tài nguyên được cấp theo thứ tự, tạo lỗi ở từng bước:

- Lỗi trước khi cấp tài nguyên đầu tiên.
- Lỗi trong lúc cấp tài nguyên đầu tiên.
- Lỗi sau khi cấp tài nguyên thứ nhất.
- Lỗi khi cấp tài nguyên thứ hai.
- Lỗi sau khi cấp một số tài nguyên nhưng trước khi bắt đầu công việc chính.

Sau mỗi test, xác minh tất cả tài nguyên đã cấp đều được giải phóng và không có cleanup giả cho tài nguyên chưa được tạo.

### 5.3. Acquire có thể thất bại sau khi tạo side effect

Một API cấp phát có thể tạo tài nguyên bên ngoài rồi timeout trước khi trả handle. Ví dụ server đã tạo cloud object hoặc mở session nhưng client không nhận được response. Caller có thể không biết ID để cleanup.

Thiết kế cần có operation ID, tra cứu trạng thái, TTL hoặc cơ chế reconciliation. Test phải mô phỏng kết quả không rõ và xác minh tài nguyên mồ côi được phát hiện, thu hồi hoặc đưa vào trạng thái chờ xử lý theo contract.

## 6. Thứ tự cleanup

Khi tài nguyên phụ thuộc nhau, thứ tự giải phóng rất quan trọng. Quy tắc thường dùng là giải phóng theo thứ tự ngược với thứ tự cấp phát.

Ví dụ:

1. Mở connection.
2. Bắt đầu transaction.
3. Tạo cursor.
4. Đọc dữ liệu.

Thứ tự kết thúc thường là:

1. Đóng cursor.
2. Commit hoặc rollback transaction.
3. Trả connection về pool.

Không trả connection về pool khi cursor hoặc transaction vẫn đang sử dụng nó.

### 6.1. Bảng phụ thuộc tài nguyên

| Tài nguyên được cấp trước | Tài nguyên phụ thuộc | Thứ tự cleanup |
|---|---|---|
| Connection | Transaction | Kết thúc transaction trước khi trả connection |
| Transaction | Cursor | Đóng cursor trước khi kết thúc transaction |
| Socket | Stream wrapper | Đóng stream wrapper trước hoặc theo contract của wrapper |
| Process | Pipe handle | Đóng pipe, dừng hoặc chờ process theo policy |
| Task group | Task con | Hủy và chờ task con trước khi đóng dependency dùng chung |
| Lock | Critical section | Rời critical section rồi mới nhả lock |
| Temp directory | Temp files | Đóng file handle trước khi xóa file và thư mục |

### 6.2. Cleanup theo thứ tự ngược

Nếu A được cấp trước B, B phụ thuộc vào A, thường cần giải phóng B trước A. Đây là cách giảm nguy cơ tài nguyên phụ thuộc tiếp tục dùng tài nguyên nền đã bị đóng.

Test nên ghi nhận thứ tự release qua spy hoặc event log và xác minh dependency được đóng đúng thứ tự. Không nên chỉ kiểm tra cuối cùng tất cả handle đều báo closed nếu một thứ tự sai có thể gây lỗi hoặc mất dữ liệu.

## 7. Cleanup khi chính cleanup phát sinh exception

Cleanup không phải lúc nào cũng thành công. Đóng file có thể lỗi, flush có thể thất bại, rollback có thể mất kết nối và nhả lock phân tán có thể timeout.

Một lỗi trong cleanup có thể che mất exception ban đầu nếu xử lý không cẩn thận.

Ví dụ:

1. Xử lý file phát sinh lỗi parse.
2. finally gọi flush.
3. flush cũng phát sinh lỗi I/O.
4. Caller chỉ nhìn thấy lỗi flush và mất nguyên nhân parse ban đầu.

### 7.1. Exception chính và exception cleanup

Contract cần xác định:

- Exception nào được xem là lỗi chính.
- Cleanup failure được ghi nhận, đính kèm hay ném thay thế.
- Có tiếp tục cleanup các tài nguyên còn lại khi một cleanup thất bại không.
- Có retry cleanup hay chuyển sang recovery queue không.
- Khi nào lỗi cleanup được nâng thành lỗi vận hành nghiêm trọng.

### 7.2. Tiếp tục giải phóng các tài nguyên còn lại

Giả sử có ba tài nguyên C, B, A cần đóng theo thứ tự C, B, A. Nếu đóng C thất bại, hệ thống vẫn nên cố đóng B và A nếu an toàn.

Test cần tạo lỗi riêng tại từng bước cleanup và xác minh:

- Các cleanup tiếp theo vẫn được thử theo policy.
- Tài nguyên nào đã giải phóng được ghi nhận.
- Tài nguyên nào còn lại được đưa vào retry hoặc recovery.
- Exception ban đầu không bị mất ngoài ý muốn.
- Log có đủ context để điều tra.

### 7.3. Không bỏ qua cleanup exception một cách im lặng

Nuốt mọi exception trong cleanup có thể khiến hệ thống báo thành công dù connection hoặc lock còn tồn tại. Ngược lại, ném lỗi cleanup tùy tiện có thể che lỗi chính hoặc làm caller retry một nghiệp vụ đã commit.

Test phải dựa trên policy: cleanup failure có thể làm thao tác thất bại, tạo cảnh báo, ghi trạng thái degraded hoặc chuyển sang xử lý nền. Expected result cần mô tả rõ.

## 8. Cancellation và cleanup trong tác vụ bất đồng bộ

Cancellation thường xảy ra khi caller không còn cần kết quả, request bị đóng, deadline hết hoặc ứng dụng đang shutdown.

Một task có thể bị hủy khi:

- Đang chờ network hoặc database.
- Đang giữ semaphore hoặc lock.
- Đang xử lý file.
- Đang chờ một task con.
- Đang giữ transaction.
- Đang stream dữ liệu.

### 8.1. Cancellation tại điểm chờ

Trong nhiều runtime bất đồng bộ, cancellation được quan sát tại điểm await hoặc điểm hợp tác. Nếu task đang chạy một đoạn tính toán đồng bộ dài mà không kiểm tra cancellation, nó có thể không dừng kịp.

Test nên xác định:

- Điểm nào có thể nhận cancellation.
- Cancellation có được truyền đến dependency không.
- Task có thoát trong giới hạn thời gian không.
- Cleanup có chạy sau khi cancellation được xử lý không.
- Caller nhận đúng trạng thái cancelled thay vì success giả.

### 8.2. Không nuốt cancellation

Một handler có thể bắt exception tổng quát rồi trả kết quả mặc định, vô tình biến cancellation thành thành công.

Ví dụ không phù hợp:

~~~python
try:
    await perform_operation()
except BaseException:
    return "completed"
~~~

Mẫu này bắt cả tín hiệu điều khiển như cancellation trong một số runtime và không truyền lại. Hành vi có thể khiến caller tưởng tác vụ đã hoàn tất.

Thiết kế đúng cần xử lý cleanup rồi giữ nguyên semantics cancellation theo runtime và contract. Nếu có bắt cancellation để ghi log hoặc giải phóng trạng thái, phải truyền tiếp tín hiệu hoặc kết thúc task ở trạng thái cancelled.

### 8.3. Cleanup bất đồng bộ có thể cần thời gian

Đóng stream, flush buffer, gửi lệnh shutdown cho process hoặc chờ task con có thể cần await. Nếu cancellation mới xuất hiện trong cleanup, hệ thống cần policy:

- Hoàn tất cleanup tối thiểu trong một khoảng thời gian giới hạn.
- Dùng cơ chế bảo vệ cleanup khỏi cancellation lặp nếu runtime hỗ trợ.
- Ghi nhận phần cleanup chưa hoàn tất.
- Chuyển phần còn lại sang supervisor hoặc recovery.

Không nên shield vô hạn mọi cleanup. Một cleanup không có giới hạn có thể làm shutdown treo. Thời hạn và hành vi khi vượt thời hạn cần được quy định.

### 8.4. Cancellation không tự rollback side effect đã commit

Nếu payment đã được commit ở provider hoặc transaction đã commit trong database, cancellation sau đó không thể biến tác động thành chưa từng xảy ra. Hệ thống cần trả hoặc tra cứu trạng thái phù hợp, và có thể cần compensation nếu nghiệp vụ yêu cầu.

Test nên đặt cancellation trước và sau commit để phân biệt:

- Chưa commit: rollback hoặc hủy theo contract.
- Đã commit: giữ kết quả đã commit và báo trạng thái chính xác.
- Kết quả chưa rõ: đối soát trước khi retry hoặc compensation.

## 9. Cleanup cho transaction và connection

Database resource thường gồm connection, transaction, cursor, statement và lock do transaction giữ.

Một transaction cần có kết quả cuối rõ ràng:

- Commit khi toàn bộ thay đổi hợp lệ.
- Rollback khi thao tác thất bại trước commit.
- Không để transaction mở sau khi scope kết thúc.
- Trả connection về pool dù commit hoặc rollback gặp lỗi theo policy.

### 9.1. Mẫu transaction

~~~python
connection = pool.acquire()
try:
    transaction = connection.begin()
    try:
        update_records(connection)
        transaction.commit()
    except Exception:
        transaction.rollback()
        raise
finally:
    pool.release(connection)
~~~

Đây là pseudocode đơn giản. Driver thực tế có thể yêu cầu rollback khi commit thất bại, kiểm tra trạng thái transaction hoặc discard connection không còn an toàn.

### 9.2. Test các đường kết thúc transaction

| Tình huống | Expected |
|---|---|
| Công việc thành công | Commit đúng một lần; connection được trả |
| Exception trước commit | Rollback; không có thay đổi dở dang |
| Cancellation trước commit | Rollback theo contract; connection được trả |
| Commit thành công rồi cancellation | Dữ liệu đã commit vẫn tồn tại; không rollback giả |
| Rollback phát sinh lỗi | Lỗi được ghi nhận; connection hỏng không được tái sử dụng nếu driver yêu cầu loại bỏ |
| Connection mất giữa transaction | Database phục hồi transaction chưa commit; pool không phát connection hỏng |
| Timeout khi lấy connection | Không có connection bị giữ ngoài ý muốn |

### 9.3. Không trả connection hỏng về pool

Một connection gặp lỗi giao thức, timeout hoặc mất đồng bộ có thể không còn an toàn để tái sử dụng. Test cần xác minh pool đánh dấu và loại bỏ connection đó theo contract, thay vì chỉ đếm số lần release.

Oracle có thể là trạng thái connection, pool metrics, số connection khả dụng và khả năng tạo connection mới.

## 10. Cleanup cho lock, semaphore và lease

Lock và semaphore giới hạn quyền truy cập đồng thời. Nếu exception hoặc cancellation xảy ra trong critical section mà lock không được nhả, các thao tác sau có thể chờ vô hạn.

### 10.1. Lock cục bộ

Lock nên được gắn với scope:

~~~python
async with lock:
    await update_shared_state()
~~~

Khi scope kết thúc do exception hoặc cancellation, lock cần được nhả theo semantics của primitive. Test nên xác minh task khác có thể lấy lock sau khi task đầu kết thúc.

### 10.2. Semaphore

Semaphore quản lý số lượng slot đồng thời. Nếu acquire thành công nhưng release bị bỏ sót, capacity giảm dần và hệ thống có thể ngừng nhận việc.

Test:

- Acquire thành công rồi exception trong phần thân.
- Cancellation ngay sau acquire.
- Cancellation trong lúc đang chờ acquire.
- Exception trong cleanup.
- Acquire thất bại hoặc timeout.
- Nhiều lần cleanup không làm tăng counter vượt giới hạn.

### 10.3. Distributed lock và lease

Distributed lock có thể có TTL để tự hết hạn khi owner chết. Nhưng lease hết hạn không bảo đảm worker cũ đã dừng; worker cũ có thể tiếp tục ghi dữ liệu.

Test cần kiểm tra:

- Owner hợp lệ có thể gia hạn lease.
- Owner mất quyền không thể tiếp tục ghi nếu contract yêu cầu fencing.
- Cancellation giải phóng lock hoặc để TTL hết hạn theo policy.
- Lease không bị giải phóng bởi một owner khác.
- Cleanup không xóa lock mới do worker khác đã nhận.

Nếu dùng fencing token, mỗi lần cấp quyền cần token mới và storage phải từ chối token cũ hơn.

## 11. Cleanup cho file, stream và temporary resource

File và stream có thể để lại handle mở, buffer chưa flush hoặc file tạm không được xóa.

Các điểm cần kiểm tra:

- File handle đóng sau success và exception.
- Buffer được flush khi contract yêu cầu.
- File tạm được xóa khi xử lý thất bại.
- File đầu ra chỉ được công bố sau khi ghi hoàn chỉnh nếu dùng atomic rename.
- Nếu rename thất bại, file tạm được xử lý theo policy.
- Hai request không xóa file tạm của nhau.

### 11.1. Ghi file theo kiểu tạm rồi công bố

Một mẫu an toàn:

1. Tạo file tạm trong cùng filesystem hoặc vùng lưu trữ phù hợp.
2. Ghi dữ liệu.
3. Flush và đồng bộ nếu yêu cầu durability.
4. Đóng handle.
5. Rename hoặc publish file tạm thành file đích.
6. Dọn file tạm nếu bước trước thất bại.

Test nên chèn lỗi tại từng bước. Nếu file đích đã được publish, cleanup không được xóa nhầm file hợp lệ.

### 11.2. Temporary directory

Một job có thể tạo thư mục tạm chứa nhiều file. Nếu job bị hủy, cleanup cần đóng các handle trước rồi mới xóa nội dung. Trên một số hệ điều hành, file đang mở không thể xóa hoặc xóa sẽ thất bại.

Test cần xác minh:

- Không còn handle mở.
- Thư mục tạm được xóa hoặc được đánh dấu để dọn sau.
- File đầu ra đã publish vẫn tồn tại.
- Một job không xóa nhầm thư mục của job khác.

## 12. Cleanup cho socket, process và task con

Một thao tác mạng có thể mở socket, stream, pipe và process con. Cleanup phải giải phóng các tài nguyên theo đúng thứ tự và tránh để tiến trình con chạy mồ côi.

### 12.1. Socket và stream

Khi cancellation xảy ra trong lúc đọc hoặc ghi:

- Dừng hoạt động I/O theo contract.
- Đóng stream hoặc socket nếu scope sở hữu.
- Hủy đăng ký callback.
- Không để task khác dùng một socket đã bị đóng.
- Xác định có cần flush dữ liệu đã buffer hay không.

Test có thể dùng fake server để dừng phản hồi ở các điểm khác nhau, rồi xác minh client kết thúc và server không còn session mở.

### 12.2. Process con

Khi task cha bị hủy, process con có thể cần:

1. Nhận tín hiệu dừng mềm.
2. Chờ trong một khoảng thời gian giới hạn.
3. Bị terminate nếu không dừng.
4. Được reap để thu hồi process handle.
5. Đóng stdin, stdout và stderr pipe.

Expected result cần nêu rõ policy shutdown. Không chỉ kiểm tra process cha đã kết thúc; cần xác minh không còn process con hoặc handle ngoài dự kiến.

### 12.3. Task con và structured concurrency

Nếu task cha tạo nhiều task con, task group có thể quản lý vòng đời của chúng. Khi một task con thất bại hoặc task cha bị hủy, các task còn lại được hủy và chờ kết thúc theo contract.

Test cần xác minh:

- Task con không tiếp tục sau khi scope cha kết thúc.
- Exception của task con được truyền về đúng scope.
- Cleanup của từng task con được gọi.
- Một task con cleanup lỗi không khiến các task khác bị bỏ mặc nếu policy yêu cầu tiếp tục.
- Không còn task nền không được quản lý sau test.

## 13. Cleanup phải idempotent và an toàn khi gọi lặp

Trong thực tế, cleanup có thể được gọi từ nhiều nhánh: finally, callback shutdown, timeout handler hoặc recovery worker. Nếu cleanup không an toàn khi gọi lặp, một tài nguyên có thể bị release hai lần hoặc trạng thái bị phá.

Ví dụ:

- Đóng file hai lần có thể được phép hoặc gây lỗi tùy API.
- Release semaphore hai lần có thể làm counter vượt capacity.
- Nhả distributed lock bằng key chung có thể xóa lock của owner mới.
- Xóa file tạm hai lần có thể trả lỗi “not found”.

### 13.1. Xác định semantics gọi lặp

Contract cần xác định:

- Cleanup có thể gọi nhiều lần không?
- Lần thứ hai là no-op, trả kết quả cũ hay báo lỗi?
- Có token owner để xác minh quyền release không?
- Nếu release thành công nhưng response bị mất, retry cleanup có an toàn không?

### 13.2. Test double cleanup

| Tình huống | Expected |
|---|---|
| Release lần đầu | Tài nguyên được giải phóng |
| Release lần hai | No-op hoặc lỗi được định nghĩa, không phá trạng thái |
| Hai handler cùng cleanup | Chỉ một lần release có hiệu lực |
| Owner cũ cleanup sau khi tài nguyên đã được cấp lại | Không giải phóng tài nguyên của owner mới |
| Cleanup timeout sau khi release thành công | Retry không tạo tác động phụ |

Không nên bắt buộc cleanup phải im lặng khi gọi hai lần nếu API quy định lỗi rõ ràng. Điều quan trọng là kết quả không làm sai ownership hoặc invariant.

## 14. Cleanup có giới hạn thời gian

Cleanup vô hạn có thể làm request shutdown, worker termination hoặc application shutdown bị treo.

Các ví dụ:

- Flush buffer chờ network vô hạn.
- Chờ task con không có deadline.
- Chờ lock release qua dịch vụ phân tán.
- Process con không dừng sau tín hiệu mềm.
- Connection close bị treo khi peer không phản hồi.

### 14.1. Cleanup deadline

Một policy có thể quy định:

- Thời gian tối đa cho graceful cleanup.
- Hành động khi vượt deadline.
- Tài nguyên nào có thể terminate cưỡng bức.
- Trạng thái nào phải được ghi để recovery.
- Thông tin nào cần log hoặc metric.

### 14.2. Test timeout trong cleanup

Test cần điều khiển dependency không phản hồi và xác minh:

- Cleanup kết thúc hoặc chuyển sang trạng thái timeout trong giới hạn.
- Caller nhận đúng kết quả.
- Tài nguyên không bị báo đã giải phóng nếu vẫn còn.
- Recovery hoặc supervisor có thể tiếp tục xử lý.
- Các tài nguyên độc lập khác vẫn được cleanup nếu policy yêu cầu.

Timeout không chứng minh tài nguyên bên ngoài đã được đóng. Nếu close request bị timeout, trạng thái có thể chưa rõ và cần tra cứu hoặc lease expiry.

## 15. Thiết kế test matrix cho exception và cancellation

Một ma trận tốt kết hợp điểm phát sinh lỗi với trạng thái tài nguyên.

| Điểm xảy ra lỗi | Tình huống | Oracle chính |
|---|---|---|
| Trước acquire | Exception hoặc cancellation ngay đầu | Không có tài nguyên bị giữ |
| Trong acquire | Provider tạo tài nguyên nhưng trả lỗi/timeout | Phát hiện tài nguyên cấp phát một phần hoặc không rõ |
| Sau acquire thứ nhất | Acquire thứ hai thất bại | Tài nguyên thứ nhất được release |
| Trong use | Exception khi đọc/ghi | Tất cả tài nguyên đã sở hữu được cleanup |
| Trong await | Cancellation tại điểm chờ | Task kết thúc đúng trạng thái, cleanup hoàn tất |
| Trước commit | Exception hoặc cancellation | Rollback theo contract |
| Sau commit | Cancellation trước response | Dữ liệu đã commit được giữ; không rollback giả |
| Trong cleanup | Close/rollback/release phát sinh lỗi | Tiếp tục cleanup còn lại theo policy |
| Cleanup bị timeout | Dependency không phản hồi | Timeout được ghi nhận và recovery có thể tiếp tục |
| Cleanup gọi lặp | Handler thứ hai chạy cleanup | Không release nhầm hoặc làm sai counter |
| Shutdown | Task cha dừng khi có task con | Task con được dừng hoặc được quản lý theo policy |
| Process crash | Không có finally | Recovery bên ngoài xử lý tài nguyên còn sót |

## 16. Test case mẫu: exception sau khi mở file

| Trường | Nội dung |
|---|---|
| Test ID | TC-CLEANUP-FILE-001 |
| Requirement | REQ-RESOURCE-FILE-01 |
| Mục tiêu | File handle được đóng khi xử lý phát sinh exception |
| Tiền điều kiện | File input tồn tại; quyền đọc hợp lệ |
| Đầu vào | Nội dung khiến parser phát sinh lỗi |
| Hành động | Mở file, đọc và kích hoạt exception trong parser |
| Expected result | Exception được truyền theo contract |
| Expected cleanup | File handle được đóng |
| Oracle | Handle state, open-handle counter hoặc wrapper spy |
| Truy vết | Requirement, resource leak risk và test run |

Biến thể cần kiểm tra:

- Lỗi ngay lần đọc đầu tiên.
- Lỗi giữa file.
- Lỗi sau khi parser đã tạo output tạm.
- Cleanup close cũng phát sinh lỗi.
- File được truyền từ caller và hàm chỉ mượn, nên không được tự đóng nếu contract quy định caller sở hữu.

## 17. Test case mẫu: cancellation khi đang giữ semaphore

| Trường | Nội dung |
|---|---|
| Test ID | TC-CLEANUP-CANCEL-002 |
| Requirement | REQ-ASYNC-RESOURCE-02 |
| Mục tiêu | Semaphore được release khi task bị cancel trong critical section |
| Tiền điều kiện | Semaphore capacity = 1; task A đã acquire |
| Đầu vào | Task A bắt đầu xử lý; task B chờ acquire |
| Hành động | Hủy task A tại điểm await trong critical section |
| Expected result | A kết thúc với trạng thái cancelled |
| Expected cleanup | Semaphore được release; B có thể acquire trong giới hạn |
| Oracle | Semaphore permit count, task state và completion signal |
| Truy vết | Requirement, liveness risk và test run |

Test cần xác minh A không tiếp tục thực hiện side effect sau khi cancellation đã được xử lý. Nếu B vẫn chờ vô hạn, cleanup hoặc cancellation propagation có lỗi.

## 18. Test case mẫu: lỗi trong cleanup

| Trường | Nội dung |
|---|---|
| Test ID | TC-CLEANUP-ERROR-003 |
| Requirement | REQ-RESOURCE-CLEANUP-03 |
| Mục tiêu | Một cleanup failure không làm bỏ qua cleanup các tài nguyên độc lập còn lại |
| Tiền điều kiện | Tài nguyên A, B và C đã được cấp; thứ tự release là C, B, A |
| Đầu vào | C.release phát sinh exception; B và A release bình thường |
| Hành động | Kích hoạt lỗi chính trong phần use rồi kết thúc scope |
| Expected result | Lỗi chính và lỗi cleanup được ghi nhận theo policy |
| Expected cleanup | B và A vẫn được release; C được đánh dấu chưa giải phóng hoặc chuyển recovery |
| Oracle | Release call log, resource registry và error report |
| Truy vết | Requirement, cleanup failure risk và test run |

Không được đánh dấu toàn bộ tài nguyên đã giải phóng chỉ vì cleanup routine đã chạy. Cần kiểm tra trạng thái thực tế của từng tài nguyên.

## 19. Test case mẫu: cancellation trước và sau commit

| Trường | TC-CLEANUP-TX-004A | TC-CLEANUP-TX-004B |
|---|---|---|
| Điểm hủy | Trước commit | Sau commit, trước response |
| Initial state | Bản ghi ở trạng thái cũ | Bản ghi đã commit trạng thái mới |
| Expected data | Không có thay đổi chưa commit | Thay đổi đã commit còn tồn tại |
| Transaction | Rollback theo contract | Không rollback giả |
| Response | Cancelled hoặc lỗi theo contract | Trạng thái kết quả đã commit hoặc tra cứu được |
| Oracle | Database state và transaction log | Database state, operation ID và response |

Hai trường hợp này rất quan trọng vì cancellation không thể tự đảo ngược một commit đã hoàn tất.

## 20. Test case mẫu: cấp phát nhiều tài nguyên rồi lỗi

| Trường | Nội dung |
|---|---|
| Test ID | TC-CLEANUP-PARTIAL-005 |
| Requirement | REQ-RESOURCE-OWNERSHIP-04 |
| Mục tiêu | Tài nguyên đã cấp trước lỗi được giải phóng đúng thứ tự |
| Tiền điều kiện | File input mở được; temp output tạo được; database acquire được cấu hình để lỗi |
| Đầu vào | Job yêu cầu input, temp output và connection |
| Hành động | Cho acquire file và temp output thành công; làm acquire connection thất bại |
| Expected result | Job thất bại với nguyên nhân acquire database |
| Expected cleanup | Đóng temp output, đóng input theo thứ tự ngược; không báo đã acquire connection nếu chưa có |
| Oracle | Handle registry, temp directory, pool metrics và error |
| Truy vết | Requirement, partial acquisition risk và test run |

Biến thể nâng cao là provider đã tạo resource bên ngoài nhưng client timeout trước khi nhận handle. Khi đó test cần xác minh reconciliation hoặc TTL dọn tài nguyên mồ côi.

## 21. Test cancellation của task group

Giả sử một task cha chạy ba task con: đọc dữ liệu, xử lý ảnh và ghi metadata. Task xử lý ảnh phát sinh exception. Theo contract structured concurrency, task group có thể hủy các task còn lại và chờ chúng kết thúc.

Test cần:

- Tạo barrier để biết cả ba task đã bắt đầu.
- Cho task xử lý ảnh phát sinh exception.
- Xác minh hai task còn lại nhận cancellation.
- Xác minh file, stream hoặc connection do từng task sở hữu được cleanup.
- Xác minh không task con nào tiếp tục ghi sau khi scope cha kết thúc.
- Xác minh exception được tổng hợp hoặc truyền theo semantics của runtime.

Nếu task con gọi dịch vụ ngoài và side effect đã commit, test phải xác minh trạng thái đó được giữ hoặc đối soát; cancellation không tự đảo ngược side effect.

## 22. Test shutdown và process crash

Shutdown có kiểm soát và process crash cần bộ test riêng.

### 22.1. Graceful shutdown

Một ứng dụng có thể:

1. Ngừng nhận công việc mới.
2. Yêu cầu task đang chạy hoàn tất hoặc hủy.
3. Chờ task trong thời hạn.
4. Flush dữ liệu và đóng tài nguyên.
5. Ghi trạng thái cuối.
6. Thoát.

Test cần xác minh task mới không được nhận sau điểm dừng, task đang chạy được xử lý theo policy và resource được cleanup trong deadline.

### 22.2. Forced termination

Khi process bị kill, cleanup trong process có thể không chạy. Test cần xác minh cơ chế bên ngoài:

- Transaction chưa commit được rollback.
- Lease hết hạn hoặc được thu hồi.
- Job đang chạy có thể được claim lại.
- Tài nguyên tạm được phát hiện và dọn.
- Operation ID cho phép tra cứu side effect đã commit.
- Retry không tạo tác động nghiệp vụ trùng.

Không dùng test forced termination để khẳng định finally đã chạy. Mục tiêu là kiểm tra khả năng phục hồi khi cleanup không có cơ hội thực thi.

## 23. Oracle và bằng chứng cleanup

Một test cleanup đáng tin cậy cần quan sát trạng thái thực tế, không chỉ xác nhận method cleanup đã được gọi.

Các loại bằng chứng:

| Tài nguyên | Bằng chứng phù hợp |
|---|---|
| File | Handle closed, file tạm được xóa hoặc giữ theo policy |
| Connection | Connection trả về pool hoặc bị loại bỏ; pool capacity phục hồi |
| Transaction | Commit/rollback state; không còn transaction mở |
| Lock | Owner đã nhả; worker khác lấy được lock |
| Semaphore | Permit count trở về giá trị mong đợi |
| Lease | Owner, expiry và fencing token đúng |
| Socket | Connection đóng hoặc trạng thái peer được xác định |
| Process | Process con đã dừng và handle được thu hồi |
| Task | Task kết thúc; không còn task nền ngoài scope |
| Temp resource | Registry và filesystem không còn tài nguyên mồ côi ngoài policy |
| Message | ACK, retry hoặc dead-letter state đúng |

### 23.1. Đếm tài nguyên trước và sau

Một cách kiểm tra là ghi baseline trước test rồi so sánh sau cleanup:

~~~text
Baseline open connections: 12
Sau khi bắt đầu test:       13
Sau exception và cleanup:  12
Expected delta:              0
~~~

Chỉ số cần được lấy từ nguồn có thẩm quyền và phải tính đến connection pool hoặc tài nguyên nền có thể thay đổi hợp lệ.

### 23.2. Không kiểm tra cleanup quá sớm

Một số cleanup là bất đồng bộ. Ngay sau khi task bị cancel, file hoặc socket có thể chưa đóng xong. Test cần chờ điều kiện hoàn tất bằng signal hoặc polling có giới hạn, thay vì sleep cố định.

Nếu cleanup vượt deadline, test cần báo đúng trạng thái timeout và bằng chứng tài nguyên còn tồn tại; không tiếp tục chờ vô hạn.

## 24. Kiểm thử tính ổn định và không rò rỉ qua nhiều lần lặp

Một lần chạy có thể không phát hiện leak. Rò rỉ thường tích lũy qua nhiều lần exception hoặc cancellation.

Có thể chạy một vòng lặp:

1. Ghi baseline resource count.
2. Bắt đầu thao tác.
3. Kích hoạt exception hoặc cancellation ở một điểm đã chọn.
4. Chờ cleanup hoàn tất.
5. Đo resource count.
6. Lặp lại với cùng fixture hoặc fixture mới.
7. So sánh xu hướng với baseline.

Các chỉ số:

- Open connection count.
- Open file descriptor hoặc handle count.
- Số task đang chạy.
- Số process con.
- Semaphore permit count.
- Số lock hoặc lease còn hiệu lực.
- Số file tạm.
- Bộ nhớ và buffer giữ lại nếu có liên quan.

Test lặp cần có giới hạn tài nguyên và cleanup fixture rõ ràng để không tự tạo leak trong test harness.

## 25. Traceability cho cleanup và recovery

Mỗi test nên nối được:

~~~text
Requirement
  -> Resource ownership rule
  -> Failure / cancellation point
  -> Expected cleanup action
  -> Expected final resource state
  -> Test case
  -> Evidence
  -> Regression finding
~~~

Ví dụ:

~~~text
REQ-DB-RESOURCE-01
  -> Service sở hữu connection lấy từ pool
  -> Query phát sinh exception
  -> Transaction rollback, connection trả pool
  -> Không còn transaction mở; pool capacity phục hồi
  -> TC-CLEANUP-DB-001
  -> Pool metrics + transaction state + test trace
~~~

Traceability giúp xác định test nào cần cập nhật khi ownership, cancellation policy hoặc thời hạn cleanup thay đổi.

## 26. Những sai lầm thường gặp

- **Chỉ cleanup trên đường thành công:** exception làm tài nguyên bị giữ lại.
- **Chỉ test method release được gọi:** không chứng minh tài nguyên thực sự đã được giải phóng.
- **Không xử lý cấp phát một phần:** tài nguyên đã acquire trước lỗi bị bỏ quên.
- **Đóng tài nguyên do caller sở hữu:** vi phạm ownership contract.
- **Cleanup sai thứ tự:** tài nguyên phụ thuộc vẫn đang sử dụng tài nguyên nền đã đóng.
- **Một cleanup lỗi làm bỏ qua các cleanup khác:** tạo thêm resource leak.
- **Nuốt cleanup exception:** che giấu trạng thái tài nguyên chưa được giải phóng.
- **Cleanup failure che exception chính:** mất nguyên nhân ban đầu.
- **Nuốt cancellation:** caller tưởng task đã thành công hoặc task tiếp tục chạy ngoài ý muốn.
- **Cleanup bất đồng bộ không có deadline:** shutdown có thể treo vô hạn.
- **Giả định process kill vẫn chạy finally:** bỏ qua recovery bên ngoài process.
- **Rollback sau commit:** cố hoàn tác một thay đổi đã được xác nhận.
- **Release lock không kiểm tra owner:** có thể nhả lock của worker khác.
- **Release semaphore hai lần:** counter vượt capacity.
- **Chỉ test một lần:** bỏ sót leak tích lũy.
- **Dùng sleep để đợi cleanup:** test không ổn định và có thể bỏ sót timeout.
- **Không kiểm tra side effect ngoài database:** event, payment hoặc process con vẫn tiếp tục sau cancellation.

## 27. Checklist review thiết kế test

| Nhóm | Câu hỏi |
|---|---|
| Ownership | Ai sở hữu tài nguyên và ai chịu trách nhiệm cleanup? |
| Borrowing | Tài nguyên được mượn có bị đóng nhầm không? |
| Lifecycle | Các trạng thái acquire, use, release đã được mô tả chưa? |
| Partial acquire | Lỗi ở từng bước cấp phát có được kiểm tra không? |
| Exception | Exception trong phần use có kích hoạt cleanup không? |
| Cancellation | Cancellation tại từng điểm chờ có được xử lý đúng không? |
| Propagation | Cancellation có bị nuốt hoặc biến thành success giả không? |
| Ordering | Cleanup có theo thứ tự phụ thuộc phù hợp không? |
| Cleanup failure | Một cleanup lỗi có làm bỏ qua các cleanup còn lại không? |
| Primary error | Exception ban đầu có được giữ và truy vết không? |
| Idempotency | Cleanup gọi lặp có an toàn theo contract không? |
| Deadline | Cleanup có giới hạn thời gian và policy khi timeout không? |
| Transaction | Commit, rollback và connection release có đúng không? |
| External effects | Side effect đã commit có được giữ hoặc đối soát đúng không? |
| Process crash | Recovery có xử lý tài nguyên khi finally không chạy không? |
| Oracle | Có đo trạng thái thực tế của tài nguyên không? |
| Repetition | Có kiểm tra leak tích lũy qua nhiều lần chạy không? |
| Traceability | Test có liên kết requirement, risk, failure point và evidence không? |

## 28. Quy trình thực hành

Khi thiết kế test cho cleanup tài nguyên khi có exception hoặc cancellation:

1. Liệt kê tài nguyên mà thao tác sử dụng và xác định owner của từng tài nguyên.
2. Mô tả vòng đời acquire, use, release và các dependency giữa tài nguyên.
3. Xác định điểm có thể phát sinh exception, timeout, cancellation hoặc process termination.
4. Xác định trạng thái tài nguyên nếu lỗi xảy ra tại từng điểm.
5. Viết expected cleanup action và thứ tự release.
6. Quy định cách xử lý khi cleanup tự thất bại hoặc vượt deadline.
7. Phân biệt rollback trước commit với trạng thái đã commit.
8. Tạo test cho success, exception, cancellation và cấp phát một phần.
9. Chèn lỗi có kiểm soát tại từng điểm acquire, use, commit và release.
10. Xác minh resource state bằng oracle độc lập, không chỉ đếm lời gọi cleanup.
11. Kiểm tra task con, process, message và side effect ngoài database.
12. Lặp lại test để phát hiện leak tích lũy.
13. Mô phỏng process crash riêng để xác minh recovery bên ngoài process.
14. Liên kết test với requirement, ownership rule, risk và bằng chứng.

Cleanup đúng giúp thao tác kết thúc mà không để lại tài nguyên hoặc quyền sở hữu ngoài ý muốn. Exception và cancellation làm lộ rõ những điểm mà luồng thành công thường che khuất: cấp phát một phần, cleanup theo thứ tự, lỗi trong chính cleanup, transaction đã commit hay chưa và task con có còn chạy hay không. Một bộ test có giá trị cần tạo lỗi tại các điểm đó, kiểm tra trạng thái tài nguyên thực tế và phân biệt cleanup với recovery. Khi ownership, expected final state và bằng chứng được mô tả rõ, nhóm có thể phát hiện resource leak, lock bị giữ, transaction dở dang và side effect tiếp tục sau cancellation một cách có thể tái hiện và truy vết.
