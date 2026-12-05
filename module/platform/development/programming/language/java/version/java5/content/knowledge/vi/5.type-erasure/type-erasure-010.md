# Giới hạn lớp generic liên quan đến `Throwable`

## 1. Vì sao Java không cho khai báo exception class generic?

**Type erasure (xóa kiểu)** là cơ chế nền tảng của generics từ **Java 5**: trình biên dịch sử dụng tham số kiểu để kiểm tra mã nguồn, sau đó phần lớn thông tin kiểu generic không còn là kiểu được phân biệt độc lập tại runtime. Điều này giúp Java duy trì tương thích với hệ thống lớp và bytecode đã có trước Java 5, nhưng kéo theo những giới hạn nhất định.

Một giới hạn quan trọng: **lớp generic không được là lớp con trực tiếp hoặc gián tiếp của `java.lang.Throwable`**. Quy tắc áp dụng cho cả exception có kiểm tra (*checked exception*) lẫn exception không cần khai báo bắt buộc (*unchecked exception*).

```java
// Không biên dịch: generic class không được extends Throwable.
class DataException<T> extends Exception {
    private final T data;

    DataException(T data) {
        this.data = data;
    }
}

// Cũng không biên dịch:
class ServiceFailure<T> extends RuntimeException {
}
```

Java xử lý `catch` dựa trên **lớp thực của đối tượng exception tại runtime**. Một lớp exception tham số hóa như `DataException<String>` và `DataException<Integer>` sẽ không trở thành hai lớp runtime khác nhau sau xóa kiểu. Vì vậy, cơ chế bắt exception không thể phân biệt chúng theo đối số kiểu `String` hay `Integer`.

Điểm cần nắm chắc là **phạm vi của quy tắc cấm**:

- Không được khai báo **bản thân một lớp là generic** rồi cho nó kế thừa `Throwable`/`Exception`/`RuntimeException`/`Error`.
- Vẫn được khai báo **lớp exception không generic**, có constructor và phương thức thông thường hoặc **phương thức generic** khi thực sự có ích.
- Vẫn được dùng một subtype của `Throwable` làm **đối số kiểu** trong collection, lớp chứa dữ liệu hoặc phương thức generic.
- Vẫn được viết `throws E` và `throw error` khi `E` là tham số kiểu thích hợp có giới hạn trên là `Throwable`; riêng `catch (E error)` bị cấm.

Bài học tập trung vào các quy tắc vẫn áp dụng trong Java hiện đại và cách thiết kế API an toàn kiểu. Không cần dùng cách lách quy tắc dựa vào raw type hay ép kiểu không kiểm tra.

## 2. Nhắc lại hệ phân cấp `Throwable` và checked exceptions

`Throwable` là lớp gốc của những đối tượng có thể được Java ném bằng `throw` và xử lý trong `catch`. Hai nhánh quen thuộc là `Exception` và `Error`:

```text
java.lang.Throwable
  ├── java.lang.Error
  │     └── ... (unchecked)
  └── java.lang.Exception
        ├── java.lang.RuntimeException
        │     └── ... (unchecked)
        └── ... (checked, ví dụ IOException, SQLException)
```

| Nhóm | Ví dụ | Kiểm tra ở thời điểm biên dịch |
| --- | --- | --- |
| **Checked exception** | `IOException`, `SQLException`, subclass thích hợp của `Exception` | Phải được bắt hoặc khai báo trong `throws` khi có khả năng phát sinh. |
| **Unchecked exception** | `RuntimeException` và các subclass, `Error` và các subclass | Không bắt buộc phải khai báo hoặc bắt theo cơ chế kiểm tra checked exceptions. |
| **Generic type liên quan** | `List<IOException>`, `Class<? extends Throwable>` | Hợp lệ nếu kiểu generic sử dụng đúng, vì bản thân `List` và `Class` không là exception class. |

