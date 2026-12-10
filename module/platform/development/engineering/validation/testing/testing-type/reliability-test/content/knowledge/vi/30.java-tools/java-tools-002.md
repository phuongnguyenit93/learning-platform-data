# Testcontainers để tạo dependency và quản lý vòng đời môi trường

Kiểm thử độ tin cậy cần tái tạo các điều kiện phụ thuộc mà ứng dụng gặp trong thực tế: database, message broker, cache, dịch vụ HTTP hoặc proxy mạng. Nếu bài kiểm thử dùng dependency dùng chung, dữ liệu và trạng thái môi trường có thể thay đổi giữa các lần chạy; nếu chỉ mock dependency, bài kiểm thử không xác minh được giao thức, kết nối, timeout, transaction hoặc hành vi phục hồi thực tế.

**Testcontainers for Java** cung cấp cách khởi chạy các container Docker ngay trong test, kết nối ứng dụng đến các dependency đó, chờ chúng sẵn sàng, rồi dừng và dọn tài nguyên sau khi kiểm thử. Mỗi lần chạy có thể tạo môi trường cô lập với phiên bản image và cấu hình được khai báo trong code. Nhờ vậy, nhóm có thể kiểm tra hành vi của ứng dụng khi dependency khởi động, ngừng hoạt động, phục hồi hoặc thay đổi trạng thái.

Testcontainers giúp kiểm soát vòng đời môi trường kiểm thử; nó không tự chứng minh hệ thống production có độ tin cậy tương đương. Mức độ đại diện phụ thuộc vào image, cấu hình, topology, dữ liệu và cách tạo lỗi. Một container database đơn lẻ không mô phỏng đầy đủ cụm database có replication, failover và fencing. Cần xác định rõ điều gì được kiểm tra trong container và điều gì vẫn cần kiểm thử ở môi trường tích hợp hoặc staging.

## 1. Vai trò của Testcontainers trong kiểm thử độ tin cậy

Testcontainers phù hợp khi cần chạy dependency thật trong một test tự động mà không yêu cầu mỗi lập trình viên tự cài đặt và duy trì dịch vụ đó trên máy.

Các dependency thường được dùng:

- Database như PostgreSQL, MySQL hoặc các hệ quản trị có image phù hợp.
- Message broker như Kafka hoặc RabbitMQ.
- Cache như Redis.
- Dịch vụ HTTP giả lập hoặc service thật có thể chạy bằng container.
- Proxy để quan sát hoặc tạo lỗi mạng giữa ứng dụng và dependency.
- Các dịch vụ hỗ trợ như object storage, identity provider hoặc search engine.

Trong module kiểm thử độ tin cậy, Testcontainers có thể hỗ trợ xác minh:

- Ứng dụng chỉ bắt đầu test sau khi dependency thực sự sẵn sàng.
- Connection pool xử lý đúng khi database dừng và kết nối cũ mất hiệu lực.
- Retry, timeout và circuit breaker phản ứng theo chính sách.
- Message được publish/consume đúng khi broker khởi động lại hoặc kết nối bị gián đoạn.
- Cache miss, eviction và rebuild không làm sai dữ liệu.
- Tác vụ cleanup và teardown không để lại trạng thái ảnh hưởng lần chạy tiếp theo.
- Các bài test có thể lặp lại với cùng image, cấu hình và dữ liệu đầu vào.

Mock vẫn hữu ích cho unit test và kiểm tra các nhánh logic hiếm. Container dependency bổ sung lớp kiểm tra tích hợp với giao thức và hành vi thực của dịch vụ.

## 2. Mô hình vòng đời của một dependency container

Một bài test dùng Testcontainers thường có các bước:

1. **Khai báo image:** chọn image và phiên bản cụ thể.
2. **Cấu hình container:** cổng, biến môi trường, volume, network, command và giới hạn cần thiết.
3. **Khởi chạy:** Docker tạo và chạy container.
4. **Chờ readiness:** test chờ điều kiện chứng minh dịch vụ có thể nhận thao tác cần thiết.
5. **Cấu hình ứng dụng:** lấy host và mapped port thực tế, rồi đưa endpoint vào client hoặc ứng dụng.
6. **Thực thi test:** tạo dữ liệu, gửi request, tạo tải hoặc fault injection và thu thập bằng chứng.
7. **Dọn dẹp:** đóng ứng dụng/client, dừng container và giải phóng network hoặc volume tạm.

