# Trạng thái chương trình và ngữ nghĩa của phép gán

## 1. Tại sao phải mô hình hóa trạng thái trước khi phân tích lỗi?

Xét hai đoạn mã Java:

```java
int count = 3;
int copy = count;
count = 8;
System.out.println(copy); // 3
```

```java
int[] counts = {3};
int[] alias = counts;
counts[0] = 8;
System.out.println(alias[0]); // 8
```

Cả hai đều có phép gán từ một biến sang biến khác, nhưng hành vi khác nhau. Đoạn thứ nhất sao chép **giá trị số nguyên**; đoạn thứ hai sao chép **giá trị tham chiếu**, khiến hai biến cùng trỏ đến một đối tượng mảng. Nếu trình phân tích tĩnh nhầm “gán tham chiếu” với “sao chép đối tượng”, nó có thể bỏ qua một thay đổi dữ liệu quan trọng và tạo cảnh báo sai.

Trong chương **Kiểu và ngữ nghĩa** thuộc học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, bài này giải thích trạng thái chương trình, ngữ nghĩa của phép gán ở Java và cách các trạng thái được trừu tượng hóa để phân tích mã nguồn hoặc bytecode. Kiến thức này nối trực tiếp với luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi logic, nguy cơ bảo mật và việc đánh giá false positive trong IDE, build hoặc CI.

Sau bài học, bạn có thể:

1. Biểu diễn một trạng thái chương trình bằng biến cục bộ, stack frame, vùng nhớ heap, trường của đối tượng và vị trí thực thi.
2. Giải thích phép gán `x = e` theo **thứ tự đánh giá, giá trị trả về và cập nhật nơi lưu trữ**.
3. Phân biệt gán biến primitive, gán tham chiếu, cập nhật trường, cập nhật phần tử mảng, gán phức hợp và phép tăng/giảm.
4. Theo dấu một chương trình Java nhỏ qua nhiều trạng thái và mô tả quan hệ alias.
5. Xây dựng phép chuyển trạng thái trừu tượng đơn giản cho phân tích null, dữ liệu không tin cậy và nhánh điều khiển.
6. Hiểu vì sao sai sót mô hình trạng thái có thể gây false positive hoặc false negative khi phân tích tĩnh.

## 2. Trạng thái chương trình là gì?

**Trạng thái chương trình (program state)** là thông tin cần thiết để mô tả chương trình đang ở đâu và những giá trị nào đang được lưu giữ tại một thời điểm. Tùy mức trừu tượng, một trạng thái có thể bao gồm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Vị trí điều khiển** (program counter / control location) | Cho biết lệnh hoặc khối điều khiển tiếp theo | Đang chuẩn bị chạy `a[0] = 7` |
| **Stack frame** | Dữ liệu của từng lời gọi phương thức, gồm tham số và biến cục bộ | `x = 2`, `y = 5` trong `compute` |
| **Heap** | Đối tượng, mảng và các trường/phần tử của chúng | Đối tượng `Cell#1` có `amount = 5` |
| **Trường static** | Trạng thái thuộc lớp, chia sẻ theo ngữ cảnh lớp được nạp | `Counter.total = 10` |
| **Thông tin ngoại lệ và luồng thực thi** | Cần khi mô hình hóa xử lý ngoại lệ hoặc đa luồng | Có ngoại lệ đang được ném, một thread đang giữ khóa |

Để học ngữ nghĩa tuần tự, ta dùng mô hình đơn giản:

```text
S = (pc, rho, H)

pc   : vị trí câu lệnh đang thực hiện
rho  : môi trường lưu biến cục bộ và tham số của frame hiện tại
H    : heap, ánh xạ địa chỉ đối tượng tới trường/phần tử tương ứng
```

Trong mô hình này, `rho(x) = 3` nghĩa là biến cục bộ `x` mang giá trị `3`; `rho(ref) = @O1` nghĩa là biến `ref` mang một **giá trị tham chiếu** đến đối tượng trừu tượng được ký hiệu là `@O1`; `H(@O1).amount = 7` nghĩa là trường `amount` của đối tượng đó có giá trị `7`.

Đây là ký pháp **tự đặt để học**, không phải địa chỉ vật lý JVM hay định dạng chính thức của `javac`. Một chương trình Java thực tế có thể có nhiều stack frame, nhiều thread, vùng dữ liệu static, bộ nạp lớp và nhiều chi tiết máy ảo khác. Mô hình nhỏ vẫn đủ để hiểu nhiều lỗi Java thông dụng.

### Giá trị khác với vị trí lưu trữ

Cần phân biệt:

- **Giá trị (value):** `42`, `true`, `null` hoặc một tham chiếu đến đối tượng.
- **Vị trí (location):** chỗ được gán, chẳng hạn một biến cục bộ, trường `obj.total` hoặc ô mảng `scores[i]`.
- **Đối tượng (object):** cấu trúc dữ liệu trên heap mà một hoặc nhiều tham chiếu có thể trỏ tới.

Biến kiểu `int` giữ giá trị số nguyên. Biến kiểu `Cell` giữ giá trị tham chiếu đến một `Cell`, hoặc `null`. Phép gán biến tham chiếu **không tạo bản sao của đối tượng**.

