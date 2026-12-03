# Lỗi ở một tác vụ so với lỗi làm kết thúc toàn bộ tiến trình

Một phần mềm có thể thực hiện nhiều công việc trong cùng một tiến trình: xử lý request, chạy worker nền, đọc dữ liệu, cập nhật cache hoặc phục vụ kết nối. Khi một công việc thất bại, câu hỏi quan trọng là phạm vi ảnh hưởng của lỗi: chỉ công việc đó thất bại, cả nhóm công việc bị hủy, hay toàn bộ tiến trình phải kết thúc?

**Lỗi ở một tác vụ** (*task-level failure*) là lỗi gắn với một đơn vị công việc cụ thể. Runtime hoặc ứng dụng có thể ghi nhận lỗi, dừng tác vụ đó, giải phóng tài nguyên của nó và tiếp tục chạy các tác vụ khác. **Lỗi làm kết thúc tiến trình** (*process-level failure*) là tình huống tiến trình không thể hoặc không được phép tiếp tục thực thi; mọi tác vụ nằm trong tiến trình đó đều mất môi trường thực thi.

Hai phạm vi này có liên hệ nhưng không đồng nhất. Một lỗi cục bộ có thể được chính sách xử lý nâng thành lỗi toàn tiến trình; ngược lại, một tiến trình có thể tiếp tục sống sau khi một worker hoặc request thất bại. Việc chọn phạm vi phục hồi cần dựa trên tính toàn vẹn của trạng thái, ranh giới cô lập, quyền sở hữu tài nguyên và khả năng tiếp tục an toàn.

Bài học thuộc chương **Lỗi và phục hồi** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là phân biệt failure domain của tác vụ và tiến trình, hiểu cơ chế lan truyền lỗi và chọn chính sách tiếp tục, hủy, khởi động lại hoặc dừng hệ thống phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt task-level failure với process-level failure.
2. Giải thích quan hệ giữa task, thread, worker, process và service.
3. Nhận diện lỗi cục bộ có thể phục hồi và lỗi làm mất tính toàn vẹn của tiến trình.
4. Mô tả cách lỗi lan truyền qua task group, worker pool và ranh giới tiến trình.
5. Phân biệt fail-fast, fault isolation, supervision và restart.
6. Thiết kế cleanup, cancellation và xử lý side effect khi một tác vụ thất bại.
7. Đánh giá retry, backoff, idempotency và dead-letter handling.
8. Xác định khi nào nên tiếp tục tiến trình, khởi động lại worker hoặc kết thúc tiến trình.
9. Thiết kế giám sát để phân biệt task failure, process crash và service degradation.
10. Kiểm thử lỗi ở nhiều failure domain và xác minh khả năng phục hồi.

## 1. Failure domain: lỗi xảy ra ở phạm vi nào?

**Failure domain** là phạm vi mà một lỗi có thể tác động tới. Trong runtime phần mềm, đơn vị công việc và đơn vị cô lập không phải lúc nào cũng trùng nhau.

### 1.1. Task

Task là một đơn vị công việc mà runtime hoặc ứng dụng lập lịch và theo dõi. Task có thể đại diện cho:
- Một request.
- Một job nền.
- Một bước trong pipeline.
- Một coroutine hoặc tác vụ bất đồng bộ.
- Một công việc được gửi vào worker pool.
- Một nhóm công việc con.

Task thường có trạng thái riêng như pending, running, completed, failed hoặc cancelled. Khi task thất bại, runtime có thể lưu kết quả lỗi để caller hoặc supervisor xử lý.

Task không nhất thiết có thread hoặc stack riêng. Nhiều task có thể chạy lần lượt trên một worker thread; một task cũng có thể tiếp tục trên worker khác tùy runtime.

### 1.2. Thread và worker

Thread là đơn vị thực thi được hệ điều hành hoặc runtime quản lý. Worker là thành phần thực thi công việc, có thể là một thread, một process hoặc một đơn vị worker trừu tượng.

Lỗi của một task không nhất thiết làm thread kết thúc. Một thread có thể nhận task tiếp theo sau khi task hiện tại thất bại, nếu runtime có cơ chế bắt lỗi và khôi phục trạng thái worker.

Ngược lại, lỗi ở cấp thread có thể ảnh hưởng tới nhiều task được gán cho thread đó. Hành vi khi thread gặp lỗi không được xử lý phụ thuộc runtime và hệ điều hành; có nền tảng chỉ kết thúc thread, có nền tảng hoặc loại lỗi có thể làm tiến trình kết thúc.

### 1.3. Process

Process là một đơn vị thực thi được hệ điều hành cô lập tương đối, có không gian địa chỉ, handle và tài nguyên quản lý riêng. Một process thường chứa nhiều thread và có thể chạy nhiều task.

Khi process kết thúc:
- Các thread trong process không còn tiếp tục chạy.
- Task đang thực thi trong process mất môi trường thực thi.
- Handle và tài nguyên kernel gắn với process được hệ điều hành thu hồi theo quy tắc.
- Dữ liệu chỉ nằm trong bộ nhớ tiến trình có thể mất.
- Các tác động bên ngoài đã thực hiện không tự động được hoàn tác.

Process khác với service. Một service có thể gồm nhiều process, replica hoặc worker process; một process crash không nhất thiết làm toàn bộ service ngừng hoạt động nếu có thành phần khác tiếp tục phục vụ.

### 1.4. So sánh các phạm vi

| Đơn vị | Lỗi thường tác động trực tiếp | Có thể tiếp tục phần còn lại? |
| --- | --- | --- |
| Một task/request/job | Kết quả và tài nguyên thuộc task. | Có, nếu lỗi được cô lập và trạng thái chung còn hợp lệ. |
| Một thread | Công việc đang chạy trên thread và dữ liệu thread-owned. | Có thể, tùy runtime và loại lỗi. |
| Một worker | Các task được worker xử lý hoặc tài nguyên worker sở hữu. | Có thể tạo worker thay thế nếu process còn khỏe. |
| Một process | Mọi task/thread trong process và bộ nhớ process. | Không thể tiếp tục bên trong process đã kết thúc; supervisor có thể khởi động process khác. |
| Một service | Khả năng phục vụ của toàn hệ thống logic. | Có thể nếu còn replica hoặc thành phần dự phòng. |

