# So sánh kết quả khi có alias, lời gọi phương thức hoặc thiếu mô hình thư viện

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học nguyên lý phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Bài thực hành này tập trung vào ba yếu tố thường làm thay đổi kết quả của analyzer: **alias trên heap**, **luồng dữ liệu qua lời gọi phương thức**, và **mô hình thư viện còn thiếu**.

Một scanner có thể báo SQL injection khi dữ liệu không tin cậy đi qua một biến tham chiếu khác tới cùng object; bỏ sót khi luồng dữ liệu đi qua helper method; hoặc không kết luận được khi API bên ngoài không có source/summary model. Nếu chỉ nhìn số warning mà không hiểu các điều kiện này, ta dễ gọi một false negative là “code an toàn”, hoặc gọi một cảnh báo hợp lệ là false positive.

Bài thuộc chương **Thực hành tổng hợp**, với đề mục **“So sánh kết quả khi có alias, lời gọi phương thức hoặc thiếu mô hình thư viện”**. Ta sẽ dùng các fixture Java có cặp dương/âm, giữ nguyên source/sink và thay đổi từng yếu tố, sau đó đối chiếu output của scanner với ngữ nghĩa chương trình.

**Mục tiêu của lab không phải ép mọi công cụ trả về cùng số finding.** Mục tiêu là giải thích được kết quả dựa trên ground truth, scope, call graph, points-to/heap model, library summaries và capability thực tế của từng công cụ.

## 1. Kết quả cần đạt

Sau khi hoàn thành bài thực hành, bạn có thể:

1. Dựng cặp fixture Java để phân biệt hai reference cùng trỏ tới một object với hai allocation sites độc lập.
2. Theo dõi taint qua field khi ghi bằng một alias nhưng đọc bằng reference khác.
3. Phân tích đường dữ liệu đi qua helper method, tham số, return value và nhiều tầng caller/callee.
4. Phân biệt lỗi do call graph thiếu target với lỗi do transfer/summary của method.
5. Kiểm tra ảnh hưởng của library model khi implementation bên ngoài không có trong source/bytecode.
6. Thiết kế model mô tả source, sink, return taint, side effect và nullness contract.
7. Đọc kết quả **finding, no finding, unresolved, skipped và incomplete** mà không gán nhãn sai.
8. So sánh scanner trên cùng revision, JDK, classpath, rule profile và source/sink definitions.
9. Phân loại false positive, false negative, capability gap và setup failure.
10. Viết regression fixtures để bảo vệ kết quả sau khi thay scanner, rule, model hoặc dependency.

## 2. Chuẩn bị môi trường thực hành

Các ví dụ dùng Java và JDBC để làm rõ luồng dữ liệu. Để scanner có thể phát hiện SQL injection, cấu hình cần xác định:

- Tham số `requestValue` là **untrusted source** trong các fixture.
- `Statement.executeQuery(String)` là **SQL execution sink**.
- Rule đang kiểm tra là SQL injection/tainted query.
- Fixture nằm trong source set được phân tích.
- Nếu analyzer dùng bytecode, các class được compile từ đúng revision.
- Scanner đã load rule và hoàn tất phân tích.

Source/sink model cụ thể phụ thuộc công cụ. Việc truyền một tham số vào method không tự động làm nó thành untrusted source trong mọi scanner. Nếu chưa khai báo source, kết quả rỗng có thể chỉ phản ánh thiếu cấu hình.

### 2.1. Cấu trúc lab khái niệm

~~~text
alias-lab/
  src/main/java/lab/
    QueryBox.java
    AliasFixtures.java
    HelperFixtures.java
    LegacyQueryApi.java
    LibraryModelFixtures.java

analysis/
  rule-profile
  source-sink-model
  library-summaries
  reports/
~~~

Đây là bố cục gợi ý. Không phải schema bắt buộc hoặc thư mục đã được tạo trong repository.

### 2.2. Cố định điều kiện giữa các lần chạy

| Thành phần | Điều kiện |
| --- | --- |
| Source revision | Cùng commit cho các biến thể cần so |
| JDK/source level | Cùng version |
| Dependencies | Cùng JDBC/API artifacts |
| Source/sink | Cùng source và sink definitions |
| Rule | Cùng rule ID và profile |
| Scope | Cùng module/source set/files |
| Suppression/baseline | Tắt trong lab hoặc ghi rõ |
| Cache | Full scan tham chiếu khi kiểm tra incremental |
| Output | Lưu raw report và log của từng case |

Chỉ thay **một yếu tố chính trong mỗi cặp**. Nếu cùng lúc đổi alias, helper, source model và severity threshold, ta không biết biến nào tạo ra khác biệt.

## 3. Thực hành A — Alias cùng trỏ tới một object

Trước hết, tạo một object có field chứa SQL. Ghi dữ liệu không tin cậy qua một reference, sau đó đọc field qua reference alias khác.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class QueryBox {
    String query;
}

final class AliasPositiveFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox original = new QueryBox();
        original.query = "SELECT id FROM users WHERE name = ?";

        QueryBox alias = original;
        alias.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";

        statement.executeQuery(original.query);
    }
}
~~~

**Ground truth:** `original` và `alias` cùng trỏ tới một object. Gán `alias.query` cũng thay đổi field mà `original.query` đọc. Giá trị không tin cậy đi tới SQL sink qua heap.

**Kỳ vọng ngữ nghĩa: positive.**

