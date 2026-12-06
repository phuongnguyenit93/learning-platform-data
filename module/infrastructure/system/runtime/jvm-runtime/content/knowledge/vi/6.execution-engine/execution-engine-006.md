# Tìm exception handler và tháo stack qua nhiều lời gọi

Khi một ngoại lệ xảy ra trong Java, JVM phải tìm nơi có thể xử lý ngoại lệ đó. Việc tìm kiếm bắt đầu trong phương thức đang thực thi. Nếu phương thức hiện tại không có `catch` phù hợp, JVM kết thúc lần gọi đó, gỡ frame khỏi stack và tiếp tục tìm trong phương thức đã gọi nó. Quá trình lặp lại cho đến khi tìm được handler hoặc ngoại lệ thoát khỏi luồng.

Quá trình này được gọi là **stack unwinding** (tháo ngăn xếp). Nó giải thích vì sao một ngoại lệ phát sinh sâu trong chuỗi lời gọi vẫn có thể được bắt ở một phương thức phía trên, vì sao các lệnh sau lời gọi lỗi không chạy, và cách `finally` hoặc try-with-resources thực hiện dọn dẹp trước khi ngoại lệ tiếp tục lan truyền.

Bài học này thuộc chương **Khung thực thi** của module RUNTIME_JVM_RUNTIME. Trọng tâm là cách JVM tìm exception handler trong bytecode, chuyển quyền điều khiển khi tìm thấy handler, và tháo từng frame khi không tìm thấy handler phù hợp.

Sau bài học, bạn có thể:

- Đọc cấu trúc exception table trong class file và xác định vùng bytecode được bảo vệ.
- Giải thích cách JVM chọn handler theo vị trí lệnh, kiểu ngoại lệ và thứ tự entry.
- Theo dõi ngoại lệ lan truyền qua nhiều phương thức và xác định frame nào bị gỡ.
- Phân biệt trường hợp handler nằm trong frame hiện tại với trường hợp phải tháo frame.
- Giải thích vai trò của `finally`, try-with-resources và suppressed exception trong quá trình unwind.
- Dùng `javap -c -v` và stack trace để phân tích một đường gọi có ngoại lệ.

## 1. Ngoại lệ có thể phát sinh ở đâu?

Ngoại lệ không chỉ xuất hiện khi mã nguồn gọi `throw`. JVM có thể phát hiện lỗi khi thực thi một bytecode và ném ngoại lệ tương ứng.

```java
static int divide(int value, int divisor) {
    return value / divisor;
}

static String upper(String value) {
    return value.toUpperCase();
}

static int first(int[] values) {
    return values[0];
}
```

Các tình huống có thể xảy ra:

- `value / divisor` với `divisor == 0` khi cả hai là số nguyên có thể gây `ArithmeticException`.
- Gọi `toUpperCase()` khi `value == null` gây `NullPointerException`.
- Đọc `values[0]` khi mảng rỗng gây `ArrayIndexOutOfBoundsException`; nếu `values == null` thì gây `NullPointerException`.
- `throw new IllegalStateException(...)` chủ động ném một đối tượng ngoại lệ.

Trong bytecode, lệnh `athrow` ném đối tượng `Throwable` đang nằm trên operand stack. Với một số thao tác khác, JVM có thể ném ngoại lệ ngầm định mà không có lệnh `athrow` tường minh tại vị trí lỗi. Cả hai loại đều tham gia cùng cơ chế tìm exception handler.

### Phân cấp kiểu ngoại lệ ảnh hưởng đến việc bắt

`catch` chỉ xử lý ngoại lệ có kiểu tương thích với kiểu được khai báo. Ví dụ:

```java
try {
    runTask();
} catch (IllegalArgumentException ex) {
    // Chỉ xử lý IllegalArgumentException và các kiểu con.
} catch (RuntimeException ex) {
    // Xử lý RuntimeException và các kiểu con chưa được bắt ở trên.
} catch (Exception ex) {
    // Xử lý các Exception còn lại.
}
```

`Error` cũng là một nhánh con của `Throwable`, nhưng không phải `Exception`. Vì thế `catch (Exception ex)` không bắt `OutOfMemoryError` hoặc `StackOverflowError`; `catch (Throwable ex)` có thể bắt cả hai nhánh. Việc có thể bắt một ngoại lệ không đồng nghĩa ứng dụng luôn có thể phục hồi an toàn từ nó.

