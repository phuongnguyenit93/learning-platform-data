# Truyền dữ liệu qua đối số, giá trị trả về và ngoại lệ

> **Bối cảnh:** Bài thuộc chương **Liên phương thức** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun hướng tới việc hiểu phân tích tĩnh mã nguồn và bytecode Java từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật; học cách đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào IDE, build, CI. Bài này tập trung vào cách một bộ phân tích mang thông tin **qua ranh giới phương thức** bằng **đối số**, **giá trị trả về**, **tác dụng phụ trên đối tượng** và **ngoại lệ**.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt phân tích **nội phương thức** (*intraprocedural*) và **liên phương thức** (*interprocedural*), đồng thời nhận diện lời gọi, điểm trả về bình thường và đường ngoại lệ.
2. Giải thích đúng quy tắc **Java truyền tham số theo giá trị** (*pass by value*) cho cả primitive lẫn tham chiếu đối tượng.
3. Theo dõi một thuộc tính dữ liệu như **nullable/non-null**, **tainted/trusted**, khoảng giá trị hoặc trạng thái tài nguyên qua đối số và kết quả trả về.
4. Hiểu tại sao **aliasing**, heap, field và tác dụng phụ cần được xét thêm bên cạnh giá trị trả về.
5. Dựng một sơ đồ luồng điều khiển liên phương thức gồm **call edge**, **normal return edge** và **exceptional edge**.
6. Mô tả **method summary**, đồ thị lời gọi, dispatch động và **context sensitivity**; giải thích nguyên nhân tạo false positive hoặc false negative.
7. Đánh giá một cảnh báo Java có trace qua nhiều phương thức và lựa chọn cách sửa phù hợp trong IDE, build, CI.

## 1. Tại sao chỉ đọc một phương thức là chưa đủ?

Xét ví dụ sau:

```java
static String loadName(java.util.Map<String, String> inputs) {
    return inputs.get("name");
}

static int nameLength(java.util.Map<String, String> inputs) {
    String name = loadName(inputs);
    return name.length();
}
```

Nếu chỉ xem thân `nameLength`, ta thấy biến `name` được gán từ lời gọi `loadName(inputs)` rồi gọi `length()`. Nhưng điều kiện an toàn phụ thuộc **hành vi của phương thức khác**.

`Map.get("name")` có thể trả `null` khi khóa không tồn tại (hoặc với một số kiểu map, khi khóa được ánh xạ tới `null`). Do đó:

```java
java.util.Map<String, String> inputs = new java.util.HashMap<>();
nameLength(inputs); // Có thể ném NullPointerException tại name.length()
```

Để suy luận đầy đủ, bộ phân tích phải nối hai quan hệ:

```text
inputs (ở caller)
    |
    | truyền qua tham số
    v
loadName(inputs)
    |
    | trả giá trị có thể null
    v
name (ở caller) = result
    |
    v
name.length()  // sink có thể dereference null
```

Một phép kiểm tra **nội phương thức** có thể không biết `loadName` trả `null` trong trường hợp nào. Phép kiểm tra **liên phương thức** có thể đọc, mô hình hóa hoặc tóm tắt `loadName` rồi truyền kết luận trở về lời gọi.

### So sánh phạm vi

| Khía cạnh | Nội phương thức | Liên phương thức |
| --- | --- | --- |
| Phạm vi chính | Các câu lệnh/nhánh trong một phương thức | Nhiều phương thức nối nhau qua lời gọi |
| Đối số | Thường coi là đầu vào chưa rõ | Có thể nhận thuộc tính từ giá trị của caller |
| Giá trị trả về | Giá trị từ lời gọi thường cần mô hình ngoài | Có thể suy từ những đường `return` trong callee |
| Ngoại lệ | Theo dõi `throw`/`catch` trong phương thức đang xét | Theo dõi ngoại lệ ném trong callee tới caller và handler |
| Tác dụng phụ | Biết phép gán tại chỗ | Phải xét cập nhật field, mảng, đối tượng, tài nguyên từ callee |
| Độ chính xác/chi phí | Thường đơn giản và nhanh hơn | Có thể chính xác hơn nhưng tốn xây call graph, summary và bộ nhớ |

Không phải cứ “liên phương thức” là tuyệt đối chính xác. Độ đúng của kết luận phụ thuộc **đồ thị lời gọi, mô hình thư viện, ngữ nghĩa Java và mức phân biệt ngữ cảnh** mà công cụ sử dụng.

## 2. Ba đường truyền quan trọng qua ranh giới phương thức

Giả sử caller thực hiện:

```java
int result = compute(input);
```

Có ít nhất ba loại luồng cần xem xét:

1. **Call/argument flow:** Giá trị và thuộc tính của `input` trong caller được dùng để khởi tạo tham số tương ứng trong `compute`.
2. **Normal-return flow:** Khi `compute` hoàn thành bằng `return`, giá trị trả về chảy đến `result` trong caller.
3. **Exceptional flow:** Nếu `compute` ném ngoại lệ trước khi có giá trị trả về, phép gán `result = ...` không hoàn tất và điều khiển đi tới `catch` phù hợp hoặc truyền ra phương thức bao ngoài.

Còn một luồng thường bị bỏ quên: **heap effect / side effect**. Callee có thể thay đổi nội dung đối tượng mà caller vẫn giữ tham chiếu, dù callee trả `void` hoặc ném ngoại lệ.

| Loại kết quả của lời gọi | Điều callee thực hiện | Hệ quả tại caller |
| --- | --- | --- |
| Hoàn thành bình thường và trả giá trị | `return expression;` | Nhận kết quả và tiếp tục sau lời gọi |
| Hoàn thành bình thường kiểu `void` | Chạy hết hoặc `return;` | Tiếp tục sau lời gọi; tác dụng phụ có thể còn |
| Ném ngoại lệ được caller bắt | `throw` hoặc lỗi ngầm định | Chuyển tới `catch` phù hợp, không nhận kết quả bình thường |
| Ném ngoại lệ không được caller bắt | Ngoại lệ truyền qua ranh giới | Caller cũng có thể kết thúc đột ngột; `finally` liên quan vẫn được xét |
| Ghi lên đối tượng dùng chung | Sửa field, mảng hoặc trạng thái đối tượng | Caller quan sát được thay đổi nếu tham chiếu vẫn tới đối tượng đó |

Phân tích liên phương thức phải **khớp đúng** đường return/exception với vị trí gọi và ngữ cảnh tương ứng, tránh “trả kết quả” của một lời gọi sang lời gọi không liên quan.

## 3. Java truyền theo giá trị: hiểu đúng dữ liệu đầu vào

Java luôn truyền **giá trị của biểu thức đối số** vào tham số. Với primitive, đó là giá trị nguyên thủy; với object, đó là **giá trị tham chiếu** (một bản sao của tham chiếu), không phải bản sao toàn bộ đối tượng.

