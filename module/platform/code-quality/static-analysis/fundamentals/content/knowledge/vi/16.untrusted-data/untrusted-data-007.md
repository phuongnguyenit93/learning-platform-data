# Luồng dữ liệu tường minh và giới hạn với ảnh hưởng qua điều khiển

Trong Java, dữ liệu từ HTTP request, file, message queue hoặc API bên ngoài có thể được sao chép, xử lý và đưa tới một thao tác nhạy cảm. **Taint analysis** (phân tích dữ liệu không tin cậy) theo dõi các đường này để tìm nguy cơ như dữ liệu chưa được xử lý phù hợp đi vào câu lệnh SQL hoặc thao tác hệ thống. Nhưng thông tin còn có thể ảnh hưởng đến hành vi chương trình **mà không xuất hiện trực tiếp trong giá trị được gán**: nó quyết định nhánh `if` nào chạy, vòng lặp thực hiện bao nhiêu lần, hoặc callback nào được gọi.

Đó là sự khác biệt giữa **luồng tường minh** (*explicit data flow*) và **luồng thông tin qua điều khiển** (*implicit flow* hay *control-dependent flow*). Một bộ phân tích chỉ theo dõi phép gán và các toán hạng của biểu thức có thể bỏ sót ảnh hưởng thứ hai. Ngược lại, đánh dấu mọi giá trị nằm trong nhánh chịu ảnh hưởng của input đều nguy hiểm có thể tạo rất nhiều **false positive**.

Bài học thuộc chương **Dữ liệu không tin cậy** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Chúng ta sẽ phân tích ví dụ Java trên mã nguồn và CFG, kết nối với luồng dữ liệu, điểm cố định, thực thi ký hiệu, phân tích liên phương thức và đọc cảnh báo trong IDE, build, CI. Đích đến là hiểu **khi nào một phụ thuộc điều khiển thực sự liên quan đến chính sách bảo mật** và khi nào một phép phân tích chỉ theo luồng tường minh là lựa chọn có chủ đích.

## 1. Nhận diện hai kiểu ảnh hưởng trong ví dụ Java

~~~java
static String explicit(String input) {
    String copied = input;
    return "value=" + copied;
}

static boolean implicit(String input) {
    boolean flag = false;
    if ("admin".equals(input)) {
        flag = true;
    }
    return flag;
}
~~~

Ở `explicit`, chuỗi kết quả được xây từ chính giá trị `input`. Đường phụ thuộc dữ liệu đi qua `input → copied → phép nối chuỗi → return`. Đây là **luồng tường minh**.

Ở `implicit`, `flag` chỉ được gán từ hai hằng `false` và `true`. Không có phép gán `flag = input`. Tuy nhiên, kết quả vẫn tùy thuộc `input`, vì phép so sánh chọn nhánh có gán `flag = true` hay không. Đây là **luồng qua điều khiển**.

| Thuộc tính | Luồng tường minh | Luồng qua điều khiển |
| --- | --- | --- |
| Cơ chế | Dữ liệu là toán hạng của phép gán, phép tính, lời gọi hay giá trị trả về | Dữ liệu quyết định thao tác hoặc nhánh nào được thực hiện |
| Ví dụ | `copied = input` | `if ("admin".equals(input)) flag = true` |
| Kiểu cạnh quan trọng | Data dependence / use–def | Control dependence / CFG |
| Khi nào có ý nghĩa? | Theo dõi nội dung đến sink | Theo dõi lựa chọn giá trị, quyền, hành động hoặc thông tin bị tiết lộ |
| Có tự động là lỗi? | Không | Không |

**Lưu ý:** Từ *implicit* mô tả **loại phụ thuộc thông tin**, không có nghĩa điều kiện bị giấu trong mã. `if` vẫn là lệnh Java tường minh; đường phụ thuộc của kết quả qua `if` mới là gián tiếp.

## 2. Bối cảnh: nguồn, lan truyền và sink

Một rule taint thường cần ba nhóm thông tin:

1. **Source**: nguồn được coi là chưa tin cậy trong phạm vi đang xét, ví dụ một tham số HTTP do client cung cấp.
2. **Propagation**: cách dữ liệu được gán, truyền qua tham số, return, field, phần tử mảng, collection, callback hoặc biểu thức.
3. **Sink**: thao tác nhạy cảm có thể chịu ảnh hưởng từ dữ liệu, ví dụ thực thi SQL, lệnh hệ thống, tạo đường dẫn hoặc phát nội dung HTML.

~~~mermaid
flowchart LR
    S["Source: input bên ngoài"] --> A["Gán / biểu thức"]
    A --> B["Tham số / return / field"]
    B --> C["Sink"]
    G["Validation / contract / model"] -.-> B
~~~

Một **source không phải tự thân là bằng chứng lỗ hổng**. Người dùng được phép nhập dữ liệu, và ứng dụng phải xử lý chúng. Lỗ hổng phụ thuộc điều kiện sử dụng tại sink và biện pháp bảo vệ đúng ngữ cảnh.

### Ví dụ: explicit taint đi vào SQL

