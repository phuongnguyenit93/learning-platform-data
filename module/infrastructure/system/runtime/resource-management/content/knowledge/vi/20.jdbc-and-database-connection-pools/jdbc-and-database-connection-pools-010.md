# Reset trạng thái session trước khi connection được tái sử dụng

Connection pool giữ một nhóm physical database connection để nhiều request có thể mượn và trả lại mà không phải thiết lập TCP, TLS hoặc đăng nhập database cho mỗi lần truy cập. Ứng dụng thường nhận một logical connection handle từ pool. Khi gọi close() trên handle này, pool thu hồi lease và có thể cấp lại cùng physical connection cho request tiếp theo.

Vấn đề xuất hiện khi request trước thay đổi trạng thái session rồi trả connection mà không khôi phục. Request sau có thể thừa hưởng transaction, schema, isolation level, read-only mode, role, session variable, temporary object hoặc cấu hình khác. Đây vừa là lỗi tính đúng đắn, vừa có thể trở thành lỗi bảo mật giữa tenant.

**Reset session** là đưa connection về baseline đã cấu hình trước khi pool cấp lại cho borrower tiếp theo. Reset phải bao gồm cả trạng thái JDBC mà pool nhận biết được và trạng thái session do câu SQL tùy biến tạo ra. Nếu pool không thể chứng minh connection đã sạch, physical connection đó cần bị loại bỏ thay vì đưa lại vào pool.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào vòng đời logical lease và physical connection, transaction cleanup, reset state, ownership, lỗi reset, giới hạn pool và cách quan sát connection bị giữ hoặc bị trả về trong trạng thái bẩn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt logical connection handle với physical database connection.
- Giải thích vì sao close() trên pooled handle thường trả connection về pool.
- Nhận diện trạng thái JDBC và session state có thể rò rỉ giữa các borrower.
- Rollback transaction trước khi reset auto-commit và các thuộc tính khác.
- Khôi phục connection theo baseline do ứng dụng/pool cấu hình.
- Xử lý trạng thái được thay đổi qua SQL mà pool không theo dõi.
- Đóng Statement, ResultSet và resource phụ thuộc trước khi trả connection.
- Loại bỏ physical connection khi reset hoặc validation thất bại.
- Thiết kế transaction scope và tenant isolation an toàn.
- Theo dõi pool usage, reset failure, connection leak và thời gian chờ acquire.

## 1. Logical connection và physical connection

### 1.1. Connection pool tái sử dụng physical connection

Khi ứng dụng gọi DataSource.getConnection(), pool thường trả về một proxy hoặc logical handle. Handle đại diện cho một lease có thời hạn. Bên dưới nó là physical connection đang giữ socket, file descriptor, protocol state và database session.

~~~mermaid
flowchart TD
    A["Request A mượn connection"] --> B["Logical handle A"]
    B --> C["Physical connection / DB session"]
    C --> D["Request A dùng transaction và session"]
    D --> E["close() trả lease về pool"]
    E --> F["Pool reset session"]
    F --> G["Physical connection idle"]
    G --> H["Request B nhận logical handle B"]
~~~

Nếu reset thành công, request B nhận session ở baseline. Nếu reset bị bỏ qua hoặc thất bại mà connection vẫn được tái sử dụng, request B có thể kế thừa state của request A.

### 1.2. close() có ý nghĩa theo ownership

Với DriverManager hoặc một connection không pooled, close() thường đóng physical connection. Với pooled DataSource, close() trên logical handle thường kết thúc lease và báo pool thu hồi connection. Pool quyết định reset, giữ idle hay đóng physical connection.

Vì vậy:

- Luôn đóng logical Connection khi hoàn thành.
- Không giữ logical handle trong field dùng chung sau khi lease kết thúc.
- Không tự đóng physical connection phía sau proxy.
- Không giả định close() luôn đồng nghĩa TCP socket đã đóng.
- Không gọi close() hai lần từ các owner khác nhau nếu wrapper có lifecycle riêng.

