# Giá trị ký hiệu thay cho một đầu vào cụ thể

> **Bối cảnh học tập:** Bài thuộc chương **Thực thi ký hiệu** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giải thích các nguyên lý phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời hướng dẫn đọc cảnh báo, kiểm tra false positive và áp dụng công cụ trong IDE, build, CI. Ở đây, ta tập trung vào ý tưởng cốt lõi của *symbolic execution*: **thay vì chọn ngay một đầu vào cụ thể, hãy biểu diễn đầu vào bằng ký hiệu và theo dõi điều kiện cần để từng đường thực thi xảy ra**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thực thi cụ thể** (*concrete execution*) và **thực thi ký hiệu** (*symbolic execution*).
2. Giải thích các khái niệm **giá trị ký hiệu**, **biểu thức ký hiệu**, **trạng thái ký hiệu**, **ràng buộc đường đi** (*path condition*) và **bộ giải SMT/SAT**.
3. Mô phỏng thủ công các nhánh của một phương thức Java, cập nhật biểu thức và điều kiện tại mỗi nhánh.
4. Hiểu cách yêu cầu bộ giải tìm một **đầu vào cụ thể** làm xuất hiện lỗi, hoặc xác định một đường đi **không khả thi**.
5. Nhận diện các giả định quan trọng về `int` Java, `null`, mảng, ngoại lệ và lời gọi thư viện khi diễn giải kết quả.
6. Giải thích **bùng nổ số đường đi**, giới hạn vòng lặp, symbolic vs concolic execution và quan hệ với abstract interpretation.
7. Đọc cảnh báo có đường đi trong IDE/build/CI theo bằng chứng thay vì mặc định mọi cảnh báo đều đúng hoặc sai.

## 1. Hai cách quan sát cùng một chương trình

Xét phương thức Java đơn giản:

```java
static int addFee(int amount) {
    int total = amount + 5;
    return total;
}
```

Với **thực thi cụ thể**, ta chọn một đầu vào:

```text
amount = 10
total  = 10 + 5 = 15
return 15
```

Ta biết chính xác kết quả của **lần chạy đó**, nhưng chưa trực tiếp biết kết quả với tất cả đầu vào khác.

Với **thực thi ký hiệu**, ta chưa gắn `amount` với một số cụ thể. Thay vào đó, đặt:

```text
amount = A              // A là giá trị ký hiệu đầu vào
total  = A + 5          // biểu thức ký hiệu
return A + 5
```

Kết quả là **một biểu thức phụ thuộc đầu vào**. Khi về sau biết `A = 10`, ta thay vào để được `15`. Khi `A = 20`, kết quả là `25`. Không cần chạy riêng từng giá trị để hình thành biểu thức trên.

**Điểm quan trọng:** Ký hiệu `A` không phải chuỗi Java hay biến runtime mới. Nó là một tên toán học trong mô hình của bộ phân tích, đại diện cho giá trị mà tham số `amount` có thể nhận. Trong Java, `amount` vẫn có kiểu `int`; ký hiệu `A` phải được hiểu với miền và ngữ nghĩa tương ứng, không tự động là một số nguyên toán học vô hạn.

### Ba lớp ý nghĩa cần phân biệt

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Giá trị cụ thể** | `amount = 10` | Mô tả một lần chạy với một đầu vào nhất định |
| **Giá trị ký hiệu** | `amount = A` | Đại diện đầu vào chưa chọn giá trị |
| **Biểu thức ký hiệu** | `total = A + 5` | Mô tả quan hệ giữa giá trị chương trình và đầu vào |

Mục đích không phải thay Java bằng một ngôn ngữ khác, mà là **diễn giải các câu lệnh Java bằng những biểu thức và ràng buộc** để suy luận về nhiều đầu vào cùng lúc.

## 2. Khi gặp nhánh, một biểu thức trở thành điều kiện đường đi

Thêm điều kiện:

```java
static int classify(int score) {
    int adjusted = score + 5;
    if (adjusted >= 10) {
        return 1;
    }
    return 0;
}
```

Gọi ký hiệu đầu vào là `S`. Sau phép gán:

```text
score    = S
adjusted = S + 5
```

Ở câu lệnh `if`, ta có hai hướng:

- **Nhánh đúng:** phải thỏa `S + 5 >= 10`.
- **Nhánh sai:** phải thỏa `S + 5 < 10`.

Ta gắn điều kiện của mỗi nhánh vào **ràng buộc đường đi** (*path condition*, ký hiệu `PC` hoặc `φ`).

Ví dụ dưới giả định **không xảy ra tràn số** và phép tính đang được mô tả theo số nguyên toán học:

```text
Path 1:
  PC = S + 5 >= 10
  return 1

Path 2:
  PC = S + 5 < 10
  return 0
```

Trong trường hợp này có thể rút gọn lần lượt thành `S >= 5` và `S < 5` nếu đã chứng minh phép cộng không tràn. Đối với Java `int` tổng quát, rút gọn như vậy **không luôn đúng**: chẳng hạn `S = Integer.MAX_VALUE` khiến `S + 5` tràn thành số âm. Một engine xử lý Java chính xác phải giữ ngữ nghĩa số nguyên 32 bit hoặc ràng buộc miền giá trị để loại overflow.

### Bốn thuật ngữ cốt lõi

