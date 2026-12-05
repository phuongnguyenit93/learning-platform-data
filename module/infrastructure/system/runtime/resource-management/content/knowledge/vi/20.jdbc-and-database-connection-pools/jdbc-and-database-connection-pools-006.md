# Giảm thời gian giữ connection trong transaction

## 1. Vì sao thời gian giữ connection quan trọng?

Connection tới cơ sở dữ liệu là tài nguyên hữu hạn. Mỗi connection đang được ứng dụng mượn từ pool thường tương ứng với một phiên làm việc hoặc socket tới database, đồng thời chiếm một slot trong pool. Nếu một request giữ connection lâu hơn thời gian cần thiết, request khác phải chờ dù database có thể vẫn còn khả năng xử lý.

Một transaction dài có thể giữ connection trong khi ứng dụng đang gọi HTTP, xử lý CPU, chờ người dùng, ghi file hoặc đợi một lock khác. Trong thời gian đó, connection không phục vụ được transaction khác. Khi nhiều request cùng làm như vậy, pool cạn, thời gian chờ lấy connection tăng và toàn bộ service có thể bị nghẽn.

Trong module RUNTIME_RESOURCE_MANAGEMENT, connection pool cần được quản lý cùng socket, file descriptor, thread, heap, timeout và giới hạn tải. Bài này tập trung vào cách giảm thời gian giữ connection trong transaction mà vẫn bảo toàn tính đúng đắn của dữ liệu:

- Phân biệt thời gian chờ lấy connection, thời gian giữ connection và thời gian transaction.
- Giữ transaction chỉ bao quanh các thao tác database cần tính nguyên tử.
- Đưa công việc CPU, network và user interaction ra ngoài transaction khi có thể.
- Tối ưu query, batch, fetch và lock contention.
- Dùng outbox hoặc workflow phù hợp cho side effect bên ngoài.
- Đặt timeout, cancellation và cleanup đúng lifecycle.
- Đo pool wait, connection hold time và transaction duration để xác định nút thắt.

Mục tiêu không phải rút ngắn transaction bằng mọi giá. Transaction vẫn phải bao phủ toàn bộ thay đổi dữ liệu cần commit hoặc rollback cùng nhau. Ta giảm phần thời gian không cần giữ connection mà vẫn giữ nguyên invariant nghiệp vụ.

## 2. Connection trong pool có vòng đời riêng

Ứng dụng thường không mở một TCP connection mới cho mỗi câu SQL. DataSource lấy một connection từ pool đã quản lý các physical connection tới database.

Vòng đời phổ biến:

1. Code gọi DataSource.getConnection().
2. Pool cấp một logical connection proxy cho caller.
3. Caller tạo statement, thực thi SQL và đọc ResultSet.
4. Caller commit hoặc rollback transaction.
5. Caller gọi Connection.close().
6. Pool reset trạng thái cần thiết và trả physical connection về pool để tái sử dụng, hoặc loại bỏ connection nếu nó không còn hợp lệ.

Với pooled DataSource, close() thường trả logical connection về pool, không nhất thiết đóng socket vật lý. Tuy vậy, connection vẫn bị chiếm dụng cho tới khi close() được gọi. Quên close có thể làm pool cạn giống như leak socket.

### 2.1. Phân biệt logical close và physical close

Connection proxy có thể intercept close(), rollback transaction chưa hoàn tất, reset auto-commit, isolation, read-only, schema, catalog, network timeout hoặc session state tùy pool và driver.

Không giữ reference tới Connection sau khi đã close và trả về pool. Pool có thể cấp cùng physical connection cho request khác; sử dụng proxy cũ sau close là lỗi ownership và có thể làm hỏng transaction của caller khác.

### 2.2. Không giữ connection trong field dùng chung

Connection thường thuộc về một unit of work hoặc transaction. Không lưu Connection vào singleton service, static field hoặc object sống lâu để tái sử dụng giữa request. Việc chia sẻ connection giữa thread làm transaction boundary và ownership khó xác định, đồng thời nhiều driver không hỗ trợ truy cập đồng thời an toàn trên cùng connection.

Lấy connection ở nơi bắt đầu công việc database, truyền nó rõ ràng qua các method trong transaction, rồi đóng ở boundary sở hữu.

