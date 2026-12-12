# Điều kiện Docker và kiểm tra môi trường trước khi chạy

> **Chương:** Testcontainers  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Bài sử dụng JUnit, Spring TestContext và Testcontainers làm ví dụ, chú trọng fixture, transaction, cô lập dữ liệu và sự ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu các điều kiện cần để Testcontainers Java khởi tạo PostgreSQL, Kafka hoặc dịch vụ phụ thuộc khác qua Docker Engine.
2. Kiểm tra **Docker client → Docker daemon → khả năng chạy container → kết nối từ JVM → readiness của dịch vụ** theo đúng thứ tự.
3. Thực hiện bước kiểm tra cơ bản trên Windows (Docker Desktop/WSL 2), Linux, macOS và runner CI; phân biệt môi trường local với môi trường bên trong container.
4. Viết một JUnit 5 smoke test dùng `PostgreSQLContainer` và kiểm tra truy vấn thật, thay vì chỉ thấy container đã được tạo.
5. Chẩn đoán lỗi daemon, quyền socket, kéo image, port mapping, bộ nhớ, mạng và resource cleanup mà không tùy tiện bỏ qua bài test bắt buộc.
6. Tách lỗi **hạ tầng test** khỏi lỗi **hành vi nghiệp vụ** để pipeline CI đưa ra tín hiệu chính xác.

## 2. Testcontainers cần Docker để làm gì?

Testcontainers là thư viện cho phép test Java khởi tạo dependency thật trong các container ngắn hạn, chẳng hạn:

- PostgreSQL cho kiểm tra SQL, migration, transaction, unique constraint và lock.
- Kafka/RabbitMQ cho kiểm tra publish/consume, serialization và retry.
- Redis, MongoDB hoặc một HTTP service mẫu khi mục tiêu cần hành vi thực của dependency.

JUnit hoặc Spring TestContext **không tự chứa** database/broker. Testcontainers cần giao tiếp với một runtime container hỗ trợ Docker API để kéo image, tạo container, đợi readiness, lấy thông tin kết nối và dọn tài nguyên. Docker Engine/Docker Desktop là môi trường phổ biến nhất; một số runtime tương thích Docker API có thể hoạt động nhưng cần kiểm chứng theo nền tảng và phiên bản Testcontainers đang dùng.

```mermaid
flowchart LR
    J[JUnit / Spring TestContext] --> TC[Testcontainers Java]
    TC --> API[Docker API]
    API --> D[Docker daemon / engine]
    D --> PG[(PostgreSQL container)]
    D --> K[(Kafka container)]
    J -->|JDBC URL + mapped port| PG
    J -->|bootstrap servers| K
```

**Điểm phân biệt quan trọng:** máy có cài lệnh `docker` chưa chắc daemon đang chạy; daemon đang chạy chưa chắc có quyền tạo container; container khởi động chưa chắc dịch vụ bên trong đã **ready**; dịch vụ ready chưa chắc ứng dụng test kết nối đúng địa chỉ và cổng.

## 3. Điều kiện tiên quyết theo từng lớp

| Lớp | Điều kiện | Cách kiểm chứng | Lỗi nếu thiếu |
|---|---|---|---|
| Java và dependency | JDK, JUnit Jupiter, module Testcontainers phù hợp và JDBC driver nếu dùng PostgreSQL | Dự án biên dịch và nhận diện test | `ClassNotFoundException`, test không được discover |
| Docker client | Lệnh `docker` có sẵn nơi người dùng chạy lệnh | `docker --version` | `docker` không được nhận diện |
| Docker daemon | Engine đang chạy và client trỏ đúng context/endpoint | `docker version`, `docker info` | Cannot connect to Docker daemon |
| Quyền truy cập | User/process chạy test được gọi Docker API | `docker ps` hoặc `docker run` với đúng user | Permission denied trên socket/pipe |
| Chế độ container | Có thể chạy Linux containers phù hợp với image | Chạy thử một image Linux | Lỗi OS/platform không tương thích |
| Image và registry | Image test được phép kéo hoặc đã lưu sẵn, registry/DNS/auth hoạt động | `docker pull` image cần dùng (khi cần) | Pull timeout, unauthorized, rate limit |
| Tài nguyên | Đủ RAM, CPU, disk và số port phù hợp | `docker info`, tài nguyên Docker Desktop/runner | OOM, startup timeout, no space left |
| Mạng và port | JVM test truy cập được host/port được Docker ánh xạ | JDBC query hoặc client kết nối trực tiếp | Container running nhưng connection refused |
| Dọn tài nguyên | Testcontainers có thể dừng/xóa tài nguyên đã tạo | Quan sát test và cleanup trong môi trường test | Container/network dư, suite sau bị ảnh hưởng |