## 2. Exception table trong class file

Compiler chuyển cấu trúc `try`/`catch` của Java thành bytecode và metadata để JVM biết vùng lệnh nào được bảo vệ và handler nào có thể xử lý ngoại lệ. Metadata này nằm trong `Code` attribute của phương thức, dưới dạng **exception table**.

Mỗi entry có bốn trường chính:

| Trường | Ý nghĩa |
|---|---|
| `start_pc` | Offset bytecode bắt đầu vùng được bảo vệ, tính cả vị trí này. |
| `end_pc` | Offset bytecode kết thúc vùng được bảo vệ; vị trí này không nằm trong vùng. |
| `handler_pc` | Offset bytecode nơi handler bắt đầu thực thi. |
| `catch_type` | Chỉ số constant pool của kiểu ngoại lệ cần bắt; giá trị `0` có nghĩa là bắt mọi kiểu ngoại lệ. |

Một entry được áp dụng khi vị trí bytecode gây ngoại lệ nằm trong khoảng:

\[
start\_pc \le pc < end\_pc
\]

và kiểu ngoại lệ tương thích với `catch_type`. Với `catch_type = 0`, điều kiện kiểu luôn phù hợp.

Ví dụ minh họa một entry:

```text
Exception table:
  from    to  target  type
     0     9      14  Class java/lang/IllegalStateException
```

Entry trên bảo vệ các lệnh có offset từ `0` đến `8`; nếu một ngoại lệ tương thích với `IllegalStateException` phát sinh trong vùng đó, JVM chuyển đến offset `14`. Các offset chỉ là ví dụ, cần đọc offset thật trong class file đang phân tích.

### 2.1. Thứ tự entry có ý nghĩa

JVM xét các entry exception table theo thứ tự xuất hiện. Handler đầu tiên có vùng bảo vệ chứa vị trí gây ngoại lệ và có `catch_type` phù hợp sẽ được chọn. Compiler sắp xếp các entry để giữ đúng ngữ nghĩa của các khối `catch`, `try` lồng nhau và các đường xử lý do compiler sinh ra.

Vì thế, thứ tự `catch` trong mã nguồn có ý nghĩa. Ví dụ, `catch (RuntimeException)` phải đứng sau `catch (IllegalArgumentException)` vì kiểu sau là lớp con của kiểu trước. Java compiler từ chối thứ tự khiến một nhánh `catch` trở nên không thể đạt tới.

### 2.2. `catch_type = 0` và handler bắt tất cả

Giá trị `catch_type = 0` không tham chiếu một lớp cụ thể; nó biểu diễn handler bắt mọi ngoại lệ. Compiler có thể dùng entry dạng này để triển khai một số đường dọn dẹp `finally` hoặc logic tương đương. Khi handler bắt tất cả được thực thi, code bytecode của nó thường hoàn thành phần dọn dẹp rồi ném lại ngoại lệ đang giữ.

Đừng nhầm entry catch-all với `catch (Exception ex)`: `Exception` không bắt các đối tượng thuộc nhánh `Error`, trong khi catch-all của exception table có thể bắt mọi đối tượng ngoại lệ mà cơ chế JVM chuyển đến handler.

## 3. JVM tìm handler trong frame hiện tại như thế nào?

Khi một lệnh bytecode gây ngoại lệ, JVM kiểm tra exception table của phương thức đang chạy. Về khái niệm, quá trình diễn ra như sau:

1. Xác định vị trí bytecode gây ngoại lệ trong phương thức hiện tại.
2. Duyệt các entry trong exception table theo thứ tự.
3. Kiểm tra vị trí có nằm trong vùng `[start_pc, end_pc)` hay không.
4. Kiểm tra kiểu đối tượng ngoại lệ có tương thích với `catch_type` hay entry có `catch_type = 0` hay không.
5. Nếu tìm thấy entry phù hợp, chuyển điều khiển đến `handler_pc`.
6. Nếu không có entry phù hợp, kết thúc frame hiện tại và tìm handler ở frame gọi.

Khi chuyển đến handler trong cùng frame, JVM xóa operand stack hiện tại của frame và đẩy đối tượng ngoại lệ lên operand stack. Handler bắt đầu với đối tượng ngoại lệ trên đỉnh stack. Các local variables của frame vẫn thuộc lần gọi đang hoạt động và có thể được handler sử dụng theo bytecode đã sinh.