### 1.5. Sơ đồ failure domain

```mermaid
flowchart TB
    S["Service"] --> P1["Process A"]
    S --> P2["Process B"]
    P1 --> W1["Worker 1"]
    P1 --> W2["Worker 2"]
    P1 --> W3["Worker 3"]
    W1 --> T1["Task / Request A"]
    W1 --> T2["Task / Request B"]
    W2 --> T3["Task / Job C"]
    W3 --> T4["Task / Job D"]
    P2 --> W4["Worker 4"]
    W4 --> T5["Task / Request E"]
```

Lỗi của Task A có thể chỉ làm hỏng Request A. Lỗi khiến Process A phải kết thúc sẽ ảnh hưởng cả Worker 1, 2, 3 và các task trong process đó. Process B vẫn có thể tiếp tục phục vụ nếu service được thiết kế để hoạt động với nhiều process.

## 2. Lỗi ở một tác vụ là gì?

Task-level failure xảy ra khi một đơn vị công việc không hoàn tất theo hợp đồng. Nguyên nhân có thể là:
- Dữ liệu đầu vào không hợp lệ.
- Không tìm thấy tài nguyên hoặc bản ghi.
- Hết thời gian chờ.
- Dịch vụ phụ thuộc tạm thời không sẵn sàng.
- Quyền truy cập bị từ chối.
- Một bước tính toán phát hiện trạng thái không thể xử lý.
- Task bị hủy theo yêu cầu.
- Lỗi trong logic xử lý của task.

### 2.1. Task thất bại không có nghĩa process hỏng

Giả sử một server có một process và nhiều worker xử lý request. Một request nhận dữ liệu sai định dạng và bị từ chối. Runtime ghi nhận task đó failed, gửi response lỗi, cleanup context rồi worker xử lý request tiếp theo.

Trong tình huống này:
- Task hiện tại thất bại.
- Worker có thể vẫn khỏe.
- Process vẫn hoạt động.
- Các request khác không nhất thiết bị ảnh hưởng.

Đây là lợi ích của việc xác định ranh giới lỗi rõ ràng.

### 2.2. Kết quả lỗi là một trạng thái của task

Một task thường có thể kết thúc bằng một trong các trạng thái:
- **Success:** hoàn tất với kết quả.
- **Failure:** không hoàn tất theo hợp đồng do lỗi.
- **Cancelled:** bị yêu cầu dừng và đã quan sát yêu cầu hủy theo semantics runtime.
- **Timed out:** không đạt điều kiện trong thời hạn.
- **Skipped:** không chạy do điều kiện hoặc chính sách.

Các trạng thái này cần được phân biệt. Cancellation không nhất thiết là lỗi hệ thống; timeout có thể là lỗi nghiệp vụ hoặc dấu hiệu quá tải; skipped có thể là kết quả hợp lệ của policy.

### 2.3. Task failure và task cancellation

Một task bị hủy có thể chưa thực sự dừng ngay. Runtime có thể gửi cancellation request và task chỉ dừng khi tới điểm an toàn hoặc khi I/O được hủy xong.

Vì vậy cần phân biệt:
- Cancellation requested.
- Task observed cancellation.
- Cleanup completed.
- Task reached terminal state.

Không nên giải phóng dữ liệu task đang dùng chỉ vì parent đã gửi yêu cầu cancel.

### 2.4. Task group có thể mở rộng phạm vi lỗi

Một task đơn lẻ có thể thất bại nhưng task group quyết định hủy các task sibling. Ví dụ một request cần ba bước song song; nếu một bước bắt buộc thất bại, hai bước còn lại bị cancel để tránh tạo kết quả không đầy đủ.

Đây là lỗi bắt đầu ở một task nhưng phạm vi xử lý được mở rộng lên nhóm. Process vẫn có thể tiếp tục nhận công việc khác sau khi task group cleanup hoàn tất.

## 3. Lỗi làm kết thúc toàn bộ tiến trình

Process-level failure là tình huống tiến trình không thể tiếp tục thực thi hoặc bị policy yêu cầu kết thúc. Một số nguyên nhân thường gặp:

- Lỗi bộ nhớ nghiêm trọng hoặc truy cập bộ nhớ trái phép.
- Runtime phát hiện trạng thái nội bộ không thể phục hồi.
- Lỗi native hoặc driver làm process crash.
- Hết tài nguyên theo cách không thể xử lý an toàn.
- Process nhận yêu cầu terminate/kill từ supervisor hoặc hệ điều hành.
- Lỗi invariant toàn cục khiến tiếp tục chạy có nguy cơ làm hỏng dữ liệu.
- Lỗi khởi tạo nền tảng khiến process không thể phục vụ chức năng thiết yếu.
- Watchdog hoặc health policy kết luận process cần restart.

Không phải mọi lỗi nghiêm trọng đều bắt buộc làm process kết thúc. Một số runtime có thể bắt hoặc cô lập một số lỗi; một số lỗi khác không thể xử lý an toàn ở cấp task.

### 3.1. Process crash khác task exception

Một lỗi được biểu diễn thành exception/result trong task có thể được task boundary xử lý. Một lỗi native nghiêm trọng, corruption của bộ nhớ hoặc runtime abort có thể khiến process dừng trước khi task boundary kịp xử lý.

Không nên suy luận rằng mọi exception đều chỉ ảnh hưởng task, hoặc mọi lỗi nghiêm trọng đều làm process crash. Hành vi phụ thuộc runtime, loại lỗi, trạng thái process và policy.

### 3.2. Những dấu hiệu process-level failure

