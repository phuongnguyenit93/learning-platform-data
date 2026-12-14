# Điểm nguồn, điểm sử dụng nhạy cảm và đường truyền dữ liệu

Trong chương **Dữ liệu không tin cậy** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, ba khái niệm quan trọng là **điểm nguồn** (*source*), **điểm sử dụng nhạy cảm** (*sink*) và **đường truyền dữ liệu** (*data-flow path*). Chúng giúp trả lời: dữ liệu từ bên ngoài ứng dụng đã đi qua những biến, lời gọi và đối tượng nào trước khi được dùng ở một thao tác có thể gây rủi ro?

Một giá trị từ HTTP request không mặc nhiên độc hại; một lời gọi tới database cũng không mặc nhiên có lỗ hổng. Vấn đề phát sinh khi dữ liệu mà bên không tin cậy có thể điều khiển ảnh hưởng đến **vị trí nhạy cảm theo một ngữ nghĩa không được kiểm soát đúng**: chẳng hạn văn bản cú pháp SQL, HTML do trình duyệt diễn giải, đường dẫn file, địa chỉ mạng hoặc lệnh hệ điều hành.

Bài học kết hợp kiến thức luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phân tích Java source/bytecode, call graph, points-to, phát hiện nguy cơ bảo mật và đọc cảnh báo. Trọng tâm là **truy vết được chứng cứ source-to-sink** và đánh giá ranh giới giữa *đường có thể xảy ra theo mô hình*, *lỗi đã xác minh* và *false positive*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **source**, **sink**, thao tác truyền taint (*propagator*) và biện pháp xử lý theo ngữ cảnh (*sanitizer/validator/barrier*).
2. Phân biệt **dữ liệu không tin cậy** với **dữ liệu chắc chắn nguy hiểm**, và **dữ liệu chạm một API** với **dữ liệu làm thay đổi hành vi nhạy cảm**.
3. Truy vết đường dữ liệu qua gán biến, phép nối chuỗi, phương thức, return, field, mảng và đối tượng dùng chung.
4. Diễn giải **may-taint**, điểm hợp nhất CFG, fixpoint, và vì sao một đường trừu tượng có thể là false positive.
5. Nhận biết biện pháp kiểm soát phù hợp cho SQL, HTML, đường dẫn, URL và chương trình hệ điều hành.
6. Đọc một cảnh báo từ nguồn đến sink, kiểm tra ngữ cảnh dữ liệu, kiểu API, call graph và khả năng thực thi.
7. Hiểu vì sao thiếu mô hình nguồn/đích, alias, thư viện hoặc reflection có thể gây false negative.
8. Thiết kế kiểm thử hồi quy và cấu hình chạy phân tích Java trong IDE, build và CI.

## 2. Source: dữ liệu bắt đầu được theo dõi từ đâu?

**Source** là điểm mà bộ phân tích gắn nhãn cho dữ liệu có nguồn gốc hoặc thuộc tính cần theo dõi. Với phân tích dữ liệu không tin cậy, source thường nằm ở một **ranh giới tin cậy**: dữ liệu từ người dùng, đối tác hoặc môi trường bên ngoài đi vào phần mã đang được phân tích.

| Nguồn ứng viên | API/hoàn cảnh minh họa | Câu hỏi cần xác minh |
|---|---|---|
| HTTP request | Query parameter, form body, header, path variable | Client có thể điều khiển giá trị không? |
| Đầu vào dòng lệnh | `main(String[] args)`, standard input | Ai có quyền đặt giá trị? |
| File bên ngoài | `Files.readString(path)` | File do ứng dụng hay bên ngoài kiểm soát? |
| Biến môi trường | `System.getenv(...)` | Môi trường triển khai có là thành phần tin cậy không? |
| Message queue | Consumer nhận payload | Producer có nằm ngoài trust boundary không? |
| Cơ sở dữ liệu | Record do user nhập trước đó | Giá trị còn nguồn gốc không tin cậy không? |
| RPC/HTTP client | Response từ dịch vụ khác | Đối tác có bảo đảm ngữ nghĩa và nội dung không? |
| Callback/public API | Tham số do caller truyền | Caller có thể nằm ngoài phạm vi tin cậy không? |

Không phải mọi giá trị từ `System.getenv` hay database đều cần gắn cùng nhãn taint. **Threat model** quyết định nguồn nào đáng tin hoặc không tin cho từng tính chất. Ngược lại, **được lưu trong database** cũng không có nghĩa dữ liệu đã được kiểm tra an toàn cho mọi cách sử dụng về sau.

### 2.1. Source là ngữ nghĩa, không phải tên biến

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;

final class InputExample {
    static String readExternalLine() throws IOException {
        BufferedReader reader =
            new BufferedReader(new InputStreamReader(System.in));
        return reader.readLine();
    }
}
~~~

Nếu người cung cấp input bị coi là không tin cậy, **giá trị trả về của `reader.readLine()`** là source. Biến tên `safe`, `raw` hay `userInput` không tự quyết định trạng thái taint; analyzer cần biết API, caller, annotation hoặc cấu hình nhận diện nguồn.

**Tainted** thường có nghĩa “dữ liệu có thể chịu ảnh hưởng của một nguồn được theo dõi”, **không** có nghĩa mỗi lần chạy đều chứa payload tấn công.

## 3. Sink: điểm sử dụng nhạy cảm là gì?

**Sink** là vị trí dùng dữ liệu có thể dẫn đến hậu quả an ninh hoặc tính toàn vẹn nếu dữ liệu không được kiểm soát đúng cách. Một sink phải được định nghĩa bằng **API chính xác, tham số nhạy cảm và ngữ cảnh diễn giải**, không chỉ bằng tên phương thức.

| Nhóm nguy cơ | Sink minh họa | Điều nguy hiểm khi không kiểm soát |
|---|---|---|
| SQL injection | Văn bản SQL của `Statement.executeQuery(String)` | Input thay đổi cú pháp/lệnh truy vấn |
| Command injection | Lệnh được shell hoặc process API diễn giải | Input ảnh hưởng chương trình/argument ngoài dự kiến |
| Path traversal | Đường dẫn cho `Files.readString`/`Files.write` | Input lựa chọn file ngoài vùng được phép |
| HTML injection/XSS | Nội dung đưa vào HTML/JS response | Trình duyệt diễn giải nội dung thành markup/script |
| SSRF | URL/đích mạng của HTTP client phía server | Input buộc server gọi tới đích không được phép |
| Unsafe deserialization | Giải mã đối tượng từ dữ liệu không tin cậy | API deserialization kích hoạt hành vi ngoài mong muốn |
| Log/header misuse | Thông tin đưa vào log, redirect hoặc header | Mất tính toàn vẹn log, rò rỉ hoặc điều hướng sai tùy context |

