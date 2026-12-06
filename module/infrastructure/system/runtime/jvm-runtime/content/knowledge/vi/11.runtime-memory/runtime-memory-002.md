# JVM stack, frame và thời gian sống theo lời gọi phương thức

Mỗi thread Java có một **JVM stack** riêng để theo dõi các lần gọi phương thức. Mỗi lần gọi phương thức Java tạo một **frame** mới; frame giữ tham số, biến cục bộ, operand stack và thông tin cần thiết để thực thi bytecode. Khi phương thức kết thúc, frame của lần gọi đó được loại khỏi stack. Quy tắc này giải thích vì sao biến cục bộ thuộc về từng lần gọi, vì sao đệ quy sâu có thể gây `StackOverflowError`, và vì sao stack trace thể hiện chuỗi lời gọi đang hoạt động.

JVM stack có quan hệ chặt chẽ với heap nhưng phục vụ mục đích khác. Frame lưu giá trị cục bộ và reference; object mà reference trỏ tới thường được quản lý trên heap. Vì vậy, kết thúc một phương thức làm frame biến mất, nhưng object được tạo trong phương thức chỉ có thể được garbage collector thu hồi khi không còn đường tham chiếu reachable nào khác.

## 1. JVM stack trong mô hình runtime

### 1.1 Mỗi thread có stack riêng

Khi một thread được tạo, JVM cung cấp cho thread đó một JVM stack để lưu các frame của những lời gọi phương thức. Thread đang thực thi một phương thức thì frame của phương thức đó nằm ở đỉnh stack; nếu phương thức gọi phương thức khác, một frame mới được đẩy lên trên frame của caller.

```mermaid
flowchart TD
    subgraph T1[Thread A - JVM stack riêng]
        A1[Frame: main]
        A2[Frame: service.handle]
        A3[Frame: repository.find]
        A1 --> A2 --> A3
    end
    subgraph T2[Thread B - JVM stack riêng]
        B1[Frame: main hoặc task]
        B2[Frame: service.handle]
        B1 --> B2
    end
    H[(Java heap dùng chung)]
    A2 -. reference .-> H
    B2 -. reference .-> H
```

Hai thread có stack và frame riêng, kể cả khi chúng đang thực thi cùng một method. Chúng vẫn có thể cùng giữ reference đến một object trên heap. Stack riêng không làm object được tham chiếu trở thành riêng tư cho thread.

### 1.2 Stack lưu trạng thái lời gọi, không phải toàn bộ object

Frame chứa các giá trị cần cho một lần thực thi phương thức: tham số, biến cục bộ, toán hạng tạm và tham chiếu đến runtime constant pool của lớp định nghĩa method. Nếu biến cục bộ là reference, slot lưu reference đó; object được tham chiếu thường nằm trên heap.

```java
void process() {
    Customer customer = new Customer("Lan");
    int retries = 3;
    // Dùng customer và retries.
}
```

Trong mô hình Java thông thường:

- `customer` và `retries` là biến cục bộ thuộc frame của `process()`.
- `customer` chứa reference đến object `Customer`.
- Object `Customer` và object `String` mà field `name` tham chiếu đến được quản lý trên heap.
- Khi `process()` kết thúc, frame bị loại khỏi stack. Object `Customer` chỉ trở thành ứng viên thu gom nếu không còn reference reachable nào khác.

JIT có thể tối ưu cách biểu diễn, giữ giá trị trong register hoặc loại bỏ một số cấp phát nếu chứng minh được an toàn. Vì vậy, đây là mô hình ngữ nghĩa của Java/JVM, không phải cam kết rằng mỗi biến cục bộ luôn chiếm một ô nhớ vật lý cố định.

## 2. Frame được tạo và kết thúc khi nào?

### 2.1 Một frame cho mỗi lần gọi phương thức Java

Khi một thread gọi phương thức Java, JVM tạo frame cho lần gọi đó và đặt nó lên JVM stack của thread. Frame của caller vẫn còn ở bên dưới nhưng tạm dừng tại điểm gọi.

Ví dụ:

```java
public class Checkout {
    public static void main(String[] args) {
        Checkout checkout = new Checkout();
        int total = checkout.calculate(4, 5);
        System.out.println(total);
    }

    int calculate(int price, int quantity) {
        int subtotal = price * quantity;
        return applyTax(subtotal);
    }

    int applyTax(int subtotal) {
        return subtotal + 10;
    }
}
```