Vòng đời này phải có thứ tự. Nếu ứng dụng kết nối trước khi dependency sẵn sàng, test có thể thất bại ngẫu nhiên. Nếu container bị dừng trước khi request đang chạy kết thúc, lỗi teardown có thể bị hiểu nhầm là lỗi sản phẩm.

### Container lifetime và test lifetime

Với JUnit 5, Testcontainers cung cấp extension để quản lý container được đánh dấu bằng @Container trong lớp có @Testcontainers.

- Container khai báo static thường được khởi động một lần cho lớp test và dừng sau khi lớp hoàn tất.
- Container là field instance thường được khởi động và dừng theo từng test method.

Lựa chọn này ảnh hưởng đến tốc độ, độ cô lập và trạng thái dữ liệu. Dùng container chung cho cả lớp nhanh hơn nhưng các test phải tự làm sạch dữ liệu và không được phụ thuộc thứ tự chạy. Dùng container cho mỗi test tạo mức cô lập cao hơn nhưng tăng thời gian và tài nguyên Docker.

Không nên chọn lifetime chỉ để làm test chạy nhanh. Nếu test kiểm tra restart, migration hoặc trạng thái cache, cần xác định rõ phần trạng thái nào được giữ giữa các bước và phần nào phải được tạo mới.

## 3. Khai báo dependency bằng image có phiên bản cố định

Nên pin image theo tag phiên bản cụ thể hoặc digest đã được kiểm soát. Tránh dùng latest vì nội dung image có thể thay đổi giữa hai lần chạy mà code test không đổi.

Ví dụ dùng PostgreSQL container:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

class DatabaseReliabilityTest {
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        )
        .withDatabaseName("reliability_test")
        .withUsername("test_user")
        .withPassword("test_password");
}
```

Ví dụ trên chỉ khai báo image và thông tin khởi tạo. Trong dự án thực tế, version image, thông tin xác thực và cấu hình phải phù hợp với dependency mà ứng dụng hỗ trợ. Không đưa credential production vào test; dùng dữ liệu thử nghiệm không có quyền truy cập hệ thống thật.

Với module chuyên biệt của Testcontainers, có thể dùng container type đã đóng gói cấu hình cho một dependency. Khi không có module phù hợp, GenericContainer cho phép khai báo image và cổng thủ công. Nên ưu tiên cấu hình có thể đọc, kiểm tra và tái sử dụng thay vì tự dựng một lệnh Docker dài khó bảo trì.

## 4. Ví dụ với JUnit 5

Đoạn mã sau minh họa container được quản lý theo vòng đời của lớp test:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class DatabaseConnectionTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @Test
    void databaseAcceptsAConnection() throws Exception {
        try (var connection = java.sql.DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword())) {
            assertTrue(connection.isValid(2));
        }
    }
}
```

Testcontainers extension khởi động container trước khi chạy test và dừng nó theo lifetime đã chọn. Ví dụ này chỉ kiểm tra kết nối JDBC cơ bản. Với kiểm thử độ tin cậy, cần mở rộng sang truy vấn thực, transaction, timeout, lỗi kết nối, dữ liệu và khả năng phục hồi.

Nếu tự quản lý vòng đời, có thể gọi start() và stop() trong try/finally hoặc dùng cấu trúc quản lý tài nguyên phù hợp. Đảm bảo stop() được gọi ngay cả khi assertion hoặc setup thất bại. Không để container chạy sót qua nhiều lần test vì nó có thể chiếm cổng, bộ nhớ hoặc giữ dữ liệu cũ.

## 5. Lấy endpoint động và không cố định host port

Testcontainers thường ánh xạ cổng bên trong container sang một cổng khả dụng trên host. Test nên lấy endpoint từ container đang chạy:

```java
String host = postgres.getHost();
Integer port = postgres.getMappedPort(5432);
String jdbcUrl = "jdbc:postgresql://" + host + ":" + port
    + "/" + postgres.getDatabaseName();
```

Không giả định dependency luôn nằm ở localhost:5432. Docker có thể chọn cổng host khác để tránh xung đột hoặc chạy trong môi trường CI có cấu trúc mạng riêng. Dùng host và mapped port do Testcontainers cung cấp giúp test hoạt động ổn định hơn trên máy lập trình viên và CI.