```mermaid
flowchart TD
    A[Bytecode phát sinh ngoại lệ] --> B[Tìm trong exception table của frame hiện tại]
    B --> C{Có entry phù hợp?}
    C -->|Có| D[Xóa operand stack của frame]
    D --> E[Đẩy Throwable lên operand stack]
    E --> F[Chuyển đến handler_pc]
    C -->|Không| G[Gỡ frame hiện tại]
    G --> H[Tìm handler tại lệnh gọi trong caller]
    H --> I{Caller có handler phù hợp?}
    I -->|Có| D
    I -->|Không| G
```

Nếu handler phù hợp nằm trong frame hiện tại, frame đó không bị gỡ. Phương thức tiếp tục thực thi từ handler. Chỉ khi không tìm được handler trong frame hiện tại thì JVM mới tháo frame đó.

## 4. Stack unwinding qua nhiều lời gọi

Giả sử chuỗi lời gọi là `main()` → `service()` → `repository()` → `parse()`. Ngoại lệ phát sinh trong `parse()` có thể được bắt ở bất kỳ phương thức nào phía trên, miễn là exception table của phương thức đó có vùng bảo vệ bao gồm vị trí gọi phương thức con và kiểu bắt phù hợp.

```java
static void parse() {
    throw new IllegalStateException("invalid record");
}

static void repository() {
    parse();
}

static void service() {
    repository();
}

public static void main(String[] args) {
    try {
        service();
    } catch (IllegalStateException ex) {
        System.out.println("Handled: " + ex.getMessage());
    }
}
```

Tại thời điểm `parse()` ném ngoại lệ, stack logic có dạng:

```text
Đỉnh stack
┌──────────────────────────────┐
│ parse()                      │  ném IllegalStateException
├──────────────────────────────┤
│ repository()                 │  đang chờ parse trả về
├──────────────────────────────┤
│ service()                    │  đang chờ repository trả về
├──────────────────────────────┤
│ main()                       │  đang chờ service trả về
└──────────────────────────────┘
Đáy stack
```

Quá trình tìm handler:

1. **Trong `parse()`:** JVM tìm exception table của `parse`. Không có handler phù hợp, nên frame `parse` bị gỡ.
2. **Trong `repository()`:** JVM xét vị trí lệnh `invoke*` đã gọi `parse()`. Nếu vùng lệnh đó không nằm trong `try` có handler phù hợp, frame `repository` bị gỡ.
3. **Trong `service()`:** JVM tiếp tục xét lệnh gọi `repository()`. Nếu không có handler phù hợp, frame `service` bị gỡ.
4. **Trong `main()`:** lệnh gọi `service()` nằm trong vùng `try` có `catch (IllegalStateException)`. Handler được chọn, frame `main` vẫn tồn tại và thực thi khối `catch`.

Khi handler ở `main` được chọn, stack của luồng không còn các frame `parse`, `repository` và `service` của các lần gọi đã kết thúc. Đối tượng ngoại lệ được đưa lên operand stack của frame `main` để handler xử lý.

### 4.1. Vì sao caller có thể bắt ngoại lệ từ callee?

Điểm quan trọng là khi một phương thức con không xử lý được ngoại lệ, JVM tìm handler của caller tại **lệnh gọi phương thức con**. Vì vậy, vùng `try` bao quanh lời gọi trong caller bảo vệ cả những ngoại lệ phát sinh bên trong phương thức được gọi.

Ví dụ:

```java
try {
    repository();
    continueWork();
} catch (IllegalStateException ex) {
    recover();
}
```

Nếu `repository()` ném `IllegalStateException` mà không bắt, `continueWork()` không chạy. JVM tìm handler của caller tại bytecode gọi `repository()`, thấy lệnh gọi thuộc vùng được bảo vệ, rồi chuyển đến `catch`.

### 4.2. Handler ở phương thức giữa chặn việc unwind tiếp tục

Nếu `repository()` có `catch` phù hợp, ngoại lệ được xử lý tại frame đó:

```java
static void repository() {
    try {
        parse();
    } catch (IllegalStateException ex) {
        System.out.println("Repository handled it");
    }
}
```

Trong trường hợp này, JVM gỡ frame `parse`, nhưng giữ frame `repository`. Handler trong `repository` chạy; sau khi handler hoàn tất và phương thức tiếp tục hoặc trả về bình thường, caller không nhận ngoại lệ ban đầu nữa. Nếu handler ném một ngoại lệ mới hoặc ném lại ngoại lệ cũ, một quá trình tìm handler mới bắt đầu.

