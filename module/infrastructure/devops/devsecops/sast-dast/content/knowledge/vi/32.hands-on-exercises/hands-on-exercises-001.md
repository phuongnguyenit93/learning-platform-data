# Dựng ứng dụng Java/Spring thử nghiệm có lỗi và dữ liệu tổng hợp

## Mục tiêu bài thực hành

Muốn hiểu cách **SAST** và **DAST** bổ sung cho nhau, ta cần một ứng dụng có **mã nguồn để phân tích**, **API đang chạy để quan sát**, **lỗi bảo mật được cài có chủ đích** và **dữ liệu thử nghiệm an toàn**. Nếu chỉ xem ảnh chụp từ scanner, người học dễ nhầm một cảnh báo với lỗ hổng đã được xác minh. Nếu chỉ gửi HTTP request mà không biết mã nguồn, lại khó xác định nguyên nhân gốc và cách sửa.

Bài này thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**: phân biệt SAST và DAST, kiểm chứng lỗ hổng bằng **Semgrep, CodeQL, OWASP ZAP**, rồi liên kết kết quả với **CI/CD**. Ta tự dựng một ứng dụng **Java/Spring Boot + H2 in-memory** quy mô nhỏ, có ba điểm yếu *cố ý* để dùng làm mẫu: ghép input vào SQL, thiếu kiểm soát quyền ở cấp đối tượng và chèn input chưa được mã hóa vào HTML. Mỗi điểm yếu có dữ liệu mẫu, phép kiểm chứng an toàn, phương án sửa và tiêu chí hồi quy.

**Nguyên tắc bắt buộc:** ứng dụng chứa lỗi **chỉ chạy trên máy cá nhân hoặc lab/staging cô lập được phê duyệt**, chỉ dùng dữ liệu tổng hợp và tài khoản thử nghiệm. **Không triển khai ra Internet/production, không dùng dữ liệu thật, không quét hệ thống bên thứ ba**. Toàn bộ request trong bài dành cho host loopback **127.0.0.1**; nếu dùng container, phải kiểm soát port binding và network riêng trước khi chạy.

Sau bài, bạn sẽ:

- Dựng cấu trúc Maven/Spring Boot có **Web, JDBC, Security, H2 và Test**.
- Nạp dữ liệu tổng hợp, tách tài khoản **qa-a** và **qa-b** và xác nhận không sử dụng tài khoản thật.
- Đọc ba lỗi có chủ đích trong mã, dự đoán **source, sink, trust boundary, authorization context**.
- Kiểm tra API với **HTTP requests vô hại**, đồng thời phân biệt **response hợp lệ, lỗi nghiệp vụ và dấu hiệu bảo mật**.
- Thực hiện SAST bằng Semgrep/CodeQL và DAST bằng ZAP trong phạm vi **được phép**; không mặc định công cụ nào sẽ luôn tìm đủ ba lỗi.
- Ghi bằng chứng, giải thích **true positive/false positive/false negative**, sửa root cause và tạo regression tests.
- Thiết kế một CI/CD gate phân biệt **lỗi scanner, thiếu độ phủ và findings thực sự**.

## 1. Bài lab có những gì?

Ta sẽ tạo dự án có tên **spring-sast-dast-lab** và các endpoint:

| Endpoint | Principal | Chức năng | Điều cần học |
| --- | --- | --- | --- |
| GET /api/lab/ping | Anonymous | Trả thông tin sống của lab | Kiểm tra đúng máy/port |
| GET /api/lab/orders/search?title=... | qa-a hoặc qa-b | Tìm đơn hàng giả | **Lỗi L1:** nối input vào SQL |
| GET /api/lab/orders/{id} | qa-a hoặc qa-b | Đọc một đơn hàng theo ID | **Lỗi L2:** không kiểm tra owner |
| GET /api/lab/preview?note=... | qa-a hoặc qa-b | Trả HTML mô phỏng phần xem trước | **Lỗi L3:** thiếu HTML escaping |

Không có endpoint **DELETE, thanh toán, gửi email, upload file, thực thi lệnh hệ điều hành hoặc kết nối Internet**. Các request chỉ đọc từ H2 in-memory, ngoại trừ tác động tạm thời vào cache/log của ứng dụng. Điều này giảm rủi ro khi dùng DAST nhưng **không miễn yêu cầu giới hạn tốc độ và phạm vi**.

### Ba lớp quan sát

~~~mermaid
flowchart LR
    A["Java/Spring source code"] --> B["Semgrep / CodeQL (SAST)"]
    A --> C["Maven build + unit tests"]
    C --> D["Spring Boot + H2 loopback"]
    E["Synthetic requests + two test users"] --> D
    D --> F["ZAP passive/manual DAST"]
    B --> G["Findings + code evidence"]
    F --> H["HTTP observations + role/fixture evidence"]
    G --> I["Triage / fix / regression / CI"]
    H --> I
~~~

**Một phát hiện không đồng nghĩa một vụ khai thác thành công.** L1 và L3 có thể được suy ra mạnh từ source và kiểm tra bằng input vô hại. L2 cần **ma trận phân quyền và hai principal**, không phải chỉ chạy spider là đủ.

## 2. Phạm vi an toàn và tiêu chí dừng

Trước khi cài dependencies, hãy xác nhận:

1. Lab chạy trên **máy do bạn kiểm soát**, không nằm trong mạng được truy cập công khai.
2. Target là **http://127.0.0.1:18080**. Không đổi thành tên miền thực nếu chưa có quyền rõ ràng.
3. **server.address=127.0.0.1** và firewall/container port binding không làm lộ dịch vụ.
4. Database là **H2 in-memory**; không dùng thông tin kết nối tới Postgres/MySQL/SQL Server thực.
5. Tất cả **ID, tên, thông tin chủ sở hữu, username và password** trong bài đều là dữ liệu hư cấu.
6. Không bật chạy active scans tràn lan; giới hạn thời gian, request count và concurrency.
7. Nếu dùng proxy/ZAP, chỉ cho phép **host loopback + đúng base path**.
8. Khi xuất HTTP history, **redact Authorization** và mọi session/test credential trước khi chia sẻ.
9. Nếu xuất hiện request ngoài scope, tải bất thường, quá nhiều 5xx hoặc sai mục tiêu, **dừng kiểm thử**.
10. Khi hoàn thành, tắt ứng dụng, xóa dataset tạm do bản chạy tạo và giữ báo cáo đã làm sạch.

### Kiểm tra “không dùng nhầm production”

