# Hai tham chiếu có thể cùng trỏ đến một đối tượng (alias)

Trong chương **Bộ nhớ và alias**, một vấn đề cốt lõi của phân tích tĩnh Java là: **hai biểu thức tham chiếu có đang chỉ cùng một đối tượng trong bộ nhớ hay không?** Nếu câu trả lời là “có thể”, một thao tác ghi qua tham chiếu thứ nhất có thể ảnh hưởng tới lần đọc qua tham chiếu thứ hai, dù hai biến mang tên hoàn toàn khác nhau. Quan hệ này gọi là **aliasing** (quan hệ bí danh hay đồng tham chiếu).

Đây là kiến thức nền của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`: muốn phân tích luồng dữ liệu, suy luận nullness, phát hiện lỗi và nguy cơ bảo mật trong mã nguồn hoặc bytecode Java, công cụ thường phải mô hình hóa **tham chiếu**, **đối tượng heap**, **field**, **phần tử mảng** và các **đường gọi hàm**. Nếu bỏ qua alias, công cụ có thể bỏ sót đường truyền dữ liệu (*false negative*); nếu giả định quá nhiều tham chiếu cùng trỏ tới nhau, nó có thể báo nhầm (*false positive*).

Bài này giải thích khái niệm từ ví dụ Java cụ thể đến cách phân tích tĩnh trả lời câu hỏi “**must alias, may alias hay no alias?**”. Các ví dụ chỉ mô phỏng các phần cần thiết của chương trình; kết luận về chất lượng mã và bảo mật luôn phụ thuộc vào cả ngữ nghĩa Java, đường điều khiển và phạm vi mô hình công cụ.

## 1. Phân biệt biến tham chiếu với đối tượng

Trong Java, một biến kiểu tham chiếu như `Box` hoặc `StringBuilder` **lưu một giá trị tham chiếu**, không phải một bản sao nội dung đối tượng. Lệnh gán một tham chiếu cho biến khác sao chép **giá trị tham chiếu**; hai biến sau đó có thể cùng chỉ tới một đối tượng.

```java
final class Box {
    int value;

    Box(int initialValue) {
        this.value = initialValue;
    }
}

Box a = new Box(10);
Box b = a;              // Sao chép giá trị tham chiếu
b.value = 25;           // Thay đổi đối tượng mà cả a và b cùng chỉ tới

System.out.println(a.value); // 25
System.out.println(a == b);  // true
```

Sơ đồ bộ nhớ giản lược:

```mermaid
flowchart LR
    A["Biến a"] --> O["Đối tượng O1: Box(value=25)"]
    B["Biến b"] --> O
```

Hai biến `a` và `b` là **hai vị trí chứa tham chiếu khác nhau** nhưng đang có cùng giá trị tham chiếu. Cả hai đều trỏ tới `O1`, nên cập nhật `b.value` được quan sát qua `a.value`.

**Phân biệt ba thao tác sau:**

| Câu lệnh | Thay đổi điều gì? | Có thay đổi đối tượng mà `a` đang chỉ tới không? |
| --- | --- | --- |
| `Box b = a;` | Gán tham chiếu của `a` cho biến `b` | Không; chỉ tạo thêm một cách tham chiếu tới cùng đối tượng |
| `b.value = 25;` | Ghi vào field `value` của đối tượng do `b` trỏ tới | **Có**, nếu `a` và `b` cùng chỉ đối tượng đó |
| `b = new Box(30);` | Đổi giá trị tham chiếu lưu trong **biến `b`** | **Không**; đối tượng cũ của `a` giữ nguyên |

Ví dụ tách alias bằng phép gán lại:

```java
Box a = new Box(10);
Box b = a;
b = new Box(30);       // b trỏ sang đối tượng mới O2
b.value = 40;

System.out.println(a.value); // 10, vì a vẫn trỏ O1
System.out.println(b.value); // 40, vì b trỏ O2
System.out.println(a == b);  // false
```

**Lưu ý:** `b = new Box(30)` không “cập nhật hộp cũ” hay “tạo bản sao biến a”; nó thay tham chiếu của `b`. Ngay cả khi đối tượng `O1` sau này không còn tham chiếu tới, nó chỉ trở thành ứng viên thu gom rác theo quy tắc reachability của JVM. Quan hệ alias **không tự đồng nghĩa với rò rỉ bộ nhớ**.

## 2. Alias là về định danh đối tượng, không phải bằng nhau về nội dung

Hai đối tượng có thể có giá trị field giống hệt nhau nhưng vẫn là **hai đối tượng khác nhau**. Trong Java, toán tử `==` trên hai tham chiếu so sánh **giá trị tham chiếu** (cùng đối tượng hoặc cùng `null`), còn `equals(...)` là lời gọi phương thức có thể được lớp ghi đè để so sánh nội dung.

```java
StringBuilder first = new StringBuilder("hello");
StringBuilder second = new StringBuilder("hello");
StringBuilder alias = first;

System.out.println(first == second); // false: hai đối tượng khác nhau
System.out.println(first == alias);  // true: cùng đối tượng

