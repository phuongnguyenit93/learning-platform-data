# Rollback, khóa tồn dư và khả năng tiếp tục giao dịch mới

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một transaction bị lỗi chỉ được xem là đã phục hồi khi hệ thống đưa transaction đó về trạng thái nhất quán, giải phóng các tài nguyên gắn với nó và tiếp tục phục vụ được công việc mới. Một lệnh ROLLBACK trả về thành công chưa đủ chứng minh điều này. Connection có thể vẫn ở trạng thái transaction aborted, session có thể giữ advisory lock, worker có thể giữ semaphore, lease phân tán có thể chưa hết hạn, hoặc connection pool có thể trả lại một connection chưa được reset. Các transaction khác vì thế vẫn bị chặn dù transaction lỗi ban đầu đã kết thúc.

Bài học này hướng dẫn kiểm tra rollback và khả năng giải phóng khóa sau lỗi, restart hoặc failover. Trọng tâm là phân biệt transaction lock với session lock và distributed lease; xác minh transaction thực sự kết thúc; phát hiện lock, connection, thread và worker còn tồn; kiểm tra giao dịch mới trên cùng dữ liệu và dữ liệu độc lập; rồi đo thời gian hệ thống trở lại trạng thái phục vụ ổn định. Các ví dụ dùng SQL và mã giả để minh họa; cú pháp và semantics khóa cụ thể phải được xác nhận theo database, driver và lock manager đang triển khai.

Sau bài học, bạn có thể:

- Phân biệt rollback thành công, transaction kết thúc và tài nguyên được giải phóng.
- Giải thích các loại khóa có thể tồn tại sau lỗi: row/table lock, advisory lock, session lock, application lock và distributed lease.
- Nhận diện connection bị bỏ lại trong trạng thái aborted hoặc idle-in-transaction.
- Kiểm tra transaction đang chờ, blocker, deadlock, lock timeout và prepared transaction.
- Thiết kế fault injection cho lỗi trước commit, trong commit, sau commit và khi mất kết nối.
- Xác minh connection pool reset session state trước khi tái sử dụng.
- Kiểm tra lease expiry, fencing token và nguy cơ stale owner sau failover.
- Chứng minh giao dịch mới có thể tiếp tục trên cùng row, bảng và tài nguyên độc lập.
- Đo lock release time, transaction recovery time và business recovery time.
- Thu thập bằng chứng về dữ liệu, lock graph, pool, SLI/SLO và RTO/RPO.

## 1. Rollback là gì và nó bảo đảm điều gì?

Transaction gom một nhóm thao tác dữ liệu thành một đơn vị commit hoặc rollback theo semantics của database. Khi transaction commit, các thay đổi được xác nhận theo durability và isolation configuration. Khi rollback, các thay đổi chưa commit của transaction được hủy theo cơ chế của database.

Rollback thường giải quyết tính nguyên tử của thay đổi trong transaction đó. Nó không tự động hoàn tác mọi side effect đã xảy ra ngoài transaction, cũng không bảo đảm mọi loại lock hoặc tài nguyên ở mọi tầng đã được giải phóng.

### 1.1 Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Điều cần xác minh |
|---|---|---|
| Statement failed | Một câu lệnh thất bại | Transaction còn hoạt động hay đã bị đánh dấu aborted? |
| Rollback requested | Ứng dụng gửi lệnh rollback | Database có nhận và hoàn tất rollback không? |
| Transaction rolled back | Database đã hủy thay đổi chưa commit | Transaction ID đã kết thúc chưa? |
| Transaction closed | Transaction không còn giữ trạng thái thực thi | Không còn transaction đang mở trên session |
| Transaction locks released | Lock thuộc transaction đã được giải phóng | Waiter có thể lấy lock theo quy tắc không? |
| Session reset | Connection trở về trạng thái an toàn để tái sử dụng | Không còn session lock, setting hoặc transaction state rò rỉ |
| Business operation resolved | Nghiệp vụ có kết quả cuối hoặc trạng thái unknown được quản lý | Không có side effect sai hoặc thao tác bị bỏ quên |
| Service recovered | Hệ thống tiếp tục nhận và hoàn tất giao dịch mới | SLI và tài nguyên ổn định qua cửa sổ kiểm chứng |

Một ứng dụng có thể log “rollback completed” nhưng connection vẫn nằm trong pool với transaction state chưa được reset. Cũng có thể transaction lock đã được giải phóng nhưng session-level advisory lock vẫn còn. Vì vậy, cần quan sát từng lớp.

### 1.2 Rollback không phải compensation

Rollback chỉ có thể đảo ngược thay đổi nằm trong transaction boundary mà database quản lý. Ví dụ, nếu một transaction cập nhật bảng orders và inventory trên cùng database, rollback có thể hủy cả hai thay đổi chưa commit.

Nếu transaction đã gọi payment provider, gửi email hoặc phát message ra broker, các side effect đó thường không tự động bị rollback cùng database. Cần dùng idempotency, transactional outbox/inbox, saga hoặc compensation.

Ví dụ:

1. Service gọi payment provider và provider đã authorize.
2. Service cập nhật database nhưng transaction bị rollback.
3. Payment authorization vẫn tồn tại ở provider.
4. Hệ thống cần tra cứu operation bằng idempotency key và void/refund hoặc hoàn tất cập nhật nội bộ theo quy tắc.

Không kết luận dữ liệu và nghiệp vụ đã được khôi phục chỉ vì database transaction rollback thành công.

## 2. Những loại khóa có thể còn tồn tại

