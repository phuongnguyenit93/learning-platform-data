# Ảnh hưởng của thay đổi đối tượng qua một tham chiếu khác

Trong Java, hai biến có **tên khác nhau** vẫn có thể cùng trỏ tới **một đối tượng** trong bộ nhớ. Khi một biến thay đổi **trạng thái của đối tượng** đó, biến còn lại sẽ quan sát được thay đổi vì cả hai truy cập cùng đối tượng. Quan hệ này gọi là **aliasing** (*bí danh tham chiếu*).

Đây là vấn đề cốt lõi của chương **Bộ nhớ và alias** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nếu bộ phân tích tĩnh chỉ theo dõi tên biến mà không biết các tham chiếu có thể cùng trỏ đến đâu, nó có thể kết luận sai về giá trị field, tính an toàn của dữ liệu, khả năng null, trạng thái tài nguyên hay những phép cập nhật xảy ra qua lời gọi phương thức khác. Bài học nối mô hình đối tượng Java với **points-to analysis, heap abstraction, phân tích luồng dữ liệu, diễn giải trừu tượng, CFG** và cách đọc cảnh báo trong IDE, build, CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **biến tham chiếu**, **đối tượng trên heap**, **giá trị field** và **phép gán lại tham chiếu**.
2. Dự đoán chính xác khi nào thay đổi qua `a` sẽ xuất hiện khi đọc qua `b`, cũng như khi nào chúng không ảnh hưởng nhau.
3. Giải thích khái niệm **may-alias**, **must-alias**, tập **points-to** và vì sao một allocation site có thể đại diện cho nhiều đối tượng lúc chạy.
4. Tính tay tác động của phép ghi heap bằng **strong update** hoặc **weak update**.
5. Nhận ra ảnh hưởng của alias qua tham số phương thức, array, collection, field, shallow copy và mutable object.
6. Liên hệ alias với các cảnh báo Java về nullness, taint, tài nguyên, logic nghiệp vụ và false positive.

## 1. Biến tham chiếu không phải chính đối tượng

Xét chương trình Java có thể chạy độc lập:

```java
public class AliasDemo {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        Box first = new Box(10);
        Box second = first;

        second.value = 20;
        System.out.println(first.value);  // 20

        second = new Box(30);
        System.out.println(first.value);  // 20
        System.out.println(second.value); // 30
    }
}
```

Hãy tách từng bước:

1. `new Box(10)` tạo một đối tượng, tạm đặt tên trong sơ đồ là **H1**.
2. `first` nhận tham chiếu tới H1.
3. `Box second = first` **sao chép giá trị tham chiếu**, không tạo thêm `Box`; `first` và `second` đều trỏ tới H1.
4. `second.value = 20` ghi field của H1. Vì `first` cũng trỏ tới H1, đọc `first.value` được `20`.
5. `second = new Box(30)` tạo đối tượng khác **H2**, sau đó thay giá trị **biến `second`** để trỏ tới H2. Nó không đổi `first` và cũng không làm H1 biến thành H2.

Sơ đồ hai thời điểm:

```text
Sau "second = first":

first  ─────┐
             ├──> H1: Box { value = 10 }
second ─────┘

Sau "second.value = 20":

first  ─────┐
             ├──> H1: Box { value = 20 }
second ─────┘

Sau "second = new Box(30)":

first  ─────────> H1: Box { value = 20 }
second ────────> H2: Box { value = 30 }
```

**Quy tắc trung tâm:** thay đổi **nội dung đối tượng** qua một alias có thể được nhìn thấy qua alias khác; còn **gán lại một biến tham chiếu** chỉ thay đổi tham chiếu được lưu trong biến ấy.

### 1.1. Ba thao tác dễ bị nhầm

| Thao tác | Cái gì thay đổi? | Alias khác quan sát gì? |
|---|---|---|
| `b = a;` | Giá trị tham chiếu lưu trong `b` | `a` không đổi; `a` và `b` có thể cùng trỏ tới một đối tượng |
| `b.value = 7;` | Field `value` của đối tượng do `b` trỏ tới | Mọi alias đến **cùng đối tượng** có thể đọc giá trị field mới |
| `b = new Box(7);` | Tạo đối tượng mới và gán lại `b` | `a` vẫn trỏ tới đối tượng cũ, nếu trước đó cùng alias |
| `b = null;` | Biến `b` được gán tham chiếu null | `a` không tự biến thành null; đối tượng cũ không tự bị xóa |
| `b.setValue(7);` | Phụ thuộc cài đặt phương thức | Nếu phương thức sửa đối tượng chung, alias khác thấy hiệu ứng |

Dấu `=` trong Java **không đồng nghĩa sao chép sâu đối tượng**. Nó gán **giá trị** vế phải cho biến hoặc vị trí lưu trữ vế trái. Với reference type, giá trị đó là một tham chiếu (hoặc `null`).

### 1.2. Biến primitive không gây aliasing tới cùng đối tượng

```java
int x = 5;
int y = x;
y = 9;

System.out.println(x); // 5
System.out.println(y); // 9
```

`x` và `y` là hai biến `int` giữ hai giá trị độc lập. Trong mô hình Java, không có một đối tượng mutable `int` chung để thao tác `y = 9` tác động tới `x`.