Chính xác hơn, các subtype của `Throwable` **không** thuộc `RuntimeException` hoặc `Error` được xem là checked exception; một lớp kế thừa trực tiếp `Throwable` cũng sẽ chịu cơ chế checked exception. Trong thiết kế ứng dụng thông thường, nên tạo checked exception bằng cách kế thừa `Exception` và tạo unchecked exception theo `RuntimeException` khi phù hợp với hợp đồng lỗi.

Sự khác biệt checked/unchecked **không làm thay đổi lệnh cấm generic Throwable**:

```java
// Sai: generic checked exception.
class CheckedFailure<T> extends Exception { }

// Sai: generic unchecked exception.
class UncheckedFailure<T> extends RuntimeException { }

// Sai: generic class kế thừa gián tiếp Throwable.
class BaseFailure extends Exception { }
class DetailedFailure<T> extends BaseFailure { }
```

Trường hợp cuối vẫn bị cấm vì `DetailedFailure<T>` là **lớp con gián tiếp của `Throwable`**.

## 3. Mối liên hệ với type erasure và cơ chế `catch`

### 3.1. Cơ chế xóa kiểu hoạt động thế nào?

Xét một generic class hợp lệ:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T getValue() {
        return value;
    }
}

Box<String> text = new Box<String>("hello");
Box<Integer> count = new Box<Integer>(42);
```

Tại runtime, `Box<String>` và `Box<Integer>` **cùng dựa trên một lớp `Box`**; không có hai lớp JVM riêng biệt tương ứng với hai chuyên biệt hóa. Với tham số kiểu `T` không có giới hạn tường minh, erasure của `T` là `Object`. Trình biên dịch chèn các phép chuyển kiểu cần thiết ở vị trí sử dụng khi áp dụng generics.

```java
// Hai biểu thức class sau có cùng kết quả:
System.out.println(text.getClass() == count.getClass()); // true
```

**Lưu ý:** Một phần khai báo generic có thể vẫn xuất hiện trong metadata mà reflection đọc được; điều đó **không tạo ra các runtime class riêng** cho `Box<String>` và `Box<Integer>`. Type erasure không có nghĩa JVM hoàn toàn không bao giờ lưu metadata về generic signature.

### 3.2. Vì sao điều này đặc biệt quan trọng với exception?

Java dùng kiểu lớp exception cụ thể để xác định nhánh `catch`:

```java
try {
    throw new java.io.IOException("Không đọc được tệp");
} catch (java.io.IOException ex) {
    System.out.println("Lỗi I/O: " + ex.getMessage());
} catch (Exception ex) {
    System.out.println("Lỗi khác: " + ex.getMessage());
}
```

`catch (IOException ex)` kiểm tra **kiểu lớp thực** của exception được ném. Nếu Java cho phép exception generic, ý tưởng sau sẽ không có đủ thông tin runtime để làm việc như hai kiểu exception riêng biệt:

```java
// Ví dụ GIẢ ĐỊNH, toàn bộ kiểu DataException<T> đã bị Java cấm:
// try {
//     ...
// } catch (DataException<String> ex) {
//     ...
// } catch (DataException<Integer> ex) {
//     ...
// }
```

Hai đối số kiểu trong ví dụ giả định không tạo ra hai lớp runtime khác nhau để `catch` lựa chọn. Quy tắc trong Java Language Specification **cấm lớp generic kế thừa `Throwable` ngay từ khi khai báo**, thay vì để ứng dụng tạo ra trường hợp phân biệt exception theo kiểu không bảo đảm an toàn.

## 4. Các quy tắc cú pháp: việc nào bị cấm, việc nào hợp lệ?

| Mã hoặc cấu trúc | Có hợp lệ? | Lý do |
| --- | --- | --- |
| `class MyException<T> extends Exception` | **Không** | Một generic class không được là subclass của `Throwable`. |
| `class MyError<T> extends Error` | **Không** | Lệnh cấm cũng áp dụng cho nhánh `Error`. |
| `class MyException extends Exception` | **Có** | Exception class không generic. |
| `class Container<E extends Exception>` | **Có** | `Container` là lớp generic thông thường; tham số `E` chỉ bị ràng buộc kiểu. |
| `List<IOException> errors` | **Có** | Danh sách generic chứa exception như dữ liệu. |
| `Class<? extends Throwable> kind` | **Có** | Token mô tả một lớp con của `Throwable`. |
| `catch (E ex)` với `<E extends Exception>` | **Không** | Tham số kiểu không được dùng làm kiểu của tham số `catch`. |
| `catch (IOException ex)` | **Có** | `IOException` là lớp exception cụ thể. |
| `<E extends Exception> void fail(E ex) throws E` | **Có** | Type variable được phép trong `throws` nếu có giới hạn thích hợp. |
| `throw ex;` khi biến `ex` có kiểu `E extends Throwable` | **Có** | Ném đối tượng exception thực sự; vẫn chịu luật checked exception. |
| `new E()` với `E extends Exception` | **Không** | Không thể tạo đối tượng trực tiếp từ type variable sau xóa kiểu. |

Thứ cần phân biệt là **generic exception class** và **exception được truyền dưới dạng một giá trị có kiểu generic**. Cái đầu không hợp lệ; cái sau là kỹ thuật hợp lệ, hữu ích và được Java 5 hỗ trợ.

## 5. `catch (E ex)` bị cấm, kể cả khi `E extends Exception`

Type variable như `E` không đại diện cho một lớp exception runtime cụ thể để cơ chế `catch` sử dụng. Vì vậy, đoạn sau không thể biên dịch:

```java
// Đoạn CỐ Ý SAI: không dùng nguyên văn trong ứng dụng.
public static <E extends Exception> void handle(E failure) throws E {
    try {
        throw failure;
    } catch (E ex) { // Lỗi: không được catch bằng type variable.
        System.out.println(ex.getMessage());
    }
}
```

Thay vào đó, hãy bắt một **lớp exception cụ thể** hoặc một lớp cha phù hợp:

```java
public static <E extends Exception> void logAsException(E failure) {
    try {
        throw failure;
    } catch (Exception ex) {
        System.out.println("Lỗi: " + ex.getMessage());
    }
}
```

Ở đây `catch (Exception ex)` hợp lệ vì `Exception` là lớp cụ thể mà JVM nhận biết. Trong thân `catch`, kiểu tĩnh của `ex` là `Exception`; nếu cần phân biệt subclass cụ thể, có thể dùng các nhánh `catch` tường minh, `instanceof` với một lớp cụ thể, hoặc `Class<E>` khi cần truyền kiểu vào phương thức tổng quát.

**Không nên diễn giải `catch (Exception ex)` như một cách giữ lại kiểu `E`**: nó đã chuyển về cách xử lý chung cho `Exception`. Nếu mục tiêu là **bảo toàn checked exception type** cho phía gọi, hãy cân nhắc kỹ thuật `throws E` dưới đây.

## 6. Ngoại lệ quan trọng: `throws E` với giới hạn `Throwable` là hợp lệ

Java **cho phép tham số kiểu trong mệnh đề `throws`**, miễn là kiểu được khai báo phù hợp. Đây là kỹ thuật giúp một phương thức tổng quát biểu diễn rằng **nó có thể ném lại đúng kiểu exception mà phía gọi cung cấp**.

### 6.1. Generic method ném exception được truyền vào

```java
import java.io.IOException;

