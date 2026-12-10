# Mất kết nối, database restart và transaction đang xử lý

*Chương: Database và toàn vẹn*

Một transaction có thể đang đọc, ghi hoặc chờ commit đúng lúc ứng dụng mất kết nối đến database. Sự cố có thể đến từ network interruption, database process restart, node failover, connection pool giữ connection cũ, proxy đóng socket hoặc timeout ở client. Điều nguy hiểm nhất thường không phải lỗi kết nối tự thân mà là **ứng dụng không biết transaction đã commit hay chưa**. Nếu retry mù quáng, một giao dịch có thể được thực hiện hai lần; nếu coi mọi lỗi là rollback, ứng dụng có thể báo thất bại trong khi dữ liệu đã được ghi; nếu connection cũ tiếp tục được dùng, lỗi có thể lan sang nhiều request.

Bài học này hướng dẫn thiết kế kiểm thử cho tình huống database mất kết nối hoặc restart trong lúc transaction đang chạy. Trọng tâm là xác định transaction đang ở giai đoạn nào, phân biệt rollback chắc chắn với kết quả chưa rõ, xác minh dữ liệu sau recovery/failover, quản lý connection pool, retry an toàn và thu thập bằng chứng theo RTO/RPO cùng SLI/SLO.

Trong phạm vi VALIDATION_TESTING_TYPE_RELIABILITY_TEST, một kịch bản đạt yêu cầu phải trả lời được: thao tác nào đã commit, thao tác nào bị rollback, thao tác nào chưa thể xác định; dữ liệu cuối có giữ invariant không; ứng dụng có kết nối lại đúng node và đúng vai trò không; request có bị nhân đôi không; và dịch vụ có phục hồi trong mục tiêu đã định không.

## 1. Hiểu các điểm xảy ra lỗi trong vòng đời transaction

Một transaction thường đi qua các giai đoạn: lấy connection, bắt đầu transaction, đọc dữ liệu, thực hiện ghi, kiểm tra constraint, gửi lệnh commit, database ghi log bền vững, xác nhận commit và ứng dụng trả response cho caller. Mất kết nối ở mỗi giai đoạn có ý nghĩa khác nhau.

| Điểm lỗi | Điều có thể đã xảy ra | Cách phân loại ban đầu |
|---|---|---|
| Trước khi gửi BEGIN | Database chưa nhận transaction | Chưa bắt đầu, có thể retry theo policy |
| Sau BEGIN, trước statement ghi | Session có transaction mở | Có thể rollback khi session bị đóng |
| Sau một hoặc nhiều write, trước COMMIT | Write có thể mới nằm trong transaction chưa commit | Cần xác minh rollback |
| Khi gửi COMMIT | Database có thể chưa nhận, đang xử lý hoặc đã commit | Outcome unknown |
| Sau commit bền vững, trước ACK đến client | Dữ liệu có thể đã commit nhưng client không biết | Outcome unknown từ góc nhìn caller |
| Sau ACK commit, trước response API | Database đã xác nhận commit; response ứng dụng có thể mất | Retry phải trả cùng kết quả |
| Sau response thành công | Caller đã nhận kết quả | Kiểm tra tính bền vững qua restart/failover |

**Không suy ra transaction rollback chỉ từ việc client nhận timeout hoặc connection reset.** Khi lỗi xuất hiện trong lúc COMMIT, database có thể đã commit nhưng ACK bị mất trên đường truyền. Ứng dụng chỉ biết rằng không nhận được xác nhận; trạng thái thực tế phải được tra cứu bằng transaction reference, operation ID hoặc idempotency key.

### 1.1. Phân biệt lỗi kết nối và lỗi transaction

Lỗi kết nối là lỗi ở transport/session: socket đóng, timeout, connection reset, DNS/network failure hoặc server không còn nhận kết nối. Lỗi transaction là kết quả của logic database: deadlock victim, serialization failure, constraint violation, statement timeout hoặc explicit rollback.

Hai nhóm có retry semantics khác nhau. Một deadlock victim thường có kết quả rollback rõ ràng cho transaction bị chọn làm victim và có thể retry toàn bộ transaction theo giới hạn. Một connection loss trong COMMIT có thể để lại outcome unknown. Một constraint violation thường là lỗi nghiệp vụ hoặc dữ liệu, không nên retry nguyên trạng vô hạn.

Ghi lại SQLSTATE/vendor error code nếu driver cung cấp, exception class, phase của transaction, connection identity, database endpoint/role và correlation ID. Không gom mọi lỗi thành một nhãn “database unavailable”.

### 1.2. Transaction atomicity và ranh giới bên ngoài

Trong một database hỗ trợ transaction ACID, các thay đổi trong cùng transaction được commit như một đơn vị hoặc rollback như một đơn vị theo semantics của engine. Điều đó không tự bao gồm email đã gửi, message đã publish sang broker, request payment provider hoặc file đã ghi ở object storage.

Nếu ứng dụng thực hiện external side effect giữa các statement và database transaction sau đó rollback, hệ thống có thể rơi vào trạng thái lệch. Dùng transactional outbox, saga, idempotent consumer hoặc compensation để quản lý các bước ngoài transaction.

## 2. Điều gì xảy ra khi database mất kết nối

### 2.1. Network interruption khi transaction đang mở

