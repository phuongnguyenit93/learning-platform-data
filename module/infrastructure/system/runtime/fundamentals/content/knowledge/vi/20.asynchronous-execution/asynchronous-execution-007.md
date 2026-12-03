# Lan truyền lỗi và bảo đảm dọn dẹp qua ranh giới bất đồng bộ

Trong một luồng xử lý đồng bộ, lỗi thường được trả về hoặc được ném lên caller đang chờ. Với xử lý bất đồng bộ, thao tác có thể hoàn tất sau khi hàm đăng ký đã trả về, callback có thể chạy trên worker khác, future có thể được tiêu thụ ở một thời điểm khác, hoặc thông điệp có thể đi qua queue tới một tiến trình khác. Vì vậy, lỗi không tự động đi theo call stack ban đầu. Runtime và ứng dụng cần một cơ chế rõ ràng để **ghi nhận, chuyển tiếp, xử lý lỗi và dọn dẹp tài nguyên**.

Một lỗi khác cũng thường xuất hiện: tài nguyên được tạo ở bước đầu nhưng thao tác thất bại hoặc bị hủy ở bước sau. Nếu cleanup chỉ nằm ở đường thành công, buffer, file handle, connection, permit hoặc operation context có thể bị giữ lại. Ngược lại, nếu nhiều nhánh cùng cleanup mà không phối hợp, tài nguyên có thể bị đóng hoặc giải phóng hai lần.

Bài học thuộc chương **Bất đồng bộ** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho callback, future/promise, task, event loop, worker pool, queue, I/O và giao tiếp giữa tiến trình/dịch vụ; primitive cụ thể tùy nền tảng.

## 1. Vì sao lỗi khó lan truyền qua ranh giới bất đồng bộ?

Trong lời gọi đồng bộ, caller thường vẫn nằm trên call stack cho tới khi callee trả kết quả. Nếu callee thất bại, lỗi có thể được trả trực tiếp hoặc truyền lên các tầng gọi.

Với thao tác bất đồng bộ:

1. Caller đăng ký công việc.
2. Hàm đăng ký trả về trước khi công việc hoàn tất.
3. Caller tiếp tục xử lý việc khác.
4. Công việc thất bại ở thời điểm sau đó.
5. Lỗi cần được chuyển qua callback, future, completion record, task result hoặc error channel.

Call stack ban đầu có thể đã kết thúc. Nếu runtime không có một kênh lỗi rõ ràng, lỗi có thể bị bỏ quên, chỉ xuất hiện trong log hoặc bị gắn nhầm với request khác.

Ví dụ:

```text
request_handler():
    submit_async(read_file, callback)
    return SUCCESS

callback(result):
    if result.failed:
        handle_error(result.error)
```

Giá trị SUCCESS ở hàm đăng ký chỉ có thể có nghĩa là thao tác đã được tiếp nhận. Nó không chứng minh lần đọc tệp sau đó thành công.

## 2. Phân biệt lỗi đăng ký, lỗi thực thi và lỗi xử lý completion

Một operation bất đồng bộ có thể thất bại ở nhiều thời điểm:

| Nhóm lỗi | Xảy ra khi nào? | Ví dụ | Nơi thường xử lý |
| --- | --- | --- | --- |
| Submit/registration error | Không thể đăng ký công việc | Handle không hợp lệ, queue đầy, thiếu tài nguyên | Caller ngay tại bước submit |
| Execution error | Công việc đã được tiếp nhận nhưng thất bại khi thực hiện | Mất kết nối, lỗi đọc, thiết bị báo lỗi | Completion handler/future/task result |
| Completion-dispatch error | Không thể chuyển hoặc chạy handler | Executor đã shutdown, callback queue lỗi | Runtime/executor hoặc error channel dự phòng |
| Cleanup error | Dọn dẹp tài nguyên thất bại | Đóng file/socket lỗi, flush thất bại | Cleanup owner hoặc error aggregator |
| Reporting error | Không thể ghi log/gửi lỗi tới nơi giám sát | Log sink hoặc telemetry backend lỗi | Error-reporting subsystem |

Không nên gộp tất cả thành một trạng thái “async failed”. Mỗi nhóm có thời điểm, owner và khả năng retry khác nhau.

### 2.1. Submit thất bại có thể không có completion