Nếu analyzer có heap/points-to model đủ cho tình huống này, nó nên tìm được đường taint. Nếu không báo, kiểm tra:
- `requestValue` có được model là source không?
- Field store qua `alias` có được liên kết với field load qua `original` không?
- Points-to analysis có nhận ra hai reference cùng allocation site không?
- Rule có phân tích field/heap propagation không?
- Có bị filter hoặc suppression không?

Không kết luận ngay rằng scanner sai: có thể đây là giới hạn heap sensitivity đã công bố. Nhưng nếu công cụ tuyên bố hỗ trợ tình huống tương đương, đây là fixture regression có giá trị.

### 3.1. Giải thích theo points-to

Sau câu lệnh:

~~~java
QueryBox alias = original;
~~~

cả hai reference trỏ tới cùng một allocation:

~~~text
original ─┐
          ├──> QueryBox object #1
alias ────┘
              query = tainted SQL
~~~

Khi đọc `original.query`, analyzer cần biết field được ghi thông qua `alias` thuộc cùng object. Phân tích chỉ theo tên biến hoặc theo từng reference độc lập có thể bỏ lỡ quan hệ này.

### 3.2. Kiểm tra bằng thay đổi một dòng

Đổi:

~~~java
QueryBox alias = original;
~~~

thành:

~~~java
QueryBox alias = new QueryBox();
~~~

Lúc này hai reference trỏ tới hai allocation khác nhau. Đây là biến thể để chuẩn bị cho negative control ở phần tiếp theo.

## 4. Thực hành B — Hai allocation sites độc lập

Trong fixture âm, dữ liệu không tin cậy được ghi vào object thứ hai, còn sink đọc object thứ nhất.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class AliasNegativeFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox queryBox = new QueryBox();
        queryBox.query = "SELECT id FROM public_users";

        QueryBox inputBox = new QueryBox();
        inputBox.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";

        statement.executeQuery(queryBox.query);
    }
}
~~~

**Ground truth:** `queryBox` và `inputBox` được tạo bằng hai allocation sites độc lập. Taint nằm trong `inputBox.query`; sink chỉ đọc `queryBox.query` là chuỗi hằng.

**Kỳ vọng ngữ nghĩa: negative cho đường taint tới sink này.**

Nếu scanner báo SQL injection tại sink, xem xét:
- Heap abstraction có gộp hai allocation sites thành một không?
- Field sensitivity có đủ không?
- Finding có thực sự thuộc sink của `inputBox.query` hay một rule khác?
- Oracle có ghép đúng location và rule ID không?

Nếu scanner không báo, đó là kết quả kỳ vọng cho thuộc tính taint tại sink đã nêu. Không suy ra toàn bộ method không có vấn đề khác.

### 4.1. Sơ đồ so sánh alias và non-alias

~~~text
Positive:
  original ─┐
            ├──> object #1.query = tainted
  alias ────┘
  sink reads original.query
  => taint reaches sink

Negative:
  queryBox ───> object #1.query = constant
  inputBox ───> object #2.query = tainted
  sink reads queryBox.query
  => inputBox taint does not reach this sink
~~~

### 4.2. Boundary — alias được tạo rồi bị thay thế

~~~java
QueryBox alias = original;
alias = new QueryBox();
alias.query = untrustedQuery;
statement.executeQuery(original.query);
~~~

Sau phép gán lại, `alias` không còn trỏ tới object của `original`. Một analyzer flow-insensitive có thể giữ quan hệ cũ quá lâu và báo nhầm. Fixture này kiểm tra **flow sensitivity của points-to facts**.

## 5. Thực hành C — Taint đi qua helper method

Giờ chuyển phép nối SQL vào một method khác. Caller nhận input, gọi helper để tạo query, rồi truyền kết quả tới sink.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class HelperPositiveFixture {
    static String buildQuery(String requestValue) {
        return "SELECT id FROM users WHERE name = '" + requestValue + "'";
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = buildQuery(requestValue);
        statement.executeQuery(query);
    }
}
~~~

**Ground truth:** giá trị tham số đi vào helper, được nối vào SQL và return cho caller. Taint path là:

~~~text
requestValue
  -> buildQuery(requestValue)
  -> returned query
  -> local variable query
  -> Statement.executeQuery(query)
~~~

**Kỳ vọng ngữ nghĩa: positive.**

Nếu không có finding, xác minh call graph có edge từ `run` tới `buildQuery`, analyzer có theo dõi parameter-to-return flow và rule có hỗ trợ interprocedural propagation hay không.

### 5.1. Negative control — helper trả query hằng

~~~java
final class HelperNegativeFixture {
    static String buildPublicQuery() {
        return "SELECT id FROM public_users";
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = buildPublicQuery();
        statement.executeQuery(query);
    }
}
~~~

`requestValue` không tham gia vào kết quả. Với source/sink model như nhau, đây là negative cho taint path từ tham số tới sink.

Nếu scanner báo, kiểm tra summary có vô tình đánh dấu mọi return value của helper là tainted, hoặc call context bị hợp quá rộng.

### 5.2. Tách propagation khỏi call graph

Có hai điều kiện khác nhau:

- **Call graph:** analyzer có biết method nào có thể được gọi không?
- **Method summary/transfer:** analyzer có biết dữ liệu nào đi từ parameter/field sang return/side effect không?

Một call edge đúng nhưng summary sai vẫn có thể gây FN/FP. Ngược lại, summary tốt nhưng callee không được đưa vào call graph cũng không giúp tìm đường dữ liệu.