public final class CheckedFailureDemo {
    private CheckedFailureDemo() {
    }

    public static <E extends Exception> void require(
            boolean valid, E failure) throws E {
        if (!valid) {
            throw failure;
        }
    }

    public static void main(String[] args) {
        try {
            require(false, new IOException("Dữ liệu đầu vào không hợp lệ"));
        } catch (IOException ex) {
            System.out.println("Đã bắt IOException: " + ex.getMessage());
        }
    }
}
```

Đoạn mã sử dụng các khả năng có từ Java 5: generics, checked exception, `throws`, kiểu `IOException` và type inference trong lời gọi generic method. Trình biên dịch suy luận `E` từ đối tượng `IOException` được truyền vào. **Không có exception class generic nào được khai báo**; đối tượng thực sự được ném vẫn là `IOException`.

So sánh hai chữ ký:

```java
// Thông tin exception ở API rộng: phía gọi phải xét Exception.
public static void failGeneral(Exception e) throws Exception {
    throw e;
}

// Thông tin kiểu được liên kết qua tham số kiểu E.
public static <E extends Exception> void failExact(E e) throws E {
    throw e;
}
```

Lời gọi `failExact(new IOException(...))` có thể được kiểm tra và xử lý ở phía gọi theo `IOException`, còn phương thức `failGeneral` khai báo `throws Exception` rộng hơn. Khả năng này thích hợp với các tiện ích **ném lại hoặc chuyển tiếp** một exception đã được tạo; tránh thêm tham số kiểu khi không có lợi ích về hợp đồng kiểu.

### 6.2. Generic class có tham số kiểu exception cũng hợp lệ, miễn không kế thừa `Throwable`

```java
public final class FailureForwarder<E extends Exception> {
    private final E failure;

