# Tại sao kiểm tra bằng tên hoặc biểu thức chính quy có thể không đủ

Trong phân tích tĩnh Java, có một cách kiểm tra rất hấp dẫn vì đơn giản: tìm tên hàm, tên biến hoặc một chuỗi ký tự bằng `grep` hay biểu thức chính quy (*regular expression*, **regex**). Ví dụ: tìm mọi dòng chứa `==`, `password`, `executeQuery` hoặc `close()`, sau đó coi những dòng khớp là vấn đề. Cách làm này có ích cho tìm kiếm nhanh, nhưng thường **không đủ bằng chứng để kết luận chương trình có lỗi**.

Lý do là mã nguồn có nhiều lớp ý nghĩa. Văn bản chỉ cho biết ký tự đã viết; **cú pháp** cho biết những ký tự đó tạo thành cấu trúc nào; **kiểu và ngữ nghĩa** cho biết biểu thức tham chiếu đến đối tượng, phương thức, giá trị và hành vi nào; **luồng điều khiển và dữ liệu** cho biết điều gì có thể xảy ra qua các đường thực thi.

Trong chương **Kiểu và ngữ nghĩa**, bài này giải thích vì sao các bộ phân tích tĩnh mã nguồn và bytecode cần đi xa hơn phép khớp chuỗi, đồng thời chỉ ra những trường hợp regex vẫn là lựa chọn hợp lý. Đây là nền tảng để hiểu cảnh báo Java, nhận diện *false positive/false negative* và chọn công cụ phù hợp cho IDE, build và CI.

## 1. Bốn mức quan sát một chương trình

Để đánh giá một luật, hãy hỏi: **Bằng chứng tối thiểu nào phải được biết để kết luận chính xác?**

| Mức quan sát | Công cụ biết gì? | Ví dụ câu hỏi có thể trả lời | Điều chưa chắc biết |
| --- | --- | --- | --- |
| **Văn bản/tên** | Chuỗi ký tự, token hoặc mẫu regex | Có xuất hiện chữ `password` hoặc `==` không? | Chữ đó nằm trong comment, literal hay biểu thức? |
| **Cú pháp (AST)** | Cấu trúc câu lệnh, biểu thức, toán tử và vị trí | Có phép so sánh `==` giữa hai biểu thức không? | Hai biểu thức có kiểu gì; phép so sánh có đúng mục đích không? |
| **Kiểu, tên định danh, hợp đồng API** | Symbol được tham chiếu, kiểu của toán hạng, overload được chọn | `remove(1)` đang gọi overload theo chỉ số hay theo đối tượng? | Giá trị có thể `null` hoặc bị thay đổi trên nhánh nào? |
| **Ngữ nghĩa qua luồng thực thi** | Nhánh khả thi, phép gán, giá trị đến điểm sử dụng, lời gọi giữa các hàm | Dữ liệu HTTP có thể đến lệnh SQL không; tài nguyên có thể bị bỏ mở không? | Không phải lúc nào cũng mô hình hóa đầy đủ reflection, native code hoặc trạng thái ngoài tiến trình |

Sơ đồ tổng quan:

```mermaid
flowchart TD
    A["Mã Java / bytecode"] --> B["Nhận diện token / mẫu văn bản"]
    A --> C["Phân tích cú pháp / AST"]
    C --> D["Phân giải tên và kiểu"]
    D --> E["CFG, dataflow, mô hình hợp đồng"]
    E --> F["Đánh giá điều kiện lỗi / cảnh báo"]
    B --> G["Kết quả tìm kiếm / heuristic"]
```

Sơ đồ này minh họa **lượng thông tin cần thiết tăng dần**, không phải quy trình bắt buộc của mọi công cụ. Luật quy ước tên có thể dừng ở token hoặc AST; một luật cần theo dõi dữ liệu phải đi sâu hơn. Kết quả tìm kiếm heuristic vẫn hữu ích, nhưng cần phân biệt rõ với bằng chứng về lỗi.

## 2. Tên trùng nhau không đồng nghĩa cùng ý nghĩa

### 2.1. Một tên biến có thể chỉ các thực thể khác nhau

```java
class Counter {
    private int size = 5;

    void increase(int size) {
        this.size += size;
    }
}
```

