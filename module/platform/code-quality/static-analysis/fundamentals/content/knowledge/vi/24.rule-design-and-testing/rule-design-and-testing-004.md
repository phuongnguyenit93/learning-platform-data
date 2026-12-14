# Thiết kế thông báo, vị trí và bằng chứng đường đi hữu ích

## 1. Một quy tắc phát hiện đúng nhưng thông báo khó hiểu vẫn khó được sửa

Giả sử công cụ phân tích tĩnh Java phát hiện một đường có thể ném `NullPointerException`. Báo cáo chỉ ghi:

```text
Warning: Null pointer.
File: CustomerService.java
```

Kết quả này thiếu hầu hết thông tin người phát triển cần: **giá trị nào có thể null, nó đến từ đâu, dereference ở đâu, điều kiện nào đưa luồng tới đó và nên sửa ở vị trí nào**. Một kết quả khác:

```text
RULE J-NUL-001 — Có thể dereference giá trị null
CustomerService.java:42:19

Giá trị trả về của repository.findName(id) có thể null khi không tìm
thấy khách hàng. Ở đường đi đó, customerName.trim() được gọi mà
không có kiểm tra null.

  [1] CustomerService.java:39  repository.findName(id) trả null
  [2] CustomerService.java:40  Gán kết quả cho customerName
  [3] CustomerService.java:42  customerName.trim() dereference

Gợi ý: xử lý trường hợp không tìm thấy khách hàng theo hợp đồng
nghiệp vụ, hoặc điều chỉnh contract của repository nếu không thể null.
```

Báo cáo thứ hai giúp người đọc **đánh giá tính khả thi của lỗi**, tìm đúng đoạn mã và bắt đầu xây test hồi quy. Nhưng nếu công cụ không thật sự chứng minh được `repository.findName(id)` trả null, câu “trả null khi không tìm thấy” lại là **một khẳng định không có chứng cứ**. Một thông báo tốt phải **hữu ích và trung thực với độ chính xác của phép phân tích**.

Bài **“Thiết kế thông báo, vị trí và bằng chứng đường đi hữu ích”** thuộc chương **Thiết kế và kiểm thử luật** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần nghiên cứu phân tích tĩnh mã nguồn và bytecode, đồ thị luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, đánh giá false positive và tích hợp công cụ Java vào IDE, build, CI. Bài này tập trung vào **chất lượng của một diagnostic**: từ kết luận nội bộ của analyzer đến thông tin giúp nhà phát triển thực sự xác minh và sửa lỗi.

Sau bài học, bạn có thể:

1. Thiết kế thông báo gồm **rule ID, vấn đề, điều kiện, tác động, bằng chứng và gợi ý sửa**.
2. Chọn **primary location** và **secondary/related locations** theo cơ chế lỗi thay vì vị trí thuận tiện cho engine.
3. Trình bày đường đi của dữ liệu, điều kiện nhánh, lời gọi liên thủ tục và trạng thái trừu tượng mà không bịa một đường thực thi.
4. Biểu thị chính xác mức độ **possible/confirmed/unknown**, phân biệt severity, confidence và priority.
5. Tổ chức finding thành cấu trúc máy đọc được, có source range, trace và provenance, đồng thời hỗ trợ IDE, CLI, CI.
6. Thiết kế kiểm thử dương, âm, biên, kiểm thử vị trí và kiểm thử path trace cho một rule.
7. Tránh false positive do trace vô lý, thiếu classpath hoặc gộp nhánh/alias sai.
8. Đánh giá chất lượng thông báo từ góc độ người xử lý: có đủ thông tin để quyết định **fix, điều tra thêm hay xác minh false positive** không?

## 2. Diagnostic không chỉ là một câu text

Một **finding/diagnostic** nên được xem là một đối tượng chứa kết luận có provenance:

```text
Diagnostic
  ruleId / ruleVersion
  message / messageArguments
  category / severity / confidence
  primaryLocation
  relatedLocations[]
  codeFlow / trace[]
  conditions / assumptions
  suggestedRemediation
  helpLink
  analysisScope / analysisStatus
  sourceAndToolProvenance
```

Không phải công cụ nào cũng hỗ trợ tất cả trường. Một rule style đơn giản có thể chỉ cần một vị trí và một thông báo. Một rule taint liên thủ tục thường cần nhiều bước đường đi. Chỉ nên tạo chi tiết mà analyzer **thật sự biết**; thiếu bằng chứng phải ghi rõ giới hạn, không điền nội dung tưởng tượng.

### Vì sao cần tách các trường?

- **Con người** cần một câu dễ hiểu và bằng chứng nổi bật.
- **IDE** cần range chính xác để gạch chân đúng expression.
- **CI** cần định danh quy tắc, severity, trạng thái quét và đường dẫn file.
- **Issue tracker** cần fingerprint để theo dõi finding qua các lần quét.
- **Người viết rule** cần vị trí, path facts và test fixtures để kiểm tra lỗi của detector.

Một chuỗi text duy nhất khó đáp ứng các nhu cầu này và khó giữ ổn định khi chuyển ngôn ngữ, thay đổi line number hoặc nâng cấp ruleset.

## 3. Trước khi viết thông báo, hãy viết đặc tả của quy tắc

Ví dụ quy tắc kiểm tra dereference nullable:

```text
Rule ID: J-NUL-001             (ID GIẢ ĐỊNH trong bài)
Title: Possible null dereference
Property: giá trị receiver tại điểm dereference có thể là null
Sink: field access / method invocation / array access cần receiver
Sources: null literal, nullable return, nullable field/parameter, ...
Abstract domain: nullness + path constraints
Report condition: có đường khả thi theo mô hình dẫn tới receiver NULL
Primary location: receiver hoặc dereference expression tại sink
Secondary locations: nguồn null, phép gán và guard/branch liên quan
Remediation: đáp ứng null contract ở đúng boundary
Non-goals: không chứng minh mọi nullness rule hay runtime path
```

`J-NUL-001` chỉ là ký hiệu dạy học, **không phải rule ID của SpotBugs, PMD, Error Prone hay công cụ cụ thể**. Trong dự án thực tế, rule key phải lấy từ metadata của analyzer đang sử dụng.

### Bảy câu hỏi phải trả lời được

1. Rule bảo vệ **thuộc tính nào**? Nullness, tài nguyên, taint, kiểu, quyền hay style?
2. **Điểm sai** cụ thể trong Java/bytecode là gì?
3. Analyzer cần quan sát dữ liệu và điều kiện **từ đâu** để kết luận?
4. Finding được báo khi lỗi **chắc chắn**, **có thể**, hay chỉ **đáng nghi**?
5. Vị trí được highlight là chỗ **quan sát vi phạm** hay **nguồn gây ra**?
6. Người nhận có thể làm gì để sửa **đúng nguyên nhân**?
7. Cần kiểm thử nào để chứng minh detector báo đúng và **không báo sai** trên code gần giống?

Nếu chưa trả lời rõ, tối ưu câu chữ thường chưa giải quyết được chất lượng rule.

## 4. Một khuôn thông báo hữu ích

Một thông báo ngắn có thể có mẫu:

```text
[Rule] [Giá trị/thao tác] có thể [vi phạm] tại [sink],
vì [nguồn hoặc điều kiện đã xác minh].
[Hành động]: [cách sửa theo hợp đồng].
```

Ví dụ:

**Kém:**

```text
Potential issue detected.
```

**Tốt hơn:**

```text
Giá trị "name" từ Map.get(id) có thể null; lời gọi name.trim()
sẽ ném NullPointerException nếu id không có trong map.
Hãy xử lý giá trị thiếu theo hợp đồng của phương thức.
```

**Tốt khi chưa biết đầy đủ contract:**

```text
Không thể chứng minh kết quả repository.find(id) khác null.
Kết quả được dereference tại find(id).name(). Xác minh hợp đồng
repository và xử lý trường hợp không tìm thấy dữ liệu.
```

Khác biệt quan trọng: “không thể chứng minh non-null” chưa đồng nghĩa “đã tìm được input khiến method trả null”. Không đưa một đường concrete giả vào báo cáo khi chỉ có abstract possibility.

## 5. Thông báo cần xác định hành động sai, không chỉ tên loại lỗi

So sánh:

| Loại rule | Mô tả mơ hồ | Mô tả hướng tới hành động |
| --- | --- | --- |
| Nullness | Có thể NPE | Kết quả `lookup(id)` có thể null trước `trim()` |
| Array bounds | Index không hợp lệ | `index == length` vẫn tới `items[index]` |
| Resource leak | Stream bị rò rỉ | `InputStream` mở tại dòng A nhưng đường `return` ở B không đóng |
| SQL injection | Input nguy hiểm | Dữ liệu từ request `q` được ghép vào SQL text tại `executeQuery` |
| Path traversal | Đường dẫn không tin cậy | Đầu vào từ client đi vào đường file mà chưa bị giới hạn theo thư mục gốc |
| API contract | Gọi API sai | `Optional.get()` được gọi trên đường có thể rỗng |
| Concurrency | Có race | Hai truy cập vào state chung có thể thiếu quan hệ happens-before theo mô hình |
| Type safety | Unchecked conversion | Ép `Object` thành `List<String>` không kiểm tra kiểu từng phần tử |

