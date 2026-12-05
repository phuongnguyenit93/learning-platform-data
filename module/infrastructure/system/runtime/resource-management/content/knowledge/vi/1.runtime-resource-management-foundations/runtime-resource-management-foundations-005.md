# Tài nguyên theo request, theo tác vụ và theo vòng đời ứng dụng

## 1. Vì sao phải quản lý tài nguyên theo vòng đời?

Một ứng dụng runtime xử lý nhiều request đồng thời, chạy các tác vụ nền và duy trì những thành phần dùng chung trong suốt thời gian hoạt động. Mỗi hoạt động cần một lượng tài nguyên nhất định: CPU để thực thi mã, heap để giữ đối tượng, off-heap để lưu bộ đệm trực tiếp, thread để chạy công việc, file descriptor để mở file hoặc socket, connection để truy cập cơ sở dữ liệu và bộ đệm để truyền dữ liệu.

Các tài nguyên này có thời gian tồn tại khác nhau. Một bộ đệm chỉ cần trong lúc đọc một request có thể được thu hồi ngay sau đó. Một tác vụ gửi email có thể tiếp tục chạy sau khi request tạo ra nó đã kết thúc. Một connection pool lại cần phục vụ nhiều request cho đến khi ứng dụng dừng. Nếu đặt sai phạm vi sở hữu, ứng dụng có thể giải phóng tài nguyên quá sớm, giữ tài nguyên quá lâu hoặc tạo quá nhiều bản sao của cùng một thành phần.

Quản lý theo vòng đời bắt đầu bằng ba câu hỏi:

- Ai sở hữu tài nguyên và chịu trách nhiệm kết thúc việc sử dụng nó?
- Tài nguyên cần tồn tại trong khoảng thời gian nào?
- Khi công việc thành công, thất bại, hết thời gian hoặc bị hủy, tài nguyên được trả lại hay giải phóng bằng cách nào?

Phạm vi vòng đời không chỉ là vị trí đặt một biến hoặc một đối tượng. Nó xác định quyền sở hữu, giới hạn sử dụng, cách chia sẻ và thời điểm thu hồi tài nguyên.

## 2. Ba phạm vi vòng đời chính

### 2.1. Tài nguyên theo request

Tài nguyên theo request chỉ cần trong quá trình xử lý một yêu cầu độc lập, chẳng hạn một HTTP request hoặc một lời gọi RPC. Khi request hoàn tất, thất bại hoặc bị hủy, các tài nguyên thuộc phạm vi này phải được trả lại hoặc giải phóng.

Ví dụ thường gặp:

- Request context chứa mã tương quan, thông tin xác thực và deadline của request.
- Đối tượng trung gian, bộ đệm tạm hoặc dữ liệu đã giải mã chỉ dùng để tạo phản hồi.
- Transaction và các statement phục vụ một thao tác cơ sở dữ liệu.
- File tạm được tạo để xử lý nội dung tải lên.
- Một connection được mượn từ connection pool trong lúc thực hiện truy vấn.

Connection được mượn từ pool cần được phân biệt với chính connection pool. Request chỉ sở hữu lượt mượn connection; nó không sở hữu pool và không được đóng pool khi kết thúc. Với các API Java tuân theo quy ước JDBC, gọi `close()` trên connection lấy từ pool thường trả connection về pool để tái sử dụng.

Ví dụ xử lý tài nguyên JDBC theo phạm vi thao tác:

```java
void loadAccount(DataSource dataSource, long accountId)
        throws SQLException {
    String sql = "SELECT id, balance FROM account WHERE id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, accountId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                long id = result.getLong("id");
                BigDecimal balance = result.getBigDecimal("balance");
                // Chuyển dữ liệu sang kết quả của ứng dụng.
            }
        }
    }
}
```