## 5. Ngoại lệ được xử lý trong frame hiện tại

Hãy phân biệt hai tình huống:

| Tình huống | Frame hiện tại | Operand stack khi handler bắt đầu |
|---|---|---|
| Có handler phù hợp trong frame hiện tại | Được giữ lại | Bị xóa rồi nhận đối tượng ngoại lệ trên đỉnh stack. |
| Không có handler phù hợp trong frame hiện tại | Bị gỡ khỏi stack | Không có handler trong frame đó; JVM tìm ở caller. |

Ví dụ có handler cục bộ:

```java
static int calculate(String input) {
    try {
        return Integer.parseInt(input);
    } catch (NumberFormatException ex) {
        return -1;
    }
}
```

Khi `parseInt` ném `NumberFormatException`, frame của `Integer.parseInt` không có handler phù hợp thì bị gỡ. JVM tìm handler trong frame `calculate` tại lệnh gọi `parseInt`. Handler `catch` phù hợp nên frame `calculate` vẫn tồn tại; JVM xóa operand stack của frame, đẩy `NumberFormatException` lên và chuyển đến handler. `calculate` trả về `-1`.

Nếu handler trong `calculate` ném lại ngoại lệ:

```java
catch (NumberFormatException ex) {
    logFailure(ex);
    throw ex;
}
```

frame `calculate` tiếp tục phát sinh ngoại lệ từ vị trí `athrow`. JVM lại tìm exception handler trong frame đó; nếu không có handler khác phù hợp, frame `calculate` bị gỡ và ngoại lệ tiếp tục về caller.

## 6. `finally` tham gia vào quá trình unwind ra sao?

Java đảm bảo khối `finally` được thực thi khi luồng rời khỏi `try` theo các đường hoàn tất thông thường và bất thường, trừ các trường hợp tiến trình/luồng bị chấm dứt theo cách không cho phép mã tiếp tục chạy. Tuy nhiên, JVM không có một opcode riêng mang tên `finally`.

Compiler biến cấu trúc `try`/`finally` thành bytecode. Tùy compiler và class-file version, mã dọn dẹp có thể được sao chép trên các đường return/throw hoặc được bảo vệ bằng exception handler, thường có entry catch-all để chạy phần dọn dẹp rồi ném lại ngoại lệ.

Ví dụ:

```java
static void writeRecord() {
    try {
        persist();
    } finally {
        releaseLock();
    }
}
```

Nếu `persist()` ném ngoại lệ và không có `catch` phù hợp trong `writeRecord`, bytecode do compiler sinh sẽ thực hiện `releaseLock()` trên đường ngoại lệ trước khi tiếp tục ném ngoại lệ. Vì thế, khi đọc bytecode, bạn có thể thấy exception table có entry catch-all và lệnh `athrow` sau phần cleanup.

### 6.1. Ngoại lệ phát sinh trong `finally`

Nếu `finally` tự ném ngoại lệ, ngoại lệ mới có thể thay thế ngoại lệ đang lan truyền từ `try`:

```java
try {
    throw new IllegalStateException("primary");
} finally {
    throw new IllegalArgumentException("cleanup");
}
```

Trong ví dụ này, `IllegalArgumentException` từ `finally` trở thành ngoại lệ thoát ra; `IllegalStateException` ban đầu không tự động được giữ như suppressed exception. Điều này có thể làm mất nguyên nhân ban đầu nếu code dọn dẹp ném lỗi mới.

Một `return` trong `finally` cũng có thể làm mất ngoại lệ đang chờ hoặc ghi đè giá trị return từ `try`. Vì vậy, tránh `return` hoặc ném ngoại lệ không được kiểm soát trong `finally` khi điều đó có thể che giấu lỗi gốc.

## 7. Try-with-resources và suppressed exceptions