Pool implementation có thể khác nhau về reset timing và eviction policy. Đọc contract của pool đang dùng và cấu hình nó rõ ràng.

## 2. Trạng thái session có thể rò rỉ

Một connection không chỉ chứa transaction hiện tại. Database session còn có nhiều thuộc tính sống lâu hơn một câu SQL.

### 2.1. Trạng thái JDBC

| Thuộc tính | API JDBC | Rủi ro nếu không reset |
|---|---|---|
| Auto-commit | getAutoCommit()/setAutoCommit() | Request sau có thể vô tình nằm trong transaction |
| Read-only | isReadOnly()/setReadOnly() | Query hoặc thao tác ghi có behavior khác dự kiến |
| Isolation level | getTransactionIsolation()/setTransactionIsolation() | Mức cô lập và locking khác request trước |
| Catalog | getCatalog()/setCatalog() | Truy vấn chạy trên database/catalog khác |
| Schema | getSchema()/setSchema() | Tên bảng không qualify có thể trỏ schema khác |
| Holdability | getHoldability()/setHoldability() | ResultSet cursor sống qua commit theo policy khác |
| Type map | getTypeMap()/setTypeMap() | Mapping SQL type sang Java type bị thay đổi |
| Client info | getClientInfo()/setClientInfo() | Metadata session sai tenant hoặc sai request |
| Network timeout | getNetworkTimeout()/setNetworkTimeout() | Timeout I/O bị giữ từ borrower trước |
| Warnings | getWarnings()/clearWarnings() | Cảnh báo cũ gây nhiễu chẩn đoán |

Pool có thể theo dõi một số thuộc tính JDBC khi ứng dụng gọi setter qua proxy. Tuy nhiên, mức độ hỗ trợ phụ thuộc implementation và phiên bản. Không suy ra rằng mọi state đã được reset chỉ vì pool hỗ trợ auto-commit, isolation hoặc read-only.

### 2.2. Session state thay đổi qua SQL

Nhiều database cho phép thay đổi trạng thái session bằng câu lệnh SQL. Ví dụ:

- SET ROLE hoặc thay đổi session authorization.
- Thay đổi search_path, current schema hoặc default namespace.
- Thay đổi timezone, locale, date format hoặc NLS setting.
- Đặt session variable hoặc application context.
- Tạo temporary table, temporary view hoặc temporary sequence.
- Đăng ký LISTEN channel, advisory lock hoặc session-level lock.
- Thay đổi optimizer/session parameter.
- Tạo server-side prepared statement hoặc cursor sống theo session.

Pool khó có thể suy ra mọi thay đổi này nếu ứng dụng chạy SQL tùy ý. Gọi Connection.setSchema() và chạy câu SQL thay đổi schema có thể có semantics khác nhau; pool chỉ reset được phần state mà nó biết hoặc có reset hook phù hợp.

### 2.3. State leak có thể thành lỗi bảo mật

Giả sử request của tenant A chạy SET ROLE hoặc đổi schema rồi trả connection. Request của tenant B nhận lại cùng session và chạy query không qualify schema. Nếu role/schema cũ còn hiệu lực, request B có thể đọc sai dữ liệu hoặc hoạt động với quyền không mong muốn.

Không dựa vào việc mỗi request đều nhớ tự đặt lại mọi thuộc tính. Cần một baseline tập trung, reset có kiểm chứng và test luân phiên giữa các tenant/role.

## 3. Xác định baseline trước khi reset

Reset không có nghĩa là đưa connection về default của database hoặc driver. Nó phải đưa về **baseline mà pool/service mong đợi**.

Ví dụ baseline của một service có thể là:

- auto-commit bật.
- read-only tắt.
- isolation level READ_COMMITTED.
- schema ứng dụng được chỉ định.
- catalog mặc định.
- holdability CLOSE_CURSORS_AT_COMMIT.
- network timeout theo cấu hình service.
- client info chỉ chứa metadata cố định của service.
- role/session variables ở trạng thái service account mặc định.

