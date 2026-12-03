# Phục hồi cục bộ, giảm chức năng và khởi động lại

Khi một phần của chương trình gặp lỗi, runtime và ứng dụng cần quyết định cách tiếp tục mà không làm sự cố lan rộng. Có lỗi chỉ cần thử lại một thao tác; có lỗi cần chuyển sang nguồn dữ liệu dự phòng hoặc tạm ngừng một tính năng; có lỗi làm trạng thái của một thành phần không còn đáng tin cậy và cần khởi động lại thành phần đó. Nếu chọn mức phục hồi quá mạnh, hệ thống có thể làm gián đoạn những phần vẫn hoạt động tốt. Nếu phục hồi quá nhẹ, lỗi có thể lặp lại, giữ tài nguyên hoặc lan sang các thành phần khác.

Ba chiến lược chính trong bài:

- **Phục hồi cục bộ (local recovery):** xử lý lỗi ngay tại operation hoặc thành phần bị ảnh hưởng, chẳng hạn retry có giới hạn, rollback, reset một kết nối hoặc đọc lại trạng thái.
- **Giảm chức năng (degraded mode):** tiếp tục cung cấp phần dịch vụ còn an toàn khi một dependency hoặc tính năng không khả dụng.
- **Khởi động lại (restart):** tái tạo một thành phần, worker hoặc process khi trạng thái hiện tại không thể phục hồi an toàn bằng thao tác cục bộ.

Bài học thuộc chương **Lỗi và phục hồi** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các chiến lược áp dụng cho service, worker, tiến trình, event loop, thiết bị, job nền và hệ thống nhiều thành phần; cơ chế cụ thể phụ thuộc nền tảng triển khai.

## 1. Phục hồi là một phần của vòng đời runtime

Một lỗi không nhất thiết phải kết thúc toàn bộ chương trình. Runtime có thể giữ các thành phần khỏe mạnh tiếp tục chạy trong khi thành phần lỗi được khôi phục.

Ví dụ, dịch vụ đặt hàng có thể gồm:

- API nhận request.
- Bộ xác thực.
- Dịch vụ tồn kho.
- Dịch vụ thanh toán.
- Worker gửi thông báo.
- Kho dữ liệu và hàng đợi.

Nếu dịch vụ gửi thông báo tạm thời không khả dụng, hệ thống có thể lưu thông báo vào queue và tiếp tục xử lý đơn hàng. Nếu kết nối database của một worker bị hỏng, worker có thể đóng kết nối cũ và tạo kết nối mới. Nếu worker rơi vào trạng thái nội bộ không nhất quán, supervisor có thể thay worker đó bằng một instance mới.

Mục tiêu của phục hồi là đưa hệ thống về trạng thái có thể phục vụ an toàn, đồng thời giữ giới hạn về thời gian, tài nguyên và mức độ mất chức năng.

## 2. Xác định phạm vi lỗi trước khi phục hồi

Trước khi chọn hành động, cần xác định lỗi nằm ở đâu và phạm vi ảnh hưởng rộng tới đâu.

| Phạm vi | Ví dụ | Mức phục hồi có thể xem xét |
| --- | --- | --- |
| Một operation | Một lần đọc bị timeout | Retry có giới hạn, fallback hoặc trả lỗi |
| Một tài nguyên | Một socket/connection hỏng | Đóng và tạo lại connection |
| Một worker/task | Worker bị kẹt hoặc state hỏng | Hủy task, thay worker hoặc đưa job về queue |
| Một thành phần | Cache hoặc module không hoạt động | Reset/reinitialize component, giảm chức năng |
| Một process | Heap corruption hoặc deadlock không thể tháo gỡ | Restart process |
| Một máy/host | Kernel, thiết bị hoặc host mất khả năng phục vụ | Failover hoặc khởi động trên host khác |
| Cả hệ thống | Dependency trọng yếu hoặc control plane lỗi | Chế độ bảo trì, failover hoặc phục hồi theo runbook |

Không nên restart toàn process chỉ vì một request sai dữ liệu. Ngược lại, không nên chỉ retry một operation nếu bằng chứng cho thấy process đã bị hỏng trạng thái nội bộ.

### 2.1. Phân biệt lỗi tạm thời và lỗi lâu dài

- **Transient failure:** có thể tự hết sau một khoảng thời gian, ví dụ network reset ngắn hoặc dependency quá tải nhất thời.
- **Persistent failure:** tiếp tục xảy ra cho tới khi có thay đổi, ví dụ cấu hình sai, quyền bị thu hồi hoặc file dữ liệu hỏng.
- **Permanent failure:** thao tác không thể thành công với đầu vào/trạng thái hiện tại, ví dụ request vi phạm validation.
- **Unknown outcome:** caller không biết thao tác phía xa đã tạo side effect hay chưa, ví dụ timeout sau khi gửi RPC.

