# Phân biệt mã không thể đi tới và đường đi không khả thi

## 1. Đặt vấn đề: một dòng có thể xuất hiện trong mã nhưng không bao giờ chạy

Trong phân tích tĩnh Java, **luồng điều khiển (control flow)** cho biết chương trình có thể chuyển từ câu lệnh nào đến câu lệnh nào. Công cụ thường mô hình hóa điều đó thành **đồ thị luồng điều khiển (Control-Flow Graph, CFG)**. Từ CFG, ta có thể đặt hai câu hỏi gần nhau nhưng không đồng nhất:

1. **Một khối có thể đi tới được không?** Có tồn tại đường đi trong CFG từ điểm bắt đầu đến khối đó hay không?
2. **Một đường đi cụ thể có khả thi không?** Có tồn tại đầu vào và trạng thái thực thi thỏa mãn tất cả điều kiện để chương trình thực sự đi theo đường đó hay không?

Đây là nội dung của bài **Phân biệt mã không thể đi tới và đường đi không khả thi** trong chương **Luồng điều khiển**, thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Việc phân biệt hai khái niệm giúp đọc đúng các cảnh báo *unreachable code*, *dead code*, *possible null dereference* và cảnh báo bảo mật; đồng thời hiểu vì sao phân tích luồng dữ liệu, diễn giải trừu tượng và các công cụ Java trong IDE, build, CI có thể cho kết quả khác nhau.

Sau bài này, bạn có thể:

- Xác định khối không thể đi tới bằng tìm kiếm trên CFG.
- Nhận diện một đường đi có đầy đủ cạnh CFG nhưng có điều kiện mâu thuẫn.
- Phân biệt kiểm tra khả năng tới được của trình biên dịch Java với chứng minh tính khả thi theo giá trị.
- Giải thích vai trò của điều kiện đường đi (*path condition*), phân tích theo đường (*path-sensitive analysis*) và xấp xỉ trừu tượng.
- Đọc cảnh báo có liên quan đến `if`, vòng lặp, ngoại lệ và lời gọi phương thức mà không vội gán nhãn false positive.

## 2. Định nghĩa chính xác và phạm vi sử dụng

### 2.1. Mã không thể đi tới (*unreachable code*)

**Ở nghĩa cấu trúc CFG:** một khối là **không thể đi tới** nếu **không tồn tại đường đi nào trong CFG** từ nút vào (*entry*) đến khối đó. Ví dụ: sau một lệnh `return` vô điều kiện, nếu không có cạnh điều khiển nào dẫn đến câu lệnh kế tiếp thì khối kế tiếp không thể đi tới.

**Ở nghĩa ngữ nghĩa khi thực thi:** một câu lệnh là không thể thực thi được nếu **không tồn tại lần chạy hợp lệ nào** đi đến câu lệnh đó. Một khối có thể *có đường trên CFG* nhưng vẫn không bao giờ thực thi do tất cả đường đến nó đều có điều kiện mâu thuẫn.

Do đó, khi một công cụ báo *unreachable*, cần xem nó đang nói về **không có cạnh đồ thị**, **không thỏa điều kiện chương trình**, hay quy tắc **reachability của trình biên dịch Java**. Ba cách sử dụng có liên hệ nhưng không tương đương hoàn toàn.

### 2.2. Đường đi không khả thi (*infeasible path*)

**Đường đi không khả thi** là chuỗi cạnh được CFG biểu diễn nhưng **không có đầu vào/trạng thái hợp lệ nào** khiến chương trình thực sự đi qua toàn bộ chuỗi đó. Nguyên nhân có thể là điều kiện nhánh mâu thuẫn, bất biến vòng lặp, ràng buộc kiểu, điều kiện đầu vào hoặc hệ quả của một lời gọi.

Ví dụ:

```java
static void inspect(int score) {
    if (score > 90) {
        if (score < 0) {
            System.out.println("Không thể xuất hiện");
        }
    }
}
```

Nếu xem từng `if` như hai cạnh **đúng/sai**, CFG vẫn có chuỗi cạnh đi qua hai nhánh đúng. Nhưng điều kiện của chuỗi ấy là `score > 90 && score < 0`, không có giá trị `int` nào thỏa được. Vì vậy, **đường đi không khả thi**; câu `println` cũng **không thể thực thi theo ngữ nghĩa** mặc dù có đường kết nối trong CFG sơ bộ.

### 2.3. Không đồng nhất với *dead store* và mã không cần thiết

```java
static int example() {
    int count = 1; // Phép gán này được thực thi
    count = 2;     // Ghi đè trước khi lần đọc đầu tiên xảy ra
    return count;
}
```

`count = 1` là ví dụ của **dead store** (giá trị được ghi không đóng góp vào lần đọc về sau), nhưng **câu lệnh gán vẫn được chạy**. Mã thừa, giá trị chết theo *liveness* và mã không thể đi tới không phải cùng một khái niệm.

## 3. Đọc khả năng tới được trên đồ thị luồng điều khiển

Xét phương thức:

```java
static int absolute(int n) {
    if (n >= 0) {
        return n;
    }
    return -n;
}
```

Một CFG khái niệm:

```mermaid
flowchart TD
    E["Entry"] --> C{"n >= 0?"}
    C -- "Đúng" --> R1["return n"]
    C -- "Sai" --> R2["return -n"]
    R1 --> X["Exit"]
    R2 --> X
```

