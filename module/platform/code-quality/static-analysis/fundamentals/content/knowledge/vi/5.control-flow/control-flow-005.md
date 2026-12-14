# Đường đi qua return, throw, catch và finally

> **Bối cảnh:** Bài thuộc chương **Luồng điều khiển** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun hướng tới việc hiểu phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển (CFG), luồng dữ liệu và diễn giải trừu tượng đến phát hiện lỗi, nguy cơ bảo mật, đánh giá false positive và tích hợp công cụ vào IDE, build, CI. Bài này tập trung vào những đường đi mà chương trình có thể rời một khối lệnh, đặc biệt khi có `return`, `throw`, `catch` và `finally`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **hoàn thành bình thường** (*normal completion*) và **hoàn thành đột ngột** (*abrupt completion*) của một câu lệnh/khối lệnh Java.
2. Dự đoán đường thực thi khi gặp `return`, `throw`, các `catch` và `finally`, kể cả khi nhiều cơ chế này lồng nhau.
3. Hiểu rằng biểu thức `return` được tính **trước** khi chạy `finally`, còn một `return` hoặc ngoại lệ mới trong `finally` có thể **thay thế** kết quả đang chờ.
4. Dựng các cạnh bình thường và cạnh ngoại lệ trong CFG; giải thích ảnh hưởng của chúng đến *reachability*, *data flow*, phát hiện rò rỉ tài nguyên và cảnh báo.
5. Phân biệt `finally` với `try-with-resources`, hiểu thứ tự đóng tài nguyên và **suppressed exception**.
6. Đọc và xác minh cảnh báo phân tích tĩnh liên quan đến nhánh bị bỏ sót, ngoại lệ bị che khuất và tài nguyên chưa được giải phóng.

## 1. Trước hết, hãy phân biệt hai cách kết thúc một khối lệnh

Một khối có thể **hoàn thành bình thường** khi chạy hết lệnh mà không có sự kiện chuyển điều khiển bất thường; khi đó chương trình tiếp tục ở câu lệnh sau khối.

Một khối **hoàn thành đột ngột** khi có một lý do điều khiển cần được xử lý ở nơi khác, chẳng hạn:

- `return`: yêu cầu kết thúc phương thức và chuyển giá trị về nơi gọi (nếu có).
- `throw`: ném một đối tượng thuộc `Throwable` hoặc một lớp con, khiến chương trình tìm nơi xử lý ngoại lệ.
- `break`, `continue`: chuyển điều khiển trong vòng lặp hoặc cấu trúc được phép tương ứng.

Trọng tâm bài này là `return` và `throw`. `catch` có thể **xử lý một ngoại lệ** để điều khiển tiếp tục theo đường bình thường hoặc chuyển sang một lý do đột ngột mới. `finally` có thể chạy trong cả hai trường hợp trước khi phương thức hoặc khối bao quanh kết thúc.

### Ví dụ khởi đầu

```java
static int classify(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value must be nonnegative");
    }
    if (value == 0) {
        return 0;
    }
    return 1;
}
```

| Đầu vào | Đường đi | Kết quả |
| --- | --- | --- |
| `-5` | Kiểm tra thứ nhất đúng → `throw` | `IllegalArgumentException` truyền ra nơi gọi nếu không được bắt |
| `0` | Kiểm tra thứ nhất sai → thứ hai đúng → `return 0` | Phương thức trả về `0` |
| `8` | Hai điều kiện đều sai → `return 1` | Phương thức trả về `1` |

Sau khi thực hiện một lệnh `return`, mã nằm sau lệnh đó trên **cùng đường đi** không được thực thi. Sau khi thực hiện `throw`, các lệnh tiếp theo trong cùng khối cũng bị bỏ qua, trừ khi điều khiển đi đến một handler thích hợp hoặc qua khối `finally`.

Đặc biệt, `return` trong `try` **không có nghĩa** điều khiển nhảy thẳng tới nơi gọi khi có `finally` cần chạy. Giá trị trả về có thể đã được tính, nhưng việc kết thúc phương thức vẫn phải đi qua `finally`.

## 2. `return`: kết thúc phương thức và giá trị được tính lúc nào?

`return` có thể trả một giá trị hoặc không:

```java
static int square(int n) {
    return n * n;
}

static void logValue(int n) {
    System.out.println(n);
    return; // Hợp lệ với phương thức void
}
```

Với `return expression;`, Java đánh giá **biểu thức trước**, chuẩn bị giá trị trả về, rồi thực thi những `finally` liên quan. Điều này quan trọng khi `finally` thay đổi biến hoặc trạng thái.

### 2.1. Giá trị primitive được chốt trước khi vào `finally`

```java
static int example() {
    int points = 10;
    try {
        return points;
    } finally {
        points = 99;
        System.out.println("finally: " + points);
    }
}
```

Lời gọi `example()`:

1. Đánh giá biểu thức `points` thành `10`.
2. Chạy `finally`, gán biến cục bộ `points = 99` và in `finally: 99`.
3. Do `finally` hoàn thành bình thường, phương thức trả về **`10`**, không phải `99`.

