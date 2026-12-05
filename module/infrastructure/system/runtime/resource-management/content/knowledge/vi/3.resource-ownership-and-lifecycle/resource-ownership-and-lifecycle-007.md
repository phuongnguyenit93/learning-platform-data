# Giải phóng trên đường thành công, lỗi, timeout và hủy tác vụ

## 1. Vì sao phải thiết kế giải phóng cho mọi đường chạy?

Một tài nguyên runtime thường được cấp phát ở một bước và chỉ được giải phóng ở một bước khác. Ứng dụng có thể mở file, lấy connection từ pool, tạo socket, cấp phát buffer, đăng ký callback hoặc khởi chạy một tác vụ nền. Nếu code chỉ giải phóng tài nguyên ở cuối đường chạy thành công, các nhánh exception, timeout và cancellation có thể bỏ qua phần cleanup.

Hậu quả không nhất thiết xuất hiện ngay tại request gây lỗi. File descriptor có thể bị giữ lại, connection không trở về pool, socket vẫn tồn tại, buffer tiếp tục chiếm bộ nhớ native, hoặc worker thread tiếp tục chạy sau khi caller đã trả timeout. Khi sự cố lặp lại, số tài nguyên đang sử dụng tăng dần cho tới khi chạm giới hạn.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý vòng đời tài nguyên bao gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Bài này tập trung vào một quy tắc vận hành: mỗi tài nguyên phải có chủ sở hữu rõ ràng, có điểm kết thúc xác định, và phải được giải phóng khi công việc thành công, thất bại, hết thời gian hoặc bị hủy.

Ta cần phân biệt ba khái niệm:

- **Hoàn tất nghiệp vụ:** kết quả của tác vụ đã được xác định, ví dụ truy vấn thành công hoặc request bị từ chối.
- **Kết thúc thực thi:** thread hoặc tác vụ không còn chạy.
- **Thu hồi tài nguyên:** file/socket đã đóng, connection đã trả về pool, buffer đã được release, hoặc executor đã shutdown.

Ba thời điểm này có liên quan nhưng không phải lúc nào cũng trùng nhau. Caller có thể nhận timeout trong khi tác vụ nền vẫn chạy. Một request có thể trả lỗi nhưng connection vẫn đang được cleanup. Thiết kế đúng phải theo dõi tới khi tài nguyên thực sự được trả.

## 2. Ownership: ai có quyền và trách nhiệm giải phóng?

Ownership là hợp đồng xác định thành phần nào chịu trách nhiệm về vòng đời của tài nguyên. Một biến đang giữ reference tới object không tự động có nghĩa biến đó sở hữu tài nguyên. Cần biết tài nguyên được tạo ở đâu, ai được phép đóng nó, và quyền sở hữu có được chuyển giao hay không.

### 2.1. Chủ sở hữu, bên mượn và bên sử dụng

Có thể phân biệt các vai trò sau:

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Owner | Tạo hoặc nhận quyền sở hữu; quyết định thời điểm kết thúc và chịu trách nhiệm release | Service sở hữu HTTP client hoặc executor |
| Borrower | Mượn tài nguyên trong một phạm vi; phải trả hoặc đóng lease theo hợp đồng | Request lấy JDBC connection từ pool |
| User | Sử dụng tài nguyên nhưng không có quyền đóng | Hàm helper chỉ đọc dữ liệu từ một stream do caller quản lý |
| Pool/manager | Giữ tài nguyên nền và cấp lease cho nhiều borrower | Database connection pool quản lý các connection vật lý |

Một API cần thể hiện rõ hợp đồng này. Ví dụ:

- Hàm openFile() tạo và trả về stream mới: caller thường sở hữu stream và phải đóng.
- Hàm nhận InputStream làm tham số: caller thường vẫn sở hữu stream; hàm chỉ đọc, trừ khi tài liệu nói rõ hàm nhận quyền sở hữu.
- Hàm lấy connection từ pool: caller sở hữu lease trong thời gian sử dụng; gọi close() thường trả lease về pool.
- Hàm trả về singleton HTTP client: caller có thể chỉ mượn client; không nên tự đóng client nếu không sở hữu nó.
- Service tạo executor lúc khởi tạo: service chịu trách nhiệm shutdown executor khi service kết thúc.

Không nên suy luận ownership từ tên biến hoặc việc một hàm có thể gọi close(). Hợp đồng cần được xác định ở API, tài liệu và cấu trúc code.

### 2.2. Quyền sở hữu phải được chuyển giao tường minh

Khi một thành phần chuyển tài nguyên cho thành phần khác, cần có một thời điểm bàn giao rõ ràng. Sau bàn giao, bên cũ không tiếp tục sử dụng hoặc đóng tài nguyên nếu hợp đồng đã chuyển toàn bộ ownership.

Ví dụ, request handler mở một file rồi giao stream cho tác vụ upload chạy nền. Có hai cách thiết kế:

1. Handler giữ ownership và chờ upload hoàn tất trước khi đóng stream.
2. Handler chuyển ownership cho tác vụ upload; tác vụ chịu trách nhiệm đóng stream trong mọi nhánh kết thúc.

