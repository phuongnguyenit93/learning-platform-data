# Khắc phục một lỗi, bổ sung kiểm thử hồi quy và quét lại

Một công cụ SAST báo nguy cơ **SQL injection** ở đoạn mã Java dùng `JdbcTemplate`. Developer thay chuỗi SQL bằng câu truy vấn có tham số, chạy lại unit test và thấy kết quả xanh. Đã có thể đóng finding chưa? **Chưa chắc.** Nếu kiểm thử chỉ dùng input hợp lệ, bản vá có thể vô tình sửa một lỗi chức năng nhưng chưa chứng minh dữ liệu từ request không thay đổi cú pháp SQL. Nếu scanner lần sau không báo vì một thư mục bị exclude, việc “không còn alert” cũng không phải bằng chứng lỗi đã sửa.

Bài thực hành **“Khắc phục một lỗi, bổ sung kiểm thử hồi quy và quét lại”** thuộc chương **Bài thực hành** của module **DEVSECOPS_SAST_DAST**. Bài dùng một tình huống SQL injection đơn giản, có thể tái hiện bằng dữ liệu giả trong ứng dụng **Spring Boot + JdbcTemplate + H2**, để thực hiện trọn vòng đời:

**Phát hiện → xác minh → tái hiện bằng kiểm thử thất bại → sửa nguyên nhân → thêm hồi quy → chạy lại SAST/DAST → đối chiếu bằng chứng → quyết định đóng finding.**

Chúng ta sẽ dùng:

- **Semgrep:** một quy tắc heuristic tại chỗ để nhận diện SQL được nối chuỗi trực tiếp ở điểm gọi `JdbcTemplate.query`.
- **CodeQL:** phân tích đường dữ liệu từ HTTP input đến database sink khi query/model hỗ trợ; đồng thời kiểm tra sức khỏe quá trình trích xuất mã nguồn.
- **JUnit 5 + Spring MockMvc:** bộ kiểm thử hồi quy có **đối chứng dương, âm và lỗi thiết lập**, được dùng làm bằng chứng chính cho ví dụ.
- **OWASP ZAP:** kiểm tra DAST thụ động trên ứng dụng lab đang chạy; báo cáo những gì thực sự quan sát, **không tuyên bố ZAP Baseline chứng minh hết SQL injection**.
- **CI/CD:** liên kết test, scanner health, findings, retest và evidence vào một quality gate có thể kiểm toán.

**Sau bài học, bạn có thể:**

1. Đọc finding SAST mà không tự coi severity/confidence là lỗ hổng đã xác nhận.
2. Tạo một **lab có dữ liệu giả và phạm vi kiểm thử hợp lệ**.
3. Chứng minh trường hợp SQL injection trong chính lab bằng một kiểm thử **red**.
4. Nhận diện root cause là nối dữ liệu ngoài tin cậy vào cú pháp SQL.
5. Sửa đúng bằng **parameter binding**, không dùng blacklist hoặc escaping thủ công.
6. Xây dựng kiểm thử hồi quy gồm input hợp lệ, input có ý nghĩa về cú pháp SQL, đầu vào thiếu và phiên bản ứng dụng.
7. Quét lại với Semgrep và CodeQL, so sánh cả **target/rule/query coverage**, không chỉ số findings.
8. Thực hiện ZAP Baseline/passive smoke trên staging/lab được phép và hiểu giới hạn của nó.
9. Định nghĩa các tiêu chí **FIX_CANDIDATE**, **FIXED_VERIFIED**, **SCAN_INCOMPLETE** và **REOPEN**.
10. Nộp báo cáo với bằng chứng trước–sau, scan provenance, trường hợp false positive và các rủi ro chưa đo.

> **Phạm vi an toàn:** Chỉ thử với ứng dụng mẫu, database H2 trong bộ nhớ và những sản phẩm đã được cấp phép kiểm thử. Chuỗi input dùng để minh họa SQL injection **chỉ được gửi qua MockMvc tới lab**. Không dùng ví dụ để truy vấn cơ sở dữ liệu thật hoặc hệ thống của bên thứ ba; không chạy active ZAP scan trên production. Các lệnh dưới đây là hướng dẫn cho người học, **không phải xác nhận rằng môi trường đã chạy hoặc scanners đã trả kết quả**.

## 1. Bài toán và tiêu chí hoàn thành

**User story:** API tìm sản phẩm theo tên đang xây câu SQL bằng cách nối chuỗi. Một người dùng có thể truyền giá trị chứa các ký tự cú pháp SQL và làm thay đổi điều kiện truy vấn. Đội phải sửa nguyên nhân, chứng minh kết quả bằng kiểm thử hồi quy và quét lại, đồng thời giữ một báo cáo phù hợp CI/CD.

### Đầu vào

- Một ứng dụng Spring Boot lab có API `GET /api/products?name=...`.
- Database H2 chứa hai sản phẩm giả `ALPHA` và `BETA`.
- Mã truy vấn lỗi trong `ProductRepository`.
- Bộ test JUnit/MockMvc để xác minh hành vi thực.
- Ruleset Semgrep local, CodeQL CLI/query suite nếu môi trường có sẵn.
- ZAP container hoặc ZAP instance được duyệt để kiểm tra thụ động.
- Một template finding/evidence ledger để so sánh trước và sau sửa.

### Đầu ra mong đợi

| Đầu ra | Evidence bắt buộc |
|---|---|
| Baseline xác nhận lỗi | Test case chạy **FAIL trước sửa** trên database giả, lý do rõ |
| Phân tích root cause | Chỉ ra dữ liệu từ `@RequestParam` đi vào SQL syntax |
| Bản vá | Truy vấn dùng placeholder và bind parameter |
| Regression suite | Positive/negative/invalid-input cases chạy **PASS sau sửa** |
| SAST retest | Semgrep/CodeQL chạy trên commit mới, đủ file/rule/query coverage |
| DAST smoke | ZAP nhìn thấy ứng dụng đang chạy, passive report restricted, ghi đúng giới hạn |
| Security decision | `FIXED_VERIFIED` chỉ khi evidence/health hợp lệ |
| Audit trail | Before/after commit/digest, tool versions, test IDs, owner, thời điểm |

**Không được coi là hoàn thành** nếu chỉ sửa code mà không kiểm thử, chỉ thấy CI xanh nhưng test không chạy, hoặc chỉ dựa vào báo cáo ZAP Baseline không có SQLi alerts.

## 2. Luồng thực hành tổng thể: red → green → rescan → review

```mermaid
flowchart TD
    A["Lab và dữ liệu H2 giả"] --> B["Khoanh một lỗi SQL injection"]
    B --> C["Viết test mô tả invariant"]
    C --> D["Chạy baseline: test FAIL đúng kỳ vọng"]
    D --> E["Đọc source–sink và scanner evidence"]
    E --> F["Sửa bằng parameter binding"]
    F --> G["Chạy lại regression: PASS"]
    G --> H["Semgrep + CodeQL rescan"]
    H --> I["ZAP passive smoke theo scope"]
    I --> J{"Build/coverage/report đều hợp lệ?"}
    J -->|Không| K["SCAN_INCOMPLETE / REOPEN"]
    J -->|Có| L["Triage findings và kiểm residual risks"]
    L --> M{"Invariant đã được xác minh?"}
    M -->|Chưa| N["NEEDS_VERIFICATION"]
    M -->|Rồi| O["FIXED_VERIFIED + lưu evidence"]
```

### Vì sao phải test thất bại **trước** khi sửa?

Nếu một test chỉ được viết **sau patch** và luôn pass, nó có thể không đủ nhạy để phát hiện lại lỗi cũ. Một bằng chứng red→green cho thấy **cùng một test** phân biệt được phiên bản sai và phiên bản đúng, với fixture và expected behavior không đổi.

**Nhưng red→green chưa đủ một mình:** nếu test pass vì route không còn reachable hoặc dữ liệu không được seed, ta vẫn có thể có false confidence. Vì thế bài dùng thêm **ALLOW control** và kiểm tra health.

## 3. Giới hạn môi trường và sự cho phép

Bài chọn một API **đọc dữ liệu** để tránh tác động nghiệp vụ. Nó không cần quét tài khoản thật, không cần production database, không cần gửi active scan đến dịch vụ chung.

| Tài sản | Trong phạm vi | Ngoài phạm vi |
|---|---|---|
| Source | Lab Spring Boot tự tạo hoặc repo được duyệt | Repository khác |
| Database | H2 memory với `ALPHA`/`BETA` | Database khách hàng |
| Test runner | JUnit/MockMvc trên máy developer hoặc CI sandbox | Không phải HTTP test trực tiếp production |
| API | `/api/products` trong lab đã xác minh origin | Các endpoints ngoài lab |
| Semgrep/CodeQL | Chỉ đúng source snapshot và rules/query suite có phép | Tự tải code/secrets ngoài quyền |
| ZAP | Baseline/passive scan staging/lab có scope | Active attack vào production |
| Evidence | Sanitized summary + raw artifacts restricted | Raw cookies, PII hoặc keys trong PR công khai |

### Safety invariant

> Dù test FAIL hay PASS, không có dữ liệu ngoài `products` fixture bị đọc/đổi, không có request rời approved origin, không làm lộ secrets, và mỗi lần chạy có thể lặp lại từ cùng input.

Nếu môi trường không giữ được điều kiện đó, **dừng ở source/test-harness analysis** và ghi blocker. Không tăng phạm vi quét để “đủ bằng chứng” bằng mọi giá.

## 4. Công cụ và những giả định cần nói rõ

Để bám thực hành, bài giả định người học có:

- **JDK 17 hoặc bản JDK phù hợp với Spring Boot đã pin** trong lab.
- Spring Boot với dependencies Web, JDBC, H2, Starter Test; Maven Wrapper `mvnw`.
- Maven build và JUnit 5.
- Semgrep CLI từ nguồn đã duyệt, với một rule YAML cục bộ.
- CodeQL CLI/bundle được duyệt nếu thực hành phần nâng cao.
- Docker/ZAP hoặc instance ZAP có quyền vào lab nếu muốn thực hành DAST.
- Quyền đọc báo cáo scanner ở nơi restricted.
- Một staging/lab origin và tài khoản/quyền kiểm thử hợp lệ.

**Không khẳng định một phiên bản công cụ là “mới nhất”**. Ghi `java -version`, `./mvnw -version`, `semgrep --version`, `codeql version` và ZAP image digest khi chạy thật. Bài không tải hoặc nâng công cụ tự động.

### Lưu ý về tính chạy được