Không nên hiểu `return points` như “sau khi chạy mọi thứ, hãy đọc giá trị hiện tại của `points`”. Biểu thức trả về đã được đánh giá trước `finally`.

### 2.2. Nhưng đối tượng được trả về vẫn có thể bị thay đổi

```java
import java.util.ArrayList;
import java.util.List;

static List<String> createMessages() {
    List<String> messages = new ArrayList<>();
    try {
        messages.add("before");
        return messages;
    } finally {
        messages.add("after");
    }
}
```

Phương thức trả về **tham chiếu** tới một danh sách. `finally` thay đổi **chính đối tượng đó**, nên danh sách trả về chứa cả `"before"` và `"after"`.

| Trường hợp | Điều được chuẩn bị trước `finally` | Ảnh hưởng của thay đổi trong `finally` |
| --- | --- | --- |
| Trả về `int` | Giá trị nguyên đã tính | Gán lại biến cục bộ không đổi giá trị trả về |
| Trả về tham chiếu `List` | Tham chiếu tới đối tượng | Thay đổi nội dung đối tượng có thể được người gọi quan sát |
| Trả về biểu thức gây ngoại lệ | Không có giá trị trả về thành công | Ngoại lệ phát sinh trước; `finally` liên quan vẫn có thể được chạy |

Nếu biểu thức trong `return` **tự ném ngoại lệ**, quá trình đánh giá không tạo ra giá trị trả về thành công. Luồng xử lý ngoại lệ tiếp tục theo quy tắc `try`/`catch`/`finally`.

## 3. `throw`: tạo đường đi ngoại lệ

`throw expression;` yêu cầu biểu thức có kiểu phù hợp với `Throwable`. Khi ném ngoại lệ, Java tìm bộ xử lý thích hợp theo cấu trúc bao quanh và ngăn xếp lời gọi.

```java
static int parsePositive(String text) {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Must be positive");
    }
    return value;
}
```

Phương thức có ít nhất ba loại kết quả:

- `text = "12"`: phương thức trả về `12`.
- `text = "0"`: `throw new IllegalArgumentException(...)` được thực hiện.
- `text = "abc"`: `Integer.parseInt(text)` có thể tự ném `NumberFormatException`. Không có câu lệnh `throw` rõ ràng ở vị trí đó, nhưng vẫn có **cạnh ngoại lệ** trong đồ thị.

Vì vậy, CFG của một chương trình Java có thể chứa những đường ngoại lệ **không xuất phát từ từ khóa `throw`**. Ví dụ khác gồm dereference `null`, chia số nguyên cho 0, truy cập mảng sai chỉ số, cast tham chiếu không hợp lệ và lời gọi phương thức bất kỳ có thể ném ngoại lệ.

### Checked và unchecked exceptions

