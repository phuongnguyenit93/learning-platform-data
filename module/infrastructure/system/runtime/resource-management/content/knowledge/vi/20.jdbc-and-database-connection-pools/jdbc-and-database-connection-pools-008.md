# Đóng ResultSet và Statement khi truy vấn theo luồng

Khi đọc dữ liệu JDBC theo luồng, ResultSet, Statement và Connection thường phải tồn tại cùng lúc trong suốt quá trình tiêu thụ kết quả. ResultSet đại diện cho cursor và vị trí đọc; Statement giữ thông tin thực thi cùng các tài nguyên do driver/database cấp; Connection giữ phiên làm việc với database và thường là một slot trong connection pool. Nếu đóng sai thứ tự, bỏ quên một resource hoặc giữ cursor lâu hơn cần thiết, ứng dụng có thể giữ connection, server cursor, buffer và transaction ngoài dự kiến.

Try-with-resources là cách mặc định để bảo đảm ResultSet và Statement được đóng khi kết thúc, kể cả khi mapping row ném exception hoặc vòng lặp thoát sớm. Nhưng đóng resource đúng cú pháp chưa đủ: cần hiểu fetch size, hành vi buffering của driver, transaction scope, LOB stream, cancellation và thời gian giữ connection. Một truy vấn streaming có thể giảm heap nhưng đồng thời giữ connection pool slot lâu hơn.

Bài học này tập trung vào lifecycle của ResultSet và Statement trong truy vấn theo luồng, cách đóng tài nguyên đúng thứ tự, cách tránh trả cursor ra ngoài scope, và cách chọn streaming hay phân trang để cân bằng bộ nhớ với thời gian giữ connection.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích quan hệ ownership giữa Connection, Statement và ResultSet.
- Đóng ResultSet trước Statement và Connection bằng try-with-resources.
- Hiểu các tình huống JDBC tự đóng ResultSet và lý do vẫn cần close tường minh.
- Dùng forward-only/read-only ResultSet và fetch size phù hợp.
- Phân biệt fetch size với giới hạn số dòng và giới hạn bộ nhớ.
- Nhận biết driver có buffer toàn bộ kết quả hay dùng cursor/server-side fetch.
- Xử lý ResultSet khi mapping lỗi, dừng sớm hoặc query bị timeout/cancel.
- Quản lý InputStream/Reader từ BLOB, CLOB và các kiểu dữ liệu lớn.
- Tránh giữ connection và transaction trong lúc downstream xử lý chậm.
- Chọn streaming, keyset pagination hoặc batch theo workload.
- Theo dõi thời gian mở cursor, connection checkout và pool pressure.
- Kiểm thử cleanup ở cả đường thành công, exception, cancellation và shutdown.

## 1. Ba tài nguyên có vòng đời liên quan

Một truy vấn JDBC thường tạo ra ba resource chính:

| Resource | Vai trò | Tài nguyên có thể giữ |
|---|---|---|
| Connection | Phiên kết nối tới database | Socket, protocol state, transaction, pool lease |
| Statement / PreparedStatement | Đại diện câu lệnh đã chuẩn bị hoặc thực thi | Driver state, parameter, server-side statement/cursor |
| ResultSet | Cursor đọc các hàng kết quả | Vị trí đọc, fetch buffer, server cursor và LOB handle |

Quan hệ thường gặp:

~~~mermaid
flowchart TD
    A[Connection] --> B[Statement / PreparedStatement]
    B --> C[ResultSet]
    C --> D[Read rows with next]
    D --> E[Close ResultSet]
    E --> F[Close Statement]
    F --> G[Close Connection or return to pool]
~~~

Connection thường là owner của Statement; Statement tạo hoặc trả ResultSet. Khi đọc theo luồng, ResultSet có thể phụ thuộc vào Statement và Connection cho đến khi cursor kết thúc.

### Connection.close() trong pool

Khi Connection đến từ DataSource có pool, gọi close() thường trả logical connection về pool thay vì đóng socket vật lý ngay. Pool chỉ có thể tái sử dụng connection an toàn khi các statement/result set liên quan đã được đóng hoặc driver/pool đã cleanup theo hợp đồng.

Không giữ Connection chỉ vì còn giữ một ResultSet đã được trả ra khỏi method. ResultSet không phải dữ liệu độc lập; nó thường cần connection và statement còn sống.

### Ownership

Quy tắc phổ biến:

- Method mở Connection thì method chịu trách nhiệm đóng hoặc trả nó về pool.
- Method tạo Statement chịu trách nhiệm đóng Statement.
- Method tạo ResultSet chịu trách nhiệm đóng ResultSet.
- Nếu ownership được chuyển cho caller, hợp đồng API phải nói rõ caller phải đóng resource nào.
- Không để hai tầng cùng nghĩ tầng kia sẽ đóng.
- Không đóng Connection do transaction manager/framework quản lý nếu hợp đồng yêu cầu framework giữ ownership.

Nếu Connection được transaction manager cấp hoặc bind vào transaction hiện tại, hãy để transaction manager quyết định commit/rollback và kết thúc connection scope. Không tự commit, rollback hoặc đóng một managed connection trái với contract của framework.

