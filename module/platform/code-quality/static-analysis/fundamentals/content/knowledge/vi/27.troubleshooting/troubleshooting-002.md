# Kết quả không đầy đủ do lỗi parse, thiếu dependency hoặc phiên bản không hỗ trợ

Một báo cáo phân tích tĩnh Java có thể trông rất gọn vì không có cảnh báo nào, nhưng nguyên nhân đôi khi là analyzer **không đọc được một phần chương trình**. Parser có thể không hiểu cú pháp Java đang dùng; classpath có thể thiếu thư viện; compiler hoặc bytecode có thể vượt quá phiên bản mà công cụ hỗ trợ; generated source có thể chưa được tạo khi analyzer chạy. Trong những trường hợp đó, số finding thấp hoặc bằng 0 **không chứng minh mã nguồn an toàn**.

Bài học thuộc chương **Khắc phục sự cố** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung tập trung vào cách nhận biết kết quả không đầy đủ do lỗi parse, thiếu dependency và phiên bản không tương thích; phân biệt lỗi source với lỗi môi trường phân tích; thu thập bằng chứng; sửa đúng tầng trong Gradle/Maven/IDE/CI; và quyết định khi nào phải đánh dấu một lần chạy là partial hoặc failed.

**Nguyên tắc cốt lõi:** Một finding chỉ có ý nghĩa khi biết analyzer đã xử lý đúng đầu vào và phạm vi cần kiểm tra. **Không phân tích được** khác hoàn toàn với **đã phân tích và không tìm thấy vấn đề**.

## 1. Nhận diện triệu chứng của kết quả không đầy đủ

Các dấu hiệu thường gặp:

- Report có ít finding bất thường sau khi đổi JDK hoặc dependency.
- Một module có source thay đổi nhưng số class/method được phân tích bằng 0.
- Log có `cannot find symbol`, `package ... does not exist` hoặc `ClassNotFoundException`.
- Parser báo lỗi tại `record`, `sealed`, pattern matching, text block hoặc cú pháp mới khác.
- Analyzer báo không hỗ trợ class-file major version.
- Một số file xuất hiện trong build nhưng không có trong analysis manifest.
- Generated source chưa tồn tại khi analyzer bắt đầu.
- Một task bị skip, timeout hoặc fail nhưng pipeline vẫn tạo report rỗng.
- IDE báo lỗi type resolution trong khi CLI chạy được, hoặc ngược lại.
- Report nói scan completed nhưng logs cho thấy nhiều file bị bỏ qua hoặc unresolved types.

Một số dấu hiệu không tự chứng minh lỗi analyzer. Ví dụ, `cannot find symbol` có thể là lỗi thật trong source. Cần xác định **lỗi xuất phát từ chương trình, build configuration, môi trường hay chính analyzer**.

## 2. Phân biệt các trạng thái quan trọng

| Trạng thái | Ý nghĩa | Có thể kết luận “không có finding” không? |
| --- | --- | --- |
| **Complete** | Analyzer đã xử lý toàn bộ phạm vi cam kết, không có lỗi làm mất coverage đáng kể | Có, trong giới hạn rule/model |
| **Partial** | Một phần source/class/method không được phân tích hoặc bị phân tích với thông tin thiếu | Không |
| **Failed** | Quá trình phân tích không tạo được kết quả hợp lệ hoặc dừng trước khi hoàn tất | Không |
| **Skipped / Not run** | Task/rule/module không được thực thi | Không |
| **Unknown** | Không có đủ log/metadata để xác nhận mức độ hoàn tất | Không |

Một số sản phẩm chỉ xuất exit code và report, không có trạng thái `Partial` rõ ràng. Khi đó, đội ngũ cần suy ra từ task logs, file counts, skipped paths, unresolved symbols, timeout và manifest.

**Không tự gán Complete chỉ vì tiến trình kết thúc với exit code 0.** Tool có thể được cấu hình bỏ qua một số lỗi hoặc tiếp tục với kết quả partial.

## 3. Phân loại lỗi trước khi sửa

| Nhóm | Dấu hiệu điển hình | Tầng cần kiểm tra |
| --- | --- | --- |
| Source syntax error | Parser/compiler báo lỗi cú pháp | Java source và compiler |
| Unsupported language syntax | Parser không hiểu cú pháp hợp lệ với source level dự án | Analyzer parser/version và source level |
| Missing dependency | Không resolve được type/package/class | Build dependency và classpath/module path |
| Generated source missing | Type được sinh chưa tồn tại lúc scan | Task ordering/annotation processing |
| Unsupported JDK/compiler | Plugin không load, compiler API/linkage lỗi | JDK runtime, compiler JDK, plugin |
| Unsupported bytecode | Class-file version/attribute không đọc được | Bytecode analyzer và input artifact |
| Wrong scope | Module/source set/path không nằm trong scan | Include/exclude và task configuration |
| Analyzer failure | Internal exception, crash, timeout | Tool version, resource budget, logs |
| Report failure | Scan xong nhưng export/merge lỗi | Reporter, permissions, schema, CI upload |

Không nên bắt đầu bằng cách tắt rule hoặc suppress finding. Trước tiên cần xác định **analyzer đã không đọc được gì, vì sao và phạm vi ảnh hưởng là bao nhiêu**.

## 4. Lỗi parse: cú pháp sai hay parser không hỗ trợ?

Một lỗi parse có thể có hai nguyên nhân rất khác:

