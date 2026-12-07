# Chuẩn bị dự án thử và lựa chọn bộ quy tắc Semgrep phù hợp

## 1. Vì sao cần chuẩn bị dự án thử trước khi chọn ruleset?

Trong quy trình DevSecOps, việc chạy một lệnh `semgrep scan` và nhận hàng chục cảnh báo không đủ để chứng minh chất lượng của kiểm tra SAST. Một bộ quy tắc có thể không hỗ trợ ngôn ngữ chính của dịch vụ, chỉ tìm các lỗi phong cách, bỏ sót đường mã quan trọng, hoặc báo nhầm nhiều đến mức đội phát triển quen với việc bỏ qua. Ngược lại, một kết quả **0 findings** có thể đến từ việc công cụ không quét vào thư mục mã nguồn, cấu hình rule sai hoặc scan bị lỗi.

Giải pháp là tạo **dự án thử nghiệm có kiểm soát**, gồm vài trường hợp cố ý không an toàn và vài trường hợp an toàn về cùng một chủ đề; sau đó chọn ruleset phù hợp và chứng minh nó phát hiện đúng những gì đã được thiết kế để phát hiện. Đây là cách đánh giá **khả năng phát hiện, độ chính xác, phạm vi và chi phí vận hành** trước khi đưa rule vào CI/CD.

Bài thuộc chương **SAST với Semgrep** của module `DEVSECOPS_SAST_DAST`. Mục tiêu module là phân biệt phân tích bảo mật tĩnh **SAST** và kiểm thử động **DAST**, biết chọn kỹ thuật phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, thực hành đọc/xác minh cảnh báo, xử lý cảnh báo sai và tích hợp công cụ **Semgrep, CodeQL, OWASP ZAP** vào quy trình phát triển.

Các ví dụ dùng **Java/Spring Boot** của một hệ thống học tập giả định; dữ liệu, tên lớp, tài khoản và endpoint đều dành cho môi trường thử nghiệm. Bài cũng chỉ ra cách mở rộng lựa chọn rule khi repository chứa JavaScript/TypeScript, YAML, Dockerfile hoặc các ngôn ngữ khác.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định mục tiêu, phạm vi, môi trường và tập tình huống kiểm chứng cho dự án SAST thử nghiệm.
2. Chuẩn bị mã mẫu **positive (có pattern cần phát hiện)** và **negative (không nên bị rule báo)**, không cần khai thác hệ thống thật.
3. Cài và kiểm tra phiên bản Semgrep theo toolchain được phê duyệt; phân biệt cấu hình từ Registry với ruleset cục bộ.
4. Chọn rule theo ngôn ngữ, framework, lớp lỗ hổng, nguồn dữ liệu, sink, mức phơi lộ và chính sách sản phẩm.
5. Đọc output Semgrep, xác minh findings bằng code review và test phù hợp; tách false positive, false negative với coverage gap.
6. Kiểm thử một custom Semgrep rule bằng các marker `ruleid` và `ok`, hiểu giới hạn của pattern matching và taint analysis.
7. Thiết kế baseline, ngưỡng quality gate, quyền runner và báo cáo CI/CD minh bạch.
8. Biết khi nào cần bổ sung CodeQL để phân tích luồng phức tạp hoặc ZAP để xác nhận hành vi HTTP.

## 2. Semgrep là gì, phát hiện được gì và không tự khẳng định được gì?

**Semgrep** là công cụ phân tích mã tĩnh dùng các quy tắc để tìm mẫu cú pháp, cấu trúc và trong một số chế độ là đường di chuyển dữ liệu có khả năng gây rủi ro. Một rule thường xác định ngôn ngữ áp dụng, mẫu hoặc phương thức phân tích, thông báo và độ nghiêm trọng của finding.

| Công cụ/phương pháp | Phù hợp nhất | Không tự chứng minh |
| --- | --- | --- |
| **Semgrep SAST** | Mẫu code/cấu hình có nguy cơ; review nhanh PR; rules nội bộ; một số taint flows tùy engine/rule | Code path production thật sự reachable và mọi authz/business condition đều sai |
| **CodeQL SAST** | Truy vấn phân tích mã và các luồng dữ liệu xuyên hàm/lớp trong phạm vi model/query | Proxy, network, runtime profile, business context ngoài mô hình |
| **OWASP ZAP DAST** | Response HTTP, session, header, một số lỗi trên ứng dụng đang chạy | Mọi endpoint/role/state được exercise hoặc mọi sink trong source được kiểm |
| **Unit/integration test** | Hành vi nghiệp vụ, status và hậu điều kiện với fixture có chủ đích | Toàn bộ các đầu vào và cấu hình production |
| **Code review** | Chính sách, trust boundaries, tác động, false positive | Thay thế hoàn toàn kiểm tra tái lập trong CI |

Semgrep **thấy mã nguồn**, không cần gửi payload để thao tác dữ liệu thật. Nhưng mã có thể được tái cấu trúc, rule có thể không hỗ trợ framework tùy biến, và cấu hình khác nhau giữa môi trường test/production. Vì vậy **finding là tín hiệu cần triage**, còn kết luận lỗ hổng phụ thuộc đường mã, dữ liệu không tin cậy, biện pháp kiểm soát, scope và bằng chứng.

### 2.1. SAST không phải SCA và secret scanning toàn diện

- **SAST** tìm hành vi/mẫu code đáng nghi, ví dụ nối chuỗi SQL hoặc gọi hàm không an toàn.
- **SCA** đối chiếu phiên bản dependency với advisory/CVE; chỉ Semgrep SAST không thay SBOM và phân tích dependency graph.
- **Secret scanning** tìm vật liệu xác thực bị lộ trong mã/lịch sử hoặc artifact; có thể có quy tắc phát hiện secret, nhưng không đủ để kết luận credential còn hiệu lực hay đã bị thu hồi.
- **IaC/container scanning** đánh giá misconfiguration và image/dependency qua công cụ/quy tắc thích hợp; không được mặc định mọi Semgrep Java rule sẽ đọc và kiểm hết Dockerfile, Kubernetes hoặc cloud IAM.

Trong bộ môn `DEVSECOPS_SAST_DAST`, lựa chọn đúng công cụ là một phần của bài học: **không ép một rule Semgrep đảm nhận rủi ro mà chỉ runtime test hoặc SCA mới quan sát đủ**.

### 2.2. Mục tiêu kỹ thuật và mục tiêu học tập khác nhau

Với dự án học tập, ta có thể cố ý tạo một mẫu code cần được Semgrep phát hiện. Nhưng không nên biến code cố ý không an toàn thành ứng dụng public; test fixture chỉ chạy ở môi trường cô lập. Khi dùng ruleset thật cho sản phẩm, cần đo **độ chính xác và độ bao phủ trên chính codebase**, không chỉ trên một ví dụ được thiết kế để làm rule match.

## 3. Thiết kế phòng thử nghiệm an toàn và có thể tái lập

### 3.1. Phạm vi thử nghiệm đề xuất

Giả sử repository đào tạo tên `learning-security-lab`, gồm một API Spring Boot nhỏ:

- Endpoint tìm bài nộp theo tiêu đề để minh họa truy vấn SQL.
- Endpoint đọc bài nộp theo ID để phân biệt lỗi code pattern và lỗi authorization logic.
- Endpoint trả nội dung HTML để thảo luận output encoding.
- File cấu hình cho một profile development và một profile staging giả định.
- Bộ test rule Semgrep và các fixture Java nhỏ, không chứa credential thật.

Đây là **cấu trúc minh họa trong bài học**, không phải chỉ thị tạo các file ngoài phạm vi nhiệm vụ hiện tại:

```text
learning-security-lab/
├── README.md
├── pom.xml
├── src/
│   ├── main/java/example/learning/
│   │   ├── SubmissionController.java
│   │   ├── SubmissionService.java
│   │   └── SubmissionRepository.java
│   ├── main/resources/
│   │   ├── application.yml
│   │   └── application-staging.yml
│   └── test/java/example/learning/
│       └── SubmissionSecurityTest.java
├── rules/
│   ├── java-jdbc-string-concat-review.yml
│   └── java-jdbc-string-concat-review.java
├── reports/                  # Đầu ra chạy thử, không commit secrets
└── .semgrepignore             # Chỉ khi cần và đã review
```

Không phải mỗi project Semgrep đều cần Maven hoặc Spring. Với dự án Node.js, ta sẽ chọn fixture JS/TS và các rule liên quan sink của JavaScript; với IaC, cần các file YAML/Terraform có cấu hình tương ứng. **Dự án thử phải giống bề mặt công nghệ cần bảo vệ**.

### 3.2. Điều kiện cô lập

| Thành phần | Lựa chọn trong lab | Không được làm |
| --- | --- | --- |
| Repository | Repo test hoặc nhánh học tập riêng | Thêm mã cố ý lỗi vào nhánh deploy production |
| Dữ liệu | Học viên, bài nộp và token **giả** | Dùng tài khoản hoặc PII thật |
| Cơ sở dữ liệu | H2/PostgreSQL test instance với fixture | Kết nối DB production |
| Runner | Local VM/container hoặc CI runner không có secret | Cấp cloud deploy token cho PR code |
| Network | Offline hoặc kết nối hạn chế để lấy tool/rules đã duyệt | Đưa ứng dụng intentionally vulnerable lên Internet |
| Output | Report cục bộ đã khử nhạy cảm | Dán raw code/token vào issue public |
| Công cụ | Semgrep phiên bản rõ ràng và rule có nguồn tin cậy | Chạy script lạ hoặc config tự tải từ PR |

Mục đích phòng thử là đo **khả năng quét và cách triage**, không phải thực hiện khai thác. Các test có thể dùng chuỗi chứa dấu nháy đơn hoặc HTML vô hại để kiểm tra semantic mà không cần payload gây hại.

### 3.3. Preflight cho lab

Trước khi chạy scanner trên một repository được phép sử dụng:

1. Xác định project owner, phạm vi test và nhánh/commit sẽ quét.
2. Ghi **ngôn ngữ thực tế**, phiên bản JDK/Build tool, Spring Boot và module được build.
3. Kiểm tra dữ liệu/secret không bị đưa vào output public; nếu có, xử lý theo quy trình.
4. Chọn toolchain đã được tổ chức duyệt và bản Semgrep CLI có thể chạy trên OS/runner.
5. Giữ version CLI, source của ruleset, rule ID và timestamp trong báo cáo.
6. Bảo đảm test fixtures không được deploy; nếu lưu trong repo, phân vùng `src/test` rõ ràng.
7. Xác định tiêu chí thành công: rule nào phải match, mẫu nào không được báo, giới hạn false positives ra sao.
8. Thống nhất cách ghi trạng thái `scan completed`, `finding confirmed`, `coverage incomplete`, `not applicable`.

## 4. Chọn bản mô phỏng Java/Spring tối giản

### 4.1. Những dependency thực sự cần

Để minh họa Controller–Service–Repository và JDBC query:

- Java/JDK được nhóm phê duyệt (ví dụ Java 21 trong một lab tương thích).
- Spring Boot Web để có `@RestController`.
- Spring JDBC để dùng `JdbcTemplate`.
- Test framework (JUnit 5, Spring Boot Test và Spring Security Test nếu cần kiểm tra quyền).
- Database test local/testcontainer **nếu muốn chạy integration tests**.