    public FailureForwarder(E failure) {
        this.failure = failure;
    }

    public void forward() throws E {
        throw failure;
    }
}
```

Đây là **một lớp generic bình thường** với tham số `E` bị ràng buộc là subtype của `Exception`; bản thân `FailureForwarder<E>` không phải `Throwable`. Ví dụ sử dụng:

```java
FailureForwarder<java.io.IOException> forwarder =
        new FailureForwarder<java.io.IOException>(
                new java.io.IOException("Không đọc được dữ liệu"));
try {
    forwarder.forward();
} catch (java.io.IOException ex) {
    System.out.println(ex.getMessage());
}
```

Nếu thay khai báo bằng `class FailureForwarder<E extends Exception> extends Exception` thì nó **không biên dịch**, vì khi đó một generic class trực tiếp là subclass của `Throwable`.

### 6.3. `E extends Throwable` có được không?

Có. Dạng tổng quát hơn cũng hợp lệ:

```java
public static <E extends Throwable> void rethrow(E failure) throws E {
    throw failure;
}
```

`E extends Throwable` bao gồm nhiều dạng throwable, kể cả `Error`; `E extends Exception` thường diễn đạt mục đích **xử lý exception ở tầng ứng dụng** rõ ràng hơn. Khi viết API, nên chọn giới hạn hẹp nhất phục vụ trường hợp sử dụng.

Không nhầm `throws E` hợp lệ với `catch (E e)` không hợp lệ: `throws` mô tả **hợp đồng exception ở thời điểm biên dịch**, còn `catch` cần kiểu lớp xác định để so khớp exception tại runtime.

## 7. Những cách thiết kế hợp lệ thay cho generic exception class

### 7.1. Dùng exception class không generic, giữ thông tin bằng trường dữ liệu thích hợp

Nếu ứng dụng cần thông báo lỗi cụ thể, hãy tạo subclass không generic của `Exception` hoặc `RuntimeException`:

```java
public final class ValidationFailure extends Exception {
    private static final long serialVersionUID = 1L;
    private final String fieldName;

    public ValidationFailure(String fieldName, String message, Throwable cause) {
        super(message, cause);
        this.fieldName = fieldName;
    }