Trong lúc `applyTax()` đang chạy, stack của thread có thể được hình dung từ dưới lên như sau:

```text
Bottom of stack
┌──────────────────────────────┐
│ Frame: main                  │
│ checkout, total, args        │
├──────────────────────────────┤
│ Frame: calculate             │
│ this, price, quantity,       │
│ subtotal                     │
├──────────────────────────────┤
│ Frame: applyTax              │
│ this, subtotal               │
└──────────────────────────────┘
Top of stack - method executing
```

Khi `applyTax()` trả về, frame của nó bị loại bỏ và kết quả được chuyển về frame `calculate`. Sau đó `calculate()` trả về, frame của nó bị loại bỏ; cuối cùng `main()` tiếp tục và kết thúc.

### 2.2 Thời gian sống của frame

| Sự kiện | Điều xảy ra với frame |
|---|---|
| Thread gọi method | JVM tạo frame mới và đẩy lên stack. |
| Method đang thực thi | Frame giữ local variables, operand stack và trạng thái cần thiết. |
| Method gọi method khác | Frame caller vẫn còn; frame callee được đẩy lên trên. |
| Method return bình thường | Frame hiện tại bị loại; kết quả (nếu có) được chuyển cho caller. |
| Exception không được xử lý trong method | JVM có thể unwind frame hiện tại và tìm handler ở caller. |
| Thread kết thúc | Các frame còn lại của thread không còn hoạt động. |

Frame gắn với một lần gọi, không gắn với định nghĩa method. Gọi cùng một method 100 lần theo 100 lần gọi lồng nhau có thể tạo 100 frame logic. Hai thread gọi cùng method đồng thời cũng có frame riêng.

### 2.3 Frame và method native

Mô hình frame trong đặc tả mô tả việc thực thi method Java. Khi Java gọi method `native`, JVM chuyển sang implementation native thông qua JNI hoặc cơ chế tương ứng. JVM có thể dùng native method stack hoặc cấu trúc nội bộ khác để thực thi; không nên giả định mọi native call có frame Java giống hệt một method bytecode.

Stack trace vẫn có thể hiển thị native method với dấu hiệu như `Native Method`, nhưng trạng thái native và stack của hệ điều hành phụ thuộc JVM, thư viện native và nền tảng.

## 3. Ba thành phần chính của frame

Theo mô hình trừu tượng của đặc tả JVM, frame của method Java có ba thành phần:

| Thành phần | Chức năng |
|---|---|
| Local variable array | Lưu tham số và biến cục bộ của lần gọi method. |
| Operand stack | Vùng làm việc cho bytecode: nhận toán hạng, thực hiện phép toán, truyền tham số và nhận kết quả. |
| Reference đến runtime constant pool | Cung cấp ngữ cảnh để bytecode truy cập constant và resolve symbolic reference của lớp định nghĩa method. |

Kích thước local variable array và operand stack được xác định khi biên dịch method, thể hiện trong `Code` attribute qua `max_locals` và `max_stack`. JVM implementation có thể tổ chức dữ liệu vật lý khác nhau miễn bảo toàn hành vi được đặc tả.

### 3.1 Local variable array

Local variable array được đánh chỉ số từ 0. Với instance method, slot 0 thường chứa `this`; tham số tiếp theo chiếm các slot sau đó. Với static method không có `this`, nên tham số đầu tiên bắt đầu ở slot 0.

```java
class Point {
    int move(int dx, long distance) {
        int result = dx + (int) distance;
        return result;
    }

    static int clamp(int value, int min, int max) {
        return Math.max(min, Math.min(value, max));
    }
}
```

Trong mô hình slot của JVM:

| Method | Slot | Giá trị |
|---|---:|---|
| `move` (instance) | 0 | `this` |
|  | 1 | `dx` (`int`) |
|  | 2–3 | `distance` (`long`, chiếm hai slot) |
|  | 4 | `result` |
| `clamp` (static) | 0 | `value` |
|  | 1 | `min` |
|  | 2 | `max` |

`long` và `double` chiếm hai slot liên tiếp trong mô hình local variable array của JVM; các kiểu khác, gồm reference, chiếm một slot. JVM không yêu cầu slot giữ một biến duy nhất trong suốt toàn bộ method: compiler có thể tái sử dụng slot khi các biến có thời gian sống không chồng lấn.

