# Đọc cùng một đoạn mã bằng hai công cụ có đầu vào hoặc mục tiêu khác nhau

> **Bối cảnh:** Bài thuộc chương **Thực hành tổng hợp** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào build, IDE, CI. Bài này hướng dẫn thực hành khi đưa **cùng một đoạn mã Java** qua hai công cụ nhưng mỗi công cụ có thể nhận đầu vào khác nhau hoặc trả lời một câu hỏi chất lượng khác nhau.

**Nguyên tắc cốt lõi:** Hai công cụ cùng đọc một đoạn mã không có nghĩa chúng đang phân tích cùng một đối tượng hoặc tìm cùng một loại lỗi. Một công cụ có thể đọc source/AST để tìm pattern và vấn đề cục bộ; công cụ khác đọc bytecode cùng dependency graph để theo luồng dữ liệu liên phương thức. Một công cụ có thể tập trung vào bug patterns, công cụ kia tập trung vào security taint. Hãy xác định **đầu vào, mục tiêu, phạm vi, bằng chứng và đơn vị so sánh** trước khi diễn giải kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao hai static analyzer cho kết quả khác nhau trên cùng một source file.
2. Phân biệt phân tích source/AST với phân tích bytecode và hiểu các loại thông tin mỗi đầu vào giữ lại hoặc làm mất.
3. Phân biệt công cụ có mục tiêu khác nhau như bug-pattern analysis, nullness analysis và security taint analysis.
4. Chuẩn bị source, build artifact, classpath và provenance để hai lần chạy có thể đối chiếu.
5. Đọc một đoạn Java qua hai góc nhìn: cú pháp/source-level và hành vi ở bytecode/dataflow level.
6. Đối chiếu finding bằng rule ID, property, method, operation, trace và source mapping thay vì chỉ dựa vào số lượng.
7. Phân loại finding thành true positive, false positive, false negative, duplicate, unknown hoặc out of scope.
8. Xác định khi nào có thể so sánh trực tiếp và khi nào phải đánh giá riêng theo từng mục tiêu.
9. Thiết kế bài thực hành với positive, negative và boundary cases cho cả hai công cụ.
10. Viết báo cáo kết quả có giới hạn rõ ràng và đề xuất cách tích hợp hai công cụ vào IDE, build và CI.

## 2. Vì sao cùng một mã có thể cho kết quả khác nhau?

Một lần phân tích có thể mô hình hóa như sau:

\[
R = Analyze(I, G, T, C, S)
\]

Trong đó:

- `I` — Input: source, AST, bytecode, JAR, generated code hoặc artifact;
- `G` — Goal: property/rủi ro mà công cụ muốn kiểm tra;
- `T` — Tool: engine, parser, compiler front-end và rule implementation;
- `C` — Context: classpath, API models, source/sink, method summaries và configuration;
- `S` — Scope: file, method, module, call graph, dependency hoặc toàn chương trình.

Chỉ cần một thành phần khác, kết quả có thể khác mà không có công cụ nào bị lỗi.

Ví dụ:
- Tool A đọc source và phát hiện chuỗi SQL được ghép bằng toán tử cộng.
- Tool B đọc bytecode, theo dữ liệu từ HTTP parameter qua helper đến JDBC execution sink.
- Tool C đọc source nhưng chỉ tìm null dereference trong method hiện tại.
- Tool D đọc bytecode nhưng tập rule của nó chỉ tìm API misuse, không có SQL taint rule.

Nếu A báo một cảnh báo còn B báo một trace, không thể kết luận B “tìm thêm một lỗi” nếu chưa kiểm tra hai cảnh báo có cùng property và cùng root cause hay không.

### 2.1. Hai trục phải tách riêng

| Trục | Các khả năng | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Đầu vào** | Source/AST, bytecode/classfile, JAR, source + bytecode | Tool thực sự đọc dữ liệu nào? |
| **Mục tiêu** | Style, bug pattern, nullness, taint/security, resource, API contract | Tool đang cố chứng minh điều gì? |

Một công cụ có thể đọc source nhưng làm taint analysis liên phương thức. Một công cụ khác có thể đọc bytecode nhưng chỉ tìm bug pattern cục bộ. Đừng suy ra mục tiêu chỉ từ loại input.

### 2.2. Ma trận ví dụ

| Công cụ giả định | Đầu vào | Mục tiêu | Evidence điển hình |
| --- | --- | --- | --- |
| Tool A | Java source/AST | Pattern/API misuse | Node AST, method call, source location |
| Tool B | Bytecode + classpath | Dataflow/security taint | Source → propagation → sink |
| Tool C | Java source + type model | Nullness | Abstract value, guard, dereference |
| Tool D | Bytecode/JAR | Bytecode bug patterns | Opcode, control flow, call target |

Tên Tool A/B/C/D chỉ là ký hiệu dùng trong bài, không đại diện sản phẩm cụ thể.

## 3. Xác định câu hỏi trước khi chạy công cụ

Không bắt đầu bằng “công cụ nào báo nhiều hơn?”. Hãy bắt đầu bằng câu hỏi có thể xác minh.

Ví dụ:

- Đoạn source có phép ghép chuỗi nguy hiểm khi tạo SQL không?
- Dữ liệu từ request có thể ảnh hưởng cú pháp câu SQL thực thi không?
- Có đường nào dereference một reference có thể null không?
- Một resource được tạo trong method có được đóng trên mọi đường thoát không?
- Bytecode có lời gọi API theo thứ tự sai không?
- Có thể truy vết finding từ classfile về đúng method/source line không?

Mỗi câu hỏi tương ứng với một property và evidence khác nhau.

