# Liên kết frame với runtime constant pool của lớp tương ứng

Mỗi lần một phương thức Java được gọi, JVM tạo một **frame** để giữ trạng thái thực thi của lần gọi đó. Frame chứa vùng biến cục bộ, operand stack và một tham chiếu đến **runtime constant pool** của lớp định nghĩa phương thức đang chạy. Tham chiếu này giúp bytecode truy cập hằng số và giải quyết các symbolic reference đến lớp, field, method hoặc call site.

Điểm quan trọng là frame thuộc về một lần gọi phương thức, còn runtime constant pool thuộc về một lớp hoặc interface. Nhiều lần gọi, kể cả từ các thread khác nhau, có thể có các frame riêng nhưng cùng tham chiếu đến runtime constant pool của một lớp. Hiểu mối liên hệ đó giúp đọc bytecode, theo dõi dynamic linking và giải thích cách JVM biết một chỉ số constant pool trong lệnh đang nói đến thành phần nào.

## 1. Frame trong quá trình thực thi phương thức

### 1.1 Frame được tạo cho mỗi lần gọi

Khi một thread gọi một phương thức Java, JVM tạo frame mới cho lần gọi đó và đặt frame lên JVM stack của thread. Frame của phương thức gọi vẫn nằm bên dưới và tạm dừng cho đến khi lời gọi hiện tại hoàn tất.

Một frame có vòng đời gắn với lần gọi phương thức:

1. JVM tạo frame khi phương thức được gọi.
2. Tham số được đặt vào các slot đầu của local variable array; với instance method, slot đầu thường chứa `this`.
3. Bytecode chạy bằng cách đọc/ghi local variables và operand stack.
4. Khi phương thức return bình thường, giá trị trả về (nếu có) được chuyển cho frame của caller.
5. Nếu phương thức kết thúc bất thường do exception không được xử lý tại đó, frame được unwind và JVM tiếp tục tìm handler ở frame gọi.
6. Frame bị loại khỏi stack khi lần gọi kết thúc.

Mỗi thread có JVM stack riêng, vì vậy frame của hai thread không dùng chung local variables hoặc operand stack. Tuy nhiên, chúng có thể cùng truy cập metadata và runtime constant pool của một lớp.

### 1.2 Ba thành phần cốt lõi của frame

Theo mô hình trừu tượng trong đặc tả JVM, frame của một phương thức Java gồm ba thành phần chính:

| Thành phần | Chức năng |
|---|---|
| Local variable array | Lưu tham số và biến cục bộ của lần gọi phương thức. Các slot có thể chứa giá trị nguyên thủy hoặc reference. |
| Operand stack | Làm vùng làm việc cho các lệnh bytecode: nhận toán hạng, thực hiện phép toán, truyền tham số và nhận kết quả. |
| Reference đến runtime constant pool | Trỏ đến runtime constant pool của lớp định nghĩa phương thức hiện tại, phục vụ việc nạp hằng số và giải quyết symbolic reference. |

Đặc tả không yêu cầu mọi JVM phải bố trí frame vật lý giống nhau. JIT có thể giữ giá trị trong register, loại bỏ một số frame hoặc tối ưu lời gọi; frame ở đây là mô hình ngữ nghĩa mà JVM phải bảo toàn. Các phương thức native cũng có cách thực thi riêng và không nhất thiết có frame Java với cấu trúc nội bộ giống hệt.

### 1.3 Ví dụ local variables và operand stack

Xét lớp sau:

```java
public class Calculator {
    public int multiplyAndAdd(int left, int right) {
        int product = left * right;
        return product + 10;
    }
}
```

Trong một lần gọi `multiplyAndAdd(3, 4)`, frame có thể được hình dung như sau:

```text
Local variable array
slot 0 : this
slot 1 : left   = 3
slot 2 : right  = 4
slot 3 : product

Operand stack (thay đổi theo từng lệnh)
[]
-> [3]
-> [3, 4]
-> [12]
-> [12, 10]
-> [22]
```

Với instance method, `this` thường ở slot 0; hai tham số `int` tiếp theo ở slot 1 và 2. `product` nằm trong slot cục bộ riêng. Operand stack được dùng tạm thời khi nhân và cộng. Slot cụ thể phụ thuộc descriptor, loại phương thức và kiểu tham số; `long` và `double` chiếm hai slot trong mô hình local variable array của JVM.