Nếu API trả về rằng submit thất bại ngay, có thể không có operation nào được tạo và không có callback/completion record nào được phát. Caller phải xử lý lỗi tại chỗ.

Ngược lại, nếu submit thành công rồi thao tác thất bại, lỗi thường được chuyển qua completion. Không được chờ một callback thất bại cho trường hợp mà API đã nói rõ rằng đăng ký không thành công.

## 3. Lỗi phải có owner

Mỗi lỗi cần một thành phần chịu trách nhiệm quyết định việc tiếp theo:

- Chuyển lỗi cho caller.
- Retry theo chính sách.
- Chuyển thành kết quả nghiệp vụ có thể xử lý.
- Ghi nhận và kết thúc operation.
- Đánh dấu request thất bại.
- Báo lỗi tới giám sát nếu không còn caller nào nhận.

Nếu không xác định owner, lỗi dễ bị xử lý hai lần hoặc không được xử lý lần nào.

### 3.1. Error ownership qua nhiều tầng

Ví dụ một request tạo ba operation:

```text
API request
  -> orchestration task
      -> profile operation
      -> inventory operation
      -> payment operation
```

Mỗi operation có thể báo lỗi riêng. Orchestration task chịu trách nhiệm tổng hợp kết quả và quyết định request thành công hay thất bại. API layer chịu trách nhiệm chuyển kết quả cuối tới client. Logging/telemetry ghi nhận theo correlation ID nhưng không tự thay thế việc xử lý lỗi.

### 3.2. Xử lý lỗi không đồng nghĩa chỉ ghi log

Ghi log giúp quan sát sự cố nhưng không làm trạng thái operation trở nên đúng. Nếu một transaction thất bại, ứng dụng vẫn phải quyết định rollback, retry, trả lỗi hoặc đưa vào trạng thái cần đối soát.

Một lỗi được ghi log nhưng không có owner xử lý có thể vẫn gây rò rỉ tài nguyên, trạng thái nửa chừng hoặc request bị treo.

## 4. Lỗi qua callback

Callback nhận kết quả khi operation hoàn tất. Một callback thường cần xử lý cả hai nhánh:

```text
on_complete(result):
    if result.success:
        process_value(result.value)
    else:
        handle_operation_error(result.error)
```

Không nên chỉ viết nhánh thành công. Nếu callback không kiểm tra lỗi, dữ liệu có thể bị dùng như thể hợp lệ hoặc lỗi bị bỏ qua.

### 4.1. Lỗi phát sinh bên trong callback

Ngay cả khi operation gốc thành công, callback có thể thất bại khi xử lý kết quả:

- Parse dữ liệu không hợp lệ.
- Ghi kết quả vào database thất bại.
- Gọi callback tiếp theo ném lỗi.
- Cleanup trong handler thất bại.

Runtime cần một chính sách cho lỗi trong callback. Tùy nền tảng, lỗi có thể được chuyển tới executor, error hook, promise kế tiếp hoặc bị xem là lỗi không xử lý. Không nên giả định lỗi trong callback tự quay về caller ban đầu.

### 4.2. Callback lồng nhau dễ làm mất lỗi

Nếu callback A đăng ký callback B, rồi B đăng ký callback C, mỗi ranh giới phải có đường chuyển lỗi. Nếu A chỉ xử lý lỗi của operation đầu tiên nhưng không quan sát lỗi B/C, chuỗi có thể thất bại mà không ai chịu trách nhiệm.

Nên gom xử lý lỗi ở các ranh giới rõ ràng, thay vì để mỗi callback tự nuốt lỗi hoặc chỉ ghi log.

## 5. Lỗi qua future và promise

Future thường biểu diễn một kết quả chưa có; kết quả cuối có thể là thành công hoặc lỗi. Promise hoặc completion source là phía hoàn tất future.

Mô hình:

```text
future = submit_async_operation()

next = future.then(transform_result)
final = next.then(store_result)

final.catch(handle_error)
```

Nếu một bước trong chuỗi thất bại, lỗi có thể được truyền tới future/continuation kế tiếp theo hợp đồng API. Tuy nhiên, nếu caller không quan sát future cuối hoặc không đăng ký error handler, lỗi có thể trở thành unobserved/unhandled failure.

### 5.1. Lỗi trong continuation

