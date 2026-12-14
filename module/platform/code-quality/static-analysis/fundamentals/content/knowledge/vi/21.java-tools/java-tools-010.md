# Đối chiếu khả năng, phiên bản và giới hạn trước khi áp dụng thực tế

> **Phạm vi:** Bài thuộc chương **Công cụ Java**, mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tìm hiểu nguyên lý phân tích tĩnh Java từ source và bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, phân biệt false positive và tích hợp công cụ vào IDE, build, CI. Chủ đề của bài là **xác minh một công cụ có thật sự phù hợp với thuộc tính, phiên bản Java và môi trường triển khai của dự án hay không trước khi áp dụng rộng rãi**.

Một lời quảng bá như “hỗ trợ Java”, “phát hiện SQL injection”, “quét liên phương thức”, hay “tích hợp Gradle” **chưa đủ để quyết định dùng công cụ trong production**. Người phụ trách cần biết **phiên bản nào**, **rule nào**, **đầu vào nào**, **những thư viện nào**, **khi thiếu thông tin công cụ hành xử ra sao** và **có kiểm chứng được trên codebase thực tế không**.

**Nguyên tắc xuyên suốt:** Không chọn công cụ vì tên sản phẩm; không phủ nhận công cụ vì một ví dụ bị bỏ sót; hãy đối chiếu **tuyên bố cụ thể, điều kiện đi kèm và bằng chứng thử nghiệm** trên đúng artifact.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập **ma trận yêu cầu–khả năng–phiên bản–giới hạn** cho một hoặc nhiều công cụ phân tích Java.
2. Phân biệt các lớp phiên bản: **JDK chạy công cụ**, **Java source level**, **JVM classfile target**, **JDK chạy ứng dụng**, **plugin**, **analysis engine**, **rule pack**, **library model** và **CI integration**.
3. Kiểm tra đầu vào thật của analyzer: source AST, compiler symbols, `.class`/JAR, dependency graph, source mapping và metadata.
4. Đánh giá năng lực theo từng **rule/property**: style, bug pattern, nullness, resource lifecycle, taint, bảo mật, concurrency và dependency risk.
5. Nhận diện giới hạn liên quan đến classpath, thư viện, generated code, reflection, virtual dispatch, ngoại lệ, heap/alias, giới hạn call depth và timeout.
6. Xây bộ **pilot có trường hợp dương tính, âm tính, liên phương thức và phiên bản không hỗ trợ**, ghi TP/FP/FN và trạng thái incomplete.
7. Thiết kế phương án tích hợp IDE, Maven/Gradle, PR CI, full scan và release gate với phiên bản được cố định và dữ liệu đủ truy nguyên.
8. Đưa ra quyết định triển khai, bổ sung kiểm soát hoặc không áp dụng dựa trên bằng chứng và rủi ro còn lại.

## 2. Một quyết định áp dụng công cụ gồm bốn trục

Có thể mô tả một phép lựa chọn bằng bộ bốn:

```text
Requirement  ×  Analyzer capability  ×  Supported environment  ×  Evidence
    |                 |                         |                    |
 Cần chứng minh   Rule làm được gì?         Nó chạy với bản nào?  Pilot có đạt?
```

Một tool có thể cài thành công nhưng **không phát hiện được lỗi mong muốn**. Một rule có thể hữu ích nhưng **không chạy được trên bytecode mới**. Một engine có thể hỗ trợ Java nhưng **không phân tích đầy đủ thư viện hoặc framework đang sử dụng**.

### 2.1. Ma trận quyết định sơ bộ

| Trục | Câu hỏi xác minh | Bằng chứng thích hợp |
| --- | --- | --- |
| **Thuộc tính** | Cần phát hiện vi phạm gì? | Rule/spec, ví dụ bug thật, acceptance criteria |
| **Đầu vào** | Có source, class, JAR, build graph hay SBOM? | Build outputs, file types, scanner input declaration |
| **Phiên bản** | Version JDK, classfile, engine, plugin, rules, models? | Compatibility matrix, release notes, khóa dependencies |
| **Ngữ nghĩa** | Có theo CFG, exceptions, alias, call graph, taint? | Rule documentation, traces, bộ test kiểm chứng |
| **Bối cảnh** | Có resolver cho dependencies, framework, generated code? | Complete classpath, logs, source/sink models |
| **Giới hạn** | Khi gặp unknown/timeout/unsupported thì sao? | Log trạng thái, cấu hình budget, tài liệu |
| **Vận hành** | IDE/build/CI có thể tạo kết quả lặp lại? | Pilot pipeline, artifact hashes, reports |
| **Rủi ro** | Lỗi nào còn có thể bị bỏ sót? | FN cases, exclusions, monitoring, controls bù trừ |

**Không chọn bằng một điểm số tổng duy nhất** trước khi xác định các yêu cầu bắt buộc. Một tool chạy nhanh và nhiều rule nhưng không hỗ trợ classfile đang dùng có thể không đáp ứng mục tiêu, dù điểm “tiện dụng” cao.

## 3. Tách thuộc tính cần kiểm tra khỏi tên sản phẩm

Mỗi nhóm vấn đề đòi hỏi một loại bằng chứng khác nhau:

| Nhu cầu | Loại phân tích thường cần | Ví dụ về thông tin phải kiểm chứng |
| --- | --- | --- |
| Style/naming/import | Token/source AST | Quy tắc phù hợp coding standard |
| Bug patterns | Source semantics hoặc bytecode/CFG | Các mẫu cụ thể và điều kiện phát hiện |
| Nullability | Flow + type/annotation contracts | Guard, unboxing, return null, alias |
| Resource leak | State machine/CFG + exception flows | Ai sở hữu stream/connection, đóng khi throw |
| Taint/SQL/XSS | Source→propagation→sink | Interprocedural, library models, sanitizer contexts |
| Authorization nghiệp vụ | Domain/API contracts và security review | Principal, tenant, object ownership, policy |
| Concurrency | Heap/thread/happens-before hoặc quy tắc chuyên biệt | Đa luồng được mô hình tới đâu |
| Dependency risk | SCA/SBOM và advisories | Thành phần/version thực đóng gói, advisory coverage |
| API contract | Kiểu, annotation, pre/postconditions | Caller/callee, package and dependency versions |

SAST **không thay thế tự động** authorization review, unit test, integration test hay SCA. Không phải một rule phát hiện SQL injection có thể suy ra quyền tenant đúng.

### 3.1. Ví dụ tiêu chí kiểm chứng thay vì mục tiêu mơ hồ

**Mục tiêu mơ hồ:**

> “Dùng công cụ bảo mật Java tốt nhất.”

**Mục tiêu kiểm chứng được:**

> “Với bản Java/JDK đang dùng và classpath đầy đủ, công cụ phải theo được dữ liệu từ HTTP request qua ít nhất hai phương thức, một object field và helper repository tới API thực thi SQL động; phân biệt trường hợp nối chuỗi nguy hiểm với trường hợp bind parameter; mọi đường bị bỏ qua do giới hạn phải có dấu hiệu incomplete hoặc được ghi trong hạn chế.”

Mục tiêu sau vẫn không bảo đảm tool sẽ bắt **mọi** SQL injection, nhưng đủ rõ để thiết kế pilot.

## 4. Ba kiểu đầu vào Java và những gì chúng không có

### 4.1. Phân tích mã nguồn

Đầu vào chủ yếu `.java`; có thể dùng token/AST và thông tin symbol/type nếu tool tích hợp compiler.

**Thường phù hợp:** style, code smells, quy tắc cú pháp, nullness contracts, nhiều phép kiểm tra security hoặc dataflow nếu có đủ ngữ nghĩa.

**Cần xác minh:** parser hỗ trợ source level nào? Có cần classpath? Có hiểu type binding, annotations, generated source và overload không? Có nhận code được sinh trong bước annotation processing không?

### 4.2. Phân tích bytecode

Đầu vào chủ yếu `.class`/JAR và dependencies; có thể dựng CFG từ opcode, exception table, descriptors, method references.

**Thường phù hợp:** một số bug patterns, misuse API, phân tích nullness/CFG, resource lifecycle theo rule được triển khai.

**Cần xác minh:** classfile major version, support cho invokedynamic, exception handling, multi-release JAR, source line mapping và classpath. Bytecode analyzer không tự nhìn thấy mọi quy tắc style dựa trên comment hay formatting của source.

### 4.3. Phân tích dependency metadata

Đầu vào như dependency graph, lockfile, SBOM hoặc JAR metadata, đối chiếu advisory/license/policy.

**Thường phù hợp:** lỗ hổng phụ thuộc đã được công bố hoặc chính sách thành phần.

**Không thể tự suy:** một dependency có advisory đồng nghĩa ứng dụng chắc chắn khai thác được; hoặc scanner source/bytecode không báo issue thì dependency sạch. Đây là hai loại bằng chứng bổ sung.

### 4.4. Hybrid không mặc định “bao phủ tất cả”

Một sản phẩm có thể có parser source, bytecode engine, các rule theo AST, dataflow và dashboard. Cần hỏi:

- Rule đang dùng chạy trên representation nào?
- Những module/classfile nào thực sự được cung cấp?
- Có quy tắc chỉ bật ở edition/profile khác không?
- Không có finding là **không gặp vấn đề**, **rule bị tắt**, hay **đầu vào không được hỗ trợ**?

## 5. Mô hình nhiều phiên bản: đừng gom tất cả thành “Java version”

Một dự án có thể có:

