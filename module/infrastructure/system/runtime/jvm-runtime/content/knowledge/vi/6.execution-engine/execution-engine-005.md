# Hoàn tất bình thường và hoàn tất đột ngột do ngoại lệ

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt một method hoàn tất bình thường bằng lệnh trả về với việc method kết thúc đột ngột do ngoại lệ.
- Giải thích vai trò của các bytecode `ireturn`, `areturn`, `return` và `athrow`.
- Đọc exception table trong class file và mô tả cách JVM tìm exception handler.
- Theo dõi quá trình lan truyền ngoại lệ qua các stack frame cho đến khi tìm được `catch` phù hợp hoặc thread kết thúc.
- Giải thích hành vi của `finally`, try-with-resources và `synchronized` khi có ngoại lệ.
- Dùng `javap`, stack trace, thread dump và Java Flight Recorder để điều tra lỗi trong quá trình thực thi.

## 1. Một method có thể kết thúc theo những cách nào?

Khi JVM thực thi một method, luồng điều khiển cuối cùng phải rời khỏi method đó. Có hai kết quả quan trọng nhìn từ phía caller:

- **Hoàn tất bình thường (normal completion):** method thực hiện xong và trả quyền điều khiển về nơi gọi. Method có thể trả về một giá trị hoặc không trả về giá trị (`void`).
- **Hoàn tất đột ngột do ngoại lệ (abrupt completion):** trong quá trình thực thi, một ngoại lệ được ném ra. Nếu method hiện tại không xử lý được ngoại lệ, JVM tháo dỡ frame của method và tiếp tục tìm handler ở caller.

Ví dụ đơn giản:

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

Nếu `denominator` khác 0, method trả về kết quả và hoàn tất bình thường. Nếu `denominator` bằng 0, phép chia số nguyên ném `ArithmeticException`; method không đi đến lệnh `return` theo luồng bình thường. Ngoại lệ được chuyển đến nơi gọi để JVM tìm handler phù hợp.

```mermaid
flowchart TD
    A[Bat dau thuc thi method] --> B[Thuc hien cac instruction]
    B --> C{Method co tra ve binh thuong?}
    C -->|Co| D[return instruction]
    D --> E[Ket thuc frame va tra ket qua cho caller]
    C -->|Khong, co exception| F[athrow hoac exception phat sinh]
    F --> G{Co handler phu hop trong method?}
    G -->|Co| H[Chuyen den exception handler]
    H --> B
    G -->|Khong| I[Pop frame va truyen exception len caller]
    I --> J{Tim duoc handler o frame caller?}
    J -->|Co| H
    J -->|Khong| K[Exception khong duoc bat trong thread]
```

Sơ đồ tập trung vào cách một method kết thúc. Một exception có thể được bắt ngay trong method phát sinh, ở một method phía trên trong call stack, hoặc không được bắt trong thread đó.

### 1.1. Phân biệt thuật ngữ ở mức Java và mức JVM

Trong Java Language Specification (JLS), một câu lệnh `return` được mô tả là kết thúc đột ngột với lý do `return`, vì luồng điều khiển rời khỏi phần thân hiện tại thay vì đi tiếp câu lệnh sau nó. Tuy nhiên, nhìn từ phía caller, method kết thúc bằng `return` vẫn là **hoàn tất bình thường**: caller nhận kết quả và tiếp tục thực thi.

Trong bài này, “hoàn tất bình thường” và “hoàn tất đột ngột do ngoại lệ” được dùng theo kết quả của method invocation đối với caller. Cách phân biệt này giúp hiểu đúng bytecode trả về và cơ chế lan truyền exception.

## 2. Hoàn tất bình thường: trả về từ method

### 2.1. Các instruction trả về

Bytecode có những instruction trả về khác nhau tùy kiểu kết quả:

| Instruction | Kiểu kết quả | Ý nghĩa |
|---|---|---|
| `ireturn` | `int`, `boolean`, `byte`, `short`, `char` | Lấy giá trị kiểu int-like trên operand stack và trả về |
| `lreturn` | `long` | Trả về giá trị long |
| `freturn` | `float` | Trả về giá trị float |
| `dreturn` | `double` | Trả về giá trị double |
| `areturn` | Reference | Trả về tham chiếu đến object hoặc array |
| `return` | `void` | Kết thúc method không có giá trị trả về |

Ví dụ:

```java
static int sum(int a, int b) {
    return a + b;
}

static String greeting(String name) {
    return "Hello, " + name;
}

static void logDone() {
    System.out.println("done");
}
```

Compiler có thể phát sinh `ireturn` cho `sum`, `areturn` cho `greeting` và `return` cho `logDone`. Bytecode thực tế còn chứa các instruction tính toán, gọi method hoặc xử lý chuỗi trước lệnh trả về.

### 2.2. Điều gì xảy ra khi method trả về?

Khi một instruction return được thực thi:

1. JVM lấy giá trị trả về từ operand stack nếu method có kiểu trả về khác `void`.
2. Frame của method hiện tại kết thúc và được loại khỏi JVM stack của thread.
3. Luồng điều khiển trở lại caller tại vị trí sau instruction gọi method.
4. Giá trị trả về được đặt vào trạng thái thực thi của caller theo quy tắc operand stack.

Ví dụ:

```java
static int doubleValue(int value) {
    return value * 2;
}

static void printResult() {
    int result = doubleValue(21);
    System.out.println(result);
}
```

Khi `doubleValue()` trả về `42`, frame của method này kết thúc. Thread tiếp tục trong `printResult()` và nhận giá trị để lưu vào biến `result`.

Mỗi thread có JVM stack riêng. Việc một frame kết thúc chỉ tác động đến stack của thread đang thực thi method đó; frame của các thread khác không bị thay đổi.

### 2.3. Return không đồng nghĩa với kết thúc thread

Một method trả về chỉ kết thúc lần gọi method đó. Thread tiếp tục chạy phần code của caller. Chỉ khi luồng thực thi của thread kết thúc, chẳng hạn `run()` của thread hoàn tất và không còn công việc nào thuộc luồng đó, thread mới kết thúc.

Ví dụ:

```java
static void task() {
    calculate();
    writeResult();
}
```

Khi `calculate()` trả về, thread vẫn tiếp tục gọi `writeResult()`. Không nên nhầm việc một method kết thúc với việc thread kết thúc hoặc JVM dừng.

## 3. Hoàn tất đột ngột do ngoại lệ

### 3.1. Ngoại lệ được tạo ra như thế nào?

Một exception có thể được ném tường minh bằng `throw` hoặc được JVM phát sinh khi một thao tác không hợp lệ.

```java
static void validate(int age) {
    if (age < 0) {
        throw new IllegalArgumentException("age must be non-negative");
    }
}
```

Một số exception thường phát sinh trong runtime:

| Tình huống | Exception thường gặp |
|---|---|
| Gọi method instance qua tham chiếu `null` | `NullPointerException` |
| Chia số nguyên cho 0 | `ArithmeticException` |
| Truy cập array ngoài phạm vi | `ArrayIndexOutOfBoundsException` |
| Ép kiểu reference không hợp lệ | `ClassCastException` |
| Dùng sai trạng thái của một API | Có thể gặp `IllegalStateException` hoặc exception đặc thù của API |
| Hết bộ nhớ heap hoặc tài nguyên cấp phát cần thiết | `OutOfMemoryError` |
| Đệ quy hoặc call stack vượt giới hạn | `StackOverflowError` |

Exception và Error đều thuộc cây kế thừa `Throwable`. Java thường chia chúng thành:

- `Exception`: các điều kiện mà ứng dụng có thể muốn xử lý. `RuntimeException` là nhóm unchecked exception; các exception khác thường là checked exception.
- `Error`: các vấn đề nghiêm trọng liên quan đến JVM hoặc môi trường thực thi, ví dụ `OutOfMemoryError` và `StackOverflowError`.

JVM xử lý việc ném và bắt các đối tượng `Throwable` theo cơ chế exception chung. Sự phân biệt checked/unchecked chủ yếu là quy tắc của ngôn ngữ và compiler: checked exception phải được khai báo hoặc bắt theo quy tắc Java. JVM không từ chối một `athrow` chỉ vì loại exception đó không nằm trong `throws` của method. Attribute `Exceptions` trong class file là metadata mô tả khai báo, không phải bộ lọc runtime ngăn exception khác lan truyền.

### 3.2. `throw` trong Java và `athrow` trong bytecode

Compiler thường chuyển câu lệnh `throw expression;` thành instruction `athrow` sau khi đánh giá biểu thức và đặt tham chiếu `Throwable` lên operand stack.

Ví dụ:

```java
static void fail() {
    throw new IllegalStateException("invalid state");
}
```

Về mặt khái niệm, bytecode thực hiện các bước:

1. Tạo exception object.
2. Đưa tham chiếu object lên operand stack.
3. Thực thi `athrow`.
4. JVM bắt đầu tìm exception handler phù hợp.

Nếu tham chiếu được đưa vào `athrow` là `null`, JVM ném `NullPointerException`. `athrow` không trả về như một method call thông thường; nếu có handler, luồng điều khiển chuyển đến handler, còn nếu không có, exception tiếp tục lan truyền ra caller.

## 4. Exception table: JVM tìm handler như thế nào?

### 4.1. Exception table trong `Code` attribute

Mỗi method có bytecode thường có một `Code` attribute. Bên trong `Code`, exception table mô tả những vùng instruction được bảo vệ và vị trí handler tương ứng.

Mỗi entry có dạng khái quát:

```text
exception_table_entry {
    u2 start_pc;
    u2 end_pc;
    u2 handler_pc;
    u2 catch_type;
}
```

| Trường | Ý nghĩa |
|---|---|
| `start_pc` | Offset instruction đầu tiên thuộc vùng được bảo vệ |
| `end_pc` | Offset kết thúc vùng được bảo vệ; không bao gồm instruction tại offset này |
| `handler_pc` | Offset instruction đầu tiên của exception handler |
| `catch_type` | Chỉ mục constant pool đến class exception cần bắt; giá trị 0 biểu thị handler bắt mọi loại exception |

Vùng được bảo vệ là khoảng `[start_pc, end_pc)`. Nếu exception phát sinh khi PC nằm trong vùng đó, JVM xét entry để tìm handler có `catch_type` phù hợp. Thứ tự các entry có ý nghĩa: JVM chọn handler phù hợp đầu tiên theo thứ tự exception table.

`catch_type = 0` thường xuất hiện trong các handler phục vụ `finally` hoặc cleanup, nơi compiler cần chạy mã dọn dẹp cho mọi exception trước khi tiếp tục ném exception ra ngoài.

### 4.2. Quy trình tìm handler trong một frame

Khi exception được ném ra trong method, JVM thực hiện việc tìm handler theo nguyên tắc:

1. Xác định vị trí instruction gây exception trong method hiện tại.
2. Duyệt exception table của method theo thứ tự, tìm entry có vùng bảo vệ chứa instruction đó.
3. Kiểm tra kiểu exception thực tế có tương thích với `catch_type` hay không. Ví dụ, handler `catch (Exception e)` có thể bắt một object thuộc lớp con như `IllegalArgumentException`.
4. Nếu tìm thấy handler, JVM chuyển luồng điều khiển đến `handler_pc`. Operand stack của frame được làm sạch và tham chiếu đến exception object được đặt lên stack để handler sử dụng.
5. Nếu không có handler phù hợp, frame hiện tại bị tháo khỏi stack và exception được chuyển lên frame của method caller.

Quá trình này tiếp tục cho đến khi tìm thấy handler hoặc không còn frame Java nào trong thread có thể xử lý exception.

```mermaid
flowchart TD
    A[Exception phat sinh trong method M] --> B[Tim exception table cua M]
    B --> C{Co entry bao phu PC va catch type khop?}
    C -->|Co| D[Chuyen den handler trong M]
    D --> E[Handler xu ly exception]
    C -->|Khong| F[Thao frame M khoi stack]
    F --> G[Tim handler trong caller]
    G --> H{Caller co handler phu hop?}
    H -->|Co| I[Chuyen den handler cua caller]
    I --> E
    H -->|Khong| J[Tiep tuc unwind stack]
    J --> G
```

Điều quan trọng là exception không tự động kết thúc toàn bộ JVM. Nó trước hết được xử lý trong thread đang thực thi. Nếu một method bắt được exception, thread có thể tiếp tục chạy phần code còn lại của method đó.

### 4.3. Thứ tự và kiểu của `catch`

Java cho phép bắt exception theo lớp cha hoặc lớp con. Handler bắt lớp con cần được đặt trước handler bắt lớp cha nếu cả hai cùng nằm trong một cấu trúc `try`:

```java
try {
    process();
} catch (NumberFormatException ex) {
    recoverInput();
} catch (IllegalArgumentException ex) {
    reportInvalidArgument();
} catch (RuntimeException ex) {
    reportUnexpectedRuntimeFailure();
}
```