Một continuation có thể:

- Trả kết quả thành công mới.
- Trả một future khác để nối tiếp chuỗi.
- Phát sinh lỗi.
- Bị hủy hoặc không được chạy do cancellation.

Runtime phải quy định lỗi trong continuation được gắn vào future kết quả nào. Caller nên giữ và quan sát future cuối cùng đại diện cho toàn bộ chuỗi công việc.

### 5.2. Không nuốt lỗi vô tình

Một handler có thể bắt lỗi để phục hồi, nhưng nếu chỉ log rồi trả về giá trị mặc định, tầng trên có thể tưởng thao tác thành công.

Nếu đã xử lý lỗi và chuyển thành kết quả fallback, cần biểu diễn rõ trạng thái đó, chẳng hạn kết quả degraded hoặc nguồn dữ liệu dự phòng, thay vì giả vờ có kết quả gốc.

## 6. Lỗi qua task, worker và completion queue

Với task hoặc worker pool, lỗi có thể được lưu trong task result để bên tạo task quan sát khi join/await. Nếu task chạy nền không có caller chờ, runtime cần một nơi nhận lỗi chưa được quan sát.

Với completion queue:

1. Worker lấy completion record.
2. Tra operation ID và trạng thái tương ứng.
3. Kiểm tra mã kết quả.
4. Chuyển lỗi tới owner của operation.
5. Thực hiện cleanup và chuyển trạng thái terminal.

Nếu operation ID không còn tồn tại, record có thể là completion muộn, trùng hoặc lỗi mapping. Không nên bỏ qua âm thầm; cần ghi nhận theo chính sách và vẫn xử lý tài nguyên gắn với record nếu còn owner.

## 7. Lỗi qua queue và message passing

Khi producer gửi message cho consumer, producer thường không trực tiếp nhận exception phát sinh trong consumer. Lỗi cần được biểu diễn qua giao thức:

- Consumer gửi acknowledgement thành công hoặc thất bại.
- Message được đưa vào retry queue.
- Message được chuyển sang dead-letter queue sau số lần thử tối đa.
- Trạng thái job được cập nhật để producer hoặc orchestrator truy vấn.
- Error event được phát tới nơi theo dõi.

### 7.1. Không có call stack chung giữa producer và consumer

Producer có thể kết thúc từ lâu trước khi consumer xử lý message. Vì vậy, “ném lỗi về caller” không còn là mô hình đủ dùng. Cần một định danh job/message, trạng thái bền vững và một kênh phản hồi.

### 7.2. Acknowledgement và retry

Nếu consumer xử lý xong nhưng acknowledgement bị mất, broker có thể gửi message lại. Consumer có thể chạy cùng một công việc nhiều lần.

Do đó, lỗi và retry cần kết hợp với idempotency hoặc deduplication. Chỉ dựa vào số lần message được nhận không đủ để biết side effect đã xảy ra hay chưa.

## 8. Lỗi qua ranh giới tiến trình hoặc dịch vụ

Khi operation đi qua IPC, RPC hoặc mạng, lỗi không thể được truyền như một exception nội bộ. Nó cần được chuyển thành một biểu diễn có thể serialize:

- Mã lỗi ổn định.
- Nhóm lỗi (validation, authorization, unavailable, timeout, conflict...).
- Thông điệp phù hợp để caller hiểu.
- Operation/correlation ID.
- Thông tin retryability nếu hợp đồng hỗ trợ.
- Chi tiết kỹ thuật được bảo vệ theo chính sách bảo mật.

Không nên gửi stack trace, secret, đường dẫn nội bộ hoặc dữ liệu nhạy cảm trực tiếp cho client bên ngoài. Log nội bộ có thể lưu chi tiết hơn nhưng vẫn cần kiểm soát truy cập và dữ liệu nhạy cảm.

### 8.1. Lỗi transport và lỗi nghiệp vụ

| Loại lỗi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Transport error | DNS, kết nối, TLS hoặc socket thất bại | Chưa chắc dịch vụ đích đã nhận request |
| Timeout | Caller hết thời gian chờ | Dịch vụ đích có thể vẫn đang xử lý |
| Protocol error | Response sai định dạng hoặc version không hỗ trợ | Hai bên không hiểu đúng hợp đồng |
| Application error | Không đủ tồn kho, tài khoản bị khóa | Request tới được dịch vụ nhưng nghiệp vụ từ chối |
| Remote internal error | Dịch vụ đích gặp lỗi nội bộ | Cần mã lỗi/correlation ID để điều tra |