**Reachability trên CFG** là bài toán đồ thị: bắt đầu từ `Entry`, duyệt mọi cạnh đang có (DFS/BFS hoặc phép lan truyền tương đương). Nút không được thăm là nút không có đường cấu trúc từ entry. Khi kiểm tra bước này, ta chưa cần chứng minh giá trị thực sự nào của `n`.

Nếu CFG đã được một phân tích điều kiện cắt bớt các cạnh không khả thi, kết quả reachability sẽ mạnh hơn; nhưng việc **duyệt đồ thị** và việc **chứng minh cạnh không khả thi** vẫn là hai công đoạn khái niệm khác nhau.

### 3.1. Ví dụ không có cạnh đi tiếp

```java
static int alwaysReturns() {
    return 7;
    // System.out.println("Sau return"); // Nếu bỏ comment: lỗi biên dịch
}
```

Đường thực thi bình thường rời phương thức ngay tại `return 7`; không có cạnh điều khiển từ `return` sang câu lệnh bên dưới. Đoạn bị comment, nếu chuyển thành câu lệnh, bị `javac` từ chối là *unreachable statement*.

Tương tự, `throw` vô điều kiện chấm dứt đường đi bình thường; `break` và `continue` chuyển điều khiển đến đích hợp lệ trong cấu trúc vòng lặp, làm cho các câu lệnh nằm sau chúng trong cùng khối có thể không có đường tới.

```java
static void check(int state) {
    if (state < 0) {
        throw new IllegalArgumentException("negative");
        // System.out.println("Không thể đến"); // Lỗi nếu bỏ comment
    }
}
```

Một CFG đầy đủ cần xét **đường ra ngoại lệ** của `throw` và lời gọi có thể ném ngoại lệ. Không có cạnh đi tiếp theo luồng bình thường **không có nghĩa** toàn bộ chương trình lập tức kết thúc: ngoại lệ có thể được `catch` ở tầng gọi.

### 3.2. CFG cho thấy cạnh khả dĩ, chưa chắc đường thực thi được

```mermaid
flowchart TD
    E["Entry"] --> A{"score > 90?"}
    A -- "Sai" --> X["Exit"]
    A -- "Đúng" --> B{"score < 0?"}
    B -- "Sai" --> X
    B -- "Đúng" --> C["println"]
    C --> X
```

Trong CFG này có đường `Entry → (score > 90: đúng) → (score < 0: đúng) → println`. Trên **đồ thị không gắn ràng buộc**, `println` là nút tới được. Nhưng sau khi kết hợp điều kiện của hai cạnh, ta có thể chứng minh **đường đó không thể được một lần chạy Java thực tế đi qua**.

## 4. Tính khả thi của đường đi: tích lũy điều kiện

Để xét một đường qua các nhánh, ta lập **điều kiện đường đi (path condition, PC)** bằng cách kết hợp những ràng buộc mà mỗi cạnh yêu cầu.

Với ví dụ `inspect(score)`:

| Bước | Cạnh được chọn | Điều kiện đường đi sau bước đó |
| --- | --- | --- |
| Bắt đầu | Vào phương thức | `true` |
| 1 | `score > 90` là đúng | `score > 90` |
| 2 | `score < 0` là đúng | `score > 90 && score < 0` |
| Kết luận | Đến `println` | **Không thỏa mãn** (*unsatisfiable, UNSAT*) |

Một PC **SAT** (*satisfiable*) nghĩa là có ít nhất một gán giá trị cho các biến mô hình hóa thỏa các ràng buộc; **UNSAT** nghĩa là không có. Để chuyển từ SAT của công thức sang một **lần chạy chương trình thực sự**, mô hình còn phải phản ánh đúng ngữ nghĩa của các phép toán, thay đổi trạng thái, ngoại lệ, môi trường và điều kiện đầu vào. SAT trong mô hình xấp xỉ có thể chỉ biểu thị một đường **có vẻ khả thi**.

### 4.1. Ví dụ đường khả thi

```java
static String category(int age) {
    if (age >= 18) {
        if (age < 65) {
            return "Adult";
        }
        return "Senior";
    }
    return "Minor";
}
```

Đường đến `"Adult"` có điều kiện `age >= 18 && age < 65`; có nhiều giá trị đáp ứng, ví dụ `age = 30`, nên đường này **khả thi**. Đường đến `"Senior"` có điều kiện `age >= 18 && age >= 65` và cũng khả thi. Đường đến `"Minor"` có điều kiện `age < 18`, khả thi với `age = 10`.

### 4.2. Ví dụ điều kiện mâu thuẫn dù không nằm trong hai `if` lồng nhau

```java
static void review(int amount) {
    if (amount < 0) {
        return;
    }

    if (amount < 0) {
        System.out.println("Nhánh này không thể chạy");
    }
}
```

Nhánh `return` loại bỏ mọi đường đi tiếp tục với `amount < 0`. Khi đến `if` thứ hai, ta đã biết `amount >= 0`, nên nhánh `amount < 0` không khả thi. Quy tắc cú pháp chỉ so sánh hai dòng `if` riêng lẻ có thể không nhận ra điều này nếu không xét **đường đi từ đầu phương thức**.

## 5. Bảng phân biệt các khái niệm thường gặp

