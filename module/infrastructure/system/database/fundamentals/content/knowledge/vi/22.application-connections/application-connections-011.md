# Quản lý ranh giới giao dịch và tránh giữ kết nối trong thao tác kéo dài

Một API đặt hàng cần kiểm tra tồn kho, tạo đơn, gọi cổng thanh toán và gửi email xác nhận. Nếu ứng dụng mở transaction ngay từ đầu rồi giữ connection trong suốt quá trình gọi cổng thanh toán, thời gian chờ mạng có thể kéo dài hàng giây. Trong lúc đó, connection vẫn bị chiếm, transaction vẫn mở và các giao dịch khác có thể phải chờ khóa.

Vấn đề nằm ở **ranh giới giao dịch (transaction boundary)** và **vòng đời kết nối (connection lifecycle)**. Hai khái niệm có liên quan nhưng không giống nhau: connection là kênh làm việc với DBMS; transaction là một đơn vị thay đổi dữ liệu cần được commit hoặc rollback. Ứng dụng cần mở connection khi thực sự cần truy cập database, mở transaction cho phần công việc cần tính nguyên tử, rồi kết thúc transaction và trả connection về pool càng sớm càng tốt.

Bài học thuộc chương **Kết nối ứng dụng** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối SQL, giao dịch, truy cập đồng thời, khóa, tính toàn vẹn và vận hành DBMS. Sau bài này, người học có thể:

1. Phân biệt vòng đời connection, connection pool và transaction.
2. Xác định ranh giới transaction phù hợp với một nghiệp vụ.
3. Nhận diện tác hại của việc giữ connection/transaction trong thao tác mạng, xử lý tệp, chờ người dùng hoặc tính toán kéo dài.
4. Thiết kế luồng xử lý ngắn, nguyên tử, có kiểm tra đồng thời và phục hồi lỗi.
5. Dùng outbox, idempotency hoặc saga khi nghiệp vụ cần phối hợp database với hệ thống bên ngoài.
6. Theo dõi pool, thời gian transaction, lock wait và các dấu hiệu cạn connection.

Các ví dụ SQL dùng cú pháp gần với PostgreSQL và có ghi chú khi khác biệt giữa DBMS. Ví dụ Java/JDBC minh họa nguyên tắc quản lý connection; API cụ thể của framework có thể khác.

## 1. Connection và transaction là hai vòng đời khác nhau

**Database connection** là phiên giao tiếp giữa ứng dụng và DBMS. Qua connection, ứng dụng gửi SQL, nhận kết quả và có thể duy trì một số trạng thái phiên như transaction hiện tại, biến phiên, cấu hình session hoặc prepared statement.

**Transaction** là một đơn vị công việc logic gồm một hay nhiều thao tác database. Ứng dụng kết thúc nó bằng `COMMIT` để xác nhận thay đổi hoặc `ROLLBACK` để hủy các thay đổi chưa commit.

| Khái niệm | Trả lời câu hỏi | Vòng đời thường gặp |
| --- | --- | --- |
| Connection | Ứng dụng đang dùng kênh nào để giao tiếp với DBMS? | Mở vật lý hoặc mượn từ pool → thực hiện thao tác → đóng/trả về pool. |
| Transaction | Nhóm thay đổi nào phải cùng thành công hoặc cùng thất bại? | Bắt đầu → đọc/ghi → commit hoặc rollback. |
| Connection pool | Làm sao tái sử dụng connection mà không tạo kết nối vật lý cho mỗi truy vấn? | Khởi tạo pool → mượn connection → dùng → trả connection. |
| Statement/result set | SQL nào đang thực thi và kết quả nào đang được đọc? | Tạo → chạy/đọc → đóng tài nguyên. |

Một connection có thể phục vụ nhiều transaction nối tiếp nhau. Với một transaction thông thường, ứng dụng dùng một connection xuyên suốt để mọi câu lệnh thuộc cùng transaction nhìn thấy cùng trạng thái và cùng chịu commit/rollback. Một connection không nên được chia sẻ đồng thời giữa nhiều luồng thực thi độc lập.

### 1.1. Một connection không đồng nghĩa một transaction

Khi pool cấp connection, connection có thể chưa nằm trong transaction tường minh. Tùy driver và cấu hình autocommit, mỗi câu lệnh có thể được commit tự động hoặc ứng dụng có thể bắt đầu transaction tường minh.

Ví dụ PostgreSQL:

```sql
-- Mỗi câu lệnh đơn lẻ ngoài BEGIN thường chạy trong transaction riêng.
SELECT current_date;

BEGIN;
UPDATE inventory
SET available = available - 1
WHERE product_id = 10;
COMMIT;
```

Trong ví dụ, connection có thể tiếp tục được dùng sau `COMMIT`; transaction đã kết thúc nhưng connection vẫn mở. Khi ứng dụng gọi `close()` trên một connection lấy từ pool, thao tác đó thường trả connection về pool thay vì đóng socket vật lý ngay lập tức.

### 1.2. Connection pool hoạt động ra sao?

Pool duy trì một tập connection vật lý đã được mở và xác thực trước. Khi ứng dụng cần truy cập database, nó mượn một connection trong một khoảng thời gian gọi là **lease**. Sau khi hoàn tất, ứng dụng trả connection về pool.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as Connection Pool
    participant D as DBMS
    A->>P: acquire connection
    P-->>A: leased connection
    A->>D: SQL / transaction
    D-->>A: result
    A->>P: release connection
    Note over P,D: Connection vật lý có thể được tái sử dụng
```

Pool giúp giảm chi phí tạo connection liên tục và giới hạn số phiên đồng thời tới DBMS. Nhưng pool không làm connection trở nên vô hạn. Nếu mỗi request giữ connection lâu, số connection đang mượn tăng và request mới phải chờ.

### 1.3. Trả connection về pool không phải lúc nào cũng an toàn nếu transaction còn mở

Khi connection được trả về, driver/pool thường cố gắng khôi phục một số trạng thái như autocommit, isolation level hoặc schema theo cấu hình. Tuy nhiên, ứng dụng phải kết thúc transaction rõ ràng trước khi trả connection. Không dựa vào việc pool tự sửa mọi lỗi sử dụng.

Nếu transaction bị bỏ mở, connection có thể quay lại pool trong trạng thái không mong muốn, giữ khóa hoặc snapshot cũ, hoặc khiến lần mượn sau gặp lỗi. Hãy luôn commit/rollback và đóng statement/result set trước khi release connection.

## 2. Ranh giới transaction nên bao quanh đơn vị nghiệp vụ nguyên tử

Một transaction nên bao quanh **phần công việc database cần được bảo đảm cùng thành công hoặc cùng thất bại**. Phạm vi đó thường tương ứng với một use case nghiệp vụ nhỏ, ví dụ:

- Trừ tồn kho và tạo dòng đơn hàng.
- Ghi giao dịch thanh toán nội bộ và cập nhật số dư.
- Chuyển tiền giữa hai tài khoản.
- Tạo bản ghi cha và các bản ghi con bắt buộc phải tồn tại cùng nhau.

Transaction không nhất thiết bao quanh toàn bộ HTTP request, toàn bộ workflow hay toàn bộ thời gian người dùng tương tác.

### 2.1. Ví dụ chuyển tiền

Khi chuyển 500.000 đồng từ tài khoản A sang B, hai cập nhật phải nguyên tử:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND balance >= 500000;

-- Ứng dụng kiểm tra số hàng được cập nhật.
-- Nếu không đúng 1, ROLLBACK và báo không đủ số dư.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B';

INSERT INTO transfers (
    from_account, to_account, amount, created_at
)
VALUES ('A', 'B', 500000, CURRENT_TIMESTAMP);

COMMIT;
```

