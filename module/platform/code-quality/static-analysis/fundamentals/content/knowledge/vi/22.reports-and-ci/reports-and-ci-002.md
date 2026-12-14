# Chọn thời điểm trước hoặc sau biên dịch theo yêu cầu đầu vào

Trong chương **Báo cáo và CI** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một quyết định quan trọng khi đưa phân tích tĩnh Java vào dự án là **chạy phép phân tích ở thời điểm nào của quy trình build**.

Câu trả lời **không chỉ phụ thuộc vào việc muốn nhận cảnh báo sớm**, mà chủ yếu phụ thuộc vào **dạng đầu vào mà công cụ thực sự cần**. Một rule kiểm tra định dạng hoặc cấu trúc AST có thể chạy trên mã nguồn trước khi sinh `.class`. Một checker cần compiler symbols, type information hoặc annotation-processing context có thể phải tích hợp với **giai đoạn biên dịch**. Một bộ phân tích JVM bytecode cần những lớp `.class` hoặc JAR đã biên dịch, nên không thể chạy đầy đủ trước bước tạo đầu vào ấy.

Quyết định sai có thể dẫn tới ba loại kết quả không đáng tin:

- **Không chạy được:** gọi analyzer bytecode khi chưa có `.class`.
- **Chạy nhưng thiếu chứng cứ:** phân tích source chưa được tạo hoặc thiếu classpath/symbol resolution làm mất call/data-flow edges.
- **Báo cáo sai cảm giác an toàn:** CI hiện `0 findings` vì một task bị skip, input cũ hoặc chỉ quét một subset, chứ không vì chương trình đã được chứng minh an toàn.

Bài học hướng dẫn chọn thời điểm **trước, trong hoặc sau biên dịch** dựa trên AST, compiler APIs, bytecode, nguồn được sinh, classpath, annotation processing và phạm vi module. Các ví dụ gắn với Java, Gradle/Maven, IDE/build/CI, phát hiện lỗi/nullness/taint và cách đọc báo cáo.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **pre-compilation**, **compiler-integrated** và **post-compilation static analysis**.
2. Liệt kê các yêu cầu đầu vào của một rule: raw source, parsed AST, symbol/type resolution, compiler state, `.class`, JAR, dependency bytecode, source maps hoặc call graph.
3. Chọn đúng thời điểm chạy phân tích cho style, API misuse, nullness, data flow, resource ownership và bytecode-based bug detection.
4. Hiểu vai trò của **source generation**, **annotation processors**, **compilation outputs**, test classes và dependencies trong thứ tự các tasks.
5. Giải thích vì sao **compiler success**, **analysis success**, **quality gate PASS** và **property proven safe** là bốn kết luận khác nhau.
6. Viết quy trình xây dựng báo cáo CI sao cho kết quả phân tích luôn gắn với **artifact được tạo đúng phiên bản**.
7. Triage false positives/false negatives phát sinh vì chạy sai thời điểm, thiếu input hoặc dùng bytecode cũ.
8. Thiết kế bài test phân biệt quy tắc phân tích source trước biên dịch với quy tắc phân tích bytecode sau biên dịch.

## 2. Ba thời điểm cần phân biệt

Có thể hình dung đường đi của mã Java:

~~~mermaid
flowchart TD
    A["Java source files / generated source inputs"] --> B["Generate sources, if any"]
    B --> C["Source parsing / AST-based checks"]
    C --> D["javac front end: types and symbols"]
    D --> E["Compiler-integrated checks and annotation processing"]
    E --> F["Emit JVM .class"]
    F --> G["Bytecode-based checks"]
    G --> H["Package / JAR and artifact checks"]
    H --> I["Normalize findings and apply CI policy"]
~~~

Đây là **sơ đồ khái niệm**, không phải thứ tự cứng áp dụng cho mọi compiler/tool. Source generation có thể diễn ra trước compiler hoặc **ngay trong annotation processing**; một source checker có thể được chạy nhiều lần, và một analyzer đọc JAR có thể cần package step thay vì chỉ `classes`.

| Thời điểm | Đầu vào chủ đạo | Cần build bytecode trước? | Ví dụ tính chất/nhóm công cụ |
|---|---|---|---|
| **Trước biên dịch** (*pre-compile*) | Văn bản `.java`, AST, cấu hình, đôi khi symbols từ dependency | Không nhất thiết | Quy tắc style, cấu trúc source, import conventions, một số rule PMD/Checkstyle tùy cấu hình |
| **Trong biên dịch** (*compiler-integrated*) | AST của compiler, symbols, types, annotation processor rounds | Đang được compiler xây dựng | `javac -Xlint`, checker tích hợp compiler, Error Prone khi dùng plugin/cấu hình phù hợp |
| **Sau biên dịch** (*post-compile*) | `.class`, JAR, class hierarchy, method descriptors, dependency bytecode | Có, cho các classes được phân tích | Những rule dựa trên JVM bytecode, ví dụ các kiểm tra của SpotBugs |
| **Kết hợp** (*hybrid*) | Source + bytecode + summaries + library models | Theo thành phần | Security analysis với taint liên phương thức, phân tích source mapping và review report |

**Không phân loại công cụ một lần cho mọi rule/phiên bản.** Một hệ sinh thái công cụ có thể hỗ trợ nhiều frontend, và cùng một loại kiểm tra như nullness có thể được xây bằng AST + types hoặc bằng bytecode data flow.

## 3. “Trước biên dịch” không phải lúc nào cũng nghĩa là chỉ đọc text

Một số tác vụ thực hiện được chỉ nhờ mã nguồn và cấu trúc cú pháp:

~~~java
class Example {
    void f() {
        int count=1;
    }
}
~~~

Một rule định dạng có thể nhận diện dấu cách quanh `=` từ source tokens mà chưa cần tạo bytecode.

Nhưng nhiều rule “source-based” vẫn cần:

- Parse được Java grammar phù hợp với language level;
- Truy cập AST và thông tin về các tên ký hiệu;
- Giải quyết import, overload và generic types;
- Thấy dependency signatures trên classpath;
- Biết phương thức nào được override;
- Đọc annotation source nếu rule phụ thuộc annotation.

Ví dụ:

~~~java
service.execute(value);
~~~

Chỉ nhìn văn bản `execute` **không đủ** biết đây là API bảo mật nhạy cảm, vì nhiều lớp có thể khai báo method cùng tên. Một source checker nghiêm túc có thể cần compiler semantic model để phân giải `service` thuộc kiểu gì.

### 3.1. AST có thể được tạo trước khi có `.class`

Compiler frontend hoặc parser độc lập tạo AST từ source code; nó không yêu cầu program bytecode của chính file đã tồn tại. Tuy nhiên, **phân giải ký hiệu đầy đủ** có thể phụ thuộc dependency class files và generated sources.

Vì vậy cần tách hai câu hỏi:

1. **Analyzer có cần bytecode của code đang phân tích không?**
2. **Analyzer có cần signatures/bytecode của dependency để hiểu types/calls không?**

Một checker source có thể trả lời **không** cho câu thứ nhất nhưng **có** cho câu thứ hai.

### 3.2. Source-only checks có thể chạy trước khi compiler thành công

Một file Java có syntax đúng nhưng type-check lỗi có thể vẫn được một parser phân tích cấu trúc. Một số tool cũng có thể báo lỗi style khi compilation chưa thành công.

Tuy nhiên, không được khẳng định **mọi source analyzer đều chạy tốt trên code không biên dịch được**. Những rule cần type binding có thể bị giảm precision hoặc fail khi compilation errors tồn tại.

## 4. “Trong biên dịch” là một thời điểm riêng

Trình biên dịch `javac` không chỉ đọc văn bản rồi xuất `.class` trong một bước. Nó phân tích cú pháp, nhập declarations, giải quyết kiểu, kiểm tra ngữ nghĩa, có thể chạy annotation processors và cuối cùng tạo bytecode.