## 3. Ngữ nghĩa vận hành của phép gán `x = e`

Ngữ nghĩa vận hành (*operational semantics*) mô tả những bước chuyển khi một câu lệnh được thực hiện. Với phép gán đơn giản cho biến cục bộ `x`:

1. Tính giá trị của biểu thức bên phải `e` trong trạng thái hiện tại. Việc tính `e` có thể có tác dụng phụ, ví dụ gọi phương thức làm thay đổi một trường.
2. Nếu đánh giá thành công, kiểm tra và thực hiện các chuyển đổi kiểu được Java cho phép đối với phép gán.
3. Ghi giá trị thu được vào vị trí lưu trữ của `x`; các biến/đối tượng không liên quan được giữ nguyên, trừ những thay đổi do bước đánh giá `e`.
4. Tiếp tục ở vị trí điều khiển kế tiếp.

Có thể viết ngắn gọn:

```text
<e, S0>  --evaluate-->  (v, S1)
<x = e, S0> --assign--> S2 = updateLocal(S1, x, v)
```

Trong công thức này, `S1` **có thể khác `S0`** vì biểu thức vế phải đã gây tác dụng phụ. Đối với biến cục bộ primitive và vế phải thuần túy, phép chuyển quen thuộc là `rho' = rho[x ↦ v]`, còn heap không thay đổi.

**Ngoại lệ:** nếu đánh giá vế phải kết thúc đột ngột bằng ngoại lệ, bước ghi giá trị cuối cùng vào `x` không diễn ra; tuy vậy **tác dụng phụ đã xảy ra trước ngoại lệ không tự động bị hoàn tác**. Quy tắc đánh giá từng loại vế trái (biến, trường, phần tử mảng) còn có các bước đánh giá receiver/chỉ số và kiểm tra lúc chạy; không thể suy luận tất cả bằng “tính RHS rồi mới xét LHS”.

### Phép gán là biểu thức trong Java

Ở Java, phép gán cũng là một **biểu thức có giá trị**:

```java
int a;
int b = (a = 6);
System.out.println(a + ":" + b); // 6:6
```

Giá trị của biểu thức gán đơn giản là giá trị được gán sau các chuyển đổi thích hợp. Tuy vậy, dùng phép gán trong điều kiện dễ gây nhầm với phép so sánh; cách viết rõ ràng thường dễ review hơn.

## 4. Theo dõi trạng thái qua một ví dụ Java hoàn chỉnh

Tạo tệp `ProgramStateDemo.java`:

```java
public final class ProgramStateDemo {
    static final class Cell {
        int amount;

        Cell(int amount) {
            this.amount = amount;
        }
    }

    public static void main(String[] args) {
        int x = 2;
        int y = x;
        x = 7;

        Cell a = new Cell(5);
        Cell b = a;
        b.amount += y;
        a = new Cell(100);

        System.out.printf(
            "x=%d, y=%d, a.amount=%d, b.amount=%d%n",
            x, y, a.amount, b.amount
        );
    }
}
```

Biên dịch và chạy bằng JDK:

```bash
javac ProgramStateDemo.java
java ProgramStateDemo
```

Kết quả dự kiến:

```text
x=7, y=2, a.amount=100, b.amount=7
```

Đặt tên quy ước cho hai đối tượng được tạo: `@O1` là `new Cell(5)`, `@O2` là `new Cell(100)`. Bảng vết trạng thái sau chỉ hiển thị những thành phần liên quan:

| Sau khi thực hiện | `rho(x)` | `rho(y)` | `rho(a)` | `rho(b)` | Heap liên quan |
| --- | ---: | ---: | --- | --- | --- |
| `int x = 2` | 2 | Chưa khai báo | Chưa khai báo | Chưa khai báo | Chưa có `Cell` |
| `int y = x` | 2 | 2 | Chưa khai báo | Chưa khai báo | Chưa có `Cell` |
| `x = 7` | 7 | 2 | Chưa khai báo | Chưa khai báo | Không đổi |
| `Cell a = new Cell(5)` | 7 | 2 | `@O1` | Chưa khai báo | `@O1.amount = 5` |
| `Cell b = a` | 7 | 2 | `@O1` | `@O1` | `@O1.amount = 5` |
| `b.amount += y` | 7 | 2 | `@O1` | `@O1` | `@O1.amount = 7` |
| `a = new Cell(100)` | 7 | 2 | `@O2` | `@O1` | `@O1.amount = 7`; `@O2.amount = 100` |

Hình dung phần tham chiếu:

```text
Sau "Cell b = a":
  rho(a) ─────┐
              v
            @O1 { amount: 5 }
              ^
  rho(b) ─────┘

Sau "b.amount += y" và "a = new Cell(100)":
  rho(a) ───────> @O2 { amount: 100 }
  rho(b) ───────> @O1 { amount: 7   }
```

**Bốn kết luận:**

