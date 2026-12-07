# Ngoại lệ được kiểm tra và ràng buộc từ chữ ký giao diện hàm

Trong Java, lambda giúp truyền hành vi như một giá trị: thay vì viết lớp ẩn danh, ta có thể đưa một hàm vào `map`, `filter`, `forEach` hay một API do mình thiết kế. Tuy nhiên, khi lambda gọi một phương thức có thể ném **ngoại lệ được kiểm tra** (*checked exception*), nhiều lập trình viên gặp lỗi biên dịch dù đoạn mã tương tự chạy được trong một phương thức Java thông thường.

Ví dụ, `Files.readString(path)` khai báo `throws IOException`. Một lambda được gán cho `Function<Path, String>` sẽ không được phép để `IOException` thoát trực tiếp, vì **`Function.apply` không khai báo checked exception**. Trong khi đó, nếu đích của lambda là một giao diện hàm có phương thức trừu tượng `throws IOException`, biểu thức tương tự lại hợp lệ.

Bài học thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ tìm hiểu cơ chế kiểm tra này từ mô hình ngôn ngữ, rồi liên hệ với hàm thuần, hàm bậc cao, hợp thành, xử lý lỗi thành dữ liệu và ranh giới tác dụng phụ. Điều quan trọng là phân biệt **ngoại lệ có được chữ ký cho phép hay không** với **một hàm có thật sự thuần hay không**.

**Mục tiêu học tập:** Sau bài, bạn có thể giải thích ràng buộc `throws` của phương thức SAM, dự đoán lambda/method reference nào biên dịch được, lựa chọn giữa `try/catch`, giao diện `ThrowingFunction`, adapter sang unchecked exception và kiểu `Result`, đồng thời tránh việc che giấu lỗi hoặc làm mất nguyên nhân gốc.

Các ví dụ minh họa sử dụng cú pháp Java 17 trở lên khi có `record` và `sealed interface`; những ví dụ chỉ sử dụng lambda, `Function`, `Callable` hoặc `IOException` áp dụng rộng hơn. Các đoạn mã có thể được hiểu độc lập, hoặc đặt trong một lớp minh họa cùng những khai báo được nhắc ở phần trước.

## 1. Một lambda đọc tệp: tại sao kiểu đích quyết định kết quả biên dịch?

Trước hết, xem một phương thức Java thông thường:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readText(Path path) throws IOException {
    return Files.readString(path);
}
~~~

Đây là hợp đồng rõ ràng: người gọi phải xử lý hoặc khai báo `IOException` khi dùng `readText` trong ngữ cảnh có kiểm tra ngoại lệ.

Bây giờ thử đưa phép đọc tệp vào `Function<Path, String>`:

~~~java
import java.util.function.Function;

// KHÔNG BIÊN DỊCH:
// Function<Path, String> reader = path -> Files.readString(path);
~~~

Lỗi không nằm ở cú pháp lambda hay kiểu trả về. `Files.readString(path)` có thể ném một `IOException` chưa được bắt; phương thức trừu tượng mà lambda phải hiện thực là:

~~~java
@FunctionalInterface
interface Function<T, R> {
    R apply(T value);
    // Giao diện thực tế trong java.util.function còn có
    // các default method; apply không có "throws IOException".
}
~~~

Đây chỉ là **phác họa chữ ký trừu tượng chính**, không phải bản sao đầy đủ của `java.util.function.Function`.

Khi biên dịch, Java kiểm tra thân lambda theo **kiểu đích** (*target type*) và phương thức trừu tượng duy nhất của kiểu ấy. Vì `apply` không cho phép `IOException` thoát như một checked exception, trình biên dịch từ chối lambda ở trên.

### Thử lại với một giao diện hàm có `throws`

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Files;

@FunctionalInterface
interface FileReader {
    String read(Path path) throws IOException;
}

FileReader reader = path -> Files.readString(path);
// HỢP LỆ: FileReader.read cho phép IOException.
~~~

Hai lambda có cùng phần thân, nhưng **khác chữ ký đích**, nên có kết quả kiểm tra khác nhau.

> Quy tắc nhớ nhanh: **Checked exception có thể thoát khỏi thân lambda chỉ khi được phép bởi mệnh đề `throws` của phương thức SAM tương ứng, hoặc đã được xử lý bên trong lambda.** Ngoại lệ không được kiểm tra (*unchecked*) không bị ràng buộc khai báo theo cách đó.

## 2. SAM, functional interface và target typing

**SAM** (*Single Abstract Method*) là phương thức trừu tượng duy nhất về mặt chức năng của một *functional interface*. Lambda không mang một kiểu “hàm độc lập” giống một số ngôn ngữ hàm; nó được chuyển theo một **kiểu đích là giao diện hàm**.

Ví dụ:

~~~java
@FunctionalInterface
interface StringTask {
    String run() throws java.io.IOException;
}
~~~

Giao diện này là một functional interface vì có một phương thức trừu tượng cần hiện thực. `@FunctionalInterface` yêu cầu trình biên dịch xác minh điều kiện ấy; annotation có ích nhưng **không bắt buộc** để dùng một interface làm đích của lambda.

Một biểu thức lambda:

~~~java
StringTask task = () -> "Xin chào";
~~~

được hiểu là một cách hiện thực `run()`. Nếu thân lambda ném `IOException`, điều đó cũng phù hợp với `throws IOException` trên `run`.

### 2.1. Phân biệt kiểu thân lambda và kiểu của phương thức SAM

Xét cùng biểu thức ném ngoại lệ:

~~~java
import java.io.IOException;

@FunctionalInterface
interface ThrowingAction {
    void run() throws IOException;
}

ThrowingAction a = () -> {
    throw new IOException("Không đọc được tệp");
};

// KHÔNG BIÊN DỊCH:
// Runnable b = () -> {
//     throw new IOException("Không đọc được tệp");
// };
~~~

`ThrowingAction.run()` cho phép `IOException`, còn `Runnable.run()` không khai báo checked exception.

Chữ ký của SAM cũng ràng buộc **số lượng tham số, kiểu tham số và kiểu kết quả**. Chẳng hạn, một lambda không đối số không thể được gán trực tiếp cho `Function<Path, String>`, vì `Function.apply` yêu cầu một đối số. Kiểm tra ngoại lệ là **một phần** của kiểm tra tính tương thích lambda, không phải toàn bộ quá trình.

### 2.2. Kiểu đích được xác định bởi ngữ cảnh

~~~java
import java.util.concurrent.Callable;

Callable<String> job = () -> "Đã xong";
Runnable action = () -> System.out.println("Đã chạy");
~~~

Trong biểu thức gán, biến bên trái cung cấp kiểu đích. Kiểu đích còn có thể đến từ **tham số phương thức**, một cast tới functional interface, hoặc các ngữ cảnh khác được Java cho phép.

Vì vậy, không thể chỉ nhìn phần văn bản `() -> ...` và kết luận lambda đó có thể ném checked exception nào. Phải xem **nó đang được dùng ở vị trí đòi giao diện hàm gì**.

### 2.3. `throws` là điều kiện cho phép, không phải lời hứa chắc chắn sẽ ném lỗi

Một lambda không ném checked exception vẫn có thể được gán cho giao diện SAM có `throws IOException`:

~~~java
FileReader constantReader = path -> "Nội dung mặc định";
~~~

`throws IOException` nghĩa là loại lỗi đó **được phép thoát**, không có nghĩa mọi lời gọi đều ném nó. Ngược lại, không khai báo `throws` không có nghĩa hàm không bao giờ thất bại: unchecked exceptions vẫn có thể xảy ra.

## 3. `Runnable` và `Callable`: hai chữ ký, hai hợp đồng lỗi

Hai giao diện chuẩn có vẻ tương tự nhưng khác đáng kể:

~~~java
@FunctionalInterface
interface RunnableLike {
    void run();
}

@FunctionalInterface
interface CallableLike<V> {
    V call() throws Exception;
}
~~~

Đây là các giao diện **mô phỏng chữ ký SAM quan trọng**, không phải định nghĩa mới của `java.lang.Runnable` và `java.util.concurrent.Callable`.

| Giao diện chuẩn | SAM | Kết quả | Checked exception được phép thoát? |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | Không trả giá trị | Không qua chữ ký `run` |
| `Callable<V>` | `V call() throws Exception` | Trả `V` | Có, trong phạm vi `Exception` |
| `Supplier<V>` | `V get()` | Trả `V` | Không qua chữ ký `get` |

Ví dụ với tệp:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

Path path = Path.of("config.txt");

Callable<String> loadCallable =
        () -> Files.readString(path);  // Hợp lệ.

// KHÔNG BIÊN DỊCH:
// Supplier<String> loadSupplier =
//         () -> Files.readString(path);
~~~

`Callable.call` khai báo `throws Exception` nên `IOException`, là một kiểu con của `Exception`, được phép thoát. Tuy nhiên, **hợp đồng `Callable` rộng hơn `throws IOException`**: khi gọi `loadCallable.call()` trực tiếp, Java nhìn thấy khả năng `Exception` nói chung, không chỉ `IOException`.

Nếu một API cần phân biệt rõ lỗi đọc tệp, giao diện tự thiết kế với `throws IOException` có thể chính xác hơn. Nếu cần một tác vụ chạy trong `ExecutorService`, `Callable` là giao diện phù hợp, nhưng phải hiểu cách `Future.get()` gói lỗi qua `ExecutionException` và cơ chế hủy/gián đoạn do executor quản lý.

## 4. Những giao diện trong `java.util.function` thường gặp

Các giao diện chuẩn như `Function`, `Predicate`, `Consumer`, `Supplier`, `BiFunction` và `UnaryOperator` không khai báo checked exception trên SAM chính.

| Giao diện | Chữ ký trừu tượng chính | Ví dụ sử dụng |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | `Stream.map`, `Optional.map` |
| `Predicate<T>` | `boolean test(T value)` | `Stream.filter` |
| `Consumer<T>` | `void accept(T value)` | `forEach` |
| `Supplier<T>` | `T get()` | Tạo giá trị theo yêu cầu |
| `BiFunction<T,U,R>` | `R apply(T left, U right)` | `thenCombine`, `Map.compute` |
| `UnaryOperator<T>` | Kế thừa `T apply(T)` | Biến đổi cùng kiểu |

Do đó, những lời gọi sau **không biên dịch nếu bỏ chú thích**, khi phép đọc có thể ném `IOException`:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<Path> paths = List.of(Path.of("a.txt"), Path.of("b.txt"));

// KHÔNG BIÊN DỊCH:
// List<String> texts = paths.stream()
//         .map(path -> Files.readString(path))
//         .toList();

// KHÔNG BIÊN DỊCH:
// paths.forEach(path -> System.out.println(Files.readString(path)));
~~~