Không nên để cả handler và tác vụ cùng nghĩ rằng mình là owner. Điều đó dễ tạo double-close, đọc trên stream đã đóng hoặc đóng quá sớm khi tác vụ khác còn sử dụng.

Một cách an toàn hơn là chuyển dữ liệu mô tả công việc cho executor và để tác vụ tự mở tài nguyên khi bắt đầu chạy. Khi đó, nếu tác vụ bị từ chối hoặc nằm trong queue rồi bị hủy trước khi chạy, nó chưa mở file/socket/connection nên không cần cleanup tài nguyên chưa được tạo.

### 2.3. Phạm vi sở hữu nên ngắn và rõ

Tài nguyên càng khan hiếm thì phạm vi giữ càng nên ngắn. Connection chỉ nên được giữ quanh thao tác database. File stream nên được đóng ngay sau khi đọc xong. Buffer mượn từ pool nên được trả ngay khi consumer không còn đọc dữ liệu.

Một phạm vi sở hữu tốt có thể trả lời được:

- Ai tạo hoặc mượn tài nguyên?
- Ai được quyền sử dụng?
- Có thể chuyển ownership cho ai?
- Điều kiện nào kết thúc việc sử dụng?
- Lệnh nào đóng hoặc trả tài nguyên?
- Nếu cleanup thất bại thì lỗi được xử lý ra sao?

## 3. Các bất biến khi giải phóng tài nguyên

Dù đường chạy kết thúc theo cách nào, một thiết kế vòng đời nên giữ các bất biến sau.

### 3.1. Mọi tài nguyên có owner và điểm kết thúc

Không mở tài nguyên mà không biết ai đóng nó. Nếu tài nguyên được tạo trong một hàm, ưu tiên giới hạn vòng đời trong hàm đó bằng try-with-resources hoặc finally. Nếu cần sống lâu hơn, chuyển ownership cho một component có vòng đời xác định.

### 3.2. Cleanup phải chạy trên mọi nhánh kết thúc

Các nhánh cần được xét gồm:

- Kết quả thành công.
- Exception đồng bộ.
- Lỗi trong lúc mở hoặc khởi tạo tài nguyên.
- Timeout khi chờ tài nguyên hoặc khi I/O đang diễn ra.
- Cancellation từ caller, shutdown hoặc hệ thống điều phối.
- Lỗi trong chính quá trình cleanup.

Dùng finally hoặc try-with-resources để gắn cleanup với phạm vi sử dụng thay vì đặt lệnh đóng ở cuối một nhánh thành công.

### 3.3. Giải phóng theo thứ tự ngược lúc acquire

Nếu tài nguyên B phụ thuộc vào tài nguyên A, thông thường phải giải phóng B trước A. Ví dụ, mở connection rồi tạo statement và result set thì đóng result set, statement, sau đó trả connection. Thứ tự ngược giúp tránh đóng một tài nguyên nền khi tài nguyên con vẫn còn sử dụng nó.

Với nhiều tài nguyên độc lập, vẫn nên thống nhất thứ tự acquire/release để dễ review và giảm nguy cơ deadlock.

### 3.4. Cleanup không được che mất lỗi gốc

Nếu xử lý chính thất bại rồi thao tác close cũng thất bại, lỗi chính vẫn cần được giữ lại. Lỗi cleanup nên được ghi nhận như lỗi phụ. Java try-with-resources hỗ trợ suppressed exceptions cho trường hợp này.

Không nên bắt exception cleanup rồi bỏ qua hoàn toàn. Nếu không thể khôi phục, ít nhất cần log có ngữ cảnh và metric để biết tài nguyên có thể chưa được trả.

### 3.5. Không dựa vào Garbage Collector để đóng tài nguyên

GC quản lý khả năng thu hồi object trên heap. Nó không phải cơ chế vòng đời đáng tin cậy cho file, socket, connection, lock hay buffer native. Thời điểm GC chạy không được bảo đảm theo thời điểm nghiệp vụ.

Finalizer đã bị khuyến cáo tránh dùng và không phù hợp làm cơ chế cleanup chính. Cleaner có thể hỗ trợ một số trường hợp dự phòng, nhưng không thay thế việc đóng xác định. Tài nguyên có giới hạn phải được giải phóng tường minh.

### 3.6. Không giải phóng khi vẫn còn người sử dụng hợp lệ

Cleanup quá sớm cũng là lỗi ownership. Nếu nhiều tác vụ cùng đọc một buffer, một tác vụ không được trả buffer về pool trước khi tác vụ còn lại hoàn tất. Nếu một HTTP client dùng chung cho toàn service, request riêng lẻ không được đóng client sau mỗi lần gọi.

Với tài nguyên dùng chung, cần có cơ chế điều phối lifetime như owner cấp cao, reference counting, lock hoặc API có lease. Cơ chế phải bảo đảm tài nguyên chỉ được đóng khi không còn borrower hợp lệ.

## 4. Đường thành công: giải phóng có cấu trúc

