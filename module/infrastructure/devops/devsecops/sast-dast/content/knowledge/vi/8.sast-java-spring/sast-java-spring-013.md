# Phân biệt lỗi mã ứng dụng với phụ thuộc có lỗ hổng hoặc bí mật bị lộ

## 1. Vì sao phải phân loại đúng phát hiện bảo mật?

Trong một dự án Java/Spring Boot, cùng một lần kiểm tra bảo mật có thể đưa ra ba cảnh báo rất khác nhau:

1. Một phương thức trong `Repository` ghép dữ liệu từ HTTP request thành câu SQL.
2. Một thư viện nằm trong cây phụ thuộc Maven/Gradle được cơ sở dữ liệu tư vấn bảo mật ghi nhận có lỗ hổng.
3. Một khóa API của bên tích hợp bị đưa vào `application.yml`, lịch sử Git hoặc log CI.

Cả ba đều cần được điều tra, nhưng **nguyên nhân, chứng cứ và biện pháp xử lý khác nhau**. Sửa câu SQL không vá thư viện; nâng phiên bản thư viện không thu hồi khóa đã lộ; xóa khóa khỏi phiên bản mã hiện tại không làm khóa đã xuất hiện trong lịch sử Git mất hiệu lực.

Bài học thuộc chương **SAST Java và Spring** của module `DEVSECOPS_SAST_DAST`. Mục tiêu là biết chọn **SAST** để tìm lỗi trong cách viết hoặc sử dụng mã, **SCA (Software Composition Analysis)** để kiểm tra thành phần phụ thuộc và **secret scanning** để phát hiện thông tin xác thực bị lộ; sau đó xác minh kết quả, xử lý cảnh báo sai và đưa các phép kiểm tra phù hợp vào CI/CD. **DAST**, chẳng hạn OWASP ZAP, bổ sung bằng chứng về hành vi của ứng dụng đang chạy khi có endpoint và phạm vi kiểm thử được phép.

### Sau bài này, bạn có thể

- Xác định một cảnh báo bắt nguồn từ **mã ứng dụng**, **phiên bản thành phần phụ thuộc** hay **giá trị bí mật bị lộ**.
- Giải thích vì sao Semgrep/CodeQL, công cụ SCA và secret scanner không có phạm vi phát hiện giống nhau.
- Đọc cây phụ thuộc Maven/Gradle, phân biệt phụ thuộc trực tiếp và bắc cầu, đối chiếu advisory với phiên bản thực tế.
- Xác minh cảnh báo secret mà không làm phát tán giá trị bí mật trong báo cáo hoặc hội thoại.
- Đề xuất biện pháp sửa và kiểm thử lại tương ứng với từng nguyên nhân, kể cả trường hợp nhiều loại rủi ro xuất hiện cùng lúc.
- Thiết kế pipeline và quality gate có thể theo dõi **độ phủ, mức độ ảnh hưởng và cảnh báo sai**.

## 2. Ba lớp phát hiện: SAST, SCA và secret scanning

| Nhóm | Điều gì được phân tích? | Câu hỏi trung tâm | Bằng chứng điển hình | Xử lý ban đầu |
| --- | --- | --- | --- | --- |
| **SAST – lỗi mã ứng dụng** | Mã nguồn và luồng dữ liệu, cách gọi API, cấu hình hoặc mẫu code được rule hỗ trợ | Đường code có thể xử lý dữ liệu không tin cậy theo cách nguy hiểm không? | Tệp/dòng code, đường `source → sink`, rule ID/CWE | Sửa logic, dùng API an toàn, bổ sung validation/phân quyền và regression test |
| **SCA – phụ thuộc có lỗ hổng** | Thành phần phần mềm đã khai báo hoặc giải quyết trong build, cùng thông tin về phiên bản và advisory | Ứng dụng dùng bản thư viện nào, bản đó có nằm trong khoảng bị ảnh hưởng không? | Package identifier, phiên bản resolved, đường phụ thuộc, advisory/CVE | Xác minh applicability, cập nhật/loại bỏ/thay thế dependency, kiểm thử tương thích |
| **Secret scanning – bí mật bị lộ** | Nội dung mã, tệp cấu hình, commit/history và/hoặc artifact/log được phép kiểm tra | Giá trị có khả năng cấp quyền đã xuất hiện ở nơi không phù hợp chưa? | Vị trí xuất hiện, loại secret, phạm vi phân phối; **không chia sẻ giá trị thật** | Thu hồi/rotate credential, kiểm tra mức độ lộ, làm sạch nguồn và phòng tái diễn |

Các nhóm có thể giao nhau. Một số ruleset SAST phát hiện secret hard-code hoặc API từ thư viện đã lỗi thời; một số nền tảng bảo mật cũng tích hợp SCA và secret scanning trong cùng dashboard. **Hãy phân loại theo nguyên nhân và cách khắc phục, không chỉ theo tên sản phẩm phát hiện.**

### 2.1. Bốn điều không nên suy diễn

- **SAST sạch không chứng minh dependency sạch.** Phân tích mã có thể không biết toàn bộ phiên bản thư viện bắc cầu được đóng gói.
- **SCA báo CVE không tự chứng minh CVE khai thác được trong ứng dụng.** Cần kiểm tra bản bị ảnh hưởng, thành phần có được nạp/chạy và điều kiện khai thác.
- **Secret scanner thấy một chuỗi giống token không tự chứng minh đó là credential thật.** Có thể là dữ liệu mẫu, nhưng nên xử lý kín đáo cho tới khi phân loại được.
- **DAST không thay cho cả ba nhóm.** Kiểm thử HTTP chỉ quan sát các đường chạy tiếp cận được; nó có thể phát hiện biểu hiện của lỗi mã, nhưng thường không kiểm kê đầy đủ thành phần và không được phép thử sử dụng credential thật bị lộ.

## 3. Lỗi mã ứng dụng: nguồn gốc nằm ở logic và API được sử dụng