`LocalVariableTable` trong class file chứa tên biến và phạm vi bytecode nếu compiler ghi debug information. Nếu không biên dịch với thông tin debug phù hợp, `javap -l` có thể không hiển thị tên biến cục bộ dù bytecode vẫn hoạt động bình thường.

### 3.2 Operand stack

Bytecode thường thao tác trên operand stack thay vì ghi mọi giá trị trung gian vào biến có tên. Ví dụ:

```java
int calculate(int left, int right) {
    return left * right + 10;
}
```

Bytecode có thể tương tự:

```text
iload_1       // Đưa left lên operand stack
iload_2       // Đưa right lên operand stack
imul          // Lấy hai int, nhân và đẩy kết quả
bipush 10     // Đẩy số 10
iadd          // Cộng hai int
ireturn       // Trả kết quả int
```

Trạng thái stack thay đổi theo từng lệnh:

```text
[]
[left]
[left, right]
[left * right]
[left * right, 10]
[left * right + 10]
[]  -> return
```

Operand stack có quy tắc kiểu nghiêm ngặt. Mỗi opcode yêu cầu loại giá trị và độ sâu stack phù hợp; verifier dùng thông tin kiểu và stack map frame để kiểm tra bytecode. `max_stack` cho biết độ sâu tối đa cần thiết của operand stack trong method.

### 3.3 Reference đến runtime constant pool

Frame có tham chiếu đến runtime constant pool của lớp định nghĩa method đang chạy. Runtime constant pool là cấu trúc theo lớp, được tạo từ constant pool trong class file khi lớp được định nghĩa. Nó chứa literal, tên, descriptor và symbolic reference đến lớp, field, method hoặc call site.

Ví dụ, bytecode `invokevirtual #12` dùng index `#12` để xác định entry trong runtime constant pool của method hiện tại. JVM resolve symbolic reference đó theo quy tắc linking. Nhiều frame của các method cùng lớp có thể cùng tham chiếu một runtime constant pool; pool không được tạo mới cho mỗi lần gọi.

## 4. Theo dõi một lời gọi bằng bytecode

Xét ví dụ:

```java
public class FrameDemo {
    static int sum(int a, int b) {
        int result = a + b;
        return result;
    }

    public static void main(String[] args) {
        int answer = sum(7, 8);
        System.out.println(answer);
    }
}
```

Biên dịch và xem bytecode:

```bash
javac -g FrameDemo.java
javap -c -v -p FrameDemo
```

Phần `Code` của `sum` có thể gần giống:

```text
static int sum(int, int);
  Code:
     0: iload_0
     1: iload_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ireturn
```

Đây là static method nên không có slot `this`. Slot 0 chứa `a`, slot 1 chứa `b`, slot 2 chứa `result`. Khi `main` gọi `sum(7, 8)`, JVM tạo frame của `sum`, đặt hai tham số vào local variable array và thực thi bytecode. `ireturn` trả giá trị `15` về caller; frame `sum` kết thúc và `main` tiếp tục với `answer = 15`.

Các offset và opcode cụ thể có thể khác theo compiler, phiên bản Java và cấu trúc biểu thức. Hãy dùng class file thực tế làm căn cứ khi phân tích.

## 5. Kết thúc method và trả kết quả

### 5.1 Các lệnh return

JVM có các lệnh return tương ứng với loại kết quả:

| Opcode | Loại kết quả |
|---|---|
| `ireturn` | `int`, `boolean`, `byte`, `char`, `short` (nhóm int-like) |
| `lreturn` | `long` |
| `freturn` | `float` |
| `dreturn` | `double` |
| `areturn` | Reference |
| `return` | `void` |

Khi method trả về, JVM kết thúc frame hiện tại. Nếu có giá trị trả về, giá trị đó được chuyển sang operand stack của frame caller. Caller tiếp tục sau lệnh gọi method.

### 5.2 Return không giải phóng object một cách trực tiếp

```java
Customer createCustomer() {
    Customer customer = new Customer("Mai");
    return customer;
}
```

Frame `createCustomer` kết thúc sau `areturn`, nhưng reference đến object được chuyển về caller. Object vẫn reachable nếu caller giữ reference. Chỉ khi không còn đường tham chiếu reachable nào đến object thì GC mới có thể thu hồi nó trong một chu kỳ thích hợp.

Nếu method không trả object nhưng lưu reference vào field static, collection, cache hoặc một object sống lâu, object được tạo trong method vẫn có thể tiếp tục sống sau khi frame bị loại.