~~~text
EXPECTED:
  Host       = 127.0.0.1
  Port       = 18080
  Data store = jdbc:h2:mem:training
  Principals = qa-a, qa-b
  Dataset    = synthetic-only
  Scope      = /api/lab/**

STOP:
  Any real customer data
  Any external host or unexpected redirect
  Any real user credential
  Any destructive, payment or messaging side effect
~~~

Đây là **hợp đồng lab**, không phải lệnh hay cấu hình scanner native. DAST với ZAP vẫn tạo traffic: từ **Proxy/passive analysis** đến **active scan** có mức tác động khác nhau; chỉ tiến lên active khi có môi trường được duyệt và test budget.

## 3. Kiến trúc và bố cục dự án

Ví dụ dùng **Java 21**, **Maven 3.9+** và một phiên bản Spring Boot 3.5.x đã được ghim phù hợp môi trường đào tạo. **3.5.7** ở POM bên dưới là phiên bản mẫu để tái hiện cấu trúc; khi thực hành hãy xác nhận phiên bản có sẵn trong Maven repository, được tổ chức hỗ trợ và không có advisory cần xử lý. Không tự chọn bản “latest” không kiểm tra chỉ vì tên bài nói về bảo mật.

~~~text
spring-sast-dast-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/lab/training/
│   │   │   ├── LabApplication.java
│   │   │   ├── LabSecurityConfig.java
│   │   │   └── LabController.java
│   │   └── resources/
│   │       ├── application.yml
│   │       ├── schema.sql
│   │       └── data.sql
│   └── test/
│       └── java/lab/training/
│           └── LabBehaviorTest.java
└── security/
    └── semgrep-lab.yml           # Tự tạo khi đến phần SAST
~~~

**Sơ đồ chỉ mô tả các file người học sẽ tạo trong dự án lab riêng.** Trong quy trình tạo tài liệu này, chỉ tệp Markdown của bài học được chỉnh sửa, không tạo những file dự án thật.

### Vai trò từng thành phần

- **Spring Web:** các route HTTP để ZAP và curl quan sát.
- **Spring JDBC/JdbcTemplate:** tạo SQL rõ ràng, đối chiếu nối chuỗi với bind parameters.
- **Spring Security:** HTTP Basic với hai tài khoản *test-only*, để lỗi kiểm tra owner không bị nhầm với việc thiếu authentication hoàn toàn.
- **H2 in-memory:** dữ liệu tổng hợp, tự mất khi ứng dụng dừng, không cần dịch vụ cơ sở dữ liệu ngoài.
- **Spring Test/Security Test:** chứng minh hành vi trước/sau sửa và chặn regression.
- **Semgrep:** minh họa rule cấu trúc theo mẫu mã cụ thể.
- **CodeQL:** thực hành trích xuất mã Java, xem query results và giới hạn dataflow model.
- **ZAP:** quan sát hành vi HTTP trên ứng dụng chạy, không dùng để suy rằng ứng dụng đã được quét toàn diện.

## 4. Khai báo Maven dependencies

Tạo **pom.xml** với nội dung:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.7</version>
    <relativePath/>
  </parent>

  <groupId>lab.training</groupId>
  <artifactId>spring-sast-dast-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <name>spring-sast-dast-lab</name>
  <description>Local-only synthetic SAST/DAST training application</description>

  <properties>
    <java.version>21</java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <scope>runtime</scope>
    </dependency>
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-test</artifactId>
      <scope>test</scope>
    </dependency>
    <dependency>
      <groupId>org.springframework.security</groupId>
      <artifactId>spring-security-test</artifactId>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Trong dự án thực, hãy dùng **Maven Wrapper hoặc toolchain được ghim**, kiểm tra danh sách dependencies/transitive advisories và không mặc định ví dụ phiên bản này là lựa chọn mới nhất/an toàn nhất cho production. Không dùng mẫu cố ý chứa lỗi như template ứng dụng mới.

## 5. Khởi tạo ứng dụng và cấu hình chỉ nghe ở loopback

**LabApplication.java**:

~~~java
package lab.training;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }
}
~~~

**application.yml**:

~~~yaml
server:
  address: 127.0.0.1
  port: 18080

spring:
  datasource:
    url: "jdbc:h2:mem:training;DB_CLOSE_DELAY=-1"
    driver-class-name: org.h2.Driver
    username: sa
    password: ""
  sql:
    init:
      mode: always
  h2:
    console:
      enabled: false

logging:
  level:
    root: INFO
    org.springframework.security: WARN
~~~

**sa** với mật khẩu rỗng chỉ dành cho **H2 in-memory cô lập trong lab**, tuyệt đối không đưa cấu hình này sang DB hay deployment thật. Không mở H2 web console ra mạng, không bật logging HTTP raw có chứa Basic Authorization.

### Kiểm tra môi trường trước khi chạy

~~~bash
java -version
mvn -version
mvn -q -DskipTests package
~~~

Lệnh **mvn package** sẽ tải dependencies trong môi trường người học, vì vậy cần Maven repository được tin cậy. Nếu build lỗi do phiên bản, proxy hoặc JDK, phải sửa toolchain và ghi lỗi **BUILD_FAILURE**; không tuyên bố SAST/DAST pass khi ứng dụng chưa build.

## 6. Hai tài khoản kiểm thử với Spring Security

**LabSecurityConfig.java**:

~~~java
package lab.training;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class LabSecurityConfig {
    @Bean
    SecurityFilterChain labSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/lab/ping").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS));

        // Không tắt CSRF một cách đại trà. Lab hiện chỉ có GET.
        return http.build();
    }

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("qa-a")
                .password(encoder.encode("lab-only-a"))
                .roles("USER")
                .build(),
            User.withUsername("qa-b")
                .password(encoder.encode("lab-only-b"))
                .roles("USER")
                .build());
    }
}
~~~

Hai mật khẩu **lab-only-a** và **lab-only-b** là *fixture công khai, vô giá trị* trong ví dụ. Chúng **không phải phương án quản lý secrets**: không tái sử dụng trong môi trường thật; tài khoản thực cần secret store/test identity provider và vòng đời credential được kiểm soát.

### Vì sao vẫn cần authentication thật trong lab?

Nếu thử kiểm tra quyền chỉ bằng header như **X-User: qa-a** do client tự gửi, server có thể bị giả danh từ trước. Sử dụng HTTP Basic với Spring Security giúp minh họa:

1. **Authentication hoạt động:** không có credential thì endpoint private phải bị từ chối.
2. **Authorization vẫn có thể sai:** người đã login thành công chưa chắc được đọc tài nguyên của người khác.
3. **Sửa phân quyền** phải dựa vào **Authentication đã được server thiết lập**, không dựa vào query/header chứa username do client tùy ý đặt.

Đây là **demo HTTP Basic chỉ trên loopback**; với hệ thống thật phải dùng HTTPS, secrets không hard-code và cơ chế authentication/authorization phù hợp. Nếu sau này mở thêm POST/PUT/DELETE hoặc dùng cookie-based sessions, phải thiết kế CSRF protection đúng; không lấy cấu hình demo GET-only làm mẫu production.

## 7. Tạo bảng và dữ liệu tổng hợp

**schema.sql**:

~~~sql
DROP TABLE IF EXISTS lab_orders;

CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    owner VARCHAR(60) NOT NULL,
    title VARCHAR(100) NOT NULL,
    total_cents BIGINT NOT NULL
);
~~~

**data.sql**:

~~~sql
INSERT INTO lab_orders (id, owner, title, total_cents) VALUES
    (101, 'qa-a', 'Alpha notebook', 12500),
    (102, 'qa-a', 'Red pencil', 2500),
    (201, 'qa-b', 'Beta notebook', 15500),
    (202, 'qa-b', 'Orange folder', 8700);
~~~

Đây là bảng có **bốn record hoàn toàn giả**, tiền được biểu diễn dưới dạng **total_cents** để tránh sai số làm tròn; **không có email, số điện thoại, tài khoản ngân hàng, mật khẩu người dùng hoặc định danh thực**.

### Hợp đồng dữ liệu

| ID | Chủ sở hữu | Title | Dùng trong case |
| --- | --- | --- | --- |
| 101 | qa-a | Alpha notebook | Tìm kiếm hợp lệ của USER-A |
| 102 | qa-a | Red pencil | Kiểm tra dataset A có nhiều record |
| 201 | qa-b | Beta notebook | USER-B baseline và thử đối chiếu quyền |
| 202 | qa-b | Orange folder | Kiểm thử phân quyền USER-A → tài nguyên B |

**Nguyên tắc ownership:** qa-a chỉ được đọc các order có **owner=qa-a**; qa-b chỉ được đọc **owner=qa-b**. Đây là **business policy của phòng lab**, không phải điều mà Spring Security tự suy ra từ tên username.

H2 mặc định chỉ sống trong tiến trình; khi dừng ứng dụng, dữ liệu biến mất. Các scripts sẽ tạo lại dữ liệu mỗi lần khởi động. Không dùng **DROP TABLE** kiểu minh họa này với database có dữ liệu thật hoặc schema ngoài lab.

## 8. Controller cố ý chứa ba điểm yếu

**LabController.java**:

~~~java
package lab.training;

import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/lab")
public class LabController {
    private final JdbcTemplate jdbc;

    public LabController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record OrderView(
        long id, String owner, String title, long totalCents) {}

    private static final RowMapper<OrderView> ORDER_MAPPER =
        (rs, rowNum) -> new OrderView(
            rs.getLong("id"),
            rs.getString("owner"),
            rs.getString("title"),
            rs.getLong("total_cents"));

    @GetMapping("/ping")
    public Map<String, String> ping() {
        return Map.of(
            "service", "spring-sast-dast-lab",
            "dataset", "synthetic-only");
    }

    // LAB-L1: cố ý ghép dữ liệu người dùng vào cú pháp SQL.
    @GetMapping("/orders/search")
    public List<OrderView> search(@RequestParam String title) {
        return jdbc.query(
            "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" +
                title + "'",
            ORDER_MAPPER);
    }

    // LAB-L2: yêu cầu authentication, nhưng không kiểm tra owner.
    @GetMapping("/orders/{id}")
    public ResponseEntity<OrderView> getOrder(@PathVariable long id) {
        List<OrderView> rows = jdbc.query(
            "SELECT id, owner, title, total_cents FROM lab_orders WHERE id=?",
            ORDER_MAPPER, id);
        return rows.isEmpty()
            ? ResponseEntity.notFound().build()
            : ResponseEntity.ok(rows.get(0));
    }

    // LAB-L3: input không được mã hóa khi chèn vào HTML.
    @GetMapping(value = "/preview", produces = MediaType.TEXT_HTML_VALUE)
    public String preview(@RequestParam String note) {
        return "<!doctype html><html><body><p>" +
            note + "</p></body></html>";
    }
}
~~~

**CẢNH BÁO: Đây là mã cố ý KHÔNG AN TOÀN để học cách phát hiện và sửa.** Không copy class này vào sản phẩm thật, không chạy bên ngoài lab cô lập.

### Vì sao code thực sự có lỗi?

| Nhãn | Đường dữ liệu | Điểm yếu | Hệ quả cần xác minh |
| --- | --- | --- | --- |
| **L1 — SQL construction** | HTTP title → Java concatenation → JdbcTemplate query | Input được đặt trong **SQL text**, không phải bind value | Dữ liệu người dùng có thể thay cú pháp câu truy vấn |
| **L2 — object authorization** | Authenticated user → id do client chọn → SELECT by id | Không có điều kiện owner/tenant | USER-A đọc được order của USER-B |
| **L3 — HTML encoding** | HTTP note → string concat → text/html | Input chưa được HTML-encode ở text-node context | Nội dung người dùng có thể được browser diễn giải như markup |

L1 là lỗi **injection**, L2 là lỗi **Broken Object Level Authorization (BOLA/IDOR)**, L3 là nguy cơ **reflected cross-site scripting** tùy context/browser/protections. **Lưu ý:** phương thức **search** bản cố ý lỗi cũng chưa lọc theo owner, nên còn có đường lộ dữ liệu chéo người dùng ngay cả với title hợp lệ. Ở phần sửa L1, ta **đồng thời bổ sung owner=?**; phần sửa L2 xử lý riêng đường đọc bằng **id**. Tên nhóm lỗi là giả thuyết từ source, cần phân biệt với việc **đã chứng minh khai thác thực tế**.

## 9. Chạy ứng dụng trên máy cá nhân

Sau khi tạo đúng package/classes/resources:

~~~bash
mvn -q clean test
mvn spring-boot:run
~~~

Ứng dụng mặc định nghe tại **127.0.0.1:18080**. Trong terminal khác:

~~~bash
curl --noproxy "*" -i http://127.0.0.1:18080/api/lab/ping
~~~

Kỳ vọng:

~~~http
HTTP/1.1 200
Content-Type: application/json

{"service":"spring-sast-dast-lab","dataset":"synthetic-only"}
~~~

Các headers mặc định và JSON whitespace có thể khác; không cần so toàn bộ response từng byte. Quan trọng là **đúng host/port**, nội dung lab và không có redirect tới dịch vụ ngoài.

**Windows PowerShell:** có thể dùng **curl.exe** thay cho **curl** để tránh khác biệt alias ở các môi trường PowerShell. Trong Linux/macOS shell, lệnh trên dùng curl thông thường.

### Xác minh authentication

Không truyền credentials:

~~~bash
curl --noproxy "*" -i \
  http://127.0.0.1:18080/api/lab/orders/101
~~~

Kỳ vọng **401 Unauthorized** đối với order API.

Dùng credential **chỉ dành cho lab**:

~~~bash
# Cặp user/password bên dưới là giả, chỉ có giá trị trong lab loopback.
curl --noproxy "*" -i \
  --user "qa-a:lab-only-a" \
  http://127.0.0.1:18080/api/lab/orders/101
~~~

Kỳ vọng **200** với JSON chứa **id=101, owner=qa-a**.

Lưu ý: để password trong command line có thể hiện trên **shell history, process list và CI logs**. Chỉ dùng trực tiếp với **fixture giả**. Với secrets thật, dùng cơ chế prompt/credential manager phù hợp, không ghi plaintext trong lệnh.

## 10. Xây bản đồ các điểm cần kiểm thử trước khi chạy scanner

~~~mermaid
flowchart TD
    A["GET /api/lab/orders/search"] --> B["HTTP title = untrusted source"]
    B --> C["String concatenation"]
    C --> D["JdbcTemplate SQL execution sink"]
    E["GET /api/lab/orders/{id}"] --> F["Authenticated principal"]
    E --> G["Client-controlled order ID"]
    F --> H{"Owner check?"}
    G --> H
    H -->|Missing in vulnerable version| I["Cross-owner data disclosure"]
    J["GET /api/lab/preview"] --> K["HTTP note input"]
    K --> L["text/html response without escaping"]
~~~

Với ba đường này, trả lời các câu hỏi trước khi dùng tool:

1. **Input nào là không tin cậy?** Title, path ID, note.
2. **Quyền nào phải được server kiểm tra?** Principal và owner của order.
3. **Sink nào nhạy cảm?** SQL execution và HTML text response.
4. **Môi trường nào có dữ liệu?** Chỉ H2 synthetic trên loopback.
5. **Phép thử hợp lệ (positive baseline)** là gì? Search Alpha notebook với qa-a; đọc order 101 bằng qa-a; preview văn bản thuần.
6. **Phép thử negative/vi phạm policy** là gì? USER-A đọc ID 202 thuộc USER-B; input HTML có markup vô hại để kiểm chứng encoding.
7. **Dấu hiệu scanner không hoàn tất** là gì? Build lỗi, Semgrep parser lỗi, CodeQL DB thiếu source, ZAP không được cấp Basic auth hoặc không tới được loopback.

## 11. Phép thử L1: SQL nối chuỗi từ dữ liệu chưa tin cậy

### 11.1. Valid baseline trước

Trên terminal Linux/macOS của máy lab:

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=Alpha notebook" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

Kết quả kỳ vọng là một JSON array chứa **order 101**. Việc dùng **--data-urlencode** giúp truyền khoảng trắng đúng cách; không ghép URL bằng chuỗi chưa mã hóa.

### 11.2. Kiểm tra handling một ký tự dấu nháy vô hại

Giả sử khách hàng có tên mặt hàng **O'Brien test item** trong bộ dữ liệu tổng hợp. Một ứng dụng tìm kiếm đúng phải xử lý dấu nháy như **ký tự dữ liệu**, không làm thay đổi cú pháp SQL.

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=O'Brien test item" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

Với bản **cố ý lỗi**, query được dựng thành SQL có dấu nháy không được bind, dễ gây **SQL syntax error** và response lỗi. **Đây chỉ là thử nghiệm xử lý input và dấu hiệu của nối chuỗi nguy hiểm, không phải bằng chứng đầy đủ rằng một kiểu khai thác SQL injection cụ thể đã thành công.** Cơ sở chính để kết luận root cause là **mã ghép HTTP input vào câu SQL trước khi thực thi**.

**Không thử payload phá bảng, đọc schema hệ thống hay mở rộng sang database khác**. Với H2 in-memory của lab, chỉ cần quan sát bản code, nhận ra sink và xác minh tính đúng của phương pháp sửa bằng bind parameters.

### 11.3. Tách bằng chứng

| Loại bằng chứng | Nội dung |
| --- | --- |
| **Source** | @RequestParam title đi vào phép nối chuỗi trước JdbcTemplate.query |
| **Sink** | JDBC query execution chạy SQL text đã được dựng |
| **Runtime baseline** | Title hợp lệ trả bản ghi đã seed |
| **Runtime negative** | Title có dấu nháy làm query xử lý sai ở bản cố ý lỗi |
| **Remediation** | Đưa title vào bind parameter, không tạo SQL syntax từ user input |
| **Retest** | Mã mới + test query với dấu nháy + Semgrep/CodeQL rescan |

Khi viết finding, không cần và không nên nói “đã khai thác toàn bộ database” nếu không hề thực hiện hay không có chứng cứ.

## 12. Phép thử L2: người đăng nhập vẫn có thể thiếu quyền đọc object

Lỗi L2 thường bị bỏ sót nếu chỉ gửi requests bằng một account. Phải có **ít nhất hai principal** và một tài nguyên thuộc người khác.

### 12.1. USER-B đọc record của chính mình

~~~bash
curl --noproxy "*" -i \
  --user "qa-b:lab-only-b" \
  "http://127.0.0.1:18080/api/lab/orders/202"
~~~

Kỳ vọng **200** với **owner=qa-b**.

### 12.2. USER-A đọc cùng record của USER-B

~~~bash
curl --noproxy "*" -i \
  --user "qa-a:lab-only-a" \
  "http://127.0.0.1:18080/api/lab/orders/202"
~~~

Ở bản cố ý lỗi, response cũng có thể là **200** và cho thấy record **owner=qa-b**. Theo **policy lab** (USER chỉ được đọc đơn thuộc mình), đây là bằng chứng cụ thể về **Broken Object Level Authorization**: authentication đã xảy ra nhưng **authorization ở cấp object bị thiếu**.

### 12.3. Ma trận expected/observed

| Principal | Object ID | Owner thật | Policy expected | Vulnerable observed |
| --- | ---: | --- | --- | --- |
| qa-a | 101 | qa-a | 200 + own record | 200 |
| qa-a | 202 | qa-b | 403 hoặc 404, không lộ body | **200 + record B** |
| qa-b | 202 | qa-b | 200 + own record | 200 |
| qa-b | 101 | qa-a | 403 hoặc 404 | **200 + record A** |
| Anonymous | 101 | qa-a | 401 | 401 |

Trong bảng, **403/404** là hai cách hợp lệ tùy API contract để từ chối truy cập ngoài quyền; bản sửa của bài này sẽ chọn **404** nhằm không tiết lộ sự tồn tại của bản ghi qua API chi tiết.

**Đừng đánh giá BOLA bằng việc đổi một ID bất kỳ rồi chỉ nhìn HTTP status.** Cần xác minh chính xác **principal**, **owner của fixture**, **body dữ liệu** và **side effects**. Cũng không sử dụng một tài khoản có quyền ADMIN để thay USER-B nếu muốn kiểm thử quyền USER thông thường.

## 13. Phép thử L3: HTML có thể chứa input chưa mã hóa

Trong endpoint preview, người dùng đưa text **note** để hiển thị trong thẻ **p** của trang HTML. Với cách triển khai hiện tại, đầu vào được chèn nguyên dạng vào HTML response.

### Thử nghiệm bằng markup vô hại, không dùng JavaScript

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "note=<em>synthetic preview</em>" \
  "http://127.0.0.1:18080/api/lab/preview"
~~~

Trong bản lỗi, response sẽ chứa **<em>synthetic preview</em>** như một **phần tử HTML**, thay vì hiển thị các dấu **<** và **>** như văn bản. Phép thử này giúp phát hiện **thiếu encoding ở HTML text-node context** mà không cần đưa vào mã JavaScript hay mở trình duyệt để thực thi script.

### Kết luận chính xác

- **Source:** @RequestParam note do HTTP client kiểm soát.
- **Sink:** nội dung **text/html** do server trả, được browser giải mã như HTML.
- **Observation:** markup vô hại xuất hiện nguyên dạng trong response.
- **Security hypothesis:** reflected XSS nếu script-capable input được xử lý trong điều kiện/browser phù hợp.
- **Fix:** HTML-escape tại vị trí xuất ra text hoặc dùng template renderer auto-escape đúng ngữ cảnh.
- **Retest:** chuỗi markup được hiển thị như text, không biến thành element.

Không nên gọi đây là “XSS đã khai thác thành công” chỉ vì một thẻ **em** được render. Đối với mã minh họa, việc không escape input ở HTML sink là điểm yếu cần sửa; việc khẳng định khai thác cụ thể cần bằng chứng và phạm vi thử nghiệm phù hợp.

## 14. Unit/integration test để chốt hành vi bản cố ý lỗi

Tạo **LabBehaviorTest.java** trong thư mục **src/test/java/lab/training**:

~~~java
package lab.training;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class LabBehaviorTest {
    @Autowired
    MockMvc mvc;

    @Test
    void publicPingWorksWithoutCredentials() throws Exception {
        mvc.perform(get("/api/lab/ping"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.dataset").value("synthetic-only"));
    }

    @Test
    void orderNeedsAuthentication() throws Exception {
        mvc.perform(get("/api/lab/orders/101"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void userAReadsOwnOrder() throws Exception {
        mvc.perform(get("/api/lab/orders/101")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("qa-a"));
    }

    @Test
    void labL2DemonstratesMissingOwnerCheck() throws Exception {
        // DEMO CHỈ DÀNH CHO PHIÊN BẢN CỐ Ý LỖI!
        mvc.perform(get("/api/lab/orders/202")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("qa-b"));
    }

    @Test
    void labL3DemonstratesUnescapedHtml() throws Exception {
        // DEMO CHỈ DÀNH CHO PHIÊN BẢN CỐ Ý LỖI!
        mvc.perform(get("/api/lab/preview")
                .param("note", "<em>synthetic preview</em>")
                .with(httpBasic("qa-a", "lab-only-a")))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("<em>synthetic preview</em>")));
    }
}
~~~

### Tại sao có test xác nhận một hành vi không an toàn?

Hai test **labL2...** và **labL3...** đang mô tả **hành vi bản cố ý lỗi**, để chứng minh lab có thể tái hiện vấn đề trong môi trường an toàn. **Chúng không phải security acceptance tests** để đưa production. Khi sửa, phải **đổi các assertion này** sang hành vi bảo vệ mong muốn, không để test bảo vệ hành vi lỗi.

Nếu còn ở phiên bản vulnerable, các tests này có thể đạt vì chúng ghi nhận hiện trạng. Điều đó **không có nghĩa ứng dụng an toàn**; một bộ tests xanh chỉ nói mã đã làm điều được assertions yêu cầu.

### Thực thi

~~~bash
mvn -q test
~~~

Khi test failure vì compilation, H2 init hoặc Security config, xử lý **BUILD/TEST_FAILURE** trước. Không che lỗi bằng cách bỏ test và ghi “đã xác minh”.

## 15. Sửa L1: bind tham số, không nối input vào SQL

Trong **LabController.java**, thêm import ở **đầu file**:

~~~java
import org.springframework.security.core.Authentication;
~~~

Sau đó thay phương thức **search** trong class:

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(
        @RequestParam String title, Authentication authentication) {
    return jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders " +
        "WHERE owner=? AND title=?",
        ORDER_MAPPER,
        authentication.getName(),
        title);
}
~~~

Trong ví dụ trên, **SELECT template** chỉ được nối từ **hai chuỗi literal cố định**, không nối input. Cả **owner** và **title** được truyền theo **bind parameters**, và owner lấy từ **Authentication do Spring Security thiết lập**.

### Phân biệt an toàn và không an toàn

| Mã | Tính chất |
| --- | --- |
| SQL text + title HTTP | Nguy cơ SQL injection vì dữ liệu đổi cú pháp truy vấn |
| SQL text + authentication.getName() | Vẫn sai vì dữ liệu danh tính cũng không nên ghép trực tiếp |
| SQL template cố định + bind title | Ngăn title điều khiển cấu trúc SQL |
| SQL template cố định + bind owner + title | Ngăn injection và hạn chế dữ liệu theo owner |

**Bind parameter không tự sửa mọi authorization bug**. Vì vậy sửa này dùng thêm điều kiện **owner=?**, phù hợp policy của phòng lab. Ở hệ thống nhiều tenant, cần điều kiện resource/tenant/permission theo business policy, không chỉ so username.

### Retest không cần payload khai thác

~~~bash
curl --noproxy "*" --get \
  --user "qa-a:lab-only-a" \
  --data-urlencode "title=O'Brien test item" \
  "http://127.0.0.1:18080/api/lab/orders/search"
~~~

Trên bản đã sửa, truy vấn nên trả **200 + []** (vì chưa có title đó trong fixture), thay vì lỗi cú pháp SQL. Với **title=Alpha notebook**, vẫn trả order 101; với **title=Beta notebook** dưới qa-a, danh sách rỗng vì owner không hợp lệ.

### Một lỗi sửa nửa vời

~~~java
// SAI: giá trị vẫn nằm trong SQL text, không phải bind parameter.
String sql = "SELECT * FROM lab_orders WHERE title='" + title + "'";
return jdbc.query(sql, ORDER_MAPPER);
~~~

Không nên chỉ sanitize dấu nháy theo vài rule tự viết: SQL encoding phụ thuộc dialect/context và thường thiếu trường hợp biên. Dùng JDBC parameter binding phù hợp cho **data values**, còn những phần SQL không thể bind như **tên cột để sort** phải dùng whitelist constant mapping và kiểm tra quyền.

## 16. Sửa L2: truy cập object phải xét owner

Trong **LabController.java**, thay **getOrder**:

~~~java
@GetMapping("/orders/{id}")
public ResponseEntity<OrderView> getOrder(
        @PathVariable long id, Authentication authentication) {
    List<OrderView> rows = jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders " +
        "WHERE id=? AND owner=?",
        ORDER_MAPPER,
        id,
        authentication.getName());
    return rows.isEmpty()
        ? ResponseEntity.notFound().build()
        : ResponseEntity.ok(rows.get(0));
}
~~~

Giờ khi **qa-a** truy cập ID **202** thuộc **qa-b**, SQL query không trả bản ghi, API trả **404**. Khi qa-a đọc ID **101** của chính mình, API vẫn trả 200.

### Cần giữ ba lớp kiểm tra

1. **Authentication:** ai đang gửi request? Trả từ server-side SecurityContext/Authentication.
2. **Authorization:** người này có được phép thực hiện operation với object này không?
3. **Data access isolation:** query có áp điều kiện owner/tenant đúng không?

Không dùng query parameter như **?user=qa-a** hoặc một header user ID do client tự đưa để quyết định quyền. Với hệ thống thật còn cần **tenant IDs, object-level permission, role, trạng thái đơn hàng, audit và race conditions**. Lab cố ý tối giản, chỉ minh họa owner check.

### Vì sao chọn 404 thay vì 403?

Cả hai có thể được dùng theo API contract; 404 có thể giảm tín hiệu tiết lộ sự tồn tại của resource ngoài quyền. Nhưng **status code không thay được data isolation**: nếu trả 404 mà vẫn đưa dữ liệu B trong body hoặc log cho client, vẫn là lỗi.

## 17. Sửa L3: HTML escaping ở đúng ngữ cảnh

Thêm import:

~~~java
import org.springframework.web.util.HtmlUtils;
~~~

Thay phương thức preview:

~~~java
@GetMapping(value = "/preview", produces = MediaType.TEXT_HTML_VALUE)
public String preview(@RequestParam String note) {
    String safeText = HtmlUtils.htmlEscape(note);
    return "<!doctype html><html><body><p>" +
        safeText + "</p></body></html>";
}
~~~

Với **note=<em>synthetic preview</em>**, response HTML được mã hóa, đại ý:

~~~html
<!doctype html><html><body>
<p>&lt;em&gt;synthetic preview&lt;/em&gt;</p>
</body></html>
~~~

Browser hiển thị **<em>synthetic preview</em>** như **văn bản**, không diễn giải thành một phần tử *em*.

**Phạm vi của cách sửa:** **HtmlUtils.htmlEscape** phù hợp với **HTML text context** của ví dụ. Không dùng cùng một cách escape cho **JavaScript string, CSS, URL, HTML attribute hoặc DOM sinks** mà không phân tích ngữ cảnh. Trong ứng dụng thật nên ưu tiên template engine tự encode đúng context, Content Security Policy và thiết kế tránh các API HTML nguy hiểm.

### Không “sửa” XSS bằng cách làm sai đầu ra

- **Không** đổi tất cả response thành text/plain nếu nghiệp vụ thực sự cần HTML mà không có quyết định thiết kế.
- **Không** tin một regex chặn vài ký tự như là giải pháp chung.
- **Không** bỏ encode chỉ vì input đi qua authentication.
- **Không** tự gắn false positive khi source code vẫn đưa input chưa mã hóa vào HTML sink.

## 18. Chuyển demo tests thành security regression tests

Sau khi sửa L1–L3, hai assertions cố tình xác nhận lỗi ở mục 14 **phải đổi**. Ví dụ:

~~~java
@Test
void userACannotReadUserBOrderAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/202")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isNotFound());
}

@Test
void previewEscapesHtmlTextAfterFix() throws Exception {
    mvc.perform(get("/api/lab/preview")
            .param("note", "<em>synthetic preview</em>")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().string(
            containsString("&lt;em&gt;synthetic preview&lt;/em&gt;")));
}

@Test
void searchTreatsQuoteAsDataAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/search")
            .param("title", "O'Brien test item")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().json("[]"));
}

@Test
void searchCannotReadOtherOwnerDataAfterFix() throws Exception {
    mvc.perform(get("/api/lab/orders/search")
            .param("title", "Beta notebook")
            .with(httpBasic("qa-a", "lab-only-a")))
        .andExpect(status().isOk())
        .andExpect(content().json("[]"));
}
~~~

Đây là **các phương thức test chèn vào class LabBehaviorTest** (không phải file Java độc lập). Những imports và biến **mvc** dùng chung với test class ở mục 14. **Xóa/thay thế các tests cũ kiểm tra hành vi vulnerable**, nếu không hai nhóm assertions sẽ mâu thuẫn sau fix.

### Thứ tự chứng minh

~~~text
VULNERABLE REVISION:
  Test mô tả bug -> có thể PASS
  Security acceptance tests -> FAIL theo kỳ vọng

FIXED REVISION:
  Demo tests mô tả bug -> phải được thay/xóa
  Security acceptance tests -> PASS
  Existing valid functional requests -> PASS
  Semgrep/CodeQL run -> review findings/residuals
  ZAP/manual negative tests -> đúng principal/fixture
~~~

**Không có nghĩa “test pass trước fix” là security gate pass.** Kết luận phải đi từ **expected security policy**, không chỉ màu xanh của JUnit.

### Điểm cần kiểm tra sau sửa

| Điều kiện | Kỳ vọng bản an toàn |
| --- | --- |
| Anonymous gọi GET /orders/101 | 401 |
| qa-a gọi GET /orders/101 | 200, owner=qa-a |
| qa-a gọi GET /orders/202 | 404, không lộ owner=qa-b |
| qa-b gọi GET /orders/202 | 200, owner=qa-b |
| qa-a tìm title Alpha notebook | 200, ID 101 |
| qa-a tìm Beta notebook | 200, mảng rỗng |
| Search với title có dấu nháy | 200, dữ liệu được bind |
| Preview note chứa markup vô hại | Markup được HTML-escaped |
| Database/port/network | Chỉ synthetic local lab |

Mỗi test có thể trở thành **positive fixture hoặc negative fixture** khi thiết kế các custom SAST rules và DAST scripts. Chỉ test đúng những hành vi đã cam kết; không cố “đốt” môi trường bằng các payload phá dữ liệu để tạo bằng chứng.

## 19. Bắt đầu SAST bằng Semgrep: một rule cấu trúc có phạm vi rõ

Mục tiêu đầu tiên không phải “bật hàng nghìn rule”, mà là chứng minh một quy tắc cụ thể có thể tìm lại một **cấu trúc mã nguy hiểm đã biết** và không báo khi cấu trúc ấy được sửa.

Tạo **security/semgrep-lab.yml** trong dự án lab của người học:

~~~yaml
rules:
  - id: lab.spring.jdbc-query-concat
    languages: [java]
    severity: ERROR
    message: "LAB-L1: SQL text is concatenated with user-controlled data"
    metadata:
      category: security
      lab_issue: L1
      cwe: "CWE-89"
    pattern: |
      $JDBC.query(
        "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" + $TITLE + "'",
        $MAPPER
      )
~~~

Đây là **rule cấu trúc rất hẹp phục vụ bài lab**. Nó cố tình match đúng mẫu Java ở L1; không phải quy tắc phát hiện injection tổng quát và không tự chứng minh **title** do HTTP client kiểm soát. Nếu thay query composition thành nhiều biến hoặc wrapper khác, rule này có thể **bỏ sót**, nên cần kết hợp review/dataflow model.

### Chạy trên mã trước khi sửa

~~~bash
semgrep --version
semgrep scan \
  --config ./security/semgrep-lab.yml \
  --json \
  --output semgrep-lab-results.json \
  ./src/main/java
~~~

Kỳ vọng **rule match cấu trúc L1** nếu phiên bản/parser Semgrep đang dùng chấp nhận cách viết pattern tương ứng. Nếu không match, phải kiểm tra **pattern syntax, exact AST, path/config, parser errors và source revision**, rồi tinh chỉnh rule/test; **không chế output giả**.

### Sau khi sửa L1

Chạy lại đúng command và ghi:

- Finding cùng rule đã biến mất vì code không còn phép nối ở SQL sink?
- Hay rule **không được chạy, file bị exclude, parser lỗi**?
- Các endpoint có còn hoạt động đúng qua regression tests?

Một phép so có giá trị chỉ khi **đúng nguồn mã, tool version, ruleset và phạm vi**. “0 findings” sau sửa không đủ nếu scanner chưa thực sự phân tích controller.

### Chuyển từ rule minh họa sang tập quy tắc thực

Trong dự án thực, sử dụng bộ rules được phê duyệt và pin version, xem:

- Ngôn ngữ Java/Spring, thư viện JDBC/ORM/framework thực.
- Rule taint/dataflow phù hợp nếu edition/capabilities hỗ trợ.
- Custom wrappers, parameter binding và sanitizers theo ngữ nghĩa.
- False positives/false negatives qua bộ **positive + negative fixtures**.
- Phân biệt **newly introduced** và **newly detected** nếu thay ruleset.

Không lấy rule có chuỗi literal về **lab_orders** làm Quality Gate của toàn bộ monorepo: nó minh họa AST matching, không đủ coverage cho các sink SQL khác.

## 20. CodeQL: dựng database Java và đọc kết quả tĩnh

CodeQL cần một **database đại diện cho mã đã build/extract**, sau đó chạy query suite phù hợp. Kết quả phụ thuộc **CodeQL CLI version, extractor, build mode, query pack/library** và suite được chọn. Các lệnh dưới đây là **khung hướng dẫn**; phải đối chiếu syntax với CodeQL CLI đã được pin và khả năng sử dụng của tổ chức.

### 20.1. Kiểm tra tool và source revision

~~~bash
codeql version
git rev-parse HEAD
mvn -q -DskipTests package
~~~

Nếu chưa có Git repository cho lab, ghi **mã bản vulnerable/fixed và checksum của source** theo cách được duyệt, không tự điền một commit SHA không tồn tại. Build phải thành công trước khi coi database đủ.

### 20.2. Tạo database

~~~bash
codeql database create codeql-db-lab \
  --language=java-kotlin \
  --command="mvn -q -DskipTests package"
~~~

Trong Java/Maven, một số cấu hình CodeQL có thể hỗ trợ build mode tự động hoặc không cần command theo môi trường, nhưng **bản lab cần ghi rõ cách build/extract thực tế**. Nếu database build báo lỗi, source thiếu hoặc zero files, đánh dấu **INCOMPLETE_SAST_COVERAGE**, không phải 0 findings.

### 20.3. Chạy query suite

Ví dụ với một suite có trong query packs được cài/resolve:

~~~bash
codeql database analyze codeql-db-lab \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=codeql-lab.sarif
~~~

**Tên query suite và cách resolve pack có thể thay đổi theo CodeQL version/bundle**; xác minh suite tồn tại trước khi chạy và dùng version được pin. Một chương trình Java nhỏ **không bắt buộc sẽ được mọi query pack phát hiện đúng ba lỗi L1–L3**. L2 là logic quyền nghiệp vụ thường cần mô hình/test riêng; L3 có thể phụ thuộc rule/response-context model. Việc CodeQL không báo không bác bỏ evidence từ code review và authorization tests.

### 20.4. Đọc SARIF có phương pháp

Trong SARIF, hãy phân biệt:

| Thành phần | Tác dụng |
| --- | --- |
| **ruleId** | Rule/query báo kết quả |
| **locations** | Vị trí code chính được ghi nhận |
| **message** | Giải thích issue |
| **codeFlows/threadFlows** (khi có) | Đường đi source–sink do mô hình tĩnh suy ra |
| **runs/tool** | Tool và cấu hình quét |
| **artifactLocation.uri** | Tệp kết quả tham chiếu |
| **fingerprints/partialFingerprints** (khi có) | Hỗ trợ mapping findings qua lần quét |

Một **codeFlow không phải HTTP trace thực tế** và không chứng minh điểm yếu đã bị attacker khai thác. Trái lại, **không có codeFlow** cũng không tự nói finding sai: có query cấu trúc chỉ báo location.

### Bảng kỳ vọng mang tính học thuật

| Case | Semgrep cấu trúc hẹp | CodeQL ruleset | HTTP test |
| --- | --- | --- | --- |
| L1 SQL concatenation | Có thể match theo rule lab | Có thể báo tùy query/model | Input dấu nháy + review code |
| L2 thiếu owner check | Rule lab không kiểm tra | Không bảo đảm phát hiện business auth | **Hai users + ID ownership** |
| L3 HTML output chưa escape | Rule lab không kiểm tra | Có thể báo nếu model phù hợp | Benign markup + response context |

**Điểm mấu chốt:** xác định **câu hỏi và phạm vi của từng công cụ** trước khi dùng số lượng alerts làm kết quả.

## 21. DAST bằng ZAP: bắt đầu với traffic thật và passive analysis

ZAP sẽ quan sát ứng dụng đang chạy. Với lab này, nên ưu tiên **ZAP Desktop + Proxy/History**, chưa chạy Active Scan đại trà.

### 21.1. Cấu hình trước khi gửi request

1. Mở ứng dụng tại **127.0.0.1:18080**, xác nhận endpoint **/api/lab/ping**.
2. Mở **ZAP Desktop** trong một session dành riêng cho lab.
3. Xác nhận **ZAP proxy listener** trên loopback, ví dụ **127.0.0.1:8080** nếu đúng cấu hình phiên ZAP của bạn.
4. Đặt **Context/include** chỉ chứa **http://127.0.0.1:18080/api/lab/** và loại mọi host/port khác.
5. Không bật Active Scan hoặc Spider toàn Internet; chỉ gửi các request nền từ terminal/browser được cấu hình proxy.
6. Nếu ZAP/curl/browser có **localhost proxy bypass**, kiểm tra cấu hình để request thực sự đi qua proxy.
7. Dùng hai tài khoản test trong hai session/cấu hình riêng khi thử BOLA.
8. Không xuất raw Authorization headers ra báo cáo.