| Phân nhóm | Ví dụ | Hệ quả về kiểu/khai báo |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException` | Trình biên dịch yêu cầu phương thức phải xử lý hoặc khai báo theo quy tắc kiểm tra ngoại lệ |
| **Unchecked exception** | `NullPointerException`, `IllegalArgumentException`, `ArithmeticException`, các lớp con của `Error` | Không bắt buộc khai báo hoặc `catch` theo cơ chế checked exception |

“Unchecked” không có nghĩa được bỏ qua ở runtime. Nó vẫn chuyển điều khiển và đi qua `finally` phù hợp. Một công cụ phân tích tĩnh phải quan tâm cả lỗi ngầm định và ngoại lệ chưa được khai báo trong `throws`.

## 4. `catch`: ngoại lệ nào được xử lý ở đâu?

Một `catch` chỉ được chọn khi có ngoại lệ phát sinh từ **khối `try` gắn với nó** (bao gồm, với `try-with-resources`, quá trình khởi tạo và đóng tài nguyên theo quy tắc tương ứng), và kiểu runtime của ngoại lệ tương thích với tham số `catch`. Các `catch` được xét theo **thứ tự khai báo**, handler phù hợp đầu tiên sẽ được thực thi.

```java
static String describe(String text) {
    try {
        int number = Integer.parseInt(text);
        return "value=" + number;
    } catch (NumberFormatException error) {
        return "not a number";
    }
}
```

- `describe("42")` trả `"value=42"`, không vào `catch`.
- `describe("nope")`: `parseInt` ném `NumberFormatException`, nên chạy `catch` và trả `"not a number"`.
- Ngoại lệ thuộc loại khác, nếu có, sẽ truyền ra nơi gọi khi không có `catch` tương ứng.

### 4.1. Thứ tự `catch` và tính tới được

Vì `IllegalArgumentException` là lớp con của `RuntimeException`, hãy bắt loại **cụ thể trước** loại bao quát:

```java
static String categorize(String input) {
    try {
        int value = Integer.parseInt(input);
        if (value < 0) {
            throw new IllegalArgumentException("negative");
        }
        return "ok";
    } catch (NumberFormatException error) {
        return "not numeric";
    } catch (IllegalArgumentException error) {
        return "invalid argument";
    }
}
```

Thứ tự trên hợp lệ: `NumberFormatException` là một lớp con của `IllegalArgumentException`, nên handler cụ thể xuất hiện trước. Đảo ngược hai `catch` khiến handler `NumberFormatException` sau đó **không tới được**, dẫn đến lỗi biên dịch.

### 4.2. Một `catch` không bắt ngoại lệ ném từ chính nó

```java
static void rethrowExample() {
    try {
        throw new IllegalArgumentException("original");
    } catch (IllegalArgumentException error) {
        throw new IllegalStateException("from catch");
    }
}
```

`IllegalStateException` phát sinh trong `catch` **không được bắt lại bởi một `catch` anh em của cùng `try`**. Nó cần handler ở cấu trúc bao ngoài hoặc sẽ truyền tới nơi gọi. Nếu có `finally` gắn với `try` này, `finally` vẫn tham gia trước khi ngoại lệ mới truyền ra.

### 4.3. Multi-catch

Khi nhiều loại ngoại lệ chia sẻ cách xử lý, Java hỗ trợ `catch (A | B error)`:

```java
static String readOrFallback(String input) {
    try {
        int parsed = Integer.parseInt(input);
        if (parsed == 0) {
            throw new IllegalStateException("zero");
        }
        return "n=" + parsed;
    } catch (NumberFormatException | IllegalStateException error) {
        return "fallback";
    }
}
```

Các loại trong cùng multi-catch không được có quan hệ cha–con khiến một loại bao trùm loại kia. Điều quan trọng với phân tích tĩnh là **mỗi loại ngoại lệ có thể đi tới cùng một handler**, nhưng từ đó có thể phát sinh giá trị/đường đi khác nhau.

## 5. `finally`: khối dọn dẹp nằm trên nhiều đường thoát

Cấu trúc phổ biến:

```java
try {
    // Công việc chính
} catch (SomeException error) {
    // Xử lý ngoại lệ phù hợp
} finally {
    // Công việc cần thực hiện khi rời cấu trúc try
}
```

Khi điều khiển rời cấu trúc `try`/`catch`, `finally` được thực thi nếu luồng thực thi Java còn tiếp tục theo ngữ nghĩa thông thường. Điều đó bao gồm:

- Khối `try` hoàn thành bình thường.
- `try` thực hiện `return`.
- `try` ném ngoại lệ được `catch` xử lý.
- `try` ném ngoại lệ không có `catch` phù hợp.
- `catch` hoàn thành bình thường, `return` hoặc ném ngoại lệ mới.
- Các trường hợp chuyển điều khiển như `break`/`continue` khỏi phạm vi `try`.

**Không nên nói “`finally` luôn chạy trong mọi tình huống vật lý”.** Tiến trình bị kết thúc đột ngột, JVM dừng, `System.exit(...)` thành công hoặc máy bị mất điện có thể khiến khối này không được thực thi. Ngay trong chương trình thông thường, nếu có vòng lặp không kết thúc thì không đến thời điểm rời `try` để vào `finally`.

### 5.1. Ví dụ tổng hợp có đủ `return`, `throw`, `catch` và `finally`

```java
static String loadName(boolean cached, boolean failed) {
    try {
        if (cached) {
            return "cache";
        }
        if (failed) {
            throw new IllegalStateException("storage unavailable");
        }
        return "database";
    } catch (IllegalStateException error) {
        return "fallback";
    } finally {
        System.out.println("audit");
    }
}
```

| `cached` | `failed` | Đường đi trong `try` | `catch` có chạy? | Kết quả sau `finally` |
| --- | --- | --- | --- | --- |
| `true` | `false` hoặc `true` | `return "cache"` | Không | In `audit`, trả `"cache"` |
| `false` | `false` | `return "database"` | Không | In `audit`, trả `"database"` |
| `false` | `true` | `throw IllegalStateException` | Có | `catch` chuẩn bị trả `"fallback"`, in `audit`, trả `"fallback"` |

Trong ví dụ, `finally` chỉ in ra màn hình và hoàn thành bình thường. Vì vậy, nó **không thay đổi** giá trị trả về đang chờ. Nếu `finally` chứa lệnh có thể ném ngoại lệ, kết quả cần được phân tích lại.

### 5.2. Quy tắc quan trọng: `finally` có thể ghi đè lý do kết thúc trước đó

Bảng này thể hiện thứ tự ưu tiên ngữ nghĩa:

| Điều xảy ra trước `finally` | `finally` kết thúc | Kết quả cuối cùng |
| --- | --- | --- |
| `return A` | Bình thường | Trả `A` |
| `throw E1` | Bình thường | Tiếp tục ném `E1` (hoặc theo handler đã chọn) |
| `return A` | `return B` | Trả `B`; `A` bị thay thế |
| `throw E1` | `return B` | Trả `B`; `E1` bị che khuất |
| `return A` | `throw E2` | Ném `E2`; giá trị `A` không được trả |
| `throw E1` | `throw E2` | Ném `E2`; `E1` bị che khuất nếu không được giữ lại tường minh |

Ví dụ “`return` trong `finally`”:

```java
static int overwrittenReturn() {
    try {
        return 1;
    } finally {
        return 2; // Không nên làm: che khuất kết quả trước đó
    }
}
```

`overwrittenReturn()` trả **`2`**, không phải `1`. Không có lỗi biên dịch bắt buộc, nhưng nhiều công cụ chất lượng có thể cảnh báo vì `return` trong `finally` gây khó hiểu và che giấu lỗi.

Ví dụ “ngoại lệ trong `finally` thay thế ngoại lệ ban đầu”:

```java
static void overwrittenException() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup failed");
    }
}
```

Người gọi thấy **`IllegalStateException("cleanup failed")`**. Ngoại lệ `IllegalArgumentException("original")` không tự động được gắn vào `getSuppressed()` trong `try-finally` thông thường.

Điều này rất quan trọng khi kiểm tra code dọn dẹp: nếu `close()` hoặc `flush()` trong `finally` ném ngoại lệ mới, nó có thể **che mất nguyên nhân sự cố ban đầu**.

## 6. Dựng CFG có cạnh thường và cạnh ngoại lệ

Một **control-flow graph (CFG)** gồm các nút biểu diễn khối lệnh và các cạnh biểu diễn khả năng điều khiển chuyển giữa chúng. Với `try`/`catch`/`finally`, cần phân biệt:

- **Normal edge:** thực thi tiếp khi không có ngoại lệ hoặc khi một handler hoàn thành bình thường.
- **Exceptional edge:** chuyển sang handler khi lệnh ném ngoại lệ.
- **Pending return / pending exception:** kết quả đang chờ khi `finally` phải chạy trước khi thực sự rời phương thức.

Xét phương thức:

```java
static int calculate(int denominator) {
    try {
        if (denominator == 0) {
            throw new IllegalArgumentException("zero");
        }
        return 100 / denominator;
    } catch (IllegalArgumentException error) {
        return -1;
    } finally {
        System.out.println("finished");
    }
}
```

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Vào try"] --> B{"denominator == 0?"}
    B -->|"Có"| C["throw IllegalArgumentException"]
    B -->|"Không"| D["Tính 100 / denominator và chuẩn bị return"]
    C --> E["catch IllegalArgumentException: chuẩn bị return -1"]
    D --> F["finally: in finished"]
    E --> F
    F --> G{"finally hoàn thành bình thường?"}
    G -->|"Có"| H["Hoàn tất return đang chờ"]
    G -->|"Không: ném ngoại lệ"| I["Truyền ngoại lệ mới ra caller"]
```