~~~java
import java.sql.SQLException;
import java.sql.Statement;

static void search(Statement statement, String userName)
        throws SQLException {
    String copied = userName;
    String query =
        "SELECT id FROM users WHERE name = '" + copied + "'";
    statement.executeQuery(query);
}
~~~

Nếu `userName` đến từ tham số request chưa tin cậy, dữ liệu của nó đi thẳng vào cú pháp câu truy vấn SQL:

~~~text
userName (TAINTED)
    -> copied (TAINTED)
    -> query qua nối chuỗi (TAINTED)
    -> Statement.executeQuery(query) (SQL sink)
~~~

Một cách dùng JDBC phù hợp hơn:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static boolean exists(Connection connection, String userName)
        throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT id FROM users WHERE name = ?")) {
        statement.setString(1, userName);
        try (ResultSet rows = statement.executeQuery()) {
            return rows.next();
        }
    }
}
~~~

Ở đây `userName` vẫn là dữ liệu từ bên ngoài, nhưng nó được truyền qua **bind parameter** thay vì nối thành cú pháp SQL. Bộ phân tích cần hiểu contract của `PreparedStatement` để đánh giá đúng sink. Việc gọi `trim()` hoặc thêm prefix không tự làm input an toàn đối với SQL.

## 3. Luồng tường minh có thể đi qua nhiều cấu trúc

~~~java
static String decorate(String raw) {
    String trimmed = raw.trim();
    String output = "[" + trimmed + "]";
    return output;
}
~~~

`trimmed` và `output` chịu ảnh hưởng trực tiếp từ `raw`. Dù ký tự đã được thay đổi, luồng thông tin vẫn tồn tại.

Các kênh tường minh phổ biến:

| Cấu trúc | Ví dụ | Điều công cụ cần theo dõi |
| --- | --- | --- |
| Phép gán | `b = a` | Giá trị `a` truyền sang `b`. |
| Biểu thức | `n = count + 1` | `n` phụ thuộc `count`. |
| Nối chuỗi | `s = prefix + input` | Nội dung `input` ảnh hưởng `s`. |
| Tham số | `helper(input)` | Actual argument sang formal parameter. |
| Trả về | `return input.trim()` | Giá trị về caller phụ thuộc input. |
| Ghi field | `request.name = input` | Object trên heap chứa giá trị. |
| Collection | `list.add(input)` | Một phần tử nhận giá trị input. |
| Callback | `handler.accept(input)` | Taint đi qua lời gọi callback. |

Đường lan truyền qua heap đòi hỏi **alias/points-to analysis** khi có nhiều reference tới cùng object:

~~~java
final class Message {
    String body;
}

static void update(Message a, Message b, String external) {
    a.body = external;
    String observed = b.body;
    // observed phụ thuộc external nếu a và b alias nhau.
}
~~~

Nếu `a` và `b` cùng trỏ tới một đối tượng, phép gán qua `a.body` sẽ ảnh hưởng lần đọc `b.body`. Một bộ phân tích chỉ theo tên biến mà bỏ alias có thể bỏ sót ngay cả **luồng tường minh**.

## 4. Luồng qua điều khiển trong CFG

~~~java
static int chooseLevel(String input) {
    int level = 0;

    if ("premium".equals(input)) {
        level = 2;
    } else {
        level = 1;
    }

    return level;
}
~~~

Ở mọi phép gán, `level` nhận một **hằng số**; nhưng giá trị kết quả được quyết định bởi `input`.

~~~text
input = "premium" -> level = 2
input = "other"   -> level = 1
~~~

CFG:

~~~mermaid
flowchart TD
    E([Entry]) --> C{"premium.equals(input)?"}
    C -->|true| T["level = 2"]
    C -->|false| F["level = 1"]
    T --> J["return level"]
    F --> J
~~~

Câu lệnh `level = 2` phụ thuộc nhánh true của điều kiện; `level = 1` phụ thuộc nhánh false. Dữ liệu input ảnh hưởng đến **việc chọn định nghĩa nào sẽ tới `return`**, mặc dù không là toán hạng của hai phép gán.

### Không có gán ở nhánh sai vẫn có implicit flow

~~~java
static boolean accepted(String input) {
    boolean ok = false;

    if ("yes".equals(input)) {
        ok = true;
    }

    return ok;
}
~~~

Khi điều kiện sai, `ok` giữ giá trị cũ. Khi điều kiện đúng, nó được gán `true`. Chính sự lựa chọn giữa “giữ nguyên” và “thay đổi” là một luồng ảnh hưởng qua điều khiển.

## 5. Data dependence và control dependence

Một **Program Dependence Graph (PDG)** có thể chứa:

- **Data-dependence edges**: nối lệnh định nghĩa dữ liệu với điểm dùng dữ liệu.
- **Control-dependence edges**: nối điều kiện với những lệnh mà việc thực hiện chúng phụ thuộc điều kiện đó.

Với `chooseLevel`:

~~~mermaid
flowchart TD
    I["input"] -->|data| C["if (premium.equals(input))"]
    C -->|control true| T["level = 2"]
    C -->|control false| F["level = 1"]
    T -->|data| R["return level"]
    F -->|data| R