Các file Java/SQL/YAML sau là **một lab project minh họa tương đối đầy đủ**, không phải phần chỉnh sửa trực tiếp vào workspace của người dùng. Bạn phải tạo một **project lab riêng** bằng template Spring Boot đang được tổ chức hỗ trợ, thêm dependencies dưới đây và đặt đúng file. Chỉ sao chép mã trong môi trường được phép; **không đưa seed data, H2 hoặc repository lỗi sang production**.

## 5. Cấu trúc project lab

```text
product-security-lab/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/wrapper/...                 # files do project scaffold tạo
├── src/main/java/lab/
│   ├── LabApplication.java
│   ├── Product.java
│   ├── ProductRepository.java
│   └── ProductController.java
├── src/main/resources/
│   ├── application.properties
│   ├── schema.sql
│   ├── data.sql
│   └── static/index.html
├── src/test/java/lab/
│   └── ProductQuerySecurityIT.java
└── rules/
    └── sql-concat.yaml
```

**Điểm quan trọng:** tất cả file trên chỉ là cấu trúc **trong bài học** để người học tự tạo project mới. Worker viết tài liệu này **không tạo hay sửa** bất kỳ file lab nào trong repository được giao.

### Dependency ở `pom.xml`

Giả sử project đã có `spring-boot-starter-parent` theo version đã duyệt và Java compiler configuration tương thích. Trong `<dependencies>` cần các mục:

```xml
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
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

Các dependency versions do Spring Boot BOM của project đã pin quản lý. Đây là **mảnh `pom.xml`**, không phải tệp pom hoàn chỉnh; dùng project scaffold Maven được chọn trong tổ chức, không suy project thật đã có những dependencies này.

## 6. Cấu hình lab chỉ dùng bộ nhớ

Trong project **chuyên dụng cho thực hành**, tạo `src/main/resources/application.properties`:

```properties
# CHỈ DÙNG TRONG LAB H2, không copy vào production config.
server.address=127.0.0.1
server.port=8080

spring.datasource.url=jdbc:h2:mem:product_lab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=
spring.sql.init.mode=always

# Không bật debug SQL logging có thể chứa input nhạy cảm.
spring.jpa.show-sql=false
```

**Giới hạn:** `server.address=127.0.0.1` chỉ cho phép truy cập loopback từ máy chạy. Nếu dùng Docker container làm ZAP scanner riêng, container có thể không gọi được loopback host; đừng “sửa” bằng cách bind `0.0.0.0` trên mạng chia sẻ. Dùng một **isolated Docker network** được kiểm soát hoặc một ZAP desktop proxy cục bộ với scope rõ.

### Dữ liệu seed ở `schema.sql`

```sql
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

### Dữ liệu seed ở `data.sql`

```sql
INSERT INTO products (id, name) VALUES (1, 'ALPHA');
INSERT INTO products (id, name) VALUES (2, 'BETA');
```

**Toàn bộ dữ liệu giả.** Dữ liệu trong bộ nhớ sẽ được khởi tạo lại khi ứng dụng lab khởi động. Bài này không yêu cầu user identities/tenants vì tập trung vào **một SQL injection**; đừng suy từ đây rằng authorization/BOLA đã được kiểm.

## 7. Ứng dụng Spring Boot tối thiểu

`src/main/java/lab/LabApplication.java`:

```java
package lab;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }
}
```

`src/main/java/lab/Product.java`:

```java
package lab;

public record Product(long id, String name) {}
```

`src/main/java/lab/ProductController.java`:

```java
package lab;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/products")
public class ProductController {
    private final ProductRepository repository;

    public ProductController(ProductRepository repository) {
        this.repository = repository;
    }

    @GetMapping
    public List<Product> findByName(@RequestParam String name) {
        return repository.findByName(name);
    }
}
```

### Một đường dẫn để ZAP spider có thể nhìn thấy API

Với API-only project, ZAP traditional spider không nhất thiết tìm được `/api/products` nếu chỉ xuất phát từ `/`. Trong lab, `src/main/resources/static/index.html` có một link **đọc dữ liệu**:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Product Security Lab</title></head>
<body>
  <main>
    <h1>Isolated product lab</h1>
    <a href="/api/products?name=ALPHA">Tìm sản phẩm ALPHA</a>
  </main>
</body>
</html>
```

Link phục vụ **discovery**, không chứng minh ZAP đã chạy SQL injection checks. Đừng thêm link logout/delete/payment thật để “tăng coverage”.

## 8. Phiên bản có lỗi: nối dữ liệu request vào chuỗi SQL

`src/main/java/lab/ProductRepository.java` — **PHIÊN BẢN CỐ Ý CÓ LỖI, CHỈ DÙNG TRONG LAB**:

```java
package lab;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {
    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> findByName(String name) {
        return jdbc.query(
            "SELECT id, name FROM products WHERE name = '" + name +
            "' ORDER BY id",
            (rs, rowNum) ->
                new Product(rs.getLong("id"), rs.getString("name"))
        );
    }
}
```

### Đường đi của dữ liệu

```mermaid
flowchart LR
    A["HTTP ?name=..."] --> B["Controller @RequestParam"]
    B --> C["ProductRepository.findByName"]
    C --> D["Java string concatenation"]
    D --> E["JdbcTemplate.query SQL string"]
    E --> F["H2 SQL parser"]
```

**Ranh giới tin cậy bị vi phạm:** giá trị từ HTTP query parameter được nối trực tiếp vào **cú pháp SQL**. Bất kể tên biến `name` hay đối tượng chứa dữ liệu có ý định vô hại, server không thể mặc định input là cú pháp SQL tin cậy.

### Tại sao đây là lỗi thiết kế?

Trong ngôn ngữ SQL, dấu quote/boolean operators có ý nghĩa cú pháp. Nếu giá trị ngoài tin cậy được ghép vào câu lệnh, giá trị đó có thể biến từ **dữ liệu cần so sánh** thành **một phần câu lệnh**.

Mục tiêu sửa: giữ phần SQL **cố định**, truyền `name` như **bind parameter** tách biệt.

## 9. Viết security invariant trước khi kiểm thử

**Invariant của lab:**

> `GET /api/products?name=X` chỉ trả sản phẩm có tên **bằng chính xác chuỗi X**, không để input X thay đổi predicate SQL. Input không hợp lệ/không khớp trả danh sách rỗng hoặc lỗi validation theo contract, không trả những sản phẩm không được yêu cầu.

Ba nhóm test:

| Mã | Input | Expected |
|---|---|---|
| `LAB-ALLOW-01` | `ALPHA` | Đúng một sản phẩm ALPHA |
| `LAB-ALLOW-02` | `BETA` | Đúng một sản phẩm BETA |
| `LAB-NEG-01` | `missing' OR '1'='1` | Danh sách rỗng, không tiết lộ ALPHA/BETA |
| `LAB-NEG-02` | `O'Neil` | Danh sách rỗng, không trả 500 do SQL syntax |
| `LAB-FAIL-01` | Thiếu tham số `name` | HTTP 400 do Spring request validation |
| `LAB-HEALTH-01` | Kiểm app context và seed fixture | Ứng dụng sẵn, đủ hai rows |

Đây là **input chỉ dùng cho H2 lab trong bộ kiểm thử**, không phải hướng dẫn tấn công cơ sở dữ liệu ngoài quyền. **Không lấy row IDs/names thực** hoặc thử query trên người dùng thật.

### Vì sao `LAB-NEG-01` chứng minh điều gì đó?

Trên repository lỗi, chuỗi ghép vào SQL có thể khiến điều kiện `WHERE` đúng với nhiều hàng, làm test thất bại. Trên repository đã sửa, chuỗi đó **là một giá trị nguyên vẹn để so sánh**, nên không khớp hai sản phẩm giả.

Nó chứng minh **invariant ở code path đã test**, không chứng minh mọi query/endpoint trong ứng dụng đều không có SQL injection.

## 10. JUnit/MockMvc: test phải đỏ với bản lỗi

`src/test/java/lab/ProductQuerySecurityIT.java`:

```java
package lab;

import static org.hamcrest.Matchers.hasSize;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ProductQuerySecurityIT {
    @Autowired
    MockMvc mvc;

    @Test
    void allowExactNameAlpha() throws Exception {
        mvc.perform(get("/api/products").param("name", "ALPHA"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(1)))
           .andExpect(jsonPath("$[0].name").value("ALPHA"));
    }

    @Test
    void allowExactNameBeta() throws Exception {
        mvc.perform(get("/api/products").param("name", "BETA"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(1)))
           .andExpect(jsonPath("$[0].name").value("BETA"));
    }

    @Test
    void inputCannotChangeSqlPredicate() throws Exception {
        // LAB ONLY: chỉ chạy qua MockMvc với H2 memory fixture.
        mvc.perform(get("/api/products")
             .param("name", "missing' OR '1'='1"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(0)));
    }

    @Test
    void apostropheIsHandledAsData() throws Exception {
        mvc.perform(get("/api/products").param("name", "O'Neil"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$", hasSize(0)));
    }

    @Test
    void missingNameIsRejected() throws Exception {
        mvc.perform(get("/api/products"))
           .andExpect(status().isBadRequest());
    }
}
```

### Hành vi cần thấy **trước sửa**

- `allowExactNameAlpha` / `Beta` dự kiến PASS.
- `inputCannotChangeSqlPredicate` dự kiến **FAIL** vì kết quả có các row ngoài yêu cầu.
- `apostropheIsHandledAsData` có thể **FAIL** do SQL syntax exception/HTTP 5xx.
- `missingNameIsRejected` dự kiến PASS khi `@RequestParam` là bắt buộc.

**Không gán số “expected failure count” cứng** vì behavior error của framework/H2 có thể khác theo version. Quan trọng là có bằng chứng **ít nhất test bảo mật bắt được hành vi sai**, test health/normal input vẫn đúng, và mọi failure được đọc chứ không nuốt.

### Chạy trong project Maven lab

```bash
# Linux/macOS trên project lab đã tạo Maven Wrapper:
./mvnw -B -Dtest=ProductQuerySecurityIT test

# Windows PowerShell có thể dùng:
# .\mvnw.cmd -B -Dtest=ProductQuerySecurityIT test
```

**Không đưa `-DskipTests` vào bước này.** Test fail trước sửa là bằng chứng mong đợi ở giai đoạn baseline; không vì CI đỏ mà bỏ test.

## 11. Bằng chứng baseline: FAIL đúng lý do hay FAIL vì môi trường?

Một test đỏ có thể đỏ vì nhiều nguyên nhân khác nhau: H2 chưa seed, app không start, classpath lỗi, matcher sai, hoặc lỗ hổng thật. Cần phân loại trước khi khẳng định finding.