Một thao tác như `ps.setString(1, userName)` trên `PreparedStatement` **khác** với phép nối `userName` vào văn bản SQL rồi truyền tới `Statement.executeQuery(String)`. Dữ liệu có thể vẫn không tin cậy, nhưng đã được bind dưới dạng **giá trị**, không được diễn giải thành cú pháp SQL theo trường hợp parameterization đúng.

### 3.1. Vì sao phải phân giải đúng API?

~~~java
String sql = buildSql(name);
statement.executeQuery(sql);
~~~

Một tool cần xác định:

- `statement` có thật thuộc kiểu JDBC `java.sql.Statement` hay không?
- Lời gọi được phân giải tới overload và symbol nào?
- Đối số `sql` có chứa input trong **phần cấu trúc SQL** hay không?
- Lệnh đó có thể thực thi trên đường có source taint không?

Tìm kiếm văn bản `executeQuery` trong file Java mà không có thông tin kiểu/ký hiệu **không đủ** cho một rule đáng tin.

## 4. Propagator, sanitizer và validator khác nhau

Ngoài source/sink, cần phân biệt:

- **Propagator:** thao tác truyền thuộc tính từ giá trị này sang giá trị khác. Ví dụ: gán biến, nối chuỗi, `trim()`, return, ghi rồi đọc field.
- **Sanitizer/barrier:** biện pháp làm dữ liệu không còn gây nguy cơ theo **một sink context xác định**. Ví dụ parameter binding dành cho **giá trị SQL**, không phải “làm sạch dữ liệu khỏi mọi nguy cơ”.
- **Validator:** kiểm tra dữ liệu có thuộc miền được phép không. Ví dụ ID chỉ cho phép một bộ ký tự và độ dài xác định; giá trị của validation còn phụ thuộc nơi sử dụng.
- **Sink:** nơi sử dụng nhạy cảm, cần đánh giá dữ liệu đầu vào của thao tác đó.

~~~java
String normalized = raw.trim();
~~~

`trim()` chỉ loại khoảng trắng đầu/cuối; nó **không mặc nhiên** phòng chống SQL injection, XSS, SSRF hay path traversal.

Một validation đơn giản:

~~~java
static boolean isAllowedIdentifier(String id) {
    return id != null && id.matches("[A-Za-z0-9_-]{1,32}");
}
~~~

có thể phù hợp với một **định danh nghiệp vụ** khi bộ ký tự trên là đặc tả đầu vào; nó không biến mọi đầu vào thành an toàn cho mọi sink. Một analyzer cần hiểu nhánh nào đã kiểm tra thành công và dữ liệu nào thực sự được dùng về sau.

## 5. Đường truyền dữ liệu: không phải chỉ là call graph

Một **data-flow path** diễn tả cách giá trị hoặc thuộc tính như taint có thể lan qua chương trình:

~~~text
Source:
    request parameter
      |
      v
Controller actual argument
      |
      v
Service formal parameter
      |
      v
String transformation
      |
      v
Repository formal parameter
      |
      v
SQL concatenation
      |
      v
Sink: JDBC executeQuery(String)
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    A["SOURCE: HTTP request name"] --> B["Controller.handle(actual)"]
    B --> C["Service.search(formal)"]
    C --> D["trim / transform"]
    D --> E["Repository.find(formal)"]
    E --> F["SQL text concatenation"]
    F --> G["SINK: Statement.executeQuery(sql)"]
~~~

Các loại đồ thị liên quan:

| Biểu diễn | Thông tin chính | Không tự cho biết |
|---|---|---|
| **CFG** | Câu lệnh/nhánh nào có thể đến câu lệnh nào | Giá trị cụ thể nào truyền qua từng đối số |
| **Call graph** | Caller có thể gọi callee nào | Taint có đi từ argument tới return/field hay không |
| **Data-flow graph** | Gán/return/field/parameter truyền giá trị ra sao | Tất cả cạnh có cùng nằm trên một đường chạy khả thi không |
| **Source-to-sink trace** | Chuỗi quan hệ dữ liệu từ source tới sink | Nếu là xấp xỉ may-flow, chưa chắc có khai thác thực |

**Có đường gọi từ Controller tới Repository không chứng minh request parameter được đưa vào đúng tham số SQL.** Phải xác minh các cạnh **actual-to-formal, return-to-caller, field store/load** hoặc phép biến đổi có liên quan.

## 6. Ví dụ thực tế: controller → service → repository

Giả sử `userProvidedName` được caller đưa vào từ HTTP request. Đoạn Java sau dùng JDBC tiêu chuẩn, không cần framework web cho phần minh họa:

~~~java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class UserRepository {
    void searchUnsafe(Connection db, String name)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement st = db.createStatement();
             ResultSet result = st.executeQuery(sql)) {
            while (result.next()) {
                System.out.println(result.getLong(1));
            }
        }
    }
}

final class UserService {
    private final UserRepository repository = new UserRepository();

    void search(Connection db, String rawName)
            throws SQLException {
        if (rawName == null) {
            return;
        }
        String trimmed = rawName.trim();
        repository.searchUnsafe(db, trimmed);
    }
}

final class UserController {
    private final UserService service = new UserService();

    void handle(Connection db, String userProvidedName)
            throws SQLException {
        // Giả định caller lấy chuỗi từ request bên ngoài.
        service.search(db, userProvidedName);
    }
}
~~~

### 6.1. Truy vết từng mắt xích

| Chặng | Thông tin cần theo dõi |
|---|---|
| `userProvidedName` tại caller | Taint source nếu được nhận diện là input không tin cậy |
| `service.search(db, userProvidedName)` | Actual thứ hai sang formal `rawName` |
| `if (rawName == null) return` | Loại đường null; **không** khử taint |
| `trimmed = rawName.trim()` | Kết quả chịu ảnh hưởng từ `rawName` |
| `repository.searchUnsafe(db, trimmed)` | Actual `trimmed` sang formal `name` |
| `"...'" + name + "'"` | Input đi vào văn bản cấu trúc SQL |
| `st.executeQuery(sql)` | Sink nhận chuỗi SQL có thể bị input chi phối |