## 6. Exception làm unwind frame như thế nào?

### 6.1 Tìm handler trong frame hiện tại

Khi bytecode ném exception bằng `athrow`, hoặc một opcode phát sinh exception, JVM tìm exception handler phù hợp trong `Code` attribute của method hiện tại. Việc chọn handler dựa trên vị trí lệnh gây exception và kiểu exception.

Nếu tìm được handler, JVM chuyển điều khiển đến `handler_pc`; operand stack tại handler được thiết lập với reference đến exception. Compiler thường lưu reference đó vào local variable bằng lệnh `astore`.

### 6.2 Không có handler thì frame bị unwind

Nếu method hiện tại không có handler phù hợp:

1. Frame hiện tại kết thúc bất thường và bị loại khỏi stack.
2. JVM tiếp tục tìm handler trong frame của caller.
3. Nếu caller cũng không xử lý, frame caller bị unwind.
4. Quá trình lặp cho đến khi tìm được handler hoặc exception thoát khỏi thread dưới dạng uncaught exception.

Ví dụ:

```java
void controller() {
    service();
}

void service() {
    repository();
}

void repository() {
    throw new IllegalStateException("database unavailable");
}
```

Nếu không có `catch` phù hợp, exception đi từ frame `repository` lên `service`, rồi `controller`, sau đó tiếp tục đến entry point của thread. Stack trace phản ánh chuỗi lời gọi tại thời điểm exception được tạo, dù một số chi tiết có thể được JVM/JIT tái dựng hoặc tối ưu.

### 6.3 finally và synchronized khi frame kết thúc

`finally` không phải một opcode riêng của JVM. Compiler thường sinh bytecode cleanup trên các đường thoát bình thường và exception handler cho đường kết thúc bất thường. Khi frame bị unwind, các đoạn cleanup được compiler tạo sẽ chạy theo ngữ nghĩa Java nếu JVM vẫn tiếp tục thực thi bình thường.

Với synchronized method, monitor được JVM lấy khi method bắt đầu và nhả khi method kết thúc, dù return bình thường hay kết thúc do exception. Với synchronized block, compiler sinh `monitorenter`/`monitorexit` và handler để nhả monitor trên đường exception.

Các cơ chế này không chạy nếu process bị dừng cưỡng bức hoặc JVM crash trước khi có thể thực thi cleanup.

## 7. Đệ quy, độ sâu stack và StackOverflowError

### 7.1 Mỗi lời gọi đệ quy tạo thêm frame logic

Đệ quy là method tự gọi chính nó, trực tiếp hoặc gián tiếp:

```java
static int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
```

Với `factorial(4)`, các frame logic lồng nhau là:

```text
factorial(4)
  factorial(3)
    factorial(2)
      factorial(1)
```

Mỗi frame có giá trị `n` riêng. Khi frame sâu nhất trả về, kết quả được truyền ngược qua các frame caller.

### 7.2 StackOverflowError

Nếu một thread cần nhiều stack space hơn giới hạn được phép, JVM có thể ném `StackOverflowError`. Nguyên nhân phổ biến:

- Đệ quy không có điều kiện dừng.
- Đệ quy có điều kiện dừng nhưng độ sâu quá lớn.
- Chuỗi lời gọi lồng nhau quá sâu.
- Một số framework tạo chuỗi callback hoặc proxy gọi vòng lặp ngoài dự kiến.

Ví dụ lỗi:

```java
static void recurseForever() {
    recurseForever();
}
```

Mỗi lần gọi tạo thêm trạng thái lời gọi; cuối cùng thread vượt giới hạn stack và gặp `StackOverflowError`.

### 7.3 Kích thước stack và `-Xss`

Trên HotSpot, `-Xss` thường dùng để cấu hình kích thước stack cho platform thread:

```bash
java -Xss1m -jar app.jar
```

Giá trị mặc định phụ thuộc JVM, nền tảng và cấu hình. Tăng stack có thể cho phép call depth lớn hơn, nhưng cũng làm tăng lượng bộ nhớ native tiềm năng dành cho mỗi platform thread và có thể giảm số thread tạo được. Giảm stack quá thấp có thể khiến `StackOverflowError` xảy ra sớm hơn.

Không nên dùng tăng `-Xss` như cách sửa đầu tiên cho đệ quy vô hạn hoặc call chain không cần thiết. Hãy kiểm tra stack trace, thuật toán, điều kiện dừng và khả năng chuyển sang vòng lặp.

