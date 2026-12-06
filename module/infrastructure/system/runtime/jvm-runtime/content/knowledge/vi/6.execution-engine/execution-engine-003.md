# Truyền tham số, tham chiếu this và giá trị trả về

Khi một phương thức Java được gọi, JVM phải chuyển các giá trị đầu vào đến khung thực thi của phương thức, xác định đối tượng nhận lời gọi nếu đó là phương thức instance, thực thi bytecode rồi chuyển kết quả trở lại nơi gọi. Ở mức bytecode, các thao tác này được mô tả bằng **local variable array**, **operand stack**, các lệnh gọi như `invokevirtual` hoặc `invokestatic`, và các lệnh trả về như `ireturn`, `areturn` hoặc `return`.

Hiểu cơ chế này giúp đọc bytecode bằng `javap`, phân tích stack trace, giải thích cách `this` hoạt động và tránh nhầm lẫn giữa truyền tham trị với truyền tham chiếu. Nó cũng tạo nền tảng để hiểu cách JIT tối ưu lời gọi phương thức trong lúc chương trình chạy.

## 1. Một lời gọi phương thức tạo ra frame mới

Trong mô hình trừu tượng của JVM, mỗi lần gọi phương thức sẽ tạo một **frame** (khung thực thi) mới trên Java Virtual Machine Stack của luồng hiện tại. Frame chứa các thành phần chính:

- **Local variable array:** các slot lưu tham số, tham chiếu `this` và biến cục bộ.
- **Operand stack:** nơi bytecode lấy toán hạng, thực hiện phép tính và đặt giá trị trung gian.
- **Tham chiếu đến runtime constant pool:** dùng để hỗ trợ liên kết các hằng và symbolic reference của lớp đang thực thi.

Khi phương thức kết thúc bình thường hoặc kết thúc đột ngột do ngoại lệ không được xử lý trong phương thức, frame của nó được loại khỏi stack. Mỗi luồng có stack thực thi riêng, nên frame của lời gọi phương thức thuộc về luồng đang chạy lời gọi đó.

~~~mermaid
flowchart TB
    subgraph S["Java stack của một luồng"]
      direction TB
      F1["Frame của phương thức hiện tại<br/>Local variables<br/>Operand stack<br/>Runtime constant pool reference"]
      F2["Frame của phương thức gọi<br/>Local variables<br/>Operand stack"]
      F3["Frame của phương thức trước đó"]
      F1 --- F2
      F2 --- F3
    end
    A["invoke..."] --> F1
    F1 -->|"return / exception unwind"| F2
~~~

Đây là mô hình logic. JVM thực tế có thể biên dịch phương thức thành mã máy, inline lời gọi hoặc tối ưu các biến để không còn một frame vật lý tương ứng đúng như sơ đồ. JVM vẫn phải duy trì hành vi quan sát được theo ngữ nghĩa Java; khi cần, runtime có thể tái dựng thông tin frame logic cho stack trace hoặc deoptimization.

### Frame được mô tả trong class file như thế nào?

Đối với phương thức có bytecode, attribute `Code` chứa các thông tin quan trọng:

- `max_stack`: độ sâu tối đa của operand stack trong phương thức, tính theo đơn vị slot của máy ảo.
- `max_locals`: số slot tối đa trong local variable array.
- `code_length` và mảng bytecode.
- Exception table và các nested attributes, ví dụ thông tin debug hoặc stack map frames.

Phương thức abstract hoặc native không có phần bytecode `Code` như phương thức Java thông thường. `javap -v` có thể hiển thị `stack=...`, `locals=...` và các lệnh trong phần `Code`.

## 2. Local variable array: nơi nhận tham số

Local variable array là vùng slot được đánh chỉ số bắt đầu từ 0. Khi gọi phương thức, JVM đặt các giá trị tham số vào những slot tương ứng. Các biến cục bộ khác cũng được compiler bố trí vào các slot trong cùng array; hai biến có vòng đời không giao nhau có thể được compiler tái sử dụng cùng slot.

