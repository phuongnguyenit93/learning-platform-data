# Định cỡ pool theo năng lực database và thời gian giữ connection

## Mục tiêu

Connection pool giới hạn số kết nối vật lý mà ứng dụng có thể sử dụng đồng thời. Pool quá nhỏ làm request phải chờ lấy connection dù database còn năng lực; pool quá lớn có thể đẩy database vào tình trạng quá tải, tăng memory, context switching, lock contention và latency.

Định cỡ pool cần bắt đầu từ ngân sách connection an toàn của database, sau đó phân bổ cho tất cả service và replica. Tiếp theo, dùng throughput thực tế cùng thời gian ứng dụng giữ connection để ước lượng concurrency cần thiết. Cuối cùng, kiểm chứng bằng load test và metric trong production.

Sau bài học, người học có thể:

- Phân biệt connection vật lý với connection lease mà ứng dụng mượn từ pool.
- Tính ngân sách connection của một service từ giới hạn database và các workload khác.
- Nhân giới hạn pool theo số replica tối đa, kể cả rolling deployment và autoscaling.
- Dùng Little's Law để ước lượng số connection đang được giữ.
- Đo connection hold time và phân biệt nó với query execution time.
- Nhận biết pool saturation, database saturation và queueing.
- Thiết kế transaction ngắn, timeout và backpressure.
- Tránh deadlock khi một request cần giữ nhiều connection.
- Kiểm chứng pool size bằng load test, metric và runbook.

Các ví dụ dùng JDBC và HikariCP để minh họa. Tên cấu hình và hành vi lifecycle phải được đối chiếu với phiên bản pool đang triển khai. Những con số trong ví dụ là giả định để tính toán, không phải cấu hình phù hợp cho mọi database.

## 1. Connection pool quản lý lease và connection vật lý

Một JDBC DataSource có thể cấp connection từ pool thay vì mở kết nối vật lý mới cho mỗi lần gọi getConnection().

Khi ứng dụng gọi getConnection(), pool cấp một connection lease. Khi ứng dụng gọi Connection.close(), connection thường được trả về pool để tái sử dụng; nó không nhất thiết đóng TCP connection hoặc session vật lý tại database.

~~~text
Application request
       |
       | DataSource.getConnection()
       v
Connection pool
       |
       +---- idle physical connection
       |
       +---- leased connection ----> JDBC work
                                      |
                                      | Connection.close()
                                      v
                                  return to pool
~~~

Pool quản lý các connection vật lý, trạng thái idle/leased, thời gian chờ và chính sách loại bỏ connection. Ứng dụng quản lý lease: lấy connection, dùng trong phạm vi công việc và trả lại đúng lúc.

Phân biệt hai thao tác:

- Connection.close(): với pooled connection, thường trả lease về pool.
- DataSource hoặc pool close(): lifecycle owner đóng pool và giải phóng các connection vật lý do pool sở hữu.

Không giữ một connection lease lâu hơn phạm vi cần thiết. Một lease bị giữ có thể chiếm một slot pool dù thread đang chờ HTTP, xử lý JSON hoặc làm công việc CPU không cần database.

## 2. Giới hạn connection của database không phải ngân sách riêng của ứng dụng

Database thường có giới hạn số connection/session tối đa, nhưng không nên cấp toàn bộ giới hạn đó cho một service.

Một phần connection cần dành cho:

- Quản trị viên và công cụ vận hành.
- Monitoring, backup, migration và health check.
- Replication, failover hoặc thành phần nội bộ tùy database.
- Các service khác và workload batch.
- Tác vụ nền có cửa sổ chạy riêng.
- Headroom khi deploy, autoscaling hoặc sự cố.

Ngoài giới hạn cấu hình, database còn có giới hạn năng lực xử lý. Một database có thể chấp nhận 500 connection nhưng chỉ đạt throughput tốt với một số concurrency thấp hơn nhiều. Mỗi session có thể tiêu thụ memory, worker/process, lock state và chi phí lập lịch.

Vì vậy, cần xác định hai giới hạn riêng:

1. **Connection ceiling**: số connection database hoặc proxy cho phép.
2. **Sustainable concurrency**: số connection đồng thời database có thể xử lý mà vẫn giữ SLA về throughput và latency.

Ngân sách của ứng dụng phải nằm dưới cả hai giới hạn.

## 3. Tính ngân sách connection an toàn cho service

Đặt:

- C_db: giới hạn connection cấu hình hoặc quota của database/proxy.
- C_safe: concurrency database đã được kiểm chứng là bền vững với workload đại diện.
- C_admin: phần dành cho quản trị và khẩn cấp.
- C_ops: monitoring, migration, backup và tác vụ vận hành.
- C_other: ngân sách cho các service khác.
- C_background: workload batch hoặc tác vụ nền.
- C_headroom: phần dự phòng cho burst và thay đổi topology.