Không áp dụng các gợi ý sửa máy móc. Với nullness, trả chuỗi rỗng, ném ngoại lệ, trả `Optional` hay thay contract đều có thể là phương án **khác nhau về nghiệp vụ**. Một thông báo tốt nêu **mục tiêu an toàn**, không áp đặt một hành vi ngoài yêu cầu.

## 6. Chính xác ở tên biến, kiểu, method và ngữ cảnh

Một diagnostic nên dùng tên đủ để người lập trình định vị:

```java
static int size(java.util.Map<String, String> names, String id) {
    String value = names.get(id);
    return value.trim().length();
}
```

Khi có symbol resolution, có thể nói:

```text
Giá trị local "value" nhận kết quả từ Map.get(id), một lời gọi
có thể trả null. Dereference ở "value.trim()" không được bảo vệ.
```

Không nên nói:

```text
Biến "id" chắc chắn null.
```

Vì trong đường gây lỗi, `id` có thể hoàn toàn khác null nhưng **không có mapping** trong map. Việc chỉ sai một đối tượng trong message có thể khiến người sửa thêm guard sai và bỏ nguyên nhân.

### Tên overloaded methods

Khi code có nhiều `parse(...)` overload, ưu tiên tên gồm class/chữ ký khi cần:

```text
demo.Parser.parse(String)
demo.Parser.parse(byte[])
```

Tuy nhiên không nên làm thông báo dòng đầu quá dài; UI có thể hiển thị tên ngắn và giữ **fully qualified symbol** trong phần chi tiết.

## 7. Tránh mệnh đề chắc chắn nếu analyzer chỉ biết xấp xỉ

Phân tích trừu tượng làm việc với **tập trạng thái khả dĩ**. Ví dụ nullness domain:

```text
NULL         : chắc chắn null trong trạng thái trừu tượng đang xét
NON_NULL     : chắc chắn khác null trong trạng thái đang xét
MAYBE_NULL   : có khả năng null hoặc khác null
BOTTOM       : đường không khả thi/chưa có reachable state tùy domain
```

Các câu cần dùng khác nhau:

- **“Có thể null”** khi receiver thuộc `MAYBE_NULL` và đường chưa bị loại.
- **“Null trên đường đi này”** khi engine có bằng chứng phù hợp cho đường lỗi.
- **“Không thể xác định nullness”** khi thiếu kiểu/hợp đồng hoặc kết quả unknown.
- **“Chắc chắn ném NPE”** chỉ khi đủ dữ kiện về đường thực thi và không có giả định còn chưa kiểm tra.

Đặc biệt, analyzer có thể giữ một **đường bất khả thi do xấp xỉ bảo thủ**. Khi ấy “có thể” vẫn cần đặt trong phạm vi **theo mô hình phân tích**, không cam kết exploit/runtime counterexample.

## 8. Tách severity, confidence và priority

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Severity** | Nếu vấn đề đúng, tác động nghiêm trọng thế nào? | Taint tới SQL có thể gây rủi ro bảo mật lớn |
| **Confidence** | Mức chắc chắn của bằng chứng phân tích là bao nhiêu? | Có full call trace và contract hay chỉ unknown API |
| **Priority** | Team nên xử lý lúc nào? | Phụ thuộc mức phơi lộ, dữ liệu, deadline, owner |
| **Reachability** | Điểm lỗi có thể được đi tới từ entry point nào theo mô hình? | Public HTTP endpoint so với test helper |
| **Exploitability** | Điều kiện lợi dụng thực tế có thỏa không? | Cần xác minh môi trường, quyền và input |

Không tự suy:

```text
Severity = HIGH => Confidence = HIGH
Rule is SECURITY => Exploitable = TRUE
No runtime reproduction => False positive
```

Một cảnh báo high severity nhưng low confidence vẫn có thể cần điều tra sớm; một warning low severity nhưng có **runtime counterexample** có thể được sửa ngay vì chi phí thấp. Đừng nhúng cả ba ý vào một từ “Critical” mà không có định nghĩa.

## 9. Primary location: nơi người đọc nên nhìn đầu tiên

**Primary location** là vị trí IDE/report điều hướng người dùng tới khi click diagnostic. Nó nên nằm gần **thao tác khiến thuộc tính bị vi phạm**, còn gọi là *sink* trong nhiều rule.

Ví dụ:

```java
String result = repository.find(id);
return result.length();
```

Nếu rule là null dereference, gạch chân **`result.length()`** hoặc receiver `result` tại thao tác đó thường hữu ích hơn gạch chân toàn bộ method `handleRequest`.

### Lựa chọn theo loại rule

| Rule | Vị trí chính gợi ý | Thông tin phụ cần cung cấp |
| --- | --- | --- |
| Nullable dereference | Receiver/dereference | Nguồn nullable và guard liên quan |
| SQL injection | SQL execution/query construction sink theo rule | HTTP source và propagation |
| Resource leak | Điểm mở resource hoặc điểm thoát được rule quy định | Những đường thoát thiếu close |
| Wrong API usage | Invocation vi phạm contract | Preconditions hoặc state |
| Unchecked cast | Expression ép kiểu | Kiểu thực tế/giả định |
| Condition always true | Biểu thức điều kiện | Facts làm condition bất biến |
| Missing authorization | Operation cần quyền | Entry point và kiểm tra quyền thiếu |

**Không có một quy tắc tuyệt đối cho mọi detector.** Một tool resource leak có thể chọn allocation site làm primary, một tool khác chọn exit point. Quan trọng là **nhất quán với mục tiêu sửa và tài liệu rule**, đồng thời giữ location còn lại làm related location.

## 10. Secondary locations và related locations

Một cảnh báo liên thủ tục có thể cần nhiều vị trí:

```text
Primary:  UserController.java:51 -> response.getName()
Related:  UserRepository.java:84 -> return null
Related:  UserService.java:36    -> return repository.find(id)
Related:  UserController.java:47 -> call service.load(id)
```

Những related locations nên trả lời một mục đích:

- **Nguồn:** dữ liệu hoặc trạng thái đáng ngờ xuất phát ở đâu?
- **Lan truyền:** local variable, argument, field, collection, return nào mang theo?
- **Điều kiện:** branch nào tạo điều kiện đi tới sink?
- **Tác dụng phụ:** method nào thay đổi object hoặc resource state?
- **Hợp đồng:** annotation/precondition nào liên quan?

Tránh đưa hàng chục vị trí chỉ vì chúng nằm trên cùng call graph nhưng không giúp chứng minh vấn đề. Người đọc cần một **đường đi tiêu biểu có ý nghĩa**, không phải bản in của toàn bộ CFG.

## 11. Source range phải bao phủ expression có ý nghĩa

Trong IDE, gạch chân chính xác quan trọng hơn tưởng tượng:

```java
int length = customer.getName().trim().length();
```

Với nullness:

1. `customer` có thể null → lỗi có thể ở `customer.getName()`.
2. `customer.getName()` có thể trả null → lỗi có thể ở `.trim()`.
3. `.trim()` trên chuỗi non-null trả non-null, nhưng trong code một nullness checker vẫn cần hiểu contract API.

**Không gộp** mọi vấn đề thành một warning trên toàn dòng nếu có thể chỉ rõ **receiver nào**. Một location tốt nên có:

```text
file URI / path
start line / column
end line / column (nếu tool hỗ trợ)
logical symbol / method (nếu có)
```

### Vị trí thay đổi khi format code

Source range có thể đổi khi thêm comment hoặc format, nhưng ngữ nghĩa cảnh báo không đổi. Vì vậy **không nên dùng duy nhất line number làm định danh lâu dài**. Giữ symbol, rule ID, expression/path fingerprints theo cách tool hỗ trợ và luôn đối chiếu commit.

## 12. AST, compiler symbols và bytecode locations

Analyzer đọc source thường có thể lấy **source position** từ AST/compiler front-end. Analyzer đọc bytecode có thể dùng:

- `LineNumberTable` nếu class file có debug line metadata thích hợp.
- Method descriptors, class names và bytecode offsets.
- Source file metadata hoặc cơ chế source mapping khi có.

Không phải bytecode nào cũng chứa đầy đủ line/column:

```text
Java source
    |
    v
javac / annotation processing
    |
    v
.class instructions + optional line information
    |
    v
Bytecode analyzer findings
```