### 3.1. Tham số primitive: thay đổi callee không đổi biến caller

```java
static void increase(int quantity) {
    quantity = quantity + 1;
}

static void demonstrate() {
    int count = 5;
    increase(count);
    System.out.println(count); // 5
}
```

`increase` thay đổi **biến tham số cục bộ** `quantity`. Không có luồng gán ngược từ biến tham số đó tới biến `count` của caller.

### 3.2. Tham chiếu được sao chép nhưng đối tượng có thể dùng chung

```java
static final class Box {
    int value;

    Box(int value) {
        this.value = value;
    }
}

static void mutate(Box box) {
    box.value = 7;
}

static void rebind(Box box) {
    box = new Box(100);
}

static void demonstrate() {
    Box original = new Box(1);

    mutate(original);
    System.out.println(original.value); // 7

    rebind(original);
    System.out.println(original.value); // Vẫn 7
}
```

Trong `mutate`, `box` và `original` cùng tham chiếu tới một đối tượng, nên gán `box.value = 7` cập nhật heap và caller nhìn thấy.

Trong `rebind`, phép gán `box = new Box(100)` chỉ thay đổi **bản sao tham chiếu cục bộ**. Nó không thay đổi biến `original` và cũng không thay đổi đối tượng ban đầu.

**Kết luận cho phân tích tĩnh:** Phải phân biệt *parameter rebinding* với *heap mutation*. Một analyzer không thể suy rằng mọi phép gán trong callee đều thay đổi caller, nhưng cũng không thể bỏ qua mọi phép gán field/mảng chỉ vì callee không trả giá trị.

### 3.3. Trả về tham chiếu tạo thêm quan hệ alias

```java
static Box identity(Box box) {
    return box;
}

static void demonstrate() {
    Box a = new Box(3);
    Box b = identity(a);

    b.value = 9;
    System.out.println(a.value); // 9
}
```

Ở đây `a` và `b` tham chiếu cùng đối tượng sau khi gọi `identity`. Một summary hữu ích không chỉ nói “`identity` trả một `Box`”, mà có thể ghi quan hệ **`return` alias với đối số thứ nhất**.

Những quan hệ alias như vậy ảnh hưởng các quy tắc phát hiện:

- Field chưa được khởi tạo hoặc có thể `null`;
- Rò rỉ tài nguyên và đóng tài nguyên qua phương thức khác;
- Dữ liệu không đáng tin cậy được ghi vào đối tượng rồi đọc ở nơi khác;
- Phép cập nhật trong callee bị nhầm là vô hại khi thực ra thay đổi trạng thái caller.

## 4. Từ đối số đến tham số: theo dõi trạng thái và tiền điều kiện

Xét hai phương thức:

```java
static int reciprocal(int divisor) {
    return 100 / divisor;
}

static int computeForUser(int requested) {
    int normalized = Math.abs(requested);
    return reciprocal(normalized);
}
```

Callee `reciprocal` yêu cầu một tiền điều kiện tự nhiên: `divisor != 0` nếu muốn tránh `ArithmeticException` từ phép chia.

Caller `computeForUser` truyền `normalized` sang tham số `divisor`. Câu hỏi của phân tích liên phương thức là:

> Thuộc tính `normalized != 0` có được bảo đảm trên mọi đường tới lời gọi hay không?

Không. Với `requested = 0`, `Math.abs(0)` trả `0`, dẫn đến `reciprocal(0)` và ném `ArithmeticException`. Ngoài ra, `Math.abs(Integer.MIN_VALUE)` còn trả `Integer.MIN_VALUE` vì phép lấy trị tuyệt đối không thể biểu diễn số dương tương ứng trong `int`; vì thế không được mặc định `Math.abs` luôn trả số không âm.

Công cụ đủ chính xác có thể truyền miền giá trị:

```text
Caller:
  requested ∈ mọi giá trị int
  normalized = abs(requested)
  normalized có thể bằng 0

Call edge:
  reciprocal.divisor := normalized

Callee:
  nếu divisor == 0 -> phép chia ném ArithmeticException
```

Nếu muốn chủ động thực thi tiền điều kiện, có thể đặt guard:

```java
static int computeForUser(int requested) {
    int normalized = Math.abs(requested);
    if (normalized == 0) {
        throw new IllegalArgumentException("Divisor must be nonzero");
    }
    return reciprocal(normalized);
}
```

Việc ném `IllegalArgumentException` là lựa chọn thiết kế hợp đồng minh họa, không phải kết quả bắt buộc của Java. Nếu số âm cũng không hợp lệ, nên kiểm tra `requested` theo yêu cầu nghiệp vụ thay vì mặc định `Math.abs` là một phép chuẩn hóa an toàn cho mọi `int`.

### Khái niệm tiền điều kiện và hậu điều kiện

Một summary phương thức có thể ghi:

```text
Method: reciprocal(int divisor)

Precondition for normal success:
  divisor != 0

Normal return:
  result = 100 / divisor   // chia nguyên Java

Exceptional behavior:
  divisor == 0 -> ArithmeticException
```

Thông tin này dùng được ở nhiều nơi gọi `reciprocal`, không cần phân tích lại từng câu lệnh trong callee ở mọi lần.

## 5. Từ giá trị trả về đến caller: nullability đi qua nhiều tầng

Xét một ví dụ lỗi thường gặp:

```java
static String findDisplayName(java.util.Map<String, String> data) {
    return data.get("displayName");
}

static String welcome(java.util.Map<String, String> data) {
    String name = findDisplayName(data);
    return "Hello, " + name.toUpperCase();
}
```

Dòng `toUpperCase()` có thể ném `NullPointerException` nếu khóa không tồn tại. Muốn phát hiện bằng suy luận liên phương thức, analyzer cần biết:

1. `data` trong `welcome` được truyền tới `findDisplayName`;
2. `Map.get` có thể trả `null`;
3. `findDisplayName` chuyển nguyên giá trị này thành giá trị trả về;
4. `welcome` lưu kết quả vào `name`;
5. `name.toUpperCase()` đòi `name != null`.

Sơ đồ luồng dữ liệu:

```mermaid
flowchart TD
    A["welcome(data): caller"] --> B["Call findDisplayName(data)"]
    B --> C["Parameter data trong callee"]
    C --> D["Map.get(displayName): String hoặc null"]
    D --> E["Callee return giá trị vừa đọc"]
    E --> F["Caller: name = giá trị trả về"]
    F --> G{"name != null?"}
    G -->|"Không bảo đảm"| H["name.toUpperCase(): nguy cơ NPE"]
```

Đây là **luồng giá trị trả về bình thường**. Nếu `data == null` thì bản thân `data.get(...)` có thể ném `NullPointerException` ngay trong callee; khi ấy không có return bình thường tới `name`. Một phân tích nghiêm túc không được gộp đường trả giá trị và đường ngoại lệ thành cùng một phép gán.

