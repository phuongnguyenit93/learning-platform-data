# Phát hiện connection leak và pool starvation

Khi request chờ lâu tại `DataSource.getConnection()`, ứng dụng thường bị gọi là “hết connection”. Nhưng biểu hiện này có thể đến từ nhiều nguyên nhân: code mượn connection rồi quên trả, transaction giữ connection quá lâu, database đang xử lý chậm, pool quá nhỏ so với tải hoặc một nhóm task chờ lẫn nhau. Tăng `maximumPoolSize` có thể làm triệu chứng biến mất trong chốc lát nhưng cũng có thể đẩy database vào tình trạng quá tải nặng hơn.

Để xử lý đúng, cần phân biệt:

- **Connection leak:** borrower lấy connection nhưng không trả lại đúng lúc hoặc không bao giờ trả.
- **Pool starvation:** không còn connection idle để cấp cho borrower mới; các borrower phải chờ hoặc timeout.
- **Database saturation:** database không xử lý thêm connection/query hiệu quả do CPU, I/O, lock, session limit hoặc tài nguyên khác đã bão hòa.

Ba hiện tượng có thể xảy ra cùng lúc. Một leak làm pool starvation; database chậm kéo dài borrow duration và cũng làm pool starvation; pool nhỏ có thể starvation dù không có leak và database vẫn còn capacity.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là quan sát vòng đời connection, tìm nguyên nhân pool cạn và phục hồi mà không làm database quá tải.

## 1. Phân biệt leak, starvation và database saturation

| Hiện tượng | Điều đang xảy ra | Dấu hiệu thường gặp |
|---|---|---|
| Connection leak | Connection được borrow nhưng thiếu đường close hoặc bị giữ ngoài scope cần thiết | Active tăng, idle giảm, borrow duration dài; có thể không giảm sau khi request kết thúc |
| Pool starvation | Không còn connection idle để cấp ngay | Active gần maximum, pending borrowers tăng, acquisition latency và timeout tăng |
| Database saturation | Database phản hồi chậm hoặc từ chối thêm công việc | Query/transaction duration tăng, lock wait, DB CPU/I/O hoặc session count cao |
| Pool undersized | Capacity pool thấp hơn concurrency cần thiết dù connection được trả đúng | Active thường xuyên chạm max trong giờ cao điểm, borrow duration bình thường, DB còn headroom |
| Connection churn | Pool liên tục tạo/hủy physical connection | Creation/validation/eviction rate cao, latency tăng khi tạo connection |

Pool starvation là trạng thái của pool, không phải root cause. Leak là một nguyên nhân có thể gây starvation; database saturation và pool sizing cũng có thể gây cùng biểu hiện.

### 1.1. Một ví dụ đơn giản

Giả sử pool có 10 connection:

- 10 request cùng borrow connection.
- 4 request chạy query bình thường.
- 3 request giữ connection trong lúc gọi HTTP.
- 2 request đang chờ lock ở database.
- 1 request quên close sau exception.

Request thứ 11 phải chờ dù chỉ một phần connection đang chạy query. Tăng pool lên 20 có thể cấp thêm connection cho request mới, nhưng nếu mỗi request lại giữ connection lâu hơn, database có thể nhận nhiều session và query đồng thời hơn mức chịu tải.

## 2. Connection pool là một ngân sách hữu hạn

Pool quản lý một số lượng physical connection có giới hạn. Khi borrower gọi `getConnection()`, pool cấp một logical handle. Khi borrower gọi `close()`, logical handle kết thúc và physical connection thường trở lại idle pool nếu còn hợp lệ.

Các nhóm trạng thái thường được theo dõi:

- **Active/in-use:** connection đang được borrower giữ.
- **Idle/available:** connection sẵn sàng được cấp.
- **Total:** tổng physical connection đang được pool quản lý.
- **Pending/waiting:** borrower đang chờ một connection.
- **Creating/validating:** connection đang được tạo hoặc kiểm tra, tùy metric pool.

Ở trạng thái ổn định, quan hệ cơ bản là:

\[
\text{total} \approx \text{active} + \text{idle}
\]

Một số pool có trạng thái trung gian như creating, evicting hoặc reserved, nên metric có thể không khớp tuyệt đối tại mọi thời điểm.

### 2.1. Pool starvation nhìn từ luồng borrow

~~~text
Request / worker
      |
      | getConnection()
      v