Đặc biệt, timeout không chứng minh thao tác phía xa chưa xảy ra. Caller có thể mất response sau khi dịch vụ đã thực hiện side effect.

## 9. Bảo đảm cleanup bằng scope và finally

Mọi tài nguyên có vòng đời hữu hạn cần có một owner chịu trách nhiệm cleanup:

- Buffer và vùng nhớ.
- File handle, socket và connection.
- Semaphore permit hoặc lock.
- Temporary file.
- Transaction hoặc session.
- Operation context và callback registration.

Một mẫu cơ bản:

```text
resource = acquire_resource()
try:
    await perform_operation(resource)
finally:
    release_resource(resource)
```

Trong xử lý bất đồng bộ, cleanup phải chạy khi:

- Thành công.
- Operation thất bại.
- Caller bị hủy.
- Timeout xảy ra.
- Một continuation phát sinh lỗi.
- Shutdown yêu cầu dừng.

Các ngôn ngữ/runtime có thể cung cấp finally, defer, scope guard, RAII hoặc structured resource management. Dù tên khác nhau, mục tiêu là gắn cleanup với vòng đời sở hữu thay vì chỉ đặt ở cuối đường thành công.

### 9.1. Cleanup phải nằm trong đúng scope

Nếu một operation được submit rồi caller trả về, cleanup buffer không thể chỉ nằm ở finally của hàm submit nếu buffer vẫn được hệ điều hành dùng. Owner phải chuyển sang operation context/completion handler và chỉ cleanup sau khi operation terminal theo hợp đồng API.

### 9.2. Async cleanup

Một số tài nguyên cần cleanup bất đồng bộ, chẳng hạn flush và đóng stream, gửi lệnh release tới thiết bị hoặc đợi worker kết thúc. Khi đó cleanup cũng là một operation có thể thất bại và cần được await/observe.

Không nên đánh dấu resource đã được giải phóng trước khi thao tác cleanup bất đồng bộ hoàn tất nếu hệ thống vẫn có thể sử dụng nó.

## 10. Cleanup khi cancellation và timeout

Cancellation thường tạo ra một cuộc đua giữa:

- Operation hoàn tất bình thường.
- Yêu cầu hủy được xử lý.
- Timeout kết thúc việc chờ của caller.
- Completion đến muộn.

Một state machine nên bảo đảm chỉ một đường chuyển operation sang trạng thái terminal và nhận quyền cleanup.

```mermaid
flowchart TD
    A["Operation đang pending"] --> B{"Sự kiện nào đến trước?"}
    B -->|Success/error completion| C["Ghi nhận kết quả cuối"]
    B -->|Cancel request| D["Yêu cầu hủy"]
    D --> E{"API xác nhận trạng thái?"}
    E -->|Đã hủy| F["Terminal: cancelled"]
    E -->|Đã hoàn tất| C
    E -->|Đang xử lý| G["Tiếp tục chờ kết quả cuối"]
    G --> C
    C --> H["Cleanup đúng một lần"]
    F --> H
    H --> I["Đóng handle / trả buffer / release permit"]
```

Nếu timeout chỉ kết thúc caller wait, operation có thể vẫn chạy. Trong trường hợp đó, caller có thể đánh dấu request hết hạn nhưng operation owner vẫn phải giữ buffer và context cho tới completion/cancellation cuối cùng.

### 10.1. Cancellation shielding

Một số hệ thống cho phép bảo vệ một đoạn cleanup khỏi bị hủy ngay lập tức. Điều này hữu ích khi cần trả connection, nhả permit hoặc hoàn tất transaction cleanup. Tuy nhiên, shield không nên biến cleanup thành thao tác vô hạn; vẫn cần timeout hoặc chính sách shutdown.

### 10.2. Không cleanup trước khi operation ngừng sử dụng tài nguyên

Nếu I/O vẫn đang ghi vào buffer, giải phóng buffer ngay sau cancel request có thể gây use-after-free. Phải chờ API xác nhận operation đã dừng hoặc có cơ chế ownership bảo đảm buffer không còn được truy cập.