first.append("!");
System.out.println(alias.toString());  // hello!
System.out.println(second.toString()); // hello
```

Với `StringBuilder`, `equals` không được override để so nội dung như `String`; không nên dùng `equals` như một phép kiểm tra alias nói chung. Với `String`, `equals` so nội dung, còn `==` so tham chiếu, nhưng **string interning** có thể làm một số chuỗi cùng tham chiếu. Không nên suy luận “hai chuỗi bằng nội dung thì chắc chắn alias” hoặc “chuỗi tạo từ biểu thức khác nhau thì chắc chắn không alias” nếu chưa xét cơ chế tạo chuỗi.

### `null` không phải một đối tượng trên heap

```java
Box a = null;
Box b = null;

System.out.println(a == b); // true
```

Hai biến có giá trị `null` bằng nhau nhưng **không trỏ tới một đối tượng**. Khi định nghĩa alias là “cùng chỉ tới một đối tượng heap”, quan hệ này **không được gọi là object aliasing**. Nếu một hệ thống phân tích định nghĩa “reference equality” gồm cả `null` thì phải ghi rõ; hai khái niệm có phạm vi khác nhau.

Khi dereference `a.value`, Java sẽ ném `NullPointerException` nếu `a == null`. Điều này tách bài toán **nullness** khỏi bài toán **alias**: nullness hỏi có đối tượng để truy cập hay không; alias hỏi nhiều tham chiếu có thể chỉ chung một đối tượng hay không.

## 3. Must alias, may alias và no alias

Phân tích tĩnh thường không biết chính xác giá trị runtime ở mọi đường đi. Do đó, công cụ có thể phân loại quan hệ giữa hai tham chiếu tại một **điểm chương trình**:

- **Must alias:** trên mọi trạng thái khả thi đang xét, hai tham chiếu **khác null và cùng chỉ một đối tượng**. Đây là kết luận mạnh về object identity trong phạm vi mô hình.
- **May alias:** tồn tại **ít nhất một trạng thái khả thi** mà hai tham chiếu có thể trỏ cùng đối tượng; trên các trạng thái khác có thể trỏ khác nhau. Trong thực hành, một phân tích bảo thủ thường dùng “may alias” để biểu thị **chưa loại trừ được khả năng** cùng đối tượng, chứ chưa cung cấp một phản ví dụ runtime.
- **No alias:** trên mọi trạng thái khả thi đang xét, hai tham chiếu **không thể cùng trỏ một đối tượng**. Điều này cần chứng cứ đủ mạnh về danh tính/vòng đời/đường đi.

Chúng thường được hiểu cho một điểm trong CFG và cho những đường đi mà analyzer bao phủ. Nếu hai biến có thể `null`, phải nêu riêng nullness thay vì tự khẳng định must alias chỉ vì chúng bằng nhau trong trường hợp cùng `null`.

### Ví dụ must alias tại một điểm

```java
Box left = new Box(1);
Box right = left;