1. **Source thực sự không hợp lệ** theo compiler/source level của dự án.
2. **Source hợp lệ với Java compiler đang dùng nhưng analyzer parser chưa hỗ trợ** cú pháp đó.

Ví dụ source:

~~~java
record UserId(long value) {}
~~~

`record` là cú pháp Java được hỗ trợ từ Java 16 trở đi. Nếu dự án compile bằng JDK/source level phù hợp nhưng analyzer dùng parser cũ, parser có thể báo lỗi ở từ khóa này.

Tương tự, cú pháp `sealed` classes, pattern matching, text blocks, switch expressions hoặc các tính năng ngôn ngữ mới có thể gây lỗi nếu analyzer chưa hỗ trợ source level tương ứng.

### Cách phân biệt

- Chạy compile bằng đúng toolchain của dự án.
- Kiểm tra `source`, `target` hoặc `--release`.
- Kiểm tra parser/analyzer version và ma trận Java được hỗ trợ.
- Dùng một fixture nhỏ chỉ chứa cú pháp đang bị báo lỗi.
- So lỗi của compiler với lỗi của analyzer.
- Kiểm tra analyzer có bật preview features tương ứng không, nếu source thực sự dùng preview feature.

Nếu javac cũng từ chối source, hãy sửa source/build configuration trước. Nếu javac chấp nhận nhưng analyzer từ chối, cần xem compatibility của analyzer.

## 5. Không nhầm source level với JDK chạy analyzer

Một dự án có thể chạy Gradle daemon bằng JDK 21, compile source với toolchain JDK 17, và dùng analyzer plugin chạy trên JDK 21. Có ít nhất ba điều kiện khác nhau:

- **Analyzer runtime JDK:** JVM khởi chạy tool.
- **Compiler JDK:** javac/ECJ xử lý source.
- **Source language level:** tập cú pháp được phép trong source.

Một analyzer có thể chạy trên JDK 21 nhưng parser chỉ hỗ trợ source level 17. Ngược lại, parser có thể hiểu source level 21 nhưng plugin không chạy được trên runtime JDK của build.

Hãy ghi riêng các phiên bản này thay vì ghi chung “Java 21”.

## 6. Lỗi parse do encoding hoặc file đầu vào

Không phải mọi parse error đều liên quan cú pháp mới. Các nguyên nhân khác:

- Build và analyzer dùng encoding khác nhau.
- File chứa ký tự không hợp lệ với encoding cấu hình.
- Source bị cắt hoặc ghi dở trong lúc generator chạy.
- Một file được đọc từ thư mục tạm cũ.
- Line endings hoặc Unicode escape bị xử lý khác.
- Parser nhận file template hoặc file không phải Java như Java source.
- Source root cấu hình sai, khiến analyzer đọc nhầm artifact.

Ví dụ một ký tự tiếng Việt trong comment hoặc string literal có thể bị lỗi nếu compiler và analyzer dùng encoding khác nhau. Với Maven, encoding thường được khai báo qua project/build properties; với Gradle, encoding cần được cấu hình nhất quán ở compile task và analyzer nếu tool có tùy chọn riêng.

### Cách kiểm tra

1. Xác định chính xác file và byte range bị báo lỗi.
2. Xem encoding thực tế và encoding được khai báo.
3. So sánh file trên đĩa với file analyzer thực sự đọc nếu tool có manifest.
4. Kiểm tra file có được generator ghi xong trước khi scan không.
5. Thử một fixture nhỏ có cùng ký tự/cú pháp.
6. Không thay encoding toàn repo nếu chỉ một file có dữ liệu lỗi; xác định nguồn tạo file trước.

## 7. Parser recovery có thể tạo kết quả thiếu mà không dừng hẳn

Một số parser cố gắng **error recovery**: gặp cú pháp không hiểu thì tạo node lỗi hoặc bỏ qua một đoạn để tiếp tục đọc file. Điều này hữu ích cho IDE vì người lập trình vẫn nhận được một số diagnostics khi code đang gõ dở.

Nhưng recovery có thể làm mất type resolution ở vùng lân cận, CFG của method, call graph edges, data-flow facts qua expression bị lỗi, findings cần hiểu đầy đủ AST và vị trí source chính xác.

Ví dụ:

~~~java
final class AccountService {
    int balance(Account account) {
        return account.getBalance()
            .transformNewSyntaxHere();
    }
}
~~~

Đây chỉ là đoạn minh họa về một expression parser không hiểu. Nếu parser bỏ qua phần expression, các rule downstream có thể không xây được data flow đúng.

**Không coi “parser tiếp tục chạy” là bằng chứng file đã được phân tích đầy đủ.** Cần xem analyzer ghi nhận recovered nodes, parse diagnostics hoặc skipped methods thế nào.

## 8. Lỗi cannot find symbol có thể là source lỗi hoặc thiếu classpath

Ví dụ:

~~~java
import com.example.payment.Money;

final class InvoiceService {
    Money total(Money subtotal) {
        return subtotal;
    }
}
~~~

Nếu compiler báo:

~~~text
package com.example.payment does not exist
cannot find symbol: class Money
~~~

có thể:
- Dependency chứa `Money` chưa được khai báo.
- Dependency chỉ có trong runtime classpath nhưng thiếu compile classpath.
- Module dependency chưa được khai báo.
- Build profile chứa dependency chưa bật.
- Analyzer chạy với classpath khác compiler.
- Dependency resolution thất bại hoặc artifact chưa được tải.
- Source module chứa `Money` không nằm trong reactor/build graph.