Từ “lock” có thể chỉ nhiều cơ chế khác nhau. Mỗi loại có phạm vi và vòng đời riêng. Trước khi điều tra, cần xác định khóa được quản lý bởi database, connection/session, ứng dụng hay một hệ thống phân tán.

### 2.1 Transaction-scoped lock

Row lock, table lock và nhiều loại lock nội bộ thường gắn với transaction. Chúng được giữ đến khi transaction commit hoặc rollback, tùy semantics database.

Nếu transaction bị rollback và database xác nhận transaction đã kết thúc, các lock transaction-scoped thông thường phải được giải phóng. Nếu waiter vẫn bị chặn, cần tìm blocker khác, transaction khác hoặc loại khóa có phạm vi dài hơn.

### 2.2 Session-scoped lock

Một số database cung cấp advisory lock hoặc application lock gắn với session. Khóa có thể tồn tại sau khi transaction kết thúc và chỉ được giải phóng khi:

- ứng dụng gọi hàm unlock tương ứng;
- session kết thúc;
- connection bị đóng thật sự;
- database áp dụng cơ chế cleanup riêng.

Với connection pool, “trả connection về pool” không nhất thiết đóng session ở database. Nếu session lock chưa được nhả, connection tiếp theo mượn cùng session có thể kế thừa trạng thái khóa.

### 2.3 Application lock

Ứng dụng có thể dùng mutex, semaphore, monitor, distributed map hoặc lock service để bảo vệ tài nguyên. Database rollback không biết các khóa này tồn tại.

Nếu exception xảy ra trước đoạn unlock, khóa có thể bị giữ vô thời hạn. Cần dùng cấu trúc bảo đảm release như try/finally, RAII hoặc scoped lock phù hợp với ngôn ngữ.

### 2.4 Distributed lease

Distributed lock thường được triển khai bằng lease có thời hạn trong Redis, database, coordination service hoặc lock manager. Lease có thể còn tồn tại sau khi process chết cho đến khi hết TTL hoặc được giải phóng.

Chỉ dựa vào TTL có thể chưa đủ an toàn. Một owner cũ có thể bị pause lâu, lease hết hạn, owner mới nhận lease, rồi owner cũ tiếp tục chạy và ghi dữ liệu. Fencing token hoặc cơ chế kiểm tra epoch giúp hệ thống từ chối thao tác từ owner cũ.

### 2.5 Lock do transaction đang chờ

Một transaction có thể vẫn giữ lock trong khi chờ:

- một query hoặc statement;
- một connection từ pool;
- một response dependency;
- một thread hoặc callback;
- một thao tác I/O;
- một transaction khác;
- một distributed lease.

Nếu ứng dụng không gửi rollback hoặc không hủy transaction khi timeout, lock có thể tiếp tục tồn tại. Timeout ở client không đồng nghĩa database đã hủy transaction.

### 2.6 Phạm vi và vòng đời khóa

| Loại khóa | Phạm vi thường gặp | Điều kiện release cần kiểm tra |
|---|---|---|
| Row/table transaction lock | Transaction | Commit/rollback hoặc transaction abort hoàn tất |
| Transaction advisory lock | Transaction | Transaction kết thúc |
| Session advisory lock | Session/connection | Unlock tường minh hoặc session đóng |
| Application mutex | Process/thread/task | finally/RAII hoặc owner termination |
| Distributed lease | Cluster/resource | Release, TTL expiry và fencing |
| Schema/migration lock | Database/object | Migration kết thúc hoặc lock manager cleanup |
| Prepared transaction lock | Prepared transaction | Commit/rollback prepared transaction |
| Queue/worker permit | Worker pool | Permit được trả trong mọi nhánh kết thúc |

Không giả định tất cả database dùng cùng semantics. Xác minh tài liệu của engine và cách ứng dụng sử dụng driver.

## 3. Vòng đời transaction và các điểm dễ rò rỉ

Một transaction thường đi qua các bước: lấy connection, bắt đầu transaction, đọc/ghi dữ liệu, commit hoặc rollback, reset session và trả connection về pool.

Lỗi có thể xảy ra ở bất kỳ điểm nào. Cần xác định trạng thái thực tế tại từng điểm.

### 3.1 Trước khi transaction bắt đầu

Nếu ứng dụng lấy connection rồi lỗi trước BEGIN, connection vẫn có thể mang session state từ lần sử dụng trước. Cần kiểm tra pool có reset transaction isolation, schema, role, search path, timezone, temporary object và session lock theo contract hay không.

### 3.2 Trong transaction

Khi statement lỗi, một số database đánh dấu transaction là aborted. Các statement tiếp theo có thể bị từ chối cho đến khi rollback. Nếu ứng dụng bắt exception rồi tiếp tục dùng connection mà không rollback, connection có thể bị kẹt.

Một số lỗi như deadlock có thể khiến database tự abort một transaction. Ứng dụng vẫn cần nhận diện trạng thái và trả connection về pool an toàn.

### 3.3 Trong lúc rollback

Rollback cũng là một thao tác cần thời gian và có thể gặp lỗi do network disconnect, process termination hoặc database failover. Nếu client không nhận response, kết quả rollback có thể chưa rõ.

Không được mặc định “rollback request đã gửi” đồng nghĩa “rollback đã hoàn tất”. Cần kiểm tra session/transaction từ phía database hoặc mở kết nối độc lập để xác minh.

### 3.4 Sau rollback nhưng trước khi trả connection

Đây là thời điểm dễ bỏ sót session state. Transaction lock có thể đã được giải phóng nhưng advisory lock, temporary state hoặc session variable vẫn còn. Pool phải reset hoặc loại bỏ connection không thể reset an toàn.

### 3.5 Trong lúc connection được tái sử dụng

Nếu connection không được reset, request sau có thể:

- gặp transaction aborted;
- bị chặn bởi session lock;
- chạy dưới isolation/role/schema sai;
- thừa hưởng session setting không mong muốn;
- thấy temporary object hoặc state cũ;
- gây nhiễm chéo tenant hoặc request.

Vì vậy, test cần kiểm tra không chỉ connection cũ mà cả request mới mượn connection đó.

## 4. Thiết kế rollback an toàn trong ứng dụng

Ứng dụng cần bảo đảm mọi nhánh kết thúc đều đóng transaction và trả connection về trạng thái an toàn.

### 4.1 Luôn có cleanup trong finally

Ví dụ Java/JDBC khái quát:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateOrder(connection, orderId);
        reserveInventory(connection, orderId);
        connection.commit();
    } catch (Exception failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
            // Mark this connection unusable; pool should evict it.
            throw new ConnectionCleanupException(failure);
        }
        throw failure;
    }
}
~~~

Đây là ví dụ khái quát. Hành vi của pool khi close connection, reset state và evict connection phụ thuộc thư viện đang dùng. Nếu rollback thất bại hoặc trạng thái connection không xác định, không nên trả connection đó về pool như thể nó sạch.

### 4.2 Không nuốt lỗi rollback

Nếu business statement thất bại và rollback cũng thất bại, báo cáo cần giữ cả hai lỗi. Lỗi rollback có thể là bằng chứng transaction chưa kết thúc hoặc connection đã mất.

Không ghi đè exception gốc bằng exception rollback mà không lưu quan hệ nguyên nhân. Ghi transaction/correlation ID và trạng thái connection để điều tra.

### 4.3 Phân biệt connection close với transaction rollback

Đóng connection có thể khiến database rollback transaction chưa commit khi session thực sự kết thúc, nhưng không nên dựa vào hành vi này như cơ chế cleanup duy nhất. Với pool, close thường chỉ trả proxy connection về pool; session vật lý có thể vẫn mở.

Ứng dụng nên rollback rõ ràng trước khi trả connection. Pool cần kiểm tra/reset state và loại bỏ connection bị hỏng.

### 4.4 Dùng transaction boundary nhỏ

Transaction dài giữ lock lâu và làm tăng xác suất lỗi. Tránh giữ transaction mở trong lúc gọi HTTP dependency hoặc chờ người dùng. Nếu cần workflow nhiều bước, dùng durable state machine, outbox hoặc saga thay vì giữ một database transaction xuyên nhiều hệ thống.

### 4.5 Lock acquisition phải có timeout

Mọi thao tác lấy lock nên có giới hạn thời gian phù hợp với deadline nghiệp vụ. Lock timeout phải dẫn đến kết thúc transaction hoặc nhả lock theo policy. Timeout chỉ dừng caller chờ không nhất thiết hủy statement phía database.

## 5. Connection pool và session reset

Connection pool tái sử dụng kết nối vật lý để giảm chi phí tạo connection. Đây cũng là nơi session state có thể sống lâu hơn request hoặc transaction.

### 5.1 Các trạng thái cần kiểm tra trước khi trả pool

- Không còn transaction đang mở.
- Không còn transaction aborted.
- Không còn session-scoped lock ngoài dự kiến.
- Auto-commit và isolation level trở về giá trị chuẩn.
- Read-only flag, schema, role và search path đúng.
- Session variables và timeout được reset.
- Không còn cursor hoặc result set đang mở.
- Không còn statement hoặc query chạy nền.
- Connection không ở trạng thái broken.
- Không giữ thread, semaphore hoặc application lock liên quan.

### 5.2 Reset hay evict?

Nếu pool có thể reset connection đầy đủ và xác minh thành công, connection có thể được tái sử dụng. Nếu trạng thái không rõ hoặc reset thất bại, evict connection và tạo connection mới.

Không chỉ dựa vào validation query như SELECT 1. Query này chứng minh connection có thể thực hiện một câu lệnh đơn giản; nó không chứng minh session không giữ advisory lock hoặc không còn transaction state.

### 5.3 Kiểm tra session lock

Với database hỗ trợ session advisory lock, hãy kiểm tra từ một session độc lập:

1. Session A lấy lock session-scoped.
2. Session A thực hiện thao tác gây lỗi và rollback transaction.
3. Session A trả connection về pool.
4. Session B thử lấy cùng lock.
5. Nếu B vẫn bị chặn, xác định session A còn sống và còn giữ lock.
6. Kiểm tra pool reset/evict và xác minh lock được release.

Cần dùng database test riêng và lock key được kiểm soát để không ảnh hưởng workload ngoài phạm vi.

### 5.4 Connection pool exhaustion

Một transaction treo có thể giữ connection đến khi pool cạn. Khi đó transaction mới không đến được database dù database vẫn khỏe.

Theo dõi:

- active connections;
- idle connections;
- pending borrowers;
- acquisition latency;
- acquisition timeout;
- max pool size;
- connection lifetime;
- connection eviction;
- số connection bị đánh dấu broken.

Phân biệt pool wait với database lock wait. Nếu pool không cấp được connection, chưa chắc transaction đã vào database.

## 6. Các loại lock tồn dư và cách xác minh

### 6.1 Row lock còn bị giữ

Một transaction khác có thể đang giữ row lock trên cùng record. Khi transaction mới chờ, cần tìm blocker thực sự. Đừng giả định transaction vừa rollback vẫn là blocker nếu nó đã kết thúc.

Kiểm tra transaction ID, session ID, lock mode, wait event và thời gian transaction mở. Nếu blocker là transaction khác, xử lý nguyên nhân ở transaction đó.

### 6.2 Advisory lock