Ví dụ compiler warnings:

~~~java
import java.util.ArrayList;
import java.util.List;

final class WarningExample {
    static void show() {
        List raw = new ArrayList();
        raw.add("a value");
    }
}
~~~

Chạy:

~~~bash
javac -Xlint:rawtypes -Xlint:unchecked WarningExample.java
~~~

Nếu không suppress, compiler có thể cảnh báo **raw type** và **unchecked operation**. Đây là kiểm tra diễn ra **trong quá trình biên dịch**, không phải một scanner post-compile độc lập.

### 4.1. Compiler plugins và annotation processors khác nhau

- **Compiler plugin/checker** có thể truy cập AST, types hoặc compiler internals ở thời điểm thích hợp. Ví dụ Error Prone dựa trên tích hợp với `javac`; cách bật phụ thuộc công cụ/JDK/build plugin.
- **Annotation processor** dùng các API xử lý annotation của Java, có thể xác minh một số declarations và **tạo source/classes/resources**. Không nên mặc định annotation processor có quyền truy cập mọi CFG hoặc mọi biểu thức như một compiler plugin.
- **Compiler diagnostics** là lỗi/cảnh báo do compiler tạo trong các giai đoạn type-check và code generation.

Cả ba cùng có thể xuất hiện trong log compile, nhưng **khả năng quan sát chương trình và loại thông tin được cung cấp không giống nhau**.

### 4.2. Một checker phải được đặt đúng compiler phase

Nếu một rule cần symbol resolution mà chạy quá sớm, nó có thể chưa biết overload/method target. Nếu một task chạy sau compilation nhưng chỉ đọc source chưa cập nhật, nó có thể báo phiên bản không khớp artifact.

Thông điệp chính: **thời điểm là một phần của dependency về dữ liệu**, không chỉ là vị trí “bên trái/bên phải” nút `compileJava` trong pipeline.

## 5. Sau biên dịch: xem JVM bytecode

Sau `javac`, Java classes được biểu diễn bằng `.class`; chương trình thường được đóng gói vào JAR/WAR hoặc các artifact khác. Một post-compilation analyzer có thể đọc:

- Method and field descriptors;
- Bytecode instructions và operand stack;
- Local variable slots và control-flow edges;
- Exception tables;
- Class hierarchy và các lời gọi `invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial`, `invokedynamic`;
- Annotation metadata có retention phù hợp;
- Line number tables nếu compiler cung cấp debug info.

Một tool dạng này có thể xây CFG/IR để kiểm tra nullness, resource handling hoặc API misuse. Nó có thể cần **JAR dependencies** để hiểu call hierarchy, dù vẫn có khả năng xử lý một số rule cục bộ chỉ từ target classes.

### 5.1. Biên dịch thành công là điều kiện cần, không phải điều kiện đủ

Nếu không có `.class` cho source thay đổi, một analyzer bytecode **không thể phân tích đầy đủ thay đổi ấy**. Nhưng có `.class` cũng chưa đủ nếu:

- Classpath thiếu;
- JAR scan dùng phiên bản dependency sai;
- Analyzer không đọc generated/test classes cần xét;
- Bytecode quá mới với phiên bản parser của tool;
- Tool bỏ qua các classes do exclude/suppression;
- Những hiệu ứng reflection/native/framework không được mô hình hóa.

**Biên dịch thành công không chứng minh không có bug logic hay bảo mật.** Compiler chủ yếu bảo đảm cú pháp và các ràng buộc type/semantics được kiểm tra bởi Java, không chứng minh mọi property runtime.

## 6. Bảng quyết định theo yêu cầu đầu vào

Trước khi chọn task order, hãy hỏi **rule cần dữ liệu gì**:

| Dữ liệu bắt buộc | Nguồn lấy | Thời điểm khả thi | Cần chú ý |
|---|---|---|---|
| Raw source tokens | `.java` | Trước compile | Generated code có tồn tại chưa? |
| Parsed AST | Parser/compiler frontend | Trước hoặc trong compile | Java language level |
| AST + symbols/types | Type resolver/compiler | Trước với classpath phù hợp hoặc trong compile | Missing dependencies làm sai resolution |
| Annotation declarations | Source AST/compiler APIs | Trước/trong compile | Annotation retention, generated declarations |
| Annotation processor outputs | Output của processor rounds | Trong/sau compilation step | File chưa sinh ở bước kiểm tra trước |
| `.class` | `javac`/compiler | Sau successful compilation | Stale outputs, target JDK |
| JAR artifact | Packaging task | Sau package | JAR gồm gì, có shaded/relocated classes không? |
| Test class files | `compileTestJava` | Sau test compilation | Test-only classpath/source sets |
| Call graph + library bytecode | Target classes + dependencies | Thường sau compile hoặc hybrid | Reflection, DI, missing implementation |
| Source-to-sink trace | Source models, CFG/call graph, summaries | Tùy engine/frontend | Không mặc định post-compile hoặc pre-compile |
| Source mapping | AST locations hoặc bytecode debug metadata | Tùy frontend | Debug line numbers có thể thiếu |
| Baseline + normalized report | Findings được scanner xuất | Sau scanner và trước gate | Match/suppression chính sách |

Một rule “cần thông tin return của thư viện” **không tự đòi bytecode của project đang biên dịch** nếu summary đáng tin đã có. Ngược lại, một rule bytecode-based có thể đòi classes của project ngay cả khi source đủ đọc bằng mắt.

## 7. Build graph là đồ thị phụ thuộc đầu vào, không chỉ chuỗi lệnh

Giả sử dự án có source generation, Java compile và hai loại scanner:

~~~mermaid
flowchart TD
    G["generateSources"] --> S["sourceAnalysis"]
    G --> C["compileJava"]
    D["resolveDependencies"] --> C
    D --> S
    C --> B["bytecodeAnalysis"]
    B --> R["collectFindings"]
    S --> R
    R --> Q["qualityGate"]
~~~

Một edge `A → B` ở đây có nghĩa B **phụ thuộc dữ liệu hoặc việc hoàn tất** A. Nó không nhất thiết bắt buộc A và B chạy tuần tự nếu không có dependency; build system có thể song song hóa các tác vụ độc lập.

Đặt đúng dependency giúp tránh:

- Task bytecode chạy trước khi `.class` xuất hiện;
- Source checker không thấy source vừa được sinh;
- Analyzer đọc output từ lần build trước;
- Quality gate chạy trước khi báo cáo sẵn sàng;
- Packaging dùng artifact chưa quét hoặc quét artifact khác;
- Một task bị skip nhưng gate vẫn được đánh dấu PASS.

### 7.1. Dependency khác `mustRunAfter`

Trong Gradle, **dependency** là quan hệ thực thi/đầu vào: nếu một task cần output của task khác, nó nên khai báo quan hệ phụ thuộc thích hợp theo API/plugin. Chỉ điều chỉnh thứ tự không nhất thiết khiến task sản xuất input được chạy.

Không nên tùy tiện đặt `finalizedBy` hoặc `mustRunAfter` và coi như đã bảo đảm scanner có class files. Cần xác minh wiring task và loại đầu vào của plugin cụ thể.

## 8. Một ví dụ Java nguồn và bytecode cùng chương trình

Tạo file `CompilationTimingDemo.java`:

~~~java
public final class CompilationTimingDemo {
    private static String normalize(String input) {
        if (input == null) {
            return "";
        }
        return input.trim();
    }

    private static int length(String input) {
        String normalized = normalize(input);
        return normalized.length();
    }

    public static void main(String[] args) {
        System.out.println(length(null));
        System.out.println(length("  Java  "));
    }
}
~~~

Có thể thực hiện theo thứ tự:

~~~bash
# 1. Mã nguồn tồn tại -> source-based check có thể bắt đầu.
# 2. Biên dịch để tạo class file.
javac -g CompilationTimingDemo.java

# 3. Quan sát cấu trúc bytecode đã tạo.
javap -c -p CompilationTimingDemo

# 4. Chạy chương trình để đối chiếu một số hành vi.
java CompilationTimingDemo
~~~

Kết quả chương trình dự kiến:

~~~text
0
4
~~~

### 8.1. Trước biên dịch, có thể kiểm tra gì?

Một source rule có thể đọc AST để thấy:

- `normalize` kiểm tra `input == null` trước khi gọi `trim()`;
- `length` gọi `normalize` rồi `normalized.length()`;
- Method `main` gọi `length(null)` và `length("  Java  ")`;
- Style/structural/API rules theo syntax.

Tuy nhiên, muốn khẳng định mọi đường trong `normalize` trả non-null, analyzer cần **phân tích luồng điều khiển**, không chỉ tìm chuỗi `"return"` trong file.

### 8.2. Sau biên dịch, có thể kiểm tra gì?

Lệnh `javap -c -p` hiển thị instructions, nhánh, lời gọi method và return. Một analyzer bytecode có thể dựng CFG tương ứng và lý giải:

~~~text
normalize:
    if input == null -> return empty string
    else -> input.trim() -> return

length:
    call normalize
    call String.length on returned reference
~~~

Thông tin line source có thể được hỗ trợ bởi debug metadata; một số tên local và cấu trúc syntax ban đầu không còn nguyên vẹn trong bytecode.

### 8.3. Không có một “thời điểm tốt nhất” cho mọi rule

Đối với formatting, đọc source có thể dễ hơn và rẻ hơn. Đối với những pattern ở JVM instructions, bytecode thích hợp hơn. Đối với một bug liên phương thức, chất lượng phụ thuộc **call graph, summary, abstraction và completeness**, không chỉ thời điểm chạy.

## 9. Generated code: phần thường bị bỏ quên

Một dự án có thể sinh Java source thông qua:

- OpenAPI/GraphQL/protocol generators;
- Annotation processors;
- ORM/serialization adapters;
- API clients hoặc code generation custom;
- Build plugins tạo wrappers và DTOs.

Ví dụ:

~~~text
src/main/java/
build/generated/sources/
build/classes/java/main/
~~~

Nếu source checker chạy **trước task tạo source**, generated files chưa tồn tại trong input. Nếu rule cần đánh giá generated code, phải chạy **sau generation** hoặc trong giai đoạn compiler khi các declarations tương ứng đã được sinh.

Ngược lại, một số dự án **cố ý loại generated code khỏi style checks** vì code do generator kiểm soát. Việc đó có thể hợp lý nhưng phải ghi rõ phạm vi và không áp dụng nhầm cho bug/security checks cần đánh giá runtime behavior của generated classes.

### 9.1. Annotation processing chạy trong compiler rounds

Một annotation processor có thể sinh source ở một round, và compiler xử lý những declarations được sinh ở round tiếp theo. Vì vậy, khẳng định rằng “mọi generated source đều tồn tại trước `compileJava`” là sai đối với nhiều pipeline dùng annotation processors.

Thực hành đúng phụ thuộc mô hình:

- Nếu generator là task riêng: source checker có thể phụ thuộc task generator.
- Nếu generator là annotation processor: cần hiểu khả năng tool quan sát các rounds và source được sinh.
- Nếu checker chỉ đọc `src/main/java`: dù compiler sinh code, checker có thể vẫn không bao phủ chúng.
- Nếu post-compile scanner đọc tất cả `.class`: có thể thấy generated classes, nhưng source mapping/retention có thể khác.

## 10. Compilation errors: fail fast và kết quả phân tích

Khi compilation thất bại, các trường hợp cần phân biệt:

| Loại phân tích | Có thể chạy khi `javac` fail? | Cần chú ý |
|---|---|---|
| Format/text/style | Nhiều tool có thể chạy | Parser có thể vẫn yêu cầu syntax hợp lệ |
| Source AST-only | Có thể nếu parser chấp nhận source | Không đủ chứng minh rule cần types |
| Source type-aware | Có thể không hoàn tất hoặc mất precision | Missing symbols/compile errors |
| Compiler-integrated | Có thể đã xuất một số diagnostics | Không đảm bảo rule chạy hết mọi phase |
| Bytecode của code mới | Không thể bảo đảm vì output mới chưa thành công | Bytecode cũ có thể còn |
| JAR scan | Chỉ khả thi nếu JAR tương ứng đã tồn tại | Cẩn thận JAR stale từ build cũ |

### 10.1. Build fail không có nghĩa không cần báo cáo

Nếu compilation fail, một CI pipeline vẫn có thể báo **style findings** và **compile errors** độc lập. Nhưng nó không nên tuyên bố bytecode security scan của commit hiện tại đã hoàn tất nếu không có `.class` mới.

Một báo cáo trung thực có thể là:

~~~text
Source checks: COMPLETE
Java compilation: FAILED
Bytecode checks: NOT_RUN_MISSING_INPUT
Overall analysis: INCOMPLETE
Quality gate: FAIL (compilation failure)
~~~

Điều này khác hoàn toàn:

~~~text
Java compilation: FAILED
Bytecode findings: 0
Quality gate: PASS
~~~

Dòng `0 findings` ở trường hợp sau có thể chỉ vì scanner **không được chạy**, không phải vì chương trình không có lỗi.
## 11. Tránh phân tích bytecode cũ (*stale artifacts*)

Giả sử người phát triển sửa `PaymentService.java` để khắc phục lỗi, nhưng trước khi biên dịch lại, một task post-compile quét `build/classes/java/main/PaymentService.class` từ lần build trước. Báo cáo có thể:

- Tiếp tục hiển thị lỗi cũ, dù source đã được sửa;
- Không phát hiện lỗi mới đã thêm trong source;
- Trỏ tới line number không còn đúng;
- Tạo baseline/fingerprint không khớp commit đang kiểm tra.

**Analyzer chạy thành công không chứng minh input của analyzer là bản mới nhất.** Nó chỉ chứng minh đã xử lý những bytes được cung cấp.

### 11.1. Các câu hỏi xác minh

1. `.class` được tạo từ **đúng commit/source tree** nào?
2. Compiler task vừa hoàn tất hay bị skip vì cache? Nếu cache, khóa cache có phản ánh đủ dependencies, compiler options và generated code?
3. Scanner đọc **đúng output directory** của source set tương ứng không?
4. Có class files tồn tại từ các lớp đã bị xóa/rename không?
5. Module JAR được phân tích có trùng JAR sẽ deploy không?
6. Report có ghi artifact version/digest để truy ngược không?

Một build system cấu hình đúng có thể dùng task inputs/outputs và cache để tránh biên dịch lại không cần thiết. **Không cần tắt cache một cách máy móc.** Điều cần làm là **chứng minh các dependency/caching rules bảo đảm tính tương ứng đầu vào–đầu ra**.

### 11.2. Xóa output cũ là biện pháp chẩn đoán, không phải kiến trúc

Nếu nghi ngờ cache hoặc output stale, một lần clean build có thể giúp kiểm tra. Nhưng nếu pipeline chỉ hoạt động đúng khi luôn clean mọi lần, nên điều tra **task dependencies, incremental inputs và artifact provenance**, vì những chỗ đó quyết định độ tin cậy lâu dài.

Đừng gọi một bước xóa rộng ngoài workspace, và đừng cho phép clean che lỗi cấu hình mà không có regression test.

## 12. Thứ tự Gradle: phụ thuộc output thay vì dựa vào tên task

Trong Gradle Java project, các task quen thuộc thường gồm:

~~~text
compileJava
classes
compileTestJava
testClasses
test
check
build
jar
~~~

Quan hệ thực tế phụ thuộc plugins và source sets. Một bộ check source-based như Checkstyle có thể có task riêng, trong khi checker bytecode như SpotBugs cần class files của source set tương ứng.

### 12.1. Ý tưởng kết nối nhiệm vụ

~~~text
generateSources (nếu có)
  -> compileJava
      -> classes
          -> bytecodeAnalysisMain

generateSources
  -> sourceAnalysisMain

compileJava
  -> compileTestJava
      -> testBytecodeAnalysis (nếu quét test classes)

sourceAnalysisMain + bytecodeAnalysisMain
  -> collectReports
      -> qualityGate
~~~

Sơ đồ là **wiring minh họa**, không phải task names tiêu chuẩn của một plugin cụ thể. Nhiều Gradle plugins đã tự khai báo quan hệ thích hợp; không thêm dependencies một cách mù quáng mà tạo vòng phụ thuộc.

### 12.2. Ví dụ aggregator Gradle Kotlin DSL mang tính minh họa

Nếu các plugins tương ứng đã tạo các tasks với tên ở dưới, có thể tổ chức một aggregator:

~~~kotlin
// build.gradle.kts (ý tưởng phụ thuộc task, không phải cấu hình đầy đủ)
tasks.register("codeQualityReport") {
    dependsOn("checkstyleMain", "spotbugsMain")
}
~~~

**Điều kiện quan trọng:** `checkstyleMain` và `spotbugsMain` chỉ tồn tại nếu plugins và source sets tương ứng tạo chúng. Cần kiểm tra task names và wiring trong dự án thật. `spotbugsMain` phải dùng class files đã biên dịch đúng version; `checkstyleMain` cần đúng source tree và configuration. Một aggregator chỉ gọi hai tasks **không tự đảm bảo hai báo cáo đã được tổng hợp thành một định dạng**: cần bước riêng để collect/normalize nếu mục tiêu là một báo cáo thống nhất.

### 12.3. `check`, `build` và quality gate

Trong Java Gradle project, `check` thường là lifecycle task cho verification, còn `build` thường phụ thuộc vào compile/assemble/check theo plugins. Tuy nhiên, **có plugin đã gắn analysis task vào `check`, có plugin yêu cầu cấu hình thêm**.

Để CI đáng tin, cần xác minh:

- Lệnh pipeline thực sự gọi task phân tích;
- Task không bị exclude/skip ngoài ý muốn;
- Build failure từ finding có được cấu hình theo policy không;
- Báo cáo được ghi ngay cả khi một checker fail nếu pipeline muốn thu thập đầy đủ;
- Khi một task báo failure, pipeline không tự chuyển thành PASS do `continue-on-error`.

## 13. Thứ tự Maven: sử dụng lifecycle phase có chủ đích

Maven có các phase trong default lifecycle, ví dụ:

~~~text
validate
generate-sources
process-sources
compile
process-classes
generate-test-sources
process-test-sources
test-compile
test
package
verify
~~~

Đây là thứ tự **theo lifecycle khi các phase được thực thi tới mốc tương ứng**; các goals được bind vào phase có thể khác nhau tùy packaging, plugins và configuration.

### 13.1. Cách suy luận thời điểm

- Rule cần source chưa generate: nếu chạy trước `generate-sources` sẽ thiếu input, cần chuyển sau generation.
- Rule dùng compiler symbols: nên gắn với compiler-aware frontend, không chỉ đặt bất kỳ plugin vào `validate` rồi mặc định đủ types.
- Rule dùng `.class`: cần hoàn thành `compile` cho code main cần kiểm tra.
- Rule kiểm tra test bytecode: cần hoàn thành `test-compile`.
- Tool cần JAR đóng gói: phải có `package` hoặc đầu ra tương đương.
- Quality gate tổng hợp nhiều loại report: thường hợp lý ở phase sau khi các scanners đã tạo reports, ví dụ một bước verification, nhưng cần căn cứ vào plugin cụ thể.

### 13.2. Phase thích hợp không thay thế plugin configuration

Một Maven plugin chạy ở `verify` vẫn có thể:

- Quét sai folder;
- Bỏ qua generated classes;
- Không thấy dependency JAR;
- Không xuất report vì cấu hình sai;
- Chỉ quét main code trong khi policy đòi test code.

**Mốc thời gian đúng chỉ là điều kiện cần** cho tool đủ input, chưa bảo đảm loại đầu vào, classpath và scope đúng.

## 14. Production classes, test classes và source sets

Một project có thể có:

~~~text
src/main/java/
src/test/java/
build/classes/java/main/
build/classes/java/test/
target/classes/
target/test-classes/
~~~

Những đường dẫn `build/...` thường thuộc Gradle và `target/...` thường thuộc Maven, nhưng có thể được tùy biến.

### 14.1. Nên quét main và test như thế nào?

| Property | Main code | Test code | Ghi chú |
|---|---|---|---|
| Java style/conventions | Thường bật | Có thể bật ruleset riêng | Test có cấu trúc đặc thù |
| Nullness/API misuse | Rất hữu ích | Hữu ích | Test code cũng có bug |
| Resource leaks | Hữu ích | Hữu ích | Test có thể làm rò file/socket |
| Security taint | Quan trọng theo entry points production | Tùy policy | Test-only sinks không giống exposure production |
| Generated bytecode | Tùy phạm vi runtime | Tùy nhu cầu | Có thể ảnh hưởng chương trình dù source sinh tự động |
| Test coverage | Cần test run/instrumentation | Cần test | Không đồng nhất với static analysis |

Không được ghép results của test classpath vào production call graph mà bỏ qua sự khác nhau trong dependencies/providers. Cũng không nên chỉ quét `main` rồi tuyên bố “tất cả Java của repository đã được kiểm tra”.

### 14.2. Đúng source set rất quan trọng

Giả sử post-compile checker chỉ nhận `build/classes/java/main`. Nó **không tự nhìn thấy** `build/classes/java/test`. Nếu một test helper có resource leak, checker không thể phát hiện khi không có test bytecode trong scope.

Một số IDE chỉ kiểm tra tệp đang mở và project index, nên scope có thể hẹp hơn build scan. Phải ghi rõ phạm vi trong report.

## 15. Thư viện: binary, source, signatures và summaries

Một compiler Java cần biết signatures/types từ dependencies. Một analyzer lại có thể cần nhiều thông tin hơn để trả lời một property.

| Điều analyzer có | Ví dụ thông tin | Rủi ro khi không đủ |
|---|---|---|
| Source thư viện | Method body, annotations, return paths | Có thể phân tích sâu nếu engine hỗ trợ |
| Bytecode JAR | JVM instructions, method/field descriptors | Bytecode model và call graph phải chính xác |
| Signatures | Method name/parameter/return types | Không đủ biết nullness/heap effects |
| Method summaries | Quan hệ input→return, side effects, sanitizers | Summary sai có thể tạo false negative |
| Không có dependency | Symbol unresolved | Cảnh báo không đáng tin hoặc analysis fail |

### 15.1. Một ví dụ method library chưa biết

~~~java
String token = ExternalSdk.fetchToken();
System.out.println(token.length());
~~~

Nếu chỉ biết return type `String`, analyzer không thể tự kết luận return non-null. Một nullness checker bảo thủ có thể gắn `MAYBE_NULL` và báo finding tiềm tàng.

Phân tích sau compile nhưng thiếu dependency body/summary vẫn có thể thiếu chứng cứ. Chạy **muộn hơn không tự giải quyết** một library boundary không được mô hình hóa.

### 15.2. Source-retention annotations