Đường thành công thường dễ thấy nhất, nhưng vẫn cần xác định rõ điểm kết thúc và thứ tự đóng.

### 4.1. Dùng try-with-resources cho tài nguyên AutoCloseable

Với file, stream, socket hoặc JDBC object hỗ trợ AutoCloseable, try-with-resources là lựa chọn mặc định:

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;

        while ((count = input.read(buffer)) != -1) {
            process(buffer, count);
        }
    }

Khi rời khỏi khối, stream được đóng kể cả khi process() hoặc read() phát sinh exception. Nếu có nhiều resource trong cùng khai báo, Java đóng chúng theo thứ tự ngược lúc tạo.

Ví dụ với JDBC:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {

        statement.setLong(1, orderId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
        }
    }

Trong ví dụ này, ResultSet được đóng trước PreparedStatement, sau đó Connection được đóng. Nếu connection do pool quản lý, close() thường trả lease về pool thay vì đóng socket vật lý. Đây là điểm quan trọng: caller kết thúc quyền sử dụng, còn pool tiếp tục sở hữu và quản lý connection.

### 4.2. Tách phần sử dụng khỏi phần sở hữu

Một hàm helper chỉ cần đọc stream nên nhận stream từ caller và không tự đóng nếu hợp đồng không chuyển ownership:

    int countBytes(InputStream input) throws IOException {
        int total = 0;
        byte[] buffer = new byte[4096];
        int count;

        while ((count = input.read(buffer)) != -1) {
            total += count;
        }

        return total;
    }

Caller sở hữu vòng đời:

    try (InputStream input = Files.newInputStream(path)) {
        int total = countBytes(input);
        recordSize(total);
    }

Cách này giúp ownership không bị ẩn bên trong helper. Nếu helper tự đóng input mà caller vẫn muốn đọc tiếp, hợp đồng sẽ khó dùng và dễ gây lỗi.

### 4.3. Đóng resource không đồng nghĩa dữ liệu đã bền vững

Với file output, close thường flush các buffer ở tầng Java và đóng handle, nhưng không nhất thiết bảo đảm dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ. Nếu yêu cầu nghiệp vụ cần durability, cần hiểu hợp đồng của API và cân nhắc FileChannel.force hoặc cơ chế đồng bộ phù hợp.

Tương tự, đóng connection không đồng nghĩa transaction đã commit. Transaction phải được commit hoặc rollback theo quy tắc riêng trước khi connection được trả về pool.

## 5. Đường lỗi: giữ lỗi chính và vẫn cleanup

Exception có thể xảy ra ở bất kỳ điểm nào: tạo resource, đọc dữ liệu, xử lý, ghi dữ liệu, commit hoặc đóng resource. Cleanup phải được đặt sao cho không phụ thuộc vào việc dòng code phía sau có được chạy hay không.

### 5.1. finally cho resource không hỗ trợ try-with-resources

Với API cũ không triển khai AutoCloseable, dùng finally:

    LegacyHandle handle = openLegacyHandle();

    try {
        use(handle);
    } finally {
        handle.release();
    }

Cần lưu ý việc openLegacyHandle() có thể thất bại trước khi biến handle được gán. Nếu quá trình khởi tạo gồm nhiều bước, mỗi bước cần có rollback hoặc cleanup tương ứng. Với nhiều tài nguyên, try-with-resources thường đơn giản và ít lỗi hơn.

### 5.2. Suppressed exception trong try-with-resources

Giả sử xử lý phát sinh IOException, sau đó close() cũng phát sinh IOException. Java giữ exception từ phần thân làm lỗi chính và gắn lỗi close vào danh sách suppressed. Nhờ vậy, nguyên nhân làm tác vụ thất bại không bị thay thế bởi lỗi cleanup.

Có thể quan sát suppressed exceptions như sau:

    try {
        processFile();
    } catch (Exception error) {
        for (Throwable suppressed : error.getSuppressed()) {
            logCleanupFailure(suppressed);
        }
        throw error;
    }

Trong thực tế, logger nên ghi cả exception gốc và suppressed exceptions. Không nên chỉ log message mà bỏ stack trace hoặc context của request.

### 5.3. Transaction cần rollback trước khi trả connection

Một transaction thất bại cần rollback trước khi connection được trả về pool. Nếu connection được trả khi transaction còn mở hoặc trạng thái session chưa sạch, request tiếp theo có thể nhận một connection ở trạng thái không mong muốn.

Ví dụ minh họa:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            updateOrder(connection, orderId);
            writeAuditRecord(connection, orderId);
            connection.commit();
        } catch (Exception error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }

            throw error;
        }
    }

Khi commit thất bại, code cũng đi vào nhánh rollback. Nếu rollback thất bại, lỗi rollback được gắn làm suppressed exception và lỗi gốc vẫn được ném ra. Khi ra khỏi try-with-resources, connection được đóng hoặc trả về pool.

Ứng dụng cần tuân theo hợp đồng của driver và pool về trạng thái connection sau lỗi. Một connection không còn an toàn để tái sử dụng có thể cần bị loại khỏi pool theo API của thư viện.