Sơ đồ mô tả các đường liên quan tới ví dụ; trong CFG tổng quát còn có thể có cạnh ngoại lệ từ các lệnh khác, chẳng hạn `System.out.println` hoặc phép gọi phương thức trong `finally`. Với `denominator == 0`, nhánh `throw` được handler bắt, và giá trị chờ trả cuối cùng là `-1`; với các giá trị còn lại, kết quả là phép chia nguyên `100 / denominator`, trừ khi thao tác khác ném ngoại lệ.

**Điểm phải giữ đúng khi xây CFG:** Không vẽ một cạnh `return` từ bên trong `try` đi thẳng ra khỏi phương thức mà bỏ qua `finally`. Cũng không được giả định ngoại lệ phát sinh **trong chính `finally`** sẽ bị bắt bởi các `catch` gắn với khối `try` đó.

### 6.1. Vì sao CFG thực tế phức tạp hơn sơ đồ nguồn?

Một lời gọi như `service.fetch()` có thể:

1. Trả về bình thường;
2. Ném `IOException` hoặc ngoại lệ khai báo;
3. Ném ngoại lệ unchecked;
4. Gây hiệu ứng phụ trước khi ném.

Trong bytecode JVM, trình biên dịch sử dụng **exception tables** cùng các lệnh JVM để biểu diễn vùng bắt ngoại lệ và handler. Mã của `finally` có thể được sao chép/biến đổi trong bytecode theo chiến lược của compiler. Vì vậy, công cụ phân tích bytecode phải khôi phục **ngữ nghĩa luồng điều khiển**, không dựa vào giả định rằng luôn có đúng một khối lệnh `finally` độc lập như trong nguồn.

Các cạnh ngoại lệ có thể làm **tăng số đường đi** rất nhiều. Một công cụ thực tế có thể xấp xỉ các loại ngoại lệ hoặc mô hình hóa một tập con, dẫn đến trade-off giữa hiệu năng, mức độ bao phủ và false positive.

## 7. `catch` và `finally` không giải quyết thay nhau một vấn đề

`catch` dùng để **xử lý ngoại lệ phù hợp**; `finally` dùng để thực hiện công việc khi rời cấu trúc. Chúng không thể thay thế hoàn toàn cho nhau.

Ví dụ:

```java
static int safeDivision(int numerator, int denominator) {
    try {
        return numerator / denominator;
    } catch (ArithmeticException error) {
        return 0;
    } finally {
        System.out.println("division attempted");
    }
}
```

- `denominator != 0`: chuẩn bị trả thương số, chạy `finally`, trả thương số.
- `denominator == 0`: phép chia nguyên ném `ArithmeticException`, `catch` chuẩn bị trả `0`, chạy `finally`, trả `0`.

Cần lưu ý rằng trả `0` khi chia cho 0 là **chính sách nghiệp vụ minh họa**, không phải một cách xử lý luôn đúng. Nếu `0` có thể bị hiểu là kết quả thành công, cách xử lý đó có thể che khuất lỗi. Trong hệ thống thực tế, có thể phù hợp hơn khi báo lỗi nhập liệu hoặc dùng một kiểu kết quả mô tả trạng thái thất bại.

### 7.1. Bắt ngoại lệ không sửa nguyên nhân

```java
static String displayName(User user) {
    try {
        return user.getName();
    } catch (NullPointerException error) {
        return "unknown";
    }
}
```

Lời gọi `user.getName()` vẫn có thể dereference `null`. Việc `catch` xử lý `NullPointerException` chỉ làm thay đổi **đường thoát sau khi lỗi đã xảy ra**. Nó có thể còn vô tình bắt `NullPointerException` do code **bên trong** `getName()` gây ra, khiến nguyên nhân khó chẩn đoán.

Nếu quy tắc nghiệp vụ cho phép thiếu `user`, cách thể hiện rõ ràng hơn:

```java
static String displayName(User user) {
    if (user == null) {
        return "unknown";
    }
    return user.getName();
}
```

Cảnh báo null dereference của công cụ phân tích tĩnh không nhất thiết trở thành false positive chỉ vì có `catch`. Cần xét loại cảnh báo: **“có dereference của null”** và **“ngoại lệ không được xử lý”** là hai thuộc tính khác nhau.

## 8. Dọn tài nguyên: `finally` và `try-with-resources`

Sử dụng `finally` để đóng tài nguyên từng là cách phổ biến:

```java
static String readFirstLine(java.io.BufferedReader reader)
        throws java.io.IOException {
    try {
        return reader.readLine();
    } finally {
        reader.close();
    }
}
```

Ưu điểm: cố gắng gọi `close()` khi rời khối. Nhưng có một vấn đề: nếu `readLine()` ném `IOException` rồi `close()` cũng ném `IOException`, ngoại lệ từ `close()` **thay thế** ngoại lệ đọc ban đầu.

Để quản lý tài nguyên triển khai `AutoCloseable`, Java hỗ trợ **try-with-resources (TWR)**. Trong nhiều trường hợp, đây là lựa chọn tốt hơn:

```java
static String readFirstLine(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader = java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

TWR đóng tài nguyên **tự động khi thoát khỏi khối**, kể cả `return` hay ngoại lệ, theo thứ tự **ngược với thứ tự khai báo** nếu có nhiều tài nguyên. Một số `AutoCloseable.close()` có thể ném ngoại lệ; việc đóng thất bại vẫn là một đường ngoại lệ cần xét.

### 8.1. Suppressed exception: giữ lại nguyên nhân ban đầu

```java
final class FailingClose implements AutoCloseable {
    @Override
    public void close() {
        throw new IllegalStateException("close failed");
    }
}

