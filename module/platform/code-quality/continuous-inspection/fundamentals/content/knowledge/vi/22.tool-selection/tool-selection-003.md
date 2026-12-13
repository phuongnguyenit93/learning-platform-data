# Vai trò của Checkstyle, PMD, SpotBugs, Error Prone và ArchUnit

Một dự án Java có thể dùng nhiều công cụ kiểm tra chất lượng cùng lúc. Checkstyle phát hiện vi phạm quy ước mã; PMD tìm các mẫu code smell và lỗi tiềm ẩn trong cấu trúc source; SpotBugs phân tích bytecode để tìm bug patterns; Error Prone bổ sung kiểm tra ngay trong quá trình biên dịch bằng javac; ArchUnit kiểm tra các quy tắc kiến trúc giữa package, layer và module. Chúng cùng hỗ trợ continuous inspection nhưng giải quyết những câu hỏi khác nhau.

Chọn công cụ không chỉ dựa trên số lượng rule. Nhóm cần biết công cụ đọc source hay bytecode, có cần compiler/classpath không, phản hồi ở giai đoạn nào, tạo loại finding nào và có thể đưa kết quả vào quality gate ra sao. Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, giúp bạn hiểu vai trò của năm công cụ Java, cách phối hợp chúng và cách tích hợp vào commit, pull request (PR) và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mục tiêu và mô hình phân tích của Checkstyle, PMD, SpotBugs, Error Prone và ArchUnit.
- Phân biệt kiểm tra style, source-level static analysis, bytecode analysis, compiler-integrated checks và architecture tests.
- Chọn công cụ theo loại vấn đề cần phát hiện và thời điểm cần phản hồi.
- Hiểu input, output và giới hạn của từng công cụ.
- Kết hợp các công cụ mà không tạo ra nhiều rule trùng lặp hoặc pipeline quá chậm.
- Tích hợp kiểm tra vào Maven/Gradle, IDE, commit, PR và CI.
- Quản lý cấu hình, version, suppression, report và điều kiện quality gate.

## 2. Bức tranh tổng thể: năm công cụ, năm vai trò chính

| Công cụ | Vai trò chính | Đầu vào phân tích điển hình | Thời điểm phù hợp | Vấn đề nổi bật |
|---|---|---|---|---|
| **Checkstyle** | Kiểm tra coding conventions và cấu trúc source theo quy tắc. | File `.java`, cấu hình rule và language level. | IDE, pre-commit, CI. | Naming, import, format, braces, layout và convention. |
| **PMD** | Static analysis trên source/AST để tìm code smell và một số lỗi tiềm ẩn. | Source code, ruleset; một số rule có thể cần type resolution. | IDE, build, CI. | Design issues, error-prone patterns, maintainability và một số vấn đề hiệu năng. |
| **SpotBugs** | Phân tích bytecode để tìm các mẫu bug. | Compiled `.class` files và classpath bổ sung khi cần. | Sau compile, CI. | Null-related bugs, bad practices, concurrency/resource patterns và các bug pattern khác. |
| **Error Prone** | Kiểm tra trong quá trình biên dịch Java bằng javac. | Source, compiler model, JDK và dependency classpath. | Local build, IDE/build integration, CI compile. | API misuse và các mẫu code dễ gây lỗi mà compiler-integrated checker nhận diện. |
| **ArchUnit** | Kiểm thử và thực thi quy tắc kiến trúc bằng code. | Compiled classes được import vào architecture test. | Unit/architecture test, CI. | Layer dependencies, package cycles, naming, module boundaries và dependency direction. |

Đây là cách phân loại theo vai trò phổ biến. Khả năng cụ thể phụ thuộc phiên bản, plugin và cấu hình. Ví dụ, PMD có các khả năng bổ sung ngoài kiểm tra source cơ bản; một số analyzer đọc source vẫn cần classpath để phân giải kiểu. Hãy xem tài liệu của phiên bản thực tế trước khi thiết kế pipeline.

## 3. Checkstyle – giữ quy ước mã nhất quán

Checkstyle kiểm tra source Java theo một tập quy tắc có cấu hình. Mục tiêu chính là giúp codebase tuân theo coding conventions đã thống nhất để code dễ đọc, review và duy trì.

### Những gì Checkstyle thường kiểm tra

- Quy tắc đặt tên class, method, field, parameter và package.
- Thứ tự import, import không dùng và import wildcard theo policy.
- Indentation, khoảng trắng, dấu ngoặc và bố cục khối lệnh.
- Javadoc và một số yêu cầu tài liệu.
- Kích thước file, method hoặc số lượng dòng theo ngưỡng cấu hình.
- Modifier, visibility và một số cấu trúc source.