### 3.1. Ví dụ Java/Spring: SQL injection qua Controller → Service → Repository

Giả sử endpoint tìm hồ sơ đăng ký theo email của học viên. Ví dụ sau **cố ý sai** để minh họa cách SAST suy luận đường truyền dữ liệu; không đưa vào ứng dụng thật.

```java
@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentService service;

    EnrollmentController(EnrollmentService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Enrollment> search(@RequestParam String email) {
        return service.searchByEmail(email); // source: HTTP query parameter
    }
}

@Service
class EnrollmentService {
    private final EnrollmentRepository repository;

    EnrollmentService(EnrollmentRepository repository) {
        this.repository = repository;
    }

    List<Enrollment> searchByEmail(String email) {
        return repository.search(email.trim());
    }
}

@Repository
class EnrollmentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Enrollment> search(String email) {
        String sql = "SELECT * FROM enrollments WHERE email = '"
                   + email + "'";
        return entityManager.createNativeQuery(sql, Enrollment.class)
                            .getResultList(); // sink: SQL động
    }
}
```

Đường truyền dữ liệu:

```text
HTTP ?email=...                        [nguồn không tin cậy]
  → EnrollmentController.search(email)
  → EnrollmentService.searchByEmail(email)
  → email.trim()                       [biến đổi, không chống SQL injection]
  → EnrollmentRepository.search(email)
  → "SELECT ..." + email               [ghép chuỗi vào cấu trúc SQL]
  → EntityManager.createNativeQuery    [sink]
```

**Vì sao đây là lỗi mã ứng dụng?** Phương thức trong `Repository` đưa dữ liệu không tin cậy vào cú pháp câu SQL bằng cách ghép chuỗi. Việc đổi phiên bản JPA, Hibernate hay driver **không tự sửa thiết kế nguy hiểm này**. Biện pháp đúng là binding giá trị truy vấn, kèm quyền truy cập và giới hạn dữ liệu phù hợp.

### 3.2. Sửa bằng parameter binding

```java
@Repository
class EnrollmentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Enrollment> search(String email) {
        return entityManager.createNativeQuery(
                    "SELECT * FROM enrollments WHERE email = ?1",
                    Enrollment.class)
                .setParameter(1, email)
                .getResultList();
    }
}
```

Tham số `email` được truyền như **giá trị**, không phải một mảnh cú pháp SQL. Các điều kiện cấu trúc động như tên cột sắp xếp cần allowlist những lựa chọn được máy chủ kiểm soát; không thể xử lý chúng bằng cách bind tên cột như một giá trị thông thường.

Sửa SQL injection **không chứng minh đã sửa phân quyền**. Ví dụ, endpoint trả danh sách điểm của người khác dù query được bind an toàn vẫn có thể mắc **BOLA/IDOR**. Cần xác minh người đang đăng nhập có quyền với khóa học hoặc bản ghi cụ thể; SAST có thể chỉ ra đường code đáng ngờ, còn kiểm thử API với các vai trò thử nghiệm giúp xác nhận logic nghiệp vụ.

### 3.3. Cách xác minh một finding SAST

| Câu hỏi | Điều cần đọc | Ý nghĩa |
| --- | --- | --- |
| Rule cảnh báo điều gì? | Rule ID, CWE, message, vị trí trong code | Hiểu loại vấn đề; nhãn severity chưa đủ kết luận |
| Dữ liệu đến từ đâu? | `@RequestParam`, `@RequestBody`, queue, file import, header | Xác định source có bị bên ngoài kiểm soát không |
| Nó đi qua những đâu? | Controller, Service, mapper, helper, Repository | Kiểm tra đường truyền và các bước biến đổi |
| Nó được sử dụng thế nào? | Query builder, shell, filesystem, HTTP client | Xác định sink cụ thể và cách dữ liệu tác động tới sink |
| Đã có phòng vệ thích hợp chưa? | Parameter binding, allowlist, kiểm tra quyền, API an toàn | Tránh false positive khi có biện pháp đúng ngữ cảnh |
| Nhánh mã có chạy không? | Build, cấu hình bean, route, role, phiên bản triển khai | Ước lượng mức phơi lộ; không đánh đồng mã có mặt với mã có thể tiếp cận |

Semgrep có thể dùng rule theo mẫu hoặc taint analysis; CodeQL có thể dùng truy vấn data-flow/taint tracking theo ngôn ngữ và bộ query. Khả năng theo dõi liên phương thức, thư viện wrapper và API framework phụ thuộc **rule/query, phiên bản và chế độ phân tích**. Một số finding chỉ cho biết API nguy hiểm được gọi, chưa chứng minh có đường truyền dữ liệu có thể khai thác.

Ví dụ lệnh khảo sát SAST trên repository được phép:

```bash
semgrep scan --config auto --json --output semgrep-java-results.json .
```

Trong CI của tổ chức, cần kiểm duyệt nguồn rule, ghi phiên bản và dùng cấu hình lặp lại được. Với CodeQL, phải chọn đúng ngôn ngữ, commit, query suite và build mode cho dự án Maven/Gradle; nếu database không có đủ module cần phân tích, không coi kết quả trống là dấu hiệu an toàn.

## 4. Phụ thuộc có lỗ hổng: thành phần được sử dụng và phiên bản thực tế

### 4.1. Phụ thuộc trực tiếp và phụ thuộc bắc cầu

Ứng dụng Spring thường khai báo dependencies trong `pom.xml` (Maven) hoặc `build.gradle(.kts)` (Gradle). Nhiều thư viện được kéo vào **gián tiếp** bởi framework starter hoặc thư viện khác.

Ví dụ trong Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

Spring Boot parent/BOM hoặc cơ chế dependency management có thể quyết định phiên bản của các thư viện transitively resolved. Vì vậy, **không thể chỉ nhìn đoạn khai báo trên rồi khẳng định mọi phiên bản hiện diện trong gói triển khai**.

Ví dụ cây phụ thuộc **hoàn toàn giả định để học cách đọc**:

```text
learning-api
└── example-client:4.0               (phụ thuộc trực tiếp)
    └── example-parser:1.3            (phụ thuộc bắc cầu)
        └── example-utility:2.1

Advisory mô phỏng: TRAINING-ADV-001 ảnh hưởng example-parser < 1.5
```

Tên package, phiên bản và advisory trên là **dữ liệu minh họa**, không đại diện cho một CVE hoặc sản phẩm có thật. SCA có thể nhận diện `example-parser:1.3` thuộc khoảng bị ảnh hưởng, dù nhóm không khai báo trực tiếp nó. Việc sửa cần kiểm tra dependency path và các lựa chọn: nâng `example-client`, khai báo phiên bản an toàn có tương thích, loại dependency không sử dụng hoặc thay thế thành phần.

### 4.2. Lấy dependency graph đúng với bản build

Với Maven:

```bash
# Chạy trong module Maven cần kiểm tra.
mvn dependency:tree
```

Với Gradle (có thể dùng wrapper của dự án):

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Tên configuration thay đổi theo plugin và module; cần chọn **classpath thực sự liên quan tới bản triển khai**. Đây là lệnh kiểm kê cây dependency, **chưa phải quét CVE**. SCA như OWASP Dependency-Check, OSV-Scanner, tính năng cảnh báo dependency của nền tảng SCM hoặc một công cụ tương đương cần thêm dữ liệu advisory để đối chiếu package/version. Tùy công cụ và loại hệ sinh thái, độ chính xác nhận diện package có thể khác nhau.

Đối với dự án Maven nhiều module, quan sát từng `pom.xml` và BOM/dependency management; với Gradle, xem version catalog, lockfile nếu dùng, resolution strategy và cấu hình `runtimeClasspath`/`testRuntimeClasspath`. Lưu ý shaded JAR, Spring Boot fat JAR/container image hoặc thư viện được đóng gói lại có thể làm việc đối chiếu phiên bản phức tạp hơn.

### 4.3. SBOM có vai trò gì?

**SBOM (Software Bill of Materials)** liệt kê thành phần phần mềm và mối quan hệ của chúng tại một thời điểm, thường theo chuẩn như CycloneDX hoặc SPDX. SBOM giúp truy vết “dịch vụ nào chứa thư viện nào” khi xuất hiện advisory mới. Tuy nhiên:

- SBOM tốt cần được tạo từ **bản build và dependency resolution đúng**; danh sách khai báo thuần túy có thể khác mã được đóng gói.
- SBOM **không tự khẳng định lỗ hổng có thể khai thác**, và không thay thế quét SCA/advisory.
- Không coi một JAR bị nhận diện sai hoặc dependency chỉ dùng trong test là bằng chứng thành phần dễ bị khai thác trong runtime; phải xác minh phạm vi thực tế.
- Lưu SBOM cùng version/commit/artifact để đối chiếu khi có cập nhật bảo mật.

### 4.4. Cách triage một cảnh báo SCA

| Bước | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Nhận diện package | Tên group/artifact hay PURL nào bị báo? Có bị nhầm package không? | Coordinate, loại hệ sinh thái, nguồn metadata |
| Phiên bản thực tế | Phiên bản **resolved** trong build và gói runtime là gì? | Dependency graph, BOM, lockfile, artifact |
| Advisory có áp dụng không? | Khoảng phiên bản ảnh hưởng, nền tảng, module, cấu hình và điều kiện lỗi? | Advisory gốc/maintainer, CVE hoặc mã advisory, thông tin fix |
| Đường phụ thuộc | Thành phần nào đưa package vào? Dùng trong runtime hay chỉ test? | Dependency path và phạm vi build |
| Khả năng tiếp cận | Ứng dụng có gọi chức năng bị ảnh hưởng, có dữ liệu không tin cậy đi vào đó không? | Code path, runtime configuration, usage analysis hoặc test |
| Kế hoạch sửa | Có bản cập nhật an toàn/tương thích hay biện pháp giảm thiểu tạm thời? | Thay đổi dependency, build/test, owner, hạn sửa |

Điểm CVSS trong advisory có thể giúp xếp ưu tiên, nhưng **không thay thế phân tích bối cảnh ứng dụng**. Một thành phần dễ bị tổn thương và được gọi bằng input từ Internet thường ưu tiên hơn thành phần không đóng gói ở runtime; tuy nhiên các lỗ hổng ảnh hưởng lớn vẫn cần xử lý theo chính sách tổ chức, kể cả khi chưa có bằng chứng đường khai thác.

**SCA không tự sửa lỗi mã ứng dụng.** Nếu SAST phát hiện code ghép SQL, nâng thư viện không thay thế việc sửa logic. Ngược lại, nếu một thư viện chứa lỗi ở bên trong mà code ứng dụng gọi đúng API, chỉnh sửa Controller/Repository không nhất thiết giải quyết vulnerability của thư viện.

## 5. Bí mật bị lộ: giá trị có thể cấp quyền đã xuất hiện ở sai vị trí

### 5.1. Những loại secret thường gặp trong Spring

- Mật khẩu cơ sở dữ liệu, mật khẩu tài khoản dịch vụ hoặc khóa dùng ký xác thực.
- API key của hệ thống thanh toán, email, lưu trữ, LMS hoặc nhà cung cấp dịch vụ khác.
- Access token, refresh token, session identifier hoặc credential của tài khoản máy.
- Private key, SSH key, khóa mã hóa, client secret trong OAuth/OIDC.
- Thông tin xác thực trong `application.properties`, `application.yml`, `.env`, tệp test/fixture, mã Java, Dockerfile, tham số build, log và artifact.

Trong nhiều tình huống, **chỉ cần biết giá trị đã đủ để cấp quyền truy cập**, nên cách triage phải tránh chép chính giá trị đó vào ticket, thông báo chat hoặc báo cáo. Secret scanner có thể phát hiện bằng mẫu chuỗi, entropy, định dạng đặc thù hoặc xác minh tính hợp lệ khi được cấu hình; mỗi kỹ thuật có giới hạn và tác động riêng.