- Process exit với mã hoặc trạng thái bất thường.
- Không còn heartbeat từ process.
- Supervisor không thể giao việc hoặc nhận phản hồi.
- Nhiều task trong process cùng biến mất hoặc bị đánh dấu aborted.
- Handle/connection tới process đóng đột ngột.
- Hệ điều hành ghi nhận crash, signal hoặc resource termination.
- Core dump, crash report hoặc runtime fatal log được tạo.

Một process vẫn có thể sống nhưng không còn khỏe. Ví dụ deadlock toàn cục, event loop bị block hoặc worker pool cạn có thể làm service mất khả năng phục vụ dù process chưa exit. Đây là process-wide degradation hoặc liveness failure, cần được phân biệt với process termination.

### 3.3. Process exit không hoàn tác side effect

Khi process chết, hệ điều hành có thể thu hồi descriptor, memory mapping và các tài nguyên process-owned. Nhưng nó không tự động:
- Hoàn tác transaction đã commit.
- Xóa message đã gửi.
- Thu hồi email hoặc request đã phát ra ngoài.
- Khôi phục dữ liệu đã ghi một phần.
- Trả lại tài nguyên từ hệ thống từ xa nếu protocol không hỗ trợ.
- Xác định chính xác một thao tác đang in-flight đã thành công hay chưa.

Do đó, phục hồi sau process crash cần dựa trên trạng thái bền vững, idempotency, transaction và reconciliation.

## 4. Vì sao task failure đôi khi trở thành process failure?

Một lỗi cục bộ có thể lan rộng qua nhiều lớp.

### 4.1. Lỗi không được xử lý tại task boundary

Nếu task thất bại mà không có thành phần nào nhận kết quả lỗi, runtime có thể áp dụng policy như:
- Ghi log và đánh dấu task failed.
- Chuyển lỗi tới parent task.
- Hủy task group.
- Báo lỗi cho worker supervisor.
- Kết thúc worker hoặc process.

Không có một policy chung cho mọi runtime. Ứng dụng cần hiểu rõ lỗi sẽ đi đâu nếu handler không nhận hoặc không quan sát nó.

### 4.2. Task gốc hoặc main task thất bại

Một process có thể gắn lifetime của process với task gốc. Nếu task gốc kết thúc bất thường, runtime có thể xem đó là lỗi không thể tiếp tục và kết thúc process. Các task nền có thể bị hủy khi phạm vi gốc kết thúc.

Trong kiến trúc khác, main task thất bại nhưng process vẫn giữ event loop hoặc supervisor để xử lý trạng thái. Cần biết ai sở hữu lifetime của process.

### 4.3. Worker pool bị cạn

Nếu task lỗi làm worker thread bị kẹt hoặc kết thúc mà pool không thay thế, số worker khả dụng có thể giảm dần. Khi không còn worker, queue tăng và service không tiến triển.

Process vẫn sống nhưng đã mất khả năng phục vụ. Nếu supervisor phát hiện liveness failure và restart process, lỗi gián tiếp trở thành process restart.

### 4.4. Lỗi làm hỏng trạng thái dùng chung

Một task có thể ghi dở dữ liệu vào cấu trúc chung rồi thất bại. Nếu invariant bị phá vỡ, task khác có thể đọc trạng thái không hợp lệ. Khi không có rollback hoặc cách phục hồi, tiếp tục process có thể nguy hiểm.

Đây là lý do cần bảo vệ critical section, transaction, immutable publication và cleanup theo ownership.

### 4.5. Lỗi tài nguyên toàn cục

Một task có thể làm cạn connection pool, descriptor, memory hoặc queue dùng chung. Một lỗi cục bộ lặp lại có thể khiến cả process mất khả năng phục vụ.

Giới hạn tài nguyên, quota theo task và backpressure giúp ngăn một nhóm công việc chiếm hết tài nguyên của các nhóm khác.

## 5. Lan truyền lỗi qua task, group, worker và process

Một lỗi có thể được xử lý ở phạm vi khác nhau tùy cấu trúc điều phối.

### 5.1. Task độc lập

Nếu các task không phụ thuộc nhau, một task failure có thể được ghi nhận và các task khác tiếp tục. Ví dụ một batch gồm nhiều bản ghi độc lập; một bản ghi sai có thể được đưa vào error report trong khi bản ghi khác vẫn xử lý.

### 5.2. Task group phụ thuộc

Nếu các task cùng tạo một kết quả cần tính toàn vẹn, lỗi một task có thể khiến cả nhóm không còn ý nghĩa. Parent có thể cancel sibling, chờ cleanup rồi trả lỗi tổng hợp.

### 5.3. Worker failure

Nếu worker không thể tiếp tục, supervisor có thể:
- Đánh dấu worker unhealthy.
- Ngừng giao task mới.
- Thu hồi hoặc phục hồi task đang xử lý.
- Tạo worker thay thế.
- Đưa task chưa rõ kết quả vào trạng thái cần reconcile.

Không nên tự động retry mọi task của worker chết nếu task có side effect không idempotent.

### 5.4. Process failure

Khi process kết thúc, supervisor ở ngoài process có thể:
- Phát hiện process exit.
- Thu thập exit code hoặc crash metadata.
- Đánh dấu các task in-flight là interrupted/unknown.
- Khởi động process mới.
- Khôi phục trạng thái từ storage bền vững.
- Requeue công việc có thể retry an toàn.

### 5.5. Sơ đồ lan truyền lỗi

```mermaid
flowchart TD
    A["Task thất bại"] --> B{"Task boundary xử lý được?"}
    B -->|Có| C["Đánh dấu task failed"]
    C --> D["Cleanup task"]
    D --> E["Task khác tiếp tục"]
    B -->|Không| F["Lỗi truyền lên parent/worker"]
    F --> G{"Trạng thái worker/process còn an toàn?"}
    G -->|Có| H["Supervisor cô lập hoặc thay worker"]
    G -->|Không| I["Kết thúc process"]
    I --> J["Supervisor phát hiện exit"]
    J --> K["Khởi động lại và phục hồi"]
```