Connection pool
      |
      +---- Có idle connection? ---- Có ----> Cấp logical handle
      |
      +---- Không ---------------------------> Xếp borrower vào hàng chờ
                                                |
                                                +--> close() trả connection
                                                |       |
                                                |       v
                                                +---- Đánh thức borrower
                                                |
                                                +--> acquisition timeout
~~~

Khi mọi connection đều active, pool không thể cấp thêm cho tới khi có connection được trả, một physical connection mới được tạo hoặc acquisition timeout xảy ra. Pool có thể giới hạn pending waiters hoặc hành xử khác nhau theo implementation.

## 3. Dấu hiệu connection leak

Một connection leak có thể là leak vĩnh viễn hoặc “leak theo thời gian”: connection cuối cùng được trả nhưng bị giữ lâu hơn cần thiết.

Dấu hiệu đáng chú ý:

- Active connections tăng dần và không giảm về baseline sau khi tải hạ.
- Idle connections liên tục bằng 0 trong khi pending borrowers tăng.
- Borrow duration có đuôi dài; một số connection bị giữ lâu hơn thời gian nghiệp vụ hợp lý.
- Leak detection log chỉ ra stack trace nơi connection được mượn.
- Pool acquisition timeout xuất hiện dù query bình thường không dài.
- Thread dump cho thấy thread giữ connection trong lúc chờ HTTP, queue, lock hoặc future.
- Active count cao hơn số query đang chạy tại database.

Không kết luận leak chỉ vì active connection cao. Trong một burst hợp lệ, nhiều request có thể đồng thời sử dụng connection và trả lại ngay sau đó. Cần quan sát xu hướng, borrow duration và trạng thái sau khi tải giảm.

### 3.1. Các đường code thường gây leak

1. Gọi `getConnection()` rồi return sớm trước `close()`.
2. Exception xảy ra trước đoạn cleanup.
3. `ResultSet`/`Statement` được trả ra ngoài repository và giữ connection sống lâu.
4. Connection được lưu trong field hoặc static collection.
5. Callback bất đồng bộ dùng connection sau khi request scope kết thúc.
6. Task bị cancel nhưng cleanup không chạy.
7. Transaction mở trong lúc chờ network hoặc message broker.
8. Code unwrap physical connection rồi làm pool mất dấu lifecycle.
9. Cleanup trong `finally` ném exception hoặc không được thực thi do control flow sai.
10. Một code path quên close sau retry hoặc fallback.

## 4. Dùng try-with-resources để ngăn leak

Mỗi lần borrow cần có một owner rõ ràng và một điểm close chắc chắn:

~~~java
public Optional<Customer> findById(long id) throws SQLException {
    String sql = "select id, name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }
            return Optional.of(new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name")));
        }
    }
}
~~~

Connection, Statement và ResultSet được đóng cả khi return sớm hoặc exception. Caller nhận DTO độc lập với JDBC resource.

Không trả một `ResultSet`, `Statement` hoặc stream lazy còn phụ thuộc connection ra khỏi scope này. Nếu cần streaming, API phải thể hiện ownership và yêu cầu caller đóng resource; connection chỉ được trả về pool sau khi consumer hoàn tất.

### 4.1. Không nuốt exception cleanup

Try-with-resources giữ exception chính và gắn lỗi close vào suppressed exceptions. Khi log lỗi, kiểm tra cả `getSuppressed()` để không bỏ qua lỗi cleanup.

Nếu dùng `finally` thủ công, cần bảo đảm lỗi close không vô tình che exception ban đầu. Không bắt `SQLException` rồi bỏ qua chỉ để request trông như thành công.

## 5. Đo borrow duration và acquisition latency

Hai khoảng thời gian này giúp phân biệt pool chậm cấp connection với connection bị giữ lâu:

- **Acquisition latency:** từ lúc gọi `getConnection()` đến lúc nhận được handle hoặc timeout.
- **Borrow duration:** từ lúc nhận handle đến lúc logical connection được close.

Query duration chỉ là một phần của borrow duration. Nếu borrow duration dài hơn nhiều so với tổng query time, connection có thể đang bị giữ khi ứng dụng làm công việc khác.

Ví dụ timeline:

~~~text
getConnection()      query       HTTP wait        close()
      |----------------|-------------|---------------|
      <----------- borrow duration ----------------->
      < acquisition >
~~~