Ngân sách connection dành cho service đang thiết kế:

\[
C_{\text{service}} =
\min(C_{\text{db}}, C_{\text{safe}})
- C_{\text{admin}}
- C_{\text{ops}}
- C_{\text{other}}
- C_{\text{background}}
- C_{\text{headroom}}
\]

Nếu database có nhiều loại quota, ví dụ giới hạn theo user, role, database hoặc proxy, phải áp dụng giới hạn chặt nhất trên đường kết nối của service.

Không tính C_safe chỉ từ max_connections. C_safe cần được đo qua load test và quan sát database CPU, lock wait, I/O, query latency, memory và throughput.

### Ví dụ phân bổ

Giả sử database có giới hạn 150 connection. Load test cho thấy mức concurrency 110 là giới hạn vận hành phù hợp trước khi p99 query latency tăng mạnh. Nhóm vận hành dành:

| Hạng mục | Connection |
| --- | ---: |
| Quản trị và khẩn cấp | 8 |
| Monitoring, backup, migration | 7 |
| Các service khác | 30 |
| Background jobs | 10 |
| Headroom | 15 |
| Phần còn lại cho service đang thiết kế | 40 |

Trong ví dụ này:

\[
C_{\text{service}} = 110 - 8 - 7 - 30 - 10 - 15 = 40
\]

Mặc dù database cấu hình 150 connection, service chỉ được phân bổ tối đa 40 connection theo ngân sách đã chọn.

## 4. Nhân pool size với số replica tối đa

Pool size thường là giới hạn cho mỗi instance ứng dụng. Khi có nhiều replica, tổng connection có thể mở là tổng pool của tất cả instance.

Đặt:

- N_max: số replica tối đa có thể chạy cùng lúc.
- P_max: maximumPoolSize của mỗi replica.
- P_other: các pool khác trong cùng service/instance.

Tổng connection tiềm năng:

\[
C_{\text{potential}} =
N_{\text{max}} \times
(P_{\text{max}} + P_{\text{other}})
\]

Để không vượt ngân sách:

\[
P_{\text{max}} \leq
\left\lfloor
\frac{C_{\text{service}}}{N_{\text{max}}}
\right\rfloor
- P_{\text{other}}
\]

N_max phải bao gồm tình huống thực tế có thể xảy ra:

- Autoscaling đạt max replica.
- Rolling deployment chạy đồng thời pod cũ và pod mới.
- Blue/green deployment giữ cả hai nhóm trong một khoảng thời gian.
- Replica khởi động lại trong khi replica cũ chưa giải phóng hết connection.
- Nhiều region hoặc zone cùng kết nối tới một database.

### Ví dụ theo replica

Service có ngân sách 40 connection và tối đa 4 replica, trong đó 4 đã tính cả surge khi deploy:

\[
P_{\text{max}} = \left\lfloor \frac{40}{4} \right\rfloor = 10
\]

Mỗi instance đặt maximumPoolSize là 10. Nếu một instance có thêm pool cho reporting với giới hạn 3, phần reporting phải được trừ khỏi ngân sách 10 hoặc được tính trong tổng pool của service.

Nếu hệ thống autoscale lên 6 replica mà vẫn giữ pool 10, tổng connection tiềm năng tăng thành 60 và vượt ngân sách. Cần giảm pool mỗi instance, giới hạn replica hoặc phân bổ lại capacity trước khi bật autoscaling.

## 5. Một service có nhiều pool thì phải cộng tất cả

Một ứng dụng có thể tạo nhiều DataSource:

- Pool tới database giao dịch chính.
- Pool tới read replica.
- Pool cho tenant hoặc schema có chính sách riêng.
- Pool cho batch/reporting.
- Pool được tạo bởi thư viện hoặc module khác.

Không xem mỗi pool độc lập rồi cấp cho mỗi pool cùng một giới hạn. Tổng maximum của tất cả pool trong mọi replica phải nằm trong ngân sách connection tương ứng.

Nếu các pool kết nối tới cùng database bằng các user khác nhau, database vẫn phải xử lý tổng session đó. Nếu một pool kết nối tới proxy, cần biết proxy có multiplex hoặc giới hạn riêng ra sao; không cộng trừ dựa trên giả định mà chưa xác minh kiến trúc.

## 6. Dùng Little's Law để ước lượng số connection đang được giữ

Little's Law mô tả mối quan hệ giữa tốc độ đến, thời gian ở trong hệ thống và số phần tử trung bình đang tồn tại:

\[
L = \lambda \times W
\]

Với connection pool:

- L: số connection lease trung bình đang được ứng dụng giữ.
- λ: số lần acquire connection thành công mỗi giây.
- W: thời gian giữ connection trung bình, tính từ lúc acquire thành công đến lúc close/return.

Do đó:

\[
C_{\text{avg}} \approx
\lambda_{\text{acquire}} \times
W_{\text{hold}}
\]

Đơn vị phải nhất quán. Nếu throughput là lần acquire/giây và hold time là giây, kết quả là số connection trung bình đang được giữ.

### Ví dụ

Một service có 300 transaction mỗi giây. Mỗi transaction acquire một connection và giữ trung bình 25 ms:

\[
C_{\text{avg}} = 300 \times 0.025 = 7.5
\]

Tức khoảng 8 connection được giữ trung bình trong điều kiện đo đó. Đây là mức trung bình, không phải maximumPoolSize nên cấu hình.

Nếu một request acquire nhiều connection hoặc acquire nhiều lần, λ phải là số lần acquire thực tế chứ không phải số HTTP request. Nếu một transaction giữ connection qua nhiều giai đoạn, W phải đo toàn bộ thời gian lease.

## 7. Hold time quan trọng hơn query time đơn lẻ

Connection hold time là khoảng thời gian từ khi pool cấp lease cho đến khi ứng dụng trả lease bằng close().

Nó có thể bao gồm:

- Chuẩn bị statement và bind parameter.
- Thực thi query/update.
- Chờ database xử lý.
- Đọc ResultSet và chuyển dữ liệu.
- Logic ứng dụng chạy trong khi transaction còn mở.
- Chờ lock hoặc chờ một thao tác khác.
- Commit hoặc rollback.
- Cleanup trước khi trả connection.

Query execution time chỉ là một phần của hold time. Một query chạy 8 ms nhưng ứng dụng giữ connection 150 ms do xử lý dữ liệu hoặc gọi HTTP trong transaction sẽ chiếm slot pool trong 150 ms.

### Ví dụ giữ connection quá lâu

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    Order order = loadOrder(connection, orderId);

    // Không nên giữ transaction/connection trong khi chờ dịch vụ ngoài.
    RiskResult risk = riskClient.check(order);

    updateOrder(connection, order, risk);
    connection.commit();
}
~~~

Trong ví dụ, connection bị giữ trong toàn bộ thời gian gọi riskClient. Nếu dịch vụ ngoài chậm 500 ms, pool có thể bị chiếm dù database chỉ xử lý SQL trong một phần nhỏ thời gian đó.

Nên chia công việc để hoàn tất phần đọc/ghi cần thiết, trả connection, gọi dịch vụ ngoài rồi mở transaction ngắn khác nếu nghiệp vụ cho phép. Cần thiết kế nhất quán dữ liệu và xử lý race phù hợp khi chia transaction.

## 8. Đo hold time và phân bố thời gian

Không chỉ đo average hold time. Phân bố thường có đuôi dài:

- Phần lớn transaction giữ connection ngắn.
- Một số transaction chờ lock.
- Một số transaction đọc nhiều dòng hoặc xử lý batch.
- Một số transaction bị network hoặc database chậm.

Theo dõi:

- Average connection usage/hold time.
- p50, p95 và p99 hold time.
- Thời gian chờ acquire connection.
- Số connection active/leased.
- Số connection idle.
- Số thread đang chờ pool.
- Connection timeout count.

Một số pool có metric usage duration và acquisition duration. Nếu không có, có thể instrument quanh getConnection() và close() bằng wrapper hoặc datasource proxy. Không log từng query với payload nhạy cảm chỉ để đo hold time.

Phân biệt:

- **Acquire latency**: thời gian từ lúc gọi getConnection() tới lúc nhận lease.
- **Hold time**: thời gian từ lúc nhận lease tới lúc trả lease.
- **Query latency**: thời gian database thực thi một statement hoặc query.
- **Transaction duration**: thời gian transaction bắt đầu đến commit/rollback.

Các chỉ số này trả lời các câu hỏi khác nhau. Acquire latency tăng có thể do pool cạn; hold time tăng có thể là nguyên nhân làm pool cạn; query latency tăng có thể do database bận hoặc query plan xấu.

## 9. Từ số trung bình tới pool size ứng viên

Little's Law cho số connection trung bình cần thiết trong điều kiện ổn định. Pool size thực tế cần cao hơn mức trung bình để hấp thụ biến động, nhưng phải nằm trong ngân sách database.

Quy trình:

1. Đo peak acquire rate của workload đại diện.
2. Đo hold time trung bình và phân bố p95/p99.
3. Tính concurrency trung bình bằng λ × W.
4. Xác định burst, batch và các giai đoạn có transaction dài.
5. Chọn một pool size ứng viên dưới ngân sách database.
6. Load test và tăng/giảm từng bước để tìm điểm throughput tối ưu.

Không lấy p99 hold time nhân với peak acquire rate rồi xem kết quả là một pool size chính xác. Hai đại lượng percentile không nhất thiết xảy ra cùng lúc và Little's Law dùng giá trị trung bình của hệ thống ổn định. Percentile giúp hiểu tail và đặt headroom, còn load test xác nhận hành vi khi burst.

### Ví dụ tiếp tục

Peak acquire rate là 300 lần/giây, hold time trung bình 25 ms, concurrency trung bình khoảng 8. Nếu tải tăng lên 400 lần/giây và hold time trung bình vẫn 25 ms:

\[
C_{\text{avg, peak}} = 400 \times 0.025 = 10
\]

Pool size 10 có thể không đủ headroom nếu có burst hoặc phân bố hold time dài. Pool 12 có thể là ứng viên để test, nhưng chỉ khi ngân sách database và tổng số replica cho phép. Kết quả cuối cùng phải dựa trên throughput, p99 latency, DB load và acquire wait khi chạy tải.

## 10. Pool quá lớn có thể làm database chậm hơn

Tăng số connection không đồng nghĩa tăng throughput. Khi database đã bão hòa, nhiều connection hơn có thể:

- Tăng context switching và chi phí lập lịch.
- Tăng memory dùng cho session, backend hoặc worker.
- Tăng số query cạnh tranh CPU và I/O.
- Tăng lock contention và deadlock.
- Tăng queue nội bộ và p99 latency.
- Làm cache locality kém hoặc tăng áp lực memory.

Một pool lớn có thể làm nhiều thread đồng thời gửi query vào database, khiến tất cả chậm hơn. Pool nên là một giới hạn concurrency bảo vệ database, không phải một con số để tối đa hóa.

Tìm điểm mà tăng pool size không còn tăng throughput hoặc bắt đầu làm p95/p99 latency xấu đi. Điểm đó thường hữu ích hơn việc cố sử dụng hết max_connections.

## 11. Pool quá nhỏ cũng gây queueing

Nếu pool nhỏ hơn nhu cầu concurrency:

- Thread phải chờ connection được trả về.
- Acquire latency tăng.
- Request timeout có thể xảy ra trước khi query bắt đầu.
- Worker thread bị giữ trong trạng thái chờ.
- Queue ứng dụng tăng và làm tăng heap.

Không phải cứ thấy pending thread là phải tăng pool. Trước hết kiểm tra hold time và database load. Nếu hold time tăng vì query chậm hoặc lock wait, tăng pool có thể làm database quá tải hơn.

Nếu database còn headroom và acquire wait cao trong khi active connections luôn chạm maximum, tăng pool có kiểm soát có thể cải thiện throughput. Xác nhận bằng load test thay vì điều chỉnh chỉ dựa vào một biểu đồ.

## 12. Pool là backpressure ở ranh giới database

Pool giới hạn số công việc được phép giữ connection cùng lúc. Khi pool đầy, request mới phải chờ hoặc thất bại sau timeout.

Đây là backpressure hữu ích nếu queue được giới hạn và timeout phù hợp. Nếu mọi thread đều chờ vô hạn, pool không bảo vệ được toàn hệ thống: worker thread, request state và heap vẫn tăng.

Các nguyên tắc:

- Đặt connection acquisition timeout hữu hạn.
- Giới hạn request concurrency trước pool.
- Dùng bounded queue cho background work.
- Từ chối hoặc shed load khi database không thể nhận thêm công việc.
- Giữ deadline tổng xuyên suốt thời gian chờ pool và thời gian query.
- Trả connection ngay khi không còn cần.

Không tạo một queue vô hạn phía trước pool. Queue chỉ chuyển áp lực từ database sang heap và thread của ứng dụng.

## 13. Phân biệt pool exhaustion với database saturation

Hai tình trạng có biểu hiện giống nhau nhưng cách xử lý khác:

| Dấu hiệu | Pool exhaustion | Database saturation |
| --- | --- | --- |
| Active connections | Thường chạm max pool | Có thể cao hoặc chạm giới hạn DB |
| Pending acquire | Tăng | Có thể tăng gián tiếp |
| Hold time | Có thể tăng do app giữ lâu | Thường tăng do query/lock/I/O chậm |
| DB CPU/I/O | Có thể còn thấp | Thường cao hoặc một tài nguyên DB bão hòa |
| Query latency | Có thể bình thường | Thường tăng |
| Hành động đầu tiên | Tìm lease dài, leak, pool nhỏ | Giảm concurrency, tối ưu query hoặc tăng năng lực DB |