- **Symbolic input:** giá trị chưa được chọn nhưng có miền kiểu, ví dụ `S` thuộc kiểu `int`.
- **Symbolic store/state:** ánh xạ biến chương trình tới giá trị/biểu thức ký hiệu, ví dụ `adjusted ↦ S + 5`.
- **Path condition:** phép hội các điều kiện phải đúng để chương trình đi theo đường hiện tại.
- **Path feasibility:** tồn tại ít nhất một đầu vào hợp lệ thỏa tất cả ràng buộc đường đi hay không.

Thực thi ký hiệu theo nhánh có thể được hình dung như việc **sao chép trạng thái tại điểm rẽ nhánh**, rồi thêm điều kiện đúng hoặc sai tương ứng vào từng bản sao.

## 3. Ví dụ trung tâm: tìm đầu vào khiến chương trình chia cho 0

Xét phương thức:

```java
static int calculate(int quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("negative quantity");
    }

    int divisor = quantity - 2;

    if (quantity <= 5) {
        return 100 / divisor;
    }

    return 0;
}
```

Khi xem mã bằng mắt, ta có thể nghi ngờ rằng `divisor == 0` gây `ArithmeticException`. Nhưng nghi ngờ chưa đủ: phải tìm được **một đường đi thỏa các điều kiện nhánh** và khiến phép chia nhận mẫu số bằng 0.

Đặt ký hiệu `Q` cho tham số `quantity` lúc bắt đầu. Trạng thái ban đầu:

```text
Store: quantity ↦ Q
PC:    true
Type:  Q là một giá trị Java int
```

### 3.1. Nhánh thứ nhất: `quantity < 0`

Khi đi qua `if (quantity < 0)`, engine xét hai nhánh.

**Nhánh A — điều kiện đúng:**

```text
PC_A = Q < 0
Kết quả: throw IllegalArgumentException
Ví dụ đầu vào: Q = -1
```

Đường này dừng bằng ngoại lệ chủ động theo hợp đồng. Nó không tới phép chia.

**Nhánh tiếp tục — điều kiện sai:**

```text
PC_1 = Q >= 0
Store: quantity ↦ Q
```

Đến phép gán `int divisor = quantity - 2;`, ta cập nhật trạng thái:

```text
Store:
  quantity ↦ Q
  divisor  ↦ Q - 2

PC: Q >= 0
```

### 3.2. Nhánh thứ hai: `quantity <= 5`

Từ `PC_1`, engine tiếp tục chia hai nhánh.

**Nhánh B — điều kiện đúng, có phép chia:**

```text
PC_B = (Q >= 0) AND (Q <= 5)

Store:
  quantity ↦ Q
  divisor  ↦ Q - 2

Expression at division:
  100 / (Q - 2)
```

Để phép chia số nguyên ném `ArithmeticException`, cần thêm **điều kiện lỗi**:

```text
Q - 2 == 0
```

Yêu cầu bộ giải kiểm tra:

\[
(Q \ge 0)\ \land\ (Q \le 5)\ \land\ (Q - 2 = 0)
\]

Một nghiệm đơn giản là **`Q = 2`**.

Thay vào code:

```text
quantity = 2
quantity < 0     → false
divisor = 2 - 2  → 0
quantity <= 5    → true
100 / 0          → ArithmeticException
```

Đây là **đầu vào tái hiện lỗi cụ thể**, không chỉ là một cảnh báo dựa trên tập giá trị xấp xỉ.

**Nhánh C — điều kiện sai, trả 0:**

```text
PC_C = (Q >= 0) AND (Q > 5)
Kết quả: return 0
Ví dụ đầu vào: Q = 6
```

Nhánh này không tới phép chia. Giá trị `divisor = Q - 2` vẫn được tính trước đó, nhưng với `Q > 5` trong miền `int` nó không gây lỗi ở phép trừ Java vì `Q - 2` nằm trong miền; và nó không được dùng để chia ở nhánh C.

### 3.3. Cây đường đi

```mermaid
flowchart TD
    E["Entry: quantity = Q; PC = true"] --> N{"Q < 0?"}
    N -->|"true"| A["PC: Q < 0; throw IllegalArgumentException"]
    N -->|"false"| D["PC: Q >= 0; divisor = Q - 2"]
    D --> M{"Q <= 5?"}
    M -->|"false"| C["PC: Q > 5; return 0"]
    M -->|"true"| B["PC: 0 <= Q <= 5; 100 / (Q-2)"]
    B --> Z{"Q - 2 == 0?"}
    Z -->|"true"| X["SAT: Q = 2; ArithmeticException"]
    Z -->|"false"| Y["Phép chia hoàn tất bình thường"]
```

Sơ đồ chỉ tách các đường cần cho ví dụ; khi phân tích chương trình tổng quát, các phép gọi và thao tác khác có thể tạo thêm cạnh ngoại lệ.

### 3.4. Bảng trạng thái ký hiệu

| Đường | Path condition | Biểu thức `divisor` | Kết quả |
| --- | --- | --- | --- |
| A | `Q < 0` | Chưa tạo | Ném `IllegalArgumentException` |
| B, lỗi | `0 <= Q <= 5` và `Q - 2 == 0` | `Q - 2` | Có nghiệm `Q=2`, ném `ArithmeticException` |
| B, bình thường | `0 <= Q <= 5` và `Q - 2 != 0` | `Q - 2` | Trả kết quả chia nguyên |
| C | `Q > 5` | `Q - 2` | Trả `0` |

