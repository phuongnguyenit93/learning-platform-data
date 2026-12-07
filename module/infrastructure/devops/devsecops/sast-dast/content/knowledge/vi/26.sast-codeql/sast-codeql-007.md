# Mô hình hóa API ứng dụng và kiểm thử truy vấn tùy chỉnh

Một ứng dụng Java/Spring dùng thư viện nội bộ `com.acme.web.InputGateway` để đọc tham số HTTP và `com.acme.db.RawSqlGateway` để chạy SQL. Khi CodeQL quét repository, những truy vấn bảo mật chuẩn có thể không hiểu ngữ nghĩa **đầu vào không đáng tin** của `readParameter(...)` hay **SQL execution sink** của `executeRaw(...)`. Nếu hai API này nằm trong dependency chỉ có bytecode/không có implementation source, còn khó xác định đường taint qua wrapper. Kết quả “0 SQL injection findings” vì thế có thể là **thiếu mô hình hóa API**, chứ không phải ứng dụng không có SQL injection.

Giải pháp là mô tả chính xác **hợp đồng bảo mật** của API và kiểm nó bằng **truy vấn CodeQL tùy chỉnh**, **mô hình dữ liệu cho thư viện** hoặc cả hai. Mỗi thay đổi phải được thử trên code fixture có đường **unsafe** và **safe**, so đường đi source→sink, kiểm parser/database, giữ metadata phiên bản và chặn false confidence trong CI/CD.

Bài thuộc chương **SAST với CodeQL** của module **DEVSECOPS_SAST_DAST**. Từ mục tiêu phân biệt SAST với DAST, thực hành **Semgrep, CodeQL, ZAP**, đọc/xác minh kết quả, phân tích false positive/false negative và tích hợp vào CI/CD, bài này hướng dẫn từng bước **mô hình hóa API ứng dụng và kiểm thử truy vấn tùy chỉnh**. Ví dụ tập trung Java/Spring; tư duy áp dụng cho ngôn ngữ khác, nhưng **không sao chép nguyên API QL hoặc data-extension schema giữa các ngôn ngữ**.

> **An toàn và độ chính xác:** Tất cả package, code, host, thông tin người dùng và findings đều giả lập trong lab được cấp phép. Các truy vấn QL là ví dụ để người học điều chỉnh, **chưa được biên dịch/chạy trong phạm vi bài viết**; cần pin CodeQL CLI/library version, license và chạy `codeql test run` trước khi dùng làm quality gate. CodeQL API, model packs/data extensions và CLI có thể thay đổi theo phiên bản; luôn đối chiếu tài liệu chính thức của bản đang sử dụng. Không chạy mã dễ bị khai thác trên Internet hoặc gửi dữ liệu nhạy cảm vào dịch vụ phân tích chưa được phê duyệt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **QL query**, **CodeQL library**, **database/extractor**, **query pack**, **model pack/data extension**, **query test** và **SARIF output**.
2. Diễn tả một API theo **source, sink, additional flow/summary, barrier/sanitizer, guard, receiver, argument và return value**.
3. Nhận diện **local dataflow**, **global dataflow**, **taint tracking**, **value-preserving flow** và giới hạn giữa một method/file/service.
4. Viết truy vấn Java/Kotlin trên **modular dataflow API**, gồm `DataFlow::ConfigSig`, `DataFlow::Global<...>`, `TaintTracking::Global<...>` và `PathGraph`.
5. Nhìn thấy vì sao phân tích chỉ dựa `MethodAccess.getMethod().hasName(...)` dễ tạo false positives/false negatives.
6. Tạo mô hình API Java cho **return value source**, **argument sink** và **flow qua thư viện ngoài source**.
7. Phân biệt **extension rows** cho các truy vấn có hỗ trợ `sourceModel`/`sinkModel`/`summaryModel` với logic của **custom QL query**, tránh giả định chúng tự gắn vào mọi query.
8. Tổ chức `qlpack.yml`, `.qlref`, test fixture `.java`, `.expected` và `.actual` để kiểm truy vấn tự động.
9. Thử **positive, negative, alias, overload, wrapper, nested, async và cross-file cases** theo đúng phạm vi cần bảo vệ.
10. Chẩn đoán findings bị thiếu do **extractor, pack resolution, model signature, threat kind, call resolution, dataflow, scope, query metadata hoặc report ingestion**.
11. Đọc path query để triage root cause và sửa đúng, không coi suppression/biến mất khỏi SARIF là verified fix.
12. Thiết kế CI/CD gate tách **query tests**, **model coverage**, **database quality**, **SAST findings** và **runtime DAST checks**.

## 2. Phân biệt ba công việc tưởng giống nhau

| Công việc | Câu hỏi | Ví dụ đầu ra | Không tự đảm bảo |
|---|---|---|---|
| **Viết custom QL query** | Ta muốn phát hiện kiểu code/risk path nào? | `MyQuery.ql` trả result/path | Dependency framework chưa chắc được mô hình |
| **Mô hình hóa API/library** | Method nào là source, sink, summary hay barrier? | QL model hoặc data-extension rows | Mọi query tự hiểu model nếu không tiêu thụ đúng predicate/kind |
| **Kiểm thử query/model** | Unsafe fixture báo đúng, safe fixture không báo? | `.expected` so với `.actual` bằng `codeql test run` | Toàn bộ production app không còn lỗi |
| **Phân tích source thực** | Database có đúng code/build/dependency và query pack? | BQRS/SARIF + extraction logs | Runtime policy, gateway/roles/tenant |
| **DAST/API tests** | API có xử lý đúng danh tính/fixture khi chạy? | HTTP assertions/ZAP report | Mọi codepath chưa được kích hoạt |

Một custom query có thể **tự định nghĩa source/sink** cho API đặc thù, trong khi model pack có thể **mở rộng các thư viện CodeQL/query chuẩn** qua extensible predicates. Hai cách có mục tiêu trùng nhau ở một số trường hợp nhưng **không thay thế tự động** cho nhau. Cần xác nhận query đang dùng những mô hình nào.

### 2.1. Mô hình và kết quả là những đối tượng khác nhau

- `sourceModel` nói method trả ra dữ liệu có nguồn gốc có thể không đáng tin; không phải một finding.
- `sinkModel` nói argument nguy hiểm khi có input phù hợp; không phải bằng chứng vulnerability.
- `summaryModel` nói có khả năng dòng dữ liệu đi từ input sang output; không tự xác định nguy cơ.
- `barrierModel`/guard nói dữ liệu bị chặn theo một property đã review; mô hình sai có thể **che lỗ hổng**.
- `QL query` nối các khái niệm theo giả thuyết về một loại weakness.
- `Query test` kiểm kết quả trên fixture, không kết luận tự động cho mọi ứng dụng.
- `SAST finding` là cảnh báo cần review, không phải exploit đã được xác nhận.
- `DAST evidence` có thể cho thấy behavior runtime nhưng phụ thuộc target/auth/coverage.

## 3. Bức tranh tổng thể: từ source code tới bảo mật thực

```mermaid
flowchart TD
    A["Repo Java/Spring\nexact commit"] --> B["Build/extraction\nCodeQL database"]
    L["QL libraries\npinned version"] --> C["Queries + models"]
    M["Application API contracts\nsource/sink/summary/barrier"] --> C
    B --> D["CodeQL analyze"]
    C --> D
    T["Synthetic unit fixtures\npositive/negative"] --> U["codeql test run"]
    C --> U
    U --> G{"Query/model tests pass?"}
    D --> R["BQRS/SARIF\npaths & alerts"]
    G --> H["CI query quality gate"]
    R --> I["Triage + remediation"]
    I --> J["Corrected source + retest"]
    J --> D
    Z["ZAP/API DAST\nstaging auth + fixtures"] --> K["Runtime security evidence"]
    H --> Q["Aggregate release verdict"]
    K --> Q
    I --> Q
```

**Tiền điều kiện:** Database được tạo từ đúng revision và **mã cần kiểm đã thực sự được trích xuất**. Truy vấn hoàn hảo không thể phát hiện code chưa có trong database hoặc không nằm trong call graph được mô hình.

## 4. Tình huống lab: API application-specific gây mù mô hình

Một nhóm sử dụng API trừu tượng hóa HTTP input và raw SQL:

```java
// com/acme/web/InputGateway.java — API contract giả lập.
package com.acme.web;

public interface InputGateway {
    String readParameter(String key);
}
```

```java
// com/acme/db/RawSqlGateway.java — API contract giả lập.
package com.acme.db;

public interface RawSqlGateway {
    void executeRaw(String sql);

    // Ở API thật, prepared form cần cơ chế bind values riêng.
    void executePrepared(String sqlWithPlaceholders, Object... values);
}
```

Ứng dụng gọi qua service:

```java
package com.acme.app;

import com.acme.web.InputGateway;
import com.acme.db.RawSqlGateway;

public final class OrderSearchService {
    private final InputGateway input;
    private final RawSqlGateway sql;

    public OrderSearchService(InputGateway input, RawSqlGateway sql) {
        this.input = input;
        this.sql = sql;
    }

    // UNSAFE fixture — chỉ chạy trong lab được cô lập.
    public void searchUnsafe() {
        String name = input.readParameter("name");
        String query =
            "SELECT id FROM orders WHERE name = '" + name + "'";
        sql.executeRaw(query);
    }

    // SAFE đối với kiểu SQL injection qua *giá trị* name.
    public void searchPrepared() {
        String name = input.readParameter("name");
        sql.executePrepared(
            "SELECT id FROM orders WHERE name = ?", name);
    }
}
```

Trong lab, ta định nghĩa **hợp đồng**: `readParameter` nhận HTTP input chưa tin cậy; `executeRaw` chuyển chuỗi thành cú pháp SQL, nên argument 0 là SQL injection sink; `executePrepared` bind argument theo JDBC semantics thực, không ghép input vào cú pháp SQL. Nếu implementation `executePrepared` thực tế chỉ tự nối chuỗi, “safe fixture” không còn safe: phải review implementation và integration test.

### 4.1. Risk path cần mô hình

```text
InputGateway.readParameter("name")
         ↓ untrusted return value
String name
         ↓ string concatenation / taint propagation
String query
         ↓ argument 0
RawSqlGateway.executeRaw(query)
         ↓ SQL execution
      SQL injection candidate
```

Positive case yêu cầu phát hiện một đường từ return value source sang argument sink. Negative case dùng `executePrepared` không được match bởi **query chỉ nhắm raw SQL sink**. Đường mã thật có thể đi qua Controller→Service→Repository, alias interface hoặc dependency compiled.

### 4.2. Ba lớp lỗi phải phân biệt

1. **Code/behavior có lỗ hổng:** `executeRaw` thực sự ghép SQL từ user input.
2. **Mô hình của scanner còn thiếu:** không nhận `readParameter` là remote source hoặc `executeRaw` là SQL sink.
3. **Query/CI không hoạt động đúng:** QL không compile, database thiếu class, test baseline sai hoặc SARIF upload fail.

