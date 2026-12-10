# Kiểm tra thao tác bảo trì có gây mất hoặc lặp nghiệp vụ

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện các thao tác bảo trì có thể làm gián đoạn request, transaction, message hoặc job đang chạy.
- Phân biệt mất nghiệp vụ, xử lý trùng, xử lý một phần và kết quả chưa xác định sau khi process bị dừng.
- Thiết kế cơ chế drain, graceful shutdown, checkpoint, acknowledgment và idempotency để bảo vệ công việc đang thực hiện.
- Kiểm tra rolling restart, scale-in, deploy, node maintenance, migration và các tác vụ bảo trì nền.
- Đối chiếu giao dịch đã xác nhận trước/sau bảo trì bằng transaction ID, idempotency key và business invariant.
- Xác minh SLI/SLO, dữ liệu và bằng chứng rằng thao tác bảo trì không làm mất hoặc lặp nghiệp vụ.

## 1. Vì sao thao tác bảo trì có thể làm mất hoặc lặp nghiệp vụ

Thao tác bảo trì thường được xem là công việc vận hành bình thường: deploy phiên bản mới, restart process, thay node, scale-in, rotate credential, nâng cấp database, reindex hoặc chạy migration. Tuy nhiên, mỗi thao tác có thể làm gián đoạn một request, transaction hoặc worker đúng lúc nó đang xử lý nghiệp vụ.

Một process có thể dừng sau khi nhận request nhưng trước khi commit dữ liệu. Một worker có thể commit transaction thành công nhưng chết trước khi gửi acknowledgment cho broker. Client thấy timeout và gửi lại, khiến cùng một thao tác được thực hiện lần thứ hai. Một job migration có thể cập nhật một phần dữ liệu rồi bị restart; nếu không có checkpoint hoặc idempotency, lần chạy tiếp theo có thể bỏ sót hoặc nhân đôi kết quả.

Các dạng sai lệch cần phân biệt:

- **Lost operation:** thao tác đã được chấp nhận hoặc xác nhận theo hợp đồng nhưng không còn kết quả nghiệp vụ tương ứng.
- **Duplicate operation:** cùng một thao tác logic tạo ra nhiều kết quả hoặc side effect.
- **Partial operation:** một phần các bước đã hoàn tất, phần còn lại chưa thực hiện hoặc không được bù trừ.
- **Unknown outcome:** hệ thống không biết thao tác đã commit hay chưa, thường do response/ack bị mất sau khi xử lý.
- **Out-of-order operation:** các bước hoặc event được áp dụng sai thứ tự nghiệp vụ.

Kiểm thử bảo trì phải chứng minh rằng các trường hợp này được xử lý theo hợp đồng. Chỉ kiểm tra process khởi động lại thành công hoặc pod chuyển sang Ready không chứng minh nghiệp vụ được bảo toàn.

## 2. Xác định ranh giới xác nhận của nghiệp vụ

Trước khi kiểm thử, xác định chính xác thời điểm hệ thống được phép báo thành công cho người dùng hoặc upstream. Một request có thể đi qua các bước:

```text
Client gửi request
       |
       v
Service nhận và xác thực
       |
       v
Ghi transaction / tạo durable work item
       |
       v
Commit hoặc durable acknowledgment
       |
       v
Thực hiện side effect tiếp theo (nếu có)
       |
       v
Trả kết quả / acknowledgment
```

Thứ tự thật tùy kiến trúc. Ví dụ, API trả `202 Accepted` có thể chỉ xác nhận đã lưu công việc vào queue bền vững, chưa xác nhận nghiệp vụ cuối cùng hoàn tất. API trả `200` sau database commit có thể là durable success theo hợp đồng, nhưng chỉ khi commit semantics và storage durability được bảo đảm.

Hãy ghi rõ:

- Điểm nào được xem là request đã nhận.
- Điểm nào được xem là công việc đã được lưu bền vững.
- Điểm nào được xem là nghiệp vụ hoàn tất.
- Side effect nào nằm trong transaction và side effect nào bất đồng bộ.
- Client/worker được retry trong điều kiện nào.
- Cách tra cứu trạng thái nếu response hoặc acknowledgment bị mất.