Try-with-resources được thiết kế để đóng tài nguyên tự động. Compiler chuyển cấu trúc này thành bytecode gọi `close()` trên tài nguyên khi rời khỏi khối, kể cả khi thân `try` ném ngoại lệ.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
}
```

Nếu phần thân `try` ném ngoại lệ và `close()` cũng ném ngoại lệ, ngoại lệ từ thân `try` được giữ làm ngoại lệ chính; lỗi khi đóng tài nguyên được gắn vào dưới dạng **suppressed exception**. Điều này khác với một `finally` tùy chỉnh ném ngoại lệ mới, vốn có thể thay thế ngoại lệ đang chờ.

Có thể xem suppressed exceptions bằng:

```java
for (Throwable suppressed : primary.getSuppressed()) {
    suppressed.printStackTrace();
}
```

Khi phân tích stack trace, hãy kiểm tra cả phần `Suppressed:`. Một lỗi đóng file/socket có thể không phải ngoại lệ chính nhưng vẫn cung cấp bằng chứng quan trọng về trạng thái tài nguyên.

Với nhiều resource trong cùng một try-with-resources, chúng được đóng theo thứ tự ngược với thứ tự khởi tạo. Nếu một resource khởi tạo thất bại sau khi các resource trước đã được tạo, những resource đã tạo vẫn được đóng theo quy tắc của ngôn ngữ.

## 8. Đọc exception table bằng `javap`

`javap -c -v` hiển thị bytecode và exception table của phương thức. Ví dụ:

```bash
javac ExceptionFlow.java
javap -c -v ExceptionFlow
```

Với mã:

```java
static void execute() {
    try {
        stepOne();
        stepTwo();
    } catch (IllegalStateException ex) {
        recover(ex);
    }
}
```

Đầu ra có thể hiển thị phần tương tự:

```text
Exception table:
  from    to  target  type
     0     8      11  Class java/lang/IllegalStateException
```

Đọc các cột:

- `from`: bytecode offset bắt đầu vùng `try`.
- `to`: offset kết thúc, không bao gồm lệnh tại offset đó.
- `target`: offset bắt đầu handler.
- `type`: kiểu ngoại lệ cần bắt; `any` hoặc entry có `catch_type = 0` biểu diễn catch-all trong cách hiển thị tương ứng.

Để biết lệnh nào được bảo vệ, hãy so offset trong exception table với danh sách bytecode phía trên. Nếu `invoke*` nằm trong khoảng bảo vệ, ngoại lệ không được bắt ở callee có thể được xử lý bởi handler này.

### 8.1. Đọc handler khi có nhiều `catch`

```java
try {
    perform();
} catch (FileNotFoundException ex) {
    handleMissing(ex);
} catch (IOException ex) {
    handleIo(ex);
} catch (RuntimeException ex) {
    handleRuntime(ex);
}
```

Compiler có thể sinh nhiều entry cùng vùng bảo vệ nhưng khác `catch_type` và `handler_pc`. JVM xét theo thứ tự exception table; khi một entry khớp, các handler sau không được xét cho cùng lần dispatch đó. Đây là cách bytecode duy trì thứ tự bắt ngoại lệ của mã Java.

## 9. Stack trace và stack unwinding có quan hệ gì?

Stack trace mô tả chuỗi lời gọi logic tại thời điểm stack trace được ghi nhận cho `Throwable` hoặc tại thời điểm một công cụ chụp stack. Nó giúp xác định phương thức nào gọi phương thức nào và vị trí nguồn được ánh xạ tương ứng.

Ví dụ:

```text
java.lang.IllegalStateException: invalid record
    at app.Parser.parse(Parser.java:42)
    at app.Repository.load(Repository.java:18)
    at app.Service.refresh(Service.java:31)
    at app.Main.main(Main.java:12)