### 7.4 StackOverflowError khác OutOfMemoryError

Hai lỗi có thể cùng liên quan đến tài nguyên bộ nhớ nhưng biểu hiện khác nhau:

| Lỗi | Ý nghĩa |
|---|---|
| `StackOverflowError` | Một thread cần stack space vượt quá giới hạn mà JVM cho phép. |
| `OutOfMemoryError: unable to create native thread` | JVM/OS không thể tạo thêm thread do giới hạn tài nguyên, native memory hoặc giới hạn hệ điều hành. |
| `OutOfMemoryError: Java heap space` | Không thể cấp phát object trên Java heap theo yêu cầu. |

Đọc đúng loại lỗi giúp chọn đúng bằng chứng: thread dump và stack trace cho stack overflow; số thread, giới hạn tiến trình và native memory cho lỗi tạo thread; heap dump và GC log cho heap exhaustion.

## 8. JVM stack, heap và các vùng nhớ khác

| Vùng nhớ | Phạm vi | Nội dung khái quát | Ví dụ lỗi hoặc dấu hiệu |
|---|---|---|---|
| JVM stack | Riêng từng thread | Frame, local variables, operand stack và trạng thái lời gọi. | `StackOverflowError` |
| Java heap | Dùng chung giữa các thread | Object và array. | `OutOfMemoryError: Java heap space` |
| Method area (khái niệm của đặc tả) | Logic dùng chung | Cấu trúc theo lớp, runtime constant pool, dữ liệu method/field. | Cạn class metadata tùy implementation |
| Metaspace (HotSpot) | Native memory | Phần lớn class metadata trong HotSpot. | `OutOfMemoryError: Metaspace` |
| Code Cache (HotSpot) | Native memory | Mã máy do JIT biên dịch. | Cảnh báo/ảnh hưởng khi Code Cache đầy |
| Native memory khác | Theo tiến trình/thread | JNI allocation, direct buffer, native library và cấu trúc JVM. | Native memory pressure |

Đặc tả JVM mô tả JVM stack, heap và method area ở mức logic. Metaspace và Code Cache là cách HotSpot triển khai, không phải tên vùng bắt buộc mọi JVM phải có.

### 8.1 Local reference không đồng nghĩa object nằm trên stack

Một nhầm lẫn thường gặp là nghĩ object được tạo trong method sẽ nằm trên JVM stack vì biến reference là biến cục bộ. Thực tế, mô hình Java thông thường là reference nằm trong local variable slot, còn object được quản lý trên heap.

JIT có thể thực hiện escape analysis và scalar replacement để tránh cấp phát object vật lý trong một số trường hợp. Đây là tối ưu của runtime, không làm thay đổi ngữ nghĩa chương trình và không phải quy tắc rằng mọi object cục bộ đều được cấp phát trên stack.

### 8.2 Stack riêng không tự bảo vệ dữ liệu dùng chung

Hai thread có local variable array riêng, nhưng nếu cả hai local variable cùng chứa reference đến một object, chúng vẫn có thể cùng đọc/ghi object đó. Cần dùng synchronization, volatile, lock hoặc cấu trúc concurrent phù hợp để bảo đảm visibility và atomicity theo Java Memory Model.

```java
class SharedCounter {
    int value;
}

SharedCounter shared = new SharedCounter();
// Thread A và Thread B đều có thể giữ reference đến shared.
```

Việc reference được lưu trong frame riêng không ngăn race condition trên `shared.value`.

## 9. JIT có thể thay đổi biểu diễn vật lý của frame

### 9.1 Frame trong đặc tả và stack frame vật lý

Frame là mô hình thực thi mà JVM phải bảo toàn. Khi method chạy bằng interpreter, implementation có thể dùng cấu trúc gần với frame mô hình. Khi JIT biên dịch, JVM có thể inline method, giữ biến trong CPU register, loại bỏ một số phép tính hoặc tối ưu frame vật lý.

Ví dụ, nếu `calculate()` gọi `add()` rất nhỏ, JIT có thể inline nội dung `add()` vào mã máy của `calculate()`. Khi đó không nhất thiết tồn tại một native stack frame riêng tương ứng với `add()` ở thời điểm máy đang chạy.

### 9.2 Deoptimization và tái dựng stack frame

