# Bytecode cho synchronized, ngoại lệ và khối finally

Các cấu trúc `synchronized`, `try/catch` và `try/finally` trong Java có cú pháp ở cấp ngôn ngữ, nhưng JVM thực thi chúng thông qua metadata và bytecode trong class file. Khi đọc kết quả `javap`, ta cần nhận ra ba cơ chế chính: cờ phương thức `ACC_SYNCHRONIZED`, các lệnh `monitorenter`/`monitorexit` để quản lý monitor của khối đồng bộ, và exception table để định tuyến ngoại lệ đến handler.

Compiler thường sinh thêm các nhánh và handler để bảo đảm monitor được nhả và mã `finally` được thực thi trên các đường thoát hợp lệ. Hiểu cách biểu diễn này giúp phân tích deadlock, lỗi đồng bộ, luồng ngoại lệ và hành vi cleanup khi một phương thức trả về hoặc ném exception.

## 1. Nhìn từ mã Java xuống class file

Hãy bắt đầu với một phương thức đơn giản:

```java
public final class Counter {
    private int value;

    public synchronized int increment() {
        return ++value;
    }

    public int read() {
        synchronized (this) {
            return value;
        }
    }
}
```

Hai phương thức đều dùng monitor gắn với đối tượng hiện tại, nhưng cách biểu diễn trong class file khác nhau:

- `increment()` là synchronized method. Cờ `ACC_SYNCHRONIZED` được đặt trong access flags của method. Thân phương thức không nhất thiết có opcode `monitorenter` hoặc `monitorexit`.
- `read()` chứa synchronized block. Compiler sinh các lệnh `monitorenter` và `monitorexit`, cùng exception handler để bảo đảm monitor được nhả nếu phần thân block kết thúc bất thường.

Đây là phân biệt quan trọng khi xem bytecode: tìm từ khóa `synchronized` trong mã nguồn không có nghĩa luôn nhìn thấy `monitorenter` trong phần `Code` của method.

## 2. Monitor và synchronized method

### 2.1 Monitor là gì?

Mỗi đối tượng Java có thể được dùng làm monitor để phối hợp quyền truy cập giữa các thread. Khi một thread vào vùng đồng bộ trên monitor, nó phải sở hữu monitor đó. Nếu thread khác đang sở hữu cùng monitor, thread mới phải chờ cho đến khi monitor được nhả.

Monitor có tính **reentrant**: thread đang sở hữu monitor có thể vào lại một vùng đồng bộ khác dùng cùng monitor. JVM theo dõi số lần vào tương ứng; monitor chỉ được nhả hoàn toàn khi thread đã thoát đủ số mức đồng bộ.

```java
public synchronized void outer() {
    inner();
}

public synchronized void inner() {
    // Cùng thread có thể vào lại monitor của this.
}
```

Với ví dụ trên, `outer()` và `inner()` đều khóa trên cùng đối tượng `this`. Lời gọi `inner()` không làm thread tự deadlock vì monitor hỗ trợ reentrancy.

### 2.2 Instance synchronized method

Một instance method được khai báo `synchronized` khóa monitor của instance nhận lời gọi, tức `this`:

```java
public synchronized void add(int amount) {
    value += amount;
}
```

Về mặt hành vi, có thể hình dung JVM thực hiện như sau:

1. Trước khi thân method chạy, JVM lấy monitor của đối tượng nhận lời gọi.
2. Nếu monitor do thread khác sở hữu, thread hiện tại chờ.
3. Khi lấy được monitor, thân method được thực thi.
4. Khi method kết thúc bình thường hoặc kết thúc bằng exception, JVM nhả monitor.

Đây là hành vi do JVM bảo đảm cho synchronized method. Compiler không cần chèn cặp `monitorenter`/`monitorexit` vào thân method để biểu diễn việc khóa này.

### 2.3 Static synchronized method

Với static method, không có instance `this`. Monitor được khóa là đối tượng `Class` đại diện cho lớp khai báo method:

```java
public static synchronized void reload() {
    // Khóa Counter.class.
}
```

Ở cấp Java, có thể hình dung monitor là `Counter.class`. Một static synchronized method và một instance synchronized method không tự động loại trừ lẫn nhau, vì chúng khóa trên hai đối tượng khác nhau: class mirror và instance.

