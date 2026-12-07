# SAST chạy thành công nhưng bỏ qua một phần mã quan trọng

## Mục tiêu và bối cảnh tình huống

Một pipeline CI/CD báo **Security scan: SUCCESS**; dashboard SAST không còn cảnh báo mức cao. Nhóm phát triển cho rằng nhánh phát hành đã được kiểm tra đầy đủ. Hai ngày sau, một bài kiểm thử API trong staging được phê duyệt phát hiện endpoint báo cáo có cách ghép dữ liệu đầu vào vào câu SQL không an toàn. Khi xem lại công việc, nhóm AppSec phát hiện **tệp chứa đoạn mã đó chưa từng nằm trong phạm vi của bất kỳ lần quét SAST bắt buộc nào**.

Đây là tình huống về **mất độ phủ phân tích (coverage gap)**, khác với việc scanner đã đọc một đoạn mã nhưng **không có rule đủ khả năng phát hiện (detection gap)**. Cả hai đều có thể dẫn tới **0 findings** nhưng cách chẩn đoán, khắc phục và quyết định Quality Gate khác nhau.

Bài thuộc chương **Tình huống thực tế** của module **DEVSECOPS_SAST_DAST**. Người học sẽ vận dụng cách phân biệt **SAST** và **DAST**, đọc và xác minh lỗ hổng với **Semgrep, CodeQL, OWASP ZAP**, và đưa kiểm tra chất lượng độ phủ vào **CI/CD**. Mọi tên công ty, đường dẫn repo, số liệu, API, tài khoản và sự kiện bên dưới đều là **tình huống giả định có tính thực hành**, không phải báo cáo một sự cố có thật.

Sau bài, bạn có thể:

- Giải thích vì sao **exit code 0**, job xanh và **0 cảnh báo** không chứng minh mã quan trọng đã được phân tích.
- Phân biệt **file inventory**, **files selected**, **files parsed/extracted**, **rules executed** và **security findings**.
- Truy nguyên khoảng trống do **working directory**, CLI target, include/exclude, **.semgrepignore**, **.gitignore**, rule paths, PR diff mode, thiếu ngôn ngữ hoặc **CodeQL build/extraction**.
- Hiểu các giới hạn của **Java/Kotlin build-mode none**, manual/autobuild và nhiều mô-đun trong monorepo.
- Xác minh đường **HTTP input → SQL sink** mà không cần khai thác nguy hiểm.
- Tạo một **expected-coverage manifest** độc lập với scanner và so từng run với cam kết đó.
- Đánh giá tác động, phục hồi phân tích, triage findings cũ **mới được phát hiện**, kiểm thử hồi quy và thiết kế **fail-safe Quality Gate**.
- Phối hợp SAST và DAST: ZAP hỗ trợ kiểm chứng hành vi trên staging nhưng không bù được toàn bộ mã chưa được phân tích.

## 1. Truyện ngắn: đội dự án tưởng đã được bảo vệ

Giả sử tổ chức có một monorepo tên **Northstar Orders** với bốn thành phần được phép đánh giá trong môi trường giả lập:

| Thành phần | Công nghệ | Vai trò | Mức ưu tiên của code |
| --- | --- | --- | --- |
| **services/orders-api** | Java/Spring | API đặt hàng, xác nhận trạng thái | Quan trọng |
| **services/reports-api** | Java/Spring/JDBC | Xuất báo cáo theo bộ lọc/sắp xếp | **Quan trọng, chứa SQL sink** |
| **services/identity-core** | Kotlin | Kiểm tra vai trò và session claims | **Quan trọng, nằm gần trust boundary** |
| **apps/admin-console** | TypeScript | Giao diện gọi reporting APIs | Quan trọng về input/client behavior |

Vào tuần phát hành, nhóm chỉ sửa **orders-api** nên developer cấu hình SAST cho thư mục đó để tăng tốc. Sau đó pipeline được đặt tên chung **SAST for monorepo** và trở thành required check. Không ai cập nhật checklist khi **reports-api** và **identity-core** được thêm vào phạm vi triển khai.

Ba tháng sau, một thay đổi ở **reports-api** đưa tham số **sortBy** vào endpoint báo cáo. SAST job vẫn xanh. Một QA chạy yêu cầu kiểm tra staging được phê duyệt thấy API phản ứng khác thường với một tên cột không hợp lệ và gửi ticket cho AppSec. Việc xác minh root cause dẫn đến **một câu hỏi lớn hơn**: *đã có những tệp nào thực sự được quét trong run xanh ấy?*

### Sơ đồ luồng

~~~mermaid
flowchart LR
    A["Monorepo: 4 components"] --> B["CI trigger"]
    B --> C["Semgrep scan target: orders-api"]
    B --> D["CodeQL manual build: orders-api"]
    C --> E["Results: 0 blocking findings"]
    D --> E
    A --> F["reports-api: query builder"]
    F --> G["Không có trong các nguồn đã chọn/extract"]
    G --> H["Staging DAST review finds suspicious behavior"]
    E --> I["CI dashboard: GREEN"]
    H --> J["Investigation: INCOMPLETE_SAST_COVERAGE"]
    I --> J
~~~

**Điểm cần nhớ:** dashboard xanh chỉ xác nhận **các bước đã được định nghĩa trong pipeline** đạt tiêu chí của chúng. Nó không tự xác nhận **định nghĩa phạm vi là đầy đủ**.

## 2. Bản đồ repository và phạm vi bắt buộc

Trước điều tra, nhóm AppSec lập một **inventory độc lập** với cấu hình scanner:

~~~text
northstar-orders/                    # Monorepo giả định
  services/
    orders-api/
      src/main/java/com/example/orders/
        OrderController.java
        OrderService.java
        ...
      build.gradle
    reports-api/
      src/main/java/com/example/reports/
        ReportController.java
        ReportQueryService.java       # Có SQL sink cần đánh giá
        ...
      build.gradle
    identity-core/
      src/main/kotlin/com/example/identity/
        PermissionPolicy.kt
        SessionClaims.kt
        ...
      build.gradle
  apps/
    admin-console/
      src/
        report-client.ts
        ...
      package.json
  security/
    semgrep-policy.yml
    coverage-contract.yml            # Đề xuất, chưa có lúc sự cố
  .semgrepignore
  .github/workflows/security.yml
~~~

Trong kịch bản, có **136 tệp nguồn thuộc phạm vi bắt buộc** được reviewer đếm và phân loại như sau:

| Thành phần | Số tệp nguồn bắt buộc trong ví dụ | Phải phân tích bằng |
| --- | ---: | --- |
| orders-api | 80 Java | SAST Java |
| reports-api | 28 Java | SAST Java |
| identity-core | 16 Kotlin | SAST Kotlin với build/extractor phù hợp |
| admin-console | 12 TypeScript | SAST TypeScript |
| **Tổng** | **136** | Phân tích đúng từng ngôn ngữ và profile |

Các con số là **fixtures tính toán**, không phải thống kê tool thật. **Tệp nguồn bắt buộc** không nhất thiết bằng mọi tệp mà Git quản lý: generated code, vendor dependencies và test-only fixtures có thể có chính sách riêng. Những ngoại lệ phải được **liệt kê, phê duyệt và có giải thích** thay vì tự loại vì tên thư mục.

### “Đã chạy tool” và “đã quét đúng thứ” là hai thuộc tính độc lập

~~~text
Required scope inventory:    4 / 4 components
CI intended requirement:     4 / 4 analyzed
CI job configured scope:     1 / 4 components
Scanner execution:          SUCCESS in configured scope
Security coverage verdict:  INCOMPLETE
~~~

Trong một hệ thống có nhiều tool, **không cộng số files của Semgrep và CodeQL** để ra độ phủ: cùng một file Java có thể được cả hai đọc. Hãy đếm **unique expected units theo inventory**, sau đó xem **tool/profiles nào đã phân tích chúng**.

## 3. Timeline sự cố: điều gì đã xảy ra?

| Mốc | Sự kiện giả định | Dấu vết còn lại |
| --- | --- | --- |
| **T−60 ngày** | Required SAST job ban đầu chỉ dành cho orders-api | Script target directory cố định |
| **T−21 ngày** | reports-api được giao nhiệm vụ tạo report mới | Service inventory thay đổi, scan config chưa đổi |
| **T−1 ngày** | PR sửa sortBy trong ReportQueryService | Source diff có code quan trọng ngoài orders-api |
| **T0** | CI chạy Semgrep + CodeQL, cả hai processes trả successful | Logs và SARIF/JSON với số findings thấp |
| **T+1 ngày** | Branch được xem là đủ điều kiện phát hành | Quality Gate dựa vào job status/alerts |
| **T+2 ngày** | QA kiểm tra staging được cấp phép, thấy lỗi với sortBy bất thường | Redacted HTTP observation |
| **T+2 giờ điều tra** | AppSec so expected source với actual scanner target | reports-api không được scan |
| **T+3 ngày** | Nhóm sửa coverage và mã, chạy lại cả SAST/DAST | Full evidence + regression tests |

**T0, T+...** là nhãn thứ tự tương đối, không phải ngày giờ thật. Cần phân biệt **ngày phát hiện**, **ngày root cause được đưa vào source**, **ngày scanner chạy** và **ngày quyết định phát hành**.

### Tránh suy luận sai về trách nhiệm

Một developer có thể tin vào required check một cách hợp lý. Nguyên nhân kỹ thuật ở đây là **security coverage contract không được cập nhật cùng architecture**, cộng với gate chỉ kiểm tra **tool return status**. Hành động khắc phục phải phân công cho **service owner, AppSec và CI/platform owner**, không chỉ yêu cầu developer chạy lại một lệnh.

## 4. Dấu hiệu “thành công” giả trong pipeline

Đây là output **minh họa**, không phải log được thu từ máy:

~~~text
Job: sast-security
  checkout              OK
  semgrep scan           exit=0
  codeql analyze         exit=0
  SARIF upload           accepted
  blocking findings      0
  pipeline conclusion    success