| Khái niệm | Định nghĩa thực dụng | Dấu hiệu | Cách chứng minh điển hình |
| --- | --- | --- | --- |
| **Không tới được theo CFG** | Không có đường cạnh từ entry đến nút | Mã sau `return` vô điều kiện | Duyệt CFG, xét các cạnh hợp lệ |
| **Đường không khả thi** | Có đường CFG nhưng mọi trạng thái thực tế đều vi phạm ít nhất một điều kiện đường đi | `x > 90` rồi `x < 0` trên cùng đường | Phân tích điều kiện, abstract interpretation, SAT/SMT |
| **Nút không thể thực thi theo ngữ nghĩa** | Không có lần chạy hợp lệ nào đi tới nút | Mọi đường CFG đến nút đều không khả thi | Chứng minh tất cả đường vào đều bị loại trừ |
| **Dead store / giá trị chết** | Phép gán được chạy nhưng giá trị ghi không được sử dụng có ý nghĩa | `a = 1; a = 2; use(a);` | Liveness, reaching definitions, def-use |
| **Điều kiện hằng hoặc nhánh dư thừa** | Nhánh luôn đúng hoặc luôn sai theo giả định phân tích | `if (x == x)` với `x` là `int` không đổi trong biểu thức | Simplification kết hợp ngữ nghĩa ngôn ngữ |

**Lưu ý về thuật ngữ:** nhiều công cụ dùng *dead code* như một tên rộng cho mã không bao giờ chạy, giá trị không được dùng, hoặc nhánh không có tác dụng; hãy đọc **rule ID, thông điệp và dấu vết thực thi** để hiểu công cụ đang báo loại nào.

## 6. Reachability trong trình biên dịch Java và reachability theo ngữ nghĩa

Java Language Specification có quy tắc **reachability của câu lệnh** nhằm phát hiện một số lỗi biên dịch. Đây là các quy tắc cấu trúc xác định được khi biên dịch; chúng **không phải** một bộ giải tất cả điều kiện có thể phát sinh ở runtime.

Ví dụ:

```java
static int unreachableStatement() {
    return 1;
    // return 2; // Nếu bỏ comment, javac báo unreachable statement
}
```

Ngược lại, trình biên dịch thường **chấp nhận** những nhánh có điều kiện mâu thuẫn nhưng không thuộc nhóm bị cấm bởi quy tắc reachability đơn giản:

```java
static int allowedButImpossible(int x) {
    if (x > 0 && x < 0) {
        return 99; // Không thể thực thi, nhưng javac vẫn có thể biên dịch
    }
    return x;
}
```

Một ngoại lệ hữu ích khi tìm hiểu quy tắc ngôn ngữ:

```java
static void conditionalCompilationExample() {
    if (false) {
        System.out.println("Nhánh này không được chạy");
    }
}
```

Java **cho phép** dạng `if (false) { ... }` trong mã hợp lệ, kể cả khi nhánh đó không thực thi, để hỗ trợ kiểu viết mã có điều kiện lúc biên dịch. Trong khi đó, thân `while (false)` trực tiếp thường vi phạm quy tắc reachability của Java và bị báo lỗi biên dịch. Vì vậy, **không được suy ra rằng mọi câu lệnh semantically unreachable đều bị `javac` từ chối**.

Ngoài ra, compiler/JIT có thể loại bỏ hoặc tối ưu những nhánh không chạy trong mã máy, nhưng việc một đoạn code bị tối ưu **không tự động đồng nghĩa** với một cảnh báo ở nguồn. Khi phân tích bytecode từ tệp `.class`, có thể không còn dấu vết của một số cấu trúc nguồn; thông tin source map, debug và phiên bản trình biên dịch cũng có thể ảnh hưởng đến việc ánh xạ cảnh báo về dòng gốc.

## 7. Những đường không khả thi đòi hỏi theo dõi quan hệ giữa biến

Nhiều đường không khả thi không biểu hiện rõ bằng hai phép so sánh trái ngược trực tiếp. Xét:

```java
static void correlated(boolean enabled) {
    int mode = 0;
    if (enabled) {
        mode = 1;
    }
    if (enabled && mode == 0) {
        System.out.println("Không thể chạy");
    }
}
```

Khi `enabled` là `true`, `mode` được đổi thành `1`; khi `enabled` là `false`, vế trái của `&&` thất bại. Không có trường hợp nào mà `enabled && mode == 0` đúng. Dù thế, công cụ chỉ theo dõi riêng biệt **tập giá trị của `mode`** là `{0, 1}` và **tập giá trị của `enabled`** là `{false, true}` có thể không nhìn thấy quan hệ giữa chúng.

Trong một phân tích **không nhạy đường đi (path-insensitive)**, việc gộp trạng thái của các nhánh quá sớm có thể tạo tổ hợp giá trị chưa từng xuất hiện trong một lần chạy. Phân tích **nhạy đường đi (path-sensitive)** giữ những điều kiện đường quan trọng để loại trừ tổ hợp đó, nhưng phải đánh đổi tài nguyên tính toán.

### 7.1. Minh họa quá trình gộp trạng thái

| Đường qua `if (enabled)` | Trạng thái ngay sau nhánh | Điều kiện `enabled && mode == 0` |
| --- | --- | --- |
| `enabled == true` | `enabled=true`, `mode=1` | Sai vì `mode != 0` |
| `enabled == false` | `enabled=false`, `mode=0` | Sai vì `enabled == false` |
| Gộp hai biến độc lập | `enabled ∈ {false,true}`, `mode ∈ {0,1}` | Có thể tưởng tượng `true, 0` dù không phải trạng thái thực tế |

