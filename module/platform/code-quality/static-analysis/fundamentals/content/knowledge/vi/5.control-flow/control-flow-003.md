# Biểu diễn `if`, `switch` và toán tử điều kiện

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích cách các nhánh `if`, `else if`, `switch` và toán tử `?:` được biểu diễn trong **đồ thị luồng điều khiển** (*control-flow graph – CFG*).
- Xác định **basic block**, cạnh điều kiện đúng/sai, điểm hợp lưu (*merge/join*), đường thoát bằng `return`, `throw` hoặc `break`, và điểm có thể không tới được.
- Phân biệt `switch` dạng câu lệnh với `switch` dạng biểu thức, nhận ra **fall-through** của nhãn `case:` và cách nhãn `case ->` hoạt động trong Java hiện đại.
- Hiểu **đánh giá ngắn mạch** (*short-circuit evaluation*) trong biểu thức điều kiện, kể cả toán tử ba ngôi `?:`.
- Lần theo một đường đi thực thi cụ thể để kiểm tra cảnh báo phân tích tĩnh Java, đồng thời nhận biết giới hạn khi chỉ quan sát cú pháp hoặc CFG.

Bài thuộc chương **Luồng điều khiển** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java: từ CFG, luồng dữ liệu, diễn giải trừu tượng tới các quy tắc phát hiện lỗi, nguy cơ bảo mật và cách xử lý cảnh báo trong IDE, build, CI. Biểu diễn đúng các nhánh là nền tảng để công cụ trả lời câu hỏi: **“Trên đường thực thi nào, câu lệnh này có thể xảy ra?”**

## 1. Từ mã nguồn đến đồ thị luồng điều khiển

**Control-flow graph (CFG)** mô tả các vị trí thực thi và các bước chuyển điều khiển có thể có giữa chúng. Một CFG thường gồm:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Entry** | Điểm bắt đầu một phương thức hoặc đoạn mã được phân tích | Bắt đầu hàm `calculate()` |
| **Basic block** | Dãy thao tác thực thi liên tiếp; trong mô hình thông dụng, chỉ có một điểm vào và điều khiển chuyển ra ở cuối khối | `total = 0; total++;` |
| **Branch/decision** | Điểm tạo lựa chọn đường đi theo điều kiện | `if (ok)`, kiểm tra nhãn `switch` |
| **Edge** | Bước chuyển từ một khối sang khối khác | Cạnh `true` và `false` |
| **Merge/join** | Vị trí nhiều đường đi có thể gặp nhau | Câu lệnh sau `if/else` |
| **Exit** | Điểm phương thức kết thúc bình thường hoặc ngoại lệ, tùy mô hình | `return`, `throw` |

Một **basic block** trong biểu diễn trung gian (*IR*) không nhất thiết ứng với một dòng Java. Công cụ có thể tách một biểu thức thành nhiều thao tác, gộp các dòng thẳng hàng, hoặc thêm cạnh ngoại lệ. Bởi vậy CFG là **mô hình luồng thực thi**, không phải bản sao của cấu trúc thụt lề hay cây cú pháp AST.

Ví dụ:

```java
static int abs(int n) {
    int result;
    if (n >= 0) {
        result = n;
    } else {
        result = -n;
    }
    return result;
}
```

Một CFG rút gọn:

```text
                  [Entry]
                     |
              [B1: n >= 0 ?]
               /           \
          true/             \false
             v               v
      [B2: result = n] [B3: result = -n]
             \               /
              \             /
               v           v
              [B4: return result]
                     |
                   [Exit]
```

Ở đây, B1 có **hai cạnh đi ra**; B2 và B3 đều dẫn về B4, nên B4 là **điểm hợp lưu**. Trong một lần gọi cụ thể, chỉ một trong B2 hoặc B3 được thực hiện. Phân tích tĩnh thường phải tính đến cả hai khả năng.

> **Giới hạn của ví dụ:** Với `n == Integer.MIN_VALUE`, phép `-n` trên kiểu `int` vẫn cho `Integer.MIN_VALUE` do tràn số nguyên theo ngữ nghĩa Java. CFG cho biết đường đi; kiểm tra đúng đắn của thuật toán trị tuyệt đối còn cần phân tích giá trị và phép toán số.

## 2. Biểu diễn `if` không có `else`

```java
static int addBonus(int score, boolean eligible) {
    if (eligible) {
        score += 10;
    }
    return score;
}
```

CFG rút gọn:

```text
        [Entry]
           |
     [eligible ?]
       /       \
   true         false
    |             |
    v             |
 [score += 10]    |
       \          /
        v        v
       [return score]
           |
         [Exit]
```