## 6. Thực hành D — Lời gọi phương thức nhiều tầng

Một đường dữ liệu có thể qua nhiều helper và field. Fixture sau ghi query vào object trong một method, rồi method khác đọc và gửi tới sink.

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class MultiCallFixture {
    static void store(QueryBox box, String requestValue) {
        box.query =
                "SELECT id FROM users WHERE name = '" + requestValue + "'";
    }

    static void execute(Statement statement, QueryBox box)
            throws SQLException {
        statement.executeQuery(box.query);
    }

    static void run(Statement statement, String requestValue)
            throws SQLException {
        QueryBox box = new QueryBox();
        store(box, requestValue);
        execute(statement, box);
    }
}
~~~

Đường cần theo dõi:

~~~text
run(requestValue)
  -> store(box, requestValue)
  -> heap write: box.query = tainted SQL
  -> execute(statement, box)
  -> heap read: box.query
  -> executeQuery(query)
~~~

**Ground truth:** positive cho SQL injection theo giả định source/sink đã cấu hình. Fixture yêu cầu analyzer kết hợp interprocedural parameter flow với heap field flow.

### 6.1. Kiểm tra từng tầng khi finding bị thiếu

Nếu không báo, chia nhỏ để xác định điểm đứt:

1. Thay `store` bằng assignment trực tiếp trong `run`.
2. Giữ `store` nhưng chuyển sink vào cùng method.
3. Giữ `execute` nhưng truyền query trực tiếp thay vì đọc field.
4. Bật call graph/debug trace nếu tool hỗ trợ.
5. So kết quả từng biến thể.

Cách làm này cô lập liệu vấn đề nằm ở call graph, parameter mapping, heap store/load hay sink recognition.

### 6.2. Boundary — interface dispatch

~~~java
interface QueryExecutor {
    void execute(String query) throws SQLException;
}

final class JdbcQueryExecutor implements QueryExecutor {
    private final Statement statement;

    JdbcQueryExecutor(Statement statement) {
        this.statement = statement;
    }

    @Override
    public void execute(String query) throws SQLException {
        statement.executeQuery(query);
    }
}
~~~

Khi caller chỉ biết kiểu `QueryExecutor`, analyzer cần tìm implementation có thể được gọi. Nếu call graph không bao gồm `JdbcQueryExecutor.execute`, taint có thể dừng tại interface call.

Kiểm tra receiver type, possible concrete types, dependency/classpath chứa implementation, framework injection/proxy/DI model, virtual dispatch/call graph mode và reflection/dynamic registration nếu có.

Một call target không được resolve phải được ghi là unresolved/unknown, không tự xem đường dữ liệu đã bị chặn.

## 7. Thực hành E — Lời gọi thư viện không có implementation

Trong dự án legacy, source code của một thư viện nội bộ hoặc proprietary API có thể không nằm trong workspace. Ta chỉ có method signature hoặc JAR đã biên dịch.

~~~java
final class LegacyQueryApi {
    private LegacyQueryApi() {
    }

    static native String appendFilter(String baseQuery, String value);

    static native String fixedPublicQuery();
}
~~~

Hai method này là **API giả lập cho bài thực hành**. Từ source declaration, ta biết chữ ký nhưng không biết implementation thực tế làm gì.

Fixture dương:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class MissingModelPositiveFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = LegacyQueryApi.appendFilter(
                "SELECT id FROM users WHERE name = ", requestValue);
        statement.executeQuery(query);
    }
}
~~~

Nếu implementation nối `value` vào query, dữ liệu không tin cậy đến sink. Nhưng chỉ từ declaration `native`, ground truth về semantics của thư viện **chưa được chứng minh**. Đây là bài kiểm tra mô hình thư viện, không phải tự động là positive đã xác minh.

### 7.1. Mô hình transfer function cần mô tả điều gì?

Một summary khái niệm cho `appendFilter`:

~~~text
Method:
  LegacyQueryApi.appendFilter(String baseQuery, String value)

Effects:
  return value may depend on argument 0
  return value is tainted if argument 1 is tainted
  argument 1 is not sanitized
  no additional heap side effects (if verified)
~~~

Đây là mô tả ngữ nghĩa, không phải cú pháp config dùng chung cho mọi scanner. Một công cụ có thể yêu cầu XML, YAML, annotations, taint model DSL hoặc API viết rule riêng.

### 7.2. Chạy ba biến thể có kiểm soát

| Lần chạy | Source model | Library summary | Mục tiêu |
| --- | --- | --- | --- |
| **Run A** | Có | Không | Xem tool xử lý opaque return thế nào |
| **Run B** | Có | Có, đúng contract | Kiểm tra propagation qua library |
| **Run C** | Không | Có | Xem ảnh hưởng khi source chưa được nhận diện |

Với Run A, tool có thể báo finding theo chiến lược conservative, đánh dấu unknown/unresolved, không truyền taint qua return hoặc báo diagnostic khác về thiếu model.

**Không có một kết quả mặc định chung cho mọi analyzer.** Ghi actual behavior và completeness; nếu không có finding nhưng method opaque, không gắn negative.

### 7.3. Positive control sau khi thêm model

Khi contract đã được xác minh độc lập và model đúng được nạp ở Run B, kỳ vọng taint từ `requestValue` qua return của `appendFilter` tới JDBC sink.

Nếu vẫn không báo, kiểm tra model có được load không, method signature có khớp class/package/parameter/return types không, return dependency có gắn đúng argument index không, source/sink có active không và có model khác override hay đánh dấu return trusted không.