Compiler có thể sinh bridge/synthetic methods, mã lambda hoặc bytecode từ source generated. Một instruction không luôn ánh xạ một-một với expression trong source. **Đừng bịa cột chính xác** khi chỉ biết bytecode offset hoặc dòng xấp xỉ.

### Khi không có source location đủ tốt

Nên báo trung thực:

```text
demo.CustomerService.load(String)
Bytecode offset: 37
Source line: unavailable
```

Nếu pipeline cho phép, giữ vị trí method/bytecode và hướng dẫn cách tìm source tương ứng, thay vì báo sai “dòng 1” chỉ để có line number.

## 13. Generated code và multi-module: vị trí nào là có thể sửa?

Một checker có thể báo trong:

```text
build/generated/sources/annotationProcessor/java/main/...
```

Nhưng developer thường không nên sửa file generated; lần build sau sẽ ghi đè. Diagnostic cần giúp xác định:

1. **Primary generated location** nơi tool quan sát issue.
2. **Related handwritten source** (annotation/model/template/caller) nếu công cụ có bằng chứng.
3. **Owner thực sự** của nguyên nhân: source cấu hình generator, library API, caller hay chính generator.
4. **Phạm vi sửa** mà không phá build.

Không tự chuyển một finding từ generated file sang source declaration **không có liên hệ trực tiếp**, vì có thể làm người đọc sửa sai chỗ. Nếu thiếu mapping, ghi rõ “trong code sinh ra” và giữ generated path để tái hiện.

## 14. Bằng chứng đường đi là chuỗi sự kiện, không phải danh sách file

Một trace hữu ích cần thể hiện **quan hệ nhân quả**:

```text
1. HTTP parameter "q" được đọc (tainted source)
2. Giá trị truyền vào SearchService.search(q)
3. Service gọi QueryBuilder.build(q)
4. QueryBuilder ghép q vào SQL text
5. Statement.executeQuery(sql) thực thi SQL text (sink)
```

Trace vô ích:

```text
Controller.java
Service.java
QueryBuilder.java
Database.java
```

Danh sách file không nói **biến nào** đi từ bước này sang bước kế tiếp hoặc **thao tác nào** gây nguy cơ.

Một sự kiện trace nên có:

```text
step:
  kind: source | assignment | call | return | branch | field-write | sink
  location: file/line/column/method
  value: tên biến hoặc abstract value, nếu xác minh được
  effect: thay đổi trạng thái hay điều kiện đường đi
  explanation: lý do bước này liên quan
```

Đây là **schema minh họa**, không phải JSON bắt buộc của một công cụ.

## 15. Trace là đường thực thi khả dĩ hay chỉ đường phụ thuộc?

Hai kiểu evidence dễ bị nhập nhằng:

- **Control-flow path:** một trình tự có thể được thực thi qua các nhánh/calls theo model.
- **Data-dependence/taint path:** một chuỗi quan hệ dữ liệu từ source tới sink; không phải mọi chuỗi dependence gộp lại đều là một execution path duy nhất.

Một công cụ có thể dựng đường dữ liệu từ source tới sink mà chưa giải chính xác path conditions. Nếu hai branch loại trừ nhau, raw dataflow relation vẫn có thể tạo **false positive**.

### Ví dụ hai nhánh loại trừ

```java
static String onlySafe(boolean useFallback, String raw) {
    if (useFallback) {
        return "fixed";
    }
    if (raw == null) {
        return "missing";
    }
    return raw;
}
```

Trên mọi đường hoàn thành bình thường, kết quả của `onlySafe` khác null. Một analyzer context-insensitive hoặc path-insensitive có thể mất bất biến và đánh dấu `MAYBE_NULL`. Nếu trace nói “return null từ `onlySafe`” mà không tồn tại đường thực thi tương ứng, nó tạo **bằng chứng sai**.

**Quy tắc truyền đạt:** phân biệt rõ “possible flow under abstraction” với “feasible execution path confirmed by constraints”, không quảng cáo một trace trừu tượng là test case thực tế.

## 16. Path conditions là phần thiếu trong nhiều thông báo NPE

Xét:

```java
static int readLength(String value, boolean enabled) {
    if (!enabled) {
        return 0;
    }
    return value.length();
}
```

Điều kiện gây lỗi:

\[
PC_{\mathrm{error}} =
    (\mathrm{enabled}=\mathrm{true})
    \land
    (\mathrm{value}=\mathrm{null})
\]

Trace tốt:

```text
1. Nhánh enabled == true được chọn.
2. Giá trị "value" có thể null.
3. Gọi value.length() trên receiver đó.
```

Nếu công cụ chỉ biết `value` có thể null nhưng chưa chứng minh nhánh `enabled` khả thi cùng trạng thái null, thông báo có thể nói:

```text
Có thể dereference null khi enabled là true; cần xác minh caller
có thể truyền value == null trong trường hợp này.
```

Ngược lại, nếu caller truyền `(null, true)`, có runtime counterexample cụ thể. Một message nên tận dụng **đúng mức bằng chứng** mà rule có.

## 17. Path feasibility: khi trace trông hợp lý nhưng không thể xảy ra

```java
static int guarded(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu một trace báo:

```text
1. value == null
2. đi qua nhánh "value != null"
3. value.length() ném NPE
```

thì các ràng buộc mâu thuẫn. Trong mô hình single-threaded/local parameter không bị gán lại ở đây:

\[
(value=null)\land(value\neq null)=\mathrm{UNSAT}
\]

Trace đó không phải bằng chứng runtime khả thi. Người viết rule cần:

1. Kiểm tra CFG và phi/join points.
2. Giữ trạng thái riêng tại nhánh true/false khi rule cần.
3. Không ghép một source của nhánh A vào sink chỉ reachable ở nhánh B mà không kiểm tra tương thích.
4. Nếu có symbolic execution/solver, nêu rõ **SAT, UNSAT hoặc UNKNOWN** và giả định tương ứng.

**UNKNOWN không phải SAT.** Solver timeout, thiếu model hoặc không đủ điều kiện không cho phép ghi “đã chứng minh khai thác”.

## 18. Trace liên thủ tục phải nối đúng caller và callee

```java
static String identity(String input) {
    return input;
}

static int caller(String raw) {
    String name = identity(raw);
    return name.length();
}
```

Trace:

```text
Caller: caller(raw) receives raw = NULL (possible)
Call:   identity(raw)
Callee: returns argument[0] unchanged
Return: name receives possible NULL
Sink:   name.length() dereferences name
```

Nếu analyzer chỉ có chữ ký của `identity`, không có body hoặc summary, nó **không được** khẳng định “identity luôn trả nguyên input”. Nó có thể nói “unknown library return may be null” nếu model bảo thủ, nhưng phải phân biệt **inference từ model** và **body đã quan sát**.

### Trình bày tại điểm chuyển phương thức

Mỗi bước call/return nên chỉ rõ:

- Receiver/argument nào được truyền.
- Parameter nào nhận giá trị.
- Return value hoặc heap effect nào trở về caller.
- Dynamic target nào đã xét hoặc còn unknown.

Một trace đẹp nhưng bỏ qua thông tin mapping này có thể che lỗi **summary sai**.

## 19. Call graph không đủ khi có dynamic dispatch

```java
interface Lookup {
    String find(String key);
}

static int size(Lookup lookup, String key) {
    return lookup.find(key).length();
}
```

Đích thực của `lookup.find` phụ thuộc kiểu runtime. Nếu analyzer có hai implementation trong scope:

```text
CachedLookup.find  -> NON_NULL
LegacyLookup.find  -> MAYBE_NULL
```

Một path trace chỉ đúng cho `LegacyLookup` nên ghi rõ giả định target:

```text
Dynamic dispatch target: LegacyLookup.find(String)
Assumption: lookup may refer to LegacyLookup
```

Nếu classpath chưa có implementation hoặc runtime dùng plugin/reflection, cần báo **unknown targets/limited scope**. Không chọn một target duy nhất chỉ vì nó xuất hiện đầu tiên trong phân tích.

## 20. Heap và alias: đường dữ liệu không chỉ đi qua biến local

```java
final class Holder {
    String value;
}

static void reset(Holder holder) {
    holder.value = null;
}

static int length(Holder holder) {
    Holder alias = holder;
    reset(alias);
    return holder.value.length();
}
```

Đường gây NPE:

```text
1. holder và alias trỏ tới cùng một đối tượng heap H.
2. reset(alias) gán H.value := NULL.
3. Đọc holder.value cũng là đọc H.value.
4. holder.value.length() dereference NULL.
```

Nếu chỉ hiển thị `holder.value.length()`, người đọc khó biết vì sao checker cho rằng field đã trở thành null. Nhưng nếu analyzer **không chứng minh alias**, nó không nên viết “chắc chắn cùng đối tượng”; có thể hiển thị `may-alias` và mức tin cậy tương ứng.

### Tạo trace theo heap effects

Khi có method summary:

```text
reset(arg0):
  may-write field arg0.value := NULL
