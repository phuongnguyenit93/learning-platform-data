# Hợp đồng dùng kết quả trả về và đóng tài nguyên

Một phương thức Java có thể thực thi thành công nhưng chương trình vẫn sai vì **người gọi bỏ qua giá trị trả về**. Ví dụ, `String.trim()` không sửa chuỗi gốc, mà trả một `String` mới; nếu bỏ kết quả, thao tác chuẩn hóa dự kiến không xảy ra. Ở chiều ngược lại, một phương thức có thể trả về `InputStream` hay `Stream<Path>` mà caller phải **đóng đúng thời điểm**. Nếu không biết bên nào sở hữu tài nguyên, static analyzer khó phân biệt resource leak với việc bàn giao hợp lệ.

Đó là hai loại **hợp đồng sử dụng API** (*API usage contracts*) quan trọng trong chương **Hợp đồng và annotation** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài này giải thích ý nghĩa của **phải sử dụng kết quả trả về**, **phải đóng tài nguyên**, **quyền sở hữu tài nguyên**, cách biểu diễn hợp đồng bằng annotation/Javadoc, và cách static analyzer suy luận qua luồng điều khiển, luồng dữ liệu, heap, lời gọi liên phương thức để tìm lỗi. Kiến thức cũng giúp đọc cảnh báo, nhận diện false positive và đưa kiểm tra vào IDE, build, CI.

## Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **giá trị trả về bắt buộc phải được quan tâm** với **giá trị trả về có thể bỏ qua có chủ đích**.
2. Hiểu vai trò các annotation như `@CheckReturnValue`, `@CanIgnoreReturnValue` và `@MustBeClosed` trong một số hệ sinh thái công cụ Java; phân biệt annotation với bảo đảm tự động của ngôn ngữ.
3. Viết API rõ **ai sở hữu** đối tượng `AutoCloseable` và ở đâu tài nguyên phải được đóng.
4. Phân tích đường bình thường và đường ngoại lệ của `try-with-resources`, `return`, `throw`, `catch` và `finally`.
5. Dùng mô hình trạng thái `OPEN`, `CLOSED`, `TRANSFERRED`, `UNKNOWN` để lý giải cảnh báo leak và use-after-close, kể cả khi có alias.
6. Phân loại cảnh báo do hợp đồng sai, thiếu method summary, thiếu classpath, annotation chưa được nhận diện, hoặc phân tích quá bảo thủ.

## 1. Hợp đồng là gì, và khác kiểu Java ở điểm nào?

Một **hợp đồng phương thức** mô tả điều kiện và nghĩa vụ giữa **caller** (bên gọi) và **callee** (phương thức được gọi):

- **Tiền điều kiện** (*precondition*): dữ liệu đầu vào phải đáp ứng gì? Ví dụ tham số không được null.
- **Hậu điều kiện** (*postcondition*): nếu phương thức hoàn tất bình thường, nó bảo đảm gì về giá trị trả về và trạng thái?
- **Hiệu ứng phụ** (*side effect*): phương thức có ghi field, đổi heap, mở/đóng tài nguyên, phát sự kiện hay không?
- **Nghĩa vụ bên gọi** (*caller obligation*): bên gọi có phải đọc/kiểm tra kết quả, xử lý lỗi hoặc đóng tài nguyên không?
- **Quyền sở hữu** (*ownership*): bên nào được phép, có trách nhiệm hoặc cam kết quản lý vòng đời tài nguyên?

Chữ ký `String normalize(String s)` chỉ nói phương thức nhận một chuỗi và trả một chuỗi; **không tự nói** kết quả phải được dùng. Tương tự, `InputStream open(Path p)` chỉ nêu kiểu trả về; nó chưa đủ để khẳng định caller hay một framework khác chịu trách nhiệm đóng stream.

### 1.1. Ba tầng biểu đạt hợp đồng

| Tầng | Ví dụ | Công dụng và giới hạn |
|---|---|---|
| **Kiểu Java / API** | `String`, `boolean`, `AutoCloseable`, `throws IOException` | Thể hiện cấu trúc kiểu và một số ngoại lệ checked; không buộc caller dùng return, không xác định ownership đầy đủ |
| **Javadoc và quy ước** | “Caller must close returned stream”, “Do not ignore returned boolean” | Giúp con người hiểu; tool chỉ áp dụng nếu có hỗ trợ riêng |
| **Annotation, rule, method summary** | `@CheckReturnValue`, `@MustBeClosed`, mô hình “closes parameter” | Cho static analyzer dữ liệu máy có thể hiểu; hiệu lực phụ thuộc tool, phiên bản và cấu hình |

**Không nên coi annotation là một câu lệnh thực thi.** Nhiều annotation kiểm tra tĩnh chỉ là metadata ở source hoặc classfile; JVM không tự động ném ngoại lệ nếu caller bỏ return, và bản thân annotation không gọi `close()` giúp bạn. Cần một công cụ hoặc compiler plugin **thực sự hiểu** hợp đồng ấy.

## 2. Vì sao bỏ qua kết quả trả về có thể là lỗi?

Trong Java, gọi một phương thức trả về giá trị dưới dạng **expression statement** có thể hợp lệ về cú pháp dù giá trị bị bỏ qua:

```java
String original = "  hello  ";
original.trim();              // Kết quả mới bị bỏ qua.
System.out.println(original); // Vẫn là "  hello  ".
```

Đúng ý định hơn là:

```java
String original = "  hello  ";
String normalized = original.trim();
System.out.println(normalized); // "hello"
```

`String` là immutable: `trim()` trả một chuỗi (đôi khi cùng đối tượng nếu không cần đổi nội dung), chứ **không sửa nội dung** của chuỗi đã có. Bỏ kết quả khiến thao tác chuẩn hóa không tác động đến biến `original`.

### 2.1. Các API có cùng kiểu rủi ro

| API hoặc kiểu | Điều quan trọng | Cách sai thường gặp |
|---|---|---|
| `String.trim()`, `strip()`, `replace(...)` | Trả giá trị chuỗi; không sửa đối tượng `String` | `text.trim();` rồi dùng `text` cũ |
| `BigDecimal.add(...)` | Trả một `BigDecimal` khác; receiver immutable | `total.add(amount);` rồi cho rằng `total` đã tăng |
| `Optional.map(...)`, `filter(...)` | Trả một `Optional` thể hiện phép biến đổi | Gọi mà bỏ kết quả, tiếp tục dùng `Optional` trước đó |
| `Stream.filter(...)`, `map(...)` | Trả một stream/pipeline mới, thường lazy | Không giữ/chạy terminal operation và tưởng dữ liệu đã được xử lý |
| `CompletableFuture.thenApply(...)` | Trả một future đại diện chuỗi xử lý mới | Bỏ handle có thể làm mất khả năng theo dõi completion hoặc lỗi của stage |
| `boolean validate(...)` | Giá trị có thể mã hóa thành công/thất bại | Gọi để “kiểm tra” nhưng không dùng kết quả |