Một annotation được giữ lại chỉ ở source có thể không tồn tại trong `.class`. Nếu rule cần annotation ấy, source/compiler frontend có thể có lợi thế so với bytecode-only frontend, trừ khi tool có mô hình/hợp đồng bổ sung.

Ngược lại, một rule đặc biệt quan tâm bytecode runtime có thể thích phân tích `.class` thực được build với annotation processors/transformers đã áp dụng.

## 16. Thời điểm và khả năng phát hiện false positive/false negative

Chạy sai thời điểm có thể ảnh hưởng kết quả theo nhiều cách:

| Sai lệch | Hệ quả có thể | Cách kiểm chứng |
|---|---|---|
| Source checker trước generated source | Không thấy generated methods/calls | Đối chiếu source generation output |
| Checker type-aware thiếu classpath | Không phân giải API, overload, override | Xem unresolved symbols/diagnostics |
| Bytecode checker trước compile | Không có input hoặc dùng classes cũ | Đối chiếu compile task và timestamps/artifact provenance |
| Analyzer đọc JAR phiên bản cũ | Báo lỗi đã sửa hoặc bỏ qua lỗi mới | So dependency lock/digest |
| Checker source chỉ xem test hoặc main | Thiếu phạm vi còn lại | Ghi source set cụ thể |
| Compiler checker bị tắt do build flags | Thiếu warning kỳ vọng | Kiểm tra compiler options và tool execution |
| Generated code bị exclude rộng | Không thấy vấn đề runtime trong generated classes | Review exclusions theo loại rule |
| Taint tool thiếu JDBC summary | Bỏ sót source-to-sink | Xác minh API/source/sink models |
| Bytecode không có line debug metadata | Finding khó gắn lại source | Kiểm tra compilation debug flags |
| Rule được chạy trên mã chưa type-check | Có thể tăng false positive vì unknown types | Kiểm tra rule có cần semantic resolution không |

Không nên suy luận **mọi cảnh báo sai** do chạy sớm, hoặc **mọi cảnh báo bỏ sót** do chạy muộn. Độ chính xác còn phụ thuộc CFG, path sensitivity, heap abstraction, call graph và API summary.

## 17. Trường hợp bảo mật: source-to-sink xuyên module

Giả sử cấu trúc ứng dụng:

~~~text
web/
    Controller.handle(requestName)

service/
    NameService.normalize(rawName)

persistence/
    UserRepository.query(name)

JDBC library/
    Statement.executeQuery(sql)
~~~

Code minh họa:

~~~java
// Trong web layer, requestName được giả định là HTTP input.
void handle(Connection db, String requestName) throws SQLException {
    service.search(db, requestName);
}

// Trong service layer:
void search(Connection db, String rawName) throws SQLException {
    if (rawName != null) {
        repository.query(db, rawName.trim());
    }
}

// Trong persistence layer:
void query(Connection db, String name) throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement st = db.createStatement()) {
        st.executeQuery(sql);
    }
}
~~~

Đây là **ba mảnh code minh họa từ các lớp khác nhau**, không phải một file compile độc lập. Một security analyzer cần:

1. Source model: request parameter thực sự do bên ngoài kiểm soát;
2. Cross-module call graph: web→service→persistence;
3. Data-flow: actual/formal, `trim()` return và SQL concatenation;
4. Sink model: `Statement.executeQuery(String)` với SQL text argument;
5. API/heap summaries phù hợp, nếu có;
6. Đường CFG có thể thực thi.

### 17.1. Phân tích trước hay sau compile cho trường hợp này?

**Không thể quyết định chỉ dựa vào tên “taint analysis”.**

- Một engine source-based với đủ compiler symbols, method bodies và models có thể chạy trên source mà **không cần bytecode của từng lớp main**.
- Một engine bytecode-based có thể cần `.class` từ cả các modules và JAR dependencies sau compile.
- Một engine hybrid có thể dùng bytecode để dựng call graph và source locations để trình bày trace.

Chọn thời điểm bằng cách đọc **input contract của engine**. Nếu engine chỉ phân tích module `web`, nó có thể bỏ lỡ sink `persistence` dù chạy sau compile. Nếu engine chỉ phân tích `persistence` mà không biết HTTP source, nó cũng có thể bỏ lỡ đường nguồn.

### 17.2. Sửa đúng khác cách giấu finding

Đối với **SQL value**, dùng prepared statement:

~~~java
void query(Connection db, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, name);
        ps.executeQuery();
    }
}
~~~

Binding tách **giá trị dữ liệu** khỏi SQL syntax ở vị trí placeholder. Nếu rule vẫn báo raw SQL injection sau thay đổi, cần kiểm tra sink model hoặc đường khác thật sự nguy hiểm, không tự suppress toàn bộ rule.

## 18. Biên dịch source và phân tích bytecode có thể không tương đương 1–1

Một biểu thức source có thể được compiler biến đổi thành nhiều instructions:

- `try-with-resources` thành những đường cleanup/exception handling;
- `switch` thành lookup/table switch hoặc dạng tương đương;
- Lambda/method reference thành cơ chế liên quan `invokedynamic`;
- String concatenation thành bytecode phụ thuộc language/runtime/compiler;
- Generic types được xử lý theo erasure và có thể xuất hiện bridge methods;
- Inner/nested classes sinh thêm class files và metadata;
- Annotation processing sinh methods/classes không hiện trong source ban đầu.

Vì vậy, hai checker cùng kiểm tra “resource leak” nhưng ở AST và bytecode có thể thấy **những biểu diễn khác nhau**. Một checker không phải sai chỉ vì vị trí warning/trace khác; cần so **tính chất, chương trình được mô hình và đường thực thi**.

### 18.1. Debug info và source mapping

`javac -g` có thể tạo thông tin debug thêm để phân tích bytecode/`javap` hỗ trợ liên kết code. Nhưng đừng suy luận rằng mọi production class đều có local variable names hoặc mapping source đầy đủ.

Khi report chỉ còn class/method descriptor, cần dùng bytecode location hoặc mapping metadata chính xác. Không nên tự chế line numbers để tạo cảm giác trace đã xác minh.

## 19. Thu thập báo cáo: chạy ở đâu, tổng hợp ở đâu?

Một pipeline có thể cho source scanner và compiler chạy độc lập **khi inputs của chúng đã sẵn sàng**. Nhưng bước tổng hợp report phải chờ **cả hai phép phân tích đã hoàn tất hoặc đã báo trạng thái không thể chạy**.

~~~mermaid
flowchart TD
    S["Source scan"] --> A["Source report + execution status"]
    C["Compile"] --> B["Bytecode scan"]
    B --> D["Bytecode report + execution status"]
    A --> N["Normalize findings"]
    D --> N
    N --> G["Policy / baseline / suppression / gate"]
    G --> R["CI outcome + scope manifest"]
~~~

Những trường nên ghi:

- Tool name/version và rule/config versions;
- Input type: `source/AST`, `compiler integration`, `class/JAR`;
- Modules/source sets/classes thực sự được quét;
- Commit/build artifact và JDK/compiler target;
- Scanner status: completed, failed, skipped, timeout, partial;
- Finding identity/rule/severity/location/trace;
- Baseline/suppression/waiver policy và mốc tham chiếu;
- Những phần chưa được kiểm tra;
- Gate outcome và lý do.

Một report có cấu trúc như SARIF có thể hỗ trợ trao đổi findings giữa hệ thống nếu tool có khả năng xuất nó, nhưng **SARIF không tự chứng minh kết quả đúng hoặc đầy đủ**. Muốn gộp các scanner, phải tránh trùng lặp hoặc gộp nhầm findings khác nhau.

## 20. Chạy sớm để phản hồi, chạy muộn để xác minh artifact

Một chiến lược hợp lý thường chia thành hai lớp:

**Lớp phản hồi nhanh:**