## 11. Cleanup cũng có thể thất bại

Một lỗi chính xảy ra trong công việc, rồi cleanup lại phát sinh lỗi khác. Ví dụ:

- Transaction thất bại, rollback cũng lỗi.
- Xử lý tệp lỗi, flush/close cũng lỗi.
- Request bị hủy, trả connection vào pool thất bại.
- Operation lỗi, ghi audit log cũng thất bại.

Nếu cleanup error ghi đè lỗi gốc, thông tin quan trọng nhất có thể bị mất.

### 11.1. Giữ lỗi gốc và ghi nhận lỗi cleanup

Một chính sách thường hữu ích:

1. Giữ lỗi chính khiến operation thất bại.
2. Chạy mọi bước cleanup cần thiết.
3. Thu thập lỗi cleanup riêng.
4. Trả hoặc ghi nhận lỗi chính cùng các lỗi phụ theo cấu trúc hỗ trợ.
5. Không tuyên bố cleanup thành công nếu tài nguyên vẫn chưa được giải phóng.

Ví dụ kết quả:

```text
OperationError:
    primary: "database write failed"
    cleanup_errors:
        - "rollback acknowledgement timed out"
        - "temporary file close failed"
```

Nếu nền tảng không hỗ trợ nhiều lỗi trong một result, có thể giữ lỗi chính làm cause và đính kèm cleanup errors trong diagnostic context. Không nên âm thầm thay lỗi chính bằng lỗi cleanup cuối cùng.

### 11.2. Thứ tự cleanup

Cleanup thường nên diễn ra theo thứ tự ngược với quá trình acquire:

- Dừng producer/operation mới.
- Chờ hoặc hủy công việc đang sử dụng tài nguyên.
- Thu hồi quyền sở hữu/permit.
- Đóng resource phụ thuộc.
- Giải phóng buffer/context cuối cùng.

Thứ tự chính xác tùy dependency. Không đóng handle trước khi worker còn có thể dùng nó; không release permit trước khi tài nguyên thực sự được trả.

## 12. Retry không phải cleanup

Retry tạo một lần thực hiện mới hoặc một lần thử khác. Nó không tự giải quyết trạng thái của lần trước.

Trước khi retry cần biết:

- Lần trước thất bại trước hay sau khi side effect xảy ra?
- Có thể retry an toàn không?
- Resource của lần trước đã được cleanup chưa?
- Operation cũ còn đang chạy hoặc completion muộn có thể đến không?
- Có cần idempotency key hoặc deduplication token không?
- Deadline còn đủ cho lần thử tiếp theo không?

### 12.1. Idempotency

Một thao tác idempotent có thể được thực hiện lặp lại mà kết quả nghiệp vụ cuối vẫn tương đương với thực hiện một lần theo hợp đồng.

Ví dụ, “đặt trạng thái đơn hàng thành CONFIRMED” có thể idempotent nếu hệ thống kiểm soát version và side effect. “Trừ tài khoản 100 đơn vị” không tự idempotent nếu mỗi lần gọi đều trừ thêm.

Đối với thao tác không idempotent, cần idempotency key, transaction, deduplication hoặc cơ chế đối soát để tránh thực hiện side effect trùng.

### 12.2. Backoff và retry budget

Retry liên tục có thể làm dịch vụ lỗi nặng hơn. Nên có:

- Số lần thử tối đa.
- Exponential backoff hoặc lịch retry có kiểm soát.
- Jitter để tránh nhiều client retry cùng thời điểm.
- Deadline tổng cho request.
- Phân loại lỗi retryable và non-retryable.
- Circuit breaker hoặc backpressure nếu downstream quá tải.

Retry chỉ nên bắt đầu sau khi trạng thái lần trước đã được hiểu và tài nguyên của lần đó được xử lý an toàn.

## 13. Structured concurrency và gom lỗi của nhóm task

Một request có thể tạo nhiều task con. Nếu task cha kết thúc mà task con vẫn chạy không được quản lý, chúng có thể tiếp tục dùng buffer, ghi dữ liệu hoặc phát lỗi sau khi request đã biến mất.

**Structured concurrency** là cách tổ chức vòng đời task theo phạm vi cha-con:

- Task cha tạo nhóm task con.
- Task cha chịu trách nhiệm chờ nhóm hoàn tất hoặc yêu cầu hủy.
- Lỗi của task con được chuyển tới scope/owner của nhóm.
- Scope chỉ kết thúc khi các task con đã ở trạng thái cuối theo hợp đồng.

### 13.1. Chính sách lỗi nhóm

Một nhóm task có thể dùng các chính sách:

- **Fail-fast:** một task lỗi thì yêu cầu hủy các task còn lại, sau đó đợi cleanup hoàn tất.
- **Collect-all:** đợi mọi task hoàn tất rồi trả tập kết quả và lỗi.
- **Best-effort:** tiếp tục với các task còn lại, tổng hợp lỗi phụ theo quy tắc nghiệp vụ.
- **Quorum/threshold:** chỉ cần một số lượng kết quả hợp lệ nhất định; các task còn lại có thể bị hủy hoặc được để chạy theo chính sách.

Không có chính sách nào đúng cho mọi request. Ví dụ lấy dữ liệu từ ba replica có thể dùng first-success; một giao dịch cần cả ba bước có thể phải fail-fast và rollback.

### 13.2. Hủy task con vẫn phải đợi cleanup

Yêu cầu cancel task con không đồng nghĩa task đã dừng. Task cha cần biết khi nào task con thực sự kết thúc để không giải phóng shared context quá sớm.

## 14. Bảo đảm cleanup khi shutdown

Shutdown của service hoặc runtime cần một quy trình có thứ tự:

1. Ngừng nhận operation mới.
2. Ngừng submit công việc nền mới.
3. Đánh dấu trạng thái shutdown và đánh thức worker đang chờ.
4. Cho operation đang chạy hoàn tất trong grace period hoặc yêu cầu hủy.
5. Thu nhận completion và xử lý lỗi cuối.
6. Chạy cleanup tài nguyên theo dependency.
7. Ghi nhận operation không thể hoàn tất trước deadline shutdown.
8. Đóng executor, queue, handle và tài nguyên nền.

Nếu đóng completion queue hoặc executor quá sớm, callback cleanup có thể không còn nơi chạy. Nếu chờ vô hạn mọi operation, shutdown có thể bị treo. Cần deadline, chính sách drain và error reporting cho công việc chưa kết thúc.

## 15. Ví dụ: pipeline xử lý đơn hàng bất đồng bộ

Một pipeline có các bước:

1. Nhận request và tạo operation context.
2. Đọc thông tin khách hàng.
3. Kiểm tra tồn kho.
4. Ghi nhận thanh toán.
5. Cập nhật đơn hàng và phát sự kiện.

Mỗi bước có thể chạy qua dịch vụ khác và hoàn tất bất đồng bộ.

### 15.1. Lỗi ở bước giữa

Nếu kiểm tra tồn kho thất bại:

- Orchestrator nhận completion error.
- Không chạy bước thanh toán.
- Đóng các handle hoặc buffer không còn cần.
- Đánh dấu request thất bại với correlation ID.
- Nếu có reservation tồn kho tạm thời, gọi thao tác release/rollback theo giao thức.

### 15.2. Lỗi sau side effect

Nếu thanh toán đã được chấp nhận nhưng response bị mất:

- Caller không thể kết luận thanh toán chưa xảy ra chỉ vì timeout.
- Không retry một lệnh trừ tiền mới bằng operation ID khác một cách mù quáng.
- Tra trạng thái theo idempotency key hoặc payment reference.
- Đối soát kết quả trước khi tiếp tục hoặc rollback theo nghiệp vụ.

### 15.3. Cleanup

Operation context giữ correlation ID, trạng thái các bước và tài nguyên cần thiết. Cleanup chỉ chạy khi các operation con đã terminal hoặc ownership đã được chuyển an toàn. Lỗi cleanup được ghi kèm lỗi chính thay vì làm mất nguyên nhân ban đầu.

