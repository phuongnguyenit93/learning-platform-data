# Theo dấu dữ liệu từ Controller qua Service đến Repository

## 1. Mục tiêu: biết dữ liệu từ request đi tới đâu

Trong ứng dụng **Java/Spring**, một yêu cầu HTTP thường đi từ **Controller** đến **Service**, rồi tới **Repository** và hệ quản trị cơ sở dữ liệu. Mỗi lớp có trách nhiệm khác nhau, nhưng dữ liệu do người dùng kiểm soát có thể đi xuyên suốt cả ba lớp. Khi phân tích bảo mật, chỉ đọc một dòng gọi SQL hoặc một annotation trên Controller thường không đủ: cần biết dữ liệu xuất phát từ đâu, được biến đổi như thế nào, được dùng ở đâu và **kiểm soát bảo mật nào thực sự có hiệu lực**.

Ví dụ, một tham số tìm kiếm được chuyển qua nhiều phương thức có thể bị ghép thẳng vào chuỗi SQL tại Repository. Ngược lại, một tham số được truyền tới câu truy vấn có **parameter binding** có thể không gây SQL injection dù ban đầu vẫn là dữ liệu không tin cậy. Một lỗi khác như **BOLA/IDOR** có thể xảy ra dù câu SQL được tham số hóa đúng: ứng dụng cho phép học viên A đọc điểm của học viên B vì thiếu kiểm tra quyền với bản ghi.

Trong module `DEVSECOPS_SAST_DAST`, kiến thức này phục vụ mục tiêu phân biệt **SAST** (phân tích mã nguồn) và **DAST** (kiểm thử ứng dụng đang chạy), đọc và xác minh cảnh báo, giảm false positive, đồng thời đưa kiểm tra vào CI/CD với **Semgrep**, **CodeQL** và **OWASP ZAP** khi phù hợp.

Sau khi học xong, bạn có thể:

1. Vẽ lại đường truyền dữ liệu Controller → Service → Repository trong dự án Spring MVC/Spring Boot.
2. Xác định **source**, phép biến đổi, điểm kiểm soát, **sink** và ranh giới tin cậy.
3. Phân biệt một luồng SQL injection thực tế với một truy vấn dùng parameter binding an toàn; phát hiện nguy cơ phân quyền ở cấp đối tượng.
4. Giải thích khả năng và giới hạn của Semgrep/CodeQL khi theo dấu dữ liệu qua phương thức, tệp và framework.
5. Triage một finding SAST bằng chứng cứ mã nguồn, test có kiểm soát và kết quả runtime; xây dựng regression test cho CI/CD.

## 2. Kiến trúc ba lớp và đường đi của dữ liệu

### 2.1. Vai trò của từng lớp

| Lớp | Nhiệm vụ thường gặp | Dữ liệu có thể nhận | Câu hỏi bảo mật |
| --- | --- | --- | --- |
| **Controller** | Ánh xạ URL/method; đọc tham số, body, header; gọi Service; tạo response | `@RequestParam`, `@PathVariable`, `@RequestBody`, `@RequestHeader`, multipart | Ai được gọi endpoint? Có kiểm tra cấu trúc/định dạng phù hợp? Danh tính lấy từ nguồn đáng tin nào? |
| **Service** | Điều phối nghiệp vụ, kiểm tra chính sách, transaction, biến đổi dữ liệu | DTO, ID, chuỗi tìm kiếm, thông tin từ SecurityContext | Ai được thao tác **đối tượng cụ thể**? Luồng dữ liệu nào được phép đi tiếp? |
| **Repository** | Truy vấn hoặc ghi CSDL thông qua JPA/Hibernate, Spring Data hay JDBC | Điều kiện tìm kiếm, khóa bản ghi, dữ liệu ghi | Câu truy vấn có binding đúng cách? Có ghép dữ liệu vào cấu trúc SQL/JPQL? Quyền truy cập và giới hạn dữ liệu có được áp dụng? |

Các lớp là **cách tổ chức chương trình**, không tự tạo ra ranh giới tin cậy. Nếu một Controller đã gọi `@Valid` trên DTO, Service và Repository vẫn cần bảo vệ những điểm sử dụng dữ liệu có rủi ro. Nếu Service đã xác minh người dùng đăng nhập, nó vẫn phải xem người đó có quyền đọc/sửa **bản ghi đang được yêu cầu**.

### 2.2. Sơ đồ luồng cần theo dõi

```mermaid
flowchart LR
    Client["HTTP Client<br/>dữ liệu không tin cậy"] -->|"GET /api/grades/search?studentName=..."| C["GradeController<br/>@RequestParam"]
    C -->|"studentName"| S["GradeService<br/>quy tắc nghiệp vụ"]
    S -->|"studentName"| R["GradeSearchRepository<br/>tạo SQL / gọi ORM"]
    R -->|"SQL và tham số"| DB[("Database")]
    A["Spring Security<br/>Authentication / Principal"] -->|"danh tính đã xác thực"| C
    A -. "Chính sách phân quyền" .-> S
```

Tại một luồng cụ thể, hãy đánh dấu:

- **Source**: giá trị có thể bị điều khiển bởi client hoặc thành phần bên ngoài, ví dụ `studentName` lấy từ query string.
- **Propagation**: gán biến, truyền đối số, gọi phương thức, lấy property, mapper DTO → domain, trả về từ helper hoặc đi qua nhiều tệp.
- **Transformation**: chuẩn hóa/chuyển đổi/kiểm tra dữ liệu. Một phép `trim()` hay `toLowerCase()` không biến chuỗi thành an toàn đối với SQL.
- **Sink**: nơi giá trị tác động tới thao tác nhạy cảm, ví dụ `EntityManager.createNativeQuery(...)`, `JdbcTemplate.execute(...)`, chạy lệnh hệ điều hành, tạo đường dẫn tệp hoặc gọi HTTP ra ngoài.
- **Security boundary**: từ dữ liệu ngoài vào máy chủ; từ danh tính người dùng tới tài nguyên của người khác; từ ứng dụng tới DB, filesystem hoặc dịch vụ nội bộ.

**Taint** là cách biểu diễn “dữ liệu có nguồn không tin cậy” trong phân tích tĩnh. “Tainted” không có nghĩa chắc chắn độc hại; ý nghĩa quan trọng là một *đường truyền có thể tồn tại* từ source đến sink mà không có kiểm soát phù hợp với sink đó.

## 3. Nhận diện source trong Spring MVC

Một số source thường gặp:

| Cách nhận dữ liệu | Ví dụ | Lưu ý |
| --- | --- | --- |
| Query parameter | `@RequestParam String keyword` | Do client kiểm soát, kể cả khi UI đã giới hạn input |
| Path parameter | `@PathVariable Long gradeId` | Kiểu `Long` giới hạn dạng số nhưng không chứng minh người dùng có quyền với ID |
| JSON/form body | `@RequestBody SearchRequest request` | DTO có thể bị client gán giá trị bất kỳ trong các trường cho phép bind |
| Header/cookie | `@RequestHeader("X-Region") String region` | Header và cookie do client gửi không mặc định đáng tin |
| File upload | `@RequestPart MultipartFile file` | Tên tệp, content type và nội dung tệp đều cần được xem là không tin cậy |
| Bên ngoài HTTP | Thông điệp Kafka/RabbitMQ, webhook, CSV import, batch job | Worker vẫn có source dù không có Controller HTTP trực tiếp |

Ví dụ Controller nhận dữ liệu:

```java
@RestController
@RequestMapping("/api/grades")
class GradeController {
    private final GradeService service;

    GradeController(GradeService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<GradeDto> search(@RequestParam String studentName) {
        return service.searchByStudentName(studentName);
    }
}
```

Ở đây `studentName` là input từ URL. Spring ánh xạ và chuyển đổi giá trị vào biến Java, nhưng **việc ánh xạ không tự chống SQL injection** ở các lớp phía sau.

### 3.1. Validation và sanitization có giới hạn

`@Validated`, `@Valid`, `@NotBlank`, `@Size` và các ràng buộc Jakarta Validation hữu ích để kiểm tra cấu trúc dữ liệu, hạn độ dài và quy tắc nghiệp vụ. Tuy nhiên:

- `@Size(max = 100)` không tự bảo vệ câu SQL bị ghép chuỗi.
- Regex chỉ chấp nhận một tập ký tự có thể giảm bề mặt input nhưng dễ bỏ sót ngữ cảnh, làm lỗi dữ liệu hợp lệ và **không thay thế parameter binding**.
- HTML escaping là một biện pháp đúng cho **ngữ cảnh xuất HTML**, không phải cơ chế xử lý SQL, đường dẫn tệp hay OS command.
- Chuyển `String` sang `Long` làm giảm phạm vi giá trị nhưng vẫn cần ủy quyền theo bản ghi.

Khi mô tả một sanitizer trong rule SAST, phải hỏi: “Kiểm soát này có loại bỏ nguy cơ **tại sink này** hay không?”. Không đánh dấu mọi hàm mang tên `sanitize` là an toàn theo mặc định.

## 4. Ca thực hành: theo dấu SQL injection qua ba lớp

Xét ứng dụng học tập giả định có chức năng tra cứu điểm theo tên học viên. Đoạn mã sau **cố ý có lỗ hổng** để học cách truy vết; chỉ dùng trong môi trường thực hành được phép.

### 4.1. Controller: source từ HTTP

```java
@RestController
@RequestMapping("/api/grades")
class GradeSearchController {
    private final GradeSearchService service;

    GradeSearchController(GradeSearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Grade> search(@RequestParam String studentName) {
        // (1) Source: người gọi điều khiển studentName
        return service.search(studentName);
    }
}
```

### 4.2. Service: truyền dữ liệu mà không đổi tính tin cậy

```java
@Service
class GradeSearchService {
    private final GradeSearchRepository repository;

    GradeSearchService(GradeSearchRepository repository) {
        this.repository = repository;
    }

    public List<Grade> search(String name) {
        String normalized = name.trim(); // (2) Không phải SQL sanitizer
        return repository.searchByName(normalized);
    }
}
```

### 4.3. Repository: sink nguy hiểm

