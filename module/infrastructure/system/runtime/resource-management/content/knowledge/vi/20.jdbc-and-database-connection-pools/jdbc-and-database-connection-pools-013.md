# Đánh giá tác động của hủy request đến truy vấn đang chạy

## 1. Vì sao hủy request không đồng nghĩa truy vấn đã dừng?

Một request có thể bị hủy vì client đóng kết nối, người dùng rời trang, gateway hết thời gian chờ, ứng dụng vượt deadline hoặc tác vụ cha bị hủy. Nếu request đang chờ database, ứng dụng cần quyết định điều gì xảy ra với câu lệnh JDBC đang thực thi, transaction đang mở và connection được mượn từ pool.

Có một khác biệt quan trọng giữa ba sự kiện:

1. **Hủy request**: tầng HTTP hoặc tầng điều phối đánh dấu rằng kết quả không còn cần được trả về.
2. **Hủy câu lệnh**: driver được yêu cầu dừng câu lệnh SQL đang chạy trên database.
3. **Kết thúc transaction**: transaction được commit hoặc rollback và connection được đưa về trạng thái an toàn.

Ba sự kiện này có thể xảy ra ở các thời điểm khác nhau. Client ngừng chờ không tự động gửi lệnh hủy tới database. Một lời gọi **Future.cancel(true)** có thể phát tín hiệu interrupt tới thread, nhưng driver JDBC và database phải hỗ trợ đường hủy tương ứng thì câu lệnh mới thực sự dừng. Ngay cả khi **Statement.cancel()** được gọi thành công, ứng dụng vẫn cần chờ thao tác thực thi kết thúc, xử lý transaction và thu hồi connection đúng cách.

Nếu chỉ dừng thread xử lý request rồi trả connection về pool trong khi driver vẫn đang chạy truy vấn, request kế tiếp có thể nhận một connection còn bận hoặc ở trạng thái transaction không hợp lệ. Điều này gây lỗi khó tái hiện, rò rỉ connection, truy vấn chạy nền ngoài ý muốn hoặc dữ liệu được commit dù client nghĩ thao tác đã bị hủy.

Bài học này giải thích cách truyền tín hiệu hủy từ request tới JDBC, ý nghĩa và giới hạn của API timeout/cancel, cách xử lý transaction và connection pool, cùng các phép đo cần có để xác nhận truy vấn thực sự đã dừng.

## 2. Phân biệt các loại timeout và hủy

### 2.1. Deadline của request

Deadline là thời điểm muộn nhất mà ứng dụng còn chấp nhận hoàn thành request. Deadline nên được truyền qua các tầng thay vì mỗi tầng tự đặt lại một khoảng thời gian mới.

Ví dụ, nếu request còn 800 ms, tầng lấy connection, tầng thực thi SQL và tầng gọi dịch vụ khác phải cùng tiêu thụ ngân sách 800 ms đó. Nếu mỗi tầng lại đặt timeout 800 ms từ lúc bắt đầu, tổng thời gian có thể vượt xa giới hạn ban đầu.

Deadline ở tầng HTTP chỉ quyết định ứng dụng còn chờ kết quả trong bao lâu. Nó không tự động dừng SQL. Khi deadline hết hạn, tầng điều phối cần phát tín hiệu hủy tới công việc đang thực thi và tầng JDBC phải xử lý tín hiệu đó.

### 2.2. Timeout chờ lấy connection

DataSource.getConnection() có thể phải chờ pool cấp một connection. Khi pool đã hết connection khả dụng, request có thể nằm trong hàng đợi dù chưa có câu lệnh SQL nào được gửi.

Trong giai đoạn này chưa có Statement để gọi cancel(). Cần cấu hình connection acquisition timeout của pool, giới hạn số request được phép chờ và kiểm tra deadline trước khi tiếp tục. Không nên để số request chờ connection tăng không giới hạn.

Virtual thread giúp nhiều tác vụ chờ I/O mà không chiếm một platform thread cho từng tác vụ, nhưng chúng vẫn giữ trạng thái request, tham chiếu object và có thể tiếp tục tích lũy trong hàng đợi. Vì vậy, vẫn cần giới hạn tải và thời gian chờ.

### 2.3. Query timeout của JDBC

Statement.setQueryTimeout(int seconds) đặt thời gian driver chờ câu lệnh thực thi. Giá trị 0 nghĩa là không đặt giới hạn thời gian theo API này. Khi timeout hết hạn, JDBC quy định driver ít nhất phải thử hủy câu lệnh đang chạy; ứng dụng thường nhận một SQLException hoặc một lớp con như SQLTimeoutException, tùy driver và tình huống.

Ví dụ:

    try (PreparedStatement statement =
             connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(3);
        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                consume(resultSet);
            }
        }
    }

Query timeout hữu ích để giới hạn thời gian thực thi của một câu lệnh, nhưng cần hiểu các giới hạn:

- Đơn vị của API là giây, không biểu diễn chính xác deadline dưới một giây.
- Driver có thể triển khai cơ chế hủy khác nhau.
- Timeout có thể được phát hiện ở client trong khi database vẫn đang xử lý tín hiệu hủy.
- Một số công việc có thể hoàn tất ngay trước khi tín hiệu hủy tới nơi.
- Query timeout không thay thế timeout lấy connection, timeout mạng hay deadline toàn request.
- Cần kiểm tra tài liệu driver và thử nghiệm với đúng phiên bản database đang sử dụng.

Không nên xem setQueryTimeout như một cam kết rằng database chắc chắn đã ngừng sử dụng CPU hoặc khóa ngay tại thời điểm hết số giây cấu hình.

### 2.4. Hủy câu lệnh bằng Statement.cancel()

Statement.cancel() yêu cầu driver hủy câu lệnh đang thực thi. JDBC cho phép phương thức này được gọi từ một thread khác với thread đang thực thi câu lệnh, nếu DBMS và driver hỗ trợ khả năng hủy tương ứng.

Ví dụ về ý tưởng:

    Statement activeStatement = currentOperation.getStatement();

    if (activeStatement != null) {
        try {
            activeStatement.cancel();
        } catch (SQLException cancelFailure) {
            recordCancelFailure(cancelFailure);
        }
    }

cancel() là tín hiệu điều khiển tới driver. Kết quả của lời gọi này không phải bằng chứng độc lập rằng truy vấn đã hoàn toàn kết thúc trên server. Ứng dụng cần quan sát kết quả của lời gọi execute, xử lý exception nếu có và chỉ giải phóng connection sau khi đường thực thi đã kết thúc.

Không gọi cancel() trên một Statement đã được tái sử dụng cho thao tác khác. Thiết kế an toàn thường tạo Statement theo từng thao tác, lưu tham chiếu tới Statement đang chạy và xóa tham chiếu ngay khi thao tác kết thúc.

### 2.5. Network timeout và socket timeout

Connection.setNetworkTimeout(Executor, int milliseconds) cấu hình thời gian tối đa connection chờ database phản hồi một yêu cầu mạng theo hỗ trợ của driver. Đây là timeout ở cấp connection, khác với giới hạn thời gian thực thi SQL.

Khi network timeout xảy ra, connection có thể bị đánh dấu đóng hoặc không còn sử dụng được theo hợp đồng JDBC/driver. Không được giả định rằng connection vẫn an toàn để đưa trở lại pool. Cần làm theo tài liệu driver và cơ chế loại bỏ connection hỏng của pool.

Socket timeout do driver hoặc cấu hình kết nối cung cấp cũng thường xử lý việc đọc/ghi mạng bị treo. Nó không tương đương với lệnh hủy SQL có chủ đích. Mất kết nối client không đảm bảo server đã ngừng câu lệnh; server có thể tiếp tục cho đến khi phát hiện kết nối đứt hoặc một giới hạn phía server được kích hoạt.

### 2.6. Timeout phía database

Database thường cung cấp cấu hình giới hạn thời gian câu lệnh, thời gian chờ khóa hoặc thời gian transaction. Các giới hạn phía server có ích vì database có thể tự chấm dứt công việc ngay cả khi client không còn nhận được phản hồi.

Tên và phạm vi cấu hình khác nhau theo hệ quản trị. Ví dụ, một hệ thống có thể phân biệt statement timeout với lock timeout; hệ thống khác có thể cấu hình giới hạn theo session hoặc transaction. Cần chọn đúng cơ chế và kiểm tra ảnh hưởng lên các câu lệnh khác trên cùng session.

Không dùng một con số timeout duy nhất cho mọi tầng. Nên thiết kế một ngân sách deadline nhất quán, có giới hạn ở phía ứng dụng và phía database.

## 3. Luồng hủy từ request đến database

Một luồng xử lý có thể được hình dung như sau:

    Client
      |
      | gửi request
      v
    HTTP handler
      |
      | tạo operation + deadline
      v
    JDBC worker
      |
      | lấy connection từ pool
      v
    Connection
      |
      | tạo PreparedStatement
      v
    Database
      |
      | đang thực thi SQL
      |
      +---- request bị hủy / deadline hết hạn
                    |
                    v
              Cancellation signal
                    |
                    v
              Statement.cancel()
                    |
                    v
              Driver gửi tín hiệu hủy
                    |
                    v
              execute() kết thúc hoặc ném SQLException
                    |
                    v
              rollback nếu transaction cần hủy
                    |
                    v
              đóng ResultSet / Statement
                    |
                    v
              trả connection sạch về pool
                    |
                    v
              ghi nhận kết quả hủy và metric

Các bước có thể chồng lấn trong thực tế, nhưng quyền sở hữu connection phải rõ ràng. Tại một thời điểm, một luồng xử lý chịu trách nhiệm kết thúc câu lệnh, hoàn tất transaction và trả connection. Callback hủy chỉ gửi tín hiệu tới Statement đang chạy và cập nhật trạng thái hủy; nó không tự ý chạy một truy vấn khác trên connection đó.

Một số framework có thể tự động truyền cancellation signal cho tác vụ con hoặc cung cấp callback khi client ngắt kết nối. Một số framework khác không làm việc này với JDBC đồng bộ. Phải xác minh hành vi cụ thể của framework và driver; không suy luận rằng client đóng socket là database query cũng đã bị hủy.