### 5.2. Cấu hình Spring: sai và phù hợp hơn

**Ví dụ cố ý sai** (giá trị phía dưới chỉ là placeholder không có hiệu lực):

```yaml
# src/main/resources/application.yml
integrations:
  grading:
    api-key: "<hardcoded-real-key-would-be-here>"
```

Đây là vị trí có nguy cơ lộ secret khi mã được commit, review, build, gửi artifact hoặc được in ra log. Dạng sử dụng cấu hình tốt hơn là **tham chiếu secret do môi trường triển khai cung cấp**:

```yaml
integrations:
  grading:
    api-key: ${GRADING_API_KEY}
```

Trong Spring Boot, cú pháp `${GRADING_API_KEY}` có thể tham chiếu biến môi trường tương ứng. Giá trị thật nên được cung cấp qua secret manager hoặc cơ chế cấp phát có kiểm soát của môi trường triển khai, với quyền truy cập tối thiểu, thời hạn/chu kỳ xoay vòng và tránh log. Bản thân việc dùng biến môi trường **không bảo đảm tuyệt đối an toàn** nếu pipeline in biến, runner có quyền quá rộng hoặc cấu hình đẩy secret tới client.

Một mẫu Java dùng injection cấu hình:

```java
@Component
class GradingClientConfig {
    private final String apiKey;

    GradingClientConfig(
        @Value("${integrations.grading.api-key}") String apiKey) {
        this.apiKey = apiKey;
    }

    String apiKeyForClient() {
        return apiKey;
    }
}
```

Ví dụ chỉ minh họa cách lấy giá trị từ cấu hình; **không** trả API key ra endpoint, không ghi log `apiKey` và không để nó xuất hiện trong `toString()`, exception message hoặc phản hồi HTTP. Trong mã production, ưu tiên API cấu hình và cơ chế client/secret access phù hợp với kiến trúc.

### 5.3. Mật khẩu giả, public key và bí mật thực

Một chuỗi dài có thể là **test fixture**, một phần public key, ID công khai hoặc dữ liệu giả. Không phải mọi chuỗi khớp regex “token” đều là credential. Ngược lại, credential có định dạng tùy biến vẫn có thể bị scanner bỏ sót.

Khi xác minh:

1. Xem **nguồn, loại tệp, commit và ngữ cảnh** nơi cảnh báo xuất hiện, nhưng che giá trị trong kết quả đọc và trao đổi.
2. Hỏi chủ sở hữu credential hoặc dịch vụ quản lý secret về loại và phạm vi quyền; dùng kênh bí mật được phê duyệt nếu cần xác minh.
3. Không gửi thử token lên dịch vụ ngoài, không dùng credential không thuộc quyền kiểm soát của nhóm để “kiểm tra có sống hay không”.
4. Nếu có căn cứ secret thật đã bị lộ, **ưu tiên thu hồi/rotate** và kiểm tra audit log, không chờ hết vòng triage mã nguồn.
5. Nếu xác định chắc chắn là fixture/ví dụ vô hại, ghi lý do và phạm vi ngoại lệ; vẫn tránh tạo mẫu giống khóa thật quá mức cần thiết.

### 5.4. Quy trình xử lý secret đã lộ

| Thứ tự | Hành động | Vì sao cần |
| --- | --- | --- |
| 1 | Xác định chủ sở hữu, loại secret, dịch vụ và quyền mà nó cấp | Đánh giá tác động và nơi thu hồi |
| 2 | **Thu hồi/vô hiệu hóa hoặc xoay vòng credential** theo quy trình sự cố | Giảm nguy cơ sử dụng lại giá trị đã phát tán |
| 3 | Cấp credential mới qua kênh bảo mật; cập nhật dịch vụ và kiểm tra hoạt động | Khôi phục vận hành mà không tạo rò rỉ lần hai |
| 4 | Kiểm tra phạm vi lộ: commit, branch, fork, build log, artifact, cache, container image, backup và bên đã có quyền đọc | Xác định nơi cần làm sạch, giám sát hoặc thông báo |
| 5 | Loại giá trị khỏi nguồn và artifact theo quy trình được phê duyệt; cân nhắc xử lý Git history khi phù hợp | Giảm nguy cơ phát tán tiếp; tôn trọng yêu cầu lưu giữ bằng chứng |
| 6 | Kiểm tra log truy cập/audit, điều tra dấu hiệu sử dụng trái phép, bổ sung phát hiện và phòng tái diễn | Không coi việc xóa file là hoàn tất xử lý sự cố |

**Lưu ý:** Việc sửa lịch sử Git không thu hồi credential, không bảo đảm xóa được mọi bản sao đã clone/fork và có thể ảnh hưởng cộng tác. Chỉ thực hiện khi có quy trình và phối hợp của chủ sở hữu repository. Không tự ý công khai, sao chép hoặc thử dùng secret trong quá trình điều tra.

## 6. Một phát hiện thuộc nhóm nào? Quy trình ra quyết định

Đầu tiên, xác định **đối tượng của phát hiện**: một dòng code/ngữ nghĩa nguy hiểm, một phiên bản package bị báo có advisory hay một chuỗi có thể cấp quyền.

```mermaid
flowchart TD
    A["Nhận finding bảo mật"] --> B{"Điều gì là bằng chứng chính?"}
    B -->|"Luồng mã / API / chính sách"| C["SAST: kiểm tra source, sink và kiểm soát"]
    B -->|"Tên package, phiên bản, advisory"| D["SCA: đối chiếu dependency graph và điều kiện ảnh hưởng"]
    B -->|"Giá trị credential / private key"| E["Secret scan: xử lý kín, xác minh và thu hồi nếu thật"]
    C --> F{"Có đồng thời vấn đề khác?"}
    D --> F
    E --> F
    F -->|"Có"| G["Tách finding theo nguyên nhân và hành động sửa"]
    F -->|"Không"| H["Ghi bằng chứng, owner, mức ưu tiên và kiểm thử lại"]
    G --> H
```

