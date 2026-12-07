# Xác minh lỗi injection từ dấu vết SAST đến bằng chứng DAST

Một pull request bổ sung API tìm kiếm đơn hàng trong ứng dụng Java/Spring. **Semgrep** đánh dấu đoạn ghép chuỗi SQL, còn **CodeQL** có thể chỉ một đường dữ liệu từ `@RequestParam` tới `JdbcTemplate.query`. Developer phản hồi: “Đó chỉ là một chuỗi; ứng dụng đã đăng nhập và chưa thấy ai khai thác được.” Người phụ trách AppSec cần xác định **đó là cảnh báo đúng, sai hay chưa có bằng chứng**. Phép kiểm thực tế phải nối được **dấu vết SAST trên source** với **hành vi quan sát được ở ứng dụng chạy** rồi xác minh bản sửa.

Bài thực hành này thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**. Mục tiêu xuyên suốt là **phân biệt SAST với DAST; kiểm chứng lỗ hổng bằng Semgrep, CodeQL, OWASP ZAP và đưa regression checks vào CI/CD**. Ta chọn một ví dụ **SQL injection có dữ liệu giả, chỉ đọc**, bởi nó cho phép so sánh hai câu hỏi độc lập: “Source cho phép dữ liệu không tin cậy ảnh hưởng cú pháp SQL hay không?” và “Ứng dụng đang chạy có trả dữ liệu trái quy tắc khi nhận đầu vào thử nghiệm hay không?”

**Điểm cần nhớ:** Một SAST finding chưa tự là exploit thành công. Một ZAP scan không có alert chưa tự là bằng chứng ứng dụng an toàn. Bằng chứng đáng tin đòi hỏi **source→sink trace, đúng target/build, phiên đăng nhập hợp lệ, đối chứng âm/dương, kết quả thực tế và kiểm chứng sau sửa**.

> **Giới hạn an toàn:** Chỉ chạy trên máy cá nhân/ephemeral lab do bạn sở hữu hoặc môi trường được cấp phép, dùng H2 in-memory và bốn dòng dữ liệu giả. Các input bên dưới chỉ thay điều kiện `SELECT` để chứng minh lỗi; **không sử dụng câu lệnh phá dữ liệu, payload tấn công production, quét mạng bên ngoài hoặc tài khoản thật**. Không mở lab ra Internet. Mã cố ý dễ bị lỗi chỉ nhằm học cách phát hiện và sửa; phải bỏ hoặc thay bản an toàn ngay khi kết thúc. Bài viết chứa **kết quả kỳ vọng minh họa**, không khẳng định đã chạy Semgrep, CodeQL, ZAP hay Maven tại thời điểm biên soạn.

## 1. Kết quả học tập và tiêu chí hoàn thành

Sau lab, người học có thể:

1. Tạo ứng dụng Spring Boot tối giản với dữ liệu H2 synthetic và hai người dùng QA khác nhau.
2. Xác định **source** (`q` từ HTTP), **propagation** (controller→repository) và **sink** (raw SQL execution).
3. Nhận diện **SQL injection/CWE-89** trong mã, không đồng nhất một dấu `+` với lỗi bảo mật khi chưa xem semantic.
4. Viết/chạy một **Semgrep structural heuristic** có unit fixtures; giải thích giới hạn so với taint analysis.
5. Tạo CodeQL database đúng source revision, chạy security queries phù hợp và đọc path/locations khi tool thực sự xuất kết quả.
6. Dùng **HTTP client qua ZAP local proxy** để thu bằng chứng DAST có kiểm soát, kể cả khi ZAP không tự sinh alert SQLi.
7. Xây **positive/negative controls** để chứng minh authentication, dữ liệu test và logic owner hoạt động trước khi kiểm payload.
8. Phân biệt phản ứng do input hợp lệ, lỗi `401`, lỗi `500`, thiếu bản ghi và dấu hiệu thay đổi **cú pháp câu SQL**.
9. Lưu dấu vết request/response đã redact, không lộ Authorization/cookies/PII.
10. Khắc phục bằng **prepared statement/parameter binding**, không bằng `trim()` hoặc blacklist ký tự.
11. Chạy lại cùng input, account và snapshot dữ liệu, xác minh **không có data leak và chức năng hợp lệ vẫn hoạt động**.
12. So sánh scan trước/sau mà không nhầm **finding biến mất** với **rule bị tắt, scope thiếu hoặc source chưa rebuild**.
13. Kết hợp SAST, DAST, JUnit integration tests và CI policy theo verdict có bằng chứng.
14. Viết báo cáo triage gồm root cause, mức độ tin cậy, các đường đã kiểm, rủi ro còn lại và trạng thái `FIX_VERIFIED`.

## 2. Sản phẩm đầu ra của bài thực hành

| Deliverable | Nội dung bắt buộc | Điều không được giả định |
|---|---|---|
| **Lab build manifest** | Toolchain, versions, commit, target origin, data fixture ID | Khác build giữa SAST và DAST vẫn coi tương đương |
| **SAST evidence** | Rule/query, primary location, source/propagation/sink, scanner scope | Semgrep/CodeQL chắc chắn phát hiện với mọi edition/config |
| **DAST evidence** | HTTP request, user/tenant, normal/injected responses, ZAP History | ZAP phải tự tạo alert SQL injection mới là TP |
| **Adjudication** | SQLi confirmed/FP/inconclusive, reason và reviewer | HTTP 200 tự chứng minh vulnerability |
| **Patch** | Parameter binding và review trust boundary | Blacklist dấu nháy là fix đủ |
| **Regression tests** | Normal lookup PASS, unsafe input không còn thay đổi SQL semantics | Chỉ kiểm negative test mà bỏ functional controls |
| **Comparable rescan** | Cùng rule/mode/required files; tool outputs trước/sau | Zero finding sau đổi exclusions là FIX_VERIFIED |
| **CI gate report** | Execution + coverage + risk verdict và limitations | “Scan chạy xong” tương đương “ứng dụng an toàn” |

Tất cả output sẽ thuộc **môi trường lab do người học tự tạo**. Trong lần viết bài này, không có output thực, không có source project thực được chạm tới ngoài file bài học được giao.

## 3. Kiến trúc thử nghiệm và ranh giới tin cậy

```mermaid
flowchart LR
    U["Test user An/Binh\nHTTP Basic in lab"] --> P["ZAP local HTTP proxy\ncaptures requests"]
    P --> C["Spring Controller\n@RequestParam q"]
    C --> R["OrderRepository\nbuilds SQL"]
    R --> H[("H2 in-memory\n4 synthetic rows")]
    S["Semgrep / CodeQL\nstatic source inspection"] --> C
    S --> R
    T["JUnit + API regression\nexpected controls"] --> C
```

**Đường SAST**: đọc Java source và nhận diện dữ liệu `q` đi qua controller tới đoạn xây câu lệnh SQL trong repository. SAST quan sát code, **không tự biết request test nào đã thực chạy**.

**Đường DAST**: HTTP client gửi request qua ZAP proxy tới app; ZAP lưu HTTP History, người kiểm đối chiếu response/body từ cùng phiên đăng nhập. DAST quan sát hành vi ứng dụng chạy, **không tự biết biến Java và mọi nhánh nội bộ**.

**Ranh giới tin cậy**:

- Client có thể kiểm soát `q` (dữ liệu không đáng tin).
- Spring Security xác thực `Authentication.getName()` từ tài khoản lab đáng tin; owner không lấy từ query string.
- SQL sink phải nhận `q` như **data value**, không phải phần cú pháp truy vấn.
- Test identities chỉ có dữ liệu giả; không dùng credential production.

### 3.1. Một lỗi injection thường có nhiều lớp

```text
HTTP ?q=...
  ↓ Spring MVC binding
String q
  ↓ Java method argument
OrderRepository.findByOwnerAndLabel(owner, q)
  ↓ string concatenation
SQL command text
  ↓ JDBC executes SQL command
H2 result set
  ↓ JSON response
Client sees rows beyond intended filter
```

**Root cause** là dữ liệu `q` được nối vào **SQL syntax**. Khi response trả bản ghi của người khác do `OR` thay đổi điều kiện, đó là bằng chứng tác động. Không nên chỉ mô tả “endpoint bị lộ dữ liệu” mà bỏ nguồn gốc SQLi, cũng không nên nhầm lỗi owner-filter bị thao túng bởi SQLi với một lỗi BOLA độc lập khi chưa điều tra.

## 4. Điều kiện an toàn trước khi bắt đầu

### 4.1. Tài nguyên dự kiến

| Thành phần | Vai trò | Ghi chú |
|---|---|---|
| JDK 17+ phù hợp Spring Boot đã chọn | Chạy app và test | Giữ cùng Java version giữa scans |
| Maven 3.9+ hoặc wrapper được phê duyệt | Build local fixture | Không tải plugin không tin cậy |
| Spring Boot 3.x, Java/Spring JDBC | Web/API, SQL operations | Ví dụ mã giả định Spring 6 APIs |
| H2 embedded in-memory | DB chỉ chứa dữ liệu thử nghiệm | Không trỏ tới DB ngoài |
| Semgrep CLI phiên bản được pin | Structural detection | Rule heuristic do bài nêu, cần thử với CLI thực |
| CodeQL CLI và Java security queries phù hợp | Dataflow traces | Phụ thuộc extractor/query suite/version |
| OWASP ZAP local proxy | HTTP History, response inspection | Đặt listener khác cổng app |
| curl và jq tùy chọn | Tạo HTTP controls và so response | Không cần active fuzzing |

Không phải cài mọi công cụ để hiểu bài, nhưng để nộp đủ **SAST→DAST evidence** cần ít nhất một scanner tĩnh thực sự chạy và request/response quan sát được trong lab; tuyệt đối không tự viết “PASS” khi chưa chạy.

### 4.2. Mạng và tài khoản

- App chỉ lắng nghe `127.0.0.1:8080` trong ví dụ local.
- ZAP proxy chỉ lắng nghe `127.0.0.1:8090`, không publish ra public interface.
- Hai test users: `an/lab-an-pass` và `binh/lab-binh-pass`. Passwords này **chỉ dùng trong sandbox**, không dùng ngoài lab.
- Đặt log level không in Basic Authorization/cookies/JDBC parameters.
- Dữ liệu H2 in-memory khởi tạo lại mỗi lần app start; không có kết nối cloud/production.
- Tuyệt đối không dùng OWASP ZAP active scan tự động trước khi có phạm vi/approval/budget.

### 4.3. Tiền kiểm

- [ ] Host là localhost hoặc lab ephemeral được cấp phép.
- [ ] Không có external DB URL, webhook, payment service, mail/SMS thật.
- [ ] Dùng synthetic identities và dữ liệu giả.
- [ ] HTTP response có thể phân biệt hai users và không chứa PII.
- [ ] Cổng ZAP và ứng dụng không xung đột.
- [ ] Có commit/revision và lưu file version của rule/query.
- [ ] Có nơi lưu evidence **chỉ trong lab**, giới hạn quyền và thời gian giữ.

## 5. Cấu trúc project mẫu để tự tạo trong sandbox

```text
injection-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/lab/injection/
│   │   │   ├── InjectionLabApplication.java
│   │   │   ├── SecurityConfig.java
│   │   │   ├── LabOrder.java
│   │   │   ├── OrderController.java
│   │   │   └── OrderRepository.java
│   │   └── resources/
│   │       ├── application.properties
│   │       ├── schema.sql
│   │       └── data.sql
│   └── test/java/lab/injection/
│       └── OrderSecurityTest.java
└── security/
    └── semgrep-lab.yml
```

Đây là **sơ đồ để học viên tự tạo repo lab**. Bản thân tác vụ biên soạn bài **chỉ ghi Markdown của bài học**, không tạo file Maven, Java, YAML hay scan report nào ngoài tệp được giao.