    public String getFieldName() {
        return fieldName;
    }
}
```

Ví dụ:

```java
try {
    throw new ValidationFailure(
            "email",
            "Địa chỉ email không hợp lệ",
            new IllegalArgumentException("Thiếu ký tự @"));
} catch (ValidationFailure ex) {
    System.out.println("Trường: " + ex.getFieldName());
    System.out.println("Nguyên nhân: " + ex.getCause().getMessage());
}
```

Tất cả phần cú pháp ở ví dụ này đều dùng được với Java 5. Việc truyền `cause` qua constructor `super(message, cause)` giúp duy trì **chuỗi nguyên nhân** để ghi log hoặc chẩn đoán lỗi. Tránh thay cause bằng chuỗi nếu cần giữ stack trace và thông tin gốc.

**Nguyên tắc:** Kiểu exception xác định nhánh `catch`; dữ liệu ngữ cảnh có thể được lưu bằng trường có kiểu cụ thể. Đừng dùng một generic type parameter cho exception class để thay thế việc thiết kế những trường ngữ cảnh cần thiết.

### 7.2. Để generic nằm ở kiểu dữ liệu kết quả, không nằm ở exception

Một bài toán khác là muốn mô tả “kết quả có kiểu `T`, hoặc có lỗi”. Khi đó generic nên nằm ở **kiểu chứa kết quả**, bởi lớp chứa không cần kế thừa `Throwable`:

```java
public final class Result<T> {
    private final T value;
    private final Throwable failure;

    private Result(T value, Throwable failure) {
        this.value = value;
        this.failure = failure;
    }

    public static <T> Result<T> success(T value) {
        return new Result<T>(value, null);
    }

    public static <T> Result<T> failed(Throwable failure) {
        if (failure == null) {
            throw new IllegalArgumentException("failure không được null");
        }
        return new Result<T>(null, failure);
    }

    public boolean isSuccess() {
        return failure == null;
    }

    public T getValue() {
        if (!isSuccess()) {
            throw new IllegalStateException("Không có giá trị thành công", failure);
        }
        return value;
    }

    public Throwable getFailure() {
        return failure;
    }
}
```

Ví dụ gọi theo cú pháp Java 5:

```java
Result<String> ok = Result.<String>success("Đã xử lý");
Result<String> error = Result.<String>failed(
        new java.io.IOException("Không kết nối được"));

System.out.println(ok.getValue());               // Đã xử lý
System.out.println(error.isSuccess());            // false
System.out.println(error.getFailure().getClass()); // class java.io.IOException
```

`Result<T>` **là generic class hợp lệ** vì nó không kế thừa `Throwable`. `Throwable` chỉ là kiểu của một **trường dữ liệu**, giữ lại đối tượng lỗi và cause thực tế. Ví dụ này là một mô hình tối giản để hiểu giới hạn của ngôn ngữ, không mặc nhiên là thiết kế Result tối ưu cho mọi dự án: trong ứng dụng thực, cần quy định rõ ý nghĩa của `null`, lỗi có kiểm tra, khả năng retry và cách các tầng phần mềm xử lý kết quả.

### 7.3. Dùng `Class<E>` khi cần xác định loại exception ở runtime

Do type erasure, không thể kiểm tra `instanceof E` với một type variable `E`. Thay vào đó, truyền **class token** và dùng `Class.isInstance`/`Class.cast`:

```java
import java.io.IOException;

public final class ExceptionMatcher {
    private ExceptionMatcher() {
    }

    public static <E extends Throwable> E asType(
            Throwable error, Class<E> expectedType) {
        if (expectedType.isInstance(error)) {
            return expectedType.cast(error);
        }
        return null;
    }