Không kết luận pool leak chỉ từ active connection bằng maximum. Nếu workload thực sự đang chạy và transaction dài, connection có thể được giữ hợp lệ. Cần xem tuổi lease, stack trace, transaction và query đang chạy.

## 14. Giữ transaction ngắn và trả connection sớm

Một transaction nên bao quanh phần công việc cần tính nhất quán dữ liệu, không bao quanh toàn bộ request nghiệp vụ nếu có thao tác không cần database.

Ví dụ:

~~~java
Order order;
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        order = loadOrder(connection, orderId);
        reserveInventory(connection, order);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}

RiskResult risk = riskClient.check(order);

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        saveRiskResult(connection, orderId, risk);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
~~~

Ví dụ này minh họa trả connection trước khi gọi dịch vụ ngoài. Chia transaction có thể thay đổi semantics và tạo khoảng thời gian dữ liệu chưa hoàn tất; cần dùng trạng thái nghiệp vụ, idempotency, outbox hoặc saga nếu quy trình cần đảm bảo nhất quán qua nhiều hệ thống.

Không giữ ResultSet, Statement hoặc Connection mở trong khi chờ người dùng, message broker hoặc remote service.

## 15. Đóng Connection, Statement và ResultSet đúng cách

Các JDBC resource cần được đóng theo scope. Với pooled DataSource, close Connection trả lease về pool.

~~~java
String sql = "select status from orders where id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
        return null;
    }
}
~~~

Try-with-resources đóng ResultSet, Statement và Connection theo thứ tự ngược lại lúc mở. Connection được trả về pool dù query thành công hay ném exception.

Không lưu Connection vào field dùng chung để nhiều request sử dụng. Một connection lease thuộc về một đơn vị công việc; không chia sẻ đồng thời giữa nhiều thread.

## 16. Leak detection và connection bị giữ quá lâu

Connection leak xảy ra khi ứng dụng lấy lease nhưng không trả lại, thường do thiếu close ở một đường exception hoặc giữ Connection trong collection.

Dấu hiệu:

- Active connections tăng dần và không giảm sau khi request kết thúc.
- Idle connections bằng 0 trong thời gian dài.
- Pending acquire tăng.
- Pool phát cảnh báo connection leak.
- Một số request chờ tới acquisition timeout.

HikariCP có leak detection threshold để log stack trace nơi connection được mượn nếu lease vượt ngưỡng cấu hình. Đây là công cụ chẩn đoán, không phải cơ chế tự thu hồi connection.

Threshold phải lớn hơn thời gian giữ connection hợp lệ dài nhất dự kiến. Nếu đặt quá thấp, log sẽ có cảnh báo giả cho transaction hoặc batch dài hợp lệ. Nếu đặt quá cao, phát hiện leak chậm.

Không dùng leak detection thay cho try-with-resources. Cũng không đóng connection từ một thread khác chỉ vì nó bị giữ lâu; việc đó có thể phá transaction đang chạy. Điều tra owner, stack và query trước khi can thiệp.

## 17. Định cỡ khi một thread cần nhiều connection

Một request bình thường nên giữ một connection tại một thời điểm. Nhưng một số code có thể lồng lời gọi khiến cùng thread giữ connection thứ nhất rồi xin connection thứ hai.

Ví dụ:

1. T1 lấy connection A và giữ nó.
2. T1 gọi service con, service con lấy connection B.
3. Tất cả connection trong pool bị các thread khác giữ ở trạng thái tương tự.
4. Các thread đều chờ connection tiếp theo và không thể trả connection đang giữ.

Đây là pool-locking hoặc resource deadlock.

Một công thức tránh deadlock trong mô hình đơn giản:

\[
P_{\min} = T_n \times (C_m - 1) + 1
\]

Trong đó:

- T_n: số thread đồng thời có thể tham gia.
- C_m: số connection tối đa mỗi thread có thể giữ cùng lúc.
- P_min: kích thước pool tối thiểu để tránh deadlock do giữ nhiều connection trong mô hình giả định.

Ví dụ 8 thread, mỗi thread có thể giữ tối đa 2 connection:

\[
P_{\min} = 8 \times (2 - 1) + 1 = 9
\]

Đây là điều kiện tránh deadlock tài nguyên trong mô hình cụ thể, không phải công thức tối ưu throughput hoặc năng lực database. Nó không thay thế ngân sách DB và không bảo đảm ứng dụng có latency tốt.

