# Lập bộ mẫu có nhãn và xác định tiêu chí đúng sai

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học nguyên lý phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến những quy tắc phát hiện lỗi và nguy cơ bảo mật. Khi đánh giá hoặc lựa chọn một công cụ, câu hỏi quan trọng không chỉ là công cụ có nhiều tính năng hay chạy nhanh đến đâu, mà là **nó phát hiện đúng những vấn đề nào, bỏ sót điều gì, và kết quả đó được xác minh bằng chứng cứ nào**.

Bài học thuộc chương **Đánh giá và chọn công cụ**, với đề mục **“Lập bộ mẫu có nhãn và xác định tiêu chí đúng sai”**. Ta sẽ thiết kế một tập chương trình Java có nhãn, xây dựng ground truth độc lập, quy định đơn vị đánh giá và cách xử lý trường hợp chưa đủ bằng chứng. Bộ mẫu có nhãn là cơ sở để so sánh các scanner, theo dõi regression sau khi đổi rule hoặc nâng phiên bản, và chọn công cụ phù hợp với rủi ro của dự án.

Một tập mã có nhiều cảnh báo chưa chắc là benchmark tốt. Nếu nhãn được lấy từ chính scanner đang đánh giá, nếu mọi file không có cảnh báo đều bị gắn nhãn “an toàn”, hoặc nếu chỉ chọn những ví dụ nhỏ dễ phát hiện, các chỉ số có thể đẹp nhưng không phản ánh khả năng trên dự án thật.

**Nguyên tắc trung tâm:** nhãn phải dựa trên bằng chứng độc lập; tiêu chí phải được định nghĩa trước khi chạy công cụ; và kết quả chưa xác minh phải được giữ ở trạng thái **unknown/unlabeled**, không ép thành âm tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **mục đích đánh giá**, đối tượng sử dụng và phạm vi thuộc tính cần kiểm tra của một bộ phân tích Java.
2. Chọn **đơn vị đánh giá** phù hợp: project, module, file, method, sink, finding hay root cause.
3. Thiết kế taxonomy nhãn cho bug, nullness, resource leak, taint/security, style và vấn đề kiến trúc.
4. Phân biệt **positive, negative, unknown, not applicable và out of scope**.
5. Xây dựng ground truth từ code review, hợp đồng, test, nhân chứng lỗi, phân tích luồng dữ liệu và nguồn xác minh độc lập.
6. Thiết kế quy trình gán nhãn, hai người review, phân xử bất đồng và ghi lại bằng chứng.
7. Lấy mẫu có tính đại diện, kiểm soát mất cân bằng lớp, trùng lặp, dữ liệu rò rỉ giữa tập train/dev/test và sai lệch theo dự án.
8. Chuẩn hóa môi trường Java: JDK, source level, compiler flags, classpath, dependency, generated code và bytecode.
9. Định nghĩa oracle để so kết quả scanner với nhãn, bao gồm matching rule ID, vị trí, data-flow path và root cause.
10. Tính và diễn giải precision, recall, specificity, F1, tỷ lệ unknown, chi phí triage và các chỉ số theo rủi ro.
11. So sánh công cụ trong điều kiện công bằng, tái hiện được và không che giấu giới hạn phân tích.
12. Duy trì bộ dữ liệu theo version để dùng trong lựa chọn công cụ và regression testing.

## 2. Vì sao cần bộ mẫu có nhãn?

Một static analyzer thường tạo ra danh sách findings. Danh sách đó tự nó **không cho biết bao nhiêu cảnh báo là đúng, bao nhiêu là sai, và bao nhiêu lỗi thật chưa được phát hiện**.

Ví dụ, hai công cụ được chạy trên cùng một module Java:

~~~text
Tool A:
  findings reported: 120
  confirmed true positives: 72
  confirmed false positives: 48

Tool B:
  findings reported: 60
  confirmed true positives: 54
  confirmed false positives: 6
~~~

Chỉ nhìn tổng findings, A có vẻ “phát hiện nhiều hơn”. Khi đã có nhãn độc lập, B có precision cao hơn. Tuy nhiên, chưa thể kết luận B tốt hơn toàn diện: cần biết **số false negatives**, độ bao phủ, loại rủi ro, thời gian chạy và phạm vi rule.

Bộ dữ liệu có nhãn giúp trả lời:

- Công cụ có phát hiện được những lỗi đã biết không?
- Công cụ có báo nhầm trên những trường hợp đã chứng minh an toàn không?
- Công cụ có hiểu đúng source, sink, guard, alias, exception và library contract không?
- Công cụ có bỏ sót lỗi liên phương thức hoặc lỗi chỉ xảy ra trên đường hiếm không?
- Kết quả có lặp lại khi chạy trên cùng revision và cấu hình không?
- Chi phí xử lý findings có phù hợp với nhóm phát triển không?

### 2.1. Bộ mẫu không phải danh sách output của scanner

Có hai loại dữ liệu cần tách:

1. **Dataset/oracle:** chương trình, metadata, nhãn và bằng chứng được chuẩn bị độc lập.
2. **Scanner result:** output của một công cụ cụ thể trên dataset đó.

Nếu dùng output Tool A để gắn nhãn cho dataset rồi đánh giá Tool A trên chính dataset đó, kết quả bị **rò rỉ nhãn (label leakage)** và có thể tự xác nhận sai sót của công cụ.

### 2.2. Bộ mẫu phục vụ nhiều mục tiêu

| Mục tiêu | Bộ mẫu cần ưu tiên |
| --- | --- |
| Kiểm tra một rule mới | Fixture nhỏ, dương/âm đối lập và boundary cases |
| Chọn công cụ cho repository | Project/module thực tế, dependency và framework phù hợp |
| Đo năng lực phát hiện bảo mật | Source/sink, taint flow, exploitability và negative controls |
| Đánh giá nullness/resource | Guard, alias, exceptional exits, contracts |
| Kiểm tra nâng version | Regression corpus ổn định, cùng môi trường |
| Đo tổng chi phí vận hành | Findings có nhãn, effort triage, thời gian và tài nguyên |

Không có một tập duy nhất phù hợp mọi câu hỏi. Một bộ micro-fixtures tốt để debug rule có thể không đại diện cho codebase doanh nghiệp.

## 3. Xác định câu hỏi và phạm vi đánh giá

Trước khi thu thập mã, hãy viết câu hỏi đánh giá dưới dạng cụ thể.

Ví dụ:

~~~text
Question:
  Công cụ nào phát hiện tốt hơn SQL injection trong Java service
  sử dụng JDBC và framework web hiện tại?

Population:
  Các module production Java của tổ chức.

Target property:
  Untrusted data có thể ảnh hưởng cấu trúc SQL tại execution sink.

Required behavior:
  Phát hiện đường source-to-sink chưa được xử lý an toàn.
  Không báo nhầm khi giá trị được bind bằng PreparedStatement
  hoặc identifier được chọn từ allowlist đã xác minh.

Constraints:
  JDK/source level, build tool, CI time budget, license and integration.
~~~

Đây là ví dụ định hướng. Khi đánh giá thực tế, cần nêu framework, API và phiên bản dependency đúng với repository.

### 3.1. Phân biệt mục tiêu đánh giá

- **Detection capability:** có phát hiện được thuộc tính cần tìm không?
- **Precision:** trong các findings được báo, bao nhiêu finding đúng?
- **Recall:** trong các vấn đề thật của tập đánh giá, bao nhiêu được tìm thấy?
- **Coverage:** công cụ đã phân tích được bao nhiêu phần phạm vi yêu cầu?
- **Usability:** developer có hiểu và xác minh được finding không?
- **Performance:** thời gian, CPU, peak memory và độ ổn định?
- **Integration:** có chạy đúng trong Gradle/Maven, IDE và CI không?
- **Governance:** có quản lý suppression, baseline, audit và version không?

Không dùng một điểm tổng duy nhất nếu nó che mất một thuộc tính bắt buộc, ví dụ công cụ không thể phân tích Java version của dự án.

### 3.2. Định nghĩa những gì nằm ngoài phạm vi

Ví dụ một benchmark SQL injection có thể chỉ đánh giá:

- JDBC string concatenation.
- PreparedStatement value binding.
- Dynamic identifier allowlist.
- Flow qua helper và field.

Nó có thể **không** đánh giá authorization, stored procedure semantics, ORM-specific query construction hoặc mọi loại injection khác. Ghi rõ giới hạn để không diễn giải kết quả vượt quá dataset.

## 4. Chọn đơn vị đánh giá

Một lỗi có thể được báo ở nhiều cấp khác nhau. Nếu không định nghĩa đơn vị, số liệu giữa hai công cụ sẽ khó so sánh.

| Đơn vị | Ý nghĩa | Khi hữu ích | Rủi ro |
| --- | --- | --- | --- |
| **Project** | Một repository hoặc sản phẩm | Đánh giá rollout thực tế | Quá thô để phân tích từng rule |
| **Module** | Một thành phần build | Đo coverage theo module | Có thể chia nhỏ một lỗi liên module |
| **File** | Một source/bytecode file | Đo phạm vi parser | Một file có nhiều issue |
| **Method/site** | Method hoặc vị trí có nguy cơ | So rule và location | Một root cause có nhiều sites |
| **Finding** | Một diagnostic do tool xuất | Đánh giá output và triage | Tool có thể gộp/tách khác nhau |
| **Root cause** | Một lỗi gốc đã xác minh | Đánh giá vấn đề thực tế | Cần quy tắc dedup/adjudication |
| **Source-to-sink path** | Một luồng dữ liệu cụ thể | Taint/security analysis | Một lỗi có nhiều path hợp lệ |

### 4.1. Chọn đơn vị theo câu hỏi

Nếu câu hỏi là “Tool có báo đúng vị trí dereference null không?”, dùng **site-level**. Nếu câu hỏi là “Tool có giúp đội tìm các lỗi SQL injection khác nhau không?”, dùng **root-cause-level**. Nếu câu hỏi là “Bao nhiêu module đã được quét?”, dùng **module coverage**.

Có thể báo nhiều đơn vị song song, nhưng không được cộng hoặc chia lẫn chúng.

### 4.2. Một lỗi có thể tạo nhiều findings

Ví dụ cùng một biến không tin cậy được đưa vào ba câu SQL ở ba method. Scanner có thể:

- Báo ba diagnostics tại ba sink.
- Gộp thành một issue theo source/root cause.
- Báo một path tổng hợp.
- Chỉ báo vị trí đầu tiên.

Oracle cần xác định **đơn vị đúng** và quy tắc dedup trước khi tính precision/recall.

## 5. Taxonomy: phân loại lỗi và thuộc tính

Một bộ mẫu nên có taxonomy ổn định để nhóm kết quả. Taxonomy không chỉ là danh sách severity; nó mô tả **thuộc tính chương trình**.

| Nhóm | Ví dụ thuộc tính | Thông tin cần gắn nhãn |
| --- | --- | --- |
| **Nullness** | Possible null dereference | Source of null, guard, call path |
| **Bounds** | Array/list index out of range | Index range, length, branch condition |
| **Arithmetic** | Divide by zero, overflow | Java numeric semantics, path condition |
| **Resource** | File/stream/socket leak | Ownership, close, exceptional path |
| **Taint/security** | SQL/command/path injection | Source, propagation, sanitizer, sink |
| **Concurrency** | Data race, unsafe publication | Thread context, synchronization |
| **API misuse** | Invalid lifecycle/order | Contract, call sequence |
| **Error handling** | Swallowed exception, invalid fallback | Exception flow and intended behavior |
| **Architecture** | Forbidden dependency/cycle | Module boundary and policy |
| **Style/maintainability** | Naming, braces, complexity | Rule profile and source scope |

### 5.1. Tách category khỏi severity

`Null dereference` là category; `High` là đánh giá mức độ theo policy/tool. Cùng một category có thể có impact khác nhau tùy endpoint, dữ liệu và khả năng kích hoạt.

Không gắn nhãn severity chỉ dựa trên tên rule. Cần có tiêu chí, ví dụ:

- **Impact:** hậu quả nếu lỗi xảy ra.
- **Reachability/exposure:** đường gọi có thể được người dùng hoặc hệ thống bên ngoài kích hoạt không?
- **Exploitability:** có bằng chứng điều kiện khai thác?
- **Confidence:** ground truth và đường phân tích được xác minh tới mức nào?
- **Asset sensitivity:** dữ liệu hoặc dịch vụ bị ảnh hưởng có quan trọng không?

### 5.2. Phân loại kết quả gán nhãn

Một schema hữu ích có thể gồm:

- `CONFIRMED_VIOLATION`: có bằng chứng đủ mạnh về vi phạm.
- `CONFIRMED_NO_VIOLATION`: đã kiểm tra và không có vi phạm thuộc thuộc tính được xét.
- `POTENTIAL`: có đường đáng ngờ nhưng chưa đủ chứng cứ.
- `UNKNOWN`: chưa thể kết luận.
- `NOT_APPLICABLE`: rule không áp dụng cho fixture.
- `OUT_OF_SCOPE`: trường hợp nằm ngoài mục tiêu benchmark.
- `INVALID_FIXTURE`: dữ liệu/fixture không hợp lệ hoặc không tái hiện được.

Không ép `UNKNOWN` thành negative. Đó là một trong những cách làm recall/precision giả tạo.

## 6. Ground truth: xác định nhãn bằng bằng chứng độc lập

**Ground truth** là kết luận tham chiếu của bộ đánh giá về việc thuộc tính có vi phạm hay không, kèm bằng chứng và giả định.

Nó không nhất thiết là “chân lý tuyệt đối” cho mọi chương trình. Một số thuộc tính phụ thuộc môi trường, framework, configuration hoặc input. Vì vậy, ground truth cần **ghi rõ phạm vi và điều kiện**.

### 6.1. Thứ bậc bằng chứng gợi ý

| Bằng chứng | Giá trị | Giới hạn |
| --- | --- | --- |
| **Nhân chứng tái hiện được** | Có input/path gây lỗi trong môi trường xác định | Chỉ chứng minh trường hợp đó |
| **Phân tích ngữ nghĩa/CFG** | Chỉ ra đường và điều kiện vi phạm | Cần đúng mô hình Java/framework |
| **Contract/API đã xác minh** | Ràng buộc đầu vào/đầu ra/side effects | Contract có thể không được runtime enforce |
| **Test có assertion cụ thể** | Tái hiện expected behavior/exception | Test không bao phủ mọi input |
| **Code review độc lập** | Kết hợp hiểu nghiệp vụ và kỹ thuật | Cần reviewer có năng lực |
| **Incident/CVE/bug report có liên kết** | Bằng chứng thực tế về lỗi | Phải map đúng version/code path |
| **Output của scanner đang đánh giá** | Cho biết công cụ đã báo gì | Không được dùng làm ground truth duy nhất |

### 6.2. Ví dụ ground truth cho NPE

~~~java
final class NullWitness {
    static int length() {
        String name = null;
        return name.length();
    }
}
~~~

Đường lỗi được xác định trực tiếp: `name` nhận null rồi dereference. Đây là **confirmed violation** cho rule null dereference tại site tương ứng.

Một negative:

~~~java
final class NullGuard {
    static int length(String name) {
        if (name == null) {
            return 0;
        }
        return name.length();
    }
}
~~~

Tại site `name.length()`, nhánh null đã return. Đây là **confirmed no violation** đối với NPE ở site này, trong giả định biến không bị thay đổi qua side effect giữa guard và dereference.

### 6.3. Một lần chạy không lỗi không đủ làm ground truth âm tính

Ví dụ test `input != null` chạy thành công không chứng minh method không thể nhận null. Muốn gắn nhãn âm, cần chứng minh theo contract/flow hoặc kiểm tra toàn bộ đường liên quan trong phạm vi đã định.

**“Không tìm thấy bằng chứng lỗi” khác “đã xác minh không có lỗi”.**

## 7. Positive, negative, unknown và not applicable

Bộ dữ liệu nên phân biệt rõ các trạng thái:

| Nhãn | Diễn giải | Có dùng làm negative trong metric không? |
| --- | --- | --- |
| **Positive** | Vi phạm đã xác minh | Không |
| **Negative** | Không có vi phạm trong thuộc tính/phạm vi được định nghĩa | Có |
| **Unknown** | Chưa đủ chứng cứ | Không |
| **Not applicable** | Rule không áp dụng theo điều kiện đã định | Thường loại khỏi denominator |
| **Out of scope** | Không nằm trong phạm vi mục tiêu | Không |
| **Invalid** | Fixture/setup không hợp lệ | Loại khỏi đánh giá, báo riêng |

Một file không có finding trong report **không tự động là negative**. Nó có thể không được quét, rule bị disable, scanner timeout hoặc file nằm ngoài scope.

### 7.1. Unknown không phải một loại lỗi

Ví dụ method gọi thư viện proprietary, không có source, bytecode hoặc contract:

~~~java
String value = vendorClient.fetch(key);
return value.length();
~~~

Nếu không biết `fetch` có thể trả null không, ground truth NPE có thể là `UNKNOWN`. Có thể tạo một fixture khác với implementation có nhân chứng hoặc contract đã xác minh để có nhãn dứt khoát.

### 7.2. Not applicable cần điều kiện rõ

Một rule `MissingJavadoc` có thể chỉ áp dụng public API; file fixture chỉ chứa local private helper có thể là `NOT_APPLICABLE` theo policy. Không được đếm nó là TN nếu mục tiêu là đo khả năng phát hiện trên các target mà rule phải xử lý.

## 8. Thiết kế schema nhãn

Mỗi fixture hoặc issue cần có định danh ổn định, nhãn, phạm vi và bằng chứng. Ví dụ schema **khái niệm**:

~~~yaml
dataset_id: java-static-analysis-eval
dataset_version: "1.0"

case_id: NULL-INTERPROC-001
language: Java
source_level: 17
category: nullness
rule_property: possible-null-dereference

unit:
  kind: method-site
  symbol: "NullPositiveCall.length(java.lang.String)"
  expression: "value.length()"

label:
  status: CONFIRMED_VIOLATION
  confidence: HIGH
  rationale: "Caller passes null and callee dereferences it."
  evidence:
    - "call path: trigger -> length(null)"
    - "dereference site: value.length()"

scope:
  requires_interprocedural: true
  required_files:
    - "NullPositiveCall.java"
  dependencies: []

expected:
  diagnostic_category: nullness
  primary_site: "value.length()"
  finding_count: 1

provenance:
  reviewed_by:
    - "reviewer-a"
    - "reviewer-b"
  adjudication: "accepted"
~~~

Đây là **schema minh họa**, không phải định dạng chuẩn của một scanner. Khi triển khai cần version schema và quy định trường bắt buộc.

### 8.1. Trường quan trọng nên có

- `dataset_id`, `dataset_version`, `case_id`.
- `project/module/revision` hoặc provenance phù hợp.
- `language/source level`, JDK, build configuration.
- `category/rule_property`.
- `unit kind` và primary location/symbol.
- `label status` và confidence.
- `rationale/evidence`.
- `scope/capabilities required`.
- `expected diagnostic` hoặc negative assertion.
- `reviewers/adjudication`.
- `license/privacy constraints` nếu dữ liệu từ bên ngoài.

### 8.2. Tách ground truth khỏi expected output

Không lưu một field duy nhất kiểu `expected_warning=true` mà không giải thích. Nên tách:

~~~text
Ground truth:
  CONFIRMED_VIOLATION

Evidence:
  untrusted parameter reaches SQL concatenation sink

Tool-specific oracle:
  rule category = SQL injection
  expected sink = executeQuery argument
  expected path = requestName -> query string -> sink
~~~

Một tool có thể báo đúng vi phạm nhưng chọn primary location khác. Ground truth về **vấn đề thật** và oracle về **hành vi kỳ vọng của một tool/rule** liên quan nhau nhưng không đồng nhất.

## 9. Quy trình gán nhãn và phân xử bất đồng

Một quy trình có thể gồm:

1. **Chuẩn bị case:** cố định revision, build, dependency và phạm vi.
2. **Ẩn output scanner:** reviewer không nhìn kết quả tool đang được đánh giá trong lượt gán nhãn ban đầu.
3. **Reviewer A gán nhãn:** ghi status, rationale, evidence và confidence.
4. **Reviewer B độc lập:** không sao chép kết luận A.
5. **So sánh bất đồng:** khác positive/negative, vị trí, severity hoặc scope.
6. **Adjudication:** người có trách nhiệm xem bằng chứng và quyết định hoặc giữ unknown.
7. **Khóa version dataset:** lưu nhãn, người duyệt và thay đổi.

### 9.1. Vì sao reviewer cần độc lập?

Nếu reviewer thứ hai chỉ đọc nhãn A rồi đồng ý, quy trình không đo được mức nhất quán. Hai người cần đánh giá **cùng bằng chứng nhưng không bị dẫn dắt bởi kết luận trước**, ít nhất ở vòng đầu.

### 9.2. Bất đồng không phải lúc nào cũng có một đáp án ngay

Một case có thể phụ thuộc contract chưa rõ, cấu hình production khác test hoặc một callback do framework quản lý. Thay vì ép đồng thuận, ghi:

- Điều kiện chưa biết.
- Contract/model còn thiếu.
- Những nhãn có thể đúng theo từng giả định.
- Cần bằng chứng nào để phân xử.
- Tạm giữ `UNKNOWN` nếu chưa đủ cơ sở.

### 9.3. Đo độ đồng thuận

Có thể báo:

- **Raw agreement:** tỷ lệ case hai reviewer gán cùng nhãn.
- **Cohen's kappa:** hiệu chỉnh một phần đồng thuận ngẫu nhiên cho hai người với nhãn phân loại.
- **Confusion matrix giữa reviewer:** xem loại bất đồng nào phổ biến.

Các metric agreement cũng có hạn chế, đặc biệt khi nhãn rất mất cân bằng. Không dùng một con số kappa để thay thế review chất lượng evidence.

## 10. Lấy mẫu: bộ dữ liệu phải đại diện cho câu hỏi

Một bộ dữ liệu chỉ gồm 20 ví dụ SQL injection đơn giản có thể kiểm tra một rule cơ bản, nhưng không đủ đánh giá công cụ cho một Java monorepo có Spring, JDBC, JPA, message queues, reflection và generated clients.

### 10.1. Các chiều lấy mẫu

| Chiều | Ví dụ phân tầng |
| --- | --- |
| **Bug category** | Nullness, bounds, resource, injection, concurrency |
| **Flow complexity** | Local, intra-method branches, interprocedural |
| **Control flow** | Straight-line, branches, loops, exceptions, recursion |
| **Data flow** | Parameter, return, field, array, collection |
| **Dispatch** | Static, virtual, interface, reflection/proxy |
| **Dependency** | JDK, internal module, third-party JAR, opaque library |
| **Java version** | Các source/bytecode levels dự án thực sự dùng |
| **Build type** | Gradle, Maven, multi-module |
| **Code origin** | Handwritten, generated, legacy, test |
| **Issue status** | New, historical, fixed regression, accepted risk |
| **Complexity** | Minimal fixture, realistic module, full project |

Không phải mọi benchmark cần đủ tất cả chiều. Chọn theo **mục tiêu lựa chọn công cụ** và công bố những chiều còn thiếu.

### 10.2. Lấy mẫu phân tầng (stratified sampling)

Nếu repository có 70% code là business services, 20% adapters và 10% generated code, lấy mẫu theo tầng giúp không vô tình chỉ kiểm tra một nhóm.

Có thể chọn thêm **oversampling** cho lỗi hiếm như deserialization, reflection hoặc command injection. Khi đó, metric tổng phải công bố cách weighting; không lấy tỷ lệ trong mẫu oversampled làm tỷ lệ phổ biến ngoài production.

### 10.3. Positive/negative cần có cả mẫu dễ và khó

Ví dụ nhóm nullness:

- Positive direct assignment null.
- Positive qua method parameter.
- Positive qua nullable library return.
- Negative guard trước dereference.
- Negative guard qua short-circuit.
- Negative overwrite bằng nonnull.
- Boundary guard sau dereference.
- Boundary side effect/callback làm thay đổi field.
- Unknown khi thiếu contract thư viện.

Nếu chỉ có direct positive và direct negative, công cụ có thể pass benchmark nhưng thất bại ở các đường liên phương thức thực tế.

## 11. Negative sampling: đừng gắn nhãn “an toàn” quá dễ

Mẫu âm tính thường khó xây hơn mẫu dương. Để chứng minh một chương trình không vi phạm, cần giới hạn thuộc tính và phạm vi rõ.

### 11.1. Các nguồn negative có chất lượng

- Guard được chứng minh chi phối dereference/sink.
- Parameter binding đúng cho value trong SQL.
- Allowlist hữu hạn có kiểm tra trước sink.
- try-with-resources hoặc ownership transfer theo contract.
- Gán đè đã loại luồng taint trước sink.
- Hai object được chứng minh không alias.
- Một nhánh bị chứng minh UNSAT theo ngữ nghĩa được mô hình.

### 11.2. Những negative giả thường gặp

| Cách tạo nhãn sai | Vì sao không hợp lệ? |
| --- | --- |
| Scanner không báo nên gắn negative | Tự lấy output làm ground truth |
| Test chạy một input không lỗi | Chưa kiểm tra input/paths khác |
| Không có exploit demo | Có thể vẫn có đường lỗi chưa được khai thác |
| File không có finding | Có thể chưa được quét |
| Không có source library | Thiếu contract, thường là unknown |
| Có annotation nonnull | Annotation có thể sai hoặc không được enforce |
| Có method close ở cuối | Exception có thể bỏ qua close |
| Dùng trim/escape không rõ semantics | Chưa chứng minh sanitizer an toàn |

**Absence of evidence is not evidence of absence.** Negative phải có lý do, không chỉ là output rỗng.

## 12. Chống mất cân bằng lớp

Trong một codebase thật, số vị trí không lỗi có thể lớn hơn nhiều số bug thật. Một bộ dữ liệu có 99% negative có thể làm accuracy trông rất cao dù scanner không tìm được bug nào.

Ví dụ:

~~~text
1,000 evaluated sites
  990 negatives
   10 positives

Tool reports no findings:
  TN = 990
  FN = 10
  accuracy = 99%
  recall = 0%
~~~

Accuracy 99% **không có nghĩa công cụ tốt**.

### 12.1. Báo metric theo category và strata

Không chỉ đưa một precision/recall tổng. Hãy báo riêng:

- Nullness.
- SQL injection.
- Resource leak.
- Bounds/arithmetic.
- Local vs interprocedural.
- Main vs test.
- Handwritten vs generated.
- Framework/model available vs unavailable.

Một tool có thể mạnh ở local nullness nhưng yếu ở reflection-heavy taint. Điểm tổng làm mờ khác biệt.

### 12.2. Weighted sampling và deployment prevalence

Nếu dataset cố tình chọn nhiều positive để đo recall, nó không còn phản ánh prevalence thật của production. Khi ước lượng số FP hoặc workload triage ngoài đời, cần dùng tỷ lệ prevalence phù hợp hoặc trọng số lấy mẫu đã công bố.

Không suy “10% positive trong benchmark” có nghĩa “10% code production có lỗi”.

## 13. Chia tập dữ liệu: tránh leakage giữa train, dev và test

Nếu dùng benchmark để tinh chỉnh rule, không được để các mẫu gần như giống nhau xuất hiện cả trong tập điều chỉnh và tập đánh giá cuối.

### 13.1. Vì sao random split theo file có thể sai?

Giả sử cùng một helper SQL bị copy ở 30 module. Nếu 20 bản sao vào train và 10 bản sao vào test, tool/rule có thể học hoặc được điều chỉnh theo cùng pattern. Kết quả test không phản ánh khả năng tổng quát hóa.

### 13.2. Các cách chia tập

| Cách chia | Mục đích | Giới hạn |
| --- | --- | --- |
| **Project-level split** | Đo khả năng trên codebase chưa thấy | Cần đủ project tương tự |
| **Module-level split** | Đo khả năng qua module | Shared code/contracts có thể leakage |
| **Temporal split** | Train/dev trước, test trên revision tương lai | Tool/model cũng có thể đổi theo thời gian |
| **Pattern/family split** | Giữ biến thể cùng root cause trong một tập | Cần clustering tốt |
| **Random site split** | Tạo benchmark nhanh | Dễ leakage qua copy/paste |

### 13.3. Giữ holdout test cố định

- **Train/development:** dùng để phát triển rule, config và model.
- **Validation:** dùng để chọn threshold và cấu hình.
- **Test/holdout:** chỉ chạy để đánh giá cuối sau khi khóa quyết định.

Nếu xem output holdout liên tục rồi sửa rule theo từng lỗi, tập đó dần trở thành validation set. Cần tạo holdout mới hoặc ghi nhận rõ quá trình.

### 13.4. Temporal split cho static analysis

Có thể dùng revision cũ làm baseline/development và revision tương lai làm test, nhưng phải bảo đảm:

- Source/dependency thực sự tương ứng commit.
- Issue được phát hiện sau đó có liên kết tới code/version cụ thể.
- Không để bản sửa bug lọt vào train trong khi test dùng bản lỗi, hoặc ngược lại một cách vô ý.
- Nâng tool/rule version được ghi riêng khỏi thay đổi source.

## 14. Phát hiện duplicate và near-duplicate

Một bug có thể được copy giữa các module; nhiều issue có thể cùng một root cause. Nếu không deduplicate, một pattern đơn giản có thể chi phối toàn bộ metric.

### 14.1. Các cấp trùng lặp

- **Exact duplicate:** cùng nội dung/file hash.
- **Near duplicate:** khác tên biến, package hoặc format nhưng cùng cấu trúc.
- **Template duplicate:** cùng code generator/template.
- **Root-cause duplicate:** nhiều sites nhưng cùng một lỗi thiết kế.
- **Independent issue:** cùng rule/category nhưng nguyên nhân riêng.

### 14.2. Cách xử lý

1. Tạo fingerprint từ AST/normalized source hoặc finding identity.
2. Review cụm duplicate để xác định cùng root cause hay độc lập.
3. Giữ một nhóm trong cùng split nếu dùng để đánh giá generalization.
4. Báo cả finding-level và root-cause-level khi cần.
5. Không xóa bản sao chỉ vì tiện; chúng có thể đại diện cho độ lặp lại thực tế trong codebase.

## 15. Source và bytecode: cố định đúng đối tượng đánh giá

Một công cụ source-based và một công cụ bytecode-based có thể không phân tích cùng representation.

| Tầng | Đầu vào | Điều cần ghi |
| --- | --- | --- |
| **Source** | `.java` | Source level, encoding, parser version |
| **Bytecode** | `.class` | Compiler/JDK target, debug info, class version |
| **Dependency** | JAR/module path | Artifact version, classpath, summaries |
| **Generated source** | Source do processor sinh | Generator version và source roots |
| **Runtime/config** | Framework config, annotations | Entry points, injection, routes, sources/sinks |

### 15.1. Compile đúng revision

Nếu scanner đọc bytecode, phải chắc `.class` được build từ **đúng source commit** đang gắn nhãn. Dùng output cũ có thể khiến ground truth source và scanner input không còn tương ứng.

Ghi lại:

- Commit hash.
- JDK distribution/version.
- `--release` hoặc source/target compatibility.
- Compiler flags và annotation processors.
- Dependency lock/version.
- Generated source/class outputs.
- Classpath/module path được scanner dùng.

### 15.2. Debug metadata và source mapping

Một số bytecode diagnostics cần debug info để map về line/source. Thiếu metadata có thể làm vị trí kém chính xác mà không có nghĩa engine không phát hiện issue.

Benchmark nên tách **detection correctness** và **location quality** khi so các chế độ compile khác nhau.

## 16. Xây ví dụ có ground truth: nullness và data-flow

Một fixture dương:

~~~java
final class NullPositive {
    static int length() {
        String name = null;
        return name.length();
    }
}
~~~

Ground truth: dereference null trực tiếp tại `name.length()`.

Một fixture âm:

~~~java
final class NullNegative {
    static int length(String name) {
        if (name == null) {
            return 0;
        }
        return name.length();
    }
}
~~~

Ground truth: tại site dereference, nhánh null đã return, với giả định không có side effect thay đổi giá trị parameter.

Một boundary:

~~~java
final class NullBoundary {
    static int length(String name) {
        int result = name.length();
        if (name == null) {
            return 0;
        }
        return result;
    }
}
~~~

Ground truth: positive; guard đến sau dereference.

**Bộ mẫu tốt giữ ba trường hợp cùng category**, để đo cả khả năng phát hiện và khả năng hiểu guard.

## 17. Xây ví dụ có ground truth: SQL injection

Positive, với giả định `requestName` là input không tin cậy đã được model:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class SqlPositive {
    static void find(Statement statement, String requestName)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + requestName + "'";
        statement.executeQuery(sql);
    }
}
~~~

Negative cho SQL injection qua giá trị được bind:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SqlNegative {
    static void find(Connection connection, String requestName)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, requestName);
            statement.executeQuery();
        }
    }
}
~~~

Boundary: `trim()` rồi nối chuỗi vẫn là positive; dynamic identifier chỉ an toàn khi được chọn từ allowlist hằng có kiểm tra.

### 17.1. Ground truth phụ thuộc source/sink model

Nếu scanner không biết method nào là HTTP source hoặc JDBC sink, việc không báo không đủ kết luận rule engine yếu. Benchmark phải cung cấp **model/config chung hoặc đánh giá khả năng tích hợp model riêng** như một tiêu chí khác.

## 18. Xây ví dụ có ground truth: resource lifecycle

Positive:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourcePositive {
    static int read(Path path) throws IOException {
        InputStream input = Files.newInputStream(path);
        return input.read();
    }
}
~~~

Negative:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceNegative {
    static int read(Path path) throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            return input.read();
        }
    }
}
~~~

Boundary: có `input.close()` sau `input.read()` vẫn có thể leak nếu read ném exception trước close.

Khi gán nhãn cần xác định **ownership** và contract của API mở tài nguyên. Một method trả stream cho caller có thể là ownership transfer hợp lệ; không nên tự gắn positive chỉ vì method không gọi close.

## 19. Xây ví dụ kiến trúc và style

Không phải mọi benchmark đều là security. Nếu dự án cần Checkstyle hoặc kiến trúc module, ground truth thường đến từ **policy được phê duyệt**.

Ví dụ naming:

~~~java
final class customer_service {
    void CalculateTotal() {
        // ...
    }
}
~~~

Nếu policy quy định class PascalCase và method lowerCamelCase, đây là positive cho naming violations.

Negative:

~~~java
final class CustomerService {
    void calculateTotal() {
        // ...
    }
}
~~~

Boundary có thể là generated source hoặc override method có convention khác. Policy cần nêu generated code có nằm trong scope không và có ngoại lệ hợp lệ nào.

### 19.1. Policy violation khác runtime bug

Một method dài vượt ngưỡng `MethodLength` có thể là true positive **theo style policy**, nhưng không tự động là lỗi runtime. Đừng gộp tất cả findings thành một loại “bug” khi tính số liệu tool.

## 20. Định nghĩa oracle cho output scanner

Sau khi dataset và nhãn đã khóa, cần chuẩn hóa output của từng tool để so sánh.

Một oracle khái niệm:

~~~text
Case ID:
  NULL-GUARD-001

Ground truth:
  CONFIRMED_NO_VIOLATION

Expected diagnostic for rule:
  none at NullNegative.length(String).value.length()

Allowed:
  unrelated diagnostics from other rule categories

Required scanner state:
  completed
  target included
  nullness rule enabled
~~~

Với positive:

~~~text
Case ID:
  SQL-CONCAT-001

Ground truth:
  CONFIRMED_VIOLATION

Expected:
  category = SQL injection
  source = requestName
  sink = Statement.executeQuery argument
  path reaches sink without approved parameter binding
~~~

### 20.1. Không khóa quá chặt message

Message text có thể đổi theo phiên bản hoặc locale. Tùy mục tiêu, ưu tiên match:

- Rule/category identity.
- Primary site hoặc symbol.
- Source/sink endpoints.
- Root-cause/fingerprint.
- Finding count theo đơn vị đã định.

Chỉ assert nguyên văn message khi đang kiểm thử **reporting contract**.

### 20.2. Một finding sai vị trí có thể vẫn là detection đúng nhưng localization sai

Nếu tool báo SQL injection ở method gọi thay vì sink, có thể:

- Detection đúng, localization chưa chính xác.
- Finding gộp nhiều sink.
- Output adapter map line khác.
- Tool không có primary location như oracle yêu cầu.

Báo riêng **detection** và **location accuracy** để không che khác biệt.

## 21. Confusion matrix: nền tảng cho tiêu chí đúng sai

Với một đơn vị đánh giá đã xác định, so dự đoán scanner với ground truth:

| Ground truth | Scanner báo vi phạm | Scanner không báo |
| --- | --- | --- |
| **Có vi phạm** | True Positive (TP) | False Negative (FN) |
| **Không vi phạm** | False Positive (FP) | True Negative (TN) |

Ví dụ:

~~~text
TP = 72
FP = 18
FN = 8
TN = 902
~~~

Từ đây có thể tính các metric cơ bản. Nhưng trước khi tính phải xác nhận:

- Mỗi unit có nhãn hợp lệ.
- Unknown/out-of-scope không bị tính vào negative.
- Scanner đã quét đủ target.
- Findings được matching theo cùng unit.
- Duplicate được xử lý nhất quán.

### 21.1. Precision

~~~text
Precision = TP / (TP + FP)
~~~

Precision trả lời: **trong các kết quả scanner báo, tỷ lệ nào là đúng theo ground truth?**

Với số trên:

~~~text
72 / (72 + 18) = 80%
~~~

Precision thấp làm tăng chi phí review/triage và có thể khiến developer mất niềm tin.

### 21.2. Recall

~~~text
Recall = TP / (TP + FN)
~~~

Recall trả lời: **trong các vấn đề thật đã gắn nhãn, scanner phát hiện được bao nhiêu?**

Với số trên:

~~~text
72 / (72 + 8) = 90%
~~~

Recall thấp nghĩa là nhiều vấn đề trong benchmark bị bỏ sót. Nhưng recall chỉ có ý nghĩa khi positive set đại diện cho loại lỗi và scope đang quan tâm.

### 21.3. Specificity và false positive rate

~~~text
Specificity = TN / (TN + FP)
FPR         = FP / (FP + TN)
~~~

Với số trên:

~~~text
Specificity = 902 / 920 ≈ 98.04%
FPR         = 18 / 920 ≈ 1.96%
~~~

Specificity cao có thể bị đánh lừa bởi rất nhiều negative. Luôn xem cùng precision, recall và class distribution.

### 21.4. F1

~~~text
F1 = 2 × Precision × Recall / (Precision + Recall)
~~~

F1 là trung bình điều hòa của precision và recall. Nó hữu ích khi cần một chỉ số cân bằng, nhưng **không phản ánh severity, chi phí triage hoặc mức độ quan trọng của từng loại lỗi**.

## 22. Vì sao accuracy có thể gây hiểu nhầm?

Giả sử dataset có 1.000 sites, gồm 990 negative và 10 positive. Một tool không bao giờ báo finding:

~~~text
TN = 990
FN = 10
TP = 0
FP = 0

Accuracy = (TP + TN) / total = 99%
Recall = 0%
~~~

Accuracy 99% trong trường hợp này không chứng minh tool có năng lực phát hiện.

Với static analysis, positive thường hiếm hơn nhiều vị trí không lỗi. Do đó:

- Không chỉ báo accuracy.
- Báo confusion matrix và class distribution.
- Báo precision/recall theo category.
- Dùng sampling/weighting phù hợp câu hỏi.
- Ghi số unknown và excluded.
- Đánh giá cost của false positives và false negatives.