## 3. Bốn khoảng thời gian cần đo riêng

Không gộp mọi độ trễ thành “database chậm”. Hãy đo ít nhất:

| Khoảng thời gian | Định nghĩa | Điều nó phản ánh |
|---|---|---|
| Acquire wait | Từ lúc gọi getConnection() tới lúc nhận connection | Pool có đủ slot hay không |
| Connection hold time | Từ lúc nhận connection tới lúc close trả về pool | Connection bị giữ bao lâu |
| Transaction duration | Từ lúc transaction bắt đầu tới commit/rollback | Khoảng thời gian DB phải duy trì transaction |
| SQL execution time | Thời gian từng statement thực thi | Query, lock wait, network và database work |

Acquire wait cao thường cho thấy pool đang bận, connection bị giữ lâu hoặc pool quá nhỏ so với tải. SQL execution time cao có thể do query plan, index, lock contention hoặc database capacity. Hold time cao trong khi SQL time thấp thường gợi ý ứng dụng làm việc ngoài database trong lúc vẫn giữ connection.

### 3.1. Ví dụ đọc metric

Giả sử một request có số đo:

- Acquire wait: 5 ms.
- SQL execution tổng: 18 ms.
- Transaction duration: 25 ms.
- Connection hold time: 450 ms.

Khoảng chênh lớn giữa 25 ms transaction và 450 ms hold time cho thấy connection vẫn bị giữ khoảng 425 ms ngoài phần transaction đo được. Có thể code đang serialize response, gọi service khác hoặc xử lý dữ liệu sau commit trước khi close connection.

Nếu acquire wait tăng nhưng hold time không đổi, kiểm tra số connection khả dụng, pool size và burst concurrency. Nếu hold time tăng cùng transaction duration, xem query, lock và logic bên trong transaction.

## 4. Đặt transaction boundary ngắn nhưng vẫn đúng nghiệp vụ

Một transaction nên bao quanh những thay đổi database cần cùng commit hoặc rollback. Những việc không cần nằm trong atomic unit nên được chuẩn bị trước hoặc thực hiện sau transaction.

Thường có thể thực hiện trước khi mượn connection:

- Parse và validate request.
- Kiểm tra format, kích thước payload và quyền cơ bản không phụ thuộc dữ liệu mới nhất.
- Tính toán CPU thuần.
- Chuẩn bị dữ liệu cần ghi.
- Đọc file hoặc tải object từ storage nếu không cần snapshot DB trong suốt quá trình.

Thường nên thực hiện sau commit và sau khi trả connection:

- Gọi HTTP service khác.
- Gửi email hoặc message trực tiếp.
- Render template hoặc serialize payload lớn.
- Ghi file báo cáo.
- Nén, mã hóa hoặc xử lý ảnh.
- Chờ người dùng hoặc chờ một queue.

Nếu một bước bên ngoài cần phối hợp chặt với thay đổi DB, không đơn giản tách nó ra rồi chấp nhận mất consistency. Dùng outbox, saga, idempotency hoặc một giao thức phù hợp ở phần sau.

## 5. Nhận diện transaction giữ connection quá lâu

Mẫu dễ gây pool exhaustion:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        Order order = loadOrder(connection, orderId);
        reserveInventory(connection, order);

        // Gọi mạng trong khi transaction và connection còn mở.
        PaymentResult payment = paymentClient.charge(order);

        savePaymentResult(connection, order, payment);
        connection.commit();
    }

Nếu payment service mất 2 giây, connection và transaction có thể bị giữ trong toàn bộ thời gian đó. Nếu payment service timeout hoặc retry, thời gian giữ còn dài hơn. Transaction cũng có thể đang giữ row lock trong lúc chờ mạng.

Không nên chỉ chuyển commit lên trước payment rồi bỏ qua vấn đề consistency. Nếu payment thất bại sau khi inventory đã reserve, ứng dụng cần một trạng thái nghiệp vụ và quy trình bù trừ rõ ràng.

### 5.1. Chia công việc thành các giai đoạn

Một thiết kế thường tốt hơn:

1. Validate request và chuẩn bị dữ liệu ngoài transaction.
2. Mở transaction ngắn, kiểm tra trạng thái hiện tại, reserve inventory và ghi payment intent/outbox.
3. Commit và trả connection về pool.
4. Worker xử lý payment intent bên ngoài transaction.
5. Mở transaction mới để ghi kết quả payment và chuyển trạng thái order.
6. Nếu thất bại, ghi trạng thái retryable hoặc thực hiện compensation theo workflow.

Ví dụ:

    validateRequest(command);
    PaymentIntent intent;

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            Order order = lockAndLoadOrder(connection, command.orderId());
            validateOrderState(order);
            reserveInventory(connection, order);
            intent = insertPaymentIntent(connection, order);
            connection.commit();
        } catch (SQLException | RuntimeException | Error failure) {
            rollbackPreservingFailure(connection, failure);
            throw failure;
        }
    }

    paymentDispatcher.wakeUp(intent.id());

Phần payment chạy sau khi connection đã được trả. Transaction đầu tiên chỉ giữ các thay đổi database cần commit cùng nhau.

## 6. JDBC transaction và cleanup đúng cách

Với JDBC, auto-commit mặc định thường là true. Khi cần nhiều statement thuộc cùng một transaction, đặt autoCommit(false), rồi commit hoặc rollback tường minh.

Ví dụ khung:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debitAccount(connection, sourceId, amount);
            creditAccount(connection, targetId, amount);
            insertAuditRecord(connection, sourceId, targetId, amount);

            connection.commit();
        } catch (SQLException | RuntimeException | Error failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }

Helper rollback giữ lỗi gốc và gắn lỗi rollback thành suppressed exception:

    static void rollbackPreservingFailure(
            Connection connection,
            Throwable originalFailure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            originalFailure.addSuppressed(rollbackFailure);
        }
    }

try-with-resources bảo đảm Connection.close() được gọi khi ra khỏi block, kể cả khi commit, rollback hoặc statement ném lỗi. Với pooled DataSource, close thường trả connection về pool.

### 6.1. Không quên rollback

Nếu transaction đã mở mà code thoát bằng exception nhưng không rollback hoặc close, connection có thể được trả về pool với transaction dang dở hoặc bị pool loại bỏ. Dùng transaction manager/framework hoặc helper được kiểm thử để đảm bảo rollback trên mọi đường lỗi.

Rollback có thể thất bại nếu connection đã mất hoặc database không còn phản hồi. Giữ rollback failure dưới dạng suppressed exception và ghi metric để điều tra.

### 6.2. Trạng thái connection phải được reset

Pool thường reset các thuộc tính JDBC phổ biến khi logical connection được close. Hãy hiểu hợp đồng của pool đang dùng. Không tự giả định mọi session variable, temporary table, advisory lock hoặc database-specific setting đều được reset.

Nếu code thay đổi isolation, schema, read-only, catalog hoặc session state, bảo đảm trạng thái được phục hồi trước khi connection được tái sử dụng hoặc cấu hình pool để reset đúng. Rò rỉ session state có thể làm request tiếp theo chạy sai transaction semantics.

### 6.3. Commit có thể có kết quả không xác định với caller

Nếu network đứt ngay lúc commit, client có thể không biết database đã commit hay chưa. Không tự động retry transaction ghi dữ liệu như thể commit chắc chắn thất bại. Dùng transaction identifier, idempotency key hoặc truy vấn trạng thái để xác định kết quả nghiệp vụ trước khi gửi lại.

## 7. Chuẩn bị dữ liệu trước khi lấy connection

Mỗi mili giây trước getConnection() đều tránh được việc chiếm slot pool nếu nó không cần transaction.

Ví dụ:

    ValidatedCommand command = validateAndNormalize(request);
    byte[] digest = calculateDigest(command.payload());
    PreparedRecord record = buildRecord(command, digest);

    try (Connection connection = dataSource.getConnection()) {
        insertRecord(connection, record);
    }

Parse JSON lớn, kiểm tra chữ ký, chuyển mã hoặc tính hash có thể tiêu tốn CPU nhưng không cần connection. Thực hiện trước giúp connection chỉ được mượn trong phần SQL.