Nếu không xác định ranh giới này, test có thể đánh dấu một request timeout là mất dữ liệu dù transaction đã commit, hoặc xem request được nhận vào memory queue là đã an toàn dù process restart làm mất nó.

## 3. Lập inventory thao tác bảo trì và điểm có thể gián đoạn

Không chỉ kiểm tra deploy. Các hoạt động sau có thể tác động tới công việc đang chạy:

| Thao tác bảo trì | Điểm gián đoạn có thể xảy ra | Rủi ro nghiệp vụ |
| --- | --- | --- |
| Rolling restart / rolling deployment | Process nhận SIGTERM, pod bị thay thế, connection bị đóng | Request đang chạy bị ngắt hoặc client retry tạo duplicate. |
| Scale-in / node drain | Instance bị loại khỏi service hoặc scheduler chuyển workload | Worker đang xử lý bị kill, message bị xử lý lại hoặc bị mất. |
| Nâng cấp database | Connection reset, transaction bị abort, failover hoặc lock kéo dài | Commit outcome không rõ, transaction timeout hoặc ghi một phần. |
| Schema migration | Dữ liệu và code chạy đồng thời trên schema khác nhau | Request cũ/mới đọc sai, migration chạy lặp hoặc bỏ sót record. |
| Reindex / cache rebuild | Đọc snapshot và áp dụng delta trong lúc dữ liệu vẫn thay đổi | Index thiếu cập nhật hoặc ghi đè trạng thái mới. |
| Rotate secret/certificate | Kết nối cũ hết hạn trong khi process vẫn dùng credential cũ | Request lỗi giữa chừng, retry hoặc worker mất kết nối. |
| Restart message broker | Consumer rebalance, connection reset, acknowledgment chưa gửi | Message được redeliver hoặc offset/checkpoint tiến sai. |
| Log compaction / cleanup | Dữ liệu cũ bị xóa theo retention hoặc checkpoint | Có thể xóa dữ liệu cần cho replay hoặc reconciliation. |
| Maintenance job / batch | Job bị dừng giữa các batch hoặc chạy song song ngoài dự kiến | Record bị bỏ, cập nhật trùng hoặc trạng thái không nhất quán. |

Với mỗi thao tác, xác định target, phạm vi, thời lượng, process/worker liên quan, loại nghiệp vụ có thể bị ảnh hưởng và điều kiện dừng. Ghi lại cả maintenance do con người kích hoạt lẫn automation như autoscaling, node replacement và scheduled job.

## 4. Graceful shutdown và drain trước khi dừng process

### 4.1 Readiness trước, dừng nhận việc mới

Khi một instance sắp được bảo trì, hệ thống nên loại nó khỏi điểm nhận traffic trước khi kết thúc process. Một trình tự phổ biến:

1. Đánh dấu instance không còn Ready hoặc ngừng nhận request mới.
2. Chờ load balancer/service discovery cập nhật và drain kết nối theo chính sách.
3. Cho request đang chạy hoàn tất trong thời gian grace period.
4. Dừng nhận job/message mới.
5. Hoàn tất hoặc checkpoint công việc đang xử lý.
6. Đóng connection, flush log/metric cần thiết và thoát.

Readiness removal không lập tức dừng mọi request. Client có thể giữ connection, proxy có thể có propagation delay và một số request đã được gửi trước khi trạng thái Ready đổi. Vì vậy, cần có deadline và xử lý an toàn cho request đến muộn.

### 4.2 SIGTERM, grace period và forced termination

Trong môi trường Linux/container, orchestrator thường gửi tín hiệu kết thúc trước khi cưỡng bức dừng process sau một khoảng grace period. Ứng dụng cần xử lý shutdown signal để ngừng nhận việc mới và hoàn tất công việc hiện tại.

Ví dụ Java minh họa:

```java
@PreDestroy
public void shutdown() {
    acceptingNewWork.set(false);
    requestExecutor.shutdown();

    try {
        if (!requestExecutor.awaitTermination(20, TimeUnit.SECONDS)) {
            requestExecutor.shutdownNow();
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        requestExecutor.shutdownNow();
    }
}
```