Nếu đặt `catch (RuntimeException)` trước `catch (NumberFormatException)`, handler phía sau sẽ không thể được dùng cho kiểu con đó và compiler báo lỗi unreachable catch. Đây là kiểm tra ở mức ngôn ngữ Java; ở mức JVM, handler được mô tả bằng các entry trong exception table.

Multi-catch cũng được compiler biểu diễn bằng metadata handler phù hợp:

```java
try {
    loadConfiguration();
} catch (IOException | SecurityException ex) {
    useFallbackConfiguration();
}
```

Trong handler, exception object thường được lưu vào biến `ex`. Các biến cục bộ khác và trạng thái heap vẫn tuân theo quy tắc thông thường; việc nhảy đến handler không khôi phục toàn bộ trạng thái chương trình về trước lúc exception phát sinh.

## 5. Stack unwinding: ngoại lệ lan truyền qua các method

### 5.1. Ví dụ qua nhiều frame

```java
static void readFile() throws IOException {
    throw new IOException("cannot read input");
}

static void loadData() throws IOException {
    readFile();
}

static void handleRequest() {
    try {
        loadData();
    } catch (IOException ex) {
        System.err.println("Request failed: " + ex.getMessage());
    }
}
```

Giả sử thread đang chạy `handleRequest()`:

1. `handleRequest()` gọi `loadData()`, JVM tạo frame cho `loadData()`.
2. `loadData()` gọi `readFile()`, JVM tạo frame cho `readFile()`.
3. `readFile()` ném `IOException`. JVM tìm handler trong frame `readFile()`; không có handler phù hợp.
4. JVM tháo frame `readFile()` và tìm trong frame `loadData()`; method này cũng không bắt exception.
5. JVM tháo frame `loadData()` và tìm trong frame `handleRequest()`.
6. Handler `catch (IOException)` khớp, nên JVM chuyển đến handler. Frame `handleRequest()` vẫn hoạt động và thread có thể tiếp tục sau cấu trúc `try-catch`.

Việc loại bỏ lần lượt các frame khi exception lan truyền được gọi là **stack unwinding**. Frame bị tháo không tiếp tục thực thi các instruction còn lại sau vị trí ném exception, ngoại trừ những đoạn cleanup như `finally` mà compiler đã tạo để đáp ứng ngữ nghĩa Java.

### 5.2. Stack trace cho biết điều gì?

Stack trace thể hiện chuỗi lời gọi liên quan đến exception. Nó thường giúp xác định nơi exception được tạo hoặc nơi stack trace được ghi nhận, cùng các caller dẫn đến điểm đó.

```text
java.io.IOException: cannot read input
    at com.example.FileService.readFile(FileService.java:18)
    at com.example.DataService.loadData(DataService.java:31)
    at com.example.RequestHandler.handleRequest(RequestHandler.java:52)
```

Các dòng trên minh họa một exception không được xử lý ở hai method bên dưới và được truyền lên caller. Stack trace không phải bản chụp đầy đủ của mọi thread hoặc mọi object. Nó mô tả call stack gắn với exception tại thời điểm stack trace được ghi nhận.

Thông thường, `Throwable` ghi nhận stack trace khi được tạo thông qua cơ chế `fillInStackTrace()`. Nếu cùng một exception object được ném lại, stack trace gốc có thể vẫn giữ nguyên. Muốn đánh dấu lại vị trí ném mới, ứng dụng có thể tạo exception mới với exception cũ làm cause hoặc chủ động cập nhật stack trace khi có lý do rõ ràng.

### 5.3. Exception được bắt rồi ném lại

Một handler có thể ghi log hoặc bổ sung ngữ cảnh rồi ném lại exception:

```java
try {
    repository.save(order);
} catch (SQLException ex) {
    logger.error("Cannot save order {}", order.id(), ex);
    throw new OrderPersistenceException("Save order failed", ex);
}
```

Ở đây, exception mới bọc exception gốc làm `cause`. Stack trace sẽ thể hiện quan hệ nguyên nhân nếu được in đầy đủ. Đây là cách hữu ích để chuyển lỗi ở tầng thấp thành exception có ý nghĩa với tầng nghiệp vụ, đồng thời giữ lại nguyên nhân gốc.

