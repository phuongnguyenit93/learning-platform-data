# Thêm hồi quy, đo chi phí và tài liệu hóa giả định của luật

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết **hợp đồng của một rule phân tích tĩnh**: thuộc tính cần phát hiện, phạm vi, điều kiện cảnh báo, loại bằng chứng, giới hạn và những trường hợp không thuộc mục tiêu.
- Tạo bộ kiểm thử hồi quy gồm **positive fixture** có vi phạm thật, **negative fixture** an toàn và các trường hợp biên gần nhau.
- Xác minh kết quả theo **rule ID, vị trí, symbol và đường chứng cứ**, thay vì chỉ so tổng số cảnh báo.
- Dùng kiểm thử đơn vị, integration fixture, mutation testing và metamorphic testing để phát hiện rule bị tắt, mất source/sink, bỏ sót đường liên phương thức hoặc báo dư.
- Đo chi phí của luật theo **thời gian, CPU, bộ nhớ, kích thước database/IR, số trạng thái/đường phân tích, cache và độ ổn định**.
- Thiết kế benchmark có dataset đại diện, môi trường cố định, cold/warm runs, median/P95 và ngưỡng hồi quy có ý nghĩa.
- Cân bằng **độ chính xác, khả năng phát hiện, chi phí và khả năng giải thích**; biết khi nào cần giới hạn scope hoặc tối ưu query.
- Tài liệu hóa giả định về source, sink, sanitizer, framework, dependency, entry point, alias, dynamic dispatch, concurrency và môi trường.
- Đưa rule vào build/CI với trạng thái **COMPLETE/INCOMPLETE**, báo cáo có thể tái lập và cơ chế review khi thay đổi semantics hoặc hiệu năng.

Bài thuộc chương **Thiết kế và kiểm thử luật** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java qua luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, các quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời học đọc cảnh báo, nhận diện false positive và đưa công cụ vào IDE, build, CI.

> **Nguyên tắc:** Một rule tốt cần ba thứ đi cùng nhau: **bằng chứng hồi quy cho tính đúng**, **số đo chi phí có thể so sánh**, và **tài liệu nói rõ rule giả định điều gì**. Nếu chỉ có code rule mà không có fixture, benchmark và giới hạn được ghi lại, người duy trì rất khó biết một thay đổi đã cải thiện phân tích hay chỉ làm rule chạy nhanh hơn bằng cách bỏ qua những đường quan trọng.

## 1. Một rule không kết thúc ở câu điều kiện

Một rule phân tích tĩnh có thể rất ngắn ở dạng:

```text
if (untrustedValue reaches dynamicSqlSink)
    report(SQL_INJECTION)
```

Nhưng để rule hữu ích trong một dự án Java thực tế, phải trả lời:

1. **Thuộc tính nào đang được kiểm tra?** Dữ liệu không tin cậy có tham gia cú pháp SQL, hay chỉ đi vào một tham số bind?
2. **Source là gì?** HTTP request, message queue, file, database, command line hay dữ liệu cấu hình?
3. **Sink là gì?** Lời gọi JDBC cụ thể, wrapper nội bộ hay API khác?
4. **Luồng qua đâu?** Gán biến, return, field, builder, method summary, callback hay dynamic dispatch?
5. **Điều kiện nào làm đường an toàn?** Bind tham số, encoding đúng ngữ cảnh, validation, guard hay trust boundary?
6. **Phạm vi nào được hỗ trợ?** Java source, bytecode, một framework, một phiên bản thư viện hay một loại entry point?
7. **Khi nào phát cảnh báo?** Mọi đường tiềm năng, chỉ đường có witness, hay một mẫu cú pháp?
8. **Chi phí tối đa chấp nhận được là gì?** Thời gian, bộ nhớ, số module và độ sâu liên thủ tục?
9. **Người đọc cần bằng chứng nào?** Source, sink, call chain, path condition, rule ID và remediation?

Vì thế, một rule có ít nhất ba sản phẩm đi cùng:

| Thành phần | Mục tiêu | Câu hỏi kiểm chứng |
|---|---|---|
| **Rule implementation** | Tính toán và phát finding | Có phát hiện đúng thuộc tính không? |
| **Regression suite** | Giữ hành vi qua các lần thay đổi | Ca đúng vẫn báo, ca an toàn vẫn im lặng? |
| **Rule specification** | Ghi mục tiêu và giả định | Người khác có hiểu rule bao phủ đến đâu không? |
| **Benchmark** | Theo dõi chi phí và khả năng mở rộng | Rule có làm build/CI chậm bất thường không? |

Một thay đổi chỉ được xem là cải thiện khi **bằng chứng đúng**, **chi phí phù hợp** và **giới hạn được giải thích**.

## 2. Viết hợp đồng rule trước khi viết query/checker

Một rule specification nên mô tả **thuộc tính**, không chỉ tên lỗi.

Ví dụ hợp đồng cho rule SQL injection:

```text
Rule ID: JAVA.SQL.DYNAMIC_QUERY
Title: Untrusted input reaches dynamic SQL syntax

Property:
  Data controlled by an untrusted source can influence SQL syntax
  passed to a JDBC execution sink.

Sources:
  Configured request parameters and message payloads.

Sinks:
  SQL text passed to Statement.executeQuery(String),
  Statement.executeUpdate(String), or configured wrappers.

Safe handling:
  Values bound to placeholders in PreparedStatement are not
  considered SQL syntax for this rule.

Scope:
  Java code captured by the configured extractor and libraries
  represented by the current source/sink model.

Finding:
  Report rule ID, source, sink and an explainable flow path.

Non-goals:
  Does not prove exploitability in production.
  Does not assess authorization or tenant isolation.
```

Đây là **hợp đồng mẫu do bài học định nghĩa**, không phải đặc tả của một sản phẩm cụ thể. Khi dùng rule thật, source, sink và API phải được xác minh với framework/JDBC thực tế.

### Phân biệt “must” và “may”

- **May-flow rule:** cảnh báo nếu tồn tại đường dữ liệu tiềm năng theo mô hình.
- **Must-flow rule:** chỉ cảnh báo nếu mọi đường trong phạm vi đều có tính chất nhất định; loại rule này thường cần bằng chứng mạnh hơn.
- **Pattern rule:** cảnh báo một cấu trúc cú pháp hoặc API bất kể có đường runtime cụ thể hay không.

Không nên viết thông điệp “có thể khai thác” nếu rule chỉ tìm thấy một mẫu cú pháp. Cũng không nên mô tả một may-flow là lỗi đã được xác nhận ở runtime.

## 3. Chốt source, propagation, sanitizer và sink

Trong taint analysis, bốn thành phần thường được định nghĩa:

| Thành phần | Vai trò | Ví dụ Java |
|---|---|---|
| **Source** | Bắt đầu dữ liệu không tin cậy | `request.getParameter("id")` |
| **Propagation** | Chuyển/biến đổi dữ liệu nhưng vẫn giữ phụ thuộc | Gán, nối chuỗi, truyền tham số, return |
| **Sanitizer/barrier** | Ngăn thuộc tính nguy hiểm trong ngữ cảnh cụ thể | Bind giá trị bằng `PreparedStatement` |
| **Sink** | Nơi dữ liệu có thể tạo tác động nguy hiểm | SQL text đưa vào `Statement.executeQuery` |

