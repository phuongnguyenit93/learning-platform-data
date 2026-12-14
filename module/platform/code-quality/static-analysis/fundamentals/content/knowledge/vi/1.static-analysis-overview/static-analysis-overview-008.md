# Kiến thức nền về biến, kiểu, phương thức, nhánh và vòng lặp

## 1. Vì sao cần nắm các cấu trúc này khi học phân tích tĩnh?

**Phân tích tĩnh (static analysis)** xem xét mã nguồn hoặc bytecode mà không cần chạy chương trình với một bộ dữ liệu cụ thể. Để tìm lỗi, công cụ phải hiểu một biến đang chứa loại giá trị nào, phép gán nào tạo ra giá trị đó, phương thức nào có thể được gọi và các nhánh hoặc vòng lặp tạo ra những đường thực thi nào. Đây là nền tảng để học tiếp về **luồng điều khiển (control flow)**, **luồng dữ liệu (data flow)**, **diễn giải trừu tượng (abstract interpretation)**, quy tắc phát hiện lỗi và cảnh báo bảo mật trong Java.

Sau bài này, bạn có thể:

- Nhận biết khai báo, khởi tạo, gán lại và sử dụng biến; phân biệt kiểu nguyên thủy với kiểu tham chiếu.
- Đọc một lời gọi phương thức, nhận diện tham số, giá trị trả về, ngoại lệ và tác dụng phụ.
- Vẽ được những đường đi cơ bản qua `if`, `switch`, `for`, `while`, `break`, `continue` và `return`.
- Giải thích cách công cụ phân tích tĩnh suy luận các lỗi như truy cập `null`, chỉ số vượt biên, phép tính không an toàn và mã không thể tới.
- Liên hệ cấu trúc Java trong mã nguồn với các lệnh nhảy và thao tác trên biến cục bộ trong bytecode JVM.

### Ví dụ xuyên suốt

```java
static int sumPositive(int[] numbers) {
    if (numbers == null) {
        throw new IllegalArgumentException("numbers must not be null");
    }

    int total = 0;
    for (int i = 0; i < numbers.length; i++) {
        int value = numbers[i];
        if (value <= 0) {
            continue;
        }
        total += value;
    }
    return total;
}
```

Trong một đoạn mã ngắn đã có đủ năm khái niệm cốt lõi: `total`, `i`, `value` là **biến**; `int` và `int[]` là **kiểu**; `sumPositive` là **phương thức**; hai câu lệnh `if` là **nhánh**; `for` là **vòng lặp**. Một công cụ phân tích có thể suy ra rằng sau kiểm tra đầu tiên, `numbers` khác `null`; điều kiện `i < numbers.length` cùng với `i` bắt đầu từ `0` giúp chứng minh chỉ số truy cập mảng hợp lệ. Tuy nhiên, `total += value` vẫn có khả năng **tràn số nguyên `int`** với đầu vào đủ lớn. Việc một đoạn mã đúng ở khía cạnh này không bảo đảm nó đúng ở mọi khía cạnh.

## 2. Biến: nơi lưu giá trị và điểm bắt đầu của luồng dữ liệu

### Khai báo, khởi tạo, gán và đọc

```java
int count;             // Khai báo biến cục bộ
count = 1;             // Gán giá trị đầu tiên
count = count + 2;     // Đọc count cũ, tính và gán count mới
System.out.println(count); // Đọc giá trị: 3
```

**Định nghĩa (definition/def)** thường là một vị trí ghi giá trị vào biến; **sử dụng (use)** là vị trí đọc giá trị. Trong `count = count + 2`, cùng một dòng vừa dùng giá trị trước đó vừa định nghĩa giá trị mới. Công cụ phân tích luồng dữ liệu sẽ tìm xem định nghĩa nào có thể đi tới lần sử dụng nào (*reaching definitions*, quan hệ *def-use*).

Java yêu cầu **biến cục bộ phải được gán chắc chắn trước khi đọc** (*definite assignment*):

