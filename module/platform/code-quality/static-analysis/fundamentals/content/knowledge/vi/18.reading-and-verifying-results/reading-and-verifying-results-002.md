# Đọc đường đi dữ liệu, chuỗi lời gọi và các vị trí liên quan

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, từ CFG, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và rủi ro bảo mật. Đọc một cảnh báo không chỉ là nhìn dòng được tô đỏ. Đặc biệt với phân tích **liên phương thức**, công cụ có thể báo một chuỗi sự kiện bắt đầu ở phương thức nhận dữ liệu, đi qua vài lần truyền tham số, phép gán hoặc thay đổi đối tượng, rồi kết thúc ở một thao tác nguy hiểm.

Chương **Đọc và xác minh kết quả** tập trung vào ba kỹ năng kết nối với nhau:

- **Đọc đường đi dữ liệu (data-flow path):** giá trị hoặc thuộc tính như `TAINTED`, `MAYBE_NULL` hay trạng thái tài nguyên được truyền và biến đổi như thế nào?
- **Đọc chuỗi lời gọi (call chain):** phương thức nào gọi phương thức nào; tại call site, đối số và tham số tương ứng ra sao?
- **Đọc các vị trí liên quan (related locations):** vị trí chính của cảnh báo, vị trí nguồn, trung gian, guard, điểm hợp, sink và những đoạn mã cần kiểm chứng nằm ở đâu?

Mục đích không phải mặc định tin hoặc bác bỏ cảnh báo, mà là **dựng lại một lập luận có chứng cứ**: điều gì được công cụ chứng minh, điều gì chỉ có thể xảy ra theo xấp xỉ, giả định nào còn thiếu và bước sửa mã nào giải quyết đúng vấn đề.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **vị trí chính (primary location)** và **vị trí phụ/liên quan (secondary/related location)** trong một finding.
2. Nhận diện **source, propagation, call, return, field/heap access, transformation, sink** của một đường đi dữ liệu.
3. Lần theo **đối số ở caller → tham số của callee → return/side effect → caller** qua nhiều phương thức Java.
4. Phân biệt **call chain tĩnh** với **stack trace khi chương trình đã chạy**.
5. Kiểm tra điều kiện nhánh, guard, trạng thái alias, ngoại lệ và mô hình thư viện trước khi xác nhận một đường có khả thi hay không.
6. Xác minh cảnh báo bằng test, hợp đồng API và phân tích ngữ nghĩa Java; biết khi nào kết luận là **true positive, false positive hoặc chưa đủ thông tin**.
7. Đọc kết quả IDE, build, CI với thông tin về commit, classpath, artifact, rule profile và phạm vi quét.
8. Viết một ghi chú triage hoặc bug report đủ để người khác tái hiện, sửa và kiểm tra lại.

## 2. “Đường đi” trong báo cáo phân tích tĩnh nghĩa là gì?

Từ *path* có thể được dùng ở ít nhất ba lớp nghĩa:

| Loại đường | Mô tả | Câu hỏi tiêu biểu |
| --- | --- | --- |
| **Control-flow path** | Chuỗi lệnh/basic block có thể đi qua trong CFG | Một guard có chạy trước phép dereference không? |
| **Data-flow path** | Chuỗi định nghĩa, phép gán, truyền tham số, field, return khiến thông tin chảy từ điểm này đến điểm khác | Dữ liệu HTTP có thể tới `executeQuery` không? |
| **Call path/chain** | Chuỗi call site nối caller và callee trong call graph | `Controller` gọi `Service` rồi `Repository` như thế nào? |

Ba loại đường này **liên quan nhưng không đồng nhất**. Một data-flow path thường đi qua các call site, nhưng một cạnh call graph chỉ chứng minh hoặc xấp xỉ rằng **có thể gọi** một phương thức, **không tự chứng minh** giá trị dữ liệu nhạy cảm được truyền đến sink.

Ví dụ:

~~~java
static void dispatch(String input) {
    validate(input);
    sendConstant();
}

static void sendConstant() {
    useInSensitiveSink("fixed value");
}
~~~

Ở đây có chuỗi lời gọi tới `useInSensitiveSink`, nhưng nếu `sendConstant` thật sự chỉ truyền chuỗi hằng, không có đường dữ liệu từ `input` đến đối số của sink trong ví dụ này. **Call chain không đủ thay thế data-flow evidence.**

### 2.1. Đường phân tích khác đường đã chạy

Một static analyzer có thể hiển thị đường **tiềm năng** mà không chạy chương trình. Nếu nó dùng xấp xỉ thừa, một số tổ hợp điều kiện sau khi hợp luồng có thể **không khả thi** trong runtime.

Ngược lại, test hoặc runtime stack trace là **quan sát từ một lần chạy cụ thể**. Một đường lỗi được tái hiện bằng test có bằng chứng khác với đường chỉ xuất hiện trong tập trạng thái trừu tượng.

Khi đọc finding, phải xác định **loại bằng chứng** thay vì mặc định mọi bước của trace là thứ đã xảy ra.

## 3. Anatomy của một finding: đọc gì trước?

Một báo cáo minh họa, không thuộc cú pháp cố định của bất kỳ scanner nào:

~~~text
Rule: java/possible-sql-injection
Severity: High
Primary location: UserRepository.findByName(...)
  operation: Statement.executeQuery(sql)
Message: Untrusted data may reach SQL text

Related location 1: HttpAdapter.handle(...)
  source: request parameter
Related location 2: SearchService.searchByName(...)
  argument 1 -> parameter name
Related location 3: SearchService.searchByName(...)
  transformation: name.trim()
Related location 4: UserRepository.findByName(...)
  SQL string concatenation
Trace status: potential path; feasibility not independently confirmed
~~~

Những trường thường cần đọc:

| Thành phần | Ý nghĩa | Cần kiểm chứng |
| --- | --- | --- |
| **Rule ID và message** | Loại vấn đề công cụ tìm kiếm | Rule thực sự phát hiện thuộc tính nào? |
| **Severity/priority** | Mức ưu tiên do rule hoặc tổ chức đặt | Có phụ thuộc khả năng khai thác và ngữ cảnh thật? |
| **Primary location** | Điểm chính gắn với finding; thường là thao tác lỗi hoặc nơi có thể sửa | Đây là sink, phép sử dụng nguy hiểm hay điểm khai báo? |
| **Related locations** | Các đoạn mã bổ trợ lập luận | Source, guard, call site, return, assignment nào quan trọng? |
| **Flow steps / trace** | Một chuỗi truyền dữ liệu hoặc thực thi theo mô hình | Mỗi bước có tương ứng với dữ liệu và nhánh thực tế không? |
| **Path condition/assumptions** | Điều kiện cần để đường xảy ra, nếu engine có cung cấp | Có ràng buộc mâu thuẫn hoặc thiếu tiền điều kiện? |
| **Confidence/status** | Mức tin cậy, khả năng tái hiện hoặc phạm vi khám phá | “Possible” khác “confirmed with witness” |
| **Source range** | File, dòng, cột, symbol và module | Có phải đúng phiên bản code/bytecode đang chạy? |