### 5.1. Phân biệt “đã có giá trị” và “khác null”

```java
static String maybeNormalize(String raw) {
    if (raw == null) {
        return null;
    }
    return raw.trim();
}

static int normalizedLength(String raw) {
    String normalized = maybeNormalize(raw);
    return normalized.length();
}
```

Ở caller, `normalized` **đã được gán** sau khi lời gọi hoàn thành bình thường, nhưng có thể vẫn là `null`. Definite assignment của `javac` không chứng minh null-safety.

Một bản sửa theo chính sách “thiếu dữ liệu trả 0”:

```java
static int normalizedLength(String raw) {
    String normalized = maybeNormalize(raw);
    return normalized == null ? 0 : normalized.length();
}
```

Nếu nghiệp vụ không cho phép `null`, lựa chọn rõ ràng hơn là yêu cầu tham số khác `null` ngay đầu chuỗi lời gọi hoặc thay kiểu trả về/hợp đồng. Cần thống nhất cách xử lý trên toàn tuyến API.

### 5.2. Summary có thể giữ quan hệ giữa input và return

Một summary thô:

```text
maybeNormalize:
  return ∈ {null, non-null}
```

Một summary có quan hệ chính xác hơn:

```text
Nếu raw == null:
  return == null

Nếu raw != null và lời gọi trim() hoàn thành bình thường:
  return != null
```

Summary có điều kiện giúp caller suy luận tốt hơn. Nếu caller đã kiểm tra `raw != null` trước lời gọi, công cụ biết return không `null` mà không cần gộp hai trường hợp không liên quan.

**Độ chính xác của summary có thể quan trọng hơn độ dài mã.** Một phương thức một dòng `return input;` đôi khi cần ghi quan hệ `return == input`, không chỉ thuộc tính tổng quát “có thể null”.

## 6. Ngoại lệ cũng là luồng liên phương thức

Đường ngoại lệ thường xuất hiện khi callee:

- Thực hiện `throw new ...`;
- Gọi phương thức thư viện ném ngoại lệ;
- Gặp phép toán có thể ném lỗi runtime như chia `int` cho 0, dereference `null`, cast sai kiểu, truy cập mảng sai chỉ số;
- Chạy cleanup hoặc `finally` có thể ném ngoại lệ mới.

Xét:

```java
static int parsePositive(String text) {
    int n = Integer.parseInt(text);
    if (n <= 0) {
        throw new IllegalArgumentException("Must be positive");
    }
    return n;
}

static int readOrDefault(String raw) {
    try {
        return parsePositive(raw);
    } catch (IllegalArgumentException error) {
        return 1;
    }
}
```

Đường đi:

| Đầu vào | Hành vi trong `parsePositive` | Hành vi trong `readOrDefault` |
| --- | --- | --- |
| `"12"` | `parseInt` thành công; trả `12` | Trả `12` |
| `"0"` | Ném `IllegalArgumentException` vì `n <= 0` | `catch` bắt; trả `1` |
| `"abc"` | `parseInt` ném `NumberFormatException` | `catch (IllegalArgumentException)` bắt; trả `1` |
| `null` | `parseInt(null)` ném `NumberFormatException` | `catch` bắt; trả `1` |

`NumberFormatException` là lớp con của `IllegalArgumentException`, nên `catch (IllegalArgumentException)` xử lý cả hai loại. Ví dụ này phản ánh hành vi Java, nhưng “trả 1 cho mọi đầu vào không hợp lệ” chỉ là **chính sách minh họa**, có thể không phù hợp hệ thống thực tế.

### 6.1. Một lời gọi, hai loại cạnh thoát

```mermaid
flowchart TD
    A["Caller: try gọi parsePositive(raw)"] --> B["Callee: Integer.parseInt(raw)"]
    B -->|"thành công"| C{"n > 0?"}
    B -->|"NumberFormatException"| X["Exceptional return về caller"]
    C -->|"Có"| D["Normal return: n"]
    C -->|"Không"| Y["throw IllegalArgumentException"]
    Y --> X
    D --> E["Caller: return n"]
    X --> F["Caller: catch IllegalArgumentException"]
    F --> G["Caller: return 1"]
```

Một **normal return** và một **exceptional return** cần được mô hình hóa khác nhau. Nếu `parsePositive` ném ngoại lệ, caller không được giả định rằng nó đã trả một `int` hợp lệ.

### 6.2. Ngoại lệ có thể truyền qua nhiều tầng

```java
static int levelC(String input) {
    return Integer.parseInt(input);
}

static int levelB(String input) {
    return levelC(input);
}

static int levelA(String input) {
    try {
        return levelB(input);
    } catch (NumberFormatException error) {
        return -1;
    }
}
```

Khi `input = "not-a-number"`:

```text
levelA
  -> levelB
     -> levelC
        -> Integer.parseInt: ném NumberFormatException
     <- ngoại lệ truyền qua levelC rồi levelB
  <- levelA bắt NumberFormatException, trả -1
```

Một analyzer chỉ xét `levelA` có thể không biết nguồn ngoại lệ. Phân tích liên phương thức cần lan truyền ngoại lệ qua hai tầng hoặc dựa vào summary của `levelB` và `levelC`.

### 6.3. Checked exception và unchecked exception

- **Checked exceptions:** ví dụ `IOException`; trình biên dịch yêu cầu xử lý/khai báo theo quy tắc Java.
- **Unchecked exceptions:** ví dụ `NullPointerException`, `IllegalArgumentException`, `ArithmeticException`, những lớp con của `RuntimeException`, `Error`; không bắt buộc khai báo trong `throws`.

**Không có `throws` không có nghĩa phương thức không thể ném ngoại lệ.** Một công cụ phân tích lỗi runtime phải tính tới những đường unchecked phù hợp, dù chữ ký phương thức không ghi chúng.

Ví dụ checked exception:

```java
static String readLine(java.io.BufferedReader reader)
        throws java.io.IOException {
    return reader.readLine();
}

static String readOrEmpty(java.io.BufferedReader reader) {
    try {
        String line = readLine(reader);
        return line == null ? "" : line;
    } catch (java.io.IOException error) {
        return "";
    }
}
```

Giải thích: `readLine` có thể hoàn thành bình thường với một `String` **hoặc `null`** ở cuối luồng, hoặc ném `IOException`. Caller phải xét **cả nullability trên normal return** và **đường checked exception**.

Nếu `reader == null`, lời gọi `reader.readLine()` có thể ném `NullPointerException`, **không** bị `catch (IOException)` bắt. Đây là thêm một đường mà mô hình đơn giản chỉ dựa trên `throws IOException` sẽ bỏ sót.

## 7. `finally`, cleanup và tác dụng phụ trên đường ngoại lệ

Callee có thể thay đổi đối tượng **trước khi ném ngoại lệ**. Không nên bỏ hết những thay đổi đó khi caller chuyển sang `catch`.

