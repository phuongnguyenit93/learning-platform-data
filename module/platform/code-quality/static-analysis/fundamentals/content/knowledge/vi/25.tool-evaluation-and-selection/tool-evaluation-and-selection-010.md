# Thử nghiệm trên phạm vi nhỏ rồi đánh giá bằng dữ liệu có ngữ cảnh

> **Bối cảnh:** Bài thuộc chương **Đánh giá và chọn công cụ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào IDE, build, CI. Bài này trình bày cách tổ chức một **pilot có phạm vi nhỏ nhưng đủ đại diện**, thu thập bằng chứng có thể kiểm tra và đánh giá kết quả theo đúng ngữ cảnh trước khi quyết định áp dụng công cụ.

**Nguyên tắc cốt lõi:** Không chọn công cụ chỉ vì dashboard có nhiều finding, ít finding, chạy nhanh hoặc có nhiều rule. Hãy xác định câu hỏi cần trả lời, chọn mẫu mã nguồn đại diện, biết ground truth của các trường hợp thử, khóa phiên bản/cấu hình, đo cả khả năng phát hiện lẫn chi phí triage, và ghi rõ những gì pilot chưa chứng minh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển nhu cầu chung “chọn static analyzer cho Java” thành các câu hỏi và tiêu chí có thể kiểm chứng.
2. Thiết kế pilot nhỏ, có phạm vi và mục tiêu rõ ràng, tránh chọn mẫu chỉ gồm code dễ phân tích.
3. Lấy mẫu có đại diện cho kiến trúc, framework, dependency, kiểu dữ liệu và rủi ro của dự án.
4. Tạo bộ positive/negative cases với ground truth và bằng chứng đủ để xác minh.
5. Khóa phiên bản analyzer, rule pack, Java toolchain, dependency graph và cấu hình giữa các lần chạy.
6. Phân biệt finding count, precision, recall, false-positive rate, coverage, completeness và unknown.
7. Đánh giá findings theo source, sink, call path, path condition, API contract và bối cảnh nghiệp vụ.
8. Đo thời gian, tài nguyên, chất lượng trace, khả năng tích hợp IDE/build/CI và công sức bảo trì.
9. So sánh công cụ bằng tiêu chí bắt buộc, tiêu chí tối ưu và trọng số có giải thích.
10. Viết báo cáo pilot có thể tái hiện, nêu kết luận trong phạm vi bằng chứng và đề xuất bước tiếp theo.

## 2. Pilot trả lời câu hỏi nào?

Một pilot là thử nghiệm có mục tiêu, phạm vi, dữ liệu đầu vào, phương pháp và tiêu chí kết luận được xác định trước. Nó không phải một lần cài plugin rồi nhìn dashboard.

Trước khi chọn công cụ, hãy viết một câu hỏi quyết định. Ví dụ:

- Công cụ có phát hiện được null dereference qua các service/helper mà dự án thực sự sử dụng không?
- Taint analysis có theo được HTTP input qua controller, service, repository tới JDBC sink không?
- Rule resource có hiểu try-with-resources và ownership transfer của codebase không?
- Analyzer có đọc được bytecode target và generated classes của các module cần release không?
- Kết quả có đủ trace để reviewer xác minh trong thời gian chấp nhận được không?
- Scan có thể chạy trong PR budget và full scan trước release không?

Một câu hỏi tốt có thể kiểm chứng bằng dữ liệu. “Tool nào tốt nhất?” quá rộng nếu chưa nói tốt cho property nào, loại đầu vào nào và chi phí nào.

### 2.1. Bốn phần của câu hỏi pilot

| Thành phần | Câu hỏi cần chốt | Ví dụ |
| --- | --- | --- |
| **Property** | Muốn phát hiện điều gì? | SQL injection, NPE, resource leak |
| **Context** | Trong codebase nào và điều kiện nào? | Java 17, Spring MVC, JDBC, Maven multi-module |
| **Evidence** | Thế nào là một phát hiện đúng/sai? | Positive/negative fixture đã review |
| **Decision** | Kết quả nào đủ để tiếp tục? | Bắt buộc có trace source-to-sink qua wrapper |

### 2.2. Phân biệt pilot kỹ thuật và lựa chọn sản phẩm

Pilot kỹ thuật kiểm tra một giả thuyết cụ thể. Quyết định lựa chọn còn phải tính:
- Phiên bản và khả năng tương thích;
- License/edition và chi phí;
- Bảo mật dữ liệu source/report;
- Quy trình hỗ trợ và nâng cấp;
- Khả năng tích hợp với build/IDE/CI;
- Mức độ chấp nhận của developer/reviewer;
- Chi phí vận hành lâu dài.

Một công cụ có kết quả tốt trên một rule chưa chắc là lựa chọn tốt cho toàn bộ quy trình. Ngược lại, một pilot nhỏ thành công không phải bằng chứng rằng mọi rule của sản phẩm đều phù hợp.

## 3. Bắt đầu bằng inventory của dự án Java

Trước khi chạy analyzer, hãy mô tả những gì công cụ cần phân tích. Inventory này giúp chọn mẫu đúng và giải thích giới hạn của kết quả.

### 3.1. Inventory tối thiểu

| Nhóm | Thông tin cần ghi | Vì sao có ý nghĩa |
| --- | --- | --- |
| Ngôn ngữ | Java source level, classfile target | Parser/compiler semantics |
| Toolchain | JDK chạy build, compiler toolchain, JDK production | Có thể khác nhau |
| Build | Maven/Gradle, profiles, multi-module | Xác định task và dependency graph |
| Framework | Spring, Jakarta Servlet, ORM, messaging | Source/sink và API models |
| Data access | JDBC, JPA, query builders | SQL sinks, parameter binding |
| Generated code | Annotation processors, mapper generators | Source/class có thể bị bỏ sót |
| Dependencies | Direct/transitive, internal JARs | Classpath và method summaries |
| Bytecode transforms | Instrumentation, weaving, enhancement | Artifact sau compile có thể khác |
| Runtime | Reflection, proxy, plugin loading, JNI | Call graph và unknown calls |
| Kiến trúc | Modules, layers, entry points | Chọn mẫu liên phương thức |
| Rủi ro | Auth, tenant isolation, secrets, input boundaries | Ưu tiên pilot theo tác động |
| CI | Runner, time budget, artifact/report storage | Đánh giá khả năng vận hành |

Không cần thu thập mọi thông tin có thể có. Hãy ghi những yếu tố ảnh hưởng tới property và khả năng analyzer. Nếu không biết, đánh dấu **unknown** thay vì tự đoán.

### 3.2. Ví dụ inventory rút gọn

```text
Application: customer-api
Language: Java 17
Build: Maven multi-module
Framework: Spring MVC
Input boundaries: HTTP query/body/header
Data sinks: JDBC, JPA native query
Internal modules: api, domain, service, repository
Generated code: MapStruct mappers
Dependencies: shared-auth, shared-data
Runtime patterns: dependency injection, interface dispatch, proxies
CI budget: 5 minutes for PR checks
Release check: full scan on packaged artifact
```

Đây là **mẫu giả định**. Mục đích là cho thấy một pilot SQL taint cần chọn đường đi qua framework và module thật, thay vì chỉ kiểm tra một method Java độc lập.