Khi ứng dụng chạy bên trong một container khác cùng Docker network, nó thường kết nối qua network alias và cổng nội bộ của dependency, không dùng mapped host port. Cần phân biệt rõ:

- Test chạy trên JVM host: dùng getHost() và getMappedPort(...).
- Ứng dụng chạy trong Docker network: dùng alias và cổng container.

Sai endpoint là nguyên nhân phổ biến khiến test chạy được ở máy này nhưng thất bại trong CI.

## 6. Readiness: container đang chạy chưa chắc dependency đã sẵn sàng

Trạng thái container running chỉ cho biết tiến trình container đang tồn tại. Database có thể còn recovery, broker chưa tạo xong metadata hoặc HTTP service chưa load cấu hình. Test cần một wait strategy phù hợp.

Các kiểu chờ thường dùng:

- **Listening port:** cổng đã mở và có thể nhận kết nối TCP.
- **HTTP response:** endpoint health trả status dự kiến.
- **Log message:** log có thông báo thể hiện ứng dụng đã hoàn tất khởi động.
- **Health check:** trạng thái health của container đạt điều kiện được cấu hình.
- **Custom wait:** một thao tác hoặc script xác minh khả năng cần dùng.

Ví dụ chờ HTTP endpoint:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service =
    new GenericContainer<>(
        DockerImageName.parse("example-service:1.4.2")
    )
    .withExposedPorts(8080)
    .waitingFor(
        Wait.forHttp("/health")
            .forStatusCode(200)
    );
```

Nếu ứng dụng cần thao tác ghi database, một cổng TCP mở hoặc health endpoint chỉ kiểm tra process có thể chưa đủ. Hãy dùng probe kiểm tra đúng khả năng: kết nối bằng credential ứng dụng, truy vấn đại diện hoặc thao tác kiểm thử có thể rollback.

Đặt startup timeout hữu hạn và thông báo lỗi đủ chi tiết. Khi wait timeout, cần xem container log, exit code, health status và cấu hình. Không tăng timeout vô hạn để che lỗi khởi động.

## 7. Tạo nhiều dependency trong cùng một môi trường

Một luồng nghiệp vụ có thể cần database, broker và cache cùng hoạt động. Có thể tạo từng container và khởi động chúng theo trình tự phù hợp. Ví dụ:

```java
Network network = Network.newNetwork();

GenericContainer<?> redis =
    new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
        .withNetwork(network)
        .withNetworkAliases("cache")
        .withExposedPorts(6379);

PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>(
        DockerImageName.parse("postgres:16-alpine")
    )
    .withNetwork(network)
    .withNetworkAliases("database");

