# Vòng đời ngữ cảnh và xử lý ngoại lệ

## Mục tiêu

Sau bài này, bạn có thể:

- Xác định chính xác thời điểm một binding của `ScopedValue` bắt đầu và kết thúc.
- Giải thích cách binding được khôi phục khi `run()` hoặc `call()` hoàn tất bình thường hay ném ngoại lệ.
- Theo dõi binding lồng nhau khi ngoại lệ phát sinh ở scope bên trong.
- Dùng `call()` để giữ nguyên checked exception của thao tác được bind.
- Phối hợp Scoped Values với `try/finally` và try-with-resources đúng thứ tự.
- Nhận biết ranh giới giữa các thread và tránh để context vượt khỏi vòng đời tác vụ.

## Trạng thái API hiện hành

`ScopedValue` truyền dữ liệu từ caller đến các phương thức được gọi trực tiếp hoặc gián tiếp trong một khoảng thực thi. Các phương thức ở giữa không cần nhận và chuyển tiếp thêm tham số, nhưng code phải có quyền truy cập vào key `ScopedValue` mới đọc được giá trị.

Scoped Values được incubate trong JDK 20, preview từ JDK 21 đến JDK 24 và trở thành API ổn định trong JDK 25 qua JEP 506. Ví dụ trong bài dùng API fluent hiện hành:

```java
ScopedValue.where(CONTEXT, value).run(() -> operation());
ScopedValue.where(CONTEXT, value).call(() -> operationWithResult());
```

Các ví dụ preview cũ dùng `runWhere(...)` hoặc `callWhere(...)` không còn là cách gọi của API ổn định. Không bật `--enable-preview` khi dùng `ScopedValue` trên JDK 25 trở lên.

## Vòng đời của một binding

Một `ScopedValue` là key. Bản thân key có thể tồn tại lâu, thường được khai báo trong field `private static final`. Binding là mối liên hệ tạm thời giữa key và value trong thread đang thực thi.

`ScopedValue.where(key, value)` tạo một `Carrier` mô tả mapping. Việc tạo Carrier chưa kích hoạt binding. Binding chỉ có hiệu lực khi gọi `run()` hoặc `call()` trên Carrier đó.

Vòng đời cơ bản:

1. Caller tạo hoặc nhận context cần truyền.
2. `where(key, value)` tạo Carrier chứa mapping.
3. `run()` hoặc `call()` bắt đầu thao tác với mapping được bind trong thread hiện tại.
4. Các phương thức được gọi trong quá trình đó có thể đọc value bằng `key.get()`.
5. Khi thao tác kết thúc, binding được khôi phục về trạng thái trước khi vào scope.

```mermaid
sequenceDiagram
    participant Caller
    participant Carrier
    participant Body as Runnable / CallableOp
    participant Callee
    Caller->>Carrier: where(CONTEXT, value)
    Caller->>Carrier: run() / call()
    Carrier->>Body: kích hoạt binding trong thread hiện tại
    Body->>Callee: gọi phương thức sâu hơn
    Callee->>Callee: CONTEXT.get()
    Callee-->>Body: kết quả
    Body-->>Carrier: return hoặc throw
    Carrier->>Carrier: khôi phục binding trước đó
    Carrier-->>Caller: trả kết quả hoặc truyền exception
```

Dynamic scope kéo dài theo luồng gọi được thực hiện trong thân `run` hoặc `call`, kể cả khi đi qua nhiều lớp và callback đồng bộ. Nó kết thúc khi thao tác được truyền vào hoàn tất. Vì thế, binding không tồn tại vĩnh viễn chỉ vì key là `static`.

## Hoàn tất bình thường và khôi phục binding

Ví dụ sau cho thấy key chỉ được bind trong thời gian thân `run()` thực thi:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void handleRequest() {
    System.out.println(REQUEST_ID.isBound()); // false

    ScopedValue.where(REQUEST_ID, "req-100").run(() -> {
        System.out.println(REQUEST_ID.get()); // req-100
        writeAuditLog();
    });

    System.out.println(REQUEST_ID.isBound()); // false
}