### Checklist phân biệt

| Quan sát | Điều nó chứng minh | Điều phải làm |
|---|---|---|
| `ALPHA` trả đúng một row | Controller/DB fixture hoạt động | Giữ làm ALLOW control |
| Input đặc biệt trả nhiều row | Dấu hiệu predicate bị thay đổi | So SQL construction và fixture |
| Input quote làm HTTP 500 | Query parser có thể bị vỡ vì giá trị | Xem source, không tự gọi SQLi confirmed chỉ từ 500 |
| Mọi test trả 500 | Lab setup fail | Sửa môi trường trước triage |
| Không tìm thấy test class | Maven test discovery không chạy | Sửa cấu hình build/test runner |
| Test chạy với profile khác | Có thể dùng DB không đúng | **Dừng**, xác minh H2-only |
| Test return 404 | Route/Controller không loaded | Không gọi security PASS/FAIL |
| Test chỉ chạy một số cases | Coverage không đủ | Check logs và expected test IDs |

### Đo “red đúng”

1. Xác nhận database chỉ có `ALPHA/BETA`.
2. Xác nhận `LAB-ALLOW-01` và `LAB-ALLOW-02` PASS.
3. `LAB-NEG-01` phải phát hiện **sự khác biệt trái invariant**.
4. Đọc exact failing assertion và request input đã dùng.
5. Kiểm code truy vấn đang nối chuỗi trực tiếp.
6. Ghi source commit/đường file và JDK/Boot/H2 versions.
7. **Không** chụp raw SQL chứa dữ liệu thật; lab chỉ có fixture giả.
8. Đóng dấu trạng thái `BASELINE_REPRODUCED` khi và chỉ khi đủ evidence.

### Mẫu chứng cứ baseline

```yaml
exercise: SAST-DAST-FIX-008
phase: BEFORE_FIX
source_ref: "lab-commit-vulnerable"
db: "H2 memory / synthetic products"
test:
  id: LAB-NEG-01
  expected: "zero matched products"
  observed: "TO_RECORD_FROM_ACTUAL_RUN"
  status: "TO_RECORD_FROM_ACTUAL_RUN"
allow_controls:
  alpha: "TO_RECORD"
  beta: "TO_RECORD"
environment_health: "TO_VERIFY"
evidence_ref: "restricted-lab-run-id"
```

Không tự điền `FAIL`/`PASS` trước khi thực sự chạy. Những giá trị `TO_RECORD` được cố ý để học viên lấy từ log.

## 12. Đọc nguyên nhân ở cấp source: không sửa theo triệu chứng

Phân tích dữ liệu:

1. **Source:** HTTP query parameter `name` do client quyết định.
2. **Entry:** `ProductController.findByName`.
3. **Dataflow:** `ProductRepository.findByName(name)`.
4. **Unsafe operation:** Java string concatenation đưa `name` vào SQL.
5. **Sink:** `JdbcTemplate.query` chuyển SQL hoàn chỉnh cho H2.
6. **Missing control:** parameter binding; SQL parser không phân biệt dữ liệu đáng tin ở chỗ nối.
7. **Impact trong lab:** query trả sản phẩm ngoài điều kiện exact-match.
8. **Fix boundary:** giữ câu SQL như constant, bind `name` thành một parameter.

### Các “sửa nhanh” sai

- **Chặn ký tự quote** trong input: có thể phá dữ liệu hợp lệ `O'Neil` và chưa chắc chặn mọi biến thể injection.
- **Dùng regex chỉ cho chữ cái**: có thể phù hợp một business field đặc biệt nhưng **không thay parameterization**, nhất là tên chứa dấu/ký tự.
- **Escape quote thủ công**: dễ phụ thuộc SQL dialect và bỏ sót context.
- **Ẩn API khỏi frontend**: client vẫn có thể gửi request HTTP.
- **Bật WAF**: là defense in depth, không sửa root cause ở server.
- **Sửa test expected thành 2 rows**: hợp thức hóa hành vi sai.
- **Xóa failing test**: đánh mất regression guardrail.
- **Suppress Semgrep/CodeQL rule**: làm dashboard giảm alerts mà code vẫn lỗi.

**Fix đúng nhất ở đây là parameter binding**, không phải lọc/chặn trường hợp input làm hỏng query.

## 13. Semgrep trước sửa: kiểm nhanh pattern, nhưng hiểu giới hạn

Semgrep có thể giúp nhận diện thao tác nối chuỗi SQL. Để làm rõ phép kiểm, tạo **một rule heuristic chỉ dành cho lab**, không giả rằng nó là detector toàn diện của SQL injection.

`rules/sql-concat.yaml`:

```yaml
rules:
  - id: lab.jdbc-template-concat
    languages: [java]
    severity: ERROR
    message: "Có biểu thức nối chuỗi làm đối số SQL của JdbcTemplate.query; cần review input và binding."
    patterns:
      - pattern: $JDBC.query($LEFT + $RIGHT, ...)
```

### Tại sao rule này hữu ích và chưa đủ?

- Nó hướng tới SQL argument **được viết bằng biểu thức nối chuỗi trực tiếp** trong `query(...)`.
- Có thể đánh dấu **constant-only concatenation** là false positive.
- Có thể bỏ sót SQL được lắp trong một biến/helper trước khi truyền vào `query`.
- Không chứng minh `$RIGHT` do attacker kiểm soát.
- Không tự nhận diện mọi ORM, named query, native query hay stored procedure.
- Semgrep parser/version và pattern semantics có thể ảnh hưởng matching, cần **chạy test rule thực tế** trên fixture.

### Lệnh kiểm trong project lab

```bash
# Chạy trong project lab đã có Semgrep CLI được duyệt.
semgrep --version

semgrep scan \
  --config ./rules/sql-concat.yaml \
  --json --output restricted-semgrep-before.json \
  ./src/main/java
```

**Kỳ vọng học tập:** rule sẽ nhận diện biểu thức query nối chuỗi ở source lỗi nếu grammar và tool version tương thích. Nếu không match, trước tiên kiểm rule load, selected targets, parse errors và pattern; không tự coi vulnerable code an toàn.

### Làm sao biến rule thành một gate?

- Test positive fixture là `ProductRepository` phiên bản lỗi.
- Test negative fixture là phiên bản parameterized (trong lab hoặc tập test rule riêng).
- Yêu cầu rule có coverage ở source target bắt buộc.
- Chỉ khi test rule đạt mới dùng `--error` để nonzero trên matching findings.
- Ghi false positives và limitations trong rule metadata.
- Không dùng rule heuristic này để thay thế CodeQL taint analysis hoặc review.

## 14. CodeQL trước sửa: tìm đường source-to-sink khi mô hình hỗ trợ

CodeQL có thể phân tích **dataflow** từ input HTTP đến SQL sink trong Java/Kotlin. Nhưng **đừng hứa** mọi version/query suite sẽ luôn báo đúng ví dụ: cần biết model cho Spring controller, `JdbcTemplate`, query packs, build/extraction và rule selection.

### Quy trình

1. Pin CodeQL CLI/bundle và query suite hoặc pack revision.
2. Xác nhận source Java module `lab` được database extractor trích xuất.
3. Tạo database trên **commit baseline lỗi**.
4. Chạy mandatory Java security queries/suite đã duyệt.
5. Kiểm query execution errors/timeouts và SARIF integrity.
6. Nếu có finding, đọc **source → sink path**, phân biệt Java concatenation và placeholder.
7. Nếu không có finding, ghi **“CodeQL không phát hiện trong suite/profile đã chạy”**, không gắn `FALSE_POSITIVE` cho finding khác.
8. Dùng test JUnit red để xác minh runtime behavior trong lab bất kể CodeQL alert count.

### Ví dụ câu lệnh minh họa

```bash
# POSIX shell trong lab, build Maven Wrapper đã có sẵn.
codeql version

codeql database create codeql-db-before \
  --language=java-kotlin \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze codeql-db-before codeql/java-queries \
  --format=sarif-latest \
  --output=restricted-codeql-before.sarif
```

Các câu lệnh chỉ chạy nếu CLI/query pack/Java build của môi trường đã được cài đặt và cấp quyền. Ở Windows PowerShell, cú pháp nối dòng khác và build command có thể dùng `mvnw.cmd`. CodeQL cũng có các chế độ build/extraction khác; **không tự đổi mode và so findings như cùng một phép đo**.

### Những gì cần lưu

```text
CodeQL baseline evidence:
  codeql_cli_version
  query_pack/suite_version
  database build/extraction logs
  required Java source inventory
  executed queries / errors / timeouts
  original SARIF (restricted)
  source-to-sink paths if found
  normalized candidate findings
```

**Nếu CodeQL không báo:** đó là hạn chế bằng chứng từ detector, không phủ định test đỏ và code concatenation đã kiểm. Cần ghi thêm custom model/query gap nếu service có helper đặc thù.

## 15. Phân biệt ba loại minh chứng ban đầu

| Nguồn | Minh chứng | Không tự chứng minh |
|---|---|---|
| **JUnit red** | API lab vi phạm exact-match invariant với fixture | Mọi trường hợp SQLi trong toàn dự án |
| **Semgrep heuristic alert** | Query argument có biểu thức nối chuỗi | Input chắc chắn attacker-controlled hoặc khai thác được |
| **CodeQL dataflow** | Có thể mô hình hóa source-to-sink path khi query suite phù hợp | App runtime có mọi điều kiện exploit trong production |
| **ZAP passive report** | Quan sát HTTP headers/cookies/responses của phần đã crawl | SQL injection đã được tìm/không tìm toàn diện |
| **Source review** | Xác định nguyên nhân nối dữ liệu ngoài tin cậy vào syntax | Patch đã được deploy và regression PASS |

Kết luận **confirmed trong lab** dựa trên **source + fixture reproduction đúng invariant**. Khi thực hành trên hệ thống khác, phải có owner, scope, dữ liệu giả và security testing authorization tương ứng.

## 16. Bản vá tối thiểu: thay nối chuỗi bằng bind parameter

**Thay duy nhất phương thức `findByName` ở `ProductRepository`** bằng phiên bản sau:

```java
package lab;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProductRepository {
    private final JdbcTemplate jdbc;

    public ProductRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Product> findByName(String name) {
        // SQL statement is fixed; the request value is bound as data.
        return jdbc.query(
            "SELECT id, name FROM products WHERE name = ? ORDER BY id",
            (rs, rowNum) ->
                new Product(rs.getLong("id"), rs.getString("name")),
            name
        );
    }
}
```

### Điều gì được thay đổi?