Không được suy “không có lỗi” từ tình huống (2) hoặc (3).

## 5. CodeQL database và chất lượng trích xuất

CodeQL phân tích **database** được extractor tạo từ source/build, không đơn giản đọc text search. Với Java, quá trình build/extraction, classpath, generated code, annotations và dependency resolution ảnh hưởng những entities/calls xuất hiện.

### 5.1. Các lớp dữ liệu trong quá trình phân tích

| Lớp | Thành phần | Dấu hiệu cần kiểm |
|---|---|---|
| Repository | Commit, branch, source roots | Đúng version? Có multi-module? |
| Build/extractor | Maven/Gradle/Javac, dependencies | Build hoàn thành? Generated code có được trích xuất? |
| CodeQL database | Entities, AST, methods, calls, flow facts | Class/method mong muốn có tồn tại trong DB? |
| QL packs | CodeQL libraries và custom query dependencies | Version/pack resolution có tương thích? |
| Custom model packs | Extension rows cho library APIs | Có được load và áp đúng predicates/kinds? |
| Query evaluation | AST/QL predicates, path modules | Có compile, chạy, tạo result đúng? |
| Reporting | BQRS/SARIF, GitHub/code scanning | Có ingestion, dedup, filtering, suppressions? |

### 5.2. Database được tạo từ **đúng build**

Ví dụ lệnh minh họa chạy trong lab Java, với wrapper Maven giả sử tồn tại:

```bash
# Dùng đúng CodeQL CLI/license đã được phê duyệt.
codeql version
codeql database create ./codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"
```

**Lưu ý:** Cú pháp tham số `--language` và khả năng build mode phụ thuộc CLI; kiểm `codeql database create --help` của phiên bản đã pin. Ví dụ không chạy thật và không chứng minh DB đã được tạo. Nếu build còn code cần test sinh bởi annotation processor, phải kiểm nó có thực sự nằm trong extracted DB. Không chạy build scripts từ PR không tin cậy với token production hoặc privileged runner.

### 5.3. “Database created” không tự nghĩa đầy đủ

Một database có thể tạo thành công khi:

- Build đang ở profile khác với production.
- Module chứa controller bị bỏ khỏi reactor.
- Annotation processing/generation bị disable.
- Classpath thiếu dependency khiến method resolution kém chính xác.
- Code ở service khác repo chưa được phân tích.
- Precompiled library chỉ còn signatures hoặc summaries do models cung cấp.
- Kotlin bytecode view/Java AST khác syntactic source cần query.
- Query pack yêu cầu library version không tương thích với database/CLI.

Điều cần làm: **smoke query** xác nhận types/methods mà model cần đều được trích xuất, rồi mới chạy security query.

## 6. Giới thiệu QL trên Java AST: truy vấn cấu trúc trước

QL là ngôn ngữ truy vấn các facts của CodeQL database. Một query có thể chọn **AST elements**, lọc theo method signature và trả location/message.

### 6.1. Query tìm call đến API nội bộ

```ql
/**
 * @name Calls to raw SQL application gateway
 * @description Lists uses of the application raw SQL API for review.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/example/raw-sql-call
 */
import java

from MethodAccess call
where
  call.getMethod().hasName("executeRaw") and
  call.getMethod().getDeclaringType()
    .hasQualifiedName("com.acme.db", "RawSqlGateway")
select call, "Review this use of RawSqlGateway.executeRaw."
```

Đây là **structural candidate query**: nó tìm lời gọi tới API raw SQL, dù argument là string literal an toàn. Vì vậy không nên đặt severity critical hoặc tuyên bố user-tainted SQL injection chỉ dựa vào nó.

### 6.2. Vì sao lọc theo method name là chưa đủ?

```java
class AuditGateway {
    void executeRaw(String message) {
        System.out.println(message);
    }
}
```

Nếu chỉ dùng `getMethod().hasName("executeRaw")`, tool có thể báo nhầm `AuditGateway`, dù chỉ ghi log. Cần xét:

- Package và declaring type cụ thể.
- Signature/overload và parameter index.
- Receiver type, interface/implementation và subclasses khi phù hợp.
- Method modifiers/annotations nếu chúng xác định semantics.
- Call được resolve tới method nào trong CodeQL DB.
- API wrapper có nhiều version khác nhau hay không.

Ngược lại, lọc quá chặt theo một declaring type có thể bỏ sót override/proxy nếu call resolution/trừu tượng hóa khác. Đây là **test-case của model**, không phải lý do nới lỏng tất cả sink theo tên hàm.

### 6.3. `@kind problem` vs `@kind path-problem`

- `problem`: alert gắn một vị trí/điều kiện, thường dùng structural query.
- `path-problem`: alert có **source–sink path** cần mô tả qua `PathNode`/`PathGraph` và `select` đúng format.
- Metadata `@id`, `@name`, `@description`, `@problem.severity`, `@precision`, tags và security severity phải phù hợp mục tiêu; nhiều hệ reporting dùng chúng để phân loại.

Query biên dịch được nhưng metadata/path select sai có thể làm kết quả báo cáo/SARIF không hoạt động như mong đợi. Hãy test **query evaluation và report ingestion** riêng.

## 7. Dataflow: truyền giá trị khác truyền tính không đáng tin

CodeQL Java/Kotlin có các libraries dataflow/taint. **Dataflow** thường mô hình các đường truyền giá trị, **taint tracking** còn cho phép lan truyền qua biến đổi không giữ nguyên giá trị, chẳng hạn string concatenation.

### 7.1. Hai dòng code có semantics khác nhau

```java
String a = untrusted;
String b = a;                 // Value-preserving step.
String c = "prefix-" + a;     // Taint may propagate; value changed.
```

Một query dùng `DataFlow::Global<...>` (value flow) có thể không theo các biến đổi như query `TaintTracking::Global<...>`. Injection thường cần **taint tracking**, vì dữ liệu người dùng hay được nối/format/sanitize/chuyển kiểu trước sink.

### 7.2. Local và global

```ql
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

// Đây là minh họa cách gọi predicate, không phải query hoàn chỉnh.
// DataFlow::localFlow(sourceNode, sinkNode)
// TaintTracking::localTaint(sourceNode, sinkNode)
```

- **Local dataflow:** nằm trong một method/callable, thường nhanh và chính xác hơn.
- **Global dataflow:** có thể theo qua methods/calls, cần nhiều tính toán và models.
- **Local taint:** thêm non-value-preserving propagation trong local scope.
- **Global taint:** qua nhiều methods/library summaries theo khả năng engine/language.

Một global flow không tự đi xuyên **microservices HTTP/queue** như thể tất cả là một chương trình. Models/schema/contract và runtime tests phải nối các boundaries ấy.

### 7.3. Node biểu diễn cái gì?

`DataFlow::Node` là đối tượng trong graph dữ liệu, có thể ánh xạ tới expression hoặc parameter:

```ql
// Các API hiện đại thường gặp:
DataFlow::exprNode(someExpr)
DataFlow::parameterNode(someParameter)

// Trên node:
node.asExpr()
node.asParameter()
```

Không phải mọi node đều là `Expr`. Việc ép `source.asExpr()` đối với parameter-only node có thể khiến query bỏ sót path. Muốn mô hình parameter đầu vào của một handler, cân nhắc `parameterNode`/framework source classes thay vì giả định một expression call.

## 8. Viết path query Java theo modular API

Modular dataflow API dùng signature module `DataFlow::ConfigSig` với `isSource` và `isSink`, có thể mở rộng bằng `isBarrier` hoặc `isAdditionalFlowStep` tùy trường hợp. Mẫu dưới mô hình trực tiếp **API nội bộ giả lập**. Đây là một custom query riêng, không phụ thuộc file model pack.

### 8.1. Ví dụ QL source→sink

```ql
/**
 * @name Untrusted input reaches custom raw SQL API
 * @description Tracks input read by the custom gateway into raw SQL.
 * @kind path-problem
 * @problem.severity error
 * @security-severity 8.0
 * @precision medium
 * @id java/example/input-to-raw-sql
 * @tags security external/cwe/cwe-089
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module CustomSqlConfig implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      call.getMethod().hasName("readParameter") and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("com.acme.web", "InputGateway") and
      source.asExpr() = call
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().hasName("executeRaw") and
      call.getMethod().getDeclaringType()
        .hasQualifiedName("com.acme.db", "RawSqlGateway") and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module CustomSqlFlow = TaintTracking::Global<CustomSqlConfig>;

import CustomSqlFlow::PathGraph

from CustomSqlFlow::PathNode source, CustomSqlFlow::PathNode sink
where CustomSqlFlow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Untrusted HTTP input from $@ reaches raw SQL execution.",
  source.getNode(), "this source"
```

**Cách đọc:** `isSource` gắn return expression của `readParameter(...)` là input untrusted; `isSink` gắn argument 0 của `executeRaw(...)` là vùng nhạy cảm; `TaintTracking::Global` tìm đường có thể truyền taint; `PathGraph` trình bày từng bước trong path finding. Cần compile/test với CLI và CodeQL library version thật trước khi coi là query chạy được.

### 8.2. Vì sao query demo không phải rule production đã hoàn chỉnh?

- `getDeclaringType().hasQualifiedName` có thể không khớp mọi override/interface proxy. Test call resolution với implementation classes.
- Chỉ bắt đúng API và method names đã liệt kê; overload khác phải được kiểm.
- Không mô hình source từ `@RequestBody`, header, path variable, queue consumer.
- Không xác thực `InputGateway` thực sự đọc untrusted input trong mọi deployment.
- Không chứng minh `executeRaw` luôn thực thi raw SQL thay vì internally bind parameter.
- Không biết encoding, parameter binding hoặc context-specific sanitization theo API khác.
- Không tách reachable branch/authorization guards hoặc runtime feature flags.
- Không tự xuyên qua service boundary/message broker hoặc missing dependency extraction.
- Nếu một model có sẵn của built-in queries khác query này, nó **không tự sửa** nguồn/sink do query này tự định nghĩa.
- Có thể sinh false positives nếu một flow chưa khả thi hoặc source đã được chứng minh an toàn theo threat model.

Đó là lý do đi tiếp tới **fixture-based query tests** và model review.

### 8.3. `DataFlow::Global` thay `TaintTracking::Global` khi nào?

Dùng **value-preserving flow** khi vấn đề đòi xác định *chính giá trị* có đi tới đích hay không. Dùng **taint** khi nguy cơ vẫn tồn tại sau những phép biến đổi như nối string hoặc format. Nhưng taint rộng có thể tăng noise. Hãy so hai lựa chọn bằng positive và negative fixtures, không chỉ vì query taint tạo nhiều findings hơn.

## 9. Thêm guard, barrier và custom flow step đúng chỗ

Hai extension points thường được nhắc tới trong config:

- `isBarrier(DataFlow::Node node)`: nếu node là điểm dừng lan truyền theo giả thuyết cụ thể.
- `isAdditionalFlowStep(DataFlow::Node from, DataFlow::Node to)`: bổ sung edge mà model mặc định thiếu.

### 9.1. Rủi ro của barrier quá rộng

Giả sử code:

```java
String name = input.readParameter("name");
String normalized = name.trim();       // Not a SQL sanitizer!
sql.executeRaw("... '" + normalized + "'");
```

Nếu custom model đánh dấu `trim()` là barrier, query sẽ không thấy SQLi dù nó tồn tại. `trim` chỉ bỏ whitespace ở đầu/cuối, **không biến dữ liệu thành SQL-safe**.

Ví dụ khác: `HtmlUtils.htmlEscape(input)` có thể có ý nghĩa ở HTML text context, **không làm input an toàn cho SQL command**. Sanitizer phải gắn đúng **risk kind/context**, không chỉ tên hàm nghe an toàn.

### 9.2. Chặn taint nhờ parameter binding là thuộc tính sink/API

Với `executePrepared("... ?", name)`, việc giá trị trở thành **bound parameter** nên làm nó không tham gia cú pháp SQL. Đừng viết barrier tổng quát cho mọi String đi qua `executePrepared` rồi coi biến đó sạch khi dùng vào SQL raw hoặc HTML sau đó. Mô hình đúng hơn thường là **không coi bound-value argument của prepared API là SQL syntax sink**.

### 9.3. Không tự tạo edge A→B vì chúng có cùng tên biến

Một `summaryModel` hoặc `isAdditionalFlowStep` nói input từ method có thể đến output. Chỉ thêm edge khi có bằng chứng từ implementation/contract. Nếu thêm “mọi argument→mọi return” cho toàn bộ class, false positives và chi phí tính toán có thể tăng rất lớn.

### 9.4. Barriers khác guards

Một validator trả boolean như `isSafeIdentifier(x)` chỉ chặn một đường **nếu control flow bảo đảm** đường đó luôn pass validation trước sink. Không coi nó là sanitizer biến đổi giá trị. `barrierGuardModel`/guard modeling có semantics theo branch và framework; cần test hai chiều điều kiện (`true`/`false`), exception path và bypass.

## 10. Viết model cho thư viện ngoài source: data extensions

Khi API nằm trong dependency không có implementation source, có thể dùng **data extensions** để cung cấp models cho CodeQL libraries/queries có hỗ trợ các extensible predicates. Tài liệu chính thức cho Java/Kotlin hiện trình bày format dưới dạng **JSON hoặc YAML** và nhấn mạnh khả năng thay đổi khi API model customization còn trong giai đoạn beta; phiên bản và schema phải được pin, test và review.

### 10.1. Các loại model thường dùng trong Java/Kotlin

| Predicate (khái niệm) | Mục đích | Rủi ro nếu sai |
|---|---|---|
| `sourceModel` | Xác định method/API tạo dữ liệu tainted | Bỏ source gây false negative |
| `sinkModel` | Xác định vị trí dùng input có nguy cơ | Bỏ sink gây false negative, sink quá rộng gây false positive |
| `summaryModel` | Mô hình flow qua thư viện không thấy body | Edge thiếu gây FN, edge thừa gây FP |
| `barrierModel` | Dừng dataflow với API làm sạch thực | Barrier giả che lỗ hổng |
| `barrierGuardModel` | Guard chặn taint theo điều kiện | Model sai branch tạo FN/FP |
| `neutralModel` | Mô tả neutral/override một số auto-generated summaries theo cơ chế hiện hành | Có thể vô hiệu summary cần thiết nếu áp sai |

Cần phân biệt **kết quả của standard query tiêu thụ model** với **custom query tự viết isSource/isSink**: hai đường cấu hình không tự hợp nhất nếu không được nối trong QL library.

### 10.2. Schema Java models-as-data

Trong tài liệu Java/Kotlin, data extension dùng `extensions` chứa các object `addsTo.pack` và `addsTo.extensible`; `data` là danh sách tuples đúng số cột. Các signatures hiện được mô tả như sau:

```text
sourceModel(package,type,subtypes,name,signature,ext,output,kind,provenance)
sinkModel(package,type,subtypes,name,signature,ext,input,kind,provenance)
summaryModel(package,type,subtypes,name,signature,ext,input,output,kind,provenance)
barrierModel(package,type,subtypes,name,signature,ext,output,kind,provenance)
barrierGuardModel(package,type,subtypes,name,signature,ext,input,acceptingValue,kind,provenance)
neutralModel(package,type,name,signature,kind,provenance)
```

**Đừng chuyển nguyên tuple này sang JavaScript/Python model pack:** các ngôn ngữ có predicate schema khác. Trong Java/Kotlin, `Argument[0]` nghĩa argument đầu tiên (chỉ số 0); `Argument[this]` là receiver; `ReturnValue` là giá trị trả về. Type signature dùng tên kiểu đã được chuẩn hóa theo quy tắc parser/modeling, phải xác minh overload/generics/varargs thực.

## 11. Data-extension source và sink cho API nội bộ

Ví dụ dưới được thiết kế theo cấu trúc data extensions của **CodeQL Java/Kotlin**, với hai loại model riêng. Nó minh họa cách mở rộng queries có hỗ trợ các predicates `sourceModel`/`sinkModel`; khác với việc tự viết `isSource`/`isSink` trong query mục 8.

### 11.1. File `models/acme-apis.yml` (mẫu cần kiểm bằng CodeQL CLI thực)

```yaml
extensions:
  - addsTo:
      pack: codeql/java-all
      extensible: sourceModel
    data:
      - ["com.acme.web", "InputGateway", true,
         "readParameter", "(String)", "",
         "ReturnValue", "remote", "manual"]

  - addsTo:
      pack: codeql/java-all
      extensible: sinkModel
    data:
      - ["com.acme.db", "RawSqlGateway", true,
         "executeRaw", "(String)", "",
         "Argument[0]", "sql-injection", "manual"]
```

### 11.2. Đọc từng cột của source model

| Cột | Giá trị trong ví dụ | Nghĩa |
|---|---|---|
| package | `com.acme.web` | Java package khai báo API |
| type | `InputGateway` | Class/interface chứa method |
| subtypes | `true` | Có áp model tới các overrides theo schema hiện hành |
| name | `readParameter` | Method name |
| signature | `(String)` | Kiểu tham số, cần khớp overload |
| ext | `""` | Trường extension dành riêng theo schema, để trống trong ví dụ |
| output | `ReturnValue` | Giá trị trả về method là source |
| kind | `remote` | Threat model liên quan remote user input |
| provenance | `manual` | Model do người viết/duyệt |

**Không đồng nhất `true` với “mọi method có tên readParameter đều là source”.** Nó liên quan override/subtype của method đã được định danh; type/package/signature và query runtime vẫn quyết định model có áp hay không.

### 11.3. Đọc sink model

| Cột | Giá trị | Nghĩa |
|---|---|---|
| package/type | `com.acme.db` / `RawSqlGateway` | API đang được mô hình |
| name/signature | `executeRaw` / `(String)` | Định danh overload |
| input | `Argument[0]` | Tham số SQL raw đầu tiên |
| kind | `sql-injection` | Loại sink mà query injection liên quan có thể tiêu thụ |
| provenance | `manual` | Origin của model |

Một sink SQL injection phải là vị trí mà input **thật sự tham gia cú pháp SQL**. Nếu `executeRaw` thực ra chuẩn bị statement và bind giá trị, mô hình này tạo false positive; nếu `executePrepared` nội bộ lại nối chuỗi nguy hiểm, nó cũng cần review riêng.

### 11.4. Giới hạn tích hợp quan trọng

**Data-extension row không phải magic hook của mọi QL query.** Việc áp mô hình phải thỏa:

1. Extension đúng target pack/library version (ở đây `codeql/java-all`).
2. CodeQL workflow thực sự tải/apply model pack.
3. Query được chọn **sử dụng thư viện/predicate/threat model liên quan**.
4. Call trong database khớp package/type/method/signature và dispatch assumptions.
5. Không có barrier/flow semantics khác chặn hoặc che kết quả.
6. Model không bị version mismatch, error hoặc bị bỏ qua trong scan.

Nếu bạn có custom query chỉ viết:

```ql
predicate isSource(DataFlow::Node src) {
  src.asExpr() instanceof StringLiteral
}
```

thì việc thêm `sourceModel(..., remote, ...)` **không làm query đó tự đổi source**. Phải dùng lớp API QL/model tương thích hoặc định nghĩa sources trong custom config sao cho query đọc được model.

## 12. Mô hình luồng qua dependency: `summaryModel`

Một dependency có thể tạo wrapper:

```java
// API giả của thư viện được build/đóng gói bên ngoài.
package com.acme.text;

public interface TextTransforms {
    String normalize(String value);
}
```

Nếu CodeQL không thấy implementation và không có summary, analyzer có thể **mất đường taint** khi dữ liệu đi qua `normalize`. Một summary đúng ngữ nghĩa cho `trim`/normalize thông thường có thể truyền taint từ argument sang return.

### 12.1. File model bổ sung

```yaml
extensions:
  - addsTo:
      pack: codeql/java-all
      extensible: summaryModel
    data:
      - ["com.acme.text", "TextTransforms", true,
         "normalize", "(String)", "",
         "Argument[0]", "ReturnValue", "taint", "manual"]
```

Với `summaryModel`, tuple có **input** và **output**. `taint` cho biết đặc tính không đáng tin tiếp tục đi qua một chuyển đổi không nhất thiết giữ nguyên giá trị. Đây là mô hình **cho method đã được xác minh không loại bỏ nguy cơ**, không phải tự động coi mọi hàm normalize đều giữ nguyên taint.

### 12.2. Cách xác minh đường qua wrapper

```java
String value = input.readParameter("name");
String normalized = transforms.normalize(value);
sql.executeRaw("... '" + normalized + "'");
```

Làm hai runs/cặp fixtures cùng version:

- **Without model:** ghi finding/path thực có hay không.
- **With summaryModel:** ghi có xuất hiện path qua `normalize` không.
- **Safe negative:** `executePrepared("... ?", normalized)` vẫn không được báo raw SQL sink.
- **Wrong API negative:** `SafeTextTransforms.normalize` không bị kéo vào nếu không thuộc target type.

Nếu trước và sau model không khác nhau, đừng vội kết luận model không cần thiết: analyzer có thể đã có flow summary mặc định, implementation source được extract, hoặc model pack chưa được load. Xem log và query debug để biết.

### 12.3. Receiver và container semantics

Không phải mọi method truyền taint từ argument 0 sang return. Với `instance.method(arg)`, một số nguồn flow tới từ **receiver** (`Argument[this]`); collection, stream/lambda, optional, map có thể có access paths như `Element`/`Parameter`/`ReturnValue`. Không dùng quy tắc “mọi tham số → mọi kết quả” để giả lập mọi dependency.

