# Điều kiện ngắn mạch và các cạnh điều khiển bị ảnh hưởng

Trong Java, biểu thức `a && b` và `a || b` **không nhất thiết đánh giá cả hai toán hạng**. Nếu giá trị của `a` đã quyết định kết quả, `b` được bỏ qua. Cơ chế này gọi là **đánh giá ngắn mạch** (*short-circuit evaluation*). Dù chỉ chiếm một dòng mã, nó tạo ra các **nhánh điều khiển** khác nhau, quyết định lệnh nào được thực thi, trạng thái nào có thể truyền đến lệnh tiếp theo và ngoại lệ nào có thể xuất hiện.

Bài học thuộc chương **Luồng điều khiển** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là nhìn một điều kiện Java như **control-flow graph (CFG)**, biết điều kiện nào bảo vệ một lời gọi có thể lỗi, và hiểu vì sao phân tích tĩnh trên AST, bytecode hoặc IR cần mô hình hóa chính xác các cạnh điều khiển. Đây là nền tảng để đọc cảnh báo null, phát hiện lỗi và nguy cơ bảo mật, đánh giá false positive và tích hợp công cụ Java trong IDE, build, CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khi nào toán hạng bên phải của `&&` hoặc `||` được đánh giá, và phân biệt chúng với `&`, `|` trên biểu thức `boolean`.
2. Tách một biểu thức điều kiện phức hợp thành các nút kiểm tra và **cạnh true/false** trong CFG.
3. Suy luận trạng thái của biến trên từng cạnh, đặc biệt với null check và *path-sensitive data-flow analysis*.
4. Xác định tác dụng phụ, lời gọi và ngoại lệ bị bỏ qua hoặc được thực hiện bởi một nhánh ngắn mạch.
5. Giải thích các cảnh báo phân tích tĩnh liên quan đến guard, điều kiện bảo mật và độ phủ kiểm thử.

## 1. Ngữ nghĩa ngắn mạch của `&&` và `||`

Hai toán tử áp dụng cho các toán hạng có kiểu `boolean` hoặc `Boolean` có thể unbox thành `boolean`. Java đánh giá **toán hạng trái trước**. Chỉ sau khi có kết quả bên trái, Java mới quyết định có đánh giá toán hạng phải hay không.

| Biểu thức | Giá trị bên trái | Đánh giá bên phải? | Kết quả |
|---|---|---|---|
| `a && b` | `false` | **Không** | `false` |
| `a && b` | `true` | Có | Bằng giá trị `b` |
| `a || b` | `true` | **Không** | `true` |
| `a || b` | `false` | Có | Bằng giá trị `b` |

Đây là quy tắc **điều khiển thực thi**, không chỉ là bảng chân trị Boolean. Bảng chân trị cuối cùng của `&&` giống phép AND logic, nhưng điểm khác biệt quan trọng đối với phân tích tĩnh là **`b` có thể hoàn toàn không chạy**.

### 1.1. Ví dụ quan sát được

```java
class ShortCircuitDemo {
    static boolean left(boolean result) {
        System.out.print("L ");
        return result;
    }

    static boolean right() {
        System.out.print("R ");
        return true;
    }

    static void run() {
        System.out.println(left(false) && right()); // L false
        System.out.println(left(true)  && right()); // L R true
        System.out.println(left(true)  || right()); // L true
        System.out.println(left(false) || right()); // L R true
    }
}
```

`right()` chỉ chạy khi `&&` gặp trái là `true` hoặc `||` gặp trái là `false`. Nếu `right()` ghi log, gửi request, sửa một collection hoặc ném ngoại lệ, những hành vi ấy cũng chỉ có thể xảy ra trên các đường đi thực sự đánh giá `right()`.

### 1.2. `&&`, `||` khác `&`, `|` như thế nào?

Với các toán hạng `boolean`, `&` và `|` vẫn tính AND/OR logic nhưng **đánh giá cả hai toán hạng** trên đường đi bình thường. Với kiểu nguyên, chúng là toán tử bitwise; không nên dùng cùng một cách diễn giải cho mọi kiểu dữ liệu.

```java
static boolean safe(String text) {
    return text != null && text.length() > 0;
}

static boolean unsafe(String text) {
    return text != null & text.length() > 0;
}
```

