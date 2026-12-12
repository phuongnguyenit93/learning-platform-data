# Phân biệt Testcontainers, Docker Compose và môi trường dịch vụ có sẵn

> **Chương:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế integration test để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc ngoài. Bài học gắn việc chọn môi trường với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, nhằm tạo bộ test có giá trị và ổn định trong CI.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **Testcontainers**, **Docker Compose** và **dịch vụ kiểm thử được cấp sẵn** khác nhau ở cơ chế khởi tạo, điều phối, kết nối, cô lập và dọn tài nguyên.
2. Lựa chọn môi trường theo phạm vi kịch bản: một database/broker cho bài kiểm thử tích hợp, nhiều service cần phối hợp, hay hạ tầng/sandbox do tổ chức quản lý.
3. Cấu hình JUnit và Spring TestContext dùng **endpoint động** thay vì ghi cứng host/port; xác định đúng ranh giới mạng khi test và dịch vụ chạy ở các nơi khác nhau.
4. Thiết kế fixture, migration, transaction, readiness và cleanup phù hợp với mỗi phương án, nhất là khi CI chạy nhiều job song song.
5. Giải thích điều một bài test **đã chứng minh** và điều còn thiếu, tránh đánh đồng “chạy container thật” với “môi trường hoàn toàn giống production”.

## 1. Cùng một mục tiêu kiểm thử, ba cách cấp dependency

Giả sử một ứng dụng Spring Boot nhận `POST /orders`, chạy `OrderService`, ghi PostgreSQL và gửi `OrderCreated` qua Kafka. Ta muốn xác minh API thực sự commit bản ghi và, ở một kịch bản riêng, sự kiện đi đến broker.

Có ít nhất ba cách cung cấp PostgreSQL/Kafka cho bài kiểm thử:

- **Testcontainers:** JUnit hoặc mã cấu hình test khai báo các container; Testcontainers làm việc với runtime container để khởi tạo, lấy địa chỉ/cổng thực và quản lý vòng đời. Spring được nối với dependency này ngay trong test.
- **Docker Compose:** Một file Compose mô tả nhóm service, image, network, volume, healthcheck. Test runner hoặc pipeline chạy `docker compose up` và `docker compose down`; test dùng địa chỉ được cấu hình hoặc được phát hiện sau khi service khởi động.
- **Môi trường dịch vụ có sẵn (*pre-provisioned environment*):** PostgreSQL/Kafka/staging/sandbox đã được một hệ thống khác dựng trước. Bài test chỉ nhận endpoint, credential, namespace và quyền truy cập; bộ điều phối môi trường chịu trách nhiệm tính sẵn sàng/vòng đời.

Điểm chung quan trọng: **cả ba đều có thể chạy PostgreSQL hoặc Kafka thật**. Chất lượng integration test còn phụ thuộc luồng có đi qua JDBC/broker thật hay không, phiên bản/cấu hình có phù hợp không, assertion có kiểm tra tác dụng phụ sau commit/consume hay không.

## 2. Bản chất từng phương án

### 2.1. Testcontainers

Testcontainers là thư viện cho phép test quản lý dịch vụ container hóa theo chương trình. Trong Java, nó thường đi cùng JUnit Jupiter và Spring Boot. Một `PostgreSQLContainer` có thể khởi tạo engine PostgreSQL thực trên port được ánh xạ động. Test lấy `getJdbcUrl()`, `getUsername()`, `getPassword()` hoặc để Spring Boot `@ServiceConnection` cấu hình kết nối.

**Đặc trưng:**

- Khai báo dependency gần mã test, có thể chọn image/phiên bản phù hợp từng kịch bản.
- Runtime cấp host/port; tránh lệ thuộc `localhost:5432`.
- Cung cấp cơ chế đợi startup/ready, đọc log và quản lý vòng đời theo container/test.
- Phù hợp cho database, broker, cache và các service có Docker image/độ sẵn sàng dễ kiểm soát.
- Cần khả năng chạy container phù hợp trên máy lập trình viên và CI; việc tạo container có chi phí khởi động.

**Không tự động giải quyết:** schema migration, fixture, cleanup, transaction isolation, event ordering, business assertions hoặc mọi đặc điểm production như replication, IAM và network policy.

### 2.2. Docker Compose

Docker Compose là công cụ mô tả và điều phối **một tập service** bằng YAML. Compose có thể dựng API, PostgreSQL, Redis, Kafka, fake service, network, volume và cấu hình healthcheck trong một project. Thông thường vòng đời được điều khiển bằng lệnh từ developer/CI; một công cụ hoặc thư viện có thể điều khiển Compose thay cho người dùng nếu được cấu hình.