```text
JDK để chạy Maven/Gradle
  ≠ JDK toolchain để compile ứng dụng
  ≠ --release target của javac
  ≠ JVM chạy ứng dụng production
  ≠ JVM cần để khởi động analyzer/plugin
  ≠ phiên bản bytecode mà analyzer đọc được
```

Các phiên bản **có quan hệ nhưng không đồng nhất**. Bên cạnh đó là version của analyzer, plugin, rule pack và library models.

### 5.1. Bảng kiểm nhiều lớp phiên bản

| Lớp phiên bản | Cần kiểm chứng | Nếu sai thì có thể xảy ra |
| --- | --- | --- |
| Source language level | Java syntax được parser/`javac` hỗ trợ | Parser error hoặc bỏ qua cú pháp |
| Compiler/JDK toolchain | JDK vendor/version, flags, processors | Bytecode khác, API lookup khác |
| Target bytecode | Classfile major version và `--release` | Analyzer/JVM không đọc hoặc nạp được |
| JDK chạy build | Maven/Gradle và plugin hoạt động với JDK nào | Plugin khởi tạo lỗi, task không chạy |
| JDK chạy analyzer | Runtime tối thiểu của engine/CLI/server | Scanner không khởi động |
| JDK chạy production | JVM, class loading và library API thực | Hành vi/runtime APIs khác môi trường scan |
| Analyzer engine | Phiên bản phân tích, bug fixes, supported syntax | False negative, false positive hoặc lỗi parser |
| Rule pack/profile | Quy tắc nào tồn tại/bật/tắt | Không phát hiện thuộc tính dù tool chạy được |
| Library/source/sink models | Framework/API phiên bản nào được mô hình | Đứt taint trace, sai null/ownership |
| Maven/Gradle/IDE plugin | Wrapper/giao tiếp engine, build versions | Không chạy scan hoặc sai input |
| CI runner/container | OS, env, cache, quyền, Java runtime | Kết quả không tái hiện, scan không hoàn tất |
| Report schema/API | SARIF/XML/JSON và server API version | Kết quả mất trường hoặc import lỗi |

**Chú ý:** Một plugin Maven hoặc Gradle có thể **đóng gói một engine**, gọi một engine khác hoặc tải các rule pack riêng. Không nên coi phiên bản plugin chính là phiên bản engine trừ khi tài liệu xác nhận.

### 5.2. Ví dụ kiểm tra toolchain

Các lệnh sau là **minh họa để chạy trên môi trường dự án phù hợp**, không được thực thi trong quá trình soạn bài:

```text
java -version
javac -version
mvn -version
./gradlew -version          # Unix-like shell
gradlew.bat -version        # Windows
```

`java -version` phản ánh executable được tìm thấy trong môi trường gọi lệnh. Nó không tự chứng minh Gradle đã dùng cùng JDK để compile, bởi project có thể cấu hình **Java Toolchains**. Cũng không chứng minh JVM production giống local.

### 5.3. Kiểm tra classfile đang được phân tích

Ví dụ:

```text
javap -verbose -classpath target/classes com.example.OrderService
```

Output có thể hiển thị `major version` và thông tin classfile. Để xem instruction:

```text
javap -c -p -classpath target/classes com.example.OrderService
```

Nếu scanner báo “unsupported class version”, việc parser không đọc được class có thể khiến rule không chạy trên phần đó. **Không có finding không đồng nghĩa an toàn**.

### 5.4. Vai trò của `--release`

Với những JDK hỗ trợ tùy chọn này, `javac --release N` ràng buộc source syntax, target classfile và tập platform APIs theo release N trong phạm vi được compiler hỗ trợ.

Chỉ đặt `-target N` khi dùng JDK mới hơn **không mặc định** bảo đảm mọi API được dùng đều tồn tại ở Java runtime mục tiêu. Đây là lý do compatibility test phải phân biệt **syntax, bytecode và library API**.

## 6. Những nhóm công cụ thường được đem ra so sánh

Bảng dưới mô tả **định hướng sản phẩm phổ biến**, không phải ma trận hỗ trợ phiên bản hiện hành. **Phải xác nhận mọi khả năng qua tài liệu của đúng phiên bản và rule thực tế trước khi quyết định.**

| Công cụ/nhóm | Hướng phân tích thường gặp | Đầu vào/môi trường cần kiểm tra | Điều không nên tự suy |
| --- | --- | --- | --- |
| **Checkstyle** | Style/convention trong source | Java source, cấu hình checks, parser | Không bảo đảm phát hiện mọi runtime bug |
| **PMD** | Source AST, code smells và các rule Java | Language level, ruleset, type resolution khi cần | Mọi rule PMD đều có dataflow toàn chương trình |
| **SpotBugs** | Bug patterns trên bytecode JVM | Class/JAR, classpath, detector version | Có source hay phát hiện mọi lỗ hổng bảo mật |
| **Error Prone** | Bug checks gắn với quá trình biên dịch Java | `javac`, compiler integration, JDK/build | Chạy được chỉ từ JAR khi không có source |
| **NullAway** | Nullness checking dựa vào compiler/annotations | Source, annotation policy, compiler/plugin support | `@NonNull` tự kiểm tra runtime |
| **Checker Framework** | Type qualifiers và pluggable type checking | Source/compile integration, checker, JDK | Mọi checker có cùng mục tiêu và annotation |
| **SonarQube/Sonar analyzers** | Tập rule, phân tích và quality gate tùy sản phẩm | Server/CLI/plugin, language analyzers, profile | Gate xanh là mọi bug Java đã biến mất |
| **CodeQL** | Truy vấn trên cơ sở dữ liệu code được trích xuất | Java extraction, build, query pack, models | Mọi query taint đều dùng cùng source/sink |
| **Semgrep** | Pattern và các chế độ phân tích rule/dataflow | Parser, rule semantics, product/edition | Một match cấu trúc là exploit đã được chứng minh |
| **SCA tools** | Thành phần và known advisories | Artifact/SBOM/dependency graph, advisory DB | Phân tích trực tiếp mọi luồng Java như SAST |

### 6.1. Điều gì nên có trong hồ sơ so sánh?

Với **mỗi công cụ** định pilot, cần ghi:

```text
Product and edition:
Exact analyzer/engine version:
Rule ID, rule pack and configuration:
Plugin/CLI version:
Required runtime/JDK:
Supported Java source and classfile versions:
Input: source / compiler AST / .class / JAR / build extraction / SBOM:
Required dependencies, classpath and models:
Relevant libraries/framework versions:
Output formats and CI integration:
Limits and timeout behavior:
Documented unsupported cases:
Date checked + official source/version:
Pilot evidence (TP, FP, FN, incomplete, time, memory):
```

Không cần điền mọi trường cho một style checker đơn giản, nhưng mọi **ràng buộc ảnh hưởng kết luận** phải được ghi rõ.

### 6.2. Tránh lời khuyên cứng về một con số version

Ví dụ “hỗ trợ Java 21” có thể nói về:

- Parser chấp nhận ngữ pháp Java 21;
- Engine đọc classfile tạo cho Java 21;
- Plugin có thể **chạy trên JDK 21**;
- Rule pack đã hiểu một số semantics mới;
- JDK 21 là **bản tối thiểu** để chạy scanner.

Năm ý nghĩa này không tương đương. Một ứng dụng có thể build bằng JDK mới nhưng target bytecode cũ; hoặc engine cần JDK mới để chạy nhưng vẫn chỉ phân tích một tập classfile nhỏ hơn. Hãy yêu cầu **compatibility matrix đúng sản phẩm, đúng phiên bản và đúng chức năng**.

## 7. Nguồn xác minh: xếp hạng bằng chứng

Một review không nên chỉ dựa trên bài quảng bá hoặc blog cũ. Nên thu thập theo thứ tự ưu tiên:

1. **Tài liệu chính thức theo version** cho cấu hình, Java support, rule ID, unsupported cases.
2. **Release notes/changelog** xác nhận khi nào một lỗi parser, integration hoặc model được sửa.
3. **Rule documentation** nêu predicate phát hiện, exceptions và remediation.
4. **Compatibility matrix** cho engine, plugin, JDK, Maven/Gradle, IDE và OS.
5. **Issue tracker/changelog liên quan** để biết giới hạn chưa được xử lý; phân biệt issue mở với hành vi đã xác nhận.
6. **Pilot trên artifact riêng của dự án** với cùng versions và config định triển khai.
7. **Bằng chứng phụ** như blog, hội thảo, thảo luận cộng đồng; hữu ích để đặt giả thuyết nhưng không thay thế docs và thử nghiệm.

### 7.1. Đọc tài liệu bằng một bộ câu hỏi lặp lại

Với mỗi tuyên bố “có hỗ trợ”:

- **Đối tượng nào?** Source, bytecode, JAR, rule, framework hay UI?
- **Từ bản nào?** Tên version tối thiểu hoặc nhánh release?
- **Giới hạn nào?** Reflection, native, dynamic dispatch, code sinh, path budget?
- **Khi chưa hỗ trợ thì sao?** Parse error, skip, unknown hay không báo?
- **Có khác theo edition/license hoặc profile không?**
- **Tài liệu còn áp dụng cho bản đang triển khai không?**

Một tính năng tồn tại trong roadmap hoặc bản mới nhất **không chứng minh** phiên bản đang khóa trong CI đã có tính năng đó.

### 7.2. Ví dụ ghi nhận một bằng chứng

