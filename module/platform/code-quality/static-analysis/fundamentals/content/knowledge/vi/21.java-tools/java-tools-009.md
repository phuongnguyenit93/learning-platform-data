# Phối hợp công cụ để bổ sung phạm vi và giảm chẩn đoán trùng

## 1. Khi ba công cụ cùng báo một dòng mã

Một nhóm Java bật thêm phân tích tĩnh trong IDE, build và CI. Sau khi chạy, cùng phương thức `getUserName` có ba cảnh báo:

```java
static String getUserName(java.util.Map<String, String> users,
                          String id) {
    return users.get(id).trim();
}
```

Ba công cụ hoặc ba quy tắc khác nhau **có thể** cùng nhận thấy rằng `Map.get(id)` có khả năng trả `null`. Một công cụ cảnh báo về dereference nullable, một công cụ về hợp đồng return và công cụ khác cho rằng giá trị `id` cần được kiểm tra. Chúng có thể xuất hiện ở cùng dòng nhưng **không chắc là một lỗi giống hệt nhau**.

Nếu nhóm xem mọi cảnh báo là độc lập, dashboard bị tràn, việc sửa một bug đòi đóng nhiều issue. Nếu nhóm gộp tất cả vì “cùng file/cùng dòng”, một lỗi bảo mật hoặc một vi phạm hợp đồng khác có thể bị ẩn. Hai cực đoan đều làm giảm giá trị của static analysis.

**Bài toán đúng** gồm hai phần:

1. **Phối hợp các công cụ để mỗi công cụ bổ sung một vùng quan sát và kiểu suy luận.**
2. **Đối chiếu findings để gom những biểu hiện của cùng một nguyên nhân**, đồng thời giữ nguyên các vấn đề thực sự khác nhau.

Đây là bài **“Phối hợp công cụ để bổ sung phạm vi và giảm chẩn đoán trùng”**, thuộc chương **Công cụ Java**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần tìm hiểu phân tích tĩnh source và bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, quy tắc tìm lỗi và rủi ro bảo mật, false positive và tích hợp vào IDE, build, CI. Bài này nối những nguyên lý đó với hoạt động phối hợp **nhiều analyzer trên cùng dự án Java**.

### Kết quả học tập

Người học có thể:

- So sánh chức năng thường gặp của `javac`, Error Prone, NullAway/Checker Framework, PMD, SpotBugs, Checkstyle, Sonar Java và công cụ truy vấn bảo mật như CodeQL trong phạm vi hỗ trợ cụ thể.
- Lập một **ma trận phạm vi** theo source/AST, compiler/types, bytecode, liên thủ tục, bảo mật, style và kết quả runtime được kiểm thử.
- Phân biệt **hai cảnh báo trùng**, **hai biểu hiện của cùng nguyên nhân**, **hai lỗi độc lập cùng dòng**, và **một cảnh báo là hệ quả của cảnh báo khác**.
- Thiết kế cách chuẩn hóa findings mà vẫn giữ tool/rule ID, trace, classpath, version, độ tin cậy và trạng thái scan.
- Tránh lọc thô dựa trên số dòng, severity hoặc tên rule khác nhau giữa các analyzer.
- Tổ chức công cụ trong IDE, compile, build và CI có tính tái lập, tránh quá tải chẩn đoán nhưng không đánh đổi coverage.
- Kiểm chứng kết quả bằng ví dụ Java, unit test, MRE và quét lại sau khi sửa.

## 2. Không có một công cụ đơn lẻ đảm bảo mọi vấn đề

Static analysis là một họ kỹ thuật. Một công cụ chuyên compiler có thể biết kiểu và ràng buộc ngôn ngữ ngay trong quá trình biên dịch. Một công cụ phân tích bytecode có thể thấy lệnh JVM và lời gọi library đã biên dịch. Một công cụ taint có thể truy từ HTTP source tới SQL sink khi có đủ mô hình framework. Một công cụ style có thể phát hiện quy ước mã mà nullness checker không quan tâm.

```text
                Một dự án Java
                     |
       +-------------+--------------+
       |             |              |
       v             v              v
  Source/AST    Compiler/type     Bytecode/JVM
  & rules       & annotation      patterns
       |             |              |
       +-------------+--------------+
                     |
             Security/taint models
                     |
                     v
            Reports / diagnostics
                     |
                     v
       Normalize -> Triage -> Link findings
                     |
                     v
          Fix + Tests + Re-scan
```

Sơ đồ này **không** nói tất cả công cụ bắt buộc đi qua mọi bước, cũng không nói tất cả analyzer hỗ trợ taint liên thủ tục. Phạm vi thực phụ thuộc phiên bản, rule set, source/JDK level, classpath, generated code, framework models và cấu hình.

**Nguyên tắc:** chọn công cụ theo **lỗ hổng bao phủ cần bổ sung**, không chọn đơn thuần vì càng nhiều công cụ thì càng nhiều bảo đảm.

## 3. Phân vai các công cụ Java ở mức thực dụng

| Nhóm/công cụ | Đầu vào thường dùng | Điểm mạnh thường gặp | Giới hạn cần kiểm tra |
| --- | --- | --- | --- |
| **`javac` + `-Xlint`** | Source và thông tin compiler | Lỗi biên dịch, warning như unchecked/deprecation | Không phải hệ thống kiểm tra mọi bug hay security taint |
| **Error Prone** | Compiler integration và typed source | Một số bug patterns được phát hiện ngay compile | Cần plugin/checkers thích hợp; không mặc định hỗ trợ mọi rule |
| **NullAway** | Compile-time nullness checking (thường tích hợp cùng Error Prone) | Hợp đồng nullable/non-null trong vùng được cấu hình | Phụ thuộc annotated packages, contracts và giới hạn phân tích |
| **Checker Framework** | Java compiler với pluggable type checkers | Kiểm tra những thuộc tính kiểu/luồng dữ liệu theo checker sử dụng | Thiết lập annotation, checker và policy tương ứng |
| **PMD** | Java source/AST và thông tin hỗ trợ theo phiên bản | Quy tắc về mã nguồn, lỗi thường gặp, maintainability | Mức symbol/type resolution và call-flow thay đổi theo rule |
| **SpotBugs** | Java bytecode `.class`/`.jar` | Bug patterns trên bytecode, một số luồng dữ liệu JVM | Không tự thấy toàn bộ source intent/framework model |
| **Checkstyle** | Source Java | Quy ước style, bố cục, naming, maintainability policy | Chủ yếu không nhằm chứng minh security hoặc nullness |
| **Sonar Java / SonarQube** | Phân tích project theo analyzer, source và thông tin semantic được cấp | Rule chất lượng/bảo mật, issues và quality gate tập trung | Không tự bao hàm mọi kết quả của tool khác; phụ thuộc quality profile |
| **CodeQL for Java** | Cơ sở dữ liệu code và queries phù hợp | Truy vấn quan hệ, dataflow/taint và bảo mật khi được mô hình | Coverage phụ thuộc query suite, extraction và models |

**Bảng mô tả xu hướng sử dụng, không phải bảng cam kết tính năng của mọi bản phát hành.** Mỗi công cụ có thể bổ sung/chuyển rule giữa các phiên bản. Khi chọn tool, hãy kiểm tra **quy tắc thực tế có trong phiên bản được triển khai**.

### Vì sao Checkstyle vẫn có chỗ đứng?

Checkstyle không thay SpotBugs để phát hiện bug bytecode, nhưng nó giải quyết **quy ước mã có thể tự động hóa**. Khi style được xử lý riêng, nhóm có thể tập trung việc triage semantic/security vào những finding quan trọng hơn. Tuy nhiên không nên đánh đồng “không còn style issue” với “không còn lỗi runtime”.

## 4. Một ma trận coverage nên có những trục nào?

Không nên chỉ đánh dấu `✓` vào cột “có/không hỗ trợ nullness” rồi tin rằng đã đủ. Một ma trận tốt cần có **phạm vi và giả định**:

| Trục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Source/AST | Rule có nhìn đầy đủ cú pháp Java và generated source không? | Danh sách file/source set |
| Compiler types | Có giải được overload, generics, annotation, override không? | Compile/checker invocation |
| Bytecode | Có phân tích đúng classfile version và artifact đang deploy không? | `.class`/JAR/JDK được quét |
| Intra-procedural | Có xét CFG và các nhánh trong một method không? | MRE theo rule |
| Interprocedural | Có theo caller→callee qua module và thư viện không? | Method trace/call graph |
| Heap/alias | Có biết hai reference trỏ cùng object, field/collection thay đổi không? | Test/model cụ thể |
| Security taint | Có nhận nguồn HTTP, sink SQL/OS, sanitizer đúng ngữ cảnh không? | Source→sink trace |
| Framework | Có nhận DI, route, reflection, callback không? | Tool model và integration tests |
| Build scope | Có quét module/source set cần thiết không? | Logs, classpath, exclusions |
| Operational | Bao lâu, khả năng cache, fail policy và review noise? | CI measurement, issue history |