```java
@Repository
class GradeSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    public List<Grade> searchByName(String studentName) {
        // (3) SQL bị ghép trực tiếp với dữ liệu từ request
        String sql = "SELECT * FROM grades WHERE student_name = '"
                   + studentName + "'";
        return entityManager.createNativeQuery(sql, Grade.class)
                            .getResultList();
    }
}
```

Đường dữ liệu có thể ghi ngắn gọn như sau:

```text
GET /api/grades/search?studentName=<user-controlled>
  └─ GradeSearchController.search(studentName)        [SOURCE]
      └─ GradeSearchService.search(name)
          └─ normalized = name.trim()                [PROPAGATION]
              └─ GradeSearchRepository.searchByName(normalized)
                  └─ sql = "... '" + studentName + "'" [UNSAFE CONCATENATION]
                      └─ EntityManager.createNativeQuery(sql) [SINK]
```

Nếu tên học viên chứa dấu nháy đơn hoặc các ký tự đặc biệt, câu SQL được tạo bằng ghép chuỗi có thể thay đổi cú pháp hoặc điều kiện truy vấn. **Vấn đề nằm ở cách ghép dữ liệu vào SQL**, không nằm ở việc Spring có gọi qua ba lớp hay không. Ở tình huống thực tế, mức độ tác động còn phụ thuộc quyền DB, cách driver xử lý truy vấn, dữ liệu và các lớp kiểm soát khác.

Đường từ Controller đến sink vượt qua nhiều phương thức và tệp. Một rule SAST chỉ tìm chuỗi `createNativeQuery` hoặc `"SELECT" + value` sẽ cho biết “có nơi cần xem lại”, nhưng chỉ mô hình **source–propagation–sink** mới nêu rõ vì sao input ngoài có thể tới được câu truy vấn.

### 4.4. Sửa đúng nguyên nhân: parameter binding

Với JPA/EntityManager, truyền tham số bằng API binding:

```java
@Repository
class GradeSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    public List<Grade> searchByName(String studentName) {
        return entityManager
            .createNativeQuery(
                "SELECT * FROM grades WHERE student_name = ?1",
                Grade.class)
            .setParameter(1, studentName)
            .getResultList();
    }
}
```

Giá trị `studentName` lúc này được bind như **dữ liệu** trong điều kiện truy vấn. Không cần cố “xóa dấu nháy” thủ công. Dù người dùng nhập chuỗi có ký tự đặc biệt, nó vẫn là giá trị tham số, không trở thành cấu trúc lệnh SQL. Hãy dùng cơ chế binding đúng theo thư viện truy cập dữ liệu/driver đang có.

Spring Data JPA cũng hỗ trợ query có named parameter:

```java
interface GradeRepository extends JpaRepository<Grade, Long> {
    @Query("""
           select g
           from Grade g
           where g.studentName = :studentName
           """)
    List<Grade> findByStudentName(
        @Param("studentName") String studentName
    );
}
```

Ví dụ trên giả định entity `Grade` có thuộc tính `studentName`; cần điều chỉnh theo entity model thực tế. Các phương thức truy vấn dẫn xuất như `findByStudentName(...)` cũng có thể phù hợp nếu Spring Data JPA tạo truy vấn theo thuộc tính được khai báo. **Đừng suy luận rằng cứ dùng ORM là chắc chắn an toàn:** JPQL/HQL/native SQL vẫn có thể bị injection nếu tự ghép dữ liệu thành chuỗi câu lệnh.

### 4.5. Không thể bind tên cột hoặc cấu trúc câu SQL như giá trị

Parameter binding dùng cho **giá trị**, không phải để thay tên bảng, tên cột hay từ khóa `ORDER BY`. Nếu client chọn trường sắp xếp, hãy giới hạn bằng danh sách cho phép:

```java
String column = switch (requestedSort) {
    case "name" -> "student_name";
    case "score" -> "score";
    default -> throw new IllegalArgumentException("Unsupported sort key");
};

String sql = "SELECT * FROM grades ORDER BY " + column;
// column chỉ lấy từ các hằng được kiểm soát phía máy chủ.
```

Đây là ví dụ về **allowlist cấu trúc truy vấn**; có thể ưu tiên Criteria API, `Sort`/`Pageable` hoặc cơ chế type-safe của framework khi chúng phù hợp và có giới hạn thuộc tính. Không lấy tên cột trực tiếp từ request rồi nối vào query.

## 5. Cùng đường dữ liệu nhưng rủi ro khác: BOLA/IDOR

Hãy chuyển sang một endpoint xem điểm:

```text
GET /api/grades/42
    Controller: @PathVariable id = 42
        Service: getGrade(id)
            Repository: findById(id)
                Database: grades.id = 42
```

`findById(42)` có thể được Spring Data JPA tham số hóa đúng và **không có SQL injection**. Tuy nhiên, nếu học viên đang đăng nhập không phải chủ sở hữu điểm 42 mà vẫn đọc được dữ liệu, ứng dụng mắc lỗi **Broken Object Level Authorization (BOLA/IDOR)**.

Một thiết kế chỉ cho học viên xem điểm của chính mình có thể ràng buộc cả ID từ request và danh tính được xác thực:

```java
@RestController
@RequestMapping("/api/grades")
class GradeController {
    private final GradeService service;

    GradeController(GradeService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    GradeDto getOne(@PathVariable Long id, Authentication auth) {
        // auth do Spring Security cung cấp sau khi request được xác thực.
        return service.getGradeForStudent(id, auth.getName());
    }
}

@Service
class GradeService {
    private final GradeRepository repository;

    GradeService(GradeRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public GradeDto getGradeForStudent(Long id, String username) {
        Grade grade = repository
            .findByIdAndStudentUsername(id, username)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return new GradeDto(grade.getId(), grade.getScore());
    }
}

interface GradeRepository extends JpaRepository<Grade, Long> {
    Optional<Grade> findByIdAndStudentUsername(
        Long id, String username
    );
}

record GradeDto(Long id, BigDecimal score) {}
```

Đoạn mã minh họa giả định `Grade` liên kết tới entity `Student` có thuộc tính `username` và Spring Security đã cấu hình bắt buộc xác thực cho route này. Nếu hệ thống cho giảng viên xem điểm của lớp mình, cần mô hình hóa **chính sách riêng**, kiểm tra quan hệ giảng viên ↔ lớp ↔ bản ghi và role phù hợp; không nới lỏng tùy tiện phương thức dành cho học viên.

Những điểm phải kiểm tra:

- **Danh tính nguồn tin cậy:** `Authentication`/`SecurityContext` do cơ chế xác thực của server cung cấp, không nhận `username` từ query để quyết định chủ sở hữu.
- **Ủy quyền theo bản ghi:** truy vấn giới hạn kết quả theo `id` **và** người được phép xem; ngoài ra có thể áp dụng `@PreAuthorize` hoặc policy service phù hợp.
- **Giới hạn dữ liệu trả về:** DTO chỉ gồm trường cần thiết, tránh serialize nguyên entity và vô tình lộ quan hệ dữ liệu.
- **Đường thực thi khác:** API export, batch, endpoint giảng viên và thao tác cập nhật cũng phải có kiểm soát tương ứng; bảo vệ một Controller chưa chứng minh mọi đường truy cập được bảo vệ.

**SAST có thể giúp chỉ ra** nhánh service chỉ gọi `findById(id)` và không thấy kiểm soát quyền, nhưng quy tắc chung khó khẳng định toàn bộ chính sách nghiệp vụ. **DAST/API test** với hai tài khoản thử nghiệm A/B là bằng chứng bổ sung thiết yếu.

## 6. Theo dấu luồng dữ liệu qua biến đổi và lời gọi phức tạp

Trong dự án lớn, luồng không nhất thiết là ba lời gọi liên tiếp. Có thể có DTO mapper, interface, Spring proxy, các Service lồng nhau, generic repository, asynchronous event hoặc thư viện nội bộ.

### 6.1. Vấn đề thường gặp

| Mẫu code | Tác động tới quá trình theo dấu | Cách tiếp cận |
| --- | --- | --- |
| `dto.getKeyword()`, mapper/mapstruct | Source được đóng gói vào object khác | Theo trường dữ liệu và hàm mapper thực tế |
| Service gọi qua interface/DI | Phải xác định implementation được inject | Đối chiếu bean, annotation và cấu hình chạy |
| Spring AOP/`@Transactional` proxy | Logic thực thi có thể được bọc bởi proxy | Rà quyền/transaction ở lớp thích hợp, không suy từ annotation đơn lẻ |
| Spring Data method query | SQL có thể do framework sinh từ tên method | Hiểu ngữ nghĩa query, entity relationship, tên method và điều kiện phân quyền |
| Native query, `@Query`, `JdbcTemplate` | Query có thể tạo động hoặc được parameterize | Phân biệt cấu trúc SQL với giá trị bind |
| Reflection, dynamic invocation, custom ORM wrapper | SAST có thể thiếu mô hình luồng dữ liệu | Bổ sung rule/model riêng và test runtime |
| Queue/event hoặc xử lý nền | Dữ liệu rời khỏi HTTP request nhưng vẫn không tin cậy | Theo event payload đến consumer, Repository hoặc sink khác |
| Cache, transaction, batch | Dữ liệu có thể đi qua trạng thái trung gian | Kiểm tra toàn bộ đường đọc/ghi và invalidation |

### 6.2. Ví dụ với một DTO chứa input

```java
record GradeSearchRequest(String name, Integer minScore) {}

@PostMapping("/search")
List<GradeDto> search(@Valid @RequestBody GradeSearchRequest request) {
    return service.search(request);
}
```

Nếu Service gọi `repository.search(request.name())`, source ban đầu là **field của JSON body**, không phải đối số tên `name` tự nhiên xuất hiện ở Repository. Một công cụ taint/data flow cần hiểu `request.name()` mang giá trị không tin cậy. `@Valid` chỉ có ý nghĩa khi DTO khai báo ràng buộc tương ứng, và các ràng buộc đó không thay thế an toàn query.

### 6.3. Theo dõi cả dữ liệu đi ra

Luồng cần kiểm tra không dừng khi SQL chạy thành công:

```text
Repository.find...  →  Grade entity
                       ↓
Service kiểm tra quyền, lọc trường, tính toán nghiệp vụ
                       ↓
Controller trả GradeDto qua Jackson JSON serialization
                       ↓
Client nhận response
```