Nếu chỉ ghi log rồi bỏ qua exception, caller có thể tiếp tục như thể thao tác đã thành công. Chỉ nên nuốt exception khi chương trình có chiến lược phục hồi cụ thể và trạng thái sau phục hồi vẫn hợp lệ.

## 6. `finally`: cleanup khi method hoàn tất hoặc ném exception

### 6.1. `finally` chạy trong những trường hợp nào?

`finally` được dùng để thực hiện cleanup sau khối `try` và `catch`. Trong luồng thực thi Java thông thường, nó được chạy khi:

- Khối `try` kết thúc bình thường.
- Một exception được bắt bởi `catch`, sau đó handler kết thúc.
- Một exception không được bắt trong method và đang chuẩn bị lan truyền ra caller.
- Một lệnh `return`, `break` hoặc `continue` rời khỏi vùng `try` hoặc `catch`.

Ví dụ:

```java
static void read() {
    try {
        openResource();
        processData();
    } catch (IOException ex) {
        logFailure(ex);
    } finally {
        releaseResource();
    }
}
```

`releaseResource()` được chạy sau phần `try` hoặc `catch`, kể cả khi `processData()` ném exception được bắt hoặc exception tiếp tục lan truyền.

Java không có một bytecode instruction riêng tên `finally`. Compiler triển khai ngữ nghĩa `finally` bằng các instruction và exception table phù hợp. Tùy cấu trúc code và compiler, phần cleanup có thể được phát sinh ở nhiều đường điều khiển hoặc dùng một handler chung.

### 6.2. Exception trong `finally` có thể thay thế exception đang chờ

Nếu `try` ném exception A, rồi `finally` ném exception B, exception B sẽ là exception thoát ra ngoài; exception A không tự động được giữ lại làm suppressed exception.

```java
static void example() {
    try {
        throw new IllegalStateException("original");
    } finally {
        throw new IllegalArgumentException("cleanup failed");
    }
}
```

Caller quan sát `IllegalArgumentException("cleanup failed")`. Exception ban đầu có thể bị mất khỏi luồng truyền lỗi nếu code không lưu lại nó. Vì vậy, không nên để cleanup thông thường ném exception mới che khuất lỗi chính nếu có thể thiết kế lại.

### 6.3. `return` trong `finally` cũng có thể che exception

```java
static int unsafe() {
    try {
        throw new IllegalStateException("failed");
    } finally {
        return 10;
    }
}
```

Method này trả về `10`; exception trong `try` bị loại bỏ bởi `return` trong `finally`. Tương tự, một `return` trong `finally` có thể ghi đè giá trị mà `try` hoặc `catch` định trả về.

Một ví dụ khác:

```java
static int value() {
    int result = 1;
    try {
        return result;
    } finally {
        result = 2;
    }
}
```

Method trả về `1`, vì giá trị primitive được đánh giá và chuẩn bị cho lệnh return trước khi chạy `finally`. Việc gán `result = 2` không thay đổi giá trị đã chuẩn bị trả về. Quy tắc với reference cũng tương tự về giá trị tham chiếu đã được đánh giá; thay đổi trạng thái của object được tham chiếu vẫn có thể quan sát được.

Trong code ứng dụng, tránh `return`, `break` hoặc `continue` bên trong `finally`. Hãy để `finally` tập trung vào cleanup và để kết quả điều khiển của `try`/`catch` được bảo toàn.

### 6.4. Giới hạn của `finally`

`finally` xử lý các đường kết thúc của luồng thực thi Java bình thường. Nó không phải bảo đảm rằng cleanup luôn chạy nếu tiến trình bị dừng đột ngột, JVM crash, máy mất điện hoặc code gọi `Runtime.halt()`. `System.exit()` cũng không thực hiện stack unwinding để chạy `finally` của các method đang hoạt động.

Với tài nguyên hệ thống, hãy ưu tiên API có vòng đời rõ ràng và try-with-resources thay vì dựa vào finalizer hoặc giả định `finally` sẽ chạy trong mọi tình huống.

## 7. Try-with-resources và suppressed exception

### 7.1. Tự động đóng tài nguyên