- `int y = x` **sao chép giá trị số** lúc thực hiện. Khi `x` đổi từ 2 thành 7, `y` vẫn là 2.
- `Cell b = a` **sao chép giá trị tham chiếu** `@O1`. Hai biến đang là alias của cùng đối tượng.
- `b.amount += y` cập nhật **trường trên heap** của `@O1`, nên quan sát qua `a.amount` (khi `a` vẫn trỏ `@O1`) cũng thấy 7.
- `a = new Cell(100)` chỉ thay đổi **tham chiếu lưu trong biến `a`**; không đổi `b` và không sửa đối tượng `@O1`.

Trong thực tế, công cụ phân tích alias phải biết **những tham chiếu nào có thể trỏ cùng một vị trí heap**. Nếu không, phân tích luồng dữ liệu có thể bỏ qua hoặc quy nhầm tác dụng phụ của lời gọi phương thức.

## 5. Vế trái không phải lúc nào cũng là một biến đơn giản

Các dạng thường gặp:

| Câu lệnh | Vị trí được cập nhật | Lưu ý |
| --- | --- | --- |
| `x = 9` | Biến cục bộ `x` | Không sửa biến khác |
| `this.count = 9` | Trường `count` của đối tượng hiện tại | Cần receiver `this` |
| `counter.value = 9` | Trường `value` của đối tượng được `counter` tham chiếu | Có thể thấy thay đổi qua alias |
| `items[i] = 9` | Phần tử thứ `i` của mảng | Cần đánh giá tham chiếu mảng/chỉ số, kiểm tra hợp lệ |
| `Settings.limit = 9` | Trường `static` của lớp `Settings` | Trạng thái chung thuộc lớp |

### Thứ tự đánh giá làm thay đổi kết quả

Java có thứ tự đánh giá biểu thức được quy định: các thành phần của vế trái như receiver hoặc chỉ số mảng được đánh giá ở thời điểm thích hợp trước vế phải, và giá trị được ghi sau khi các bước bắt buộc thành công. Ví dụ:

```java
int[] numbers = {10, 20};
int i = 0;
numbers[i++] = i * 100;

System.out.println(i);          // 1
System.out.println(numbers[0]); // 100
System.out.println(numbers[1]); // 20
```

Vế trái xác định `numbers[0]` khi `i++` trả về 0 và tăng `i` lên 1. Sau đó vế phải đọc `i == 1`, tính ra 100 rồi ghi vào phần tử số 0. Không thể coi toàn bộ câu lệnh là phép thay thế văn bản đơn giản.

Một ví dụ khác:

```java
int n = 1;
n = n++;
System.out.println(n); // 1
```

Biểu thức `n++` trả về **giá trị cũ** 1, đồng thời tăng `n` lên 2 như tác dụng phụ. Phép gán cuối ghi lại 1 vào `n`. Đó là lý do phân tích đúng phải theo dõi cả **giá trị biểu thức** lẫn **trạng thái sau khi đánh giá biểu thức**.

### Ngoại lệ không có nghĩa là rollback toàn bộ trạng thái

```java
class ExceptionStateDemo {
    static int fail() {
        throw new IllegalStateException("boom");
    }

    static void example() {
        int x = 4;
        try {
            x = fail();
        } catch (IllegalStateException ignored) {
            // x chưa được gán kết quả vì fail() không trả về.
        }
        System.out.println(x); // 4
    }
}
```

Nếu `fail()` đã ghi vào một trường hoặc mảng rồi mới ném ngoại lệ, thay đổi đó vẫn có thể tồn tại sau khi ngoại lệ được bắt. Phân tích tĩnh chính xác cần tính cả **cạnh điều khiển ngoại lệ** và các tác dụng phụ trước điểm ném lỗi.

## 6. Phép gán tuân theo kiểu và quy tắc chuyển đổi của Java

Kiểu giúp trình biên dịch quyết định một phép gán có hợp lệ hay không và giá trị được lưu dưới dạng nào.

### 6.1. Kiểu nguyên thủy, chuyển đổi và tràn số

```java
int small = 12;
long widened = small;  // Widening primitive conversion

byte b = 127;
b += 1;                // b trở thành -128 do tràn theo miền byte

// b = b + 1;          // Không biên dịch: phép cộng có kiểu int
// b = 1000;           // Không biên dịch: vượt miền byte
```

Phép `b += 1` có một phép **ép về kiểu của biến bên trái** theo quy tắc gán phức hợp, nên biên dịch được dù kết quả vượt miền `byte`. Với phép `b = b + 1`, biểu thức cộng được nâng lên `int` và không thể ngầm gán lại cho `byte`.

Phân tích tĩnh cần dùng đúng **miền giá trị và quy tắc overflow của Java**. Kiểu nguyên `int` thực hiện số học 32 bit có tràn theo quy tắc Java; công cụ không được tự coi mọi phép cộng như số nguyên toán học vô hạn. Ví dụ:

```java
int n = Integer.MAX_VALUE;
n = n + 1;
System.out.println(n); // -2147483648
```

Nếu muốn phát hiện overflow có chủ đích hoặc ngoài dự kiến, có thể dùng các phép như `Math.addExact` (ném `ArithmeticException` khi tràn) ở nơi hợp đồng nghiệp vụ yêu cầu.

### 6.2. Gán tham chiếu và khả năng nhận `null`