Một cell nên ghi theo mẫu `RuleSet/Version + Context + Supported/Unknown/Not In Scope`, thay vì tuyên bố chung “tool X bắt được mọi NPE”.

### Ví dụ đọc coverage đúng cách

Một lần SpotBugs không có findings về SQL injection **không** chứng minh SQL an toàn nếu phiên bản/ruleset/scope không có mô hình HTTP source–SQL sink đầy đủ. Tương tự, một nullness checker compile-time có thể bỏ qua package ngoài annotated scope.

**Coverage không được suy ra từ số warning.** Số finding thấp có thể phản ánh code tốt, hoặc **phân tích chưa bao phủ**.

## 5. Ba giai đoạn nên phối hợp: trước compile, khi compile, sau compile

```text
Edit source
   |
   +--> IDE quick inspections (feedback gần dòng mã)
   |
   v
Compile Java
   +--> javac type checks / -Xlint
   +--> Compiler-integrated checkers
   +--> Annotation processors/generation
   |
   v
Compiled classes + resolved dependencies
   +--> Bytecode analyzers (nếu được cấu hình)
   |
   v
Source/security/project analyzers (theo build lifecycle của từng tool)
   |
   v
Normalize + review + dedup + evidence
   |
   v
Tests / quality gate / release decision
```

Thứ tự là mô hình tham khảo. Một công cụ quét source có thể chạy **trước hoặc sau compile** tùy nhu cầu thông tin kiểu. Một scanner cần generated files và dependency graph phải chạy sau giai đoạn tạo đúng input. Một quality platform không nhất thiết là nơi **thực thi** tất cả analyzer.

### Phối hợp khác với thay thế

- `javac` phải compile hợp lệ; Error Prone không thay thế nghĩa vụ xử lý lỗi biên dịch.
- NullAway/Checker Framework bổ sung thuộc tính nullness/kiểu; SpotBugs có thể phát các pattern bytecode khác.
- PMD/Checkstyle giúp kiểm soát quy ước và những rule source phù hợp.
- Scanner tập trung có thể quản lý issue, nhưng không tự đảm bảo nhập/hiểu mọi report từ các công cụ khác.

Nếu pipeline dùng nhiều công cụ, tài liệu hóa **ai sở hữu rule gì** và **tại đâu một finding trở thành mục công việc**.

## 6. Bốn quan hệ thường bị gọi nhầm là “trùng”

### 6.1. Cùng một finding được xuất hiện hai lần

Ví dụ một SpotBugs report được import vào dashboard rồi report chính của SpotBugs cũng được đếm. Hai bản ghi có cùng nguồn, cùng rule, cùng vị trí và cùng trace; đây thường là **duplicate do nhập dữ liệu hai lần**. Giải pháp là xử lý cấu hình import/định danh, không phải suppress mã Java.

### 6.2. Hai rule mô tả cùng nguyên nhân

Một compile-time checker và một bytecode analyzer đều báo khả năng NPE ở cùng phép `Map.get(id).trim()`. Nếu cả hai gắn với **cùng đường lỗi và cùng cách sửa**, có thể nhóm thành **một công việc sửa** nhưng vẫn lưu hai findings gốc.

### 6.3. Hai biểu hiện của một nguyên nhân ở các vị trí khác nhau

Một method trả null trái hợp đồng làm nhiều caller bị NPE. Cảnh báo trên `return null` và tại một số dereference là **có quan hệ nhân quả**, không phải luôn là duplicate hoàn toàn. Có thể tạo một issue gốc và liên kết các triệu chứng. Việc sửa API contract/body có thể loại nhiều findings.

### 6.4. Hai lỗi độc lập trên cùng dòng

```java
// Ví dụ: cùng một statement có thể chứa null dereference
// và dùng dữ liệu không tin cậy để tạo SQL.
statement.executeQuery(prefix + userInput.trim());
```

Ở đây **NPE khi `userInput == null`** và **SQL injection khi ghép input vào query text** là hai thuộc tính khác nhau. Không thể xóa một finding chỉ vì chúng cùng dòng, cùng method hoặc cùng severity.

### Bảng phân loại

| Quan hệ | Có gộp thành một issue xử lý? | Có được xóa finding gốc? |
| --- | --- | --- |
| Bản ghi import trùng hệt | Thường có, sau khi xác minh provenance | Có thể loại **bản sao kỹ thuật**, giữ nguồn |
| Hai tool báo cùng lỗi theo cùng đường | Có thể, nếu bằng chứng đủ | **Không** xóa vết/cảnh báo thô |
| Nhiều triệu chứng của root cause | Liên kết dưới một issue chính | Giữ quan hệ symptoms và test |
| Hai lỗi độc lập cùng dòng | **Không** | Không |
| Hai findings giống mô tả nhưng khác input/path | Cần điều tra | Không tự gộp |

## 7. Tại sao không nên deduplicate chỉ bằng file và dòng?

Line number là thuộc tính vị trí **không ổn định**:

- Thêm comment phía trên làm line thay đổi dù bug không đổi.
- Một statement dài có thể chứa nhiều expression và rule khác nhau.
- Nhiều method overload trong cùng file có thể có finding gần nhau.
- Một tool chỉ báo ở caller, tool khác báo ở callee.
- Java compiler có thể tạo synthetic/bridge methods hoặc map bytecode line numbers khác source.
- Một finding interprocedural có trace dài, không gắn với một dòng duy nhất.

Ví dụ:

```java
return repository.query(request.getParameter("id")).trim();
```

Trên dòng này có thể có:

1. Rủi ro nếu `repository.query(...)` trả null và bị `trim()` dereference.
2. Rủi ro bảo mật nếu `repository.query` dùng HTTP parameter tạo SQL không an toàn.
3. Vi phạm hợp đồng API nếu query có thể trả null nhưng method lại hứa non-null.

Chúng **có thể liên quan**, nhưng khác rule và khác remedy. Gộp theo `(file,line)` sẽ che chi tiết cần sửa; dùng fingerprint của một vendor rồi coi đó là **định danh chuẩn liên-tool** cũng dễ sai.

## 8. Chuẩn hóa báo cáo nhưng giữ nguyên thông tin nguồn

Để so sánh findings, có thể tạo một **schema nội bộ**. Ví dụ minh họa, **không phải schema chính thức của SARIF/Sonar/SpotBugs**:

```json
{
  "tool": "Analyzer-A",
  "toolVersion": "example-version",
  "ruleId": "EXAMPLE_RULE",
  "artifact": "src/main/java/demo/Service.java",
  "className": "demo.Service",
  "methodSignature": "load(java.lang.String)",
  "primaryLocation": {
    "line": 42,
    "symbol": "value.length()"
  },
  "category": "null-dereference",
  "origin": "return-of-lookup",
  "sink": "dereference",
  "trace": ["lookup(id)", "value.length()"],
  "status": "needs-triage",
  "analysisScope": "main-source",
  "rawResultLink": "placeholder-reference"
}
```

Các chuỗi `Analyzer-A`, `EXAMPLE_RULE`, số dòng và `placeholder-reference` chỉ minh họa cấu trúc; **không phải một kết quả quét đã chạy**.

### Các trường nên luôn giữ

- **Tool identity:** tên đầy đủ, phiên bản, plugin và rule ID thật.
- **Source identity:** artifact/commit, module, source set, compiler target và analysis scope.
- **Location:** file, class, method, expression; nếu có cả logical/physical location thì giữ cả hai.
- **Evidence:** message, trace, source/sink, path condition, optional code-flow.
- **Disposition:** finding được xác minh hay đang điều tra, có suppression/baseline hay không.
- **Provenance:** đường mở kết quả gốc, task CI, report file và thời gian quét.

Không nên **chỉ lưu record đã deduplicate** rồi xóa các kết quả gốc; nếu thuật toán nhóm sai, mất nguồn để tách issue.

## 9. SARIF giúp liên thông nhưng không tự giải quyết trùng lặp

**SARIF** là định dạng chuẩn hóa kết quả phân tích tĩnh dưới dạng JSON. Trong hệ sinh thái công cụ, một số tool có thể xuất SARIF trực tiếp hoặc thông qua adapter/converter. Nhưng:

- Không phải mọi công cụ/phiên bản hỗ trợ SARIF giống nhau.
- Các rule IDs khác nhau **không tự được ánh xạ** thành cùng một khái niệm.
- Code flow, severity và fingerprints là những trường có thể có hoặc thiếu.
- Một converter có thể làm mất thông tin trace/annotation/module.
- Hai kết quả cùng định dạng vẫn có thể là **hai lỗi khác nhau**.

```text
Tool A report ----\
Tool B report -----+--> Normalization (nếu hỗ trợ)
Tool C report ----/           |
                              v
                       Common schema/SARIF
                              |
                              v
                     Semantic correlation
                              |
                              v
                    Triage + linked findings
```

**Định dạng chung chỉ là bước đầu.** Việc kết luận trùng đòi kiểm tra **ngữ nghĩa rule và đường nguy hiểm**, không chỉ so sánh trường JSON.

### Severity là một thang đo, không phải định danh

Một issue “High” của tool A không luôn tương đương “High” của tool B. Một analyzer có thể dùng confidence/prioritization, công cụ khác dùng severity hoặc policy gate. Khi chuẩn hóa, ghi rõ **cách ánh xạ** và giữ severity gốc để reviewer còn truy nguyên.

## 10. Thuật toán nhóm findings nên bảo thủ

Mục tiêu là **giảm nhiệm vụ trùng**, không làm biến mất lỗi độc lập. Một quy trình an toàn:

```text
1. Thu reports nguyên bản
2. Ghi source commit + tool/config + scan completion
3. Normalize path, class, method, rule category
4. Tìm candidate pairs theo module + vùng mã
5. So:
   - Cùng loại thuộc tính bị vi phạm?
   - Cùng root cause, source/sink, cùng đường thực thi?
   - Một fix hợp lý có loại cả hai?
   - Có khác quyền, dữ liệu, thread hoặc exception path?
6. Nếu chắc chắn -> nhóm để triage chung, giữ findings con
7. Nếu chỉ gần giống -> đánh dấu "related", không gộp cưỡng bức
8. Nếu độc lập -> giữ hai issues
9. Sau fix -> chạy lại từng analyzer và đối chiếu
```

**Không cần viết bộ dedup tự động phức tạp trước khi có tiêu chí xác minh.** Với dự án nhỏ, review thủ công trên nhóm findings candidate thường an toàn hơn một thuật toán “cùng dòng = một issue”.

### Ba cấp quan hệ gợi ý

| Quan hệ | Hành động quản lý |
| --- | --- |
| **EXACT_DUPLICATE** | Bỏ bản nhập lặp, liên kết cùng bản ghi nguồn |
| **SAME_ROOT_CAUSE** | Tạo issue sửa chung, giữ mọi findings/report nguồn |
| **RELATED_BUT_DISTINCT** | Liên kết tham chiếu, giữ issue riêng |

Nếu thiếu code-flow, classpath hoặc contract, dùng `NEEDS_REVIEW` thay vì tự gán SAME_ROOT_CAUSE.

## 11. Định danh ổn định qua refactor: không có khóa thần kỳ

Một issue tracker cần nhận diện “cùng bug sau khi thêm vài dòng code”. Có thể xem:

- Định danh module/repository và **commit** được quét.
- FQN của class và chữ ký method (bao gồm overload).
- Loại thao tác nhạy cảm: dereference, SQL execute, resource close…
- Cấu trúc AST/bytecode quanh sink (nếu công cụ cung cấp).
- Source/sink pairs hoặc call trace.
- Rule ID và fingerprint **gốc của tool**.

Nhưng mỗi thuộc tính có giới hạn:

- Refactor chuyển method làm FQN thay đổi.
- Compiler có thể tạo bridge/lambda names khác.
- Một phép fix làm trace rút ngắn nhưng root cause vẫn tồn tại ở chỗ khác.
- Generated code line mapping có thể khác nhau giữa các lần build.
- Hash text có thể đổi khi format mà ngữ nghĩa không đổi.

Vì vậy **khóa định danh chỉ tạo candidate matching**, còn việc gộp hoặc đóng finding cần bằng chứng từ scan và review. Đặc biệt đừng dùng duy nhất **SHA của dòng source** để quyết định issue nào đã được fix.

## 12. Ví dụ đối chiếu hai tool báo cùng NPE

```java
static int size(java.util.Map<String, String> labels, String id) {
    String value = labels.get(id);
    return value.length();
}
```

Một checker ở mức source có thể coi `Map.get` trả nullable. Một analyzer bytecode có thể dựa vào pattern dereference một giá trị có thể null. Giả sử **cả hai thật sự phát findings** trong cùng bản build:

| Thuộc tính | Finding A | Finding B |
| --- | --- | --- |
| Tool | Compile-time checker | Bytecode analyzer |
| Rule | Nullable dereference | Possible null dereference |
| Method | `size(Map,String)` | `size(Map,String)` |
| Value | Kết quả `labels.get(id)` | Kết quả `labels.get(id)` |
| Dangerous operation | `value.length()` | `value.length()` |
| Counterexample | Map không có key `id` | Map không có key `id` |
| Fix theo contract | Xử lý nullable result | Cũng vậy |

**Nếu** thông tin thật xác nhận mọi hàng quan trọng, có thể nhóm dưới **một root cause**. Không cần hai ticket sửa hai lần cùng `size`; nhưng vẫn lưu Finding A/B để kiểm tra cả hai rule sau fix.

### Một fix khả dĩ

```java
static int sizeOrZero(java.util.Map<String, String> labels,
                      String id) {
    String value = labels.get(id);
    return value == null ? 0 : value.length();
}
```

Đây là fix **chỉ khi hợp đồng nghiệp vụ muốn “không có giá trị → 0”**. Nếu thiếu key phải là lỗi, hãy ném exception rõ ràng hoặc đổi return type. Không áp dụng `0` máy móc chỉ để xóa warning.

### Xác minh sau fix

Chạy lại compile-time checker **và** bytecode analyzer cùng scope. Nếu một tool vẫn báo, điều tra liệu có finding tương tự ở caller khác, analyzer mất precision hay report dùng bytecode cũ. **Không auto-close tất cả** chỉ vì một tool đã im lặng.

## 13. Ví dụ hai lỗi khác nhau trên cùng dòng

```java
// Chỉ minh họa hình dạng một dòng có hai rủi ro; muốn biên dịch
// cần request, statement và cấu hình JDBC thích hợp.
statement.executeQuery("SELECT id FROM users WHERE name = '" +
    request.getParameter("name").trim() + "'");
```

Phân tích độc lập:

1. Nếu `getParameter("name")` có thể null và không có guard thích hợp, gọi `trim()` có thể NPE.
2. Nếu giá trị HTTP được ghép vào văn bản SQL rồi gọi `executeQuery`, có nguy cơ **SQL injection**.

Đặt cả hai cùng một nhóm “untrusted input problem” là **quá thô**. Sửa NPE bằng `Objects.requireNonNull` không tự ngăn injection; sửa SQL bằng `PreparedStatement` không tự bảo đảm parameter null phù hợp hợp đồng.

**Vì vậy:** hai findings có thể có **cùng nguồn HTTP** nhưng khác sink/thuộc tính và cần test độc lập. Khi gộp theo root cause, phải chứng minh **một hành động sửa thực sự giải quyết cả hai**, không chỉ sửa một triệu chứng.

## 14. Ví dụ cảnh báo hợp đồng ở callee và NPE ở caller

```java
// @NonNull minh họa một annotation do checker hỗ trợ.
@NonNull
static String findName(boolean exists) {
    return exists ? "Alice" : null;
}

static int consume(boolean exists) {
    return findName(exists).length();
}
```

Trong đoạn minh họa, annotation phải được định nghĩa/import từ thư viện nullness đúng thì mới biên dịch. Giả sử checker hiểu hợp đồng **return non-null**:

- **Finding A:** `findName` vi phạm hậu điều kiện khi `exists=false`.
- **Finding B:** `consume` có thể NPE nếu kết quả thật trả null.

Hai finding **liên quan nhân quả**, nhưng chúng không phải cùng một sự kiện. Có thể **sửa `findName` để giữ đúng contract** hoặc **sửa hợp đồng và caller phù hợp**. Đóng Finding B chỉ dựa vào annotation sai là nguy hiểm: có thể một tool đã tin contract mà bỏ sót NPE.

### Gắn quan hệ issue

```text
Root: contract/body mismatch in findName
  |
  +--> Finding A: contract violation in callee
  |
  +--> Finding B: NPE risk in caller
```