// Tại đây, left và right chắc chắn cùng trỏ Box vừa tạo.
right.value = 7;
System.out.println(left.value); // 7
```

Tại vị trí trước phép gán field, nếu không có thay đổi tham chiếu hoặc can thiệp đặc biệt, `left` và `right` là **must-alias**.

### Ví dụ may alias sau điểm hợp nhánh

```java
static int choose(boolean useFirst) {
    Box first = new Box(1);
    Box second = new Box(2);
    Box selected;

    if (useFirst) {
        selected = first;
    } else {
        selected = second;
    }

    selected.value = 9;
    return first.value;
}
```

Nếu `useFirst == true`, `selected` và `first` cùng trỏ đối tượng đầu tiên, kết quả trả về là `9`. Nếu `useFirst == false`, `selected` trỏ đối tượng thứ hai, `first.value` vẫn là `1`.

Bảng trạng thái:

| Đường đi | `selected` trỏ tới | `first.value` sau phép ghi | `selected` và `first` |
| --- | --- | --- | --- |
| `useFirst == true` | Đối tượng `O1` của `first` | `9` | Alias |
| `useFirst == false` | Đối tượng `O2` của `second` | `1` | Không alias |
| Hợp nhánh, chưa biết `useFirst` | Có thể `O1` hoặc `O2` | Có thể `1` hoặc `9` | **May alias** |

Tại điểm cuối nhánh, không thể thay “may alias” bằng “must alias”. Ngược lại, nếu một analyzer chắc chắn rằng `first` và `second` được tạo bởi hai lần `new` thành công khác nhau và còn giữ tham chiếu tương ứng, cặp `first`–`second` là **no alias**.

## 4. Points-to analysis: biểu diễn những đối tượng có thể được trỏ tới

Một cách phân tích alias phổ biến là **points-to analysis** (*phân tích tập đối tượng có thể được trỏ tới*). Với tham chiếu `r`, đặt:

\[
Pts(r) = \{\text{các đối tượng trừu tượng mà }r\text{ có thể trỏ tới}\}
\]

Ví dụ đối với `choose`:

```text
Pts(first)    = {O1}
Pts(second)   = {O2}
Pts(selected) = {O1, O2}   // Sau điểm nhập hai nhánh
```

Một quy tắc thực hành:

\[
Pts(a)\cap Pts(b)=\varnothing
\quad\Rightarrow\quad
\text{không có object alias theo mô hình sound đang xét}
\]

Ngược lại:

\[
Pts(a)\cap Pts(b)\neq\varnothing
\quad\Rightarrow\quad
\text{có thể alias, hoặc ít nhất chưa loại trừ được alias}
\]

**Điều kiện quan trọng:** Tập points-to là kết quả **xấp xỉ**. Hai tập cùng chứa một **đối tượng trừu tượng** không nhất thiết chứng minh có một trạng thái runtime mà hai tham chiếu cùng trỏ cùng đối tượng cụ thể. Trừ khi có chứng cứ path-sensitive/identity chính xác, giao tập chỉ là căn cứ **may alias** cho phân tích bảo thủ.

Tương tự, `Pts(a) = Pts(b) = {O}` **không tự chứng minh must alias** nếu `O` đại diện cho **nhiều đối tượng runtime**. Đây là lý do quan trọng để phân biệt object identity thực với đại diện trừu tượng.

### Đối tượng trừu tượng và allocation site

Để tập kết quả hữu hạn, công cụ có thể biểu diễn nhiều đối tượng runtime bằng **điểm cấp phát** (*allocation site*), ví dụ nút AST/bytecode của lệnh `new Box()`. Xét:

```java
static Box[] makeBoxes(int n) {
    Box[] result = new Box[n];
    for (int i = 0; i < n; i++) {
        result[i] = new Box(i);
    }
    return result;
}
```

Lệnh `new Box(i)` ở **một vị trí mã nguồn** có thể chạy nhiều lần và tạo nhiều đối tượng cụ thể. Nếu analyzer gom tất cả thành một nút trừu tượng `O_loop`, thì `result[0]` và `result[1]` (khi `n >= 2`) có thể đều có tập trỏ chứa `O_loop`, dù lúc chạy chúng là **hai đối tượng khác nhau**. Kết luận must alias chỉ từ cùng allocation site sẽ sai.

Trong phân tích đủ tinh, một nút trừu tượng có thể có thông tin **singleton/non-singleton**, ngữ cảnh gọi hàm hoặc lịch sử cấp phát. Những chi tiết này giúp xác định khi nào có thể cập nhật mạnh (*strong update*) và khi nào chỉ được cập nhật yếu (*weak update*).

## 5. Alias làm thay đổi quan hệ ghi–đọc của heap

Trong phân tích luồng dữ liệu, một phép gán `x = value` ghi trực tiếp **biến cục bộ `x`**. Nhưng `x.field = value` ghi vào một **vị trí trong heap**. Nếu một tham chiếu khác `y` có thể chỉ cùng đối tượng, lần đọc `y.field` phải tính đến phép ghi qua `x`.

```java
final class Profile {
    String displayName;

    Profile(String displayName) {
        this.displayName = displayName;
    }
}

Profile owner = new Profile("Minh");
Profile editor = owner;

editor.displayName = "Lan";
System.out.println(owner.displayName); // Lan
```

Hai tên biến `owner` và `editor` không trùng nhau. Một analyzer chỉ nối def–use theo tên biến cục bộ có thể bỏ sót việc **định nghĩa mới của field `displayName`**. Phải theo dõi cả **đường truy cập** (*access path*) như `owner.displayName`, `editor.displayName` và khả năng chúng cùng chỉ một vị trí.

### Ghi vào tham chiếu khác với ghi qua tham chiếu

```java
Profile owner = new Profile("Minh");
Profile editor = owner;

editor = new Profile("Hoa"); // Chỉ thay tham chiếu lưu trong editor
System.out.println(owner.displayName); // Minh

