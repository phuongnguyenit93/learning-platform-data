# Đánh giá tích hợp build, JDK, mã sinh và khả năng mở rộng

Chọn một công cụ phân tích tĩnh Java không chỉ là so số lượng rule hoặc xem báo cáo demo có bao nhiêu cảnh báo. Một công cụ có thể phát hiện nhiều bug patterns nhưng khó tích hợp với Gradle/Maven, không tương thích JDK mà dự án dùng, bỏ qua generated source hoặc không có API mở rộng phù hợp. Khi đó, đội ngũ có thể không chạy được công cụ ổn định trên toàn repository, hoặc chỉ chạy nó ở một phần nhỏ của pipeline.

Ngược lại, một công cụ tích hợp build rất thuận tiện nhưng chỉ kiểm tra style hoặc một tập lỗi cục bộ thì chưa chắc đáp ứng mục tiêu phân tích nullness, data flow, bytecode hay bảo mật. **Khả năng tích hợp tốt không thay thế năng lực phân tích; năng lực phân tích tốt cũng không tự bảo đảm triển khai được trong môi trường thật.**

Bài học thuộc chương **Đánh giá và chọn công cụ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là xây dựng cách đánh giá có bằng chứng về khả năng chạy trong build Java và CI, tương thích JDK/compiler/source level/bytecode, bao phủ mã chính/test/generated/dependency, mở rộng rule/model, và duy trì ổn định qua các lần nâng cấp.

**Kết quả cần đạt:** Có thể lập một proof of concept (PoC), kiểm thử các điều kiện quan trọng, ghi nhận giới hạn và lựa chọn công cụ phù hợp với kiến trúc dự án thay vì chỉ dựa trên danh sách tính năng.

## 1. Bắt đầu từ yêu cầu của dự án

Trước khi so sánh sản phẩm, hãy xác định **vấn đề mà nhóm muốn kiểm soát**:

| Mục tiêu | Câu hỏi đánh giá |
| --- | --- |
| Correctness | Có phát hiện null dereference, lỗi equals/hashCode, resource leak hoặc misuse API không? |
| Data flow | Có theo dõi dữ liệu qua method calls, fields, callbacks và collections không? |
| Security | Có source/sink models cho SQL, command, path, deserialization hoặc secrets không? |
| Bytecode | Có kiểm tra class/JAR từ dependency hoặc code đã biên dịch không? |
| Architecture | Có kiểm tra dependency direction, layering và API conventions không? |
| Maintainability | Có rule về complexity, duplication, naming hoặc API design không? |
| Developer feedback | Có phản hồi nhanh trong IDE và PR không? |
| Governance | Có baseline, suppression, ownership, report và quality gate không? |

Một công cụ không cần làm tốt mọi việc. Có thể dùng checker tích hợp javac cho bug patterns, bytecode analyzer cho một số lỗi JVM, source analyzer cho quy tắc cấu trúc và SAST chuyên dụng cho taint. Điều cần đánh giá là **tổ hợp công cụ có bao phủ mục tiêu mà không tạo chi phí vận hành quá lớn hay không**.

Phân biệt bốn câu hỏi:

1. **Có khả năng phân tích?** Rule có thể phát hiện lớp lỗi cần tìm?
2. **Có thể chạy?** Tool có hoạt động với JDK, compiler và build tool hiện tại?
3. **Có bao phủ?** Nó có quét đúng modules, source sets, generated code và artifacts?
4. **Có thể duy trì?** Nhóm có thể cấu hình, mở rộng, nâng cấp và xử lý kết quả lâu dài?

Một câu trả lời “yes” ở câu hỏi thứ nhất không thay thế ba câu còn lại.

## 2. Phân biệt các lớp tích hợp

~~~mermaid
flowchart TD
    S["Java source + generated source"] --> B["Gradle / Maven build"]
    B --> C["Compiler: javac hoặc compiler khác"]
    C --> K["Bytecode .class / JAR"]
    S --> SA["Source analyzer"]
    C --> EP["Compiler-integrated checker"]
    K --> BA["Bytecode analyzer"]
    SA --> R["Report aggregation"]
    EP --> R
    BA --> R
    R --> Q["Baseline / triage / quality gate"]
    Q --> CI["PR và release CI"]
~~~

Các lớp thường gặp:

- **Build integration:** plugin hoặc task nối analyzer vào lifecycle.
- **Compiler integration:** checker chạy cùng javac hoặc compiler phase.
- **Source analysis:** đọc Java source/AST, đôi khi có type resolution.
- **Bytecode analysis:** đọc class files hoặc JAR sau compile.
- **Rule engine:** thực thi bộ quy tắc và model.
- **Reporting integration:** xuất SARIF, XML, HTML hoặc định dạng riêng.
- **CI governance:** so baseline, tạo annotations, gate và theo dõi issue.

Khi nhà cung cấp nói “hỗ trợ Gradle”, cần hỏi **hỗ trợ ở lớp nào**. Có thể tool chỉ cung cấp một Gradle task chạy sau compile; điều đó khác với plugin tích hợp vào từng `JavaCompile` task. Cả hai có thể hữu ích nhưng khác về input, thời điểm chạy và phạm vi.

## 3. Xác định compiler và toolchain thật sự

Một dự án có thể có nhiều phiên bản Java cùng lúc:

- JDK chạy Gradle daemon hoặc Maven process.
- JDK toolchain dùng để compile source.
- Compiler implementation: javac, ECJ hoặc compiler khác.
- Java source language level.
- Target bytecode/class-file version.
- JDK runtime dùng để chạy tests.
- JDK runtime trên production.
- JDK mà analyzer hoặc plugin yêu cầu để khởi động.

Không nên ghi chung một dòng “dự án dùng Java 17” rồi kết luận mọi thành phần đều chạy trên JDK 17.

Ví dụ, build có thể chạy Gradle bằng JDK 21, dùng toolchain JDK 17 để compile, source release 17 và chạy test trên JDK 21. Một javac plugin có thể cần tương thích với **compiler JDK 17 thực sự được dùng để compile**, còn report server có thể chạy trên runtime khác.

| Thuộc tính | Ý nghĩa | Câu hỏi cho tool |
| --- | --- | --- |
| JDK runtime | JVM và thư viện dùng để chạy analyzer/plugin | Tool có khởi động được trên JDK này? |
| Compiler JDK | javac thực sự thực hiện compilation | Plugin có tương thích API/compiler này? |
| Source level | Cú pháp Java mà source được phép dùng | Parser/checker có hiểu cú pháp đó? |
| Target/class-file version | Bytecode được sinh ra | Bytecode analyzer đọc được version này? |
| Runtime JDK | JVM chạy ứng dụng/test | Tool có model đúng cho API runtime này? |
| Preview features | Tính năng preview của một JDK cụ thể | Tool có hỗ trợ parse/analysis tương ứng? |

## 4. JDK compatibility không chỉ là con số phiên bản

Một công cụ có thể hỗ trợ cú pháp Java mới nhưng chưa hỗ trợ một compiler API mới. Một bytecode analyzer có thể đọc class-file version nhưng không hiểu đầy đủ semantics của API JDK mới. Vì vậy, cần kiểm tra riêng:

1. JDK dùng để chạy tool.
2. JDK dùng để compile.
3. Source release và preview flags.
4. Class-file version mà analyzer đọc.
5. Các API JDK mà rule/model dựa vào.
6. Compiler internals hoặc module access mà plugin yêu cầu.
7. Tương thích giữa tool core và integration plugin.

### Ví dụ với javac plugin

Các công cụ tích hợp trực tiếp với javac có thể phụ thuộc vào compiler APIs hoặc internal structures. Khi nâng JDK, có thể phát sinh lỗi không tìm thấy compiler plugin, module access, linkage/class loading, AST hoặc symbol behavior thay đổi. Plugin cũng có thể khởi động được nhưng rule không chạy như mong đợi.