**Không thể xác nhận source chỉ dựa vào tên `userProvidedName`.** Bộ phân tích cần xem caller thật hoặc hợp đồng framework để biết nguồn gốc. Ví dụ cho thấy một **đường nếu dữ liệu đầu vào đúng là không tin cậy**.

### 6.2. Cách xử lý phù hợp bằng parameter binding

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeRepository {
    void search(Connection db, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);

            try (ResultSet result = ps.executeQuery()) {
                while (result.next()) {
                    System.out.println(result.getLong(1));
                }
            }
        }
    }
}
~~~

Với SQL cố định trên, `name` được bind như **giá trị dữ liệu** qua `setString`. Nó vẫn có nguồn không tin cậy, nhưng **không bị nối vào cú pháp câu SQL**.

Không nên kết luận “taint biến mất khỏi database”; đúng hơn là **nguy cơ thay đổi cú pháp SQL tại vị trí giá trị này được giảm bằng cơ chế parameterization**. Placeholder `?` không dùng trực tiếp để thay tên bảng/cột. Nếu muốn chọn định danh SQL động, cần **allowlist** chọn giữa những định danh đã cố định/kiểm soát.

## 7. Miền trừu tượng taint và may-analysis

Một bộ phân tích có thể dùng miền mô tả khả năng:

| Phần tử | Ý nghĩa trong mô hình minh họa |
|---|---|
| `BOTTOM` | Không có trạng thái khả thi được biểu diễn |
| `CLEAN` | Giá trị chắc chắn sạch đối với thuộc tính đang xét |
| `TAINTED` | Giá trị thuộc nhánh có taint được theo dõi |
| `MAYBE_TAINTED` | Kết hợp khả năng sạch và tainted |

Với thứ tự bao hàm khả năng:

\[
CLEAN\sqcup TAINTED = MAYBE\_TAINTED
\]

Ví dụ:

~~~java
String name;
if (useExternal) {
    name = requestName; // TAINTED
} else {
    name = "fixed";     // CLEAN
}
consume(name);
~~~

Sau hai nhánh, khi bộ phân tích không biết `useExternal`, kết quả có thể là `MAYBE_TAINTED`. **Không được tự chọn CLEAN vì có một đường sạch**.

Một số công cụ dùng **một bit may-tainted** hoặc tập nhãn nguồn khác nhau, không phải đúng bốn phần tử trên. Điều quan trọng là **trạng thái taint và thứ tự kết hợp phải được định nghĩa rõ**.

### 7.1. Taint độc lập với nullness

~~~java
String normalized = raw == null ? "" : raw;
~~~

Sau biểu thức, `normalized` có thể chắc chắn khác null. Nhưng nếu `raw` là input không tin cậy, kết quả vẫn chịu ảnh hưởng từ `raw`:

~~~text
normalized.nullness = NON_NULL
normalized.taint    = MAYBE_TAINTED
~~~

Một null guard không trở thành bộ chống SQL injection. Các miền **nullness, taint, interval, resource state** có thể kết hợp nhưng mô tả những tính chất khác nhau.

### 7.2. “Không có nhãn” chưa chắc là CLEAN

Một công cụ có thể không gắn nhãn vì không nhận diện được source, bị cắt phân tích, thiếu dependency hoặc thực sự chứng minh không có luồng. Muốn diễn giải trạng thái là CLEAN đáng tin, cần biết **mặc định của tool, độ bao phủ nguồn và kết quả hoàn tất phân tích**.

## 8. Các quy tắc truyền taint trên Java

| Thao tác | Propagation minh họa | Lưu ý |
|---|---|---|
| `x = y` | `taint(y) → taint(x)` | Flow-sensitive assignment có thể thay trạng thái cũ |
| `x = prefix + y` | Taint của `y` ảnh hưởng `x` | Nối hằng không tự xóa taint |
| `x = y.trim()` | Return thường phụ thuộc `y` | Trim không phải sanitizer SQL/XSS |
| `x = y.substring(...)` | Một phần dữ liệu của `y` đi tới `x` | Cần mô hình các phép chuỗi |
| `x = f(y)` | Theo summary của `f` | Không có summary có thể làm mất hoặc phóng đại flow |
| `obj.field = y` | Taint từ `y` đi vào heap | Cần points-to/alias |
| `x = obj.field` | Taint field truyền sang `x` | Có thể cần field sensitivity |
| `array[i] = y` | Ghi taint vào mảng | Giới hạn phân biệt chỉ số |
| `x = list.get(i)` | Có thể phụ thuộc phần tử collection | Cần summary collection |
| `x = constant` | Không mang explicit taint từ `y` nếu độc lập | Implicit/control flow là bài toán khác |
| `x = sanitizer(y)` | Phụ thuộc hợp đồng và sink context | Không mặc định chặn taint hoàn toàn |

Công cụ cần hiểu đúng **ngữ nghĩa của biến đổi**. Một lời gọi mang tên `sanitize` nhưng chỉ làm `trim()` không phải bằng chứng bảo vệ phù hợp. Ngược lại, một API xử lý được tham số hóa đúng có thể làm đường tới **SQL syntax sink** không còn nguy hiểm, dù giá trị vẫn tainted.

## 9. Thuật toán truyền nhãn tới điểm cố định

Trong đồ thị dữ liệu hữu hạn, một solver may-taint có thể dùng worklist:

~~~text
Đánh dấu taint tại các source đã nhận diện
Thêm source vào worklist

while worklist chưa rỗng:
    node = lấy một phần tử
    for mỗi data-flow edge node -> next:
        nếu taint(node) có thể truyền qua edge:
            cập nhật taint(next) bằng join
            nếu trạng thái thay đổi: thêm next vào worklist

Tại mỗi sink:
    kiểm tra thuộc tính dữ liệu tại đối số nhạy cảm
    xét sanitizer/context/path feasibility nếu có
~~~