Tuy nhiên, hai **biến tham chiếu** có giá trị primitive giống nhau trong field của hai đối tượng khác nhau cũng **không** vì vậy mà là alias. Aliasing là câu hỏi về **danh tính đối tượng/vị trí bộ nhớ**, không chỉ về giá trị đang bằng nhau.

## 2. Cùng giá trị không đồng nghĩa cùng đối tượng

```java
final class Box {
    int value;
    Box(int value) { this.value = value; }
}

Box a = new Box(5);
Box b = new Box(5);

System.out.println(a.value == b.value); // true
System.out.println(a == b);             // false
```

Ở ví dụ này, hai đối tượng có cùng giá trị field nhưng khác danh tính. `a.value = 20` không làm `b.value` thay đổi.

Với hai biến tham chiếu, toán tử `a == b` kiểm tra chúng có **cùng giá trị tham chiếu** (hoặc cùng null) không. Ngược lại, `a.equals(b)` được xác định theo cài đặt của `equals`; một lớp có thể định nghĩa **bằng nhau về nội dung** mà không cần hai tham chiếu chỉ cùng đối tượng. `equals` cũng là lời gọi có thể ném ngoại lệ nếu receiver null.

| Biểu thức | Câu hỏi | Có chứng minh alias không? |
|---|---|---|
| `a == b` và cả hai khác null | Hai tham chiếu trỏ tới cùng đối tượng? | Có, tại thời điểm so sánh |
| `a != b` | Hai giá trị tham chiếu khác nhau? | Có thể chứng minh **không cùng đối tượng** tại thời điểm đó |
| `a.equals(b)` | Theo hợp đồng `equals`, hai đối tượng bằng nhau? | **Không nhất thiết** |
| `a.value == b.value` | Hai field đang có cùng giá trị? | **Không** |
| `a.getId() == b.getId()` | Hai lời gọi trả cùng số nguyên? | **Không**; cũng cần xét hiệu ứng lời gọi |

Lưu ý, các kết luận `a == b` hoặc `a != b` nói về **giá trị tham chiếu được đọc ở điểm đó**. Chương trình có thể gán lại một trong hai biến sau phép so sánh; field trên heap cũng có thể bị sửa.

## 3. Phân biệt thay đổi đối tượng và gán lại tham số phương thức

Trong Java, **đối số được truyền theo giá trị** (*pass by value*). Khi đối số là reference, phương thức nhận **một bản sao của giá trị tham chiếu**. Điều đó không cấm callee sửa đối tượng chung, nhưng callee không thể trực tiếp gán lại biến tham chiếu của caller bằng cách gán tham số local.

```java
public class ParameterAliasDemo {
    static final class Box {
        int value;
        Box(int value) { this.value = value; }
    }

    static void mutate(Box p) {
        p.value = 7;
    }

    static void rebind(Box p) {
        p = new Box(99);
    }

    public static void main(String[] args) {
        Box callerRef = new Box(1);

        mutate(callerRef);
        System.out.println(callerRef.value); // 7

        rebind(callerRef);
        System.out.println(callerRef.value); // vẫn 7
    }
}
```

Đọc hai bước theo bộ nhớ:

- `mutate(callerRef)`: tham số `p` và `callerRef` cùng trỏ tới H1, vì vậy `p.value = 7` cập nhật H1.
- `rebind(callerRef)`: `p = new Box(99)` chỉ gán lại **tham số local `p`**. `callerRef` ở caller vẫn trỏ H1 có `value = 7`.

Một bộ phân tích liên phương thức cần summary phân biệt:

```text
mutate(p):
    heap effect: write field value của object points-to(p)
    reference p trong caller: không bị gán lại

rebind(p):
    local parameter p bị gán lại
    object cũ do callerRef trỏ tới: không bị thay đổi bởi phép gán đó
```

Dựa vào tên phương thức `mutate`/`rebind` để suy luận là không đủ; cần đọc **thân phương thức, bytecode hoặc method summary**.

### 3.1. Field trong đối tượng truyền qua nhiều tầng lời gọi

```java
static void levelOne(Box box) {
    levelTwo(box);
}

static void levelTwo(Box box) {
    box.value = 42;
}
```

Nếu `Box` là lớp mutable được khai báo phù hợp, tác động lên đối tượng có thể truyền qua `levelOne → levelTwo` và được caller ban đầu quan sát. Một analyzer chỉ xem CFG trong `levelOne` mà mặc định lời gọi `levelTwo` không đổi heap có nguy cơ bỏ sót tác dụng phụ.

Với dynamic dispatch, tập callee phải được xác định qua **call graph**; mỗi implementation có thể ghi field khác nhau. Summary liên hàm cần mô tả cả các vị trí heap có thể bị sửa (*modifies set*).

## 4. Points-to analysis: biểu diễn những đối tượng tham chiếu có thể trỏ tới

Một công cụ tĩnh không luôn biết class runtime hoặc đối tượng cụ thể mà biến tham chiếu trỏ đến. Nó dùng **points-to analysis** để gán cho mỗi biến một tập những **đối tượng trừu tượng** có thể được tham chiếu.

Ví dụ:

```java
Box left = new Box(10);  // H1
Box right = new Box(20); // H2
Box selected = flag ? left : right;
```

`flag` là input kiểu `boolean` chưa biết; các nhãn H1, H2 là tên minh họa cho hai vị trí cấp phát khác nhau.