Cũng có thể class thực sự đã bị xóa hoặc package/import sai. Cần kiểm tra build độc lập trước khi kết luận thiếu dependency.

## 9. Compile classpath, runtime classpath và analyzer classpath

Ba tập này có thể khác nhau:

| Classpath | Mục đích |
| --- | --- |
| Compile classpath | Các type cần để biên dịch source |
| Runtime/test runtime classpath | Các class cần khi chạy ứng dụng hoặc tests |
| Analyzer classpath | Dependencies và models analyzer cần để resolve symbols/data flow |

Một tool có thể dùng compile classpath do build cung cấp, hoặc yêu cầu cấu hình riêng. Một số tool phân tích bytecode cần thêm thư viện và dependency artifacts để resolve calls.

Ví dụ dependency được khai báo ở `runtimeOnly` nhưng source trực tiếp import class từ dependency đó: compiler có thể không resolve được vì class không thuộc compile classpath. Ngược lại, analyzer có thể cần model cho một thư viện chỉ xuất hiện ở runtime.

**Đừng đưa mọi dependency vào mọi classpath một cách tùy tiện.** Làm như vậy có thể che lỗi cấu hình thật, gây version conflicts hoặc làm analyzer resolve nhầm overload/type.

## 10. Dependency bắc cầu và version conflict

Một module có thể phụ thuộc A, A phụ thuộc B. Nếu B không được resolve hoặc version conflict chọn phiên bản không tương thích, analyzer có thể thiếu type hoặc đọc nhầm API.

Các nguyên nhân thường gặp:
- Dependency khai báo sai scope/configuration.
- Version bị override trong dependency management.
- Exclusion loại nhầm artifact bắc cầu.
- Hai phiên bản của cùng library cùng xuất hiện.
- Repository credentials hoặc mirror bị lỗi.
- Dependency chỉ có trong profile khác.
- Gradle variant/attribute resolution chọn variant không phù hợp.
- Maven reactor không build module chứa dependency.
- Offline mode không có artifact cần thiết trong cache.

Dấu hiệu có thể gồm `NoClassDefFoundError`, `ClassNotFoundException`, `NoSuchMethodError`, `cannot access ...`, type resolve được trong IDE nhưng không resolve trong CI, hoặc analyzer và compiler chọn hai version khác nhau.

Cần kiểm tra **resolved dependency graph**, không chỉ file khai báo dependency.

## 11. Annotation processors và generated source chưa sẵn sàng

Một số type không được viết trực tiếp mà sinh trong build: mapper implementation, metamodel, builder/adapter, API client từ OpenAPI/schema, framework registry và serialization helper.

Nếu analyzer chạy trước annotation processing, nó có thể báo thiếu type hoặc bỏ qua generated methods.

~~~mermaid
flowchart TD
    A["Java source + annotations"] --> P["Annotation processing / generator"]
    P --> G["Generated source"]
    A --> C["Compile"]
    G --> C
    C --> B["Bytecode"]
    G --> S["Source analysis"]
    B --> K["Bytecode analysis"]
~~~

Cần xác định analyzer chạy trên source trước generator, source sau generator, bytecode sau compile hay cả source và bytecode.

Kiểm tra:
- Generated source task có là dependency của analyzer task không?
- Compiler có chạy annotation processors thực sự không?
- Analyzer có include generated source directories?
- Generated source có nằm trong source set/module đúng không?
- Bytecode output có được tạo mới sau generator không?

Không nên chữa bằng cách exclude mọi file báo thiếu generated type. Cần sửa task ordering hoặc khai báo đúng generated source/classpath.

## 12. JDK/compiler không được hỗ trợ

Một plugin tích hợp sâu với javac có thể phụ thuộc compiler APIs hoặc internal classes. Khi đổi JDK, lỗi có thể xảy ra trước khi rule chạy: plugin không load, `NoSuchMethodError` hoặc `NoClassDefFoundError`, lỗi module access, `IllegalAccessError`, classloader conflict, compiler plugin discovery thất bại hoặc một số checkers bị disable.

Cần tách:
1. JDK dùng chạy build.
2. JDK toolchain dùng compile.
3. Compiler implementation/version.
4. Source/target/release.
5. Analyzer/plugin version.
6. JDK version được tool hỗ trợ chính thức.

Nếu plugin chỉ hỗ trợ một dải JDK nhất định, không nên giả định chạy được với JDK mới hơn vì nó vẫn khởi động được ở một project đơn giản.

## 13. Bytecode version không được hỗ trợ

Bytecode analyzer đọc `.class` hoặc JAR. Nếu class được compile bằng JDK mới hơn mức analyzer hỗ trợ, có thể gặp lỗi như:

~~~text
Unsupported class file major version ...
Unsupported class-file version ...
Failed to parse class ...
~~~

Đây là lỗi đọc bytecode, khác với lỗi cú pháp source.

### Xác minh class-file version

Có thể dùng `javap` từ JDK tương ứng:

~~~powershell
javap -verbose -classpath build/classes/java/main com.example.AccountService
~~~

Trong output, kiểm tra phần version của class file. Lệnh và classpath phải trỏ tới đúng artifact đang được analyzer scan.