Chỉ chạy **Semgrep trên source files** không bắt buộc phải khởi động database hoặc web server. Nhưng khi muốn chứng minh rằng một cảnh báo thực sự ảnh hưởng đến hành vi đang chạy, cần integration test hoặc môi trường DAST phù hợp.

Không chọn phiên bản dependency chỉ vì một vulnerability demo trên mạng. Dùng bản Java/Spring đã được dự án phê duyệt và dựng fixture cô lập; đừng làm lab trên thư viện chứa CVE còn có thể reachable từ production.

### 4.2. Model dữ liệu giả

| Bản ghi | Owner | Title | Mục đích |
| --- | --- | --- | --- |
| 101 | studentA | Algebra | Tìm kiếm dương bình thường |
| 102 | studentB | O'Reilly Notes | Kiểm tra dấu nháy đơn như dữ liệu |
| 103 | studentB | Geometry | Kiểm tra đúng owner/tenant scope |

Không có thông tin học viên thật. Các ID là dữ liệu mô phỏng, không phải ID có thể truy cập trong hệ thống đang hoạt động.

### 4.3. Đường dữ liệu cần review

```mermaid
flowchart LR
    A["HTTP request<br/>keyword, authenticated actor"] --> B["Controller<br/>bind input"]
    B --> C["Service<br/>authorization + validation"]
    C --> D["Repository/JdbcTemplate<br/>SQL query sink"]
    D --> E["Test database<br/>student fixture"]
    D --> F["Response DTO<br/>public contract"]
    G["Semgrep static scan"] -.-> B
    G -.-> C
    G -.-> D
    H["API/integration test"] -.-> A
    I["CodeQL flow review"] -.-> D
```

Semgrep tập trung vào dấu hiệu cấu trúc ở **Controller, Service, Repository**, trong khi integration test xác minh authorization, parameter binding và giá trị trả ra. Đặt scanner vào đúng vị trí trong bản đồ luồng dữ liệu giúp người học không nhầm **phát hiện pattern** với **chứng minh exploit**.

## 5. Mẫu lỗi 1: Java JDBC nối chuỗi SQL

### 5.1. Đoạn mã cố ý không an toàn

Ví dụ sau **chỉ dùng để học về pattern**, không triển khai:

```java
@Repository
class SubmissionSearchRepository {
    private final JdbcTemplate jdbc;
    private final RowMapper<SubmissionView> mapper;

    SubmissionSearchRepository(
            JdbcTemplate jdbc,
            RowMapper<SubmissionView> mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    // VULNERABLE DEMO: keyword từ request được nối vào SQL.
    List<SubmissionView> searchUnsafe(String owner, String keyword) {
        String sql = "SELECT id, title, owner_username " +
            "FROM submissions WHERE owner_username = ? " +
            "AND title LIKE '%" + keyword + "%'";
        return jdbc.query(sql, mapper, owner);
    }
}
```

Tham số `owner` được bind, nhưng `keyword` vẫn được đưa vào **cấu trúc SQL** bằng phép nối chuỗi. Một rule Semgrep phù hợp có thể nhận diện biểu hiện này. Mức độ rủi ro còn phụ thuộc việc caller có đưa dữ liệu không tin cậy vào `keyword` hay không và đường mã có reachable trên runtime. Khi triage phải theo dõi source→sink thay vì chỉ dựa vào tên hàm `searchUnsafe`.

Không cần chạy input khai thác nguy hiểm để hiểu vì sao nối chuỗi là sai. SQL chứa cú pháp đặc biệt sẽ được parser hiểu khác với một **giá trị được bind**. Đây là vấn đề về ranh giới dữ liệu/cấu trúc, không phải chỉ về những ký tự “lạ”.

### 5.2. Cách sửa bằng parameter binding

```java
@Repository
class SubmissionSearchRepository {
    private final JdbcTemplate jdbc;
    private final RowMapper<SubmissionView> mapper;

    // Constructor được lược bớt trong ví dụ.
    List<SubmissionView> searchSafe(String owner, String keyword) {
        String sql = """
            SELECT id, title, owner_username
            FROM submissions
            WHERE owner_username = ?
              AND title LIKE ?
            """;
        return jdbc.query(
            sql,
            mapper,
            owner,
            "%" + keyword + "%"
        );
    }
}
```

Đối với nghiệp vụ tìm kiếm chuỗi **literal**, ký tự wildcard `%` và `_` cần được escape theo SQL dialect và quy ước tìm kiếm của ứng dụng; việc bind placeholder chỉ giải quyết việc input bị hiểu thành **cú pháp SQL**, không tự định nghĩa hành vi fuzzy search. `owner` cũng phải lấy từ principal đã xác thực, không được tùy ý nhận từ query parameter để cấp quyền.

### 5.3. Test vừa bảo mật vừa bảo toàn chức năng

```java
@Test
void quotedTitleIsTreatedAsData() {
    // Fixture test: bản ghi 102 thuộc studentB.
    List<SubmissionView> forB =
        repository.searchSafe("studentB", "O'Reilly Notes");
    List<SubmissionView> forA =
        repository.searchSafe("studentA", "O'Reilly Notes");

    assertThat(forB).extracting(SubmissionView::id)
        .containsExactly(102L);
    assertThat(forA).isEmpty();
}
```

**Đây là ví dụ integration test**, cần fixture database, import và setup thực tế. Nếu phiên bản lỗi trả exception khi gặp dấu nháy đơn, test trên bản lỗi có thể thể hiện vấn đề; trên bản sửa phải trả đúng dữ liệu. Test không thay thế review đường truyền input qua Controller và kiểm tra authorization của người sử dụng.

### 5.4. Mục tiêu của ruleset cho ví dụ

Một rule pattern đơn giản có thể phát hiện **nối chuỗi trong đối số SQL**. Nhưng những cách viết khác như tạo query ở helper, qua `StringBuilder` hoặc native query của ORM có thể cần rule khác hoặc taint analysis. Đây là lý do trước khi dùng một pack cho toàn ứng dụng phải xác định **đường mã, ngôn ngữ và sink thực sự có mặt**.

## 6. Mẫu lỗi 2: phân quyền đối tượng không thể kiểm chỉ bằng một pattern

### 6.1. Endpoint đọc theo ID

```java
@GetMapping("/api/submissions/{id}")
SubmissionView get(@PathVariable Long id, Authentication auth) {
    return service.getSubmission(id, auth.getName());
}

// Ví dụ Service chưa đủ ràng buộc quyền:
SubmissionView getSubmission(Long id, String actor) {
    return repository.findById(id)
        .map(SubmissionView::from)
        .orElseThrow(() ->
            new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

Một rule thô match `findById` có thể cảnh báo “cần xem authorization”. **Không thể kết luận đây luôn là BOLA**: một số tài nguyên public, một số Service đã gọi policy trước đó hoặc decorator đã áp ràng buộc quyền. Ngược lại, một Service dùng `findByIdAndTenantId` vẫn có thể sai nếu tenant lấy trực tiếp từ client.

### 6.2. Test mà Semgrep không tự thay thế

| Tình huống | Fixture | Kỳ vọng |
| --- | --- | --- |
| Student A xem bài A | A sở hữu bài A, object tồn tại | Allow |
| Student A xem bài B | B sở hữu bài B, object tồn tại | Deny; không lộ dữ liệu B |
| Student B xem bài B | B sở hữu bài B | Allow |
| Guest xem bài B | Chưa xác thực | Deny theo authn policy |
| Teacher đúng lớp | Teacher–course–submission có quan hệ hợp lệ | Theo policy được duyệt |
| Teacher khác lớp/tenant | Không có quan hệ hợp lệ | Deny |

Với lỗi **BOLA/IDOR**, test API/integration trên hai tài khoản và nguồn dữ liệu chính xác là bằng chứng mạnh hơn một pattern matcher chung. Semgrep có thể giúp định vị nơi cần review; CodeQL/custom analysis có thể lần theo dữ liệu; ZAP có thể ghi lại HTTP behavior trong phạm vi đã xác thực. **Chọn ruleset phù hợp không phải cố tự động hóa toàn bộ authorization bằng một rule**.

## 7. Mẫu lỗi 3: output HTML và thông tin chẩn đoán

### 7.1. Ví dụ response HTML có đầu vào người dùng

```java
@GetMapping(value = "/hello", produces = MediaType.TEXT_HTML_VALUE)
String hello(@RequestParam String displayName) {
    // DEMO không an toàn khi dữ liệu có thể là HTML.
    return "<h1>Hello, " + displayName + "</h1>";
}
```

Nếu dữ liệu không tin cậy đi vào HTML text context, nó cần **output encoding đúng ngữ cảnh** hoặc template engine có escaping được cấu hình đúng. Một rule pattern có thể tìm việc ghép chuỗi thành HTML response, nhưng loại bỏ mọi phép nối chuỗi không phải cách sửa tổng quát. Với rich text, URL/attribute/JavaScript context, cách xử lý khác nhau.

Đối chiếu bên phía browser bằng fixture vô hại `<strong>Student</strong>`: nếu màn hình cần hiện văn bản, nó không được tự tạo thẻ HTML `strong`. Semgrep chỉ cho tín hiệu source/sink; test browser/DAST mới xác minh cách DOM render trong runtime.

### 7.2. Ví dụ stack trace bị lộ

```java
@ExceptionHandler(Exception.class)
ResponseEntity<Map<String, String>> unsafe(Exception ex) {
    return ResponseEntity.status(500).body(Map.of(
        "exception", ex.getClass().getName(),
        "message", ex.getMessage()
    ));
}
```

Có thể tạo rule review cho `ex.getMessage()` khi đưa vào HTTP response. Nhưng `getMessage()` cũng có thể được dùng hợp lệ trong log nội bộ được bảo vệ hoặc với exception nghiệp vụ đã chuẩn hóa. **Đừng đánh mọi `getMessage()` là lỗ hổng đã xác nhận**; xem sink và trust boundary.

### 7.3. Vì sao có nhiều fixture?

Một ruleset đủ hữu ích cho dự án Java/Spring có thể cần kiểm tra SQL injection, XSS, thông tin chẩn đoán và một số security configuration. Nhưng:

- **Rule SQL injection** không tìm ra IDOR chỉ vì cùng Controller.
- **Rule XSS** thường không đo được CSP/header do reverse proxy thêm.
- **Rule về exception** có thể không thấy handler từ thư viện khác hoặc gateway.
- **Rule hardcoded secret** không chứng minh credential thực và khả năng bị lạm dụng.

Do đó phải xây **ma trận nguy cơ → bằng chứng → kỹ thuật**, rồi mới chọn pack thay vì bắt đầu từ tên pack phổ biến.

## 8. Chuẩn bị Semgrep CLI và kiểm tra công cụ

### 8.1. Chọn cách chạy theo môi trường

Các lựa chọn thường gặp:

| Cách chạy | Khi phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| CLI cài trong môi trường Python/công cụ dành riêng | Lab local, thử rule nhanh | Phiên bản Python/OS, môi trường độc lập |
| `pipx` hoặc package manager được duyệt | Máy lập trình viên | Nguồn package, phiên bản, cập nhật |
| Image/container Semgrep được duyệt | CI có môi trường cố định | Image digest, không mount secret/host socket |
| GitHub Action/integration do tổ chức quản lý | PR scanning, báo cáo tập trung | Permission, config source, version, policy gate |
| Semgrep platform/managed service | Chính sách tập trung hoặc dashboard | Quyền gửi code/metadata, privacy, tính năng/giấy phép |

Không bắt buộc sử dụng cùng một cách cho mọi nơi. Quan trọng hơn là **biết bản engine, bản rule và phạm vi thực tế**. Một CLI được cài mới nhất trên máy cá nhân và một image cũ trong CI có thể cho kết quả khác nhau.

### 8.2. Ví dụ cài cho lab local

Nếu môi trường đã có `pipx` và chính sách cho phép lấy package:

```bash
pipx install semgrep
semgrep --version
semgrep scan --help
```

Đối với pipeline tổ chức, nên **pin phiên bản công cụ cụ thể đã được phê duyệt**, xác minh nguồn phân phối và kế hoạch cập nhật định kỳ. Lệnh không pin ở đây chỉ để thể hiện các bước làm quen trong lab, **không phải cấu hình supply-chain dành cho production**.

Nếu sử dụng container:

```text
1. Chọn image Semgrep từ nguồn được tổ chức phê duyệt.
2. Pin image bằng digest thay vì tag thay đổi.
3. Mount đúng thư mục source chỉ với quyền cần thiết.
4. Không mount SSH keys, kubeconfig, Docker socket hoặc cloud secrets.
5. Chạy với user không đặc quyền nếu phù hợp runtime.
6. Giới hạn CPU/RAM/network/timeout và ghi scanner version.
```

Không đưa một lệnh `docker run --privileged` vào pipeline quét PR chỉ để Semgrep đọc source. Nếu đang ở Windows, macOS hay Linux, cách cài/vận hành có thể khác; hãy theo hướng dẫn cài đặt của **phiên bản Semgrep mà tổ chức dùng**, không dựa vào một lệnh đã được chép từ bản cũ.

### 8.3. Preflight công cụ và đường quét

```bash
semgrep --version
semgrep scan --help
```

Trước khi đưa vào CI, cần xác minh:

- CLI chạy thành công và thông báo version.
- Ruleset dự kiến có thể load/parse; rule IDs đúng như policy.
- Thư mục mục tiêu có file `.java` và được scanner nhận diện.
- Không có exclude/include làm bỏ sót `src/main/java`.
- Đường output không ghi đè file ứng dụng hoặc chứa secret.
- Nguồn rule ngoài có được phép truy cập, có cache/phiên bản thích hợp?
- Nếu runner offline, dùng **ruleset local đã có sẵn**; không trông chờ Registry online.

### 8.4. Scan test cục bộ lần đầu

Với file ruleset đã được review nằm trong repository lab:

```bash
semgrep scan --config rules/ src/main/java
```

Lệnh chỉ mang tính minh họa cho một project với đường dẫn tương ứng. Nếu chưa có ruleset local, cần chuẩn bị nó trước; không tự động gọi `rules/` là một bộ quy tắc đầy đủ. Các bước ở đây **không được thực thi trên repository người dùng trong nhiệm vụ viết bài**, mà là hướng dẫn cho người học tự thử trong lab được phép.

## 9. Nguồn bộ quy tắc: Registry, auto config và custom rules

### 9.1. Ba phương thức chính

| Nguồn config | Ví dụ | Ưu điểm | Rủi ro/hạn chế |
| --- | --- | --- | --- |
| **Semgrep Registry/curated pack** | `p/default` hoặc pack được duyệt | Khởi đầu nhanh, rules có sẵn | Pack thay đổi theo thời gian, không đúng mọi framework |
| **Auto config** | `--config auto` khi CLI hỗ trợ | Gợi ý rule theo project | Có thể thay đổi selection/coverage; cần truy nguồn version |
| **Local YAML rules** | `--config rules/` | Kiểm soát nội dung, dễ viết fixture | Dễ bỏ sót mẫu hoặc tạo false positive nếu rule đơn giản |
| **Tổ hợp nhiều config** | Nhiều `--config` theo CLI version | Bao phủ nhiều category | Chồng rule trùng, khó triage và tốn thời gian |

Ví dụ cú pháp khảo sát phổ biến:

```bash
# Baseline theo Registry được Semgrep hiện có hỗ trợ.
semgrep scan --config p/default .