Hai instance khác nhau cũng có monitor khác nhau. Vì vậy, gọi `a.add(1)` và `b.add(1)` trên hai instance `a`, `b` không được đồng bộ với nhau chỉ vì method cùng khai báo `synchronized`.

### 2.4 Nhận diện `ACC_SYNCHRONIZED`

Biên dịch lớp và xem thông tin method:

```bash
javac -g Counter.java
javap -c -v -p Counter
```

Trong output `javap -v`, method `increment` có thể được hiển thị với access flags tương tự:

```text
public synchronized int increment();
  descriptor: ()I
  flags: (0x0021) ACC_PUBLIC, ACC_SYNCHRONIZED
```

Giá trị bit `ACC_SYNCHRONIZED` là `0x0020` trong access flags của method. Khi đọc class file, hãy xem phần flags của method chứ đừng chỉ tìm opcode trong phần `Code`.

## 3. Synchronized block: `monitorenter` và `monitorexit`

### 3.1 Khác với synchronized method

Synchronized block cho phép chọn chính xác đối tượng cần khóa và giới hạn đoạn code được bảo vệ:

```java
public int read() {
    synchronized (this) {
        return value;
    }
}
```

Khác với synchronized method, synchronized block thường được compiler biểu diễn bằng bytecode:

- `monitorenter`: yêu cầu lấy monitor của đối tượng trên operand stack.
- `monitorexit`: nhả một mức sở hữu monitor của đối tượng trên operand stack.

Biểu thức khóa được đánh giá một lần và tham chiếu đến monitor thường được giữ trong local variable để compiler có thể dùng lại khi thoát block, kể cả trên đường xử lý exception.

### 3.2 Bytecode minh họa

Với mã:

```java
static void update(Object lock) {
    synchronized (lock) {
        doWork();
    }
}
```

Bytecode do `javac` tạo có cấu trúc khái quát như sau (chỉ số offset và local variable có thể khác theo phiên bản compiler):

```text
aload_0             // Đưa lock lên operand stack
dup                 // Giữ một bản để lưu tham chiếu
astore_1            // Lưu monitor vào local variable
monitorenter        // Lấy monitor

invokestatic doWork // Thực thi phần thân block

aload_1
monitorexit         // Nhả monitor khi kết thúc bình thường
goto end

handler:
astore_2            // Lưu exception được ném ra
aload_1
monitorexit         // Nhả monitor trên đường kết thúc bất thường
aload_2
athrow              // Ném lại exception ban đầu

end:
return
```

Điểm đáng chú ý là có hai đường đi đến `monitorexit`: một đường bình thường và một đường handler. Nếu chỉ nhả monitor ở cuối thân block, exception có thể khiến thread thoát khỏi block mà không nhả khóa, làm các thread khác chờ mãi. Handler được compiler sinh ra để xử lý đường thoát bất thường.

### 3.3 Exception table hỗ trợ nhả monitor

Trong class file, `Code` attribute của method có thể chứa exception table. Với synchronized block ở trên, `javap -c -v` có thể hiển thị cấu trúc rút gọn tương tự:

```text
Exception table:
   from    to  target type
       4     9    12   any
```

Các offset trong ví dụ chỉ minh họa. Một entry của exception table có bốn trường:

| Trường | Ý nghĩa |
|---|---|
| `start_pc` | Offset bắt đầu vùng được bảo vệ, tính bao gồm. |
| `end_pc` | Offset kết thúc vùng được bảo vệ, không bao gồm. |
| `handler_pc` | Offset lệnh đầu tiên của exception handler. |
| `catch_type` | Chỉ số constant pool của kiểu exception được bắt; giá trị `0` biểu thị handler bắt mọi kiểu exception. |

Trong output `javap`, handler có `catch_type = 0` thường được hiển thị là `any`. Với synchronized block, handler kiểu này cho phép compiler bắt exception phát sinh trong vùng bảo vệ, nhả monitor rồi ném lại exception.

`monitorexit` phải áp dụng lên monitor mà thread hiện tại đang sở hữu. Nếu bytecode cố nhả một monitor không thuộc quyền sở hữu của thread, JVM có thể ném `IllegalMonitorStateException`. Java compiler và verifier phối hợp để bytecode hợp lệ tuân theo cấu trúc đồng bộ cần thiết.