## 4. Quản lý Statement đang chạy và xử lý race condition

### 4.1. Mỗi thao tác cần một trạng thái hủy riêng

Không nên dùng một biến toàn cục kiểu currentStatement cho toàn bộ ứng dụng. Nhiều request đồng thời có thể ghi đè tham chiếu của nhau, khiến thao tác hủy request A lại hủy câu lệnh của request B.

Tạo một đối tượng điều khiển theo từng request hoặc từng thao tác database. Đối tượng đó có thể giữ:

- Cờ cho biết cancellation đã được yêu cầu.
- Tham chiếu tới Statement hiện đang thực thi.
- Deadline và mã định danh thao tác.
- Thông tin lỗi khi gửi tín hiệu hủy.
- Trạng thái kết thúc để tránh xử lý cleanup hai lần.

Ví dụ minh họa:

    final class JdbcOperationControl {
        private final AtomicBoolean cancelRequested =
            new AtomicBoolean(false);

        private final AtomicReference<Statement> activeStatement =
            new AtomicReference<>();

        void publish(Statement statement) {
            if (cancelRequested.get()) {
                throw new CancellationException();
            }

            activeStatement.set(statement);

            // Kiểm tra lại để bắt cancellation đến trong lúc đăng ký.
            if (cancelRequested.get()) {
                activeStatement.compareAndSet(statement, null);
                throw new CancellationException();
            }
        }

        void clear(Statement statement) {
            activeStatement.compareAndSet(statement, null);
        }

        void cancel() {
            cancelRequested.set(true);

            Statement statement = activeStatement.get();
            if (statement == null) {
                return;
            }

            try {
                statement.cancel();
            } catch (SQLException failure) {
                recordCancelFailure(failure);
            }
        }

        boolean isCancelRequested() {
            return cancelRequested.get();
        }
    }

Đây là khung minh họa; recordCancelFailure cần được triển khai bằng logger/metrics của ứng dụng. Đối tượng control phải thuộc riêng một operation và không được tái sử dụng cho request khác.

Cách công bố Statement rồi kiểm tra lại cờ hủy xử lý tình huống cancellation tới trước hoặc trong lúc đăng ký Statement. Nếu cancellation tới sau khi Statement đã được công bố, callback có thể đọc tham chiếu và gọi cancel(). Worker kiểm tra cờ ngay trước khi gọi execute và xóa tham chiếu trong finally. Vẫn có một khoảng đua rất nhỏ giữa lần kiểm tra cuối và lúc driver thực sự bắt đầu execute; nếu cancel tới đúng khoảng này, driver có thể nhận tín hiệu trước khi câu lệnh bắt đầu. Không có API JDBC chung để ghép nguyên tử hai sự kiện đó, vì vậy cần kiểm thử driver thực tế và dùng timeout phía database làm giới hạn dự phòng.

### 4.2. Ví dụ thực thi có transaction và cleanup

Ví dụ dưới đây minh họa quyền sở hữu connection nằm ở worker. Callback hủy chỉ gọi Statement.cancel(); rollback được thực hiện sau khi lời gọi thực thi SQL thoát ra.

    void updateOrder(
            DataSource dataSource,
            JdbcOperationControl control,
            long orderId) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement statement =
                         connection.prepareStatement(
                             "UPDATE orders SET status = ? WHERE id = ?")) {

                    try {
                        statement.setString(1, "PROCESSING");
                        statement.setLong(2, orderId);
                        control.publish(statement);
                        if (control.isCancelRequested()) {
                            throw new CancellationException(
                                "Request cancelled before execute");
                        }
                        statement.executeUpdate();
                    } finally {
                        control.clear(statement);
                    }
                }

                if (control.isCancelRequested()) {
                    throw new CancellationException(
                        "Request cancelled before commit");
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                    recordRollbackFailure(rollbackFailure);
                }
                throw failure;
            }
        }
    }

Trong ví dụ:

- try-with-resources đóng Statement và Connection khi phạm vi xử lý kết thúc.
- control.clear luôn chạy, kể cả khi execute ném exception.
- Callback hủy không gọi rollback đồng thời với execute.
- Worker rollback transaction nếu thao tác thất bại hoặc bị hủy trước commit.
- Connection chỉ được đóng sau khi câu lệnh đã rời khỏi vùng thực thi và cleanup transaction đã được thử.

Ví dụ này là khung minh họa cho một thao tác cập nhật đơn giản. Mã production cần bổ sung binding tham số, logging, xử lý cancellation theo framework, phân loại exception và chính sách khi rollback thất bại.

Kiểm tra cờ hủy ngay trước commit giúp giảm khả năng commit sau khi nhận cancellation. Tuy nhiên, vẫn tồn tại race giữa lần kiểm tra cuối và lệnh commit. Nếu cancellation đến đúng lúc commit đang diễn ra, client có thể không biết chắc transaction đã commit hay chưa. Không thể giải quyết sự không chắc chắn đó chỉ bằng một AtomicBoolean.

### 4.3. Không đóng Connection từ callback hủy một cách tùy tiện