Advisory lock do ứng dụng quản lý thường không gắn trực tiếp với row. Cần biết lock có transaction-scoped hay session-scoped. Kiểm tra lock owner, key, session và thời điểm acquire.

Với session lock, rollback có thể không release. Cần gọi unlock đúng API hoặc đóng session vật lý. Khi dùng pool, kiểm tra session có được tái sử dụng trước khi lock được nhả không.

### 6.3 Prepared transaction

Một số database hỗ trợ prepared transaction/two-phase commit. Transaction đã prepare có thể giữ lock cho đến khi coordinator gửi commit hoặc rollback prepared transaction. Nếu coordinator chết, prepared transaction có thể tồn tại và chặn giao dịch mới.

Cần có quy trình tìm prepared transaction cũ, xác định quyết định cuối từ coordinator và giải quyết theo đúng transaction ID. Không tự động rollback mọi prepared transaction chỉ vì nó cũ; có thể gây lệch trạng thái giữa các participant.

### 6.4 Metadata/schema lock

DDL hoặc migration có thể giữ metadata lock và chặn query mới. Rollback một transaction nghiệp vụ không giải phóng lock do một migration hoặc session khác giữ. Theo dõi lock owner, loại object và thời gian chờ.

### 6.5 Application mutex và semaphore

Nếu một worker lấy semaphore rồi gặp exception, permit phải được trả trong finally. Nếu process còn sống nhưng thread bị treo, lock có thể vẫn tồn tại. Theo dõi owner thread, acquisition timestamp, waiters và số permit đang sử dụng.

### 6.6 Distributed lease

Lease cần có owner token, expiration time và fencing token/epoch. Khi owner cũ mất kết nối, lease có thể vẫn còn đến TTL. Khi lease hết hạn, owner mới có thể nhận quyền. Nhưng owner cũ có thể tiếp tục chạy sau pause dài.

Mọi thao tác ghi cần kiểm tra fencing token tăng đơn điệu hoặc cơ chế tương đương. Chỉ kiểm tra “tôi vẫn nghĩ mình đang giữ lock” là không đủ.

## 7. Transaction timeout, cancellation và trạng thái UNKNOWN

Một timeout ở ứng dụng chỉ nói caller không nhận được kết quả trong thời hạn. Nó không chứng minh transaction đã rollback.

### 7.1 Ba tình huống khác nhau

- Server chưa commit: transaction có thể vẫn đang chạy hoặc đã rollback.
- Server đã commit, response bị mất: nghiệp vụ đã hoàn tất nhưng caller thấy timeout.
- Server đã rollback, response bị mất: caller không biết kết quả nếu không tra cứu.

Cần operation ID hoặc idempotency key để xác định kết quả trước khi retry.

### 7.2 Cancel statement không đồng nghĩa rollback

Driver có thể gửi cancel request cho statement. Database có thể cần thời gian để dừng query và đưa transaction về trạng thái hợp lệ. Ứng dụng phải thực hiện rollback hoặc đóng/evict connection theo semantics của driver.

Theo dõi thời gian từ client timeout đến khi query thực sự dừng, transaction kết thúc và lock được release. Đây là các mốc khác nhau.

### 7.3 Retry sau UNKNOWN

Trước khi retry một thao tác ghi:

1. Tra cứu operation ID/idempotency key.
2. Xác minh business record hoặc external side effect.
3. Nếu đã commit, trả kết quả cũ.
4. Nếu chắc chắn rollback, có thể thử lại theo policy.
5. Nếu vẫn unknown, giữ trạng thái và tiếp tục reconciliation.

Không retry bằng một key mới để tránh tạo side effect trùng.

## 8. Kiểm tra khả năng tiếp tục giao dịch mới

Mục tiêu cốt lõi là chứng minh sau rollback hoặc recovery, hệ thống có thể xử lý transaction mới theo cả đường đi xung đột và không xung đột.

### 8.1 Kiểm tra trên cùng bản ghi

Nếu transaction lỗi đã giữ row lock trên một record, transaction mới cập nhật cùng record là phép thử trực tiếp cho lock release. Ghi thời gian bắt đầu chờ, thời điểm transaction cũ kết thúc và thời điểm transaction mới lấy được lock.

Nếu transaction mới vẫn chờ, xác định blocker bằng database lock view. Không chỉ đo client latency.

### 8.2 Kiểm tra trên dữ liệu độc lập

Một transaction mới trên row khác hoặc bảng khác giúp phân biệt database-wide outage với lock cục bộ. Nếu thao tác độc lập vẫn bị chặn, nguyên nhân có thể là pool exhaustion, database recovery, global lock hoặc tài nguyên chung.

### 8.3 Kiểm tra cùng connection pool

Sau lỗi, gửi request mới qua cùng pool để kiểm tra connection reuse. Đo:

- pool acquisition latency;
- số connection được evict;
- số connection mới tạo;
- transaction begin success;
- query/commit latency;
- session state;
- lock wait.

Cần kiểm tra cả đường dùng connection cũ đã reset và đường dùng connection mới được tạo.

### 8.4 Kiểm tra tính đúng của dữ liệu

Transaction mới phải không chỉ chạy được mà còn nhìn thấy trạng thái dữ liệu hợp lệ. Kiểm tra invariant, unique constraint, foreign key, sequence/version và side effect. Không coi “query thành công” là đủ nếu dữ liệu vẫn ở trạng thái partial.

### 8.5 Kiểm tra nhiều transaction đồng thời

Sau recovery, tăng dần số transaction mới và có transaction tranh chấp cùng row/record. Xác minh lock fairness, isolation và throughput. Kiểm tra transaction cũ không còn giữ lock vô thời hạn và không có waiter bị starvation.