Nếu `text == null`, `safe` trả `false` mà không gọi `length()`, còn `unsafe` sẽ đánh giá `text.length()` và ném `NullPointerException`. Toán tử `^` trên `boolean` cũng đánh giá cả hai phía và cho XOR, không có quy tắc ngắn mạch như `&&`/`||`.

**Không được đổi `&&` thành `&`, hoặc `||` thành `|`, chỉ vì bảng giá trị Boolean cuối cùng giống nhau.** Khi có tác dụng phụ hoặc ngoại lệ, hai chương trình có thể có hành vi khác biệt đáng kể.

## 2. Một điều kiện viết trên một dòng tạo nhiều cạnh CFG

**Control-flow graph (CFG)** là đồ thị gồm các **basic block** hoặc nút thực thi và các cạnh thể hiện những bước chương trình có thể thực hiện tiếp. Ở mức cơ bản, một điều kiện Boolean tạo hai cạnh: **true** và **false**. Với ngắn mạch, mỗi toán hạng có thể tạo một nhánh trước khi biểu thức Boolean toàn phần hoàn tất.

Xét:

```java
static boolean eligible(String name, boolean enabled) {
    return enabled && name != null && !name.isBlank();
}
```

`String.isBlank()` có từ Java 11. Đoạn mã chỉ gọi `isBlank()` nếu `enabled` là `true` **và** `name` không null.

Sơ đồ luồng điều khiển rút gọn:

```text
            [B0: enabled?]
             /          \
        false            true
          |                |
          |          [B1: name != null?]
          |           /             \
          |         false           true
          |           |               |
          |           |         [B2: !name.isBlank()?]
          |           |            /         \
          |           |          true        false
          |           |           |            |
          |           |       [B_true]         |
          |           |           |            |
          +-----------+-----------|------------+
                      |           |
                [B_false]         |
                      |           |
               [return false] [return true]
```

Đọc theo các cạnh:

| Đường đi | Những kiểm tra được thực hiện | Kết quả |
|---|---|---|
| `enabled == false` | Chỉ `enabled` | `false`; không đọc `name` qua `isBlank()` |
| `enabled == true`, `name == null` | `enabled`, `name != null` | `false`; không gọi `isBlank()` |
| `enabled == true`, `name` khác null, rỗng/toàn khoảng trắng | Cả ba kiểm tra | `false` |
| `enabled == true`, `name` khác null, không trắng | Cả ba kiểm tra | `true` |

Về mặt CFG, `B2` **chỉ có thể đạt tới** từ cạnh `true` của `B1`, mà `B1` chỉ có thể đạt tới từ cạnh `true` của `B0`. Điều này giải thích cách điều kiện trước bảo vệ phép gọi ở phía sau. Một công cụ thấy `name.isBlank()` nhưng bỏ qua cấu trúc nhánh có thể báo nhầm lỗi null.

### 2.1. Hạ biểu thức xuống các lệnh nhánh

Không nhất thiết phải chạy máy ảo mới biết đường đi. Trình phân tích có thể chuyển biểu thức nguồn thành IR tương đương:

```text
entry:
    if (!enabled) goto reject
    if (name == null) goto reject
    t1 = call String.isBlank(name)
    if (t1) goto reject
    goto accept

reject:
    return false

accept:
    return true
```

IR này là **giả mã**, không phải các lệnh JVM nguyên văn. Cách sắp xếp block, số lệnh, kỹ thuật ghép nhánh và nhãn của một compiler/analyzer thực tế có thể khác. Điều phải giữ là **tập đường đi khả thi và hành vi quan sát được**, bao gồm thứ tự lời gọi và điểm có thể ném ngoại lệ.

### 2.2. Vì sao một câu `if` có thể chứa nhiều điểm quyết định?

Ví dụ `if (a() && b() && c())` gồm ba phép kiểm tra có điều kiện, dù chỉ có một từ khóa `if`. Một phép đo branch coverage có thể quan tâm tới các nhánh bên trong biểu thức; một phép đo chỉ dựa trên số câu `if` sẽ nhìn khác. Tương tự, cách tính *cyclomatic complexity* ở các công cụ có thể khác nhau tùy việc chúng đếm các toán tử logic hoặc đồ thị đã xây dựng. Khi so sánh số đo giữa IDE và CI, cần xem **định nghĩa metric và cách công cụ lập CFG**.

## 3. Điều kiện phức hợp: ghép `&&`, `||` và dấu ngoặc

Trong Java, `&&` có độ ưu tiên cao hơn `||`. Vì thế:

```java
a() || b() && c()
```

được hiểu là:

```java
a() || (b() && c())
```

Luồng đánh giá:

1. Chạy `a()`; nếu trả `true`, cả `b()` và `c()` đều **bị bỏ qua**.
2. Nếu `a()` trả `false`, chạy `b()`; nếu `b()` trả `false`, **bỏ qua** `c()` và cho kết quả `false`.
3. Chỉ khi `a()` trả `false` và `b()` trả `true` thì `c()` mới chạy; kết quả toàn biểu thức bằng kết quả `c()`.

| `a()` | `b()` | `c()` | Dãy lời gọi đã thực sự xảy ra | Kết quả |
|---|---|---|---|---|
| `true` | Không chạy | Không chạy | `a` | `true` |
| `false` | `false` | Không chạy | `a → b` | `false` |
| `false` | `true` | `false` | `a → b → c` | `false` |
| `false` | `true` | `true` | `a → b → c` | `true` |

Nếu thay đổi dấu ngoặc thành `(a() || b()) && c()`, `c()` phải chạy khi `a()` là `true` **hoặc** khi `a()` là `false` và `b()` là `true`. Hai biểu thức có thể khác cả kết quả lẫn tác dụng phụ. Trình phân tích phải dựa vào **cây biểu thức/AST và độ ưu tiên toán tử**, không dựa trên chuỗi tên lời gọi xuất hiện.

Một CFG khái quát của `a || (b && c)`:

```text
         [a()?]
         /    \
       T       F
       |       |
       |     [b()?]
       |      /   \
       |     F     T
       |     |     |
       |     |   [c()?]
       |     |   /    \
       |     |  F      T
       |     |  |      |
   [true]  [false]   [true]
```

Các nhánh cùng nhãn kết quả có thể hợp nhất thành một block trả về, nhưng giữ các **cạnh** xuất phát từ từng phép kiểm tra giúp suy luận chính xác điều gì đã được thực thi.

### 3.1. Toán tử phủ định và phép biến đổi logic

`!` đảo kết quả Boolean nhưng không khiến biểu thức chưa đánh giá phải chạy. Ví dụ `!(a && b)` và `!a || !b` có kết quả tương đương, đồng thời vẫn đánh giá `a` trước `b` nếu `b` cần chạy. Tuy nhiên, **đổi chỗ toán hạng** từ `a && b` thành `b && a` không phải phép tối ưu hợp lệ nói chung nếu các toán hạng có tác dụng phụ, có thể ném ngoại lệ hoặc quan hệ guard phụ thuộc thứ tự.

```java
value != null && value.length() > 0 // Guard trước khi dereference.
value.length() > 0 && value != null // Có thể ném NPE ngay ở vế trái.
```

Ngay cả khi xét logic thuần túy hai biểu thức chỉ khác thứ tự, từ góc nhìn Java có thể khác hành vi thực thi.

## 4. Cạnh điều khiển mang điều kiện cho phân tích luồng dữ liệu

Một CFG không chỉ nói **đi tới đâu**, mà còn cho phép bộ phân tích chú thích những gì được biết trên từng cạnh. Với đoạn:

```java
boolean nonEmpty(String text) {
    return text != null && !text.isEmpty();
}
```

Phân tích nullness có thể dùng các trạng thái trừu tượng `{NULL, NON_NULL, MAYBE_NULL}`:

```text
B0: text != null?
  true  -> state(text) = NON_NULL -> B1
  false -> state(text) = NULL     -> return false

B1: !text.isEmpty()?
  true  -> return true
  false -> return false
```

Trên cạnh `B0.true`, lời gọi `isEmpty()` được bảo vệ. Nhưng tại điểm trả `false` của toàn biểu thức, `text` có thể **null hoặc không null nhưng rỗng**. Nếu chương trình tiếp tục sau một câu `if`, bộ phân tích cần **nối** (*join*) trạng thái của các đường đi liên quan; không thể lấy điều kiện `text != null` và áp dụng nó cho tất cả điểm sau `if`.

### 4.1. Hiểu điều kiện theo đường đi, không chỉ nhìn mẫu cú pháp