```text
Claim: rule follows taint through JDBC wrapper
Evidence type: official rule/model documentation + local test
Version: analyzer X.Y, pack P.Q, Java target N
Source: <URL / document version>
Supported boundary: wrapper call when implementation is in analyzed classpath
Limitations: unmodeled reflection is unknown
Test: tainted input -> wrapper -> Statement.executeQuery
Observed: finding with trace; safe bind case not reported
Reviewer/date: <fill actual>
```

Giữ **tuyên bố**, **nguồn**, **phiên bản** và **thử nghiệm** cùng nhau để khi nâng cấp có thể xác minh lại.

## 8. Từ “hỗ trợ” tới “có bằng chứng hoạt động”

Một tính năng cần được kiểm tra ở ba mức:

| Mức | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Cài/chạy được** | Engine/plugin khởi động và pipeline chạy? | Version output, exit status, logs |
| **Phân tích đúng đầu vào** | Scanner đọc đúng source/class và resolve dependencies? | File/module counts, classpath, generated code, skips |
| **Phát hiện thuộc tính cần tìm** | Rule phân biệt được trường hợp lỗi thật và an toàn? | Positive/negative tests, trace, TP/FP/FN |

**Chỉ cài thành công không phải bằng chứng detector hoạt động.** Ngay cả khi scan không lỗi, có thể rule chưa bật, scan sai thư mục hoặc tool chưa có model của framework.

### 8.1. Quy trình ba lần chạy tối thiểu

1. **Smoke test:** scanner chạy, báo version, nhận đúng module, xuất report.
2. **Positive test:** code có lỗi thật thuộc rule; kỳ vọng tìm được hoặc giải thích được trạng thái unknown.
3. **Negative test:** code không vi phạm thuộc tính; kỳ vọng không báo hoặc hiểu nguyên nhân cảnh báo dư.

Sau đó mở rộng sang **call chain**, **alias/heap**, **đường ngoại lệ**, **dependency**, và **giới hạn phiên bản**.

## 9. Pilot 1: Null dereference, đúng guard và lỗi thật

Ví dụ Java tối giản:

```java
final class NullPilot {
    static int unsafe(String value, boolean reset) {
        if (value == null) {
            return 0;
        }
        if (reset) {
            value = null;
        }
        return value.length();
    }

    static int safe(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

### 9.1. Tạo witness cho trường hợp lỗi

Lời gọi:

```java
NullPilot.unsafe("hello", true);
```

Đường thực thi:

```text
value != null
-> vượt guard đầu
-> reset == true
-> value = null
-> value.length()
-> NullPointerException
```

Đây là **positive case** của rule null dereference. Một scanner không báo có thể do rule tắt, parser/classpath lỗi, thiếu sensitivity, giới hạn phân tích hoặc bug của detector. Không nên kết luận ngay “sản phẩm không phát hiện NPE” trước khi xác nhận đầu vào và cấu hình.

### 9.2. Negative case

Ở `safe`, nếu `value==null` thì return trước dereference; nếu đi tới `length()` thì `value!=null`. Cảnh báo tại đây có thể là false positive của rule/mô hình (giả sử đúng source/bytecode và không có side effect khác).

### 9.3. Điều cần ghi trong pilot

```text
Case: NULL-1
Property: possible NullPointerException at String.length()
Expected: unsafe -> finding, safe -> no finding
Input: source or bytecode? exact artifact:
Analyzer/rule version:
Actual result:
Source line / bytecode mapping:
Reason for discrepancy:
Status: TP / FP / FN / inconclusive
```

**Không dùng mỗi số lượng finding.** Một rule báo 2 issue nhưng không trỏ đúng vị trí lỗi và không có trace có thể gây chi phí triage khác rule báo một issue chính xác.

## 10. Pilot 2: Taint xuyên phương thức và SQL sink

Giả sử đầu vào từ một request chưa tin cậy được chuyển qua helper:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPilot {
    static String buildQuery(String userInput) {
        return "SELECT id FROM users WHERE name = '" + userInput + "'";
    }

    static void unsafe(Connection connection, String nameFromHttp)
            throws SQLException {
        String sql = buildQuery(nameFromHttp);
        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getInt(1));
            }
        }
    }
}
```

**Quan trọng:** Một taint checker không thể tự biết `nameFromHttp` là nguồn HTTP chỉ qua tên biến, trừ khi rule/config/test harness đánh dấu nó là source hoặc caller thật sự dùng API HTTP nguồn. Pilot phải cung cấp **source đã được định nghĩa**.

### 10.1. Positive case có đủ source

Có thể dùng một phương thức adapter dùng Servlet API (cần dependency tương ứng):

```java
static void handleRequest(
        jakarta.servlet.http.HttpServletRequest request,
        java.sql.Connection connection)
        throws java.sql.SQLException {
    String name = request.getParameter("name");
    SqlPilot.unsafe(connection, name);
}
```

Taint trace mong đợi:

```text
HttpServletRequest.getParameter  [source]
-> name
-> SqlPilot.unsafe(name)
-> SqlPilot.buildQuery(userInput)
-> string concatenation
-> Statement.executeQuery(sql)  [sink]
```

Nếu rule hoặc edition đang pilot không mô hình hóa Servlet source/JDBC sink, việc thiếu báo cáo chưa thể quy cho độ nhạy liên phương thức. Có thể **thiếu source/sink model**, một khuyết điểm khác.

### 10.2. Negative case dùng bind parameter

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeSqlPilot {
    static void safe(Connection connection, String nameFromHttp)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, nameFromHttp);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getInt(1));
                }
            }
        }
    }
}
```

`nameFromHttp` vẫn untrusted; nhưng là **giá trị bind** chứ không được nối thành cú pháp SQL. Trong phạm vi SQL injection của điều kiện giá trị, analyzer nên phân biệt đường này với `Statement.executeQuery(sql)` chứa chuỗi nối trực tiếp.

**Giới hạn của kết luận:** PreparedStatement không tự chứng minh authorization, tenant isolation hay business rules; nó cũng không cho phép placeholder thay tên bảng/cột theo cách dùng cho value.

### 10.3. Pilot mở rộng với framework thật

Nếu dự án dùng repository wrapper, ORM, generated mapper hoặc reactive API:

- Dùng **chính API thật** của dự án trong positive/negative tests;
- Xác định wrapper có summary hoặc bytecode được phân tích;
- Kiểm tra dữ liệu qua object field, collection, callback;
- Ghi rõ unsupported APIs và khả năng đưa model tùy chỉnh;
- Không xem kết quả JDBC thuần là bằng chứng mọi wrapper/framework đều được hỗ trợ.

## 11. Pilot 3: Resource lifecycle và đường ngoại lệ

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePilot {
    static String unsafe(Path file) throws IOException {
        BufferedReader reader = Files.newBufferedReader(file);
        return reader.readLine();
    }

    static String safe(Path file) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(file)) {
            return reader.readLine();
        }
    }
}
```

Trong `unsafe`, resource được tạo nhưng không đóng trong phương thức và không chuyển ownership cho caller. Với quy ước sở hữu này, đường thành công hoặc `readLine()` ném ngoại lệ có thể để resource không được đóng.

Trong `safe`, try-with-resources đóng reader cả khi rời khối bình thường và khi thoát bởi ngoại lệ (theo semantics Java, ngoại lệ đóng có thể được suppressed). Công cụ phát hiện resource leak cần mô hình:

- Factory tạo resource;
- Trạng thái resource mở/đóng;
- Normal và exceptional exits;
- Quyền sở hữu tài nguyên;
- Thư viện có `AutoCloseable`/`Closeable`.

### 11.1. Tránh tự chữa finding sai hợp đồng

```java
static String firstLine(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
}
```

Nếu hợp đồng nói caller sở hữu `borrowed`, callee **không được đóng** reader. Một rule đòi close ngay trong callee có thể hiểu sai ownership; pilot phải có trường hợp này để nhận diện false positive/policy mismatch.

## 12. Pilot 4: False positive do mất tương quan đường đi

```java
final class BranchPilot {
    static int safe(boolean enabled) {
        String value = null;
        if (enabled) {
            value = "ok";
        }
        if (enabled) {
            return value.length();
        }
        return 0;
    }

    static int unsafe(boolean enabled) {
        String value = null;
        if (enabled) {
            value = "ok";
        }
        return value.length();
    }
}
```

Với `safe`, điều kiện `enabled` không đổi giữa hai `if`. Mọi đường tới `value.length()` đều có `value=="ok"`; báo NPE tại đó là false positive theo chương trình này.

Với `unsafe(false)`, `value==null` và NPE có thật.

Một phân tích path-insensitive có thể gộp `value∈{null,non-null}` trước `if` thứ hai và cảnh báo dư cho `safe`. Sự khác nhau giữa hai case cho phép đánh giá:

- Rule chỉ tìm pattern cục bộ hay có CFG?
- Giữ path condition được bao nhiêu?
- Có witness thực tế hay chỉ trạng thái “may”?
- Có giải thích được nguyên nhân FP để reviewer quyết định không?

### 12.1. Không đòi sự hoàn hảo không thực tế

Không có nghĩa mọi công cụ phải không có FP trong mọi chương trình Java. Một công cụ bảo thủ có thể chấp nhận cảnh báo dư để không bỏ sót lỗi. Điều cần đánh giá là **FP rate, chi phí triage, phạm vi bảo đảm và khả năng xử lý bằng model/guard/suppression hẹp**, chứ không dùng một case khó để kết luận công cụ vô dụng.