## 2. Runtime constant pool thuộc về lớp

### 2.1 Từ constant pool trong class file đến runtime constant pool

Khi compiler tạo file `.class`, nó ghi một bảng **constant pool** trong class file. Bảng này chứa các hằng số và symbolic reference mà bytecode cần sử dụng. Khi JVM tạo định nghĩa lớp, nó xây dựng runtime constant pool tương ứng cho lớp đó.

Runtime constant pool là biểu diễn runtime theo lớp của cấu trúc `constant_pool` trong class file. Theo đặc tả JVM, mỗi class hoặc interface có runtime constant pool riêng, được cấp phát từ method area (vùng logic trong mô hình JVM). Cách lưu trữ vật lý phụ thuộc implementation; ví dụ HotSpot quản lý phần lớn class metadata trong Metaspace.

Runtime constant pool không phải một vùng riêng được tạo mới cho mỗi frame. Nhiều frame đang thực thi các method khác nhau của cùng một lớp có thể cùng tham chiếu đến runtime constant pool của lớp đó.

### 2.2 Những mục thường có trong constant pool

Một số loại entry phổ biến trong class file:

| Nhóm entry | Ví dụ hoặc mục đích |
|---|---|
| Numeric constants | Số nguyên, số thực, `long`, `double`. |
| `CONSTANT_Utf8` | Chuỗi UTF-8 dùng cho tên, descriptor và dữ liệu văn bản trong class file. |
| `CONSTANT_String` | Symbolic entry đại diện cho string constant. |
| `CONSTANT_Class` | Tên lớp hoặc interface, cũng được dùng trong một số lệnh liên quan kiểu. |
| `CONSTANT_Fieldref` | Tham chiếu biểu tượng đến field của một lớp. |
| `CONSTANT_Methodref` | Tham chiếu biểu tượng đến method của một class. |
| `CONSTANT_InterfaceMethodref` | Tham chiếu biểu tượng đến method của interface. |
| `CONSTANT_NameAndType` | Ghép tên thành viên với descriptor của nó. |
| `CONSTANT_MethodHandle` và `CONSTANT_MethodType` | Thông tin phục vụ method handle và các cơ chế gọi động. |
| `CONSTANT_Dynamic` và `CONSTANT_InvokeDynamic` | Hằng số động hoặc call site được liên kết thông qua bootstrap method. |

Constant pool không chỉ là danh sách literal như `10` hay `"hello"`. Nó còn là bảng tên và kiểu để JVM xác định lớp, field, method và các điểm gọi động mà bytecode tham chiếu.

### 2.3 Vì sao frame cần tham chiếu đến runtime constant pool?

Một opcode thường chứa chỉ số trỏ vào constant pool của class file đã sinh ra method đó. Khi bytecode chạy, JVM cần biết chỉ số này được diễn giải theo runtime constant pool nào.

Ví dụ, cùng một chỉ số `#12` trong hai class file khác nhau có thể đại diện cho hai entry hoàn toàn khác nhau. Tham chiếu trong frame cung cấp ngữ cảnh lớp để JVM tra cứu đúng runtime constant pool khi thực thi method.

```mermaid
flowchart TD
    A[Class file của OrderService] --> B[Constant pool trong class file]
    A --> C[Bytecode của các method]
    B --> D[Runtime constant pool của OrderService]
    C --> E[Frame của một lần gọi method]
    D --> F[Frame giữ tham chiếu đến pool]
    E --> F
    F --> G[Bytecode tra cứu entry theo index]
    G --> H[Constant hoặc symbolic reference]
    H --> I[Resolution khi cần]
```

Sơ đồ cho thấy runtime constant pool là tài nguyên theo lớp, còn frame là ngữ cảnh thực thi theo lần gọi.

## 3. Symbolic reference và dynamic linking

### 3.1 Symbolic reference là gì?

Trong class file, một lệnh bytecode thường không lưu địa chỉ bộ nhớ tuyệt đối của field hoặc method. Thay vào đó, constant pool giữ thông tin biểu tượng như tên lớp, tên thành viên và descriptor.