Khi TCP connection bị ngắt, database có thể phát hiện ngay hoặc chỉ phát hiện sau timeout/keepalive. Session bị kết thúc thường làm transaction chưa commit bị rollback, nhưng thời điểm giải phóng lock và phát hiện disconnect phụ thuộc engine, network và cấu hình timeout.

Ứng dụng có thể vẫn giữ object connection trong pool dù socket đã chết. Request kế tiếp lấy connection đó có thể gặp lỗi ngay khi gửi statement. Pool phải loại bỏ connection hỏng, không trả nó về trạng thái idle có thể tái sử dụng và tạo connection mới theo backoff có giới hạn.

### 2.2. Database process restart

Khi database process dừng, session đang mở mất hiệu lực. Transaction chưa commit không được coi là đã hoàn tất. Khi database khởi động lại, engine thực hiện crash recovery theo cơ chế log của nó: áp dụng các thay đổi đã commit nhưng chưa được checkpoint đầy đủ và loại bỏ hoặc undo các thay đổi chưa commit theo implementation.

Ứng dụng cần chờ database báo sẵn sàng nhận workload, xác minh endpoint/role và chỉ sau đó mở connection mới. Process đã lên không nhất thiết đồng nghĩa recovery đã hoàn tất, replica đã theo kịp hoặc mọi dependency đã sẵn sàng.

### 2.3. Primary failover

Trong hệ thống HA, một replica có thể được promote thành primary khi node cũ gặp sự cố. Client cần kết nối đến endpoint có vai trò ghi phù hợp. Connection đang mở đến primary cũ không nên được tái sử dụng sau failover.

Failover cần fencing hoặc cơ chế tương đương để ngăn primary cũ tiếp tục nhận write khi primary mới đã hoạt động. Nếu hai node cùng nhận write do split brain, dữ liệu có thể phân nhánh hoặc mất tính nhất quán.

Với replication bất đồng bộ, transaction đã được primary cũ xác nhận có thể chưa có trên replica được promote. Khi đó RPO có thể lớn hơn 0 và caller có thể đã nhận thành công cho một write không còn xuất hiện trên primary mới. Bài test phải xác minh semantics thực tế của hệ thống, không giả định mọi commit ACK đều được replicate đồng bộ.

### 2.4. Proxy, load balancer và connection pool

Proxy hoặc load balancer có thể đóng idle connection, reset connection trong failover hoặc tiếp tục giữ route cũ trong một khoảng thời gian. Connection pool có thể phát connection đã stale cho nhiều request cùng lúc.

Theo dõi pool size, active/idle, pending acquire, validation failure, connection lifetime, idle timeout, reconnect rate và pool wait time. Kiểm tra pool có loại bỏ connection lỗi, làm mới DNS/endpoint theo cách được hỗ trợ và tránh tạo reconnect storm khi database vừa hồi phục.

## 3. Xác định transaction outcome: committed, rolled back hay unknown

Đây là quyết định quan trọng nhất của bài test.

- **Committed:** có bằng chứng đáng tin cậy rằng transaction đã commit theo database hoặc operation ledger.
- **Rolled back:** có bằng chứng transaction không commit và mọi write nội bộ thuộc transaction đã bị loại bỏ.
- **Outcome unknown:** client không nhận được bằng chứng đủ để xác định một trong hai trạng thái.

Không được chuyển OUTCOME_UNKNOWN thành FAILED hoặc ROLLED_BACK chỉ vì hết timeout. Cũng không được báo SUCCEEDED chỉ vì ứng dụng đã gửi lệnh COMMIT.

### 3.1. Vì sao COMMIT timeout tạo kết quả chưa rõ

Một trình tự điển hình:
1. Ứng dụng gửi COMMIT.
2. Database ghi commit record bền vững.
3. Database gửi ACK.
4. Network bị ngắt trước khi ACK đến ứng dụng.
5. Ứng dụng nhận connection reset hoặc timeout.

Database có thể đã commit. Nếu ứng dụng gửi lại transaction với một operation ID mới, tác dụng phụ có thể bị nhân đôi. Nếu ứng dụng đánh dấu request thất bại và không cho tra cứu, caller có thể gửi lại thao tác không an toàn.

### 3.2. Cách xác minh outcome

Dùng một business operation ID hoặc idempotency key ổn định được lưu cùng business record trong transaction. Sau reconnect, ứng dụng truy vấn operation record:
- Nếu record ở trạng thái completed và có result reference, trả lại kết quả cũ.
- Nếu record không tồn tại và có bằng chứng transaction cũ không thể còn commit, có thể cho phép retry.
- Nếu trạng thái còn pending hoặc hệ thống chưa có consistency đủ để kết luận, tiếp tục reconciliation.
- Nếu dữ liệu được replicate bất đồng bộ, cần chờ replica/primary mới ổn định theo contract trước khi kết luận record không tồn tại.

Truy vấn “không tìm thấy record” ngay sau failover không phải lúc nào cũng chứng minh transaction chưa commit; record có thể chưa replicate hoặc query đang đọc replica trễ.

### 3.3. Operation ledger và idempotency

Một bảng operation ledger có thể lưu operation ID, idempotency key, request fingerprint, trạng thái, kết quả, thời điểm bắt đầu/kết thúc, attempt number và business reference. Tạo unique constraint trên idempotency key hoặc operation ID trong phạm vi nghiệp vụ.