## 13. Pilot 5: Bytecode mới, generated code và scan bất toàn

### 13.1. Cùng mã nhưng hai nguồn đầu vào

Giả sử source có null guard nhưng `target/classes` vẫn được build từ phiên bản cũ thiếu guard. Scanner bytecode báo NPE; IDE hiển thị source đã sửa và không thấy đường lỗi.

Đây có thể là **source–bytecode mismatch**. Trước khi gắn nhãn FP:

1. Xác định Git commit và trạng thái working tree;
2. Xác nhận scanner đọc đúng class/JAR;
3. Dùng `javap` xem bytecode có guard không;
4. Build lại trong workspace kiểm soát nếu cần;
5. Đối chiếu artifact hash giữa scan và release.

Một cảnh báo đúng trên binary cũ **không thành false positive** vì source mới đã thay đổi.

### 13.2. Generated code và annotation processing

Công cụ source có thể không thấy phần source/class được generator tạo nếu build hoặc extractor không chạy đúng; ngược lại, bytecode checker có thể thấy những synthetic methods không có source line dễ đọc.

Pilot cần đưa ra câu hỏi:

- Generated classes có được compile vào artifact thực không?
- Scanner có quét chúng hoặc dùng làm context không?
- Rule có chỉ ẩn report trên code sinh hay bỏ cả dataflow?
- Có thể truy ngược finding về generator/model source không?

Không loại generated code khỏi **mọi security rule** chỉ vì nhiều style warnings.

### 13.3. Unsupported classfile phải được báo thành giới hạn

Nếu analyzer không đọc classfile sinh ra từ target JDK đang dùng, kết quả phải được ghi rõ là **không bao phủ phần đó**. Không được tính “0 finding từ class bị skip” là true negative.

Giới hạn này đặc biệt quan trọng khi nâng JDK trước khi nâng analyzer/plugin.


## 14. Ma trận tương thích cần xây trước khi cài vào dự án

Tài liệu có thể nói “hỗ trợ Java” nhưng một dự án thật thường có nhiều biến thể:

```text
Module A: Java 17, Maven, Spring framework
Module B: Java 21, Gradle, bytecode enhancer
Library C: Java 11 target, chỉ phân phối JAR
CI runner: một JDK riêng để khởi động scanner
Production: một hoặc nhiều JVM/class loader
```

Một ma trận cần điền bằng **giá trị đã kiểm chứng**, không chỉ liệt kê các tên nền tảng.

### 14.1. Ví dụ mẫu ma trận trước pilot

| Thành phần | Source/target | Build hoặc runtime | Điều phải xác minh |
| --- | --- | --- | --- |
| `web-api` | Java source + classfile target dự kiến | Maven | Parser hiểu source level; dependency Servlet/Spring được resolve |
| `domain-core` | Java source, annotations | Gradle | Type checker dùng đúng JDK/toolchain; annotation contracts |
| `data-access` | Java bytecode + JAR | JDBC dependencies | Resource/taint rules và JDBC model |
| `generated-mapper` | Source/class sinh từ processor | Annotation processing | Bước sinh chạy trước scan; không bỏ khỏi call graph |
| `third-party.jar` | Bytecode không có source | Runtime classpath | Scanner có đọc bản JAR và classfile tương ứng không? |
| `analysis-cli` | Không thuộc app | Scanner runtime | CLI cần JDK/OS/architecture nào? |
| `CI-report` | SARIF/XML/JSON theo công cụ | CI platform | Schema, import, exit code, partial scan |
| `production` | Final JAR/image | JVM và class loaders | Artifact được scan có trùng bản deploy? |

Đây là bảng **mô tả việc cần kiểm tra**, không phải tuyên bố một engine cụ thể hỗ trợ hết các ô.

### 14.2. Ma trận theo rule còn quan trọng hơn

Với một sản phẩm hỗ trợ ngôn ngữ Java, khả năng có thể khác nhau ở từng rule:

| Rule giả định | Cần khả năng gì | Test dương tính | Test âm tính |
| --- | --- | --- | --- |
| `JAVA_NULL` | CFG, null state, exceptions | Gán lại null rồi dereference | Guard loại trừ null |
| `JAVA_DIV0` | Arithmetic semantics, path | Có mẫu số 0 trên đường khả thi | Hai nhánh mẫu số ±1 không bao giờ 0 |
| `JAVA_RESOURCE` | Ownership, normal/exceptional flow | Tạo reader nhưng không đóng | Try-with-resources |
| `JAVA_SQL_TAINT` | HTTP source, propagation, JDBC sink | Nối user input vào SQL text | `PreparedStatement` bind value |
| `JAVA_SECRET_LOG` | Secret source, logging sink | Log token nhạy cảm | Không log secret/redaction đúng |
| `JAVA_STYLE` | Source AST | Vi phạm quy ước naming | Tên đúng chuẩn |

Một bản “hỗ trợ Java X” có thể đủ cho rule style nhưng chưa đủ cho một rule taint yêu cầu thư viện/framework model phiên bản mới.

## 15. Môi trường build là một phần của thử nghiệm

### 15.1. Maven: plugin có chạy trong lifecycle không?

Một dự án dùng Maven có thể chạy:

```text
mvn clean verify
```

Nhưng lệnh này **không tự động chạy mọi static analyzer có tên trong một bài hướng dẫn**. Chỉ những plugin/goals/executions được cấu hình hoặc được gọi tường minh mới chạy.

Cần xác nhận:

1. Plugin được gắn vào phase nào hoặc chạy bằng goal riêng?
2. Scanner đọc `target/classes`, source hay final JAR?
3. `compile`/`test-compile` xảy ra trước scan cần bytecode chưa?
4. Có profile Maven bật/tắt scan theo môi trường không?
5. Module aggregator và child modules có đều được xử lý không?
6. Cấu hình có truyền classpath, dependencies và annotations không?
7. Exit code khi lỗi analyzer khác exit code khi tìm thấy finding?
8. Report có được xuất thành artifact để kiểm toán không?

Không viết “Maven verify pass ⇒ security scan pass” khi chưa có log chứng minh scanner chạy và hoàn tất.

### 15.2. Gradle: task graph, cache và Java Toolchains

Với Gradle, một task có thể được gọi trực tiếp hoặc gắn làm dependency của `check`; cache/incremental có thể tái sử dụng kết quả hợp lệ.

Cần kiểm tra:

- Plugin/task đã được apply và có mặt trong task graph?
- `check` phụ thuộc đúng task analysis chưa?
- Task scan có chạy **sau task sinh input cần thiết** không?
- Main/test/generated source sets được khai báo đúng chưa?
- Toolchain compiler và Gradle daemon JVM là những phiên bản nào?
- Task cache key có tính đủ inputs như rule config, analyzer version, classpath không?
- Một task bị `SKIPPED`/`UP-TO-DATE` mang ý nghĩa gì với báo cáo mong đợi?

Ví dụ lệnh tham khảo:

```text
./gradlew tasks --all
./gradlew check
./gradlew --version
```

Đây là lệnh **để thực hành trong dự án của người học**, không phải hành động đã được thực thi. Không giả định một plugin phân tích cụ thể luôn được nối với `check`.

### 15.3. Source scanner không nhất thiết cần build hoàn chỉnh

Một style checker chỉ đọc source có thể chạy ngay trong IDE và không cần `javac` compile thành công. Ngược lại, một compiler-integrated checker cần quy trình compile phù hợp. Bộ phân tích bytecode thường cần classfiles được tạo trước.

**Không áp một lệnh build chung cho mọi loại công cụ.** Quy trình đúng phải bắt đầu từ loại đầu vào của rule cụ thể.

## 16. Bằng chứng provenance: scan đúng thứ sẽ được release

Có ba vật thể cần ghép:

```text
Source revision C
  -- compiler, toolchain, dependencies -->
Final artifact H
  -- analyzer/rules/profile on H -->
Analysis result A
  -- promotion by artifact identity -->
Deployed artifact H
```

Một scanner bytecode phân tích `target/classes` từ build cũ có thể báo finding không khớp source mới. Một scanner source chạy trên commit mới có thể báo sạch dù container triển khai dùng JAR cũ.

### 16.1. Cần ghi tối thiểu

```text
Git revision and dirty/clean status:
Build ID and timestamp:
Java compiler/toolchain and target:
Resolved dependencies and generated code inputs:
Source/bytecode scan targets:
Scanner, engine, plugin, rule pack, model versions:
Scan config fingerprint:
Final JAR/WAR and SHA-256:
Container image digest (nếu dùng):
Result status: completed / incomplete / failed:
Skipped files/classes and unknown calls:
Findings and suppression/baseline snapshot:
```

Hash là bằng chứng **đồng nhất bytes**, không phải bằng chứng code an toàn. Hai JAR cùng tên có thể khác nội dung; hai JAR khác hash có thể khác metadata nhưng logic tương đương. Muốn biết ứng dụng nạp class nào còn phải xét runtime class loading.

