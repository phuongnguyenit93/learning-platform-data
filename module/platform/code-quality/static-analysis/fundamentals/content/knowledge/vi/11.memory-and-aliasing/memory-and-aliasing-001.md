# Biến tham chiếu, đối tượng và vị trí bộ nhớ trong mô hình Java

## 1. Tại sao phân tích tĩnh cần mô hình bộ nhớ?

Xét chương trình Java ngắn:

```java
int a = 5;
int b = a;
a = 9;
System.out.println(b); // 5

int[] first = {5};
int[] second = first;
first[0] = 9;
System.out.println(second[0]); // 9
```

Ở hai ví dụ, đều có một phép gán từ biến này sang biến khác, nhưng hiệu quả khác nhau:

- Với `int`, phép gán sao chép **giá trị nguyên thủy**; thay đổi `a` không làm thay đổi `b`.
- Với `int[]`, phép gán sao chép **giá trị tham chiếu** đến một đối tượng mảng. Hai biến có thể dùng để truy cập **cùng một vị trí phần tử**. Vì vậy thay đổi qua `first[0]` có thể quan sát qua `second[0]`.

Một công cụ phân tích tĩnh muốn kiểm tra `NullPointerException`, tài nguyên chưa đóng, dữ liệu không tin cậy, tác dụng phụ của phương thức hoặc lỗi đồng thời phải biết **biến nào giữ tham chiếu nào** và **những biểu thức nào có thể truy cập cùng một vùng dữ liệu**.

Bài **“Biến tham chiếu, đối tượng và vị trí bộ nhớ trong mô hình Java”** thuộc chương **Bộ nhớ và alias** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần tìm hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java: từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật, nhận diện false positive, triển khai công cụ trong IDE, build và CI. Ở đây, trọng tâm là **mô hình bộ nhớ** làm nền cho các kiểu suy luận đó.

Sau bài học, bạn có thể:

1. Phân biệt **biến**, **giá trị tham chiếu**, **đối tượng**, **trường** và **vị trí lưu trữ**.
2. Vẽ được môi trường biến cục bộ và heap của một đoạn Java, rồi cập nhật mô hình sau từng phép gán.
3. Giải thích Java **truyền tham số bằng giá trị**, kể cả với tham chiếu đối tượng.
4. Phân biệt gán lại biến tham chiếu với sửa đối tượng; nhận biết sao chép nông và bất biến.
5. Dùng khái niệm **may-alias**, **must-alias** và **points-to** để suy luận về tác dụng phụ.
6. Hiểu **strong update** và **weak update** trong phân tích luồng dữ liệu trên heap.
7. Liên hệ mô hình tham chiếu với bytecode, cảnh báo nullness/taint/tài nguyên và các giới hạn của phân tích tĩnh.

## 2. Thuật ngữ: một biến không phải một đối tượng

Trong Java, cần tách rõ năm khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Biến (variable)** | Thực thể được đặt tên để giữ một giá trị, với kiểu và phạm vi xác định | `Box left`, `int count` |
| **Giá trị (value)** | Nội dung một biến/biểu thức tại một thời điểm | `7`, `true`, `null`, một tham chiếu |
| **Tham chiếu (reference)** | Giá trị dùng để chỉ tới một đối tượng hoặc mảng trong mô hình Java; có thể là `null` | Giá trị của `left` sau `left = new Box(7)` |
| **Đối tượng (object)** | Thực thể được tạo từ lớp hoặc mảng, có kiểu runtime và trạng thái riêng | Đối tượng `new Box(7)` |
| **Vị trí lưu trữ (location)** | Nơi một phép đọc/ghi tác động | Biến `left`, trường `box.value`, ô `array[0]` |

Thử đọc:

```java
Box left = new Box(7);
Box right = left;
```

Có **hai biến** `left` và `right`, nhưng ban đầu chỉ có **một đối tượng `Box`** được tạo bởi lệnh `new`. Mỗi biến giữ một bản sao của **giá trị tham chiếu tới cùng đối tượng**. Không có phép clone hay tạo đối tượng mới trong `right = left`.

**Tham chiếu Java không nên được mô tả như một địa chỉ bộ nhớ vật lý mà chương trình có thể tính toán bằng số học con trỏ.** Người viết Java không thao tác cộng/trừ tham chiếu như trong C; JVM có thể lựa chọn cách biểu diễn tham chiếu thực tế khác nhau. Trong các sơ đồ học tập, ta dùng nhãn `@O1` để biểu thị **danh tính đối tượng**, không khẳng định đó là địa chỉ thật.

### Biến kiểu nguyên thủy và biến kiểu tham chiếu

```java
int n = 42;           // Giá trị nguyên thủy 42
boolean ok = true;    // Giá trị nguyên thủy true
String label = "hi";  // Giá trị tham chiếu tới một String
int[] scores = {1, 2}; // Giá trị tham chiếu tới một đối tượng mảng
Object nothing = null; // Giá trị tham chiếu null, không chỉ tới đối tượng nào
```

Trong mô hình ngôn ngữ, giá trị primitive và giá trị tham chiếu khác nhau về hành vi gán. Nhưng câu khẳng định “mọi primitive luôn ở stack, mọi object luôn ở heap vật lý” là **quá đơn giản**: trường primitive cũng là thành phần trạng thái của đối tượng; JVM/JIT có thể dùng thanh ghi, tối ưu hóa phân bổ và thậm chí loại bỏ việc tạo đối tượng nếu hành vi quan sát được không đổi.

## 3. Mô hình trạng thái: môi trường biến và heap

Để theo dõi chương trình tuần tự, ta dùng mô hình:

```text
State = (pc, rho, H, S)

pc  : vị trí điều khiển đang thực hiện
rho : môi trường biến local và tham số trong frame hiện tại
H   : heap trừu tượng, lưu các đối tượng/mảng và trường/phần tử
S   : trạng thái trường static liên quan (tách riêng để minh họa)
```

Ký hiệu:

```text
rho(x) = 3
rho(ref) = @O1

H(@O1).value = 7
H(@A1)[0] = @O1
S(Counter.total) = 5
```

Giải thích:

- `rho(x) = 3`: biến local `x` có giá trị 3.
- `rho(ref) = @O1`: biến local `ref` giữ tham chiếu tới đối tượng ký hiệu `@O1`.
- `H(@O1).value = 7`: trường `value` của đối tượng đó là 7.
- `H(@A1)[0] = @O1`: ô đầu tiên của mảng `@A1` giữ tham chiếu tới `@O1`.
- `S(Counter.total) = 5`: trường static thuộc lớp liên quan có giá trị 5.