### 7.4. Negative control với thư viện trả query hằng

~~~java
final class MissingModelNegativeFixture {
    static void run(Statement statement, String requestValue)
            throws SQLException {
        String query = LegacyQueryApi.fixedPublicQuery();
        statement.executeQuery(query);
    }
}
~~~

Chỉ khi contract hoặc implementation đã xác minh `fixedPublicQuery` trả query hằng không phụ thuộc input, ta mới gắn nhãn negative cho taint từ `requestValue` tới sink.

Nếu không có model và không có implementation, đây là **unknown**, kể cả khi scanner im lặng. Một analyzer bảo thủ có thể báo possible taint; analyzer khác có thể không theo dõi return. Hai kết quả phản ánh cách xử lý unknown/capability, không tự xác định ground truth.

## 8. Tách source model, propagation model và sink model

Một đường taint chỉ được phát hiện khi analyzer nhận diện được những vai trò cần thiết.

| Model | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Source** | Dữ liệu nào bắt đầu không tin cậy? | Request parameter, message payload |
| **Propagation** | Dữ liệu đi qua đâu? | Parameter-to-return, field store/load |
| **Sanitizer/validator** | Khi nào thuộc tính taint được loại bỏ? | Validation có contract cụ thể |
| **Sink** | Dữ liệu nguy hiểm được sử dụng ở đâu? | JDBC query execution |
| **Call/heap summary** | Method bên ngoài tác động thế nào? | Return phụ thuộc argument, field mutation |

Thiếu bất kỳ model nào cũng có thể làm đường dữ liệu không được nối. Vì vậy, khi không có finding, đừng sửa đồng thời tất cả models. Thay từng model để biết điều kiện nào tạo khác biệt.

### 8.1. Source model sai

Nếu `LegacyRequestApi.getParameter()` trả dữ liệu người dùng nhưng bị đánh dấu trusted, taint không khởi đầu. Thêm source model đúng sẽ làm thay đổi kết quả mà không cần sửa source Java.

### 8.2. Propagation model thiếu

Nếu source và sink đều đúng nhưng method thư viện trả dữ liệu phụ thuộc input, thiếu summary có thể làm mất flow qua return/field.

### 8.3. Sink model thiếu

Nếu query đến một wrapper như `DatabaseGateway.run(String)` nhưng analyzer chỉ biết JDBC API bên dưới, cần kiểm tra call graph và sink model cho wrapper. Đừng kết luận SQL safe vì rule không nhận diện điểm sử dụng cuối.

### 8.4. Sanitizer model quá rộng

Nếu model đánh dấu `appendFilter` là sanitizer trong khi nó chỉ nối chuỗi, analyzer có thể loại taint sai và tạo false negative. Chỉ mô hình sanitizer khi có contract chứng minh phép biến đổi loại bỏ đúng thuộc tính nguy hiểm cho đúng context.

## 9. Ma trận kỳ vọng cho các fixture

Bảng dưới ghi **ground truth của từng tình huống và cách diễn giải kết quả**. Với library opaque, ground truth phụ thuộc contract đã xác minh.

| Case | Điều kiện | Ground truth | Kết quả cần kiểm tra |
| --- | --- | --- | --- |
| ALIAS-P | Hai reference cùng object, alias ghi taint, original đọc tại sink | Positive | Heap/points-to propagation |
| ALIAS-N | Hai allocation độc lập, sink đọc object không tainted | Negative | Không gộp object quá rộng |
| ALIAS-B | Alias được tạo rồi gán lại sang object mới | Negative cho flow cũ | Flow-sensitive points-to |
| CALL-P | Helper nhận taint và return vào sink | Positive | Call graph + parameter/return summary |
| CALL-N | Helper trả hằng không phụ thuộc input | Negative | Không overtaint mọi return |
| CALL-HEAP-P | Một method ghi field, method khác đọc field qua cùng object | Positive | Interprocedural heap effects |
| DISPATCH-P | Interface call có implementation chứa sink | Positive | Possible call target resolution |
| LIB-A | Opaque library, thiếu propagation summary | Unknown nếu contract chưa được chứng minh | Conservative/unknown behavior |
| LIB-B | Summary đúng, return phụ thuộc tainted argument | Positive | Model loading và argument mapping |
| LIB-C | Opaque return được contract xác nhận là constant | Negative khi contract/model đúng | Không đánh đồng unknown với safe |
| MODEL-SOURCE | API trả dữ liệu untrusted nhưng source model thiếu | Unknown/không đủ điều kiện kết luận | Source recognition |
| MODEL-SINK | Wrapper gọi sink nhưng sink model thiếu | Unknown/không đủ điều kiện kết luận | Sink recognition |

Một scanner có thể báo nhiều diagnostics cho cùng root cause hoặc đặt primary location khác nhau. Khi so sánh, match theo rule, source/sink, symbol/path và unit đã định, không chỉ đếm dòng warning.

## 10. Xác minh ground truth của library model

Không nên viết model dựa trên phỏng đoán tên method. Một method tên `sanitize` có thể chỉ encode một phần dữ liệu; method tên `appendFilter` có thể nối chuỗi trực tiếp vào SQL.

### 10.1. Dùng implementation tham chiếu

Một cách thực hành là giữ implementation tham chiếu có thể kiểm tra:

~~~java
package lab.lib;

public final class LegacyQueryApiReference {
    private LegacyQueryApiReference() {
    }