editor.displayName = "Thảo"; // Ghi vào đối tượng mới của editor
System.out.println(owner.displayName); // Vẫn là Minh
```

Công cụ phải tách:
- **Local definition:** thay đổi `editor` trỏ đến đối tượng nào.
- **Heap write:** thay đổi `displayName` của đối tượng đang được tham chiếu.
- **Heap read:** `owner.displayName` phụ thuộc vào đối tượng mà `owner` trỏ đến tại thời điểm đọc.

Từ đó, quan hệ alias trở thành một cầu nối giữa **luồng dữ liệu theo biến** và **luồng dữ liệu qua bộ nhớ**.

## 6. Strong update và weak update

Khi một phép ghi vào heap xảy ra, phân tích trừu tượng cần quyết định có được **xóa thông tin cũ** cho vị trí ấy hay không.

**Strong update** là khi analyzer đủ chắc chắn phép ghi nhắm đúng **một vị trí trừu tượng đại diện chính xác cho một vị trí cụ thể**, nên có thể thay trạng thái field cũ bằng trạng thái mới.

**Weak update** là khi phép ghi chỉ **có thể** chạm một trong nhiều vị trí, hoặc một vị trí trừu tượng đại diện nhiều đối tượng cụ thể. Khi đó cần giữ cả khả năng giá trị cũ lẫn giá trị mới, ví dụ dùng phép join.

### Trường hợp cập nhật mạnh

```java
Box box = new Box(0);
box.value = 5;
int result = box.value; // 5
```

Trong đoạn mã tuyến tính này, với mô hình nhận biết chính xác đối tượng mới được tạo và không có đường can thiệp khác, phép ghi vào `box.value` cho phép suy luận `value == 5` tại điểm đọc. Đây là ví dụ đơn giản của **strong update**.

### Trường hợp cập nhật yếu

```java
static int uncertainWrite(boolean chooseFirst) {
    Box first = new Box(0);
    Box second = new Box(0);
    Box target = chooseFirst ? first : second;

    target.value = 7;
    return first.value;
}
```

Tại điểm ghi, `Pts(target) = {O1, O2}` nếu chưa biết `chooseFirst`. Trong một phân tích **không phân biệt đường đi**, không được mạnh tay cập nhật cả `O1.value` và `O2.value` thành `7`, vì mỗi lần chạy chỉ ghi **một** đối tượng. Một xấp xỉ phù hợp có thể giữ:

```text
O1.value ∈ {0, 7}
O2.value ∈ {0, 7}
```

Đây là một dạng **weak update**: mỗi đối tượng có thể còn 0 hoặc được ghi 7. Kết quả `first.value` vì thế có thể là 0 hoặc 7.

Nếu phân tích path-sensitive tách trường hợp `chooseFirst == true` và `false`, nó có thể cập nhật mạnh **trên từng đường** rồi hợp trạng thái ở cuối. Kết quả bao phủ không đổi, nhưng thông tin tại các điểm trung gian có thể chính xác hơn.

**Cạm bẫy:** Một đối tượng trừu tượng ứng với một allocation site không có nghĩa nó đại diện duy nhất một đối tượng runtime, nhất là trong vòng lặp hoặc đệ quy. Vì vậy, điều kiện strong update không chỉ là “points-to set có một phần tử”.

## 7. Aliasing với mảng và đối tượng lồng nhau

### Hai tham chiếu tới cùng mảng

```java
int[] input = {3, 5, 7};
int[] output = input;

output[1] = 99;

System.out.println(input[1]); // 99
System.out.println(input == output); // true
```

`input` và `output` là alias của **một đối tượng mảng**. Lệnh `output[1] = 99` không thay giá trị tham chiếu của `input`; nó thay một **phần tử của đối tượng mảng**. Phân tích mảng có thể:
- phân biệt phần tử theo chỉ số nếu biết chắc chỉ số;
- gộp nhiều chỉ số vào một vùng trừu tượng nếu chỉ số không biết;
- theo dõi quan hệ `i == j` để xác định hai truy cập có thể cùng ô nhớ.

Ví dụ `a[i] = 1; x = b[j];` phụ thuộc vào **cả** khả năng `a` và `b` trỏ cùng mảng **và** khả năng `i == j`. Alias của **mảng** chưa đủ khẳng định alias của **hai phần tử được truy cập**.

### Aliasing ở nhiều cấp field

```java
final class Address {
    String city;
}

final class Customer {
    Address address;
}

Address shared = new Address();
shared.city = "Hà Nội";

Customer first = new Customer();
Customer second = new Customer();
first.address = shared;
second.address = shared;

second.address.city = "Đà Nẵng";
System.out.println(first.address.city); // Đà Nẵng
```

Ở đây `first` và `second` là **hai đối tượng Customer khác nhau**, nhưng hai field `first.address` và `second.address` trỏ tới **cùng Address**. Vì vậy:
- `first == second` là `false`;
- `first.address == second.address` là `true`;
- ghi `second.address.city` ảnh hưởng đọc `first.address.city`.

Điều này minh họa vì sao phân tích alias không chỉ so sánh biến tại cấp đầu: phải xét **đường truy cập field** và đồ thị đối tượng. Một mô hình *field-insensitive* có thể đánh đồng nhiều field khác nhau và gây cảnh báo thừa; một mô hình *field-sensitive* có thể giữ ranh giới tốt hơn.

## 8. Java truyền tham số theo giá trị: alias vẫn có thể xuất hiện

Java luôn truyền **giá trị của đối số** vào tham số, kể cả khi giá trị đó là tham chiếu. Do đó, tham số của phương thức có thể alias với tham chiếu tại caller; nhưng **gán lại tham số** không gán lại biến ở caller.

```java
static void mutate(Box parameter) {
    parameter.value = 50;
}

static void rebind(Box parameter) {
    parameter = new Box(80); // Chỉ đổi tham chiếu cục bộ parameter
}

Box original = new Box(10);

mutate(original);
System.out.println(original.value); // 50

rebind(original);
System.out.println(original.value); // Vẫn 50
```

Trong `mutate`, `parameter` và `original` cùng trỏ đối tượng nên ghi field có tác động qua caller. Trong `rebind`, biến tham số `parameter` nhận một tham chiếu mới; biến `original` ở caller **không đổi**.

Đây là một lỗi nhận thức phổ biến: “Java pass-by-reference” không phải cách mô tả chính xác. **Pass-by-value của giá trị tham chiếu** mới giải thích đồng thời được hai hành vi trên.

### Tác dụng phụ liên thủ tục

```java
static void normalize(Profile profile) {
    profile.displayName = profile.displayName.trim();
}