Điểm dễ nhầm: **nhánh `false` không phải “không có cạnh”**. Nó đi thẳng đến câu lệnh sau `if`. Công cụ phải biết điều này để phát hiện một biến có thể **chưa được gán** hoặc một tài nguyên có thể **chưa được đóng** trên một số đường đi.

Ví dụ:

```java
static int calculate(boolean enabled) {
    int result;
    if (enabled) {
        result = 100;
    }
    return result; // Lỗi biên dịch: result có thể chưa được khởi tạo.
}
```

Vì có đường `enabled == false` tới `return` mà chưa gán `result`, kiểm tra **definite assignment** của Java từ chối mã. Đây là kiểm tra luồng điều khiển/ngữ nghĩa, không chỉ là tìm kiếm văn bản “có câu lệnh gán hay không”.

## 3. `if/else`, `else if` và quan hệ lồng nhau

### Một cặp `if/else`

```java
static String state(int amount) {
    if (amount > 0) {
        return "positive";
    } else {
        return "non-positive";
    }
}
```

Hai nhánh đều `return` nên **không có khối hợp lưu tiếp tục trong phương thức**. Có thể biểu diễn:

```text
          [amount > 0 ?]
            /        \
         true        false
          |            |
   [return positive] [return non-positive]
          \            /
                [Exit]
```

Việc vẽ một nút Exit chung chỉ là một quy ước sơ đồ. Trong những CFG chi tiết hơn, có thể có các nút thoát riêng cho từng câu lệnh `return`.

### Chuỗi `else if` là các quyết định có thứ tự

```java
static String category(int score) {
    if (score >= 90) {
        return "A";
    } else if (score >= 70) {
        return "B";
    } else if (score >= 50) {
        return "C";
    }
    return "D";
}
```

Biểu diễn rút gọn:

```text
    [score >= 90?] --true--> [return A]
           |
         false
           v
    [score >= 70?] --true--> [return B]
           |
         false
           v
    [score >= 50?] --true--> [return C]
           |
         false
           v
        [return D]
```

Nếu `score == 95`, chương trình **không kiểm tra tiếp** điều kiện `score >= 70`; nó đã `return`. Nếu `score == 75`, đường đi đi qua cạnh sai của điều kiện thứ nhất rồi cạnh đúng của điều kiện thứ hai. Điều này khác với **ba câu `if` độc lập**, nơi nhiều điều kiện có thể cùng đúng và nhiều thân nhánh có thể cùng chạy.

### Quy tắc “`else` gắn với `if` gần nhất”

```java
if (outer)
    if (inner)
        actionA();
    else
        actionB();
```

Trong Java, `else` thuộc về `if (inner)` gần nhất còn thiếu `else`. Nếu `outer == false`, **cả `actionA()` lẫn `actionB()` đều không chạy**. Thụt lề không thay đổi cú pháp này.

Nếu muốn `else` thuộc điều kiện bên ngoài, phải dùng ngoặc:

```java
if (outer) {
    if (inner) {
        actionA();
    }
} else {
    actionB();
}
```

AST phản ánh đúng cấu trúc lồng nhau; CFG phản ánh các cạnh quyết định do cấu trúc ấy tạo ra. Phân tích tĩnh phải dựa trên cấu trúc thật của Java, không dựa vào cách căn lề mà người viết có thể hiểu nhầm.

## 4. Toán tử logic ngắn mạch tạo nhánh bên trong điều kiện

Với toán tử **`&&`** và **`||`**, Java đánh giá toán hạng từ trái sang phải và chỉ đánh giá toán hạng phải khi cần:

- `A && B`: nếu `A` sai, không đánh giá `B`; nếu `A` đúng mới xét `B`.
- `A || B`: nếu `A` đúng, không đánh giá `B`; nếu `A` sai mới xét `B`.

```java
static int safeLength(String text) {
    if (text != null && !text.isEmpty()) {
        return text.length();
    }
    return 0;
}
```

CFG **bên trong điều kiện**:

```text
       [text != null ?]
        /            \
      true           false
       |               |
       v               |
 [!text.isEmpty()?]    |
     /      \          |
  true      false      |
    |         |        |
    v         v        v
 [return   [return 0 / false branch]
 length]
```

Biểu đồ nhấn mạnh một điều: trên đường `text == null`, lời gọi `text.isEmpty()` **không được thực hiện**. Công cụ phân tích nullness có thể suy ra tại vị trí `isEmpty()`, `text` khác `null`.

Ngược lại:

```java
if (text == null || text.isEmpty()) {
    return 0;
}
```

Đây cũng là phép kiểm tra an toàn: nếu `text == null` đúng, Java không đánh giá `text.isEmpty()`.

Nhưng đoạn sau **không an toàn**:

```java
if (text != null || text.isEmpty()) {
    System.out.println("ok");
}
```

Khi `text == null`, vế trái sai nên vế phải **bị đánh giá**, làm xuất hiện `NullPointerException`. Parser chỉ biết đây là phép `||`; phân tích CFG cùng thông tin nullness mới giải thích được đường đi gây lỗi.

**Đừng nhầm `&&`/`||` với `&`/`|` áp dụng cho `boolean`**: hai toán tử sau đánh giá cả hai toán hạng (không ngắn mạch). Cách viết `text != null & !text.isEmpty()` có thể ném `NullPointerException` ngay cả khi vế trái sai.

### `Boolean` có thể gây ngoại lệ ngay tại nút điều kiện

```java
Boolean approved = null;
// if (approved) { ... } // Unboxing null để lấy boolean: NullPointerException.
```

`if` yêu cầu điều kiện có giá trị boolean sau những chuyển đổi hợp lệ. Với wrapper `Boolean`, phép **unboxing** có thể tạo cạnh ngoại lệ trước khi có cạnh `true` hoặc `false`. Một CFG phục vụ phân tích ngoại lệ cần xét điều này; CFG giản lược chỉ mô hình hóa hai cạnh đúng/sai có thể bỏ qua ngoại lệ.

## 5. `switch` dạng câu lệnh cổ điển: nhiều nhãn, có thể fall-through

`switch` chọn nhánh dựa trên **một biểu thức selector** được đánh giá trước khi vào các nhãn `case`. Kiểu selector hợp lệ phụ thuộc phiên bản Java và dạng `switch` (ví dụ kiểu nguyên thủy nguyên phù hợp, wrapper, `String`, enum; pattern switch trong Java hiện đại hỗ trợ thêm nhiều trường hợp).

Xem `switch statement` cổ điển dùng nhãn `case:`:

```java
static int discount(int level) {
    int result;
    switch (level) {
        case 1:
            result = 10;
        case 2:
            result = 20;
            break;
        default:
            result = 0;
    }
    return result;
}
```

Khi `level == 1`, chương trình vào `case 1`, gán `result = 10` rồi **chạy tiếp `case 2`** vì thiếu `break`, ghi đè thành `20`. Khi `level == 2`, nó bắt đầu ở `case 2` và trả `20`. Đây là **fall-through**: nhãn kế tiếp không tự động chấm dứt nhánh trước.

CFG rút gọn:

```text
                       [selector = level]
                          /     |      \
                      case 1  case 2  default
                        |        |       |
                        v        |       v
                  [result=10]    |  [result=0]
                        |        |       |
                        +----v---+       |
                        [result=20]      |
                             |           |
                          [break]        |
                             \          /
                             [return result]
```

Ở sơ đồ này, cạnh từ `result = 10` sang `result = 20` là **cạnh fall-through**; cạnh từ `break` sang phần sau `switch` là **cạnh thoát switch**.

Nếu muốn `level == 1` trả `10`, thêm `break` sau lệnh gán tương ứng:

```java
switch (level) {
    case 1:
        result = 10;
        break;
    case 2:
        result = 20;
        break;
    default:
        result = 0;
}
```

**Fall-through không luôn là bug.** Việc chủ ý nhóm nhiều nhãn có thể hợp lệ:

```java
static boolean isWeekend(int day) {
    switch (day) {
        case 6:
        case 7:
            return true;
        default:
            return false;
    }
}
```

Cả `case 6` lẫn `case 7` đều đến cùng một câu lệnh `return true`. Bộ phân tích không nên xem mọi cạnh fall-through là lỗi; cần xác định **là sự chia sẻ thân nhánh có chủ đích hay một đường đi ghi đè/thiếu kiểm soát**.

### `break` khác `return` và `throw`

Trong ví dụ trên, `break` kết thúc **cấu trúc `switch` bao quanh gần nhất** và đưa điều khiển tới câu lệnh sau `switch`. `return` thoát khỏi **phương thức**; `throw` chuyển sang cơ chế xử lý ngoại lệ. Nếu `switch` nằm trong một vòng lặp, một `break` không có nhãn bên trong `switch` chỉ thoát khỏi `switch`, **không tự động thoát vòng lặp bên ngoài**.

Điểm cuối một nhánh cũng có thể **không nối tới điểm hợp lưu** nếu nhánh đó `return` hoặc ném ngoại lệ. Khi dựng CFG, phải đi theo lệnh kết thúc nhánh thật sự thay vì mặc định tất cả `case` đều hội tụ.

## 6. `switch` dạng mũi tên và `switch` dạng biểu thức

Từ Java 14, `switch` có cú pháp **`case ... ->`** và **`switch expression`** chính thức. Hai cách dùng liên quan nhưng khác nhau:

### `switch statement` với nhãn mũi tên

```java
static void printRole(String role) {
    switch (role) {
        case "admin" -> System.out.println("Administrator");
        case "editor", "author" -> System.out.println("Contributor");
        default -> System.out.println("Other");
    }
}
```

Đây vẫn là **câu lệnh**: nó thực hiện tác vụ nhưng không tạo một giá trị để gán. Mỗi nhánh `->` có thân riêng; **không fall-through** tự động sang nhánh sau. Với selector `"editor"`, chỉ nhánh thứ hai được chọn, sau đó điều khiển đi tới câu lệnh sau `switch` (nếu có).

### `switch expression` trả một giá trị

```java
static int points(int level) {
    return switch (level) {
        case 1 -> 10;
        case 2, 3 -> 20;
        default -> 0;
    };
}
```

Ở đây, toàn bộ `switch (...) { ... }` là **một biểu thức** tạo giá trị `int`. Không cần gán biến trong từng nhánh; biểu thức của nhánh được chọn tạo kết quả. Nhãn `->` không fall-through.

Nếu cần nhiều câu lệnh để tính giá trị, dùng khối và `yield`:

```java
static int pointsWithAudit(int level) {
    return switch (level) {
        case 1 -> {
            int bonus = 5;
            yield bonus + 5;
        }
        case 2, 3 -> 20;
        default -> 0;
    };
}
```

**`yield` chuyển giá trị ra khỏi `switch expression`**, còn `return` trả về khỏi phương thức. Không dùng `break` kèm một giá trị để trả kết quả từ switch expression trong Java hiện đại. Khi dùng nhãn kiểu dấu hai chấm `case:` trong switch expression, có thể gom các câu lệnh rồi `yield`; không được để luồng thực thi hoàn tất biểu thức switch mà không tạo giá trị.

### Tại sao “tính đầy đủ” quan trọng?

`switch expression` phải **bao phủ mọi giá trị selector khả dĩ** theo các quy tắc của Java. Với `int` thông thường, một `default` là cách rõ ràng để xử lý các giá trị chưa liệt kê. Với một số kiểu như enum, trình biên dịch có thể chứng minh bao phủ đầy đủ nhờ các nhãn `case` mà không cần `default` viết tường minh; hành vi khi tập hằng enum thay đổi ở những phiên bản mã khác nhau cần được xem xét riêng.

Ngược lại, `switch statement` thông thường có thể không xử lý giá trị nào phù hợp và **đi tiếp sau `switch`**. Ví dụ:

```java
int count = 0;
switch (level) {
    case 1 -> count++;
    case 2 -> count += 2;
}
System.out.println(count); // Với level = 9, vẫn in 0.
```

Một CFG chuẩn cần có **cạnh không khớp nhãn** đi thẳng đến điểm sau `switch statement` khi không có `default` hoặc cơ chế bao phủ khác.

## 7. `switch` với `null` và phiên bản Java

Điều quan trọng khi phân tích luồng điều khiển là **kiểu tĩnh hợp lệ không bảo đảm selector khác `null`**.

```java
static int rank(String role) {
    return switch (role) {
        case "admin" -> 1;
        default -> 0;
    };
}
```

Với `role == null`, dạng `switch` này ném `NullPointerException`; nhánh `default` **không tự động là nơi xử lý `null`**.

Từ Java 21, pattern matching for `switch` được chuẩn hóa và có thể dùng nhãn `case null`:

```java
// Java 21+
static String describe(Object input) {
    return switch (input) {
        case null -> "Missing";
        case String text -> "String: " + text;
        case Integer number -> "Integer: " + number;
        default -> "Other";
    };
}
```

Với đoạn mã này, `null` được xử lý minh thị. Các pattern nhãn khác còn có những quy tắc về tính phù hợp, phạm vi biến và khả năng bao phủ; hãy dùng đúng mức phiên bản Java mà dự án cấu hình.

**Trong phân tích tĩnh:** nếu công cụ mặc định mọi `switch` luôn có cạnh `default` cho `null` thì có thể bỏ sót `NullPointerException`. Ngược lại, với `case null` hợp lệ và đầy đủ, cảnh báo “selector null chắc chắn gây crash” có thể là **false positive**.

## 8. Toán tử ba ngôi `?:` cũng là một nhánh điều khiển

Toán tử điều kiện `condition ? whenTrue : whenFalse` là một **biểu thức**, không phải chỉ là “cú pháp rút gọn nhìn cho gọn”. Điều kiện được đánh giá trước, sau đó **chỉ một trong hai biểu thức kết quả** được đánh giá.

```java
static String label(String name) {
    return name == null ? "Guest" : name.strip();
}
```