## 23. Mất cân bằng lớp và prevalence

Một benchmark có thể cố ý **oversample positives** để đo recall và có đủ ví dụ lỗi hiếm. Nhưng tỷ lệ positive trong benchmark khi đó không phản ánh tỷ lệ lỗi trong production.

Ví dụ:

~~~text
Benchmark:
  200 positives
  200 negatives
  positive prevalence = 50%

Production estimate:
  200 positives
  19,800 negatives
  positive prevalence = 1%
~~~

Nếu precision benchmark là 90%, không thể dùng ngay con số đó để dự đoán triage load trong production mà không xét prevalence và cách lấy mẫu.

### 23.1. Trọng số khi lấy mẫu

Nếu mỗi tầng được lấy với tỷ lệ khác nhau, cần lưu sampling probability/weight. Khi ước lượng metric cho population, dùng phương pháp weighting phù hợp và công bố giả định.

Không tự nhân/chia số liệu đơn giản nếu cách lấy mẫu, clustering và unit không phù hợp.

### 23.2. Đo theo tầng có ý nghĩa hơn một điểm tổng

Ví dụ:

| Tầng | Precision | Recall | Diễn giải |
| --- | ---: | ---: | --- |
| Local nullness | 95% | 92% | Rule hoạt động tốt trên method đơn |
| Interprocedural nullness | 78% | 70% | Context/model còn hạn chế |
| SQL/JDBC | 88% | 90% | Tương đối phù hợp stack |
| Reflection-heavy | 55% | 40% | Có thể thiếu call targets/models |

Số trong bảng chỉ minh họa. Mục tiêu là nhận ra công cụ có **điểm mạnh/yếu theo bối cảnh**, không chỉ chọn theo trung bình.

## 24. Khoảng tin cậy và độ bất định

Metric trên một mẫu nhỏ có thể dao động lớn. Nếu một tool phát hiện 9/10 positives, recall mẫu là 90%, nhưng chưa đủ để khẳng định recall trên population là 90%.

Có thể báo **confidence interval** cho precision/recall theo phương pháp phù hợp, ví dụ Wilson interval cho tỷ lệ nhị thức hoặc bootstrap theo project/cluster khi observations phụ thuộc nhau.

### 24.1. Không coi mọi finding là quan sát độc lập

Một project có hàng trăm bản sao của cùng một lỗi; xem chúng là hàng trăm quan sát độc lập có thể làm khoảng tin cậy quá hẹp.

Nếu unit nằm trong project/module, cân nhắc:

- Bootstrap theo project hoặc module.
- Cluster-robust estimation.
- Báo số project và số root causes riêng.
- So kết quả trong từng project thay vì chỉ gộp tất cả sites.

### 24.2. Báo unknown và adjudication uncertainty

Nếu 20% cases còn unknown, hãy báo tỷ lệ đó và phân tích riêng. Không loại chúng mà không giải thích, cũng không ép tất cả thành negative để metric đủ mẫu.

Có thể đưa ra bounds/sensitivity analysis trong những tình huống phù hợp, nhưng phải nêu rõ giả định về unknown.

## 25. Chi phí false positive và false negative khác nhau

Không phải mọi sai lầm đều có chi phí ngang nhau.

| Loại sai | Hậu quả có thể xảy ra |
| --- | --- |
| **False positive** | Developer mất thời gian review, cảnh báo fatigue, chậm PR |
| **False negative** | Bug/lỗ hổng đi vào production, sự cố và tổn thất |
| **Localization error** | Tốn thời gian tìm vị trí thật |
| **Severity error** | Ưu tiên xử lý sai |
| **Coverage failure** | Vùng code không được đánh giá |
| **Incomplete scan** | Không thể đưa ra kết luận như scan đầy đủ |

Một công cụ cho nhiều FP có thể vẫn hữu ích trong nightly research, nhưng không phù hợp làm gate blocking nếu triage cost vượt khả năng đội.

Ngược lại, tool có recall cao cho critical injection nhưng precision vừa phải có thể phù hợp ở release review nếu tổ chức có quy trình phân xử.

### 25.1. Cost-weighted evaluation

Một mô hình quyết định khái niệm:

~~~text
Expected evaluation cost =
    C_FP × FP
  + C_FN × FN
  + C_review × manual_reviews
  + C_runtime × analysis_time
  + C_incomplete × incomplete_runs
~~~

Các hệ số `C` phụ thuộc bối cảnh tổ chức; không có bộ trọng số chung cho mọi dự án.

**Không dùng cost score để che một yêu cầu bắt buộc.** Nếu chính sách yêu cầu recall tối thiểu cho một critical category, một điểm tổng thấp không được bù bằng tốc độ cao.

### 25.2. Đặt ngưỡng theo rủi ro

Có thể đặt điều kiện lựa chọn:

- Recall tối thiểu cho nhóm critical đã định.
- Precision tối thiểu cho blocking gate.
- Coverage đủ cho module production.
- Timeout/incomplete rate dưới ngưỡng.
- Triage time trong ngân sách.
- Hỗ trợ Java/JDK/build tool của dự án.

Ngưỡng phải được thống nhất **trước khi xem kết quả cuối**, tránh thay tiêu chí để hợp thức hóa tool yêu thích.

## 26. Đánh giá độ bao phủ và khả năng hoàn tất

Một scanner không báo finding có thể vì code an toàn hoặc vì không phân tích được.

Nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| Expected modules vs analyzed modules | Đủ module không |
| Expected files/classes vs analyzed | Đủ target không |
| Enabled rules vs executed rules | Rule có chạy không |
| Resolved call targets | Có mất callees không |
| Missing library models | Có dependency opaque không |
| Timeout/UNKNOWN/truncated paths | Có phần chưa quyết định không |
| Build/parse failures | Input có hợp lệ với engine không |
| Suppressed/excluded count | Kết quả bị loại ở đâu |

### 26.1. Tách ba trạng thái đánh giá

- **PASS:** scanner hoàn tất trong scope và output phù hợp oracle/policy.
- **FAIL:** scanner chạy đủ nhưng có detection sai, thiếu finding hoặc output không khớp oracle.
- **INCOMPLETE:** scan không chạy đủ, fixture invalid, target missing hoặc không thể so sánh.

Một negative fixture mà scanner bị skip là **INCOMPLETE**, không phải TN. Một positive fixture không compile do lỗi test setup cũng không tự động là FN của rule.

### 26.2. Báo rõ mức bao phủ của kết luận

Nên viết:

> Công cụ phát hiện 18/20 positive cases thuộc nhóm JDBC taint trên 4 module đã phân tích; 2 cases còn lại cần review do model reflection chưa đầy đủ.

Không nên viết:

> Công cụ phát hiện 90% mọi lỗ hổng Java.

Câu thứ hai vượt quá population, category và scope được đánh giá.

## 27. So sánh hai công cụ công bằng

Khi lựa chọn công cụ, hãy tạo **ma trận benchmark chung**:

| Thành phần | Điều kiện so sánh |
| --- | --- |
| Source/bytecode | Cùng commit và artifacts tương ứng |
| Java toolchain | Cùng JDK/source level hoặc ghi khác biệt |
| Dependencies | Cùng version/classpath |
| Scope | Cùng modules, source sets, generated-code policy |
| Rule coverage | Map rule theo thuộc tính, không chỉ tên gần giống |
| Models | Source/sink/contract models tương đương hoặc báo riêng |
| Timeout/budget | Ghi và so cùng giới hạn có ý nghĩa |
| Suppression | Cùng chính sách hoặc đo riêng |
| Output matching | Cùng unit và ground truth |
| Resources | Cùng hardware/runner hoặc benchmark normalized |
| Version | Ghi scanner/plugin/config version |
| Completeness | Ghi skipped, unresolved, truncated và timeout |

### 27.1. Rule names không nhất thiết tương đương

Tool A có rule `SQL_INJECTION`, Tool B có `JDBC_UNTRUSTED_QUERY`. Không thể mặc định hai rule có cùng:

- Source model.
- Sink coverage.
- Sanitizer recognition.
- Interprocedural depth.
- Heap sensitivity.
- SQL dialect handling.