### 16.2. Lệnh tham khảo xác định artifact

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\target\app.jar'
```

```text
jar --list --file target/app.jar
```

Đường dẫn `target/app.jar` chỉ là ví dụ. Với file JAR có **multi-release entries**, phải kiểm tra phiên bản class mà JVM mục tiêu sẽ chọn và scanner có xử lý đúng không.

### 16.3. Source line là metadata, không chứng thực phiên bản

`LineNumberTable` và `SourceFile` của `.class` giúp đặt cảnh báo lên dòng source. Khi bytecode và source không cùng build, line number có thể trỏ vào một lệnh khác hoặc comment.

Triage đúng cần đối chiếu classfile thực, `javap -l/-c` khi cần và source revision. Không vội suppress một cảnh báo NPE chỉ vì source hiện tại “đã có guard”.

## 17. Phân biệt mức độ hỗ trợ với độ chính xác

Một công cụ có thể có rule `SQL_INJECTION` nhưng vẫn có giới hạn:

- Có nhận ra source từ Servlet hay chỉ một nhóm API?
- Có theo qua object field, array, `List`, `Map`, lambda/callback?
- Có dựng call graph của implementation interface động không?
- Có phân biệt SQL value placeholder và SQL identifier?
- Có mô hình sanitizer/validation tùy ngữ cảnh?
- Có đánh dấu unresolved external call thành unknown không?
- Có xử lý những đường throw và try-with-resources?
- Có giới hạn số đường/số lời gọi/số lần solver chạy?

**“Có rule” là điều kiện cần, chưa đủ để đánh giá hiệu quả trên codebase.**

### 17.1. Cần thử code thật chứ không chỉ synthetic examples

Một bộ pilot hợp lý gồm hai lớp:

**Lớp tối giản:** Ví dụ Java nhỏ để xác nhận engine/rule thực sự chạy và trả kết quả đúng cơ bản.

**Lớp tích hợp:** Đường dữ liệu được trích từ dự án thật (đã khử thông tin nhạy cảm nếu chia sẻ), đi qua wrapper, dependency injection, generated mapper và API thật.

Nếu công cụ vượt qua ví dụ Java thuần nhưng bỏ lỡ wrapper nội bộ, kết luận chính xác là **khoảng trống tích hợp/mô hình hóa**, không nhất thiết engine không có phân tích liên phương thức.

### 17.2. Thử với trường hợp âm tính là bắt buộc

Chỉ chạy lỗi thật sẽ đo một phần **recall**, không đo đủ chi phí false positive. Ví dụ SQL cần cả:

- Ghép input vào `Statement.executeQuery`;
- Bind parameter qua `PreparedStatement`;
- Allowlist identifier;
- Source không thể tới sink vì path condition;
- Wrapper có hợp đồng an toàn nhưng analyzer chưa có model.

Một tool báo mọi trường hợp là injection có thể không hữu ích trong code review dù tìm được positive case.

## 18. Soundness, completeness và unknown trước khi ra quyết định

Một phân tích tĩnh có thể xấp xỉ tập trạng thái chương trình. Với một over-approximation **sound** trong mô hình:

\[
Reach(p) \subseteq \gamma(A(p))
\]

Trong đó `Reach(p)` là trạng thái thực có thể đến vị trí `p` theo giả định, còn `γ(A(p))` là những trạng thái mà abstract state biểu diễn.

- Nếu abstract state **loại trừ** tất cả trạng thái vi phạm property, có thể chứng minh an toàn **trong phạm vi mô hình**.
- Nếu abstract state **chứa** khả năng vi phạm, cảnh báo có thể là bug thật hoặc false positive do trạng thái giả.
- Nếu phân tích **không hoàn tất**, thiếu source/dependency hoặc parser không hỗ trợ, cần kết quả `unknown/incomplete` hoặc ghi rõ vùng không có bảo đảm.

### 18.1. “Sound” phải đọc theo định nghĩa sản phẩm

Một số tài liệu dùng “sound” cho bảo đảm không bỏ sót hành vi trong mô hình; một số ngữ cảnh dùng cho việc mỗi báo lỗi đã khẳng định đều có witness hợp lệ. Vì thế không nên lấy một từ ngữ chung rồi suy ra “không bao giờ có FP” hoặc “không bao giờ có FN”.

Đọc lời công bố bằng câu hỏi:

> Rule gì, trên tập ngôn ngữ và dependencies nào, với giả định nào, khi scan hoàn tất thì kết quả `SAFE`/`POSSIBLE_ERROR` có ý nghĩa logic gì?

### 18.2. Bảng ba trạng thái

| Kết quả khái niệm | Ý nghĩa được phép | Không được suy |
| --- | --- | --- |
| **Proved safe under model** | Property được chứng minh trong mô hình và phạm vi đã công bố | Toàn bộ ứng dụng không có mọi lỗi |
| **Possible issue** | Chưa loại trừ được đường vi phạm | Mọi warning đều có exploit chắc chắn |
| **Unknown/incomplete** | Chưa có kết luận cho phần liên quan | Không finding nghĩa an toàn |

Một tool có thể không có nhãn này trên UI. Người chọn công cụ cần biết engine ghi trạng thái bằng **exit code, log, skipped counts, warning field, server status** như thế nào.

## 19. Các giới hạn Java dễ bị bỏ sót trong tài liệu giới thiệu

### 19.1. Reflection, proxy và nạp class động

```java
static Object createPlugin(String name)
        throws ReflectiveOperationException {
    Class<?> klass = Class.forName(name);
    return klass.getDeclaredConstructor().newInstance();
}
```

Nếu tên class đến từ cấu hình runtime, call graph không tự tìm đủ mọi implementation chỉ từ những lệnh gọi trực tiếp. Một scanner có thể hỗ trợ một số mẫu reflection với hằng đã biết, nhưng **không được mặc định** tất cả các trường hợp đều được resolve.

Điều cần hỏi:

- Scanner dùng open-world hay closed-world assumption?
- Khi không biết target, giữ unknown effects hay im lặng?
- Có thể nhập danh sách plugin/framework config không?

### 19.2. Dynamic dispatch và dependency injection

```java
interface NameProvider {
    String read();
}

static int length(NameProvider provider) {
    return provider.read().length();
}
```

Cảnh báo NPE phụ thuộc **implementation của `NameProvider`**, giả định về `provider` và hợp đồng `read` có thể trả `null`. Nếu analyzer resolve thiếu một implementation hoặc tin annotation sai, kết luận có thể khác runtime.

### 19.3. Native code và external services

Lời gọi JNI/native và dịch vụ mạng có hành vi ngoài bytecode Java. Summary về return/side effects là **giả định**; phải xác minh để không coi unknown return là non-null hoặc an toàn tuyệt đối.

### 19.4. Concurrency và Java Memory Model

```java
final class Shared {
    static String current = "ready";
    static int length() {
        return current.length();
    }
    static void clear() {
        current = null;
    }
}
```

Một phân tích single-threaded có thể không xét mọi interleaving khi hai thread gọi `length` và `clear`. Một rule nullness địa phương không phải bằng chứng chương trình thread-safe. Cần đọc **giới hạn của concurrency model** nếu dự án dùng async, thread pool, shared state hoặc virtual threads.

### 19.5. Multi-release JAR, JPMS và nhiều ngôn ngữ JVM

Ứng dụng có thể chứa:

- Multi-release JAR: nhiều class version trong cùng artifact;
- Java module system (JPMS) với module path khác classpath;
- Bytecode từ Kotlin/Scala hoặc code được instrument;
- Các class generated ở runtime.

Scanner “hỗ trợ JVM bytecode” không mặc định hiểu đủ **ngữ nghĩa source của mọi ngôn ngữ JVM**, các metadata riêng, hoặc class chọn từ multi-release JAR tại JVM mục tiêu.

### 19.6. Code sinh và biến đổi sau compile

Annotation processors, proxy generation, bytecode weaving, ORM enhancement và coverage instrumentation có thể thêm method hoặc thay control flow.

Cần xác định scanner đọc:

- Source do người lập trình viết;
- Generated source sau processor;
- Class ngay sau `javac`;
- Final packaged/modified classes;
- Hay only source trước mọi phép biến đổi?

Không có một điểm quét duy nhất phù hợp mọi rule. Có thể dùng source checks tại IDE và bytecode checks trên release artifact để bổ sung nhau.

## 20. Đo FP, FN và chi phí triage trên pilot

Cho một tập case đã gắn nhãn theo property:

- `TP`: finding tương ứng một trường hợp vi phạm thật;
- `FP`: finding cho trường hợp không vi phạm;
- `FN`: trường hợp vi phạm thật nhưng không được finding phát hiện;
- `TN`: trường hợp không vi phạm và không bị finding.

Cần định nghĩa **đơn vị đếm**: issue, vulnerability, call site hay test case. Một bug có thể tạo nhiều findings; nếu không chuẩn hóa, phép so sánh sai.

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 20.1. Ví dụ đo kết quả giả định

Trong bộ pilot gồm **20 case dương tính thật và 30 case âm tính đã xác minh**, một cấu hình cho:

```text
TP = 16
FP = 6
FN = 4
TN = 24