`Stream.map` nhận `Function` và `forEach` nhận `Consumer`; cả hai SAM không có `throws IOException`. Điều này **không có nghĩa Stream cấm I/O** hoặc bảo đảm callback thuần: chỉ là checked `IOException` không được để thoát theo chữ ký ấy.

### Ngoại lệ unchecked vẫn có thể thoát

~~~java
import java.util.function.Function;

Function<Integer, Integer> unsafeInverse = n -> {
    if (n == 0) {
        throw new IllegalArgumentException("Không chấp nhận 0");
    }
    return 100 / n;
};
~~~

`IllegalArgumentException` là `RuntimeException`, không cần khai báo trên `Function.apply`. Một `Function` còn có thể ghi log, đọc đồng hồ hay sửa biến chia sẻ. Vì vậy, **chữ ký không khai báo checked exception không phải chứng nhận hàm thuần, không có lỗi hoặc không có tác dụng phụ**.

## 5. Method reference cũng chịu ràng buộc checked exception

Lambda và *method reference* như `Files::readString` là hai cách đưa hành vi vào ngữ cảnh functional interface. Phương thức được tham chiếu có thể ném checked exception; Java kiểm tra xem đích có cho phép loại ngoại lệ đó hay không.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

@FunctionalInterface
interface PathReader {
    String read(Path path) throws IOException;
}

PathReader good = Files::readString; // Hợp lệ.

// KHÔNG BIÊN DỊCH:
// Function<Path, String> bad = Files::readString;
~~~

Chỉ đổi cú pháp từ lambda sang method reference **không lách được `throws`**.

### Không phải mọi method reference đều ném checked exception

~~~java
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> nameOnly =
        path -> path.getFileName().toString();
~~~

Đoạn mã không gọi API khai báo checked exception, nên phù hợp với `Function<Path,String>` (bỏ qua khả năng lỗi unchecked như `NullPointerException` hoặc các trường hợp đầu vào không có tên). Không nên nhận diện I/O chỉ qua việc đầu vào có kiểu `Path`; phải xem **phép tính thật sự gọi API nào**.

## 6. Cách xử lý thứ nhất: bắt ngoại lệ ngay trong lambda

Nếu API đích đã cố định dùng `Function<T,R>`, ta có thể bắt checked exception bên trong thân lambda:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> readUnchecked = path -> {
    try {
        return Files.readString(path);
    } catch (IOException e) {
        throw new UncheckedIOException(
                "Đọc tệp thất bại: " + path, e);
    }
};
~~~

Bây giờ lambda chỉ để thoát một unchecked exception (`UncheckedIOException`), được phép bởi `Function.apply`. Phần `IOException` gốc được giữ làm `cause`, giúp tầng xử lý lỗi cao hơn biết nguyên nhân.

Điều đã thay đổi là **kênh biểu diễn lỗi trong API**:

~~~text
Path -> String throws IOException
          |
          | Bắt IOException, bọc thành UncheckedIOException
          v
Function<Path,String>
  apply(Path) -> String hoặc ném UncheckedIOException
~~~

Điều **không** thay đổi: thao tác đọc tệp vẫn có I/O và có thể thất bại; việc bọc lỗi không biến nó thành phép tính thuần.

### Những lỗi cần tránh

~~~java
// Sai về ý nghĩa: nuốt lỗi và biến "đọc thất bại" thành nội dung rỗng.
//
// Function<Path, String> wrong = path -> {
//     try {
//         return Files.readString(path);
//     } catch (IOException e) {
//         return "";
//     }
// };
~~~

Nếu nội dung tệp rỗng là giá trị hợp lệ, cách viết trên không phân biệt “tệp rỗng” với “không đọc được”. Việc chọn fallback phải có **hợp đồng nghiệp vụ rõ ràng**, không chỉ nhằm làm biên dịch thành công.

Cũng tránh `throw new RuntimeException(e.getMessage())` vì dễ làm mất loại lỗi và stack trace nguyên gốc. Khi cần bọc, giữ `e` làm `cause`, sử dụng `UncheckedIOException` cho `IOException` nếu phù hợp, hoặc chuyển sang kiểu kết quả có lỗi.

## 7. Cách xử lý thứ hai: định nghĩa `ThrowingFunction<T,R,E>`

Khi muốn **giữ checked exception trong chữ ký**, có thể tạo một functional interface riêng:

~~~java
@FunctionalInterface
interface ThrowingFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}
~~~

`E extends Exception` cho phép biểu diễn loại checked exception cụ thể, ví dụ `IOException`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingFunction<Path, String, IOException> reader =
        Files::readString;

// Lời gọi phải bắt hoặc khai báo IOException.
// String content = reader.apply(Path.of("config.txt"));
~~~

Trong một phương thức khai báo `throws IOException`, ta có thể dùng:

~~~java
static String readWithThrowingFunction(
        Path path
) throws IOException {
    ThrowingFunction<Path, String, IOException> read =
            Files::readString;
    return read.apply(path);
}
~~~

Khác với `Function<Path,String>`, loại lỗi `IOException` hiển thị rõ trong kiểu `ThrowingFunction<Path,String,IOException>`.

### 7.1. Loại ngoại lệ cũng là một phần của chữ ký trừu tượng

Đối với cách sử dụng thông thường, khai báo

~~~java
ThrowingFunction<Path, String, IOException> reader;
~~~

cho biết lời gọi `reader.apply(path)` có thể gây ra một `IOException`, dù implementation cụ thể có thể không ném gì. Nếu chỉ khai báo `ThrowingFunction<Path,String,Exception>`, người gọi phải chuẩn bị cho `Exception` rộng hơn, làm giảm độ chính xác.