Ví dụ, nhóm có thể quy định class dùng PascalCase, constant theo quy ước nhất quán, mỗi statement kết thúc bằng dấu chấm phẩy và import được sắp xếp theo nhóm. Checkstyle giúp phát hiện vi phạm ngay trong editor hoặc CI.

### Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| Input | Java source files, Checkstyle configuration, phiên bản Checkstyle và encoding/language settings phù hợp. |
| Output | Danh sách violation theo file/dòng, rule/check name, severity và report. |
| Success criteria | Phạm vi source được phân tích; không có violation blocking theo policy; report hợp lệ. |
| Giới hạn | Chủ yếu kiểm tra source conventions/cấu trúc; không thay thế kiểm tra ngữ nghĩa, bug patterns hay architecture tests. |

### Ví dụ cấu hình minh họa

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidInlineConditionals"/>
        <module name="NeedBraces"/>
        <module name="UnusedImports"/>
    </module>
</module>
```

Đây là cấu hình rút gọn để minh họa cách tổ chức check. Hãy kiểm tra tên check, DTD và tính tương thích với phiên bản Checkstyle được pin trong dự án. Một số check nằm ở cấp `Checker`, một số nằm dưới `TreeWalker`; không phải check nào cũng có thể đặt ở cùng vị trí.

### Khi nào nên dùng?

Checkstyle phù hợp khi nhóm cần:

- Chuẩn hóa cách viết code giữa nhiều developer.
- Phản hồi nhanh về style trong IDE và trước commit.
- Giảm tranh luận lặp lại trong code review về format và convention.
- Ngăn vi phạm quy ước mới đi vào nhánh chính.

Không nên dùng Checkstyle như bằng chứng rằng code không có bug. Một file hoàn toàn đúng style vẫn có thể chứa lỗi logic, lỗ hổng bảo mật hoặc dependency sai kiến trúc.

## 4. PMD – tìm code smell và lỗi tiềm ẩn trong source

PMD phân tích cấu trúc source, thường thông qua abstract syntax tree (AST), rồi áp dụng các rule để phát hiện mẫu code đáng chú ý. So với Checkstyle, PMD thường tập trung nhiều hơn vào chất lượng thiết kế, cách dùng cấu trúc ngôn ngữ và các mẫu có thể dẫn đến bug hoặc chi phí bảo trì.

### Những nhóm vấn đề PMD có thể hỗ trợ

- Best practices và cách sử dụng API.
- Code smell, dead code hoặc logic dư thừa.
- Design issues như class/method quá lớn hoặc cấu trúc khó duy trì.
- Một số mẫu có nguy cơ gây lỗi hoặc hiệu năng kém.
- Quy tắc liên quan đến concurrency và security tùy ruleset/version.
- Copy-paste detection thông qua công cụ CPD đi kèm hệ sinh thái PMD.

### Ví dụ về vấn đề

Một method có nhiều nhánh lồng nhau, biến không được sử dụng hoặc một biểu thức có thể viết rõ hơn có thể được PMD báo theo rule tương ứng. Developer xem rule description, đánh giá ngữ cảnh và quyết định sửa. Không phải finding nào cũng là bug: nhiều rule là maintainability advice hoặc coding practice.

### Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| Input | Java source, ruleset, language version và cấu hình bổ sung. Một số khả năng type resolution cần auxiliary classpath. |
| Output | Findings theo rule, file/dòng, priority/violation metadata và report. CPD có thể tạo kết quả clone groups riêng. |
| Success criteria | Source scope hợp lệ; parser và rule execution hoàn tất; violation được phân loại theo policy. |
| Giới hạn | Không phải mọi rule đều chứng minh lỗi runtime; kết quả phụ thuộc ruleset, language support và ngữ cảnh. |

### Ví dụ ruleset minh họa

```xml
<?xml version="1.0"?>
<ruleset name="Project Java Rules"
         xmlns="http://pmd.sourceforge.net/ruleset/2.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://pmd.sourceforge.net/ruleset/2.0.0
         https://pmd.sourceforge.io/ruleset_2_0_0.xsd">
    <description>Selected rules for the project.</description>
    <rule ref="category/java/bestpractices.xml"/>
    <rule ref="category/java/errorprone.xml"/>