```java
Object obj = "hello";
String text = (String) obj; // Cast hợp lệ trong lần chạy này
obj = null;                 // obj đổi, text vẫn tham chiếu String cũ
```

Kiểu tĩnh quyết định phép gán và cast có hợp lệ lúc biên dịch; phép cast tham chiếu có thể cần kiểm tra kiểu lúc chạy và gây `ClassCastException`. Mọi kiểu tham chiếu Java thông thường có thể mang `null` (trừ khi có các ràng buộc và mô hình bổ sung từ annotation hoặc công cụ); annotation nullness không tự biến các giá trị thành bất khả null ở mức JVM.

Array covariance cũng có kiểm tra lúc chạy:

```java
Object[] values = new String[1];
// values[0] = 42; // Biên dịch được, nhưng gây ArrayStoreException lúc chạy
```

Một bộ phân tích chỉ xét kiểu tĩnh `Object[]` mà bỏ qua kiểu runtime của mảng `String[]` có thể bỏ sót lỗi này.

### 6.3. Gán phức hợp khác thay thế văn bản một cách máy móc

Về mặt giá trị, `x += y` gần với `x = (T)(x + y)` (với `T` là kiểu của `x`), nhưng vế trái của phép gán phức hợp được **đánh giá đúng một lần**. Điều này quan trọng nếu vế trái có phép gọi, thay đổi chỉ số hay tác dụng phụ.

```java
int[] a = {5, 10};
int index = 0;
a[index++] += 3;

System.out.println(index); // 1
System.out.println(a[0]);  // 8
```

Nếu viết lại bằng tay thành biểu thức đánh giá `index++` hai lần, hành vi đã thay đổi. Công cụ phân tích mã nguồn cần giữ nguyên ngữ nghĩa của cấu trúc ngôn ngữ.

## 7. Tham số phương thức: Java truyền bằng giá trị

Java **truyền tham số bằng giá trị**. Với kiểu tham chiếu, giá trị được sao chép sang tham số là **tham chiếu**, không phải bản sao đối tượng. Do đó, phương thức có thể thay đổi đối tượng được chia sẻ nhưng không thể gán lại trực tiếp biến tham chiếu của người gọi.

```java
class ArgumentDemo {
    static final class Box {
        int value;
        Box(int value) {
            this.value = value;
        }
    }

    static void change(Box param) {
        param.value = 99;   // Sửa đối tượng đang dùng chung
        param = new Box(0); // Chỉ gán lại biến tham số cục bộ
    }

    public static void main(String[] args) {
        Box original = new Box(1);
        change(original);
        System.out.println(original.value); // 99
    }
}
```

Mô hình trạng thái:

```text
Frame của main:   original -> @O1
Frame của change: param    -> @O1
Heap:             @O1.value = 1

Sau "param.value = 99":
Heap:             @O1.value = 99

Sau "param = new Box(0)":
Frame của change: param    -> @O2
Frame của main:   original -> @O1
Heap:             @O1.value = 99; @O2.value = 0
```

Đây là cơ sở để phân tích **tác dụng phụ liên thủ tục** (*interprocedural side-effect analysis*). Một lời gọi như `update(box)` có thể làm thay đổi heap dù biến `box` tại nơi gọi không được gán lại.

## 8. Khai báo, khởi tạo, definite assignment và `final`

Phải phân biệt một biến **đã được khai báo**, **đang trong phạm vi**, **đã được gán chắc chắn** và **đang mang một giá trị cụ thể**.

```java
int value;
// System.out.println(value); // Lỗi biên dịch: local chưa definite assigned
value = 10;
System.out.println(value);    // Hợp lệ
```

Biến cục bộ Java không tự nhận mặc định số 0 hoặc `null` để có thể đọc trước khi gán. Trình biên dịch kiểm tra **definite assignment** theo luồng điều khiển. Trái lại, **trường instance và static** được khởi tạo bằng giá trị mặc định trước khi các bước khởi tạo khác của lớp/đối tượng diễn ra (ví dụ `0`, `false`, `null` tùy kiểu).

```java
final int result;
if (System.currentTimeMillis() >= 0) {
    result = 1;
} else {
    result = 2;
}
System.out.println(result);
// result = 3; // Lỗi: final local đã được gán
```

Ở đây mỗi đường đi đều gán đúng một lần trước khi dùng `result`; `final` local có thể nhận giá trị theo một trong các nhánh, miễn tuân thủ quy tắc definite assignment/unassignment.

`final` đối với biến tham chiếu chỉ ngăn **gán lại tham chiếu**, không nhất thiết ngăn thay đổi trạng thái đối tượng:

```java
final int[] points = {1, 2};
points[0] = 9;   // Hợp lệ: thay đổi phần tử mảng
// points = new int[2]; // Lỗi: gán lại biến final
```

Tương tự, một trường kiểu `final List<String>` không tự khiến nội dung danh sách bất biến. Điều này ảnh hưởng trực tiếp đến kiểm tra bất biến (*immutability*) và phân tích side effects.

## 9. Từ trạng thái cụ thể sang trạng thái trừu tượng