Cùng một key với cùng fingerprint phải trả lại trạng thái/kết quả hiện có. Cùng key nhưng payload khác phải bị từ chối hoặc trả conflict theo API contract. Idempotency record phải sống lâu hơn retry window, queue retention và thời gian reconciliation sau outage.

## 4. Thiết kế transaction an toàn khi mất kết nối

### 4.1. Giữ transaction ngắn

Transaction dài giữ lock và connection lâu, làm tăng xác suất gặp lỗi trong lúc restart/failover. Đọc dữ liệu cần thiết, kiểm tra invariant và ghi thay đổi trong một transaction ngắn, rõ ràng. Không giữ transaction mở trong lúc chờ người dùng, gọi dịch vụ ngoài hoặc thực hiện tác vụ lâu.

### 4.2. Gắn operation ID với thay đổi nghiệp vụ

Mọi write có khả năng được retry nên liên kết với operation ID ổn định. Ví dụ tạo order, ledger entry hoặc reservation có unique key theo operation. Nhờ đó, nếu client không biết commit đã xảy ra, request gửi lại có thể phát hiện tác dụng phụ cũ.

### 4.3. Commit business state và operation result nguyên tử

Khi có thể, lưu business effect và trạng thái operation trong cùng database transaction:

~~~sql
BEGIN;

INSERT INTO operation_ledger (
    operation_id,
    idempotency_key,
    request_fingerprint,
    state
)
VALUES (
    :operation_id,
    :idempotency_key,
    :request_fingerprint,
    'PROCESSING'
)
ON CONFLICT (idempotency_key) DO NOTHING;

-- Read the existing operation and verify its request fingerprint.
-- If the key already has a completed result, return that result.

INSERT INTO business_records (
    business_id,
    operation_id,
    amount
)
VALUES (
    :business_id,
    :operation_id,
    :amount
)
ON CONFLICT (operation_id) DO NOTHING;

UPDATE operation_ledger
SET state = 'COMPLETED',
    result_reference = :business_id,
    completed_at = CURRENT_TIMESTAMP
WHERE operation_id = :operation_id
  AND state = 'PROCESSING';

COMMIT;
~~~

Đây là pseudocode; cần điều chỉnh cú pháp, isolation level, khóa và cách xử lý conflict theo database engine. Nếu bước cuối không cập nhật đúng một operation, transaction cần rollback hoặc đọc lại trạng thái theo protocol. Không dựa duy nhất vào application-level “check rồi insert” vì hai request có thể cùng vượt qua check trước khi một bên ghi.

### 4.4. Tránh giữ transaction qua network call

Không mở transaction, giữ row lock rồi gọi payment provider hoặc service khác qua network trong lúc chờ response. Nếu network chậm, lock và connection bị giữ lâu; nếu database restart sau khi provider đã hoàn tất, local transaction có thể rollback trong khi external side effect vẫn tồn tại.

Thay vào đó, ghi intent bền vững, commit, gọi provider bằng idempotency key, rồi ghi kết quả bằng transaction tiếp theo. Dùng outbox để publish event sau commit và reconciliation để giải quyết kết quả không rõ.

## 5. Connection pool và reconnect behavior

### 5.1. Loại bỏ connection hỏng

Sau lỗi transport hoặc lỗi server khiến session mất hiệu lực, connection phải được đánh dấu unusable và loại khỏi pool. Không chỉ bắt exception rồi trả connection về pool. Driver/pool có thể có API riêng để invalidate connection; sử dụng đúng contract của thư viện.

### 5.2. Validation và lifetime

Pool có thể kiểm tra connection trước khi cấp, dùng keepalive, giới hạn idle lifetime hoặc đặt maximum lifetime ngắn hơn timeout của network middlebox. Validation query cũng có chi phí và có thể tạo burst; cấu hình phải dựa trên hành vi môi trường.

### 5.3. Exponential backoff và jitter

Khi database restart, hàng trăm instance reconnect cùng lúc có thể tạo connection storm. Dùng backoff tăng dần, jitter, giới hạn số lần thử, reconnect concurrency limit và circuit breaker hoặc readiness gate phù hợp. Không retry mỗi millisecond hoặc để request queue tăng vô hạn.

### 5.4. Readiness khác với liveness

Process database hoặc application có thể còn sống nhưng chưa sẵn sàng phục vụ workload. Readiness cần phản ánh trạng thái kết nối, role primary/replica, recovery status và khả năng thực hiện operation tối thiểu theo thiết kế. Liveness chỉ trả lời process còn hoạt động hay không; không dùng liveness để ép restart liên tục khi database đang recovery bình thường.

### 5.5. Connection cũ sau failover

Sau failover, connection có thể trỏ đến node cũ, node read-only hoặc endpoint chưa cập nhật. Kiểm tra endpoint được resolve sau failover, node có role đúng cho operation, connection cũ bị invalidated, request ghi không bị gửi nhầm sang replica read-only, DNS/cache refresh không route về primary cũ và pool không tạo quá nhiều connection cùng lúc.

## 6. Retry an toàn sau database outage

Retry phải dựa trên loại lỗi và mức độ chắc chắn của transaction outcome.