## 9. Ma trận fault injection

Fault injection nên đặt tại các điểm khác nhau trong vòng đời transaction. Mỗi lần chạy nên thay đổi một điểm chính để xác định nguyên nhân.

| Fault | Điểm tiêm | Kết quả cần xác minh |
|---|---|---|
| Exception trong transaction | Sau một số write nhưng trước commit | Rollback dữ liệu và release transaction lock |
| Deadlock | Hai transaction lấy lock theo thứ tự ngược | Một transaction bị abort; transaction còn lại tiếp tục |
| Lock timeout | Transaction mới chờ row lock | Timeout đúng hạn và transaction được cleanup |
| Client disconnect | Khi statement đang chạy | Query/transaction dừng theo policy; không giữ lock vô hạn |
| App process kill | Sau BEGIN, trước COMMIT | Database recovery hủy transaction chưa commit |
| Pool return lỗi | Sau rollback nhưng trước reuse | Connection reset hoặc bị evict |
| Session lock leak | Sau khi transaction rollback | Session lock được unlock hoặc session đóng |
| Database restart | Khi có transaction đang mở | Crash recovery, lock cleanup và transaction mới |
| Primary failover | Khi transaction đang xử lý | Xác định commit outcome, fencing và reconnect |
| Coordinator crash | Khi prepared transaction tồn tại | Prepared transaction được giải quyết theo protocol |
| Lease owner pause | Sau khi lấy distributed lease | Owner cũ bị fencing khi owner mới tiếp quản |
| Worker exception | Sau khi lấy semaphore/application lock | Permit/lock được release trong mọi nhánh |
| Network partition | Giữa client và database | Không tạo retry trùng; session cũ được cleanup |

### 9.1 Điều kiện an toàn trước khi tiêm lỗi

- Dùng môi trường và database được phép kiểm thử.
- Chọn bảng, tenant và ID dữ liệu test riêng.
- Ghi baseline row/version và transaction ID.
- Xác định lock key hoặc row cụ thể.
- Đặt timeout và điều kiện dừng.
- Có cách xác minh fault đã được gỡ.
- Có cleanup cho connection, lease, worker và dữ liệu test.

Không tiêm lỗi vào transaction production hoặc dữ liệu thật ngoài phạm vi được phê duyệt.

## 10. Kịch bản kiểm thử chi tiết

### 10.1 Rollback sau khi đã lấy row lock

Giả thuyết: transaction rollback giải phóng row lock và transaction mới có thể cập nhật cùng record.

1. Tạo record test với version ban đầu.
2. Session A bắt đầu transaction và cập nhật record.
3. Giữ transaction A mở tại điểm đồng bộ có kiểm soát.
4. Session B thử cập nhật cùng record; xác nhận B đang chờ.
5. Gây exception hoặc yêu cầu rollback ở A.
6. Xác minh transaction A kết thúc.
7. Đo thời điểm B lấy được lock và hoàn tất.
8. Đọc lại record và kiểm tra version/value.
9. Chạy transaction C trên record độc lập để xác nhận service không bị block toàn cục.

Tiêu chí đạt: thay đổi của A không tồn tại nếu rollback; B hoàn tất theo timeout mục tiêu; không còn blocker từ A; C có thể tiếp tục; dữ liệu cuối thỏa invariant.

### 10.2 Client timeout trong lúc commit outcome chưa rõ

Giả thuyết: hệ thống không tạo giao dịch trùng khi caller mất response.

1. Gửi operation với idempotency key duy nhất.
2. Tiêm network disconnect quanh thời điểm commit.
3. Ghi nhận caller timeout hoặc connection reset.
4. Không retry bằng key mới.
5. Tra cứu operation ledger và business record.
6. Xác định committed, rolled back hay unknown.
7. Nếu committed, retry cùng key phải trả kết quả cũ.
8. Nếu rollback được xác nhận, retry cùng key có thể tiếp tục theo policy.
9. Kiểm tra số side effect chỉ bằng một.

Tiêu chí đạt: outcome được xác định hoặc giữ UNKNOWN có quản lý; không có duplicate business operation.

### 10.3 Database restart khi transaction đang mở

Giả thuyết: sau restart và crash recovery, transaction chưa commit được rollback, lock cũ được giải phóng và transaction mới chạy được.

1. Bắt đầu transaction A và ghi thay đổi chưa commit.
2. Giữ transaction tại điểm đã định.
3. Restart database theo cơ chế fault test được phép.
4. Chờ database báo readiness theo tiêu chí vận hành.
5. Kết nối từ session mới và kiểm tra transaction A.
6. Xác minh thay đổi chưa commit không xuất hiện.
7. Kiểm tra lock view không còn lock thuộc transaction A.
8. Gửi transaction B trên cùng row và transaction C trên row độc lập.
9. Đo thời gian đến khi cả hai hoàn tất.
10. Đối soát dữ liệu và application operation state.

Readiness của database không phải business recovery. Cần đo đến khi ứng dụng kết nối lại, pool ổn định và transaction mới hoàn tất.

### 10.4 Session advisory lock bị giữ qua rollback

Giả thuyết: rollback transaction không giải phóng session-scoped lock; pool phải unlock hoặc evict session.

1. Session A lấy một advisory lock session-scoped trong môi trường test.
2. A bắt đầu transaction và gây lỗi.
3. A rollback transaction.
4. Trả logical connection về pool theo luồng ứng dụng bình thường.
5. Session B thử lấy cùng lock từ connection độc lập.
6. Nếu B bị chặn, xác minh session A còn giữ lock.
7. Kiểm tra reset hook của pool và trạng thái physical connection.
8. Unlock hoặc evict session A theo policy.
9. Xác nhận B lấy được lock và giao dịch mới hoàn tất.