Quy tắc bắt đầu phụ thuộc loại phương thức:

- Với **instance method**, slot 0 chứa tham chiếu đến đối tượng nhận lời gọi, tức `this`. Tham số khai báo đầu tiên bắt đầu từ slot 1.
- Với **static method**, không có `this`; tham số khai báo đầu tiên bắt đầu từ slot 0.

Ví dụ:

~~~java
class Calculator {
    int add(int left, int right) {
        return left + right;
    }

    static int twice(int value) {
        return value * 2;
    }
}
~~~

Vị trí tham số:

| Phương thức | Slot 0 | Slot 1 | Slot 2 |
|---|---|---|---|
| `add(int, int)` | `this` | `left` | `right` |
| `twice(int)` | `value` | — | — |

Tên biến chỉ để minh họa. Class file không bắt buộc phải lưu tên tham số; descriptor và thứ tự slot mới là thông tin nền tảng để JVM thực thi.

## 3. Kiểu dữ liệu và slot

Các kiểu nguyên thủy và kiểu tham chiếu được lưu vào local variable array theo quy tắc của JVM. Phần lớn giá trị chiếm một slot; `long` và `double` là kiểu category 2, chiếm hai slot liên tiếp.

| Kiểu Java | Kiểu JVM | Số slot local |
|---|---|---:|
| `boolean`, `byte`, `char`, `short`, `int` | Nhóm int | 1 |
| `float` | float | 1 |
| Kiểu tham chiếu và mảng | reference | 1 |
| `long` | long | 2 |
| `double` | double | 2 |

Ví dụ:

~~~java
class Report {
    long calculate(int count, double rate, Object context) {
        return (long) (count * rate);
    }

    static void write(long id, int flags) {
    }
}
~~~

Vị trí local variable:

| Phương thức | Slot | Nội dung |
|---|---:|---|
| `calculate` | 0 | `this` |
|  | 1 | `count` |
|  | 2–3 | `rate` |
|  | 4 | `context` |
| `write` | 0–1 | `id` |
|  | 2 | `flags` |

Với kiểu category 2, slot thứ hai thuộc cùng giá trị long/double và không thể được dùng như một biến độc lập. Operand stack cũng tính độ sâu theo đơn vị slot; các lệnh bytecode có quy tắc riêng để thao tác với giá trị category 2.

Các opcode nạp và lưu biến cục bộ có dạng như `iload`, `lload`, `fload`, `dload`, `aload` và các lệnh `istore`, `lstore`, `fstore`, `dstore`, `astore`. Chữ cái đầu cho biết nhóm kiểu:

- `i`: int family.
- `l`: long.
- `f`: float.
- `d`: double.
- `a`: reference.

Nếu slot có index lớn, bytecode có thể dùng tiền tố `wide` để mở rộng toán hạng index của một số lệnh load/store hoặc `iinc`.

## 4. Operand stack: nơi chuẩn bị đối số và tính kết quả

Operand stack là stack riêng của frame. Bytecode đẩy giá trị lên stack, lấy giá trị ra để tính toán hoặc truyền cho lệnh gọi phương thức.

Ví dụ, biểu thức:

~~~java
int result = left + right;
~~~

có thể được biểu diễn bằng chuỗi thao tác khái niệm:

1. Nạp `left` từ local variable array lên operand stack.
2. Nạp `right` lên operand stack.
3. `iadd` lấy hai giá trị int, cộng và đẩy kết quả trở lại stack.
4. `istore` lấy kết quả khỏi stack và lưu vào slot cục bộ.

Sơ đồ:

~~~text
Trước lệnh iadd:
  bottom -> [left] [right] <- top

Sau lệnh iadd:
  bottom -> [left + right] <- top
~~~

