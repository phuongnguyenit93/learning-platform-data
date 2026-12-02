# Ví dụ mã ngắn, có phiên bản JDK và điều kiện chạy

## 1. Mục tiêu của tài liệu kỹ thuật có thể kiểm chứng

Một ví dụ mã trong Javadoc hay tài liệu Markdown không chỉ để **trông giống Java**. Ví dụ tốt phải trả lời được: **mã này chạy bằng JDK nào, có cần bật tính năng đặc biệt không, người học tạo file ở đâu, chạy lệnh gì và nhận kết quả nào?** Nếu thiếu các điều kiện đó, một đoạn mã đúng trên máy tác giả có thể khiến người đọc gặp lỗi khi sao chép.

Bài thuộc chương **Chất lượng tài liệu** trong học phần **`JAVA_VERSION_JAVA23`**. Học phần khảo sát những khả năng có giá trị từ Java 23 tới JDK hiện đại, nhất là **Javadoc Markdown**, công cụ, thư viện và sự phát triển ngôn ngữ. Vì vậy bài tập trung vào **những nguyên tắc tài liệu còn áp dụng hiện nay**, không yêu cầu duy trì một cú pháp preview đã thay đổi chỉ để mô phỏng quá khứ.

Sau bài học, bạn có thể:

1. Viết một **ví dụ Java nhỏ, độc lập, có mục tiêu rõ và output dự kiến**.
2. Ghi rõ **JDK tối thiểu**, bản JDK thử nghiệm, compiler target và yêu cầu về **preview/incubator/native access** khi thật sự cần.
3. Phân biệt code fragment **chỉ minh họa** với **file Java chạy được**; tránh để người đọc đoán các import hay class wrapper còn thiếu.
4. Dùng **`///` Javadoc Markdown**, Markdown code fence và **`{@snippet}`** đúng mục đích.
5. Kiểm tra ví dụ bằng `javac`, `java`, `jshell`, `javadoc` và test âm phù hợp.
6. Tránh phụ thuộc ngầm vào locale, múi giờ, mạng, OS path, file secrets hoặc thứ tự không xác định.
7. Tổ chức code examples theo CI để phát hiện tài liệu và mã nguồn lệch nhau.
8. Di trú các ví dụ từng dùng preview Java 23 sang API đã chuẩn hóa trên JDK mới khi có thể.

### 1.1. Tiêu chí tối thiểu: người khác phải tái hiện được

| Thông tin | Cần ghi gì? | Vì sao? |
| --- | --- | --- |
| **Mục tiêu** | Một hành vi cụ thể của API | Tránh ví dụ dài nhưng không rõ bài học |
| **JDK** | Ví dụ **JDK 23+**, đã kiểm thử với **OpenJDK 25.0.1** | Không đoán sai phiên bản |
| **Tính ổn định** | **Standard**, **preview** hoặc **incubator** | Không dùng cờ sai và không hứa hẹn API ổn định |
| **File** | Tên file, package/class, vị trí làm việc | Tránh `public class` lệch tên file |
| **Dependencies** | Chỉ JDK hoặc nêu đủ thư viện và version | Không thiếu JAR/module |
| **Lệnh** | Copy được trên Bash/PowerShell | Không dùng cú pháp shell bất tương thích |
| **Dữ liệu** | Input cố định, encoding/locale/zone nếu liên quan | Output tái lập |
| **Kỳ vọng** | Stdout, stderr, exit status hoặc ngoại lệ | Người học biết thế nào là PASS |
| **Giới hạn** | Demo không phải security sandbox/benchmark | Không khái quát quá mức |

**Quy tắc:** một đoạn mã chỉ có `System.out.println(...)` **không hẳn là ví dụ hoàn chỉnh** nếu người đọc cần biết kiểu, import, wrapper class và cách chạy. Nếu đó là đoạn minh họa trong một method, **ghi rõ**: “đoạn trích, không biên dịch độc lập”.

## 2. Phiên bản JDK: ghi đúng tính năng, đúng giai đoạn

### 2.1. Những mốc còn quan trọng

| Khả năng | Trạng thái ở Java 23 | Giá trị trên JDK mới | Hệ quả với ví dụ |
| --- | --- | --- | --- |
| **Markdown documentation comments — JEP 467** | **Chuẩn hóa từ Java 23** | Vẫn dùng được | Dùng `///`, không cần `--enable-preview` |
| **Code Snippets in Java API Documentation — JEP 413** | Đã là tính năng Javadoc chuẩn từ **JDK 18** | Vẫn có trong Javadoc | `{@snippet}` không phải preview Java 23 |
| **Records** | Đã chuẩn hóa từ Java 16 | Vẫn dùng được | Có thể làm ví dụ mà không bật preview |
| **Module Import Declarations — JEP 476** | **Preview tại Java 23** | **Chuẩn hóa Java 25 — JEP 511** | Cần phân biệt flags khi tái hiện Java 23 và khi dùng JDK 25+ |
| **Class-File API — JEP 466** | Second Preview tại Java 23 | **Chuẩn hóa Java 24 — JEP 484** | Viết ví dụ mới theo API chuẩn của JDK mục tiêu |
| **Stream Gatherers — JEP 473** | Second Preview tại Java 23 | **Chuẩn hóa Java 24 — JEP 485** | Không copy code preview cũ khi không còn phù hợp |
| **Scoped Values — JEP 481** | Preview tại Java 23 | **Chuẩn hóa Java 25 — JEP 506** | Kiểm tra thay đổi signature/API trước khi dùng |

**Không lấy năm phát hành làm bằng chứng một feature còn là preview**. Ví dụ `import module java.base;` từng là preview ở Java 23 nhưng **đã final ở Java 25**. Khi tài liệu hướng tới JDK 25+, không thêm `--enable-preview` chỉ vì ví dụ bắt nguồn từ JEP 476.

**Mặt khác**, muốn **tái hiện đúng preview ở Java 23**, compiler và runtime cần **JDK 23**; compiler JDK mới **không tái tạo được preview ngôn ngữ của release cũ** chỉ bằng `--release 23`.

### 2.2. Phân biệt ba khái niệm thường bị gộp

```text
JDK đang chạy công cụ  !=  mức source/API --release  !=  JVM chạy chương trình

Ví dụ:
  javac JDK 25 --release 23      -> kiểm source/API level 23
  class file major 67, minor 0   -> class thông thường target Java 23
  java JDK 25                    -> chạy trên Java 25, không tự chứng minh
                                    đã chạy thử Java 23
```

Một source có thể **biên dịch với `--release 23` trên JDK 25** và chạy ổn trên JDK 25 nhưng **chưa được chạy thực nghiệm trên JVM 23**. Nếu tài liệu nói **“đã kiểm thử runtime Java 23”**, cần thực sự có kết quả từ JVM 23.

### 2.3. Cú pháp chuẩn cho ba tình huống

**Ví dụ chỉ dùng Java 23 stable features:**

```bash
# Cần JDK mà javac còn hỗ trợ --release 23.
javac --release 23 Example.java
java Example
```

**Ví dụ dùng Java 23 preview, chỉ dành cho nghiên cứu lịch sử:**

```bash
# BẮT BUỘC dùng javac VÀ java của JDK 23.
javac --enable-preview --release 23 Example.java
java --enable-preview Example
```

**Ví dụ dùng một tính năng đã final trên JDK 25:**

```bash
# Dùng JDK 25+, biên dịch lại source phù hợp Java 25.
javac --release 25 Example.java
java Example
```