    public static void main(String[] args) {
        Throwable actual = new IOException("Tệp không tồn tại");
        IOException io = asType(actual, IOException.class);

        if (io != null) {
            System.out.println(io.getMessage());
        }
    }
}
```

`Class<E>` giữ thông tin về **lớp runtime được truyền vào** (ví dụ `IOException.class`), giúp kiểm tra và cast có kiểm soát. Nó **không** làm cho `E` trong generic code trở thành kiểu có thể viết trong `catch (E e)`. Hợp đồng `asType` ở đây là trả về `null` khi kiểu không khớp, nên phía gọi phải kiểm tra.

## 8. Bảng phân biệt các giới hạn thường bị nhầm lẫn

| Nhận định | Đánh giá đúng |
| --- | --- |
| “Generics không được dùng cùng `Throwable`.” | **Sai.** `List<Exception>`, `Class<? extends Throwable>`, `<E extends Exception>` đều hợp lệ. |
| “Không được tạo `class Failure<T> extends Exception`.” | **Đúng.** Generic subclass trực tiếp hoặc gián tiếp của `Throwable` bị cấm. |
| “Đổi từ `Exception` sang `RuntimeException` thì generic exception sẽ hợp lệ.” | **Sai.** `RuntimeException` vẫn là subclass của `Throwable`. |
| “`catch (E e)` hợp lệ nếu `E extends Exception`.” | **Sai.** Kiểu tham số `catch` không thể là type variable. |
| “`throws E` cũng luôn bị cấm.” | **Sai.** `<E extends Throwable> void f(E error) throws E` là cú pháp hợp lệ. |
| “`throw error` với `error` có kiểu `E extends Throwable` là hợp lệ.” | **Đúng**, nếu phương thức đáp ứng quy tắc checked exceptions, ví dụ khai báo `throws E`. |
| “`new E()` hợp lệ nếu `E extends Exception`.” | **Sai.** Không thể khởi tạo type variable bằng `new` trực tiếp. |
| “`catch (Exception e)` có thể bắt một đối tượng `IOException`.” | **Đúng.** Runtime so khớp theo phân cấp lớp, nhưng biến `e` có kiểu tĩnh `Exception`. |
| “Generic class có thể chứa field `E extends Exception` rồi `throws E`.” | **Đúng**, nếu chính generic class không kế thừa `Throwable`. |
| “Mọi thông tin generic đều bị xóa hoàn toàn khỏi mọi metadata.” | **Không chính xác.** Reflection có thể thấy generic signature ở khai báo; việc này không tạo lớp runtime riêng cho từng type argument. |

## 9. Cần chú ý gì khi biên dịch và kiểm tra lỗi?

### 9.1. Lỗi là ở khai báo loại exception

```java
// Sai ngay tại khai báo class:
class ApiException<T> extends Exception {
    ApiException(String message) {
        super(message);
    }
}
```

Không có cast, `@SuppressWarnings("unchecked")` hay thay tham số kiểu bằng wildcard nào có thể biến một generic subclass của `Throwable` thành hợp lệ. **Sửa ở mô hình kiểu**: bỏ `<T>` khỏi chính exception class, hoặc chuyển dữ liệu generic sang một lớp chứa/đối tượng riêng.

### 9.2. Lỗi `catch` bằng type variable

```java
// Sai:
// static <E extends Exception> void demo(E e) {
//     try { throw e; }
//     catch (E caught) { /* ... */ }
// }
```

Giải pháp phụ thuộc mục tiêu:

- Nếu muốn **bắt và xử lý** lỗi đã biết, dùng kiểu exception cụ thể (ví dụ `IOException`) hoặc superclass phù hợp (ví dụ `Exception`).
- Nếu muốn **truyền tiếp đúng kiểu lỗi**, dùng `throws E` với `throw failure` thay cho cố bắt bằng `E`.
- Nếu muốn **phân loại runtime theo tham số truyền vào**, dùng `Class<E>` với `isInstance`/`cast`.

### 9.3. Cạm bẫy khi coi type erasure là “không còn kiểm tra gì”

Type erasure **không** đồng nghĩa generics không hữu ích. Trình biên dịch vẫn kiểm tra những điều sau:

```java
java.util.List<java.io.IOException> errors =
        new java.util.ArrayList<java.io.IOException>();
errors.add(new java.io.IOException("Đã xảy ra lỗi"));