Một bước biến đổi không tự là sanitizer:

```java
String raw = request.getParameter("id");
String normalized = raw == null ? "" : raw.trim();
String sql = "SELECT name FROM users WHERE id = '" + normalized + "'";
statement.executeQuery(sql);
```

`trim()` chỉ loại khoảng trắng ở hai đầu chuỗi. Nó **không tách dữ liệu khỏi cú pháp SQL**, nên luồng taint vẫn có ý nghĩa.

Trong trường hợp:

```java
String sql = "SELECT name FROM users WHERE id = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, raw);
statement.executeQuery();
```

giá trị `raw` được bind vào placeholder. Đối với rule đang xét, nó không tham gia tạo cú pháp SQL theo cách nối chuỗi. Điều này không tự chứng minh truy vấn có kiểm tra authorization đúng.

### Tài liệu hóa ngữ cảnh sanitizer

Một sanitizer chỉ hợp lệ khi:

- Đúng **sink context** (SQL, HTML, shell, path, LDAP...).
- Đúng vị trí trong chuỗi xử lý.
- Không có thao tác sau đó làm mất hiệu lực bảo vệ.
- API được mô hình đúng với phiên bản thư viện đang dùng.

Ví dụ HTML escaping không phải SQL sanitizer; `trim()` không phải path traversal sanitizer. Tên hàm chứa `sanitize` không đủ chứng minh hiệu quả.

## 4. Thiết kế bộ fixture: positive, negative và boundary

Một regression suite nên chứa ít nhất ba nhóm:

1. **Positive fixtures:** mã có vi phạm đúng theo hợp đồng, kỳ vọng rule phát finding.
2. **Negative fixtures:** mã an toàn trong phạm vi đã định, kỳ vọng rule không phát finding.
3. **Boundary fixtures:** trường hợp sát ranh giới để kiểm tra giả định và tránh overfitting.

Ví dụ cho SQL rule:

```java
final class SqlRuleFixtures {
    void unsafe(String input, java.sql.Statement statement)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = '" + input + "'";
        statement.executeQuery(sql); // EXPECT-WARN
    }

    void safe(String input, java.sql.Connection connection)
            throws java.sql.SQLException {
        String sql = "SELECT * FROM users WHERE id = ?";
        try (var statement = connection.prepareStatement(sql)) {
            statement.setString(1, input);
            statement.executeQuery(); // EXPECT-NO-WARN
        }
    }
}
```

Comment `EXPECT-WARN`/`EXPECT-NO-WARN` là **quy ước của test harness giả định**, không phải annotation mà mọi analyzer tự hiểu.

### Boundary fixtures quan trọng

- Input đi qua `trim()` hoặc nối chuỗi trước sink.
- Input đi qua một method wrapper rồi mới tới sink.
- Input được gán vào field và đọc ở phương thức khác.
- Source cùng tên nhưng thuộc class không phải trust boundary.
- SQL query là hằng số, không phụ thuộc input.
- Dữ liệu đi vào placeholder `?` thay vì SQL text.
- Một helper được dùng cho cả safe và unsafe caller.
- Source/sink nằm trong module khác.
- Có method override hoặc callback.
- Dependency wrapper có/không có summary.

**Một cặp positive/negative gần nhau** thường phát hiện lỗi logic tốt hơn một bộ fixture chỉ có ví dụ dễ.

## 5. Ví dụ liên phương thức: một source, hai đường đến sink

```java
package demo;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

interface RequestData {
    // Contract của fixture: giá trị đến từ request bên ngoài.
    String parameter(String key);
}

final class SqlRepository {
    private final Connection connection;

    SqlRepository(Connection connection) {
        this.connection = connection;
    }

    void unsafeLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + id + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }

    void safeLookup(String id) throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            statement.executeQuery().close();
        }
    }
}

final class UserService {
    private final SqlRepository repository;

    UserService(SqlRepository repository) {
        this.repository = repository;
    }

    void searchUnsafe(String value) throws SQLException {
        repository.unsafeLookup(value);
    }

    void searchSafe(String value) throws SQLException {
        repository.safeLookup(value);
    }
}

final class SqlController {
    void handle(RequestData request, UserService service)
            throws SQLException {
        String id = request.parameter("id");
        service.searchUnsafe(id);
    }

    void handleSafely(RequestData request, UserService service)
            throws SQLException {
        String id = request.parameter("id");
        service.searchSafe(id);
    }
}
```

Đây là **fixture khái niệm**: `RequestData.parameter` đại diện source không tin cậy và được khai báo bằng interface để không gán sẵn một giá trị trả về. Một harness taint thực tế vẫn phải gắn source theo **model/test input**; analyzer không tự biết mọi method tên `parameter` đều là source.

Đường dương:

```text
RequestData.parameter("id")       [SOURCE]
          |
          v
SqlController.handle
          |
          v
UserService.searchUnsafe
          |
          v
SqlRepository.unsafeLookup
          |
          v
String concatenation
          |
          v
Statement.executeQuery(sql)       [SINK]
```

Đường âm có cùng source nhưng sink dùng `PreparedStatement` và bind tham số. Rule cần hiểu **khác biệt ở điểm sink**, không chỉ phát cảnh báo vì có một `String` không tin cậy được truyền vào repository.

## 6. Viết oracle: finding nào phải có, finding nào không được có?

**Oracle** là quy tắc xác định kết quả mong đợi của fixture.

Một oracle yếu:

```text
expected_findings = 1
```

Một oracle tốt hơn:

```text
rule_id: JAVA.SQL.DYNAMIC_QUERY
cases:
  - method: SqlRepository.unsafeLookup
    expected: PRESENT
    sink: Statement.executeQuery(String)
    source: RequestData.parameter

  - method: SqlRepository.safeLookup
    expected: ABSENT
    reason: PreparedStatement parameter binding
```

Không nên chỉ kiểm tổng số finding: một bug bị bỏ sót và một cảnh báo dư có thể triệt tiêu nhau về số lượng.

### Match finding bằng nhiều trường

Ưu tiên so sánh:

- Rule ID hoặc rule family.
- Repository-relative path.
- Method/symbol.
- Sink/receiver hoặc biểu thức liên quan.
- Source và flow path khi rule hỗ trợ.
- Trạng thái suppression/baseline nếu có.

Line number có thể thay đổi khi thêm comment hoặc refactor. Nếu dùng marker/fingerprint, cần hiểu tính ổn định và cách ánh xạ qua thay đổi source.

### Trạng thái test phải phân biệt

| Trạng thái | Diễn giải |
|---|---|
| **PASS** | Analyzer hoàn tất và finding đúng oracle |
| **FAIL** | Finding thiếu, dư hoặc sai vị trí/rule |
| **INCOMPLETE** | Thiếu file, timeout, thiếu dependency hoặc capture không đủ |
| **SKIPPED** | Không chạy do policy/test selection |
| **UNKNOWN** | Không thể xác định kết quả chắc chắn |