# Tự chọn config theo repository (khi có kết nối/phù hợp).
semgrep scan --config auto .

# Đánh giá ruleset nội bộ từ local directory.
semgrep scan --config rules/ .
```

**Cần lưu ý:** alias Registry, nội dung pack và khả năng truy cập mạng/phân quyền có thể thay đổi theo phiên bản, gói sử dụng hoặc policy tổ chức. Không coi `p/default` là danh sách đóng băng của những rule đã đạt audit trong mọi thời điểm. Khi đưa vào quality gate, lưu **rule IDs, version/hash của ruleset và engine version** thực sự dùng.

### 9.2. Ruleset đáng tin nghĩa là gì?

Một ruleset **đáng tin** có ít nhất:

1. **Nguồn rõ ràng:** tác giả, repo, tổ chức quản lý.
2. **Phiên bản cố định khi cần reproducibility:** commit hoặc release tag/digest được phê duyệt.
3. **Ngôn ngữ và sản phẩm hỗ trợ:** Java vs JavaScript, Spring MVC vs Spring WebFlux, SQL library thực.
4. **Metadata hữu ích:** rule ID ổn định, thông điệp, severity, category/CWE nếu phù hợp.
5. **Kiểm thử dương/âm:** phát hiện được mẫu mục tiêu và không báo quá nhiều code hợp lệ.
6. **Review thay đổi:** rule mới, rule xóa, severity đổi và suppressions cần theo policy.
7. **Quyền CI an toàn:** PR chưa review không tự thay nguồn mandatory ruleset để làm pipeline xanh.

Nếu ruleset đến từ một URL hoặc service ngoài, còn phải xem cách tổ chức cho phép **truyền source/metadata** và quy trình cập nhật supply chain. Không tải và thực thi config/plugin bất kỳ với secrets của runner.

### 9.3. Severity của Semgrep có phải rủi ro cuối cùng?

Không. Một rule mang severity `WARNING` hoặc `ERROR` phản ánh mức độ quan tâm theo **cấu hình rule**. Quyết định remediation cần xem:

- Source và sink có thực sự kết nối không?
- Có validation, sanitization, parameterization hoặc authorization thích hợp không?
- Đường mã có reachable trong artifact/môi trường không?
- Dữ liệu có nhạy cảm, Internet-facing hoặc cross-tenant không?
- Có bản vá/biện pháp giảm thiểu không?
- Finding đã được xác minh hay mới là ứng viên review?

Một finding cảnh báo **possible SQL injection** trong code dead path có thể ưu tiên khác với một BOLA đã xác minh trên API production, dù nhãn scanner khác nhau. Ngược lại, không hạ mức rủi ro của một secret thật chỉ vì rule đánh dấu thấp.

## 10. Chọn bộ quy tắc theo rủi ro, ngôn ngữ và framework

### 10.1. Danh mục tài sản và ngôn ngữ trước khi chọn pack

Trước tiên xác định:

| Nguồn mã | Phần mềm thực sự chạy | Rule family nên khảo sát |
| --- | --- | --- |
| `src/main/java` | Spring MVC/Service/JDBC/JPA | Injection, output, unsafe APIs, sensitive data flows |
| `src/main/resources/*.yml` | Spring config profiles | Debug/error exposure, management endpoint exposure, secrets/config |
| `web/src/**/*.ts` hoặc `.tsx` | Frontend React/Vue/Angular | DOM sink, unsafe HTML rendering, client-side auth misuse |
| `scripts/*.sh` | Build/deploy shell | Command construction, unsafe shell flags, secret exposure |
| Dockerfile | Container build | Privileges, base images, exposed services, risky config |
| Kubernetes/Terraform | Hạ tầng và IAM | Dangerous exposure/permissions, network/storage config |
| Dependency manifests | Package versions | Cần SCA/SBOM ngoài SAST khi đánh giá CVE |

Không dùng `p/java` cho `.ts` rồi kết luận frontend đã được quét an toàn. Với repository polyglot, có thể chọn **ruleset chung phù hợp và các pack theo ngôn ngữ/module**, sau đó đo trùng lặp và phạm vi.

### 10.2. Risk matrix cho hệ thống học tập

| Nguy cơ | Tài sản ảnh hưởng | Ưu tiên kiểm tra | SAST có thể làm gì? | Cần bổ sung gì? |
| --- | --- | --- | --- | --- |
| SQL injection | Dữ liệu điểm, bài nộp | Cao nếu HTTP input tới DB sink | Tìm string SQL concatenation, taint source→sink | Repository test và CodeQL nếu flow phức tạp |
| BOLA/IDOR | Hồ sơ học viên, bài nộp | Cao | Flag data access thiếu dấu hiệu scoping; code review | API test A/B cùng tenant và khác tenant |
| Unsafe HTML/XSS | Trang nội dung học tập | Cao theo exposure | Tìm HTML/DOM sink, output encoding omissions | Browser test và ZAP |
| Hardcoded secrets | Cloud/DB/token | Cao nếu credential thật | Tìm literals có dấu hiệu credential | Secret scan, xác minh và revoke/rotate |
| Verbose errors | Cấu hình, internal paths | Tùy nội dung lộ | Tìm exception trả response, config flags | HTTP error response test và proxy checks |
| Path traversal | Upload/download/exports | Cao nếu path từ client | Tìm path join từ input và file sinks | Sandbox file tests, symlink/path resolution |
| SSRF | Fetch URL, webhook, import | Cao theo network | Tìm URL input tới HTTP client sinks | Egress/allowlist policy, integration test |
| Unsafe deserialization | Serialized inputs | Cao tùy type/feature | Tìm API deserialize nguy hiểm | Review format/type allowlist và runtime scope |
| Weak crypto | Password/token/signatures | Cao nếu key/algorithm không an toàn | Tìm API và constant đáng ngờ | Policy review, key handling và integration test |
| CI workflow secrets | Registry/cloud deployment | Cao khi PR không trusted | Tìm workflow patterns/config | Review effective token/IAM/runner permissions |

**Không phải mọi dòng trong bảng đều có pack Semgrep public sẵn có chất lượng tương đương.** Bộ quy tắc phải được chọn từ các rule thật, có ID, ngôn ngữ và rule tests tương ứng. Với BOLA nghiệp vụ hoặc cloud IAM ngoài source, đừng hứa một scan SAST sẽ “chắc chắn tìm được”.

### 10.3. Bảng chấm điểm rule ứng viên

Để so sánh giữa nhiều pack/rule trong pilot, có thể chấm minh bạch:

| Tiêu chí | Cách đánh giá | Gợi ý trọng số mẫu |
| --- | --- | ---: |
| Phù hợp risk/threat model | Trực tiếp giải quyết tài sản và trust boundary quan trọng | 30% |
| Khả năng phát hiện mục tiêu | Pass các positive fixtures, nhận ra biến thể thường gặp | 25% |
| Chất lượng cảnh báo | Ít false positives trên negative và code thật | 20% |
| Khả năng vận hành | Runtime, độ ổn định, tài nguyên, chính sách CI | 10% |
| Khả năng giải thích/sửa | Message có source/sink, hướng dẫn và owner rõ | 10% |
| Quản trị/provenance | Có version, review, license và nguồn tin cậy | 5% |

Đây là **trọng số minh họa**, không phải công thức chính thức của Semgrep. Không dùng tổng điểm để hợp thức hóa một rule **bỏ sót đường rủi ro cao** nếu tổ chức đã đặt hard requirement cho loại lỗi đó.

### 10.4. Quy tắc chọn bản đầu tiên

1. Bắt đầu từ các lớp lỗi **phù hợp công nghệ và có tác động cao**.
2. Chọn số rule đủ ít để đọc được mọi finding trong pilot.
3. Chạy rule trên **fixture positive và negative** trước khi xem codebase thật.
4. Đo false positives theo từng rule và framework/API thực tế.
5. Tạo baseline cho debt cũ; xác định finding mới/chưa triage.
6. Chỉ chọn blocking gate cho rules có bằng chứng chất lượng và chính sách rõ.
7. Bổ sung rule theo tốc độ triage/khả năng sửa thay vì bật hàng trăm rules cùng lúc.

Một cách chọn phù hợp với lab Java là thử **một rule JDBC query concatenation** trước; sau khi thấy rõ giới hạn của pattern, mở rộng sang các taint/injection rules có nguồn được duyệt và rule về cấu hình Spring phù hợp.

## 11. Pilot ruleset: so sánh theo cùng fixture và scope

### 11.1. Thiết kế ba lượt chạy

| Lượt | Config | Mục tiêu | Điều ghi lại |
| --- | --- | --- | --- |
| **A — Baseline** | Pack được duyệt từ Registry | Xem coverage ban đầu của Java/Spring | Rule IDs, findings, runtime, version |
| **B — Focused** | Danh sách rule injection/config đã chọn | Giảm nhiễu theo risk | TP candidates, FP, FN fixtures |
| **C — Custom** | Rule cục bộ cho API/thư viện riêng | Bắt một anti-pattern cụ thể | Rule tests, false positives, owner |

Cần chạy ba lượt trên **cùng commit/fixtures** và toolchain phù hợp. Nếu mỗi lượt đổi commit, loại file hoặc engine, khó biết rule nào tốt hơn. Lưu config source, số file đã scan và các bước skipped; không chỉ ghi số alert.

### 11.2. Ma trận kết quả minh họa

Giả sử lab có bốn tình huống:

| Tình huống | Oracle do người học thiết lập | Pack A | Focused B | Custom C |
| --- | --- | --- | --- | --- |
| JDBC query nối chuỗi trực tiếp | Cần flag | Có alert | Có alert | Có alert |
| JDBC query parameterized | Không nên flag là SQLi | Không | Không | Không |
| BOLA thiếu owner check | Cần test nghiệp vụ, scanner có thể chỉ review | Không | Không | Candidate review |
| Exception message trả response | Cần review disclosure | Có alert | Có alert | Không |

Bảng là **giả lập nhằm hướng dẫn cách so sánh**; không khẳng định những pack cụ thể luôn có những output đó. Người học phải chạy thực trên fixture để điền giá trị observed. Nếu custom rule `findById` báo cả safe và unsafe code, precision thấp, không nên dùng làm gate chặn PR.

### 11.3. Tiêu chí dừng pilot

Không cần đạt “100% phát hiện mọi lỗi web” để bắt đầu có giá trị. Pilot đạt mục tiêu khi:

- Có ít nhất một lớp rủi ro quan trọng được rule phát hiện trong fixture đã định.
- Các negative fixtures phù hợp không bị báo nhầm ở mức làm chặn CI.
- Scanner chạy ổn định và không bỏ sót module nguồn đã chọn.
- Kết quả có rule ID, path, line, message và commit.
- Đội có quy trình triage, sửa, false-positive review và bổ sung regression.
- Những rủi ro ngoài khả năng rule được ghi rõ để giao CodeQL/API/DAST hoặc thủ công.

## 12. Viết một custom Semgrep rule đơn giản cho JDBC

### 12.1. Rule tối giản

Ví dụ `rules/java-jdbc-string-concat-review.yml`:

```yaml
rules:
  - id: java-jdbc-direct-string-concat-review
    languages: [java]
    severity: WARNING
    message: >-
      Review JDBC query/update whose SQL argument is built with
      direct string concatenation. Bind untrusted values as parameters.
    metadata:
      category: security
      technology: [java, spring, jdbc]
      confidence: LOW
    pattern-either:
      - pattern: $JDBC.query($LEFT + $RIGHT, ...)
      - pattern: $JDBC.update($LEFT + $RIGHT, ...)
```

Quy tắc này tìm **phép cộng chuỗi trực tiếp** trong đối số đầu của các lời gọi `query`/`update` tương ứng cú pháp Java; đây chỉ là rule **gợi ý review**, không đủ hiểu liệu `$LEFT`/`$RIGHT` có đến từ nguồn không tin cậy hay không. `severity: WARNING` và `confidence: LOW` nhằm phản ánh giới hạn đó, không đánh giá rủi ro cuối của mọi match. Cần test lại cú pháp/AST pattern bằng **phiên bản Semgrep đang dùng** trước khi đưa rule vào policy.

Không dùng cách viết này để “chứng nhận không có SQL injection”. Nó có thể bỏ sót:

- Query được nối trong biến cục bộ trước khi gọi `jdbc.query(sql, ...)`.
- Xây SQL bằng `StringBuilder`, `String.format` hoặc helper.
- JDBC API khác, `Statement.executeQuery` hoặc native query của ORM.
- Dữ liệu đi qua nhiều hàm/lớp.
- SQL được tạo trong XML, stored procedure hoặc code được generate.

Ngược lại, có thể báo nhầm **nối hai chuỗi hằng** hoặc query shape cố định không chứa input. Đây là nơi cần taint analysis/code review.

### 12.2. Positive/negative fixture cho rule

Ví dụ `rules/java-jdbc-string-concat-review.java`:

```java
class JdbcRuleFixtures {
    void candidate(
            JdbcTemplate jdbc,
            RowMapper<Object> mapper,
            String title) {
        // ruleid: java-jdbc-direct-string-concat-review
        jdbc.query(
            "SELECT * FROM submissions WHERE title = '" +
                title + "'",
            mapper
        );
    }

    void boundValue(
            JdbcTemplate jdbc,
            RowMapper<Object> mapper,
            String title) {
        // ok: java-jdbc-direct-string-concat-review
        jdbc.query(
            "SELECT * FROM submissions WHERE title = ?",
            mapper,
            title
        );
    }
}
```

Đoạn Java là **fixture để parser/rule nhận diện**, không phải chương trình Java chạy độc lập: các imports/constructor và DB setup được lược bớt. Với Semgrep rule testing, marker `ruleid` gắn kỳ vọng **có finding** ở dòng code liên quan, còn `ok` gắn kỳ vọng **không có finding**. Vị trí marker và dạng fixture cần khớp hướng dẫn của bản Semgrep dùng để test.

### 12.3. Chạy rule tests và scan

```bash
# Kiểm tra fixture đánh dấu ruleid/ok trong rules/.
semgrep test --config rules/

# Chạy rule trên code thật của lab và ghi report.
semgrep scan --config rules/ \
  --json --output reports/semgrep-jdbc.json \
  src/main/java
```

Lệnh giả định `reports/` đã được chuẩn bị và CLI hỗ trợ những option tương ứng. Nếu `semgrep test` không nhận fixture vì tên file/vị trí không đúng, hãy sửa layout theo CLI version và kiểm tra test thực sự được discover — **không coi một test runner báo “0 tests” là PASS**.

### 12.4. Vì sao có thể test rule tốt mà vẫn có false negative?

Fixture chỉ có một cách nối chuỗi, vì vậy rule dương/âm có thể đều PASS nhưng bỏ sót phương thức xây SQL qua helper. Khi đánh giá rule cần thêm **variant fixtures**, ví dụ:

| Biến thể | Kỳ vọng của rule đơn giản | Ý nghĩa |
| --- | --- | --- |
| Nối trực tiếp trong `jdbc.query` | Có thể match | Positive case chủ đích |
| Gán SQL vào biến rồi gọi `query(sql)` | Dễ bỏ sót | Negative coverage của rule |
| Parameter binding `?` | Không nên match | Safe coding practice |
| Nối các hằng cố định | Có thể match nhầm | False positive candidate |
| Dữ liệu đi qua helper/overload | Có thể bỏ sót | Cần dataflow/custom review |
| Native SQL trong repository annotation | Không phù hợp mẫu JDBC call | Rule khác |

Đây là **giới hạn thiết kế** của rule, không phải lỗi người dùng. Một rule có thông điệp đúng phạm vi giúp reviewer tin báo cáo hơn một rule hứa “find all SQLi”.

## 13. Semgrep taint analysis: khi cần xem nguồn, sink và sanitizer

### 13.1. Ý tưởng cốt lõi

Pattern rule chỉ hỏi “mã có hình dạng X không?”. Taint rule hỏi “dữ liệu từ **nguồn không tin cậy** có thể chảy tới **sink nguy hiểm** mà không qua cơ chế xử lý phù hợp không?”. Một mô hình gồm:

- **Source:** ví dụ `request.getParameter(...)`, request body/header hoặc input file, trong phạm vi framework được model.
- **Propagation:** gán biến, trả giá trị, truyền qua các hàm.
- **Sink:** ví dụ SQL execution, shell process, unsafe HTML rendering.
- **Sanitizer/validation:** phương pháp loại bỏ hoặc ràng buộc rủi ro *theo ngữ cảnh*, không phải cứ gọi hàm tên `sanitize` là an toàn.

### 13.2. Sơ đồ luồng

```mermaid
flowchart LR
    A["Source: HTTP keyword"] --> B["Controller: @RequestParam"]
    B --> C["Service: composeSearch"]
    C --> D{"Ngữ cảnh đã bảo vệ?"}
    D -->|"Ghép input vào SQL syntax"| E["Sink: JDBC query<br/>review SQL injection"]
    D -->|"Giá trị bind qua ?"| F["Parameterized query<br/>input là data"]
    G["Semgrep taint rule"] -.-> A
    G -.-> E
    H["Integration test"] -.-> F
```

### 13.3. Skeleton taint rule để nghiên cứu

```yaml
rules:
  - id: java-http-param-to-jdbc-review-demo
    languages: [java]
    severity: WARNING
    mode: taint
    message: >-
      Review whether HTTP parameter data reaches a JDBC SQL
      execution API as query text.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.query($SQL, ...)
```

**Cảnh báo quan trọng:** skeleton này không đủ làm SQLi gate thực tế. Nó chưa mô hình được tất cả Spring `@RequestParam`, `@RequestBody`, các service helpers, query builders, các overload của JDBC và **vị trí dữ liệu được bind an toàn**. Nếu coi toàn bộ input liên quan `jdbc.query` là sink, rule có thể báo false positives với parameter binding. Cần đọc tài liệu taint của **engine/version cụ thể**, viết positive/negative fixtures đại diện và ràng buộc sink thật trước khi xem nó là rule production.

Không viết sanitizer tổng quát kiểu “input qua `trim()` thì sạch”; việc xóa whitespace không làm SQL an toàn. Đối với SQL injection, **parameter binding** mới là ranh giới quan trọng. Với HTML, output encoding phải đúng **context**; với file path cần canonicalization/sandbox checks; với SSRF cần allowlist/egress controls.

### 13.4. Giới hạn xuyên hàm/xuyên file

Khả năng theo dõi taint **trong hàm, xuyên hàm hoặc xuyên file**, cũng như framework modeling, có thể khác theo chế độ, engine và giấy phép Semgrep. Không cam kết rằng một bản CLI/ruleset cụ thể sẽ theo mọi Controller→Service→Repository path. Với luồng phức tạp:

1. Đối chiếu tính năng của phiên bản Semgrep đang triển khai.
2. Thử fixture đi qua một hoặc nhiều hàm và module.
3. Kiểm tra result path/trace được scanner thực sự cung cấp.
4. Bổ sung CodeQL query hoặc integration tests nếu Semgrep không bao phủ.
5. Ghi coverage gap thay vì nói `0 findings` nghĩa là code an toàn.

## 14. Kiểm chứng ruleset: một rule tốt cần test dương, test âm và biến thể

### 14.1. Ma trận rule tests

| ID | Input fixture | Expected của rule mục tiêu | Kiểm tra |
| --- | --- | --- | --- |
| RULE-01 | JDBC query nối chuỗi từ biến `keyword` | **Match** | Rule tìm đúng anti-pattern cơ bản |
| RULE-02 | JDBC query dùng placeholder + bound args | **No match** | Không chặn code đã parameterize |
| RULE-03 | String concatenation từ toàn constants | Nên không báo khi rule đã tinh chỉnh | Đánh giá FP trước khi gate |
| RULE-04 | Query được tạo trong helper | Phải ghi khả năng rule bỏ sót | Đánh giá coverage |
| RULE-05 | SQL qua `Statement.executeQuery` | Cần rule tương ứng mới được kỳ vọng match | Đừng suy luận coverage từ rule JDBC |
| RULE-06 | Method `findById` có authorization ở Service | Không tự gán confirmed BOLA | Rule review và behavioral test |
| RULE-07 | Không có authz, Student A thấy tài nguyên B | **API test FAIL** | BOLA không phụ thuộc Semgrep pattern |
| RULE-08 | Exception message chỉ log nội bộ, đã masking | Không tự confirmed disclosure | Cần xem sink |
| RULE-09 | Controller trả raw exception trong JSON | Cần tìm/review | Information disclosure |
| RULE-10 | Quét sai project/module không có file Java | **Scan coverage incomplete** | Không gọi no findings |
| RULE-11 | Rule YAML parse error | **Tool/config error** | Không coi result rỗng là PASS |
| RULE-12 | Ruleset bị PR đổi hoặc xóa rule bắt buộc | **Policy integrity violation/gap** | Dùng ruleset được bảo vệ |

### 14.2. Thế nào là true positive của rule?

Một rule có thể **match đúng pattern** nhưng finding về lỗ hổng lại **không áp dụng**. Ví dụ:

- Rule phát hiện phép nối chuỗi trong câu SQL, nhưng cả hai vế chỉ là constant.
- Rule phát hiện `getMessage()`, nhưng phương thức chỉ xuất hiện trong test hoặc log nội bộ.
- Rule phát hiện `findById`, nhưng authorization đúng đã thực thi ở lớp Service.

Trong rule evaluation, cần phân biệt **pattern match đúng yêu cầu cú pháp** với **security finding đã xác minh**. Nếu rule chỉ được thiết kế để “gợi ý review”, match có thể là true positive của *pattern detector* nhưng không phải confirmed vulnerability.

### 14.3. Quy trình chỉnh rule

1. Ghi finding và vị trí match trên đúng commit.
2. Kiểm tra AST/cấu trúc ngôn ngữ, source và sink.
3. Xác định ca dương cần bắt và ca âm không nên bắt.
4. Thêm fixtures cho false positive hoặc false negative đã tìm thấy.
5. Điều chỉnh rule/pattern với scope hẹp, không suppress cả repo.
6. Chạy lại `semgrep test` và scan trên cùng baseline.
7. Đọc diff của finding IDs, runtime và coverage.
8. Yêu cầu review khi rule mới được chuyển sang quality gate chặn.

Nếu sửa rule làm biến mất finding, phải xác nhận code thật **được sửa** hay chỉ có detector đổi. Không dùng số lượng findings giảm như bằng chứng patch bảo mật đã có hiệu lực.

## 15. Đọc output Semgrep và triage findings

### 15.1. Thông tin cần lấy từ một finding

Khi Semgrep match một rule, báo cáo cấu trúc thường cung cấp các trường về **rule ID, vị trí mã, thông điệp và severity**, tùy format/phiên bản còn có metadata, thông tin fingerprint hoặc trace. Không suy diễn từ một trường duy nhất. Một finding hữu ích để review cần được gắn với:

| Trường triage | Ý nghĩa |
| --- | --- |
| `finding_id` hoặc fingerprint | Theo dõi finding qua nhiều lần scan mà không reset lịch sử |
| `rule_id`, ruleset source/version | Biết chính xác logic nào sinh cảnh báo |
| `path`, `start_line`, `end_line` | Định vị nơi cần xem code |
| `commit_sha`, `scan_id` | Đúng bản mã đã quét |
| `language`, `framework` | Đối chiếu rule với API thực |
| `scanner_severity` | Tín hiệu của rule, chưa phải risk tier |
| `source`, `sink`, `data_flow` nếu có | Giúp đánh giá điều kiện khai thác |
| `reachability`, `authorization_context` | Đường code có hoạt động dưới quyền không tin cậy? |
| `classification` | Confirmed, suspected, FP, N/A hay cần điều tra |
| `remediation_owner`, `due_date` | Có người sửa và thời hạn |
| `verification` | Unit/integration/DAST hoặc code review xác nhận fix |

Nếu output chỉ có một dòng “SQL injection!” mà không có route/source/commit, vẫn có thể dùng nó làm **điểm khởi đầu**, nhưng chưa đủ để đóng hoặc chặn release theo chính sách rủi ro cao.

### 15.2. Ví dụ báo cáo JSON sau một lần scan

Lệnh có thể dùng trong môi trường thử đã chuẩn bị thư mục report:

```bash
semgrep scan \
  --config rules/java-jdbc-string-concat-review.yml \
  --json \
  --output reports/semgrep-result.json \
  src/main/java
```

**Không chép toàn bộ report vào chat/ticket công khai.** Code snippet có thể vô tình chứa access token, URL riêng hoặc dữ liệu nhạy cảm. Hệ thống triage nên trích các trường cần thiết và áp redaction khi lưu hoặc chia sẻ.

Ví dụ **bản ghi đã chuẩn hóa do đội phát triển tự thiết kế**, không phải khẳng định chính xác schema gốc Semgrep:

```yaml
finding_id: "SG-LAB-001"
tool: "Semgrep"
tool_version: "record-actual-cli-version"
rule_id: "java-jdbc-direct-string-concat-review"
ruleset_revision: "reviewed-rule-revision"
source:
  project: "learning-security-lab"
  commit: "fixture-commit-under-test"
  path: "src/main/java/example/learning/SubmissionSearchRepository.java"
  method: "searchUnsafe"
classification:
  scanner_severity: "WARNING"
  confidence: "candidate_review"
  security_status: "needs_investigation"
analysis:
  potential_source: "HTTP keyword"
  potential_sink: "JdbcTemplate.query"
  runtime_reachability: "not_yet_verified"
owner: "lab-backend-reviewer"
next_step: "Verify source-to-sink; compare bound-query regression test"
evidence_ref: "redacted-lab-report"
```

Không dùng `security_status: confirmed` cho mọi rule match tự động. Việc triage là quá trình **xác minh rủi ro thực**, không chỉ chuyển đổi định dạng.

### 15.3. Quy trình 8 bước triage

1. **Kiểm scan health:** lệnh đã chạy xong chưa, config nào, bao nhiêu file, có lỗi parse/scope không?
2. **Kiểm scope:** file thuộc `src/main`/artifact runtime hay chỉ là test fixture/documentation?
3. **Đọc code quanh match:** biến nào đến từ client; có helper, sanitizer, policy không?
4. **Theo source→sink:** xác minh dữ liệu không tin cậy có thể tới API nhạy cảm thực sự.
5. **Xem control:** parameter binding, authorization, allowlist, safe API, output encoding.
6. **Xem runtime impact:** actor, route, tenant, network, dữ liệu và postcondition.
7. **Phân loại:** `confirmed`, `suspected`, `false_positive`, `not_applicable`, `duplicate` hoặc `coverage_gap`.
8. **Hành động:** sửa/test, cải thiện rule, thêm scanner/test khác hoặc ngoại lệ có thẩm quyền và hết hạn.

### 15.4. Phân biệt tình trạng finding và tình trạng tool

| Quan sát | Tình trạng hợp lý | Không được kết luận |
| --- | --- | --- |
| Rule match nối chuỗi, source chưa xác minh | `suspected` | “Chắc chắn SQLi” |
| Taint flow có HTTP input tới SQL string execution và test xác minh | `confirmed` theo bằng chứng | Chỉ cần suppress để CI xanh |
| Rule match hai hằng nhưng không có input ngoài và reviewer xác minh | `false_positive` của rule về nguy cơ | “Scanner vô dụng ở mọi nơi” |
| Semgrep không đọc một module Java do exclude | `coverage_gap` | “Module không có lỗ hổng” |
| Rule config parse error | `tool_error` | “0 findings” |
| ZAP trả 302 login nên chưa tới API | `DAST auth coverage gap` | “Semgrep FP vì ZAP 0 alerts” |
| Dependency có CVE trong runtime | Cần SCA/advisory assessment | “SAST đã xử lý CVE” |

## 16. Đo chất lượng rule bằng positive, negative, precision và recall

### 16.1. Tập mẫu có đáp án độc lập

Để đánh giá một rule candidate, chuẩn bị fixture có **đáp án do người review định nghĩa trước**, không lấy chính kết quả scanner làm ground truth:

- 10 trường hợp có hành vi/pattern rủi ro cần phát hiện trong phạm vi rule.
- 10 trường hợp an toàn không nên bị báo.
- Các biến thể được chia theo cách viết, API, framework và vị trí khác nhau.
- Một phần mẫu không xuất hiện trong khi tác giả rule đang tinh chỉnh để tránh overfitting.

Ví dụ giả định kết quả đánh giá:

| Trạng thái thực tế của fixture | Rule báo | Rule không báo | Tổng |
| --- | ---: | ---: | ---: |
| Có pattern rủi ro theo mục tiêu rule | TP = 8 | FN = 2 | 10 |
| Không có pattern rủi ro | FP = 3 | TN = 7 | 10 |
| **Tổng** | **11** | **9** | **20** |

**Đây là số liệu mô phỏng, không phải benchmark của một Semgrep ruleset có thật.**

### 16.2. Các công thức

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
\mathrm{FalsePositiveRate}=\frac{FP}{FP+TN}
\]

Với dữ liệu giả định:

```text
Precision = 8 / (8 + 3) = 72.7%
Recall    = 8 / (8 + 2) = 80.0%
FPR       = 3 / (3 + 7) = 30.0%
```

**Precision** trả lời: trong các cảnh báo được rule đưa ra, có bao nhiêu là đúng theo ground truth. **Recall** trả lời: trong các trường hợp thuộc mục tiêu cần phát hiện, có bao nhiêu được rule bắt được. **False-positive rate** trả lời: bao nhiêu mẫu an toàn bị báo nhầm.

Không thể suy ra recall từ scan repository khi **không biết tổng số lỗ hổng thực**. Nếu chỉ triage các cảnh báo đã được tool sinh ra, sẽ không quan sát được FN. Cần fixture, manual sampling, code review hoặc các phương pháp khác để ước lượng coverage.

### 16.3. Đo trên codebase thật khác với fixture

Một rule có precision 95% trên 20 mẫu nhỏ vẫn có thể báo sai hàng trăm lần trên repository dùng một API tùy biến. Khi pilot trên code thực, theo dõi:

| Chỉ số | Cách dùng | Cạm bẫy |
| --- | --- | --- |
| Findings/rule/module | Nhận ra rule gây nhiễu | Nhiều findings không đồng nghĩa nhiều vuln |
| Tỷ lệ finding confirmed | Ước lượng hiệu quả triage | Bị ảnh hưởng bởi mẫu được review |
| FP trong review cohort | Cải thiện rule specificity | Không xóa lịch sử khi suppress |
| FN trên known positive fixtures | Đo mẫu rule bỏ sót | Fixture không đại diện mọi đường code |
| Scan duration và resource | Chọn rule phù hợp CI budget | Giảm scope có thể làm nhanh nhưng mất coverage |
| Source coverage | File/module/ngôn ngữ đã scan | “0 alert” do không scan vẫn là 0 |
| Mức độ trùng findings | Gộp Semgrep/CodeQL cùng root cause | Không gộp hai root cause độc lập |
| Thời gian xử lý mỗi cảnh báo | Độ hữu ích cho team | Không ưu tiên số ít alert hơn risk thực |

### 16.4. Không tối ưu bằng cách làm rule im lặng

Một quy trình sai:

1. Chạy pack mới thấy 200 findings.
2. Gắn toàn bộ thành `ignore` để CI xanh.
3. Công bố “0 security issues after remediation”.

Không có bản vá hay xác minh nào xảy ra. Quy trình đúng:

- Phân loại theo **asset, risk, nguồn và sink**.
- Xác minh một cohort có mẫu đại diện.
- Tách finding confirmed khỏi pattern review và FP.
- Tinh chỉnh rule với negative fixtures để giảm nhiễu.
- Gắn owner/plan/expiry cho suppressions hợp lệ.
- Theo dõi debt cũ, ưu tiên lỗi mới, không reset hạn.

Mục tiêu không phải **ít cảnh báo nhất**, mà là **thông tin có độ tin cậy đủ để giúp giảm rủi ro**.

## 17. Kiểm soát phạm vi scan và giới hạn tài nguyên

### 17.1. Đừng quét nhầm thư mục

Một repository Java có thể chứa:

- `src/main/java`: mã ứng dụng vận hành.
- `src/test/java`: unit/integration tests; có intentional vulnerable fixtures.
- `target`/`build`: output đã compile, generated files.
- `node_modules`, `vendor` hoặc source copy từ dependency.
- `docs` và tutorial snippets, không chạy trong runtime.
- Module server khác, frontend hoặc cấu hình hạ tầng.

Không nên đánh tất cả file cùng một mức rủi ro và owner. Với lab, có thể quét riêng **source vận hành**, riêng **fixtures dùng để test rule**, rồi tổng hợp có chú thích. Một rule cần phát hiện intentionally vulnerable fixture trong test không có nghĩa phải mở incident production.

### 17.2. Ví dụ scope rõ ràng

```bash
# Chỉ đánh giá mã Java chạy trong ứng dụng lab.
semgrep scan --config rules/ src/main/java

# Kiểm thử rule bằng fixtures được tổ chức dưới rules/.
semgrep test --config rules/
```

Các lệnh riêng giúp phân biệt **đánh giá code production candidate** với **đánh giá chất lượng detector**. Nếu scan thật cần kiểm tra cấu hình YAML, thay đổi scope/config có chủ đích và báo rõ:

```text
included:
  - src/main/java
  - src/main/resources/application*.yml
excluded_by_approved_policy:
  - target
  - build
  - node_modules
  - generated-test-fixtures
```

Đây là **mô tả scope**, không phải cấu hình `.semgrepignore` đúng cú pháp để áp ngay. Với ignore files, precedence giữa CLI arguments, project ignore, VCS ignore và config có thể thay đổi theo Semgrep version. Cần xác minh **file counts/path coverage thực tế**, không chỉ đọc ignore file.

### 17.3. Khi nào được loại trừ?

| Loại file | Có thể loại trừ nếu... | Cần xem lại nếu... |
| --- | --- | --- |
| Generated code | Không thể chỉnh trực tiếp, source generator có kiểm | Artifact runtime có generated path nguy hiểm |
| Third-party vendored code | Được quản lý qua dependency/provenance controls | Đã chỉnh sửa hoặc có runtime high-risk path |
| Unit test fixtures | Chỉ phục vụ test và có detector test riêng | Test được build/packaged vào production |
| Migration scripts | Không thuộc phạm vi rule web app, có kiểm tra riêng | Script chạy trên DB thật hoặc thao tác dữ liệu nhạy cảm |
| Examples/docs | Không được thực thi trong deployment | CI tự chạy examples hoặc phát hành demo public |
| Build output | Đã scan source và có artifact integrity checks | Generated SQL/templates thay đổi sau source scan |

Loại trừ không có nghĩa “không tồn tại rủi ro”. Nó là một **quyết định phạm vi** phải được phản ánh trong coverage report.

### 17.4. Quản lý độ ổn định và hiệu năng

- Đặt timeout/quota cho CI runner có code chưa tin cậy.
- Giới hạn file nhị phân và input cực lớn theo khả năng scanner.
- Không vô hiệu hóa một lớp rule quan trọng chỉ vì thời gian scan tăng; thử tối ưu scope theo policy, phân tầng quick/complete scan.
- Với monorepo, chạy scan theo changed modules để phản hồi nhanh, và một lượt định kỳ/toàn cục để phát hiện drift hoặc lỗi xuyên module.
- Giữ cache theo **trust tier**, tránh đem artifacts PR sang job có quyền deploy.
- Theo dõi CLI/ruleset upgrades vì parser và finding counts có thể đổi.
- Nếu scanner exit với lỗi/hết hạn, báo **scan incomplete**, không gộp vào “0 findings”.

### 17.5. Chênh lệch kết quả giữa local và CI

Khi developer nói “máy em không có alert” nhưng CI báo:

1. So commit SHA và file paths được quét.
2. So CLI/engine version, ruleset revision và config source.
3. Kiểm include/exclude, generated files, symlinks, working directory.
4. Kiểm module được build/checked-out trong CI.
5. Kiểm kết quả là finding thực, parser warning hay lỗi tool.
6. Với rule mới, chạy fixture test trên cả hai môi trường.

Không kết luận scanner “không ổn định” chỉ vì hai môi trường quét không cùng đầu vào.

## 18. Đưa ruleset thử nghiệm vào CI/CD an toàn

### 18.1. Tách kiểm tra PR và công việc có đặc quyền

Một PR từ fork hoặc branch chưa phê duyệt có thể thay đổi `pom.xml`, code test, shell scripts và scanner config. Ngay cả khi **Semgrep SAST thường không cần build**, job vẫn phải coi source và report là input không tin cậy:

- Dùng runner cô lập/ephemeral, không có production secrets.
- Đặt token/permissions tối thiểu; không OIDC deploy trong job PR.
- Không mount host Docker socket hoặc cloud credentials.
- Ruleset bắt buộc phải đến từ **nguồn trusted**; không để PR tự xóa required rule.
- Output SARIF/JSON được parse như dữ liệu, không thực thi đoạn code từ PR.
- Nếu chạy integration tests, xem `pom.xml`/Gradle plugins là **code có thể thực thi**.
- Job release chỉ chạy từ nguồn và commit đã được phê duyệt theo branch policy.

Một scan có 0 alerts nhưng chạy bằng ruleset tự bị PR thay bằng file trống **không đáp ứng quality gate**.

### 18.2. Workflow học tập tối giản

```yaml
name: semgrep-lab-review
on:
  pull_request:

permissions:
  contents: read

jobs:
  semgrep-lab:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      # Trong hệ thống thật, provision Semgrep bằng image/toolchain
      # được duyệt và pin version/digest. Ví dụ này giả định
      # runner đã có Semgrep CLI trong PATH.
      - name: Check Semgrep CLI
        run: semgrep --version
      - name: Test local rules
        run: semgrep test --config rules/
      - name: Scan Java source
        run: semgrep scan --config rules/ --error src/main/java
```

**Đây là ví dụ lab, không phải production policy hoàn chỉnh.** Vì `rules/` nằm trong checkout PR, tác giả PR có thể thay các rule tests và rule config, do đó kết quả không nên là cổng bảo mật bắt buộc duy nhất. Với pipeline release thật:

1. Lấy mandatory ruleset từ nguồn đã được **bảo vệ/pin** ngoài quyền thay đổi của PR, hoặc tool image đã phê duyệt.
2. Test ruleset riêng và kiểm tra inventory rule IDs/version.
3. Chạy scanner trong job LOW TRUST không có secrets.
4. Tách **tool error** khỏi **finding threshold** theo CLI version; `--error` có thể khiến CLI trả nonzero vì findings.
5. Dùng aggregator có provenance và coverage để quyết định `PASS`, `FAIL` hay `INCONCLUSIVE`.
6. Cấu hình required checks ngoài phạm vi PR tùy khả năng nền tảng.
7. Chỉ sau merge/review mới chạy trusted release với credential/approval phù hợp.

### 18.3. Thiết kế policy gate theo ba kết luận

| Điều kiện | Semgrep scan status | Finding status | Kết luận security gate mẫu |
| --- | --- | --- | --- |
| CLI hoàn tất, ruleset đúng, coverage đủ, không blocker | Completed | Không có confirmed blocker | **PASS trong scope** |
| CLI hoàn tất, finding SQLi đã confirmed P1 | Completed | Confirmed blocker | **FAIL** |
| CLI lỗi parser | Tool error | Chưa biết | **INCONCLUSIVE** |
| CLI quét sai directory | Completed | 0 findings | **INCONCLUSIVE** |
| Rule mandatory bị PR xóa | Policy mismatch | 0 findings | **INCONCLUSIVE** hoặc violation của pipeline policy |
| Finding có false-positive evidence, mọi kiểm tra khác đủ | Completed | FP đã review | Có thể **PASS** |
| Finding chưa triage, policy yêu cầu review trước release | Completed | Suspected | **INCONCLUSIVE**/chặn tạm theo policy |
| Semgrep không alert nhưng API test xác nhận BOLA | Completed | Confirmed violation từ nguồn khác | **FAIL** |