```

Có thể đọc từ trên xuống: ngoại lệ được tạo/ném trong `Parser.parse`, được gọi bởi `Repository.load`, tiếp theo là `Service.refresh` và `Main.main`.

Tuy nhiên, stack trace không phải nhật ký chi tiết từng thao tác gỡ frame. Thông thường `Throwable` ghi nhận stack khi được tạo; sau đó ngoại lệ có thể được giữ lại, ném lại hoặc truyền qua các phương thức khác. Stack trace có thể được thay đổi bởi `fillInStackTrace`, `setStackTrace`, constructor tối ưu stack trace hoặc công cụ runtime. JIT cũng có thể inline phương thức và runtime tái dựng frame logic.

Vì vậy:

- Stack trace giúp tìm điểm tạo ngoại lệ và đường gọi logic.
- Exception table giúp xác định handler nào có thể bắt ngoại lệ tại một bytecode offset.
- Thread dump cho biết stack của luồng tại thời điểm chụp.
- Không công cụ đơn lẻ nào là bản ghi đầy đủ từng bước unwind trong quá khứ.

## 10. Khi không tìm thấy handler

Nếu JVM tháo hết các frame liên quan mà không tìm thấy handler phù hợp, ngoại lệ trở thành ngoại lệ không được bắt của luồng (*uncaught exception*). JVM gọi `UncaughtExceptionHandler` của luồng nếu được cấu hình; nếu không, handler mặc định thường in stack trace ra error stream. Luồng kết thúc.

Nếu ngoại lệ không được bắt xảy ra trong `main`, luồng main kết thúc. Điều đó không nhất thiết làm toàn bộ JVM kết thúc ngay: JVM vẫn có thể tiếp tục khi còn các luồng non-daemon khác đang hoạt động. Khi không còn luồng non-daemon nào, JVM có thể kết thúc theo quy tắc vòng đời tiến trình.

Một ngoại lệ không được bắt trong một worker thread cũng không tự động được ném sang thread gọi `start()` hoặc thread đã submit task. Với executor, ngoại lệ từ task có thể được lưu trong `Future` và được quan sát khi gọi `get()`, tùy cách submit và thực thi tác vụ.

## 11. Bài thực hành: theo dõi handler qua ba frame

Tạo file `ExceptionFlow.java`:

```java
public class ExceptionFlow {
    static void parse() {
        throw new IllegalStateException("bad input");
    }

    static void repository() {
        parse();
    }

    static void service() {
        repository();
    }