Retry hữu ích chủ yếu với lỗi tạm thời và thao tác có thể lặp an toàn. Retry lỗi permanent chỉ lặp lại chi phí. Unknown outcome cần đối soát hoặc idempotency trước khi thử lại.

## 3. Phục hồi cục bộ: xử lý gần nơi phát sinh lỗi

Phục hồi cục bộ giữ phạm vi ảnh hưởng nhỏ. Các cách thường gặp:

- Thử lại một thao tác với số lần và deadline giới hạn.
- Đóng rồi tạo lại socket hoặc connection pool entry.
- Reset parser hoặc state machine của một connection.
- Rollback transaction chưa commit.
- Đọc lại dữ liệu từ nguồn đáng tin cậy.
- Loại bỏ một message lỗi và chuyển sang dead-letter queue.
- Chuyển sang replica hoặc cache hợp lệ.
- Giải phóng tài nguyên bị giữ sau lỗi.

Phục hồi cục bộ phù hợp khi thành phần vẫn giữ được invariant và có cách xác định chính xác trạng thái trước/sau lỗi.

### 3.1. Retry có giới hạn

Một vòng retry cần có:

- Phân loại lỗi retryable/non-retryable.
- Deadline tổng của thao tác.
- Số lần thử tối đa hoặc retry budget.
- Backoff giữa các lần thử.
- Jitter để nhiều caller không retry cùng nhịp.
- Điều kiện cancellation và shutdown.

Pseudocode:

```text
attempt = 0
deadline = monotonic_now() + total_timeout

while true:
    result = perform_operation()
    if result.success:
        return result

    if not is_retryable(result.error):
        return result

    if attempt >= max_attempts:
        return RETRY_EXHAUSTED

    delay = backoff_with_jitter(attempt)
    if monotonic_now() + delay >= deadline:
        return TIMEOUT

    wait_or_cancel(delay)
    attempt += 1
```

Đây là mô hình khái niệm. Hành vi khi timeout, cancellation và retry phải theo hợp đồng của operation.

### 3.2. Backoff và jitter

Retry ngay lập tức có thể tạo tải lớn hơn lên dependency đang lỗi. Exponential backoff tăng dần khoảng chờ giữa các lần thử; jitter thêm độ ngẫu nhiên để các client không đồng loạt retry.

Backoff cần có giới hạn tối đa và deadline. Không nên để một request giữ tài nguyên vô hạn chỉ vì vẫn còn lần retry.

### 3.3. Không retry thao tác có side effect một cách mù quáng

Nếu caller timeout sau khi gửi yêu cầu thanh toán, phía xa có thể đã trừ tiền nhưng response bị mất. Gửi lại lệnh mới có thể trừ tiền lần thứ hai.

Trước khi retry cần:

- Dùng idempotency key hoặc operation ID ổn định.
- Tra trạng thái giao dịch nếu có thể.
- Dùng transaction hoặc deduplication ở phía nhận.
- Đối soát trạng thái unknown outcome.

## 4. Rollback và compensation

Khi một thao tác gồm nhiều bước, lỗi ở giữa có thể để lại trạng thái dở dang.

**Rollback** đưa trạng thái về trước thay đổi trong phạm vi transaction hoặc cơ chế hỗ trợ. **Compensation** thực hiện một hành động nghiệp vụ bù trừ khi không thể rollback trực tiếp.

Ví dụ đặt phòng:

1. Giữ chỗ.
2. Xác nhận thanh toán.
3. Gửi xác nhận cho khách.

Nếu thanh toán thất bại sau khi giữ chỗ, hệ thống có thể release chỗ. Nếu thanh toán thành công nhưng bước sau thất bại, có thể cần hoàn tiền hoặc đưa đơn vào trạng thái cần xử lý tiếp.

### 4.1. Compensation không phải rollback nguyên tử

Một hành động bù trừ là một operation mới và cũng có thể thất bại. Ví dụ hoàn tiền có thể timeout hoặc bị từ chối. Vì vậy cần:

- Ghi nhận từng bước và trạng thái.
- Có operation ID/correlation ID.
- Retry compensation theo chính sách.
- Đối soát trạng thái unknown outcome.
- Đưa trường hợp không thể tự phục hồi vào hàng đợi xử lý thủ công.

Không được đánh dấu workflow hoàn tất chỉ vì đã gửi yêu cầu compensation; cần biết kết quả hoặc lưu trạng thái pending rõ ràng.