```mermaid
flowchart TD
    A["Nhận request / tạo context"] --> B["Submit đọc hồ sơ"]
    B --> C{"Completion thành công?"}
    C -->|Không| X["Ghi lỗi chính"]
    C -->|Có| D["Submit kiểm tra tồn kho"]
    D --> E{"Completion thành công?"}
    E -->|Không| X
    E -->|Có| F["Submit thanh toán"]
    F --> G{"Kết quả thanh toán?"}
    G -->|Thành công| H["Cập nhật đơn / phát sự kiện"]
    G -->|Không rõ do timeout| I["Đối soát bằng idempotency key"]
    G -->|Thất bại xác nhận| X
    I --> H
    H --> J["Hoàn tất request"]
    X --> K["Cleanup/rollback theo trạng thái"]
    J --> L["Release context và tài nguyên"]
    K --> M["Ghi lỗi cleanup nếu có"]
    M --> L
```

## 16. Đo lường và chẩn đoán

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Submit failure count | Số lỗi xảy ra ngay khi đăng ký |
| Execution failure count | Số operation thất bại sau khi được tiếp nhận |
| Unhandled/unobserved error count | Lỗi không có owner quan sát hoặc xử lý |
| Cleanup failure count | Số lần cleanup thất bại |
| Cleanup duration | Thời gian dọn dẹp tài nguyên |
| Pending operation count | Số operation chưa terminal |
| Late completion count | Completion đến sau timeout/cancel/request terminal |
| Duplicate terminal handling | Số lần một operation bị xử lý terminal/cleanup nhiều hơn một lần |
| Retry count and outcome | Số lần retry và kết quả cuối |
| Resource in-flight count | Buffer, connection, permit hoặc handle đang được giữ |
| Orphan operation count | Operation không còn request owner rõ ràng |
| Error propagation latency | Thời gian từ lúc lỗi phát sinh tới lúc owner nhận được lỗi |

### 16.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Request báo thành công nhưng operation nền thất bại | Nhầm submit success với completion success | Kiểm tra error channel và trạng thái cuối |
| Lỗi không xuất hiện ở caller | Callback/future/task error không được observe | Tìm unhandled error và owner của chuỗi |
| Buffer/connection tăng sau lỗi | Cleanup không chạy hoặc operation chưa terminal | Theo dõi resource ownership và completion muộn |
| Resource bị đóng hai lần | Cancel path và completion path cùng cleanup | State transition nguyên tử và cleanup gate |
| Lỗi gốc bị mất | Cleanup exception ghi đè operation error | Error aggregation và cause chain |
| Retry tạo giao dịch trùng | Timeout sau side effect, thiếu idempotency | Đối soát theo operation/idempotency key |
| Shutdown treo | Task con hoặc cleanup async chưa hoàn tất | Pending task, grace period và executor lifecycle |
| Completion đến nhưng không tìm thấy request | Operation mapping bị xóa sớm hoặc ID tái sử dụng | Generation/version, orphan record và correlation |

### 16.2. Quy trình điều tra

1. Ghi operation ID và correlation ID từ lúc submit.
2. Phân biệt submit error với execution/completion error.
3. Xác định owner chịu trách nhiệm xử lý từng lỗi.
4. Theo dõi operation state và mọi đường chuyển sang terminal.
5. Kiểm tra resource nào được acquire, ai sở hữu và điều kiện cleanup.
6. Xác minh cancellation/timeout có thực sự dừng operation không.
7. Kiểm tra cleanup error có làm mất lỗi gốc không.
8. Đối chiếu retry với side effect và idempotency.
9. Đo pending operation, late completion và resource in-flight.
10. Thử failure injection ở từng bước, kể cả trong cleanup và shutdown.

## 17. Các nguyên tắc thiết kế

- **Mỗi lỗi có owner:** xác định nơi tiếp nhận, quyết định và kết thúc lỗi.
- **Tách lỗi submit và lỗi completion:** không chờ nhầm callback.
- **Không nuốt lỗi:** nếu phục hồi, biểu diễn rõ kết quả fallback; nếu không, truyền tiếp.
- **Cleanup gắn với ownership:** chỉ owner hiện tại chịu trách nhiệm release tài nguyên.
- **Cleanup đúng một lần:** dùng state machine/gate để phối hợp cancel và completion.
- **Giữ lỗi gốc:** thu thập cleanup error riêng, không ghi đè nguyên nhân chính.
- **Giữ lifetime tới terminal:** buffer, handle và context phải còn hợp lệ khi operation vẫn sử dụng.
- **Retry có điều kiện:** xác định side effect, idempotency, deadline và retry budget.
- **Quản lý nhóm task:** task cha phải xử lý lỗi và kết thúc task con trước khi giải phóng shared context.
- **Shutdown có drain và deadline:** không đóng executor trước khi completion/cleanup cần thiết được xử lý.