## 2. ResultSet là cursor, không phải collection

ResultSet cung cấp một cursor để đọc dữ liệu. Sau executeQuery(), cursor thường đứng trước hàng đầu tiên. Mỗi lần gọi next() di chuyển đến hàng tiếp theo; khi hết dữ liệu, next() trả false.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, name FROM customer ORDER BY id")) {

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            processCustomer(id, name);
        }
    }
}
~~~

Vòng lặp đọc từng hàng thay vì buộc ứng dụng giữ toàn bộ kết quả trong một List. Tuy nhiên, không thể kết luận chỉ từ vòng lặp rằng driver không buffer toàn bộ kết quả. Cách fetch phụ thuộc JDBC driver, database, connection mode và fetch size.

### ResultSet có trạng thái

Một ResultSet thông thường có vị trí đọc và trạng thái:

- Before first: trước hàng đầu tiên.
- On row: đang đứng tại một hàng.
- After last: đã đi qua hàng cuối.
- Closed: cursor đã đóng.

Với ResultSet forward-only, không thể tùy ý quay lại hàng trước hoặc nhảy đến vị trí bất kỳ. Đây là kiểu phù hợp cho phần lớn truy vấn streaming.

### Đọc cột theo hàng hiện tại

Các getter như getLong(), getString(), getTimestamp() đọc dữ liệu từ hàng hiện tại. Không gọi getter trước next() hoặc sau khi next() trả false. Cũng không giữ tham chiếu đến dữ liệu mutable/driver-backed nếu nó chỉ hợp lệ trong thời gian cursor còn mở.

Nếu cột SQL có thể NULL, kiểm tra wasNull() ngay sau getter primitive khi cần phân biệt SQL NULL với giá trị mặc định 0/false.

~~~java
long value = resultSet.getLong("optional_count");
boolean wasNull = resultSet.wasNull();

if (wasNull) {
    handleMissingCount();
} else {
    useCount(value);
}
~~~

## 3. Đóng ResultSet và Statement theo thứ tự

Mẫu nên dùng:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Các resource được khai báo trong try-with-resources được đóng theo thứ tự ngược với thứ tự khai báo:

1. ResultSet đóng khi block ResultSet kết thúc.
2. PreparedStatement đóng sau đó.
3. Connection đóng cuối cùng và được trả về pool nếu là pooled connection.

Điều này giữ dependency sống đủ lâu cho resource con và đóng theo thứ tự phù hợp.

### Vì sao không chỉ đóng Connection?

JDBC có quy tắc cleanup khi Connection đóng: Statement và ResultSet phụ thuộc có thể bị đóng theo. Nhưng dựa hoàn toàn vào Connection.close() khiến lifecycle của cursor và statement không rõ ràng, đồng thời một số lỗi hoặc abstraction/pool có thể làm việc cleanup khó quan sát.

Đóng từng resource tại scope gần nơi tạo giúp:

- Kết thúc cursor sớm.
- Giải phóng server-side cursor và buffer.
- Trả statement về cơ chế cache của driver/pool nếu có.
- Tránh vô tình giữ resource khi connection còn được dùng cho thao tác khác.
- Làm code review dễ nhận ra ownership.

### Statement đóng ResultSet hiện tại

Khi Statement bị đóng, các ResultSet do Statement tạo ra còn mở cũng được đóng theo JDBC contract. Việc thực thi lại Statement hoặc chuyển sang kết quả tiếp theo bằng các API tương ứng cũng có thể đóng ResultSet hiện tại theo quy tắc JDBC.

Đây là hành vi cleanup của API, không phải lý do để bỏ qua try-with-resources. Đóng ResultSet tường minh làm cho thời điểm kết thúc cursor rõ ràng, nhất là khi Statement còn được dùng cho các thao tác khác.

### Không tái sử dụng Statement khi ResultSet còn cần

Ví dụ sai về lifecycle:

~~~java
try (Statement statement = connection.createStatement()) {
    ResultSet first = statement.executeQuery("SELECT ...");
    ResultSet second = statement.executeQuery("SELECT ...");
}
~~~

Lần execute mới có thể đóng ResultSet trước đó. Nếu cần hai tập kết quả đồng thời, hãy dùng Statement/Connection phù hợp theo khả năng driver/database, hoặc materialize một phần dữ liệu rồi đóng cursor trước khi chạy truy vấn tiếp theo.

Nhiều driver không hỗ trợ nhiều active ResultSet trên cùng Statement hoặc cùng Connection theo cách ứng dụng kỳ vọng. Đừng dựa vào hành vi đặc thù nếu chưa kiểm tra tài liệu driver.

## 4. Try-with-resources xử lý exception và thoát sớm

Try-with-resources gọi close() khi rời block dù code kết thúc bằng:

- Đọc hết ResultSet.
- break khỏi vòng lặp.
- return khỏi method.
- Exception trong mapping row.
- RuntimeException từ business logic.
- Exception trong khi fetch hoặc chuyển kiểu dữ liệu.