| Điều kiện | Khi nào vế phải chạy? | Nhận xét với `x == null` |
|---|---|---|
| `x != null && x.isEmpty()` | Chỉ khi `x != null` | Bảo vệ `isEmpty()` khỏi null |
| `x == null || x.isEmpty()` | Chỉ khi `x != null` | Cũng bảo vệ `isEmpty()` khỏi null |
| `x == null && x.isEmpty()` | Chỉ khi `x == null` | **Không an toàn**; đi vào vế phải đúng lúc null |
| `x != null || x.isEmpty()` | Chỉ khi `x == null` | **Không an toàn**; có thể ném NPE |
| `x != null & x.isEmpty()` | Luôn chạy vế phải nếu vế trái hoàn tất | **Không an toàn** vì `&` không ngắn mạch |

Mẫu `x != null` tự nó không chứng minh câu lệnh sau an toàn. **Cạnh nào dẫn tới phép dereference** mới quyết định bằng chứng có giá trị hay không.

### 4.2. `||` cũng tạo ra thông tin hữu ích

```java
static boolean missingOrBlank(String text) {
    return text == null || text.isBlank();
}
```

Vế `text.isBlank()` chỉ chạy trên cạnh `text != null`. Nếu toàn biểu thức là `false`, ta biết `text != null` **và** `text.isBlank() == false` trên đường đi đó. Nếu kết quả là `true`, vẫn có **hai khả năng**: `text == null` hoặc `text != null` nhưng blank. Một analyzer không lưu quan hệ giữa nhánh và điều kiện có thể giảm độ chính xác, dẫn tới cảnh báo null sai hoặc không tận dụng được guard hợp lệ.

### 4.3. Guard không bảo vệ được lời gọi đánh giá lại giá trị khác

```java
static boolean hasValue(java.util.function.Supplier<String> supplier) {
    // Không thể suy luận hai lần gọi trả cùng giá trị:
    return supplier.get() != null && supplier.get().length() > 0;
}
```

`Supplier<String>.get()` có thể trả hai giá trị khác nhau, kể cả `null` ở lần thứ hai. Guard ở đây bảo vệ **kết quả của lần gọi đầu**, không tự chứng minh kết quả lần thứ hai non-null.

Để bảo vệ chính giá trị được dùng, **đọc một lần vào biến local**:

```java
static boolean hasValueSafely(java.util.function.Supplier<String> supplier) {
    String value = supplier.get();
    return value != null && value.length() > 0;
}
```

Biến local `value` không bị gán lại giữa hai phép kiểm tra, nên guard có thể được analyzer theo dõi chính xác hơn. Với field bị luồng khác thay đổi, getter có tác dụng phụ hoặc object bị thay đổi qua lời gọi, còn phải xét alias và mô hình đồng thời.

## 5. Tác dụng phụ và ngoại lệ làm thay đổi cạnh khả thi

Short-circuit quyết định **có chạy một thao tác hay không**. Vì thế, việc chỉ so sánh giá trị `true/false` là chưa đủ khi toán hạng chứa cập nhật trạng thái hoặc có thể ném ngoại lệ.

### 5.1. Tác dụng phụ bị bỏ qua

```java
static int calls;

static boolean record() {
    calls++;
    return true;
}

static void demo() {
    calls = 0;
    boolean first = false && record(); // first = false, calls = 0.
    boolean second = true || record(); // second = true, calls = 0.
    boolean third = true && record();  // third = true, calls = 1.
}
```

Vế phải không chạy thì phép tăng `calls` cũng không diễn ra. Nếu dùng vế phải để gửi audit log hoặc thực hiện một thao tác bắt buộc, cách đặt nó trong điều kiện ngắn mạch có thể khiến tác vụ bị bỏ qua ngoài ý muốn.

### 5.2. Ngoại lệ tạo thêm cạnh so với true/false

```java
static boolean valid(String input) {
    return input != null && parseAndCheck(input);
}
```

Giả sử `parseAndCheck` có thể ném `IllegalArgumentException`. Có ít nhất ba khả năng quan trọng:

1. `input == null`: toàn biểu thức `false`, `parseAndCheck` **không chạy**.
2. `input != null`, `parseAndCheck` trả `true` hoặc `false`: đi theo cạnh trả giá trị tương ứng.
3. `input != null`, `parseAndCheck` ném ngoại lệ: **không trả** `true` hay `false` từ biểu thức; điều khiển đi theo **cạnh ngoại lệ** tới `catch` phù hợp hoặc ra khỏi phương thức.

Sơ đồ điều kiện đầy đủ hơn:

```text
          [input != null?]
            /         \
         false        true
           |            |
     [return false]  [parseAndCheck(input)]
                         /     |       \
                      true    false   throw
                       |        |       |
                  [return T] [return F] [catch/exit]
```

Không nên thay cạnh ngoại lệ bằng cạnh `false`. `&&` **không bắt ngoại lệ**, cũng không đảm bảo rằng hàm bên phải hoàn tất. Khi dựng CFG từ bytecode, bộ phân tích có thể thấy các lệnh nhảy điều kiện cùng thông tin exception handler; nó còn cần mô hình ngoại lệ **ngầm định** từ thao tác như dereference null và lời gọi thư viện.

### 5.3. `Boolean` có thể khiến unboxing ném NPE

```java
static boolean check(Boolean enabled, String name) {
    return enabled != null && enabled && name != null;
}
```

Ở đây, nếu `enabled == null` thì `enabled && ...` không được đánh giá, tránh unboxing null. Nhưng nếu viết `return enabled && name != null;`, quá trình chuyển `enabled` từ `Boolean` sang `boolean` có thể ném `NullPointerException` **ngay ở phép kiểm tra đầu tiên**. Cần quan tâm cả kiểu dữ liệu, không chỉ hình dạng toán tử.

Trong dữ liệu cần kiểm tra khả năng `null`, dạng `Boolean.TRUE.equals(enabled)` có thể diễn đạt rõ ý định mà không unbox một `Boolean` null.

## 6. `if`, `while`, `for` và phạm vi biến có pattern

Ngữ nghĩa `&&` và `||` áp dụng trong mọi ngữ cảnh biểu thức Boolean, không chỉ câu `if`.

### 6.1. Điều kiện vòng lặp

```java
static final class Node {
    int value;
    Node next;
}

static int countPositivePrefix(Node head) {
    int count = 0;
    Node node = head;
    while (node != null && node.value > 0) {
        count++;
        node = node.next;
    }
    return count;
}
```

Mỗi lần kiểm tra `while`, chương trình đánh giá `node != null` trước. Nếu `node == null`, `node.value` không được truy cập và vòng lặp kết thúc. Nếu không null nhưng `node.value <= 0`, vế phải trả false và cũng kết thúc vòng lặp. Sau mỗi vòng, `node` có thể thay đổi; analyzer phải tính lại trạng thái tại **đầu vòng** và suy luận tới điểm cố định (*fixpoint*) khi có chu trình trong CFG.

Ở các vòng `for`/`do-while`, luật short-circuit vẫn áp dụng cho biểu thức điều kiện, nhưng **thời điểm đánh giá điều kiện** và cạnh lặp/thoát khác nhau: `while` và `for` kiểm tra trước mỗi lượt, còn `do-while` kiểm tra sau thân vòng. Khi có `break`/`continue`, CFG phải bổ sung các cạnh chuyển điều khiển tương ứng. Chỉ vì một vế được bảo vệ trong lần kiểm tra trước không có nghĩa nó còn an toàn trong lượt kiểm tra tiếp theo nếu biến đã được cập nhật.

### 6.2. Pattern variable chỉ có scope trên đường phù hợp

Java hỗ trợ pattern matching cho `instanceof`:

```java
static boolean hasLongName(Object object) {
    return object instanceof String text && text.length() >= 8;
}
```

Nếu `object` không phải `String`, vế `text.length()` được bỏ qua. Khi nó chạy, pattern `String text` đã khớp và biến `text` nằm trong scope phù hợp. Đây là ví dụ **flow scoping**: một khai báo chỉ có thể được dùng ở những đường điều khiển bảo đảm pattern đã khớp. Đổi thứ tự thành `text.length() >= 8 && object instanceof String text` không hợp lệ vì `text` chưa nằm trong scope tại chỗ dùng.

`||` có quy tắc liên quan nhưng khác: chẳng hạn `!(object instanceof String text) || text.length() >= 8` có thể dùng `text` ở vế phải vì vế đó chỉ chạy khi phủ định của pattern là `false`, nghĩa là pattern thực sự khớp. Công cụ phân tích Java cần dựa vào ngữ nghĩa pattern của phiên bản ngôn ngữ đang dùng, không chỉ đếm dấu ngoặc.

## 7. Liên hệ với các quy tắc phát hiện lỗi và bảo mật