## 4. Chọn phạm vi nhỏ nhưng có tính đại diện

Một pilot tốt không cần quét toàn bộ repository. Nó cần đủ mẫu để kiểm tra các giả định quan trọng của công cụ.

### 4.1. Không chỉ chọn module nhỏ nhất

Module nhỏ nhất có thể không chứa framework boundary, dependency nội bộ, generated code, dynamic dispatch, data access, exception/resource lifecycle hoặc các đường dữ liệu nhạy cảm.

Nếu chỉ chọn module utility đơn giản, pilot có thể cho kết quả đẹp nhưng không đại diện cho rủi ro thực tế.

### 4.2. Lấy mẫu theo rủi ro và cấu trúc

Một mẫu pilot nên bao gồm:

1. **Một đường nghiệp vụ chính:** ví dụ controller → service → repository.
2. **Một module có API contract rõ:** nullness, validation, ownership.
3. **Một phần code có dependency nội bộ:** để kiểm tra interprocedural analysis.
4. **Một phần code có framework/generated code:** nếu dự án sử dụng.
5. **Một khu vực có rủi ro cao:** authentication, authorization, SQL, file path hoặc secrets.
6. **Một khu vực có lịch sử lỗi:** nếu có issue/incident đã được xác minh.
7. **Một số code hợp lệ gần giống lỗi:** để đo false positive.

Không nhất thiết phải có đủ mọi nhóm cho mọi property. Ví dụ pilot array-bounds có thể không cần HTTP source; pilot taint cần source, propagation và sink.

### 4.3. Ma trận mẫu đại diện

| Chiều | Mẫu nên có | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Kiến trúc | Một đường qua nhiều layer | Call graph/dataflow có xuyên module? |
| Framework | API thực tế đang dùng | Source/sink model có đúng? |
| Java semantics | Branch, exception, lambda | Có hiểu path và state không? |
| Dependency | Internal/external JAR | Missing summary có được báo? |
| Generated code | Mapper/processor output | Có scan đúng input cần thiết? |
| Runtime | Proxy/reflection nếu có | Phần nào unresolved/unknown? |
| Chất lượng | Positive và negative code | Rule phân biệt đúng ranh giới? |
| Vận hành | Build task/CI runner | Có hoàn tất và xuất report? |

### 4.4. Lấy mẫu có phân tầng

Nếu codebase có nhiều nhóm module, chia thành strata rồi chọn mẫu trong mỗi nhóm. Ví dụ:
- Web/API;
- Domain/business logic;
- Persistence/data access;
- Batch/import;
- Shared libraries;
- Generated/legacy code.

Một pilot chỉ chọn các file gần nhau có thể tạo **sampling bias**. Hãy ghi lý do chọn và những nhóm chưa được lấy mẫu.

## 5. Xác định đơn vị thử nghiệm và ground truth

Muốn đánh giá công cụ, cần biết một case thực sự là vi phạm hay hợp lệ. Nếu không có ground truth, chỉ có thể đếm cảnh báo chứ chưa đo được precision/recall.

### 5.1. Đơn vị đếm cần được định nghĩa

Có thể đếm theo:
- Test case;
- Finding;
- Vulnerability;
- Call path;
- Source-to-sink flow;
- Method;
- Module.

Không trộn các đơn vị. Một lỗi logic có thể tạo nhiều findings ở nhiều call sites. Nếu Tool A gộp theo vulnerability còn Tool B báo từng location, so sánh raw finding count sẽ thiếu công bằng.

### 5.2. Ground truth là gì?

Ground truth là nhãn của một case được xác minh độc lập bằng evidence phù hợp với property.

Ví dụ:
- NPE: input và path có thể khiến receiver null tại dereference;
- SQL injection: untrusted data có thể ảnh hưởng cú pháp query tại execution sink;
- Resource leak: resource thuộc ownership của method và không được đóng/chuyển giao trên một đường thoát;
- Array bounds: có giá trị đầu vào khả thi làm index ngoài khoảng hợp lệ.

Ground truth không nên chỉ dựa vào việc một analyzer khác cũng cảnh báo. Hai công cụ có thể chia sẻ cùng giả định sai.

### 5.3. Nguồn ground truth

Có thể dùng:
- Bug đã được tái hiện và sửa;
- Regression tests có witness;
- Security review có trace;
- Code review được hai reviewer xác nhận;
- Synthetic fixtures có semantics đơn giản;
- Incident/postmortem đã xác minh;
- API contracts và test chứng minh precondition/postcondition.

Mỗi case nên lưu **lý do gắn nhãn**, người review và mức độ chắc chắn.

### 5.4. Nhãn nên có nhiều hơn đúng/sai

| Nhãn | Ý nghĩa |
| --- | --- |
| **TP** | Finding tương ứng vi phạm thật |
| **FP** | Finding không vi phạm theo property/contract đã chốt |
| **FN** | Vi phạm đã biết nhưng tool không phát hiện |
| **TN** | Case hợp lệ và không có finding |
| **Unknown** | Chưa đủ evidence hoặc scan không bao phủ |
| **Out of scope** | Case không thuộc property/scope đã định |

Không ép Unknown thành TN. Không ép một case thiếu dependency thành FN nếu chưa biết có bug thật hay không.

## 6. Thiết kế bộ pilot positive/negative có ngữ cảnh

Một bộ pilot cân bằng cần cả ví dụ lỗi và ví dụ hợp lệ gần giống.

### 6.1. Positive cases

Với rule SQL injection, positive có thể gồm:
- HTTP parameter nối vào query;
- Input truyền qua service/helper;
- Input lưu trong object field rồi đọc ở repository;
- Dynamic SQL đi qua query builder;
- Source/sink nằm ở module khác nhau.

Với nullness:
- Dereference trực tiếp;
- Guard rồi reassignment null;
- Return từ nullable callee;
- Unboxing giá trị có thể null;
- Field có thể bị mutate qua alias.

### 6.2. Negative/near-miss cases

Với SQL:
- PreparedStatement bind value;
- Allowlist identifier được chứng minh;
- Input chỉ đi vào logger;
- Query dùng constant;
- Dataflow không thể tới sink theo path condition.

Với nullness:
- Dominating guard;
- Try/fallback xử lý null;
- Contract non-null được kiểm chứng;
- Nhánh tương quan loại trừ trạng thái null;
- Assignment non-null trên mọi đường tới dereference.

### 6.3. Boundary cases

| Property | Boundary cases |
| --- | --- |
| Nullness | null, non-null, empty, absent key, reassignment |
| SQL | empty input, quote, wildcard, dynamic identifier, placeholder |
| Array bounds | -1, 0, length-1, length |
| Resource | normal return, exception, early return, ownership transfer |
| Path traversal | relative, absolute, .., encoded separator |
| Authorization | owner, non-owner, missing principal, tenant mismatch |

Boundary cases giúp tìm lỗi ở điều kiện >=, >, ==, null handling và nhánh ngoại lệ.

### 6.4. Cặp test nên chỉ khác một yếu tố

Một cách thiết kế tốt là tạo pair:
- Safe: bind parameter;
- Unsafe: nối cùng input vào SQL text.