Baseline cần nhất quán với cách pool khởi tạo physical connection. Nếu pool cấu hình isolation level khác JDBC default, reset về JDBC default sẽ tạo behavior sai.

### 3.1. Lưu baseline ở pool configuration

Định nghĩa baseline trong một cấu hình bất biến, được dùng cho cả:

1. Khởi tạo physical connection mới.
2. Reset connection sau mỗi lease.
3. Kiểm tra connection trước khi cấp lại.

Không đọc state từ một connection bẩn rồi coi giá trị hiện tại là baseline. Không dùng state của borrower trước để khôi phục cho borrower sau.

### 3.2. Khác biệt giữa initialization và reset

Initialization chạy khi pool tạo physical connection mới. Reset chạy mỗi khi một lease kết thúc và trước khi connection được cấp lại.

Một hook có tên connectionInitSql trong một số pool thường chỉ chạy khi tạo physical connection. Nó không nhất thiết chạy sau mỗi lần close() trả lease. Không dùng initialization hook thay cho reset hook nếu tài liệu pool không cam kết semantics đó.

## 4. Thứ tự reset an toàn

Reset cần tuân theo thứ tự để tránh commit nhầm, đổi thuộc tính trong transaction đang mở hoặc đưa connection bẩn lại vào pool.

### 4.1. Đóng resource phụ thuộc trước

Đóng ResultSet, Statement, CallableStatement và resource ứng dụng mở từ connection. Try-with-resources giúp đóng theo thứ tự ngược:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "SELECT id, name FROM customer WHERE id = ?")) {
    statement.setLong(1, customerId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return mapCustomer(resultSet);
        }
    }
}
~~~

Đóng Statement thường đóng ResultSet hiện tại theo JDBC contract, nhưng quản lý scope tường minh giúp ownership dễ hiểu và tránh giữ cursor ngoài ý muốn.

### 4.2. Rollback trước khi đổi auto-commit

Nếu auto-commit đang tắt, transaction có thể còn hoạt động. Trước khi reset:

1. Rollback transaction còn mở.
2. Xử lý savepoint/cursor/resource liên quan nếu cần.
3. Chỉ sau đó mới đổi auto-commit về baseline.

Theo JDBC, đổi auto-commit từ false sang true có thể commit transaction hiện tại. Vì vậy, không dùng setAutoCommit(true) như cách rollback. Gọi rollback() tường minh trước để không vô tình commit dữ liệu của borrower trước.

### 4.3. Reset session-level state

Chạy reset command hoặc reset hook theo database/pool để xóa role, variable, namespace, temporary object, lock và state tùy biến mà ứng dụng đã thay đổi.

Thứ tự cụ thể phụ thuộc database. Một số lệnh reset chỉ được chạy ngoài transaction; một số lệnh làm mất prepared statement/cursor hoặc ảnh hưởng cache của driver. Cần dùng đúng cơ chế do database và pool hỗ trợ.

### 4.4. Khôi phục JDBC properties

Sau rollback và reset SQL, khôi phục catalog/schema, isolation, read-only, holdability, type map, client info, network timeout, warnings và auto-commit theo baseline.

Đặt auto-commit về baseline sau khi transaction đã được rollback và các thuộc tính khác đã được khôi phục. Với baseline đặc biệt như auto-commit=false, phải có contract transaction rõ ràng cho borrower tiếp theo.

### 4.5. Validation và quyết định trả lại pool

Nếu reset hoàn tất và connection còn hoạt động, pool có thể đưa nó về idle. Nếu reset, rollback hoặc validation thất bại, không trả connection đó cho borrower khác. Đánh dấu broken/evict và đóng physical connection theo API của pool.

## 5. Ví dụ transaction scope ở tầng ứng dụng

Đường an toàn nhất là giới hạn transaction trong một method/service operation và luôn kết thúc transaction trước khi connection được trả về.