**Đặc trưng:**

- Tập trung định nghĩa quan hệ nhiều service và mạng trong một file dễ chạy thủ công.
- Hữu ích khi nhóm đã có Compose stack phục vụ phát triển hoặc kiểm thử smoke/integration nhiều thành phần.
- Service trong cùng Compose network có thể liên lạc bằng **service name**, ví dụ `postgres:5432`.
- Test chạy **trên host** thường cần **published port** do Compose ánh xạ ra host; service name `postgres` không tự phân giải từ JVM chạy ngoài Docker network.
- File Compose định nghĩa môi trường, nhưng **không tự tạo fixture, chạy assertions hoặc dọn dữ liệu nghiệp vụ**.

Không nên xem Compose là đối thủ tuyệt đối của Testcontainers: Testcontainers có khả năng điều phối Compose qua các API phù hợp; Spring Boot cũng có hỗ trợ Docker Compose cho trường hợp phát triển được cấu hình. Hai cơ chế có thể phối hợp, nhưng mỗi cách cần một chủ thể quản lý **vòng đời** rõ ràng.

### 2.3. Môi trường dịch vụ có sẵn

Đây là một database, broker, cache hoặc nhiều service đã được dựng và duy trì ngoài vòng đời của test: một môi trường integration/staging của tổ chức, cluster CI dùng chung, tài nguyên cloud dùng riêng cho test, hoặc sandbox của nhà cung cấp.

**Đặc trưng:**

- Test nhận endpoint/credential từ cấu hình runtime, không chịu trách nhiệm khởi động hoặc tắt toàn bộ service.
- Có thể gần topology/vận hành thực tế hơn local container: TLS, IAM/ACL, managed database, broker cluster, load balancer, service discovery.
- Hữu ích để kiểm tra tương thích giữa service và môi trường vận hành, hoặc hợp đồng API thật với đối tác.
- Cần chính sách **quyền truy cập**, **định danh dữ liệu**, **namespace**, **quota**, **cleanup**, **version/migration**, **rate limit** và chẩn đoán sự cố.
- Sẵn có không đồng nghĩa cô lập: nhiều test hoặc team có thể dùng chung một nguồn dữ liệu, consumer group hoặc account.

**Môi trường có sẵn không mặc nhiên là production**. Nên dùng tài nguyên riêng cho test/staging, không cho phép integration test vô tình tạo giao dịch production.

## 3. Ma trận so sánh

| Tiêu chí | Testcontainers | Docker Compose | Dịch vụ có sẵn |
| --- | --- | --- | --- |
| **Ai cấp phát?** | Thư viện trong test/extension | Compose CLI, pipeline hoặc công cụ điều phối | Nhóm hạ tầng, cloud, platform, provider |
| **Mô tả môi trường** | Java/Kotlin test configuration, image/module | `compose.yaml` và environment | Terraform/platform config, hệ thống quản lý môi trường, tài liệu hợp đồng kết nối |
| **Vòng đời thông thường** | Gắn với class/test suite hoặc lifecycle được định nghĩa | Gắn với Compose project, lệnh up/down | Tồn tại qua nhiều lượt test, có SLA/quy tắc riêng |
| **Khám phá endpoint** | API của container, `@ServiceConnection`, `@DynamicPropertySource` | Published port, `docker compose port`, DNS trong network, công cụ tích hợp | Env var, secret manager, service discovery/config |
| **Cô lập dữ liệu** | Container riêng có thể cô lập tốt; dùng chung container vẫn phải cleanup | Project/network/volume riêng; phải quản lý tên và cleanup | Thường cần tenant/schema/topic/prefix hoặc resource riêng cho job |
| **Readiness** | Wait strategy và service startup | `healthcheck`, `depends_on`, `--wait` hoặc health polling | Health endpoint và cơ chế kiểm tra trước test |
| **Mức kiểm soát lỗi** | Cao ở service/container test sở hữu | Cao nếu pipeline sở hữu Compose project | Hạn chế hơn, phụ thuộc quyền và chính sách môi trường |
| **Chi phí** | Startup từng container và tải image | Startup stack và quản lý volume/network | Chi phí duy trì tài nguyên, quota, mạng, bảo mật |
| **Phù hợp** | Integration test có phạm vi rõ, lặp lại trên PR/CI | Nhiều service cùng cần chạy, môi trường dev/test thống nhất | Kiểm tra staging, cloud, hợp đồng/sandbox, topology đặc thù |
| **Rủi ro nổi bật** | Docker runtime không sẵn, container lifecycle không khớp context cache | Port/name/volume đụng nhau, readiness chưa đủ, cleanup project sai | Dữ liệu chung, drift cấu hình, quyền/secret, outage và chi phí |