**Độ chính xác ở ví dụ:** Trên đường B, `0 <= Q <= 5` nên phép trừ `Q - 2` không overflow với Java `int`. Vì vậy, điều kiện `Q - 2 = 0` có đúng cùng nghiệm `Q=2` dù mô hình bằng số nguyên toán học hay số nguyên 32 bit. Trong các biểu thức không có miền ràng buộc như thế, việc mô hình hóa `int` phải cẩn trọng hơn.

## 4. Bộ giải SMT/SAT giúp gì?

Khi đường đi trở nên nhiều điều kiện, việc giải tay không còn hiệu quả. Symbolic execution thường kết hợp với một **constraint solver**.

Một bộ giải trả lời câu hỏi dạng:

> Có tồn tại cách gán giá trị cho các ký hiệu đầu vào sao cho **tất cả ràng buộc** đều đúng không?

Các trạng thái kết quả cần phân biệt:

| Kết quả của solver | Ý nghĩa trong điều kiện mô hình được xây đúng |
| --- | --- |
| **SAT** (*satisfiable*) | Có một phép gán thỏa công thức đã đưa vào solver; có thể lấy model làm ứng viên đầu vào |
| **UNSAT** (*unsatisfiable*) | Không có phép gán nào thỏa toàn bộ công thức được xét |
| **UNKNOWN / timeout / lỗi mô hình hóa** | Chưa kết luận được; không nên tự xem là SAT hoặc UNSAT |

### 4.1. Model không tự động là lỗi đã được kiểm chứng

Khi solver tìm được `Q = 2`, ta vẫn nên **chạy hoặc kiểm tra lại** chương trình Java:

- Công thức ràng buộc có phản ánh đúng phép toán, kiểu và ngoại lệ của Java không?
- Có lời gọi thư viện nào đã được mô hình hóa quá đơn giản không?
- Điều kiện về cấu hình, thời gian, trạng thái database hoặc tệp có nằm ngoài mô hình không?
- Đường đi có phụ thuộc đối tượng, heap hoặc thread khác không?

Trong ví dụ `calculate`, model `Q=2` dễ tái hiện và không cần điều kiện môi trường đặc biệt. Nhưng ở hệ thống thực tế, solver có thể chỉ chứng minh **SAT của mô hình**, chưa chắc có một trace thực thi tương ứng nếu mô hình thiếu ràng buộc hoặc dùng xấp xỉ.

### 4.2. SMT khác gì SAT?

**SAT** giải tính thỏa của công thức logic mệnh đề. **SMT** (*Satisfiability Modulo Theories*) mở rộng với các lý thuyết như bit-vector, số học nguyên, mảng hoặc hàm không diễn giải. Với Java, lý thuyết **bit-vector 32 bit** thường hữu ích để mô tả các phép toán `int` có overflow.

Chẳng hạn, ràng buộc của bài toán trung tâm có thể được hiểu là:

```text
Java int Q (32-bit)
Q >= 0
Q <= 5
Q - 2 == 0
```

Không cần viết tệp SMT-LIB để hiểu ý tưởng. Cốt lõi là **truyền điều kiện nhánh thành công thức**, sau đó nhờ solver chứng minh tính có thể thỏa và tìm giá trị cụ thể.

## 5. Một đường đi trông nguy hiểm nhưng thực ra không khả thi

Không phải cứ thấy phép chia có mẫu số là đầu vào `0` đều có thể tới được phép chia.

```java
static int impossiblePath(int value) {
    if (value > 0) {
        if (value <= 0) {
            return 10 / value;
        }
    }
    return 0;
}
```

Gọi đầu vào là `V`. Đường tới phép chia yêu cầu đồng thời:

```text
PC = (V > 0) AND (V <= 0)
```

Đây là mâu thuẫn. Bộ giải trả **UNSAT**, nên đường thực thi đi qua câu `return 10 / value;` không khả thi. Trong ví dụ đơn giản này, lỗi còn có thể được công cụ nhận ra bằng suy luận điều kiện mà không cần solver tổng quát.

### So sánh hai loại kết luận

- Với `calculate(2)`: tồn tại model thỏa điều kiện nhánh và điều kiện lỗi → **đường lỗi khả thi**.
- Với `impossiblePath`: điều kiện tới dòng nguy hiểm không thể cùng đúng → **đường đó không khả thi**.

Đây là lý do **path condition quan trọng hơn việc chỉ nhìn cú pháp của câu lệnh**. Một checker chỉ kiểm tra mẫu “có phép chia cho biến” mà không xét nhánh dễ sinh cảnh báo dư.

### 5.1. Mất tương quan cũng tạo đường đi giả

Xét mã:

```java
static int guardedLength(boolean enabled) {
    String label = null;

    if (enabled) {
        label = "ready";
    }

    if (enabled) {
        return label.length();
    }

    return 0;
}
```

Theo đường thực, khi `enabled == true` thì `label` đã là `"ready"`; khi `enabled == false`, lời gọi `label.length()` không chạy.

Một phân tích không giữ quan hệ giữa `enabled` và `label` có thể hợp nhất thành “`enabled` chưa rõ, `label` có thể `null`” và báo khả năng `NullPointerException` ở dòng `length()`. Thực thi ký hiệu giữ riêng các ràng buộc đường đi có thể loại trường hợp này nếu mô hình đầy đủ.

Tuy nhiên, symbolic execution không **mặc định** luôn loại được mọi cảnh báo dư: khi phải gộp trạng thái, giới hạn đường đi hoặc tóm tắt lời gọi, công cụ cũng có thể mất thông tin.