Giữ nguyên source, caller và sink nếu có thể. Khi chỉ thay một yếu tố, dễ biết rule đang phản ứng với semantics nào.

## 7. Ví dụ pilot: đánh giá SQL taint trên Java

Giả sử dự án có Spring MVC và JDBC.

### 7.1. Positive case: untrusted value ảnh hưởng SQL syntax

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import org.springframework.web.bind.annotation.RequestParam;

final class SearchController {
    static void search(
            Connection connection,
            @RequestParam("name") String name)
            throws SQLException {
        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
```

Đây là fixture minh họa. Trong pilot thực tế cần xác nhận:
- RequestParam hoặc API đọc request được model là source;
- Statement.executeQuery được model là sink;
- Build/classpath có đúng Spring/JDBC dependencies;
- Rule có được bật;
- Trace source → SQL expression → execution được xuất.

### 7.2. Negative case: parameter binding

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import org.springframework.web.bind.annotation.RequestParam;

final class SafeSearchController {
    static void search(
            Connection connection,
            @RequestParam("name") String name)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";
        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);
            statement.executeQuery();
        }
    }
}
```

Input vẫn untrusted. Nhưng nó được truyền như SQL value qua placeholder. Rule SQL injection theo cú pháp query không nên coi nó tương đương với nối chuỗi.

### 7.3. Near-miss: dữ liệu đi vào log

```java
static String preview(String name) {
    return "Searching for " + name;
}
```

Nếu kết quả chỉ được log hoặc hiển thị, không có SQL sink. Rule SQL injection không nên báo. Một rule khác có thể kiểm tra log injection hoặc sensitive-data exposure nếu property đó thuộc scope.

### 7.4. Positive qua nhiều module

```text
HTTP source
  -> SearchController
  -> SearchService.normalize
  -> QueryBuilder.build
  -> SearchRepository.execute
  -> JDBC Statement sink
```

Nếu pilot chỉ quét SearchController, có thể không thấy toàn bộ flow. Hãy chạy với đúng module dependencies và xem tool có:
- Theo được method summaries;
- Resolve interface/implementation;
- Giữ taint qua field/collection nếu cần;
- Đánh dấu unresolved calls;
- Báo trace có thể review.

### 7.5. Ghi rõ giới hạn

Nếu repository module bị loại vì classfile không hỗ trợ, kết quả phải là **incomplete/unknown cho flow đó**, không phải “SQL rule không tìm thấy lỗi”. Nếu scanner chỉ hỗ trợ source mode, hãy ghi rõ bytecode/JAR-only chưa được thử.

## 8. Ví dụ pilot: null dereference và trường hợp an toàn gần giống

### 8.1. Positive case

```java
static int displayLength(java.util.Map<String, String> fields) {
    String displayName = fields.get("displayName");
    return displayName.length();
}
```

Nếu key vắng mặt, Map.get có thể trả null. Rule cần hiểu contract của Map và operation dereference.

### 8.2. Negative case

```java
static int displayLength(java.util.Map<String, String> fields) {
    String displayName = fields.get("displayName");
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
```

Trên đường tới dereference, giá trị đã được kiểm tra. Rule không nên báo nếu không có mutation hoặc concurrency assumption làm mất guard.

### 8.3. Near-miss có reassignment

```java
static int displayLength(
        java.util.Map<String, String> fields, boolean reset) {
    String displayName = fields.get("displayName");
    if (displayName == null) {
        return 0;
    }
    if (reset) {
        displayName = null;
    }
    return displayName.length();
}
```

Với reset=true và key có giá trị, dereference vẫn có thể lỗi. Một rule chỉ nhìn thấy guard mà không theo reassignment sẽ bỏ sót.

### 8.4. Ground truth và trace

Mỗi fixture cần lưu input/path witness, operation có thể ném NPE, contract của Map.get, guard/reassignment liên quan, finding location kỳ vọng và lý do case là TP/FP/TN/FN.

## 9. Kiểm soát điều kiện chạy để so sánh công bằng

Nếu Tool A và Tool B chạy trên đầu vào hoặc cấu hình khác nhau, kết quả không thể so sánh trực tiếp.

### 9.1. Khóa các biến quan trọng

Ghi cho từng lần chạy:

```text
Git commit and working-tree state
Build profile and module selection
Java compiler/toolchain and target
Resolved dependencies and ordered classpath
Generated source and build artifacts
Analyzer engine and plugin version
Rule pack/profile and enabled rule IDs
Custom source/sink/sanitizer models
Exclusions, suppressions and baseline
Timeout, memory and path/call-depth budgets
Cache state and incremental/full mode
Runner OS/container and CI job identity
Artifact digest and report schema/version
```

### 9.2. Cùng source không luôn là cùng input

Hai run cùng commit vẫn có thể khác nếu dependency snapshot thay đổi, build profile khác, annotation processor/generated code khác, JDK/compiler khác, rule pack/custom model khác, classpath order khác, exclusion/baseline khác hoặc cache restore khác.

Do đó nên so sánh **artifact và analysis inputs**, không chỉ Git SHA.

### 9.3. Cùng cấu hình không có nghĩa hai tool dùng cùng semantics

Tool A có thể phân tích source AST, Tool B phân tích bytecode; một tool có model framework sâu hơn. Dùng cấu hình không phù hợp cơ chế có thể tạo kết quả sai lệch. Mục tiêu là **cùng câu hỏi nghiệp vụ và cùng code revision**, còn cấu hình cụ thể phải hợp với từng tool và được ghi nhận.

## 10. Quy trình chạy pilot từng bước

1. **Chốt quyết định cần hỗ trợ:** property ưu tiên, module/đường code, ngưỡng thời gian/chi phí, điều kiện bắt buộc và người ra quyết định.
2. **Chọn phạm vi mẫu:** chọn vài module/flow đại diện; ghi rõ phần không nằm trong pilot.
3. **Tạo ground-truth fixtures:** positive, negative, boundary và interprocedural cases; review nhãn độc lập.
4. **Khóa toolchain và cấu hình:** engine/plugin/rule/model, JDK, dependencies, build profile, exclusions, budgets và cache mode.
5. **Chạy smoke test:** xác nhận tool khởi động, rule được nạp, input được đọc, report xuất được và scan status hợp lệ.
6. **Chạy trên fixtures:** thu findings, trace, status, runtime và resource use.
7. **Chạy trên codebase pilot:** quét module/flow đã chọn; giữ logs, report và artifact digest.
8. **Triage findings:** reviewer xác minh TP/FP/unknown, ghi lý do và thời gian.
9. **So sánh với ground truth và chi phí:** tính metric có denominator rõ; tách fixture và codebase.
10. **Viết kết luận có giới hạn:** điều đã kiểm chứng, điều chưa kiểm chứng, gap, chi phí, rủi ro và bước tiếp theo.

Smoke test không thay thế benchmark. Nó chỉ chứng minh đường chạy cơ bản hoạt động.

## 11. Đọc số liệu: finding count không phải chất lượng

Một công cụ báo 200 findings không tự tốt hơn công cụ báo 20. Có thể 200 gồm nhiều FP; cũng có thể 20 là các finding chất lượng cao nhưng bỏ sót nhiều bug.

### 11.1. Confusion matrix

| | Thực sự vi phạm | Thực sự hợp lệ |
| --- | ---: | ---: |
| **Tool báo finding** | TP | FP |
| **Tool không báo** | FN | TN |

Cần xác định ground truth trước khi điền bảng. Với codebase lớn, không phải lúc nào cũng biết mọi FN; hãy phân biệt metric trên bộ fixture có nhãn đầy đủ với review một tập findings production.

### 11.2. Precision

\[
Precision = \frac{TP}{TP+FP}
\]

Trong số findings được tool báo, bao nhiêu là vi phạm thật theo property và nhãn đã thống nhất?

### 11.3. Recall

\[
Recall = \frac{TP}{TP+FN}
\]

Trong số vi phạm thật đã biết trong bộ test, bao nhiêu được phát hiện?

Không có ground truth về FN thì **không tính được recall**. Việc review tất cả findings mà không kiểm tra các case bị bỏ sót chỉ hỗ trợ tính precision của tập được review.

### 11.4. False-positive rate

\[
FPR = \frac{FP}{FP+TN}
\]

Trong số case hợp lệ đã biết, bao nhiêu bị báo nhầm?

### 11.5. Ví dụ số liệu có giới hạn rõ

Giả sử bộ pilot có 20 positive cases và 30 negative cases đã xác minh. Tool A cho:

```text
TP = 16
FN = 4
FP = 6
TN = 24

Precision = 16 / (16 + 6) = 72.7%
Recall = 16 / (16 + 4) = 80%
FPR = 6 / (6 + 24) = 20%
```

Đây là số liệu **trên bộ pilot này**, không phải tỷ lệ chính xác của mọi codebase Java. Kích thước và cách lấy mẫu ảnh hưởng mạnh đến kết quả.

### 11.6. Khi mẫu nhỏ, trình bày số đếm cùng tỷ lệ

Không chỉ ghi “precision 73%”. Hãy ghi “16/22 findings đã review là TP”. Một mẫu 11/15 và một mẫu 110/150 cùng tỷ lệ nhưng mức tin cậy và độ đa dạng evidence khác nhau.

Không nên dùng một tỷ lệ phần trăm có nhiều chữ số thập phân để tạo cảm giác chính xác giả trên vài chục case.

## 12. Đánh giá độ bao phủ và completeness

Một công cụ có thể có precision tốt trên findings được báo nhưng chỉ phân tích một phần nhỏ của codebase.

### 12.1. Các loại coverage cần tách

- **Input coverage:** source/class/JAR nào đã được đọc?
- **Module coverage:** bao nhiêu module trong scope được xử lý?
- **Rule coverage:** rule nào được bật và thực sự chạy?
- **Flow coverage:** các source/sink paths quan trọng nào được theo?
- **Dependency coverage:** call targets/library models nào được resolve?
- **Language/runtime coverage:** Java target, classfile và generated code nào được hỗ trợ?
- **Test coverage:** bao nhiêu positive/negative fixtures được phân tích hoàn chỉnh?

### 12.2. Coverage không chỉ là tỷ lệ file

Ví dụ:
- 98% file được parse nhưng module payment quan trọng bị skip;
- 100% source files được đọc nhưng external calls chưa có summary;
- 100% modules được build nhưng SQL taint rule không được bật;
- Report có 0 finding nhưng analysis timeout trước khi xử lý call graph sâu.

Tỷ lệ file không phản ánh đủ coverage của property.

### 12.3. Ghi incomplete/unknown riêng

Một report pilot cần giữ skipped files/classes/modules, unsupported syntax/bytecode, unresolved calls, missing library models, timeout/path budget, exclusions, rule disabled và partial report/import failures.

Không biến các trường hợp đó thành TN hoặc “no issue”.

## 13. Chấm chất lượng finding trong ngữ cảnh

Một finding chỉ hữu ích nếu reviewer hiểu được nó xảy ra ở đâu và vì sao.

### 13.1. Trace/evidence quality

Đánh giá:
- Có source và sink rõ không?
- Có propagation steps không?
- Có path condition hoặc guard liên quan không?
- Có chỉ ra assignment làm mất điều kiện an toàn không?
- Có giải thích API contract không?
- Có trỏ đúng source revision và line không?
- Có đủ thông tin để tái hiện/kiểm tra không?

### 13.2. Context quality

Một finding có thể chính xác ở mức cú pháp nhưng thiếu ngữ cảnh nghiệp vụ. Ví dụ:
- SQL injection finding không nói query chạy ở đâu;
- Authorization finding không biết principal/tenant model;
- Resource finding không hiểu borrowed ownership;
- NPE finding không nêu input path hoặc caller contract.

Ngữ cảnh giúp reviewer quyết định sửa code, sửa model hay xác nhận FP.

### 13.3. Reviewer agreement

Nếu hai reviewer bất đồng về nhãn:
- Ghi rõ bất đồng;
- Xác định property/contract có mơ hồ không;
- Tìm thêm witness hoặc test;
- Nếu vẫn chưa giải quyết, giữ Unknown/Needs review.

Không tự chọn nhãn thuận lợi cho một tool.

## 14. Đo hiệu năng và chi phí thực tế

### 14.1. Runtime không chỉ là một con số

Ghi cold run và warm/cache run, median và p95 nếu đủ lần chạy, CPU time và wall-clock time, peak memory, disk/network/cache usage, parallelism, timeout/retry, build time thêm vào và thời gian xuất/import report.

Chạy một lần duy nhất có thể bị ảnh hưởng bởi cache, tải runner hoặc network.

### 14.2. Đo triage cost

Tổng thời gian kỹ sư có thể gồm:
- Mở finding và hiểu trace;
- Kiểm tra source/caller/callee;
- Tái hiện hoặc viết test;
- Xác minh FP;
- Tìm model/suppression;
- Ghi ticket và review.

Một tool tạo ít finding nhưng trace khó hiểu có thể tốn nhiều giờ hơn tool có nhiều finding nhưng trace rõ.

### 14.3. Chi phí vận hành dài hạn

Cân nhắc license/edition, runner/server infrastructure, storage/report retention, viết custom models, nâng cấp rule packs, tích hợp IDE, đào tạo reviewer, xử lý false positives, quản lý suppression/baseline và hỗ trợ khi scanner lỗi/schema đổi.

### 14.4. Hiệu năng phải gắn với phạm vi

“Scan 2 phút” chỉ có ý nghĩa nếu biết số module/file/class, số rules, source hay bytecode, incremental hay full, cache hit hay cold run, số skipped/unknown và report có hoàn tất không.

Không so 2 phút incremental scan với 15 phút full scan rồi kết luận tool đầu nhanh hơn mà không nói khác biệt scope.

## 15. So sánh công cụ công bằng

### 15.1. Cùng mục tiêu, cùng input, cùng điều kiện có thể

Khi có thể, cho các tool chạy cùng commit/artifact, dependency resolution, bộ positive/negative fixtures, Java target, budget phù hợp, policy exclusions và reviewer rubric.

Nếu tool cần input khác nhau (source vs bytecode), ghi rõ và đánh giá theo khả năng phù hợp với nhu cầu đó.

### 15.2. Đừng ép mọi tool dùng một cấu hình giống nhau nếu không tương đương

Một tool cần bytecode/classpath; tool khác đọc source AST. Dùng cấu hình không đúng cơ chế có thể tạo kết quả sai lệch. Mục tiêu là **cùng câu hỏi nghiệp vụ và cùng code revision**, còn cấu hình cụ thể phải hợp với từng tool và được ghi nhận.

### 15.3. So sánh finding đã chuẩn hóa

Một lỗi có thể được biểu diễn bằng nhiều rule IDs hoặc nhiều locations. Trước khi so sánh:
- Gộp duplicate cùng root cause khi có căn cứ;
- Giữ location và rule gốc;
- Tách issue-level và finding-level metrics;
- Không gộp hai finding khác property chỉ vì cùng file;
- Ghi mapping giữa rule IDs nếu tên khác nhau.

### 15.4. Baseline và suppression phải được kiểm soát

Không dùng baseline của một tool để làm giảm số findings của tool khác. Với pilot, nên chạy một lượt raw không suppression hoặc ghi riêng raw findings, suppressed findings, baseline/existing và new findings.

## 16. Tiêu chí bắt buộc và tiêu chí tối ưu

Một scorecard có trọng số không nên cho phép điểm cao về tốc độ bù cho việc không đáp ứng yêu cầu bảo mật quan trọng.

### 16.1. Must-have

Ví dụ:
- Đọc được Java source/classfile target đang dùng;
- Phân tích được module/property quan trọng;
- Có trạng thái complete/partial hoặc cách phát hiện skip;
- Không im lặng coi missing dependencies là safe;
- Có report/evidence đủ review;
- Có thể chạy trong môi trường được phép;
- Có provenance để gắn kết quả với commit/artifact;
- Có điều khoản license và data handling chấp nhận được.

Nếu một must-have không đạt, ứng viên cần bị loại hoặc pilot bổ sung; không dùng tổng điểm để che gap.

### 16.2. Weighted criteria

| Tiêu chí | Ví dụ trọng số | Evidence |
| --- | ---: | --- |
| Detection quality | 25% | TP/FP/FN trên fixture có nhãn |
| Coverage/completeness | 20% | Modules, flows, unknown/skipped |
| Trace/reviewer usability | 15% | Reviewer rubric, triage time |
| CI/build integration | 15% | PR/release task, report, gate |
| Performance | 10% | Cold/warm runtime, memory |
| Maintainability | 10% | Models, rules, upgrades |
| Cost/support | 5% | License, infrastructure, support |

Các trọng số chỉ là ví dụ. Team cần điều chỉnh theo threat model và chi phí. Không nên chấm một số liệu chưa đo như thể đã có bằng chứng.

### 16.3. Ghi score kèm evidence

| Tiêu chí | Điểm | Evidence | Confidence |
| --- | ---: | --- | --- |
| SQL flow qua wrapper | 4/5 | 4/5 positive flows detected, trace reviewed | Medium |
| Nullness negatives | 5/5 | All 8 safe cases correctly quiet | High |
| Generated code | 2/5 | One processor output skipped | Low |
| CI runtime | 3/5 | 4 warm runs, median 6 min | Medium |

Không ghi điểm 4/5 nếu không có test, sample hoặc reviewer evidence tương ứng.

## 17. Quy tắc ra quyết định sau pilot

Có thể chọn một trong các hướng:
- **Proceed:** Must-have đạt, evidence đủ, trade-offs chấp nhận được.
- **Extend pilot:** Có gap quan trọng nhưng có thể kiểm tra bằng mẫu bổ sung.
- **Tune/model:** Engine phù hợp nhưng thiếu source/sink/library models hoặc rule configuration.
- **Use for a narrower purpose:** Tool hữu ích cho một số rule/input, chưa đủ cho mục tiêu tổng thể.
- **Combine tools:** Nhiều công cụ bổ sung nhau ở source, bytecode, SCA hoặc rule coverage.
- **Reject:** Không đáp ứng must-have, chi phí vượt khả năng hoặc evidence cho thấy không phù hợp.

### 17.1. Ví dụ hai ứng viên giả định

| Tiêu chí | Tool A | Tool B |
| --- | --- | --- |
| Input | Bytecode/JAR | Java source + build extraction |
| NPE fixtures | 8/10 TP detected | 9/10 |
| SQL flow qua wrapper | 2/5 | 5/5 |
| Negative SQL cases | 6/6 quiet | 5/6 quiet |
| Generated mapper | Không có model | Có trace trong pilot |
| CI warm runtime | 3 phút | 8 phút |
| JAR-only analysis | Có | Chưa xác minh |
| Missing dependencies | Ghi unresolved | Một số đường thành unknown |
| Report | Finding locations | Source-to-sink trace |

Các số liệu này là **ví dụ giảng dạy**, không phải benchmark sản phẩm thật.

Nếu nhu cầu là phân tích JAR của bên thứ ba không có source, Tool A có thể đáng pilot tiếp. Nếu nhu cầu chính là SQL taint qua framework/wrapper, Tool B có bằng chứng tốt hơn trên pilot, dù tốn thời gian hơn. Không có kết luận “A tốt hơn B” chung cho mọi mục tiêu.

### 17.2. Quyết định có thể là kết hợp

Một kiến trúc hợp lý có thể dùng source/style checker trong IDE, compiler-integrated rules trong build, bytecode bug-pattern analyzer sau compile, taint/security analysis trong PR hoặc release và dependency/SCA scan cho thư viện.

Kết hợp chỉ hữu ích nếu mỗi tool có mục tiêu/owner rõ, findings được gộp có provenance, duplicate được xử lý, gate không đánh đồng các scope và chi phí tổng được đo.

## 18. Mẫu báo cáo pilot

Báo cáo nên tự giải thích để người không trực tiếp chạy vẫn đánh giá được.

```text
PILOT SUMMARY
Decision question:
Project/revision:
Selected modules and reason:
Excluded scope:
Java/compiler/build environment:

TOOL CONFIGURATION
Tool/engine/plugin version:
Rule pack/profile:
Enabled rule IDs:
Custom models:
Source/bytecode input:
Dependencies/classpath:
Exclusions/suppressions:
Cache mode and resource limits:

TEST DATA
Positive cases:
Negative cases:
Boundary/interprocedural cases:
Ground-truth owner/reviewer:
Out-of-scope/unknown cases:

RESULTS
Execution status:
Analysis completeness:
TP / FP / FN / TN / Unknown:
Precision / Recall / FPR (with denominators):
Module/flow/rule coverage:
Finding trace quality:
Cold/warm runtime:
Peak memory:
Triage time:
Skipped/unsupported/unresolved details:

DECISION
Must-have checks:
Weighted criteria and evidence:
Known limitations:
Recommended next step:
Approver/owner/date:
```

### 18.1. Ví dụ kết luận có căn cứ

> “Trên 12 fixture SQL đã gắn nhãn và ba module API/service/repository của revision được ghi nhận, Tool B phát hiện 5/6 positive flows, không báo 5/6 negative cases, và tạo trace source-to-sink có thể review cho các findings. Một flow qua mapper sinh tự động vẫn unknown vì model dependency chưa được nạp. Warm PR scan mất median 7,4 phút, vượt budget 5 phút. Kết quả đủ để mở rộng pilot với model mapper và đánh giá chế độ incremental; chưa đủ để dùng làm release gate cho toàn bộ ứng dụng.”

Câu kết luận này nói rõ mẫu/revision, số đếm, unknown, runtime, bước tiếp theo và điều chưa được chứng minh.

### 18.2. Ví dụ kết luận không có căn cứ

> “Tool B hỗ trợ Java tốt, dashboard xanh, không có lỗi bảo mật.”

Câu này không nêu property, scope, ground truth, completeness, version, exclusions hoặc giới hạn. Dashboard xanh có thể chỉ nghĩa là gate không vượt threshold.

## 19. Đọc dữ liệu có ngữ cảnh: tránh kết luận sai

### 19.1. Context của finding

Cần xem:
- Input nào có thể kích hoạt;
- Caller nào gọi method;
- Guard có dominating không;
- Value có bị reassignment không;
- Object có alias không;
- Sink có thực thi không;
- Contract của API có đúng;
- Runtime dependency có cùng bản đã scan không.

### 19.2. Context của codebase

Cần biết module có quan trọng không, file có generated/test/legacy không, dependency có được triển khai thật không, feature flag/profile có bật production không, có entry point nào ngoài pilot không và code path có reachable trong kiến trúc thực tế không.

Không dùng “chưa thấy caller” để khẳng định unreachable nếu dynamic dispatch, reflection hoặc framework entry points chưa được mô hình hóa.

### 19.3. Context của metric

Precision 90% trên 10 findings khác với 90% trên 1.000 findings. Recall 80% trên 5 positive fixtures không chứng minh tool tìm được 80% lỗi production.

Hãy luôn ghi numerator/denominator, đơn vị đếm, cách lấy mẫu, ground-truth method, confidence/uncertainty và những trường hợp chưa thể gắn nhãn.

## 20. Những thiên lệch thường gặp khi pilot

| Thiên lệch | Cách nó làm sai kết luận | Cách giảm |
| --- | --- | --- |
| Chọn module dễ | Tool trông chính xác nhưng thiếu framework/flow khó | Stratified sampling theo kiến trúc/risk |
| Chỉ chọn known bugs | Đo được detection nhưng không đo FP | Thêm negative/near-miss fixtures |
| Chỉ review findings | Có precision ước tính nhưng không recall | Có ground truth positive cases |
| So sánh raw counts | Tool gộp/tách findings khác nhau | Chuẩn hóa đơn vị và root cause |
| Cấu hình không tương đương | Một tool được lợi từ model tốt hơn | Ghi config và so theo mục tiêu |
| Dùng baseline khác nhau | Findings bị ẩn không công bằng | Chạy raw report và ghi suppression |
| Chỉ warm run | Bỏ qua chi phí cold start | Đo cold/warm riêng |
| Chỉ chạy một lần | Kết quả bị nhiễu bởi runner/cache | Lặp lại đủ số lần |
| Bỏ qua unknown | Scope thiếu bị hiểu là TN | Báo completeness riêng |
| Tin dashboard | Gate pass bị hiểu thành không bug | Đọc rule, scope và policy |
| Không lưu artifact | Không tái hiện được | Hash, revision, tool/config provenance |
| Người review biết tool | Kỳ vọng thiên vị nhãn | Dùng rubric thống nhất, review độc lập khi phù hợp |

## 21. Từ pilot tới triển khai IDE, build và CI

Pilot nên kiểm tra cả việc tìm lỗi lẫn cách developer nhận kết quả.

### 21.1. IDE

Đánh giá feedback latency, finding có đúng file/dòng/method không, quick fix/remediation guidance, đồng bộ config/rules với CI, stale index/cache và khả năng phân biệt local incremental với full scan.

### 21.2. Local build

Đánh giá plugin/task có thực sự chạy, cần source hay bytecode, có truyền classpath/module path, generated source được xử lý thế nào, build chậm bao nhiêu và report/exit code có rõ không.

### 21.3. Pull request CI

Đánh giá thời gian trong budget, chỉ quét changed files hay affected modules, cross-module flows có bị mất, new findings có phân biệt baseline, partial/timeout có giữ incomplete flag và trace có dễ review không.

### 21.4. Release/full scan

Đánh giá scan đúng final artifact, critical modules được xử lý đầy đủ, deep rules có đủ budget, digest scan trùng artifact promote/deploy, unknown/skipped có policy rõ và report được lưu.

### 21.5. Không ép một chế độ scan phục vụ mọi mục đích

Incremental IDE feedback, PR checks và full/deep release scans có mục tiêu/ngân sách khác nhau. Pilot cần xác định tool có hỗ trợ các chế độ cần thiết, và **giới hạn của từng chế độ được báo rõ**.

## 22. Kế hoạch mở rộng sau pilot

Nếu pilot nhỏ đạt kết quả, không cần bật ngay cho toàn bộ repository.

Một lộ trình an toàn:

1. Mở rộng thêm một module có kiến trúc khác;
2. Thêm dependency/framework models;
3. Thử generated code và bytecode;
4. So sánh incremental/full;
5. Chạy shadow mode trong CI để quan sát findings mà chưa block;
6. Review FP, FN đã biết và chi phí triage;
7. Bật gate cho một nhóm rule có evidence tốt;
8. Mở rộng theo risk và năng lực đội;
9. Theo dõi drift khi JDK, dependency, analyzer hoặc rule pack nâng cấp;
10. Định kỳ đánh giá lại tiêu chí và baseline.

### 22.1. Shadow mode không phải scan giả

Shadow mode vẫn phải chạy analyzer thực, ghi findings, execution/completeness, giữ report/provenance và không block theo policy nếu chưa bật gate.

Mục tiêu là quan sát tác động vận hành trước khi áp dụng enforcement.

## 23. Khi nào nên dừng hoặc thiết kế lại pilot?

Dừng pilot và xem lại khi:
- Không xác định được property;
- Không có ground truth đủ để phân biệt TP/FP/FN;
- Scope không đại diện cho đường code quan trọng;
- Analyzer không đọc được input cần thiết;
- Rule không chạy hoặc model chưa nạp;
- Quá nhiều module unknown/skipped;
- Phiên bản/config thay đổi giữa các lần chạy;
- Kết quả không tái hiện;
- License/data handling chưa được xác minh;
- Người review không hiểu được trace.

Dừng không có nghĩa sản phẩm chắc chắn kém. Có thể **pilot design chưa đủ tốt** hoặc cần bổ sung dữ liệu/mô hình trước khi đánh giá.

## 24. Bộ scorecard mẫu

Dùng scorecard sau khi đã thu thập evidence. Điểm không có evidence để trống hoặc ghi “chưa đo”, không tự chấm 0 hay 5.

| Nhóm | Câu hỏi | Evidence cần có | Trạng thái |
| --- | --- | --- | --- |
| Must-have | Java source/classfile target đọc được? | Parser logs, fixture | Chưa đo/Đạt/Không đạt |
| Must-have | Critical modules complete? | Module coverage, skipped list | Chưa đo/Đạt/Không đạt |
| Must-have | Rule quan trọng phát hiện positive? | TP/FN fixtures | Chưa đo/Đạt/Không đạt |
| Must-have | Safe cases không bị báo quá mức? | Negative fixtures | Chưa đo/Đạt/Không đạt |
| Must-have | Report và provenance đủ? | Report, digest, versions | Chưa đo/Đạt/Không đạt |
| Detection | Precision/recall có denominator? | Confusion matrix | Chưa đo |
| Coverage | Source/sink flows có trace? | Flow matrix | Chưa đo |
| Usability | Reviewer triage được? | Triage time/feedback | Chưa đo |
| Performance | PR/full scan phù hợp? | Cold/warm runtime | Chưa đo |
| Integration | IDE/build/CI hoạt động? | Logs, tasks, report | Chưa đo |
| Maintenance | Model/rule upgrade có kiểm soát? | Upgrade test | Chưa đo |
| Cost | License/infrastructure/support? | Cost estimate | Chưa đo |

### 24.1. Không dùng tổng điểm để che điều kiện loại

Nếu tool không hỗ trợ classfile target bắt buộc hoặc bỏ qua critical module, điểm hiệu năng/UX cao không làm nó phù hợp cho mục tiêu đó. Hãy xử lý must-have trước rồi mới so sánh weighted score.

## 25. Bài tập thực hành

### Bài 1 — Chuyển câu hỏi rộng thành pilot

Một team nói “muốn chọn tool static analysis tốt nhất”. Hãy viết ba câu hỏi pilot có thể kiểm chứng, mỗi câu tập trung vào một property hoặc nhu cầu vận hành.

### Bài 2 — Chọn mẫu đại diện

Dự án có web, domain, repository, batch, shared-auth và generated mappers. Nếu pilot SQL injection, nên chọn những module/flow nào? Vì sao chọn một module utility nhỏ là chưa đủ?

### Bài 3 — Ground truth

Một tool khác báo SQL injection tại query builder. Có thể dùng finding đó làm ground truth ngay không? Cần evidence nào để xác minh độc lập?

### Bài 4 — Đơn vị đếm

Tool A báo một finding cho mỗi vulnerability; Tool B báo một finding cho mỗi call site. Vì sao raw count không công bằng? Nên chuẩn hóa ra sao?

### Bài 5 — Tính precision/recall

Pilot có TP=16, FP=6, FN=4, TN=24. Tính precision, recall và FPR. Các metric này áp dụng cho phạm vi nào?

### Bài 6 — Không có FN ground truth

Nhóm review 30 findings và xác nhận 24 TP, 6 FP. Không có bộ positive cases độc lập. Có tính được precision không? Có tính được recall không?

### Bài 7 — Scan nhanh bất thường

Tool A quét 2 phút, Tool B quét 10 phút. Sau đó phát hiện Tool A bỏ qua 3 module và dùng incremental cache, Tool B full scan. Có thể kết luận A nhanh hơn không? Cần bổ sung dữ liệu nào?

### Bài 8 — Positive/negative SQL pair

Viết hai đoạn Java chỉ khác ở cách truyền input: một đoạn nối input vào SQL text, một đoạn dùng PreparedStatement bind. Nêu expected result và model cần bật.

### Bài 9 — Nullness near-miss

```java
if (name == null) return 0;
name = maybeNull();
return name.length();
```

Đây là safe hay unsafe? Vì sao một rule chỉ nhìn guard có thể báo sai?

### Bài 10 — Generated code

Pilot không có findings ở mapper nhưng generated source không nằm trong input. Có thể kết luận rule mapper không có lỗi không? Nên ghi completeness thế nào?

### Bài 11 — Tool A và Tool B

Tool A có precision cao trên 10 findings nhưng chỉ xử lý một module. Tool B có precision thấp hơn trên 100 findings nhưng quét đủ các flow quan trọng. Nên chọn tool nào? Những dữ kiện nào còn thiếu?

### Bài 12 — Unknown calls

Taint trace bị đứt ở external helper không có model. Nên gắn nhãn TN, FN hay unknown? Cần bổ sung gì để tiếp tục pilot?

### Bài 13 — Reviewer disagreement

Hai reviewer bất đồng FP/TP về một finding vì contract API chưa rõ. Nên làm gì trước khi đưa metric vào scorecard?

### Bài 14 — Weighted score

Một tool có điểm runtime/UX cao nhưng không hỗ trợ Java classfile target production. Must-have có thể bị bù bằng weighted score không? Giải thích.

### Bài 15 — Baseline

Một tool có 50 raw findings nhưng baseline suppress 40; dashboard chỉ hiển thị 10 new findings. Khi so với tool khác cần ghi những con số nào?

### Bài 16 — Full và incremental

Incremental scan không báo finding, full scan báo SQL injection. Hãy nêu ít nhất năm nguyên nhân có thể và quy trình điều tra.

### Bài 17 — Context của finding

Một finding resource leak nói “reader not closed”, nhưng reader được truyền từ caller và caller sở hữu. Property/contract nào cần xác minh trước khi gắn FP?

### Bài 18 — Shadow mode

Vì sao chạy shadow mode trong CI hữu ích trước khi bật gate? Những trạng thái nào vẫn cần lưu dù không block merge?

### Bài 19 — Kết luận có giới hạn

Viết một đoạn kết luận pilot khi tool phát hiện 5/6 SQL positive flows, 5/6 negative cases không bị báo, một mapper flow unknown và PR scan vượt time budget.

### Bài 20 — Thiết kế pilot hoàn chỉnh

Lập kế hoạch pilot cho Java service dùng Spring, Maven multi-module, JDBC, generated mapper, Java 17 và CI budget 5 phút. Nêu câu hỏi, scope, fixtures, ground truth, biến cần khóa, metrics, must-have, weighted criteria và decision options.

## 26. Gợi ý đáp án và lập luận

- **Bài 1:** Ví dụ: phát hiện SQL source-to-sink qua repository; phân biệt null dereference với guard/reassignment; đo khả năng quét bytecode target Java và report completeness trong PR. Mỗi câu phải có fixture/scope và tiêu chí.
- **Bài 2:** Chọn controller nhận request, service/helper, query builder/repository/JDBC sink và shared library có flow liên quan; thêm generated mapper nếu nó nằm trên đường dữ liệu. Utility nhỏ không đại diện framework boundary hoặc interprocedural flow.
- **Bài 3:** Không. Finding khác không tự là ground truth. Cần xác minh source untrusted, propagation, sink thực thi, query semantics và safe conditions; lưu witness/reviewer.
- **Bài 4:** Đếm issue/root cause hoặc call path đã chuẩn hóa, giữ raw finding IDs/locations riêng. Không so số lượng trước khi xử lý duplicate và granularity.
- **Bài 5:** Precision = 16/22 ≈ 72,7%; recall = 16/20 = 80%; FPR = 6/30 = 20%. Chỉ trên bộ pilot và labels/đơn vị đếm đã nêu.
- **Bài 6:** Có thể tính precision = 24/30 = 80% trên findings đã review. Không tính recall nếu chưa biết FN/positive ground truth.
- **Bài 7:** Không. Hai run khác scope/mode. Cần chạy cùng artifact, scope, rules, dependencies, cache mode và completeness; đo cold/warm riêng.
- **Bài 8:** Positive nối request value vào SQL string và execute bằng Statement; negative dùng placeholder với PreparedStatement.setString. Bật HTTP source và JDBC sink/binding models.
- **Bài 9:** Unsafe nếu maybeNull có thể trả null. Guard trước đó bị vô hiệu bởi assignment mới. Cần reaching definitions/path state.
- **Bài 10:** Không. Generated code chưa được phân tích; ghi module/flow incomplete hoặc out-of-scope theo quyết định đã nêu, không coi là TN.
- **Bài 11:** Chưa đủ dữ kiện. Cần property/scope/criticality, TP/FN, completeness, trace quality, cost, runtime, must-have. A có thể hợp nhu cầu hẹp; B có thể phù hợp coverage rộng hơn.
- **Bài 12:** Unknown. Bổ sung dependency bytecode/summary/model, kiểm tra unresolved call và rerun; chỉ gắn FN khi đã chứng minh có vi phạm thật bị bỏ sót.
- **Bài 13:** Làm rõ contract, tìm test/witness hoặc owner API, thống nhất rubric; giữ Unknown/Needs review cho đến khi có evidence.
- **Bài 14:** Không. Must-have là điều kiện loại hoặc cần pilot bổ sung, không được bù bằng điểm weighted.
- **Bài 15:** Ghi raw=50, suppressed/baseline=40, new=10, lý do/owner/expiry của suppression, rule IDs và scope. So raw và normalized findings giữa tool.
- **Bài 16:** Cache/invalidation khác nhau, scope changed files, call graph, stale report, generated/dependency inputs, timeout/budget, rule profile hoặc artifact mismatch. So cùng input, xem logs, cache, skipped/unknown và chạy bypass.
- **Bài 17:** Xác minh ownership: resource do method tạo, borrowed hay transfer; caller có nghĩa vụ close; mọi exceptional exits; model của analyzer.
- **Bài 18:** Shadow mode quan sát findings/FP/unknown/runtime mà chưa block. Vẫn lưu execution status, completeness, skipped, findings, provenance, report errors và gate evaluation giả định.
- **Bài 19:** Nêu 5/6 positives, 5/6 negatives, mapper unknown, median/worst runtime và budget vượt; đề nghị mở rộng pilot với model mapper và đánh giá incremental strategy. Chưa kết luận full coverage hoặc release-ready.
- **Bài 20:** Chốt SQL taint/nullness; chọn controller-service-repository-shared-auth/mapper; có positive/negative/boundary/interprocedural fixtures; ground truth review độc lập; khóa JDK17, dependencies, engine/rule/model/config/cache/artifact; đo TP/FP/FN/unknown, coverage, trace, time/memory/triage; must-have về parser, critical flow, completeness, report/provenance, license; weighted score cho UX/runtime/maintenance/cost; quyết định proceed/extend/tune/narrow/combine/reject.

## 27. Checklist trước khi chốt lựa chọn

### A. Mục tiêu và phạm vi

- [ ] Có câu hỏi pilot cụ thể và property ưu tiên?
- [ ] Có mô tả kiến trúc/module/framework/Java target liên quan?
- [ ] Mẫu được chọn theo risk và cấu trúc, không chỉ vì dễ?
- [ ] Có ghi phần out-of-scope và lý do?
- [ ] Có chọn đúng source/bytecode/JAR đầu vào cho mục tiêu?

### B. Dữ liệu và ground truth

- [ ] Đơn vị đếm được xác định?
- [ ] Positive, negative, boundary và interprocedural cases đủ đại diện?
- [ ] Ground truth được review độc lập với tool đang đánh giá?
- [ ] Có witness/contract/evidence cho nhãn TP/FP/FN/TN?
- [ ] Unknown/out-of-scope được tách riêng?
- [ ] Findings duplicate được chuẩn hóa mà vẫn giữ provenance?

### C. Điều kiện thử nghiệm

- [ ] Commit/artifact digest được ghi?
- [ ] JDK/compiler/source/target và build profile được khóa?
- [ ] Dependency/classpath/generated code được ghi?
- [ ] Engine/plugin/rule/model/config/exclusions được version hóa?
- [ ] Cache mode, budgets, runner và report schema được ghi?
- [ ] Có xác nhận rule thực sự chạy và scan complete?

### D. Đánh giá và quyết định

- [ ] Precision/recall/FPR có numerator/denominator và scope?
- [ ] Coverage/completeness và unknown/skipped được báo?
- [ ] Trace quality và reviewer triage time được đánh giá?
- [ ] Cold/warm runtime, memory và CI budget được đo?
- [ ] Must-have được xét trước weighted score?
- [ ] License, data handling và maintenance được xác minh?
- [ ] Kết luận nói rõ điều đã/chưa được chứng minh?
- [ ] Có bước mở rộng pilot, shadow mode hoặc rollback phù hợp?

## 28. Tổng kết

- **Pilot phải bắt đầu từ một quyết định cụ thể**, không phải cài tool rồi nhìn số cảnh báo.
- **Mẫu nhỏ cần đại diện cho kiến trúc và rủi ro**: framework boundaries, dependencies, generated code và các flow quan trọng.
- **Ground truth là điều kiện để đo chất lượng**. Không có nhãn FN/positive đầy đủ thì không thể kết luận recall.
- **Positive và negative cases gần giống phải đi cùng nhau** để kiểm tra cả khả năng phát hiện và khả năng tránh báo sai.
- **Khóa điều kiện chạy và provenance**: revision, artifact, JDK, dependencies, engine, rule/model, config, cache và scope.
- **Finding count không phải chất lượng**. Đọc TP/FP/FN/TN/unknown, trace, coverage, completeness và đơn vị đếm.
- **Metric luôn gắn với ngữ cảnh**: sample size, sampling method, property, version, denominator và reviewer rubric.
- **Đo cả chi phí triage và vận hành**: runtime, memory, CI budget, model maintenance, license và developer workflow.
- **Must-have không được bù bằng weighted score**. Nếu chưa đủ evidence, mở rộng pilot thay vì kết luận vội.
- **Kết luận tốt có giới hạn rõ ràng**: nói điều đã kiểm chứng, điều còn unknown và bước tiếp theo trước khi áp dụng rộng.

**Thuật ngữ:** pilot, sampling bias, stratified sampling, ground truth, positive fixture, negative fixture, boundary case, true positive, false positive, false negative, true negative, unknown, precision, recall, false-positive rate, coverage, completeness, trace quality, triage cost, must-have, weighted score, shadow mode, artifact provenance.

**Định hướng tham khảo:** Dùng tài liệu chính thức của analyzer và phiên bản đang thử để xác minh Java source/classfile support, rule semantics, source/sink models, report format, exit status và scan completeness. Đối chiếu với Java Language Specification/API contracts và build toolchain thực tế. Các tên Tool A/Tool B, số liệu và report trong bài là **ví dụ giảng dạy**, không phải benchmark hay cam kết của sản phẩm cụ thể.