Một analyzer có thể đọc class-file version mới nhưng chưa hiểu đầy đủ các attributes/instructions mới. Vì vậy, cần kiểm tra compatibility matrix của tool, không chỉ thử xem file có mở được hay không.

## 14. Multi-release JAR và module path

Một dependency có thể là **multi-release JAR**, chứa nhiều implementation class cho các Java runtime khác nhau. Analyzer có thể đọc base entry, đọc versioned entry tương ứng, đọc nhiều entry nếu cấu hình không rõ hoặc chọn sai variant do runtime/release không khớp.

Điều này có thể làm type resolution hoặc findings khác nhau.

Java Module System cũng tạo khác biệt giữa classpath và module path:
- Module không được `requires`.
- Package không được `exports`.
- Readability/accessibility khác.
- Analyzer chạy ngoài module context.
- Module descriptor bị bỏ qua hoặc xử lý sai.

Khi gặp `module not found`, `package is not visible` hoặc access errors, cần xem **module path, module graph và compiler flags** thay vì chỉ thêm JAR vào classpath.

## 15. Preview features và source release phải nhất quán

Một số Java language features được phát hành dưới dạng preview trong một phiên bản JDK. Build có thể cần cờ preview tương ứng và compiler/runtime cùng phiên bản phù hợp.

Nếu source dùng preview feature:
- Ghi JDK version chính xác.
- Kiểm tra cờ compile preview.
- Kiểm tra runtime/test flags nếu chạy code đó.
- Xác minh parser/analyzer hỗ trợ feature preview của đúng release.
- Không giả định parser hỗ trợ feature preview chỉ vì hỗ trợ Java release kế tiếp.

Khi một tool báo parse error tại cú pháp preview, hãy kiểm tra build flags trước, rồi mới kết luận tool thiếu support.

## 16. Lỗi chỉ xuất hiện trong IDE hoặc chỉ xuất hiện trong CI

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| IDE resolve được, CI báo thiếu type | IDE dùng classpath/index khác; CI thiếu dependency/profile |
| CI pass, IDE báo parse error | IDE language level/parser khác |
| CLI scan đầy đủ, IDE thiếu finding | IDE chỉ scan file mở hoặc đang dùng index cũ |
| IDE có finding, CLI không có | Rule profile, JDK, scope hoặc suppression khác |
| Máy developer pass, CI fail | JDK/build tool/dependency cache khác |
| CI report rỗng sau build nhanh | Analyzer task bị skip hoặc cache output cũ |

Không so sánh bằng cách nhìn mỗi dòng cảnh báo. Thu thập **effective configuration** ở cả hai môi trường: JDK, source level, classpath, rule profile, source roots, generated paths và analyzer version.

## 17. Gradle: thu thập bằng chứng về task và dependencies

Các lệnh dưới đây là điểm bắt đầu phổ biến; tên task/configuration cần thay theo project.

~~~powershell
# Xem Gradle/JVM đang được sử dụng.
.\gradlew.bat --version

# Xem task có liên quan.
.\gradlew.bat tasks --all

# Xem dependency compile của module.
.\gradlew.bat :app:dependencies --configuration compileClasspath

# Xem dependency test compile.
.\gradlew.bat :app:dependencies --configuration testCompileClasspath

# Chạy task phân tích/build với log chi tiết.
.\gradlew.bat :app:clean :app:check --info --stacktrace
~~~

Nếu dùng toolchain, kiểm tra cấu hình `java.toolchain` và các `JavaCompile` tasks. Với analyzer có task riêng, xác nhận task đó thật sự chạy và nhận đúng source/classpath.

Có thể dùng `dependencyInsight` để xem vì sao một version được chọn:

~~~powershell
.\gradlew.bat :app:dependencyInsight --dependency jackson-databind --configuration compileClasspath
~~~

Tên dependency/module ở ví dụ chỉ minh họa. Thay bằng artifact thực tế đang thiếu hoặc bị conflict.

**Không coi `tasks --all` hoặc `--dry-run` là bằng chứng analyzer đã phân tích source.** Chúng chỉ giúp hiểu task graph; cần chạy task thật và kiểm tra logs/report.

## 18. Maven: kiểm tra effective configuration và dependency tree

~~~powershell
# Phiên bản Maven và JDK mà Maven đang dùng.
mvn -version

# Dependency graph của project.
mvn -pl app dependency:tree

# Effective POM sau khi merge parent/profile.
mvn -pl app help:effective-pom

# Build module và các module phụ thuộc trong reactor.
mvn -pl app -am clean verify -DskipTests
~~~

Lệnh cuối chỉ là build minh họa; nếu analyzer goal được bind vào lifecycle, nó có thể chạy theo cấu hình. Không được giả định `verify` luôn gọi mọi analyzer.

Kiểm tra compiler plugin và `release/source/target`; profile active; annotation processor path; dependency scopes; parent POM/pluginManagement; module reactor; plugin executions; properties dùng để skip analyzer; JDK thực sự chạy Maven.

Nếu lỗi chỉ xảy ra trong một module, dùng `-pl` để cô lập nhưng cần giữ các module phụ thuộc bằng `-am` khi phù hợp.

## 19. Dependency resolution thất bại do repository hoặc môi trường

Một dependency có thể được khai báo đúng nhưng không tải được:
- Repository không truy cập được.
- Credentials hết hạn.
- Proxy/TLS bị cấu hình sai.
- Artifact bị xóa hoặc repository mirror không đồng bộ.
- Offline mode bật.
- Cache cục bộ chứa metadata cũ.
- Version hoặc classifier không tồn tại.