Trong ứng dụng thực tế, phải kiểm tra cả hai tài khoản tồn tại, kiểm tra số hàng bị cập nhật ở mỗi bước, xử lý trường hợp A và B trùng nhau, xác định isolation/locking phù hợp và bảo đảm mọi nhánh lỗi đều rollback. Ví dụ minh họa tập trung vào ranh giới transaction, chưa phải một triển khai ngân hàng hoàn chỉnh.

Nếu nhiều giao dịch có thể chuyển tiền theo hai chiều ngược nhau, hãy lấy khóa hai tài khoản theo cùng một thứ tự ổn định để giảm nguy cơ deadlock. Ví dụ PostgreSQL, trong cùng transaction và trước các lệnh UPDATE:

```sql
SELECT account_id
FROM accounts
WHERE account_id IN ('A', 'B')
ORDER BY account_id
FOR UPDATE;
```

Thứ tự khóa nhất quán giúp giảm chu trình chờ, nhưng không loại bỏ mọi deadlock; ứng dụng vẫn cần xử lý lỗi deadlock theo chính sách retry.

Nếu cập nhật tài khoản A thành công nhưng cập nhật B thất bại, `ROLLBACK` sẽ hủy thay đổi A và dòng transfer trong cùng transaction. Đây là lý do các thao tác database phụ thuộc chặt chẽ nên được đặt trong cùng transaction.

### 2.2. Không mở transaction quá sớm

Giả sử endpoint thực hiện các bước:

1. Nhận request.
2. Mở connection và transaction.
3. Đọc sản phẩm và tồn kho.
4. Gọi dịch vụ vận chuyển để tính phí.
5. Chờ cổng thanh toán phản hồi.
6. Gửi email.
7. Ghi đơn hàng và commit.

Nếu bước 4–6 chậm hoặc timeout, transaction và connection vẫn bị giữ. Các khóa có thể tồn tại lâu, snapshot cũ kéo dài và pool mất một slot.

Hãy thực hiện công việc không cần transaction trước hoặc sau transaction, tùy yêu cầu nhất quán. Chỉ giữ transaction trong đoạn đọc/ghi database thực sự cần nguyên tử.

### 2.3. Không chia một nghiệp vụ nguyên tử thành nhiều transaction tùy tiện

Ngược lại, nếu hai thao tác phải cùng thành công mà ứng dụng commit sau từng thao tác, hệ thống có thể để lại trạng thái dở dang:

- Tạo đơn thành công nhưng không giữ tồn kho.
- Trừ tiền thành công nhưng không ghi nhận giao dịch.
- Tạo bản ghi cha nhưng thiếu bản ghi con bắt buộc.

Ranh giới cần đủ ngắn nhưng vẫn phải bao trọn những thay đổi database có quan hệ nguyên tử. Với workflow nhiều hệ thống, dùng mô hình phối hợp như outbox/saga thay vì cố giữ một transaction database mở xuyên suốt.

## 3. Vì sao giữ connection trong thao tác kéo dài gây hại?

Một connection bị giữ lâu làm giảm số connection sẵn có cho request khác. Nếu transaction cũng còn mở, vấn đề nghiêm trọng hơn vì nó có thể giữ khóa, snapshot và tài nguyên phục hồi.

### 3.1. Pool starvation — cạn connection trong pool

Giả sử pool có 20 connection. Nếu 20 request cùng mượn connection rồi chờ một API bên ngoài trong 5 giây, request thứ 21 không có connection để chạy SQL dù DBMS có thể đang rảnh.

```mermaid
flowchart TD
    A["Pool có 20 connection"] --> B["20 request mượn connection"]
    B --> C["Mỗi request chờ API bên ngoài"]
    C --> D["Không còn connection rảnh"]
    D --> E["Request mới xếp hàng chờ pool"]
    E --> F["Pool acquisition timeout / tăng latency"]
```

Đây là **pool starvation**. Tăng kích thước pool có thể chỉ đẩy áp lực sang DBMS, làm tăng số phiên đồng thời, bộ nhớ, contention và chuyển ngưỡng tắc nghẽn sang nơi khác.

### 3.2. Lock contention và deadlock

Transaction dài có thể giữ row lock, page lock hoặc các khóa khác lâu hơn cần thiết. Giao dịch khác muốn sửa cùng dữ liệu phải chờ. Khi nhiều transaction giữ các tài nguyên theo thứ tự khác nhau, có thể hình thành chu trình chờ và deadlock.

Transaction ngắn làm giảm thời gian giữ khóa và cửa sổ cạnh tranh. Tuy vậy, không phải mọi transaction dài đều sai: một số tác vụ bảo trì hoặc batch cần thời gian dài, nhưng phải được thiết kế, phân vùng và chạy có kiểm soát.

### 3.3. Snapshot cũ và chi phí MVCC

Trong DBMS dùng MVCC, transaction có thể giữ snapshot để đọc một phiên bản dữ liệu nhất quán. Transaction kéo dài hoặc ở trạng thái idle trong transaction có thể ngăn DBMS dọn một số phiên bản cũ không còn cần thiết.

Trong PostgreSQL, session `idle in transaction` có thể giữ snapshot cũ, làm vacuum khó thu hồi dead tuples và khiến bảng/index phình to nếu kéo dài. Ở InnoDB, read view lâu có thể giữ lại undo history cần thiết cho consistent read. Chi tiết khác nhau giữa engine, nhưng nguyên tắc chung là transaction dài có thể làm tăng chi phí lưu giữ phiên bản cũ.

### 3.4. Timeout, retry và trải nghiệm người dùng

Connection bị giữ lâu làm tăng:

- Thời gian chờ lấy connection từ pool.
- Xác suất timeout ở pool, driver, proxy hoặc DBMS.
- Khả năng request bị hủy khi transaction vẫn chưa được dọn đúng cách.
- Khó khăn khi retry vì không rõ thao tác trước đã commit hay chưa.
- Số connection cần thiết để phục vụ cùng throughput.

Không nên chữa một transaction dài bằng cách chỉ tăng timeout. Hãy tìm đoạn chờ không cần nằm trong transaction và thu hẹp ranh giới.

## 4. Những thao tác không nên nằm bên trong transaction database

Thông thường, tránh giữ transaction mở trong lúc:

| Thao tác kéo dài | Vì sao không nên nằm trong transaction | Cách tổ chức thường phù hợp |
| --- | --- | --- |
| Gọi HTTP/API bên ngoài | Độ trễ mạng, timeout và retry không kiểm soát được bằng DB transaction. | Gọi ngoài transaction; dùng outbox/saga nếu cần phối hợp. |
| Gửi email/SMS/push | Nhà cung cấp có thể chậm hoặc không phản hồi; gửi có thể thành công dù client timeout. | Ghi event/outbox trong transaction, gửi bởi worker. |
| Người dùng nhập/chỉnh sửa | Thời gian suy nghĩ có thể là vài phút. | Lưu draft hoặc snapshot; mở transaction ngắn khi xác nhận. |
| Upload/download tệp | Băng thông và kích thước tệp không ổn định. | Upload vào object storage riêng; transaction chỉ lưu metadata sau khi hoàn tất. |
| Xử lý ảnh/video/PDF | CPU hoặc I/O file kéo dài. | Xử lý ngoài transaction; ghi trạng thái/job/result bằng transaction ngắn. |
| Tính toán lớn | Chiếm connection dù không cần database trong thời gian tính. | Đọc dữ liệu cần thiết, release connection, tính toán, rồi ghi kết quả trong transaction ngắn. |
| Chờ queue hoặc sleep | Thời gian chờ không tạo giá trị database. | Nhả connection trước khi chờ; worker xử lý theo message. |
| Stream kết quả cho client chậm | Connection/cursor có thể bị giữ đến khi client đọc hết. | Đọc theo batch/keyset và đóng tài nguyên giữa các batch khi phù hợp. |