Profile user = new Profile("  Lan  ");
normalize(user);
System.out.println(user.displayName); // Lan
```

Khi phân tích dòng dữ liệu tại `println`, analyzer phải biết lời gọi `normalize(user)` có thể **đọc và ghi field của đối tượng do `user` trỏ tới**. Nếu coi phương thức như một hộp đen “không thay heap”, nó có thể bỏ sót cập nhật và dẫn tới false negative.

Một công cụ liên thủ tục có thể tạo **function summary**: phương thức nào đọc/ghi đối tượng reachable từ tham số nào, có thể trả alias của tham số hay một đối tượng mới, và có side effect nào. Chất lượng summary ảnh hưởng độ chính xác của phân tích.

## 9. Phân tích tĩnh suy ra alias như thế nào?

Một analyzer có thể đi theo nhiều cấp độ mô hình, từ nhanh/thô tới tốn tài nguyên/chính xác hơn.

| Cách phân tích | Phân biệt gì? | Đánh đổi thường gặp |
| --- | --- | --- |
| **Flow-insensitive** | Gộp thông tin points-to trong toàn phạm vi phương thức/chương trình, ít chú ý thứ tự lệnh | Nhanh hơn nhưng có thể cho rằng hai biến alias ở điểm mà thực tế đã tách nhau |
| **Flow-sensitive** | Phân biệt trạng thái theo điểm CFG và thứ tự gán | Chính xác hơn với thay đổi tham chiếu qua các câu lệnh, tốn tài nguyên hơn |
| **Path-insensitive** | Gộp nhiều nhánh khả thi bằng join | Có thể sinh quan hệ alias chỉ khả thi trên các đường khác nhau |
| **Path-sensitive** | Giữ ràng buộc/nhánh riêng khi cần | Giảm nhầm lẫn nhưng số đường có thể tăng rất nhanh |
| **Context-insensitive** | Gộp lời gọi tới một phương thức qua nhiều caller | Dễ lẫn đối tượng của các lần gọi khác nhau |
| **Context-sensitive** | Phân biệt một số ngữ cảnh gọi/đối tượng nhận | Chính xác hơn nhưng cần ngân sách thời gian và bộ nhớ |
| **Field-insensitive** | Có thể gộp các field khác nhau của một đối tượng | Đơn giản nhưng dễ mở rộng quan hệ alias quá mức |
| **Field-sensitive** | Phân biệt `obj.a` và `obj.b` | Ít báo nhầm hơn ở thao tác field nhưng phức tạp hơn |

Một engine có thể phối hợp nhiều lựa chọn trên. Không có một nhãn “alias analysis” nào bảo đảm công cụ đã triển khai tất cả. Với Java, reflection, dynamic proxies, method handles, native/JNI, dependency injection, serialization hoặc thư viện thiếu bytecode có thể khiến một số quan hệ tham chiếu khó biết đầy đủ.

### Ví dụ flow sensitivity làm thay đổi kết luận

```java
Box a = new Box(1);
Box b = a;           // Điểm P: a và b must alias
b = new Box(2);      // Tạo tham chiếu khác
b.value = 3;         // Điểm Q: a và b no alias trong đoạn này
System.out.println(a.value); // 1
```

Một phân tích **flow-sensitive** theo dõi `Pts(b)` thay đổi từ đối tượng của `a` sang đối tượng mới. Một phân tích **flow-insensitive** có thể gộp cả hai đối tượng vào `Pts(b)` tại mọi điểm, rồi cho rằng phép ghi `b.value = 3` **có thể** ảnh hưởng tới `a.value`, dù đường đi thực không cho phép. Đó là một nguồn false positive có thể giải thích bằng mô hình.

### Mối quan hệ với call graph

Alias và call graph hỗ trợ nhau:
- Muốn biết một lời gọi ảo có thể tới phương thức nào, có thể cần **kiểu động/đối tượng receiver** từ points-to.
- Muốn biết một tham chiếu có thể trỏ tới đâu, cần xét **side effect** của các phương thức được gọi.

Vì thế công cụ có thể phải tính lặp hai loại thông tin đến trạng thái ổn định. Nếu dùng xấp xỉ quá rộng cho một phía, độ không chắc chắn sẽ lan sang phía kia.

## 10. Aliasing và phát hiện lỗi nullness

Hai tham chiếu có thể cùng trỏ đối tượng không có nghĩa chúng luôn cùng trạng thái null sau các phép gán lại. Xét:

```java
static int readLength(StringBuilder given) {
    StringBuilder alias = given;
    given = new StringBuilder("ok");
    return alias.length();
}
```

Lệnh `given = new StringBuilder("ok")` chỉ khiến **tham số cục bộ `given`** khác null. `alias` vẫn chứa tham chiếu được nhận từ caller; nếu caller truyền `null`, `alias.length()` sẽ ném `NullPointerException`.

Một analyzer hiểu alias phải phân biệt:
1. `alias = given` sao chép tham chiếu **tại thời điểm đó**;
2. sau `given = new ...`, hai biến không còn nhất thiết bằng nhau;
3. thông tin “`given` hiện non-null” **không chứng minh** `alias` non-null.

Ngược lại:

```java
static int guardedLength(StringBuilder given) {
    StringBuilder alias = given;
    if (alias == null) {
        return 0;
    }
    return given.length();
}
```

Ở đây `given` và `alias` đã nhận cùng tham chiếu và không bị gán lại. Nếu `alias != null` trên đường còn lại thì `given != null`, nên lời gọi `given.length()` không thể gặp NPE **do receiver null**. Một analyzer không truyền thông tin qua alias có thể báo sai.

**Lưu ý về concurrency:** các ví dụ trên dùng biến cục bộ và không có thay đổi bất thường qua shared mutable state. Với field có thể bị thread khác cập nhật giữa hai lần đọc, kết luận cần thêm các quy tắc Java Memory Model; không được lấy bằng chứng về biến cục bộ và áp nguyên cho mọi field mutable.

## 11. Aliasing và taint analysis: đường source–sink có thể đi qua object

Phân tích bảo mật theo dõi thông tin từ **source** (dữ liệu không tin cậy) qua các phép truyền giá trị tới **sink** (API nhạy cảm). Nếu dữ liệu được lưu vào field của một đối tượng rồi đọc qua tham chiếu khác, alias analysis giúp nối đường luồng dữ liệu.

Ví dụ minh họa trong một ứng dụng Java nhận giá trị từ HTTP:

```java
final class QueryHolder {
    String username;
}