Connection JDBC thường được sở hữu bởi một thao tác trong suốt vòng đời transaction. Nhiều driver không hỗ trợ nhiều lệnh SQL đồng thời trên cùng connection. Vì vậy callback hủy không nên tự chạy rollback(), commit(), truy vấn khác hoặc đóng connection trong lúc worker còn thực thi.

Connection.close() trên connection lấy từ pool thường chỉ trả proxy về pool, không nhất thiết đóng socket vật lý. Nếu gọi close từ thread khác trong lúc query đang chạy, hành vi còn phụ thuộc pool và driver; connection có thể bị tái sử dụng quá sớm hoặc chuyển sang trạng thái không xác định.

Nếu connection bị lỗi hoặc không thể khôi phục sau khi hủy, hãy dùng API loại bỏ/evict connection của pool đang dùng. Chỉ dùng Connection.abort(Executor) khi driver và pool hướng dẫn rõ cách tích hợp. Không giả định abort trên proxy pool luôn tương đương với việc pool loại bỏ connection vật lý khỏi danh sách.

## 5. Hủy truy vấn và trạng thái transaction

### 5.1. Cancel không phải rollback

Statement.cancel() yêu cầu dừng câu lệnh đang chạy. Nó không có nghĩa là transaction đã rollback.

Với autoCommit=false, transaction vẫn cần được kết thúc rõ ràng. Sau lỗi do hủy, database có thể đặt transaction vào trạng thái chỉ cho phép rollback; hành vi chính xác phụ thuộc hệ quản trị và loại lỗi. Worker nên rollback trước khi connection được trả về pool.

Với autoCommit=true, câu lệnh có thể đã commit trước khi tín hiệu hủy tới database. Nếu client chỉ nhận timeout hoặc mất kết nối, ứng dụng có thể không biết kết quả cuối cùng. Hủy sau khi commit không thể đảo ngược dữ liệu đã commit.

### 5.2. Rollback phải xảy ra sau khi câu lệnh kết thúc

Một trình tự an toàn thường là:

1. Gửi Statement.cancel() khi câu lệnh đang chạy.
2. Chờ lời gọi execute kết thúc hoặc trả exception.
3. Đóng ResultSet và Statement.
4. Nếu transaction chưa commit và thao tác phải bị hủy, gọi rollback trên worker sở hữu connection.
5. Nếu rollback thất bại hoặc trạng thái connection không xác định, đánh dấu connection cần loại bỏ theo API pool.
6. Chỉ sau đó mới trả connection về pool.

Không dùng rollback đồng thời như một lệnh hủy thứ hai trên cùng connection nếu driver/database không hỗ trợ mô hình đó. Nhiều JDBC driver không thiết kế để một connection xử lý nhiều lệnh độc lập cùng lúc.

### 5.3. Tác động tới dữ liệu và retry

Nếu request ghi dữ liệu, timeout không chứng minh rằng thay đổi chưa được commit. Ví dụ:

- Database đã thực hiện UPDATE và commit.
- Phản hồi commit bị mất trên mạng.
- Ứng dụng hết deadline và báo request thất bại.
- Client thử gửi lại cùng thao tác.

Nếu lần gửi lại không idempotent, dữ liệu có thể bị cập nhật hai lần hoặc tạo bản ghi trùng. Với thao tác ghi quan trọng, nên dùng idempotency key, mã operation duy nhất, ràng buộc unique hoặc quy trình tra cứu trạng thái để xác định kết quả trước khi retry.

Retry phải dựa trên loại lỗi và tính chất câu lệnh. Không retry vô điều kiện mọi SQLException, SQLTimeoutException hoặc lỗi kết nối. Một số lỗi là kết quả chắc chắn của việc hủy; một số lỗi chỉ cho biết client không nhận được kết quả cuối cùng.

### 5.4. Câu lệnh nhiều bước và tính nguyên tử

Một transaction có thể chứa nhiều câu lệnh. Nếu request bị hủy sau câu lệnh thứ ba trong chuỗi năm câu lệnh, ứng dụng phải rollback toàn transaction nếu nghiệp vụ yêu cầu tất cả hoặc không có gì. Nếu đã chia thành nhiều transaction nhỏ và một phần trước đó đã commit, hủy request không tự hoàn tác các phần đã commit.

Thiết kế ranh giới transaction theo nghiệp vụ. Không giữ transaction mở trong khi chờ một tác vụ ngoài database nếu không cần thiết, vì việc đó giữ connection, lock và trạng thái transaction lâu hơn.

## 6. Đặc thù khi dùng connection pool

### 6.1. Connection phải được trả về trong trạng thái sạch

Connection pool tái sử dụng connection vật lý giữa nhiều request. Do đó, cleanup sau cancellation có tác động trực tiếp tới request tiếp theo.

Trước khi connection được trả về pool, cần bảo đảm:

- Không còn câu lệnh đang thực thi trên connection.
- ResultSet và Statement đã đóng.
- Transaction đã commit hoặc rollback theo đúng nghiệp vụ.
- Các trạng thái như auto-commit, read-only, isolation level, schema và network timeout được khôi phục theo chính sách pool.
- Connection không bị đánh dấu hỏng hoặc đang ở trạng thái không xác định.
- Không còn callback nào có thể gọi cancel trên Statement đã kết thúc hoặc đã được tái sử dụng.