CFG khái niệm:

```text
             [name == null ?]
               /         \
            true         false
             |             |
             v             v
          ["Guest"]   [name.strip()]
             \             /
              v           v
               [selected value]
                     |
                  [return]
```

Đường `name == null` **không đánh giá `name.strip()`**, nên ví dụ an toàn với `null`. Một bộ phân tích không tách hai nhánh của `?:` sẽ dễ cảnh báo sai ở lời gọi `strip()`.

### Có thể đổi sang `if/else` mà không đổi ý nghĩa?

Với ví dụ trên, ta có thể viết tương đương:

```java
static String labelVerbose(String name) {
    if (name == null) {
        return "Guest";
    } else {
        return name.strip();
    }
}
```

Cả hai cùng có hai đường đi, chỉ khác **hình thức biểu diễn trong AST**. Ở mức CFG, những nhánh và điều kiện chính tương đương về hành vi quan sát được.

Tuy nhiên, toán tử `?:` tạo **một giá trị biểu thức** nên còn chịu quy tắc tính **kiểu của biểu thức điều kiện**. Kiểu kết quả có thể phụ thuộc các toán hạng và, với một số biểu thức tham chiếu, kiểu đích (*target typing*). Không nên khẳng định máy luôn biến `?:` thành đúng một dạng `if/else` cụ thể ở bytecode.

### Thứ tự đánh giá và tác dụng phụ

```java
static int measure(boolean quick) {
    return quick ? 1 : expensiveCalculation();
}
```

Nếu `quick == true`, `expensiveCalculation()` **không được gọi**. Điều này có ý nghĩa nếu hàm đó tốn tài nguyên, ném ngoại lệ hay có tác dụng phụ. Khi thay `?:` bằng các phép tính khác hoặc gom cả hai nhánh vào biến tạm, cần giữ đúng quy tắc chỉ đánh giá một nhánh.

Các toán tử `?:` lồng nhau kết hợp **từ phải sang trái**. Ví dụ:

```java
String grade = score >= 90 ? "A"
             : score >= 70 ? "B"
             : "C";
```

Nó tương đương với `score >= 90 ? "A" : (score >= 70 ? "B" : "C")`. Ở CFG, điều kiện thứ hai chỉ được đánh giá khi điều kiện thứ nhất sai, tương tự một chuỗi `else if`.

### Bẫy unboxing trong toán tử điều kiện

```java
static int choose(boolean first, Integer second) {
    return first ? 1 : second;
}
```

Trong ví dụ, biểu thức điều kiện có kiểu `int` theo các quy tắc của Java đối với cặp `int`/`Integer`. Nếu `first == false` và `second == null`, nhánh `second` được chọn rồi **unbox `null`**, dẫn đến `NullPointerException`. Nếu `first == true`, nhánh `second` không được đánh giá và không xảy ra ngoại lệ đó.

Đây là một minh họa quan trọng: **CFG xác định nhánh nào chạy; phân tích kiểu xác định chuyển đổi nào diễn ra; phân tích giá trị xác định liệu chuyển đổi đó có an toàn hay không**.

## 9. Từ AST đến CFG, biểu diễn trung gian và bytecode

Những cấu trúc nguồn khác nhau có thể tạo luồng điều khiển gần giống nhau, nhưng AST giữ phân biệt cú pháp:

| Cấu trúc nguồn | AST thường cho biết | CFG cần thể hiện |
|---|---|---|
| `if (c) A;` | Nút `if`, điều kiện `c`, thân `A` | Cạnh đúng vào `A`, cạnh sai bỏ qua `A`, điểm đi tiếp |
| `if (c) A; else B;` | Hai thân nhánh riêng | Hai cạnh lựa chọn và hợp lưu nếu còn tiếp tục |
| `else if` | `if` lồng trong nhánh `else` | Chuỗi phép thử theo thứ tự |
| `switch` với `case:` | Selector và các nhãn/thân nhánh | Nhiều đường chọn, fall-through, `break`/`return` |
| `switch` với `case ->` | Các quy tắc nhánh riêng | Không fall-through; cạnh đi tiếp hoặc ra giá trị |
| `c ? a : b` | Biểu thức điều kiện và hai toán hạng | Hai nhánh đánh giá và một giá trị kết quả |
| `a && b`, `a || b` | Biểu thức logic hai toán hạng | Đánh giá ngắn mạch; có thể phát sinh nhiều cạnh |

Trong một **IR ba địa chỉ** (*three-address code*) minh họa, biểu thức:

```java
int value = enabled ? 10 : 20;
```

có thể được mô hình hóa:

```text
if enabled goto L_true else goto L_false
L_true:
    t = 10
    goto L_join
L_false:
    t = 20
L_join:
    value = t
```