**Primary location không luôn là source hay sink.** Với taint finding, nó thường nằm tại sink; với nullness, tại dereference; với quy tắc resource, tại đường thoát hoặc lời gọi mở tài nguyên; với quy tắc kiến trúc, tại cạnh phụ thuộc. Quy ước cụ thể tùy engine.

### 3.1. Vì sao chỉ sửa dòng được tô đỏ thường chưa đủ?

Một cảnh báo SQL injection ở `executeQuery(sql)` có thể xuất phát từ chuỗi ghép ở nhiều dòng trước, bên trong một helper ở module khác. Sửa bằng cách chèn validation tùy ý gần sink có thể không giải quyết nguồn gốc. Người review cần tìm **cách dữ liệu đến sink**, rồi chọn biện pháp đúng thuộc tính như tham số hóa SQL.

## 4. Ví dụ xuyên nhiều phương thức: đường taint tới SQL

Xét ba lớp Java; giả sử tham số `requestName` nhận giá trị từ một HTTP request, nên được coi là **untrusted source**. Ví dụ cố ý dùng cách ghép SQL không an toàn để minh họa luồng dữ liệu.

~~~java
final class HttpAdapter {
    static void handle(
            java.sql.Connection connection,
            String requestName) throws java.sql.SQLException {

        String supplied = requestName;
        new SearchService().searchByName(connection, supplied);
    }
}

final class SearchService {
    void searchByName(
            java.sql.Connection connection,
            String rawName) throws java.sql.SQLException {

        String normalized = rawName.trim();
        new UserRepository().findByName(connection, normalized);
    }
}

final class UserRepository {
    void findByName(
            java.sql.Connection connection,
            String name) throws java.sql.SQLException {

        String sql =
                "SELECT id FROM users WHERE name = '" + name + "'";

        try (java.sql.Statement statement = connection.createStatement();
             java.sql.ResultSet rows = statement.executeQuery(sql)) {

            while (rows.next()) {
                // Đọc kết quả.
            }
        }
    }
}
~~~

Trong ví dụ, `handle` là entry point **giả định** nhận input HTTP. Nếu phân tích tĩnh không có framework model/annotation đánh dấu tham số đó là source, analyzer có thể **không tự biết** `requestName` không tin cậy.

### 4.1. Đọc các bước của data-flow trace

| Bước | Vị trí | Hành động | Điều gì được giữ/truyền? |
| ---: | --- | --- | --- |
| 1 | `HttpAdapter.handle`, parameter `requestName` | **Source** | Chuỗi có nguồn gốc không tin cậy |
| 2 | `String supplied = requestName` | **Assignment** | `supplied` phụ thuộc `requestName` |
| 3 | `searchByName(connection, supplied)` | **Call argument** | Truyền `supplied` vào đối số tương ứng của callee |
| 4 | `SearchService.searchByName`, parameter `rawName` | **Parameter binding** | `rawName` nhận cùng giá trị tham chiếu chuỗi |
| 5 | `rawName.trim()` | **Transformation** | Kết quả vẫn có thể phụ thuộc dữ liệu ban đầu |
| 6 | `findByName(connection, normalized)` | **Call argument** | Truyền biến đã chuẩn hóa vào repository |
| 7 | `UserRepository.findByName`, parameter `name` | **Parameter binding** | `name` vẫn có thể chứa dữ liệu người dùng |
| 8 | `"..." + name + "'"` | **Concatenation** | Input được đưa vào text của câu SQL |
| 9 | `statement.executeQuery(sql)` | **Sink** | Câu SQL được gửi tới driver để thực thi |

Vì `trim()` chỉ loại bỏ một số khoảng trắng ở hai đầu chuỗi, nó **không phải sanitizer bảo đảm an toàn cho cú pháp SQL**. Một quy tắc taint hợp lý có thể tiếp tục truyền `TAINTED` từ `rawName` sang `normalized`.

### 4.2. Sơ đồ nối dữ liệu và lời gọi