~~~java
public Order loadOrder(DataSource dataSource, long orderId)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setReadOnly(true);
        connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
        connection.setAutoCommit(false);

        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT id, status FROM orders WHERE id = ?")) {
            statement.setLong(1, orderId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    connection.rollback();
                    return null;
                }

                Order order = mapOrder(resultSet);
                connection.commit();
                return order;
            }
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Ví dụ minh họa transaction boundary và resource scope. Nếu commit hoặc rollback thất bại, pool cần nhận biết connection có thể không còn an toàn để tái sử dụng; ứng dụng không nên nuốt lỗi rồi coi connection chắc chắn sạch. Pool reset là lớp bảo vệ bổ sung, không thay thế transaction handling đúng ở tầng ứng dụng.

Trong ví dụ thực tế, cần thống nhất thứ tự thay đổi thuộc tính theo database/driver; setReadOnly và setTransactionIsolation thường nên thực hiện trước khi bắt đầu transaction. Không thay đổi state sau khi đã mở transaction nếu driver/database không hỗ trợ.

## 6. Reset JDBC properties

Một reset adapter có thể so sánh state hiện tại với baseline và chỉ gọi setter khi cần. Pseudocode sau minh họa ý tưởng; production adapter phải xử lý SQLException riêng cho từng thuộc tính và dùng API pool để evict khi có lỗi.

~~~java
void resetJdbcState(Connection connection, Baseline baseline)
        throws SQLException {

    if (!connection.getAutoCommit()) {
        connection.rollback();
    }

    if (!Objects.equals(connection.getCatalog(), baseline.catalog())) {
        connection.setCatalog(baseline.catalog());
    }

    if (!Objects.equals(connection.getSchema(), baseline.schema())) {
        connection.setSchema(baseline.schema());
    }

    if (connection.getTransactionIsolation()
            != baseline.isolation()) {
        connection.setTransactionIsolation(baseline.isolation());
    }

    if (connection.isReadOnly() != baseline.readOnly()) {
        connection.setReadOnly(baseline.readOnly());
    }

    if (connection.getHoldability() != baseline.holdability()) {
        connection.setHoldability(baseline.holdability());
    }

    if (!connection.getTypeMap().equals(baseline.typeMap())) {
        connection.setTypeMap(new HashMap<>(baseline.typeMap()));
    }

    if (!connection.getClientInfo().equals(baseline.clientInfo())) {
        connection.setClientInfo(baseline.clientInfo());
    }

    if (connection.getNetworkTimeout()
            != baseline.networkTimeoutMillis()) {
        connection.setNetworkTimeout(
                baseline.networkTimeoutExecutor(),
                baseline.networkTimeoutMillis());
    }

    connection.clearWarnings();

    if (!connection.getAutoCommit() && baseline.autoCommit()) {
        // rollback đã được gọi ở đầu method.
        connection.setAutoCommit(true);
    } else if (connection.getAutoCommit() != baseline.autoCommit()) {
        connection.setAutoCommit(baseline.autoCommit());
    }
}
~~~

Đoạn code là pseudocode cho reset adapter; Baseline cần cung cấp các giá trị bất biến và networkTimeoutExecutor là executor còn hoạt động trong suốt thời gian reset. Nếu driver không hỗ trợ một thuộc tính mà ứng dụng đã cho phép thay đổi, không thể bỏ qua lỗi rồi tái sử dụng connection. Việc gọi getter cũng có thể thất bại nếu connection đã hỏng.

Nếu setCatalog(null) hoặc setSchema(null) không được driver hỗ trợ, adapter phải dùng baseline/database-specific operation phù hợp. Không bắt lỗi rồi bỏ qua; trạng thái chưa xác định phải dẫn tới eviction.

### 6.1. Không dựa vào setAutoCommit(true) để dọn transaction

Nếu auto-commit false và transaction có thay đổi dữ liệu, setAutoCommit(true) có thể commit. Reset adapter phải rollback trước. Nếu rollback không thành công, không tiếp tục khôi phục state rồi đưa connection lại vào pool.

### 6.2. Read-only không phải authorization