Đây là **minh họa luồng điều khiển**, không phải cú pháp bytecode Java bắt buộc. Trong biểu diễn **SSA (static single assignment)**, nơi mỗi biến được gán một lần, giá trị tại điểm hợp lưu thường được mô tả bằng *phi function*:

```text
L_true:  t1 = 10
L_false: t2 = 20
L_join:  t3 = phi(t1 from L_true, t2 from L_false)
         value = t3
```

`phi` không phải lời gọi thực thi trong mã Java. Nó là phép chọn giá trị **tương ứng với cạnh đi vào khối hợp lưu**, giúp phân tích luồng dữ liệu biết giá trị nào có thể xuất hiện sau các nhánh.

### Trên bytecode JVM

Compiler có thể hạ các nhánh xuống những chỉ thị nhảy có điều kiện, nhảy vô điều kiện và các thao tác khác. `switch` trên số nguyên có thể được biên dịch thành `tableswitch` hoặc `lookupswitch`, tùy cách phân phối nhãn và quyết định của compiler; `switch` trên `String` có thể được hạ thành chuỗi thao tác dựa trên hash và so sánh chuỗi.

Vì vậy **không nên mặc định một `switch` nguồn tương ứng với đúng một chỉ thị `tableswitch`**; công cụ phân tích bytecode phải dựng CFG từ **các lệnh thực tế trong tệp `.class`**, kể cả những nhánh compiler sinh thêm. Công cụ phân tích mã nguồn thường dựng CFG từ AST hoặc IR và có thể giữ thông tin gốc để cảnh báo đúng dòng.

## 10. Trường hợp khối không thể tới và các cạnh ngoại lệ

Ví dụ có câu lệnh không thể tới theo luồng bình thường:

```java
static int result(boolean valid) {
    if (!valid) {
        throw new IllegalArgumentException("Invalid");
    }
    return 42;
}
```

Đường `valid == false` thoát bằng ngoại lệ, không đi tới `return 42`. Nhưng `return 42` vẫn có thể tới được khi `valid == true`.

Nếu một lệnh được đặt sau `return` vô điều kiện:

```java
static int sample() {
    return 1;
    // System.out.println("never"); // Nếu bỏ comment sẽ bị javac báo unreachable statement.
}
```

trình biên dịch Java có các kiểm tra về khả năng tới được (*reachability*). Một câu lệnh không thể tới được khác với **nhánh hiếm**: nhánh hiếm vẫn có thể thực thi với một đầu vào hoặc trạng thái phù hợp.

Ngoài cạnh bình thường, một số phép toán có thể ném ngoại lệ:

- `x / y` với `int` và `y == 0` dẫn tới `ArithmeticException`.
- Tháo hộp `Boolean` bằng `null` trong điều kiện dẫn tới `NullPointerException`.
- Lời gọi phương thức hoặc thao tác truy cập mảng có thể ném ngoại lệ.
- `throw` chuyển điều khiển tới bộ xử lý `catch` thích hợp hoặc ra khỏi phương thức.

**Mức chi tiết CFG khác nhau giữa công cụ.** Một CFG chỉ mô hình hóa luồng bình thường có thể bỏ qua cạnh ngoại lệ, trong khi các phân tích đúng đắn/bảo mật yêu cầu nhận diện những cạnh này. Khi đọc cảnh báo, phải biết công cụ đã xét những chuyển điều khiển nào.

## 11. Bài toán tổng hợp: dựng đường đi của `if`, `switch` và `?:`

Xét một phương thức Java sử dụng cả ba cấu trúc:

```java
static String route(String role, int attempts, boolean enabled) {
    if (!enabled || role == null) {
        return "DENIED";
    }

    if (attempts < 0) {
        throw new IllegalArgumentException("attempts");
    }

    String tier = switch (role) {
        case "admin" -> "A";
        case "editor" -> "E";
        default -> "U";
    };

    return attempts == 0 ? tier + "-FRESH" : tier + "-SEEN";
}
```

**Sơ đồ luồng rút gọn:**

```text
                         [Entry]
                            |
                       [!enabled?]
                        /       \
                     true      false
                      |          |
                      v       [role == null?]
                  [DENIED]     /       \
                            true      false
                             |          |
                             v      [attempts < 0?]
                         [DENIED]     /       \
                                    true      false
                                     |          |
                                [throw]    [switch role]
                                          /    |     \
                                       admin editor other
                                         |     |      |
                                        "A"   "E"    "U"
                                          \     |    /
                                         [tier merge]
                                               |
                                         [attempts == 0?]
                                           /          \
                                         true         false
                                          |             |
                                     ["-FRESH"]     ["-SEEN"]
                                            \          /
                                             [return result]
```