Lưu cả hai để test hậu điều kiện và test đường gọi. Đây là **root-cause linking**, không phải xóa dữ liệu gốc.

## 15. False positive không được xác nhận bằng biểu quyết số đông

Giả sử ba công cụ báo possible NPE và một tool không báo. Có thể là:

- NPE thật, tool thứ tư không có rule phù hợp.
- Ba công cụ cùng kế thừa một library model quá bảo thủ.
- Một công cụ giữ được path condition nên nhận ra guard loại trừ NPE.
- IDE/CI quét ba source sets khác nhau.

**“Ba công cụ đồng ý” không phải chứng minh hình thức.** Các công cụ có thể dùng chung compiler front-end, annotation hoặc giả định thư viện. Tương tự, “một tool không báo” không phủ định hai finding khác.

### Cách xác minh đúng

1. Lấy **một finding cụ thể**, xác định giá trị/sink/điều kiện.
2. Dựng CFG và path condition tối thiểu.
3. Kiểm tra contracts, alias và exception edges.
4. Tái hiện bằng một input/test nếu lỗi có thể quan sát.
5. Xác minh **scope và bộ model** của từng analyzer.
6. Chỉ khi có bằng chứng, phân loại true positive/false positive/unknown.

**Không có warning** cũng không phải bằng chứng an toàn: có thể tool đã thiếu classpath, bị timeout hoặc loại module khỏi scan.

## 16. Phối hợp không làm mất những đường phân tích đặc thù

Một số rule liên quan đến:

- **Intraprocedural CFG:** một dereference nằm sau điều kiện null.
- **Interprocedural call graph:** caller truyền dữ liệu tới helper/library.
- **Heap và alias:** một method sửa object được đọc ở call site khác.
- **Exception flow:** stream mở trước câu lệnh có thể ném.
- **Taint analysis:** HTTP source tới SQL/OS sink qua nhiều lớp.
- **Concurrency:** các thread truy cập shared state không đồng bộ.

Nếu một tool không có interprocedural model cho framework, nó không thể tự bổ sung thiếu hụt chỉ bằng việc có nhiều analyzer khác được cài. **Phối hợp hiệu quả phải xác định đường nào do tool nào nhìn được**, rồi giữ lại finding độc nhất thay vì gộp cho “đẹp”.

### Ví dụ resource leak và exception

```java
static byte[] read(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.readAllBytes(); // Stream không được đóng.
}
```

Một công cụ có thể báo “resource leak”; công cụ khác có thể báo “resource not closed on exceptional path”. Hai cảnh báo có thể liên quan tới **một ownership/lifecycle problem** nhưng cũng có thể mô tả hai đường khác nhau. Fix bằng `try-with-resources` nên được kiểm tra trên **đường bình thường lẫn đường ném ngoại lệ**.

## 17. Cộng thêm checker có thể tăng precision hoặc tăng noise

Phối hợp nhiều tool đem lại cả lợi ích và chi phí:

| Lợi ích | Rủi ro |
| --- | --- |
| Nhận diện thêm loại bug | Nhiều issue cùng nguyên nhân |
| Một rule source bổ sung rule bytecode | False positive do model khác nhau |
| Lỗi được phát hiện sớm trong IDE | IDE và CI cấu hình lệch |
| Có quality gate rõ ràng | Suppression rộng để đạt gate xanh |
| Coverage thêm framework/security | Scan nặng, timeout, report chưa hoàn thành |
| Có tín hiệu độc lập xác minh finding | Cả hai tool có thể dùng cùng giả định sai |

**Tối ưu không chỉ là “làm số warning thấp nhất”**. Mục tiêu là **chi phí phát hiện và sửa một lỗi thực thấp hơn**, trong khi coverage và khả năng tái lập tăng lên.

### Một cách đánh giá công cụ mới

Thay vì bật toàn bộ rule rồi đếm issues, chọn một bộ **fixture/bug cases có kết luận**:

- Ca có lỗi thật và ca an toàn sát nhau.
- Ca thuộc đúng scope Java/JDK/framework của dự án.
- Ca khác biệt về nullness, collection, stream, taint hoặc concurrency.
- Ca có dependency/generic/annotation thực tế.

So sánh tool mới có phát hiện **vấn đề chưa được tool hiện tại bao phủ** hay chỉ tăng issue trùng, và thời gian CI có chấp nhận được không.

## 18. Một Java lab độc lập để thử kết quả từ nhiều tool

Tạo file `JavaToolsCollaborationLab.java`. File **biên dịch được bằng JDK chuẩn**, cố ý chứa một method không an toàn và có phiên bản sửa tương ứng; không cần thư viện bên ngoài:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class JavaToolsCollaborationLab {
    private JavaToolsCollaborationLab() {}

    // Đường lỗi: Map.get có thể trả null nếu id không có trong map.
    static int unsafeLength(Map<String, String> labels, String id) {
        return labels.get(id).length();
    }

    // Hợp đồng mẫu: thiếu id được xem như chuỗi rỗng.
    static int safeLength(Map<String, String> labels, String id) {
        String value = labels.get(id);
        return value == null ? 0 : value.length();
    }

    // Hợp đồng khác: thiếu id là lỗi ở boundary.
    static int strictLength(Map<String, String> labels, String id) {
        String value = Objects.requireNonNull(
            labels.get(id), "Missing label");
        return value.length();
    }

    static void demo() {
        Map<String, String> labels = new HashMap<>();
        labels.put("ok", "ready");

        System.out.println(safeLength(labels, "ok"));
        System.out.println(safeLength(labels, "missing"));
        System.out.println(strictLength(labels, "ok"));

        try {
            unsafeLength(labels, "missing");
        } catch (NullPointerException ex) {
            System.out.println("unsafe NPE reproduced");
        }

        try {
            strictLength(labels, "missing");
        } catch (NullPointerException ex) {
            System.out.println("strict boundary rejected missing label");
        }
    }

    public static void main(String[] args) {
        demo();
    }
}
```

Biên dịch và chạy:

```bash
javac JavaToolsCollaborationLab.java
java JavaToolsCollaborationLab
```

Kết quả dự kiến:

```text
5
0
5
unsafe NPE reproduced
strict boundary rejected missing label
```

**Giải thích:**

1. `unsafeLength` thực sự có một input gây NPE: map không có key `"missing"`.
2. `safeLength` có hậu điều kiện không ném NPE do **kết quả `Map.get` null** khi map/reference và đối số phù hợp theo giả định; vẫn có thể ném NPE nếu `labels == null`, nên contract phải nói rõ precondition.
3. `strictLength` cố ý ném NPE tại boundary khi key không tồn tại. Đây là **hành vi fail-fast**, không đồng nghĩa “mọi input đều được chấp nhận”.
4. Một checker báo cùng `unsafeLength` với tool khác có thể được nhóm sau khi kiểm tra source/sink/counterexample; **không giả định mọi tool chắc chắn báo**.

Mã mẫu không khẳng định chương trình đã được quét bằng SpotBugs/PMD/NullAway. Để thử một tool thật, phải cấu hình plugin và ruleset đúng với version dự án.

## 19. Viết bộ test bảo vệ cả fix lẫn phân loại finding

Với JUnit Jupiter (cần dependency/test runner phù hợp), ta có thể tạo test dùng phương thức trong lab. Đặt test cùng package nếu method còn package-private:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Map;

final class JavaToolsCollaborationLabTest {
    @Test
    void normalKeyWorks() {
        assertEquals(5, JavaToolsCollaborationLab.safeLength(
            Map.of("ok", "ready"), "ok"));
    }

    @Test
    void missingKeyUsesZeroFallback() {
        assertEquals(0, JavaToolsCollaborationLab.safeLength(
            Map.of("ok", "ready"), "missing"));
    }

    @Test
    void unsafeVersionHasCounterexample() {
        assertThrows(NullPointerException.class,
            () -> JavaToolsCollaborationLab.unsafeLength(
                Map.of("ok", "ready"), "missing"));
    }

    @Test
    void strictVersionRejectsMissingKey() {
        assertThrows(NullPointerException.class,
            () -> JavaToolsCollaborationLab.strictLength(
                Map.of("ok", "ready"), "missing"));
    }
}
```

Nếu mục tiêu bài toán là **thay `unsafeLength` bằng bản sửa** và không còn dùng method lỗi, thì test mong đợi NPE chỉ phục vụ **MRE trước sửa**, không nên giữ thành contract regression của method đã sửa. Hãy chuyển test sang **kỳ vọng hợp đồng mới**, sau đó quét lại các analyzer liên quan.