Ngoại lệ có thể tồn tại khi cần một snapshot nhất quán xuyên suốt tác vụ, nhưng khi đó phải đánh giá thời lượng, isolation, khóa, tài nguyên và phương án khác như snapshot/export chuyên dụng.

## 5. Mẫu thiết kế: đọc nhanh, xử lý bên ngoài, ghi nhanh

Một mẫu phổ biến gồm ba giai đoạn:

1. **Read phase:** mượn connection, đọc dữ liệu cần thiết, lấy version/ETag hoặc trạng thái cần kiểm tra, rồi trả connection.
2. **Work phase:** gọi API, xử lý file hoặc tính toán mà không giữ transaction database.
3. **Write phase:** mượn connection mới, mở transaction ngắn, kiểm tra dữ liệu có còn hợp lệ không, ghi thay đổi và commit.

```mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B["Read: transaction/connection ngắn"]
    B --> C["Release connection"]
    C --> D["Work: HTTP / file / CPU / user input"]
    D --> E["Acquire connection mới"]
    E --> F["Write: transaction ngắn + revalidate"]
    F --> G["COMMIT và release"]
```

### 5.1. Vì sao phải kiểm tra lại trước khi ghi?

Trong khoảng thời gian ứng dụng xử lý bên ngoài, dữ liệu có thể đã thay đổi bởi request khác. Giá trị đọc ở giai đoạn đầu không còn là sự thật hiện tại.

Ví dụ, ứng dụng đọc tồn kho là 5, sau đó chờ dịch vụ vận chuyển. Trong lúc chờ, request khác đã bán 4 sản phẩm. Khi quay lại ghi, không được mặc định tồn kho vẫn là 5.

Có thể dùng:

- Cập nhật có điều kiện (`WHERE available >= quantity`).
- Optimistic concurrency với cột `version`.
- Khóa hàng trong transaction ngắn khi thật sự cần.
- Ràng buộc `CHECK`, `UNIQUE`, FK để DBMS bảo vệ invariant.

### 5.2. Cập nhật có điều kiện

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

Ứng dụng kiểm tra số hàng bị tác động:

- `1`: cập nhật thành công, có thể tiếp tục ghi các thay đổi liên quan trong cùng transaction.
- `0`: sản phẩm không tồn tại hoặc tồn kho không đủ; rollback/đưa ra kết quả nghiệp vụ phù hợp.

Phải chạy câu lệnh này trong transaction cùng với thao tác tạo đơn nếu hai thay đổi cần nguyên tử. Dùng tham số bind (`:quantity`, `:product_id`) theo cú pháp của driver, không ghép chuỗi SQL từ input.

### 5.3. Optimistic concurrency với version

Nếu thao tác cần dựa trên phiên bản đã đọc, thêm cột version:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = :document_id
  AND version = :expected_version;
```

Nếu số hàng cập nhật bằng 0, dữ liệu đã bị thay đổi hoặc bản ghi không còn tồn tại. Ứng dụng có thể yêu cầu người dùng tải lại, hợp nhất thay đổi hoặc thử lại theo quy tắc nghiệp vụ.

Optimistic concurrency giúp tránh giữ khóa trong lúc người dùng chỉnh sửa. Không nên mở transaction khi người dùng đang đọc/chỉnh sửa biểu mẫu nhiều phút.

## 6. Quản lý connection an toàn trong mã ứng dụng

Một quy tắc thực hành quan trọng là **mượn connection gần thời điểm cần SQL và trả lại ngay sau khi hoàn tất**. Mọi đường đi thành công, lỗi, timeout hoặc cancellation đều phải đóng tài nguyên.

### 6.1. Ví dụ Java/JDBC với try-with-resources

```java
public void reserveInventory(
        DataSource dataSource,
        long productId,
        int quantity
) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            int updated;
            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    UPDATE inventory
                    SET available = available - ?
                    WHERE product_id = ?
                      AND available >= ?
                    """)) {
                statement.setInt(1, quantity);
                statement.setLong(2, productId);
                statement.setInt(3, quantity);
                updated = statement.executeUpdate();
            }

            if (updated != 1) {
                throw new IllegalStateException(
                        "Product missing or insufficient inventory");
            }

            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    INSERT INTO inventory_reservations
                        (product_id, quantity, created_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    """)) {
                statement.setLong(1, productId);
                statement.setInt(2, quantity);
                statement.executeUpdate();
            }

            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
                // In production, evict/invalidate this connection using
                // the pool-specific API so it cannot be reused.
            }
            throw failure;
        }
    }
}
```

Đây là ví dụ minh họa JDBC dùng text block (Java 15 trở lên); cần điều chỉnh kiểu exception và cách pool xử lý connection lỗi cho framework đang dùng. Nếu rollback thất bại, phải loại connection khỏi pool bằng API phù hợp để nó không được tái sử dụng. Những điểm quan trọng:

- `try-with-resources` đóng statement và connection cả khi có exception.
- `PreparedStatement` dùng tham số bind thay vì nối chuỗi SQL.
- `commit()` chỉ xảy ra sau khi mọi thay đổi bắt buộc thành công.
- Lỗi trong transaction dẫn đến `rollback()`.
- `Connection.close()` trên connection lấy từ pool thường trả lease về pool.

Trong code production, pool chịu trách nhiệm reset trạng thái connection khi trả về; nếu dùng connection không qua pool thì close sẽ đóng connection vật lý. Không giữ connection trong biến thành viên của service dùng chung giữa nhiều request.

### 6.2. Không gọi API bên ngoài bên trong đoạn transaction

Ví dụ anti-pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    Order order = loadAndLockOrder(connection, orderId);

    // Anti-pattern: giữ transaction và connection trong lúc chờ mạng.
    PaymentResult result = paymentClient.charge(order);

    updateOrderStatus(connection, orderId, result.status());
    connection.commit();
}
```

Phiên bản này giữ connection trong suốt thời gian cổng thanh toán xử lý. Nếu API chậm, pool bị chiếm; nếu API timeout sau khi đã xử lý thanh toán, trạng thái kết quả còn không rõ.

Hãy ghi trạng thái chờ và event cần xử lý trong transaction ngắn, commit, rồi để worker gọi cổng thanh toán ngoài transaction. Phần sau trình bày mẫu outbox.

### 6.3. Dùng context manager hoặc helper của framework

Các thư viện thường cung cấp cấu trúc tự động quản lý:

- Java: try-with-resources, JDBC transaction manager hoặc `@Transactional`.
- Python: context manager của driver/pool, ví dụ phạm vi `with connection` và `with transaction` theo thư viện.
- .NET: `using`/`await using`, `DbTransaction` hoặc `TransactionScope` theo phạm vi phù hợp.
- Node.js: `try/finally` hoặc API transaction/callback của driver/ORM.

Tên API khác nhau, nhưng yêu cầu không đổi: transaction phải kết thúc, statement/result set phải đóng và connection phải được trả về pool trên mọi nhánh thực thi.

### 6.4. Không truyền connection qua luồng hoặc tác vụ bất đồng bộ

Nhiều framework gắn transaction context với thread hoặc execution context. Khi chuyển sang background task, callback hoặc thread khác, transaction có thể không được truyền như người viết nghĩ.

- Không chia sẻ một JDBC connection giữa các thread cùng lúc.
- Không đưa connection đang nằm trong transaction vào queue để worker khác dùng.
- Background worker nên mượn connection riêng, mở transaction riêng và tự kết thúc.
- Nếu cần truyền trạng thái nghiệp vụ, truyền ID, version hoặc command; không truyền đối tượng connection.

## 7. Phối hợp database với API bên ngoài: transactional outbox

