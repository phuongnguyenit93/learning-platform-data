# Phân biệt trường đối tượng, phần tử mảng và trạng thái static

> **Bối cảnh:** Bài thuộc chương **Bộ nhớ và alias** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tìm hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java — đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, cách đọc cảnh báo/false positive và tích hợp công cụ vào IDE, build, CI. Bài này tập trung vào ba hình thức truy cập dữ liệu thường gặp: **`object.field`**, **`array[index]`** và **`ClassName.staticField`**; đồng thời giải thích vì sao một công cụ không thể suy luận đúng nếu bỏ qua quan hệ **alias** giữa các tham chiếu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến cục bộ/tham số giữ tham chiếu**, **trường instance**, **phần tử mảng** và **trường `static`** trong Java.
2. Giải thích **aliasing**: hai biểu thức tham chiếu cùng một đối tượng/mảng, và phân biệt *gán lại tham chiếu* với *sửa dữ liệu của đối tượng được tham chiếu*.
3. Theo dõi bằng tay tác động của các phép gán `a.field = ...`, `arr[i] = ...` và `Counter.total = ...` lên những biểu thức khác.
4. Mô tả cách phân tích tĩnh xây quan hệ **points-to**, nhận diện **allocation site**, **heap location**, **field sensitivity** và **array-index sensitivity**.
5. Phân biệt **strong update** và **weak update** khi một tham chiếu có thể trỏ đến nhiều đối tượng.
6. Nhận ra những lỗi thực tế: null dereference, array index error, array store error, dùng sai trạng thái static, rò rỉ tài nguyên và luồng dữ liệu không đáng tin cậy qua field/mảng.
7. Đọc cảnh báo Java có thông tin heap/alias, xác minh đường thực thi và đánh giá false positive khi phân tích trong IDE, build và CI.

## 1. Bốn nơi chứa giá trị rất dễ bị nhầm

Ví dụ:

```java
final class Order {
    int quantity;                  // Trường instance
    static int totalOrders;        // Trường static của lớp
}

static void example() {
    Order order = new Order();     // Biến cục bộ giữ tham chiếu
    int[] counts = new int[3];    // Biến cục bộ giữ tham chiếu mảng

    order.quantity = 4;           // Ghi trường của đối tượng
    counts[1] = 8;                // Ghi phần tử mảng
    Order.totalOrders = 1;        // Ghi trường static
}
```

Những biểu thức này đều có dấu `=`, nhưng **địa chỉ logic** mà chúng thay đổi không giống nhau.

| Biểu thức | Đối tượng/vùng logic chứa giá trị | Khóa định vị dữ liệu | Có phụ thuộc alias của tham chiếu? |
| --- | --- | --- | --- |
| `order` | Biến cục bộ của lời gọi hiện tại | Slot/biến cục bộ `order` | Giá trị của nó là tham chiếu; gán lại không đổi đối tượng cũ |
| `order.quantity` | Trường instance của đối tượng được `order` trỏ tới | **Đối tượng + trường `quantity`** | **Có**: alias cùng đối tượng thấy cùng trường |
| `counts[1]` | Phần tử thuộc một đối tượng mảng | **Đối tượng mảng + chỉ số `1`** | **Có**: alias cùng mảng thấy cùng phần tử |
| `Order.totalOrders` | Trường static liên kết với lớp khi được nạp/khởi tạo | **Lớp runtime + trường static** (cần xét class loader) | Không cần một instance `Order` cụ thể |

Không nên hiểu bảng là một sơ đồ vật lý chính xác của JVM: vị trí vật lý của field hoặc mảng phụ thuộc runtime/VM. Khi phân tích tĩnh, ta dùng **địa chỉ bộ nhớ logic**, đủ để phân biệt nơi ghi và nơi đọc.

### 1.1. Biến tham chiếu không phải đối tượng

```java
Order first = new Order();
Order second = first;
```

Ở đây có **hai biến tham chiếu** nhưng **một đối tượng `Order`**. `first` và `second` cùng trỏ đến đối tượng đó.

Ngược lại:

```java
Order first = new Order();
Order second = new Order();
```

Có **hai đối tượng khác nhau** dù cả hai mang kiểu `Order` và các field ban đầu có cùng giá trị mặc định.

### 1.2. Java truyền đối số theo giá trị, kể cả tham chiếu

```java
static void replace(Order order) {
    order = new Order(); // Chỉ đổi bản sao tham chiếu ở callee
    order.quantity = 99;
}

static void mutate(Order order) {
    order.quantity = 7; // Sửa đối tượng dùng chung
}

static void demonstrate() {
    Order original = new Order();
    original.quantity = 1;

    replace(original);
    System.out.println(original.quantity); // 1

    mutate(original);
    System.out.println(original.quantity); // 7
}
```

Tham số `order` nhận **bản sao giá trị tham chiếu**. Vì vậy, việc gán `order = new Order()` không gán lại `original` ở caller; nhưng `order.quantity = 7` khi hai tham chiếu vẫn cùng trỏ tới một đối tượng thì làm field thay đổi.

Đây là nền tảng để phân tích alias và tác dụng phụ liên phương thức.

## 2. Trường instance: phụ thuộc đúng đối tượng nhận phép truy cập

Mỗi đối tượng có trạng thái trường instance **của riêng nó**, ngoại trừ trường hợp cùng một đối tượng được truy cập qua nhiều alias.

```java
final class Account {
    int balance;
}

static void example() {
    Account alice = new Account();
    Account bob = new Account();
    Account alias = alice;

    alice.balance = 100;
    bob.balance = 50;
    alias.balance += 20;

    System.out.println(alice.balance); // 120
    System.out.println(bob.balance);   // 50
    System.out.println(alias.balance); // 120
}
```

Tại thời điểm `alias.balance += 20`, `alias` trỏ cùng đối tượng với `alice` nên phép ghi đó tương đương cập nhật `alice.balance`. Nhưng `bob` trỏ đối tượng khác, không chịu tác động.

Một địa chỉ logic có thể viết:

```text
o1 = đối tượng Account của alice
o2 = đối tượng Account của bob

Heap[o1, balance] = 120
Heap[o2, balance] = 50

PointsTo(alice) = {o1}
PointsTo(alias) = {o1}
PointsTo(bob)   = {o2}
```

**Cùng tên field không có nghĩa cùng ô nhớ.** Hai biểu thức `alice.balance` và `bob.balance` cùng nhắc đến `balance` nhưng có receiver khác.

### 2.1. Đường truy cập field có thể đi qua nhiều tham chiếu

```java
final class Customer {
    Profile profile;
}

final class Profile {
    String email;
}

static String readEmail(Customer customer) {
    return customer.profile.email;
}
```

Để suy luận về `customer.profile.email`, cần xét ít nhất hai phép dereference:

1. `customer` có thể `null` không?
2. `customer.profile` có thể `null` không?

Ngay cả khi cả hai không `null`, giá trị `email` vẫn có thể `null`. Trạng thái của **đối tượng Profile được trỏ tới** quyết định kết quả, không phải chỉ tên biến `customer`.

### 2.2. Giá trị mặc định của field

Một field instance thông thường có giá trị mặc định theo Java:

| Kiểu field | Giá trị mặc định |
| --- | --- |
| `boolean` | `false` |
| `byte`, `short`, `int`, `long` | `0` phù hợp kiểu |
| `float`, `double` | `0.0` phù hợp kiểu |
| `char` | `'\u0000'` |
| Kiểu tham chiếu, kể cả array | `null` |

Ví dụ:

```java
final class Message {
    String body;  // null trước khi được gán giá trị khác
    int retries;  // 0
}

static int length(Message message) {
    return message.body.length(); // Biên dịch được, nhưng có thể NPE
}
```

Giá trị mặc định của field **khác với definite assignment của biến cục bộ**. Việc `javac` chấp nhận đọc `message.body` không chứng minh ứng dụng đã khởi tạo `body` đúng hợp đồng.

Blank `final` field có thêm quy tắc definite assignment trong constructor/initializer; không nên đánh đồng với field không phải `final`.

## 3. Phần tử mảng: phụ thuộc đối tượng mảng và chỉ số

Trong Java, **mảng là đối tượng**; biến `int[] values` chứa tham chiếu tới đối tượng mảng. Mỗi phần tử có trạng thái riêng theo **chỉ số**, nhưng tất cả vẫn thuộc cùng đối tượng mảng.

```java
static void example() {
    int[] numbers = new int[3];
    int[] alias = numbers;
    int[] other = new int[3];

    numbers[0] = 10;
    alias[1] = 20;
    other[0] = 99;

    System.out.println(numbers[0]); // 10
    System.out.println(numbers[1]); // 20
    System.out.println(other[0]);   // 99
}
```

Phân biệt logic:

```text
a1 = đối tượng mảng của numbers và alias
a2 = đối tượng mảng của other

Heap[a1, index 0] = 10
Heap[a1, index 1] = 20
Heap[a2, index 0] = 99
```

**Chỉ số là một phần của vị trí bộ nhớ.** Nếu phân tích gộp toàn bộ các phần tử vào một trạng thái duy nhất, phép ghi `numbers[1] = 20` có thể làm mất thông tin chính xác về `numbers[0]`.

### 3.1. Kiểm tra mảng có nhiều loại lỗi khác nhau

```java
static int readAt(int[] data, int index) {
    return data[index];
}
```

Công cụ cần phân biệt:

- `data == null` → `NullPointerException`;
- `index < 0` → `ArrayIndexOutOfBoundsException` khi mảng khác `null`;
- `index >= data.length` → `ArrayIndexOutOfBoundsException`;
- `0 <= index < data.length` và `data != null` → truy cập phần tử hợp lệ.

Một biện pháp kiểm tra tường minh:

```java
static int readAt(int[] data, int index) {
    if (data == null) {
        throw new IllegalArgumentException("data must not be null");
    }
    if (index < 0 || index >= data.length) {
        throw new IllegalArgumentException("invalid index");
    }
    return data[index];
}
```

Phương thức đã **thay đổi chính sách xử lý lỗi** thành `IllegalArgumentException` ở đầu vào không hợp lệ; điều đó khác với việc nói mọi lỗi đã biến mất. Trên đường tới `data[index]`, những điều kiện cho phép chứng minh không còn lỗi null và ngoài phạm vi chỉ số.

### 3.2. Phần tử mảng tham chiếu có thể `null`

```java
static int firstNameLength() {
    String[] names = new String[2];
    return names[0].length(); // NPE vì names[0] mặc định null
}
```

Mảng `names` đã được tạo, độ dài là 2, chỉ số 0 hợp lệ — nhưng **phần tử tham chiếu** `names[0]` mặc định `null`. Nullability của **mảng** và nullability của **phần tử** là hai thuộc tính độc lập.

### 3.3. Array store check khác kiểm tra chỉ số

Java cho phép covariance đối với mảng tham chiếu, nhưng kiểm tra kiểu phần tử được thực hiện tại runtime:

```java
static void demonstrateArrayStore() {
    String[] strings = new String[1];
    Object[] objects = strings;

    objects[0] = "ok";              // Hợp lệ
    // objects[0] = Integer.valueOf(1); // ArrayStoreException tại runtime
}
```

Khi bỏ chú thích dòng cuối, mã biên dịch được vì kiểu tĩnh của `objects` là `Object[]`, nhưng đối tượng mảng runtime là `String[]`. Phép ghi `Integer` không tương thích và ném `ArrayStoreException`.

Đây là một trường hợp mà **kiểu tĩnh của tham chiếu không đủ** để biết thao tác ghi có thành công hay không; cần xét loại đối tượng mảng thực tế.

### 3.4. Mảng nhiều chiều là mảng của các tham chiếu tới mảng

```java
static void nested() {
    int[][] matrix = new int[2][];
    matrix[0] = new int[] {1, 2};
    // matrix[1] vẫn null
    System.out.println(matrix[0][1]); // 2
}
```

`matrix` trỏ đến mảng ngoài. Mỗi phần tử của mảng ngoài là tham chiếu tới **một mảng con**, và có thể `null`. Ngoài ra, hai phần tử mảng ngoài có thể trỏ cùng một mảng con:

```java
int[] row = new int[] {1, 2};
int[][] matrix = new int[][] {row, row};
matrix[0][0] = 9;
System.out.println(matrix[1][0]); // 9
```

Phân tích array aliasing phải nhận diện rằng `matrix[0]` và `matrix[1]` cùng trỏ tới `row`, chứ không giả định các hàng độc lập.

## 4. Trường static: trạng thái liên kết với lớp, không với một instance

Trường `static` thuộc về **khai báo lớp** trong ngữ nghĩa Java. Nhiều instance của cùng lớp có thể đọc/ghi cùng trạng thái static; lời gọi cũng có thể truy cập mà không cần tạo một instance.

```java
final class VisitCounter {
    static int visits = 0;
    int ownVisits = 0;

    void visit() {
        visits++;
        ownVisits++;
    }
}

static void example() {
    VisitCounter first = new VisitCounter();
    VisitCounter second = new VisitCounter();

    first.visit();
    first.visit();
    second.visit();

    System.out.println(VisitCounter.visits); // 3
    System.out.println(first.ownVisits);      // 2
    System.out.println(second.ownVisits);     // 1
}
```

Ở đây:

- `ownVisits` là field instance: `first` và `second` có giá trị riêng.
- `visits` là field static: cả hai phương thức `visit()` đọc/ghi **cùng một biến static** tương ứng với lớp runtime được nạp.

Nên truy cập bằng `VisitCounter.visits` để thể hiện rõ đây là trạng thái lớp, thay vì qua một biến instance.

### 4.1. Static không có nghĩa “một biến chung duy nhất trên mọi JVM”

Trong một chương trình Java bình thường, mỗi bản định nghĩa lớp khi được nạp có trạng thái static tương ứng; **class loader khác nhau** có thể nạp các lớp cùng tên thành những kiểu/runtime class khác nhau, do đó trạng thái static cũng được tách biệt. Hai tiến trình JVM khác nhau không chia sẻ field static chỉ vì cùng chạy một mã nguồn.

Vì vậy, khi một công cụ mô hình hóa `Config.current`, địa chỉ logic của field nên gắn với **danh tính lớp runtime**, không gắn với một đối tượng `Config` bất kỳ.

### 4.2. `static final` không có nghĩa trạng thái sâu bất biến