### Sơ đồ lựa chọn theo mục tiêu

```mermaid
flowchart TD
    A["Cần kiểm chứng tích hợp nào?"] --> B{"Có thể tự khởi tạo dependency<br/>trong CI không?"}
    B -->|"Có"| C{"Một vài dependency hay<br/>cả nhóm service?"}
    C -->|"Một vài dependency"| D["Testcontainers trực tiếp<br/>từ JUnit/Spring"]
    C -->|"Nhóm service có topology chung"| E["Docker Compose với<br/>vòng đời do CI quản lý"]
    B -->|"Không, hoặc cần hành vi cloud/provider"| F["Môi trường dịch vụ có sẵn<br/>/ staging / sandbox"]
    D --> G["Cấu hình endpoint và<br/>assertion sau ranh giới"]
    E --> G
    F --> H["Credential, namespace,<br/>quyền và quota riêng"]
    H --> G
    G --> I["Fixture + readiness + cleanup<br/>+ bằng chứng PASS"]
```

Sơ đồ là **quy tắc quyết định thực dụng**. Một bộ test có thể dùng PostgreSQL Testcontainers và HTTP stub cho PR, Compose cho các kịch bản multi-service, rồi staging/sandbox cho một số kiểm tra hợp đồng quan trọng.

## 4. Kịch bản A — JUnit, Spring Boot và PostgreSQL Testcontainers

**Mục tiêu:** gửi HTTP `POST /orders` qua server Spring Boot thật, kiểm tra dữ liệu được commit vào PostgreSQL thật. Không yêu cầu Kafka trong kịch bản này; nếu background worker tự hoạt động, cần cấu hình rõ cách vô hiệu hóa hoặc cấp dependency riêng.

Đây là mẫu cấu trúc, giả định ứng dụng có endpoint `POST /orders`, bảng `orders(request_id, sku, quantity)`, và request thành công trả `201 Created`. Mã dưới đây cần được điều chỉnh theo DTO, schema, security và migration của dự án. Dùng Spring Boot 3.1+, JUnit Jupiter, AssertJ, `spring-boot-testcontainers`, `org.testcontainers:postgresql` và `org.testcontainers:junit-jupiter`.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderInRealDatabase() {
        String requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "requestId", requestId,
                "sku", "BOOK-1",
                "quantity", 2);

        var response = http.postForEntity(
                "/orders", request, Map.class);
        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.CREATED);

        Integer rows = jdbc.queryForObject("""
                select count(*) from orders
                where request_id = ? and sku = ? and quantity = ?
                """, Integer.class, requestId, "BOOK-1", 2);
        assertThat(rows).isEqualTo(1);
    }
}
```

**Bằng chứng mà test tạo ra:**

1. HTTP request đi qua server Spring Boot thực, controller/service và repository (nếu API sử dụng chúng).
2. Kết nối JDBC thực đã tới PostgreSQL container, câu SQL thực thi được.
3. Đã đọc lại bản ghi phù hợp sau khi HTTP request hoàn tất, thay vì chỉ `verify(repository.save())` trên mock.

**Những thứ test chưa bảo đảm:** transaction isolation ở mọi concurrency case, Kafka publication, cấu hình TLS/IAM của production hoặc thanh toán bên ngoài. Muốn kiểm chứng các ranh giới đó cần kịch bản thích hợp.

### Vòng đời và Spring context cache

- `@Container` static với `@Testcontainers` thông thường tạo container cho lớp test, rồi dừng khi lớp hoàn tất.
- Spring TestContext **có thể cache application context** giữa các test class. Nếu một context đã lưu JDBC URL tới container bị dừng, lớp khác tái sử dụng context ấy có thể gặp lỗi khó hiểu.
- `@DirtiesContext(AFTER_CLASS)` trong ví dụ giúp loại bỏ context sau lớp, đổi lại thời gian khởi động chậm hơn. Với một bộ test lớn, có thể thiết kế container chạy suốt suite và quản lý cache/lifecycle tập trung; không tự mặc định static container nghĩa là sống qua mọi test class.
- Container có thể được tái sử dụng hoặc chia sẻ có chủ đích, nhưng **không tự cô lập dữ liệu** giữa method/class. Vẫn cần fixture và cleanup thích hợp.

### Thay `@ServiceConnection` bằng dynamic properties

Nếu không dùng cơ chế Spring Boot `@ServiceConnection`, test có thể đăng ký JDBC properties từ API container:

```java
@DynamicPropertySource
static void databaseProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Đoạn trên cần import `@DynamicPropertySource` và `DynamicPropertyRegistry`; đây là **phương án thay thế** `@ServiceConnection`, không nhất thiết sử dụng cùng lúc cho một datasource.