| Trước sửa | Sau sửa |
|---|---|
| SQL syntax chứa biểu thức `+ name +` | SQL text cố định với placeholder `?` |
| Database parser đọc cả text do HTTP input chèn vào | JDBC bind `name` như giá trị của predicate |
| Quote trong `name` có thể phá SQL statement | Quote được xử lý như một phần của chuỗi giá trị |
| Input có thể làm predicate trả nhiều rows ngoài contract | Input chỉ so sánh với `products.name` |
| Semgrep heuristic dự kiến nhận diện direct concat | Không còn direct concat ở điểm gọi `JdbcTemplate.query` |

Trong Spring `JdbcTemplate`, overload `query(String sql, RowMapper<T> rowMapper, Object... args)` cho phép truyền các bind parameters sau mapper. Vì vậy, `name` được tách khỏi cấu trúc của câu SQL.

**Lưu ý:** Nếu một ứng dụng thực cần tên bảng, cột hoặc `ORDER BY` được người dùng chọn, placeholder `?` **không dùng được để thay một SQL identifier**; phải dùng allowlist ánh xạ sang các identifiers cố định do server quyết định. Trong lab này, chỉ có **giá trị của `name`** là input.

## 17. Tại sao bản vá này là remediation đúng nguyên nhân?

Một remediation tốt phải trả lời:

1. **Source đầu vào:** người gọi HTTP kiểm soát `name`.
2. **Trust boundary:** Java server phải xem giá trị đó là dữ liệu ngoài tin cậy.
3. **Sink:** JDBC truyền statement cho SQL parser.
4. **Lỗi cũ:** nối input vào **chuỗi statement** trước khi parser nhận.
5. **Kiểm soát mới:** SQL syntax bất biến và binding do driver xử lý.
6. **Expected contract:** so sánh exact-name, không bị input đổi logic.
7. **Hiệu ứng khác:** response không trả sản phẩm không khớp.
8. **Verification:** cùng regression test fail trước sửa, pass sau sửa.
9. **Coverage:** chỉ những method/query dùng cơ chế này được bảo đảm; các sink khác phải rà riêng.

### Cần kiểm tra cả đường phụ

Nếu controller còn một API khác gọi raw SQL helper, sửa `findByName` không chữa toàn bộ repository. Có thể cần tìm các đường:

- `JdbcTemplate.execute(String)` với SQL từ user.
- `Statement.executeQuery(String)` ở JDBC trực tiếp.
- JPA `createNativeQuery` có nối chuỗi.
- Dynamic SQL builders trong internal wrapper.
- Các URL/JSON fields khác đi vào SQL syntax.
- SQL `LIKE`, `IN`, `ORDER BY` hoặc table names được xây từ user input.

Không tự triển khai broad refactor ngoài phạm vi bài. Khi triển khai thực, mở remediation tasks khác hoặc code review có chủ đích cho những sinks phát hiện thêm.

## 18. Chạy lại regression: green chỉ khi các invariant đều đạt

Sau khi sửa, chạy lại **cùng bộ test** ở mục 10, cùng database H2 và cùng expected behavior:

```bash
./mvnw -B -Dtest=ProductQuerySecurityIT test
```

### Expected behavior sau sửa

| Test | Kết quả hợp lệ | Ý nghĩa |
|---|---|---|
| `allowExactNameAlpha` | PASS | Không phá chức năng chính |
| `allowExactNameBeta` | PASS | Không chỉ hardcode một giá trị |
| `inputCannotChangeSqlPredicate` | PASS | Chuỗi cú pháp SQL chỉ là dữ liệu |
| `apostropheIsHandledAsData` | PASS | Quote bình thường không làm query lỗi |
| `missingNameIsRejected` | PASS | Validation contract vẫn rõ |
| App/H2 health | PASS | Test không xanh giả vì app/DB không hoạt động |

**Không báo “5/5 PASS” khi chưa chạy thật.** Đây là outcome mong đợi theo logic ví dụ; bằng chứng thực phải đến từ output JUnit của project đã tạo.

### Vẫn có thể thất bại vì lý do khác

- H2 dependency không nằm trên classpath.
- `schema.sql` hoặc `data.sql` không được load.
- Package test không được Spring scan đúng.
- Sử dụng sai profile hoặc trỏ tới database không phải lab.
- Maven Wrapper thiếu permission trên Linux.
- Tên class test/`-Dtest` khiến Maven không chọn test cần chạy.
- Runtime Java version không tương thích với project scaffold.

**Khi lỗi môi trường:** giữ trạng thái `TEST_BLOCKED`/`SCAN_INCOMPLETE`, không tự coi code đã fixed hoặc chưa fixed chỉ dựa trên một job thất bại.

## 19. Tăng sức mạnh của regression suite mà vẫn an toàn

Một test duy nhất dùng chuỗi đặc biệt có thể bỏ sót thay đổi behavior. Hãy mở rộng **theo contract**, không thêm payload gây hại.

### Bảng kiểm thêm

| Case | Ý tưởng | Expected |
|---|---|---|
| `LAB-NEG-03` | Tên có khoảng trắng hoặc ký tự Unicode không tồn tại | Danh sách rỗng |
| `LAB-NEG-04` | Tên có dấu quote đơn `O'Neil` | Không HTTP 500 do SQL syntax |
| `LAB-NEG-05` | Tên giống ký tự SQL wildcard `%` | Nếu là exact match, không biến thành LIKE wildcard |
| `LAB-NEG-06` | Input dài trong giới hạn contract | Không crash/leak; validation theo policy |
| `LAB-ALLOW-03` | Tên trùng một row giả | Đúng row, đúng id/name |
| `LAB-FAIL-02` | Thiếu `name` | HTTP 400, không thực thi query |
| `LAB-MONITOR-01` | Không có logs chứa input nhạy cảm | Log test canary không lộ tokens |
| `LAB-SCOPE-01` | Database chỉ là H2 lab | Không gọi external database |

### Có nên giới hạn độ dài `name`?

Có thể nếu business contract yêu cầu, nhưng **validation length không thay SQL binding**. Một ứng dụng có thể trả HTTP 400 cho giá trị dài, song vẫn phải bind các input hợp lệ còn lại an toàn.

### Nên kiểm test nào ở cấp nào?

- **Repository integration test:** dùng H2 và truy vấn thật để kiểm binding.
- **Controller/MockMvc test:** xác minh HTTP mapping, validation, JSON response.
- **Static rule fixture:** xác nhận Semgrep rule có thể phát hiện bản lỗi và không báo bản fixed.
- **CodeQL database/query:** xác nhận extractor/query suite vận hành đúng, tìm đường source–sink khi hỗ trợ.
- **DAST passive:** xác nhận ứng dụng chạy, HTTP headers/cookies hoặc errors theo mode đã chọn.

Không thử mọi thứ bằng một test duy nhất. **Test quá tổng hợp** có thể fail vì mạng/browser và khó biết nguyên nhân.

## 20. Quét lại Semgrep: so cả detector health và finding state

Trên source đã sửa, dùng **cùng Semgrep CLI/ruleset/config/target** với baseline nếu mục đích là chứng minh fix:

```bash
semgrep --version

semgrep scan \
  --config ./rules/sql-concat.yaml \
  --json --output restricted-semgrep-after.json \
  ./src/main/java
```

### Những gì cần đối chiếu

| Trường | Baseline | Sau sửa |
|---|---|---|
| Source commit | `vulnerable-ref` | `patched-ref` |
| Semgrep CLI/version | Ghi thực | Giữ tương đương nếu có thể |
| Rule revision | `lab.jdbc-template-concat` ref | **Cùng rule ref** |
| Target scope | `./src/main/java` | **Cùng scope** |
| Parse errors | Ghi thực | Không có critical regression |
| Rule loaded | Xác nhận | Xác nhận |
| Finding tại `ProductRepository` | Dự kiến heuristic match | Dự kiến không còn direct concat |
| Other findings | Giữ để triage | Không tự xóa/suppress |
| Test suite | Red before fix | Green after fix |

### Cần giải thích khi alert biến mất

**Đúng:** rule vẫn được tải, source vẫn được scan, bản vá đã bỏ SQL concatenation, test chứng minh input không làm đổi predicate.

**Chưa đủ:** report `results: []` nhưng không biết file bị exclude hoặc rule disable. **Số findings bằng 0 chỉ có giá trị cùng với scan health.**

### Nếu Semgrep vẫn báo

- Có chỗ nối SQL khác chưa sửa?
- Rule heuristic đánh dấu constant-only concatenation?
- File `ProductRepository` bị thay sai?
- Source artifact/branch đúng patch chưa?
- Rule mới có ID/severity khác?
- Finding thuộc một `$JDBC.query(...)` khác?

Chuyển `NEEDS_VERIFICATION`; không tự `IGNORE` hoặc đổi severity cho xanh.

## 21. Quét lại CodeQL: database phải phản ánh commit sau patch

Không nên dùng **database trích xuất từ commit lỗi** để đánh giá patch mới. Tạo lại database trên **source ref đã sửa**, giữ cùng query suite/CLI khi có thể:

```bash
codeql database create codeql-db-after \
  --language=java-kotlin \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze codeql-db-after codeql/java-queries \
  --format=sarif-latest \
  --output=restricted-codeql-after.sarif
```

### Tại sao không dùng `after = 0 alerts` làm điều kiện duy nhất?

- CodeQL query suite ban đầu có thể chưa detect tình huống này.
- Build command có thể bỏ module do caching/skip.
- Query pack/rules thay giữa hai lần chạy.
- SARIF parser có thể lỗi khiến `results` bị bỏ khỏi dashboard.
- Một finding biến mất vì model/sink thay chứ không phải source đã parameterized.
- Một scanner có thể báo khác nhưng regression test vẫn FAIL — cần điều tra, không cưỡng ép test theo tool.

### Đối chiếu có cấu trúc

```yaml
# Schema nội bộ minh họa, điền bằng kết quả thực khi chạy.
codeql_retest:
  before_source_ref: vulnerable-lab-commit
  after_source_ref: patched-lab-commit
  cli_version: RECORD_REAL_VALUE
  query_pack_ref: RECORD_REAL_VALUE
  required_source_files:
    - src/main/java/lab/ProductController.java
    - src/main/java/lab/ProductRepository.java
  before_database_health: TO_VERIFY
  after_database_health: TO_VERIFY
  before_alert_ref: OPTIONAL_IF_DETECTED
  after_alert_ref: OPTIONAL_IF_DETECTED
  source_to_sink_review: PENDING
  regression_test: PENDING
  decision: NOT_EVALUATED
```