- Source formatting/AST rules tại IDE hoặc pre-commit;
- Compiler diagnostics khi developer build local;
- Lọc vấn đề dễ sửa ngay;
- Không tuyên bố mức độ bao phủ toàn dự án khi chỉ quét file đang sửa.

**Lớp xác minh đầy đủ hơn:**

- Build/compile theo đúng toolchain và dependencies;
- Bytecode/JAR analysis sau khi outputs tương ứng sẵn sàng;
- Các rule liên phương thức hoặc security scanning cần artifact rộng;
- Tổng hợp reports, baseline comparison và quality gate;
- Ghi trạng thái incomplete nếu thiếu đầu vào hoặc bị timeout.

**Chạy source scanner sớm và bytecode scanner muộn không có nghĩa chúng phải phát cùng một tập findings.** Chúng thường kiểm tra những properties khác nhau và cần được đánh giá theo đúng input contract.
## 21. Một quy trình chọn thời điểm theo thứ tự câu hỏi

Thay vì hỏi “công cụ X nên chạy ở phase nào?” ngay lập tức, hãy trả lời theo thứ tự sau:

~~~mermaid
flowchart TD
    A["Rule cần đầu vào gì?"] --> B{"Cần JVM bytecode của target?"}
    B -->|Có| C{"Cần JAR đóng gói?"}
    C -->|Có| D["Chạy sau package artifact"]
    C -->|Không| E["Chạy sau compile tương ứng"]
    B -->|Không| F{"Cần compiler symbols/types?"}
    F -->|Có| G["Trong javac hoặc source check có semantic resolution"]
    F -->|Không| H["Có thể chạy trước compile"]
    H --> I{"Có cần generated source?"}
    G --> I
    I -->|Có| J["Sau generation hoặc compiler round phù hợp"]
    I -->|Không| K["Dùng source tree đã được xác định"]
    D --> L["Xác minh artifact, tool execution và report"]
    E --> L
    J --> L
    K --> L
~~~

Quy trình này trả lời **thời điểm tối thiểu về mặt input**, chưa quyết định mọi dependency của build. Ví dụ một scanner source không cần `.class` nhưng lại cần output của task `generateApiClients`. Vậy nó chạy **sau source generation nhưng có thể trước `compileJava`**.

### 21.1. Bộ câu hỏi thực hành trước khi cấu hình task

1. Tool đọc `.java`, AST, compiler state, `.class` hay JAR?
2. Nó cần classpath/module path hoặc source path đầy đủ ở mức nào?
3. Nó có cần compile generated code không?
4. Source set là `main`, `test` hay cả hai?
5. Chạy trên từng module hay cần cross-module call graph?
6. Analyzer có hỗ trợ Java/JVM target version hiện tại không?
7. Report gắn với commit, source revision hoặc artifact nào?
8. Công cụ trả gì khi compilation fails, missing dependencies hoặc timeout?
9. Policy CI có chấp nhận partial results không?
10. Gate cần đọc những output nào để đưa ra kết luận minh bạch?

### 21.2. Một tình huống thay đổi quyết định

Khi một rule ban đầu chỉ kiểm tra naming conventions, pre-compile scan là đủ. Sau đó nhóm thêm rule phát hiện một lời gọi overload nguy hiểm, cần type resolution. Cùng engine source-based nhưng **input contract đã thay đổi**: phải cung cấp symbols/classpath đủ hoặc chạy vào phase mà thông tin này sẵn có.

Do đó, không nên cố định “toàn bộ scanner phải chạy trước compile” chỉ vì một số rule của nó đọc source.

## 22. Mẫu báo cáo CI thể hiện đủ tính hoàn tất

Một bản ghi minh họa:

~~~yaml
static_analysis:
  commit: "<actual-commit>"
  jdk: "<actual-jdk>"
  build_artifact: "<actual-artifact-id>"
  scans:
    - name: "source-rules"
      input_kind: "java-source-and-ast"
      scope: "main-source-set"
      dependencies_ready: true
      status: "COMPLETED"
      findings: 4
    - name: "compiler-diagnostics"
      input_kind: "javac-frontend"
      status: "COMPLETED"
      findings: 2
    - name: "bytecode-rules"
      input_kind: "jvm-class-files"
      scope: "main-compiled-classes"
      required_dependency: "compileJava"
      status: "COMPLETED"
      findings: 1
  coverage:
    excluded_modules: []
    unscanned_source_sets: ["test"]
  gate:
    status: "FAIL"
    reason: "New finding exceeds project policy"
  proof_of_total_safety: false
~~~

Đây là **schema và số liệu giả định**, không phải format chính thức của một scanner hoặc Gradle/Maven plugin. Mục đích là thể hiện **từng bước có trạng thái riêng** và tránh quy đổi “task không chạy” thành “0 findings”.

Nếu `compileJava` thất bại, bản ghi bytecode scan phải chuyển thành một trạng thái như `BLOCKED_MISSING_INPUT` thay vì tự điền `findings: 0` và `status: COMPLETED`.

### 22.1. Phân biệt bốn kết luận

| Kết luận | Điều nó thật sự biểu thị |
|---|---|
| **COMPILE PASS** | Compiler đã hoàn tất và tạo output theo cấu hình |
| **ANALYSIS COMPLETE** | Analyzer đã xử lý phạm vi đầu vào được khai báo |
| **QUALITY GATE PASS** | Findings thỏa chính sách ngưỡng/ngoại lệ |
| **PROPERTY PROVEN SAFE** | Có chứng minh sound cho một property và assumptions cụ thể |

Bốn trạng thái không thay thế nhau. Ví dụ `javac` có thể biên dịch thành công mã chứa SQL injection, scanner có thể tìm finding, và quality gate có thể PASS nếu baseline đã chứa finding ấy. **Không bước nào tự chứng minh truy vấn không thể bị khai thác**.

## 23. Một số tình huống troubleshooting

### Tình huống A — Báo cáo SpotBugs không xuất hiện

**Quan sát:** source checks có kết quả, nhưng task bytecode không thấy `.class`.

**Điều tra:** compile task được gọi chưa, target output directory đúng chưa, source set đúng chưa, tool có bị skip, task dependency có khai báo hợp lệ không?

**Giải pháp theo nguyên tắc:** bảo đảm scanner nhận **class files mới và đầy đủ**; nếu compile fail thì báo `NOT_RUN` hoặc `BLOCKED`, không tạo report rỗng giả.

### Tình huống B — Source checker báo nhiều unresolved symbols

**Quan sát:** tên phương thức và imports không được phân giải, cảnh báo sai tăng sau khi tách module.

**Điều tra:** classpath/module path, project references, generated declarations, language level và build tool integration.

**Giải pháp:** bổ sung đúng semantic inputs hoặc chuyển checker tới giai đoạn có compiler symbols. Không nên suppress toàn bộ warnings chỉ vì cấu hình đầu vào chưa đúng.

### Tình huống C — Source generated bởi processor không được kiểm tra

**Quan sát:** production artifact chứa classes sinh tự động, source checker chỉ quét `src/main/java`.

**Điều tra:** source sinh ở task riêng hay annotation processor rounds? Source scanner có support generated directories/rounds? Policy có cần quét generated code không?

**Giải pháp:** nếu rule đòi quét source sinh, kết nối đúng generation stage; nếu đòi quét runtime bytecode, cân nhắc post-compile scan các generated classes; ghi rõ exclusions có chủ đích.

### Tình huống D — Finding trỏ tới mã cũ

**Quan sát:** code đã sửa nhưng warning cũ vẫn xuất hiện và line numbers lệch.

**Điều tra:** source/JAR version, compiled classes từ build cache, duplicate outputs, scanner input path, report artifacts và VCS revision.

**Giải pháp:** tái lập bằng build phù hợp, sửa task wiring/caching và gắn report với artifact đang deploy. **Không tự kết luận scanner là false positive** khi nó có thể đang phân tích đúng bytecode cũ.

