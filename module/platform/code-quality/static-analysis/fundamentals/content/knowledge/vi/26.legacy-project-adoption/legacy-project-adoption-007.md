# Tách thay đổi hàng loạt, bản sửa tự động và thay đổi hành vi

Khi đưa phân tích tĩnh vào một dự án Java đã tồn tại nhiều năm, nhóm thường nhận được hàng trăm hoặc hàng nghìn cảnh báo. Một số có thể sửa bằng thao tác cơ học như định dạng, đổi tên import hoặc thay API đã deprecated; một số khác có thể được IDE hay công cụ migration đề xuất bản sửa; và một số yêu cầu thay đổi cách chương trình xử lý dữ liệu, exception, quyền truy cập hoặc vòng đời tài nguyên. Nếu gom tất cả vào một PR lớn, reviewer khó biết dòng nào chỉ được format, dòng nào do recipe tự động tạo, dòng nào thật sự đổi hành vi. Khi có lỗi production, việc tìm nguyên nhân và revert cũng trở nên khó khăn.

Vì vậy, áp dụng phân tích tĩnh vào legacy project cần **tách thay đổi hàng loạt, bản sửa tự động và thay đổi hành vi** thành những nhóm có mục đích, bằng chứng và cách kiểm tra riêng. Tách đúng giúp reviewer đánh giá nhanh, giữ lịch sử Git có ý nghĩa, giảm merge conflict, khoanh vùng regression và triển khai dần quality gate mà không biến một đợt dọn mã thành cuộc thay đổi không kiểm soát.

Bài học này thuộc chương **Áp dụng dự án cũ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Ta sẽ sử dụng các nguyên lý phân tích tĩnh source/bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng và rule bug/security để xác định **đâu là thay đổi trình bày, đâu là phép biến đổi có thể tự động hóa, đâu là sửa lỗi cần quyết định ngữ nghĩa**, rồi tổ chức chúng thành các bước review, build và CI có thể truy vết.

> **Nguyên tắc:** Một PR nên có một mục tiêu thay đổi rõ ràng và một cách chứng minh phù hợp. Thay đổi hàng loạt, bản sửa tự động và thay đổi hành vi có thể cùng xuất phát từ phân tích tĩnh, nhưng không nên bị coi là cùng một loại rủi ro.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại thay đổi legacy thành **cơ học/trình bày**, **tự động hóa có kiểm soát**, **sửa lỗi ngữ nghĩa** và **thay đổi thiết kế/phạm vi lớn**.
2. Giải thích vì sao một thay đổi có vẻ nhỏ như thêm null guard, đổi API, đóng resource hoặc thay câu SQL có thể đổi hành vi.
3. Lập kế hoạch migration nhiều bước dựa trên baseline, độ tin cậy của rule, phạm vi module và khả năng rollback.
4. Phân biệt **autofix**, **codemod/recipe**, **refactoring**, **bug fix** và **behavior change**.
5. Thiết kế quy trình dry-run, review diff, áp dụng theo batch, kiểm thử và ghi nhận provenance của công cụ.
6. Dùng AST/type-aware transformations khi cần bảo toàn symbol/overload, tránh regex sửa code Java thiếu ngữ cảnh.
7. Tách formatting/import cleanup khỏi semantic fixes để Git diff và review dễ hiểu.
8. Kiểm tra các trường hợp khó như exception behavior, null defaults, resource ownership, SQL parameterization, concurrency và serialization.
9. Xây dựng PR/commit có thể review, cherry-pick, revert và bisect được.
10. Đưa thay đổi vào build/IDE/CI theo từng giai đoạn, giữ nguyên khả năng truy vết finding và xác minh regression.

## 2. Vì sao phải tách các loại thay đổi?

Hãy tưởng tượng một PR có 4.000 dòng thay đổi:

- 2.500 dòng được formatter sắp xếp lại;
- 700 dòng do recipe thay API deprecated;
- 500 dòng thêm guard null;
- 300 dòng thay đổi xử lý exception và resource.

Reviewer nhìn một diff duy nhất sẽ khó xác định:

- Formatter có làm đổi token hay chỉ whitespace?
- Recipe có chọn đúng overload và import không?
- Null guard có biến lỗi thành giá trị mặc định sai nghiệp vụ?
- Resource fix có đổi thứ tự đóng hoặc exception được ném ra?
- Test fail do thay đổi hành vi hay do diff formatting gây snapshot noise?

Nếu tách theo mục tiêu, từng phần có thể được kiểm chứng bằng loại bằng chứng phù hợp. Ví dụ formatting có thể dùng formatter check và xác nhận không đổi token; API migration cần compile/API tests; nullness fix cần test nhánh null và contract; thay đổi transaction/error handling cần integration tests và review nghiệp vụ.

### 2.1. Bốn nhóm thay đổi chính

| Nhóm | Mục tiêu | Ví dụ | Bằng chứng chính |
| --- | --- | --- | --- |
| **Cơ học/hàng loạt** | Chuẩn hóa hình thức hoặc thao tác có tính xác định | Format, import order, line endings | Diff token/AST tương đương, formatter check |
| **Tự động sửa có kiểm soát** | Áp dụng recipe dựa trên rule/API/AST | Đổi deprecated API, thêm annotation, sửa pattern | Recipe/version, preconditions, fixture và test |
| **Sửa lỗi ngữ nghĩa** | Thay đổi để loại bug hoặc lỗ hổng | Guard null đúng contract, parameterized SQL | Regression tests, trace/evidence, review |
| **Thay đổi thiết kế/hành vi rộng** | Điều chỉnh API, kiến trúc hoặc quy trình | Đổi error contract, transaction boundary, ownership | Design review, compatibility/integration tests, rollout |

Các nhóm có thể giao nhau. Một recipe tự động có thể thực hiện một bug fix; nhưng việc **được máy tạo ra** không làm thay đổi đó trở thành an toàn về ngữ nghĩa. Phân loại dựa trên **tác động của kết quả**, không dựa vào việc ai hoặc công cụ nào tạo diff.

### 2.2. Mỗi nhóm cần câu hỏi review khác nhau

- **Cơ học:** Có thay đổi token, symbol binding hoặc bytecode semantics ngoài dự kiến không?
- **Autofix:** Recipe có đúng precondition, chọn đúng API/overload và xử lý hết trường hợp biên không?
- **Bug fix:** Lỗi được chứng minh bằng đường thực thi nào? Bản sửa có bảo toàn contract nghiệp vụ không?
- **Thiết kế/hành vi:** Ai bị ảnh hưởng? Có tương thích ngược, migration plan, rollout và rollback không?

## 3. Tách theo ý nghĩa, không chỉ theo số dòng

Một PR chỉ đổi một dòng có thể có rủi ro cao nếu thay null bằng giá trị mặc định. Một PR đổi 2.000 dòng có thể rủi ro thấp nếu chỉ chuẩn hóa line endings và format theo cấu hình cố định. **Kích thước diff không phải thước đo đầy đủ của rủi ro.**

### 3.1. Ma trận phân loại theo tác động

| Loại biến đổi | Có thể đổi hành vi? | Rủi ro điển hình | Cách kiểm tra |
| --- | --- | --- | --- |
| Whitespace/comment-only | Thường không, nếu đúng là trivia | Sai formatter/parser hoặc làm hỏng generated source | Token/AST comparison, compile |
| Import reorder | Thường không, nhưng có thể ảnh hưởng tên đơn giản khi xung đột | Chọn nhầm type hoặc static member | Compile, symbol resolution |
| Rename local bằng AST-aware refactor | Thường giữ semantics trong phạm vi đúng | Reflection, framework conventions, serialization | Compile, tests, search references |
| Thay API deprecated | Có thể | Contract, exception, nullability, performance | API-specific tests và review |
| Thêm null guard | Có | Default/fallback làm đổi nghiệp vụ | Null contract tests |
| Try-with-resources | Có thể | Exception/suppression order, ownership | Normal/exception path tests |
| SQL parameterization | Mục tiêu giữ semantics nhưng cần kiểm tra | Kiểu dữ liệu, escaping, dynamic identifiers | DB integration tests |
| Đổi transaction/error handling | Có | Consistency, retry, rollback | Integration/contract tests |