static void writeAuditLog() {
    System.out.println("Audit request: " + REQUEST_ID.get());
}
```

Trong lúc `writeAuditLog()` chạy, nó đọc được `req-100` vì lời gọi này nằm trong dynamic scope của `run()`. Khi lambda kết thúc, binding được khôi phục. Nếu key chưa có binding trước đó, nó trở về trạng thái chưa bind; nếu đã có binding bên ngoài, giá trị bên ngoài được khôi phục.

`Carrier` là immutable và thread-safe. Gọi `where()` trên một Carrier tạo Carrier mới với mapping bổ sung hoặc thay thế mapping cho key đó; thao tác này không tự mở scope và không sửa Carrier ban đầu.

## Khi thân `run()` ném unchecked exception

Nếu thao tác ném `RuntimeException` hoặc `Error`, exception tiếp tục truyền ra caller theo quy tắc Java thông thường. Trước khi caller nhận exception, binding của scope được khôi phục.

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void runWithFailure() {
    try {
        ScopedValue.where(REQUEST_ID, "req-500").run(() -> {
            System.out.println(REQUEST_ID.get()); // req-500
            throw new IllegalStateException("database unavailable");
        });
    } catch (IllegalStateException ex) {
        System.out.println(ex.getMessage());
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Kết quả:

```text
req-500
database unavailable
false
```

Không cần viết `finally` để gọi `remove()` hoặc xóa binding. Cơ chế của `run()` đã khôi phục binding khi thân thao tác kết thúc bình thường hoặc bằng exception.

## Checked exception: chọn `call()`

`run()` nhận `Runnable`, mà `Runnable.run()` không khai báo checked exception. Nếu thao tác cần ném checked exception, dùng `call()` với `ScopedValue.CallableOp`.

`CallableOp<T, X extends Throwable>` cho phép thao tác trả về `T` và ném exception kiểu `X`. `Carrier.call()` truyền tiếp exception đó cho caller, không bắt buộc bọc nó trong `RuntimeException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

private static final ScopedValue<String> JOB_ID =
    ScopedValue.newInstance();

static String readJobFile(Path path) throws IOException {
    return ScopedValue.where(JOB_ID, "job-42").call(() -> {
        String job = JOB_ID.get();
        String content = Files.readString(path);
        return job + ": " + content;
    });
}
```

Nếu `Files.readString(path)` ném `IOException`, `call()` khôi phục binding rồi truyền `IOException` ra khỏi `readJobFile`. Caller có thể xử lý bằng `catch (IOException ex)` hoặc tiếp tục khai báo `throws IOException`.

Một ví dụ bắt lỗi tại caller:

```java
try {
    String result = readJobFile(Path.of("input.txt"));
    System.out.println(result);
} catch (IOException ex) {
    System.err.println("Không đọc được file: " + ex.getMessage());
}

System.out.println(JOB_ID.isBound()); // false
```

Không cần tự bắt exception bên trong lambda chỉ để khôi phục ScopedValue. Chỉ bắt tại chỗ nếu có thể xử lý, bổ sung ngữ cảnh hoặc chuyển đổi lỗi theo hợp đồng của ứng dụng.

## Ngoại lệ trong scope lồng nhau

Khi một key đã được bind, scope bên trong có thể bind lại cùng key bằng giá trị khác. Đây là rebinding. Khi scope bên trong kết thúc, binding trước đó được khôi phục, kể cả khi scope bên trong kết thúc bằng exception.

```java
private static final ScopedValue<String> REGION =
    ScopedValue.newInstance();