```text
pointsTo(left)     = {H1}
pointsTo(right)    = {H2}
pointsTo(selected) = {H1, H2}

       left ───────────> H1: Box(value=10)
                              ^
                             /
                     selected?
                             \
                              v
       right ──────────> H2: Box(value=20)
```

Tập `{H1,H2}` không có nghĩa `selected` trỏ tới **hai đối tượng cùng lúc** trong một lần chạy; nó nghĩa là có những đường chạy mà `selected` trỏ H1 và những đường khác mà nó trỏ H2.

### 4.1. May-alias và must-alias

Gọi hai biến `x` và `y` là:

- **May-alias:** tồn tại một trạng thái runtime khả thi mà `x` và `y` trỏ tới **cùng một đối tượng**.
- **Must-alias:** trên mọi trạng thái runtime khả thi tại điểm xét, `x` và `y` trỏ tới **cùng một đối tượng**. Với khái niệm *object alias*, thường yêu cầu cả hai khác `null`; việc cả hai null chỉ là hai giá trị tham chiếu bằng nhau, không trỏ tới đối tượng.

Với một phép phân tích points-to **sound dạng bao trên**:

- Nếu `pointsTo(x)` và `pointsTo(y)` không có đối tượng trừu tượng chung (và mô hình heap đầy đủ), có thể chứng minh **không alias**.
- Nếu chúng có phần tử chung, **alias là khả năng**, chưa phải chứng cứ có một đường thực thi thật mà hai biến đồng thời trỏ tới cùng đối tượng.
- Nếu cả hai cùng có tập `{H}`, điều đó **chưa tự đủ** để chứng minh must-alias: `H` có thể tóm tắt **nhiều đối tượng runtime** hoặc hai tập points-to có thể chứa những khả năng không đồng thời.

Đặc biệt, alias giữa các biến phụ thuộc **điểm chương trình** và **đường đi**. Hai biến có thể must-alias trước một phép gán lại nhưng không còn must-alias sau đó.

### 4.2. Allocation site có thể đại diện nhiều đối tượng lúc chạy

```java
static Box[] createTwo() {
    Box[] values = new Box[2];

    for (int i = 0; i < 2; i++) {
        values[i] = new Box(i); // Cùng một allocation site trong source.
    }

    return values;
}
```

Trong một lần gọi, vòng lặp tạo **hai đối tượng Box khác nhau** dù dùng cùng dòng `new Box(i)`. Nếu points-to analysis gom đối tượng theo **allocation site**, cả `values[0]` và `values[1]` có thể được biểu diễn là trỏ tới **cùng một đối tượng trừu tượng `H_loop`**.

```text
pointsTo(values[0]) = {H_loop}
pointsTo(values[1]) = {H_loop}
```

Nhưng hai phần tử thực tế vẫn trỏ tới **hai Box khác nhau**. Do đó **một singleton points-to set không mặc định chứng minh must-alias** nếu phần tử của tập là summary node đại diện nhiều allocation runtime. Mức chính xác phụ thuộc khả năng phân biệt các lần cấp phát, context, vòng lặp và phần tử mảng của công cụ.

## 5. Phép ghi qua alias: strong update và weak update

Muốn suy luận giá trị field sau một phép ghi, bộ phân tích cần biết **những đối tượng nào có thể nhận phép ghi đó**.

### 5.1. Strong update: biết chắc vị trí được ghi

```java
Box only = new Box(1);
only.value = 0;
int answer = only.value; // 0
```

Nếu công cụ chứng minh `only` trỏ tới đúng **một đối tượng cụ thể phân biệt được**, phép ghi `only.value = 0` có thể **thay hẳn** thông tin cũ:

```text
Trước ghi:  H1.value = {1}
Sau ghi:    H1.value = {0}  // strong update
```

Strong update an toàn khi xác định chính xác vị trí heap được ghi, hoặc biết đủ tính đơn nhất để không có những đối tượng khác bị gộp vào cùng abstraction. Với local primitive được định danh rõ, phép gán lại cũng thường là strong update cho biến local.

### 5.2. Weak update: có nhiều vị trí có thể bị ghi

```java
Box a = new Box(1); // H1
Box b = new Box(2); // H2

Box target = flag ? a : b;
target.value = 0;
```

Giả sử hai đối tượng thực sự khác nhau. Sau câu ghi:

| `flag` | `a.value` | `b.value` |
|---|---:|---:|
| `true` | `0` | `2` |
| `false` | `1` | `0` |

Phân tích không xét đường đi có thể lưu:

```text
pointsTo(target) = {H1, H2}

Trước:
    H1.value = {1}
    H2.value = {2}

Sau weak update:
    H1.value = {0,1}
    H2.value = {0,2}
```

Hai tập trên là **xấp xỉ** của những khả năng sau phép ghi. Chúng không diễn tả được tương quan “**chính xác một trong H1, H2 bị ghi 0**” trong chương trình này. Nếu analyzer đọc cả `a.value` và `b.value` sau đó, việc mất tương quan có thể tạo ra tổ hợp giá trị giả và một cảnh báo false positive.

Một cách diễn giải bằng miền khoảng:

- `H1.value ∈ [0,1]`.
- `H2.value ∈ [0,2]`.

Đây là **weak update** vì không thể xóa hoàn toàn giá trị cũ của mỗi vị trí: có đường đi mà vị trí ấy không được ghi.

### 5.3. Strong update trên một abstract object cũng cần điều kiện

