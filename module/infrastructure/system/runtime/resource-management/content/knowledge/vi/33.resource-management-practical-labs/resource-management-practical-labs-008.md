# Tái hiện connection pool starvation do giữ transaction lâu

Connection pool starvation xảy ra khi các request cần database connection nhưng toàn bộ connection trong pool đang được giữ bởi những operation khác. Request mới phải chờ connection được trả về; nếu thời gian chờ vượt connection timeout, request thất bại dù database có thể vẫn còn CPU và chưa đạt giới hạn kết nối toàn cục.

Lab này tái hiện tình huống bằng Spring Boot, JdbcTemplate, PostgreSQL và HikariCP. Một endpoint cố ý mở transaction, chạy một câu SQL để lấy connection, rồi giữ transaction trong vài giây bằng cách chờ ở tầng ứng dụng. Với pool chỉ có năm connection, năm request đồng thời sẽ chiếm hết pool. Request thứ sáu phải chờ và cuối cùng timeout. Ta quan sát Hikari metrics, PostgreSQL activity và thread dump, sau đó sửa bằng cách rút ngắn transaction boundary.

Đây là lỗi thực tế thường xuất hiện khi code gọi HTTP, chờ người dùng, xử lý file, sleep, retry hoặc thực hiện công việc CPU dài trong khi transaction database vẫn mở. Lab dùng thời gian chờ có chủ đích để tạo triệu chứng ổn định; không dùng cách này trong production.

## Mục tiêu học tập

Sau lab, người học có thể:

- Phân biệt pool exhaustion/starvation với database CPU saturation, lock wait và connection leak.
- Tạo tình huống tất cả Hikari connections bị giữ bởi transaction dài.
- Đọc active, idle, pending, max, acquire latency và timeout.
- Quan sát trạng thái transaction trong PostgreSQL.
- Nhận diện request thread đang chờ lấy connection.
- Giải thích vì sao connection timeout không tự sửa nguyên nhân.
- Sửa transaction boundary để connection chỉ được giữ trong phần truy cập database.
- Đánh giá ảnh hưởng của pool size, số replica và database max_connections.
- Viết assertion kiểm tra pool không bị cạn dưới workload đã định.
- Đưa ra biện pháp bảo vệ khi tải tăng hoặc dependency chậm.

## 1. Mô hình sự cố

Giả sử ứng dụng có HikariCP pool tối đa năm connection. Năm request đi vào cùng lúc. Mỗi request bắt đầu transaction, chạy một câu SQL, rồi gọi một dịch vụ ngoài hoặc chờ xử lý trong tám giây trước khi transaction kết thúc.

Trong thời gian chờ, mỗi transaction vẫn giữ connection. Pool có active = 5, idle = 0. Request thứ sáu không thể lấy connection nên nằm ở hàng chờ của pool. Nếu connectionTimeout là một giây, request thứ sáu sẽ thất bại sau khoảng một giây.

~~~mermaid
flowchart TD
    A[Request 1] --> P[Hikari pool: max 5]
    B[Request 2] --> P
    C[Request 3] --> P
    D[Request 4] --> P
    E[Request 5] --> P
    P --> X1[Connection 1 held by long transaction]
    P --> X2[Connection 2 held by long transaction]
    P --> X3[Connection 3 held by long transaction]
    P --> X4[Connection 4 held by long transaction]
    P --> X5[Connection 5 held by long transaction]
    F[Request 6] --> W[Waiting for a connection]
    W --> T[Connection timeout]
~~~

Pool starvation là triệu chứng ở phía ứng dụng: không còn connection khả dụng để cấp cho caller. Database có thể vẫn khỏe, hoặc chính database có lock/query chậm khiến connection bị giữ lâu. Cần quan sát cả pool lẫn database để tìm nguyên nhân gốc.

### Thuật ngữ cần phân biệt

| Hiện tượng | Ý nghĩa |
|---|---|
| Pool exhaustion | Tất cả connection pool đã được mượn, không còn idle connection |
| Pool starvation | Request cần connection bị chờ kéo dài hoặc timeout vì pool không cấp được |
| Connection leak | Code mượn connection nhưng không trả lại đúng lifecycle |
| Long transaction | Transaction giữ connection lâu, có thể do query, lock hoặc code ứng dụng |
| Lock contention | Query/transaction chờ lock trong database |
| Database saturation | Database thiếu CPU, I/O, memory hoặc capacity để xử lý thêm work |

Một transaction dài không nhất thiết là leak. Nếu connection cuối cùng được trả về, đây có thể là giữ connection quá lâu. Leak detection có thể báo cả trường hợp giữ lâu hợp lệ theo lifecycle; cần xem stack trace và thời điểm connection được trả.

## 2. Kiến trúc lab

~~~mermaid
flowchart LR
    U[Concurrent HTTP clients] --> A[Spring Boot API]
    A --> T[Transactional service]
    T --> H[HikariCP max pool 5]
    H --> D[(PostgreSQL)]
    A --> M[Actuator / Micrometer]
    M --> O[Metrics inspection]
    D --> Q[pg_stat_activity]