void lookup(HttpServletRequest request, Connection connection)
        throws SQLException {
    QueryHolder first = new QueryHolder();
    QueryHolder second = first; // Cùng một đối tượng

    first.username = request.getParameter("user"); // Source
    String sql = "SELECT id FROM users WHERE username = '"
            + second.username + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) { // Sink
        // Đọc kết quả...
    }
}
```

Đoạn trên minh họa một luồng dữ liệu **không an toàn**: giá trị từ request được ghi qua `first.username`, nhưng lại đọc qua `second.username` rồi ghép vào chuỗi SQL. Nếu bỏ qua alias giữa `first` và `second`, công cụ có thể **mất đường taint** và không báo nguy cơ SQL injection.

**Điều kiện để kết luận chính xác:** phải kiểm tra điểm vào thực tế của HTTP, giá trị được truyền tới sink, cách tạo câu lệnh SQL và khả năng ràng buộc tham số. Không phải cứ hai object “có thể alias” là dữ liệu chắc chắn đi đến sink. Một cảnh báo SAST có thể chỉ biểu diễn **khả năng** cần kiểm tra thêm.

Cách sửa khi giá trị thay đổi là **dữ liệu của một tham số SQL**:

```java
String sql = "SELECT id FROM users WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, second.username);
    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả...
    }
}
```

`PreparedStatement` với placeholder tách **giá trị tham số** khỏi cú pháp truy vấn, trong điều kiện sử dụng đúng và driver tuân thủ hợp đồng. Nó không tự áp dụng cho tên bảng/cột động, và không có nghĩa các phép kiểm tra nghiệp vụ khác đều không cần thiết.

Ngoài bảo mật, alias analysis còn giúp tìm resource được đóng qua một tham chiếu rồi sử dụng qua tham chiếu khác, hoặc một đối tượng mutable bị chia sẻ ngoài ý muốn. Cần kết hợp quy tắc API, đường điều khiển và tính khả thi, chứ không thể coi alias tự nó là lỗi.

## 12. Alias, escape và chia sẻ giữa các luồng

Một đối tượng **escape** khi tham chiếu tới nó đi ra khỏi phạm vi đang phân tích, chẳng hạn được trả về, lưu vào field, hoặc truyền cho thành phần khác. Escape analysis giúp công cụ suy luận đối tượng nào có thể bị bên ngoài thay đổi và đối tượng nào vẫn cục bộ.

```java
final class Registry {
    private final Box shared = new Box(0);

    Box expose() {
        return shared;
    }
}

Registry registry = new Registry();
Box first = registry.expose();
Box second = registry.expose();

first.value = 7;
System.out.println(second.value); // 7
```

Ở ví dụ này, hai lần gọi `expose()` trả cùng đối tượng `shared`. Nếu công cụ giả định “mỗi lần gọi phương thức tạo một đối tượng mới” chỉ vì hai lời gọi khác nhau, nó sẽ sai.

Với đa luồng, cùng đối tượng được nhiều luồng truy cập **có thể** tạo điều kiện xảy ra data race, nhưng **alias không đủ** để kết luận có race. Cần có các truy cập xung đột, khả năng xảy ra đồng thời và không có quan hệ đồng bộ thích hợp.

```java
final class Counter {
    int count;
}

Counter counter = new Counter();
Counter alsoCounter = counter;

// Nếu các luồng khác nhau đồng thời thực hiện:
// counter.count++;
// alsoCounter.count++;
// thì cần cơ chế đồng bộ hoặc cập nhật nguyên tử phù hợp.
```

`count++` là phép đọc–sửa–ghi, không tự trở thành nguyên tử chỉ vì hai biến tham chiếu cùng một đối tượng. Ngược lại, nếu mọi thao tác được đồng bộ hóa đúng hoặc chỉ chạy trên một luồng, alias không có nghĩa lỗi cạnh tranh xảy ra.

### Đối tượng bất biến làm giảm rủi ro cập nhật chia sẻ

`String` là bất biến (*immutable*). Hai biến có thể alias cùng một `String` mà không thể sửa nội dung đối tượng đó bằng một thao tác như `append`.

```java
String a = "A";
String b = a;