JIT có thể tối ưu dựa trên giả định từ profile runtime. Nếu giả định không còn đúng, JVM có thể deoptimize và quay về mức thực thi khác. Trong quá trình đó, JVM tái dựng trạng thái Java cần thiết, gồm local variables và logical frames, để tiếp tục chương trình đúng ngữ nghĩa.

Đây là lý do stack trace Java có thể hiển thị method đã được inline, dù không có frame máy riêng tại thời điểm lấy mẫu. Công cụ profiler có thể cần thông tin debug/deoptimization để ánh xạ mã máy về method Java.

### 9.3 Escape analysis và object allocation

JIT có thể phân tích object có thoát khỏi phạm vi method hay không. Nếu object không thoát và các điều kiện tối ưu phù hợp, JVM có thể loại bỏ cấp phát hoặc thay object bằng các giá trị scalar. Điều này giảm áp lực heap và GC, nhưng không nên được xem như bảo đảm rằng object sẽ nằm trên JVM stack.

## 10. Virtual thread và stack trong JDK hiện đại

Từ Java 21, virtual thread cung cấp cách tạo nhiều tác vụ đồng thời với chi phí thấp hơn platform thread trong nhiều workload. Virtual thread vẫn có trạng thái thực thi và stack logic riêng, nhưng không gắn cố định với một OS thread trong toàn bộ vòng đời.

Trong triển khai virtual thread của JDK hiện đại, stack được lưu theo các stack chunk trên heap. Khi virtual thread chạy, nó được mount lên một carrier platform thread; khi gặp một số thao tác blocking có thể unmount để carrier chạy tác vụ khác. Vì vậy, không nên giả định mỗi virtual thread chiếm một native stack cố định như platform thread.

```mermaid
flowchart TD
    V1[Virtual thread A - stack chunks] --> C1[Carrier thread 1 khi mounted]
    V2[Virtual thread B - stack chunks] --> C1
    V3[Virtual thread C - stack chunks] --> C2[Carrier thread 2 khi mounted]
    C1 --> OS1[OS thread 1]
    C2 --> OS2[OS thread 2]
```

Nhiều virtual thread có thể lần lượt dùng một số carrier thread giới hạn. Stack của virtual thread vẫn có thể tăng theo call depth và có thể gặp `StackOverflowError`; khác biệt nằm ở cách lưu trữ và lập lịch, không phải việc bỏ khái niệm frame.

## 11. Quan sát JVM stack và frame khi ứng dụng chạy

### 11.1 Thread dump

Thread dump cho biết các thread tại thời điểm chụp, trạng thái và stack trace của chúng. Trên HotSpot, có thể dùng:

```bash
jcmd <pid> Thread.print
```

Hoặc:

```bash
jstack -l <pid>
```

Khi đọc thread dump:

- Đọc tên thread và trạng thái như `RUNNABLE`, `WAITING`, `TIMED_WAITING`, `BLOCKED`.
- Theo dõi stack trace từ method đang chạy về các caller.
- Tìm recursion lặp lại cùng method hoặc chuỗi lời gọi bất thường.
- Kiểm tra monitor đang chờ/đang giữ nếu nghi ngờ deadlock.
- So sánh nhiều thread dump theo thời gian để biết thread có tiến triển hay đứng yên.

### 11.2 Lấy stack trace từ code

Có thể lấy snapshot stack trace của thread hiện tại:

```java
for (StackTraceElement frame : Thread.currentThread().getStackTrace()) {
    System.out.println(frame);
}
```

Hoặc dùng `StackWalker` khi cần duyệt stack theo API hiện đại:

```java
StackWalker.getInstance().forEach(System.out::println);
```

Đây là snapshot tại thời điểm gọi. Frame có thể thay đổi ngay sau đó khi thread tiếp tục thực thi.

### 11.3 Đọc local variable và bytecode

Thread dump thường hiển thị class, method, file và line number, nhưng không nhất thiết hiển thị mọi local variable. Muốn xem local variable table và bytecode:

```bash
javap -c -l -v -p com.acme.Checkout
```

- `-c` in bytecode.
- `-l` in line number và local variable table nếu có.
- `-v` in `max_stack`, `max_locals`, constant pool và StackMapTable.
- `-p` hiển thị cả thành viên private.

### 11.4 Java Flight Recorder