### 6.1. Những trường hợp dễ nhầm

| Tình huống | Nhóm chính | Nhóm bổ sung có thể có | Giải thích |
| --- | --- | --- | --- |
| `EntityManager.createNativeQuery(sql)` nhận chuỗi do request ghép vào | **SAST** | DAST/API test | Lỗi cách ứng dụng xây query |
| `log4j-core` được advisory xác nhận là phiên bản bị ảnh hưởng trong artifact | **SCA** | SAST/DAST nếu cần xác minh đường sử dụng | Nguyên nhân nằm trong bản thư viện; cần xét điều kiện ứng dụng |
| `@Value("${...}")` lấy khóa từ secret manager đúng cách | Không tự là lỗ hổng | Secret scan vẫn kiểm tra nguồn/artifact | Tên biến cấu hình không phải giá trị secret |
| Khóa API thật được commit vào `application.yml` | **Secret scanning / incident** | SAST nếu quy tắc phát hiện hard-code | Phải thu hồi/rotate, không chỉ sửa code |
| Ứng dụng gọi API thư viện với tham số nguy hiểm, đồng thời bản thư viện có CVE độc lập | **SAST và SCA: hai nguyên nhân** | Test hành vi | Có thể cần cả sửa mã gọi API và nâng library |
| Scanner báo token trong đoạn ví dụ `"REPLACE_WITH_TOKEN"` | **Secret scanning (cần triage)** | Không nhất thiết có lỗ hổng | Có thể là mẫu vô hại; xác minh ngữ cảnh rồi quyết định |
| Cấu hình Spring Security cho phép endpoint nhạy cảm truy cập không xác thực | **SAST/config security** | DAST kiểm tra quyền runtime | Không xuất phát từ advisory hay secret mặc định |
| Thư viện không còn dùng nhưng có mặt trong metadata hoặc test scope | **SCA (cần xác minh applicability)** | Phân tích build/runtime | Cần xác định có nằm trong bản chạy hay không |

Điểm phân biệt là **cái gì cần thay đổi để loại bỏ nguyên nhân gốc**. Nếu phải sửa logic Java, nhiều khả năng là lỗi mã. Nếu phải thay component/version do advisory, đó là SCA. Nếu phải thu hồi credential đã lộ, đó là secret exposure. Một thay đổi code có thể tham gia nhiều biện pháp, nhưng **không được gộp các rủi ro độc lập rồi chỉ đóng một ticket**.

## 7. Xác minh và ưu tiên: không kết luận từ nhãn severity

### 7.1. Ma trận bằng chứng tối thiểu

| Loại | Điều cần xác minh | Điều không đủ để kết luận | Kết quả tái kiểm tra |
| --- | --- | --- | --- |
| **Lỗi mã ứng dụng** | Đường source–sink hoặc logic lỗi, trạng thái kiểm soát, quyền và code path | Chỉ thấy hàm đáng ngờ hoặc severity HIGH | Code sửa đúng nguyên nhân; static rule và unit/integration test phù hợp |
| **Phụ thuộc có lỗ hổng** | Component/phiên bản resolved, advisory và phạm vi ảnh hưởng, đường dependency, bản được triển khai | Chỉ thấy tên package hoặc nhãn CVSS | Dependency đã nâng/loại/thay; build, test, SCA lại trên artifact |
| **Bí mật bị lộ** | Giá trị có thực sự là credential, quyền và mức phân phối, trạng thái hiệu lực | Regex match hoặc việc xóa chuỗi trong commit mới | Secret cũ bị thu hồi/rotate, nguồn được làm sạch, không còn lộ trong phạm vi được quét |

### 7.2. Cách xem xét mức ưu tiên

Có thể đánh giá từng finding theo **khả năng tiếp cận, mức đặc quyền, dữ liệu nhạy cảm, tác động nghiệp vụ, tính sẵn có của bản vá, dấu hiệu khai thác và khả năng phát hiện**. Chẳng hạn:

- SQL injection đã xác minh ở API công khai xử lý dữ liệu cá nhân có thể cần ưu tiên rất cao.
- Advisory nghiêm trọng liên quan thư viện thực sự nạp ở runtime có thể cần cập nhật khẩn, nhất là khi có điều kiện khai thác thực tế.
- API key có quyền sản xuất bị commit công khai phải được xử lý như một **sự cố credential**, kể cả khi secret scanner đánh giá confidence thấp.
- Mẫu credential trong hướng dẫn test, chắc chắn không có hiệu lực, có thể được triage thành false positive hoặc được sửa để tránh gây nhiễu.

CVSS và độ nghiêm trọng từ công cụ là **đầu vào**, không phải phán quyết cuối. Đặc biệt, không giảm mức ưu tiên của secret thật chỉ vì chưa có bằng chứng nó đã bị sử dụng trái phép.

### 7.3. Trạng thái triage có nghĩa rõ ràng

| Trạng thái | Khi nào dùng | Yêu cầu |
| --- | --- | --- |
| `confirmed` | Nguyên nhân hoặc rủi ro đã được xác minh | Bằng chứng đã khử nhạy cảm và người chịu trách nhiệm |
| `needs_investigation` | Thiếu bằng chứng về source/sink, dependency hoặc credential | Câu hỏi cần trả lời và hạn xử lý |
| `false_positive` | Rule match sai ngữ cảnh hoặc đối tượng không hợp lệ | Lý do kỹ thuật, người xác minh, tham chiếu phiên bản |
| `not_applicable` | Advisory có thật nhưng điều kiện ảnh hưởng không áp dụng cho artifact/đường chạy được xác minh | Bằng chứng phạm vi build/runtime và lịch xem lại |
| `risk_accepted` | Rủi ro có thật nhưng có quyết định chấp nhận theo chính sách | Phê duyệt, thời hạn, biện pháp bù trừ, owner |
| `fixed_and_verified` | Đã sửa đúng nguyên nhân và kiểm chứng lại | Commit, build/release, kiểm tra SAST/SCA/secret và test liên quan |