Trong miền finite với chuyển trạng thái **đơn điệu**, việc chỉ thêm khả năng có thể đạt điểm cố định sau hữu hạn bước. Đối với các phân tích kết hợp nhiều trạng thái phức tạp, cần chiến lược hội tụ phù hợp hơn.

Điểm cố định cho biết **constraint propagation đã ổn định theo mô hình**, **không** bảo đảm đường source-to-sink được báo là một đường runtime thật.

## 10. Demo Java chạy được: tạo một đường truy vết

Để thấy cách solver lưu đường chứng cứ, ví dụ sau mô hình hóa một data-flow graph thủ công và thực hiện BFS từ source. Nó chỉ minh họa thuật toán, **không phải scanner Java hay trình kiểm chứng SQL**.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class TaintPathDemo {
    private final Map<String, List<String>> edges = new HashMap<>();
    private final Set<String> tainted = new HashSet<>();
    private final Map<String, String> previous = new HashMap<>();

    void flow(String from, String to) {
        edges.computeIfAbsent(from, key -> new ArrayList<>()).add(to);
    }

    void propagate(String source) {
        Deque<String> worklist = new ArrayDeque<>();
        if (tainted.add(source)) {
            worklist.addLast(source);
        }

        while (!worklist.isEmpty()) {
            String current = worklist.removeFirst();
            for (String next : edges.getOrDefault(
                    current, Collections.emptyList())) {
                if (tainted.add(next)) {
                    previous.put(next, current);
                    worklist.addLast(next);
                }
            }
        }
    }

    boolean isTainted(String node) {
        return tainted.contains(node);
    }

    List<String> traceTo(String target) {
        if (!tainted.contains(target)) {
            return Collections.emptyList();
        }

        List<String> reversed = new ArrayList<>();
        String current = target;
        while (current != null) {
            reversed.add(current);
            current = previous.get(current);
        }
        Collections.reverse(reversed);
        return reversed;
    }

    public static void main(String[] args) {
        TaintPathDemo graph = new TaintPathDemo();

        graph.flow("http.name", "controller.argument");
        graph.flow("controller.argument", "service.trimmed");
        graph.flow("service.trimmed", "repository.name");
        graph.flow("repository.name", "sql.text");
        graph.flow("sql.text", "jdbc.Statement.executeQuery");

        // Một nhánh nhận giá trị để bind làm tham số:
        graph.flow("repository.name", "prepared.boundValue");

        graph.propagate("http.name");

        String sink = "jdbc.Statement.executeQuery";
        System.out.println("Potential raw SQL flow: "
            + graph.isTainted(sink));
        System.out.println("Trace: "
            + String.join(" -> ", graph.traceTo(sink)));
        System.out.println("Bound value remains tainted: "
            + graph.isTainted("prepared.boundValue"));
    }
}
~~~

Chạy với JDK 11+:

~~~bash
javac TaintPathDemo.java
java TaintPathDemo
~~~

Kết quả dự kiến:

~~~text
Potential raw SQL flow: true
Trace: http.name -> controller.argument -> service.trimmed -> repository.name -> sql.text -> jdbc.Statement.executeQuery
Bound value remains tainted: true
~~~

Chương trình chứng minh **các cạnh taint đã khai báo tạo ra đường trong đồ thị**. Nó **không tự chứng minh** ứng dụng thật có lỗ hổng, vì chưa dựng AST/bytecode, không phân giải kiểu/API, không kiểm tra tính khả thi CFG và không xác nhận nguồn runtime.

Dữ liệu bind vào prepared statement **vẫn tainted**; demo chỉ không nối cạnh `prepared.boundValue` vào `sql.text` của raw SQL. Trong hệ thống thật, công cụ phải diễn giải **parameter binding đúng theo ngữ nghĩa JDBC**, không chặn taint chỉ dựa trên một tên node.

## 11. Interprocedural analysis: actual → formal → return

~~~java
static String normalize(String input) {
    return input.strip();
}

static void handle(String raw) {
    String normalized = normalize(raw);
    consume(normalized);
}
~~~

Đường truyền:

~~~text
Caller actual raw
    -> callee formal input
    -> String.strip() result
    -> callee return
    -> caller local normalized
    -> consume(actual)
~~~

Một analyzer liên phương thức cần:

1. Ánh xạ **đúng actual argument tới formal parameter**.
2. Theo dõi **return value** trở lại đúng call site.
3. Theo dõi **receiver/this** nếu method phụ thuộc field state.
4. Biết **heap effects** khi callee thay đổi object nhưng không return.
5. Xét **exception paths**, early return và caller continuation.
6. Xác định **callee runtime khả dĩ** với interface/override/DI/reflection.

### 11.1. Method summary và độ nhạy ngữ cảnh

Một summary minh họa:

~~~text
normalize(input):
    return.taint depends on input.taint
    no relevant heap effects

Repository.execute(name):
    name may flow into SQL syntax if concatenated
~~~

Áp dụng summary `return.taint = input.taint` theo từng call site có thể phân biệt:

~~~java
String a = normalize("constant");
String b = normalize(requestInput);
~~~

Nếu công cụ gộp mọi call site thành một return state chung, nó có thể gắn taint vào `a` do `b`, tạo false positive. Ngược lại, **thiếu summary** qua một wrapper có thể cắt mất đường taint thật và gây false negative.

## 12. Heap, field, alias và collection

Không phải mọi dữ liệu đi qua biến cục bộ. Xem:

~~~java
class RequestBox {
    String name;
}

static void save(RequestBox box, String raw) {
    box.name = raw;
}

static String load(RequestBox box) {
    return box.name;
}

static void process(String requestName) {
    RequestBox first = new RequestBox();
    RequestBox alias = first;

    save(alias, requestName);
    String selected = load(first);
    consume(selected);
}
~~~

Dữ liệu đi qua **cùng một object**, nhưng phép ghi dùng biến `alias` và phép đọc dùng `first`:

~~~mermaid
flowchart TD
    S["SOURCE: requestName"] --> A["save(alias, requestName)"]
    A --> H["HEAP(O_RequestBox, name)"]
    H --> B["load(first)"]
    B --> C["return selected"]
    C --> K["consume(selected)"]
~~~

Với points-to:

\[
PT(first)=PT(alias)=\{O_{RequestBox}\}
\]