| Nhóm kiểm tra | Cạnh điều khiển cần nhìn | Nguy cơ nếu mô hình sai |
|---|---|---|
| Null dereference | Cạnh `x != null` dẫn tới lời gọi `x.method()` | **False positive** khi bỏ qua guard; **false negative** khi coi guard ở nhánh không phù hợp là an toàn |
| Division by zero | Cạnh `d != 0` trước biểu thức `n / d` | Báo lỗi giả nếu có guard; bỏ sót lỗi nếu guard có thể không chạy hoặc dữ liệu thay đổi |
| Index/bounds check | Cạnh `i >= 0 && i < array.length` trước truy cập `array[i]` | Không phân biệt đường đã đủ điều kiện và đường chưa đủ điều kiện |
| Audit/side effect | Điều kiện làm bỏ qua lời gọi log, ghi hoặc cập nhật | Không thấy thao tác bị bỏ qua vì toàn biểu thức vẫn có kết quả boolean |
| Taint/sanitization | Cạnh kiểm tra hợp lệ dẫn đến sink; ngoại lệ của validator | Đánh đồng “đã gọi validator” với “đã kiểm chứng giá trị đầu vào” |
| Dead code/coverage | Cạnh true/false từ từng toán hạng trong điều kiện ghép | Đếm nhầm đường khả thi hoặc yêu cầu bộ test không phù hợp |

### 7.1. Guard bảo mật phải điều khiển đúng thao tác

```java
static void update(User user, Request request) {
    if (user != null && isAuthorized(user, request)) {
        applyUpdate(request);
    }
}
```

`User`, `Request`, `isAuthorized` và `applyUpdate` là các kiểu/API minh họa. Cấu trúc `&&` cho phép analyzer suy ra `isAuthorized` chỉ được gọi khi `user != null`, còn `applyUpdate` chỉ được gọi nếu **cả hai phép kiểm tra đã hoàn tất và trả true**. Tuy nhiên, riêng CFG **không chứng minh** `isAuthorized` thực sự kiểm tra đúng quyền; điều đó cần hợp đồng/định nghĩa phương thức và ngữ cảnh nghiệp vụ.

Đặt thao tác ghi vào vế phải của điều kiện cũng cần chủ ý rõ ràng:

```java
boolean changed = isAuthorized(user, request) && applyUpdateAndReturnSuccess(request);
```

Ở đây `applyUpdateAndReturnSuccess` chỉ chạy khi `isAuthorized` trả true. Nếu `isAuthorized` ném ngoại lệ thì thao tác cập nhật cũng không chạy. Điều kiện này có thể hợp lệ, nhưng việc giấu tác dụng phụ vào biểu thức Boolean khiến code khó kiểm tra hơn và dễ dẫn tới lỗi khi refactor. Trong mã xử lý quyền nhạy cảm, dùng câu `if` với các bước kiểm tra và cập nhật rõ ràng thường dễ review hơn.

### 7.2. Một giả định “đã kiểm tra” có thể sai

```java
boolean accepted = isKnown(input) || validateAndRecord(input);
```

Nếu `isKnown(input)` trả `true`, `validateAndRecord(input)` **không được gọi**. Vì thế không thể kết luận rằng mọi đầu vào được chấp nhận đều đã được `validateAndRecord` kiểm tra hoặc ghi nhận. Ngược lại, khi `isKnown` trả false, lời gọi này có thể tạo tác dụng phụ hoặc ném ngoại lệ. Với dữ liệu không tin cậy, analyzer cần theo dõi chính xác **nhánh nào đi tới sink** và hợp đồng của các phép kiểm tra. Không được mặc định một tên phương thức nghe giống `validate` hay `sanitize` là đã đủ chứng minh an toàn.

## 8. Biểu diễn trong AST, bytecode và IR

Ba mức biểu diễn khác nhau nhưng phải bảo toàn ý nghĩa của điều kiện ngắn mạch:

| Mức biểu diễn | Quan sát điển hình | Điều analyzer cần làm |
|---|---|---|
| **AST từ mã nguồn** | Nút `&&`, `||`, `!`, thứ tự toán hạng và cấu trúc ngoặc | Biến phép tính Boolean thành những nhánh có điều kiện; liên kết symbol và kiểu; không đánh giá trước vế phải |
| **JVM bytecode** | Các lệnh nhảy có điều kiện như `ifeq`, `ifne`, `ifnull`, `ifnonnull` và nhãn đích | Dựng cạnh từ lệnh nhảy; mô hình stack/locals và ngoại lệ; không chờ lệnh bytecode tên `&&` hoặc `||` |
| **CFG/IR** | Basic block, cạnh true/false/throw, phép gọi và phép nối trạng thái | Tính tính khả đạt, thu hẹp trạng thái trên cạnh, hợp nhất kết quả và phát hiện đường lỗi |