Không phải mọi test cần broker hay nhiều database. Preflight nên phản ánh **dependency thật** mà nhóm test cần. Một suite chỉ kiểm tra repository PostgreSQL không nên phụ thuộc Kafka vì một cấu hình dùng chung khởi động thừa.

### 3.1. Khả năng chạy Linux containers

Image `postgres:16-alpine`, nhiều image Kafka và hầu hết ví dụ Testcontainers Java thông thường là image Linux. Trên Windows dùng Docker Desktop, hãy chọn chế độ **Linux containers**; với WSL 2, cần Docker Desktop cấu hình WSL integration hoặc một Docker Engine Linux phù hợp. Máy Windows có Docker CLI nhưng đang ở chế độ Windows containers có thể không chạy được PostgreSQL Linux image.

Trên macOS, Docker Desktop hoặc runtime tương thích chạy Linux container trong một VM; vì vậy port và endpoint mà JVM thấy cần được kiểm chứng qua Testcontainers thay vì giả định container chia sẻ `localhost` trực tiếp.

Trên Linux, daemon thường chạy cùng máy; việc truy cập Unix socket (thường là `/var/run/docker.sock`) phải được cấp cho user chạy test. Tránh sửa quyền socket thành `777`: điều đó mở quyền kiểm soát Docker cho nhiều process và tạo rủi ro không cần thiết.

### 3.2. Docker CLI khác với Docker API mà JVM dùng

`docker context show` nói context đang chọn cho CLI, trong khi process Java có thể chịu ảnh hưởng các biến môi trường như `DOCKER_HOST` hoặc cấu hình Testcontainers. Nếu CLI chạy được nhưng JUnit báo không tìm thấy Docker environment, hãy kiểm tra **môi trường của process chạy test** (IDE, terminal, container build, CI runner) chứ không chỉ terminal cá nhân.

Các biến cấu hình liên quan nên dùng theo nhu cầu thực, không sao chép đại trà:

| Cấu hình | Ý nghĩa | Khi nào cân nhắc |
|---|---|---|
| `DOCKER_HOST` | Địa chỉ Docker API endpoint | Test chạy với remote daemon hoặc socket không mặc định |
| `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH` | Xác thực endpoint Docker dùng TLS | Daemon từ xa yêu cầu TLS |
| `TESTCONTAINERS_HOST_OVERRIDE` | Host mà JVM dùng để truy cập mapped port trong một số bố trí remote/container | Có bằng chứng địa chỉ host tự nhận diện không truy cập được |
| `TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE` | Đường dẫn socket cho một số container hỗ trợ nội bộ, ví dụ resource reaper | Bố trí Docker socket đặc thù đã được xác minh |

Không hard-code `DOCKER_HOST=tcp://localhost:2375` như cách chữa lỗi chung. Endpoint TCP không mã hóa/xác thực có thể nguy hiểm; Docker Desktop hoặc daemon local thường đã có cơ chế phát hiện phù hợp. Khi buộc phải dùng biến override, tài liệu hóa nơi đặt, giá trị, quyền truy cập và lý do.

## 4. Preflight cục bộ: kiểm tra theo thứ tự