Trong ví dụ này, query hoàn tất nhanh nhưng connection vẫn bị giữ trong HTTP wait. Pool mất capacity trong toàn bộ khoảng borrow duration.

### 5.1. Metrics cần thu thập

| Metric | Câu hỏi trả lời |
|---|---|
| Active connections | Có bao nhiêu connection đang được mượn? |
| Idle connections | Còn bao nhiêu connection cấp ngay được? |
| Total/max connections | Pool đang dùng bao nhiêu trên giới hạn? |
| Pending borrowers | Có bao nhiêu thread/task đang chờ? |
| Acquisition latency p50/p95/p99 | Borrower phải chờ bao lâu? |
| Acquisition timeout count | Bao nhiêu lần không lấy được connection đúng hạn? |
| Borrow duration p50/p95/p99 | Connection bị giữ bao lâu? |
| Long-held connection count | Có bao nhiêu borrow vượt ngưỡng cảnh báo? |
| Creation/validation/eviction rate | Pool có đang churn hoặc loại connection không? |
| Query/transaction duration | Database work có chậm lên không? |

Theo dõi theo pool name và workload class. Không đưa connection ID, user ID hoặc SQL parameter có cardinality cao vào metric label; dùng log/trace có sampling để điều tra từng request.

## 6. Leak detection: cảnh báo, không phải tự thu hồi

Nhiều pool hỗ trợ leak detection threshold. Nếu connection được giữ lâu hơn ngưỡng, pool có thể log cảnh báo và stack trace nơi connection được mượn.

Ví dụ khái niệm:

~~~text
Possible connection leak detected
Connection borrowed at:
  OrderRepository.createOrder(...)
  OrderService.checkout(...)
  RequestHandler.handle(...)
~~~

Stack trace giúp tìm điểm borrow, nhưng không tự chứng minh code đã leak. Một transaction hợp lệ có thể chạy lâu; query lớn, batch hoặc lock contention cũng có thể vượt ngưỡng.

Leak detection thường không tự đóng connection đang được ứng dụng sử dụng. Tự reclaim có thể làm task đang chạy dùng một connection đã bị trả cho borrower khác, gây lỗi transaction và dữ liệu. Hãy coi cảnh báo là tín hiệu điều tra, không phải cơ chế cleanup.

### 6.1. Chọn leak threshold

Ngưỡng cần lớn hơn thời gian giữ connection hợp lệ trong workload bình thường, nhưng đủ thấp để phát hiện bất thường trước khi pool cạn. Nếu đặt quá thấp, log noise tăng; nếu quá cao, cảnh báo đến muộn.

Nên so sánh threshold với borrow duration p95/p99 và transaction SLA. Cấu hình threshold không thay thế acquisition timeout, query timeout hoặc giới hạn transaction.

## 7. Phân tích thread dump khi pool starvation

Khi pool cạn, lấy thread dump trong lúc sự cố đang diễn ra. Tìm các thread:

- Đang chờ ở `DataSource.getConnection()` hoặc method borrow của pool.
- Đang chạy query/driver network read.
- Đang chờ lock ở database hoặc application lock.
- Đang gọi HTTP, publish message hoặc chờ queue trong khi giữ connection.
- Đang chờ `Future.get()`, `join()` hoặc task con.
- Bị block khi đóng/reset connection hoặc validation.

Thread dump cần được ghép với pool metrics và database activity. Chỉ nhìn thread `WAITING` không đủ để kết luận leak; thread chờ pool có thể là nạn nhân của một nhóm borrower đang giữ connection.

### 7.1. Một mẫu phân loại

| Thread state/stack | Hướng điều tra |
|---|---|
| Chờ pool condition/borrow queue | Pool hết idle connection; tìm active borrower |
| Driver socket read | Database/network chậm hoặc query đang chờ |
| Chờ application lock | Critical section đang giữ connection hoặc tạo lock cycle |
| Chờ HTTP client/future | Connection bị giữ qua công việc bên ngoài DB |
| Chờ task con trên cùng executor | Có thể là executor starvation hoặc nested task wait |
| Pool validation/connection creation | Database/network không cấp hoặc kiểm tra connection kịp |

Lấy nhiều thread dump cách nhau một khoảng ngắn. Nếu stack của một thread không thay đổi qua nhiều mẫu, đó là manh mối về nơi bị block; vẫn cần đối chiếu query, lock và pool metrics.