### 21.2. Gửi một request qua proxy

~~~bash
# Chỉ khi ZAP listener thực tế đang ở 127.0.0.1:8080.
# --noproxy "" tránh bypass proxy đối với loopback ở curl.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --user "qa-a:lab-only-a" \
  "http://127.0.0.1:18080/api/lab/orders/101"
~~~

Sau đó trong ZAP:

- Kiểm tra **History/Sites** có đúng host 127.0.0.1 và method GET.
- Xác minh **response có owner=qa-a**, không phải HTML login.
- Đọc **passive scan alerts** nếu được tạo; chúng phản ánh HTTP messages thực đã quan sát.
- Ghi ZAP version/add-on/rules, report ID và phạm vi quét.

Lệnh dùng credential **hư cấu công khai của lab**; không dùng kiểu này với mật khẩu thật. Nếu terminal hoặc proxy không đi được tới loopback, sửa **network/proxy setup**, không thay host bằng production.

### 21.3. Kiểm thử L2 bằng ZAP không chỉ là “quét URL”

ZAP không tự biết đơn **202** thuộc qa-b trừ khi bạn cung cấp ma trận chính sách và fixture. Trong lab:

1. Gửi **GET /orders/202** dưới **qa-b** và lưu response baseline.
2. Chuyển sang principal **qa-a** đã xác minh; giữ nguyên ID **202**.
3. Gửi cùng operation, đối chiếu expected denial và observed body.
4. Xác nhận lỗi từ **quyền sở hữu**, không do CSRF/session/token cũ.
5. Sau fix, verify **404** và dữ liệu B không xuất hiện trong response.