Tuy nhiên, kiểu tham số `E` là **hợp đồng kiểm tra tĩnh**, không phải cơ chế cấm callback có tác dụng phụ khác. Bên trong lambda vẫn có thể ghi log, sửa dữ liệu chia sẻ hoặc ném `RuntimeException` mà không bị `E` ngăn cản.

### 7.2. Hợp thành các phép có cùng kiểu lỗi

Có thể viết một hàm bậc cao để nối hai `ThrowingFunction`:

~~~java
static <A, B, C, E extends Exception>
ThrowingFunction<A, C, E> andThenChecked(
        ThrowingFunction<A, B, E> first,
        ThrowingFunction<B, C, E> second
) {
    return input -> second.apply(first.apply(input));
}
~~~

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingFunction<Path, String, IOException> read =
        Files::readString;

ThrowingFunction<String, String, IOException> trim =
        String::trim;

ThrowingFunction<Path, String, IOException> readThenTrim =
        andThenChecked(read, trim);
~~~

`trim` thực tế không khai báo `IOException`; ta vẫn có thể dùng nó trong một functional interface cho phép `IOException` vì `throws` mô tả **khả năng được phép**, không bắt buộc thực tế phải có lỗi.

Mẫu `andThenChecked` giữ nguyên thứ tự: đọc tệp trước, rồi cắt khoảng trắng. Nó bảo toàn loại lỗi `E` chung, nhưng **không giải quyết trực tiếp** trường hợp hai bước có hai checked exception khác nhau, như `IOException` và `SQLException`. Khi đó, ta phải chọn hợp đồng rộng hơn, mô tả nhiều loại lỗi bằng kiểu tổng, hoặc thiết kế combinator thích hợp; Java không có phép hợp nhất hai loại checked exception thành một kiểu union generic tùy ý.

## 8. Cách xử lý thứ ba: adapter từ `ThrowingFunction` sang `Function`

Nhiều thư viện chuẩn không cung cấp overload nhận `ThrowingFunction`. Ta có thể tạo **adapter** cho nhóm lỗi I/O, giữ phần lặp `try/catch` ở một vị trí:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Function;