Trong trường hợp này, không nên thêm một JAR bất kỳ vào classpath để “cho qua”. Cần xác minh artifact coordinates và version, repository được chọn, resolution error nguyên gốc, credentials/proxy theo chính sách dự án, checksum và nguồn artifact, và có cần cập nhật lockfile/dependency management không.

Không tắt kiểm tra checksum hoặc chuyển sang repository không đáng tin chỉ để làm analyzer chạy được.

## 20. Khi analyzer thiếu dependency nhưng compiler vẫn thành công

Điều này thường xảy ra khi analyzer có classpath riêng hoặc cần external models ngoài compiler.

Ví dụ:
- Build compile source thành công.
- Analyzer báo không resolve được một thư viện framework.
- Rule liên phương thức không thể theo call vào framework.
- Một số findings bị gắn `unknown` hoặc method summary không có.

Cần kiểm tra plugin có nhận compile classpath, test compile classpath, runtime dependencies nếu rule cần, module path, generated classes, external annotation/model libraries và source roots/source jars khi tool cần source mapping.

Một số analyzer chủ động dùng **stub/model** thay vì đọc toàn bộ dependency bytecode. Khi đó cần xác minh model có đủ API/semantics mà rule cần. Không phải cứ thêm mọi JAR là giải quyết đúng.

## 21. Unknown type và phân tích trừu tượng bị suy giảm

Khi thiếu type hoặc method body, analyzer có thể thay bằng giá trị trừu tượng như `unknown`, top value hoặc summary mặc định. Tùy thuật toán, điều này có thể tạo thêm cảnh báo bảo thủ, bỏ qua một số đường phân tích, không kết luận được nullness/taint, mất call graph edges, gắn finding confidence thấp hoặc đánh dấu method là unanalyzed.

Không nên tự suy diễn rằng `unknown` luôn an toàn hoặc luôn nguy hiểm. Cần xem semantics của tool và log/report cụ thể.

Ví dụ, nếu analyzer không hiểu một wrapper:

~~~java
final class InputWrapper {
    static String value(javax.servlet.http.HttpServletRequest request) {
        return request.getParameter("name");
    }
}
~~~

Nếu source model không khai báo method này là untrusted source, taint engine có thể không bắt đầu trace. Đây là **model coverage gap**, khác với lỗi parser hay thiếu JAR.

## 22. Phân biệt lỗi analyzer với lỗi source

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Build compiler có từ chối source không? | Điều tra source/compiler configuration |
| Compiler pass nhưng analyzer parser fail? | Điều tra parser/source-level support |
| Type có trong build classpath không? | Nếu không, sửa dependency; nếu có, so analyzer classpath |
| Generated source đã tồn tại trước scan? | Nếu chưa, sửa task ordering |
| Analyzer hỗ trợ JDK/class-file version? | Nếu không, nâng tool hoặc dùng toolchain được hỗ trợ |
| Task có thực sự chạy? | Nếu không, sửa build/CI activation |
| Có file/method bị skip hoặc unresolved? | Xác định coverage gap và ảnh hưởng |
| Report có raw findings nhưng UI rỗng? | Điều tra filter/baseline/reporting |

Một parse error thật có thể là bug trong source. Nhưng nếu chỉ analyzer không hiểu một feature hợp lệ, không nên sửa source bằng cách hạ language level chỉ để né parser trừ khi đó là quyết định tương thích có chủ đích.

## 23. Quy trình triage theo thứ tự

Khi báo cáo không đầy đủ:

1. **Giữ bằng chứng:** raw report, log, exit code, tool/JDK versions, commit.
2. **Xác định scope:** module, source set, generated paths, bytecode artifacts.
3. **Kiểm tra task:** analyzer có thực sự chạy không?
4. **Kiểm tra compiler:** build có compile thành công bằng đúng toolchain không?
5. **Phân loại parse:** cú pháp sai, encoding sai hay parser không hỗ trợ?
6. **Kiểm tra dependencies:** compile classpath, analyzer classpath, module path và resolved versions.
7. **Kiểm tra generated source:** generator/annotation processor đã chạy trước analyzer chưa?
8. **Kiểm tra version:** analyzer runtime, compiler JDK, source level, class-file version.
9. **Đo completeness:** files/classes/methods analyzed, skipped, unresolved, timeout.
10. **Sửa một nguyên nhân mỗi lần:** tránh thay nhiều biến khiến khó xác định root cause.
11. **Chạy lại fixture và module bị ảnh hưởng.**
12. **Chạy lại phạm vi cần thiết và xác minh report complete.**

Không nên bắt đầu bằng việc tăng heap, xóa cache hoặc tắt rule nếu chưa có bằng chứng nguyên nhân nằm ở đó.

## 24. Tạo minimal reproduction

Một project nhỏ giúp tách lỗi parser, classpath và plugin khỏi độ phức tạp của repository.

### Fixture parse

~~~java
record AccountId(long value) {}

final class AccountLookup {
    AccountId id(long value) {
        return new AccountId(value);
    }
}
~~~

Chạy compiler với source level mà dự án hỗ trợ, analyzer version hiện tại, analyzer version có support tương ứng nếu có, và cùng JDK/toolchain/flags.

### Fixture dependency