## 5. Kịch bản B — Docker Compose quản lý một nhóm service

Giả sử muốn kiểm thử ứng dụng khi cùng lúc cần PostgreSQL và Redis thật. Một file `compose.yaml` dành cho **môi trường test riêng** có thể khai báo:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: test_user
      POSTGRES_DB: orders_test
      POSTGRES_PASSWORD: ${IT_DB_PASSWORD:?IT_DB_PASSWORD_REQUIRED}
    ports:
      - target: 5432
        host_ip: "127.0.0.1"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test_user -d orders_test"]
      interval: 2s
      timeout: 2s
      retries: 20

  redis:
    image: redis:7-alpine
    ports:
      - target: 6379
        host_ip: "127.0.0.1"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
```

Vì `published` không được ấn định, Compose/Docker có thể cấp port host động; test hoặc pipeline phải **truy xuất port thực** rồi cấu hình ứng dụng. Ở PowerShell trên máy phát triển:

```powershell
# Giá trị mẫu dành cho môi trường test cục bộ.
$env:IT_PROJECT = "orders-it-1842-w03"
$env:IT_DB_PASSWORD = "local-test-only"

docker compose --project-name $env:IT_PROJECT up -d --wait
docker compose --project-name $env:IT_PROJECT port postgres 5432
docker compose --project-name $env:IT_PROJECT port redis 6379

# Sau khi hoàn tất test, chỉ dọn project do job này sở hữu:
docker compose --project-name $env:IT_PROJECT down -v --remove-orphans
```

**Không chạy `down -v` trên một Compose project dùng chung**: thao tác đó xóa volume mà project sở hữu. Với CI, hãy cấp project name duy nhất theo job/worker, có cleanup trong bước `finally` của pipeline và kiểm tra quyền sở hữu tài nguyên. Password ví dụ là fixture **giả**; credential thật phải đến từ nguồn secret được quản lý.

### Kết nối từ đâu?

Đây là chỗ dễ gây hiểu lầm:

| Test/application đang chạy ở đâu? | Địa chỉ PostgreSQL thường dùng | Giải thích |
| --- | --- | --- |
| **JVM trên host/CI runner**, Compose publish port động | `127.0.0.1:<published-port>`, khi Docker engine cùng host và binding phù hợp | Phải lấy published port từ `docker compose port` hoặc cấu hình do runner tạo |
| **Một container khác trong cùng Compose network** | `postgres:5432` | Docker DNS phân giải service name trong network |
| **Một job container ở ngoài Compose network** | Tùy topology, published address hoặc attach network | `localhost` của container job là chính container đó |
| **Docker daemon từ xa hoặc Docker Desktop với cơ chế bridge riêng** | Phụ thuộc host/routing mà Docker cung cấp | Không tự giả định endpoint có thể truy cập từ mọi nơi |

Nếu CI có một helper script chạy `docker compose port`, helper đó có thể xuất `IT_DB_URL` và `IT_REDIS_HOST/PORT` cho test. Các giá trị phải được cấp **trước khi Spring context khởi tạo**. Không để test tự suy luận từ hostname `postgres` khi nó đang chạy ngoài Compose network.

### Docker Compose không thay assertions

Healthcheck cho biết service đã sẵn sàng ở mức kết nối/kiểm tra được khai báo; nó **không** khẳng định ứng dụng đã kết nối, migration đúng, Kafka event đã được consumer nhận hoặc đơn hàng đã lưu. Bộ test vẫn cần tạo fixture, gọi API/service thật và kiểm tra trạng thái nghiệp vụ.

Docker Compose phù hợp khi muốn điều phối cả **topology**. Dù vậy, nếu mỗi JUnit class chỉ cần một PostgreSQL container, Compose full stack có thể tăng chi phí và làm khó việc xác định service gây lỗi.

### Quan hệ với Testcontainers và Spring Boot Docker Compose support

Testcontainers có những cách tích hợp với Compose trong một số module/phiên bản: test vẫn có thể yêu cầu một Compose stack chạy rồi lấy endpoint thông qua API của framework. Đây là **tổ hợp hai cơ chế**, không phải loại thứ tư.

Spring Boot có hỗ trợ Docker Compose dành cho các tình huống được cấu hình, nhưng việc phụ thuộc vào chức năng này phải theo **phiên bản Spring Boot và cách ứng dụng khởi động**. Đừng mặc định chỉ cần đặt file Compose trong repository thì mọi JUnit integration test đều được tự động khởi tạo/dọn môi trường; cần xác định explicit ownership của bước up/down, property và readiness.

## 6. Kịch bản C — Kết nối môi trường dịch vụ đã được cấp sẵn

Giả sử tổ chức vận hành một PostgreSQL integration cluster, một Kafka cluster dùng cho team và payment sandbox của đối tác. Test không được quyền khởi tạo/dừng các dịch vụ này, mà nhận cấu hình qua CI secret/config:

```text
IT_DB_JDBC_URL       = <JDBC URL môi trường test>
IT_DB_USERNAME       = <test principal>
IT_DB_PASSWORD       = <secret từ CI>
IT_KAFKA_BOOTSTRAP   = <broker endpoints>
IT_KAFKA_TOPIC       = <topic được cấp cho job>
IT_KAFKA_GROUP       = <consumer group theo job>
IT_PAYMENT_BASE_URL  = <sandbox URL>
IT_PAYMENT_API_TOKEN = <sandbox secret>
IT_NAMESPACE         = <job/run/worker prefix>
```

Trong Spring Boot, có thể dùng một profile riêng, ví dụ `application-external-it.yml` (chỉ minh họa cấu hình):

```yaml
spring:
  config:
    activate:
      on-profile: external-it
  datasource:
    url: ${IT_DB_JDBC_URL}
    username: ${IT_DB_USERNAME}
    password: ${IT_DB_PASSWORD}
  kafka:
    bootstrap-servers: ${IT_KAFKA_BOOTSTRAP}
    consumer:
      group-id: ${IT_KAFKA_GROUP}