static void demonstrateSuppressed() {
    try (FailingClose resource = new FailingClose()) {
        throw new IllegalArgumentException("work failed");
    } catch (RuntimeException error) {
        System.out.println(error.getMessage());
        for (Throwable suppressed : error.getSuppressed()) {
            System.out.println(suppressed.getMessage());
        }
    }
}
```

Kết quả:

```text
work failed
close failed
```

Lý do:

1. Thân `try` ném `IllegalArgumentException("work failed")`.
2. TWR gọi `close()`, phát sinh thêm `IllegalStateException("close failed")`.
3. Ngoại lệ từ thân `try` được giữ làm **primary exception**; ngoại lệ đóng tài nguyên được gắn qua `addSuppressed(...)`.
4. `catch` nhận primary exception và đọc danh sách `getSuppressed()`.

Đây là **quy tắc riêng của TWR**; đừng mặc định Java sẽ tự đưa ngoại lệ `finally` thông thường vào danh sách suppressed.

Nếu **thân `try` hoàn thành bình thường** nhưng `close()` ném ngoại lệ, ngoại lệ đóng tài nguyên trở thành ngoại lệ chính. Nếu có nhiều tài nguyên, chúng được đóng theo thứ tự ngược khai báo; trường hợp nhiều lỗi đóng cần xét primary và suppressed theo quy tắc TWR.

### 8.2. Thứ tự thực hiện khi TWR có cả `catch` và `finally`

```java
try (Resource resource = openResource()) {
    use(resource);
} catch (Exception error) {
    handle(error);
} finally {
    audit();
}
```

Đây là ví dụ cấu trúc, trong đó `Resource`, `openResource`, `use`, `handle` và `audit` là tên minh họa.

Thứ tự khái niệm:

1. Khởi tạo tài nguyên.
2. Thực hiện thân `try`.
3. Đóng tài nguyên theo quy tắc TWR.
4. Xét `catch` tương ứng với ngoại lệ từ khởi tạo, thân `try` hoặc `close()`.
5. Chạy `finally` ngoài cùng.

Điều này giúp đọc đúng cảnh báo: một ngoại lệ từ `close()` có thể **được `catch` bên ngoài xử lý**, nhưng không thể bỏ qua quá trình đóng tài nguyên khi vẽ đường đi.

## 9. Phân tích tĩnh dùng những đường đi này để kiểm tra gì?

Một công cụ phân tích tĩnh Java có thể dựa vào CFG để truyền trạng thái qua nhánh thường lẫn nhánh ngoại lệ. Những thuộc tính thường được kiểm tra:

| Mục tiêu | Câu hỏi theo đường đi |
| --- | --- |
| **Reachability / dead code** | Lệnh này có thể tới được từ đầu phương thức không? Một `return`/`throw` có làm nhánh sau không tới được? |
| **Missing return / definite assignment** | Mọi đường thoát bình thường có trả giá trị hoặc gán biến như ngôn ngữ yêu cầu không? |
| **Resource leak** | Có đường thoát nào bỏ qua `close()`, kể cả do ngoại lệ phát sinh giữa chừng không? |
| **Exception masking** | Lệnh trong `finally` hoặc quá trình cleanup có thay thế ngoại lệ/giá trị ban đầu không? |
| **Null dereference** | Có đường đi qua `catch`/`finally` khiến tham chiếu có thể `null` tại dereference không? |
| **Exception propagation** | Ngoại lệ nào được bắt, ngoại lệ nào vẫn có thể truyền tới caller? |
| **Security control flow** | Có đường đi lỗi bỏ qua kiểm tra, giải phóng hoặc bước ghi audit quan trọng không? |

### 9.1. Đường thoát bất ngờ có thể làm rò rỉ tài nguyên

```java
static void copy(java.io.InputStream input, java.io.OutputStream output)
        throws java.io.IOException {
    byte[] buffer = new byte[4096];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
    output.close();
    input.close();
}
```

Nếu `read` hoặc `write` ném `IOException`, hai lệnh `close()` ở cuối có thể bị bỏ qua. Nếu `output.close()` ném ngoại lệ, `input.close()` cũng có thể không được gọi. Một checker theo đường ngoại lệ có cơ sở báo nguy cơ rò rỉ tài nguyên **nếu phương thức chịu trách nhiệm sở hữu và đóng các stream đó**.

Tuy nhiên, hợp đồng về **ownership** rất quan trọng: nếu caller sở hữu `input`/`output` và sẽ đóng chúng, việc không đóng trong `copy` không nhất thiết là lỗi. Phân tích phải phân biệt quyền sở hữu tài nguyên hoặc ghi rõ giả định.

Với phương thức tạo và sở hữu tài nguyên, TWR thường làm đường thoát đơn giản và an toàn hơn. Với stream nhận từ caller, API cần quy định rõ bên nào chịu trách nhiệm đóng.

### 9.2. Một phân tích nhạy theo đường đi có thể loại false positive

```java
static String choose(String input) {
    try {
        if (input == null) {
            return "none";
        }
        return input.trim();
    } finally {
        System.out.println("done");
    }
}
```

Tại `input.trim()`, nhánh `input == null` đã `return`; vì vậy đường đi còn lại có `input != null`. `finally` chạy sau khi quyết định trả kết quả nên **không tạo một đường quay ngược** từ nhánh `return "none"` tới `input.trim()`.

Một công cụ chỉ hợp nhất thông tin kiểu “`input` có thể `null`” mà không xét đường đi có thể báo dư. Công cụ nhạy theo luồng/đường đi có thể xác nhận phép gọi `trim()` an toàn đối với `null`.

Lưu ý phân tích này chỉ nói về **null dereference tại `trim()`**, không chứng minh `finally` không ném ngoại lệ hoặc toàn phương thức luôn trả thành công.

### 9.3. Những giới hạn của phân tích ngoại lệ

- Công cụ có thể bỏ sót các cạnh ngoại lệ **ngầm định** nếu mô hình hóa chưa đầy đủ.
- Lời gọi tới thư viện có thể bị mô hình hóa bảo thủ: công cụ giả sử phương thức ném thêm loại ngoại lệ để tránh bỏ sót.
- Reflection, native code, class loading động và nhiều luồng tạo đường đi khó suy luận chính xác.
- `finally` có side effect hoặc gọi API có thể ném ngoại lệ, khiến kết quả trả về hoặc trạng thái tài nguyên khó dự đoán.
- Một cảnh báo “unhandled exception” cần được đọc theo **loại ngoại lệ và phạm vi handler** mà công cụ xem xét; checked và unchecked có quy tắc kiểm tra compile-time khác nhau.

Hệ quả là có thể xuất hiện **false positive** nếu công cụ mô hình hóa đường đi không khả thi; hoặc **false negative** nếu bỏ qua đường ngoại lệ thực tế. Đọc trace và giả định của công cụ trước khi suppress.

## 10. Những nhầm lẫn thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “`return` trong `try` bỏ qua `finally`.” | `finally` liên quan vẫn phải thực thi trước khi hoàn tất return trong luồng bình thường của JVM. |
| “`finally` luôn chạy, kể cả khi tiến trình bị kill.” | Không bảo đảm khi JVM/tiến trình kết thúc đột ngột hoặc không bao giờ rời `try`. |
| “`catch` bắt mọi ngoại lệ trong cả `catch` và `finally` cùng cấp.” | Handler gắn với `try` xử lý ngoại lệ từ vùng được bảo vệ; lỗi phát sinh trong chính `catch`/`finally` cần handler bên ngoài. |
| “Lỗi đã được `catch` nên không cần cảnh báo null dereference.” | Ngoại lệ có thể vẫn đã xảy ra; catch chỉ thay đổi cách xử lý sau đó. |
| “`finally` ném lỗi thì lỗi trước đó tự vào `getSuppressed()`.” | Cơ chế suppressed exception tự động là đặc trưng của TWR, không phải mọi `finally`. |
| “Dọn dẹp bằng hai `close()` liên tiếp ở cuối là đủ.” | Một ngoại lệ hoặc `return` sớm có thể bỏ qua các lệnh cuối. |
| “`return value` đọc lại biến sau `finally`.” | Biểu thức return được đánh giá trước; `finally` có thể sửa đối tượng được trả về nhưng không gán lại giá trị primitive đã chuẩn bị. |
| “Bắt `Exception` xử lý mọi `Throwable`.” | `Error` không phải lớp con của `Exception`; cần phân biệt kiểu và không tùy tiện bắt mọi lỗi nghiêm trọng. |

### Khi nào nên tránh `return` trong `finally`?

Gần như mọi trường hợp viết code ứng dụng thông thường đều nên tránh vì:

- Dễ che khuất ngoại lệ quan trọng.
- Làm mất kết quả của `return` ở khối `try`/`catch`.
- Khi đọc code phải nhớ thêm quy tắc ưu tiên của `finally`.
- Công cụ static analysis có thể đánh dấu là code smell hoặc lỗi theo policy.

Thay vào đó, dùng `finally` cho cleanup không làm thay đổi điều khiển khi có thể, và dùng TWR khi quản lý tài nguyên `AutoCloseable`. Nếu cleanup có thể thất bại, hãy có chính sách xử lý lỗi rõ ràng để không vô tình đánh mất nguyên nhân ban đầu.

## 11. Quy trình đọc cảnh báo trong IDE, build và CI

Khi một công cụ Java báo cảnh báo liên quan đến return/throw/catch/finally:

1. **Tìm điểm phát sinh:** dòng `return`, `throw`, lời gọi có thể ném ngoại lệ hoặc thao tác cleanup.
2. **Vẽ các đường vào:** điều kiện nào dẫn đến dòng đó? Một handler cụ thể có thể bắt loại ngoại lệ nào?
3. **Vẽ các đường thoát:** nếu thoát bình thường, `return` hay `throw`, có `finally`/TWR nào phải thực thi không?
4. **Xác định thứ tự:** biểu thức `return` được tính lúc nào? Có lệnh trong `finally` có thể `return` hoặc `throw` mới không? Tài nguyên được đóng ở bước nào?
5. **Kiểm tra trạng thái dữ liệu:** tham chiếu có thể `null` không, tài nguyên đang mở hay đóng, giá trị trả về đã được chốt chưa?
6. **Kiểm tra khả thi:** có một bộ đầu vào hoặc một trace hợp lệ kích hoạt cảnh báo không? Mô hình của công cụ có giả định quá rộng không?
7. **Sửa đúng nguyên nhân:** dùng guard, sửa cấu trúc xử lý ngoại lệ, chuyển sang TWR hoặc điều chỉnh hợp đồng sở hữu tài nguyên.
8. **Xác minh:** viết kiểm thử cho đường bình thường và đường ngoại lệ quan trọng; chạy lại phân tích trong IDE/build/CI.

Một báo cáo minh họa:

```text
Rule: RETURN_FROM_FINALLY
Location: PaymentService.java:74
Finding: return statement in finally may discard pending exception
Evidence:
  try body: may throw IllegalStateException
  finally: returns fallback value
  consequence: exception may never reach caller