```

Trace có thể ghi “từ summary của `reset`” thay vì giả như đã inline toàn bộ body. Ghi provenance của summary giúp người đọc đánh giá tác động của dependency và false positive.

## 21. Resource leak: bằng chứng phải bao gồm đường thoát

```java
static int readFirst(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(path);
    return in.read();
}
```

Một resource leak rule có thể báo việc stream không được đóng. Trace cần:

```text
1. Files.newInputStream(path) mở một InputStream.
2. Method giữ ownership của stream trong biến "in".
3. in.read() được gọi.
4. Method thoát mà không gọi close trên đường bình thường
   và không bảo đảm close trên đường exceptional exit.
```

Đường exceptional rất quan trọng: `in.read()` có thể ném `IOException`. Việc thêm `in.close()` **chỉ sau** lệnh `read()` không đủ bảo đảm đóng khi đọc thất bại.

### Cách sửa phù hợp

```java
static int readFirstSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

Trace có thể có **nhiều đường thoát**. Với một diagnostic, chọn một đường đại diện, hoặc thể hiện rõ nhiều nhánh nếu rule cần; tránh ghép các bước của hai đường không tương thích thành một “execution trace” giả.

## 22. Taint analysis: hiện đủ source, propagation và sink

```java
// Pseudocode gắn với framework HTTP/JDBC, cần dependencies phù hợp.
String name = request.getParameter("name");
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
statement.executeQuery(sql);
```

Thông báo yếu:

```text
SQL injection at line 20.
```

Thông báo giàu bằng chứng:

```text
Dữ liệu từ tham số HTTP "name" được nối vào SQL text rồi được
truyền tới Statement.executeQuery. Việc ghép giá trị chưa tin cậy
vào cú pháp truy vấn có thể dẫn đến SQL injection.

SOURCE: request.getParameter("name")
FLOW:   name -> sql concatenation
SINK:   statement.executeQuery(sql)
FIX:    Dùng PreparedStatement và bind parameter cho giá trị dữ liệu.
```

**Một input không tin cậy không tự động đồng nghĩa exploit.** Muốn kết luận security severity/reachability cần xét authentication, authorization, framework behavior, SQL API và điều kiện thực tế. Nhưng việc source→sink được chứng minh theo mô hình phù hợp vẫn là tín hiệu hữu ích cần triage.

### Parameter binding là cơ chế khác string escaping

```java
static void search(java.sql.Connection connection, String name)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement query =
            connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?")) {
        query.setString(1, name);
        try (java.sql.ResultSet result = query.executeQuery()) {
            while (result.next()) {
                result.getLong(1);
            }
        }
    }
}
```

Sửa query an toàn về **giá trị dữ liệu** chưa chứng minh authorization đúng. Một thông báo rule SQL injection không nên tự tuyên bố đã kiểm tra chính sách quyền.

## 23. Không nhầm source, sanitizer và validation

Một analyzer có thể có mô hình:

```text
Untrusted source -> transformations -> sanitizer/guard -> sink
```

Nhưng chữ “sanitize” chỉ có ý nghĩa **theo sink và context cụ thể**:

- HTML encoding không phải SQL parameter binding.
- URL encoding không đủ chống SSRF hoặc path traversal.
- `trim()` không làm một chuỗi HTTP trở thành trusted.
- Một regex chưa chắc kiểm soát hết kiểu ký tự Unicode hoặc biến thể encoding.
- Đầu vào đã được validate về format chưa chắc được **ủy quyền**.

Trace nên ghi sự kiện sanitizer thực tế:

```text
Candidate sanitizer: allowListedOperation(input)
Verifier note: only values "read" and "summary" can pass normally
```

Nếu chưa biết callee body hoặc summary tương ứng, không gắn nhãn “sanitized” như một sự thật. Một model sanitizer sai có thể tạo **false negative** nghiêm trọng hơn thiếu một dòng explanatory text.

## 24. Những dữ kiện nào nên hiển thị trong trace?

| Dữ kiện | Nên hiện khi | Ví dụ |
| --- | --- | --- |
| Source | Có một giá trị/state gây nghi vấn | HTTP parameter, nullable return |
| Assignment | Giá trị được chuyển qua biến khác | `name = raw` |
| Branch | Nhánh quyết định khả năng tới sink | `if (enabled)` |
| Call | Chuyển qua method boundary | `service.search(name)` |
| Return | Truyền giá trị ngược về caller | `return repository.find(id)` |
| Heap write | Alias/field state là nguyên nhân | `box.value = null` |
| Exception edge | Lỗi phụ thuộc luồng ngoại lệ | `read()` throws |
| Sink | Việc vi phạm thuộc tính xảy ra ở đây | `name.length()`, `executeQuery` |
| Guard/sanitizer | Một điều kiện có thể loại rủi ro | `name != null`, allowlist |
| Assumption | Tập type/target/model chưa đầy đủ | “receiver may target implementation X” |

Không phải trace càng dài càng chính xác. **Chất lượng** đến từ việc giữ **bước thay đổi trạng thái quan trọng**, bỏ những phép gán trung gian không giúp hiểu lỗi và không trộn các path loại trừ nhau.

## 25. Thứ tự và độ dài đường đi: trình bày hai tầng

Trong IDE, nên có:

**Tầng ngắn:**

```text
HTTP input "name" reaches SQL execution without parameter binding.
Source: Controller.java:34
Sink:   Repository.java:88
```

**Tầng mở rộng:**

```text
1. Controller.java:34   getParameter("name") -> raw
2. Controller.java:35   service.search(raw)
3. Service.java:51      repository.findByName(raw)
4. Repository.java:86   sql = prefix + raw
5. Repository.java:88   executeQuery(sql)
```

Các ví dụ dòng/file là minh họa, không phải kết quả một lần quét đã thực hiện. Trình bày hai tầng cho phép người sửa đọc nhanh **vấn đề chính**, rồi mở chứng cứ nếu họ cần kiểm tra false positive.

### Tiêu chí rút gọn trace

Giữ các sự kiện:

1. Làm **đổi thuộc tính trừu tượng** của giá trị.
2. Chuyển **method/context/heap boundary** quan trọng.
3. Chọn **đường nhánh** tạo sink reachability.
4. Giải thích sự khác biệt giữa code an toàn và code nguy hiểm.

Nếu analyzer chỉ có các điểm được đánh dấu mà không đủ để dựng execution sequence, nên dùng từ **“data-flow path”** thay vì khẳng định “các bước runtime chắc chắn xảy ra đúng thứ tự”.

## 26. Thiết kế thông báo cho người dùng ở nhiều mức kinh nghiệm

Một thông báo hữu ích nên đọc được mà không cần học toàn bộ thuật ngữ analyzer, nhưng có phần chi tiết chuyên sâu cho người điều tra.

Ví dụ:

```text
Short title:
  Có thể gọi phương thức trên giá trị null

Main message:
  Kết quả Map.get(id) có thể null khi không có key, nhưng
  mã gọi .trim() mà không kiểm tra.

Technical detail:
  Abstract nullness at sink: MAYBE_NULL
  Propagation: Map.get -> local name -> invokevirtual String.trim
  Guard: none on reported path
  Scope: configured Java source + resolved classpath

Suggested action:
  Xử lý missing-key theo hợp đồng trước khi gọi .trim().
```

Phần technical detail không nên dùng những thuật ngữ như “lattice join” nếu chính finding không chứng minh được chúng có liên quan. Một message bình dân **không đồng nghĩa đánh đổi tính chính xác**.

## 27. Tách message template khỏi dữ liệu nhạy cảm

Một engine nên lưu **template** và **arguments**:

```text
Template:
  "Giá trị {valueName} từ {producer} có thể null trước {sink}."

Arguments:
  valueName = "name"
  producer  = "Map.get(id)"
  sink      = "name.trim()"
```

Lợi ích:

- Có thể dịch ngôn ngữ mà giữ rule ID ổn định.
- IDE có thể render tên symbol như mã.
- Có thể kiểm thử message template độc lập.
- Không cần nối chuỗi không kiểm soát khi xây report.

### Tránh lộ secret hoặc dữ liệu người dùng

Nếu trace chứa literal đầu vào, URI, SQL fragment hoặc path có thể chứa credential/PII, công cụ nên **ẩn/redact** theo chính sách, không tự đăng toàn bộ lên dashboard.

Ví dụ, không in:

```text
Password value: real-user-secret
Authorization: Bearer <real-token>
```

Thay bằng mô tả thuộc tính:

```text
Untrusted HTTP header value (redacted) reaches logging sink.
```

Trace vẫn cần đủ thông tin để xác minh đường dữ liệu nhưng **không nên yêu cầu đưa dữ liệu production nhạy cảm vào báo cáo**.