### 4.1. Bước 1 — CLI và context

Trên PowerShell của Windows:

```powershell
docker --version
docker context show
docker version
```

`docker --version` chỉ xác nhận CLI có sẵn. `docker version` thường hiển thị phần **Client** và **Server**; nếu chỉ có Client rồi báo không kết nối được Server, vấn đề thuộc daemon/context/quyền truy cập, chưa đến Testcontainers.

Trên Linux/macOS có thể chạy cùng các lệnh trên trong shell. Trên Windows, chạy lại trong **đúng môi trường** dùng để thực thi JUnit: PowerShell, IDE terminal hoặc WSL. Một CLI chạy từ Windows host không tự chứng minh JVM trong WSL hoặc trong container có thể dùng cùng Docker endpoint.

### 4.2. Bước 2 — daemon và khả năng tạo container

```powershell
docker info
docker ps
docker run --rm hello-world
```

Kết quả mong đợi: `docker info` trả về thông tin Server, `docker ps` không báo lỗi quyền/daemon và `hello-world` có thể được chạy rồi tự dừng. Lần đầu có thể cần pull image; nếu registry chặn, lỗi này thuộc khả năng tải image.

Khi muốn xác minh riêng chế độ **Linux containers**, chạy một image Linux nhỏ:

```powershell
docker run --rm alpine:3.20 uname -s
```

Kỳ vọng hiển thị `Linux`. Image tag ở đây chỉ dùng cho ví dụ preflight, cần thay bằng image/phiên bản mà tổ chức cho phép. Việc chạy `hello-world` hoặc `alpine` là smoke check Docker; nó **chưa chứng minh** PostgreSQL, Kafka hay network thực tế của ứng dụng đã sẵn sàng.

### 4.3. Bước 3 — quyền và tài nguyên của daemon

Kiểm tra tài nguyên engine theo môi trường, chẳng hạn:

```powershell
docker info --format '{{.OSType}}'
docker info --format '{{.ServerVersion}}'
docker system df
```

Với Docker Desktop, kiểm tra giới hạn RAM/disk của VM. PostgreSQL có thể chạy ổn khi đơn lẻ nhưng suite nhiều broker/database chạy song song có thể cạn RAM hoặc disk. Trên CI, runner có thể bị giới hạn CPU/memory hoặc không có quyền gọi Docker API dù `docker` nằm trong `PATH`.

Đừng xóa image, volume hoặc container toàn máy chỉ để “làm sạch” trước test. Đây là tài nguyên có thể đang thuộc project khác. Dùng vòng đời/cleanup Testcontainers và khả năng cô lập theo pipeline; điều tra tài nguyên đã được cấp trước khi tăng parallelism.

### 4.4. Bước 4 — image cần dùng và registry

Nếu test dùng PostgreSQL:

```powershell
docker pull postgres:16-alpine
```

Lệnh pull thủ công **không bắt buộc** nếu Testcontainers tự pull được. Nó hữu ích để phân biệt lỗi network/registry/auth khỏi lỗi test code. Với môi trường doanh nghiệp, registry có thể giới hạn image hoặc yêu cầu mirror; cần cho phép image PostgreSQL, Kafka và các image hỗ trợ mà phiên bản Testcontainers sử dụng.

Để test tái lập tốt hơn, pin tag phiên bản cụ thể hoặc digest theo chính sách dự án; tránh phụ thuộc `latest`. Một tag không bảo đảm byte-for-byte cố định qua thời gian như digest. Đồng thời xác nhận image có kiến trúc phù hợp với runner (ví dụ x86_64 hay ARM64).

### 4.5. Bước 5 — kiểm tra khả năng kết nối từ chính JVM

Đây là bước có giá trị nhất: chạy một JUnit smoke test để Testcontainers tự phát hiện daemon, tạo PostgreSQL, đợi startup và thực thi **SQL thật**. Nếu test này PASS, ta có bằng chứng mạnh hơn nhiều so với việc `docker ps` hoặc `docker run hello-world` thành công.