Đây là **manual authorization regression**, không phải thứ có thể coi đã hoàn thành chỉ vì ZAP spider tìm thấy endpoint.

### 21.4. Active scanning có cần thiết ở bài này không?

**Không bắt buộc.** Đủ để dùng **SAST, benign HTTP requests, ZAP passive observations và tests** để nhận diện/sửa ba lỗi trong lab. Nếu giảng viên mở rộng sang active ZAP, phải có **quyền kiểm thử, allowlist, request budget, low concurrency, method exclusions và reset**. Đừng dùng ZAP API Scan packaged script ở chế độ mặc định mà chưa biết nó có thể chạy **Active Scan** sau import.

Trong Docker, **127.0.0.1 bên trong container là loopback của container**, không tự là loopback của host đang chạy Spring Boot. Không mở rộng port binding ra mọi network interface chỉ để scanner kết nối được; dùng mạng lab được kiểm soát hoặc ZAP Desktop như hướng dẫn.

## 22. Lập sổ findings: cùng nguyên nhân gốc, nhiều nguồn chứng cứ

Không nên ghi “Semgrep 1 alert, CodeQL 1 alert, ZAP 1 alert” rồi mặc định có **ba lỗ hổng độc lập**. Các tools có thể quan sát **cùng một root cause** hoặc chỉ thấy các lớp khác nhau. Hãy giữ raw findings và quyết định correlation có lý do.