### 3.2. Đừng gắn nhãn “mechanical” chỉ vì recipe không hỏi người dùng

Một recipe đổi:

```java
String value = input.trim();
```

thành:

```java
String value = input.strip();
```

có thể thay tập ký tự whitespace được xử lý và có yêu cầu API Java khác nhau. Dù tool áp dụng hàng nghìn lần mà không hỏi, đây vẫn có thể là **thay đổi hành vi**. Tương tự, đổi `Collections.unmodifiableList(list)` thành `List.copyOf(list)` không đơn thuần là đổi cú pháp: khác biệt về null elements, snapshot/copy và mutability của backing data có thể ảnh hưởng chương trình.

### 3.3. Mô tả mục tiêu của mỗi PR

Một PR nên có câu trả lời ngắn:

```text
Mục tiêu:
Phạm vi:
Loại thay đổi:
Hành vi dự kiến giữ nguyên hay thay đổi:
Bằng chứng:
Rủi ro còn lại:
Rollback:
```

Nếu một PR phải trả lời nhiều mục tiêu không liên quan, hãy xem xét tách nó trước khi review.

## 4. Chuẩn bị trước khi đụng vào legacy code

### 4.1. Chụp baseline và trạng thái dự án

Trước khi sửa hàng loạt, ghi nhận:

- Commit SHA và trạng thái working tree;
- JDK/compiler, source release và target bytecode;
- Maven/Gradle wrapper và plugin versions;
- Analyzer versions, rule pack/profile và suppression config;
- Module/source sets/targets được quét;
- Số findings theo rule/category và scan completeness;
- Test/build status, thời gian và các lỗi tồn tại từ trước.

Không có baseline, nhóm khó phân biệt cảnh báo mới do thay đổi với cảnh báo cũ vốn đã tồn tại.

### 4.2. Xác định test suite đáng tin đến đâu

Legacy project có thể thiếu test hoặc test chỉ bao phủ happy path. Trước một đợt refactor lớn, hãy tìm:

1. Test unit cho contract quan trọng;
2. Integration tests cho database, filesystem, HTTP, messaging;
3. Tests cho null, empty, invalid input và exception paths;
4. Golden/snapshot tests có phụ thuộc formatting;
5. API/serialization compatibility checks;
6. Build profiles và module nào thường xuyên không chạy trong CI.

Nếu thiếu test cho behavior bị ảnh hưởng, hãy thêm **characterization tests** trước khi sửa. Characterization test ghi lại hành vi hiện tại có chủ đích để nhóm có thể nhận ra hành vi đã thay đổi; sau đó quyết định hành vi cũ có đúng hay cần sửa.

### 4.3. Đóng băng cấu hình migration

Để một đợt sửa có thể tái hiện, pin:

```text
JDK/compiler and source release
build wrapper and plugin versions
formatter configuration
analyzer and rule-pack versions
codemod/recipe versions
dependency lock/resolution state
suppression and baseline version
```

Nếu giữa chừng nâng formatter, analyzer và recipe cùng lúc, diff có thể thay đổi vì nhiều nguyên nhân. Khi có thể, đổi một chiều mỗi lần hoặc ghi rõ tổ hợp version và lý do.

### 4.4. Lưu bằng chứng trước khi thay đổi

Có thể lưu report JSON/SARIF, build logs, test results và thống kê scan theo commit. Những artifacts này giúp:

- So sánh findings trước/sau;
- Chứng minh rule/profile không bị tắt vô tình;
- Điều tra false positives/negatives;
- Revert một batch mà không mất lịch sử;
- Biết chính xác recipe/tool nào tạo thay đổi.

## 5. Thay đổi cơ học/hàng loạt: giữ diff có thể đọc

Những thay đổi cơ học thường gồm:

- Chuẩn hóa line endings;
- Format theo một formatter/version đã thống nhất;
- Sắp xếp import;
- Xóa trailing whitespace;
- Chuẩn hóa encoding hoặc newline cuối file;
- Sửa những pattern thuần văn bản mà không ảnh hưởng token semantics.

### 5.1. Một thay đổi cơ học vẫn cần kiểm tra

Không phải mọi format đều vô hại trong mọi môi trường. Ví dụ:

- Formatter có thể sửa text block hoặc literal nếu cấu hình/phiên bản thay đổi;
- Reorder imports có thể gặp xung đột tên đơn giản hoặc static imports;
- Line ending có thể ảnh hưởng script/resource mà hệ thống so sánh byte;
- Chuẩn hóa Unicode có thể làm đổi identifier hoặc string literal;
- Format generated code có thể làm thay đổi artifact được so sánh bằng checksum.

Đối với Java source bình thường, formatter được cấu hình ổn định thường chỉ đổi trình bày. Tuy nhiên, nên xác nhận bằng compile và một phép so sánh phù hợp, không giả định mọi công cụ formatter có cùng semantics.

### 5.2. Tách formatter-only PR

Quy trình:

1. Chọn một formatter và version cố định;
2. Chạy dry-run hoặc tạo patch trên commit baseline;
3. Xác nhận diff chỉ gồm thay đổi dự kiến;
4. Chạy compile và test cơ bản;
5. Commit riêng với message rõ như `chore: apply Java formatting`;
6. Sau đó mới bắt đầu semantic fixes trên nền đã format.

Nếu formatter PR quá lớn, có thể chia theo module, nhưng nên giữ **cùng cấu hình formatter** và tránh sửa logic trong cùng batch.

### 5.3. Vì sao formatting trước giúp các bước sau?

Khi formatting được hoàn tất trước, những PR sửa logic sau đó có diff nhỏ và rõ. Git blame có thể được cấu hình bỏ qua commit formatting nếu tổ chức muốn; reviewer cũng ít bị phân tán bởi hàng nghìn dòng đổi indentation.

Tuy nhiên, formatter commit lớn có thể gây merge conflict nếu nhiều nhánh feature đang mở. Hãy chọn thời điểm ít nhánh dài hạn, thông báo nhóm và rebase/merge các nhánh theo kế hoạch.

### 5.4. Đừng trộn rename và format

Rename class/package hàng loạt có thể tạo file delete/add hoặc di chuyển path, khiến diff formatter khó theo dõi. Tách rename/refactor structure khỏi formatting nếu Git không nhận diện rename tốt hoặc IDE/review tool không hiển thị rõ.

## 6. Autofix và codemod: máy tạo diff nhưng người chịu trách nhiệm semantics

### 6.1. Phân biệt các khái niệm

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Autofix** | Tool sửa một finding cụ thể | IDE quick-fix cho một warning |
| **Codemod** | Biến đổi code theo mẫu hoặc cấu trúc | Đổi API trên nhiều file |
| **Recipe** | Quy tắc migration có cấu hình/preconditions | Recipe thay API deprecated |
| **Refactoring** | Thay cấu trúc code với mục tiêu giữ semantics | Extract method, rename symbol |
| **Bug fix** | Sửa hành vi sai | Ngăn NPE hoặc SQL injection |
| **Behavior change** | Chủ động thay contract/kết quả | Đổi fallback hoặc exception contract |

Một công cụ có thể gọi tính năng là “refactoring” hay “safe fix”, nhưng nhóm vẫn cần đánh giá **phạm vi bảo đảm thực tế**.

### 6.2. Regex hay AST/type-aware transformation?

Regex có thể phù hợp cho thao tác thuần văn bản được giới hạn và kiểm chứng, nhưng không hiểu:

- Java syntax và nested expressions;
- Overload resolution;
- Type owner của method;
- Scope và symbol binding;
- Comments/string literals;
- Generic substitutions;
- Inheritance và method overrides.

Ví dụ thay mọi chuỗi `.trim()` bằng `.strip()` bằng regex có thể sửa cả:

- Method tự định nghĩa tên `trim`;
- Code trong comment/string;
- Type khác `String`;
- API có contract khác;
- Module chưa hỗ trợ Java 11.