Pool thường có cơ chế reset một số thuộc tính khi connection được trả về. Tuy nhiên, không nên giả định pool có thể khôi phục mọi trạng thái riêng của driver hoặc mọi lỗi protocol. Cần kiểm tra tài liệu pool và cấu hình validation/eviction.

### 6.2. Không trả connection về pool khi query còn chạy

Đây là lỗi vòng đời nghiêm trọng:

    // Mẫu nguy hiểm: Future bị hủy nhưng JDBC worker có thể vẫn chạy.
    Future<?> future = executor.submit(() -> runJdbcQuery());
    future.cancel(true);

    // Nếu code cleanup trả connection về pool tại đây,
    // worker có thể vẫn đang dùng connection.

Future.cancel(true) yêu cầu interrupt thread thực thi nếu tác vụ đang chạy. Nó không đảm bảo driver đã hủy SQL và không đảm bảo worker đã kết thúc. Chỉ khi worker thực sự rời khỏi đoạn JDBC và hoàn tất cleanup mới được trả connection.

Nếu API điều phối cần kết thúc response sớm, có thể tách vòng đời response khỏi vòng đời cleanup. Request không còn chờ kết quả, nhưng operation database vẫn phải được quản lý cho đến khi hoàn tất hủy hoặc được xác định là không thể khôi phục. Theo dõi số operation đang cleanup để tránh âm thầm tích lũy tác vụ nền.

### 6.3. Khi nào cần evict connection?

Có thể cần loại bỏ connection nếu:

- Network timeout hoặc lỗi protocol khiến driver đánh dấu connection không còn hợp lệ.
- Lệnh cancel thất bại và không thể xác nhận trạng thái connection.
- Rollback thất bại.
- Driver báo connection đã đóng hoặc session bị mất.
- Kiểm tra trạng thái sau lỗi cho thấy transaction hoặc session không thể reset an toàn.

Không evict mọi connection chỉ vì một câu lệnh bị cancel nếu driver và pool xác nhận connection vẫn khỏe. Evict quá nhiều connection làm pool phải tạo lại socket, tăng tải database và có thể gây cơn bão kết nối.

Dùng đúng API của pool để đánh dấu connection hỏng. Không chỉ ghi log rồi tiếp tục trả connection về pool.

### 6.4. Hủy khi đang chờ pool

Nếu request bị hủy trước khi nhận được connection, không có Statement để cancel. Cần xử lý ở tầng pool:

- Cấu hình acquisition timeout ngắn hơn hoặc bằng deadline còn lại.
- Kiểm tra cancellation trước khi gọi lấy connection.
- Nếu pool có API lấy connection có thể hủy, tích hợp API đó.
- Giới hạn số request được phép chờ pool.
- Ghi nhận thời gian chờ và số waiter.

Một virtual thread chờ pool có thể rẻ hơn một platform thread bị chặn, nhưng hàng chục nghìn virtual thread vẫn có thể giữ request body, context và dữ liệu khác. Virtual thread không thay thế admission control.

## 7. Interrupt, Future.cancel và virtual thread

### 7.1. Interrupt không phải API hủy SQL

Thread.interrupt() là cơ chế báo hiệu hủy ở cấp thread. Một số thao tác blocking trong JDK phản ứng với interrupt bằng cách kết thúc chờ hoặc ném InterruptedException. Tuy nhiên, JDBC driver có thể dùng socket, native call hoặc cơ chế nội bộ riêng. Mức hỗ trợ interrupt khác nhau giữa driver và phiên bản.

Vì vậy:

- Không kết luận rằng interrupt đã dừng SQL chỉ vì Future chuyển sang trạng thái cancelled.
- Kiểm tra driver có tài liệu về interrupt/cancellation hay không.
- Dùng Statement.cancel() hoặc query timeout khi cần hủy câu lệnh theo API JDBC.
- Xử lý interrupt status đúng cách; nếu bắt InterruptedException và không thể truyền tiếp, thường cần khôi phục trạng thái bằng Thread.currentThread().interrupt().
- Vẫn chờ cleanup hoàn tất trước khi trả connection về pool.

CompletableFuture.cancel() cũng không phải cơ chế dừng database query một cách độc lập. Việc hoàn thành future ở trạng thái cancelled không tự chứng minh công việc JDBC bên dưới đã kết thúc.

### 7.2. Virtual thread không làm biến mất vấn đề hủy

Virtual thread giúp mô hình một request một thread dễ triển khai hơn, nhưng cancellation vẫn cần được truyền rõ ràng. Khi virtual thread đang chờ JDBC, hành vi khi interrupt phụ thuộc driver và cách driver thực hiện I/O.

Ngoài ra, request bị hủy không nhất thiết làm virtual thread kết thúc ngay. Nếu driver không phản hồi với interrupt hoặc cancel, worker có thể tiếp tục chờ. Điều này ảnh hưởng tới:

- Số operation còn hoạt động sau khi client đã rời đi.
- Số connection vẫn bị chiếm trong pool.
- Thời gian giữ transaction và lock.
- Heap giữ lại bởi request context, Statement và dữ liệu kết quả.
- Khả năng phục vụ request mới.