## 28. Thiết kế gợi ý sửa: không phải lúc nào cũng có một quick fix

Với nullness, nhiều lựa chọn có thể cùng đúng về cú pháp nhưng khác hợp đồng:

```java
String name = repository.find(id);
int length = name.length();
```

Các hướng xử lý:

1. Trả kết quả mặc định nếu không tìm thấy.
2. Ném ngoại lệ nghiệp vụ nếu không tìm thấy là lỗi.
3. Đổi API trả `Optional<String>` nếu cần diễn đạt tính tùy chọn rõ.
4. Thêm guard hoặc điều kiện trước dereference.
5. Sửa nguồn giá trị nếu contract “luôn có” đã được kiểm chứng nhưng implementation sai.

Một diagnostic nên viết:

```text
Hãy xử lý giá trị thiếu trước khi dereference theo hợp đồng API.
```

thay vì luôn yêu cầu:

```text
Replace null with "".
```

Đề xuất thứ hai có thể tạo lỗi nghiệp vụ mới. **Rule báo thuộc tính kỹ thuật; quyết định behavior phải theo yêu cầu hệ thống**.

### Auto-fix cần yêu cầu cao hơn message

Một auto-fix được công cụ đề xuất phải:

- Giữ ngữ nghĩa mong muốn theo contract trong điều kiện áp dụng.
- Không đổi side effects, exception behavior hoặc ownership ngoài ý định.
- Tránh sửa trùng khi nhiều finding chồng nhau.
- Chịu được format/code changes và đối chiếu AST/ranges.
- Có tests cho trường hợp áp dụng được và không áp dụng được.

Nếu công cụ không thể bảo đảm các điều kiện này, chỉ nên đưa **fix guidance**, không tạo patch tự động.

## 29. Công cụ có thể hiển thị evidence nhưng không có một “trace chuẩn” duy nhất

Một số analyzer tạo:

- **Control-flow trace** theo các edge CFG.
- **Data-flow trace** theo dependence graph.
- **Call trace** qua caller/callee.
- **Counterexample** từ symbolic execution.
- **Explanation** theo abstract-state joins.
- **Resource state transitions** như OPEN → ESCAPED/CLOSED.

Không nên ép mọi tool vào cùng cách viết “đường runtime” nếu evidence khác loại. Ví dụ một taint engine có thể biết **data reaches sink** mà không khẳng định đã tìm được input cụ thể tạo SQL injection; một symbolic execution engine có thể cho path constraint SAT theo model nhưng vẫn cần xác minh framework và môi trường.

**Trường loại bằng chứng** nên là một phần của báo cáo:

```text
evidenceKind:
  dataflow | controlflow | symbolic-counterexample |
  abstract-state | rule-pattern | contract-violation
```

Đây là danh sách gợi ý để thiết kế internal schema, không phải enum chính thức của chuẩn báo cáo cụ thể.

## 30. Chuẩn hóa báo cáo để tích hợp IDE, build và CI

Một bản ghi khái niệm:

```json
{
  "tool": "ExampleAnalyzer",
  "toolVersion": "example-version",
  "ruleId": "EXAMPLE_NULL_001",
  "message": "Giá trị name có thể null trước name.trim().",
  "severity": "warning",
  "confidence": "possible",
  "primary": {
    "file": "src/main/java/demo/Service.java",
    "line": 42,
    "column": 12,
    "symbol": "name.trim()"
  },
  "related": [
    {
      "file": "src/main/java/demo/Service.java",
      "line": 40,
      "kind": "nullable-producer"
    }
  ],
  "trace": [
    { "step": 1, "kind": "source", "value": "Map.get(id)" },
    { "step": 2, "kind": "assignment", "value": "name" },
    { "step": 3, "kind": "sink", "value": "name.trim()" }
  ],
  "status": "needs-triage"
}
```

**Lưu ý:** đây là **schema JSON nội bộ minh họa**, không phải một report thực tế và **không phải cấu trúc SARIF chính thức**. Tên tool, rule ID, vị trí và confidence là dữ liệu giả để minh họa thiết kế.

### Những trường không được làm mất khi chuẩn hóa

| Trường | Vì sao cần |
| --- | --- |
| Original tool/rule ID | Có thể mở tài liệu, suppression và bug pattern tương ứng |
| Source commit/module | Biết report nói tới mã nào |
| JDK/classpath/analysis scope | Truy nguyên các giới hạn phân giải kiểu |
| Primary location | Điều hướng tới chỗ sửa |
| Related locations | Giải thích nguồn và chuyển trạng thái |
| Evidence kind/trace | Đánh giá cơ chế lỗi, false positive |
| Severity/confidence riêng | Không đánh đồng tác động và độ chắc chắn |
| Raw report reference | Không mất thông tin do converter |
| Analyzer completion status | Phân biệt không có finding với scan không chạy |

Một schema chung giúp dữ liệu dễ trao đổi, nhưng **không tự xác minh trace đúng**. Việc ánh xạ tool-specific output cần các test dành riêng cho adapter.

## 31. SARIF: diễn đạt vị trí và code flow trong báo cáo công cụ

**SARIF (Static Analysis Results Interchange Format)** là một định dạng JSON chuẩn hóa cho kết quả phân tích tĩnh. Những khái niệm thường gặp gồm:

- `runs`: nhóm kết quả và metadata của một lần phân tích.
- `tool.driver` và `rules`: thông tin công cụ và các quy tắc.
- `results`: những findings.
- `ruleId` và `message`: định danh rule và thông báo.
- `locations`: primary/result locations.
- `relatedLocations`: nơi liên quan bổ sung.
- `codeFlows` và `threadFlows`: chuỗi vị trí liên quan luồng, khi công cụ có bằng chứng thích hợp.

Không phải mọi analyzer xuất SARIF, và converter có thể không giữ đầy đủ trace/bytecode provenance. **Bản thân SARIF không chứng minh một flow khả thi**, không thay thế rule tests và không tự deduplicate những kết quả cùng root cause.

### Bài học thực tế

Khi viết adapter, đừng tạo `codeFlows` “cho đủ trường” nếu tool nguồn chỉ phát một location. Tương tự, đừng bỏ qua related locations khi chuyển báo cáo thành một warning duy nhất, vì source/sink/guard chính là thứ giúp người xử lý đánh giá false positive.

## 32. Java lab độc lập: cảnh báo, đường dữ liệu và hợp đồng sửa

Tạo file `DiagnosticEvidenceLab.java`. Ví dụ sau **chạy độc lập trên JDK 11+**; nó có một method cố ý chứa khả năng NPE và một method sửa theo hợp đồng “không có key → độ dài 0”:

```java
import java.util.HashMap;
import java.util.Map;

public final class DiagnosticEvidenceLab {
    private DiagnosticEvidenceLab() {}

    // Source of nullable value trong ví dụ: Map.get có thể trả null.
    static String lookup(Map<String, String> labels, String key) {
        return labels.get(key);
    }

    // Rule target: dereference kết quả có thể null.
    static int unsafeLength(
            Map<String, String> labels,
            String key,
            boolean enabled) {
        if (!enabled) {
            return -1;
        }
        String value = lookup(labels, key);
        return value.trim().length();
    }

    // Fix theo hợp đồng của ví dụ: key thiếu -> 0.
    static int safeLength(
            Map<String, String> labels,
            String key,
            boolean enabled) {
        if (!enabled) {
            return -1;
        }
        String value = lookup(labels, key);
        if (value == null) {
            return 0;
        }
        return value.trim().length();
    }

    public static void main(String[] args) {
        Map<String, String> labels = new HashMap<>();
        labels.put("ok", " hello ");

        System.out.println(safeLength(labels, "ok", true));
        System.out.println(safeLength(labels, "missing", true));
        System.out.println(unsafeLength(labels, "missing", false));

        try {
            unsafeLength(labels, "missing", true);
        } catch (NullPointerException ex) {
            System.out.println("NPE reproduced");
        }
    }
}
```

Lệnh biên dịch/chạy để người học thực hiện:

```bash
javac DiagnosticEvidenceLab.java
java DiagnosticEvidenceLab
```

Kết quả dự kiến:

```text
5
0
-1
NPE reproduced
```

**Không khẳng định các lệnh đã được chạy trong quá trình viết bài.** Đây là một ví dụ để người học tự biên dịch và quan sát; kết quả static analyzer vẫn tùy ruleset, tool/version và cấu hình.

### Phân tích điều kiện đường lỗi

`unsafeLength(labels, "missing", true)`:

1. `enabled == true` nên không `return -1`.
2. `lookup(labels, "missing")` gọi `Map.get` và trả null vì key không tồn tại.
3. `value == null`.
4. `value.trim()` ném NPE.

Đường không lỗi:

`unsafeLength(labels, "missing", false)` trả `-1` trước lời gọi `lookup`. Một analyzer gộp nhánh có thể vẫn đánh dấu method “possible NPE”, nhưng trace gắn với **nhánh enabled=false** sẽ sai.

### Chọn primary/related locations

```text
Primary:
  unsafeLength -> value.trim()

Related:
  unsafeLength -> String value = lookup(labels, key)
  lookup       -> return labels.get(key)
  unsafeLength -> branch enabled == true

Evidence:
  Map.get may return null for missing key
  null value reaches String.trim()
```

Thông báo chính nên nhắc **kết quả `Map.get` có thể null**, không nói “key chắc chắn null”. Rule cũng không nên bắt người dùng sửa `lookup` nếu API muốn phân biệt key thiếu bằng null.

## 33. Viết test JUnit kiểm chứng hành vi, không nhầm với kiểm thử rule

Ví dụ JUnit Jupiter cần dependency và test runner tương ứng trong dự án:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class DiagnosticEvidenceLabTest {
    @Test
    void existingKeyWorks() {
        assertEquals(5,
            DiagnosticEvidenceLab.safeLength(
                Map.of("ok", " hello "), "ok", true));
    }

    @Test
    void missingKeyHasSafeFallback() {
        assertEquals(0,
            DiagnosticEvidenceLab.safeLength(
                Map.of("ok", " hello "), "missing", true));
    }

    @Test
    void disabledBranchSkipsRiskyLookup() {
        assertEquals(-1,
            DiagnosticEvidenceLab.unsafeLength(
                Map.of(), "missing", false));
    }

    @Test
    void unsafeBranchHasRuntimeCounterexample() {
        assertThrows(NullPointerException.class,
            () -> DiagnosticEvidenceLab.unsafeLength(
                Map.of(), "missing", true));
    }
}
```

Các test trên kiểm tra **runtime behavior**, không tự chứng minh một checker phát warning. Muốn kiểm thử **quy tắc**, còn phải chạy analyzer trên fixture mã tương ứng và assert **rule ID, vị trí, thông báo, trace và việc không báo trên trường hợp an toàn**.

Sau khi loại bỏ method lỗi trong code production, một test mong đợi NPE của method cũ có thể được giữ trong **rule fixture** để test detector, nhưng không nên giữ như behavior contract cho phương thức đã sửa. Phân biệt rõ **test của sản phẩm** và **test của chính analyzer**.

## 34. Golden tests cho message và source range

Một **golden test** so sánh output analyzer với kết quả mong đợi được xác nhận.

Giả sử có fixture:

```java
final class BadExample {
    static int value(String input) {
        return input.length();
    }
}
```

Nếu input của method không có hợp đồng non-null, một checker có thể báo possible dereference. Nhưng **không phải analyzer nào cũng coi tham số không annotation là nullable**. Golden fixture cần **cấu hình nullness convention rõ**, hoặc sử dụng một source chắc chắn nullable như `Map.get` để không dựa vào default mơ hồ.

Ví dụ một expectation khái niệm:

```text
ruleId: EXAMPLE_NULL_001
primarySymbol: "value.length()"
messageContains: "có thể null"
relatedKinds: ["nullable-producer", "dereference"]
codeFlowRequired: true
```

Đây không phải cú pháp của test framework cụ thể; nó cho thấy **phải kiểm tra những gì**, không chỉ “có 1 warning”.

### Hai chế độ snapshot

1. **Exact snapshot:** so message, range và trace chính xác. Hữu ích để phát hiện thay đổi UI/report không chủ ý, nhưng dễ vỡ khi đổi format/line number.
2. **Semantic assertions:** kiểm tra rule ID, symbol/sink, quan hệ source→sink, path condition và phạm vi. Thường bền vững hơn khi đổi cách trình bày.

Một test suite tốt có thể dùng cả hai: semantic assertions làm lõi, snapshot giới hạn cho những nơi định dạng là hợp đồng giao diện.

## 35. Negative tests: điều gì rule không được báo?

Nếu chỉ kiểm thử ca lỗi:

```java
String value = map.get(key);
return value.length();
```

rule rất dễ được triển khai thô thành “bất kỳ `Map.get` nào cũng báo”. Cần thêm ca an toàn:

```java
String value = map.get(key);
if (value == null) {
    return 0;
}
return value.length();
```

Và trường hợp không dùng dereference:

```java
return map.get(key); // Không tự gây NPE tại đây.
```

**Negative test** không chỉ mong đợi “0 warnings tổng thể”, mà nên kiểm tra **rule đang viết không báo** trên đoạn được xác minh an toàn. Nếu fixture còn rule khác, cần giữ riêng kết quả của từng rule.

### Các nhánh cần phủ

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Caller truyền null đến nhánh dereference | Báo và trace điều kiện đúng |
| Caller truyền null nhưng nhánh return sớm | Không tạo trace sai |
| Guard kiểm tra local variable | Nhận diện đường an toàn |
| Guard kiểm tra mutable shared field | Không giả định field không đổi khi có khả năng mutation |
| Method trả nullable | Theo dõi return qua caller |
| Method trả non-null theo body | Không tự báo vì tên method “find” |
| Missing classpath/callee | Ghi unknown, không khẳng định body chưa thấy |
| Two call sites với inputs khác nhau | Không gộp context thành trace sai mà không giải thích |

## 36. Path-trace tests: cần xác nhận từng mắt xích

Với taint rule, một test nên xác minh:

```text
Expected source: request.getParameter("name")
Expected propagation:
  local raw -> service argument -> repository query builder
Expected sink: executeQuery(sql)
Expected ordering/relationship:
  source precedes sink on reported flow
Expected message:
  dữ liệu chưa tin cậy có thể ảnh hưởng SQL text
```

Một test khác phải **không báo** khi cùng source được đưa vào `PreparedStatement.setString` như data value trong truy vấn parameterized, nếu rule chỉ kiểm tra SQL injection qua nối SQL text.

Đừng chỉ kiểm tra rằng trace có đủ tên file:

```text
Controller.java
Service.java
Repository.java
```

vì một trace có thể đi qua đúng ba file nhưng **chuyển nhầm biến**, gắn source từ request A vào sink của request B hoặc ghép hai branch bất khả thi.

## 37. Thử mutation để phát hiện thông báo/trace thiếu nhạy

**Mutation testing** đối với rule có thể thay một chi tiết nhỏ của chương trình rồi kỳ vọng finding đổi hợp lý:

| Mutation | Kỳ vọng của nullness/taint rule |
| --- | --- |
| Thêm guard `if (value == null) return;` | Nullness warning được loại khi guard chi phối sink |
| Chuyển guard xuống sau dereference | Warning vẫn còn |
| Đổi `return null` thành `return "ok"` | Lời gọi phụ thuộc có thể trở nên non-null |
| Đổi parameterized SQL thành nối chuỗi | Taint rule có thể phát thêm cảnh báo |
| Chỉ đổi tên biến | Rule vẫn nhận vấn đề, message/ranges cập nhật |
| Thêm comment trước sink | Rule vẫn nhận vấn đề, line location cập nhật |
| Đổi caller truyền literal non-null thành null | Context-specific nullness path thay đổi |
| Thêm method ghi field qua alias | Heap-aware trace cần cập nhật |

Nếu rule không đổi output khi sửa điều kiện then chốt, cần kiểm tra engine có theo dõi dữ liệu/path hay chỉ match syntax. Nếu rule phát thêm finding khi comment đổi, cần kiểm tra source mapping và fingerprint.

## 38. Determinism, trace ranking và giới hạn độ dài

Một bug có thể có nhiều đường:

```text
Source A ----\
              -> Service -> Sink
