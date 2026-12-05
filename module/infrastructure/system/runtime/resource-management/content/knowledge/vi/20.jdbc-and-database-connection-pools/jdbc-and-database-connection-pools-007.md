# Commit, rollback và thu hồi khi phát sinh exception

## 1. Vì sao transaction và cleanup phải được thiết kế cùng nhau?

Một thao tác nghiệp vụ thường gồm nhiều câu SQL có quan hệ với nhau. Ví dụ, chuyển tiền cần trừ số dư tài khoản nguồn, cộng số dư tài khoản đích và ghi lịch sử giao dịch. Nếu câu lệnh đầu thành công nhưng câu lệnh sau thất bại, ứng dụng không được để database ở trạng thái chỉ hoàn thành một nửa nghiệp vụ.

Transaction cung cấp ranh giới commit/rollback để các thay đổi được xác nhận cùng nhau hoặc bị hủy theo khả năng của database. Nhưng transaction cũng giữ tài nguyên: connection, transaction state, lock, cursor, statement và đôi khi cả snapshot/version trong database. Nếu exception làm code thoát mà không rollback hoặc trả connection, hệ thống có thể giữ lock lâu, làm pool cạn và khiến request khác phải chờ.

Vì vậy, mỗi transaction cần có một owner chịu trách nhiệm cho toàn bộ vòng đời:

1. Lấy connection từ `DataSource`.
2. Bắt đầu transaction.
3. Thực hiện các câu SQL trong cùng connection.
4. Commit nếu toàn bộ công việc thành công.
5. Rollback khi có lỗi trước khi transaction được xác nhận thành công.
6. Đóng statement/result set.
7. Đóng connection để trả về pool hoặc giải phóng connection vật lý.

Cleanup phải xảy ra trên cả đường thành công, exception, cancellation và timeout. Không để từng DAO tự commit/close connection nếu transaction bao trùm nhiều DAO; transaction boundary cần nằm ở tầng điều phối nghiệp vụ.

## 2. Connection, transaction và connection pool

`DataSource` là abstraction chuẩn JDBC để lấy connection. Trong ứng dụng dùng pool, `DataSource.getConnection()` thường trả về một proxy/logical connection đại diện cho connection vật lý đang được pool quản lý.

| Thành phần | Vai trò | Vòng đời |
|---|---|---|
| `DataSource` | Cung cấp connection và cấu hình pool | Thường thuộc application/service lifecycle |
| Logical `Connection` | Handle mà code mượn từ pool | Từ `getConnection()` đến `close()` |
| Physical connection | Kết nối TCP/session thật tới database | Được pool giữ và tái sử dụng; chỉ đóng vật lý khi pool loại bỏ |
| `Statement`/`PreparedStatement` | Thực thi SQL | Theo từng thao tác hoặc nhóm câu lệnh |
| `ResultSet` | Cursor đọc kết quả truy vấn | Đóng sau khi đọc xong |
| Transaction | Nhóm thay đổi dữ liệu cùng một connection | Từ lúc tắt auto-commit/bắt đầu transaction đến commit hoặc rollback |

Trong môi trường pool, gọi `connection.close()` thường trả logical connection về pool, không nhất thiết đóng TCP socket. Đây là hành động bắt buộc để pool tái sử dụng connection. Không giữ connection sau khi method hoàn tất và không chờ garbage collector thu hồi nó.

## 3. Auto-commit và manual transaction

### 3.1. Auto-commit

Theo JDBC, connection mới thường ở chế độ auto-commit mặc định, trừ khi datasource/driver cấu hình khác. Khi `autoCommit=true`, mỗi statement được xem như một transaction riêng và database commit sau khi statement hoàn tất.

Điều này phù hợp với thao tác độc lập. Nhưng nếu nghiệp vụ gồm nhiều câu SQL cần atomicity, auto-commit có thể khiến câu đầu đã commit trước khi câu sau thất bại.

### 3.2. Manual transaction