~~~

Nếu chỉ đi theo các cạnh **data dependence**, công cụ thấy `input → condition` và `assignment → return`, nhưng thiếu liên kết từ condition tới các phép gán. Vì vậy nó có thể đánh giá `level` là một trong hai hằng “sạch”, mà không thấy input quyết định kết quả.

Một PDG đầy đủ hơn nối các phụ thuộc này. Tuy nhiên, **control dependence cấu trúc** không tự chứng minh đường tương ứng là **khả thi**. Phải xem thêm điều kiện đường đi.

## 6. Mô hình taint tối giản và giới hạn của nó

Một miền trừu tượng học thuật có thể gồm:

~~~text
CLEAN         : chưa phát hiện ảnh hưởng từ source quan tâm
TAINTED       : phát hiện ảnh hưởng từ source
MAYBE_TAINTED : tập đường được gộp có cả hai khả năng
~~~

Một bộ phân tích chỉ theo luồng tường minh có thể dùng quy tắc:

~~~text
label(constant) = CLEAN
label(a + b)    = JOIN(label(a), label(b))
label(x = expr) = label(expr)
~~~

Áp dụng cho `chooseLevel`:

~~~text
label(level = 2) = CLEAN
label(level = 1) = CLEAN
~~~

Điều này **không mô tả được việc `input` chọn phép gán**. Một kỹ thuật mở rộng là theo dõi nhãn của điều kiện đang chi phối lệnh, gọi khái niệm là **pc-taint**:

~~~text
Khi vào nhánh có điều kiện TAINTED:
    pcLabel = JOIN(pcLabel, TAINTED)

Khi thực hiện x = expression:
    label(x) = JOIN(label(expression), pcLabel)
~~~

Ở nhánh true, dù `2` là hằng CLEAN, phép gán có thể nhận nhãn TAINTED do `pcLabel` của điều kiện. Điều này diễn tả **ảnh hưởng qua lựa chọn nhánh**.

**Giới hạn:** Đây chỉ là pseudocode mô tả ý tưởng. Một implementation cần xử lý phạm vi pc-label, điểm nhập nhánh, đường không gán, vòng lặp, exception, lệnh gọi callback và phân biệt các loại taint. Đánh dấu toàn bộ biến trong mọi nhánh có điều kiện tainted thường rất bảo thủ.

## 7. “Dữ liệu bị ảnh hưởng” chưa chắc là “dữ liệu có nội dung nguy hiểm”

~~~java
static String chooseMessage(String input) {
    if ("ok".equals(input)) {
        return "READY";
    }
    return "WAIT";
}
~~~

Kết quả phụ thuộc input, nhưng chỉ nằm trong tập **hai chuỗi hằng**: `{"READY", "WAIT"}`. Nó không chứa một chuỗi tùy ý do người dùng nhập.

Cần phân biệt ba khái niệm:

1. **Content dependence**: ký tự hoặc bit từ input đi vào giá trị cuối.
2. **Selection/control dependence**: input quyết định giá trị hoặc hành động nào được chọn.
3. **Security-relevant dependence**: sự phụ thuộc đó vi phạm một chính sách bảo mật cụ thể hay không.

Một rule **SQL injection** chủ yếu cần biết nội dung chưa tin cậy có thể biến thành **cú pháp SQL** hay không. Một rule **authorization** cần biết người dùng có được phép kích hoạt hành động hay không. Một rule **information disclosure** quan tâm đầu ra có tiết lộ thông tin bị hạn chế hay không.

Không được kết luận “mọi implicit flow đều là SQL injection”. Ngược lại, không được bỏ qua ảnh hưởng điều khiển khi chính việc **kích hoạt hành động** là điều cần bảo vệ.

## 8. Ví dụ bảo mật: quyết định quyền bằng dữ liệu client tự khai báo

~~~java
static boolean mayViewAdminArea(String roleFromRequest) {
    boolean allowed = false;

    if ("admin".equals(roleFromRequest)) {
        allowed = true;
    }

    return allowed;
}
~~~

`allowed` chỉ nhận hai hằng Boolean nhưng phụ thuộc hoàn toàn vào `roleFromRequest`. Nếu tham số này do client tự chọn, code không thực hiện **phân quyền đáng tin cậy**; nó tin một lời tự khai.

Đây là nguy cơ **kiểm soát truy cập**, không phải bằng chứng SQL injection. Một detector taint chỉ theo chuỗi dữ liệu tới SQL sink có thể không phát hiện lỗi thiết kế này.

Một thiết kế đúng hơn cần đánh giá quyền từ danh tính và chính sách **do hệ thống xác thực/ủy quyền duy trì**:

~~~java
interface AuthorizationService {
    boolean mayViewAdminArea(AuthenticatedUser user);
}

static boolean mayViewAdminArea(AuthenticatedUser user,
                                AuthorizationService auth) {
    return auth.mayViewAdminArea(user);
}
~~~