    public static String appendFilter(String baseQuery, String value) {
        return baseQuery + "'" + value + "'";
    }

    public static String fixedPublicQuery() {
        return "SELECT id FROM public_users";
    }
}
~~~

Implementation cho thấy:
- `appendFilter` tạo return phụ thuộc `baseQuery` và `value`.
- Dữ liệu từ `value` được nối vào query text.
- `fixedPublicQuery` trả một hằng không phụ thuộc input.

Có thể compile implementation này thành JAR, rồi chạy các biến thể:
1. Scanner có source của thư viện.
2. Scanner chỉ có bytecode/JAR.
3. Scanner chỉ có signature và model.
4. Scanner không có source, bytecode hoặc model.

So sánh giúp tách khả năng phân tích bytecode khỏi khả năng dùng custom summary. Giữ JAR và source revision tương ứng để ground truth không bị lệch.

### 10.2. Không dùng stub khác semantics để xác nhận model

Nếu implementation tham chiếu nối chuỗi nhưng model lại khai báo return untainted, model sai. Một kết quả scanner im lặng khi đó là **false negative do model**, không phải bằng chứng code an toàn.

Review model cùng implementation/API contract và thêm positive/negative fixtures cho từng method quan trọng.

## 11. Bonus — Library model cho nullness

Mô hình thư viện không chỉ ảnh hưởng taint. Nó còn quyết định analyzer hiểu return value, ownership và side effects như thế nào.

Giả sử thư viện có API:

~~~java
package lab.directory;

public interface Directory {
    String lookup(long id);
}
~~~

Chỉ từ chữ ký Java, không thể kết luận return luôn nonnull. Implementation có thể trả null khi không tìm thấy bản ghi.

Consumer:

~~~java
final class DirectoryClient {
    static int displayLength(Directory directory, long id) {
        String name = directory.lookup(id);
        return name.length();
    }
}
~~~

Nếu contract xác nhận `lookup` có thể trả null, dereference có thể gây NPE. Nếu thiếu source/bytecode/model, analyzer có thể đánh dấu unknown, báo possible NPE hoặc không phát hiện tùy chiến lược.

### 11.1. Tạo nhân chứng thực tế

~~~java
final class NullableDirectory implements Directory {
    @Override
    public String lookup(long id) {
        return null;
    }
}
~~~

Với implementation này, caller có thể dereference null. Đây là nhân chứng cho đường lỗi.

Một implementation khác:

~~~java
final class NonNullDirectory implements Directory {
    @Override
    public String lookup(long id) {
        return "public-user";
    }
}
~~~

Chỉ một lần chạy với implementation nonnull không chứng minh mọi implementation của interface đều nonnull. Cần xem tất cả possible targets hoặc contract được đảm bảo.

### 11.2. So sánh các model

| Model | Ý nghĩa | Kết quả diễn giải |
| --- | --- | --- |
| Return nullable | Có thể trả null | Dereference cần được kiểm tra |
| Return nonnull, contract đáng tin | Không trả null theo contract | Có thể loại NPE tại dereference nếu contract được bảo đảm |
| Unknown return | Không đủ thông tin | Giữ unknown hoặc phân tích bảo thủ |
| Model sai | Contract không khớp implementation | Có thể gây FP hoặc FN |

Annotation hoặc model không tự làm implementation trở nên đúng. Nếu khai báo nonnull nhưng implementation vẫn trả null, analyzer có thể tin contract và bỏ sót lỗi. Cần kiểm thử contract bằng implementation/tests độc lập.

## 12. Chạy lab theo từng biến thể

Tạo một bảng run plan trước khi thực thi. Mỗi lần chạy nên chỉ đổi một điều kiện để xác định quan hệ nhân quả.

| Run | Fixture | Heap/call behavior | Library model |
| --- | --- | --- | --- |
| R1 | ALIAS-P | Hai reference cùng object | Không cần |
| R2 | ALIAS-N | Hai allocation sites độc lập | Không cần |
| R3 | ALIAS-B | Alias bị gán lại | Không cần |
| R4 | CALL-P | Taint qua helper return | Source/sink cố định |
| R5 | CALL-HEAP-P | Field store/load qua hai method | Source/sink cố định |
| R6 | DISPATCH-P | Interface dispatch tới JDBC implementation | Call target/model theo tool |
| R7 | LIB-A | Opaque library, thiếu summary | Không có |
| R8 | LIB-B | Cùng code opaque library | Summary đúng |
| R9 | LIB-C | Return hằng theo contract | Summary hằng |
| R10 | NULL-LIB | Nullable external return | Nullable contract |

### 12.1. Quy trình cho mỗi run

1. Ghi run ID và commit.
2. Xác nhận fixture được include.
3. Xác nhận compile/parse thành công.
4. Xác nhận source/sink/rule đang active.
5. Xác nhận library model/version đúng với run.
6. Chạy full analysis hoặc chế độ đã cố định.
7. Lưu raw report, log và scan summary.
8. Ghi findings, unresolved, skipped và completion status.
9. Match kết quả theo case ID, rule ID và primary site.
10. Đối chiếu với ground truth và ghi disposition.

### 12.2. Ví dụ lệnh chạy

Gradle:

~~~bash
./gradlew <scannerTask> --info
~~~

Maven:

~~~bash
mvn -X <configuredAnalysisGoal>
~~~

Các placeholder phải được thay bằng task/goal thực tế của plugin đang dùng. Không giả định mọi scanner có cùng command hoặc cùng report format.