Đây chỉ là ví dụ đơn giản. Trong hệ thống thật, cần phối hợp readiness, listener, worker, transaction manager, message consumer và deadline chung. `shutdownNow()` chỉ gửi interrupt; nó không bảo đảm mọi thao tác đã dừng ngay hoặc transaction đã rollback. Mọi công việc bị ngắt vẫn phải có cơ chế retry/reconciliation an toàn.

Grace period cần đủ cho công việc hợp lệ nhưng có giới hạn. Nếu quá ngắn, request bị kill giữa transaction; nếu quá dài, rollout hoặc node maintenance có thể bị treo. Cần đo thời gian xử lý tail và xác định hành vi khi vượt deadline.

### 4.3 Drain connection và request đang mở

Khi process dừng, connection pool và socket có thể bị đóng. Cần kiểm tra:

- Request đang chạy có nhận được response trước khi connection đóng không?
- Client có retry khi connection reset không?
- Retry có giữ nguyên idempotency key không?
- Database transaction có commit/rollback rõ ràng không?
- Request đã commit nhưng response mất có được tra cứu bằng transaction ID không?
- Load balancer có gửi request mới tới instance đang draining không?

Không giả định connection đã đóng nghĩa là transaction chưa commit. Một lần ngắt mạng ở đúng thời điểm commit thường tạo kết quả unknown cần đối soát.

## 5. Bảo vệ worker nền và message processing

Worker nền thường xử lý công việc bất đồng bộ và có thể bị restart trong bất kỳ giai đoạn nào. Cần phân biệt các bước nhận message, bắt đầu xử lý, commit dữ liệu và acknowledgment.

### 5.1 Acknowledge sau khi kết quả bền vững

Với consumer kiểu at-least-once, một trình tự thường dùng:

1. Nhận message.
2. Kiểm tra message ID và idempotency key.
3. Thực hiện transaction nghiệp vụ.
4. Commit kết quả bền vững.
5. Gửi acknowledgment hoặc commit offset.

Nếu worker chết sau bước 4 nhưng trước bước 5, broker có thể gửi lại message. Consumer phải xử lý lặp an toàn bằng unique constraint, inbox/deduplication table hoặc idempotent handler.

Nếu acknowledgment được gửi trước khi kết quả bền vững, worker có thể chết sau ack và message không được gửi lại dù nghiệp vụ chưa hoàn tất. Đây là cửa sổ mất công việc.

### 5.2 Visibility timeout và lease

Một số queue ẩn message trong khoảng visibility timeout sau khi consumer nhận. Nếu worker xử lý lâu hơn timeout, message có thể xuất hiện lại và được consumer khác xử lý đồng thời. Tăng timeout vô hạn cũng không phù hợp vì worker chết có thể làm message bị giữ quá lâu.

Hãy xác định:

- Thời gian xử lý p95/p99 và thời lượng tối đa được phép.
- Cách gia hạn lease/visibility timeout khi công việc vẫn tiến triển.
- Cơ chế fencing hoặc lease token để worker cũ không ghi sau khi lease hết hạn.
- Idempotency khi message được giao lại.
- Chính sách retry, dead-letter và thao tác phục hồi message lỗi.

### 5.3 Checkpoint công việc dài

Với job xử lý nhiều batch, checkpoint cần phản ánh phần công việc đã commit. Ghi checkpoint trước khi kết quả bền vững có thể làm mất dữ liệu; ghi sau commit có thể khiến batch được chạy lại nếu process chết giữa hai bước. Trường hợp thứ hai cần idempotency hoặc transaction kết hợp dữ liệu và checkpoint.

Checkpoint nên có job ID, partition/range, version, thời điểm và trạng thái. Khi restart, worker cần tiếp tục từ checkpoint đã xác nhận và có thể kiểm tra lại batch cuối để xử lý kết quả chưa rõ.

## 6. Idempotency và deduplication để tránh nghiệp vụ lặp

Idempotency nghĩa là lặp lại cùng một thao tác logic không tạo thêm tác dụng phụ ngoài kết quả đã định. Nó rất quan trọng vì maintenance có thể làm mất response, khiến client hoặc broker gửi lại công việc.

Các kỹ thuật phổ biến:

- Idempotency key do client hoặc upstream tạo và giữ ổn định qua retry.
- Unique constraint trên transaction ID hoặc business key.
- Inbox/deduplication table lưu message ID đã xử lý.
- Outbox để phát event sau khi transaction nghiệp vụ commit.
- Version check hoặc compare-and-set để không áp dụng cập nhật cũ.
- API tra cứu kết quả theo idempotency key khi client không biết commit outcome.

Ví dụ bảng idempotency:

```sql
CREATE TABLE processed_operations (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    operation_type VARCHAR(50) NOT NULL,
    result_reference VARCHAR(100),
    completed_at TIMESTAMP NOT NULL
);
```

Ví dụ chỉ minh họa cấu trúc. Việc ghi idempotency record và thay đổi nghiệp vụ cần nằm trong cùng transaction hoặc có giao thức đảm bảo tương đương. Nếu record deduplication được ghi sau side effect, process có thể chết giữa hai bước và retry vẫn tạo duplicate.

Idempotency key cần có phạm vi, thời hạn lưu và semantics rõ. Nếu hết hạn quá sớm trong khi client còn retry, thao tác có thể được thực hiện lần nữa. Nếu key không phân biệt tenant hoặc loại thao tác, có thể vô tình gộp hai request hợp lệ khác nhau.

## 7. Bảo trì database và schema migration an toàn

Migration có thể chạy trong lúc phiên bản ứng dụng cũ và mới cùng phục vụ. Một thay đổi schema không tương thích có thể làm request thất bại hoặc cập nhật một phần.

### 7.1 Expand-and-contract

Một chiến lược phổ biến:

1. **Expand:** thêm cột/bảng/index mới theo cách code cũ vẫn hoạt động.
2. **Deploy compatible code:** phiên bản mới có thể đọc/ghi cả schema cũ và mới khi cần.
3. **Backfill:** chuyển dữ liệu theo batch có checkpoint và idempotency.
4. **Verify:** đối chiếu số lượng, hash, nullability và bất biến nghiệp vụ.
5. **Switch reads/writes:** chuyển dần sang cấu trúc mới.
6. **Contract:** chỉ xóa cấu trúc cũ sau khi mọi instance và consumer không còn phụ thuộc.

Không nên xóa cột hoặc đổi semantics ngay khi một phiên bản mới vừa được deploy nếu còn process cũ, job nền hoặc rollback path sử dụng schema cũ.

### 7.2 Backfill có thể resume

Backfill nên chia thành batch có giới hạn, lưu checkpoint sau khi batch được commit và dùng cập nhật idempotent. Nếu process bị restart:

- Batch đã commit không được tạo tác dụng phụ lần nữa.
- Batch chưa commit phải có thể chạy lại.
- Checkpoint không được tiến trước dữ liệu.
- Lỗi ở một record không được làm mất dấu toàn bộ batch nếu policy yêu cầu retry riêng.
- Có metric về processed, skipped, failed, retried và oldest pending.

### 7.3 Lock và thời gian giữ transaction

Migration giữ lock dài có thể chặn request và làm timeout tăng. Cần đo lock wait, transaction duration, replication lag và impact tới query đang chạy. Nếu migration không thể chạy online, cần maintenance window, drain write hoặc phương án read-only có thông báo.

## 8. Các thao tác bảo trì khác và rủi ro nghiệp vụ

### 8.1 Reindex và rebuild dữ liệu dẫn xuất

Khi reindex, dữ liệu có thể thay đổi trong lúc snapshot đang được quét. Nếu không bắt delta hoặc không có watermark, index mới có thể thiếu cập nhật phát sinh sau snapshot. Một quy trình an toàn thường cần snapshot point, change log/delta stream, replay tới watermark và chuyển alias/traffic sau khi đối chiếu.

### 8.2 Rotate credential hoặc certificate

Credential rotation có thể làm connection mới thất bại trong khi connection cũ còn sống. Nếu thu hồi credential cũ quá sớm, worker đang xử lý có thể mất kết nối giữa transaction. Dùng overlap window, rollout theo giai đoạn, xác minh client đã chuyển sang credential mới rồi mới thu hồi credential cũ.

### 8.3 Restart broker hoặc rebalance consumer

Rebalance có thể dừng consumer giữa lúc xử lý. Kiểm tra offset commit, message redelivery, in-flight processing và deduplication. Không commit offset trước khi output bền vững nếu semantics yêu cầu at-least-once.