| Tình huống | Hướng xử lý |
|---|---|
| Connection lỗi trước khi transaction bắt đầu | Có thể retry toàn bộ operation theo budget |
| Deadlock hoặc serialization failure có rollback rõ | Retry toàn transaction với backoff |
| Statement timeout nhưng transaction vẫn mở | Rollback/đóng transaction theo driver contract trước khi retry |
| Connection loss trước write, rollback đã xác minh | Retry operation theo idempotency policy |
| Connection loss trong COMMIT | Đánh dấu outcome unknown và reconcile |
| Commit ACK đã nhận nhưng API response mất | Trả lại kết quả theo operation ID |
| Constraint/validation failure | Không retry nguyên trạng nếu dữ liệu không đổi |
| Primary failover, commit status chưa rõ | Chờ role ổn định và reconcile trước retry |

### 6.1. Retry toàn transaction

Nếu engine trả lỗi yêu cầu retry transaction, thực hiện lại toàn bộ unit of work từ đầu. Không tiếp tục giữa transaction đã bị rollback. Mỗi attempt phải dùng cùng operation ID/idempotency key và kiểm tra kết quả hiện tại trước khi tạo side effect.

### 6.2. Retry budget và deadline

Giới hạn số attempt, tổng thời gian retry và thời gian reconciliation. Mỗi attempt dùng timeout phù hợp với operation deadline. Backoff nên tăng dần và thêm jitter để giảm đồng bộ reconnect. Khi hết budget, trả trạng thái pending/manual review hoặc lỗi có thể giải thích, không tiếp tục retry vô hạn.

### 6.3. Không retry tất cả lỗi như nhau

Phân loại transient, permanent, conflict, authentication/configuration và unknown outcome. Lỗi credential hết hạn hoặc schema mismatch không được chữa bằng retry liên tục. Connection refused trong lúc restart có thể transient; unique constraint conflict có thể là duplicate đã được xử lý hoặc lỗi nghiệp vụ cần phân tích.

### 6.4. Không retry với idempotency key mới

Nếu một payment, order hoặc reservation chưa rõ đã commit chưa, key mới có thể tạo side effect thứ hai. Giữ key gắn với ý định nghiệp vụ ban đầu. Nếu caller thực sự muốn một operation mới, phải tạo operation ID mới sau khi xác định operation cũ đã kết thúc.

## 7. Isolation level, lock và transaction đang mở

Isolation level ảnh hưởng cách các transaction đồng thời quan sát dữ liệu, nhưng không làm biến mất sự không chắc chắn khi kết nối bị ngắt.

- **Read committed:** mỗi statement có thể thấy snapshot mới theo semantics engine; transaction có thể đọc giá trị khác nhau giữa các statement.
- **Repeatable read/snapshot isolation:** transaction giữ snapshot theo semantics engine; write conflict có thể xuất hiện khi commit.
- **Serializable:** engine có thể từ chối transaction để bảo toàn serializability; ứng dụng cần retry toàn transaction theo hướng dẫn engine.
- **Explicit locking:** row/table/advisory lock có thể giữ tài nguyên đến commit/rollback hoặc session end.

Khi session chết, engine thường giải phóng lock sau khi xác định session đã kết thúc và xử lý rollback. Nhưng thời gian phát hiện dead connection có thể dài nếu network partition không được phát hiện ngay.

Test cần đo thời gian từ disconnect đến session được database phát hiện đã chết, transaction được rollback, lock được giải phóng, connection pool loại connection, request đang chờ được giải phóng hoặc fail và hệ thống trở lại trạng thái ổn định.

Không chỉ kiểm tra response error. Một transaction bị bỏ lại hoặc lock giữ lâu có thể làm request khác treo sau khi lỗi kết nối ban đầu đã kết thúc.

## 8. Crash recovery và database restart

### 8.1. Restart có kế hoạch

Planned restart thường cho phép drain connection, từ chối workload mới, hoàn tất hoặc hủy transaction đang chạy rồi dừng database. Test cần xác minh readiness chuyển trạng thái phù hợp, request mới được backpressure, transaction hiện tại kết thúc theo contract và client reconnect sau khi node sẵn sàng.

### 8.2. Crash hoặc kill process

Crash bất ngờ không có giai đoạn drain. Transaction đang mở có thể bị mất session. Sau restart, engine thực hiện recovery dựa trên log và checkpoint. Xác minh transaction đã commit trước crash còn tồn tại theo durability contract; transaction chưa commit không để lại business effect một phần.

Không dùng thao tác kill hoặc crash trên production. Chạy trong môi trường test được phê duyệt, có snapshot/backup và kế hoạch khôi phục.

### 8.3. Recovery time

Đo các mốc riêng:
- T0: fault được kích hoạt.
- T1: ứng dụng/database phát hiện lỗi.
- T2: database bắt đầu restart hoặc failover.
- T3: recovery hoàn tất.
- T4: endpoint/role sẵn sàng.
- T5: ứng dụng có connection hợp lệ.
- T6: operation probe thành công.
- T7: backlog đã drain và latency trở về ngưỡng ổn định.

RTO nên đo từ thời điểm dịch vụ bị gián đoạn theo định nghĩa đã thống nhất đến khi workload quan trọng phục vụ lại được. Không chỉ dùng thời điểm process báo “started”.

### 8.4. Durability và RPO

RPO là lượng dữ liệu tối đa có thể mất theo mục tiêu khôi phục. Đo bằng transaction đã được xác nhận trước sự cố nhưng không xuất hiện sau recovery/failover, trong đúng phạm vi replication và durability contract.