Không được xem `INCOMPLETE`, `SKIPPED` hoặc `UNKNOWN` là PASS cho fixture expected-absent.

## 7. Ba lớp kiểm thử một rule

Một rule nên có nhiều lớp test vì mỗi lớp kiểm một loại lỗi khác nhau.

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| **Unit test của query/checker** | Predicate hoặc transfer function cục bộ | Source matcher nhận đúng method |
| **Integration fixture test** | Rule chạy trên mã Java thật và tìm được flow | Request → service → repository → JDBC |
| **End-to-end test** | Capture, build, config, report và gate hoạt động | CI chạy đúng profile, artifact đầy đủ |

### Unit test không đủ để chứng minh global flow

Một unit test source matcher có thể chứng minh:

```text
RequestData.parameter matches configured source.
```

Nhưng chưa chứng minh taint được truyền qua:

```text
controller -> service -> repository -> SQL sink.
```

Integration fixture cần có **nhiều phương thức và nhiều class** để kiểm tra đường liên phương thức thật.

### End-to-end test phải kiểm tra scanner có chạy

Nếu rule bị tắt, một suite chỉ có expected-absent fixture vẫn có thể PASS. Vì vậy phải có positive control expected-present, kiểm tra:

- Rule được bật.
- Fixture thuộc scan scope.
- Build/capture hoàn tất.
- Report được tạo và parse thành công.
- Không có suppression/baseline che mất finding kiểm thử.

## 8. Hồi quy false positive và false negative

Hai loại sai lệch cần được kiểm song song:

| Ground truth | Analyzer | Phân loại | Kỳ vọng regression |
|---|---|---|---|
| Vi phạm thật | Có finding | True positive | **Giữ finding** |
| An toàn | Có finding | False positive | **Loại finding** |
| Vi phạm thật | Không finding | False negative | **Phải phát finding** |
| An toàn | Không finding | True negative | **Tiếp tục không finding** |

Ví dụ cặp SQL:

- `unsafeLookup`: positive fixture, phải phát `JAVA.SQL.DYNAMIC_QUERY`.
- `safeLookup`: negative fixture, không phát finding cùng rule.

Nếu sửa FP bằng cách tắt rule, positive fixture sẽ thất bại. Nếu sửa FN bằng cách cảnh báo mọi lời gọi JDBC, negative fixture sẽ thất bại.

### Không gán nhãn FP chỉ vì test không crash

Một đường source-to-sink có thể là vi phạm theo rule dù chưa có payload runtime. Ngược lại, một abstract path có thể là đường giả do mất tương quan. Ground truth phải dựa vào **định nghĩa rule, ngữ nghĩa Java, đầu vào và mô hình**, không chỉ số lần chạy thử.

## 9. Mutation testing: chứng minh bộ test có thể bắt rule bị làm hỏng

**Mutation testing** cố ý tạo thay đổi nhỏ để xác minh regression suite có phát hiện sự suy giảm.

Với SQL taint rule, các mutant có thể là:

| Mutation | Hậu quả cần kiểm tra | Test phải phát hiện |
|---|---|---|
| Bỏ source matcher | Không còn request source | Positive fixture FAIL |
| Bỏ sink matcher | Không còn JDBC sink | Positive fixture FAIL |
| Chặn propagation qua method call | Mất đường liên phương thức | Positive multi-method fixture FAIL |
| Đánh dấu mọi `String` là tainted | Cảnh báo quá rộng | Negative fixture FAIL |
| Coi `trim()` là sanitizer | Đường nguy hiểm bị bỏ | Positive fixture sau `trim()` FAIL |
| Bỏ hiểu bind parameter | Báo trên `PreparedStatement` an toàn | Negative fixture FAIL |
| Tắt rule | Không có finding nào | Positive control FAIL |

Đây là **mutant logic**, không phải yêu cầu sửa trực tiếp sản phẩm để tạo lỗi.

### Mutation score có giới hạn

\[
Mutation\ Score =
\frac{\text{mutants bị test phát hiện}}
{\text{mutants hợp lệ được chạy}}
\times 100\%.
\]

Chỉ tính mutant hợp lệ đã chạy; mutant không compile hoặc không thay đổi hành vi cần được phân loại riêng. Mutation score cao **không chứng minh rule sound/complete**, nhưng cho biết bộ test có khả năng phát hiện một số dạng hỏng thường gặp.

## 10. Metamorphic testing: thay đổi mã nhưng dự đoán được kết quả

Khi khó biết oracle cho mọi chương trình, **metamorphic testing** kiểm tra quan hệ giữa các lần chạy trên những biến thể có ý nghĩa.

Ví dụ:

| Biến đổi | Kỳ vọng với SQL taint rule | Điều kiện |
|---|---|---|
| Đổi tên biến cục bộ | Finding giữ nguyên | Không dùng reflection dựa tên |
| Thêm comment/format | Finding giữ nguyên | Không đổi source/semantic |
| Trích xuất đoạn nối chuỗi vào helper | Finding vẫn được tìm qua helper | Global flow bật và helper được phân tích |
| Thay `Statement` bằng `PreparedStatement` và bind | Finding SQL syntax biến mất | Placeholder và binding đúng |
| Thêm `trim()` trước nối SQL | Finding vẫn còn | `trim()` không phải sanitizer SQL |
| Đổi request source thành hằng số tin cậy | Taint path không còn | Hằng số thực sự không phụ thuộc input |

### Ví dụ biến hình qua helper

Trước:

```java
String sql = "SELECT * FROM users WHERE id = '" + input + "'";
statement.executeQuery(sql);
```

Sau:

```java
String sql = buildQuery(input);
statement.executeQuery(sql);

static String buildQuery(String input) {
    return "SELECT * FROM users WHERE id = '" + input + "'";
}
```

Một rule chỉ tìm phép nối chuỗi trong cùng method có thể bỏ sót biến thể sau. Nếu hợp đồng yêu cầu phát hiện liên phương thức, **finding phải giữ lại** sau phép refactor.

### Tránh metamorphic relation sai

Không phải mọi refactor đều bảo toàn ngữ nghĩa:

- Chuyển thứ tự lời gọi có side effect.
- Thay `StringBuilder`/builder API không tương đương về mọi trường hợp.
- Thêm validation nhưng không ràng buộc đúng ngữ cảnh.
- Đổi dynamic dispatch hoặc visibility.
- Chuyển source sang field có concurrency.

Mỗi phép biến đổi phải được chứng minh hoặc kiểm tra độc lập là **giữ nguyên thuộc tính cần đo**.

## 11. Thiết kế benchmark: đo chi phí nào?

Chi phí của một rule không chỉ là “lệnh chạy mất bao nhiêu giây”.