## 13. `barrierModel`, `barrierGuardModel` và `neutralModel` phải cực kỳ thận trọng

### 13.1. Barrier: chỉ khi có bảo vệ thực sự cho risk kind

Một model barrier có thể phù hợp nếu API loại bỏ dữ liệu có khả năng gây hại **theo đúng loại weakness**. Ví dụ được tài liệu CodeQL Java mô tả là `File.getName()` như một barrier cho một kiểu **path injection** theo semantics file name, không phải barrier SQLi hay XSS tổng quát.

Nếu lập model:

```text
Input: untrusted URL parameter
  → htmlEscape
  → raw SQL sink
```

thì `htmlEscape` **không** có nghĩa SQL injection được ngăn. Một model barrier toàn cục có thể làm security query bỏ lỗ hổng.

### 13.2. Guard model: kết quả boolean và branch-specific semantics

Ví dụ một API:

```java
if (SafePathChecker.isApprovedRoot(userPath)) {
    fileStorage.read(userPath);
}
```

Chỉ xem đây là guard khi:

- Kiểm tra thực sự kiểm root/symlink/traversal theo threat model.
- Điều kiện `true/false` đúng hướng.
- Không có alias/mutation giữa validation và use (TOCTOU).
- Có cách xử lý exceptions, null, encoding và normalized paths.
- Có negative fixture bypass và positive safe test.

Một boolean `isApprovedRoot` không tự được tin vì tên method. `barrierGuardModel` theo schema có cột `acceptingValue` và `input`; phải xác minh branch semantics bằng fixture **trên engine/version đang dùng**.

### 13.3. Neutral model: bỏ auto summary thiếu tin cậy

Theo tài liệu Java, `neutralModel` có thể dùng để chỉ một API trung tính với flow và trong một số trường hợp **manual neutral model ghi đè generated summary**. Đây là một can thiệp có thể làm **mất đường taint** vốn được tự suy. Phải có mã nguồn/API contract và fixture chứng minh.

### 13.4. Test bắt buộc trước khi đưa barrier/neutral vào production

| Test | Ý nghĩa |
|---|---|
| Unsafe input không qua sanitizer/guard | Query phải tìm đường đến sink |
| Safe input qua sanitizer hợp lệ | Query không nên báo theo claim đó |
| Sanitizer sai context (HTML escape cho SQL) | **Vẫn phải báo SQLi** |
| Guard đảo điều kiện | Path unsafe không được bị ẩn |
| Guard thay đổi value nhưng thiếu canonicalization | Không được tự pass |
| Alias/callback biến đổi sau guard | Theo lại dataflow và state |
| Model version đổi | Không làm biến mất positive fixture |

Nếu thêm một model làm **mọi cảnh báo biến mất**, đó là tín hiệu điều tra nghiêm túc, không mặc định “false positives đã được sửa”.

## 14. CodeQL model pack: đóng gói và nạp vào query analysis

Một data-extension YAML không tự áp dụng nếu workflow không biết nạp nó. **Model pack** khác **query pack** ở mục đích và metadata.

### 14.1. Query pack vs model pack

| Thuộc tính | Query pack | Model pack |
|---|---|---|
| Chứa | `.ql`/`.qll`, query suite, metadata | Data extensions `.yml`/`.json` |
| Mục đích | Định nghĩa câu hỏi và quy tắc tìm finding | Bổ sung facts về APIs/frameworks cho các query tương thích |
| Dependencies | Thường phụ thuộc CodeQL libraries/query packs | Theo mô hình pack hiện hành, model pack không khai dependencies |
| Cơ chế | CLI compile/evaluate query | Data extensions inject vào target library extensible predicates |
| Kiểm thử | `codeql test run` với fixture + expected | Model loading + query/tests + path assertions |
| Rủi ro chính | Query sai, FP/FN, metadata/report | Signature/pack mismatch, model sai, dataflow bị cắt/mở rộng |

### 14.2. Cấu trúc một model pack minh họa

```text
codeql-models/
  qlpack.yml
  models/
    acme-apis.yml
    acme-transforms.yml
```

Một `qlpack.yml` có thể có các trường:

```yaml
name: acme/security-api-models
version: 0.1.0
library: true
extensionTargets:
  codeql/java-all: "~1.2.3"
dataExtensions:
  - models/**/*.yml
```

**Quan trọng:** `~1.2.3` là **version range giả để minh họa cấu trúc**, không phải version `codeql/java-all` mà dự án thật đang dùng. Phải lấy pack version từ dependency graph/lockfile và cấu hình range tương thích. Nếu target range sai, extension không áp vào queries dù file YAML đúng. Model pack có thể có nhiều extension target tùy tài liệu/phiên bản.

### 14.3. Nạp model pack vào analysis

CodeQL CLI có thể nhận model packs khi phân tích database:

```bash
# Lệnh minh họa, tên pack/version giả và cần có môi trường phù hợp.
codeql database analyze ./codeql-db-java \
  acme/security-queries@0.1.0 \
  --model-packs=acme/security-api-models@0.1.0 \
  --format=sarif-latest \
  --output=artifacts/custom-model-results.sarif
```

Lệnh chỉ có ý nghĩa khi cả query/model packs tồn tại, version phù hợp, access to registry/search path được cấu hình, đúng quyền license và database hợp lệ. Dùng `codeql database analyze --help` của CLI đã pin để xác nhận các options cụ thể.

### 14.4. Đừng tưởng mọi custom query nhận model pack cùng cách

Nếu custom query mục 8 tự match `InputGateway.readParameter` và `RawSqlGateway.executeRaw`, nó có thể tìm path **dù không có model pack**, tùy CodeQL extraction/flow. Nếu built-in Java SQL injection query nhận data-extension models, kết quả có thể xuất hiện khi nạp model pack. Do đó cần **hai bộ kiểm**:

1. **Custom QL query test:** query tự đặt source/sink đúng chưa?
2. **Model integration test:** model pack thực sự thay đổi đường flow trong supported built-in queries hay không?

Nếu muốn query tùy chỉnh dùng models-as-data, hãy thiết kế QL sao cho nó tham chiếu phù hợp đến extensible predicates/source–sink abstractions được thư viện hỗ trợ; đừng mặc định chúng tự gắn vào mọi `isSource`.

## 15. Test case matrix: query và model phải bị thử ở đường xấu lẫn đường an toàn

Một bộ kiểm chỉ có `unsafe()` phát hiện đúng có thể vẫn chứa false positives nặng. Ngược lại, chỉ có `safe()` không cảnh báo có thể do scanner **không hoạt động**.

### 15.1. Ma trận test cho SQL input model

| Case | Code fixture | Expected theo query `input-to-raw-sql` | Loại lỗi phát hiện được |
|---|---|---|---|
| `T01` | Source→`executeRaw` trực tiếp | DETECT | Source/sink basic |
| `T02` | Source→concat SQL→`executeRaw` | DETECT | Taint non-value-preserving |
| `T03` | Source→helper trong cùng file→sink | DETECT nếu global flow là yêu cầu | Interprocedural |
| `T04` | Source→helper ở file khác→sink | DETECT nếu capability là bắt buộc | Cross-file |
| `T05` | Source→`normalize` dependency→sink | DETECT khi summary valid | Missing library flow |
| `T06` | Source→`executePrepared` đúng | NO_DETECT | FP từ sink model quá rộng |
| `T07` | `executeRaw` nhận literal constant | NO_DETECT theo taint claim | FP về nguồn |
| `T08` | `AuditGateway.executeRaw` | NO_DETECT | Type/name collision |
| `T09` | Overloaded `executeRaw(String,Options)` | Rà policy và model riêng | Method signature |
| `T10` | Interface override/proxy | DETECT nếu mô hình cam kết hỗ trợ | Dispatch/type resolution |
| `T11` | Source khác như `readHeader` | NOT_APPLICABLE hoặc DETECT nếu đã model | Source inventory |
| `T12` | HTML escaping nhưng raw SQL sau đó | DETECT | Invalid sanitizer barrier |
| `T13` | Safe typed SQL builder | NO_DETECT nếu thực sự bind | Safe control |
| `T14` | Code nằm ngoài extracted database | INCONCLUSIVE, **không PASS** | Extraction coverage |
| `T15` | Model pack không được nạp | INCONCLUSIVE integration | Config/pack loading |
| `T16` | Wrapper qua queue/service khác | NOT_COVERED trừ khi có mô hình/test bổ trợ | Service boundary |

Expected phải được review theo **vulnerability claim và tool capability**, không gán DETECT cho đường bất khả thi chỉ để có nhiều tests xanh.

### 15.2. Ma trận cho API authorization khác SQLi

API như `DocumentRepository.findById(id)` không tự là lỗ hổng. Nếu caller đang authenticated VIEWER nhưng không kiểm owner/tenant, rủi ro **BOLA** có thể tồn tại. Một QL query tìm call tới `findById` có thể hữu ích để review, nhưng:

- Có thể có guard ở service/filter/aspect khác.
- Shared/public/granted access có thể hợp lệ.
- Một tenant admin có quyền cao hơn owner.
- ID có thể không đáng đoán nhưng authorization vẫn cần kiểm.
- Query không tự biết database policy/RLS hoặc runtime principal.

Nên tạo **structural review query** có severity phù hợp và **API A/B regression tests** để xác nhận chính sách. Đừng viết model “mọi `findById` là BOLA sink” rồi báo critical hết.

## 16. Thiết lập query pack và test pack có phiên bản

Mục tiêu là phân tách **logic sẽ chạy trên dự án** và **code fixture dùng kiểm truy vấn**, không đặt test sources cạnh code production như một dependency có thể deploy.

### 16.1. Cấu trúc tham khảo

```text
custom-codeql/
  queries/
    qlpack.yml
    InputToRawSql.ql
    RawSqlUsage.ql
  tests/
    qlpack.yml
    InputToRawSql/
      InputToRawSql.qlref
      InputToRawSql.expected
      com/acme/web/InputGateway.java
      com/acme/db/RawSqlGateway.java
      com/acme/app/OrderSearchService.java
    RawSqlUsage/
      RawSqlUsage.qlref
      RawSqlUsage.expected
      Test.java
  models/
    qlpack.yml
    models/
      acme-apis.yml
      acme-transforms.yml
```

Đây là **sơ đồ minh họa**, tài liệu này không tạo các files. Cần điều chỉnh các paths/pack resolution theo setup CodeQL của tổ chức.

### 16.2. Query pack `qlpack.yml`

```yaml
name: acme/security-queries
version: 0.1.0
dependencies:
  codeql/java-all: "*"
```

`"*"` chỉ để **minh họa dependency relationship**. Trong CI thực, dùng version/range được phê duyệt và lockfile kiểm soát; không dựa “latest” không kiểm chứng. Với query pack dùng standard query helpers, có thể cần dependency phù hợp khác theo modules import; kiểm `codeql pack install` và compile.