    public static void main(String[] args) {
        try {
            service();
            System.out.println("after service");
        } catch (IllegalStateException ex) {
            System.out.println("caught: " + ex.getMessage());
        }
    }
}
```

Biên dịch và chạy:

```bash
javac ExceptionFlow.java
java ExceptionFlow
```

Kết quả dự kiến:

```text
caught: bad input
```

Dòng `after service` không được in vì lời gọi `service()` kết thúc bất thường.

Tiếp theo, xem bytecode:

```bash
javap -c -v ExceptionFlow
```

Thực hiện các bước:

1. Tìm phương thức `parse`, xác định lệnh `athrow`.
2. Kiểm tra exception table của `parse`, `repository` và `service`; các phương thức này không có handler cho `IllegalStateException`.
3. Tìm exception table của `main` và xác định vùng bảo vệ có chứa lệnh gọi `service()`.
4. Ghi lại `handler_pc` và đối chiếu với bytecode của khối `catch`.
5. Sửa `repository()` để thêm `catch (IllegalStateException ex)`, chạy lại và quan sát rằng frame `repository` được giữ khi handler của nó chạy.
6. Trong handler của `repository`, thử `throw ex;` rồi xem ngoại lệ tiếp tục unwind về `service` và `main` như thế nào.

### Bảng ghi kết quả

| Vị trí phát sinh/kiểm tra | Có handler phù hợp? | Kết quả |
|---|---|---|
| `parse()` | Không | Frame `parse` bị gỡ. |
| Lệnh gọi `parse()` trong `repository()` | Không trong ví dụ ban đầu | Frame `repository` bị gỡ. |
| Lệnh gọi `repository()` trong `service()` | Không | Frame `service` bị gỡ. |
| Lệnh gọi `service()` trong `main()` | Có | Frame `main` giữ lại và chuyển đến `catch`. |

## 12. Quy trình phân tích một ngoại lệ trong ứng dụng thực tế

Khi một lỗi được bắt ở phương thức xa nơi phát sinh, hãy làm theo trình tự:

1. **Xác định loại và điểm phát sinh.** Đọc kiểu ngoại lệ, message và frame đầu của stack trace. Xác định đó là ngoại lệ được ném tường minh hay do thao tác runtime.
2. **Lần theo chuỗi caller.** Đọc stack trace từ phương thức phát sinh lên các phương thức gọi để tìm nơi ngoại lệ có thể được xử lý.
3. **Kiểm tra mã nguồn và vùng `try`.** Xác định lệnh gọi callee có nằm trong `try` của caller không, kiểu `catch` có tương thích không và có handler lồng nhau không.
4. **Đối chiếu bytecode nếu cần.** Dùng `javap -c -v` để xác định offset, exception table, `handler_pc`, `catch_type` và lệnh gọi thực tế.
5. **Kiểm tra `finally` và resource cleanup.** Xem có cleanup nào chạy trước khi ngoại lệ thoát không; đọc suppressed exceptions nếu dùng try-with-resources.
6. **Xác định frame nào tiếp tục.** Handler trong frame nào được chọn? Những frame nào đã bị gỡ? Có ngoại lệ mới được ném trong handler hoặc `finally` không?
7. **Kiểm tra tác động đến luồng.** Nếu không có handler, xác định `UncaughtExceptionHandler`, trạng thái worker thread và ảnh hưởng đến executor hoặc tiến trình.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Ngoại lệ chỉ được tìm trong phương thức đã ném nó. | Nếu không có handler, JVM tiếp tục tìm ở caller và lần lượt tháo frame. |
| `try` của caller không thể bắt ngoại lệ phát sinh trong callee. | Caller có thể bắt nếu lệnh gọi callee nằm trong vùng được bảo vệ và kiểu ngoại lệ phù hợp. |
| Khi một ngoại lệ xảy ra, frame hiện tại luôn bị gỡ. | Nếu handler phù hợp nằm trong frame hiện tại, frame được giữ và tiếp tục tại handler. |
| `catch (Exception)` bắt mọi ngoại lệ. | Nó không bắt các kiểu thuộc nhánh `Error`; `catch (Throwable)` mới bao phủ cả hai nhánh. |
| JVM tự chạy `finally` như một phần bí mật của stack unwinding. | Compiler sinh bytecode cleanup và handler/các đường điều khiển để thực thi ngữ nghĩa `finally`. |
| `catch_type = 0` giống `catch (Exception)`. | `catch_type = 0` là catch-all trong exception table, rộng hơn `Exception`. |
| `end_pc` nằm trong vùng được bảo vệ. | `end_pc` là biên kết thúc loại trừ; vùng là `[start_pc, end_pc)`. |
| Stack trace ghi lại chính xác từng bước tháo frame. | Stack trace là ảnh chụp đường gọi logic tại thời điểm được ghi nhận, không phải nhật ký unwind. |
| Ngoại lệ không được bắt trong `main` luôn kết thúc toàn bộ JVM ngay lập tức. | Luồng main kết thúc; JVM có thể còn chạy nếu các non-daemon thread khác vẫn hoạt động. |

## 14. Tự kiểm tra

**Tình huống 1:** `deep()` ném `IllegalArgumentException`; `middle()` không có `catch`; `top()` gọi `middle()` bên trong `try` có `catch (IllegalArgumentException)`. Frame nào bị gỡ?

**Gợi ý:** Frame `deep` và `middle` bị gỡ; frame `top` được giữ và chuyển đến handler.

**Tình huống 2:** `middle()` có `catch (RuntimeException)` bao quanh lời gọi `deep()`, và `deep()` ném `IllegalArgumentException`. Điều gì xảy ra?

**Gợi ý:** Handler trong `middle` phù hợp vì `IllegalArgumentException` là kiểu con của `RuntimeException`; frame `middle` không bị gỡ.

**Tình huống 3:** Exception table có `start_pc = 10`, `end_pc = 20`. Bytecode tại offset 20 có được bảo vệ không?

**Gợi ý:** Không. `end_pc` là biên loại trừ; vùng được bảo vệ là từ 10 đến 19.

**Tình huống 4:** Thân `try` ném ngoại lệ A, `finally` ném ngoại lệ B. Ngoại lệ nào thoát ra?

**Gợi ý:** B thường thay thế A trong ngữ nghĩa `finally` thông thường; A không tự động trở thành suppressed exception.

**Tình huống 5:** Thân try-with-resources ném A và `close()` ném B. Làm thế nào xem B?

**Gợi ý:** A là ngoại lệ chính, B được gắn vào danh sách suppressed exceptions và có thể đọc bằng `getSuppressed()`.

**Tình huống 6:** `catch_type = 0` có nghĩa là gì?

**Gợi ý:** Exception table entry bắt mọi kiểu ngoại lệ, thường được compiler dùng cho một số đường cleanup.

## Kết luận

JVM tìm exception handler bằng cách kiểm tra exception table của frame hiện tại, đối chiếu bytecode offset và kiểu ngoại lệ. Nếu tìm được handler, JVM giữ frame, xóa operand stack và chuyển đối tượng ngoại lệ đến handler. Nếu không tìm được, JVM gỡ frame rồi tìm handler tại lệnh gọi trong caller. Quá trình lặp lại tạo thành stack unwinding. Hiểu exception table, thứ tự handler, `finally` và suppressed exceptions giúp bạn lần theo lỗi qua nhiều phương thức, xác định chính xác nơi xử lý và giải thích những gì xảy ra với stack của luồng.