~~~mermaid
flowchart TD
    A["HttpAdapter.handle: requestName / source"]
    B["supplied = requestName"]
    C["SearchService.searchByName(supplied) / call"]
    D["rawName / parameter"]
    E["normalized = rawName.trim()"]
    F["UserRepository.findByName(normalized) / call"]
    G["name / parameter"]
    H["sql = prefix + name + suffix"]
    I["Statement.executeQuery(sql) / sink"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
~~~

Sơ đồ thể hiện **một đường truyền dữ liệu**, không phải bằng chứng đã chạy HTTP request cụ thể. Khi xác minh, cần kiểm tra tại mỗi call site rằng đối số nào được ánh xạ sang tham số nào, callee thực sự là ai và có nhánh nào ngăn dòng dữ liệu đi tiếp không.

### 4.3. Vì sao severity không thay cho khả năng khai thác?

Một engine có thể đánh dấu rule này “High” vì nối chuỗi dữ liệu không tin cậy vào SQL là nguy cơ quan trọng. Nhưng mức độ ảnh hưởng thật còn phụ thuộc đầu vào có tới được endpoint không, quyền truy cập database, mục tiêu truy vấn, ràng buộc trước đó và môi trường.

Ta không cần chứng minh hệ thống đã bị tấn công để sửa mẫu nối chuỗi không an toàn. Tuy nhiên, khi ghi báo cáo phải phân biệt **nguy cơ có đường đi hợp lý** với **một sự kiện tấn công đã xảy ra**.

## 5. Chuỗi lời gọi: theo dõi caller, callee và ngữ cảnh

Với Java, mỗi call site cần được đọc ở hai phía:

~~~text
Caller:
  service.searchByName(connection, supplied)
          ^            ^          ^
          receiver     arg 0      arg 1

Callee:
  void searchByName(Connection connection, String rawName)
                                 ^                 ^
                             param 0           param 1
~~~

Đánh số đối số minh họa ở đây **không tính receiver** là một đối số nguồn độc lập; một số biểu diễn bytecode/IR có thể gắn chỉ số riêng cho receiver. Vì vậy, khi đọc external model hoặc vị trí `argument 0`, hãy xem **quy ước cụ thể của công cụ** để tránh gắn nhãn sai tham số.

### 5.1. Ba nơi dễ đứt luồng dữ liệu

**Qua lời gọi:** Cảnh báo có thể thiếu nếu analyzer không nối `supplied` với `rawName`.

**Qua giá trị trả về:** Nếu helper trả biến đầu vào đã được biến đổi, analyzer cần nối biểu thức `return` với giá trị được nhận ở caller.

**Qua heap/side effect:** Callee có thể không trả gì nhưng sửa field hoặc phần tử của một object. Chỉ nhìn return không đủ cho một số đường dữ liệu.

### 5.2. Đọc lời gọi qua interface

~~~java
interface Formatter {
    String format(String value);
}

static String render(Formatter formatter, String input) {
    return formatter.format(input);
}
~~~

Callee thực có thể là một trong nhiều implementation. Khi đọc một call path, hãy hỏi:

- Receiver có thể trỏ đến những lớp nào theo points-to/class hierarchy?
- Các implementation có được đưa vào classpath không?
- Có proxy, reflection hoặc dependency injection chọn lớp lúc chạy không?
- Công cụ chọn **một đích đã chứng minh** hay liệt kê **nhiều đích khả dĩ**?
- Có external summary nào bảo đảm hoặc phủ định việc truyền dữ liệu qua callee không?

**Một cạnh call graph là khả năng gọi, không nhất thiết là lời gọi đã xảy ra.** Không nên coi mọi nhánh dispatch mà analyzer báo là đường thực thi khả thi.

### 5.3. Call chain khác runtime stack trace

| Static call chain | Runtime stack trace |
| --- | --- |
| Suy từ mã nguồn/bytecode, class hierarchy, points-to và mô hình | Quan sát các frame tại lúc exception hoặc lấy stack |
| Có thể chứa nhiều đích gọi khả dĩ | Mô tả một chuỗi frame của lần chạy cụ thể |
| Có thể vượt qua summary thư viện mà không mở thân phương thức | Chỉ thấy frame hiện diện, có thể thiếu tác vụ đã kết thúc |
| Có thể tạo đường giả hoặc thiếu đường thật do mô hình | Có bằng chứng một execution nhưng không đại diện mọi đầu vào |

Với queue, callback hoặc tác vụ bất đồng bộ, một data-flow path có thể nối **hai call stack khác nhau** qua lưu trữ, serialization hoặc message, chứ không phải một runtime stack liên tục.

## 6. Đọc các vị trí liên quan theo vai trò

Một số định dạng báo cáo có thể hiển thị danh sách “related locations”, “secondary locations”, “flows” hoặc “steps”. Không nên coi tất cả vị trí này đều là lỗi.

| Loại vị trí | Cách hiểu | Kiểm tra cụ thể |
| --- | --- | --- |
| **Source location** | Nơi dữ liệu/đối tượng mang thuộc tính bắt đầu được theo dõi | HTTP input hay dữ liệu đã được xác minh? |
| **Definition/assignment** | Nơi giá trị mới được tạo hoặc ghi đè | Biến có bị overwrite sau đó không? |
| **Call site** | Nơi caller chuyển dữ liệu vào callee | Đúng overload, receiver và tham số không? |
| **Parameter location** | Callee nhận dữ liệu ở tham số | Đúng chỉ số và biến không? |
| **Return location** | Dữ liệu quay lại caller | Return có phụ thuộc input đang xét không? |
| **Field/array access** | Truyền qua trạng thái heap | Có alias, mutation hay cùng đối tượng không? |
| **Guard/path condition** | Nhánh ràng buộc đường đi | Guard có chắc chắn được thực hiện trước sink không? |
| **Sanitizer/transform** | Biến đổi được công cụ xem là lọc/chặn taint | Có đúng chính sách và ngữ cảnh sink không? |
| **Sink/unsafe use** | Thao tác sử dụng có thể gây lỗi | `executeQuery`, `length()` trên null, `read()` trên resource |
| **Exceptional exit** | Một đường đi kết thúc bằng exception | `finally` hoặc cleanup có chạy không? |

**Primary location có thể là điểm cần sửa, nhưng source/guard/call site thường giải thích vì sao nó được báo.** Một vị trí “related” là **mắt xích lập luận**, không nhất thiết là dòng code sai.

### 6.1. Đừng chỉ nhìn số dòng

Một bộ phân tích bytecode có thể chỉ hiển thị dòng nguồn gần nhất vì:

- Có nhiều biểu thức hoặc lời gọi trên cùng một dòng Java.
- Compiler sinh bridge/synthetic method, lambda hoặc bytecode phụ trợ.
- Debug line number table không đầy đủ.
- Source được hiển thị không khớp bytecode của artifact.
- Generated code, annotation processor hoặc instrumentation đã thay đổi luồng lệnh.

Khi dòng được tô đỏ nhìn không đúng, hãy xác minh **method signature, class, module, line/column range, bytecode artifact và commit**; không vội kết luận scanner sai.

## 7. Đọc data-flow qua gán, return, field và alias

### 7.1. Assignment và overwrite

~~~java
static String example(String input) {
    String value = input;     // phụ thuộc input
    value = "fixed";          // ghi đè bằng hằng
    return value;             // không còn phụ thuộc input
}
~~~

Một phân tích **flow-sensitive** có thể chứng minh giá trị trả về không còn mang taint từ `input`. Nếu report vẫn giữ đường `input → return`, hãy xem rule có flow-insensitive, có alias/side effect hay đường khác làm thay đổi kết luận không.

### 7.2. Return qua helper

~~~java
static String copy(String value) {
    return value;
}

static String downstream(String requestValue) {
    return copy(requestValue);
}
~~~

Ở đây đường data-flow đi từ `requestValue` tới tham số `value`, qua `return value` rồi quay về return của `downstream`. Không cần thay đổi nội dung chuỗi để một **thuộc tính taint** truyền qua lời gọi.

### 7.3. Dữ liệu qua field và alias

~~~java
final class RequestContext {
    String payload;
}

static void store(RequestContext ctx, String input) {
    ctx.payload = input;
}

static String load(RequestContext ctx) {
    return ctx.payload;
}
~~~

Nếu caller thực sự dùng **cùng một đối tượng** cho hai lời gọi:

~~~java
RequestContext ctx = new RequestContext();
store(ctx, requestValue);
String result = load(ctx);
~~~

thì dữ liệu có thể chảy qua `ctx.payload`. Một trace có thể ghi “write field”, “heap store”, “read field” thay vì chỉ “assignment”.

Nhưng nếu hai lời gọi nhận hai đối tượng khác nhau và không alias, không được tự giả định dữ liệu chảy từ một object sang object còn lại. Ngược lại, nếu analyzer **không thể chứng minh khác đối tượng**, một may-analysis có thể giữ khả năng alias và gây cảnh báo dư.

### 7.4. Collections và mảng

~~~java
static String firstItem(java.util.List<String> items) {
    return items.get(0);
}
~~~

Nếu dữ liệu đã được đưa vào `items` trước đó, đường taint có thể đi qua `List.add` và `List.get`. Công cụ cần model cho collection/heap; nếu chỉ đọc return của `add` mà bỏ effect lên danh sách, trace có thể bị đứt.

Ngoài ra, gọi `get(0)` với danh sách rỗng có thể ném `IndexOutOfBoundsException`. Đó là một thuộc tính **khác** với việc giá trị lấy ra có tainted hay không.

## 8. Kiểm tra điều kiện nhánh: đường có thực sự khả thi?

Một data-flow path cần phù hợp với **control-flow path**. Tại mỗi nhánh, hãy kiểm tra:

1. Điều kiện nào cần đúng để vào nhánh?
2. Có guard nào khiến đường dừng bằng `return` hoặc `throw` không?
3. Những điều kiện đó có thể đồng thời thỏa hay mâu thuẫn?
4. Có phép gán hoặc mutation nào giữa guard và sink làm điều kiện mất hiệu lực?
5. Có đường ngoại lệ hoặc `finally` khiến control flow khác hình dung không?

### 8.1. Guard null có thể chặn một đường lỗi

~~~java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }

    return name.length();
}
~~~