Try-with-resources tự động gọi `close()` cho tài nguyên triển khai `AutoCloseable` khi rời khỏi khối `try`, dù khối đó kết thúc bình thường hay do exception.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
}
```

Compiler tạo logic đóng `reader` tương đương với cleanup trong `finally`. Với nhiều resource, chúng được đóng theo thứ tự ngược với thứ tự khởi tạo.

### 7.2. Exception chính và exception bị suppressed

Giả sử phần thân `try` ném exception A và `close()` ném exception B. Exception A tiếp tục là exception chính; B được gắn vào A dưới dạng suppressed exception. Có thể đọc danh sách này bằng `getSuppressed()`.

```java
final class ResourceExample {
    static final class Resource implements AutoCloseable {
        void perform() throws Exception {
            throw new Exception("body failed");
        }

        @Override
        public void close() throws Exception {
            throw new Exception("close failed");
        }
    }

    static void demonstrate() {
        try (Resource resource = new Resource()) {
            resource.perform(); // Ném exception A
        } // close() ném exception B
        catch (Exception ex) {
            System.err.println("Primary: " + ex);
            for (Throwable suppressed : ex.getSuppressed()) {
                System.err.println("Suppressed: " + suppressed);
            }
        }
    }
}
```

Nếu phần thân `try` hoàn tất bình thường nhưng `close()` ném exception, exception từ `close()` có thể trở thành exception được truyền ra ngoài. Nếu nhiều resource đóng và nhiều lần `close()` lỗi, các exception sau có thể được thêm vào danh sách suppressed theo quy tắc try-with-resources.

Đây là khác biệt quan trọng giữa try-with-resources và một khối `finally` tự viết mà exception cleanup có thể ghi đè exception ban đầu.

## 8. Ngoại lệ và đồng bộ hóa

### 8.1. `synchronized` block giải phóng monitor khi có exception

Khi thread vào một khối `synchronized`, nó phải lấy monitor tương ứng. Khi rời khối, monitor được giải phóng dù luồng điều khiển rời khỏi khối bình thường hay do exception.

```java
synchronized (lock) {
    updateSharedState();
    validateState(); // Có thể ném exception
}
```

Nếu `validateState()` ném exception, JVM vẫn phải bảo đảm monitor được giải phóng khi thread rời khối `synchronized`. Compiler thường tạo logic tương đương với handler cleanup để thực hiện `monitorexit` trên cả đường bình thường và đường exception.

Điều này không có nghĩa trạng thái object được tự động rollback. Nếu `updateSharedState()` đã sửa một field rồi `validateState()` thất bại, thay đổi trước đó vẫn có thể còn trên heap. Khóa chỉ điều phối truy cập đồng thời; nó không cung cấp transaction rollback.

### 8.2. Synchronized method

Với synchronized instance method, monitor của `this` được giữ trong suốt method; với synchronized static method, monitor là object `Class` tương ứng. Khi method trả về hoặc kết thúc đột ngột do exception, JVM giải phóng monitor tự động.

Nếu exception được bắt bên trong method và method tiếp tục thực thi, monitor vẫn được giữ cho đến khi method thực sự kết thúc. Việc bắt exception không tự giải phóng monitor sớm.

### 8.3. Lock từ thư viện cần được quản lý tường minh

`ReentrantLock` không tự động được mở khóa chỉ vì một method ném exception. Ứng dụng phải đặt `unlock()` trong `finally`:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Đây là lý do `try-finally` vẫn quan trọng ngay cả khi ngôn ngữ đã tự giải phóng monitor cho `synchronized`.

## 9. Exception không được bắt và vòng đời thread

Nếu exception thoát khỏi method `run()` hoặc task đầu cuối mà không có handler, nó không được truyền sang một thread cha theo kiểu lan truyền call stack thông thường. Mỗi thread có call stack riêng.

Với platform thread, khi exception không được bắt thoát khỏi `run()`, thread kết thúc và JVM gọi uncaught exception handler phù hợp. Ứng dụng có thể cài handler riêng:

```java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    System.err.println("Uncaught in " + thread.getName());
    error.printStackTrace();
});
```

Nếu không có handler tùy chỉnh, hành vi mặc định thường in stack trace ra standard error. Handler không làm thread tiếp tục từ instruction nơi exception xảy ra; thread đã kết thúc luồng thực thi của nó.

Với `ExecutorService`, exception của task thường được lưu trong `Future`. Khi gọi `Future.get()`, caller có thể nhận `ExecutionException` với cause là exception gốc. Với `CompletableFuture`, lỗi có thể được quan sát qua `join()` dưới dạng `CompletionException` hoặc qua các stage xử lý lỗi. Vì vậy, không phải mọi exception trong task đều xuất hiện dưới dạng uncaught exception của worker thread.

## 10. Ngoại lệ trong quá trình khởi tạo class

Khởi tạo class có thể chạy static initializer (`<clinit>`). Nếu code trong static initializer ném exception, JVM đánh dấu class ở trạng thái khởi tạo lỗi.

```java
final class Configuration {
    static final String ENDPOINT;