```java
import java.util.ArrayList;
import java.util.List;

final class Registry {
    static final List<String> NAMES = new ArrayList<>();
}

static void example() {
    Registry.NAMES.add("Alice"); // Hợp lệ: thay đổi nội dung list
}
```

`final` ở đây ngăn **gán lại trường `NAMES`**, nhưng không làm đối tượng `ArrayList` được tham chiếu trở thành immutable. Những lời gọi khác đọc `Registry.NAMES` có thể quan sát nội dung được thêm vào.

Cùng logic:

```java
final class Settings {
    static final int[] FLAGS = new int[2];
}

static void setFlag() {
    Settings.FLAGS[0] = 1; // Hợp lệ dù FLAGS là static final
}
```

Một analyzer muốn kiểm tra bất biến dữ liệu không thể chỉ tìm từ khóa `final`; phải xét **mutation qua alias** của đối tượng được field lưu.

### 4.3. Trạng thái static và thứ tự khởi tạo

```java
final class Limits {
    static int maxConnections = 10;
    static String endpoint;

    static void use() {
        System.out.println(endpoint.length()); // Có thể NPE
    }
}
```

`maxConnections` được khởi tạo rõ ràng thành 10 khi lớp được khởi tạo. `endpoint` chưa có gán khác, nên có giá trị mặc định `null`. Không phải vì field là static mà nó chắc chắn “đã cấu hình”.

Một công cụ phân tích sâu hơn có thể cần xét static initializer, thứ tự khởi tạo lớp, đường chạy trước khi cấu hình, hoặc các phương thức ghi vào static field. Các trường hợp khởi tạo vòng giữa các lớp, class loader đặc biệt và reflection làm bài toán phức tạp hơn.

### 4.4. State static tạo phụ thuộc ẩn giữa các lời gọi

```java
final class FeatureSwitch {
    static boolean enabled;

    static void enable() {
        enabled = true;
    }

    static boolean isEnabled() {
        return enabled;
    }
}
```

Một lời gọi `FeatureSwitch.enable()` ảnh hưởng kết quả của **mọi lời gọi sau** tới `FeatureSwitch.isEnabled()` trong cùng trạng thái lớp/JVM phù hợp. Không có tham số hoặc return truyền giá trị giữa hai lời gọi, nhưng chúng liên kết qua **static heap state**.

Đây là lý do phân tích liên phương thức chỉ theo dõi đối số/return sẽ bỏ lỡ một số phụ thuộc trạng thái.

## 5. Ba hình thức truy cập, ba loại địa chỉ bộ nhớ logic

Ta có thể đặt cạnh nhau:

```java
final class Bucket {
    int value;
    static int total;

    Bucket(int value) {
        this.value = value;
    }
}

static void update(Bucket bucket, int[] array) {
    bucket.value = 10;
    array[0] = 20;
    Bucket.total = 30;
}
```

Sơ đồ khái niệm:

```mermaid
flowchart TD
    B["Biến bucket"] --> O["Đối tượng Bucket o1"]
    O --> F["o1.value = 10"]
    A["Biến array"] --> AR["Đối tượng mảng a1"]
    AR --> I["a1[0] = 20"]
    CL["Lớp runtime Bucket"] --> ST["Bucket.total = 30"]
```

Phép ghi trong `update` có thể mô hình hóa:

```text
WriteField(o1, "value", 10)
WriteArray(a1, 0, 20)
WriteStatic(Bucket, "total", 30)
```

**Không thể dùng chung một khóa chỉ gồm tên `value` hoặc số `0` cho mọi đối tượng.** Nếu hai đối tượng có cùng field `value`, chúng vẫn có địa chỉ logic khác nhau. Nếu hai mảng đều có phần tử chỉ số 0, phần tử đó vẫn độc lập trừ khi hai tham chiếu thực chất cùng trỏ vào một mảng.

### Bảng so sánh tổng hợp

| Tiêu chí | Field instance | Phần tử mảng | Field static |
| --- | --- | --- | --- |
| Cú pháp thường thấy | `obj.field` | `arr[i]` | `Type.field` |
| Cần tham chiếu tới instance? | Có, trừ trường hợp đặc biệt cú pháp `this` vẫn đại diện instance | Có, mảng là đối tượng | Không cần instance |
| Khóa vị trí logic | Object + tên field | Array object + chỉ số | Runtime class + tên field |
| Gây NPE khi receiver null? | Có thể | Có thể | Truy cập qua tên lớp không cần dereference instance |
| Lỗi riêng cần xem | Field nullable, alias, khởi tạo | NPE, chỉ số, loại mảng, phần tử nullable | Thứ tự khởi tạo, chia sẻ toàn cục, data race |
| Thay đổi giữa các instance? | Có | Có giữa các mảng | Dùng chung cho mọi instance trong cùng runtime class |
| Phân tích cần biết | Points-to receiver và field | Points-to array, chỉ số và kiểu runtime | Class identity, static initialization, các lời gọi ghi/đọc |

**Lưu ý về Java:** Java cho phép truy cập static field bằng cú pháp qua biểu thức tham chiếu, nhưng cách viết này dễ gây hiểu nhầm. Với một biểu thức receiver, nó còn có thể được đánh giá để lấy tác dụng phụ dù truy cập cuối cùng là static; vì vậy nên ưu tiên `Type.field` và không đơn giản hóa mọi biểu thức static access thành thao tác hoàn toàn không có đánh giá receiver.

## 6. Alias: khi hai biểu thức chỉ cùng một vị trí

**Alias** xảy ra khi hai biểu thức có thể trỏ tới cùng đối tượng hoặc cùng vị trí bộ nhớ logic.

```java
final class Item {
    int quantity;
}

static void example() {
    Item a = new Item();
    Item b = a;
    Item c = new Item();

    a.quantity = 1;
    b.quantity = 2;

    System.out.println(a.quantity); // 2
    System.out.println(c.quantity); // 0
}
```

Trong ví dụ:

- `a` và `b` là **must-alias** tại thời điểm sau `b = a`: chúng chắc chắn cùng tham chiếu `Item`, vì cả hai chưa gán lại.
- `a` và `c` là **must-not-alias**: mỗi đối tượng được tạo bởi hai biểu thức `new` riêng trong lần thực thi đang xét.
- Trong chương trình có nhánh hoặc gọi thư viện, một cặp tham chiếu có thể là **may-alias**: tùy đường đi, chúng có thể cùng hoặc khác đối tượng.

### 6.1. Must-alias, may-alias và must-not-alias

| Quan hệ | Ý nghĩa | Hệ quả cho phép ghi |
| --- | --- | --- |
| **Must-alias** | Chắc chắn trỏ cùng đối tượng ở mọi trạng thái khả thi đang xét | Ghi qua tham chiếu này chắc chắn ảnh hưởng đọc qua tham chiếu kia |
| **May-alias** | Có ít nhất một trạng thái khả thi hoặc trạng thái mà mô hình chưa loại trừ việc trỏ cùng đối tượng | Phải bảo thủ: ghi *có thể* ảnh hưởng |
| **Must-not-alias** | Không thể trỏ cùng đối tượng theo mô hình được chứng minh | Ghi một bên không ảnh hưởng ô instance của bên kia |