Một tổ chức có thể dùng các nhãn khác, nhưng phải **giữ lý do**. Nếu tool bị hủy, **không viết wrapper `|| true` rồi tự đánh dấu an toàn**. Nếu scan chặn vì finding, giữ report để triage. Nếu report thiếu, không suy từ exit code 0 của một bước khác rằng toàn bộ policy đã chạy.

### 18.4. Baseline và lỗi mới

Khi đưa ruleset vào repository đã có nhiều cảnh báo:

1. Quét baseline trên protected branch/commit cố định.
2. Triage những finding rủi ro cao trước, gắn owner và thời hạn.
3. Lưu fingerprint/canonical ID ổn định, tránh tạo ticket mới mỗi lần đổi line number.
4. Có chính sách riêng cho **new findings** trong PR và **existing debt**.
5. Không cho tác giả PR tự gỡ finding khỏi baseline bằng cách sửa report.
6. Khi sửa một finding, thêm regression test và retest trên đúng build.
7. Sau khi giảm backlog, nâng chất lượng/quy mô ruleset có kiểm soát.

**Không reset deadline của finding cũ chỉ vì đổi pack hoặc Semgrep version.** Nếu một rule mới phát hiện đường lỗ hổng đã có từ trước, đánh giá rủi ro dựa trên tác động thực tế và chính sách triage, không dựa vào tuổi của công cụ.