Nếu analyzer không theo dõi alias và field, nó có thể bỏ sót đường taint. Nếu **abstract object** đại diện nhiều runtime objects, dùng **strong update sai** khi ghi field có thể xóa taint vẫn tồn tại ở object khác.

### 12.1. Strong vs weak update

~~~text
Weak update (khi abstract object đại diện nhiều vị trí):
    HEAP_after(O, field)
      = HEAP_before(O, field) union taint(value)
~~~

Chỉ dùng **strong update** thay giá trị cũ khi đã có đủ bằng chứng vị trí ghi là đơn nhất theo mô hình. Với allocation-site abstraction, một site `new` trong vòng lặp có thể biểu diễn nhiều objects nên thường phải cẩn trọng.

### 12.2. Array và collection

~~~java
String[] values = new String[2];
values[0] = requestValue;
String selected = values[index];
~~~

Nếu `index` chưa biết, công cụ có thể xem `selected` mang taint từ phần tử 0. Nếu model mảng **không phân biệt chỉ số**, một lần đọc `values[1]` cũng có thể bị gắn taint giả.

`List.add/get`, `Map.put/get`, stream operations và builders cần **library summaries** hoặc phân tích body/bytecode tương ứng. Một phương thức có tên `get` không tự biểu diễn việc truyền taint; cần biết receiver, key/index và dữ liệu lưu trong object.

## 13. Đường data-flow có thể không khả thi trên CFG

Một ví dụ mất tương quan điều kiện:

~~~java
static void route(String untrusted, boolean trustedMode) {
    String sql;
    if (trustedMode) {
        sql = "SELECT id FROM users";
    } else {
        sql = "SELECT id FROM users WHERE name = '" + untrusted + "'";
    }

    if (trustedMode) {
        executeRawSql(sql);
    }
}
~~~

Thực tế:

- Khi `trustedMode == true`, sink chạy với chuỗi hằng.
- Khi `trustedMode == false`, chuỗi có thể chịu ảnh hưởng `untrusted` nhưng sink **không chạy**.

Một phân tích **path-insensitive** có thể:

1. Join trạng thái `sql` thành `MAYBE_TAINTED` sau `if`.
2. Quên tương quan giữa `trustedMode` và nguồn gán chuỗi.
3. Thấy sink trong một nhánh có thể tới được.
4. Báo đường source-to-sink dù **không tồn tại một đường chạy thỏa cả hai điều kiện**.

Đây là **false positive do đường điều khiển bất khả thi**, không có nghĩa công cụ đã tính sai phép join trong abstract domain thô.

### 13.1. Phải kiểm tra hai câu hỏi độc lập

- **Data-flow:** input có thể truyền đến đối số sink không?
- **Feasibility:** có đường điều khiển thực tế cho phép các bước truyền ấy xảy ra cùng nhau không?

Một hệ kiểm tra mạnh có thể dùng path sensitivity, SMT hoặc refinement để loại đường giả. Một hệ bảo thủ hơn có thể cố ý báo **potential flow**. Khi triage, nên biết công cụ đã kiểm tra tính khả thi tới đâu.

### 13.2. Early return và exceptional flow

~~~java
static void process(String raw) {
    if (raw == null) {
        return;
    }

    String normalized = raw.trim();
    send(normalized);
}
~~~

Guard loại bỏ nhánh null trước `send` nhưng **không xóa taint** trên nhánh còn lại.

Nếu một callee ném ngoại lệ trước sink, normal continuation có thể không xảy ra. Nếu `catch` tiếp tục đưa dữ liệu tới sink khác, công cụ phải xét exceptional edges đó. Không được nối mọi return/throw như nhau.

## 14. Luồng tường minh và luồng ngầm

**Explicit flow** truyền dữ liệu trực tiếp:

~~~java
String result = userInput;
~~~

**Implicit flow** xảy ra khi dữ liệu quyết định nhánh và qua đó quyết định kết quả:

~~~java
boolean confidentialFlag = secret;
String output;

if (confidentialFlag) {
    output = "YES";
} else {
    output = "NO";
}
~~~

`output` tiết lộ một phần thông tin về `secret` dù không sao chép giá trị của `secret` trực tiếp. Đây là khía cạnh quan trọng của **information-flow confidentiality**.

Nhiều bộ taint analyzer tìm nguy cơ injection ưu tiên **explicit data flow**; không nên mặc định chúng theo dõi mọi dạng control dependence. Ngược lại, trong bài toán rò rỉ bí mật, bỏ qua implicit flow có thể làm kết luận thiếu.

**Không phải mọi biến điều khiển việc sink có chạy hay không đều trở thành dữ liệu tạo SQL nguy hiểm.** Cần đặc tả chính xác thuộc tính và phép truyền nào đang được kiểm tra.

## 15. Sanitizer đúng ngữ cảnh: không có một bộ lọc vạn năng

### 15.1. SQL value: parameterization

Trong JDBC, parameter binding qua `PreparedStatement` tách **giá trị** khỏi **cú pháp SQL**. Nó không phải bằng chứng rằng chuỗi đầu vào không còn nguồn gốc từ người dùng. Nối chuỗi trước `prepareStatement` vẫn có thể gây nguy cơ; tên bảng/cột động cần **allowlist** cấu trúc.

### 15.2. HTML output

~~~java
String html = "<p>" + userInput + "</p>";
~~~

Nếu nội dung này trở thành HTML response, rủi ro phụ thuộc **nơi chèn**: text node, attribute, JavaScript string, URL hay CSS. Encoding đúng cho **HTML text** không nhất thiết đúng cho JavaScript hoặc URL.

Ưu tiên template engine **context-aware autoescaping** hoặc API DOM an toàn; không dùng một hàm replace tự chế cho mọi nơi.

### 15.3. Đường dẫn file

~~~java
Path target = root.resolve(userPath);
Files.readString(target);
~~~

Nếu `userPath` do bên ngoài điều khiển, ứng dụng phải giới hạn tài nguyên được phép truy cập. Kiểm tra `toAbsolutePath().normalize()` và `startsWith(root)` trên `Path` có thể giúp phát hiện **traversal theo từ vựng**, nhưng **không tự giải quyết symlink, race condition, canonicalization và quyền truy cập**.