## 6. Trạng thái ký hiệu gồm nhiều hơn biểu thức của biến số

Ở những ví dụ đầu, ta theo dõi `int` và các phép tính. Chương trình Java thật còn có tham chiếu, mảng, heap, exception và lời gọi phương thức.

Có thể mô tả một trạng thái ký hiệu bằng bộ ba:

\[
(\ell,\ \sigma,\ \varphi)
\]

trong đó:

- `ℓ`: vị trí hiện tại trong mã hoặc bytecode;
- `σ`: ánh xạ biến và trạng thái bộ nhớ tới biểu thức/đối tượng ký hiệu;
- `φ`: ràng buộc đường đi.

Một engine có thể lưu thêm stack, heap, call stack, trạng thái tài nguyên hoặc thông tin môi trường. Cách biểu diễn phụ thuộc công cụ.

### 6.1. Gán lại biến làm thay đổi biểu thức ký hiệu

```java
static int incrementTwice(int input) {
    int result = input;
    result = result + 1;
    result = result * 2;
    return result;
}
```

Nếu đầu vào là `I`:

```text
Ban đầu:
  input  ↦ I

Sau result = input:
  result ↦ I

Sau result = result + 1:
  result ↦ I + 1

Sau result = result * 2:
  result ↦ (I + 1) * 2
```

Nếu công cụ dùng biểu diễn **SSA (Static Single Assignment)** hoặc đánh số phiên bản, có thể ghi:

```text
result_0 = I
result_1 = result_0 + 1
result_2 = result_1 * 2
```

Đánh số phiên bản giúp phân biệt các lần gán, không phải tạo thêm biến runtime. Cần lưu ý nếu đầu vào là Java `int`, các phép cộng và nhân phải giữ ngữ nghĩa tràn số nếu muốn chứng minh thuộc tính đúng với mọi đầu vào.

### 6.2. Với tham chiếu, phải xét `null` và heap

```java
static int firstLength(String[] entries) {
    if (entries == null || entries.length == 0) {
        return 0;
    }
    return entries[0].length();
}
```

Điều kiện đầu tiên bảo vệ:

- Trường hợp `entries == null`;
- Trường hợp mảng khác `null` nhưng rỗng.

Nhưng `entries[0]` **vẫn có thể `null`**. Một đầu vào tái hiện:

```java
firstLength(new String[] { null }); // NullPointerException
```

Engine muốn tìm đường lỗi cần mô hình hóa:

```text
entries != null
entries.length > 0
entries[0] == null
```

Không phải chỉ thêm một điều kiện trên số nguyên: `entries` là tham chiếu tới mảng, và `entries[0]` là giá trị tham chiếu của phần tử. Bộ phân tích phải biểu diễn phù hợp quan hệ giữa **mảng, độ dài, phần tử và nullability**.

### 6.3. Aliasing làm bài toán khó hơn

Hai tham chiếu có thể trỏ cùng một đối tượng:

```java
static void updateBoth(int[] left, int[] right) {
    if (left == right && left != null && left.length > 0) {
        left[0] = 7;
        System.out.println(right[0]); // 7 vì hai tham chiếu cùng mảng
    }
}
```

Nếu công cụ mô hình hóa `left` và `right` như hai vùng nhớ độc lập, nó có thể kết luận sai về `right[0]`. Phân tích ký hiệu của chương trình hướng đối tượng cần theo dõi **alias relation** và tác dụng phụ trên heap hoặc dùng các xấp xỉ bao phủ đủ khả năng alias.

### 6.4. Ngoại lệ tạo thêm đường đi

```java
static int divideOrDefault(int divisor) {
    try {
        return 10 / divisor;
    } catch (ArithmeticException error) {
        return -1;
    }
}
```

Có đường `divisor == 0` dẫn tới `ArithmeticException`, nhưng ngoại lệ này được `catch` xử lý, và phương thức trả `-1`.

Nếu quy tắc phân tích hỏi **“có phép chia cho 0 được thực hiện không?”**, câu trả lời là có. Nếu hỏi **“có ngoại lệ không được xử lý thoát khỏi phương thức theo đường này không?”**, câu trả lời là không. Cùng một path condition có thể hỗ trợ các kết luận khác nhau tùy **thuộc tính cần kiểm tra**.

## 7. Ngữ nghĩa Java: mô hình sai có thể tạo kết luận sai

Một biểu thức ký hiệu không thể được giải thích chỉ theo đại số phổ thông nếu nó biểu diễn Java source hoặc JVM bytecode.

### 7.1. Tràn `int`

```java
static boolean hasWrapped(int number) {
    return number + 1 < number;
}
```

Trong số nguyên toán học vô hạn, `N + 1 < N` luôn sai. Nhưng với `int` Java 32 bit:

```java
hasWrapped(Integer.MAX_VALUE); // true
```

Vì `Integer.MAX_VALUE + 1` tràn thành `Integer.MIN_VALUE`. Nếu engine mô hình hóa `int` như số nguyên không giới hạn rồi kết luận nhánh `true` không thể xảy ra, đó là kết luận sai đối với Java.

Một bộ giải SMT có bit-vector 32 bit có thể biểu diễn đúng thao tác này. Một công cụ khác có thể dùng miền số nguyên có kèm cảnh báo overflow hoặc giới hạn đầu vào trước khi đơn giản hóa đại số.

### 7.2. Chia nguyên và chuyển kiểu

```java
static boolean isTwo(int a, int b) {
    return a / b == 2;
}
```