Từ đó thấy vì sao **CFG reachability đơn thuần không đủ** để quyết định một cảnh báo về nhánh có thực sự khả thi hay không.

## 8. Đừng loại đường đi bằng phép toán không đúng với ngữ nghĩa Java

Chứng minh một đường không khả thi đòi hỏi **mô hình hóa đúng ngữ nghĩa của ngôn ngữ**, chứ không chỉ sử dụng toán học trên số nguyên vô hạn.

### 8.1. Tràn số nguyên làm mất suy luận tưởng như hiển nhiên

```java
static boolean greaterAfterIncrement(int x) {
    return x + 1 > x;
}
```

Nếu coi `x` là số nguyên toán học không giới hạn, có thể kết luận `x + 1 > x` **luôn đúng**. Nhưng `int` của Java có 32 bit dấu và phép cộng `int` thông thường tràn theo biểu diễn hai phần bù. Khi `x == Integer.MAX_VALUE`, `x + 1` trở thành `Integer.MIN_VALUE`, nên biểu thức trả về `false`.

```java
System.out.println(greaterAfterIncrement(10));                 // true
System.out.println(greaterAfterIncrement(Integer.MAX_VALUE));  // false
```

Vì thế, đường qua cạnh **sai** của `if (x + 1 > x)` vẫn **khả thi**. Một bộ giải dùng số nguyên không giới hạn mà không mô hình hóa overflow có thể kết luận sai rằng nhánh ấy không thể tới. Khi cần phát hiện tràn, Java cung cấp các phép toán như `Math.addExact`, ném `ArithmeticException` thay vì âm thầm quay vòng.

### 8.2. Kiểu tham chiếu, `null` và tác dụng phụ

```java
static boolean hasValue(String s) {
    return s != null && !s.isEmpty();
}
```

Nếu `s == null`, toán tử `&&` đánh giá ngắn mạch: vế phải không được chạy, nên **đường gọi `s.isEmpty()` với `s == null` không khả thi**. Nhưng thay `&&` bằng `&` kiểu `boolean` khiến vế phải luôn được đánh giá và có thể ném `NullPointerException`.

Tương tự, đừng suy ra rằng hai lần gọi một phương thức sẽ trả cùng kết quả chỉ vì AST giống nhau:

```java
static void check(java.util.concurrent.atomic.AtomicInteger counter) {
    if (counter.getAndIncrement() == 0) {
        if (counter.getAndIncrement() == 1) {
            System.out.println("Hai lượt đọc nhận hai giá trị khác nhau");
        }
    }
}
```

Ở đây, mỗi lần `getAndIncrement()` đọc và thay đổi trạng thái. Phân tích phải xét **thứ tự đánh giá** và **tác dụng phụ**; không được đơn giản hóa hai lời gọi thành một biến bất biến. Với dữ liệu chia sẻ giữa nhiều luồng, còn phải xét mô hình bộ nhớ Java, đồng bộ và các giả định về can thiệp từ luồng khác.

## 9. Vòng lặp: một nút có thể tới trong CFG nhưng không tới ở mọi lượt

Vòng lặp tạo **cạnh quay lại (back edge)** trong CFG. Vì một khối có thể được xét sau 0, 1 hoặc nhiều lượt, để chứng minh nhánh bên trong vòng lặp không khả thi, ta thường cần **bất biến vòng lặp (loop invariant)**.

```java
static void scan(int[] values) {
    if (values == null) {
        throw new IllegalArgumentException("values must not be null");
    }

    for (int i = 0; i < values.length; i++) {
        if (i < 0) {
            System.out.println("Không thể chạy trong vòng này");
        }
        System.out.println(values[i]);
    }
}
```

Trước khi vào thân mỗi lượt `for`, điều kiện của vòng là `i < values.length`. Do `i` khởi tạo bằng `0`, mỗi lượt tăng `1`, và chiều dài mảng là số không âm không vượt quá `Integer.MAX_VALUE`, ta có thể chứng minh **`0 <= i < values.length`** mỗi khi vào thân vòng. Bởi vậy, nhánh `if (i < 0)` là không khả thi. Kết luận còn phụ thuộc việc `i` không bị thay đổi bất thường trong thân vòng; ở ví dụ trên, nó không bị sửa ngoài bước tăng của `for`.

Đồ thị cấu trúc vẫn có cạnh tới nhánh `if`, vì CFG cơ bản không tự ghi bất biến `i >= 0`:

```mermaid
flowchart TD
    A["i = 0"] --> B{"i < values.length?"}
    B -- "Sai" --> X["Ra khỏi vòng"]
    B -- "Đúng" --> C{"i < 0?"}
    C -- "Đúng" --> D["println: không thể chạy"]
    C -- "Sai" --> E["println values[i]"]
    D --> E
    E --> F["i++"]
    F --> B
```

### 9.1. Cẩn thận với đường thoát và vòng vô hạn

```java
static void maybeLoop(boolean stop) {
    while (!stop) {
        // Không thay đổi stop trong phương thức này.
    }
    System.out.println("Ra khỏi vòng");
}
```

Nếu `stop == false` khi vào phương thức và không có thay đổi trạng thái liên quan, vòng lặp không có đường thoát trong mô hình thực thi tuần tự này. Nhưng nếu `stop == true`, thân vòng không chạy và câu `println` được thực thi. Do đó **câu `println` vẫn tới được đối với một đầu vào hợp lệ**. Khi phân tích trạng thái toàn cục hoặc biến có thể bị luồng khác sửa, phải làm rõ các giả định trước khi loại bỏ cạnh ra khỏi vòng.