### Test cho dedup không chỉ là test Java runtime

Một suite kiểm tra hệ thống chuẩn hóa báo cáo còn cần input mẫu gồm:

- Hai bản ghi giống hệt (exact duplicate).
- Hai tool khác rule nhưng cùng một NPE và cùng counterexample.
- Một NPE và một SQL injection trên cùng dòng.
- Hai NPE ở hai call paths độc lập.
- Một finding sau khi đổi số dòng nhưng vẫn cùng root cause.

Kỳ vọng: chỉ những trường hợp có bằng chứng giống nhau được nhóm; tất cả findings con phải **còn truy xuất được**.

## 20. Phối hợp analyzers với kiểm thử: hai kênh chứng cứ

Static analyzer có thể báo một đường **có khả năng lỗi** mà chưa cần chạy input thật. Unit/integration test kiểm tra **những trạng thái thực thi đã chọn**. Chúng bổ sung nhau:

| Chứng cứ | Ví dụ | Có thể kết luận |
| --- | --- | --- |
| Compiler diagnostic | Unchecked cast ở một statement | Có phép cast không được type system kiểm tra đầy đủ |
| Nullness checker finding | Có dereference của giá trị maybe-null | Trong mô hình checker có đường nguy hiểm |
| Bytecode analyzer finding | Pattern nguy hiểm trong class file | Mã bytecode có pattern theo rule/model |
| Runtime unit test | `unsafeLength` ném NPE với key thiếu | Có counterexample cụ thể |
| Integration test | Controller→service→repository xử lý input | Hành vi của đường chạy đã kiểm tra |
| Formal/path proof | Path condition nguy hiểm UNSAT | Đường cụ thể không khả thi **theo mô hình và giả định** |

Không sử dụng “nhiều tool cùng đồng ý” thay cho một **counterexample hoặc chứng minh đường đi** khi cần quyết định đúng/sai. Ngược lại, không coi một unit test pass là phủ định một analyzer cảnh báo về đường chưa được test.

## 21. Cách thiết kế một finding triage board dùng chung

Một bảng triage có thể quản lý **một issue sửa** liên kết nhiều analyzer findings:

| Trường | Mục đích |
| --- | --- |
| Root cause key | Định danh nhóm vấn đề do team quản lý |
| Category | Nullness, resource, taint, type safety, concurrency... |
| Affected artifact | Module, class, method và commit |
| Primary mechanism | Ví dụ `Map.get` nullable → dereference |
| Child findings | Tool, rule ID, original location và report |
| Evidence | CFG/trace, MRE, runtime test, contracts |
| Verdict | True positive, false positive, unknown, accepted risk |
| Fix owner | Ai chịu trách nhiệm xử lý |
| Fix/mitigation | Code change, model update, test, exception record |
| Verification | Tool A/B re-scan và tests |
| State | Open, fixing, verified, reopened, etc. |

Các nhãn trạng thái là **gợi ý quy trình**, không phải cấu hình có sẵn của một công cụ cụ thể. Một hệ thống issue tracker có thể lưu một issue chính và các finding liên kết mà không cần xây mới nền tảng triage.

### Liên kết thay vì xóa

```text
Work item: Java null dereference in Service.size
  |
  +--> Source analyzer finding (rule A)
  +--> Bytecode analyzer finding (rule B)
  +--> Regression test (missing key)
  +--> Fix commit
  +--> Re-scan results from both analyzers
```

Reviewer nhìn được **nguyên nhân** và **bằng chứng của từng tool**. Nếu một analyzer phát lại finding trong build sau, issue có thể được mở lại với nguyên nhân rõ ràng.

## 22. Quality gate: tránh đếm hai lần nhưng không bỏ lỡ lỗi

Một pipeline có thể chọn:

1. **Compile/test must pass:** lỗi biên dịch và unit test fail không được xem là warning thông thường.
2. **Security policy:** findings có độ nghiêm trọng cao cần triage theo rule riêng; không gộp để làm nhẹ rủi ro.
3. **Unique root cause tracking:** dùng để ước lượng số công việc sửa, không thay thế raw finding coverage.
4. **New issue policy:** chặn vấn đề mới theo ruleset, có baseline cho legacy code nếu được phép.
5. **Scan completion:** nếu scanner hỏng, timeout hoặc thiếu artifact, không coi “0 findings” là pass.

### Chọn số liệu đúng mục đích

| Chỉ số | Dùng để | Không nên dùng để |
| --- | --- | --- |
| Raw findings theo tool | Theo dõi output/coverage của từng analyzer | Đếm chính xác số bug độc lập |
| Unique root-cause work items | Lập kế hoạch sửa, tránh double-count | Chứng minh không còn lỗ hổng |
| Verified true positives | Ước lượng giá trị của rules | Khẳng định không có false negatives |
| False-positive rate trên mẫu đã triage | Điều chỉnh rules/config | Áp dụng như tỷ lệ toàn codebase nếu mẫu thiên lệch |
| Scan coverage/completion | Kiểm tra phạm vi và khả năng tin report | Chứng minh mọi execution path được mô hình |
| Median time to triage/fix | Đo hiệu quả quy trình | Thay thế severity/risk assessment |

Một dashboard tốt **hiển thị song song** raw findings và grouped issues, có thể mở vết nguồn. Chỉ hiện một con số “total bugs” sau dedup thường gây hiểu lầm.

## 23. Chính sách rule ownership: công cụ nào là kênh chính?

Khi cùng một loại rule có ở hai tool, team có thể chọn **primary reporting channel** cho một nhóm vấn đề, nhưng chỉ sau khi đánh giá coverage.

Ví dụ nguyên tắc:

- **Compiler correctness:** `javac` là ngưỡng bắt buộc, không coi finding compile error là issue tùy chọn.
- **Specific type/nullness contracts:** Checker đang được triển khai đầy đủ là kênh feedback sớm trong compile.
- **Bytecode-specific patterns:** SpotBugs báo thêm các pattern mà compiler checker chưa bao phủ.
- **Source maintainability:** PMD/Checkstyle theo rule được chọn, tránh hai nhóm style checks y hệt.
- **Security source-to-sink:** chọn rule/model có đủ framework/dependency coverage; giữ các finding độc lập.
- **Central dashboard:** tổng hợp trạng thái và liên kết, không tự thay thế tất cả scanner chuyên dụng.

Đây là **đề xuất phân vai** chứ không phải khuyến cáo tool nào luôn vượt trội. Có những rule cụ thể mà hai tool bổ sung nhau rõ rệt; loại bỏ một tool chỉ vì trùng vài cảnh báo có thể làm mất vùng khác.

### Không suppress một tool chỉ để đạt “single source of truth”

Nếu compiler checker và SpotBugs cùng báo NPE, tốt hơn là **liên kết kết quả trong triage board**. Suppress SpotBugs hàng loạt để chỉ còn NullAway có thể làm mất các NPE từ vùng code **không thuộc phạm vi NullAway**. “Single source of truth” nên là **cơ sở quản lý issue**, không nhất thiết là **duy nhất một công cụ được phép báo**.

## 24. Lỗi thường gặp khi ghép source và bytecode reports

### Source line và bytecode line không khớp

Compiler tạo bytecode có line number table theo cách mapping source→bytecode, và một statement có thể sinh nhiều lệnh. Method lambda, default/bridge method, synthetic helper và code generated có thể làm location không khớp 1–1.

### Source chưa biên dịch lại

Tool source quét commit mới, nhưng bytecode scanner lấy artifact cache từ commit cũ. Cả hai reports có vẻ là cùng PR nhưng **không cùng một chương trình**.

### Cấu hình release khác

`javac --release`, JDK toolchain và bytecode version có thể làm API/classfile khác; một analyzer không hiểu feature mới có thể bỏ code hoặc lỗi parsing.

### Missing dependency

Một tool có classpath đầy đủ, tool còn lại không phân giải được base class/annotation. Kết quả khác nhau có thể do **unknown method targets**, không phải do bản chất lỗi đã biến mất.

**Trước khi dedup**, xác nhận cả hai reports tham chiếu **cùng commit, cùng module/artifact, cùng compiler output tương ứng**.

## 25. Build Maven: phối hợp theo vòng đời thay vì lệnh giả

Trong Maven, nhiều công cụ tích hợp qua **plugin goals** và có thể gắn vào lifecycle phù hợp. Một cách bố trí khái niệm:

```text
validate
   -> source/style checks được cấu hình

compile
   -> javac, annotation processors, Error Prone/checkers nếu tích hợp

test
   -> unit tests / test classes

verify
   -> các analyzer và kiểm tra chất lượng cần thiết đã cấu hình
```