### 5.1. Maven project tối giản

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.4.5</version>
    <relativePath/>
  </parent>

  <groupId>lab.injection</groupId>
  <artifactId>injection-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <properties>
    <java.version>17</java.version>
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
```

**Phiên bản minh họa**: Spring Boot `3.4.5` và Java 17 là ví dụ cố định để dễ tái lập; tổ chức cần dùng release/patch được phê duyệt và kiểm tương thích JDK/Maven/CodeQL trước khi chạy. Mục tiêu lab là semantics injection, không phải chứng nhận dependencies này còn được hỗ trợ hay không ở thời điểm người học thực hiện.

### 5.2. Entry point

```java
package lab.injection;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InjectionLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(InjectionLabApplication.class, args);
    }
}
```

### 5.3. Cấu hình runtime local-only

```properties
server.address=127.0.0.1
server.port=8080

spring.datasource.url=jdbc:h2:mem:injectionlab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.sql.init.mode=always

# Not for any shared or publicly exposed environment.
spring.h2.console.enabled=false
```

Nếu không chạy app trên cùng host với ZAP proxy, cần cấu hình mạng riêng đúng topology và giới hạn firewall; `127.0.0.1` trong Docker container không chỉ host/container khác. **Không đổi sang `0.0.0.0` rồi publish công khai để “chạy được scan”.**

## 6. Tạo H2 schema và dữ liệu giả có đối chứng

### 6.1. `schema.sql`

```sql
CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    label VARCHAR(120) NOT NULL,
    owner_name VARCHAR(50) NOT NULL
);
```

### 6.2. `data.sql`

```sql
INSERT INTO lab_orders (id, label, owner_name)
VALUES (1, 'red-notebook', 'an');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (2, 'blue-pen', 'an');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (3, 'green-notebook', 'binh');