Các ví dụ không có nghĩa **mọi kết quả của mọi API này đều bắt buộc phải dùng trong mọi tình huống**. Chẳng hạn một pipeline `CompletableFuture` có thể được khởi động vì hiệu ứng phụ, và bên gọi chủ đích không giữ stage mới; tuy nhiên cần làm rõ chính sách quan sát lỗi và vòng đời. Phân tích tĩnh dựa vào **hợp đồng của API cụ thể**, không chỉ kiểu trả về.

### 2.2. Trường hợp bỏ kết quả có thể hợp lệ

```java
java.util.Set<String> names = new java.util.HashSet<>();

names.add("alpha");           // add trả boolean: có thêm mới hay không.
names.add("beta");            // Có thể bỏ nếu chỉ muốn bảo đảm phần tử có mặt.
```

`Set.add` có kiểu trả về `boolean`, nhưng nhiều thao tác chỉ quan tâm **hiệu ứng thêm phần tử**, không quan tâm phần tử vốn đã tồn tại. Một rule áp dụng máy móc “mọi phương thức trả về non-void đều phải dùng” sẽ gây rất nhiều false positive.

Tương tự, có API trả lại giá trị cũ để tiện sử dụng, trong khi caller chỉ cần hiệu ứng thay đổi collection. Vì vậy, hợp đồng **must-use-result** là lựa chọn theo **nghĩa API**, không thể suy ra từ việc kiểu trả về khác `void`.

## 3. `@CheckReturnValue` và `@CanIgnoreReturnValue`

Một số hệ sinh thái Java, trong đó có **Error Prone**, dùng annotation để đánh dấu việc caller nên được kiểm tra khi bỏ qua giá trị trả về. Ví dụ sau sử dụng tên annotation của thư viện `com.google.errorprone.annotations`; **đây không phải các annotation mặc định của Java SE**, nên để biên dịch cần thêm dependency tương ứng và để có cảnh báo phải bật analyzer/rule nhận diện chúng.

```java
import com.google.errorprone.annotations.CheckReturnValue;
import com.google.errorprone.annotations.CanIgnoreReturnValue;

final class Rules {
    private Rules() {}

    @CheckReturnValue
    static boolean isValid(String token) {
        return token != null && !token.isBlank();
    }

    @CanIgnoreReturnValue
    static boolean record(java.util.Set<String> seen, String token) {
        return seen.add(token);
    }

    static void demo(java.util.Set<String> seen, String token) {
        isValid(token);        // Cần cảnh báo: đã bỏ kết quả kiểm tra.
        record(seen, token);  // Theo hợp đồng này, có thể chỉ cần side effect.
    }
}
```

### 3.1. Ý nghĩa chính xác

- `@CheckReturnValue`: phương thức (hoặc phạm vi áp dụng được tool hỗ trợ) có **hợp đồng rằng bỏ qua return có thể là lỗi**, và rule tương ứng có thể cảnh báo tại call site.
- `@CanIgnoreReturnValue`: trong hệ sinh thái hỗ trợ nó, phương thức được đánh dấu **cho phép caller bỏ return**; thường hữu ích khi API có hiệu ứng chính và giá trị trả về chỉ cung cấp thông tin phụ.
- Cả hai đều là **chú thích về hợp đồng**, không làm Java đổi cách thực thi phương thức.
- Việc annotation đặt trên **method, class, package**, kế thừa hoặc ghi đè hợp đồng cấp trên ra sao là **quy tắc cụ thể của bộ công cụ và phiên bản**. Không nên tự suy ra các quy tắc tương thích trên mọi thư viện chỉ vì tên annotation giống nhau.

### 3.2. Sửa lời gọi đúng theo mục đích

Nếu boolean là kết quả kiểm tra bắt buộc, caller phải **dùng nó để quyết định**:

```java
static void requireValid(String token) {
    if (!Rules.isValid(token)) {
        throw new IllegalArgumentException("Invalid token");
    }

    // Tiếp tục xử lý với dữ liệu đã được kiểm tra theo hợp đồng isValid.
}
```

Chỉ ghi `boolean ignored = Rules.isValid(token);` để qua rule nhưng không sử dụng `ignored` **không giải quyết lỗi thiết kế** nếu kết quả vốn để quyết định có cho phép xử lý tiếp hay không.

Nếu `isValid` trả về thông tin tham khảo không bắt buộc, **không nên dùng `@CheckReturnValue`**; hãy sửa hợp đồng hoặc đặt `@CanIgnoreReturnValue` ở nơi tool hỗ trợ và API thực sự cho phép. Đừng thêm suppression khi chưa xác định ý định của caller.

### 3.3. Khi API là kiểu immutable

Ví dụ:

```java
static java.math.BigDecimal addFee(
        java.math.BigDecimal subtotal,
        java.math.BigDecimal fee) {

    subtotal.add(fee);           // Kết quả phép cộng bị bỏ.
    return subtotal;             // Trả lại số tiền ban đầu.
}
```

Bản sửa phù hợp:

```java
static java.math.BigDecimal addFee(
        java.math.BigDecimal subtotal,
        java.math.BigDecimal fee) {

    return subtotal.add(fee);
}
```

Với những API immutable, **kiểm tra giá trị trả về** là điều quan trọng hơn “đã gọi phương thức”. Một analyzer hiểu immutability và các hợp đồng thư viện có thể báo cảnh báo ngay cả khi code không có annotation tự viết.

## 4. Hợp đồng sử dụng kết quả và các lỗi logic/bảo mật

Một phép kiểm tra an toàn có thể bị vô hiệu hóa bởi **caller không dùng kết quả**:

```java
final class AccessRules {
    static boolean canViewDocument(String userRole) {
        return "READER".equals(userRole)
                || "ADMIN".equals(userRole);
    }

    static void unsafe(String role) {
        canViewDocument(role);  // Đã hỏi nhưng không kiểm tra kết quả.
        displaySensitiveDocument();
    }

    static void safer(String role) {
        if (!canViewDocument(role)) {
            throw new SecurityException("Access denied");
        }
        displaySensitiveDocument();
    }

    static void displaySensitiveDocument() {
        // Hành động giả định được bảo vệ bởi quy tắc trên.
    }
}
```

Trong ví dụ, `unsafe` **luôn** tiếp tục gọi `displaySensitiveDocument()` khi `canViewDocument` hoàn tất bình thường, bất kể trả `true` hay `false`.

Gắn `@CheckReturnValue` lên `canViewDocument` có thể giúp phát hiện kiểu sử dụng sai này, nhưng **annotation không thay thế phân quyền máy chủ hay chứng minh mọi caller đã kiểm tra đúng**. Nếu quy tắc bảo mật quan trọng, cần thêm test, review quyền truy cập và chính sách xử lý lỗi bảo thủ (*fail closed*).