## 8. Database saturation có thể giả dạng leak

Nếu database CPU cao, I/O chậm, lock contention hoặc session limit gần chạm, query và transaction kéo dài. Connection ở phía ứng dụng vẫn active lâu hơn dù borrower có close đúng.

Kiểm tra:

- Database CPU, memory, I/O latency và storage queue.
- Số session/connection trên database và giới hạn cấu hình.
- Query duration, slow query, execution plan.
- Lock wait, deadlock và transaction age.
- Replication lag hoặc resource contention theo workload.
- Network latency giữa application và database.

Nếu query duration tăng đồng thời borrow duration tăng, nguyên nhân có thể ở database. Nếu query duration bình thường nhưng borrow duration cao, tìm phần thời gian ngoài query.

Không tăng pool size chỉ vì pending borrowers cao. Nếu database đã bão hòa, thêm connection có thể tăng context switching, lock contention và queue phía database, khiến throughput giảm.

## 9. Pool undersized và sizing theo ngân sách database

Một pool có thể starvation mà không có leak. Nếu tất cả connection được trả đúng lúc nhưng tải đồng thời thường xuyên vượt capacity pool, borrower vẫn phải chờ.

Khi cân nhắc tăng pool:

1. Xác minh không có leak hoặc transaction giữ quá lâu.
2. Đo borrow duration và acquisition latency trong giờ cao điểm.
3. Kiểm tra database còn CPU/I/O/lock/session headroom.
4. Tính tổng connection từ tất cả replica và service.
5. Tăng từng bước và đo throughput, latency, DB saturation.

Tổng giới hạn kết nối phải tính trên toàn hệ thống:

\[
\text{potential DB connections}
=
\sum_{\text{replica}}\text{pool max size}
+
\text{other services/jobs/admin reserve}
\]

Ví dụ 6 replica, mỗi replica pool tối đa 20, có thể tạo tối đa 120 connection chỉ từ service này. Nếu database chỉ dành 150 connection cho workload ứng dụng, cần dành phần còn lại cho migration, monitoring, background jobs và service khác.

### 9.1. Dùng Little's Law để hiểu concurrency

Ở trạng thái ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- L: số connection trung bình đang được giữ.
- λ: tốc độ transaction/request cần connection mỗi giây.
- W: thời gian trung bình giữ connection, tính bằng giây.

Ví dụ, nếu hệ thống thực hiện 80 transaction/giây và mỗi transaction giữ connection trung bình 0,1 giây, số connection active trung bình theo mô hình đơn giản khoảng 8. Peak load, phân bố tail latency và burst cần headroom bổ sung. Công thức này giúp ước lượng nhu cầu; nó không phải công thức tự động chọn pool max size vì database có giới hạn concurrency riêng.

### 9.2. Pool size không phải số thread

Không cần đặt pool size bằng số thread hoặc số CPU core. Nhiều thread có thể chờ connection; điều đó không có nghĩa database xử lý hiệu quả nếu tăng số connection. Hãy chọn pool size theo throughput database đo được, thời gian giữ connection, transaction mix và tổng budget của database.

## 10. Nested acquisition có thể gây starvation kiểu deadlock

Một lỗi khó thấy xảy ra khi task đang giữ một connection rồi gọi component khác cần borrow connection thứ hai từ cùng pool.

Ví dụ pool có 10 connection:

1. 10 request đều borrow một connection.
2. Mỗi request gọi service con cần borrow thêm một connection.
3. Cả 10 request chờ connection thứ hai.
4. Không request nào trả connection thứ nhất vì đang chờ service con.

Pool không còn connection idle để cấp. Đây là pool-level resource deadlock/starvation.

~~~text
Request A giữ C1 ---- waits for C2
Request B giữ C2 ---- waits for C3
...
Request J giữ C10 --- waits for another connection
Pool idle = 0
~~~

Tránh nested borrow bằng cách:

- Truyền connection hiện có qua các hàm đồng bộ thuộc cùng transaction thay vì borrow thêm.
- Tách công việc thành các transaction ngắn, tuần tự.
- Không gọi repository/service khác mà âm thầm lấy connection thứ hai trong khi đang giữ connection thứ nhất.
- Nếu thực sự cần nhiều connection, thiết kế capacity và thứ tự acquire rõ ràng, có timeout và kiểm thử tải.