Giải pháp tốt hơn thường là tránh nested acquisition, trả connection trước khi gọi component khác hoặc thiết kế thứ tự acquire nhất quán.

## 18. Timeout ở từng tầng

Các timeout cần phân biệt:

| Timeout | Kiểm soát |
| --- | --- |
| Pool acquisition timeout | Thời gian chờ lấy connection lease |
| Statement/query timeout | Thời gian cho statement theo driver/database |
| Transaction timeout | Tổng thời gian transaction được phép tồn tại |
| Network/socket timeout | Thời gian chờ I/O mạng theo driver |
| Overall request deadline | Tổng thời gian của nghiệp vụ từ đầu tới cuối |

Pool acquisition timeout không giới hạn thời gian query. Query timeout cũng không nhất thiết tự rollback transaction hoặc trả connection nếu ứng dụng vẫn giữ lease.

Khi hết deadline:

1. Ngừng chờ pool hoặc hủy thao tác theo API.
2. Hủy statement nếu driver hỗ trợ và phù hợp.
3. Rollback transaction nếu đang ở trạng thái cần rollback.
4. Đóng Statement/ResultSet/Connection.
5. Ghi nhận timeout ở đúng tầng.

Đặt timeout theo deadline tổng và phần thời gian còn lại. Tránh để pool wait 30 giây rồi query tiếp tục chạy thêm 30 giây trong khi request đã quá SLA.

## 19. Ví dụ cấu hình HikariCP có ngân sách

Giả sử tính toán và load test xác nhận mỗi instance được phép có tối đa 10 connection. Một cấu hình minh họa:

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(10);
config.setMinimumIdle(2);
config.setConnectionTimeout(1000);
config.setMaxLifetime(1500000);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

Các giá trị có ý nghĩa:

- maximumPoolSize giới hạn tổng connection của pool này trên một instance.
- minimumIdle là số connection nhàn rỗi pool cố gắng duy trì; nó không phải giới hạn tổng.
- connectionTimeout là thời gian chờ acquire trước khi pool báo lỗi.
- maxLifetime giới hạn tuổi connection trong pool; nên đặt thấp hơn giới hạn lifetime do database hoặc network áp dụng nếu có.

Các con số 10, 2, 1.000 ms và 25 phút chỉ là ví dụ. Không sao chép trực tiếp nếu chưa tính tổng replica, đo hold time và xác minh giới hạn của DB.

Không đặt minimumIdle cao bằng maximumPoolSize chỉ vì muốn pool luôn đầy. Với nhiều replica, một minimumIdle lớn có thể tạo burst connection ngay khi deploy hoặc restart. Chọn chính sách cố định hoặc co giãn theo traffic và khả năng database.

## 20. Connection lifetime, keepalive và database timeout

Database, proxy hoặc firewall có thể đóng connection idle sau một khoảng thời gian. Pool cần phát hiện connection không còn hợp lệ và tránh cấp lại connection stale.

Các thiết lập thường gặp tùy pool:

- maxLifetime: tuổi tối đa của physical connection.
- idleTimeout: thời gian idle trước khi loại connection dư.
- keepaliveTime: chu kỳ kiểm tra/giữ connection idle nếu pool hỗ trợ.
- validation hoặc connection test: cách xác định connection còn dùng được.

Không đặt các giá trị tùy tiện:

- maxLifetime nên ngắn hơn giới hạn lifetime bên ngoài nếu hệ thống có chính sách đó.
- keepalive không nên tạo traffic quá lớn hoặc vượt giới hạn database.
- idleTimeout chỉ có tác dụng khi pool có connection dư so với mức cần duy trì.
- Không chạy validation query quá thường xuyên nếu driver/pool đã có cơ chế phù hợp.

Hãy đối chiếu tài liệu database, proxy, driver và pool cùng phiên bản đang chạy. Một cấu hình đúng ở môi trường staging có thể không đúng khi production có firewall hoặc proxy khác.

## 21. Load test để tìm điểm pool size phù hợp

Không thể chọn pool size chỉ bằng công thức. Load test cần tìm điểm cân bằng giữa throughput, latency và DB resource.

Quy trình:

1. Dùng dataset, query mix và transaction gần production.
2. Đặt pool size nhỏ làm baseline.
3. Tăng tải request theo từng mức.
4. Đo throughput, p95/p99 latency, acquire wait và hold time.
5. Đồng thời đo DB CPU, memory, active sessions, lock wait, I/O và query latency.
6. Tăng pool size từng bước trong ngân sách cho phép.
7. Xác định điểm throughput không tăng đáng kể nhưng latency/DB load tăng.
8. Chọn pool size có headroom cho burst mà không vượt sustainable concurrency.
9. Lặp lại với số replica tối đa và rolling deployment.