Dùng sequence hoặc ledger ID tăng đơn điệu, commit timestamp và acknowledgement record để xác định khoảng mất dữ liệu. Không suy RPO từ thời gian restart. Nếu có transaction ACK nhưng mất sau promote replica, ghi nhận đây là durability/failover behavior và so với RPO đã công bố.

## 9. Failover, replication và split brain

### 9.1. Đồng bộ và bất đồng bộ

Replication đồng bộ có thể yêu cầu replica xác nhận trước khi primary ACK commit, tùy cấu hình và semantics. Điều này thường giảm nguy cơ mất transaction đã xác nhận nhưng có thể tăng commit latency và giảm availability khi replica không sẵn sàng.

Replication bất đồng bộ cho phép primary ACK trước khi replica nhận log. Failover sang replica trễ có thể mất một phần transaction gần nhất. Bài test phải ghi replication mode, lag, acknowledgement policy và failover promotion policy.

### 9.2. Fencing primary cũ

Khi primary mới được promote, hệ thống phải ngăn primary cũ tiếp tục nhận write. Fencing có thể dựa trên quorum, lease/epoch, storage-level fencing hoặc cơ chế HA của database. Kiểm tra write đến primary cũ bị từ chối hoặc node cũ bị cô lập trước khi node mới nhận write.

### 9.3. Read-after-failover

Sau promote, read replica hoặc cache có thể trả dữ liệu cũ. Xác minh consistency contract: read-after-write, monotonic read hoặc eventual convergence. Nếu client được route sang replica, có thể cần read-your-writes token, sticky routing hoặc truy vấn primary cho thao tác cần consistency mạnh.

### 9.4. Split brain và dual writer

Tạo test có kiểm soát để xác minh hai node không cùng được coi là primary. Kiểm tra epoch/term, role, write rejection và dữ liệu sau khi cluster hội tụ. Không chỉ xem dashboard hiển thị một primary; cần evidence ở phía database và write path.

## 10. Fault injection cho database connection và transaction

Fault phải được đặt ở điểm xác định trong vòng đời transaction. Ghi fault ID, trigger, start/end time, target connection/node và operation ID.

Các phương pháp trong môi trường test:
- Proxy/network fault để drop, delay hoặc reset traffic giữa app và database.
- Terminate một session/connection test cụ thể.
- Restart database service theo quy trình test.
- Stop một database node để kích hoạt failover.
- Chặn kết nối đến primary cũ trong thời gian promotion.
- Inject latency vào connection acquire hoặc database response.
- Làm gián đoạn ACK path sau khi server xử lý commit để mô phỏng kết quả chưa rõ.
- Giới hạn pool hoặc dependency connection để kiểm tra backpressure.

Không inject fault đồng thời ở nhiều tầng nếu mục tiêu là xác định nguyên nhân của một biến. Chạy từng fault riêng trước, sau đó mới kết hợp kịch bản outage phức hợp.

### 10.1. Ma trận điểm tiêm lỗi

| ID | Điểm tiêm lỗi | Kết quả cần xác minh |
|---|---|---|
| DB-01 | Trước khi lấy connection | Request fail/retry có kiểm soát |
| DB-02 | Sau lấy connection, trước BEGIN | Connection bị loại nếu hỏng |
| DB-03 | Sau BEGIN, trước write | Transaction được rollback khi session chết |
| DB-04 | Sau write, trước COMMIT | Không có business effect một phần |
| DB-05 | Trong lúc gửi COMMIT | Outcome unknown được reconcile |
| DB-06 | Sau commit bền vững, trước ACK | Retry không tạo giao dịch trùng |
| DB-07 | Sau ACK, trước response API | Caller nhận lại cùng kết quả |
| DB-08 | Database restart khi transaction mở | Recovery và lock cleanup đúng |
| DB-09 | Primary failover khi nhiều request chạy | Role mới hợp lệ, request được phục hồi |
| DB-10 | Connection pool chứa connection stale | Connection lỗi bị loại, pool hồi phục |
| DB-11 | Replica lag trong failover | RPO và read consistency được xác minh |
| DB-12 | Network partition với primary cũ | Fencing ngăn dual writer |
| DB-13 | Reconnect storm sau recovery | Backoff/jitter và pool không quá tải |
| DB-14 | Long-running transaction giữ lock | Timeout/rollback giải phóng lock |
| DB-15 | Queue/outbox publish đang chờ | Event không mất hoặc bị phát trùng ngoài contract |

### 10.2. Barrier và deterministic timing

Dùng test hook, barrier, latch hoặc proxy có thể điều khiển để dừng worker ngay trước COMMIT, sau khi gửi COMMIT hoặc sau khi nhận ACK. Tránh sleep cố định để đoán transaction đang ở đúng điểm.

Fake dependency có thể ghi nhận đã nhận statement, đã commit hay chưa và có gửi ACK hay không. Với database thật, dùng transaction marker và audit query để đối chiếu. Lưu trace timeline để tái tạo thứ tự sự kiện.

## 11. Kịch bản kiểm thử chi tiết

### 11.1. Disconnect trước khi có write