Database transaction chỉ bảo đảm nguyên tử trong phạm vi database/transaction manager tham gia. Nó không tự rollback một email đã gửi, một khoản thanh toán đã được cổng thanh toán xử lý hoặc một message đã được gửi sang hệ thống khác.

### 7.1. Vấn đề dual write

Giả sử ứng dụng:

1. Ghi đơn hàng vào database.
2. Gửi message sang message broker.

Nếu database commit thành công nhưng publish message thất bại, hệ thống có đơn mà không có event. Nếu publish thành công nhưng database rollback, consumer có thể nhận event cho đơn không tồn tại.

Gọi broker bên trong transaction không giải quyết triệt để vấn đề vì database và broker thường không cùng một transaction nguyên tử. Distributed transaction/2PC có thể phù hợp một số kiến trúc nhưng làm tăng độ phức tạp và không được hỗ trợ đồng nhất bởi mọi hệ thống.

### 7.2. Ghi đơn và outbox event trong cùng transaction

Mẫu **transactional outbox** ghi thay đổi nghiệp vụ và event cần phát vào cùng database transaction:

```sql
BEGIN;

INSERT INTO orders (
    order_id, customer_id, status, total_amount, created_at
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT',
    :total_amount, CURRENT_TIMESTAMP
);

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id,
    event_type, payload, created_at, published_at
)
VALUES (
    :event_id, 'ORDER', :order_id,
    'OrderPaymentRequested', :payload,
    CURRENT_TIMESTAMP, NULL
);

COMMIT;
```

Nếu transaction rollback, cả đơn hàng và outbox event đều không tồn tại. Nếu commit, worker có thể đọc outbox và phát event sau đó.

### 7.3. Worker xử lý event ngoài transaction

Một worker có thể:

1. Mượn connection và mở transaction ngắn để claim một nhóm event chưa xử lý.
2. Đánh dấu event đang được worker giữ, kèm lease/claim timeout; commit.
3. Trả connection.
4. Gửi event hoặc gọi API bên ngoài.
5. Mượn connection mới, mở transaction ngắn để đánh dấu kết quả và cập nhật trạng thái nghiệp vụ; commit.

Ví dụ claim trên PostgreSQL:

```sql
BEGIN;

WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND (claimed_until IS NULL OR claimed_until < CURRENT_TIMESTAMP)
    ORDER BY created_at
    LIMIT 50
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS e
SET claimed_until = CURRENT_TIMESTAMP + INTERVAL '1 minute',
    claimed_by = :worker_id
FROM picked
WHERE e.event_id = picked.event_id
RETURNING e.event_id, e.event_type, e.payload;

COMMIT;
```

Sau commit, worker dùng dữ liệu đã claim để gửi message mà không giữ transaction hoặc connection. Cấu trúc cột là ví dụ; cần bổ sung retry count, lease owner, lỗi cuối, index cho hàng chờ và quy tắc phục hồi lease hết hạn.

### 7.4. Gửi thành công nhưng worker chết trước khi đánh dấu published

Đây là tình huống quan trọng: nhà cung cấp đã nhận message, nhưng worker chết trước khi ghi `published_at`. Khi lease hết hạn, worker khác có thể gửi lại. Vì vậy outbox thường bảo đảm **at-least-once delivery**, không tự bảo đảm exactly-once.

Consumer cần idempotent:

- Mỗi event có ID duy nhất.
- Consumer lưu ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ.
- Event trùng được nhận diện và bỏ qua an toàn.
- API bên ngoài hỗ trợ idempotency key thì dùng cùng một key cho các lần retry của cùng thao tác.

Với thanh toán, nếu request timeout nhưng cổng thanh toán có thể đã trừ tiền, không tạo một khoản thanh toán mới bằng key khác. Hãy tra cứu/retry theo idempotency key hoặc đối soát trạng thái với nhà cung cấp.

### 7.5. Saga cho workflow nhiều bước

Khi một nghiệp vụ gồm nhiều dịch vụ và mỗi bước có transaction riêng, có thể dùng **saga**: chuỗi bước cục bộ, mỗi bước commit độc lập; nếu bước sau thất bại, hệ thống chạy hành động bù trừ (compensation) theo quy tắc nghiệp vụ.

Ví dụ đặt hàng:

1. Tạo đơn ở trạng thái chờ.
2. Giữ tồn kho.
3. Yêu cầu thanh toán.
4. Xác nhận đơn.

Nếu thanh toán thất bại sau khi giữ hàng, saga có thể giải phóng reservation và chuyển đơn sang trạng thái thất bại. Compensation là một thao tác nghiệp vụ mới, không phải rollback xuyên thời gian đối với transaction đã commit.

## 8. Batch, import và xử lý khối lượng lớn

Một import 2 triệu dòng có thể giữ transaction và connection trong thời gian dài nếu xử lý tất cả trong một transaction. Điều đó có thể tăng lock duration, log growth, undo/version retention, thời gian rollback và áp lực pool.

### 8.1. Chia batch có kiểm soát

Ví dụ xử lý từng nhóm 1.000 bản ghi:

```sql
BEGIN;

INSERT INTO target_table (source_id, value)
SELECT source_id, value
FROM staging_table
WHERE source_id > :last_id
ORDER BY source_id
LIMIT 1000;

-- Ghi checkpoint/job progress trong cùng transaction.
UPDATE import_jobs
SET last_processed_id = :new_last_id,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id;

COMMIT;
```

Ứng dụng lặp lại từng batch, trả connection sau mỗi commit. Cần bảo đảm mỗi batch có tính idempotent hoặc có khóa duy nhất để retry không tạo dữ liệu trùng.

### 8.2. Chia batch làm thay đổi ngữ nghĩa nguyên tử

Nếu toàn bộ 2 triệu dòng phải cùng thành công hoặc cùng thất bại, chia thành nhiều transaction sẽ không còn tính nguyên tử toàn bộ. Có thể dùng:

- Nạp vào staging theo batch, kiểm tra xong rồi publish bằng thao tác chuyển trạng thái/đổi partition phù hợp.
- Gắn `batch_id` và chỉ cho ứng dụng đọc batch đã hoàn tất.
- Dùng bảng phiên bản hoặc bảng shadow, sau đó đổi con trỏ/active version trong transaction ngắn.
- Thiết kế quy trình resume/cleanup nếu batch dừng giữa chừng.

Chỉ chia batch khi nghiệp vụ chấp nhận trạng thái trung gian hoặc có cách che giấu trạng thái chưa hoàn tất.

### 8.3. Không giữ connection trong lúc chờ file upload

Với import CSV:

1. Upload file vào object storage hoặc vùng nhận file riêng.
2. Kiểm tra kích thước, định dạng và checksum ngoài transaction database.
3. Tạo job record bằng transaction ngắn.
4. Worker đọc file theo stream/batch, mỗi batch mượn connection và commit ngắn.
5. Cập nhật trạng thái job và báo kết quả.

Không mở transaction rồi chờ client upload từng byte vào server.

## 9. Truy vấn dài, cursor và streaming kết quả

Một truy vấn trả hàng triệu dòng có thể giữ connection cho tới khi ứng dụng đọc hết result set. Nếu ứng dụng vừa đọc vừa gửi từng dòng cho client chậm, connection có thể bị giữ lâu hơn thời gian DBMS thực sự cần xử lý.

### 9.1. Đóng result set và statement

Luôn đóng tài nguyên sau khi dùng. Một result set đang mở có thể giữ cursor, bộ nhớ, transaction snapshot hoặc tài nguyên server tùy driver/DBMS.

Với JDBC, dùng try-with-resources cho `PreparedStatement` và `ResultSet`; tránh trả response HTTP trước khi đã đóng cursor nếu response có thể bị client đọc rất chậm.

### 9.2. Phân trang theo keyset