Văn bản có nhiều lần xuất hiện `size`, nhưng `this.size` là **trường của đối tượng**, còn `size` không có tiền tố là **tham số** của `increase`. Sau khi gọi `increase(3)`, trường tăng từ `5` lên `8`. Một cách kiểm tra chỉ đếm hoặc thay tất cả từ `size` không thể biết hai lần xuất hiện đó thuộc hai symbol khác nhau.

Việc **phân giải tên** (*name resolution*) cần xem phạm vi (*scope*), khai báo, phép truy cập thành viên và đôi khi thông tin import. Một bộ phân tích chính xác phải biết mỗi lần sử dụng tên đang trỏ đến khai báo nào.

Vấn đề tương tự xuất hiện với tên phương thức ở nhiều lớp:

```java
class Cache {
    void clear() {
        // Xóa dữ liệu cache.
    }
}

class Form {
    void clear() {
        // Xóa dữ liệu đang nhập của biểu mẫu.
    }
}
```

Cả hai đều có tên `clear`, nhưng chúng không có cùng hợp đồng hay cùng rủi ro. Một luật tìm tên `clear` có thể tìm ứng viên; muốn biết có đang xóa dữ liệu quan trọng, công cụ cần xác định **đối tượng nhận**, **phương thức đích** và **ngữ cảnh sử dụng**.

### 2.2. Overload có thể thay đổi hoàn toàn hành vi

Ví dụ Java với `List<Integer>`:

```java
import java.util.ArrayList;
import java.util.List;

class RemoveExample {
    static void demo() {
        List<Integer> values = new ArrayList<>(List.of(10, 20, 30));

        values.remove(1);                  // remove(int index): xóa phần tử 20.
        values.remove(Integer.valueOf(1)); // remove(Object): tìm và xóa giá trị 1.
    }
}
```

Hai lời gọi có cùng tên `remove`, nhưng lời gọi đầu có đối số kiểu `int`, chọn `remove(int index)`; lời gọi sau có đối số kiểu `Integer`, chọn `remove(Object o)`. Sau lời gọi đầu, danh sách là `[10, 30]`; lời gọi thứ hai không tìm thấy giá trị `1`, nên không xóa thêm phần tử nào.

Regex tìm `remove(` hoặc thậm chí `remove(1)` có thể giúp định vị, nhưng **không thay được việc phân giải overload** dựa trên kiểu tĩnh, boxing/unboxing và quy tắc chọn phương thức của Java.

### 2.3. Tên hàm giống API nhạy cảm chưa đủ để báo lỗ hổng

```java
class ReportPrinter {
    void execute(String reportName) {
        System.out.println("Generating: " + reportName);
    }
}
```

Một luật tìm tên `execute` hoặc `exec` có thể đưa ra cảnh báo nguy hiểm liên quan đến thực thi lệnh. Trong ví dụ này, `ReportPrinter.execute` chỉ ghi thông tin ra console; **tên không tạo thành hành vi thực thi hệ điều hành**.

Muốn nhận diện việc chạy lệnh, cần xác định chính xác API đích, chẳng hạn `ProcessBuilder.start()` hoặc API chạy tiến trình tương đương, rồi xem dữ liệu và cách xây dựng các đối số. Với lời gọi phương thức ảo, còn có vấn đề **dynamic dispatch**: kiểu khai báo và kiểu đối tượng thực tế có thể làm đích gọi khác nhau. Việc suy luận qua thứ bậc lớp và các đích gọi khả dĩ là một phần của phân tích tĩnh có ngữ nghĩa.

## 3. Vì sao regex không hiểu đầy đủ cú pháp Java?

Regex rất mạnh khi tìm các mẫu văn bản **cục bộ và có hình dạng xác định**. Tuy nhiên, Java có cấu trúc lồng nhau, chuỗi escape, comment, text block, generic, annotation, lambda, biểu thức nhiều dòng và nhiều cách viết tương đương. Regex chỉ xem dòng hoặc chuỗi văn bản sẽ dễ nhầm lẫn giữa mã thực thi và phần mô tả mã.

### 3.1. Mẫu trùng trong comment và string literal

```java
class Notes {
    // TODO: review Runtime.getRuntime().exec(userInput)
    String guide = "Example: close() should run after read()";

    void close() {
        System.out.println("A harmless application method");
    }
}
```