Tuy nhiên, không chuyển một kiểm tra cần tính nhất quán của database ra ngoài transaction mà không xác thực lại. Ví dụ, kiểm tra số dư trước khi lấy connection có thể stale; debit vẫn phải dùng điều kiện SQL hoặc lock/version để bảo vệ invariant tại thời điểm ghi.

## 8. Tối ưu query để transaction kết thúc sớm

Query chậm kéo dài transaction và giữ connection. Các hướng thường hữu ích:

- Chọn đúng cột cần dùng thay vì SELECT *.
- Tạo index theo predicate, join và sort thực tế.
- Xem execution plan và số row được đọc.
- Tránh N+1 query bằng join hoặc batch phù hợp.
- Truyền đúng kiểu parameter để tránh implicit conversion.
- Dùng PreparedStatement và tái sử dụng statement trong phạm vi phù hợp.
- Giảm round-trip giữa ứng dụng và database.
- Phân trang dữ liệu lớn thay vì lấy toàn bộ.
- Tránh sort hoặc aggregate lớn nếu có thể thực hiện bằng index/summary.

Không thêm index một cách mù quáng: index tăng tốc đọc phù hợp nhưng làm write, storage và maintenance đắt hơn. Xác nhận bằng execution plan và workload thực tế.

### 8.1. Đừng chạy query thừa trong transaction

Một số code gọi query kiểm tra tồn tại rồi mới insert, sau đó query lại để lấy cùng dữ liệu. Có thể dùng constraint, INSERT ... ON CONFLICT hoặc RETURNING tùy database, hoặc gom thao tác thành một statement để giảm round-trip.

Dù tối ưu query, vẫn phải giữ logic transaction và concurrency đúng. Không bỏ validation hoặc constraint chỉ để giảm vài mili giây.

## 9. Batch để giảm round-trip, nhưng giới hạn batch size

Ghi từng row bằng một statement riêng có thể tạo nhiều network round-trip và kéo dài transaction. JDBC batch có thể giảm overhead:

    try (PreparedStatement statement =
             connection.prepareStatement(
                 "INSERT INTO event_log(event_id, payload) VALUES (?, ?)")) {
        for (Event event : events) {
            statement.setString(1, event.id());
            statement.setBytes(2, event.payload());
            statement.addBatch();
        }
        statement.executeBatch();
    }

Batch quá lớn lại giữ nhiều object, parameter và transaction state. Chia thành batch hữu hạn, ví dụ vài trăm hoặc vài nghìn row tùy row size, driver, database và latency. Chọn kích thước bằng benchmark, không dùng một con số cố định cho mọi workload.

Nếu batch cần atomic toàn bộ, transaction có thể vẫn dài. Nếu nghiệp vụ cho phép xử lý theo chunk độc lập, commit từng chunk giúp giới hạn thời gian giữ connection và lock, nhưng thay đổi semantics: một số chunk có thể đã commit khi chunk sau thất bại. Cần thiết kế checkpoint/resume và idempotency.

## 10. ResultSet streaming và connection hold time

Đọc hàng triệu row bằng ResultSet có thể tránh materialize toàn bộ kết quả vào heap, nhưng cursor thường gắn với Statement và Connection. Khi consumer đọc chậm hoặc ghi mỗi row ra HTTP/file, connection vẫn bị giữ trong suốt thời gian streaming.

Streaming giảm heap nhưng có thể tăng connection hold time.

Các cách giảm tác động:
- Chỉ select cột cần thiết.
- Dùng fetch size phù hợp với driver.
- Xử lý mỗi page trong thời gian ngắn.
- Ghi ra file theo chunk nhưng không giữ transaction lâu nếu không cần snapshot.
- Dùng keyset pagination để đọc các page bằng transaction/connection ngắn.
- Tách export lớn thành job nền nếu request tương tác không thể giữ connection lâu.

### 10.1. Fetch size không có nghĩa mọi driver hoạt động giống nhau

setFetchSize() là hint cho driver. Một số driver cần auto-commit false hoặc cursor mode riêng để stream dữ liệu; một số có thể vẫn buffer kết quả. Kiểm tra tài liệu driver và đo heap/hold time trên phiên bản đang dùng.

### 10.2. Pagination và consistency

Keyset pagination dựa trên khóa ổn định, ví dụ id tăng dần, thường tránh chi phí OFFSET lớn và cho phép đóng connection giữa các page.