Đây là **mô hình khái niệm**, không phải cấu trúc dữ liệu nội bộ bắt buộc của HotSpot, `javac` hoặc một công cụ phân tích. Trong Java có thể có nhiều frame đang hoạt động, nhiều thread, và trạng thái lớp/đối tượng phức tạp hơn. Việc tách `S` khỏi `H` chỉ nhằm giúp người học phân biệt trường static với trường instance.

### Sơ đồ hai biến cùng chỉ một đối tượng

```text
Frame main (rho)                Heap (H)
┌─────────────────┐            ┌────────────────────┐
│ left  = @O1 ────┼───────────>│ @O1: Box           │
│ right = @O1 ────┼──────┐     │   value = 7        │
└─────────────────┘      └────>│   next  = null     │
                              └────────────────────┘
```

Các mũi tên vẽ từ hai biến đến cùng hộp nhằm thể hiện **chúng truy cập cùng một đối tượng**. Trong triển khai thật, tham chiếu là giá trị; hai biến không “nối” với nhau. Khi một biến bị gán lại, biến kia **không tự thay đổi**.

## 4. Bài Java hoàn chỉnh: theo dõi danh tính và alias

Tạo tệp `MemoryAliasLab.java`:

```java
public final class MemoryAliasLab {
    static final class Box {
        int value;
        Box next;

        Box(int value) {
            this.value = value;
        }
    }

    static void change(Box param) {
        param.value = 77;    // Sửa đối tượng được tham chiếu
        param = new Box(-1); // Chỉ gán lại tham số cục bộ
    }

    public static void main(String[] args) {
        int count = 10;
        int copied = count;
        count = 20;

        Box first = new Box(10);
        Box second = first;
        second.value = 12;

        Box third = new Box(99);
        first = third;

        Box[] slots = {second, third};
        Box[] alias = slots;
        alias[0].value = 20;
        alias[1] = new Box(50);

        change(second);

        System.out.println("count=" + count + ", copied=" + copied);
        System.out.println("first=" + first.value
            + ", second=" + second.value);
        System.out.println("third=" + third.value
            + ", slots[1]=" + slots[1].value);
        System.out.println("same array=" + (slots == alias));
    }
}
```

Biên dịch và chạy bằng JDK:

```bash
javac MemoryAliasLab.java
java MemoryAliasLab
```

Kết quả dự kiến:

```text
count=20, copied=10
first=99, second=77
third=99, slots[1]=50
same array=true
```

Trong ví dụ này, kết quả của `first`, `second` và `third` không phụ thuộc vào địa chỉ vật lý hay thứ tự giải phóng bộ nhớ: chúng được quyết định bởi **các phép gán tham chiếu và cập nhật trường**.

### Vết trạng thái của các đối tượng

Quy ước:

- `@O1` = `new Box(10)`.
- `@O2` = `new Box(99)`.
- `@O3` = `new Box(50)`.
- `@O4` = `new Box(-1)`, tạo trong `change`.
- `@A1` = mảng `new Box[] {second, third}`.

| Sau lệnh | `rho(first)` | `rho(second)` | `rho(third)` | Bộ nhớ liên quan |
| --- | --- | --- | --- | --- |
| `first = new Box(10)` | `@O1` | Chưa khai báo | Chưa khai báo | `@O1.value = 10` |
| `second = first` | `@O1` | `@O1` | Chưa khai báo | Không tạo thêm `Box` |
| `second.value = 12` | `@O1` | `@O1` | Chưa khai báo | `@O1.value = 12` |
| `third = new Box(99)` | `@O1` | `@O1` | `@O2` | `@O2.value = 99` |
| `first = third` | `@O2` | `@O1` | `@O2` | Heap không đổi |
| `slots = {second, third}` | `@O2` | `@O1` | `@O2` | `@A1[0]=@O1`, `@A1[1]=@O2` |
| `alias = slots` | `@O2` | `@O1` | `@O2` | `alias` và `slots` đều giữ `@A1` |
| `alias[0].value = 20` | `@O2` | `@O1` | `@O2` | `@O1.value = 20` |
| `alias[1] = new Box(50)` | `@O2` | `@O1` | `@O2` | `@A1[1] = @O3`; `@O2` vẫn là 99 |
| `change(second)` trở về | `@O2` | `@O1` | `@O2` | `@O1.value = 77` |

Các vị trí trong bảng là trạng thái **ngay sau lệnh tương ứng**, bỏ qua những frame đã kết thúc. Trước khi `change` trở về, tham số `param` ban đầu giữ `@O1`; phép ghi `param.value = 77` sửa `@O1`; rồi `param = new Box(-1)` chỉ làm `param` trỏ `@O4`, không làm `second` chuyển sang `@O4`.

### Chuyển trạng thái và điều cần ghi nhớ

```text
Ban đầu:
first ──> @O1 {value:10}

Sau second = first:
first  ─┐
        v
       @O1 {value:10}
        ^
second ─┘

Sau second.value = 12:
first  ─┐
        v
       @O1 {value:12}
        ^
second ─┘

Sau first = third:
first ──> @O2 {value:99} <── third
second ─> @O1 {value:12}
```

**Gán biến tham chiếu** cập nhật ánh xạ `rho`. **Ghi trường/phần tử mảng** cập nhật `H`. Phân biệt hai việc này là bước đầu để đọc đúng bất kỳ cảnh báo nào dựa vào thay đổi trạng thái đối tượng.

## 5. Phép gán, nhận diện và tính bằng nhau

Java cho phép gán một tham chiếu vào biến khác khi có phép chuyển kiểu phù hợp:

```java
Object item = new StringBuilder("abc");
StringBuilder builder = (StringBuilder) item;
builder.append("d");
System.out.println(item); // abcd
```

`item` và `builder` đang tham chiếu **cùng một `StringBuilder`**, nên sửa nội dung qua `builder` có thể thấy khi dùng `item`.

Phân biệt:

- **Đồng nhất đối tượng (`==`):** với hai tham chiếu, kiểm tra chúng có cùng giá trị tham chiếu hay không (hoặc cùng `null`).
- **Bằng nhau theo giá trị (`equals`):** là phương thức; ý nghĩa phụ thuộc cách lớp triển khai. Nhiều lớp so sánh nội dung thay vì danh tính.
- **Kiểu tĩnh:** kiểu do trình biên dịch biết tại biểu thức/biến; chưa chắc là kiểu runtime thực của đối tượng.

Ví dụ:

```java
StringBuilder a = new StringBuilder("same");
StringBuilder b = new StringBuilder("same");
StringBuilder c = a;

System.out.println(a == b); // false: hai đối tượng khác nhau
System.out.println(a == c); // true: cùng đối tượng
```

Lưu ý ví dụ này dùng `StringBuilder`, không dựa vào cách JVM chia sẻ chuỗi literal. Với `String`, tính bất biến và cơ chế intern có thể khiến người học hiểu sai nếu suy luận chỉ bằng `==`; muốn so sánh nội dung chuỗi, dùng `equals` khi thích hợp.

### `null` là giá trị tham chiếu, không phải đối tượng

```java
Box missing = null;
// missing.value = 1; // Nếu thực thi: NullPointerException
```

`null` không có trường để truy cập. Trong mô hình heap, `rho(missing) = null` không có nghĩa “trỏ tới một đối tượng null”.

Phân tích nullness thường phân biệt:

```text
NULL       : chắc chắn null
NON_NULL   : chắc chắn khác null
MAYBE_NULL : có thể null hoặc khác null
⊥          : không có trạng thái reachable trong mô hình
```

Nếu `rho(x)` là `MAYBE_NULL`, công cụ có lý do cảnh báo dereference, nhưng chưa chứng minh được có đầu vào thực tế khiến `x` bằng `null`.

## 6. Lưu trữ trên stack, heap và các trường static: hiểu đúng mức trừu tượng

Mô hình Java thường minh họa:

| Loại dữ liệu | Ví dụ | Điều nên mô hình hóa |
| --- | --- | --- |
| Biến local kiểu primitive | `int n = 3` | Giá trị `n` trong frame |
| Biến local kiểu tham chiếu | `Box box = ...` | Tham chiếu có thể là `null` hoặc chỉ một đối tượng |
| Trường instance primitive | `box.value` | Một ô dữ liệu thuộc đối tượng mà `box` trỏ tới |
| Trường instance tham chiếu | `box.next` | Một ô chứa tham chiếu tới đối tượng khác hoặc `null` |
| Phần tử mảng | `boxes[i]` | Ô thứ `i` của đối tượng mảng |
| Trường static | `Store.global` | Trạng thái thuộc lớp, không thuộc một instance cụ thể |

**Không nên đồng nhất các vị trí này với địa chỉ RAM thực tế.** Stack frame và heap là khái niệm phù hợp để lý giải ngữ nghĩa; JVM có thể tối ưu hóa cách lưu thực tế mà vẫn bảo toàn hành vi quan sát được. Một đối tượng được tạo trong một phương thức không nhất thiết tồn tại dưới hình thức cấp phát heap vật lý độc lập khi đã được JIT tối ưu hóa.

### Vị trí lưu trữ là đích của phép gán

```java
Box box = new Box(1);
Box other = box;

box = new Box(2);   // Ghi vào biến local box
other.value = 3;    // Ghi vào trường value của đối tượng cũ
```

Sau đó:

```text
rho(box)       = @O2
rho(other)     = @O1
H(@O1).value   = 3
H(@O2).value   = 2
```

Khi nhìn một câu lệnh trong phân tích tĩnh, hỏi: **vế trái biểu thị location nào?** Với `box = ...`, đó là biến local; với `other.value = ...`, đó là trường của một đối tượng. Công cụ còn phải đánh giá vế phải, khả năng ngoại lệ, kiểu và các tác dụng phụ trong quá trình tính biểu thức.

## 7. Mảng là đối tượng: có hai cấp alias khác nhau

Giả sử:

```java
Box original = new Box(5);
Box[] left = {original};
Box[] right = left;

right[0].value = 8;   // Sửa đối tượng Box
right[0] = new Box(9); // Sửa ô mảng
```

Hai phép ghi khác hẳn nhau:

1. `right[0].value = 8`: đọc tham chiếu `@O1` từ phần tử mảng rồi ghi `H(@O1).value = 8`.
2. `right[0] = new Box(9)`: tạo `@O2` và ghi `H(@A1)[0] = @O2`. Đối tượng `@O1` không bị thay đổi bởi riêng phép gán phần tử này.

Vì `left` và `right` là alias của mảng `@A1`, khi đọc `left[0]` sau bước 2 sẽ thấy đối tượng mới `@O2`. Nhưng biến `original` vẫn tham chiếu `@O1` và `original.value` là 8.

### Sao chép nông (shallow copy)

```java
Box[] source = {new Box(4)};
Box[] copy = source.clone();

System.out.println(source == copy);       // false
System.out.println(source[0] == copy[0]); // true

copy[0].value = 11;
System.out.println(source[0].value);      // 11
```

`clone()` của một mảng tạo **đối tượng mảng mới**, nhưng nếu phần tử là tham chiếu thì các **tham chiếu phần tử được sao chép**, không tự động clone đối tượng nằm bên trong. Vì thế có thể không còn alias ở **cấp mảng** nhưng vẫn có alias ở **cấp đối tượng phần tử**.

Nguyên tắc tương tự thường áp dụng cho việc sao chép cấu trúc chứa tham chiếu như `new ArrayList<>(oldList)`: tạo danh sách mới không đồng nghĩa tạo bản sao sâu của mọi phần tử. Deep copy phải được thiết kế rõ ràng theo cấu trúc và yêu cầu nghiệp vụ.

## 8. Java truyền tham số bằng giá trị, kể cả với đối tượng

Một ngộ nhận phổ biến là “Java truyền đối tượng bằng tham chiếu”. Chính xác hơn: Java **truyền mọi tham số bằng giá trị**. Khi đối số có kiểu tham chiếu, **giá trị tham chiếu** được sao chép vào biến tham số của phương thức được gọi.

```java
static void reassign(Box param) {
    param = new Box(100);
}

static void mutate(Box param) {
    param.value = 100;
}

static void example() {
    Box caller = new Box(1);
    reassign(caller);
    System.out.println(caller.value); // 1
    mutate(caller);
    System.out.println(caller.value); // 100
}
```

Sơ đồ frame khi vào `reassign`:

```text
Frame caller: caller -> @O1 {value:1}
Frame callee: param  -> @O1 {value:1}
```

Sau `param = new Box(100)`, chỉ tham số trong frame callee giữ `@O2`. Biến `caller` vẫn giữ `@O1`. Còn với `mutate`, cả hai frame giữ tham chiếu `@O1`, và phép ghi trường cập nhật `H(@O1).value` nên caller quan sát thay đổi.

### Vì sao điều này quan trọng trong phân tích liên thủ tục?