```java
int result;
if (ready) {
    result = 10;
}
// System.out.println(result); // Lỗi biên dịch: ready có thể là false
```

Trình biên dịch đã bắt được trường hợp chưa khởi tạo ở đây. Công cụ phân tích tĩnh thường đi xa hơn các quy tắc biên dịch, chẳng hạn phát hiện một giá trị được gán nhưng không bao giờ dùng, hoặc bị ghi đè trước khi đọc.

### Phạm vi và thời gian tồn tại

| Loại biến | Xuất hiện ở đâu? | Giá trị ban đầu / lưu ý |
| --- | --- | --- |
| Biến cục bộ (*local variable*) | Trong phương thức hoặc khối `{ ... }` | Phải được gán trước khi đọc; chỉ truy cập được trong phạm vi khai báo. |
| Tham số (*parameter*) | Danh sách tham số phương thức | Nhận giá trị khi gọi phương thức; cũng được xử lý như biến cục bộ. |
| Trường đối tượng (*instance field*) | Trong lớp, không có `static` | Mỗi đối tượng có giá trị riêng; có giá trị mặc định nếu chưa gán tường minh. |
| Trường tĩnh (*static field*) | Trong lớp, có `static` | Thuộc về lớp, được các lời gọi dùng chung; cần xét thay đổi trạng thái và đồng thời. |

Ví dụ, trường kiểu `int` mặc định là `0` và trường tham chiếu mặc định là `null`; **biến cục bộ không tự nhận các giá trị mặc định này**. Hai biến cùng tên ở những phạm vi không chồng lấn có thể là hai thực thể khác nhau. Một biến cục bộ cũng có thể che khuất (*shadow*) trường cùng tên của lớp.

`final` ngăn gán lại một biến sau khi nó đã được gán, nhưng **không làm cho đối tượng được tham chiếu trở nên bất biến**:

```java
final int[] values = {1, 2};
values[0] = 99;  // Hợp lệ: thay đổi phần tử của mảng
// values = new int[]{3, 4}; // Không hợp lệ: gán lại biến final
```

### Hai tên có thể cùng trỏ đến một đối tượng

```java
int[] first = {1, 2};
int[] second = first;
second[0] = 42;
System.out.println(first[0]); // 42
```

`first` và `second` là hai biến tham chiếu đến cùng mảng. Đây là **aliasing**. Nếu một phương thức thay đổi mảng qua `second`, phép đọc qua `first` cũng bị ảnh hưởng. Phân tích *points-to/alias* cố gắng xác định những tham chiếu nào có thể cùng trỏ đến một đối tượng để không bỏ sót tác dụng phụ.

## 3. Kiểu dữ liệu: những giá trị và thao tác nào hợp lệ?

Java là ngôn ngữ **kiểu tĩnh**: mỗi biểu thức có kiểu được kiểm tra lúc biên dịch. Kiểu cho phép công cụ giới hạn những thao tác có thể xảy ra, nhưng không luôn xác định chính xác giá trị tại thời điểm chạy.

| Nhóm | Ví dụ | Điều cần lưu ý khi phân tích |
| --- | --- | --- |
| Nguyên thủy (*primitive*) | `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double` | Chứa giá trị trực tiếp; không thể là `null`. Các kiểu số nguyên có giới hạn biểu diễn. |
| Tham chiếu (*reference*) | `String`, `User`, `int[]`, `List<String>` | Có thể chứa `null`; các biến khác nhau có thể cùng trỏ đến một đối tượng. |
| Kiểu khai báo / kiểu khi chạy | `Object item = "hello";` | Kiểu khai báo là `Object`, đối tượng khi chạy là `String`; lời gọi ảo có thể chọn cách cài đặt theo đối tượng thực tế. |
| Kiểu tổng quát (*generic*) | `List<String>` | Giúp kiểm tra kiểu ở mã nguồn; bytecode Java thường xóa phần lớn thông tin tham số kiểu (*type erasure*). |