Ví dụ một `CONSTANT_Fieldref` có thể mô tả:

```text
class:       com/example/Order
name:        total
descriptor:  I
```

Đây là tham chiếu theo tên và kiểu. Khi JVM cần sử dụng entry đó, nó phải xác định lớp được nhắc đến, tìm field phù hợp, kiểm tra quyền truy cập và liên kết symbolic reference theo quy tắc JVM.

### 3.2 Resolution

**Resolution** là quá trình chuyển symbolic reference thành tham chiếu trực tiếp đến thực thể runtime tương ứng, chẳng hạn lớp, field hoặc method. Tham chiếu trực tiếp là khái niệm của đặc tả; implementation có thể dùng con trỏ, handle, cache hoặc cấu trúc nội bộ khác.

JVM có thể thực hiện resolution sớm hoặc trì hoãn đến khi một symbolic reference được sử dụng, tùy entry và quy tắc của đặc tả. Vì vậy, việc class được nạp không có nghĩa mọi tham chiếu trong constant pool đã được giải quyết ngay.

Resolution có thể phát hiện lỗi như:

- Không tìm thấy lớp hoặc interface được tham chiếu.
- Không tìm thấy field hoặc method có tên và descriptor tương ứng.
- Truy cập thành viên vi phạm quy tắc quyền truy cập.
- Quan hệ kiểu hoặc ràng buộc liên kết giữa các class loader không hợp lệ.

Các lỗi này có thể xuất hiện khi chương trình chạm đến một đường code lần đầu, dù ứng dụng đã chạy được một thời gian.

### 3.3 Resolution không đồng nghĩa với dynamic dispatch

Hai bước cần được phân biệt:

1. **Resolution** xác định method được symbolic reference mô tả theo quy tắc tra cứu của JVM.
2. **Method selection / dynamic dispatch** với các lệnh gọi ảo xác định implementation thực tế dựa trên class runtime của receiver.

Ví dụ:

```java
class Animal {
    void speak() {
        System.out.println("animal");
    }
}

class Dog extends Animal {
    @Override
    void speak() {
        System.out.println("dog");
    }
}

class Speaker {
    void say(Animal animal) {
        animal.speak();
    }
}
```

Trong bytecode của `Speaker.say`, symbolic reference chỉ ra method `Animal.speak:()V`. Khi chạy `say(new Dog())`, JVM đã giải quyết tham chiếu method theo class/interface được mô tả, sau đó `invokevirtual` chọn implementation override `Dog.speak()` dựa trên class thực tế của receiver.

Do đó, runtime constant pool cung cấp ngữ cảnh và tham chiếu biểu tượng; nó không tự quyết định mọi implementation override tại compile time.

## 4. Bytecode sử dụng runtime constant pool như thế nào?

### 4.1 `ldc`: nạp constant

Lệnh `ldc` (và các biến thể như `ldc_w`, `ldc2_w`) lấy một constant theo index trong runtime constant pool rồi đẩy giá trị lên operand stack.

```java
static String label() {
    return "JVM runtime";
}
```

Bytecode có thể có dạng:

```text
ldc           #7   // String JVM runtime
areturn
```

Chỉ số `#7` ở đây là ví dụ; index thực tế do compiler quyết định. Khi đọc class file, hãy đối chiếu dòng `ldc #7` với entry `#7` trong phần `Constant pool` của `javap -v`.

### 4.2 `getfield` và `putfield`

Các lệnh `getfield` và `putfield` tham chiếu đến entry field trong constant pool:

```java
class Order {
    int total;

    int readTotal() {
        return total;
    }
}
```

Bytecode rút gọn:

```text
aload_0
getfield      #9   // Field total:I
ireturn
```

`getfield` lấy reference đến đối tượng từ operand stack, dùng field reference trong runtime constant pool để xác định field, rồi đẩy giá trị field lên operand stack. `putfield` thực hiện chiều ngược lại để ghi giá trị.

Các lệnh `getstatic` và `putstatic` cũng dùng field reference trong constant pool nhưng truy cập field static. Khi cần, JVM còn phải tuân thủ quy tắc khởi tạo lớp và kiểm tra quyền truy cập tương ứng.

### 4.3 Các lệnh gọi method