static void nestedFailure() {
    ScopedValue.where(REGION, "apac").run(() -> {
        System.out.println(REGION.get()); // apac

        try {
            ScopedValue.where(REGION, "eu").run(() -> {
                System.out.println(REGION.get()); // eu
                throw new IllegalArgumentException("region failed");
            });
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
            System.out.println(REGION.get()); // apac
        }

        System.out.println(REGION.get()); // apac
    });

    System.out.println(REGION.isBound()); // false
}
```

Diễn tiến:

1. Scope ngoài bind `REGION = "apac"`.
2. Scope trong rebinding thành `"eu"`.
3. Exception thoát khỏi lambda bên trong; binding `"eu"` được khôi phục về `"apac"`.
4. `catch` nằm bên trong scope ngoài, nên vẫn đọc được `"apac"`.
5. Khi scope ngoài hoàn tất, key trở về trạng thái chưa bind.

Nếu không bắt exception ở bên trong, exception tiếp tục thoát khỏi scope ngoài. Khi đó scope ngoài cũng khôi phục binding của nó trước khi exception đến caller. Mỗi scope chịu trách nhiệm khôi phục mapping mà chính nó thiết lập.

## Nhiều key trong cùng một scope

Một Carrier có thể chứa nhiều mapping. Khi `run()` hoặc `call()` kết thúc, tất cả mapping trong Carrier được khôi phục trong thread hiện tại.

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();

static void process() {
    System.out.println(REQUEST_ID.get() + " / " + USER_ID.get());
}

static void handle() {
    var carrier = ScopedValue.where(REQUEST_ID, "req-100")
                             .where(USER_ID, "alice");

    try {
        carrier.run(() -> {
            process();
            throw new IllegalStateException("stop");
        });
    } catch (IllegalStateException ignored) {
        // Hai binding đã được khôi phục trước khi vào catch.
    }

    System.out.println(REQUEST_ID.isBound()); // false
    System.out.println(USER_ID.isBound());    // false
}
```

Carrier không phải là một vùng lưu context đang hoạt động. Nó chỉ lưu các mapping để có thể mở scope trong lần gọi `run()` hoặc `call()`. Có thể giữ Carrier để dùng lại, nhưng mỗi lần gọi vẫn tạo một khoảng binding riêng.

## Kết hợp với `finally` và try-with-resources

ScopedValue chịu trách nhiệm khôi phục binding. Nó không thay thế cơ chế giải phóng tài nguyên của ứng dụng. Nếu thân thao tác mở file, kết nối hoặc lock, vẫn phải dùng try-with-resources hoặc `try/finally` theo hợp đồng của tài nguyên đó.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

private static final ScopedValue<String> TRANSACTION_ID =
    ScopedValue.newInstance();