### 8.4 Scale-in và node drain

Khi giảm capacity, scheduler có thể chuyển pod/worker trong lúc queue đang cao. Hãy kiểm tra drain timeout, disruption budget, số replica còn lại, worker concurrency và khả năng xử lý backlog. Một node drain đồng thời với dependency failover có thể tạo tác động lớn hơn từng sự kiện riêng lẻ.

## 9. Thiết kế kiểm thử maintenance có kiểm soát

### 9.1 Tạo transaction ledger trước khi bảo trì

Test harness nên ghi lại từng thao tác nghiệp vụ đã được xác nhận. Một record đối chiếu có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `transaction_id` | ID duy nhất của thao tác. |
| `idempotency_key` | Khóa giữ nguyên qua các lần retry. |
| `business_key` | Order ID, payment reference hoặc entity ID. |
| `ack_state` | Confirmed, accepted, rejected hoặc unknown. |
| `acknowledged_at` | Thời điểm nhận xác nhận theo UTC. |
| `expected_effects` | Bản ghi, event, object hoặc side effect phải có. |
| `payload_hash` | Hash nội dung chuẩn hóa để so sánh. |

Ledger nên nằm ngoài process hoặc hệ thống đang được restart. Nếu test harness và service cùng ghi vào một database duy nhất rồi database đó cũng bị thử nghiệm, bằng chứng có thể mất cùng target.

### 9.2 Tạo tải và kích hoạt maintenance

1. Ghi baseline SLI/SLO, request rate, latency, queue, worker count và error rate.
2. Tạo workload đại diện gồm request ngắn, request dài, transaction ghi và job nền.
3. Ghi transaction ID, idempotency key và trạng thái acknowledgment.
4. Kích hoạt đúng một thao tác maintenance theo phạm vi đã định.
5. Quan sát readiness, drain, process termination, connection reset, retry và message redelivery.
6. Tiếp tục gửi tải theo kế hoạch để kiểm tra request mới trong lúc instance thay thế.
7. Khi maintenance hoàn tất, đối chiếu ledger với database, broker, object và side effect.
8. Kiểm tra duplicate, missing, partial và unknown operation.
9. Lặp lại với điểm lỗi khác nhau nếu giả thuyết yêu cầu.
10. Xác minh backlog được xử lý, SLI trở lại mục tiêu và không còn worker cũ ghi dữ liệu.

### 9.3 Fault injection tại các điểm quan trọng

Các điểm có thể mô phỏng trong môi trường thử nghiệm:

- Dừng process sau khi nhận request nhưng trước commit.
- Dừng process sau commit nhưng trước khi trả response.
- Dừng worker sau commit nhưng trước broker acknowledgment.
- Reset connection trong lúc transaction đang chạy.
- Kích hoạt scale-in khi queue có backlog.
- Restart broker trong lúc consumer xử lý message.
- Dừng backfill giữa hai batch hoặc sau commit trước checkpoint.
- Làm cache/index unavailable trong lúc maintenance rebuild.

Mỗi kịch bản cần có target, thời lượng, cường độ, số mục tiêu, điều kiện dừng và cách gỡ fault. Không thử dừng process hoặc database production nếu không có phê duyệt và quy trình vận hành tương ứng.

## 10. Tiêu chí pass/fail cho bảo trì

| Tiêu chí | Pass | Fail |
| --- | --- | --- |
| Giao dịch đã xác nhận | Tất cả giao dịch durable đã xác nhận có kết quả đúng sau bảo trì. | Giao dịch đã xác nhận bị mất hoặc không thể đối soát. |
| Giao dịch lặp | Retry/redelivery không tạo duplicate side effect. | Cùng thao tác logic tạo nhiều đơn, charge, event hoặc cập nhật. |
| Giao dịch chưa rõ | Được tra cứu và phân loại trước retry. | Tự retry mù hoặc đánh dấu thành công/thất bại không có bằng chứng. |
| Worker/job | Có checkpoint, lease và resume an toàn. | Job bỏ sót batch hoặc xử lý lặp không kiểm soát. |
| Schema/data migration | Dữ liệu đạt invariant và code tương thích trong rollout. | Record thiếu, sai schema hoặc migration không thể resume. |
| Service availability | Error rate/latency nằm trong guardrail hoặc degraded mode đúng hợp đồng. | Vi phạm SLO ngoài ngưỡng hoặc mất chức năng quan trọng không kiểm soát. |
| Resource recovery | Queue/backlog drain và pool/thread ổn định. | Queue tăng mãi, worker leak hoặc tài nguyên không được giải phóng. |
| Evidence | Có ledger, log, metric và timeline có thể truy vết. | Không xác định được thao tác nào bị mất/trùng. |