Kịch bản này phân biệt transaction rollback với session cleanup. Không dùng session lock nếu ứng dụng không cần loại khóa đó.

### 10.5 Deadlock và tiếp tục xử lý

Giả thuyết: database chọn một transaction làm deadlock victim, transaction đó kết thúc sạch và các transaction mới không bị ảnh hưởng.

1. Transaction A khóa row X rồi yêu cầu row Y.
2. Transaction B khóa row Y rồi yêu cầu row X.
3. Xác nhận deadlock được phát hiện.
4. Xác định victim và SQL state/error code.
5. Xác minh transaction victim đã rollback hoặc ở trạng thái aborted theo engine.
6. Xác minh lock của victim được release.
7. Transaction còn lại hoàn tất.
8. Gửi transaction mới trên X/Y và kiểm tra khả năng tiếp tục.
9. Kiểm tra retry của victim dùng idempotency và giới hạn attempt.

Không retry vô hạn transaction deadlock với cùng thứ tự khóa; cần thiết kế lock ordering hoặc retry có jitter và budget.

### 10.6 Distributed lease và stale owner

Giả thuyết: owner cũ không thể ghi sau khi lease hết hạn và owner mới tiếp quản.

1. Owner A lấy lease và fencing token N.
2. Tạm dừng A lâu hơn lease TTL hoặc làm mất kết nối.
3. Owner B lấy lease mới với token N+1.
4. Cho A tiếp tục chạy và thử ghi.
5. Xác minh storage/resource từ chối token N.
6. B thực hiện transaction mới và commit.
7. Kiểm tra chỉ một owner hợp lệ có thể cập nhật trạng thái.

Lease TTL đơn thuần không chứng minh mutual exclusion khi process có thể pause và resume. Fencing cần được kiểm tra ở nơi thực hiện side effect.

## 11. Quan sát lock, transaction và connection

Cần có metric và query đủ để xác định ai đang giữ lock, ai đang chờ và transaction đã kết thúc hay chưa.

### 11.1 Chỉ số cần thu thập

- số transaction active;
- số transaction idle-in-transaction;
- transaction age;
- lock wait count và duration;
- deadlock count;
- lock timeout count;
- blocked session count;
- prepared transaction count/age;
- session advisory lock count;
- pool active/idle/pending;
- connection acquisition latency;
- connection eviction/reset count;
- statement cancel latency;
- rollback duration;
- transaction begin/commit success;
- new transaction completion rate;
- business operation pending/unknown.

### 11.2 PostgreSQL: quan sát transaction và blocker

Các query dưới đây là ví dụ cho PostgreSQL. Cần quyền đọc catalog phù hợp; tên view và trường có thể khác giữa phiên bản.

~~~sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    backend_xid,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Để xem lock đang chờ và quan hệ blocker:

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 120) AS waiting_query
FROM pg_stat_activity a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
~~~

Để xem advisory locks:

~~~sql
SELECT
    locktype,
    pid,
    mode,
    granted,
    classid,
    objid,
    objsubid
FROM pg_locks
WHERE locktype = 'advisory'
ORDER BY pid;
~~~

Đọc các view này từ session quản trị/quan sát độc lập với connection đang bị nghi ngờ. Không dùng query quan sát trên cùng connection bị treo.

### 11.3 Phân biệt blocker với waiter

Một session chờ lock không phải session giữ lock. Báo cáo cần có cả:

- waiter ID và thời gian chờ;
- blocker ID và transaction age;
- object/row/table hoặc lock key;
- lock mode;
- trạng thái transaction;
- thời điểm blocker kết thúc;
- thời điểm waiter tiếp tục.

Nếu blocker đã kết thúc mà waiter vẫn chờ, kiểm tra blocker khác, session lock, pool wait hoặc lock ở tầng ứng dụng.

### 11.4 Telemetry của connection pool

Theo dõi pool theo từng instance và datasource. Metric tổng toàn cluster có thể che giấu một instance bị leak connection. Gắn nhãn theo pool/service/instance ở mức cardinality phù hợp; không đưa transaction ID hoặc user ID thành label metric có cardinality cao.

Log chi tiết nên có trace ID, operation ID và connection/session ID đã được bảo vệ để nối sự kiện acquire, begin, rollback, reset, return và evict.

## 12. Đo thời gian giải phóng khóa và phục hồi giao dịch

Không dùng một timestamp chung cho mọi bước. Tách các mốc để biết phần nào gây chậm.

| Mốc | Ý nghĩa |
|---|---|
| T_fault | Fault hoặc exception bắt đầu |
| T_cancel | Client/driver gửi cancel nếu có |
| T_rollback_start | Ứng dụng/database bắt đầu rollback |
| T_tx_end | Database xác nhận transaction kết thúc |
| T_lock_release | Lock liên quan không còn được giữ |
| T_connection_reset | Connection được reset hoặc evict |
| T_pool_ready | Pool có connection an toàn để cấp |
| T_new_begin | Transaction mới bắt đầu thành công |
| T_new_commit | Transaction mới commit thành công |
| T_business_restored | Hành trình nghiệp vụ đạt tiêu chí phục hồi |

Có thể tính:

\[
T_{\text{rollback}} = T_{\text{tx end}} - T_{\text{rollback start}}
\]

\[
T_{\text{lock release}} = T_{\text{lock release}} - T_{\text{fault}}
\]

\[
T_{\text{new transaction}} = T_{\text{new commit}} - T_{\text{fault}}
\]