`AuthenticatedUser` và `AuthorizationService` là các kiểu minh họa do ứng dụng định nghĩa. Chỉ đổi tên tham số hoặc thêm interface **không tự bảo đảm an toàn**; implementation phải dùng nguồn thông tin danh tính và quyền đáng tin cậy.

### Câu hỏi phân tích

- Giá trị role đến từ client hay trạng thái xác thực phía máy chủ?
- Kiểm tra quyền có diễn ra trên **mọi đường** tới thao tác quản trị?
- Có nhánh `return`, callback hoặc exception nào bỏ qua bước kiểm tra?
- Rule đang theo dõi dữ liệu vào sink hay đang kiểm tra **đường kích hoạt thao tác**?

Luồng điều khiển là một phần bằng chứng cần thiết; việc xác nhận lỗ hổng đòi hỏi hiểu **chính sách quyền**.

## 9. Điều khiển hành động nhạy cảm mà không truyền tham số

~~~java
interface AdminOperations {
    void deleteArchivedRecords();
}

static void maybeDelete(boolean deleteRequested,
                        AdminOperations operations) {
    if (deleteRequested) {
        operations.deleteArchivedRecords();
    }
}
~~~

`deleteRequested` không được truyền vào `deleteArchivedRecords()`, nhưng quyết định lời gọi đó có thực hiện không. Nếu dữ liệu này đến từ request chưa được ủy quyền, một rule chuyên biệt cần xem **điều kiện kích hoạt** và việc bảo vệ call site.

~~~mermaid
flowchart TD
    S["Nguồn: deleteRequested"] --> C{"deleteRequested?"}
    C -->|true| A["deleteArchivedRecords()"]
    C -->|false| X([Return])
    A --> X
~~~

Câu lệnh không tự chứng minh lỗi: `deleteRequested` có thể là quyết định nội bộ hợp lệ hoặc đã được phân quyền tại ranh giới khác. Phải kiểm tra **trust boundary** và contract của ứng dụng.

## 10. Dữ liệu không tin cậy và dữ liệu bí mật là hai mục tiêu khác nhau

Trong nghiên cứu **information-flow security**, thường phân biệt:

| Mục tiêu | Nội dung cần bảo vệ | Ví dụ |
| --- | --- | --- |
| **Integrity** | Không cho nguồn không tin cậy điều khiển trái phép hành vi hoặc dữ liệu quan trọng | Client tự chọn quyền quản trị |
| **Confidentiality** | Không tiết lộ thông tin hạn chế qua đầu ra có thể quan sát | Một bit bí mật quyết định kết quả trả công khai |

Một ví dụ về **rò rỉ bí mật qua điều kiện**:

~~~java
static int exposeOneBit(boolean secretFlag) {
    int publicResult = 0;

    if (secretFlag) {
        publicResult = 1;
    }

    return publicResult;
}
~~~

`publicResult` chỉ nhận hằng `0` hoặc `1`, nhưng người quan sát kết quả biết chính xác `secretFlag`. Nếu secretFlag là dữ liệu bí mật không được công bố, đây là một **luồng tiết lộ thông tin qua điều khiển**.

Ví dụ này khác với đầu vào chưa tin cậy từ HTTP: **secret** có mức bảo mật cần giữ kín, còn **untrusted input** có vấn đề về nguồn gốc và tính toàn vẹn. Hai loại đều có implicit flow, nhưng chính sách đánh giá rủi ro không giống nhau.

### Không phải mọi ảnh hưởng đều phải bị cấm

Nhiều chương trình hợp pháp cho phép người dùng chọn ngôn ngữ, giao diện hoặc bộ lọc. Việc `if` đọc input là bình thường. Cần biết **ảnh hưởng ấy có vi phạm thuộc tính được bảo vệ hay không**, không chỉ biết nó tồn tại.

## 11. False negative khi bỏ qua control dependence

~~~java
static boolean enabled(String fromUser) {
    boolean result = false;

    if ("enable".equals(fromUser)) {
        result = true;
    }

    return result;
}
~~~

Nếu chỉ gắn taint khi một giá trị source được dùng làm toán hạng cho phép gán, analyzer có thể thấy mọi phép gán cho `result` đều là hằng và đánh dấu `result` CLEAN.

Nếu caller sau đó dùng `enabled(fromUser)` làm điều kiện duy nhất để mở một chức năng yêu cầu quyền, đường phụ thuộc nguy hiểm có thể bị bỏ sót. Đây là **false negative tiềm năng** của một loại rule kiểm tra quyền nếu rule đó cần theo dõi control influence mà lại không có cách khác để nhận diện.

Tuy nhiên không nên khẳng định mọi analyzer bỏ qua implicit taint đều bỏ qua mọi lỗi phân quyền. Một công cụ có thể có **rule chuyên dụng** về authorization hoặc suy luận path-sensitive mà không đặt nhãn implicit-taint trên mọi biến.

## 12. False positive khi lan implicit-taint quá rộng

~~~java
static int chooseDisplayMode(String external) {
    int mode = 0;

    if ("dark".equals(external)) {
        mode = 1;
    }

    return mode;
}
~~~