Điều kiện `a / b == 2` cần được hiểu theo **chia nguyên Java** khi `b != 0`, bao gồm quy tắc làm tròn về phía 0. Với `a=5, b=2`, kết quả là `2`. Với `a=-5, b=2`, kết quả là `-2`.

Đường `b == 0` ném ngoại lệ, không có một giá trị thương số bình thường để đưa vào điều kiện so sánh. Nếu engine sử dụng phép chia số thực hoặc coi chia cho 0 như một giá trị tùy ý mà không mô hình hóa ngoại lệ, kết quả có thể bị sai.

### 7.3. Biểu thức ngắn mạch

```java
static boolean check(String value) {
    return value != null && value.length() > 3;
}
```

Vế phải chỉ được đánh giá khi `value != null`. Vì vậy, `value.length()` không được thực thi với `value == null` trên các đường hợp lệ của phương thức.

Ngược lại:

```java
static boolean wrongOrder(String value) {
    return value.length() > 3 && value != null;
}
```

Phép dereference xảy ra **trước** lần kiểm tra `null` ở vế phải; `wrongOrder(null)` ném `NullPointerException`. Symbolic execution phải tôn trọng **thứ tự đánh giá** và phép toán short-circuit của Java.

### 7.4. Lời gọi thư viện và môi trường

Không phải mọi phương thức có thể dễ dàng chuyển thành công thức:

```java
String data = remoteClient.read();
if (data.length() > 10) {
    // ...
}
```

`remoteClient.read()` có thể gọi mạng, truy cập trạng thái ngoài tiến trình hoặc ném ngoại lệ. Nếu công cụ không có mô hình, nó có thể coi kết quả là ký hiệu mới, giả định phương thức chỉ có một số hành vi, hoặc dừng phân tích đường đó.

Kết luận về tính khả thi phụ thuộc **mô hình API**. Một nghiệm solver không phải bằng chứng rằng hệ thống remote thực sự có thể trả đúng giá trị đó trong cấu hình đang xét.

## 8. Vì sao số đường đi có thể bùng nổ?

Mỗi nhánh độc lập có thể làm số đường đi tăng. Với `n` điều kiện boolean độc lập, số tổ hợp nhánh có thể lên tới **`2^n`**.

Ví dụ khái niệm:

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Ba nhánh có thể tạo 8 tổ hợp, từ `a=b=c=false` tới `a=b=c=true`. Với 20 nhánh độc lập, giới hạn lý thuyết của số tổ hợp là `2^20 = 1_048_576`. Không phải đường nào cũng khả thi; solver có thể loại nhánh mâu thuẫn, nhưng số lượng vẫn lớn.

Vòng lặp còn khó hơn vì số lần lặp phụ thuộc đầu vào:

```java
static int sum(int limit) {
    int total = 0;
    for (int i = 0; i < limit; i++) {
        total += i;
    }
    return total;
}
```

Nếu `limit` là đầu vào ký hiệu, công cụ có thể xem các trường hợp lặp 0 lần, 1 lần, 2 lần và tiếp tục. Không thể mặc định mọi vòng lặp có số vòng hữu hạn nhỏ trong mô hình.

### Các phương pháp kiểm soát chi phí

| Cách tiếp cận | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Giới hạn độ sâu/số vòng (bounding)** | Chỉ duyệt đến số nhánh hoặc lần lặp đã định | Có thể bỏ sót lỗi ở đường sâu hơn |
| **Pruning bằng solver** | Loại nhánh có điều kiện `UNSAT` | Tốn thời gian giải nhưng giảm đường giả |
| **Path merging / state merging** | Gộp các trạng thái tương tự | Giảm số đường riêng, có thể tăng độ phức tạp biểu thức hoặc giảm độ chính xác |
| **Function summary** | Thay lời gọi bằng bản tóm tắt tác động | Phụ thuộc độ chính xác và tính đầy đủ của summary |
| **Search heuristics** | Ưu tiên đường mới/đường nguy hiểm | Không đảm bảo bao phủ toàn bộ |
| **Concolic / test-guided exploration** | Dùng giá trị chạy cụ thể để hướng khám phá đường | Phụ thuộc seed và ngân sách thực thi |
| **Kết hợp với abstract interpretation** | Dùng thông tin trừu tượng để loại/thu gọn đường | Giới hạn bởi miền trừu tượng và cách kết hợp |

**Hệ quả:** Một công cụ không tìm ra đầu vào gây lỗi sau 30 giây hoặc sau 1.000 đường đi không có nghĩa đã chứng minh chương trình an toàn. Cần phân biệt “`UNSAT` với công thức đã mô hình hóa” và “chưa tìm được SAT trong phạm vi tìm kiếm”.

## 9. Symbolic execution, concolic execution và abstract interpretation

Ba khái niệm có liên quan nhưng không đồng nhất.

| Phương pháp | Ý tưởng cơ bản | Kết quả hữu ích | Giới hạn thường gặp |
| --- | --- | --- | --- |
| **Concrete execution** | Chạy với đầu vào đã biết | Quan sát kết quả, stack trace, lỗi tái hiện | Chỉ bao phủ những đầu vào đã thử |
| **Symbolic execution** | Thay một số đầu vào bằng ký hiệu, tích lũy điều kiện đường đi | Công thức điều kiện, chứng cứ khả thi, ứng viên đầu vào lỗi | Bùng nổ đường đi, solver và mô hình heap/library |
| **Concolic execution** | Kết hợp chạy cụ thể với theo dõi ký hiệu của cùng đường | Sinh test mới bằng cách đảo một điều kiện nhánh | Phụ thuộc seed, độ sâu, khả năng điều khiển môi trường |
| **Abstract interpretation** | Biểu diễn nhiều trạng thái bằng miền trừu tượng, lan truyền thông tin bảo thủ | Suy luận an toàn, nullability, khoảng giá trị, invariant | Có thể dư trạng thái và tạo false positive |