## 5. Giảm chức năng (degraded mode)

**Degraded mode** là trạng thái hệ thống tiếp tục cung cấp một phần chức năng khi một dependency hoặc thành phần không sẵn sàng.

Ví dụ:

- Không tải được ảnh đại diện thì trả ảnh mặc định.
- Cache lỗi thì đọc database với giới hạn tải phù hợp.
- Dịch vụ gợi ý không khả dụng thì vẫn trả kết quả tìm kiếm cơ bản.
- Dịch vụ gửi email lỗi thì lưu thông báo vào queue để gửi sau.
- Không lấy được số liệu phân tích thì tạm ẩn dashboard phụ.

Giảm chức năng giúp giữ trải nghiệm cốt lõi, nhưng cần xác định rõ phần nào còn đúng và phần nào bị suy giảm.

### 5.1. Degraded mode phải có hợp đồng rõ ràng

Với mỗi tính năng có thể suy giảm, cần định nghĩa:

- Chức năng nào được phép tắt hoặc dùng dữ liệu thay thế.
- Dữ liệu fallback có độ mới và độ chính xác ra sao.
- Hành động nào không được phép tiếp tục nếu dependency thiếu.
- Client nhận trạng thái degraded như thế nào.
- Khi nào hệ thống thử phục hồi tính năng.
- Khi nào phải chuyển sang fail-closed hoặc từ chối request.

Không phải mọi tính năng đều nên có fallback. Với xác thực, quyền truy cập hoặc thanh toán, fallback quá rộng có thể tạo lỗ hổng hoặc sai lệch nghiệp vụ. Khi không thể xác minh an toàn, từ chối thao tác có thể là lựa chọn đúng.

### 5.2. Fail-open và fail-closed

- **Fail-open:** khi dependency lỗi, cho phép tiếp tục theo chính sách nới lỏng.
- **Fail-closed:** khi không thể xác minh điều kiện cần, từ chối thao tác.

Ví dụ, một dashboard phụ có thể fail-open bằng dữ liệu cache cũ. Kiểm tra quyền truy cập thường cần fail-closed nếu không thể xác minh danh tính/quyền một cách đáng tin cậy.

Quyết định phải dựa trên rủi ro và invariant nghiệp vụ, không chỉ dựa trên mong muốn giữ availability.

## 6. Circuit breaker: ngừng gọi dependency đang lỗi

Khi dependency liên tục thất bại, retry từ mọi caller có thể làm nó quá tải hơn. **Circuit breaker** theo dõi kết quả gọi và tạm ngừng gửi request mới tới dependency sau khi lỗi vượt ngưỡng.

Ba trạng thái phổ biến:

| Trạng thái | Hành vi |
| --- | --- |
| Closed | Cho phép request đi qua và theo dõi lỗi |
| Open | Từ chối nhanh hoặc dùng fallback, không gọi dependency |
| Half-open | Cho một số request thử nghiệm để kiểm tra dependency đã hồi phục chưa |

Luồng:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng
    Open --> HalfOpen: Hết thời gian mở
    HalfOpen --> Closed: Probe thành công
    HalfOpen --> Open: Probe thất bại