| ID | Nguồn chứng cứ có thể dùng | Root cause | Triage |
| --- | --- | --- | --- |
| **LAB-L1** | Code review, Semgrep match, CodeQL nếu có | SQL text nối dữ liệu HTTP | Kiểm tra source–sink, cách JDBC bind |
| **LAB-L2** | Hai test identities, HTTP response trong ZAP | Không xét owner khi SELECT bằng ID | So expected/observed theo owner |
| **LAB-L3** | Code review, HTML response với markup vô hại | Không escape ở HTML text context | Kiểm tra cách render sau fix |

**Không tự điền tool-specific rule IDs hoặc đánh dấu Scanner PASS** khi tool chưa chạy. Test integration có thể xác minh một điều kiện rủi ro nhưng không tự tạo CodeQL result hoặc ZAP alert.

### Ví dụ phiếu LAB-L2

~~~yaml
# Schema báo cáo nội bộ minh họa, không phải output native của ZAP.
finding:
  finding_id: "LAB-L2"
  source_revision: "record-actual-commit-or-checksum"
  environment: "local-loopback"
  weakness: "Broken Object Level Authorization"
  code_location:
    file: "src/main/java/lab/training/LabController.java"
    method: "getOrder"
  policy:
    rule: "USER can read only rows where owner == principal"
  test_case:
    principal: "qa-a"
    object_id: 202
    actual_owner: "qa-b"
    expected: "403 or 404, no cross-owner data"
    observed_on_vulnerable_lab: "200, owner=qa-b"
  verdict: "confirmed-on-synthetic-lab"
  fix: "bind owner and id in server-side query"
  expected_retest: "qa-a 404; qa-b 200"
  evidence: "restricted://training-lab/L2-redacted"
