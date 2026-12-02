# Dòng trống có `///` và ranh giới kết thúc comment

## 1. Quy tắc cốt lõi của Markdown Javadoc từ Java 23

**JEP 467 — Markdown Documentation Comments** bổ sung cú pháp viết tài liệu API trực tiếp trong source Java bằng những dòng **`///`** liên tiếp, chứa nội dung Markdown theo CommonMark cùng các thẻ JavaDoc. Tính năng này **chính thức từ JDK 23**, không phải preview, và vẫn được hỗ trợ trong **JDK 24–27**.

Quy tắc quan trọng nhất của bài:

> **Muốn có một dòng trống bên trong Markdown documentation comment, dòng source đó vẫn phải bắt đầu bằng `///`. Một dòng vật lý rỗng không chứa `///` kết thúc nhóm comment đang có. Nếu thêm nhóm `///` khác gần khai báo hơn, standard doclet chọn nhóm gần khai báo và không ghép nhóm trước.**

Mẫu đúng:

```java
/// Đoạn mô tả đầu.
///
/// Đoạn mô tả thứ hai.
public final class CorrectDoc { }
```

Mẫu sai nếu chủ đích là **một** documentation comment có hai đoạn:

```java
/// Đoạn mô tả đầu.

/// Đoạn mô tả thứ hai.
public final class SplitDoc { }
```

Ở mẫu sai, khoảng trống không có `///` tách source thành **hai groups**. Comment đầu tiên là **dangling comment**; chỉ đoạn gần `SplitDoc` được dùng làm Javadoc cho class. Source Java **vẫn có thể biên dịch bình thường**, khiến lỗi mất đoạn mô tả trong HTML dễ bị bỏ qua.

Đây là bài **“Dòng trống có /// và ranh giới kết thúc comment”** thuộc chương **Javadoc Markdown** trong module **JAVA_VERSION_JAVA23**. Bám sát định hướng chỉ học kiến thức **còn áp dụng trên Java hiện đại**: quy tắc từ Java 23 tiếp tục hiệu lực trên JDK 27, không cần `--enable-preview` và không bắt buộc vận hành trên bản JDK 23 cũ để sử dụng.

**Mục tiêu:** phân biệt **source-comment boundary** và **Markdown paragraph boundary**, nhận diện comments bị ngắt, viết code fences/list/tags đúng, biết cách kiểm tra tài liệu bằng `javadoc` và tránh formatter làm mất mô tả API.