Nếu không có ledger độc lập hoặc semantics acknowledgment chưa rõ, kết quả phải ghi `inconclusive` cho phần không thể chứng minh. Không coi test pass chỉ vì process restart thành công.

## 11. Ví dụ: rolling restart worker xử lý thanh toán

Giả sử một nhóm worker nhận message yêu cầu xác nhận thanh toán. Mỗi message có `paymentReference` và idempotency key. Worker cập nhật database, sau đó gửi acknowledgment cho broker.

Một rolling restart có thể xảy ra trong các thời điểm khác nhau:

**Trường hợp A — worker dừng trước commit:** transaction rollback hoặc chưa được tạo. Broker giao lại message. Worker mới xử lý lại một lần và hoàn tất. Đây là hành vi đúng nếu không có side effect bên ngoài đã xảy ra.

**Trường hợp B — commit thành công, worker dừng trước acknowledgment:** broker giao lại message. Worker mới tra idempotency key, nhận ra payment đã được xác nhận và không charge lần nữa; sau đó ack message. Đây là lý do deduplication phải được ghi bền vững cùng transaction nghiệp vụ.

**Trường hợp C — ack trước commit:** worker dừng sau ack nhưng trước commit. Broker không giao lại message, trong khi payment chưa được cập nhật. Đây là lỗi có thể làm mất nghiệp vụ.

**Trường hợp D — external provider đã charge, database chưa ghi kết quả:** kết quả không rõ. Worker mới phải tra provider bằng payment reference/idempotency key trước khi gửi charge mới.

Trong bài test, lưu transaction ledger độc lập, kích hoạt restart tại từng cửa sổ, rồi đối chiếu payment record, provider reference, broker offset và acknowledgment. Kiểm tra số charge thực tế bằng provider sandbox hoặc nguồn có thẩm quyền; không chỉ đếm số lần worker gọi hàm.

## 12. Metric và bằng chứng cần thu thập

| Nhóm | Metric/bằng chứng | Câu hỏi cần trả lời |
| --- | --- | --- |
| Maintenance | Start/end time, target, version, operator/automation ID | Thao tác nào diễn ra và trên phạm vi nào? |
| Lifecycle | SIGTERM, grace period, forced kill, restart count, readiness | Process có drain và thoát đúng quy trình không? |
| Request | In-flight, completion, timeout, reset, retry, duplicate request | Request đang chạy được xử lý thế nào? |
| Transaction | Commit/rollback, transaction ID, unknown outcome | Nghiệp vụ đã bền vững hay chưa? |
| Worker/broker | Message delivery, ack, redelivery, offset, lease, checkpoint | Công việc có bị mất hoặc lặp không? |
| Migration | Batch count, checkpoint, failed/skipped/retried record | Backfill có thể resume và đối chiếu không? |
| Data correctness | Missing, duplicate, state mismatch, invariant check | Kết quả cuối có đúng không? |
| Resources | Thread, connection, file descriptor, queue depth/age, memory | Tài nguyên có được giải phóng và backlog có drain không? |
| Service level | Availability, error rate, p95/p99, business success | SLI/SLO bị ảnh hưởng trong bao lâu? |

Gắn correlation ID và transaction ID xuyên log/trace. Timestamp nên lưu UTC và ghi nguồn thời gian; dùng sequence/offset để xác định thứ tự khi có thể. Tránh ghi payload, credential hoặc dữ liệu cá nhân không cần thiết.

## 13. Phục hồi sau bảo trì

Sau khi process hoặc node mới hoạt động, không nên lập tức coi toàn hệ thống đã ổn định. Cần kiểm tra:

- Instance mới đã nhận traffic đúng và instance cũ không còn xử lý việc mới.
- Connection pool được tạo lại trong giới hạn, không có connection stale.
- Worker đã resume từ checkpoint hợp lệ và không có hai owner cùng xử lý một partition/job.
- Outbox, queue, retry và dead-letter được xử lý theo policy.
- Cache/index được cập nhật hoặc rebuild tới watermark.
- Migration đã hoàn tất hoặc ở trạng thái có thể tiếp tục an toàn.
- Giao dịch unknown đã được đối soát.
- SLI/SLO trở lại ngưỡng trong cửa sổ ổn định đã định.

Nếu maintenance làm tăng backlog, đo thời gian drain và oldest age. Queue depth giảm không đủ nếu message bị chuyển sang dead-letter hoặc bị bỏ qua. Cần xác minh số công việc đã hoàn tất và các bất biến nghiệp vụ.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra pod Ready sau deploy | Bỏ sót request hoặc worker bị gián đoạn giữa thao tác. | Kiểm tra transaction ledger, queue và business invariant. |
| Dừng process ngay khi nhận lệnh | Request mới vẫn tới hoặc công việc đang chạy bị kill. | Mark unready, drain, stop intake và shutdown có deadline. |
| Ack message trước khi commit | Message mất nếu worker chết giữa hai bước. | Commit durable result rồi mới ack theo semantics của broker. |
| Commit rồi chết trước ack nhưng không dedupe | Redelivery tạo duplicate nghiệp vụ. | Idempotency key, unique constraint hoặc inbox pattern. |
| Retry khi commit outcome chưa rõ | Có thể thực hiện side effect lần thứ hai. | Tra transaction/provider reference trước khi retry. |
| Checkpoint trước khi dữ liệu bền vững | Worker bỏ qua phần công việc chưa commit. | Commit dữ liệu trước checkpoint hoặc dùng transaction chung. |
| Migration không idempotent | Restart giữa chừng làm dữ liệu bị cập nhật lặp. | Batch checkpoint, version và idempotent transformation. |
| Chỉ kiểm tra một instance | Bỏ sót worker cũ hoặc node khác còn nhận việc. | Kiểm tra toàn bộ target, scheduler, consumer và routing. |
| Không chờ backlog drain | Hệ thống được coi là ổn định khi còn công việc tồn đọng. | Theo dõi queue age, DLQ và business completion. |

## 15. Checklist trước khi chấp nhận kết quả

- [ ] Ranh giới nhận, durable acceptance và business completion được định nghĩa.
- [ ] Inventory thao tác bảo trì và điểm có thể gián đoạn đã được lập.
- [ ] Readiness removal, drain, shutdown signal và grace period được kiểm tra.
- [ ] Request in-flight và connection reset có hành vi retry/unknown rõ ràng.
- [ ] Worker ack sau khi kết quả bền vững theo semantics đã chọn.
- [ ] Message redelivery, lease expiry và checkpoint được kiểm tra.
- [ ] Idempotency/deduplication bảo vệ side effect khi retry.
- [ ] Migration/backfill có checkpoint và có thể resume an toàn.
- [ ] Ledger độc lập ghi giao dịch đã xác nhận trước và trong maintenance.
- [ ] Missing, duplicate, partial và unknown operation được đối chiếu.
- [ ] Thread, connection, file descriptor và queue được giải phóng/drain đúng.
- [ ] SLI/SLO và business invariant đạt sau maintenance.
- [ ] Có timeline, log, metric, transaction ID và bằng chứng tái kiểm tra.

## Kết luận

Thao tác bảo trì có thể làm gián đoạn request, transaction, message và job nền ở những thời điểm khác nhau; lỗi nguy hiểm nhất thường nằm giữa commit và response/acknowledgment. Cần xác định ranh giới xác nhận nghiệp vụ, drain và shutdown có giới hạn, checkpoint đúng thứ tự, dùng idempotency/deduplication và đối soát các kết quả chưa rõ. Kiểm thử phải tiêm lỗi tại từng cửa sổ bảo trì, so sánh transaction ledger với dữ liệu và side effect sau đó, rồi xác minh queue, tài nguyên và SLI/SLO đã trở lại trạng thái ổn định.