Phân tích tĩnh thường phải xử lý **may-alias** bảo thủ. Một kết quả `PointsTo(a) ∩ PointsTo(b) != ∅` cho biết *không loại trừ alias*; chưa chắc đã tồn tại đường runtime thực sự khiến alias xảy ra nếu points-to set là xấp xỉ trên.

## 7. Points-to analysis: biến nào có thể trỏ đến đối tượng nào?

Trong nhiều bộ phân tích, **points-to analysis** gán cho mỗi biến tham chiếu một **tập những đối tượng trừu tượng** mà biến có thể trỏ tới.

Ví dụ:

```java
static void choose(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    Item selected;
    if (flag) {
        selected = first;
    } else {
        selected = second;
    }

    selected.quantity = 5;
}
```

Đặt `o1` và `o2` là các đối tượng trừu tượng tương ứng với hai vị trí `new Item()`:

```text
PointsTo(first)    = {o1}
PointsTo(second)   = {o2}
PointsTo(selected) = {o1, o2} tại điểm join
```

Điều này **không** có nghĩa một lời gọi runtime khiến `selected` đồng thời trỏ cả hai. Nó có nghĩa **qua những đường thực thi khác nhau**, `selected` có thể trỏ `o1` hoặc `o2`.

### 7.1. Allocation site là gì?

Một cách trừu tượng hóa phổ biến là dùng **allocation site** — vị trí mã có `new` — để đặt tên cho các đối tượng có thể tạo tại đó.

```java
static Item createMany(int count) {
    Item last = null;
    for (int i = 0; i < count; i++) {
        last = new Item(); // Cùng một allocation site, nhiều object runtime
    }
    return last;
}
```

Mỗi lần chạy vòng có thể tạo đối tượng runtime khác nhau, nhưng một phân tích *allocation-site-sensitive* đơn giản có thể biểu diễn nhiều đối tượng này bằng **cùng một abstract object**. Đây là đánh đổi nhằm giữ số lượng trạng thái hữu hạn.

Hệ quả: hai đối tượng thực không alias vẫn có thể bị **hợp vào cùng một đối tượng trừu tượng**, khiến công cụ xem chúng là may-alias và báo dư.

### 7.2. Points-to là xấp xỉ, không phải sơ đồ runtime hoàn hảo

Đặt `PT(v)` là tập các abstract object mà biến `v` có thể trỏ tới. Với phân tích hướng bao phủ, mọi đối tượng runtime có thể đi qua biến cần được biểu diễn bởi một phần tử thích hợp trong `PT(v)`.

Vì thế:

- `PT(a) = {o1}` cho biết tham chiếu có thể trỏ tới đối tượng được biểu diễn bởi `o1`; **chưa đủ** để kết luận chỉ có một runtime object nếu `o1` tổng hợp nhiều object.
- `PT(a) ∩ PT(b) = ∅` là cơ sở loại alias nếu các points-to set bao phủ đúng.
- `PT(a) ∩ PT(b) != ∅` chỉ nói **alias có thể**, không nhất thiết là một lỗi runtime đã được chứng minh.

## 8. Strong update và weak update: khi nào được “ghi đè” thông tin?

Đây là khác biệt rất quan trọng trong phân tích heap.

Nếu một phép ghi chắc chắn nhắm đến **một ô nhớ logic cụ thể**, công cụ có thể dùng **strong update**: thay trạng thái cũ bằng trạng thái mới.

Nếu phép ghi **có thể** nhắm đến nhiều ô, công cụ thường cần dùng **weak update**: giữ cả trạng thái cũ lẫn trạng thái mới đối với mỗi ô có thể bị ảnh hưởng.

### 8.1. Strong update với một đối tượng phân biệt được

```java
static void strong() {
    Item target = new Item();
    target.quantity = 1;
    target.quantity = 8;
    System.out.println(target.quantity); // 8
}
```

Nếu phân tích biết `target` là đối tượng duy nhất, không có alias/tác dụng phụ bất định và phép ghi hoàn tất:

```text
Trước ghi: Heap[o1, quantity] = {1}
Sau ghi:   Heap[o1, quantity] = {8}
```

Không cần giữ giá trị `1`: phép ghi thứ hai chắc chắn cập nhật đúng ô đó.

### 8.2. Weak update khi receiver có thể là một trong hai đối tượng

```java
static void weak(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    first.quantity = 1;
    second.quantity = 2;

    Item selected = flag ? first : second;
    selected.quantity = 9;

    System.out.println(first.quantity);
    System.out.println(second.quantity);
}
```

Hai trường hợp runtime:

| `flag` | `first.quantity` sau ghi | `second.quantity` sau ghi |
| --- | --- | --- |
| `true` | 9 | 2 |
| `false` | 1 | 9 |

Nếu phân tích **gộp đường đi** trước phép ghi, nó chỉ biết `selected ∈ {o1,o2}`. Để không bỏ sót:

```text
Trước ghi:
  Heap[o1, quantity] = {1}
  Heap[o2, quantity] = {2}

Weak update:
  Heap[o1, quantity] = {1, 9}
  Heap[o2, quantity] = {2, 9}
```

Đây là tập giá trị **có thể** sau khi không phân biệt hai nhánh. Nó giữ cả giá trị cũ vì trong mỗi runtime path có một đối tượng không được ghi.

**Không nên strong-update cả hai ô thành `9`:** điều đó sẽ sai, vì trên nhánh `flag=true`, `second.quantity` vẫn bằng 2; trên nhánh `flag=false`, `first.quantity` vẫn bằng 1.

### 8.3. Phân tích nhạy theo đường đi có thể chính xác hơn

Nếu analyzer giữ hai trạng thái riêng:

```text
Nhánh flag = true:
  selected = o1
  strong update o1.quantity := 9

Nhánh flag = false:
  selected = o2
  strong update o2.quantity := 9
```

Nó có thể biết chính xác từng trường hợp trước khi join. Chi phí là **thêm trạng thái/đường đi**.

Lưu ý: Một points-to set có một abstract object duy nhất cũng **không luôn** đủ điều kiện strong update nếu abstract object đó biểu diễn nhiều đối tượng runtime từ cùng allocation site. Cần chứng minh phép ghi nhắm tới một **địa chỉ cụ thể được phân biệt đủ**, không chỉ đếm số phần tử trong tập trừu tượng.

### 8.4. Bảng so sánh

| Tiêu chí | Strong update | Weak update |
| --- | --- | --- |
| Điều kiện thuận lợi | Một đích ghi chắc chắn, phân biệt được | Một hoặc nhiều đích có thể bị ghi |
| Cách thay đổi trạng thái | Ghi đè giá trị cũ | Hợp thông tin cũ và mới để bao phủ |
| Độ chính xác | Cao hơn khi hợp lệ | Bảo thủ hơn, dễ sinh trạng thái dư |
| Rủi ro nếu dùng sai | Có thể bỏ sót giá trị/đường thực | Thường tăng false positive |
| Ví dụ | `target.quantity = 8` trên object duy nhất | `selected.quantity = 9` khi selected có thể là 2 object |

## 9. Field-sensitive và field-insensitive analysis

Một bộ phân tích heap có thể phân biệt từng **tên field** hoặc gộp các field để tiết kiệm chi phí.

### 9.1. Field-sensitive

```java
final class Pair {
    String left;
    String right;
}

static void example() {
    Pair pair = new Pair();
    pair.left = "ok";
    // pair.right vẫn null
    System.out.println(pair.left.length());  // 2
}
```