### 16.3. Test pack `qlpack.yml`

```yaml
name: acme/security-query-tests
dependencies:
  acme/security-queries: 0.1.0
extractor: java-kotlin
tests: .
```

Trong tài liệu CLI hiện hành, test pack chỉ rõ **extractor** để tạo database từ fixture files, và tests có thể tham chiếu query từ pack khác qua `.qlref`. Việc phân giải dependency local có thể cần `--search-path`; nếu pack chưa được publish/install, phải cấu hình đúng đường thư mục để CodeQL tìm được.

### 16.4. `.qlref` dùng để chỉ query thật

Nội dung file `tests/InputToRawSql/InputToRawSql.qlref`:

```text
InputToRawSql.ql
```

Đường dẫn được resolve tương đối từ **gốc query pack được tham chiếu**, không phải mặc định từ bất kỳ thư mục hiện tại nào của shell. Tên `.qlref` và `.expected` cùng basename; query file có thể ở pack khác khi tham chiếu đúng.

## 17. Viết fixture để query test phát hiện được lỗi thật

### 17.1. Positive và negative cùng tồn tại

Một test Java cố tình có cả method unsafe và safe để phân biệt behavior:

```java
package com.acme.app;

import com.acme.web.InputGateway;
import com.acme.db.RawSqlGateway;

public class QueryFixture {
    private final InputGateway input;
    private final RawSqlGateway db;

    public QueryFixture(InputGateway input, RawSqlGateway db) {
        this.input = input;
        this.db = db;
    }

    public void unsafeDirect() {
        String q = input.readParameter("q");
        db.executeRaw("SELECT * FROM orders WHERE id = '" + q + "'");
    }

    public void safePrepared() {
        String q = input.readParameter("q");
        db.executePrepared(
            "SELECT * FROM orders WHERE id = ?", q);
    }

    public void safeConstant() {
        db.executeRaw("SELECT id FROM orders LIMIT 1");
    }
}
```

Fixture **không được deploy**; nó là code mẫu thử static analyzer. Nếu CodeQL test extractor cần source stubs/interface definitions thì đặt chúng cùng test directory. Tạo thêm các tests cross-file, wrapper, overload và invalid sanitizer.

### 17.2. Chọn expectation phù hợp

| Method | Expected cho QL taint query | Giải thích |
|---|---|---|
| `unsafeDirect` | 1 finding tại `executeRaw` | User input ghép vào SQL |
| `safePrepared` | 0 finding ở raw SQL query | Bound parameter, không dùng raw sink |
| `safeConstant` | 0 finding ở taint claim | Không nhận untrusted source |
| `unsafeViaWrapper` | 1 nếu global/library flow được yêu cầu | Model propagation |
| `unsafeViaDifferentService` | Không nên tự cam kết, cần contract/integration | Cross-service gap |

Không giữ `.expected` chỉ vì nó được CLI sinh ra, nếu CLI đang bỏ lỗ hổng. Reviewer phải xác định **ground truth** từ code fixture trước.

### 17.3. Không dùng test “không có alert” làm kiểm tra năng lực duy nhất

Nếu QL không compile hoặc không match bất cứ file nào, một negative test cũng có thể “PASS” giả nếu test runner sai. Một model/query phải có ít nhất một **positive known-vulnerable fixture**, một **safe fixture** và một **near-miss/type-confusion fixture**.

## 18. `codeql test run`, `.actual`, `.expected` và `test accept`

CodeQL CLI có framework kiểm query bằng cách tạo test database, evaluate query và so results thực với expected. Đây là lớp regression cơ bản cho **custom queries**.

### 18.1. Chạy test pack

```bash
# Trong root của query/test workspace giả.
codeql version

# Ở thư mục chứa qlpack.yml cần dependency:
cd custom-codeql/tests
codeql pack install

# Sau đó gọi tại test pack hoặc dùng path rõ:
codeql test run InputToRawSql
```

Tùy cấu trúc query pack chưa publish/registry, có thể cần `--search-path` để tìm pack local. Khi chạy thật, kiểm `codeql test run --help` và pin version; không dựa vào pseudo-directory ở tài liệu như file có sẵn.

### 18.2. Khi test chạy, điều gì xảy ra?

1. CodeQL xác định `.ql`/`.qlref` và fixture source files.
2. Tạo test database bằng extractor (ví dụ `java-kotlin`).
3. Compile query và resolve dependencies.
4. Evaluate query trên database fixture.
5. Ghi kết quả `.actual` nếu cần, so với `.expected`.
6. Báo pass/fail và có thể giữ test DB để debug.
7. Nếu failure, diff giữa expected/actual cho biết thêm/mất findings hoặc thay message/location.

**Không suy test PASS từ command chưa từng chạy.** Trong bài, các file `.expected` và `.actual` chỉ được mô tả như đầu ra mong đợi của công cụ, chưa được tạo trên workspace này.

### 18.3. Tạo `.expected` đúng quy trình

Trong query test, output có thể gồm location và message; với path query còn có schema của select/path. Cách làm đáng tin:

- Trước tiên xác định bằng mắt và review **bao nhiêu findings, trên method nào** phải có.
- Chạy `codeql test run`, đọc `InputToRawSql.actual`.
- So path/query results với ground truth và fixture IDs.
- Khi actual **đúng**, chép/ký nhận `.expected` theo format CodeQL.
- Chạy lại `codeql test run` và yêu cầu exit code PASS.
- Nếu chỉnh query/model, test phải FAIL khi behavior thay đổi ngoài expectation.

Ví dụ output khái niệm (không phải file `.expected` hợp lệ nguyên xi):

```text
Test: InputToRawSql
Expected:
  unsafeDirect      → 1 SQL-taint alert
  safePrepared      → 0
  safeConstant      → 0
Actual:
  ... read from .actual after running codeql test run
Verdict before execution: NOT_RUN
```

### 18.4. `codeql test accept` có thể che regression

`codeql test accept` cho phép cập nhật expected từ actual cho tests fail; rất tiện khi **đã review** thay đổi logic, nhưng cũng có thể “hợp thức hóa” false negative.

```bash
# Chỉ dùng sau khi đã review chênh lệch .actual/.expected.
codeql test accept InputToRawSql

# Luôn chạy lại test sau khi xác nhận.
codeql test run InputToRawSql
```

**Sai:** Rule upgrade bỏ `unsafeDirect`; CI test FAIL; developer bấm `test accept` để có 0 expected, rồi coi vulnerability đã được fix.

**Đúng:** Reviewer phải điều tra vì sao finding mất, sửa query/model/extraction hoặc thay fixture **khi semantics thực đã đổi hợp lệ**. `test accept` là thao tác update baseline, không phải security verification.

### 18.5. Query test và model integration test khác nhau

Một query test tự match source/sink qua QL có thể PASS **dù model pack chưa được load**. Vì vậy, nếu mục tiêu là custom model mở rộng **standard SQLi query**, cần một integration test riêng:

- Baseline cùng database, cùng query pack, **không model pack**.
- Run cùng database/query **có model pack**.
- Xem output/path diff với positive/negative fixtures.
- Xác nhận data extensions được nạp và loại `remote`/`sql-injection` đúng.
- Cảnh báo nếu không có expected change hoặc có broad false positives.
- Không so hai runs khác CodeQL CLI/pack versions rồi quy mọi khác biệt cho model.

## 19. Command flow chạy custom queries trên database thực

### 19.1. Chuỗi CLI minh họa

```bash
# Cần môi trường CodeQL CLI được cấp phép/cấu hình sẵn.
codeql version

# Chạy ở custom query pack directory phù hợp:
codeql pack install

# Tạo CodeQL database đúng Java build/source:
codeql database create ./codeql-db-java \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -DskipTests package"

# Phân tích bằng query pack; tên packs/versions là ví dụ:
codeql database analyze ./codeql-db-java \
  acme/security-queries@0.1.0 \
  --format=sarif-latest \
  --output=artifacts/custom-queries.sarif
```

Không có lệnh nào được chạy khi soạn bài. Query pack phải được giải quyết từ registry/search path theo CI; command build phù hợp repo. Có thể cần `--model-packs` (xem mục 14) cho model data extensions. Dùng `--help` của CLI thực để kiểm option placement và version-specific behavior.

### 19.2. Phân biệt evaluation output

- **BQRS:** kết quả query thô; phù hợp debug QL, không đồng nghĩa báo cáo security đã diễn giải.
- **SARIF:** format trao đổi alerts/paths/metadata; có thể upload lên platform khi được phê duyệt.
- **Code scanning dashboard:** có thể áp filters, baseline/branch/dedup/suppressions; không bằng raw run.
- **Test `.actual`:** output fixture query test; không phải production scan.
- **Logical finding:** thực thể triage của tổ chức, có root cause và trạng thái remediation.

Không dùng “không thấy alert trên dashboard” kết luận query không match: có thể lỗi upload, metadata, suppression, branch selection hoặc code scanning license.

### 19.3. Output SARIF có thể chứa dữ liệu nhạy cảm

Paths, messages, source/sink traces và snippets có thể tiết lộ kiến trúc hoặc mã nguồn. Với repo RESTRICTED, bảo vệ CodeQL DB, BQRS/SARIF, query outputs và CI artifacts theo **data classification/retention policy**; không tự upload ra SaaS khi chưa có phê duyệt.

## 20. Đọc path query khi triage: từ finding về root cause

Một path problem có thể hiển thị:

```text
SOURCE
  InputGateway.readParameter("name") : ReturnValue
    ↓ assignment to name
    ↓ String concatenation into SQL text
    ↓ argument 0 of RawSqlGateway.executeRaw
SINK
  raw SQL query is executed
```

### 20.1. Các câu hỏi xác minh

1. Source có thực sự lấy data không tin cậy từ HTTP/tenant boundary?
2. Đường dữ liệu có đi qua transformation/sanitizer mà query chưa hiểu?
3. Sink có thực sự dùng giá trị làm cú pháp SQL hay parameter binding?
4. Có guard/control-flow điều kiện không thể xảy ra?
5. Có false positive do same-name overload/interface misresolution?
6. Đoạn source có thực sự được build/deploy, hay dead/generated code?
7. Root cause ở API design (raw SQL wrapper cho phép ghép query) hay callsite?
8. Có nhiều observations cùng root cause không?
9. Có route/runtime test cần để chứng minh exploitability trong lab?
10. Có thể sửa bằng cách chuyển sang parameterized query không?

**Risk evidence là sự kết hợp:** CodeQL path + source review + fix + tests. Query path không có nghĩa đã chạy một exploit thành công.

### 20.2. False positive có thể đến từ model

Nếu `executeRaw` trong test harness chỉ log query mà không gọi DB, sink model áp dụng quá rộng cho test-only implementation; triage rule/location và sửa type/scope hoặc phân loại riêng. Nếu một sanitizer được CodeQL nhận sai làm ẩn path, đó có thể là **false negative do model**.