1. Client bắt đầu operation bằng idempotency key K.
2. Service lấy connection.
3. Inject connection reset trước BEGIN hoặc trước statement đầu.
4. Xác minh connection bị invalidate.
5. Retry cùng K theo policy.
6. Kiểm tra một operation và tối đa một business effect.

### 11.2. Disconnect sau write nhưng trước COMMIT

1. Mở transaction và ghi business record cùng operation marker.
2. Dừng worker trước COMMIT.
3. Terminate connection hoặc database session.
4. Đợi server xác nhận session kết thúc.
5. Truy vấn từ connection mới.
6. Xác minh transaction rollback toàn bộ và lock được giải phóng.
7. Retry cùng operation ID nếu policy cho phép.
8. Đối soát không có partial write hoặc duplicate.

### 11.3. Mất ACK trong COMMIT

1. Gửi transaction có idempotency key K.
2. Cho database thực hiện COMMIT.
3. Drop ACK trên đường về client sau khi database đã xử lý.
4. Client ghi nhận OUTCOME_UNKNOWN.
5. Client truy vấn operation ledger bằng K.
6. Nếu đã commit, trả result reference cũ.
7. Nếu xác minh rollback, retry theo policy.
8. Kiểm tra chỉ một business effect tồn tại.

Đây là kịch bản bắt buộc phải phân biệt trạng thái server với trạng thái client. Không ép kết quả thành rollback chỉ vì test harness làm mất ACK.

### 11.4. Restart database trong transaction đang mở

1. Tạo workload nền với operation ID và sequence.
2. Mở transaction test, thực hiện một số write chưa commit.
3. Kích hoạt restart/crash trong môi trường được phép.
4. Ghi thời gian phát hiện outage, restart, recovery và readiness.
5. Khi database sẵn sàng, mở connection mới.
6. Kiểm tra transaction chưa commit không để lại dữ liệu một phần.
7. Kiểm tra transaction đã commit trước fault còn tồn tại theo durability contract.
8. Kiểm tra lock, session và connection pool đã được dọn.
9. Chạy workload tiếp tục và đo thời gian phục hồi.

### 11.5. Primary failover

1. Ghi lại primary hiện tại, replica role và replication lag.
2. Tạo transaction có marker tăng đơn điệu.
3. Kích hoạt failover theo cơ chế của môi trường test.
4. Xác minh node mới được promote và primary cũ bị fence.
5. Kiểm tra application pool loại connection cũ.
6. Kiểm tra write đến đúng primary mới.
7. Đối chiếu transaction ACK trước fault với dữ liệu sau promote.
8. Đo RPO, RTO, backlog và consistency convergence.
9. Kiểm tra không có dual writer hoặc duplicate operation.

### 11.6. Reconnect storm

1. Dùng nhiều app instance với pool có kích thước xác định.
2. Làm database unavailable trong khoảng có giới hạn.
3. Khôi phục database.
4. Quan sát reconnect rate, pending acquire và connection creation.
5. Xác minh backoff/jitter phân tán nỗ lực kết nối.
6. Kiểm tra database không bị quá tải bởi reconnect.
7. Đo thời gian pool và workload trở lại bình thường.

## 12. Kiểm tra tính toàn vẹn dữ liệu sau recovery

Không chỉ xác minh database có thể nhận query. Cần kiểm tra business state sau khi transaction đang xử lý bị gián đoạn.

Các invariant mẫu:
- Mỗi operation ID tạo tối đa một business record.
- Tổng debit và credit trong ledger cân bằng theo quy tắc nghiệp vụ.
- Số dư được tính lại từ ledger không lệch với materialized balance ngoài sai số/độ trễ đã công bố.
- Reservation không vượt capacity.
- Không có trạng thái operation COMPLETED nhưng thiếu business effect.
- Không có business effect đã commit nhưng operation ledger vẫn mãi PROCESSING mà không có reconciliation.
- Không có sequence/version bị lùi hoặc trùng.
- Outbox event tương ứng với business transaction được commit đầy đủ.
- Consumer dedup event theo key/version.
- Không có transaction mở hoặc lock tồn tại vượt giới hạn sau recovery.

Dùng independent query hoặc reconciliation job để đối chiếu nguồn dữ liệu chuẩn. Nếu hệ thống có eventual consistency, chờ đúng convergence window rồi mới đánh giá; ghi thời điểm quan sát và giới hạn chờ.

### 12.1. Kiểm tra partial commit

Nếu một business operation ghi nhiều bảng trong cùng transaction, xác minh tất cả thay đổi cùng tồn tại hoặc cùng vắng mặt theo atomicity. Không chỉ kiểm tra bảng chính. Ví dụ order, order items, inventory reservation và operation ledger phải khớp theo transaction boundary đã thiết kế.

### 12.2. Kiểm tra sequence gap

Sequence ID có thể có gap hợp lệ do sequence generator không transactional hoặc do rollback. Không kết luận corruption chỉ vì ID bị nhảy. Thay vào đó, dùng operation ledger hoặc business marker để xác định operation nào đã được nhận, commit và hoàn tất.

### 12.3. Đối chiếu outbox và broker

Nếu transaction commit business state và outbox row cùng lúc, publisher có thể gửi event ít nhất một lần. Consumer cần deduplicate. Sau restart, kiểm tra outbox row chưa publish vẫn được gửi; event đã gửi nhưng ACK mất có thể được gửi lại nhưng không tạo duplicate business effect.