Tìm `exec(` có thể khớp ví dụ bên trong comment; tìm `close()` có thể khớp nội dung literal hoặc lời khai báo hàm ứng dụng. Không trường hợp nào tự chứng minh rằng một lệnh hệ điều hành thực sự được gọi hoặc tài nguyên Java đã được đóng.

Một lexer (*bộ phân tích từ vựng*) có thể phân biệt comment/literal với token chương trình. Parser (*bộ phân tích cú pháp*) đi thêm một bước để biết `close()` là **khai báo**, **lời gọi**, hoặc **đoạn chữ trong literal**.

### 3.2. Cấu trúc lồng nhau, xuống dòng và nhiều dạng viết

```java
String result = compute(
    normalize(input),
    fallback("N/A", otherValue)
);
```

Một regex đơn giản tìm `compute\([^)]*\)` dừng ở dấu `)` đầu tiên sau `input` và không nhận ra đầy đủ các đối số. Đây là khó khăn chung khi muốn nhận diện **ngoặc lồng nhau với độ sâu tùy ý** chỉ bằng các mẫu regex thông thường. Các engine có tính năng mở rộng đặc thù có thể hỗ trợ một số dạng lồng nhau, nhưng cách đó vẫn không tự cung cấp kiểu, phạm vi tên và ngữ nghĩa Java.

Ngay cả khi khớp chính xác hình dạng cú pháp, những cách viết tương đương cũng dễ làm mẫu bị bỏ sót:

```java
String a = user == null ? "unknown" : user.trim();

String b;
if (user == null) {
    b = "unknown";
} else {
    b = user.trim();
}
```

Hai đoạn đều chuẩn hóa `null` thành chuỗi `unknown` trong tình huống minh họa, nhưng biểu thức ba ngôi và cấu trúc `if/else` rất khác nhau về văn bản. Một analyzer dùng AST/CFG có thể xử lý các cấu trúc này bằng các phép chuyển đổi hoặc luật luồng điều khiển tương đương.

### 3.3. Mẫu có từ khóa chưa phải phép kiểm chứng

```java
String message = "Your password has been changed";
logger.info(message);
```

Việc xuất hiện từ `password` không chứng minh dữ liệu bí mật bị ghi log: ví dụ chỉ tạo thông báo trạng thái. Ngược lại:

```java
String token = loadAccessToken();
logger.info("value={}", token);
```

Nếu `loadAccessToken()` trả thông tin bí mật thì log có thể làm lộ dữ liệu, dù không xuất hiện chữ `password`. Phát hiện trường hợp thứ hai có thể cần hiểu **nguồn dữ liệu nhạy cảm**, nơi dữ liệu được đưa đến và hợp đồng của API logging; phụ thuộc tên biến đơn thuần sẽ dễ bỏ sót.

> **Ranh giới quan trọng:** Các ví dụ trên không nói rằng mọi cảnh báo dựa trên tên đều vô giá trị. Chúng cho thấy tên/mẫu chỉ thường là **dấu hiệu để xem xét**, còn việc kết luận đúng sai cần đủ ngữ cảnh theo mục tiêu kiểm tra.

## 4. Kiểu quyết định cách diễn giải cùng một toán tử

Xét hai phép so sánh sử dụng chính xác ký tự `==`:

```java
enum OrderStatus {
    NEW, PAID
}

class ComparisonExample {
    static boolean sameStatus(OrderStatus left, OrderStatus right) {
        return left == right; // So sánh enum: thông dụng và đúng ngữ nghĩa.
    }

    static boolean sameText(String left, String right) {
        return left == right; // So sánh danh tính String, không so nội dung.
    }
}
```

`OrderStatus` là enum; so sánh bằng `==` kiểm tra đúng giá trị hằng enum. Với `String`, nếu mục đích nghiệp vụ là **so sánh nội dung**, dùng `==` có thể sai khi hai chuỗi có ký tự giống nhau nhưng là hai đối tượng khác nhau. Chẳng hạn:

```java
String first = new String("PAID");
String second = "PAID";

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Để xử lý được cả `null` trong trường hợp so nội dung với hằng, có thể dùng `"PAID".equals(value)`. Nếu hai biến đều có thể `null` và cần so nội dung, `Objects.equals(left, right)` là một lựa chọn.

Một luật regex kiểu “cứ gặp `==` thì cảnh báo” sẽ tạo false positive với enum, `int` và cả trường hợp chủ đích kiểm tra danh tính đối tượng. Một luật tốt hơn phải biết **kiểu toán hạng** và đôi khi cả **hợp đồng nghiệp vụ**. Cùng toán tử nhưng ý nghĩa phụ thuộc loại dữ liệu.

### Kiểu generic và điều gì thực sự được kiểm tra

```java
List<String> names = new ArrayList<>();
names.add("Ada");
String firstName = names.get(0);
```

Ở mã nguồn, kiểu generic giúp trình biên dịch kiểm tra rằng `names.add(42)` là không hợp lệ. Trong bytecode JVM, nhiều thông tin generic được thực hiện thông qua **type erasure**, còn metadata chữ ký generic có thể được ghi kèm trong class file. Vì thế analyzer chỉ nhìn một dạng lệnh bytecode mà không xét thông tin kiểu/metadata liên quan có thể thiếu một số ràng buộc có ở mã nguồn.

Tương tự, **boxing/unboxing**, ép kiểu, overload, kế thừa và giao diện làm cho việc kiểm tra Java bằng chữ viết của một tên hoặc toán tử trở nên thiếu đáng tin. Bộ phân tích cần xác định symbol và kiểu có thể có ở từng vị trí.

## 5. AST cũng chưa đủ khi lỗi phụ thuộc luồng điều khiển

AST biết cấu trúc lệnh `if` và lời gọi `.length()`, nhưng việc nhận biết lỗi null thường còn yêu cầu suy luận đường đi.

```java
static int length(String text) {
    if (text == null) {
        System.out.println("missing");
    }
    return text.length();
}
```

Chỉ tìm `.length()` là không đủ: phải xem có đường đi nào giữ `text == null` vẫn tới lời gọi. Đồ thị luồng điều khiển (*CFG*) thể hiện nhánh `null` vẫn rơi xuống dòng `return`:

```mermaid
flowchart TD
    A["Nhận text"] --> B{"text == null?"}
    B -->|Đúng| C["Ghi log"]
    B -->|Sai| D["Gọi text.length()"]
    C --> D
    D --> E["Có thể NPE"]