static <T, R> Function<T, R> uncheckedIO(
        ThrowingFunction<T, R, IOException> operation
) {
    return input -> {
        try {
            return operation.apply(input);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    };
}
~~~

Dùng adapter với Stream:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<Path> paths = List.of(
        Path.of("a.txt"),
        Path.of("b.txt")
);

List<String> contents = paths.stream()
        .map(uncheckedIO(Files::readString))
        .toList();
~~~

**Kết quả thành công** là danh sách nội dung tệp; nếu đọc thất bại, terminal operation như `toList()` có thể kết thúc bằng `UncheckedIOException`. Adapter chỉ làm checked exception thành unchecked exception để đáp ứng `Function`; nó **không đảm bảo đọc được mọi tệp**.

### Adapter không phải cách xử lý lỗi cuối cùng

Khi triển khai API, cần có nơi nhận trách nhiệm xử lý lỗi phù hợp: báo lỗi lên giao diện, retry nếu hợp lệ, dừng một lô xử lý hay ghi sự kiện vận hành. Bọc ngoại lệ chỉ nhằm thay đổi giao diện gọi có thể làm các hàm ở trên **khó biết loại lỗi nào có thể xuất hiện**, do đó cần tài liệu và quy tắc rõ.

Một adapter tổng quát bắt `Exception` rồi ném `RuntimeException` có thể tiện, nhưng cũng dễ che mờ nguồn lỗi, bao trùm nhiều loại thất bại khác nhau và vô tình xử lý sai `InterruptedException`. Không nên bọc `InterruptedException` rồi bỏ qua trạng thái gián đoạn: cần cân nhắc chính sách hủy và khôi phục cờ gián đoạn (`Thread.currentThread().interrupt()`) khi phù hợp.

## 9. Cách xử lý thứ tư: chuyển ngoại lệ thành dữ liệu có kiểu

Trong thiết kế theo phong cách hàm, một hướng khác là **trả kết quả phân biệt thành công và lỗi**, thay vì để ngoại lệ thoát khỏi lời gọi. Ta có thể dùng kiểu `Result<T,E>` tự định nghĩa.

Ví dụ Java 17 trở lên:

~~~java
sealed interface Result<T, E> permits Ok, Err {}

record Ok<T, E>(T value) implements Result<T, E> {}

record Err<T, E>(E error) implements Result<T, E> {}
~~~

Giờ hàm đọc tệp **tự xử lý `IOException`**, rồi biểu diễn lỗi như dữ liệu:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Result<String, IOException> readTextResult(Path path) {
    try {
        return new Ok<>(Files.readString(path));
    } catch (IOException e) {
        return new Err<>(e);
    }
}
~~~

Người gọi thấy ngay hai khả năng trong kiểu `Result<String,IOException>`. Thay vì “phải nhớ bắt lỗi khi gọi”, người đọc cần **xét cả nhánh `Ok` và `Err`** để xử lý kết quả cho đúng.

Một mẫu sử dụng kết quả mà không làm mất lỗi gốc:

~~~java
Result<String, IOException> outcome =
        readTextResult(Path.of("config.txt"));

if (outcome instanceof Ok<?, ?> ok) {
    System.out.println("Đọc thành công: " + ok.value());
} else if (outcome instanceof Err<?, ?> err) {
    System.err.println("Đọc thất bại: " + err.error());
}
~~~

Ở đây `instanceof Ok<?,?>` dùng wildcard vì Java generic type bị xóa ở runtime (*type erasure*). Trong thiết kế thư viện đầy đủ, có thể định nghĩa các phép `map`, `flatMap`, `fold` trên `Result` để giảm việc phân nhánh trực tiếp.

### 9.1. `Result` có phải bảo đảm hàm hoàn toàn không ném lỗi?

Không. Hàm `readTextResult` chỉ bắt **`IOException` được nêu rõ**. Nó vẫn có thể gặp `NullPointerException` nếu truyền `null`, các unchecked exceptions khác hoặc lỗi nghiêm trọng của runtime. `Result<T,E>` nêu hợp đồng cho **những lỗi dự kiến được mô hình hóa**, không thể tự động loại bỏ mọi lỗi của JVM.

### 9.2. Kết hợp các bước có thể thất bại

Nếu bước đọc nội dung trả `Result<String,IOException>`, còn bước parse cấu hình có thể trả `Result<Config, ParseError>`, hệ thống cần một thiết kế lỗi chung đủ để biểu diễn cả hai khả năng; có thể dùng một kiểu tổng như `ConfigError` với hai biến thể. Điều này rõ hơn việc tùy tiện chuyển mọi lỗi thành `null` hoặc chuỗi rỗng.

Đối với các phép kiểm tra độc lập, một Applicative `Validation` có thể **tích lũy nhiều lỗi**; đối với chuỗi mà bước sau phụ thuộc kết quả bước trước, `flatMap` của kiểu `Result` phù hợp để lan truyền lỗi và tiếp tục khi thành công. Các trừu tượng hàm này giúp biểu diễn luồng xử lý, nhưng không tự làm thao tác đọc tệp trở nên thuần.

## 10. Checked exception, lambda và lỗi trong Stream

Với Stream, đoạn pipeline thường **khai báo trước** rồi chỉ chạy khi gọi terminal operation. Xét:

~~~java
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

List<Path> inputs = List.of(Path.of("a.txt"));
Stream<String> pipeline =
        inputs.stream().map(uncheckedIO(java.nio.file.Files::readString));

// Việc đọc được kích hoạt khi tiêu thụ pipeline.
List<String> result = pipeline.toList();
~~~

`map` là phép biến đổi trung gian lười (*intermediate operation*); việc tạo pipeline chưa yêu cầu đọc tất cả tệp. `UncheckedIOException` có thể phát sinh ở **thời điểm tiêu thụ**, không phải ngay khi tạo biểu thức `map`.

Điều này có hai hệ quả:

1. Nếu chỉ đặt `try/catch` quanh **việc dựng Stream** mà không quanh nơi tiêu thụ, có thể bỏ sót thời điểm lỗi xảy ra.
2. Nếu xử lý từng tệp, việc một lỗi làm dừng cả pipeline hay được giữ trong từng phần tử phải được quyết định bởi **hợp đồng kết quả và combinator**.

Ví dụ chuyển lỗi của **từng tệp** thành một `Result`:

~~~java
List<Result<String, IOException>> outcomes =
        inputs.stream()
              .map(path -> readTextResult(path))
              .toList();
~~~

Mỗi tệp được cố gắng đọc và tạo `Ok` hoặc `Err` đối với `IOException`. Đây là một chính sách khác với adapter ném `UncheckedIOException`, vốn có thể làm toàn bộ phép thu thập kết thúc bất thường ở lỗi đầu.

### Không nhầm tính lười với tính thuần

Pipeline Stream có thể được đánh giá lười; nhưng lambda bên trong vẫn có thể gọi I/O, ghi log hoặc sửa biến chia sẻ. **Lazy evaluation chỉ liên quan đến thời điểm tính, không phải việc tính có tác dụng phụ hay không.** Điều này càng quan trọng nếu chuyển pipeline sang `parallelStream()`, vì thứ tự và tính an toàn khi truy cập trạng thái chung có thể thay đổi.

## 11. `CompletableFuture`: checked exception trong callback bất đồng bộ

Các callback của `CompletableFuture` thường dùng các giao diện chuẩn như `Supplier` hoặc `Function`, nên cùng ràng buộc checked exception vẫn áp dụng.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;

// KHÔNG BIÊN DỊCH:
// CompletableFuture<String> future =
//         CompletableFuture.supplyAsync(
//                 () -> Files.readString(Path.of("config.txt")));
~~~

Một cách xử lý là bọc lỗi trong `CompletionException`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

Path path = Path.of("config.txt");

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            try {
                return Files.readString(path);
            } catch (IOException e) {
                throw new CompletionException(e);
            }
        });
~~~

`CompletionException` là unchecked exception và có thể giữ `IOException` làm nguyên nhân. Nếu future hoàn tất lỗi, `future.join()` có thể ném `CompletionException`; người gọi cần xét chuỗi nguyên nhân thay vì giả định `join()` khai báo `IOException`.

### Sự khác biệt giữa chữ ký lỗi và lịch thực thi

- `supplyAsync` thường lập lịch công việc ngay khi được gọi; `CompletableFuture` **không phải mô tả công việc lười** theo nghĩa chỉ bắt đầu khi gọi `join`.
- `thenApply` nhận `Function`, không khai báo checked exception; `thenCompose` dùng `Function<T,CompletionStage<U>>` để xâu chuỗi bước phụ thuộc nhưng cũng không cho checked exception thoát trực tiếp.
- Một callback ném unchecked exception có thể khiến future/giai đoạn phụ thuộc hoàn tất lỗi; kiểu `CompletableFuture<T>` **không mã hóa đầy đủ mọi loại lỗi**.
- Việc hủy future không đảm bảo tự hủy mọi yêu cầu I/O bên dưới. Cần chính sách hủy/timeout riêng của tác vụ và thư viện.