Ba khối mã trên chỉ mô tả **mẫu lệnh**. `Example.java` phải dùng đúng các API/cú pháp của tình huống tương ứng, không có nghĩa một file bất kỳ sẽ chạy được ở cả ba chế độ.

### 2.4. `--enable-preview` không phải công tắc “bật mọi thứ”

- **Standard feature**: không dùng cờ preview chỉ vì feature xuất hiện ở một Java version gần đây.
- **Preview language/API**: cần đúng compiler/JVM release và các cờ tương ứng theo tài liệu JDK.
- **Incubator module**: thường cần `--add-modules jdk.incubator...`, **không tương đương preview**.
- **Native access controls** hoặc cấu hình JVM/runtime khác: có flags riêng, không được bật tự động bằng `--enable-preview`.
- **Javadoc** và `///`: một **công cụ/tính năng tài liệu chuẩn**, không mặc định làm ứng dụng phải chạy với preview.

Trước khi thêm cờ vào một ví dụ, đọc JEP/Javadoc **đúng bản JDK** và ghi rõ *lý do* dùng cờ.

## 3. Công thức soạn một ví dụ chất lượng

Mỗi ví dụ nên có tối thiểu năm phần theo thứ tự:

1. **Ngữ cảnh/mục tiêu:** ví dụ kiểm tra một hàm định dạng hoặc cách dùng một API.
2. **Điều kiện chạy:** JDK, OS khi cần, file name, dependencies, preview flags và input.
3. **Mã nguồn ngắn, độc lập:** không dùng `...` làm Java executable, không giấu import quan trọng.
4. **Lệnh chạy + kết quả dự kiến:** stdout/exception/exit code, quy tắc xác định PASS.
5. **Giới hạn + phép thử khác:** dữ liệu biên, lỗi input, khả năng không áp dụng cho môi trường thật.

### 3.1. Mẫu tài liệu nên áp dụng trong dự án

```text
Tên ví dụ: <một hành vi cụ thể>
JDK tối thiểu: <bản đủ tính năng>
JDK đã kiểm chứng: <vendor + build cụ thể>
Trạng thái tính năng: standard / preview / incubator
OS/shell: <chỉ ghi nếu có khác biệt đáng kể>
Thư viện ngoài: none / group:artifact:version
File: <ClassName.java hoặc relative/path>
Input: <giá trị cụ thể, không chứa secrets>

  [code block hoàn chỉnh]

Compile: <lệnh chính xác>
Run: <lệnh chính xác>
Expected stdout: <đầu ra cố định>
Expected stderr/exit code: <nếu có>

Giới hạn: <điều mà đoạn mã KHÔNG chứng minh>
```

Bạn không nhất thiết phải trình bày toàn bộ mẫu cho **mỗi dòng code trong Javadoc**, nhưng ví dụ copy/chạy được phải có đủ các thông tin ở **ngay gần nó hoặc trong tài liệu được liên kết rõ ràng**. Không bắt người đọc dò qua nhiều trang mới tìm ra phiên bản và dependencies.

### 3.2. Thế nào là “ngắn”?

“Ngắn” không có nghĩa **bỏ mọi kiểm tra lỗi**. Hãy chọn một hành vi, vài dòng setup tối thiểu và một hoặc hai assertions dễ xác minh. Với API có nhiều điều kiện (network, TLS, database, concurrency), một **ví dụ nhỏ kèm điều kiện môi trường thật rõ** thường tốt hơn 50 dòng dựng mọi thứ một cách nửa vời.

| Ví dụ | Chất lượng | Lý do |
| --- | --- | --- |
| `var value = service.fetch();`, không có `service` | Chỉ là fragment | Không biên dịch độc lập |
| File `Example.java` có main + input cụ thể | Có thể chạy | Tái hiện được |
| File có main, JDK version, lệnh và output | **Đáng tin cậy hơn** | Phân biệt lỗi môi trường và lỗi logic |
| File có kiểm thử input sai và giới hạn áp dụng | **Hoàn chỉnh về minh họa** | Không đánh đồng happy path với toàn bộ contract |

### 3.3. Kết quả cố định tốt hơn kết quả phụ thuộc máy

Tránh kiểu:

```java
// Không nên dùng làm expected output cố định:
System.out.println(System.currentTimeMillis());
System.out.println(java.util.Locale.getDefault());
System.out.println(System.getenv("TOKEN"));
```

Timestamp, locale và secrets thuộc môi trường của người chạy. Thay bằng **input cố định** hoặc truyền `Clock`, `ZoneId`, `Locale` được xác định minh bạch. **Không bao giờ** in API tokens/credentials vào hướng dẫn hay CI logs.

## 4. Ví dụ chuẩn đầu tiên: file chạy được trên Java 23+

### 4.1. Bài toán và điều kiện

Tạo một nhãn hiển thị từ text, loại khoảng trắng đầu/cuối và chuyển sang chữ hoa theo **`Locale.ROOT`**, để kết quả không thay đổi khi máy người học có locale khác. Ví dụ này **không** truy cập mạng, filesystem hoặc dữ liệu thật.

**Điều kiện:** **JDK 23 trở lên**; phần API xử lý chuỗi đã ổn định từ trước Java 23, còn ví dụ dùng **`///` Javadoc Markdown**, được chuẩn hóa bởi **JEP 467/Java 23**. Không có dependency ngoài JDK, không cần `--enable-preview`.

### 4.2. Tạo `VerifiedExample.java`

```java
import java.util.Locale;

/// Converts text into a normalized, display-only label.
///
/// # Example
///
/// ```java
/// String label = VerifiedExample.format("  java 23  ");
/// System.out.println(label); // [JAVA 23]
/// ```
///
/// The conversion uses [Locale#ROOT] to avoid depending on the
/// default locale of the machine running the program.
public final class VerifiedExample {
    private VerifiedExample() { }

    /// Returns a trimmed, uppercase label surrounded by brackets.
    ///
    /// @param raw the text to format; must not be blank or null
    /// @return a label such as `[JAVA 23]`
    /// @throws IllegalArgumentException if raw is null or blank
    public static String format(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("raw must not be blank");
        }
        String normalized = raw.strip().toUpperCase(Locale.ROOT);
        return "[" + normalized + "]";
    }

    /// Runs the small example using a fixed input.
    ///
    /// @param args command-line arguments (unused)
    public static void main(String[] args) {
        System.out.println(format("  java 23  "));
    }
}
```

Đây là **một file hoàn chỉnh**: mọi import, class name, constructor, method và `main` đều có. Không cần tạo `package-info.java`, không cần database, không đọc environment variables.

**Các chi tiết đáng học:**

- `import java.util.Locale;` nêu rõ dependency trong Java SE.
- `///` tạo **Markdown documentation comments**; fenced code block mô tả cách gọi method.
- `[Locale#ROOT]` là Javadoc Markdown link tới field của `Locale` (standard doclet sẽ phân giải khi sinh docs).
- `raw == null || raw.isBlank()` xử lý null bằng short-circuit, rồi mới xử lý chuỗi rỗng/whitespace.
- `Locale.ROOT` giúp tránh thay đổi case conversion do default locale; ví dụ chỉ dùng input ASCII để output dễ dự đoán.
- `@throws` và `@return` mô tả điều kiện quan sát được của method, không chỉ lời khẳng định chung chung.

### 4.3. Biên dịch và chạy

Trên Bash:

```bash
javac --version
java --version

javac --release 23 -encoding UTF-8 VerifiedExample.java
java VerifiedExample
```

Trên Windows PowerShell 5.1:

```powershell
javac --version
java --version
javac --release 23 -encoding UTF-8 VerifiedExample.java
java VerifiedExample
```

**Expected stdout:**

```text
[JAVA 23]
```

**Expected stderr:** rỗng trong điều kiện bình thường. **Exit code:** `0`. Trên JDK mới, `javac --release 23` chỉ dùng được nếu compiler còn hỗ trợ target 23 (kiểm tra `javac --help`); nếu một JDK tương lai bỏ target này, dùng toolchain phù hợp.

### 4.4. Dùng source-file mode khi chỉ cần chạy nhanh

```bash
java VerifiedExample.java
```

Lệnh `java <file>.java` có từ trước Java 23; Java launcher biên dịch nguồn trong bộ nhớ để chạy main. Nó **không tương đương** với sinh các file `.class` để xuất bản. Nếu cần xác minh class-file target của `javac --release 23`, dùng:

```bash
javap -verbose VerifiedExample
```

Với output của compiler target Java 23 **không dùng preview**, version class thường là **major `67`, minor `0`**. Java 23 preview class file có thể là **`67.65535`** với quy tắc chạy khác; **không** đánh đồng hai trường hợp.

### 4.5. Vì sao code fence trong Javadoc chưa phải một phép thử?

Một **fenced code block** trong `///` comment được **render thành code HTML**, nhưng standard doclet **không tự biên dịch và chạy nó**. Ví dụ có thể được render đẹp dù gọi một method không tồn tại.

Để kiểm chứng, hãy dùng **file `VerifiedExample.java` thực sự** và một test. Bạn có thể biên dịch bài kiểm thử ở phần tiếp theo, hoặc dùng chính `main` để smoke test. **Đừng tuyên bố “Javadoc build PASS nên ví dụ chạy đúng”.**

## 5. Thêm test nhỏ, bao phủ cả dữ liệu sai

### 5.1. `VerifiedExampleTest.java` không cần framework ngoài

Bài test có hai mục tiêu: xác nhận đầu ra với input hợp lệ và xác nhận **`IllegalArgumentException`** khi input null/blank. Tạo file `VerifiedExampleTest.java` **bên cạnh file `VerifiedExample.java`**:

```java
public final class VerifiedExampleTest {
    private static void equalsText(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "expected=" + expected + ", actual=" + actual
            );
        }
    }

    private static void rejects(String raw) {
        try {
            VerifiedExample.format(raw);
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            equalsText("raw must not be blank", expected.getMessage());
        }
    }

    public static void main(String[] args) {
        equalsText("[JAVA 23]",
            VerifiedExample.format("  java 23  "));
        equalsText("[ABC]", VerifiedExample.format("abc"));
        rejects(null);
        rejects("  ");
        System.out.println("ALL_EXAMPLE_TESTS_PASSED");
    }
}
```

Chạy với **JDK có hỗ trợ `--release 23`**:

```bash
javac --release 23 -encoding UTF-8 \
    VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
```

Trên PowerShell dùng một dòng cho `javac`:

```powershell
javac --release 23 -encoding UTF-8 VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
```

**Expected stdout:**

```text
ALL_EXAMPLE_TESTS_PASSED
```

Nếu một check không đạt, chương trình ném `AssertionError` và kết thúc với exit code khác 0. Đây là **test chạy độc lập với `-ea`** vì ta tự ném lỗi; không phụ thuộc liệu Java assertions được bật hay không.

### 5.2. Một ví dụ âm có kết quả dự kiến

**Đừng chỉ viết “null sẽ bị từ chối” mà không cho người học cách kiểm chứng.** Có thể dùng JShell:

```java
VerifiedExample.format(null);
```

**Đây là snippet để chạy trong JShell** sau khi class đã có trên classpath. Khi dùng JShell mặc định, class không package cần được nhìn thấy trong classpath; bạn có thể chạy:

```bash
jshell --class-path .
```

Tuy nhiên **JShell có những giới hạn riêng khi tham chiếu classes thuộc unnamed package**. Để có phép thử ổn định, **ưu tiên `VerifiedExampleTest.java`** ở mục 5.1 thay vì dựa vào các câu lệnh JShell tùy môi trường.

**Expected failure của method `format(null)`:** `IllegalArgumentException` với message `raw must not be blank`. Trong một automated negative test, **PASS** có nghĩa là bắt được **đúng loại exception**; không phải mọi lỗi runtime đều là tín hiệu tốt.

### 5.3. Không biến ví dụ thành bộ benchmark

`VerifiedExampleTest` chỉ xác nhận **correctness** của một hàm định dạng trên vài inputs. Nó không đo throughput, latency hoặc garbage collection. Với bài toán hiệu năng, cần JMH hoặc một công cụ đo thích hợp, warmup, nhiều iterations và môi trường kiểm soát; không lấy một lần gọi `System.nanoTime` làm benchmark đáng tin cậy.

## 6. Sinh Javadoc để kiểm tra cả tài liệu

Với cùng `VerifiedExample.java`:

```bash
javadoc -d docs \
    -encoding UTF-8 \
    -docencoding UTF-8 \
    -charset UTF-8 \
    -Xdoclint:all \
    VerifiedExample.java
```

PowerShell:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all VerifiedExample.java
```

**Điều kiện:** chạy trong **project thực hành riêng**, có quyền ghi thư mục `docs`; Javadoc dùng **standard doclet** từ JDK 23 trở lên. Không cần `--enable-preview` chỉ vì `///` Markdown comments.

Kiểm tra trang `docs/VerifiedExample.html`:

1. Summary của class và method phải xuất hiện.
2. Tiêu đề **Example** được render và cấp heading hợp lý trong page.
3. Code fence có ngôn ngữ `java` không bị gộp vào paragraph.
4. Link tới `Locale.ROOT` được phân giải đúng.
5. `@param`, `@return` và `@throws` của `format(String)` xuất hiện rõ.
6. Không có lỗi doclint, dangling documentation comments hoặc link target không tồn tại.

**`javadoc -Xdoclint:all` không tự đảm bảo code trong Markdown fence biên dịch được.** Vì vậy pipeline chất lượng cần cả **build source/tests** và **build docs**. Khi docs phức tạp, kiểm tra HTML bằng trình duyệt/accessibility tooling theo yêu cầu.

## 7. Chọn cách biểu diễn code trong Javadoc

### 7.1. Ba hình thức có ý nghĩa khác nhau

| Hình thức | Khi nào dùng | Có tự được biên dịch/kiểm thử? |
| --- | --- | --- |
| **Code span** ``value`` trong `///` | Một biểu thức/token ngắn | **Không** |
| **Markdown fenced block** | Vài dòng Java hoặc shell minh họa rõ ràng | **Không**; doclet chỉ render |
| **JavaDoc `{@snippet}` — JEP 413** | Ví dụ có nhu cầu highlight/link/region, nguồn riêng để test | **Không tự chạy**, nhưng external/hybrid snippet dễ đưa vào test |

JavaDoc `{@snippet}` đã xuất hiện từ **JDK 18 (JEP 413)**, trước Javadoc Markdown Java 23. **Không gọi đây là “preview Java 23”** và không bật `--enable-preview` để dùng tag này.