```

Circuit breaker khác retry:

- Retry thử lại một operation.
- Circuit breaker quyết định có nên gửi operation mới tới dependency hay không.

Chúng thường được kết hợp: retry ngắn trong một request, nhưng khi dependency liên tục lỗi thì breaker mở để bảo vệ hệ thống.

### 6.1. Half-open cần giới hạn probe

Nếu tất cả caller cùng thử lại khi breaker chuyển half-open, dependency có thể bị dồn tải ngay khi vừa phục hồi. Chỉ cho một số lượng probe nhỏ đi qua, rồi cập nhật trạng thái theo kết quả.

### 6.2. Tránh breaker mở quá lâu hoặc đóng quá sớm

Ngưỡng lỗi, cửa sổ thống kê và thời gian open cần phù hợp với dependency. Nếu quá nhạy, breaker mở vì một đợt lỗi ngắn; nếu quá lỏng, hệ thống tiếp tục dồn tải vào dependency đã hỏng.

## 7. Bulkhead: cô lập lỗi và giới hạn phạm vi ảnh hưởng

**Bulkhead** chia tài nguyên thành các nhóm độc lập để một nhóm bị nghẽn không làm toàn hệ thống dừng theo.

Ví dụ:

- Pool riêng cho truy vấn database và gọi dịch vụ ngoài.
- Giới hạn concurrency riêng cho từng dependency.
- Queue riêng cho tác vụ ưu tiên cao và thấp.
- Worker riêng cho xử lý ảnh để không chiếm worker của API.
- Giới hạn bộ nhớ/connection theo tenant hoặc workload.

Nếu mọi loại công việc dùng chung một worker pool, một dependency chậm có thể giữ hết worker và khiến tác vụ không liên quan cũng không chạy được. Bulkhead tạo ranh giới tài nguyên và giới hạn mức lan truyền.

### 7.1. Bulkhead không loại bỏ lỗi

Nó chỉ giới hạn blast radius. Nhóm tài nguyên bị lỗi vẫn cần retry, fallback, restart hoặc can thiệp. Đồng thời, việc chia pool quá nhỏ có thể gây lãng phí và tăng queueing delay.

## 8. Khởi động lại thành phần

Khi trạng thái của một thành phần không còn đáng tin cậy, restart có thể đưa nó về trạng thái khởi tạo sạch.

Các ví dụ:

- Restart một worker bị kẹt hoặc rò rỉ tài nguyên.
- Tạo lại connection pool sau lỗi nghiêm trọng.
- Restart một process con bị crash.
- Tái khởi tạo thiết bị hoặc driver theo quy trình nền tảng.
- Thay một instance service bằng instance mới.

Restart phù hợp khi:

- Thành phần có thể được khởi tạo lại độc lập.
- Trạng thái cần thiết đã được lưu bền vững hoặc có thể tái tạo.
- Tài nguyên của instance cũ được hệ thống thu hồi an toàn.
- Có supervisor hoặc cơ chế quản lý vòng đời.
- Nguyên nhân lỗi không phải cấu hình/lỗi dữ liệu chắc chắn sẽ lặp lại ngay.

### 8.1. Restart không sửa được mọi lỗi

Restart có thể giải phóng memory leak tạm thời hoặc loại bỏ trạng thái nội bộ bị kẹt. Nhưng nó không tự sửa:

- Cấu hình sai.
- Dữ liệu đầu vào gây crash lặp lại.
- Database đang unavailable.
- Disk đầy.
- Bug deterministic.
- Schema hoặc protocol không tương thích.

Nếu nguyên nhân vẫn còn, restart liên tục chỉ tạo restart loop và tăng tải.

## 9. Phạm vi restart: task, worker, component hay process

Chọn phạm vi nhỏ nhất có thể phục hồi an toàn:

| Đối tượng | Khi nào cân nhắc | Điều cần bảo đảm |
| --- | --- | --- |
| Một operation/task | Task lỗi độc lập, state không chia sẻ hoặc có thể hủy | Cleanup và kết quả terminal rõ ràng |
| Một connection/session | Kết nối hỏng nhưng process vẫn khỏe | Không còn operation dùng handle cũ |
| Một worker | Worker bị kẹt, state riêng bị hỏng | Job đang xử lý được ghi nhận/requeue an toàn |
| Một component | Module có thể reinitialize độc lập | Interface và dependency còn hợp lệ |
| Một process | Runtime/process state không đáng tin cậy | State bền vững, supervisor và graceful handoff |
| Một host/instance | Host không còn khả năng phục vụ | Failover, fencing và tránh hai owner cùng ghi |

Restart phạm vi lớn hơn làm gián đoạn nhiều công việc hơn. Restart phạm vi nhỏ hơn đòi hỏi ranh giới ownership và isolation tốt.

## 10. Supervisor và chính sách restart

**Supervisor** là thành phần theo dõi vòng đời worker/process và quyết định hành động khi chúng kết thúc bất thường.

Một supervisor có thể:

- Phát hiện process exit hoặc health check thất bại.
- Thu thập exit code và lý do kết thúc.
- Quyết định restart, stop hoặc chuyển instance.
- Áp dụng backoff và giới hạn restart.
- Khởi tạo lại dependency theo thứ tự.
- Ghi nhận restart count và thời gian sống của instance.

### 10.1. Restart policy

Một chính sách cần xác định:

- Restart khi crash hay cả khi exit bình thường.
- Có restart với một số exit code nhất định không.
- Số lần restart tối đa trong một cửa sổ.
- Khoảng backoff tối thiểu/tối đa.
- Khi nào đánh dấu service unhealthy/permanently failed.
- Khi nào yêu cầu operator can thiệp.

Không nên restart mọi exit một cách vô điều kiện. Một process kết thúc thành công sau khi hoàn tất job có thể không cần khởi động lại.

### 10.2. Crash-only và restart có kiểm soát

Một số thiết kế ưu tiên làm component đơn giản và có thể restart nhanh khi invariant bị phá vỡ. Tuy nhiên, crash-only chỉ an toàn khi:

- Trạng thái cần thiết được lưu ngoài process hoặc có thể khôi phục.
- Side effect có idempotency/transaction.
- Công việc đang chạy được nhận diện và phục hồi.
- Supervisor có giới hạn restart.
- Restart không làm mất dữ liệu chưa commit.

Restart nhanh không thay thế thiết kế state recovery.

## 11. Backoff, jitter và restart storm

Nếu nhiều worker hoặc process cùng crash do một dependency, supervisor có thể restart tất cả cùng lúc. Chúng lại kết nối tới dependency đang lỗi, crash lần nữa và tạo tải đột biến.

Đây là **restart storm**.

Biện pháp:

- Exponential backoff.
- Jitter giữa các instance.
- Giới hạn số restart trong một khoảng thời gian.
- Health gate trước khi nhận traffic.
- Giới hạn concurrency lúc khởi động.
- Circuit breaker cho dependency chưa sẵn sàng.
- Dừng restart và báo lỗi khi phát hiện lỗi cấu hình/permanent.

Backoff restart và backoff retry operation có thể có chính sách khác nhau. Restart process thường tốn chi phí lớn hơn và cần thời gian ổn định để xác nhận instance mới khỏe.

## 12. Khôi phục trạng thái sau restart

Process mới không tự biết những gì process cũ đang giữ trong RAM. Muốn tiếp tục công việc, hệ thống cần lưu trạng thái đủ để khôi phục.

Các kỹ thuật:

- **Checkpoint:** lưu snapshot tiến độ hoặc trạng thái định kỳ.
- **Write-ahead log/journal:** ghi ý định hoặc thay đổi trước khi commit.
- **Durable queue:** giữ job cho tới khi được xác nhận.
- **Replay:** dựng lại trạng thái từ log/event.
- **Externalized state:** lưu session, cache quan trọng hoặc workflow state bên ngoài process.
- **Idempotency/deduplication:** cho phép xử lý lại job mà không lặp side effect.

### 12.1. Checkpoint và replay

Một worker xử lý batch có thể lưu checkpoint sau mỗi nhóm record. Nếu process crash, worker mới đọc checkpoint gần nhất và tiếp tục từ vị trí đó.

Checkpoint cần được ghi bền vững theo thứ tự phù hợp với side effect. Nếu checkpoint được ghi trước khi side effect hoàn tất, restart có thể bỏ sót công việc. Nếu checkpoint ghi sau side effect nhưng response/ack bị mất, replay có thể thực hiện trùng. Cần transaction, idempotency hoặc protocol commit rõ ràng.

### 12.2. Job in-flight

Khi worker crash, job đang xử lý có thể:

- Chưa tạo side effect: có thể requeue.
- Đã tạo side effect nhưng chưa ack: cần deduplicate hoặc đối soát.
- Đang ở trạng thái không rõ: giữ pending và dùng operation ID để kiểm tra.
- Không thể retry an toàn: đưa vào dead-letter/manual review.

Không nên tự động đánh dấu mọi job in-flight là thất bại hoặc thành công khi process chết.

## 13. Health check: quyết định khi nào phục hồi

Health check giúp supervisor hoặc load balancer đánh giá trạng thái instance. Cần phân biệt:

- **Liveness:** process có còn sống và có khả năng tiến triển không?
- **Readiness:** instance đã sẵn sàng nhận traffic chưa?
- **Startup:** instance đã hoàn thành giai đoạn khởi tạo chưa?

Một process có thể alive nhưng chưa ready vì đang tải dữ liệu hoặc khôi phục journal. Restart chỉ vì readiness chưa đạt trong giai đoạn startup có thể tạo vòng restart vô ích.

### 13.1. Health check phải phản ánh đúng failure domain

Nếu liveness check gọi một dependency bên ngoài và dependency tạm thời lỗi, mọi instance có thể bị đánh dấu chết rồi restart cùng lúc. Điều đó có thể làm sự cố lan rộng.

Liveness nên tập trung vào khả năng tiến triển nội tại của process. Readiness có thể xem xét dependency cần thiết để phục vụ request, còn dependency phụ có thể được xử lý bằng degraded mode.

### 13.2. Tránh health check tự tạo tải

Health probe quá thường xuyên hoặc chạy truy vấn nặng có thể làm dependency quá tải hơn. Dùng probe nhẹ, timeout ngắn hợp lý, interval phù hợp và hysteresis để tránh trạng thái nhấp nháy.

## 14. Graceful restart và rolling replacement

Khởi động lại không nhất thiết phải ngắt mọi request ngay lập tức.

Một quy trình graceful restart:

1. Tạo instance mới và kiểm tra startup/health.
2. Chờ instance mới ready.
3. Chuyển traffic hoặc job mới sang instance mới.
4. Instance cũ ngừng nhận công việc mới.
5. Drain request/job đang chạy trong grace period.
6. Hủy hoặc chuyển giao công việc còn lại theo giao thức.
7. Cleanup và dừng instance cũ.

Trong rolling replacement, nhiều instance được thay lần lượt để giữ capacity. Cần tránh đồng thời restart quá nhiều instance hoặc thay thế khi dependency chưa đủ sức chịu tải.

### 14.1. Handoff và fencing

Nếu hai instance có thể cùng nghĩ mình là owner của một job hoặc file, cần cơ chế ownership/lease/fencing. Chỉ chuyển traffic không đủ bảo đảm instance cũ đã dừng mọi side effect.

Một fencing token hoặc generation tăng đơn điệu có thể giúp tài nguyên từ chối thao tác đến muộn từ instance cũ nếu hệ thống hỗ trợ.

## 15. Quyết định giữa retry, degraded mode và restart

Một cách chọn mức phục hồi:

| Tình huống | Hành động ưu tiên có thể phù hợp | Vì sao |
| --- | --- | --- |
| Lỗi tạm thời, thao tác idempotent | Retry có giới hạn | Giữ phạm vi nhỏ |
| Một connection hỏng | Tạo lại connection | Process vẫn khỏe |
| Dependency phụ unavailable | Degraded mode/fallback | Giữ chức năng cốt lõi |
| Dependency chính lỗi liên tục | Circuit breaker, readiness giảm hoặc fail-fast | Tránh dồn tải và queue vô hạn |
| Một worker state bị hỏng | Hủy/thay worker, phục hồi job | Cô lập lỗi |
| Process deadlock/heap corruption | Restart process | State nội bộ không đáng tin cậy |
| Host không còn khả năng phục vụ | Failover sang host khác | Failure domain đã vượt process |
| Lỗi cấu hình hoặc dữ liệu permanent | Dừng và báo lỗi | Retry/restart không sửa nguyên nhân |
| Side effect có kết quả không rõ | Đối soát/idempotency | Tránh thực hiện trùng |

Đây là hướng dẫn ra quyết định, không phải quy tắc tuyệt đối. Cần xét mức an toàn, dữ liệu có thể mất, thời gian phục hồi và khả năng cô lập.

## 16. Ví dụ: dịch vụ đơn hàng khi dependency gặp sự cố

Một dịch vụ đơn hàng phụ thuộc vào database, payment service và notification service.

### 16.1. Notification service lỗi

- Lưu notification event vào durable queue.
- Tiếp tục trả kết quả đơn hàng nếu nghiệp vụ đã commit.
- Đánh dấu notification pending.
- Worker gửi lại với retry/backoff.
- Nếu lỗi kéo dài, mở circuit breaker và cảnh báo.

Đây là degraded mode: đơn hàng vẫn hoạt động, thông báo được gửi sau.

### 16.2. Payment service timeout

- Không giả định thanh toán chưa xảy ra.
- Tra trạng thái theo payment operation ID/idempotency key.
- Nếu trạng thái unknown, giữ đơn ở trạng thái pending reconciliation.
- Không gửi lệnh charge mới mù quáng.

Đây là local recovery và reconciliation, không phải restart toàn service.

### 16.3. Worker xử lý job bị deadlock

- Supervisor phát hiện worker không tiến triển.
- Dừng giao job mới cho worker đó.
- Yêu cầu cancel/terminate theo chính sách.
- Xác định job in-flight và trạng thái side effect.
- Khởi động worker mới.
- Requeue job có thể retry an toàn; job unknown outcome được đối soát.

### 16.4. Process bị hỏng trạng thái

Nếu có dấu hiệu heap corruption hoặc deadlock toàn process, supervisor có thể restart process. Instance mới khôi phục từ durable state và chỉ nhận traffic sau khi readiness đạt.

```mermaid
flowchart TD
    A["Phát hiện lỗi"] --> B{"Failure domain?"}
    B -->|Operation/connection| C["Local retry/reset/rollback"]
    B -->|Dependency phụ| D["Degraded mode + queue/fallback"]
    B -->|Dependency lỗi liên tục| E["Circuit breaker / readiness"]
    B -->|Worker state hỏng| F["Replace worker + recover job"]
    B -->|Process state hỏng| G["Supervisor restart process"]
    C --> H["Kiểm tra kết quả và invariant"]
    D --> H
    E --> H
    F --> H
    G --> I["Restore state / health checks"]
    I --> H
    H --> J{"Đã phục hồi an toàn?"}
    J -->|Có| K["Tiếp tục phục vụ"]
    J -->|Không| L["Escalate / fail closed / operator"]