Nếu `name == null`, phương thức trả về trước khi gọi `length()`. Trên đường đến dereference, ta có điều kiện `name != null`. Một nullness analyzer có lọc nhánh phù hợp có thể chứng minh không có NPE tại `length()`.

Nếu finding vẫn xuất hiện, nguyên nhân có thể là:

- Scanner không nhận diện guard.
- Có một đường khác đến cùng use.
- Đang xem artifact/source phiên bản khác.
- Nullness model hoặc CFG bất thường.

Không kết luận false positive trước khi kiểm tra **đúng method, đúng đường đi và đúng bytecode**.

### 8.2. Điều kiện mâu thuẫn tạo đường giả

~~~java
static boolean impossible(int x) {
    if (x > 10) {
        if (x < 0) {
            return true;
        }
    }
    return false;
}
~~~

Đường tới `return true` đòi:

~~~text
PC = (x > 10) ∧ (x < 0)
~~~

Công thức `UNSAT` trên `int` Java, nên đường đó không khả thi. Nếu một cảnh báo dựa trên đường này, nó có thể xuất phát từ xấp xỉ quá rộng hoặc thiếu phân tích path condition.

### 8.3. Guard không tự biến dữ liệu thành an toàn cho mọi sink

~~~java
static void query(
        java.sql.Statement statement,
        String name) throws java.sql.SQLException {

    if (name == null || name.isBlank()) {
        return;
    }

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";
    statement.executeQuery(sql);
}
~~~

Guard chỉ chứng minh `name` không null/blank trên đường đến query. Nó **không** chứng minh chuỗi an toàn để ghép vào cú pháp SQL. Một cảnh báo SQL injection vẫn có lý do tồn tại.

**Nullness validation và SQL parameterization là hai thuộc tính khác nhau.**

## 9. Đọc sink đúng ngữ cảnh, không tìm “sanitizer chung”

Một đường taint đi tới sink chỉ có ý nghĩa khi hiểu **parser hoặc API cuối cùng**.

| Sink | Dữ liệu nguy hiểm được dùng như thế nào? | Cách bảo vệ thường phù hợp |
| --- | --- | --- |
| `Statement.executeQuery` với SQL ghép chuỗi | Dữ liệu trở thành text của câu SQL | `PreparedStatement` với parameter cho giá trị |
| HTML response text | Dữ liệu có thể bị diễn giải thành markup | HTML text encoding hoặc DOM `textContent` |
| HTML attribute | Dữ liệu có thể phá cú pháp giá trị attribute | HTML attribute encoding và tên attribute cố định |
| URL/HTTP client | Đầu vào có thể chọn đích gọi từ server | Kiểm soát scheme/host/redirect/egress; URL component encoding khi cần |
| Process invocation | Dữ liệu có thể bị shell/argument parser diễn giải | Tránh shell, tách tham số, allowlist executable/option |
| File path | Dữ liệu có thể điều hướng ngoài thư mục dự kiến | Đường dẫn do server kiểm soát, kiểm tra symlink/race |
| Logging | Dữ liệu có thể giả cấu trúc log hoặc lộ secrets | Structured logging, giới hạn và kiểm soát ký tự |

**Không có encoder/sanitizer áp dụng cho mọi sink.** Ví dụ, `String.trim()` không phải SQL sanitizer; HTML-encode một URL không chứng minh server được phép kết nối tới đích đó.

### 9.1. Sửa ví dụ SQL bằng PreparedStatement

~~~java
final class UserRepository {
    void findByNameSafely(
            java.sql.Connection connection,
            String name) throws java.sql.SQLException {

        String sql = "SELECT id FROM users WHERE name = ?";

        try (java.sql.PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, name);

            try (java.sql.ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    // Đọc kết quả.
                }
            }
        }
    }
}
~~~

Ở đây, `name` được truyền như **giá trị tham số** và không ghép trực tiếp vào cú pháp SQL. Việc này bảo vệ vị trí giá trị của ví dụ, nhưng **không** thay cho authorization, validation nghiệp vụ hay cách xử lý tên bảng/cột động.

Sau khi sửa, triage cần xác minh call chain thực tế đi tới **`findByNameSafely`**, không còn đường gọi tới phiên bản nối chuỗi ở nơi khác.

## 10. Ví dụ nullness: lần theo return và hợp đồng thư viện

Xét:

~~~java
interface CustomerDirectory {
    String findDisplayName(long customerId);
}

static int displayNameLength(
        CustomerDirectory directory, long customerId) {

    String name = directory.findDisplayName(customerId);
    return name.length();
}
~~~

Một finding kiểu `possible-null-dereference` thường có:

~~~text
Call: directory.findDisplayName(customerId)
Return abstract value: MAYBE_NULL
Assignment: name = return value
Unsafe use: name.length()
~~~

Khi đọc:

1. **Giá trị trả về từ đâu?** Một implementation cụ thể hay một interface không resolve?
2. **Có hợp đồng nullness không?** Có annotation `@Nullable`, tài liệu trả null khi không tìm thấy, hoặc summary của công cụ?
3. **Có guard sau phép gán không?** Nếu có, guard có chạy trên mọi đường trước `length()` không?
4. **Có lời gọi/mutation nào khiến thông tin nullness thay đổi không?**
5. **Cần xác minh thế nào?** Nếu API cho phép null, sửa caller; nếu API bảo đảm nonnull theo hợp đồng đã kiểm chứng, điều chỉnh model/scanner.

Một bản sửa minh họa:

~~~java
static int displayNameLength(
        CustomerDirectory directory, long customerId) {

    String name = directory.findDisplayName(customerId);
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

Giá trị `0` khi không tìm thấy chỉ là **quyết định nghiệp vụ minh họa**, không bắt buộc cho mọi API. Có thể chọn ném exception hoặc trả kiểu `Optional` theo hợp đồng sản phẩm.

### 10.1. Chữ ký `String` không chứng minh nonnull

Java reference type cho phép `null` trừ khi có quy ước/kiểm tra bổ sung. Với SDK không có implementation quan sát được, analyzer có thể dùng `MAYBE_NULL` để **không bỏ mất khả năng lỗi**, dẫn tới cảnh báo cần review.

Một annotation không tự chứng minh library thực sự tuân thủ hợp đồng, và một lời gọi `@NonNull` cũng không tự thêm runtime check nếu không có cơ chế cụ thể.

## 11. Ví dụ resource leak: đường thoát và exceptional path

Đọc resource finding khác taint: thay vì source-to-sink của chuỗi dữ liệu, ta theo **trạng thái tài nguyên qua các lệnh**.

~~~java
static int firstByte(
        java.nio.file.Path path,
        boolean skip) throws java.io.IOException {

    java.io.InputStream stream =
            java.nio.file.Files.newInputStream(path);

    if (skip) {
        return -1; // Đường thoát sớm: chưa close
    }

    int result = stream.read();
    stream.close();
    return result;
}
~~~

Một công cụ resource analysis có thể hiển thị:

~~~text
1. Files.newInputStream(path)  -> resource acquired
2. stream assigned             -> state OPEN
3. if (skip) true              -> early return
4. method exits                -> close not observed
~~~

Đường có `skip=true` dẫn đến thoát sớm khi stream còn mở. Ngoài ra, nếu `stream.read()` ném `IOException`, lệnh `stream.close()` phía sau **không chạy**, tạo một đường ngoại lệ chưa cleanup.

### 11.1. Sửa bằng try-with-resources

~~~java
static int firstByteSafely(
        java.nio.file.Path path,
        boolean skip) throws java.io.IOException {

    try (java.io.InputStream stream =
                 java.nio.file.Files.newInputStream(path)) {

        if (skip) {
            return -1;
        }
        return stream.read();
    }
}
~~~

`try-with-resources` thực hiện đóng resource theo ngữ nghĩa Java khi rời khối, kể cả đường `return` và exception, với điều kiện phần mở resource đã thành công. Khi review, vẫn cần xem **hợp đồng ownership của API**: không phải mọi tham chiếu `InputStream` đều do caller sở hữu.

### 11.2. Tại sao vị trí cảnh báo có thể nằm ở `return`?

Với resource leak, vị trí mở resource là **nguồn nghĩa vụ đóng**, trong khi `return` hoặc exceptional exit có thể là **điểm vi phạm**. Vì vậy primary location có thể là `return`, còn related location là `newInputStream`; cần hiểu cả hai mới sửa đúng.

## 12. Kiểm tra heap, alias và side effect trên trace

Một số cảnh báo không thể giải thích chỉ bằng local variables.

~~~java
final class Holder {
    String value;
}

static void save(Holder holder, String requestValue) {
    holder.value = requestValue;
}

static void consume(Holder holder) {
    useSensitiveValue(holder.value);
}
~~~

Nếu caller truyền cùng `holder` cho `save` và `consume`, có thể có đường dữ liệu từ `requestValue` tới `useSensitiveValue` qua field `value`.

Nhưng cần xác định:

- Hai tham chiếu có **chắc chắn là cùng object** không?
- Có lời gọi nào ghi đè `holder.value` trước `consume` không?
- Có thread khác hoặc callback có thể thay đổi field không?
- Có summary thư viện mô hình đúng getter/setter hoặc collection không?

### 12.1. Trường hợp hai biến là alias

~~~java
Holder a = new Holder();
Holder b = a;

save(a, requestValue);
consume(b);
~~~

Vì `a == b`, ta có đường data-flow qua field. Nếu công cụ không nhận biết alias, có thể bỏ sót.

Ngược lại:

~~~java
Holder a = new Holder();
Holder b = new Holder();

save(a, requestValue);
consume(b);
~~~

Với hai object được tạo riêng như trên và không có hành vi khác tạo alias, **không có** đường field-flow từ `a` sang `b` theo đoạn mã này. Một may-analysis heap quá rộng vẫn có thể giữ khả năng alias và phát cảnh báo giả.

### 12.2. Tác dụng phụ qua lời gọi opaque

~~~java
if (holder.value != null) {
    externalMutator(holder);
    return holder.value.length();
}
~~~

Nếu `externalMutator` có thể đặt `holder.value = null`, null guard ở trước **không đủ** bảo vệ lần dereference sau. Một trace an toàn cần xét summary về heap mutation và tình trạng call graph.

**Đừng tự coi phương thức `void` là không làm gì.** Callee có thể sửa object, gọi callback hoặc ném ngoại lệ.

## 13. Nhận diện false positive, false negative và “chưa đủ thông tin”

Một finding không nhất thiết chỉ có hai trạng thái “đúng” và “sai” ngay lần review đầu tiên.

| Phân loại | Dấu hiệu | Ví dụ |
| --- | --- | --- |
| **True positive có căn cứ** | Có đường khả thi/contract rõ và thuộc tính bị vi phạm | Một request input thực tới SQL nối chuỗi |
| **False positive** | Đường cảnh báo mâu thuẫn guard hoặc kết hợp trạng thái không thể đồng thời | `x>10` và `x<0` cần đúng trên cùng đường |
| **Chưa đủ thông tin** | Thiếu classpath, external model, đầu vào hoặc path condition | SDK chỉ có interface; không rõ nullable |
| **False negative tiềm ẩn** | Rule bỏ qua call target/flow hoặc mã ngoài phạm vi | Worker module không được scan |

**False negative** thường khó phát hiện từ một finding đơn lẻ vì nó là **lỗi đáng lẽ phải được báo nhưng không xuất hiện**. Cần kiểm tra phạm vi scanner, mô hình thư viện, test và những đường không được phân tích.

### 13.1. Lập luận đúng về xấp xỉ

- **Over-approximation:** có thể thêm đường không khả thi. Cảnh báo từ một đường “may reach sink” cần kiểm tra thực tế.
- **Under-approximation:** có thể tìm một witness thật nhưng chưa khám phá toàn bộ. Không tìm thấy lỗi chưa chứng minh không có lỗi.
- **Mô hình thiếu:** có thể vừa thêm đường giả vừa bỏ đường thật. Không thể gắn nhãn sound chỉ vì công cụ đã chạy thành công.

### 13.2. Không kết luận false positive chỉ vì khó tái hiện

Một đường tấn công có thể cần trạng thái database, quyền người dùng, cấu hình, race condition hoặc chuỗi lời gọi hiếm. Nếu chưa có test tái hiện, nên ghi **chưa xác minh**, không tự khẳng định cảnh báo sai.

Tương tự, đừng tự kết luận true positive từ mỗi cạnh trace nếu analyzer chưa chứng minh điều kiện đường đi khả thi.

## 14. Phân biệt thứ tự lời gọi và những sự kiện bất đồng bộ

Với chương trình đa luồng hoặc message-driven, đường dữ liệu không luôn là chuỗi lời gọi lồng nhau.

~~~java
static void accept(String input, java.util.Queue<String> queue) {
    queue.add(input);
}

static void consume(java.util.Queue<String> queue) {
    String value = queue.poll();
    if (value != null) {
        useSensitiveValue(value);
    }
}
~~~

Nếu cùng queue được sử dụng và dữ liệu không bị thay đổi, có thể có data-flow từ `accept` tới `consume`. Nhưng **`consume` không nhất thiết được gọi trực tiếp bởi `accept`**. Dữ liệu đi qua trạng thái queue, có thể ở thời điểm và call stack khác.

Trong hệ thống thực, data flow có thể đi qua Kafka, JMS, HTTP, database, cache hoặc serialization. Analyzer cần mô hình các ranh giới ấy để nối đường; nếu không, trace có thể đứt hoặc báo thiếu ngữ cảnh.

### 14.1. Thời điểm và khả năng xảy ra

Một vết `publish → consume` là khả dĩ chỉ khi message thực sự được phát, subscriber nhận được, điều kiện filter cho qua và trạng thái phù hợp. Trên cùng một sơ đồ call/data flow, **thứ tự thời gian thực** có thể khác thứ tự hiển thị. Không coi các bước do engine tổng hợp thành một execution trace runtime chắc chắn.

## 15. Kiểm tra location trong source và bytecode

Khi scanner báo một vị trí:

~~~text
module: worker
class: com.example.batch.ReportJob
method: execute(...)
file: ReportJob.java
line: 47
column: 13
~~~

hãy đối chiếu:

1. **Module** có thực sự thuộc artifact production/test đang kiểm tra không?
2. **Class và method signature** có đúng overload, generic bridge hoặc implementation không?
3. **File và line** có thuộc commit đã scan không, hay source trên máy khác artifact cũ?
4. **Lệnh bytecode** có tương ứng với biểu thức được báo không?
5. **Generated source** hoặc template mapping có làm dòng được tô đỏ khác nơi cần sửa không?
6. **Điểm được tô** là source, propagated value, call site hay sink?

Một warning ở `Line 47` không chứng minh **chính dòng 47** chứa toàn bộ lỗi. Ví dụ, lỗi có thể bắt nguồn từ annotation sai ở declaration, đi qua 4 phương thức rồi bộc lộ ở sink.

### 15.1. Báo cáo SARIF hoặc UI khác nhau về cách nhóm vị trí

Một số engine xuất kết quả theo cấu trúc **location chính**, **related locations**, **code flows**, **thread flows** hoặc các trường tương tự. Các UI có thể:

- Hiển thị một dòng duy nhất trước, rồi mở rộng đường đi khi người dùng chọn.
- Gộp nhiều bước lặp trên cùng một symbol.
- Ẩn bước trong thư viện vì nguồn không có sẵn.
- Chỉ gắn location lên biểu thức cha chứ không phải token chính xác.

**Đọc ý nghĩa của từng bước**, không chỉ thứ tự đánh số, và kiểm tra tài liệu của exporter nếu muốn khẳng định sematic một trường cụ thể.

## 16. Quy trình triage một finding từ đầu đến cuối

Một quy trình có thể áp dụng trong code review:

### Bước 1 — Khóa phạm vi và phiên bản

Ghi commit, module, JDK, dependency version, source set, rule profile, trạng thái scan và artifact `.java`/`.class` đã được phân tích. Nếu không đúng phiên bản, mọi suy luận về line và call chain dễ sai.

### Bước 2 — Xác định thuộc tính và vị trí chính

Cảnh báo là SQL injection, nullness, resource leak, path traversal hay một rule style? Primary location là sink/unsafe use hay đường thoát? Định nghĩa **thế nào là lỗi** cho rule ấy.

### Bước 3 — Xác định nguồn nghĩa vụ hoặc source

Với taint: input xuất phát ở đâu? Với nullness: tham chiếu có thể null từ lời gọi nào? Với resource: tài nguyên được mở ở đâu, ai có trách nhiệm đóng?

### Bước 4 — Lần từng cạnh trong trace

Với mỗi bước, xác minh:

~~~text
current value
  -> assignment/call/field/return/transform
  -> next value
~~~

Nếu có call, đọc cả caller lẫn callee. Nếu qua field, kiểm tra alias và mutation. Nếu gặp `UNKNOWN`, ghi phần thiếu chứng cứ.

### Bước 5 — Dựng điều kiện đường đi

Xem các `if`, `switch`, loop guard, exception, early return và invariant. Tự hỏi điều kiện có thể đồng thời đúng không, có điểm hợp làm mất quan hệ không.

### Bước 6 — Hiểu sanitizer hoặc guard

Có phải phép bảo vệ **đúng cho sink**? `trim()` không phải SQL sanitizer, null guard không đồng nghĩa làm sạch HTML, và HTML encoding không ngăn SSRF ở backend.

### Bước 7 — Xác nhận bằng chứng

Nếu có thể, viết test tái hiện **trong môi trường cô lập, không gây tác động ngoài ý muốn**. Dùng đầu vào phù hợp contract và quan sát exception/kết quả tại đúng vị trí. Nếu thiếu context, ghi rõ tình trạng chưa thể kết luận.

### Bước 8 — Sửa nguyên nhân rồi quét lại

Thay SQL nối chuỗi bằng `PreparedStatement`, xử lý nullable contract, đóng resource bằng `try-with-resources` hoặc sửa luồng dữ liệu. Chạy lại rule ở **đúng phạm vi** và kiểm tra finding biến mất vì code đã sửa, **không phải vì rule bị tắt hoặc module bị loại**.

### Bước 9 — Lưu kết quả review

Ghi phân loại, bằng chứng đường đi, điều kiện còn thiếu, commit fix, test bổ sung và lý do nếu suppression. Một finding chưa xác minh không nên bị “đóng” như false positive chỉ để giảm số warning.

## 17. Mẫu ghi chú xác minh đường đi

~~~text
Finding:
  rule: possible-sql-injection
  primary: UserRepository.findByName -> Statement.executeQuery
  module/source set: api/main
  analyzed revision: <verified commit>

Source:
  HttpAdapter.handle(requestName) is modeled as HTTP input

Call chain:
  HttpAdapter.handle
  -> SearchService.searchByName
  -> UserRepository.findByName

Propagation:
  requestName -> supplied -> rawName
  -> rawName.trim() -> normalized -> name
  -> SQL concatenation -> executeQuery

Path conditions:
  no guard observed that prevents data reaching sink
  further application authorization/preconditions: verify separately

Models/assumptions:
  framework source model enabled?
  String.trim() not treated as SQL sanitizer
  method resolution matches runtime?

Classification:
  possible/confirmed/false-positive/needs-investigation

Evidence:
  code, contract, test/witness if available

Fix:
  PreparedStatement value parameterization

Validation:
  regression test + same scanner scope and rule profile
~~~

Đây là **mẫu báo cáo minh họa**, không phải định dạng bắt buộc của một công cụ. Dòng có dấu hỏi hoặc `<verified commit>` là **mục cần điền bằng bằng chứng**, không phải sự thật đã được kiểm tra.

### 17.1. Thế nào là một ghi chú tốt?

Một đồng nghiệp khác phải trả lời được:

- **Lỗi nằm ở thao tác gì?**
- **Dữ liệu hoặc trạng thái nguy hiểm đến từ đâu?**
- **Những lần truyền qua phương thức/heap nào quan trọng?**
- **Điều kiện nào cần đúng để xảy ra?**
- **Chứng cứ nào cho biết có lỗi thật, hay còn chỉ là nguy cơ?**
- **Bản sửa ngăn chặn điều gì và đã được kiểm chứng ra sao?**

Nếu ghi chú chỉ nói “scanner báo high”, người sửa vẫn chưa hiểu được đường dẫn nguyên nhân.

## 18. IDE, build và CI: vì sao cùng mã nhưng trace khác?

Một finding có thể xuất hiện ở IDE nhưng không ở CI hoặc ngược lại do:

| Nguyên nhân | Hệ quả |
| --- | --- |
| **Khác commit hoặc file chưa lưu** | Source line và dữ liệu luồng khác nhau |
| **Khác classpath/implementation** | Call graph chọn đích khác hoặc thiếu callee |
| **Khác source set/module** | Một đường gọi không thuộc phạm vi scan |
| **Khác JDK/compiler/bytecode** | IR và thông tin line mapping khác |
| **Khác rule profile** | Một engine không chạy loại kiểm tra đó |
| **Khác external model** | Source/taint/sanitizer/nullness khác nhau |
| **Khác scan budget** | Bounded exploration dừng ở những đường khác |
| **Baseline/suppression/filter** | Finding có thể bị ẩn dù rule vẫn phát hiện |
| **Incremental hoặc diff-only reporting** | Có thể chỉ hiển thị finding mới |
| **Job partial/timeout/skip** | “Không thấy finding” không phải một scan đầy đủ |

**Đọc trace phải gắn với chính lần phân tích tạo ra nó.** Không dùng source ở HEAD mới nhất để giải thích chắc chắn cho artifact đã build từ commit cũ.

### 18.1. Khi nào kết luận “0 finding” đáng tin?

Chỉ khi biết:

1. Scanner đã hoàn thành theo trạng thái cần thiết, không bị skip/timeout.
2. Module, source set, bytecode và entry point liên quan thực sự được phân tích.
3. Call graph và thư viện có mô hình phù hợp với rule đang xét.
4. Rule đã bật, không bị suppression/baseline che hoặc chỉ hiển thị thay đổi.
5. Những giả định về ngữ nghĩa Java và môi trường tương ứng phạm vi mong muốn.

Ngay cả khi đủ các điều kiện trên, phát biểu nên là **“không phát hiện vi phạm thuộc tính được kiểm tra trong phạm vi và giả định này”**; không phải tuyên bố toàn ứng dụng không có mọi loại bug.

## 19. Bài tập thực hành có đáp án

### Bài A — Phân biệt call chain và data-flow path

~~~java
static void entry(String input) {
    helper();
}

static void helper() {
    sensitiveOperation("fixed");
}
~~~

**Câu hỏi:** Có call chain từ `entry` tới `sensitiveOperation` không? Có đường dữ liệu từ `input` tới đối số sink theo ví dụ không?

**Đáp án:** Có call chain `entry → helper → sensitiveOperation`. Không có đường dữ liệu từ `input` tới đối số sink trong đoạn mã, vì helper chỉ truyền hằng `"fixed"`. Một cạnh call graph không chứng minh taint propagation.

### Bài B — Truy vết qua return

~~~java
static String identity(String x) {
    return x;
}

static String second(String external) {
    String y = identity(external);
    return y;
}
~~~

**Câu hỏi:** Kể tên các bước luồng dữ liệu từ `external` tới return của `second`.

**Đáp án:** `external` (tham số caller) → đối số ở `identity(external)` → tham số `x` → `return x` → biến `y` nhận kết quả → `return y`. Nếu `external` tainted, return có thể vẫn tainted.

### Bài C — Guard đủ để bỏ qua null dereference không?

~~~java
static int length(String name) {
    if (name == null) return 0;
    return name.length();
}
~~~

**Đáp án:** Guard chặn đường `name==null` trước dereference. Với ngữ nghĩa của đoạn mã này, `name` khác null trên đường tới `length()`. Nếu scanner vẫn báo, phải kiểm tra trace, CFG, source version và khả năng lọc điều kiện; không tự cho rằng code lỗi.

### Bài D — Null guard khác sanitizer

~~~java
static void query(java.sql.Statement stmt, String name)
        throws java.sql.SQLException {
    if (name == null) return;
    stmt.executeQuery(
            "SELECT id FROM users WHERE name = '" + name + "'");
}
~~~

**Câu hỏi:** Vì sao cảnh báo SQL injection vẫn hợp lý?

**Đáp án:** Guard chỉ loại `null`. Nó không ngăn `name` làm thay đổi cú pháp SQL khi nối chuỗi. Sửa bằng `PreparedStatement` với tham số giá trị; validation/nullness vẫn là một việc riêng.

### Bài E — Đường thoát sớm của tài nguyên

~~~java
static void save(java.nio.file.Path path, boolean skip)
        throws java.io.IOException {
    java.io.OutputStream out =
            java.nio.file.Files.newOutputStream(path);
    if (skip) return;
    out.write(42);
    out.close();
}
~~~

**Câu hỏi:** Primary/related locations có thể là những lệnh nào? Có thêm đường leak nào không?

**Đáp án:** `newOutputStream` là nơi tạo nghĩa vụ đóng; `return` là đường thoát sớm chưa đóng. Ngoài ra, nếu `write` ném `IOException`, `close` không chạy. Dùng `try-with-resources` để xử lý các đường thoát theo ngữ nghĩa Java.

### Bài F — Aliasing của object

~~~java
Holder a = new Holder();
Holder b = a;
a.value = requestValue;
useSensitiveValue(b.value);
~~~

**Câu hỏi:** Data-flow có chảy từ `requestValue` đến sink không? Vì sao?

**Đáp án:** Có thể chảy, vì `a` và `b` cùng trỏ một `Holder`. Phép ghi `a.value` thay đổi chính field mà `b.value` đọc. Trace có thể biểu diễn một bước `heap write` và `heap read`.

### Bài G — Điều kiện đường bất khả thi

~~~java
static void branch(int x) {
    if (x > 10) {
        if (x < 0) {
            dangerousOperation();
        }
    }
}
~~~

**Câu hỏi:** Một trace tới `dangerousOperation` có khả thi không?

**Đáp án:** Không, vì `x>10 ∧ x<0` là mâu thuẫn đối với `int` Java. Một finding dựa duy nhất trên đường đó có thể là false positive; cần xác minh không có đường/call target khác được analyzer muốn diễn đạt.

### Bài H — Không có source SDK

Một cảnh báo nullness có trace:

~~~text
call PartnerSdk.lookup(id)
  -> return MAYBE_NULL
  -> name.length()
~~~

**Câu hỏi:** Có thể kết luận SDK thật sự trả null không? Hướng kiểm tra là gì?

**Đáp án:** Chưa chắc. `MAYBE_NULL` có thể là fallback do thiếu model hoặc là contract thực. Cần kiểm tra JAR bytecode, API doc, annotation, version và trường hợp “không tìm thấy”. Nếu chưa có chứng cứ, phân loại **needs investigation** hoặc sửa caller bằng guard nếu phù hợp, không tùy tiện suppress.

### Bài I — Hai báo cáo từ IDE và CI

IDE hiện cảnh báo SQL injection nhưng CI báo 0 finding. CI chỉ quét module `api`, code sink thuộc `batch-worker`.

**Câu hỏi:** Có mâu thuẫn không? Cần làm gì?

**Đáp án:** Không nhất thiết. CI có thể **không quét module chứa sink**, nên không thể suy ra nguy cơ đã biến mất. Cần đối chiếu commit, module/source set, call graph, rule profile và log phân tích; sau đó bổ sung phạm vi và chạy lại.

### Bài J — Thực hành đọc trace tổng hợp

Cho chuỗi:

~~~text
1. HttpController.requestParameter -> data TAINTED
2. Service.format(value)           -> return still TAINTED
3. Repository.buildSql(result)     -> concatenated SQL
4. executeQuery(sql)               -> sink
Path guard: value != null
External formatter implementation: unavailable
~~~

**Câu hỏi:** Phát biểu nào đúng hơn?

A. Guard `value != null` đã loại SQL injection.

B. Formatter có thể được coi là sanitizer vì tên hàm.

C. Có **đường taint tiềm năng** tới SQL sink; cần kiểm tra formatter contract, tính khả thi và đổi SQL sang tham số hóa.

D. Scanner chắc chắn đã quan sát một lần tấn công.

**Đáp án:** **C**. Guard null không phải SQL sanitizer, tên formatter không chứng minh làm sạch, và một static trace không phải log tấn công đã xảy ra.

## 20. Ghi nhớ

- **Đọc một finding theo ba lớp:** chuỗi **call**, đường **data flow** và điều kiện **control flow**. Không coi một cạnh call graph là bằng chứng dữ liệu đã tới sink.
- **Primary location** thường chỉ điểm lỗi hoặc điểm cần sửa; **related locations** bổ sung source, assignment, parameter, return, heap, guard và các mắt xích khác.
- Với Java liên phương thức, kiểm tra **receiver, overload, argument–parameter binding, return và side effect**. Alias, collection, dynamic dispatch, reflection và code ngoài JVM có thể làm trace phức tạp hoặc thiếu đoạn.
- **Path feasibility** là câu hỏi riêng. Một trace trong over-approximation có thể chứa đường giả; một witness tái hiện được có giá trị mạnh hơn. `UNKNOWN` hoặc thiếu implementation không đồng nghĩa đường bất khả thi.
- **Sanitizer và guard phải đúng sink.** Null guard không làm SQL an toàn; `trim()` không phải SQL sanitizer; `PreparedStatement` tham số hóa giá trị trong ví dụ SQL.
- Với **nullness, resource, taint**, hãy nhìn cả đường bình thường và đường ngoại lệ, gồm early return, `finally` và ownership.
- Khi xác minh qua **IDE, build và CI**, luôn đối chiếu commit, module, source set, bytecode/classpath, rule profile, suppression và trạng thái job. **0 finding không chứng minh toàn bộ hệ thống an toàn**.
- Một báo cáo triage tốt cần **bằng chứng đường đi, điều kiện áp dụng, phần chưa biết, sửa đúng gốc và kết quả kiểm chứng sau sửa**, không chỉ mức severity.