Tách thành hai module:
- `model-lib` chứa class được import.
- `service-app` sử dụng class đó.

Chạy analyzer với và không có dependency tương ứng để xác nhận lỗi unresolved type.

### Fixture generated source

Tạo một annotation processor/generator nhỏ sinh một class rồi chạy analyzer trước generator, sau generator và so scope/report.

Minimal reproduction nên giữ **cùng version tool và flags** với lỗi thật. Nếu fixture chạy được nhưng repo không chạy, hãy so effective classpath, task graph, modules và generated source manifest.

## 25. Kiểm tra kết quả sau khi sửa

Một lần chạy lại chỉ được xem là đáng tin khi:
- Parser không còn lỗi làm mất source cần quét.
- Dependency/type resolution đủ cho rule liên quan.
- JDK/compiler/source level/class-file version nằm trong support matrix.
- Generated source/bytecode đã sẵn sàng.
- Task đã chạy trên đúng scope.
- Không có skipped/timeout/unresolved đáng kể hoặc chúng đã được đánh giá.
- Report được xuất và đọc thành công.
- Một positive fixture vẫn tạo finding kỳ vọng.
- Một negative fixture không tạo finding sai.
- Finding cũ được cập nhật/resolved đúng sau khi nguyên nhân được sửa.

**Đừng chỉ kiểm tra số finding tăng trở lại.** Cần kiểm tra đúng file/method/rule mà trước đó không được phân tích.

## 26. Incomplete run và quality gate

Một CI pipeline cần quyết định rõ xử lý thế nào khi analyzer không thể hoàn tất.

| Chính sách | Hành vi | Rủi ro |
| --- | --- | --- |
| Fail-open | Build vẫn pass, nhưng report phải ghi incomplete và tạo cảnh báo/escalation | Có thể phát hành code chưa được kiểm tra |
| Fail-closed | Build fail nếu analyzer không hoàn tất theo yêu cầu | Có thể chặn release do hạ tầng/tool lỗi |
| Scoped fallback | Chạy analyzer khác hoặc full scan trên phạm vi được hỗ trợ | Có thể tốn thời gian và cần mapping kết quả |
| Manual approval | Người có trách nhiệm đánh giá ngoại lệ có thời hạn | Cần owner và evidence rõ |

Với rule security trọng yếu, một report partial không nên được hiển thị như scan sạch. Nếu policy cho phép fail-open vì tính sẵn sàng, cần ghi rõ **coverage gap**, người chấp thuận và thời hạn xử lý.

### Phân biệt exit code

- Exit code 0 có thể chỉ có nghĩa task không phát hiện lỗi chặn build.
- Exit code khác 0 có thể do finding, lỗi build, lỗi parser hoặc lỗi report.
- Một số tool có mã riêng cho timeout hoặc incomplete scan.
- CI wrapper có thể che exit code gốc.

Cần đọc tool logs và task outcome, không chỉ màu xanh/đỏ của pipeline.

## 27. Cache không phải giải pháp cho dependency/version mismatch

Xóa cache đôi khi hữu ích nếu analyzer giữ state lỗi thời, nhưng:
- Không bổ sung dependency bị thiếu.
- Không làm parser hiểu cú pháp mới.
- Không nâng class-file support.
- Không sửa task ordering.
- Không khắc phục JDK/compiler API incompatibility.

Nếu nghi cache corruption, dùng cơ chế clean/reset **được tool hỗ trợ**, trong workspace hoặc cache namespace cô lập. Giữ log và cache identity trước khi reset nếu cần điều tra.

Đừng xóa cache toàn máy hoặc dependency repository tùy tiện; việc đó có thể làm mất bằng chứng và tạo thêm lỗi resolution.

## 28. Phòng ngừa bằng ma trận tương thích và fixture

Một nhóm duy trì analyzer lâu dài nên có:
- Ma trận JDK runtime/compiler/source level/bytecode.
- Ma trận Gradle/Maven và plugin versions.
- Positive/negative parser fixtures.
- Dependency resolution fixtures.
- Generated-source ordering tests.
- Bytecode fixtures ở các class-file versions được hỗ trợ.
- Custom model/rule fixtures.
- Test cho incomplete scan và CI gate.
- Kiểm tra sau mỗi lần nâng JDK/analyzer/build tool.

Khi nâng version, thay đổi từng biến có thể kiểm soát:
1. Giữ JDK, nâng analyzer.
2. Giữ analyzer, nâng JDK.
3. Kiểm tra build plugin/version.
4. Kiểm tra dependency/model.
5. So raw reports và coverage.

Nếu bắt buộc nâng nhiều thành phần cùng lúc, tạo một baseline thử nghiệm và lưu rõ những biến đã đổi.

## 29. Case study: report rỗng sau khi nâng Java

Một module được nâng source level, thêm `record` và dùng JDK toolchain mới. CI vẫn xanh nhưng report giảm từ hàng trăm findings xuống gần 0.

### Điều tra

1. Build compile thành công bằng toolchain mới.
2. Log analyzer có parse errors tại `record`.
3. Một số methods được ghi là skipped.
4. Analyzer version đang dùng parser cũ hơn source level.
5. Report exporter vẫn tạo file hợp lệ với số finding thấp.

### Kết luận

Đây không phải bằng chứng code đã sạch. Analyzer đã không xử lý đầy đủ source. Report cần được đánh dấu **partial** hoặc **unsupported**, không được dùng làm baseline sạch.