Đây là **vấn đề tương thích tích hợp**. Không nên sửa bằng cách suppress warning trong source.

### Ví dụ với bytecode analyzer

Bytecode analyzer cần đọc được class-file version, attributes, invokedynamic, constant pool và những cấu trúc liên quan của Java version mà dự án biên dịch. Đọc được file không đồng nghĩa rule hiểu đầy đủ mọi API hoặc behavior mới.

**Yêu cầu PoC:** compile và analyze một fixture có cú pháp/type/bytecode đại diện cho phiên bản Java thấp nhất và cao nhất mà dự án hỗ trợ.

## 5. javac và ECJ không thể mặc định thay thế nhau

Một số công cụ tích hợp với javac qua compiler plugin; một số source analyzer dùng parser độc lập; IDE có thể sử dụng Eclipse Compiler for Java (ECJ) hoặc engine nội bộ.

| Môi trường | Điều cần kiểm tra |
| --- | --- |
| javac | Compiler plugin, compiler arguments, module access và version |
| ECJ | Tool có hỗ trợ compiler này hay chỉ parser/source analysis độc lập? |
| IDE compiler | Diagnostic có đến từ cùng analyzer và cùng rule profile với CI? |
| Forked compiler | Plugin/dependency có được truyền vào process fork? |
| In-process compiler | Classloader và compiler API có tương thích? |

Nếu tool yêu cầu `-Xplugin:...` của javac, không được giả định nó chạy trực tiếp với ECJ. Có thể dự án vẫn dùng được tool thông qua một task source-analysis riêng, nhưng cần xác minh **cơ chế đó có cùng rule coverage hay không**.

## 6. Gradle: đánh giá mức tích hợp

Gradle có thể chạy analyzer bằng nhiều cách:

- Plugin tạo task phân tích riêng.
- Plugin cấu hình từng `JavaCompile` task.
- Analyzer chạy sau compile trên thư mục class.
- Analyzer chạy trên source set.
- Task phân tích được gắn vào `check` hoặc lifecycle tương ứng.
- Một plugin gọi dịch vụ phân tích bên ngoài.

Một plugin “hỗ trợ Gradle” có thể chỉ cung cấp một task; cần biết task đó chạy ở phase nào, nhận input gì và có tự chạy trong CI không.

### Câu hỏi đánh giá

1. Plugin hỗ trợ Gradle versions nào?
2. Có tương thích configuration cache và build cache không?
3. Task có khai báo inputs/outputs để incremental build đúng không?
4. Có thể cấu hình riêng cho main/test/generated không?
5. Có hoạt động với multi-project build và convention plugins không?
6. Có chạy được trong daemon/toolchain đang dùng không?
7. Có thể chạy trong môi trường offline hoặc dependency mirror không?
8. Có task riêng để xuất raw report và kiểm tra quality gate không?

### Mẫu cấu hình minh họa

~~~groovy
plugins {
    id 'java'
    id 'com.example.static-analysis' version 'PLUGIN_VERSION'
}

staticAnalysis {
    // PSEUDOCONFIG: tên DSL chỉ minh họa ý định.
    toolVersion = 'ANALYZER_VERSION'
    sourceSets = ['main', 'test']
    failOnHighRiskFindings = true
}
~~~

Đây là **pseudoconfig**, không phải plugin Gradle có thật. Cần thay bằng plugin và DSL được tài liệu hóa của công cụ được chọn.

### Xác minh task graph

~~~powershell
.\gradlew.bat tasks
.\gradlew.bat check --dry-run
.\gradlew.bat clean check --info
~~~

Các lệnh giúp quan sát task và thứ tự thực thi. Tuy nhiên, `--dry-run` không chứng minh analyzer đã xử lý source; cần chạy thật và kiểm tra log/report có rule finding mong đợi.

Đối với build lớn, thử cả build sạch, build thứ hai không thay đổi source, build sau khi sửa một file, build sau khi thay dependency/generated source và build trong CI với cùng toolchain.

## 7. Maven: kiểm tra lifecycle và module reactor

Maven plugin có thể được bind vào phase như `validate`, `compile`, `test-compile` hoặc `verify`; vị trí thích hợp phụ thuộc analyzer cần source hay bytecode.

| Phase | Trường hợp có thể phù hợp | Điều cần xác minh |
| --- | --- | --- |
| validate | Kiểm tra cấu hình hoặc source-level metadata | Có đủ compiler symbols/classpath chưa? |
| compile | Checker gắn với javac hoặc source compile | Analyzer có chạy trong compiler invocation? |
| test-compile | Phân tích test source | Test source set có được bật rule phù hợp? |
| verify | Scan bytecode/artifact hoặc quality gate | Artifact và module nào được quét? |

### Mẫu POM minh họa

~~~xml
<plugin>
  <groupId>com.example</groupId>
  <artifactId>static-analysis-maven-plugin</artifactId>
  <version>PLUGIN_VERSION</version>
  <executions>
    <execution>
      <id>analyze-java</id>
      <phase>verify</phase>
      <goals>
        <goal>analyze</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <failOnHighRisk>true</failOnHighRisk>
    <reportFormat>sarif</reportFormat>
  </configuration>
</plugin>
~~~

Đây cũng là **pseudoconfig**. Các tọa độ plugin, goal và configuration phải lấy từ tài liệu của tool thực tế.

### Maven reactor và module

Cần kiểm tra parent POM có quản lý version plugin không; plugin được khai báo ở `pluginManagement` hay thực sự được kích hoạt; mỗi module có chạy goal hay chỉ module cha; `-pl` hoặc `-am` có làm thay đổi phạm vi; profile nào bật/tắt analyzer; và report có được hợp nhất đúng module path không.

Một report tổng hợp cần giữ **module identity**, vì hai module có thể cùng chứa `UserService.java` nhưng là hai file khác nhau.

## 8. Reproducible build và dependency resolution

Công cụ phân tích là một phần của build supply chain. Nếu version analyzer hoặc dependency trôi nổi, hai lần chạy có thể khác nhau dù source không đổi.

Nên cố định:

- Analyzer core version.
- Gradle/Maven integration plugin version.
- Rule pack và custom rule artifacts.
- JDK/toolchain.
- Dependency versions và lockfiles.
- Annotation processor versions.
- External models và configuration files.
- Generated-code tool versions.
- Report schema/version nếu có.

Không nên dùng version động như `latest` trong pipeline quan trọng nếu không có cơ chế kiểm soát nâng cấp.

### Vì sao reproducibility quan trọng?

Nâng analyzer có thể bật rule mới, sửa matcher, đổi severity mặc định, khắc phục bug hoặc thay fingerprint. Nếu không ghi version, nhóm có thể nhầm **thay đổi công cụ** thành **hồi quy code**.

## 9. Annotation processors và thứ tự sinh source

Java build có thể dùng annotation processors để sinh source hoặc metadata, ví dụ mapper implementations, metamodel classes, generated builders, serialization adapters, framework registries và API clients từ schema.

Analyzer cần chạy **sau khi generated source sẵn sàng** nếu nó phải phân tích source đó. Nếu analyzer chạy quá sớm, có thể bỏ qua file chưa được sinh. Nếu chạy trên bytecode, cần đảm bảo compilation đã hoàn tất và artifact phản ánh generated source mới nhất.

~~~mermaid
flowchart TD
    A["Handwritten Java + annotations"] --> P["Annotation processing"]
    P --> G["Generated Java source"]
    G --> C["Compile generated + handwritten source"]
    A --> C
    C --> B["Bytecode output"]
    G --> S["Source analysis (nếu được cấu hình)"]
    B --> K["Bytecode analysis (nếu được cấu hình)"]