### 4.1. Không phải “dùng kết quả” là đủ về ngữ nghĩa

```java
boolean allowed = AccessRules.canViewDocument(role);
auditLog(allowed);
AccessRules.displaySensitiveDocument();
```

Caller đã **đọc** kết quả, nhưng vẫn không dùng nó để chặn thao tác nhạy cảm. Một rule chỉ kiểm tra “kết quả có bị bỏ hoàn toàn không?” có thể không cảnh báo. Đây là giới hạn của **must-use-return analysis**: nó kiểm tra một mẫu sử dụng cụ thể, **không chứng minh hợp đồng nghiệp vụ đã được thực thi đúng**.

Một lớp kiểm tra mạnh hơn có thể là taint/policy analysis, code review theo threat model, hoặc thiết kế API trả về capability thay vì một boolean bị quên kiểm tra.

## 5. Quyền sở hữu tài nguyên là một hợp đồng riêng

Bên cạnh việc dùng return, một API còn có thể trả về **tài nguyên cần được giải phóng**. Những đối tượng như input/output stream, file channel, database connection, socket hoặc một số loại stream có thể giữ tài nguyên hệ điều hành, kết nối hoặc trạng thái ngoài JVM.

Trong Java, `AutoCloseable` định nghĩa:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

Đây là chữ ký khái niệm của interface chuẩn; một lớp triển khai có thể khai báo loại ngoại lệ hẹp hơn. `AutoCloseable` **không tự nói ai chịu trách nhiệm gọi `close()`**. Thông tin đó phải đến từ hợp đồng API.

### 5.1. Ba vai trò ownership thường gặp

| Vai trò | Quyền/nghĩa vụ | Ví dụ |
|---|---|---|
| **Owner** | Có trách nhiệm kết thúc vòng đời hoặc bàn giao ownership hợp lệ | Caller nhận `InputStream` mới từ factory được ghi rõ là owned |
| **Borrower** | Sử dụng tạm; thường không tự đóng vì không sở hữu | Method đọc từ stream do caller quản lý |
| **Receiver of ownership transfer** | Nhận trách nhiệm từ owner cũ theo một hợp đồng chuyển giao | Đối tượng wrapper sở hữu delegate và sẽ đóng delegate khi đóng wrapper |

**“Có reference tới resource” không đồng nghĩa “là chủ sở hữu”.** Một phương thức có thể nhận `InputStream` làm tham số để đọc vài byte rồi trả về; nếu đóng stream không có thỏa thuận, nó có thể phá hành vi của caller.

### 5.2. Bảng định hướng trách nhiệm

| API | Hợp đồng hợp lý | Ví dụ xử lý |
|---|---|---|
| `openFile(path)` tạo stream mới, trả cho caller | **Caller sở hữu** stream trả về | Caller dùng `try-with-resources` |
| `readHeader(InputStream in)` mượn stream | **Caller vẫn sở hữu** | Callee không tự đóng |
| `consumeAndClose(InputStream in)` nhận quyền sở hữu | **Callee chịu trách nhiệm đóng** | Hợp đồng rõ bằng tên, Javadoc/annotation |
| `wrap(InputStream in)` tạo wrapper | Phải xác định wrapper có sở hữu delegate không | Tránh đóng delegate quá sớm hoặc đóng trùng |
| API trả về object do framework quản lý | **Framework** có thể giữ ownership | Không tự đóng nếu contract nói đó là borrowed |

Những dòng này là **mẫu thiết kế**; hợp đồng thực tế tùy từng API. Không nên suy luận rằng mọi method tên `getConnection()` hay `open()` đều chuyển quyền sở hữu theo một quy tắc phổ quát.

## 6. `try-with-resources`: cách biểu đạt vòng đời tài nguyên trong Java

Java có câu lệnh `try-with-resources` để tự gọi `close()` trên các resource được khai báo trong header sau khi khối `try` kết thúc, kể cả khi thân khối `return` hoặc ném ngoại lệ.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ReaderExample {
    static int firstByte(Path file) throws IOException {
        try (InputStream in = Files.newInputStream(file)) {
            return in.read();
        }
    }
}
```

Khi `Files.newInputStream(file)` thành công và tạo một `InputStream`, header `try` thiết lập việc đóng `in` sau khối. Nếu `read()` ném `IOException`, Java vẫn chạy thao tác đóng khi rời `try`.

### 6.1. Các đường điều khiển quan trọng

```text
        [open: newInputStream(file)]
                     |
                 thành công?
                  /      \
                có       lỗi mở
                 |          |
            [try body]   [exception]
             /   |   \
          normal return throw
             \   |   /
               [close]
               /     \
          đóng xong   close ném exception
               \     /
                [exit]
```

Sơ đồ là bản rút gọn: chi tiết **ngoại lệ nào được ném ra** còn tùy thân `try` và lỗi ở `close()`. Nếu chính việc **tạo resource** ném ngoại lệ trước khi trả về resource, phần khai báo ấy chưa được đăng ký để đóng; các resource đã được khai báo **trước đó trong cùng header** vẫn được đóng theo quy tắc Java.

### 6.2. Nhiều tài nguyên và thứ tự đóng

```java
try (
    InputStream first = Files.newInputStream(firstPath);
    InputStream second = Files.newInputStream(secondPath)
) {
    // Dùng cả hai stream.
}
```

Nếu tạo thành công cả hai, tài nguyên được đóng theo **thứ tự ngược**: `second` trước, `first` sau. Nếu tạo `second` thất bại, `first` đã tạo vẫn được đóng.

Nếu thân `try` ném ngoại lệ và `close()` cũng ném, Java giữ ngoại lệ từ thân `try` làm ngoại lệ chính và có thể lưu ngoại lệ đóng dưới dạng **suppressed exception**. Vì vậy, khi điều tra lỗi, cần xem `Throwable.getSuppressed()` chứ không chỉ stack trace chính.

### 6.3. Khác với `try`/`finally` viết tay

```java
InputStream in = Files.newInputStream(file);
try {
    return in.read();
} finally {
    in.close();
}
```

Mẫu này có thể đóng tài nguyên trên nhiều đường sau khi `in` được tạo, nhưng phải cẩn thận với **ngoại lệ của `close()`**, code trước lúc vào `try`, resource lồng nhau và việc che mất ngoại lệ ban đầu. `try-with-resources` thường dễ kiểm tra hơn vì ngữ nghĩa đóng được Java định nghĩa trực tiếp.

**Không phải mọi object đều cần đóng:** `String`, `BigDecimal` hay một `List` thông thường không phải resource yêu cầu `close()`. Ngược lại, một object có thể implements `AutoCloseable` nhưng ownership thuộc bên khác; lúc đó tự dùng `try-with-resources` lên borrowed reference có thể sai.

## 7. `@MustBeClosed` và “phải đóng return value”

Ở một số công cụ, hợp đồng **“caller phải đóng tài nguyên được trả về”** có thể được viết bằng annotation. Ví dụ, thư viện annotation dùng bởi Error Prone có `@MustBeClosed`. Đây **không phải annotation chuẩn của Java SE**, và hiệu lực phụ thuộc rule/checker được cấu hình.

```java
import com.google.errorprone.annotations.MustBeClosed;