a = a + "B";               // a nhận tham chiếu tới String khác
System.out.println(a);     // AB
System.out.println(b);     // A
```

Việc gán lại `a` không làm thay đổi `String` ban đầu mà `b` đang trỏ. Tuy vậy, **bất biến của một object** không bảo đảm toàn bộ đồ thị đối tượng liên quan đều bất biến, cũng không tự xóa bỏ các vấn đề như rò rỉ thông tin hoặc sai phạm vi chia sẻ.

## 13. Đọc cảnh báo có liên quan đến alias

Khi công cụ phân tích Java báo “giá trị có thể bị thay đổi ngoài ý muốn” hoặc “dữ liệu không tin cậy có thể đến sink”, nên xem câu chuyện dữ liệu qua các điểm ghi–đọc:

| Câu hỏi triage | Cách tìm bằng chứng |
| --- | --- |
| Hai biến có thực sự trỏ cùng đối tượng không? | Kiểm tra lệnh gán, khởi tạo, nhánh, `==`, points-to hoặc đường witness |
| Đây là **must alias** hay chỉ **may alias**? | Xem model có hợp các nhánh hoặc gom nhiều allocation site không |
| Phép ghi là ghi **tham chiếu** hay ghi **field/phần tử**? | Xem vế trái, access path và object graph |
| Field hoặc index có thể cùng vị trí không? | Xem field sensitivity, quan hệ chỉ số và kiểu mảng |
| Cập nhật có thể là strong update không? | Kiểm tra đối tượng trừu tượng là singleton hay summary của nhiều instance |
| Có lời gọi hàm/alias qua tham số hoặc return không? | Xem interprocedural summary và side effect |
| Đối tượng có escape hoặc có thể bị thread khác sửa không? | Xem caller, static/shared field, concurrency và đồng bộ |
| Đường tới lỗi có khả thi không? | Xem CFG, điều kiện nhánh, entrypoint, mô hình framework và trace |

### Một false positive do gộp điểm cấp phát

Giả sử analyzer gom mọi đối tượng tạo trong một vòng lặp tại cùng lệnh `new` thành `O_loop`. Nó có thể báo hai phần tử mảng khác nhau “may alias” dù mỗi iteration thật sự tạo một đối tượng khác. Vấn đề không nhất thiết nằm ở quy tắc phát hiện; có thể nằm ở **độ thô của heap abstraction**.

Cách xử lý không phải luôn suppress cảnh báo. Hãy xác định liệu đường lỗi được đề xuất có **khả thi** trên đối tượng thật không, có test tái hiện không, và mô hình có giải thích được sự bất định hay không. Nếu chỉ có một cảnh báo “may alias” từ mô hình quá rộng, nên trình bày đó là **nguy cơ chưa được chứng minh**, không phải lỗi chắc chắn.

### Một false negative do bỏ qua side effect

Một analyzer coi `update(profile)` là “pure function” nhưng thực tế phương thức thay `profile.name`, rồi nơi khác đọc field qua alias. Nếu không mô hình hóa tác dụng phụ, công cụ có thể tưởng field chưa thay đổi và bỏ sót nullness/taint. Đây là ví dụ vì sao một mô hình sai có thể tạo **sự im lặng nguy hiểm**, không chỉ cảnh báo thừa.

**Nguyên tắc:** phân tích bảo thủ nhằm giữ các khả năng có thể xảy ra; kết quả “may alias” cho thấy một điều **chưa loại trừ được**, không phải bằng chứng chương trình thực tế đã chia sẻ đối tượng ở một lần chạy cụ thể.

## 14. Đưa phân tích alias vào IDE, build và CI

Các công cụ phân tích tĩnh Java làm việc trên những biểu diễn khác nhau: AST ở mã nguồn, bytecode, CFG, IR/SSA và các miền trừu tượng. **Alias analysis** có thể là bước ẩn bên trong quy tắc nullness, resource leak, data race hoặc taint, chứ không nhất thiết xuất hiện như một báo cáo độc lập.

Một quy trình khả thi:

1. **Trong IDE:** dùng kiểm tra kiểu/nullness, lần theo định nghĩa và tham chiếu, xem việc tạo object và gán lại tham chiếu. Với cảnh báo, vẽ sơ đồ `variable → object → field` cho đoạn mã nhỏ trước khi quyết định.
2. **Trong build:** dùng quy tắc phù hợp với mã nguồn hoặc bytecode và kết hợp test. Các công cụ như PMD, Error Prone, SpotBugs có phạm vi/cơ chế phát hiện khác nhau; **không mặc định** tất cả có points-to analysis liên thủ tục sâu.
3. **Trong CI:** ưu tiên cảnh báo mới có đường dữ liệu từ nguồn tới điểm sử dụng nhạy cảm, lưu phiên bản công cụ, mô hình thư viện và tập đầu vào phân tích. Khi công cụ có trace, lưu chuỗi gán, alias, field write và field read liên quan.
4. **Với mã quan trọng:** có thể dùng phân tích bảo mật có mô hình heap/alias chuyên sâu, đi kèm integration test khi dữ liệu qua framework, reflection hoặc dependency injection.
5. **Trong triage:** phân biệt loại alias, độ sâu mô hình và khả năng tái hiện. Đưa ca lỗi đã xác thực vào regression test; chỉ suppress cục bộ có giải thích khi có cơ sở.

Dữ liệu về proxy, callback, reflection, JNI và framework có thể ảnh hưởng call graph và points-to. Vì vậy không nên kết luận một cảnh báo là sai chỉ vì IDE không thấy đường gọi trực tiếp từ nguồn Java.

## 15. Tự kiểm tra

**Bài 1 – Sao chép tham chiếu và gán lại**

```java
Box a = new Box(2);
Box b = a;
b.value = 5;
b = new Box(8);
a.value = 10;
```

Hãy xác định giá trị `a.value`, `b.value` cuối đoạn và quan hệ alias giữa `a` với `b` tại đầu và cuối đoạn.

**Bài 2 – May alias**

```java
Box x = new Box(1);
Box y = new Box(2);
Box p = flag ? x : y;
p.value = 6;
```

Nếu không biết `flag`, có thể khẳng định `x.value == 6` không? `Pts(p)` gồm những đối tượng nào?

**Bài 3 – Mảng và chỉ số**

```java
int[] a = {1, 2};
int[] b = a;
int i = 0;
int j = 1;
b[i] = 9;
int result = a[j];
```

`a` và `b` có alias không? Hai lần truy cập phần tử có phải cùng vị trí không? Giá trị `result` bằng bao nhiêu?

**Bài 4 – Tham số phương thức**

```java
static void replace(Box input) {
    input.value = 3;
    input = new Box(9);
}