~~~

Cần thử ba loại đầu vào: source viết tay; generated source được sinh trong cùng build; bytecode được tạo từ cả hai nhóm.

Một analyzer có thể đọc source viết tay nhưng không tự tìm thư mục generated. Một bytecode analyzer có thể thấy class generated trong output nhưng không biết source path gốc. Hai chế độ có giá trị khác nhau.

**Đừng nhầm processor với analyzer plugin.** Một số analyzer tích hợp trong compiler; một số chạy như plugin riêng; một số artifact có mặt trên processor path nhưng không có nghĩa bản thân công cụ là annotation processor.

## 10. Đánh giá generated code theo nơi thực thi

Generated code thường khó sửa trực tiếp vì lần build sau sẽ ghi đè. Tuy vậy, **mã được sinh vẫn có thể chạy trong production**.

| Loại generated code | Cách đánh giá |
| --- | --- |
| DTO/accessor thuần | Có thể giảm một số style rules nếu generator áp cấu trúc cố định |
| API client | Cần xét network, input, authentication và serialization |
| ORM/query code | Cần xét SQL, transaction và resource handling |
| Test fixture sinh tự động | Giữ rule về secret/resource/reliability phù hợp |
| Source chỉ dùng compile-time | Có thể có phạm vi/runtime risk khác |
| Class sinh vào production JAR | Giữ coverage correctness/security cần thiết |

Ví dụ:

~~~java
// Generated API client — ví dụ minh họa.
final class GeneratedClient {
    String endpoint(String resource) {
        return "/api/" + resource;
    }
}
~~~

Đoạn ghép chuỗi không đủ để kết luận có path traversal hay SSRF. Cần biết `resource` đến từ đâu, có encode/validate theo contract không, endpoint có được dùng trong request thật, có allowlist host/path không và class có được đóng gói vào production artifact không.

**Không nên exclude toàn bộ generated source khỏi security analysis chỉ vì không sửa trực tiếp file output.** Nếu finding có căn cứ, hướng sửa có thể là schema, template, generator version hoặc wrapper/validation tại ranh giới thích hợp.

## 11. Phân biệt source scan và bytecode scan

| Tiêu chí | Source analyzer | Bytecode analyzer |
| --- | --- | --- |
| Đầu vào | Java source/AST | .class, JAR hoặc bytecode |
| Vị trí finding | File, dòng, expression | Class, method, instruction; có thể map về source |
| Generated code | Cần nhận diện source paths | Thấy class nếu đã compile vào artifact |
| Dependency bên ngoài | Có thể cần source/model | Có thể phân tích bytecode dependency nếu được cung cấp |
| Compiler specifics | Parser/type resolution | Class-file version và bytecode semantics |
| Khả năng sửa source | Có thể có source context | Thường cần mapping về source |
| Thời điểm | Trước hoặc trong compile | Sau compile |

Không có lựa chọn nào luôn tốt hơn. Nếu mục tiêu là bug patterns trong source, source analysis có thể phản hồi sớm. Nếu mục tiêu là class/JAR đã biên dịch, bytecode analysis có thể quan sát artifact thực tế. Với security, có thể cần kết hợp cả hai.

Nếu source analyzer exclude `build/generated/**`, nhưng generated classes vẫn nằm trong `build/classes/java/main`, bytecode scan có thể bao phủ chúng. Ngược lại, nếu bytecode analyzer chỉ scan một module, class sinh ở module khác vẫn có thể bị bỏ sót.

Phải ghi **artifact nào được quét**, không chỉ nói chung “generated code được hỗ trợ”.

## 12. Main, test và generated source có thể cần profile khác nhau

Một công cụ tốt cần khả năng xác định source sets/module chính xác. Nhưng profile khác nhau phải dựa trên rủi ro:

- Main: bug correctness, security, nullness, resource, API contracts.
- Test: giữ resource/secret/reliability checks; có thể điều chỉnh rule không phù hợp với fixture cố ý lỗi.
- Generated: nới một số style rules khó sửa trong output; giữ runtime/security coverage khi class được triển khai.

Không nên tạo policy “test = không quét” hoặc “generated = không quét” theo mặc định.

~~~java
@Test
void rejectsNullInput() {
    assertThrows(IllegalArgumentException.class,
        () -> parser.parse(null));
}
~~~

`null` có thể là input cố ý để kiểm tra hợp đồng. Finding về contract tại call site có thể là expected diagnostic. Nhưng một test làm rò resource hoặc log credential thật vẫn là vấn đề.

Cần kiểm tra công cụ có include/exclude theo module/source set không; có profile riêng cho test/generated không; có rule-level override thay vì exclude toàn folder không; có thống kê file/class bị loại không; và có kiểm tra được bytecode của generated runtime class không.

## 13. Custom rules: khả năng mở rộng có nhiều cấp

| Cấp | Cách mở rộng | Ví dụ |
| --- | --- | --- |
| Configuration | Bật/tắt rule, threshold, include/exclude | Chọn severity |
| Rule parameters | Thay đổi danh sách API hoặc package | API cấm sử dụng |
| Annotations/contracts | Cung cấp nullness, ownership, taint metadata | Đánh dấu source/sink |
| External models | Mô tả semantics của thư viện | Sanitizer hoặc method summary |
| Custom rule API | Viết checker riêng | Cấm gọi API nội bộ |
| Report integration | Map rule, severity, owner | SARIF/CI dashboard |
| Fix/rewrite API | Sinh code action hoặc recipe | Chuyển API cũ sang API mới |

Không phải mọi công cụ cần custom rule code. Nếu nhu cầu chỉ là naming/style hoặc allowlist API, cấu hình sẵn có có thể đủ. Nếu cần phân tích contract riêng hoặc luồng dữ liệu qua framework nội bộ, khả năng cung cấp **models hoặc custom checkers** trở nên quan trọng.

## 14. Đánh giá API mở rộng: ổn định và chi phí bảo trì

Một custom rule API tốt nên trả lời:

- Có tài liệu chính thức và ví dụ?
- API là public/supported hay dựa vào internals?
- Có versioning/compatibility policy?
- Có test harness?
- Có thể truy cập AST, type, symbol và source position?
- Có hỗ trợ CFG/data flow hay phải tự triển khai?
- Có cơ chế khai báo source/sink/summary?
- Có thể phát diagnostic và suggested fix?
- Có hoạt động trên JDK/compiler versions của dự án?
- Có thể debug và profile custom rule?

Một số plugin dùng javac internals để có thông tin sâu. Đây có thể là lợi thế, nhưng cũng làm nâng JDK tốn công hơn. Nếu custom rules phụ thuộc internal classes, đội ngũ cần tính **chi phí port và regression testing** theo mỗi lần nâng toolchain.

Đánh giá không chỉ hỏi “có thể viết rule không?” mà còn hỏi **“rule này sẽ sống được bao lâu và ai bảo trì khi JDK hoặc analyzer nâng version?”**

## 15. Ví dụ custom rule theo symbol

Giả sử dự án có API:

~~~java
final class AuditLog {
    static void writeRaw(String value) {
        // Internal logging implementation.
    }
}

final class PaymentService {
    byte[] protect(byte[] payload) {
        AuditLog.writeRaw("payment payload");
        return payload;
    }
}
~~~

Nhóm muốn hạn chế call site gọi `AuditLog.writeRaw` trực tiếp, vì phải dùng wrapper có redaction.

Một custom checker có thể:
1. Tìm method invocation trong AST.
2. Resolve symbol để xác định đúng `AuditLog.writeRaw`.
3. Kiểm tra module/package hoặc annotation context.
4. Phát diagnostic tại call site.
5. Gợi ý wrapper đã được phê duyệt nếu mapping rõ.