\[
T_{\text{business recovery}} = T_{\text{business restored}} - T_{\text{fault}}
\]

Trong báo cáo, dùng tên mốc và công thức không nhập nhằng. Nếu lock được release trước khi pool reset, thời gian transaction mới có thể vẫn bị chi phối bởi connection acquisition hoặc reconnect.

### 12.1 Định nghĩa trạng thái ổn định

Một lần transaction mới thành công chưa đủ. Có thể yêu cầu trong cửa sổ quan sát:

- không còn transaction/lock tồn dư ngoài dự kiến;
- lock wait và pool acquisition trở lại vùng nền;
- transaction begin/commit success rate đạt SLO;
- latency p95/p99 đạt mục tiêu;
- deadlock/timeout không tăng bất thường;
- không có pending/unknown operation quá hạn;
- dữ liệu thỏa invariant;
- pool không tiếp tục evict hoặc tạo connection bất thường.

Đo trên workload đại diện và đủ thời gian để thấy lock leak hoặc pool exhaustion tái diễn.

## 13. Kiểm tra tính toàn vẹn dữ liệu sau rollback

Rollback thành công cần được xác minh bằng dữ liệu, không chỉ bằng log.

### 13.1 Kiểm tra thay đổi chưa commit

Trước test, ghi snapshot/version của record. Trong transaction A, thay đổi một hoặc nhiều cột nhưng không commit. Sau rollback hoặc restart, đọc từ session mới và xác nhận giá trị cũ vẫn còn.

### 13.2 Kiểm tra thay đổi đã commit

Nếu commit đã thành công nhưng client mất response, record phải tồn tại đúng một lần. Retry cùng idempotency key không được tạo bản ghi hoặc side effect thứ hai.

### 13.3 Kiểm tra invariant liên bảng

Ví dụ với đơn hàng:

- tổng số dòng chi tiết khớp tổng số lượng;
- tổng tiền khớp các dòng và phí;
- reservation có trạng thái phù hợp với order;
- ledger payment khớp external reference;
- outbox event tồn tại nếu business transaction đã commit;
- không có record mồ côi sau rollback.

### 13.4 Kiểm tra sequence và side effect

Một số database không hoàn lại giá trị sequence khi transaction rollback. Vì vậy, gap trong ID sequence không nhất thiết là mất dữ liệu. Phân biệt sequence gap hợp lệ với business record bị thiếu.

Với message/email/payment ngoài database, kiểm tra idempotency key và provider reference. Rollback nội bộ không xóa side effect bên ngoài.

## 14. SLI/SLO và tiêu chí độ tin cậy

SLI cần đo được cả cleanup và khả năng tiếp tục giao dịch mới.

Ví dụ SLI:

- tỷ lệ transaction mới bắt đầu thành công trong thời gian mục tiêu sau fault;
- tỷ lệ transaction mới commit đúng trong deadline;
- p95/p99 lock wait;
- thời gian từ rollback đến lock release;
- tỷ lệ connection được reset hoặc evict đúng;
- số transaction idle-in-transaction quá ngưỡng;
- số session lock tồn dư;
- tỷ lệ operation UNKNOWN sau reconnect;
- tỷ lệ duplicate side effect;
- thời gian đến khi business journey phục hồi.

Ví dụ tiêu chí test (giá trị phải được xác định theo hệ thống thực tế):

- Transaction rollback và giải phóng lock trong thời hạn đã đặt.
- Transaction mới trên cùng record bắt đầu và commit trong SLO.
- Transaction độc lập vẫn chạy trong thời gian recovery.
- Pool không cấp lại connection còn transaction aborted hoặc session lock ngoài dự kiến.
- Không có dữ liệu chưa commit xuất hiện sau recovery.
- Không có side effect trùng khi outcome commit chưa rõ.
- Không có lock/session/lease tồn dư ngoài TTL và policy.
- RTO được đo đến khi business transaction mới hoàn tất, không chỉ database process healthy.

Không lấy các con số minh họa làm chuẩn chung. SLO phải dựa trên deadline nghiệp vụ, lock duration bình thường, pool capacity và yêu cầu vận hành.

## 15. Bằng chứng và báo cáo kiểm thử

Một báo cáo tốt cần cho phép người khác tái dựng transaction nào lỗi, lock nào được giữ, lúc nào release và transaction mới đã tiếp tục ra sao.

Lưu tối thiểu:

- test run ID, release/build và database version;
- schema/migration version;
- datasource/pool configuration;
- transaction ID, session ID và operation ID;
- row/key/object được khóa trong phạm vi test;
- loại lock và lock mode;
- fault type, target, start/end;
- rollback request và kết quả database;
- lock graph trước/sau;
- pool active/idle/pending/reset/evict;
- waiter và blocker timeline;
- transaction mới bắt đầu/commit;
- dữ liệu trước/sau và invariant;
- external side effect/idempotency evidence;
- latency, error, lock wait và recovery time;
- SLI/SLO, RTO/RPO và cửa sổ steady state;
- log/trace/metric reference;
- cleanup và trạng thái cuối.

Không ghi credential, payload nhạy cảm hoặc dữ liệu cá nhân vào báo cáo. Dùng ID test và reference có quyền truy cập phù hợp.

### 15.1 Mẫu timeline

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Baseline transaction | Begin/commit latency, pool, lock metrics |
| T1 | Transaction A bắt đầu | Transaction/session ID, row/key |
| T2 | Fault được tiêm | Fault ID, điểm gián đoạn |
| T3 | Rollback/cancel | App log và database state |
| T4 | Transaction A kết thúc | Transaction catalog/connection state |
| T5 | Lock được release | Lock view và waiter progress |
| T6 | Connection reset/evict | Pool metrics và physical session |
| T7 | Transaction B bắt đầu | New transaction ID |
| T8 | Transaction B commit | Commit result và data invariant |
| T9 | Steady state | SLI/SLO và resource qua cửa sổ |