Một analyzer field-sensitive giữ:

```text
Heap[pair, left]  = NonNull
Heap[pair, right] = Null
```

Nó biết phép truy cập `pair.left.length()` không dereference null trên đường này.

### 9.2. Field-insensitive

Một analyzer rất thô có thể gộp trạng thái các field tham chiếu của `Pair`:

```text
Heap[pair, any reference field] = MaybeNull
```

Khi ấy nó có thể báo null dereference ở `pair.left` dù field đó đã được gán hằng khác null. Đây là **false positive do mất phân biệt field**.

Tuy nhiên, mọi bộ phân tích field-insensitive **không nhất thiết** dùng đúng mô hình trên; đây chỉ là minh họa trực giác cho việc gộp các ô bộ nhớ.

### 9.3. Có field-sensitive vẫn có thể thiếu object sensitivity

Nếu phân tích phân biệt field `left` với `right` nhưng **gộp mọi đối tượng `Pair`** thành cùng một abstract object, nó vẫn có thể trộn `pairA.left` và `pairB.left`.

Do đó có ít nhất hai trục riêng:

- **Phân biệt đối tượng**: receiver thực/abstract object nào?
- **Phân biệt trường**: field nào của receiver đó?

Chỉ chính xác một chiều vẫn có thể tạo cảnh báo dư ở chiều còn lại.

## 10. Array-index sensitivity và phần tử “không rõ chỉ số”

Tương tự field, phân tích mảng có thể phân biệt chỉ số chính xác hoặc gộp các phần tử.

### 10.1. Biết chỉ số rõ ràng

```java
static void example() {
    String[] values = new String[2];
    values[0] = "ready";
    // values[1] = null mặc định

    System.out.println(values[0].length()); // 5
}
```

Một mô hình index-sensitive giữ:

```text
Array[a1, 0] = NonNull
Array[a1, 1] = Null
```

Như vậy `values[0].length()` an toàn đối với null.

### 10.2. Chỉ số là đầu vào chưa biết

```java
static void storeAt(String[] values, int index, String text) {
    values[index] = text;
}
```

Để theo dõi chính xác, công cụ phải xác định:

- `values` có thể `null` không?
- `index` có nằm trong `[0, values.length - 1]` không?
- Những phần tử nào có thể bị ghi?
- `text` có thể `null` không?
- Đối tượng mảng có thể alias với mảng ở caller không?

Nếu `index` chưa biết, một phân tích đơn giản có thể **weak-update nhiều phần tử** hoặc sử dụng một ô `Array[a1, unknownIndex]` đại diện phần tử bất kỳ.

Khi đó, phép ghi dữ liệu `null` ở một chỉ số có thể khiến công cụ cảnh báo rằng một chỉ số khác cũng có thể nhận `null`, dù đường thực tế không bao giờ ghi vào chỉ số đó.

### 10.3. Phân biệt khả năng lỗi với khả năng thành công

```java
static int get(String[] values, int i) {
    return values[i].length();
}
```

Các khả năng cần tách:

1. `values == null`: lỗi khi truy cập mảng;
2. `values != null` nhưng chỉ số sai: lỗi giới hạn mảng;
3. Chỉ số đúng nhưng `values[i] == null`: lỗi dereference phần tử;
4. Chỉ số đúng và phần tử khác `null`: trả độ dài.

Nếu một checker báo “possible null dereference” nhưng đường có thể gây lỗi trước đó do index sai, **điểm lỗi và loại lỗi** cần được phân tích riêng. Không được tự động coi mọi đường có giá trị `null` là một đường đến dereference nếu thực tế đã ném ngoại lệ sớm.

## 11. Heap abstraction: vì sao phải xấp xỉ?

Đối tượng Java có thể được tạo trong vòng lặp, lưu vào collection, chuyển qua tham số, trả về từ thư viện, cache toàn cục và được nhiều luồng tham chiếu. Số lượng object runtime có thể rất lớn.

Một bộ phân tích tĩnh không thể mặc định tạo một nút trừu tượng riêng cho **mọi object có thể được cấp phát**. Thay vào đó, nó dùng **heap abstraction** — nhóm các object hoặc ô nhớ theo một quy tắc nào đó.

Một số cách khái quát:

| Cách trừu tượng hóa | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Allocation-site abstraction** | Một vị trí `new` đại diện nhiều object sinh từ đó | Dễ triển khai, có thể trộn object từ các vòng |
| **Object-sensitive abstraction** | Giữ thêm ngữ cảnh dựa vào receiver/đối tượng | Tốn trạng thái hơn, có thể giảm alias giả |
| **Field-sensitive heap** | Phân biệt các field của mỗi abstract object | Chính xác hơn cho field, tốn bộ nhớ hơn |
| **Array-insensitive heap** | Gộp nhiều phần tử của một mảng | Gọn, có thể báo dư ở chỉ số cụ thể |
| **Summary objects** | Đại diện một nhóm object không thể phân biệt riêng | Cần weak update để giữ soundness |
| **Escape analysis** | Suy luận object có thoát phạm vi phương thức/thread không | Hữu ích cho tối ưu và an toàn trạng thái, phụ thuộc mô hình |

Không có một miền heap tối ưu cho mọi quy tắc. Một checker bảo mật theo luồng dữ liệu có thể quan tâm tới taint của field hơn là giá trị số chính xác; một checker bounds quan tâm tới chỉ số mảng; một checker lifecycle cần biết object/tài nguyên nào được đóng và ai sở hữu.

### 11.1. Ví dụ cảnh báo dư vì gộp hai object

```java
static void independent() {
    Item safe = new Item();
    Item unsafe = new Item();

    safe.quantity = 1;
    unsafe.quantity = 0;

    System.out.println(10 / safe.quantity); // Chia cho 1, an toàn
}
```

Ở đường thực tế, `safe` khác `unsafe` vì hai lần `new` khác nhau. Phép chia có mẫu số `1`.

Nếu analyzer gộp hai đối tượng vào một abstract object và giữ `quantity ∈ {0,1}`, nó có thể báo chia cho 0. Cần kiểm tra **độ phân biệt receiver**, trước khi gọi đó là lỗi runtime thực.

Nếu hai đối tượng được tạo tại hai allocation site khác nhau, một phân tích allocation-site-sensitive thông thường sẽ phân biệt chúng; false positive ở đây là ví dụ của **mô hình heap thô hơn**, không phải đặc tính bắt buộc của mọi analyzer.

## 12. Interprocedural heap flow: dữ liệu đi qua field và mảng

Phân tích liên phương thức không chỉ chuyển dữ liệu qua đối số và return. Một callee có thể cập nhật đối tượng hoặc mảng do caller sở hữu:

```java
final class Credentials {
    String token;
}

static void attach(Credentials credentials, String raw) {
    credentials.token = raw;
}

static int tokenLength(Credentials credentials) {
    return credentials.token.length();
}

static int caller(String input) {
    Credentials credentials = new Credentials();
    attach(credentials, input);
    return tokenLength(credentials);
}
```

Với `input == null`, `attach` đặt field thành `null`; sau đó `tokenLength` ném `NullPointerException`.

Một analyzer liên phương thức cần truyền:

```text
caller.input
  -> attach.raw
  -> Heap[credentials-object, token]
  -> tokenLength.credentials.token
  -> .length()  // có thể NPE
```

Nếu chỉ mô hình hóa return mà bỏ **heap effect** của `attach` (nó trả `void`), công cụ có thể bỏ sót lỗi. Nếu không biết `credentials` ở hai lời gọi là **cùng object**, công cụ cũng khó nối đúng luồng.

### 12.1. Tác dụng phụ vẫn xảy ra nếu callee ném ngoại lệ sau khi ghi

```java
static void saveThenFail(Credentials credentials, String raw) {
    credentials.token = raw;
    throw new IllegalStateException("not saved");
}

static int caller(Credentials credentials) {
    try {
        saveThenFail(credentials, null);
    } catch (IllegalStateException error) {
        return credentials.token.length(); // Có thể NPE
    }
    return 0;
}
```

Trong đường `saveThenFail` chạy đủ đến `throw`, field đã được gán `null` trước khi ngoại lệ truyền sang caller. Một summary chỉ ghi “callee ném exception, không trả giá trị” mà bỏ **mutation trên đường ngoại lệ** sẽ không sound đối với trạng thái field.

Khi sửa nghiệp vụ, có thể **validate trước khi mutate**, hoặc chọn cơ chế rollback nếu yêu cầu tính nguyên tử của thao tác.

## 13. Trạng thái static qua nhiều phương thức: phụ thuộc khó thấy

```java
final class GlobalConfig {
    static String url;

    static void initialize(String value) {
        url = value;
    }

    static int urlLength() {
        return url.length();
    }
}

static void example(String input) {
    GlobalConfig.initialize(input);
    GlobalConfig.urlLength();
}
```

Nếu `input == null`, field `url` có thể `null` và `urlLength()` gây NPE. Nhưng không có đối số trực tiếp từ `initialize` sang `urlLength`; dữ liệu truyền qua **static field**.

Đường luồng:

```text
input
  -> GlobalConfig.initialize(value)
  -> GlobalConfig.url = value
  -> GlobalConfig.urlLength()
  -> GlobalConfig.url.length()
```

### 13.1. Khác với field instance

```java
final class Config {
    String url;

    void initialize(String value) {
        url = value;
    }

    int urlLength() {
        return url.length();
    }
}
```

Ở phiên bản instance, hai lời gọi chỉ liên quan cùng trạng thái nếu chúng được thực hiện **trên cùng một đối tượng Config** (hoặc alias của nó). Ở phiên bản static, các lời gọi tới cùng runtime class tham chiếu cùng field `GlobalConfig.url` dù không có instance.

### 13.2. Tác động tới kiểm thử và CI

Một biến static mutable có thể tạo phụ thuộc vào thứ tự kiểm thử:

```java
final class Flags {
    static boolean ready;
}

static boolean check() {
    return Flags.ready;
}
```

Nếu test A đặt `Flags.ready = true` và không khôi phục, test B có thể thấy `true` thay vì giá trị mặc định `false`. Khi chạy độc lập, test B lại thấy `false`. Đây là **shared mutable state** gây không ổn định, không phải sự vi phạm quy tắc Java.

Thiết kế tốt hơn thường truyền cấu hình qua constructor hoặc interface và quản lý vòng đời rõ ràng. Nếu bắt buộc dùng static mutable state, cần reset trong test và xác định ownership/trạng thái khởi tạo.

## 14. Concurrency: trạng thái static và object đều có thể bị chia sẻ

**Static không phải nguồn duy nhất gây vấn đề đồng thời.** Bất kỳ đối tượng/mảng nào được chia sẻ giữa thread đều có thể chịu data race nếu truy cập không được đồng bộ đúng.

```java
final class Stats {
    static int globalCount;
    int localCount;

    void add() {
        globalCount++;
        localCount++;
    }
}
```

Nếu nhiều thread cùng gọi `add()`:

- `Stats.globalCount` được chia sẻ giữa mọi instance của lớp và có thể bị data race.
- `localCount` cũng có thể bị data race nếu **cùng một đối tượng `Stats`** được nhiều thread dùng.
- Nếu mỗi đối tượng chỉ được sở hữu bởi một thread, việc tăng `localCount` có thể không gặp race giữa các thread đó.

Lệnh `x++` gồm đọc, tính và ghi; **không phải thao tác nguyên tử chỉ vì biến thuộc kiểu `int`**.

### 14.1. `volatile` không làm `++` thành nguyên tử

```java
final class Counter {
    static volatile int count;

    static void increment() {
        count++; // Không atomic dù count là volatile
    }
}
```

`volatile` cung cấp những bảo đảm về tính nhìn thấy và thứ tự liên quan đến Java Memory Model, nhưng không biến phép tăng đọc–sửa–ghi thành một thao tác nguyên tử. Với bộ đếm concurrent, có thể dùng:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    static final AtomicInteger COUNT = new AtomicInteger();

    static void increment() {
        COUNT.incrementAndGet();
    }
}
```

Khi phân tích tĩnh code concurrent, mô hình heap/alias **chưa đủ** nếu không xét đồng bộ, tương tác giữa thread và các bảo đảm của Java Memory Model.

### 14.2. Không gán soundness vượt phạm vi công cụ

Một analyzer chỉ mô hình hóa chương trình **single-threaded** có thể kết luận rằng field không đổi giữa hai lần đọc trong một phương thức. Trong chương trình đa luồng thiếu đồng bộ, một thread khác có thể sửa field đó.

Do vậy, khi dùng kết luận phân tích tĩnh cho Java production, cần xem công cụ có hỗ trợ concurrency, mô hình `volatile`, lock, atomic và data race trong phạm vi rule được xét hay không.

## 15. Null, tài nguyên và dữ liệu không tin cậy trên heap

Để thấy cùng một kiến thức alias giúp kiểm tra nhiều loại lỗi, hãy so sánh ba ví dụ.

### 15.1. Null dereference qua alias

```java
final class Box {
    String text;
}

static void example() {
    Box first = new Box();
    Box same = first;
    same.text = null;

    // first.text.length(); // NPE nếu bỏ chú thích
}
```

Vì `first` và `same` là must-alias, phép gán qua `same.text` thay đổi field mà `first.text` đọc. Nếu analyzer không biết alias, nó có thể **bỏ sót** nguy cơ hoặc dự đoán sai trạng thái.

### 15.2. Resource ownership qua trường đối tượng

```java
final class Handler implements AutoCloseable {
    private final java.io.InputStream stream;

    Handler(java.io.InputStream stream) {
        this.stream = stream;
    }

    int nextByte() throws java.io.IOException {
        return stream.read();
    }

    @Override
    public void close() throws java.io.IOException {
        stream.close();
    }
}
```

Trạng thái của tài nguyên được cất trong **field `stream`**, không nằm ở biến cục bộ của phương thức `nextByte`. Một checker leak/use-after-close cần liên kết:

```text
Handler object h1
  -> field stream
  -> InputStream resource r1
  -> state Open/Closed
```

Nếu hai `Handler` cùng giữ một `InputStream`, việc đóng qua một handler có thể ảnh hưởng handler kia. **Ownership không thể suy ra chỉ từ tên field**, cần hợp đồng API hoặc phân tích alias.

### 15.3. Taint đi qua phần tử mảng và field static

```java
final class RequestCache {
    static String[] recentNames = new String[2];
}