Security reviewer question:
  Required modules?      UNKNOWN
  Files selected?        UNKNOWN
  Parser/extraction gaps? UNKNOWN
  Kotlin processed?      UNKNOWN
  TypeScript processed?  UNKNOWN
~~~

Từng dòng **OK** nói về một bước cụ thể; phần **UNKNOWN** mới là thiếu sót của gate.

| Dấu hiệu trên UI | Có thể chứng minh | **Không tự chứng minh** |
| --- | --- | --- |
| Job **success** | Script không thất bại theo exit policy | Mọi module quan trọng đã được chọn |
| JSON/SARIF tồn tại | Có artifact được ghi | Artifact có đầy đủ mã và rules |
| **0 blocking findings** | Không có finding bị policy phân loại blocking trong output | Source không có lỗ hổng |
| Tool báo “scan complete” | Hoàn tất đối với target/profile đang chạy | Target/profile bao trùm deployment |
| PR diff scan không báo | Không thấy issue mới theo phạm vi so sánh | Code cũ đã được full scan |
| Build thành công | Build command hoàn thành | CodeQL đã quan sát mọi module và language |
| SARIF upload thành công | Platform nhận report | Report chứa tất cả phân tích bắt buộc |

**Semgrep scan** và **Semgrep ci** có thể khác về cách đặt exit status khi có findings và chính sách của tổ chức; CodeQL có giai đoạn database/extraction, analysis và upload riêng. Vì vậy gate phải đọc **lý do exit** và **execution evidence**, không chỉ một cờ xanh.

## 5. Đoạn mã rủi ro ở reports-api

Trong source giả định:

~~~java
package com.example.reports;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ReportController {
    private final JdbcTemplate jdbc;

    public ReportController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    // CỐ Ý LỖI, CHỈ ĐỂ HỌC SOURCE-TO-SINK, KHÔNG TRIỂN KHAI.
    @GetMapping("/api/reports")
    public List<String> reports(@RequestParam String sortBy) {
        String sql = "SELECT report_name FROM synthetic_reports ORDER BY " + sortBy;
        return jdbc.query(sql, (rs, rowNum) -> rs.getString("report_name"));
    }
}
~~~

**sortBy** đến từ HTTP request, được nối trực tiếp vào **SQL text** ở vị trí **ORDER BY**. Đây là một mẫu **SQL construction không an toàn**. Người kiểm thử có thể phát hiện bằng code review, Semgrep pattern/taint rule hoặc CodeQL query khi được hỗ trợ và **khi tệp thực sự được phân tích**.

Không cần và không nên đưa payload phá dữ liệu hoặc truy cập ngoài quyền để hiểu root cause. Một tên cột **không tồn tại** trong dữ liệu tổng hợp có thể dùng để kiểm tra error handling trong staging, nhưng **lỗi cú pháp riêng lẻ không chứng minh một kiểu khai thác cụ thể**. Kết luận yếu điểm dựa trên **source-to-sink evidence và context**.

### Một sửa lỗi đúng ngữ nghĩa

Với tên cột trong ORDER BY, **JDBC bind parameter dùng cho values, không cho SQL identifiers**. Vì vậy sửa bằng **allowlist map** chứ không cố bind tên cột:

~~~java
private static final Map<String, String> ALLOWED_SORT_COLUMNS =
    Map.of(
        "name", "report_name",
        "created", "created_at");

@GetMapping("/api/reports")
public List<String> reports(@RequestParam String sortBy) {
    String column = ALLOWED_SORT_COLUMNS.get(sortBy);
    if (column == null) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Unsupported sort field");
    }
    String sql = "SELECT report_name FROM synthetic_reports ORDER BY " + column;
    return jdbc.query(sql, (rs, rowNum) -> rs.getString("report_name"));
}
~~~

Cần bổ sung imports **java.util.Map**, **org.springframework.http.HttpStatus** và **org.springframework.web.server.ResponseStatusException** ở đầu file, cùng authorization controls và giới hạn request phù hợp. Hai giá trị có thể vào SQL sau validation là **constant identifiers do server sở hữu**, không phải chuỗi tùy ý của client. Trong API thực, còn phải kiểm tra **quyền đọc report và tenant isolation**; bản sửa trên chỉ nhắm root cause của **sortBy injection**.

## 6. Tại sao SAST không phát hiện trong tình huống này?

Trong bản incident giả định, lỗi **không phải** do scanner đã phân tích controller rồi đánh giá nó an toàn. Cả hai SAST jobs đều có **đường bao phạm vi hẹp**:

1. **Semgrep** chỉ nhận thư mục **services/orders-api** làm target.
2. **CodeQL** dùng **manual Java build** chỉ biên dịch source của **orders-api** trước khi phân tích.
3. **TypeScript** chưa có job/ngôn ngữ được bật, còn **Kotlin** không nằm trong build được quan sát.
4. Gate chỉ xem **exit status và findings**, không có **required-module inventory**.

Điều này tạo ra một **lỗ hổng quan sát trong pipeline** (*pipeline blind spot*). Không thể kết luận “Semgrep/CodeQL đã bỏ sót một lỗ hổng sau khi đọc mã” khi chưa chứng minh **mã ấy có trong tệp/DB được phân tích**.

~~~mermaid
flowchart TD
    A["Expected module inventory"] --> B{"Module included in scan target?"}
    B -->|Không| C["COVERAGE GAP: not targeted"]
    B -->|Có| D{"File parsed / compiled / extracted?"}
    D -->|Không| E["COVERAGE GAP: analysis incomplete"]
    D -->|Có| F{"Relevant rule/query executed?"}
    F -->|Không| G["RULE COVERAGE GAP"]
    F -->|Có| H{"Finding reported?"}
    H -->|Có| I["Triage evidence / possible TP or FP"]
    H -->|Không| J["Detection gap possible; review known cases"]
~~~

**Cùng câu “no alert” có thể dẫn đến những kết luận rất khác nhau.** Đặt đúng bước kiểm tra giúp đội không chạy thêm payload DAST khi vấn đề thực chất là Semgrep/CodeQL không nhìn thấy tệp.

## 7. Bằng chứng Semgrep — target chỉ là một thư mục

Lúc incident, script gọi:

~~~bash
# Minh họa nguyên nhân, KHÔNG phải lệnh quét monorepo đầy đủ.
cd services/orders-api
semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

Dấu chấm chỉ **working directory hiện hành**, nghĩa là Semgrep chọn **orders-api**, không phải reports-api. Job có thể thành công vì các files trong target được xử lý đúng.

**Tên job “Full monorepo SAST” không quyết định scope.** Phải kiểm tra CLI target, working directory, config, ignore rules và thống kê files thực tế.

### Một cấu hình CI dễ gây nhầm

~~~yaml
# Trích đoạn step minh họa, không phải workflow hoàn chỉnh.
- name: Full monorepo SAST
  working-directory: services/orders-api
  run: semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

Một lệnh rộng hơn từ root repo sau khi được reviewer duyệt:

~~~bash
# Chỉ là lệnh hướng dẫn, chưa thực thi trên nguồn nào.
semgrep scan \
  --config ./security/semgrep-policy.yml \
  --verbose \
  ./services ./apps
~~~

**Chú ý:** target root rộng hơn chưa đồng nghĩa đầy đủ. Những quy tắc **language support, exclude, parser failures, file-size limitations và rule-specific paths** vẫn có thể loại phần code cần quét. Phải xem log của CLI phiên bản thực tế và đối chiếu với required inventory.

## 8. Semgrep vẫn có thể bỏ qua file dù target root đúng

Các nguyên nhân thường gặp:

- **.semgrepignore** được thêm để loại thư mục lớn nhưng vô tình loại code nghiệp vụ.
- **.gitignore** và cơ chế Git tracking ảnh hưởng đến cách target được chọn.
- **--include / --exclude** hoặc rule **paths.include / paths.exclude**.
- Global/project ignores từ Semgrep AppSec Platform nếu tổ chức sử dụng.
- Rule Java không có tác dụng trên Kotlin hoặc TypeScript; scanner không có rule phù hợp.
- File vượt giới hạn/không parse được; output rule không báo trên file đó.
- PR chỉ hiển thị findings mới theo diff, **không phải full evidence của mã cũ**.

Ví dụ một pattern cấu hình sai:

~~~gitignore
# .semgrepignore giả định: dòng đầu sai với coverage contract.
services/reports-api/
build/
dist/
~~~

Nếu reports-api có SQL sink cần bảo vệ, ignore **cả thư mục** là lỗ hổng phạm vi. Không xóa dòng ignore một cách mù quáng: cần hiểu lý do nó tồn tại, phân biệt generated/third-party code và source do đội sở hữu, sau đó **review phạm vi và chạy lại**.

### “Không quét file” khác “đã ignore một finding”

Semgrep phân biệt **path exclusion** (file không đưa tới engine) và **suppression/triage** như **nosemgrep** (finding có thể được tạo rồi được gắn trạng thái ignored). Đối với .gitignore, tài liệu cũng lưu ý tệp đã được Git track có thể không bị loại theo cách giống tệp untracked. **Không suy một path bị loại chỉ vì pattern tồn tại; xác minh target-selection diagnostics.**

### Thủ tục kiểm tra

1. Liệt kê expected source files độc lập với tool.
2. Xem **working-directory, CLI targets, ignore files, platform policies và từng rule paths**.
3. Dùng **--verbose/--debug** theo version đã pin để điều tra file selection.
4. Phân biệt **selected, parsed, skipped, unsupported** và reasons.
5. Chạy một profile có phạm vi được phê duyệt, so thay đổi before/after.
6. Chỉ chấp nhận exclusions có **owner, justification và review expiry**.