### Cách khắc phục

- Nâng analyzer lên version hỗ trợ source level.
- Nếu chưa có version phù hợp, dùng một toolchain/source profile được hỗ trợ như giải pháp tạm có đánh giá tác động.
- Giữ security checks khác có thể chạy độc lập nếu chúng thực sự bao phủ artifact.
- Thêm fixture có `record` vào compatibility tests.
- Chỉ bật lại quality gate sau khi xác nhận parse coverage và expected findings.

Không nên hạ source level trong build production chỉ để làm analyzer cũ chạy được nếu điều đó không phù hợp với yêu cầu sản phẩm.

## 30. Case study: thiếu classpath chỉ trong CI

IDE phân tích thành công, nhưng CI báo unresolved type cho một framework nội bộ.

### Điều tra

- Developer machine có dependency trong local cache.
- CI chạy offline với cache chưa có artifact.
- Analyzer task dùng một configuration khác compile task.
- Report có một số method summaries ở trạng thái unknown.

### Kết luận

Có hai vấn đề độc lập: dependency không được resolve trong CI và analyzer classpath không trùng compile classpath. Kết quả không đầy đủ.

### Cách khắc phục

- Xác minh repository/mirror và artifact coordinates.
- Đồng bộ đúng dependency configuration.
- Kiểm tra lockfile và resolved graph.
- Chạy lại trong môi trường CI sạch.
- Xác nhận unresolved type count trở về mức dự kiến.
- Dùng positive fixture để chứng minh rule liên quan đã hoạt động.

Không nên copy JAR thủ công từ máy developer vào CI mà không kiểm tra nguồn và version.

## 31. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| Report rỗng nghĩa code không có lỗi | Có thể analyzer không parse hoặc không resolve được type |
| Exit code 0 nghĩa scan complete | Cần xem tool semantics, logs và coverage |
| `cannot find symbol` luôn là lỗi source | Có thể thiếu analyzer classpath hoặc generated source |
| Parser tiếp tục chạy nghĩa file đã được phân tích | Error recovery có thể bỏ AST/CFG/data flow |
| JDK runtime và source level là một | Chúng là các chiều compatibility riêng |
| Tool đọc được class file nghĩa hỗ trợ mọi bytecode | Có thể thiếu support attributes/instructions mới |
| Thêm mọi JAR vào classpath sẽ sửa lỗi | Có thể che sai configuration hoặc tạo version conflict |
| Generated source không cần phân tích | Generated class vẫn có thể chạy production |
| `clean` luôn sửa incomplete result | Không khắc phục parser/dependency/version mismatch |
| Tăng heap sẽ sửa mọi analyzer failure | Heap chỉ giải quyết một số lỗi tài nguyên |
| CI xanh nghĩa analyzer đã chạy | Task có thể skip hoặc fail-open |
| Nâng JDK rồi giữ nguyên analyzer là luôn an toàn | Cần kiểm tra source, compiler API và class-file support |
| Suppress parse error là giải pháp | Nó che coverage gap thay vì sửa nguyên nhân |
| Analyzer classpath luôn bằng compile classpath | Một số tool có models/runtime inputs riêng |
| Không thấy finding nghĩa rule đã chạy | Rule có thể disabled hoặc module ngoài scope |

## 32. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Parser cũ

Dự án compile thành công với `record`, nhưng analyzer báo syntax error tại từ khóa này.

**Đáp án:** Kiểm tra analyzer parser/source-level support. Đây có thể là unsupported syntax chứ không phải source lỗi.

### Bài 2. Source sai thật

Cả javac và analyzer đều báo thiếu dấu `;` tại cùng một file.

**Đáp án:** Ưu tiên sửa source/compiler error. Chưa có cơ sở quy lỗi cho parser compatibility.

### Bài 3. Thiếu type

Analyzer báo `cannot find symbol: class Money`, nhưng class nằm trong một dependency của module.

**Đáp án:** So resolved compile classpath với analyzer classpath, module path và version dependency; kiểm tra analyzer task nhận đúng inputs.

### Bài 4. Generated source

Một mapper implementation được sinh sau khi analyzer task chạy.

**Đáp án:** Sửa task ordering/dependency hoặc cấu hình analyzer chạy sau generator; xác minh source và bytecode được scan.

### Bài 5. Unsupported class file

Bytecode analyzer báo `Unsupported class file major version`.

**Đáp án:** Xác định class được compile bằng JDK nào và compatibility matrix của analyzer; nâng tool hoặc dùng phiên bản được hỗ trợ.

### Bài 6. IDE và CI khác nhau

IDE resolve được framework type nhưng CI báo unresolved.

**Đáp án:** So JDK, active profiles, resolved dependencies, local cache, proxy/repository và analyzer classpath.

### Bài 7. Report rỗng nhưng task skipped

Build pass, analyzer task có trạng thái SKIPPED.

**Đáp án:** Đây là not run, không phải complete scan. Kiểm tra task dependency, property/profile skip và quality gate.

### Bài 8. Parser recovery

Analyzer báo một parse error nhưng vẫn xuất một số findings.

**Đáp án:** Kết quả có thể partial. Cần xem file/method bị ảnh hưởng, recovered nodes và coverage trước khi dùng report.

### Bài 9. Runtime JDK khác compiler JDK

Gradle chạy trên JDK 21, compile bằng JDK 17.