Precision = 16 / (16 + 6) ≈ 72,7%
Recall = 16 / (16 + 4) = 80%
False-positive rate = 6 / (6 + 24) = 20%
```

Con số chỉ đúng với **tập pilot và cấu hình thử nghiệm này**. Không chứng minh engine có precision/recall bằng đúng vậy trong production.

Nếu chỉ review 22 findings (16 TP, 6 FP) nhưng **không có ground truth về bug bị bỏ sót**, có thể tính precision của tập review, **không thể tính recall**.

### 20.2. Chi phí không chỉ là phút scanner chạy

Cần đo:

- Thời gian scan và bộ nhớ;
- Mức độ ổn định giữa các lần chạy;
- Tỷ lệ và thời gian triage FP;
- Khả năng tái hiện một finding;
- Chất lượng source-to-sink trace;
- Số incomplete, timeout và skipped modules;
- Công sức viết/duy trì model custom;
- Chi phí hạ tầng và giấy phép nếu có;
- Thời gian xử lý khi rule update đổi kết quả;
- Khả năng tích hợp findings vào quy trình review sẵn có.

Một tool chạy nhanh nhưng tạo hàng trăm FP khó hiểu có thể gây tổng chi phí cao hơn tool chậm nhưng cho trace hữu ích. Ngược lại, một engine chính xác trên tập nhỏ nhưng không thể đáp ứng CI time budget cũng cần chiến lược vận hành phù hợp.

## 21. So sánh hai ứng viên: bài toán ràng buộc thay vì xếp hạng chung

Giả sử team giả định có hai ứng viên **Tool A** và **Tool B**. Đây **không** phải sản phẩm thật hoặc kết quả benchmark thực tế.

| Tiêu chí trên một pilot | Tool A | Tool B |
| --- | --- | --- |
| Nguồn đầu vào | Bytecode classes/JAR | Java source + build extraction |
| Rule NPE cần dùng | Có và đã chạy thử | Có và đã chạy thử |
| SQL taint qua wrapper của dự án | Thiếu summary; status unknown | Có trace trong pilot |
| Java classfile target đang dùng | Đã đọc được | Không dùng bytecode theo chế độ này |
| CI runtime | 2 phút trong pilot | 9 phút trong pilot |
| FP đã xác minh trên các negative cases | 2 | 1 |
| Report trace cho SQL | Không đầy đủ | Đầy đủ trên mẫu |
| Chạy khi chỉ có JAR, không source | Có ở chế độ đã thử | Chưa có bằng chứng hỗ trợ |
| Incomplete/timeout | Có trường trạng thái | Cần kiểm tra thêm |
| Rule set/license | Chưa được phê duyệt | Chưa được phê duyệt |

### 21.1. Quyết định cho hai nhu cầu khác nhau

**Nhu cầu 1:** Bên thứ ba gửi một JAR mà không có source, cần kiểm tra các bug pattern bytecode. Tool A là ứng viên phù hợp hơn để pilot tiếp nếu rule/coverage đạt.

**Nhu cầu 2:** Backend nhiều module cần theo SQL source→sink qua wrapper. Tool B có bằng chứng trực tiếp phù hợp hơn trong pilot, **nếu** phiên bản, classpath, CI và nguồn/sink model thật đạt yêu cầu.

Không thể tuyên bố Tool B “tốt hơn nói chung”; hai ứng viên đáp ứng mục tiêu khác nhau. Một tổ chức có thể dùng cả hai trong các tầng kiểm tra khác nhau.

### 21.2. Tiêu chí loại ngay và tiêu chí tối ưu

Nên chia:

**Điều kiện bắt buộc (must-have):**

- Đọc được đầu vào thật;
- Hỗ trợ Java target đúng phạm vi;
- Chạy được ở môi trường được phép;
- Rule tối quan trọng hoạt động với library/framework cần thiết;
- Không im lặng coi module thất bại là scan thành công;
- Có thể giữ provenance và báo cáo kiểm toán.

**Điều kiện tối ưu (trade-off):**

- Thời gian và bộ nhớ;
- Số FP trong rule không trọng yếu;
- Chất lượng UI;
- Cách nhóm tích hợp IDE/PR;
- Chi phí học rule, viết model và bảo trì.

Một tool đạt tốc độ tốt nhưng **không đáp ứng điều kiện bắt buộc** không được chọn chỉ vì điểm tổng cao.

## 22. Mô hình triển khai theo từng tầng

Một lộ trình thực dụng:

```mermaid
flowchart TD
    A["Chốt thuộc tính và threat model"] --> B["Thu thập source/bytecode/dependency inputs"]
    B --> C["Tra compatibility đúng version"]
    C --> D["Pilot positive/negative/incomplete"]
    D --> E{"Đạt must-have?"}
    E -->|"Không"| F["Sửa model/config hoặc đổi ứng viên"]
    F --> D
    E -->|"Có"| G["Khóa toolchain, rules, configs"]
    G --> H["Tích hợp IDE / local build"]
    H --> I["PR checks + deep scans"]
    I --> J["Release gate trên đúng artifact"]
    J --> K["Theo dõi FP/FN, upgrades, rollback"]
```

### 22.1. IDE: phản hồi nhanh và đúng scope

Tại IDE, ưu tiên rules nhẹ, vấn đề rõ, feedback dễ sửa, và đồng bộ version/rule config với build khi có thể. Một IDE plugin chạy engine hoặc config khác CI có thể cho kết quả không nhất quán.

**Nên xác minh:** IDE plugin có dùng đúng JDK project? Có scan generated sources? Có sử dụng server profile? Không tìm thấy issue trong IDE có nghĩa gì so với full scan trên CI?

### 22.2. Local build: kết hợp compiler và analyzer

Một số checker dùng compiler integration, một số scan source hoặc bytecode sau compile. Gắn task đúng thứ tự và giữ classpath đầy đủ. Đừng dùng build success làm bằng chứng một plugin chưa cấu hình đã chạy.

### 22.3. PR CI: chất lượng và tốc độ

Một số rule có thể chạy mỗi PR, trong khi phân tích liên phương thức nặng cần full scan định kỳ hoặc trước release. Nếu quick scan chỉ quét changed files, phải tính rủi ro **caller mới làm lộ lỗi ở callee cũ**.

### 22.4. Release: khóa artifact và điều kiện incomplete

Khi rule bảo mật trọng yếu yêu cầu deep scan, nên quy định:

- Scan hoàn tất trên artifact/revision đúng;
- Không có required modules bị skip;
- Unknown/timeout được xử lý theo policy;
- Findings mức cần chặn có review hoặc waiver hợp lệ;
- Artifact được promote chính là artifact đã scan (đối chiếu digest).

### 22.5. Sau triển khai: dữ liệu giám sát cần giữ

Những thay đổi engine/rule/model/JDK có thể làm số issue thay đổi **dù source không đổi**. Ghi đủ version và scope để phân biệt:

- Lỗi mới do code;
- Rule mới hoặc rule semantics thay đổi;
- Library model cập nhật;
- Coverage mở rộng hoặc thu hẹp;
- Thay đổi baseline/fingerprint;
- Kết quả incomplete trước đó nay được phân tích đủ.

## 23. Quality gate: tách kết quả công cụ khỏi quyết định chính sách

Một phép scan có ít nhất ba lớp:

```text
SCAN STATUS:
    complete / partial / failed / unsupported / timeout

FINDINGS:
    rule, location, evidence, severity/confidence, review status

POLICY DECISION:
    pass / block / needs review / waiver