JFR ghi nhận sự kiện runtime theo thời gian, ví dụ thread park, monitor contention, CPU sample, allocation và GC. JFR giúp liên hệ một stack trace với thời điểm CPU tăng, lock contention hoặc allocation spike. Nó bổ sung cho thread dump: thread dump là snapshot, còn JFR là chuỗi sự kiện/sampling trong một khoảng thời gian.

## 12. Các tình huống thực tế

| Hiện tượng | Cơ chế liên quan | Hướng điều tra |
|---|---|---|
| `StackOverflowError` | Stack depth vượt giới hạn. | Đọc stack trace, tìm recursion hoặc call chain quá sâu; kiểm tra `-Xss` sau khi hiểu nguyên nhân. |
| Nhiều thread `WAITING` | Frame đang chờ queue, condition, future hoặc monitor. | Xem stack trace và chủ thể cần phát tín hiệu/hoàn tất tác vụ. |
| Thread `BLOCKED` lâu | Đang chờ monitor do thread khác sở hữu. | Xem monitor owner, thread dump và JFR monitor contention. |
| Heap tăng dù method đã kết thúc | Object được giữ bởi reference sống lâu hơn frame. | Dùng heap dump để tìm GC root và reference chain. |
| Nhiều thread không tạo được | Giới hạn native stack hoặc tài nguyên OS. | Kiểm tra số thread, `-Xss`, native memory và giới hạn tiến trình/container. |
| Stack trace thiếu method nhỏ | JIT có thể inline hoặc tối ưu method. | Đối chiếu JFR/profiler và thông tin debug; xem logical frame được tái dựng. |
| Hai thread cùng sửa object | Reference chung trỏ đến heap object. | Kiểm tra Java Memory Model, synchronization và cấu trúc concurrent. |

### Ví dụ: frame kết thúc nhưng object vẫn sống

```java
class Registry {
    static final List<Object> CACHE = new ArrayList<>();

    static void createAndKeep() {
        Object value = new byte[10_000_000];
        CACHE.add(value);
    }
}
```

Sau khi `createAndKeep()` kết thúc, frame bị loại khỏi stack và local variable `value` không còn trong frame. Tuy nhiên, `CACHE` là static field vẫn giữ reference đến object, nên object vẫn reachable và GC không thể thu hồi nó. Đây là ví dụ cho thấy thời gian sống của object không nhất thiết bằng thời gian sống của frame đã tạo ra nó.

## 13. Những điểm cần ghi nhớ

- Mỗi thread có JVM stack riêng; mỗi lần gọi method Java tạo một frame logic trên stack đó.
- Frame tồn tại từ lúc method được gọi đến khi method return hoặc kết thúc bất thường.
- Frame gồm local variable array, operand stack và tham chiếu đến runtime constant pool của lớp định nghĩa method.
- Instance method thường có `this` ở slot 0; static method không có `this`. `long` và `double` chiếm hai slot trong mô hình local variable array.
- Operand stack là vùng làm việc của bytecode; `max_stack`, `max_locals` và StackMapTable hỗ trợ kiểm tra method.
- Return loại bỏ frame hiện tại và chuyển kết quả cho caller. Exception không được xử lý làm JVM unwind frame để tìm handler ở caller.
- Reference trong frame không có nghĩa object nằm trên stack. Object thường được quản lý trên heap và có thể sống lâu hơn frame.
- Stack riêng không ngăn hai thread truy cập cùng heap object; cần đồng bộ theo Java Memory Model.
- Đệ quy sâu có thể gây `StackOverflowError`; `-Xss` ảnh hưởng stack của platform thread và cần được điều chỉnh dựa trên bằng chứng.
- JIT có thể inline method và tối ưu frame vật lý; JVM vẫn bảo toàn ngữ nghĩa và có thể tái dựng logical frame khi deoptimization.
- Virtual thread từ Java 21 có stack riêng theo mô hình Java nhưng stack chunks được quản lý trên heap và virtual thread không gắn cố định với một OS thread.
- Thread dump, `StackWalker`, `javap` và JFR là các công cụ bổ sung để quan sát frame, bytecode và hoạt động thread.

Khi điều tra một vấn đề liên quan đến stack, hãy lần theo vòng đời của từng lần gọi: frame nào đang hoạt động, biến nào chỉ tồn tại trong frame, reference nào trỏ đến heap, và method kết thúc bằng return hay exception. Cách nhìn này giúp phân biệt stack overflow, object retention, lock contention và các vấn đề đồng thời thay vì gom tất cả thành một lỗi bộ nhớ chung.