Lệnh chung:

```bash
mvn verify
```

**Quan trọng:** `mvn verify` chỉ chạy những goals/checkers **thật sự được khai báo và bind** trong POM/profile của dự án. Lệnh này **không mặc định chạy PMD, SpotBugs, NullAway, Error Prone hay Sonar**.

Để xác minh, xem:

- Plugin/version và execution phase.
- Effective POM, active profiles và dependency scopes.
- Compiler plugin/toolchain và source/target/`--release`.
- Task có chạy trên main source, test source hay cả hai?
- Scan có nhận đúng output JAR, test data, generated sources và annotation processor artifacts không?

Không đưa ví dụ version/plugin configuration chưa kiểm chứng vào production rồi tuyên bố đã bật checker.

## 26. Build Gradle: một DAG có quan hệ đầu vào rõ ràng

Gradle cung cấp task graph, từ đó có thể tổ chức:

```text
compileJava
    |
    +--> classes (compiled artifacts)
              |
              +--> bytecode analysis task (nếu plugin bật)

source analysis task (nếu plugin bật)
              |
              v
             check

test --------------------/
```

Các task chính xác phụ thuộc **plugin/Gradle version**. `check` trong một project Java thông thường có thể phụ thuộc `test` và các verification tasks được plugin đăng ký; nó **không tự chạy tất cả công cụ được nhắc trong bài**.

Các lệnh chẩn đoán thông dụng khi dự án có Gradle wrapper:

```bash
./gradlew tasks
./gradlew check
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
```

Trên Windows, dùng `gradlew.bat` nếu môi trường/shell tương ứng. Với multi-project, có thể cần chỉ rõ `:module:tasks` hoặc `:module:check`. Tên dependency configurations không phải universal cho mọi plugin/source set.

### Tránh race artifact ở CI

Một bytecode analyzer **phải nhận class files tương ứng** với compile của commit đang được quét. Một source analyzer cần generated source có thể phải đợi task generation. Sử dụng task dependencies đúng thay vì chạy song song không kiểm soát rồi quét output chưa hoàn tất.

## 27. Phối hợp IDE và CI: đảm bảo hai nơi nhìn cùng mã

IDE hữu ích vì feedback sớm; CI hữu ích vì cấu hình được kiểm soát và có thể audit. Chúng **không luôn trùng rule set**.

| Câu hỏi | Trong IDE | Trong CI |
| --- | --- | --- |
| JDK nào? | Project SDK / language level | Runner JDK/toolchain |
| Classpath nào? | Import project, module dependencies | Resolved build configuration |
| Rule nào? | Inspections và plugins đã bật | Analyzer versions/config từ repo |
| Source nào? | Open files/IDE indexing | Main/test/generated/excluded paths |
| Report ở đâu? | Inline warning | Artifacts/quality gate |
| Suppression nào hoạt động? | IDE-specific directive có thể được hiểu | CLI/bytecode analyzer có thể không hiểu |

### Một nguyên tắc vận hành

**Đừng dùng cảnh báo chỉ thấy trong IDE làm bằng chứng CI đã kiểm tra rule.** Và đừng dùng CI trống để suy ra IDE nhầm; hai nơi có thể đang quét scope khác. Khi finding không khớp, thu tool version, flags, classpath và nguồn artifact trước khi gộp hoặc suppress.

## 28. Một pipeline CI nhiều tầng để giảm phản hồi chậm

Không nhất thiết chạy tất cả analyzer nặng trong mọi lần gõ phím:

```text
Developer local / IDE:
  - Syntax/compiler-type diagnostics
  - Selected fast source rules

Pull request CI:
  - Full compilation and tests
  - Compiler-integrated checkers
  - Source/bytecode analyzers on relevant modules
  - Triage/dedup report with original links

Main branch / scheduled full scan:
  - Broader dependency/framework/security analysis
  - Historical/baseline comparison
  - Review false positives and coverage gaps
```

Đây là **một chiến lược mẫu**, cần thích nghi với độ nặng/khả năng incremental của từng tool. Với dự án có yêu cầu bảo mật cao, một security gate có thể cần chạy **trên PR** thay vì chờ lịch. Không dùng pipeline nhanh để bỏ rule quan trọng mà không có kiểm soát bù trừ.

### Điều kiện “scan pass” không chỉ là kết quả bằng 0

```text
scanPass =
    scanStarted
    && scanCompleted
    && expectedModulesAnalyzed
    && requiredRulesEnabled
    && gateCriteriaSatisfied
```

Đây là **logic chính sách mô phỏng**, không phải mã build script được triển khai. Nếu analyzer timeout hoặc output thiếu, trạng thái phải là **INCOMPLETE/FAILED**, không được thay bằng 0 findings.

## 29. Bổ sung phạm vi thay vì nhân đôi quy tắc style

Những vùng bổ sung thường có giá trị:

1. **Nullness/hợp đồng:** checker chuyên dụng cho package có annotation chuẩn được nhóm áp dụng.
2. **Bytecode patterns:** detector trên artifact đã compile, kể cả code sinh từ source đã chọn.
3. **Resource/exception:** open/close và exceptional exits, nếu rule/model hỗ trợ.
4. **Security taint:** source HTTP/untrusted → sink SQL/process/file/network, qua các lớp và framework model phù hợp.
5. **API misuse:** những mẫu sai sử dụng thư viện có rule chuyên dụng.
6. **Style/maintainability:** naming, complexity, duplication theo chính sách rõ.
7. **Build/JDK compatibility:** lỗi compiler/classfile/linkage mà một quy tắc source đơn giản không thay thế.

### Loại bỏ lặp vô ích phải có điều kiện

Nếu PMD và Checkstyle cùng kiểm tra một quy tắc format đơn giản với scope ngang nhau, team có thể chọn một kênh chính để **giảm noise**. Nhưng trước khi tắt một rule:

- Kiểm tra semantics và ngoại lệ của hai rule có thật sự tương đương không.
- So sánh ca dương/âm.
- Xác minh phạm vi main/test/generated.
- Xem suppressions và quality gate có bị ảnh hưởng không.
- Ghi quyết định để tránh bật lại trùng trong lần nâng cấp.

**Với security/correctness**, ngưỡng bằng chứng để tắt một rule nên cao hơn việc tắt một kiểm tra định dạng trùng.

## 30. Generated code và dependency: một vùng dễ báo trùng giả

Các công cụ có thể nhìn:

- Source do developer viết.
- Source được annotation processor tạo.
- Bytecode đã compile gồm cả generated classes.
- Một phần dependency JAR.

Một finding trong generated mapper có thể được báo tại file sinh ra, trong khi finding khác báo tại method gọi mapper. Có thể chúng liên quan, nhưng không nên auto-dedup vì khác file.

Các câu hỏi cần trả lời:

1. Mã sinh ra có thuộc phạm vi nhóm được phép sửa không?
2. Quy tắc có nên áp dụng lên generated code hay chỉ source do người viết? Chính sách phải minh bạch.
3. Nếu loại generated code, liệu có **mất đường taint/heap** mà tool dùng để thấy lỗi ở source chính không?
4. Source và bytecode có dùng **cùng phiên bản generator/annotation processor** không?
5. Một issue nằm ở generator template hay caller usage?

Không mặc định “generated code toàn an toàn” hoặc “generated code toàn nên bỏ quét”. Có thể cần model riêng và chiến lược ownership theo loại finding.

## 31. Tránh suppression để giảm trùng khi có cách liên kết

Suppression là công cụ **ẩn diagnostic**, không phải công cụ **gom ticket**. Khi hai analyzer đều báo cùng một bug:

- Giữ findings để xác minh từng rule và nhận biết regression.
- Tạo một work item chung, liên kết các findings.
- Sửa code/root cause và chạy lại cả hai tools.
- Nếu một finding là false positive, ghi bằng chứng riêng cho tool/rule ấy.

**Không làm:** đặt `@SuppressWarnings("all")` hoặc comment broad nhằm giảm issue count. Đặc biệt, một suppression của compiler có thể không ảnh hưởng bytecode tool, hoặc tệ hơn che những compiler diagnostics khác được thêm sau.

### Chỉ suppress theo quy trình ngoại lệ riêng

Một suppression hợp lý cần:

1. Tool/rule ID đúng theo version.
2. Bằng chứng finding là false positive hoặc ngoại lệ được phê duyệt.
3. Phạm vi nhỏ nhất công cụ hỗ trợ.
4. Comment/issue nêu invariant và chủ sở hữu.
5. Test và re-scan cho thấy finding khác không bị che.
6. Điều kiện xem lại sau thay đổi code/dependency/analyzer.