```

Đây là **mô hình khái niệm**, không phải format native của một sản phẩm.

### 23.1. Một gate màu xanh có nhiều cách hiểu

```text
Scan: completed
Findings: 42 existing, 0 new high
Policy: pass if no new high issue
Gate: PASS
```

Kết luận đúng: **Không có issue mới mức High được báo theo phạm vi, cấu hình và baseline hiện tại khiến gate thất bại**.

Kết luận không đúng: **Toàn bộ chương trình Java không còn lỗi**.

Nếu scanner chỉ chạy trên một module, hoặc một source/sink model chưa có, chất lượng gate phải phản ánh giới hạn ấy.

### 23.2. Nguy cơ của cách giảm cảnh báo bằng tắt rule

Nếu rule có nhiều FP, lựa chọn tốt hơn thường là xác minh và cải thiện model hoặc suppress hẹp với bằng chứng. Tắt một rule bảo mật có thể làm dashboard sạch nhưng tăng nguy cơ FN.

Một bảng quyết định:

| Tình huống | Xử lý ưu tiên |
| --- | --- |
| Bug thật, policy áp dụng | Sửa code, thêm test, quét lại |
| Technical FP đã chứng minh | Cải thiện rule/model hoặc suppress hẹp |
| Rule không hợp coding standard | Điều chỉnh policy/ruleset với lý do |
| Issue thật nhưng tạm chấp nhận | Waiver có owner, thời hạn, compensating controls |
| Thiếu classpath/unsupported/timeout | Ghi incomplete và sửa phân tích, không tự coi safe |
| Duplicate finding từ nhiều scanner | Gộp khi report nhưng giữ nguồn/rule/version |

## 24. Kế hoạch nâng cấp mà không làm thay đổi bảo đảm âm thầm

Khi có bản JDK hoặc analyzer mới, không nên cập nhật chỉ dựa trên “tương thích ở bảng tổng”.

### 24.1. Trước nâng cấp

1. Lưu công cụ và rule/model versions hiện tại;
2. Lưu baseline đã review và cấu hình;
3. Lưu bộ pilot có TP/FP/FN đã xác minh;
4. Lưu artifact và dependency snapshot;
5. Đọc release notes về parser, semantics, bug fixes, rule removals;
6. Xác nhận yêu cầu runtime JDK/CI plugin mới.

### 24.2. Nâng cấp trong nhánh riêng

- Chạy trên **cùng source/artifact** khi có thể;
- So findings theo rule và path, không chỉ tổng số;
- Ghi mới/mất/đổi severity của finding;
- Kiểm tra case có bug thật **không bị bỏ sót**;
- Thử tình huống compiler/JDK/classfile mới;
- Kiểm tra timeout, memory và source line mapping;
- Review suppression và baseline matching.

### 24.3. Sau nâng cấp

- Cập nhật runbook và CI images;
- Ghim phiên bản mới thay vì phụ thuộc vào latest tự động;
- Gắn report với config/engine/model version;
- Có cách rollback khi scanner không phân tích được critical path;
- Lập lịch kiểm tra lại khi dependency/framework chính nâng version.

**Không nên nói “số issue giảm nên bản mới tốt hơn”** trước khi biết rule có bị bỏ, FP có được sửa hay scan scope đã thu hẹp.

## 25. Bài đọc tình huống tổng hợp: ba giả định gây sai quyết định

Một team muốn triển khai static analysis cho Java backend dùng HTTP controller, ORM/JDBC, generated mapper, Maven và CI.

Team đưa ra ba phát biểu:

> A. “Trang chủ sản phẩm nói hỗ trợ Java, vậy parser chắc chắn hiểu classfile mới nhất.”

> B. “Tích hợp Maven plugin xong và `mvn verify` xanh, vậy rule bảo mật đã chạy toàn bộ.”

> C. “Scanner không thấy SQL injection ở mapper, vậy data flow ấy đã được chứng minh an toàn.”

Cả ba phát biểu đều thiếu điều kiện.

### 25.1. Xử lý A

Cần ma trận cụ thể về:

- Scanner runtime JDK;
- Source syntax level;
- Classfile parser support;
- Rule semantic support;
- Edition/plugin version;
- Trạng thái unsupported khi gặp bytecode.

### 25.2. Xử lý B

Kiểm tra plugin execution, Maven profiles, build lifecycle, report output, exit code, classpath, generated source/bytecode và rule set. Một plugin xuất hiện trong file cấu hình **không tự bảo đảm goal đã chạy ở phase dự định**.

### 25.3. Xử lý C

Đặt positive case có dữ liệu HTTP vào mapper, trace qua service/repository tới SQL sink; kiểm tra library models. Nếu mapper bị exclude hoặc unresolved, kết quả phải coi **chưa đủ dữ liệu**. Nếu code thật đã dùng parameter binding, đó có thể là trường hợp an toàn **cho chính policy SQL injection**, không đồng nghĩa đã có authorization.

### 25.4. Báo cáo sau pilot nên nói gì?

Một kết luận được phép:

> “Ở engine phiên bản được ghi nhận, trên artifact và classpath thử nghiệm, các rule nullability và SQL injection được bật. Bộ positive/negative cases đã cho những kết quả được liệt kê. Có một nhóm helper chưa được mô hình, nên chưa dùng kết quả này để chứng minh các đường SQL qua helper ấy an toàn. Đề nghị bổ sung model và chạy lại trước khi đưa security rule vào release gate.”

Một kết luận thiếu căn cứ:

> “Tool này hỗ trợ Java đầy đủ và không có false negative vì dashboard xanh.”

## 26. Checklist trước khi chấp nhận công cụ vào thực tế

### A. Yêu cầu và bằng chứng kỹ thuật

- [ ] Thuộc tính cụ thể, rule ID và ngữ nghĩa vi phạm đã được xác định?
- [ ] Có positive case và negative case thuộc đúng property?
- [ ] Đã xác minh input là source, bytecode, JAR hay dependency metadata?
- [ ] Có test qua method/field/collection/framework wrapper khi cần?
- [ ] Các trường hợp exception, null, overflow hoặc thread có liên quan đã được thử?
- [ ] Severity, confidence và “possible” được hiểu đúng theo tài liệu rule?
- [ ] Có trace, witness hoặc lý do phân tích đủ rõ để reviewer xác minh?
- [ ] Không đánh đồng absence of finding với proof of safety?

### B. Phiên bản và tương thích

- [ ] Source level và Java classfile target đúng?
- [ ] JDK dùng để chạy build, compiler toolchain, scanner và production được ghi riêng?
- [ ] Engine, plugin, ruleset, library models và CI integration được ghi chính xác?
- [ ] Compatibility matrix phù hợp versions hiện có và được lưu nguồn?
- [ ] Generated code, multi-release JAR, module path và post-compile transforms được xem xét?
- [ ] Dependencies và classpath đã resolve đúng?
- [ ] Khi gặp unsupported classfile, scanner có báo fail/skip rõ ràng?
- [ ] Rule/cấu hình khác nhau theo edition/license đã được kiểm tra?

### C. Giới hạn và phạm vi

- [ ] Có đọc giới hạn của reflection, native, dynamic dispatch, callbacks, alias, concurrency?
- [ ] Biết công cụ xử lý unresolved calls, unknown values và timeouts ra sao?
- [ ] Có report incomplete/skipped classes/modules và hậu quả cho gate?
- [ ] Generated/test/legacy exclusions không vô tình bỏ security-sensitive code?
- [ ] Source/sink/sanitizer models đúng framework và ngữ cảnh?
- [ ] Có phân tích được cross-module flows mà nghiệp vụ cần?
- [ ] Mức path/context/field sensitivity đủ hữu ích và chi phí chấp nhận được?
- [ ] Soundness/completeness được đọc theo đúng phạm vi rule, không suy rộng?

### D. Vận hành, báo cáo và quyết định

- [ ] Build task thực sự chạy scanner và truyền đúng artifacts?
- [ ] IDE/local/CI dùng rule config hoặc khác biệt được ghi rõ?
- [ ] Artifact scan có thể truy về commit, toolchain, dependencies và digest?
- [ ] Pilot đo precision, recall khi đủ ground truth, thời gian và chi phí triage?
- [ ] Rule fail gate có được chọn theo rủi ro và độ tin cậy?
- [ ] Baseline, suppressions, accepted risks có owner và chính sách xem lại?
- [ ] Quét sâu/full scan trước release được xác định khi cần?
- [ ] Quy trình nâng cấp và rollback có test đối chứng?
- [ ] Quyết định dùng tool có ghi **những gì chưa được bảo đảm**?

## 27. Bài tập thực hành

### Bài 1 — Một tên Java, bốn phiên bản

Một nhóm ghi: “Java 21”. Nhưng không nêu đó là JDK chạy Gradle, target bytecode, JVM production hay scanner runtime. Hãy chỉ ra các thông tin còn thiếu và vì sao chúng tác động khác nhau tới khả năng scan.

### Bài 2 — Chỉ có JAR

Nhóm nhận một JAR từ nhà cung cấp, không có source. Họ muốn pilot bug patterns về misuse API/nullability. Nên bắt đầu với **kiểu analyzer** nào? Cần kiểm tra thêm classpath và classfile version không? Vì sao source style checker không phải công cụ đầu tiên?

### Bài 3 — Rule có tên “SQL injection”

Một sản phẩm liệt kê rule SQL injection, nhưng pilot dùng Servlet source qua service/repository tới JDBC không báo. Nêu ít nhất bốn khả năng trước khi kết luận sản phẩm không thể phát hiện SQL injection.

### Bài 4 — Null dereference sau guard

```java
static int length(String s, boolean reset) {
    if (s == null) {
        return 0;
    }
    if (reset) {
        s = null;
    }
    return s.length();
}
```

Tạo một đầu vào gây bug. Rule không báo dù scan thành công; những dữ kiện cấu hình/semantics cần kiểm chứng?

### Bài 5 — SQL value an toàn

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = c.prepareStatement(sql)) {
    ps.setString(1, nameFromRequest);
    ps.executeQuery();
}
```

Giải thích vì sao `nameFromRequest` vẫn untrusted nhưng không được ghép vào SQL syntax. Điều này có chứng minh authorization đúng không?

### Bài 6 — Test trên source mới, scan trên binary cũ

Một IDE test qua vì guard null vừa được thêm, nhưng bytecode scanner báo NPE trong `target/classes`. Hãy đưa ra quy trình xác minh source↔bytecode trước khi gắn nhãn FP.

### Bài 7 — Resource ownership

Một helper nhận `BufferedReader` từ caller để đọc một dòng, không đóng nó. Analyzer báo leak. Nếu hợp đồng nói caller sở hữu reader, có nên thêm try-with-resources trong helper không? Vì sao?

### Bài 8 — Precision không phải recall

Pilot có 22 cảnh báo đã review: 16 TP, 6 FP. Nhưng nhóm không biết bao nhiêu lỗi thật bị bỏ sót. Tính được precision không? Có tính recall được không?

### Bài 9 — Ngữ nghĩa `--release`

Vì sao `javac -target 17` trong môi trường compiler mới không nhất thiết giới hạn platform APIs như `javac --release 17`? Điều này ảnh hưởng quyết định scanner và runtime thế nào?

### Bài 10 — Unknown call

Một thư viện bên ngoài không có bytecode/model; analyzer coi return `NonNull` rồi không báo NPE tại `result.length()`. Rủi ro nào? Một chính sách bảo thủ hoặc trạng thái unknown nên được biểu diễn thế nào?

### Bài 11 — Maven xanh

CI chạy `mvn verify` thành công, nhưng không tìm thấy log/goal scanner và report. Có thể ghi “static security scan completed” không? Phải kiểm tra gì?

### Bài 12 — Multi-release JAR

JAR chứa base `Foo.class` và `META-INF/versions/17/Foo.class`, manifest bật multi-release. Analyzer chỉ xem base class, ứng dụng chạy trên runtime chọn entry 17. Có được dùng report cho toàn bộ hành vi `Foo` đang chạy không?

### Bài 13 — Reflection và proxy

Một framework tạo implementation qua proxy/runtime reflection. Engine chỉ biết class trực tiếp ở source. Nó vẫn có thể chứng minh mọi đường liên phương thức qua proxy không? Cần hỏi gì về assumptions và unknown?