setReadOnly(true) là hint cho driver/database về workload và có thể có semantics khác nhau. Nó không thay thế role/permission của database và không nên được dùng làm ranh giới bảo mật giữa tenant.

## 7. Reset session state do SQL thay đổi

JDBC getter/setter không thể đại diện cho mọi session state. Nếu ứng dụng chạy SQL thay đổi session, phải có một chiến lược cụ thể.

### 7.1. Ưu tiên state theo transaction

Khi database hỗ trợ, ưu tiên setting chỉ tồn tại trong transaction thay vì session:

- Dùng transaction-local configuration cho timeout, timezone hoặc search path nếu database hỗ trợ.
- Dùng transaction scope ngắn.
- Rollback/commit trước khi trả connection.
- Tránh session-level SET trong code nghiệp vụ.

Ví dụ trong PostgreSQL, SET LOCAL giới hạn setting trong transaction hiện tại và tự hết hiệu lực khi transaction kết thúc. Đây là behavior riêng của PostgreSQL; cú pháp và semantics cần được xác minh theo database khác.

~~~sql
SET LOCAL statement_timeout = '2s';
~~~

### 7.2. Session-level setting phải được reset

Nếu cần SET cấp session, lưu ý giá trị baseline và dùng reset command tương ứng với database. Đừng chạy một câu lệnh reset chung cho mọi vendor.

Ví dụ minh họa khái niệm:

~~~sql
-- SQL minh họa theo dialect; không phải cú pháp portable.
SET ROLE application_role;
SET search_path TO app_schema;
~~~

Khi lease kết thúc, pool phải khôi phục role và namespace về baseline. Nếu reset script không thể chạy an toàn, physical connection phải bị loại bỏ.

### 7.3. Temporary table và session object

Temporary table có thể tồn tại qua nhiều transaction tùy database và cách tạo. Một request tạo temp table rồi trả connection có thể khiến request sau gặp tên table đã tồn tại hoặc đọc dữ liệu cũ.

Các object/session state khác như prepared statement, cursor, advisory lock và LISTEN registration cũng cần cleanup theo database contract.

Không chỉ xóa temp table theo tên do user cung cấp. Dùng schema riêng, tên nội bộ và reset operation có semantics được database hỗ trợ.

### 7.4. Tránh reset quá rộng mà không hiểu tác dụng phụ

Một số database có lệnh reset session toàn diện, nhưng chúng có thể:

- Không chạy được trong transaction.
- Hủy server-side prepared statements hoặc cursor.
- Xóa temporary object và session registration.
- Làm lệch cache của driver/pool.
- Thay đổi session role hoặc security context.

Chỉ sử dụng khi pool/database driver hỗ trợ rõ ràng. Reset command cần được test cùng prepared statement cache, transaction manager và cấu hình connection initialization.

## 8. Pool reset và connection validation

### 8.1. Pool chỉ reset được state mà nó biết

Pool thường theo dõi các thay đổi qua proxy JDBC như auto-commit, read-only, isolation, catalog và schema. Nhưng nếu ứng dụng gửi SQL tùy biến như SET ROLE hoặc tạo temp object, pool có thể không biết state đó đã đổi.

Các cách xử lý:

- Không cho code nghiệp vụ thay đổi session state trực tiếp.
- Dùng wrapper/repository tập trung cho session setting.
- Dùng reset hook hoặc connection customizer theo pool.
- Gọi vendor reset API trước khi trả lease.
- Evict connection nếu state không thể khôi phục chắc chắn.

### 8.2. Validation khác reset

Validation kiểm tra connection có còn giao tiếp được với database hay không. Nó không chứng minh session sạch.

Connection.isValid(timeout) hoặc validation query có thể phát hiện connection chết/không phản hồi. Một connection có thể isValid() thành công nhưng vẫn giữ role, schema, isolation hoặc session variable của borrower trước.

### 8.3. Init hook khác return/reset hook