static String readFirstLine(Path path) throws IOException {
    return ScopedValue.where(TRANSACTION_ID, "tx-900").call(() -> {
        try (var reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    });
}
```

Thứ tự kết thúc là:

1. Thân `call()` mở reader.
2. Lambda đọc dữ liệu.
3. Khối try-with-resources đóng reader, dù đọc thành công hay ném exception.
4. Lambda trả kết quả hoặc exception ra ngoài.
5. `call()` khôi phục binding `TRANSACTION_ID`.
6. Caller nhận kết quả hoặc exception.

Nếu cả phần đọc và `close()` cùng ném exception, try-with-resources áp dụng quy tắc Java chuẩn: exception phát sinh trong thân là exception chính, exception từ `close()` được ghi nhận là suppressed. ScopedValue không thay đổi quy tắc exception suppression này.

Tương tự, nếu có `finally` để giải phóng tài nguyên hoặc ghi nhận trạng thái, khối `finally` nằm bên trong lambda sẽ chạy trước khi `run()` hoặc `call()` hoàn tất và khôi phục binding. Không đặt việc dọn dẹp binding vào `finally`; hãy dùng `finally` cho tài nguyên và hành động cleanup thực sự của nghiệp vụ.

## Ranh giới thread và tác vụ bất đồng bộ

Binding của ScopedValue là per-thread. Nó có hiệu lực trong thread đang thực thi `run()` hoặc `call()` và trong call chain của thread đó. Nếu thân thao tác gửi một tác vụ sang executor thông thường, không giả định tác vụ ở thread khác tự động nhận binding.

Ví dụ bind rõ ràng bên trong virtual thread:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void submit(String requestId) throws InterruptedException {
    Thread worker = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            processRequest();
        })
    );

    worker.join();
}

static void processRequest() {
    System.out.println(REQUEST_ID.get());
}
```

Task tự thiết lập binding của thread thực thi. Khi task kết thúc, binding được khôi phục trong virtual thread đó. Cơ chế kế thừa binding qua `StructuredTaskScope` được Javadoc mô tả cho mô hình tác vụ có cấu trúc, nhưng API `StructuredTaskScope` vẫn là preview trong JDK 27; nếu yêu cầu chỉ dùng API stable, không dựa vào cơ chế preview này.

Khi value được chia sẻ giữa các thread, object nên bất biến hoặc mọi truy cập mutable phải được đồng bộ hóa phù hợp. ScopedValue giới hạn vòng đời binding; nó không tự làm object được bind trở thành thread-safe.

## Lỗi thường gặp

- **Nghĩ binding tồn tại sau `run()` hoặc `call()`:** binding chỉ có hiệu lực trong dynamic scope; sau đó key trở về trạng thái trước đó.
- **Tự gọi `remove()` hoặc đặt binding thành null trong `finally`:** ScopedValue không có API `set/remove`; runtime khôi phục binding. Dùng `finally` cho tài nguyên và cleanup nghiệp vụ.
- **Bắt exception quá sớm chỉ để reset context:** không cần làm vậy. Exception được truyền theo quy tắc Java và binding vẫn được khôi phục.
- **Dùng `run()` cho checked exception:** `Runnable` không khai báo checked exception. Dùng `call()` khi thao tác có thể ném checked exception.
- **Cho rằng scope trong làm mất binding scope ngoài:** rebinding được khôi phục theo thứ tự lồng nhau, kể cả khi scope trong ném exception.
- **Bắt exception ngoài scope rồi mong đọc được binding cũ:** binding đã được khôi phục trước khi exception đến `catch` bên ngoài.
- **Nhầm Carrier với scope đang hoạt động:** Carrier chỉ chứa mapping; `run()` hoặc `call()` mới kích hoạt binding.
- **Giả định binding tự truyền qua mọi executor:** binding là per-thread. Thiết lập context rõ ràng trong task chạy trên thread khác.
- **Dùng object mutable không an toàn:** binding có vòng đời rõ ràng không đồng nghĩa object bên trong bất biến hoặc thread-safe.

## Kết luận

Vòng đời của ScopedValue gắn với dynamic scope do `Carrier.run()` hoặc `Carrier.call()` tạo ra. Khi thao tác hoàn tất bình thường hay ném exception, binding được khôi phục về trạng thái trước đó; rebinding lồng nhau cũng khôi phục theo thứ tự từ trong ra ngoài. `call()` phù hợp với thao tác trả kết quả và checked exception vì exception được truyền nguyên kiểu cho caller. Hãy dùng try-with-resources hoặc `finally` để giải phóng tài nguyên, để ScopedValue tự quản lý binding, và bind lại context khi chuyển sang thread khác. Những quy tắc này thuộc API ổn định từ JDK 25 trở lên.

## Tài liệu tham khảo

- [Java SE 25 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, binding per-thread, rebinding và khôi phục khi phương thức hoàn tất bình thường hoặc bằng exception.
- [Java SE 25 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — hợp đồng `run()`/`call()`, truyền exception và khôi phục mapping.
- [Java SE 25 API — `ScopedValue.CallableOp`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html) — thao tác trả kết quả và có thể ném exception kiểu `X`.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — hoàn tất Scoped Values trong JDK 25 và lịch sử phát triển.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — lần preview cuối cùng trước khi API được hoàn tất.