Một kết luận kiểu “đường này không khả thi **với điều kiện đầu vào X**” khác với “nút này không thể chạy **với mọi đầu vào hợp lệ**”. Công cụ có thể hỗ trợ *path pruning* theo từng ngữ cảnh hoặc cần biết hợp đồng đầu vào để đưa ra kết luận mạnh hơn.

### 9.2. Vì sao không thể duyệt hết mọi lượt lặp?

Khi `n` chưa biết:

```java
static int countDown(int n) {
    int steps = 0;
    while (n > 0) {
        n--;
        steps++;
    }
    return steps;
}
```

Số lượt lặp tùy `n`; thêm nhiều nhánh bên trong vòng sẽ làm tăng số đường thực thi. Công cụ thường tính **trạng thái tại điểm cố định** bằng phân tích dữ liệu hoặc **diễn giải trừu tượng** (ví dụ miền khoảng, tập dấu âm/không/dương). Những kỹ thuật như *widening* giúp bảo đảm thuật toán tiến tới trạng thái ổn định hữu hạn, đổi lại có thể làm mất độ chính xác và giữ cả những đường không thực sự xảy ra.

## 10. Ngoại lệ, `finally` và lời gọi phương thức thay đổi CFG

### 10.1. Không phải mọi cạnh đều là đường bình thường

```java
static int parseOrZero(String value) {
    try {
        return Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

Lời gọi `Integer.parseInt(value)` có thể trả về một số hoặc ném `NumberFormatException`. CFG đầy đủ cần có cả **cạnh bình thường** và **cạnh ngoại lệ** đến khối `catch`. Nếu phân tích chỉ giữ cạnh gọi thành công, nó có thể đánh giá sai đường đến `catch` là không thể tới.

Với `try/finally`, khối `finally` thường được thực hiện khi luồng rời khỏi `try` theo `return`, `throw` hoặc một chuyển điều khiển khác (trừ các trường hợp đặc biệt như kết thúc JVM đột ngột). Điều này làm CFG phức tạp hơn dạng `if/else` thông thường; một lệnh trong `finally` có thể chạy dù không xuất hiện trên đường đi bình thường trực tiếp từ câu lệnh trước đó.

### 10.2. Hợp đồng phương thức có thể cắt bớt đường đi

```java
import java.util.Objects;

static int lengthAfterCheck(String text) {
    Objects.requireNonNull(text, "text");
    return text.length();
}
```

Trên **đường tiếp tục bình thường** sau `Objects.requireNonNull`, `text` chắc chắn khác `null`; đường mà lời gọi `text.length()` nhận `text == null` là không khả thi. Nếu `text == null`, ngoại lệ đã được ném từ `requireNonNull` và đường bình thường không tiếp tục. Phân tích phải hiểu hoặc được cung cấp mô hình của `requireNonNull` để sử dụng hệ quả này.

Đối với phương thức thư viện không có mã nguồn, lời gọi ảo qua interface, hoặc code dùng reflection, công cụ có thể không biết chính xác giá trị trả về, trạng thái bị sửa hoặc loại ngoại lệ. Việc xấp xỉ thận trọng các lời gọi giúp tránh bỏ sót lỗi nhưng có thể **giữ những đường thực tế không khả thi** và sinh false positive.

### 10.3. Đừng suy luận sai từ một biến có thể bị sửa

```java
class Account {
    boolean active;

    void refresh() {
        // Có thể cập nhật active.
    }