`try-with-resources` bảo đảm các handle được đóng cả khi câu lệnh ném exception. Nếu connection đến từ pool, thao tác đóng trả connection về pool. Trong một ứng dụng thực tế, transaction cần được mở và kết thúc theo đúng ranh giới nghiệp vụ; không nên giữ connection trong lúc chờ một dịch vụ bên ngoài nếu không cần thiết.

Không đưa request object, response object, transaction hoặc dữ liệu chỉ hợp lệ trong request vào biến `static`, cache dùng chung hay một tác vụ nền có thể sống lâu hơn request. Những tham chiếu đó có thể giữ lại bộ nhớ, dùng dữ liệu đã hết hiệu lực hoặc truy cập vào context đã bị đóng.

### 2.2. Tài nguyên theo tác vụ

Tác vụ là một đơn vị công việc có thể chạy đồng bộ hoặc bất đồng bộ, ví dụ xử lý một message, tạo báo cáo, gửi thông báo, đồng bộ dữ liệu hoặc thực hiện một công việc định kỳ. Tác vụ có thể bắt đầu từ request nhưng tiếp tục sau khi request đã trả phản hồi.

Tài nguyên theo tác vụ phải sống đủ lâu để hoàn thành công việc và phải được giải phóng khi tác vụ kết thúc, thất bại, hết deadline hoặc bị hủy. Ví dụ:

- Input stream đọc một đối tượng từ kho lưu trữ.
- File tạm dùng để tạo báo cáo.
- Bộ đệm xử lý một message.
- Transaction chỉ bao quanh phần cập nhật dữ liệu của tác vụ.
- Tài nguyên của một kết nối hoặc phiên làm việc chỉ dành cho tác vụ đó.

Khi tạo tác vụ nền từ request, hãy truyền dữ liệu cần thiết dưới dạng DTO hoặc giá trị bất biến, chẳng hạn mã công việc, mã tương quan và deadline. Tác vụ tự lấy tài nguyên thuộc phạm vi của nó. Không giữ toàn bộ request context để dùng lại sau khi request kết thúc.

```java
record ReportJob(String reportId, String traceId, Instant deadline) {}

void submitReport(ReportJob job, ExecutorService executor) {
    executor.submit(() -> generateReport(job));
}

void generateReport(ReportJob job) {
    try (InputStream input = openSource(job.reportId())) {
        // Đọc dữ liệu và tạo báo cáo trong phạm vi tác vụ.
    } catch (IOException e) {
        // Ghi nhận lỗi theo chính sách retry hoặc chuyển tác vụ sang trạng thái lỗi.
    }
}
```

Việc hủy tác vụ cần đi cùng việc dừng công việc và giải phóng tài nguyên. Với `ExecutorService`, `Future.cancel(true)` có thể gửi tín hiệu ngắt tới thread đang chạy. Tác vụ phải hợp tác với cơ chế ngắt: kiểm tra trạng thái ngắt ở các điểm phù hợp, không nuốt `InterruptedException`, và đặt thao tác đóng tài nguyên trong `finally` hoặc `try-with-resources`. Một thư viện I/O hoặc driver không hỗ trợ ngắt có thể tiếp tục chặn thread; vì vậy vẫn cần timeout ở cấp kết nối và thao tác.

Nếu một tác vụ tạo các tác vụ con, cần xác định rõ quan hệ sở hữu và hủy. Khi công việc cha bị hủy, các tác vụ con có còn hợp lệ hay phải dừng theo? Nếu tác vụ con cần tiếp tục độc lập, hãy chuyển dữ liệu cần thiết sang context riêng và quản lý vòng đời của nó như một tác vụ độc lập.

### 2.3. Tài nguyên theo vòng đời ứng dụng

Tài nguyên cấp ứng dụng được khởi tạo khi ứng dụng hoặc một thành phần runtime bắt đầu hoạt động, được nhiều request hay tác vụ chia sẻ, và chỉ được đóng khi thành phần sở hữu nó dừng.

Ví dụ:

- Data source và connection pool.
- HTTP client, client kết nối message broker hoặc client tới dịch vụ từ xa.
- Thread pool, scheduler và các worker dùng chung.
- Cache có giới hạn dung lượng.
- Pool bộ đệm hoặc cấu trúc dữ liệu dùng chung an toàn giữa nhiều thread.
- Bộ thu thập metrics và thành phần quản lý trạng thái runtime.

Những thành phần này thường có chi phí khởi tạo đáng kể và được thiết kế để tái sử dụng. Tạo mới chúng cho từng request có thể làm tăng số thread, socket, connection và lượng bộ nhớ; đồng thời làm mất lợi ích của pooling và kết nối lâu dài.

Thành phần dùng chung phải có quy tắc đồng thời rõ ràng. Chỉ chia sẻ một client hoặc cache giữa nhiều thread khi API của nó hỗ trợ sử dụng đồng thời. Nếu một đối tượng không an toàn giữa các thread, hãy giới hạn quyền truy cập hoặc tạo đối tượng theo phạm vi phù hợp.

Khi ứng dụng dừng, cần thực hiện shutdown có kiểm soát:

1. Ngừng nhận request mới và ngừng lên lịch công việc mới.
2. Cho request và tác vụ đang chạy một khoảng thời gian hữu hạn để hoàn tất.
3. Hủy hoặc ngắt những công việc còn lại khi hết thời gian chờ.
4. Đóng client, pool, scheduler và các tài nguyên dùng chung theo thứ tự phụ thuộc.
5. Ghi nhận những công việc không thể kết thúc và tài nguyên chưa giải phóng để phục vụ điều tra.

Không đóng connection pool, executor hoặc client dùng chung trong handler của một request. Một request không sở hữu vòng đời của các thành phần này.

### 2.4. So sánh các phạm vi

| Phạm vi | Thời điểm bắt đầu | Thời điểm kết thúc | Ví dụ | Rủi ro khi quản lý sai |
|---|---|---|---|---|
| Request | Khi nhận một request | Khi request hoàn tất, lỗi hoặc bị hủy | Request context, transaction, buffer tạm, connection được mượn | Giữ tài nguyên sau response hoặc đóng nhầm tài nguyên dùng chung |
| Tác vụ | Khi đưa một công việc vào thực thi | Khi công việc hoàn tất, lỗi, hết deadline hoặc bị hủy | Stream, file tạm, buffer xử lý message | Tác vụ dùng context đã hết hạn hoặc không giải phóng khi bị hủy |
| Ứng dụng | Khi khởi tạo ứng dụng/thành phần | Khi shutdown thành phần sở hữu | Connection pool, HTTP client, executor, cache | Tạo lặp lại, tăng số lượng tài nguyên hoặc không đóng khi shutdown |

Một số tài nguyên có phạm vi nhỏ hơn request, chẳng hạn một stream chỉ dùng trong một thao tác đọc. Ngược lại, một tác vụ có thể chứa nhiều thao tác con với vòng đời riêng. Hãy chọn phạm vi nhỏ nhất đủ đáp ứng công việc và đặt chủ sở hữu ở nơi có thể bảo đảm kết thúc vòng đời.

## 3. Quy tắc sở hữu, mượn và giải phóng

### 3.1. Phân biệt sở hữu với sử dụng

Một thành phần có thể sử dụng tài nguyên mà không sở hữu vòng đời của tài nguyên đó. Ví dụ, handler mượn connection từ pool; request sử dụng HTTP client cấp ứng dụng; một tác vụ dùng executor do runtime quản lý. Quyền sử dụng không tự động trao quyền đóng thành phần được chia sẻ.

Với mỗi tài nguyên, cần xác định:

- **Chủ sở hữu:** thành phần chịu trách nhiệm tạo hoặc mượn tài nguyên và bảo đảm kết thúc lượt sử dụng.
- **Người sử dụng:** thành phần thực hiện công việc trên tài nguyên.
- **Cách kết thúc:** đóng, trả về pool, hủy tác vụ, xóa file tạm hoặc để bộ quản lý bộ nhớ thu hồi đối tượng.
- **Quyền chuyển giao:** nếu chuyển tài nguyên sang tác vụ khác, phải xác định thời điểm bên nhận bắt đầu chịu trách nhiệm.