import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class OwnedStreamFactory {
    private OwnedStreamFactory() {}

    @MustBeClosed
    static InputStream open(Path path) throws IOException {
        return Files.newInputStream(path);
    }

    static int read(Path path) throws IOException {
        try (InputStream in = open(path)) {
            return in.read();
        }
    }
}
```

Ví dụ này đòi hỏi dependency annotation và tool có hỗ trợ nếu muốn **tạo cảnh báo**. Hợp đồng `@MustBeClosed` mô tả nghĩa vụ **đóng giá trị trả về**. Nó khác `@CheckReturnValue`:

- `@CheckReturnValue`: kết quả cần **được sử dụng/không bị lờ đi** theo rule.
- `@MustBeClosed`: resource được **trả về** cần **được đóng hoặc chuyển ownership hợp lệ** theo rule.
- Một lời gọi có thể vi phạm **cả hai ý niệm**, nhưng dùng return **không chứng minh** resource được đóng; lưu vào biến cũng không tự hoàn tất nghĩa vụ.
- Annotation hoặc checker khác có thể diễn đạt ownership bằng những tên khác như `@Owning`, `@NotOwning`, hợp đồng must-call hoặc method summary. **Tên, phạm vi và cách kiểm tra không đồng nhất giữa các hệ sinh thái**.

### 7.1. Một số kiểu sử dụng sai

```java
static void wrong(Path path) throws IOException {
    OwnedStreamFactory.open(path); // Resource mở ra nhưng không được quản lý.
}

static int alsoWrong(Path path) throws IOException {
    InputStream in = OwnedStreamFactory.open(path);
    return in.read();              // Không có close/transfer hợp lệ.
}
```

Đây là hai mẫu có nguy cơ **resource leak**:

1. **Bỏ hẳn return**: không giữ handle để đóng.
2. **Có dùng return nhưng không đóng**: đọc dữ liệu không đồng nghĩa giải phóng tài nguyên.

Một checker chính xác cần xét liệu resource có được đóng qua `finally`, `try-with-resources`, wrapper sở hữu nó, hoặc ownership có được **bàn giao cho caller** qua `return` hay không. Một tool chỉ kiểm tra cú pháp “có `close()` không?” có thể cảnh báo sai khi ownership thực sự đã chuyển.

### 7.2. Chuyển ownership qua return

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class TransferExample {
    static InputStream openOwned(Path path) throws IOException {
        // Hợp đồng Javadoc: caller chịu trách nhiệm đóng stream trả về.
        return Files.newInputStream(path);
    }

    static int use(Path path) throws IOException {
        try (InputStream in = openOwned(path)) {
            return in.read();
        }
    }
}
```

`openOwned` không đóng stream trước khi trả về vì **đang bàn giao quyền sở hữu**. Nếu đóng ngay trong factory:

```java
static InputStream brokenFactory(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in; // Stream sẽ bị đóng trước khi caller dùng nó.
    }
}
```

thì caller nhận một tham chiếu tới object đã bị `close()` gọi. Hành vi sử dụng sau đóng phụ thuộc loại stream, nhưng factory này vi phạm hợp đồng trả resource **còn mở**.

**Bàn giao hợp lệ** và **rò rỉ** khác nhau ở trách nhiệm sau khi `return`: analyzer cần biết phương thức caller có nhận ownership mới hay không, thay vì buộc mọi factory đóng trước khi ra khỏi phương thức.

## 8. Đóng đúng tài nguyên, không chỉ đóng một biến

Quyền sở hữu thường gắn với **đối tượng thực tế**, không gắn cứng với tên biến.

```java
static void closeThroughAlias(java.io.InputStream in)
        throws java.io.IOException {
    java.io.InputStream alias = in;
    alias.close();
}
```

`alias` và `in` trỏ cùng resource nếu `in` khác null. Việc gọi `alias.close()` tác động đến **object chung**. Tuy nhiên, phương thức này chỉ nên được xem là đúng về ownership nếu **caller đã chuyển quyền đóng** cho nó. Nếu `in` là borrowed resource, gọi `close()` có thể phá hợp đồng.

### 8.1. Trạng thái tài nguyên qua alias

```text
    variable a ───┐
                  ├──> Resource H1 [OPEN]
    variable b ───┘

    b.close();

    variable a ───┐
                  ├──> Resource H1 [CLOSED]
    variable b ───┘
```

Một phân tích heap/alias cần nối `pointsTo(a)` và `pointsTo(b)` tới H1. Nếu chỉ theo dõi biến `b`, analyzer có thể báo sai rằng H1 vẫn open khi đọc từ `a`. Ngược lại, nếu gộp hai resource khác nhau thành cùng một abstract object, nó có thể kết luận nhầm resource thứ hai đã được đóng.