## 13. Observability và SLI/SLO

Gắn operation ID, attempt ID, transaction reference, connection pool name, database endpoint/role, node/epoch, SQLSTATE/error class, transaction phase, retry number, fault ID và trace ID vào log/trace. Không ghi credential, connection string hoặc dữ liệu nhạy cảm.

Metrics hữu ích:

| Metric | Ý nghĩa |
|---|---|
| db_connection_acquire_seconds | Thời gian chờ lấy connection |
| db_pool_active / db_pool_idle | Mức sử dụng pool |
| db_pool_pending | Số request chờ connection |
| db_connection_invalidated_total | Connection bị loại do lỗi |
| db_reconnect_attempts_total | Số lần reconnect |
| db_transaction_started_total | Transaction bắt đầu |
| db_transaction_committed_total | Transaction commit được xác nhận |
| db_transaction_rolled_back_total | Transaction rollback được xác nhận |
| db_transaction_outcome_unknown | Transaction cần reconciliation |
| db_transaction_duration_seconds | Thời lượng transaction |
| db_lock_wait_seconds | Thời gian chờ lock |
| db_deadlock_total | Số deadlock |
| db_failover_total | Số lần failover |
| db_replication_lag_seconds | Độ trễ replication |
| db_recovery_duration_seconds | Thời gian database recovery |
| db_readiness_duration_seconds | Thời gian đến readiness |
| db_reconnect_queue_depth | Số request chờ reconnect |
| business_duplicate_suppressed_total | Duplicate được idempotency ngăn |
| business_invariant_violation_total | Vi phạm invariant dữ liệu |

Tránh dùng operation ID hoặc transaction ID làm label metrics vì cardinality cao; lưu chúng trong log/trace.

SLI có thể đo tỷ lệ transaction có outcome xác định trong deadline, tỷ lệ business operation hoàn tất không duplicate, thời gian reconnect, tỷ lệ request phục hồi sau outage, lock cleanup time và thời gian drain backlog. SLO cần định nghĩa rõ phạm vi transaction quan trọng, cửa sổ đo và mẫu số. Không tính OUTCOME_UNKNOWN là rollback thành công.

### 13.1. RTO

Định nghĩa thời điểm bắt đầu gián đoạn và thời điểm dịch vụ phục vụ lại operation quan trọng. Tính cả database recovery, failover, endpoint/role update, connection pool refresh và backlog drain nếu mục tiêu nghiệp vụ yêu cầu.

### 13.2. RPO

Dùng transaction marker đã nhận ACK trước sự cố và so sánh với dữ liệu còn lại sau recovery/failover. Ghi rõ replication mode, commit acknowledgement semantics và thời điểm chụp evidence. Không chỉ dùng replica lag metric để kết luận RPO thực tế.

### 13.3. Alert

Alert có thể dựa trên pool pending kéo dài, reconnect storm, outcome unknown vượt deadline, replication lag vượt ngưỡng, recovery vượt RTO, acknowledged transaction bị thiếu sau failover, lock không được giải phóng hoặc business invariant violation. Mỗi alert cần gắn run/fault ID trong môi trường test để đối chiếu timeline.

## 14. Mẫu đặc tả database failure experiment

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "VALIDATION_TESTING_TYPE_RELIABILITY_TEST"
  scenario: "database-disconnect-during-transaction"
  environment: "<approved-test-environment>"
  build: "<commit-or-image-digest>"

database:
  engine_version: "<engine-and-version>"
  topology: "<single-node-or-ha>"
  primary_reference: "<node-reference>"
  replication_mode: "<sync-or-async>"
  connection_pool_size: "<count>"
  isolation_level: "<level>"
  recovery_configuration: "<config-reference>"

workload:
  operation_id_prefix: "<run-scoped-prefix>"
  idempotency_key_strategy: "stable-per-logical-operation"
  operation_mix: "<profile-reference>"
  arrival_rate: "<rate>"
  concurrency: "<count>"
  transaction_duration_profile: "<profile-reference>"
  background_jobs: "<enabled-jobs>"

fault:
  fault_id: "<unique-fault-id>"
  type: "<connection-reset-db-restart-primary-failover-ack-drop>"
  target: "<connection-or-node-reference>"
  injection_point: "<before-begin-after-write-during-commit-after-ack>"
  start_time_utc: "<timestamp>"
  end_time_utc: "<timestamp-or-not-applicable>"

expected:
  unknown_outcome_reconciliation_deadline: "<duration>"
  rto_target: "<duration>"
  rpo_target: "<duration-or-zero>"
  max_duplicate_business_effects: 0
  partial_transaction_effects: 0
  stale_primary_writes: 0
  lock_cleanup_deadline: "<duration>"

evidence:
  application_traces: "<artifact-reference>"
  database_logs: "<artifact-reference>"
  transaction_markers: "<query-or-export-reference>"
  pool_metrics: "<dashboard-reference>"
  replication_status: "<artifact-reference>"
  failover_timeline: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

assessment:
  result: "pass | fail | inconclusive"
  committed_operations: "<count>"
  rolled_back_operations: "<count>"
  unknown_operations: "<count>"
  observed_rto: "<duration>"
  observed_rpo: "<duration>"
  limitations: ["<evidence-gap>"]
~~~