`mode` chịu ảnh hưởng input, nhưng chỉ có thể là `0` hoặc `1`. Nó không chứa một chuỗi tùy ý do client nhập. Nếu công cụ gắn TAINTED cho mọi kết quả điều khiển rồi dùng cùng nhãn đó để phát hiện **mọi** lỗi injection, cảnh báo thừa có thể tăng.

Một trường hợp còn rõ hơn:

~~~java
static String sameResult(String external) {
    if ("A".equals(external)) {
        return "OK";
    }
    return "OK";
}
~~~

Giá trị trả về **luôn là `"OK"`**, bất kể `external`. Một phép lan pc-taint quá thô có thể đánh dấu đường return vì chịu chi phối nhánh, trong khi phân tích giá trị có thể chứng minh đầu ra không phụ thuộc input.

**Kết luận:** Phát hiện control dependence không tương đương với việc chứng minh giá trị đầu ra thay đổi theo input. Cần phối hợp **constant propagation**, miền giá trị và suy luận đường khi độ chính xác thực sự cần thiết.

## 13. Vòng lặp, return sớm và exception tạo những kênh điều khiển khác

### Return sớm

~~~java
static int resultFromGuard(String input) {
    if ("yes".equals(input)) {
        return 1;
    }
    return 0;
}
~~~

Các kết quả đều là hằng, nhưng input quyết định đường return. Đây là luồng ảnh hưởng qua điều khiển.

### Số lượt vòng lặp

~~~java
static int iterations(int input) {
    int count = 0;

    while (count < input && count < 3) {
        count++;
    }

    return count;
}
~~~

`count` tăng bằng hằng `1`, nhưng **số lần tăng** do input quyết định. Khi phương thức hoàn thành bình thường, kết quả thuộc `{0,1,2,3}`, song vẫn phản ánh thông tin về input.

Một bộ phân tích CFG cần đưa ảnh hưởng của thân vòng qua **back edge**, cập nhật fact đến điểm cố định hoặc dùng một phương pháp tóm tắt vòng lặp tương đương.

### Exception và termination

~~~java
static String resultOrFailure(String input) {
    if ("fail".equals(input)) {
        throw new IllegalStateException("Rejected");
    }
    return "OK";
}
~~~

Ngay cả khi giá trị trả thành công luôn `"OK"`, input còn quyết định chương trình **trả về hay ném exception**. Nếu caller hoặc người dùng quan sát được điều đó, thông tin có thể bị tiết lộ qua kết quả điều khiển.

Các kênh thời gian, mức tiêu thụ tài nguyên và side channel khác không nhất thiết được mô hình đầy đủ bởi một taint checker dùng CFG thông thường.

## 14. Toán tử ba ngôi và short-circuit

~~~java
static String choose(boolean selection) {
    return selection ? "A" : "B";
}
~~~

`selection` quyết định giá trị trả về. Khi chuyển sang IR hoặc SSA, compiler có thể biểu diễn lựa chọn bằng các nhánh rồi nhập kết quả hoặc bằng thao tác chọn. Nếu analyzer chỉ xem hai hằng và bỏ qua **điều kiện chọn giá trị**, nó có thể mất phụ thuộc điều khiển.

~~~java
static boolean shouldRun(String input, boolean enabled) {
    return enabled && "run".equals(input);
}
~~~

`&&` đánh giá ngắn mạch: khi `enabled == false`, vế phải không được đánh giá. Một mô hình đúng cần biết các cạnh CFG có thể thực thi, thay vì giả định tất cả toán hạng luôn được gọi.

### Không phải cùng một kiểu phụ thuộc

Với `result = condition ? valueA : valueB`, analyzer cần phân biệt dữ liệu ảnh hưởng trực tiếp tới `valueA/valueB` và dữ liệu ảnh hưởng tới `condition`. Tùy câu hỏi bảo mật, có thể cần cả hai hoặc chỉ một loại.

## 15. Luồng qua callback và heap

~~~java
interface Operation {
    void run();
}

static void schedule(boolean selected, Operation operation) {
    if (selected) {
        operation.run();
    }
}
~~~

`selected` điều khiển **có gọi callback hay không**, dù không được truyền vào `run()`. Nếu `selected` từ nguồn ngoài và callback chứa thao tác bảo mật nhạy cảm, một rule kiểm soát hành động có thể cần xét control dependence qua call site này.

~~~java
final class Flags {
    boolean enabled;
}

static void setFlag(Flags flags, String external) {
    if ("enable".equals(external)) {
        flags.enabled = true;
    }
}
~~~

`external` không đi trực tiếp vào giá trị `true`, nhưng nó quyết định việc field có được ghi. Phân tích xuyên phương thức cần theo dõi **field sensitivity**, **alias**, callback và các điểm dùng tiếp theo để không làm mất ảnh hưởng qua trạng thái heap.

Việc một callback có thể chạy bất đồng bộ cũng làm thời điểm cập nhật state trở nên quan trọng. Một công cụ không mô hình hóa framework hoặc Executor có thể thiếu cả cạnh gọi lẫn đường điều khiển.

## 16. Validation, allowlist và authorization có vai trò riêng

### Validation giới hạn miền dữ liệu