app:
  events:
    order-topic: ${IT_KAFKA_TOPIC}
  payment:
    base-url: ${IT_PAYMENT_BASE_URL}
    api-token: ${IT_PAYMENT_API_TOKEN}
  integration:
    namespace: ${IT_NAMESPACE}
```

Các tên `app.*` là **hợp đồng cấu hình mẫu** của ứng dụng; cần bean `@ConfigurationProperties`/property binding thực tế. Thiếu biến bắt buộc nên làm test **fail-fast** với thông báo không lộ secret. Không cấp giá trị production mặc định cho endpoint hoặc token sandbox.

Một lớp test JUnit có thể chỉ khai báo:

```java
@ActiveProfiles("external-it")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderAgainstProvisionedServicesIT {
    // Dependency được cấp từ cấu hình môi trường.
    // Test chuẩn bị fixture chỉ trong namespace được cấp,
    // gọi HTTP thật và kiểm chứng database/broker tương ứng.
}
```

**Không nên để một test chỉ chứng minh kết nối thành công mà tuyên bố đã xác minh nghiệp vụ.** Cần đối chiếu HTTP response, dữ liệu đã commit, message tới broker và hiệu ứng downstream theo mục tiêu thực.

### Những điều kiện cần có khi dùng môi trường có sẵn

1. **Môi trường dành riêng cho test:** endpoint, identity và tài khoản tách khỏi production. Nếu cần test external provider, dùng sandbox/test account.
2. **Quyền tối thiểu:** mỗi job có thể được cấp riêng database/schema, topic, namespace hoặc tenant. Tránh dùng một superuser cho mọi test.
3. **Tính sẵn sàng và phiên bản:** có healthcheck, xác nhận schema/migration được áp dụng và biết ai sở hữu việc nâng cấp dịch vụ.
4. **Định danh dữ liệu:** test run ID, correlation ID, idempotency key, consumer group và resource prefix riêng.
5. **Cleanup có phạm vi:** chỉ xóa dữ liệu test sở hữu; không `TRUNCATE` hoặc `DROP` database dùng chung nếu không được cấp riêng.
6. **Chính sách lỗi:** phân biệt lỗi nghiệp vụ với network outage, credential hết hạn, quota và drift schema của môi trường.
7. **Chi phí và concurrency:** giới hạn request, broker retention, sandbox rate limit và số job đồng thời phù hợp.

## 7. Phân biệt độ thật, độ cô lập và độ giống production

Ba khái niệm này dễ bị gộp thành một nhưng là **ba trục khác nhau**:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Độ thật của implementation** | Test có đi qua đúng engine/protocol cần kiểm tra không? | PostgreSQL Testcontainers chạy engine PostgreSQL thật; HTTP stub không chạy payment provider thật |
| **Độ cô lập** | Test có thể chạy lại và song song mà không làm nhiễu bài khác không? | Database container riêng, topic riêng theo run, schema/tenant riêng |
| **Độ tương đồng với production** | Version, quyền, TLS, topology, failover và config có giống môi trường vận hành không? | Staging cluster có ACL/TLS/replication gần production hơn local container |

Một PostgreSQL container riêng **rất cô lập** và dùng SQL thật, nhưng chưa kiểm chứng replication/failover trên managed cluster. Ngược lại, một staging database gần production có thể bộc lộ lỗi IAM/TLS, nhưng nếu nhiều test dùng chung schema thì dễ gây kết quả dao động. Không có một trục nào tự thay thế hai trục còn lại.

### Hai ví dụ phản chứng

- Test dùng Docker Compose, PostgreSQL thật, nhưng mock `OrderRepository`: dù PostgreSQL đã chạy, kịch bản **không đi qua database**, nên không chứng minh SQL/migration/transaction.
- Test dùng Testcontainers và chạy API → DB thật, nhưng chỉ assert HTTP 201: test có thể bỏ sót hàng dữ liệu sai hoặc duplicate. Cần assert trạng thái nghiệp vụ từ database sau commit.

Chọn môi trường để tạo **đủ bằng chứng** với chi phí phù hợp; đừng chỉ chọn theo tên công cụ.

## 8. Quy trình chọn giải pháp cho một kịch bản

### Bước 1: Chốt câu hỏi kiểm thử

Ví dụ: “Khi `POST /orders` thành công, một row order và một outbox record được commit cùng transaction; nếu gọi lại với cùng idempotency key thì không tạo thêm row.” Điều này cần PostgreSQL thật hoặc tương đương đủ tin cậy với dialect/constraint đang dùng.

### Bước 2: Vẽ các ranh giới đi qua

```text
JUnit HTTP client -> Spring API -> OrderService -> PostgreSQL
                                      |
                                      -> Outbox writer (cùng DB)