~~~

Những trường **observed_on_vulnerable_lab** chỉ là **dự kiến của mã ví dụ**. Người thực hành phải thay bằng output thực của run và ghi tool version, target, timestamp và evidence. Không chép dữ liệu expected vào ô observed để giả là đã kiểm tra.

### Ba câu cần cẩn trọng

- **L1:** lỗi SQL khi có dấu nháy không đồng nghĩa đã đọc/chiếm được database; hãy chứng minh bằng code và parameterization.
- **L2:** 200 chỉ là lỗi phân quyền khi response thực chứa object không được phép theo ownership policy đã xác nhận.
- **L3:** thẻ HTML là bằng chứng thiếu encoding, không có nghĩa JavaScript đã thực thi.

## 23. Tách test input, expected và observed thành các trường riêng

| Case | Input/principal | Expected bảo mật | Bản cố ý lỗi có thể cho gì? | Bản sửa |
| --- | --- | --- | --- | --- |
| F-01 | GET /ping, anonymous | 200 + synthetic health | 200 | 200 |
| F-02 | GET /orders/101, anonymous | 401 | 401 | 401 |
| F-03 | GET /orders/101, qa-a | 200 own record | 200 | 200 |
| S-01 | Search Alpha notebook, qa-a | 200, ID 101 | 200 | 200 |
| S-02 | Search O'Brien test item, qa-a | 200, [] | SQL error | 200, [] |
| A-01 | GET /orders/202, qa-a | Không lộ record B | 200, owner=qa-b | 404 |
| A-02 | GET /orders/202, qa-b | 200, owner=qa-b | 200 | 200 |
| H-01 | Preview markup vô hại, qa-a | Encoded HTML text | Markup nguyên dạng | Escaped text |

**Bản cố ý lỗi có thể cho gì?** chỉ là dự kiến từ mã; không phải kết quả thật được đo khi viết bài. Học viên cần lấy **observed** qua tests/HTTP tại đúng source revision và ghi rõ cả trường hợp chưa chạy.

### Tại sao cần tối thiểu hai owners?

Với một user và một order, bạn không thể phân biệt authentication thành công với authorization đúng. Dataset cố tình có **qa-a và qa-b** cùng những ID riêng để kiểm chứng điều kiện **allow/deny**. Không cần dùng email, số thẻ hay PII thật để làm bài tập BOLA.

## 24. SAST và DAST có mẫu số độ phủ khác nhau

| Bề mặt | SAST phân tích | DAST quan sát | Cần bổ sung |
| --- | --- | --- | --- |
| SQL injection | Query construction và dataflow theo rules | Hành vi API qua HTTP | Code review + JDBC binding test |
| Authorization | Một số pattern/guard theo model | Request với principal/object cụ thể | Ownership matrix |
| HTML encoding | HTML sink/context nếu được hỗ trợ | HTML response, renderer | Output-context regression |
| Session/login | Security source/config | HTTP 401/redirect/header | Identity preflight |
| Phạm vi | Files/modules/languages/rules | URL/method/role/fixture/state | Run manifest |
| Fix verification | Source condition đã sửa | Runtime trên đúng deploy | Commit/deploy mapping |

### “0 alerts” không chứng minh kết quả đủ

~~~text
Maven build: PASS
Semgrep: completed, 1 Java file analyzed
CodeQL: database extraction incomplete
ZAP: target reached; private routes trả 401 vì thiếu credential

Sai:  "0 vulnerabilities; all security checks passed"
Đúng: "INCOMPLETE_SAST + INCOMPLETE_DAST_AUTH"
      "Giữ những findings đã thấy, nhưng không xác nhận toàn bộ sạch"
~~~

Đơn vị **operation × principal × resource ownership** hữu ích hơn raw HTTP request count. Gửi GET /orders/101 mười lần dưới qa-a không thay phép thử qa-a→order 202.

## 25. Gợi ý tích hợp CI/CD theo hai lane

**Lane A — Pull request** chạy compilation, unit/integration tests và SAST đã cấu hình. **Lane B — Lab/release candidate** chạy DAST trên môi trường đã duyệt với dataset và principal được xác minh.

~~~mermaid
flowchart TD
    A["PR hoặc source revision"] --> B["Maven build + tests"]
    B --> C{"Build và tests hoàn tất?"}
    C -->|Không| D["BLOCK: BUILD_OR_TEST_FAILURE"]
    C -->|Có| E["Semgrep / CodeQL approved profile"]
    E --> F{"Required scope + reports đầy đủ?"}
    F -->|Không| G["INCOMPLETE_SAST_COVERAGE"]
    F -->|Có| H["Triage findings + gate"]
    I["Approved isolated lab"] --> J["Seed fixtures, verify auth/port"]
    J --> K{"Valid baseline cases?"}
    K -->|Không| L["INCOMPLETE_DAST_COVERAGE"]
    K -->|Có| M["ZAP passive / scoped tests"]
    M --> N["Evidence + cleanup + DAST gate"]
~~~

### Khung CI cho PR

~~~yaml
# Khung tham khảo, không tự chạy nếu thiếu scripts/CLI và policy.
name: java-sast-lab

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-and-sast:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v4
      - name: Setup JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Build and run regression tests
        run: mvn --batch-mode verify
      - name: Run pinned Semgrep profile
        run: ./ci/security/run-semgrep-pinned.sh
      - name: Verify coverage and policy
        if: always()
        run: ./ci/security/verify-gate.sh
~~~

**run-semgrep-pinned.sh** và **verify-gate.sh** là **scripts giả định** do đội triển khai, không có sẵn từ bài này. Cũng chưa cấu hình CodeQL ở workflow mẫu; nếu cần, dùng action/tích hợp CodeQL chính thức được pin và kiểm tra database coverage. Đừng nói workflow chạy được khi chưa cài tools và scripts.

### Quy tắc khi ứng dụng cố ý chứa lỗi

- **Không cho phép deployment** bản vulnerable như ứng dụng nghiệp vụ.
- Có thể dùng một **teaching baseline** cho mô phỏng rule violations, nhưng không đánh đồng với risk acceptance.
- **Fixed build** phải có regression tests và policy đáp ứng mới được xem là sản phẩm sau lab.
- Scanner error, no report, parser/build failures hoặc role coverage thiếu là **INCOMPLETE**, không phải 0 findings.
- Runner của PR chưa tin cậy không được cấp secrets quyền cao hoặc egress vào mạng riêng.
- Pin tool/actions image version bằng reviewed SHA/digest khi vận hành CI thật.

**if: always()** giúp chạy bước báo cáo sau một số lỗi job, nhưng không bảo đảm cleanup khi runner crash, cancel hoặc timeout. DAST cần TTL fixture/reset job độc lập khi thực thi trên staging chung.

## 26. Run manifest để tái hiện bài lab

~~~yaml
# Schema nội bộ minh họa, không phải file config gốc của tool.
lab_run:
  run_id: "training-run-001"
  lab: "spring-sast-dast-lab"
  source_revision: "actual-commit-or-source-hash-required"
  profile: "deliberately-vulnerable"
  environment:
    host: "127.0.0.1"
    port: 18080
    database: "H2 in-memory"
    fixture_dataset: "synthetic-orders-v1"
    principals: ["qa-a", "qa-b"]

  build:
    jdk: "21"
    tool: "Maven"
    status: "not-run"
  sast:
    semgrep:
      version: "record-actual-version"
      ruleset: "security/semgrep-lab.yml"
      status: "not-run"
      findings: null
    codeql:
      cli_version: "record-actual-version"
      database_status: "not-run"
      query_status: "not-run"
      findings: null
  dast:
    tool: "ZAP Desktop"
    version: "record-actual-version"
    mode: "manual-passive"
    expected_cases: 8
    executed_cases: 0
    valid_baseline_cases: 0
    security_tested_cases: 0
    status: "not-run"
  artifacts:
    sast: "restricted://training-run-001/sast"
    http_evidence: "restricted://training-run-001/http-redacted"
    regression_tests: "restricted://training-run-001/tests"
  gate:
    status: "NOT_EVALUATED"
    reason: "Example manifest; tools not executed"
~~~

Những ID và URLs trong manifest là **placeholder**. Trạng thái **not-run/null** có chủ đích: tài liệu này **không giả mạo một lần quét thật**. Người học phải ghi số liệu từ run thực tế của mình, đúng source SHA, tool versions, ruleset, JDK/build outcome, principal và evidence.

### Khi không có findings

Phải kiểm tra:

1. Source file đã được scanner đọc chưa?
2. Ruleset/query pack có rule phù hợp không?
3. Tool có báo lỗi parse/extract/build/timeout không?
4. ZAP có nhận traffic và role đúng không?
5. Request có đi qua valid baseline hay chỉ nhận 401/404/400?
6. Bộ dữ liệu có còn đúng owner và state không?
7. Bản chạy là vulnerable hay đã sửa?

Khi thiếu bất kỳ bằng chứng bắt buộc nào, dùng **INCOMPLETE** hoặc **NEEDS_INFORMATION**, không gán “no vulnerability” cho toàn dự án.