Sơ đồ thể hiện một đường đi có thể có. Một runtime cụ thể có thể có thêm cấp task group, actor, thread hoặc process supervisor.

## 6. Chính sách xử lý: tiếp tục, cô lập hay dừng

Khi phát hiện lỗi, hệ thống cần quyết định phạm vi phản ứng. Quyết định này không chỉ dựa vào mức độ nghiêm trọng của thông báo lỗi mà còn dựa vào độ tin cậy của trạng thái còn lại.

### 6.1. Continue: tiếp tục phần còn lại

Phù hợp khi:
- Lỗi chỉ ảnh hưởng input hoặc task cụ thể.
- Trạng thái dùng chung vẫn hợp lệ.
- Tài nguyên task đã được cleanup.
- Các task khác độc lập hoặc có thể tiếp tục an toàn.
- Lỗi đã được ghi nhận và có kết quả rõ.

Ví dụ: một request sai schema bị từ chối; worker vẫn xử lý request kế tiếp.

### 6.2. Isolate: cô lập phạm vi lỗi

Cô lập có nghĩa ngăn lỗi lan sang phần còn lại:
- Hủy task group có phụ thuộc.
- Dừng một worker không khỏe.
- Đóng một connection lỗi.
- Cách ly message lỗi vào dead-letter queue.
- Chuyển một tenant hoặc partition sang trạng thái degraded.
- Chặn nguồn event gây lỗi lặp.

Cô lập giúp giữ process hoặc service tiếp tục hoạt động, nhưng chỉ an toàn nếu ranh giới tài nguyên và state được xác định.

### 6.3. Restart: khởi động lại thành phần

Restart phù hợp khi thành phần có trạng thái cục bộ bị hỏng hoặc không thể phục hồi trong lifetime hiện tại. Thành phần được khởi động lại cần:
- Có supervisor bên ngoài lifetime của nó.
- Có cơ chế khôi phục state.
- Xử lý task đang in-flight.
- Có giới hạn restart để tránh vòng lặp crash.
- Có readiness check trước khi nhận traffic trở lại.

Restart worker trong cùng process khác với restart process. Nếu corruption có thể ảnh hưởng toàn bộ address space, thay worker thread trong cùng process không tạo được ranh giới cô lập đủ mạnh.

### 6.4. Fail-fast: kết thúc khi không thể tin cậy trạng thái

Fail-fast là policy dừng sớm khi phát hiện invariant quan trọng bị phá vỡ hoặc process không thể tiếp tục an toàn. Nó tránh tiếp tục tạo thêm dữ liệu sai hoặc che giấu corruption.

Fail-fast không nên áp dụng cho mọi lỗi request thông thường. Nếu một input không hợp lệ cũng làm process chết, hệ thống sẽ dễ bị từ chối dịch vụ và giảm độ sẵn sàng.

### 6.5. Bảng lựa chọn

| Tình huống | Phản ứng thường cân nhắc |
| --- | --- |
| Input của một request không hợp lệ | Từ chối task/request, tiếp tục process. |
| Một task độc lập timeout | Đánh dấu timeout, cleanup và xử lý theo retry policy. |
| Một task con bắt buộc thất bại | Cancel task group, chờ cleanup, trả lỗi cho parent. |
| Một worker bị kẹt | Cô lập worker, watchdog hoặc restart worker nếu ranh giới an toàn. |
| Worker làm hỏng state dùng chung | Ngừng giao việc, reconcile state; có thể cần restart process. |
| Runtime phát hiện corruption không thể phục hồi | Fail-fast và để supervisor khởi động process mới. |
| Process bị OOM-kill hoặc crash | Supervisor phát hiện exit, phục hồi task/state và restart theo policy. |
| Nhiều process cùng lỗi do dependency ngoài | Circuit breaker, backoff, giảm tải; restart liên tục có thể không giúp. |

## 7. Error boundary và nơi xử lý lỗi

**Error boundary** là ranh giới nơi lỗi được chuyển thành kết quả có thể quản lý, được ghi nhận hoặc được dùng để quyết định phạm vi phục hồi.

### 7.1. Task boundary

Task boundary nên xác định:
- Loại lỗi nào task có thể trả về.
- Task có thể retry hay không.
- Tài nguyên nào phải cleanup.
- Side effect đã thực hiện tới đâu.
- Lỗi có được chuyển cho caller/parent không.
- Task có thể bị cancel trong trạng thái nào.

Một task boundary tốt giúp lỗi không rò rỉ thành trạng thái mơ hồ.

### 7.2. Worker boundary

Worker boundary theo dõi sức khỏe của worker và xử lý lỗi vượt ra ngoài một task:
- Worker còn có thể nhận task mới không?
- Task đang chạy có kết quả chắc chắn không?
- Có thể reset worker state không?
- Có thể tạo worker thay thế không?
- Có task nào cần đưa lại queue hoặc đánh dấu unknown không?

### 7.3. Process boundary

Process boundary là nơi supervisor hoặc hệ điều hành quan sát process exit. Các lỗi bên trong process có thể không kịp báo qua exception hoặc log nếu process crash đột ngột. Vì vậy cần:
- Exit code hoặc termination reason.
- Crash dump hoặc runtime report nếu có.
- External health check.
- Durable job state.
- Heartbeat và lease.
- Supervisor restart policy.

### 7.4. Service boundary

Service boundary quan sát nhiều process/replica và dependency. Một process crash có thể được cân bằng tải sang replica khác. Nhưng nếu tất cả replica cùng gặp lỗi do dependency chung, restart từng process có thể tạo restart storm mà không khôi phục được dịch vụ.

## 8. Retry và phục hồi ở cấp task

Retry là chạy lại một thao tác sau khi thất bại hoặc timeout. Retry chỉ an toàn khi biết tác động của lần chạy trước hoặc có cách ngăn side effect lặp.