Không dùng `false_positive` để che một CVE chưa đủ thời gian sửa hoặc một secret thật nhưng đã được thu hồi. Một finding có thể được **giảm mức rủi ro** hoặc xác định **không áp dụng**, song hồ sơ cần phản ánh đúng căn cứ.

## 8. Workflow kiểm tra với Semgrep, CodeQL, SCA và secret scanning

### 8.1. Trình tự phân tích trong một repository Spring

1. **Xác định mã đích:** repo, branch/commit, module Maven/Gradle, runtime và artifact triển khai.
2. **Chạy SAST:** Semgrep/CodeQL với rule/query phù hợp Java/Spring; kiểm tra được các Controller/Service/Repository và build mode liên quan.
3. **Giải quyết dependency graph:** liệt kê dependency trực tiếp/bắc cầu, BOM và runtime scope; tạo SBOM nếu quy trình có hỗ trợ.
4. **Chạy SCA:** đối chiếu phiên bản thực tế với nguồn advisory đáng tin; kiểm tra CVE, bản sửa, đường phụ thuộc, khả năng áp dụng.
5. **Chạy secret scanning:** trên vùng mã, thay đổi commit/history và artifact/log được phép; **mask** giá trị trong toàn bộ đầu ra.
6. **Triage riêng từng nhóm:** xác minh nguyên nhân, chủ sở hữu và phương án xử lý. Một phát hiện có thể cần phối hợp Backend, Platform và Security.
7. **Bổ sung test:** unit/integration test cho logic; build/test tương thích cho nâng dependency; xác minh credential cũ đã bị thu hồi theo quy trình.
8. **Kiểm chứng runtime có kiểm soát:** dùng DAST/API test trên staging đối với hành vi ứng dụng có điểm vào; không gửi secret rò rỉ để thử trên bên thứ ba.
9. **Tái quét và lưu bằng chứng:** gắn kết quả vào commit/release, ghi khoảng trống coverage.

### 8.2. Bảng đầu ra nên thu thập

| Công cụ/kiểu kiểm tra | Kết quả hữu ích | Cần chú ý |
| --- | --- | --- |
| **Semgrep** | Rule ID, code location, message, metadata, trace khi rule hỗ trợ | Cấu hình/nguồn rule; giới hạn phân tích liên tệp |
| **CodeQL** | Query ID, data flow path, file/line, query pack/database | Build/extractor đã bao gồm đúng module và ngôn ngữ chưa? |
| **SCA** | Package, resolved version, advisory, fixed version, dependency path | Sai lệch do BOM, shaded JAR, test scope hoặc database advisory |
| **Secret scanner** | Loại credential, vị trí, commit/nguồn, trạng thái triage | Che giá trị; tránh lưu secret trong stdout/artifact |
| **ZAP/API test** | Request/response đã ẩn danh, role, route, hành vi thực tế | Đúng staging và scope; kiểm thử an toàn, tránh dữ liệu thật |

Không bắt buộc mỗi công cụ chạy với mọi loại file. Ví dụ, CodeQL phân tích Java dựa trên mô hình ngôn ngữ; quét CVE của dependency được thực hiện bởi SCA. Bật thêm ruleset SAST chỉ để gia tăng số lượng rule không thay thế việc kiểm kê thành phần.

## 9. Đưa các nhóm kiểm tra vào CI/CD

### 9.1. Chia thời điểm thực hiện theo tác động

| Thời điểm | Kiểm tra | Mục tiêu |
| --- | --- | --- |
| **Pull request** | SAST trên mã thay đổi, kiểm tra dependency manifest/lockfile, secret scanning trên diff/commit mới | Phản hồi nhanh, ngăn đưa lỗi mới và credential mới vào repo |
| **Build chính** | SAST đầy đủ theo module; SCA với bản dependency đã resolve và artifact; tạo SBOM; secret scan theo chính sách | Xác định coverage gắn với đúng commit/build |
| **Theo lịch hoặc khi có advisory mới** | Quét lại SCA/SBOM trên artifact hiện hành, rà cảnh báo secret và rule mới | Phát hiện lỗ hổng vừa được công bố dù mã không thay đổi |
| **Staging trước phát hành** | ZAP/API test theo route và vai trò đã cho phép; test hồi quy bảo mật | Kiểm tra hành vi runtime, chính sách và sửa lỗi |
| **Sau khắc phục** | Quét lại đúng loại finding và test liên quan; kiểm tra trạng thái thu hồi credential | Xác minh đóng finding trên bằng chứng thực tế |

### 9.2. Ví dụ các bước kiểm tra ở mức khái niệm

```text
PR / commit
  ├─ Semgrep/CodeQL (source + build đúng module) → lỗi mã ứng dụng
  ├─ Dependency resolution → SBOM → SCA       → advisory của dependency
  ├─ Secret scanner (diff/history phù hợp)      → credential bị lộ
  └─ Unit/integration security tests
                  ↓
          Triage / policy gate
                  ↓
             Build artifact
                  ↓
          Staging DAST / API test
                  ↓
          Release và quét định kỳ
```

Lệnh kiểm kê dependency Maven và quét mã là **những bước riêng**, không đồng nghĩa với việc đã hoàn thành toàn bộ pipeline:

```bash
# Chỉ chạy trong repository của nhóm đã được phê duyệt.
mvn dependency:tree
semgrep scan --config auto --json --output semgrep-report.json .
```

Tiếp theo, công cụ SCA được tổ chức chọn phải phân tích dependency resolution/artifact và advisory; secret scanner phải được cấu hình che giá trị, giới hạn truy cập báo cáo và kiểm tra vùng commit theo chính sách. Chọn CLI/phiên bản/cách cài đặt thực tế theo môi trường thay vì sao chép nguyên lệnh từ công cụ khác. Nếu dùng CodeQL, bảo đảm build mode/module và query suite đã được cấu hình để có coverage thực.