## 18. Những nhầm lẫn thường gặp

**“Hàm submit trả thành công thì công việc đã thành công.”** Không đúng. Submit chỉ xác nhận đăng ký/tiếp nhận theo hợp đồng API.

**“Exception trong callback tự quay về caller ban đầu.”** Không nhất thiết. Call stack ban đầu có thể đã kết thúc; lỗi cần đi qua callback/future/task error channel.

**“Ghi log là đã xử lý lỗi.”** Không đúng. Vẫn cần cập nhật trạng thái, cleanup, retry hoặc trả kết quả cho owner.

**“Timeout nghĩa là operation đã dừng.”** Không đúng. Caller có thể hết thời gian chờ trong khi operation nền tiếp tục.

**“Cancel request là có thể giải phóng buffer ngay.”** Không đúng. Cần xác nhận operation không còn sử dụng buffer.

**“Cleanup không thể thất bại.”** Không đúng. Đóng, flush, rollback hoặc release tài nguyên cũng có thể phát sinh lỗi.

**“Cleanup error có thể thay lỗi gốc.”** Không nên. Giữ lỗi chính và ghi nhận cleanup error riêng để không mất nguyên nhân ban đầu.

**“Retry giải quyết được mọi lỗi tạm thời.”** Không đúng. Nếu side effect đã xảy ra, retry không idempotent có thể thực hiện tác vụ hai lần.

**“Task cha kết thúc thì task con tự dừng.”** Không mặc nhiên. Cần structured lifecycle, cancellation và chờ cleanup task con.

## 19. Tự kiểm tra

**Câu 1.** Submit một operation trả về thành công nhưng completion sau đó báo lỗi. Lỗi thuộc nhóm nào?

**Trả lời:** Execution/completion error. Caller phải nhận và xử lý qua error channel của operation.

**Câu 2.** Vì sao exception trong callback không chắc quay lại caller đã đăng ký callback?

**Trả lời:** Callback có thể chạy sau khi call stack ban đầu kết thúc hoặc trên executor/thread khác. Lỗi cần được chuyển qua cơ chế callback/future/task riêng.

**Câu 3.** Caller timeout khi I/O vẫn đang chạy. Có thể giải phóng buffer ngay không?

**Trả lời:** Không. Buffer phải còn hợp lệ tới khi operation hoàn tất hoặc cancellation được xác nhận theo hợp đồng API.

**Câu 4.** Operation lỗi và rollback cũng lỗi. Nên báo lỗi nào?

**Trả lời:** Giữ lỗi operation làm lỗi chính và ghi nhận rollback failure như lỗi cleanup/phụ, để không mất nguyên nhân ban đầu.

**Câu 5.** Vì sao cleanup cần được bảo đảm đúng một lần?

**Trả lời:** Cancel và completion có thể chạy đua. Nếu cả hai cùng đóng handle hoặc release permit, tài nguyên có thể bị giải phóng hai lần; nếu không bên nào cleanup, tài nguyên bị rò rỉ.

**Câu 6.** Timeout của một RPC có chứng minh dịch vụ đích chưa thực hiện side effect không?

**Trả lời:** Không. Response có thể bị mất sau khi dịch vụ đã thực hiện thao tác. Cần đối soát bằng idempotency key hoặc trạng thái operation trước khi retry.

**Câu 7.** Vì sao task cha cần chờ task con cleanup xong trước khi giải phóng context chung?

**Trả lời:** Task con có thể vẫn tham chiếu buffer hoặc context. Giải phóng sớm có thể gây use-after-free hoặc làm mất dữ liệu completion.

**Ghi nhớ:** Qua ranh giới bất đồng bộ, lỗi không tự đi theo call stack ban đầu; nó cần được chuyển qua callback, future, task result, completion queue hoặc error channel. Mỗi lỗi phải có owner, còn mỗi tài nguyên phải có owner cleanup. Hãy phân biệt submit error với execution error, giữ buffer/context tới khi operation terminal, phối hợp cancellation và completion để cleanup đúng một lần, giữ lỗi gốc khi cleanup thất bại và chỉ retry khi side effect có thể được xử lý an toàn. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