Đối với rủi ro nghiêm trọng, cần thiết kế chính sách relative path, allowed root, symlink behavior và chống **time-of-check/time-of-use** theo hệ điều hành/API liên quan. Không xem `normalize()` một mình là sanitizer hoàn chỉnh.

### 15.4. Chạy process

Không nên ghép đầu vào vào **shell command string**. Một API nhận danh sách argument tách biệt có thể giảm nguy cơ shell interpretation, nhưng input vẫn có thể chọn **executable, file path, option** hoặc tham số nguy hiểm đối với chương trình được gọi. Cần kiểm soát những giá trị được phép theo use case.

### 15.5. URL/SSRF

Nếu server lấy URL do bên ngoài cung cấp để gửi HTTP request, cần chính sách scheme, host, port, network và xử lý redirect/DNS. Không thể chứng minh đích hợp lệ chỉ vì chuỗi chứa tên domain dự kiến. Parameter binding của SQL **không có tác dụng bảo vệ SSRF**.

| Sink context | Hướng bảo vệ chính |
|---|---|
| Giá trị trong SQL | Prepared statement + bind parameters |
| Cấu trúc/tên cột SQL | Allowlist định danh được phép |
| HTML text/attribute/JS | Output encoding/API an toàn đúng từng context |
| File path | Allowed-root policy, authorization, symlink/race handling |
| Lệnh/chương trình | Không interpolate qua shell, allowlist program/options |
| HTTP destination | Scheme/host/network policy, DNS/redirect validation |
| Object deserialization | Hạn chế kiểu/format, quản lý trust boundary và thư viện |

## 16. Đường dữ liệu qua nhiều phiên xử lý

Giả sử người dùng lưu một bình luận vào database:

~~~text
Request A -> database write

Later:
database read -> HTML report -> browser
~~~

Lần đọc database diễn ra sau đó có thể nằm ở **request khác** hoặc tiến trình khác. Một analyzer chỉ theo dõi data-flow trong một request chưa chắc nối được hai đoạn. Tuy nhiên, dữ liệu trong cột đó **vẫn có thể là user-generated content**, cần xử lý như nguồn không tin cậy đối với HTML output.

Đây là ví dụ của **stored/second-order vulnerability**. Rule có thể phải gắn source cho **điểm đọc dữ liệu từ storage** theo chính sách dữ liệu hoặc cần mô hình persistence liên phiên. Không có nghĩa **mọi dữ liệu từ database** đều là nguồn của mọi loại nguy cơ; việc đánh dấu phải dựa vào nguồn gốc và threat model.

## 17. Chuyển từ cảnh báo trừu tượng thành chứng cứ

Một cảnh báo minh họa:

~~~text
RULE: POSSIBLE_SQL_INJECTION
Location: UserRepository.searchUnsafe

Source:
    HttpRequest.getParameter("name")
Propagation:
    Controller.handle(name)
    -> UserService.search(rawName)
    -> rawName.trim()
    -> UserRepository.searchUnsafe(name)
    -> SQL string concatenation
Sink:
    java.sql.Statement.executeQuery(java.lang.String)
Conclusion:
    Possible untrusted data flow; no concrete witness confirmed
~~~

Bước review:

1. **Source:** đúng HTTP API, đúng input mà người dùng điều khiển chưa?
2. **Actual/formal mapping:** đối số nào được truyền vào tham số nào?
3. **Method return/field:** dữ liệu có thực sự đi qua phép biến đổi/heap write đó không?
4. **Type/symbol resolution:** đích gọi, overload và receiver có chính xác không?
5. **Control flow:** các điều kiện có thể đồng thời đúng trên một đường chạy không?
6. **Sink context:** chuỗi được ghép thành SQL, hay được bind vào placeholder?
7. **Sanitizer/validator:** thao tác bảo vệ nào thực sự đã áp dụng và có đúng context không?
8. **Evidence level:** potential path hay đã xác nhận một đường chạy/giá trị cụ thể?
9. **Hành động:** sửa code, tinh chỉnh model hoặc ghi lý do false positive.

Một cảnh báo có trace dài không tự chứng minh có khai thác; nó cần **sự tương thích của từng cạnh và điều kiện**.

## 18. False positive thường xuất hiện từ đâu?

| Nguyên nhân | Triệu chứng |
|---|---|
| Mất tương quan CFG | Tainted branch và sink branch không thể xảy ra cùng nhau |
| Context-insensitive | Taint từ call site khác làm bẩn return hằng |
| Heap abstraction gộp objects | Dữ liệu từ object A xuất hiện giả ở object B |
| Field-insensitive | Taint ở `obj.name` lan sang `obj.id` |
| Sink model quá rộng | Cả bound parameter được coi raw SQL syntax |
| Source model quá rộng | Hằng cấu hình tin cậy bị đánh dấu là request |
| Missing sanitizer model | Correct HTML encoding/SQL parameterization không được nhận diện |
| Missing library summary | Công cụ cho phép mọi return có thể tainted dù implementation cố định |
| Type resolution lỗi | API có tên trùng bị coi cùng sink |

Muốn phân loại **false positive**, cần bằng chứng: đường điều khiển không khả thi, nguồn không thuộc trust boundary, dữ liệu đã được xử lý đúng sink context hoặc công cụ đã nối nhầm method/field/receiver.

**Không tìm thấy payload khai thác qua vài test không chứng minh warning là false positive.**

## 19. False negative thường xuất hiện từ đâu?

| Thiếu sót | Hậu quả |
|---|---|
| Không nhận diện HTTP/framework source | Taint không được tạo ngay từ đầu |
| Không nhận diện wrapper sink | Chuỗi nhạy cảm đi qua API tự viết mà rule không theo |
| Thiếu summary của string/library methods | Luồng taint bị ngắt không đúng |
| Thiếu points-to/alias | Ghi field qua `a` rồi đọc qua `b` không được nối |
| Dynamic dispatch/reflection/native thiếu cạnh | Call graph bỏ lỡ callee thực |
| Strong update không sound | Taint cũ bị xóa dù vẫn tồn tại trên object khác |
| Sanitizer model quá lạc quan | `trim()` hoặc replace được xem là an toàn cho mọi sink |
| Tắt/cắt phân tích không ghi nhận | Timeout, depth cap hoặc module exclusions bị che giấu |
| Không theo dõi implicit flow khi property đòi hỏi | Bỏ sót rò rỉ qua control dependence |