    static {
        if (System.getenv("APP_ENDPOINT") == null) {
            throw new IllegalStateException("APP_ENDPOINT is missing");
        }
        ENDPOINT = System.getenv("APP_ENDPOINT");
    }
}
```

Nếu lỗi khởi tạo ban đầu là một exception không thuộc `Error`, JVM thường bọc nó trong `ExceptionInInitializerError`. Nếu lỗi ban đầu đã là `Error`, nó có thể được truyền trực tiếp. Các lần chủ động sử dụng class sau khi class đã bị đánh dấu erroneous thường thất bại với `NoClassDefFoundError`.

Đây là lý do một lỗi cấu hình trong static initializer có thể xuất hiện dưới dạng lỗi khởi tạo class ở lần đầu, rồi trở thành `NoClassDefFoundError` ở những lần truy cập tiếp theo. Khi điều tra, hãy xem cả cause của lỗi đầu tiên và thời điểm class được khởi tạo.

## 11. Đọc bytecode và exception table bằng `javap`

`javap -c -v` cho biết instruction và exception table của method. Đây là cách trực tiếp để thấy compiler đã biểu diễn `try-catch`, `finally` hoặc try-with-resources như thế nào.

### 11.1. Ví dụ để biên dịch

```java
public class CompletionExample {
    static int parse(String value) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            return -1;
        } finally {
            System.out.println("parse finished");
        }
    }

    static void fail() {
        throw new IllegalStateException("failure");
    }
}
```

Biên dịch và xem bytecode:

```bash
javac -g CompletionExample.java
javap -c -v CompletionExample
```

### 11.2. Những dấu hiệu cần tìm

Trong output, tìm các thành phần:

```text
Exception table:
  from    to  target type
    ...   ...   ...   Class java/lang/NumberFormatException
    ...   ...   ...   any