| Chỉ số | Ý nghĩa | Vì sao cần |
|---|---|---|
| **Wall-clock time** | Thời gian từ đầu đến cuối | Tác động trực tiếp đến developer/CI |
| **CPU time/utilization** | Mức sử dụng CPU | Phân biệt compute-bound với I/O/wait |
| **Peak memory/RSS** | Bộ nhớ đỉnh | Nguy cơ OOM hoặc ảnh hưởng runner |
| **Database/IR size** | Kích thước dữ liệu trung gian | Chi phí capture/extraction |
| **Number of procedures/files** | Khối lượng đã phân tích | Đối chiếu coverage giữa run |
| **State/path/edge counts** | Quy mô không gian phân tích nếu tool cung cấp | Nhận biết bùng nổ trạng thái |
| **Finding count** | Số kết quả thô | Theo dõi thay đổi, không đại diện trực tiếp chi phí |
| **Cache hit/miss** | Tỷ lệ tái sử dụng | Tách cold và warm run |
| **Timeout/incomplete rate** | Phần phân tích không hoàn tất | Không che chi phí bằng kết quả thiếu |

Một rule có thể nhanh hơn vì **bỏ qua một module**, vì vậy benchmark phải ghi cả **khối lượng đã xử lý và completion status**.

## 12. Tách chi phí build/capture, analysis và reporting

Một lần chạy thường gồm nhiều giai đoạn:

```text
Checkout + dependency resolution
              |
              v
         Java build
              |
              v
      Extract/capture database
              |
              v
        Rule/query analysis
              |
              v
     Report formatting/export
              |
              v
         CI gate evaluation
```

Nếu chỉ đo tổng thời gian, khó biết bottleneck nằm ở đâu.

### Đo theo giai đoạn

| Giai đoạn | Biến số có thể chi phối | Cách so sánh |
|---|---|---|
| Dependency/build | Network, cache, compiler, annotation processor | Pin dependency và tách clean/incremental |
| Capture/extraction | Số file, AST/bytecode, generated code | Cùng commit, cùng JDK và build mode |
| Rule/query | Độ phức tạp query, call graph, global flow | Cùng database, chỉ thay rule revision |
| Report/export | Số findings, trace length, format | Cùng tập kết quả |
| Gate | Baseline, suppression, exception registry | Thường nhỏ, nhưng cần đo nếu policy phức tạp |

**Không quy toàn bộ build time cho một rule** nếu chưa tách thời gian capture/build và thời gian query/checker.

## 13. Tạo dataset benchmark đại diện

Benchmark tốt cần nhiều quy mô và nhiều hình dạng chương trình.

| Dataset | Mục đích |
|---|---|
| **Micro fixtures** | Đo nhanh một source/sink hoặc một pattern nhỏ |
| **Interprocedural fixture** | Đo đường qua nhiều method/module |
| **Framework-heavy sample** | Kiểm tra model cho Spring/JDBC/ORM hoặc framework tương ứng |
| **Large module** | Đo scale theo số file/class/procedure |
| **Legacy code** | Kiểm tra độ bền trên code nhiều pattern cũ |
| **Generated code sample** | Đo tác động include/exclude và volume |
| **Negative-heavy sample** | Đánh giá chi phí khi nhiều candidate nhưng ít finding thật |
| **Positive-heavy sample** | Kiểm tra report/path generation khi nhiều finding |

### Dataset cần được pin

Ghi:

- Commit SHA và dirty state.
- JDK/compiler flags.
- Dependency lock và resolved classpath.
- Generated source/artifact.
- Tool/engine/rule revision.
- Scope, exclusions, entry points.
- Số file/procedure/class thực sự được xử lý.

Không so một benchmark warm cache trên máy A với clean build trên runner B rồi kết luận rule nhanh hơn.

## 14. Cold run, warm run và cache

**Cold run** đo khi cache cần được xây dựng hoặc chưa có dữ liệu tái sử dụng. **Warm run** đo khi cache đã có.

Hai loại có giá trị khác nhau:

| Loại run | Dùng để đánh giá | Rủi ro |
|---|---|---|
| Cold/clean | Chi phí đầy đủ khi khởi tạo, CI ephemeral | Biến động do dependency/network |
| Warm/incremental | Trải nghiệm chạy lại thường xuyên | Cache cũ hoặc invalidation sai |

### Quy trình đo tham khảo

1. Dùng cùng runner/image, CPU/memory quota và dataset.
2. Chạy một lượt warm-up nếu cần để loại ảnh hưởng khởi tạo runtime.
3. Đo **nhiều lần**, không dựa vào một con số đơn.
4. Ghi median và P95 khi số lần chạy đủ; lưu min/max để nhận ra outlier.
5. Chạy riêng cold và warm, không trộn vào một phân phối.
6. Xác nhận số procedure/file/finding và trạng thái completion không thay đổi bất thường.
7. Lưu raw measurements và revision tạo benchmark.

Nếu runner chia sẻ tài nguyên, độ nhiễu có thể cao. Khi chênh lệch nhỏ, cần **lặp lại có kiểm soát** trước khi kết luận regression.

## 15. Ước lượng độ phức tạp và nguyên nhân tăng chi phí

Không phải lúc nào có thể gán một Big-O đơn giản cho toàn bộ analyzer. Tuy vậy, có thể nhận diện yếu tố tăng chi phí:

- **Số node/edge CFG** tăng theo kích thước chương trình.
- **Số call edges** tăng khi call graph quá rộng.
- **Context sensitivity** tạo nhiều trạng thái cho cùng một method.
- **Path sensitivity** giữ nhiều nhánh riêng và có thể tăng tổ hợp.
- **Alias/heap precision** tạo nhiều quan hệ đối tượng cần theo dõi.
- **Global data flow** phải nối qua nhiều thủ tục và thư viện.
- **Path explanation** có thể tốn thêm thời gian dựng trace sau khi đã tìm thấy kết quả.
- **Solver queries** có thể tăng mạnh khi ràng buộc phức tạp.

### Ví dụ bùng nổ đường đi

Một phương thức có nhiều nhánh độc lập:

```java
static int choose(
        boolean a, boolean b, boolean c, boolean d) {
    int value = 0;
    if (a) value += 1;
    if (b) value += 2;
    if (c) value += 4;
    if (d) value += 8;
    return value;
}
```

Với bốn boolean, có tối đa `2^4=16` tổ hợp đầu vào. Nếu có nhiều nhánh và vòng lặp lồng nhau, số đường có thể tăng rất nhanh. Một analyzer thường dùng abstraction, join, widening, giới hạn context hoặc solver budget để quản lý chi phí.

**Giảm chi phí bằng cách cắt nhánh** có thể ảnh hưởng khả năng phát hiện. Vì vậy mọi giới hạn depth/state/timeout phải được ghi trong kết quả và tài liệu rule.

## 16. Benchmark chi phí của một rule, không chỉ cả sản phẩm

Để đo chi phí riêng của rule, cần giữ cố định các yếu tố còn lại:

```text
Run A: baseline rule set without R
Run B: same tool/database/config plus rule R

Compare:
  wall time
  CPU time
  peak memory
  query/checker time (if available)
  files/procedures processed
  raw findings and path count
  completion status
```