Với danh sách có thứ tự ổn định, keyset pagination có thể đọc theo từng nhóm:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE order_id > :last_order_id
ORDER BY order_id
LIMIT :page_size;
```

Sau mỗi batch, ứng dụng ghi nhận `last_order_id`, đóng result set/statement và trả connection. Lần tiếp theo mượn connection mới để đọc trang kế.

Keyset pagination cần khóa sắp xếp ổn định và duy nhất (hoặc tổ hợp khóa có thứ tự toàn phần). Nó tránh chi phí tăng dần của OFFSET lớn trong nhiều workload.

### 9.3. Phân trang có thể không tạo một snapshot nhất quán xuyên suốt

Giữa hai batch, dữ liệu có thể được thêm, sửa hoặc xóa. Nếu báo cáo cần ảnh chụp nhất quán tại một thời điểm, cần cân nhắc snapshot/export chuyên dụng, replica/reporting database, materialized result hoặc transaction snapshot dài có kiểm soát.

Không giữ transaction mở nhiều phút chỉ để tránh thay đổi giữa các trang mà không đánh giá tác động. Chọn rõ yêu cầu: dữ liệu mới nhất ở mỗi trang, snapshot tại thời điểm bắt đầu, hay eventual consistency.

### 9.4. OFFSET pagination

```sql
SELECT order_id, ordered_at
FROM orders
ORDER BY order_id
LIMIT 100 OFFSET 500000;
```

Với offset lớn, DBMS có thể phải đi qua nhiều hàng trước khi bỏ chúng, khiến chi phí tăng. OFFSET cũng dễ tạo trùng/bỏ sót khi dữ liệu thay đổi giữa các trang nếu không có snapshot nhất quán và thứ tự duy nhất.

## 10. Transaction trong framework và ORM

Framework giúp quản lý transaction nhưng không tự chọn ranh giới đúng cho nghiệp vụ. Nếu đặt annotation hoặc transaction scope quanh một phương thức chứa cả gọi API, xử lý file và chờ người dùng, connection có thể vẫn bị giữ lâu.

### 10.1. Transaction scope ở tầng service/use case

Một cách tổ chức thường dễ kiểm soát:

- Controller/API layer xác thực request và điều phối.
- Service/use case xác định đơn vị nghiệp vụ nguyên tử.
- Repository/DAO thực hiện SQL trên connection/transaction được truyền hoặc quản lý bởi unit of work.
- External client gọi API ngoài transaction.

Không nên để mỗi repository method tự mở transaction riêng nếu nhiều thao tác cần nguyên tử cùng nhau. Cũng không nên để một transaction toàn cục bao trùm mọi repository và external client trong cả request.

### 10.2. Ví dụ với Spring

```java
@Service
public class OrderWriter {
    @Transactional
    public void createPendingOrder(CreateOrderCommand command) {
        // Chỉ thao tác database ngắn:
        // insert order + insert outbox event.
    }
}