Ở bytecode, compiler có thể hạ `&&`/`||` thành **nhánh và nhãn nhảy**, thay vì có một opcode riêng tên `&&` hay `||`. Chẳng hạn đoạn:

```java
static boolean acceptable(String s) {
    return s != null && s.length() > 0;
}
```

có thể được biểu diễn ở dạng bytecode **minh họa** như sau:

```text
aload_0                       ; load s
ifnull L_false                 ; null -> bỏ qua lời gọi length
aload_0
invokevirtual String.length:()I
ifle L_false                  ; length <= 0 -> false
iconst_1
ireturn
L_false:
iconst_0
ireturn
```

Tên nhãn, offset và cách sắp xếp thực tế phụ thuộc vào trình biên dịch. Ý nghĩa quan trọng là `String.length()` **chỉ có một đường đến khi null check đã đúng**. Ngoài hai đường trả về, CFG chi tiết có thể ghi các cạnh ngoại lệ ở lời gọi method hoặc thao tác khác có khả năng thất bại.

Quan sát artifact đã biên dịch bằng JDK:

```bash
javac -g Example.java
javap -c -l -p Example
```

Tên `Example` là ví dụ: hãy thay bằng tên lớp/file `.java` thực tế chứa phương thức muốn xem. `-c` hiển thị bytecode, `-l` hiển thị metadata về dòng và biến cục bộ nếu có. `javap` cho biết hình thức compiler đã tạo; muốn xác minh kết luận của static analyzer còn cần hiểu CFG, mô hình ngoại lệ và cấu hình rule của analyzer.

### 8.1. Vì sao IDE và CI có thể báo khác nhau?