```

Khi nhận cảnh báo này, hãy đọc **cả đường làm việc chính và đường dọn dẹp**. Nếu chỉ xem một dòng `return`, ta sẽ không thấy vì sao ngoại lệ bị che khuất. Một cảnh báo khác, chẳng hạn `POSSIBLE_RESOURCE_LEAK`, đòi hỏi xác minh ownership và các đường ném ngoại lệ có thể bỏ qua `close()`.

## 12. Bài tập tự kiểm tra

### Bài 1 — Dự đoán giá trị trả về

Không chạy code, hãy cho biết `result()` trả về gì và in gì:

```java
static int result() {
    int number = 5;
    try {
        return number;
    } finally {
        number = 9;
        System.out.println(number);
    }
}
```

### Bài 2 — Ngoại lệ nào tới caller?

```java
static void fail() {
    try {
        throw new IllegalArgumentException("first");
    } finally {
        throw new IllegalStateException("second");
    }
}
```

Ngoại lệ nào được quan sát ở nơi gọi? Vì sao `getSuppressed()` không nhất thiết chứa ngoại lệ còn lại?

### Bài 3 — Bắt lỗi có đủ an toàn?

```java
static String name(User user) {
    try {
        return user.getName();
    } catch (NullPointerException error) {
        return "unknown";
    }
}
```

Nếu một checker báo nguy cơ null dereference, liệu có thể đóng cảnh báo chỉ vì đã có `catch`? Hãy đề xuất cách xử lý rõ nghĩa hơn.

### Bài 4 — Thứ tự xử lý với TWR

```java
try (Resource resource = openResource()) {
    use(resource);
} catch (Exception error) {
    handle(error);
} finally {
    audit();
}
```

Hãy sắp xếp: khởi tạo tài nguyên, chạy thân `try`, đóng tài nguyên, xử lý `catch` nếu có ngoại lệ phù hợp, chạy `finally`. Nếu thân và `close()` đều ném ngoại lệ, ngoại lệ nào được ưu tiên?

### Bài 5 — Cảnh báo rò rỉ

```java
static void copy(java.io.InputStream input, java.io.OutputStream output)
        throws java.io.IOException {
    int value;
    while ((value = input.read()) != -1) {
        output.write(value);
    }
    input.close();
    output.close();
}
```

Chỉ ra ít nhất hai đường khiến một hoặc cả hai `close()` không được gọi. Cần thêm thông tin gì để xác nhận đây là lỗi thật của phương thức?

### Gợi ý đáp án

- **Bài 1:** In `9`, trả `5` vì `return number` đánh giá biểu thức trước khi chạy `finally`.
- **Bài 2:** Caller thấy `IllegalStateException("second")`. `finally` ném ngoại lệ mới làm thay thế ngoại lệ ban đầu; `try-finally` thường không tự gắn ngoại lệ trước thành suppressed.
- **Bài 3:** Không. Null dereference vẫn có thể xảy ra, và `catch` còn có thể bắt lỗi null khác bên trong `getName()`. Nếu cho phép `user` vắng mặt, kiểm tra `if (user == null) return "unknown";` trước khi gọi.
- **Bài 4:** Khởi tạo → thân → đóng → `catch` (nếu có) → `finally`. Khi thân và `close()` đều ném, ngoại lệ của thân là primary và ngoại lệ đóng được ghi trong `getSuppressed()` theo quy tắc TWR.
- **Bài 5:** `input.read()` hoặc `output.write()` ném `IOException` khiến bỏ qua cả hai lệnh đóng; `input.close()` ném thì `output.close()` không được gọi. Phải biết **ai sở hữu hai stream**, phương thức có trách nhiệm đóng hay caller mới là người đóng.

## 13. Tổng kết kiến thức

- `return` chuẩn bị kết quả trả về; `throw` chuyển điều khiển theo đường ngoại lệ; `catch` xử lý ngoại lệ có kiểu phù hợp; `finally` chạy trên các đường rời cấu trúc `try` trong điều kiện thực thi thông thường.
- **Đừng bỏ qua `finally` trong CFG.** Một `return` hoặc ngoại lệ đang chờ chỉ thực sự hoàn tất sau những `finally` liên quan; `finally` hoàn thành đột ngột có thể thay thế kết quả trước.
- **Không phải mọi ngoại lệ đều có `throw` tường minh**: lời gọi, unboxing, dereference `null`, chia số nguyên cho 0 và nhiều thao tác khác tạo cạnh ngoại lệ ngầm định.
- `catch` không xử lý ngoại lệ từ chính handler hoặc `finally` cùng cấp, và xử lý được exception không đồng nghĩa loại bỏ nguyên nhân lỗi.
- `try-with-resources` giúp quản lý `AutoCloseable` và có cơ chế **suppressed exception** khi thân và thao tác đóng tài nguyên cùng thất bại.
- Phân tích tĩnh Java cần mô hình hóa **đường đi bình thường, đường đi ngoại lệ, trạng thái tài nguyên và thứ tự cleanup** để phát hiện lỗi chính xác, giảm false positive và hỗ trợ review tại IDE, build, CI.

**Thuật ngữ cần nhớ:** normal completion, abrupt completion, return, throw, catch, finally, exception propagation, exception handler, checked exception, unchecked exception, exceptional CFG edge, pending return, resource ownership, try-with-resources, primary exception, suppressed exception, reachability, false positive.