Outbox relay -> Kafka -> Consumer -> Read model (kịch bản khác)
```

Nếu chỉ kiểm chứng HTTP → DB, không bắt buộc khởi tạo Kafka và consumer. Nếu mục tiêu là thông điệp thực sự được nhận, phải đưa broker/consumer vào kịch bản tương ứng.

### Bước 3: Phân loại dependency theo nhu cầu

- **Engine/protocol cụ thể quyết định lỗi:** ưu tiên dependency thật trong Testcontainers/Compose.
- **Nhiều service phải phối hợp như một topology:** Compose với project cô lập hoặc nhiều Testcontainers kết nối qua network do test điều khiển.
- **Hành vi managed service/provider hoặc ACL/TLS:** môi trường có sẵn/staging/sandbox.
- **Cần ép lỗi hiếm từ dịch vụ ngoài:** HTTP stub/fake tại đúng ranh giới giao thức, dù database/broker bên trong vẫn là thật.

### Bước 4: Lập kế hoạch cấu hình và ownership

Cho từng dependency, trả lời:

```text
Dependency:
  Ai khởi tạo và ai dừng?
  Endpoint/port đến từ đâu?
  Credential do ai cấp, có cần secret thật không?
  Namespace/fixture nào thuộc lượt test?
  Readiness được xác định thế nào?
  Ai chạy migration/provisioning?
  Cleanup tài nguyên nào, làm vào lúc nào?
  Khi lỗi, log/metric nào chứng minh ranh giới hỏng?