Một rule tìm kiếm cú pháp `x != null` có thể xử lý khác rule xây CFG và theo dõi nhánh. Công cụ chỉ chạy trên source khác công cụ quét `.class` ở chỗ nó có thể biết dấu ngoặc, annotation, tên local và vị trí sửa rõ hơn; công cụ bytecode lại theo dõi được control transfer sau khi compiler hạ biểu thức. Kết quả còn thay đổi theo Java version, classpath, generated code, phiên bản ruleset và mức *flow sensitivity*/*path sensitivity*. **Sự khác nhau về số lượng cảnh báo không tự chứng minh công cụ nào sai.**

## 9. Đọc cảnh báo và thiết kế kiểm thử cho điều kiện ngắn mạch

Khi một analyzer báo lỗi ở vế phải của `&&`/`||`, hãy lần theo **đường duy nhất hoặc tập đường khả thi** dẫn tới vế phải:

1. **Xác định toán tử và kiểu:** đó là `&&`/`||` hay `&`/`|` trên boolean? Có `Boolean` cần unbox không?
2. **Khôi phục cây điều kiện:** kiểm tra dấu ngoặc và thứ tự ưu tiên; xác định những toán hạng được đánh giá trước điểm báo lỗi.
3. **Gắn điều kiện lên cạnh:** muốn đến vế phải của `a && b` thì `a` phải true; muốn đến vế phải của `a || b` thì `a` phải false.
4. **Theo dõi đúng giá trị:** guard có bảo vệ cùng local/field/lần gọi không? Một getter được gọi hai lần có thể trả hai kết quả khác nhau.
5. **Tìm tác dụng phụ và ngoại lệ:** lời gọi nào chắc chắn diễn ra, lời gọi nào bị bỏ qua, có thể chuyển sang `catch` ở đâu?
6. **Kiểm tra chứng cứ:** với null/taint/authorization, đã loại bỏ được mọi đường lỗi khả thi chưa? Nếu chưa, cảnh báo có thể đúng; nếu có, giải thích cụ thể vì sao là false positive.

### 9.1. Tập ca kiểm thử tối thiểu hữu ích

Với `return a() && b()`, nên có ít nhất các ca:

| Ca kiểm thử | `a()` | `b()` | Kỳ vọng về lời gọi |
|---|---|---|---|
| A | `false` | **Không được gọi** | Chỉ `a` chạy; trả `false` |
| B | `true` | `false` | Cả `a`, `b` chạy; trả `false` |
| C | `true` | `true` | Cả `a`, `b` chạy; trả `true` |

Đối với `a() || b()`, các ca đối xứng: `a == true` bỏ qua `b`; `a == false` và `b == false/true` đều gọi `b`. Nếu `b()` có thể ném ngoại lệ, thêm ca `a` cho phép vào `b` và `b` ném. Các ca này chứng minh cả **giá trị trả về lẫn sự xuất hiện của tác dụng phụ**, tránh kiểm thử chỉ nhìn kết quả cuối cùng.

Một bộ test đủ ba ca trên chưa chắc bao phủ hết các điều kiện lồng nhau. Các tiêu chí như branch coverage, condition coverage hoặc MC/DC có yêu cầu riêng; lựa chọn phụ thuộc mức rủi ro và chuẩn kiểm thử của dự án.

## 10. Bài tập tự kiểm tra

### Bài 1 — Xác định lời gọi nào diễn ra

Cho `a()`, `b()`, `c()` chỉ trả `boolean` và in tên của mình khi được gọi:

```java
boolean result = a() || b() && c();
```

Hãy liệt kê dãy lời gọi nếu (a) `a()` trả true; (b) `a()` false, `b()` false; (c) `a()` false, `b()` true.

### Bài 2 — Phân loại null guard

Khi `text == null`, biểu thức nào **không ném NPE do lời gọi `length()`**?

```java
// A
text != null && text.length() > 0
// B
text == null || text.length() > 0
// C
text != null || text.length() > 0
// D
text != null & text.length() > 0
```

### Bài 3 — Vẽ CFG

Với `if (enabled && input != null && validate(input)) { save(input); }`, hãy đặt tên các nút kiểm tra `enabled`, `input != null`, `validate(input)` và `save(input)`; vẽ các cạnh true/false. Có đường đi nào đến `save` khi `input == null` không, nếu không xét việc biến `input` bị thay đổi bên ngoài?

### Bài 4 — Ngoại lệ có phải false không?

`isReady() && checkRemote()` chạy khi `isReady()` trả true, nhưng `checkRemote()` ném `IOException` (giả sử phương thức xử lý/khai báo checked exception hợp lệ). Toàn biểu thức có trả false không? Chương trình sẽ tiếp tục qua cạnh nào?

### Bài 5 — Hai lần gọi getter

Vì sao `object.getText() != null && object.getText().length() > 0` có thể chưa an toàn trong khi `String value = object.getText(); value != null && value.length() > 0` rõ hơn? Nêu cách cải thiện để analyzer dễ chứng minh.

### Gợi ý đáp án

- **Bài 1:** (a) chỉ `a`; (b) `a → b`; (c) `a → b → c`. Kết quả cuối ở ca (c) phụ thuộc `c()`.
- **Bài 2:** A và B. C đánh giá `length()` khi `text == null`; D dùng `&` nên vẫn đánh giá vế phải.
- **Bài 3:** Mỗi kiểm tra tạo cạnh false đến block bỏ qua `save`; chỉ chuỗi ba cạnh true mới đến `save`. Nếu `input == null`, điều kiện thứ hai false và `validate`/`save` không chạy.
- **Bài 4:** Không. Nếu vế phải ném ngoại lệ, biểu thức không hoàn tất bình thường; điều khiển đi theo cạnh ngoại lệ đến handler hoặc thoát lên caller theo hợp đồng của chương trình.
- **Bài 5:** Hai lần gọi getter có thể quan sát hai giá trị khác nhau hoặc có tác dụng phụ. Chụp giá trị một lần vào local, kiểm tra local rồi dùng chính local; vẫn cần xét các tác dụng phụ riêng của thao tác tiếp theo.

**Ghi nhớ:** `&&` và `||` là **cấu trúc điều khiển ngầm trong biểu thức**. Cạnh dẫn tới vế phải phụ thuộc vào kết quả vế trái; các cạnh ấy quyết định cả sự an toàn của phép dereference, tác dụng phụ, ngoại lệ và bằng chứng để static analyzer kết luận. Khi đọc hoặc xây một quy tắc phân tích Java, hãy đi từ cây biểu thức đến CFG, rồi theo dõi trạng thái trên từng cạnh trước khi đánh giá cảnh báo đúng hay sai.