Phép gọi:

```java
update(account);
int balance = account.balance;
```

có thể sửa `account.balance` ngay cả khi không có câu lệnh `account = ...` sau lời gọi. Để xác định giá trị có thể có của `balance`, analyzer cần một **mô hình tác dụng phụ của phương thức** hoặc phân tích nội dung `update`, kể cả khả năng nó sửa đối tượng qua tham số, trường static hoặc một đường alias khác.

Một **summary** liên thủ tục có thể ghi “phương thức có thể sửa trường `balance` của đối tượng được tham số thứ nhất trỏ tới”, thay vì phân tích lại toàn bộ thân hàm ở mỗi nơi gọi.

## 9. `final` không nhất thiết có nghĩa đối tượng bất biến

```java
final Box box = new Box(2);
box.value = 3;  // Hợp lệ
// box = new Box(4); // Lỗi biên dịch: gán lại biến final
```

`final` trên **biến tham chiếu** cấm gán lại biến đó sau khi đã được gán hợp lệ; nó không tự khóa các trường của đối tượng. Phân biệt:

- **Final reference:** tham chiếu trong biến hoặc trường được ràng buộc theo quy tắc `final`.
- **Immutable object:** API/trạng thái đối tượng không cho phép thay đổi các thuộc tính quan sát được sau khi tạo.
- **Unmodifiable view:** hạn chế thao tác qua một giao diện nhất định; chưa chắc ngăn sửa từ alias khác tới đối tượng nền.

Ví dụ:

```java
final java.util.List<String> names = new java.util.ArrayList<>();
names.add("Lan"); // Hợp lệ: tham chiếu final, danh sách mutable
```

`String` là kiểu có nội dung bất biến trong sử dụng Java thông thường, còn `StringBuilder` có thể thay đổi nội dung. Khi phân tích side effects, không thể suy luận bất biến chỉ từ tên biến, từ modifier `final` hoặc từ việc một tham chiếu chưa bị gán lại.

## 10. Alias là gì? May-alias, must-alias và no-alias

**Alias** xảy ra khi hai biểu thức tham chiếu có thể truy cập **cùng một đối tượng hoặc vị trí bộ nhớ**. Trong một lần chạy cụ thể, hai tham chiếu hoặc trỏ cùng một đối tượng, hoặc không.

Nhưng phân tích tĩnh phải xét **nhiều đầu vào và đường đi**:

```java
Box first = new Box(1);
Box second = new Box(2);
Box selected = flag ? first : second;
```

Tại dòng kế tiếp:

- `selected` **có thể alias** `first` nếu `flag` đúng.
- `selected` **có thể alias** `second` nếu `flag` sai.
- `first` và `second` **không alias** nhau vì hai lệnh `new` tạo hai đối tượng khác nhau trong lần thực thi này.
- Không thể nói `selected` **phải alias** `first` trên tất cả đường đi khi `flag` chưa biết.

| Quan hệ | Cách đọc trong một chương trình đang phân tích | Ví dụ |
| --- | --- | --- |
| **Must-alias** | Mọi trạng thái hợp lệ đang xét đều khiến hai biểu thức chỉ cùng đối tượng/vị trí | `Box b = a;` và chưa có thay đổi hai tham chiếu trước khi so |
| **May-alias** | Có ít nhất một trạng thái hợp lệ mà hai biểu thức chỉ cùng đối tượng/vị trí | `selected` với `first` |
| **No-alias** | Không có trạng thái hợp lệ nào khiến chúng chỉ cùng đối tượng/vị trí | Hai đối tượng khác nhau được `new` riêng và chưa bị gán lại như ví dụ |

**“Không chứng minh được alias” không đồng nghĩa “đã chứng minh không alias”.** Công cụ bảo thủ thường giữ may-alias khi thiếu thông tin về đường gọi, reflection, trường hoặc kiểu runtime.

### Đối tượng với vị trí trường

Hai biểu thức `a.value` và `b.value` là alias của **cùng vị trí trường** nếu `a` và `b` trỏ cùng instance và cùng trường `value`. Nhưng hai trường `a.left` và `a.right` **khác vị trí lưu trữ** dù giá trị tham chiếu được chứa trong chúng có thể cùng trỏ tới một đối tượng khác.

Đây là sự phân biệt giữa **alias của base object**, **alias của field location**, và **alias của giá trị được lưu trong field**.

## 11. Points-to analysis: mô hình hóa tham chiếu đến các đối tượng nào

Phân tích **points-to** thường gắn với mỗi biến/biểu thức tham chiếu một tập các đối tượng trừu tượng mà nó **có thể** trỏ tới:

```text
Pt(first)    = {@O1}
Pt(second)   = {@O2}
Pt(selected) = {@O1, @O2}
```

Ký hiệu `@O1`, `@O2` ở đây là **abstract objects**. Chúng có thể đại diện một đối tượng cụ thể hoặc **nhiều đối tượng runtime** tùy kỹ thuật trừu tượng hóa. Ví dụ một bộ phân tích đơn giản dùng **allocation-site abstraction**: mọi đối tượng được tạo từ cùng một vị trí `new` có thể bị gộp dưới một nhãn.

Từ points-to sets:

- Nếu `Pt(x) ∩ Pt(y) = ∅` và tập points-to được tính **bao phủ an toàn**, có thể suy ra **không alias**.
- Nếu giao khác rỗng, chỉ có thể kết luận **có thể alias** theo mô hình; chưa chứng minh một đầu vào thực sự tạo alias.
- Nếu `Pt(x) = Pt(y) = {@O1}`, điều đó **chưa đủ để kết luận must-alias một đối tượng runtime** nếu `@O1` là abstract location có thể đại diện nhiều instance khác nhau; còn phải xem độ chính xác của mô hình và thông tin đường đi.

### Ví dụ allocation-site abstraction trong vòng lặp

```java
java.util.List<Box> boxes = new java.util.ArrayList<>();
for (int i = 0; i < 3; i++) {
    boxes.add(new Box(i)); // Cùng một vị trí cú pháp "new"
}
```

Khi chạy, vòng lặp tạo **ba đối tượng Box khác nhau**. Nhưng một points-to analysis chỉ phân biệt theo vị trí cấp phát có thể gộp chúng thành một abstract object `@AllocBox`. Nếu giả định “nhãn trùng nghĩa là chắc chắn cùng object”, analyzer sẽ đưa ra suy luận sai.

Các phân tích chính xác hơn có thể phân biệt theo context, object sensitivity, vòng lặp hoặc các thuộc tính phân bổ khác, nhưng cần cân nhắc chi phí.