Cần đo thời gian từ lúc phát cancellation tới lúc execute kết thúc, không chỉ đếm số thread bị interrupt.

## 8. Thiết kế ngân sách timeout nhất quán

Một request thường đi qua nhiều giai đoạn: chờ pool, thực thi SQL, chờ lock, đọc ResultSet và gọi dịch vụ khác. Các giới hạn phải phù hợp với deadline tổng.

Ví dụ ngân sách request 2 giây:

| Giai đoạn | Ngân sách minh họa | Cơ chế |
|---|---:|---|
| Chờ connection | 200 ms | Acquisition timeout của pool |
| SQL và chờ lock | 1.200 ms | Query timeout và timeout phía database |
| Đọc kết quả / xử lý | 300 ms | Deadline còn lại, giới hạn kích thước kết quả |
| Dự phòng cleanup / phản hồi | 300 ms | Rollback, đóng tài nguyên, ghi log và trả response |

Các con số chỉ minh họa cách chia ngân sách. Cần đo latency thực tế và điều chỉnh theo nghiệp vụ. Query timeout JDBC dùng đơn vị giây nên không đủ chính xác cho mọi deadline mili giây; có thể kết hợp deadline ở ứng dụng với statement timeout phía database.

Một số quy tắc:

1. Lấy deadline một lần ở biên request và truyền deadline hoặc thời gian còn lại qua các tầng.
2. Không đặt lại toàn bộ timeout ở mỗi lần retry hoặc mỗi lần gọi dịch vụ con.
3. Acquisition timeout phải nằm trong ngân sách còn lại.
4. Query timeout không nên vượt quá thời gian còn lại của request nếu mục tiêu là không tiếp tục truy vấn sau deadline.
5. Có giới hạn phía database để bảo vệ hệ thống khi client mất kết nối hoặc ứng dụng không gửi được tín hiệu hủy.
6. Dành thời gian cho rollback và cleanup; đừng dùng hết ngân sách vào câu lệnh rồi bỏ qua trạng thái connection.
7. Với thao tác ghi có kết quả không chắc chắn, dùng idempotency và khả năng tra cứu trạng thái thay vì retry mù quáng.

Timeout quá ngắn có thể hủy truy vấn hợp lệ, làm tăng retry và tải database. Timeout quá dài làm connection và lock bị giữ lâu. Chọn timeout dựa trên phân phối latency, SLO, khả năng chịu tải của database và thời gian cleanup.

## 9. Quan sát và chẩn đoán hủy request

### 9.1. Những metric cần có

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Request | Số request bị client hủy, số deadline hết hạn | Xác định tần suất cancellation ở tầng ứng dụng |
| JDBC | Số lần gọi Statement.cancel, số cancel thành công/thất bại | Đánh giá driver có phản hồi với yêu cầu hủy |
| Query | Thời gian từ cancel signal đến execute kết thúc | Đo độ trễ hủy thực tế |
| Database | Query còn chạy sau khi request kết thúc, số session bị hủy | Xác minh server đã dừng công việc |
| Transaction | Số rollback, rollback lỗi, transaction sống lâu | Phát hiện trạng thái transaction bị bỏ lại |
| Pool | Active, idle, pending/waiters, acquisition timeout, eviction | Phát hiện connection bị giữ hoặc pool bị cạn |
| JVM | Số operation cleanup, thread/virtual thread đang chờ | Phát hiện công việc nền chưa kết thúc |
| Kết quả nghiệp vụ | Commit, rollback, outcome unknown, retry/idempotency conflict | Đánh giá tác động dữ liệu |

Không chỉ ghi một metric request_cancelled. Cần phân biệt request đã bị hủy, tín hiệu cancel đã được gửi, driver báo lỗi, execute đã kết thúc và connection đã được trả về pool. Đây là các trạng thái khác nhau.

### 9.2. Log có tương quan

Một log hữu ích nên có request ID, operation ID, query name hoặc fingerprint, database session ID nếu có, thời điểm hủy, lý do hủy, thời gian execute, trạng thái transaction và kết quả cleanup.

Không ghi trực tiếp tham số nhạy cảm hoặc toàn bộ SQL có dữ liệu cá nhân vào log. Dùng fingerprint hoặc tên truy vấn đã chuẩn hóa để đối chiếu giữa ứng dụng và database.

Ví dụ các mốc sự kiện:

    request.started
    jdbc.connection.acquired
    jdbc.statement.started
    request.cancel.requested
    jdbc.statement.cancel.sent
    jdbc.statement.finished
    jdbc.transaction.rolled_back
    jdbc.connection.returned
    request.cleanup.completed

Nếu có request.cancel.requested nhưng không có jdbc.statement.finished hoặc jdbc.connection.returned, cần điều tra operation còn chạy hay đang bị treo trong driver.

### 9.3. Dấu hiệu thường gặp

**Pool cạn sau nhiều request timeout**

Có thể worker vẫn đang chạy query sau khi HTTP request đã kết thúc, hoặc cleanup đang chờ driver. So sánh số active connection với số request còn sống, số operation cleanup và số query đang chạy ở database.