~~~

Thành phần:

- Spring Boot Web để cung cấp endpoint lab.
- Spring JDBC và transaction manager để quản lý transaction.
- PostgreSQL làm database thật.
- HikariCP làm connection pool.
- Spring Boot Actuator/Micrometer để xem pool metrics.
- curl hoặc PowerShell để tạo request đồng thời.

Dùng môi trường local hoặc staging cô lập. Endpoint giữ transaction có thể chiếm hết pool và làm các endpoint khác không lấy được connection. Không bật profile lab trên production.

## 3. Chuẩn bị PostgreSQL

Tạo một file Compose trong project lab:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: poollab
      POSTGRES_USER: poollab
      POSTGRES_PASSWORD: poollab
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U poollab -d poollab"]
      interval: 2s
      timeout: 2s
      retries: 20
~~~

Khởi động database:

~~~sh
docker compose up -d db
docker compose ps
~~~

Đợi healthcheck báo healthy trước khi chạy ứng dụng. Database có thể dùng database rỗng; lab chỉ cần câu SELECT để buộc transaction lấy connection.

Nếu cổng 5432 đã được sử dụng, đổi host port và cập nhật JDBC URL. Không đổi cổng nội bộ PostgreSQL trong container nếu không cần.

## 4. Cấu hình Spring Boot và HikariCP

Các dependency cần có:

- spring-boot-starter-web
- spring-boot-starter-jdbc
- spring-boot-starter-actuator
- PostgreSQL JDBC driver
- Micrometer Prometheus registry nếu muốn scrape Prometheus

Ví dụ application-pool-lab.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/poollab?ApplicationName=pool-starvation-lab
    username: poollab
    password: poollab
    hikari:
      pool-name: pool-lab
      maximum-pool-size: 5
      minimum-idle: 5
      connection-timeout: 1000
      validation-timeout: 500
      leak-detection-threshold: 3000

management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
~~~

Ý nghĩa:

| Cấu hình | Giá trị lab | Tác dụng |
|---|---:|---|
| maximum-pool-size | 5 | Tối đa năm connection trong pool |
| minimum-idle | 5 | Chủ động duy trì năm connection idle khi pool ổn định |
| connection-timeout | 1000 ms | Thời gian tối đa chờ lấy connection |
| validation-timeout | 500 ms | Giới hạn thời gian kiểm tra connection |
| leak-detection-threshold | 3000 ms | Ghi cảnh báo khi connection bị giữ quá lâu |
| pool-name | pool-lab | Nhận diện pool trong log và metrics |

HikariCP yêu cầu connectionTimeout không nhỏ hơn mức tối thiểu được thư viện hỗ trợ; 1000 ms phù hợp cho lab. validationTimeout phải nhỏ hơn connectionTimeout. Leak detection threshold chỉ ghi cảnh báo khi connection bị giữ lâu; nó không tự thu hồi connection và không chứng minh chắc chắn có leak.

Chạy ứng dụng với profile lab, ví dụ:

~~~sh
./mvnw spring-boot:run -Dspring-boot.run.profiles=pool-lab
~~~

Hoặc cấu hình SPRING_PROFILES_ACTIVE=pool-lab trong môi trường chạy. Chỉ bật controller thử nghiệm khi profile này được kích hoạt.

## 5. Tạo endpoint giữ transaction có chủ đích

Service dưới đây buộc Spring lấy connection bằng cách chạy SELECT pg_backend_pid() ngay sau khi transaction bắt đầu. Sau đó code chờ ở tầng ứng dụng trong khi transaction vẫn mở. Đây là anti-pattern được tạo ra có chủ đích để tái hiện lỗi.

~~~java
package example.poollab;

import java.util.concurrent.TimeUnit;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.context.annotation.Profile;
import org.springframework.transaction.annotation.Transactional;

@Service
@Profile("pool-lab")
public class PoolLabService {
    private final JdbcTemplate jdbc;

    public PoolLabService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public HoldResult hold(long holdMs) {
        if (holdMs < 0 || holdMs > 15000) {
            throw new IllegalArgumentException(
                "holdMs must be between 0 and 15000"
            );
        }

        Integer backendPid = jdbc.queryForObject(
            "select pg_backend_pid()",
            Integer.class
        );

        long started = System.nanoTime();
        try {
            Thread.sleep(holdMs);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Lab transaction interrupted",
                interrupted
            );
        }

        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started
        );

        return new HoldResult(backendPid, elapsedMs);
    }

    public record HoldResult(int backendPid, long heldMillis) {}
}
~~~

Controller chỉ được đăng ký trong profile lab:

~~~java
package example.poollab;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("pool-lab")
@RequestMapping("/lab")
public class PoolLabController {
    private final PoolLabService service;

    public PoolLabController(PoolLabService service) {
        this.service = service;
    }

    @PostMapping("/hold")
    public PoolLabService.HoldResult hold(
            @RequestParam(defaultValue = "8000") long holdMs) {
        return service.hold(holdMs);
    }
}
~~~