### 8.2. Wrapper đóng delegate

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String firstLine(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

`BufferedReader` là resource được quản lý trong `try-with-resources`; phương thức `Files.newBufferedReader` tạo và trả đối tượng reader cho caller, và reader chịu trách nhiệm quản lý tài nguyên I/O bên dưới theo hợp đồng của API. Với những wrapper do lập trình viên tự viết, phải xác minh rõ **`close()` của wrapper có đóng delegate hay không**.

Không nên tự mặc định rằng hai lớp chỉ cùng giữ reference tới resource thì gọi `close()` trên một đối tượng bất kỳ cũng đóng toàn bộ chuỗi; cần xem **implementation/summary**.

### 8.3. Đóng hai lần và use-after-close

`AutoCloseable.close()` không đòi hỏi mọi implementation đều **idempotent**; nhiều `Closeable` chuẩn được thiết kế để chấp nhận gọi `close` lặp lại, nhưng không được tổng quát hóa cho mọi loại resource.

Cảnh báo `double close` và `use after close` có thể quan trọng với transaction, session, lock, network connection hoặc các resource có vòng đời chặt. Một checker cần biết **cùng resource hay hai resource khác nhau** và **close xảy ra trên đường nào** trước khi kết luận.

## 9. Hợp đồng với tham số borrowed và owned

Giả sử viết hai phương thức đọc stream:

```java
import java.io.IOException;
import java.io.InputStream;

final class OwnershipApi {
    // Mượn stream. Caller vẫn chịu trách nhiệm đóng.
    static int peekOne(InputStream borrowed) throws IOException {
        return borrowed.read();
    }

    // Nhận quyền sở hữu stream theo hợp đồng của API này.
    static int consumeAndClose(InputStream owned) throws IOException {
        try (InputStream in = owned) {
            return in.read();
        }
    }
}
```

Hai phương thức cùng nhận `InputStream`, nhưng hợp đồng khác:

- `peekOne` chỉ **mượn**, không được đóng nếu hợp đồng caller không cho.
- `consumeAndClose` **nhận trách nhiệm đóng**; nó phải xử lý đường bình thường và ngoại lệ.

Nếu caller truyền `System.in` vào `consumeAndClose` mà không chủ đích chuyển ownership, nó có thể đóng luồng chuẩn quá sớm. Nếu caller gọi `peekOne` rồi quên tự đóng stream mình tạo, việc callee không đóng **không phải lỗi của callee**.

### 9.1. Thời điểm bàn giao ownership

Một hợp đồng chuyển quyền thường cần làm rõ:

1. **Ai có trách nhiệm trước call?**
2. **Khi nào chuyển quyền?** Ngay khi gọi, hay chỉ sau khi callee chấp nhận và hoàn tất?
3. **Nếu callee ném ngoại lệ, ai đóng?**
4. **Nếu callee giữ reference cho xử lý bất đồng bộ, khi nào được đóng?**

Thiếu các điểm này, một checker có thể báo false positive hoặc người lập trình có thể đóng hai lần, đóng quá sớm hoặc để resource rò rỉ khi exception xảy ra.

Ví dụ, nếu API nhận stream để xử lý bất đồng bộ và caller lập tức dùng `try-with-resources` kết thúc khối, tác vụ nền có thể gặp resource đã đóng. **Lời gọi có thể hoàn tất trước khi công việc dùng tài nguyên hoàn tất**; một checker chỉ thấy lời gọi trực tiếp không tự hiểu được hợp đồng vòng đời bất đồng bộ.

## 10. Luồng điều khiển, ngoại lệ và nghĩa vụ đóng

Để chứng minh resource được đóng trên **mọi đường thoát cần thiết**, analyzer phải dựng CFG, kể cả `return`, `throw`, `catch`, `finally` và cạnh ngoại lệ từ các lời gọi.

### 10.1. Đóng ở cuối phương thức không đủ

```java
static String unsafeRead(java.io.BufferedReader reader)
        throws java.io.IOException {
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Giả sử caller **đã bàn giao ownership** cho `unsafeRead`. Nếu `readLine()` ném `IOException`, câu `reader.close()` **không chạy**. Vì thế không thể chứng minh resource được đóng trên mọi đường thoát.

Một mẫu tốt hơn:

```java
static String safeRead(java.io.BufferedReader owned)
        throws java.io.IOException {
    try (java.io.BufferedReader reader = owned) {
        return reader.readLine();
    }
}
```

Ở đây khi resource reference hợp lệ và `try` được vào, `close()` được gọi khi khối kết thúc theo quy tắc của try-with-resources, dù `readLine()` ném `IOException`.

### 10.2. Nhánh đóng không đủ để chứng minh must-close

```java
static void conditionalClose(java.io.InputStream owned, boolean doClose)
        throws java.io.IOException {
    if (doClose) {
        owned.close();
    }
}
```

Nếu phương thức sở hữu `owned`, có đường `doClose == false` mà nó trả về **không đóng**. Do đó `MAY_OPEN_AT_EXIT` đúng; `MUST_CLOSED_AT_EXIT` không chứng minh được.

Từ code này **không tự kết luận OS resource chắc chắn rò rỉ mãi mãi**: còn phụ thuộc ownership, API và quản lý từ bên ngoài. Nhưng nếu hợp đồng là “callee luôn đóng tài nguyên được bàn giao”, đó là đường vi phạm hợp đồng.

### 10.3. Ngoại lệ từ phép mở trước khi có handle

```java
static int openAndRead(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream in =
            java.nio.file.Files.newInputStream(path)) {
        return in.read();
    }
}
```

Nếu `newInputStream` ném ngoại lệ trước khi trả một `InputStream`, biến `in` chưa nhận resource, và không có nghĩa vụ đóng **resource chưa được tạo thành công** trong header này. Nếu có nhiều resource trong header, những resource **đã tạo thành công trước đó** vẫn phải được đóng.

Điều này nhấn mạnh: static analyzer cần phân biệt **đường thành công khi cấp phát** với **đường ném trước khi trả resource**; nếu không, nó có thể báo leak giả ở một đường chưa có resource để đóng.

## 11. Mô hình phân tích tĩnh: states và đường đi

Resource analysis thường là một loại **typestate/data-flow analysis**: mỗi abstract resource có một trạng thái hoặc tập trạng thái.

| Trạng thái trừu tượng | Ý nghĩa điển hình | Ví dụ chuyển |
|---|---|---|
| `UNACQUIRED` | Chưa có resource thành công ở đường đang xét | Trước khi `open()` hoàn tất |
| `OPEN` | Resource đang mở và còn thuộc trách nhiệm theo hợp đồng | Sau `open()` thành công |
| `CLOSED` | `close()` đã hoàn tất theo mô hình | Sau `close()` thành công |
| `TRANSFERRED` | Quyền sở hữu đã được bàn giao hợp lệ | Factory `return` resource owned hoặc gửi vào API nhận ownership |
| `UNKNOWN` / `MAYBE_OPEN` | Phân tích thiếu chứng cứ để chọn một trạng thái duy nhất | Join hai nhánh hoặc callee không có summary |

Đây là **mô hình minh họa**, không phải bộ enum mặc định của Java hoặc mọi analyzer. Thực tế có thể cần phân biệt **ownership** và **lifecycle state** thành hai chiều riêng: ví dụ một reference borrowed trỏ tới resource đang open, hoặc owner trỏ tới resource đã closed.

### 11.1. Phép chuyển ở cấp resource

```text
    [UNACQUIRED]
         |
         | open() thành công
         v
       [OPEN] ------ close() thành công -----> [CLOSED]
         |
         | chuyển ownership hợp lệ
         v
    [TRANSFERRED]

open() throw trước khi tạo resource -> không có OPEN handle mới.
callee unknown / join paths    -> UNKNOWN hoặc tập trạng thái.
```

Trong mô hình bảo thủ, nếu `close()` có thể ném hoặc chỉ đóng được trong một số tình huống, checker cần biết **hợp đồng của implementation** trước khi khẳng định resource chắc chắn đã được giải phóng. Nhiều API có thể có hiệu ứng đóng một phần rồi ném; điều đó có thể cần một trạng thái trừu tượng rộng hơn `CLOSED`.

### 11.2. May và must ở điểm thoát

Giả sử có hai đường đến cuối phương thức:

```text
              [resource OPEN]
                   /      \
                  /        \
             [close()]   [skip]
                  |        |
               CLOSED     OPEN
                  \        /
                   [join]
                   {CLOSED, OPEN}