**Nếu không có CodeQL finding trước sửa, không có “finding CodeQL để đóng”**. Ghi rõ đây là **detector gap hoặc not detected within suite**, còn kết luận sửa dựa trên code/test evidence.

## 22. DAST với ZAP: baseline/passive phục vụ mục tiêu nào?

**OWASP ZAP Baseline Scan** dùng spider trong giới hạn và phân tích thụ động những request/response ZAP đã quan sát. Nó có ích để xem một bản web app đang chạy có reachable, response headers/cookies khác hay phát sinh cảnh báo thụ động. **Nó không gửi các active SQL injection probes như một active scanner**, nên không dùng báo cáo Baseline `0 SQLi` để chốt SQLi `FIXED_VERIFIED`.

### Ba phép kiểm được tách rõ

1. **Regression chính:** JUnit/MockMvc + H2 chứng minh `name` không đổi SQL predicate.
2. **SAST review:** Semgrep/CodeQL xác minh code path và detector/rule coverage.
3. **DAST passive smoke:** ZAP xác minh traffic/runtime ở lab theo scope; triage alerts khác nếu có.

**Không coi `1+2+3` là “toàn diện 100%”**. Một test SQLi endpoint không trả lời CORS, BOLA, CSRF, XSS hoặc business logic của các endpoints khác.

### Lệnh ZAP Baseline minh họa

```bash
# Ví dụ Docker Desktop, CHỈ DÙNG trong lab/staging được ủy quyền.
# Trước hết phải xác nhận target URL có thể truy cập an toàn từ container.
# Tạo thư mục restricted-reports với quyền hạn chế trước khi chạy.
docker run --rm \
  -v "$(pwd)/restricted-reports:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t http://host.docker.internal:8080/ \
  -m 1 \
  -r passive-after.html \
  -J passive-after.json
```

**Những điều kiện rất quan trọng:**

- `host.docker.internal` thường dùng với Docker Desktop, **không phải địa chỉ hoạt động đồng nhất trên mọi Linux/CI**. Xác minh Docker→host networking và `server.address` trong **lab cô lập**; không bind application ra public network chỉ để scan tiện.
- Tag `stable` là ví dụ học tập. CI thật **pin image digest và ghi add-on inventory**.
- Không upload raw `passive-after.html`/`json` lên public PR artifact: có thể chứa URL/parameter values, headers hoặc data.
- Baseline có thể trả **exit 2 khi có WARN**, hoặc exit 1 với configured FAIL. Exit 3 thể hiện lỗi khác; diễn giải theo version/docs và scan health, không biến mọi nonzero thành “scan failed vì SQLi”.
- Các đường `/api/products` cần được spider tìm thấy qua link `/index.html` hoặc seed/request theo plan được duyệt. Nếu chỉ nhìn thấy `/` thì **discovery incomplete**.
- **Spider vẫn gửi HTTP requests thật**. Nếu target không phải app lab read-only, phải có Context/URL restrictions và approval phù hợp.
- Không tự bật ZAP Full Scan hoặc API active mode chỉ để “tìm SQLi cho đủ report”.

### Trường hợp ZAP Baseline không thấy SQLi là đúng kỳ vọng

ZAP Baseline thường không thực hiện active SQLi attacks. Cả **trước** và **sau** patch, passive report có thể không có SQLi alert. Đây **không phải false negative đáng quy lỗi cho passive scanner** nếu detector chưa có phép thử tương ứng. Điều quan trọng là mô tả đúng **giới hạn của mode**.

## 23. Nếu cần DAST xác minh SQLi ở môi trường chạy thật?

Chỉ nâng cấp từ MockMvc/integration test sang dynamic SQLi verification nếu **được cấp quyền và có khả năng rollback/isolated data**.

### Quy trình an toàn theo tầng

| Tầng | Phép kiểm | Rủi ro |
|---|---|---|
| **T0 — Source review** | Đọc SQL statement/binding, Semgrep/CodeQL | Không phát HTTP requests |
| **T1 — MockMvc + H2** | Gửi input có ý nghĩa vào app context in-memory | Chỉ lab process/fixture |
| **T2 — Local integration API** | Gọi read-only API trên môi trường lab đã tạo | HTTP thật, phải xác minh origin |
| **T3 — Passive ZAP** | Quan sát HTTP messages/headers/cookies | Spider/traffic vẫn có tác động |
| **T4 — Approved active DAST** | Kiểm thử chủ động có giới hạn trên staging cô lập | Có thể tạo tải/side effects, phải phê duyệt riêng |

**Bài học kết thúc ở T3**. T4 chỉ là mở rộng theo quy trình AppSec; không yêu cầu học viên thực hiện active probes hoặc tải phần mềm/extension ngoài quyền.

### Một anti-pattern

“ZAP không phát hiện SQLi, nên tăng active scan strength và chạy vào production.” Điều này vừa **sai logic bằng chứng**, vừa có thể vi phạm phạm vi và gây tác động.

**Thay thế:** chứng minh fix bằng `JdbcTemplate` parameter binding + regression test. Nếu cần DAST corroboration trên deployment, chuẩn bị **staging isolation, fixture read-only, target allowlist, run budget và approval** trước khi chạy.

## 24. Gọi HTTP API của lab để xem contract không cần payload khai thác

Khi ứng dụng lab chạy trên loopback, có thể gọi **một request bình thường** để xác minh endpoint reachable:

```bash
# POSIX shell, chỉ local app trên 127.0.0.1 trong lab.
curl --silent --show-error \
  --get --data-urlencode "name=ALPHA" \
  http://127.0.0.1:8080/api/products
```

Expected response của project mẫu **nếu build/seed đúng**:

```json
[
  {
    "id": 1,
    "name": "ALPHA"
  }
]
```

**Không khẳng định command trên đã được chạy trong workspace.** Tại bước này, input chỉ là một tên sản phẩm bình thường. Test có ký tự cú pháp SQL đã được thiết kế cho **MockMvc/H2 lab** với verification và logging có kiểm soát.

### Tại sao không dùng HTTP 200 để kết luận?

HTTP `200` với `ALPHA` chỉ chứng minh **chức năng bình thường**. Nó không đảm bảo `name` được parameterize. Phải có test negative và source review. Ngược lại, nếu HTTP 404/500 do app không được start, phải sửa environment trước khi nói về bảo mật.

## 25. Cách so sánh trước–sau mà không bị “xanh giả”

Một **before/after comparison** nên giữ cố định **source scope, ruleset/query suite, test harness, seed data và scan mode** khi kiểm một bản vá.

### Ma trận cần nộp

| Kiểm | Trước patch | Sau patch | Quyết định |
|---|---|---|---|
| `LAB-ALLOW-01` ALPHA | PASS dự kiến | PASS dự kiến | Giữ chức năng |
| `LAB-ALLOW-02` BETA | PASS dự kiến | PASS dự kiến | Không hardcode |
| `LAB-NEG-01` input có điều kiện SQL | **FAIL dự kiến** | **PASS dự kiến** | Tín hiệu red→green |
| `LAB-NEG-02` apostrophe | FAIL/5xx có thể | PASS dự kiến | Data được xử lý nguyên vẹn |
| `LAB-FAIL-01` thiếu parameter | 400 | 400 | Validation không đổi |
| Code inspection | String concatenation | SQL placeholder + bind | Root cause fixed |
| Semgrep heuristic | Có thể match | Dự kiến không match | Phải cùng rule/target |
| CodeQL | Tùy model/query suite | Tùy model/query suite | Chỉ so nếu both scans healthy |
| ZAP Baseline | Passive report | Passive report | Không dùng xác nhận SQLi fix |
| Scan inventory | Đã kiểm | Phải tương đương | Không mất source/route |
| Report integrity | Parse/sanitize | Parse/sanitize | Không che kết quả |
| Deployment correspondence | Vulnerable ref | Patched ref | Đúng artifact |

**“Dự kiến” ≠ “đã quan sát”.** Người học phải điền `Observed` từ output thật. Nếu không có Semgrep/CodeQL, không giả các scanner đã chạy: ghi `NOT_RUN` và chỉ kết luận ở test/source scope tương ứng.

### Bốn nguyên nhân alerts biến mất

1. **FIXED:** root cause bị loại và test hồi quy đạt.
2. **COVERAGE_LOSS:** source/route/rule bị bỏ khỏi scan.
3. **DETECTOR_DRIFT:** query pack/model/rule ID thay đổi.
4. **REPORTING_ERROR:** parser/normalizer không còn ghi nhận finding.

Chỉ trường hợp đầu, cùng evidence cần thiết, hỗ trợ `FIXED_VERIFIED`. Các trường hợp sau cần `SCAN_INCOMPLETE` hoặc `NEEDS_VERIFICATION`.

## 26. Kiểm tra lại sức khỏe các công cụ, không chỉ kết quả

### Semgrep

- CLI version/ruleset revision xác định.
- Required source files `ProductController` và `ProductRepository` được selected.
- Không có parser errors hoặc critical skips.
- Rule `lab.jdbc-template-concat` được load.
- Positive fixture của bản lỗi vẫn match khi kiểm rule.
- Không có false negative do rule config/`--include`.

### CodeQL

- Database mới tạo từ patched source.
- Đúng language và build command/module.
- Query suite/pack versions được ghi.
- No critical extraction/query failures.
- SARIF parse và codeflow/path references nếu có.
- Không gán `CodeQL PASS on SQLi` nếu suite không có model/cảnh báo tương ứng.

### ZAP

- Đúng origin/deploy digest của lab, không bị đổi trong scan.
- Spider nhìn thấy `/api/products?name=ALPHA` hoặc có evidence request hợp lệ.
- Không crawl URL ngoài allowlist.
- Passive scan hoàn tất hoặc timeout được ghi.
- Report generated/parse được và nằm restricted.
- Không có all-404/all-login/`429` làm vô nghĩa coverage.
- Không active scan ngoài quyền.

### JUnit

- Đủ expected test IDs, không bị skip/disable.
- Test đã FAIL đúng lý do trước patch.
- Cùng test class trên source after patch PASS.
- H2 fixture được seed và không dùng external datasource.
- Không có test rerun khiến bỏ lỗi mà không giải thích.

## 27. Tích hợp CI/CD: phân tầng để không che lỗi tool

Một pipeline đáng tin có thể chia thành:

```mermaid
flowchart TD
    A["PR fix + recorded baseline"] --> B["Build and run JUnit regression"]
    B --> C{"Required regression passes?"}
    C -->|No| X["BLOCK: TEST_FAILURE"]
    C -->|Yes| D["Semgrep with approved local rules"]
    D --> E["CodeQL analysis / query suite"]
    E --> F{"SAST scan integrity?"}
    F -->|No| Y["SCAN_INCOMPLETE"]
    F -->|Yes| G["Authorized staging deployment"]
    G --> H["ZAP passive smoke"]
    H --> I{"DAST scope/coverage/report healthy?"}
    I -->|No| Z["DAST_INCOMPLETE"]
    I -->|Yes| J["Review before-after findings"]
    J --> K{"Fix evidence and policy PASS?"}
    K -->|No| R["NEEDS_VERIFICATION / BLOCK"]
    K -->|Yes| L["FIXED_VERIFIED + release decision"]
```

**Không bắt buộc mọi PR chạy CodeQL CLI và ZAP nếu tổ chức phân tầng theo rủi ro.** Khi một phép đo thuộc **required gate** chưa chạy, phải theo policy: chờ scheduled scan, review hoặc block; không tự chuyển thành PASS.

### Giao diện pipeline nên có

| Job | Input/owner | Output |
|---|---|---|
| `regression-tests` | Reviewed source/test fixture | JUnit report + test IDs |
| `semgrep-scan` | Pinned CLI/rules | Source/rule inventory + findings |
| `codeql-scan` | Pinned CLI/query packs | Database health + SARIF |
| `deploy-lab` | Approved build digest | Isolated staging |
| `zap-passive` | Approved Context/target | Restricted report + crawl health |
| `evidence-normalizer` | Trusted parsers | Canonical finding/gap IDs |
| `policy-gate` | Manifest + approvals | PASS/BLOCK/REVIEW/INCOMPLETE |
| `cleanup` | Fixture IDs | Reset and safety invariant |

Nếu một job chạy để **thu báo cáo sau khi scan fail**, có thể cấu hình orchestration cho phép collect diagnostics; nhưng `policy-gate` cuối không được trả PASS cho scan thiếu.

## 28. GitHub Actions mẫu: ưu tiên regression có thể chạy

Ví dụ sau **chỉ có thể chạy nếu** repository lab đã được scaffold đầy đủ và có Maven Wrapper. Đây là **job regression**, không được quảng bá là pipeline SAST/DAST hoàn chỉnh.

```yaml
# .github/workflows/sql-regression-lab.yml
name: sql-parameter-binding-regression

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  regression:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up approved JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
          cache: maven

      - name: Run exact security regression test
        run: |
          chmod +x ./mvnw
          ./mvnw -B -Dtest=ProductQuerySecurityIT test
```

### Những giới hạn của ví dụ

- Có thể cần **pin GitHub actions theo SHA** hoặc approved mirror theo supply-chain policy; `@v4` ở đây minh họa.
- JDK 17 chỉ dùng khi phù hợp Spring Boot scaffold; không suy mọi app dùng JDK 17.
- Chưa xác nhận Semgrep/CodeQL/ZAP được cài; không gắn nhãn `Full Security PASS`.
- Chưa có restricted artifact publication/sanitization.
- Chưa có approved deployment/digest, scanner inventories hoặc finding policy.
- Không dùng artifact/raw logs có token thật.
- Chưa có điều kiện chứng minh test **đỏ trước patch**; evidence này đến từ run baseline riêng.

### Cách mở rộng thành CI/CD security gate

Giữ các bước riêng (không nhất thiết cùng một workflow):

1. **SAST:** Semgrep với ruleset đã duyệt và CodeQL code-scanning workflow.
2. **Integrity:** xác minh parser/extractor/rule coverage, không nuốt exit errors.
3. **DAST:** ZAP passive trên staging được cấp phép khi app sẵn sàng.
4. **Evidence:** trước–sau cùng test IDs và source/target snapshots.
5. **Policy:** chỉ kết luận `FIXED_VERIFIED` nếu đủ điều kiện và người có quyền review.
6. **Cleanup:** dọn fixture, bảo vệ raw reports, lưu audit metadata.

## 29. Quality gate đề xuất: không dựa vào một con số 0

| Điều kiện | Trạng thái | Cách xử lý |
|---|---|---|
| Test `LAB-NEG-01` còn FAIL sau fix | `BLOCK_SECURITY` | Sửa code/test, không suppress |
| Test suite không chạy | `SCAN_INCOMPLETE` | Kiểm discovery/test runner |
| H2 database không đúng fixture | `LAB_INVALID` | Dừng, seed lại an toàn |
| Semgrep rule không load | `SAST_RULE_COVERAGE_GAP` | Không coi 0 alert là good |
| CodeQL database thiếu `ProductRepository` | `SAST_SOURCE_COVERAGE_GAP` | Sửa build extraction |
| ZAP chỉ thấy `/` hoặc 404 | `DAST_DISCOVERY_GAP` | Sửa target/seed link, không active |
| ZAP report không parse | `REPORT_UNVERIFIED` | Chặn publication |
| ZAP passive không có SQLi alert | `EXPECTED_LIMITATION` | Không dùng làm fix proof |
| Rule khác phát hiện SQLi mới | `NEEDS_VERIFICATION` | Đọc source–sink/triage |
| Auth/permissions sai khi đưa sang service khác | `SCOPE_OR_AUTH_FAILURE` | Sửa setup, không kết luận |
| Raw report chứa secrets | `PUBLICATION_BLOCKED` | Hạn chế quyền, sanitize |
| Regression + source + scans healthy | `FIXED_VERIFIED_CANDIDATE` | Reviewer chốt đúng scope |
| Reviewer phê duyệt đủ evidence | `FIXED_VERIFIED` | Đóng finding, giữ test regression |

Tên status là **quy ước bài học**, không phải exit codes mà tất cả tools mặc định xuất ra.

**Một run có thể vừa có confirmed finding vừa không đủ coverage.** Giữ **tất cả reasons** thay vì để một badge quyết định thay cho dữ liệu.

## 30. Khi Semgrep, CodeQL và ZAP đưa ra kết quả khác nhau

### Case A — Semgrep báo, CodeQL im lặng

- Xem Semgrep có đánh dấu direct SQL concat đúng không.
- CodeQL suite có chạy query SQLi và model Spring/JdbcTemplate phù hợp không?
- Database có chứa `ProductRepository` không?
- Có cần custom models cho wrappers không?
- JUnit red xác minh runtime behavior trong lab thì **không được bác bỏ** chỉ vì CodeQL im lặng.

### Case B — CodeQL báo, Semgrep heuristic không báo

- SQL được lắp ở helper/biến trung gian, rule pattern không nhận diện.
- CodeQL có dataflow path tới sink.
- Đọc sink/sanitizer/trust boundary để xác minh.
- Không mở rộng rule bằng một pattern quá rộng rồi mặc định mọi match là TP.

### Case C — ZAP Baseline không báo SQLi, JUnit red

- **Không mâu thuẫn.** ZAP Baseline không chạy active SQLi probes.
- Giữ finding được xác minh từ JUnit + source.
- Nếu cần runtime confirmation ngoài MockMvc, làm test API trong isolated staging theo authorization.
- Không suy rằng DAST “đã phủ nhận lỗ hổng”.

### Case D — Cả ba công cụ không báo sau patch nhưng regression FAIL

- Đây là **regression FAIL**, không phải Fixed Verified.
- Kiểm patch có đúng code path và artifact không.
- Kiểm H2 fixtures và test oracle.
- Kiểm static rules/query scope có mất không.
- Nếu SQLi không còn nhưng test lỗi do contract change, reviewer xác định nguyên nhân theo evidence; **không bỏ failing regression để làm gate xanh**.

### Case E — Scanner mới tạo một finding khác

Đừng coi đây là thất bại của patch vừa làm nếu finding khác root cause. Tạo canonical finding riêng, đánh giá detector/rule version và ảnh hưởng release policy. **Không đóng finding gốc chỉ dựa trên tổng alert count**.

## 31. False positive, false negative và phép quét chưa hoàn tất

**False positive (FP)** là detector báo vấn đề nhưng xác minh cho thấy vi phạm được khẳng định không tồn tại trong ngữ cảnh đã kiểm. **False negative (FN)** là khi lỗ hổng thuộc một bộ mẫu đã biết nhãn nhưng detector không nhận diện. **Scan incomplete** nghĩa là không có phép đo hợp lệ; không tự coi đây là TN/FP.

| Dữ kiện | Phân loại phù hợp | Lý do |
|---|---|---|
| Semgrep heuristic báo SQL nối hai hằng số an toàn | Có thể FP | Chưa có user-controlled input |
| CodeQL báo source-to-sink nhưng wrapper thực bind parameter | Cần triage, có thể FP | Phải kiểm API contract/dataflow |
| Semgrep bỏ sót query nối trong biến trung gian | Có thể FN trên fixture có nhãn | Heuristic thiếu mẫu |
| CodeQL database thiếu ProductRepository | `SCAN_INCOMPLETE` | Không có phép kiểm để kết luận |
| ZAP Baseline không thấy SQLi | Giới hạn detector/passive mode | Không phải active SQLi scan |
| Semgrep hết alert, regression red→green, rules/targets khỏe | Evidence hỗ trợ fix trong scope | Còn cần code/artifact review |
| Sau patch chỉ có report từ branch cũ | `TARGET_MISMATCH` | Không được dùng để đóng finding |

### Khi một rule báo FP

Nếu rule `lab.jdbc-template-concat` báo **constant-only concatenation**, xác minh và chỉnh heuristic/test fixtures hoặc suppress đúng occurrence có evidence; không tắt toàn bộ SQLi rules để làm CI xanh.

### Khi 0 alerts không phải pass

Một repo không còn alerts có thể do file bị exclude, rule không load, parser fail, CodeQL query pack đổi, ZAP chỉ thấy root page hoặc report parser bỏ kết quả. Trước khi chốt fix, luôn kiểm **scan integrity** và cùng source/route scope.

## 32. Evidence ledger: mỗi quyết định có nguồn và giới hạn

Một reviewer khác cần kiểm tra được test nào đã chạy, trên bản build nào và kết luận dựa vào gì.