### 8.1. Phân loại lỗi trước khi retry

- **Transient:** có khả năng tự hết, như lỗi mạng tạm thời hoặc quá tải ngắn.
- **Permanent:** đầu vào hoặc điều kiện không thể thành công nếu không thay đổi, như schema không hợp lệ.
- **Throttled:** bị giới hạn tốc độ; cần chờ theo policy.
- **Timeout/unknown outcome:** chưa biết thao tác phía xa đã xảy ra hay chưa.
- **Cancelled:** bị hủy theo yêu cầu; retry chỉ khi policy mới cho phép.
- **Fatal/invariant violation:** không nên retry mù quáng.

### 8.2. Exponential backoff và jitter

Nếu nhiều task cùng retry ngay lập tức, chúng có thể tạo thêm tải lên dependency đang lỗi. Backoff tăng dần khoảng chờ giữa các lần retry; jitter thêm biến thiên để các client không đồng loạt thử lại.

```text
delay = initial_delay

for attempt in retry_limit:
    result = perform_operation()

    if result is success:
        return result

    if error_is_not_retryable(result):
        stop_with_error(result)

    wait(delay_with_jitter(delay))
    delay = min(delay * factor, maximum_delay)

return exhausted_retries
```

Backoff không sửa lỗi permanent và không bảo đảm side effect chưa xảy ra. Cần retry budget, deadline tổng và quan sát số lần thử.

### 8.3. Idempotency

Một thao tác idempotent có thể được thực hiện lặp mà trạng thái cuối vẫn tương đương một lần thực hiện theo hợp đồng. Ví dụ đặt một thuộc tính thành giá trị cụ thể thường dễ idempotent hơn thao tác “tăng thêm một”.

Với side effect như tạo đơn hàng hoặc trừ tiền, dùng idempotency key hoặc request ID được lưu bền vững để nhận diện retry của cùng một yêu cầu.

### 8.4. Dead-letter queue

Nếu một message/task thất bại lặp lại và không thể xử lý, hệ thống có thể chuyển nó vào dead-letter queue để điều tra hoặc xử lý thủ công. Cần giữ:
- Payload hoặc tham chiếu payload.
- Lỗi cuối cùng.
- Số lần thử.
- Thời điểm và nguồn.
- Correlation ID.
- Phiên bản schema hoặc handler.

Dead-letter queue không nên trở thành nơi bỏ quên dữ liệu. Cần retention, alert và quy trình replay có kiểm soát.

## 9. Khi nào nên kết thúc process?

Quyết định kết thúc process cần dựa trên câu hỏi: process còn có thể bảo đảm invariant và phục vụ đúng hợp đồng không?

### 9.1. Những lý do có thể cần fail-fast

- Runtime hoặc allocator phát hiện corruption nghiêm trọng.
- Một invariant toàn cục bị phá vỡ và không có rollback.
- Trạng thái bảo mật bị xâm phạm.
- Native component làm hỏng address space.
- Cấu hình nền tảng thiết yếu không hợp lệ và không thể sửa an toàn tại chỗ.
- Process không thể bảo đảm tính nhất quán của dữ liệu tiếp theo.

Trong các trường hợp này, tiếp tục chạy có thể làm hậu quả lớn hơn. Process nên dừng có kiểm soát nếu còn khả năng, hoặc fail-fast nếu cleanup không đáng tin cậy.

### 9.2. Những lỗi thường không cần kết thúc process

- Một request có input không hợp lệ.
- Một task độc lập timeout.
- Một client ngắt kết nối.
- Một message sai schema có thể cách ly.
- Một dependency tạm thời lỗi nhưng circuit breaker/backoff có thể xử lý.
- Một job vượt quá giới hạn nghiệp vụ.

Nếu những lỗi này làm process chết, hệ thống có thể dễ bị lỗi dây chuyền và giảm availability.

### 9.3. Process còn sống nhưng không còn tiến triển

Liveness failure có thể xuất hiện khi:
- Tất cả worker bị block.
- Event loop bị chiếm bởi handler dài.
- Deadlock giữ tài nguyên toàn cục.
- Queue tăng vô hạn.
- Thread pool không còn worker khả dụng.
- Process không trả heartbeat dù CPU vẫn hoạt động.

Watchdog có thể yêu cầu dump trạng thái, đánh dấu unhealthy hoặc restart process. Trước khi restart, nếu có thể, cần thu thập đủ diagnostics để xác định nguyên nhân.

## 10. Supervisor và restart policy

Supervisor là thành phần có lifetime độc lập với worker/process mà nó giám sát. Nó phát hiện lỗi, quyết định restart và quản lý số lần thử.

### 10.1. Supervisor ngoài process

Nếu supervisor nằm trong chính process bị crash, nó cũng sẽ chết theo. Để khởi động lại process, supervisor thường phải nằm ở process cha, service manager, container orchestrator hoặc một thành phần ngoài failure domain đó.

### 10.2. Restart loop

Nếu process khởi động rồi crash ngay, supervisor có thể lặp restart liên tục. Điều này tạo:
- Tải CPU và I/O.
- Log/crash dump tăng nhanh.
- Kết nối liên tục bị reset.
- Dependency nhận burst reconnect.
- Khó phân biệt lỗi mới và lỗi cũ.

Cần restart limit, exponential backoff, jitter, circuit breaker hoặc chuyển trạng thái cần can thiệp.

### 10.3. Readiness và liveness

- **Liveness:** process còn tiến triển và có khả năng tiếp tục không?
- **Readiness:** process đã sẵn sàng nhận traffic/công việc chưa?

Process mới khởi động có thể sống nhưng chưa readiness vì đang nạp dữ liệu hoặc kết nối dependency. Supervisor không nên đưa traffic vào trước khi readiness đạt.

Một process đang degraded có thể vẫn liveness nhưng không readiness. Hai tín hiệu này phục vụ quyết định khác nhau.

### 10.4. Restart không phải phục hồi dữ liệu