## 5. JUnit 5 smoke test: PostgreSQL thật

### 5.1. Điều kiện Java

Ví dụ giả định dự án có:

- JUnit Jupiter và engine để discover/chạy test.
- Testcontainers cho JUnit Jupiter và module PostgreSQL có phiên bản tương thích nhau.
- PostgreSQL JDBC driver trên test runtime classpath.
- JDK tương thích với phiên bản thư viện trong dự án.
- Docker Engine và image `postgres:16-alpine` có thể sử dụng.

Không cần Spring context cho smoke test này. Nhờ đó, nếu bài test không khởi động container được thì có thể khoanh vùng về Java dependency/Docker trước khi xem cấu hình Spring hoặc business logic.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgreSqlContainerReadinessIT {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void postgresAcceptsJdbcQueryFromTestJvm() throws Exception {
        assertTrue(postgres.isRunning());

        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             PreparedStatement statement =
                    connection.prepareStatement("select 1");
             ResultSet result = statement.executeQuery()) {
            assertTrue(result.next());
            assertEquals(1, result.getInt(1));
        }
    }
}
```

**Test này kiểm tra được:**

1. Testcontainers tìm được Docker runtime và có quyền thao tác.
2. Image PostgreSQL được tải/sử dụng, container có thể khởi động.
3. Startup wait strategy đã kết thúc và JDBC URL/host/mapped port do Testcontainers cung cấp hoạt động.
4. JVM của test thực thi được câu `select 1` qua kết nối JDBC thật.

**Test này chưa kiểm tra:** migration của ứng dụng, mapping JPA, API, transaction nghiệp vụ, Kafka hoặc kết quả một luồng đặt hàng. Những kiểm chứng đó thuộc integration test tiếp theo.

Không viết cổng mặc định `5432` vào JDBC URL của test. Testcontainers có thể ánh xạ cổng container sang một **host port được cấp động**. Luôn lấy `getJdbcUrl()`, hoặc `getHost()` cộng `getMappedPort(5432)` khi cần giao thức không có accessor chuyên biệt.

### 5.2. Cách hiểu các thất bại của smoke test

| Smoke test thất bại ở đâu | Nghi ngờ trước tiên | Hành động tiếp theo |
|---|---|---|
Không phát hiện Docker environment | Docker daemon, socket, quyền, biến `DOCKER_HOST` | Chạy `docker version` và `docker info` cùng user/process |
Không thể pull image | Registry, DNS, proxy, chứng thực, kiến trúc image | Thử `docker pull`, kiểm tra image allowlist |
Container khởi động rồi thoát | Config/image, bộ nhớ, process startup | Đọc container logs trong output của Testcontainers |
Container vẫn chạy nhưng startup timeout | Readiness/healthcheck, CPU/RAM hoặc phụ thuộc bên trong | Kiểm tra log, tài nguyên, wait strategy |
JDBC connection refused/timeout | Docker host mapping, network, daemon remote | Dùng JDBC URL do Testcontainers cấp, kiểm tra đường đi từ JVM |
JDBC `select 1` lỗi | Driver, credential, database readiness | Kiểm tra dependency và log PostgreSQL |

Không sửa một lỗi `connection refused` bằng `Thread.sleep(10000)` rồi hy vọng. Readiness phải dựa trên tín hiệu dịch vụ thật (ví dụ JDBC có thể kết nối), và startup timeout nên có giới hạn hợp lý với tải CI.

## 6. Từ smoke test đến Spring TestContext

Khi Docker smoke test đã ổn, mới thêm cấu hình ứng dụng. Ví dụ Spring Boot 3.1+ hỗ trợ `@ServiceConnection` có thể đưa PostgreSQL vào context test như sau:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationContainerConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(IntegrationContainerConfig.class)
class DataSourceIntegrationIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void springDataSourceUsesRunningPostgres() {
        Integer value = jdbc.queryForObject("select 1", Integer.class);
        assertThat(value).isEqualTo(1);
    }
}
```