Nhưng mỗi page có thể nhìn thấy snapshot khác nhau nếu transaction kết thúc giữa page. Nếu export cần snapshot nhất quán, cần chọn isolation/snapshot strategy phù hợp hoặc tạo bản snapshot/materialized dataset. Không hy sinh consistency mà không nêu rõ yêu cầu nghiệp vụ.

## 11. Giảm lock contention và thời gian chờ trong transaction

Một transaction có thể giữ connection lâu không phải vì query tốn CPU mà vì đang chờ lock từ transaction khác.

Các cách giảm:
- Cập nhật ít row nhất có thể.
- Có index cho predicate để tránh lock phạm vi rộng không cần thiết.
- Giữ thứ tự lock nhất quán giữa các transaction.
- Tránh gọi remote service trong lúc giữ row lock.
- Không chờ user hoặc queue trong transaction.
- Đặt lock timeout và statement timeout theo SLA.
- Dùng optimistic locking/version khi phù hợp.
- Chia công việc lớn thành chunk nếu nghiệp vụ cho phép.

### 11.1. Optimistic locking

Một update có thể dùng version để phát hiện dữ liệu đã thay đổi:

    UPDATE inventory
       SET quantity = ?, version = version + 1
     WHERE item_id = ?
       AND version = ?;

Nếu update count bằng 0, record đã thay đổi hoặc không còn tồn tại theo điều kiện. Ứng dụng xử lý conflict theo nghiệp vụ thay vì giữ lock trong lúc làm các bước bên ngoài.

### 11.2. Deadlock và retry

Deadlock khiến một transaction bị database chọn làm nạn nhân. Rollback và retry có thể cần thiết, nhưng retry phải có giới hạn, backoff và chỉ lặp lại một transaction có thể chạy lại an toàn.

Không retry riêng statement giữa chừng nếu transaction trước đã rollback một phần theo semantics database. Thường phải chạy lại toàn bộ unit of work từ đầu với dữ liệu và idempotency được kiểm soát.

## 12. Không gọi remote service trong transaction: dùng outbox khi cần

Nếu thay đổi database cần dẫn tới message hoặc HTTP side effect, gọi trực tiếp remote service trong transaction tạo hai vấn đề:

1. Giữ connection và lock trong thời gian network.
2. Không có atomic commit chung giữa database và remote service.

Transactional outbox giải quyết bằng cách ghi business data và event cần gửi vào cùng database transaction:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            updateOrder(connection, orderId, "PAYMENT_PENDING");
            insertOutboxEvent(connection, eventId, orderId, "PAYMENT_REQUESTED");
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            rollbackPreservingFailure(connection, failure);
            throw failure;
        }
    }

Worker đọc outbox trong transaction ngắn, claim event, commit rồi gửi message/HTTP bên ngoài transaction. Sau đó worker cập nhật trạng thái event bằng transaction khác.

Claim nên có lease hoặc trạng thái có thời hạn để event có thể được worker khác nhận lại nếu process crash sau khi claim. Cơ chế claim và lease cần được cập nhật nguyên tử trong database; cú pháp cụ thể phụ thuộc database.

Outbox thường cung cấp delivery at-least-once. Consumer cần idempotency/deduplication vì event có thể được gửi lại nếu worker crash sau khi gửi nhưng trước khi đánh dấu delivered.

### 12.1. Không giữ transaction trong lúc chờ broker

Một biến thể không tốt là mở transaction, insert event, gửi message đồng bộ rồi commit. Nếu broker chậm, connection vẫn bị giữ; nếu commit thất bại sau khi message đã gửi, hệ thống có thể phát event dù business transaction rollback.

Ghi outbox trong cùng transaction là cách giữ atomicity giữa business data và ý định phát event mà không giữ connection qua network call.

## 13. Connection pool sizing không thay thế việc giảm hold time

Pool quá nhỏ gây chờ lấy connection; pool quá lớn có thể làm database quá tải bởi quá nhiều query đồng thời, tăng context switching, lock contention và memory trên database.

Một ước lượng ban đầu dựa trên Little's Law:

    Average active connections
      ≈ transaction throughput × average connection hold time