Một nguyên tắc khác: nếu mẫu **chỉ là đoạn method body**, phải ghi rõ “fragment”; nếu ví dụ yêu cầu **copy thành file**, hãy ghi đầy đủ `import`, `public class` và `main`.

### 7.2. Fenced block trong `///`: đơn giản, dễ đọc

```java
/// Creates a normalized display label.
///
/// Example:
///
/// ```java
/// String value = VerifiedExample.format(" java ");
/// System.out.println(value); // [JAVA]
/// ```
///
/// The example assumes [VerifiedExample#format(String)] is available.
class FencedExampleGuide { }
```

Fenced block rất phù hợp khi chỉ có một hai lời gọi và **không cần markup của snippet**. Standard doclet nhận CommonMark code fences; các `{@link}` đặt bên trong code span/fence được coi là **text literal**, không được resolve thành link.

**Điều kiện còn thiếu nếu copy 2 dòng ở trên:** chúng cần đặt trong một method/JShell và `VerifiedExample` phải tồn tại. Bởi vậy tài liệu chất lượng nên chỉ rõ **đây là đoạn trích**, đồng thời có một file runnable như mục 4 để làm nguồn kiểm chứng.

### 7.3. `{@snippet}` nội tuyến: có định dạng và khả năng tham chiếu

Một comment Java 23+ có thể chứa:

```java
/// Shows how a normalized value can be printed.
///
/// {@snippet :
///     String label = VerifiedExample.format(" java ");
///     System.out.println(label);
/// }
public final class InlineSnippetGuide { }
```

Cú pháp:

- `{@snippet :` bắt đầu inline snippet; cần dấu **colon `:` và newline** trước nội dung.
- `/// }` đóng **inline JavaDoc tag** ở comment tương ứng.
- Nội dung snippet có thể dùng dấu ngoặc nhọn cân đối; không cần escape `<`, `>` và `&` thành HTML entities.
- Cần **đọc Javadoc thực tế** để xác nhận indentation và trình bày.

Đoạn code bên trong `{@snippet}` ở trên vẫn **không tự compile/run**. Muốn kiểm thử, đưa cùng logic vào test executable hoặc chọn **external snippet** từ source thật. Không cố biến một snippet fragment thành file Java độc lập nếu thiếu class/method wrapper.

### 7.4. External snippet: giữ code mẫu trong file có thể test

Với ví dụ có vòng đời dài, thư viện có thể lưu **source của ví dụ** trong thư mục `snippet-files` cùng package source và gọi từ Javadoc bằng tag `{@snippet file="..." region="..."}`.

Một cấu trúc mẫu **người học tạo trong project riêng**:

```text
example-project/
  VerifiedExample.java
  SnippetReference.java
  snippet-files/
    FormatSnippet.java
```

Nội dung `SnippetReference.java`:

```java
/// Provides an externally maintained, testable example.
///
/// {@snippet file="FormatSnippet.java" region="use"}
public final class SnippetReference { }
```

Nội dung `snippet-files/FormatSnippet.java`:

```java
public final class FormatSnippet {
    public static void main(String[] args) {
        // @start region="use"
        System.out.println(
            VerifiedExample.format("  java 23 ")
        );
        // @end
    }
}
```

**Đây là mã mẫu cho một project của người học, không phải file đang được tạo bởi Worker.** Có thể biên dịch/kiểm chứng cả source ví dụ:

```bash
javac --release 23 -d out \
    VerifiedExample.java snippet-files/FormatSnippet.java
java -cp out FormatSnippet
```

**Expected stdout:**

```text
[JAVA 23]
```

Khi sinh Javadoc:

```bash
javadoc -d docs -Xdoclint:all \
    VerifiedExample.java SnippetReference.java
```

Standard doclet tìm external snippets qua thư mục `snippet-files` theo quy tắc `@snippet`, hoặc qua `--snippet-path` khi bạn chủ động đặt snippet sources vào vị trí khác. Marker `// @start region="use"` và `// @end` giúp hiển thị **chỉ vùng liên quan**, thay vì cả wrapper class.

**Cần phân biệt:**

- **Ví dụ chạy thật** là `FormatSnippet.main`, có thể test trong CI.
- **Ví dụ hiển thị trong docs** là vùng `use` được `@snippet` chọn.
- Một file snippet có thể có nhiều regions cho nhiều use cases, nhưng phải giữ tên vùng và code đồng bộ.
- **Không giả định doclet tự compile file external snippet**: tự thêm `javac`/tests vào pipeline.
- Cấu hình `--snippet-path` thuộc **đầu vào của doclet**, không phải classpath cho JVM khi chạy test.

### 7.5. Hybrid snippet và tính nhất quán

JavaDoc cũng cho phép **hybrid snippets**: cùng một tag vừa chứa nội dung inline vừa trỏ đến file external. Doclet kiểm tra sự tương đương của hai phần hiển thị theo quy tắc snippet, nhưng **không kiểm chứng hành vi runtime**.

Hybrid hữu ích khi người đọc cần thấy code ngay trong source comment **và** có một nguồn code có thể test. Tuy nhiên nó tăng chi phí bảo trì vì phải giữ hai bản phù hợp. Với ví dụ mới, thường nên chọn:

- **Inline snippet** cho ví dụ cực ngắn, ít thay đổi và có một test khác bảo vệ logic.
- **External snippet** khi độ tin cậy thực thi quan trọng, code cần imports/wrapper hoặc thường được refactor.
- **Fenced block** khi chỉ muốn trình bày 2–3 lời gọi mà không có chức năng snippet bổ sung.

### 7.6. Dùng inline code cho token, không cho cả chương trình

Ví dụ một contract có thể viết:

```java
/// Returns `null` only when the supplied value is missing.
///
/// Use [String#isBlank()] to check a non-null string.
class TokenGuide { }
```

Trong comment này:

- Backticks đánh dấu **literal Java token**.
- `[String#isBlank()]` là JavaDoc-aware link.
- Không cần fenced block dài nếu chỉ muốn nói về **một phương thức**.

**Giới hạn của `@snippet`:** markup comments và region selectors phải viết đúng cú pháp; đừng tự chế thêm `@highlight`/`@replace` vào một Markdown code fence rồi mong Javadoc diễn giải chúng như snippet directives.

## 8. Ví dụ thứ hai: cùng ý tưởng nhưng khác trạng thái theo JDK

Để viết docs bền vững, bạn cần phân biệt **source còn giữ được** với **binary của preview cũ không dùng lại được**.

### 8.1. `ModuleImportExample.java`

```java
import module java.base;

public final class ModuleImportExample {
    public static void main(String[] args) {
        int sum = List.of(2, 4, 6).stream()
            .mapToInt(Integer::intValue)
            .sum();
        System.out.println("sum=" + sum);
    }
}
```

**Expected stdout:**

```text
sum=12
```

### 8.2. Hai cách chạy, hai trạng thái tính năng

| Tái hiện lịch sử Java 23 | Dùng JDK 25+ đã final |
| --- | --- |
| **JDK 23** của compiler và runtime | **JDK 25+**, cả compiler/runtime |
| **JEP 476 — preview** | **JEP 511 — standard** |
| `javac --enable-preview --release 23 ModuleImportExample.java` | `javac --release 25 ModuleImportExample.java` |
| `java --enable-preview ModuleImportExample` | `java ModuleImportExample` |
| Class có thể mang **67.65535** | Class **69.0** trên target Java 25 |

**Không** lấy class preview 67.65535 đã build ở Java 23 rồi đưa nguyên sang JVM 25: JVM không load preview class file của release khác, dù có bật `--enable-preview` ở JVM 25. **Biên dịch lại từ source** với API/cú pháp của release đích.

### 8.3. Cách ghi chú phiên bản chuẩn trong tài liệu

Một mô tả chính xác:

> “Ví dụ dùng module import, từng là **preview ở Java 23 (JEP 476)**; từ **Java 25 (JEP 511)** cú pháp đã **chuẩn hóa**. Các lệnh dưới đây dành cho JDK 25+. Muốn tái hiện Java 23, dùng JDK 23 và bật preview ở cả compile/run.”

Mô tả **không chính xác**:

> “Java 23 có `import module`, nên trên mọi Java mới đều phải thêm `--enable-preview`.”

**Nguyên tắc giữ lại lâu dài:** kiểm tra **JEP cuối cùng, JavaDoc hiện hành và bản JDK mục tiêu**, không xem các bài hướng dẫn preview cũ là cấu hình production mặc định.

## 9. Ghi rõ điều kiện môi trường khi ví dụ không thuần Java

### 9.1. Các điều kiện thường bị bỏ sót

| Yếu tố môi trường | Khi cần ghi | Cách để ví dụ tái lập |
| --- | --- | --- |
| **Locale** | Sắp xếp, uppercase/lowercase, format số/ngày | `Locale.ROOT` hoặc locale cụ thể |
| **Timezone** | Parse/format thời gian, lịch | `ZoneId.of("UTC")` hoặc zone tường minh |
| **Encoding** | Đọc/ghi text, Unicode, shell console | `StandardCharsets.UTF_8`, `-encoding UTF-8` |
| **Randomness** | Shuffle, IDs, thử nghiệm xác suất | Seed cố định **chỉ trong tests**, không cho security tokens |
| **Wall clock** | Expiry, scheduling, TTL | `Clock.fixed(...)` trong tests |
| **Network** | HTTP, TLS, proxy, DNS | Mock/local server hoặc URL/ports/timeout rõ |
| **Filesystem** | File paths, permissions, symlinks | Thư mục demo riêng và paths tương đối |
| **Native code** | JNI/FFM, shared libraries | OS/architecture, native-access policy, library location |
| **External dependencies** | Maven/Gradle libraries | Version cụ thể, repository, license, dependency resolution |
| **Concurrency** | Virtual threads, scheduling, cancellation | Assertions về kết quả, không cố định thứ tự chạy |

**Tránh đưa ví dụ sử dụng credentials vào bài học.** Nếu cần authentication, dùng fake tokens hoặc test doubles, không yêu cầu người học copy secrets vào source code. **Không** bật `trust-all` TLS hoặc bỏ kiểm tra certificate chỉ để demo “chạy nhanh”.

### 9.2. Giữ ngày giờ cố định

Ví dụ Java 23+ có kết quả không phụ thuộc đồng hồ máy:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

public final class FixedClockExample {
    public static void main(String[] args) {
        Clock clock = Clock.fixed(
            Instant.parse("2026-01-02T03:04:05Z"),
            ZoneOffset.UTC
        );
        System.out.println(Instant.now(clock));
    }
}
```

**JDK:** Java 23+ (toàn bộ APIs dùng ở đây đã chuẩn hóa trước Java 23). **Thư viện ngoài:** không. **Expected stdout:**

```text
2026-01-02T03:04:05Z
```

Chạy:

```bash
javac --release 23 FixedClockExample.java
java FixedClockExample
```

**Đừng đưa `Instant.now()` không tham số vào một expected-output test cố định.** `Clock.fixed(...)` biến đầu vào thời gian thành một dependency được kiểm soát rõ.

### 9.3. Có nên ghi cả OS/shell?

Nếu ví dụ chỉ dùng `javac` và `java` một dòng, lệnh có thể giống nhau trên Bash/PowerShell. Khi cần:

- **Bash**: dấu `\` ở cuối dòng để nối lệnh.
- **PowerShell**: nên dùng **một dòng** (hoặc backtick continuation theo PowerShell, vốn dễ sai khi có trailing space).
- **Windows paths**: `C:\...` khác đường dẫn POSIX; dùng paths tương đối khi có thể.
- **Exit code**: Bash dùng `$?`; PowerShell dùng `$LASTEXITCODE` cho chương trình ngoài, cần hiểu khác biệt với `$?` trong PowerShell.

Không hiển thị một block Bash nhiều dòng rồi gắn nhãn “dùng cho mọi terminal”. **Lệnh được copy không chạy chính là lỗi tài liệu**, dù mã Java đúng.

## 10. Chẩn đoán các ví dụ “chạy trên máy tôi”

| Triệu chứng | Nguyên nhân có thể | Điều cần sửa trong tài liệu |
| --- | --- | --- |
| `cannot find symbol` ở `List` hoặc `Collectors` | Thiếu `import` hoặc dùng module imports với target chưa hỗ trợ | Cung cấp **import đầy đủ**, ghi rõ module-import preview/final |
| `class X is public, should be declared in a file named X.java` | Tên file khác `public class` | Ghi chính xác **tên file** |
| `Could not find or load main class` | `-cp` sai, package hoặc output directory sai | Chỉ rõ **classpath root** và binary class name |
| Java 21 biên dịch nguồn `///` nhưng docs không như mong đợi | JavaDoc Markdown chưa được hỗ trợ như JDK 23+ | Dùng toolchain **JDK 23+** để sinh Javadoc Markdown |
| `@snippet` hiện chữ thô/không thấy code | Tag trong code span, syntax sai hoặc tài liệu không qua standard doclet | Di chuyển tag ra khỏi literal code, kiểm tra `{@snippet}` |
| `cannot find snippet file` | Thiếu `snippet-files` hoặc `--snippet-path` sai | Publish/include snippet source và kiểm tra đường dẫn |
| Markdown fence hiển thị đẹp nhưng test không chạy | Code trong fence **không được Javadoc compile** | Thêm file runnable hoặc external snippet có tests |
| `invalid source release ... with --enable-preview` | Compiler và target Java preview không cùng release | Chọn đúng JDK hoặc cập nhật source sang final API |
| `UnsupportedClassVersionError` cho `67.65535` | Class preview Java 23 chạy trên JVM sai version/chưa bật preview | Biên dịch lại hoặc dùng đúng JDK 23 + cờ runtime |
| Expected output chứa ngày hiện tại | Dùng wall clock trực tiếp | Inject `Clock.fixed(...)` |
| Expected output khác theo máy | Locale, zone, encoding, file path hoặc thứ tự iteration | Làm rõ những dependencies này |
| Test chạy nhưng warning Javadoc tăng | Thiếu `@param`, link lỗi, documentation comments bị tách | Bật doclint, sửa trước khi publish |
| Lệnh Bash `\` xuống dòng không chạy PowerShell | Dùng sai cú pháp shell | Cung cấp một dòng tương đương cho Windows |
| Ví dụ yêu cầu token thực hoặc tắt TLS verify | Thiết kế demo không an toàn | Thay bằng test double/local mock, giữ validation |

### 10.1. Lỗi Java source và lỗi Javadoc là hai loại khác nhau

**Java compiler** trả lời “chương trình có hợp lệ dưới source/API level này không?”. **Javadoc standard doclet** trả lời “documentation comment có thể sinh HTML không, các tags/links có đúng ở mức nó kiểm tra không?”.

Ví dụ:

```java
/// Example:
///
/// ```java
/// int result = DoesNotExist.calculate(2);
/// ```
public class DocOnlyExample { }
```

Source ở trên **có thể biên dịch bình thường** (vì `DoesNotExist.calculate` chỉ là **text trong doc comment**), và Javadoc **có thể render được code fence**. Tuy nhiên phép gọi không chạy vì `DoesNotExist` không có. Đây là lý do tài liệu cần **liên kết với file/test thật**, không chỉ “xem HTML có code”.

### 10.2. Lỗi block tag trong JavaDoc Markdown

Một `///` documentation comment **phải liền dòng**. Muốn tạo khoảng trắng **trong cùng comment**, viết một dòng có tiền tố `///`:

```java
/// Returns the parsed value.
///
/// The input must be a decimal integer.
///
/// @param raw the text to parse
/// @return the parsed integer
public static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

Đoạn này là **method fragment**, phải đặt trong một class để biên dịch; nó minh họa bố cục `///` comment và `@param`/`@return`. **Không** đặt dòng trống không có `///` giữa hai phần: lúc đó comment bị tách, phần trước có thể không còn gắn với declaration.

**Thứ tự:** main description trước, block tags `@param`/`@return`/`@throws` sau. Nội dung ở sau block tag đầu tiên thuộc block-tag section, không tự trở thành một paragraph mới của main description.

### 10.3. Lỗi phép thử âm không xác định kỳ vọng

Một hướng dẫn “thử input null và thấy lỗi” **quá mơ hồ**:

- Nên kỳ vọng **`IllegalArgumentException`**, không phải bất kỳ `Throwable` nào.
- Nên biết **message** nếu contract kiểm soát nó.
- Nên giữ input cố định.
- Nên phân biệt lỗi **do ứng dụng cố tình phát hiện** với lỗi **do thiếu classpath, JVM flags hoặc phiên bản JDK**.

Trong `VerifiedExampleTest`, nhánh `rejects(...)` là **test âm thành công** khi phương thức ném đúng `IllegalArgumentException`. Một `NullPointerException` bất ngờ hoặc `NoClassDefFoundError` không phải PASS của test này.

### 10.4. Lỗi tài liệu về quyền truy cập

Code `Files.readString(Path.of("config.txt"))` có thể hoàn toàn hợp lệ mà ví dụ **không chạy được** vì không có file `config.txt`. Nếu tài liệu bắt buộc dùng file, hãy đưa **nội dung mẫu**, đường dẫn và nơi chạy lệnh. Tương tự cho:

- JDBC: database URL/schema, credentials giả lập và quyền truy cập.
- TLS: certificate, truststore, hostname và policy.
- HTTP: local server/port, timeout, mock, proxy.
- JNI/FFM: native library, OS/architecture, native access flags.

Đối với bài hướng dẫn cơ bản, **chọn ví dụ thuần JDK và không I/O** giúp người học tập trung vào một API thay vì giải quyết sự cố hạ tầng.

## 11. Quy trình CI kiểm tra tính tái lập

### 11.1. Một pipeline nhỏ nhưng có ba cổng kiểm soát

```text
         README / Javadoc / code examples
                       |
               1) Compile source
                  --release 23
                       |
               2) Execute tests
                  stdout/exit code
                       |
               3) Generate docs
                  doclint / links
                       |
                  Review HTML
                       |
                  READY TO MERGE
```

Để tái hiện ví dụ `VerifiedExample` trong project bài tập:

```bash
# Bash: dừng khi một lệnh thất bại.
set -e
javac --release 23 -encoding UTF-8 \
    VerifiedExample.java VerifiedExampleTest.java
java VerifiedExampleTest
javadoc -d docs -Xdoclint:all \
    -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
    VerifiedExample.java
```

Trên **Windows PowerShell 5.1**, nên kiểm tra `$LASTEXITCODE` cho mỗi công cụ ngoài:

```powershell
javac --release 23 -encoding UTF-8 VerifiedExample.java VerifiedExampleTest.java
if ($LASTEXITCODE -ne 0) { throw 'javac failed' }

java VerifiedExampleTest
if ($LASTEXITCODE -ne 0) { throw 'tests failed' }

javadoc -d docs -Xdoclint:all -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 VerifiedExample.java
if ($LASTEXITCODE -ne 0) { throw 'javadoc failed' }
```

**Điều kiện:** đây là **lệnh dành cho project thực hành có quyền ghi file**, không phải nhiệm vụ Worker phải chạy tại repository hiện tại. Nếu Javadoc đã có thư mục output, bạn có thể chọn `docs-new` để tránh vô tình trộn artifacts cũ. Nếu cần **fail build khi có warnings**, xem `javadoc -Werror` và phân loại warning phù hợp; tránh tắt hàng loạt kiểm tra chỉ để xuất bản được.

### 11.2. Ba môi trường test thường cần tách

| Lane | Toolchain | Mục tiêu |
| --- | --- | --- |
| **API floor** | Compiler `javac --release 23` (nếu được hỗ trợ) | Chứng minh source không dùng Java SE API sau 23 |
| **Runtime floor** | **JVM 23 thực** nếu sản phẩm hỗ trợ Java 23 | Chứng minh chạy thật trên bản tối thiểu |
| **Current JDK** | JDK 25/26/27 theo chính sách của tổ chức | Phát hiện regression, API changes, warnings/docs differences |

Không gộp **API floor** và **runtime floor** thành một assertion. `--release 23` kiểm compiler target; **không thay thế** phép chạy chương trình trên một JVM 23 thật.

Nếu Java 23 không còn thuộc runtime được hỗ trợ của sản phẩm, **không nhất thiết giữ một production CI lane Java 23**; lúc đó tài liệu có thể ghi rõ “cú pháp bắt đầu từ Java 23, kiểm thử runtime trên JDK 25+”. Sự rõ ràng này tốt hơn việc duy trì runtime cũ không có yêu cầu thực.

### 11.3. Không chỉ test `main`, hãy test cả nội dung “nhìn thấy”

Với `javadoc`, các mục cần xác minh:

1. Summary và mô tả API có đúng và không bị mất do comment `///` bị tách.
2. Link như `[Locale#ROOT]` mở đúng API.
3. Code fence và `{@snippet}` được render theo kỳ vọng.
4. `@param`, `@return`, `@throws` không bị đặt sai vị trí.
5. External snippet file, region markers và `--snippet-path` được cấu hình đúng.
6. Không có HTML markup không an toàn hoặc dữ liệu bí mật trong docs.

Tránh snapshot **toàn bộ HTML byte-for-byte** khi không cần: CSS, cấu trúc navigation và mức heading có thể đổi theo JDK/doclet. Kiểm **nội dung và cấu trúc logic** trước, sau đó kiểm hình thức nếu sản phẩm có yêu cầu giao diện.

### 11.4. Bảng nghiệm thu có thể tự chấm

| ID | Phép thử | Điều kiện PASS |
| --- | --- | --- |
| **D01** | Có ghi phiên bản JDK và tính ổn định? | Rõ Java 23+ stable, preview ở nơi cần |
| **D02** | Tên file và `public class` khớp? | `VerifiedExample.java` chứa `VerifiedExample` |
| **D03** | `javac --release 23` | Biên dịch thành công bằng JDK hỗ trợ target |
| **D04** | Chạy `java VerifiedExample` | Stdout chính xác `[JAVA 23]` |
| **D05** | Chạy `java VerifiedExampleTest` | `ALL_EXAMPLE_TESTS_PASSED` |
| **D06** | Input null/blank | `IllegalArgumentException` đúng contract |
| **D07** | Tạo Javadoc Markdown | Có HTML mô tả class/method |
| **D08** | Code fence và link | Có code block và `Locale.ROOT` link |
| **D09** | External snippet trong project mẫu | `FormatSnippet` chạy ra `[JAVA 23]` |
| **D10** | Test với source JDK25 final module imports | `sum=12`, không preview |
| **D11** | Đọc `javap` khi cần target version | Nhận biết `67.0` và `67.65535` khác nhau |
| **D12** | Ghi giới hạn và assumptions | Không coi demo là security/benchmark |
| **D13** | Lệnh Windows | Có hướng dẫn PowerShell tương đương |
| **D14** | Quản lý output và test artifacts | Không ghi đè file thật/không đưa secrets vào docs |

**D07–D09** cần người học có project riêng để sinh HTML/compile snippet source. Chỉ kiểm tra text Markdown hoặc `javadoc` exit code không đủ để kết luận toàn bộ giao diện docs là hoàn hảo.

## 12. Một quy tắc biên tập giúp tránh lỗi về lâu dài

### 12.1. Mã và lời giải phải cùng một nguồn sự thật

Nếu một library API có method:

```java
public static String format(String raw) {
    // ...
}
```

Thì code sample phải gọi đúng **`format(String)`** trên class có thật, và test phải chạy **chính lời gọi đó**. Khi library đổi method name, docs cần được review/compile theo cùng commit; tránh copy một ví dụ vào nhiều README, blog và JavaDoc rồi để chúng khác nhau.

**Ưu tiên:** external `@snippet` từ source thực, test trong CI, và link từ docs tới example file khi có thể. Nhưng không ép một fragment nhỏ thành một repository subproject lớn chỉ để tạo hình thức “tự động hóa”.

### 12.2. Comment “works everywhere” là quá mạnh

Thay vì:

> “Works on any Java and any operating system.”

Hãy viết:

> “Dùng Java SE APIs và `///` Markdown docs được hỗ trợ từ **JDK 23**. Ví dụ đã kiểm thử với **OpenJDK 25.0.1**, không có external dependencies và dùng input cố định. Chưa chứng minh hành vi trên mọi JDK vendor/OS.”

Ghi **phạm vi đã kiểm chứng**, không dự đoán cho mọi môi trường. Nếu user cần kiến trúc đa hệ điều hành, bổ sung matrix test trong CI.

### 12.3. Khi ví dụ trở nên dài

Nếu code gồm quá nhiều setup TLS/database/config, tách thành:

- **Ví dụ ngắn trong Javadoc** chỉ minh họa method.
- **Một project mẫu riêng** có test, dependencies, README và scripts.
- **Liên kết** từ API docs tới project mẫu với version tag/commit đáng tin cậy.

Trong Javadoc Markdown, người đọc thường muốn hiểu **API contract**. Một đoạn 100 dòng startup scaffolding có thể làm thông tin chính bị chìm, gây khó duy trì.

### 12.4. Cập nhật ví dụ khi JDK thay đổi

Khi đổi JDK mục tiêu:

1. Kiểm tra JEP/Javadoc/release notes của tính năng.
2. Xác định code đang dùng stable, preview hay incubator.
3. Biên dịch với `--release` mới phù hợp.
4. Chạy lại unit tests và negative tests.
5. Sinh Javadoc bằng standard doclet mới và kiểm links/snippets.
6. Ghi lại **JDK đã kiểm thử** và giữ thông tin về bản tối thiểu **đúng**.
7. Nếu preview đã final, loại bỏ cờ preview **sau khi cập nhật source/logic**, không chỉ đổi lời chú thích.
8. Nếu feature bị rút, không tuyên bố snippet vẫn là production-ready.

Các bước này áp dụng cả cho những tính năng Java khác, không chỉ Javadoc Markdown.

## 13. Bài tập thực hành và đáp án định hướng

### Bài 1 — Bổ sung điều kiện chạy

Một tài liệu chỉ có:

```java
System.out.println("hello".toUpperCase());
```

Hãy viết lại **thông tin tối thiểu** để người học chạy được một chương trình hoàn chỉnh.

**Gợi ý:** khai báo file `GreetingExample.java`, tạo `public final class GreetingExample` với `public static void main`, ghi JDK tối thiểu, không có thư viện ngoài, `javac`/`java` commands và stdout `HELLO`. Đoạn một dòng ở trên **không phải full source file**.

### Bài 2 — Kiểm tra phiên bản đúng sự thật

Tác giả biên dịch bằng **JDK 25 `javac --release 23`** và chạy bằng JVM 25. Có thể ghi “verified on Java 23 runtime” không?

**Đáp án:** **không**. Compiler kiểm tra source/API level 23, nhưng JVM thực tế là 25. Ghi “source compiled with `--release 23` on JDK 25; runtime tested JDK 25”, hoặc chạy thêm JVM 23 thực nếu cần bằng chứng tương thích runtime tối thiểu.

### Bài 3 — Chọn flag đúng

Hai ví dụ:

1. Javadoc `///`, `String.strip` và `Locale.ROOT`.
2. `import module java.base;` dùng compiler/JVM **JDK 23**.

Ví dụ nào cần `--enable-preview`?

**Đáp án:** ví dụ 1 **không cần**; ví dụ 2 **cần** `javac --enable-preview --release 23` và `java --enable-preview` khi tái hiện Java 23 preview. Nếu dùng module import trên **JDK 25+** đã final, không cần cờ preview.

### Bài 4 — Code fence không phải test

Tài liệu có đoạn:

```java
/// ```java
/// MissingApi.doWork();
/// ```
class DocumentationOnly { }
```

Vì sao `javac` và `javadoc` có thể thành công, nhưng ví dụ vẫn sai?

**Đáp án:** `MissingApi.doWork()` chỉ là **text Markdown trong comment**, không phải lời gọi Java executable. Phải đưa logic vào một source file/test biên dịch và chạy được, hoặc ghi rõ đây là pseudocode không runnable.

### Bài 5 — Làm output có thể dự đoán

Đổi ví dụ:

```java
System.out.println(java.time.Instant.now());
```

thành một chương trình có **stdout cố định**.

**Gợi ý:** dùng `Clock.fixed(Instant.parse("2026-01-02T03:04:05Z"), ZoneOffset.UTC)` và `Instant.now(clock)` như mục 9.2. Ghi điều kiện JDK và expected stdout.

### Bài 6 — Viết test âm có mục đích

Hãy thử `VerifiedExample.format(null)` và `VerifiedExample.format("  ")`.

**Đáp án:** cả hai phải ném **`IllegalArgumentException`** với message `raw must not be blank`. Test PASS khi bắt đúng exception; một lỗi `ClassNotFoundException` do classpath sai không được tính PASS.

### Bài 7 — Chọn external snippet

Một team thường xuyên thay đổi implementation của `VerifiedExample.format`. Họ đặt code mẫu lặp trong 5 trang Javadoc và chỉ kiểm HTML có render được. Nên cải thiện thế nào?

**Gợi ý:** dùng **source ví dụ duy nhất** trong `snippet-files` hoặc project tests, chia regions để các trang Javadoc dẫn chiếu; compile và test ví dụ trong CI. Với đoạn chỉ 1–2 dòng, có thể vẫn dùng inline snippet nhưng phải có **test bảo vệ logic**.

### Bài 8 — Phân biệt snippet path và classpath

`javadoc --snippet-path samples` tìm được ví dụ external nhưng `java FormatSnippet` báo không tìm thấy class. Vì sao?

**Đáp án:** `--snippet-path` chỉ giúp **doclet tìm source snippet**; JVM cần `.class` được biên dịch và **classpath/module-path đúng**, ví dụ `javac -d out ...` rồi `java -cp out FormatSnippet`.

### Bài 9 — Lệnh chạy trên hai hệ điều hành

Một câu lệnh Bash có ba dòng, mỗi dòng nối bằng `\`. Team copy vào PowerShell 5.1 và thất bại. Có cần sửa Java source không?

**Đáp án:** không nhất thiết. Sửa **shell instructions**, cung cấp lệnh `javac`/`javadoc` trên **một dòng** cho PowerShell và ghi rõ nơi chạy. Không nhầm lỗi shell parsing với lỗi Java API.

### Bài 10 — Trạng thái preview và binary compatibility

Một class Java 23 preview có class-file version **67.65535**. Sau khi tính năng final ở Java 25, mang class cũ lên JVM 25 và thêm `--enable-preview` có làm chạy được không?

**Đáp án:** không. JVM 25 không nhận preview class file của **release 23**. Cần **biên dịch lại từ source** theo API/cú pháp Java 25 và test; nếu ứng dụng chỉ dùng final features, không bật preview chỉ để mang dấu vết cũ.

### Bài 11 — Điều kiện hạ tầng

Bạn phải đưa một ví dụ TLS handshake vào API docs. Hãy liệt kê những điều kiện không được bỏ qua.

**Gợi ý:** JVM/JDK/provider, TLS version, hostname/SNI, truststore và certificate hợp lệ, TLS termination point, port, timeout, native/provider flags nếu liên quan, expected handshake result và cách không đưa private key/credentials vào docs. Nếu bài chỉ cần giải thích Javadoc Markdown, ưu tiên ví dụ không yêu cầu dựng hạ tầng TLS.

### Bài 12 — Kiểm thử documentation khi nâng JDK

Tài liệu API được tạo bằng JDK 23, sau đó nâng doclet lên JDK 27. Bạn có nên coi thay đổi CSS class, thứ tự attributes hoặc HTML whitespace là lỗi chức năng ngay không?

**Đáp án:** không. Kiểm tra **summary, headings, code blocks/snippets, Java API links, tags, accessibility và tính đúng của ví dụ chạy thật**. Ghi version JDK dùng generate docs, và chỉ dùng golden HTML snapshots ở mức thực sự cần thiết.

### 13.1. Thang điểm đánh giá tài liệu ví dụ

| Thành phần | Điểm | Tiêu chí |
| --- | ---: | --- |
| **Phiên bản và điều kiện** | 20 | JDK tối thiểu, JDK đã thử, feature status, dependencies, flags |
| **Mã nguồn** | 20 | Ngắn, hoàn chỉnh khi yêu cầu runnable, imports/file name đúng |
| **Lệnh chạy** | 15 | Copy được, shell/path/classpath rõ |
| **Output và lỗi** | 15 | Stdout/exception/exit code dự kiến, input cố định |
| **Kiểm thử và Javadoc** | 15 | Source/tests chạy, `javadoc` + doclint, links/snippets |
| **Giới hạn và an toàn** | 10 | Không hứa quá phạm vi, không lộ secrets/bỏ TLS verification |
| **Bảo trì theo JDK** | 5 | Preview/final được cập nhật, không trộn runtime target |
| **Tổng** | **100** | Có thể kiểm độc lập bằng bảng D01–D14 |

## 14. Checklist gửi pull request

```text
[ ] Nêu rõ một hành vi mà ví dụ cần chứng minh
[ ] Ghi rõ JDK tối thiểu, JDK đã chạy thực nghiệm và vendor/build
[ ] Phân loại feature: standard, preview hay incubator
[ ] Nếu JDK 23+ Markdown Javadoc, không bật preview chỉ vì ///
[ ] Mọi class source runnable có đúng file name, imports, package, main
[ ] Fragment không runnable được ghi nhãn minh họa rõ ràng
[ ] Có input cố định, expected stdout và kỳ vọng với lỗi/exit code
[ ] Không dùng wall clock, default locale hoặc randomness ngầm khi so output
[ ] Không dùng secrets thật, trust-all TLS hoặc file system ngoài ý muốn
[ ] Lệnh Bash và PowerShell không dùng lẫn syntax nối dòng
[ ] java --version, javac --version và --release được phân biệt
[ ] Có test dương và test âm cho hợp đồng quan trọng
[ ] Source/external snippet đã compile/test, không chỉ render đẹp
[ ] javadoc sinh được output; doclint, JavaDoc links và snippet regions đúng
[ ] Documentation comment /// liên tục, không mất nội dung do dòng trống
[ ] CI chạy trên JDK được dự án hỗ trợ, test runtime floor nếu cần
[ ] Không copy binary preview cũ sang JVM phát hành khác
[ ] Có giới hạn áp dụng, không coi demo là benchmark hay sandbox
[ ] Khi API/JDK thay đổi, cập nhật source, tests, docs và ghi chú phiên bản
```

## 15. Tài liệu chính thức và cách đối chiếu

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): Javadoc Markdown `///` được chuẩn hóa từ **Java 23**.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): CommonMark code fences, JavaDoc links và `{@snippet}` trong comment `///`.
- [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): quy tắc JavaDoc tags, snippets, links, comments và output structure.
- [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): `{@snippet}` đã được hỗ trợ từ **JDK 18**, không phải preview Java 23.
- [Oracle JDK 23 — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/23/javadoc/snippets.html): inline, external, hybrid, `snippet-files`, regions và nguyên tắc kiểm thử snippets.
- [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-d`, encoding, `-Xdoclint`, `-Werror` và standard doclet.
- [Oracle JDK 23 — `javac` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--release`, `--enable-preview` và compiler behavior.
- [Oracle JDK 23 — `java` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): source-file mode và cách chạy chương trình.
- [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476): trạng thái module import **preview tại Java 23**.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): module import **chuẩn hóa tại Java 25**.
- [OpenJDK — JEP 484: Class-File API](https://openjdk.org/jeps/484) và [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): hai API quanh Java 23 được chuẩn hóa tại **Java 24**, giúp cập nhật code examples cũ.
- [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): đối chiếu `{@snippet}` và Markdown docs trên JDK hiện hành.
- [Oracle JDK 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): kiểm tra mốc standard/preview trước khi ghi flags trong tài liệu.

**Tổng kết:** Một ví dụ Java đáng tin cậy phải **ngắn nhưng tái hiện được**: tên file, JDK tối thiểu, JDK đã thử, dependencies, flags, lệnh biên dịch/chạy và **expected output** cần rõ ràng. Với Java 23, `///` Markdown Javadoc đã **chuẩn** (JEP 467); `{@snippet}` đã có từ JDK 18 (JEP 413). **Fenced code và snippets chỉ giúp hiển thị code**, không tự bảo đảm khả năng thực thi; muốn chứng minh phải có source/test thật. Khi di trú preview như module import Java 23 sang bản final Java 25, cần **biên dịch lại và kiểm thử theo JDK mới**, không mang nguyên class preview cũ hay tiếp tục thêm flags không cần thiết.