Nên test cả:

- Request ngắn và query dài.
- Transaction có lock contention.
- Batch hoặc report.
- Database chậm hoặc network latency tăng.
- Một replica bị restart.
- Autoscaling và rolling deploy.
- Downstream chậm khiến connection hold time tăng.

Không chạy benchmark chỉ với một query đơn giản rồi suy rộng cho toàn bộ ứng dụng. Query mix và transaction scope quyết định concurrency thực tế.

## 22. Metric cần theo dõi ở pool

Các metric phổ biến:

| Metric | Ý nghĩa |
| --- | --- |
| Active/leased connections | Connection đang được ứng dụng giữ |
| Idle connections | Connection sẵn sàng cấp |
| Total connections | Tổng connection trong pool |
| Pending threads | Số thread đang chờ connection |
| Acquire latency | Thời gian chờ lấy lease |
| Usage/hold duration | Thời gian giữ connection |
| Connection timeout count | Số lần không lấy được connection đúng hạn |
| Connection creation rate | Tần suất mở connection vật lý |
| Connection close/eviction | Số connection bị loại bỏ |
| Leak detection warnings | Cảnh báo lease vượt ngưỡng |

Theo dõi theo từng pool và instance. Tổng hợp toàn cluster để so sánh với ngân sách database; chỉ nhìn một instance có thể bỏ sót tổng connection vượt giới hạn.

## 23. Metric cần theo dõi ở database

Pool metrics phải được đọc cùng metric database:

- Tổng session/connection và active session.
- CPU, memory và số worker/backend.
- Query throughput và query latency.
- Lock wait, deadlock và transaction đang mở.
- Disk I/O, buffer/cache hit và temporary spill.
- Replication lag hoặc trạng thái failover nếu có.
- Connection rejected hoặc giới hạn session.

Nếu pool active cao, acquire wait tăng nhưng DB CPU thấp, có thể connection đang bị giữ lâu trong ứng dụng hoặc transaction chờ một thứ khác.

Nếu DB CPU, lock wait hoặc I/O cao cùng lúc query latency tăng, database có thể đã bão hòa. Tăng pool khi đó thường làm tăng số query cạnh tranh.

## 24. Chẩn đoán khi pool cạn

Khi pending thread tăng hoặc acquisition timeout xuất hiện:

1. Xác định pool nào và bao nhiêu replica bị ảnh hưởng.
2. So sánh active, idle, total và maximum.
3. Xem acquire latency, hold time và leak warning.
4. Tìm stack trace của connection lease lâu nhất nếu công cụ hỗ trợ.
5. Kiểm tra transaction mở lâu, lock wait và query chậm.
6. Tìm HTTP/RPC hoặc xử lý CPU đang chạy trong khi connection vẫn được giữ.
7. Kiểm tra nested connection acquisition.
8. Đối chiếu DB active sessions, CPU, I/O và connection ceiling.
9. Giảm tải hoặc sửa nguyên nhân hold lâu trước khi tăng pool.
10. Chỉ tăng pool nếu database còn năng lực và tổng cluster vẫn nằm trong ngân sách.

Không kill session hoặc đóng connection ngẫu nhiên chỉ để làm giảm active count. Có thể làm transaction lỗi hoặc dữ liệu ở trạng thái không mong muốn. Can thiệp session cần theo runbook database và owner nghiệp vụ.

## 25. Sự cố database chậm hoặc không truy cập được

Khi database chậm, connection hold time thường tăng. Pool đầy nhanh hơn ngay cả khi request rate không đổi.

Nếu pool có 10 connection và mỗi lease tăng từ 20 ms lên 500 ms, concurrency trung bình theo cùng acquire rate tăng 25 lần. Khi đó, request bắt đầu xếp hàng, thread chờ và timeout lan rộng.

Biện pháp:

- Giữ pool cap theo ngân sách DB, không tăng vô hạn.
- Dùng acquisition timeout hữu hạn.
- Đặt statement/query và transaction timeout.
- Dừng hoặc giảm batch/background work.
- Dùng circuit breaker hoặc load shedding ở tầng request khi phù hợp.
- Giữ queue hữu hạn và trả lỗi có kiểm soát.
- Phục hồi theo thứ tự khi database khỏe lại, tránh reconnect storm.

Sau failover hoặc database restart, nhiều instance có thể cùng tạo connection mới. Pool initialization và retry cần có giới hạn, backoff và jitter để không tạo connection storm.

## 26. Rolling deployment và connection surge

Giả sử cluster bình thường có 4 replica, mỗi replica có pool tối đa 10 connection. Tổng tiềm năng là 40.