Hook chạy khi physical connection được tạo chỉ chuẩn bị baseline ban đầu. Nó không thay thế reset sau mỗi lease.

Khi chọn pool, kiểm tra rõ:

- Hook nào chạy khi tạo physical connection?
- Hook nào chạy khi mượn connection?
- Hook nào chạy khi trả connection?
- Reset failure có evict physical connection không?
- SQL reset chạy trong transaction hay sau rollback?
- Pool có theo dõi state qua proxy JDBC hay không?

## 9. Khi reset thất bại: evict thay vì tái sử dụng

Reset là thao tác bảo đảm isolation giữa hai borrower. Nếu rollback, reset SQL, setter hoặc validation thất bại, không được giả định state còn sạch.

Các tình huống cần loại connection:

- rollback ném SQLException.
- connection đã bị abort hoặc network session hỏng.
- reset role/schema/session variables thất bại.
- driver không thể đọc hoặc khôi phục state cần thiết.
- close statement/result set hoặc cleanup cursor thất bại theo policy.
- connection validation thất bại.
- database báo session protocol error hoặc transaction state không xác định.

Pooled DataSource chuẩn không có API eviction portable trên javax.sql.DataSource. Dùng API của pool cụ thể hoặc adapter quản lý physical connection. Connection.abort(executor) là API JDBC nhưng hành vi với pooled proxy phụ thuộc pool; không gọi tùy tiện nếu chưa xác minh contract.

Pseudocode:

~~~java
try {
    rollbackIfNeeded(connection);
    resetVendorSessionState(connection);
    resetJdbcState(connection, baseline);
    validateForReuse(connection);
    returnToPool(connection);
} catch (SQLException resetFailure) {
    evictPhysicalConnection(connection, resetFailure);
}
~~~

Các hàm returnToPool và evictPhysicalConnection trong đoạn trên đại diện cho adapter của pool, không phải method của JDBC Connection/DataSource chuẩn.

## 10. Quản lý tenant và session context

Một số ứng dụng đặt tenant ID, user role, locale hoặc schema vào session để database tự áp dụng policy. Cách này có thể giảm việc truyền tham số lặp lại, nhưng làm reset trở thành ranh giới bảo mật.

### 10.1. Không tin state từ borrower trước

Mỗi lần checkout cần xác lập context của borrower hiện tại theo transaction scope. Không chỉ đặt tenant ID khi có thay đổi; nếu request không có tenant context hoặc setup thất bại, từ chối xử lý và trả/evict connection.

### 10.2. Ưu tiên transaction-local context

Nếu database hỗ trợ, đặt tenant context trong transaction và kết thúc transaction trước khi trả connection. Tránh giữ session variable qua nhiều request.

### 10.3. Kiểm tra luân phiên tenant

Test cần mô phỏng cùng một physical connection được tái sử dụng:

1. Tenant A checkout, đặt role/schema/context A.
2. Tenant A hoàn tất transaction và trả connection.
3. Tenant B checkout đúng physical connection đó.
4. Xác minh role/schema/context là baseline rồi mới đặt context B.
5. Xác minh B không thể nhìn thấy state hoặc dữ liệu riêng của A.

Chỉ test hai connection riêng biệt không phát hiện được state leak do reuse.

## 11. Thread ownership và thời gian giữ connection

JDBC Connection thường không được thiết kế để nhiều thread đồng thời sử dụng như một session dùng chung. Một logical lease nên có một owner hoặc một transaction coordinator kiểm soát truy cập.

Không:

- Lưu Connection vào singleton hoặc static field để nhiều request dùng chung.
- Chuyển Connection sang background task rồi trả lease trước khi task hoàn tất.
- Giữ Connection trong lúc gọi HTTP, chờ queue hoặc xử lý file lâu.
- Trả connection về pool khi ResultSet/Statement vẫn được consumer sử dụng.
- Giữ transaction mở qua thời gian user think hoặc thao tác bên ngoài database.

Nếu cần async processing, đọc dữ liệu cần thiết trong transaction, map sang DTO/value object, đóng JDBC resources rồi mới gửi dữ liệu sang worker.