Khi gọi `setAutoCommit(false)`, connection chuyển sang chế độ manual transaction: các statement tiếp theo thuộc transaction do ứng dụng quản lý và được kết thúc bằng `commit()` hoặc `rollback()`. Database/driver thường bắt đầu transaction thực tế khi statement đầu tiên được thực thi; chi tiết thời điểm tạo transaction phụ thuộc database:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccountA(connection);
        updateAccountB(connection);
        insertTransferHistory(connection);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        connection.rollback();
        throw failure;
    }
}
```

Đây là hình dạng tối thiểu để minh họa transaction. Code production cần xử lý riêng trường hợp `rollback()` cũng ném exception để không làm mất lỗi gốc; phần tiếp theo trình bày cách làm an toàn hơn.

Mọi statement thuộc cùng một transaction phải dùng cùng connection. Nếu mỗi DAO tự gọi `dataSource.getConnection()`, các câu lệnh có thể chạy trên những transaction khác nhau và `rollback()` ở connection này không thể hoàn tác thay đổi đã commit ở connection khác.

## 4. Transaction boundary nên nằm ở tầng nghiệp vụ

Giả sử thao tác chuyển tiền cần gọi ba DAO. Service sở hữu connection và transaction; DAO nhận connection được truyền vào, thực hiện SQL rồi trả kết quả. DAO không tự commit, rollback hoặc đóng connection do service sở hữu.

```text
TransferService
  ├── lấy Connection
  ├── setAutoCommit(false)
  ├── AccountDao.debit(connection, ...)
  ├── AccountDao.credit(connection, ...)
  ├── TransferDao.insertHistory(connection, ...)
  ├── commit()
  └── close() -> trả connection về pool
```

Thiết kế này giúp transaction bao phủ đúng toàn bộ nghiệp vụ. Nó cũng làm ownership rõ ràng: service quản lý connection, còn DAO chỉ quản lý statement/result set do chính DAO tạo.

Không truyền connection ra khỏi transaction scope hoặc lưu connection trong field của singleton service. Connection là tài nguyên mượn theo operation, không phải object dùng chung giữa nhiều request.

## 5. Đóng Statement và ResultSet bằng try-with-resources

`Connection`, `Statement`, `PreparedStatement` và `ResultSet` đều triển khai `AutoCloseable`. Dùng try-with-resources để đảm bảo chúng được đóng kể cả khi truy vấn hoặc xử lý kết quả phát sinh exception.

```java
long readBalance(Connection connection, long accountId)
        throws SQLException {
    String sql = "SELECT balance FROM account WHERE id = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new SQLException("Account not found");
            }
            return result.getLong("balance");
        }
    }
}
```

Khi block trong cùng kết thúc, `ResultSet` được đóng trước rồi `PreparedStatement` được đóng. Connection vẫn thuộc caller và không bị đóng bởi DAO.

Nếu một statement mở cursor hoặc streaming result lớn, giữ `ResultSet` quá lâu có thể giữ server-side cursor, connection và transaction snapshot. Đọc dữ liệu trong scope cần thiết rồi đóng sớm; không đưa `ResultSet` ra ngoài method để xử lý sau khi connection đã trả về pool.

## 6. Rollback khi exception và giữ lại lỗi gốc

Một lỗi trong transaction thường cần hai hành động: rollback để hủy các thay đổi chưa commit, sau đó đóng connection để trả tài nguyên. Nhưng rollback cũng có thể thất bại do network đã mất, database restart hoặc connection không còn hợp lệ.

Nếu rollback ném exception trong `catch`, exception rollback có thể che mất exception ban đầu. Hãy gắn rollback failure vào exception gốc bằng `addSuppressed()` rồi ném lại lỗi gốc.

```java
static void rollbackPreservingFailure(
        Connection connection, Throwable originalFailure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        originalFailure.addSuppressed(rollbackFailure);
    }
}
```

Sau đó, caller/logging có thể xem exception chính và các suppressed exception để hiểu cả lỗi nghiệp vụ lẫn lỗi cleanup. Không bỏ qua rollback failure vì connection có thể vẫn giữ transaction state không rõ ràng.

## 7. Ví dụ transaction helper có rollback an toàn

Một helper có thể gom transaction boundary để các service dùng cùng quy tắc:

```java
@FunctionalInterface
interface SqlWork<T> {
    T execute(Connection connection) throws SQLException;
}