~~~java
static int checkedPageSize(String text) {
    int requested = Integer.parseInt(text);
    if (requested < 1 || requested > 100) {
        throw new IllegalArgumentException("size out of range");
    }
    return requested;
}
~~~

Trên những đường trả bình thường, `requested` thuộc `[1,100]`. Đây là fact số học hữu ích cho các rule về giới hạn, nhưng không có nghĩa chuỗi `text` an toàn cho mọi sink.

### Allowlist chọn giá trị cố định

~~~java
static String chooseSortColumn(String input) {
    if ("created".equals(input)) {
        return "created_at";
    }
    return "id";
}
~~~

Kết quả thuộc tập hai identifier xác định. Đây là một cách thiết kế khác với việc nối nguyên input thành tên cột SQL. Dù vậy, cần xác minh các lựa chọn đều được phép theo chính sách ứng dụng và không suy luận chỉ từ `if`.

### Authorization không phải validation chuỗi

Kiểm tra chuỗi client gửi có bằng `"admin"` không **không chứng minh** người dùng có quyền quản trị. Nguồn quyền phải do hệ thống xác thực và chính sách đáng tin cậy cung cấp.

| Cơ chế | Mục tiêu | Không thay thế |
| --- | --- | --- |
| Validation | Định dạng, giá trị và phạm vi dữ liệu | Phân quyền chủ thể |
| Allowlist | Chỉ chấp nhận lựa chọn đã định | Kiểm tra quyền từng lựa chọn |
| Encoding/parameterization | Dữ liệu không bị hiểu như cú pháp sink | Quyền truy cập bản ghi/tài nguyên |
| Authorization | Chủ thể có quyền với hành động hoặc tài nguyên | Xử lý cú pháp an toàn cho SQL/HTML |

## 17. Kiểm tra tính khả thi của đường điều khiển

Một control-dependence edge có thể tồn tại trong CFG dù đường thực thi tương ứng **không khả thi**:

~~~java
static int impossibleBranch(int input) {
    int result = 0;

    if (input > 10) {
        if (input < 5) {
            result = 1;
        }
    }

    return result;
}
~~~

Để `result = 1` được chạy, phải có:

~~~text
input > 10 AND input < 5
~~~

Điều kiện này **UNSAT**. Vì vậy đoạn mã không có đường thực thi bình thường làm `result` thành `1`, dù một phép phân tích cấu trúc có thể nhìn thấy một nhánh gán.

Suy luận nhạy đường, khoảng giá trị hoặc SMT solver có thể loại bỏ đường không khả thi và giảm false positive. Nhưng chi phí tăng lên, đặc biệt với nhiều nhánh, vòng lặp hoặc lời gọi đa hình.

**Bài học:** Có **phụ thuộc điều khiển về cấu trúc** chưa đủ để chứng minh có một **luồng thông tin khả thi** theo ngữ nghĩa Java.

## 18. Chính sách thông tin và việc cho phép công bố có chủ đích

Trong kiểm soát bí mật, đôi khi hệ thống được phép công bố **một phần thông tin** đã xác định rõ, ví dụ trạng thái tổng quát thay vì dữ liệu nhạy cảm chi tiết. Khái niệm **declassification** mô tả việc cho phép công bố trong một chính sách cụ thể.

Trong phân tích integrity, **endorsement** có thể mô tả việc một nguồn chưa tin cậy được công nhận theo thủ tục kiểm chứng phù hợp.

Không nên hiểu nhầm:

- Đổi chuỗi thành Boolean không tự làm dữ liệu đáng tin.
- Trả một trong hai hằng không tự có nghĩa việc tiết lộ lựa chọn ấy được phép.
- Một annotation tự đặt tên `@Safe` không thay đổi runtime hoặc trở thành bằng chứng trừ khi có công cụ và contract hỗ trợ.
- Cách cho phép thông tin đi qua một boundary phải dựa trên **chính sách rõ ràng**, không phải suy đoán từ cấu trúc code.

Taint là công cụ **mô tả phụ thuộc**. Còn xác định phụ thuộc ấy được phép hay không là một câu hỏi **chính sách bảo mật**.

## 19. Lựa chọn độ nhạy phù hợp với rủi ro

| Cách làm | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Chỉ theo explicit flow | Nhanh, hiệu quả cho nhiều rule injection theo nội dung | Có thể bỏ qua ảnh hưởng qua việc chọn nhánh/hành động |
| Theo mọi implicit flow | Bao phủ nhiều phụ thuộc hơn | Dễ gắn taint cho các hằng và tạo false positive |
| Theo control influence tại sink quan trọng | Tập trung vào tác động bảo mật | Cần model sink, quyền và callback chính xác |
| Path-sensitive + value analysis | Loại đường mâu thuẫn, chứng minh giá trị chỉ thuộc allowlist | Tốn tài nguyên, có thể timeout |
| Interprocedural + summaries | Theo dõi qua nhiều phương thức và thư viện | Phụ thuộc call graph, classpath và contract |
| Rule chuyên biệt authorization | Kiểm tra quyết định quyền và đường tới hành động | Cần biết mô hình identity/policy của ứng dụng |