Phép so này là **ước lượng chi phí tăng thêm của R**, nhưng cần lưu ý:

- Engine có thể chia sẻ cache hoặc index giữa các rule.
- Thứ tự query có thể ảnh hưởng cache và bộ nhớ.
- Rule có thể làm phát sinh thêm trace/reporting.
- Các rule khác có thể tương tác hoặc dùng chung model.

Nếu tool hỗ trợ **per-query/per-checker timing**, ưu tiên số đo đó. Nếu không, có thể dùng A/B run lặp lại và ghi rõ đây là **marginal estimate**, không phải thời gian tuyệt đối chính xác của một rule.

### Benchmark nhiều rule

Với tập rule `R1`, `R2`, `R3`, có thể đo:

| Run | Rule set | Mục tiêu |
|---|---|---|
| A | R1 | Chi phí riêng ước lượng của R1 |
| B | R2 | Chi phí riêng ước lượng của R2 |
| C | R1 + R2 | Tương tác/cache giữa hai rule |
| D | R1 + R2 + R3 | Chi phí profile gần production |

Không cộng máy móc `time(R1)+time(R2)` để suy ra `time(R1+R2)`: engine có thể chia sẻ chi phí hoặc tạo tương tác.

## 17. Ngưỡng hồi quy hiệu năng

Một benchmark nên có ngưỡng đủ nhạy nhưng không quá dễ fail vì nhiễu.

Ví dụ chính sách nội bộ:

```text
Benchmark profile: java-security-core
Runner: pinned CI image, 4 CPU, 8 GB memory
Dataset: commit D1, dependency lock L1

Compare median of 5 cold runs:
  wall time regression > 15% -> investigate
  peak RSS increase > 20% -> investigate
  completion changed to INCOMPLETE -> fail
  positive fixture lost -> fail
  negative fixture gained unexpected finding -> fail/review
```

**Các ngưỡng 15% và 20% chỉ là ví dụ**, không phải chuẩn chung. Tổ chức phải xác định theo baseline, độ nhiễu và ngân sách CI của mình.

### Cách chọn ngưỡng

- Đo độ biến động tự nhiên của runner.
- Dùng median/P95 thay vì một run đơn.
- Phân biệt **cảnh báo hiệu năng** với **blocker correctness**.
- Đặt hard fail cho timeout/incomplete mới hoặc mất positive fixture.
- Điều tra memory growth có xu hướng tăng qua nhiều revision.
- Ghi lý do khi thay benchmark threshold.

Không nên cho phép một rule “nhanh hơn 50%” được merge nếu nó nhanh hơn vì **bỏ qua phần lớn module** hoặc mất source/sink model.

## 18. Đánh đổi precision, recall, chi phí và khả năng giải thích

Một rule có bốn trục quan trọng:

| Trục | Khi tăng thường được gì? | Chi phí/rủi ro |
|---|---|---|
| **Precision** | Ít cảnh báo dư hơn | Có thể phải dùng model/context phức tạp |
| **Recall** | Bắt được nhiều vi phạm thật hơn | Có thể tăng FP hoặc chi phí |
| **Performance** | Phản hồi nhanh, phù hợp CI | Giới hạn scope/depth có thể bỏ sót |
| **Explainability** | Developer hiểu và sửa dễ hơn | Dựng path/trace có thể tốn tài nguyên |

Không có một điểm tối ưu duy nhất cho mọi rule. Rule chặn release của security-critical flow có thể chấp nhận chi phí lớn hơn rule style đơn giản. Rule IDE cần phản hồi nhanh có thể dùng **local analysis** và hiển thị rõ rằng kết quả chưa bao phủ toàn chương trình.

### Tránh tối ưu sai mục tiêu

- Hạ precision bằng cách báo mọi string có thể làm người phát triển bỏ qua cảnh báo.
- Hạ recall bằng cách bỏ các wrapper hoặc giới hạn call depth quá thấp.
- Hạ explainability bằng cách chỉ in vị trí sink, không có source/path.
- Tăng chi phí bằng cách phân tích toàn repository mỗi lần gõ phím trong IDE.

Mỗi lựa chọn nên được ghi trong **rule profile và assumptions**.

## 19. Tài liệu hóa giả định: điều gì được coi là đúng?

Một rule chỉ có ý nghĩa trong một **mô hình chương trình và môi trường cụ thể**. Tài liệu phải nêu giả định để người đọc biết khi nào có thể tin và khi nào cần bổ sung kiểm tra.

Các nhóm giả định:

1. **Trust boundary:** dữ liệu nào được xem là untrusted/trusted?
2. **API model:** source, sink, sanitizer, resource factory/closer nào được nhận diện?
3. **Library model:** phiên bản thư viện, JDK và method summary nào được dùng?
4. **Call graph:** entry point, dynamic dispatch, reflection, dependency injection có được bao phủ?
5. **Heap/alias:** field, collection, array, object identity được mô hình ở mức nào?
6. **Control flow:** exception, `finally`, callback, lambda, async và thread được hỗ trợ tới đâu?
7. **Language/bytecode:** Java version, compiler, generated code, unsupported syntax?
8. **Environment:** feature flags, configuration, database schema, deployment variables có được biết không?
9. **Scope:** module, source roots, test code, generated code, exclusions?
10. **Budget:** timeout, memory, context/path depth, solver limits?

### Tài liệu assumptions không phải disclaimer chung chung

Một dòng kiểu “công cụ có thể bỏ sót một số lỗi” không giúp developer. Cần nêu **cụ thể loại nào**:

```text
Assumption:
  Only configured HTTP request APIs are treated as sources.

Consequence:
  Data from a custom message consumer is not tainted unless
  that consumer is modeled.

Validation:
  A positive fixture covers the custom consumer model.

Limit:
  Reflection-based source registration is not included.
```

Đây là mô tả có thể hành động: người dùng biết khi nào cần thêm model và fixture.

## 20. Rule card: ví dụ tài liệu hóa đầy đủ

Một rule card cho SQL flow có thể là:

```markdown
# JAVA.SQL.DYNAMIC_QUERY

**Purpose**
Detect untrusted data that can influence SQL syntax at configured JDBC sinks.

**Sources**
- Configured servlet request parameters.
- Configured message payload accessors.

**Propagation**
- Local assignments and string concatenation.
- Method arguments and return values.
- Configured builder/wrapper methods.

**Sinks**
- Statement.executeQuery(String).
- Statement.executeUpdate(String).
- Explicitly modeled repository wrappers.

**Safe handling**
- Parameter values bound to PreparedStatement placeholders.
- Only for the modeled parameter position and supported driver/API.

**Expected positives**
- Raw request input concatenated into SQL syntax.
- Input passed through a helper before concatenation.

**Expected negatives**
- Constant SQL.
- Input bound to a placeholder without later string concatenation.

**Assumptions**
- Configured source APIs represent untrusted input.
- JDBC methods and wrappers match the resolved dependency.
- Reflection-generated query paths may be outside the model.

**Known limitations**
- Does not assess authorization or tenant isolation.
- Does not prove exploitability in a deployed environment.
- Custom ORM/native query APIs require additional models.

**Performance**
- Benchmark dataset and revision: recorded separately.
- Expected runtime/RSS budget: defined by CI profile.

**Ownership**
- Rule owner, review date, query revision and test suite revision.
```