Tránh để nhiều thành phần cùng nghĩ rằng mình là chủ sở hữu. Điều đó có thể dẫn đến đóng hai lần, sử dụng sau khi đóng hoặc không thành phần nào giải phóng tài nguyên.

### 3.2. Giải phóng xác định

Đối với file, socket, stream, statement, lock và các handle native, hãy giải phóng ngay khi kết thúc sử dụng. Trong Java, ưu tiên `try-with-resources` cho đối tượng triển khai `AutoCloseable`; dùng `finally` khi API không hỗ trợ cơ chế này. Không dựa vào garbage collector để đóng file hoặc socket đúng thời điểm.

Heap object được garbage collector thu hồi khi không còn tham chiếu có thể truy cập. Tuy nhiên, một đối tượng không còn hữu ích về mặt nghiệp vụ vẫn có thể bị giữ lại bởi cache, collection tĩnh, listener, `ThreadLocal`, callback hoặc task chưa hoàn tất. Vì thế, quản lý heap vẫn cần kiểm soát tham chiếu và giới hạn dung lượng, dù không gọi `close()` cho từng object thông thường.

Off-heap và direct buffer sử dụng bộ nhớ ngoài heap. Chúng làm giảm một số chi phí sao chép hoặc áp lực GC trong trường hợp phù hợp, nhưng vẫn tiêu thụ bộ nhớ của tiến trình. Hãy dùng API quản lý buffer hoặc pool theo đúng hợp đồng của thư viện, trả buffer về pool sau khi dùng và tránh giữ tham chiếu tới buffer đã trả. Không tự gọi cơ chế giải phóng nội bộ hoặc không được hỗ trợ của JVM.

Thread không được thu hồi bằng cách đóng một handle như file. Cần kết thúc công việc, yêu cầu thread dừng theo cơ chế hợp tác và shutdown executor sở hữu thread. CPU cũng không phải tài nguyên có thể `close()`; ứng dụng kiểm soát CPU bằng cách giới hạn lượng công việc đồng thời, tránh vòng lặp không cần thiết và dừng công việc khi hết deadline hoặc bị hủy.

### 3.3. Xử lý mọi đường kết thúc

Vòng đời phải được bảo đảm trong cả bốn trường hợp: thành công, exception, timeout và cancellation. Một đường kết thúc bất thường không được bỏ qua bước trả tài nguyên.

```java
Path temporaryFile = createTemporaryFile();
try {
    processUpload(temporaryFile);
} finally {
    Files.deleteIfExists(temporaryFile);
}
```

Ví dụ trên minh họa việc xóa file tạm ngay cả khi xử lý upload thất bại. Trong hệ thống thực tế, cần xác định thêm cách dọn file còn sót sau khi tiến trình bị kill đột ngột, chẳng hạn lưu file theo thư mục có thời hạn và có một tiến trình dọn dẹp an toàn.

## 4. Giới hạn tài nguyên và kiểm soát tải

Giải phóng đúng thời điểm vẫn chưa đủ nếu hệ thống cho phép tạo tài nguyên không giới hạn. Mỗi loại tài nguyên cần có giới hạn số lượng, dung lượng hoặc thời gian sử dụng phù hợp với khả năng của ứng dụng và các dependency.