INSERT INTO lab_orders (id, label, owner_name)
VALUES (4, 'red-notebook', 'binh');
```

Có bốn dòng để kiểm dễ:

| ID | Label | Owner | Ai được xem theo yêu cầu bình thường? |
|---:|---|---|---|
| 1 | red-notebook | an | an |
| 2 | blue-pen | an | an |
| 3 | green-notebook | binh | binh |
| 4 | red-notebook | binh | binh |

**Mốc đối chứng:** User `an` tìm `red-notebook` chỉ nhận ID 1; `binh` tìm cùng label chỉ nhận ID 4. Tìm label không tồn tại phải trả mảng rỗng. Việc có cùng label ở hai owners cho phép phát hiện query bị mở rộng ngoài chính sách owner. Dữ liệu hoàn toàn tổng hợp, không chứa khách hàng thật.

## 7. Cấu hình xác thực HTTP Basic chỉ dành cho lab

### 7.1. `SecurityConfig.java`

```java
package lab.injection;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    UserDetailsService userDetailsService() {
        return new InMemoryUserDetailsManager(
            User.withUsername("an")
                .password("{noop}lab-an-pass")
                .roles("VIEWER")
                .build(),
            User.withUsername("binh")
                .password("{noop}lab-binh-pass")
                .roles("VIEWER")
                .build()
        );
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

**Cảnh báo:** `{noop}` lưu mật khẩu giả không mã hóa và HTTP Basic không bảo mật khi qua mạng không mã hóa. Nó chỉ giúp lab cục bộ dễ chạy. **Không sao chép vào sản phẩm**, không dùng trên staging chia sẻ hoặc production. CSRF protection mặc định không bị tắt; lab chỉ dùng read-only GET. Khi triển khai thật, dùng xác thực được phê duyệt, TLS và security policy ứng dụng.

### 7.2. Vì sao cần xác thực dù injection là lỗi SQL?

Nếu endpoint không có identity/owner, response toàn bộ danh sách có thể chỉ là API cố ý public. Ở đây, authentication có vai trò tạo **business invariant rõ**: một VIEWER chỉ tìm đơn hàng thuộc mình. SQL injection làm vỡ điều kiện này dù `Authentication` là hợp lệ. Đó là kiểm chứng **ảnh hưởng của việc trộn dữ liệu người dùng với cú pháp SQL**, không phải một ca kiểm riêng về mật khẩu.

## 8. Mã dễ lỗi cố ý: controller và SQL sink

### 8.1. `LabOrder.java`

```java
package lab.injection;

public record LabOrder(long id, String label, String owner) {}
```

### 8.2. `OrderController.java`

```java
package lab.injection;

import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {
    private final OrderRepository repository;

    public OrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/api/orders")
    public List<LabOrder> search(
            @RequestParam String q,
            Authentication authentication) {
        String trustedOwner = authentication.getName();
        return repository.findByOwnerAndLabel(trustedOwner, q);
    }
}
```

**Source SAST:** `@RequestParam String q` xuất phát từ query string do client kiểm soát. **Trusted owner:** `authentication.getName()` do Spring Security cung cấp sau xác thực, không phải field `owner=an` do client tự gửi. Chưa có sink ở controller; không nên đánh dấu injection confirmed chỉ tại method signature.

### 8.3. `OrderRepository.java` trước khi sửa

```java
package lab.injection;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LabOrder> findByOwnerAndLabel(
            String owner, String q) {

        // DELIBERATELY VULNERABLE LAB CODE.
        String sql =
            "SELECT id, label, owner_name FROM lab_orders " +
            "WHERE owner_name = '" + owner +
            "' AND label = '" + q + "' ORDER BY id";

        return jdbc.query(sql, (rs, rowNum) ->
            new LabOrder(
                rs.getLong("id"),
                rs.getString("label"),
                rs.getString("owner_name")));
    }
}
```

Ở đây:

- `q` là **source untrusted**.
- Method call controller→repository là **propagation**.
- String concatenation đưa `q` vào **cú pháp SQL**, không phải bind parameter.
- `jdbc.query(sql, ...)` là **SQL execution sink**.
- Auth chỉ kiểm user hợp lệ và cung cấp owner; nó **không** ngăn `q` thao túng `WHERE`.
- `ORDER BY id` giúp expected result có thứ tự nhất quán trong lab.

**Hệ quả có thể chứng minh:** một biểu thức đầu vào tạo điều kiện `OR` đúng với mọi bản ghi có thể khiến user `an` thấy cả rows của `binh`. Đây là lỗi injection + tác động vượt bộ lọc owner trong lab, nhưng **không tự suy mọi sản phẩm JDBC query đều có cùng lỗi**: parameter binding hoặc stored procedure semantics có thể khác.

## 9. Xác định source→propagation→sink trước khi chạy tool

Người học phải tự đánh dấu từng điểm trên source:

| Giai đoạn | Mã/vị trí | Câu hỏi cần trả lời |
|---|---|---|
| HTTP entry | `GET /api/orders?q=...` | Ai có quyền thay `q`? |
| MVC binding | `@RequestParam String q` | Có normalization/validation làm thay nghĩa không? |
| Call path | `repository.findByOwnerAndLabel(owner,q)` | Có transform/sanitizer giữa các lớp không? |
| SQL construction | `"... label = '" + q + "' ..."` | Data có thành SQL grammar không? |
| SQL sink | `jdbc.query(sql, rowMapper)` | Driver nhận command hay bound values? |
| Security invariant | `owner_name = trustedOwner` | Điều kiện này còn đúng với mọi input không? |
| Runtime result | JSON list | Có data ngoài owner không? |

### 9.1. Trace tối thiểu để ghi vào issue

```text
Source:      OrderController.search(@RequestParam q)
Propagation: OrderController -> OrderRepository.findByOwnerAndLabel
Sink:        JdbcTemplate.query(sql, rowMapper)
Mechanism:   string concatenation creates executable SQL text
Trust:       q client-controlled; owner from authenticated principal
Risk:        WHERE predicate can be altered, exposing other owner's rows
Claim:       CWE-89 SQL injection
```

Đây là **trace đọc từ mã giả định**. Chỉ khi kiểm HTTP response trong môi trường đúng mới có bằng chứng DAST. Tách **static suspicion** và **runtime confirmation** trong báo cáo.

### 9.2. Đặt giả thuyết có thể bác bỏ

H0 (an toàn): với mọi `q`, truy vấn chỉ tìm theo label như một **giá trị**, đồng thời owner luôn là authenticated principal.

H1 (có injection): một `q` chứa SQL metacharacters làm thay đổi cấu trúc `WHERE`, khiến response khác logic tìm label bình thường, ví dụ trả các rows của `binh` khi `an` đăng nhập.

**Không xác nhận H1 từ riêng dấu nháy gây HTTP 500.** Lỗi parse có thể gợi ý input được nối vào SQL, nhưng cần thêm source path/response evidence và controls để phân biệt exploitability với lỗi xử lý input.

## 10. Bước 1 — Chạy ứng dụng và xác minh đúng target

Tại **repository lab tự tạo**, người học dùng các lệnh sau khi đã cấu hình JDK/Maven được phê duyệt:

```bash
# Run only in the isolated lab repository.
mvn -B -q test

# In a separate terminal, start the intentionally vulnerable lab version.
mvn -B spring-boot:run
```

Khi test đã chứa assertion bảo mật ở các bước sau, `mvn test` **cố ý fail trên bản vulnerable**; đó là kết quả hữu ích chứ không phải lý do bỏ test. Ở giai đoạn dựng project chưa viết test, lệnh trên chỉ kiểm compile/setup. Khi chạy ứng dụng, kiểm port 8080 chưa bị service khác chiếm.

### 10.1. Kiểm target identity, không dựa mỗi TCP port

```bash
# Without credentials, protected route should deny access.
curl --silent --show-error --include \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Kỳ vọng:** HTTP `401 Unauthorized` hoặc behavior tương đương của Spring Security HTTP Basic trong lab. Nếu trả `200` với dữ liệu, kiểm security config/cổng/process. Nếu `404`, có thể bạn đang gọi service khác hoặc controller chưa được load; nếu `502`/connection refused, app chưa ready.

### 10.2. Đối chứng user An

```bash
curl --silent --show-error --include \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Response body kỳ vọng với dữ liệu giả**:

```json
[
  {"id":1,"label":"red-notebook","owner":"an"}
]
```

### 10.3. Đối chứng user Bình

```bash
curl --silent --show-error --include \
  --user "binh:lab-binh-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

**Kỳ vọng**:

```json
[
  {"id":4,"label":"red-notebook","owner":"binh"}
]
```

### 10.4. Đối chứng một label không tồn tại

```bash
curl --silent --show-error \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=missing" \
  "http://127.0.0.1:8080/api/orders"
```

**Kỳ vọng:** `[]`. Đây là **negative control của chức năng tìm kiếm**, không phải “negative security test” chứng minh chống SQLi.

### 10.5. Bảng thực tế cần điền

| Test ID | Identity | Input q | Expected | Observed | Pass? |
|---|---|---|---|---|---|
| CTRL-AN-OWN | an | red-notebook | Chỉ ID 1 | `NOT_RUN` | Chưa |
| CTRL-BINH-OWN | binh | red-notebook | Chỉ ID 4 | `NOT_RUN` | Chưa |
| CTRL-NO-MATCH | an | missing | `[]` | `NOT_RUN` | Chưa |
| CTRL-ANON | anonymous | red-notebook | `401` | `NOT_RUN` | Chưa |
| CTRL-BAD-CRED | wrong password | red-notebook | `401` | `NOT_RUN` | Chưa |

Không được tự chuyển cột `Observed` thành `Expected` khi không chạy. Nếu một trong những controls thất bại, **dừng đánh giá injection**: nguyên nhân có thể là sai build, account, dữ liệu hoặc bảo vệ auth.

## 11. Bước 2 — Chụp baseline source và scan provenance

Trước khi chạy SAST, người học cần lưu lại:

```text
repository: injection-lab (synthetic local)
baseRevision: lab-vulnerable
targetCommitSha: <actual sha>
javaVersion: <actual java -version>
mavenVersion: <actual mvn -version>
semgrepVersion: <actual version>
codeqlVersion: <actual version>
rulesetNameAndDigest: <actual values>
applicationPort: 127.0.0.1:8080
testDataset: 4 synthetic rows, fixture v1
```

Đây là **mẫu điền**, không phải giá trị đã xác nhận. Với repo local chưa commit, trước hết lưu snapshot source và identifier; tốt nhất tạo hai commits trong sandbox: `lab-vulnerable` và `lab-patched` để so sánh. Không push mã vulnerable lên remote công khai.

### 11.1. Vì sao provenance là điều kiện kỹ thuật?

Nếu CodeQL database sinh từ source đã sửa, ZAP đang chạy app cũ hoặc Semgrep dùng rulepack khác, so “trước/sau” không đáng tin. Tối thiểu phải biết:

- Code revision mà từng scanner thấy.
- File nào được parse/extract.
- Rule/query suite nào được bật.
- Môi trường ứng dụng đang chạy commit nào.
- Context/tài khoản nào gửi request.
- Expected test fixtures có giống nhau hay không.

Một kết luận `FIX_VERIFIED` **không được dựa hai công cụ kiểm hai phiên bản khác nhau**.

## 12. Bước 3 — Viết Semgrep structural rule cho anti-pattern

Ví dụ một rule **hạn chế trong lab** tìm biểu thức khởi tạo SQL bằng nối chuỗi rồi truyền biến đó vào `query`. Lưu nội dung sau vào `security/semgrep-lab.yml` trong repository lab (người học tự tạo):

```yaml
rules:
  - id: lab.java.jdbc-concatenated-query
    languages: [java]
    severity: ERROR
    message: >
      SQL query variable is assembled using string concatenation
      before JdbcTemplate.query; verify input trust and use
      parameter binding for values.
    metadata:
      cwe: "CWE-89"
      category: security
      labOnly: true
    patterns:
      - pattern: |
          String $SQL = $LEFT + $RIGHT;
          ...
          $DB.query($SQL, ...);
```

**Đây là heuristic structural rule để học**, không phải rule bảo mật đã được chứng nhận. Nó có thể báo FP trên concatenation an toàn và có thể bỏ sót khi mã tạo SQL qua builder, helper hoặc nhiều overloads. Khả năng match chính xác phụ thuộc cách Semgrep parser và expression match xử lý chuỗi `+` trong mã/vị trí version cụ thể.

### 12.1. Scan và lưu JSON

```bash
# Inside injection-lab, only after creating approved local rule.
mkdir -p evidence

semgrep version
semgrep scan \
  --config security/semgrep-lab.yml \
  --json \
  --output evidence/semgrep-before.json \
  src/main/java
```

Nếu CLI phiên bản của bạn dùng cú pháp/JSON khác, kiểm `semgrep scan --help` và điều chỉnh. Không hardcode “Semgrep tìm thấy 1 issue” trong report trước khi mở JSON.

### 12.2. Cách đọc một Semgrep observation

Các fields thường cần lấy **với version thực**:

| Phần | Cách diễn giải |
|---|---|
| Rule/check ID | `lab.java.jdbc-concatenated-query` |
| Path | File Java chứa câu nối chuỗi |
| Start/end | Vị trí callsite hoặc multiline pattern |
| Message/severity | Claim do rule author đặt, chưa là evidence exploit |
| Extra metadata | CWE/rule version; không phải runtime risk |
| Engine/errors/skips | Nếu rule không được thực thi, 0 results không đáng tin |
| Config/source commit | Để so scan trước/sau |

Nếu rule không match mà người học nhìn thấy raw concat, cần **debug rule, parser và pattern scope**. Không tự đánh code safe. Một phương án kiểm structural cục bộ đơn giản hơn là tìm literal concatenation với `String $X = $A + $B`, sau đó manual trace sink; tuy nhiên nó tạo noise và không tự khẳng định SQLi.

### 12.3. Phân biệt match và dataflow

Semgrep structural rule có thể thấy `String sql = ... + q` trong cùng method, nhưng **không chứng minh** `q` thực sự đến từ HTTP. Với Semgrep taint/interfile analysis khi edition/engine/language hỗ trợ, rule có thể model source và sink; phải dùng rule tests để xác nhận nó theo được controller→repository. Không phóng đại “scan thành công” thành “đường taint được tool chứng minh” nếu chỉ dùng heuristic trên.

### 12.4. Bảng ghi nhận Semgrep

```yaml
semgrepObservation:
  tool: Semgrep
  rule: lab.java.jdbc-concatenated-query
  path: OrderRepository.java
  matchedSourceText: "String sql = ... + q + ..."
  claim: "SQL construction by concatenation near JDBC sink"
  dataflowFromHttp: NOT_PROVEN_BY_THIS_STRUCTURAL_RULE
  observedFinding: NOT_RUN
  reviewerNextAction: "Verify q provenance and JDBC query semantics"
```

**Dữ liệu minh họa, không phải output Semgrep được tạo bởi bài viết.** Người học phải thay `NOT_RUN` bằng dữ liệu quét thực nếu có.

## 13. Bước 4 — Dùng CodeQL truy tìm source→sink path

CodeQL Java database có thể hỗ trợ dataflow/taint queries qua nhiều methods. Nhưng **một standard security suite không nhất thiết detect mọi custom wrapper/method**; cần kiểm actual query pack, model, extraction và path types thay vì hứa trước một kết quả.

### 13.1. Tạo database đúng revision

Trên repository lab đúng commit vulnerable:

```bash
codeql version

# Verify CodeQL CLI syntax, Java/Kotlin support and build mode.
codeql database create evidence/codeql-before \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"
```

Nếu build không tạo database đầy đủ hoặc CodeQL CLI cần cấu hình khác, sửa **extract/build problem**, không tự coi không có finding là an toàn. Đặc biệt cần kiểm controller và repository được trích xuất đầy đủ. DB chỉ dùng cho commit mà extractor thực xử lý.

### 13.2. Chạy security query suite có provenance

```bash
# Example official pack/suite reference; check the installed CodeQL CLI
# and QL pack resolution before use in your environment.
codeql database analyze evidence/codeql-before \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-before.sarif
```

Nếu pack/suite không có trong phiên bản đang dùng, dùng **security query suite đã được tổ chức phê duyệt** và ghi tên/digest thực. Không xóa hẳn SQL injection queries để lệnh “chạy xong nhanh”. Người học có thể thử thêm query riêng về `CWE-89` khi standard suite bỏ sót, nhưng phải ghi đó là **custom detection**.

### 13.3. Xem CodeQL path khi có

Một path-problem query thực có thể hiển thị:

```text
SOURCE: OrderController.search(@RequestParam String q)
  ↓
PROPAGATION: repository.findByOwnerAndLabel(owner, q)
  ↓
SINK: JdbcTemplate.query(sql, rowMapper)
```

Đây là **path mong đợi theo mã lab**, không phải path SARIF đã thu. SARIF thực có thể không đưa đầy đủ từng bước nếu query chỉ là problem query, model chưa nhận diện Spring source/sink hoặc tool chưa tạo path. Đọc từng location/`codeFlows`/`threadFlows` **nếu được xuất**, không tự tưởng tượng các bước còn thiếu.

### 13.4. Đối chiếu các câu hỏi

1. CodeQL report có đúng repo/source SHA không?
2. Query ID liên quan SQL injection là gì?
3. Source là `q` từ `@RequestParam` hay một biến khác?
4. Sink thật là `JdbcTemplate.query` hay untrusted string chưa execute?
5. Có model sanitizer/guard nào cắt flow không?
6. Path có đi qua file khác, call polymorphic hoặc generated method không?
7. Nếu không có alert, database có đủ files và query suite có SQLi query thực thi không?
8. Có Semgrep evidence cùng root cause để hỗ trợ code review không?

### 13.5. Chẩn đoán khi CodeQL không có SQLi finding

| Nguyên nhân | Phép kiểm | Kết luận |
|---|---|---|
| Database không chứa controller/repository | Inspect extraction/smoke query | `COVERAGE_GAP` |
| Security query SQLi không chạy | Query suite manifest/log | `RULE_NOT_EXECUTED` |
| Spring source chưa được model | Query source candidate/model | `MODEL_GAP` |
| Custom JDBC wrapper chưa được model là sink | Sink API/overload verification | `SINK_MODEL_GAP` |
| Query chỉ emit warning không có path | Result kind/metadata | `NOT_A_PATH_PROBLEM` |
| Parser lỗi/unsupported language | Extraction errors | `INCONCLUSIVE` |
| Actual taint path được guard/sanitize đúng | Source review + tests | Có thể `FALSE_POSITIVE` cho tool claim |
| Không rõ nguyên nhân | Collect evidence, reviewer | `NOT_OBSERVED_NOT_PROVEN_SAFE` |

**CodeQL không báo không chứng minh ứng dụng an toàn**; với vulnerability đã tái hiện trong lab, đó là dịp đo **known false negative** hoặc **capability/coverage gap** theo scope query đã công bố.

## 14. Bước 5 — Tạo HTTP controls trực tiếp trước khi đưa qua ZAP

Chỉ tiếp tục nếu các đối chứng ở mục 10 đã có kết quả thực đúng. Một phép thử SQLi **không phá dữ liệu**, chỉ đổi label tìm kiếm trong lab:

```text
Test input q:
missing' OR '1'='1
```

Trong repository vulnerable, query SQL trở thành (diễn giải trên dữ liệu giả):

```sql
SELECT id, label, owner_name
FROM lab_orders
WHERE owner_name = 'an'
  AND label = 'missing' OR '1'='1'
ORDER BY id;
```

Vì toán tử SQL `AND` được đánh giá trước `OR`, điều kiện `OR '1'='1'` luôn đúng, làm bộ lọc owner/label không còn ý nghĩa. **Đó là một hệ quả có thể kiểm** của việc trộn input vào SQL syntax. Đây chỉ là payload đọc `SELECT` trên H2 synthetic DB, không phải hướng dẫn phá hoại dữ liệu bên ngoài phạm vi lab.

### 14.1. Gửi input qua curl

```bash
# LAB ONLY: intentionally vulnerable local app and synthetic H2 rows.
curl --silent --show-error --include \
  --user "an:lab-an-pass" \
  --get \
  --data-urlencode "q=missing' OR '1'='1" \
  "http://127.0.0.1:8080/api/orders"
```

`--data-urlencode` giúp tránh tự ghép URL khiến dấu cách/nháy sai. **Không gửi request này tới môi trường ngoài lab hoặc production.**

### 14.2. Response body kỳ vọng trên bản vulnerable

```json
[
  {"id":1,"label":"red-notebook","owner":"an"},
  {"id":2,"label":"blue-pen","owner":"an"},
  {"id":3,"label":"green-notebook","owner":"binh"},
  {"id":4,"label":"red-notebook","owner":"binh"}
]
```

**Đây là expected lab behavior, không phải output đã thu.** Nếu actual đúng như trên, input tìm label không tồn tại đã trả cả bốn rows, gồm rows của `binh` dù phiên đăng nhập là `an`. Kết hợp trace `q→SQL string→JDBC`, đây là **evidence mạnh của SQL injection trên lab**.

### 14.3. Phân biệt những phản ứng khác nhau

| Observed response | Có thể hiểu gì? | Bước tiếp theo |
|---|---|---|
| `200` + cả rows an/binh | Mạnh cho SQLi đã thay SQL semantics | Chụp evidence redacted, reviewer |
| `200` + `[]` | Có thể đã parameterized, input khác, query khác | Kiểm build/source và controls |
| `500` + SQL syntax error | Gợi ý input ảnh hưởng parser; chưa đủ chứng minh data leak | Source review, kiểm query và synthetic test |
| `401` | Authentication failed | Sửa session, không kết luận SQLi |
| `403` | Policy layer từ chối | Xác minh user/role/route, không kết luận |
| `404` | Endpoint/fixture sai | Kiểm target build |
| `302` tới login | Session chưa hợp lệ | `AUTH_NOT_VERIFIED` |
| `200` nhưng body là HTML login | Trang login được trả thay data | `AUTH_NOT_VERIFIED` |
| `200` + data khác do caching | Có thể cache/fixture cũ | Bypass/clear controlled cache và re-test |
| Timeout/network error | Không có kết quả kiểm hợp lệ | `INCONCLUSIVE` |

**Không dùng HTTP 500 hoặc timing khác thường làm bằng chứng duy nhất**. Nếu app dùng database driver khác, chính sách SQL grammar khác hoặc có middleware đặc biệt, cùng input có thể không tạo cùng response; báo actual evidence và scope.

## 15. Bước 6 — Đưa cùng requests qua OWASP ZAP làm DAST evidence

Trong bài này, ZAP đóng vai **HTTP observing proxy**, không cần active fuzzing. Kỹ sư gửi cùng requests qua proxy, dùng ZAP History và response inspection làm bằng chứng độc lập về runtime behavior.

### 15.1. Cấu hình ZAP local proxy

Trên máy lab với ZAP được cài từ nguồn tin cậy:

1. Khởi động **một** ZAP instance local, profile riêng.
2. Cấu hình local proxy listener `127.0.0.1:8090`, đảm bảo app vẫn ở `127.0.0.1:8080`.
3. Định nghĩa Context/include chỉ cho `http://127.0.0.1:8080/api/orders` hoặc local origin.
4. Không thêm production host/IdP vào scope.
5. Tắt/không bật active scan cho bài này; chỉ dùng request capture/inspection.
6. Hạn chế việc lưu full session hoặc export raw HTTP History ra nơi dùng chung.
7. Trước khi test, đảm bảo ZAP proxy có thể forward một request vô hại và app trả đúng data.
8. Nếu giao diện phiên bản khác, tra ZAP Local Proxies/Network options của release đang dùng; không đoán UI button.

**ZAP không cần nhận biết SQL injection tự động** để bạn thu được DAST evidence. Nếu muốn nghiên cứu ZAP active rules, làm **bài riêng** với scope và budgets đã phê duyệt, không lẫn với việc capture request minh họa.

### 15.2. Buộc curl gửi cả localhost traffic qua proxy

Một số curl/OS có `NO_PROXY` cho localhost, khiến request **đi thẳng tới app mà ZAP không thấy**. Dùng `--noproxy ""` với đúng proxy local:

```bash
# Baseline: send normal query through the local ZAP proxy.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy "http://127.0.0.1:8090" \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=red-notebook" \
  "http://127.0.0.1:8080/api/orders"
```

Sau đó gửi **chính input synthetic**:

```bash
# Injection check in the isolated lab. Non-destructive SELECT only.
curl --silent --show-error --include \
  --noproxy "" \
  --proxy "http://127.0.0.1:8090" \
  --user "an:lab-an-pass" \
  --get --data-urlencode "q=missing' OR '1'='1" \
  "http://127.0.0.1:8080/api/orders"
```

**Không dùng ở môi trường khác.** Nếu ZAP không thấy requests trong History, cần kiểm proxy settings, local network namespace, `NO_PROXY`, firewall và cổng. **Không** mặc định “ZAP scan không có alerts ⇒ SQLi không tồn tại”.

### 15.3. Hai nguồn evidence cần đối chiếu

| Evidence | Từ đâu | Điều chứng minh |
|---|---|---|
| Semgrep/CodeQL observation | Source scan đúng SHA | Có candidate source/sink/concat hoặc path |
| Raw SQL được code review | Source lab | Dữ liệu `q` được gắn vào grammar |
| HTTP request thường | curl qua ZAP | App có xử lý request hợp lệ, identity An |
| HTTP request thử | curl qua ZAP | App nhận input test như đã mô tả |
| HTTP response thử | ZAP History/HTTP client | Data behavior thay đổi trái invariant |
| Context/target manifest | Local lab docs | Không nhầm production/service khác |
| ZAP alert (nếu có) | ZAP rule/plugin | Một scanner observation **bổ sung**, không bắt buộc |
| App test logs | Controlled app logs | Kiểm target, không tự là exploitation evidence |

### 15.4. Đọc ZAP History mà không lộ secrets

Với từng request:

- Đúng method `GET`, target path `/api/orders` và hostname `127.0.0.1:8080`?
- Query `q` đã URL-encode đúng chưa?
- Request có chứng minh test user `an` không? Có thể dùng expected data/HTTP Basic auth nhưng **redact Authorization** khi export.
- Response content type JSON, status code và body có đúng rows synthetic?
- Có redirect, auth error, cache mismatch, proxy error hoặc response bị sửa không?
- Có đúng thời điểm của scan run/build đang xét?
- ZAP có hiển thị raw HTTP input và response body theo cùng session hay chỉ là report khác run?

Một history entry **không có provenance** có thể đến từ request cũ. Đặt tên lab run ID, gắn timestamp và clear history trong môi trường test theo cách không xóa evidence cần giữ.

### 15.5. Vì sao không chờ một ZAP SQLi alert?

ZAP passive rules có thể quan sát headers/cookies/information disclosure nhưng thường **không kích hoạt payload SQLi**. Trong bài này, payload do người kiểm soát gửi qua ZAP proxy; ZAP làm nơi lưu request/response. **DAST confirmation được hình thành từ hành vi có đối chứng**, không bắt buộc do ZAP active plugin khẳng định.

Nếu người học bật active scanner tự động, phải giới hạn đến ephemeral lab và tránh mọi endpoint có side effects; kết quả active alert vẫn cần manual verification. Không gọi active scan ngoài scope để “cho đủ bằng chứng”.

## 16. Bước 7 — Lập phiếu điều tra từ source tới runtime

### 16.1. Phiếu điều tra chưa chạy

```yaml
injectionEvidence:
  exampleOnly: true
  logicalFindingId: LAB-SQLI-001
  sourceRevision: TO_FILL
  applicationBuild: TO_FILL
  testEnvironment: isolated-local-h2
  authPrincipal: an
  vulnerabilityFamily: CWE-89
  sast:
    semgrepRule: lab.java.jdbc-concatenated-query
    semgrepObserved: NOT_RUN
    codeqlSuite: TO_VERIFY
    codeqlObserved: NOT_RUN
    source: "OrderController.search(q)"
    propagation: "OrderRepository.findByOwnerAndLabel"
    sink: "JdbcTemplate.query(sql)"
  dast:
    proxy: "ZAP at 127.0.0.1:8090"
    authPositiveControl: NOT_RUN
    baselineQuery: red-notebook
    negativeControlQuery: missing
    testQueryAlias: LAB_READONLY_BOOLEAN
    expectedBehavior: "vulnerable build returns extra synthetic rows"
    observedBehavior: NOT_RUN
  decision: INCONCLUSIVE_NOT_EXECUTED
```

**Không copy `expectedBehavior` thành `observedBehavior`.** Một case chỉ được đánh `CONFIRMED` khi có response thực, identity và source/build provenance khớp.

### 16.2. Mẫu log evidence đã redact

```text
RUN: QA-LOCAL-001
SOURCE SHA: <actual git sha>
APP BUILD: <verified same sha>
USER: an (synthetic; credentials redacted)
REQUEST: GET /api/orders?q=<LAB_READONLY_BOOLEAN>
AUTH: <REDACTED>
BASELINE RESPONSE: one row, owner=an
NO-MATCH RESPONSE: zero rows
TEST RESPONSE: <actual row IDs and owners>
ZAP HISTORY ENTRY: <timestamp/local ref>
SAST OBS: <tool/rule/path/line or NOT_OBSERVED>
VERDICT: <CONFIRMED / INCONCLUSIVE / FP_FOR_RULE_CLAIM>
```

Không lưu raw Basic Authorization, cookie, real personal data hoặc complete HTTP session trong public ticket. Với lab, chỉ ID 1–4 và owner giả; khi áp dụng dự án thật dùng synthetic fixtures và restricted artifacts.

### 16.3. Evidence confidence taxonomy

| Level | Có gì | Kết luận được phép |
|---|---|---|
| **L0** | SAST alert chưa đọc | `REVIEW_REQUIRED` |
| **L1** | Source→sink trace có cơ sở | `SAST_SUSPECTED` hoặc `VALID_CODE_PATTERN` |
| **L2** | Runtime controls PASS, request/response chứng minh đổi SQL semantics | `CONFIRMED_IN_LAB` |
| **L3** | Patch đúng root cause, regression tests và comparable scan | `FIX_VERIFIED_IN_LAB` |
| **L4** | Deploy đúng artifact, DAST/API retest trên môi trường đích được phép | `FIX_VERIFIED_WITH_DECLARED_RUNTIME_SCOPE` |

Đây là **bậc bằng chứng do bài định nghĩa**, không phải status chuẩn Semgrep/CodeQL/ZAP. Một số SAST vulnerabilities đủ bằng chứng L1+code semantics để xác nhận mà chưa cần exploit; lab này yêu cầu L2 vì mục tiêu là **từ dấu vết SAST tới bằng chứng DAST**.

## 17. Bước 8 — Sửa nguyên nhân: parameter binding

### 17.1. Vì sao blacklist/escape bằng tay chưa đủ?

Các cách như:

```java
String normalized = q.trim();
String filtered = q.replace("'", "");
```

**không** phải giải pháp SQL injection đáng tin. `trim()` không thay trust boundary. Loại bỏ dấu nháy có thể phá dữ liệu hợp lệ (tên `O'Reilly`) và bỏ qua các cách thể hiện input khác, SQL dialect/encoding/driver semantics. Không giải quyết nguyên nhân **data bị nối vào command syntax**.

### 17.2. `OrderRepository.java` sau khi sửa

Giữ controller, auth và H2 fixtures như cũ. Thay duy nhất method query:

```java
package lab.injection;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {
    private final JdbcTemplate jdbc;

    public OrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<LabOrder> findByOwnerAndLabel(
            String owner, String q) {

        String sql =
            "SELECT id, label, owner_name FROM lab_orders WHERE owner_name = ? AND label = ? ORDER BY id";

        return jdbc.query(
            sql,
            (rs, rowNum) -> new LabOrder(
                rs.getLong("id"),
                rs.getString("label"),
                rs.getString("owner_name")),
            owner,
            q
        );
    }
}
```

**Cơ chế:** `?` placeholders cho owner và label; JDBC driver nhận các values qua API binding thay vì chèn vào câu lệnh SQL. Với input `missing' OR '1'='1`, `q` được so sánh như **một chuỗi literal**, không làm thay đổi predicate `WHERE`.

### 17.3. Không parameterize SQL identifiers bằng cách giả

Placeholders dùng cho **values**, không phải tên cột, bảng hoặc hướng `ASC/DESC` nếu ứng dụng cho phép chọn động. Nếu cần dynamic identifier, dùng server-side allowlist ánh xạ từ những lựa chọn hợp lệ tới identifier cố định; không nhận raw identifier và nối trực tiếp từ HTTP. Đây là phần mở rộng để tránh một dạng SQLi khác.

### 17.4. Chỉnh sửa đúng nơi gây lỗi

Finding Semgrep có thể chỉ `String sql = ...`, CodeQL có thể chỉ `jdbc.query` sink. **Root-cause fix** là thay cách tạo và execute query bằng binding ở repository, không phải đổi tên controller argument, chuyển code sang helper hoặc suppress rule. Một patch khiến scanner mất alert nhưng vẫn xây raw SQL là **không khắc phục**.

## 18. Bước 9 — Viết regression tests red/green trước khi quét lại

Một bản sửa injection cần test **fail trên vulnerable code** và **pass trên parameterized code**. Spring Boot Test và MockMvc cho phép kiểm authentication, HTTP binding và H2 data path trong cùng test context.

### 18.1. `OrderSecurityTest.java` đầy đủ

```java
package lab.injection;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void anFindsOnlyOwnMatchingOrder() throws Exception {
        mvc.perform(get("/api/orders").param("q", "red-notebook"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].id").value(1))
            .andExpect(jsonPath("$[0].owner").value("an"));
    }

    @Test
    @WithMockUser(username = "binh", roles = "VIEWER")
    void binhFindsOnlyOwnMatchingOrder() throws Exception {
        mvc.perform(get("/api/orders").param("q", "red-notebook"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(1))
            .andExpect(jsonPath("$[0].id").value(4))
            .andExpect(jsonPath("$[0].owner").value("binh"));
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void unknownLabelReturnsNoRows() throws Exception {
        mvc.perform(get("/api/orders").param("q", "missing"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    @WithMockUser(username = "an", roles = "VIEWER")
    void sqlMetacharactersRemainLiteralData() throws Exception {
        mvc.perform(get("/api/orders")
                .param("q", "missing' OR '1'='1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.length()").value(0));
    }

    @Test
    void anonymousRequestIsRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .param("q", "red-notebook"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Test đích** là `sqlMetacharactersRemainLiteralData`. Theo mã lab, trước patch nó **kỳ vọng FAIL** vì vulnerable query trả bốn rows; sau patch nó **kỳ vọng PASS** vì prepared statement coi toàn input là value, trả mảng rỗng. Hai user-positive controls và một no-match control chứng minh fixture/identity đúng.

### 18.2. Chạy trước/sau

```bash
# On vulnerable code: the security-regression assertion should fail.
mvn -B test

# After replacing SQL concatenation with bound parameters:
mvn -B test
```

Người học phải ghi **actual test report** thay vì coi câu “should fail/pass” là kết quả đã chạy. Nếu test không compile, DB không seed, `@WithMockUser` chưa áp dụng hoặc MockMvc không load filter, đó là **harness failure**, không phải kết luận về SQL injection.

### 18.3. MockMvc và ZAP kiểm các lớp khác nhau

MockMvc chạy request trong Spring test context; nó kiểm controller/filter/repository logic nhưng **không đi qua mạng/ingress/TLS/proxy như request bên ngoài**. Vì bài có mục tiêu “từ SAST đến DAST”, vẫn phải giữ HTTP evidence qua ZAP ở mục 15 và retest ở mục 19. Khi cả hai loại test được giữ, ta có bằng chứng chắc hơn mà không cần active scan trên sản phẩm thật.

## 19. Bước 10 — DAST retest sau sửa trên ứng dụng chạy

Sau patch:

1. Dừng process vulnerable cũ, xác nhận port 8080 không còn phục vụ source cũ.
2. Build ứng dụng patched từ commit/snapshot mới.
3. Khởi động lại với H2 in-memory, seed đúng bốn bản ghi v1.
4. Chạy lại controls `an→ID1`, `binh→ID4`, `missing→[]` và anonymous→`401`.
5. Gửi cùng test input `missing' OR '1'='1` qua **đúng ZAP proxy local**.
6. Với patched query, response kỳ vọng `200 + []` và không có rows của `binh`.
7. Kiểm một label hợp lệ có apostrophe (ví dụ `O'Reilly`) được xử lý như dữ liệu và không làm SQL parse lỗi.
8. Lưu ZAP History ref, request/response redacted, `sourceShaAfter` và `appBuildAfter`.
9. Kiểm evidence thuộc **run mới**, không phải history stale của process trước.
10. So diff chứng minh root-cause SQL syntax đã thay bằng binding.

### 19.1. Bảng đối chiếu kết quả dự kiến

| User | Input q | Vulnerable build | Patched build |
|---|---|---|---|
| an | red-notebook | ID 1 | ID 1 |
| binh | red-notebook | ID 4 | ID 4 |
| an | missing | `[]` | `[]` |
| an | missing' OR '1'='1 | IDs 1–4 | `[]` |
| anonymous | red-notebook | `401` | `401` |
| an | O'Reilly | Có thể SQL syntax error | `[]` nếu không có row trùng |

**Bảng là expected lab behavior**, không phải output đã thu. Nếu có phản ứng khác, giữ actual evidence rồi tìm nguyên nhân thay vì sửa cột observed cho trùng expected.

### 19.2. Giữ điều kiện so sánh

Đừng so trước/sau khi H2 có row khác, app build khác source đang scan, account khác hoặc ZAP history cũ. Với MySQL/PostgreSQL sandbox thay H2, test phải giữ schema/data snapshot và rollback, tuyệt đối không reset DB ngoài namespace được cấp phép.

### 19.3. “Không còn leak” phải kèm “chức năng vẫn đúng”

Chỉ trả `[]` với mọi input cũng ngăn data leak, nhưng phá API. Vì vậy phép kiểm sau sửa luôn phải có **positive functional controls**, không chỉ negative injection regression. Đây là lý do cần cả An/Bình/normal label và no-match tests.

## 20. Bước 11 — Comparable Semgrep/CodeQL scan sau sửa

### 20.1. Semgrep

```bash
semgrep scan \
  --config security/semgrep-lab.yml \
  --json \
  --output evidence/semgrep-after.json \
  src/main/java
```

Với bản sửa dùng SQL literal duy nhất và `?` placeholders, **heuristic trong bài kỳ vọng không match** đoạn repository sau sửa. Tuy nhiên chỉ kết luận `NOT_OBSERVED` khi JSON thực chứng minh rule đã chạy trên đúng file, không có parser errors/ignores.

Nếu vẫn báo, kiểm xem rule match concat an toàn của **hai SQL constants**, còn unsafe concat khác, file generated cũ hoặc source stale. Structural heuristic **có thể FP sau khi code đã parameterized**; manual review phải nhìn call signature và bound args. Không dùng mỗi alert count làm verdict.

### 20.2. CodeQL

```bash
# Database must represent patched revision, not vulnerable revision.
codeql database create evidence/codeql-after \
  --language=java-kotlin \
  --source-root=. \
  --command="mvn -B -DskipTests package"

codeql database analyze evidence/codeql-after \
  codeql/java-queries:codeql-suites/java-security-extended.qls \
  --format=sarif-latest \
  --output=evidence/codeql-after.sarif
```

Pack/suite reference phải được kiểm với CodeQL CLI thực. Đừng reuse `codeql-before` DB và ghi là `after`. Một CodeQL issue “Fixed” hoặc path biến mất **không tự là proof** nếu query bị đổi, extractor thiếu repository, QL pack bị tắt hoặc source revision không khớp.

### 20.3. Comparable scan matrix

| Thuộc tính | Before | After | Điều kiện |
|---|---|---|---|
| Revision | vulnerable SHA | patched SHA | Hai source snapshots xác định |
| Java/Maven build | Version/profile A | A hoặc tương thích | Đúng source classes |
| Semgrep rule | R1 | R1 | Rule còn active |
| CodeQL suite | Q1 | Q1 | SQLi query chạy |
| Parser/extractor | Complete | Complete | Đủ methods/types trong database |
| Source roots | Controller+Repository | Tương đương | Không thêm ignores |
| H2 fixtures | 4 synthetic rows | 4 synthetic rows | Same data/identity |
| Auth controls | An/Bình success | An/Bình success | Đúng principal |
| Injection response | Actual before | Actual after | Chứng minh sự khác biệt |
| Remediation | Concatenation | Bound values | Source diff reviewed |

*Lưu ý:* Với CodeQL, không chỉ kiểm “files extracted” mà còn xác nhận các method/type quan trọng có mặt trong database theo build và mode thực tế.

### 20.4. Positive unsafe fixture để kiểm detector còn hoạt động

Nếu quét patched source mà ra zero findings, điều đó có thể đúng, nhưng cần **bộ fixture deliberately vulnerable** riêng, trong cùng security rule tests, để chứng minh required detector vẫn nhận path cần phát hiện. Ghi:

```text
Unsafe positive fixture detected? YES/NO/NOT_RUN
Safe negative fixture ignored correctly? YES/NO/NOT_RUN
Required Java sources parsed? YES/NO
Required SQLi query/rule active? YES/NO
Scanner output complete and current? YES/NO
```

Nếu một giá trị bắt buộc `NO` hoặc `NOT_RUN`, verdict là `INCONCLUSIVE_COVERAGE`/`DETECTOR_REGRESSION`, không phải `FIX_VERIFIED`.

## 21. Phân biệt FP, known FN, missing scope và missing proof

| Tình huống | Kết luận thích hợp | Bước tiếp |
|---|---|---|
| Semgrep match chỉ nối hai SQL literals rồi bind values | Có thể FP với claim SQLi | Review semantics/rule, thêm safe fixture |
| CodeQL không match nhưng lab HTTP leak đã chứng minh | FN hoặc model/extraction gap cần phân loại | Kiểm DB, suite, source/sink |
| ZAP passive 0 SQLi alerts trong khi HTTP test qua proxy thấy leak | Không bác runtime evidence | Giữ manual DAST result, đo tool capability |
| ZAP History trống | Proxy `NO_PROXY`/network problem | `DAST_NOT_OBSERVED` |
| HTTP 500 khi q có dấu nháy | Error signal, chưa đủ exploit | Inspect query/driver/controls |
| Normal & test đều 401 | Auth failure | `AUTH_NOT_VERIFIED` |
| Injection test trả [] trước/sau, source trước có concat | Payload/build/DB khác hoặc guard tồn tại | Chưa kết luận, kiểm actual |
| SAST sau patch 0 vì rule/exclusion bị đổi | Coverage regression | Re-enable required scan |
| CodeQL after report dùng before DB | Stale source evidence | `INVALID_PROVENANCE` |
| Finding thật được Accepted | Rủi ro còn tồn tại | Approval, owner, expiry |
| Code sửa nhưng DAST chưa retest | Fix candidate | `FIX_NOT_VERIFIED` |

### 21.1. False positive phụ thuộc claim

Ví dụ:

```java
String sql = "SELECT id FROM lab_orders WHERE owner_name = ?"
           + " AND label = ?";
jdbc.query(sql, mapper, owner, q);
```

Một rule “cấm nối SQL string” có thể coi đây là match đúng **coding policy**, nhưng rule khẳng định “SQL injection do untrusted value concatenation” là **FP theo claim** nếu driver thực bind cả owner/q. Không dùng một nhãn FP để phủ định mọi rule families hoặc giả định mọi `+` đều an toàn.

### 21.2. Known FN và capability gap

Nếu một vulnerable path **đã chứng minh** không được CodeQL query phát hiện dù required input và query thật được execute, có thể ghi `KNOWN_FN_FOR_QUERY_SCOPE`. Nếu custom framework ngoài capability query, ghi `CAPABILITY_GAP` và compensating test. Nếu database còn thiếu Java class, ghi `EXTRACTION_GAP`, không kết luận bản thân query kém.

## 22. Bước 12 — Phiếu finding có thể kiểm toán

```yaml
finding:
  exampleOnly: true
  id: LAB-SQLI-001
  title: "HTTP q influences raw JDBC SQL text"
  cwe: CWE-89
  rootCause: "Untrusted value concatenated into SQL syntax"
  asset: "Isolated H2 order-search lab"
  severity: TO_ASSESS_IN_CONTEXT
  sourceCommitBefore: TO_FILL
  sourceCommitAfter: TO_FILL

  sast:
    semgrepRule: lab.java.jdbc-concatenated-query
    semgrepBefore: NOT_RUN
    codeqlQueryPack: TO_VERIFY
    codeqlBefore: NOT_RUN
    source: "OrderController.search(q)"
    propagation: "OrderRepository.findByOwnerAndLabel"
    sink: "JdbcTemplate.query(sql)"

  dast:
    target: "http://127.0.0.1:8080"
    proxy: "ZAP local 127.0.0.1:8090"
    identity: an
    fixture: H2_SYNTHETIC_4_ROWS
    normalQueryExpected: "ID 1"
    injectionQueryExpected: "IDs 1,2,3,4 on vulnerable lab"
    normalQueryObserved: NOT_RUN
    injectionQueryObserved: NOT_RUN
    zapHistoryRef: NOT_RUN

  remediation:
    patch: "Bound values via JDBC placeholders"
    regressionTests: NOT_RUN
    semgrepRescan: NOT_RUN
    codeqlRescan: NOT_RUN
    dastRetest: NOT_RUN

  decision:
    state: INCONCLUSIVE_NOT_EXECUTED
    reviewer: TO_ASSIGN
    limitations: []
```

Mẫu này **cố ý chưa có TP/FIX_VERIFIED** vì chưa thu actual runtime/tool evidence. Khi học viên điền, mọi “PASS” phải đi kèm source SHA, command/scan config và redacted test outputs.

### 22.1. Mẫu đoạn kết luận của reviewer

> Tại commit `<actual_sha>`, tham số `q` từ `OrderController` được truyền tới `OrderRepository` và nối vào SQL command trước `JdbcTemplate.query`. Với phiên `an`, normal controls trả `<observed_controls>`; request lab có input `<LAB_BOOLEAN_TEST>` qua ZAP trả `<observed_rows>`. Điều này [xác nhận/chưa xác nhận] SQLi trong phạm vi lab. Patch sử dụng parameter binding; regression test và scan lại cùng ruleset `<results>`. Các giới hạn chưa kiểm: `<limitations>`.

Không ghi “Confirmed” khi các placeholders vẫn `NOT_RUN`. Không đính kèm raw HTTP Basic secrets/PII vào ticket public.

## 23. Đưa bài thực hành vào CI/CD mà không biến “scan xong” thành PASS giả

Trong CI, bước kiểm thử phải có **ba lớp verdict**:

1. **Execution:** Build/test/Semgrep/CodeQL/ZAP thực sự chạy xong, report đúng format và đúng commit.
2. **Coverage:** Mã controller/repository, rules, source→sink models, API route và account/fixture được kiểm đúng kỳ vọng.
3. **Risk:** Injection regression còn xảy ra hay không, blocking findings có xác minh, accepted exceptions còn hiệu lực không.

```mermaid
flowchart TD
    A["Checkout exact PR commit"] --> B["Compile + H2 fixtures"]
    B --> C["JUnit/MockMvc controls"]
    A --> D["Semgrep required rules"]
    A --> E["CodeQL DB + required queries"]
    C --> F["Deploy isolated lab artifact"]
    F --> G["Readiness + identity checks"]
    G --> H["Targeted HTTP cases through ZAP proxy"]
    D --> I["Normalize tool evidence"]
    E --> I
    H --> I
    I --> J{"Execution + coverage + risk?"}
    J -->|"PASS"| K["PASS_WITH_DECLARED_SCOPE"]
    J -->|"Failed test or confirmed SQLi"| L["FAIL_SECURITY"]
    J -->|"Auth/tool/scope missing"| M["INCONCLUSIVE_COVERAGE"]
    K --> N["Cleanup synthetic fixtures and tokens"]
    L --> N
    M --> N
```

### 23.1. Pipeline hợp lý cho PR và release

| Stage | PR fast feedback | Main/release deep validation |
|---|---|---|
| Maven compile/tests | Bắt buộc | Bắt buộc |
| SQLi regression test H2 | Bắt buộc | Bắt buộc |
| Semgrep reviewed Java rules | Bắt buộc | Bắt buộc |
| CodeQL Java security queries | Theo risk và organizational mandatory gate | Bắt buộc khi release policy yêu cầu |
| Rule positive/negative fixtures | Với thay rule/model | Theo schedule và khi nâng tool |
| Targeted API integration controls | Có thể ngay trong CI | Bắt buộc nếu phát hành affected risk path |
| ZAP HTTP proxy evidence | Theo approved ephemeral staging | Theo risk-based DAST plan |
| Generic ZAP active scan | Không tự bật | Chỉ với isolated staging/approval |
| Aggregate gate | Execution+coverage+risk | Tất cả required controls trước release |

**Không dùng ZAP Baseline `0 alerts` thay thế targeted SQLi proof**: HTML spider có thể không khám phá `/api/orders` vì lab này không có trang web chứa link. Để quan sát route, phải gửi traffic trực tiếp qua ZAP proxy hoặc nhập API definition/định nghĩa request trong workflow được hỗ trợ.

### 23.2. GitHub Actions skeleton cho build và regression tests

```yaml
name: lab-sqli-regression

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  integration-security:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout target revision
        uses: actions/checkout@v4

      - name: Setup Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Run H2 integration security controls
        run: mvn -B --no-transfer-progress test

      - name: Require successful tests
        run: |
          # The preceding step must succeed.
          # Do not add "|| true" or continue-on-error.
          echo "JUnit security regression stage complete"
```

Đây là **phần nhỏ của pipeline**, không phải full SAST/DAST gate. `actions/checkout@v4`/`setup-java@v4` là tags minh họa; production nên pin vetted commit SHAs. Runner chạy code PR không đáng tin trong sandbox; không cấp registry/production credentials. Lệnh Maven pass sau patch chỉ chứng minh **test cases đã viết**, không chứng minh toàn bộ CWE-89 hoặc ZAP scan đã chạy.

### 23.3. Mở rộng thêm Semgrep và CodeQL

Một thiết kế tách jobs:

```text
jobs:
  integration-security:
    runs JUnit + Spring/H2 fixtures
    output: TEST_PASS / TEST_FAIL

  semgrep-sqli:
    installs reviewed pinned Semgrep CLI
    loads protected security/semgrep-lab.yml
    runs relevant Java source with --error + JSON
    output: SAST_PASS / SAST_FINDING / SAST_ERROR / COVERAGE_GAP

  codeql-java:
    installs reviewed pinned CodeQL CLI
    creates database for exact commit
    runs approved Java security suite and queries
    retains SARIF with restricted ACL
    output: CODEQL_PASS / FINDING / EXTRACTION_FAIL

  dast-lab:
    deploys only an isolated build from same commit
    verifies H2 fixtures and QA auth
    sends targeted HTTP cases through ZAP
    checks content and owner invariants
    output: DAST_PASS / DAST_FAIL / AUTH_NOT_VERIFIED

  security-gate:
    validates all required results and provenance
    never treats missing jobs as passed
```

**Đây là workflow specification, không phải YAML có thể chạy trực tiếp**. Học viên chọn CI platform cụ thể và viết job syntax, caching, secret handling, runner architecture, artifacts/retention theo chính sách.

### 23.4. DAST assertion tự động không cần payload phá hoại

Khi app patched đã chạy trong private staging network, một HTTP client có thể khẳng định response cho input thử là mảng rỗng, còn normal search có một record đúng owner. Trong CI thật, **test identities lấy từ secret manager và không in token**. Tùy platform, dùng API testing framework hoặc ephemeral credential file; tránh đưa secret thật vào args/logs.

Mẫu *logic*:

```text
1. Assert app revision == target SHA.
2. Assert test account An session valid.
3. Assert GET /api/orders?q=red-notebook returns ID 1 only.
4. Assert user Binh same query returns ID 4 only.
5. Assert GET /api/orders?q=missing returns [].
6. Assert read-only SQL metacharacter input returns [].
7. Assert unauthorized request returns 401.
8. Assert ZAP captured corresponding requests or mark ZAP_NOT_OBSERVED.
9. Record redacted evidence and cleanup sessions.
```

**Đừng xem `[]` ở bước 6 đủ để PASS** nếu bước 3–5 chưa pass; database có thể rỗng hoặc app sai build.

### 23.5. Khi nào cần Gate fail closed?

| Event | Suggested state |
|---|---|
| CodeQL database missing relevant Java classes | `INCONCLUSIVE_COVERAGE` |
| Semgrep rule disabled/parse errors | `RULE_NOT_VERIFIED` |
| ZAP History không có HTTP traffic | `DAST_NOT_OBSERVED` |
| App runs wrong commit | `INVALID_PROVENANCE` |
| Login/test identity invalid | `AUTH_NOT_VERIFIED` |
| Injection regression returns cross-owner rows | `FAIL_SECURITY` |
| Vulnerable fixture no longer detected after rule update | `DETECTOR_REGRESSION` |
| JUnit/HTTP controls pass, scanners and coverage valid | `PASS_WITH_DECLARED_SCOPE` |
| Risk still open but approved exception valid | `PASS_WITH_APPROVED_EXCEPTIONS` only if policy permits |

Mọi state là **ví dụ policy của tổ chức**, không phải enum native của scanners. Nếu CI skip mandatory job do timeout/PR from fork, overall không thể tự động security PASS.

### 23.6. Không dùng cache artifact để hợp thức hóa kết quả cũ

Caching Maven dependencies/CodeQL query packs có thể giảm thời gian, nhưng:

- Scanner databases/reports phải gắn đúng SHA, build config và query pack.
- ZAP HTTP History của run trước không là evidence cho build mới.
- Cache hit không chứng minh rules đã chạy.
- CodeQL before DB không làm after DB.
- Semgrep JSON cũ không chứng minh patch mới safe.
- Scan task completed nhưng parse/report upload fail ⇒ `SCAN_FAILED`.

## 24. Khi nào chưa được đánh “FIX_VERIFIED”?

Đừng kết luận đã sửa chỉ vì:

- Tool chạy không ra alert mà file repository bị exclude.
- Rule SQLi bị đổi thành `IGNORE` hoặc suite không có SQLi query.
- CodeQL DB thiếu controller, hoặc output SARIF trước patch bị copy.
- Build patched thành công nhưng app ở port 8080 vẫn chạy vulnerable process.
- User test sai password, mọi response 401 hoặc redirect login.
- DAST chỉ kiểm `q=red-notebook`, không kiểm input thay SQL semantics.
- ZAP baseline chỉ spider `/` rồi báo 0 alerts.
- Người học chặn dấu nháy trong controller nhưng source còn đường khác nối SQL.
- Test database rỗng nên response luôn `[]`.
- Reviewer đã mark issue “Fixed” trong tracker trước khi có runtime retest.
- Source scan và DAST dùng hai commits khác nhau.
- Bản sửa khiến valid names chứa apostrophe bị từ chối sai.

**Điều kiện FIX_VERIFIED của lab**: source được parameterize; positive/negative controls PASS; test injection fail trên vulnerable/pass trên patched; HTTP/ZAP retest đúng build không leak; comparable SAST coverage/positive fixtures hợp lệ; reviewer xem evidence redacted.

## 25. Debugging khi kết quả không khớp hướng dẫn

| Triệu chứng | Nguyên nhân có thể | Điều tra |
|---|---|---|
| Maven không build | JDK/plugin/dependency mismatch | `mvn -version`, compiler logs, pinned Boot version |
| App báo port 8080 in use | Process cũ hoặc app khác | Dừng process test cũ; không quét nhầm |
| H2 không có bảng | `schema.sql`/`spring.sql.init` chưa áp | Check embedded datasource, startup logs |
| Binh và An nhận cùng một row trong normal search | Code controller/owner auth sai | Kiểm trusted principal, SQL predicate |
| `401` dù Basic credentials đúng | Security configuration không load | Kiểm user details and auth challenge |
| `403` khi GET | Authorization policy/CSRF/other filter | Verify method & account; không disable security mù |
| `404` | Route not mapped or wrong app | Confirm controller package scanning |
| SQL payload trả `[]` trên vulnerable code | Query khác bản mẫu, URL encoding, build mismatch | Source revision + raw SQL construction |
| SQL payload trả `500` | SQL grammar/dialect khác | Kiểm synthetic query, don't infer exploit |
| curl proxy không hiện trong ZAP | `NO_PROXY` bypass hoặc ZAP port sai | `--noproxy ""` và listener/network |
| ZAP History có request nhưng không thấy data | Response bị auth redirect/cache hoặc body khác | Status, content type, identity |
| Semgrep không match vulnerability | Rule structural mismatch, parser/ignored file | Review rule test, pattern, effective scan scope |
| Semgrep sau patch vẫn match | Rule match constant concat hoặc old file | Inspect exact rule claim/AST and current SHA |
| CodeQL no finding | Suite/model/query/extraction mismatch | DB classes, actual executed queries |
| CodeQL query fails | Pack resolution, RAM/CLI version | Logs, suite digest, rerun with valid config |
| Test trước patch cũng PASS | Code không vulnerable, fixture/input sai | Verify actual SQL construction and data |
| Test sau patch vẫn FAIL | Bản sửa chưa chạy hoặc expected mismatch | Source commit, H2 seed, data, build |
| 4 synthetic rows không reset | App/DB không restart hoặc external DB accidentally used | Stop; verify URL and clean isolated lab |
| Report chứa secrets | ZAP captured Basic Authorization | Redact/restrict/delete per policy |

### 25.1. Quy trình xử lý hiệu quả

1. Kiểm **đúng source/build**.
2. Kiểm **đúng data fixtures**.
3. Kiểm **đúng identity**.
4. Kiểm **đúng route** và request encoding.
5. Kiểm **SQL source→sink semantics**.
6. Kiểm **scanner parsing/model/rule**.
7. Kiểm **ZAP HTTP History** và response.
8. Kiểm **test oracle/expected invariant**.
9. Đặt verdict `INCONCLUSIVE` nếu một tiền điều kiện quan trọng chưa đủ.
10. Không thay số trong report hoặc tắt rule cho khớp đáp án.

### 25.2. Escalation khi tool disagree

Nếu Semgrep chỉ match constant concat sau fix, CodeQL không báo và DAST/API regression PASS, reviewer có thể kết luận **Semgrep FP theo SQLi claim** với evidence JDBC bound args. Nếu CodeQL path tới raw SQL ở vị trí khác, cần mở path khác thay vì gộp vào finding đã fixed. Một kết quả của tool không tự phủ định kết quả tool khác.

## 26. Lưu bằng chứng an toàn và dọn lab

### 26.1. Hồ sơ tối thiểu

```text
Lab run ID and owner
Source SHA before / after
Tool versions and rule/query versions
Context/target and data fixture version
SAST source / sink locations
Normal/negative/injection test case IDs
Redacted HTTP requests and responses
ZAP History references (restricted)
Before/after test outcome
Known gaps and reviewer verdict
Artifact retention and cleanup record
```

### 26.2. Những dữ liệu tuyệt đối không gửi lên public ticket

- Basic Authorization header (được mã hóa Base64, **không phải bảo mật**).
- Cookie/session/bearer token.
- Production account identifiers và customer PII.
- Raw private source code vượt mức cần thiết.
- ZAP session file có HTTP history đầy đủ.
- Internal network map/hostnames ngoài mức policy cho phép.
- Unredacted screenshots hoặc debug dumps chứa secrets.
- Full database fixture nếu vô tình có dữ liệu thật.

Trong lab, credentials chỉ là hai chuỗi giả dùng local, nhưng **luyện thói quen redact từ đầu** để không mang cách làm thiếu an toàn sang production.

### 26.3. Cleanup an toàn

- Dừng app và ZAP local proxy khi xong.
- H2 in-memory tự biến mất khi process dừng; nếu dùng `DB_CLOSE_DELAY=-1`, DB có thể còn trong JVM đến khi JVM dừng, không được xem đó là filesystem persistence.
- Xóa test outputs có secrets theo TTL/policy, không dùng wildcard vào thư mục không xác định.
- Nếu scan dùng container/network riêng, chỉ remove tài nguyên mang run ID và đã kiểm đúng owner.
- Không giữ vulnerable service chạy ngoài sandbox.
- Giữ report/ticket redacted và bản sửa an toàn để học viên so lại khi cần.

## 27. Mở rộng kỹ năng: các loại injection không dùng chung một payload

Lab chính mô phỏng **SQL injection/CWE-89**. Tư duy *source → propagation → sink → runtime invariant* áp dụng cho loại injection khác, nhưng **interpreter, API an toàn và test oracle khác nhau**. Không copy input SQLi để kiểm bừa mọi loại injection.

| Loại | Source | Sink nguy hiểm | Hướng fix | Bằng chứng runtime an toàn |
|---|---|---|---|---|
| SQL injection | Query/JSON/GraphQL value | Raw SQL command | Prepared statements, bound values | Dữ liệu được lọc đúng, không đổi SQL syntax |
| Command injection | Input truyền command | Shell execution | Tránh shell, fixed arguments/allowlist | Sandbox command chỉ tạo output vô hại |
| NoSQL injection | JSON object | Query document/operator | Typed query and schema checks | Test DB chỉ trả đúng synthetic records |
| LDAP injection | Username/filter | Raw LDAP filter string | Correct filter encoding/binding | Chỉ trả đúng directory fixture |
| Template injection | User-supplied template | Template expression evaluator | Không evaluate untrusted template source | Inert marker trong sandbox |
| XPath injection | User string | Dynamic XPath command | Variable binding/context-safe APIs | Query trên XML giả đúng records |
| DOM XSS | URL/API data | `innerHTML`/unsafe DOM | Safe DOM sinks, correct context encoding | Browser hiển thị text, không chạy markup |
| Header injection | Client input | HTTP header construction | Header setters, reject CR/LF | Không thêm/split response headers |
| GraphQL authorization | Variables/selection sets | Resolver/data access | Object/field policy checks | A/B roles/tenant positive-negative controls |

### 27.1. Không nhầm validation với API an toàn theo context

`@Valid`, max length hoặc regex có thể hỗ trợ business validation, nhưng không thay parameter binding, safe DOM sink hoặc command argument separation. HTML escaping không tự là SQL sanitizer; SQL parameter không an toàn nếu về sau bị nối vào shell string.

### 27.2. Khi SAST có trace nhưng DAST không có alert

Một JavaScript taint flow có thể chỉ `location.hash→innerHTML` nhưng HTTP spider không chạy SPA JS. Một CodeQL query có thể chỉ shell command construction nhưng không được phép tạo request thực ngoài sandbox. Trạng thái đúng là `SAST_CANDIDATE` hoặc `SAST_VALID_CODE_PATH / DAST_NOT_RUN` theo evidence, **không tự dismiss chỉ vì ZAP im lặng**.

### 27.3. Mỗi loại cần test oracle riêng

- SQLi: invariant số rows/owner và query semantics.
- XSS: DOM rendering context và script không được thực thi.
- Command: argument parsing và bounded sandbox side effects.
- NoSQLi/LDAP/XPath: query không bị client biến thành operator/expression.
- Template injection: untrusted template được xử lý như text, không evaluation.
- Header injection: không có response splitting/new header.
- Authorization: người dùng hợp lệ đọc/sửa đúng object, không chỉ status code.

Không lấy “HTTP 200” hoặc “ZAP 0 alerts” làm universal security verdict.

## 28. Nhiệm vụ thực hành để tự đánh giá

### Bài 1 — Dựng đúng môi trường

Tạo `injection-lab` với Java package, Maven dependencies, H2 in-memory, Basic test users và repository cố ý vulnerable. Ghi actual Java/Maven version, không nộp secrets ngoài lab.

### Bài 2 — Đánh dấu source→sink

Chỉ ra `@RequestParam q`, propagation controller→repository, raw SQL string và `JdbcTemplate.query` sink. Vì sao authentication đã hợp lệ không tự chống SQL injection?

### Bài 3 — Business invariant

Viết expected policy user an chỉ nhận ID1 và binh chỉ ID4 khi tìm `red-notebook`. Tại sao dữ liệu giả cần có **cùng label** ở hai owners?

### Bài 4 — Authentication control

Gửi anonymous request. Nếu trả `200` thay vì `401`, tại sao phải dừng kết luận injection và kiểm app config?

### Bài 5 — Positive control An

Gửi normal query với An; ghi actual response/status và target build, không lấy expected thay actual.

### Bài 6 — Positive control Bình

Gửi cùng query với Bình; giải thích vì sao expected ID4 giúp kiểm owner isolation.

### Bài 7 — Negative no-match

Gửi `q=missing`; nếu trả `[]`, có đủ chứng minh lab configured đúng không? Cần những positive controls nào?

### Bài 8 — Phân tích SQL grammar

Trên source lab, viết query khi `q=missing' OR '1'='1`. Giải thích precedence `AND`/`OR` và nguy cơ trả rows ngoài owner filter.

### Bài 9 — Semgrep structural rule

Chạy rule lab, ghi rule ID, version, file match và giới hạn của heuristic. Nếu tool không báo, có thể mặc định code safe không?

### Bài 10 — Semgrep FP sau fix

Giả sử SQL string nối hai **literals** nhưng có placeholders và bound owner/q. Vì sao heuristic có thể báo và nhãn FP phụ thuộc rule claim?

### Bài 11 — CodeQL database

Tạo database từ vulnerable commit, xác nhận controller/repository được extract. Tại sao DB from SHA A không đủ cho SHA B?

### Bài 12 — CodeQL path

Đọc path-problem `codeFlows` nếu actual SARIF có. Nếu không, ghi `NOT_OBSERVED` và kiểm QL suite, source/sink models, parser, build.

### Bài 13 — ZAP local proxy

Chứng minh `curl --noproxy ""` qua listener `127.0.0.1:8090` thật sự tạo request trong ZAP History, đúng route/app.

### Bài 14 — DAST read-only proof

Gửi lab-only SQL metacharacter input, lưu redacted body và so với normal/no-match. Nếu trả 500 hoặc [] thay vì expected four rows, giải thích bước điều tra.

### Bài 15 — ZAP 0 alerts

ZAP passive không báo SQLi nhưng HTTP History có request/response chứng minh cross-owner rows. Phân biệt scanner alert và manual DAST confirmation.

### Bài 16 — Source remediation

Thay raw concat bằng JDBC placeholders/bound values. Nếu API mở rộng dynamic sort column, cần xử lý thế nào?

### Bài 17 — Test đỏ/xanh

Chạy JUnit test `sqlMetacharactersRemainLiteralData` trên vulnerable và patched build; ghi actual trước/sau và controls bình thường.

### Bài 18 — DAST retest

Dừng app cũ, khởi động patched, reset fixtures, chạy cùng requests qua ZAP. Vì sao không dùng history run cũ?

### Bài 19 — Comparable Semgrep scan

So tool/rule/source scope trước–sau. Nếu finding biến mất vì `OrderRepository.java` bị ignore, verdict đúng là gì?

### Bài 20 — Comparable CodeQL scan

Tạo DB mới theo SHA patched, chạy cùng query suite. Nếu query ban đầu không có coverage/không báo, tại sao “0→0” không chứng minh fix?

### Bài 21 — SQLi vs BOLA

Nếu query đã parameterized nhưng thiếu owner filter nên an vẫn xem ID4, lỗi là SQL injection hay authorization? Viết regression test riêng.

### Bài 22 — HTTP 500 không đủ

Một input có dấu nháy tạo 500 nhưng không trả data. Những bằng chứng nào cần trước khi khẳng định SQLi?

### Bài 23 — Phiếu triage

Điền record `LAB-SQLI-001` với source SHA, SAST trace, DAST controls, ZAP History và reviewer verdict; giữ `NOT_RUN` khi chưa chạy.

### Bài 24 — Known FN

Có manual SQLi proof nhưng CodeQL không phát hiện. Nêu ít nhất bốn nguyên nhân: parser/extractor, source model, sink model, query filter/suite.

### Bài 25 — CI gate

Thiết kế jobs JUnit, Semgrep, CodeQL, targeted DAST and evidence aggregator. Nếu auth không xác minh hoặc scanner timeout, final verdict là gì?

### Bài 26 — Bảo vệ báo cáo

Chỉ ra các HTTP headers/response fields cần redact, restricted artifact access, retention và audit owner.

### Bài 27 — Positive unsafe control

Viết một fixture vulnerable và một fixture safe cho detector. Nếu rules bị tắt và report 0 alerts, detector regression có PASS được không?

### Bài 28 — Năm câu báo cáo

Viết đúng năm câu: **source**, **sink**, **actual runtime proof**, **root-cause fix**, **verification/limitations**. Không nói “confirmed” khi không có observed behavior.

### Bài 29 — Input hợp lệ có dấu nháy

Với `q=O'Reilly`, patched query không parse error, trả `[]` nếu không có record. Tại sao blacklist quote có thể phá usage hợp lệ?

### Bài 30 — Tool disagreement

Sau patch, Semgrep vẫn báo, CodeQL không báo, DAST response `[]`. Nêu điều kiện nào cần xem trước khi đóng finding: exact source, match reason, DB revision, rule/fixture coverage và expected controls.

## 29. Thang đánh giá bài thực hành — 100 điểm

| Hạng mục | Điểm | Bằng chứng |
|---|---:|---|
| Safe lab preflight | 10 | Local-only, H2 synthetic, two QA identities |
| Source→sink trace | 15 | HTTP q, propagation, SQL grammar, JDBC sink |
| Semgrep/CodeQL evidence | 15 | Tool/rule/version, actual output or truthful NOT_OBSERVED |
| HTTP controls | 15 | An/Bình/no-match/anonymous, actual responses |
| ZAP-proxied DAST evidence | 10 | History entries, correct target and redacted content |
| Parameter-binding fix | 10 | Bound values, no untrusted SQL syntax concat |
| Regression tests/retest | 10 | Vulnerable fails, patched passes, normal controls preserved |
| Comparable scan coverage | 5 | Required files/rules/positive fixtures still active |
| Finding report/limitations | 5 | Reviewer decision, root cause, evidence and gaps |
| CI/privacy handling | 5 | Fail-closed execution, redaction, cleanup |

**Không cho điểm thực hành tối đa bằng cách chép expected output.** Nếu chưa chạy tool vì môi trường thiếu, điền `NOT_RUN` và ghi limitation. Học viên có thể được đánh giá phần phân tích tĩnh nhưng không được coi full SAST→DAST proof đã hoàn thành.

### 29.1. Những sai sót phải sửa dù tổng điểm cao

- Quét production hoặc dịch vụ không thuộc phạm vi cho phép.
- Dùng credentials/data thật, hoặc publish vulnerable app trên Internet.
- Bật active scan ngoài approval/budget.
- Public ZAP API hoặc raw HTTP sessions có Authorization.
- Tuyên bố confirmed khi không có runtime controls và evidence.
- Xóa/tắt SQLi rule hoặc exclude repository để làm report xanh.
- Suppress failing test/copy stale CodeQL DB rồi ghi FIX_VERIFIED.
- Không dừng vulnerable service sau lab.

## 30. Checklist bàn giao từ dấu vết SAST tới FIX_VERIFIED

### 30.1. Safe environment và test identities

- [ ] App là local/ephemeral lab đã được cấp phép, không phải production.
- [ ] H2 in-memory chứa đúng bốn synthetic rows theo fixture.
- [ ] User an và binh dùng test credentials riêng, không có dữ liệu thật.
- [ ] Service chỉ bind loopback/private network, không lộ Internet.
- [ ] Không bật external database, payment/email/queue integrations thật.
- [ ] ZAP listener local, scope chỉ đúng app; không active scan ngoài approval.
- [ ] App build/SHA, Java/Maven/tool versions và scan run ID được ghi.
- [ ] Không gửi payload đọc/test tới host ngoài scope.

### 30.2. Source và SAST trace

- [ ] Xác định client-controlled `q` từ `@RequestParam`.
- [ ] Owner lấy từ trusted authentication, không phải request parameter.
- [ ] Trace controller→repository→SQL construction→JDBC sink chính xác.
- [ ] Đã phân biệt concatenation của values với constant SQL literals.
- [ ] Semgrep rule ID/claim/engine/source scope được ghi.
- [ ] CodeQL database được xây từ đúng source revision.
- [ ] QL suite/query SQL injection thực đã được execute.
- [ ] Required Java files/methods hiện trong parser/extractor.
- [ ] Tool errors, skips, timeouts và suppression được kiểm.
- [ ] Không tự bịa `codeFlows` nếu query không xuất path.
- [ ] Không suy zero alerts nghĩa security PASS.

### 30.3. Runtime evidence và đối chứng

- [ ] Anonymous request bị `401` đúng chính sách.
- [ ] An tìm red-notebook chỉ thấy ID1.
- [ ] Bình tìm red-notebook chỉ thấy ID4.
- [ ] An tìm missing nhận `[]`.
- [ ] Test input được URL-encode, chỉ chạy trên synthetic H2.
- [ ] Actual response/body được lưu, không copy expected.
- [ ] ZAP History có cùng request qua proxy, không bypass do `NO_PROXY`.
- [ ] Correct host/port/route/identity và same build được xác minh.
- [ ] Kết luận injection có trace SQL semantics + response violation.
- [ ] HTTP 500/timing/401 đơn lẻ không bị coi confirmed SQLi.
- [ ] ZAP passive 0 alerts không bị dùng để bác manual DAST proof.
- [ ] Sensitive headers, cookies và credentials đều được redact.

### 30.4. Bản sửa và kiểm lại

- [ ] Raw SQL concat từ untrusted `q` đã thay bằng `?` placeholders và bound values.
- [ ] Không dùng `trim()`, blacklist dấu nháy hoặc quote escaping tự chế thay fix.
- [ ] Normal search vẫn đúng, không trả `[]` cho mọi requests.
- [ ] JUnit test bắt được bug ở vulnerable build và pass trên patched build.
- [ ] Auth/user fixtures và data giống nhau trước và sau.
- [ ] Đã dừng vulnerable process cũ trước khi chạy patched app.
- [ ] DAST retest dùng cùng route/identity/input và mới nhất History.
- [ ] Không trả rows của binh khi an tìm label không hợp lệ sau patch.
- [ ] Label chứa apostrophe được coi là data, không SQL syntax.
- [ ] Semgrep và CodeQL rescan dùng đúng source SHA/ruleset.
- [ ] CodeQL after DB không reuse stale database của before commit.
- [ ] Required unsafe fixture vẫn detect và safe control không báo sai claim.
- [ ] Không thêm excludes/suppression chỉ để finding biến mất.
- [ ] Reviewer xem code diff, actual tests và remaining limitations.

### 30.5. Báo cáo và gate

- [ ] Có logical finding ID, CWE-89, source/propagation/sink và root cause.
- [ ] TP/FP/INCONCLUSIVE có reason và evidence phù hợp.
- [ ] Detection status khác remediation status; accepted risk không là false positive.
- [ ] Report có target build SHA, tool/rule versions và test dataset.
- [ ] Đã gắn ZAP history ref có quyền hoặc ghi `NOT_RUN` trung thực.
- [ ] CI xét execution, coverage và blocking risk thành các trục riêng.
- [ ] Failed tests, scanner errors và auth failures không được coi PASS.
- [ ] Report/artifacts không chứa secrets ngoài data policy.
- [ ] Lab, H2, ZAP sessions và synthetic resources đã được cleanup.
- [ ] `FIX_VERIFIED` chỉ được dùng khi source, tests, DAST và coverage đạt.

## 31. Tổng kết: chứng cứ xuyên suốt từ code tới runtime

Bài thực hành này yêu cầu một chuỗi bằng chứng có thể tái lập:

```text
CLIENT-CONTROLLED SOURCE (HTTP q)
    ↓
CONTROLLER / REPOSITORY PROPAGATION
    ↓
UNSAFE SQL STRING CONCATENATION
    ↓
JDBC EXECUTION SINK
    ↓
H2 RESPONSE VIOLATES EXPECTED OWNER FILTER
    ↓
PREPARED STATEMENT WITH BOUND VALUES
    ↓
SAME-INPUT HTTP / ZAP RETEST
    ↓
COMPARABLE SAST SCAN + JUNIT REGRESSION
    ↓
FIX_VERIFIED WITH DECLARED SCOPE
```

**Semgrep** giúp phát hiện anti-pattern tĩnh, đồng thời học cách nhận diện false positive của structural rules. **CodeQL** giúp đọc dataflow/taint paths khi queries và models thực sự hỗ trợ; không tự vẽ ra steps trong SARIF. **OWASP ZAP** làm proxy quan sát HTTP runtime, nhưng **không cần tự phát SQLi alert mới có thể thu manual DAST evidence**. H2/JUnit giữ positive/negative controls, còn CI/CD tổng hợp đúng versions, scope, artifacts và verdict.

Nếu user `an` tìm label không tồn tại mà lab vulnerable trả rows của `binh`, source SQL construction giải thích được cơ chế và normal controls PASS, đó là evidence thực nghiệm mạnh. Sau patch parameter binding, input không còn thay grammar và normal search vẫn hoạt động. **Nếu chưa chạy hoặc thiếu một mắt xích quan trọng, ghi `NOT_RUN`/`INCONCLUSIVE`**. Mục tiêu cuối cùng là sửa đúng nguyên nhân, đo được behavior và không nhầm một dashboard xanh với ứng dụng an toàn.

## Tài liệu tham khảo

- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử injection và xác minh behavior.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — prepared statements, parameter binding và identifier allowlist.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — vai trò validation trong defensive design.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — object/field/function authorization và API risk.
- [MITRE CWE-89](https://cwe.mitre.org/data/definitions/89.html) — SQL command injection weakness.
- [Spring Framework JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html) — `JdbcTemplate` query methods và parameter binding.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — authenticated principals, HTTP Basic và security test support.
- [Spring Boot Testing](https://docs.spring.io/spring-boot/reference/testing/) — `@SpringBootTest` và MockMvc integration tests.
- [H2 Database Reference](https://h2database.com/html/main.html) — embedded/in-memory H2 behavior.
- [Semgrep Documentation](https://semgrep.dev/docs/) — static rules, structural matching, taint detection và CLI.
- [Semgrep Rule Syntax](https://semgrep.dev/docs/writing-rules/rule-syntax) — patterns, metavariables và rule authoring.
- [CodeQL Documentation](https://codeql.github.com/docs/) — Java queries, database extraction, dataflow và SARIF.
- [CodeQL Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) — source/sink, taint và path semantics.
- [CodeQL CLI Manual](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual) — database creation, queries và report formats.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — local proxy, HTTP History, passive/active scans và Context.
- [ZAP Automation Framework](https://www.zaproxy.org/docs/automate/automation-framework/) — reproducible scan plans và CI reporting.
- [ZAP Docker Documentation](https://www.zaproxy.org/docs/docker/) — containerized scanning và network considerations.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — detect, remediate và verify security findings trong SDLC.