Đây là **mẫu tài liệu**, không phải cam kết về coverage của một rule có sẵn. Các API/nguồn/sink thực tế phải được xác nhận trên sản phẩm và framework cụ thể.

## 21. Ví dụ Java: assumptions về wrapper và trust boundary

Một wrapper nội bộ:

```java
final class InputGateway {
    String readExternalId(java.util.Map<String, String> values) {
        return values.get("externalId");
    }
}

final class QueryBuilder {
    static String build(String id) {
        return "SELECT * FROM users WHERE id = '" + id + "'";
    }
}

final class GatewayService {
    void search(
            java.util.Map<String, String> values,
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = new InputGateway().readExternalId(values);
        String sql = QueryBuilder.build(id);
        statement.executeQuery(sql);
    }
}
```

Một rule có thể bỏ sót nếu:

- `InputGateway.readExternalId` không được khai báo source.
- `QueryBuilder.build` không được theo dõi liên phương thức.
- `Statement.executeQuery` không nằm trong sink model.
- Module chứa wrapper bị exclude.

Tài liệu rule nên nói **wrapper nào đã được model** và test phải giữ đường dương này. Không thể suy rằng “mọi method trả `String` từ `Map` đều là HTTP source”; map có thể chứa dữ liệu tin cậy nội bộ.

## 22. Kiểm thử giả định bằng positive/negative fixtures

Với wrapper ở phần 21, tạo cặp:

```java
final class WrapperFixtures {
    void positive(
            java.util.Map<String, String> values,
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = new InputGateway().readExternalId(values);
        statement.executeQuery(QueryBuilder.build(id));
        // EXPECT-WARN nếu values được cấu hình là untrusted source.
    }

    void negative(
            java.sql.Statement statement)
            throws java.sql.SQLException {
        String id = "fixed";
        statement.executeQuery(QueryBuilder.build(id));
        // EXPECT-NO-WARN: hằng số không phụ thuộc nguồn không tin cậy.
    }
}
```

**Cần cẩn thận:** `Map` ở đây không tự chứng minh dữ liệu đến từ HTTP. Positive fixture chỉ có ground truth khi harness/caller/model xác định `values` chứa dữ liệu không tin cậy. Nếu không, expected-present là giả định sai.

### Assumption test matrix

| Giả định | Positive control | Negative control |
|---|---|---|
| Request accessor là source | Request input tới sink | Hằng số tới sink |
| Wrapper trả về giữ taint | Input qua `readExternalId` | Giá trị cố định |
| Builder nối vào SQL | `QueryBuilder.build(input)` | SQL constant |
| JDBC method là sink | `Statement.executeQuery(sql)` | Không có SQL execution |
| PreparedStatement binding là safe | Raw concat vào Statement | Bind value vào placeholder |

Khi thêm một model, hãy thêm **ít nhất một fixture chứng minh model hoạt động** và một fixture ngăn model quá rộng.

## 23. Đo chi phí khi thêm một source/sink model

Một model mới có thể làm rule bắt thêm lỗi nhưng cũng làm tăng số đường phân tích.

Ví dụ thêm source cho custom message consumer:

```text
Before:
  sources = servlet request only
  flow paths = 120
  analysis time = 34 s

After:
  sources = servlet request + message consumer
  flow paths = 940
  analysis time = 61 s
```

Các số trên **chỉ minh họa**. Việc tăng đường từ 120 lên 940 có thể là:

- Phát hiện nhiều luồng thật mới.
- Model source quá rộng, gán taint cho dữ liệu tin cậy.
- Thêm nhiều đường trung gian cần solver/path reconstruction.
- Tăng độ bao phủ module hoặc dependency cùng lúc.

Không nên kết luận source model “quá rộng” chỉ vì chi phí tăng; phải xem positive/negative fixture và triage mẫu finding.

### Cách đánh giá

1. Chạy trước/sau trên **cùng database/source snapshot** nếu có thể.
2. Chỉ thay model đang xét, giữ nguyên query engine và scope.
3. Ghi số source nodes, path candidates, final findings nếu tool cung cấp.
4. Đo wall time, CPU, RSS, timeout và completion.
5. Triage mẫu finding mới để xác định coverage hay noise.
6. Lưu revision và benchmark để lần sau so sánh.

## 24. Tối ưu rule mà không làm mất ý nghĩa

Một số hướng tối ưu:

- Giới hạn source/sink bằng **qualified type và signature** thay vì tên method chung.
- Dùng local flow trước để loại các candidate không thể liên quan.
- Tránh truy vấn lặp lại cùng relation trong QL/checker.
- Tận dụng index/cache và method summary nếu semantics vẫn được bảo toàn.
- Tránh tạo quá nhiều context không cần thiết.
- Chỉ dựng path explanation đầy đủ cho finding được chọn nếu tool hỗ trợ chế độ phù hợp.
- Loại generated/test code theo scope được tài liệu hóa, không âm thầm exclude production source.
- Chia benchmark theo module để nhận ra hotspot.

### Mỗi tối ưu phải có test chống mất phát hiện

| Tối ưu | Regression bắt buộc |
|---|---|
| Hạn chế source matcher | Source hợp lệ vẫn match; source ngoài scope không match |
| Rút ngắn call depth | Positive fixture ở độ sâu được hỗ trợ vẫn báo |
| Thêm cache | Thay callee/dependency làm invalidation đúng |
| Exclude generated code | Source hand-written liên quan vẫn được quét |
| Rút gọn path query | Source và sink chính xác vẫn có đường |
| Giảm context sensitivity | Alias/dispatch fixture quan trọng vẫn được phân loại đúng |

**Tối ưu không được che timeout bằng cách bỏ qua phần khó mà vẫn báo COMPLETE.**

## 25. Ghi chi phí trong báo cáo benchmark

Một report benchmark nội bộ có thể dùng mẫu:

```text
Rule: JAVA.SQL.DYNAMIC_QUERY
Rule revision: EXAMPLE_RULE_COMMIT
Analyzer: EXAMPLE_ENGINE_VERSION
Query/model pack: EXAMPLE_PACK_REVISION
Dataset: EXAMPLE_DATASET_COMMIT
JDK: EXAMPLE_JDK_BUILD
Runner: EXAMPLE_IMAGE, 4 CPU, 8 GB RAM

Run mode: cold
Iterations: 5
Median wall time: 42.1 s
P95 wall time: 45.8 s
Peak RSS: 1.4 GB
Files analyzed: 820
Procedures analyzed: 12,400
Raw findings: 16
Incomplete: no

Correctness:
  positive fixtures: 8/8 detected
  negative fixtures: 10/10 clean
```