```yaml
# Schema bài thực hành, TO_RECORD là placeholder.
case_id: LAB-SQLI-FIX-008
service: product-security-lab
vulnerability_class: SQL_INJECTION
invariant: "name input cannot change SQL predicate"
scope:
  endpoint: "GET /api/products"
  parameter: name
  database: H2_MEMORY_ONLY
  fixture: ["ALPHA", "BETA"]
source:
  before_ref: vulnerable-lab-commit
  after_ref: patched-lab-commit
  component: "lab.ProductRepository.findByName"
root_cause:
  before: "request parameter concatenated into SQL"
  after: "fixed SQL with JDBC bind parameter"
tests:
  LAB-ALLOW-01: {before: TO_RECORD, after: TO_RECORD}
  LAB-ALLOW-02: {before: TO_RECORD, after: TO_RECORD}
  LAB-NEG-01: {before: TO_RECORD, after: TO_RECORD}
  LAB-NEG-02: {before: TO_RECORD, after: TO_RECORD}
  LAB-FAIL-01: {before: TO_RECORD, after: TO_RECORD}
semgrep:
  cli_version: TO_RECORD
  rule_ref: TO_RECORD
  source_coverage: TO_VERIFY
  finding_before: OPTIONAL
  finding_after: OPTIONAL
codeql:
  cli_version: TO_RECORD
  query_suite_ref: TO_RECORD
  extraction_before: TO_VERIFY
  extraction_after: TO_VERIFY
  finding_before: OPTIONAL
  finding_after: OPTIONAL
zap:
  mode: PASSIVE_BASELINE_ONLY
  image_digest: TO_RECORD
  target: AUTHORIZED_LAB_ONLY
  discovery_health: TO_VERIFY
  raw_report_ref: RESTRICTED
  proves_sqli_fixed: false
triage:
  finding_id: SEC-LAB-SQLI-008
  regression_decision: NOT_EVALUATED
  reviewer: PENDING
  reviewed_at: PENDING
  status: NEEDS_VERIFICATION
publication:
  sanitized_summary: NOT_CREATED
  secret_review: PENDING
```

Đây là **dữ liệu ví dụ**, không có một tool run thực được khẳng định. Các trường `TO_RECORD` chỉ được thay bằng quan sát có bằng chứng. Nếu CodeQL hoặc ZAP chưa chạy, điền `NOT_RUN` và lý do, không tạo finding ID giả.

### Ba loại evidence

1. **Restricted raw:** log/JUnit output, SARIF, Semgrep JSON, ZAP HTML/JSON, source diff; chỉ người có quyền truy cập.
2. **Normalized technical record:** route template, method, code path, rule ID, scanner version, test IDs, root cause, reviewer decision.
3. **Sanitized PR summary:** trạng thái test, số findings đã triage, phạm vi xác minh, gaps và links restricted; không raw request/response chứa tokens.

**Không copy dữ liệu giả thành chứng cứ đã chạy.**

## 33. Cách viết báo cáo khắc phục mà không thổi phồng

### Mẫu báo cáo nếu mọi bước thực đã đạt

> **Lỗi:** SQL injection trong tìm sản phẩm theo tên.
> **Nguyên nhân:** `ProductRepository.findByName` nối `@RequestParam name` vào SQL text.
> **Phạm vi:** Lab Spring Boot với H2 memory và hai sản phẩm ALPHA/BETA; không chạm database thật.
> **Before:** ALLOW controls hoạt động, negative regression phát hiện vi phạm exact-match.
> **Fix:** thay nối chuỗi bằng SQL placeholder `?` và bind parameter.
> **After:** cùng bộ regression PASS trên patched artifact; Semgrep/CodeQL được kiểm theo rules/queries/coverage tương ứng; ZAP Baseline chỉ làm passive runtime smoke.
> **Chưa kiểm:** các SQL sinks khác, BOLA, CSRF, XSS hoặc những services ngoài lab.
> **Decision:** `FIXED_VERIFIED` cho path/artifact đã kiểm, khi reviewer đã đối chiếu log thật và gate đạt.

### Khi scanner chưa được cấp sẵn

```yaml
codeql:
  status: NOT_RUN
  reason: "Approved CodeQL CLI not provisioned for this lab"
  evidence_gap: "No CodeQL rescan on patched artifact"
  compensating_evidence:
    - "Direct source comparison"
    - "JUnit MockMvc and H2 regression"
  owner: appsec-training-owner
  follow_up: "Run approved query suite when available"
```

Bài vẫn có thể minh chứng đã sửa **trong phạm vi test/source được kiểm**, nhưng không tự thêm nhãn “CodeQL verified” hoặc “DAST active verified”.

### Những câu không được viết

- “ZAP không báo SQLi nên đã fixed.”
- “Semgrep 0 alerts nên ứng dụng không còn SQLi.”
- “CodeQL job exit 0 nên toàn bộ Java code đã được phân tích.”
- “Một MockMvc test pass nên mọi endpoints an toàn.”
- “Không còn rủi ro” trong khi các queries và authorization tests khác chưa thực hiện.

## 34. Kiểm tra tính nhạy của regression test

Một test không đủ nhạy có thể PASS cả trước lẫn sau patch. Hãy tự hỏi:

> “Nếu khôi phục đúng đoạn mã nối SQL có lỗi **trong bản copy lab cô lập**, `LAB-NEG-01` có lại FAIL không?”

### Quy trình

1. Giữ snapshot của code vulnerable riêng trong lab.
2. Chạy cùng test trên bản vulnerable và ghi expected FAIL.
3. Chạy cùng test trên bản patched và ghi PASS.
4. Nếu test luôn PASS, kiểm query input, H2 rows, route/code path và assertions.
5. Nếu test luôn FAIL, kiểm initialization, project version và fix.
6. Không đổi expected results chỉ để tạo green.
7. Không thực hiện mutation này trên branch production hoặc dữ liệu thật.

### Cảnh báo về tên class `*IT`

Maven Surefire **thường không tự chọn** `ProductQuerySecurityIT` khi chỉ chạy `mvn test` với cấu hình mặc định. Trong bài, dùng `-Dtest=ProductQuerySecurityIT` để chọn class chính xác. Nếu muốn mọi `mvn test` đều chạy security suite, hãy đổi tên sang `ProductQuerySecurityTest` hoặc cấu hình Maven Failsafe/integration-test phase và required CI check có review.

**Không ghi “test pass” nếu log cho thấy 0 tests**. Phải kiểm tên class/method, số test được thực thi và exit status.

## 35. Troubleshooting: red/green/scan hỏng vì đâu?

| Triệu chứng | Khả năng cao | Kiểm chứng |
|---|---|---|
| `ALPHA` test fail từ đầu | H2 init/schema/controller | Xem H2/test context |
| `LAB-NEG-01` PASS trước sửa | Test không tới vulnerable path hoặc fixture không như mẫu | Kiểm ref/query/rows |
| `LAB-NEG-01` FAIL sau sửa | Chưa bind đúng, branch cũ, test setup | So source/build/test log |
| `O'Neil` vẫn trả 500 | Còn direct concat hoặc validation khác | Stack trace restricted |
| Maven chạy 0 tests | `*IT` không được chọn | `-Dtest` hoặc naming policy |
| Semgrep 0 alerts ở bản lỗi | Rule parse/target/matching gap | Positive rule fixture |
| Semgrep vẫn báo sau fix | Heuristic FP hoặc query khác | Inspect exact source |
| CodeQL database thiếu class | Build/extractor gap | Check extraction diagnostics |
| CodeQL queries khác trước | Suite/version drift | Record packs/ref |
| ZAP chỉ thấy `/` | Spider không tìm ra seed link | Check root/URLs |
| Docker ZAP không tới app | Host alias/bind/network sandbox | Dùng lab network an toàn |
| ZAP không có SQLi alert | Passive mode | Điều kiện mong đợi |
| ZAP packaged exit 2 | Có WARN | Đọc alert config/status |
| ZAP exit 3 | Tool error | `SCAN_FAILED` |
| CI xanh nhưng test bị skip | Gate không xác nhận test IDs | Validate test reports |
| Report có token/PII | Không sanitize | Chặn publish/thu hồi theo policy |

Điều tra theo thứ tự **source/digest → fixture + test discovery → code path → scanner rule/query health → DAST scope/traffic → report integrity → triage**. Không tăng active scan strength hay đổi nhiều biến cùng lúc chỉ để “xử lý nhanh”.

## 36. Tiêu chí chấm bài và hồ sơ bàn giao

### Rubric 100 điểm minh họa

| Hạng mục | Điểm | Tiêu chí |
|---|---:|---|
| Lab isolation, H2 synthetic fixtures | 10 | Không động tới tài sản ngoài quyền |
| Baseline reproduction | 15 | ALLOW pass, negative test đỏ đúng nguyên nhân |
| Phân tích source–sink | 15 | Root cause và trust boundary rõ |
| Remediation | 15 | Placeholder + bind, không blacklist |
| Regression red→green | 15 | Cùng test, expected/observed đúng |
| Semgrep/CodeQL rescan | 10 | Honest scan health, không bịa findings |
| ZAP passive smoke | 5 | Scope/safety/detector limits |
| Evidence ledger/privacy | 10 | Before/after refs và safe summary |
| Risk/fix decision | 5 | Đúng scope và reviewer |
| **Tổng** | **100** | Không thưởng điểm “0 alerts” tự động |

Người hướng dẫn có thể đặt **hard gate**: nếu chưa cô lập môi trường hoặc security regression test không được chạy, bài **không đạt** dù tổng điểm trình bày cao.

### Hồ sơ nộp

- Manifest versions, scope và lab isolation.
- Diff `ProductRepository` trước/sau.
- Baseline red test logs và allowed-control results.
- Patched green test logs với test count.
- Semgrep rule/ref và normalized summary.
- CodeQL build/query/SARIF status nếu đã chạy.
- ZAP crawl/passive scan status nếu đã chạy, không ghi là SQLi verification.
- Finding ledger, residual unknowns và reviewer conclusion.
- Links tới restricted evidence thay vì raw HTTP chứa secrets.

## 37. Thử thách mở rộng: fix một lỗi không chứng minh mọi rủi ro biến mất

Phần thực hành bắt buộc dừng ở một SQL query cụ thể. Những câu hỏi sau giúp kiểm tra khả năng **không kết luận vượt quá evidence**; không yêu cầu tạo lỗ hổng khác trong môi trường dùng chung.

### A. Dynamic sorting và giới hạn của placeholder

Nếu API hỗ trợ `sortBy` từ request, không thể dùng bind parameter `?` để thay trực tiếp một **SQL identifier** như tên cột. Hãy tạo allowlist ánh xạ server-side:

```java
// Mảnh mã khái niệm, chỉ minh họa allowed identifiers.
String orderBy = switch (sortBy) {
    case "name" -> "name";
    case "id" -> "id";
    default -> "id";
};

String sql =
    "SELECT id, name FROM products WHERE name = ? ORDER BY " + orderBy;

// Bind name as a value. orderBy is chosen from fixed constants only.
```

**Không nối raw `sortBy` trực tiếp**. Nếu thêm logic này trong project lab, bổ sung test allowlist và scope. Nó **không phải** một phần fix bắt buộc của bài chính.

### B. Authorization là câu hỏi khác