Trình phân tích tĩnh thường không thể liệt kê mọi trạng thái thực tế. Với một `String`, vô số giá trị và đường đi có thể xảy ra. **Diễn giải trừu tượng (abstract interpretation)** thay thế nhiều trạng thái cụ thể bằng các thuộc tính nhỏ nhưng hữu ích, chẳng hạn “chắc chắn null”, “chắc chắn khác null” hoặc “có thể null”.

### 9.1. Miền trừu tượng về null

Sử dụng miền minh họa:

```text
                MAYBE_NULL
                /        \
             NULL      NON_NULL
                \        /
                     ⊥

⊥          : đường đi không thể xảy ra / chưa có trạng thái đạt tới
NULL       : chắc chắn là null
NON_NULL   : chắc chắn khác null
MAYBE_NULL : có thể null hoặc khác null
```

Ký hiệu `⊥` ở đây biểu diễn **tập trạng thái rỗng (unreachable)**, không phải giá trị `null` và cũng không đồng nghĩa “biến cục bộ chưa được gán”. Mũi quan hệ trong lattice biểu diễn mức độ bao phủ của thông tin; khi gộp hai đường đi, ta tính phép hợp nhất (*join*):

```text
join(NULL, NON_NULL) = MAYBE_NULL
join(NULL, NULL) = NULL
join(NON_NULL, NON_NULL) = NON_NULL
join(⊥, X) = X
```

### 9.2. Phép chuyển cho gán và rẽ nhánh

Ví dụ:

```java
static int safeLength(String input) {
    String value = input;
    if (value == null) {
        value = "";
    }
    return value.length();
}
```

Nếu chưa biết gì về `input`, có thể diễn giải:

| Vị trí | Trạng thái của `value` | Lập luận |
| --- | --- | --- |
| Sau `value = input` | `MAYBE_NULL` | Chưa có bảo đảm đầu vào |
| Nhánh đúng `value == null` | `NULL` | Điều kiện lọc trạng thái |
| Sau `value = ""` | `NON_NULL` | Chuỗi literal là tham chiếu khác null |
| Nhánh sai | `NON_NULL` | Điều kiện `value != null` |
| Sau khi hai nhánh nhập lại | `NON_NULL` | `join(NON_NULL, NON_NULL)` |
| Tại `value.length()` | `NON_NULL` | Thao tác an toàn về null trong ví dụ |

Có thể viết các hàm chuyển (*transfer function*) giản lược:

```text
T(value = null, state)    : state[value] <- NULL
T(value = "ok", state)    : state[value] <- NON_NULL
T(value = other, state)   : state[value] <- state[other]

T(if value == null, true) : state[value] <- NULL
T(if value == null, false): state[value] <- NON_NULL
```

Đây là công thức **minh họa cho các biến tham chiếu cục bộ**, chưa mô tả đầy đủ phép gán có side effects, alias heap, kiểu generic hay giá trị chưa biết từ hàm. Trong công cụ thực tế, phép chuyển phải bảo toàn tính **bao phủ an toàn**: không được tuyên bố `NON_NULL` nếu vẫn có một đường đi hợp lệ cho kết quả `null`.

### 9.3. Độ chính xác và false positive

Xét mã:

```java
String label = null;
if (flag) {
    label = "enabled";
}
System.out.println(label.length());
```

Sau nhánh, kết quả đúng của miền nullness giản lược là `MAYBE_NULL`; công cụ có lý do cảnh báo nguy cơ `NullPointerException` khi `flag == false`.

Nhưng nếu mã chứng minh `flag` luôn đúng nhờ một bất biến bên ngoài mà công cụ không mô hình hóa, cảnh báo có thể cần xác minh để kết luận **false positive trong ngữ cảnh thực tế**. Không nên xóa cảnh báo chỉ vì “đường đi đó thường không xảy ra”: phải xem điều kiện, hợp đồng đầu vào và caller.

### 9.4. Gán lên heap và alias: strong/weak update

Giả sử hai biến có thể trỏ cùng đối tượng:

```java
Box left = new Box(1);
Box right = left;
right.value = 10;
int observed = left.value; // 10
```

Nếu công cụ biết chính xác `right` chỉ trỏ tới `@O1`, phép gán trường có thể **cập nhật mạnh (strong update)** trạng thái của `@O1.value`. Nếu `right` có thể trỏ tới `@O1` **hoặc** `@O2`, phân tích bảo thủ có thể cần **cập nhật yếu (weak update)**: hợp nhất trạng thái cũ và trạng thái mới của các vị trí có thể bị ảnh hưởng, để không bỏ sót trường hợp chưa chắc chắn.

Mô hình heap quá thô có thể làm nhiều vị trí bị đánh dấu “có thể thay đổi”, sinh false positive. Mô hình quá lạc quan có thể bỏ sót một alias và gây false negative. Đó là một đánh đổi thường gặp của phân tích con trỏ và luồng dữ liệu.

## 10. Liên hệ với SSA, CFG và bytecode Java

### 10.1. Một biến nguồn có thể có nhiều phiên bản giá trị

Trong **Static Single Assignment (SSA)**, mỗi tên phiên bản được gán tối đa một lần. Ví dụ mã nguồn:

```java
int total = 1;
total = total + 2;
if (flag) {
    total = total * 3;
}
System.out.println(total);
```

Có thể hình dung IR kiểu SSA như sau (ký pháp khái niệm, không phải Java chạy được):

```text
total_0 = 1
total_1 = total_0 + 2
if flag:
    total_2 = total_1 * 3
else:
    total_3 = total_1
total_4 = phi(total_2, total_3)
print(total_4)
```

Hàm `phi` ở điểm nối biểu diễn giá trị đi đến từ nhánh được thực thi; nó **không phải lời gọi hàm Java lúc chạy**. SSA giúp việc nối đường định nghĩa → sử dụng (*def-use chains*) rõ hơn khi phân tích dữ liệu.

### 10.2. Bytecode biểu diễn thao tác lưu/đọc như thế nào?

Khi biên dịch, Java chuyển thao tác trên biến/trường/mảng thành các lệnh JVM tương ứng; ví dụ:

| Ý nghĩa | Nhóm lệnh bytecode JVM tiêu biểu |
| --- | --- |
| Nạp/ghi biến cục bộ `int` | `iload` / `istore` |
| Nạp/ghi biến cục bộ tham chiếu | `aload` / `astore` |
| Đọc/ghi trường instance | `getfield` / `putfield` |
| Đọc/ghi trường static | `getstatic` / `putstatic` |
| Đọc/ghi phần tử mảng `int[]` | `iaload` / `iastore` |
| Thực hiện cộng `int` | `iadd` |

Có thể dùng JDK để xem biểu diễn sau biên dịch (tại thư mục chứa tệp demo):

```bash
javac -g ProgramStateDemo.java
javap -c -p -l ProgramStateDemo
```

Thứ tự lệnh thực tế và số slot có thể khác tùy phiên bản trình biên dịch, tối ưu hóa hoặc cấu trúc mã. Công cụ phân tích bytecode như SpotBugs suy luận từ **luồng lệnh và dữ liệu JVM**, trong khi công cụ dựa trên mã nguồn/AST có thể quan sát trực tiếp cấu trúc câu lệnh, khai báo và biểu thức Java.

Ở bytecode, tên biến cục bộ không phải lúc nào cũng được giữ lại: `LocalVariableTable` là metadata debug tùy chọn. Tuy vậy, **thao tác nạp/ghi slot và thay đổi trường/mảng** vẫn hiện diện để chương trình thực thi. Trình phân tích tĩnh cần nối chúng thành trạng thái và quan hệ def-use thích hợp.

## 11. Gán dữ liệu không tin cậy và phát hiện nguy cơ bảo mật

Theo dõi trạng thái không chỉ dùng để phát hiện null hoặc overflow. **Taint analysis** gắn thuộc tính “dữ liệu không tin cậy” vào các giá trị và theo dõi chúng qua các phép gán, nối chuỗi, lời gọi hàm và đối tượng đến một thao tác nhạy cảm.

Ví dụ minh họa một mẫu rủi ro trong JDBC:

```java
void findUser(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement statement = connection.createStatement()) {
        statement.executeQuery(sql); // Nguy cơ SQL injection
    }
}
```

Nếu `userInput` đến từ HTTP request mà không được ràng buộc an toàn, thuộc tính *tainted* lan từ tham số qua phép nối chuỗi sang `sql`, sau đó tới thao tác thực thi SQL (*sink*). Tại đây công cụ có thể cảnh báo. Giải pháp phù hợp cho giá trị SQL là truy vấn tham số hóa:

```java
void findUserSafely(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getInt("id"));
            }
        }
    }
}
```

Đây là ví dụ *rút gọn* về theo dõi dữ liệu tới truy vấn. Trong ứng dụng thật, cần xác định nguồn dữ liệu thực sự, ngữ cảnh câu SQL, cách tham số hóa và phương thức thực thi. Không thể kết luận mọi phép gán chuỗi có nguy cơ injection, cũng không thể kết luận an toàn chỉ vì cảnh báo không xuất hiện.

## 12. Giới hạn: đa luồng và mô hình bộ nhớ Java

Các bảng trạng thái ở trên giả định một luồng thực thi tuần tự. Trong chương trình đa luồng, hai thread có thể truy cập một trường chia sẻ, và thứ tự quan sát các phép đọc/ghi phụ thuộc **Java Memory Model (JMM)** cùng quan hệ *happens-before*.

```java
class SharedState {
    int count;

    void increment() {
        count++; // Đọc, cộng, ghi: không phải thao tác nguyên tử
    }
}
```

Nếu hai thread cùng gọi `increment()` không có đồng bộ, các cập nhật có thể bị mất (*lost update*). Không thể dùng duy nhất một vết trạng thái tuần tự để chứng minh kết quả cuối.

`volatile` giúp các truy cập phù hợp có bảo đảm về visibility và ordering theo JMM nhưng **không tự biến `count++` thành thao tác nguyên tử**. Khi cần tăng đếm an toàn, có thể dùng đồng bộ phù hợp hoặc `AtomicInteger.incrementAndGet()`.