Tất cả số liệu là **ví dụ giả lập**. Khi benchmark thật, phải ghi cách lấy số, số lần lặp, cache state, resource quota và artifact/report có thể truy hồi.

### Tại sao ghi P95?

Median phản ánh run điển hình; P95 cho biết vùng đuôi chậm trong điều kiện đo. Nếu số mẫu quá ít, P95 không ổn định; cần ghi **số lần lặp** và tránh trình bày precision thống kê giả tạo.

## 26. Tích hợp regression và benchmark vào CI

Một pipeline minh họa:

```text
              Pull request
                   |
                   v
          Validate rule spec
                   |
                   v
        Run positive/negative fixtures
                   |
                   v
          Verify scan COMPLETE
                   |
                   v
          Run cost benchmark
                   |
         +---------+----------+
         |                    |
         v                    v
    Correctness PASS      Cost within budget?
         |                    |
         +---------+----------+
                   |
                   v
       Publish report + assumptions
                   |
                   v
       Review / merge / rollback
```

Không phải mọi PR đều cần chạy full benchmark lớn. Có thể:

- **Mỗi PR:** fixture correctness nhanh và benchmark nhỏ.
- **Nightly:** dataset lớn, cold/warm, profiling sâu.
- **Release:** benchmark đầy đủ, xác nhận policy/assumption và report version.

### Ví dụ lệnh minh họa

```bash
# Tên task chỉ là ví dụ do dự án tự cấu hình.
./gradlew --no-daemon ruleFixtures ruleBenchmark
```

Không có task Gradle built-in chuẩn tên `ruleFixtures` hay `ruleBenchmark`. Cần tích hợp đúng runner/query pack/CLI của sản phẩm. Lệnh chỉ minh họa cách tách correctness suite và benchmark task.

### Điều kiện gate

- Fixture expected-present không được mất finding.
- Fixture expected-absent không được nhận finding bất ngờ.
- Scan không được chuyển sang INCOMPLETE mà vẫn PASS.
- Cost không vượt ngưỡng đã thống nhất hoặc phải có review ngoại lệ.
- Assumptions/schema thay đổi phải có cập nhật tài liệu và review.
- Report lưu rule revision, dataset, environment và số liệu thô.

## 27. Tài liệu hóa giới hạn và trạng thái hỗ trợ

Không phải rule nào cũng hỗ trợ mọi Java pattern. Tài liệu nên phân loại:

| Trạng thái | Ý nghĩa | Cách thông báo |
|---|---|---|
| **SUPPORTED** | Có test và model cho trường hợp | Nêu phiên bản/framework được hỗ trợ |
| **PARTIALLY_SUPPORTED** | Có giới hạn cụ thể | Nêu pattern không được bao phủ |
| **UNMODELED** | Chưa có source/sink/summary/model | Không diễn giải absence là an toàn |
| **INCOMPLETE** | Scan không hoàn tất | Cần chạy lại/điều tra |
| **OUT_OF_SCOPE** | Cố ý không kiểm theo policy | Ghi rõ lý do và phạm vi |

Ví dụ:

```text
Framework support:
  Servlet request parameters: SUPPORTED
  Custom message consumer: PARTIALLY_SUPPORTED
  Reflection-loaded plugin sources: UNMODELED

Language/runtime:
  Java 17 source/bytecode: tested
  Generated bytecode from custom compiler: not validated

Concurrency:
  Basic synchronized blocks: modeled by selected checker
  Complex asynchronous callback graph: partial
```

Đây là **mẫu tài liệu minh họa**, không phải tuyên bố hỗ trợ thực tế của CodeQL, Infer hay công cụ nào. Phải kiểm chứng theo phiên bản/pack/checker cụ thể.

### Không biến giới hạn thành cam kết phủ định

Nếu reflection-loaded plugin chưa được model, viết “không hỗ trợ đường source này” thay vì “không có taint path”. Nếu một checker timeout, ghi INCOMPLETE thay vì “rule không tìm thấy lỗi”.

## 28. Versioning và review khi thay rule

Một thay đổi rule cần theo dõi ít nhất:

- Rule ID và revision.
- Mô tả property/source/sink.
- Query/checker implementation.
- Positive/negative/boundary fixture revisions.
- Benchmark dataset và kết quả.
- Assumptions/known limitations.
- Tool/engine/query pack compatibility.
- Owner và ngày review.

### Những thay đổi phải tăng revision có ý nghĩa

| Thay đổi | Tại sao cần version/change note |
|---|---|
| Thêm source hoặc sink | Tập finding có thể mở rộng |
| Thay sanitizer model | FP/FN có thể đổi |
| Thay call depth/context | Coverage và chi phí thay |
| Đổi severity/message | Hành vi gate và cách hiểu developer thay |
| Thay scope/exclusions | Một số code không còn được kiểm |
| Tối ưu query/summary | Có thể đổi cả kết quả lẫn performance |
| Thay Java/JDK support | Ngữ nghĩa và capture thay |

Không nhất thiết mọi chỉnh sửa comment đều cần major version, nhưng **một thay đổi semantics phải có dấu vết** để report cũ còn giải thích được.

## 29. Bài tập tự kiểm tra

Với mỗi tình huống, hãy nêu **regression fixture**, **số đo cần thu** và **giả định cần tài liệu hóa**. Nếu chưa đủ dữ kiện, ghi rõ phần cần xác minh.

### Bài A — Chỉ có positive fixture

Rule SQL có 10 fixture nối chuỗi gây injection, tất cả đều được báo. Có đủ để kết luận rule tốt không?

### Bài B — Rule tắt vẫn PASS

Regression suite chỉ chứa ca an toàn expected-absent. Một PR tắt toàn bộ rule và suite xanh. Cần thêm test gì?

### Bài C — `trim()` bị coi là sanitizer

Sau khi thêm `input.trim()`, SQL taint finding biến mất. Đây có phải cải thiện hợp lệ không? Nêu fixture cần giữ.

### Bài D — Đường qua helper

Input được truyền qua `Controller -> Service -> QueryBuilder -> Statement.executeQuery`. Unit test source matcher PASS nhưng integration fixture không báo. Phần nào cần kiểm?

### Bài E — PreparedStatement

Rule cảnh báo cả `Statement.executeQuery(sql)` với nối chuỗi và `PreparedStatement.setString(1, input)` với placeholder. Negative fixture nào chứng minh false positive?

### Bài F — Cost tăng sau thêm source

Thêm một source mới khiến thời gian tăng 70%. Có thể lập tức bỏ source đó không? Cần số liệu nào để quyết định?

### Bài G — Một run benchmark

Rule mất 25 giây ở lần chạy đầu, 8 giây ở lần chạy sau. Có thể ghi chi phí rule là 8 giây không? Cần phân biệt gì?

### Bài H — Chỉ đo tổng build time

Một PR làm CI tăng 40 giây. Làm sao xác định do compiler, extraction, query hay report?

### Bài I — Tối ưu call depth

Giảm max call depth làm rule chạy nhanh hơn nhưng mất finding qua 8 phương thức. Đây là cải thiện hiệu năng hợp lệ không?