**Dedup trong triage board** và **suppress trong mã** là hai hoạt động hoàn toàn khác nhau.

## 32. Tình huống bảo mật: một lỗi SQL có thể có nhiều traces

Giả sử:

```java
// Mã minh họa có nguy cơ SQL injection; không sử dụng thực tế.
static java.sql.ResultSet lookup(
        java.sql.Statement statement, String userName)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '"
        + userName + "'";
    return statement.executeQuery(sql);
}
```

Một taint analyzer có thể báo source HTTP từ hai endpoint khác nhau truyền vào `lookup`, trong khi analyzer thứ hai chỉ báo một sink SQL. Có ít nhất hai góc nhìn:

- **Một sink/root cause:** `lookup` ghép untrusted input thành SQL syntax.
- **Hai đường tấn công:** hai HTTP entry points có thể làm lộ risk với những quyền/ngữ cảnh khác nhau.

Một work item có thể sửa sink bằng `PreparedStatement`, nhưng vẫn phải **giữ hai traces** để kiểm tra cả hai entry points và authorization sau sửa. Không gộp mất một con đường vì “cùng câu SQL”.

### Sửa dựa trên API

```java
static void lookupSafely(
        java.sql.Connection connection, String userName)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             connection.prepareStatement(
                 "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, userName);
        try (java.sql.ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                System.out.println(rs.getLong(1));
            }
        }
    }
}
```

Biện pháp này bảo vệ **giá trị dữ liệu SQL được bind**; không chứng minh quyền truy cập dữ liệu, schema hoặc mọi câu query khác. Sau sửa, cần chạy lại những tool nhận diện SQL sink và test entry points đã gắn issue.

## 33. Tình huống nullness và generic: cùng method không phải cùng bug

```java
@SuppressWarnings("unchecked")
static java.util.List<String> castAndUse(
        Object raw, String name) {
    java.util.List<String> values =
        (java.util.List<String>) raw;
    values.add(name.trim());
    return values;
}
```

Trong ví dụ này:

- **Unchecked cast:** không xác minh được mọi phần tử của collection có kiểu `String`. Có nguy cơ dữ liệu sai kiểu xuất hiện khi dùng list.
- **Nullness:** nếu `name == null`, `name.trim()` ném NPE.
- **Mutability:** nếu `raw` là list không cho sửa, `add` có thể ném `UnsupportedOperationException` (tùy implementation).

Ba thuộc tính có thể cùng tồn tại. Một annotation `@SuppressWarnings("unchecked")` chỉ tác động warning liên quan key đó theo công cụ; nó không biến `name` non-null, không bảo đảm list mutable. **Không gộp findings theo method mà bỏ thông tin loại vi phạm.**

### Bài toán sửa

Thiết kế API nên nhận kiểu có hợp đồng rõ, tách validation khỏi mutation, và không ép một `Object` tùy ý thành `List<String>` nếu có cách dùng generic typed API. Nếu bắt buộc interop với legacy type, giới hạn unchecked cast, kiểm tra dữ liệu phù hợp và ghi bằng chứng.

## 34. Tài liệu hóa quyết định phối hợp công cụ

Mỗi project nên có một bảng cấu hình thực tế:

| Trường | Nội dung cần ghi |
| --- | --- |
| Tool/version | Tên plugin/analyzer và version cố định |
| Primary purpose | Compiler, nullness, bytecode bugs, source rules, security… |
| Modules/source sets | Main/test/generated và exclusions |
| Inputs | JDK, classpath, module path, bytecode artifacts |
| Rules/profile | Rule IDs/checker selection, severity và những rule bị tắt |
| Output | Report format, SARIF support/adapter, artifact location |
| CI task | Goal/task thực sự gọi analyzer |
| Gate behavior | Fail/warn/incomplete semantics |
| Suppression policy | Cú pháp hợp lệ và review yêu cầu |
| Dedup policy | Cách liên kết root cause và giữ raw findings |
| Ownership | Team nào triage/fix và thời hạn |

Nếu không có thông tin version hoặc tool command, **ghi chưa xác định**; không bịa tên task/rule. Quan trọng nhất: bảng này phải phản ánh **build thực sự chạy**, không chỉ dự định.

## 35. Quy trình triage một nhóm cảnh báo

### Bước 1 — Thu đúng báo cáo

Chỉ nhập findings từ lần scan **hoàn thành**. Gắn commit, module, JDK, classpath, ruleset và tool version.

### Bước 2 — Phân loại rule theo thuộc tính

Nhóm nullness, type safety, resource, security taint, concurrency, API misuse và maintainability thành các **nhóm khái niệm**. Không dùng category chung làm phép dedup tự động.

### Bước 3 — Chọn cặp candidates

Tìm findings gần cùng class/method/source–sink hoặc cùng đối tượng/field. Không kết luận duplicate chỉ vì cùng dòng.

### Bước 4 — Kiểm tra nguyên nhân

Xem CFG, path conditions, method summaries, alias/heap và các assumptions. Nếu cần, tạo MRE và test.

### Bước 5 — Ghi quan hệ

Đánh dấu exact duplicate, same root cause, related but distinct hoặc unknown. Giữ report gốc và người chịu trách nhiệm.

### Bước 6 — Sửa và thêm hồi quy

Ưu tiên thay code/hợp đồng. Với lỗi bảo mật, xác minh cơ chế ở sink và cả đường entry point. Với nullness, xác minh hợp đồng caller/callee.

### Bước 7 — Quét lại từng tool

Một work item chỉ được coi resolved khi có bằng chứng thích hợp: test và những findings liên quan được xử lý hoặc giải thích. Nếu scanner không chạy, trạng thái là incomplete, không phải “pass”.

### Bước 8 — Theo dõi lỗi mới và nợ cũ

Baseline nếu cần theo chính sách, giữ issue ownership. Một finding tái xuất sau dependency upgrade phải được điều tra lại thay vì tự suppress theo nhãn cũ.

## 36. Bài tập thực hành

### Bài A — Thiết kế ma trận coverage

Giả sử dự án Java có các nhóm vấn đề: unchecked cast, null dereference, resource leak, SQL injection, style/naming và framework callback. Dùng bảng mục 3/4:

1. Đề xuất nhóm analyzer chính cho từng nhu cầu.
2. Ghi **giới hạn** của mỗi nhóm.
3. Nêu một vùng mà hai công cụ bổ sung nhau.
4. Nêu một vùng mà hai rule style thực sự trùng và có thể chọn một kênh.

**Yêu cầu:** không khẳng định rule cụ thể được hỗ trợ trong mọi phiên bản; nếu không có dữ liệu, ghi điều cần kiểm tra.

### Bài B — Có thực sự là duplicate?

Hai findings:

```text
A: possible NPE at value.length()
B: nullable dereference at value.length()
```

Cả hai xuất hiện ở cùng `Map.get(id)`. Hãy liệt kê bằng chứng phải có để gộp dưới một root cause, và trường hợp hai finding trông giống nhau nhưng đòi hai cách sửa khác nhau.

### Bài C — Hai rule trên một dòng

Với `statement.executeQuery(prefix + input.trim())`, hãy phân biệt NPE và SQL injection. Vì sao bộ dedup theo `(file,line)` làm mất thông tin? Viết hai test hoặc hai dạng bằng chứng thích hợp.

### Bài D — Callee và caller

Một method bị annotation `@NonNull` sai, caller tin contract rồi dereference. Hãy:

1. Vẽ quan hệ giữa contract violation và runtime NPE.
2. Chọn root cause theo hợp đồng nghiệp vụ.
3. Mô tả liệu nên tạo một hay hai work items.
4. Nêu lý do phải giữ cả hai findings con dù quản lý dưới một issue.

### Bài E — Chuẩn hóa báo cáo

Đề xuất schema để nhập findings từ một source analyzer và một bytecode analyzer. Bắt buộc có tool/version, rule ID, module, class/method, location, trace, scope và original report link. Ghi một tình huống hai report cùng format nhưng **không nên gộp**.

### Bài F — Java lab và bộ kiểm thử

Với `JavaToolsCollaborationLab`:

1. Tự dự đoán đầu ra trước khi chạy.
2. Giải thích vì sao `unsafeLength` gây NPE với key thiếu.
3. So sánh hai contract `safeLength` và `strictLength`.
4. Viết test cho input có key, không có key và `labels == null`.
5. Nếu một analyzer không báo NPE, nêu những câu hỏi về rule/scope phải kiểm tra trước khi kết luận.