## 19. Khi nào chuyển từ Semgrep sang CodeQL, ZAP hoặc kiểm thử hành vi?

### 19.1. Ma trận phương pháp

| Đối tượng cần chứng minh | Semgrep | CodeQL | ZAP/API test | Cách phối hợp |
| --- | --- | --- | --- | --- |
| JDBC nối SQL trực tiếp | Pattern rule nhanh | Dataflow nếu query/model phù hợp | Runtime behavior trên DB test | Rule + repository regression |
| Input qua nhiều lớp Java | Taint nếu engine/model hỗ trợ | Có thể phù hợp cho flow phức tạp | Xác minh exposed endpoint | SAST để định vị, API test để xác nhận |
| BOLA/IDOR theo owner/tenant | Gợi ý nơi review | Custom query/logic review có thể hỗ trợ | Tài khoản A/B và state test quan trọng | Policy + integration test là trọng tâm |
| XSS từ DOM sink | Rules Java/JS theo source/sink | Query phù hợp theo ngôn ngữ | Browser/ZAP quan sát DOM/response | Output encoding + test context |
| Exception/stack trace public | Có thể tìm handler/config | Có thể truy ngược code path | Quan sát HTTP response cuối | Scan config + retest qua gateway |
| Source map/header do CDN tạo | Ít thông tin trong Java source | Không nhìn runtime edge | HTTP/browser test tốt hơn | Kiểm config edge và response |
| Credential thật trong artifact | Secret/config signals | Không đủ xác nhận credential còn hiệu lực | Không nên dùng DAST phá hoại để thử secret | Secret scanning + rotate/incident |
| Dependency CVE | SAST có thể thấy API rủi ro | Có thể giúp xem reachability với query phù hợp | Không chứng minh version ảnh hưởng | SCA/SBOM và artifact review |
| CI secret exposure | Workflow review rules | Source security review | Không dùng ZAP thay IAM review | Runner identity/network/trust policy |