@Service
public class PaymentWorker {
    public void process(PaymentCommand command) {
        // Không mở transaction trong khi gọi payment API.
        PaymentResult result = paymentClient.charge(
            command.amount(),
            command.idempotencyKey()
        );

        // Gọi một service method khác có transaction ngắn
        // để cập nhật trạng thái và lưu kết quả.
        orderWriterResult.recordPaymentResult(command, result);
    }
}
```

Đây là phác thảo kiến trúc, không phải code Spring hoàn chỉnh. Trong Spring, transaction annotation thường được áp dụng qua proxy; self-invocation, propagation, checked exception rollback rules và async execution có thể làm hành vi khác kỳ vọng. Hãy kiểm tra cấu hình transaction manager và quy tắc rollback của phiên bản/framework.

### 10.3. Lazy loading và N+1 query

ORM có thể thực hiện truy vấn bổ sung khi ứng dụng truy cập thuộc tính lazy. Nếu việc đó xảy ra trong lúc đang render response hoặc gọi dịch vụ bên ngoài, session/connection có thể bị giữ lâu và tạo nhiều query nhỏ.

Giải pháp có thể gồm:

- Fetch đúng dữ liệu cần trong một truy vấn hoặc projection.
- Chuyển dữ liệu cần dùng thành DTO rồi đóng transaction.
- Tránh truy cập lazy relation sau khi rời transaction.
- Dùng batch fetch/join fetch có chủ đích và đo số query.

Không giữ transaction mở chỉ để ORM có thể lazy-load bất kỳ lúc nào.

## 11. Retry, idempotency và lỗi không rõ kết quả commit

Khi DBMS trả lỗi deadlock hoặc serialization failure, ứng dụng có thể cần thử lại. Nhưng retry phải được thiết kế theo **toàn bộ đơn vị transaction**, không chỉ lặp một câu SQL tùy tiện.

### 11.1. Retry toàn transaction sau lỗi có thể phục hồi

Một transaction bị DBMS hủy do deadlock hoặc serialization failure thường cần rollback rồi chạy lại từ đầu:

1. Nhận diện lỗi tạm thời theo mã lỗi/SQLSTATE của DBMS.
2. Rollback transaction và trả connection về trạng thái sạch.
3. Chờ một khoảng ngắn có jitter để tránh các request cùng retry đồng thời.
4. Bắt đầu transaction mới và chạy lại toàn bộ logic database.
5. Giới hạn số lần thử; sau đó trả lỗi có thể xử lý hoặc đưa vào hàng chờ.

Trong PostgreSQL, lỗi serialization failure thường có SQLSTATE `40001` và deadlock detected thường là `40P01`. Các DBMS khác dùng mã lỗi riêng. Không retry mọi lỗi SQL: lỗi cú pháp, quyền, dữ liệu không hợp lệ hoặc vi phạm nghiệp vụ thường không tự hết khi chạy lại.

### 11.2. Không retry side effect ngoài database một cách mù quáng

Nếu request thanh toán timeout, không biết chắc nhà cung cấp đã xử lý hay chưa. Retry bằng một request mới có thể tạo hai khoản thanh toán.

Hãy dùng:

- Idempotency key ổn định cho cùng một nghiệp vụ.
- ID nghiệp vụ duy nhất hoặc unique constraint để ngăn ghi trùng.
- Bảng trạng thái xử lý và outbox để theo dõi.
- API truy vấn trạng thái/đối soát khi kết quả không rõ.

Idempotency không có nghĩa mọi thao tác được thực hiện đúng một lần ở tầng mạng. Thực tế message hoặc request có thể được gửi nhiều lần; hệ thống thiết kế để các lần lặp có cùng kết quả nghiệp vụ.

### 11.3. Mất kết nối ngay sau COMMIT

Một trường hợp khó: ứng dụng gửi `COMMIT`, DBMS commit thành công, nhưng phản hồi bị mất trên mạng. Ứng dụng chỉ thấy lỗi kết nối và không biết transaction đã commit hay chưa.

Không thể kết luận rằng lỗi ở client đồng nghĩa transaction rollback. Cần thiết kế lệnh có idempotency key/business key, sau đó truy vấn trạng thái bằng key đó trước khi quyết định thực hiện lại.

Ví dụ tạo đơn có khóa duy nhất:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_key UUID NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Nếu client gửi lại cùng `request_key`, ứng dụng tìm đơn đã tồn tại và trả kết quả tương ứng thay vì tạo đơn thứ hai. Cách xử lý xung đột unique cần được triển khai theo semantics của DBMS và nghiệp vụ.

## 12. Timeout và giới hạn thời gian theo từng lớp

Không có một timeout duy nhất kiểm soát mọi phần của request. Một ứng dụng thường có nhiều đồng hồ độc lập:

| Timeout | Giới hạn điều gì? | Nếu quá hạn |
| --- | --- | --- |
| Pool acquisition timeout | Thời gian chờ mượn connection. | Request không lấy được connection từ pool. |
| Connection/login timeout | Thời gian thiết lập kết nối vật lý. | Không tạo được phiên DBMS trong giới hạn. |
| Query/statement timeout | Thời gian thực thi câu SQL ở driver hoặc DBMS. | Câu lệnh bị hủy hoặc client ngừng chờ tùy cơ chế. |
| Lock wait timeout | Thời gian chờ khóa. | Thao tác chờ khóa thất bại; trạng thái transaction tùy DBMS. |
| Transaction/idle timeout | Giới hạn thời gian transaction hoặc session ở trạng thái idle trong transaction nếu DBMS hỗ trợ. | DBMS có thể hủy transaction/session. |
| HTTP/API timeout | Thời gian chờ dịch vụ bên ngoài. | Client không nhận phản hồi trong giới hạn; kết quả bên kia có thể chưa rõ. |
| Overall request deadline | Tổng thời gian cho request. | Ứng dụng cần hủy công việc và dọn tài nguyên. |

### 12.1. Timeout phải phù hợp với thứ tự xử lý

Một request có deadline 3 giây không nên chờ lấy connection 10 giây rồi tiếp tục query. Cần đặt pool acquisition, query và external API timeout sao cho tổng thời gian dự kiến nằm trong deadline, có thời gian cho rollback/cleanup và phản hồi.

Timeout ngắn quá có thể hủy công việc hợp lệ; timeout dài quá có thể làm request và connection bị giữ lâu. Chọn theo SLA, phân vị latency, loại truy vấn và khả năng phục hồi.

### 12.2. Ví dụ cấu hình theo DBMS

PostgreSQL có thể dùng các giới hạn như:

```sql
-- Ví dụ ở cấp session; giá trị chỉ minh họa.
SET lock_timeout = '2s';
SET statement_timeout = '10s';
SET idle_in_transaction_session_timeout = '30s';
```

Các giá trị trên không phải cấu hình khuyến nghị chung. `statement_timeout` giới hạn câu lệnh, `lock_timeout` giới hạn thời gian chờ khóa và `idle_in_transaction_session_timeout` xử lý session đã mở transaction nhưng không hoạt động. Đặt ở session/pool cần cân nhắc cách reset trạng thái trước khi trả connection.

Ở các DBMS khác:

- MySQL/InnoDB có `innodb_lock_wait_timeout` cho chờ khóa; `wait_timeout` chủ yếu giới hạn kết nối không hoạt động, không thay thế transaction timeout.
- SQL Server có `SET LOCK_TIMEOUT` cho chờ khóa và command timeout ở client/driver; đây là các cơ chế khác nhau.
- SQLite có `busy_timeout` để chờ database lock trong giới hạn; nó không phải giới hạn tổng thời gian của mọi thao tác.

Không dùng một tham số của DBMS này để suy ra semantics của DBMS khác.

### 12.3. Hủy request phải kéo theo dọn tài nguyên

Khi client đóng kết nối HTTP hoặc deadline hết hạn:

- Ngừng công việc không còn cần thiết nếu có thể.
- Hủy query theo API driver/framework hỗ trợ.
- Rollback transaction còn mở.
- Đóng result set/statement.
- Trả connection về pool hoặc loại bỏ connection không còn an toàn.
- Ghi log bằng request ID và trạng thái cleanup, không log dữ liệu nhạy cảm.

Hủy HTTP request không tự động bảo đảm query đã dừng ở DBMS. Phải kiểm tra khả năng cancellation của driver và quan sát session/query phía database.

## 13. Ước lượng pool và theo dõi thời gian giữ connection

Pool cần đủ để hấp thụ concurrency thực tế nhưng không vượt khả năng phục vụ của DBMS. Tăng pool size không phải cách mặc định để xử lý pool exhaustion.

### 13.1. Connection hold time ảnh hưởng số connection cần thiết

Theo định luật Little, trong trạng thái ổn định:

\[
\text{Số request đang giữ connection trung bình}
\approx
\text{Throughput} \times \text{Thời gian giữ connection trung bình}
\]

Ví dụ ứng dụng xử lý 100 thao tác database mỗi giây:

| Thời gian giữ connection trung bình | Số connection đang được giữ trung bình (xấp xỉ) |
| ---: | ---: |
| 0,1 giây | 10 |
| 0,5 giây | 50 |
| 2 giây | 200 |

Đây là ước lượng trung bình để thấy tác động của hold time, không phải công thức chọn pool size cuối cùng. Đỉnh tải, độ lệch latency, burst, số worker và khả năng xử lý đồng thời của DBMS vẫn phải được tính.

Giảm hold time từ 2 giây xuống 0,1 giây có thể giảm mạnh nhu cầu connection cùng lúc mà không cần tăng pool.

### 13.2. Không cộng pool size tùy tiện qua nhiều instance

Nếu có 8 application instance và mỗi instance cấu hình pool tối đa 30 connection, tổng khả năng mở có thể lên tới 240 connection, chưa tính worker, job và công cụ quản trị. Hãy tính tổng connection tối đa từ mọi client, so với giới hạn và tài nguyên DBMS.

Pool lớn có thể tăng:

- Bộ nhớ cho mỗi session/backend.
- Chi phí lập lịch và chuyển ngữ cảnh.
- Tranh chấp CPU, buffer, lock và I/O.
- Số transaction cùng cạnh tranh trên dữ liệu nóng.

Một pool nhỏ hơn kết hợp queue/backpressure và transaction ngắn có thể ổn định hơn pool lớn không giới hạn.

### 13.3. Số liệu cần theo dõi

Ở tầng pool:

- Total, active, idle và maximum connections.
- Số request đang chờ connection.
- Acquisition latency và acquisition timeout.
- Connection usage/lease duration.
- Số connection bị loại do lỗi hoặc không reset được.
- Leak detection và số lần vượt ngưỡng cảnh báo.

Ở tầng DBMS:

- Session đang active/idle/idle in transaction.
- Transaction duration và query duration.
- Lock wait, deadlock và serialization failure.
- Long-running query, open cursor và transaction age.
- CPU, memory, I/O latency, buffer/cache pressure và log/undo growth.

Ở tầng ứng dụng:

- Request latency p50/p95/p99.
- Throughput, error rate, retry count.
- External API latency và timeout.
- Số tác vụ đang chờ queue, tuổi của job/outbox event.
- Thời gian từ acquire tới release của connection.

### 13.4. Tìm connection leak và transaction bị bỏ quên

Dấu hiệu thường gặp:

- Active connections tăng dần nhưng không giảm sau khi tải hạ.
- Pool báo timeout trong khi DBMS không bận tương ứng.
- Một số request giữ connection lâu hơn nhiều so với query duration.
- PostgreSQL xuất hiện nhiều session `idle in transaction`.
- Lock wait tăng và vacuum/undo cleanup bị cản trở.

So sánh **connection lease duration** với **SQL execution time**. Nếu query chỉ mất 20 ms nhưng connection bị giữ 5 giây, phần thời gian chênh có thể nằm trong code ứng dụng, gọi mạng, đọc result set chậm hoặc chờ tác vụ khác.

## 14. Khác biệt giữa các DBMS và connection pooler

Nguyên tắc ranh giới transaction áp dụng rộng, nhưng cách DBMS quản lý connection/session, lock và timeout khác nhau.

| DBMS | Đặc điểm cần nhớ | Hệ quả khi transaction kéo dài |
| --- | --- | --- |
| PostgreSQL | Transaction gắn với session/connection; MVCC và vacuum quản lý phiên bản hàng. | `idle in transaction` có thể giữ snapshot, cản vacuum và giữ lock. |
| MySQL/InnoDB | Transaction chạy trên connection; autocommit thường bật mặc định; InnoDB dùng row-level locking và undo/redo. | Transaction mở lâu có thể giữ lock và làm tăng undo history cần giữ. |
| SQL Server | Session và transaction quản lý lock/version theo isolation và cấu hình. | Transaction lâu có thể giữ lock, tăng blocking hoặc version store usage khi dùng row versioning. |
| SQLite | Database thường là file; nhiều reader có thể cùng đọc nhưng chỉ một writer tại một thời điểm theo chế độ locking/journal. | Transaction ghi lâu có thể chặn writer khác; connection/file lock cần được quản lý cẩn thận. |

### 14.1. PostgreSQL và trạng thái idle in transaction

PostgreSQL cho phép quan sát trạng thái session qua `pg_stat_activity`. Một session ở trạng thái `idle in transaction` đã mở transaction nhưng hiện không thực thi câu lệnh. Nó có thể giữ snapshot/lock tùy thao tác trước đó.

Ví dụ quan sát:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start;
```