Ví dụ, nếu service xử lý 300 transaction/giây và mỗi transaction giữ connection trung bình 40 ms:

    300 × 0.040 = 12 average active connections

Đây là trung bình theo tải ổn định, không phải pool max. Cần tính burst, p95/p99 hold time, transaction concurrency, số replica và khả năng database. Nếu hold time giảm từ 200 ms xuống 50 ms ở cùng 300 transaction/giây, số connection hoạt động trung bình theo mô hình giảm từ khoảng 60 xuống 15.

Tăng pool size để che hold time dài có thể đẩy áp lực sang database. Hãy tối ưu transaction và query trước, sau đó chọn pool size theo benchmark và database capacity.

### 13.1. Tính tổng pool theo replica

Nếu mỗi replica có maximumPoolSize là 30 và autoscaling có thể chạy 10 replica, database có thể nhận tới 300 connection từ service đó. Cộng thêm worker, migration, admin tool và service khác.

Pool max phải được tính ở cấp database, không chỉ từng JVM. Chừa connection cho quản trị và tác vụ nền; không để mọi replica cùng chiếm hết giới hạn database.

### 13.2. Pool size và throughput không tăng tuyến tính

Khi pool đã đủ để tận dụng CPU, I/O và database capacity, tăng thêm connection có thể làm throughput đứng yên hoặc giảm. Nhiều transaction đồng thời tranh lock, buffer và CPU có thể kéo dài thời gian query và hold time.

Dùng load test để tìm điểm throughput ổn định và latency bắt đầu tăng. Đặt max pool quanh vùng hiệu quả đó, không dựa vào số thread của ứng dụng một cách máy móc.

### 13.3. Các cấu hình pool cần xem cùng nhau

Tên thuộc tính phụ thuộc pool. Ví dụ HikariCP thường có maximumPoolSize, minimumIdle, connectionTimeout, idleTimeout, maxLifetime và leakDetectionThreshold. Chúng điều khiển số connection tối đa/tối thiểu, thời gian chờ acquire, vòng đời connection nhàn rỗi và cảnh báo connection được mượn quá lâu.

Leak detection threshold là tín hiệu điều tra long hold, không phải cơ chế tự đóng connection an toàn. Đặt maxLifetime phù hợp với timeout của database/proxy/network để pool chủ động thay connection cũ; tránh cấu hình mọi connection hết hạn cùng lúc gây reconnect burst. Xem tài liệu pool cụ thể trước khi áp dụng tên hoặc đơn vị cấu hình.

## 14. Timeout cho acquire, query và transaction

Các timeout bảo vệ các giai đoạn khác nhau:

| Timeout | Phạm vi |
|---|---|
| Connection acquisition timeout | Chờ pool cấp connection |
| Statement/query timeout | Thời gian statement được phép chạy theo driver/database semantics |
| Lock timeout | Thời gian chờ lock |
| Network/socket timeout | Chờ giao tiếp với database |
| Transaction timeout | Tổng thời gian transaction theo transaction manager/database |
| Request deadline | Tổng thời gian request từ đầu tới cuối |

Connection pool thường có connectionTimeout hoặc tên tương đương. JDBC Statement.setQueryTimeout() nhận thời gian tính bằng giây theo API JDBC và đặt giới hạn thực thi statement theo contract driver. Connection.setNetworkTimeout(executor, milliseconds) đặt giới hạn chờ phản hồi mạng theo hỗ trợ của driver; khi hết hạn, connection có thể bị đánh dấu không còn dùng được. Một số database có lock_timeout hoặc statement_timeout riêng.

Timeout không tự động bảo đảm query đã dừng ngay. Sau cancel hoặc timeout, kiểm tra driver/database đã dừng statement chưa và connection còn hợp lệ không. Nếu connection bị hỏng, pool cần loại bỏ thay vì trả lại cho request khác.

### 14.1. Không giữ connection khi chờ retry

Nếu query thất bại tạm thời, rollback và close connection trước khi backoff. Không sleep giữa các retry trong khi vẫn giữ connection hoặc transaction. Lấy connection mới khi bắt đầu attempt tiếp theo nếu policy yêu cầu.

### 14.2. Tổng deadline phải nhất quán