**Không nên áp đặt ranh giới tuyệt đối:** Một symbolic executor có thể dùng trạng thái trừu tượng và merging; abstract interpretation có thể nhạy theo đường đi; symbolic execution có thể dùng solver và một số xấp xỉ. Bảng mô tả **trực giác về mô hình làm việc chủ đạo**.

### 9.1. Concolic: từ một đầu vào đến đầu vào mới

Giả sử:

```java
static String verdict(int n) {
    if (n < 0) {
        return "invalid";
    }
    if (n == 2) {
        return "special";
    }
    return "normal";
}
```

Một lần chạy cụ thể với `n=3` đi theo:

```text
n < 0  → false
n == 2 → false
return "normal"
```

Trong khi chạy, engine concolic có thể ghi ràng buộc:

```text
N >= 0 AND N != 2
```

Để khám phá một nhánh khác, nó có thể giữ phần điều kiện trước và **đảo** điều kiện tiếp theo:

```text
N >= 0 AND N == 2
```

Solver tìm `N=2`; lần chạy sau có thể đi vào nhánh `"special"`. Để vào nhánh `"invalid"`, đảo điều kiện đầu thành `N < 0` và có thể chọn `N=-1`.

Đây là cách tạo đầu vào thử nghiệm dựa trên điều kiện, thay vì chỉ sinh dữ liệu ngẫu nhiên.

## 10. False positive, false negative và độ tin cậy của kết quả

Trong phân tích tĩnh, điều quan trọng không chỉ là **có cảnh báo hay không**, mà còn là **đường đi nào được khẳng định và bằng chứng nào hỗ trợ**.

### 10.1. Cảnh báo có chứng cứ tái hiện

Ở `calculate`, câu lệnh `100 / divisor` có nghiệm `quantity=2` và phép tính Java thật sự chia cho 0. Nếu input được phép là 2, đây là cảnh báo có đường đi cụ thể, dễ kiểm tra.

Một test JUnit 5 minh họa khi `calculate` nằm trong cùng lớp test hoặc được gọi qua tên lớp phù hợp:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void quantityTwoCausesArithmeticException() {
        assertThrows(ArithmeticException.class, () -> calculate(2));
    }

    private static int calculate(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
        int divisor = quantity - 2;
        if (quantity <= 5) {
            return 100 / divisor;
        }
        return 0;
    }
}
```

Test này **xác nhận lỗi hiện có** chứ chưa phải bản sửa. Sau khi sửa, cần đổi test thành kiểm tra hành vi mong muốn theo hợp đồng. Ví dụ có thể chủ động từ chối `quantity=2` bằng `IllegalArgumentException`, hoặc thiết kế lại công thức để không chia cho 0 nếu đầu vào đó hợp lệ về nghiệp vụ.

### 10.2. False positive do mô hình dư

Nếu một symbolic executor đối xử với một hàm kiểm tra đầu vào như một kết quả boolean tùy ý mà không biết hợp đồng của hàm, nó có thể cho phép đường đi không thể xuất hiện trong thực tế.

Ví dụ, mô hình công cụ có thể coi `service.isValidated()` lúc đúng lúc sai độc lập với trạng thái mà `service.validate()` vừa tạo. Khi ấy, một cảnh báo phát sinh từ đường giả có thể là false positive.

Để kết luận như vậy, cần **chứng minh tiền điều kiện/hợp đồng** và tính khả thi của đường đi, không chỉ tuyên bố rằng hệ thống “luôn gọi validate”.

### 10.3. False negative do giới hạn khám phá

Một engine có thể:

- Không phân tích đường sau một số vòng lặp;
- Bỏ qua lời gọi thư viện không có mô hình;
- Không theo dõi mọi alias;
- Dừng khi solver timeout;
- Ưu tiên một số đường mà bỏ những đường khác.

Do vậy, không có cảnh báo **không đồng nghĩa** công cụ đã chứng minh mọi hành vi an toàn. Cần đọc phạm vi, ngân sách, điều kiện mô hình hóa và kết quả phân tích bị bỏ dở.

### 10.4. SAT, UNSAT và “không biết” phải được dùng đúng

- `SAT` + model hợp lệ + tái hiện đúng ngữ nghĩa → bằng chứng mạnh cho lỗi.
- `UNSAT` đối với **đường và mô hình đã được diễn giải đúng** → đường đó không khả thi trong phạm vi mô hình.
- Solver trả `UNKNOWN` hoặc công cụ bỏ qua đường → **chưa có kết luận**.
- Mô hình dùng xấp xỉ rộng khiến `SAT` với trạng thái giả → có thể tạo false positive.
- Mô hình thiếu hành vi thực khiến `UNSAT` sai đối với chương trình thực → có thể dẫn tới false negative và kết luận an toàn không hợp lệ.

Không thể biến một kết quả solver thành bảo đảm về toàn bộ hệ thống nếu không nêu rõ phạm vi và giả định.

## 11. Đọc một trace symbolic execution trong IDE/build/CI

Một báo cáo minh họa:

```text
Rule: POSSIBLE_ARITHMETIC_EXCEPTION
Method: calculate(int quantity)
Sink: 100 / divisor
Symbolic input: Q