```

Bạn cũng có thể thấy các instruction:

```text
ireturn
areturn
return
athrow
```

Chỉ số offset và số lượng handler phụ thuộc compiler. Handler kiểu `any` thường tương ứng với entry có `catch_type = 0`, được dùng trong cleanup hoặc finally. Compiler có thể nhân bản một phần cleanup cho nhiều đường điều khiển, vì vậy không nên kỳ vọng chỉ có đúng một handler cho mỗi khối `try`.

Khi đọc output, hãy lần theo:

1. Offset của instruction có thể ném exception.
2. Khoảng `from` đến `to` bao phủ instruction đó.
3. Kiểu exception được handler bắt.
4. Offset `target` là nơi handler bắt đầu.
5. Handler có tiếp tục bằng return, ném lại exception hay chạy cleanup trước khi tiếp tục.

## 12. Quy trình điều tra exception trong ứng dụng thực tế

Khi một request thất bại hoặc một thread kết thúc bất thường, có thể điều tra theo thứ tự:

1. **Thu thập exception đầy đủ:** ghi nhận class exception, message, stack trace, cause và suppressed exceptions. Tránh chỉ log `getMessage()` vì sẽ mất call stack.
2. **Xác định thread và tác vụ:** request nào, thread nào, task executor nào hoặc virtual thread nào đang thực thi. Exception của `Future` cần được lấy từ `get()` hoặc stage xử lý lỗi.
3. **Tìm điểm phát sinh đầu tiên:** phân biệt nơi tạo exception với nơi bắt hoặc bọc exception. Đọc chuỗi `Caused by` từ gốc lên lớp bao ngoài.
4. **Kiểm tra bytecode khi cần:** dùng `javap -c -v` nếu nghi ngờ handler, `finally`, bytecode generator hoặc instrumentation hoạt động khác dự kiến.
5. **Kiểm tra cleanup và trạng thái:** xác nhận file, socket, lock, transaction hoặc tài nguyên khác có được giải phóng đúng cách không; xem có exception trong `finally` che lỗi gốc hay không.
6. **Dùng thread dump khi có dấu hiệu treo:** kiểm tra thread đang chờ monitor, condition hoặc I/O sau một lỗi. Một exception không được bắt có thể làm task kết thúc, nhưng cũng có thể khiến một thread khác tiếp tục chờ vô hạn nếu tín hiệu phối hợp không được phát ra.
7. **Dùng JFR khi cần bối cảnh theo thời gian:** xem exception event nếu được bật, cùng CPU, thread, monitor contention, allocation và GC quanh thời điểm xảy ra.
8. **Sửa và xác nhận:** tạo tình huống tái hiện, xác nhận exception được xử lý đúng, cleanup hoàn tất và thread/task có trạng thái kết thúc hoặc phục hồi như mong đợi.

Ví dụ, một task cập nhật trạng thái đơn hàng rồi ném exception trước khi phát tín hiệu hoàn tất. Cần xác định trạng thái đã được ghi một phần hay chưa, transaction có rollback không, khóa có được mở không và caller có nhận đúng lỗi không. Chỉ nhìn stack trace chưa đủ để kết luận dữ liệu đã được hoàn tác.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Method return thì thread kết thúc | Return chỉ kết thúc lần gọi method; caller tiếp tục chạy trên cùng thread |
| Mọi exception đều kết thúc JVM | Exception được xử lý trong thread; chỉ khi không được bắt ở tầng cao nhất thì thread đó kết thúc |
| Checked exception được JVM bắt buộc khai báo | Quy tắc checked exception được compiler kiểm tra; JVM xử lý `Throwable` theo cơ chế runtime chung |
| `throws` là bộ lọc exception ở runtime | `throws` là khai báo ở mức ngôn ngữ và metadata, không chặn exception khác lan truyền |
| JVM tự rollback khi exception xảy ra | Stack frame được unwind; thay đổi trên heap hoặc hệ thống bên ngoài không tự động được hoàn tác |
| `finally` không thể bị bỏ qua | Dừng tiến trình, JVM crash hoặc `Runtime.halt()` có thể khiến `finally` không chạy |
| `finally` luôn giữ lại exception gốc | Exception mới hoặc return trong `finally` có thể che kết quả đang chờ |
| `synchronized` không nhả khóa khi exception | Monitor được giải phóng khi thread rời synchronized block hoặc method, kể cả do exception |
| `ReentrantLock` tự nhả như `synchronized` | Phải gọi `unlock()` trong `finally` |
| Exception trong worker luôn xuất hiện ở uncaught handler | Executor/Future/CompletableFuture có thể lưu và chuyển exception qua kết quả task |

## 14. Tự kiểm tra sau bài học

1. Một method trả về `int` thường dùng instruction bytecode nào? Method `void` dùng instruction nào?
2. Khi `athrow` thực thi, JVM tìm exception handler dựa trên những trường nào trong exception table?
3. Vì sao một exception có thể được ném trong `readFile()`, đi qua `loadData()` rồi được bắt trong `handleRequest()`?
4. Nếu `try` ném exception A nhưng `finally` ném exception B, caller nhận exception nào?
5. Vì sao try-with-resources giữ exception từ phần thân làm exception chính và lưu lỗi từ `close()` thành suppressed exception?
6. Điều gì xảy ra với monitor của synchronized block khi code bên trong ném exception?
7. Vì sao exception không được bắt trong một worker thread không tự động lan truyền sang thread đã submit task?
8. Tại sao lần truy cập class đầu tiên có thể ném `ExceptionInInitializerError`, còn lần sau có thể gặp `NoClassDefFoundError`?
9. Dùng `javap -c -v` để xác định exception table và handler của một method có `try-catch-finally`.

## Ghi nhớ

Nhìn từ caller, một method hoặc hoàn tất bình thường bằng instruction return, hoặc kết thúc đột ngột do exception. Khi `athrow` được thực thi, JVM tìm handler trong exception table của method hiện tại; nếu không có handler phù hợp, frame bị tháo khỏi stack và exception lan truyền lên caller. Quá trình này tiếp tục cho đến khi có handler hoặc exception thoát khỏi thread. `finally`, try-with-resources và cơ chế monitor của `synchronized` hỗ trợ cleanup trên các đường kết thúc khác nhau, nhưng chúng không tự rollback trạng thái ứng dụng. Khi điều tra, hãy đọc stack trace đầy đủ, cause và suppressed exception; kết hợp `javap -c -v`, thread dump và JFR để xác định nơi lỗi phát sinh, cách nó lan truyền và trạng thái tài nguyên sau khi lỗi xảy ra.