```

## 17. Đo lường và chẩn đoán phục hồi

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Recovery attempt count | Số lần thử phục hồi theo từng loại |
| Recovery success rate | Tỷ lệ phục hồi thành công |
| Time to recover (TTR) | Thời gian từ phát hiện lỗi tới khi phục vụ lại |
| Retry count and exhaustion | Số lần retry và số operation hết retry budget |
| Circuit breaker state/duration | Trạng thái và thời gian breaker mở |
| Degraded request rate | Tỷ lệ request được phục vụ ở chế độ suy giảm |
| Restart count/restart loop | Số lần restart và dấu hiệu lặp |
| Process uptime after restart | Thời gian sống của instance mới |
| Startup/readiness duration | Thời gian khởi động và đạt readiness |
| In-flight job recovery count | Số job cần phục hồi sau worker/process crash |
| Reconciliation backlog | Số operation có kết quả unknown cần đối soát |
| Cleanup/rollback failure count | Số lần phục hồi phụ cũng thất bại |

### 17.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Retry làm lỗi tăng nặng | Retry không giới hạn hoặc thiếu backoff/jitter | Retry budget, downstream load và deadline |
| Service liên tục restart | Lỗi persistent, startup dependency chưa sẵn sàng hoặc probe sai | Exit reason, startup log, liveness/readiness |
| Instance mới crash ngay | Dữ liệu/config gây lỗi lặp hoặc migration không tương thích | Crash loop, version và recovery input |
| Request thành công nhưng thiếu tính năng phụ | Degraded mode không được hiển thị/quan sát | Degraded request rate và fallback state |
| Một dependency lỗi làm toàn hệ thống dừng | Thiếu bulkhead/circuit breaker | Pool, queue và dependency isolation |
| Job bị xử lý hai lần sau restart | Requeue trước khi xác định side effect | Idempotency, acknowledgement và in-flight state |
| Restart xong mất tiến độ | Checkpoint/journal không đủ hoặc sai thứ tự commit | Recovery point, replay và durability |
| Breaker đóng mở liên tục | Threshold/window quá nhạy hoặc dependency chập chờn | Error window, probe count và hysteresis |
| Shutdown/restart bị treo | Drain vô hạn hoặc task không cancel | Grace period, pending operation và cleanup |

### 17.2. Quy trình điều tra

1. Xác định failure domain và loại lỗi transient/persistent/permanent/unknown.
2. Ghi lại trạng thái operation, dependency và tài nguyên tại thời điểm lỗi.
3. Kiểm tra local recovery đã thử gì và có vượt retry budget không.
4. Xác định chức năng nào có thể degraded an toàn.
5. Kiểm tra circuit breaker, bulkhead và queue depth.
6. Nếu restart, xác định instance cũ đã dừng và side effect đã được đối soát chưa.
7. Kiểm tra checkpoint, journal, durable queue và idempotency.
8. Xác minh health check trước khi nhận traffic.
9. Đo TTR, restart count, degraded rate và recovery backlog.
10. Escalate khi không thể chứng minh trạng thái đã an toàn.

## 18. Các nguyên tắc thiết kế an toàn

- **Chọn phạm vi nhỏ nhất đủ phục hồi:** không restart rộng hơn failure domain nếu không cần.
- **Retry có ngân sách:** phân loại lỗi, có deadline, backoff và jitter.
- **Bảo vệ side effect:** dùng idempotency, deduplication hoặc reconciliation.
- **Degrade có hợp đồng:** xác định rõ dữ liệu fallback, tính năng tắt và điều kiện fail-closed.
- **Cô lập tài nguyên:** dùng bulkhead để một dependency không làm cạn mọi worker.
- **Ngừng gọi dependency lỗi:** circuit breaker và backpressure tránh khuếch đại sự cố.
- **Restart có supervisor:** giới hạn restart loop và ghi nhận nguyên nhân.
- **Khôi phục state:** checkpoint/journal/queue phải có thứ tự commit phù hợp.
- **Health check đúng mục đích:** phân biệt liveness, readiness và startup.
- **Drain trước khi dừng:** cho công việc hoàn tất hoặc chuyển giao theo giao thức.
- **Kiểm tra ownership:** instance cũ không được tiếp tục side effect sau khi instance mới nhận quyền.
- **Escalate khi không chắc chắn:** không tuyên bố phục hồi thành công nếu invariant hoặc trạng thái dữ liệu chưa được xác minh.

## 19. Những nhầm lẫn thường gặp

**“Gặp lỗi thì restart là sạch nhất.”** Không phải lúc nào cũng vậy. Restart rộng có thể làm gián đoạn phần khỏe mạnh và không sửa lỗi cấu hình, dữ liệu hoặc dependency.

**“Retry càng nhiều thì cơ hội thành công càng cao.”** Không đúng. Retry không giới hạn có thể làm dependency quá tải và giữ tài nguyên vô hạn.

**“Degraded mode luôn tốt hơn từ chối request.”** Không đúng. Với xác thực, quyền truy cập hoặc thanh toán, fallback không an toàn có thể tạo sai lệch nghiêm trọng.

**“Circuit breaker thay thế retry.”** Không đúng. Retry xử lý một operation; breaker quyết định có tiếp tục gọi dependency hay không.

**“Bulkhead làm dependency không thể lỗi.”** Không đúng. Nó chỉ giới hạn phạm vi ảnh hưởng và giữ tài nguyên cho nhóm khác.

**“Process restart khôi phục mọi job đang chạy.”** Không tự động. Cần durable state, checkpoint, replay, idempotency và xử lý job in-flight.

**“Process mới healthy là có thể nhận traffic ngay.”** Chưa chắc. Có thể còn startup, warm-up, restore state hoặc dependency chưa sẵn sàng.

**“Timeout chứng minh side effect chưa xảy ra.”** Không đúng. Cần đối soát kết quả unknown outcome trước khi retry.

**“Supervisor nên restart liên tục cho tới khi chạy.”** Không an toàn. Cần backoff, restart budget và dừng để báo lỗi persistent/permanent.

## 20. Tự kiểm tra

**Câu 1.** Khi một lần đọc mạng thất bại tạm thời nhưng operation còn hợp lệ, nên cân nhắc mức phục hồi nào trước?

**Trả lời:** Phục hồi cục bộ bằng retry có giới hạn, deadline và backoff; không cần restart toàn process nếu trạng thái còn đáng tin cậy.

**Câu 2.** Khi dịch vụ gợi ý không khả dụng nhưng tìm kiếm cơ bản vẫn hoạt động, chiến lược nào phù hợp?

**Trả lời:** Degraded mode: tắt hoặc fallback tính năng gợi ý, tiếp tục phần tìm kiếm cốt lõi và quan sát tỷ lệ request suy giảm.

**Câu 3.** Circuit breaker khác retry ở điểm nào?

**Trả lời:** Retry thử lại một operation; circuit breaker tạm ngừng gửi request mới tới dependency đang liên tục lỗi và chỉ cho probe khi half-open.

**Câu 4.** Vì sao cần bulkhead?

**Trả lời:** Để giới hạn tài nguyên từng nhóm công việc, tránh một dependency chậm làm cạn worker/queue của các chức năng không liên quan.

**Câu 5.** Khi nào restart process hợp lý?

**Trả lời:** Khi process state không còn đáng tin cậy hoặc không thể phục hồi cục bộ, với điều kiện có supervisor, cleanup/fencing và cách khôi phục trạng thái/job.

**Câu 6.** Vì sao không được requeue mọi job in-flight ngay sau worker crash?

**Trả lời:** Worker có thể đã tạo side effect trước khi crash nhưng chưa ack. Cần idempotency, deduplication hoặc reconciliation để tránh thực hiện trùng.

**Câu 7.** Liveness và readiness khác nhau như thế nào?

**Trả lời:** Liveness cho biết process còn tiến triển; readiness cho biết instance đã sẵn sàng nhận traffic. Instance đang startup hoặc restore state có thể sống nhưng chưa ready.

**Câu 8.** Vì sao restart policy cần backoff và giới hạn?

**Trả lời:** Để tránh restart storm và crash loop khi lỗi persistent hoặc dependency vẫn chưa hồi phục.

**Ghi nhớ:** Phục hồi nên bắt đầu ở phạm vi nhỏ nhất có thể chứng minh an toàn: thử lại operation, reset tài nguyên hoặc rollback cục bộ. Khi dependency phụ lỗi, degraded mode có thể giữ chức năng cốt lõi; circuit breaker và bulkhead giúp ngăn sự cố lan rộng. Chỉ restart worker/component/process khi trạng thái hiện tại không còn đáng tin cậy, đồng thời cần supervisor, backoff, health checks và cơ chế khôi phục job/state. Retry và restart không tự bảo đảm side effect chỉ xảy ra một lần; idempotency, checkpoint, journal và reconciliation là phần thiết yếu của recovery. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