AST/type-aware codemod có thể kiểm tra receiver type và method symbol trước khi sửa. Nó vẫn cần test vì type resolution, classpath và recipe assumptions có thể sai.

### 6.3. Precondition và postcondition

Một recipe tốt cần mô tả:

```text
Preconditions:
    exact source/API pattern matches
    receiver and overload resolve to expected symbol
    language level supports replacement
    dependencies/config are compatible

Transformation:
    apply the smallest intended edit

Postconditions:
    code parses and compiles
    intended rule/finding changes as expected
    unrelated findings remain stable
    tests and behavior checks pass
```

Nếu không thể xác minh preconditions, recipe nên **skip và báo lý do** thay vì đoán.

### 6.4. Dry-run và thống kê

Trước khi áp dụng hàng loạt, hãy xuất:

- Số file/method dự kiến thay;
- Số trường hợp match;
- Số trường hợp skip vì unresolved type/ambiguous overload;
- Diff mẫu theo từng pattern;
- Những module không đủ classpath;
- Ước lượng số thay đổi và chi phí build/test.

Một dry-run tốt giúp phát hiện recipe đang match quá rộng trước khi ghi code.

## 7. Bản sửa tự động phải có giới hạn và có thể tái hiện

### 7.1. Các thuộc tính của một migration recipe đáng tin

1. **Deterministic:** Cùng input/config/version tạo cùng kết quả (trong phạm vi tool cam kết).
2. **Scoped:** Chỉ thay đổi targets đã định.
3. **Idempotent:** Chạy lại không tiếp tục làm code thay đổi ngoài dự kiến.
4. **Reviewable:** Có thể giải thích từng loại transformation.
5. **Reproducible:** Ghi lại tool/recipe version và inputs.
6. **Fail-visible:** Trường hợp không resolve được được báo rõ, không bị coi là thành công.
7. **Reversible:** Có commit/patch/artifact để rollback.
8. **Tested:** Có positive, negative, edge cases và integration tests.

### 7.2. Idempotence không thay thế correctness

Nếu chạy recipe hai lần mà không tạo thêm diff, đó là dấu hiệu tốt về idempotence. Nhưng một recipe có thể **sửa sai một cách ổn định**. Cần kiểm tra cả expected behavior và pre/postconditions.

### 7.3. Ghi provenance của codemod

Mỗi batch nên lưu:

```text
base commit
tool name and version
recipe ID and version
configuration/profile
source level and classpath
selected modules/paths
dry-run counts
applied/skipped/failed counts
result commit and test evidence
```

Nhờ vậy, nếu một recipe có bug, nhóm có thể tìm chính xác những commit/batch bị ảnh hưởng và quyết định chạy lại hoặc revert.

## 8. Khi nào một autofix trở thành thay đổi hành vi?

Một số biến đổi có thể giữ semantics theo precondition rõ. Những biến đổi khác **đụng trực tiếp vào hành vi quan sát được**.

### 8.1. Thêm null guard bằng giá trị mặc định

Trước:

```java
int quantity(String raw) {
    return Integer.parseInt(raw);
}
```

Sau:

```java
int quantity(String raw) {
    if (raw == null) {
        return 0;
    }
    return Integer.parseInt(raw);
}
```

Bản sửa làm chương trình không còn ném lỗi trên đường null, nhưng `0` có thể mang nghĩa **đặt số lượng bằng không**. Nếu null vốn biểu thị “không có dữ liệu”, “không được cung cấp” hoặc “dùng giá trị cấu hình”, thay đổi này có thể tạo lỗi nghiệp vụ.

Thay vì chọn default tùy tiện, phải xem contract: reject input, giữ Optional, yêu cầu caller cung cấp, dùng domain-specific default hay xử lý lỗi ở boundary.

### 8.2. `Objects.requireNonNull` cũng đổi điểm phát hiện lỗi

Thêm:

```java
this.customer = java.util.Objects.requireNonNull(customer);
```

có thể làm lỗi xuất hiện sớm ở constructor thay vì xuất hiện muộn khi dereference. Đây thường là cải thiện fail-fast nếu constructor contract yêu cầu non-null, nhưng vẫn là thay đổi thời điểm/loại exception và cần kiểm tra caller, serialization/deserialization, dependency injection và API compatibility.

### 8.3. SQL parameterization

Nối chuỗi:

```java
String sql =
        "SELECT id FROM users WHERE name = '" + userInput + "'";
statement.executeQuery(sql);
```