~~~java
List<Customer> loadCustomers(DataSource dataSource)
        throws SQLException {
    List<Customer> customers = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id, name FROM customer ORDER BY id");
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            customers.add(new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            ));
        }
    }

    return customers;
}
~~~

Ở đây ResultSet được khai báo sau Statement và Connection, nên nó đóng trước Statement rồi Connection.

### Exception trong close()

Nếu phần thân try ném exception và close() cũng ném exception, exception từ phần thân là primary exception; lỗi close được giữ dưới dạng suppressed exception. Nếu phần thân kết thúc bình thường nhưng close() lỗi, lỗi close có thể được ném ra caller.

Không nuốt SQLException khi close chỉ vì muốn method luôn trả kết quả. Lỗi đóng cursor/statement có thể cho biết driver hoặc connection đang ở trạng thái bất thường.

Có thể xem suppressed exceptions khi điều tra:

~~~java
try {
    loadRows();
} catch (SQLException failure) {
    for (Throwable suppressed : failure.getSuppressed()) {
        logCloseFailure(suppressed);
    }
    throw failure;
}
~~~

Đây là ví dụ minh họa; không log thông tin nhạy cảm từ SQL parameters hoặc dữ liệu hàng.

### finally thủ công dễ sai

Cách cũ phải xử lý từng nhánh:

~~~java
ResultSet resultSet = null;
PreparedStatement statement = null;

try {
    statement = connection.prepareStatement(SQL);
    resultSet = statement.executeQuery();
    readRows(resultSet);
} finally {
    if (resultSet != null) {
        resultSet.close();
    }
    if (statement != null) {
        statement.close();
    }
}
~~~

Đoạn code trên còn có thể gặp vấn đề nếu ResultSet.close() ném exception: Statement.close() có thể không được gọi nếu không có finally lồng nhau. Try-with-resources xử lý thứ tự và exception propagation nhất quán hơn.

## 5. Đừng trả ResultSet ra ngoài scope đã đóng

Một lỗi thường gặp:

~~~java
ResultSet loadRows(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL)) {
        return statement.executeQuery();
    }
}
~~~

Khi method return, Statement và Connection đã đóng. ResultSet trả về không còn được sử dụng an toàn.

Tương tự, không trả Iterator, Spliterator hoặc Stream được backing bởi ResultSet nếu scope quản lý connection đã kết thúc.

### Trả dữ liệu đã map

Nếu kết quả nhỏ và có thể giữ trong heap, map sang object trước khi đóng:

~~~java
List<Customer> loadCustomers(DataSource dataSource)
        throws SQLException {
    List<Customer> rows = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL);
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            rows.add(new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            ));
        }
    }

    return rows;
}
~~~

Cách này đơn giản nhưng tiêu thụ heap tỷ lệ với số hàng và kích thước dữ liệu. Không dùng cho kết quả không giới hạn.

### Callback giữ scope rõ ràng

Một API callback có thể cho phép xử lý từng hàng trong lúc resource còn mở:

~~~java
void forEachCustomer(
        DataSource dataSource,
        Consumer<Customer> consumer) throws SQLException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL);
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            Customer customer = new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            );
            consumer.accept(customer);
        }
    }
}
~~~

Callback được gọi khi ResultSet còn mở. Do đó, callback phải xử lý nhanh và không giữ reference đến ResultSet. Nếu callback gọi HTTP, ghi file chậm hoặc chờ queue, connection và cursor sẽ bị giữ trong toàn bộ thời gian đó.

Với tác vụ downstream chậm, đọc theo page/chunk, đóng cursor rồi xử lý page bên ngoài scope.

## 6. Statement và ResultSet tự đóng trong những trường hợp nào?

JDBC có một số hành vi tự đóng quan trọng:

- Đóng Statement sẽ đóng ResultSet hiện tại do Statement tạo.
- Re-execute Statement có thể đóng ResultSet hiện tại trước khi thực thi kết quả mới.
- Gọi getMoreResults() theo overload mặc định sẽ đóng ResultSet hiện tại; overload nhận tham số cho phép chọn cách xử lý kết quả hiện tại.
- Đóng Connection sẽ đóng Statement và ResultSet phụ thuộc theo lifecycle của connection.
- Một số thao tác transaction/commit có thể đóng cursor tùy holdability và driver.

Không dùng các hành vi này làm lifecycle chính. Đóng rõ ràng tại scope tạo resource giúp code ít phụ thuộc vào trình tự gọi API.

### closeOnCompletion()

Statement.closeOnCompletion() yêu cầu Statement tự đóng khi tất cả ResultSet phụ thuộc đã đóng. Nó hữu ích trong một số flow có nhiều ResultSet, nhưng không thay thế try-with-resources cho Statement và Connection.

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.closeOnCompletion();

    try (ResultSet resultSet = statement.executeQuery()) {
        readRows(resultSet);
    }
}
~~~

Khi ResultSet được đóng, Statement có thể tự đóng. try-with-resources vẫn giữ ownership rõ ràng và bảo đảm cleanup nếu flow thay đổi.

## 7. Chọn ResultSet forward-only và read-only

Với truy vấn đọc tuần tự, thường nên yêu cầu:

~~~java
PreparedStatement statement = connection.prepareStatement(
    SQL,
    ResultSet.TYPE_FORWARD_ONLY,
    ResultSet.CONCUR_READ_ONLY
);
~~~

Ý nghĩa:

- TYPE_FORWARD_ONLY: cursor chỉ tiến về phía trước.
- CONCUR_READ_ONLY: ResultSet không dùng để cập nhật dữ liệu qua cursor.

Đây là lựa chọn phù hợp cho streaming read và có thể cho phép driver tối ưu bộ nhớ/cursor. Nhưng không bảo đảm driver dùng server-side cursor hoặc không buffer.

### Fetch direction

setFetchDirection(ResultSet.FETCH_FORWARD) có thể cung cấp hint cho driver về hướng đọc. Với forward-only ResultSet, hướng đọc đã là tiến về trước; đây thường không phải knob hiệu năng quan trọng.

### Scrollable ResultSet

TYPE_SCROLL_INSENSITIVE hoặc TYPE_SCROLL_SENSITIVE cho phép di chuyển cursor hoặc quan sát thay đổi theo semantics driver/database. Chúng có thể cần buffer hoặc tài nguyên bổ sung. Chỉ dùng khi nghiệp vụ thực sự cần quay lại/di chuyển cursor.

Không yêu cầu scrollable ResultSet chỉ để đếm số dòng hoặc đọc lại dữ liệu; cân nhắc COUNT query, keyset pagination hoặc materialization có giới hạn.

## 8. Fetch size có ý nghĩa gì?

Statement.setFetchSize(n) là hint cho driver về số hàng nên lấy mỗi lần fetch. Với streaming query, driver có thể lấy một nhóm hàng từ database thay vì tải toàn bộ kết quả ngay.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             SQL,
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Fetch size 500 không có nghĩa query chỉ trả 500 hàng; nó chỉ là hint về batch fetch. ResultSet vẫn có thể chứa hàng triệu kết quả nếu query trả về như vậy.

### Fetch size không phải giới hạn số dòng

- setFetchSize(n): gợi ý cách driver fetch dữ liệu.
- setMaxRows(n): giới hạn số hàng tối đa mà Statement trả về theo JDBC API.
- SQL LIMIT/FETCH FIRST: giới hạn kết quả ở tầng SQL theo dialect.
- Application page size: số hàng app giữ trong một page trước khi xử lý/đóng cursor.

Không dùng fetch size như một cơ chế bảo vệ query trả quá nhiều dữ liệu. Nếu cần cap kết quả, dùng giới hạn nghiệp vụ và SQL phù hợp.

### Fetch size quá nhỏ

Fetch size nhỏ có thể làm tăng số round trip giữa client và database, tăng latency và CPU protocol. Nó có thể giảm memory đỉnh nhưng làm connection bị giữ lâu hơn.

### Fetch size quá lớn

Fetch size lớn có thể giảm round trip nhưng tăng buffer trong driver, heap/native memory và kích thước batch đang giữ. Nhiều query đồng thời với fetch size lớn có thể làm tổng memory tăng nhanh.

Chọn giá trị bằng benchmark theo row width, network RTT, số query đồng thời, driver và database. Không chọn chỉ dựa trên số lượng hàng.

## 9. Streaming phụ thuộc JDBC driver và database

JDBC API chuẩn không bảo đảm mọi driver sẽ truyền kết quả theo cùng cách. Một số driver có thể buffer toàn bộ result set ở client; driver khác hỗ trợ cursor/server-side fetch khi đáp ứng điều kiện.

Cần kiểm tra tài liệu đúng version của driver và database.

### PostgreSQL JDBC

PostgreSQL JDBC driver có thể dùng cursor-based fetching khi truy vấn đáp ứng điều kiện của driver, thường gồm:

- Connection không ở auto-commit mode.
- ResultSet forward-only.
- Fetch size dương.
- Transaction còn mở trong thời gian cursor được tiêu thụ.

Ví dụ khái quát:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement =
                 connection.prepareStatement(
                     SQL,
                     ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY)) {

            statement.setFetchSize(500);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    processRow(resultSet);
                }
            }
        }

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
~~~

Đây là ví dụ theo hành vi PostgreSQL JDBC cursor fetch, không phải yêu cầu chung của mọi JDBC driver. Nếu processing, fetch hoặc commit lỗi, code rollback và giữ lỗi rollback dưới dạng suppressed exception. Transaction dài cũng giữ connection và snapshot lâu, vì vậy chỉ dùng khi cần streaming cursor thật sự. Nếu framework quản lý transaction, dùng API transaction của framework thay cho commit/rollback thủ công.

### MySQL Connector/J

MySQL Connector/J có nhiều chế độ fetch. Tùy version và cấu hình, driver có thể buffer kết quả hoặc dùng cursor fetch/server-side prepared statement. Một số chế độ streaming có quy tắc riêng về fetch size và việc không chạy truy vấn khác trên cùng connection khi ResultSet còn mở.