Quyền xem chi tiết session có thể bị giới hạn. Cần xác định owner/request tương ứng trước khi kết thúc session; không tự động terminate session chỉ vì thấy trạng thái này.

### 14.2. MySQL/InnoDB

InnoDB hỗ trợ transaction và consistent read qua MVCC. Ứng dụng cần commit/rollback rõ ràng; autocommit mặc định không có nghĩa các workflow nhiều câu lệnh tự trở thành nguyên tử. Dùng `START TRANSACTION`, `COMMIT`, `ROLLBACK` cho đơn vị nghiệp vụ phù hợp.

Có thể dùng Performance Schema và `SHOW ENGINE INNODB STATUS` để điều tra transaction, lock wait và deadlock theo phiên bản/cấu hình. `wait_timeout` không phải công cụ thay thế việc kết thúc transaction đúng cách.

### 14.3. SQL Server

SQL Server hỗ trợ connection pooling ở client provider và nhiều chế độ isolation. Transaction lâu có thể giữ lock hoặc làm tăng version store khi dùng row versioning. Có thể quan sát session/request và transaction qua DMV phù hợp, đồng thời theo dõi blocking chain và transaction age.

Không giả định client `Close()` luôn đóng socket vật lý; ADO.NET pooling thường tái sử dụng connection khi `Dispose()`/`Close()` trả nó về pool.

### 14.4. SQLite

SQLite thường được nhúng trực tiếp trong ứng dụng. Không có pool server-side theo kiểu PostgreSQL, nhưng ứng dụng vẫn có thể quản lý connection object và transaction. Transaction ghi lâu có thể khiến các writer khác phải chờ hoặc nhận `SQLITE_BUSY`.

Giữ transaction ngắn, đọc/ghi theo batch và đóng statement giúp giảm thời gian giữ lock file. `busy_timeout` chỉ kiểm soát thời gian chờ lock, không thay thế thiết kế transaction tốt.

### 14.5. PgBouncer và transaction pooling

Một số hệ thống PostgreSQL dùng PgBouncer để quản lý pool server connection. Ở **transaction pooling**, client được gắn với một server connection trong thời gian transaction; sau commit/rollback, server connection có thể được cấp cho client khác.

Vì vậy không nên dựa vào trạng thái session tồn tại giữa hai transaction, chẳng hạn:

- `SET` session-level không được reset/áp dụng theo cách mong đợi.
- Temporary table sống qua transaction.
- Session-level advisory lock.
- Prepared statement hoặc session feature phụ thuộc phiên bản và cấu hình pooler.

Dùng transaction-local state khi phù hợp, ví dụ `SET LOCAL` trong PostgreSQL, hoặc cấu hình pooler hỗ trợ đúng tính năng. Kiểm tra tài liệu PgBouncer và driver theo phiên bản đang triển khai.

## 15. Các mẫu thiết kế và anti-pattern cần nhận diện

| Tình huống | Anti-pattern | Hướng thiết kế |
| --- | --- | --- |
| Tạo đơn và thanh toán | Mở transaction, gọi payment API, chờ phản hồi rồi mới commit. | Tạo đơn chờ + outbox trong transaction; worker thanh toán ngoài transaction; cập nhật kết quả bằng transaction ngắn. |
| Người dùng sửa hồ sơ | Mở transaction khi tải form và giữ đến khi người dùng bấm lưu. | Đọc dữ liệu rồi release; khi lưu dùng version/optimistic concurrency trong transaction ngắn. |
| Import file lớn | Giữ một connection/transaction trong toàn bộ thời gian upload và parse file. | Upload trước, tạo job, xử lý batch với checkpoint và transaction ngắn. |
| Xuất báo cáo lớn | Mở cursor rồi stream chậm trực tiếp tới trình duyệt. | Xuất bất đồng bộ, ghi file vào object storage hoặc đọc theo batch/keyset. |
| Gửi email sau khi ghi đơn | Commit đơn rồi gửi email trực tiếp; nếu process chết thì mất email. | Ghi outbox cùng transaction, worker gửi và retry idempotent. |
| Retry deadlock | Chỉ chạy lại câu UPDATE cuối cùng trong transaction đã lỗi. | Rollback và retry toàn transaction nếu lỗi được phân loại là transient. |
| Pool timeout | Tăng pool size liên tục mà không đo hold time. | Đo acquisition/lease duration, loại thời gian chờ ngoài DB khỏi lease, backpressure và sizing theo DB capacity. |
| ORM lazy loading | Giữ transaction để mọi relation có thể load trong lúc render. | Fetch/projection có chủ đích, tạo DTO rồi đóng transaction. |
| Batch cần all-or-nothing | Chia nhiều commit mà không có trạng thái publish. | Nạp staging, validate, rồi publish nguyên tử hoặc dùng version/partition switch. |
| Nhiều worker cùng xử lý | Mỗi worker chọn cùng event chưa xử lý. | Claim bằng khóa/lease hoặc `SKIP LOCKED`, commit rồi xử lý ngoài transaction. |

### 15.1. Một trình tự xử lý đặt hàng có thể vận hành

Một workflow đơn giản có thể được chia thành:

1. Kiểm tra input và tạo request key.
2. Transaction ngắn: kiểm tra/giữ tồn kho, tạo đơn `PENDING_PAYMENT`, ghi outbox event.
3. Commit và trả connection.
4. Worker claim event, commit claim và trả connection.
5. Worker gọi cổng thanh toán với idempotency key.
6. Transaction ngắn: ghi kết quả thanh toán, cập nhật đơn, ghi event tiếp theo.
7. Worker khác gửi email/notification ngoài transaction.
8. Mọi bước có retry, lease expiry, idempotency và khả năng đối soát.

Mô hình này không tạo một transaction ACID xuyên qua payment provider, email service và database. Thay vào đó, mỗi thay đổi database cục bộ có transaction riêng, còn workflow được điều phối bằng trạng thái và event.

## 16. Bài tập vận dụng có lời giải

### Bài 1 — Phân biệt connection và transaction

Ứng dụng đã gọi `COMMIT` nhưng vẫn dùng connection để chạy một truy vấn khác. Điều đó có hợp lệ không?

**Đáp án:** Có. Commit kết thúc transaction hiện tại; connection có thể tiếp tục mở và được dùng cho transaction/câu lệnh tiếp theo cho đến khi được trả về pool.

### Bài 2 — Pool starvation

Pool có 15 connection. 15 request đều mượn connection rồi chờ dịch vụ vận chuyển 4 giây. Request thứ 16 cần chạy một câu SELECT nhanh nhưng phải chờ. Nguyên nhân là gì?

**Đáp án:** Tất cả connection đang bị lease trong lúc chờ mạng. Đây là pool starvation; DBMS có thể chưa bận nhưng ứng dụng không còn connection rảnh.

### Bài 3 — Transaction boundary