Giả sử `pointsTo(target) = {H_loop}` với `H_loop` đại diện tất cả đối tượng tạo ra qua một lệnh `new` ở trong vòng lặp. Nếu gọi `target.value = 0`, chỉ **một** đối tượng runtime có thể bị ghi, trong khi `H_loop` tóm tắt **nhiều** đối tượng. Thay toàn bộ trạng thái `H_loop.value` bằng `{0}` có thể xóa giá trị của những object khác chưa hề bị sửa.

Vì vậy, khái niệm “tập points-to chỉ có một phần tử” **khác** “abstract object đại diện đúng một đối tượng runtime”. Cần bằng chứng về tính đơn nhất trước khi strong update; nếu không, giữ weak update hoặc tách abstraction chi tiết hơn.

## 6. Field, array và collection: thay đổi qua đường truy cập khác

Alias không chỉ nằm ở hai biến local. Nó có thể xuất hiện qua **field**, **phần tử mảng**, **phần tử collection** hoặc **đối tượng lồng nhau**.

### 6.1. Field trỏ tới đối tượng chung

```java
static final class Holder {
    Box box;
}

Box shared = new Box(1);
Holder one = new Holder();
Holder two = new Holder();

one.box = shared;
two.box = shared;

one.box.value = 5;
System.out.println(two.box.value); // 5
```

`one` và `two` không alias nhau, nhưng **`one.box` và `two.box` cùng trỏ tới `shared`**. Một bộ phân tích heap phải giữ quan hệ qua đường field:

```text
one ──> Holder H1 ──box──┐
                         ├──> Box H3 { value = 5 }
two ──> Holder H2 ──box──┘
```

Một **field-sensitive analysis** có thể tách `H1.box` khỏi `H1.otherField`; phân tích field-insensitive thường gộp nhiều field và có thể tạo khả năng alias giả. Mức độ cần thiết tùy quy tắc kiểm tra.

### 6.2. Mảng chứa tham chiếu

```java
Box shared = new Box(4);
Box[] slots = {shared, shared};

slots[1].value = 8;

System.out.println(slots[0].value); // 8
```

Ở đây, **hai vị trí phần tử mảng khác nhau** cùng lưu tham chiếu tới **một Box**. Sửa field của Box qua `slots[1]` làm `slots[0]` đọc được giá trị mới.

Ngược lại, `slots[1] = new Box(8)` sẽ chỉ **thay phần tử mảng chỉ số 1** để trỏ tới đối tượng khác; `slots[0]` vẫn trỏ đối tượng cũ.

Một analyzer **array-insensitive** có thể gom các phần tử của cùng mảng vào một vùng trừu tượng, gây dư alias ngay cả khi index khác nhau. Để chứng minh hai phần tử không alias, cần thêm thông tin về giá trị index, các phép gán và nguồn cấp phát đối tượng.

### 6.3. Collection và shallow copy

```java
import java.util.ArrayList;
import java.util.List;

public class ShallowCopyDemo {
    static final class Box {
        int value;
        Box(int value) { this.value = value; }
    }

    public static void main(String[] args) {
        List<Box> original = new ArrayList<>();
        original.add(new Box(1));

        List<Box> copied = new ArrayList<>(original);
        copied.get(0).value = 9;

        System.out.println(original.get(0).value); // 9

        copied.set(0, new Box(20));
        System.out.println(original.get(0).value); // vẫn 9
        System.out.println(copied.get(0).value);   // 20
    }
}
```

`new ArrayList<>(original)` tạo **một đối tượng List mới** với cấu trúc riêng, nhưng các phần tử `Box` là **cùng tham chiếu** lúc sao chép. Vì thế:

- Sửa **field của phần tử** trong `copied` ảnh hưởng đối tượng mà `original` vẫn trỏ tới.
- Thay **vị trí phần tử** trong `copied` bằng `set` không tự đổi cấu trúc `original`.

Đây là khác biệt giữa **sao chép nông** (*shallow copy*) và **sao chép sâu** (*deep copy*). Muốn hai collection không chia sẻ các object mutable, cần sao chép các phần tử theo hợp đồng phù hợp, không chỉ tạo collection mới.

## 7. Mutable object, immutable value và từ khóa final

Không phải mọi tham chiếu chia sẻ đều dẫn tới thay đổi quan sát được. Điều đó còn phụ thuộc object có **mutable** hay không và thao tác đang thực hiện là **gán lại tham chiếu** hay **sửa object**.

### 7.1. `String` khác `StringBuilder`

```java
String first = "A";
String second = first;

first = first + "B";
System.out.println(second); // A

StringBuilder builderA = new StringBuilder("A");
StringBuilder builderB = builderA;

builderB.append("B");
System.out.println(builderA); // AB
```

- `String` là immutable: biểu thức `first + "B"` tạo một giá trị chuỗi mới hoặc kết quả tương đương theo ngữ nghĩa, rồi **gán lại biến `first`**. `second` vẫn trỏ tới chuỗi `"A"`.
- `StringBuilder` là mutable: `append` thay đổi trạng thái của **cùng một đối tượng**; mọi alias tới nó có thể nhìn thấy nội dung mới.

Không nên suy luận rằng “`String` không alias”: hai biến `String` vẫn có thể trỏ cùng đối tượng. Điều khác là API của `String` không cho sửa **nội dung** của đối tượng chuỗi.

### 7.2. `final` khóa việc gán lại reference, không đóng băng đối tượng