Hãy so **thuộc tính được kiểm tra và phạm vi thực tế**, không chỉ tên rule.

### 27.2. Không ép mọi tool vào cùng một configuration giả tạo

Có công cụ dùng taint model, công cụ khác dùng annotations hoặc query language. Công bằng nghĩa là cùng **mục tiêu, code, môi trường và ngân sách phù hợp**, chứ không bắt mọi tool dùng cùng một cú pháp cấu hình.

Nếu một công cụ cần custom model để hỗ trợ framework hiện tại, hãy ghi công sức viết model và hiệu quả sau cấu hình. Khả năng mở rộng model cũng là một tiêu chí lựa chọn.

### 27.3. Chạy lặp và đo ổn định

Một lần chạy có thể bị ảnh hưởng bởi JIT, warm cache, filesystem, tải CI hoặc network dependency. Khi benchmark performance:

- Ghi cold/warm runs.
- Chạy nhiều lần phù hợp ngân sách.
- Báo median và percentile thay vì chỉ lần nhanh nhất.
- Ghi failures/timeouts, không xóa lần chạy xấu.
- Không thay scope giữa các lần để tạo thời gian thấp.

## 28. Chọn công cụ theo nhu cầu thực tế của đội Java

Ngoài metric detection, cần đánh giá các tiêu chí triển khai:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| **Java compatibility** | Hỗ trợ source/bytecode level nào? |
| **Framework models** | Có hiểu Spring/Jakarta/JDBC/message queues cần dùng không? |
| **Rule extensibility** | Có custom rule/model và test harness không? |
| **IDE integration** | Developer nhận feedback tại chỗ được không? |
| **Gradle/Maven** | Task/goal có ổn định, hỗ trợ multi-module không? |
| **CI integration** | Exit status, SARIF/report, baseline, quality gate ra sao? |
| **Precision/recall** | Kết quả trên labeled dataset theo category? |
| **Completeness** | Timeout, unresolved symbols, partial analysis được báo thế nào? |
| **Performance** | Thời gian, memory, cache và khả năng incremental? |
| **Governance** | Suppression, waiver, audit, policy version? |
| **Maintainability** | Nâng version và cập nhật model có tốn công? |
| **License/support** | Phù hợp quy định tổ chức và khả năng hỗ trợ? |

### 28.1. Một điểm tổng không được bù cho yêu cầu bắt buộc

Ví dụ công cụ A có giao diện đẹp, thời gian nhanh và precision cao, nhưng không hỗ trợ bytecode/source level cần thiết. Nếu bytecode analysis là yêu cầu bắt buộc, A có thể bị loại dù điểm tổng hấp dẫn.

Có thể dùng **hard constraints** trước, sau đó mới so các lựa chọn còn lại bằng metric và trọng số.

### 28.2. Đánh giá công sức vận hành

Ghi cả:

- Thời gian cài đặt và cấu hình.
- Thời gian viết custom models.
- Số findings phải triage.
- Chi phí xử lý false positives.
- Công sức nâng version.
- Mức độ phụ thuộc vào chuyên gia tool.
- Tác động đến developer workflow và CI.

Công cụ có recall cao nhưng đòi một chuyên gia dành toàn thời gian để duy trì có thể không phù hợp với mọi đội.

## 29. Dataset manifest: mô tả một bộ đánh giá có thể tái hiện

Một manifest **khái niệm** có thể ghi:

~~~yaml
dataset:
  id: java-static-analysis-evaluation
  version: "1.0"
  language: Java
  purpose:
    - nullness
    - sql-injection
    - resource-lifecycle

population:
  projects: 4
  modules: 18
  revisions: pinned
  source_sets:
    - main
    - test

environment:
  jdk: "17"
  build_tools:
    - Gradle
    - Maven

labeling:
  protocol_version: "2"
  independent_reviewers: 2
  unknown_allowed: true
  adjudication_required_for_disagreement: true

splits:
  strategy: project-level
  train: project-a
  validation: project-b
  test: project-c
  holdout: project-d

evaluation:
  unit: finding-site
  match_fields:
    - rule_category
    - primary_symbol
    - source_sink_when_applicable

provenance:
  dataset_revision: "pinned-commit-or-tag"
  license_review: complete
~~~

Đây không phải config của một scanner cụ thể. Manifest giúp mọi lần chạy biết **dataset nào, version nào, split nào và nhãn được quản trị ra sao**.

### 29.1. Lưu từng case cùng hash

Với mỗi fixture/project:

- Revision/hash của source.
- Hash dependency lockfile hoặc artifact manifest.
- Build configuration.
- Dataset case ID.
- Label version.
- Evidence reference.
- Người review và ngày review.
- Trạng thái có được phép phân phối hay không.

Khi nội dung source đổi, hash giúp phát hiện dataset không còn khớp nhãn cũ.

## 30. Reproducibility và provenance

Một kết quả benchmark có thể tái hiện cần lưu:

~~~text
Dataset ID/version
Case IDs and split
Source revision and artifact hashes
JDK/compiler/build tool
Scanner/plugin/rule profile versions
Custom models and suppression files
Environment and resource budget
Start/end status and logs
Normalized findings
Ground-truth and oracle version
Metric implementation/version
~~~

Không chỉ lưu PDF/HTML report; nên giữ dữ liệu có cấu trúc để có thể tính lại metric.

### 30.1. Reproducible không đồng nghĩa identical output mọi môi trường

Nhiều scanner có thể có thứ tự finding khác nhau do parallel execution hoặc report sorting. Nếu tập finding và semantics không đổi, test nên normalize theo unit/rule thay vì phụ thuộc thứ tự dòng output.

Nếu output thay đổi theo môi trường, ghi tool/JDK/config để xác định nguyên nhân.

## 31. Quản trị dữ liệu, quyền riêng tư và giấy phép

Một dataset Java có thể chứa source nội bộ, bí mật trong fixture, dữ liệu khách hàng hoặc mã nguồn bên thứ ba. Trước khi chia sẻ:

- Kiểm tra license và quyền sử dụng source.
- Loại secrets, tokens, private keys và thông tin cá nhân.
- Dùng dữ liệu giả lập trong positive/negative fixtures.
- Hạn chế truy cập tới repository nội bộ.
- Ghi provenance và điều kiện tái phân phối.
- Có quy trình yêu cầu xóa/cập nhật khi nhãn hoặc quyền sử dụng thay đổi.
- Không đưa code proprietary vào benchmark công khai nếu chưa có quyền.

**Ground truth có giá trị không đồng nghĩa dataset được tự do công bố.**

## 32. Lỗi thường gặp khi lập bộ mẫu có nhãn

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Dùng scanner output làm nhãn | Label leakage | Ground truth độc lập |
| Không có negative được xác minh | Không đo FP/precision đúng | Tạo negative với bằng chứng |
| Mọi file không warning đều negative | FN và scan gaps bị che | Unknown/out-of-scope riêng |
| Chỉ có synthetic micro-fixtures | Thiếu tính đại diện | Bổ sung project/module thật |
| Random split theo file copy | Leakage giữa tập | Project/family/time split |
| Không ghi Java/JDK/dependencies | Không tái hiện | Pin toolchain/artifact |
| Gộp finding với root cause | Metric sai đơn vị | Định nghĩa unit và dedup |
| Không xử lý duplicate | Một pattern chi phối kết quả | Fingerprint và cluster |
| Không ghi source/sink model | So tool không công bằng | Cung cấp hoặc báo thiếu |
| Ép unknown thành negative | Precision/recall giả | Giữ unknown |
| Chỉ báo accuracy | Che recall thấp trên lớp hiếm | Confusion matrix và per-category |
| Chỉ dùng một lần chạy | Kết quả thiếu ổn định | Repeated runs và resource metrics |
| Xem warning count là quality | Tool báo nhiều có vẻ tốt | Đối chiếu ground truth |
| Sửa holdout theo từng kết quả | Holdout thành validation | Khóa test hoặc tạo holdout mới |
| Không review nhãn khi source đổi | Ground truth stale | Hash, revision và relabeling |

## 33. Bài tập thực hành có đáp án