```java
static void updateThenFail(java.util.List<String> log) {
    log.add("started");
    throw new IllegalStateException("failed");
}

static void demonstrate() {
    java.util.List<String> events = new java.util.ArrayList<>();

    try {
        updateThenFail(events);
    } catch (IllegalStateException error) {
        System.out.println(events); // [started]
    }
}
```

Trên đường ngoại lệ, caller không nhận return bình thường, nhưng **heap đã được cập nhật** bởi `log.add("started")`.

Một summary đầy đủ có thể cần ghi:

```text
updateThenFail(log):
  normal exit: không có đường hoàn thành bình thường
  exceptional exit: IllegalStateException
  heap effect: thêm "started" vào List được truyền vào trước khi ném
```

Dĩ nhiên, trong chương trình tổng quát, `log.add(...)` cũng có thể phát sinh lỗi khi `log == null` hoặc do triển khai `List`, nên summary trên là **mô hình minh họa cho đường mà `add` thành công**. Với một bộ phân tích sound, các đường ngoại lệ trước `throw` cũng cần được tính nếu thuộc phạm vi quy tắc.

### 7.1. `finally` có thể thay đổi lý do thoát

```java
static int mayOverride() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup failed");
    }
}
```

Caller quan sát `IllegalStateException("cleanup failed")`. Ngoại lệ mới từ `finally` thay thế ngoại lệ đang truyền, không tự động lưu ngoại lệ trước trong `getSuppressed()`.

Đối với `try-with-resources`, Java có quy tắc riêng về **primary exception** và **suppressed exceptions** khi thân `try` và `close()` cùng ném lỗi. Nếu phân tích rò rỉ tài nguyên, công cụ còn phải theo dõi trạng thái tài nguyên qua các đường return và exception.

### 7.2. Một phép gán bằng lời gọi không hoàn thành khi callee ném lỗi

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}

static int example(String raw) {
    int value = 0;

    try {
        value = parse(raw);
    } catch (NumberFormatException error) {
        return -1;
    }

    return value;
}
```

Nếu `parse(raw)` ném `NumberFormatException`, **phép gán `value = parse(raw)` không hoàn tất**. Trong ví dụ này caller chuyển vào `catch` và trả `-1`. Nếu phân tích luồng dữ liệu ghi `value` đã nhận kết quả parse trên cạnh ngoại lệ, nó đã trộn sai hai đường đi.

## 8. Call graph: lời gọi có thể dẫn đến phương thức nào?

**Call graph** (đồ thị lời gọi) gồm các đỉnh đại diện phương thức và cạnh đại diện khả năng một vị trí gọi thực thi một phương thức đích.

Với lời gọi tĩnh và đích rõ ràng:

```java
static int doubleValue(int n) {
    return n * 2;
}

static int caller(int n) {
    return doubleValue(n);
}
```

Bộ phân tích có thể xác định đích `doubleValue(int)` trực tiếp.

Nhưng Java hỗ trợ kế thừa, interface và **dynamic dispatch**:

```java
interface Formatter {
    String format(String value);
}

final class TrimFormatter implements Formatter {
    @Override
    public String format(String value) {
        return value == null ? "" : value.trim();
    }
}

final class NullFormatter implements Formatter {
    @Override
    public String format(String value) {
        return null;
    }
}

static int length(Formatter formatter, String raw) {
    return formatter.format(raw).length();
}
```

Nếu biến `formatter` có thể trỏ đến `TrimFormatter` **hoặc** `NullFormatter`, lời gọi `formatter.format(raw)` có ít nhất hai đích khả dĩ theo runtime type:

- `TrimFormatter.format` luôn trả `String` khác `null` trên đường bình thường.
- `NullFormatter.format` luôn trả `null`, làm `.length()` ném `NullPointerException`.

Nếu `formatter == null`, còn có thể ném `NullPointerException` ngay khi gọi `format`. Call graph phải phản ánh những khả năng mà analyzer chọn mô hình hóa.

Một công cụ bỏ sót `NullFormatter` có thể tạo **false negative**. Công cụ giả định mọi triển khai `Formatter` đều là đích có thể gọi ở một vị trí thực ra chỉ nhận `TrimFormatter` có thể tạo **false positive**.

### 8.1. Overload và override không giống nhau

- **Overload resolution:** trình biên dịch quyết định chữ ký nào được gọi dựa vào kiểu tại compile time và các quy tắc Java.
- **Override/dynamic dispatch:** với lời gọi instance có thể bị override, runtime type quyết định phần triển khai được thực thi, trong phạm vi các quy tắc dispatch.

Để phân tích interprocedural, trước tiên phải xác định **các phương thức đích thực sự có thể được gọi**. Không nên chỉ tìm phương thức cùng tên rồi chọn một triển khai tùy ý.

### 8.2. Kỹ thuật xây call graph và đánh đổi

Những chiến lược khái niệm thường gặp:

| Chiến lược | Trực giác | Giới hạn |
| --- | --- | --- |
| **CHA – Class Hierarchy Analysis** | Dùng cây kế thừa và interface để tìm các đích có thể | Có thể giữ cả đích không thể xảy ra tại một lời gọi cụ thể |
| **RTA – Rapid Type Analysis** | Kết hợp thông tin lớp có thể được khởi tạo | Phụ thuộc phạm vi/chất lượng thông tin phân bổ đối tượng |
| **Points-to analysis** | Ước lượng các đối tượng mà tham chiếu có thể trỏ đến | Chi phí cao hơn; độ chính xác phụ thuộc heap và ngữ cảnh |
| **Devirtualization theo ngữ cảnh** | Rút gọn đích khi biết runtime type từ điều kiện/caller | Cần giữ thông tin điều kiện qua luồng điều khiển |

Reflection, dependency injection, service loader, proxy, native code và dynamic class loading có thể làm việc dựng call graph khó hơn. Một kết luận “không có đường đi đến phương thức nguy hiểm” chỉ mạnh khi các khả năng dispatch liên quan được mô hình hóa đầy đủ.

## 9. Method summary: không phải lần nào cũng đọc lại toàn bộ callee

Nếu một thư viện có hàng trăm lời gọi tới cùng phương thức, phân tích sâu toàn bộ thân callee cho mỗi lời gọi có thể rất tốn kém. **Method summary** gom những thuộc tính quan trọng thành một giao diện phân tích dùng lại được.

Ví dụ:

```java
static String trimOrNull(String text) {
    if (text == null) {
        return null;
    }
    return text.trim();
}
```

Summary khái niệm:

```text
Method: trimOrNull(String arg0)

On normal return:
  if arg0 == null  -> return == null
  if arg0 != null  -> return != null
  return derives from arg0 (text content depends on arg0)

Heap effects:
  none intentionally performed by this method

Exceptional behavior:
  include exceptions if relevant to the analysis model