### 3.1. Ghi rõ mục tiêu của từng công cụ

Trước khi chạy, tạo bảng:

| Thuộc tính | Tool A | Tool B |
| --- | --- | --- |
| Input | Source/AST | Bytecode/JAR |
| Goal | Phát hiện pattern ghép SQL | Taint flow tới JDBC sink |
| Scope | Một module | Nhiều module/callers |
| Rule/model | SQL concatenation rule | HTTP source + JDBC sink |
| Expected evidence | Vị trí phép nối chuỗi | Trace source-to-sink |
| Known limitation | Không chứng minh exploitability | Cần classpath và framework model |

Điền bằng cấu hình thực tế. Nếu chưa xác minh một giá trị, ghi `unknown` thay vì giả định.

## 4. Đoạn Java dùng xuyên suốt bài thực hành

Ta dùng một ví dụ nhỏ có hai vấn đề khác loại: dữ liệu request được ghép vào SQL và một giá trị có thể null được unbox.

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import org.springframework.web.bind.annotation.RequestParam;

final class AccountSearch {
    static int search(
            Connection connection,
            @RequestParam("name") String name,
            Integer maxRows) throws SQLException {

        int limit = maxRows;

        String sql =
                "SELECT id FROM accounts WHERE name = '" + name + "'";

        try (Statement statement = connection.createStatement()) {
            statement.setMaxRows(limit);
            statement.executeQuery(sql);
        }

        return limit;
    }
}
```

Đoạn code minh họa hai property:

1. **SQL injection:** nếu `name` đến từ request, nó được nối trực tiếp vào SQL text rồi gửi tới execution sink.
2. **Null unboxing:** nếu `maxRows` là null, phép gán sang `int` có thể ném `NullPointerException`.

Hai property này độc lập. Một tool chỉ có rule SQL taint có thể tìm vấn đề thứ nhất mà không báo thứ hai. Một tool nullness có thể tìm unboxing nguy hiểm mà không biết SQL injection.

### 4.1. Bản sửa SQL bằng parameter binding

```java
static void safeSearch(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM accounts WHERE name = ?";

    try (var statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
```

Input vẫn có thể không tin cậy. Khác biệt là nó được bind thành SQL value, không được diễn giải như một phần cú pháp câu lệnh.

### 4.2. Bản sửa null unboxing

```java
static int safeLimit(Integer maxRows) {
    if (maxRows == null) {
        return 100;
    }
    return maxRows;
}
```

Hoặc dùng một default có contract rõ ràng. Điều quan trọng là mọi đường tới phép unboxing phải chứng minh giá trị non-null.

## 5. Tool A đọc source/AST sẽ thấy gì?

Giả sử Tool A nhận Java source và xây Abstract Syntax Tree (AST).

Nó có thể nhìn thấy:
- Parameter `name`;
- Annotation `@RequestParam`;
- Biểu thức nối chuỗi với `+`;
- Literal chứa câu SQL;
- Method call `executeQuery`;
- Biểu thức unboxing `Integer` sang `int`;
- Vị trí dòng/cột gắn trực tiếp với source.

Nếu rule của A chỉ kiểm tra pattern nối chuỗi trong câu SQL, nó có thể báo tại biểu thức tạo `sql`. Nếu A có nullness rule, nó cũng có thể báo tại phép unboxing.

### 5.1. Ưu điểm của source/AST

- Giữ cấu trúc cú pháp, tên biến, annotation và source location;
- Dễ diễn giải cho developer;
- Có thể phát hiện style/API patterns trước compile;
- Có thể kiểm tra các cấu trúc source mà bytecode không giữ nguyên;
- Có thể chạy nhanh trên file hoặc module nhỏ.

### 5.2. Giới hạn thường gặp

- Chưa chắc đã có resolved call graph đầy đủ;
- Có thể không biết implementation của external method;
- Có thể không theo được dữ liệu qua module/JAR nếu thiếu model;
- Pattern cục bộ có thể báo quá rộng;
- Source chưa compile hoặc project model không đầy đủ có thể làm type resolution suy giảm.

### 5.3. Finding giả định từ Tool A

```text
Rule: SQL-STRING-CONCATENATION
Location: AccountSearch.java, expression creating sql
Evidence:
  SQL-like literal is concatenated with variable "name"
Interpretation:
  Dynamic SQL construction pattern detected.
Limit:
  This rule may not prove that "name" is untrusted
  or that the resulting string reaches an execution sink.
```

Finding này hữu ích, nhưng cần đọc đúng nội dung: nó phát hiện pattern ghép chuỗi. Nếu rule không theo source/sink, đừng mô tả lại thành “đã chứng minh SQL injection”.

## 6. Tool B đọc bytecode sẽ thấy gì?

Giả sử Tool B nhận classfile sau khi compile và classpath của ứng dụng.

Bytecode biểu diễn các thao tác JVM như:
- Load/store local variables;
- Invoke method;
- Construct object;
- String concatenation operations;
- Branch/jump;
- Boxing/unboxing-related calls;
- Exception handlers;
- Field access;
- Return.

Tool B có thể xây CFG từ instruction và dùng dataflow để theo abstract values qua các method.

Nó có thể:
- Resolve `executeQuery` thành JDBC sink;
- Dùng model của framework để nhận diện request parameter source;
- Theo giá trị `name` qua phép nối chuỗi;
- Theo string tới lời gọi thực thi SQL;
- Nhận diện unboxing hoặc lời gọi chuyển đổi có thể ném NPE;
- Phân tích caller/callee nếu có dependency và call graph.

### 6.1. Ưu điểm của bytecode analysis

- Phân tích artifact đã compile;
- Có thể kiểm tra JAR không có source;
- Có thể theo các method calls sau compile;
- Có thể thấy control flow và exception tables của classfile;
- Có thể tránh một số khác biệt do cú pháp source được compiler hạ xuống.

### 6.2. Giới hạn thường gặp

- Tên biến và cấu trúc source có thể bị mất;
- Source mapping phụ thuộc debug metadata;
- Generics thường bị type erasure;
- Lambda, bridge methods và synthetic methods làm call graph phức tạp;
- Reflection, dynamic loading và native methods có thể unresolved;
- Kết quả phụ thuộc classpath, compiler và artifact thực tế.

### 6.3. Finding giả định từ Tool B

```text
Rule: TAINT-SQL-EXECUTION
Source:
  AccountSearch.search parameter "name"
Propagation:
  String construction -> local "sql"
Sink:
  java.sql.Statement.executeQuery
Evidence:
  Untrusted value can influence executed SQL text
Status:
  Potential injection path
```

Nếu Tool B có source model cho `@RequestParam`, taint propagation và JDBC sink model, finding có thể đưa ra trace mạnh hơn pattern ghép chuỗi. Nếu source model không được nạp, Tool B có thể không tạo trace dù code vẫn có phép nối.

## 7. So sánh hai công cụ trên cùng ví dụ

Một kết quả minh họa:

| Vị trí/property | Tool A: source/AST pattern | Tool B: bytecode taint |
| --- | --- | --- |
| Ghép `name` vào SQL | Báo pattern nối chuỗi | Theo source → sink nếu model đầy đủ |
| `executeQuery` | Có thể nhận diện call syntax | Có thể resolve JDBC sink |
| `@RequestParam` | Nhìn thấy annotation | Cần framework/source model hoặc parameter metadata |
| Null unboxing `maxRows` | Có thể báo từ source/type | Có thể báo từ bytecode/value state |
| Caller ở module khác | Phụ thuộc project model | Phụ thuộc classpath/call graph |
| Vị trí source | Thường trực tiếp | Cần line/debug mapping |

### 7.1. Điều gì có thể kết luận?

Nếu A báo concatenation và B báo taint path:
- Có hai loại evidence bổ sung nhau;
- A cho biết source có pattern ghép chuỗi;
- B cho biết dữ liệu có thể đi từ source không tin cậy đến sink thực thi;
- Cần kiểm tra trace và contract để xác nhận property.

Không được đếm hai cảnh báo này thành hai lỗ hổng độc lập nếu chúng cùng root cause trong cùng một câu SQL.

### 7.2. Điều gì chưa thể kết luận?

Chưa thể kết luận:
- Tool B tốt hơn chỉ vì có trace;
- Tool A bỏ sót nếu rule của A không được thiết kế để làm taint;
- Một tool không báo nullness nghĩa là code chắc chắn non-null;
- Số findings nhiều hơn đồng nghĩa chất lượng tốt hơn;
- Hai kết quả tương đương chỉ vì chúng trỏ tới cùng method.

## 8. Khi hai công cụ có mục tiêu khác nhau

Không phải mọi khác biệt đến từ source so với bytecode. Hai công cụ có thể đọc cùng source nhưng kiểm tra hai property khác nhau.

Ví dụ:

| Tool | Goal | Câu hỏi |
| --- | --- | --- |
| Tool A | Bug-pattern/API misuse | Có gọi API theo pattern nguy hiểm không? |
| Tool B | Security taint | Dữ liệu untrusted có tới sink nhạy cảm không? |

Một finding về resource leak và một finding về SQL injection không phải hai câu trả lời cạnh tranh. Chúng là hai phát hiện khác loại.

### 8.1. Phân loại theo property trước khi so

Tạo nhóm:
- Correctness/bug patterns;
- Nullness and type contracts;
- Security taint;
- Resource lifecycle;
- Concurrency;
- API misuse;
- Maintainability/style.

Sau đó mới so các tool có cùng property hoặc cùng test objective.

### 8.2. Complementary coverage

Hai công cụ có thể bổ sung:
- Tool A phát hiện lỗi cục bộ;
- Tool B phát hiện flow liên phương thức;
- Tool C phát hiện dependency vulnerabilities;
- Tool D kiểm tra bytecode/API misuse.

Bộ công cụ tổng thể nên được đánh giá theo coverage của các rủi ro cần quản lý, không chỉ theo một bảng xếp hạng chung.

## 9. Chuẩn bị đầu vào để đối chiếu công bằng

Trước khi chạy, ghi một manifest cho mỗi tool.

```text
project_revision:
working_tree_state:
source_digest:
generated_source_digest:
artifact_digest:
jdk_runtime:
compiler_toolchain:
java_release:
build_tool_and_wrapper:
resolved_dependencies:
classpath_or_module_path:
analyzer_name_and_version:
rule_pack_version:
enabled_rule_ids:
custom_models:
configuration_digest:
analysis_scope:
analysis_mode:
cache_state:
report_schema:
scan_status:
skipped_or_unresolved:
```

### 9.1. Khóa source và artifact

- Dùng cùng commit;
- Ghi working tree clean/dirty;
- Build artifact một lần nếu hai tool có thể dùng chung artifact;
- Nếu mỗi tool cần build riêng, giữ cùng compiler/toolchain/options;
- Ghi digest của JAR/class directories;
- Lưu generated source và dependency manifest.

### 9.2. Source analyzer và bytecode analyzer không có cùng input literal

Tool A có thể đọc source tree; Tool B đọc class directory/JAR. Điều cần giữ tương đương là:
- Cùng source revision;
- Cùng build configuration;
- Cùng generated inputs;
- Cùng dependency versions;
- Cùng Java target;
- Artifact được tạo từ đúng source revision.

Đừng gọi đây là “cùng input bytes”. Hãy gọi là **cùng source-of-truth revision và build provenance**.

### 9.3. Bytecode phải đúng artifact

Kiểm tra:
- Classfile version;
- Compiler release;
- Debug/source attributes nếu cần line mapping;
- Shading/obfuscation;
- Instrumentation/weaving;
- Generated/processed classes;
- JAR contents;
- Dependency classpath.

Nếu Tool B đọc JAR cũ còn Tool A đọc source mới, kết quả không thể đối chiếu trực tiếp.

## 10. Source-to-bytecode mapping

Một finding ở bytecode cần được đưa về vị trí source để developer xác minh.

### 10.1. Metadata hữu ích

Classfile có thể chứa:
- LineNumberTable;
- SourceFile;
- LocalVariableTable;
- Method descriptors;
- Exception tables;
- Debug attributes tùy compiler options.

Các metadata này có thể thiếu hoặc bị loại bỏ trong production build.

### 10.2. Mapping có giới hạn

- Một source expression có thể tạo nhiều instructions;
- Compiler có thể inline/transform một số constructs;
- Synthetic/bridge methods không có source line trực tiếp;
- Lambda bodies có thể được chuyển thành synthetic methods;
- Generated code có thể trỏ tới file generated;
- Shading/obfuscation làm tên class/method thay đổi.

Do đó, line number là một manh mối, không phải toàn bộ identity của finding.

### 10.3. Đối chiếu bằng symbol và trace

Khi line khác nhau, so:
- Class/method descriptor;
- Operation hoặc sink;
- Rule/property;
- Source value/field;
- Call path;
- Bytecode/source artifact digest;
- Relevant code snippet;
- Source mapping confidence.

Nếu không thể map chính xác, ghi `source location unresolved`. Không tự gán line gần nhất rồi coi là chắc chắn.

## 11. Thực hành đọc finding theo cấu trúc

Mỗi finding nên được đọc theo một khung cố định.

| Thành phần | Câu hỏi |
| --- | --- |
| Rule/property | Tool đang kiểm tra lỗi nào? |
| Input evidence | Nó đọc source hay bytecode nào? |
| Trigger | Operation nào làm rule kích hoạt? |
| Source | Dữ liệu hoặc trạng thái bắt đầu ở đâu? |
| Propagation | Nó đi qua assignment/call/field nào? |
| Sink/operation | Hành vi nguy hiểm xảy ra ở đâu? |
| Guard/sanitizer | Có điều kiện an toàn nào đã được chứng minh? |
| Path/context | Đường đi có khả thi không? |
| Confidence/status | Confirmed, possible, unknown hay partial? |
| Location | Có map về đúng source revision không? |

### 11.1. Đọc Tool A

Với pattern rule, hỏi:
- Pattern có khớp đúng syntax không?
- Rule có resolve type/API không?
- Có phân tích caller hay chỉ method hiện tại?
- Có biết source có untrusted không?
- Có biết string đi tới sink không?
- Có negative case gần giống được loại trừ không?

### 11.2. Đọc Tool B

Với taint/dataflow rule, hỏi:
- Source model có đúng framework/API không?
- Propagation có giữ qua helper, field, collection không?
- Sink có thực sự thực thi dữ liệu không?
- Sanitizer/parameter binding được model đúng không?
- Call graph có unresolved target không?
- Trace có path condition và source location đáng tin không?

## 12. Chuẩn hóa findings mà không xóa mất khác biệt

Khi hai tool báo cùng một root cause, có thể nhóm chúng thành một issue tổng hợp, nhưng phải giữ provenance của từng finding.

### 12.1. Các trường chuẩn hóa

| Trường | Mục đích |
| --- | --- |
| Canonical issue key | Nhóm cùng root cause |
| Tool/run ID | Truy nguyên nguồn |
| Rule ID | Giữ semantics gốc |
| Property/category | So đúng loại rủi ro |
| Source revision/artifact | Xác định input |
| Class/method/operation | So vị trí logic |
| Source/sink/trace | So evidence |
| Location | Điều hướng review |
| Status/confidence | Giữ uncertainty |
| Suppression/baseline | Giải thích presentation |

### 12.2. Không gộp chỉ vì cùng file hoặc line

Hai findings trong cùng method có thể là hai lỗi độc lập:
- Một taint path đến SQL sink;
- Một null unboxing;
- Một resource leak trên exceptional exit.

Ngược lại, hai findings ở hai call sites có thể bắt nguồn từ cùng một bug trong helper. Gộp cần dựa vào root cause/property, không chỉ vị trí.

### 12.3. Giữ raw và normalized views

Báo cáo nên có:
- Raw findings của Tool A;
- Raw findings của Tool B;
- Normalized issues;
- Duplicate mapping;
- Unmatched findings;
- Unknown/unresolved cases.

Không xóa finding gốc khi tạo nhóm tổng hợp.

## 13. Phân loại kết quả: TP, FP, FN, duplicate và unknown

### 13.1. True positive

Finding chỉ ra vi phạm đúng property trong scope và có evidence đủ kiểm chứng.

### 13.2. False positive

Finding báo vi phạm nhưng điều kiện an toàn hoặc semantics chứng minh code không vi phạm property đã định.

Ví dụ: pattern SQL concatenation báo một chuỗi constant không bao giờ nhận dữ liệu untrusted. Nếu rule chỉ có mục tiêu pattern detection, đây có thể là expected pattern warning chứ không nhất thiết là bug. Nhãn phụ thuộc property đã chốt.

### 13.3. False negative

Có vi phạm đã được ground truth xác minh nhưng tool không báo trong scope, rule và điều kiện chạy được công bố.

Không gọi một case là FN nếu tool không được thiết kế để kiểm tra property đó hoặc input nằm ngoài scope.

### 13.4. Duplicate/correlated finding

Hai tool có thể báo cùng root cause bằng hai rule IDs khác nhau. Đây là duplicate ở issue-level nhưng vẫn là hai bằng chứng tool-level.

### 13.5. Unknown/incomplete

Thiếu classpath, source model, generated code, call target hoặc line mapping có thể khiến kết quả không đủ để phân loại. Giữ unknown thay vì ép thành TN/FP/FN.

## 14. Không so precision/recall nếu mục tiêu và mẫu khác nhau

Precision/recall chỉ có ý nghĩa khi:
- Property được xác định;
- Unit of analysis thống nhất;
- Ground truth độc lập;
- Scope và sample method rõ;
- Positive/negative cases được xử lý nhất quán.

Nếu Tool A kiểm tra code style còn Tool B kiểm tra SQL taint, không có một confusion matrix chung hợp lệ.

Nếu Tool A phân tích source còn Tool B bytecode nhưng cùng SQL property, có thể so trên một benchmark chung khi:
- Cùng source revision;
- Artifact được build từ revision đó;
- Ground truth của flow được xác minh;
- Cả hai tool đều được cấu hình để kiểm tra cùng property;
- Coverage/unknown được ghi riêng.

### 14.1. Ví dụ metric trên một benchmark SQL riêng

Giả sử benchmark có 10 positive flows và 12 negative flows đã xác minh:

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| TP | 7 | 9 |
| FN | 3 | 1 |
| FP | 4 | 2 |
| TN | 8 | 10 |
| Precision | 7/11 = 63,6% | 9/11 = 81,8% |
| Recall | 7/10 = 70% | 9/10 = 90% |
| FPR | 4/12 = 33,3% | 2/12 = 16,7% |

Đây là ví dụ tính toán, không phải kết quả của sản phẩm thật. Nếu Tool A không có SQL taint rule, không nên chấm nó là FN cho toàn bộ flow; nó có thể out of scope đối với property này.

### 14.2. Báo cả số đếm và tỷ lệ

Viết `9/11 TP/FP review` rõ hơn chỉ viết `81,8% precision`. Với mẫu nhỏ, số đếm, cách chọn mẫu và confidence quan trọng.

## 15. Bài thực hành có kiểm soát

### Bước 1 — Chuẩn bị repository và revision

Chọn một module Java có:
- Một entry point;
- Một helper;
- Một sink/API liên quan;
- Một test hoặc fixture;
- Dependency có thể resolve.

Ghi commit SHA và xác nhận working tree.

### Bước 2 — Chọn hai công cụ với vai trò rõ

Ví dụ:
- Tool A: source/AST analyzer, rule pattern SQL concatenation và nullness;
- Tool B: bytecode analyzer, taint rule HTTP source → JDBC sink.

Không cần hai tool có cùng architecture. Cần hiểu câu hỏi mỗi tool đang trả lời.

### Bước 3 — Khóa toolchain và build

Ghi:
- JDK chạy build;
- Compiler toolchain;
- Java release/target;
- Build wrapper;
- Dependencies/classpath;
- Generated source;
- Analyzer/rule/model versions.

Build artifact đúng revision cho bytecode analyzer.

### Bước 4 — Chạy Tool A trên source

Lưu:
- Source revision;
- AST/parser status;
- Rule IDs;
- Findings và source locations;
- Exclusions;
- Runtime và scan status.

### Bước 5 — Chạy Tool B trên bytecode

Lưu:
- Artifact digest;
- Classfile version;
- Classpath;
- Rule/model IDs;
- Source/sink trace;
- Unresolved calls;
- Source mapping;
- Completeness.

### Bước 6 — Đối chiếu từng finding

Tạo một dòng cho mỗi finding gốc. Gắn:
- Property;
- Root cause;
- Evidence;
- Status;
- Source location;
- Tool/run provenance.

### Bước 7 — Chạy negative fixtures

Sử dụng:
- PreparedStatement binding;
- Constant SQL;
- Log-only string;
- Null guard dominating dereference;
- Default value trước unboxing.

Mục tiêu là kiểm tra tool có phân biệt được pattern nguy hiểm với trường hợp hợp lệ.

### Bước 8 — Chạy positive mutations

Thay đổi một yếu tố:
- PreparedStatement thành Statement + concatenation;
- Thêm reassignment null sau guard;
- Bỏ resource close;
- Bỏ lower-bound check.

Xác nhận đúng rule phản ứng với mutation tương ứng.

### Bước 9 — Viết kết luận theo property

Không viết “Tool B tốt hơn” chung chung. Viết:
- Tool nào có evidence tốt cho SQL taint;
- Tool nào có evidence tốt cho nullness/API pattern;
- Mỗi tool bỏ sót hoặc không hỗ trợ điều gì;
- Những trường hợp nào unknown;
- Chi phí/runtime và khả năng tích hợp.

## 16. Bảng ghi nhận kết quả thực hành

Dùng bảng sau để tổng hợp:

| Case | Property | Expected | Tool A | Tool B | Evidence/notes |
| --- | --- | --- | --- | --- | --- |
| P-01 | SQL taint | Finding |  |  | Request value → SQL execution |
| N-01 | SQL taint | No finding |  |  | PreparedStatement bind |
| N-02 | SQL taint | No finding |  |  | Log-only string |
| P-02 | Nullness | Finding |  |  | Nullable Integer unboxing |
| N-03 | Nullness | No finding |  |  | Guard before unboxing |
| P-03 | Resource | Finding |  |  | Owned resource not closed |
| N-04 | Resource | No finding |  |  | Try-with-resources |
| P-04 | Array bounds | Finding |  |  | Index equals length |
| N-05 | Array bounds | No finding |  |  | Both bounds checked |

Các ô Tool A/Tool B cần điền bằng kết quả thật. Nếu tool không có rule tương ứng, ghi `Not supported/out of scope`; nếu tool không thể phân tích do thiếu input, ghi `Unknown/incomplete`.

## 17. Đánh giá quality và trade-offs

### 17.1. Detection quality

- Phát hiện đúng positive cases?
- Negative cases có bị báo sai?
- Có trace đủ để xác minh?
- Có bỏ sót do source/sink/model không?
- Có hiểu API/framework đang dùng không?

### 17.2. Input coverage

- Source set nào đã đọc?
- Bytecode/JAR nào đã đọc?
- Generated classes có được đưa vào?
- Dependency/call targets nào resolve?
- Có unsupported classfile hoặc syntax không?

### 17.3. Developer usability

- Finding có chỉ đúng method/line không?
- Trace có giải thích được root cause không?
- IDE feedback có đủ nhanh?
- Report có gắn commit/artifact?
- Reviewer có phân biệt possible với confirmed không?

### 17.4. Operational cost

- Runtime cold/warm;
- Memory;
- Build/CI budget;
- Model maintenance;
- Rule tuning;
- Duplicate triage;
- Report storage;
- License/hosting;
- Upgrade compatibility.

### 17.5. Kết luận theo vai trò

Một kết luận hợp lý có thể là:
- Tool A phù hợp làm feedback source-level cho developer;
- Tool B phù hợp deep taint analysis trên bytecode/build artifact;
- Hai tool bổ sung nhau;
- Chỉ một tool được dùng làm gate cho property có evidence đủ;
- Một số rule phải được đánh giá riêng do khác scope.

Đây là quyết định theo vai trò, không phải bảng xếp hạng tổng quát.

## 18. Tích hợp vào IDE, build và CI

### 18.1. IDE

Có thể dùng source analyzer để phản hồi nhanh khi gõ:
- Syntax/API misuse;
- Nullness cục bộ;
- Style/maintainability;
- Một số rule security source-level.

Cần đồng bộ rule profile hoặc ghi rõ rule chỉ chạy trong IDE.

### 18.2. Build

Build có thể:
- Compile source;
- Sinh generated code;
- Chạy source-based checks;
- Chạy bytecode analysis sau compile;
- Xuất report với revision/artifact digest.

Đảm bảo task ordering đúng: generated code và classfiles phải tồn tại trước khi analyzer cần đọc chúng.

### 18.3. CI

Một pipeline có thể gồm:

```mermaid
flowchart TD
    A["Checkout revision"] --> B["Resolve dependencies"]
    B --> C["Generate sources"]
    C --> D["Compile Java"]
    D --> E["Source/AST analysis"]
    D --> F["Bytecode analysis"]
    E --> G["Normalize and retain raw reports"]
    F --> G
    G --> H["Review findings and completeness"]
    H --> I["Apply property-specific quality gates"]
```

Không nên gộp tất cả findings thành một gate duy nhất nếu rule semantics, confidence và severity khác nhau. Gate phải biết scan complete hay partial.

### 18.4. Lưu provenance cho cả hai

Mỗi report cần ghi:
- Tool/version;
- Rule/model version;
- Source revision;
- Artifact digest nếu có;
- Analysis scope/mode;
- Skipped/unresolved/timeout;
- Report schema;
- Gate policy.

## 19. Các lỗi so sánh thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| So tổng finding count | Goals và granularity khác | So theo property và root cause |
| Coi source và bytecode là cùng input | Representation khác | Ghi source revision + artifact provenance |
| Cho rằng tool không báo là TN | Có thể rule không hỗ trợ hoặc scan incomplete | Ghi unsupported/unknown |
| Gộp hai cảnh báo cùng line | Có thể là hai property | So rule/property/trace |
| Gọi mọi concatenation là SQL injection | Chưa chứng minh untrusted source và sink | Theo source-to-sink |
| Bỏ qua compiler flags | Bytecode có thể khác | Khóa toolchain và build options |
| So line number trực tiếp | Mapping có thể lệch | So method, operation, trace, digest |
| Đánh giá tool theo một rule | Không đại diện toàn bộ năng lực | Pilot theo risk/property |
| Chỉ chạy positive cases | Không đo false positives | Thêm negative/near-miss |
| Dùng report dashboard thay raw report | Baseline/importer có thể ẩn findings | Giữ raw và normalized views |

## 20. Bài tập thực hành

### Bài 1 — Phân loại hai công cụ

Tool A đọc Java source và tìm chuỗi SQL được nối bằng `+`. Tool B đọc bytecode và theo HTTP parameter đến JDBC sink. Hãy ghi input, goal, scope và evidence của từng tool.

### Bài 2 — Cùng source revision có đủ không?

Tool A đọc source ở commit X. Tool B đọc JAR được build từ commit X nhưng dependency snapshot đã thay đổi. Có thể gọi đây là cùng điều kiện phân tích không? Vì sao?

### Bài 3 — Đọc finding của Tool A

Tool A báo `SQL-STRING-CONCATENATION` tại biểu thức nối chuỗi, nhưng không có source/sink trace. Hãy viết một kết luận chính xác và nêu điều chưa thể khẳng định.

### Bài 4 — Đọc finding của Tool B

Tool B có trace HTTP request parameter → helper → SQL string → `Statement.executeQuery`. Những bằng chứng nào cần xác minh trước khi kết luận SQL injection?

### Bài 5 — Khác mục tiêu

Tool A báo resource leak, Tool B báo SQL injection trên cùng method. Đây có phải bất đồng giữa hai tool không? Nêu cách phân loại.

### Bài 6 — Null unboxing

Trong ví dụ `int limit = maxRows;`, điều kiện nào có thể gây NPE? Source analyzer và bytecode analyzer có thể biểu diễn operation khác nhau thế nào?

### Bài 7 — Negative SQL case

Input được nối vào một chuỗi log, không đi tới SQL execution. Vì sao một rule tìm concatenation có thể báo, và một taint-to-SQL rule có thể im lặng?

### Bài 8 — Parameter binding

Giải thích vì sao `PreparedStatement` với placeholder bảo vệ value parameter, nhưng không thể dùng placeholder để thay thế trực tiếp tên bảng/cột.

### Bài 9 — Bytecode mapping

Tool B báo ở synthetic method của lambda và không có source line. Hãy nêu metadata và symbol/path cần dùng để tìm source expression tương ứng.

### Bài 10 — Classpath thiếu

Bytecode analyzer không resolve được implementation của helper. Kết quả không có taint finding nên được gắn nhãn nào? Cần bổ sung input gì?

### Bài 11 — Tool không hỗ trợ property

Tool A chỉ có style/API rules, không có SQL taint rule. Một positive SQL flow không được báo có phải false negative không? Giải thích theo scope.

### Bài 12 — Duplicate hay hai issue?

Tool A báo string concatenation; Tool B báo taint flow tới JDBC sink. Khi nào nên nhóm thành cùng root cause, và bằng chứng nào cần giữ riêng?

### Bài 13 — Precision/recall

Trên benchmark SQL có 10 positive và 12 negative cases, Tool B có TP=9, FN=1, FP=2, TN=10. Tính precision, recall và FPR.

### Bài 14 — So sánh không hợp lệ

Tool A kiểm tra 20 style cases; Tool B kiểm tra 20 SQL taint cases. Có thể tính một precision chung không? Cần chia benchmark thế nào?

### Bài 15 — Source và bytecode khác nhau

Tool A đọc source mới nhất; Tool B đọc JAR cũ. Nêu manifest/digest cần kiểm tra để xác định mismatch.

### Bài 16 — Generated code

Một source analyzer bỏ generated mapper, bytecode analyzer đọc class đã sinh. Nếu findings khác nhau, cần xác minh những task/metadata nào?

### Bài 17 — Finding ở line khác

Hai tool báo cùng method nhưng line khác nhau. Hãy liệt kê cách đối chiếu không dựa riêng vào line number.

### Bài 18 — Tạo positive mutation

Từ bản PreparedStatement an toàn, thay đổi tối thiểu nào có thể tạo SQL injection path? Expected result của mỗi tool phụ thuộc rule nào?

### Bài 19 — Tạo negative mutation

Từ SQL concatenation, hãy đề xuất sửa đổi dùng binding. Nêu điều kiện để test được xem là hợp lệ và analyzer đã thực sự chạy.

### Bài 20 — Báo cáo kết quả tổng hợp

Viết một báo cáo ngắn cho tình huống: Tool A source analyzer báo concatenation pattern; Tool B bytecode taint analyzer xác nhận source-to-sink; Tool B không resolve một helper ở module khác; cả hai cùng trỏ về một query. Nêu kết luận, unknown và bước tiếp theo.

## 21. Gợi ý đáp án và lập luận

- **Bài 1:** A input=source/AST, goal=pattern ghép chuỗi, evidence=AST expression/location. B input=bytecode + classpath, goal=taint source-to-sink, evidence=trace qua method đến JDBC sink.
- **Bài 2:** Chưa. Source revision giống nhưng dependency snapshot khác có thể đổi implementation/call graph/API model. Cần dependency coordinates/digests và build provenance.
- **Bài 3:** “Có phép ghép chuỗi trong SQL-like expression tại vị trí X.” Chưa thể khẳng định dữ liệu untrusted, query được thực thi hay exploitability nếu rule không chứng minh source/sink.
- **Bài 4:** Xác minh request source model, helper propagation, exact sink API, query execution path, sanitizer/parameter binding, feasible path và classpath completeness.
- **Bài 5:** Không. Hai finding kiểm tra hai property khác nhau. Phân loại theo resource lifecycle và SQL injection riêng.
- **Bài 6:** Khi maxRows null, Java unbox Integer thành int và ném NPE. Source analyzer thấy assignment/unboxing theo type; bytecode analyzer thấy instruction/call sequence tương ứng và abstract null state.
- **Bài 7:** Pattern rule có thể báo vì nhìn thấy phép nối; taint-to-SQL rule không báo vì không có execution sink. Đây là khác biệt goal, không tự động là mâu thuẫn.
- **Bài 8:** Placeholder bind giá trị dữ liệu tách khỏi SQL syntax. Identifier như tên bảng/cột là một phần cấu trúc query; cần allowlist/ánh xạ hằng, không nối trực tiếp input tùy ý.
- **Bài 9:** Xem SourceFile/LineNumberTable nếu có, enclosing class/method descriptor, invokedynamic/lambda synthetic mapping, bytecode call graph và source revision. Nếu mapping thiếu, giữ location unresolved.
- **Bài 10:** Unknown/incomplete. Cần JAR/classfile, dependency manifest, method summary hoặc model và rerun với classpath đầy đủ.
- **Bài 11:** Out of scope/not supported, không phải FN của mục tiêu đã công bố. Đánh giá khả năng SQL taint của Tool A là không áp dụng.
- **Bài 12:** Nếu cả hai cùng mô tả một query và một root cause, nhóm thành một issue; vẫn giữ raw rule IDs, trace, location và run provenance riêng.
- **Bài 13:** Precision = 9/(9+2) = 81,8%; recall = 9/(9+1) = 90%; FPR = 2/(2+10) = 16,7%. Chỉ trên benchmark SQL đã gắn nhãn.
- **Bài 14:** Không. Hai benchmark đo hai property khác nhau. Tính metric riêng và báo coverage/role của mỗi tool.
- **Bài 15:** Source SHA/commit, working tree, JAR SHA-256, build tool, JDK/compiler release, dependency manifest, generated outputs và timestamps.
- **Bài 16:** Generation task, processor version/options, generated source/class digest, task ordering, analyzer scope, source roots và classpath.
- **Bài 17:** Rule ID/property, class/method descriptor, operation/sink, source trace, fingerprint, source revision, artifact digest và mapping confidence.
- **Bài 18:** Đổi query thành placeholder và truyền input bằng setString; source model và JDBC sink model phải bật. Pattern rule có thể im lặng nếu hiểu binding; taint rule cần nhận diện binding semantics.
- **Bài 19:** Giữ source/caller/sink, thay concatenation bằng placeholder binding; xác nhận scanner parse/compile đầy đủ, đúng rule bật, không exclude và report status complete.
- **Bài 20:** Ghi A phát hiện syntax pattern, B xác nhận taint source-to-sink trên query; hai findings cùng root cause nên nhóm issue nhưng giữ evidence riêng. Helper unresolved tạo gap, vì vậy chưa tuyên bố toàn flow coverage; bổ sung dependency/model, rerun và review trace trước khi gate.

## 22. Checklist thực hành

### A. Xác định mục tiêu

- [ ] Đã ghi rõ input của từng tool?
- [ ] Đã ghi rõ property/goal của từng tool?
- [ ] Đã phân biệt source/AST với bytecode/JAR?
- [ ] Đã xác định scope, rule IDs và models?
- [ ] Đã ghi các unsupported/out-of-scope cases?

### B. Khóa đầu vào

- [ ] Cùng source revision và working tree state?
- [ ] Artifact được build từ đúng revision?
- [ ] JDK/compiler/release/build profile được ghi?
- [ ] Dependencies/classpath/module path được khóa?
- [ ] Generated source và post-processing được ghi?
- [ ] Artifact/source digests được lưu?

### C. Đọc và đối chiếu findings

- [ ] Property và rule semantics được xác minh?
- [ ] Source/propagation/sink/guard được đọc?
- [ ] Finding location có mapping đáng tin?
- [ ] Duplicate được nhóm theo root cause?
- [ ] Raw findings và normalized issues được giữ?
- [ ] Unknown/incomplete được tách khỏi TN/FP/FN?

### D. Đánh giá

- [ ] Positive/negative/boundary cases đã chạy?
- [ ] Ground truth độc lập và có evidence?
- [ ] Metric chỉ so trên cùng property/unit/scope?
- [ ] Coverage/completeness được báo?
- [ ] Runtime/triage/integration cost được ghi?
- [ ] Kết luận nêu rõ điều đã và chưa chứng minh?

## 23. Tổng kết

- **Cùng một source file không đồng nghĩa cùng một lần phân tích**: source, AST, bytecode và JAR là các representation khác nhau.
- **Input và goal là hai trục độc lập**. Phải biết tool đọc gì và kiểm tra property nào.
- **Source/AST thường giữ cú pháp và vị trí source tốt**, còn bytecode analysis có thể theo instruction, call graph và artifact đã compile; mỗi cách có giới hạn riêng.
- **Pattern finding không tự chứng minh security flow**. Cần source, propagation, sink và feasible path để kết luận taint issue.
- **Hai tool khác mục tiêu có thể bổ sung nhau**, không nhất thiết cạnh tranh.
- **Chuẩn hóa findings theo property/root cause nhưng giữ raw provenance**, trace và rule IDs của từng tool.
- **Chỉ so precision/recall khi property, benchmark, unit và ground truth tương thích**.
- **Unknown, unsupported và incomplete không phải TN**; thiếu dependency hoặc source mapping phải được ghi rõ.
- **Build provenance là điều kiện đối chiếu bytecode**: revision, compiler, dependencies, generated outputs và artifact digest.
- **Kết luận tốt mô tả vai trò của từng tool**, evidence, gap và bước tiếp theo, thay vì xếp hạng bằng raw finding count.

**Thuật ngữ:** source analysis, AST, bytecode analysis, classfile, JAR, source mapping, LineNumberTable, method descriptor, synthetic method, source, propagation, sink, taint analysis, bug-pattern analysis, property, root cause, ground truth, precision, recall, false positive, false negative, unknown, out of scope, artifact provenance, analysis completeness.

**Định hướng tham khảo:** Đối chiếu tài liệu của compiler/build tool và analyzer đúng phiên bản để hiểu source/bytecode input, classfile support, debug metadata, source/sink models, call graph và report semantics. Dùng Java Language Specification và JVM Specification khi cần xác minh hành vi source-to-bytecode. Các tên Tool A/Tool B và số liệu trong bài là ví dụ giảng dạy, không phải benchmark hay cam kết của sản phẩm cụ thể.