Operand stack không phải stack của toàn bộ luồng. Mỗi frame có operand stack riêng; khi gọi phương thức, frame mới có stack riêng bắt đầu rỗng, còn frame caller được giữ để tiếp tục sau khi lời gọi kết thúc.

## 5. Java truyền tham số theo giá trị

Java luôn truyền tham số theo giá trị (**pass-by-value**). Giá trị được sao chép vào tham số của phương thức. Điều cần phân biệt là giá trị đó có thể là:

- Giá trị nguyên thủy, ví dụ `int`, `long`, `boolean`.
- Giá trị tham chiếu đến một đối tượng hoặc mảng.

Với kiểu nguyên thủy, phương thức nhận bản sao của giá trị. Thay đổi biến tham số không làm thay đổi biến ở phía gọi.

~~~java
static void increase(int number) {
    number++;
}

public static void main(String[] args) {
    int value = 10;
    increase(value);
    System.out.println(value); // 10
}
~~~

Khi gọi `increase(value)`, giá trị 10 được sao chép vào slot tham số `number`. Phép tăng chỉ thay đổi slot trong frame của phương thức được gọi.

## 6. Truyền tham chiếu đối tượng vẫn là pass-by-value

Với đối tượng, giá trị được sao chép là **tham chiếu** đến đối tượng. Caller và callee có hai bản sao của cùng giá trị tham chiếu, vì vậy cả hai có thể truy cập cùng một đối tượng.

~~~java
class Box {
    int value;
}

static void change(Box box) {
    box.value = 99;
}

public static void main(String[] args) {
    Box original = new Box();
    original.value = 10;

    change(original);
    System.out.println(original.value); // 99
}
~~~

Phương thức thay đổi trường `value` của đối tượng mà cả hai tham chiếu cùng trỏ đến. Đây không phải truyền tham chiếu theo nghĩa caller variable được truyền vào như một biến alias.

Nếu phương thức gán lại tham số để trỏ đến một đối tượng khác, biến tham chiếu của caller không đổi:

~~~java
static void replace(Box box) {
    box = new Box();
    box.value = 500;
}

public static void main(String[] args) {
    Box original = new Box();
    original.value = 10;

    replace(original);
    System.out.println(original.value); // 10
}
~~~

Ở đây, slot tham số `box` được cập nhật bằng tham chiếu mới. Slot `original` trong frame caller vẫn giữ tham chiếu cũ.

### So sánh hai tình huống

~~~mermaid
flowchart TB
    subgraph A["Thay đổi trạng thái đối tượng"]
      C1["Caller: original"] --> O1["Box #1<br/>value = 99"]
      M1["Callee: box"] --> O1
    end
    subgraph B["Gán lại tham số"]
      C2["Caller: original"] --> O2["Box #1<br/>value = 10"]
      M2["Callee: box"] --> O3["Box #2<br/>value = 500"]
    end
~~~

Sơ đồ thể hiện bản chất: tham chiếu được truyền theo giá trị. Caller và callee có thể cùng truy cập một đối tượng, nhưng việc gán lại tham số chỉ đổi bản sao tham chiếu trong frame callee.

Mảng cũng là đối tượng. Nếu truyền một mảng vào phương thức, phương thức có thể thay đổi phần tử của cùng mảng; gán tham số mảng sang mảng mới không làm biến mảng phía gọi thay đổi.

## 7. Tham số varargs được truyền như thế nào?

Tham số biến thiên `...` là cú pháp ngôn ngữ Java. Ở mức bytecode, nó được biểu diễn như một tham số mảng:

~~~java
static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

Descriptor của phương thức là:

~~~text
([I)I
~~~

Khi caller gọi `sum(1, 2, 3)`, compiler tạo mảng int chứa các đối số rồi truyền tham chiếu đến mảng đó. Khi caller đã có một mảng phù hợp, có thể truyền trực tiếp mảng vào vị trí varargs. Bởi vậy, varargs không phải một cơ chế truyền tham số đặc biệt ở tầng JVM; nó là cú pháp được compiler chuyển thành mảng.

## 8. this là gì?

`this` là tham chiếu đến đối tượng hiện tại trong một instance method hoặc constructor. Nó cho phép mã trong lớp truy cập trường, gọi phương thức khác của cùng đối tượng hoặc chuyển chính đối tượng hiện tại cho một API.

~~~java
class User {
    private String name;

    User(String name) {
        this.name = name;
    }

    void rename(String name) {
        this.name = name;
    }

    User currentUser() {
        return this;
    }
}
~~~

Trong constructor và instance method, `this` trỏ đến đối tượng đang được khởi tạo hoặc đang nhận lời gọi. Với lớp `User`, biểu thức `this.name` là trường của đối tượng hiện tại; `name` không có tiền tố là tham số đang che khuất tên trường.

### 8.1. this nằm ở đâu trong frame?

Ở mức JVM, `this` không phải một tham số được viết trong khai báo phương thức Java, và cũng không xuất hiện trong method descriptor. Tuy nhiên, đối với instance method, tham chiếu receiver được đặt ở local variable slot 0.

~~~java
class User {
    void greet(String prefix, int count) {
        // this ở slot 0
        // prefix ở slot 1
        // count ở slot 2
    }

    static void log(String message) {
        // message ở slot 0; không có this
    }
}
~~~

Điều này giải thích vì sao bytecode thường dùng `aload_0` để lấy `this` trong instance method. Với static method, slot 0 có thể chứa tham số đầu tiên nên `aload_0` (nếu tham số là reference) sẽ lấy tham số đó chứ không phải `this`.

### 8.2. this và tên biến bị che khuất

Khi tên tham số trùng tên field, dùng `this.field` để chỉ rõ trường của đối tượng:

~~~java
class Product {
    private String code;

    Product(String code) {
        this.code = code;
    }
}
~~~

Vế trái `this.code` là field của instance; vế phải `code` là tham số trong local variable array.

### 8.3. this trong static method

Static method thuộc lớp, không được gọi trên một instance receiver cụ thể. Do đó, không có `this` trong static method:

~~~java
class Session {
    static void resetAll() {
        // Không thể dùng this ở đây.
    }
}
~~~

Nếu một static method cần thao tác trên đối tượng, nó phải nhận đối tượng đó như tham số tường minh hoặc tạo/tìm đối tượng theo logic riêng.

### 8.4. this(...) và super(...)

Trong constructor, `this(...)` gọi một constructor khác của cùng lớp; `super(...)` gọi constructor của lớp cha. Đây là cơ chế constructor chaining, giúp tránh lặp logic khởi tạo:

~~~java
class Account {
    private final String owner;
    private final int level;

    Account(String owner) {
        this(owner, 1);
    }

    Account(String owner, int level) {
        this.owner = owner;
        this.level = level;
    }
}
~~~

Lời gọi constructor này được biểu diễn bằng `invokespecial` trong bytecode. Trong một constructor, lời gọi `this(...)` hoặc `super(...)` phải tuân thủ quy tắc vị trí và thứ tự khởi tạo của phiên bản ngôn ngữ Java đang dùng.

## 9. this và lời gọi phương thức

Một instance method có thể gọi phương thức khác trên cùng đối tượng:

~~~java
class Cart {
    int total;

    void add(int amount) {
        this.total += amount;
    }

    int totalWithFee(int fee) {
        this.add(fee);
        return this.total;
    }
}
~~~

Trong nhiều trường hợp, có thể bỏ `this.` khi truy cập thành viên:

~~~java
total += amount;
add(fee);
~~~

Hai cách viết tương đương trong ngữ cảnh trên. Viết `this` tường minh có ích khi cần phân biệt field với tham số, hoặc muốn làm rõ receiver hiện tại.

Với phương thức có thể override, lời gọi instance thường sử dụng dispatch động. Ví dụ:

~~~java
class Animal {
    void speak() {
        System.out.println("...");
    }
}

class Dog extends Animal {
    @Override
    void speak() {
        System.out.println("Woof");
    }
}

static void makeSound(Animal animal) {
    animal.speak();
}

public static void main(String[] args) {
    makeSound(new Dog()); // Woof
}
~~~

Biến tham số `animal` có kiểu khai báo `Animal`, nhưng tham chiếu thực tế trỏ đến đối tượng `Dog`. `invokevirtual` chọn implementation phù hợp với lớp thực tế của receiver. Trong implementation `Dog.speak()`, `this` là cùng đối tượng Dog đó.

Không phải mọi lời gọi đều dispatch động. Static method được liên kết theo lớp tại compile time; private method, constructor và một số lời gọi đặc biệt dùng quy tắc khác. Vì vậy, cần xem cả opcode và access flags khi phân tích bytecode.

## 10. Trình tự truyền đối số khi gọi phương thức

Với một lời gọi instance:

~~~java
result = service.calculate(input, factor);
~~~

Compiler tạo bytecode theo trình tự khái niệm:

1. Đánh giá biểu thức receiver `service`.
2. Đánh giá các biểu thức đối số theo thứ tự từ trái sang phải.
3. Đẩy receiver và các giá trị đối số lên operand stack.
4. Thực thi lệnh gọi phù hợp, ví dụ `invokevirtual`.
5. JVM tạo frame cho phương thức đích và bố trí receiver/đối số vào local variable array.
6. Phương thức thực thi và trả về kết quả (nếu có).
7. Frame callee được loại bỏ; kết quả được đặt lên operand stack của caller nếu phương thức có trả về giá trị.

Với static method, không có receiver. Với lời gọi qua interface, compiler thường dùng `invokeinterface`; constructor dùng `invokespecial`; phương thức động theo bootstrap có thể dùng `invokedynamic`.

### Các opcode gọi phương thức thường gặp

| Opcode | Vai trò | Receiver |
|---|---|---|
| `invokevirtual` | Gọi instance method với dispatch theo lớp thực tế | Có |
| `invokeinterface` | Gọi phương thức qua interface | Có |
| `invokestatic` | Gọi static method | Không |
| `invokespecial` | Constructor, private method hoặc lời gọi đặc biệt đến superclass/interface | Có với lời gọi instance |
| `invokedynamic` | Gọi call site được liên kết qua bootstrap method | Không có receiver mặc định theo cơ chế instance thông thường; call site định nghĩa quy tắc riêng |

Descriptor cho biết số lượng và kiểu tham số, kiểu trả về. Access flags và opcode xác định phương thức có receiver hay không và cách chọn implementation.

## 11. Giá trị trả về được chuyển về caller như thế nào?

Khi phương thức kết thúc bình thường, bytecode dùng opcode trả về phù hợp với kiểu kết quả. Lệnh return loại bỏ frame hiện tại và tiếp tục thực thi trong frame caller.

| Kiểu trả về Java | Opcode |
|---|---|
| `void` | `return` |
| `boolean`, `byte`, `char`, `short`, `int` | `ireturn` |
| `long` | `lreturn` |
| `float` | `freturn` |
| `double` | `dreturn` |
| Đối tượng hoặc mảng | `areturn` |

Ví dụ:

~~~java
static int square(int value) {
    return value * value;
}
~~~

Bytecode rút gọn có thể có dạng:

~~~text
iload_0
iload_0
imul
ireturn
~~~

`ireturn` lấy giá trị int trên đỉnh operand stack, trả nó về caller và kết thúc frame hiện tại. Trong caller, kết quả được đặt lên operand stack để lệnh tiếp theo có thể lưu vào biến, truyền tiếp cho phương thức khác hoặc dùng trong biểu thức.

Với phương thức trả về đối tượng, `areturn` trả giá trị tham chiếu. Nó không sao chép đối tượng; giá trị tham chiếu được chuyển về caller. Caller và callee có thể cùng truy cập đối tượng đó nếu còn giữ tham chiếu.

### Phương thức void

Phương thức không trả giá trị dùng opcode `return`. Không có giá trị kết quả được đẩy lên operand stack caller:

~~~java
static void printStatus() {
    System.out.println("ready");
    return;
}
~~~

Trong bytecode, compiler có thể sinh `return` ở cuối phương thức ngay cả khi mã nguồn không viết từ khóa `return` tường minh.

## 12. Ngoại lệ không phải là return bình thường

Khi một phương thức ném ngoại lệ, JVM tìm exception handler phù hợp trong frame hiện tại. Nếu không có handler, frame được tháo bỏ và ngoại lệ tiếp tục lan lên frame caller. Quá trình này gọi là **stack unwinding**.

~~~java
static int parse(String text) {
    return Integer.parseInt(text);
}

static void run() {
    int value = parse("not-a-number");
    System.out.println(value);
}
~~~

Trong ví dụ, `parse` không trả về một int bình thường. `NumberFormatException` được ném; nếu `run` không bắt ngoại lệ, frame của `run` cũng có thể bị tháo bỏ và ngoại lệ tiếp tục lên caller tiếp theo.

Khối `finally` được compiler chuyển thành cấu trúc bytecode để thực hiện cleanup theo quy tắc Java khi luồng điều khiển rời khỏi vùng try tương ứng. Điều này khác với việc gọi `Runtime.halt()`, vốn dừng tiến trình cưỡng bức và không bảo đảm cleanup Java.

## 13. Quan sát frame, tham số và return bằng javap

Tạo lớp ví dụ:

~~~java
public class CallFlow {
    private int base;

    public CallFlow(int base) {
        this.base = base;
    }

    public int add(int left, int right) {
        return this.base + left + right;
    }

    public static long scale(int value, long factor) {
        return value * factor;
    }

    public static void main(String[] args) {
        CallFlow flow = new CallFlow(10);
        int result = flow.add(2, 3);
        long scaled = scale(result, 100L);
        System.out.println(scaled);
    }
}
~~~

Biên dịch và xem bytecode:

~~~bash
javac -g CallFlow.java
javap -c -v -p CallFlow
~~~

Một phần bytecode của constructor có thể tương tự:

~~~text
public CallFlow(int);
  Code:
     0: aload_0
     1: invokespecial #1   // Object."<init>":()V
     4: aload_0
     5: iload_1
     6: putfield      #7   // Field base:I
     9: return
~~~

Có thể diễn giải:

- `aload_0` nạp receiver `this` từ slot 0.
- `invokespecial` gọi constructor của lớp cha.
- `aload_0` nạp lại `this`.
- `iload_1` nạp tham số `base` từ slot 1.
- `putfield` ghi giá trị vào field `base` của đối tượng hiện tại.
- `return` kết thúc constructor, không trả giá trị Java.

Phương thức `add(int, int)` có thể sử dụng slot 0 cho `this`, slot 1 cho `left`, slot 2 cho `right`. Phương thức static `scale(int, long)` bắt đầu tham số ở slot 0: `value` ở slot 0 và `factor` chiếm slot 1–2. Kết quả long được trả bằng `lreturn`.

Output index constant pool có thể khác giữa các lần biên dịch; hãy đọc comment và index trong class file thực tế.

### Lệnh javap hữu ích

~~~bash
# Xem bytecode và các lệnh load/store/call/return
javap -c -p CallFlow

# Xem Code attribute, max_stack, max_locals và descriptor
javap -v -p CallFlow

# Chỉ xem descriptor của các phương thức
javap -s -p CallFlow
~~~

Khi phân tích, hãy kết hợp descriptor với access flags. Ví dụ, descriptor `(IJ)J` cho biết phương thức nhận int và long rồi trả long; nếu phương thức là instance, slot 0 vẫn dành cho `this`. Nếu là static, int bắt đầu ở slot 0.

## 14. Từ frame bytecode đến tối ưu JIT

Frame và operand stack là mô hình thực thi của JVM. Trong HotSpot, mã ban đầu có thể được thông dịch; khi phương thức đủ nóng, JIT có thể biên dịch thành mã máy. Một số tối ưu phổ biến:

- **Inlining:** chèn thân phương thức được gọi vào mã của caller, giảm chi phí lời gọi và mở thêm cơ hội tối ưu.
- **Scalar replacement:** thay một số đối tượng không thoát khỏi phạm vi quan sát bằng các giá trị riêng lẻ, nếu điều kiện tối ưu cho phép.
- **Register allocation:** giữ giá trị trong CPU register thay vì ghi/đọc bộ nhớ cho mỗi thao tác.
- **Eliminate redundant work:** loại bỏ phép tính hoặc load/store không cần thiết khi JVM chứng minh được tính tương đương.

Do đó, không nên hiểu rằng mỗi lời gọi Java luôn tạo một native stack frame vật lý giống hệt frame trong mô hình bytecode. Frame vẫn là mô hình ngữ nghĩa để giải thích tham số, biến cục bộ và kết quả; JIT có thể biến đổi cách thực thi mà không làm thay đổi hành vi chương trình.

## 15. Lỗi và nhầm lẫn thường gặp

| Dấu hiệu hoặc quan niệm | Giải thích đúng |
|---|---|
| Java truyền object bằng tham chiếu | Java truyền giá trị tham chiếu theo giá trị; caller và callee có thể cùng truy cập một object. |
| Gán lại tham số object sẽ thay đổi biến caller | Chỉ slot tham số trong frame callee đổi; biến caller giữ nguyên tham chiếu. |
| `this` có trong method descriptor | `this` không thuộc descriptor; receiver được đặt ở local slot 0 của instance method. |
| Static method có thể dùng `this` | Static method không có receiver instance nên không có `this`. |
| Mọi tham số đều chiếm một slot | `long` và `double` chiếm hai slot liên tiếp. |
| Giá trị trả về được ghi thẳng vào biến caller | Opcode return chuyển kết quả lên operand stack caller; caller tiếp tục xử lý hoặc lưu vào local. |
| Mọi lời gọi instance đều dùng `invokevirtual` | Interface, constructor, private/super call và call site động có opcode hoặc quy tắc riêng. |
| Frame bytecode luôn là frame vật lý trong native stack | JIT có thể inline và tối ưu; JVM duy trì ngữ nghĩa và khả năng quan sát cần thiết. |

Nếu gặp `StackOverflowError`, hãy xem xét đệ quy không có điều kiện dừng, chuỗi lời gọi quá sâu hoặc stack thread quá nhỏ. Mỗi lời gọi lồng nhau có thể cần thêm frame logic, dù chi tiết vật lý phụ thuộc JVM và tối ưu JIT.

## Ghi nhớ

Khi một phương thức được gọi, JVM tạo frame có local variable array và operand stack. Tham số được đặt vào slot theo thứ tự; instance method dành slot 0 cho `this`, còn static method bắt đầu tham số ở slot 0. Java luôn truyền tham số theo giá trị: với object, bản sao được truyền là giá trị tham chiếu nên hai phía có thể cùng thay đổi đối tượng, nhưng gán lại tham số không thay đổi biến caller.

Khi phương thức kết thúc bình thường, opcode return tương ứng chuyển kết quả về operand stack của caller và frame callee được loại bỏ. Khi có ngoại lệ, JVM tháo frame theo stack unwinding. Đọc kết hợp descriptor, slot, lệnh invocation và opcode return trong `javap` sẽ giúp lần theo chính xác dữ liệu đi qua một lời gọi phương thức.