Các lệnh gọi method thường lấy symbolic reference từ constant pool:

| Opcode | Mục đích khái quát | Loại tham chiếu thường dùng |
|---|---|---|
| `invokestatic` | Gọi static method. | `CONSTANT_Methodref` hoặc dạng được đặc tả cho method phù hợp. |
| `invokespecial` | Gọi constructor, private method hoặc method được chọn theo ngữ nghĩa `super`/special invocation. | `CONSTANT_Methodref` hoặc `CONSTANT_InterfaceMethodref` theo trường hợp. |
| `invokevirtual` | Gọi instance method theo cơ chế virtual dispatch. | `CONSTANT_Methodref`. |
| `invokeinterface` | Gọi method thông qua interface. | `CONSTANT_InterfaceMethodref`. |
| `invokedynamic` | Gọi call site được liên kết bằng bootstrap method. | `CONSTANT_InvokeDynamic`. |

Khi một lệnh gọi chạy, JVM dùng frame hiện tại để truy cập runtime constant pool của method đang thực thi, đọc entry được chỉ định và thực hiện resolution/dispatch theo opcode.

### 4.4 `new`, `checkcast`, `instanceof` và kiểu lớp

Các lệnh như `new`, `anewarray`, `checkcast` và `instanceof` cũng có thể tham chiếu `CONSTANT_Class` trong runtime constant pool. JVM cần xác định kiểu được nhắc đến và áp dụng quy tắc nạp, liên kết hoặc kiểm tra kiểu thích hợp.

Ví dụ:

```java
Object value = new StringBuilder();
if (value instanceof StringBuilder) {
    return (StringBuilder) value;
}
```

Bytecode có thể dùng `instanceof` và `checkcast` với index class tương ứng. Khi xem `javap`, hãy tra index trong constant pool để biết kiểu nào đang được kiểm tra.

## 5. Runtime constant pool và các frame trong cùng một lớp

### 5.1 Nhiều frame, một runtime constant pool

Giả sử `OrderService` có hai method `create()` và `validate()`. Khi thread gọi `create()`, frame của `create` tham chiếu đến runtime constant pool của `OrderService`. Nếu `create()` gọi `validate()`, frame mới của `validate` cũng tham chiếu đến runtime constant pool của cùng lớp.

```mermaid
flowchart TD
    A[Thread A JVM stack] --> B[Frame: OrderService.create]
    B --> C[Frame: OrderService.validate]
    B -. reference .-> P[Runtime constant pool: OrderService]
    C -. reference .-> P
    D[Thread B JVM stack] --> E[Frame: OrderService.create]
    E -. reference .-> P
```

Mỗi frame vẫn có local variables và operand stack riêng. Runtime constant pool là dữ liệu theo lớp, nên các frame có thể cùng tham chiếu đến nó.

### 5.2 Cùng tên method nhưng lớp định nghĩa khác nhau

Tham chiếu runtime constant pool gắn với lớp định nghĩa method, không đơn giản là class của đối tượng receiver.

Ví dụ `Dog` kế thừa `Animal` nhưng không override `speak()`:

```java
Animal animal = new Dog();
animal.speak();
```

Nếu JVM thực thi implementation `Animal.speak()`, frame được tạo cho method định nghĩa trong `Animal` và tham chiếu runtime constant pool của `Animal`. Receiver vẫn là một đối tượng `Dog`, nhưng bytecode của method hiện tại thuộc `Animal`.

Nếu `Dog` override `speak()` và dynamic dispatch chọn `Dog.speak()`, frame mới thuộc method định nghĩa trong `Dog`, nên tham chiếu runtime constant pool của `Dog`.

Điều này đặc biệt hữu ích khi đọc stack trace hoặc phân tích framework dùng kế thừa: kiểu runtime của receiver và lớp định nghĩa method đang chạy có thể khác nhau.

### 5.3 Nhiều class loader tạo các runtime constant pool độc lập

Danh tính một lớp runtime phụ thuộc tên nhị phân và defining class loader. Nếu hai class loader định nghĩa hai lớp cùng tên, JVM xem đó là hai định nghĩa lớp khác nhau, mỗi định nghĩa có runtime constant pool riêng.