**Chỉ tìm tên method không đủ**: một class khác có thể có method cùng tên. Symbol resolution giúp tránh match nhầm.

Checker trên phát hiện **API usage**, chưa chứng minh đối số có chứa secret. Nếu mục tiêu là theo dữ liệu nhạy cảm từ source đến log sink, cần taint analysis/model tương ứng. Một custom AST rule đơn giản không tự trở thành taint engine.

## 16. Mở rộng bằng source/sink model

~~~yaml
# PSEUDOCONFIG — chỉ minh họa ý định model.
sources:
  - method: "HttpRequest.getParameter"
    returns: "UNTRUSTED"

sinks:
  - method: "java.sql.Statement.executeQuery"
    argument: 0
    category: "SQL"

sanitizers:
  - method: "ProjectSqlPolicy.validateValue"
    appliesTo: "SQL_VALUE"
~~~

Đây không phải schema của một sản phẩm cụ thể. Cần kiểm tra model language thật, method signatures, overload resolution và **ngữ cảnh sanitizer**.

Một phương thức tên `validateValue` không chắc an toàn trong mọi context. Sanitizer phải phù hợp với loại sink; escaping HTML không đồng nghĩa parameterization SQL, và trim string không ngăn SQL injection.

Tiêu chí đánh giá model API:
- Match theo method signature/symbol hay chỉ tên?
- Hỗ trợ overload, inheritance và generic?
- Phân biệt argument, return value và receiver?
- Mô tả propagation qua fields/collections/callbacks?
- Có test harness cho positive/negative flows?
- Có versioning và source provenance?
- Có thể review model thay đổi như code?

## 17. Khả năng tạo bản sửa là tiêu chí riêng

Một công cụ có thể phát hiện tốt nhưng không cung cấp autofix. Điều đó không làm nó kém hơn nếu rule đòi hỏi quyết định nghiệp vụ.

Khi đánh giá extensibility, hãy tách:
- **Detection API:** tạo finding.
- **Explanation API:** cung cấp trace và context.
- **Fix API:** tạo candidate edits.
- **Validation:** kiểm tra patch và semantics.
- **Workflow:** preview, apply, undo, audit.

Ví dụ, rule SQL injection có thể chỉ nên cung cấp trace source → sink và hướng dẫn dùng parameterized query. Nếu query có dynamic identifiers, một autofix tổng quát có thể sai. Không nên đánh giá tool bằng số lượng quick fixes mà không xét chất lượng.

## 18. Report formats và tích hợp CI

Cần kiểm tra tool có xuất được raw findings có rule ID ổn định; file/module/line và logical location; severity và confidence nếu có; related locations hoặc data-flow traces; fingerprints/baseline state nếu được hỗ trợ; suppression metadata; tool version và run metadata; thông tin completeness, skipped files và timeout; định dạng máy đọc được như SARIF hoặc XML/JSON.

SARIF 2.1.0 là một định dạng trao đổi phổ biến cho kết quả phân tích. Nhưng **có xuất SARIF không tự đảm bảo** fingerprint ổn định giữa các version, tất cả code flows được xuất, finding source/bytecode có cùng identity, dashboard tự biết cách so baseline hoặc CI provider hỗ trợ đầy đủ mọi thuộc tính.

Một PoC cần lấy **raw report** và kiểm tra trường nào thực sự được điền.

## 19. Quality gate phải phản ánh mục tiêu

Một tool có thể hỗ trợ:
- Fail khi có finding mức cao mới.
- Fail khi tổng finding vượt threshold.
- Fail khi analyzer không hoàn tất.
- Chỉ report trong giai đoạn rollout.
- Dùng baseline để tránh chặn toàn bộ legacy issues.
- Gate riêng cho main/test/generated.
- Gate theo rule category hoặc owner.

Đừng dùng “build success” làm bằng chứng analyzer chạy đầy đủ. Một plugin có thể bị skip bởi profile hoặc property. Cần kiểm tra task execution và raw report.

| Tình huống | Finding có thể tồn tại? | Build có thể pass? |
| --- | --- | --- |
| Rule chạy, warning không chặn | Có | Có |
| Rule tắt | Không có finding từ rule đó | Có |
| File ngoài scope | Không được đánh giá | Có |
| Rule chạy và phát ERROR | Có | Có thể fail |
| Analyzer timeout và policy fail-open | Kết quả incomplete | Có thể pass |
| Analyzer timeout và policy fail-closed | Kết quả incomplete | Có thể fail |

Chính sách fail-open/fail-closed phải được lựa chọn theo rủi ro và khả năng vận hành. Với một security gate quan trọng, việc bỏ qua analyzer khi lỗi có thể không chấp nhận được.

## 20. Hiệu năng và khả năng mở rộng theo repository

Một PoC chỉ chạy trên một class không nói được nhiều về monorepo. Cần đo cold run và warm run; full scan và incremental scan; thời gian theo module; peak memory/CPU; cache hit/miss và invalidation volume; số file/class/method thực sự được phân tích; thời gian tạo report; chi phí upload; hiệu năng khi build song song; ảnh hưởng lên thời gian feedback của developer.

Câu hỏi thực tế:
1. Analyzer có hỗ trợ multi-module và parallel execution không?
2. Cache có thể chia sẻ an toàn giữa jobs không?
3. Khi hai jobs chạy cùng workspace, có race condition không?
4. Incremental result có thể tái dựng full state không?
5. Một module lớn có làm cạn heap?
6. Có thể giới hạn scope mà không mất các rule cần thiết?
7. Có phân tích lại phụ thuộc liên phương thức khi callee thay đổi không?
8. Có thể tách quick checks khỏi deep scans?

**Đừng tối ưu chỉ bằng cách exclude generated hoặc legacy code.** Cần đo chi phí và xác định loại rule bị ảnh hưởng trước khi giảm scope.

## 21. Bảo mật và quyền riêng tư của pipeline

Kết quả static analysis có thể chứa source snippets, đường dẫn repository, tên module/class, endpoint/schema nội bộ, data-flow traces và thông tin về lỗ hổng.

Khi đánh giá dịch vụ SaaS hoặc server tập trung, hãy kiểm tra:
- Source có rời khỏi môi trường build không?
- Có thể chạy on-prem/self-hosted không?
- Ai có quyền đọc report và source snippets?
- Dữ liệu được lưu bao lâu?
- Có retention policy và cơ chế xóa không?
- Token/credentials upload được quản lý thế nào?
- Plugin tải executable/dependencies từ nguồn nào?
- Có checksum/signature hoặc dependency verification?
- Có audit log và kiểm soát quyền truy cập?

Đây là tiêu chí đánh giá sản phẩm, không phải lý do để mặc định một mô hình triển khai an toàn hơn mô hình khác. Cần xem **thỏa thuận, kiến trúc và cấu hình thực tế**.

## 22. Developer experience và IDE integration

Một công cụ có thể hoạt động tốt trong CI nhưng trải nghiệm IDE kém. Cần thử:
- Finding có hiển thị đúng file/dòng?
- Có quick navigation và rule documentation?
- IDE và CI dùng cùng analyzer version/rule profile không?
- Có phân biệt diagnostic compiler với inspection của IDE?
- Có hỗ trợ incremental editor analysis?
- Có giải thích trace đủ rõ để sửa?
- Suppression có được hiển thị và review?
- Có hoạt động offline hoặc qua proxy?
- Có ảnh hưởng đáng kể đến typing latency?
- Khi file thay đổi, finding có được cập nhật/xóa đúng không?

Không cần mọi deep security scan chạy mỗi lần gõ phím. Có thể phân tầng: feedback nhanh trong IDE, kiểm tra sâu hơn trong CI. Nhưng phải nói rõ **IDE coverage khác CI coverage ở đâu**.