    void process() {
        if (active) {
            refresh();
            if (!active) {
                System.out.println("Có thể xảy ra nếu refresh đổi active");
            }
        }
    }
}
```

Biểu thức `active` xuất hiện ở hai vị trí nhưng một phương thức ở giữa **có thể thay đổi trường**. Bỏ qua tác dụng phụ rồi kết luận `active && !active` là mâu thuẫn sẽ không đúng với cấu trúc chương trình này. Cần theo dõi **giá trị ở từng thời điểm**, quan hệ aliasing và những lời gọi có thể sửa trạng thái.

## 11. Các mức độ phân tích và cách loại bỏ đường không khả thi

Không phải công cụ nào cũng chứng minh tính khả thi theo cùng một cách. Có một phổ từ rẻ, thô đến đắt, chi tiết hơn:

| Phương pháp | Khả năng nổi bật | Giới hạn tiêu biểu |
| --- | --- | --- |
| **Duyệt CFG** | Phát hiện nút không có đường đồ thị từ entry. | Không loại được đường có các điều kiện mâu thuẫn nếu cạnh vẫn tồn tại. |
| **Lan truyền hằng (constant propagation)** | Biết biến chắc chắn mang một giá trị, loại nhánh do điều kiện hằng. | Hạn chế với quan hệ giữa biến và dữ liệu từ đầu vào. |
| **Phân tích khoảng (interval analysis)** | Duy trì giới hạn như `x ∈ [0, 10]`, loại `x < 0`. | Có thể mất quan hệ `x == y` hoặc tương quan giữa các biến. |
| **Miền quan hệ (relational abstract domain)** | Theo dõi một số ràng buộc nhiều biến, ví dụ `x < y`. | Tốn chi phí tính toán, độ chính xác phụ thuộc miền trừu tượng. |
| **Symbolic execution / path-sensitive analysis** | Tích lũy điều kiện từng nhánh, có thể gọi SAT/SMT để chứng minh UNSAT. | Bùng nổ số đường; khó với vòng lặp, heap, thư viện hoặc môi trường ngoài. |
| **Phân tích liên thủ tục** | Theo vết qua lời gọi, điều kiện trả về và tác dụng phụ. | Chi phí và độ chính xác phụ thuộc call graph, mô hình dependency. |

Ví dụ, một miền khoảng đủ để kết luận `x ∈ [20, 30]` thì nhánh `x < 10` không khả thi. Nhưng ở ví dụ `enabled && mode == 0` phía trên, có thể cần giữ **tương quan** giữa `enabled` và `mode` hoặc phân nhánh tượng trưng để loại bỏ tổ hợp `enabled = true, mode = 0`.

### 11.1. SAT/SMT có thể chứng minh gì?

Một bộ giải thỏa mãn nhận **công thức ràng buộc**; nếu trả `UNSAT` cho công thức mô hình hóa trung thực đường đi, đường đó không khả thi. Nếu trả `SAT`, bộ giải có thể trả một mô hình giá trị chứng minh **công thức** thỏa được. Tuy nhiên, việc mô hình ấy có tạo thành một lần chạy cụ thể còn phụ thuộc mô hình chương trình có đầy đủ không.

Những điểm có thể làm mô hình sai hoặc thiếu gồm:

- Dùng số nguyên toán học thay vì **bit-vector 32/64 bit** có overflow như Java.
- Bỏ qua **thứ tự đánh giá**, `&&`/`||` ngắn mạch hoặc tác dụng phụ.
- Không mô hình hóa **ngoại lệ**, `finally`, `null`, aliasing và thay đổi heap.
- Bỏ qua **lời gọi đa hình**, callback, reflection, luồng đồng thời hoặc dependency ngoài.
- Giả định đầu vào đã được validate dù chưa có hợp đồng hoặc bằng chứng tương ứng.

Khi công cụ không chứng minh được `UNSAT`, không thể kết luận ngay rằng đường đi **thực sự khả thi**. Đường đó có thể chỉ là **chưa loại trừ được** trong giới hạn của bộ phân tích.

### 11.2. Hệ quả đối với false positive và false negative

Giả sử công cụ cảnh báo một phép truy cập mảng hoặc gọi phương thức trên một đường trong CFG:

- Nếu đường đó thực sự không khả thi nhưng công cụ vẫn giữ, có thể phát sinh **false positive**.
- Nếu công cụ loại nhầm một đường khả thi do giả định sai, nó có thể **bỏ sót lỗi** (*false negative*).
- Nếu đường khả thi nhưng chỉ với một cấu hình/đầu vào hiếm, cảnh báo có thể vẫn đúng dù người học chưa tái hiện bằng các test thông thường.

Mục tiêu không phải loại càng nhiều đường càng tốt bằng mọi giá; một công cụ đáng tin cần chỉ rõ **giới hạn chứng minh** và những giả định của mô hình.

## 12. Tình huống bảo mật: đường dẫn đến SQL injection có thực sự tồn tại?

Phân tích theo dấu dữ liệu không tin cậy (*taint analysis*) thường gắn cảnh báo với một **đường đi từ nguồn (source) đến điểm nhạy cảm (sink)**. Nếu đường đi đó không khả thi, việc ghép các câu lệnh của nó thành một chuỗi cảnh báo có thể tạo false positive.

Xét ví dụ Java sau (viết để minh họa suy luận, **không phải mẫu truy vấn nên sử dụng trong ứng dụng thực tế**):

```java
import java.sql.SQLException;
import java.sql.Statement;