Điều này xuất hiện trong plugin system hoặc application server khi nhiều ứng dụng cô lập cùng thư viện. Một frame của lớp do loader A định nghĩa tham chiếu runtime constant pool của định nghĩa đó; frame của lớp cùng tên do loader B định nghĩa tham chiếu pool khác. Không thể chỉ dựa vào tên lớp để kết luận hai frame dùng chung constant pool.

## 6. Các cơ chế liên kết động đặc biệt

### 6.1 `invokedynamic` và bootstrap method

`invokedynamic` cho phép bytecode gọi một call site được liên kết tại runtime thông qua bootstrap method. Constant pool chứa `CONSTANT_InvokeDynamic`, trỏ đến thông tin bootstrap và `NameAndType` của call site.

Khi call site được liên kết, JVM gọi bootstrap method để nhận một `CallSite` phù hợp. Sau khi liên kết, các lần thực thi tiếp theo sử dụng call site đã thiết lập theo quy tắc JVM.

Java compiler có thể dùng `invokedynamic` cho lambda expression và string concatenation trong các JDK hiện đại, nhưng cách sinh bytecode cụ thể phụ thuộc phiên bản compiler và target release.

### 6.2 Dynamic constant (`CONSTANT_Dynamic`)

Dynamic constant là constant pool entry có giá trị được tính tại runtime thông qua bootstrap method. Khi lệnh `ldc` tham chiếu dynamic constant, JVM có thể phải liên kết entry đó trước khi đẩy giá trị lên operand stack.

Vì vậy, không phải mọi entry trong runtime constant pool đều là literal có sẵn ngay khi class được nạp. Một số entry cần resolution hoặc bootstrap linkage khi được sử dụng.

### 6.3 Resolution và cache

Sau khi symbolic reference được giải quyết, JVM có thể giữ kết quả liên kết để những lần sử dụng tiếp theo không phải lặp lại toàn bộ quá trình tra cứu. Cách cache và biểu diễn tham chiếu trực tiếp là chi tiết implementation; chương trình Java không nên phụ thuộc vào địa chỉ hoặc cấu trúc nội bộ cụ thể.

Đặc tả JVM yêu cầu resolution có hành vi nhất quán khi nhiều thread cùng chạm đến một symbolic reference. Một lỗi resolution được phát hiện ở một entry sẽ được thể hiện theo quy tắc lỗi liên kết của JVM ở những lần sử dụng sau; không nên coi việc một thread đã resolve thành công một entry là bằng chứng rằng mọi entry khác của lớp cũng đã resolve.

## 7. Quan sát constant pool và bytecode bằng javap

### 7.1 Biên dịch ví dụ

Tạo một lớp có literal, field và method call:

```java
class Product {
    int price;

    int price() {
        return price;
    }
}

public class Checkout {
    int total(Product product, int quantity) {
        return product.price() * quantity + 5;
    }

    String label() {
        return "checkout";
    }
}
```

Biên dịch và xem class file:

```bash
javac -g Product.java Checkout.java
javap -c -v -p Checkout
```

### 7.2 Cách đối chiếu index

Trong output `javap -v`, phần `Constant pool` có thể có các entry tương tự:

```text
#7  = Methodref  #8.#9    // Product.price:()I
#8  = Class      #10      // Product
#9  = NameAndType #11:#12 // price:()I
#13 = String     #14      // checkout
```

Các số index ở trên chỉ minh họa. Trong phần `Code`, bạn có thể thấy:

```text
invokevirtual #7  // Method Product.price:()I
ldc           #13 // String checkout
```

Đọc theo hai bước:

1. Lệnh bytecode cung cấp index, ví dụ `#7`.
2. Tra entry cùng index trong constant pool để biết symbolic reference hoặc constant mà lệnh sử dụng.

Với method call, tiếp tục đọc `NameAndType` để xác định descriptor. Descriptor `()I` nghĩa là không có tham số và trả về `int`; descriptor `(I)Ljava/lang/String;` nghĩa là nhận một `int` và trả về `String`.

### 7.3 Quan sát frame ở runtime

Thread dump cho thấy stack trace của các frame đang hoạt động, tên method và lớp liên quan. Nó không in trực tiếp con trỏ runtime constant pool của từng frame. Để hiểu entry mà bytecode sử dụng, kết hợp stack trace với `javap -c -v` trên class file tương ứng.