Có thể thêm exception handler trong profile lab để ánh xạ lỗi không lấy được connection thành HTTP 503. Nếu không thêm, Spring có thể trả lỗi 5xx mặc định; điều quan trọng trong lab là log phía server cho thấy Hikari connection timeout.

### Vì sao code này giữ connection?

1. Spring transaction manager bắt đầu transaction khi gọi method được proxy bởi @Transactional.
2. JdbcTemplate dùng cùng DataSource và lấy connection đã gắn với transaction.
3. SELECT pg_backend_pid() buộc connection được tạo/mượn và thực hiện query.
4. Thread.sleep() không giải phóng connection.
5. Connection chỉ được trả về pool sau khi method kết thúc và transaction commit/rollback.

Phải gọi method qua Spring bean proxy. Nếu tự gọi method @Transactional từ một method khác trong cùng object, self-invocation có thể bỏ qua proxy và transaction không được mở như mong đợi. Cũng cần chắc chắn JdbcTemplate và transaction manager dùng cùng DataSource.

### Biến thể giữ connection bằng database query

Để so sánh code chờ ở ứng dụng với database query chậm, có thể thay phần Thread.sleep bằng câu lệnh PostgreSQL:

~~~java
jdbc.execute((org.springframework.jdbc.core.ConnectionCallback<Void>) connection -> {
    try (java.sql.PreparedStatement statement =
            connection.prepareStatement("select pg_sleep(?)")) {
        statement.setDouble(1, holdMs / 1000.0);
        statement.execute();
    }
    return null;
});
~~~

Trong biến thể này PostgreSQL đang thực thi pg_sleep. Trong biến thể Thread.sleep, PostgreSQL thường hiển thị session idle in transaction trong khi ứng dụng vẫn giữ connection. Hai trường hợp cùng làm pool bị chiếm nhưng trạng thái database khác nhau.

## 6. Tái hiện pool starvation

Đảm bảo ứng dụng đã kết nối database và pool đã khởi tạo. Gọi một request ngắn trước để xác nhận endpoint hoạt động:

~~~sh
curl -i -X POST "http://localhost:8080/lab/hold?holdMs=200"
~~~

Sau đó khởi chạy năm request đồng thời, mỗi request giữ transaction mười giây. Với Bash:

~~~sh
for i in 1 2 3 4 5; do
  curl -sS -X POST "http://localhost:8080/lab/hold?holdMs=10000" > "/tmp/pool-hold-$i.json" &
done

sleep 1

curl -i -X POST "http://localhost:8080/lab/hold?holdMs=200"

wait
~~~

Với PowerShell:

~~~powershell
$jobs = 1..5 | ForEach-Object {
    Start-Job -ScriptBlock { Invoke-RestMethod -Method Post -Uri "http://localhost:8080/lab/hold?holdMs=10000" }
}

Start-Sleep -Seconds 1

try {
    Invoke-RestMethod -Method Post -Uri "http://localhost:8080/lab/hold?holdMs=200"
} catch {
    $_.Exception.Message
}

$jobs | Wait-Job | Receive-Job
$jobs | Remove-Job
~~~

Năm request đầu tiên giữ năm connection trong khoảng mười giây. Request thứ sáu đến sau một giây, khi pool vẫn đầy. Nó chờ tối đa khoảng một giây theo connectionTimeout rồi thất bại. Năm request đầu tiên sau đó kết thúc và connection được trả về pool.

Nếu request thứ sáu không timeout, kiểm tra rằng năm request đầu thực sự chạy đồng thời, transaction đã lấy connection, profile lab đang bật và pool maximum-pool-size đúng bằng năm. Nếu request đầu bị tuần tự hóa bởi client hoặc server thread pool, tăng concurrency của công cụ gọi và quan sát active/pending metrics.

Để loại bỏ race do thời điểm gửi, xác nhận Hikari active đã đạt 5 và idle bằng 0 trước khi gửi request thứ sáu. Lệnh sleep một giây chỉ là khoảng chờ gần đúng; trên máy chậm, hãy đợi theo metric thay vì giả định cả năm request đã vào transaction.

## 7. Kết quả mong đợi

Trong lúc năm request đang giữ transaction:

| Chỉ số | Giá trị kỳ vọng |
|---|---:|
| Hikari active | 5 |
| Hikari idle | 0 |
| Hikari max | 5 |
| Hikari pending | Tăng khi có request thứ sáu |
| Request thứ sáu | Chờ khoảng connectionTimeout rồi lỗi |
| Năm request đầu | Hoàn tất sau khoảng 10 giây |
| Hikari timeout count | Tăng ít nhất một lần nếu request thứ sáu timeout |

Giá trị cụ thể có thể lệch do thời điểm scrape, warm-up và scheduling. Quan trọng là active chạm max, idle về 0, pending tăng và acquire timeout xuất hiện.

Log Hikari có thể chứa thông báo dạng:

~~~text
Connection is not available, request timed out after 1000ms
(total=5, active=5, idle=0, waiting=1)
~~~