Chuyển sang:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (var prepared = connection.prepareStatement(sql)) {
    prepared.setString(1, userInput);
    try (var rows = prepared.executeQuery()) {
        // consume rows
    }
}
```

là thay đổi cần thiết để bind dữ liệu thay vì cho input tham gia cú pháp SQL. Nhưng phải kiểm tra:

- Kiểu dữ liệu parameter có khớp column không;
- Dynamic table/column/order-by identifiers có được xử lý riêng, vì placeholder không thay thế identifier;
- Transaction, statement/result-set lifecycle và exception handling;
- Collation, casting và behavior của driver/database;
- Query plan/performance khi có khác biệt thực tế.

Mục tiêu bảo mật không làm mất yêu cầu kiểm thử nghiệp vụ.

### 8.4. Resource cleanup bằng try-with-resources

Trước:

```java
InputStream input = Files.newInputStream(path);
try {
    return input.readAllBytes();
} finally {
    input.close();
}
```

Sau:

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

Hai đoạn có thể khác cách xử lý **exception chính và exception khi close**. Try-with-resources giữ exception phát sinh trong body làm primary exception và có thể ghi nhận exception khi đóng là suppressed exception. Một `finally` gọi `close()` có thể làm exception từ `close()` che exception ban đầu. Việc thay đổi thường tốt hơn nhưng phải kiểm tra contract, logging và tests.

### 8.5. Thay `trim()` bằng `strip()`

`String.trim()` và `String.strip()` không xử lý whitespace theo cùng quy tắc. `strip()` dùng định nghĩa whitespace của Unicode; `trim()` có quy tắc cũ dựa trên giá trị ký tự. Thay đổi có thể ảnh hưởng parsing, validation, key lookup hoặc dữ liệu lưu trữ. Đây là migration API có thể đổi behavior, cần test với dữ liệu Unicode/biên và source level.

### 8.6. Thay collection API

Đổi wrapper unmodifiable thành immutable copy có thể thay:

- Có phản ánh thay đổi ở backing collection không;
- Cách xử lý null elements;
- Identity/aliasing;
- Serialization hoặc performance.

Một recipe chỉ nhìn method name mà không xét object lifecycle có thể đổi contract.

## 9. Tách PR và commit theo mục tiêu

Một chuỗi migration có thể được chia thành các PR:

```text
PR 1: Establish baseline and enable report-only analysis
PR 2: Apply formatting/import normalization
PR 3: Apply verified mechanical codemods
PR 4+: Fix confirmed bug/security findings by domain
PR N: Enable new-code quality gate
PR N+1: Reduce legacy baseline in planned batches
```

Đây là trình tự gợi ý. Một dự án có thể cần sửa một lỗ hổng nghiêm trọng ngay trước formatter PR; khi đó ưu tiên theo rủi ro và release constraints. Điều quan trọng là **mỗi thay đổi có mục đích và bằng chứng riêng**.

### 9.1. Một PR, một loại rủi ro chính

| PR | Nội dung | Review trọng tâm |
| --- | --- | --- |
| chore/format-java | Format, import order | Chỉ thay đổi trình bày, build vẫn đúng |
| refactor/migrate-api-x | Recipe thay một API | Preconditions, overload, compatibility |
| fix/null-contract-orders | Sửa null handling trong orders | Contract, null/empty cases, regression |
| fix/sql-parameterization | Bind SQL parameters | Security, DB semantics, query behavior |
| feat/error-contract-v2 | Đổi error response | API compatibility, consumers, rollout |

Tên nhánh/PR là ví dụ. Hãy chọn phạm vi đủ nhỏ để reviewer hiểu, nhưng đủ lớn để thay đổi tạo thành một đơn vị nhất quán và có thể build/test.

### 9.2. Commit cơ học trước commit hành vi

Nếu một batch có cả formatting và bug fixes, có thể tách commit trong cùng PR khi:

- Review tool hiển thị từng commit rõ;
- Mỗi commit tự mô tả được;
- CI có thể kiểm tra trạng thái cuối;
- Reviewer có thể chọn xem diff từng commit.

Tuy nhiên, PR tách riêng thường giúp branch protection và rollback rõ hơn. Với thay đổi cực lớn, **nhiều PR nhỏ** thường dễ quản lý hơn một PR chứa nhiều loại commit.

### 9.3. Không tách đến mức làm hỏng tính nhất quán

Một bug fix cần đổi caller và callee để build được có thể phải nằm cùng một PR. Một recipe migration thay API và import tương ứng là một đơn vị. Tách theo mục tiêu không có nghĩa chia từng file bất kể dependency; nó có nghĩa **không trộn các mục tiêu độc lập**.

## 10. Thứ tự triển khai migration trong legacy project

Một cách tiếp cận thực tế:

1. **Inventory:** Xác định module, build, JDK, tool và mức độ nợ.
2. **Baseline:** Chạy analyzer report-only, lưu findings và scan health.
3. **Stabilize tests:** Thêm characterization tests ở vùng rủi ro cao.
4. **Normalize presentation:** Format/import/line endings trong batch riêng.
5. **Pilot codemod:** Chọn một module đại diện, dry-run và review recipe.
6. **Mechanical migration:** Áp dụng các transformation đã xác minh, theo batch.
7. **Behavioral fixes:** Sửa finding đã triage theo domain/owner.
8. **New-code gate:** Chặn findings mới thuộc rule đã đủ tin cậy.
9. **Legacy reduction:** Xử lý baseline theo mức rủi ro và kế hoạch.
10. **Release enforcement:** Chỉ yêu cầu full scan/gate khi coverage và quy trình exception đủ trưởng thành.

### 10.1. Chọn pilot đại diện

Không nên chỉ chọn module dễ nhất nếu nó không có database, concurrency hoặc framework mà module khác sử dụng. Pilot nên chứa:

- Một vài patterns phổ biến;
- Build và test có thể tái hiện;
- Dependency/classpath tương đối đầy đủ;
- Code owners sẵn sàng review;
- Một số trường hợp positive/negative cho rule quan trọng.

Pilot giúp đo độ chính xác và chi phí, không phải chỉ chứng minh tool có thể khởi chạy.

### 10.2. Chia batch theo ranh giới tự nhiên

Có thể chia theo:

- Module/service;
- Rule category (nullness, resources, SQL, API misuse);
- Package/owner;
- API migration version;
- Mức độ confidence và impact.

Không nên chia ngẫu nhiên mỗi batch 500 dòng nếu ranh giới đó cắt ngang một thay đổi liên quan. Mỗi batch cần có **owner, phạm vi, test plan và rollback path**.

### 10.3. Đừng thay đổi analyzer và code cùng lúc mà không lưu baseline

Nếu cùng PR nâng analyzer version, bật thêm 50 rules, đổi source level, chạy autofix và sửa code theo findings, thì khó biết finding biến mất do sửa code, rule đổi semantics hay scope bị thiếu. Nên pin version trong suốt migration hoặc tạo một lần nâng version riêng, chạy differential analysis trên cùng commit trước khi áp dụng fixes.

## 11. Quy trình áp dụng autofix theo batch

Một quy trình có thể lặp lại:

```mermaid
flowchart TD
    A["Chọn rule/recipe và module"] --> B["Pin tool, recipe, JDK, classpath"]
    B --> C["Dry-run và thống kê matches/skips"]
    C --> D{"Preconditions đủ tin cậy?"}
    D -->|"Không"| E["Thu hẹp scope hoặc bổ sung model/tests"]
    E --> C
    D -->|"Có"| F["Tạo patch trên branch riêng"]
    F --> G["Review diff theo transformation"]
    G --> H["Compile, test, rerun analyzer"]
    H --> I{"Kết quả đạt?"}
    I -->|"Không"| J["Sửa recipe/patch hoặc rollback batch"]
    J --> C
    I -->|"Có"| K["Commit, lưu provenance và merge"]
```

### 11.1. Dry-run không phải thử nghiệm cho có

Đọc số lượng:

```text
matched: 820
applied: 790
skipped: 25
failed: 5
```

Những con số trên là ví dụ. Cần hiểu **vì sao 25 trường hợp skip** và **5 trường hợp fail**. Có thể skip do unresolved types, unsupported syntax hoặc recipe không xác định được overload; đây có thể là nhóm code phức tạp nhất, không nên âm thầm bỏ qua.

### 11.2. Review sample trước khi áp dụng toàn repo

Chọn:

- Trường hợp đơn giản;
- Overload/receiver khác nhau;
- Nested expressions/lambda;
- Generated code;
- Source level cũ nhất;
- Module có framework/model riêng;
- Trường hợp recipe dự kiến skip.

Review mẫu giúp xác định recipe có đang match đúng loại symbol không. Nếu một sample sai, dừng trước khi tạo hàng nghìn thay đổi.

### 11.3. Sau batch, chạy lại analyzer trên cùng profile

Kết quả mong đợi không chỉ là finding count giảm. Hãy kiểm tra:

- Những findings thuộc rule mục tiêu có biến mất đúng nơi không;
- Findings không liên quan có thay đổi bất thường không;
- Scan health và target coverage có giữ nguyên không;
- Có finding mới do bản sửa tạo ra không;
- Report có gắn đúng commit không;
- Build/test có pass với đúng source/target versions không.

### 11.4. Không chạy recipe lặp vô hạn để “làm sạch”

Một recipe không idempotent có thể tiếp tục biến đổi output mỗi lần chạy. Nếu batch thứ hai vẫn thay đổi, điều tra:

- Recipe phụ thuộc thứ tự;
- Formatter chạy sau codemod và đổi lại code;
- Một recipe sinh pattern để recipe khác match;
- Build/code generation tạo source mới;
- Cache/index không được invalidated.

Chỉ lặp lại khi biết rõ vì sao và đã kiểm soát thứ tự.

## 12. Xử lý findings theo confidence và impact

Một legacy baseline có thể có nhiều cảnh báo. Không nên sửa theo thứ tự file hoặc theo số lượng dễ xử lý trước mà không xét rủi ro.

### 12.1. Ma trận triage

| Impact | Evidence/confidence | Hướng xử lý |
| --- | --- | --- |
| Cao | Cao | Ưu tiên fix/mitigate ngay; có regression test |
| Cao | Chưa rõ | Điều tra nhanh, bổ sung model/trace, review bảo mật |
| Thấp | Cao | Đưa vào batch sửa theo owner/category |
| Thấp | Thấp | Pilot/report-only, kiểm tra FP và rule config |

Severity, confidence và priority có thể do tool định nghĩa khác nhau. Cần giữ raw metadata và mapping nội bộ có version; không tự quy mọi High thành cùng một mức.

### 12.2. Phân biệt FP, accepted risk và unresolved

- **False positive đã xác minh:** Có bằng chứng đường lỗi không áp dụng; sửa model hoặc suppression hẹp.
- **Lỗi thật:** Có đường gây lỗi; sửa code hoặc giảm thiểu.
- **Accepted risk:** Lỗi/rủi ro vẫn tồn tại nhưng được phê duyệt có thời hạn.
- **Unresolved:** Chưa đủ bằng chứng; không được tự gắn nhãn FP.
- **Not analyzed:** Scope/rule không chạy hoặc scan chưa hoàn tất.

Đừng chuyển toàn bộ cảnh báo khó sửa thành suppression chỉ để đạt zero warnings.

### 12.3. Ưu tiên theo đường lỗi, không chỉ vị trí

Một SQL injection finding có thể đi qua controller, helper, mapper và repository. Sửa riêng sink bằng cách encode không đúng context có thể làm cảnh báo biến mất mà lỗ hổng vẫn còn. Hãy đọc **source–sink trace**, contract của sanitizer/binder và điểm kiểm soát phù hợp.

Tương tự, NPE ở một dòng có thể do contract sai ở caller. Có thể sửa tại boundary thay vì thêm null check ở mọi dereference; nhưng phải kiểm tra tất cả callers và API semantics.

## 13. Đo lường kết quả migration

### 13.1. Số lượng findings không đủ

Một đợt migration có thể làm số cảnh báo giảm vì:

- Rule bị disable;
- Module bị exclude;
- Analyzer không parse được source level;
- Classpath thiếu nên call graph không đầy đủ;
- Scan timeout hoặc chỉ chạy một phần;
- Suppression quá rộng.

Do đó, theo dõi đồng thời:

| Nhóm | Chỉ số |
| --- | --- |
| **Coverage** | Targets/modules/methods được quét; unresolved classes; skipped files |
| **Findings** | New, fixed, remaining, confirmed FP, accepted risk |
| **Quality** | Regression bugs, TP/FP/FN evidence, tests pass |
| **Process** | Thời gian review, batch duration, conflict/revert rate |
| **Build** | Compile/test time, analyzer runtime, memory peak |
| **Governance** | Waivers/suppressions còn hiệu lực, owner và expiry |

### 13.2. Baseline trước và sau

Ví dụ:

```text
Before:
  120 nullness findings
   35 resource findings
   12 security findings
  scan coverage: 100% required modules