### 19.2. Một findings có thể được nhiều công cụ ghi nhận

Ví dụ Semgrep báo nối SQL, CodeQL hiển thị luồng `@RequestParam → Service → JDBC query` và integration test xác minh semantic bất thường với fixture. Không nhất thiết tạo ba ticket độc lập. Có thể lập **một finding canonical về nguyên nhân gốc**, liên kết các nguồn:

```yaml
finding_id: "LAB-INJECTION-001"
root_cause: "Untrusted title appended into SQL query text"
evidence_sources:
  - "Semgrep rule java-jdbc-direct-string-concat-review"
  - "CodeQL flow review, if configured and verified"
  - "Repository integration regression test"
remediation: "Use prepared parameter binding and enforce owner scope"
closure:
  fixed_build: "commit-after-fix"
  semgrep_retest: "completed_in_scope"
  integration_test: "passed"
  human_verifier: "lab-reviewer"
```

Mẫu này chỉ minh họa, **không khẳng định CodeQL đã chạy hoặc finding thật được xác minh**. Nếu CodeQL không được cấu hình, đừng tự điền kết quả thành công. Nếu còn một API khác có root cause độc lập, cần tách việc sửa và test.

### 19.3. Nên chạy ZAP thế nào sau khi chọn rule SAST?

Với ứng dụng Spring lab đã deploy trên staging cô lập:

- Dùng tài khoản test, không dùng token hoặc dữ liệu thật.
- Chỉ quét host/route được phép; active scan cần giới hạn tác động.
- Import OpenAPI hoặc cấu hình context khi cần, không chỉ spider trang chủ.
- Xác minh authentication trước bằng control request có danh tính.
- Với BOLA phải có hai chủ thể và hai tài nguyên khác owner.
- Với finding injection, ưu tiên integration test trên database test và code review; tránh đưa payload phá hoại vào production.
- Lưu trạng thái `scanner completed`, `route covered`, `finding verified` riêng.

**Một ZAP report không có alert không phủ định Semgrep finding** nếu ZAP chưa tới endpoint, chưa đăng nhập hoặc không chạy scenario liên quan.

## 20. Workshop: chọn ruleset theo ba vòng kiểm chứng

### 20.1. Bối cảnh giả định

Nhóm backend nhận nhiệm vụ bảo vệ API nộp bài của nền tảng học tập. Repository có:

- Java/Spring Boot `Controller → Service → JdbcTemplate`.
- Một endpoint tìm bài theo tiêu đề.
- Một endpoint đọc bài theo ID.
- Một handler trả lỗi JSON.
- Một vài file `application*.yml`.
- Frontend riêng không nằm trong phạm vi repository lab.

**Chính sách lab:** ưu tiên phát hiện các dấu hiệu liên quan injection và lộ thông tin, dùng test A/B để kiểm authorization. Không yêu cầu một rule Semgrep tìm mọi loại lỗ hổng.

### 20.2. Bước 1 – Chốt inventory

Điền bảng sau **trước khi scan**:

| Thành phần | Ngôn ngữ | Bề mặt/đầu vào | Sink | Cách xác minh |
| --- | --- | --- | --- | --- |
| SubmissionController | Java | HTTP keyword, ID, authenticated actor | Gọi Service | Code review và MockMvc |
| SubmissionSearchRepository | Java | Keyword qua Service | SQL execution | Semgrep + repository test |
| SubmissionService | Java | Actor/object ID | Data access | A/B authorization test |
| ApiExceptionHandler | Java | Exception | HTTP JSON response | Semgrep review + error contract |
| application.yml | YAML | Runtime config | Spring Boot behavior | Config review + staging response |

Đây là inventory mẫu. Với dự án thật, nhóm cần bổ sung package, owner, module, đường deploy và artifact runtime thay vì chỉ dùng tên file.

### 20.3. Bước 2 – Định nghĩa expected của rule

Chuẩn bị ít nhất:

1. **Ca dương A:** direct string concatenation vào JDBC query.
2. **Ca âm B:** cùng query với bound value `?` và dữ liệu có dấu nháy đơn.
3. **Ca biến thể C:** query được tạo trong helper, để đánh giá giới hạn của rule.
4. **Ca review D:** `findById` nhưng Service đã kiểm ownership, để thử rule authorization heuristics.
5. **Ca review E:** exception message nằm trong HTTP response.

Trước khi chạy, ghi `expected_match` và lý do cho từng rule. Với ca C và D, có thể cố tình đánh dấu `not_covered_by_this_rule` thay vì bóp quy tắc để match mọi loại mã.

### 20.4. Bước 3 – Chạy ba phép đánh giá

**Phép A: kiểm tra rule local**

```bash
semgrep --version
semgrep test --config rules/
```

**Phép B: scan source Java**

```bash
semgrep scan \
  --config rules/java-jdbc-string-concat-review.yml \
  --json \
  --output reports/pilot.json \
  src/main/java
```

**Phép C: khảo sát một pack được duyệt**

```bash
semgrep scan --config p/default src/main/java
```

Các lệnh giả định tool/rules/reports đã được chuẩn bị và Registry access được cho phép. **Không cần gửi code sản phẩm ra dịch vụ bên ngoài** nếu policy tổ chức không cho phép; dùng rule local offline trong trường hợp đó. Hãy ghi scanner version, config ID/hash, commit và file coverage ở cả ba phép.

### 20.5. Bước 4 – So sánh finding đúng cách

Điền bảng:

| Case | Kết quả expected | Rule local observed | Pack observed | Phân loại và hướng xử lý |
| --- | --- | --- | --- | --- |
| JDBC nối chuỗi | Match | Người học điền | Người học điền | Xác minh source→sink |
| JDBC bound params | No match | Người học điền | Người học điền | Nếu match: xem FP |
| Query qua helper | Xem coverage | Người học điền | Người học điền | Cân nhắc taint/CodeQL |
| `findById` có authz | Không tự confirmed BOLA | Người học điền | Người học điền | A/B test |
| Exception đưa vào JSON | Review | Người học điền | Người học điền | Response test |

**Không tự điền “có” cho pack Registry** nếu chưa chạy vì pack và phiên bản có thể thay đổi. Mục tiêu bài tập là biết **đánh giá dựa trên observed evidence**.

### 20.6. Bước 5 – Sửa code và kiểm tra lại

Đối với SQL concatenation:

1. Thay bằng query có placeholders, bind đúng `owner` và `keyword`.
2. Giữ positive test để tiêu đề có dấu nháy đơn vẫn hoạt động.
3. Giữ negative test để user A không đọc kết quả B trái quyền.
4. Chạy lại Semgrep và repository integration test trên commit đã sửa.
5. Nếu finding biến mất nhưng test vẫn sai, không đóng finding.
6. Nếu rule vẫn match một constant-only query, ghi FP candidate và cải thiện rule.

### 20.7. Bước 6 – Quyết định có đưa rule vào CI không?

Một **bản đánh giá** nên gồm:

```yaml
pilot_id: "SEMGREP-LAB-001"
language: "java"
framework: "spring-boot"
project: "learning-security-lab"
source_commit: "fixture-commit-under-test"
scanner:
  tool: "Semgrep"
  cli_version: "record-actual-version"
rulesets:
  - id: "java-jdbc-direct-string-concat-review"
    source: "reviewed-local-rules"
    status: "tested-on-fixtures"
scope:
  included: ["src/main/java"]
  excluded_with_reason: ["build-output", "intentionally-unsafe-test-fixtures"]
evaluation:
  positive_fixtures_verified: "record-actual"
  negative_fixtures_verified: "record-actual"
  false_positive_examples: "record-actual"
  known_coverage_gaps: ["query-built-in-helper"]
decision:
  blocking_gate_ready: false
  rationale: "Low-confidence review rule; refine before blocking"
  owner: "lab-devsecops-team"
next_steps:
  - "Review Registry taint rule with approved provenance"
  - "Add CodeQL/DB integration verification for complex flows"
```

Mẫu **không khẳng định** rule đã chạy thực tế. Những giá trị `record-actual` là chỗ người học điền sau khi quét. Vì rule demo chỉ là heuristic, việc để `blocking_gate_ready: false` là quyết định hợp lý khi chưa có đánh giá độ chính xác/scope đủ vững.

## 21. Case study: tại sao ruleset có nhiều findings không nhất thiết phù hợp hơn?

### 21.1. Ba ứng viên

Nhóm có ba lựa chọn giả định:

- **Pack A:** nhiều rule chung cho Java, đa dạng cảnh báo về style, security và configuration.
- **Pack B:** tập rule tập trung vào injection, output encoding và nhánh API của Spring/JDBC.
- **Pack C:** rule nội bộ rất hẹp nhằm đánh dấu mọi `findById` để review authorization.

Trên cùng commit của một project mẫu, số findings quan sát được giả định:

| Ứng viên | Tổng findings | Review sau kiểm chứng | Ghi chú |
| --- | ---: | --- | --- |
| Pack A | 35 | 4 ứng viên confirmed risk, nhiều review-only | Bao phủ rộng nhưng tốn công triage |
| Pack B | 9 | 4 ứng viên confirmed risk, 2 false positive, 3 needs investigation | Phù hợp risk priority hơn trong pilot |
| Pack C | 26 | Phần lớn `findById` có kiểm authz ở Service | Chỉ nên dùng review-only |

**Tất cả số liệu là ví dụ giả định, không phải kết quả thật của các pack Semgrep.**

### 21.2. Quyết định theo bằng chứng

Không tự chọn Pack B chỉ vì 9 nhỏ hơn 35. Phải kiểm tra:

1. Bốn finding rủi ro được đánh giá cùng source/sink và runtime scope không?
2. Pack B có bỏ sót lớp lỗi quan trọng mà Pack A phát hiện?
3. Pack A có các rule phù hợp cho YAML hoặc CI config nằm ngoài mục tiêu thử?
4. Các cảnh báo trùng nhau có cùng root cause?
5. Tỷ lệ FP và thời gian triage có thể chấp nhận với team không?
6. Có phiên bản ruleset, owner và test để duy trì không?
7. Khi code thay đổi, bộ rule có tiếp tục chạy đủ module không?

Một quyết định có thể là **dùng Pack B làm lớp chặn sau khi đạt tiêu chí chất lượng**, chọn một số rule có giá trị từ Pack A để review thêm và giữ Pack C là informational. Đó là ví dụ **chọn có chủ đích**, không phải “càng ít rule càng tốt”.

### 21.3. Giới hạn quan trọng còn lại

Nếu API đọc bài theo ID không kiểm owner, cả Pack A và B đều có thể không báo. Khi API test xác minh Student A xem được dữ liệu B, đó vẫn là **finding BOLA thật**. Không được hạ mức rủi ro chỉ vì scan SAST không tìm ra. Bộ công cụ có nhiều lớp **bù đắp khả năng quan sát** cho nhau.

## 22. Bài tập tự đánh giá và đáp án định hướng

### Bài 1 – Chọn ruleset cho repository polyglot

Repository có Java/Spring API, React frontend và file Kubernetes YAML. Nhóm chỉ bật một bộ rule Java rồi công bố “toàn hệ thống đã qua SAST”.

**Đáp án:** Không đủ. Cần inventory language/file type, rules tương ứng cho JS/TS và IaC, cùng bổ sung kiểm thử runtime/network. Độ bao phủ phải ghi theo module thay vì một dấu `PASS` chung không có mẫu số.

### Bài 2 – Rule JDBC bắt nhầm

Rule tìm `$JDBC.query($A + $B, ...)` báo khi developer nối hai string literals cố định. Có phải SQL injection đã xác nhận?

**Đáp án:** Chưa. Đó có thể là true positive của **mẫu nối chuỗi** nhưng false positive của **kết luận injection** vì không có untrusted source. Cần code review/fixture và cải thiện specificity hoặc dùng taint rule phù hợp.

### Bài 3 – SQLi không nằm ở đoạn gọi `query`

Code tạo SQL bằng `StringBuilder` trong Service và truyền biến `sql` xuống repository. Rule đơn giản không báo.

**Đáp án:** Đây là **known coverage limitation của pattern rule**. Thêm fixture, tìm rule dataflow/taint thích hợp hoặc dùng CodeQL cùng integration test. Chỉ gọi FN nếu rule **được kỳ vọng** phát hiện mẫu đó trong scope đã chạy.

### Bài 4 – Trùng Semgrep và CodeQL

Semgrep phát hiện query nối chuỗi; CodeQL cũng tìm thấy luồng HTTP input tới cùng sink. Có cần hai remediation tickets?

**Đáp án:** Thường nên có một **canonical finding** cho root cause, nhiều nguồn bằng chứng và một kế hoạch sửa, sau đó retest cả rule/code behavior. Nếu là hai sink hoặc service độc lập, tách task tương ứng.

### Bài 5 – Kết quả scan rỗng

Pipeline xuất `semgrep.json` rỗng nhưng mã thoát báo lỗi vì YAML rule parse fail.

**Đáp án:** **Scan incomplete/tool error**, không PASS và không chứng minh 0 findings. Sửa syntax/config và chạy lại trên đúng commit trước khi quyết định release.

### Bài 6 – PR sửa ruleset để giảm cảnh báo

Một PR đổi rule SQL injection sang chỉ quét `src/test` và loại `src/main/java`. Job Semgrep chạy thành công với 0 alerts.

**Đáp án:** Gate **không đáng tin**: required config/scope đã bị thay đổi bởi source chưa được phê duyệt. Dùng policy/ruleset từ protected source và kiểm coverage so với inventory bắt buộc.

### Bài 7 – Học viên A không đọc được bài B

Test `A GET B` trả `404`, nhưng B cũng không đọc được bài B vì fixture chưa seed.

**Đáp án:** Chưa chứng minh authorization an toàn. Đây là **test precondition/coverage gap**. Seed object B, xác minh owner, thêm positive control B GET B, rồi mới kiểm A GET B.

### Bài 8 – Tự suy recall từ 0 cảnh báo

Trên source thật Semgrep không báo finding. Nhóm công bố recall bằng 100%.

**Đáp án:** Không có cơ sở vì chưa biết **tổng trường hợp rủi ro thật**. Cần positive fixtures, manual sampling hoặc dataset có ground truth để ước lượng FN/recall; đồng thời kiểm scan health và file coverage.

### Bài 9 – Nâng rule severity

Một rule heuristic `findById` sinh nhiều findings. Nhóm đổi severity thành `ERROR` để “quét nghiêm hơn”.

**Đáp án:** Severity không nâng độ chính xác của rule. Cần xác minh authorization context, thêm negative fixtures và đặt rule informational/review-only đến khi đủ tin cậy; blocking dựa trên confirmed risk và chính sách.

### Bài 10 – Semgrep không báo XSS nhưng browser có lỗi

Java API trả JSON; frontend dùng `innerHTML` với nội dung không tin cậy. Scan chỉ chạy `src/main/java`.

**Đáp án:** Frontend nằm ngoài scan scope; không phải bằng chứng Java rule “đã kiểm XSS toàn hệ thống”. Quét JS/TS với rule phù hợp và kiểm browser DOM/output encoding.

### Bài 11 – Quét bản cũ

Semgrep chạy trên commit A, nhưng build phát hành là commit B có thay đổi Service. Cổng đánh `PASS` vì không có P1 trong report A.

**Đáp án:** **INCONCLUSIVE** cho B nếu policy yêu cầu exact-build evidence. Quét lại đúng B hoặc dùng cơ chế bằng chứng được phê duyệt, ghi commit/ruleset/provenance.

### Bài 12 – DAST không phát hiện SQLi

Semgrep match SQL query nối chuỗi ở route sau login. ZAP không thấy lỗi và chỉ scan trang chủ public.

**Đáp án:** DAST **coverage gap**; không suy ra Semgrep false positive. Kiểm source/sink, route auth và dùng integration test trên database giả. Chỉ triage FP khi có bằng chứng rằng luồng rủi ro không tồn tại/đã được bảo vệ phù hợp.

## 23. Checklist hoàn thành bài thử Semgrep

- [ ] Đã biết chính xác repository/branch/commit và quyền được phép kiểm tra.
- [ ] Dự án thử dùng dữ liệu tổng hợp, không nối DB hay credential production.
- [ ] Mọi đoạn code cố ý không an toàn chỉ nằm trong lab/fixture, không deploy public.
- [ ] Có inventory ngôn ngữ, framework, module và source directories thực tế.
- [ ] Có ma trận rủi ro: source, sink, impact, exposed route và kỹ thuật cần bổ sung.
- [ ] Đã ghi Semgrep CLI version, cách cài, nguồn image/toolchain được phê duyệt.
- [ ] Ruleset Registry/local có ID, version/revision, nguồn rõ và review phù hợp.
- [ ] Không coi `--config auto` hoặc `p/default` là ruleset bất biến theo thời gian.
- [ ] Đã thử một rule local cùng với positive fixture và negative fixture.
- [ ] `semgrep test` thực sự discover test cases, không pass giả vì không tìm thấy fixture.
- [ ] Rule SQL query nối chuỗi có ca dương nhưng không báo code parameterized đúng như kỳ vọng.
- [ ] Đã ghi các mẫu mà rule không nhận, ví dụ helper/StringBuilder hoặc API khác.
- [ ] Không dùng rule `findById` đơn giản để khẳng định BOLA trong mọi Service.
- [ ] Có integration test với subject A/B khi đánh giá quyền đối tượng.
- [ ] Có repository test SQL parameter binding với input hợp lệ chứa dấu nháy đơn.
- [ ] Rule phân tích đúng ngôn ngữ, file type và framework/API của sản phẩm.
- [ ] Scope quét tách mã runtime khỏi test fixtures, generated output và vendor code có lý do.
- [ ] Đã kiểm số lượng file/module được scan và trạng thái execution; không chỉ số findings.
- [ ] Có kết luận về TP/FP/FN/coverage gap ở **đúng mức rule được kỳ vọng phát hiện**.
- [ ] Precision/recall chỉ tính trên tập có ground truth, không suy từ report 0 alerts.
- [ ] Có cách review/suppress FP với owner, lý do, scope hẹp và thời hạn xem lại.
- [ ] Có kế hoạch bổ sung CodeQL/DAST/API tests cho đường logic hoặc runtime ngoài khả năng Semgrep.
- [ ] Không nhầm SAST với SCA, secret rotation, IAM review hoặc runtime authorization verification.
- [ ] Scanner output được khử nhạy cảm; không phát tán secrets và snippets chứa PII.
- [ ] CI runner xử lý mã PR không có cloud/deploy secrets, quyền OIDC và host socket nhạy cảm.
- [ ] Mandatory scanner rules không thể bị PR tự xóa/sửa để làm pipeline xanh.
- [ ] CI báo riêng `execution health`, `coverage`, `finding triage` và `gate decision`.
- [ ] Tool error, timeout, rule parse error hoặc quét sai build không được đánh `PASS`.
- [ ] Khi sửa finding, có regression test và retest trên đúng code/deployment được bảo vệ.
- [ ] Ruleset có người bảo trì, kế hoạch cập nhật/rollback và cơ chế kiểm thử lại khi thay đổi.
- [ ] Báo cáo cuối nêu rõ **phạm vi đã kiểm chứng và giới hạn còn lại**, không tuyên bố “không còn lỗ hổng” chỉ vì Semgrep sạch.

**Ghi nhớ:** Chọn bộ quy tắc Semgrep phù hợp bắt đầu bằng **hiểu ngôn ngữ, framework, dữ liệu và đường thực thi của dự án**, sau đó dựng **positive/negative fixtures** để đo rule thực sự bắt được gì. Một ruleset nhiều cảnh báo không nhất thiết tốt hơn ruleset tập trung; một ruleset 0 cảnh báo không chứng minh an toàn nếu scan lỗi hoặc thiếu coverage. Hãy dùng Semgrep để tìm đúng mẫu/source–sink, xác minh bằng review và regression tests, bổ sung CodeQL khi luồng phức tạp và ZAP/API test khi cần quan sát ứng dụng đang chạy. Khi nguồn rule, phiên bản, phạm vi và kết quả triage có thể truy nguồn, SAST mới trở thành cổng CI/CD có giá trị thay vì một dấu xanh hình thức.