Đôi khi vấn đề là **lộ dữ liệu hoặc phân quyền sai** khi trả kết quả, không phải injection lúc truy vấn. SAST chỉ tập trung sink truy vấn có thể bỏ sót việc trả toàn bộ entity chứa trường nội bộ, hoặc đường mã thiếu kiểm tra quyền.

## 7. Dùng Semgrep để định vị và truy vết

### 7.1. Bắt đầu bằng cấu hình theo ngôn ngữ và framework

Từ thư mục repository Java/Spring được phép quét, sau khi cài Semgrep theo quy trình của nhóm:

```bash
# Khảo sát rule bảo mật hiện có theo ngôn ngữ và code thực tế.
semgrep scan --config auto --json --output semgrep-java.json .
```

`--config auto` có thể lấy rule từ cấu hình/registry tùy môi trường CLI. Trong hệ thống nội bộ cần kiểm soát nguồn rule, phiên bản và cách dữ liệu quét được xử lý; ưu tiên bộ rule được phê duyệt và cố định phiên bản khi cần tái lập chính xác. Sau khi chạy, xem rule ID, path, dòng, loại phát hiện, dữ liệu source/sink nếu báo cáo có và mức độ tin cậy.

### 7.2. Rule mẫu phát hiện phép ghép ngay tại sink

Ví dụ rule Semgrep tối giản dành cho Java:

```yaml
rules:
  - id: java-jpa-native-query-concatenation
    languages: [java]
    severity: WARNING
    message: >-
      Native SQL is constructed with string concatenation.
      Review whether user-controlled data reaches this query.
    metadata:
      category: security
      cwe: "CWE-89"
    pattern: $EM.createNativeQuery($LEFT + $RIGHT, ...)
```

Rule này nhận diện cách viết **ghép chuỗi trực tiếp trong đối số** của `createNativeQuery(...)`. Nó **không** chắc chắn phát hiện ví dụ ở mục 4.3, vì câu SQL đã được gán vào biến `sql` trước khi gọi hàm. Quy tắc cũng có thể báo khi hai vế chỉ là chuỗi hằng, nên cần xác minh ngữ cảnh. Đây là ví dụ minh họa cho giới hạn *syntax pattern*, không phải ruleset sản xuất hoàn chỉnh.

Các trường hợp kiểm tra rule:

```java
// ruleid: java-jpa-native-query-concatenation
entityManager.createNativeQuery("SELECT * FROM grades WHERE name = '" + name + "'");

// ok: java-jpa-native-query-concatenation
entityManager.createNativeQuery(
    "SELECT * FROM grades WHERE name = ?1", Grade.class
).setParameter(1, name);
```

Để tìm được đường source từ Controller sang Repository, cân nhắc rule **taint mode** mô hình hóa:

- Source: giá trị từ `@RequestParam`, `@RequestBody`, `HttpServletRequest.getParameter(...)` và nguồn dữ liệu ngoài khác.
- Propagator: cách truyền đối số, gán trường, trả về, mapper/helper.
- Sink: SQL/JPQL/HQL ghép chuỗi đến `createNativeQuery`, `createQuery`, các API JDBC thực thi SQL.
- Sanitizer: cơ chế **phù hợp với sink**, ví dụ parameter binding; không đánh dấu `trim()` hoặc regex bất kỳ là sanitizer mặc định.

**Giới hạn quan trọng:** Khả năng phân tích liên thủ tục/liên tệp, độ chính xác source/sink và mô hình thư viện tùy rule, phiên bản và chế độ sản phẩm Semgrep đang dùng. Không khẳng định một taint rule đơn giản luôn theo được từ Controller sang Repository ở ba file. Với nơi phân tích chưa hỗ trợ, bổ sung custom rule tại sink, rà soát thủ công, unit/integration test và kiểm tra trong môi trường chạy.

## 8. Dùng CodeQL để phân tích đường đi dữ liệu

CodeQL dùng bộ trích xuất ngôn ngữ để xây dựng **database từ mã nguồn/build**, sau đó chạy các truy vấn, trong đó có query bảo mật dựa trên data flow/taint tracking. Các query Java phù hợp có thể giúp nhận diện dữ liệu không tin cậy đi tới sink SQL hoặc lệnh hệ điều hành, kể cả qua nhiều phương thức khi các mô hình dữ liệu cho phép.

### 8.1. Điều kiện để kết quả có ý nghĩa

1. **Chọn đúng repo, commit và ngôn ngữ** (`Java`; nếu có Kotlin, kiểm tra phạm vi hỗ trợ của cấu hình tương ứng).
2. **Tạo database với chế độ build phù hợp.** Với dự án Maven/Gradle, kiểm tra CodeQL có thu thập các tệp nguồn, module và generated source cần thiết không.
3. **Chọn query suite bảo mật** theo năng lực xử lý, từ bộ mặc định đến các query mở rộng nếu cần; ghi phiên bản query pack.
4. **Đọc kết quả theo path/flow:** source ở Controller hoặc nguồn tương tự, các bước trung gian ở Service/helper và sink ở Repository.
5. **Kiểm tra giả định của query:** cách nó mô hình hóa Spring annotation, các mapper, thư viện ORM và sanitizer, đặc biệt ở custom wrapper.

Ví dụ ý tưởng đọc một cảnh báo dạng đường đi:

```text
Source: GradeSearchController.search(@RequestParam studentName)
  step 1: GradeSearchService.search(studentName)
  step 2: normalized = name.trim()
  step 3: GradeSearchRepository.searchByName(normalized)
  step 4: sql = prefix + studentName + suffix
Sink:   EntityManager.createNativeQuery(sql)
Risk:   SQL injection, nếu input do client điều khiển
```

Đây là **mẫu đường đi mong muốn để học cách triage**, không phải cam kết rằng mọi phiên bản CodeQL/query sẽ xuất chính xác danh sách bước trên. Kết quả thực tế phụ thuộc khả năng xử lý mã, cấu hình build và các model đi kèm.

### 8.2. Phân biệt nguồn và sink theo từng query

Một query SQL injection có thể mô hình hóa `HttpServletRequest` và `EntityManager`. Một query SSRF lại quan tâm input tạo URL rồi tới `HttpClient`. Một query path traversal theo dữ liệu đến `Files.readString(...)`, `Path.resolve(...)` hoặc API ghi tệp. **Không phải mọi đường client → Repository là SQL injection**, và **không phải mọi query string/đầu vào tìm kiếm đều có lỗi**.

Khi đường thực tế đi qua framework/DSL nội bộ mà CodeQL chưa nhận diện, có thể cần mở rộng data extension/model pack hoặc xây dựng query riêng phù hợp công cụ; trước khi làm, xác định chính xác giới hạn coverage để không tạo thêm rule thiếu căn cứ.

## 9. Xác minh finding và xử lý cảnh báo sai

### 9.1. Quy trình triage một phát hiện SQL injection

| Bước | Câu hỏi | Bằng chứng cần lưu |
| --- | --- | --- |
| 1. Xác nhận mã đích | Finding thuộc commit, nhánh, module, môi trường nào? | Commit, đường dẫn tệp, dòng, rule/query ID |
| 2. Nhận diện source | Tham số đến từ request, webhook, queue hay hằng nội bộ? | Controller/consumer, cách gán dữ liệu |
| 3. Theo từng bước | Input được truyền/biến đổi qua Service, helper, repository ra sao? | Lời gọi và biến trung gian có thể truy vết |
| 4. Kiểm tra sink | Có ghép SQL/JPQL, command, URL, file path không? | Lời gọi API và cách truyền tham số |
| 5. Kiểm tra phòng vệ | Có parameter binding/allowlist/bảo vệ phù hợp không? | Cấu hình framework và code thực thi |
| 6. Đánh giá rủi ro | Đường mã có chạy và có thể tiếp cận? Quyền nào bị ảnh hưởng? | Route, role, nguồn dữ liệu, quyền DB |
| 7. Kiểm thử lại có kiểm soát | Kết quả trước/sau fix có đúng kỳ vọng? | Regression test, log đã che dữ liệu nhạy cảm |

Một ví dụ **false positive**: rule pattern cảnh báo vì `createNativeQuery(...)` nhận một chuỗi SQL được tạo từ các **hằng cố định** ở server, không có dữ liệu không tin cậy. Cũng có thể công cụ chưa nhận biết một API parameter binding tùy chỉnh đang dùng đúng cách. Đánh dấu false positive chỉ sau khi kiểm chứng bằng chứng và phạm vi; **không** gạt bỏ cảnh báo vì “code chạy bình thường” hoặc “đã có @Valid”.

Một ví dụ **false negative**: truy vấn được xây qua nhiều helper hoặc framework wrapper không được mô hình hóa; scanner không báo dù request vẫn có đường tới SQL nối chuỗi. Khi đó cần cải thiện rule/model hoặc bổ sung test; không diễn giải “0 findings” thành “không thể có SQL injection”.

### 9.2. Khác biệt giữa kết quả SAST và DAST

| SAST nhận thấy | DAST/test có thể hỗ trợ | Giới hạn phải nêu |
| --- | --- | --- |
| Dữ liệu `@RequestParam` ghép vào `createNativeQuery` | Kiểm tra response và hành vi của endpoint staging với dữ liệu thử nghiệm có ký tự đặc biệt | Chỉ chạy trong đích được phép; phản hồi lỗi SQL chưa tự chứng minh mọi tác động |
| Service dùng `findById(id)` mà không thấy kiểm tra người dùng | Test hai tài khoản A/B trên cùng loại bản ghi | Logic quyền có thể nằm nơi khác; cần rà toàn bộ middleware/service |
| Repository dùng binding cho giá trị | Xác minh truy vấn trả kết quả đúng với input chứa ký tự đặc biệt | Không chứng minh quyền truy cập dữ liệu đã đúng |
| Scanner không tìm thấy đường Controller → Repository | Tạo integration test và xem log/trace đã khử nhạy cảm | Kết quả “không thấy” có thể do rule hoặc coverage thiếu |

**OWASP ZAP** quan sát ứng dụng web chạy qua HTTP. Nó không tự suy ra mọi đường mã Java, mọi method Service hay nội dung hàng đợi. Khi dùng ZAP, cần đăng nhập đúng role, chọn target staging được cấp phép, biết trạng thái dữ liệu và giới hạn tần suất; active scan có thể gây thay đổi trạng thái ứng dụng nên chỉ chạy khi phạm vi đã được phê duyệt.