Vì vậy, khi đọc cảnh báo đồng thời (*concurrency warning*), cần biết công cụ có mô hình hóa nhiều thread, khóa, bất biến hoặc các quan hệ happens-before hay không. Công cụ chuyên phân tích luồng dữ liệu tuần tự không nhất thiết phát hiện đầy đủ mọi data race.

## 13. Đọc cảnh báo và chuyển kiến thức vào build, IDE, CI

Một quy tắc phân tích tĩnh dựa trên trạng thái thường phải trả lời:

1. **Điểm báo nằm ở đâu?** Lệnh nào đọc, ghi, dereference hay đưa giá trị vào sink?
2. **Trạng thái trước lệnh là gì?** Ví dụ `MAYBE_NULL`, số nguyên có thể tràn, hoặc giá trị chứa dữ liệu không tin cậy.
3. **Đường đi dẫn tới trạng thái ấy?** Có nhánh điều kiện, exception edge, lời gọi phương thức hay cập nhật heap qua alias?
4. **Giả định của phân tích là gì?** Có đủ classpath, bytecode, annotation, mô hình thư viện và thông tin về thread chưa?
5. **Kết luận có thể kiểm chứng không?** Tạo một test biên, đọc đường đi, so khớp phiên bản mã và cấu hình rule.

Ví dụ, công cụ báo “possible null dereference” tại `box.value`: hãy xem `box` có thể `null` trên **bất kỳ đường đi hợp lệ nào** không; việc kiểm tra một biến cùng tên ở block khác không chứng minh điều gì nếu đó là symbol khác. Với cảnh báo giá trị trường, cũng phải xem những phương thức đã gọi trước đó có thể sửa đối tượng qua alias hay không.

Trong dự án Java, các công cụ thường đóng vai trò khác nhau:

| Nơi chạy | Thực hành | Ý nghĩa của trạng thái/phép gán |
| --- | --- | --- |
| **IDE** | Dùng inspection để thấy cảnh báo ngay khi sửa mã | Theo dấu biến và nhánh dễ dàng ngay trong phương thức |
| **Build cục bộ** | Chạy cùng bộ quy tắc trên mã đã biên dịch hoặc AST tương ứng | Giúp phân tích liên thủ tục và xác nhận lỗi trước PR |
| **CI** | Lưu báo cáo, so sánh với baseline, đánh giá mã mới | Phân biệt cảnh báo mới với nợ cũ và xác minh tính lặp lại |

SpotBugs phân tích bytecode Java và có thể phát hiện một số kiểu sử dụng giá trị sai; PMD và Error Prone có những quy tắc, mức phân tích và thời điểm chạy khác nhau. Không giả định các công cụ dùng **cùng miền trừu tượng** hoặc sẽ cùng phát hiện một lỗi mẫu. Khi so sánh báo cáo IDE, build và CI, ghi lại phiên bản JDK, công cụ, rule set và phạm vi phân tích.

**False positive:** công cụ cảnh báo nhưng một hợp đồng hoặc bất biến có bằng chứng loại trừ đường đi nguy hiểm. **False negative:** tồn tại lỗi thực mà công cụ chưa phát hiện, ví dụ vì không nhận ra cập nhật qua alias hoặc không mô hình hóa một lời gọi. Nếu chưa kiểm chứng được, đánh dấu **needs investigation**, không vội quy là false positive.

## 14. Bài thực hành tổng hợp

### Bài A — Vẽ trạng thái cụ thể

Với `ProgramStateDemo` tại mục 4:

1. Ghi trạng thái `rho` và `H` sau từng dòng gán.
2. Xác định thời điểm hai biến `a` và `b` cùng trỏ đến `@O1`.
3. Giải thích tại sao `a.amount` và `b.amount` khác nhau ở cuối chương trình.
4. Nếu thay `b.amount += y` bằng `b = new Cell(y)`, dự đoán hai giá trị cuối trước khi chạy.

### Bài B — Thứ tự đánh giá và side effects

Không chạy trước; dự đoán rồi đối chiếu với Java:

```java
int[] arr = {1, 2, 3};
int i = 0;
arr[i++] = i + 10;
int k = 5;
k = k++;
System.out.println(i + "," + arr[0] + "," + k);
```

**Gợi ý kiểm chứng:** `i` tăng khi chọn chỉ số mảng; giá trị trả về của `k++` là giá trị trước khi tăng. Kết quả kỳ vọng là `1,11,5`.

### Bài C — Chuyển trạng thái null trừu tượng

Với:

```java
String result = maybeNull();
if (result == null) {
    result = "unknown";
}
int size = result.length();
```

Giả sử `maybeNull()` trả về `String` có thể null và không có side effects đáng xét. Hãy ghi `NULL`, `NON_NULL` hoặc `MAYBE_NULL` tại ba điểm: ngay sau gọi hàm, sau nhánh đúng và tại `length()`. Giải thích phép join tại điểm gặp nhau của hai nhánh.

### Bài D — Phân biệt local, heap và alias

Với `ArgumentDemo` ở mục 7, chỉ ra **vị trí nào được ghi** trong từng câu lệnh của `change`. Giải thích tại sao caller thấy `original.value == 99` nhưng biến `original` không được chuyển sang `@O2`.