Tăng pool size không phải cách sửa bền vững nếu số nested borrow không bị giới hạn.

## 11. Giữ connection qua async boundary

Connection không nên được truyền sang callback hoặc task khác rồi đóng ở nơi không còn kiểm soát lifetime.

Mẫu rủi ro:

~~~java
Connection connection = dataSource.getConnection();
return remoteCallAsync()
        .thenApply(result -> queryWith(connection, result))
        .whenComplete((result, failure) -> closeQuietly(connection));
~~~

Connection bị giữ trong suốt thời gian remote call. Nếu future không hoàn tất hoặc callback bị hủy, connection có thể bị giữ lâu. Ngoài ra, connection có thể được dùng từ thread khác với transaction state không được đồng bộ.

Ưu tiên:

~~~java
RemoteInput input = fetchRemoteInput();

try (Connection connection = dataSource.getConnection()) {
    return queryWith(connection, input);
}
~~~

Nếu cần async DB operation, task DB tự borrow và close connection trong task scope. Không truyền logical connection qua callback trừ khi có một owner/scope đảm bảo task hoàn tất trước khi close và driver/pool cho phép cách dùng đó.

## 12. Timeout phải giới hạn đúng giai đoạn

Các timeout khác nhau xử lý các đoạn khác nhau:

| Timeout | Tác dụng |
|---|---|
| Connection acquisition timeout | Giới hạn thời gian chờ pool cấp connection |
| Query/statement timeout | Yêu cầu database/driver giới hạn thời gian thực thi statement |
| Network/socket timeout | Giới hạn một số thao tác chờ mạng theo driver |
| Transaction timeout | Giới hạn lifetime transaction theo framework/database |
| Request deadline | Giới hạn tổng thời gian nghiệp vụ |
| Leak detection threshold | Cảnh báo connection bị giữ quá lâu |

Acquisition timeout không dừng query đã chạy. Query timeout không trả connection nếu application vẫn giữ handle sau khi query kết thúc. Request timeout cũng không tự rollback/close nếu cancellation không được truyền tới task đang giữ connection.

Khi timeout:

1. Ngừng công việc mới cần connection.
2. Yêu cầu task đang chạy hủy tại điểm an toàn.
3. Hủy statement/cancel query theo API hỗ trợ nếu cần.
4. Rollback transaction nếu còn hợp lệ.
5. Close logical connection trong owner scope.
6. Theo dõi xem pool active count có giảm và borrower có được đánh thức không.

Không dùng timeout như một cách reclaim connection từ một task vẫn đang sử dụng nó.

## 13. Kiểm tra pool metrics theo chuỗi thời gian

Một snapshot đơn lẻ thường không đủ. Thu thập các metric cùng timestamp:

~~~text
time       active  idle  pending  acquire_p95  borrow_p95  query_p95
10:00      12      8     0        2 ms         45 ms       30 ms
10:05      19      1     4        85 ms        130 ms      35 ms
10:10      20      0     18       900 ms       420 ms      40 ms
10:15      20      0     45       timeout      1.2 s       42 ms
~~~

Trong ví dụ, query p95 gần như không đổi nhưng borrow duration tăng mạnh. Điều này gợi ý connection bị giữ ở phần ngoài query hoặc có một nhóm borrower không hoàn tất. Nếu query p95 cũng tăng mạnh, cần điều tra database/network song song.

Các metric cần xem cùng nhau:

- Active/idle/total/max.
- Pending borrower count và acquisition timeout.
- Acquire latency và borrow duration.
- Query/transaction duration.
- DB session count, CPU, I/O, lock wait.
- Request rate, thread count, executor queue.
- Connection create/evict/validation failures.

## 14. Quy trình điều tra sự cố pool starvation

1. Xác nhận pool nào bị cạn và thời điểm bắt đầu.
2. Lấy active, idle, total, pending và acquisition latency.
3. Xem borrow duration p50/p95/p99 và leak detection log.
4. Lấy nhiều thread dump trong khi sự cố đang xảy ra.
5. Xác định borrower giữ connection lâu nhất và stack trace nơi borrow.
6. Kiểm tra thread đang query, chờ DB lock, gọi HTTP, chờ queue hay chờ future.
7. Đối chiếu query/transaction duration và DB CPU/I/O/session/lock metrics.
8. Kiểm tra nested acquisition hoặc task chờ nhau trong cùng pool.
9. Kiểm tra pool max size so với tổng database connection budget của mọi replica.
10. Giảm admission/concurrency nếu DB hoặc pool đang quá tải.
11. Sửa ownership/transaction scope hoặc điều chỉnh pool từng bước.
12. Xác nhận active count trở về baseline, pending giảm và acquisition latency phục hồi.