Không sao chép cấu hình PostgreSQL sang MySQL. Kiểm tra Connector/J version, useCursorFetch, server prepared statements và hướng dẫn streaming của đúng driver.

### Không giả định fetch size được tôn trọng

Driver có thể bỏ qua hoặc diễn giải fetch size theo cách riêng. Xác minh bằng:

- Heap profile trong truy vấn lớn.
- Driver/database metrics.
- Số round trip hoặc network bytes.
- Thời gian execute và thời gian fetch.
- Cursor/session state ở database.
- Tài liệu driver đang triển khai.

## 10. Đọc BLOB, CLOB và dữ liệu lớn

Các cột lớn có thể được truy cập qua:

- getBinaryStream() cho binary data.
- getCharacterStream() cho character data.
- getBlob()/getClob() cho LOB object.
- getSQLXML() cho SQLXML.
- getBytes()/getString() để materialize toàn bộ giá trị nếu phù hợp.

Không gọi getBytes() hoặc getString() trên một BLOB/CLOB rất lớn nếu mục tiêu là streaming. Nó có thể đưa toàn bộ nội dung vào heap.

### Đọc BLOB theo stream

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, payload FROM attachment WHERE id = ?")) {

    statement.setLong(1, attachmentId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            try (InputStream input =
                     resultSet.getBinaryStream("payload")) {
                input.transferTo(destination);
            }
        }
    }
}
~~~

InputStream được lấy từ ResultSet và phụ thuộc vào driver/connection. Đóng stream sau khi tiêu thụ và trước khi đóng ResultSet. Nếu API trả stream ra caller, caller phải sở hữu cả lifetime của ResultSet, Statement và Connection; cách này dễ làm pool slot bị giữ lâu. Thường an toàn hơn là stream vào file/object storage trong scope có deadline hoặc dùng API upload/download có lifecycle rõ ràng.

InputStream.transferTo() có từ Java 9. Với JDK cũ hơn, dùng vòng lặp đọc buffer và ghi vào destination.

### Blob.free() và Clob.free()

Nếu lấy Blob hoặc Clob object, gọi free() khi hoàn tất để giải phóng tài nguyên do driver cấp:

~~~java
Blob blob = resultSet.getBlob("payload");
try {
    try (InputStream input = blob.getBinaryStream()) {
        input.transferTo(destination);
    }
} finally {
    blob.free();
}
~~~

Ví dụ giả định Blob không null. Cũng cần giữ ResultSet và Connection mở trong thời gian đọc nếu driver yêu cầu. Với SQLXML, Array và Struct, xem contract của driver về free/cleanup.

### Không giữ LOB stream sau khi đóng ResultSet

Một stream từ ResultSet có thể không còn hợp lệ sau khi ResultSet/Statement/Connection đóng. Không đưa stream đó vào queue bất đồng bộ rồi đóng cursor ngay. Nếu cần xử lý async, copy sang file/bounded staging hoặc dùng một thiết kế có ownership chuyển giao tường minh.

## 11. Tránh giữ Connection khi downstream xử lý chậm

Streaming giảm việc materialize toàn bộ kết quả, nhưng có thể kéo dài thời gian giữ Connection. Nếu mỗi row được gửi qua HTTP, ghi file từ xa hoặc chờ message broker, connection pool slot sẽ bị chiếm trong toàn bộ thời gian downstream.

Ví dụ có rủi ro:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(SQL);
     ResultSet resultSet = statement.executeQuery()) {

    while (resultSet.next()) {
        sendToRemoteService(mapRow(resultSet));
    }
}
~~~

Nếu sendToRemoteService mất 100 ms mỗi row và query có 100.000 row, connection có thể bị giữ trong nhiều giờ. Các request khác sẽ chờ pool dù database query thực tế đã fetch nhanh.

### Xử lý theo page/chunk

Một cách cân bằng là lấy một page nhỏ, đóng ResultSet/Statement/Connection, rồi xử lý page bên ngoài:

~~~java
long lastSeenId = 0;
boolean more = true;

while (more) {
    List<Customer> page = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id, name FROM customer " +
                 "WHERE id > ? ORDER BY id")) {

        statement.setLong(1, lastSeenId);
        statement.setMaxRows(500);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                Customer customer = new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name")
                );
                page.add(customer);
                lastSeenId = customer.getId();
            }
        }
    }

    more = !page.isEmpty();

    for (Customer customer : page) {
        sendToRemoteService(customer);
    }
}
~~~

Ví dụ dùng keyset pagination theo ID tăng dần và setMaxRows để giới hạn số hàng JDBC trả về. Nó giả định ID là khóa duy nhất, có thứ tự ổn định và giá trị ban đầu 0 nhỏ hơn mọi ID cần quét. Trong production, ưu tiên LIMIT/FETCH FIRST theo dialect để database giới hạn page ngay ở tầng SQL; setMaxRows có thể dùng như một giới hạn bổ sung. Nếu dữ liệu thay đổi trong lúc quét, cần xác định consistency contract, watermark hoặc snapshot strategy phù hợp.

Page size 500 là minh họa. Page quá lớn tăng heap; page quá nhỏ tăng query round trip và overhead connection acquisition.