**False negative** làm tool bỏ sót nguy cơ thực. Việc thêm nhiều source/sink có thể cải thiện coverage nhưng cũng có thể tăng false positive. Cần thiết kế rule và phân tích kết quả theo loại nguy cơ, không tối ưu duy nhất con số finding.

## 20. Đọc tool output ở mức Java source và bytecode

Với **mã nguồn Java**, analyzer có thể lấy:

- AST của phép nối chuỗi, method invocation, assignment, condition;
- Ký hiệu/kiểu và overload resolution;
- Vị trí dòng/cột giúp hiển thị trace tại IDE.

Với **bytecode JVM**, analyzer phải xử lý:

- Operand stack và local variable slots;
- Field reads/writes, nhánh nhảy và exception handlers;
- Lời gọi `invokevirtual`, `invokeinterface`, `invokestatic`, `invokespecial` hoặc `invokedynamic`;
- Phép nối chuỗi/biến đổi do compiler biểu diễn theo nhiều dạng khác nhau.

Một call graph thiếu đích do reflection/DI/lambda hoặc thiếu classpath có thể khiến **đường dữ liệu bị mất**. Ngược lại, khi tool không biết receiver runtime và đưa quá nhiều đích gọi, trace có thể phình to, tạo false positive.

Vì vậy, muốn đọc cảnh báo phải biết **phiên bản JDK, dependencies, mô hình thư viện, classpath và phạm vi artifact** đang phân tích.

## 21. Tích hợp vào IDE, build và CI

Một quy trình thực tế:

1. **Chọn tính chất bảo mật:** SQL injection, XSS, path traversal, SSRF, hoặc confidentiality; từng tính chất có source/sink/sanitizer riêng.
2. **Định nghĩa trust boundary:** API và dữ liệu nào thuộc quyền bên ngoài?
3. **Tạo mẫu positive/negative:** source-to-sink thực, parameter binding an toàn, field alias và đường control-flow bất khả thi.
4. **Kiểm tra mức hỗ trợ của tool:** interprocedural, dynamic dispatch, library summaries, heap/field sensitivity và path feasibility.
5. **Đồng bộ JDK/build:** đúng bytecode, classpath, dependencies, generated code và mô hình framework.
6. **IDE:** ưu tiên phản hồi nhanh và rõ giả định; không xem thiếu finding ở file đang sửa là chứng minh an toàn.
7. **Build:** chạy rule trên artifact ổn định, lưu trace, thời gian và trạng thái hoàn tất.
8. **CI:** phân biệt finding mới/cũ/suppression, timeout, excluded modules và “unknown”.
9. **Triage:** xác minh source→data path→sink context, rồi sửa đúng lớp trách nhiệm.
10. **Regression:** chạy lại cả case nguy hiểm và case an toàn sau khi cập nhật sanitizer/source/sink models.

Các công cụ như Checkstyle, PMD, Error Prone, SpotBugs và các engine bảo mật Java có **phạm vi rule và mức phân tích khác nhau**. Không mặc định mọi công cụ đều hỗ trợ truy vết taint liên phương thức hoặc xác minh phản ví dụ. Khi dùng một phiên bản cụ thể, cần đối chiếu tài liệu chính thức và kết quả chạy thực tế.

### 21.1. Mẫu báo cáo finding có trách nhiệm

~~~text
Property: User input must not control SQL query syntax
Status: POTENTIAL_FLOW
Source: configured HTTP input API
Propagation: controller argument -> service return/field -> SQL text
Sink: Statement.executeQuery(String), SQL argument
Sanitizer recognized: none on raw SQL path
Path feasibility: not fully verified
Scope: selected Java modules and configured dependencies
Analysis completeness: actual status recorded
Triage: needs review
~~~

Không tự ghi “PROVEN UNSAFE” nếu chỉ có một đường trừu tượng; cũng không tự ghi “PROVEN SAFE” vì CI trả 0 warning sau baseline/exclusion.

## 22. Checklist triage khi thấy source-to-sink finding

| Bước | Điều cần kiểm tra | Bằng chứng cần giữ |
|---|---|---|
| 1 | Source và trust boundary | API, tham số, caller, lý do untrusted |
| 2 | Thuộc tính taint | SQL syntax, HTML, path, URL hay dữ liệu bí mật |
| 3 | Propagation | Assignment, argument/return, field/heap, call chain |
| 4 | Feasibility | Guard, early return, exception, call/return context |
| 5 | Sink | Symbol, overload, argument và ngữ cảnh diễn giải |
| 6 | Barrier | API/encoding/validation đúng context |
| 7 | Giới hạn | Missing library, reflection, timeout, scope |
| 8 | Quyết định | Lỗi xác nhận, false positive có chứng cứ, hoặc chưa xác định |
| 9 | Hồi quy | Test case tái hiện và regression rule |

Đừng chỉ ghi `"false positive"` mà không nêu nguyên nhân. Nếu còn nghi ngờ, phân loại **cần review** thay vì tắt hàng loạt rule.

## 23. Bài tập thực hành

### Bài 1 — Source hay không?

~~~java
String a = request.getParameter("name");
String b = "internal";
String c = Files.readString(path);
~~~

Trong mô hình HTTP client không tin cậy và file có thể do người dùng tạo, những biến nào là source ứng viên? Có thể kết luận `c` luôn không tin cậy chỉ từ API không?

### Bài 2 — Truy vết qua lời gọi

~~~java
static String trim(String value) {
    return value.strip();
}

static void search(Statement st, String value) throws SQLException {
    st.executeQuery("SELECT id FROM users WHERE name = '" + value + "'");
}

String external = getExternalName();
search(st, trim(external));
~~~

Hãy ghi các cạnh actual→formal, return→caller và sink. Tại sao `strip()` không phải bằng chứng bảo vệ SQL?

### Bài 3 — Parameter binding

~~~java
PreparedStatement ps =
    db.prepareStatement("SELECT id FROM users WHERE name = ?");
ps.setString(1, userInput);
ps.executeQuery();
~~~

Giá trị `userInput` còn tainted không? Vì sao không nên coi lời gọi này giống hệt `Statement.executeQuery(String)` với SQL được nối chuỗi?

### Bài 4 — Heap/alias