static void findUser(String userInput, int accessLevel, Statement statement)
        throws SQLException {
    if (accessLevel <= 0) {
        return;
    }

    // Chỉ có thể tới đây khi accessLevel > 0.
    if (accessLevel < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + userInput + "'");
    }
}
```

Giả sử `userInput` là dữ liệu không tin cậy. Ở CFG sơ bộ, vẫn có đường từ tham số `userInput` đến lệnh `statement.executeQuery(...)` qua nhánh `if` thứ hai. Một bộ dò đơn giản chỉ tìm sự kết hợp của **phép nối chuỗi SQL** và **lời gọi thực thi** có thể cảnh báo. Nhưng đường đó có PC:

```text
accessLevel > 0 && accessLevel < 0
```

Công thức là `UNSAT`: **trong chương trình hiện tại**, không có giá trị `int` của `accessLevel` để đi đến `executeQuery`. Đường báo nguy cơ injection tại lệnh đó là không khả thi và có thể bị phân loại là false positive nếu công cụ khẳng định lệnh ấy thực thi được.

Tuy nhiên, đoạn SQL ghép chuỗi trực tiếp vẫn là **mẫu dễ gây lỗi** nếu ai đó sửa điều kiện để nhánh hoạt động. Không nên dựa vào một điều kiện mâu thuẫn để bảo vệ truy vấn. Với phần code thật sự phải truy vấn, cách viết phù hợp là **tham số hóa**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeFindUser(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Trong ví dụ thứ hai, giá trị `userInput` được đưa vào qua `setString` thay vì ghép vào cấu trúc câu SQL. Quy tắc bảo mật có mô hình JDBC phù hợp có thể phân biệt trường hợp này với nối SQL động.

### 12.1. Phân tích theo đường đi và khả năng bảo mật

Khi xem cảnh báo từ nguồn đến sink, hãy hỏi:

1. Đã có **đường cạnh CFG** nối nguồn và sink chưa?
2. Các **điều kiện nhánh** dọc đường có đồng thời thỏa được không?
3. Biến có bị **gán lại**, thay đổi bởi lời gọi hoặc luồng khác trước khi dùng không?
4. Cấu trúc **`try/catch` và ngoại lệ** có tạo thêm đường tới sink không?
5. Có lời gọi **đa hình**, callback hoặc API thư viện nào làm thay đổi tập đích gọi không?
6. Những giả định về xác thực, phân quyền, làm sạch dữ liệu có được chứng minh bằng mã hoặc hợp đồng đáng tin cậy không?

Một nhánh phân quyền đã được xác định là **không thể tới** không thay thế cho cơ chế bảo mật đúng tại đường truy vấn thực sự khả thi. Ngược lại, chỉ vì công cụ tìm thấy cả source và sink trong một phương thức không có nghĩa dữ liệu có thể đi tới sink trên cùng một lần thực thi.

## 13. Quy trình thực hành đánh giá cảnh báo trên Java

Khi IDE, build hoặc CI đưa ra cảnh báo ở một dòng nghi là không thể chạy, hãy điều tra theo quy trình có thể lặp lại:

| Bước | Việc cần làm | Bằng chứng cần tìm |
| --- | --- | --- |
| 1. Xác định phạm vi | Đọc rule ID, thông điệp và vị trí được đánh dấu. | Công cụ nói về mã không tới được, dead store hay lỗi trên một đường? |
| 2. Vẽ đường điều khiển | Nhận diện `if`, `switch`, vòng lặp, `return`, `throw`, `catch`, `finally`. | CFG hoặc các nhánh trước dòng cảnh báo. |
| 3. Kiểm tra đường đồ thị | Có đường từ entry tới khối trong CFG không? | Nếu không, đây là trường hợp không tới được theo cấu trúc. |
| 4. Viết điều kiện đường | Kết hợp điều kiện **đúng/sai** trên toàn bộ chuỗi cạnh. | PC, giá trị biến và những lần gán lại. |
| 5. Xét đầy đủ ngữ nghĩa | Kiểm tra overflow, `null`, tác dụng phụ, ngoại lệ, đa hình, đồng thời. | Có khả năng nào làm PC thỏa được mà suy luận ban đầu bỏ qua? |
| 6. Xem điều kiện đầu vào | Ràng buộc nào đã được chứng minh trong chương trình? | Validation, annotation có mô hình, hợp đồng API, cấu hình khởi tạo. |
| 7. Ra quyết định | Sửa lỗi thực, xóa nhánh dư hoặc cung cấp bằng chứng cảnh báo sai. | Đường tái hiện khả thi hoặc chứng minh mọi đường đều UNSAT. |

Ví dụ, nếu công cụ báo *possible null dereference* tại `value.length()`:

```java
static int checkedLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Trên đường đến `value.length()`, nhánh `value == null` đã thoát khỏi phương thức. Do đó, phép dereference tại đây là an toàn theo điều kiện đường đi (giả sử biến tham số không bị gán lại trước phép đọc). Nếu công cụ vẫn cảnh báo, cần xem nó có **hiểu câu lệnh `return` và phép kiểm tra null** hay không. Cũng có thể cảnh báo thực sự chỉ sang một vị trí khác; hãy xác minh đầy đủ thông điệp trước khi suppress.

### 13.1. Phản ví dụ là bằng chứng; không tìm thấy phản ví dụ chưa phải chứng minh

Nếu nghi một đường khả thi, hãy thử tìm **đầu vào cụ thể** làm các điều kiện cùng đúng. Với đường `age >= 18 && age < 65`, đầu vào `30` là một *witness* dễ kiểm chứng. Nếu không tìm được sau vài test, không thể suy ra đường vô nghiệm: số trạng thái có thể rất lớn hoặc đầu vào cần điều kiện đặc biệt.

Để khẳng định một đường **không khả thi**, cần một lập luận chặt chẽ hơn, ví dụ điều kiện `x > 90 && x < 0` là mâu thuẫn trên mọi giá trị `int`, hoặc bộ giải trả `UNSAT` trên mô hình đúng của Java. Với các đường chịu ảnh hưởng I/O, concurrency và thư viện đóng, phải giới hạn phát biểu trong phạm vi các giả định đã biết.

### 13.2. Từ nhận diện false positive đến cấu hình IDE/build/CI

Khi xem một cảnh báo là false positive:

- Ghi lại **đường đi**, các nhánh và ràng buộc nào khiến đường đó không khả thi.
- Kiểm tra analyzer đang dùng **bản JDK**, classpath, annotation, model thư viện và cấu hình rule nào; thiếu thông tin có thể làm suy luận yếu đi.
- Ưu tiên làm rõ mã, bất biến hoặc hợp đồng đầu vào nếu chúng đang mơ hồ; chỉ suppress theo **quy tắc và phạm vi hẹp** khi có căn cứ.
- Với cảnh báo bảo mật, xem cả **call graph** và các nguồn/sink, vì phân tích liên thủ tục có thể tạo cạnh bảo thủ khi chưa biết lời gọi đa hình.
- Giữ cấu hình và phiên bản phân tích nhất quán giữa IDE, build và CI để kết quả có thể đối chiếu.