Một công cụ chỉ báo taint tường minh có thể rất tốt cho mục tiêu được thiết kế. Thiếu báo cáo implicit flow không nhất thiết là bug của công cụ; điều quan trọng là **biết phạm vi rule** và bổ sung kiểm tra cho những rủi ro ngoài phạm vi đó.

Ngược lại, một rule tự nhận kiểm tra **tính bảo mật dòng thông tin** cần xác định nó đã bao phủ explicit, implicit, exception/termination và các kênh liên quan ở mức nào.

## 20. Đọc kết quả analyzer trong IDE, build và CI

Khi nhận finding hoặc khi nghi ngờ một đường lỗi không được báo, hãy kiểm tra:

1. **Source nào được đánh dấu?** HTTP request, file, API hoặc trạng thái bí mật?
2. **Thuộc tính an toàn là gì?** Injection, kiểm soát quyền, tiết lộ dữ liệu, giới hạn số học?
3. **Sink nào liên quan?** Tham số SQL, đường dẫn, HTML, gọi thao tác nhạy cảm hay kết quả công khai?
4. **Có explicit data path không?** Phép gán, biểu thức, argument, return, field, alias?
5. **Có control dependence không?** Source quyết định nhánh, vòng, return hoặc callback?
6. **Đường có khả thi không?** Guard có mâu thuẫn, giá trị có bị giới hạn không?
7. **Sanitizer hoặc authorization có đúng ngữ cảnh?** `trim` không thay thế parameter binding SQL.
8. **Model thư viện/framework có đủ không?** Reflection, callback và dependency injection có được xét?
9. **Tool có hỗ trợ implicit flow trong rule này không?** Hay chỉ theo value propagation?
10. **Có giới hạn độ bao phủ?** Timeout, call depth, path budget, classpath thiếu hoặc UNKNOWN?

### Hai mẫu trace cần phân biệt

Trace dữ liệu tường minh:

~~~text
Source: request parameter "name" (untrusted)
 -> local userName
 -> copied
 -> query by string concatenation
 -> Statement.executeQuery(query)
Finding: possible SQL injection
Reason: input contributes to SQL syntax
~~~

Trace ảnh hưởng điều khiển:

~~~text
Source: client-provided role (untrusted)
 -> comparison role == "admin"
 -> branch selects allowed = true
 -> authorization decision
Observation: the decision depends on an untrusted claim
Further check: is trusted authorization performed elsewhere?
~~~

Hai trace phục vụ **hai rule khác nhau**. Không nên tự động chuyển trace thứ hai thành cảnh báo SQL injection khi không có SQL sink.

### Những khác biệt môi trường cần xem

Kết quả phân tích có thể khác giữa IDE và CI do **phiên bản JDK, classpath, bộ rule, source/sink models, model callback, annotation, entry points, ngân sách solver và timeouts**. Giảm số warning không chứng minh cải thiện chính xác nếu công cụ bỏ qua nhiều đường do timeout.

Nên đối chiếu finding có bằng chứng và theo dõi **false positive, false negative, coverage và chi phí** theo loại rủi ro.

## 21. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Không gán `result = input` thì result độc lập input.” | Result vẫn có thể phụ thuộc điều kiện nhánh đọc input. |
| “Mọi biến phụ thuộc input đều nguy hiểm.” | Nguy cơ tùy loại phụ thuộc, miền giá trị và sink. |
| “Mọi `if` đọc untrusted input là lỗi.” | Rẽ nhánh theo input là bình thường; vấn đề là hành động/chính sách. |
| “Implicit flow chỉ quan trọng với secret.” | Cũng ảnh hưởng authorization và việc chọn hành động. |
| “Input chọn hai hằng là SQL injection.” | Không tự động; cần xem cú pháp tại SQL sink. |
| “`trim()` là sanitizer cho mọi ngữ cảnh.” | Không; biện pháp bảo vệ phải phù hợp sink. |
| “Một chuỗi client ghi `admin` là bằng chứng đủ quyền.” | Cần xác thực và phân quyền phía server. |
| “Tăng implicit-taint toàn cục chắc chắn chính xác hơn.” | Có thể tăng false positive và chi phí. |
| “Không thấy finding tức là không có luồng nguy hiểm.” | Có thể do rule không theo implicit flow, model hoặc coverage thiếu. |

## 22. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Luồng tường minh

~~~java
String copied = input;
String message = "prefix:" + copied;
~~~

**Hỏi:** `message` chịu ảnh hưởng của `input` theo kiểu nào?

**Đáp án:** **Explicit flow**: input là nguồn của copied và là toán hạng của phép nối chuỗi tạo message.

### Bài 2. Điều kiện quyết định giá trị

~~~java
int flag = 0;
if ("ok".equals(input)) flag = 1;
return flag;
~~~

**Hỏi:** Có `flag = input` không? Kết quả có phụ thuộc input không?

**Đáp án:** Không có phép gán trực tiếp, nhưng kết quả phụ thuộc input do việc có thực hiện `flag = 1` hay không. Đây là ảnh hưởng **qua điều khiển**.