Đây là **các lớp minh họa phải đặt trong project Spring Boot phù hợp**; cần dependency `spring-boot-testcontainers` và Spring JDBC, cũng như cấu hình context thực tế. Phần `@ServiceConnection` cho phép Spring Boot tạo connection details từ container, hạn chế phải tự chép URL, port, username và password.

Chọn cách quản lý lifecycle phù hợp:

- `@Container` với JUnit extension quản lý container theo vòng đời class/method tùy field; thuận tiện cho smoke test và test độc lập.
- `@Bean @ServiceConnection` trong `@TestConfiguration` để Spring quản lý container theo application context; hữu ích khi Spring TestContext cache và tái sử dụng DataSource.
- Nếu tự quản lý container tĩnh dài hạn, phải đảm bảo daemon, host port và vòng đời container còn hợp lệ khi context được tái sử dụng.

Không nhầm **context reuse** với **database isolation**. Hai test dùng chung một PostgreSQL container vẫn có thể làm bẩn dữ liệu của nhau; sử dụng fixture riêng, khóa duy nhất, cleanup có ownership hoặc schema/container cách ly khi cần.

## 7. Preflight trong CI: cùng một giả định, cùng một kết quả

### 7.1. Runner phải cung cấp Docker API cho process chạy test

Có ba cách bố trí phổ biến:

| Bố trí runner | Ưu điểm | Điều kiện phải xác minh |
|---|---|---|
| Test chạy trực tiếp trên VM Linux có Docker Engine | Tương đối đơn giản, mapped port thường dễ truy cập | Engine đang chạy, user có quyền, registry truy cập được |
| Test chạy trong container build có Docker socket từ host | Có thể dùng runtime của host | Socket được mount đúng, test container truy cập được host mapped port, chính sách bảo mật cho phép |
| Test dùng Docker daemon phụ/remote (DinD hoặc remote API) | Cô lập daemon theo job | `DOCKER_HOST`/TLS/hostname đúng, service sẵn sàng, mạng từ test process tới mapped ports hoạt động |

Với mô hình Docker-in-Docker hoặc socket host, địa chỉ `localhost` của **build container** không nhất thiết là host của sibling container. Đây là nguồn gốc phổ biến của tình huống Docker CLI tạo được PostgreSQL nhưng JVM không thể kết nối tới mapped port. Hãy kiểm chứng bằng smoke test từ **đúng container chạy JUnit**; chỉ cấu hình `TESTCONTAINERS_HOST_OVERRIDE` sau khi hiểu topology mạng.

Việc cung cấp Docker socket cho một job trao quyền mạnh lên Docker host. Với pipeline chạy mã không đáng tin cậy, cần dùng runner cô lập và chính sách truy cập thích hợp; không mở TCP Docker API không xác thực để chữa lỗi Testcontainers.

### 7.2. Chuỗi bước kiểm tra trong pipeline

Một trình tự độc lập với nhà cung cấp CI:

```mermaid
flowchart TD
    A[Runner khởi động] --> B{Docker API truy cập được?}
    B -->|Không| BF[FAIL: lỗi hạ tầng]
    B -->|Có| C{Có thể khởi chạy Linux container?}
    C -->|Không| CF[FAIL: quyền / platform / image]
    C -->|Có| D{Testcontainers PostgreSQL smoke PASS?}
    D -->|Không| DF[FAIL: image / readiness / mapped port]
    D -->|Có| E[Chạy integration test với fixture]
    E --> F{Assertion nghiệp vụ PASS?}
    F -->|Không| FF[FAIL: hành vi tích hợp]
    F -->|Có| G[PASS: suite đã xác minh]
```

Ví dụ các lệnh preflight của một **runner Linux được cấu hình sẵn Docker**:

```bash
docker version
docker info
docker run --rm alpine:3.20 uname -s

# Sau đó chạy JUnit smoke test và integration suite
# bằng Maven/Gradle task thực sự được dự án cấu hình.
```

Không mặc định task `integrationTest` tồn tại ở mọi project. Với Maven Surefire/Failsafe hay Gradle, xác định đúng test discovery và task thực thi để `*IT` không bị **compile thành công nhưng bị bỏ qua**. Những dòng trên minh họa thứ tự kiểm tra, không phải cấu hình CI hoàn chỉnh.

Nếu CI cố định không có Docker (ví dụ một số môi trường sandbox hoặc runner bị khóa quyền), đừng âm thầm xem việc skip toàn bộ integration test là PASS. Thay bằng runner có container support hoặc tách job integration bắt buộc có trạng thái rõ ràng; test đơn vị vẫn có thể chạy ở môi trường không có Docker.

### 7.3. Tính tái lập và chi phí chạy

Để giảm flaky test và khởi động lại không cần thiết:

1. Dùng image tag cố định/digest phù hợp, kiểm soát phiên bản PostgreSQL/Kafka và library Testcontainers.
2. Chỉ khởi động những container thuộc phạm vi test; tránh lôi Kafka vào tất cả repository test.
3. Dùng wait strategy phù hợp dịch vụ và timeout có giới hạn; tránh sleep theo số giây đoán trước.
4. Giới hạn mức song song theo tài nguyên runner; nhiều PostgreSQL/Kafka cùng lúc có thể gây OOM.
5. Dùng cached Spring TestContext khi có lợi, nhưng vẫn cô lập dữ liệu bằng fixture, unique key, transaction và cleanup phù hợp.
6. Cho phép job lưu lại logs/diagnostics khi lỗi, tránh tự xóa bằng chứng trước khi phân tích.

## 8. Những lỗi Docker và Testcontainers thường gặp

### 8.1. `Could not find a valid Docker environment`

**Ý nghĩa:** Testcontainers không tìm được hoặc không truy cập được daemon Docker phù hợp từ JVM.

**Kiểm tra theo thứ tự:**

1. `docker version` có phần Server từ đúng terminal/user không?
2. Docker Desktop/Engine có đang chạy không? Context và `DOCKER_HOST` có trỏ nhầm endpoint không?
3. IDE, Gradle daemon, runner container có cùng môi trường và quyền như terminal đang chạy lệnh không?
4. Linux socket hoặc Windows named pipe có được phép truy cập không?
5. Nếu Docker chạy từ remote host, TLS và mạng kết nối có được cấu hình đúng không?

Không bắt đầu bằng cách tắt resource reaper hoặc tăng startup timeout vô hạn; các thao tác đó không sửa được lỗi daemon không tồn tại.

### 8.2. `Permission denied` trên Docker socket

Trên Linux, user thực thi JUnit có thể không thuộc nhóm có quyền dùng Docker API. Cách khắc phục phụ thuộc chính sách hệ thống: cấp quyền đúng user/runner, cấu hình Docker rootless hoặc thay runner; nhóm `docker` có quyền mạnh tương đương quản lý daemon, cần cân nhắc. Tránh `chmod 777 /var/run/docker.sock`.

Trên Windows, cần kiểm tra quyền truy cập Docker Desktop, context, Linux container mode và sự khác biệt giữa PowerShell/WSL/IDE.

### 8.3. `ImagePullBackOff`, unauthorized hoặc timeout khi pull

Testcontainers có thể kéo image từ registry và bị chặn bởi proxy, DNS, chứng thực hoặc rate limit. `docker pull <image:tag>` với đúng runtime giúp xác định nhanh. Trong mạng doanh nghiệp, cần mirror/allowlist image rõ ràng; việc pre-pull image trong CI có thể hữu ích nhưng không thay thế policy truy cập registry.

### 8.4. Container started nhưng test không kết nối được

Thường do dùng `localhost:5432` thay vì mapped port, mạng không đúng khi chạy test trong container, hoặc database chưa ready. Lấy endpoint từ Testcontainers:

```java
String url = postgres.getJdbcUrl();
String host = postgres.getHost();
int hostPort = postgres.getMappedPort(5432);
```

Các giá trị đó có nghĩa khi container đã được start. Mọi test cần tránh cố định host port; hai job chạy song song có thể cùng có container port `5432` nhưng ánh xạ sang host ports khác nhau.

### 8.5. Resource reaper (Ryuk) không khởi động

Các bản Testcontainers Java thường dùng một container trợ giúp để dọn tài nguyên khi JVM kết thúc bất thường. Một số daemon/CI giới hạn mount socket, privileged operations hoặc giao tiếp cần thiết khiến resource reaper khởi động thất bại.

Hãy đọc nguyên nhân cụ thể trong log, kiểm tra Docker API, quyền socket, network và chính sách runtime. Không đặt `TESTCONTAINERS_RYUK_DISABLED=true` làm phương án mặc định: bỏ resource reaper có thể khiến container, network hoặc volume bị bỏ lại sau khi job thất bại. Nếu môi trường tổ chức thực sự bắt buộc tắt nó, cần có cơ chế cleanup thay thế và chấp nhận rõ giới hạn đó.

### 8.6. Lỗi do transaction, fixture hoặc test song song bị nhầm là lỗi Docker

Nếu `PostgreSqlContainerReadinessIT` PASS nhưng `OrderApiIT` thất bại với duplicate key, dữ liệu cũ hoặc sai trạng thái, nguyên nhân nhiều khả năng thuộc fixture, migration, transaction hay business logic. Đừng restart Docker để che lỗi:

- Mỗi test dùng request key/ID riêng và dựng Given độc lập.
- Truy vấn theo dữ liệu thuộc test, không assert `count(*)` toàn bảng dùng chung.
- Dọn dữ liệu theo ownership, không `TRUNCATE` bảng đang dùng song song.
- Kiểm tra rõ thời điểm commit/rollback; `@Transactional` test có thể rollback thao tác của test nhưng không tự rollback side effect ở thread/process khác.
- Với Kafka, dùng event/correlation ID và thời hạn chờ; đọc message đúng offset và xác minh **side effect cuối** nếu đó là mục tiêu.

## 9. Phân tầng bằng chứng để biết đang kiểm tra gì

| Mức kiểm tra | Bằng chứng đủ để PASS | Không nên suy ra |
|---|---|---|
| **CLI** | `docker --version` trả kết quả | Daemon có hoạt động |
| **Daemon** | `docker info` có Server | Container mục tiêu khởi động được |
| **Container** | `docker run --rm ...` PASS | PostgreSQL hay Kafka ready |
| **Testcontainers smoke** | JUnit tạo PostgreSQL, `select 1` PASS | Migration/API nghiệp vụ đúng |
| **Spring integration** | DataSource dùng PostgreSQL thật, query/migration PASS | API transaction hay messaging đúng |
| **API → DB integration** | Request và trạng thái đã commit đúng | Message đã xử lý ở downstream |
| **Messaging integration** | Producer/broker/consumer trao đổi đúng, side effect được kiểm chứng theo phạm vi | Toàn bộ trải nghiệm E2E đã thành công |

**Kết luận của bài kiểm tra phải phù hợp ranh giới bằng chứng.** Một bài test Docker preflight là điều kiện để chạy integration test đáng tin cậy; nó không phải bằng chứng thay cho yêu cầu nghiệp vụ.

## 10. Bài tập thực hành

### Bài tập 1 — Chẩn đoán theo từng tín hiệu

Cho các tình huống sau, xác định lớp đang lỗi và bước kiểm tra tiếp:

| Tình huống | Câu trả lời tham khảo |
|---|---|
| `docker --version` thành công nhưng `docker info` báo cannot connect | CLI có sẵn, daemon/context/quyền chưa đạt; kiểm tra Docker Desktop/Engine và endpoint |
| `docker run hello-world` PASS nhưng `postgres:16-alpine` pull timeout | Registry/image cụ thể hoặc mạng; kiểm tra `docker pull postgres:16-alpine` |
| PostgreSQL container running nhưng JDBC tới `localhost:5432` refused | Dùng JDBC URL/mapped port do Testcontainers cấp; kiểm tra topology host |
| Smoke test `select 1` PASS, migration ứng dụng fail | Docker hoạt động; điều tra Flyway/Liquibase, schema hoặc version DB |
| Test chạy đơn lẻ PASS nhưng chạy song song báo duplicate key | Fixture chia sẻ khóa, cleanup/transaction hoặc state test bị rò |
| Consumer Kafka nhận message nhưng payment không được ghi | Broker delivery chưa đồng nghĩa consumer side effect; kiểm tra handler/DB/transaction |

### Bài tập 2 — Thiết kế preflight cho CI

Giả sử dự án Spring Boot có ba nhóm: unit tests thuần, repository integration với PostgreSQL, và messaging integration với Kafka + PostgreSQL. Hãy đề xuất pipeline sao cho:

1. Unit tests không đòi Docker.
2. Job integration fail sớm nếu daemon không truy cập được.
3. PostgreSQL smoke test PASS trước khi chạy repository integration.
4. Kafka chỉ khởi động trong test có broker, với image/timeout tương ứng.
5. Test chạy song song không chia sẻ dữ liệu nghiệp vụ; CI lưu log có correlation ID khi lỗi.

**Gợi ý:** tách job hoặc test task theo ranh giới dependency, pin image, thêm `docker info` và smoke test, giữ SQL fixture có key riêng; cấu hình đúng test discovery và yêu cầu job integration bắt buộc PASS trước khi merge theo chính sách dự án.

## 11. Checklist trước khi chạy integration test dùng Testcontainers

- [ ] JDK, JUnit Jupiter, JDBC driver và module Testcontainers tương thích với dự án.
- [ ] Docker daemon hoạt động; CLI và JVM trong cùng môi trường truy cập được Docker API.
- [ ] Runner/IDE/user có quyền tạo container; máy Windows chạy được Linux containers khi image yêu cầu.
- [ ] Image PostgreSQL/Kafka và image hỗ trợ có thể pull, kiến trúc CPU phù hợp, registry được phép truy cập.
- [ ] RAM, disk, CPU và mức song song đủ cho các container dự kiến.
- [ ] Code dùng `getJdbcUrl()`, `getHost()`, `getMappedPort()` hoặc connection details; không hard-code host port.
- [ ] JUnit smoke test khởi động container và thực thi thao tác thật (ví dụ `select 1`) PASS.
- [ ] Spring TestContext và vòng đời container được phối hợp phù hợp; migration chạy theo profile test.
- [ ] Fixture và transaction độc lập; cleanup không ảnh hưởng test song song.
- [ ] Broker/HTTP stub chỉ khởi động khi phạm vi test cần; async dùng correlation ID và timeout hữu hạn.
- [ ] CI báo lỗi rõ giữa daemon/image/readiness và assertion nghiệp vụ; không âm thầm skip test bắt buộc.

## 12. Tổng kết

Trước khi dùng Testcontainers để kiểm chứng API, service, database hoặc messaging, cần xác nhận **Docker daemon có thể được truy cập từ process chạy JUnit**, có quyền khởi chạy Linux container, đủ tài nguyên và khả năng tải image. Tiến hành preflight theo thứ tự từ `docker version`, `docker info`, `docker run` đến JUnit smoke test với truy vấn PostgreSQL thật. Sau đó mới mở rộng sang Spring TestContext, fixture, transaction và assertions nghiệp vụ. Cách phân tầng này giúp chẩn đoán nhanh lỗi môi trường, tránh che giấu lỗi dữ liệu và giữ bộ integration test ổn định, có ý nghĩa khi chạy trong CI.