### 5.4. Cleanup failure cần được quan sát

Một lệnh close có thể thất bại vì lỗi I/O, trạng thái socket bất thường hoặc lỗi từ thư viện. Nếu cleanup failure chỉ được bỏ qua, metric active resource có thể tăng nhưng nhóm vận hành không biết tại sao.

Nên ghi nhận tối thiểu loại tài nguyên, thao tác cleanup, component sở hữu, request/job correlation ID và exception. Tránh ghi payload nhạy cảm hoặc thông tin xác thực trong log.

## 6. Timeout: hết thời gian chờ không có nghĩa tác vụ đã dừng

Timeout giới hạn thời gian caller sẵn sàng chờ một thao tác. Nó không tự động chứng minh thao tác bên dưới đã ngừng hoặc tài nguyên đã được giải phóng.

Ví dụ, caller chờ một Future trong 2 giây rồi nhận TimeoutException. Thread đang thực hiện truy vấn hoặc đọc socket có thể vẫn chạy. Nếu caller lập tức coi tài nguyên đã được thu hồi, hệ thống có thể tạo thêm request và làm tăng concurrency trong khi request cũ vẫn giữ connection.

### 6.1. Phân biệt các loại timeout

| Loại timeout | Giới hạn điều gì? | Cần kiểm tra |
|---|---|---|
| Acquire timeout | Thời gian chờ lấy connection hoặc tài nguyên từ pool | Request có được đánh thức và không nhận lease muộn ngoài ý muốn không? |
| Connect timeout | Thời gian thiết lập kết nối | Socket đang kết nối dở có được hủy/đóng không? |
| Read/write timeout | Thời gian chờ I/O | I/O có thực sự bị dừng, socket còn dùng được không? |
| Query timeout | Thời gian cho phép truy vấn | Driver/database có nhận lệnh cancel và trạng thái connection sau đó ra sao? |
| Request deadline | Tổng ngân sách thời gian cho toàn request | Các bước con có nhận deadline còn lại thay vì timeout độc lập quá dài không? |
| Shutdown deadline | Thời gian chờ tác vụ kết thúc khi ứng dụng dừng | Sau deadline, tác vụ nào bị interrupt/cancel và tài nguyên nào còn phải thu hồi? |

Các timeout cần phối hợp. Ví dụ, nếu request deadline còn 1 giây thì acquire timeout và read timeout không nên mỗi cái tự chờ 5 giây. Một deadline chung giúp tránh tổng thời gian chờ vượt ngân sách.

### 6.2. Timeout phải dẫn đến một quyết định rõ ràng

Khi timeout xảy ra, ứng dụng cần xác định một trong các hành động:

- Chỉ ngừng chờ kết quả và tiếp tục để tác vụ chạy nền.
- Yêu cầu hủy tác vụ và chờ cleanup.
- Đóng socket hoặc stream để làm I/O kết thúc.
- Gửi lệnh cancel cho truy vấn hoặc tác vụ từ xa.
- Đánh dấu tài nguyên không còn hợp lệ và loại nó khỏi pool.
- Trả lỗi cho caller nhưng tiếp tục theo dõi tác vụ cho đến khi kết thúc.

Không phải API nào cũng hỗ trợ mọi hành động. Cần đọc hợp đồng thư viện và kiểm tra hành vi thực tế bằng thử nghiệm timeout.

### 6.3. Truyền deadline xuống các bước con

Thay vì mỗi tầng tự đặt timeout mới, tầng trên nên truyền deadline hoặc ngân sách thời gian còn lại xuống tầng dưới. Ví dụ:

    long remainingMillis = deadline.remainingMillis();

    if (remainingMillis <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }

    Connection connection =
        dataSource.getConnection(remainingMillis, TimeUnit.MILLISECONDS);

Đây là pseudo-code để thể hiện ý tưởng; API lấy connection của từng pool có thể khác nhau. Điểm quan trọng là bước con phải dùng thời gian còn lại, không được khởi động lại toàn bộ ngân sách.

### 6.4. Timeout I/O và trạng thái connection

Sau read timeout, socket có thể ở trạng thái không còn đồng bộ với giao thức ứng dụng. Không nên mặc định connection vẫn có thể tái sử dụng. Với HTTP client hoặc database driver, hãy tuân theo quy tắc của thư viện: đóng response body, hủy request, kiểm tra connection và loại connection lỗi nếu cần.

Nếu timeout chỉ xảy ra ở caller trong khi thao tác nền vẫn chạy, owner của tác vụ vẫn phải giữ trách nhiệm cleanup. Không chuyển trách nhiệm đó cho caller đã ngừng chờ.

## 7. Cancellation: hủy tác vụ phải hợp tác với code đang chạy

Cancellation là yêu cầu dừng một công việc trước khi hoàn tất. Hủy không giống với xóa kết quả khỏi UI hoặc ngừng chờ Future. Code thực thi cần nhận tín hiệu, dừng ở điểm an toàn và cleanup tài nguyên.