### 20.3. Fix đúng chứ không chỉ tắt query

```java
// Unsafe:
sql.executeRaw("SELECT * FROM orders WHERE name = '" + name + "'");

// Safer for a value parameter, assuming proper prepared semantics:
sql.executePrepared(
    "SELECT * FROM orders WHERE name = ?", name);
```

Sau fix:

- Source/owner review confirms raw concat removed.
- Query tests vẫn detect positive unsafe fixture, safe fixture không bị báo.
- CodeQL scan source đúng commit/model/ruleset comparable.
- Integration test xác minh query bind dữ liệu, không lộ SQLi.
- Nếu có DAST staging, gửi các input vô hại để kiểm behavior trong scope.
- Không disable sink model, thêm suppression không có reason, hoặc chỉ update `.expected` cho đẹp.

## 21. Chẩn đoán khi query/model không thấy đường taint

Một báo cáo “0 findings” có thể đến từ thiếu vulnerabilities, **hoặc** lỗi ở tầng extraction/model/evaluation/report. Hãy kiểm theo thứ tự dễ chứng minh nhất.

### 21.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm | Kết luận tạm |
|---|---|---|---|
| QL compile error | Import/module/API không hợp CodeQL version | `codeql query compile`/`test run` logs | `QUERY_INVALID` |
| Không có call `executeRaw` trong DB | Build/source module chưa extract | AST exploration/smoke structural query | `DATABASE_INCOMPLETE` |
| Có call nhưng không có source | Type/signature sai, `readParameter` khác overload | Query liệt kê method signatures | `MODEL_SOURCE_GAP` |
| Có source/sink nhưng flow mất ở helper | Missing summary/propagation | Positive same-file vs wrapper fixture | `FLOW_MODEL_GAP` |
| Sink báo cả prepared API | Sink match name quá rộng | Restrict type/signature/argument | `FALSE_POSITIVE_CANDIDATE` |
| Data extension được viết nhưng không thay findings | Model pack chưa load, target version/threat kind sai, built-in query không tiêu thụ | Compare same DB/query with/without model | `MODEL_INTEGRATION_UNVERIFIED` |
| `.expected` mismatch | Query regression hoặc baseline thay | Review `.actual` và diff | `QUERY_TEST_FAILED` |
| CLI trả BQRS nhưng dashboard trống | SARIF metadata/interpret/upload/filter issue | Query output vs interpreted report | `REPORT_INGESTION_FAILED` |
| Tất cả positive fixtures không báo | Test DB/pack/query misconfiguration | Minimal direct flow and AST smoke | `INCONCLUSIVE_COVERAGE` |
| Chỉ một cross-service scenario thiếu | Static analysis không nối runtime service boundary | Service contract + API tests | `CROSS_SERVICE_GAP` |

### 21.2. Bước 1 — Xác nhận đúng type/call

Trước khi debug global taint, dùng **AST query đơn giản** để liệt kê method calls. Nếu không nhìn thấy `InputGateway` và `RawSqlGateway` trong database, chỉnh `isAdditionalFlowStep` sẽ không giải quyết được nguyên nhân.

Một mẫu QL debug:

```ql
import java

from MethodAccess call
where call.getMethod().hasName("readParameter")
   or call.getMethod().hasName("executeRaw")
select call, call.getMethod().getDeclaringType().toString()
  + "." + call.getMethod().getName()
```

Đây là query **debug**, không phải security alert. Có thể thêm package/signature/parameter list tùy QL API version. Kết quả giúp nhận ra API được resolve tới interface hay implementation và có overload nào.

### 21.3. Bước 2 — Tách source/sink khỏi dataflow

- **Source-only query:** trả những expressions được isSource match.
- **Sink-only query:** trả arguments được isSink match.
- **Flow query:** chỉ chạy sau khi hai tập trên đúng.
- **Path query:** hiển thị các bước để xem nơi mất propagation.
- **Model integration:** chỉ sau khi riêng QL query chạy đúng mới xác minh model pack với standard query.

Nếu source/sink không nhận ra, không thể kết luận “global taint engine không hỗ trợ”.

### 21.4. Bước 3 — Kiểm flow summary một phương pháp có kiểm soát

Với `TextTransforms.normalize`, tạo bốn fixtures:

```text
F1: input.readParameter → executeRaw               (direct)
F2: input.readParameter → String.concat → executeRaw
F3: input.readParameter → normalize → executeRaw   (dependency)
F4: input.readParameter → normalize → executePrepared
```

Khi model đúng, F3 nên detect, F4 không tạo SQLi finding. Nếu F3 vẫn mất trong khi F1/F2 match, kiểm model load/type/summary. Nếu F4 bị báo, model hoặc sink quá rộng.

### 21.5. Bước 4 — Kiểm remote threat model

`sourceModel(..., "remote", "manual")` dùng kind gắn với threat model được hỗ trợ. Threat model configuration có thể bao gồm hoặc loại trừ các nhóm nguồn. Nếu team thay threat model policy, số alerts biến đổi mà code không thay. Ghi **threat model đang bật**, query pack/CLI version và actual model rows vào evidence. Không diễn giải disappearance thành code fix.

### 21.6. Bước 5 — Kiểm overloads, generic signatures và nested types

Mô hình API phải khớp signature sau quy tắc model type normalization. Ví dụ:

```java
String readParameter(String name);
String readParameter(String name, String defaultValue);
void executeRaw(String sql);
void executeRaw(String sql, QueryOptions options);
```

Một tuple signature `(String)` không tự bao phủ `(String,String)`. Với inner classes, các type names trong model schema có thể dùng `$`; generics bị erase theo quy tắc. Test mỗi overload quan trọng và không tạo wildcard nguy hiểm nếu chưa rõ semantics.

## 22. Từ một API đến nhiều sources/sinks: lập inventory

API thực tế không chỉ có `readParameter`. Spring và ứng dụng microservice có nhiều entrypoints/operations.

### 22.1. Source inventory

| Nguồn | Ví dụ | Cần mô hình gì? |
|---|---|---|
| HTTP query parameter | `@RequestParam` / `getParameter` | Remote source trên parameter/return |
| HTTP path variable | `@PathVariable` | Remote source với typed parameter |
| JSON request body | `@RequestBody` / DTO fields | Property/field/container paths |
| Header/cookie | `@RequestHeader` / cookie accessors | Chỉ rõ trust boundary |
| Multipart filename | Upload metadata | Filename/path injection risk |
| Queue message | Event consumer callback | Chỉ là remote source nếu threat model phù hợp |
| Database value | Cached/stored untrusted data | Local/database source nếu policy bật |
| Env/config | `System.getenv` | Không mặc định remote, rủi ro tùy context |
| Browser origin/query data | JS/TS URL/DOM APIs | Source trong ngôn ngữ JS/TS, schema khác Java |
| Internal trusted constant | Enum/literal | Không coi remote source nếu không có bằng chứng |

Một nguồn có thể đáng tin trong một microservice nhưng không đáng tin trong service khác do trust boundary thay đổi. Không dùng “HTTP = remote, database = trusted” làm quy luật tuyệt đối.

### 22.2. Sink inventory

| Sink | Ví dụ | Rủi ro | Semantics cần xác minh |
|---|---|---|---|
| Raw SQL | `executeRaw(sql)` | SQL injection | Raw SQL syntax hay bound value |
| Process execution | `exec(command)` | Command injection | Argument array vs shell |
| URL fetch | `httpClient.fetch(url)` | SSRF | Redirect/DNS/allowlist |
| File read/write | `storage.read(path)` | Traversal | Canonicalization, permissions |
| Template HTML | `renderRaw(html)` | XSS | Escaping/HTML/JS context |
| Redirect | `redirect(url)` | Open redirect | Relative/external URL policy |
| Log formatting | `logger.warn(text)` | Log injection | Structured logging/encoding |
| Reflection/deserialization | `deserialize(blob)` | Gadget/policy risks | Trusted types/allowed classes |
| Custom authorization | `loadById(id)` | BOLA candidate | Caller, owner, tenant, grants |

**Một sink model cho loại rủi ro cụ thể**, không có “mọi method nhận String đều là sink”. Nếu API wrapper có hai chế độ raw vs prepared, phải phân biệt đúng overload/flag.

### 22.3. Summary inventory

Đối với dependency không có source:

- `decode` hoặc `normalize` có giữ taint theo risk kind không?
- `map/filter/flatMap` truyền giá trị vào callback và return như thế nào?
- Setter có truyền input vào receiver field không?
- Container `Map.put`/`get` đưa dữ liệu từ key/value tới output nào?
- Serializer/deserializer có thay format nhưng vẫn giữ untrusted content không?
- Method nào chỉ trả constant, không bị ảnh hưởng bởi input?
- Method nào throw exceptions hoặc luôn reject invalid value?

Mọi summary cần **implementation-level evidence hoặc contract đã review**, không giả định “bất kỳ helper nào cũng copy taint”.

## 23. Auth/authorization: ví dụ giới hạn của CodeQL model

Một reviewer muốn viết rule cho:

```java
@PreAuthorize("hasRole('VIEWER')")
@GetMapping("/documents/{id}")
public DocumentView document(@PathVariable String id) {
    return documentService.findById(id);
}
```

Nguy cơ là **đọc document private của người khác cùng role**, không đơn giản “HTTP id đi tới findById”. Một query CodeQL có thể nhận diện:

- Entry point có user-controlled ID.
- `findById` call mà source phụ thuộc request.
- Thiếu một số guard patterns phổ biến.
- Phương thức thao tác truy cập dữ liệu.

Nhưng để kết luận lỗi BOLA còn phải biết **policy owner/tenant/share grants, method/filter security, repository predicates, DB row-level security và runtime principal**.

### 23.1. Không mô hình “hasRole” thành sanitizer cho object ID

`hasRole("VIEWER")` có thể xác minh function-level permission nhưng **không** kiểm xem VIEWER A có sở hữu document B hay không. Nếu viết barrier model “mọi method có `@PreAuthorize` là safe”, truy vấn sẽ che lỗ hổng BOLA.

### 23.2. Đặt QL review query và runtime regression test cạnh nhau

```text
CodeQL review candidate:
  HTTP-controlled document ID
    → repository lookup without obvious scoped predicate
  Verdict: REVIEW_REQUIRED, not automatically exploitable.

DAST/API test:
  A and B: same role, same tenant, different private objects.
  B→B: ALLOW (object exists).
  A→B: DENY; no private payload.
  A→shared B: ALLOW only if grant READ.
  A→B update: DENY + no side effect.
  Verdict: policy-based security assertion.
```

ZAP authenticated scans giúp kiểm route/session và một số lỗ hổng động, nhưng generic scanner không tự biết owner policy. Custom query nâng khả năng tìm **candidate codepaths**, test API xác minh **behavior đã chạy**.