Do đó, chuyển từ lambda đồng bộ sang lambda bất đồng bộ không làm ràng buộc checked exception biến mất; thay vào đó, **ngữ cảnh xử lý và cách nhận lỗi thay đổi**.

## 12. Tài nguyên: `throws` và `try-with-resources` giải quyết hai vấn đề khác nhau

Kiểu `throws IOException` cho biết khả năng xảy ra lỗi đọc, còn quản lý vòng đời nguồn là vấn đề riêng. Ví dụ với `Files.lines`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlankLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
~~~

Khối `try-with-resources` bảo đảm gọi `close()` trên Stream khi rời khối, kể cả khi phép tiêu thụ gặp lỗi. Với `Files.lines`, việc **mở** stream có thể ném checked `IOException`; còn một lỗi I/O xuất hiện **khi đang tiêu thụ stream lười** có thể được báo bằng `UncheckedIOException`.

Đây là hai vấn đề phải phân biệt:

- **Loại lỗi được phép thoát** theo chữ ký hàm và cơ chế exception.
- **Vòng đời tài nguyên**: mở khi nào, dùng ở đâu, đóng khi nào và xử lý lỗi đóng như thế nào.

Nếu trả một Stream dựa trên nguồn ngoài khỏi phạm vi đã đóng nguồn, nơi tiêu thụ có thể thất bại. Chỉ bọc nó trong `Supplier<Stream<String>>` cũng không tạo ra cơ chế tự đóng. API cần quy định người nào sở hữu tài nguyên và phạm vi tiêu thụ phù hợp.

## 13. Checked exception và thiết kế API ở ranh giới tác dụng phụ

Từ góc nhìn lập trình hàm, một thiết kế bền vững thường tách hai lớp:

~~~text
                    Lớp I/O
          Path -> đọc tệp / gọi API
             |     IOException
             v
       Result<RawData, ReadError>
             |
             | Dữ liệu được kiểm tra
             v
                 LÕI THUẦN
        parse -> validate -> transform
             |
             v
      Result<DomainValue, Error>
             |
             v
       Adapter: ghi/hiển thị/trả HTTP
~~~

Đặt phép tính thuần trong các hàm nhỏ giúp ta kiểm thử mà không cần I/O:

~~~java
static String normalizeConfigText(String raw) {
    return raw.strip();
}
~~~

Adapter có hiệu ứng sẽ thực hiện đọc:

~~~java
static Result<String, IOException> loadNormalized(Path path) {
    Result<String, IOException> loaded = readTextResult(path);

    if (loaded instanceof Ok<?, ?> ok) {
        String raw = (String) ok.value();
        return new Ok<>(normalizeConfigText(raw));
    }

    // Chỉ còn trường hợp Err sau khi loại Ok.
    return loaded;
}
~~~

Trong ví dụ Java 17 này, cast xuất hiện do `instanceof` sử dụng wildcard với kiểu generic đã bị xóa. Thư viện `Result` hoàn chỉnh có thể cung cấp phương thức `map` để diễn đạt phép biến đổi thuần mà không cần cast ở mỗi vị trí.

**Giới hạn quan trọng:** `loadNormalized` vẫn **thực hiện I/O**, dù chữ ký trả `Result` và không khai báo `throws IOException`. Việc đưa ngoại lệ thành dữ liệu không tự biến một hàm đọc tệp thành pure function.

## 14. So sánh bốn cách biểu diễn lỗi trong lambda

| Cách tiếp cận | Kiểu / ví dụ | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Bắt tại chỗ | `Function<Path,String>` với `try/catch` | Đơn giản, hợp API chuẩn | Dễ lặp mã hoặc vô tình che lỗi |
| Giao diện `throws` riêng | `ThrowingFunction<Path,String,IOException>` | Giữ loại lỗi ở chữ ký | API chuẩn `Stream.map` không nhận trực tiếp |
| Chuyển sang unchecked | `uncheckedIO(Files::readString)` | Dễ nối với `Function`/Stream | Loại lỗi không còn ràng buộc kiểm tra ở nơi gọi |
| Chuyển thành dữ liệu | `Result<String,IOException>` | Thấy rõ nhánh thành công/thất bại, dễ hợp thành | Cần kiểu và các phép phối hợp; không ngăn unchecked exception |

Không phải mọi dự án đều nên viết một thư viện `ThrowingFunction` hoặc `Result` tổng quát. Đối với một phép đọc đơn giản, `try/catch` với xử lý lỗi rõ ràng có thể tốt nhất. Khi có nhiều pipeline dùng lại, adapter được đặt tên đúng có thể giảm lặp. Khi lỗi là một phần nghiệp vụ cần hiển thị/ghi nhận, `Result` thường rõ ràng hơn.

### Khi hai bước có hai loại checked exception khác nhau

Giả sử đọc tệp gây `IOException`, lưu cơ sở dữ liệu có thể gây `SQLException`. Java cho phép một phương thức khai báo:

~~~java
static void importData(Path source)
        throws java.io.IOException, java.sql.SQLException {
    // read -> parse -> database write
}
~~~