Một giao dịch chuyển tiền phải trừ tài khoản nguồn và cộng tài khoản đích. Có nên commit giữa hai thao tác không?

**Đáp án:** Không nếu cả hai thay đổi phải cùng thành công/thất bại. Chúng nên nằm trong cùng transaction; kiểm tra hàng cập nhật và rollback nếu bất kỳ bước bắt buộc nào thất bại.

### Bài 4 — API call trong transaction

Vì sao không nên gọi API thanh toán khi transaction đang giữ khóa tồn kho?

**Đáp án:** Độ trễ/timeout mạng không dự đoán được; connection và lock bị giữ lâu, gây blocking và cạn pool. Dùng trạng thái chờ/outbox, gọi API ngoài transaction rồi cập nhật kết quả bằng transaction ngắn.

### Bài 5 — Dữ liệu thay đổi trong lúc xử lý

Ứng dụng đọc `available = 5`, gọi API vận chuyển trong 2 giây, rồi trừ 5. Trong lúc chờ, request khác đã bán 4. Cần làm gì?

**Đáp án:** Không tin giá trị đọc cũ. Dùng UPDATE có điều kiện `available >= quantity`, version check hoặc khóa trong transaction ngắn; kiểm tra số hàng cập nhật.

### Bài 6 — Optimistic concurrency

Một document có `version = 8`. Người dùng A và B cùng đọc version 8. A lưu thành công và version tăng 9. B gửi update với `expected_version = 8`. Điều gì xảy ra?

**Đáp án:** UPDATE có điều kiện theo version của B tác động 0 hàng. Ứng dụng nhận biết xung đột và yêu cầu tải lại/hợp nhất thay đổi.

### Bài 7 — Connection close trong pool

Khi gọi `close()` trên connection lấy từ pool, socket vật lý có nhất thiết bị đóng không?

**Đáp án:** Không. Thông thường connection được trả về pool để tái sử dụng; pool có thể reset trạng thái hoặc loại connection nếu không an toàn.

### Bài 8 — Outbox

Vì sao insert đơn hàng và insert outbox event phải ở cùng transaction?

**Đáp án:** Để không có trạng thái đơn đã commit nhưng thiếu event, hoặc event tồn tại trong khi đơn rollback. Cả hai cùng thành công hoặc cùng thất bại trong database.

### Bài 9 — At-least-once delivery

Worker gửi message thành công nhưng chết trước khi đánh dấu outbox event đã publish. Worker sau có thể gửi lại không? Consumer cần làm gì?

**Đáp án:** Có thể gửi lại khi lease hết hạn. Consumer cần idempotent, lưu event ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ và bỏ qua event trùng.

### Bài 10 — Retry sau deadlock

Một transaction bị deadlock victim. Có nên chỉ chạy lại câu SQL cuối trong transaction cũ không?

**Đáp án:** Không. Transaction thường đã bị hủy/rollback theo semantics DBMS. Ứng dụng cần rollback/đóng trạng thái lỗi và thử lại toàn bộ transaction trong connection/transaction sạch.

### Bài 11 — Commit response bị mất

Ứng dụng gửi COMMIT rồi mất kết nối trước khi nhận phản hồi. Có thể khẳng định dữ liệu đã rollback không?

**Đáp án:** Không. DBMS có thể đã commit thành công. Dùng request key/idempotency key hoặc business key để truy vấn trạng thái trước khi thử lại.

### Bài 12 — Chia batch

Một import 1 triệu hàng được chia thành 100 transaction. Nếu batch thứ 70 thất bại, toàn bộ 69 batch trước có tự rollback không?

**Đáp án:** Không. Mỗi batch đã commit độc lập. Cần checkpoint/resume/idempotency hoặc staging và cơ chế publish nếu nghiệp vụ yêu cầu trạng thái toàn bộ import chỉ xuất hiện khi hoàn tất.

### Bài 13 — Streaming

Một API stream 500.000 dòng cho trình duyệt, client đọc rất chậm. Vì sao connection có thể bị giữ lâu?

**Đáp án:** Result set/cursor và connection có thể vẫn mở cho đến khi stream kết thúc. Nên xuất bất đồng bộ hoặc đọc theo batch/keyset, đóng tài nguyên giữa các batch nếu yêu cầu snapshot cho phép.

### Bài 14 — Timeout

`wait_timeout` của MySQL có giống `innodb_lock_wait_timeout` không?

**Đáp án:** Không. `wait_timeout` liên quan đến connection không hoạt động; `innodb_lock_wait_timeout` giới hạn thời gian chờ khóa InnoDB.

### Bài 15 — Tính số connection đang giữ

Một dịch vụ xử lý trung bình 80 thao tác DB mỗi giây. Thời gian giữ connection trung bình là 0,25 giây. Ước lượng số connection đang được giữ trung bình theo định luật Little.

**Đáp án:**

\[
80 \times 0,25 = 20
\]

Khoảng 20 connection đang được giữ trung bình trong điều kiện ổn định. Đây chưa phải pool size cuối cùng; cần tính đỉnh tải, latency phân vị, số instance, worker và giới hạn DBMS.

## 17. Checklist thiết kế và vận hành

Khi thiết kế hoặc điều tra kết nối ứng dụng:

1. **Xác định đơn vị nguyên tử:** thao tác database nào phải cùng commit/rollback?
2. **Mượn connection đúng lúc:** không lấy connection trước khi cần SQL.
3. **Giữ transaction ngắn:** không chờ HTTP, email, file, queue, người dùng hoặc CPU lâu trong transaction.
4. **Kết thúc rõ ràng:** mọi nhánh thành công commit; mọi nhánh lỗi rollback; đóng statement/result set.
5. **Trả connection:** dùng try/finally, try-with-resources hoặc context manager; xử lý connection không reset được.
6. **Kiểm tra đồng thời:** conditional update, version, constraints hoặc lock ngắn để bảo vệ invariant.
7. **Tách side effect:** outbox/saga/idempotency cho workflow với hệ thống ngoài.
8. **Thiết kế retry:** phân loại lỗi transient, retry toàn transaction, backoff và giới hạn số lần.
9. **Đặt timeout theo lớp:** pool, connect, query, lock, external API và request deadline.
10. **Tính pool tổng:** cộng tất cả application instance, worker và công cụ; so với năng lực DBMS.
11. **Theo dõi thời gian:** acquisition latency, lease duration, transaction age, lock wait và idle-in-transaction.
12. **Kiểm tra theo DBMS/pooler:** autocommit, isolation, session state, transaction pooling và cơ chế cancellation.

## Ghi nhớ

**Connection và transaction có vòng đời khác nhau.** Connection là kênh giao tiếp với DBMS và có thể được tái sử dụng qua pool; transaction là đơn vị thay đổi dữ liệu phải kết thúc bằng commit hoặc rollback. Một transaction thông thường cần dùng cùng connection, nhưng connection không cần bị giữ suốt toàn bộ workflow nghiệp vụ.

Hãy đặt transaction quanh **đoạn database cần tính nguyên tử**, giữ nó ngắn và trả connection ngay sau khi hoàn tất. Gọi API, gửi email, chờ người dùng, upload file, tính toán lớn hoặc stream tới client chậm nên diễn ra ngoài transaction. Khi quay lại database, kiểm tra version/trạng thái hiện tại trước khi ghi để tránh dùng dữ liệu cũ.

Với workflow nhiều hệ thống, dùng outbox, idempotency hoặc saga; với batch và báo cáo lớn, cân nhắc staging, checkpoint, keyset pagination và xử lý bất đồng bộ. Theo dõi pool acquisition, connection lease duration, transaction age, lock wait và timeout để phát hiện vấn đề sớm. **Transaction ngắn, ranh giới rõ và cleanup đầy đủ giúp ứng dụng giữ được tính toàn vẹn mà không làm cạn connection.**