Các nguy cơ thường xuất hiện ở ranh giới giữa kiểu và giá trị:

```java
String text = null;    // Hợp lệ về mặt kiểu
// text.length();      // Nếu thực thi sẽ ném NullPointerException

int max = Integer.MAX_VALUE;
int wrapped = max + 1; // -2147483648: tràn int, không ném ngoại lệ
long safe = (long) max + 1; // 2147483648L
```

Kiểu `int` dùng 32 bit có dấu; phép cộng số nguyên thông thường **quay vòng khi tràn** theo ngữ nghĩa Java. Ép một toán hạng sang `long` **trước phép cộng** giúp tính kết quả trong miền rộng hơn. Với phép cộng cần phát hiện tràn, có thể dùng `Math.addExact(a, b)` để nhận `ArithmeticException` nếu kết quả vượt giới hạn.

Đối với tham chiếu, cần phân biệt ba câu hỏi: **biến có thể là `null` không?**, **đối tượng thực tế thuộc lớp nào?**, và **có ai khác có thể thay đổi đối tượng đó không?**. Đáp án phụ thuộc vào các phép gán, nhánh và lời gọi phương thức trước đó, không chỉ vào kiểu khai báo.

## 4. Phương thức: dòng chảy của dữ liệu qua lời gọi

Xét phương thức sau:

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}

int size = lengthOrZero("Java"); // size = 4
```

- **Tên** `lengthOrZero`, **tham số** `String input` và **kiểu trả về** `int` mô tả giao diện của phương thức.
- Khi gọi, đối số `"Java"` cung cấp giá trị cho tham số `input`.
- `return` chấm dứt lần gọi hiện tại và trả một giá trị; `throw` cũng thoát khỏi đường đi bình thường nhưng chuyển điều khiển sang cơ chế xử lý ngoại lệ.
- Lời gọi `input.length()` chỉ có thể chạy trên đường mà `input != null`, nhờ nhánh `return 0` phía trên.

Java **truyền đối số theo giá trị**. Với kiểu nguyên thủy, phương thức nhận bản sao của giá trị; với kiểu tham chiếu, nó nhận bản sao của **giá trị tham chiếu**. Vì vậy, gán lại tham số không thay đổi biến ở phía gọi, nhưng sửa đối tượng mà tham số trỏ tới có thể làm thay đổi trạng thái mà phía gọi quan sát được.

```java
static void edit(int[] data) {
    data[0] = 7;         // Sửa mảng của người gọi
    data = new int[]{9}; // Chỉ gán lại tham số cục bộ
}

int[] a = {1};
edit(a);
System.out.println(a[0]); // 7
```

**Tác dụng phụ (side effect)** bao gồm sửa trường, thay đổi đối tượng, ghi tệp hoặc tương tác với hệ thống khác. Để biết một giá trị có an toàn sau lời gọi hay không, công cụ có thể cần **phân tích liên thủ tục (interprocedural analysis)**: đi từ nơi gọi đến phương thức được gọi, tìm giá trị trả về, ngoại lệ và các thay đổi trạng thái.

Ví dụ, `Objects.requireNonNull(input)` thường được các công cụ Java hiểu là xác nhận `input` khác `null` trên đường đi tiếp tục bình thường. Với thư viện bên ngoài hoặc lời gọi động không phân giải được, công cụ có thể phải dùng mô hình xấp xỉ thận trọng. Điều đó góp phần tạo ra **false positive** (cảnh báo cho trường hợp thực tế không xảy ra); đồng thời không có cảnh báo cũng chưa chứng minh chương trình hoàn toàn không lỗi.

## 5. Nhánh: một điều kiện tạo ra nhiều đường thực thi

### `if`, `else if`, `else` và điều kiện ngắn mạch

```java
static int classify(int score) {
    if (score < 0) {
        return -1;
    } else if (score >= 60) {
        return 1;
    }
    return 0;
}
```

Phân tích tĩnh có thể suy ra các ràng buộc theo từng đường:

| Đường đi | Điều kiện đã biết | Kết quả |
| --- | --- | --- |
| Nhánh đầu | `score < 0` | `-1` |
| Nhánh hai | `score >= 0` và `score >= 60` | `1` |
| Nhánh cuối | `0 <= score` và `score < 60` | `0` |

**Đồ thị luồng điều khiển (Control-Flow Graph, CFG)** biểu diễn từng khối lệnh và cạnh chuyển giữa các khối:

```mermaid
flowchart TD
    A[Đi vào classify] --> B{score < 0?}
    B -- Đúng --> C[return -1]
    B -- Sai --> D{score >= 60?}
    D -- Đúng --> E[return 1]
    D -- Sai --> F[return 0]
    C --> G([Kết thúc])
    E --> G
    F --> G