## 12. Strong update và weak update trên heap

Một phép gán local `x = 4` thường có thể thay thế chính xác giá trị cũ của `x` trong trạng thái hiện tại. Với **trường của đối tượng**, sự việc khó hơn nếu receiver có thể trỏ tới nhiều đối tượng.

Xét:

```java
Box a = new Box(1);
Box b = new Box(2);
Box target = flag ? a : b;
target.value = 10;
```

Với đầu vào cụ thể:

- Nếu `flag == true`: `a.value` đổi thành 10, `b.value` vẫn là 2.
- Nếu `flag == false`: `b.value` đổi thành 10, `a.value` vẫn là 1.

Nếu `Pt(target) = {@O1, @O2}` và công cụ không tách đường, nó không được coi **cả hai** đối tượng chắc chắn mang giá trị 10. Mỗi đối tượng chỉ **có thể** bị sửa.

### Strong update (cập nhật mạnh)

Nếu biết phép ghi tác động tới **chính xác một vị trí cụ thể** trong mọi trạng thái đang xét (và có đủ thông tin để thay thế phần trạng thái lưu tại vị trí đó), analyzer có thể bỏ giá trị cũ:

```text
Trước: H(@O1).value = {1}
Ghi:   definitely @O1.value = 10
Sau:   H'(@O1).value = {10}
```

### Weak update (cập nhật yếu)

Nếu phép ghi **có thể** tác động tới vị trí `@O1.value` nhưng cũng có thể tác động vị trí khác, analyzer cần giữ khả năng giá trị cũ:

```text
Trước:
  H(@O1).value = {1}
  H(@O2).value = {2}

Ghi: target.value = 10, Pt(target) = {@O1, @O2}

Sau (xấp xỉ không nhạy theo đường đi):
  H'(@O1).value = {1,10}
  H'(@O2).value = {2,10}
```

Nếu dùng miền khoảng, `{1,10}` có thể được biểu diễn là `[1,10]` và `{2,10}` thành `[2,10]`, làm mất thêm độ chính xác.

**Lưu ý:** kể cả points-to set là singleton, strong update chưa chắc an toàn nếu abstract object tóm tắt **nhiều object runtime**. Chỉ strong update khi thật sự chứng minh được vị trí trừu tượng đang thay thế tương ứng một ô chắc chắn bị ghi, không đơn thuần khi thấy một tên nhãn duy nhất.

## 13. Phân tích luồng dữ liệu dựa trên heap và điều kiện nhánh

Xét một đoạn dễ gây suy luận sai:

```java
static int readAfterChange(Box a, Box b) {
    if (a == null || b == null) {
        return 0;
    }
    a.value = 5;
    return b.value;
}
```

Điều kiện đầu hàm đảm bảo **`a` và `b` khác `null`** sau early return, nhưng không đảm bảo chúng **khác đối tượng**:

- Nếu `a == b`, giá trị trả về là 5.
- Nếu `a != b`, giá trị trả về là giá trị của `b.value` trước phép ghi (giả sử không có can thiệp đồng thời).

Tại `return b.value`, phân tích chính xác cần theo dõi quan hệ alias. Một phân tích nullness tốt vẫn có thể thiếu độ chính xác về giá trị trường nếu nó không có points-to/call effects.

### CFG, heap và lattice

Trên CFG, mỗi nút có thể truyền một trạng thái trừu tượng:

```text
IN[n]  = join(OUT[p]) của các predecessor p
OUT[n] = Transfer(n, IN[n])
```

Trong trạng thái này có thể tồn tại:

```text
rho#(a) = NON_NULL
rho#(b) = NON_NULL
Pt(a)   = {@O1, @O2}
Pt(b)   = {@O2}
H#(@O2).value = [0,100]
```

Hàm chuyển của `a.value = 5` phải cập nhật các **ô heap có thể bị ghi**. Nếu không biết chính xác `a` chỉ tới một object cụ thể, nó có thể cần weak update `@O2.value`. Sau đó đọc `b.value` phải lấy thông tin từ đúng các abstract objects trong `Pt(b)`.

Ở điểm nhập hai nhánh, phép `join` có thể làm mất thông tin rằng một alias chỉ tồn tại khi một điều kiện nào đó đúng. Vì vậy, một cảnh báo có thể là **false positive do abstraction**, nhưng chỉ được kết luận khi có chứng cứ về điều kiện và đường đi thực tế.

## 14. Các nguồn bất định: dynamic dispatch, ngoại lệ và tính thoát

Đối tượng Java có thể đi qua nhiều nơi:

```java
interface Action {
    void apply(Box box);
}

static void run(Action action, Box box) {
    action.apply(box);
    System.out.println(box.value);
}
```

Ở đây `action.apply(box)` có thể gọi các triển khai `Action` khác nhau. Một implementation có thể:

- Không sửa `box`;
- Sửa `box.value`;
- Gán `box.next` tới đối tượng khác;
- Ném ngoại lệ trước khi dòng `println` chạy.

Phân tích liên thủ tục phải xem **những đích gọi khả dĩ**, summary, classpath và quan hệ alias. Không thể suy luận từ kiểu interface đơn giản rằng `box.value` giữ nguyên sau lời gọi.

### Escape analysis

**Escape** nghĩa là đối tượng có thể được truy cập vượt ra khỏi phạm vi đang xét, chẳng hạn thông qua trường static, giá trị trả về, cấu trúc dùng chung hoặc một lời gọi không được mô hình hóa đủ.

```java
static Box global;

static Box makeBox() {
    Box local = new Box(7);
    global = local;       // Đối tượng thoát ra qua trường static
    return local;        // Đồng thời có thể được caller giữ tham chiếu
}
```

Nếu một đối tượng được chứng minh không escape khỏi vùng/phương thức liên quan, một optimizer hoặc analyzer có thể tận dụng thông tin đó để giảm phạm vi alias có thể xảy ra. Nhưng **không escape không tự động đồng nghĩa không có alias**: hai biến local vẫn có thể tham chiếu cùng đối tượng.

### Garbage collection và reachability

Nếu không còn tham chiếu phù hợp từ tập gốc truy cập của JVM đến một đối tượng, đối tượng có thể trở thành **đối tượng đủ điều kiện được thu gom**, tùy tình trạng runtime. Điều đó **không hứa hẹn** garbage collector sẽ chạy ngay hoặc một đối tượng được giải phóng ở một thời điểm chính xác.

```java
Box x = new Box(1);
x = new Box(2);
```