### Keyset pagination và offset pagination

Keyset pagination dùng giá trị khóa cuối cùng của page trước để lấy phần tiếp theo:

~~~sql
SELECT id, name
FROM customer
WHERE id > ?
ORDER BY id
LIMIT ?
~~~

Cú pháp LIMIT phụ thuộc database; có thể dùng FETCH FIRST hoặc cú pháp tương ứng. Điều kiện và ORDER BY cần dùng khóa có index phù hợp.

Offset pagination:

~~~sql
SELECT id, name
FROM customer
ORDER BY id
OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
~~~

Cú pháp này không được mọi database hỗ trợ giống nhau. Offset lớn có thể khiến database phải bỏ qua nhiều hàng và hiệu năng giảm. Keyset thường hiệu quả hơn cho quét tiến dần trên khóa có index, nhưng không phù hợp mọi sort/filter.

## 12. Transaction và cursor lifetime

Một số driver chỉ dùng server-side cursor khi transaction đang mở. Khi đó, ResultSet có thể phụ thuộc vào transaction và connection không thể trả về pool trước khi cursor kết thúc.

Transaction dài có thể:

- Giữ connection pool slot.
- Giữ snapshot database lâu.
- Làm vacuum/cleanup chậm tùy database.
- Giữ lock nếu query/transaction có lock.
- Tăng replication lag hoặc undo/version retention tùy engine.
- Làm deploy/shutdown khó drain.

Không mở transaction lâu chỉ để giữ một cursor trong khi application chờ người dùng hoặc downstream chậm.

### Auto-commit và cursor

Auto-commit mặc định thường true. Với một số driver, server-side cursor fetch yêu cầu autoCommit=false; với driver khác, semantics khác. Kiểm tra tài liệu driver.

Nếu cần transaction cho cursor, giữ scope ngắn nhất có thể, đặt query timeout/deadline và bảo đảm commit/rollback sau khi ResultSet đóng.

### Cursor holdability

JDBC có holdability như CLOSE_CURSORS_AT_COMMIT và HOLD_CURSORS_OVER_COMMIT. Khả năng hỗ trợ tùy driver/database. Không dựa vào cursor sống qua commit nếu ứng dụng không chủ động kiểm tra holdability và contract.

Đối với đa số truy vấn streaming, đóng ResultSet trước commit là lifecycle dễ hiểu và ít bất ngờ hơn.

## 13. Query timeout, cancellation và fetch đang diễn ra

Statement.setQueryTimeout(seconds) cho phép đặt thời gian chờ thực thi statement theo hỗ trợ driver. Khi timeout, driver cố gắng hủy statement và có thể ném SQLTimeoutException hoặc SQLException phù hợp.

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.setQueryTimeout(20);
    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Query timeout không phải deadline tổng của toàn bộ công việc application. Mapping từng row, ghi file hoặc gọi service khác có thể tiếp tục sau khi database execution đã hoàn tất hoặc timeout API không còn áp dụng. Dùng deadline nghiệp vụ riêng cho toàn bộ operation.

### Statement.cancel()

Statement.cancel() cho phép thread khác yêu cầu hủy statement đang thực thi nếu driver và database hỗ trợ. Đây là cơ chế hợp tác; không bảo đảm server dừng ngay hoặc mọi resource được giải phóng ngay tại thời điểm gọi.

Sau cancellation:

- Ngừng đọc ResultSet theo flow đã bị hủy.
- Đóng ResultSet và Statement trong owner scope.
- Xử lý transaction ở trạng thái phù hợp; có thể cần rollback.
- Không trả Connection về pool nếu connection/transaction còn ở trạng thái lỗi mà pool chưa cleanup.
- Để pool/driver đánh dấu connection không hợp lệ nếu protocol bị hỏng.

Không đóng Connection từ một thread khác chỉ để cố ngắt query nếu connection do transaction manager hoặc một operation khác quản lý. Dùng cancellation API và timeout theo hợp đồng driver.

### Interrupt không tự hủy JDBC query

Thread bị interrupt không bảo đảm mọi JDBC driver sẽ dừng query. Một số driver có thể phản ứng, một số không. Dùng query timeout, Statement.cancel() hoặc network timeout theo hỗ trợ của driver/database và vẫn đóng resource đúng scope.

## 14. Không chia sẻ ResultSet giữa nhiều thread

ResultSet và Statement thường không được thiết kế để nhiều thread đọc/đóng đồng thời. Không submit ResultSet vào executor rồi để thread khác gọi next() trong khi owner tiếp tục fetch.

Một số vấn đề có thể xảy ra:

- Cursor position bị thay đổi ngoài dự kiến.
- Driver internal state không thread-safe.
- ResultSet bị đóng khi Statement re-execute hoặc Connection đóng.
- Cancellation và close race.
- Connection pool lease bị giữ bởi worker không còn được theo dõi.

Nếu cần xử lý song song, đọc và map từng page thành immutable object rồi dispatch page cho worker. Parent chỉ đóng resource sau khi đọc xong; worker xử lý dữ liệu đã tách khỏi JDBC resource.