Restart tạo môi trường thực thi mới. Nó không tự phục hồi:
- Job đang chạy dở.
- Transaction có kết quả chưa rõ.
- Message đã nhận nhưng chưa ack.
- Buffer chưa flush.
- State chỉ nằm trong RAM.

Phục hồi cần durable state, checkpoint, lease, transaction log, idempotency hoặc reconciliation tùy hệ thống.

## 11. Cleanup và tài nguyên khi task thất bại

Task failure cần cleanup những tài nguyên mà task sở hữu hoặc đang mượn. Cleanup phải được thực hiện trên đường thành công, lỗi, timeout và cancellation theo hợp đồng.

### 11.1. Task-owned resources

Ví dụ:
- Buffer tạm.
- File handle mở riêng cho task.
- Temporary file.
- Transaction chưa commit.
- Subscription hoặc timer.
- Connection lease.
- Lock hoặc semaphore permit.
- Temporary record trong queue.

Nếu task kết thúc bất thường mà không cleanup, tài nguyên có thể bị giữ tới khi process kết thúc hoặc gây ảnh hưởng cho task khác.

### 11.2. Borrowed resources

Task có thể chỉ mượn tài nguyên do pool hoặc parent sở hữu. Khi task lỗi:
- Dừng sử dụng tài nguyên.
- Trả lease nếu trạng thái còn hợp lệ.
- Đánh dấu resource không an toàn nếu thao tác dở dang.
- Không đóng tài nguyên dùng chung nếu task không sở hữu nó.

### 11.3. Cleanup thất bại

Cleanup cũng có thể lỗi. Cần quyết định:
- Ghi lỗi cleanup cùng lỗi gốc.
- Đánh dấu tài nguyên cần quarantine.
- Retry cleanup nếu idempotent.
- Chuyển resource về trạng thái unhealthy.
- Nâng phạm vi phục hồi nếu state chung không còn đáng tin.

Không nên để lỗi cleanup che mất lỗi gốc hoặc khiến task được báo success khi tài nguyên chưa được xử lý theo hợp đồng.

### 11.4. Process exit và OS cleanup

Khi process kết thúc, hệ điều hành thường thu hồi tài nguyên kernel gắn với process như handle và address space. Nhưng cleanup ở cấp ứng dụng như rollback transaction, gửi thông báo, flush dữ liệu hay giải phóng lease từ service từ xa vẫn có thể cần protocol riêng.

## 12. Side effect và trạng thái không chắc chắn

Một trong những vấn đề khó nhất sau lỗi là không biết thao tác đã tác động tới hệ thống bên ngoài hay chưa.

### 12.1. Failure trước và sau side effect

Giả sử task:
1. Gửi yêu cầu thanh toán.
2. Nhận xác nhận.
3. Ghi trạng thái completed vào storage.

Nếu process crash sau bước 1 hoặc 2 nhưng trước bước 3, khi restart hệ thống có thể không biết thanh toán đã xảy ra chưa.

Không thể chỉ nhìn task state trong RAM để quyết định retry.

### 12.2. State machine bền vững

Có thể lưu trạng thái công việc qua các mốc:
- Pending.
- Claimed.
- Side effect requested.
- Confirmed.
- Completed.
- Failed/Needs reconciliation.

Trạng thái cần được ghi theo transaction hoặc protocol nhất quán. Nếu chỉ ghi sau side effect, crash có thể tạo khoảng không chắc chắn; nếu ghi trước, cần xử lý trường hợp side effect chưa xảy ra.

### 12.3. Idempotency và reconciliation

- Idempotency key ngăn một yêu cầu logic bị thực hiện nhiều lần.
- Query trạng thái từ hệ thống authoritative giúp xác định side effect đã xảy ra chưa.
- Reconciliation đối chiếu trạng thái nội bộ với hệ thống bên ngoài.
- Transaction/outbox pattern có thể giúp đồng bộ thay đổi dữ liệu và việc phát message theo hợp đồng phù hợp.

Không có một kỹ thuật đơn lẻ giải quyết mọi lỗi phân tán. Cần xác định ranh giới commit và trạng thái nào là nguồn sự thật.

## 13. Observability: phân biệt task failure và process failure

Một hệ thống cần số liệu ở cả hai cấp.

### 13.1. Metrics cấp task

- Số task success, failed, cancelled và timed out.
- Failure rate theo task type.
- Thời gian xử lý và retry count.
- Số task pending/running.
- Queue depth và tuổi task lâu nhất.
- Lỗi cleanup.
- Task bị chuyển dead-letter.
- Số task unknown outcome sau worker/process crash.

### 13.2. Metrics cấp process

- Process uptime và restart count.
- Exit code/termination reason.
- CPU, memory, thread và handle count.
- Worker count và worker health.
- Heartbeat age.
- Liveness/readiness.
- Crash dump hoặc fatal runtime report.
- Số task bị gián đoạn khi process exit.

### 13.3. Correlation và error context

Mỗi lỗi nên có đủ context để truy về:
- Task ID hoặc request ID.
- Process/worker identity.
- Parent/group ID.
- Dependency và operation.
- Retry attempt.
- Cancellation/deadline state.
- Side effect đã bắt đầu hay chưa.
- Cleanup result.
- Process termination reason nếu có.

Không ghi payload nhạy cảm hoặc secret chỉ để tăng context log. Dùng ID và metadata phù hợp.

### 13.4. Phân biệt lỗi và triệu chứng

Một process restart có thể là triệu chứng của:
- Bug trong task lặp lại.
- Memory leak.
- OOM do tải.
- Dependency timeout kéo dài.
- Liveness check quá nhạy.
- Cấu hình sai.

Chỉ đếm restart không đủ để xác định nguyên nhân. Cần liên kết task error rate, resource metrics, crash reason và deployment/configuration changes.

## 14. Kiểm thử failure domain và phục hồi

Kiểm thử cần xác minh lỗi được giữ trong phạm vi dự kiến và các thành phần khác vẫn tiến triển.