Tham khảo: [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code) và [Semgrep CLI reference](https://semgrep.dev/docs/cli-reference).

## 9. Bằng chứng CodeQL — manual build chỉ có orders-api

Trong cùng workflow giả định:

~~~yaml
# Trích đoạn dùng để điều tra, chưa phải job đầy đủ.
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: manual

- name: Build observed by CodeQL
  run: ./gradlew --no-daemon :services:orders-api:classes

- uses: github/codeql-action/analyze@v4
~~~

Trong **manual build mode**, phần phân tích các ngôn ngữ compile phụ thuộc vào **source được build trong quá trình CodeQL theo dõi**. Một lệnh chỉ build orders-api có thể khiến **reports-api và identity-core** không xuất hiện trong database nếu build không kéo theo việc compile chúng.

**Không suy chắc chắn phạm vi CodeQL từ tên Gradle task**: dependency graph có thể compile thêm modules. Phải đối chiếu **actual build logs, extraction diagnostics, source archive và report**; thiếu chứng cứ thì ghi UNKNOWN, không khẳng định đã phân tích.

### Cấu hình sửa theo inventory

~~~bash
# Cú pháp minh họa, chỉ áp dụng nếu các subproject/tasks tồn tại.
./gradlew --no-daemon \
  :services:orders-api:classes \
  :services:reports-api:classes \
  :services:identity-core:classes
~~~

Trên repository thật, cần chọn các tasks tương đương **build sản phẩm**, bảo đảm generated sources/annotation processors, Kotlin/JDK toolchain và dependencies được xử lý. Build cache có thể khiến CodeQL không quan sát đủ compilation nếu task đã được coi là up-to-date; phải xem hướng dẫn phiên bản đang dùng và bằng chứng extraction.

### Vì sao exit 0 không đủ?

~~~text
CodeQL process completed         YES
DB can answer queries            YES
Required files in database       NOT CHECKED
Reports Java analyzed            UNKNOWN
Identity Kotlin analyzed         UNKNOWN
Overall verdict                  INCOMPLETE_EVIDENCE
~~~

Đội phải xác nhận database thực sự chứa **source cần bảo vệ**. Một file không được extract không thể tạo finding từ CodeQL query dù rule tốt đến đâu.

## 10. Biến thể Java/Kotlin — build-mode none và source bị thiếu

Tài liệu CodeQL hiện hành phân biệt build modes **none, autobuild, manual**. Với Java, **none** được hỗ trợ nhưng có thể ít chính xác hơn nếu thiếu dependency/generated source. Với **Kotlin**, dùng **none** sẽ **không phân tích Kotlin**; CodeQL có thể cảnh báo điều này khi phát hiện tệp Kotlin.

| Thành phần | none | autobuild/manual phù hợp |
| --- | --- | --- |
| Java từ source | Được hỗ trợ, có giới hạn | Có thể tăng độ chính xác với build thực |
| Kotlin source | **Không được phân tích** | Cần build tương ứng |
| TypeScript | Không thuộc java-kotlin DB | Dùng analysis ngôn ngữ **javascript-typescript** |

Ví dụ một thay đổi cấu hình cần review:

~~~yaml
# Không dùng nếu coverage contract yêu cầu Kotlin.
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: none
~~~

Nếu tổ chức chuyển sang none để giảm thời gian chạy, cần **chứng minh Java coverage và Kotlin requirement** trước khi chấp nhận. Không tắt warnings cho sạch log. Ngược lại, nếu project chỉ có Java và inventory cho phép none, không có lý do coi none là lỗi tự động.

Nguồn: [GitHub — Build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages), [CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected) và [Kotlin in no-build mode](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build).

## 11. Biến thể khác — TypeScript chưa có analysis profile

Một workflow khai báo **languages: java-kotlin** không tự mở **TypeScript queries** cho admin-console. Một rule Semgrep cấu hình **languages: [java]** cũng không thể tự nhận diện TypeScript sinks.

~~~yaml
# Coverage contract nội bộ, không phải cấu hình native CodeQL.
required_languages: [java, kotlin, typescript]
observed_codeql_profiles: [java-kotlin]
missing_or_unproven:
  - "javascript-typescript profile"
  - "Kotlin extraction completion"
status: "INCOMPLETE_LANGUAGE_COVERAGE"
~~~

Nếu đội có một công cụ SAST TypeScript khác đáp ứng các yêu cầu đã duyệt, nó có thể bổ sung coverage. Cần ghi **tên tool, ruleset, paths, result và evidence**; không bắt buộc mọi tool phải quét mọi file, nhưng **mỗi thành phần bắt buộc phải có kiểm tra tương ứng**.

## 12. Điều tra theo năm tầng thay vì chỉ đếm alerts

Đặt các câu hỏi theo thứ tự:

| Tầng | Câu hỏi | Bằng chứng cần |
| --- | --- | --- |
| **1. Expected inventory** | Files/modules/languages nào **phải** được bảo vệ? | Danh sách source của service owner và AppSec |
| **2. Selected targets** | CLI/CI thực sự chọn thư mục nào? | Working directory, args, include/exclude, ignore diagnostics |
| **3. Parsed/extracted** | Parser/CodeQL database đã xử lý file nào? | Verbose logs, source archive, build/extractor warnings |
| **4. Rule coverage** | Có rule/query thích hợp chạy trên file/context đó? | Rule pack, query suite, language support, test fixtures |
| **5. Observations** | Có finding không và có đáng tin không? | Raw JSON/SARIF, locations, root cause, triage |

**Không lấy danh sách paths xuất hiện trong SARIF làm danh sách mọi file đã scan.** SARIF thường chủ yếu mô tả **các kết quả được báo**, không tự thể hiện tất cả file đã được phân tích. Một tệp hợp lệ không có finding có thể không xuất hiện trong results; muốn xác nhận coverage phải dùng thêm logs/extraction evidence.

### Inventory độc lập với scanner

Trong repo ví dụ, người điều tra có thể tham khảo:

~~~bash
# Lệnh dành cho học viên trong Git repository giả định.
# Chỉ kiểm kê source tracked, KHÔNG chứng minh đã được scan.
git ls-files -- \
  "services/orders-api/src/main/java/*.java" \
  "services/reports-api/src/main/java/*.java"

# Với nested packages, dùng danh sách tracked files rồi phân loại
# bằng quy ước repo/tool inventory phù hợp, không tin mỗi glob ở trên.
git ls-files -- services/ apps/
~~~

**git ls-files** ghi nhận file do Git track, không đảm bảo toàn bộ generated/untracked sources cần phân tích. Ngoài source inventory còn phải đối chiếu **deployment artifact**, các module build/deploy, file generated và các ngoại lệ do policy quản lý.

### Tạo file manifest thay vì một danh sách đếm suông

~~~yaml
# security/coverage-contract.yml — SCHEMA NỘI BỘ GIẢ ĐỊNH.
coverage_contract:
  version: "example-1"
  owner: "platform-appsec"
  scope:
    - component: "orders-api"
      path: "services/orders-api/src/main/java"
      language: "java"
      profiles: ["semgrep-java", "codeql-java-kotlin"]
    - component: "reports-api"
      path: "services/reports-api/src/main/java"
      language: "java"
      profiles: ["semgrep-java", "codeql-java-kotlin"]
    - component: "identity-core"
      path: "services/identity-core/src/main/kotlin"
      language: "kotlin"
      profiles: ["approved-kotlin-sast"]
    - component: "admin-console"
      path: "apps/admin-console/src"
      language: "typescript"
      profiles: ["approved-typescript-sast"]
  excluded_paths:
    - path: "node_modules"
      reason: "third-party dependencies assessed in SCA lane"
      approval: "documented-example-approval"
  on_missing_required_component: "BLOCK"
~~~

Đây **không phải Semgrep/CodeQL native schema**, và **approval** trong ví dụ không phải giấy phép thật. Đội cần viết **evaluator** độc lập để so manifest với scanner execution evidence; việc tạo YAML này **không tự làm CI chặn**. Chính sách yêu cầu phải định nghĩa thêm **rule classes, version, required result status và coverage thresholds**.

## 13. Đo coverage trên dữ liệu của sự cố

Với inventory **136 tệp** và kết quả xác minh độc lập rằng **80 tệp của orders-api** đã thực sự được ít nhất một SAST profile phù hợp xử lý:

\[
\text{Verified required-file coverage}=\frac{80}{136}\approx58{,}8\%
\]

\[
\text{Required-component coverage}=\frac{1}{4}=25\%
\]

Các tỷ lệ khác nhau vì mẫu số khác nhau; **không tỷ lệ nào tự tương đương xác suất code an toàn**. Nếu chỉ biết configured target và chưa có extraction logs, phải ghi **configured-target estimate**, không gọi đó là **verified analyzed coverage**.

### Vì sao không cộng kết quả hai tools?

Giả sử Semgrep và CodeQL đều xử lý đúng 80 Java files của orders-api. Tổng số file/tool observations là 160, nhưng **unique analyzed source files vẫn là 80**. Tính **union** của các tệp đã được kiểm chứng, không cộng một source hai lần.

### Đếm đa chiều để không che mất module trọng yếu

| Chỉ số | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Overall required-file coverage | 80/136 | Nhìn toàn hệ thống |
| Critical module presence | reports-api = missing | File ít nhưng chứa SQL sink |
| Language coverage | Kotlin = missing | Parser/build mode có thể chưa phù hợp |
| Rule-family coverage | Java injection query = unknown | Target có mặt không đồng nghĩa rule phù hợp |
| Provenance coverage | Scan đúng commit/deploy? | Tránh dùng report cũ |
| Error coverage | Files skipped/parse errors | Số 0 findings có thể do lỗi |

**Ngưỡng 90% files** sẽ không bảo vệ được project nếu **10% thiếu đúng phần xử lý quyền và dữ liệu nhạy cảm**. Vì vậy nên có **critical components bắt buộc 100% theo contract**, đồng thời dùng tỷ lệ files để phát hiện drift. Các tệp không thể phân tích vì lý do kỹ thuật phải được **ghi gap, owner và compensating review** chứ không tự loại khỏi mẫu số.

## 14. Phân loại nguyên nhân: coverage gap hay detection gap?

| Tình huống | Phân loại đúng | Cách xử lý |
| --- | --- | --- |
| reports-api không nằm trong CLI target | **Target-selection gap** | Sửa target/root, run lại |
| reports-api bị .semgrepignore loại | **Exclusion gap** | Review và sửa ignore, xác nhận selected |
| File Java được chọn nhưng parser lỗi | **Parse/analysis gap** | Sửa parser/config, run lại |
| CodeQL DB thiếu reports-api vì build task | **Extraction/build gap** | Điều chỉnh build, xem DB source archive |
| Kotlin dùng none | **Build-mode/language gap** | Chuyển build mode phù hợp |
| File có trong DB nhưng query suite không có rule injection | **Rule coverage gap** | Bổ sung query/model phù hợp |
| File và rule phù hợp nhưng không thấy mẫu lỗi đã biết | **Detection regression/gap** | Query test, taint model và manual review |
| Finding được tạo nhưng suppressed | **Triage/policy visibility issue** | Kiểm tra suppression/approval |
| PR chỉ không hiển thị alert của mã cũ | **Reporting/reference-mode difference** | Full scan theo lịch, xem branch/run context |

**Đội cần xác nhận trạng thái ở từng tầng**. Từ dòng “scanner không báo” không thể nhảy thẳng sang kết luận “rule bị lỗi”; trường hợp incident chính là **mã chưa được đưa tới scanner**.

## 15. Runbook ứng phó ngay khi phát hiện scan xanh nhưng thiếu mã

Việc đầu tiên là **khôi phục tính trung thực của trạng thái**, không phải chạy vô tội vạ nhiều scanners trên production.

1. **Ghi lại run ID và source revision** của lần quét xanh. Giữ nguyên logs/artifacts ban đầu.
2. Phân loại kiểm tra bắt buộc thành **INCOMPLETE_SAST_COVERAGE**; không thay kết quả bằng “0 findings”.
3. Xác định **chính xác modules/languages/paths** bị bỏ sót và mức nhạy cảm.
4. Báo **service owner, AppSec và CI/platform owner**, cùng impact tới các releases phụ thuộc report.
5. Theo chính sách phát hành, **BLOCK hoặc chuyển REVIEW_REQUIRED có thẩm quyền** cho những lần phát hành chưa đủ required coverage.
6. Xác minh **CI scan target, ruleset, CodeQL build, query suite và tool statuses**.
7. Sửa một nguyên nhân kỹ thuật mỗi lần; chạy lại trên **cùng commit** để xem phạm vi đã được phục hồi.
8. Triage findings mới sau khi quét bổ sung, phân biệt **newly detected trên code cũ** với lỗi do PR mới.
9. Kiểm tra mã/bản vá và tests trên branch sửa; khi cần DAST, chỉ chạy ở **staging được phê duyệt**.
10. Phát hành **re-baseline record + coverage acceptance**, không sửa im lặng R0.

### Trạng thái trung thực

~~~yaml
# Incident status nội bộ giả định, KHÔNG phải định dạng native của scanner.
security_assessment:
  run_id: "demo-ci-0142"
  source_revision: "example-commit-C1"
  scanner_execution: "completed-for-configured-target"
  blocking_findings_from_run: 0
  required_components: 4
  verified_components: 1
  overall_status: "INCOMPLETE_SAST_COVERAGE"
  affected_components:
    - "reports-api"
    - "identity-core"
    - "admin-console"
  release_decision: "HOLD_PENDING_AUTHORIZED_REVIEW"
  next_action: "Expand analysis, verify extraction and triage gaps"
~~~

**Số liệu và danh tính trên là giả định.** Tập source được scanner nhìn thấy phải lấy từ evidence, không tự điền bằng tên thư mục cấu hình. Với issue có tác động nghiêm trọng, đội áp dụng incident/security response policy riêng; không có một quyết định phát hành chung cho mọi tổ chức.

## 16. Điều tra nguyên nhân gốc bằng “5 whys”

| Câu hỏi | Trả lời minh họa |
| --- | --- |
| Vì sao cảnh báo không xuất hiện? | Semgrep/CodeQL không phân tích reports-api |
| Vì sao không phân tích reports-api? | Script scan/build chỉ chọn orders-api |
| Vì sao script vẫn giữ phạm vi cũ? | Nó được sao chép từ service template và không cập nhật khi thêm module |
| Vì sao review không phát hiện? | PR chỉ xét job status/alerts, không có expected-source inventory |
| Vì sao governance không bắt cập nhật? | Service onboarding/change management không gắn với security coverage contract |

**Root cause kỹ thuật gần:** cấu hình target/build thiếu mô-đun. **Root cause hệ thống:** quy trình thêm dịch vụ không yêu cầu cập nhật SAST contract và không có gate xác minh độ phủ.

### Hành động chữa triệu chứng và chữa nguyên nhân

| Chữa triệu chứng | Chữa nguyên nhân |
| --- | --- |
| Chạy Semgrep thủ công riêng reports-api | Thêm reports-api vào inventory/gate chính thức |
| Chạy CodeQL DB thủ công một lần | Sửa build/analysis profile và kiểm tra mỗi run |
| Gửi ticket cho developer sửa SQL | Gắn scanner coverage vào onboarding/change review |
| Tắt warning để CI xanh | Biến missing coverage thành trạng thái fail-safe |
| Ghi “known issue” vào wiki | Tạo owner, evidence, SLA và automated regression checks |

Một incident có thể tồn tại nhiều nguyên nhân đồng thời, ví dụ **working directory sai**, **Kotlin no-build** và **thừa .semgrepignore**. Không ép mọi khoảng trống về một nguyên nhân duy nhất.

## 17. Vai trò của DAST/ZAP trong câu chuyện

Một QA được phép kiểm tra API staging và gửi request hợp lệ tới:

~~~http
GET /api/reports?sortBy=name HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
Accept: application/json
~~~

Endpoint phản hồi dữ liệu report tổng hợp theo đúng contract. Khi QA thử **tên trường không hợp lệ** để xác minh validation:

~~~http
GET /api/reports?sortBy=unknown_test_column HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
Accept: application/json
~~~

Trong bản cố ý thiếu allowlist, backend có thể tạo câu SQL với identifier không tồn tại và trả lỗi. Response 4xx/5xx **không tự chứng minh SQL injection đã bị khai thác**; QA kết hợp **source review** để thấy HTTP sortBy thực sự nằm trong SQL syntax.

### ZAP đóng góp điều gì?

- **Proxy/History:** request/response được gửi trên **đúng deployment, đúng principal**.
- **Passive analysis:** một số security observations trên HTTP messages có thể có, tùy rules.
- **Targeted manual tests:** so input hợp lệ/không hợp lệ theo API contract.
- **Authorization matrix:** nếu report có tenant ownership, phải kiểm tra dưới các principals/fixtures khác nhau.
- **Retest:** chứng minh bản vá trả 400 cho giá trị ngoài allowlist trên staging được phê duyệt.

**ZAP không tự biết reports-api bị thiếu trong Semgrep target hoặc CodeQL database**. Một DAST run không thay thế được việc xác minh SAST coverage. Tương tự, ZAP 0 alerts không phủ định code-level SQL construction risk.

### Giới hạn an toàn

Chỉ dùng **staging/mocks được chủ dịch vụ cho phép**, report synthetic, request tốc độ thấp và một tập phép thử vô hại. Không gửi payload trích xuất bảng khác, phá dữ liệu, bypass auth hoặc quét ứng dụng ngoài phạm vi. Với ZAP API/Full Scan, **active requests có thể tạo side effects**, phải được xét riêng về scope, max requests, tốc độ, phương thức HTTP và cleanup.

## 18. Từ evidence DAST trở về root cause trong source

~~~mermaid
sequenceDiagram
    participant QA as Authorized QA
    participant ZAP as ZAP Proxy
    participant API as Staging reports-api
    participant DB as Synthetic DB
    QA->>ZAP: GET /api/reports?sortBy=name
    ZAP->>API: Authenticated request
    API->>DB: SELECT ... ORDER BY report_name
    DB-->>API: Synthetic rows
    API-->>ZAP: 200 + expected JSON
    QA->>ZAP: GET /api/reports?sortBy=unknown_test_column
    ZAP->>API: Benign invalid sort value
    API->>DB: Unsafe ORDER BY construction
    DB-->>API: SQL/validation failure
    API-->>ZAP: Error response (implementation-dependent)
~~~

**Mũi tên trên mô tả tình huống giả lập, không phải bằng chứng actual trace**. Một số ứng dụng đã xử lý lỗi và trả status khác; chính vì thế phải lưu **actual request/response, source SHA, deployment digest và API contract** khi xác minh. Không dựng sơ đồ dựa vào giả định rồi nói nó là log đã quan sát.

### Đối chiếu với SAST

| Câu hỏi | SAST evidence | DAST evidence |
| --- | --- | --- |
| HTTP input có đi vào SQL syntax? | Trace/source review có thể chỉ rõ | DAST chỉ quan sát hành vi và lỗi |
| Endpoint có thể được gọi lúc chạy? | Không thể chứng minh runtime deployment | Valid baseline trên đúng staging |
| Scanner đã kiểm tra tệp này? | CLI target, parser/DB/source archive | Không trả lời được |
| Có rò dữ liệu thực? | Static finding không đủ | Cần bằng chứng riêng, không suy từ 5xx |
| Bản sửa có giữ chức năng? | Source diff/rule retest | Functional + negative input tests |

Đọc **cả hai loại bằng chứng** ngăn việc gắn nhầm một lỗi parsing/coverage với một exploit đã xác nhận.

## 19. Xác minh bản sửa lỗi code thay vì chỉ nhìn scanner

Với endpoint report, tập phép thử nên có:

| Case | sortBy | Expected theo hợp đồng sau fix | Điều nó chứng minh |
| --- | --- | --- | --- |
| **P1** | name | 200 với dữ liệu tổng hợp đã sort | Cho phép một giá trị trong allowlist |
| **P2** | created | 200, thứ tự hợp lệ | Chức năng vẫn hoạt động |
| **N1** | unknown_test_column | 400 theo contract, không gửi identifier tùy ý vào SQL | Chặn input ngoài allowlist |
| **N2** | chuỗi rỗng | 400 hoặc default an toàn theo contract | Validation/default rõ |
| **N3** | tên sort có phân biệt chữ hoa | Kết quả theo policy xác định | Không chấp nhận ngầm giá trị ngoài allowlist |
| **A1** | name dưới user không có quyền | 401/403, không lộ report | Auth/authz độc lập với SQL safety |

**Không phải một status code duy nhất xác minh tất cả điều kiện.** Phải quan sát **body, principal, source revision, server-side SQL selection/guard logic và side effects**. Với API có **tenant isolation**, cần thêm tests cho ownership, không coi allowlist sửa luôn bài toán quyền.

### Ví dụ contract tests dạng pseudocode

~~~text
given:
  staging deployment = fixed revision C2
  test user = qa-analyst with report-read permission
  fixture DB = synthetic_reports_v2

assert GET /api/reports?sortBy=name:
  status == 200
  response contains only authorized synthetic records

assert GET /api/reports?sortBy=unknown_test_column:
  status == 400
  response does not include raw SQL or stack traces

assert unprivileged user GET /api/reports?sortBy=name:
  status == 403 (or documented equivalent)
  no protected data in body
~~~

Đây là **đặc tả test**, không phải kết quả thực thi. Người học triển khai bằng JUnit/MockMvc hoặc test harness đã được duyệt; không tự đặt test PASS khi chưa chạy.

### Sau khi sửa, SAST phải chứng minh hai điều riêng

1. **Coverage restored:** ReportController.java hiện có trong actual Semgrep targets/CodeQL extraction.
2. **Condition remediated:** user-supplied sortBy không còn tạo SQL syntax, regression tests và ruleset có mục tiêu phù hợp.

Nếu source được phân tích đầy đủ mà query không báo, đó có thể là **khả năng detection**, hoặc vì code đã được sửa. Cần so **vulnerable fixture và fixed fixture** với cùng rule/query profile, chứ không chỉ đọc report rỗng.

## 20. Canary và golden fixtures: chứng minh rule chạy nhưng không phóng đại

Một bộ **positive/negative fixtures** giúp phát hiện rule bị tắt hoặc engine thay đổi:

- **Positive:** source tổng hợp mô tả đúng mẫu SQL concatenation mà rule hứa phát hiện.
- **Negative:** query parameter binding hoặc allowlist identifier như bản sửa.
- **Context:** wrapper/taint propagation nếu policy nói phải hỗ trợ.
- **Regression:** test lại ở cùng scanner version/ruleset và sau mỗi lần nâng.

### Tách “coverage sentinel” khỏi “vulnerability fixture”

Một số tổ chức đặt một **coverage marker** trong test-only source để xác minh có file thuộc một module được parser thấy. Nhưng marker **không chứng minh mọi method trong module, mọi rule hoặc mọi source-to-sink path được phân tích**.

Ví dụ:

~~~text
Expected:
  reports-api/ReportController.java included
  java parser/extractor processed it
  injection rule family enabled

Supporting checks:
  source inventory / scanner logs / CodeQL source archive
  test-only positive rule fixture triggers a known finding
  test-only negative fixture does not trigger

NOT sufficient:
  canary matched once => "100% SAST coverage"
~~~

**Không cài payload có thể khai thác vào production chỉ để làm canary.** Nếu dùng known-positive security fixtures, đặt trong **repo test/lab được kiểm soát**, đảm bảo không bị publish/deploy và có policy loại khỏi production runtime. Có thể dùng một rule marker vô hại để xác nhận parser selection, nhưng không đánh đồng marker với detection sensitivity.

## 21. Baseline mới sau khi phục hồi coverage: đặt tên findings đúng

Giả sử sau khi scan đầy đủ hơn trên **cùng commit C1**, Semgrep/CodeQL tạo 6 observations ở reports-api. Chúng **mới xuất hiện trong output**, nhưng không có nghĩa cả 6 vấn đề mới được developer đưa vào:

~~~text
R0: commit C1, scan profile S0 (chỉ orders-api)
    Reports module analyzed = NO
    Report-related findings = UNKNOWN, không phải 0

R1: commit C1, scan profile S1 (đã gồm reports-api)
    Reports module analyzed = YES
    New raw observations    = 6

AppSec triage (ví dụ giả định):
    Confirmed root causes  = 2
    False positives        = 1
    Needs information      = 3
~~~

### Gắn nhãn hợp lý

- **NEWLY_DETECTED_AFTER_COVERAGE_RESTORATION:** finding có thể đã tồn tại nhưng trước đây không được tool nhìn thấy.
- **NEWLY_INTRODUCED:** chỉ khi có bằng chứng một source change cụ thể đã tạo root cause trên nền scanner/scope so sánh được.
- **PERSISTENT:** cùng root cause đã có trong backlog và vẫn tồn tại.
- **VERIFIED_FIXED:** có source diff, tests và retest cùng phạm vi phù hợp.
- **NOT_COMPARABLE:** analysis trước/sau không cùng target/ruleset/source context.

Từ góc độ người dùng báo cáo, **R0 không có dữ liệu về reports-api**. Vì thế không dùng biểu đồ “0 → 6 vulnerabilities” để nói risk vừa đột ngột tăng ở ngày scan; ngày đó có thể chỉ là lúc **khôi phục khả năng nhìn thấy**.

### Trách nhiệm sau phục hồi

Những high-impact true positives vẫn phải được **ưu tiên xử lý theo impact**, dù được gọi “newly detected” chứ không phải “newly introduced”. Không thể viện lý do “lỗi cũ” để chấp nhận rủi ro vô thời hạn hoặc suppress hàng loạt.

## 22. Điều kiện tối thiểu cho một SAST Quality Gate fail-safe

Quality Gate nên chia thành **hai pha độc lập**:

1. **Validity/completeness gate:** đã quét đúng mã, ngôn ngữ, rule profiles, nguồn và phiên bản chưa?
2. **Findings/risk gate:** với các observations hợp lệ, chính sách severity, exploitability, triage và exception quyết định gì?

~~~mermaid
flowchart TD
    A["CI SAST run"] --> B{"Đúng commit, tool versions, reports?"}
    B -->|Không| X["INCOMPLETE / BLOCK"]
    B -->|Có| C{"Required paths, languages, modules đã xử lý?"}
    C -->|Không| X
    C -->|Có| D{"Rule/query family thực thi và parser không lỗi?"}
    D -->|Không| X
    D -->|Có| E["Triage findings + exceptions"]
    E --> F{"Blocking risk theo policy?"}
    F -->|Có| G["BLOCK / authorized review"]
    F -->|Không| H["PASS within documented scope"]
~~~

### Pseudocode evaluator

~~~text
function assess(run, requiredScope, securityPolicy):
    if not run.sourceRevisionMatchesCheckedOutCommit:
        return INCOMPLETE
    if not run.scannerCompleted or not run.reportReadable:
        return INCOMPLETE
    for requirement in requiredScope:
        if not run.hasVerifiedAnalysis(requirement):
            return INCOMPLETE
        if not run.hasExpectedRuleProfile(requirement):
            return INCOMPLETE
    if run.hasParserOrBuildFailuresAffectingRequiredScope:
        return INCOMPLETE
    if securityPolicy.hasBlockingFindings(run.reviewedFindings):
        return BLOCK
    if run.hasUnresolvedCriticalObservations:
        return REVIEW_REQUIRED_OR_BLOCK_BY_POLICY
    return PASS_IN_SCOPED_CONTEXT
~~~

Đây là **pseudocode**, không phải thư viện có sẵn. Đội phải cung cấp **proof of analysis** theo cấu trúc đã được kiểm thử, không chỉ một boolean do script luôn tự điền TRUE. Tùy mức rủi ro, **REVIEW_REQUIRED** có thể phải là trạng thái blocking trong CI.

## 23. Ví dụ CI/CD cải tiến — khai báo rõ phạm vi và build

Không có một workflow chung chạy được cho mọi monorepo. Dưới đây là **khung GitHub Actions** biểu thị ý tưởng: kiểm tra source inventory, chạy scanner trên đúng source, xác minh DB/coverage và chỉ sau đó áp policy.

~~~yaml
# VÍ DỤ HỌC THUẬT: cần scripts thật và settings/secrets tương ứng.
name: monorepo-sast-coverage

on:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read
  security-events: write

jobs:
  verify-and-scan:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"

      - name: Verify required components and source revision
        run: ./ci/security/check-required-sources.sh

      - name: Semgrep full-profile scan on approved source roots
        run: ./ci/security/run-semgrep-full.sh

      - uses: github/codeql-action/init@v4
        with:
          languages: java-kotlin
          build-mode: manual

      - name: Compile all required Java and Kotlin modules
        run: |
          ./gradlew --no-daemon \
            :services:orders-api:classes \
            :services:reports-api:classes \
            :services:identity-core:classes

      - uses: github/codeql-action/analyze@v4

      - name: Validate source coverage, tool statuses and gate
        if: always()
        run: ./ci/security/verify-sast-completeness-and-gate.sh
~~~

**Đây không phải workflow production sẵn dùng.** Ba scripts trong ví dụ **không được cung cấp**; phải do đội phát triển/test. Các Gradle task, JDK, CodeQL integration, permissions và repository settings cũng phải được xác minh thực tế. Nếu repo có TypeScript thuộc scope, cần **một profile/language analysis TypeScript bổ sung** và phải kiểm tra nó có report/coverage; job trên **chưa đáp ứng đủ cả bốn components**.

### Những điều cần sửa trước khi đưa workflow vào production

- Pin actions và scanner/tool images theo **reviewed commit SHA/digest**, không dựa lâu dài vào floating tags.
- Có quyền **security-events** chỉ nơi cần upload kết quả; hạn chế quyền cho untrusted PRs.
- Bảo đảm build scripts của PR **không được cấp production secrets** hoặc network credentials đặc quyền.
- Tạo **separate jobs** nếu việc xác minh reports/coverage phải chạy dù một scanner fail.
- Với code lớn, cân nhắc profile PR nhanh + scheduled full scan nhưng **không thay full coverage requirement bằng PR diff đơn thuần**.
- Định nghĩa cách xử lý failure, timeout, canceled jobs và reports missing.
- Kiểm tra **những files và modules thực sự được phân tích**, không chỉ tên tasks trong YAML.

### Caveat về if: always()

Một step **if: always()** có thể giúp ghi trạng thái khi bước trước fail, nhưng **không bảo đảm bước chạy được nếu runner bị kill, canceled hoặc hết thời gian**. Gate ngoài job phải biết **thiếu report** và không tự mặc định PASS. Với CI yêu cầu cao, có thể đặt coverage verification thành **required check độc lập** trên các artifact hợp lệ.

## 24. CodeQL database source archive và sai lệch trong extracted files

Tài liệu GitHub hướng dẫn trường hợp **fewer lines scanned than expected**: với compiled languages, **autobuild/manual** có thể chỉ nhìn thấy những source được build trong phân tích. Một cách xác minh là xem **source archive của database**.

Trong một số cấu hình GitHub CodeQL Action, có thể bật debug:

~~~yaml
# Trích đoạn debug theo tài liệu CodeQL; chỉ dùng khi có quyền.
- name: Initialize CodeQL
  uses: github/codeql-action/init@v4
  with:
    debug: true
    languages: java-kotlin
    build-mode: manual
~~~

Khi bật debug, artifact có thể chứa archive nguồn như **src.zip**. Reviewer có thể so **actual source archive** với expected paths để biết module nào chưa được extract. Nhưng **source archive chứa mã nội bộ, có thể nhạy cảm**, nên chỉ dùng theo quy trình quản lý quyền truy cập/retention. Không tải lên issue công khai hoặc chia sẻ raw archive cho người không có quyền.

### Không chỉ tìm tên file một cách qua loa

| Kiểm tra | Câu hỏi |
| --- | --- |
| Presence | ReportQueryService.java có trong database archive? |
| Build | Module reports-api đã compile trong tracing window? |
| Variants | Build code production hay chỉ unit-test stub? |
| Language | Kotlin/Java source có đúng mode và dependencies? |
| Rule execution | Query suite injection đã chạy không? |
| Revision | Archive source thuộc commit đang được gate? |

Nếu file có trong archive nhưng model không phát hiện lỗi, đó **không tự là coverage gap cấp file**; cần kiểm tra extraction quality và **rule detection**. Ngược lại, một SARIF chỉ có findings ở orders-api chưa đủ để khẳng định reports-api không được phân tích.

Nguồn: [GitHub — CodeQL scanned fewer lines than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected).

## 25. Theo dõi SAST coverage drift sau khi đã sửa sự cố

Nếu đội chỉ sửa target một lần, vài sprint sau một service mới có thể lại không được scan. Cần một **đường kiểm tra drift** theo thay đổi architecture:

~~~mermaid
flowchart LR
    A["Repo/service inventory thay đổi"] --> B["Coverage contract update"]
    B --> C["CI resolves required source units"]
    C --> D["Scanner runs + extraction evidence"]
    D --> E{"Required coverage matches?"}
    E -->|Không| F["BLOCK + owner ticket"]
    E -->|Có| G["Finding/risk policy"]
    G --> H["PR/release result with provenance"]
~~~

### Chỉ số vận hành nên theo dõi

| Metric | Mục đích | Cạm bẫy |
| --- | --- | --- |
| Required modules vs verified modules | Bắt module mới chưa được đăng ký | Module quá lớn nhỏ khác nhau |
| Required languages vs configured analyzers | Bắt Kotlin/TS missing profile | “Language listed” chưa chắc extracted |
| Skipped/parse-error files | Phát hiện giảm coverage âm thầm | Log format thay theo tool version |
| CodeQL DB source coverage | Kiểm tra build/extraction | DB archive không thay mọi rule execution checks |
| Semgrep target/skips | Phát hiện ignore/root sai | Findings JSON không liệt kê mọi file |
| Scan duration | Theo dõi resource/cost | Không tối ưu bằng cách bỏ security code |
| Confirmed TPs per root cause | Ưu tiên remediation | Raw alert count không phải TP count |
| Quality Gate completeness status | Không fail-open | Required status phải được bảo vệ khỏi giả mạo |

Một biến động **alerts giảm đột ngột** sau refactor hoặc đổi cấu hình nên kích hoạt **coverage investigation** trước khi công bố risk đã giảm. Ngược lại, alerts tăng sau khi mở rộng scope có thể là **newly detected old weaknesses** cần triage, không tự gán “developer vừa tạo lỗi”.

## 26. Quản lý accepted risks và exceptions trong tình huống coverage gap

Một **false positive** là cảnh báo không phản ánh đúng nguy cơ theo quy tắc và context. Một **accepted risk** là vấn đề thật được chấp nhận có thẩm quyền, phạm vi và hạn. Một **suppressed finding** là cách tool/policy che một kết quả có điều kiện.

**Không được tạo accepted-risk record để che cả một module chưa phân tích.** Khi **không có dữ liệu scanner**, chưa biết những findings sẽ xuất hiện. Đó là **coverage exception**, phải được xử lý bằng quy trình riêng, thời hạn ngắn/compensating review nếu tổ chức cho phép.

### Ví dụ quyết định có trách nhiệm

~~~yaml
# Bản ghi nội bộ minh họa, không phải chấp thuận rủi ro thật.
coverage_exception:
  id: "coverage-demo-007"
  affected_module: "identity-core"
  condition: "CodeQL Kotlin extraction unavailable during migration"
  impact: "Authorization-related code not analyzed in required lane"
  owner: "identity-service-owner"
  security_reviewer: "appsec-reviewer"
  decision: "MANUAL_REVIEW_REQUIRED"
  compensating_checks:
    - "Focused code review on changed trust boundaries"
    - "Approved authorization regression tests"
  expiry: "set-a-real-short-expiry-if-approved"
  next_action: "Restore Kotlin SAST extraction and verify source coverage"
~~~

**Exception không biến coverage thành COMPLETE.** Báo cáo vẫn phải ghi **INCOMPLETE_WITH_AUTHORIZED_EXCEPTION** hoặc nhãn tương đương, và không được dùng quyết định đó để tự coi các lỗ hổng chưa thấy là false positives.

## 27. Hồ sơ bằng chứng cuối cùng sau remediation

Để làm rõ tình trạng source và công cụ, đội tạo một **run manifest** mới thay vì sửa kết quả của job cũ:

~~~yaml
# Schema báo cáo NỘI BỘ MINH HỌA, không phải output native.
sast_run:
  run_id: "demo-ci-0170"
  service: "northstar-orders"
  source_revision: "C2-example-fixed-commit"
  target_branch: "main"

  expected:
    required_components: 4
    required_source_files_in_example: 136
    required_languages: ["java", "kotlin", "typescript"]

  tools:
    semgrep:
      version: "pinned-version-recorded-by-ci"
      ruleset_digest: "approved-ruleset-hash"
      working_directory: "repository-root"
      target_roots: ["services", "apps"]
      execution_status: "completed"
      target_selection_evidence: "restricted://demo-ci-0170/semgrep-targets"
    codeql_java_kotlin:
      version: "pinned-codeql-version"
      mode: "manual"
      extraction_status: "completed"
      covered_modules:
        - "orders-api"
        - "reports-api"
        - "identity-core"
      database_evidence: "restricted://demo-ci-0170/db-archive"
    typescript_profile:
      tool: "approved-sast-tool"
      execution_status: "completed"
      evidence: "restricted://demo-ci-0170/typescript"

  results:
    verified_required_components: 4
    observed_findings: "record-actual-number"
    unresolved_review_items: "record-actual-number"
    confirmed_fixes: "record-actual-fix-evidence"
    scanner_errors_affecting_scope: false

  decision:
    coverage: "PASS_IN_DEFINED_SCOPE"
    findings_gate: "EVALUATE_SEPARATELY"
    owner: "appsec-release-reviewer"
~~~

Mọi version, count, status trong bản mẫu là **minh họa cách ghi**, không phải bằng chứng các scanners đã chạy. Để tuyên bố 4/4 thật, phải có artifacts đã xác minh của **cả bốn components**. Nếu source inventory đã thay đổi từ C1 sang C2, cũng phải cập nhật **mẫu số** theo source/deploy scope thật.

### Vì sao cần hai run IDs?

| Run | Trạng thái | Lý do giữ |
| --- | --- | --- |
| **R0 = demo-ci-0142** | Scanner processes SUCCESS, overall coverage INCOMPLETE | Audit lỗi cấu hình gốc |
| **R1 = demo-ci-0170** | Kết quả đánh giá lại sau remediation | Chứng minh cải thiện coverage + fix |

Đừng sửa artifact R0 thành “PASS 4/4”; nó sẽ phá chuỗi bằng chứng rằng pipeline từng có blind spot. R1 phải tham chiếu **tại sao và cách** phạm vi được phục hồi.

## 28. Nếu files đã được scan mà vẫn không có cảnh báo thì sao?

Đây là một nhánh khác của điều tra, không nên nhầm với incident chính.

### Giả sử

- reports-api hiện **có trong CodeQL source archive** và Semgrep selected files.
- Parser/extractor xử lý thành công.
- SQL-related query suite thực sự chạy.
- Đoạn SQL nối từ sortBy vẫn tồn tại.
- Cả hai tools không phát hiện finding.

Khi đó không được báo “coverage đủ nên chắc không còn bug”. Phải kiểm tra **rule contract và model**:

1. Rule Semgrep có phát hiện **SQL identifier concatenation trong ORDER BY** hay chỉ input trong WHERE?
2. Source là **@RequestParam** đã được taint model nhận diện không?
3. Sink **JdbcTemplate.query** có được model như SQL execution sink không?
4. Liệu nối chuỗi xảy ra **qua wrapper/helper** mà bản engine không theo được?
5. Có sanitization/validation thực sự từ allowlist mà tool không nhận diện hoặc nhận diện nhầm?
6. Có rule path exclusions, suppression hoặc severity filtering làm mất visibility?
7. Một **positive fixture tương đương** có được rule phát hiện không?
8. Có **known false negative** cần custom query, manual review hoặc tool khác không?

### Bảng hai chiều

| Source có trong actual analysis? | Relevant rule/model có khả năng phát hiện? | Kết luận |
| --- | --- | --- |
| Không | Bất kỳ | **Coverage gap** |
| Có | Không | **Detection capability gap** |
| Có | Có, chưa báo | **Potential false negative**, cần điều tra |
| Có | Có, báo | Triage TP/FP, impact và fix |
| Chưa xác minh | Chưa xác minh | **UNKNOWN**, không tuyên bố PASS |

**No alerts** là một observation của tool. Muốn kết luận “không có điều kiện lỗ hổng trong phạm vi” phải có thêm **rule/model coverage, test oracle và human review** tương xứng. Với logic quyền nghiệp vụ như BOLA, nhiều khi cần DAST role/object matrix thay vì chờ một SAST rule tổng quát phát hiện tất cả.

## 29. Bài thực hành 1 — Tìm phạm vi bị bỏ qua trong lệnh CI

### Đề bài

Monorepo có các thư mục:

~~~text
services/orders-api/src/main/java/
services/reports-api/src/main/java/
services/identity-core/src/main/kotlin/
apps/admin-console/src/
~~~

Job Semgrep:

~~~yaml
- name: Security scan
  working-directory: services/orders-api
  run: semgrep scan --config ../../security/semgrep-policy.yml --json .
~~~

Câu hỏi:

1. Target thực của dấu chấm là gì?
2. Có thể suy jobs đã quét reports-api và identity-core không?
3. Khi đổi sang scan từ root, còn tối thiểu ba nguyên nhân nào có thể khiến reports-api không được phân tích?
4. Nếu output JSON không liệt kê ReportController.java, có đủ chứng minh nó chưa được scan không?
5. Nếu scanner exit 0 nhưng reports-api chưa được chọn, verdict overall nên là gì?

### Đáp án

**1.** **services/orders-api** vì working directory đang là thư mục này.

**2.** Không. Chỉ có bằng chứng target orders-api, còn những mô-đun khác phải được kiểm tra bằng logs/config.

**3.** **.semgrepignore/.gitignore**, CLI --exclude/rule paths, rule language support/parse errors hoặc các giới hạn targeting khác.

**4.** Không. JSON findings có thể chỉ liệt kê **tệp xuất hiện findings**; file không có findings có thể vẫn được scan.

**5.** **INCOMPLETE_SAST_COVERAGE**, không được ghi toàn monorepo sạch. Giữ findings đã có và tạo owner/ticket sửa scope.

## 30. Bài thực hành 2 — CodeQL xanh nhưng Kotlin bị bỏ qua

### Đề bài

Ứng dụng dùng Java và Kotlin. Workflow:

~~~yaml
- uses: github/codeql-action/init@v4
  with:
    languages: java-kotlin
    build-mode: none
- uses: github/codeql-action/analyze@v4
~~~

CodeQL trả job **success**, repository có **16 tệp Kotlin quan trọng** trong identity-core.

### Câu hỏi

1. Job xanh có chứng minh 16 tệp Kotlin đã được analyzed không?
2. Kotlin với CodeQL build-mode none có giới hạn gì?
3. Nếu chuyển sang manual, cần thêm bằng chứng nào?
4. Việc thêm Java unit tests có bảo đảm Kotlin được extract không?
5. Khi thiếu identity-core, có được tính 0 Kotlin findings là “no issue” không?

### Đáp án

**1.** Không. Job hoàn thành trong profile đã cấu hình.

**2.** **Kotlin không được phân tích trong build-mode none** theo tài liệu CodeQL; cần **autobuild/manual** với build phù hợp.

**3.** Build logs/extractor diagnostics, source archive/database evidence có **identity-core Kotlin**, query suite đúng, commit/revision và scan completion.

**4.** Không. Có test Java xanh không chứng minh Kotlin compiler/extractor đã xử lý module trong CodeQL tracing window.

**5.** Không. Ghi **INCOMPLETE_KOTLIN_COVERAGE** và xử lý trước khi áp findings gate cho phạm vi Kotlin.

## 31. Bài thực hành 3 — Tính độ phủ và đánh giá Quality Gate

### Đề bài

Service inventory giả định:

~~~text
Required modules:
  orders-api        80 files
  reports-api       28 files
  identity-core     16 files
  admin-console     12 files

Verified actual SAST analysis:
  orders-api        80 files
  reports-api        0 files
  identity-core      0 files
  admin-console      0 files

Tool exit codes: 0
Blocking findings: 0
~~~

### Câu hỏi

1. Tính **verified required-file coverage**.
2. Tính **required-component coverage**.
3. Nếu CodeQL và Semgrep đều quét 80 tệp orders-api, có được tính 160/136 không?
4. Giả sử release policy yêu cầu reports-api và identity-core bắt buộc được SAST; kết quả CI đúng là gì?
5. Vì sao 58,8% không nói rằng 41,2% những lỗ hổng đã bị bỏ sót?
6. Có thể dùng phép thử ZAP 200 OK trên reports-api để xác nhận CodeQL đã phân tích reports-api không?

### Đáp án

**1.** 80/(80+28+16+12) = **80/136 ≈ 58,8%**.

**2.** Có 1/4 components được xác minh **≈ 25%**.

**3.** Không. Cùng một file được hai tools quét vẫn là **một source unit**, không cộng trùng.

**4.** **INCOMPLETE_SAST_COVERAGE** và **BLOCK/REVIEW_REQUIRED theo policy**, không PASS toàn bộ.

**5.** **File coverage** không đo xác suất vulnerability hoặc recall của detector. Một module nhỏ có thể chứa code rủi ro cao; một file được scan cũng có thể có nhiều paths/rules không được phát hiện.

**6.** Không. ZAP quan sát **runtime HTTP**, không cung cấp bằng chứng **CodeQL extraction**. Phải dùng CodeQL build/DB diagnostics hoặc source archive.

## 32. Bài thực hành 4 — Phân biệt finding mới và lỗ hổng mới

### Đề bài

Sau khi sửa cấu hình scanner, nhóm giữ **cùng commit C1** và chạy:

~~~text
R0: source C1, scan orders-api only
    reports-api coverage = missing
    reports-api findings = unknown

R1: source C1, scan all required modules
    new raw findings in reports-api = 6

Reviewed outcome:
    2 confirmed root causes
    1 false positive
    3 needs information
~~~

Câu hỏi:

1. Có thể khẳng định developer vừa giới thiệu 6 lỗ hổng mới không?
2. “Tỷ lệ false positive = 1/6” có thể gọi là scanner precision không?
3. Hai root causes đã xác minh nên được xử lý thế nào?
4. Ba findings chưa rõ nên nhận trạng thái gì?
5. Có nên cập nhật R0 thành “0 findings on reports-api” cho đồng bộ bảng số không?

### Đáp án

**1.** Không. Source C1 giữ nguyên, chỉ **phạm vi phân tích được phục hồi**. Các outputs này là **newly detected** hoặc chưa phân loại.

**2.** Không. Có **3 unknown**, và precision cần TP/FP được review trên sample có ý nghĩa; raw count không đo recall hoặc toàn bộ scanner.

**3.** Triage severity/impact/exposure, assign owner và SLA; sửa root cause, thêm tests, retest cùng scanner/scope.

**4.** **NEEDS_INFORMATION** với owner, evidence gaps và thời hạn review; không mặc định false positive.

**5.** Không. R0 phải giữ immutable và ghi **reports-api not analyzed**. Điều đó khác với **đã scan và không báo finding**.

## 33. Bài thực hành 5 — Khi nào cần DAST và khi nào cần sửa SAST?

### Đề bài

Một QA gửi hai yêu cầu tới staging trong scope:

~~~http
GET /api/reports?sortBy=name HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
~~~

~~~http
GET /api/reports?sortBy=unknown_test_column HTTP/1.1
Host: staging.example.test
Authorization: Bearer <REDACTED_QA_TOKEN>
~~~

Request thứ hai trả lỗi database-related. Đội SAST đưa ra hai câu:

> “ZAP thấy SQL error, vậy SQL injection đã khai thác thành công.”

> “CodeQL không thấy lỗ hổng nên ta không cần sửa source.”

### Câu hỏi

1. Hai câu trên sai ở đâu?
2. Evidence nào khẳng định **SQL construction risk** trong ví dụ?
3. Vì sao bind **ORDER BY column name** bằng placeholder không phải cách sửa trực tiếp?
4. Sau khi sửa bằng allowlist, cần các positive/negative checks nào?
5. Nếu SAST báo 0 findings vì reports-api vẫn chưa vào target, bạn có được đóng issue không?

### Đáp án

**1.** HTTP 5xx/SQL error không tự chứng minh exploit; CodeQL không báo trong scope chưa xác minh không thể dùng làm bằng chứng code an toàn.

**2.** HTTP **sortBy** được nối vào SQL text ở source; code review cho thấy data trở thành SQL syntax.

**3.** JDBC bind parameters đại diện **data values**, không thay thế SQL **identifier grammar**. Dùng allowlist **key → server-owned constant column name**.

**4.** sortBy=name/created giữ tính năng; unknown_test_column bị từ chối 400; principal thiếu quyền bị 401/403; dữ liệu synthetic đúng tenant và không lộ raw SQL.

**5.** Không. Phải vừa sửa source/test, vừa xác minh scanner thực sự phân tích file và rule/query có cơ hội chạy; coverage gap vẫn là một blocker độc lập.

## 34. Những sai lầm vận hành thường gặp

| Ngộ nhận/thao tác | Hậu quả | Thực hành đúng |
| --- | --- | --- |
| “CI xanh nghĩa là mọi thứ được quét” | Module mới không có coverage | Required-source inventory + completion gate |
| Đặt tên job “full scan” nhưng working-directory hẹp | Scan một submodule | Xem CLI target và effective working directory |
| Xem **0 alerts** là 0 lỗ hổng | False assurance | Tách run validity, coverage và findings |
| Dùng số paths trong SARIF làm tổng scanned files | Thiếu các file không có finding | Dùng target/parser/extraction evidence |
| Bỏ qua .semgrepignore vì root target đã đúng | Source vẫn bị loại | Đọc effective ignores và skipped reasons |
| Nghĩ .gitignore luôn loại cả tracked files | Dự đoán scope sai | Kiểm tra semantics/diagnostics theo CLI version |
| Chỉ kiểm tra CLI --include, quên rule paths | Rule không áp cho file | Review ruleset và path filters |
| Semgrep chỉ chạy Java rules trên TypeScript | TS code không có detection thích hợp | Pin rule/language coverage |
| “CodeQL build succeeded” = đủ toàn repo | Manual build có thể chỉ compile một module | DB source archive/build logs |
| Java CodeQL build-mode none cho Kotlin | Kotlin bị bỏ ngoài analysis | Chọn autobuild/manual phù hợp |
| Chạy CodeQL java-kotlin, cho rằng TS cũng đã scan | Thiếu language profile | Thêm javascript-typescript hoặc tool được duyệt |
| Build hoàn thành từ cache, không kiểm tra extractor | Missing source compilation | Kiểm tra extraction evidence, build phù hợp |
| PR diff-only được coi là deep full scan | Code cũ không được đánh giá định kỳ | PR gate + full scan có kiểm chứng |
| Đếm 80 Semgrep + 80 CodeQL = 160 unique files | Thổi phồng coverage | Union unique source units |
| Chỉ có tỷ lệ file, không có critical component gates | Bỏ sót module nhỏ nhưng nhạy cảm | Mandatory coverage cho trust boundaries |
| Xóa report R0 sau khi sửa CI | Mất audit trace | Immutable R0 + new validated R1 |
| Coi 6 outputs mới là 6 bugs do PR mới | Gán sai nguyên nhân | Newly detected vs newly introduced |
| Suppress các findings mới vì “đã có từ lâu” | Bỏ qua rủi ro thật | Triage, owner, risk SLA |
| Chấp nhận rủi ro cho cả module chưa quét | Che unknown risks | Coverage exception riêng, có hạn |
| Dùng ZAP 0 alerts để bác bỏ SQL source weakness | Nhầm DAST với SAST | Code evidence + DAST scoped validation |
| Dùng HTTP 500 làm bằng chứng exploit | Kết luận vượt chứng cứ | Xác minh source/root cause, benign tests |
| Tắt authentication để ZAP vào được private API | Môi trường không đại diện | Test identity và verified session |
| Chạy ZAP active scan trên production để “chắc hơn” | Tác động dữ liệu/hệ thống | Staging cô lập, scope và budgets |
| DAST thử nhiều user với một token ADMIN | Không kiểm tra quyền USER | Ma trận principal/ownership |
| CI script thiếu artifact nhưng mặc định findings=[] | Fail-open nghiêm trọng | INCOMPLETE khi report không hợp lệ |
| Bật --verbose và công khai raw logs chứa secrets | Lộ dữ liệu/paths | Redaction, RBAC, retention |
| Upgrade scanner rồi chỉ so số findings | Chênh do rule/model/scope | Same-source dual-run, semantic mapping |

### Khi thấy số alerts giảm mạnh, đặt câu hỏi gì?

1. Source revision/deployment có đổi không?
2. Scanner/ruleset/query suite và profile có đổi không?
3. Số modules/languages và files đã phân tích có giảm không?
4. Có exclusions, parser failures, build/cache changes hoặc timeout?
5. Kết quả được trình bày theo PR/new-code filters hay full scan?
6. Có suppressions/accepted risks mới mà chưa review?
7. Nếu DAST, authentication/fixture/route/state có còn hợp lệ không?

**Không thể xem số alerts giảm như thành tựu bảo mật** trước khi chứng minh các tầng phân tích vẫn tương đương hoặc tốt hơn.

## 35. Checklist nghiệm thu việc phục hồi SAST coverage

**Xác định phạm vi**

- [ ] Có source inventory được service owner xác nhận, không chỉ từ scan config.
- [ ] Định nghĩa required components, language, critical paths và exclusions.
- [ ] Mỗi component có owner, profile/rule family và policy trạng thái.
- [ ] Đã xác nhận source revision, branch và deploy/release target.
- [ ] Mọi generated/untracked source cần kiểm tra đều được xử lý theo policy.

**Semgrep**

- [ ] Scan root/working directory được xác minh, không nhầm dấu chấm với root repo.
- [ ] Config/version/ruleset được pin hoặc ghi digest.
- [ ] .semgrepignore/.gitignore, CLI include/exclude và rule paths đã rà.
- [ ] Đã đọc skipped/parsed/target diagnostics bằng đúng CLI version.
- [ ] Rule Java/TypeScript có mặt đúng profile và test fixtures tương ứng.
- [ ] Không lấy JSON findings làm toàn bộ scanned-file inventory.
- [ ] PR diff mode và full scan được báo phân biệt.

**CodeQL**

- [ ] Language matrix đúng với Java/Kotlin/TypeScript trong inventory.
- [ ] Build mode phù hợp; **Kotlin không ở none** nếu required.
- [ ] Manual/autobuild thật sự cover các module cần phân tích.
- [ ] Đã kiểm tra parser/extractor/database warnings và build/cache.
- [ ] Source archive/DB evidence có các tệp critical được yêu cầu.
- [ ] Query suite, model, rule results và upload SARIF đúng source revision.
- [ ] Không lẫn kết quả stale configurations của branch/run cũ.

**Độ phủ và quyết định**

- [ ] Tách required, selected, parsed/extracted, rule-executed và findings.
- [ ] Critical modules có điều kiện gate rõ; không chỉ tỷ lệ files.
- [ ] Union unique source units, không cộng trùng giữa tools.
- [ ] Khi thiếu required coverage: **INCOMPLETE/BLOCK hoặc review theo policy**.
- [ ] Mọi unknown/parse errors/timeout không được gắn “0 findings”.
- [ ] Newly detected, newly introduced, FP, needs-information được triage riêng.
- [ ] R0 giữ nguyên; R1 có run ID/artifacts/approvals và repeatable evidence.
- [ ] CI có regression test tự phát hiện missing module hoặc missing artifact.

**Liên hệ DAST và an toàn**

- [ ] Nếu dùng ZAP, chỉ quét staging được duyệt với test identities và synthetic data.
- [ ] Có request/response expected–observed, không chỉ status hoặc alert count.
- [ ] DAST active dùng budgets, allowed methods, stop criteria và cleanup.
- [ ] Kết luận code risk dựa vào source/context; không gọi HTTP error là exploit thành công.
- [ ] Reports, source archive, logs và HTTP history có redaction/RBAC/retention.
- [ ] Không đặt credentials đặc quyền vào runner của PR chưa tin cậy.
- [ ] Bản sửa SQL dùng allowlist tên cột và được retest functional/security.

## 36. Kết luận và tài liệu để tra cứu khi triển khai

**Tình huống “SAST chạy thành công nhưng bỏ qua một phần mã quan trọng” minh họa một thất bại của *coverage governance*, không đơn thuần là lỗi detector.** Semgrep có thể chạy thành công trên đúng thư mục được chỉ định nhưng thư mục đó không bao trùm toàn repo. CodeQL có thể phân tích database hợp lệ nhưng chỉ chứa source mà build/extractor đã nhìn thấy. Kotlin có yêu cầu build mode riêng; TypeScript cần analysis profile đúng ngôn ngữ. Vì vậy **job xanh, SARIF được upload và 0 blocking findings không đủ để tuyên bố an toàn**.

Trong thực hành, trước hết tạo **expected-source inventory**, đối chiếu actual targets/parsed/extracted files và queries, rồi mới triage các findings. Khi phục hồi độ phủ, những cảnh báo “mới” có thể là **newly detected old issues**. Phải giữ report cũ bất biến, sửa root cause có kiểm chứng, dùng ZAP/DAST được phê duyệt để bổ sung quan sát runtime, rồi đưa **coverage completeness** thành điều kiện bắt buộc **trước findings gate** trong CI/CD. Một hệ thống DevSecOps đáng tin không chỉ biết **scan đã chạy chưa**, mà còn trả lời được **đã kiểm tra cái gì, chưa kiểm tra cái gì và tại sao**.

### Tài liệu chính thức

- [Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code): đường dẫn ignore, .semgrepignore, .gitignore, rule suppression và diagnostics.
- [Semgrep — CLI reference](https://semgrep.dev/docs/cli-reference): scan/ci, targets, exit statuses và flags.
- [Semgrep — Add Semgrep to CI](https://semgrep.dev/docs/semgrep-ci/overview): full/diff scans và kết nối CI.
- [GitHub — CodeQL build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages): none/autobuild/manual, Java/Kotlin.
- [GitHub — Fewer lines scanned than expected](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/fewer-lines-scanned-than-expected): manual build và database source archive.
- [GitHub — Kotlin in no-build mode](https://docs.github.com/en/code-security/reference/code-scanning/troubleshoot-analysis-errors/kotlin-detected-in-no-build): Kotlin extraction warning.
- [GitHub — Preparing code for CodeQL analysis](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/prepare-code-for-analysis): extraction và build considerations.
- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/): Context, Proxy, passive/active scanning và automation.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries và allowlist cho SQL identifiers.

**Lưu ý:** tất cả dữ liệu, lệnh, người dùng, số liệu và source paths trong bài là **minh họa học thuật**. Không có scanner hoặc ứng dụng nào đã được chạy trong quá trình soạn bài. Khi áp dụng, phải đối chiếu theo **version đã pin, scope đã phê duyệt, code và evidence của dự án thật**, tránh đưa dữ liệu bí mật hoặc payload nguy hiểm vào môi trường ngoài quyền kiểm thử.