After:
   65 nullness findings
   18 resource findings
    4 security findings
  scan coverage: 100% required modules
```

Đây là số liệu minh họa. Muốn kết luận có cải thiện, cần biết 55 nullness, 17 resource và 8 security findings biến mất do **fix thật**, do triage FP hay do đổi rule/scope. Những nhóm đã xác minh FP nên được báo riêng, không tính như bug fixes.

### 13.3. Theo dõi regression và chi phí

Một đợt autofix tốt không nên làm:

- Tỷ lệ test flaky tăng;
- Compile/runtime target bị thay;
- API binary/source compatibility suy giảm;
- Số merge conflicts tăng bất thường;
- Build time vượt SLA;
- Scan coverage giảm;
- Waiver/suppression tăng nhanh mà không có owner.

## 14. Kiểm thử thay đổi hành vi: contract trước, code sau

Trước khi sửa một finding có khả năng đổi hành vi, viết rõ:

```text
Current behavior:
Expected behavior:
Inputs affected:
Outputs/exceptions affected:
Compatibility constraints:
Data migration implications:
Rollback plan:
```

### 14.1. Characterization tests

Nếu không chắc hệ thống hiện tại xử lý một input ra sao, thêm test mô tả behavior hiện tại trước khi thay đổi. Ví dụ:

```java
@Test
void legacyParserRejectsMissingQuantity() {
    assertThrows(
            NumberFormatException.class,
            () -> parseQuantity(""));
}
```

Đây là ví dụ minh họa với JUnit 5. Sau đó, product/domain owner có thể quyết định input rỗng phải bị từ chối, coi như zero hay dùng default. Test mới sẽ thể hiện **contract đã chọn**, thay vì vô tình chọn default trong lúc sửa warning.

### 14.2. Test biên cần có

- Null, empty, whitespace-only;
- Unicode và encoding;
- Giá trị lớn/nhỏ, overflow;
- Duplicate và ordering;
- Invalid input và exception;
- Timeout/retry;
- Concurrent calls/race;
- Resource close/failure;
- Database transaction/rollback;
- Serialization/version compatibility.

Không phải thay đổi nào cũng cần tất cả trường hợp; chọn test theo contract bị ảnh hưởng.

### 14.3. Test trước/sau và differential behavior

Với refactor giữ semantics, có thể chạy cùng tập input trên implementation cũ và mới trong test harness để so output/exception/side effects. Cách này hữu ích cho parser, serializer, mapper và business rules.

Tuy nhiên, nếu mục tiêu là **sửa bug**, output cũ có thể sai. Khi đó expected result phải đến từ requirement hoặc oracle độc lập, không lấy implementation cũ làm chuẩn tuyệt đối.

### 14.4. Contract/API compatibility

Nếu thay đổi public method:

- Signature, checked exceptions và generic types;
- Nullness annotations và documented preconditions;
- Serialization formats;
- HTTP response/status/error schema;
- Database schema/queries;
- Behavior của clients cũ.

Refactoring nội bộ có thể giữ API, nhưng thay đổi method contract hoặc exception type là behavior/API change và cần review thích hợp.

## 15. Tách batch trong Git: review, revert và bisect

### 15.1. Commit message phải nêu mục đích

Ví dụ:

```text
chore: normalize Java formatting
refactor: migrate deprecated date API usage
fix: preserve null contract in order quantity parsing
fix(security): bind user input in customer lookup
```

Đây là convention minh họa. Điều quan trọng là commit message giúp người đọc biết **loại thay đổi và mục tiêu**.

### 15.2. Revert có phạm vi

Nếu một batch formatter độc lập, có thể revert mà không đảo ngược bug fixes. Nếu PR trộn formatter và behavior change, revert một phần có thể tạo conflict hoặc làm code không compile.

Trước khi merge batch lớn:

1. Xác nhận PR/commit có thể revert độc lập;
2. Không để batch sau phụ thuộc vào output chưa merge của batch trước mà không ghi rõ;
3. Giữ migration order và dependencies;
4. Kiểm tra revert/rollback trong những thay đổi có tác động lớn.

### 15.3. Git blame và rename detection

Format commit có thể khiến blame trỏ tới commit chuẩn hóa. Một số hệ thống hỗ trợ bỏ qua commit format trong blame, nhưng cần lưu hash commit đó và kiểm tra công cụ review đang dùng.

Rename detection dựa trên heuristic similarity; nếu vừa rename vừa format toàn bộ file, Git có thể không nhận diện rename. Tách rename khỏi format có thể giữ lịch sử dễ đọc hơn.

### 15.4. Không rewrite lịch sử sau khi nhiều người đã dựa vào branch

Force-push/rebase có thể hợp lý trên branch cá nhân, nhưng batch migration đã được nhiều branch khác merge/cherry-pick cần quy trình phối hợp. Ghi commit IDs và migration sequence để các nhóm biết cần rebase hoặc áp dụng batch nào.

## 16. Xử lý generated code, vendored code và dependency

Không phải mọi file trong repository đều do team trực tiếp duy trì.

| Loại code | Hướng xử lý |
| --- | --- |
| **Generated source** | Sửa generator/schema/recipe nguồn; tránh chỉ sửa output sẽ bị ghi đè |
| **Vendored code** | Kiểm tra license/upstream policy; có thể cần patch upstream hoặc exclusion có kiểm soát |
| **Third-party dependency** | Nâng version/replace dependency; không sửa trực tiếp JAR trong cache |
| **Test fixtures** | Giữ code cố ý không an toàn nếu test scanner; đánh dấu rõ và scope riêng |
| **Migration scripts** | Kiểm tra compatibility với dữ liệu đã tồn tại và thứ tự deploy |
| **Generated API clients** | Sửa generator config/spec rồi regenerate với version pin |

### 16.1. Generated code có thể vẫn là analysis context

Có thể loại generated files khỏi style reporting để giảm noise, nhưng không nhất thiết bỏ chúng khỏi call graph/dataflow. Nếu mapper được sinh tự động truyền dữ liệu từ request đến SQL sink, analyzer cần body hoặc summary của mapper để thấy đường lỗi.

### 16.2. Không sửa dependency cache như thể là source

Nếu SpotBugs hoặc analyzer báo lỗi trong thư viện, xác định artifact coordinate/version và upstream status. Cách xử lý thường là nâng dependency, thay thư viện, cấu hình model hoặc tạo waiver có thời hạn. Sửa JAR trong local Maven cache không tạo thay đổi có thể tái hiện trên máy khác.

## 17. Khi nào nên dùng suppression thay vì sửa ngay?

Suppression có thể cần khi:

- Finding đã được xác minh là false positive;
- Framework contract chưa được analyzer model;
- Một vùng generated code không thể chỉnh trực tiếp nhưng có biện pháp kiểm soát;
- Có risk acceptance chính thức trong thời gian chờ fix.

Không dùng suppression để thay:

- Một recipe chưa được review;
- Một API migration thiếu test;
- Một scanner bị lỗi hoặc thiếu classpath;
- Một finding chưa đủ bằng chứng;
- Một batch migration đang gây build fail.

### 17.1. Phân biệt false positive và accepted risk

| Trường hợp | Bản chất | Record phù hợp |
| --- | --- | --- |
| Analyzer báo NPE nhưng contract chứng minh receiver non-null | False positive | Suppression/model correction có evidence |
| SQL injection là thật nhưng cần thời gian sửa | Accepted risk | Waiver, owner, expiry, mitigation |
| Module chưa được scan | Not analyzed | Scan gap, không suppress finding |
| API chưa có model nên trace không rõ | Unresolved | Review/model task |

### 17.2. Ngoại lệ có thời hạn

Một waiver cần:

- Owner chịu trách nhiệm;
- Approver theo mức rủi ro;
- Scope/rule/finding cụ thể;
- Lý do và bằng chứng;
- Ngày hết hạn/review;
- Biện pháp giảm thiểu;
- Cách xác nhận khi fix xong.

Khi recipe/rule/tool version đổi, cần xem waiver còn áp dụng cho finding mới hay không; không tự động chuyển waiver rộng qua mọi finding cùng rule.

## 18. Kết nối migration với build, IDE và CI

### 18.1. IDE: quick-fix tại điểm sửa

IDE phù hợp cho:

- Hiển thị finding tại đúng source location;
- Quick-fix nhỏ có preview;
- Rename/refactor hiểu symbol;
- Hiển thị contract hoặc tài liệu rule;
- Chạy lại inspection trên file/module đang sửa.

Nhưng một quick-fix thành công trong IDE không chứng minh toàn bộ repository đã được sửa. IDE có thể dùng JDK, classpath, generated sources hoặc analyzer profile khác CI. Khi commit, CI vẫn cần kiểm tra **đúng build configuration và full required scope**.

### 18.2. Build: giữ version và task ordering

Maven/Gradle nên pin plugin/recipe versions và cấu hình analyzer theo source release, classpath và module. Các bước thường cần:

1. Resolve dependencies;
2. Generate source nếu analyzer cần;
3. Compile nếu analyzer đọc bytecode;
4. Chạy analyzer/recipe đúng phase;
5. Lưu report và diagnostics;
6. Chạy tests;
7. Đánh giá quality gate.

Không phải mọi analyzer cần compile trước; source-only checks có thể chạy sớm hơn. Hãy theo dependency graph thật của plugin.

### 18.3. CI: tách report-only, autofix proposal và gate

Một pipeline có thể:

```text
PR validation:
    compile + tests
    static analysis report
    show findings and suggested fixes
    block only on trusted new-code rules