Không chỉ restart ứng dụng để xóa triệu chứng. Restart có thể đóng connection đang leak, nhưng nếu nguyên nhân code hoặc database latency còn nguyên, pool sẽ cạn lại.

## 15. Phòng ngừa bằng admission control và bulkhead

Pool là một semaphore tài nguyên hữu hạn. Nếu request đến nhanh hơn tốc độ connection được trả, hàng chờ sẽ tăng. Bounded concurrency ở tầng ứng dụng giúp ngăn quá nhiều request cùng chờ pool và giữ heap/thread.

Có thể:

- Giới hạn số request đồng thời cần DB.
- Dùng bounded executor cho background database jobs.
- Từ chối sớm với 429/503 khi hệ thống vượt capacity.
- Dùng queue bounded có deadline thay vì queue không giới hạn.
- Tách pool cho workload cần isolation, nhưng tính tổng connection budget trên database.
- Ưu tiên transaction ngắn và giảm round trip.

Không tạo một pool mới cho mỗi request hoặc tenant nhỏ nếu tất cả cùng kết nối tới một database. Nhiều pool độc lập có thể vượt database connection limit dù từng pool trông nhỏ.

## 16. Những sai lầm thường gặp

1. **Đồng nhất starvation với leak:** pool cạn không tự chứng minh connection bị rò.
2. **Tăng max pool size ngay:** có thể làm database bão hòa hơn.
3. **Chỉ nhìn active count:** không xem pending, borrow duration và DB latency.
4. **Dùng leak detection như auto-close:** cảnh báo không đồng nghĩa reclaim.
5. **Đặt leak threshold quá thấp:** tạo cảnh báo giả với transaction hợp lệ.
6. **Chỉ đo query duration:** bỏ qua thời gian giữ connection ngoài query.
7. **Giữ connection qua HTTP/queue/future:** làm giảm pool capacity.
8. **Nested borrow cùng pool:** tạo pool-level deadlock/starvation.
9. **Chia sẻ connection giữa task/thread:** transaction và session state có thể race.
10. **Dựa vào request timeout để close:** task/driver có thể vẫn đang chạy.
11. **Tăng pool theo số CPU/thread:** bỏ qua khả năng chịu tải của database.
12. **Mỗi replica cấu hình pool max độc lập mà không tính tổng:** vượt session budget toàn cụm.
13. **Bỏ qua thread dump:** không tìm được borrower đang giữ connection.
14. **Restart để chữa leak:** chỉ giải phóng tạm thời, không sửa ownership.
15. **Queue request DB không giới hạn:** thread, heap và latency cùng tăng.

## 17. Checklist phát hiện và xử lý leak/starvation

- Đã đo active, idle, total, max và pending borrowers.
- Đã đo acquisition latency và borrow duration theo percentile.
- Đã bật leak detection ở ngưỡng phù hợp và hiểu nó chỉ là cảnh báo.
- Connection, Statement và ResultSet được đóng bằng try-with-resources.
- Transaction được commit/rollback rõ ràng trước khi close.
- Không giữ connection qua network, queue hoặc callback dài.
- Không nested borrow cùng pool nếu không có capacity/ownership protocol.
- Thread dump được đối chiếu với pool và database metrics.
- Database CPU, I/O, lock wait và session limit được kiểm tra.
- Tổng pool max size của mọi replica nằm trong database connection budget.
- Admission control và queue có giới hạn.
- Acquisition/query/request timeout được cấu hình riêng theo giai đoạn.
- Load test bao gồm exception, cancellation, slow query, lock wait và burst concurrency.
- Sau sự cố, active/pending/acquisition latency trở về baseline và không tái diễn leak.

Connection leak và pool starvation đều làm request chờ connection, nhưng cách sửa phụ thuộc nguyên nhân. Khi đo cả acquisition latency lẫn borrow duration, kết hợp thread dump với database metrics, giữ transaction ngắn, close connection theo ownership và sizing pool trong ngân sách toàn database, ứng dụng có thể tìm đúng điểm nghẽn mà không chuyển áp lực từ pool sang database.