static <T> T inTransaction(DataSource dataSource, SqlWork<T> work)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                    "Expected a clean connection in auto-commit mode");
        }

        connection.setAutoCommit(false);
        try {
            T result = work.execute(connection);
            connection.commit();
            return result;
        } catch (SQLException | RuntimeException | Error failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Helper giả định mỗi lần mượn connection bắt đầu ở trạng thái sạch với `autoCommit=true`, không chạy lồng trong một transaction có sẵn và `work` không tự commit/close connection. Nếu hệ thống dùng transaction manager hoặc nested transaction, phải dùng cơ chế của transaction manager thay vì lồng helper độc lập.

Try-with-resources đóng logical connection khi rời block, kể cả khi `commit()` hoặc `rollback()` thất bại. Với pooled datasource, pool nhận lại connection và có trách nhiệm reset state theo cấu hình; nếu connection không còn an toàn để tái sử dụng, pool cần loại bỏ nó theo cơ chế của implementation.

### 7.1. Vì sao không đặt `setAutoCommit(true)` trong `finally` một cách máy móc?

Theo JDBC, chuyển `autoCommit` từ `false` sang `true` khi transaction đang hoạt động có thể commit transaction hiện tại. Nếu code gọi `setAutoCommit(true)` trước khi chắc chắn đã commit/rollback, cleanup có thể vô tình xác nhận dữ liệu mà ứng dụng định rollback.

Với pooled connection, hãy để pool reset connection state theo contract và cấu hình của nó sau khi logical connection được đóng. Nếu ứng dụng tự quản lý một connection có thể tái sử dụng ngoài pool, phải thiết kế reset state sau khi transaction đã kết thúc chắc chắn. Không đổi auto-commit trước khi giải quyết transaction outcome.

## 8. Commit thành công và lỗi khi commit

Nếu `commit()` trả về bình thường, database đã xác nhận commit theo contract của driver/database. Sau đó ứng dụng có thể trả kết quả thành công và connection được đóng/trả về pool.

Trường hợp khó hơn là `commit()` ném exception vì network đứt hoặc database không phản hồi đúng lúc. Ứng dụng có thể không biết commit đã được database ghi nhận hay chưa:

- Database có thể chưa commit và transaction sẽ rollback khi session mất.
- Database có thể đã commit nhưng acknowledgement bị mất trên network.
- Driver có thể không xác định được kết quả cuối cùng.

Đây là **kết quả commit không chắc chắn**. Gọi `rollback()` sau lỗi commit là nỗ lực cleanup hợp lý, nhưng không thể bảo đảm hoàn tác nếu database đã commit thành công.

Không tự động retry một transaction có side effect chỉ vì `commit()` ném exception. Retry có thể ghi giao dịch hai lần. Cần idempotency key, unique constraint, operation ID hoặc bước tra cứu trạng thái để xác định kết quả trước khi thử lại.

## 9. Rollback không thay thế cleanup tài nguyên

`rollback()` kết thúc hoặc hủy các thay đổi trong transaction theo database semantics. Nó không thay thế việc đóng `ResultSet`, `Statement` và `Connection`.

| Thao tác | Tác dụng | Không thay thế |
|---|---|---|
| `ResultSet.close()` | Đóng cursor/kết quả truy vấn | Rollback transaction |
| `Statement.close()` | Giải phóng statement và resource liên quan | Đóng connection |
| `Connection.rollback()` | Hủy thay đổi chưa commit trong transaction hiện tại | Trả connection về pool |
| `Connection.commit()` | Xác nhận transaction hiện tại | Đóng statement/result set |
| `Connection.close()` | Đóng connection hoặc trả logical connection về pool | Tự thay thế quy tắc transaction rõ ràng |

Pool thường có thể rollback transaction còn mở khi connection được trả về, nhưng không nên dựa vào hành vi đó như transaction policy chính. Ứng dụng phải rollback tường minh khi biết operation thất bại, sau đó mới close connection.

## 10. Điều gì xảy ra khi close connection trả về pool?

Với pool, `Connection.close()` thường đóng logical handle. Pool có thể:

- Rollback transaction còn mở nếu cần theo implementation.
- Reset `autoCommit`, isolation level, read-only, catalog/schema, network timeout và các state được pool quản lý.
- Xóa warning hoặc trạng thái session theo cấu hình.
- Đánh dấu connection không hợp lệ nếu phát hiện lỗi fatal.
- Trả physical connection về danh sách idle để request khác mượn.

Chi tiết reset và validation phụ thuộc pool/driver. Ứng dụng nên trả connection trong trạng thái transaction đã kết thúc và không để state tùy chỉnh rò sang borrower tiếp theo.

Nếu rollback thất bại hoặc connection bị lỗi nghiêm trọng, không tiếp tục dùng connection đó. Một số pool tự phát hiện SQLState/fatal exception và loại connection; trong trường hợp cần thiết, dùng API invalidation/eviction riêng của pool đang dùng. JDBC chuẩn không cung cấp một API portable để yêu cầu mọi pool loại bỏ physical connection theo cùng cách.

## 11. Exception trong từng giai đoạn

| Giai đoạn | Ví dụ lỗi | Hành động |
|---|---|---|
| Lấy connection | Pool timeout, database unavailable | Không có connection để rollback; ghi nhận acquisition failure |
| Bắt đầu transaction | `setAutoCommit(false)` thất bại | Đóng connection; không chạy statement |
| Thực thi SQL | Constraint violation, deadlock, timeout | Rollback transaction; đóng statement/result set; close connection |
| Xử lý kết quả | Mapping/parser ném runtime exception | Rollback nếu transaction chưa commit |
| Commit | Network error, database failover | Rollback best effort; outcome có thể không rõ; tra cứu/idempotency trước retry |
| Rollback | Connection đã mất hoặc transaction state lỗi | Giữ rollback exception; loại connection khỏi pool nếu cần |
| Close/return pool | Driver/pool báo lỗi khi trả connection | Ghi nhận cleanup failure; pool cần xử lý connection không hợp lệ |

Không nên bắt mọi exception rồi trả kết quả thành công hoặc chỉ log rồi tiếp tục. Exception phải được chuyển lên transaction owner để quyết định rollback và kết quả nghiệp vụ.

## 12. Timeout và cancellation trong transaction

Một transaction có thể giữ connection và database lock trong lúc chờ query. Cần timeout ở nhiều tầng:

- Connection acquisition timeout: giới hạn thời gian chờ lấy connection từ pool.
- Query timeout: giới hạn thời gian statement chạy theo driver/database semantics.
- Network/socket timeout: giới hạn chờ I/O ở tầng driver.
- Transaction timeout: giới hạn tổng thời gian transaction theo framework/database.
- Request deadline: giới hạn tổng thời gian nghiệp vụ.

JDBC `Statement.setQueryTimeout(seconds)` cho phép đặt query timeout theo giây; driver có thể triển khai bằng cách hủy statement hoặc theo cơ chế riêng. Không giả định timeout query luôn giải phóng connection ngay lập tức. Cần kiểm thử driver và database thực tế.

Khi request bị cancel hoặc hết deadline, transaction owner nên yêu cầu dừng query nếu driver hỗ trợ, rollback transaction và close connection. Không để thread bị cancel thoát khỏi method mà bỏ connection trong pool.

Nếu code đang chờ `ResultSet.next()` hoặc network read, Java thread interruption không bảo đảm mọi JDBC driver dừng query ngay. Dùng query/network timeout và cơ chế cancel theo driver; nếu connection không còn đáng tin cậy, pool cần loại bỏ nó.

## 13. Không giữ transaction khi làm việc ngoài database

Một lỗi thiết kế là mở transaction rồi gọi HTTP service, ghi file lớn hoặc chờ người dùng trong khi connection và lock vẫn được giữ.

Ví dụ không nên:

```java
connection.setAutoCommit(false);
try {
    updateOrder(connection);
    callRemotePaymentService(); // Có thể chờ nhiều giây.
    writeLargeFile();           // Giữ transaction trong lúc I/O.
    connection.commit();
} catch (Exception failure) {
    connection.rollback();
    throw failure;
}
```

Trong thời gian gọi remote service hoặc ghi file, connection và lock database vẫn có thể bị giữ. Điều này làm pool giảm capacity, tăng lock contention và deadlock risk.

Nên chuẩn bị dữ liệu ngoài transaction khi có thể, mở transaction ngắn để đọc/ghi các thay đổi cần atomicity, rồi commit sớm. Nếu cần phối hợp database với HTTP/message broker, cân nhắc outbox, saga hoặc compensation thay vì giữ transaction mở xuyên qua network call.

Không di chuyển thao tác ra ngoài transaction nếu nó làm mất điều kiện nhất quán. Hãy xác định chính xác phần dữ liệu cần khóa và ranh giới commit.

## 14. Transaction lồng nhau và ownership

Nếu một service method gọi service khác và cả hai cùng tự lấy connection/commit, nghiệp vụ có thể bị tách thành nhiều transaction. Transaction ngoài rollback không thể tự hoàn tác transaction trong đã commit.

Một số framework hỗ trợ propagation như REQUIRED, REQUIRES_NEW hoặc savepoint, nhưng semantics khác nhau:

- REQUIRED thường tham gia transaction hiện tại nếu có.
- REQUIRES_NEW có thể suspend transaction ngoài và mở transaction độc lập; nó cần connection bổ sung và có thể làm pool cạn nếu lạm dụng.
- Savepoint cho phép rollback một phần transaction trong cùng connection, nhưng không phải một transaction độc lập.

Nếu không dùng transaction manager, hãy truyền cùng `Connection` xuống các DAO và để một owner duy nhất quyết định commit/rollback. Không lưu connection trong ThreadLocal tùy tiện nếu không có cơ chế cleanup chắc chắn; thread pool tái sử dụng thread có thể làm state rò sang request khác.

## 15. Savepoint cho rollback một phần

Khi nghiệp vụ cho phép thử một bước tùy chọn rồi tiếp tục phần còn lại, có thể dùng `Savepoint`:

```java
connection.setAutoCommit(false);
try {
    updateRequiredData(connection);
    Savepoint optionalStep = connection.setSavepoint();

    try {
        updateOptionalData(connection);
        connection.releaseSavepoint(optionalStep);
    } catch (SQLException optionalFailure) {
        connection.rollback(optionalStep);
        connection.releaseSavepoint(optionalStep);
        recordOptionalStepFailure(optionalFailure);
    }

    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

Savepoint chỉ có hiệu lực trong transaction hiện tại và phụ thuộc database/driver hỗ trợ. Sau rollback về savepoint, transaction vẫn mở và cần commit hoặc rollback toàn bộ. Không dùng savepoint để che giấu lỗi bắt buộc của nghiệp vụ; chỉ áp dụng cho bước thật sự tùy chọn.

## 16. Retry sau rollback và deadlock

Một số database có thể abort transaction do deadlock hoặc serialization failure. Khi đó ứng dụng có thể retry toàn bộ transaction nếu:

- Lỗi được phân loại là transient/retryable theo database/driver.
- Transaction trước đã rollback hoặc được xác nhận aborted.
- Operation có thể thực thi lại an toàn.
- Có số lần thử tối đa, backoff và jitter.
- Deadline tổng vẫn còn đủ.
- Không có side effect ngoài database đã xảy ra trước retry.

Không retry riêng statement giữa chừng nếu transaction đã bị database abort. Thường phải bắt đầu transaction mới và chạy lại toàn bộ unit of work.

Với lỗi commit không rõ kết quả, không được coi nó giống deadlock đã rollback chắc chắn. Dùng idempotency key/unique constraint hoặc truy vấn trạng thái operation trước khi gửi lại.

## 17. Pool exhaustion và dấu hiệu transaction không được thu hồi

Nếu connection không được close hoặc transaction giữ quá lâu, pool có thể hết connection khả dụng. Request mới sẽ chờ acquisition timeout rồi thất bại.

Các dấu hiệu thường gặp:

- Active connections luôn chạm maximum pool size.
- Idle connections bằng 0 trong thời gian dài.
- Pending borrowers và acquisition latency tăng.
- Leak detection cảnh báo connection được mượn quá lâu.
- Database hiển thị transaction/session idle-in-transaction hoặc lock wait kéo dài.
- Request latency tăng dù CPU của application không cao.

Pool lớn hơn không tự sửa leak. Tăng maximum pool size có thể làm database nhận quá nhiều session và giảm hiệu năng. Trước hết, kiểm tra connection ownership, transaction duration, query time và cleanup path.

## 18. Metrics và logging cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| `db_pool_active` | Số connection đang được borrower giữ |
| `db_pool_idle` | Số connection sẵn sàng cho borrower |
| `db_pool_pending` | Số request đang chờ connection |
| `db_connection_acquire_duration` | Thời gian lấy connection |
| `db_connection_usage_duration` | Thời gian từ borrow đến close/return |
| `db_transaction_duration` | Thời gian transaction từ begin đến commit/rollback |
| `db_commit_total` | Số transaction commit thành công |
| `db_rollback_total` | Số transaction rollback |
| `db_rollback_failure_total` | Số lần rollback thất bại |
| `db_commit_unknown_total` | Số commit có kết quả không xác định nếu ứng dụng phân loại được |
| `db_query_timeout_total` | Số query timeout |
| `db_connection_leak_suspected_total` | Số cảnh báo connection giữ quá lâu |

Log nên có operation ID, transaction duration, SQLState/error code, loại thao tác và trạng thái commit/rollback. Không log password, access token, dữ liệu cá nhân hoặc toàn bộ parameter nhạy cảm.

Đối chiếu metrics application với database session/lock view. Một transaction duration dài có thể do query chậm, lock wait, network hoặc code ứng dụng giữ transaction trong lúc làm việc khác.

## 19. Kiểm thử commit, rollback và cleanup

Một bộ kiểm thử transaction nên xác minh cả dữ liệu lẫn tài nguyên:

1. Đường thành công: nhiều câu SQL được commit cùng nhau.
2. Lỗi ở câu SQL thứ hai: câu thứ nhất không còn hiệu lực sau rollback.
3. Runtime exception trong business logic: transaction rollback và connection được close.
4. ResultSet/Statement ném exception: tài nguyên con vẫn được đóng.
5. Rollback ném exception: lỗi rollback xuất hiện trong suppressed exceptions và lỗi gốc vẫn được giữ.
6. Commit ném exception do mô phỏng network loss: hệ thống đánh dấu outcome không rõ và không retry mù.
7. Connection được trả về pool: state auto-commit/isolation/read-only được reset theo cấu hình pool.
8. Cancel/timeout giữa query: statement được cancel theo driver, transaction được rollback và connection được trả hoặc evict.
9. Pool nhỏ dưới tải: không có connection bị giữ sau khi request kết thúc.
10. Deadlock/serialization failure: retry toàn transaction có giới hạn và idempotency.
11. Savepoint: rollback phần tùy chọn nhưng transaction chính vẫn có thể commit.
12. Shutdown: ngừng nhận transaction mới, chờ/cancel transaction đang chạy rồi đóng pool.

Test cần dùng database/driver gần với production cho các hành vi timeout, deadlock, commit failure và pool reset. Mock JDBC có thể xác minh thứ tự gọi method nhưng không mô phỏng đầy đủ semantics của database.

## 20. Những sai lầm thường gặp

- **Quên `commit()`:** transaction manual không được xác nhận. Xác định rõ success path.
- **Quên `rollback()` khi exception:** thay đổi chưa commit và lock có thể bị giữ. Rollback ở transaction owner.
- **Rollback nhưng không close connection:** connection vẫn bị borrower giữ và pool không thể tái sử dụng. Close trong try-with-resources.
- **Đóng connection trước khi rollback:** pool/driver có thể tự xử lý nhưng ứng dụng mất quyền kiểm soát lỗi. Rollback tường minh trước close.
- **DAO tự commit:** phá transaction bao trùm nhiều bước. Để service/transaction manager sở hữu boundary.
- **Mỗi DAO tự lấy connection:** các câu SQL không còn cùng transaction. Truyền cùng connection hoặc dùng transaction manager.
- **Bắt rollback exception rồi bỏ qua:** mất bằng chứng connection có thể không an toàn. Gắn suppressed và xem xét evict.
- **Gọi `setAutoCommit(true)` trong finally khi transaction chưa kết thúc:** có thể commit ngoài ý muốn. Kết thúc transaction trước và để pool reset state.
- **Cho rằng close luôn đóng physical socket:** với pool, close thường trả logical connection. Đây là hành vi cần thiết để reuse.
- **Retry sau commit exception:** commit có thể đã thành công nhưng acknowledgement bị mất. Dùng idempotency và tra cứu trạng thái.
- **Giữ transaction khi gọi HTTP hoặc ghi file:** giữ connection/lock quá lâu. Tách I/O ngoài transaction hoặc dùng outbox/saga.
- **Dùng pool lớn để chữa leak:** tăng session database nhưng không giải quyết ownership. Tìm connection bị giữ lâu.

## 21. Checklist triển khai

- Transaction boundary có nằm ở đúng tầng nghiệp vụ không?
- Mọi statement trong một unit of work có dùng cùng connection không?
- Auto-commit có được đặt đúng và có commit/rollback rõ ràng không?
- ResultSet và Statement có được đóng bằng try-with-resources không?
- Mọi exception trước commit có dẫn tới rollback không?
- Rollback failure có được giữ lại dưới dạng suppressed exception không?
- Commit failure có được xem là có thể không rõ outcome không?
- Connection có luôn được close/return về pool không?
- Pool có reset state và evict connection hỏng theo đúng contract không?
- Có tránh giữ transaction trong lúc gọi network hoặc xử lý file dài không?
- Timeout/cancellation có hủy query, rollback và cleanup connection không?
- Retry có giới hạn, phân loại lỗi và idempotency không?
- Metrics có theo dõi pool active/idle/pending, acquire duration và transaction duration không?
- Đã kiểm thử success, SQL failure, runtime exception, rollback failure, commit ambiguity và pool exhaustion chưa?

## 22. Kết luận

Commit và rollback xác định kết quả của transaction; try-with-resources bảo đảm statement, result set và connection được đóng trên mọi đường kết thúc. Trong ứng dụng dùng connection pool, `Connection.close()` thường trả logical connection về pool để reset và tái sử dụng. Nó không thay thế việc rollback tường minh khi biết transaction thất bại.

Hãy để một transaction owner quản lý toàn bộ unit of work, dùng cùng connection cho các DAO, rollback khi có exception và giữ rollback failure dưới dạng suppressed exception. Đặc biệt, lỗi trong `commit()` có thể để lại kết quả không chắc chắn; không retry side effect mù nếu chưa có idempotency hoặc cơ chế tra cứu trạng thái. Transaction ngắn, cleanup đầy đủ và metrics pool rõ ràng giúp tránh giữ lock, connection và tài nguyên database quá lâu khi ứng dụng gặp lỗi.