static void saveUntrusted(String userInput) {
    RequestCache.recentNames[0] = userInput;
}

static String loadName() {
    return RequestCache.recentNames[0];
}
```

Nếu `userInput` đến từ HTTP request, dữ liệu không tin cậy chảy qua:

```text
userInput (tainted)
  -> static field RequestCache.recentNames
  -> array object được static field tham chiếu
  -> array element [0]
  -> return loadName()
  -> sink nhạy cảm (nếu caller dùng không an toàn)
```

Công cụ phân tích taint phải theo dõi **cả static field, đối tượng mảng và phần tử**. Nếu chỉ theo dõi đối số và return, nó có thể bỏ sót luồng qua heap.

## 16. Đọc cảnh báo heap/alias trong IDE, build và CI

Một báo cáo minh họa:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Sink: AccountService.java:88 (profile.email.length())

Trace:
  account.profile -> Profile object p1
  alias           -> Profile object p1
  alias.email = null
  account.profile.email.length()

Reason:
  write and read may target same instance field
```

Tên rule và dòng chỉ để minh họa. Để đánh giá cảnh báo, hãy kiểm tra theo thứ tự:

1. **Xác định ô nhớ:** Đây là biến local, `obj.field`, `arr[index]` hay `Class.staticField`?
2. **Tìm receiver/array object:** Biểu thức đọc và ghi có thể cùng trỏ đến một object không?
3. **Đọc points-to set:** Phần tử chung có phải alias khả thi hay chỉ do allocation-site abstraction gộp nhiều runtime object?
4. **Xác định phép ghi:** Strong update được phép không, hay phải weak update?
5. **Xác định điều kiện đường đi:** Có nhánh bảo đảm giá trị được gán lại trước chỗ đọc? Có đường thực nào tới sink?
6. **Tính các lỗi có thể xảy ra sớm hơn:** Null receiver, chỉ số sai hoặc ngoại lệ từ callee có chặn đường trước sink không?
7. **Xét static và interprocedural flow:** Có phương thức khác, test khác hoặc static initializer thay đổi trạng thái không?
8. **Nếu đa luồng:** Có thread khác sửa trạng thái? Mô hình đồng bộ của công cụ có đủ không?
9. **Tái hiện:** Tạo một test với object/mảng/alias và thứ tự gọi cụ thể, hoặc chứng minh đường cảnh báo không khả thi.
10. **Xử lý:** Sửa dữ liệu/hợp đồng/ownership, cải thiện precision của analyzer hoặc suppress tối thiểu có lý do.

### Ví dụ cảnh báo giả do index-insensitive analysis

```java
static int safeFirst() {
    String[] names = new String[2];
    names[0] = "Ada";
    names[1] = null;

    return names[0].length(); // 3
}
```

Nếu công cụ gộp `names[0]` và `names[1]` thành một ô có trạng thái `MaybeNull`, nó có thể cảnh báo `names[0].length()`. Với code này, các chỉ số và gán đều tường minh, nên có thể chứng minh **phần tử 0 khác null** tại nơi dùng. Đó là false positive theo mô hình array-insensitive thô.

### Ví dụ cảnh báo thật do alias

```java
static int unsafe() {
    Box first = new Box();
    first.text = "ready";

    Box alias = first;
    alias.text = null;

    return first.text.length(); // NPE
}
```

Công cụ cần kết nối `alias.text` với `first.text`; nếu không, nó có thể nghĩ giá trị `"ready"` vẫn còn và bỏ sót lỗi thật.

### Bảng triage theo loại cảnh báo

| Cảnh báo | Thuộc tính heap cần kiểm tra | Sửa đúng nguyên nhân |
| --- | --- | --- |
| Field có thể null | Receiver points-to, alias và mọi write tới field | Khởi tạo/kiểm tra hợp đồng hoặc bất biến object |
| Mảng có thể truy cập sai | Array object, `length`, khoảng chỉ số | Guard đúng biên, đảm bảo index hợp lệ |
| ArrayStoreException | Kiểu runtime của đối tượng mảng và giá trị gán | Dùng kiểu mảng phù hợp, giảm covariance nguy hiểm |
| Field static chưa sẵn sàng | Khởi tạo lớp, các phương thức ghi, trạng thái dùng chung | Thiết kế cấu hình bất biến, initialization rõ ràng |
| Resource leak/use after close | Ownership và alias của field/resource | Quản lý vòng đời, TWR và hợp đồng đóng |
| Dữ liệu không đáng tin đi tới sink | Taint qua field, mảng, static và return | Dùng API an toàn theo ngữ cảnh và validate đúng mục đích |
| Data race | Tập object dùng chung, thread, lock/volatile/atomic | Đồng bộ/thiết kế bất biến theo Java Memory Model |

## 17. Một quy trình dựng trạng thái heap bằng tay

Ta sẽ mô phỏng một đoạn mã nhỏ, tương tự cách một analyzer chuyển trạng thái qua CFG.

```java
final class Cell {
    String text;
}

static int inspect(boolean chooseFirst) {
    Cell first = new Cell();
    Cell second = new Cell();

    first.text = "A";
    second.text = null;

    Cell selected = chooseFirst ? first : second;
    selected.text = "READY";

    return first.text.length();
}
```

### Bước 1: đặt tên abstract object

```text
o1 = object từ new Cell() cho first
o2 = object từ new Cell() cho second
```

### Bước 2: trạng thái trước nhánh

```text
PT(first) = {o1}
PT(second) = {o2}

Heap[o1, text] = {"A"}
Heap[o2, text] = {null}
```

### Bước 3: sau phép chọn

```text
PT(selected) = {o1, o2}
```

Vì `chooseFirst` có thể đúng hoặc sai, selected có thể trỏ một trong hai object. Nhưng trong **mỗi lần chạy cụ thể**, selected chỉ trỏ một object.

### Bước 4: weak-update trong phân tích không nhạy theo đường đi

```text
selected.text = "READY"

Heap[o1, text] = {"A", "READY"}
Heap[o2, text] = {null, "READY"}
```

### Bước 5: kiểm tra `first.text.length()`

`first` chỉ trỏ `o1`. Giá trị trừu tượng của `o1.text` là `{"A", "READY"}`, cả hai khác `null`. Vì vậy, ngay cả sau weak update, công cụ có thể chứng minh **không có NPE tại `first.text.length()`** trong ví dụ này.

Kết quả thực:

| `chooseFirst` | `first.text` | Kết quả `length()` |
| --- | --- | --- |
| `true` | `"READY"` | 5 |
| `false` | `"A"` | 1 |

Mô hình weak update nêu trên có đủ thông tin để biết kết quả thuộc `{1,5}`, dù không còn biết **quan hệ chính xác** giữa `chooseFirst` và độ dài. Đây là điểm quan trọng: **xấp xỉ không phải lúc nào cũng dẫn đến cảnh báo**, nếu những thuộc tính cần chứng minh vẫn được bảo toàn.

### Bước 6: nếu field trừu tượng đã bị gộp?

Nếu analyzer field-insensitive hoặc object-insensitive gộp `o1.text` với `o2.text`, giá trị `null` từ `second` có thể lọt vào tập của `first.text`. Khi ấy, cảnh báo null dereference có thể xuất hiện dù trong mã thực không có đường lỗi.