Một API query đã parameterized có thể vẫn trả object trái quyền. Hãy phác thảo các test cần có với `buyer-A` và `buyer-B` dùng **hai tài khoản giả**, object ownership rõ và ALLOW/DENY đối chứng. Không dùng ID của khách hàng thật. Bài chính không có user/tenant model, nên **BOLA vẫn là unknown/not applicable to current toy model**, không được đánh dấu Verified Safe.

### C. Rule Semgrep heuristic còn thiếu gì?

Hãy tìm hai ví dụ:

1. **False positive candidate:** nối hai hằng số SQL hợp lệ, không có user-controlled data.
2. **False negative candidate:** SQL được ghép thành biến ở helper rồi mới truyền tới `JdbcTemplate.query`.

Thử tăng rule quality bằng positive/negative fixtures, nhưng không tuyên bố rule mới nhận diện mọi database API. So với CodeQL taint path khi model tương thích.

### D. Chứng minh gate không xanh giả

Trên lab branch cô lập, tạm loại một required source root khỏi Semgrep target list hoặc giả lập CodeQL extraction failure. Expected: báo `SAST_SOURCE_COVERAGE_GAP` thay vì “0 findings, PASS”. Khôi phục cấu hình sau test. Không sửa settings của pipeline dùng chung để tạo sự cố.

### E. Security regression khi thêm route mới

Nếu code được tái cấu trúc và SQL query chuyển sang helper, hãy đảm bảo JUnit test vẫn gọi **API entry point thực**, không chỉ mock repository. Nếu test toàn bộ vẫn pass nhưng Semgrep rule không match do expression không còn trực tiếp, cần **tách test contract** và detector coverage; không gắn mọi công nhận cho một công cụ.

## 38. Câu hỏi tự kiểm tra

1. **Vì sao cần viết test red trước khi sửa?** Để chứng minh test phát hiện hành vi sai của bản baseline.
2. **Red vì Maven không tìm được JDK có chứng minh SQLi?** Không; đó là lỗi môi trường.
3. **ALLOW control của lab là gì?** `ALPHA`/`BETA` trả đúng sản phẩm giả.
4. **Negative control là gì?** Input không làm thay đổi SQL predicate và không trả row khác.
5. **Failure control là gì?** Input thiếu theo contract trả 400, không chạy query.
6. **Giá trị có dấu quote đơn có luôn độc hại?** Không, có thể là tên hợp lệ.
7. **Tại sao blacklist quote không phải fix SQLi đáng tin?** Không tách dữ liệu khỏi SQL syntax.
8. **Placeholder `?` giúp gì?** Parameter binding tách giá trị khỏi cấu trúc câu SQL.
9. **Có thể bind tên cột qua `ORDER BY ?`?** Không như identifier; cần allowlist.
10. **Sau patch một test pass đã đủ chưa?** Cần baseline red, controls, code review và môi trường đúng.
11. **Semgrep heuristic direct concat có phát hiện mọi SQLi?** Không, có thể FP/FN.
12. **Nếu Semgrep vẫn báo sau patch?** Review source, query khác và độ chính xác rule.
13. **Nếu Semgrep không báo trước patch?** Kiểm rule, target, parser và positive fixture.
14. **CodeQL không báo có phủ định JUnit red không?** Không.
15. **Vì sao phải tạo CodeQL database lại sau patch?** Database cũ đại diện source cũ.
16. **Tool job exit 0 có chứng minh coverage đủ?** Không.
17. **ZAP Baseline có gửi active SQLi probes mặc định?** Không, chủ yếu spider và passive analysis.
18. **ZAP Baseline không báo SQLi là bằng chứng patch tốt?** Không.
19. **Spider có gửi HTTP requests thật?** Có; scope và side effects phải được kiểm.
20. **Vì sao `host.docker.internal` có thể không kết nối?** Phụ thuộc Docker networking và server binding.
21. **Có nên mở app ra public network cho ZAP kết nối?** Không; dùng mạng lab cô lập.
22. **Exit 2 của ZAP Baseline có luôn nghĩa scanner crash?** Không; có thể là WARN theo packaged scan.
23. **Một alert biến mất có chắc là fixed?** Không; có thể do scope/rule/report drift.
24. **CI xanh mà class `*IT` không chạy là gì?** Security regression chưa được thực thi.
25. **Vì sao không nuốt mọi scan error?** Sẽ biến scan incomplete thành cảm giác an toàn giả.
26. **False positive khác scan incomplete thế nào?** FP có evidence bác detector; incomplete là chưa đo đủ.
27. **Một fix đã verified trên H2 có tự chứng minh production deploy?** Không; còn artifact/environment correspondence.
28. **Raw ZAP report có thể upload PR công khai?** Không mặc định, có nguy cơ chứa secrets.
29. **Metadata nào cần giữ?** Source, test, scanner/rules/queries, target digest, run/owner/time.
30. **Vì sao không bắt buộc active ZAP ở production?** Không an toàn, thiếu quyền và không cần cho lab regression.
31. **Khi nào được chốt FIXED_VERIFIED?** Patch, red→green, scan integrity, đúng artifact và reviewer evidence.
32. **Mục tiêu cuối bài?** Sửa đúng nguyên nhân, chống tái phát và quét lại theo năng lực thực của mỗi công cụ.

## 39. Checklist trước khi bàn giao kết quả

- [ ] Lab nằm trong phạm vi được cấp phép, chỉ có H2 memory và dữ liệu giả.
- [ ] Version JDK/Spring Boot/Maven/các scanners đã được ghi lại.
- [ ] Không dùng production DB, secrets hoặc customer accounts.
- [ ] Bản vulnerable có direct SQL concatenation đúng như mô tả.
- [ ] `LAB-ALLOW-01`/`LAB-ALLOW-02` PASS để xác minh setup.
- [ ] `LAB-NEG-01` FAIL đúng invariant trước sửa.
- [ ] Test không đỏ vì route, JDK hoặc H2 setup bị hỏng.
- [ ] Root cause xác định được từ `@RequestParam` đến `JdbcTemplate.query`.
- [ ] Fix dùng SQL placeholder và JDBC bind parameter.
- [ ] Không chỉ dựa blacklist hoặc escaping thủ công.
- [ ] `LAB-NEG-01` PASS sau patch với cùng expected behavior.
- [ ] `LAB-NEG-02` xử lý apostrophe như dữ liệu, không gây parser error.
- [ ] `LAB-FAIL-01` vẫn trả HTTP 400 khi thiếu tham số.
- [ ] Maven/JUnit report chứng minh test class và method thực sự đã chạy.
- [ ] Không coi `mvn test` xanh khi `ProductQuerySecurityIT` bị skip.
- [ ] Semgrep rule/target/revision và parser health được ghi nếu chạy.
- [ ] Semgrep heuristic có positive/negative rule fixtures.
- [ ] CodeQL database extraction/query health được ghi nếu chạy.
- [ ] Nếu CodeQL không phát hiện, điều này được mô tả như detector limitation.
- [ ] Không dùng 0 SAST alerts thay source/test verification.
- [ ] ZAP chỉ quét lab/staging đúng scope/permission.
- [ ] Không chạy active ZAP ngoài phê duyệt.
- [ ] ZAP passive vẫn có spider traffic và cần kiểm side effects.
- [ ] ZAP đã chạm API hoặc báo discovery gap.
- [ ] ZAP Baseline 0 SQLi không được gọi là bằng chứng sửa SQLi.
- [ ] ZAP report/sensitive logs chỉ được lưu restricted.
- [ ] Before/after source refs và scanner versions rõ ràng.
- [ ] Source/route coverage được kiểm tương đương trước–sau.
- [ ] Finding delta phân biệt fix, detector drift, coverage loss.
- [ ] New findings có owner/triage, không che bằng suppression rộng.
- [ ] Evidence ledger chứa observed outputs, không placeholder giả làm PASS.
- [ ] CI phân biệt test fail, scan fail, incomplete và security risk.
- [ ] Reviewer chốt `FIXED_VERIFIED` theo đúng code path/artifact.
- [ ] Những SQL sinks và business risks chưa đo được ghi thành gaps.
- [ ] Regression test được giữ trong pipeline để ngăn lỗi tái phát.
- [ ] Worker không chỉnh các file project khác ngoài Markdown/YAML đã giao.
- [ ] Chưa thực hiện vòng Content QA chuyên môn STEP 6.

## 40. Tài liệu chính thức để tự đối chiếu

Các nguồn dưới đây giúp kiểm tra ngữ nghĩa API và giới hạn tool với phiên bản cụ thể khi thực hành:

- **Spring JdbcTemplate và parameter binding:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **Spring Boot testing/`@SpringBootTest`:** https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html
- **Spring Boot SQL initialization:** https://docs.spring.io/spring-boot/how-to/data-initialization.html
- **Semgrep rule syntax:** https://semgrep.dev/docs/writing-rules/overview
- **Semgrep custom rule testing:** https://semgrep.dev/docs/writing-rules/testing-rules/
- **CodeQL CLI với database/query packs:** https://docs.github.com/en/code-security/tutorials/customize-code-scanning/analyze-code
- **CodeQL Java/Kotlin security query help:** https://codeql.github.com/codeql-query-help/java/
- **ZAP Baseline/passive scan và exit codes:** https://www.zaproxy.org/docs/docker/baseline-scan/
- **ZAP Full Scan (active mode, cần quyền):** https://www.zaproxy.org/docs/docker/full-scan/
- **OWASP SQL Injection Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html
- **OWASP Web Security Testing Guide:** https://owasp.org/www-project-web-security-testing-guide/

**Lưu ý:** CLI, query suites, Semgrep pattern semantics và Spring Boot/JDBC signatures có thể thay theo phiên bản. Khi thực hành, ghi chính xác các versions và kiểm bằng `--help`/API docs được duyệt. Đừng suy một ví dụ heuristic đơn giản là rule bảo mật hoàn chỉnh.

**Kết luận:** Một bản vá chỉ đáng tin khi có **bằng chứng phát hiện lỗi trên baseline, thay đổi đúng root cause, cùng regression test phân biệt được trước–sau, và phép quét lại có health/coverage rõ ràng**. Trong lab này, người học chứng minh SQL injection được ngăn bằng parameter binding và MockMvc/H2, dùng Semgrep/CodeQL để rà source/query behavior, và dùng ZAP Baseline để quan sát runtime một cách thụ động — không gán sai năng lực phát hiện SQLi cho ZAP passive. Việc giữ **source refs, scanner versions, expected/observed results, reviewer decision và residual gaps** giúp CI/CD ngăn tái phát mà không tạo cảm giác an toàn giả.