```java
final StringBuilder buffer = new StringBuilder("Hi");

// buffer = new StringBuilder("Other"); // Không hợp lệ: gán lại final.
buffer.append("!");                     // Hợp lệ: sửa nội dung object.

System.out.println(buffer);             // Hi!
```

`final` ở biến tham chiếu ngăn **gán lại biến đó** sau khi đã được khởi tạo theo quy tắc Java. Nó **không tự làm đối tượng bất biến** và không chứng minh alias khác không thể sửa đối tượng.

Một lớp immutable thực sự cần thiết kế phù hợp: trạng thái không thể đổi qua API và không để lộ tham chiếu tới các thành phần mutable theo cách phá bất biến. Với `record`, các thành phần reference cũng không tự trở thành immutable sâu.

## 8. Biểu diễn alias trong AST, JVM bytecode, CFG và IR

Một analyzer Java có thể bắt đầu từ source hoặc từ bytecode. Mức biểu diễn khác nhau, nhưng đều cần giữ mô hình **local reference → object → field/array element**.

| Biểu diễn | Thông tin được nhìn thấy | Điều phải giải quyết thêm |
|---|---|---|
| **AST + semantic model** | Biến, field, phương thức, `new`, biểu thức `a.value` | Phân giải đúng symbol, kiểu, nguồn reference, alias qua lời gọi |
| **JVM bytecode** | Local slot, operand stack, `new`, `getfield`, `putfield`, `aaload`, `aastore`, lời gọi | Theo dõi tham chiếu qua stack/slot, object/array identity, dynamic dispatch |
| **CFG** | Các đường đi điều kiện, loop, exception | Biết phép ghi heap xảy ra trên đường nào trước khi đọc |
| **IR / SSA** | Def–use, phiên bản local, load/store của field hoặc memory | Không nhầm **phiên bản reference local** với **phiên bản trạng thái heap** |
| **Points-to / heap abstraction** | Tập object abstraction và field state | Quyết định may-alias, weak/strong update, summaries và precision |

### 8.1. Giả bytecode cho một phép ghi field

Xét:

```java
static void set(Box target) {
    target.value = 0;
}
```

Ở mức JVM, thân phương thức có thể tương ứng với các thao tác cốt lõi:

```text
aload_0                       ; đẩy reference target từ local slot 0
iconst_0                      ; đẩy int 0
putfield Box.value:I          ; ghi field value trên object target
return
```

Đây là trình bày rút gọn; bytecode cụ thể phụ thuộc class và compiler. `putfield` ghi vào **object được tham chiếu** chứ không ghi vào **tên biến Java**. Khi method được gọi từ hai nơi với hai đối tượng khác nhau, cùng instruction `putfield` có thể ghi hai heap location khác nhau trên hai lần chạy.

Nếu `target == null`, phép truy cập field ném `NullPointerException`. Nếu `target` có nhiều points-to target, công cụ phải xét những object nào có thể bị ghi theo đường bình thường. Đường ngoại lệ giữ các tác dụng phụ đã xảy ra trước điểm ném, nhưng `putfield` không ghi field vào một object khi receiver null.

### 8.2. SSA của local không giải quyết tự động alias của heap

```java
Box a = new Box(1);
Box b = a;
b.value = 9;
int result = a.value;
```

Đổi tên local theo SSA có thể tạo `a0` và `b0`, nhưng điều đó **không biến hai object thành khác nhau**. Hai SSA value có thể chứa cùng reference. Phân tích cần mô hình:

```text
a0 = ALLOC Box(1)       // Abstract object H1
b0 = a0                 // Cùng reference
STORE_FIELD(b0, value, 9)
r0 = LOAD_FIELD(a0, value)  // Phải thấy giá trị 9.
```

Nếu bộ phân tích chỉ lưu `state[a0]` và `state[b0]` mà không có **heap state**, nó có thể bỏ qua hiệu ứng `STORE_FIELD` trên reference `a0`. Một số IR dùng **memory SSA**, alias sets hoặc model bộ nhớ riêng để xử lý loại phụ thuộc này.

## 9. Alias đi qua CFG và các đường đi khác nhau

Xét đoạn Java:

```java
static int updateAndRead(boolean chooseLeft) {
    Box left = new Box(1);
    Box right = new Box(2);

    Box chosen = chooseLeft ? left : right;
    chosen.value = 0;

    return left.value;
}
```

Vì `left` và `right` được tạo ở hai `new` khác nhau trong phương thức này, chúng là **hai đối tượng runtime khác nhau**. Kết quả:

- `chooseLeft == true`: `chosen` alias `left`, phép ghi đặt `left.value = 0`; trả `0`.
- `chooseLeft == false`: `chosen` alias `right`, `left.value` vẫn `1`; trả `1`.

CFG và quan hệ alias phải được kết hợp:

```text
                 [chooseLeft?]
                 /          \
              true          false
                |              |
         chosen -> left   chosen -> right
                |              |
                +------+-------+
                       |
                [chosen.value = 0]
                       |
                [return left.value]

Trạng thái sau join:
    left.value ∈ {0, 1}
    right.value ∈ {0, 2}
```

Vì tập `{0,1}` chứa cả hai kết quả thực tế, một phân tích không xét đường đi vẫn có thể **sound**. Nhưng nó không chứng minh được quan hệ giữa `chooseLeft` và giá trị trả về nếu đã hợp hai đường và mất thông tin điều kiện.