## 23. Thiết kế PoC có khả năng phân biệt công cụ

Một PoC tốt không chỉ dùng vài file sạch. Hãy xây fixture project chứa:
1. Null dereference trong cùng method và qua helper.
2. Resource leak trên return sớm và exception path.
3. SQL injection từ request source tới JDBC sink.
4. Collection generic mismatch.
5. API misuse và contract annotation.
6. Test fixture cố ý kích hoạt lỗi.
7. Generated source được compile vào main.
8. Generated source chỉ phục vụ test.
9. Một dependency JAR có bytecode cần kiểm tra.
10. Một custom rule theo API nội bộ.
11. Một source set/module cần exclude có chủ đích.
12. Một case không nên báo để đo false positives.

Mỗi fixture cần có **expected outcome**. Không phải tool nào cũng được kỳ vọng phát hiện mọi case; ghi rõ rule nào hỗ trợ và giới hạn nào được tài liệu hóa.

| Scenario | Kết quả cần kiểm tra |
| --- | --- |
| Main Java source | Rule và vị trí finding |
| Test source | Rule profile và expected diagnostics |
| Generated main source | Có được phân tích và map về source không? |
| Generated bytecode | Có được scan trong artifact không? |
| Dependency JAR | Tool có scan hay chỉ dùng model? |
| Custom rule | Có thể triển khai và test? |
| JDK thấp nhất hỗ trợ | Compile và analyze thành công? |
| JDK cao nhất hỗ trợ | Compiler/plugin/API có tương thích? |
| Gradle/Maven CI | Task được chạy và gate hoạt động? |
| Incremental rebuild | Finding được thêm/xóa đúng? |
| Report export | Raw fields và provenance đầy đủ? |

## 24. Kiểm tra JDK compatibility bằng ma trận

Đừng thử ngẫu nhiên mọi JDK đã cài. Xác định trước **ma trận được dự án hỗ trợ**.

| Dimension | Cấu hình A | Cấu hình B | Cấu hình C |
| --- | --- | --- | --- |
| JDK chạy build | <JDK-A> | <JDK-B> | <JDK-C> |
| Compiler JDK | <JDK-A> | <JDK-B> | <JDK-C> |
| Source release | <release-A> | <release-B> | <release-C> |
| Target bytecode | <target-A> | <target-B> | <target-C> |
| Analyzer runtime | <runtime-A> | <runtime-B> | <runtime-C> |
| Analyzer version | <version> | <version> | <version> |
| Result | Pass/Fail/Unsupported | Pass/Fail/Unsupported | Pass/Fail/Unsupported |

Các placeholder không phải phiên bản Java được khuyến nghị. Điền theo toolchain thực tế.

Một ô “Pass” phải có bằng chứng:
- Build task chạy đúng compiler.
- Analyzer plugin được nạp.
- Fixture có finding kỳ vọng được phát hiện.
- Negative fixture không tạo finding không mong muốn.
- Generated source và dependency được resolve.
- Report được tạo và đọc được.
- Không có skip/timeout bị bỏ qua trong log.

Chỉ biên dịch thành công một project không có lỗi **không chứng minh rule engine đã hoạt động**.

## 25. Kiểm thử generated code bằng source và bytecode

~~~java
// Generated file — ví dụ giả lập.
final class GeneratedQuery {
    static String queryFor(String value) {
        return "SELECT id FROM users WHERE name = '" + value + "'";
    }
}
~~~

Đánh giá:
1. Source analyzer có nhìn thấy file sau khi generator chạy?
2. Nếu file có marker `@Generated`, tool xử lý marker ra sao?
3. Có thể exclude style rules nhưng giữ security rules không?
4. Bytecode analyzer có scan class được biên dịch vào main output?
5. Finding có map về generated source và generator owner không?
6. Nếu sửa template/generator, build có tái tạo source trước khi scan?
7. Có tránh scan trùng source và bytecode hoặc ít nhất giữ provenance rõ?

Không thể kết luận SQL injection chỉ từ đoạn code minh họa vì còn cần biết nguồn `value` và cách dùng query. Fixture PoC phải thêm **source và sink model** để kiểm tra taint rule.

Nếu generated code có lỗi, hướng sửa có thể là schema/template/generator, nâng version generator, wrapper/validation hoặc suppression hẹp có owner/hạn xem lại. Không exclude toàn bộ generated runtime code chỉ để report sạch.

## 26. Đánh giá khả năng custom rule bằng bài thử nhỏ

Giả sử dự án cấm gọi `LegacyCrypto.encrypt` trực tiếp vì cần wrapper quản lý key rotation.

~~~java
final class LegacyCrypto {
    static byte[] encrypt(byte[] input) {
        return input;
    }
}

final class PaymentService {
    byte[] protect(byte[] payload) {
        return LegacyCrypto.encrypt(payload);
    }
}
~~~

Một custom rule tối thiểu nên:
- Resolve đúng symbol `LegacyCrypto.encrypt`.
- Phát diagnostic ở call site.
- Không báo method trùng tên của class khác.
- Có positive và negative fixtures.
- Nếu wrapper thay thế rõ, có thể gợi ý wrapper; nếu không, chỉ hướng dẫn.
- Có test trên các JDK/compiler versions được hỗ trợ.

**Đây là rule kiến trúc/API usage**, không phải phép chứng minh cryptography an toàn. Để đánh giá thuật toán, key management hoặc misuse chi tiết, cần rule/model khác.

Các chi phí cần ghi:
- Số dòng code custom và thời gian phát triển.
- Độ khó debug.
- Dependency vào API nội bộ.
- Công sức port sang JDK/analyzer version mới.
- Cách phân phối custom rule trong Gradle/Maven/IDE/CI.
- Khả năng test bằng fixture độc lập.
- Ai chịu trách nhiệm bảo trì.

Một API mở rộng mạnh nhưng đòi hỏi đội ngũ duy trì compiler internals có thể tốn kém hơn lợi ích mang lại.

## 27. Đánh giá source/sink model

~~~yaml
# PSEUDOCONFIG — chỉ minh họa ý định model.
sources:
  - method: "HttpRequest.getParameter"
    returns: "UNTRUSTED"

sinks:
  - method: "java.sql.Statement.executeQuery"
    argument: 0
    category: "SQL"

sanitizers:
  - method: "ProjectSqlPolicy.validateValue"
    appliesTo: "SQL_VALUE"
~~~

Đây không phải schema của một sản phẩm cụ thể. Cần kiểm tra model language thật, method signatures, overload resolution và **ngữ cảnh sanitizer**.

Một phương thức tên `validateValue` không chắc an toàn trong mọi context. Sanitizer phải phù hợp với loại sink; escaping HTML không đồng nghĩa parameterization SQL, và trim string không ngăn SQL injection.

Tiêu chí đánh giá model API:
- Match theo method signature/symbol hay chỉ tên?
- Hỗ trợ overload, inheritance và generic?
- Phân biệt argument, return value và receiver?
- Mô tả propagation qua fields/collections/callbacks?
- Có test harness cho positive/negative flows?
- Có versioning và source provenance?
- Có thể review model thay đổi như code?

## 28. Report formats và tích hợp CI

Cần kiểm tra tool có xuất được raw findings với rule ID ổn định; file/module/line và logical location; severity và confidence nếu có; related locations hoặc data-flow traces; fingerprints/baseline state nếu được hỗ trợ; suppression metadata; tool version và run metadata; thông tin completeness, skipped files và timeout; định dạng máy đọc được như SARIF hoặc XML/JSON.