Sau phép gán thứ hai, đối tượng `new Box(1)` có thể không còn reachable nếu không có đường tham chiếu khác tới nó. Nhưng analyzer không được mặc định “gán lại `x` xóa đối tượng cũ”: đối tượng cũ **có thể vẫn được tham chiếu qua alias khác**. Chu trình tham chiếu cũng không tự khiến hai đối tượng không thể được thu gom trong mô hình GC theo reachability.

## 15. Bytecode Java biểu diễn các phép đọc/ghi như thế nào?

Khi biên dịch, Java được chuyển thành các thao tác trên **local variable slots**, operand stack và đối tượng JVM. Một số nhóm lệnh tiêu biểu:

| Ý nghĩa | Opcode JVM thường thấy |
| --- | --- |
| Nạp/ghi biến local kiểu tham chiếu | `aload` / `astore` |
| Nạp/ghi biến local kiểu `int` | `iload` / `istore` |
| Tạo instance | `new`, thường kèm `dup` và `invokespecial` để gọi constructor |
| Đọc/ghi trường instance | `getfield` / `putfield` |
| Đọc/ghi trường static | `getstatic` / `putstatic` |
| Đọc/ghi phần tử mảng tham chiếu | `aaload` / `aastore` |
| Đọc/ghi phần tử mảng `int[]` | `iaload` / `iastore` |
| So sánh hai tham chiếu | Nhóm `if_acmp...` |

Để xem bytecode của ví dụ:

```bash
javac -g MemoryAliasLab.java
javap -c -p -l MemoryAliasLab
```

**Phân tích bytecode** không phụ thuộc vào tên biến local đã xuất hiện trong source: tên có thể được ghi trong `LocalVariableTable` khi có debug metadata, nhưng slot nạp/ghi, phép đọc/ghi trường và phần tử vẫn là các thao tác của JVM. Công cụ phải tái dựng các luồng tham chiếu từ các opcode, operand stack và CFG.

Một static analyzer chạy trên **AST/source** có thể nhìn trực tiếp biểu thức `right[0].value` và các symbol của mã nguồn; analyzer chạy trên **bytecode** thấy các bước nạp local, đọc phần tử, rồi ghi trường. Cả hai vẫn phải giải cùng câu hỏi **“vị trí heap nào đang bị đọc/ghi?”**.

## 16. Tác động đến nullness, tài nguyên và an toàn dữ liệu

### 16.1. Nullness qua alias

```java
static int lengthOfField(Box a, Box b) {
    if (a == null || b == null) {
        return 0;
    }
    return b.next.value;
}
```

Điều kiện chỉ kiểm tra `a` và `b` khác `null`. Nó **không kiểm tra `b.next`**. Nếu `b.next == null`, phép `b.next.value` sẽ ném `NullPointerException`. Một analyzer phân tích theo trường cần phân biệt trạng thái của **base reference `b`** với **trường tham chiếu `b.next`**.

### 16.2. Tài nguyên dùng chung

```java
java.io.InputStream first = source;
java.io.InputStream second = first;
first.close();
int byteValue = second.read(); // Có thể không còn dùng được
```

`first` và `second` có thể trỏ tới **cùng đối tượng stream**. Đóng tài nguyên qua `first` tác động đến đối tượng, không chỉ tên biến. `read()` sau `close()` phụ thuộc hợp đồng của loại stream cụ thể; một quy tắc phát hiện dùng tài nguyên sau khi đóng phải dựa trên API và trạng thái tài nguyên, không chỉ tên biến.

### 16.3. Taint và dữ liệu có thể thay đổi

```java
static void appendUntrusted(
        StringBuilder target,
        String userInput) {
    target.append(userInput);
}

static String buildMessage(String userInput) {
    StringBuilder message = new StringBuilder("prefix:");
    StringBuilder alias = message;
    appendUntrusted(alias, userInput);
    return message.toString();
}
```

Nếu `userInput` là dữ liệu không tin cậy, nội dung đối tượng `StringBuilder` có thể bị nhiễm taint sau lời gọi `append`. `message` quan sát thay đổi đó vì nó alias với `alias`. Một phân tích bảo mật chỉ theo dõi phép gán biến mà không theo dõi **nội dung đối tượng mutable và tác dụng phụ liên thủ tục** có thể bỏ sót đường truyền dữ liệu tới sink.

Việc giá trị được trả về có nguy cơ hay không còn phụ thuộc **sink cụ thể** và cách dữ liệu được sử dụng (SQL, HTML, lệnh hệ thống...). Taint không có nghĩa mọi chuỗi đầu vào tự động gây lỗ hổng.

## 17. Lưu ý về đa luồng và Java Memory Model

Các bảng vết ở trên giả định thực thi tuần tự, không có can thiệp từ thread khác. Trong chương trình đa luồng, nhiều thread có thể giữ tham chiếu tới **cùng đối tượng**:

```java
final class Counter {
    int value;

    void increment() {
        value++; // Đọc + cộng + ghi; không phải thao tác nguyên tử
    }
}
```

Nếu hai thread cùng gọi `increment()` lên cùng một `Counter` mà không đồng bộ, có thể xảy ra **data race** và **lost update**. Khi ấy không đủ để xem từng thread như một vết đơn tuần tự; cần xét Java Memory Model, quan hệ happens-before, visibility và khả năng xen kẽ thực thi.

`volatile` có quy tắc về visibility và thứ tự truy cập, nhưng không tự khiến `value++` trở thành thao tác tăng nguyên tử. Khi yêu cầu cập nhật đồng thời an toàn, có thể dùng khóa hoặc API nguyên tử phù hợp, ví dụ `AtomicInteger.incrementAndGet()`.

**Alias analysis** hữu ích để nhận diện khả năng cùng truy cập một object, nhưng **may-alias không tự chứng minh data race**: còn cần hai truy cập xung đột, khả năng đồng thời, thứ tự đồng bộ và đường đi khả thi.

## 18. Những đánh đổi của phân tích heap và alias

Các bộ phân tích có thể chọn:

| Chiều phân tích | Chính xác hơn khi... | Chi phí/giới hạn thường gặp |
| --- | --- | --- |
| **Flow-sensitive** | Phân biệt tham chiếu/trường trước và sau từng lệnh | Phải theo CFG và trạng thái nhiều nút |
| **Flow-insensitive** | Gộp các gán theo toàn phạm vi, không giữ thứ tự | Rẻ hơn nhưng có thể tạo may-alias dư |
| **Context-sensitive** | Phân biệt các lời gọi cùng hàm từ caller/ngữ cảnh khác nhau | Nhiều summary/trạng thái hơn |
| **Object-sensitive** | Tách một số ngữ cảnh của lời gọi dựa trên đối tượng nhận | Cần cân đối độ sâu và ngân sách |
| **Field-sensitive** | Phân biệt `obj.a`, `obj.b` thay vì gộp toàn đối tượng | Tập vị trí heap lớn hơn |
| **Array-sensitive** | Phân biệt một số phần tử/chỉ số mảng | Chỉ số động và mảng lớn khó mô hình hóa |
| **Path-sensitive** | Giữ quan hệ alias theo điều kiện nhánh | Bùng nổ số đường đi |

Không nên kết luận một công cụ “kém” chỉ vì nó phát cảnh báo may-alias. Một phân tích **bảo thủ** có thể chủ đích báo thừa khi không đủ thông tin để loại trừ trường hợp nguy hiểm; ngược lại, giới hạn classpath hoặc mô hình lời gọi thiếu có thể khiến nó bỏ sót lỗi.

Trong các phân tích lớn, công cụ thường dùng heap abstraction dựa trên allocation sites, context, summary, điểm cố định của luồng dữ liệu và chiến lược hợp nhất. Những lựa chọn ấy khác nhau giữa công cụ, phiên bản và loại quy tắc.

## 19. Cách đọc cảnh báo liên quan tới bộ nhớ trong IDE, build, CI

Khi thấy “possible null dereference”, “resource closed”, “field may be modified”, “tainted value” hoặc cảnh báo lỗi chia sẻ đối tượng, hãy kiểm tra:

1. **Vị trí dùng nguy hiểm là gì?** Biến, trường hay phần tử mảng nào đang được đọc/ghi?
2. **Giá trị tham chiếu nào đi tới vị trí đó?** Có thể `null` không? Những đường gán và nhánh nào đi tới đây?
3. **Ai khác có thể alias với vị trí ấy?** Tham số, biến local khác, trường static, thành phần collection hoặc object khác có tham chiếu cùng mục tiêu không?
4. **Có lời gọi thay đổi heap trước đó?** Kiểm tra implementation/summary của hàm, đích gọi đa hình và ngoại lệ có thể xảy ra.
5. **Có sự khác biệt giữa source và bytecode đang quét?** Bytecode cũ, generated code, JDK, classpath hoặc annotation processor có thể làm báo cáo khác.
6. **Có bằng chứng tái hiện hoặc loại trừ không?** Test biên, bất biến, hợp đồng API và đường đi cụ thể quan trọng hơn việc chỉ thấy cùng tên biến.

Ví dụ, nếu công cụ nói `b.value` “có thể đã thay đổi”, trong khi người review không thấy `b.value = ...`, hãy tìm phép ghi qua `a.value` hoặc qua một phương thức nhận `a` mà `a` **may-alias** `b`. Nếu đã chứng minh hai đối tượng không thể alias trong đường đang xét, cảnh báo có thể là false positive; nhưng hãy ghi rõ cơ sở chứng minh.

| Nơi sử dụng | Cách áp dụng | Thông tin để tái lập kết quả |
| --- | --- | --- |
| **IDE** | Xem call hierarchy, kiểu/symbol, đường dùng biến và cảnh báo sau chỉnh sửa | Phiên bản plugin, rule, phạm vi mã đang mở |
| **Build cục bộ** | Chạy phân tích theo quy trình của dự án sau biên dịch khi công cụ yêu cầu | JDK, dependency, classpath, plugin, cấu hình |
| **CI** | Lưu báo cáo cùng commit, so cảnh báo mới với baseline | Commit, bản build, version analyzer, rule set |

SpotBugs thường phân tích bytecode Java; PMD có các quy tắc dựa trên mã nguồn/AST và khả năng phân giải kiểu; Error Prone gắn với quá trình biên dịch. **Không giả định** mọi quy tắc của các công cụ đều dùng cùng thuật toán points-to hoặc cùng độ nhạy alias. Khi so sánh hai kết quả, hãy kiểm tra version và dữ liệu đầu vào thực tế.

Đừng đánh dấu một cảnh báo là **false positive** chỉ vì không có câu lệnh gán vào biến cùng tên; chính **đối tượng được chia sẻ** mới có thể bị thay đổi.

## 20. Bài thực hành tổng hợp

### Bài A — Vẽ frame và heap

Với `MemoryAliasLab` ở mục 4:

1. Ghi `rho(first)`, `rho(second)` và `rho(third)` sau mỗi phép gán.
2. Ghi `H(@O1).value` và `H(@O2).value` sau `second.value = 12` và sau `first = third`.
3. Giải thích vì sao `first.value` cuối cùng là 99, còn `second.value` là 77.
4. Tìm thời điểm `first` và `second` là must-alias; thời điểm chúng không còn alias.

### Bài B — Hai cấp alias của mảng

Với `slots` và `alias` trong `MemoryAliasLab`:

1. `slots == alias` có đúng không?
2. Sau `alias[1] = new Box(50)`, `third.value` có đổi không?
3. Nếu tạo `Box[] copied = slots.clone()`, quan hệ giữa `slots` và `copied` là gì? Quan hệ giữa `slots[0]` và `copied[0]` là gì?
4. Nếu sửa `copied[0].value`, `second.value` có thể thay đổi không? Giải thích qua object identity.

### Bài C — Theo dõi lời gọi phương thức

Với `reassign` và `mutate` ở mục 8:

1. Lập frame caller và frame callee tại thời điểm gọi.
2. Đánh dấu phép gán nào sửa biến local, phép nào sửa heap.
3. Dự đoán giá trị trước khi chạy.
4. Giải thích vì sao câu “Java truyền tham chiếu theo tham chiếu” dễ gây hiểu sai.

### Bài D — Points-to, may-alias và cập nhật yếu

Xét:

```java
Box a = new Box(1);
Box b = new Box(2);
Box t = flag ? a : b;
t.value = 7;
```

Hãy ghi `Pt(t)`, xác định các cặp may-alias/must-alias trong từng nhánh, rồi tính các **tập giá trị có thể có** của `a.value` và `b.value` sau phép ghi khi chưa biết `flag`.

**Đối chiếu:** `Pt(t) = {@O1,@O2}`; `a.value ∈ {1,7}`, `b.value ∈ {2,7}` nếu gộp cả hai nhánh. Không được suy ra cả `a.value` lẫn `b.value` đều chắc chắn là 7.

### Bài E — Cảnh báo null và alias