```

Ta đã mô tả:

- **Quan hệ nullability** giữa đối số và return;
- **Quan hệ nguồn dữ liệu** giữa nội dung đầu vào và nội dung đầu ra (hữu ích cho taint);
- **Tác dụng phụ trên heap**;
- **Đường ngoại lệ**.

Một summary không nhất thiết ghi mọi chi tiết. Với checker null dereference, chỉ cần thuộc tính nullability và điều kiện. Với checker bảo mật, cần biết dữ liệu nào từ nguồn có thể đi đến return, field hoặc sink. Với checker rò rỉ tài nguyên, cần biết tài nguyên nào được đóng hoặc chuyển quyền sở hữu.

### 9.1. Summary có thể gồm nhiều loại đầu ra

| Thành phần | Thông tin mô hình cần thiết |
| --- | --- |
| **Precondition** | Điều kiện caller cần bảo đảm để tránh lỗi hoặc đạt normal return |
| **Normal return** | Giá trị/khoảng/nullability/taint của kết quả |
| **Exceptional exit** | Những loại ngoại lệ và điều kiện đường đi có thể dẫn tới |
| **Heap effect** | Các field, mảng, đối tượng có thể bị sửa |
| **Alias relation** | Return và đối số có cùng đối tượng không |
| **Resource effect** | Mở/đóng tài nguyên hoặc chuyển ownership |
| **Taint transformation** | Taint được truyền, loại bỏ theo sanitizer đã chứng minh hay tạo mới |

Một summary **quá thô** có thể báo dư; một summary **quá lạc quan** có thể bỏ sót lỗi thật.

### 9.2. Ví dụ summary có quan hệ và summary mất ngữ cảnh

```java
static String identity(String text) {
    return text;
}

static int safeCaller() {
    return identity("ok").length();
}

static int unsafeCaller() {
    return identity(null).length();
}
```

Summary chính xác:

```text
identity(arg0):
  return == arg0
```

Nó cho phép suy ra:

- `safeCaller`: return chắc chắn khác `null`, phép `length()` an toàn về null.
- `unsafeCaller`: return `null`, có `NullPointerException` thực tế.

Summary thô “`identity` có thể trả null hoặc non-null” làm công cụ có thể cảnh báo cả ở `safeCaller`. Đây là một **false positive do mất quan hệ giữa đối số và kết quả**, dù phần phân tích phương thức dùng chung có thể vẫn được tính đúng theo summary đã chọn.

## 10. Context sensitivity: tại sao các caller khác nhau cần được phân biệt?

**Context-insensitive analysis** thường gộp thông tin của nhiều nơi gọi cùng callee. **Context-sensitive analysis** phân biệt một số ngữ cảnh lời gọi (ví dụ call site, chuỗi lời gọi có giới hạn độ dài, hoặc đối tượng receiver).

Suy luận từ ví dụ `identity`:

```text
Caller A: identity("ok")
Caller B: identity(null)

Nếu gộp mọi lời gọi:
  input của identity = MaybeNull
  return = MaybeNull

Nếu giữ quan hệ/đúng ngữ cảnh:
  Caller A -> return NonNull
  Caller B -> return Null
```

Không phải lúc nào cần context sensitivity để chính xác: một **summary có quan hệ** `return == arg0` vẫn có thể được áp dụng chính xác ở nhiều caller. Ngược lại, context sensitivity cũng không khắc phục mọi hạn chế của miền trừu tượng.

Các thuật ngữ thường gặp:

- **Call-string sensitivity (k-CFA theo trực giác):** phân biệt lịch sử một số vị trí gọi; `k` lớn hơn thường tốn chi phí hơn.
- **Object sensitivity:** phân biệt một số ngữ cảnh theo đối tượng receiver, hữu ích với Java hướng đối tượng.
- **Flow sensitivity:** theo dõi thứ tự cập nhật trong phương thức, khác với phân biệt ngữ cảnh caller.
- **Path sensitivity:** giữ điều kiện của các đường đi khác nhau, khác với việc chỉ biết lời gọi nào dẫn tới callee.

Đây là các **trục thiết kế độc lập tương đối**. Đừng suy luận rằng một công cụ “context-sensitive” sẽ tự động theo dõi mọi điều kiện đường đi, alias hay ngoại lệ.

## 11. Taint: dữ liệu từ source đi qua nhiều phương thức đến sink

Phân tích nguy cơ bảo mật thường có mô hình:

```text
Source (đầu vào không đáng tin)
    -> các phép gán và lời gọi
    -> return / field / collection
    -> Sink (API nhạy cảm)
```

Ví dụ Java với SQL:

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Map;

static String readUserName(Map<String, String> request) {
    return request.get("name"); // Giả sử dữ liệu request không đáng tin cậy
}

static String buildUnsafeSql(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}

static void runUnsafe(Connection connection, Map<String, String> request)
        throws SQLException {
    String userName = readUserName(request);
    String sql = buildUnsafeSql(userName);
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql).close();
    }
}
```

Đây là ví dụ minh họa nguy cơ. Khi `request` đến từ nguồn bên ngoài và `name` do người dùng điều khiển, dữ liệu chưa tin cậy được **nối trực tiếp vào cú pháp SQL**. Một taint analyzer cần theo dõi:

1. `request.get("name")`: nguồn dữ liệu, gán thuộc tính `Untrusted`;
2. `readUserName`: **giá trị trả về** mang theo thuộc tính `Untrusted`;
3. `buildUnsafeSql(userName)`: **đối số** mang thuộc tính vào callee;
4. Phép nối chuỗi: dữ liệu không đáng tin ảnh hưởng nội dung return `sql`;
5. `statement.executeQuery(sql)`: sink thực thi SQL động.

Đường trên đi **qua hai lần return và nhiều ranh giới phương thức**. Chỉ kiểm tra chuỗi trong `runUnsafe` mà không theo dõi nguồn và hàm dựng SQL có thể bỏ lỡ nguồn gốc rủi ro.

### 11.1. Giải pháp đúng ngữ cảnh: truy vấn có tham số

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;