Trong rolling deployment, nếu hệ thống tạm thời chạy 5 replica do surge, tổng tiềm năng thành 50. Nếu ngân sách database chỉ dành 40, cấu hình bình thường vẫn có thể vượt giới hạn trong lúc deploy.

Phải tính:

- maxSurge hoặc số replica cũ/mới cùng tồn tại.
- Thời gian shutdown của pod cũ.
- Connection còn đang leased khi pod nhận SIGTERM.
- Minimum idle khi nhiều pod mới khởi động cùng lúc.
- Retry/reconnect sau failover.

Giải pháp gồm giới hạn surge, giảm pool mỗi replica, drain request trước shutdown, stagger startup hoặc dành ngân sách riêng cho deploy. Không chỉ kiểm tra số replica steady-state.

## 27. Read/write split và pool riêng

Một ứng dụng có thể dùng pool riêng cho primary và read replica:

- Primary pool phục vụ transaction ghi và đọc cần consistency.
- Read pool phục vụ truy vấn có thể chấp nhận replica lag.
- Reporting pool có thể giới hạn concurrency thấp để tránh ảnh hưởng request chính.

Tổng connection trên mỗi database endpoint phải được tính riêng. Nếu primary và replica dùng chung hạ tầng hoặc có failover khiến traffic chuyển hướng, phải tính kịch bản tất cả request dồn về một endpoint.

Không tự động retry read sang replica khi primary lỗi nếu consistency hoặc quyền truy cập không cho phép. Pool separation không thay thế thiết kế failover và consistency.

## 28. Pool sizing và giới hạn thread của ứng dụng

Số worker thread không nên được chọn chỉ bằng pool size. Nếu có 200 request worker nhưng pool có 10 connection, tối đa khoảng 10 worker có thể giữ connection đồng thời; các worker khác có thể chờ.

Đây có thể là backpressure hợp lệ nếu queue và timeout được giới hạn. Tuy nhiên, nếu worker chờ connection quá lâu, chúng vẫn chiếm thread và các tài nguyên request khác.

Các hướng thiết kế:

- Giới hạn concurrency của endpoint/job cần database.
- Tách executor cho background batch và request chính.
- Đặt queue hữu hạn.
- Không giữ connection khi chờ semaphore hoặc remote service.
- Với workload có thể bất đồng bộ, tách phần chờ I/O khỏi phần lease database khi semantics cho phép.

Không đặt pool size bằng số thread của server một cách máy móc. Database có ngân sách riêng và thường không cần một connection cho mọi thread đang tồn tại.

## 29. Checklist định cỡ connection pool

- [ ] Biết giới hạn connection của database, proxy và user/role.
- [ ] Đã đo sustainable concurrency bằng workload đại diện.
- [ ] Đã dành connection cho admin, monitoring, backup và headroom.
- [ ] Đã tính tổng mọi pool tới cùng database.
- [ ] Đã nhân pool max với số replica tối đa và deployment surge.
- [ ] Đã đo acquire rate và connection hold time.
- [ ] Đã phân biệt acquire latency, hold time, query latency và transaction duration.
- [ ] Đã dùng Little's Law để ước lượng concurrency trung bình.
- [ ] Đã dùng load test để xác nhận pool size ứng viên.
- [ ] Đã kiểm tra database CPU, memory, lock wait, I/O và query latency.
- [ ] Transaction được giữ ngắn và không bao quanh remote call không cần thiết.
- [ ] Connection, Statement và ResultSet được đóng trong mọi đường thoát.
- [ ] Không chia sẻ một Connection lease đồng thời giữa nhiều thread.
- [ ] Có acquisition timeout, query timeout và deadline tổng.
- [ ] Có giới hạn concurrency và queue ở tầng ứng dụng.
- [ ] Có leak detection để chẩn đoán, không dùng thay cleanup.
- [ ] Đã xem xét nested acquisition và pool-locking.
- [ ] Có runbook cho pool exhaustion, DB saturation và reconnect storm.
- [ ] Có kiểm thử rolling deployment, autoscaling và failover.

Định cỡ connection pool là bài toán phân bổ một tài nguyên database có giới hạn. Tính ngân sách từ năng lực bền vững của database, trừ phần dành cho các workload khác, rồi chia theo số replica tối đa kể cả lúc deploy. Dùng throughput nhân thời gian giữ lease để ước lượng concurrency trung bình, nhưng chọn pool size cuối cùng bằng load test và metric. Transaction ngắn, timeout hữu hạn, queue có giới hạn và ownership rõ ràng giúp pool bảo vệ database thay vì trở thành nguồn gây nghẽn.