**Database vẫn có query sau khi client đã ngắt kết nối**

Có thể ứng dụng chưa gọi Statement.cancel, driver không hỗ trợ cancel trong trường hợp đó, tín hiệu cancel bị lỗi hoặc server chưa xử lý xong. Dùng session/query ID để xác minh và kiểm tra cấu hình timeout phía server.

**Rollback thất bại và connection bị trả lại pool**

Đây là lỗi vòng đời. Connection có thể giữ transaction hoặc trạng thái session không sạch. Cần xem log rollback, evict connection lỗi và kiểm tra pool có reset/validation đúng cách không.

**Nhiều SQLTimeoutException nhưng database vẫn bận**

Timeout phía client không đồng nghĩa server đã ngừng ngay. Đo khoảng thời gian hủy, xem query còn chạy và kiểm tra giới hạn phía server. Có thể query bị khóa, driver không gửi cancel kịp hoặc database đang hoàn tất thao tác cleanup.

**Request báo thất bại nhưng dữ liệu đã thay đổi**

Có thể commit đã xảy ra trước khi response bị mất. Không xử lý bằng cách retry tự động. Tra cứu trạng thái operation hoặc dùng idempotency key để xác định kết quả.

## 10. Kiểm thử cancellation có chủ đích

Kiểm thử chỉ với một query chạy nhanh không đủ để chứng minh cancellation hoạt động. Nên thử trên đúng phiên bản JDK, JDBC driver, database và connection pool đang triển khai.

Các kịch bản cần kiểm tra:

1. **Hủy trước khi lấy connection**: xác nhận request không tiếp tục chờ pool quá deadline.
2. **Hủy trong lúc chờ pool**: xác nhận waiter được giải phóng và pool không tăng pending vô hạn.
3. **Hủy khi SQL đang chạy lâu**: gọi Statement.cancel và xác nhận execute kết thúc.
4. **Query timeout**: đặt timeout ngắn và kiểm tra exception, thời gian dừng ở database và trạng thái connection.
5. **Hủy khi chờ lock**: xác nhận lock wait được giải phóng và transaction có thể rollback.
6. **Hủy ngay sau khi query hoàn tất**: kiểm tra race giữa execute, callback hủy và cleanup.
7. **Hủy trong lúc commit**: xác định ứng dụng xử lý outcome unknown và retry ra sao.
8. **Mất mạng trong lúc thực thi**: xác nhận connection lỗi được loại khỏi pool nếu không thể tái sử dụng.
9. **Hủy nhiều request đồng thời**: xác nhận control của request này không hủy Statement của request khác.
10. **Tải cao với virtual thread**: theo dõi số operation còn chạy, connection active, pool waiters và heap sau khi client hủy hàng loạt request.

Sau mỗi lần hủy, kiểm tra:

- Database không còn query ngoài ý muốn của operation đã hủy, sau khi hết thời gian xử lý tín hiệu.
- Transaction đã commit hoặc rollback theo đúng kết quả nghiệp vụ.
- Connection được trả về pool hoặc bị evict rõ ràng.
- Request tiếp theo mượn connection không gặp trạng thái transaction cũ.
- Số connection active và pending trở về mức bình thường.
- Không có callback trễ gọi cancel trên Statement của thao tác khác.
- Không có tác vụ cleanup bị tích lũy vô hạn.

Có thể tạo query thử nghiệm có thời gian chạy dài hoặc khóa một hàng trong môi trường test riêng. Tránh chạy thử nghiệm gây khóa hoặc tải nặng trên database production.

## 11. Các lỗi thiết kế cần tránh

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi Future.cancel(true) | JDBC query có thể vẫn chạy | Kết nối cancellation token với Statement.cancel và kiểm tra driver |
| Nghĩ client disconnect sẽ tự dừng SQL | Query tiếp tục dùng CPU, lock và connection | Truyền cancellation signal tường minh |
| Gọi cancel rồi trả connection ngay | Request khác có thể nhận connection còn bận | Chờ execute kết thúc và cleanup transaction |
| Rollback đồng thời với execute trên thread khác | Driver/database có thể gặp thao tác cạnh tranh trên cùng connection | Worker sở hữu connection thực hiện rollback sau execute |
| Dùng một Statement dùng chung cho nhiều request | Hủy nhầm truy vấn | Statement và control riêng cho từng operation |
| Bắt lỗi cancel rồi bỏ qua | Query có thể vẫn chạy mà không được quan sát | Ghi nhận lỗi, theo dõi query và áp dụng timeout phía server |
| Dùng network timeout như query timeout | Connection có thể bị đóng nhưng query server chưa dừng ngay | Phân biệt timeout mạng với statement timeout |
| Retry mọi lỗi timeout | Có thể thực thi thao tác ghi hai lần | Idempotency key và kiểm tra outcome |
| Đóng proxy connection để hủy query | Pool có thể xử lý khác với kỳ vọng | Dùng Statement.cancel và API evict của pool khi cần |
| Không kiểm tra trạng thái transaction | Connection bẩn được tái sử dụng | Rollback/reset/evict trước khi trả về pool |