## 12. Connection leak và pool exhaustion

Session reset không thể chạy nếu borrower không bao giờ trả connection. Do đó, reset phải đi cùng quản lý lease duration và pool capacity.

### 12.1. Dấu hiệu connection leak

- Active connection tăng và idle connection giảm về 0.
- Thread chờ acquire tăng.
- Connection usage duration vượt dự kiến.
- Pool leak detector báo connection mượn lâu.
- Số database session cao hơn workload thực tế.
- Request giữ transaction trong khi chờ network hoặc CPU-heavy work.

### 12.2. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Active connections | Số logical lease đang được mượn |
| Idle connections | Physical connection sẵn sàng cấp |
| Pending acquire | Số thread/request đang chờ pool |
| Acquire latency | Thời gian chờ connection |
| Usage duration | Thời gian từ checkout tới close |
| Max pool size | Giới hạn physical connection |
| Connection creation rate | Tần suất mở physical connection mới |
| Validation failures | Connection không còn hoạt động |
| Reset failures | Session không thể khôi phục |
| Evicted connections | Connection bị loại khỏi pool |
| Transaction rollback count | Transaction bị rollback khi cleanup |
| Database session count | Session nhìn từ phía database |

### 12.3. Pool size không thể vượt capacity database

Tổng connection của tất cả replica, worker và job phải nằm trong giới hạn database. Ví dụ, 8 replica với pool max 20 có thể tạo tối đa 160 connection từ service này, chưa tính migration, admin và các service khác.

Tăng pool size không sửa được connection leak hoặc transaction giữ quá lâu. Nó có thể làm database quá tải và tăng contention.

## 13. Ví dụ về session state leak

Một anti-pattern là thay đổi session state nhưng không có reset:

~~~java
try (Connection connection = dataSource.getConnection()) {
    try (Statement statement = connection.createStatement()) {
        statement.execute("SET ROLE tenant_a_role");
        statement.execute("SET search_path TO tenant_a");
        runTenantQuery(connection);
    }
}
~~~

Đóng logical handle không bảo đảm mọi session setting tùy biến đã được reset bởi pool. Request tiếp theo có thể nhận role hoặc schema cũ nếu pool không theo dõi các SQL command này.

Thiết kế tốt hơn là dùng transaction-local state nếu database hỗ trợ:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "SELECT set_config('app.tenant_id', ?, true)")) {
            statement.setString(1, tenantId);
            statement.execute();
        }

        runTenantQuery(connection);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ này dùng PostgreSQL set_config với tham số thứ ba true để giới hạn setting trong transaction hiện tại. Nó không phải SQL portable; xác minh semantics theo database đang dùng. Không ghép tenant ID vào SQL bằng string concatenation.

## 14. Kiểm thử reset và isolation

Reset logic cần được kiểm tra trên cùng physical connection qua nhiều lease, bao gồm cả đường lỗi.

Các tình huống nên có:

- Thay đổi auto-commit rồi ném exception.
- Mở transaction và không commit.
- Thay đổi isolation/read-only/schema/catalog.
- Chạy session-level SET hoặc thay đổi role.
- Tạo temporary table hoặc session object.
- Đóng Statement nhưng quên ResultSet hoặc ngược lại.
- Rollback thất bại do network disconnect.
- Reset SQL thất bại hoặc database session bị kill.
- Validation thất bại khi checkout/return.
- Hai tenant luân phiên mượn cùng connection.
- Shutdown service khi còn lease active.

Xác nhận pool không đưa connection bẩn trở lại idle. Nếu reset thất bại, xác nhận physical connection bị evict và pool tạo connection thay thế khi capacity cho phép.

## 15. Các lỗi thường gặp