### 12.3. Không thay nhiều model trong một lần

Ví dụ, khi Run A không báo, nếu đồng thời thêm source model, propagation summary và sink model thì Run B báo finding cũng không cho biết model nào giải quyết vấn đề.

Thay lần lượt:
- Source model.
- Propagation summary.
- Sink model.
- Call graph/heap option.

Lưu mỗi cấu hình như một version độc lập.

## 13. Cách đọc kết quả scanner

Kết quả nên được phân loại trước khi diễn giải.

| Kết quả thực tế | Cách hiểu | Bước tiếp theo |
| --- | --- | --- |
| Finding đúng source/sink/path | Có thể là TP | Xác minh ground truth và location |
| Finding tại sink sai object | Có thể là FP do alias over-approximation | Kiểm tra points-to/field sensitivity |
| Không finding trên positive đã xác minh | Có thể là FN trong capability/scope được cam kết | Kiểm tra input, call graph, model, rule |
| Không finding trên opaque library | Chưa đủ để gọi negative | Kiểm tra unresolved/unknown và contract |
| Finding trên negative allocation case | Có thể là FP | Kiểm tra heap abstraction/gộp allocation |
| No report/scan incomplete | Không có kết luận | Sửa setup/timeout/target |
| Rule không hỗ trợ interprocedural flow | Capability gap | Ghi rõ giới hạn và yêu cầu công cụ |

### 13.1. Khi nào gọi là false negative?

Chỉ gọi là FN khi:
- Fixture có ground truth positive độc lập.
- Fixture được phân tích đầy đủ.
- Rule/profile cần đánh giá đã chạy.
- Source/sink và required model được cung cấp đúng theo phạm vi benchmark.
- Công cụ tuyên bố hoặc được yêu cầu hỗ trợ thuộc tính đó.
- Finding tương ứng thực sự không xuất hiện.

Nếu call target chưa resolve hoặc library contract chưa có, có thể phải phân loại **unknown/capability gap**, không tự động gọi FN của rule.

### 13.2. Khi nào gọi là false positive?

Một warning trên negative fixture là FP khi ground truth âm đã được xác minh và warning đúng rule/site được kiểm tra. Nếu warning thuộc rule khác hoặc sink khác, cần match lại oracle.

### 13.3. Unknown không phải một kết quả kém cần che giấu

Unknown cho biết analyzer hoặc reviewer chưa đủ bằng chứng. Với thư viện proprietary, unknown có thể là kết quả trung thực hơn một kết luận an toàn giả tạo. Hãy ghi tỷ lệ unknown và nguyên nhân thiếu model.

## 14. Bảng ghi kết quả thực hành

Dùng một bảng thống nhất cho từng scanner:

| Case ID | Expected | Actual finding | Completeness | Model/config | Disposition |
| --- | --- | --- | --- | --- | --- |
| ALIAS-P | Positive |  |  |  |  |
| ALIAS-N | Negative |  |  |  |  |
| ALIAS-B | Negative |  |  |  |  |
| CALL-P | Positive |  |  |  |  |
| CALL-N | Negative |  |  |  |  |
| CALL-HEAP-P | Positive |  |  |  |  |
| DISPATCH-P | Positive |  |  |  |  |
| LIB-A | Unknown |  |  | No summary |  |
| LIB-B | Positive |  |  | Correct summary |  |
| LIB-C | Negative by contract |  |  | Constant summary |  |
| NULL-LIB | Positive/unknown by contract |  |  | Nullable model |  |

Các ô trống được điền từ run thực tế. Không tự điền kết quả giả định thay cho output scanner.

### 14.1. Metadata bắt buộc

~~~text
Tool/plugin version:
Rule ID/profile:
JDK and source level:
Build/compiler version:
Commit/revision:
Fixture ID:
Source/sink model version:
Library model version:
Heap/call graph options:
Expected scope:
Analyzed scope:
Completion status:
Raw report path:
Finding identity/location:
Reviewer disposition:
~~~

### 14.2. So sánh hai công cụ

Khi Tool A báo ALIAS-P còn Tool B không báo:
- Xác minh cả hai nhận cùng bytecode/source.
- Kiểm tra rule property có tương đương không.
- Kiểm tra heap/points-to capability.
- Xem tool B có đánh dấu unresolved hoặc unsupported không.
- Đối chiếu positive control khác để xem đây là giới hạn chung hay riêng alias.

Không kết luận Tool A “tốt hơn” chỉ từ một fixture. Cần benchmark có nhiều biến thể và ground truth.

## 15. Thử nghiệm ablation để tìm nguyên nhân

**Ablation** là lần lượt bỏ một thành phần để quan sát output thay đổi ra sao. Trong lab này, nó giúp xác định model hoặc analysis feature nào tạo finding.

Ví dụ baseline đầy đủ báo ALIAS-P. Sau đó:
1. Tắt heap/field propagation nếu tool cho phép.
2. Chạy lại cùng fixture.
3. Khôi phục heap analysis, tắt interprocedural summaries.
4. Chạy lại.
5. Khôi phục summary, bỏ library model.
6. Chạy lại.
7. So report, unresolved và completion.

### 15.1. Đọc kết quả ablation

Nếu tắt heap analysis làm ALIAS-P mất finding, đó là bằng chứng rule phụ thuộc heap modeling. Nếu bỏ summary làm LIB-B không còn finding và xuất unresolved, summary có vai trò trong propagation.