**Đáp án:** Kiểm tra plugin runtime trên JDK 21 và compiler integration với javac 17 riêng biệt.

### Bài 10. Dependency bắc cầu

Một library compile được trên máy developer nhưng CI chọn version cũ hơn do dependency management.

**Đáp án:** So resolved dependency graph, constraints/lockfiles và `dependencyInsight` hoặc `dependency:tree`; không chỉ xem declaration.

### Bài 11. Preview feature

Source dùng preview feature nhưng analyzer không nhận cú pháp.

**Đáp án:** Kiểm tra JDK release và preview flags ở compiler lẫn parser/analyzer; support preview thường gắn với đúng release.

### Bài 12. Module path

Analyzer báo package không visible dù JAR có trên máy.

**Đáp án:** Kiểm tra module descriptor, `requires/exports/readability` và cách analyzer cấu hình module path; thêm JAR vào classpath chưa chắc đúng.

### Bài 13. Multi-release JAR

IDE và CI resolve cùng dependency nhưng phân tích behavior khác.

**Đáp án:** Kiểm tra versioned entries trong multi-release JAR và runtime/release dùng để chọn implementation.

### Bài 14. Unknown summary

Taint analyzer không theo được flow qua một framework method vì thiếu model.

**Đáp án:** Đây là model/semantic coverage gap. Bổ sung model đã kiểm thử hoặc ghi rõ giới hạn; không nhầm với parser error.

### Bài 15. Exit code 0

Analyzer exit code 0 nhưng log ghi 120 methods skipped.

**Đáp án:** Không thể gọi scan complete nếu các methods thuộc scope cam kết. Xem lý do skip và policy; report phải phản ánh incomplete.

### Bài 16. NoSuchMethodError

Analyzer plugin khởi động nhưng lỗi khi gọi compiler API.

**Đáp án:** Nghi binary/API incompatibility hoặc classloader conflict giữa plugin và JDK/compiler; kiểm tra version matrix và dependency isolation.

### Bài 17. Thêm dependency thủ công

Một developer copy JAR vào thư mục local để analyzer hết báo missing class.

**Đáp án:** Không coi là sửa bền vững. Xác minh artifact coordinates, nguồn tin cậy, version và đưa dependency vào build resolution có kiểm soát.

### Bài 18. Clean build

Sau `clean`, analyzer vẫn parse error tại cú pháp Java mới.

**Đáp án:** Clean không nâng parser. Cần analyzer version hỗ trợ hoặc một phương án toolchain được hỗ trợ có đánh giá tác động.

### Bài 19. Report giảm đột ngột

Sau khi nâng JDK, số finding giảm 95%, nhưng scan logs có unsupported class warnings.

**Đáp án:** Đánh dấu kết quả incomplete/unsupported, xác định classes không đọc được và không cập nhật baseline như thể lỗi đã được sửa.

### Bài 20. Quyết định CI

Analyzer thiếu dependency trong một module security quan trọng nhưng pipeline fail-open.

**Đáp án:** Ghi coverage gap, owner, artifact/dependency cần khắc phục và thời hạn. Theo risk policy, dùng fail-closed hoặc manual approval có kiểm soát cho module đó; không hiển thị scan như sạch.

## 33. Quy trình nhớ nhanh

~~~text
1. Giữ raw report, logs, exit code và toolchain metadata.
2. Xác định module/source set/artifact bị ảnh hưởng.
3. Xác nhận analyzer task thực sự chạy.
4. So compile result với parser/analyzer result.
5. Phân loại syntax, encoding, classpath, generated source hay version.
6. Kiểm tra JDK runtime, compiler JDK, source level và class-file version riêng.
7. Xác minh resolved dependencies và analyzer classpath/module path.
8. Kiểm tra skipped files/methods, unresolved types và timeout.
9. Sửa một nguyên nhân mỗi lần, không suppress để che lỗi.
10. Tạo minimal reproduction nếu root cause chưa rõ.
11. Chạy lại fixture và module bị ảnh hưởng.
12. Chỉ đánh dấu complete khi coverage và report đã được xác minh.
~~~

## 34. Ghi nhớ

Một báo cáo phân tích tĩnh Java chỉ đáng tin khi analyzer **đọc được source/bytecode, resolve được những dependency cần thiết và hỗ trợ phiên bản ngôn ngữ/compiler tương ứng**. Lỗi parse có thể xuất phát từ source sai hoặc parser cũ; lỗi type resolution có thể do dependency, classpath, module path hay generated source; lỗi bytecode có thể do class-file version vượt quá khả năng của analyzer.

Khi kết quả bất thường, hãy phân biệt **Complete, Partial, Failed, Skipped và Unknown**. Thu thập raw logs và metadata, xác định đúng tầng lỗi, kiểm tra JDK runtime/compiler/source level/class-file version riêng, rồi chạy lại trên cùng scope với positive/negative fixtures. Không coi exit code 0, report rỗng hoặc build xanh là bằng chứng scan đầy đủ.

Trong IDE, build và CI, câu hỏi quan trọng là: **“Những file, class và method nào thực sự được phân tích; những phần nào bị bỏ qua hoặc không resolve; và công cụ có hỗ trợ đúng ngôn ngữ, dependency và bytecode mà dự án đang dùng không?”**. Trả lời được những câu hỏi này giúp tránh biến một lần phân tích thiếu dữ liệu thành kết luận sai rằng code không có lỗi.