static void runSafe(Connection connection, Map<String, String> request)
        throws SQLException {
    String name = readUserName(request);

    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Truy vấn tham số hóa giữ **giá trị dữ liệu** tách khỏi **cú pháp SQL**, nên là cách xử lý ưu tiên cho trường hợp này. Nếu cần tên bảng/cột động, placeholder `?` không dùng để thay identifier SQL; phải thiết kế whitelist/ánh xạ identifier tin cậy riêng.

Một analyzer có mô hình cho `PreparedStatement` có thể đánh giá đường dữ liệu qua `setString` khác với việc nối chuỗi vào `Statement.executeQuery(String)`. Nhưng **không nên gọi mọi phép “escape” là sanitizer an toàn** nếu chưa xét ngữ cảnh và API thực thi.

### 11.2. Summary taint khác summary nullability

`buildUnsafeSql` thường trả một `String` **khác null** trên đường bình thường ngay cả khi `userName == null` (phép nối chuỗi Java chuyển `null` thành văn bản `"null"`). Điều đó không làm dữ liệu trở thành đáng tin cậy.

Một summary có thể nói:

```text
buildUnsafeSql(arg0):
  Normal return is NonNull
  Return content depends on arg0
  If arg0 is Untrusted, return is Untrusted
```

Như vậy **nullability** và **taint** là hai thuộc tính khác nhau. “Không null” không có nghĩa “không chứa dữ liệu nguy hiểm”.

## 12. Phân tích liên phương thức qua heap và field

Không phải mọi luồng dữ liệu đi thẳng từ tham số đến return. Dữ liệu có thể được ghi vào một đối tượng tại phương thức A rồi được đọc lại ở phương thức B.

```java
final class RequestContext {
    String userName;
}

static void fill(RequestContext context, String raw) {
    context.userName = raw;
}

static int length(RequestContext context) {
    return context.userName.length();
}

static void run(String incoming) {
    RequestContext context = new RequestContext();
    fill(context, incoming);
    length(context);
}
```

Nếu `incoming == null`, `fill` đặt `context.userName = null`; sau đó `length` ném `NullPointerException`. Một analyzer chỉ theo dõi return của `fill` sẽ bỏ sót, vì phương thức trả `void`.

Điều cần suy luận:

```text
Call fill(context, incoming)
  param context -> cùng object RequestContext
  param raw     -> giá trị incoming
  heap effect  -> context.userName := raw

Call length(context)
  đọc context.userName
  có thể null
  dereference .length() -> NPE
```

Đây là **luồng qua heap** và **aliasing**, không phải truyền ngược giá trị bằng cách thay đổi biến tham số.

### 12.1. Đường ngoại lệ có thể để lại trạng thái từng phần

```java
static void updateProfile(RequestContext context, String raw) {
    context.userName = raw;

    if (raw == null) {
        throw new IllegalArgumentException("missing user name");
    }
}
```

Nếu caller bắt `IllegalArgumentException` và tiếp tục sử dụng `context`, field `userName` **đã bị gán null trước khi lỗi xảy ra**. Summary chỉ ghi “exception xảy ra” mà bỏ hiệu ứng heap trên đường exceptional sẽ sai.

Nếu yêu cầu là “không thay đổi đối tượng khi validation thất bại”, hãy **kiểm tra đầu vào trước khi cập nhật**:

```java
static void updateProfile(RequestContext context, String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("missing user name");
    }

    context.userName = raw;
}
```

Quy tắc này quan trọng trong phân tích tính nhất quán trạng thái, an toàn đa bước và tài nguyên, không chỉ với null dereference.

## 13. Tổng hợp: mô hình call-return-exception trên CFG

Một **interprocedural CFG** (cũng có thể gọi *supergraph* hay đồ thị kiểm soát luồng liên phương thức trong một số tài liệu) kết nối các CFG của phương thức qua các cạnh:

- **Call edge:** từ call site đến entry của callee, gắn giá trị đối số vào tham số.
- **Normal return edge:** từ các điểm trả về bình thường của callee tới vị trí tiếp sau call site, gắn giá trị return.
- **Exceptional edge:** từ đường ném ngoại lệ của callee đến handler có thể áp dụng tại caller hoặc truyền tiếp ra tầng cao hơn.

Ví dụ:

```java
static String normalize(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("raw is null");
    }
    return raw.trim();
}

static int computeLength(String raw) {
    try {
        String value = normalize(raw);
        return value.length();
    } catch (IllegalArgumentException error) {
        return -1;
    }
}
```

CFG khái niệm:

```mermaid
flowchart TD
    A["Caller: computeLength(raw)"] --> B["Call: value = normalize(raw)"]
    B --> C["Callee entry: parameter raw = caller raw"]
    C --> D{"raw == null?"}
    D -->|"Có"| E["throw IllegalArgumentException"]
    D -->|"Không"| F["return raw.trim()"]
    F --> G["Normal return edge: value = result"]
    G --> H["value.length(); return độ dài"]
    E --> I["Exceptional edge: caller catch IllegalArgumentException"]
    I --> J["return -1"]
```

Với `raw = null`, `normalize` ném ngoại lệ, caller vào `catch` và trả `-1`. Với `raw = "  hi  "`, `normalize` trả `"hi"` và caller trả `2`.

**Phạm vi mô hình:** `String.trim()` trong đường này được gọi với tham chiếu khác null, nên return bình thường khác null. Trong chương trình tổng quát, công cụ còn cần xem ngoại lệ khác từ các thao tác liên quan và các giới hạn mô hình được dùng.

### 13.1. Không được nối nhầm return giữa các vị trí gọi

```java
static String identity(String value) {
    return value;
}

static int example() {
    String first = identity("a");
    String second = identity(null);

    // Hai vị trí gọi khác nhau, giá trị trả về khác nhau
    return first.length();
}
```

Nếu một thuật toán nối **mọi return của `identity`** tới **mọi call site** mà không giữ ngữ cảnh tương ứng, nó có thể truyền kết quả `null` của lần gọi thứ hai ngược sang `first` và báo `first.length()` nguy hiểm dù `first` luôn `"a"`.

Một phương pháp interprocedural có kiểm soát call/return matching hoặc summary áp dụng theo từng lời gọi sẽ tránh sự trộn đường không hợp lệ này. Đây là động lực quan trọng của **context sensitivity** và những thuật toán phân tích liên phương thức có cân bằng lời gọi–trả về.

## 14. Đệ quy, vòng lặp lời gọi và điểm cố định

Khi có vòng trong call graph, ví dụ các phương thức gọi nhau hoặc đệ quy, phân tích tổng hợp cần cập nhật đến khi thông tin ổn định.

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

Để suy luận trên một khoảng đầu vào, summary của `countdown` có thể **phụ thuộc chính nó**. Một bộ phân tích trừu tượng có thể:

1. Khởi tạo summary ở trạng thái chưa biết/đáy theo miền và thuật toán;
2. Phân tích thân phương thức dựa trên summary hiện tại;
3. Hợp nhất thông tin mới vào summary;
4. Lặp đến khi đạt **fixpoint**, hoặc dùng widening/giới hạn để kiểm soát chi phí.

Trong Java `int`, cần tính tới overflow và các điều kiện đường đi nếu chứng minh giá trị trả về bằng `n` theo nghĩa số học. Với `n > 0` trong miền `int`, vòng gọi giảm đến 0 về mặt logic, nhưng đầu vào quá lớn có thể gây `StackOverflowError` do giới hạn ngăn xếp. Phân tích chỉ dựa vào phương trình số học không chứng minh rằng thực thi đệ quy luôn hoàn thành bình thường.

### Trade-off liên phương thức

| Tăng độ chính xác bằng | Chi phí/khó khăn |
| --- | --- |
| Phân biệt nhiều context caller | Nhiều summary/trạng thái cần lưu |
| Phân biệt alias và vùng heap | Chi phí points-to/heap model |
| Xét nhiều mục tiêu dispatch | Call graph lớn, báo dư nếu đích không khả thi |
| Theo dõi điều kiện đường đi | Bùng nổ số đường hoặc phải dùng solver |
| Mô hình ngoại lệ đầy đủ | Nhiều cạnh exceptional và handler |
| Phân tích thư viện/dependency sâu | Tăng thời gian, phụ thuộc bytecode/model |
| Xử lý đệ quy với fixpoint | Có thể cần widening, summary hoặc giới hạn |

## 15. Nhận diện false positive và false negative

Phân tích liên phương thức rất hữu ích nhưng dễ bị ảnh hưởng bởi các giả định không được viết ra.

### 15.1. False positive do không phân biệt caller

```java
static String passThrough(String input) {
    return input;
}

static int onlyNonNullCaller() {
    return passThrough("valid").length();
}
```

Nếu summary chỉ nói `passThrough` “có thể trả null” do nơi khác trong chương trình gọi với `null`, analyzer có thể cảnh báo tại `onlyNonNullCaller`. Nhưng **đường gọi cụ thể** này truyền hằng `"valid"` và `passThrough` trả nguyên tham chiếu đó, nên không có đường null dereference ở đây.

Khi triage, cần kiểm tra đường caller → argument → callee → return **có khả thi** không, thay vì suppress chỉ vì mã nhìn đơn giản.

### 15.2. False positive do call graph quá rộng

Một interface có nhiều triển khai, nhưng hệ thống thực tế chỉ tạo và truyền vào một triển khai an toàn. Nếu analyzer giả định một triển khai trả `null` cũng có thể được gọi ở vị trí đó, cảnh báo có thể dư. Cần xem cấu hình dependency injection, phạm vi khởi tạo đối tượng và bằng chứng runtime type trước khi loại cảnh báo.

### 15.3. False negative do bỏ sót side effect hoặc ngoại lệ

Nếu checker chỉ xem return `void` của `fill(context, raw)` mà không mô hình hóa `context.userName = raw`, nó có thể bỏ sót null dereference ở `length(context)`.

Nếu checker chỉ dùng khai báo `throws` mà không xét unchecked exception, nó có thể bỏ sót đường `NullPointerException` từ một thư viện hoặc lời gọi dereference.

### 15.4. Kết quả “không có cảnh báo” không chứng minh toàn hệ thống an toàn

Những giới hạn phổ biến gồm:

- Phạm vi phân tích không bao gồm dependency hoặc mô hình thư viện;
- Reflection, native code, dynamic proxies, runtime class loading;
- Truy cập field từ các thread khác và data race;
- Độ sâu call graph/đệ quy bị giới hạn;
- Giá trị môi trường, cấu hình hoặc lifecycle của framework chưa được mô tả;
- Tối ưu hiệu năng làm hợp nhất context hoặc đường đi.

Cần đọc **tài liệu của quy tắc và phạm vi được hỗ trợ**, không diễn giải một cảnh báo đơn lẻ như chứng minh toàn bộ thuộc tính an toàn.

## 16. Quy trình đọc cảnh báo liên phương thức trong IDE, build và CI

Một trace minh họa:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Sink: WelcomeService.java:48, name.toUpperCase()

Source:
  HTTP request map (argument inputs)

Call chain:
  welcome(inputs)
    -> findDisplayName(inputs)
       -> Map.get("displayName")
       <- returns possible null
    <- name = possible null
  -> name.toUpperCase()

Outcome:
  NullPointerException possible if key absent
```

Tên file/dòng và rule ID chỉ là minh họa.

Quy trình triage:

1. **Xác định sink**: dereference, chia cho 0, SQL execution, thao tác tài nguyên hay API nguy hiểm nào?
2. **Truy ngược call chain**: lời gọi nào truyền giá trị sang callee, và summary nào đưa kết quả trở về?
3. **Kiểm tra đối số và điều kiện**: caller đã validate trước khi gọi chưa? Có bất biến bị công cụ bỏ qua không?
4. **Kiểm tra normal/exceptional exit**: kết quả return có thật sự tồn tại trên đường lỗi không? Có `catch` hoặc `finally` thay đổi kết quả không?
5. **Kiểm tra heap/aliasing**: callee có thay đổi đối tượng dùng chung, field hay trạng thái tài nguyên không?
6. **Kiểm tra dynamic dispatch**: các phương thức đích khả dĩ có phù hợp cấu hình thực không?
7. **Tìm witness**: tạo dữ liệu đầu vào/trình tự lời gọi tái hiện hoặc chứng minh path condition không khả thi.
8. **Sửa đúng hợp đồng**: validation, return type, xử lý `null`, exception policy, TWR hoặc API tham số hóa; tránh chỉ che cảnh báo.
9. **Đưa regression test vào CI**: chạy build, unit test và static analysis sau sửa; nếu suppress, ghi lý do và giới hạn phạm vi.

### Cách lựa chọn hành động

| Phát hiện | Hướng xử lý |
| --- | --- |
| Caller truyền `null` đến callee không cho phép `null` | Kiểm tra caller hoặc làm rõ precondition |
| Callee có thể trả `null` nhưng caller dereference vô điều kiện | Xử lý return theo hợp đồng hoặc đổi API |
| Callee ném exception mà caller chưa xử lý đúng | Chỉnh `catch`/`throws`/đường fallback, bảo toàn nguyên nhân gốc |
| Callee sửa object dẫn đến trạng thái không hợp lệ | Validate trước mutation, cân nhắc bất biến/immutability |
| Taint qua return đến SQL sink | Dùng PreparedStatement và mô hình trust phù hợp |
| Cảnh báo phát sinh vì context/dispatch không khả thi | Ghi bằng chứng; cải thiện annotation/model nếu có; suppress tối thiểu |

## 17. Bài tập thực hành và tự kiểm tra

### Bài 1 — Primitive và tham chiếu

Dự đoán kết quả:

```java
static final class Counter {
    int value;
}

static void change(int amount, Counter counter) {
    amount = 100;
    counter.value = 9;
    counter = new Counter();
    counter.value = 50;
}

static void example() {
    int amount = 4;
    Counter counter = new Counter();
    counter.value = 1;

    change(amount, counter);
    System.out.println(amount);
    System.out.println(counter.value);
}
```

Giải thích điều gì được truyền từ caller sang callee và điều gì được cập nhật trên heap.

### Bài 2 — Truyền giá trị trả về có thể null

```java
static String choose(boolean enabled) {
    return enabled ? "ready" : null;
}

static int length(boolean enabled) {
    return choose(enabled).length();
}
```

Viết hai đường đi cụ thể và nêu đầu vào nào gây NPE. Một summary tối thiểu của `choose` cần biểu diễn thông tin nào?

### Bài 3 — Ngoại lệ đi qua ba tầng

```java
static int c(String text) {
    return Integer.parseInt(text);
}

static int b(String text) {
    return c(text);
}

static int a(String text) {
    try {
        return b(text);
    } catch (NumberFormatException error) {
        return -1;
    }
}
```

Với `text = "oops"`, ngoại lệ phát sinh ở đâu, đi qua những phương thức nào và bị bắt ở đâu? Có giá trị `int` bình thường nào được trả từ `c` không?

### Bài 4 — Chỉ trả `void` nhưng vẫn truyền trạng thái

```java
static final class State {
    String token;
}

static void setToken(State state, String value) {
    state.token = value;
}

static int consume(State state) {
    return state.token.length();
}
```

Nếu caller tạo `State` rồi gọi `setToken(state, null)` và `consume(state)`, một analyzer cần mô hình hóa điều gì ngoài giá trị trả về?

### Bài 5 — Hai caller và summary thô

```java
static String same(String s) {
    return s;
}

static int good() {
    return same("abc").length();
}

static int bad() {
    return same(null).length();
}
```

Tại sao summary “`same` trả `MaybeNull`” dễ tạo false positive ở `good`? Summary nào đủ quan hệ để phân biệt?

### Bài 6 — Taint qua nhiều lời gọi

```java
static String input(java.util.Map<String, String> map) {
    return map.get("name");
}

static String sql(String name) {
    return "SELECT * FROM users WHERE name = '" + name + "'";
}

static void execute(java.sql.Statement statement,
                    java.util.Map<String, String> map)
        throws java.sql.SQLException {
    statement.executeQuery(sql(input(map))).close();
}
```

Hãy đánh dấu source, điểm truyền qua đối số/return và sink; giải thích cách sửa thay vì chỉ “escape chuỗi”.

### Bài 7 — Call graph và virtual dispatch

Trong ví dụ `Formatter` ở mục 8, giả sử chỉ có `TrimFormatter` được khởi tạo và truyền vào `length` trên mọi đường khả thi. Nếu công cụ vẫn cảnh báo return có thể `null` do `NullFormatter`, cần tìm bằng chứng gì để xác nhận false positive?

### Bài 8 — Return khác exceptional exit

```java
static int parse(String s) {
    return Integer.parseInt(s);
}

static int caller(String s) {
    int value = 10;
    try {
        value = parse(s);
    } catch (NumberFormatException error) {
        return value;
    }
    return value;
}
```

Với `s = "bad"`, phương thức trả gì? Vì sao không thể nói `value` đã nhận kết quả từ `parse` trước khi `catch` chạy?

### Gợi ý đáp án

- **Bài 1:** In `4` và `9`. Tham số primitive được sao chép; `counter.value` thay đổi trên đối tượng caller cùng giữ tham chiếu; gán lại biến tham số `counter` không thay đổi tham chiếu ở caller.
- **Bài 2:** `enabled=true` trả `4`; `false` trả `null` từ `choose`, `length()` gây NPE. Summary tốt: `enabled=true ⇒ return non-null`, `enabled=false ⇒ return null`.
- **Bài 3:** `Integer.parseInt("oops")` ném `NumberFormatException` bên trong `c`; ngoại lệ truyền qua `c` và `b`, bị `catch` trong `a` bắt; `a` trả `-1`. Không có `int` bình thường từ `c` trên đường đó.
- **Bài 4:** Cần truyền quan hệ tham chiếu tới `State`, hiệu ứng ghi `state.token = null` và thao tác đọc tại `consume`; `void` không đồng nghĩa “không tác dụng”.
- **Bài 5:** Một summary gộp đầu vào của hai caller có thể tạo return `MaybeNull` cho cả hai. Summary có quan hệ `return == arg0` cho biết `good` nhận hằng khác null, còn `bad` nhận `null`.
- **Bài 6:** Source: `map.get("name")`; qua `input` return → `sql` argument → `sql` return; sink: `Statement.executeQuery(String)`. Nên dùng `PreparedStatement` và bind tham số, không nối dữ liệu người dùng vào cú pháp SQL.
- **Bài 7:** Xác minh tập đối tượng có thể được truyền tại call site, cấu hình dependency injection/lifecycle, mọi nơi khởi tạo và dispatch; kiểm tra `formatter` có thể `null` hay không. Chỉ suppress nếu đường `NullFormatter` thực sự không khả thi.
- **Bài 8:** Trả `10`. `parse("bad")` ném ngoại lệ trước khi có giá trị return, nên phép gán `value = parse(s)` không hoàn tất và caller vẫn giữ `value = 10`.

## 18. Tổng kết kiến thức cốt lõi

- **Liên phương thức** nghĩa là nối các luồng dữ liệu và điều khiển **giữa caller với callee**, không chỉ xét từng phương thức biệt lập.
- Java **pass by value**: đối số primitive được sao chép, tham chiếu cũng được sao chép; nhưng callee có thể thay đổi **đối tượng chung**, làm caller quan sát được.
- Dữ liệu chảy qua **đối số → tham số**, **return → kết quả lời gọi**, **heap effect**, và **ngoại lệ → handler/caller**. Những đường này phải được phân biệt.
- Một **method summary** có thể biểu diễn tiền điều kiện, return, ngoại lệ, heap/alias và taint; summary càng giàu quan hệ càng có khả năng giảm false positive.
- **Call graph** và **dynamic dispatch** quyết định những callee nào có thể chạy; call graph thiếu đích có thể gây false negative, còn quá rộng có thể tạo false positive.
- **Context sensitivity** giúp tách caller; **path sensitivity** và **heap modeling** giải quyết những chiều chính xác khác. Không có kỹ thuật đơn lẻ bảo đảm mọi kết luận là đúng.
- Một ngoại lệ từ callee có thể **bỏ qua phép gán return**, nhưng những **tác dụng phụ đã xảy ra** trước ngoại lệ vẫn cần được giữ.
- Với cảnh báo Java trong IDE/build/CI, luôn truy nguyên **nguồn dữ liệu, đường gọi, đối số, giá trị trả về, ngoại lệ, heap và điều kiện khả thi**, sau đó sửa theo hợp đồng nghiệp vụ và xác minh bằng test.

**Thuật ngữ:** intraprocedural analysis, interprocedural analysis, caller, callee, call site, call graph, argument-to-parameter mapping, normal return, exceptional return, method summary, precondition, postcondition, heap effect, aliasing, points-to analysis, dynamic dispatch, context sensitivity, path sensitivity, taint source, sink, nullability, false positive, false negative, fixpoint.

**Định hướng đọc thêm:** Java Language Specification về truyền đối số, đánh giá lời gọi phương thức và xử lý ngoại lệ; tài liệu về *interprocedural data-flow analysis* và các thuật toán *call/return matching*. Các tên rule và trace trong bài là ví dụ giảng dạy, không đại diện định dạng hoặc mức bảo đảm của một sản phẩm static analysis cụ thể.