| Tài nguyên | Cách giới hạn thường dùng | Chỉ số cần theo dõi |
|---|---|---|
| CPU | Giới hạn số công việc chạy đồng thời, chia nhỏ tác vụ, đặt deadline | CPU usage, thời gian chạy, tỷ lệ throttling |
| Heap | Giới hạn kích thước request, cache có max size/weight, tránh giữ object lâu | Heap used/committed, allocation rate, GC pause |
| Off-heap | Giới hạn direct buffer và pool, đặt kích thước buffer hợp lý | Direct/mapped memory, RSS của tiến trình |
| Thread | Dùng executor có số thread và queue hữu hạn | Live thread, queue depth, thời gian chờ |
| File/socket | Đóng handle, giới hạn số thao tác đồng thời, đặt timeout | Open file descriptor, socket state, lỗi mở tài nguyên |
| Connection | Giới hạn pool, thời gian chờ mượn và thời gian giữ connection | Active/idle connection, pending borrower, acquire latency |
| Buffer | Giới hạn số lượng và kích thước, trả buffer về pool đúng một lần | Buffer in-use, pool utilization, allocation rate |

### 4.1. Giới hạn đồng thời và hàng đợi

Thread pool giúp kiểm soát số công việc chạy cùng lúc. Hàng đợi hữu hạn giúp giới hạn lượng công việc đang chờ. Nếu hàng đợi không giới hạn, khi tốc độ request đến cao hơn tốc độ xử lý, backlog có thể tiếp tục tăng và chiếm heap cho đến khi ứng dụng suy giảm hoặc hết bộ nhớ.

Ví dụ một executor có số thread và hàng đợi hữu hạn:

```java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        8,
        32,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Các con số chỉ là ví dụ cấu hình, không phải giá trị mặc định phù hợp cho mọi hệ thống. Với `ThreadPoolExecutor` dùng hàng đợi có giới hạn như trên, executor dùng core thread trước, đưa công việc vào queue, rồi mới tăng số thread đến mức tối đa khi queue đầy. Khi không còn khả năng nhận công việc, `AbortPolicy` ném `RejectedExecutionException`; ứng dụng cần xử lý tình huống này thành phản hồi quá tải hoặc cơ chế backpressure phù hợp.

Không nên tăng số thread hoặc dung lượng queue chỉ để che giấu việc xử lý chậm. Nhiều thread hơn có thể làm tăng context switching, stack memory và áp lực lên dependency. Queue lớn hơn có thể khiến request chờ lâu hơn, hết deadline trước khi được xử lý và tạo thêm công việc vô ích.

### 4.2. Ước lượng nhu cầu đồng thời

Định luật Little cho quan hệ trung bình giữa số công việc đang ở trong hệ thống, tốc độ đến và thời gian lưu lại:

\[
L = \lambda \times W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `λ` là tốc độ đến trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Ví dụ, nếu một hệ thống xử lý 200 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,25 giây, số request trung bình đang được xử lý hoặc chờ là khoảng 50.

Đây là ước lượng trung bình để bắt đầu thiết kế. Khi chọn giới hạn thực tế, cần xét thêm lưu lượng đỉnh, phân bố thời gian xử lý, độ trễ p95/p99, giới hạn của database hoặc dịch vụ phụ thuộc và phần dự phòng khi có sự cố. Không lấy một con số trung bình làm giới hạn thread hoặc connection mà không kiểm thử tải.

### 4.3. Timeout và deadline

Timeout ngăn một hoạt động giữ tài nguyên vô thời hạn. Các lớp timeout thường cần được cấu hình riêng:

- Timeout chờ mượn connection từ pool.
- Timeout thiết lập kết nối tới dịch vụ từ xa.
- Timeout đọc và ghi socket.
- Timeout thực thi truy vấn hoặc một thao tác nghiệp vụ.
- Deadline tổng thể của request hoặc tác vụ.

Deadline tổng thể nên được truyền xuyên suốt các bước xử lý. Mỗi bước dùng phần thời gian còn lại thay vì tự bắt đầu một timeout đầy đủ mới. Nếu một request có ngân sách 2 giây và đã tiêu tốn 1,5 giây ở các bước trước, lời gọi tiếp theo chỉ còn tối đa khoảng 0,5 giây, chưa kể phần dự phòng cần dành cho trả kết quả.

Timeout không luôn tự dừng được mã đang chạy. Một thao tác CPU-bound phải chủ động kiểm tra deadline hoặc trạng thái hủy. Một lời gọi I/O cần timeout ở API hoặc driver tương ứng. Nếu chỉ hết thời gian chờ ở thread gọi mà công việc bên dưới vẫn chạy, hệ thống có thể tiếp tục tiêu thụ thread, connection và CPU sau khi người gọi đã bỏ cuộc.

Retry cũng tiêu thụ tài nguyên. Chỉ retry khi thao tác có thể lặp an toàn hoặc có cơ chế idempotency; dùng backoff và jitter, giới hạn số lần thử, đồng thời giữ nguyên deadline tổng thể. Retry đồng loạt khi dependency đang quá tải có thể tạo retry storm và làm sự cố nặng hơn.

## 5. Theo dõi tài nguyên ở JVM và container

Không nên chỉ nhìn một chỉ số CPU hoặc heap để kết luận ứng dụng đang khỏe. Cần kết hợp chỉ số ở ba lớp: runtime, container/tiến trình và nghiệp vụ.

### 5.1. Chỉ số JVM

- **Heap:** dung lượng đã dùng, đã cấp phát và giới hạn; tốc độ cấp phát object; xu hướng heap sau các chu kỳ GC; thời gian và tần suất GC.
- **Off-heap:** dung lượng direct/mapped buffer, bộ nhớ native do thư viện sử dụng và xu hướng tăng theo thời gian.
- **Thread:** số thread sống, thread đang runnable, blocked hoặc waiting; số thread của từng executor; queue depth và thời gian chờ.
- **Connection pool:** số connection active/idle, số lượt chờ, thời gian acquire và thời gian giữ connection.
- **Tác vụ:** số tác vụ đang chạy, đang chờ, quá hạn, bị hủy và thời gian xử lý theo loại công việc.

### 5.2. Chỉ số tiến trình và container

Giới hạn heap `-Xmx` không phải toàn bộ giới hạn bộ nhớ của container. Bộ nhớ tiến trình còn gồm metaspace, code cache, stack của thread, direct buffer, vùng native do thư viện cấp phát và các vùng ánh xạ file. Vì vậy, một JVM có heap còn trống vẫn có thể tiến gần giới hạn memory của container hoặc bị hệ điều hành kết thúc do thiếu bộ nhớ.

Theo dõi thêm:

- RSS hoặc working set của tiến trình/container so với memory limit.
- CPU usage so với CPU quota và thời gian bị throttling.
- Số file descriptor đang mở và số socket theo trạng thái.
- Sự kiện OOM kill, restart và các lần container bị giới hạn tài nguyên.

Khi chạy trong container, hãy kiểm tra giới hạn thực tế mà runtime nhìn thấy và cách JVM nhận diện cgroup. Đặt heap tối đa quá sát memory limit có thể không còn chỗ cho thread stack, direct memory và native allocation.

### 5.3. Chỉ số nghiệp vụ

Ghép metrics tài nguyên với lưu lượng và độ trễ request: số request đang xử lý, throughput, tỷ lệ lỗi, timeout, latency p50/p95/p99, queue wait time và thời gian xử lý của dependency. Nếu queue depth tăng cùng lúc latency tăng nhưng CPU thấp, hệ thống có thể đang chờ I/O hoặc bị nghẽn ở pool. Nếu CPU và tỷ lệ throttling tăng, giới hạn CPU hoặc tác vụ tính toán nặng có thể là nguyên nhân.

Nên dùng nhãn metrics có số lượng giá trị hữu hạn, chẳng hạn loại tác vụ hoặc tên pool. Không dùng request ID, user ID hay URL chứa tham số làm nhãn có cardinality cao; điều đó có thể khiến chính hệ thống metrics tiêu thụ quá nhiều bộ nhớ.

## 6. Nhận diện nghẽn và rò rỉ tài nguyên

Một dấu hiệu đơn lẻ chưa đủ để kết luận có rò rỉ. Hãy quan sát xu hướng theo thời gian, đối chiếu với tải, thời điểm deploy và các thay đổi cấu hình.

| Triệu chứng | Bằng chứng nên kiểm tra | Hướng điều tra ban đầu |
|---|---|---|
| Heap tăng liên tục qua các chu kỳ GC | Heap sau GC, heap dump, retained size | Tìm collection hoặc cache tăng không giới hạn, listener không được gỡ, `ThreadLocal` hoặc task giữ tham chiếu lâu |
| Bộ nhớ tiến trình tăng nhưng heap ổn định | RSS, direct buffer, native memory, thread count | Kiểm tra off-heap, native library, stack của thread và vùng memory mapping |
| Số thread tăng theo thời gian | Thread count, thread dump, tên và stack của thread | Tìm executor được tạo lặp lại, thread không kết thúc hoặc tác vụ bị chặn |
| Mở file/socket thất bại | File descriptor, socket state, stack mở tài nguyên | Kiểm tra mọi nhánh đóng file/socket, giới hạn hệ điều hành và các kết nối treo |
| Connection pool cạn | Active connection, pending borrower, acquire latency | Tìm truy vấn chậm, connection giữ quá lâu, transaction kéo dài hoặc đường lỗi không trả connection |
| CPU cao hoặc bị throttling | CPU usage, quota, runnable thread, profile | Tìm vòng lặp tốn CPU, xử lý lặp, serialization nặng hoặc mức đồng thời quá cao |
| Queue tăng và tác vụ ngày càng trễ | Queue depth, queue wait, arrival rate, service time | Xác định tốc độ đến vượt tốc độ xử lý; giới hạn tải, backpressure hoặc giảm công việc |

Một quy trình điều tra có thể thực hiện như sau:

1. Xác định thời điểm bắt đầu bất thường và lưu lượng tại thời điểm đó.
2. Xem chỉ số theo đúng loại tài nguyên, đồng thời kiểm tra giới hạn JVM, container và hệ điều hành.
3. Chụp heap dump, thread dump hoặc số liệu native/file descriptor khi phù hợp và được phép trong môi trường vận hành.
4. Tìm thành phần tạo, giữ hoặc mượn tài nguyên; kiểm tra các đường thành công, exception, timeout và cancellation.
5. Sửa vòng đời hoặc giới hạn gây ra vấn đề, rồi kiểm thử lại với tải đại diện và theo dõi xu hướng sau thay đổi.

Đối với connection pool, không tăng `maxPoolSize` ngay khi thấy pool cạn. Trước hết hãy xác định connection có đang được giữ trong lúc chờ một dịch vụ khác, truy vấn có chậm, transaction có quá dài hoặc một đường code quên trả connection hay không. Tăng pool vượt quá khả năng database có thể làm database quá tải và kéo dài thời gian xử lý của toàn hệ thống.

Đối với socket, trạng thái `TIME_WAIT` có thể xuất hiện bình thường sau khi kết nối TCP đóng. Cần phân biệt trạng thái mạng bình thường với handle vẫn đang được tiến trình giữ mở; chỉ số socket cần được đọc cùng số file descriptor và hành vi kết nối của ứng dụng.

## 7. Các lỗi thiết kế thường gặp

- **Tạo pool trong mỗi request:** mỗi request tạo thêm thread, connection hoặc client, khiến tổng số tài nguyên tăng theo tải. Hãy khởi tạo thành phần dùng chung ở cấp ứng dụng.
- **Giữ connection trong toàn bộ request:** connection bị chiếm dụng khi code đang xử lý việc không cần database. Thu hẹp transaction và thời gian mượn connection.
- **Đưa request object vào tác vụ nền:** tác vụ có thể dùng context đã hết hạn hoặc giữ lại nhiều object. Chuyển dữ liệu cần thiết sang một message/DTO độc lập.
- **Dùng queue không giới hạn:** backlog chiếm heap và tăng thời gian chờ. Dùng queue hữu hạn, backpressure và chính sách từ chối có kiểm soát.
- **Chỉ đặt timeout ở phía caller:** thao tác I/O hoặc công việc bên dưới vẫn có thể tiếp tục chạy. Đặt timeout ở lớp thực thi và hỗ trợ cancellation.
- **Dựa vào GC để đóng file hoặc socket:** thời điểm GC không xác định. Đóng handle ngay sau khi sử dụng.
- **Trả buffer về pool quá sớm hoặc nhiều lần:** thành phần khác có thể đọc dữ liệu đã bị ghi đè hoặc pool bị hỏng. Quy định rõ quyền sở hữu và chỉ trả buffer khi không còn người sử dụng.
- **Không shutdown executor:** thread và tác vụ có thể giữ JVM sống hoặc tiếp tục giữ tài nguyên sau khi ứng dụng ngừng nhận request. Chủ sở hữu cấp ứng dụng phải quản lý shutdown.
- **Retry vô hạn hoặc đồng loạt:** retry làm tăng tải lên dependency đang lỗi. Dùng số lần thử hữu hạn, backoff, jitter và deadline.

## 8. Quy trình chọn phạm vi và kiểm tra vòng đời

Khi thiết kế một tính năng, có thể áp dụng trình tự sau:

1. Liệt kê tài nguyên mà tính năng cần: bộ nhớ, buffer, thread, file, socket, connection và các client.
2. Xác định công việc cần tài nguyên: một thao tác, một request, một tác vụ nền hay toàn bộ ứng dụng.
3. Chọn chủ sở hữu có thể kiểm soát thời điểm kết thúc; phân biệt tài nguyên tự tạo với tài nguyên mượn từ pool.
4. Đặt giới hạn dung lượng, số lượng, mức đồng thời và thời gian chờ.
5. Xác định cách kết thúc cho thành công, exception, timeout, cancellation và shutdown.
6. Bổ sung metrics để quan sát số lượng, thời gian giữ, thời gian chờ và mức sử dụng.
7. Kiểm thử dưới tải, khi dependency chậm, khi tác vụ bị hủy và khi ứng dụng shutdown.

Trước khi đưa tính năng vào vận hành, hãy tự kiểm tra:

- Tài nguyên có một chủ sở hữu rõ ràng và phạm vi vòng đời phù hợp không?
- Tài nguyên mượn từ pool có luôn được trả lại không?
- Có đường lỗi hoặc cancellation nào bỏ qua bước giải phóng không?
- Queue, cache, pool, buffer và mức đồng thời có giới hạn không?
- Timeout có được truyền xuyên suốt và có dừng được công việc bên dưới không?
- Tác vụ nền có phụ thuộc vào request context đã hết hạn không?
- Tài nguyên cấp ứng dụng có được shutdown theo thứ tự và trong thời gian hữu hạn không?
- Metrics có đủ để phân biệt nghẽn CPU, heap, off-heap, thread, file/socket và connection không?

## 9. Kết luận

Tài nguyên theo request phù hợp với công việc kết thúc cùng request; tài nguyên theo tác vụ thuộc về công việc có thể tiếp tục độc lập; tài nguyên cấp ứng dụng phục vụ nhiều request và tác vụ cho đến khi thành phần sở hữu shutdown. Phân định đúng ba phạm vi này giúp tránh đóng nhầm tài nguyên dùng chung, giữ tài nguyên quá lâu và tạo tài nguyên không giới hạn.

Một thiết kế runtime ổn định cần kết hợp quyền sở hữu rõ ràng, giải phóng xác định, giới hạn tải, timeout có thể thực thi và metrics ở cả JVM lẫn container. Khi các quy tắc đó được áp dụng nhất quán, ứng dụng có thể xử lý tải đồng thời, dừng công việc an toàn và tìm nguyên nhân nghẽn hoặc rò rỉ dựa trên bằng chứng vận hành.