Placeholder phải được thay bằng giá trị hoặc reference thực tế. Không đưa credential, password hoặc connection string vào manifest hay log. Nếu không có bằng chứng phân biệt commit/rollback, kết quả phải là inconclusive.

## 15. Những sai lầm thường gặp

- **Coi timeout là rollback:** COMMIT có thể đã thành công nhưng ACK bị mất. Reconcile bằng operation ID.
- **Retry với idempotency key mới:** có thể tạo giao dịch trùng. Giữ key của logical operation.
- **Trả connection lỗi về pool:** request tiếp theo nhận stale socket và tiếp tục lỗi. Invalidate connection.
- **Reconnect tất cả instance cùng lúc:** tạo connection storm. Dùng backoff, jitter và giới hạn concurrency.
- **Chỉ kiểm tra database process đã chạy:** process có thể chưa recovery hoặc chưa sẵn sàng làm primary. Kiểm tra readiness và role.
- **Giữ transaction qua network call:** tăng lock duration và tạo side effect không nguyên tử. Dùng outbox/saga.
- **Không phân biệt error class:** retry lỗi permanent hoặc bỏ qua deadlock/serialization semantics. Phân loại lỗi.
- **Chỉ kiểm tra một bảng:** bỏ sót partial write giữa nhiều bảng. Đối soát toàn bộ invariant.
- **Giả định failover không mất acknowledged write:** replication bất đồng bộ có thể có RPO lớn hơn 0. Đo bằng transaction marker.
- **Không fence primary cũ:** có nguy cơ split brain/dual writer. Kiểm tra epoch và write rejection.
- **Đọc replica trễ để xác định rollback:** record có thể chưa replicate. Xác minh trên nguồn authoritative.
- **Không đo lock cleanup:** transaction lỗi có thể để request khác chờ lâu. Đo thời gian giải phóng lock.
- **Đánh giá RTO từ process start:** bỏ qua endpoint, pool và workload recovery. Đo đến khi operation probe thành công.
- **Bỏ qua outbox redelivery:** event có thể mất hoặc phát lại tạo duplicate. Kiểm tra durable publish và consumer dedup.
- **Chỉ chạy planned restart:** bỏ sót crash recovery và outcome unknown. Có kịch bản restart và fault riêng.
- **Không kiểm tra generator:** nhầm giới hạn load generator với database capacity. Đo cả nguồn phát tải.

## 16. Checklist xác nhận

- [ ] YAML title được dùng nguyên văn làm chủ đề.
- [ ] Transaction phases và các điểm lỗi được xác định.
- [ ] Connection error được phân biệt với transaction/business error.
- [ ] Outcome unknown được xử lý riêng với rollback và commit.
- [ ] Operation ID/idempotency key ổn định xuyên retry.
- [ ] Business state và operation result có atomicity phù hợp.
- [ ] Connection hỏng được invalidate khỏi pool.
- [ ] Reconnect có backoff, jitter và giới hạn concurrency.
- [ ] Readiness kiểm tra recovery và database role.
- [ ] Transaction chưa commit không để lại partial effect.
- [ ] Commit đã xác nhận được kiểm tra qua restart theo durability contract.
- [ ] Failover có fencing và không có dual writer.
- [ ] Replication lag và acknowledgement semantics được ghi nhận.
- [ ] Lock/session được giải phóng trong deadline.
- [ ] Retry toàn transaction theo đúng error semantics.
- [ ] Outbox/event được publish lại an toàn và consumer deduplicate.
- [ ] RTO/RPO được đo bằng transaction marker và timeline.
- [ ] Business invariant được đối soát sau recovery.
- [ ] Metrics, trace, log và fault ID có thể liên kết.
- [ ] Stop condition và môi trường test được xác định.
- [ ] PASS/FAIL/INCONCLUSIVE dựa trên evidence, không dựa riêng HTTP status.

## 17. Tiêu chí kết luận

Một experiment đạt khi hệ thống xác định được transaction nào đã commit, transaction nào rollback và transaction nào cần reconciliation; không tạo business effect trùng khi retry; không để transaction một phần; connection pool loại bỏ session hỏng và phục hồi có kiểm soát; database trở lại đúng role sau restart/failover; acknowledged data loss nằm trong RPO đã công bố; dịch vụ phục hồi trong RTO; và mọi invariant dữ liệu được xác minh bằng evidence.

- **PASS:** outcome transaction được xác định trong deadline; dữ liệu nhất quán theo contract; retry không duplicate; connection pool và database phục hồi; RTO/RPO đạt mục tiêu.
- **FAIL:** acknowledged transaction mất ngoài RPO; duplicate hoặc partial effect xuất hiện; primary cũ tiếp tục ghi; lock/session không được dọn; SLO/RTO/RPO vi phạm.
- **INCONCLUSIVE:** không đủ evidence xác định commit outcome, replica consistency hoặc fault injection point; generator/telemetry lỗi; hoặc môi trường thay đổi ngoài kế hoạch.

Mất kết nối và database restart trong lúc transaction đang xử lý là bài kiểm thử của cả database, ứng dụng, connection pool, retry protocol và business ledger. Khi nhóm kiểm soát được điểm inject fault, phân loại outcome rõ ràng, giữ idempotency xuyên retry và đối chiếu transaction marker sau recovery, kết quả mới chứng minh được khả năng phục hồi và tính toàn vẹn dữ liệu của hệ thống.