~~~java
class Holder { String data; }
Holder a = new Holder();
Holder b = a;
b.data = requestValue;
String x = a.data;
send(x);
~~~

Dữ liệu đi qua những vị trí nào? Thiếu points-to analysis có thể dẫn đến kết quả gì?

### Bài 5 — Đường không khả thi

~~~java
String sql;
if (flag) sql = "SELECT 1";
else sql = "SELECT " + input;

if (flag) executeRawSql(sql);
~~~

Vì sao analyzer path-insensitive có thể báo sai? Tính chất nào của CFG cần giữ lại?

### Bài 6 — Sanitizer theo context

Vì sao `input.trim()` không thể bảo vệ đồng thời SQL injection, XSS, path traversal và SSRF? Hãy nêu biện pháp phù hợp cho **hai** sink context trong số đó.

### Bài 7 — Database lưu nội dung user

Dữ liệu comment từ user được lưu vào database và sau đó được xuất vào trang HTML. Vì sao điểm đọc database có thể cần coi là source mới khi phân tích riêng một request khác?

### Bài 8 — Same method, different call sites

~~~java
String one = identity("fixed");
String two = identity(requestInput);
~~~

Một summary return chung không phân biệt đầu vào có thể gây false positive ở `one` thế nào? Summary nào chính xác hơn?

### Bài 9 — Implicit flow

~~~java
String outcome = secret ? "YES" : "NO";
sendToLog(outcome);
~~~

`outcome` có phụ thuộc `secret` không, dù không sao chép giá trị boolean trực tiếp? Analyzer explicit-only bỏ qua loại flow nào?

### Bài 10 — Mức chứng cứ

Một tool báo **possible taint flow** chưa xác minh tính khả thi. Tool khác báo **0 findings** nhưng chưa biết HTTP source API trong framework mới. Trường hợp nào đủ để nói đã chứng minh an toàn?

### Bài 11 — Chọn cơ chế bảo vệ

Ghép đúng tình huống với cách bảo vệ: (a) giá trị SQL; (b) tên cột SQL; (c) HTML text; (d) đọc file trong thư mục cho phép; (e) URL để server gửi request.

### Bài 12 — Bộ kiểm thử rule

Thiết kế ít nhất bốn test cases cho một taint rule SQL injection: một đường raw SQL, một đường bind parameter, một đường qua field alias và một đường source-to-sink chỉ tồn tại trong CFG trừu tượng nhưng bất khả thi.

### Gợi ý đáp án

1. `a` là source nếu client kiểm soát request; `c` là source ứng viên **nếu** file do bên không tin cậy chi phối; `b` là hằng. API đọc file không tự xác định trust model.
2. `external → formal value của trim → strip return → formal value của search → SQL concatenation → Statement.executeQuery(String)`. `strip` chỉ đổi khoảng trắng.
3. `userInput` vẫn có nguồn không tin cậy, nhưng được **bind như giá trị** vào SQL đã có placeholder, không trực tiếp ảnh hưởng SQL syntax.
4. `requestValue → b.data → HEAP(O_Holder,data) → a.data → x → send`. Không biết `a` và `b` alias có thể khiến tool bỏ sót flow.
5. Khi `flag` true, sink chạy với chuỗi hằng; khi false, input ảnh hưởng `sql` nhưng sink không chạy. Cần giữ tương quan giữa các nhánh.
6. `trim` không xác minh ý nghĩa dữ liệu ở sink. Ví dụ SQL dùng parameter binding; HTML text dùng contextual output encoding; path dùng allowed-root/symlink policy; SSRF dùng URL/network allowlist policy.
7. Vì database chứa **user-generated content**, việc đọc lại ở lần xử lý khác vẫn có nguồn không tin cậy cho HTML output. Cần source model ở storage read hoặc phân tích liên phiên.
8. Nếu return của `identity` bị trộn, taint từ `requestInput` có thể lan giả sang `one`. Summary `return.taint = argument.taint` áp dụng riêng ở mỗi call site giúp tách.
9. Có. `outcome` phụ thuộc **control condition** `secret`; đó là implicit flow, không phải explicit assignment từ secret vào output.
10. **Không trường hợp nào**. Trường hợp đầu là potential flow; trường hợp sau chỉ là không finding với mô hình source thiếu.
11. (a) PreparedStatement binding; (b) allowlist định danh; (c) HTML text encoding/autoescape; (d) allowed-root, authorization, symlink/race controls; (e) scheme/host/network policy với redirect/DNS handling.
12. Expected: raw source→concatenation→sink **warning**; source→bound parameter **không báo raw SQL injection**; taint qua alias field→raw SQL **warning**; đường điều kiện mâu thuẫn **không báo nếu đã chứng minh bất khả thi**, nếu tool không có path sensitivity thì ghi rõ limitation.

## 24. Tổng kết

- **Source** cho biết nơi dữ liệu có nguồn gốc hoặc thuộc tính cần theo dõi xuất hiện; không đồng nghĩa dữ liệu chắc chắn nguy hiểm.
- **Sink** phải được xác định theo **API, tham số và cách dữ liệu được diễn giải**. Dữ liệu vào database qua binding không giống dữ liệu làm thay đổi cú pháp SQL.
- **Đường dữ liệu** có thể đi qua gán biến, return, lời gọi liên phương thức, field, alias, mảng và collection; call graph một mình chưa đủ.
- **May-taint** mô tả khả năng dữ liệu không tin cậy tới sink, không phải luôn xảy ra hay có exploit đã xác minh.
- **Sanitizer và validator** phụ thuộc context. SQL parameterization, HTML encoding, kiểm soát path/URL và allowlist không thay thế cho nhau.
- **CFG feasibility** và độ nhạy context/heap quyết định có những đường giả gây false positive hay không.
- **Thiếu mô hình source/sink, library summaries, alias và dynamic dispatch** có thể gây false negative.
- Trong **IDE, build và CI**, cần ghi rõ phạm vi quét, API models, trạng thái hoàn tất và đường chứng cứ, không đồng nhất “0 findings” với “đã chứng minh an toàn”.

Câu hỏi cốt lõi khi đọc một finding là: **“Dữ liệu nào bắt đầu từ ranh giới tin cậy nào, đã có thể đi qua những bước truyền nào, và có thể ảnh hưởng đúng tham số nhạy cảm nào theo ngữ nghĩa sink?”**