Các công cụ hữu ích:

```bash
jcmd <pid> Thread.print
jcmd <pid> VM.classloader_stats
```

`Thread.print` giúp xác định method nào đang hoạt động hoặc đang chờ. `VM.classloader_stats` trên HotSpot cung cấp thống kê loader và lớp liên quan. Khi điều tra lỗi liên kết, kết hợp log class loading với constant pool của đúng artifact và class loader đã định nghĩa lớp.

## 8. Các lỗi thường gặp khi liên kết symbolic reference

| Lỗi | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| `NoClassDefFoundError` | JVM cần lớp được tham chiếu nhưng không thể sử dụng định nghĩa đó. | Kiểm tra dependency runtime, loader, module path và lỗi khởi tạo trước đó. |
| `NoSuchFieldError` | Field được tham chiếu trong bytecode không tồn tại với tên/descriptor mong đợi ở runtime. | So sánh phiên bản class lúc compile và class thực tế được nạp. |
| `NoSuchMethodError` | Method được tham chiếu không tồn tại với tên/descriptor mong đợi. | Kiểm tra dependency bị lệch phiên bản hoặc API thay đổi không tương thích nhị phân. |
| `IllegalAccessError` | Resolution tìm thấy thành viên nhưng quyền truy cập runtime không cho phép sử dụng. | Kiểm tra access flags, package, module và class loader. |
| `IncompatibleClassChangeError` | Cấu trúc class/interface hoặc loại thành viên thay đổi không tương thích với bytecode đã biên dịch. | So sánh API compile-time và runtime, nhất là thay đổi class/interface hoặc static/instance. |
| `BootstrapMethodError` | Bootstrap method của dynamic constant hoặc invokedynamic thất bại. | Kiểm tra bootstrap method, method handle, kiểu call site và nguyên nhân lồng bên trong. |
| `ClassCastException` với tên lớp giống nhau | Hai định nghĩa kiểu có thể đến từ class loader khác nhau. | Kiểm tra defining loader của cả hai lớp và ranh giới plugin/module. |

Những lỗi này thường phản ánh khác biệt giữa bytecode đã biên dịch và môi trường runtime thực tế. Một ứng dụng có thể biên dịch thành công nhưng thất bại khi một entry trong runtime constant pool được resolve lần đầu.

## 9. Những điểm cần ghi nhớ

- Frame được tạo cho mỗi lần gọi phương thức Java và có local variable array, operand stack cùng tham chiếu đến runtime constant pool của lớp định nghĩa method đang chạy.
- Runtime constant pool thuộc về class hoặc interface; nó không được tạo mới cho mỗi frame. Nhiều frame có thể cùng tham chiếu đến một pool.
- Constant pool trong class file chứa literal, tên, descriptor và symbolic reference. Khi lớp được định nghĩa, JVM tạo runtime constant pool tương ứng.
- Chỉ số constant pool trong bytecode phải được diễn giải theo runtime constant pool của method hiện tại.
- Resolution chuyển symbolic reference thành tham chiếu runtime phù hợp. JVM có thể thực hiện sớm hoặc trì hoãn theo quy tắc của đặc tả.
- Resolution method và dynamic dispatch là hai bước khác nhau: resolution xác định tham chiếu method; virtual dispatch chọn implementation theo class runtime của receiver.
- Với method kế thừa, frame tham chiếu runtime constant pool của lớp định nghĩa implementation đang chạy, không nhất thiết là class của receiver.
- `ldc`, `getfield`, `invokevirtual`, `new`, `checkcast` và `invokedynamic` là những ví dụ về lệnh sử dụng entry trong runtime constant pool.
- Dùng `javap -c -v -p` để đối chiếu opcode và constant pool index; dùng thread dump để biết frame nào đang hoạt động.

Khi lần theo một lệnh bytecode, hãy xác định frame hiện tại thuộc method nào, method được định nghĩa trong lớp nào, index trỏ đến entry nào trong constant pool và symbolic reference đó đã được resolve ra sao. Chuỗi liên kết này nối trạng thái thực thi của một lần gọi với metadata dùng chung của lớp.