Trong thực tế, các công cụ như SonarJava, SpotBugs hoặc những bộ kiểm tra khác có tập rule, mô hình luồng điều khiển và chiến lược chứng minh khác nhau. Không nên mặc định rằng chúng đều chạy symbolic execution hoặc đều chứng minh khả năng không tới được ở cùng mức độ.

## 14. Tự kiểm tra bằng tình huống

Trước khi xem lời giải, hãy tự quyết định: **khối không tới được theo CFG**, **đường tồn tại nhưng không khả thi**, **dead store**, hay **đường thực sự khả thi**.

### Bài 1 — Mã sau `return`

```java
static int fixed() {
    return 42;
    // System.out.println("later");
}
```

Nếu bỏ comment ở dòng `println`, Java có biên dịch được không? Lý giải bằng cạnh điều khiển.

### Bài 2 — Điều kiện mâu thuẫn

```java
static void nested(int x) {
    if (x >= 10) {
        if (x < 5) {
            System.out.println("X");
        }
    }
}
```

CFG sơ bộ có đường đến `println` không? Đường đó khả thi không? Hãy viết PC.

### Bài 3 — Giá trị chết nhưng câu lệnh vẫn chạy

```java
static int overwritten() {
    int n = 10;
    n = 20;
    return n;
}
```

Phép gán nào có giá trị không được sử dụng? Có câu lệnh nào không tới được không?

### Bài 4 — Tràn số nguyên

```java
static boolean alwaysTrue(int x) {
    return x + 1 > x;
}
```

Hàm có luôn trả `true` không? Nêu đầu vào chứng minh đường trả `false` khả thi.

### Bài 5 — Quan hệ giữa nhánh và biến

```java
static void correlated(boolean flag) {
    int status = 1;
    if (flag) {
        status = 2;
    }
    if (flag && status == 1) {
        System.out.println("unexpected");
    }
}
```

Tại sao chỉ giữ riêng tập giá trị `{1,2}` của `status` và `{true,false}` của `flag` chưa đủ để loại đường đến `println`?

### Bài 6 — Đường qua lời gọi ném ngoại lệ

```java
static int parse(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

Có đường đi khả thi đến `catch` không? Nêu đầu vào ví dụ và giải thích vì sao CFG chỉ xét cạnh trả về bình thường sẽ thiếu thông tin.

### Bài 7 — Vòng lặp và bất biến

```java
static void loop(int[] data) {
    for (int i = 0; i < data.length; i++) {
        if (i < 0) {
            System.out.println("negative index");
        }
    }
}
```

Giả sử `data != null`, nhánh `i < 0` có khả thi không? `data == null` tạo ra vấn đề gì và nó có khiến nhánh `i < 0` khả thi không?

<details>
<summary>Đáp án và giải thích</summary>

1. `javac` báo *unreachable statement* nếu bỏ comment. `return` thoát khỏi phương thức ngay và không có cạnh điều khiển bình thường đến `println`.
2. CFG sơ bộ có đường qua hai cạnh đúng tới `println`, nhưng PC `x >= 10 && x < 5` là UNSAT. Đây là một **đường không khả thi**; nút in không thể thực thi theo ngữ nghĩa.
3. Phép gán `n = 10` được thực thi nhưng giá trị `10` bị ghi đè trước khi sử dụng; đây là **dead store**. Cả hai phép gán vẫn có đường từ entry.
4. Không luôn đúng. Với `x = Integer.MAX_VALUE`, phép cộng `int` tràn thành `Integer.MIN_VALUE`, nên biểu thức trả `false`. Đường đó khả thi theo ngữ nghĩa Java.
5. Nếu `flag` đúng thì `status == 2`; nếu `flag` sai thì vế trái `&&` sai. Bộ phân tích gộp từng biến độc lập có thể tưởng tượng tổ hợp `flag = true, status = 1` không xảy ra, nên cần giữ quan hệ hoặc phân tích nhạy đường đi.
6. Có. Ví dụ `input = "abc"` làm `Integer.parseInt` ném `NumberFormatException`, chuyển điều khiển sang `catch` và trả `-1`. CFG bỏ cạnh ngoại lệ sẽ bỏ sót đường hợp lệ.
7. Với `data != null`, trong thân mỗi lượt hợp lệ, `i >= 0`; nhánh `i < 0` không khả thi. Nếu `data == null`, việc đánh giá `data.length` ném `NullPointerException` trước khi vào thân vòng; nó không tạo đường đến nhánh `i < 0`.

</details>

## 15. Những điểm cần ghi nhớ

**Không có đường CFG đến một nút** là kết luận về **cấu trúc đồ thị**. **Có đường CFG nhưng điều kiện đường không thể thỏa** là kết luận về **tính khả thi**. Một nút không thể thực thi theo ngữ nghĩa khi **mọi đường có thể dẫn đến nó đều không khả thi**; trong khi một *dead store* có thể được chạy bình thường nhưng kết quả ghi không được dùng.

Để đọc đúng cảnh báo phân tích tĩnh Java, hãy lần lượt dựng CFG, lập điều kiện đường đi, xét ngữ nghĩa số nguyên và tham chiếu, theo dõi vòng lặp/ngoại lệ/lời gọi, rồi đánh giá bằng chứng SAT hoặc UNSAT. Công cụ càng hiểu các quan hệ giá trị thì càng có khả năng lọc false positive, nhưng mọi kết luận vẫn phụ thuộc phạm vi và giả định phân tích. Cách tiếp cận ấy là nền tảng để làm việc với cảnh báo trong IDE, build và CI một cách có căn cứ.