```

Trong Java, `&&` và `||` đánh giá **ngắn mạch (short-circuit)**: vế phải chỉ được đánh giá khi cần thiết. Đây là điểm then chốt khi kiểm tra `null`:

```java
if (name != null && !name.isBlank()) {
    System.out.println(name.length()); // Không dereference null ở đường này
}

// Sai: khi name == null, vế phải vẫn bị đánh giá và gây NPE.
if (name != null || !name.isBlank()) {
    System.out.println(name);
}
```

`&` và `|` cũng dùng được với `boolean`, nhưng **không ngắn mạch**; vì thế thay `&&` bằng `&` trong một phép kiểm tra `null` có thể dẫn đến lỗi.

### `switch`, `break` và mã không thể tới

`switch` tạo ra nhiều cạnh điều khiển tùy giá trị biểu thức. Với cú pháp `case ...:` truyền thống, thiếu `break` có thể khiến chương trình đi tiếp sang nhánh kế tiếp (*fall-through*); với cú pháp `case ... ->` hiện đại, mỗi nhánh không tự động rơi sang nhánh sau. Khi phân tích, cần đọc **cú pháp thực tế**, không chỉ nhìn tên `case`.

```java
static void check(int x) {
    if (x > 10) {
        if (x < 5) {
            System.out.println("Không thể tới");
        }
    }
}
```

Hai điều kiện không thể đồng thời đúng. Công cụ theo dõi ràng buộc trên từng đường (*path-sensitive analysis*) có thể chỉ ra nhánh trong là **không thể thực thi**. Phân tích chỉ gộp trạng thái các nhánh mà không giữ điều kiện đường đi có thể bỏ lỡ một số kết luận kiểu này.

## 6. Vòng lặp: đường đi có thể lặp lại nhiều lần

Java có `while`, `do ... while`, `for` và vòng `for-each`:

```java
int i = 0;
while (i < 3) {
    i++;
}

do {
    i--;
} while (i > 0);

for (int j = 0; j < 3; j++) {
    System.out.println(j);
}

for (String word : words) {
    System.out.println(word);
}
```

`while` kiểm tra điều kiện **trước** mỗi lượt; `do ... while` chạy thân vòng ít nhất một lần. `for (khởi_tạo; điều_kiện; cập_nhật)` thực hiện khởi tạo một lần, kiểm tra điều kiện trước mỗi lượt và cập nhật sau lượt bình thường. `for-each` duyệt lần lượt các phần tử của mảng hoặc `Iterable`, che đi cơ chế chỉ số/iterator bên dưới.

Luồng điều khiển của một vòng `for` thông thường có **cạnh quay lại (back edge)**:

```mermaid
flowchart TD
    A[Khởi tạo i = 0] --> B{i < length?}
    B -- Sai --> E[Ra khỏi vòng lặp]
    B -- Đúng --> C[Thân vòng lặp]
    C --> D[i++]
    D --> B