// Không biên dịch: IllegalArgumentException không phải IOException.
// errors.add(new IllegalArgumentException("Sai dữ liệu"));
```

Phần kiểm tra kiểu generic diễn ra ở **compile time**; còn `catch` làm việc với lớp exception **runtime**. Hiểu rõ sự phân chia trách nhiệm này giúp tránh thiết kế API đòi hành vi mà Java không thể bảo đảm.

### 9.4. Khi nào dùng checked exception, khi nào dùng unchecked exception?

Quyết định này phụ thuộc hợp đồng API và cách phía gọi khôi phục lỗi, **không phụ thuộc generics**:

- Checked exception (ví dụ `IOException`): phía gọi phải giải quyết rõ bằng `catch` hoặc `throws`; hữu ích khi lỗi là một tình huống dự kiến mà phía gọi cần xử lý.
- Unchecked exception (ví dụ `IllegalArgumentException`): phù hợp với việc báo vi phạm tiền điều kiện hoặc lỗi lập trình theo hợp đồng API.
- Không lạm dụng `Error` cho lỗi nghiệp vụ; nhóm này thường dùng cho các vấn đề nghiêm trọng của runtime.

Trong cả ba trường hợp, **exception class cụ thể vẫn phải là lớp không generic**.

## 10. Thực hành áp dụng

### Bài 1 — Phát hiện khai báo không hợp lệ

Cho các khai báo:

```java
// A
class StorageException extends Exception { }

// B
class StorageException2<T> extends Exception { }

// C
class ErrorBag<T extends Throwable> {
    private T failure;
}

// D
class RuntimeFailure<T> extends RuntimeException { }
```

**Đáp án:** A và C hợp lệ. B và D không hợp lệ vì chúng là generic subclass của `Throwable`. Ở C, tham số `T` chỉ giới hạn kiểu của trường `failure`; `ErrorBag` không phải exception class.

### Bài 2 — Sửa `catch (E ex)`

Đoạn sau sai ở đâu?

```java
// Sai:
// public static <E extends Exception> void forward(E failure) {
//     try {
//         throw failure;
//     } catch (E ex) {
//         System.out.println(ex.getMessage());
//     }
// }
```

Nếu mục tiêu là ném tiếp và để phía gọi bắt kiểu cụ thể, cách sửa gọn và an toàn là:

```java
public static <E extends Exception> void forward(E failure) throws E {
    throw failure;
}
```

Nếu mục tiêu là ghi log tại chỗ, có thể bắt `Exception` rồi xử lý phù hợp, như ví dụ `logAsException` ở trên.

### Bài 3 — Giữ đúng kiểu checked exception

Tạo hàm kiểm tra điều kiện và ném đối tượng exception được cung cấp. Kết quả:

```java
public static <E extends Exception> void check(boolean condition, E failure)
        throws E {
    if (!condition) {
        throw failure;
    }
}

try {
    check(false, new java.io.IOException("Không tìm thấy bản ghi"));
} catch (java.io.IOException ex) {
    System.out.println("Xử lý lỗi I/O: " + ex.getMessage());
}
```

Điểm quan trọng là `E` liên kết **kiểu tham số `failure`** với **kiểu khai báo `throws E`**. Exception thực sự được ném vẫn là lớp không generic `IOException`.

### Bài 4 — Chọn cách lưu dữ liệu gắn với lỗi

Yêu cầu: kết quả có thể chứa một `String` khi thành công hoặc một `IOException` khi thất bại. Hai hướng sau, hướng nào hợp lệ?

```java
// Sai: generic subclass của Throwable.
// class ResultException<T> extends Exception { ... }

// Đúng: kiểu kết quả là generic class thông thường.
Result<String> failed = Result.<String>failed(
        new java.io.IOException("Đọc dữ liệu thất bại"));