Box item = new Box(0);
replace(item);
```

Sau lời gọi, `item.value` bằng bao nhiêu? Tại sao `input = new Box(9)` không làm `item` trỏ đối tượng mới?

**Bài 5 – Đọc cảnh báo bảo mật**

Giá trị request được ghi vào `a.query`, trong khi SQL sink đọc `b.query`. Analyzer thấy `Pts(a) ∩ Pts(b)` khác rỗng. Như vậy đã chứng minh SQL injection thực sự xảy ra chưa? Cần thêm bằng chứng gì?

**Bài 6 – Phân biệt object identity**

Hai biến `String` có `a.equals(b) == true`. Có thể suy ra `a == b` luôn `true` không? Nếu cả hai là `null`, có thể nói chúng cùng trỏ một object không?

### Gợi ý đáp án

1. Sau `b.value = 5`, cả `a` và `b` trỏ cùng đối tượng có `value == 5`. Sau `b = new Box(8)`, chúng tách nhau; cuối đoạn `a.value == 10`, `b.value == 8`. Quan hệ lúc đầu là **must alias**, cuối là **no alias** trong đoạn đã cho.
2. Không: nếu `flag == false`, `p` trỏ `y` nên `x.value` vẫn bằng 1. `Pts(p)` chứa đối tượng của `x` và đối tượng của `y`; đây là **may alias** giữa `p` và `x` khi chưa biết `flag`.
3. `a` và `b` alias cùng mảng. Tuy nhiên `a[j]` là phần tử chỉ số 1, còn `b[i]` là chỉ số 0, nên **không cùng ô nhớ** trong trường hợp này. `result == 2`.
4. `item.value == 3`. Lệnh sửa field qua `input` tác động lên đối tượng mà `item` trỏ đến. Phép gán lại `input` sau đó chỉ thay biến tham số cục bộ, do Java **truyền giá trị tham chiếu**.
5. **Chưa.** Giao tập points-to là dấu hiệu có thể alias theo mô hình; còn cần đường source–sink khả thi, loại field, trạng thái dữ liệu, cách tạo SQL, hợp đồng API, caller/entrypoint và kiểm chứng nếu có thể.
6. Không. `String.equals` so nội dung; hai đối tượng String khác nhau có thể có nội dung bằng nhau. Hai tham chiếu cùng `null` bằng nhau theo `==` nhưng **không chỉ tới object nào**.

**Ghi nhớ:** **Alias là quan hệ về định danh đối tượng**, không phải tên biến hay nội dung bằng nhau. Hai tham chiếu có thể cùng trỏ một đối tượng; viết qua một tham chiếu có thể đổi dữ liệu đọc qua tham chiếu khác. Muốn phân tích tĩnh Java đúng, phải phân biệt **must/may/no alias**, gán lại tham chiếu với cập nhật heap, cùng đối tượng với cùng field/phần tử, và hiểu giới hạn của points-to abstraction. Khi đọc cảnh báo trong IDE, build hoặc CI, hãy hỏi *đường đọc–ghi nào là khả thi, công cụ đã giả định gì và còn thiếu bằng chứng nào* trước khi kết luận lỗi hay false positive.