### 9.1. Alias có thể thay đổi sau phép gán lại

```java
Box a = new Box(1);
Box b = a;

if (changeTarget) {
    b = new Box(2);
}

b.value = 5;
```

Tại điểm trước `if`, `a` và `b` must-alias. Tại điểm sau `if`, nếu chưa biết `changeTarget`, chúng **may-alias**: có đường vẫn cùng H1, đường khác `b` trỏ H2. Việc cập nhật `b.value` có thể ảnh hưởng `a.value` nhưng không chắc chắn.

Bộ phân tích **flow-insensitive** có thể giữ tập points-to rộng trên toàn phương thức và mất thông tin “trước `if` must-alias”. Bộ phân tích **flow-sensitive** giữ trạng thái theo thứ tự lệnh nên thường chính xác hơn.

### 9.2. Ngoại lệ và short-circuit cũng quan trọng

```java
if (chosen != null && chosen.value > 0) {
    chosen.value = 0;
}
```

Vế phải của `&&` chỉ được đánh giá khi `chosen != null`. Nếu khác null, phép ghi trong block có thể tác động đến mọi alias của object được chọn. Nếu `chosen` null thì không có field read/write nào qua `chosen` trong điều kiện và thân block. Một analyzer bỏ nhánh short-circuit có thể báo NPE giả, còn analyzer gộp các nhánh mà quên ghi heap có thể bỏ sót tác dụng phụ.

## 10. Phân tích bảo mật: taint qua đối tượng được chia sẻ

Một input không tin cậy có thể được lưu vào field của một đối tượng rồi được sử dụng tại phương thức khác thông qua **alias**, dù các biến tham chiếu mang tên hoàn toàn khác nhau.

```java
public class TaintAliasDemo {
    static final class Payload {
        String text;
    }

    static void attach(Payload item, String untrusted) {
        item.text = untrusted;  // Ghi dữ liệu vào heap.
    }

    static String fetch(Payload otherReference) {
        return otherReference.text; // Đọc cùng field qua alias.
    }

    static void example(String requestValue) {
        Payload payload = new Payload();
        Payload alias = payload;

        attach(alias, requestValue);
        String outgoing = fetch(payload);

        sensitiveSink(outgoing);
    }

    static void sensitiveSink(String value) {
        // API giả định: hành vi nguy hiểm phụ thuộc loại sink thực tế.
    }
}
```

Nếu `requestValue` là source dữ liệu chưa tin cậy và `sensitiveSink` yêu cầu đầu vào đã được kiểm chứng, đường taint cần được theo dõi như sau:

```text
requestValue (taint source)
        |
        v
attach(alias, requestValue)
        |
        v
heap object H1: Payload.text = tainted
        |
        v
fetch(payload)  // payload và alias trỏ tới H1
        |
        v
outgoing = tainted
        |
        v
sensitiveSink(outgoing)
```

Nếu một analyzer không nhận ra `alias` và `payload` cùng trỏ tới H1, nó có thể **bỏ sót luồng taint thực tế** (*false negative*). Ngược lại, nếu analyzer gộp nhiều object khác nhau thành một heap abstraction, nó có thể truyền taint sang object không liên quan, gây **false positive**.

Lưu ý: **tainted không đồng nghĩa chắc chắn khai thác được**. Kết luận bảo mật cần biết sink thực tế, kiểu xử lý, encoding, ràng buộc nghiệp vụ và hợp đồng của sanitizer. Đánh dấu một field là sanitized cũng phải theo dõi đúng object và **đúng thời điểm ghi**.

### 10.1. Khi sanitizer cập nhật object qua alias

Giả sử một phương thức `sanitizeInPlace(Payload p)` thực sự ghi lại `p.text` theo hợp đồng làm sạch phù hợp. Nếu `p` alias với `payload`, hành động đó có thể thay đổi trạng thái taint của `payload.text`.

Tuy nhiên, analyzer không được coi mọi lời gọi mang tên `sanitize` là an toàn: cần biết phương thức có thể ném ngoại lệ trước phép ghi hay không, có thực sự ghi field cần thiết không, và chính sách làm sạch có đúng với sink không. Nếu points-to của `p` có nhiều object khả dĩ, không được tùy tiện **strong-update thành safe cho tất cả object**.

## 11. Alias, tài nguyên và tính đồng thời

### 11.1. Tài nguyên có thể được đóng qua reference khác

Hai reference có thể cùng trỏ tới một stream, socket hoặc connection. Nếu một phương thức đóng đối tượng tài nguyên qua alias thứ nhất, trạng thái tài nguyên mà alias thứ hai truy cập cũng đã thay đổi.

```java
static void closeAlias(java.io.InputStream stream)
        throws java.io.IOException {
    java.io.InputStream other = stream;
    other.close();
    // stream và other vẫn có thể giữ cùng reference,
    // nhưng trạng thái resource đã bị close().
}
```

Việc đọc tiếp từ `stream` có thể thất bại hoặc cho hành vi khác tùy loại stream và hợp đồng API. **Không được đồng nhất “biến tham chiếu vẫn khác null” với “tài nguyên còn mở”**. Resource-state analysis phải gắn trạng thái mở/đóng với **resource object**, không chỉ với tên biến.