### 14.1. Task-level failure tests

- Một request sai input.
- Một task timeout.
- Một task bị cancellation.
- Một task ném lỗi sau khi acquire resource.
- Một task lỗi khi commit transaction.
- Một task cleanup thất bại.
- Một task trong group lỗi khi sibling đang chạy.
- Một message bị lỗi lặp và chuyển dead-letter.

Kiểm tra task state, resource count, queue state và khả năng task tiếp theo được xử lý.

### 14.2. Worker-level failure tests

- Worker thread bị kết thúc.
- Worker bị block hoặc deadlock.
- Worker mất lease.
- Worker crash giữa side effect.
- Worker restart nhưng task cũ vẫn có thể hoàn tất muộn.
- Worker pool hết capacity.

Kiểm tra supervisor có phát hiện worker unhealthy, ngừng giao việc và phục hồi task an toàn hay không.

### 14.3. Process-level failure tests

- Kill process khi đang xử lý task.
- Crash sau khi nhận message nhưng trước ack.
- Crash sau side effect nhưng trước khi ghi trạng thái.
- OOM hoặc giới hạn tài nguyên.
- Runtime fatal error.
- Process bị supervisor restart liên tục.
- Process mới khởi động nhưng dependency chưa sẵn sàng.

Kiểm tra task in-flight được phân loại rõ, state được reconcile và service không xử lý trùng.

### 14.4. Service-level tests

- Một replica chết khi replica khác còn phục vụ.
- Nhiều replica cùng mất dependency.
- Restart storm.
- Readiness không đạt sau restart.
- Traffic chuyển sang replica còn lại.
- Queue backlog tăng trong khi process khởi động lại.

### 14.5. Failure injection

Fault injection có thể chủ động:
- Trả lỗi từ dependency.
- Delay hoặc drop response.
- Dừng process ở một điểm đã xác định.
- Làm worker mất kết nối.
- Làm queue đầy.
- Làm cleanup trả lỗi.
- Thay đổi timing quanh commit/ack.

Nên kiểm tra invariant và trạng thái bền vững, không chỉ xác nhận process đã restart hoặc task đã trả lỗi.

## 15. Ví dụ tổng hợp: worker xử lý job và process supervisor

Một service có process supervisor bên ngoài. Mỗi process chạy một worker pool. Các worker lấy job từ queue và cập nhật storage.

### 15.1. Task-level failure

Một job có payload không hợp lệ:
1. Worker nhận job.
2. Validate thất bại.
3. Job được đánh dấu failed hoặc chuyển dead-letter.
4. Tài nguyên job được cleanup.
5. Worker nhận job tiếp theo.

Process không cần kết thúc vì lỗi chỉ thuộc job này và trạng thái worker còn hợp lệ.

### 15.2. Worker failure

Một worker bị kẹt do lỗi trong thành phần xử lý:
1. Health monitor phát hiện worker không heartbeat.
2. Ngừng giao job mới cho worker.
3. Supervisor đánh dấu task đang chạy là unknown/interrupted.
4. Worker được dừng hoặc thay thế theo policy.
5. Job được reconcile trước khi retry.

Process có thể tiếp tục nếu các worker khác và shared state còn an toàn.

### 15.3. Process failure

Một lỗi native làm process crash:
1. Mọi worker trong process dừng.
2. Supervisor bên ngoài phát hiện process exit.
3. Các job đang in-flight được đối chiếu với durable state.
4. Job có thể retry được đưa lại queue bằng idempotency/lease.
5. Process mới khởi động và chỉ nhận traffic khi readiness đạt.

### 15.4. Sơ đồ

```mermaid
flowchart TD
    Q["Durable job queue"] --> P["Process supervisor"]
    P --> A["Worker process A"]
    P --> B["Worker process B"]
    A --> W1["Worker 1"]
    A --> W2["Worker 2"]
    W1 --> T["Job X"]
    T --> E{"Kết quả"}
    E -->|Lỗi task có thể cô lập| F["Mark failed / dead-letter"]
    E -->|Worker không khỏe| G["Isolate worker"]
    E -->|Process fatal| H["Process exit"]
    H --> P
    P --> I["Restart và reconcile in-flight jobs"]
    B --> J["Tiếp tục phục vụ nếu còn healthy"]
```

Ví dụ này cho thấy cùng một service có thể áp dụng chính sách khác nhau theo phạm vi: lỗi dữ liệu được giữ ở job, worker lỗi được cô lập, process crash được supervisor phục hồi.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Một task lỗi thì process phải chết." | Task boundary có thể ghi nhận lỗi, cleanup và cho task khác tiếp tục nếu state còn hợp lệ. |
| "Process còn sống nghĩa là service khỏe." | Process có thể deadlock, cạn worker hoặc không readiness dù chưa exit. |
| "Mọi exception đều chỉ ảnh hưởng task." | Runtime policy và loại lỗi quyết định; một số lỗi có thể kết thúc thread hoặc process. |
| "Thread chết thì process chắc chắn chết." | Hành vi phụ thuộc runtime và loại lỗi; process có thể tiếp tục nhưng mất worker. |
| "Restart process khôi phục mọi thứ." | Restart chỉ tạo môi trường thực thi mới; state RAM và side effect cần durable recovery/reconciliation. |
| "Task bị cancel là đã dừng." | Cancellation request có thể cần thời gian để task quan sát và cleanup. |
| "Retry task luôn an toàn." | Side effect lần trước có thể đã xảy ra; cần idempotency hoặc xác định outcome. |
| "Cleanup tài nguyên sẽ tự xảy ra khi task lỗi." | Task-owned resource cần cleanup theo scope; borrowed/shared resource cần owner xử lý. |
| "Supervisor trong process có thể restart chính process đó sau crash." | Supervisor cần nằm ngoài failure domain của process được giám sát. |
| "Fail-fast nên áp dụng cho mọi lỗi để đơn giản." | Lỗi input hoặc dependency thông thường thường nên được cô lập; fail-fast dành cho trạng thái không thể tin cậy. |
| "Process crash sẽ rollback database và message." | Hệ thống bên ngoài không tự hoàn tác side effect đã commit hoặc đã gửi. |
| "Một process restart là đủ để chứng minh đã phục hồi." | Cần kiểm tra readiness, state recovery, in-flight task và khả năng xử lý traffic. |
| "Một task failure rate cao chỉ là lỗi cục bộ." | Lặp lại có thể làm cạn pool, queue và tài nguyên toàn process. |
| "Task group luôn tiếp tục khi một child lỗi." | Structured task group có thể propagate lỗi và cancel sibling theo policy. |