Request deadline cần bao gồm acquire wait, query, xử lý và remote call. Không cấp riêng 30 giây cho mỗi bước khi SLA tổng chỉ 10 giây. Truyền thời gian còn lại xuống các tầng và không bắt đầu transaction nếu gần hết deadline đến mức không thể hoàn tất an toàn.

## 15. Cancellation và trả connection đúng lúc

Khi request bị hủy, JDBC operation có thể vẫn đang chạy. Future.cancel(true) chỉ gửi interrupt tới thread trong một số execution model; JDBC driver không nhất thiết dừng query ngay theo interrupt.

Có thể cần:
- Statement.cancel() theo API/driver.
- Query timeout hoặc database-side statement timeout.
- Connection network timeout.
- Transaction rollback khi operation đã dừng an toàn.
- Đóng connection nếu driver không còn tin cậy và pool loại bỏ physical connection.
- Theo dõi query còn chạy trên database sau khi caller đã timeout.

Không trả connection về pool trong khi thread khác vẫn đang sử dụng Statement hoặc ResultSet. Điều đó có thể cho request khác dùng cùng physical connection khi query cũ vẫn còn hoạt động.

### 15.1. Caller timeout không phải query completion

Caller có thể ngừng chờ nhưng query vẫn đang chạy ở database. Chỉ release permit và connection sau khi operation thực sự kết thúc hoặc connection được đánh dấu broken và loại khỏi pool theo cơ chế an toàn.

### 15.2. Cleanup ResultSet và Statement

Dùng try-with-resources lồng nhau hoặc khai báo nhiều resource:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                processRow(resultSet);
            }
        }
    }

Đóng ResultSet, Statement và Connection theo đúng ownership. Với pooled connection, close cuối cùng trả logical connection về pool sau khi statement/result set được đóng.

## 16. Đo và cảnh báo connection hold time

Metric quan trọng nên có:

- Connection acquisition wait time: p50/p95/p99.
- Connection hold time: p50/p95/p99.
- Transaction duration.
- SQL execution duration theo query class.
- Active, idle, pending và maximum pool connections.
- Connection timeout và pool exhaustion count.
- Transaction rollback/commit count.
- Lock wait, deadlock và statement timeout.
- Connection leak detection count.
- Số connection bị evict do lỗi.
- Số transaction mở lâu hơn ngưỡng.
- Số request đang giữ connection nhưng không chạy SQL.

Một số pool có leak detection threshold. Nó hữu ích để cảnh báo connection được mượn lâu, nhưng threshold thấp có thể tạo false positive cho transaction/report hợp lệ. Leak detection không thay thế việc đo hold time và xác định code path.

### 16.1. Phân biệt connection leak với hold time dài

- Leak: connection được mượn nhưng không được trả, thường không có close tương ứng.
- Long hold: connection cuối cùng được trả nhưng bị giữ lâu trong một operation.
- Pool saturation: nhiều connection đang active/pending và acquire wait tăng.
- Database saturation: query/lock duration tăng, dù pool có thể còn idle.

Các triệu chứng có thể trùng nhau. Cần đối chiếu active connection, hold duration, thread dump, query activity và log acquire/close.

### 16.2. Gắn trace với transaction

Có thể ghi trace/span cho acquire, transaction, từng query và close. Gắn correlation ID hoặc trace ID vào log, không dùng user ID hay SQL parameter nhạy cảm làm metric label cardinality cao.

Một trace cho thấy transaction đã commit ở 30 ms nhưng connection chỉ được trả ở 800 ms giúp tìm chính xác code sau commit vẫn giữ connection.

## 17. Kiểm thử để xác nhận thời gian giữ connection giảm

Đừng chỉ kiểm tra pool không cạn trong một unit test. Cần kiểm thử cả thời gian và hành vi dưới concurrency.

### 17.1. Test connection được trả ngay sau transaction

Dùng DataSource test double hoặc proxy để ghi timestamp getConnection(), commit/rollback và close(). Xác nhận close xảy ra ngay sau transaction boundary, trước khi phần HTTP/CPU work bên ngoài bắt đầu.

### 17.2. Test remote call chậm