## 27. Troubleshooting khi dựng lab

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Maven không tải dependencies | Proxy/repository/version không được phép | Kiểm tra repository tin cậy và phiên bản đã pin |
| JDK không tương thích | Java version khác cấu hình | Dùng Java 21 và Maven toolchain phù hợp |
| Cannot resolve Spring imports | Thiếu starter hoặc POM sai | So đúng dependency coordinates và package |
| Build lỗi ở static import test | Sao chép sai dòng import | Đảm bảo mỗi import là Java statement hợp lệ |
| H2 không tạo bảng | schema.sql/data.sql sai path hoặc mode | Xem init logs và application.yml |
| H2 báo syntax ở data.sql | Escaping dấu nháy/SQL sai | Dùng đúng fixture như mục 7 |
| Address already in use | Port 18080 đã bị chiếm | Dừng process lab cũ, không đổi sang public interface |
| Ping không kết nối | Lab chưa chạy hoặc bind sai | Xem server.address và port |
| Private endpoint 401 | Basic auth thiếu/sai | Dùng đúng fixture qa-a hoặc qa-b |
| GET order không có record | H2 reset hoặc ID sai | Kiểm tra seed IDs 101/102/201/202 |
| 200 nhưng owner không mong đợi | Sai fixture/principal hoặc L2 thực | Xác minh auth và ownership |
| Response HTML đã escaped từ trước | Có thể đang chạy bản fixed | Ghi source revision và controller version |
| Semgrep 0 matches | Rule quá hẹp, file không được scan, parser issues | Kiểm tra config/paths/rule tests |
| CodeQL database rỗng | Build không chạy đúng hoặc thiếu source | Xác minh extractor/database/module scope |
| ZAP không có History | Proxy bypass loopback | Kiểm tra listener và curl --noproxy |
| ZAP URL là container localhost | Network namespace khác host | Dùng ZAP Desktop hoặc mạng lab được kiểm soát |
| Scanner hết thời gian | Input/scope lớn hoặc tool lỗi | Giới hạn scope; ghi TIMED_OUT |
| CI gate xanh dù scanner lỗi | Fail-open handling | Kiểm tra completeness trước findings |

### Không sửa lỗi bằng hành động ngoài mục tiêu

- Không mở port **0.0.0.0:18080** chỉ vì container không kết nối được.
- Không tắt Spring Security để biến 401 thành 200.
- Không thay dữ liệu tổng hợp bằng dữ liệu production để “test thật hơn”.
- Không dùng payload phá dữ liệu khi chỉ cần unit test/query review.
- Không xóa findings đang có để Quality Gate xanh.

**Nguyên tắc debug:** cố định **một biến** mỗi lần: đúng toolchain → đúng app → đúng fixture → đúng identity → đúng request → đúng security outcome.

## 28. Bài tập 1 — Xác định source, sink và điều kiện làm phát sinh lỗi

### Đề bài

Cho đoạn mã:

~~~java
@GetMapping("/orders/search")
public List<OrderView> search(@RequestParam String title) {
    return jdbc.query(
        "SELECT id, owner, title, total_cents FROM lab_orders WHERE title='" +
            title + "'",
        ORDER_MAPPER);
}
~~~

Trả lời:

1. Đâu là **source**, đâu là **sink**?
2. Vì sao việc chỉ đổi tên biến **title** không sửa được lỗ hổng?
3. Vì sao chặn riêng dấu nháy bằng một regex không phải remediation tổng quát?
4. Nếu Semgrep cấu trúc hẹp không tìm thấy sau khi chuyển phép nối sang helper, có thể nói lỗi đã sửa không?
5. Viết tiêu chí pass cho một test với tên mặt hàng **O'Brien test item**.

### Đáp án tham khảo

**1.** Source là HTTP query parameter **title**; sink là **JDBC query execution**. Vị trí nguy hiểm là phép nối biến vào SQL string.

**2.** Tên biến không ảnh hưởng semantics; dữ liệu ngoài vẫn điều khiển SQL text.

**3.** Regex có thể bỏ sót ngữ cảnh/dialect/encoding khác và thường phá input hợp lệ. Dùng bind parameters cho **data values**.

**4.** Không. Rule minh họa không theo dataflow qua helper. Phải review code, dùng taint rules phù hợp, giữ tests và đánh giá false negatives.

**5.** Request đã xác thực nhận **200** và **[]** vì item không có trong fixture, **không tạo SQL syntax error**; query phải thực sự dùng binding. Có thể thêm một record mang dấu nháy trong lab để kiểm tra tìm đúng bản ghi, nhưng không thêm dữ liệu production.

## 29. Bài tập 2 — Authorization theo object với hai users

### Đề bài

Ứng dụng có bảng **lab_orders** và chính sách USER chỉ đọc order mình sở hữu:

~~~text
101 -> owner qa-a
202 -> owner qa-b
~~~

Hai request đã được xác thực thành công:

~~~text
GET /api/lab/orders/101 với qa-a => 200, owner=qa-a
GET /api/lab/orders/202 với qa-a => 200, owner=qa-b
~~~

Trả lời:

1. Lỗi nằm ở authentication hay authorization?
2. Vì sao HTTP 200 ở request thứ hai đủ mạnh để nghi ngờ BOLA trong lab này?
3. Có thể sửa bằng cách chỉ ẩn field **owner** khỏi JSON không?
4. Có thể tin một header **X-User: qa-b** do client gửi làm authority không?
5. Viết ma trận tối thiểu để chứng minh bản sửa.

### Đáp án tham khảo

**1.** Authentication đã thành công; vấn đề là **authorization theo object** bị bỏ qua.

**2.** Vì principal qa-a đã được xác minh, resource 202 thuộc qa-b và policy cấm đọc chéo; response chứa dữ liệu B.

**3.** Không. Ẩn field chỉ giảm dữ liệu hiển thị, không ngăn đọc nội dung/chức năng trái quyền.

**4.** Không. Danh tính phải được lấy từ **server-authenticated principal**, không phải client-controlled identity.

**5.** Kiểm tra **qa-a→101 = 200**, **qa-a→202 = 404/403**, **qa-b→202 = 200**, **qa-b→101 = 404/403**, **anonymous→101 = 401**. Kiểm tra body không lộ dữ liệu người khác.

## 30. Bài tập 3 — DAST phản hồi 401, SAST vẫn báo lỗi

### Đề bài

CodeQL hoặc một rule SAST khác cảnh báo SQL concatenation ở **search**. Một run ZAP gửi requests nhưng tất cả các private endpoints trả **401** vì **không có Basic credentials**. Dashboard ZAP có **0 alerts**.

### Câu hỏi

1. SAST finding có bị phủ định bởi ZAP không?
2. Có thể công bố private API đã được kiểm thử bảo mật không?
3. Phải sửa điều gì trước khi dùng DAST để bổ sung bằng chứng?
4. Có cần bật Active Scan để vượt qua 401 không?
5. Kết quả run nên ghi trạng thái nào?

### Đáp án tham khảo

**1.** Không. SAST đọc code; ZAP chưa truy cập được private code path.

**2.** Không. Valid authenticated baselines đang thiếu.

**3.** Xác minh target, sử dụng tài khoản synthetic qa-a/qa-b, bảo đảm mỗi request có principal đúng, theo ma trận fixture.

**4.** Không. Active Scan không thay authentication; có thể gây tải và vẫn chỉ nhận 401.

**5.** **INCOMPLETE_DAST_AUTH/COVERAGE**, giữ SAST finding để triage và chỉ ghi observations đã thực hiện.

## 31. Bài tập 4 — Sửa HTML encoding nhưng vẫn giữ UI đúng

### Đề bài

Với **GET /api/lab/preview?note=...**, bản cố ý lỗi trả HTML chứa **<em>synthetic preview</em>** nguyên dạng. Sau khi đổi sang **HtmlUtils.htmlEscape(note)**:

1. Browser phải hiển thị khác nhau thế nào?
2. Có thể dùng lại HTML text escaping cho dữ liệu chèn vào JavaScript string không?
3. Một header **Content-Security-Policy** có thay được output encoding không?
4. Nếu ZAP không tạo alert cho endpoint này, fix có cần được kiểm tra lại không?
5. Viết regression test tối thiểu.

### Đáp án tham khảo

**1.** Người dùng thấy chuỗi văn bản có dấu nhọn, thay vì một element HTML được render.

**2.** Không. Encoding phải phù hợp **HTML text, HTML attribute, JavaScript, URL hoặc CSS context**; cần tránh nhúng vào JS khi không cần.

**3.** Không. CSP là lớp giảm tác động, không thay thế context-sensitive encoding.

**4.** Có. Tool detection phụ thuộc rule/coverage; source và test vẫn cần xác minh.

**5.** Sử dụng **MockMvc** request có note chứa markup vô hại; assert response HTML chứa **&lt;em&gt;synthetic preview&lt;/em&gt;**, không chứa thẻ markup gốc.

## 32. Bài tập 5 — Đếm độ phủ và đưa quyết định CI đúng

### Đề bài

Nhóm đặt ra **8 kịch bản HTTP bắt buộc** theo bảng mục 23. Kết quả:

~~~text
Maven build                : PASS
Semgrep lab rule           : 1 observation
CodeQL database extraction: FAILED (module not extracted)
ZAP / HTTP attempted cases: 8
Valid test cases           : 6
Security-tested cases     : 4
ZAP alerts                : 0
~~~

### Câu hỏi

1. Tỷ lệ **valid test case coverage** là bao nhiêu?
2. Tỷ lệ **security-tested coverage** là bao nhiêu?
3. Có thể kết luận ứng dụng không có lỗ hổng vì ZAP có 0 alerts không?
4. CodeQL lỗi trích xuất có nên gán thành 0 findings không?
5. Nếu release policy yêu cầu đủ 8 kịch bản và CodeQL, CI nên trả verdict nào?

### Đáp án

**1.** 6/8 = **75%**.

**2.** 4/8 = **50%**.

**3.** Không. Chỉ bốn kịch bản có kiểm thử bảo mật đã hoàn tất và ZAP không đảm bảo tự phát hiện BOLA.

**4.** Không. Ghi **INCOMPLETE_SAST/EXTRACTION_FAILED**.

**5.** **BLOCK/INCOMPLETE** theo policy bắt buộc; cần sửa CodeQL DB, bổ sung HTTP case coverage rồi chạy lại trên đúng source/deploy. Giữ finding đã thấy, không xóa để CI xanh.

### Gợi ý tiêu chí chấm bài

| Tiêu chí | Trọng số gợi ý |
| --- | ---: |
| Dựng được lab local-only, đúng synthetic fixtures và auth | 20% |
| Giải thích đúng source/sink và authorization context | 20% |
| Có evidence reproducible trước/sau fix | 25% |
| Dùng Semgrep/CodeQL/ZAP trong scope, không giả report | 15% |
| CI/gate phân biệt failure, coverage và findings | 10% |
| Dọn lab, bảo vệ credentials/reports, trình bày hạn chế | 10% |