### Tình huống E — 0 findings sau compilation error

**Quan sát:** Java compilation fail, bytecode check không chạy, quality gate hiển thị 0 findings.

**Điều tra:** pipeline có coi `SKIPPED` là thành công? Scanner task có execution status? Có `continue-on-error` che thất bại compile không?

**Giải pháp:** phân biệt lỗi build với kết quả phân tích và chặn hoặc đánh dấu incomplete theo policy. Không thể gọi 0 findings khi chưa chạy là bằng chứng an toàn.

### Tình huống F — Source report và bytecode report khác nhau

**Quan sát:** một tool báo method chứa `try-with-resources` an toàn, tool khác báo potential resource leak.

**Điều tra:** chúng có kiểm tra cùng resource lifecycle property không, có dùng cùng bytecode/version không, có model exceptional return và close operation không, có library contract đầy đủ không?

**Giải pháp:** so **ngữ nghĩa và chứng cứ**. Không mặc định post-compile chính xác hơn chỉ vì chạy muộn; cũng không mặc định source analyzer sai vì biểu diễn Java khác JVM.

## 24. Phương pháp kiểm thử pipeline theo *negative* và *positive* cases

Một cách chắc chắn để kiểm tra thứ tự thực thi là dùng những test fixtures có kỳ vọng rõ:

| Test case | Điều muốn chứng minh | Kết quả kỳ vọng |
|---|---|---|
| Source style issue trong `.java` | Source scanner được gọi và thấy source mới | Có style finding |
| Bytecode-detectable bug trong code main | `.class` mới được cung cấp cho scanner | Có finding tương ứng nếu rule hỗ trợ |
| Sửa bug sau lần compile đầu | Scanner không dùng class file stale | Finding cũ biến mất sau build phù hợp |
| Compile fail sau source change | Pipeline không dùng bytecode cũ làm kết quả mới | Bytecode scan BLOCKED/INCOMPLETE |
| Generated source chứa mẫu cần kiểm tra | Source generation ordering đúng | Rule thấy generated source nếu policy yêu cầu |
| Rule type-aware dùng dependency method | Classpath/symbol resolution đầy đủ | Không unresolved symbol giả |
| Test source chứa lỗi | Test scanner có input test classes | Có finding nếu policy bật test scan |
| Taint cross-module | Source/sink/call data flow được bao phủ | Có trace tiềm tàng nếu cấu hình engine hỗ trợ |
| Tool timeout | Pipeline không coi 0 results là 0 errors | UNKNOWN/PARTIAL được ghi |
| Finding nằm trong baseline | Gate phân biệt existing vs new | Không tính nhầm là finding mới |

**Không phải test fixture nào cũng được mọi tool báo**. Viết test dựa trên rule và phiên bản công cụ cụ thể, và giữ kỳ vọng chính xác theo property mà analyzer công bố hỗ trợ.

### 24.1. Đánh giá false positives/false negatives

Số findings chỉ có ý nghĩa khi so với các test có nhãn:

- **False positive:** tool báo khi property không bị vi phạm trong fixture.
- **False negative:** tool không báo một vi phạm mà rule được kỳ vọng nhận diện theo phạm vi kiểm tra.
- **Missing-input failure:** scanner chưa chạy hoặc không đọc đúng artifact; đây là lỗi pipeline, không thể coi như kết quả rule.
- **Unknown:** analyzer không đủ thông tin/hết ngân sách; không phải finding âm tính được xác nhận.

Đôi khi hai tool có chính sách **ưu tiên may-warning** khác nhau. Phải xem chúng có cùng định nghĩa property, assumptions và classpath không trước khi so precision.

## 25. Bài tập thực hành

### Bài 1 — Source style rule

Một checker chỉ cần dấu cách quanh toán tử trong `.java`. Có bắt buộc compile thành `.class` trước không? Đầu vào tối thiểu là gì?

### Bài 2 — Checker type-aware

Một rule muốn phân biệt `java.sql.Statement.executeQuery(String)` với một method `executeQuery` cùng tên do team tự viết.

**Hỏi:** Vì sao source tokens không đủ? Chạy trước compiler có được không?

### Bài 3 — SpotBugs trước compile

CI chạy bytecode checker trước `compileJava` và báo không có classes.

**Hỏi:** Có nên ghi `0 findings / PASS` không? Phải sửa thứ tự nào?

### Bài 4 — Generated source

Task `generateClient` tạo `GeneratedApi.java`, nhưng source analyzer chạy trước generator.

**Hỏi:** Nếu policy muốn quét generated source, cần đổi dependency/order gì?

### Bài 5 — Annotation processor

Một annotation processor sinh `AdapterImpl` trong lúc `javac` xử lý. Trước `compileJava`, file này chưa có.

**Hỏi:** Vì sao không thể mặc định source scanner trước compile sẽ quét được nó? Những lựa chọn nào?

### Bài 6 — Compiler diagnostics

Cần bật các cảnh báo raw/unchecked types của `javac`.

**Hỏi:** Đây thuộc pre, during hay post compilation? Vì sao?

### Bài 7 — Main vs tests

Bytecode scanner nhận `build/classes/java/main` nhưng không nhận `build/classes/java/test`.

**Hỏi:** Những kinds of findings nào bị bỏ qua? Cần dependency compile nào cho test scan?

### Bài 8 — Maven phase

Một plugin cần JAR artifact hoàn chỉnh, nhưng được bind vào `validate`.

**Hỏi:** Vì sao input chưa sẵn? Cần một mốc nào sau đó?

### Bài 9 — Stale bytecode

Developer sửa một nullness bug trong source, nhưng scanner vẫn quét JAR build từ commit cũ.

**Hỏi:** Có thể coi warning là false positive của analyzer không? Phải kiểm tra gì?

### Bài 10 — Build cache

Một compiler task được cache hit nhưng artifact digest khớp nguồn/dependencies và compiler options hiện tại.

**Hỏi:** Có cần bắt buộc clean build để kết quả hợp lệ không? Điều kiện nào quan trọng hơn?

### Bài 11 — Taint liên module

Input HTTP được lấy trong `web`, sink JDBC ở `persistence`. Analyzer chỉ quét `web`.

**Hỏi:** Chạy analyzer sau compile có tự đủ để phát hiện SQL injection không? Cần những mô hình/phạm vi gì?

### Bài 12 — Source vs bytecode annotations

Một nullness annotation có retention `SOURCE`, còn scanner chỉ đọc `.class`.

**Hỏi:** Có thể trông đợi scanner thấy annotation đó không? Hướng khắc phục có thể là gì?

### Bài 13 — Quality gate

Pipeline báo `COMPILE PASS`, `SOURCE ANALYSIS COMPLETE`, `BYTECODE ANALYSIS SKIPPED` nhưng `QUALITY GATE PASS`.

**Hỏi:** Có thể gọi đây là verification đầy đủ không? Nên ghi trạng thái gì?

### Bài 14 — Mất source mapping

Một bytecode report chỉ có class, method descriptor và instruction offset, không có line number.

**Hỏi:** Có thể tự viết một dòng source chính xác để kết luận không? Cần xác minh điều gì?

### Bài 15 — Chọn chiến lược

Dự án yêu cầu phát hiện nhanh style lỗi khi gõ code, kiểm tra compiler warnings khi build, và quét bytecode chính xác sau compile.

**Hỏi:** Hãy thiết kế ba bước tương ứng, nêu input và output chính.

### Bài 16 — Baseline và scanner skipped

CI có baseline 80 findings. Lần chạy mới analyzer bytecode bị timeout, hệ thống báo “0 new findings”.

**Hỏi:** Có thể kết luận code không thêm lỗi mới không? Cần trạng thái nào trong report?