Ở đây, `!enabled || role == null` được mở thành hai quyết định nhờ quy tắc ngắn mạch. Sau khi đi qua cả hai cạnh sai, ta biết **`enabled == true` và `role != null`**. Vì thế lời gọi `switch (role)` không gặp selector `null` trên đường đi bình thường này.

Trước `switch`, kiểm tra `attempts < 0` bảo đảm trên đường tiếp tục rằng **`attempts >= 0`**. Sau `switch`, biến `tier` mang một trong các giá trị `"A"`, `"E"`, `"U"`; bước `?:` chọn hậu tố theo `attempts == 0`.

### Truy vết bằng đầu vào cụ thể

| `role` | `attempts` | `enabled` | Đường đi chính | Kết quả |
|---|---:|---|---|---|
| `"admin"` | `0` | `true` | Qua hai `if` → case admin → nhánh true của `?:` | `"A-FRESH"` |
| `"editor"` | `3` | `true` | Qua hai `if` → case editor → nhánh false của `?:` | `"E-SEEN"` |
| `"guest"` | `1` | `true` | Qua hai `if` → default → nhánh false của `?:` | `"U-SEEN"` |
| `null` | `1` | `true` | `role == null` → return sớm | `"DENIED"` |
| `"admin"` | `2` | `false` | `!enabled` → return sớm | `"DENIED"` |
| `"admin"` | `-1` | `true` | Qua `if` đầu → `attempts < 0` | Ném `IllegalArgumentException` |

Lưu ý: bảng liệt kê **đường đi đã chọn**; nó không tự chứng minh mọi tổ hợp đầu vào đều đã được kiểm thử. Ví dụ nếu muốn kiểm tra mọi nhãn `switch` kết hợp cả hai nhánh `?:`, cần thêm các trường hợp như `role = "editor", attempts = 0`.

### Minh họa cảnh báo có thể đúng hoặc sai

Giả sử công cụ báo “`switch (role)` có thể ném `NullPointerException` vì `role` là `String` có thể bằng `null`”. Nếu công cụ xét đầy đủ kiểm tra trước đó và hai nhánh `return` sớm, ta chứng minh được rằng **mọi đường đi bình thường đến `switch` đều có `role != null`**. Cảnh báo ở riêng vị trí ấy sẽ là **false positive**, trừ khi có yếu tố khác làm giả định sai (ví dụ mã thay đổi hoặc mô hình gọi không khớp).

Nhưng nếu bỏ điều kiện `role == null` ở đầu phương thức, cảnh báo đó trở thành một nguy cơ có đường đi rõ ràng: `enabled == true` và `role == null`. Khi ấy kiểm tra tên, kiểu hoặc AST thôi chưa đủ; phải theo dõi **đường đi** và **giá trị**.

## 12. Ứng dụng khi đọc cảnh báo, review và thiết lập CI

Với cảnh báo tại một nhánh, thực hiện theo thứ tự:

1. **Xác định cấu trúc nguồn**: `if/else`, `switch` dạng nào, `?:` hay biểu thức logic `&&/||`?
2. **Tìm các cạnh đến vị trí cảnh báo**: điều kiện nào phải đúng/sai để đi tới dòng đó? Có đường đi nào bị `return`, `break`, `throw` chặn?
3. **Theo dõi điều kiện và dữ liệu đã biết**: nhánh trước có chứng minh tham chiếu không `null`, giá trị thuộc phạm vi hoặc selector khớp nhãn nào không?
4. **Kiểm tra tính khả thi của đường đi**: công cụ có thể nối những nhánh độc lập thành một đường không thể xảy ra trong thực tế; đó có thể tạo false positive khi phân tích không nhạy theo đường đi.
5. **Đánh giá ngoại lệ và tác dụng phụ**: unboxing, lời gọi, phép chia, mảng hoặc API đều có thể phát sinh cạnh ngoại lệ.
6. **Sửa theo hành vi mong muốn và kiểm chứng**: thêm `break` khi thiếu, xử lý `null`, sửa `||` thành `&&` nếu logic yêu cầu, bổ sung `default` khi cần; dùng kiểm thử cho nhánh quan trọng.

Trong **IDE**, cảnh báo thường chỉ trỏ vào một dòng, nhưng nguyên nhân có thể nằm ở điều kiện trước đó. Trong **build/CI**, các công cụ phân tích nguồn và bytecode có thể dựng CFG ở độ chi tiết khác nhau; hãy dùng đúng phiên bản Java và đối chiếu đường đi được công cụ báo. Một quality gate hợp lý phân biệt **vi phạm có bằng chứng**, **nguy cơ cần xác minh** và **false positive** thay vì coi tất cả nhánh được liệt kê là lỗi đã xảy ra.