## 17. Bài tập tự kiểm tra

### Bài 1. Request sai dữ liệu

Một server nhận 1.000 request. Một request có payload không hợp lệ và handler phát sinh lỗi.

- Đây là failure domain nào?
- Điều kiện nào cho phép worker tiếp tục xử lý request tiếp theo?
- Những tài nguyên nào cần cleanup?

**Gợi ý:** Lỗi task/request. Worker có thể tiếp tục nếu exception được xử lý tại boundary, state dùng chung không hỏng và resource của request đã được trả/đóng đúng.

### Bài 2. Worker bị treo

Một worker không heartbeat trong 30 giây nhưng process vẫn trả health check.

- Đây có phải process crash không?
- Supervisor nên làm gì trước khi giao thêm việc?
- Task đang chạy có thể retry ngay không?

**Gợi ý:** Đây là worker liveness failure trong process còn sống. Cô lập worker và xác định trạng thái task; retry chỉ sau khi xử lý lease/side effect để tránh chạy trùng.

### Bài 3. Main task thất bại

Một runtime gắn lifetime process với task gốc. Task gốc thất bại trong lúc task nền vẫn đang chạy.

- Runtime có thể áp dụng policy nào?
- Task nền cần được cleanup ra sao?
- Vì sao cần biết ai sở hữu lifetime của process?

**Gợi ý:** Runtime có thể propagate lỗi và cancel child hoặc cho process tiếp tục tùy policy. Cần drain/cancel và chờ cleanup trước khi thu hồi context.

### Bài 4. Crash sau side effect

Worker gửi yêu cầu tạo giao dịch thành công rồi process crash trước khi ghi trạng thái completed.

- Sau restart, trạng thái job là gì?
- Vì sao retry mù quáng nguy hiểm?
- Nêu hai cơ chế phục hồi.

**Gợi ý:** Outcome chưa xác định. Dùng idempotency key và query/reconciliation với hệ thống authoritative; durable transaction/outbox có thể hỗ trợ tùy kiến trúc.

### Bài 5. Lỗi cleanup

Một task thất bại khi đang mượn connection từ pool. Hàm trả connection cũng thất bại.

- Có nên đánh dấu task đã cleanup thành công không?
- Connection nên được xử lý thế nào?
- Khi nào lỗi cleanup cần nâng phạm vi phục hồi?

**Gợi ý:** Không. Quarantine/đánh dấu connection unhealthy và báo lỗi cleanup; nếu pool/shared state không còn đáng tin hoặc cạn tài nguyên, có thể cần phục hồi rộng hơn.

### Bài 6. Process crash và service availability

Một service có ba process replica. Một process crash, hai process còn lại khỏe.

- Failure domain nào bị ảnh hưởng trực tiếp?
- Điều kiện nào cho phép service tiếp tục phục vụ?
- Cần kiểm tra gì trước khi process mới nhận traffic?

**Gợi ý:** Một process failure. Service có thể tiếp tục nếu capacity và routing đủ; process mới cần readiness, dependency và state recovery.

### Bài 7. Restart storm

Một process crash ngay sau mỗi lần restart do dependency chưa sẵn sàng.

- Vì sao restart liên tục làm tình hình xấu hơn?
- Những policy nào giúp giảm vòng lặp?
- Liveness và readiness nên được dùng ra sao?

**Gợi ý:** Backoff, jitter, restart limit và circuit breaker; process sống nhưng chưa readiness không nên nhận traffic. Cần phân biệt lỗi process với dependency chưa sẵn sàng.

### Bài 8. Chọn phạm vi phục hồi

Một task làm hỏng invariant của cache dùng chung nhưng không làm process crash.

- Có nên chỉ đánh dấu task failed rồi tiếp tục không?
- Có thể cô lập hoặc rebuild cache như thế nào?
- Khi nào cần kết thúc process?

**Gợi ý:** Nếu invariant cache không còn đáng tin, task boundary không đủ. Ngừng truy cập cache, rebuild từ nguồn authoritative hoặc cô lập thành phần; fail-fast nếu corruption có thể lan rộng và không thể phục hồi an toàn.

## Ghi nhớ

- Task failure và process failure là hai failure domain khác nhau; task có thể thất bại trong khi process vẫn hoạt động.
- Task, thread, worker, process và service không phải các đơn vị tương đương; ranh giới cô lập phụ thuộc runtime và kiến trúc.
- Một task failure có thể lan lên task group, worker hoặc process theo error propagation policy.
- Process crash làm mất mọi task/thread trong process nhưng không tự rollback side effect ở hệ thống bên ngoài.
- Continue, isolate, restart và fail-fast là các chính sách khác nhau; chọn theo tính toàn vẹn và khả năng phục hồi của state.
- Retry cần phân loại lỗi, deadline, backoff, retry budget và idempotency.
- Supervisor phải nằm ngoài failure domain nếu cần khởi động lại process đã crash.
- Restart không thay thế durable state, reconciliation và xử lý task in-flight.
- Cleanup phải tôn trọng ownership; không đóng shared resource mà task chỉ mượn.
- Metrics cần tách task failure, worker health, process exit và service readiness/liveness.
- Kiểm thử phải bao gồm lỗi giữa side effect, cancellation, cleanup failure, worker crash và process restart.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