Scheduled migration job:
    run codemod dry-run
    produce patch/artifact
    require human review before applying

Release validation:
    complete required scans
    verify waivers/suppressions
    enforce release policy
```

**Không nên để CI tự commit một patch ngữ nghĩa vào nhánh chính** nếu quy trình chưa có review/approval rõ. Có thể tạo artifact/branch đề xuất, nhưng code thay đổi vẫn phải được review và kiểm tra theo policy của repository.

### 18.4. Autofix-on-save và autofix-on-build

Autofix tự động trong IDE/save có thể thuận tiện với formatter và rule có semantics rõ. Với thay đổi hành vi, nên dùng preview hoặc đề xuất riêng. Nếu build tự sửa source, cần cẩn trọng:

- Build không còn thuần tái hiện từ source checkout;
- CI có thể pass trên workspace đã bị sửa nhưng PR không chứa patch;
- Artifact có thể không khớp commit SHA;
- Developer khó biết code nào thực sự được build.

Trong CI, ưu tiên **check mode** để xác nhận source đã chuẩn hóa; nếu cần auto-apply, tạo patch artifact và buộc quy trình review nhận patch đó trước khi merge.

## 19. Kiểm soát compatibility và rollout

### 19.1. Public API và consumer

Thay đổi behavior có thể ảnh hưởng:

- Java callers khác module/repository;
- REST/GraphQL clients;
- Message consumers/producers;
- Serialized objects và persisted data;
- Plugins/extensions;
- Scripts hoặc batch jobs;
- Downstream libraries dùng binary artifact.

Trước khi merge, xác định consumer nội bộ/ngoại bộ và cách kiểm tra compatibility. Nếu thay API, có thể cần deprecation window, adapter hoặc versioned endpoint.

### 19.2. Database và dữ liệu đã lưu

Một bug fix thay query hoặc mapping có thể ảnh hưởng dữ liệu:

- Thay cách xử lý null/empty;
- Đổi collation/case normalization;
- Thay thứ tự sắp xếp;
- Thay precision/scale khi bind parameter;
- Thay transaction boundary;
- Thay migration/backfill logic.

Hãy kiểm tra dữ liệu thực tế ở môi trường an toàn, migration scripts, rollback/forward-fix và khả năng tương thích giữa các phiên bản app chạy đồng thời.

### 19.3. Feature flag và staged rollout

Với thay đổi hành vi lớn, có thể triển khai theo:

1. Deploy code hỗ trợ cả behavior cũ và mới;
2. Bật feature flag ở môi trường test/staging;
3. Quan sát metrics/logs;
4. Mở dần theo tenant/traffic/module;
5. Có điều kiện rollback hoặc tắt flag;
6. Sau khi ổn định, xóa compatibility path theo kế hoạch.

Không phải mọi bug fix cần feature flag. Chỉ dùng khi rủi ro, blast radius hoặc khả năng đảo ngược justify thêm cơ chế vận hành.

### 19.4. Khi rollback không đơn giản

Nếu migration thay đổi schema, dữ liệu đã ghi theo format mới hoặc public API đã được consumer dùng, revert code có thể không đủ. Cần phân biệt:

- **Code rollback:** quay lại commit;
- **Config rollback:** tắt flag hoặc khôi phục cấu hình;
- **Data rollback:** phục hồi/biến đổi dữ liệu;
- **Forward fix:** sửa tiếp theo khi rollback không an toàn.

Trước một behavior change có tác động dữ liệu, hãy viết kế hoạch rollback/forward-fix trước khi triển khai.

## 20. Ví dụ kế hoạch migration cho một service Java legacy

Giả sử service Orders có:

- Java source level 11;
- 180 module/package groups;
- Nhiều warning nullness và resource;
- Một số SQL queries ghép chuỗi;
- Formatter chưa thống nhất;
- Test tích hợp database chạy được trong CI.

### 20.1. Giai đoạn A: inventory và baseline

Ghi commit, JDK, build wrapper, dependency versions, analyzer/ruleset và scope. Chạy report-only với scan completeness được xác minh. Triage SQL injection và resource leak có evidence cao trước; không vội auto-fix toàn bộ nullness warnings.

### 20.2. Giai đoạn B: chuẩn hóa trình bày

Chốt formatter tương thích Java 11, dry-run, kiểm tra sample và tạo formatter-only PR. Chạy compile, unit tests và kiểm tra diff. Thông báo các nhánh dài hạn để giảm merge conflicts.

### 20.3. Giai đoạn C: codemod an toàn

Chọn một recipe đã có fixture để thay API deprecated. Chạy thử trên module Orders, xem receiver/overload và các trường hợp skip. Nếu ổn, chia batch theo package/module; lưu recipe version, counts và report.

### 20.4. Giai đoạn D: sửa hành vi theo domain

SQL injection: chuyển parameter values sang bind parameters, giữ identifier động trong whitelist phù hợp, kiểm tra DB integration tests.

Resource leak: xác định ownership, thêm try-with-resources cho resource được mở tại method, kiểm tra exception/suppressed behavior.

Nullness: xác định contract của từng boundary; không mặc định null thành zero/empty. Thêm tests cho null, empty và invalid values.

### 20.5. Giai đoạn E: bật gate

Khi rule đã có positive/negative fixtures và scan đầy đủ, bật new-code gate cho nhóm security/correctness đáng tin. Giữ legacy baseline có owner và kế hoạch giảm. Sau đó mở rộng rule categories theo mức độ tin cậy và năng lực sửa.

### 20.6. Bằng chứng cuối giai đoạn

```text
baseline and final report revisions
formatter/tool/recipe versions
PRs grouped by change type
tests and build results
finding disposition: fixed / FP / accepted risk / unresolved
scan coverage and diagnostics
rollback/forward-fix notes for behavior changes
```

Không dùng một con số “warnings reduced by 80%” làm bằng chứng duy nhất. Cần biết **các cảnh báo nào đã được sửa thật, những cảnh báo nào được phân loại lại, và coverage có giữ nguyên không**.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Gộp formatter và behavior fixes | Diff khó review, revert khó | Tách PR/commit theo mục tiêu |
| Coi mọi autofix là safe | Thay đổi contract ngoài ý muốn | Review preconditions/postconditions |
| Dùng regex trên Java syntax | Sửa nhầm overload, comment, string | AST/type-aware codemod khi cần |
| Chọn null default tùy tiện | Sai nghiệp vụ, mất dữ liệu | Xác định contract trước khi sửa |
| Chạy recipe trên toàn repo ngay | Lỗi lan rộng, khó khoanh vùng | Pilot và batch có giới hạn |
| Bỏ qua skipped transformations | Module khó nhất không được xử lý | Báo cáo skipped/failed và owner |
| Đổi tool/rules/source level cùng lúc | Không biết nguyên nhân finding thay đổi | Pin version hoặc differential baseline |
| Tắt rule để làm xanh CI | False negatives và nợ bị che | Triage, suppression hẹp, gate có căn cứ |
| Coi report rỗng là sạch | Scan lỗi/partial bị hiểu sai | Kiểm tra health và coverage |
| Sửa generated output | Bị ghi đè khi regenerate | Sửa generator/schema |
| Sửa JAR trong local cache | Không tái hiện ở CI/máy khác | Nâng dependency hoặc xử lý upstream |
| Revert code mà quên data/schema | Dữ liệu không tương thích | Có rollback/forward-fix plan |
| Chỉ chạy happy-path tests | Regression ở null/exception/concurrency | Test contract và edge paths |
| Không lưu recipe provenance | Khó audit/reproduce | Pin và ghi tool/recipe/config versions |

### 21.1. Dấu hiệu cần dừng batch

Dừng và điều tra nếu:

- Số matches cao bất thường so với dry-run;
- Recipe sửa file ngoài scope;
- Compiler errors tăng;
- Finding không liên quan biến mất hàng loạt;
- Scan completeness giảm;
- Test behavior thay đổi ngoài mục tiêu;
- Suppression được thêm tự động mà không có review;
- Batch không thể revert độc lập.

Không tiếp tục chạy recipe chỉ vì nó đã xử lý được nhiều file.

## 22. Bài tập thực hành có đáp án

### Bài 1. Một PR có nhiều loại thay đổi

Một PR sửa 1.500 file: formatter đổi indentation, recipe thay API deprecated, developer thêm null defaults và đổi error handling.

**Câu hỏi:** Nên tách thành những nhóm nào?

**Đáp án:** Tách formatter-only, API codemod đã xác minh, nullness fixes và behavior/error-contract changes. Mỗi nhóm cần bằng chứng riêng: token/compile checks, recipe fixtures, null contract tests và integration/API compatibility tests. Không dùng số dòng để kết luận mức rủi ro.

### Bài 2. Recipe chạy tự động không cần review

Một recipe có tên “safe modernization” thay mọi trim() bằng strip() trên 900 files.

**Câu hỏi:** Có thể xem đây là mechanical change không?

**Đáp án:** Không mặc định. Hai API có quy tắc whitespace khác nhau và yêu cầu source/API level khác nhau. Cần resolve đúng receiver type, source level, kiểm tra Unicode/biên và chia batch có review.

### Bài 3. Null guard bằng zero

Một autofix thay Integer.parseInt(raw) bằng raw == null ? 0 : Integer.parseInt(raw).

**Câu hỏi:** Vì sao đây có thể là bug mới?

**Đáp án:** Null có thể mang nghĩa missing/invalid/default-from-config. Trả zero thay đổi domain behavior. Phải xác định contract và test null/empty/invalid theo yêu cầu nghiệp vụ trước khi chọn cách xử lý.

### Bài 4. Format và rename cùng lúc

Một batch vừa đổi tên 80 classes vừa format toàn repo; Git hiển thị nhiều file delete/add.

**Câu hỏi:** Nên làm gì để giữ review dễ đọc?

**Đáp án:** Tách rename/refactor structure khỏi formatter commit nếu có thể. Kiểm tra rename detection, compile và giữ lịch sử rõ. Nếu phải cùng PR vì dependency, tách commits và cung cấp diff theo commit.

### Bài 5. Regex sửa method name

Một script thay mọi .trim() bằng .strip(), gồm cả class tự định nghĩa method trim.

**Câu hỏi:** Cách nào hạn chế sửa nhầm?

**Đáp án:** Dùng AST/type-aware codemod kiểm tra receiver type và method symbol. Bổ sung negative fixture cho custom type, comment/string và source level cũ; dry-run xem skipped/ambiguous matches.

### Bài 6. Dry-run có nhiều trường hợp skip

Recipe match 1.000 vị trí, áp dụng 700, skip 280 do unresolved type và fail 20.

**Câu hỏi:** Có nên coi batch thành công vì 700 vị trí đã sửa?

**Đáp án:** Chưa. Cần phân loại 300 trường hợp còn lại, xác định module/classpath thiếu và failure reason. Không âm thầm bỏ qua những vị trí khó nhất; lưu manifest và quyết định xử lý riêng.

### Bài 7. Try-with-resources

Một autofix thay try/finally bằng try-with-resources.

**Câu hỏi:** Vì sao cần test exception path?

**Đáp án:** Cách xử lý primary và suppressed exceptions khác nhau. Cần kiểm tra exception từ body, exception từ close, ownership và thứ tự đóng nhiều resources. Đây là thay đổi có thể ảnh hưởng hành vi quan sát được.

### Bài 8. SQL placeholder và dynamic identifier

Developer chuyển giá trị tên khách hàng sang ?, nhưng table name cũng được nối từ request input.

**Câu hỏi:** SQL injection đã được loại hết chưa?

**Đáp án:** Chưa chắc. Placeholder chỉ bind values, không thay thế table/column identifiers. Identifier động cần whitelist/allowlist hoặc thiết kế query an toàn; test cần kiểm tra toàn câu lệnh và mọi nguồn dữ liệu.

### Bài 9. Formatter làm snapshot tests fail

Sau formatter-only PR, 200 snapshot tests fail vì output text có whitespace khác.

**Câu hỏi:** Có nên cập nhật toàn bộ snapshots ngay?

**Đáp án:** Trước hết xác định snapshots đang kiểm tra presentation hay behavior. Nếu output contract thực sự thay đổi ngoài mục tiêu, formatter không còn thuần cơ học. Chỉ cập nhật snapshots sau review nội dung và đảm bảo không che regression.

### Bài 10. Finding biến mất sau exclude

Sau migration, security findings giảm một nửa nhưng module generated mapper bị loại khỏi analysis context.

**Câu hỏi:** Có thể kết luận security được cải thiện không?

**Đáp án:** Không. Coverage giảm có thể cắt đường source–sink và tạo false negatives. Cần giữ generated code làm context khi cần, xác minh scan health và so cùng scope trước/sau.

### Bài 11. Nâng analyzer và sửa code cùng lúc

Một PR nâng analyzer version, bật rule mới và áp dụng 300 autofixes.

**Câu hỏi:** Khó khăn khi review là gì?

**Đáp án:** Không phân biệt được findings thay đổi do analyzer semantics, rule scope hay code fix. Nên chạy differential trên cùng commit, pin version trong migration hoặc tách nâng analyzer thành thay đổi riêng có baseline.

### Bài 12. False positive và accepted risk

Finding A đã được chứng minh là FP; finding B là SQL injection thật nhưng chưa thể sửa trong release hiện tại.

**Câu hỏi:** Hai finding cần xử lý thế nào?

**Đáp án:** A có thể được suppress hẹp hoặc sửa model với evidence. B cần risk waiver có owner, approver, expiry và mitigation. Không gắn B thành FP để làm xanh dashboard.

### Bài 13. Recipe không idempotent

Chạy recipe lần hai tiếp tục thay đổi 300 file đã sửa ở lần đầu.

**Câu hỏi:** Nên làm gì?

**Đáp án:** Dừng batch và điều tra thứ tự recipes, formatter, generated source, cache invalidation hoặc pattern do recipe tự tạo. Idempotence không chứng minh correctness, nhưng thiếu idempotence cần có giải thích trước khi chạy lặp.

### Bài 14. Resource ownership không rõ

Analyzer báo một method không đóng InputStream parameter.

**Câu hỏi:** Có nên tự động thêm close() trong method?

**Đáp án:** Không trước khi xác định ownership. Caller có thể sở hữu stream và đóng sau; đóng ở callee có thể phá caller. Cần contract/API model và tests cho lifecycle.

### Bài 15. Baseline giảm vì scan timeout

Sau đợt fix, report có ít findings hơn nhưng log cho thấy một analyzer timeout ở nửa số modules.

**Câu hỏi:** Có thể báo migration hoàn tất không?

**Đáp án:** Không. Scan incomplete không thể chứng minh findings đã được sửa. Chạy lại với đủ scope, ghi diagnostics và so cùng rule/profile/commit.

### Bài 16. Revert behavior change

Một behavior change đã deploy và ghi dữ liệu theo format mới; revert code khiến ứng dụng cũ không đọc được dữ liệu.

**Câu hỏi:** Vì sao kế hoạch rollback chỉ dùng Git revert là chưa đủ?

**Đáp án:** Data/schema đã thay đổi và không tương thích ngược. Cần kế hoạch data rollback, dual-read/dual-write hoặc forward-fix; đánh giá trước khi deploy.

### Bài 17. Rename package và reflection

Một codemod đổi package/class references nhưng không sửa string class names được dùng qua reflection.

**Câu hỏi:** Vì sao AST rename có thể vẫn chưa đủ?

**Đáp án:** Reflection strings, config files, serialization names và framework conventions có thể nằm ngoài symbol references mà refactoring engine nhận diện. Cần search bổ sung, integration tests và kiểm tra runtime configuration.

### Bài 18. Chia batch theo 500 dòng

Nhóm chia 10 PR, mỗi PR đúng 500 dòng thay đổi, nhưng một PR chứa caller và callee không đồng bộ.

**Câu hỏi:** Chia như vậy có tốt không?

**Đáp án:** Không nhất thiết. Ranh giới batch nên theo module/owner/rule/dependency tự nhiên và tạo đơn vị build/test được. Kích thước diff không thay thế tính nhất quán.

### Bài 19. CI tự sửa source

CI chạy formatter ở write mode, build pass nhưng không có patch được commit vào PR.

**Câu hỏi:** Điều gì sai về provenance?

**Đáp án:** Artifact được build từ workspace đã sửa, nhưng source trong commit vẫn khác. Nên dùng check mode hoặc tạo patch artifact/commit proposal được review; xác minh artifact gắn đúng source revision.

### Bài 20. Kế hoạch cho legacy module

Một module có 500 style warnings, 40 nullness warnings, 3 SQL injection findings và thiếu tests cho database.

**Câu hỏi:** Nên bắt đầu từ đâu?

**Đáp án:** Chụp baseline/scan health; triage ba SQL findings và bổ sung DB characterization/integration tests; chuẩn hóa style trong PR cơ học riêng; xử lý nullness theo contract; bật new-code gate cho rule đã xác minh. Không để 500 style warnings che rủi ro bảo mật.

## 23. Checklist trước khi merge một batch migration

1. **Mục tiêu:** PR nêu rõ một mục tiêu chính và loại thay đổi?
2. **Baseline:** Commit, JDK, tool/rule versions, scope và scan health trước thay đổi được lưu?
3. **Classification:** Cơ học, autofix, bug fix và behavior change được phân biệt?
4. **Recipe:** Có version, preconditions, postconditions, dry-run và counts?
5. **Scope:** Chỉ sửa targets dự kiến; skipped/failed cases có owner?
6. **AST/types:** Recipe có resolve đúng type/overload/symbol khi semantics phụ thuộc?
7. **Idempotence:** Chạy lại không tiếp tục thay đổi ngoài ý muốn?
8. **Formatting:** Formatter-only changes không trộn logic và có cấu hình pin?
9. **Contract:** Null/default/exception/resource/API/DB behavior được xác định trước?
10. **Tests:** Positive, negative, edge, exception và integration tests phù hợp?
11. **Compatibility:** Source level, target bytecode, public API và consumers được kiểm tra?
12. **Generated/dependency:** Sửa nguồn generator/upstream đúng chỗ, không patch cache?
13. **Suppression:** FP và accepted risk được phân biệt; ngoại lệ có scope/owner/expiry?
14. **Analyzer rerun:** Cùng profile và full required scope; findings mới/biến mất được giải thích?
15. **Build/CI:** Artifact được build từ đúng commit/source; reports và diagnostics được lưu?
16. **Diff review:** Có thể hiểu từng nhóm thay đổi và xác định phần behavior?
17. **Git history:** Commit/PR có thể revert hoặc bisect theo batch?
18. **Rollout:** Có compatibility, feature flag hoặc staged rollout khi rủi ro yêu cầu?
19. **Rollback:** Code, config và data rollback/forward-fix được cân nhắc?
20. **Owner:** Mỗi batch, waiver và unresolved finding có người chịu trách nhiệm?

## 24. Tổng kết

1. **Thay đổi hàng loạt, autofix và behavior changes là những loại rủi ro khác nhau**; phân loại theo tác động thực tế, không theo việc máy hay người tạo diff.
2. **Formatting/import cleanup** nên được tách thành batch cơ học, dùng formatter/version pin và kiểm tra không đổi semantics ngoài dự kiến.
3. **Codemod/recipe** cần preconditions, type/AST resolution, dry-run, scope, idempotence, provenance và postconditions; tự động hóa không thay trách nhiệm review.
4. Những biến đổi như null defaults, requireNonNull, SQL parameterization, try-with-resources, trim/strip và collection API có thể đổi behavior/contract và cần tests phù hợp.
5. **Baseline, characterization tests và tool versions** giúp phân biệt lỗi cũ, regression mới và thay đổi do analyzer/profile.
6. Tách PR/commit theo mục tiêu giúp review, rollback, blame và bisect dễ hơn, nhưng vẫn giữ các thay đổi phụ thuộc trong cùng đơn vị build được.
7. **Findings cần triage theo impact và evidence**; FP, accepted risk, unresolved và not analyzed không được gộp.
8. Generated code, vendored code và dependencies cần xử lý ở đúng nguồn; generated implementation vẫn có thể cần làm analysis context.
9. CI/IDE/build nên phân biệt report, autofix proposal và gate; artifact phải gắn với đúng source commit.
10. Một migration tốt đo cả **findings, coverage, tests, behavior, performance, suppression và khả năng rollback**, không chỉ số cảnh báo giảm.

**Kết luận:** Tách thay đổi hàng loạt, bản sửa tự động và thay đổi hành vi giúp legacy project tiếp nhận phân tích tĩnh theo cách có thể review và kiểm soát. Hãy chuẩn hóa trình bày trong batch riêng, áp dụng codemod sau khi xác minh preconditions và xử lý các bug/contract changes bằng tests cùng review nghiệp vụ. Khi mỗi batch có baseline, provenance, owner, bằng chứng và đường rollback rõ ràng, nhóm có thể giảm nợ chất lượng từng bước mà vẫn bảo vệ hành vi ứng dụng, dữ liệu và khả năng phát hành.