## 13. Bài tập tự kiểm tra

### Câu 1 — Nhánh nào có thể chạy?

```java
static int f(int x) {
    if (x > 10) {
        return 1;
    } else if (x > 0) {
        return 2;
    }
    return 3;
}
```

Hỏi: với `x = 15`, chương trình có đánh giá `x > 0` không? Với `x = 5`, nó đi qua những cạnh nào?

### Câu 2 — Điều kiện bảo vệ `null`

```java
static boolean hasText(String s) {
    return s != null && s.length() > 0;
}
```

Hỏi: vì sao `s.length()` không được gọi với `s == null`? Nếu thay `&&` bằng `&` thì điều gì xảy ra?

### Câu 3 — Fall-through

```java
static int g(int mode) {
    int value = 0;
    switch (mode) {
        case 1:
            value += 1;
        case 2:
            value += 2;
            break;
        default:
            value += 4;
    }
    return value;
}
```

Hỏi: `g(1)`, `g(2)`, `g(9)` lần lượt trả gì?

### Câu 4 — Toán tử `?:` và ngoại lệ

```java
static int h(boolean selectFirst, Integer second) {
    return selectFirst ? 7 : second;
}
```

Hỏi: với `second == null`, khi nào có `NullPointerException`?

### Câu 5 — Hai dạng `switch`

```java
int points = switch (level) {
    case 1 -> 10;
    case 2 -> 20;
    default -> 0;
};
```

Hỏi: đây là câu lệnh hay biểu thức `switch`? Có thể fall-through từ `case 1` sang `case 2` không?

### Câu 6 — Điểm hợp lưu

```java
int fee;
if (premium) {
    fee = 0;
} else {
    fee = 50;
}
sendInvoice(fee);
```

Hỏi: trong CFG, `sendInvoice(fee)` nằm ở đâu so với hai phép gán, và tại đó `fee` có thể mang giá trị nào?

### Đáp án và giải thích

| Câu | Đáp án |
|---|---|
| **1** | `x = 15` đi vào nhánh đầu và `return 1`, không đánh giá điều kiện thứ hai. `x = 5` đi qua cạnh sai của `x > 10`, cạnh đúng của `x > 0` rồi `return 2`. |
| **2** | `&&` ngắn mạch: vế trái sai thì bỏ qua vế phải. `&` với hai giá trị boolean vẫn đánh giá `s.length()`, gây `NullPointerException` khi `s` là `null`. |
| **3** | `g(1) == 3` do `case 1` cộng 1 rồi fall-through sang `case 2` cộng 2; `g(2) == 2`; `g(9) == 4`. |
| **4** | Khi `selectFirst == false`, biểu thức chọn `second` và phải unbox `null` thành `int`, gây `NullPointerException`. Khi `selectFirst == true`, chỉ nhánh `7` được đánh giá. |
| **5** | Đây là **switch expression** trả giá trị `int`; nhãn `->` không fall-through. |
| **6** | `sendInvoice(fee)` nằm sau điểm hợp lưu của hai nhánh. Tại đó `fee` đã được gán trong mọi đường đi bình thường và có thể bằng `0` hoặc `50`. |

## 14. Checklist và tổng kết

Khi đọc một đoạn Java có nhánh, hãy tự hỏi:

- **Điều kiện nào được đánh giá trước, và điều kiện nào được bỏ qua do ngắn mạch?**
- **Cạnh `true` và `false` dẫn tới đâu? Có nhánh nào `return` hoặc `throw` khiến không còn đi tiếp?**
- **`switch` dùng `case:` hay `case ->`? Có fall-through, `break`, `default`, `yield` hoặc `case null` không?**
- **`?:` chỉ đánh giá nhánh nào, và kiểu của biểu thức kết quả có yêu cầu chuyển đổi hoặc unboxing không?**
- **Tại điểm hợp lưu, biến đã chắc chắn được khởi tạo chưa? Những giá trị nào có thể tới điểm đó?**
- **CFG đang xét luồng bình thường hay đã bao gồm các cạnh ngoại lệ? Phiên bản Java nào đang được dùng?**

**Ghi nhớ:** `if`, `switch` và `?:` đều tác động trực tiếp lên **các đường đi có thể thực thi**. AST cho biết chương trình được viết thành cấu trúc nào; CFG chuyển cấu trúc đó thành các cạnh điều khiển; phân tích luồng dữ liệu và diễn giải trừu tượng dùng những cạnh ấy để suy ra trạng thái và giá trị. Hiểu cả ba lớp giúp xác nhận cảnh báo lỗi hoặc bảo mật bằng **đường đi khả thi**, thay vì chỉ dựa vào một từ khóa hay một dòng mã.