**Không commit báo cáo chứa secret.** Artifact từ công cụ bảo mật có thể chứa code nội bộ và ngữ cảnh nhạy cảm; phân quyền, thời hạn lưu và cơ chế redaction cần được xem như một phần cấu hình pipeline.

### 9.3. Quality gate theo nguyên nhân

| Loại finding | Ví dụ điều kiện gate phù hợp | Không nên làm |
| --- | --- | --- |
| **SAST** | Lỗi mới, mức tác động cao, xác minh rõ đường source–sink/logic và chưa có ngoại lệ hợp lệ | Chặn mọi PR do hàng nghìn cảnh báo cú pháp chưa triage |
| **SCA** | Dependency thực sự bị ảnh hưởng, nghiêm trọng hoặc có điều kiện khai thác đáng lo, có chính sách thời hạn sửa | Đánh đồng mọi CVE trong test dependency với CVE có mặt ở production |
| **Secret** | Secret thật xuất hiện trong commit/PR hoặc kênh phát hành bị cấm | Chỉ dựa trên regex, rồi đăng nguyên giá trị lên ticket để hỏi xác minh |

Quy tắc gate phải phản ánh chính sách tổ chức: ví dụ cảnh báo mới rõ ràng có thể chặn ngay; nợ bảo mật cũ có owner, hạn xử lý và kế hoạch giảm thiểu. **Riêng secret thật đã lộ**, quy trình thu hồi vẫn cần diễn ra dù job quét sau đó đã sạch.

### 9.4. Theo dõi độ phủ

- **SAST coverage:** repo/ngôn ngữ/module/build/entry point nào được phân tích, rule/query suite nào chạy.
- **SCA coverage:** bản build nào có dependency resolution/SBOM, version và phạm vi runtime tương ứng; số component chưa xác định nguồn gốc.
- **Secret coverage:** các commit/branch/history/artifact thuộc chính sách đã được rà soát, bao nhiêu cảnh báo được xác minh kín.
- **Triage quality:** số finding đã xác minh, false positive, not applicable, thời gian xử lý và tỷ lệ kiểm thử lại.
- **Release traceability:** có thể nối kết finding → commit sửa → build/release → kết quả kiểm tra lại.

Một báo cáo “0 lỗ hổng” trong khi chưa chạy SCA trên dependency resolved hoặc chỉ quét commit mới mà chưa xem lịch sử chứa secret là **khoảng trống coverage**, không phải kết quả bảo mật đầy đủ.

## 10. Case study: ba cảnh báo trong cùng một dịch vụ Spring

Giả sử dịch vụ `grading-api` đang chuẩn bị triển khai staging. Đây là **dữ liệu thực hành giả định**; các tên package, advisory và giá trị ví dụ không phải nguồn thông tin bảo mật thực.

| ID | Phát hiện | Bằng chứng ban đầu | Nhóm |
| --- | --- | --- | --- |
| `F-01` | Controller nhận `studentId`, Service truyền thẳng vào Repository và Repository ghép vào native SQL | Dòng code `"... WHERE student_id = '" + studentId` | **SAST** |
| `F-02` | SBOM ghi `example-parser:1.3` trong runtime; advisory học tập `TRAINING-ADV-001` đánh dấu bản trước `1.5` | Package + version + đường dependency | **SCA** |
| `F-03` | Một chuỗi khóa truy cập thật của hệ thống tích hợp được phát hiện trong commit trước đó | Vị trí commit, kiểu credential, xác minh kín với owner | **Secret exposure** |

### 10.1. Cách xử lý F-01

Theo dấu source–sink, sửa query bằng parameter binding; nếu route đọc dữ liệu theo học viên, xác minh thêm quyền theo bản ghi/khóa học. Bổ sung test với dữ liệu đầu vào đặc biệt hợp lệ và test A/B về quyền truy cập. Quét lại SAST và kiểm tra trên staging được phép. **Nâng dependency không giải quyết trực tiếp code SQL sai.**

### 10.2. Cách xử lý F-02

Xem dependency tree để xác nhận `example-parser:1.3` có được giải quyết và đóng gói trong runtime không. Đọc advisory học tập, tìm thành phần kéo thư viện vào và kiểm tra tính tương thích khi nâng lên bản không bị ảnh hưởng. Chạy build, unit/integration test, SCA lại trên artifact mới và cập nhật SBOM. Nếu thư viện chỉ là test dependency hoặc nhận diện sai, ghi căn cứ **not applicable/false positive** thích hợp. **Không đòi sửa Controller nếu nguyên nhân nằm trong bản thư viện.**

### 10.3. Cách xử lý F-03

Thông báo qua kênh xử lý incident của tổ chức, vô hiệu hóa/rotate khóa, cập nhật secret trong môi trường triển khai, kiểm tra audit log và các bản sao đã nhận commit. Xóa giá trị khỏi nguồn có liên quan theo quy trình và cấu hình secret scanner ngăn lặp lại. **Không thử dùng khóa để chứng minh nó hoạt động; không dán nó vào báo cáo hoặc mã ví dụ.**

### 10.4. Vì sao có thể xuất hiện nhiều findings cho một chức năng?

Giả sử code ứng dụng gọi `example-parser` bằng dữ liệu tải lên không tin cậy. Nếu code sử dụng API không an toàn, SAST có thể cảnh báo **cách gọi**. Nếu thư viện phiên bản đó có một lỗ hổng được công bố độc lập, SCA có thể cảnh báo **thành phần**. Nếu trong cùng handler còn ghi token vào log, secret scanning hoặc rà soát luồng dữ liệu có thể cảnh báo **rò rỉ credential**. Cần tách nguyên nhân và biện pháp; không cộng số findings như thể đã có đúng ba đường khai thác độc lập.