### Bài 14 — Một mã nguồn, hai tool

Tool A chạy trên JAR và tìm bug pattern; Tool B đọc source và phát hiện quy tắc naming. A không báo lỗi naming, B không báo lỗi bytecode API misuse. Có mâu thuẫn không? Nêu cách kết hợp trong IDE/CI.

### Bài 15 — Rule update giảm 30% findings

Sau khi nâng engine, số issue giảm 30%; source và artifact không đổi. Có thể kết luận 30% bug đã được sửa không? Những báo cáo so sánh nào cần chạy?

### Bài 16 — Chọn deep scan

Taint analyzer có trace tốt nhưng cần 18 phút trên full build. PR budget chỉ cho phép 4 phút. Đề xuất chiến lược giúp feedback nhanh mà không ngộ nhận quick scan là full safety check.

### Bài 17 — Đo kết quả mẫu

Một pilot có TP=16, FP=6, FN=4, TN=24. Tính precision, recall và false-positive rate. Những con số này có thể suy rộng cho mọi codebase Java không?

### Bài 18 — Đánh giá lựa chọn sản phẩm

Tool A phân tích JAR trong 2 phút nhưng không có model SQL wrapper; Tool B phân tích source + build trong 9 phút và phát hiện được flow SQL qua wrapper. Với hệ thống chỉ có JAR cần misuse API, chọn hướng nào? Với backend cần kiểm soát SQL taint, chọn hướng nào? Điều kiện nào còn phải xác minh?

### Bài 19 — Gate xanh với module bị skip

Scanner phát hành 0 new High issues nhưng log có 2 critical modules bị skip vì unsupported classfile. Báo cáo release nên kết luận gì? Có nên fail/hold release không, dựa vào điều kiện nào?

### Bài 20 — Hồ sơ công cụ

Hãy lập mẫu hồ sơ tối thiểu cho một scanner áp dụng Java 17/21, Maven/Gradle và CI. Nêu ít nhất mười trường phải lưu để người khác đánh giá lại sau một năm.

## 28. Gợi ý đáp án và lập luận

- **Bài 1:** Phải tách source language, compiler toolchain, bytecode target, build JVM, scanner JVM và production JVM. Khởi động scanner khác với parser hiểu bytecode; build JVM cũng có thể khác Gradle Java toolchain.
- **Bài 2:** Pilot bytecode analyzer nhận class/JAR, kèm dependencies/classpath và kiểm tra parser hiểu classfile major version. Source style checker không thể tự đọc lại thân mã đã biên dịch khi thiếu source.
- **Bài 3:** Rule có thể chưa bật; source API chưa được khai báo; sink JDBC hoặc framework wrapper thiếu model; call graph/classpath chưa resolve; module bị exclude; analysis timeout; edition/phiên bản khác. Cần log và negative/positive samples.
- **Bài 4:** `s="abc", reset=true` gây NPE. Kiểm tra file/class được scan, rule active, CFG/flow sensitivity, Java version, log skipped classes và có mismatch với source không.
- **Bài 5:** Dữ liệu được bind như value dưới SQL template cố định; không nối vào query text. Điều này không chứng minh quyền truy cập, tenant isolation hay validation nghiệp vụ.
- **Bài 6:** Đối chiếu commit, dirty working tree, classfile path, build ID, `javap`, artifact digest và release artifact. Chỉ xác nhận FP sau khi source/binary khớp và đường lỗi thật sự không khả thi.
- **Bài 7:** Không tự đóng resource borrowed; caller là owner theo hợp đồng. Cần xem model ownership và sửa cảnh báo/contract đúng nơi, không đóng reader làm caller mất khả năng sử dụng tiếp.
- **Bài 8:** Precision = `16/22≈72,7%`. Không tính recall khi chưa biết FN; không suy đoán từ tổng findings.
- **Bài 9:** `--release` còn ràng buộc tập platform APIs theo target trong phạm vi compiler hỗ trợ; chỉ `-target` thiên về classfile target. Cần bảo đảm scanner hiểu artifact và JVM mục tiêu chạy được APIs.
- **Bài 10:** Giả định unmodeled return luôn non-null có thể tạo false negative. Một mô hình bảo thủ nên giữ `MaybeNull/Unknown` hoặc báo scope incomplete, tùy guarantee đã công bố.
- **Bài 11:** Không. Phải xác nhận plugin execution, goals, phases, profiles, logs, targets, reports và exit status thật. `verify` không tự chạy mọi analyzer.
- **Bài 12:** Chưa đủ. Phải biết scanner chọn entry theo JVM target như runtime; quét base không mặc định đại diện entry 17.
- **Bài 13:** Không thể mặc định. Cần đọc call graph model cho reflection/proxy, open-vs-closed-world assumption, missing targets, models và trạng thái unknown.
- **Bài 14:** Không mâu thuẫn: mỗi tool kiểm tra một property và input khác nhau. Có thể dùng source style checker tại IDE/PR và bytecode correctness checker sau build.
- **Bài 15:** Không. Có thể rule bị sửa, tắt, model đổi, FP giảm, source mapping/issue matching hoặc scope đổi. Cần diff findings/rules, TP/FP/FN cases, skipped/timeout và log phiên bản.
- **Bài 16:** Chạy quick checks trong IDE/PR; deep taint scan theo risk, mainline hoặc trước release theo chính sách; giữ báo cáo và điều kiện incomplete/unknown; không gọi quick gate là bảo đảm toàn bộ.
- **Bài 17:** Precision `16/22≈72,7%`; recall `16/20=80%`; FPR `6/30=20%`. Chỉ là số đo trên tập pilot và nhãn đã xác minh, không chứng minh tỷ lệ tổng quát cho mọi dự án.
- **Bài 18:** Với JAR-only misuse API, Tool A có đầu vào phù hợp để pilot tiếp. Với SQL taint qua wrapper, Tool B có bằng chứng tốt hơn trên pilot. Còn cần xác minh version support, completeness, false positives/negatives, license, run time và release gate.
- **Bài 19:** Report phải ghi 0 new High **trong phạm vi đã xử lý**, kèm 2 critical modules chưa được phân tích. Nếu policy release yêu cầu kiểm tra những module này, nên hold/fail hoặc có waiver phê duyệt và kiểm soát bù trừ; không tự coi safe.
- **Bài 20:** Ít nhất: app commit, artifact digest, JDK build/scanner/runtime, source/target Java, scanner engine version, plugin, rule pack/profile, custom models, full classpath/dependency snapshot, exclusions, timeouts, scan completeness, report schema, CI job ID, reviewer và nguồn tài liệu compatibility theo version.

## 29. Tổng kết

- **Ghép đúng thuộc tính với đúng loại đầu vào**: style từ source/AST, bug patterns và một số phân tích từ bytecode/compile-time semantics, taint qua source→sink, còn dependency risk cần SCA.
- **“Hỗ trợ Java” là một câu chưa đủ điều kiện**. Phải tách JDK chạy scanner, compiler JDK, Java source level, classfile target, JDK production và các phiên bản engine/plugin/rule/model.
- **Tính năng tồn tại không chứng minh rule hoạt động trong dự án.** Cần positive, negative, interprocedural và incomplete cases trên framework/artefact thực tế.
- **Đọc giới hạn của engine là bắt buộc**: missing dependencies, reflection, proxy, library summaries, heap alias, exception, concurrency, generated code và timeout đều ảnh hưởng FP/FN.
- **Một scanner khởi động thành công không có nghĩa đã chạy đủ rule**. Cần logs, module counts, classpath, execution status và versioned report.
- **Không có finding không phải bằng chứng an toàn tuyệt đối**. Kết quả phụ thuộc property, phạm vi, giả định và trạng thái hoàn tất.
- **Đo pilot bằng TP/FP/FN, trace quality, coverage và chi phí triage**, không chỉ số cảnh báo hoặc thời gian chạy. Chỉ tính recall khi có dữ liệu FN/ground truth.
- **Đưa công cụ vào IDE, build, PR CI và release theo tầng**; scan final artifact và giữ digest/provenance khi báo cáo về bản triển khai.
- **Cập nhật tool phải chạy lại bộ test đối chứng** và rà các rule/semantics/mô hình đã đổi, không tự suy số issue giảm là bug được sửa.
- **Quyết định sử dụng công cụ là quyết định có điều kiện và cần được rà lại** khi Java, dependencies, CI, threat model hoặc yêu cầu nghiệp vụ thay đổi.

**Thuật ngữ:** tool capability matrix, compatibility matrix, Java source level, classfile major version, compiler toolchain, `--release`, analysis engine, plugin, rule pack, source/sink model, source AST, bytecode, interprocedural analysis, soundness, false positive, false negative, precision, recall, incomplete/unknown, build provenance, artifact digest, quality gate, baseline, suppression, pilot, regression suite.

**Định hướng tham khảo:** Xác minh cú pháp, compiler và classfile qua *Java Language Specification*, *Java Virtual Machine Specification* và tài liệu `javac`/`javap` của JDK mục tiêu. Với mỗi sản phẩm, dùng **tài liệu chính thức, compatibility matrix, release notes và rule descriptions của chính phiên bản được triển khai**; đối chiếu bằng pilot trên codebase thực tế. Những tên rule và kết quả Tool A/Tool B trong bài chỉ là **ví dụ giảng dạy**, không phải cam kết năng lực, số liệu hiệu năng hay phiên bản hỗ trợ hiện tại của sản phẩm nào.