### 7.1. Interrupt là tín hiệu, không phải cưỡng chế dừng thread

Với Java, Future.cancel(true) yêu cầu interrupt thread đang thực thi nếu implementation có thể làm vậy. Nó không bảo đảm thread dừng ngay lập tức. Code phải hợp tác bằng cách:

- Dùng các API có thể phản hồi interrupt.
- Kiểm tra trạng thái interrupted ở các điểm phù hợp.
- Không nuốt InterruptedException.
- Dừng vòng lặp hoặc chuyển sang nhánh cleanup.
- Đóng tài nguyên đang giữ khi tác vụ kết thúc.

Ví dụ:

    void runJob(BlockingQueue<Job> jobs) {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = jobs.take();
                try (InputStream input = openInput(job)) {
                    process(job, input);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (IOException error) {
            handleIoFailure(error);
        }
    }

Trong code thực tế, I/O bên trong process() có thể không phản hồi interrupt theo cách mong muốn. Nếu cần hủy nhanh, phải dùng timeout I/O, đóng resource từ owner có quyền, hoặc cơ chế cancel riêng của thư viện. Ví dụ trên mở stream sau khi đã lấy được job và đóng stream ngay sau khi xử lý job, kể cả khi xử lý phát sinh lỗi.

Nếu bắt InterruptedException mà không thể ném tiếp, thường cần khôi phục cờ interrupt bằng Thread.currentThread().interrupt(). Nếu bỏ qua tín hiệu, tầng gọi hoặc executor có thể mất khả năng dừng tác vụ đúng lúc.

### 7.2. Future.cancel không thay thế cleanup

Ví dụ:

    Future<?> future = executor.submit(() -> runJob(jobs));

    try {
        future.get(2, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
    }

Lệnh cancel yêu cầu hủy. Tác vụ cần phản hồi interrupt hoặc cancellation signal và tự giải phóng tài nguyên trong finally/try-with-resources. Caller cũng cần quyết định có chờ tác vụ thực sự kết thúc hay không.

Với CompletableFuture, cancel có thể hoàn tất trạng thái future là cancelled, nhưng không nên mặc định điều đó interrupt thread thực thi. Cách dừng phụ thuộc vào nguồn thực thi và API mà tác vụ sử dụng. Nếu cần cancellation thực sự, phải giữ handle của tác vụ hoặc cancellation token và truyền tín hiệu tới phần I/O bên dưới.

### 7.3. Cancellation phải lan xuống tài nguyên con

Một request có thể tạo chuỗi tác vụ con: gọi database, gọi HTTP service, đọc file và ghi object storage. Khi request bị hủy, hệ thống cần xác định tác vụ con nào phải dừng.

Ví dụ:

    try (InputStream input = openInput()) {
        RemoteRequest remote = createRemoteRequest(input);
        remote.executeWithDeadline(deadline);
    } catch (CancellationException cancelled) {
        recordCancellation();
        throw cancelled;
    }

Đây chỉ là mô hình minh họa. API thực tế phải bảo đảm remote request được cancel hoặc đóng khi cancellation xảy ra. Nếu remote client tiếp tục gửi dữ liệu sau khi caller đã bỏ request, nó có thể giữ socket và buffer cho tới khi hoàn tất hoặc timeout.

Cancellation cần truyền xuyên qua các lớp bằng một hợp đồng thống nhất. Mỗi lớp phải biết cách dừng công việc con và ai sẽ đóng tài nguyên con đó.

### 7.4. Tác vụ bị hủy trước khi bắt đầu

Một tác vụ có thể nằm trong queue và bị hủy trước khi worker chạy. Nếu producer đã mở file hoặc mượn connection trước khi submit, tài nguyên đó có thể không bao giờ được tác vụ sử dụng hoặc đóng.

Thiết kế tốt là chỉ chuyển dữ liệu mô tả công việc qua queue, rồi mở tài nguyên bên trong tác vụ khi worker bắt đầu. Nếu phải tạo tài nguyên trước khi submit, producer cần xử lý trường hợp submit bị từ chối, queue bị drain hoặc task bị cancel trước khi bắt đầu.

### 7.5. Shutdown là một dạng cancellation có điều phối

Khi service dừng, executor nên ngừng nhận tác vụ mới trước, sau đó chờ các tác vụ đang chạy hoàn tất trong một khoảng thời gian. Nếu hết deadline, có thể yêu cầu interrupt hoặc cancel theo chính sách shutdown.

Ví dụ:

    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            recordTasksNotStarted(neverStarted);
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

shutdownNow() yêu cầu dừng các tác vụ đang chạy bằng interrupt và trả về danh sách tác vụ chưa bắt đầu trong implementation chuẩn. Nó không bảo đảm mọi tác vụ đang chạy đã dừng. Những tác vụ bị trả về chưa bắt đầu có thể mang dữ liệu hoặc resource đã được tạo trước đó; owner phải xử lý chúng nếu có ownership cần giải phóng.

## 8. Race condition giữa hoàn tất, timeout và cancellation

Trong hệ thống bất đồng bộ, nhiều sự kiện có thể xảy ra gần như cùng lúc:

- Tác vụ hoàn tất đúng lúc caller timeout.
- Caller cancel trong lúc callback đang xử lý response.
- Shutdown bắt đầu trong khi worker đang trả connection.
- Một callback lỗi trong khi một callback khác cũng gọi cleanup.

Nếu không điều phối, code có thể đóng resource hai lần, release buffer khi vẫn đang dùng, hoặc bỏ sót cleanup.

### 8.1. Mô hình trạng thái vòng đời

Có thể mô tả vòng đời của một tác vụ như sau:

    NEW
      |
      v
    RUNNING
      | \
      |  \ timeout / cancel
      |   v
      |  CANCELLING
      |   |
      v   v
    CLEANING
      |
      v
    RELEASED

Đây là mô hình khái niệm. Trong code, trạng thái có thể được biểu diễn bằng enum, atomic state hoặc một abstraction của framework. Quy tắc là chỉ một nhánh được quyền thực hiện cleanup cuối cùng; các nhánh còn lại quan sát trạng thái và không tiếp tục sử dụng tài nguyên đã release.

### 8.2. Đảm bảo cleanup chỉ chạy một lần

Nếu nhiều callback có thể gọi close, cần cơ chế bảo vệ. Ví dụ đơn giản:

    final class OnceClose implements AutoCloseable {
        private final AtomicBoolean closed = new AtomicBoolean();
        private final AutoCloseable delegate;

        OnceClose(AutoCloseable delegate) {
            this.delegate = delegate;
        }

        @Override
        public void close() throws Exception {
            if (closed.compareAndSet(false, true)) {
                delegate.close();
            }
        }
    }

Đây là wrapper minh họa cho tài nguyên mà hợp đồng cho phép đóng một lần. AtomicBoolean bảo đảm chỉ một thread thắng quyền gọi delegate.close(). Tuy nhiên, wrapper này không tự giải quyết trường hợp một thread đang sử dụng delegate trong khi thread khác đóng nó. Cần phối hợp cả trạng thái sử dụng và trạng thái đóng.

Không phải tài nguyên nào cũng yêu cầu wrapper riêng. Nếu chỉ một lexical scope sở hữu resource, try-with-resources đã đủ rõ ràng. Chỉ thêm đồng bộ hóa khi ownership thực sự được chia sẻ giữa nhiều thread hoặc callback.

### 8.3. Shared resource cần lifetime chung

Một HTTP client hoặc scheduler dùng chung có thể được nhiều request sử dụng. Request không sở hữu client; nó chỉ sở hữu request/response riêng. Service cấp cao sở hữu client và đóng nó khi service dừng.

Nếu cần cho nhiều borrower giữ cùng một tài nguyên có thể đóng, có thể dùng reference counting hoặc lease token. Mỗi borrower nhận một lease; khi lease được trả, bộ đếm giảm. Tài nguyên nền chỉ được đóng khi owner bắt đầu shutdown và không còn lease hợp lệ.

Reference counting cần xử lý acquire đồng thời với shutdown, tránh tăng bộ đếm sau khi tài nguyên đã đóng, và tránh quên release. Nếu framework hoặc pool đã cung cấp abstraction này, nên dùng abstraction có sẵn.

### 8.4. Không để callback sử dụng tài nguyên sau khi release

Callback bất đồng bộ phải biết tài nguyên còn hợp lệ hay không. Ví dụ, nếu timeout đóng response body, callback đọc body sau đó phải nhận trạng thái cancelled hoặc lỗi rõ ràng. Không để callback tiếp tục xử lý một buffer đã được trả về pool và cấp cho request khác.

Cần thiết kế thứ tự: hủy callback hoặc ngăn callback mới, chờ callback đang chạy kết thúc nếu cần, rồi mới release tài nguyên dùng chung. Việc chỉ đặt một cờ cancelled mà không phối hợp với consumer đang chạy chưa đủ để bảo đảm an toàn.

## 9. Mẫu cleanup theo từng loại tài nguyên

### 9.1. File và stream

- Mở file trong phạm vi nhỏ bằng try-with-resources.
- Nếu truyền stream cho component khác, ghi rõ ownership được giữ hay chuyển.
- Khi xử lý lỗi giữa chừng, đóng stream trong cùng scope.
- Với file output cần durability, phân biệt close với force/sync.
- Không mở file trước khi đưa tác vụ vào queue nếu tác vụ có thể bị hủy trước khi chạy.

### 9.2. Socket và HTTP response

- Đặt connect/read/request timeout phù hợp.
- Đóng socket hoặc response body khi hoàn tất, lỗi hoặc cancellation.
- Nếu connection được pool tái sử dụng, hoàn tất hoặc đóng body theo hợp đồng client để trả connection.
- Sau lỗi giao thức hoặc timeout, không mặc định socket vẫn tái sử dụng được.
- Với client dùng chung, request không đóng client; component sở hữu client sẽ đóng khi shutdown.

### 9.3. JDBC connection và transaction

- Đóng ResultSet và Statement trước Connection.
- Commit khi nghiệp vụ thành công; rollback khi thất bại.
- Đảm bảo transaction được kết thúc trước khi trả connection về pool.
- Đặt acquire/query timeout và xử lý cancellation theo driver.
- Nếu connection ở trạng thái không an toàn, loại bỏ khỏi pool theo API hỗ trợ.

### 9.4. Direct buffer và buffer pool

- Phân biệt buffer do code sở hữu với buffer mượn từ pool.
- Buffer mượn phải được trả đúng một lần sau khi mọi consumer hoàn tất.
- Không giữ reference lâu hơn cần thiết; không giả định GC sẽ release đúng thời điểm.
- Nếu dùng API native có thao tác release riêng, gọi đúng thao tác theo hợp đồng.
- Khi buffer được chia sẻ giữa nhiều tác vụ, cần lifetime hoặc reference count rõ ràng.

Một số direct buffer do JVM quản lý có vòng đời thu hồi gắn với object và implementation; không phải mọi DirectByteBuffer đều có public release() API. Không gọi API nội bộ hoặc cơ chế không được hỗ trợ chỉ để ép thu hồi. Hãy ưu tiên giới hạn lượng buffer đang sống, dùng pool có hợp đồng rõ ràng và theo dõi direct memory.

### 9.5. Thread, executor và ThreadLocal

- Component tạo executor chịu trách nhiệm shutdown.
- Task chịu trách nhiệm đóng tài nguyên nó mở trong lúc chạy.
- Khi task bị từ chối hoặc không bắt đầu, owner xử lý tài nguyên đã chuẩn bị trước đó.
- Khi bắt InterruptedException, giữ hoặc truyền tín hiệu interrupt theo hợp đồng.
- Xóa ThreadLocal ở cuối tác vụ nếu dữ liệu chỉ thuộc request.
- Không đóng executor dùng chung từ một request riêng lẻ.

## 10. Thiết kế API để ownership dễ hiểu

Một API tốt làm rõ ai đóng tài nguyên ngay từ chữ ký và tài liệu.

### 10.1. Trả về resource mới

Nếu hàm tạo resource mới và trả cho caller, tài liệu nên nói caller sở hữu và phải đóng:

    InputStream openDocument(DocumentId id) throws IOException;

Caller có thể dùng:

    try (InputStream document = openDocument(id)) {
        consume(document);
    }

### 10.2. Nhận resource do caller sở hữu

Nếu hàm chỉ sử dụng resource được truyền vào, tài liệu nên nói hàm không đóng resource:

    void parse(InputStream input) throws IOException;

Điều này tránh bất ngờ khi caller muốn tiếp tục đọc hoặc tái sử dụng stream sau lời gọi.

### 10.3. Chuyển ownership

Nếu hàm nhận ownership, tên hoặc tài liệu phải nói rõ. Ví dụ, hàm enqueueUpload có thể nhận quyền sở hữu stream và đảm bảo đóng stream khi upload hoàn tất, thất bại hoặc bị hủy. Nếu enqueue bị từ chối trước khi nhận ownership, caller vẫn phải đóng stream.

Hợp đồng nên xác định thời điểm chuyển giao thành công. Một quy tắc dễ hiểu là: ownership chỉ chuyển khi API xác nhận chấp nhận công việc; trước thời điểm đó caller vẫn chịu trách nhiệm.

### 10.4. Dùng abstraction có phạm vi

Các abstraction như try-with-resources, scoped context, lease object, transaction scope hoặc structured task scope có thể làm ownership rõ hơn. Chọn abstraction theo phiên bản Java và thư viện đang dùng; không giả định mọi API có cùng semantics.

## 11. Quan sát và kiểm chứng cleanup

Cleanup đúng cần được xác minh bằng số liệu, không chỉ bằng việc code có gọi close().

Các metric hữu ích gồm:

| Tài nguyên | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| File/socket | Số handle đang mở, tốc độ mở/đóng, socket state | Số lượng tăng liên tục hoặc không giảm sau khi tải kết thúc |
| Connection pool | Active, idle, pending, acquire timeout, lease duration | Active không giảm, pending tăng hoặc connection không quay về idle |
| Thread/executor | Active worker, queue depth, task age, rejected task | Worker còn chạy lâu sau cancellation hoặc queue không thoát |
| Heap | Live set, retained object, GC | Object request vẫn reachable sau khi task kết thúc |
| Direct/native memory | Direct buffer usage, process RSS, container memory | RSS tăng trong khi heap ổn định |
| Cancellation | Số yêu cầu cancel, thời gian tới khi task thực sự kết thúc | Caller đã timeout nhưng tác vụ vẫn giữ tài nguyên |

Nên ghi nhận thời gian từ lúc yêu cầu cancel/timeout tới lúc tác vụ kết thúc và resource được trả. Chỉ số này cho biết cancellation có hiệu quả hay không. Cũng cần phân biệt số tác vụ caller đã bỏ chờ với số tác vụ thực sự còn chạy.

### 11.1. Kiểm thử các nhánh kết thúc

Một bài kiểm thử vòng đời nên chủ động tạo lỗi ở từng điểm:

1. Lỗi ngay sau khi mở resource đầu tiên.
2. Lỗi sau khi mở nhiều resource lồng nhau.
3. Lỗi trong thao tác đọc/ghi.
4. Lỗi trong commit hoặc thao tác hoàn tất.
5. Timeout trong lúc chờ pool.
6. Timeout trong lúc I/O.
7. Cancellation trước khi task bắt đầu.
8. Cancellation khi task đang sử dụng resource.
9. Shutdown trong lúc task còn chạy.
10. Cleanup tự phát sinh exception.

Sau mỗi tình huống, kiểm tra số file/socket/connection active, queue, thread và bộ nhớ có trở về mức nền phù hợp hay không. Đừng chỉ kiểm tra caller nhận đúng exception; cần kiểm tra resource thực sự được trả.

### 11.2. Fault injection và kiểm thử lặp

Một lần chạy thành công không chứng minh không có leak. Nên lặp lại các tình huống lỗi và cancellation dưới tải để xem số tài nguyên có tăng dần không. Fault injection có thể làm database chậm, đóng kết nối giữa chừng, làm file system trả lỗi hoặc trì hoãn callback.

Khi kiểm tra, dùng một khoảng thời gian đủ để các cơ chế cleanup và pool eviction hoàn tất. Một connection idle vẫn nằm trong pool là bình thường; điều cần xác minh là lease active được trả và pool vẫn nằm trong giới hạn.

## 12. Quy trình review một luồng xử lý

Khi review endpoint, consumer hoặc background job, có thể lần theo quy trình sau:

1. Liệt kê mọi tài nguyên được tạo hoặc mượn trong tác vụ.
2. Ghi owner, borrower và thời điểm chuyển ownership của từng tài nguyên.
3. Đánh dấu điểm bắt đầu và kết thúc lifetime trong code.
4. Kiểm tra đường thành công: resource có được đóng/trả theo đúng thứ tự không?
5. Kiểm tra từng exception point: cleanup có chạy và lỗi gốc có được giữ không?
6. Kiểm tra timeout: thao tác bên dưới có thực sự dừng hoặc tiếp tục chạy có kiểm soát?
7. Kiểm tra cancellation: tín hiệu có truyền xuống tác vụ con và I/O không?
8. Kiểm tra race giữa completion, timeout, cancellation và shutdown.
9. Kiểm tra task bị reject hoặc cancel trước khi bắt đầu có làm thất lạc resource đã chuẩn bị không?
10. Xác định metric và phép thử chứng minh resource đã được release.

Một bảng ownership đơn giản có thể dùng trong review:

| Tài nguyên | Owner | Borrower | Khi nào release? | Cơ chế |
|---|---|---|---|---|
| Executor | Application service | Background job | Khi service shutdown | shutdown/awaitTermination |
| JDBC connection lease | Request scope | Repository method | Sau commit/rollback | try-with-resources |
| ResultSet | Repository method | Mapper | Sau khi đọc kết quả | try-with-resources |
| HTTP response body | Request task | Parser | Sau khi parse hoặc cancel | close body |
| File stream | Upload task | Encoder | Sau upload hoặc lỗi | try-with-resources |
| Shared HTTP client | Application service | Mọi request | Khi service shutdown | client.close theo API |

## 13. Checklist cuối cùng

Trước khi đưa một đường xử lý vào production, hãy xác nhận:

- Mỗi tài nguyên có owner rõ ràng và API mô tả ownership.
- Tài nguyên mượn từ pool được trả về đúng một lần.
- Mọi resource mở trong scope đều có try-with-resources hoặc finally phù hợp.
- Nhiều resource được đóng theo thứ tự ngược lúc acquire.
- Exception cleanup không che mất exception gốc.
- Transaction commit/rollback trước khi trả connection.
- Timeout được truyền xuống các bước con theo deadline còn lại.
- Caller timeout không bị nhầm là tác vụ đã dừng.
- Cancellation truyền xuống task con, socket, stream hoặc query khi API hỗ trợ.
- InterruptedException không bị nuốt.
- Task bị reject hoặc cancel trước khi chạy không làm rò rỉ resource đã chuẩn bị.
- Shared resource chỉ được đóng bởi owner cấp cao sau khi borrower hoàn tất.
- Race giữa completion, timeout, cancellation và shutdown được điều phối.
- Có metric chứng minh active resource giảm sau khi task kết thúc.
- Có kiểm thử cho success, exception, timeout, cancellation và cleanup failure.

Giải phóng tài nguyên là một phần của luồng xử lý, không phải công việc phụ đặt sau nghiệp vụ. Khi ownership và lifetime được thiết kế rõ, ứng dụng có thể kết thúc request đúng cách dù thành công, lỗi, timeout hay bị hủy; các tài nguyên khan hiếm được trả đúng lúc và sự cố không âm thầm tích lũy qua nhiều lần xử lý.