SARIF 2.1.0 là một định dạng trao đổi phổ biến cho kết quả phân tích. Nhưng **có xuất SARIF không tự đảm bảo** fingerprint ổn định giữa các version, tất cả code flows được xuất, finding source/bytecode có cùng identity, dashboard tự biết cách so baseline hoặc CI provider hỗ trợ đầy đủ mọi thuộc tính.

Một PoC cần lấy **raw report** và kiểm tra trường nào thực sự được điền.

## 29. Quality gate phải phản ánh mục tiêu

Một tool có thể fail khi có finding mức cao mới, khi tổng finding vượt threshold, khi analyzer không hoàn tất; hoặc chỉ report trong giai đoạn rollout, dùng baseline cho legacy issues và gate riêng cho main/test/generated.

Đừng dùng “build success” làm bằng chứng analyzer chạy đầy đủ. Một plugin có thể bị skip bởi profile hoặc property. Cần kiểm tra task execution và raw report.

| Tình huống | Finding có thể tồn tại? | Build có thể pass? |
| --- | --- | --- |
| Rule chạy, warning không chặn | Có | Có |
| Rule tắt | Không có finding từ rule đó | Có |
| File ngoài scope | Không được đánh giá | Có |
| Rule chạy và phát ERROR | Có | Có thể fail |
| Analyzer timeout và policy fail-open | Kết quả incomplete | Có thể pass |
| Analyzer timeout và policy fail-closed | Kết quả incomplete | Có thể fail |

Chính sách fail-open/fail-closed phải được lựa chọn theo rủi ro và khả năng vận hành. Với một security gate quan trọng, việc bỏ qua analyzer khi lỗi có thể không chấp nhận được.

## 30. Hiệu năng và khả năng mở rộng theo repository

Một PoC chỉ chạy trên một class không nói được nhiều về monorepo. Cần đo cold/warm run; full/incremental scan; thời gian theo module; peak memory/CPU; cache hit/miss và invalidation volume; số file/class/method thực sự được phân tích; thời gian tạo report; chi phí upload; hiệu năng khi build song song; ảnh hưởng lên thời gian feedback của developer.

Câu hỏi thực tế:
1. Analyzer có hỗ trợ multi-module và parallel execution không?
2. Cache có thể chia sẻ an toàn giữa jobs không?
3. Khi hai jobs chạy cùng workspace, có race condition không?
4. Incremental result có thể tái dựng full state không?
5. Một module lớn có làm cạn heap?
6. Có thể giới hạn scope mà không mất các rule cần thiết?
7. Có phân tích lại phụ thuộc liên phương thức khi callee thay đổi không?
8. Có thể tách quick checks khỏi deep scans?

**Đừng tối ưu chỉ bằng cách exclude generated hoặc legacy code.** Cần đo chi phí và xác định loại rule bị ảnh hưởng trước khi giảm scope.

## 31. Bảo mật và quyền riêng tư của pipeline

Kết quả static analysis có thể chứa source snippets, đường dẫn repository, tên module/class, endpoint/schema nội bộ, data-flow traces và thông tin về lỗ hổng.

Khi đánh giá dịch vụ SaaS hoặc server tập trung, hãy kiểm tra:
- Source có rời khỏi môi trường build không?
- Có thể chạy on-prem/self-hosted không?
- Ai có quyền đọc report và source snippets?
- Dữ liệu được lưu bao lâu?
- Có retention policy và cơ chế xóa không?
- Token/credentials upload được quản lý thế nào?
- Plugin tải executable/dependencies từ nguồn nào?
- Có checksum/signature hoặc dependency verification?
- Có audit log và kiểm soát quyền truy cập?

Đây là tiêu chí đánh giá sản phẩm, không phải lý do để mặc định một mô hình triển khai an toàn hơn mô hình khác. Cần xem **thỏa thuận, kiến trúc và cấu hình thực tế**.

## 32. Developer experience và IDE integration

Một công cụ có thể hoạt động tốt trong CI nhưng trải nghiệm IDE kém. Cần thử finding có hiển thị đúng file/dòng; có quick navigation và rule documentation; IDE và CI dùng cùng analyzer version/rule profile; có phân biệt diagnostic compiler với inspection của IDE; có hỗ trợ incremental editor analysis; có giải thích trace đủ rõ để sửa; suppression có được hiển thị và review; có hoạt động offline/proxy; có ảnh hưởng typing latency; khi file thay đổi, finding có được cập nhật/xóa đúng không.

Không cần mọi deep security scan chạy mỗi lần gõ phím. Có thể phân tầng: feedback nhanh trong IDE, kiểm tra sâu hơn trong CI. Nhưng phải nói rõ **IDE coverage khác CI coverage ở đâu**.

## 33. Ma trận lựa chọn giữa các nhóm công cụ

| Nhóm | Điểm mạnh cần đánh giá | Câu hỏi giới hạn |
| --- | --- | --- |
| Compiler-integrated checker | Phản hồi lúc compile, hiểu AST/type/symbol | Có phụ thuộc javac internals? |
| Source analyzer | Rule trên source, structure và một số data flow | Có resolve types/dependencies sâu không? |
| Bytecode analyzer | Phân tích class/JAR thực tế | Source mapping và class-file support thế nào? |
| SAST/taint platform | Source → propagation → sink, reporting và governance | Models, coverage, deployment và chi phí? |
| Architecture/rule engine | Kiểm tra layering và API conventions | Có đủ semantics và khả năng custom rule? |
| Nullness/type checker | Contract và nullness có hệ thống | Annotation semantics và migration cost? |

Các nhóm có thể chồng lấn. Một sản phẩm có thể cung cấp nhiều engine. Hãy so **từng capability và cách thực thi**, không chỉ tên category.

## 34. Scorecard đánh giá có trọng số

Có thể dùng scorecard 1–5:
- 1 = không đáp ứng.
- 2 = đáp ứng yếu, nhiều workaround.
- 3 = đáp ứng yêu cầu tối thiểu.
- 4 = đáp ứng tốt, đã PoC.
- 5 = đáp ứng tốt và đã kiểm chứng trên workload đại diện.

| Tiêu chí | Trọng số gợi ý | Điểm 1–5 | Bằng chứng |
| --- | ---: | ---: | --- |
| Rule coverage theo mục tiêu | 20% | — | Fixture/known defects |
| JDK/compiler compatibility | 15% | — | Version matrix |
| Gradle/Maven integration | 15% | — | Build logs/task graph |
| Main/test/generated coverage | 10% | — | Source/bytecode manifest |
| Custom rules/models | 10% | — | Custom PoC |
| CI/report/baseline | 10% | — | Raw report/gate |
| Performance/scalability | 10% | — | Representative benchmark |
| Upgrade/maintenance | 5% | — | Compatibility policy |
| Security/privacy/deployment | 5% | — | Architecture review |

Trọng số là **ví dụ khởi đầu**, không phải chuẩn chung. Với một thư viện nội bộ, extensibility có thể quan trọng hơn; với một pipeline security, source/sink coverage và dữ liệu báo cáo có thể chiếm trọng số cao hơn.

### Không để tổng điểm che một điều kiện bắt buộc

Một công cụ đạt điểm cao trung bình nhưng **không chạy trên JDK bắt buộc** vẫn có thể không phù hợp. Hãy xác định hard constraints trước khi tính tổng:
- JDK/compiler bắt buộc.
- Build tool bắt buộc.
- Dữ liệu không được rời môi trường.
- Loại rule bắt buộc.
- License/triển khai.
- Multi-module hoặc repository size.

Nếu vi phạm hard constraint, ghi rõ **không đạt điều kiện**, không để điểm trung bình che lấp.

## 35. PoC nên có tiêu chí pass/fail trước khi chạy