### Bài E — Đọc tín hiệu từ bytecode và báo cáo công cụ

Dùng `javap -c -p -l ProgramStateDemo` để tìm thao tác liên quan đến biến cục bộ, đọc/ghi trường và tạo đối tượng. Sau đó chọn một công cụ phân tích Java đã có trong dự án, ghi tên, version và cấu hình, quét một đoạn có khả năng gây null dereference hoặc overflow. Đối với **một cảnh báo thực sự xuất hiện**, cung cấp:

- Vị trí, rule ID, phiên bản và điều kiện kích hoạt.
- Trạng thái trước lệnh nguy hiểm, cùng đường đi hoặc cập nhật đã tạo ra trạng thái đó.
- Một bước tái hiện/test hoặc bằng chứng mã nguồn.
- Quyết định `true positive`, `false positive` hay `needs investigation`, kèm lập luận; nếu công cụ không cảnh báo, ghi nhận như một giới hạn cần tìm hiểu thay vì tự bịa bản ghi cảnh báo.

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| Mô hình trạng thái | Tách được biến cục bộ, tham chiếu và ô dữ liệu heap |
| Ngữ nghĩa phép gán | Phân biệt giá trị vế phải, tác dụng phụ và bước ghi |
| Kiểu và ngoại lệ | Giải thích được `byte += 1`, overflow và trường hợp RHS ném ngoại lệ |
| Luồng dữ liệu | Tính được trạng thái null trước/sau nhánh và điểm join |
| Alias | Chỉ rõ thay đổi trường qua alias và gán lại tham chiếu |
| Áp dụng vào công cụ | Có điều kiện kích hoạt, đường đi và bằng chứng để phân loại cảnh báo |

## 15. Những nhầm lẫn thường gặp

- **“`b = a` sao chép đối tượng.”** Sai với kiểu tham chiếu: nó sao chép *giá trị tham chiếu*; đối tượng không tự được clone.
- **“Gán lại tham số trong phương thức sẽ đổi biến của caller.”** Sai: Java truyền tham số bằng giá trị, kể cả giá trị tham chiếu.
- **“`final` khiến đối tượng bất biến.”** Không đúng với một đối tượng có trường hoặc phần tử có thể sửa.
- **“Phép gán chỉ thay đổi đúng một biến.”** Vế phải có thể có tác dụng phụ; phép gán trường/mảng thay đổi heap có thể quan sát qua nhiều alias.
- **“`x += y` luôn giống phép thay thế chữ `x = x + y`.”** Không đủ chính xác với cast ngầm và vế trái có side effects.
- **“Nếu chương trình không chạy trong phân tích tĩnh thì công cụ sẽ biết mọi đường đi.”** Công cụ phải dùng xấp xỉ, giới hạn tài nguyên và mô hình thư viện, nên vẫn có thể báo thừa hoặc bỏ sót.
- **“Có `volatile` thì `count++` an toàn đa luồng.”** Không: thao tác tăng gồm nhiều bước và không trở thành nguyên tử chỉ nhờ `volatile`.

## 16. Câu hỏi tự kiểm tra

1. Trong ký hiệu `S = (pc, rho, H)`, khi gán `x = 10` cho biến local nguyên thủy, thành phần nào được cập nhật? Khi gán `obj.x = 10`, thành phần nào thường được cập nhật?
2. Sau `int a = 1; int b = a; a = 9;`, `b` bằng bao nhiêu? Thay `int` bằng `int[]` có thay đổi câu trả lời về **mảng gốc** không?
3. Vì sao câu lệnh `numbers[i++] = i * 100` cần theo dõi cả giá trị chỉ số được chọn và trạng thái mới của `i`?
4. Nếu vế phải của phép gán ném ngoại lệ sau khi sửa một trường, điều gì không xảy ra và điều gì vẫn có thể xảy ra?
5. Tại sao `join(NULL, NON_NULL)` phải là `MAYBE_NULL` khi hai nhánh đều có thể đạt tới điểm nối?
6. Strong update và weak update khác nhau trong trường hợp receiver có thể trỏ tới nhiều đối tượng thế nào?
7. Sự khác nhau giữa kiểm tra definite assignment của biến cục bộ và giá trị mặc định của trường Java là gì?
8. Vì sao một cảnh báo về dữ liệu không tin cậy cần theo dõi phép gán, alias, lời gọi và thao tác sink, thay vì chỉ tìm chuỗi SQL trong mã?

**Ghi nhớ:** Phép gán trong Java là một phép chuyển từ **trạng thái trước** sang **trạng thái sau**, gồm cả giá trị biểu thức, vị trí được ghi, alias, kiểm tra kiểu và các tác dụng phụ/ngoại lệ. Phân tích tĩnh sử dụng mô hình trừu tượng của các chuyển trạng thái ấy để dự đoán lỗi mà không cần chạy chương trình trên mọi đầu vào. Hiểu điều gì thay đổi và điều gì không đổi sau mỗi lệnh là nền tảng để đọc đúng cảnh báo và kiểm chứng kết quả phân tích trong một dự án Java.