## 18. Bài tập tự kiểm tra

### Bài 1 — Hai biến, một đối tượng

```java
final class Point {
    int x;
}

static void run() {
    Point a = new Point();
    Point b = a;
    a.x = 2;
    b.x += 3;
    System.out.println(a.x);
}
```

Kết quả là gì? Tại sao không thể coi `a.x` và `b.x` là hai ô nhớ độc lập?

### Bài 2 — Phân biệt field instance và static

```java
final class Counter {
    int own;
    static int all;
}

static void run() {
    Counter x = new Counter();
    Counter y = new Counter();

    x.own = 1;
    y.own = 2;
    Counter.all = 3;
}
```

Hãy xác định ba ô nhớ logic bị thay đổi. Nếu `x` và `y` là hai instance khác nhau, gán `x.own` có đổi `y.own` không?

### Bài 3 — Mảng alias và chỉ số

```java
static void run() {
    int[] a = new int[2];
    int[] b = a;

    b[0] = 7;
    a[1] = 9;
    System.out.println(a[0] + b[1]);
}
```

Kết quả là gì? Hãy liệt kê trạng thái `Array[a1,0]` và `Array[a1,1]`.

### Bài 4 — Chọn strong hay weak update

```java
static void run(boolean flag) {
    Item first = new Item();
    Item second = new Item();

    first.quantity = 1;
    second.quantity = 2;

    Item target = flag ? first : second;
    target.quantity = 5;
}
```

Tại điểm join, `PT(target)` là gì? Nếu dùng phân tích không phân biệt đường đi, trạng thái có thể của hai field sau gán là gì?

### Bài 5 — Phần tử mảng null

```java
static int length(String[] values) {
    if (values != null && values.length > 0) {
        return values[0].length();
    }
    return 0;
}
```

Kiểm tra hiện tại đã đảm bảo điều gì? Cần thêm điều kiện nào để tránh NPE do phần tử `values[0]`?

### Bài 6 — Static final và mutation

```java
final class Holder {
    static final java.util.List<String> DATA = new java.util.ArrayList<>();
}

static void add() {
    Holder.DATA.add("x");
}
```

Vì sao `add()` biên dịch được? Từ khóa `final` bảo đảm điều gì và không bảo đảm điều gì?

### Bài 7 — Alias giả và cảnh báo

Một analyzer gộp nhiều object tạo tại cùng allocation site vào một abstract object. Hai object runtime thực sự không dùng chung field, nhưng checker báo field có thể null vì một object khác có field null. Đây có thể là loại sai lệch gì và cần bằng chứng nào để xác minh?

### Bài 8 — Taint qua heap

```java
final class Cache {
    static String[] values = new String[1];
}

static void store(String input) {
    Cache.values[0] = input;
}

static String load() {
    return Cache.values[0];
}
```

Nếu `input` là dữ liệu không đáng tin, hãy vẽ đường truyền qua static field và array element. Một analyzer chỉ theo dõi return có đủ không?

### Bài 9 — Concurrency

Hai thread cùng gọi `Counter.increment()` với field `static volatile int count` và phép `count++`. Có thể chắc chắn sau hai lần gọi `count` tăng đúng 2 không? Vì sao?

### Gợi ý đáp án

- **Bài 1:** In `5`. `a` và `b` must-alias, cùng ghi/đọc một field `x` của cùng object.
- **Bài 2:** `Heap[object-x, own] = 1`; `Heap[object-y, own] = 2`; `Static[Counter, all] = 3`. Field instance của hai object riêng không ảnh hưởng nhau.
- **Bài 3:** In `16`. Hai biến cùng trỏ một mảng: `[0]=7` và `[1]=9`.
- **Bài 4:** `PT(target) = {o1,o2}`. Weak update tạo `first.quantity ∈ {1,5}`, `second.quantity ∈ {2,5}`.
- **Bài 5:** Chỉ bảo đảm mảng khác null và có ít nhất một phần tử; phải kiểm tra `values[0] != null` trước `.length()` hoặc dùng hợp đồng không cho phép phần tử null.
- **Bài 6:** `final` ngăn gán lại field `DATA`, không cấm mutate đối tượng `ArrayList` mà field trỏ tới.
- **Bài 7:** Có thể là false positive do *heap abstraction* gộp object khác nhau; cần kiểm tra object identity, đường tạo object, khả năng alias thực và đường dẫn tới sink.
- **Bài 8:** `input → store parameter → Cache.values → array[0] → load return`. Phân tích chỉ qua return mà bỏ heap/static effect sẽ thiếu nguồn dữ liệu quan trọng.
- **Bài 9:** Không. `volatile` không làm `count++` atomic; cả hai thread có thể đọc cùng giá trị cũ rồi ghi đè kết quả. Dùng atomic increment hoặc đồng bộ phù hợp.

## 19. Tổng kết

- `obj.field` định vị bằng **đối tượng nhận + tên trường**; `array[i]` bằng **đối tượng mảng + chỉ số**; `Type.staticField` bằng **lớp runtime + tên trường static**. Biến cục bộ giữ tham chiếu không đồng nhất với dữ liệu trên heap.
- **Alias** khiến hai tham chiếu cùng thấy một lần ghi field/mảng; **gán lại biến tham chiếu** không thay đổi tự thân đối tượng trước đó.
- **Points-to analysis** ước lượng các object tham chiếu có thể trỏ đến. Kết quả thường là xấp xỉ trên: alias không bị loại trừ chưa chắc tồn tại trong đường thực.
- **Strong update** hợp lệ khi chắc chắn ghi vào một ô cụ thể; **weak update** giữ cả giá trị cũ và mới khi đích ghi chưa rõ, giúp tránh bỏ sót đường đi.
- **Field sensitivity, object sensitivity và array-index sensitivity** là các lựa chọn độ chính xác khác nhau; gộp quá mức có thể sinh false positive.
- **Static mutable state** tạo phụ thuộc ẩn giữa phương thức, instance và test; `static final` không bảo đảm đối tượng được tham chiếu là immutable.
- Heap analysis còn phải xét **nullability, range, runtime array type, tác dụng phụ trên đường ngoại lệ, quyền sở hữu tài nguyên, taint và concurrency** tùy mục tiêu rule.
- Đọc cảnh báo trong IDE/build/CI bằng cách truy ra **ô nhớ logic, receiver, alias, trạng thái trước/sau phép ghi, đường điều khiển và điều kiện khả thi**; không suppress cảnh báo chỉ vì không thấy lỗi trong một lần chạy.

**Thuật ngữ cần nhớ:** instance field, array element, static field, reference, heap, object identity, alias, must-alias, may-alias, must-not-alias, points-to set, allocation site, heap abstraction, field sensitivity, array-index sensitivity, strong update, weak update, escape analysis, nullability, taint, ownership, Java Memory Model, false positive.

**Gợi ý đọc tiếp:** *Java Language Specification* về variables, field access, array access, assignment, class initialization và memory model; tài liệu nhập môn *pointer/points-to analysis* và *heap abstractions* trong static analysis. Các trạng thái trừu tượng trong bài dùng để giải thích nguyên lý, không khẳng định một công cụ cụ thể sử dụng đúng cùng miền dữ liệu hoặc mức bảo đảm.