```

`break` thoát khỏi vòng hoặc `switch` gần nhất; `continue` bỏ phần còn lại của lượt hiện tại và chuyển sang vòng kế tiếp (trong `for`, đi qua bước cập nhật trước khi kiểm tra điều kiện lại). `return` rời phương thức; `throw` đi theo cạnh ngoại lệ. Trong vòng lặp lồng nhau, `break` và `continue` không có nhãn mặc định chỉ tác động lên vòng gần nhất.

### Chỉ số mảng và lỗi lệch một đơn vị

```java
static int last(int[] a) {
    return a[a.length - 1]; // Sai nếu mảng rỗng
}

static int sum(int[] a) {
    int total = 0;
    for (int i = 0; i <= a.length; i++) { // Lỗi: phải dùng <
        total += a[i];
    }
    return total;
}
```

Các chỉ số hợp lệ của mảng độ dài `n` là từ `0` đến `n - 1`. Với ví dụ thứ hai, ở lượt `i == a.length`, truy cập `a[i]` ném `ArrayIndexOutOfBoundsException`. Sửa điều kiện thành `i < a.length`, đồng thời bảo đảm `a != null` khi cần thiết. Trong ví dụ `last`, cần kiểm tra `a.length > 0` nếu mảng có thể rỗng.

### Tại sao phân tích vòng lặp khó hơn nhánh đơn?

Một vòng lặp có thể chạy `0`, `1`, `2` hoặc rất nhiều lần. Nếu công cụ cố liệt kê mọi lần lặp và mọi trạng thái cụ thể, số trường hợp có thể trở nên quá lớn hoặc vô hạn. Thay vì vậy, công cụ thường làm việc trên **trạng thái trừu tượng**, ví dụ khoảng giá trị của biến: `i ∈ [0, length]`.

**Bất biến vòng lặp (loop invariant)** là mệnh đề đúng tại điểm xác định của mọi lượt, chẳng hạn trước mỗi lần kiểm tra điều kiện trong một vòng `for` chuẩn có thể biết `0 <= i <= a.length` (giả sử `a` không bị thay đổi tham chiếu trong vòng). Kỹ thuật **diễn giải trừu tượng** dùng các miền như khoảng số, tính có thể `null` hoặc tập các giá trị khả dĩ để tìm điểm ổn định mà không cần chạy từng đầu vào; các kỹ thuật như *widening* giúp quá trình suy luận kết thúc trên vòng lặp lớn. Vì trạng thái được xấp xỉ, công cụ đôi khi cảnh báo dù mọi lần chạy thực tế đều an toàn.

## 7. Từ mã Java đến bytecode JVM

Các cấu trúc trên tồn tại ở cả mã nguồn và bytecode, dù cách biểu diễn khác nhau:

| Mã Java | Biểu diễn thường gặp trong bytecode JVM |
| --- | --- |
| Biến cục bộ kiểu `int`, phép gán | Slot biến cục bộ; `iload`, `istore`, `iinc` và các lệnh toán học như `iadd`. |
| Phép so sánh và `if` | Lệnh nhảy có điều kiện như `ifeq`, `if_icmpge`; các đoạn điều kiện ngắn mạch có thể gồm nhiều lệnh nhảy. |
| `for` / `while` | Kiểm tra điều kiện và lệnh `goto` quay về một điểm trước đó. |
| Lời gọi phương thức | `invokestatic`, `invokevirtual`, `invokeinterface` hoặc `invokespecial` tùy lời gọi. |
| `return`, `throw` | `ireturn`, `areturn`, `return`, `athrow` tùy kiểu dữ liệu và thao tác. |

Ví dụ nguồn:

```java
class Example {
    static int repeat(int n) {
        int i = 0;
        while (i < n) {
            i++;
        }
        return i;
    }
}
```

Có thể biên dịch và xem bytecode bằng các công cụ đi kèm JDK:

```bash
javac Example.java
javap -c -p Example
```

Trích đoạn bytecode **minh họa** (offset, lệnh cụ thể có thể khác theo trình biên dịch/cấu hình):

```text
 0: iconst_0
 1: istore_1
 2: iload_1
 3: iload_0
 4: if_icmpge 13
 7: iinc 1, 1