~~~text
Required:
  [ ] Runs on supported JDK/compiler matrix
  [ ] Executes from the actual Gradle/Maven build
  [ ] Analyzes required main source sets
  [ ] Handles generated production code as intended
  [ ] Produces expected findings for selected fixtures
  [ ] Does not report selected negative fixtures
  [ ] Exports machine-readable raw findings
  [ ] CI gate behaves as configured
  [ ] Can be reproduced from locked dependencies

Optional / differentiators:
  [ ] Custom rule or model can be maintained
  [ ] IDE integration is acceptable
  [ ] Incremental mode is reliable
  [ ] Fix suggestions are useful
  [ ] Performance fits the target budget
~~~

Không phải mọi dự án cần custom rules hoặc autofix. Nhưng **những tiêu chí bắt buộc phải được xác định trước** để tránh điều chỉnh tiêu chuẩn sau khi đã thấy demo của một vendor.

## 36. Rollout sau khi chọn công cụ

Một kế hoạch rollout có thể gồm:

1. **Inventory:** lập danh sách module, JDK, build tool, source sets, generated code.
2. **Pilot:** chọn một module đại diện có main/test/generated.
3. **Baseline:** thu raw findings và phân loại legacy issues.
4. **Tune:** chỉnh rule profile, models và suppression có kiểm soát.
5. **Developer workflow:** kết nối IDE và tài liệu rule.
6. **PR CI:** gate các rule có tín hiệu tốt trước.
7. **Expand:** mở rộng sang module khác, kiểm tra multi-module.
8. **Generated code:** thêm coverage/owner phù hợp.
9. **Custom rules:** chỉ viết những rule có nhu cầu và test rõ.
10. **Governance:** quản lý version, exceptions, report và upgrade schedule.

Mỗi rule/model quan trọng nên có owner: ai quyết định semantics, cập nhật khi API nội bộ thay đổi, xử lý false positive, nâng version analyzer, duy trì custom rule và theo dõi JDK compatibility.

Một tool mạnh nhưng không có người bảo trì có thể dần trở thành một bước build bị tắt.

## 37. Nâng cấp tool và JDK có kế hoạch

Mỗi lần nâng cấp có thể thay đổi compiler compatibility, rule set/default severity, fingerprints/report schema, custom rule API, generated source handling, performance/memory, fix behavior và suppression interpretation.

Quy trình nâng cấp:
1. Đọc release notes và compatibility matrix.
2. Chạy PoC fixtures trên version mới.
3. So raw findings và rule IDs.
4. Kiểm tra custom rules/models.
5. Chạy JDK matrix.
6. Kiểm tra Gradle/Maven task graph.
7. Kiểm tra generated source và bytecode.
8. Chạy performance benchmark.
9. Cập nhật baseline/migration map có kiểm soát.
10. Rollout trong CI trước khi tăng gate.

Không nên nâng JDK và analyzer version cùng lúc nếu mục tiêu là xác định nguyên nhân thay đổi findings. Nếu cần nâng đồng thời, giữ một bước so sánh trung gian để cô lập biến.

## 38. Chẩn đoán lỗi tích hợp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần |
| --- | --- | --- |
| Plugin không tìm thấy | Plugin classpath/activation sai | Compiler invocation và dependency resolution |
| Lỗi module access | JDK/compiler internal API không tương thích | Stack trace, JDK và plugin versions |
| Không thấy generated source | Analyzer chạy trước generator hoặc include path sai | Task graph và generated source manifest |
| Không thấy bytecode finding | Sai output directory hoặc class-file version | Artifact list và analyzer log |
| IDE/CI khác nhau | Khác compiler, profile, JDK hoặc scope | Effective config ở hai nơi |
| Build chậm bất thường | Full scan, cache miss, parallelism hoặc report upload | Timing theo task/module |
| CI xanh nhưng report rỗng | Plugin bị skip, rule OFF hoặc scope trống | Raw logs, enabled rules, scan completion |
| Findings tăng sau upgrade | Rule/model/fingerprint thay đổi | Version diff và migration notes |
| Custom rule không chạy | Service registration/classloader/API mismatch | Plugin loading và rule discovery logs |
| Report trùng module | Path normalization hoặc module identity thiếu | Raw artifact URIs và module metadata |

Không chữa sai tầng:
- Plugin không nạp được: sửa integration, không suppress code.
- Generated source không được quét: sửa task ordering/scope.
- Rule không hiểu framework: bổ sung model hoặc checker.
- Finding sai: triage rule/model và tạo regression fixture.
- Build timeout: đo budget/scope và tối ưu theo bằng chứng.

## 39. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| Có plugin Gradle nghĩa là tích hợp build hoàn chỉnh | Cần kiểm tra task, lifecycle, source sets, cache và CI |
| Dự án dùng Java 17 nên mọi tool chỉ cần hỗ trợ Java 17 | Runtime JDK, compiler JDK, source level và target bytecode có thể khác |
| Tool parse được syntax mới nghĩa là javac plugin tương thích | Parser support và compiler plugin compatibility là hai điều khác nhau |
| Clean build luôn chạy full static analysis | Analyzer có task/cache/mode riêng |
| Generated code không do người viết nên có thể bỏ qua | Generated class vẫn có thể chạy trong production |
| Bytecode scan tự biết source generated ở đâu | Source mapping có thể thiếu hoặc không chính xác |
| Annotation processor path chứng minh tool là processor | Classpath placement không xác định bản chất extension mechanism |
| Custom rule API càng thấp cấp càng tốt | API nội bộ có thể tăng chi phí nâng JDK và bảo trì |
| Có SARIF là CI integration hoàn chỉnh | Cần kiểm tra fields, fingerprints, traces và baseline behavior |
| Autofix nhiều là tool tốt | Chất lượng semantics và validation quan trọng hơn số lượng fix |
| Điểm scorecard cao thì chắc chắn phù hợp | Hard constraints có thể làm tool không thể triển khai |
| Chỉ cần test một project nhỏ | Cần workload đại diện cho multi-module, generated và dependencies |
| Không có finding là không có lỗi | Có thể rule/scope/model thiếu hoặc analyzer không chạy |
| Nâng JDK và analyzer cùng lúc sẽ tiết kiệm thời gian | Khó cô lập nguyên nhân khi kết quả thay đổi |
| Một công cụ phải làm tất cả | Một tổ hợp có phân vai rõ có thể phù hợp hơn một tool đơn lẻ |

## 40. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Nhiều phiên bản Java

Gradle chạy trên JDK 21, toolchain compile bằng JDK 17 và target Java 17.

**Hỏi:** Khi đánh giá javac plugin, phải kiểm tra JDK nào?

**Đáp án:** Trước hết là compiler JDK thực sự chạy javac (ở đây là JDK 17), đồng thời kiểm tra runtime yêu cầu của plugin/build process. Không chỉ dựa vào JDK chạy Gradle daemon.

### Bài 2. Source level và runtime

Source release 17 nhưng ứng dụng chạy trên JDK 21.

**Hỏi:** Bytecode analyzer cần kiểm tra điều gì?

**Đáp án:** Class-file version thực tế, API/runtime assumptions và khả năng đọc bytecode được sinh; đồng thời xem analyzer có model đúng cho API JDK 21 mà ứng dụng sử dụng không.

### Bài 3. ECJ

Một tool yêu cầu `-Xplugin:ErrorProne`.

**Hỏi:** Có thể giả định nó hoạt động với ECJ không?

**Đáp án:** Không. Cần xác minh compiler support; có thể dùng source-analysis integration khác nếu tool cung cấp, nhưng phải kiểm tra coverage.

### Bài 4. Plugin Gradle tồn tại

Build có plugin analyzer nhưng report rỗng.

**Hỏi:** Kết luận nào hợp lý?