## 11. Mẫu ghi nhận finding có thể kiểm toán

Giữ thông tin đủ để người khác tái kiểm tra nhưng **không chép giá trị secret**:

```yaml
finding_id: "F-02"
asset: "grading-api"
environment: "staging"
commit: "example-commit-id"
category: "sca"                # sast | sca | secret
source_tool: "chosen-sca-tool"
affected_component:
  package: "example-parser"
  resolved_version: "1.3"
  advisory: "TRAINING-ADV-001" # Mã minh họa, không có thật
  dependency_path: "grading-api -> example-client -> example-parser"
analysis:
  runtime_present: true
  applicability: "under-investigation"
  evidence_sanitized: true
  risk_priority: "to-be-triaged"
remediation:
  action: "Evaluate safe compatible update"
  owner: "backend-team"
  retest_status: "pending"
```

Nếu là finding SAST, thay `affected_component` bằng `file`, `rule_id`, `source`, `sink`, điều kiện và bản sửa. Nếu là secret finding, ghi **loại credential, ID/vị trí đã khử nhạy cảm, owner và trạng thái revoke/rotate**, không ghi nguyên giá trị vào YAML. Mã advisory và dependency của ví dụ chỉ dùng trong bài thực hành.

## 12. Bài tập tự kiểm tra

**Câu 1.** Một rule Semgrep báo rằng chuỗi từ `@RequestParam` đi vào `EntityManager.createNativeQuery(...)`. Dependency tree không có cảnh báo CVE. Bạn sẽ xử lý thế nào?

**Đáp án định hướng:** Xác minh đường truyền dữ liệu và cách tạo query, tìm parameter binding/sanitizer đúng ngữ cảnh. Nếu dữ liệu bị ghép vào SQL, sửa code và tạo regression test. Kết quả SCA không thay đổi bản chất lỗi mã ứng dụng.

**Câu 2.** Một scanner báo CVE đối với JAR bắc cầu trong Spring Boot, nhưng lớp Controller liên quan đã dùng parameter binding. Có được đóng finding ngay không?

**Đáp án định hướng:** Không. Parameter binding giải quyết một loại lỗi trong code, không chứng minh thư viện không nằm trong phạm vi advisory. Cần đối chiếu version resolved, advisory, artifact và điều kiện lỗi; sau đó quyết định sửa, giảm thiểu hoặc ghi not applicable có bằng chứng.

**Câu 3.** Một token thật từng được commit vào nhánh đã merge. Ở commit mới, code đổi sang dùng biến môi trường và secret scanner không còn báo. Finding đã được xử lý hoàn toàn chưa?

**Đáp án định hướng:** Chưa. Phải thu hồi/rotate token cũ, kiểm tra lịch sử và bản sao đã phân phối, audit truy cập và phòng tái diễn. “Quét sạch mã hiện tại” không đồng nghĩa secret cũ mất hiệu lực.

**Câu 4.** Một chuỗi `"<EXAMPLE_API_KEY>"` trong tài liệu test bị scanner đánh dấu. Nên làm gì?

**Đáp án định hướng:** Kiểm tra ngữ cảnh an toàn, xác nhận đây không phải credential thực, ghi lý do false positive hoặc chỉnh fixture để không tạo nhiễu. Tránh lộ giá trị thực trong quá trình xác minh.

**Câu 5.** DAST bằng ZAP không thấy lỗi trong API staging. Điều đó có cho phép bỏ SCA hoặc secret scan không?

**Đáp án định hướng:** Không. ZAP quan sát hành vi các endpoint được truy cập; nó không cung cấp kiểm kê đầy đủ dependency/CVE hoặc lịch sử credential bị commit.

## 13. Checklist trước khi đóng một cảnh báo

- [ ] Đã xác định **loại nguyên nhân**: lỗi mã, dependency hoặc secret; nếu có nhiều nguyên nhân thì tách được hành động sửa.
- [ ] Có owner, repository, commit, build/release và môi trường liên quan.
- [ ] Với **SAST**, có đường code/điều kiện lỗi, biện pháp kiểm soát được xác minh và regression test.
- [ ] Với **SCA**, có package identifier, version resolved, dependency path, advisory đáng tin và phạm vi runtime.
- [ ] Với **secret**, báo cáo đã che giá trị; credential thật có trạng thái thu hồi/rotate và đánh giá phạm vi lộ.
- [ ] Không kết luận chỉ dựa vào severity/CVSS hoặc số lượng findings.
- [ ] Cảnh báo sai/not applicable có lý do kỹ thuật và người xác nhận; rủi ro được chấp nhận có phê duyệt và hạn xem lại.
- [ ] Việc sửa được kiểm tra lại bằng **đúng loại công cụ**, cộng với build/test hành vi khi cần.
- [ ] CodeQL/Semgrep đã phân tích đủ module và ngôn ngữ; SCA dựa trên bản resolved; secret scan bao phủ vùng commit/artifact theo chính sách.
- [ ] Báo cáo, SBOM và log scanner được lưu nơi có phân quyền, không chứa credential ở dạng có thể sử dụng.
- [ ] Quality gate có quy tắc rõ cho finding mới, legacy findings, trường hợp ngoại lệ và việc quay lại kiểm tra khi advisory mới xuất hiện.

**Ghi nhớ:** Để xử lý cảnh báo đúng, trước hết hỏi **“điều gì thực sự sai?”**. Nếu ứng dụng dùng dữ liệu không tin cậy theo cách nguy hiểm, sửa **mã**. Nếu thành phần được sử dụng có phiên bản bị ảnh hưởng, sửa **dependency**. Nếu giá trị cấp quyền xuất hiện ngoài nơi bảo mật, xử lý **credential như một sự cố**, kể cả khi mã đã được dọn sạch. Việc kết hợp SAST, SCA, secret scanning, kiểm thử hành vi có phạm vi và CI/CD giúp nhóm DevSecOps biến tín hiệu công cụ thành hành động có thể xác minh và truy vết.