</ruleset>
```

Đây là ví dụ cấu trúc ruleset theo cách tổ chức của các phiên bản PMD hiện đại; đường dẫn category và schema cần được đối chiếu với phiên bản đã chọn. Trong dự án thật, nên chọn rule có chủ đích, loại bỏ hoặc cấu hình rule không phù hợp và review tác động trước khi áp dụng blocking.

### PMD và CPD

CPD (Copy/Paste Detector) tìm các đoạn code trùng hoặc gần trùng theo cơ chế nhận diện clone. Kết quả giúp tìm vị trí cần điều tra, nhưng không tự chứng minh hai đoạn có cùng ý nghĩa nghiệp vụ. Trước khi refactor, hãy kiểm tra contract, test và các khác biệt có chủ đích.

### Khi nào nên dùng?

PMD phù hợp khi nhóm muốn phát hiện code smell, cấu trúc khó duy trì và một số lỗi tiềm ẩn từ source. Nên chạy tập rule nhanh trong local/IDE và tập đầy đủ hơn trong CI nếu thời gian cho phép.

## 5. SpotBugs – tìm bug patterns từ bytecode

SpotBugs phân tích class files sau khi Java được biên dịch. Thay vì chỉ nhìn cấu trúc source, nó xem các instruction và luồng xử lý trong bytecode để tìm những mẫu có khả năng gây lỗi.

### Những loại bug pattern thường được quan tâm

- Null-related bugs và một số đường dereference nguy hiểm.
- Sử dụng sai API hoặc bad practices.
- Một số lỗi liên quan đến concurrency và đồng bộ hóa.
- Resource handling và việc đóng tài nguyên không đúng cách.
- Một số vấn đề về equals/hashCode, serialization và các contract Java khác.
- Một số detector liên quan đến security tùy phiên bản và cấu hình.

SpotBugs có thể cần compiled classes và auxiliary classpath để phân giải class được tham chiếu. Nếu analyzer không tìm thấy dependency, report có thể chứa warning về missing classes hoặc một số detector không có đủ thông tin.

### Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| Input | Compiled `.class` files/JAR, build output và auxiliary classpath khi cần. |
| Output | Bug instances, pattern/category, priority/rank, file/line mapping nếu có và report. |
| Success criteria | Class files thuộc đúng commit/build; phạm vi module đầy đủ; missing-class warnings được xem xét. |
| Giới hạn | Finding là bug pattern cần đánh giá ngữ cảnh; source location có thể không hoàn hảo nếu thiếu debug information hoặc mapping. |

### Vì sao không chạy SpotBugs trước compile?

SpotBugs cần bytecode. Nếu chưa có class files, công cụ không có representation cần thiết để phân tích. Trong pipeline, bước này thường chạy sau compile và trước hoặc cùng giai đoạn kiểm tra chất lượng tổng hợp.

### Khi nào nên dùng?

SpotBugs phù hợp khi nhóm muốn tìm bug patterns ở mức bytecode, đặc biệt các trường hợp khó phát hiện bằng style rules. Nên kiểm tra report và phân loại finding theo mức độ, confidence và tác động trước khi biến thành blocking condition.

## 6. Error Prone – kiểm tra ngay trong quá trình biên dịch

Error Prone tích hợp với javac để chạy các kiểm tra bổ sung khi biên dịch Java. Nó dùng thông tin cú pháp và ngữ nghĩa mà compiler có được, giúp phát hiện một số cách dùng API hoặc mẫu code dễ gây lỗi ngay ở compile time.

### Vai trò của Error Prone

- Phát hiện bug patterns trong source khi compiler đang xử lý chương trình.
- Tận dụng type information và compiler model để hiểu biểu thức và method invocation.
- Đưa diagnostics vào cùng vòng phản hồi với compile.
- Một số check có thể cung cấp gợi ý hoặc automatic fixes tùy integration.
- Có thể mở rộng bằng custom BugChecker khi tổ chức có quy tắc chuyên biệt.

### Ví dụ nhóm vấn đề

- Sử dụng API không an toàn hoặc không đúng contract.
- Các biểu thức có thể gây lỗi do boxing, equality hoặc kiểu dữ liệu.
- Một số mẫu concurrency, collection và exception handling.
- Cách dùng thư viện Java có rủi ro hoặc hành vi dễ gây nhầm lẫn.

Danh sách check thay đổi theo phiên bản. Hãy dùng danh mục của bản Error Prone đang pin thay vì giả định mọi ví dụ đều có mặt ở mọi phiên bản.

### Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| Input | Java source, javac/compiler version tương thích, compiler options và dependency classpath. |
| Output | Compiler diagnostics, finding/check name, vị trí source và có thể có fix suggestion. |
| Success criteria | Compile task chạy với Error Prone được bật; required checks không có diagnostics thuộc mức blocking. |
| Giới hạn | Chỉ các check được tích hợp mới chạy; không thay thế bytecode analysis, test runtime hoặc architecture tests. |

### Tích hợp vào build

Error Prone cần được cấu hình trong compiler/build integration. Cách cấu hình cụ thể phụ thuộc Maven/Gradle plugin, javac version và Error Prone version. Không nên chỉ chạy một lệnh scanner độc lập rồi cho rằng compiler đã thực thi các check.

Khi bật Error Prone lần đầu, có thể có nhiều finding ở code cũ. Nên chạy thử, triage, chọn tập check và xác định cách xử lý baseline. Với lỗi có thể gây hậu quả nghiêm trọng, áp dụng chính sách bảo mật/chất lượng riêng; với các cảnh báo maintainability, có thể lên kế hoạch xử lý dần.

## 7. ArchUnit – kiểm tra quy tắc kiến trúc bằng test

ArchUnit là thư viện Java giúp viết test cho các quy tắc kiến trúc. Nó import các class của ứng dụng và kiểm tra quan hệ phụ thuộc, package, layer, naming hoặc các ràng buộc kiến trúc do nhóm định nghĩa.

Khác với Checkstyle/PMD tập trung vào từng file hoặc mẫu code, ArchUnit kiểm tra mối quan hệ giữa nhiều class và thành phần. Khác với SpotBugs, mục tiêu chính của ArchUnit không phải tìm mọi bug pattern trong bytecode; nó giúp biến quyết định kiến trúc thành test có thể chạy lặp lại.

### Những quy tắc kiến trúc thường gặp

- Controller/web layer được phép gọi service layer nhưng không truy cập trực tiếp persistence implementation.
- Domain layer không phụ thuộc vào framework hoặc adapter bên ngoài.
- Package/module không tạo dependency cycle.
- Class nằm đúng package theo convention.
- Các module chỉ truy cập API công khai của module khác.
- Một nhóm class không được phụ thuộc vào package bị cấm.

### Ví dụ ArchUnit test

```java
import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.orders",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ArchitectureTest {

    @ArchTest
    static final ArchRule servicesShouldNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..service..")
            .should().dependOnClassesThat()
            .resideInAPackage("..web..");
}
```

Ví dụ minh họa quy tắc service không phụ thuộc ngược vào web layer. Cấu hình JUnit engine, ArchUnit version và package pattern phải khớp cấu trúc dự án. ImportOptions giúp xác định phạm vi class được đưa vào architecture test.

### Đầu vào và đầu ra

| Thành phần | Mô tả |
|---|---|
| Input | Compiled classes, package/module scope, architecture rules viết bằng Java và test runtime. |
| Output | Test pass/fail, rule description và các class/dependency vi phạm. |
| Success criteria | Architecture tests chạy trên đúng module/classpath và không có vi phạm ngoài policy. |
| Giới hạn | Chỉ kiểm tra những quy tắc được viết; không tự phát hiện mọi vấn đề thiết kế hoặc đánh giá chất lượng nghiệp vụ. |

### Khi nào nên dùng?

ArchUnit phù hợp khi kiến trúc có các ranh giới cần bảo vệ, ví dụ layered architecture, hexagonal architecture, clean architecture hoặc modular monolith. Nó đặc biệt hữu ích khi nhiều developer cùng phát triển và cần ngăn dependency direction bị phá vỡ theo thời gian.

## 8. So sánh sâu hơn theo loại phân tích

| Tiêu chí | Checkstyle | PMD | SpotBugs | Error Prone | ArchUnit |
|---|---|---|---|---|---|
| Đối tượng chính | Convention/source structure | Source patterns và code quality | Bytecode bug patterns | Compiler-time bug patterns | Quan hệ kiến trúc giữa class/module |
| Biểu diễn chính | Java source | AST/source model | Bytecode/class files | javac AST/compiler model | Imported compiled classes |
| Cần compile trước? | Thường không | Thường không cho source rules | Có | Chạy trong compile | Có class files để import/test |
| Cần classpath? | Thường không cho checks cơ bản | Có thể cần cho type resolution | Có thể cần auxiliary classpath | Có, compiler cần dependency | Cần classpath/import scope của project |
| Phản hồi phù hợp | Rất sớm | Sớm đến CI | Sau build | Trong compile | Test/build/CI |
| Kết quả chính | Style violations | Code smell và rule findings | Bug instances | Compiler diagnostics | Architecture rule violations |
| Có thay thế test không? | Không | Không | Không | Không | Là một dạng test kiến trúc, không thay unit/integration test |

Không nên chọn chỉ một công cụ để thay thế tất cả. Một dự án có thể dùng Checkstyle và PMD cho source, Error Prone trong compile, SpotBugs sau build và ArchUnit trong test suite. Nếu nguồn lực hạn chế, hãy ưu tiên công cụ theo rủi ro và mục tiêu thực tế, tránh bật mọi rule cùng lúc.

## 9. Những công cụ này bổ sung cho nhau như thế nào?

Hãy xét một thay đổi thêm chức năng tạo đơn hàng:

- Checkstyle xác nhận source tuân thủ convention của repository.
- PMD phát hiện cấu trúc method khó bảo trì hoặc một pattern có nguy cơ gây lỗi.
- Error Prone kiểm tra cách sử dụng API và các mẫu bug tại thời điểm compile.
- SpotBugs phân tích bytecode sau build để tìm bug patterns.
- ArchUnit xác nhận thay đổi không làm service layer phụ thuộc ngược vào web/persistence layer trái quy tắc.

Các finding có thể giao nhau nhưng không đồng nhất. Ví dụ, PMD và Error Prone có thể cùng nhận diện một mẫu code; nhóm cần xác định công cụ nào là nguồn có thẩm quyền cho rule đó để tránh tạo hai issue giống nhau. SpotBugs có thể phát hiện một đường xử lý mà source rule không phân tích. ArchUnit kiểm tra cấu trúc dependency mà các công cụ style thường không quan tâm.

### Pipeline tham chiếu

```mermaid
flowchart TD
    A[Checkout source] --> B[Resolve build configuration]
    B --> C[Checkstyle]
    B --> D[PMD]
    B --> E[Compile with Error Prone]
    E --> F[Compiled class files]
    F --> G[SpotBugs]
    F --> H[ArchUnit architecture tests]
    C --> I[Collect and normalize reports]
    D --> I
    G --> I
    H --> I
    E --> I
    I --> J[Quality gate]
    J --> K[PR status and feedback]