10: goto 2
13: iload_1
14: ireturn
```

`iload_0` đọc tham số `n`, `iload_1` đọc biến `i`; `if_icmpge` chuyển ra ngoài vòng khi `i >= n`; `goto 2` tạo cạnh quay lại. Công cụ như SpotBugs phân tích bytecode nên cần dựng lại luồng điều khiển và luồng dữ liệu từ các lệnh này. Công cụ phân tích nguồn như một số rule của SonarJava có thể dựa vào cây cú pháp và mô hình ngữ nghĩa nguồn. Hai loại công cụ có thể phát hiện những tập vấn đề khác nhau vì thông tin và mô hình phân tích khác nhau.

## 8. Ghép tất cả thành một bài toán phân tích tĩnh

Xét đoạn mã dùng dữ liệu đầu vào để cộng độ dài các chuỗi:

```java
static int totalLength(String[] names) {
    int total = 0;
    for (String name : names) {
        if (name == null) {
            continue;
        }
        total += name.length();
    }
    return total;
}
```

Một lượt phân tích có thể diễn ra như sau:

1. **Xác định kiểu:** `names` là tham chiếu đến mảng `String`, `name` là tham chiếu `String`, `total` là `int`.
2. **Tạo CFG:** gồm đường vào vòng, đường bỏ qua phần tử `null`, đường cộng độ dài, cạnh lặp lại và đường `return`.
3. **Theo dõi giá trị:** sau `if (name == null) continue`, trên đường đến `name.length()` có thể kết luận `name != null`.
4. **Đánh giá rủi ro:** `names` có thể là `null` khi bắt đầu `for-each`; tổng kiểu `int` có thể tràn với tổng độ dài đủ lớn.
5. **Gắn vị trí cảnh báo:** công cụ có thể đánh dấu `for (String name : names)` vì nguy cơ `NullPointerException`, hoặc `total += name.length()` vì nguy cơ tràn nếu bộ quy tắc và ngữ cảnh hỗ trợ kiểm tra này.

Một phiên bản thể hiện hợp đồng đầu vào rõ hơn và dùng kiểu tổng rộng hơn:

```java
import java.util.Objects;