Thông điệp thực tế phụ thuộc HikariCP version. Dùng nó như bằng chứng rằng caller chờ pool, không phải bằng chứng database đã hết CPU.

Khi năm transaction hoàn tất, active giảm, idle tăng và pending trở về 0. Nếu active không giảm sau khi request đã kết thúc, điều tra leak, task bị treo hoặc transaction chưa được đóng.

## 8. Quan sát Hikari metrics

Nếu Actuator và Micrometer datasource binder được cấu hình, truy vấn các meter sau:

~~~sh
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.active"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.idle"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.pending"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.max"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.timeout"
curl "http://localhost:8080/actuator/metrics/hikaricp.connections.acquire"
~~~

Tên meter và các tag có thể thay đổi theo Spring Boot/Micrometer/HikariCP version. Truy cập /actuator/metrics để liệt kê meter thực tế của ứng dụng trước khi tạo dashboard. Nếu datasource binder chưa được đăng ký, xác minh dependency registry và auto-configuration.

Các tín hiệu cần đọc cùng nhau:

- active: số connection đang được application mượn.
- idle: số connection sẵn sàng cho request mới.
- max: giới hạn pool.
- pending: số thread đang chờ connection.
- acquire: thời gian lấy connection.
- timeout: số lần không lấy được connection trong timeout.

Không kết luận pool khỏe chỉ vì active thấp ở một sample. Xem time series trong suốt đợt tải và tương quan với request latency.

### Leak detection

Vì lab giữ connection lâu hơn leak-detection-threshold, Hikari có thể log stack trace cảnh báo apparent connection leak. Khi connection được trả về, Hikari có thể log rằng connection đã được returned/unleaked. Đây là cơ chế chẩn đoán thời gian giữ connection; nó không tự đóng connection đang được transaction sử dụng.

## 9. Quan sát PostgreSQL activity

Trong lúc năm request giữ connection bằng Thread.sleep, chạy truy vấn từ một connection quản trị riêng:

~~~sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    now() - query_start AS last_query_age,
    wait_event_type,
    wait_event,
    left(query, 120) AS last_query
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
~~~

Với biến thể Thread.sleep, thường thấy các backend có state idle in transaction. Điều này có nghĩa transaction vẫn mở nhưng backend không thực thi câu SQL tại thời điểm quan sát. Ứng dụng đang chờ ở tầng Java và vẫn giữ connection.

Với biến thể pg_sleep, backend thường ở state active trong khi câu SQL chạy. wait_event có thể cho thấy trạng thái chờ tương ứng với PostgreSQL version.

### Idle in transaction khác với Hikari idle

- PostgreSQL idle in transaction: session database đang ở trong transaction nhưng không chạy statement.
- Hikari idle: connection đã được trả về pool và có thể được request khác mượn.

Một connection có thể idle in transaction ở PostgreSQL nhưng vẫn active/borrowed trong Hikari. Đây là dấu hiệu rất quan trọng của việc ứng dụng giữ transaction trong lúc làm việc khác.

### Phân biệt lock wait

Nếu pg_stat_activity cho thấy wait_event_type = Lock, query có thể đang chờ transaction khác nhả lock. Khi đó pool starvation là hệ quả dây chuyền của lock contention. Điều tra blocker và blocked query, không chỉ tăng pool size.

Dùng pg_blocking_pids để tìm blocker:

~~~sql
SELECT
    blocked.pid,
    pg_blocking_pids(blocked.pid) AS blocker_pids,
    blocked.wait_event_type,
    blocked.wait_event,
    now() - blocked.query_start AS blocked_for,
    left(blocked.query, 120) AS query
FROM pg_stat_activity AS blocked
WHERE cardinality(pg_blocking_pids(blocked.pid)) > 0;
~~~

Quyền xem query text và session khác phụ thuộc role/database configuration. Dùng role quản trị trong lab, không cấp quyền giám sát rộng cho application account production chỉ để dashboard hoạt động.

## 10. Quan sát thread dump

Khi pool đầy, các request thread tiếp theo có thể chờ bên trong HikariCP để lấy connection. Thread dump giúp nối triệu chứng pool với call stack ứng dụng.

Nếu chạy Java trực tiếp trên máy có JDK:

~~~sh
jcmd <java-pid> Thread.print
~~~

Tìm các stack có HikariPool.getConnection, DataSource.getConnection, DataSourceUtils hoặc transaction manager. Thread có thể ở trạng thái WAITING/TIMED_WAITING khi chờ connection.

Trong container, jcmd chỉ có nếu image chứa công cụ JDK hoặc attach tooling phù hợp. Có thể chạy jcmd trong container bằng PID đúng; nếu image runtime tối giản không có công cụ, dùng image debug tương thích hoặc cơ chế diagnostic được bảo vệ.

Không kết luận mọi thread WAITING đều bị pool starvation. Cần đối chiếu stack trace với Hikari pending/active và request latency.

## 11. Phân tích nguyên nhân từ ba góc nhìn