```

Có thể sửa nếu hợp đồng cho phép `null` đại diện cho dữ liệu trống:

```java
static int length(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

### 5.1. Có kiểm tra null vẫn có thể không an toàn

Một tình huống dễ làm sai luật chỉ dựa trên sự **xuất hiện** của `if (value != null)`:

```java
static int lengthAfterReload(String value, boolean reload) {
    if (value == null) {
        return 0;
    }

    if (reload) {
        value = null;
    }

    return value.length(); // NPE khi reload == true.
}
```

Regex tìm điều kiện `value == null` trước `.length()` có thể đánh dấu “đã kiểm tra” và bỏ sót lỗi. Bộ phân tích luồng dữ liệu phải theo dõi **trạng thái của biến tại từng điểm**, kể cả phép gán lại sau điều kiện bảo vệ. Đây là sự khác biệt giữa đọc danh sách từ khóa và hiểu giá trị có thể đến điểm dùng.

### 5.2. Nhánh ngắn mạch làm thay đổi sự an toàn

```java
static boolean hasValue(String value) {
    return value != null && !value.isEmpty();
}
```

Trong Java, vế phải của `&&` chỉ chạy khi vế trái đúng. Khi gọi `value.isEmpty()`, `value` đã được kiểm tra khác null trên đường đi đó. Một mẫu regex nhận ra `value.isEmpty()` rồi cảnh báo NPE sẽ là **false positive**. Để kết luận, bộ phân tích phải giữ ngữ nghĩa đánh giá ngắn mạch và cập nhật miền nullability trên các cạnh CFG.

### 5.3. Đường ngoại lệ cũng là đường thực thi

```java
static String readFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Có dòng `close()` sau khi mở tài nguyên nhưng `readLine()` có thể ném `IOException` khiến lệnh đóng bị bỏ qua. Luật “thấy từ `close` là an toàn” là không đủ. Phân tích tài nguyên cần hiểu API, quyền sở hữu và các **cạnh ngoại lệ**; cách sửa thường phù hợp là:

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`try-with-resources` bảo đảm gọi `close()` theo cấu trúc ngôn ngữ, kể cả khi có ngoại lệ sau khi mở thành công. Điều đó không có nghĩa thao tác đóng không bao giờ phát sinh ngoại lệ riêng.

## 6. Từ tên biến đến luồng dữ liệu: ví dụ SQL injection

Trong bảo mật, hai tình huống mã trông gần giống nhau có thể có mức độ rủi ro khác hẳn. Luật dựa trên regex tìm chuỗi `SELECT`, `executeQuery` hoặc `+` không đủ để phân biệt **giá trị đầu vào** và **cấu trúc câu SQL**.

Ví dụ dưới đây giả định có thư viện Jakarta Servlet và các import cần thiết từ `jakarta.servlet.http` và `java.sql`.

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = makeQuery(name);

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}

static String makeQuery(String name) {
    return "SELECT id FROM users WHERE name = '" + name + "'";
}
```

Ở đây, muốn xác nhận đường nguy hiểm, công cụ phải hiểu:

1. `request.getParameter("name")` là **nguồn** (*source*) của dữ liệu bên ngoài.
2. Giá trị đó được truyền qua tham số `name` của `makeQuery`.
3. Hàm `makeQuery` ghép dữ liệu vào văn bản SQL và trả lại chuỗi.
4. Chuỗi cuối cùng đi vào **điểm sử dụng nhạy cảm** (*sink*) `Statement.executeQuery`.

```mermaid
flowchart LR
    A["HTTP request: source"] --> B["Biến name"]
    B --> C["makeQuery(name)"]
    C --> D["Ghép chuỗi SQL"]
    D --> E["Statement.executeQuery: sink"]
```

Đây là trường hợp một công cụ **taint analysis liên thủ tục** có thể phát hiện nếu có mô hình API và luồng dữ liệu phù hợp. Một regex tìm tên `name` hoặc `executeQuery` không nối được các bước trung gian. Cũng không thể suy ra rằng một hàm bất kỳ tên `sanitizeName` thực sự loại bỏ mọi nguy cơ; hiệu quả phụ thuộc **hành vi của hàm, loại sink và ngữ cảnh dữ liệu**.

Với giá trị điều kiện SQL, giải pháp thông dụng là tham số hóa:

```java
static void findUser(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    String sql = "SELECT id FROM users WHERE name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` tách **giá trị tham số** khỏi cấu trúc SQL. Đối với tên bảng hoặc tên cột động, placeholder `?` thông thường không thay cho định danh SQL; cần chọn định danh từ một danh sách cho phép. Để đánh giá đúng, công cụ phải phân biệt `Statement.executeQuery(String)` với đường sử dụng tham số của `PreparedStatement`, thay vì chỉ tìm từ `executeQuery` rồi báo lỗi.

Một scanner chỉ dựa trên hình dạng cú pháp vẫn có thể phát hiện mẫu ghép chuỗi đáng nghi, rất hữu ích như **tín hiệu sơ bộ**. Nhưng cảnh báo đáng tin về đường dữ liệu từ HTTP tới SQL thường cần phân giải lời gọi và theo dõi giá trị qua nhiều vị trí.

## 7. Tên API và annotation là hợp đồng, không phải bằng chứng tuyệt đối

Thông tin kiểu và hợp đồng có thể bổ sung những điều không nhìn thấy từ tên biến. Ví dụ:

```java
static String valueOf(Map<String, String> values, String key) {
    return values.get(key);
}

static int readLength(Map<String, String> values, String key) {
    return valueOf(values, key).length();
}
```

Theo hợp đồng `Map.get`, kết quả có thể `null` nếu khóa không tồn tại (hoặc map cho phép giá trị null). Cảnh báo NPE ở `readLength` liên quan đến **hợp đồng trả về của API** và **giá trị truyền qua phương thức** `valueOf`, dù cả hai hàm không có tên `nullable`, `unsafe` hay `null`.

Nếu dự án dùng một checker có hiểu annotation nullability, nó có thể diễn giải chữ ký kiểu như `@Nullable String` hoặc `@NonNull String` theo quy ước của checker đó. Nhưng chỉ gắn tên `@NonNull` trong mã **không tự chứng minh** mọi đường thực thi đều tuân thủ hợp đồng; phải có công cụ/kiểm tra tương ứng và mô hình hợp lệ.

Với code dùng reflection hoặc thư viện động, việc phân giải tên/phương thức còn khó hơn:

```java
Method method = target.getClass().getMethod(methodName);
method.invoke(target);
```

`methodName` có thể được tạo khi chạy. Một bộ phân tích tĩnh không biết chắc giá trị đó có thể không xác định được chính xác phương thức được gọi. Phân tích quá hẹp có thể **bỏ sót lỗi**; phân tích bảo thủ xét nhiều đích gọi có thể **tăng cảnh báo sai**.

Đối với bytecode, các vấn đề như dynamic dispatch, `invokedynamic`, generic type erasure, metadata và lớp được nạp động cũng giới hạn lượng ngữ nghĩa analyzer có thể biết. Vì vậy, việc chuyển từ regex sang AST/kiểu/CFG làm tăng độ tin cậy nhưng **không biến phân tích tĩnh thành chứng minh hoàn hảo cho mọi chương trình**.

## 8. False positive và false negative do thiếu ngữ nghĩa

| Quy tắc đơn giản | Ví dụ false positive | Ví dụ false negative | Thông tin cần bổ sung |
| --- | --- | --- | --- |
| “Có `==` là sai” | So sánh hai giá trị enum hoặc `int` | So sánh `String` sai được viết qua helper khó tìm | Kiểu toán hạng, mục đích so sánh |
| “Có chữ `password` là lộ bí mật” | Log chuỗi thông báo “password updated” | Log token bí mật đặt tên `value` | Source của bí mật, luồng dữ liệu, sink logging |
| “Có `close()` là đã đóng tài nguyên” | `close()` thuộc lớp ứng dụng không phải tài nguyên | Thoát qua ngoại lệ trước khi đóng | Loại tài nguyên, quyền sở hữu, đường đi ngoại lệ |
| “Có kiểm tra null trước lời gọi thì an toàn” | Nhận nhầm trường hợp giá trị bị gán lại | Bỏ sót null qua helper/field khác | CFG, trạng thái giá trị, alias, hợp đồng API |
| “Mọi `executeQuery` đều injection” | Truy vấn hằng số hoặc `PreparedStatement` được tham số hóa | SQL độc hại được tạo qua nhiều hàm | Phân giải API, source/sink, dataflow liên thủ tục |

**False positive** là công cụ cảnh báo lỗi không tồn tại dưới các điều kiện mà chương trình thực sự bảo đảm. **False negative** là lỗi có thật nhưng công cụ không phát hiện. Phân tích thiếu ngữ nghĩa có thể tạo ra cả hai loại. Đặc biệt, **không có cảnh báo không có nghĩa chương trình được chứng minh an toàn**.

Khi xem một cảnh báo, hãy làm theo thứ tự:

1. **Đọc quy tắc đang giả định điều gì.** Nó tìm tên/token, mẫu AST, loại API cụ thể hay luồng dữ liệu?
2. **Xác nhận symbol và kiểu.** Tên phương thức tham chiếu đến overload nào? Toán hạng là primitive, enum, `String` hay đối tượng khác?
3. **Kiểm tra đường thực thi.** Có nhánh ngắn mạch, gán lại, ngoại lệ hoặc trạng thái heap nào làm thay đổi kết luận?
4. **Đối chiếu hợp đồng và nguồn dữ liệu.** Điều kiện đầu vào, dữ liệu nhạy cảm và API đích có đúng như công cụ mô hình hóa không?
5. **Sửa hành vi có nguy cơ**, rồi chạy test và phân tích lại. Nếu thật sự là false positive, ghi rõ bằng chứng trước khi suppress ở phạm vi hẹp.

## 9. Khi nào regex vẫn là công cụ phù hợp?

Không cần dùng parser hay phân tích luồng dữ liệu cho mọi việc. Regex hoặc phép tìm kiếm tên thường **đúng công cụ cho mục tiêu tìm văn bản**:

- Tìm vị trí xuất hiện tên API cũ để chuẩn bị migration, sau đó review kết quả.
- Kiểm tra mẫu tên đơn giản trên văn bản đã biết ngữ cảnh, như quy ước tên file hoặc một định dạng cấu hình ổn định.
- Quét nhanh từ khóa `TODO`, `FIXME`, mã lỗi hoặc dấu hiệu cần điều tra.
- Tạo danh sách ứng viên để một bước phân tích AST/kiểu kiểm tra tiếp.

Regex là lựa chọn kém phù hợp nếu nhiệm vụ đòi hỏi **xác nhận hành vi Java**: đối số nào được overload chọn, một giá trị có thể null trên đường đi nào, liệu dữ liệu không tin cậy đi đến sink, hay có đường ngoại lệ không đóng tài nguyên.

Một chiến lược thực dụng là **lọc thô rồi kiểm tra sâu**: tìm kiếm văn bản để giảm tập ứng viên, phân tích cú pháp và ngữ nghĩa để quyết định có cảnh báo hay không. Cách làm này chỉ hợp lệ nếu bước lọc thô **không loại bỏ** những dạng mã mà luật cần phát hiện. Ví dụ, lọc chỉ theo tên biến `password` sẽ luôn bỏ sót một bí mật có tên `token` dù bước phân tích phía sau tốt đến đâu.

### Lựa chọn công cụ Java theo nhu cầu

| Nhu cầu | Thông tin thường cần | Hướng công cụ phù hợp |
| --- | --- | --- |
| Định dạng, một số quy ước đặt tên | Token, AST hoặc cấu trúc tệp | Regex/tìm kiếm, Checkstyle và các quy tắc cú pháp phù hợp |
| Mẫu lỗi theo biểu thức và kiểu | AST + kiểu + symbol | Kiểm tra compiler, PMD, Error Prone hoặc rule chuyên biệt tùy phiên bản/cấu hình |
| Lỗi có đường đi qua phép gán/nhánh | CFG + dataflow, trạng thái trừu tượng | Analyzer có engine dataflow, phân tích bytecode hoặc checker tương ứng |
| Hợp đồng nullability, sở hữu và API | Kiểu, annotation, lời gọi, mô hình thư viện | Checker Framework, NullAway hoặc công cụ có kiểm tra hợp đồng phù hợp |
| Nguy cơ bảo mật liên thủ tục | Source, propagation, sink, call graph, mô hình API | Công cụ có taint analysis liên thủ tục đã cấu hình cho nền tảng đang dùng |

Các tên công cụ là **ví dụ về hướng tiếp cận**, không bảo đảm rằng mọi phiên bản đều có tất cả khả năng nêu trong cùng một hàng. Đối với quy tắc cụ thể, phải xem tài liệu, dữ liệu đầu vào cần thiết (mã nguồn/bytecode/classpath), mô hình framework và mức độ hỗ trợ tích hợp.

Khi đưa vào **IDE**, quy tắc AST/kiểu có thể phản hồi nhanh; các phân tích rộng hơn có thể cần chạy theo yêu cầu. Trong **build/CI**, việc chạy `mvn verify` hoặc `gradlew check` chỉ kích hoạt những plugin/tác vụ đã gắn vào quy trình. Một chính sách chất lượng tốt phân biệt cảnh báo nghiêm trọng, đáng tin với heuristic chỉ cần review, đồng thời tránh gán mức chặn merge chỉ dựa trên một mẫu regex dễ sai.

## 10. Bài tập nhận diện chỗ thiếu ngữ nghĩa

### Bài 1: cùng ký tự, khác kiểu

```java
static boolean equal(int x, int y) {
    return x == y;
}

static boolean equal(String x, String y) {
    return x == y;
}
```

**Câu hỏi:** Có nên sửa cả hai vì cùng dùng `==` không?

**Đáp án:** Không. Phép so sánh `int` bằng `==` là so giá trị. Phép so sánh hai `String` bằng `==` so danh tính tham chiếu; nếu yêu cầu là so nội dung, nên dùng `Objects.equals(x, y)` hoặc `x.equals(y)` khi chắc chắn `x` khác null. Cần biết kiểu và mục tiêu nghiệp vụ.

### Bài 2: tên `remove` có đủ không?

```java
List<Integer> ids = new ArrayList<>(List.of(4, 8, 12));
ids.remove(1);
```

**Câu hỏi:** Lệnh trên xóa giá trị số nguyên `1`, phần tử vị trí `1`, hay không xóa gì? Regex có phân biệt được overload không?

**Đáp án:** Chọn overload `remove(int)` nên xóa phần tử tại chỉ số `1`, tức giá trị `8`. Muốn xác định chắc chắn cần kiểu của receiver và đối số, không chỉ chữ `remove(1)`.

### Bài 3: kiểm tra null đã đủ?

```java
static int measure(String value, boolean reset) {
    if (value == null) {
        return -1;
    }
    if (reset) {
        value = null;
    }
    return value.length();
}
```

**Câu hỏi:** Một rule thấy `if (value == null)` và cho rằng `.length()` an toàn sẽ bỏ sót trường hợp nào?

**Đáp án:** Khi `reset == true`, biến được gán lại thành null sau lần kiểm tra đầu và dòng cuối ném NPE. Muốn phát hiện cần theo dõi luồng dữ liệu, phép gán và các nhánh CFG.

### Bài 4: cảnh báo SQL chỉ dựa vào tên

```java
String sql = "SELECT id FROM users WHERE id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, id);
    try (ResultSet rs = ps.executeQuery()) {
        // Đọc kết quả.
    }
}
```

**Câu hỏi:** Nếu rule thấy `executeQuery` và kết luận có SQL injection, cần kiểm tra gì trước khi chấp nhận cảnh báo?

**Đáp án:** Xác định overload/API đang gọi, cấu trúc SQL có cố định không, dữ liệu bên ngoài có được truyền thành tham số hay ghép thẳng vào câu SQL, và có đường source → sink không. Ví dụ minh họa dùng `PreparedStatement` cùng placeholder để bind giá trị nên **không có bằng chứng SQL injection chỉ từ tên `executeQuery`**.

### Bài 5: xác định mức phân tích tối thiểu

Phân loại các yêu cầu sau: (a) tìm TODO; (b) tìm so sánh nội dung `String` sai; (c) tìm leak của stream nếu `read()` ném ngoại lệ; (d) tìm dữ liệu người dùng được ghép vào SQL qua ba hàm.

**Đáp án:** (a) tìm văn bản hoặc token là đủ để lập danh sách; (b) cần ít nhất AST và kiểu, sau đó xác minh ý định; (c) cần CFG có đường ngoại lệ và mô hình tài nguyên; (d) cần phân tích luồng dữ liệu liên thủ tục cùng mô hình source/sink của API.

## 11. Ghi nhớ

1. **Tên và regex chỉ nhận diện mẫu chữ.** Chúng không tự phân biệt comment, literal, overload, đối tượng nhận hoặc hành vi.
2. **AST cung cấp cấu trúc; kiểu và symbol cung cấp danh tính ngữ nghĩa.** Cùng `==` hay `remove` có thể đúng/sai khác nhau theo kiểu.
3. **CFG và dataflow cung cấp bằng chứng theo đường chạy.** Một lần kiểm tra null hoặc một lời gọi `close()` ở đâu đó không bảo đảm an toàn cho mọi đường đi.
4. **Phân tích liên thủ tục cần hợp đồng và mô hình API.** Dữ liệu có thể đi qua nhiều hàm trước khi tới sink bảo mật; tên biến không thể thay cho đường truyền giá trị.
5. **Càng nhiều ngữ nghĩa, càng cần cân nhắc chi phí và giới hạn.** Reflection, thư viện ngoài và các đường thực thi khó mô hình hóa vẫn có thể gây false positive hoặc false negative.
6. **Regex vẫn có giá trị cho tìm kiếm và lọc ứng viên.** Hãy ghi rõ kết quả là dấu hiệu cần kiểm tra hay kết luận lỗi đã có bằng chứng.

**Kết luận:** Phân tích tĩnh đáng tin không dừng ở câu hỏi “có chữ này trong mã không?” mà phải trả lời “**thao tác nào được thực thi, trên giá trị thuộc kiểu gì, theo đường đi nào và với hợp đồng API nào?**”. Hiểu khác biệt đó giúp chọn quy tắc phù hợp, đọc cảnh báo đúng mức độ tin cậy và triển khai kiểm tra Java trong IDE, build và CI mà không biến mọi phép khớp chuỗi thành một lỗi giả định.