### Không chạy truy vấn phụ trên cùng connection khi cursor mở

Một số driver/database không hỗ trợ một active result set cùng lúc trên một connection. Ngay cả khi hỗ trợ nhiều result set, việc chạy query phụ có thể làm cursor hiện tại bị buffer hoặc đóng.

Nếu row processing cần query khác, cân nhắc:

- Join dữ liệu trong SQL.
- Batch fetch dữ liệu liên quan theo page.
- Dùng một connection khác với concurrency budget rõ ràng.
- Materialize key/value nhỏ trước khi đóng cursor.

Không mở thêm connection cho mỗi row; điều đó có thể tạo connection storm và làm cạn pool.

## 15. Statement batching khác streaming ResultSet

Batch update dùng addBatch()/executeBatch() để gửi nhiều lệnh ghi theo nhóm. Đây là cơ chế khác với fetch size của ResultSet.

- Fetch size ảnh hưởng việc đọc kết quả.
- Batch size ảnh hưởng số lệnh ghi trong một lần executeBatch.
- Transaction boundary quyết định nhóm lệnh được commit/rollback cùng nhau.

Không dùng batch size để suy luận số row ResultSet đang được buffer. Khi vừa đọc vừa ghi, cần xem driver có cho phép thao tác ghi trên cùng connection trong khi ResultSet còn mở không.

## 16. Lỗi thường gặp và hậu quả

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Không đóng ResultSet | Cursor và buffer có thể bị giữ | try-with-resources |
| Chỉ đóng Connection ở cuối | Cursor giữ lâu hơn cần thiết | Đóng ResultSet và Statement tại scope |
| Trả ResultSet ra ngoài method | Caller nhận cursor đã mất owner | Trả DTO/page hoặc callback có scope |
| Re-execute Statement khi ResultSet còn dùng | ResultSet trước có thể bị đóng | Dùng Statement riêng hoặc đóng trước |
| Dùng fetch size như row limit | Query vẫn có thể trả rất nhiều hàng | setMaxRows hoặc SQL limit |
| Giả định fetch size luôn streaming | Driver có thể buffer toàn bộ | Xác minh driver mode |
| Fetch size quá lớn | Driver buffer và heap tăng | Benchmark theo row width/concurrency |
| Fetch size quá nhỏ | Round trip tăng và cursor giữ lâu | Đo network RTT và throughput |
| Gửi HTTP khi cursor đang mở | Connection pool slot bị giữ lâu | Page/chunk rồi xử lý ngoài DB scope |
| Lấy BLOB thành byte[] lớn | Heap tăng đột biến | getBinaryStream và cleanup |
| Không đóng LOB stream | Giữ tài nguyên driver/native | Đóng stream và free LOB khi cần |
| Nuốt lỗi close | Che dấu connection/driver bất thường | Giữ suppressed exception |
| Cancel nhưng không cleanup | Cursor/transaction vẫn tồn tại | Đóng ResultSet/Statement và xử lý rollback |
| Dùng ResultSet trên nhiều thread | Race và driver state lỗi | Map sang DTO rồi dispatch |
| Mở transaction quá lâu | Giữ pool slot/snapshot/lock | Giới hạn scope hoặc pagination |
| Đóng Connection do framework quản lý | Hỏng transaction scope | Tuân thủ ownership của transaction manager |

## 17. Metrics để phát hiện cursor và statement bị giữ lâu

Theo dõi ở application/pool:

- Connection active, idle, pending và maximum.
- Connection acquisition wait time.
- Connection checkout duration.
- Statement execution duration.
- ResultSet open duration.
- Số query đang streaming.
- Số ResultSet/Statement được mở và đóng nếu instrumentation hỗ trợ.
- Query timeout và cancellation count.
- Connection leak detection event.
- Pool eviction/validation failure.
- Rows fetched và bytes fetched.
- Thời gian xử lý từng page.
- Thời gian downstream xử lý sau khi fetch.

Theo dõi ở database:

- Active sessions.
- Running query duration.
- Open cursor hoặc server-side portal count nếu database expose.
- Transaction age.
- Idle-in-transaction sessions.
- Lock wait và blocked session.
- Temp file/spill và query plan.
- Network bytes và fetch round trip.

Không dùng query text đầy đủ, customer ID hoặc bind parameter nhạy cảm làm metric label. Dùng query fingerprint, repository/method hoặc operation name ổn định.

### Phân biệt query chậm và consumer chậm

Nếu executeQuery() nhanh nhưng ResultSet open duration dài, có thể application đọc chậm, downstream block hoặc fetch nhiều batch qua network.

Nếu database query duration dài trước khi row đầu tiên về, bottleneck có thể ở query plan, lock wait hoặc database execution.

Đo riêng:

1. Connection acquisition.
2. Execute đến row đầu tiên.
3. Thời gian fetch/consume các row.
4. Thời gian mapping/processing.
5. Thời gian đóng cursor và trả connection.

Sự phân tách này giúp tìm đúng nơi đang giữ connection.

## 18. Quy trình điều tra connection pool bị cạn do truy vấn streaming

Khi pool active chạm maximum và request khác chờ connection:

1. Xem connection checkout duration và pool pending count.
2. Tìm query đang mở lâu và transaction age.
3. Kiểm tra ResultSet/Statement có được đóng trong mọi đường lỗi không.
4. Kiểm tra code có trả ResultSet/LOB stream ra khỏi scope không.
5. Xác minh driver có buffer toàn bộ hay dùng server-side cursor.
6. Xem fetch size và row width.
7. Kiểm tra application có gọi HTTP/file I/O khi ResultSet còn mở không.
8. Xem downstream callback/worker có bị block không.
9. Kiểm tra cancellation và query timeout có thực sự cleanup cursor không.
10. So sánh streaming với keyset pagination hoặc batch.
11. Kiểm thử lại connection checkout duration và pool wait.
12. Chỉ tăng pool size khi database capacity và query workload cho phép.

Tăng pool size có thể làm database chịu thêm concurrency và khiến query chậm hơn. Trước khi tăng, xác định connection bị giữ vì công việc cần thiết hay vì lifecycle sai.

## 19. Kiểm thử cleanup của ResultSet và Statement

Một bộ kiểm thử nên có:

- Truy vấn trả về 0 hàng.
- Truy vấn trả về một hàng.
- Truy vấn trả về nhiều page.
- Exception khi mapping hàng ở giữa ResultSet.
- Caller break/return sớm.
- Query timeout.
- Statement.cancel() trong lúc query chạy.
- Lỗi network khi fetch batch tiếp theo.
- Lỗi khi đóng ResultSet hoặc Statement nếu test driver hỗ trợ.
- BLOB/CLOB lớn và lỗi khi copy.
- Downstream chậm trong khi đọc page.
- Transaction rollback sau exception.
- Connection được trả về pool sau khi scope kết thúc.
- Pool shutdown trong khi operation đang chạy.

Kiểm tra không chỉ kết quả đúng mà cả resource state:

- Pool active count trở về baseline sau operation.
- Pending request không tăng không giới hạn.
- Connection không ở trạng thái broken/dirty.
- Server cursor/transaction được đóng hoặc kết thúc.
- Không có LOB stream còn mở.
- Exception chính và suppressed close exception được ghi nhận.

Tránh dựa vào GC để đóng resource trong test. Hãy xác minh close tường minh và số connection đang mượn.

## 20. Checklist code review

- [ ] Connection, Statement và ResultSet có owner rõ ràng.
- [ ] Resource được khai báo bằng try-with-resources.
- [ ] ResultSet đóng trước Statement và Connection.
- [ ] Không trả ResultSet hoặc LOB stream ra ngoài scope mà owner đã đóng.
- [ ] Không re-execute Statement khi ResultSet hiện tại còn cần.
- [ ] ResultSet forward-only/read-only khi phù hợp.
- [ ] Fetch size được chọn theo driver và workload.
- [ ] Không nhầm fetch size với max rows.
- [ ] Đã xác minh driver có thực sự streaming.
- [ ] LOB được đọc bằng stream khi kích thước lớn.
- [ ] Stream/Blob/Clob/SQLXML được cleanup theo contract.
- [ ] Không gọi network/file I/O chậm trong lúc giữ cursor nếu có thể tách.
- [ ] Transaction cursor được giữ ngắn nhất có thể.
- [ ] Query timeout và operation deadline được phân biệt.
- [ ] Cancellation đóng ResultSet/Statement và xử lý transaction.
- [ ] ResultSet không được chia sẻ giữa nhiều thread.
- [ ] Page/queue có giới hạn.
- [ ] Metrics đo connection checkout và ResultSet open duration.
- [ ] Đã kiểm thử exception, early exit, timeout và cancellation.

## Kết luận

ResultSet là cursor phụ thuộc vào Statement và Connection. Khi đọc theo luồng, cả ba thường phải sống trong suốt quá trình tiêu thụ dữ liệu. Try-with-resources giúp đóng theo thứ tự ResultSet, Statement, Connection và bảo đảm cleanup khi code kết thúc bằng exception, return hoặc break.

Fetch size chỉ là hint cho driver; nó không giới hạn số dòng và không bảo đảm mọi driver dùng server-side cursor. Xác minh chế độ fetch theo đúng database/driver. Với dữ liệu lớn, đọc BLOB/CLOB bằng stream, đóng LOB và ResultSet đúng scope, đồng thời tránh materialize toàn bộ payload vào heap.

Streaming có thể giảm memory nhưng kéo dài thời gian giữ connection và transaction. Không giữ cursor mở trong khi gọi service chậm hoặc chờ downstream nếu có thể đọc theo page rồi đóng resource trước khi xử lý. Theo dõi connection checkout duration, ResultSet open duration, query/fetch latency và pool pending để phát hiện cursor bị giữ lâu.

Mỗi ResultSet và Statement cần một owner, một điểm đóng rõ ràng và một deadline cho công việc sử dụng nó. Khi cleanup được bảo đảm trên mọi đường thành công, lỗi, timeout và cancellation, ứng dụng giảm nguy cơ cursor leak, pool exhaustion và áp lực tài nguyên database.