```

**Đáp án:** Dùng `Result<T>` như một lớp chứa dữ liệu thông thường. Nếu nghiệp vụ cần phát sinh exception, dùng `IOException` hoặc một exception class **không generic** và quản lý chuỗi nguyên nhân qua `getCause()`.

### Câu hỏi tự kiểm tra

1. Vì sao `class MyException<T> extends Exception` không hợp lệ? — Vì Java cấm generic class là subclass của `Throwable`, liên quan cơ chế xóa kiểu và xử lý `catch`.
2. `class Cache<E extends Throwable>` có bị cấm không? — Không, nếu `Cache` không kế thừa `Throwable`.
3. Có thể viết `catch (E ex)` khi `E extends IOException` không? — Không; tham số kiểu không phải lớp exception cụ thể dùng được trong `catch`.
4. Có thể viết `throws E` và `throw failure` khi `E extends Exception` không? — Có, với khai báo và lời gọi hợp lệ.
5. `Class<E>` có thể thay thế trực tiếp `catch (E ex)` không? — Không; nó chỉ giúp kiểm tra/cast có kiểm soát qua `isInstance` và `cast`.
6. Một exception subclass không generic có thể giữ `Throwable cause` không? — Có; dùng constructor phù hợp để duy trì thông tin nguyên nhân.

## 11. Áp dụng vào Java hiện đại

Các hạn chế liên quan đến `Throwable` là **quy tắc ngôn ngữ vẫn còn hiệu lực**, không phải những API lỗi thời cần loại bỏ. Việc học generics từ Java 5 giúp bạn:

1. **Thiết kế exception hierarchy đúng:** Lớp error/exception không generic, tên và thông tin lỗi rõ ràng, có cause khi cần.
2. **Bảo toàn hợp đồng checked exception:** Dùng `<E extends Exception> ... throws E` trong những API thật sự cần truyền tiếp kiểu lỗi từ phía gọi.
3. **Sử dụng generics cho dữ liệu:** Dùng `Result<T>`, `List<? extends Throwable>` hoặc `Class<E>` đúng nhiệm vụ, thay vì cố đưa tham số kiểu lên exception class.
4. **Dựa vào trình biên dịch:** Không ép kiểu không kiểm tra để né hạn chế generic; hiểu sự khác biệt giữa thông tin kiểu tại compile time và nhận dạng lớp tại runtime.

Java 7 có multi-catch; Java 8 bổ sung lambda và `java.util.function.Supplier`; các phiên bản mới có thêm nhiều công cụ xây dựng API. Chúng **không** cho phép `class E<T> extends Throwable` hoặc `catch (T e)`. Khi cần deferred exception creation trên Java 8+, có thể truyền `Supplier<? extends E>` vào một generic method thay vì tạo sẵn đối tượng exception:

```java
// Java 8+ (vì sử dụng Supplier và lambda).
public static <E extends Exception> void require(
        boolean valid, java.util.function.Supplier<? extends E> failureFactory)
        throws E {
    if (!valid) {
        throw failureFactory.get();
    }
}

// Ví dụ gọi:
// require(false, () -> new java.io.IOException("Sai cấu hình"));
```

Đây là **generic method ném subtype của `Exception`**, hoàn toàn khác với generic exception class bị cấm. Với các ví dụ trong bài, chỉ khi cần mô tả một khả năng được bổ sung ở phiên bản mới mới dùng API của bản Java sau; các nguyên tắc ngôn ngữ về `Throwable`, generics, `throws E` và type erasure vẫn áp dụng trên Java hiện đại.

## Tài liệu chuẩn để đối chiếu

1. [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html): mục “Cannot Create, Catch, or Throw Objects of Parameterized Types”; nêu giới hạn với generic subclasses của `Throwable`, `catch` và khả năng `throws T`.
2. [Java Language Specification — Mục 8.1.2: Generic Classes and Type Parameters](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.1.2): quy tắc khai báo generic class, gồm giới hạn liên quan `Throwable`.
3. [Java Language Specification — Mục 8.4.6: Method Throws](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.4.6): điều kiện hợp lệ của kiểu xuất hiện trong mệnh đề `throws`.
4. [Java Language Specification — Mục 4.6: Type Erasure](https://docs.oracle.com/javase/specs/jls/se21/html/jls-4.html#jls-4.6): cách xóa kiểu đối với tham số kiểu generic.
5. [Java Language Specification — Mục 14.20: The try Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20) và [Chương 11: Exceptions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-11.html): cơ chế `catch`, phân loại và kiểm tra exception.