redis.start();
postgres.start();
```

Trong ví dụ này, các container cùng tham gia một network và có alias để container khác truy cập bằng tên ổn định. Trong test hoàn chỉnh, cần đóng cả hai container và network trong teardown; ví dụ chỉ tập trung vào cấu hình kết nối.

Khi ứng dụng cũng chạy trong container, có thể nối nó vào cùng network. Khi đó, cấu hình ứng dụng có thể tham chiếu database:5432 hoặc cache:6379. Nếu ứng dụng chạy trên JVM host, dùng mapped port thay vì alias nội bộ.

Thứ tự startup nên phản ánh dependency graph. Một service chỉ nên được khởi động hoặc đánh dấu ready khi dependency thiết yếu đã sẵn sàng. Nếu có nhiều container độc lập, có thể khởi động song song để tiết kiệm thời gian, nhưng chỉ khi chúng không phụ thuộc vào nhau trong giai đoạn startup.

## 8. Cấu hình dữ liệu ban đầu và tính lặp lại

Test đáng tin cậy cần biết chính xác trạng thái dữ liệu trước khi chạy. Có thể dùng:

- Script khởi tạo schema và dữ liệu tối thiểu.
- Migration chạy giống quy trình của ứng dụng.
- Fixture được nạp với ID ổn định.
- Transaction rollback cho test không cần giữ dữ liệu.
- Database hoặc namespace riêng cho từng test.

Với PostgreSQL container, có thể cấu hình script khởi tạo qua API của module phù hợp, hoặc chạy migration bằng chính công cụ ứng dụng dùng. Không nên duy trì hai bộ schema khác nhau giữa test và production.

Dữ liệu test cần có các đặc điểm:

- Tạo được từ đầu mà không phụ thuộc dữ liệu trên máy.
- Có giá trị và trạng thái đủ để kiểm tra tính toàn vẹn.
- Không chứa dữ liệu nhạy cảm thật.
- Có thể dọn sạch hoặc cô lập theo database/schema/tenant.
- Có thể xác định bằng Run ID hoặc fixture ID để đối soát.

Nếu test dùng container chung cho nhiều method, cần reset dữ liệu trước mỗi test hoặc bảo đảm test độc lập. Không dựa vào thứ tự chạy JUnit; chạy riêng một test hoặc chạy song song không được làm thay đổi kết quả.

## 9. Kiểm tra timeout và lỗi khởi động dependency

Testcontainers giúp tạo tình huống dependency chậm hoặc không sẵn sàng bằng cách cấu hình startup, readiness và hành vi dịch vụ trong môi trường kiểm thử.

Các tình huống:

- Image không thể pull hoặc không khởi động.
- Service process chạy nhưng readiness không đạt.
- Database recovery lâu hơn startup timeout.
- Dependency chấp nhận TCP nhưng từ chối xác thực.
- Dependency sẵn sàng nhưng truy vấn hoặc publish bị timeout.
- Một container thoát giữa lúc test đang chạy.

Mỗi tình huống cần kiểm tra ứng dụng phân biệt lỗi môi trường test với lỗi nghiệp vụ. Nếu container không thể khởi động vì Docker daemon thiếu tài nguyên, test có thể là blocked hoặc infrastructure failure. Nếu container sẵn sàng nhưng ứng dụng xử lý timeout sai theo tiêu chí, đó là lỗi sản phẩm.

## 10. Kiểm thử kết nối bị ngắt và phục hồi

Với database hoặc broker, có thể tạo dependency container rồi kiểm tra hành vi ứng dụng khi kết nối bị gián đoạn. Một quy trình mẫu:

1. Khởi động dependency và ứng dụng.
2. Tạo connection pool hoặc session đang hoạt động.
3. Gửi một số request đọc/ghi và ghi baseline.
4. Tạo sự cố có kiểm soát bằng cách dừng dependency hoặc chặn đường mạng qua proxy.
5. Xác minh client nhận lỗi trong timeout giới hạn, loại bỏ kết nối hỏng và không giữ request vô hạn.
6. Khôi phục dependency hoặc đường mạng.
7. Giữ nguyên tiến trình ứng dụng để kiểm tra reconnect, thay vì restart ứng dụng và xóa trạng thái client cũ.
8. Xác minh request mới thành công, pool được tạo lại và circuit breaker đóng theo điều kiện.
9. Đối soát request có kết quả chưa xác định để phát hiện mất hoặc trùng dữ liệu.

Nếu cần kiểm tra trạng thái database sau restart, hãy phân biệt container restart với việc tạo container mới. Khi dùng container mới, endpoint và mapped port có thể thay đổi; ứng dụng cần nhận endpoint mới qua cơ chế được test. Nếu mục tiêu là giữ dữ liệu qua restart, cần cấu hình volume phù hợp và xác minh rõ dữ liệu nào phải còn.

Không nên giả định thao tác stop() rồi start() trên cùng đối tượng container sẽ mô phỏng mọi loại restart production. Hành vi cụ thể phụ thuộc phiên bản thư viện và cách container được quản lý. Với test cần chắc chắn về trạng thái mới, hãy định nghĩa rõ việc tái tạo container, giữ/xóa volume và cập nhật endpoint.

## 11. Dùng proxy để kiểm thử lỗi mạng

Một dependency container có thể luôn hoạt động, nhưng đường kết nối từ ứng dụng đến dependency vẫn gặp lỗi. Proxy như Toxiproxy có thể được chạy bằng Testcontainers để tạo độ trễ, ngắt kết nối hoặc giới hạn băng thông giữa hai phía.

Các tình huống có thể kiểm tra:

- Thêm latency và jitter để xác minh timeout.
- Reset hoặc cắt kết nối đang mở để kiểm tra stale connection.
- Giới hạn băng thông để quan sát backlog và throughput.
- Tạo thời gian mất kết nối rồi khôi phục để đo reconnect.
- Tạo lỗi chỉ trên một đường phụ thuộc trong khi đường khác vẫn hoạt động.

Khi dùng proxy, ứng dụng phải kết nối qua proxy thay vì đi thẳng đến dependency. Nếu test vô tình dùng endpoint trực tiếp, fault injection sẽ không tác động đến request và kết quả có thể tạo false pass.

Mỗi fault cần có target, thời lượng, cường độ, điều kiện dừng và bước gỡ lỗi. Sau test, xác minh proxy đã bỏ cấu hình fault và đường kết nối bình thường được phục hồi. Không để fault còn tồn tại làm ảnh hưởng test tiếp theo.

## 12. Quản lý teardown và cleanup

Teardown là một phần của tính lặp lại. Nếu container, network hoặc volume tạm còn tồn tại, lần chạy sau có thể gặp xung đột cổng, dùng dữ liệu cũ hoặc tiêu thụ tài nguyên ngoài dự kiến.

Thứ tự dọn dẹp nên tính đến dependency:

1. Ngừng tạo request mới và chờ request đang chạy hoàn tất hoặc hủy theo deadline.
2. Đóng client, connection pool và executor của ứng dụng.
3. Dừng container ứng dụng nếu test có chạy ứng dụng trong container.
4. Dừng các dependency theo thứ tự an toàn.
5. Đóng network và xóa volume tạm do test sở hữu.
6. Thu thập log, exit code và bằng chứng cần thiết trước khi tài nguyên bị xóa.

Testcontainers thường dùng Resource Reaper (Ryuk) để hỗ trợ dọn các tài nguyên được gắn nhãn sau khi test kết thúc. Tuy nhiên, nhóm vẫn cần quản lý rõ tài nguyên tự tạo, volume, network và tiến trình bên ngoài. Không dựa vào cleanup nền để bỏ qua teardown đúng thứ tự.

Nếu test thất bại, vẫn cần lưu log và trạng thái container trước khi dọn. Có thể cung cấp chế độ debug giữ lại tài nguyên trong môi trường phát triển, nhưng CI bình thường cần cleanup xác định để tránh rò rỉ.

## 13. Parallel test và cô lập tài nguyên

Chạy test song song giúp giảm thời gian pipeline nhưng có thể gây xung đột nếu các test dùng chung container, database hoặc key.

Các biện pháp:

- Dùng container hoặc database/schema riêng theo test/class khi cần.
- Dùng cổng host được Testcontainers ánh xạ động.
- Dùng network alias và tên resource riêng cho mỗi môi trường.
- Tránh dùng tên queue, topic, table hoặc cache key cố định giữa các test song song nếu chúng có thể ghi đè nhau.
- Giới hạn tổng số container để tránh làm Docker host cạn CPU, memory hoặc disk.
- Ghi Run ID để liên kết log và dữ liệu của từng test.
- Không để một test dừng container mà test khác đang dùng.

Container static dùng chung trong lớp JUnit có thể phù hợp nếu các test reset dữ liệu và không chạy đồng thời trên cùng state. Nếu parallel execution được bật, cần kiểm tra thread safety và isolation; không giả định extension tự làm dữ liệu của các test độc lập.

## 14. Image, tài nguyên và tính ổn định của CI

Kết quả test có thể thay đổi vì image mới, tài nguyên Docker thiếu hoặc môi trường CI khác máy lập trình viên. Để giảm biến thiên:

- Pin image version hoặc digest.
- Dùng cấu hình gần với dependency mà ứng dụng hỗ trợ.
- Đặt giới hạn thời gian startup, test và shutdown.
- Thu thập log container khi readiness hoặc assertion thất bại.
- Theo dõi disk, memory, CPU và số container đồng thời.
- Dùng volume tạm; không dựa vào dữ liệu còn lại từ lần chạy trước.
- Tách lỗi Docker daemon/image pull khỏi lỗi ứng dụng.
- Cố định timezone, locale và các tham số môi trường có ảnh hưởng.

Không nên tăng thời gian chờ một cách tùy tiện mỗi khi CI chậm. Hãy xác định container mất thời gian ở bước pull image, process startup, readiness, migration hay test request. Timeout nên có cơ sở và vẫn hữu hạn để phát hiện lỗi thật.

## 15. Ví dụ: kiểm tra database dependency bằng Testcontainers

Một test tích hợp có thể xác minh ứng dụng tạo schema và thực hiện giao dịch qua database container:

```java
@Testcontainers
class OrderRepositoryReliabilityTest {

    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @Test
    void committedOrderCanBeReadBack() throws Exception {
        var dataSource = createDataSource(
            database.getJdbcUrl(),
            database.getUsername(),
            database.getPassword()
        );

        try (var connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            insertOrder(connection, "order-test-001");
            connection.commit();
        }

        try (var connection = dataSource.getConnection()) {
            assertTrue(orderExists(connection, "order-test-001"));
        }
    }
}
```

Các hàm createDataSource, insertOrder và orderExists đại diện cho code của ứng dụng, không phải API Testcontainers. Test thực tế cần migration và fixture có thể lặp lại, đồng thời dọn dữ liệu hoặc dùng database/schema riêng để tránh ảnh hưởng test khác.

Để mở rộng sang kiểm thử độ tin cậy, có thể tạo connection pool thay vì mở connection trực tiếp, tạo outage có kiểm soát, giữ ứng dụng chạy qua outage rồi xác minh pool tự phục hồi và giao dịch không mất hoặc trùng.

## 16. Ví dụ: kiểm tra broker và xử lý message

Với message broker, test nên xác minh không chỉ container khởi động mà còn topic/queue, quyền, producer và consumer hoạt động theo hợp đồng:

1. Khởi động broker container với cấu hình phiên bản đã pin.
2. Chờ readiness phù hợp với giao thức broker.
3. Tạo topic hoặc queue bằng fixture.
4. Publish message có ID duy nhất.
5. Xác minh consumer nhận và xử lý đúng.
6. Tạo gián đoạn kết nối trong lúc publish/consume.
7. Khôi phục broker và kiểm tra retry, redelivery, ack và offset.
8. Đối soát số message đã gửi, đã xử lý, còn chờ và dead-letter.

Nếu producer mất kết nối sau khi broker nhận message nhưng trước khi nhận xác nhận, kết quả publish có thể chưa xác định ở client. Handler cần idempotent hoặc có cơ chế deduplication để message được giao lại mà không tạo tác dụng nghiệp vụ trùng.

## 17. Các giới hạn khi dùng container làm mô hình production

Container dependency cung cấp môi trường có thể tái tạo, nhưng không tự đại diện đầy đủ cho hệ thống production:

- Một database container không tương đương cụm multi-zone có replication, quorum và failover.
- Storage local trong container không phản ánh mọi đặc tính của volume mạng hoặc managed storage.
- Network bridge không tái hiện đầy đủ DNS, service mesh, firewall và latency giữa vùng.
- Tài nguyên Docker trên CI có thể khác CPU, memory và disk của production.
- Một broker đơn lẻ không đại diện cho partition reassignment hoặc mất quorum.
- Image mặc định có thể dùng cấu hình bảo mật và durability khác production.
- Test chạy vài phút không chứng minh hành vi dài hạn hoặc lỗi hiếm theo chu kỳ.

Hãy dùng Testcontainers cho các kiểm tra tích hợp có thể lặp lại, sau đó bổ sung test trên staging hoặc môi trường chuyên biệt cho các thuộc tính cần topology, tải và failure domain gần production. Báo cáo cần nêu phạm vi đã mô phỏng và giới hạn chưa bao phủ.

## 18. Ma trận kiểm thử vòng đời dependency

| Tình huống | Cách tạo bằng môi trường container | Bằng chứng mong đợi |
| --- | --- | --- |
| Startup chậm | Dùng wait condition và startup timeout phù hợp | Ứng dụng không kết nối trước readiness; timeout có chẩn đoán |
| Dependency không khởi động | Dùng image/config không hợp lệ trong test kiểm soát | Test phân loại lỗi môi trường và không treo vô hạn |
| Database restart | Dừng/tạo lại dependency theo kịch bản đã định | Client loại connection cũ và reconnect đúng endpoint |
| Network latency | Đặt proxy giữa ứng dụng và dependency | Timeout, retry và latency phản ánh fault profile |
| Network partition | Ngắt đường proxy trong thời gian xác định | Request bị giới hạn thời gian; phục hồi sau khi mở lại |
| Broker redelivery | Ngắt kết nối quanh thời điểm ack | Message được xử lý lại an toàn, không tạo hiệu ứng trùng |
| Cache cold start | Khởi động cache rỗng | Warm-up/refill có giới hạn và source of truth không quá tải |
| Test chạy song song | Chạy nhiều test cùng lúc | Port, namespace và dữ liệu không xung đột |
| Test thất bại giữa chừng | Cố ý làm assertion/setup thất bại | Container, network và volume được dọn đúng |
| Image thay đổi | Chạy image version được pin trong pipeline | Kết quả có thể truy nguyên đến image và cấu hình |

Mỗi kịch bản cần ghi phiên bản image, cấu hình container, Run ID, tải, fault profile, thời gian và nguồn bằng chứng. Không dùng kết quả của một test chỉ kiểm tra container running để kết luận dependency đã sẵn sàng cho thao tác nghiệp vụ.

## 19. Bằng chứng và chẩn đoán

Một báo cáo kiểm thử dùng Testcontainers nên lưu:

- Phiên bản Testcontainers, JUnit và runtime Java.
- Docker image tag/digest và cấu hình container.
- Container name/ID theo Run ID nếu cần truy vết.
- Startup time, readiness result, wait strategy và timeout.
- Host/mapped port hoặc network alias đã dùng.
- Dữ liệu fixture, migration version và trạng thái ban đầu.
- Log stdout/stderr, exit code và health status khi test thất bại.
- Thời điểm fault injection, target, cường độ và thời điểm gỡ fault.
- Kết quả request, query, transaction, message và đối soát.
- Kết quả cleanup, tài nguyên còn lại và nguyên nhân nếu teardown thất bại.

Metric và log của ứng dụng nên gắn với test/run ID ở dạng phù hợp. Không ghi password, token hoặc dữ liệu nhạy cảm trong log container hay báo cáo. Với metric, dùng nhãn có tập giá trị giới hạn; ID duy nhất nên đặt trong log hoặc trace.

Khi test thất bại, phân loại nguyên nhân:

- Docker daemon hoặc image pull không sẵn sàng.
- Container process không khởi động.
- Readiness condition không đạt.
- Ứng dụng dùng sai host/port hoặc network.
- Dependency từ chối xác thực hoặc thao tác.
- Ứng dụng vi phạm timeout, retry, dữ liệu hoặc SLI.
- Cleanup thất bại và làm rò rỉ tài nguyên.

Phân loại đúng giúp tránh báo lỗi hạ tầng test thành lỗi sản phẩm hoặc bỏ qua lỗi ứng dụng bằng cách gọi chung là flaky test.

## 20. Checklist sử dụng Testcontainers

- [ ] Dependency image được pin theo version hoặc digest có kiểm soát.
- [ ] Container có cấu hình và dữ liệu ban đầu xác định.
- [ ] Readiness strategy xác minh đúng khả năng ứng dụng cần.
- [ ] Startup, connect, query và shutdown timeout đều hữu hạn.
- [ ] Ứng dụng dùng host/mapped port hoặc network alias đúng môi trường.
- [ ] Container lifetime phù hợp mức cô lập của test.
- [ ] Dữ liệu và namespace không phụ thuộc thứ tự hoặc lần chạy trước.
- [ ] Test outage giữ ứng dụng chạy nếu cần kiểm tra tự phục hồi của client.
- [ ] Fault injection tác động đúng đường kết nối mà ứng dụng sử dụng.
- [ ] Retry, timeout, circuit breaker và tính idempotent được xác minh.
- [ ] Test song song không xung đột cổng, network, volume hoặc dữ liệu.
- [ ] Teardown đóng client trước dependency và dọn tài nguyên tạm.
- [ ] Log, image version, Run ID và bằng chứng được lưu khi thất bại.
- [ ] Báo cáo nêu rõ giới hạn của topology container so với production.

Testcontainers giúp đưa dependency thật vào vòng đời kiểm thử Java theo cách có thể lặp lại và quản lý được. Khi image, readiness, endpoint, dữ liệu, fault và cleanup được kiểm soát, nhóm có thể kiểm tra sâu hơn hành vi kết nối, timeout, retry, phục hồi và tính toàn vẹn. Kết quả chỉ có giá trị trong phạm vi môi trường đã mô phỏng; các rủi ro phụ thuộc topology production vẫn cần được xác minh ở môi trường phù hợp.