### 3.4 Exception thoát khỏi synchronized block

```java
Object lock = new Object();

try {
    synchronized (lock) {
        throw new IllegalStateException("failed");
    }
} catch (IllegalStateException e) {
    // Đến đây monitor của lock đã được nhả.
}
```

Exception được ném trong thân block đi qua handler do compiler sinh ra. Handler thực hiện `monitorexit`, sau đó `athrow` ném lại exception. Vì thế, `catch` nằm bên ngoài synchronized block chạy sau khi monitor đã được nhả.

Nếu `catch` được đặt bên trong synchronized block, monitor vẫn được giữ trong lúc phần `catch` đó chạy; monitor chỉ được nhả khi luồng điều khiển rời khỏi block.

## 4. Ngoại lệ trong bytecode

### 4.1 Ngoại lệ tường minh và ngoại lệ do JVM phát sinh

Java có thể ném exception bằng `throw`, nhưng nhiều lệnh bytecode cũng có thể phát sinh exception trong lúc thực thi. Ví dụ:

| Tình huống | Ví dụ lệnh hoặc thao tác | Exception thường gặp |
|---|---|---|
| Ném trực tiếp | `athrow` | Đối tượng exception được ném bởi chương trình. |
| Gọi phương thức trên tham chiếu null | `invokevirtual`, `invokeinterface` | `NullPointerException`. |
| Chia số nguyên cho 0 | `idiv`, `irem` | `ArithmeticException`. |
| Truy cập mảng ngoài phạm vi | `iaload`, `aastore` và các lệnh mảng liên quan | `ArrayIndexOutOfBoundsException`. |
| Ép kiểu tham chiếu không hợp lệ | `checkcast` | `ClassCastException`. |
| Tạo instance từ lớp không hợp lệ hoặc không thể khởi tạo | `new` và chuỗi khởi tạo liên quan | Có thể phát sinh các lỗi liên kết hoặc khởi tạo. |

Một số lỗi như `NullPointerException` được JVM phát sinh khi thực hiện lệnh; một exception khác có thể được tạo và ném từ mã Java. Khi đi qua exception table, cả hai đều được xử lý theo cơ chế exception của JVM.

### 4.2 `athrow` và luồng điều khiển ngoại lệ

Ví dụ:

```java
static void validate(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
}
```

Trong bytecode, compiler tạo đối tượng exception, đưa reference lên operand stack rồi dùng `athrow` để ném:

```text
new           java/lang/IllegalArgumentException
dup
ldc           "age must be non-negative"
invokespecial IllegalArgumentException.<init>
athrow
```

Khi `athrow` chạy, JVM tìm exception handler phù hợp trong method hiện tại dựa trên vị trí lệnh và kiểu exception. Nếu không có handler phù hợp, frame hiện tại bị unwind và JVM tiếp tục tìm handler ở method gọi. Quá trình tiếp tục cho đến khi tìm thấy handler hoặc exception thoát khỏi thread dưới dạng uncaught exception.

### 4.3 Catch handler nhận exception qua operand stack

Khi JVM chuyển điều khiển đến exception handler, operand stack của handler được khởi tạo với reference đến exception đang được ném. Compiler thường lưu reference đó vào local variable bằng `astore`:

```java
try {
    perform();
} catch (IOException e) {
    log(e);
}
```

Bytecode handler có thể bắt đầu tương tự:

```text
astore_1            // Lưu exception reference vào local variable e
aload_1
invokestatic log
```

Exception table có thể có nhiều entry cho một vùng code, ví dụ `catch (FileNotFoundException)` rồi `catch (IOException)`. Thứ tự entry trong bảng là quan trọng: JVM xét các handler theo thứ tự trong exception table và chọn handler phù hợp đầu tiên. Compiler Java cũng kiểm tra quy tắc catch để tránh một catch tổng quát đứng trước catch cụ thể khiến catch phía sau không thể được chọn.

### 4.4 `Code` attribute và StackMapTable

`Code` attribute không chỉ chứa chuỗi opcode. Nó còn có:

- `max_stack`: độ sâu tối đa cần thiết của operand stack.
- `max_locals`: số slot local variable cần thiết.
- `code_length` và mảng bytecode.
- Exception table.
- Các nested attribute, chẳng hạn `LineNumberTable`, `LocalVariableTable` và `StackMapTable`.

`StackMapTable` cung cấp stack map frame phục vụ verifier kiểm tra trạng thái kiểu tại các điểm điều khiển như nhánh và exception handler. Nó giúp JVM xác minh bytecode mà không cần suy luận toàn bộ mọi đường đi từ đầu trong tất cả trường hợp.

## 5. Khối finally được biểu diễn thế nào?

### 5.1 Ngữ nghĩa của finally

`finally` là khối cleanup được Java thực thi khi luồng điều khiển rời khỏi `try` hoặc `catch`, dù rời theo đường bình thường hay do một số dạng hoàn tất bất thường:

- Đi đến cuối khối `try` hoặc `catch`.
- Thực hiện `return`.
- Ném exception.
- Thực hiện `break` hoặc `continue` làm rời khỏi vùng `try`.

Ví dụ:

```java
static int calculate(boolean fail) {
    try {
        if (fail) {
            throw new IllegalStateException("calculation failed");
        }
        return 42;
    } finally {
        audit();
    }
}
```

`audit()` phải chạy trước khi method trả về `42` hoặc trước khi exception tiếp tục được ném ra caller.

### 5.2 Compiler thường sao chép mã finally vào các đường thoát

JVM không có opcode riêng tên là `finally`. Compiler thường biến `finally` thành bytecode thông thường và exception handler tổng quát để xử lý đường ném exception.

Với ví dụ `calculate`, cấu trúc rút gọn có thể hình dung như sau:

```text
try_body:
    ... kiểm tra fail ...
    ... tạo và ném exception nếu fail ...
    bipush 42
    istore result
    invokestatic audit       // finally trên đường return bình thường
    iload result
    ireturn

exception_handler:
    astore exception
    invokestatic audit       // finally trên đường exception
    aload exception
    athrow
```

Bytecode thực tế có thể có nhiều bản sao của phần cleanup cho các đường `return`, `break` hoặc `continue`; compiler cũng có thể tổ chức handler khác nhau. Các offset và số local variable phụ thuộc phiên bản compiler, mức tối ưu và cấu trúc method.

### 5.3 Exception table cho đường finally bất thường

Compiler có thể tạo một exception table entry bao phủ phần thân `try` với `catch_type = 0` (handler kiểu `any`). Handler lưu exception, chạy mã `finally`, rồi dùng `athrow` để ném lại exception ban đầu.

Điều này giải thích vì sao `javap -c -v` có thể hiển thị một handler `any` dù mã nguồn không có `catch (Throwable)`. Handler đó có thể là cấu trúc nội bộ compiler sinh ra để thực hiện `finally`, không phải một catch do lập trình viên viết.

### 5.4 finally có thể thay đổi kết quả return hoặc exception

Nếu `finally` hoàn tất bình thường, kết quả hoặc exception đang chờ được tiếp tục. Nếu chính `finally` thực hiện `return` hoặc ném một exception mới, kết quả hoàn tất trước đó có thể bị thay thế:

```java
static int example() {
    try {
        return 1;
    } finally {
        return 2;
    }
}
```

Phương thức trên trả về `2`. `return` trong `finally` thay thế kết quả `return 1` đang chờ. Tương tự, exception ném từ `finally` có thể che exception đang được ném từ `try`. Đây là lý do nên tránh `return`, `break` hoặc `continue` trong `finally` và tránh để cleanup phát sinh exception không được xử lý.

### 5.5 finally không chạy trong mọi cách process kết thúc

`finally` là cơ chế điều khiển luồng của Java, không phải hook của hệ điều hành. JVM không thể bảo đảm nó chạy khi:

- Chương trình gọi `Runtime.getRuntime().halt(...)`.
- Process bị hệ điều hành kết thúc cưỡng bức, ví dụ `SIGKILL` trên Unix/Linux.
- JVM crash, máy mất điện hoặc môi trường thực thi bị dừng đột ngột.