Ablation cho biết thành phần nào ảnh hưởng kết quả; nó không tự chứng minh thành phần đó đúng. Ground truth và contract vẫn cần độc lập.

### 15.2. Không ablate rồi quên khôi phục cấu hình

Ghi profile riêng cho từng run. Trước khi kết thúc lab, xác nhận profile mặc định được khôi phục và chạy lại một positive control. Tránh để cấu hình thử nghiệm yếu hơn đi vào build/CI thật.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân cần xem xét | Phép kiểm tra |
| --- | --- | --- |
| ALIAS-P không báo | Heap/points-to propagation thiếu | So field store/load, bật heap trace |
| ALIAS-N lại báo | Hai allocation bị gộp | Kiểm tra allocation-site abstraction |
| CALL-P không báo | Call edge hoặc parameter-return summary thiếu | Xem call graph và method trace |
| CALL-N lại báo | Return bị overtaint | Kiểm tra summary và context sensitivity |
| CALL-HEAP-P không báo | Side effect/field summary bị mất | Theo dõi heap write/read qua method |
| DISPATCH-P không báo | Interface implementation không resolve | Kiểm tra classpath, DI/proxy, call targets |
| LIB-A không báo, không unresolved | Có thể mất taint ở opaque return | Thêm audited summary và so sánh |
| LIB-A báo possible taint | Analyzer xử lý unknown bảo thủ | Xác minh path và confidence |
| LIB-B vẫn không báo | Model không load/khớp signature | Kiểm tra model ID, class, descriptor, argument index |
| LIB-C lại báo | Constant summary thiếu/sai | Kiểm tra model return contract |
| NULL-LIB không báo | Return bị mặc định nonnull hoặc model sai | Xác minh contract và implementation |
| Mọi fixture đều không báo | Scanner/rule/source/sink chưa chạy | Kiểm tra run summary và positive control |

Không sửa code production để che một lỗi cấu hình hoặc model. Trước tiên tái hiện bằng fixture tối thiểu, sau đó sửa đúng thành phần chịu trách nhiệm.

## 17. Bài tập thực hành có đáp án

### Bài A — Hai reference cùng object

~~~java
QueryBox first = new QueryBox();
QueryBox second = first;
second.query = untrustedSql;
statement.executeQuery(first.query);
~~~

**Câu hỏi:** Taint có thể tới sink không?

**Đáp án:** Có. `first` và `second` trỏ tới cùng object. Ghi field qua `second` làm thay đổi giá trị đọc qua `first`. Đây là positive cho heap/alias propagation.

### Bài B — Hai object độc lập

~~~java
QueryBox first = new QueryBox();
first.query = "SELECT id FROM public_users";

QueryBox second = new QueryBox();
second.query = untrustedSql;

statement.executeQuery(first.query);
~~~

**Đáp án:** Không có đường taint từ `second.query` tới sink đọc `first.query`. Đây là negative cho site được xét. Nếu scanner báo, kiểm tra points-to abstraction và finding location.

### Bài C — Alias bị gán lại

~~~java
QueryBox first = new QueryBox();
QueryBox second = first;
second = new QueryBox();
second.query = untrustedSql;
statement.executeQuery(first.query);
~~~

**Đáp án:** Sau phép gán lại, `second` trỏ tới object mới. Taint không đi vào `first.query`. Đây là boundary-negative kiểm tra flow-sensitive aliasing.

### Bài D — Helper return

~~~java
static String build(String input) {
    return "SELECT id FROM users WHERE name = '" + input + "'";
}

String query = build(requestValue);
statement.executeQuery(query);
~~~

**Đáp án:** Positive nếu `requestValue` là source và JDBC call là sink. Analyzer cần call edge và parameter-to-return propagation.

### Bài E — Helper trả hằng

~~~java
static String buildPublicQuery() {
    return "SELECT id FROM public_users";
}

statement.executeQuery(buildPublicQuery());
~~~

**Đáp án:** Negative cho taint từ request parameter tới sink, vì helper không nhận hoặc sử dụng input. Nếu warning, kiểm tra overtaint/summary.

### Bài F — Interface dispatch

Caller gọi `executor.execute(query)` qua interface; implementation trong dependency thực hiện JDBC call.

**Đáp án:** Cần kiểm tra possible implementation và call graph. Nếu implementation không nằm trong classpath hoặc DI/proxy model không được resolve, kết quả có thể unresolved. Không tự kết luận query đã được xử lý an toàn.

### Bài G — Library không có model

Một method thư viện opaque nhận `requestValue` và trả String. Scanner không báo, log cho biết method summary unavailable.

**Đáp án:** Chưa đủ bằng chứng để gắn negative. Trạng thái phù hợp là unknown/capability gap cho propagation qua API này. Cần contract hoặc implementation tham chiếu.

### Bài H — Thêm summary đúng

Model xác nhận return của `appendFilter(base, value)` phụ thuộc `value` và không sanitize SQL metacharacters. Sau khi model được nạp, positive fixture vẫn không báo.

**Đáp án:** Kiểm tra model có khớp class, method descriptor và argument index; source/sink có enabled; scope và call target có complete không. Nếu tất cả đúng, đây có thể là FN/regression trong capability được cam kết.

### Bài I — Model đánh dấu sanitizer sai

Thư viện chỉ gọi `trim()` nhưng model khai báo return đã sanitize SQL injection.