Với `readAfterChange` ở mục 13:

1. Chứng minh sau early return, `a` và `b` là non-null.
2. Liệt kê hai khả năng `a == b` và `a != b`.
3. Giải thích những kết quả có thể của `return b.value`.
4. Nêu vì sao chỉ có nullness analysis không đủ để kết luận giá trị đọc.

### Bài F — Kiểm chứng một cảnh báo công cụ

Chọn **một cảnh báo thật sự xuất hiện** trên mã Java trong dự án liên quan đến null, tài nguyên, alias hoặc thay đổi trạng thái đối tượng. Ghi tên công cụ, version, rule ID, commit và đường dẫn file. Sau đó cung cấp:

| Mục | Thông tin cần chứng minh |
| --- | --- |
| Đích đọc/ghi | Biến, trường hoặc phần tử cụ thể |
| Quan hệ tham chiếu | Có hoặc không có may-alias; giả định points-to |
| Đường đi | Những nhánh/lời gọi có thể đưa đến vị trí nguy hiểm |
| Bằng chứng | Test tái hiện, API contract hoặc bất biến loại trừ |
| Kết luận | `true positive`, `false positive` hoặc `needs investigation` |

Nếu công cụ không có cảnh báo liên quan, ghi nhận kết quả quét và cấu hình, **không bịa rule ID hoặc kết luận công cụ đã chứng minh an toàn**.

### Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| Phân biệt location/value | Biết `rho(x)`, `H(@O).field` và phần tử mảng là những thực thể khác nhau |
| Đúng về gán tham chiếu | Giải thích được `b = a` không clone đối tượng |
| Mô hình alias | Vẽ được hai biến tham chiếu cùng object và gán lại một biến |
| Java pass-by-value | Tách được thay đổi tham số và thay đổi trạng thái object |
| Points-to | Tính được tập abstract objects và hiểu giới hạn allocation-site |
| Heap update | Phân biệt được strong update và weak update |
| Cảnh báo tĩnh | Có đường đi, đối tượng/vị trí bị ảnh hưởng, bằng chứng và cấu hình quét |

## 21. Các ngộ nhận thường gặp

1. **“Biến tham chiếu chứa cả đối tượng.”** Không: biến chứa giá trị tham chiếu; trạng thái của đối tượng thuộc vùng dữ liệu đối tượng.
2. **“`b = a` tạo bản sao sâu.”** Không: nó sao chép giá trị tham chiếu.
3. **“Nếu gán lại `a` thì `b` cũng đổi vì hai biến alias.”** Không: hai biến riêng; chỉ các ghi vào object được chia sẻ có thể quan sát qua cả hai.
4. **“Java truyền đối tượng bằng reference theo cách caller bị đổi biến.”** Java truyền tham số bằng giá trị; chỉ object được chia sẻ mới có thể bị sửa.
5. **“`final Box` khiến mọi trường của Box không đổi.”** `final` trên biến cấm gán lại tham chiếu, không đảm bảo object bất biến.
6. **“`clone` một mảng tham chiếu clone luôn mọi phần tử.”** Không: đây là shallow copy ở cấp phần tử.
7. **“Points-to sets có giao nghĩa là chắc chắn có alias.”** Chỉ là may-alias, có thể do xấp xỉ của mô hình.
8. **“Một abstract allocation site luôn là đúng một instance runtime.”** Không: một vị trí `new` có thể chạy nhiều lần.
9. **“Ghi qua một reference chỉ ảnh hưởng tên reference ấy.”** Sai với ghi trường, ô mảng hoặc object mutable có alias.
10. **“Không tìm thấy gán trực tiếp vào `b.value` nghĩa là `b.value` bất biến.”** Lời gọi hoặc alias có thể ghi cùng vị trí.
11. **“Mọi object Java chắc chắn hiện diện như một khối heap RAM riêng.”** JVM có thể tối ưu hóa biểu diễn miễn bảo toàn ngữ nghĩa quan sát được.
12. **“May-alias chứng minh có data race.”** Chưa đủ: cần kiểm tra truy cập đồng thời và đồng bộ.

## 22. Câu hỏi tự kiểm tra cuối bài

1. Với `Box a = new Box(1); Box b = a;`, có bao nhiêu biến local, bao nhiêu đối tượng `Box` được tạo và các tham chiếu đang trỏ tới đâu?
2. Sau `a = new Box(2)`, đối tượng cũ có bị xóa ngay không? `b` còn trỏ tới đâu?
3. Phân biệt phép ghi `a = b` và `a.next = b` theo vị trí bộ nhớ bị cập nhật.
4. `null` có phải một object với địa chỉ 0 không? Nên mô hình nó thế nào?
5. Vì sao `Box[] copy = source.clone()` có thể khiến `copy != source` nhưng `copy[0] == source[0]`?
6. Nếu `Pt(x) = {@O1,@O2}` và `Pt(y) = {@O2}`, có thể kết luận must-alias hay chỉ may-alias? Vì sao?
7. Nếu một nhãn abstract object đại diện nhiều instance, tại sao singleton points-to set chưa đủ để strong update?
8. Với `target = flag ? a : b; target.value = 10`, hãy ghi khả năng giá trị còn lại của `a.value` và `b.value`.
9. Vì sao thay đổi `param = new Box(9)` trong callee không làm caller tham chiếu đối tượng mới?
10. Một kiểm tra `if (box == null) return` có tự chứng minh `box.next.value` an toàn không? Vì sao?
11. Tại sao một phân tích bytecode dù không biết tên biến source vẫn có thể suy luận về ghi trường?
12. Những yếu tố nào cần thêm để kết luận hai thread có thể xảy ra data race trên một object cùng được tham chiếu?
13. Khi một cảnh báo về alias xuất hiện trên CI nhưng không có ở IDE, bạn cần so sánh cấu hình và dữ liệu phân tích nào trước khi kết luận?

**Ghi nhớ:** Trong Java, một biến tham chiếu giữ **giá trị chỉ tới đối tượng**, không chứa nguyên đối tượng. **Hai biến có thể alias cùng một object** dù là hai vị trí lưu trữ khác nhau; **gán lại biến** khác với **thay đổi trường/phần tử trên heap**. Phân tích tĩnh dùng môi trường biến, heap trừu tượng, points-to sets và các phép cập nhật mạnh/yếu để theo dõi những tác động ấy qua CFG và lời gọi phương thức. Hiểu chính xác đối tượng nào có thể bị ghi là nền tảng để đọc cảnh báo null, tài nguyên, taint và đồng thời trong dự án Java.