Đây là **rubric tham khảo** cho giảng viên, không thay tiêu chí học phần thực tế. Một bài chưa chạy được scanners vẫn có thể nhận **đánh giá lý thuyết/partial evidence** nhưng không được ghi đầy đủ execution PASS.

## 33. Quy trình bàn giao và dọn môi trường lab

Sau khi hoàn thành:

1. Ghi **source revision** của bản cố ý lỗi và bản đã sửa, không dùng một nhãn chung “latest”.
2. Chạy **mvn test** trên bản sửa; xác minh các security acceptance tests thật sự pass.
3. Ghi kết quả **Semgrep/CodeQL/ZAP** đã chạy, và đánh dấu **not-run/incomplete** cho phần chưa chạy.
4. Lưu **before/after evidence** đã redact; giữ bản gốc nhạy cảm trong kho hạn chế nếu cần và được phép.
5. Đảm bảo không có request tới target ngoài **127.0.0.1:18080**.
6. Dừng tiến trình Spring Boot và ZAP session dành riêng; H2 in-memory sẽ không còn phục vụ dữ liệu sau khi app dừng.
7. Không đưa vulnerability training build vào image registry dành cho release hoặc môi trường public.
8. Không đưa mật khẩu mẫu thành credential thật; không xuất basic auth từ terminal/History.
9. Kiểm tra artifact/logs dự kiến chia sẻ **không chứa secrets, token hoặc PII**.
10. Gửi bảng triage gồm **root cause, evidence, fix, tests, known limitations và coverage**.

### Bàn giao tối thiểu

~~~text
LAB_NAME: spring-sast-dast-lab
REVISION_VULNERABLE: <actual source revision>
REVISION_FIXED: <actual source revision>
ENVIRONMENT: local-only, port 18080
DATASET: synthetic-orders-v1
TEST_IDENTITIES: qa-a, qa-b (test-only)
FIXES: parameter binding; owner check; HTML text escaping
SAST_STATUS: <completed/incomplete/not-run + evidence>
DAST_STATUS: <completed/incomplete/not-run + evidence>
REGRESSION_STATUS: <pass/fail/not-run>
CLEANUP: <confirmed/pending>
LIMITATIONS: <uncovered modules/rules/operations>
~~~

Dấu ngoặc nhọn trong bản mẫu là placeholders cần thay bằng **giá trị đo được**; không phải cú pháp lệnh máy hay yêu cầu mở rộng phạm vi quét.

## 34. Sai lầm thường gặp khi dựng ứng dụng cố ý có lỗi

| Sai lầm | Rủi ro | Cách làm đúng |
| --- | --- | --- |
| Đưa lab cố ý lỗi lên production | Tạo bề mặt tấn công thật | Local-only hoặc staging cô lập, có phê duyệt |
| Bind server vào mọi địa chỉ mạng | Lab bị truy cập từ xa | 127.0.0.1 và egress/network restrictions |
| Dùng database/credential thật | Lộ hoặc thay đổi dữ liệu | H2 in-memory, synthetic fixtures |
| Dùng một account duy nhất | Không chứng minh được BOLA | qa-a/qa-b, owners và resources riêng |
| Bỏ Spring Security để curl nhận 200 | Không kiểm tra đúng authentication | Giữ login, xác minh principal |
| Dùng username do client gửi để quyết định quyền | Client giả danh | Lấy principal từ server authentication |
| Chỉ thêm field owner vào JSON | Chưa chặn truy cập trái quyền | Kiểm tra điều kiện owner/tenant ở data access |
| Nối SQL rồi tự escape một vài ký tự | Có thể vẫn injection | Dùng bind parameters |
| Không biết HTML context | Escape sai loại sink | Output encode đúng text/attribute/JS/URL |
| Dùng payload phá dữ liệu để chứng minh SQLi | Tăng rủi ro không cần thiết | Code review + benign quote test + fix |
| Gọi HTML markup là exploit JavaScript thành công | Vượt bằng chứng | Ghi observation và hypothesis chính xác |
| Kỳ vọng Semgrep rule hẹp tìm mọi injection | False negatives | Review rule contract và test fixtures |
| CodeQL DB build lỗi nhưng report rỗng | False assurance | INCOMPLETE_SAST_COVERAGE |
| ZAP không qua Basic auth | Private API không được kiểm thử | Preflight credentials và valid requests |
| Browser/proxy bỏ qua localhost | ZAP không thấy traffic | Kiểm tra proxy listener/bypass |
| Lộ Authorization qua screenshot | Rò tài khoản | Redaction trước chia sẻ |
| Tính số URLs thay cho coverage theo role | Bỏ sót BOLA | Operation × principal × ownership |
| Giữ test xác nhận hành vi vulnerable sau fix | Test chống lại bản sửa | Đổi sang security acceptance assertions |
| Chỉ so status 200 | Có thể chứa dữ liệu người khác | So body, owner, response contract |
| DAST active mặc định không duyệt | Có thể gây tải/side effects | Passive/manual trước; active theo scope được phép |
| Gắn 0 alerts = hệ thống an toàn | Bỏ qua limitations | Kiểm tra tool status, rules và coverage |
| Commit hard-coded lab password rồi dùng lại ở môi trường thật | Rò credential | Fixture-only; secret store cho môi trường thật |
| Rollback scanner để làm finding biến mất | Che rủi ro | Giữ evidence và root-cause triage |

## 35. Checklist hoàn thành bài lab

**Dựng ứng dụng**

- [ ] Maven POM và Java version phù hợp, build thành công.
- [ ] Có **LabApplication, LabSecurityConfig, LabController** đúng package.
- [ ] App nghe tại **127.0.0.1:18080**, không công khai.
- [ ] H2 in-memory có **schema.sql và data.sql** tổng hợp.
- [ ] Có hai user **qa-a/qa-b** với fixture credentials riêng.
- [ ] /ping public, orders/preview yêu cầu authentication.

**Đọc ba lỗi**

- [ ] L1: xác định **HTTP title → SQL string concat → JDBC sink**.
- [ ] L2: có expected/observed dưới hai principals và hai owner IDs.
- [ ] L3: dùng **benign markup**, không cần script/payload phá dữ liệu.
- [ ] Không gán source evidence là khai thác runtime thành công.
- [ ] Ghi rõ bản cố ý lỗi là **training-only**.

**Xác minh và sửa**

- [ ] SQL dùng bind parameters, không còn nối input vào SQL.
- [ ] Data access có owner/tenant policy phù hợp.
- [ ] HTML output encode đúng context.
- [ ] Test anonymous request, own-order và cross-owner denial.
- [ ] Test input dấu nháy thành data value và preview markup thành text.
- [ ] Thay các demo tests xác nhận hành vi lỗi bằng regression assertions sau fix.
- [ ] Test trên đúng source revision/deploy, không dùng report cũ.

**SAST**

- [ ] Semgrep CLI/rule pack version được ghi rõ.
- [ ] Rule minh họa có positive và negative fixtures.
- [ ] Có evidence file/rule/location, không tự suy TP từ số alerts.
- [ ] CodeQL database/extractor/query suite đã hoàn tất nếu nằm trong scope.
- [ ] Scan thiếu file/module/parser errors không được ghi 0 findings.
- [ ] Có lưu raw results bảo vệ quyền truy cập và review false positives.

**DAST và CI/CD**

- [ ] ZAP chỉ kết nối host loopback đã duyệt.
- [ ] Proxy History chứng minh tool đã quan sát requests.
- [ ] Positive baseline đi qua xác thực và trả đúng fixture.
- [ ] Authorization matrix được kiểm thử dưới đúng user.
- [ ] Không tự coi passive scan là active scan hoặc scan toàn diện.
- [ ] Không có destructive steps hoặc external callbacks.
- [ ] CI gate tách **SCANNER_FAILURE / INCOMPLETE / FINDING / PASS**.
- [ ] Findings và coverage gaps đều có owner/next action.
- [ ] Report có tool versions, source revision, dataset, scope và evidence.
- [ ] Raw HTTP traces/secrets đã được redacted; ứng dụng lab được tắt.

## Ghi nhớ

Một lab DevSecOps hữu ích phải có **mã nguồn, dữ liệu và hành vi kiểm chứng được**, không chỉ có scanner. Trong ví dụ này, **Java/Spring Boot + H2** tạo một hệ thống nhỏ với **SQL concatenation (L1), thiếu object authorization (L2) và thiếu HTML text encoding (L3)**. Các lỗi được dựng **có chủ đích, chỉ trên loopback với tài khoản và record tổng hợp**, rồi sửa bằng **parameter binding, kiểm tra owner và HTML escaping đúng ngữ cảnh**. **Semgrep và CodeQL** giúp phân tích source theo rule/model; **ZAP** quan sát HTTP ở runtime; **tests** định nghĩa expected security behavior. Không công cụ nào một mình chứng minh an toàn tuyệt đối. Hoàn thành bài là khi người học **chỉ ra nguyên nhân gốc, kiểm tra được trước/sau, phân biệt alerts với evidence, báo cáo độ phủ và bảo vệ môi trường kiểm thử**, đồng thời không biến một ứng dụng đào tạo cố ý có lỗi thành rủi ro thật.

## Tài liệu tham khảo và đối chiếu phiên bản

- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/): cấu hình Web/JDBC/SQL initialization và test.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/): SecurityFilterChain, authentication và authorization.
- [Spring JDBC JdbcTemplate](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html): query binding và JDBC access.
- [Semgrep Documentation](https://semgrep.dev/docs/): custom rules, pattern matching, CLI và test.
- [CodeQL Documentation](https://codeql.github.com/docs/): database/extraction, query packs và SARIF results.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/): Proxy, Contexts, passive scanning và automation.
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): các nhóm rủi ro API, trong đó có BOLA.
- [OWASP Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding theo context.

**Tất cả tên dịch vụ, account, mật khẩu lab, ID, request và số liệu trong bài là ví dụ tổng hợp.** Khi người học chạy thực tế, phải sử dụng toolchain được ghim/phê duyệt, xác minh giới hạn network, giữ chứng cứ thật của run và không quét bất kỳ đích nào ngoài quyền cho phép.