```

### Bước 5: Quy định pipeline nào chạy

| Pipeline | Kịch bản thường phù hợp | Lý do |
| --- | --- | --- |
| **PR / mỗi commit** | Testcontainers cho DB/broker thật; HTTP stub cho provider ngoài | Kiểm tra lỗi tích hợp cốt lõi nhanh, có thể tái lập |
| **Integration suite theo nhóm** | Compose stack nhiều service, hoặc Testcontainers network riêng | Cần nhiều ứng dụng cùng chạy và kiểm thử luồng |
| **Staging/sandbox theo lịch hoặc trước release** | Provider contract, cloud IAM, TLS, managed broker/database | Kiểm tra điều local containers không đại diện |
| **Production smoke có kiểm soát** | Chỉ các check an toàn, đã được thiết kế/cho phép | Xác thực cấu hình vận hành, không dùng làm nơi chạy test tạo dữ liệu tùy tiện |

Đây là cấu trúc tham khảo; mức ưu tiên phải dựa trên rủi ro thực tế. Một bộ test quan trọng có thể dùng Compose trên PR nếu startup ổn định, hoặc một Testcontainers module có thể dựng nhiều container và thay Compose.

## 9. Độ ổn định trong CI: điều khác nhau không nằm ở mỗi công cụ

### 9.1. Readiness không đồng nghĩa chỉ có port mở

PostgreSQL có thể mở socket nhưng migration chưa hoàn tất. Kafka có thể chấp nhận kết nối nhưng topic chưa tồn tại hoặc consumer chưa subscribe. Healthcheck, wait strategy và probe cần gắn với điều kiện mà test cần. Với bất đồng bộ, dùng polling có deadline trên **bằng chứng đầu ra**, không dùng `Thread.sleep` cố định.

### 9.2. Transaction và rollback

Một request HTTP vào `@SpringBootTest(RANDOM_PORT)` xử lý trong server thread/transaction riêng với method JUnit. `@Transactional` trên method test **không tự rollback** ghi chép đã commit trong server. Điều đó đúng dù PostgreSQL chạy bằng Testcontainers, Compose hay pre-provisioned instance. Cần dọn dữ liệu hoặc cấp schema/database riêng.

### 9.3. Cô lập theo từng cấp

| Cấp | Testcontainers | Docker Compose | Dịch vụ có sẵn |
| --- | --- | --- | --- |
| **Process/container** | Container theo test class/suite | Project theo job/suite | Thường dùng chung server/cluster |
| **Database/schema** | Có thể dành DB riêng; shared container vẫn cần tách | DB/schema theo project, migration phù hợp | Schema/tenant/DB theo job nếu được cấp |
| **Kafka topic/group** | Topic/group riêng nếu chạy chung broker | Topic/group riêng trong stack hoặc theo job | Hết sức quan trọng khi cluster được chia sẻ |
| **Business fixture** | ID duy nhất + cleanup | ID duy nhất + cleanup | ID/namespace riêng, chỉ xóa dữ liệu sở hữu |

Container riêng không bảo đảm các test method bên trong nó không tranh chấp dữ liệu. Tương tự, đặt Compose project name khác nhau tách network/volume do project quản lý nhưng không tách một **dịch vụ cloud ngoài** mà cả hai project cùng kết nối.

### 9.4. Chi phí, cache và khởi động lại

Testcontainers có chi phí tải image và khởi động container; Compose có chi phí khởi động cả stack; pre-provisioned environment có chi phí duy trì, quota, network và secret. Chỉ tối ưu startup sau khi đã bảo đảm isolation. Tái sử dụng container/context sai vòng đời có thể tạo test flaky; ngược lại khởi tạo full stack cho mọi method có thể khiến CI quá chậm.

### 9.5. Dấu hiệu thất bại cần chẩn đoán

| Dấu hiệu | Phân tích ban đầu |
| --- | --- |
| `Cannot connect to Docker daemon` | Testcontainers/Compose không có container runtime hoặc thiếu quyền |
| `Address already in use` | Port Compose cố định hoặc service khác chiếm port; chuyển sang dynamic mapping |
| JDBC URL trỏ vào container đã dừng | Spring context cache sống lâu hơn Testcontainers lifecycle |
| Kafka consumer không nhận record | Topic/group/offset sai, chưa tạo topic, chưa đợi consumer sẵn sàng, hoặc broker lỗi |
| Pass khi chạy riêng, fail khi song song | Fixture trùng, dùng chung topic/schema, cleanup phạm vi quá rộng |
| Staging chỉ fail vào giờ cao điểm | Có thể do quota, tải môi trường, network hoặc race; phải phân loại bằng log và metrics |
| Provider sandbox trả 401/429 | Credential/scope sai hoặc vượt rate limit, không mặc nhiên là lỗi nghiệp vụ |
| Compose healthcheck xanh nhưng API test fail | Service ready không đồng nghĩa endpoint nghiệp vụ/DB migration/consumer đã sẵn |

Không bỏ qua test khi phát hiện lỗi hạ tầng. Hãy giữ báo cáo nguyên nhân, tách pipeline nếu cần và sửa cấu hình/lifecycle gây bất ổn.

## 10. Bài tập tình huống: chọn môi trường cho ba yêu cầu

**Bối cảnh:** Một nền tảng học tập có `Enrollment API`, PostgreSQL, Kafka, Redis và payment provider. Team có CI runner hỗ trợ Docker, một Compose stack dùng khi phát triển, và một sandbox thanh toán do provider cấp.

### Yêu cầu A — xác minh transaction đăng ký khóa học

Khi user enroll, API phải ghi `enrollments` và `outbox_events` trong một transaction; nếu database ràng buộc unique bị vi phạm, không có bản ghi outbox mồ côi.

**Phương án gợi ý:** PostgreSQL **Testcontainers** theo class/suite, Spring Boot full context hoặc slice thích hợp, migration thật, fixture riêng. Assert HTTP response và các bảng đã commit. Kafka ngoài phạm vi nếu chỉ cần xác minh outbox row. Docker Compose cũng hợp lệ nếu bộ test đã có lifecycle/fixture cô lập và startup ổn định.

### Yêu cầu B — xác minh luồng Kafka → Redis giữa hai service

Enrollment service phát event `EnrollmentCreated`; consumer cập nhật read model Redis. Test cần kiểm chứng record tới broker, được consumer thực xử lý và key Redis tương ứng cuối cùng tồn tại đúng.

**Phương án gợi ý:** Compose stack có application + Kafka + Redis hoặc nhóm Testcontainers cùng network, tùy cách team đã quản lý service. Dùng topic/group hoặc correlation ID riêng, xác nhận consumer sẵn sàng rồi phát event, polling Redis với deadline. Việc dùng Compose hay Testcontainers không thay yêu cầu assert trên Redis sau consumption.

### Yêu cầu C — xác minh provider nhận payment request

Payment client gửi API key, idempotency key và payload. Đội muốn biết provider có chấp nhận request và trạng thái thử nghiệm đúng với hợp đồng hiện hành không.

**Phương án gợi ý:** sandbox **có sẵn** do provider quản lý với secret test từ CI, tài khoản/định danh test và quota rõ ràng. Trong PR, HTTP stub vẫn kiểm tra serializer, header, timeout và nhánh lỗi có thể tái tạo. Kết quả từ stub không thay thế bằng chứng phía provider.

### Ma trận đáp án

| Yêu cầu | Dependency thật bắt buộc | Lựa chọn quản lý | Bằng chứng PASS | Giới hạn |
| --- | --- | --- | --- | --- |
| **A. Transaction** | PostgreSQL | Testcontainers hoặc Compose cô lập | DB không có trạng thái mồ côi; migration/constraint đúng | Chưa chứng minh Kafka publication |
| **B. Messaging** | Kafka, Redis, consumer | Compose hoặc Testcontainers network | Event đi qua broker và read model Redis hội tụ | Chưa chứng minh cloud IAM/cluster topology nếu local |
| **C. Provider contract** | Sandbox provider | Môi trường được cấp sẵn | Provider chấp nhận request hợp lệ theo hợp đồng test | Sandbox không thể bảo đảm mọi hành vi production |

## 11. Checklist thiết kế môi trường trước khi viết integration test

- [ ] Tôi biết mục tiêu kiểm chứng là SQL/transaction, protocol, liên service, provider contract hay vận hành cloud.
- [ ] Tôi chọn Testcontainers, Compose hoặc dịch vụ có sẵn dựa trên **bằng chứng cần thu thập**, không chỉ sở thích công cụ.
- [ ] Tôi xác định người/công cụ quản lý **start, readiness, stop và cleanup** cho mỗi dependency.
- [ ] Test không hardcode host/port động; Spring nhận kết nối từ `@ServiceConnection`, `@DynamicPropertySource` hoặc cấu hình môi trường.
- [ ] Với Compose, tôi hiểu phân biệt DNS service name trong Docker network và published port dành cho process trên host.
- [ ] Với môi trường có sẵn, credential và quyền được cấp cho test, không sử dụng giá trị production hoặc commit secret.
- [ ] Migration/schema, topic/group, cache và mọi tài nguyên liên quan được chuẩn bị trước khi assert.
- [ ] Tôi xác định cấp cô lập dữ liệu: container, project, schema, namespace, topic, group, key và fixture.
- [ ] Cleanup chỉ tác động tài nguyên bài test sở hữu; không xóa môi trường chia sẻ.
- [ ] Các assertion quan sát kết quả sau **commit**, **publication** hoặc **consumption** đúng với mục tiêu.
- [ ] Kịch bản bất đồng bộ dùng polling có deadline, không dùng sleep cố định.
- [ ] Spring context caching và dependency lifecycle không mâu thuẫn nhau.
- [ ] CI chạy lại và chạy song song được, có log đủ để phân biệt lỗi ứng dụng với lỗi môi trường.
- [ ] Tôi ghi rõ phần nào chưa được kiểm chứng (TLS, IAM, failover, cluster topology, production provider).

## Ghi nhớ

**Testcontainers** gắn việc cấp dependency thật với mã JUnit/Spring, thuận tiện cho các integration test có phạm vi xác định và chạy lặp lại. **Docker Compose** mô tả và điều phối một nhóm service, phù hợp khi cần topology nhiều thành phần và vòng đời project được quản lý rõ. **Môi trường dịch vụ có sẵn** giúp kiểm tra những đặc điểm vận hành/hợp đồng ngoài khả năng mô phỏng cục bộ, nhưng đòi hỏi quản lý credential, namespace, quota và dữ liệu dùng chung. Cả ba chỉ đem lại giá trị khi test đi qua ranh giới thực cần kiểm chứng, có fixture/transaction phù hợp và assert kết quả nghiệp vụ một cách cô lập, ổn định trong CI.