```

Tại join:

- `MAY_OPEN_AT_EXIT`: **đúng**, vì còn đường skip.
- `MUST_CLOSED_AT_EXIT`: **không đúng**, vì không phải mọi đường đều đóng.
- Nếu policy là “resource do phương thức sở hữu phải được đóng hoặc transferred”, đây là một **potential contract violation**.

Một analyzer may-alias/path-insensitive có thể thêm những tổ hợp giả, tạo false positive. Một analyzer bỏ cạnh ngoại lệ lại có thể cho **false negative**. Vì vậy, muốn đánh giá cảnh báo phải xem **đường thực thi khả thi**, không chỉ trạng thái tổng hợp cuối.

### 11.3. Kết quả trả về cũng cần theo dõi luồng dữ liệu

Với `@CheckReturnValue`, analyzer thường tìm những lời gọi mà kết quả **không được sử dụng theo tiêu chí rule**. Với `@MustBeClosed`, nó phải theo dõi object được trả qua:

```text
resource = open()
    |
    +--> local variable
    |       |
    |       +--> try-with-resources / close
    |
    +--> return resource -> chuyển ownership sang caller
    |
    +--> wrapper/resource manager -> cần summary ownership
    |
    +--> bỏ đi / mất handle -> có nguy cơ leak
```

Lưu vào một biến, gán field hay đưa vào collection **không tự chứng minh** ownership đã được chuyển hợp lệ: còn phụ thuộc API giữ resource thế nào và ai cam kết đóng. Các quy tắc liên phương thức phải hiểu **alias, points-to, side effect** để theo dõi đúng object.

## 12. Phân tích mã nguồn, bytecode và hợp đồng ở ranh giới thư viện

Một tool có thể kiểm tra must-use-result ở **AST** bằng cách thấy biểu thức gọi đứng độc lập và đối chiếu annotation. Tool phân tích bytecode thì cần hiểu giá trị trả về có được tiêu thụ ra sao.

| Nguồn phân tích | Dấu hiệu thường xét | Giới hạn dễ gặp |
|---|---|---|
| **Source AST** | Call expression bị bỏ, annotation trên method/type, `try-with-resources` | Thiếu type resolution, code sinh, rule không nhận annotation |
| **JVM bytecode** | `invoke*` trả giá trị, instruction như `pop` có thể bỏ kết quả, exception table, `close()` calls | Bỏ result ở bytecode chưa tự chứng minh là lỗi; compiler tối ưu hoặc cấu trúc IR khác nhau |
| **CFG/IR** | Cạnh bình thường/ngoại lệ, def–use, return, join, loop | Cạnh bị bỏ có thể che resource leak hoặc NPE |
| **Call graph / summary** | Callee trả resource/đóng tham số, side effects, dynamic dispatch | Nhiều callee, missing classpath, reflection, native code |
| **Heap/alias analysis** | Resource được đóng qua reference khác, wrapper, field | Strong/weak update và alias xấp xỉ có thể gây false positive |

### 12.1. Ví dụ nhìn từ bytecode

Với lời gọi trả về một object mà không dùng kết quả:

```java
static void ignore(String s) {
    s.trim();
}
```

Bytecode của lời gọi instance này về mặt khái niệm có `invokevirtual String.trim` trả reference, sau đó giá trị có thể bị loại khỏi operand stack (ví dụ qua `pop`). Tuy nhiên:

1. **Không phải mọi kết quả bị pop đều là lỗi**, vì Java cho phép bỏ nhiều return value hợp lệ.
2. Cần **hợp đồng/tri thức API** để biết `trim` nên được dùng trong ngữ cảnh nào.
3. Nếu lời gọi gây hiệu ứng phụ, việc bỏ return có thể hoàn toàn có chủ ý.

Đối với resource, một analyzer bytecode có thể thấy `close()` ở synthetic `finally` do compiler sinh cho `try-with-resources`. Chỉ dò `close()` theo tên method trên cùng một biến local chưa đủ: phải kết nối **reference identity** và đường ngoại lệ.

### 12.2. Annotation không được nhận diện

Giả sử thư viện A sử dụng một annotation tên `@CheckReturnValue` ở package khác thư viện B. Một rule chỉ nhận diện **fully qualified name** của B sẽ không tự hiểu annotation của A, trừ khi nó có hỗ trợ rõ.

Thêm annotation vào source không bảo đảm mọi IDE, compiler, analyzer và CI đều kiểm tra giống nhau. Cần xác nhận **đúng artifact chứa annotation**, rule được bật và phần code gọi phương thức nằm trong phạm vi quét.

## 13. False positive và false negative khi theo dõi hợp đồng

### 13.1. False positive: ownership đã chuyển nhưng tool không biết

```java
static java.io.InputStream open(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
```

Nếu hợp đồng công khai rằng **caller sở hữu stream trả về**, factory không cần đóng nó trước khi return. Một checker nội bộ không nhận diện chuyển ownership có thể báo “resource not closed in method” là false positive.

Cách cải thiện có thể là thêm Javadoc, annotation ownership phù hợp với công cụ, method summary hoặc thay đổi signature để thể hiện người quản lý resource.

### 13.2. False positive: resource được đóng qua alias hoặc wrapper

```java
static void closeViaOtherName(java.io.InputStream owned)
        throws java.io.IOException {
    java.io.InputStream alsoOwned = owned;
    alsoOwned.close();
}
```

Nếu callee nhận ownership, resource được đóng qua `alsoOwned`. Một rule không theo alias có thể báo `owned` vẫn open. **Cần chứng minh** hai reference cùng trỏ resource trước khi loại warning, thay vì suppress theo tên biến.

### 13.3. False negative: tool bỏ cạnh ngoại lệ

```java
static void badOnException(java.io.InputStream owned)
        throws java.io.IOException {
    int value = owned.read(); // Có thể ném IOException.
    if (value >= 0) {
        owned.close();
    }
}
```

Nếu `read()` ném ngoại lệ hoặc trả `-1`, đường đi có thể rời method khi resource vẫn open. Analyzer chỉ xem đường normal, hoặc không biết hợp đồng ownership, có thể không cảnh báo.

### 13.4. Bỏ qua return không phải lúc nào cũng là cảnh báo đúng

```java
static void addMember(java.util.Set<String> set) {
    set.add("member");
}
```

Nếu yêu cầu nghiệp vụ chỉ là “phần tử phải có trong tập”, bỏ boolean `add` có thể hợp lý. Gắn `@CheckReturnValue` lên toàn bộ API helper mà không phân biệt method có side effect sẽ gây nhiễu. Hợp đồng nên được đặt **chính xác**, và các ngoại lệ như `@CanIgnoreReturnValue` cần được kiểm chứng theo tool.

### 13.5. Không có cảnh báo không đồng nghĩa đã thỏa hợp đồng

Công cụ có thể:

- Chưa bật rule kiểm tra return/ownership.
- Không biết annotation của thư viện.
- Chỉ phân tích một source set hoặc classpath chưa đủ.
- Hết thời gian ở phân tích đường đi, heap hoặc interprocedural call graph.
- Không có summary cho wrapper/DI/native call.
- Có suppression hoặc baseline che finding.

**0 finding không có nghĩa 0 rủi ro**, đặc biệt nếu lần phân tích bị skip, timeout hoặc gặp lỗi. Cần phân biệt “không phát hiện vi phạm trong phạm vi đã kiểm tra” với “hợp đồng được chứng minh đầy đủ”.

## 14. Ví dụ tổng hợp: đọc file, biến đổi và trả kết quả

Xét một API đọc dòng đầu tiên và chuẩn hóa:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FirstLineService {
    private FirstLineService() {}

    public static String readNormalized(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {

            String line = reader.readLine();
            if (line == null) {
                return "";
            }
            return line.strip();
        }
    }
}
```

Đoạn này có hai hợp đồng khác nhau:

1. **Dùng kết quả trả về:** `line.strip()` trả chuỗi đã chuẩn hóa và được **trả ra ngoài**. Nếu thay thành `line.strip(); return line;`, chương trình sẽ trả chuỗi chưa chuẩn hóa.
2. **Đóng resource:** `BufferedReader` do `Files.newBufferedReader` tạo nằm trong `try-with-resources`, nên được đóng khi ra khỏi `try` trên đường bình thường và đường exception phù hợp.

### 14.1. Bốn lỗi dễ mắc khi sửa ví dụ

**Lỗi A — Bỏ qua kết quả biến đổi**

```java
String line = reader.readLine();
if (line == null) return "";
line.strip();     // Kết quả bị bỏ qua.
return line;      // Vẫn có thể chứa whitespace.
```

**Lỗi B — Đóng không đủ đường**

```java
BufferedReader reader = Files.newBufferedReader(path);
String line = reader.readLine(); // Nếu ném, close phía dưới không chạy.
reader.close();
return line;
```

**Lỗi C — Đóng trước khi caller sử dụng**

```java
static BufferedReader openBroken(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader; // Trả reference tới reader đã bị đóng khi thoát try.
    }
}
```

**Lỗi D — Đóng borrowed resource không có hợp đồng**

```java
static String readBorrowed(BufferedReader reader) throws IOException {
    try (BufferedReader same = reader) {
        return same.readLine();
    }
}
```

Đoạn D **đóng reader do caller truyền vào**; đúng hay sai tùy caller có bàn giao ownership hay không. Nếu API nói “borrowed”, đây là hành vi vi phạm hợp đồng dù không có leak. Nếu API nói “takes ownership”, `try-with-resources` lại phù hợp.

## 15. Tổ chức kiểm tra trong IDE, build và CI

### 15.1. Lớp kiểm tra phù hợp

| Nơi chạy | Việc cần xác minh | Lợi ích |
|---|---|---|
| **IDE inspection** | Plugin có nhận annotation, rule và classpath hiện tại không? | Phản hồi sớm khi bỏ kết quả hoặc quên đóng |
| **Compiler plugin / build** | Task được tích hợp vào Gradle/Maven, bật rule đúng source set | Đảm bảo cảnh báo xuất hiện trong quy trình build |
| **Bytecode analyzer** | Quét artifact `.class`/`.jar` nào; có dependency và exception handlers không? | Phân tích code đã biên dịch và phụ thuộc thực |
| **CI quality gate** | Scope, timeout, lỗi phân tích, report provenance, severity | Không chấp nhận kết quả rỗng của lần quét chưa hoàn tất |

Lưu ý không có quy tắc “mọi static analyzer Java đều hiểu `@MustBeClosed`”. Cấu hình phụ thuộc **tool/version**, annotation package, compiler setup và việc các rule liên quan được bật. Không nên cam kết rằng chỉ cần thêm import annotation là pipeline sẽ lập tức phát hiện tất cả lỗi.

### 15.2. Một quy trình áp dụng theo lớp

1. **Xác định API quan trọng:** những method trả immutable value có return phải dùng; những factory trả tài nguyên owned; những API nhận borrowed/owned parameter.
2. **Viết hợp đồng rõ ràng:** Javadoc, method name, annotation phù hợp với analyzer đang dùng.
3. **Thiết kế test đúng và sai:** một caller bỏ `trim()`, một caller quên close, một caller dùng try-with-resources, một caller chuyển ownership.
4. **Kiểm tra kết quả rule:** tool có cảnh báo ở trường hợp sai và không báo giả ở trường hợp đúng không?
5. **Kiểm tra scope:** phân tích cả caller và thư viện/annotation metadata; xác minh đúng module, source set, classpath và artifact.
6. **Kiểm tra đường exception:** thử đường đọc thất bại, resource mở thành công rồi xử lý ném; phân biệt với mở resource thất bại.
7. **Đặt quality gate:** có finding theo policy thì xử lý; scan timeout/skip/error thì **INCOMPLETE**, không phải clean.
8. **Duy trì suppression có lý do:** chỉ suppress khi có chứng cứ ownership hoặc cách dùng return hợp lệ; đừng dùng suppression để che lỗi thiết kế.

### 15.3. Phân biệt cảnh báo về cú pháp và cảnh báo về ngữ nghĩa

Một checker **must-use-return** có thể làm việc ngay ở cấp expression/call-site. Trong khi đó, một checker **resource leak** thường cần CFG, exceptional edges, interprocedural summary và alias analysis để chứng minh nghĩa vụ đóng trên các đường khác nhau.

Vì vậy không nên so sánh hai rule chỉ bằng “số dòng code chúng quét”. Việc phát hiện rò rỉ qua wrapper, callback hoặc phương thức đa hình khó hơn nhiều so với phát hiện một lời gọi `String.trim();` đứng độc lập.

## 16. Bài tập tự kiểm tra

### Bài 1 — Bỏ kết quả của immutable API

```java
static java.math.BigDecimal total(
        java.math.BigDecimal a,
        java.math.BigDecimal b) {
    a.add(b);
    return a;
}
```

Vì sao phương thức không trả tổng đúng như ý định? Sửa ngắn gọn nhất.

### Bài 2 — Có dùng return nhưng chưa dùng đúng

```java
boolean permitted = AccessRules.canViewDocument(role);
System.out.println(permitted);
AccessRules.displaySensitiveDocument();
```

Vì sao rule “không bỏ return” chưa đủ để chứng minh an toàn? Phải thay đổi điều gì?

### Bài 3 — Annotation không tự thực thi

Một phương thức được gắn `@CheckReturnValue` nhưng dự án không chạy analyzer hiểu annotation ấy. Java compiler thông thường có buộc caller xử lý kết quả không? Cần bổ sung gì vào build để có kiểm tra?

### Bài 4 — Phân biệt hai hợp đồng

Một factory được gắn `@MustBeClosed` và trả `InputStream`. Caller lưu vào biến `in` rồi đọc `in.read()` nhưng không đóng. Việc **đã dùng giá trị trả về** có thỏa hợp đồng resource không? Vì sao?

### Bài 5 — Đường ngoại lệ

```java
static void copyOne(java.io.InputStream in)
        throws java.io.IOException {
    int b = in.read();
    if (b >= 0) {
        in.close();
    }
}
```

Giả sử callee nhận ownership. Nêu ít nhất hai đường resource không chắc chắn được đóng. Viết cách sửa bằng try-with-resources.

### Bài 6 — Bàn giao sở hữu

Một factory mở stream rồi trả lại caller để caller tự đóng. Vì sao checker không được báo leak chỉ vì factory không gọi `close()` trước `return`? Nếu factory lại dùng `try-with-resources` bao quanh stream được return, điều gì xảy ra?

### Bài 7 — Alias

```java
java.io.InputStream a = openOwned();
java.io.InputStream b = a;
b.close();
```

Giả sử `openOwned()` trả một stream khác null và `close()` hoàn tất. Để suy luận tài nguyên đã được đóng, analyzer cần thông tin gì? Có thể kết luận biến `a` tự biến thành null không?

### Bài 8 — Mượn hay sở hữu?

Một phương thức nhận `InputStream` do caller quản lý để đọc 1 byte. Nó tự đóng stream trước khi trả về. Có nhất thiết đó là code tốt vì đã tránh leak không? Hợp đồng nào phải được kiểm tra?

### Bài 9 — Cảnh báo giả

Một checker báo resource leak trong phương thức factory trả một `InputStream` owned cho caller, trong khi caller dùng try-with-resources. Hãy đề xuất hai nguyên nhân có thể khiến cảnh báo xuất hiện và cách xác minh.

### Bài 10 — Kiểm tra CI

Một rule `@MustBeClosed` bị timeout trên một phương thức; report còn lại không có finding. Có thể đánh dấu toàn bộ phân tích resource “clean” không? Cần ghi trạng thái nào?

### Gợi ý đáp án

- **Bài 1:** `BigDecimal` immutable, `add` trả một object kết quả và không sửa `a`. Sửa thành `return a.add(b);`.
- **Bài 2:** In/log boolean chỉ “sử dụng” giá trị về mặt cú pháp; hành động nhạy cảm vẫn chạy cả khi bị từ chối. Phải dùng kết quả để chặn: `if (!permitted) throw new SecurityException(...);` trước khi thực hiện hành động.
- **Bài 3:** Không. Annotation này không phải ràng buộc bắt buộc của Java SE compiler. Cần dependency annotation và cấu hình compiler plugin/IDE analyzer/CI rule tương thích.
- **Bài 4:** Không. Sử dụng handle để đọc không đồng nghĩa đóng hoặc chuyển ownership hợp lệ. Cần `try-with-resources`, đóng đúng contract, hoặc chuyển ownership đã được chứng minh.
- **Bài 5:** Khi `read()` ném `IOException`, code không đến `close()`; khi `read()` trả `-1`, nhánh đóng bị bỏ. Nếu nhận ownership, dùng `try (InputStream owned = in) { int b = owned.read(); ... }`.
- **Bài 6:** Return là cách **chuyển ownership** theo hợp đồng, không phải leak của factory. Nếu `try-with-resources` bao quanh resource trả về, Java đóng resource khi rời `try`, nên caller nhận reference tới object đã bị đóng.
- **Bài 7:** Cần points-to/alias để biết `a` và `b` trỏ cùng resource, cùng đường điều khiển của `close()` và mô hình trạng thái sau close. `a` vẫn chứa reference cũ, không tự bằng null.
- **Bài 8:** Không. Nếu stream là borrowed, callee đóng nó là vi phạm ownership; owner phải là bên quyết định vòng đời, trừ khi đã thỏa thuận chuyển quyền.
- **Bài 9:** Tool thiếu summary về ownership transfer tại `return` hoặc không nhìn thấy caller/try-with-resources qua ranh giới phương thức. Kiểm tra hợp đồng factory, call graph, rule hỗ trợ annotation và đường dùng trong caller.
- **Bài 10:** Không. Phải đánh dấu **INCOMPLETE/UNKNOWN** cho đơn vị/rule bị timeout, giữ nguyên mọi finding đã phát hiện và không đổi báo cáo rỗng thành PASS.

## 17. Checklist thiết kế API và phân tích

Trước khi hoàn thiện API Java có return value hoặc resource:

- [ ] Đã xác định return value **bắt buộc được kiểm tra**, **chỉ cần sử dụng**, hay **có thể bỏ qua**.
- [ ] Với immutable API, caller dùng đúng object kết quả thay vì tưởng receiver tự thay đổi.
- [ ] `@CheckReturnValue` và `@CanIgnoreReturnValue` (nếu sử dụng) được gắn theo **ngữ nghĩa thật**, không để đánh lừa checker.
- [ ] Với `AutoCloseable`, hợp đồng ghi rõ **owner**, **borrower**, **thời điểm bàn giao** và trách nhiệm khi exception.
- [ ] Resource do caller sở hữu được đóng bằng `try-with-resources` hoặc cơ chế tương đương đáng tin.
- [ ] Factory trả resource owned không đóng resource **trước khi caller nhận**.
- [ ] Đã xét `return`, `throw`, `finally`, nhiều resource, alias, wrapper, async và dynamic dispatch.
- [ ] Analyzer đang dùng thực sự hiểu annotation/summary; đúng dependency, source set, bytecode, phiên bản JDK và rule.
- [ ] Cảnh báo false positive có chứng cứ về **ownership/alias/đường đi** trước khi suppression.
- [ ] Không coi timeout, skipped file, failed analysis hoặc report rỗng là bằng chứng mã sạch.

**Ghi nhớ:** Hợp đồng **“dùng giá trị trả về”** và **“đóng tài nguyên được trả về”** là hai nghĩa vụ khác nhau. `@CheckReturnValue` giúp nhắc rằng return value không nên bị bỏ qua; `@MustBeClosed` và các mô hình ownership giúp theo dõi vòng đời resource, nhưng annotation chỉ có hiệu lực khi công cụ **hiểu và thực thi kiểm tra**. Trong Java, đóng tài nguyên đúng cần xem **ai sở hữu object**, **đường điều khiển nào có thể thoát**, và **reference nào đang trỏ cùng resource**. Viết hợp đồng rõ ràng, dùng try-with-resources hợp lý và xác minh analyzer chạy đầy đủ sẽ giảm cả lỗi thật lẫn cảnh báo giả trong IDE, build và CI.