**Đáp án:** Chưa thể kết luận source sạch. Cần kiểm tra task graph, plugin activation, source scope, rule enablement, log và một fixture có finding kỳ vọng.

### Bài 5. Maven lifecycle

Plugin được khai báo trong `pluginManagement` nhưng không có execution hoặc invocation.

**Hỏi:** Có chắc analyzer chạy trong `mvn verify` không?

**Đáp án:** Không. `pluginManagement` quản lý cấu hình/version, không tự bảo đảm goal được thực thi.

### Bài 6. Generated production class

Generated DTO/client được đóng gói vào JAR production.

**Hỏi:** Có nên exclude toàn bộ generated code khỏi security rules?

**Đáp án:** Không. Có thể nới một số style rules, nhưng giữ coverage correctness/security phù hợp vì class vẫn chạy production.

### Bài 7. Annotation processor

Một dependency analyzer nằm trong `annotationProcessorPaths`.

**Hỏi:** Điều này chứng minh analyzer là JSR 269 processor?

**Đáp án:** Không. Phải đọc cơ chế tích hợp thực tế; vị trí classpath không xác định vai trò của artifact.

### Bài 8. Source và bytecode

Source scan bỏ qua generated source nhưng bytecode scan thấy generated class trong main output.

**Hỏi:** Có thể nói generated code được bao phủ không?

**Đáp án:** Chỉ trong phạm vi bytecode analyzer và các rule thực sự chạy trên artifact ấy. Phải ghi rõ loại coverage, không nói chung chung mọi source-level rule đều được áp dụng.

### Bài 9. Custom rule API

Custom checker dùng javac internal APIs và đang chạy trên JDK hiện tại.

**Hỏi:** Cần tính thêm chi phí nào?

**Đáp án:** Compatibility và porting khi nâng JDK/javac, test regression cho checker, module access và người chịu trách nhiệm bảo trì.

### Bài 10. Source/sink model

Một method tên `sanitize` được thêm vào model sanitizer.

**Hỏi:** Có thể mặc định nó bảo vệ SQL, HTML và shell cùng lúc?

**Đáp án:** Không. Sanitization phụ thuộc context/sink. Cần model đúng semantics và test các source-to-sink flows.

### Bài 11. Report SARIF

Tool xuất SARIF nhưng không có `codeFlows` cho finding taint.

**Hỏi:** Có thể giả định trace đã được xuất đầy đủ?

**Đáp án:** Không. Kiểm tra raw report và tài liệu producer; định dạng hỗ trợ field không có nghĩa tool luôn điền field đó.

### Bài 12. Scorecard

Tool A có tổng điểm cao nhưng không chạy được compiler bắt buộc của dự án.

**Đáp án:** Nếu compiler compatibility là hard constraint, tool A không đạt điều kiện triển khai dù tổng điểm cao.

### Bài 13. Build cache

Build thứ hai rất nhanh và không xuất report mới.

**Hỏi:** Có phải analyzer đã kiểm tra lại source?

**Đáp án:** Không thể kết luận. Task có thể up-to-date và tái sử dụng output. Cần xem task inputs/outputs và report được tạo/cập nhật ra sao.

### Bài 14. Test source

Test cố ý truyền null để xác minh exception, analyzer báo contract violation.

**Hỏi:** Có nên tắt mọi rule ở test?

**Đáp án:** Không. Xử lý expected diagnostic hẹp, vẫn giữ các rule về resource, secret và test reliability.

### Bài 15. Generated source ordering

Analyzer task chạy trước annotation processor/generator.

**Hỏi:** Vì sao có thể thiếu finding?

**Đáp án:** Source chưa tồn tại khi analyzer chạy. Cần điều chỉnh task dependency/order hoặc phân tích bytecode sau compile nếu phù hợp.

### Bài 16. Tool upgrade

Nâng analyzer làm rule ID và số finding thay đổi.

**Hỏi:** Cần làm gì trước khi tăng quality gate?

**Đáp án:** Đọc migration notes, so raw findings, kiểm tra rule mapping/severity, custom rules, fingerprints và chạy fixture regression.

### Bài 17. Autofix

Một tool có nhiều quick fixes nhưng không kiểm tra preconditions.

**Hỏi:** Đây có phải extensibility tốt?

**Đáp án:** Chưa chắc. Cần đánh giá semantics, edit safety, stale source handling, tests và validation, không chỉ số lượng code actions.

### Bài 18. Multi-module

Hai module có file `UserService.java` cùng đường dẫn tương đối.

**Hỏi:** Report aggregator cần giữ thuộc tính nào?

**Đáp án:** Module/artifact identity và URI chuẩn hóa để không gộp hai file khác nhau.

### Bài 19. Incremental analysis

Một callee đổi nullness nhưng caller không đổi, report incremental không cập nhật.

**Hỏi:** Cần đánh giá năng lực nào?

**Đáp án:** Dependency tracking và invalidation liên phương thức, không chỉ incremental compilation.

### Bài 20. Chọn tổ hợp công cụ

Một tool source mạnh nhưng không scan dependency bytecode; một tool khác scan JAR nhưng không có custom taint model.

**Hỏi:** Có bắt buộc chọn duy nhất một tool?

**Đáp án:** Không. Có thể kết hợp các tool theo vai trò nếu report, ownership, deduplication, versioning và chi phí vận hành được quản lý.

## 41. Mẫu quyết định lựa chọn

~~~text
Project requirements:
  Java/JDK matrix:
  Compiler(s):
  Build tool(s):
  Modules/source sets:
  Generated source/artifacts:
  Required bug/security categories:
  Source vs bytecode coverage:
  CI constraints:
  Data residency/security constraints:
  Custom rules/models required:
  Performance budget:

Tool candidate:
  Supported JDK/compiler:
  Gradle/Maven integration:
  Generated code handling:
  Dependency/bytecode support:
  Custom rule/model API:
  Report formats and CI gate:
  IDE workflow:
  Upgrade/maintenance policy:
  PoC evidence:
  Known gaps:
  Estimated operational cost:

Decision:
  Hard constraints passed:
  Required capabilities passed:
  Accepted limitations:
  Complementary tools:
  Owners:
  Upgrade and regression plan:
~~~

Mẫu này là **khung ghi quyết định**. Mỗi kết luận quan trọng nên gắn với evidence: log build, fixture output, version matrix, raw report hoặc benchmark.

## 42. Ghi nhớ

Đánh giá một công cụ phân tích tĩnh Java cần nhìn **cả năng lực phát hiện và khả năng vận hành**. Tích hợp Gradle/Maven, tương thích JDK/compiler, xử lý generated source/bytecode, quản lý main/test, xuất report và mở rộng rule/model là những yếu tố ảnh hưởng trực tiếp tới coverage và độ tin cậy của CI.

Một lựa chọn tốt bắt đầu bằng yêu cầu rõ ràng, xác định hard constraints, rồi kiểm chứng bằng **PoC có fixture dương tính/âm tính, ma trận JDK, build task thực tế, generated code, custom rule và raw report**. Cần tách source analysis khỏi bytecode analysis, compiler plugin khỏi annotation processor, build cache khỏi analyzer cache và finding khỏi quality gate.

Khi so sánh các công cụ, hãy hỏi: **“Nó chạy trên đúng JDK/compiler và build của chúng ta không; nó quét đúng mã sẽ được triển khai không; nhóm có thể mở rộng và duy trì rule/model không; và có bằng chứng nào xác nhận điều đó?”**. Một scorecard có trọng số chỉ hữu ích khi đi kèm bằng chứng và các điều kiện bắt buộc. Mục tiêu là chọn được tổ hợp công cụ giúp phát hiện lỗi, rủi ro bảo mật và hồi quy một cách bền vững trong IDE, build và CI.