Tuy nhiên, một `ThrowingFunction<T,R,E>` duy nhất với `E extends Exception` không tự giữ được đồng thời hai loại lỗi dưới dạng một **union type** của `E`. Có thể chọn `E = Exception` nhưng mất độ chính xác, hoặc tạo một `ImportError` (kiểu tổng) có các trường hợp lỗi đọc, parse và ghi. Đó là quyết định thiết kế **miền lỗi**, không phải một giới hạn cú pháp của lambda có thể sửa bằng `try/catch` bừa bãi.

## 15. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Lambda không được ném checked exception.” | Được, nếu SAM đích cho phép loại checked exception đó, hoặc lỗi được xử lý bên trong. |
| “Bất kỳ lambda nào có `throws IOException` cũng dùng được với `Function`.” | Không; `Function.apply` không khai báo checked `IOException`. |
| “Đổi `path -> Files.readString(path)` thành `Files::readString` sẽ biên dịch.” | Không nếu kiểu đích vẫn không cho phép `IOException`. |
| “`Callable` và `Runnable` khác nhau chỉ ở giá trị trả về.” | Còn khác ở `throws Exception` trên `Callable.call`. |
| “Dùng `UncheckedIOException` là xử lý xong lỗi.” | Đó là cách **lan truyền lỗi** qua unchecked exception; vẫn cần chính sách xử lý ở nơi phù hợp. |
| “Không có `throws` nghĩa là không có I/O.” | Một hàm có thể làm I/O rồi bắt/bọc lỗi; hoặc có tác dụng phụ không liên quan ngoại lệ. |
| “`Result` làm thao tác đọc tệp trở nên thuần.” | Không; chỉ chuyển lỗi dự kiến thành giá trị kết quả. |
| “`Stream.map` luôn thực thi callback ngay.” | `map` là thao tác trung gian lười; callback thường chạy khi tiêu thụ Stream. |
| “`CompletableFuture` che giấu hoàn toàn lỗi vì chạy bất đồng bộ.” | Lỗi có thể được giữ ở trạng thái hoàn tất lỗi và lộ khi gọi `join/get`. |
| “Bắt `Exception` và trả `null` là đủ.” | Mất nguyên nhân lỗi, trộn lỗi với thiếu giá trị hợp lệ. |
| “Kiểu `ThrowingFunction` đảm bảo callback thuần.” | Chữ ký checked exception không mô tả mọi tác dụng phụ hoặc trạng thái ẩn. |

## 16. Quy trình chọn cách xử lý checked exception trong thiết kế lambda

Khi thấy lỗi biên dịch liên quan `IOException`, `SQLException` hoặc checked exception khác trong lambda, có thể tiến hành theo thứ tự:

1. **Xác định functional interface đích.** API đang yêu cầu `Function`, `Supplier`, `Consumer`, `Callable` hay giao diện tùy biến? Xem chính xác phương thức SAM khai báo `throws` gì.
2. **Phân biệt lỗi dự kiến và lỗi lập trình.** Không nên tự động biến mọi `Exception` thành một thông điệp chung. Lỗi I/O, dữ liệu sai và lỗi lập trình thường cần chính sách khác nhau.
3. **Xem ai phải xử lý lỗi.** Nếu lớp hiện tại có đủ thông tin để sửa hoặc báo lỗi, dùng `try/catch` tại đây. Nếu không, cân nhắc để lỗi đi qua chữ ký `throws` của interface có khả năng biểu đạt.
4. **Nếu phải dùng API chuẩn**, chọn adapter rõ ràng để chuyển checked exception thành unchecked hoặc thành một kiểu kết quả; tài liệu hóa hành vi khi thất bại.
5. **Không mất nguyên nhân gốc.** Nếu bọc exception, giữ `cause`; nếu chuyển sang `Result`, giữ loại lỗi/chi tiết có ích để xử lý.
6. **Kiểm tra thời điểm hiệu ứng xảy ra.** Stream có thể lười; CompletableFuture có thể lập lịch sớm; callback có thể chạy lại, đặc biệt khi retry hoặc có cạnh tranh.
7. **Xác định vòng đời tài nguyên.** Nếu mở file, Stream, socket hay kết nối, việc xử lý exception không thay thế được quy tắc đóng và giải phóng.
8. **Tách nghiệp vụ thuần khỏi I/O.** Lớp biên chịu trách nhiệm gọi thư viện và quản lý lỗi; phần lõi dùng dữ liệu đã có để biến đổi, kiểm tra hoặc tính toán.

## 17. Kiểm thử hành vi lỗi thay vì chỉ kiểm tra code biên dịch

Đối với một adapter `uncheckedIO` hoặc `readTextResult`, nên kiểm tra ít nhất:

- **Tệp tồn tại và đọc được:** dữ liệu có được trả đúng không?
- **Tệp không tồn tại:** trường hợp thất bại có giữ nguyên loại `IOException` hay nguyên nhân gốc?
- **Nội dung rỗng hợp lệ:** có bị nhầm với lỗi đọc không?
- **Pipeline Stream:** lỗi xảy ra tại lúc tiêu thụ có được tầng gọi cuối xử lý đúng không?
- **Bất đồng bộ:** `CompletionException` có giữ cause? Callback có thực thi đúng một lần theo hợp đồng ứng dụng hay có thể bị retry?
- **Tài nguyên:** tệp/Stream có được đóng khi thành công và khi lỗi không?

Ví dụ đơn giản, không cần framework:

~~~java
import java.io.IOException;
import java.nio.file.Path;

Result<String, IOException> outcome =
        readTextResult(Path.of("a-file-that-does-not-exist.txt"));

boolean failedAsExpected = outcome instanceof Err<?, ?>;
System.out.println(failedAsExpected); // true nếu tệp thực sự không tồn tại.
~~~