- **Nghĩ close() luôn đóng socket:** pooled handle thường chỉ trả lease.
- **Nghĩ pool reset mọi session state:** SQL tùy biến có thể không được theo dõi.
- **Đổi auto-commit sang true để rollback:** có thể commit transaction hiện tại.
- **Reset trước rollback:** setter hoặc reset SQL có thể thất bại khi transaction còn mở.
- **Reset về JDBC default thay vì baseline pool:** connection có thể sai cấu hình service.
- **Chỉ chạy init SQL khi tạo connection:** không reset state sau mỗi borrower.
- **Dùng isValid() để chứng minh session sạch:** validation chỉ kiểm tra khả năng giao tiếp.
- **Bỏ qua SET ROLE/search_path/session variable:** state có thể rò rỉ giữa tenant.
- **Nuốt reset exception:** connection bẩn có thể được cấp lại.
- **Tự gọi physical close qua proxy:** có thể phá lifecycle pool.
- **Dùng DataSource trong try-with-resources:** DataSource chuẩn không nhất thiết AutoCloseable và thường sống theo service.
- **Chia sẻ Connection giữa nhiều thread:** transaction và session state có thể bị trộn.
- **Giữ connection khi gọi HTTP hoặc chờ queue:** pool bị cạn dù database không bận.
- **Tăng pool size để chữa leak:** database chịu thêm connection và contention.
- **Gỡ connection khỏi registry trước khi reset xong:** metrics không phản ánh lease còn cleanup.

## 16. Quy trình trả connection về pool

**1. Ngừng công việc.** Không tạo thêm Statement/ResultSet hoặc query mới trên lease sắp kết thúc.

**2. Đóng resource con.** Đóng ResultSet, Statement, cursor và resource phụ thuộc.

**3. Kết thúc transaction.** Commit khi nghiệp vụ thành công; rollback khi lỗi hoặc transaction còn mở.

**4. Reset session state.** Khôi phục role, schema, variables, temp object và state vendor-specific.

**5. Reset JDBC properties.** Đưa auto-commit, read-only, isolation, catalog/schema, holdability, type map, client info, network timeout và warnings về baseline.

**6. Validate.** Kiểm tra connection còn dùng được nếu pool policy yêu cầu.

**7. Return hoặc evict.** Chỉ trả connection về idle khi reset thành công; nếu không chắc chắn, loại physical connection.

**8. Theo dõi.** Ghi nhận usage duration, reset failure, eviction, active/idle count và acquire latency.

## 17. Checklist vận hành

- [ ] Logical connection có owner và scope ngắn.
- [ ] Connection được đóng trong try-with-resources.
- [ ] ResultSet và Statement được đóng trong scope của chúng.
- [ ] Transaction được commit/rollback trước khi trả lease.
- [ ] Không dùng setAutoCommit(true) như cách rollback.
- [ ] Baseline lấy từ pool/service configuration, không suy ra từ state hiện tại.
- [ ] JDBC properties được reset về baseline.
- [ ] Session-level SQL state có reset hook/vendor reset phù hợp.
- [ ] Ưu tiên transaction-local setting khi database hỗ trợ.
- [ ] Connection reset/rollback thất bại sẽ bị evict.
- [ ] Validation không bị nhầm với session reset.
- [ ] Init hook và return/reset hook có semantics được xác minh.
- [ ] Connection không được chia sẻ đồng thời giữa nhiều thread.
- [ ] Không giữ connection qua network, queue hoặc xử lý lâu.
- [ ] Tenant isolation được test bằng cách tái sử dụng cùng physical connection.
- [ ] Pool size tính tổng replica và capacity database.
- [ ] Theo dõi active/idle, pending acquire, usage duration, reset failure và eviction.
- [ ] Shutdown drain lease active và đóng pool theo service lifecycle.

Connection pool tái sử dụng physical session, vì vậy trả logical handle không tự bảo đảm session đã sạch. Kết thúc transaction bằng commit/rollback, reset cả JDBC properties lẫn state do SQL thay đổi, và chỉ tái sử dụng khi cleanup thành công. Khi không thể xác nhận trạng thái baseline, evict physical connection là cách bảo vệ borrower tiếp theo và tenant isolation.