static long totalLength(String[] names) {
    Objects.requireNonNull(names, "names");
    long total = 0L;
    for (String name : names) {
        if (name != null) {
            total += name.length();
        }
    }
    return total;
}
```

Phiên bản này **chủ động từ chối mảng `null`** bằng ngoại lệ tại điểm kiểm tra, thay vì gặp lỗi khi bắt đầu duyệt; muốn nhận `null` như mảng rỗng thì phải chọn hợp đồng khác. `long` giảm đáng kể nguy cơ tràn tổng. Kiểm tra `name != null` bảo vệ lời gọi `length()`. Cần đánh giá việc thay đổi kiểu trả về `int` thành `long` đối với các nơi gọi khi áp dụng vào một API thật.

Với lỗi bảo mật như SQL injection, công cụ còn cần **theo dấu dữ liệu không tin cậy (taint analysis)**: dữ liệu đi vào qua tham số, qua phép nối chuỗi hoặc lời gọi phương thức, rồi tới vị trí nhạy cảm như thực thi truy vấn. Chỉ vì dữ liệu đi qua một nhánh `if` không có nghĩa nó đã được làm an toàn; ví dụ kiểm tra `name != null` không hề loại bỏ nguy cơ đưa `name` trực tiếp vào câu SQL. Cách xử lý phù hợp với JDBC là tham số hóa truy vấn bằng `PreparedStatement`.

### Phân biệt các mức độ bảo đảm

| Quan sát | Có thể kết luận gì? |
| --- | --- |
| Java báo lỗi biên dịch vì biến cục bộ chưa gán | Mã đó không được biên dịch hợp lệ theo quy tắc Java. |
| Công cụ phân tích báo `possible null dereference` | Có một đường đi **theo mô hình phân tích** mà tham chiếu có thể là `null`; cần kiểm tra điều kiện và hợp đồng đầu vào thực tế. |
| Công cụ không báo gì | Chỉ biết các quy tắc đã bật không phát hiện vấn đề; không chứng minh chương trình không có lỗi. |
| Cảnh báo là false positive | Mô hình hoặc thông tin công cụ đang dùng chưa phản ánh một bảo đảm thực sự; cần tìm bằng chứng trước khi bỏ qua. |

## 9. Tự kiểm tra và thực hành đọc đường đi

Thử suy luận **không chạy chương trình** trước khi xem lời giải.

**Bài 1 — Điều kiện bảo vệ tham chiếu**

```java
static boolean hasText(String s) {
    return s != null && s.length() > 0;
}
```

Với `s == null`, có thực hiện `s.length()` không? Nếu thay `&&` bằng `&`, điều gì thay đổi?

**Bài 2 — Các định nghĩa có thể tới lần đọc**

```java
int x = 2;
if (enabled) {
    x = 5;
}
System.out.println(x);
```

Giá trị nào có thể được in? Có bao nhiêu phép gán có thể đi tới lần đọc cuối?

**Bài 3 — Vòng lặp và giới hạn mảng**

```java
static int count(int[] a) {
    int result = 0;
    for (int i = 0; i <= a.length; i++) {
        if (a[i] > 0) {
            result++;
        }
    }
    return result;
}
```

Chỉ ra đường đi dẫn đến ngoại lệ. Muốn phương thức xử lý được cả mảng rỗng, cần sửa điều kiện nào? Còn điều kiện đầu vào nào phải nêu rõ?

**Bài 4 — Đường đi không thể xảy ra**

```java
static int inspect(int n) {
    if (n < 0) {
        return -1;
    }
    if (n < 0) {
        return -2;
    }
    return n;
}
```

Có đường thực thi nào trả về `-2` không? Giải thích bằng điều kiện đường đi.

<details>
<summary>Gợi ý đáp án</summary>

1. Với `&&`, vế phải không chạy khi `s == null`, nên không phát sinh lỗi truy cập `null` tại đây. Với `&`, cả hai vế kiểu `boolean` đều được đánh giá, nên `s.length()` gây `NullPointerException` khi `s == null`.
2. Chương trình có thể in `2` hoặc `5`. Hai định nghĩa `x = 2` và `x = 5` đều có thể đi tới lần đọc cuối, tùy `enabled`.
3. Khi `i == a.length`, điều kiện `<=` vẫn đúng, rồi `a[i]` vượt biên. Đổi thành `i < a.length`; mảng rỗng sẽ có `0` lượt nếu `a` khác `null`. Cần quyết định hợp đồng đối với `a == null` và thêm kiểm tra thích hợp.
4. Không. Để đi qua `if` đầu, `n >= 0`; do đó `n < 0` ở `if` thứ hai luôn sai.

</details>

## 10. Ghi nhớ khi đọc cảnh báo của công cụ Java

Khi gặp một cảnh báo, hãy xác định **biến nào** đang được đọc, **kiểu và miền giá trị** của nó, **định nghĩa nào** có thể đi tới vị trí đó, **lời gọi phương thức nào** đã thay đổi trạng thái, và **nhánh/vòng lặp nào** cho phép đi tới dòng được đánh dấu. Đọc cả đường đi mà công cụ cung cấp thay vì chỉ nhìn dòng báo lỗi.

Từ nền tảng này, bạn sẽ có thể hiểu sâu hơn cách công cụ dựng CFG, tính toán dữ liệu qua các cạnh, mô hình hóa vòng lặp bằng trạng thái trừu tượng và cân nhắc false positive trước khi quyết định sửa mã, thay đổi quy tắc hoặc tích hợp phân tích vào IDE, build và CI.