Đừng dùng một đường dẫn giả định làm bài kiểm thử ổn định trong môi trường nhiều máy; với kiểm thử tự động thực tế, nên tạo tệp tạm bằng API phù hợp rồi chủ động kiểm soát lúc xóa hoặc điều kiện lỗi. Một vài ví dụ chạy đúng không chứng minh mọi nhánh lỗi đều đã được xử lý; cần kiểm thử các trường hợp biên và review chính sách lỗi.

## 18. Bài tập vận dụng

**Bài 1 — dự đoán lỗi biên dịch.** Với `Path path = Path.of("config.txt")`, biểu thức nào biên dịch: (a) `Supplier<String> s = () -> Files.readString(path)`; (b) `Callable<String> c = () -> Files.readString(path)`; (c) `FileReader r = Files::readString`; (d) `Function<Path,String> f = Files::readString`? Giải thích dựa trên `throws` của từng SAM.

**Bài 2 — bắt ngoại lệ đúng cách.** Viết một `Function<Path, String>` đọc tệp bằng `Files.readString` và chuyển `IOException` thành `UncheckedIOException`, giữ `cause`. Vì sao trả `""` khi thất bại có thể che giấu lỗi?

**Bài 3 — giao diện hàm có kiểu lỗi.** Định nghĩa `ThrowingFunction<T,R,E extends Exception>`. Viết một method reference đọc file gán cho `ThrowingFunction<Path,String,IOException>` và giải thích người gọi cần xử lý lỗi thế nào.

**Bài 4 — hợp thành.** Dùng `andThenChecked` để nối `Files::readString` và `String::trim`. Tại sao hàm trim không ném `IOException` vẫn dùng được ở kiểu `ThrowingFunction<String,String,IOException>`?

**Bài 5 — Stream lười.** Tạo một Stream từ danh sách `Path` với `map(uncheckedIO(Files::readString))`. Lỗi I/O thường xảy ra khi dựng Stream hay khi terminal operation tiêu thụ nó? Cần đặt xử lý lỗi ở đâu?

**Bài 6 — chuyển lỗi thành dữ liệu.** Thiết kế `readTextResult(Path): Result<String, IOException>`. So sánh với cách ném `UncheckedIOException`: khác biệt nào hiện diện trong kiểu trả về, và cả hai có còn thực hiện I/O không?

**Bài 7 — CompletableFuture.** Vì sao `supplyAsync(() -> Files.readString(path))` không biên dịch? Hãy bọc lỗi trong `CompletionException` và giải thích điều gì có thể được ném ra khi `join()`.

**Bài 8 — tài nguyên.** Viết hàm đếm các dòng không rỗng từ `Files.lines(path)` bằng `try-with-resources`. Tại sao `throws IOException` vẫn chưa nói hết mọi lỗi có thể phát sinh trong thời gian tiêu thụ Stream?

**Bài 9 — hai kiểu checked exception.** Một pipeline vừa đọc file (`IOException`) vừa ghi cơ sở dữ liệu (`SQLException`). Hãy chọn một trong các thiết kế: khai báo nhiều lỗi, dùng một kiểu lỗi chung, hoặc chuyển sang `Result` có biến thể lỗi. Nêu đánh đổi khi chỉ dùng `throws Exception`.

**Bài 10 — tính thuần.** Cho `Function<Integer,Integer> f = n -> { System.out.println(n); return n * 2; };`. Vì sao `f` biên dịch dù có tác dụng phụ? Định luật hợp thành hàm thuần có thể bị ảnh hưởng thế nào nếu callback ghi log hoặc sửa trạng thái chia sẻ?

**Gợi ý đối chiếu:** Bài 1: (b), (c) hợp lệ; (a), (d) không hợp lệ khi chưa bắt `IOException`. Bài 2: dùng `try/catch(IOException e)` rồi `throw new UncheckedIOException(e)`, không nuốt lỗi. Bài 3: SAM khai báo `throws E`; người gọi bắt hoặc khai báo `IOException`. Bài 4: `throws` cho phép lỗi xảy ra chứ không bắt buộc. Bài 5: `map` thường trì hoãn tới tiêu thụ; xử lý tại ranh giới thực thi. Bài 6: `Result` hiện nhánh lỗi trong kiểu; cả hai vẫn I/O. Bài 7: `Supplier.get` không khai báo checked exception; `join` có thể ném `CompletionException`. Bài 8: stream lười và nguồn cần đóng; lỗi lúc đọc có thể thành `UncheckedIOException`. Bài 9: `throws Exception` đơn giản nhưng mất độ chính xác. Bài 10: `Function` không kiểm tra purity; thao tác phụ có thể làm hai cách viết tương đương về giá trị khác quan sát.

---

**Ghi nhớ:** Trong Java, **lambda được kiểm tra checked exception theo phương thức trừu tượng duy nhất của functional interface đích**, không chỉ theo phần thân lambda. `Function`, `Supplier`, `Consumer` thường không cho checked exception thoát trực tiếp, trong khi `Callable` hoặc một giao diện `ThrowingFunction` có thể cho phép. Khi phải ghép với API chuẩn, hãy quyết định rõ cách bắt, bọc hoặc chuyển lỗi thành `Result`, bảo toàn nguyên nhân gốc và xử lý ở đúng ranh giới. **Mô tả ngoại lệ trong kiểu không tự bảo đảm tính thuần**: I/O, trạng thái, thời điểm đánh giá và vòng đời tài nguyên vẫn là những quyết định thiết kế riêng.