## 12. Tình huống minh họa

Một API tạo đơn hàng có deadline 1,5 giây. Request lấy connection từ pool, chạy một câu lệnh kiểm tra tồn kho và sau đó cập nhật đơn hàng trong cùng transaction. Một số request bị gateway hủy khi database đang chờ khóa.

Một cách triển khai thiếu kiểm soát có thể làm như sau:

- Gateway hết thời gian chờ và đóng kết nối HTTP.
- Handler dừng chờ Future.
- JDBC worker vẫn đang chờ database.
- Ứng dụng trả connection về pool khi worker chưa thoát khỏi execute.
- Request khác mượn connection và gặp transaction hoặc câu lệnh cũ.
- Database tiếp tục giữ lock, làm các request tiếp theo chờ lâu hơn.

Vòng lặp này có thể làm pool cạn nhanh hơn dù request rate không tăng.

Thiết kế phù hợp hơn:

1. Gắn deadline 1,5 giây vào operation và tính thời gian còn lại khi chờ pool.
2. Dùng acquisition timeout ngắn hơn deadline còn lại.
3. Đặt giới hạn thời gian câu lệnh phù hợp và cấu hình giới hạn phía database cho statement/lock wait.
4. Khi request bị hủy, đánh dấu operation cancelled và gọi Statement.cancel nếu Statement đang chạy.
5. Để worker sở hữu connection chờ execute kết thúc, đóng Statement/ResultSet và rollback transaction nếu chưa commit.
6. Nếu cancel hoặc rollback làm connection không thể tin cậy, evict connection theo API của pool.
7. Chỉ trả connection về pool sau cleanup.
8. Với thao tác tạo đơn hàng, dùng order request ID/idempotency key để xử lý trường hợp commit đã xảy ra nhưng response không tới client.
9. Đo cancel latency, số query còn chạy sau cancellation, pool active/waiters và tỷ lệ outcome unknown.

Nếu truy vấn không dừng trong giới hạn dự kiến, cần xem driver, database và loại câu lệnh cụ thể. Có thể cần timeout phía server hoặc cơ chế hủy theo session của DBMS. Không tăng số connection pool để che giấu việc truy vấn không được hủy; làm vậy có thể chuyển nghẽn từ pool sang database.

## 13. Checklist trước khi triển khai

- [ ] Xác định framework phát hiện request cancellation bằng cách nào.
- [ ] Xác minh cancellation signal được truyền tới đúng operation JDBC.
- [ ] Dùng Statement/PreparedStatement riêng cho từng operation đang chạy.
- [ ] Kiểm tra driver hỗ trợ Statement.cancel và query timeout như thế nào.
- [ ] Đặt acquisition timeout cho connection pool.
- [ ] Đặt query timeout và timeout phía database phù hợp với deadline.
- [ ] Không nhầm interrupt hoặc Future cancellation với việc SQL đã dừng.
- [ ] Không chạy rollback hoặc truy vấn khác đồng thời trên connection đang thực thi.
- [ ] Chờ execute kết thúc trước khi đóng/trả connection.
- [ ] Rollback transaction bị hủy trước khi connection được tái sử dụng.
- [ ] Evict connection nếu cancel/rollback/network failure khiến trạng thái không đáng tin cậy.
- [ ] Xử lý outcome unknown và idempotency cho thao tác ghi.
- [ ] Ghi metric riêng cho cancel requested, cancel sent, execute finished, rollback và connection returned.
- [ ] Kiểm thử cancellation trước, trong và sau execute/commit với đúng driver và database production.
- [ ] Kiểm tra pool phục hồi sau khi hủy hàng loạt request.

## 14. Kết luận

Hủy request chỉ cho biết ứng dụng không còn cần kết quả ở tầng gọi. Để dừng truy vấn JDBC, ứng dụng phải truyền cancellation signal tới Statement hoặc dùng timeout phù hợp mà driver/database hỗ trợ. Sau đó, worker sở hữu connection cần chờ câu lệnh kết thúc, đóng tài nguyên, rollback transaction khi cần và chỉ trả connection về pool khi trạng thái đã an toàn.

Các điểm quan trọng cần nhớ:

1. Future.cancel(true) và thread interrupt không bảo đảm JDBC query đã dừng.
2. Statement.cancel là API hủy câu lệnh, nhưng cần xác minh hỗ trợ của driver và DBMS.
3. Query timeout, network timeout, pool acquisition timeout và request deadline có phạm vi khác nhau.
4. Cancel không phải rollback; transaction phải được kết thúc rõ ràng.
5. Không trả connection về pool khi execute vẫn còn chạy.
6. Timeout khi ghi dữ liệu có thể tạo outcome unknown; dùng idempotency và tra cứu trạng thái trước khi retry.
7. Đo thời gian hủy thực tế và xác nhận query đã dừng ở database, thay vì chỉ dựa vào trạng thái request hoặc Future.

Quản lý cancellation đúng cách giúp giới hạn thời gian giữ connection và lock, ngăn truy vấn chạy ngoài vòng đời request, đồng thời bảo vệ tính nhất quán dữ liệu và khả năng phục vụ của connection pool.