### Bài G — Thiết kế CI

Cho dự án có Maven hoặc Gradle:

1. Chỉ rõ compiler, test, source rules và bytecode analyzer nên nhận những artifacts nào.
2. Nêu điều kiện phân tích **incomplete**.
3. Thiết kế hai tầng PR nhanh và full scan định kỳ sao cho security requirement không bị bỏ qua.
4. Nêu cách giữ tool/versions và reports để một finding sau refactor vẫn truy nguyên được.

### Bài H — Tránh suppression vì duplicate

Một developer đề xuất tắt hết nullness rule của SpotBugs vì đã bật checker khác. Hãy phản biện bằng **phạm vi annotation**, **dependency bytecode**, **cấu hình source set** và **false negatives có thể có**. Thiết kế giải pháp nhóm issue thay vì suppress hàng loạt.

### Bài I — Đo hiệu quả

Một dự án có 120 raw findings, được review thành 75 nhóm root cause; 15 nhóm đã được xác minh false positive, 10 nhóm là unknown.

1. Tổng raw findings có phải là số bug thật không? Vì sao?
2. Có thể khẳng định 60 bug thật từ phép trừ `75−15` không?
3. Nêu thêm loại verdict hoặc bằng chứng cần thu trước khi tính tỷ lệ true positives.
4. Đề xuất hai metric vừa giảm noise vừa giữ coverage.

**Gợi ý:** vì 10 nhóm vẫn unknown và những nhóm khác có thể chưa triage, không thể suy ra số true positives chỉ từ phép trừ. Những con số là **dữ liệu giả định của bài tập**, không phải kết quả một dự án thật.

### Tiêu chí hoàn thành

| Năng lực | Hoàn thành khi |
| --- | --- |
| Phân vai công cụ | Chỉ rõ source/compile/bytecode/security/style theo nhu cầu |
| Đọc đúng scope | Không nhầm module/JDK/classpath và số findings |
| Phân loại duplicate | Phân biệt cùng dòng, cùng nguyên nhân và lỗi độc lập |
| Giữ evidence | Mỗi finding con có provenance và trace |
| Kiểm chứng fix | Có test + re-scan cho các analyzer liên quan |
| Quản lý suppression | Không suppress rộng chỉ để giảm số issue |
| Thiết kế CI | Biết scan completed/incomplete và artifact đúng |
| Báo cáo | Nêu raw findings, unique work items và uncertainty riêng |

## 37. Những ngộ nhận cần tránh

1. **“Cài nhiều analyzer là code sẽ tự an toàn hơn.”** Chỉ có giá trị khi tool chạy đúng scope và findings được xử lý.
2. **“Một tool phát hiện được mọi loại lỗi Java.”** Phạm vi và mô hình khác nhau.
3. **“Cùng file/cùng dòng nghĩa là duplicate.”** Có thể có nhiều thuộc tính độc lập.
4. **“Khác dòng thì chắc chắn khác bug.”** Caller/callee có thể cùng root cause.
5. **“Cùng severity nghĩa là cùng rule.”** Severity là ưu tiên, không phải định danh.
6. **“Cùng định dạng SARIF thì tự động dedup đúng.”** Định dạng không giải quyết ngữ nghĩa.
7. **“Hai tool cùng báo là chắc chắn true positive.”** Chúng có thể cùng dựa vào model sai.
8. **“Một tool không báo nghĩa là tool kia false positive.”** Scope/rule có thể không tương đương.
9. **“Sửa một method xong thì đóng mọi finding cùng class.”** Cần re-scan và đối chiếu.
10. **“Tắt tool có rule trùng không mất gì.”** Tool có thể bao phủ các trường hợp khác.
11. **“Checker compile-time tự kiểm tra code chưa compile.”** Cần đúng integration và annotated scope.
12. **“SpotBugs tự phân tích mọi path từ HTTP qua Spring.”** Tùy rule/model và classpath.
13. **“Checkstyle sạch thì NPE không thể xảy ra.”** Style không chứng minh runtime safety.
14. **“Scanner không chạy mà ra 0 issue thì gate xanh.”** Incomplete phải là trạng thái riêng.
15. **“Import report hai lần là hai bug khác.”** Cần provenance để loại bản nhập lặp.
16. **“Generic source line number là khóa định danh bền vững.”** Refactor và compiler làm line thay đổi.
17. **“Suppression là cách tốt để xóa duplicate.”** Nên liên kết findings tại issue management.
18. **“Bỏ generated code luôn an toàn.”** Có thể mất phương thức và đường dataflow quan trọng.
19. **“Compile classpath bằng runtime dependency graph.”** Hai tập có thể khác.
20. **“Chỉ cần đếm unique issues là đủ đo bảo mật.”** Cần giữ coverage, severity, paths và uncertainty.
21. **“Một test pass phủ định mọi warning.”** Test chỉ xét các input được chạy.
22. **“Tool upgrade không ảnh hưởng kết quả dedup.”** Rule IDs, models và fingerprints có thể thay đổi.
23. **“Quality gate xanh chứng minh không còn vấn đề.”** Gate là chính sách kiểm soát một tập rules trong scope cụ thể.

## 38. Câu hỏi tự kiểm tra cuối bài

1. Vì sao phối hợp nhiều công cụ không đồng nghĩa có nhiều bảo đảm hơn theo cấp số nhân?
2. `javac`, Error Prone, NullAway, PMD, SpotBugs và Checkstyle thường làm việc với loại thông tin nào?
3. Một tool nguồn và một tool bytecode có thể thấy các hiện tượng khác nhau vì lý do gì?
4. Ma trận coverage cần những trường nào ngoài “có hỗ trợ rule”?
5. Bốn quan hệ giữa findings ở mục 6 khác nhau ra sao?
6. Tại sao `(file,line)` không phải khóa dedup đáng tin?
7. Một field trong SARIF có thể giúp định danh finding; điều gì SARIF không tự bảo đảm?
8. Cần giữ các thông tin nào của finding gốc khi chuẩn hóa?
9. Khi nào nên tạo một work item với hai child findings?
10. Khi nào hai findings cùng dòng bắt buộc giữ thành hai công việc độc lập?
11. Nếu hai tool cùng báo possible NPE, bằng chứng nào giúp xác minh true positive?
12. Vì sao một warning biến mất sau khi sửa classpath chưa chứng minh root cause đã được fix?
13. Kết quả thiếu annotated packages hoặc generated code có thể tạo false negative ra sao?
14. Tại sao raw findings và unique work items cần được hiển thị riêng?
15. Một security taint finding từ hai HTTP entry points tới cùng SQL sink nên được nhóm thế nào để không mất traces?
16. `mvn verify` có mặc định chạy mọi analyzer Java không? Giải thích.
17. `./gradlew check` có ý nghĩa gì và vì sao cần xem task graph thực tế?
18. Vì sao output source analyzer và bytecode scanner phải đến từ cùng commit/artifact tương ứng?
19. Khi nào việc tắt rule style trùng là hợp lý hơn việc tắt một rule security trùng?
20. Tại sao suppression không nên là bước đầu của dedup?
21. Một quality gate cần phân biệt điều kiện hoàn thành scan và số finding như thế nào?
22. Nếu tool thêm vào làm tăng 40 findings nhưng chỉ 2 root causes mới, bạn đánh giá lợi ích/cost ra sao?
23. Nếu đã sửa một root cause mà một analyzer vẫn báo, các khả năng cần điều tra là gì?
24. Làm sao thiết kế test suite cho **chính logic dedup**, không chỉ test Java code?

**Ghi nhớ:** **Phối hợp công cụ Java** có giá trị khi mỗi công cụ bổ sung một góc nhìn được xác minh — compiler/type, source/AST, bytecode/JVM, hợp đồng nullness, taint/security, style và CI governance. **Giảm chẩn đoán trùng** phải thực hiện ở mức **nguyên nhân và đường dữ liệu**, không phải bằng việc xóa findings cùng dòng, tắt rules hàng loạt hoặc ẩn lỗi bằng suppression. Hãy giữ nguyên báo cáo gốc, ánh xạ bằng chứng, liên kết những finding chung root cause dưới một công việc sửa, giữ các lỗi độc lập riêng biệt, rồi **sửa code + test + chạy lại từng analyzer**. Mỗi kết luận cần đi kèm scope, JDK, classpath, version và trạng thái scan — bởi một dashboard ít cảnh báo hơn chỉ có ý nghĩa khi **vùng quan sát và chất lượng chứng cứ không bị thu hẹp**.