Source B ----/
```

Nếu analyzer mỗi lần chạy hiển thị một đường ngẫu nhiên, reviewer khó so sánh và snapshot dễ nhiễu. Một rule/report layer có thể:

- Ưu tiên trace ngắn, liên quan và dễ xác minh.
- Sắp thứ tự ổn định theo source/sink và ký hiệu.
- Giới hạn số trace hiển thị, nhưng có metadata về số trace còn lại.
- Không cắt bỏ **source hoặc sink** chỉ để rút ngắn.
- Giữ liên kết tới báo cáo gốc đầy đủ nếu có.

**Trace ngắn nhất không nhất thiết là trace có giá trị nhất.** Với security, một đường từ public HTTP entry point tới sink có thể quan trọng hơn một đường từ test helper. Cần xếp hạng theo **ngữ nghĩa và rủi ro được kiểm chứng**, không chỉ độ dài.

### Khi bị giới hạn tài nguyên

Nếu analyzer timeout hoặc trace bị cắt do ngân sách:

```text
Evidence incomplete: analysis budget exhausted.
Partial path: Controller -> Service -> [unknown callee].
```

Không tạo một chuỗi bước đầy đủ giả tưởng rồi cho thấy như đã chứng minh. **Analysis incomplete** phải được phân biệt với “không có vấn đề”.

## 39. Giảm false positive bằng chất lượng evidence, không chỉ lọc sau cùng

Một diagnostic có source/sink rõ nhưng path condition bất khả thi **không phải cảnh báo tốt**. Những chiến lược:

1. **Path feasibility:** xét điều kiện nhánh khi rule yêu cầu.
2. **Context sensitivity:** phân biệt caller khác nhau truyền dữ liệu khác nhau.
3. **Heap/alias model:** liên kết field/collection đúng object.
4. **Method summaries:** dùng hợp đồng return/side effects được chứng minh hoặc mô hình bảo thủ phù hợp.
5. **Framework models:** nhận diện entry points và sanitizers/sinks đúng phiên bản.
6. **Unknown handling:** không tự coi unknown là safe hoặc unsafe chắc chắn.
7. **Diagnostic ranking:** ưu tiên findings có evidence tốt và tác động lớn, nhưng vẫn giữ findings còn chưa chắc chắn theo chính sách.

Tăng độ chính xác có chi phí phân tích. Rule designer cần đo **false-positive rate trên bộ fixture đã triage**, runtime/CI latency và false-negative cases. Không nên tùy tiện giảm cảnh báo bằng cách **bỏ kiểm tra các đường phức tạp** mà không báo coverage gap.

## 40. Khi nào nên báo một finding, khi nào nên tách?

Một điểm code có thể có nhiều vi phạm:

```java
statement.executeQuery(prefix + request.getParameter("q").trim());
```

Có thể có:

- NPE nếu `getParameter("q")` trả null và gọi `trim()`.
- SQL injection nếu dữ liệu chưa tin cậy đi vào SQL text.

Hai rule có **cùng location hoặc cùng source**, nhưng thuộc tính, mức ảnh hưởng và cách sửa khác nhau. Không gộp thành một message “unsafe input” thiếu cụ thể.

Mặt khác, một nguyên nhân duy nhất làm nhiều caller bị NPE có thể được **liên kết** dưới một work item nhưng phải giữ findings riêng hoặc ít nhất các traces chính. Không tạo một message dài gom mọi vi phạm chỉ để giảm số issue hiển thị.

### Một quy tắc triage hợp lý

| Quan hệ | Cách trình bày |
| --- | --- |
| Hai detector báo cùng root cause và cùng sink | Có thể nhóm theo issue, giữ provenance từng rule |
| Một nguồn gây lỗi ở nhiều callers | Liên kết các traces, chỉ rõ reachability khác nhau |
| Một dòng có NPE và SQL injection | Hai findings hoặc hai subissues riêng |
| Một report được import hai lần | Loại bản sao kỹ thuật, giữ report gốc |
| Cùng text message nhưng path khác | Không auto-dedup chỉ dựa vào text |

## 41. Phối hợp IDE, build và CI để thông báo không bị lệch

Một finding hiển thị trong IDE có thể khác kết quả CI vì:

- IDE quét file đang sửa chưa được compile, CI quét commit đã push.
- JDK, classpath, module path hoặc generated code khác.
- Checker/plugin/rule version khác.
- IDE chạy incremental analysis, CI chạy full scan.
- Một source annotation được IDE hiểu nhưng bytecode analyzer không có metadata tương ứng.
- CI áp baseline/suppression hoặc quality profile khác.

### Metadata cần đi cùng report

```text
Git commit:
Module / source set:
JDK / language or bytecode target:
Analyzer / plugin version:
Ruleset / enabled checks:
Classpath / module path assumptions:
Generated code present:
Scan scope / exclusions:
Analysis complete / partial / failed:
```

Không nên mô tả “CI sạch” chỉ vì tổng findings bằng 0 nếu scan chưa hoàn thành hoặc thiếu module. Một thông báo tốt chỉ đáng tin khi **đầu vào và trạng thái phân tích** cũng được ghi nhận.

## 42. Chỉ số đo chất lượng một thông báo

Số lượng findings không đủ đánh giá rule. Những chỉ số có thể theo dõi:

| Chỉ số | Câu hỏi |
| --- | --- |
| True-positive rate trên mẫu triage | Bao nhiêu finding đúng theo tiêu chí đã công bố? |
| False-positive rate trên mẫu triage | Bao nhiêu cảnh báo không có đường lỗi hợp lệ? |
| Location accuracy | Primary range có trỏ đúng expression/sink? |
| Trace validity | Bước nguồn→sink/call/branch có được xác minh? |
| Actionability | Người nhận có thể xác định nguyên nhân và cách xử lý? |
| Time to triage | Mất bao lâu để quyết định true/false/unknown? |
| Fix success and regression | Sau sửa, rule/test cho đúng kết quả? |
| Noise from duplicates | Có bao nhiêu bản ghi là cùng một vấn đề? |
| Scan completion/coverage | Mức độ bao phủ thực tế của ruleset? |
| Message stability | Refactor nhỏ có làm output thay đổi vô lý? |

### Đừng đánh đồng metric

Một rule ít warning có thể có **false negatives**. Một rule có trace dài có thể vẫn có **path bất khả thi**. Một rule có location chính xác nhưng message “Security issue” có thể thiếu tính hành động. Khi tối ưu, đo **đúng thuộc tính cần cải thiện** bằng bộ dữ liệu có nhãn và phần unknown được ghi riêng.

## 43. Checklist review trước khi phát hành một quy tắc

| Câu hỏi | Đạt khi |
| --- | --- |
| Rule spec rõ? | Biết predicate, source/sink, domain, assumptions |
| Rule ID ổn định? | Có định danh và tài liệu/phiên bản |
| Message đúng độ chắc chắn? | Không nhầm possible với confirmed |
| Message đủ hành động? | Có giá trị, operation và hậu quả |
| Primary location hợp lý? | Highlight đúng sink/expression |
| Related locations có ích? | Nêu nguồn, propagation, guard hoặc effect |
| Trace nhất quán? | Không ghép nhánh mâu thuẫn |
| Call trace đúng? | Mapping arguments/returns và dynamic target |
| Alias/heap được tôn trọng? | Không tạo quan hệ trỏ cùng object khi chưa có cơ sở |
| Unknown/timeout rõ? | Không báo full path khi model thiếu |
| Gợi ý fix an toàn? | Không tự chọn behavior ngoài contract |
| Không lộ secrets? | Giá trị nhạy cảm bị che phù hợp |
| Có positive tests? | Phát warning trên mã lỗi đã xác minh |
| Có negative tests? | Không báo trên trường hợp gần giống nhưng an toàn |
| Có location/trace tests? | Kiểm tra cả thông điệp và đường chứng cứ |
| Có CI/source mapping? | Ghi commit, tool version và scan status |
| Có rollback? | Có thể xử lý rule gây noise mà không che lỗi khác |

Checklist này là khung giáo dục, không phải tuyên bố một công cụ cụ thể đáp ứng mọi mục theo mặc định.

## 44. Bài tập tình huống

### Bài A — Viết lại một thông báo quá mơ hồ

Finding ban đầu:

```text
Bad pointer at Example.java:25.
```

Đoạn mã:

```java
String label = labels.get(key);
return label.length();
```

Hãy tạo message theo mẫu: **đối tượng – nguồn – sink – điều kiện – hậu quả – hành động**. Chọn primary location, một related location và gợi ý sửa không áp đặt nghiệp vụ.

### Bài B — Hai dereference cùng dòng

```java
return user.getProfile().getName().trim();
```

Giả sử `user` và kết quả `getProfile()` có nullness khác nhau. Hãy:

1. Liệt kê các receiver có thể gây NPE.
2. Chọn range riêng cho mỗi warning.
3. Giải thích vì sao gạch chân toàn dòng không đủ.
4. Viết message phân biệt `user == null`, `profile == null` và `name == null`.

### Bài C — Đường nhánh bất khả thi

Với `guarded(value)` mục 17, một checker cho trace “value null → nhánh value non-null → dereference”. Hãy viết path condition, kết luận SAT/UNSAT và mô tả test để rule **không báo** trường hợp này.

### Bài D — Interprocedural call trace

`Service.normalize` gọi `Repository.findName`, kết quả có thể null, rồi `Controller.render` gọi `trim`. Thiết kế trace có **call, return, local assignment và sink**; chỉ rõ khi nào trace phải ghi “unknown callee body”.

### Bài E — Taint HTTP → SQL

Từ request `q` tới `Statement.executeQuery` qua ba lớp:

1. Chọn primary location.
2. Chọn source location và các điểm propagation.
3. Viết message tránh khẳng định exploit đã được chứng minh.
4. Viết test dương cho code nối SQL và test âm cho `PreparedStatement` bind value.
5. Nêu lý do SQL parameterization không giải quyết authorization.

### Bài F — Resource leak

Một method mở `InputStream` rồi gọi `read()` và trả kết quả. Hãy thiết kế hai trace: một đường bình thường và một đường `IOException`. Vị trí nào nên là primary? Khi nào cần đưa allocation làm related location?

### Bài G — Heap alias

Với `Holder` mục 20, hãy vẽ heap object H và hai reference `holder`/`alias`. Viết trace 4 bước và một negative test trong đó hai reference trỏ hai object khác nhau.

### Bài H — Thiết kế golden test

Tạo một fixture cho rule possible NPE có:

- Rule ID giả định.
- Primary method/symbol và source range.
- Expected message fragments.
- Related location/source.
- Path condition.
- Negative fixture có guard.

Trình bày test nào kiểm tra **đúng thông điệp**, test nào kiểm tra **đúng ngữ nghĩa**. Vì sao chỉ assert “one warning” chưa đủ?

### Bài I — Report conversion

Một bytecode analyzer chỉ có method signature và bytecode offset, không có source line. Hãy chuyển sang report cho IDE mà **không tạo line number giả**; ghi limitation và dữ liệu để người dùng truy nguyên.

### Bài J — False positive do context sensitivity

Hai caller gọi `identity(String)` với đối số khác nhau; caller A luôn truyền non-null nhưng checker gộp return thành `MAYBE_NULL`. Hãy:

1. Phân tích vì sao một summary thô gây warning.
2. Tạo thông báo trung thực nếu path chưa được chứng minh.
3. Đề xuất test dương/âm cho hai contexts.
4. Nêu cách cải thiện summary/rule để loại false positive.

### Bài K — Security và độ tin cậy

Một báo cáo ghi `"SQL injection confirmed"` nhưng tool chỉ có taint path và chưa giải path feasibility. Hãy viết lại severity/confidence/evidence fields và nói rõ bằng chứng bổ sung cần có để sử dụng từ `confirmed`.

### Bài L — Kiểm tra sau refactor

Developer thêm 40 dòng comment phía trước một sink; output scanner đổi line number nhưng cùng root cause. Hãy nêu cách test message/location sau refactor và vì sao không nên dùng số dòng làm fingerprint duy nhất.

## 45. Các ngộ nhận thường gặp

1. **“Rule phát đúng warning là hoàn thành.”** Message, location và chứng cứ còn quyết định khả năng sửa.
2. **“Chỉ cần in `possible NPE`.”** Người dùng cần biết giá trị, nguồn và dereference.
3. **“Primary location luôn phải là source.”** Với nhiều rule, sink mới là nơi bắt đầu sửa thuận tiện.
4. **“Gạch chân toàn method cũng đủ.”** Nó làm mất expression cụ thể.
5. **“Bytecode analyzer luôn biết cột source.”** Metadata có thể không có hoặc không chính xác.
6. **“Một data-flow graph path chắc chắn là execution path khả thi.”** Path conditions có thể mâu thuẫn.
7. **“Solver trả UNKNOWN nghĩa là có lỗi thật.”** UNKNOWN không phải SAT.
8. **“Có cùng file và dòng thì chỉ là một lỗi.”** NPE và SQL injection có thể độc lập.
9. **“Thông báo nên nói chắc chắn để người dùng chú ý.”** Khẳng định vượt bằng chứng làm mất lòng tin.
10. **“Severity HIGH đồng nghĩa bằng chứng chắc chắn.”** Impact và confidence khác nhau.
11. **“Một lời gọi unknown được xem là sanitizer.”** Không có body/model thì không tự kết luận an toàn.
12. **“Trace càng dài càng tốt.”** Trace thừa bước có thể che nguyên nhân.
13. **“Một source/sink pair đủ mô tả mọi security finding.”** Context, sanitizer và điều kiện cần được xét.
14. **“Không cần test location.”** Finding trỏ sai dòng có thể khiến người dùng không sửa được.
15. **“Test runtime fail chứng minh rule đã chạy.”** Hai loại kiểm thử khác nhau.
16. **“Test chỉ ca có lỗi là đủ.”** Cần negative tests để tránh checker quá rộng.
17. **“Snapshot output là bằng chứng ngữ nghĩa.”** Snapshot có thể ổn định dù trace sai.
18. **“Fix mọi null bằng chuỗi rỗng.”** Hợp đồng nghiệp vụ có thể yêu cầu ngoại lệ hoặc `Optional`.
19. **“Báo cáo analyzer không có thông tin nhạy cảm.”** Literal/trace có thể chứa secrets.
20. **“SARIF tự chứng minh kết quả.”** Đây là cách biểu diễn, không xác minh engine.
21. **“Scan timeout mà không có finding thì code an toàn.”** Scan phải hoàn thành và đúng scope.
22. **“Thông báo có từ `confirmed` luôn chính xác hơn.”** Chỉ dùng khi mô hình/bằng chứng đủ.
23. **“Cứ thấy warning cũ sau refactor là vấn đề mới.”** Line/location thay đổi không tự đổi root cause.
24. **“Cùng ID rule ở mọi version có cùng semantics.”** Cần đọc version/config và thay đổi checker.
25. **“Bất kỳ báo cáo nào cũng có thể tự động sửa.”** Auto-fix cần chứng minh không phá behavior.

## 46. Câu hỏi tự kiểm tra cuối bài

1. Diagnostic gồm các thành phần nào ngoài message text?
2. Vì sao cần viết rule specification trước khi tối ưu câu chữ?
3. Một thông báo NPE tốt nên nêu những dữ liệu gì?
4. Phân biệt severity, confidence, priority và exploitability.
5. Primary và related location phục vụ hai mục tiêu nào?
6. Khi nào source position trên bytecode không đủ để xác định column?
7. Tại sao generated source location có thể không phải chỗ người dùng nên sửa?
8. Một trace gồm file list khác gì một trace gồm causal events?
9. Phân biệt data dependence path và một đường runtime khả thi.
10. Với `if (value == null) return;`, tại sao trace null→dereference sau guard là không hợp lệ trong điều kiện đơn giản?
11. Solver trả `UNSAT`, `SAT` và `UNKNOWN` có ý nghĩa gì trong phạm vi mô hình?
12. Dynamic dispatch làm việc xác nhận call trace khó như thế nào?
13. Vì sao alias/heap write cần có mặt trong một số NPE traces?
14. Resource leak cần chứng cứ exceptional exit ra sao?
15. Với taint SQL, cần phân biệt source, sanitizer và sink như thế nào?
16. Tại sao một regex hoặc `trim()` không tự làm đầu vào HTTP an toàn cho mọi sink?
17. Một message template và message arguments giúp quốc tế hóa như thế nào?
18. Làm sao tránh lộ dữ liệu nhạy cảm khi hiển thị path evidence?
19. Khi nào chỉ nên đưa fix guidance thay vì auto-fix?
20. Tại sao không nên tạo `codeFlows` giả trong báo cáo khi tool nguồn chỉ có một location?
21. Runtime unit test khác analyzer golden test ở điểm nào?
22. Negative tests giúp giảm false positive ra sao?
23. Golden test cần kiểm tra location/trace ngoài rule ID như thế nào?
24. Khi nào một finding nên có nhiều related locations?
25. Vì sao không deduplicate NPE và SQL injection dù cùng source line?
26. Điều gì cần ghi để so sánh IDE và CI về một finding?
27. Metric nào phản ánh khả năng hành động, ngoài số warnings?
28. Một rule có trace đẹp nhưng path constraint mâu thuẫn cần được đánh giá thế nào?
29. Khi nào nên hiển thị `analysis incomplete` thay cho một path đầy đủ?
30. Sau khi nâng cấp analyzer, những bài test nào giúp bảo vệ chất lượng diagnostic?

**Ghi nhớ:** Thiết kế một rule phân tích tĩnh Java không dừng ở việc tính ra một abstract state rồi in “warning”. Một diagnostic đáng tin cần **thông báo đúng thuộc tính và đúng mức chắc chắn**, **primary location trỏ đúng thao tác gây vấn đề**, **related locations chỉ rõ nguồn/điều kiện**, và **trace nhất quán theo CFG, luồng dữ liệu, lời gọi, heap/alias hoặc exception flow**. Mọi kết luận phải dựa trên chứng cứ có thật; khi còn thiếu model/classpath hoặc solver trả unknown, hãy nói rõ giới hạn thay vì tạo counterexample tưởng tượng. Kiểm thử rule phải bao gồm **cảnh báo dương, trường hợp âm, vị trí, nội dung, độ khả thi của trace và hồi quy sau sửa**, rồi kiểm tra report từ IDE đến CI. **Một cảnh báo tốt không chỉ nói “có thể sai”, mà giúp người phát triển hiểu “điều gì có thể sai, vì sao, ở đâu và nên kiểm chứng/sửa như thế nào”.**