| Góc nhìn | Bằng chứng | Kết luận có thể |
|---|---|---|
| Hikari | active=max, idle=0, pending tăng, acquire timeout | Application không lấy được connection |
| PostgreSQL | idle in transaction và xact_start cũ | Transaction bị giữ mở trong khi app không chạy SQL |
| Thread dump | Request thread đang chờ HikariPool.getConnection | Caller bị chặn tại bước mượn connection |

Kết hợp ba góc nhìn giúp phân biệt:

- Transaction dài do code ứng dụng chờ.
- Query chậm do database execution.
- Lock wait do transaction khác.
- Connection leak do thiếu close/transaction completion.
- Pool quá nhỏ so với concurrency hợp lệ.
- Nhiều replica nhân tổng connection vượt database capacity.

Trong lab, Thread.sleep nằm bên trong transaction nên nguyên nhân trực tiếp là connection bị giữ trong thời gian chờ không cần database. Đây là transaction boundary quá rộng.

## 12. Vì sao giữ transaction lâu nguy hiểm?

Một transaction lâu có thể:

- Giữ connection khỏi pool trong suốt thời gian chờ.
- Giữ lock tùy loại statement và isolation level.
- Giữ snapshot/MVCC horizon, làm vacuum khó thu hồi phiên bản row cũ trong một số tình huống.
- Làm tăng số thread chờ connection.
- Kéo dài thời gian request và làm queue phía trước tăng.
- Tạo deadlock hoặc lock contention nếu nhiều transaction giữ lock theo thứ tự khác nhau.
- Khiến rollout/shutdown khó drain vì transaction không kết thúc.
- Làm retry tạo thêm tải trong khi pool vẫn bị chiếm.

Không phải mọi SELECT transaction đều giữ row lock. Tác động lock và MVCC phụ thuộc database, isolation level và câu SQL. Nhưng connection vẫn bị giữ cho đến khi transaction kết thúc.

## 13. Sửa lỗi: thu hẹp transaction boundary

Nguyên tắc: transaction chỉ bao quanh phần thao tác database cần tính nguyên tử. Không giữ transaction trong khi gọi HTTP, chờ người dùng, sleep, upload/download file hoặc thực hiện CPU work dài.

Code lab ban đầu:

~~~java
@Transactional
public HoldResult handleRequest(long holdMs) {
    Integer pid = jdbc.queryForObject(
        "select pg_backend_pid()",
        Integer.class
    );

    callRemoteServiceOrWait(holdMs);

    jdbc.update(
        "update lab_job set status = ? where id = ?",
        "DONE",
        1L
    );

    return new HoldResult(pid, holdMs);
}
~~~

Phiên bản có transaction ngắn:

~~~java
public void handleRequest(long jobId) {
    RemoteResult remote = remoteClient.fetch(jobId);

    transactionTemplate.executeWithoutResult(status -> {
        jdbc.update(
            "update lab_job set status = ? where id = ?",
            remote.status(),
            jobId
        );
    });
}
~~~

Đây là ví dụ cấu trúc; RemoteResult, remoteClient và transactionTemplate được cung cấp bởi ứng dụng. transactionTemplate phải dùng cùng DataSource với JdbcTemplate. Ví dụ minh họa việc hoàn tất I/O ngoài trước khi mở transaction. Trong hệ thống thực tế, nếu remote call và database update cần một workflow nhất quán, không thể chỉ di chuyển call tùy ý mà bỏ qua semantics. Dùng state machine, idempotency key, outbox/inbox hoặc saga để xử lý side effect qua nhiều hệ thống.

### Khi cần đọc trước rồi mới gọi remote

Một pattern có thể là:

1. Đọc dữ liệu cần thiết trong transaction ngắn.
2. Kết thúc transaction.
3. Gọi remote service với deadline.
4. Mở transaction mới để ghi kết quả.
5. Kiểm tra version/optimistic lock để phát hiện dữ liệu đã thay đổi trong khoảng giữa.

Không giữ transaction và connection trong suốt network call chỉ để tránh thiết kế lại consistency.

### Khi cần phát event sau commit

Dùng transactional outbox: ghi thay đổi nghiệp vụ và outbox record trong cùng transaction ngắn; publisher gửi event sau commit và đánh dấu đã gửi. Điều này tránh giữ database transaction mở trong khi chờ broker/network và hỗ trợ retry có kiểm soát.

## 14. Chạy lại sau khi sửa

Thay endpoint lab giữ transaction bằng operation ngắn hoặc thêm endpoint fixed để chỉ chạy câu SQL rồi trả về. Khởi chạy năm request đồng thời, sau đó request thứ sáu.

Kết quả mong đợi:

- Connection được trả về ngay sau phần SQL.
- Active có thể tăng ngắn hạn nhưng nhanh chóng giảm.
- Idle trở lại sau request.
- Pending không tích tụ kéo dài.
- Request thứ sáu không timeout do pool starvation.
- PostgreSQL không còn năm session idle in transaction kéo dài.

So sánh hai lần chạy:

| Chỉ số | Transaction giữ 10 giây | Transaction ngắn |
|---|---|---|
| Active connections | Chạm max và giữ lâu | Tăng ngắn rồi giảm |
| Idle connections | 0 trong thời gian giữ | Có connection sẵn sàng |
| Pending | Tăng khi concurrency vượt pool | Thấp hoặc thoáng qua |
| Acquire latency | Cao, có timeout | Thấp |
| Idle in transaction | Kéo dài | Không kéo dài |
| Request p95/p99 | Tăng mạnh | Gần baseline hơn |

## 15. Vì sao chỉ tăng maximumPoolSize không phải cách sửa đầu tiên?

Tăng pool size có thể giảm queue tạm thời, nhưng cũng cho phép nhiều transaction cùng giữ connection lâu hơn. Database có giới hạn connection, memory cho backend, CPU, I/O và lock throughput.

Tổng connection demand cần tính trên toàn deployment:

\[
C_{total} =
R \times P + C_{workers} + C_{admin} + C_{other}
\]

Trong đó R là số replica ứng dụng, P là maximumPoolSize mỗi replica. Cộng thêm worker, migration, monitoring và các client khác. Tổng này phải nằm dưới database max_connections sau khi trừ reserved capacity cho quản trị và failover.

Ví dụ 8 replica, mỗi replica pool max 20 sẽ có thể mở tới 160 connection chỉ từ service đó. Tăng pool từ 5 lên 20 có thể làm sự cố database nặng hơn khi rollout hoặc autoscaling.

### Pool size và concurrency limit là hai khái niệm

- Pool size giới hạn số connection đồng thời.
- Admission control giới hạn số operation được phép vào vùng cần database.
- Executor giới hạn số worker thread.
- Queue giới hạn số công việc chờ.

Không để một lượng request không giới hạn xếp hàng chờ connection. Có thể dùng semaphore/bulkhead trước đoạn database-critical và trả 429/503 khi hết capacity.

## 16. Timeout nào giải quyết phần nào?

| Timeout/setting | Giới hạn | Không giải quyết |
|---|---|---|
| Hikari connectionTimeout | Thời gian chờ mượn connection | Transaction đang giữ connection quá lâu |
| JDBC query timeout | Thời gian một statement | Code Java sleep hoặc chờ HTTP ngoài transaction |
| PostgreSQL statement_timeout | Thời gian statement trên server | Toàn bộ thời gian transaction nếu không chạy statement |
| PostgreSQL lock_timeout | Thời gian chờ lock | Pool connection bị giữ do app chờ |
| Spring transaction timeout | Deadline transaction theo integration | Không bảo đảm mọi blocking call ngoài DB bị interrupt |
| HTTP client timeout | Thời gian chờ remote call | Không tự đóng transaction nếu code vẫn mở |
| Hikari maxLifetime | Tuổi tối đa connection được pool quản lý | Không cưỡng bức đóng connection đang được mượn |
| leakDetectionThreshold | Cảnh báo connection giữ lâu | Không tự thu hồi connection |

Có thể đặt timeout ở nhiều tầng nhưng phải thống nhất với request deadline. Hikari connectionTimeout quá dài làm request thread chờ lâu; quá ngắn có thể gây lỗi khi database có spike ngắn. Chọn theo SLO và capacity, không coi timeout là biện pháp chữa gốc.

### PostgreSQL statement và lock timeout

Trong transaction có thể đặt giới hạn phù hợp cho statement/lock:

~~~sql
SET LOCAL statement_timeout = '2s';
SET LOCAL lock_timeout = '500ms';
~~~

SET LOCAL chỉ có hiệu lực trong transaction hiện tại. Nó không giới hạn thời gian Java thread sleep giữa hai câu SQL. Nếu dùng transaction timeout ở framework, kiểm tra cách driver và transaction manager áp dụng timeout trong phiên bản thực tế.

## 17. Kiểm tra leak detection đúng cách

Leak detection threshold của HikariCP giúp phát hiện connection bị giữ lâu hơn ngưỡng. Trong lab, threshold ba giây và transaction giữ mười giây sẽ tạo cảnh báo.

Đọc stack trace để xác định nơi connection được mượn. Khi connection được trả, Hikari có thể ghi nhận connection đã được returned. Điều này giúp phân biệt long hold với leak kéo dài.

Không đặt threshold quá thấp trong production vì query/transaction hợp lệ có thể vượt ngưỡng và tạo log noise. Đặt theo expected connection usage duration và dùng metrics acquire/usage để quan sát xu hướng.

Leak detection không thay thế try-with-resources cho JDBC thuần hoặc transaction management đúng. Với Spring JdbcTemplate, framework quản lý statement/result set; ứng dụng cần quản lý transaction boundary và các resource tự tạo.

## 18. Bảo vệ ứng dụng khi pool gần cạn

Các biện pháp:

- Giới hạn concurrency của operation cần DB bằng semaphore hoặc bulkhead.
- Dùng queue hữu hạn và admission control.
- Trả lỗi overload sớm thay vì giữ request thread chờ vô hạn.
- Đặt request deadline và connection acquire timeout phù hợp.
- Giảm thời gian transaction và query.
- Dừng retry khi pool pending cao.
- Tách pool cho workload khác nhau nếu có lý do và database đủ capacity.
- Giữ reserved connection/capacity cho health/administration nếu kiến trúc yêu cầu.
- Theo dõi active, idle, pending, acquire latency, timeout và transaction age.
- Load shed workload ưu tiên thấp trước khi core traffic bị ảnh hưởng.

Tách pool không tạo thêm capacity database. Tổng maximum connections của tất cả pool vẫn phải nằm trong budget.

## 19. Mở rộng lab: lock contention

Sau khi tái hiện pool starvation do Thread.sleep, có thể chạy một thử nghiệm riêng để quan sát lock wait.

Ví dụ tạo bảng:

~~~sql
CREATE TABLE pool_lab_counter (
    id BIGINT PRIMARY KEY,
    value BIGINT NOT NULL
);

INSERT INTO pool_lab_counter (id, value)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
~~~

Session A mở transaction và cập nhật row nhưng giữ transaction chưa commit:

~~~sql
BEGIN;
UPDATE pool_lab_counter
SET value = value + 1
WHERE id = 1;

SELECT pg_sleep(8);
COMMIT;
~~~

Session B chạy cùng UPDATE trong lúc A đang giữ row lock. B sẽ chờ lock. Nếu nhiều request như B cùng dùng pool nhỏ, connection có thể bị giữ trong thời gian chờ lock và làm pool pending tăng.

Đây là một nguyên nhân khác của pool starvation: connection đang bận chờ database lock, không phải ứng dụng ngủ trong transaction. Dùng pg_stat_activity, pg_blocking_pids và query plan để tìm blocker. Không chạy thử nghiệm lock trên database dùng chung hoặc dữ liệu quan trọng.

## 20. Mở rộng lab: nhiều replica và tổng connection budget

Chạy hai hoặc nhiều instance ứng dụng, mỗi instance có maximum-pool-size bằng năm. Khi mỗi instance tải đầy, database có thể nhận tổng số connection bằng số replica nhân pool size.

Ví dụ:

| Replica | Pool max | Tổng tối đa |
|---:|---:|---:|
| 1 | 5 | 5 |
| 2 | 5 | 10 |
| 4 | 5 | 20 |
| 8 | 5 | 40 |

Thêm connection từ migration, admin tool, monitoring và service khác. Khi autoscaling tăng replica, connection demand có thể tăng nhanh hơn dự kiến. Capacity plan phải dùng tổng connection budget, không chỉ xem pool size trong một Pod.

## 21. Bài tập thực hành

1. Chạy baseline với một request ngắn và ghi lại active/idle/acquire latency.
2. Cấu hình pool max bằng năm và connectionTimeout một giây.
3. Gửi năm request giữ transaction mười giây.
4. Gửi request thứ sáu và ghi nhận timeout.
5. Chụp Hikari active/idle/pending/timeout trong lúc pool đầy.
6. Truy vấn pg_stat_activity và xác định trạng thái transaction.
7. Chụp thread dump và tìm thread chờ Hikari connection.
8. Thay Thread.sleep bằng một operation chạy ngoài transaction.
9. Chạy lại cùng concurrency và so sánh metrics.
10. Tăng số replica giả lập và tính tổng database connection budget.
11. Thử lock contention riêng và phân biệt nó với application sleep.
12. Viết một assertion tự động để xác nhận pending trở về 0 sau khi tải kết thúc.

### Câu hỏi tự đánh giá

- Vì sao câu SELECT pg_backend_pid() cần thiết trước Thread.sleep?
- Vì sao PostgreSQL hiển thị idle in transaction trong khi Hikari active vẫn bằng năm?
- Nếu active=max nhưng pending=0, có thể kết luận pool đang lỗi không?
- Nếu wait_event_type là Lock, cần điều tra điều gì?
- Vì sao tăng maximumPoolSize có thể làm database tệ hơn?
- Leak detection có tự đóng connection không?
- Hikari connectionTimeout có giới hạn thời gian SQL chạy không?
- Vì sao không nên gọi HTTP service trong một transaction đang mở?
- Nếu cần cập nhật database rồi phát event, outbox giải quyết vấn đề nào?
- Tổng connection budget thay đổi thế nào khi số replica tăng gấp đôi?

## 22. Assertion và tiêu chí hoàn thành lab

Lab được coi là hoàn thành khi có đủ bằng chứng:

| Assertion | Khi giữ transaction lâu | Sau khi sửa |
|---|---|---|
| Năm request đầu cùng active | PASS | Có thể active ngắn |
| Active đạt pool max | PASS | Không giữ ở max kéo dài |
| Request thứ sáu chờ/timeout | PASS | Không timeout do pool starvation |
| Pending tăng | PASS | Trở về 0 nhanh |
| PostgreSQL thấy transaction mở lâu | PASS | Không còn transaction idle kéo dài |
| Thread dump thấy chờ Hikari | Có thể PASS khi request dư chờ | Không còn kéo dài |
| Connection được trả về pool | Sau khi transaction kết thúc | Sau mỗi DB unit ngắn |
| Không có pending sau khi workload kết thúc | PASS sau khi request kết thúc | PASS |