## 10. Viết regression test cho hai nhóm lỗi

### 10.1. Kiểm tra parameter binding tại Repository

Trong kiểm thử tích hợp, tạo bản ghi mẫu và truyền tên chứa dấu nháy đơn hoặc các ký tự đặc biệt **là dữ liệu hợp lệ**; xác minh rằng Repository tìm đúng giá trị mà không làm biến đổi cú pháp câu SQL. Kiểm thử này nên dùng cơ sở dữ liệu có hành vi tương ứng môi trường mục tiêu (hoặc môi trường thử nghiệm đủ tương đồng), đặc biệt nếu dùng native SQL.

Mẫu ý tưởng:

```java
@Test
void searchTreatsQuoteAsData() {
    // Fixture có một bản ghi studentName = "O'Neil".
    List<Grade> grades = repository.searchByName("O'Neil");

    assertThat(grades)
        .extracting(Grade::getStudentName)
        .contains("O'Neil");
}
```

Đây là khung test; cần tạo dữ liệu fixture, transaction, cấu hình test database và các import tương ứng. Mục tiêu của test là hành vi mong muốn, **không** gọi một payload phá hoại để chứng minh lỗi trên production.

### 10.2. Kiểm tra BOLA/IDOR bằng tài khoản A/B

Với Spring Boot/Spring Security Test, có thể xây test API sử dụng dữ liệu của hai học viên:

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotReadOtherStudentsGrade() throws Exception {
    // bobGradeId là ID của bản ghi do tài khoản studentB sở hữu.
    mockMvc.perform(get("/api/grades/{id}", bobGradeId))
           .andExpect(status().isNotFound());
}
```

Ví dụ giả định endpoint dùng `404` để tránh tiết lộ sự tồn tại bản ghi. Một hệ thống khác có thể dùng `403` nếu hợp đồng API quy định vậy. **Tiêu chí bảo mật là không trả dữ liệu và không thực hiện hành động trái quyền**, không nhất thiết một mã trạng thái duy nhất. Kiểm tra rằng test tải đầy đủ Spring Security filter/middleware và fixture có ownership đúng; nếu vô hiệu hóa bảo mật trong test thì kết quả không đại diện cho ứng dụng.

## 11. Đưa đường dữ liệu vào CI/CD

### 11.1. Ma trận kiểm tra theo giai đoạn

| Giai đoạn | Hoạt động | Tiêu chí hoàn thành |
| --- | --- | --- |
| Pull request | Chạy Semgrep cho mã Java/Spring; chạy CodeQL khi workflow phù hợp; xem diff ở Controller/Service/Repository | Rule/query chạy trên đúng module, finding mới có owner và căn cứ triage |
| Unit/integration test | Kiểm tra binding query, authorization A/B và các đường lỗi nghiệp vụ | Test thất bại khi mã không bảo vệ đúng; dữ liệu mẫu có thể tái tạo |
| Build/merge | CodeQL phân tích các module Java cần thiết, lưu report gắn commit và phiên bản pack | Không có module bị bỏ sót hoặc build/analysis lỗi mà vẫn báo pass |
| Staging | ZAP hoặc API test theo role, phạm vi rõ ràng; kiểm tra endpoint tương ứng finding | Có bằng chứng hành vi, request/response đã khử nhạy cảm |
| Sau sửa lỗi | Quét lại và chạy hồi quy, đối chiếu đường source–sink trước/sau | Đã sửa nguyên nhân, không chỉ tắt rule hoặc ẩn báo cáo |

Ví dụ lệnh Semgrep trên CI runner có công cụ và rule đã cấu hình:

```bash
semgrep scan --config auto --json --output semgrep-java-results.json .
```

Để có kết quả tái hiện được, tổ chức nên kiểm duyệt và cố định nguồn/phiên bản rule thay vì phụ thuộc vô điều kiện vào một tập rule tự động có thể thay đổi. Với CodeQL, cấu hình **ngôn ngữ, build mode, query suite, nhánh và commit** đồng nhất với bản đang xây; xem thông báo database/build thành công thực tế trước khi kết luận về coverage.

### 11.2. Cơ chế quality gate

Không nên chặn mọi PR chỉ vì có bất kỳ cảnh báo cú pháp nào trong mã cũ. Có thể:

- Bắt đầu bằng **baseline** cho các repository và module thuộc phạm vi; ghi nợ kỹ thuật đã có.
- Ưu tiên **finding mới**, mức nghiêm trọng cao, độ tin cậy đủ tốt, từ đường source–sink thực tế và có owner.
- Yêu cầu triage trước khi dập cảnh báo. Với ngoại lệ, lưu lý do, người duyệt, hạn xem xét lại và liên kết finding.
- Theo dõi cả **tỷ lệ false positive**, thời gian quét và các module đã được phân tích thành công; đừng lấy “0 findings” làm điều kiện duy nhất.
- Mở rộng dần từ SQLi/command injection rõ ràng sang SSRF, path traversal, deserialization và authorization theo rủi ro ứng dụng.

Ví dụ bản ghi truy vết phát hiện đã khử nhạy cảm:

```yaml
finding_id: JAVA-SQLI-001
service: learning-api-example
commit: "commit-id-under-test"
entry_point: "GET /api/grades/search"
source: "GradeSearchController.studentName"
data_flow:
  - "GradeSearchService.search"
  - "GradeSearchRepository.searchByName"