```

Checkstyle và PMD có thể chạy trước compile nếu rule không cần compiled outputs hoặc semantic classpath. Error Prone chạy cùng compiler. SpotBugs và ArchUnit cần class files phù hợp. Quality gate tổng hợp report sau khi xác minh tất cả bước bắt buộc đã hoàn tất.

## 10. Tích hợp với Maven

Maven quản lý lifecycle, dependency graph và plugin execution. Nhóm có thể gắn các công cụ vào phase phù hợp để `mvn verify` thực hiện các kiểm tra bắt buộc.

Một cách tổ chức thường gặp:

| Công cụ | Tích hợp Maven | Phase/điểm chạy thường gặp |
|---|---|---|
| Checkstyle | Checkstyle Maven Plugin | `validate` hoặc phase kiểm tra chất lượng đã chọn. |
| PMD | PMD Maven Plugin | Phân tích source và goal kiểm tra violation trong build. |
| SpotBugs | SpotBugs Maven Plugin | Sau khi compile, khi class files đã có. |
| Error Prone | Compiler integration hoặc plugin phù hợp | Trong `compile`/`testCompile` theo cấu hình. |
| ArchUnit | Dependency test + JUnit integration | Trong test phase, sau khi classes được compile. |

Ví dụ lệnh tổng quát:

```sh
mvn verify
```

Lệnh chỉ chạy các plugin đã được khai báo và gắn vào lifecycle. Việc thêm plugin nhưng không bind goal hoặc không cấu hình execution có thể khiến công cụ không chạy khi gọi `verify`. Hãy kiểm tra effective POM và build log để xác nhận.

### Nguyên tắc cấu hình Maven

- Pin plugin và tool versions trong `pom.xml` hoặc parent POM được quản lý.
- Đặt execution ở phase phù hợp với input cần thiết.
- Đưa configuration/ruleset vào repository để review.
- Phân biệt failure do finding với lỗi plugin, dependency hoặc môi trường.
- Lưu report trong thư mục build và publish làm CI artifact.
- Kiểm tra multi-module build để mỗi module dùng đúng source/output scope.

## 11. Tích hợp với Gradle

Gradle có plugin tích hợp cho một số công cụ và plugin bên ngoài cho các công cụ khác. Các task thường được gắn vào lifecycle `check` để CI chạy thống nhất.

| Công cụ | Cách tích hợp thường gặp | Lưu ý |
|---|---|---|
| Checkstyle | Plugin `checkstyle` và task theo source set. | Cấu hình config file, source sets và tool version. |
| PMD | Plugin `pmd` và task theo source set. | Chọn ruleset, target source và report format. |
| SpotBugs | Plugin SpotBugs cho Gradle. | Cần task chạy sau compile và đúng classpath. |
| Error Prone | Compiler integration/plugin tương thích. | Phải bật trong compile task và khớp JDK. |
| ArchUnit | Dependency test và test framework. | Architecture test chạy cùng hoặc trong task test riêng. |

Ví dụ lệnh tổng quát:

```sh
./gradlew check
```

`check` chỉ bao gồm các task đã được gắn vào lifecycle. Hãy kiểm tra task graph bằng Gradle và xem log để xác nhận tất cả analyzer bắt buộc đã chạy. Plugin ID, DSL và task names có thể thay đổi theo phiên bản; không sao chép cấu hình từ một phiên bản khác mà chưa kiểm tra tương thích.

### Phân tách task nhanh và task đầy đủ

Có thể tạo nhóm task:

- `quickChecks`: Checkstyle và một tập PMD rule nhẹ.
- `compile`: compiler và Error Prone.
- `bytecodeChecks`: SpotBugs sau compile.
- `architectureTest`: ArchUnit tests.
- `check`: tổng hợp các task bắt buộc.

Tên task trên chỉ là cách đặt tên minh họa. Mục tiêu là thể hiện rõ dependency, thời gian chạy và trách nhiệm của từng bước.

## 12. Đưa kết quả vào quality gate

Không phải mọi finding đều nên chặn merge. Mỗi công cụ có loại finding và mức độ khác nhau. Cần xây dựng policy thống nhất để xác định điều kiện blocking.

Ví dụ chính sách tham khảo:

| Nguồn | Điều kiện có thể đưa vào gate | Điều kiện nên xem xét riêng |
|---|---|---|
| Checkstyle | Vi phạm convention bắt buộc trên mã mới. | Style legacy hoặc rule chưa thống nhất. |
| PMD | Finding đã xác minh có rủi ro cao hoặc rule maintainability bắt buộc. | Advisory code smell và false positive. |
| SpotBugs | Bug pattern có confidence/impact cao và thuộc mã mới hoặc module quan trọng. | Finding cần triage hoặc phụ thuộc môi trường chưa rõ. |
| Error Prone | Compile-time error/check bắt buộc theo profile. | Check mới cần rollout hoặc warning chưa được thống nhất. |
| ArchUnit | Vi phạm dependency/layer rule đã được phê duyệt. | Kiến trúc ngoại lệ có ADR và thời hạn review. |

Quality gate cần phân biệt pass, fail, error và unknown. Nếu SpotBugs không nhận được class files, đó là lỗi phân tích hoặc dữ liệu thiếu, không phải bằng chứng rằng không có bug. Nếu ArchUnit test bị skip, không được coi như architecture rules đã pass.

### Ưu tiên mã mới

Với codebase cũ có nhiều finding, nhóm có thể đặt gate cho vi phạm mới hoặc phạm vi PR trước. Nợ cũ được theo dõi bằng dashboard/backlog và kế hoạch remediation. Những rủi ro bảo mật, an toàn hoặc dữ liệu nghiêm trọng cần theo chính sách riêng, không nên bị bỏ qua chỉ vì chúng nằm trong legacy code.

## 13. Quản lý rule, profile và suppression

Mỗi công cụ có cách cấu hình riêng:

| Công cụ | Nơi quản lý cấu hình thường gặp | Điều cần version hóa |
|---|---|---|
| Checkstyle | `checkstyle.xml` hoặc file config tương đương. | Check modules, properties, severity và suppression filters. |
| PMD | Ruleset XML và rule properties. | Rule refs, thresholds, custom rules và exclusions. |
| SpotBugs | Plugin/build config, include/exclude filters và effort/report settings. | Detector configuration, filters và tool version. |
| Error Prone | Compiler/build arguments và plugin configuration. | Check enable/disable, severity overrides và custom check dependencies. |
| ArchUnit | Java architecture test classes. | Quy tắc package/layer/dependency và ngoại lệ kiến trúc. |

### Suppression cần có lý do

Một finding có thể cần suppression khi rule không áp dụng với một trường hợp có chủ đích hoặc false positive đã được xác minh. Hãy:

- Giới hạn suppression ở dòng, method hoặc class cần thiết.
- Ghi lý do rõ ràng và liên kết issue/ADR nếu phù hợp.
- Xác định owner và ngày xem xét lại cho ngoại lệ có thời hạn.
- Không tắt rule toàn cục để xử lý một finding đơn lẻ.
- Theo dõi số lượng và tuổi của suppression.

Với ArchUnit, ngoại lệ có thể được thể hiện bằng rule riêng, package pattern hoặc test có mô tả rõ. Không nên bỏ hẳn một architecture rule vì một module chưa thể chuyển đổi ngay; hãy ghi ngoại lệ và lộ trình.

## 14. Tránh trùng lặp giữa các công cụ

Hai analyzer có thể báo cùng một vấn đề. Điều này không nhất thiết sai, nhưng nếu không quản lý, developer có thể nhận nhiều comment giống nhau.

Để giảm trùng lặp:

1. Lập danh sách rule và mục tiêu của từng công cụ.
2. Xác định rule nào là nguồn có thẩm quyền cho một loại vấn đề.
3. Chạy thử trên repository đại diện và so sánh finding overlap.
4. Giữ rule bổ sung nếu nó phát hiện trường hợp khác hoặc có độ chính xác tốt hơn.
5. Tắt hoặc hạ mức rule trùng lặp không mang thêm giá trị.
6. Chuẩn hóa report để nhóm finding liên quan nhưng giữ source/rule identity.

Ví dụ, Checkstyle và PMD có thể cùng có rule về naming hoặc style; hãy chọn nơi quản lý convention chính. PMD và Error Prone có thể cùng nhận diện một số pattern nguy hiểm; so sánh độ chính xác, vị trí chạy và fix suggestion trước khi bật blocking ở cả hai.

## 15. Xử lý false positive và finding cần ngữ cảnh

Không có analyzer nào hoàn hảo. Finding cần được triage theo rule, code context, severity, confidence và tác động.

Quy trình gợi ý:

- Mở rule description và xem điều kiện kích hoạt.
- Kiểm tra source/caller và build output nếu analyzer dùng bytecode.
- Xác minh finding có thể xảy ra trong cấu hình/runtime thực tế.
- Kiểm tra test, classpath, generated code và exclusions.
- Nếu là false positive, ghi nhận và suppression hẹp hoặc điều chỉnh rule/profile.
- Nếu là true positive, tạo remediation với owner và acceptance criteria.
- Nếu chưa rõ, giữ trạng thái cần điều tra thay vì tự động đóng.

Không nên đo hiệu quả analyzer bằng cách tối đa hóa số finding hoặc bằng cách xóa hết warning. Mục tiêu là tìm vấn đề có ý nghĩa và cung cấp bằng chứng hữu ích.

## 16. Chọn tập công cụ theo quy mô và nhu cầu

### Dự án nhỏ hoặc mới

Có thể bắt đầu với:

- Checkstyle để thống nhất style.
- PMD với một tập rule chọn lọc.
- Error Prone nếu build/compiler stack hỗ trợ ổn định.
- ArchUnit khi đã có ranh giới kiến trúc cần bảo vệ.
- SpotBugs khi đã có build output và muốn bổ sung bug-pattern analysis.

Không cần bật tất cả ngay từ ngày đầu. Hãy chọn một số rule có độ chính xác cao, tích hợp vào CI và quan sát phản hồi developer.

### Codebase lớn hoặc nhiều module

Nên xem xét:

- Shared parent/build convention để quản lý version và policy.
- Profile theo ngôn ngữ/module nếu nhu cầu khác nhau.
- Phân tích mã mới trong PR và full scan theo lịch.
- Chạy song song các bước độc lập nhưng giữ đúng dependency.
- Report tập trung có module owner và source links.
- Theo dõi thời gian pipeline, false positive và suppression.

### Hệ thống có ranh giới kiến trúc rõ

ArchUnit có giá trị cao khi nhóm muốn ngăn dependency direction bị phá vỡ. Nên viết test từ quy tắc kiến trúc đã được thống nhất, không tạo một tập rule tùy tiện chỉ để tăng số lượng test.

## 17. Ví dụ xuyên suốt: dịch vụ đơn hàng Java

Một dịch vụ có các package `web`, `service`, `domain` và `persistence`. Nhóm muốn đảm bảo code dễ đọc, giảm bug patterns và giữ dependency direction.

Chính sách có thể gồm:

1. **Checkstyle:** chuẩn hóa naming, import, braces và format cho toàn bộ source mới.
2. **PMD:** bật các rule best-practice và error-prone đã thử nghiệm; theo dõi design findings ở service có complexity cao.
3. **Error Prone:** chạy trong compile để phát hiện các mẫu code nguy hiểm được hỗ trợ bởi compiler integration.
4. **SpotBugs:** chạy sau compile để phân tích bytecode của main classes và dependency cần thiết.
5. **ArchUnit:** kiểm tra `domain` không phụ thuộc `web` hoặc `persistence`; `service` không bị phụ thuộc ngược từ adapter.

Khi developer thêm một dependency từ `domain` sang `web`, ArchUnit test fail với tên rule và class vi phạm. Khi developer dùng một API nguy hiểm mà Error Prone có check tương ứng, compile báo diagnostic tại source. SpotBugs có thể phát hiện một bug pattern ở bytecode; PMD báo method quá phức tạp; Checkstyle báo import hoặc naming không đúng convention.

PR summary phân biệt blocking với advisory. Required checks gồm compile/Error Prone, test/ArchUnit và các rule bắt buộc. PMD/SpotBugs findings được đánh giá theo policy và mã mới. Team report theo dõi nợ cũ, hotspot và xu hướng. Cách phân chia này giúp mỗi công cụ có trách nhiệm rõ thay vì biến toàn bộ warning thành một cổng chặn không chọn lọc.

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng Checkstyle để kết luận code không có bug. | Chỉ kiểm tra convention nhưng bỏ qua logic và runtime patterns. | Kết hợp source analysis, compiler checks, bytecode analysis và tests theo nhu cầu. |
| Bật toàn bộ PMD rules mà không thử nghiệm. | Nhiều finding nhiễu, khó xử lý và developer bỏ qua. | Chọn ruleset có chủ đích, đo false positive và rollout từng bước. |
| Chạy SpotBugs trước khi compile. | Không có class files để phân tích. | Đặt task sau compile và truyền đúng output/classpath. |
| Coi Error Prone là một scanner chạy độc lập sau build. | Các compiler checks có thể không được thực thi. | Tích hợp vào javac/build task và xác minh compiler arguments. |
| Dùng ArchUnit để kiểm tra style từng dòng. | Sai công cụ và khó biểu đạt quy tắc kiến trúc. | Dùng ArchUnit cho dependency/layer/package constraints. |
| Không kiểm tra classpath hoặc Java version. | Missing classes, parser errors hoặc kết quả không đầy đủ. | Dùng build model và toolchain nhất quán. |
| Để nhiều công cụ báo cùng một rule mà không phân định. | Comment trùng và khó biết nơi sửa cấu hình. | Chọn nguồn có thẩm quyền và chuẩn hóa finding identity. |
| Chặn merge vì mọi warning. | Pipeline chậm, ngoại lệ tăng và policy mất uy tín. | Phân biệt blocking, advisory, confidence và legacy baseline. |
| Suppress rộng hoặc không có lý do. | Rủi ro bị che và khó audit. | Suppress hẹp, có rationale, owner và review date. |
| Không pin tool/plugin version. | Kết quả khác nhau giữa local và CI. | Quản lý version trong build/config và kiểm tra khi nâng cấp. |

## 19. Checklist lựa chọn và tích hợp năm công cụ

### Chọn đúng công cụ

- [ ] Mục tiêu kiểm tra được xác định rõ: style, source smells, bug patterns, compile-time checks hay architecture rules.
- [ ] Đã hiểu representation đầu vào và yêu cầu classpath/bytecode.
- [ ] Rule có độ chính xác và giá trị hành động phù hợp với codebase.
- [ ] Đã kiểm tra overlap giữa các công cụ.
- [ ] Có owner cho từng profile/ruleset và nhóm finding.

### Tích hợp build và CI

- [ ] Checkstyle/PMD chạy trên source scope dự kiến.
- [ ] Error Prone thực sự được bật trong compiler task.
- [ ] SpotBugs chạy sau compile trên class files mới nhất.
- [ ] ArchUnit tests import đúng package/module scope.
- [ ] Maven/Gradle task được gắn vào lifecycle required.
- [ ] Tool, plugin, JDK và rule/profile versions được pin.
- [ ] Report và log được lưu với commit SHA/build identity.

### Quản lý kết quả

- [ ] Blocking và advisory được phân biệt.
- [ ] Finding được xác minh theo impact, confidence và source context.
- [ ] Suppression có lý do và phạm vi nhỏ.
- [ ] False positive được ghi nhận và xử lý có kiểm soát.
- [ ] Quality gate không pass khi công cụ bắt buộc bị lỗi hoặc thiếu dữ liệu.
- [ ] Theo dõi pipeline duration, false positive, suppression và finding mới.

Checkstyle, PMD, SpotBugs, Error Prone và ArchUnit bổ sung cho nhau: một công cụ giữ convention, một công cụ phân tích source patterns, một công cụ tìm bug patterns trên bytecode, một công cụ kiểm tra trong compile và một công cụ bảo vệ quy tắc kiến trúc. Khi nhóm chọn công cụ theo đúng mục tiêu, quản lý cấu hình có version và đưa kết quả vào CI với policy rõ ràng, continuous inspection có thể phát hiện vấn đề ở nhiều lớp mà vẫn giữ feedback dễ hiểu và pipeline có thể vận hành.