Nguồn: [OpenJDK JEP 467](https://openjdk.org/jeps/467), [Oracle JDK 23 Markdown Javadoc Guide](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html), [Oracle JDK 23 Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html), [Oracle JDK 27 Markdown Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 2. Những loại comment cần phân biệt

| Cú pháp trong Java source | Loại | `javadoc` dùng làm mô tả API? |
| --- | --- | --- |
| `// Ghi chú nội bộ` | Comment cuối dòng thông thường | **Không** |
| `/* Ghi chú nội bộ */` | Comment khối thông thường | **Không** |
| `/** Mô tả API. */` | Documentation comment truyền thống | **Có** |
| `/// Mô tả API.` | Một dòng của Markdown documentation comment | **Có**, nếu được gắn đúng declaration |
| `    /// Mô tả có thụt đầu dòng.` | Markdown documentation comment | **Có**; cho phép whitespace đầu dòng |
| `///` trên dòng riêng | Dòng comment có nội dung **rỗng** | **Giữ nguyên nhóm**, tạo blank line trong Markdown |
| `///   ` | Dòng comment có toàn whitespace sau prefix | **Giữ nguyên nhóm** |
| Dòng nguồn hoàn toàn rỗng | Không có `///` | **Ngắt nhóm** documentation comment |
| `//// nhiều slash` | Bắt đầu bằng `///` | Nội dung còn ký tự `/`, **không** nên dùng làm dòng trống |

Đặc tả nói các Markdown documentation comments gồm những **dòng nguồn liên tiếp**, mỗi dòng bắt đầu bằng **optional whitespace rồi đến ba dấu slash**. Vì vậy:

```java
int code = 200; /// Comment sau statement
```

không phải cú pháp phù hợp để document biến `code`: có Java source **đứng trước `///` trên cùng dòng**. Đặt documentation comment thành những **dòng riêng trước declaration**.

Các declaration có thể có Javadoc gồm module, package, type, field, constructor, method, enum constants… Một `///` nằm trước biến cục bộ trong method body **không tự làm biến đó trở thành API** xuất trong HTML.

### 2.1. Markdown comments và traditional comments cùng tồn tại

```java
/** Tài liệu theo Javadoc truyền thống. */
public class OldStyle { }

/// Tài liệu theo Markdown.
public class NewStyle { }
```

Cả hai đều hợp lệ. Tuy nhiên, **chỉ một documentation comment được chọn cho mỗi declaration**; các comments khác kiểu hoặc nhiều nhóm `///` liền kề **không** tự nối thành một tài liệu.

## 3. Dòng `///` trống tạo paragraph boundary **bên trong một comment**

### 3.1. Hai đoạn văn đúng cách

```java
/// Đọc dữ liệu đã được chuẩn hóa.
///
/// Trả về phần tử theo thứ tự xuất hiện trong nguồn.
public final class DataReader {
    private DataReader() { }
}
```

Sau khi bỏ delimiter, Markdown nhận nội dung tương đương:

```text
Đọc dữ liệu đã được chuẩn hóa.

Trả về phần tử theo thứ tự xuất hiện trong nguồn.
```

Đó là **hai Markdown paragraphs nhưng chỉ một Java documentation comment**. Vì cả ba dòng source đều bắt đầu `///`, cả hai đoạn được đưa vào HTML của `DataReader`.

Trường hợp sau cũng đúng:

```java
    /// Đoạn thứ nhất.
    /// 
    /// Đoạn thứ hai.
    void process() { }
```

Các dấu cách **trước** `///` là indentation của source. Khoảng trắng **sau** `///` được xử lý theo quy tắc Markdown; dù dòng giữa có một dấu cách sau delimiter, nó vẫn là một **dòng trắng trong nội dung tài liệu**, không phải ranh giới kết thúc source comment.

### 3.2. Một paragraph so với hai paragraphs

```java
/// A.
/// B.
void oneParagraph() { }
```

Hai dòng văn bản liền nhau thường cùng một paragraph (soft line break) theo CommonMark.

```java
/// A.
///
/// B.
void twoParagraphs() { }
```

Vẫn một comment nhưng có **hai paragraphs**, nhờ một dòng `///` trống.

```java
/// A.

/// B.
void twoComments() { }
```

Đây lại là **hai comments**, và **chỉ B** là mô tả gắn với `twoComments()`. Không gọi một dòng rỗng vật lý là Markdown paragraph separator trong hoàn cảnh này: nó **kết thúc nhóm `///` trước khi CommonMark xử lý nội dung**.

### 3.3. Heading và list vẫn thuộc một comment

```java
/// Bộ xử lý nhãn hiển thị.
///
/// # Các bước xử lý
///
/// - Đọc nguồn.
/// - Loại khoảng trắng.
/// - Giữ nguyên thứ tự.
///
/// Xem thêm [String#strip()].
public final class Labels {
    private Labels() { }
}
```

Các dòng `///` ngăn đoạn, danh sách và heading nhưng **không chia source comment**. Standard doclet tự điều chỉnh heading level khi đưa Markdown vào vị trí phù hợp của tài liệu API.

## 4. Dòng nguồn không có `///` sẽ chia comment

### 4.1. Khoảng trắng vật lý làm nhóm đầu bị bỏ

```java
/// Summary quan trọng cho API.
/// Đây là hợp đồng người dùng cần đọc.

/// Một câu khác đứng gần declaration nhất.
public final class SplitComment {
    private SplitComment() { }
}
```

Cách đọc chính xác:

1. Nhóm **A** gồm hai dòng `///` đầu tiên.
2. Dòng trống vật lý **không có `///`** chấm dứt nhóm A.
3. Nhóm **B** bắt đầu tại dòng `/// Một câu khác...`.
4. Với declaration `SplitComment`, Javadoc chọn nhóm **B gần declaration nhất**.
5. Nhóm A trở thành **dangling**, không được hợp nhất với nhóm B.

Sửa một dòng:

```java
/// Summary quan trọng cho API.
/// Đây là hợp đồng người dùng cần đọc.
///
/// Một câu khác đứng gần declaration nhất.
public final class SplitComment {
    private SplitComment() { }
}
```

### 4.2. `//` và `/* ... */` cũng ngắt chuỗi

```java
/// Summary A.
// Chỉ là ghi chú thông thường.
/// Mô tả B.
void doWork() { }
```

`//` ở giữa **không** bắt đầu bằng `///`, nên A và B là **hai nhóm comments**. Điều tương tự xảy ra với `/* ghi chú */` xen giữa. Nếu nội dung thích hợp cho người sử dụng API, viết nó thành một dòng `///`; nếu chỉ dành cho người bảo trì, chuyển ghi chú thường sang một vị trí khác để không ngắt Javadoc.

### 4.3. Hai kiểu Javadoc không tự ghép

```java
/** Mô tả theo kiểu cũ. */
/// Mô tả theo Markdown gần khai báo hơn.
public class MixedComment { }
```

Chúng là **hai documentation comments riêng biệt**, không phải một comment có hai phần. Standard doclet lấy comment gần declaration nhất. Khi di trú `/** ... */` sang `///`, phải chuyển **trọn nội dung** và tránh để lại comments chồng chéo.

## 5. Hai loại ranh giới ở hai tầng

```mermaid
flowchart TD
    A[Java source] --> B{Dòng bắt đầu bằng optional whitespace + ///?}
    B -->|Có| C[Thêm nội dung vào nhóm documentation comment]
    C --> A
    B -->|Không| D[Kết thúc nhóm]
    D --> E[Chọn comment phù hợp gần declaration]
    E --> F[Chuẩn hóa indentation và bỏ ///]
    F --> G[CommonMark paragraphs / lists / code fences]
    G --> H[Javadoc tags và links]
    H --> I[HTML của API]
```

| Tầng | Dấu hiệu | Ý nghĩa |
| --- | --- | --- |
| **Java source** | Nhiều dòng liên tiếp bắt đầu bằng `///` | **Một documentation comment** |
| **Java source** | Dòng trắng vật lý, `//` hoặc comment khác không có `///` | **Kết thúc** nhóm |
| **Markdown** | Dòng trống **sau khi bỏ `///`** | Phân chia **paragraphs** hoặc các Markdown blocks |
| **JavaDoc association** | Comment gần declaration hợp lệ | Xác định **một comment** được gắn |
| **Rendering** | Markdown + Javadoc tags | Sinh HTML thể hiện tài liệu |

**Không đồng nhất số dòng trắng với số comments**. Một nhóm comment có thể chứa nhiều paragraphs, code blocks và lists; ngược lại hai nhóm comments có thể cùng nhìn giống một đoạn văn dài trong Java source nhưng không được phép nối tự động.

## 6. Whitespace và indentation: vì sao formatter cần hiểu `///`?

Oracle JDK 23 Documentation Comment Specification mô tả ba bước xử lý nội dung:

1. Loại **leading whitespace** của dòng nguồn và ba dấu slash đầu tiên.
2. Dịch nội dung các dòng sang trái theo **mức thụt đầu dòng nhỏ nhất của các dòng không rỗng**.
3. Giữ whitespace **còn lại** ở đầu và cuối dòng, vì nó có thể tạo indented code blocks, list continuation hoặc hard line breaks trong Markdown.

```java
public final class IndentationDemo {
    /// Đoạn mô tả.
    ///
    ///     Một dòng indented code block.
    ///
    /// Đoạn kết thúc.
    public void run() { }
}
```

Trong ví dụ, các dấu cách **trước `///`** là indentation Java source, không làm ngắt nhóm. Các dấu cách **sau `///`** là phần nội dung Markdown sau bước chuẩn hóa.

Hai lỗi formatter hay gặp:

- **Xóa nguyên dòng `///` rỗng** khi “clean up whitespace”, vô tình tạo ra hai nhóm comments.
- **Tự điều chỉnh indentation sau `///`** làm code block hoặc list render khác ý định của tác giả.

Biến `///   ` thành `///` để trim trailing spaces thường vẫn giữ comment liên tiếp. Nhưng xóa **cả tiền tố `///`** hoặc biến thành dòng vật lý trống **làm đổi ranh giới**.

## 7. Lab JDK 23+: class có hai đoạn, heading, code fence và tags

Tạo file **`src/docs/ParagraphDemo23.java`**. Chương trình dùng Java API ổn định; **`///`** là tính năng Java 23 cần thực hành:

````java
package docs;

/// Cung cấp phép chuẩn hóa nhãn hiển thị.
///
/// Nhãn đầu vào có thể có khoảng trắng ở hai đầu.
/// Phép chuẩn hóa không làm thay đổi chuỗi nguồn.
///
/// # Ví dụ
///
/// ```java
/// String label = ParagraphDemo23.normalize("  Java 23  ");
/// System.out.println(label); // Java 23
/// ```
///
/// Xem thêm [String#strip()] để hiểu cách loại whitespace.
public final class ParagraphDemo23 {
    private ParagraphDemo23() { }

    /// Chuẩn hóa một nhãn bằng cách loại whitespace ở hai đầu.
    ///
    /// `input` phải khác `null`.
    ///
    /// @param input nhãn cần chuẩn hóa
    /// @return chuỗi sau khi loại whitespace ở hai đầu
    /// @throws NullPointerException nếu `input` là `null`
    public static String normalize(String input) {
        return java.util.Objects.requireNonNull(input, "input").strip();
    }
}
````

**Lưu ý về code fence trong bài viết:** Để hiển thị source có fence **ba backticks** bên trong, bài học sử dụng một fence **bốn backticks bên ngoài**. Khi chép vào file Java thật, chỉ lấy các dòng **trong code block**, không chép fence bốn backticks của bài viết.

Các điểm cần nhớ:

- Cả summary, paragraph thứ hai, heading, ví dụ và câu cuối **là một nhóm `///`**, gắn với class.
- Các dòng mở/đóng Markdown code fence **cũng phải bắt đầu `///`**. Backticks trong nội dung là ký hiệu Markdown, **không** phải ký hiệu kết thúc Java comment.
- Comment của `normalize` có `///` trước `@param`, giữ **main description và block tags cùng một comment**.
- `String.strip()` và `Objects.requireNonNull` đều không cần preview flags.

### 7.1. Biên dịch và sinh HTML

Chạy từ working directory chứa `src/`:

```bash
java --version
javac --version
javadoc --version

# Dùng JDK 23-27 hoặc compiler còn hỗ trợ --release 23.
javac --release 23 -d out src/docs/ParagraphDemo23.java

# Javadoc là tool riêng, không cần --enable-preview.
javadoc -d api-docs -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all src/docs/ParagraphDemo23.java
```

Trên Windows PowerShell, đặt lệnh `javadoc` trên một dòng hoặc dùng continuation của PowerShell thay cho `\` của Bash.

Mở file **`api-docs/docs/ParagraphDemo23.html`**. Kiểm tra summary, **đoạn văn thứ hai**, heading “Ví dụ”, khối mã Java, link `String.strip()` và phần documentation của `normalize` gồm tham số, kết quả, exception.

**Không bắt buộc HTML từ JDK 23 và JDK 27 giống nhau từng byte.** Layout của standard doclet có thể thay đổi; kiểm tra **ý nghĩa và nội dung**. `javac` có thể thành công ngay cả khi tác giả lỡ ngắt comments, và `-Xdoclint:all` không được bảo đảm phát hiện mọi dangling comment.

## 8. Lab đối chứng: thay một dòng và mất đoạn đầu

Tạo **`src/docs/SplitParagraph23.java`**:

```java
package docs;

/// Đoạn A cần xuất hiện trong Javadoc.
/// Đây là thông tin quan trọng về API.

/// Đoạn B đứng gần khai báo nhất.
public final class SplitParagraph23 {
    private SplitParagraph23() { }
}
```

Sinh Javadoc:

```bash
javadoc -d split-docs -encoding UTF-8 -docencoding UTF-8 \
    src/docs/SplitParagraph23.java
```

Trong **`split-docs/docs/SplitParagraph23.html`**, chỉ đoạn B là comment gắn với class. Nhóm A đã kết thúc do dòng trắng vật lý.

Sửa một dòng:

```java
/// Đoạn A cần xuất hiện trong Javadoc.
/// Đây là thông tin quan trọng về API.
///
/// Đoạn B đứng gần khai báo nhất.
public final class SplitParagraph23 {
    private SplitParagraph23() { }
}
```

Sinh lại Javadoc vào **output directory mới**, xác nhận **cả hai đoạn A và B** xuất hiện. Điều đó chứng minh rằng một dòng `///` rỗng có tác dụng ở **cấp cấu trúc**, không chỉ ở style.

## 9. Code fences: backticks không đóng `///` comment

Đoạn đúng:

````java
/// Ví dụ dùng API:
///
/// ```java
/// String name = "Ada";
///
/// System.out.println(name);
/// ```
public void showExample() { }
````

**Hai hệ thống cú pháp khác nhau:**

- `///` trên mỗi dòng là tiền tố **Java source**, xác định một nhóm documentation comment.
- Hai dấu fence mở/đóng **sau `///`** chỉ là nội dung **Markdown**.
- Dòng `///` giữa hai lệnh tạo **một dòng trống bên trong code fence**, không kết thúc comment.
- Một dòng chỉ có fence marker **không có `///`** không phải cách đóng comment Java, thậm chí có thể khiến source không compile.

Đoạn sai nếu mong một fenced code block duy nhất:

````java
/// ```java
/// int a = 1;

/// int b = 2;
/// ```
public void brokenFence() { }
````

Dòng vật lý trống chia nhóm, khiến comment gắn với method chỉ còn phần từ `int b = 2;` đến fence kết thúc. Trình render có thể sinh HTML không như mong đợi mà **không báo lỗi Markdown rõ ràng**.

### 9.1. Lợi ích của `///` khi ví dụ chứa `*/`

Trong Javadoc truyền thống `/** ... */`, chuỗi `*/` kết thúc comment khối. Nhưng `///` là comment cuối dòng, nên có thể chứa chuỗi đó trong code example:

````java
/// Một ví dụ chứa comment Java:
///
/// ```java
/// /* begin */
/// String regex = ".*/";
/// // Comment thường nằm trong ví dụ
/// ```
public void demo() { }
````

**Mọi dòng thuộc tài liệu vẫn phải mang `///`**. Dòng `/// // Comment thường...` là một dòng tài liệu chứa văn bản `//`, khác với một dòng `//` độc lập chen giữa hai nhóm `///`.

## 10. `@param`, `@return` và dòng `///` ngăn đoạn

JavaDoc chia comment thành **main description** rồi các **block tags**. Các tags `@param`, `@return` và `@throws` cần nằm trong **cùng documentation comment** với summary nếu muốn mô tả method đầy đủ.

Ví dụ đúng:

```java
/// Ghép hai phần nhãn thành một chuỗi.
///
/// Hàm trả về nhãn có một dấu cách ở giữa.
///
/// @param left nhãn bên trái
/// @param right nhãn bên phải
/// @return chuỗi ghép của hai nhãn
public static String combine(String left, String right) {
    return left + " " + right;
}
```

Nếu dòng `///` trước `@param` bị thay bằng dòng trắng vật lý:

```java
/// Ghép hai phần nhãn thành một chuỗi.
/// Hàm trả về nhãn có một dấu cách ở giữa.

/// @param left nhãn bên trái
/// @param right nhãn bên phải
/// @return chuỗi ghép của hai nhãn
public static String combine(String left, String right) {
    return left + " " + right;
}
```

thì nhóm gần method chỉ chứa **block tags**; main description phía trước đã bị tách và bỏ. Đừng cho rằng `@param` sẽ tự lấy câu mô tả nằm trong comment group khác.

**Một bẫy riêng:** Sau block tag đầu tiên, thêm một dòng `///` rỗng rồi viết câu bình thường **không tự quay trở lại main description**. Phần đó có thể được xem là **nội dung của tag đang mở** cho đến tag tiếp theo. Mẫu dễ bảo trì là: **summary và prose trước; một dòng `///` trống; các block tags sau**.

Nếu muốn hiển thị chuỗi `@param` như văn bản thay vì JavaDoc tag, đặt nó trong một Markdown inline code span hoặc code block. Javadoc tags bên trong vùng literal được xử lý như **văn bản**, không tự tạo tag.

## 11. Vị trí comment so với declaration

Documentation comment nên đặt **ngay trước declaration** được mô tả, trước annotation, modifier và các từ khóa tạo declaration:

```java
/// Mô tả API của method.
@Deprecated(forRemoval = false)
public void olderButSupported() { }
```

Không chen một declaration khác vào giữa comment và đích:

```java
/// Lẽ ra muốn document method process.
private static final int LIMIT = 5;
public void process() { }
```

Comment trên nằm gần **field `LIMIT`** hơn. Nó không tự chuyển xuống method `process()` chỉ vì câu văn nói về method. Sửa số dòng `///` sẽ không giải quyết được việc **gắn sai declaration**.

Markdown documentation comments cũng áp dụng cho package và module khi viết trong `package-info.java` hoặc `module-info.java` theo đúng vị trí declaration của chúng. Quy tắc **mọi dòng thuộc nhóm phải có `///`** không thay đổi.

## 12. Kiểm tra bằng CI: compile chưa đủ để xác nhận nội dung

Một workflow kiểm tra Javadoc nên có ba lớp:

### 12.1. Source review

Khi review vùng `///`:

1. Tìm các dòng trắng vật lý nằm giữa hai dòng `///` vốn được dự định là một comment.
2. Tìm dòng `//` hoặc `/* ... */` xen trong một nhóm.
3. Kiểm tra mọi dòng của **fenced code block** đều bắt đầu bằng `///`.
4. Kiểm tra `@param/@return/@throws` không bị tách khỏi summary.
5. Kiểm tra comment nằm trước **đúng declaration**, trước annotations.
6. Kiểm tra formatter/editor có thay thế `///` rỗng thành dòng trống vật lý hay không.

Một diff rất nhỏ có thể làm mất mô tả:

```diff
 /// Mô tả quan trọng.
-///
+
 /// Đoạn giải thích bổ sung.
 public void process() { }
```

**Đó không phải thay đổi whitespace thuần túy.** Dòng `///` bị xóa khiến nhóm trước bị tách khỏi nhóm sau.

### 12.2. Sinh Javadoc và bật doclint

```bash
javadoc -d api-docs -encoding UTF-8 -docencoding UTF-8 \
    -Xdoclint:all src/docs/ParagraphDemo23.java
```

`-Xdoclint:all` giúp phát hiện một số lỗi về tags, references và HTML tùy trường hợp; **không bảo đảm** phát hiện mọi dangling comment. Một comment B hợp lệ đứng gần declaration có thể tạo HTML bình thường, mặc dù tác giả đã vô tình đánh mất nội dung A.

### 12.3. Kiểm tra nội dung HTML được sinh

Với API quan trọng, có thể thêm smoke test:

- File HTML class/method cần document đã được tạo.
- Có cả **câu giới thiệu A** và **câu bổ sung B**.
- Sections Parameters/Returns/Throws xuất hiện khi cần.
- Code examples được render thành code blocks, links được resolve.

Không so sánh **nguyên văn toàn bộ HTML** giữa JDK 23 và 27; standard doclet có thể thay đổi markup/structure hợp lệ theo phiên bản. Dùng HTML parser hoặc kiểm tra **nội dung có ý nghĩa** trong target JDK tương ứng.

## 13. Công cụ nâng cao: `Elements.getDocCommentKind`

Java Compiler API trong `javax.lang.model.util.Elements` hỗ trợ đọc documentation comments được gắn với elements:

- `getDocComment(Element)` trả nội dung comment đã trích và chuẩn hóa theo contract API.
- `getDocCommentKind(Element)` phân biệt loại comment, trong đó `Elements.DocCommentKind.END_OF_LINE` tương ứng `///` và `TRADITIONAL` tương ứng `/** ... */`.

**Giới hạn:** `getDocComment` của một element chỉ trả comment được gắn. Nó **không liệt kê mọi dangling comment groups** đã bị loại khỏi API docs. Nếu xây tool migration/lint phát hiện nguồn bị tách, phải kết hợp source-position/token analysis với compiler API, không chỉ gọi `getDocComment` và cho rằng mọi đoạn đã được giữ.

Ví dụ, converter `/** ... */` sang `///` tạo:

```java
/// Đoạn A.

/// Đoạn B.
public void m() { }
```

đã làm **mất đoạn A khỏi documentation comment của method**, dù code biên dịch. Đó là lỗi migration **có ảnh hưởng học thuật và vận hành**, không phải một khác biệt style.

Nguồn: [Oracle JDK 23 Elements API](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html), [Oracle JDK 27 Elements API](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/util/Elements.html).

## 14. Bảng lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân phổ biến | Cách khắc phục |
| --- | --- | --- |
| HTML chỉ có đoạn cuối | Dòng trắng vật lý chia nhóm `///` | Thay bằng `///` trống và sinh lại docs |
| Có `@return` nhưng mất summary | Dòng nguồn trắng đứng trước tags | Giữ `///` trên dòng ngăn description và tags |
| Fenced code bị render thành literal text | Một dòng thiếu `///` hoặc fence markers thiếu cặp | Giữ tiền tố trên **tất cả dòng** và kiểm tra HTML |
| Mô tả A mất nhưng B vẫn còn | Hai nhóm comments, B gần declaration | Dùng một nhóm hoặc nối bằng `///` trống |
| Xuất hiện dấu slash dư | Dùng `////` như dòng trắng | Dùng `///` |
| Code block bị biến thành prose | Whitespace sau `///` không đúng | Kiểm tra indentation hoặc dùng fenced code |
| `javac` PASS nhưng Javadoc mất nội dung | Compiler không biết tác giả muốn hai đoạn trong một group | Sinh `javadoc` và kiểm tra HTML |
| Formatter làm mất phần mở đầu | Xóa toàn bộ dòng `///` trống | Điều chỉnh formatter và review diff |
| `///` trước local variable không có trang Javadoc | Local variables không phải public API declaration được standard doclet document như method/class | Viết comment ở declaration phù hợp |
| `///` không được nhận diện trên toolchain JDK 21 | JEP 467 bổ sung từ JDK 23 | Dùng JDK 23+ hoặc traditional Javadoc khi target thấp hơn |
| Tưởng bắt buộc `--enable-preview` | Nhầm JEP 467 với các preview của Java 23 | JEP 467 **chính thức**, không cần preview |
| Link `[Type#member()]` sai | Reference không tồn tại hoặc chưa được resolve | Dùng doclint và sửa JavaDoc link |

## 15. Bài tập có đáp án: phân loại ranh giới comments

Với mỗi đoạn, hãy xác định **có bao nhiêu nhóm `///`** và **nhóm nào được Javadoc gắn với method**.

### A1 — Dòng `///` trống

```java
/// Alpha.
///
/// Beta.
void a() { }
```

**Đáp án:** Một nhóm; cả Alpha và Beta thuộc một comment, tạo hai Markdown paragraphs.

### A2 — Dòng trắng vật lý

```java
/// Alpha.

/// Beta.
void b() { }
```

**Đáp án:** Hai nhóm; chỉ Beta được gắn với `b()`. Alpha là dangling.

### A3 — Comment `//` thông thường xen giữa

```java
/// Alpha.
// Ghi chú chỉ dành cho người đọc source.
/// Beta.
void c() { }
```

**Đáp án:** Hai nhóm; comment thông thường chia nhóm; chỉ Beta gần declaration nhất được dùng.

### A4 — Thụt đầu dòng và khoảng trắng

```java
    /// Alpha.
    /// 
    /// Beta.
    void d() { }
```

**Đáp án:** Một nhóm, hai paragraphs. Whitespace đầu dòng trước `///` được phép; dòng giữa có `///` nên không cắt nhóm.

### A5 — Bốn dấu slash

```java
/// Alpha.
//// Ký tự slash còn lại.
/// Beta.
void e() { }
```

**Đáp án:** Vẫn một nhóm vì `////` bắt đầu bằng `///`, nhưng nội dung sau khi bỏ ba dấu slash còn **một ký tự slash**, nên không phải dòng trống. Không khuyến nghị cú pháp này để ngăn hai đoạn.

### A6 — JavaDoc block tag

```java
/// Kiểm tra tác vụ.
///
/// @return true khi xử lý thành công
public boolean f() { return true; }
```

**Đáp án:** Một nhóm; có main description cùng tag `@return`. Đây là cách hợp lệ để có khoảng trắng trước block tags.

**Điều cần phân biệt:** Số comment groups và số HTML paragraphs là **hai chỉ số khác nhau**. Với A5, một dòng có dấu slash dư có thể tạo prose không như ý, nhưng không làm comment group kết thúc.

## 16. Bài tập thực hành mở rộng

### Bài tập B — Sửa mô tả bị thất lạc

```java
/// Trả mã trạng thái thao tác.
/// Mã 0 là thành công.

/// @return mã trạng thái
public static int status() {
    return 0;
}
```

**Yêu cầu:** sửa **một dòng** sao cho mô tả gồm cả hai câu và tag `@return`. Đáp án: thay dòng trắng vật lý bằng **`///`**, giữ các dòng khác.

### Bài tập C — Code fence có dòng trống bên trong

Viết một Markdown Javadoc trên một method có:

1. Một summary sentence.
2. Một dòng `///` trắng.
3. Một fenced code block có **hai lệnh Java** ngăn bằng một dòng trắng.
4. Một dòng `///` trắng.
5. Một tag `@return` nếu method trả giá trị.

Sinh HTML bằng JDK 23+ và chứng minh hai lệnh ở **trong cùng code block**. Sau đó cố tình thay `///` trống ở giữa fence bằng dòng trắng vật lý, quan sát sự thay đổi, rồi hoàn nguyên.

### Bài tập D — Viết rule phát hiện ranh giới đáng ngờ

Thiết kế rule review/CI tìm mẫu: một dòng `///`, tiếp theo có **dòng vật lý trống**, sau đó lại có `///` trước cùng declaration. Rule có thể cảnh báo **“possible split Markdown documentation comment”**, nhưng **không nên tự xóa dòng trắng hoặc nối comments một cách mù quáng**: một số groups tách nhau có thể là chủ ý.

Kết hợp rule với việc sinh Javadoc và **kiểm tra nội dung HTML**. Đừng tuyên bố regex đơn giản có thể xác định hoàn toàn syntax Java, annotations, nested declarations và các trường hợp comment hợp lệ.

## 17. Checklist cho code review và di trú Java 23 → JDK mới

1. **Đúng JDK:** JEP 467 chính thức từ **Java 23**, còn được tài liệu hóa ở **JDK 27**, không phải preview.
2. **Giữ tiền tố:** mọi dòng trong một Markdown documentation comment phải bắt đầu bằng **`///`**, sau whitespace đầu dòng tùy chọn.
3. **Giữ dòng trắng nội bộ:** cần paragraph separation thì dùng một dòng **`///` trống**, không dùng dòng vật lý trống.
4. **Nhận diện split comments:** nhóm `///` bị ngắt sẽ không tự hợp nhất; comment gần declaration nhất được chọn.
5. **Không xen `//`/`/*...*/` tùy tiện** giữa các dòng intended cùng một comment.
6. **Code fences đúng:** cả fence mở/đóng và các dòng code (kể cả dòng rỗng) phải có tiền tố `///`.
7. **JavaDoc tags đúng nhóm:** `@param`, `@return`, `@throws` thuộc cùng comment với main description.
8. **Không nối prose sau block tags rồi tưởng là summary mới**; main description kết thúc từ block tag đầu.
9. **Chú ý whitespace và indentation:** Javadoc bỏ prefix/indent chung, nhưng whitespace còn lại có nghĩa trong CommonMark.
10. **Comment đúng declaration:** đặt trước annotations/modifiers và không chen một declaration khác vào giữa.
11. **Chọn một comment chính cho mỗi API:** không xếp chồng traditional và Markdown rồi mong gộp nội dung.
12. **Có summary sentence rõ nghĩa:** `///` đơn độc không đủ làm mô tả một API public.
13. **Không chỉ biên dịch:** chạy `javadoc` với doclint phù hợp rồi kiểm tra trang HTML.
14. **Theo dõi formatter và diff:** một dòng `///` bị xóa có thể khiến đoạn mở đầu biến mất.
15. **Tooling đúng semantics:** dùng Compiler API/AST cho comment được gắn, source scanning khi kiểm tra dangling groups.
16. **Không pin JDK 23 chỉ vì tính năng này:** cú pháp vẫn hoạt động trên release mới được vendor hỗ trợ.

## 18. Nguồn chính thức và tham khảo tiếp tục áp dụng

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): mốc tính năng **chính thức Java 23**, lý do hỗ trợ Markdown trong Javadoc.
2. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): giải thích **`///` liên tiếp**, cách viết blank lines, CommonMark, JavaDoc tags, code fences và link.
3. [Oracle Java 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): xác nhận nhóm comments, dangling group, indentation normalization, chọn comment gần declaration và hành vi main description/tags.
4. [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): kiểm chứng quy tắc **vẫn giữ nguyên** trên JDK mới.
5. [Oracle Java 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): các chi tiết về Markdown, comment association và block tags hiện hành.
6. [Oracle Java 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): các tùy chọn `-d`, `-encoding`, `-docencoding`, `-Xdoclint`.
7. [Oracle Java 27 — `javadoc` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): sinh tài liệu trên release mới mà không dùng preview.
8. [Oracle Java 23 — `Elements` Javadoc](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): `getDocComment`, `getDocCommentKind` và `DocCommentKind.END_OF_LINE`.
9. [Oracle Java 27 — `Elements` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.compiler/javax/lang/model/util/Elements.html): contract cho các công cụ xử lý source hiện đại.
10. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): xử lý paragraphs, dòng trắng, indentation và code fences **sau khi** Javadoc đã xác định nội dung comment.

**Kết luận:** Với Markdown Javadoc, **`///` trống tạo dòng trắng bên trong tài liệu**, còn **dòng trắng vật lý không có `///` ngắt nhóm comments ở Java source**. Khi các nhóm bị chia, chỉ documentation comment gần declaration nhất được dùng, nên tác giả có thể đánh mất nhiều đoạn mô tả mà chương trình vẫn compile. Quy tắc chính thức từ Java 23 vẫn đúng trên JDK 27; hãy **giữ `///` trong diff và kiểm tra HTML thực tế**, không chỉ dựa vào `javac` hoặc cảnh báo doclint.