sink: "EntityManager.createNativeQuery"
weakness: "CWE-89"
validation: confirmed
remediation: "Use parameter binding"
retest: pending
owner: "backend-team"
evidence_sanitized: true
```

Trong thực tế, báo cáo cần ghi rule ID, công cụ/phiên bản, môi trường và bằng chứng cụ thể; không đưa mật khẩu, session ID, access token hoặc thông tin cá nhân thật vào artifact CI.

## 12. Bài tập thực hành: tự truy vết một thay đổi ở Spring

Một nhóm thêm API tra cứu bài nộp:

```java
@GetMapping("/api/submissions")
List<SubmissionDto> find(
        @RequestParam String courseId,
        Authentication auth) {
    return submissionService.find(courseId, auth.getName());
}

// Trong Service:
List<SubmissionDto> find(String courseId, String username) {
    return submissionRepository.search(courseId);
}

// Trong Repository:
String sql = "SELECT * FROM submissions WHERE course_id = '" +
             courseId + "'";
```

**Yêu cầu:**

1. Xác định source: `courseId` từ query parameter. `auth.getName()` là thông tin nhận diện từ ngữ cảnh xác thực của server khi Spring Security đã bảo vệ route.
2. Vẽ đường đi: Controller → Service → Repository → câu SQL. Chỉ rõ `courseId` không được thay đổi thành dữ liệu tin cậy qua việc truyền phương thức.
3. Nhận diện **hai vấn đề độc lập**: ghép `courseId` trực tiếp vào SQL (nguy cơ injection) và biến `username` không được dùng trong Service/Repository (nguy cơ thiếu giới hạn dữ liệu theo người có quyền).
4. Đề xuất sửa: bind `courseId` bằng query parameter; ràng buộc kết quả theo `username`/role/quan hệ học viên–khóa học trong chính sách nghiệp vụ.
5. Thiết kế test: input chứa dấu nháy hợp lệ không thay đổi cú pháp; học viên A không đọc được bài nộp riêng của B; test dùng cùng cấu hình xác thực/ủy quyền với bản chạy thực tế.
6. Chọn công cụ: dùng Semgrep/CodeQL để kiểm tra đường source–sink và code phân quyền; dùng API test/ZAP ở staging được phép để kiểm tra hành vi, không suy từ kết quả quét đơn lẻ.

**Đáp án trọng tâm:** Chỉ thay cách tạo SQL là chưa đủ nếu service tiếp tục bỏ qua `username`. Trái lại, chỉ thêm kiểm tra quyền cũng không sửa được câu SQL ghép chuỗi. SAST giúp phát hiện vị trí và đường truyền; kiểm thử hành vi giúp xác minh các điều kiện nghiệp vụ tại runtime.

## 13. Checklist truy vết trước khi xác nhận an toàn

- [ ] Đã xác định repo, module, commit và endpoint/consumer cần phân tích.
- [ ] Biết dữ liệu được lấy từ `@RequestParam`, `@PathVariable`, `@RequestBody`, header, upload hay sự kiện ngoài HTTP.
- [ ] Đã lần theo đối số, DTO, mapper, helper từ Controller qua Service đến Repository.
- [ ] Phân biệt bước biến đổi dữ liệu với sanitizer **đúng ngữ cảnh sink**.
- [ ] Đã nhận diện mọi điểm ghép SQL/JPQL/HQL hoặc sink khác có liên quan.
- [ ] Giá trị đưa vào query dùng parameter binding; tên bảng/cột/sort chỉ dùng các giá trị allowlist được kiểm soát.
- [ ] Service/Repository kiểm tra quyền đối với đúng bản ghi, tenant, lớp học hoặc nghiệp vụ liên quan.
- [ ] Không dùng kết quả tìm kiếm an toàn như bằng chứng duy nhất của việc phân quyền đúng.
- [ ] Finding Semgrep/CodeQL có đường dữ liệu và bằng chứng; các giới hạn phân tích liên tệp/framework đã được ghi nhận.
- [ ] Có regression test với dữ liệu đặc biệt và tài khoản thử nghiệm A/B; nếu dùng DAST, phạm vi được phê duyệt và kết quả đã khử nhạy cảm.
- [ ] CI/CD gắn kết quả với phiên bản mã, ruleset và build; không báo “pass” cho phần mã chưa được phân tích.
- [ ] Đã ghi người xử lý, kết luận triage, biện pháp sửa và kết quả kiểm thử lại.

**Ghi nhớ:** Để hiểu một cảnh báo SAST trong Spring, hãy đi theo **giá trị dữ liệu** qua Controller, Service và Repository, xác định **nguồn – đường truyền – sink – kiểm soát**, rồi phân biệt **an toàn truy vấn** với **đúng quyền truy cập**. Sự kết hợp giữa Semgrep/CodeQL, test phân quyền và kiểm chứng DAST/API trong môi trường được phép giúp chuyển cảnh báo tĩnh thành kết luận bảo mật có căn cứ.