### Bài J — Mutation testing

Bỏ sink matcher mà tất cả regression test vẫn PASS. Điều này cho biết điều gì về bộ test?

### Bài K — Metamorphic testing

Trích xuất phép nối chuỗi vào helper nhưng semantics không đổi. Rule global-flow nên giữ hành vi nào?

### Bài L — Assumption source

Tài liệu nói mọi `Map.get()` là untrusted source. Vì sao giả định này có thể tạo nhiều FP?

### Bài M — Reflection

Một source chỉ được đăng ký qua reflection chưa nằm trong model. Report không có flow. Cần mô tả trạng thái nào?

### Bài N — Benchmark dataset

Hai run dùng cùng source commit nhưng dependency/JDK khác nhau. Có thể dùng trực tiếp để kết luận performance regression của rule không?

### Bài O — P95 với ít mẫu

Chỉ có hai lần chạy mà báo P95 đến hai chữ số thập phân. Có nên xem đây là một ngưỡng thống kê ổn định không?

### Bài P — Số finding tăng

Thêm source model làm finding tăng từ 12 lên 50. Điều gì cần kiểm trước khi gọi đó là tăng FP?

### Bài Q — Rule card

Hãy liệt kê ít nhất sáu mục cần có trong tài liệu rule để người dùng hiểu phạm vi và giới hạn.

### Bài R — CI timeout

Benchmark task timeout nhưng job wrapper vẫn trả exit code 0. Regression suite có được PASS không?

### Bài S — Precision/recall

Một rule giảm FP bằng cách chỉ báo khi mọi đường đều vi phạm. Điều gì có thể xảy ra với lỗi chỉ xuất hiện trên một nhánh?

### Bài T — Versioning

Một PR thay đổi source model nhưng giữ nguyên rule revision và không cập nhật fixture. Rủi ro khi đọc report lịch sử là gì?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Chưa đủ.** Thiếu negative/boundary fixtures; rule có thể báo mọi chuỗi và tạo FP. |
| **B** | Thêm positive control expected-present, kiểm rule enabled, scope và scan COMPLETE. |
| **C** | **Không.** `trim()` không làm an toàn SQL syntax. Giữ fixture input → `trim()` → concatenation → sink, kỳ vọng vẫn có finding. |
| **D** | Kiểm propagation liên phương thức, actual/formal arguments, return, builder summary, call graph, source/sink model và module scope. |
| **E** | Fixture query có placeholder `?`, bind input bằng `setString`, gọi `executeQuery()` không truyền SQL text; kỳ vọng absent cho rule SQL syntax. |
| **F** | Không quyết định chỉ bằng phần trăm. Đo source/path count, raw findings, FP mẫu, wall/CPU/RSS, coverage mới và budget; cân bằng lợi ích với chi phí. |
| **G** | **Không.** Có thể là cold vs warm/cache. Đo riêng cold/warm nhiều lần, ghi median/P95 và cache state. |
| **H** | Tách timing build, extraction/capture, query/checker, report và gate; dùng per-stage/per-query timing nếu có. |
| **I** | **Không tự động.** Mất finding là regression correctness; cần tài liệu hóa giới hạn hoặc tối ưu khác, không báo COMPLETE như cũ nếu coverage giảm. |
| **J** | Bộ test không bảo vệ sink detection; thêm positive fixture và mutation test bỏ sink matcher phải FAIL. |
| **K** | Finding phải vẫn xuất hiện qua helper nếu hợp đồng yêu cầu global/interprocedural flow. |
| **L** | `Map` có thể chứa dữ liệu nội bộ tin cậy; gán mọi giá trị tainted làm lan nhãn quá rộng và tăng FP. Chỉ model source ở trust boundary cụ thể. |
| **M** | **UNMODELED/PARTIALLY_SUPPORTED**, không diễn giải absence thành bằng chứng an toàn; cần thêm model/fixture nếu thuộc scope. |
| **N** | **Không nên so trực tiếp.** Pin JDK/dependency hoặc chạy ma trận riêng để tách thay đổi môi trường khỏi rule. |
| **O** | **Không.** Hai mẫu quá ít, P95 không ổn định; cần nhiều lần lặp và mô tả phương pháp. |
| **P** | Kiểm source model có quá rộng không, scope có mở rộng không, raw flow path và positive/negative fixture; triage mẫu finding mới. |
| **Q** | Property/intent, rule ID, source, sink, propagation/sanitizer, scope, positive/negative examples, assumptions, limitations, cost, owner/version. |
| **R** | **Không.** Timeout là INCOMPLETE/FAIL; wrapper phải truyền đúng exit status và kiểm completion. |
| **S** | Rule chỉ phát khi mọi đường vi phạm có thể bỏ sót lỗi chỉ xảy ra ở một nhánh; recall có thể giảm. |
| **T** | Report lịch sử không xác định được semantics model đã dùng; khó giải thích vì sao finding xuất hiện/mất. Cần revision/digest và change note. |

## 30. Checklist trước khi merge một thay đổi rule

### Correctness

1. Rule có property và scope rõ chưa?
2. Source/sink/sanitizer có đúng API và ngữ cảnh không?
3. Có positive, negative và boundary fixtures không?
4. Có fixture liên phương thức, alias hoặc dynamic dispatch khi cần không?
5. Oracle so rule/method/path chứ không chỉ tổng số?
6. Mutation test có phát hiện được việc tắt rule/bỏ source/sink không?
7. Scan incomplete có bị phân biệt khỏi PASS không?

### Performance

8. Dataset và môi trường benchmark có được pin không?
9. Đã đo wall time, CPU, RSS và các giai đoạn riêng?
10. Cold/warm runs được tách chưa?
11. Có nhiều lần lặp và thống kê phù hợp không?
12. Số file/procedure/path đã xử lý có tương đương giữa các run?
13. Ngưỡng regression có căn cứ từ nhiễu và CI budget?
14. Tối ưu có làm mất finding hoặc giảm scope ngoài ý muốn?

### Assumptions và vận hành

15. Trust boundary, source/sink và library models được ghi rõ?
16. Reflection, framework, generated code, concurrency và Java version có giới hạn nào?
17. Method summaries/dependencies và entry points đã được pin?
18. Rule revision, query/checker revision và benchmark revision có liên kết?
19. Report có mô tả “may”, “confirmed”, “incomplete” đúng mức?
20. Owner và ngày review tài liệu được xác định?

**Ghi nhớ:** Thiết kế luật không chỉ là viết một điều kiện phát hiện. Hãy giữ **fixture dương để chứng minh rule vẫn bắt lỗi thật, fixture âm để bảo vệ code an toàn, benchmark để phát hiện chi phí tăng và rule card để ghi rõ giả định/giới hạn**. Khi thay source/sink, summary, call depth hoặc thuật toán, phải đánh giá đồng thời **kết quả, hiệu năng và độ bao phủ**. Một rule đáng tin là rule mà người khác có thể **kiểm tra lại, đo lại và hiểu chính xác nó đang hứa điều gì**.