### Bài 17 — Rule không có chứng cứ đủ

Source checker trước compile báo `MAYBE_NULL` vì dependency signatures chưa được phân giải; bytecode checker sau compile không báo.

**Hỏi:** Công cụ nào chắc chắn đúng? Cần đối chiếu những gì?

### Bài 18 — Artifact deploy

Dự án compile classes, sau đó một plugin biến đổi bytecode hoặc đóng gói/shade JAR.

**Hỏi:** Nếu muốn phân tích chính artifact sẽ deploy, nên chọn đầu vào và thời điểm nào? Khi nào phân tích `classes` vẫn hữu ích?

## 26. Gợi ý lời giải

**Bài 1.** Không. Source tokens/AST phù hợp đủ cho style rule. Phải xác minh parser hỗ trợ syntax và input source files có mặt.

**Bài 2.** Cần phân giải symbol/receiver type/overload. Có thể chạy trước emission `.class` nếu source analyzer có type resolution/classpath đủ, hoặc tích hợp trong compiler.

**Bài 3.** Không. Scanner thiếu input phải ghi BLOCKED/NOT_RUN/INCOMPLETE. Task post-compile phải phụ thuộc compilation output thích hợp.

**Bài 4.** Source scan phải dùng generated directory và phụ thuộc hoàn tất `generateClient` nếu muốn quét generated files.

**Bài 5.** Generated source sinh trong annotation processing rounds, nên chưa tồn tại trước compile. Có thể dùng checker/compiler integration quan sát rounds, hoặc kiểm tra generated outputs sau compilation, hoặc scan generated bytecode.

**Bài 6.** Trong biên dịch; `javac -Xlint` phát compiler diagnostics dựa trên parsing/type-checking và các quy tắc compiler.

**Bài 7.** Mọi finding ở test classes có thể bị bỏ sót. Cần test compilation output (thường sau `compileTestJava` hoặc `test-compile`) và test classpath tương ứng.

**Bài 8.** `validate` trước `compile/package`. Cần bind goal sau khi JAR được tạo, thường sau `package` hoặc mốc phù hợp với artifact thực.

**Bài 9.** Chưa. Scanner có thể đang đọc đúng JAR cũ; cần xác nhận commit/digest, task dependencies, output path và deployment artifact.

**Bài 10.** Không bắt buộc nếu cache key và provenance bảo đảm artifact phù hợp. Cần xác minh input/output/dependencies/compiler options đúng; clean build chỉ là bước kiểm tra khi nghi ngờ.

**Bài 11.** Không. Cần cả source framework, sink JDBC, actual/formal propagation, cross-module call graph, dependency/library summaries và scope chứa modules liên quan; thời điểm sau compile không tự tạo những mô hình này.

**Bài 12.** Không mặc định; retention SOURCE không được giữ thành metadata trong class file. Có thể phân tích source/compiler annotations hoặc cung cấp external contracts/models tương ứng.

**Bài 13.** Không. Post-compile scan skipped; gate PASS chỉ thể hiện policy của pipeline hiện tại, không phải hoàn tất toàn bộ checks. Nên ghi INCOMPLETE/BYTECODE_SKIPPED và xử lý theo CI policy.

**Bài 14.** Không. Cần debug info/source maps hoặc thông tin instruction mapping chính xác; không được bịa line. Có thể giữ bytecode location và yêu cầu truy vết artifact.

**Bài 15.** IDE/pre-commit source AST/style scan; `javac` với compiler diagnostics khi build; bytecode checker sau `compileJava` (hoặc after package nếu cần JAR). Mỗi bước xuất findings và trạng thái riêng.

**Bài 16.** Không. Timeout là UNKNOWN/PARTIAL; 0 new không hợp lệ để kết luận nếu scanner chưa hoàn tất. Baseline matching chỉ có ý nghĩa khi input và scan đầy đủ.

**Bài 17.** Chưa thể kết luận. So type resolution, exact caller/callee, source revision, artifact/JDK/classpath, nullness contracts, rule property, call graph và execution status. Một engine có thể báo conservative warning, engine khác có thể bỏ sót đường.

**Bài 18.** Muốn kiểm tra artifact deploy sau biến đổi, cần phân tích **JAR/class bytes sau transformation/packaging** theo tool input contract. Quét classes trước đó vẫn hữu ích để tìm lỗi gần source, nhưng có thể không bao phủ bytecode do plugin thay đổi.

## 27. Checklist trước khi đưa static analysis Java vào CI

1. **Property:** đang kiểm tra style, AST, compiler diagnostics, nullness, resource, taint hay bytecode behavior?
2. **Đầu vào:** `.java`, AST, symbols, generated source, `.class`, test bytecode hay JAR?
3. **Thời điểm:** input được tạo trước, trong hay sau compilation?
4. **Dependency graph:** task analysis phụ thuộc đúng task producer chưa?
5. **Compiler/JDK:** language level và target bytecode có hỗ trợ?
6. **Classpath/module path:** signatures và library summaries có đầy đủ?
7. **Generated code:** tool có bao phủ đúng phạm vi được yêu cầu?
8. **Main/test:** source sets và entry points có được chọn rõ ràng?
9. **Cross-module:** method calls/data flow qua các projects có được mô hình?
10. **Stale outputs:** report gắn với đúng commit/artifact?
11. **Scanner execution:** completed, skipped, blocked, timeout hay partial?
12. **Warnings:** rule IDs, severity, source/bytecode locations và traces có đủ?
13. **False positives:** có kiểm tra CFG/path correlation, summary, symbol resolution?
14. **False negatives:** có vùng code, JAR, source, sink hoặc class nào nằm ngoài scope?
15. **Baselines/suppressions:** có bị áp dụng sai trên reports mới không?
16. **Gate:** có tách compile failure, scan failure và policy failure?
17. **Reproducibility:** cùng versions/config/inputs có tạo kết quả tương đương?
18. **Report wording:** có tránh tuyên bố an toàn toàn hệ thống từ 0 findings không?

## 28. Tổng kết

- **Trước biên dịch:** phù hợp khi tool đọc source/tokens/AST và đã có mọi source cần thiết; nhiều rule type-aware vẫn cần symbols/classpath dù không yêu cầu `.class` của target.
- **Trong biên dịch:** phù hợp với compiler diagnostics, plugins và một số checker dựa trên type/symbol information hoặc annotation-processing context.
- **Sau biên dịch:** bắt buộc đối với analyzers yêu cầu JVM `.class` hoặc JAR. Cần xác minh classes mới và đúng artifact, không dùng output stale.
- **Generated sources** có thể xuất hiện trước compile hoặc trong annotation processing; thứ tự scanner phải theo đúng cơ chế sinh code.
- **Gradle/Maven tasks** cần được cấu hình theo *đầu vào và quan hệ phụ thuộc thực*, không chỉ dựa vào tên phase.
- **Main/test modules, dependencies và classpath** quyết định phạm vi, nhất là với source-to-sink security analysis.
- **Chạy sớm** tối ưu phản hồi; **chạy muộn** có thể xác minh compiled artifact; **không giai đoạn nào tự tốt nhất cho mọi rule**.
- **Compile PASS, scan COMPLETE, gate PASS và SAFE cho một property** là những kết luận khác nhau. Khi scanner thiếu input hoặc timeout phải báo không hoàn tất.
- Trong **IDE, build và CI**, cần lưu tool versions, input kinds, artifact provenance, exclusions, execution statuses, findings và policy decisions để báo cáo có thể kiểm toán.

**Câu hỏi then chốt:** “Để kiểm tra tính chất này một cách đáng tin, công cụ cần đúng loại dữ liệu nào — và thời điểm nào trong build tạo ra đầy đủ dữ liệu ấy cho đúng phiên bản chương trình đang được đánh giá?”