### Bài A — Không có finding có phải negative?

Một file Java không có cảnh báo, nhưng log cho thấy module không nằm trong target scan.

**Đáp án:** Không thể gắn negative. Trạng thái phù hợp là **INCOMPLETE/OUT_OF_SCOPE** theo mục tiêu dataset; scanner chưa cung cấp bằng chứng về thuộc tính.

### Bài B — Scanner tự xác nhận nhãn

Đội lấy 500 findings của Tool A, rồi gắn nhãn tất cả findings đó là true positives để so Tool B.

**Đáp án:** Sai vì ground truth phụ thuộc Tool A. Cần xác minh độc lập từng issue; Tool A có thể có false positives và bỏ sót vấn đề.

### Bài C — Unit nào phù hợp?

Một SQL injection root cause tạo ra ba sinks trong ba method. Tool A báo ba diagnostics; Tool B gộp một issue.

**Đáp án:** Nếu đánh giá root cause, hai tool có thể cùng phát hiện một issue sau dedup. Nếu đánh giá sink-site, cần ba units và đo location/path riêng. Không so raw finding counts mà không định nghĩa unit.

### Bài D — Accuracy trong dataset mất cân bằng

Có 990 negatives, 10 positives. Tool không báo gì.

**Đáp án:** Accuracy 99%, nhưng recall 0%. Cần confusion matrix và metrics theo category, không dùng accuracy làm tiêu chí duy nhất.

### Bài E — Unknown từ thư viện opaque

Method gọi SDK không có source/bytecode/model; return được dereference.

**Đáp án:** Ground truth có thể **UNKNOWN** nếu chưa xác minh nullability. Không ép positive chỉ vì nullable có thể xảy ra, cũng không ép negative vì scanner im lặng.

### Bài F — Chia train/test

Một helper nguy hiểm được copy 20 lần trong 10 module. Random split theo file đưa bản sao vào cả train và test.

**Đáp án:** Có leakage theo pattern/root cause. Cluster duplicate hoặc chia theo project/family để giữ các bản sao cùng một split.

### Bài G — Negative SQL đúng phạm vi

Một query dùng `PreparedStatement` với `setString` cho giá trị đầu vào.

**Đáp án:** Negative cho **SQL injection qua value binding** trong fixture, nếu JDBC contract và sink được xác minh. Không khẳng định toàn bộ query/authorization an toàn.

### Bài H — Resource close ở cuối method

Có `input.close()` sau `input.read()`.

**Đáp án:** Chưa đủ để gắn negative. Nếu read ném exception, close có thể không chạy. Đây là boundary-positive cho exceptional path.

### Bài I — Hai reviewer bất đồng

Reviewer A đánh dấu positive; reviewer B cho rằng guard loại đường lỗi.

**Đáp án:** Chưa khóa nhãn. Hai reviewer ghi evidence độc lập, kiểm tra CFG/side effects và dùng adjudication; nếu vẫn thiếu contract thì giữ unknown.

### Bài J — Tool A recall cao, precision thấp

Tool A recall 95%, precision 40%; Tool B recall 85%, precision 90%.

**Đáp án:** Không có lựa chọn chung nếu chưa biết chi phí FP/FN. A có thể hữu ích ở audit sâu với đội triage mạnh; B có thể phù hợp blocking gate. Cần áp hard constraints theo risk category và đánh giá effort.

### Bài K — Thời gian nhanh nhưng thiếu coverage

Tool B chạy nhanh hơn 50% nhưng bỏ 3 module do missing classpath.

**Đáp án:** Không được tuyên bố hiệu năng tương đương. Ghi **INCOMPLETE** hoặc coverage thiếu; giải quyết classpath rồi mới benchmark cùng scope.

### Bài L — Tính precision/recall

Một bộ đánh giá có `TP=72`, `FP=18`, `FN=8`, `TN=902`.

**Đáp án:**

~~~text
Precision = 72 / (72 + 18) = 80%
Recall    = 72 / (72 + 8)  = 90%
Specificity = 902 / (902 + 18) ≈ 98.04%
F1 = 2 × 0.80 × 0.90 / (0.80 + 0.90) ≈ 84.71%
~~~

Cần báo thêm số positive/negative, unknown, scope và cách matching.

### Bài M — Thiết kế nhãn cho NPE

Một method nhận parameter `name`, guard null trước dereference; nhưng method gọi callback có thể thay đổi field chứa giá trị tương tự.

**Đáp án:** Nếu parameter local không bị callback thay đổi, negative có thể hợp lệ. Nếu thực tế dereference field mutable bị callback cập nhật, phải lập model side effect và có thể là boundary/unknown. Không suy từ guard trên một biến sang một biến khác.

### Bài N — Chọn tiêu chí trước khi chạy

Đội muốn chọn scanner cho Spring/JDBC service. Hãy nêu ít nhất sáu điều kiện benchmark.

**Gợi ý đáp án:**

~~~text
1. Same commit, JDK, build and dependency versions.
2. Same production modules and source sets.
3. JDBC/web source and sink models documented.
4. Labeled positive, negative and boundary cases.
5. Independent review and unknown label allowed.
6. Per-category precision/recall and completeness.
7. Runtime, peak memory and triage effort.
8. Reproducible scanner/config/model versions.
~~~

## 34. Checklist trước khi công bố kết quả benchmark

1. **Câu hỏi đánh giá và population** có được viết rõ không?
2. **Đơn vị đánh giá** (site, finding, root cause, project) có nhất quán không?
3. **Taxonomy và label schema** có version không?
4. Positive có evidence độc lập và negative có chứng minh theo scope không?
5. Unknown, not applicable, out-of-scope và invalid có được giữ riêng không?
6. Reviewer có gán nhãn độc lập và có quy trình adjudication không?
7. Dataset có synthetic lẫn realistic cases theo mục tiêu không?
8. Sampling, duplicate và class imbalance có được báo cáo không?
9. Train/dev/test split có tránh project/family/time leakage không?
10. Source, bytecode, JDK, classpath và generated code có được cố định không?
11. Scanner rule/model versions có được ghi không?
12. Oracle có match đúng rule, location, source/sink và unit không?
13. Precision/recall/specificity/F1 có được báo theo category không?
14. Có số liệu coverage, unknown, timeout, unresolved và incomplete không?
15. Có tính chi phí triage, runtime, memory và integration không?
16. Kết quả có thể tái hiện từ manifest, source revision và normalized reports không?
17. Có xem xét license, privacy và quyền phân phối dataset không?
18. Kết luận có giới hạn đúng theo population và thuộc tính đã đánh giá không?

## 35. Ghi nhớ

- **Bộ mẫu có nhãn là nguồn ground truth độc lập**, không phải bản sao output của scanner đang được đánh giá.
- **Định nghĩa unit trước khi tính metric:** finding, sink-site, root cause, method và project có thể cho số đếm khác nhau.
- **Positive, negative, unknown, not applicable và out-of-scope là những trạng thái khác nhau.** Không có finding không tự động là negative.
- **Ground truth cần bằng chứng và giả định:** đường CFG/data-flow, contract API, nhân chứng lỗi, test có assertion và review độc lập.
- **Lấy mẫu cần đại diện:** nhiều category, flow complexity, Java version, dependency, source/bytecode và framework; kiểm soát duplicate, class imbalance và leakage.
- **Chia tập theo project/family/time** giúp tránh những bản sao gần giống xuất hiện ở cả train và holdout.
- **Precision, recall, specificity và F1** cần đi cùng confusion matrix, class distribution, unknown rate và coverage; accuracy đơn lẻ có thể đánh lừa.
- **Tool comparison phải công bằng:** cùng code, toolchain, scope, rule property, model và ngân sách; khác biệt về capabilities phải được báo riêng.
- **Đánh giá công cụ còn gồm performance, triage, integration, maintainability và governance**, không chỉ số warning.
- Trong **IDE, build và CI**, kết luận chỉ có giá trị trong phạm vi dataset, nhãn, phiên bản và môi trường đã công bố; **không dùng một benchmark nhỏ để tuyên bố công cụ phát hiện mọi lỗi Java**.