### 15.2 Phân loại kết quả

- **PASS:** rollback hoặc recovery được xác minh; lock và tài nguyên được giải phóng theo policy; giao dịch mới hoàn tất; dữ liệu đúng; SLI/RTO đạt.
- **FAIL:** transaction mới vẫn bị chặn, connection/session state rò rỉ, dữ liệu sai, side effect trùng hoặc recovery vượt mục tiêu.
- **INVALID:** fault không xảy ra, test dùng sai lock scope, generator/telemetry không đáng tin hoặc môi trường ngoài phạm vi bị ảnh hưởng.
- **INCONCLUSIVE:** không xác định được commit/rollback hoặc thiếu lock/data evidence để kết luận.

Nếu transaction cũ đã rollback nhưng session lock còn tồn tại, không đánh dấu PASS chỉ dựa vào trạng thái transaction.

## 16. Sai lầm thường gặp

- **Coi rollback thành công là đã giải phóng mọi khóa:** session/advisory/application lock có thể còn tồn tại. Kiểm tra từng lock scope.
- **Coi client timeout là transaction đã rollback:** server có thể vẫn chạy hoặc đã commit. Tra cứu transaction và operation state.
- **Chỉ chạy SELECT 1 để xác minh pool connection:** query thành công không chứng minh session sạch. Kiểm tra transaction, lock và session state.
- **Chỉ đóng logical connection:** pool có thể giữ physical session. Xác minh reset hoặc evict thực sự.
- **Nuốt lỗi rollback:** mất bằng chứng cleanup thất bại. Giữ exception gốc và rollback failure.
- **Giữ transaction trong lúc gọi dependency:** lock bị giữ lâu và lỗi lan truyền. Thu nhỏ transaction boundary hoặc dùng workflow bền vững.
- **Dùng TTL mà không fencing:** owner cũ có thể tiếp tục ghi sau khi lease hết hạn. Kiểm tra fencing token tại nơi thực hiện side effect.
- **Không xử lý prepared transaction:** lock có thể còn sau khi coordinator chết. Có quy trình quyết định commit/rollback prepared transaction.
- **Đo recovery bằng health check:** database healthy nhưng pool và business transaction chưa hoạt động. Đo đến transaction mới commit.
- **Không thử cùng record:** chỉ thử query độc lập nên bỏ sót row lock còn tồn. Kiểm tra cả cùng tài nguyên và tài nguyên độc lập.
- **Retry bằng idempotency key mới:** có thể tạo giao dịch trùng sau outcome UNKNOWN. Tra cứu và dùng lại key gốc.
- **Chỉ kiểm tra lock count tổng:** không biết ai block ai. Thu thập blocker/waiter, lock mode và transaction age.
- **Bỏ qua session state:** connection tái sử dụng có thể mang setting hoặc lock từ request trước. Kiểm tra reset contract.
- **Không kiểm tra transaction mới đồng thời:** một transaction đơn lẻ thành công không chứng minh throughput và fairness đã phục hồi. Chạy tải đại diện qua cửa sổ ổn định.

## 17. Checklist hoàn tất

Trước khi kết luận rollback, khóa tồn dư và khả năng tiếp tục giao dịch mới đã được kiểm thử, hãy xác nhận:

- [ ] Đã xác định transaction boundary và loại database/lock manager.
- [ ] Đã phân biệt transaction lock, session lock, application lock và distributed lease.
- [ ] Có transaction/session/operation ID để nối timeline.
- [ ] Rollback request và transaction end được xác minh độc lập.
- [ ] Không còn transaction aborted hoặc idle-in-transaction ngoài dự kiến.
- [ ] Row/table/advisory/prepared/schema lock được kiểm tra theo đúng scope.
- [ ] Connection pool reset hoặc evict connection không an toàn.
- [ ] Không còn session state, cursor, statement hoặc permit tồn dư.
- [ ] Distributed lease có expiration và fencing được xác minh.
- [ ] Đã thử fault trước commit, trong commit, sau commit và khi mất kết nối.
- [ ] Đã kiểm tra deadlock, lock timeout, database restart và failover.
- [ ] Transaction mới trên cùng record có thể bắt đầu và commit.
- [ ] Transaction mới trên tài nguyên độc lập vẫn hoạt động.
- [ ] Có kiểm tra nhiều transaction đồng thời và lock fairness.
- [ ] Data invariant, idempotency và external side effect được đối soát.
- [ ] Lock release, pool ready, new transaction và business recovery time được đo riêng.
- [ ] SLI/SLO, RTO/RPO và steady-state window được xác định.
- [ ] Báo cáo có fault timeline, lock graph, pool metrics, data evidence và kết luận.

## Kết luận

Rollback chỉ là một bước trong quá trình phục hồi. Cần xác minh transaction đã kết thúc, các lock đúng phạm vi đã được giải phóng, connection/session được reset hoặc loại bỏ, lease cũ không còn quyền ghi và dữ liệu thỏa invariant. Phép thử quyết định là gửi transaction mới trên cùng tài nguyên đang tranh chấp và trên tài nguyên độc lập, sau đó xác nhận chúng có thể commit đúng trong mục tiêu. Khi đo riêng rollback, lock release, pool readiness và business recovery, nhóm có thể chứng minh hệ thống đã thực sự tiếp tục giao dịch mới sau sự cố thay vì chỉ báo database hoặc health check đã hoạt động trở lại.