Với ownership, một method có thể mượn resource chứ không sở hữu trách nhiệm đóng. Cảnh báo resource leak phải xét **ai sở hữu resource** và các đường bình thường/ngoại lệ, không chỉ xem có `close()` tại tên biến đầu tiên không.

### 11.2. Data race và Java Memory Model

Aliasing trong một luồng giải thích vì sao hai reference đọc cùng field. Nhưng nếu **nhiều luồng** đồng thời đọc/ghi mutable object không có đồng bộ phù hợp, kết luận về **giá trị sẽ quan sát được** còn phụ thuộc Java Memory Model.

```java
final class Counter {
    int value;
}

Counter shared = new Counter();
Counter alias = shared;
```

Nếu hai luồng dùng `shared` và `alias` mà không đồng bộ, chúng có thể gây data race khi đọc/ghi `value`. Một phép kiểm tra `alias.value > 0` không tự chứng minh một lần đọc `shared.value` sau đó thấy cùng giá trị trong bối cảnh có race.

Dùng `volatile`, synchronization, atomic types hoặc confinement đúng cách tùy yêu cầu; không thể kết luận thread-safety chỉ vì biết hai biến alias, cũng không thể suy ra mọi phép đọc nhất thiết thấy giá trị mới theo thứ tự thời gian. Bài này tập trung vào phân tích heap/alias cơ bản; kiểm chứng chương trình đồng thời cần mô hình bổ sung.

## 12. Vì sao một bộ phân tích ổn định vẫn báo sai?

Phân tích điểm trỏ có thể đạt **điểm cố định** trên CFG/call graph nhưng vẫn giữ một tập object trừu tượng rộng hơn thực tế. Nguyên nhân thường gồm:

- **Context-insensitive:** gộp object hoặc trạng thái từ nhiều caller của cùng phương thức.
- **Flow-insensitive:** không phân biệt reference trước/sau phép gán lại.
- **Allocation-site abstraction:** một `new` trong loop có thể đại diện nhiều object runtime.
- **Field-insensitive / array-insensitive:** gộp nhiều field/index khác nhau vào một vị trí trừu tượng.
- **Thiếu call graph/summary:** bỏ sót side effect, callback, reflection hoặc dynamic dispatch.
- **Giới hạn path sensitivity:** không giữ được điều kiện nào làm hai reference alias.
- **Ngoại lệ:** không truyền heap state đúng theo các đường `catch`, `finally` và lời gọi có thể throw.

**Soundness** với mô hình bao trên nghĩa là không bỏ sót alias và hành vi thật trong phạm vi giả định của công cụ; **precision** đo mức độ dư khả năng giả. Tập points-to lớn có thể tạo false positive; thiếu cạnh lời gọi hoặc summary không sound có thể che mất cập nhật heap thật.

Một lời báo “possible mutation through alias” là cảnh báo **may**, không phải khẳng định object chắc chắn bị thay đổi trên mọi đường. Ngược lại, không báo cảnh báo không tự chứng minh không có alias: công cụ có thể không hỗ trợ tình huống được xét hoặc rule bị tắt.

### 12.1. Cách đọc cảnh báo Java trong IDE, build và CI

Khi gặp cảnh báo “object may be modified”, “possible stale value”, “tainted value reaches sink”, “resource might already be closed” hoặc “null dereference”, hãy điều tra:

1. **Biến nào và object nào?** Xác định reference local, field, array/collection element và đối tượng mà chúng có thể trỏ đến; đừng chỉ đối chiếu tên biến.
2. **Phép nào thực sự sửa heap?** Phân biệt `ref = other` với `ref.field = ...` và lời gọi như `ref.update()`.
3. **Tập points-to của receiver?** Có bao nhiêu abstract object? Có đối tượng nào chỉ là giả vì CHA/points-to quá rộng?
4. **Must-alias hay may-alias?** Chúng cùng object trên mọi đường, chỉ một số đường, hay không thể alias?
5. **Strong hay weak update?** Analyzer có vô tình xóa trạng thái cũ của summary node hoặc giữ quá nhiều trạng thái cũ?
6. **Đường điều khiển và ngoại lệ?** Phép ghi có luôn chạy không? Guard, `return`, `throw`, `finally` có thay đổi thứ tự hoặc tính khả đạt?
7. **Phương thức được gọi có hiệu ứng gì?** Xem call graph, implementation thực tế, method summary, side effect và ownership.
8. **Môi trường phân tích có đủ không?** Classpath, generated bytecode, Java version, dependency, annotation, config IDE và CI có thống nhất?
9. **Có tái hiện đường lỗi khả thi không?** Nếu có, sửa logic hoặc ownership. Nếu chỉ là xấp xỉ dư, ghi chứng cứ cụ thể trước khi suppress.

Đối với warning liên quan alias, một cách làm rõ mã là **hạn chế chia sẻ mutable state**, sao chép đúng đối tượng khi cần, sử dụng kiểu immutable hoặc ghi rõ hợp đồng thay đổi tham số. Tuy nhiên, refactor chỉ nên làm theo yêu cầu nghiệp vụ; không nên deep-copy mọi object một cách máy móc vì có chi phí, có thể phá object identity hoặc không phù hợp với tài nguyên.

## 13. Bài tập tự kiểm tra

### Bài 1 — Mutation và rebinding

```java
Box a = new Box(2);
Box b = a;
b.value = 6;
b = new Box(9);
```

Sau bốn câu lệnh, giá trị `a.value` và `b.value` là bao nhiêu? `a` và `b` còn alias không?