## 24. So sánh tùy chỉnh CodeQL và Semgrep trong cùng lab

| Nhu cầu | CodeQL | Semgrep | DAST/ZAP |
|---|---|---|---|
| Tìm lời gọi `executeRaw` | QL AST query | Structural pattern | Không có source |
| Theo untrusted source→sink | DataFlow/taint config + models | Taint rules theo engine/mode | Trigger input trong runtime |
| Custom library model | Data extensions/QL libraries | Custom source/sink rules, configs | Không trực tiếp model static library |
| Kiểm cross-method call chain | Global dataflow theo extractor/models | Tùy engine/mode và ngôn ngữ | Quan sát runtime routes |
| Đo false positives | QL positive/negative fixtures + triage | Rule test fixtures + triage | Behavioral assertions |
| Đo parser/scan coverage | Database/extractor/query pack logs | Scanned/skipped rules/parser logs | Scope/crawler/auth/route coverage |
| Kiểm Spring ownership | Candidate code review | Candidate rule | API A/B security regression |
| Kiểm cấu hình ingress thực | IaC source query nếu có | Config rules | Final HTTP response |
| Hành động khắc phục | Code review + retest custom query | Scan comparable + tests | Retest on exact build |

**Không cộng thẳng raw alerts từ hai scanner rồi gọi đó là số vulnerabilities.** Logical issue có thể có hai observations; cần root cause, severity và evidence trên cùng commit/build.

### 24.1. Một chính sách quality gates hợp lý

```text
SAST CodeQL:
  query and model regression tests PASS
  database extraction/critical source coverage PASS
  required custom queries actually executed
  no unresolved blocking findings (unless governed exceptions)

SAST Semgrep:
  rule pack and parser coverage PASS
  positives/negatives on essential patterns PASS

DAST/API:
  staging ready and correct build
  ZAP identity/scope validated
  required routes/roles/tenant controls exercised
  no blocking runtime failures

Aggregate:
  PASS only within declared validated coverage.
```

## 25. CI/CD pipeline: tách test query khỏi scan ứng dụng

### 25.1. Hai nguồn đầu vào cần bất biến

- **Code being scanned:** commit/release artifact và dependency/build context của ứng dụng.
- **Security analysis policy:** CodeQL CLI/library versions, custom query/model pack versions, fixture expectations, required coverage.

Nếu PR author có thể thay cả code lẫn tests/expected để ẩn findings, CI dễ bị bypass. Giữ security policy trong protected branch/repository, require security code-owner approval khi đổi source/sink/barrier models.

### 25.2. Đề xuất jobs theo dependency

```mermaid
flowchart TD
    A["Commit + security policy"] --> B["Resolve pinned CLI and packs"]
    B --> C["Run custom QL query tests"]
    B --> D["Validate model packs\npositive/negative scenarios"]
    C --> E{"Query tests PASS?"}
    D --> F{"Model integration PASS?"}
    E -->|"No"| X["FAIL_QUERY_REGRESSION\nabort release SAST gate"]
    F -->|"No"| X
    E -->|"Yes"| G["Create CodeQL DB from target commit"]
    F -->|"Yes"| G
    G --> H["Database extraction quality"]
    H --> I["Analyze with required packs"]
    I --> J["Validate BQRS/SARIF, scope, findings"]
    J --> K["Triage and security gate"]
    K --> L["Merge with Semgrep + ZAP/API evidence"]
```

Nếu query/model tests fail, có thể vẫn chạy diagnostic jobs nhưng không phát hành `SAST_PASS`. Không tự `continue-on-error` cho mandatory security checks.

### 25.3. Pipeline stages và bằng chứng

| Stage | Điều kiện PASS | FAIL/INCONCLUSIVE |
|---|---|---|
| Pack resolution | QL/model packs đúng versions, dependencies resolved | Pack unavailable, incompatible versions |
| Query tests | Expected/actual match trên reviewed fixtures | False negative/FP/compile fail |
| Model integration | Source/sink/summary behaviors đúng có và không có pack | Model not loaded/mismatched |
| DB extraction | Target commit, modules, classes/methods present | Missing classes, build profile sai |
| Query evaluation | Mandatory queries execute; paths valid | Timeout, compile/eval error |
| Report ingestion | SARIF/BQRS results stored correctly | Upload failure, stale artifact |
| Security triage | Blocking findings reviewed/remediated/waived theo policy | Unreviewed critical, expired exceptions |
| Runtime correlation | DAST/API tests đủ path cần thiết | Authentication/fixture/route missing |

### 25.4. Script quality gate mẫu (pseudocode)

```javascript
function evaluateCodeqlGate(x) {
  if (!x.expectedSourceRevision ||
      x.actualRevision !== x.expectedSourceRevision) {
    return "WRONG_SOURCE";
  }
  if (!x.queryTestsPassed || !x.modelIntegrationTestsPassed) {
    return "QUERY_OR_MODEL_TEST_FAILED";
  }
  if (!x.dbCreated || !x.criticalClassesExtracted) {
    return "DATABASE_INCOMPLETE";
  }
  if (!x.mandatoryQueriesExecuted || !x.resultsParsed) {
    return "SCAN_FAILED";
  }
  if (!x.requiredRiskPathsCovered) {
    return "INCONCLUSIVE_COVERAGE";
  }
  if (x.confirmedBlockingFindings > 0) {
    return "FAIL_SECURITY";
  }
  if (x.unapprovedOrExpiredSuppressions > 0) {
    return "FAIL_POLICY";
  }
  if (x.acceptedRisks > 0 && x.allExceptionsValid) {
    return "PASS_WITH_APPROVED_EXCEPTIONS";
  }
  return "PASS_WITH_DECLARED_SCOPE";
}
```

**Các booleans phải đến từ bằng chứng đáng tin** (tool outputs, CI provenance, reviewers), không từ file YAML tự báo `passed: true` được sửa trong PR. Quality gate này chỉ là logic minh họa, không phải triển khai chạy được trực tiếp.

## 26. Phân loại false positive, false negative và coverage regression

### 26.1. False positive

Query QL tìm `executeRaw` nhưng source constant hoặc guard thực sự loại bỏ taint. Review theo claim của query:

- **Structural query:** match đúng call vẫn là đúng theo quy tắc “review raw SQL use”.
- **SQL injection path query:** nếu không có untrusted source thì có thể là false positive về taint.
- **Model sai:** over-broad sink/summary khiến tạo path không khả thi.
- **Code chưa deploy:** có thể vẫn cần sửa coding standard, nhưng risk severity khác.

Không tự xóa finding chỉ vì POC exploit không thành; có thể test chưa kích hoạt đúng behavior.

### 26.2. False negative

Các nguyên nhân khác nhau:

- Source method khác (header/body/queue), chưa được model.
- Sink implementation là overload khác.
- Summary thiếu/neutral barrier quá rộng.
- Type resolution với interface/proxy/generic bị mất.
- Java module/annotation-generated code không được trích xuất.
- Flow cần vượt service boundary.
- Threat model `remote` không được bật trong cấu hình.
- Query bản cũ không được execute sau scan upgrade.
- Findings bị lọc bởi suppression/baseline/branch UI.

Không thể sửa tất cả bằng `isAdditionalFlowStep`. Phải xác định tầng lỗi đầu tiên.

### 26.3. So sánh hai runs để chứng minh remediation

```text
Run A: finding from InputGateway→RawSqlGateway
Run B: no finding

Cần xác minh:
  Same repo/commit comparison?
  Same extraction scope/profile?
  Same CodeQL CLI + query/model packs?
  Same threat model and suppression policy?
  Did code change from raw SQL concat to parameter binding?
  Do unsafe fixture and query tests still PASS?
  Does runtime integration test show safe behavior?

Nếu không:
  "Finding not observed" != "Fixed verified."
```

Một `model pack` bị quên ở run B có thể làm alerts biến mất. Không cho dashboard đóng vulnerability tự động nếu scan coverage đã giảm.

## 27. Case study: mở rộng API mô hình theo ba vòng kiểm thử

### Vòng 1 — Truy vấn trực tiếp chưa có model pack

Chạy custom QL trong mục 8 trên fixture `searchUnsafe()` và `searchPrepared()`.

**Expected:** Có path tới `executeRaw` ở unsafe, không match prepared. Nếu không có path, trước hết kiểm type signatures và extraction; không kết luận CodeQL không hỗ trợ Java.

### Vòng 2 — Thêm dependency summary

Chèn `TextTransforms.normalize` (library không có source):

```java
String raw = input.readParameter("name");
String value = transforms.normalize(raw);
sql.executeRaw("... '" + value + "'");
```

**Expected:** Nếu model summary là cần thiết, thêm `summaryModel` phải giúp theo path. Nếu positive fixture mới chỉ match khi model pack thực sự loaded, có evidence integration. Nếu tool vốn tự phân tích được do source sẵn, test khác phải chứng minh model pack đang có hiệu lực.

### Vòng 3 — Áp vào dự án Spring thực và ZAP/API test

Đưa code tương ứng vào preview application (chỉ sandbox), xác minh build/db source, chạy QL và Semgrep. Ở runtime, DAST dùng một input chuỗi vô hại có ký tự SQL như dấu nháy để xác minh lỗi validation/parameter binding trong scope; **không** gửi payload phá dữ liệu hoặc vào production.

**Kết quả mong muốn:** Path query còn nhận unsafe branch; bản fix dùng bind parameters làm không còn SQLi path; query tests vẫn detect fixture unsafe; API behavior không còn dùng input để tạo SQL syntax.

### 27.1. Evidence record giả lập

```yaml
labAssessment:
  runId: codeql-model-lab-427
  language: java-kotlin
  codeqlCli: pinned-version
  queryPack: acme/security-queries@0.1.0
  modelPack: acme/security-api-models@0.1.0
  databaseBuild: synthetic-only
  queryTests:
    directUnsafe: EXPECT_DETECT
    preparedSafe: EXPECT_NO_DETECT
    normalizeWrapperUnsafe: EXPECT_DETECT
    wrongTypeSameMethod: EXPECT_NO_DETECT
    status: NOT_RUN
  dataExtension:
    sourceModelLoaded: NOT_VERIFIED
    sinkModelLoaded: NOT_VERIFIED
    summaryModelLoaded: NOT_VERIFIED
  sastScan: NOT_RUN
  dastScan: NOT_RUN
  verdict: NOT_RUN
```

Trạng thái `NOT_RUN` được ghi chủ ý: bài viết **chưa thực thi CodeQL CLI trên fixture thật** và không tự nhận PASS. Khi chạy trong môi trường hợp lệ, điền observed từ artifacts, không nhập thủ công expected thành actual.

## 28. Bài tập tự kiểm

### Bài 1 — Mô tả hợp đồng API

`InputGateway.readParameter(String)` trả input HTTP; `RawSqlGateway.executeRaw(String)` thực thi SQL raw.