Giả lập payment/HTTP service chậm bằng latch. Xác nhận:
- Transaction DB đã commit hoặc kết thúc trước khi remote call bắt đầu nếu workflow cho phép.
- Connection không bị giữ trong lúc chờ remote.
- Outbox event được ghi cùng business transaction.
- Worker retry không giữ connection trong backoff.

### 17.3. Test pool saturation

Dùng pool nhỏ có giới hạn, chạy nhiều request đồng thời và đo:
- Acquire wait p95/p99.
- Connection hold p95/p99.
- Active/pending count.
- Timeout count.
- Throughput và request latency.

Sau khi rút transaction, acquire wait và pending queue nên giảm dưới cùng workload nếu hold time là nguyên nhân. Không yêu cầu mọi metric giảm nếu bottleneck thực tế là database.

### 17.4. Test lỗi và cancellation

Kiểm tra SQL exception, commit failure, rollback failure, query timeout, cancel khi đang đọc ResultSet và executor shutdown. Xác nhận statement/result set được đóng, transaction rollback theo contract và connection được trả hoặc evict an toàn.

## 18. Những lỗi thường gặp

1. Gọi HTTP hoặc message broker trong khi giữ transaction.
2. Giữ connection trong lúc serialize response, ghi file hoặc xử lý CPU.
3. Chờ người dùng hoặc sleep trong transaction.
4. Tách transaction để giảm hold time nhưng làm mất atomicity nghiệp vụ.
5. Kiểm tra dữ liệu ngoài transaction rồi ghi mà không revalidate concurrency.
6. Không rollback khi exception.
7. Không close ResultSet, Statement hoặc Connection.
8. Nghĩ Connection.close() luôn đóng physical socket thay vì trả về pool.
9. Dùng connection đã trả pool hoặc chia sẻ connection giữa thread.
10. Stream ResultSet chậm qua network mà giữ transaction dài.
11. Dùng batch quá lớn và giữ transaction không giới hạn.
12. Tăng pool size để che query chậm hoặc connection hold time.
13. Không tính tổng pool max theo số replica.
14. Backoff/retry trong khi vẫn giữ connection.
15. Nghĩ Future.cancel(true) luôn dừng JDBC query.
16. Trả connection về pool khi statement cũ vẫn đang chạy.
17. Dùng leak detection threshold như metric duy nhất.
18. Không phân biệt acquire wait, hold time, transaction duration và SQL time.

## 19. Checklist thiết kế và vận hành

Trước khi đưa transaction/JDBC code vào production, hãy xác nhận:

- Transaction chỉ bao quanh các thay đổi DB cần atomic commit/rollback.
- Parse, validation, CPU và network không cần thiết được thực hiện ngoài transaction.
- Remote side effect được phối hợp bằng outbox/saga/idempotency khi cần.
- Query plan, index, N+1 và round-trip được tối ưu.
- Batch size và fetch size có giới hạn và được benchmark.
- ResultSet streaming không giữ connection lâu hơn mức chấp nhận.
- Lock order, isolation và optimistic concurrency được chọn rõ.
- Mọi đường exception đều rollback hoặc xử lý trạng thái transaction.
- Statement, ResultSet và Connection được đóng đúng owner.
- Connection state/session state được reset theo pool contract.
- Acquire, query, lock, transaction và request deadline có timeout riêng.
- Cancellation không trả connection khi query vẫn đang dùng.
- Pool size được tính theo DB capacity và tổng số replica.
- Acquire wait, hold time, transaction duration và SQL duration có metric riêng.
- Có load test cho pool saturation, remote delay, lock contention và cancellation.
- Retry có backoff, budget và idempotency; không giữ connection trong lúc chờ.
- Leak detection và cảnh báo long hold có threshold phù hợp.

Giảm thời gian giữ connection là giảm thời gian một request chiếm slot pool, không phải cắt bỏ các thao tác cần thiết của transaction. Hãy giữ transaction ngắn quanh các thay đổi dữ liệu cần tính nguyên tử, đưa công việc không liên quan ra ngoài, tối ưu query và lock, đồng thời đo riêng acquire wait, transaction duration và connection hold time. Khi ownership, timeout và pool budget rõ ràng, database connection được dùng hiệu quả hơn mà tính đúng đắn của dữ liệu vẫn được bảo toàn.