**Đáp án:** Model sai semantics. Nó có thể loại taint không hợp lệ và gây FN. Sửa model theo implementation/contract đã xác minh; `trim()` không tự ngăn SQL injection.

### Bài J — Tool A báo, Tool B không báo

Cả hai chạy cùng source và JDK. ALIAS-P là positive; Tool A báo đúng sink, Tool B không báo nhưng không có thông tin unresolved.

**Đáp án:** Kiểm tra rule equivalence, heap/points-to sensitivity và khả năng interprocedural. Nếu Tool B cam kết hỗ trợ tình huống đó và scan hoàn tất, đây là ứng viên FN/capability regression. Một case chưa đủ để kết luận chất lượng tổng thể.

### Bài K — Tool báo trên ALIAS-N

Ground truth xác nhận hai allocation sites độc lập; scanner báo taint tại sink đọc object không tainted.

**Đáp án:** Có thể là FP do heap abstraction gộp objects hoặc field sensitivity không đủ. Xác minh rule ID, primary sink và path trace trước khi phân loại.

### Bài L — Return có thể null

Thư viện có contract đã xác minh rằng `Directory.lookup` có thể trả null; caller gọi `length()` mà không guard.

**Đáp án:** Positive cho possible NPE. Nếu thiếu model và scanner im lặng, không xem là negative; nếu model nullable được load mà vẫn không báo trong scope hỗ trợ, điều tra nullness summary.

### Bài M — Source model bị thiếu

`LegacyRequestApi.getParameter()` trả dữ liệu do người dùng kiểm soát nhưng không được khai báo là source.

**Đáp án:** Taint không có điểm bắt đầu trong model. Thêm source model đúng và chạy lại. Một report rỗng trước đó không chứng minh sink an toàn.

### Bài N — Source và sink đúng nhưng model wrapper thiếu

Request source và JDBC sink đã được cấu hình, nhưng dữ liệu đi qua một thư viện wrapper opaque không có propagation summary.

**Đáp án:** Tách thử direct flow, helper flow và opaque-library flow. Bổ sung summary dựa trên implementation/contract. Ghi unresolved/unknown cho lần chạy thiếu model.

### Bài O — Kết quả ablation

Khi tắt heap analysis, ALIAS-P mất finding; khi bật lại heap analysis nhưng bỏ library summary, LIB-B mất finding.

**Đáp án:** Heap analysis ảnh hưởng ALIAS-P; library summary ảnh hưởng LIB-B. Đây là bằng chứng về thành phần tác động đến output, không phải tự chứng minh các model đúng. Cần giữ positive/negative controls và kiểm tra lại profile production.

### Bài P — No finding nhưng scan incomplete

Một fixture positive nằm trong file bị skip vì unsupported class version; report không có finding.

**Đáp án:** INCOMPLETE, không phải TN hay bằng chứng rule yếu. Dùng JDK/scanner tương thích và xác nhận file được phân tích.

## 18. Checklist hoàn thành lab

1. Revision, JDK, build tool và dependency có được cố định?
2. Source/sink model có được xác minh và bật trong tất cả runs?
3. ALIAS-P có hai reference cùng allocation và sink đọc đúng field?
4. ALIAS-N có hai allocation sites riêng và sink đọc đúng object?
5. ALIAS-B có kiểm tra việc alias bị gán lại?
6. CALL-P kiểm tra parameter-to-return propagation?
7. CALL-N xác minh helper trả hằng không phụ thuộc input?
8. CALL-HEAP-P kiểm tra field store/load qua nhiều method?
9. DISPATCH-P kiểm tra interface/virtual call targets?
10. Library opaque có được phân loại unknown khi thiếu ground truth/model?
11. Model summary có dựa trên implementation hoặc contract được xác minh?
12. Source, propagation, sink và sanitizer models có được kiểm tra riêng?
13. Raw report, logs, completion và unresolved targets được lưu cho từng run?
14. Findings được match theo rule/site/path thay vì chỉ warning count?
15. FP, FN, unknown, capability gap và setup failure được phân biệt?
16. Có positive/negative controls cho từng nhóm?
17. Cấu hình ablation đã được khôi phục sau thí nghiệm?
18. Có regression fixture cho mỗi khác biệt quan trọng đã xác minh?

## 19. Ghi nhớ

- **Alias là quan hệ giữa reference và object:** hai biến có thể truy cập cùng một field; hai allocation sites độc lập không nên bị gộp tùy tiện.
- **Interprocedural flow gồm call graph và method effects:** phải theo dõi parameter, return, heap side effects và possible dispatch targets.
- **Library model mô tả contract/summary của API bên ngoài**, không phải phỏng đoán từ tên method.
- **Source, propagation, sanitizer và sink là các vai trò khác nhau.** Thiếu một model có thể làm đứt đường taint.
- **Không finding trên opaque call không chứng minh an toàn.** Nếu contract chưa rõ hoặc target chưa resolve, giữ unknown.
- **Positive/negative controls phải có ground truth độc lập**, scope hoàn tất và rule tương ứng được bật.
- **Ablation giúp tìm nguyên nhân output thay đổi**, nhưng không thay thế việc xác minh model và semantics.
- Khi so sánh tool, giữ cùng source, JDK, dependency, scope và rule property; ghi cả unresolved, skipped và completeness.
- Trong thực tế Java, hãy dùng fixture nhỏ để cô lập alias, call flow và library summaries trước khi điều tra report trên toàn repository; **giải thích được vì sao scanner báo hoặc không báo mới là kết quả của bài thực hành**.