**Yêu cầu:** Xác định source, sink, return/argument index, threat kind và expected positive path.

### Bài 2 — Structural vs path query

QL tìm mọi lời gọi `executeRaw` báo cả constant query.

**Câu hỏi:** Vì sao structural match đúng nhưng chưa phải SQLi? Viết tiêu chí để chuyển thành taint path query.

### Bài 3 — Giới hạn module

`OrderController` gọi `Service` gọi `RawSqlGateway` ở ba tệp.

**Yêu cầu:** Thiết kế positive fixture cross-file, xác minh DB có đủ classes và gọi đúng module `TaintTracking::Global`.

### Bài 4 — Mô hình source data extension

Viết tuple `sourceModel` cho `InputGateway.readParameter(String)`; giải thích 9 cột và `ReturnValue`.

### Bài 5 — Mô hình sink data extension

Viết tuple `sinkModel` cho `RawSqlGateway.executeRaw(String)`; giải thích `Argument[0]` và vì sao `executePrepared` không phải raw SQL sink nếu bind đúng.

### Bài 6 — Overload

Thư viện thêm `executeRaw(String, Options)`.

**Yêu cầu:** Kiểm model signature và thêm fixture; không mở rộng bằng method name wildcard bừa bãi.

### Bài 7 — Wrapper summary

Library `TextTransforms.normalize(String)` không có source implementation.

**Yêu cầu:** Tạo `summaryModel` từ argument tới return, giải thích `taint` và negative prepared fixture.

### Bài 8 — Barrier sai

Developer thêm barrier cho `String.trim()` vì tưởng input SQL đã an toàn.

**Câu hỏi:** Lỗi mô hình là gì? Positive fixture nào phải FAIL nếu barrier che đường?

### Bài 9 — Guard đảo điều kiện

`isApprovedRoot(path)` trả true/false và logic if/else.

**Yêu cầu:** Viết hai fixture branch và xem model `barrierGuard` có chặn đúng trường hợp an toàn không.

### Bài 10 — Pack version

`qlpack.yml` model pack target `codeql/java-all` version range sai.

**Yêu cầu:** Phân biệt pack load failure với dataflow failure, tạo checklist điều tra.

### Bài 11 — `.qlref` và `.expected`

Tạo skeleton query pack/test pack có `InputToRawSql.qlref`, Java unsafe/safe fixtures và mô tả baseline expected sau khi review.

### Bài 12 — Không lạm dụng `test accept`

Query upgrade làm mất finding `unsafeDirect`; test fail. **Có nên `test accept` ngay?**

**Đáp án định hướng:** Không. Điều tra extraction/query/flow trước; chỉ accept khi actual đúng theo review.

### Bài 13 — Debug QL

Method `readParameter` không được tìm thấy.

**Yêu cầu:** Viết structural smoke query cho method name, kiểm declaring type, signature, source extraction và overload.

### Bài 14 — Report ingestion

CodeQL raw BQRS có path nhưng code scanning dashboard không hiện alert.

**Yêu cầu:** Kiểm query metadata/path select, SARIF generation, upload, filters, branch/baseline và privileges.

### Bài 15 — CodeQL và Semgrep bất đồng

CodeQL báo flow qua wrapper, Semgrep không báo.

**Yêu cầu:** Review CodeQL path, Semgrep rule/engine capability, code behavior, false positive/false negative, không tự dismiss kết quả của bên nào.

### Bài 16 — BOLA không phải chỉ taint

Một API lookup tài liệu dựa vào client ID và chỉ kiểm role VIEWER.

**Yêu cầu:** Đề xuất QL review query và API A/B same-role tests để kiểm owner/tenant/grants.

### Bài 17 — Kết luận “finding biến mất”

Run B không còn CodeQL SQLi alert, nhưng model pack bị tắt.

**Yêu cầu:** Chọn `INCONCLUSIVE_COVERAGE` thay vì `FIXED_VERIFIED`; nêu evidence cần để xác minh fix.

### Bài 18 — Quality gate

Viết logic phân biệt `QUERY_TEST_FAILED`, `DATABASE_INCOMPLETE`, `SCAN_FAILED`, `FAIL_SECURITY` và `PASS_WITH_DECLARED_SCOPE`.

### Bài 19 — Data protection

CodeQL DB, SARIF và model pack được upload tới public CI artifact store.

**Yêu cầu:** Đánh giá classification, IP/source snippets, token/log risks, retention và permission controls.

### Bài 20 — Case tổng hợp

Với Java/Spring service có custom HTTP wrapper, custom SQL gateway, message worker và GraphQL API, thiết kế một `customModelTestPlan` nêu:

- Các signatures và source/sink/summary/guard.
- Cặp positive/negative fixtures cho mỗi đường.
- Coverage của CodeQL database.
- Các query/model packs và versions.
- Ca nào CodeQL không đủ để kết luận.
- Các phép kiểm Semgrep, ZAP/API tests bổ sung.
- Security verdict có owner, evidence và scope.

## 29. Checklist triển khai query/model tùy chỉnh

- [ ] Đã xác nhận đúng ứng dụng, ngôn ngữ, Java/Spring build và source revision.
- [ ] Đã pin CodeQL CLI, query libraries, query pack và model pack versions.
- [ ] Đã kiểm license/entitlements phù hợp repository và môi trường.
- [ ] CodeQL database được extract đầy đủ các modules, methods và generated paths thiết yếu.
- [ ] Có smoke query xác minh API type/method/signature thực có trong database.
- [ ] Đã phân biệt structural `problem` và taint `path-problem`.
- [ ] `@id`, severity, precision, tags và `select` path metadata đúng format.
- [ ] Source model dựa trên trust boundary thực, không chỉ tên method.
- [ ] Sink model chỉ nhắm API thực dùng input theo ngữ nghĩa nguy hiểm.
- [ ] Argument indices (`Argument[0]`), receiver (`Argument[this]`) và `ReturnValue` đúng.
- [ ] Overloads, overrides, generics, nested classes và varargs đã được thử.
- [ ] `DataFlow::Global` khác `TaintTracking::Global` được lựa chọn có lý do.
- [ ] Local/global dataflow capabilities được xác minh bằng fixtures.
- [ ] Model pack target `codeql/java-all` tương thích với installed library version.
- [ ] Data-extension files được nạp vào run **và** query thực sự tiêu thụ chúng.
- [ ] Có negative test chứng minh model không áp sang same-name API sai type.
- [ ] Summary qua dependency được chứng minh bằng implementation/contract.
- [ ] Không dùng blanket `Argument[any]→ReturnValue` khi chưa review.
- [ ] Barrier chỉ áp cho đúng risk kind và sanitizer semantics.
- [ ] Guard đúng branch accepting value, không che bypass paths.
- [ ] Không dùng HTML sanitizer thành SQL sanitizer.
- [ ] Neutral model chỉ dùng khi có evidence và regression test.
- [ ] Có query pack/test pack riêng và `qlpack.yml` dependency phù hợp.
- [ ] `.qlref` trỏ đúng query, `.expected` cùng basename.
- [ ] Test directory chứa positive, negative, wrapper và overload fixtures.
- [ ] Đã thực chạy `codeql test run` và review `.actual`/`.expected`.
- [ ] Không dùng `codeql test accept` để auto bỏ finding không hiểu.
- [ ] Có integration test with/without model pack trên cùng DB/query/version.
- [ ] Có kiểm pack resolution, threat model và extraction logs khi zero alerts.
- [ ] BQRS/SARIF và code scanning dashboard được đối chiếu khi cần.
- [ ] Findings được triage theo source–sink evidence, not raw count.
- [ ] False positives và model-induced false negatives có owner và test.
- [ ] Suppression/waiver có reason, reviewer, expiry; không là verified fix.
- [ ] Security gate fail closed khi query/model tests hoặc DB extraction lỗi.
- [ ] Không gọi 0 alerts là PASS nếu required risk paths không được kiểm.
- [ ] Nếu CodeQL không thể theo service boundary, có API/integration checks bổ sung.
- [ ] Spring object-level access được kiểm bằng principal/owner/tenant fixtures.
- [ ] Semgrep và ZAP được gắn với risk evidence chứ không chỉ so alert counts.
- [ ] CodeQL DB, raw SARIF/BQRS, source traces và credentials được bảo vệ theo policy.
- [ ] Report có commit/build, tool/model/query versions, coverage, findings và limitations.
- [ ] Mỗi lần nâng pack/engine có regression fixtures và review thay đổi.

**Kết luận:** Mô hình hóa API với CodeQL là cách chuyển **hiểu biết của đội về thư viện/framework nội bộ** thành thông tin mà phân tích tĩnh có thể dùng. Một **custom QL query** mô tả câu hỏi phát hiện; **data extensions/model packs** bổ sung facts về source, sink, summary, barrier và guard cho những query tương thích; **query tests** chứng minh rule còn phát hiện đường nguy hiểm và không báo sai đường an toàn. Cả ba phải đi cùng **database extraction quality, pack/version provenance và CI/CD fail-closed gates**. Không gọi finding biến mất là đã khắc phục khi model hoặc source scope bị mất; kết hợp CodeQL với Semgrep, ZAP và API tests để xác minh những rủi ro nằm ở cả mã nguồn lẫn ứng dụng đang chạy.

## Tài liệu tham khảo

- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — modular `DataFlow::ConfigSig`, local/global, value flow, taint và path queries.
- [CodeQL — Customizing library models for Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/customizing-library-models-for-java-and-kotlin/) — data extensions, `sourceModel`, `sinkModel`, `summaryModel` và barriers.
- [GitHub Docs — Creating and working with CodeQL packs](https://docs.github.com/en/code-security/tutorials/customize-code-scanning/create-and-work-with-codeql-packs) — query/model pack structure, `extensionTargets` và `dataExtensions`.
- [GitHub Docs — Testing custom queries](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/scan-from-the-command-line/test-custom-queries) — query test packs, `.qlref`, `.expected` và `test run`.
- [CodeQL CLI — test run](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/test-run) — unit test CLI options.
- [CodeQL CLI — database analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) — database analysis, model packs, threat models và SARIF.
- [CodeQL Documentation](https://codeql.github.com/docs/) — QL reference, language-specific libraries và query-writing guides.
- [CodeQL — Creating path queries](https://codeql.github.com/docs/writing-codeql-queries/creating-path-queries/) — metadata, `PathGraph` và source–sink trace.
- [Semgrep Documentation](https://semgrep.dev/docs/) — structural rules và taint analysis trong workflow SAST bổ trợ.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — Context, authentication và dynamic scanning.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — xác minh runtime behavior và evidence.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized queries và injection prevention.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — BOLA/BOPLA/BFLA, kiểm quyền API theo principal.
- [OASIS SARIF v2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — findings, locations, paths và reporting format.
- [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf) — phát hiện, phân loại, khắc phục và kiểm chứng lỗ hổng trong SDLC.