Ghi lại:

- Pool configuration.
- Số request đồng thời.
- Hold duration.
- Connection timeout.
- Active/idle/pending/max.
- Acquire latency và timeout count.
- PostgreSQL transaction age/state.
- Request latency và HTTP status.
- Thay đổi code đã áp dụng.
- Kết quả chạy lại.

Không chỉ ghi “hết lỗi”. Cần giữ số liệu trước/sau để chứng minh transaction boundary mới giảm connection hold time.

## 23. Cleanup môi trường lab

Sau khi hoàn tất:

- Dừng ứng dụng profile pool-lab.
- Dừng PostgreSQL Compose nếu không còn dùng.
- Xóa job PowerShell còn tồn tại.
- Xác nhận không còn request lab đang giữ transaction.
- Không để endpoint /lab/hold được bật trong profile production.
- Không giữ credential lab trong cấu hình triển khai thật.

Lệnh dừng database lab:

~~~sh
docker compose down
~~~

Không dùng volume removal nếu muốn giữ dữ liệu lab để xem lại; chỉ xóa volume khi chắc chắn không cần dữ liệu.

## 24. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi HTTP hoặc sleep trong transaction | Giữ connection trong lúc không dùng DB | Đưa I/O ra ngoài transaction |
| Tăng pool size ngay lập tức | Tăng áp lực lên database | Đo hold time và tổng connection budget |
| Chỉ xem database CPU | Bỏ qua pool queue ở application | Xem Hikari và pg_stat_activity |
| Coi idle in transaction là Hikari idle | Chẩn đoán sai connection state | Phân biệt hai lớp |
| Nghĩ leak detection tự thu hồi | Connection vẫn bị giữ | Sửa lifecycle/transaction owner |
| Tăng connectionTimeout để tránh lỗi | Request thread chờ lâu hơn | Giữ timeout theo SLO và sửa nguyên nhân |
| Retry khi pool đang pending cao | Tạo thêm request chờ connection | Dừng retry và admission control |
| Đóng connection pool khi request đang chạy | Transaction/rollback thất bại | Drain borrower trước khi close |
| Chỉ kiểm tra một replica | Bỏ sót tổng connection demand | Tính toàn deployment |
| Cho queue vô hạn trước pool | Latency và thread usage tăng | Queue hữu hạn và load shedding |
| Nhầm lock wait với pool leak | Sửa sai tầng | Dùng pg_blocking_pids và wait_event |
| Không kiểm tra self-invocation | @Transactional không chạy như kỳ vọng | Gọi qua Spring proxy/bean |

## 25. Checklist áp dụng vào service thật

- [ ] Đo connection acquire latency và connection usage duration.
- [ ] Theo dõi active, idle, pending, max và timeout count.
- [ ] Đo transaction duration và số transaction dài.
- [ ] Kiểm tra code có HTTP/file/sleep/CPU work bên trong transaction.
- [ ] Dùng transaction boundary ngắn, rõ ràng.
- [ ] Đảm bảo mọi connection/statement/result set có owner và cleanup.
- [ ] Đặt statement_timeout và lock_timeout phù hợp ở database.
- [ ] Đặt request deadline và connectionTimeout phù hợp với SLO.
- [ ] Không retry khi pool pending hoặc database saturation cao.
- [ ] Giới hạn concurrency và queue trước database.
- [ ] Tính tổng connection demand trên tất cả replica và worker.
- [ ] Dành capacity cho admin, migration và monitoring.
- [ ] Dùng outbox/idempotency khi workflow có side effect ngoài database.
- [ ] Cảnh báo khi pending/acquire latency/transaction age tăng.
- [ ] Kiểm thử starvation, lock contention và recovery bằng workload cô lập.

## Kết luận

Connection pool starvation xuất hiện khi các request cần database connection nhưng connection đang bị giữ quá lâu hoặc không được trả về. Trong lab, năm transaction cùng chờ ở tầng ứng dụng chiếm toàn bộ Hikari pool; request thứ sáu chờ tới connectionTimeout rồi thất bại. PostgreSQL có thể hiển thị các session idle in transaction, trong khi Hikari vẫn đếm chúng là active vì application chưa trả connection.

Cần kết hợp Hikari metrics, pg_stat_activity và thread dump để phân biệt transaction dài, query chậm, lock wait và connection leak. Cách sửa bền vững là rút ngắn transaction boundary, không giữ connection trong khi chờ HTTP hoặc công việc ngoài database, và dùng outbox/state machine khi cần phối hợp side effect.

Connection timeout, leak detection và pool size là công cụ giới hạn hoặc chẩn đoán. Chúng không thay thế việc quản lý transaction đúng. Hãy đo thời gian giữ connection, giới hạn concurrency/queue, tính tổng connection budget trên mọi replica và kiểm chứng bằng cùng workload trước/sau khi sửa.