### Bài 3. Chọn cột bằng allowlist

~~~java
String column = "id";
if ("created".equals(input)) column = "created_at";
~~~

**Hỏi:** Có thể kết luận SQL injection chỉ từ đoạn này không?

**Đáp án:** Không. `column` chỉ nhận hai identifier cố định. Cần xem chúng có hợp lệ trong ngữ cảnh và có rủi ro khác ở sink không.

### Bài 4. Quyền quản trị

~~~java
boolean allowed = false;
if ("admin".equals(roleFromRequest)) allowed = true;
~~~

**Hỏi:** Vì sao cần kiểm tra thêm?

**Đáp án:** Nếu role do client tự khai báo, quyết định allowed dựa trên nguồn không tin cậy. Phải kiểm tra quyền từ hệ thống danh tính và chính sách đáng tin.

### Bài 5. Giá trị luôn giống nhau

~~~java
if ("A".equals(input)) return "OK";
return "OK";
~~~

**Hỏi:** Nội dung kết quả có thay đổi theo input không?

**Đáp án:** Không, giá trị trả luôn `"OK"`. Lan pc-taint quá thô có thể báo thừa nếu không tận dụng suy luận hằng.

### Bài 6. Đường bất khả thi

~~~java
if (x > 10) {
    if (x < 5) result = 1;
}
~~~

**Hỏi:** Có đường thực thi phép gán không?

**Đáp án:** Không. `x > 10 ∧ x < 5` là `UNSAT`. Control dependence cấu trúc chưa chứng minh đường khả thi.

### Bài 7. Return sớm

~~~java
if ("yes".equals(input)) return 1;
return 0;
~~~

**Hỏi:** Kiểu phụ thuộc là gì?

**Đáp án:** Input chọn đường return, tạo **implicit/control-dependent flow**.

### Bài 8. Callback không có tham số

~~~java
if (enabledFromRequest) callback.run();
~~~

**Hỏi:** Input có thể ảnh hưởng callback không?

**Đáp án:** Có, nó quyết định callback có chạy hay không. Muốn kết luận có lỗi cần biết callback làm gì và có yêu cầu quyền không.

### Bài 9. Toán tử Boolean

~~~java
boolean show = "public".equals(input);
~~~

**Hỏi:** Có nên coi `show` tương đương một chuỗi tùy ý do user nhập không?

**Đáp án:** Không. Đây là kết quả Boolean từ một phép so sánh có dữ liệu nguồn, không phải chuỗi mang cú pháp input. Cần model loại giá trị và sink.

### Bài 10. Short-circuit

~~~java
boolean result = enabled && "run".equals(input);
~~~

**Hỏi:** Khi `enabled == false`, vế phải được đánh giá không?

**Đáp án:** Không. Java dùng short-circuit; CFG cần mô hình đúng đường đánh giá.

### Bài 11. Điều kiện vòng lặp

~~~java
int count = 0;
while (count < input && count < 3) count++;
return count;
~~~

**Hỏi:** Vì sao count phụ thuộc input dù chỉ cộng hằng `1`?

**Đáp án:** Input quyết định **số lượt lặp**; số lượt tăng quyết định kết quả cuối.

### Bài 12. Chọn phân tích theo mục tiêu

**Hỏi:** Một rule tìm ghép tham số HTTP vào câu SQL trong cùng phương thức có luôn cần implicit-flow analysis toàn chương trình không?

**Đáp án:** Không. Explicit-taint analysis với source/sink model đúng thường đủ để phát hiện đường ghép chuỗi. Implicit flow quan trọng hơn khi chính lựa chọn hành động, điều kiện quyền hoặc thông tin rò qua nhánh là thuộc tính cần xem.

## 23. Ghi nhớ

**Explicit flow** truyền thông tin qua phép gán, biểu thức, tham số, return và heap. **Implicit flow** truyền ảnh hưởng qua điều kiện chọn nhánh, đường return, vòng lặp, exception hoặc việc kích hoạt callback. Một analyzer chỉ duyệt các data-dependence edge có thể bỏ sót ảnh hưởng điều khiển, trong khi một analyzer gắn taint cho mọi control-dependence edge có thể báo thừa.

Ảnh hưởng đầu vào **không tự đồng nghĩa lỗ hổng**. Dữ liệu client được đưa vào cú pháp SQL khác với việc client chọn một trong hai hằng; việc tiết lộ một bit secret khác với việc cho phép thao tác quản trị dựa trên claim tự khai. Muốn kết luận cần đối chiếu **trust boundary, loại rủi ro, CFG, control dependence, khả thi đường đi, miền giá trị, source/sink/authorization model và giới hạn công cụ**.

Khi đọc finding Java trong IDE, build hoặc CI, hãy hỏi: **“Giá trị ngoài đã đi trực tiếp đến sink, hay nó chỉ quyết định nhánh hoặc hành động? Analyzer có theo dõi kiểu phụ thuộc ấy và có bằng chứng rủi ro phù hợp không?”** Đó là cách nhận diện cả false positive và các nguy cơ bị bỏ sót khi phân tích dữ liệu không tin cậy.