`System.exit(...)` khởi động quá trình shutdown của JVM; nó không làm các frame đang chạy tiếp tục đi qua `finally` như một return thông thường. Shutdown hook có thể chạy trong orderly shutdown, nhưng đó là cơ chế khác với `finally`.

### 5.6 Khác biệt với try-with-resources

Try-with-resources cũng tự động đóng tài nguyên khi rời khỏi khối, nhưng có quy tắc xử lý exception riêng:

```java
try (var input = Files.newInputStream(path)) {
    read(input);
}
```

Compiler sinh bytecode gọi `close()` trên các đường thoát phù hợp. Nếu thân `try` ném exception và `close()` cũng ném exception, exception từ thân `try` tiếp tục là exception chính; exception khi đóng tài nguyên được đính kèm dưới dạng suppressed exception, có thể xem qua `getSuppressed()`. Với `finally` thông thường, exception mới ném ra từ `finally` có thể thay thế exception đang được truyền. Đây là một lý do nên ưu tiên try-with-resources cho tài nguyên triển khai `AutoCloseable`.

## 6. Kết hợp synchronized, exception và finally

Một synchronized block có thể chứa `try/finally`, và compiler phải bảo đảm cả monitor lẫn cleanup được xử lý trên các đường thoát thích hợp.

```java
static void update(Object lock) {
    synchronized (lock) {
        try {
            updateState();
        } finally {
            recordAttempt();
        }
    }
}
```

Về mặt ngữ nghĩa:

1. Thread lấy monitor của `lock` trước khi vào thân synchronized block.
2. `updateState()` chạy.
3. `recordAttempt()` chạy khi `try` kết thúc bình thường hoặc bất thường.
4. Khi luồng điều khiển rời khỏi synchronized block, monitor được nhả.
5. Nếu exception còn đang được truyền, nó tiếp tục đến handler bên ngoài sau khi monitor được nhả.

Compiler có thể lồng các exception handler hoặc tạo các nhánh cleanup để bảo đảm `finally` bên trong chạy trước `monitorexit` của synchronized block. Không nên dựa vào một chuỗi opcode cố định; hãy xem exception table và bytecode thực tế được sinh bởi compiler đang dùng.

Nếu `recordAttempt()` ném exception, exception đó có thể thay thế exception đang được truyền từ `updateState()`. Dù vậy, cơ chế cleanup monitor của synchronized block vẫn phải xử lý việc rời block và nhả monitor.

Một synchronized method có `finally` cũng tuân theo ngữ nghĩa tương tự, nhưng việc nhả monitor của method do JVM quản lý thông qua `ACC_SYNCHRONIZED`; compiler không cần phát ra `monitorexit` cho monitor ngầm định của method.

## 7. Cách đọc bytecode bằng javap

### 7.1 Biên dịch và xem thông tin đầy đủ

Tạo một file Java chứa method synchronized, block synchronized, `try/catch` và `finally`, sau đó chạy:

```bash
javac -g Example.java
javap -c -v -p Example
```

Các tùy chọn hữu ích:

| Tùy chọn | Tác dụng |
|---|---|
| `-c` | In bytecode của từng method. |
| `-v` | In thông tin chi tiết như constant pool, flags, exception table, StackMapTable và attributes. |
| `-p` | Hiển thị cả thành viên private. |
| `-l` | Hiển thị line number và local variable table nếu class file có thông tin tương ứng. |

### 7.2 Checklist khi đọc output

Với synchronized method:

- Tìm tên method và `flags`.
- Xác nhận có `ACC_SYNCHRONIZED`.
- Xác định method là instance hay static để biết monitor là `this` hay class mirror.
- Không kết luận method không synchronized chỉ vì phần `Code` không có `monitorenter`.

Với synchronized block:

- Tìm `monitorenter` và các lệnh `monitorexit`.
- Kiểm tra local variable giữ reference monitor.
- Tìm exception table entry kiểu `any` để biết đường nhả monitor khi có exception.
- Kiểm tra các nhánh `return`, `goto` hoặc `athrow` có đi qua cleanup hay không.

Với `try/catch/finally`:

- Đọc các entry exception table theo thứ tự.
- So sánh `start_pc`, `end_pc` và `handler_pc` để xác định vùng code được bảo vệ.
- Tìm `astore` ở đầu handler và `athrow` nếu exception được ném lại.
- Tìm các đoạn bytecode cleanup lặp lại trước `ireturn`, `areturn`, `return`, `athrow` hoặc nhánh thoát.
- Đọc `StackMapTable` khi cần hiểu verifier kiểm tra trạng thái stack và local variable ở handler ra sao.

### 7.3 Đừng nhầm bytecode compiler với mã máy JIT

`javap` đọc cấu trúc class file và bytecode được lưu trong `.class`. Nó không hiển thị mã máy JIT hiện đang chạy trong Code Cache. Nếu cần tìm hiểu biên dịch JIT, profile hoặc tối ưu runtime, dùng các công cụ như Java Flight Recorder, log biên dịch của JVM hoặc trình phân tích hiệu năng phù hợp.

## 8. Các lỗi và vấn đề thường gặp

| Dấu hiệu | Cơ chế liên quan | Hướng kiểm tra |
|---|---|---|
| Thread chờ lâu ở vùng `synchronized` | Monitor đang do thread khác sở hữu. | Xem thread dump, monitor đang chờ và stack trace của thread sở hữu khóa. |
| `IllegalMonitorStateException` | Thread cố `monitorexit` hoặc gọi thao tác monitor không thuộc quyền sở hữu. | Kiểm tra code đồng bộ thủ công, bytecode được biến đổi hoặc API monitor cấp thấp. |
| Deadlock giữa nhiều thread | Các thread giữ monitor và chờ monitor khác theo thứ tự vòng. | Dùng thread dump, tìm chu trình chờ khóa và thống nhất thứ tự lấy lock. |
| Exception thoát khỏi block nhưng thread khác vẫn chờ | Có thể cleanup monitor không đúng trong bytecode tùy biến hoặc code native. | Kiểm tra exception table và cặp `monitorenter`/`monitorexit`; với Java source hợp lệ, compiler sinh cleanup tự động. |
| Giá trị return không như dự kiến | `finally` có `return` hoặc ném exception mới. | Xem mọi đường thoát của `finally`; loại bỏ control flow làm thay thế kết quả. |
| Exception gốc bị mất | Exception trong `finally` che exception đang được truyền. | Giữ exception gốc, ghi nhận lỗi cleanup hoặc dùng try-with-resources khi phù hợp. |
| `javap` không hiển thị `monitorenter` cho synchronized method | Method dùng cờ `ACC_SYNCHRONIZED`. | Kiểm tra access flags của method bằng `javap -v`. |

## 9. Những điểm cần ghi nhớ

- Synchronized instance method khóa monitor của `this`; static synchronized method khóa monitor của đối tượng `Class` tương ứng.
- Synchronized method thường được đánh dấu bằng `ACC_SYNCHRONIZED`; việc khóa và nhả monitor do JVM thực hiện khi method bắt đầu và kết thúc.
- Synchronized block thường được biểu diễn bằng `monitorenter` và `monitorexit`. Compiler sinh handler để nhả monitor khi block kết thúc bất thường.
- Exception table xác định vùng bytecode được bảo vệ, vị trí handler và kiểu exception được bắt. `catch_type = 0` là handler tổng quát, thường hiện thành `any` trong `javap`.
- `athrow` ném exception; JVM tìm handler phù hợp rồi unwind stack frame nếu không tìm được handler trong method hiện tại.
- JVM không có opcode riêng cho `finally`. Compiler thường tạo bytecode cleanup trên các đường thoát bình thường và handler tổng quát cho đường exception.
- `finally` có thể thay thế giá trị return hoặc exception đang chờ nếu chính nó return hoặc ném exception mới.
- `finally` và shutdown hook là hai cơ chế khác nhau; không cơ chế nào bảo đảm chạy khi process bị kết thúc cưỡng bức.
- Dùng `javap -c -v -p` để đọc opcode, access flags, exception table và StackMapTable của class file thực tế.

Khi phân tích một lỗi đồng bộ hoặc ngoại lệ, hãy lần theo từng đường điều khiển trong bytecode: monitor được lấy ở đâu, được nhả ở đâu, exception handler bảo vệ vùng nào và cleanup chạy trước hay sau khi exception tiếp tục được truyền. Đó là cách nối cú pháp Java với hành vi thực tế mà JVM thực thi.