Path:
  quantity < 0       : false
  quantity <= 5      : true
  divisor = Q - 2
  divisor == 0       : true

Constraints:
  Q >= 0
  Q <= 5
  Q - 2 == 0

Solver: SAT
Model: Q = 2
Consequence: ArithmeticException (integer division by zero)
```

Đây là **định dạng giả định**, không phải output chuẩn của một công cụ cụ thể.

Khi tiếp nhận báo cáo như vậy:

1. **Đọc sink:** Điểm thực sự nguy hiểm là phép toán, lời gọi API hay quyền truy cập nào?
2. **Kiểm tra nguồn ký hiệu:** Input có thuộc API công khai không, có ràng buộc nghiệp vụ nào không được mô hình hóa không?
3. **Đọc thứ tự nhánh:** Mỗi điều kiện true/false được đi theo thứ tự Java hay chưa?
4. **Kiểm tra kiểu:** `int`, `long`, wrapper, `String`, mảng và tham chiếu có được mô hình đúng không?
5. **Đối chiếu model:** Dùng input cụ thể được đề xuất để tái hiện; kiểm tra các giá trị ở từng bước.
6. **Xem đường ngoại lệ:** Lỗi có bị `catch` xử lý, có `finally` thay đổi kết quả hay không?
7. **Đánh giá tác động:** Exception có làm gián đoạn yêu cầu, làm lộ thông tin hoặc phá vỡ hợp đồng không?
8. **Sửa và kiểm thử:** Thêm điều kiện hoặc đổi logic đúng nghiệp vụ, đưa regression test vào CI.
9. **Nếu không tái hiện:** Kiểm tra mô hình thư viện, điều kiện môi trường, trạng thái heap và giới hạn solver; không đóng cảnh báo tùy tiện.

### Ví dụ hướng sửa có chủ đích

Nếu hợp đồng xác nhận `quantity == 2` là **không hợp lệ**, có thể bổ sung guard:

```java
static int calculateChecked(int quantity) {
    if (quantity < 0 || quantity == 2) {
        throw new IllegalArgumentException("unsupported quantity");
    }

    int divisor = quantity - 2;

    if (quantity <= 5) {
        return 100 / divisor;
    }

    return 0;
}
```

Ở đường tới phép chia, ta có:

```text
quantity >= 0
quantity != 2
quantity <= 5
do đó divisor = quantity - 2 != 0
```

Đây là một ví dụ về cách **ràng buộc trước điểm dùng** làm điều kiện lỗi `UNSAT`. Tuy nhiên, việc loại `quantity=2` có đúng nghiệp vụ hay không cần xác nhận. Nếu `2` là giá trị hợp lệ, phải sửa công thức hoặc thiết kế API theo quy tắc sản phẩm thay vì chặn đầu vào tùy tiện.

## 12. Những sai lầm thường gặp

| Nhận định dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “Giá trị ký hiệu là một đầu vào ngẫu nhiên.” | Ký hiệu đại diện cho **nhiều giá trị có thể**; không cần chọn ngẫu nhiên ngay. |
| “Một symbolic path chắc chắn là đường chạy thật.” | Chỉ khi **path condition khả thi** và mô hình phản ánh đúng chương trình. |
| “`SAT` luôn có nghĩa đã có bug.” | SAT cho thấy công thức có nghiệm; cần xem property, điều kiện môi trường và tái hiện. |
| “`UNSAT` nghĩa chương trình không có bug.” | UNSAT thường chỉ áp dụng cho **một công thức/đường/thuộc tính** đã xét. |
| “Dùng số nguyên toán học cho `int` Java luôn đúng.” | Java `int` có overflow, chia nguyên và ngoại lệ riêng. |
| “Đã kiểm tra mảng khác null thì phần tử chắc chắn khác null.” | Mảng có thể chứa phần tử `null` dù bản thân mảng hợp lệ. |
| “Có `catch` thì không còn đường ngoại lệ.” | Ngoại lệ vẫn phát sinh và đi tới handler; cần phân biệt được xử lý và thoát khỏi hàm. |
| “Không có cảnh báo nghĩa là mọi nhánh đã được kiểm tra.” | Path explosion, timeout và mô hình thiếu có thể làm công cụ bỏ sót. |
| “Symbolic execution luôn chính xác hơn mọi abstract interpreter.” | Độ chính xác phụ thuộc miền, mô hình, path merging, solver và ngân sách phân tích. |

## 13. Bài tập thực hành

### Bài 1 — Thay giá trị cụ thể bằng ký hiệu

Với:

```java
static int transform(int input) {
    int a = input + 3;
    int b = a * 2;
    return b;
}
```

Gọi đầu vào là `I`. Hãy viết biểu thức ký hiệu của `a`, `b` và kết quả trả về; tính kết quả nếu `I=4`. Trong trường hợp nào phép rút gọn đại số cần xét overflow của `int`?

### Bài 2 — Tính ràng buộc đường đi

```java
static int select(int n) {
    if (n < 0) {
        return -1;
    }
    if (n > 10) {
        return 1;
    }
    return 0;
}
```

Hãy viết path condition của ba đường trả về. Tìm một đầu vào cụ thể cho từng đường.

### Bài 3 — Tìm nghiệm cho lỗi chia cho 0

```java
static int divide(int input) {
    if (input >= 1 && input <= 4) {
        int denominator = input - 3;
        return 20 / denominator;
    }
    return 0;
}
```

Tạo công thức gồm điều kiện nhánh và điều kiện lỗi, sau đó tìm model gây `ArithmeticException`.

### Bài 4 — Phân biệt SAT và UNSAT

```java
static int impossible(int n) {
    if (n > 10) {
        if (n < 5) {
            return 10 / (n - 3);
        }
    }
    return 0;
}
```

Đường đến phép chia có khả thi không? Trình bày ràng buộc và giải thích.

### Bài 5 — Phân tích mảng

```java
static int nameSize(String[] names) {
    if (names == null || names.length == 0) {
        return 0;
    }
    return names[0].length();
}
```

Hãy mô tả ràng buộc của đường gây `NullPointerException` và tạo một đầu vào Java tái hiện lỗi.

### Bài 6 — Số nguyên Java

```java
static boolean surprising(int n) {
    return n + 1 < n;
}
```

Nếu engine dùng số nguyên toán học vô hạn thì có tìm được nhánh `true` không? Với Java `int`, hãy nêu đầu vào nào khiến nhánh đó đúng và giải thích.

### Bài 7 — Đánh giá một báo cáo

Một công cụ báo `SAT` cho một đường lỗi nhưng không đưa ra model cụ thể, và đường đó chứa lời gọi đến dịch vụ ngoài không có mô hình chính thức. Có thể kết luận lỗi thực tế chắc chắn xảy ra không? Hãy liệt kê ba việc cần kiểm tra trước khi sửa hoặc suppress.

### Gợi ý đáp án

- **Bài 1:** `a=I+3`, `b=(I+3)*2`, return `(I+3)*2`; với `I=4` cho `14`. Nếu rút gọn hoặc dùng solver cho mọi `int`, phải giữ ngữ nghĩa tràn số 32 bit.
- **Bài 2:** Trả `-1`: `N<0` (ví dụ `-2`). Trả `1`: `N>=0 AND N>10` (ví dụ `11`). Trả `0`: `N>=0 AND N<=10` (ví dụ `5`).
- **Bài 3:** `1<=I<=4 AND I-3=0`, model `I=3`. Khi đó mẫu số bằng 0 và `20/0` ném `ArithmeticException`.
- **Bài 4:** `N>10 AND N<5` mâu thuẫn nên `UNSAT`. Không có đường thực tới phép chia trên nhánh đó.
- **Bài 5:** `names!=null AND names.length>0 AND names[0]==null`. Đầu vào `new String[] { null }`.
- **Bài 6:** Với số nguyên toán học, `N+1<N` không thể đúng. Với `int`, `n=Integer.MAX_VALUE` làm `n+1` tràn thành `Integer.MIN_VALUE`, nên biểu thức đúng.
- **Bài 7:** Chưa đủ. Cần (1) kiểm tra công thức có đúng ngữ nghĩa Java và các tiền điều kiện không, (2) xem mô hình dịch vụ ngoài có cho phép trạng thái/kết quả đó không, (3) tìm đầu vào, trạng thái môi trường hoặc trace tái hiện; đồng thời kiểm tra timeout/độ tin cậy của kết quả.

## 14. Tổng kết kiến thức

- Thực thi cụ thể chọn một đầu vào và quan sát kết quả; **thực thi ký hiệu** giữ đầu vào như `X` và tính các biểu thức phụ thuộc `X`.
- Mỗi nhánh bổ sung một điều kiện vào **path condition**; một đường đi chỉ khả thi nếu các ràng buộc của nó đồng thời thỏa.
- Với ví dụ `calculate`, đường tới phép chia mang điều kiện `0<=Q<=5`, còn lỗi cần `Q-2=0`. Solver tìm được **`Q=2`**, cung cấp đầu vào tái hiện `ArithmeticException`.
- **SAT** nghĩa công thức có model, **UNSAT** nghĩa không có model trong mô hình được xét, **UNKNOWN** nghĩa chưa đủ kết luận. Một model vẫn cần kiểm tra với ngữ nghĩa và môi trường thực.
- Với Java, kết quả phụ thuộc cách mô hình hóa **overflow, short-circuit, tham chiếu, heap, mảng, ngoại lệ, method call và thư viện**.
- Symbolic execution có thể tìm witness và loại các đường mâu thuẫn, nhưng chịu **bùng nổ số đường đi** và các giới hạn tài nguyên; không tìm thấy lỗi không đồng nghĩa chứng minh an toàn toàn cục.
- Khi đọc cảnh báo từ IDE/build/CI, hãy xem **nguồn ký hiệu, điều kiện nhánh, điều kiện lỗi, model solver và khả năng tái hiện** trước khi quyết định sửa hoặc đánh dấu false positive.

**Thuật ngữ:** symbolic value, symbolic expression, symbolic state, symbolic store, path condition, path feasibility, constraint solving, SAT, UNSAT, SMT, model, witness, concolic execution, symbolic execution, path explosion, aliasing, bit-vector, false positive, false negative.

**Gợi ý đọc thêm:** Các khái niệm kinh điển về symbolic execution của James C. King (1976), về dynamic symbolic execution/concolic testing, và quy tắc kiểu/biểu thức Java trong *Java Language Specification*. Bài này minh họa nguyên lý chung, không khẳng định một công cụ Java cụ thể sử dụng đầy đủ mọi kỹ thuật hoặc có bảo đảm bao phủ toàn bộ đường đi.