### Bài 2 — Phương thức nhận reference

```java
static void change(Box p) {
    p.value = 3;
    p = new Box(100);
}

Box original = new Box(1);
change(original);
```

`original.value` bằng bao nhiêu? Vì sao `original` không trỏ tới đối tượng được tạo trong `change`?

### Bài 3 — May-alias và weak update

```java
Box left = new Box(4);
Box right = new Box(8);
Box selected = flag ? left : right;
selected.value = 0;
```

Khi chưa biết `flag`, hãy viết tập giá trị khả dĩ của `left.value` và `right.value` sau phép ghi. Vì sao không được kết luận cả hai chắc chắn bằng 0?

### Bài 4 — Summary node của allocation site

Một loop chạy hai lần và tạo hai `Box` tại cùng một câu `new Box(...)`. Bộ phân tích lưu cả hai tham chiếu vào tập `{H_loop}`. Có đủ chứng cứ hai tham chiếu must-alias không? Vì sao strong update lên toàn bộ `H_loop` có thể không an toàn?

### Bài 5 — Copy collection

Cho `List<Box> copy = new ArrayList<>(original)` và `original` chứa một `Box`. Nếu chạy `copy.get(0).value = 5`, phần tử trong `original` có đổi không? Nếu sau đó chạy `copy.set(0, new Box(7))`, cấu trúc `original` có đổi không?

### Bài 6 — Taint qua heap và liên phương thức

```java
Payload p = new Payload();
Payload q = p;
attach(q, requestValue);
String result = fetch(p);
sensitiveSink(result);
```

Giả sử `requestValue` không tin cậy. Hãy mô tả đường truyền taint và loại thông tin analyzer cần biết để không bỏ sót đường đó.

### Bài 7 — `final` và immutable

Một `final StringBuilder buffer` có thể gọi `buffer.append("x")` không? Điều này có làm mất tính final của biến không? Vì sao `String` được chia sẻ qua nhiều reference nhưng khác về hành vi so với `StringBuilder`?

### Gợi ý đáp án

- **Bài 1:** `a.value == 6`, `b.value == 9`. Sau khi `b = new Box(9)`, hai biến trỏ hai đối tượng khác nhau.
- **Bài 2:** `original.value == 3`. Tham số `p` ban đầu cùng trỏ object của caller, nên sửa field có hiệu ứng; gán lại `p` chỉ đổi biến tham số local.
- **Bài 3:** `left.value ∈ {0,4}`, `right.value ∈ {0,8}`. Có hai nhánh độc lập; chỉ một object được chọn để ghi trong một lần chạy. Weak update giữ giá trị cũ ở object có thể không bị ghi.
- **Bài 4:** Không. `H_loop` có thể đại diện nhiều object runtime từ cùng site. Cập nhật một object không đồng nghĩa thay toàn bộ object được tóm tắt trong `H_loop`.
- **Bài 5:** Có, vì hai list ban đầu chứa cùng reference `Box`. `set` chỉ thay phần tử của `copy`, không thay phần tử của `original`.
- **Bài 6:** Taint đi từ `requestValue` qua `attach(q,...)` vào `Payload.text` của object chung, rồi `fetch(p)` đọc field ấy và truyền tới sink. Cần points-to/alias, heap field state và summary liên hàm.
- **Bài 7:** Có. `final` không cho gán lại biến tham chiếu nhưng vẫn cho sửa object mutable. `String` không cho sửa nội dung object thông qua API; `StringBuilder` cho phép thay đổi cùng object và alias khác thấy được.

## 14. Tổng kết và nguyên tắc thực hành

| Câu hỏi cần trả lời | Phân biệt đúng |
|---|---|
| Hai biến có cùng giá trị field? | **Value equality** không chứng minh alias |
| Hai reference có thể cùng trỏ object? | **May-alias**, suy ra từ luồng đối tượng và path |
| Hai reference chắc chắn cùng trỏ object? | **Must-alias**, cần chứng minh mạnh hơn tập points-to giao nhau |
| Gán `b = new Object()` ảnh hưởng `a`? | Không tự thay `a`; gán lại local/reference location |
| Gán `b.field = v` ảnh hưởng `a.field`? | Có nếu `a` và `b` trỏ **cùng object** tại thời điểm ghi/đọc phù hợp |
| Có thể xóa trạng thái field cũ? | **Strong update** nếu biết chính xác heap location; nếu không, thường **weak update** |
| Truyền reference vào phương thức có sao chép object không? | Không; Java truyền **bản sao giá trị tham chiếu** |
| Tại sao có cảnh báo dư về alias? | Abstract heap, points-to và path/context sensitivity có thể quá rộng |

**Ghi nhớ:** một tham chiếu là **cách đi tới một đối tượng**, không phải bản sao đối tượng. Khi nhiều đường truy cập dẫn tới cùng object, một phép ghi field hoặc lời gọi sửa trạng thái qua đường này có thể tác động đến kết quả đọc qua đường khác. Để suy luận đúng trong Java, static analyzer phải nối **symbol → points-to → heap location → phép ghi/đọc**, bảo toàn các cạnh CFG và hiệu ứng liên phương thức. Hiểu rõ may/must alias, strong/weak update và giới hạn heap abstraction giúp nhận diện lỗi thật, kiểm soát false positive và đánh giá chất lượng cảnh báo trong IDE, build, CI.
