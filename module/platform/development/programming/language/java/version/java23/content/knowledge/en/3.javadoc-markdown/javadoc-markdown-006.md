# Code span, fenced code block và nội dung chứa comment Java trong Javadoc Markdown

> **Chương:** Javadoc Markdown  
> **Module:** `JAVA_VERSION_JAVA23` — khảo sát các hướng cải tiến được giới thiệu quanh Java 23 còn hữu ích cho Java hiện đại, đặc biệt **Markdown Javadoc, công cụ và thư viện**, đồng thời phân biệt tính năng chuẩn với preview/incubator để dùng cơ chế phù hợp JDK hiện hành.  
> **Tính cập nhật:** Đối chiếu ngày **29/11/2026** với tài liệu **Oracle JDK 27** và [JEP 467](https://openjdk.org/jeps/467). **Markdown Documentation Comments là tính năng chính thức từ JDK 23, vẫn dùng được trên JDK 24–27**; không cần `--enable-preview`, không phụ thuộc incubator. Bài chỉ sử dụng những cơ chế còn áp dụng. Hướng `/** ... */` truyền thống được so sánh để hiểu lexical pitfalls, **không** khuyên dùng workaround lỗi thời.

## 1. Vấn đề: tài liệu API phải hiển thị code đúng như người viết

Khi viết Javadoc cho thư viện Java, có ít nhất ba kiểu nội dung dễ bị hiểu nhầm:

- **Một biểu thức ngắn trong câu:** `List.of("a", "b")`, `@Override`, `{@link String}` hoặc pattern `.*/`. Chúng cần hiển thị **nguyên văn, trên cùng dòng** — đó là công dụng của **code span**.
- **Một đoạn chương trình nhiều dòng:** có indentation, chú thích `//`, `/* ... */`, Java annotations, braces, dấu so sánh `<` và `>`. Chúng cần hiển thị dưới dạng **code block**; fenced code block của Markdown là lựa chọn dễ đọc.
- **Nội dung có chính dấu kết thúc block comment `*/`**: một regular expression, glob, text nói về Java comments hoặc code sample chứa `/** ... */`. Nếu nhét `*/` vào **Javadoc truyền thống `/** ... */`**, lexer Java có thể đóng comment quá sớm. Cú pháp **`///` Markdown documentation comments** tránh hạn chế đó vì mỗi dòng là một end-of-line comment.

Mục tiêu bài học là **phân biệt ba lớp xử lý** để tránh sửa sai bằng một cách escape không cần thiết:

1. **Java lexer:** nhận diện `///` là một loại comment trên một dòng và gắn chuỗi các dòng liền nhau thành documentation comment.
2. **Markdown/CommonMark parser:** biến backtick code span, fenced/indented code block, links, headings thành nội dung hiển thị.
3. **Javadoc tag processor và Standard Doclet:** diễn giải `@param`, `@return`, `{@link ...}` **ở nơi được phép**, rồi tạo HTML. **Tags bên trong code span/code block không được diễn giải** thành Javadoc tags.

Hãy nhớ: **tên file Java hay trình soạn thảo đang dùng không quyết định code có bị hiểu là tag hay không**. Chính việc nội dung ở **bên trong hay bên ngoài vùng code literal** quyết định điều đó.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Viết documentation comment bằng các dòng `///` **liền nhau**, kể cả dòng trống nội bộ.
2. Dùng **single-backtick** và **double-backtick** delimiters cho code spans khi nội dung có backtick.
3. Đặt Java snippets vào **fenced code block** với info string `java`, bảo toàn indentation và dấu ngoặc.
4. Hiển thị chính xác `//`, `/* ... */`, `*/`, `///`, regex/glob và Javadoc tags dưới dạng **literal code**.
5. Phân biệt **Markdown code block** và **`{@snippet}`** khi cần highlighting/links/testability.
6. Dùng `javadoc`, DocLint và kiểm tra HTML để chứng minh kết quả đúng trên JDK 23+.

## 2. Java 23 đã chuẩn hóa Markdown Javadoc như thế nào?

Trước Java 23, tài liệu API chủ yếu viết bằng **traditional documentation comment** `/** ... */` kết hợp HTML/Javadoc tags. **JEP 467** bổ sung **Markdown documentation comments** bằng chuỗi các dòng `///` đặt trước khai báo.

| Đặc điểm | Markdown documentation comment `///` | Traditional documentation comment `/** ... */` |
|---|---|---|
| Trạng thái | **Standard** từ JDK 23, JDK 27 tiếp tục hỗ trợ. | Vẫn được hỗ trợ; không legacy hoặc bị xóa. |
| Nội dung chính | CommonMark + Javadoc tags/extended links. | HTML + Javadoc tags, escape sequences phù hợp. |
| Code ngắn | Backtick **code span**. | `{@code ...}` hoặc HTML. |
| Code nhiều dòng | Fenced code block (backticks hoặc tildes), indented block, hoặc `{@snippet}`. | `{@snippet}`; hoặc cách cũ `<pre>{@code ...}</pre>`. |
| Chuỗi `*/` trong nội dung | **Cho phép**, vì không đóng comment theo kiểu block. | **Không thể ghi trực tiếp** trong comment: sẽ kết thúc block comment. |
| Lệnh khởi động riêng | **Không có** preview/ incubator flags cho JEP 467. | Không có. |

Hai loại comment **có thể cùng xuất hiện trong một tệp Java**. Không bắt buộc chuyển đổi toàn bộ tài liệu cũ, nhưng khi viết ví dụ có `*/` hoặc nhiều Markdown thì `///` giúp giảm rủi ro lexical error.

### 2.1. Ví dụ tối giản, đúng cú pháp hiện hành

~~~~java
/// Tiện ích **chuẩn hóa** văn bản.
///
/// Trả về đầu vào dưới dạng chuỗi; tên phương thức là `echo(String)`.
public final class Echo {
    private Echo() {}

    /// Trả lại chuỗi không null.
    ///
    /// @param text nội dung cần kiểm tra
    /// @return cùng chuỗi đã truyền vào
    public static String echo(String text) {
        return java.util.Objects.requireNonNull(text);
    }
}
~~~~

Trong ví dụ, chuỗi `///` ngay trước class tạo Javadoc cho **class**; chuỗi `///` ngay trước method tạo Javadoc cho **method**. `@param` và `@return` là **Javadoc block tags thực**, không phải những từ hiển thị như code literal vì chúng nằm ngoài code span/code block.

Biên dịch và tạo tài liệu với JDK **23 hoặc mới hơn**:

```bash
javac Echo.java
javadoc -d docs Echo.java
```

**Không** thêm `--enable-preview` cho Javadoc Markdown. Nếu build hệ thống đang dùng toolchain JDK cũ, hãy nâng **Javadoc toolchain** lên JDK 23+ thay vì cố bật một flag preview không tồn tại.

## 3. Cách các dòng `///` được gom thành một documentation comment

Oracle mô tả thuật toán xử lý từ JDK 23 tới JDK 27:

1. Mỗi dòng bắt đầu bằng **whitespace tùy chọn + ba dấu slash** `///`.
2. Doclet bỏ phần whitespace đầu dòng và ba dấu slash đó.
3. Sau đó loại phần **thụt đầu dòng chung nhỏ nhất** của các dòng **không trống** (tương tự `stripIndent`).
4. Giữ **độ thụt tương đối** còn lại và **trailing spaces**, vì Markdown dùng chúng để biểu thị code và hard line breaks.
5. Các dòng `///` phải **liền nhau**; muốn có một dòng trống ở trong mô tả, vẫn phải ghi **`///`** trên dòng đó.

### 3.1. Đúng: dòng trống thuộc cùng comment

~~~~java
/// Đoạn thứ nhất.
///
/// Đoạn thứ hai, có `Map<String, Integer>`.
///
/// - Một mục.
/// - Một mục khác.
public final class TwoParagraphs {
    private TwoParagraphs() {}
}
~~~~

Giữa hai đoạn, **dòng chỉ gồm `///`** là một dòng trống **bên trong Markdown comment**, vì toàn bộ chuỗi comment vẫn liền nhau.

### 3.2. Sai: chèn một dòng trống thật giữa hai nhóm `///`

Ví dụ bên dưới **biên dịch Java** nhưng **không tạo một Javadoc gồm hai đoạn như mong muốn**:

~~~~java
/// Đoạn đầu mà người viết tưởng là cùng một comment.

/// Chỉ nhóm gần khai báo nhất mới là documentation comment.
public final class BrokenContinuity {
    private BrokenContinuity() {}
}
~~~~

Dòng trống **không có `///`** đã cắt chuỗi documentation comments; comment đầu trở thành một **dangling documentation comment**, và chỉ nhóm ngay trước khai báo được dùng. Với JDK mới, có thể dùng `javac -Xlint:dangling-doc-comments` để điều tra.

**Tương tự:** chen một dòng `// comment thường` hoặc `/* block comment */` giữa hai nhóm `///` cũng làm mất tính liền nhau. Cách sửa là đưa nội dung muốn hiển thị vào chính `///` hoặc bố trí lại comment trước khai báo.

### 3.3. Khoảng trắng và indentation của fenced code

Ví dụ:

~~~~java
    /// Ví dụ dùng khoảng trắng trong code block.
    ///
    /// ```java
    /// if (ready) {
    ///     System.out.println("OK");
    /// }
    /// ```
    public void run() {}
~~~~

Trong đoạn trên, ba dấu backticks **nằm trong nội dung** của `///`, không phải dấu bắt đầu hoặc kết thúc Java block comment. Các dòng có thêm bốn dấu cách bên trong code vẫn giữ indentation tương đối sau bước loại common indent. Kết quả HTML phải thể hiện code với dòng `System.out.println` thụt sâu hơn `if`.

**Chú ý cách trình bày giáo trình:** lớp Markdown ngoài cùng có thể dùng bốn dấu tilde để hiển thị **literal source chứa ba backticks**; trong tệp `.java` thực do người học tạo, chỉ chép các dòng `/// ...`, **không chép dấu fence bao quanh của bài học**.

## 4. Code span: code ngắn ngay trong một câu

Trong CommonMark, **code span** được mở/đóng bằng cùng một chuỗi **backtick**. Nội dung nằm trong span được hiển thị theo kiểu code (thường monospace) và **không xử lý các inline Javadoc tags như mã lệnh Javadoc**.

| Source Markdown bên trong `///` | Nội dung có ý nghĩa | Không nên làm |
|---|---|---|
| ``String.isBlank()`` | Tên method như code literal. | Cho nó là API link tự sinh: đây **không phải link**. |
| ``@Override`` | Java annotation hiển thị nguyên văn. | Đặt đầu dòng ngoài code để nó có thể bị hiểu như tag `@...`. |
| ``{@link String}`` | Toàn bộ ký tự curly braces là literal. | Mong Javadoc tạo liên kết tới `String`. |
| ``Map<String, Integer>`` | Giữ nguyên generic angle brackets; hiển thị như code. | Ghi trực tiếp `<String>` vào HTML text không được escape. |
| ``/* comment */`` | Hiển thị marker comment theo đúng literal. | Lo sợ `*/` đóng **`///`**: điều đó không xảy ra. |
| ``.*/`` | Hiển thị đoạn regex/glob có chuỗi `*/`. | Bỏ slash hoặc thay semantics của ví dụ. |

### 4.1. Code span và cú pháp Javadoc tag hoàn toàn khác nhau

~~~~java
/// Dùng `String.isBlank()` để kiểm tra chuỗi.
///
/// Viết `{@link String}` khi muốn **in nguyên cú pháp tag**
/// chứ **không** tạo hyperlink.
///
/// Dùng {@link String} khi muốn Javadoc **tạo liên kết tới API**.
///
/// Trong source Java, `@Override` là annotation, không phải
/// một Javadoc block tag mô tả tham số.
public final class CodeSpans {
    private CodeSpans() {}
}
~~~~

**Kết quả mong đợi:** ba inline spans render thành code, còn đoạn **`{@link String}` nằm ngoài backticks** trở thành một **Javadoc API link**. Đây là quy tắc đã được nêu trong JavaDoc documentation-comment specification, không phải heuristic của trình tô màu code.

### 4.2. Khi nội dung đã có dấu backtick?

CommonMark cho phép **code span delimiter gồm từ hai backticks trở lên**. Nếu nội dung cần hiển thị một backtick, dùng **hai backticks** bao quanh; với một chuỗi có hai backticks liên tiếp, dùng ba backticks, v.v.

~~~~java
/// Biểu diễn dấu backtick đơn: `` `name` ``.
///
/// Biểu diễn cả cú pháp fence: `` ```java ``.
///
/// Vẫn có thể viết text kiểu `Map<String, Integer>` thông thường.
public final class BacktickSpans {
    private BacktickSpans() {}
}
~~~~

**Giải thích:** ở ví dụ đầu, **hai backticks** tạo delimiter và phần có **một backtick** nằm giữa được render như literal. Nếu cả hai đầu nội dung có một dấu cách, CommonMark thường loại **một** dấu cách biên; việc này giúp phân biệt delimiter và dấu backtick literal bên trong.

**Không** dùng backslash để cố escape một dấu backtick nằm **bên trong code span**, vì CommonMark code span giữ phần nội dung như literal: hãy chọn **delimiter dài hơn** thay vì thay đổi chuỗi dữ liệu.

### 4.3. Code span với chữ `@param` và `{@code ...}`

Với source:

~~~~java
/// Trong thư viện này, `@param` là ví dụ về block tag,
/// còn `{@code x < y}` là ví dụ về inline tag.
///
/// @param value giá trị không null
/// @return chính giá trị đó
public static String identity(String value) {
    return java.util.Objects.requireNonNull(value);
}
~~~~

**Hai vùng đầu là literal**, còn `@param value` / `@return` ở cuối **là tags thật**. Đoạn code chỉ trích phần **method declaration** của một class đang có; nó chưa phải một compilation unit độc lập. Phần 9 có source đầy đủ.

## 5. Fenced code block: Java nhiều dòng, giữ chú thích và indentation

CommonMark cho phép tạo code block bằng **ít nhất ba backticks** hoặc **ít nhất ba dấu tilde**. Mở/đóng bằng **cùng loại ký tự**; fence đóng có độ dài **bằng hoặc dài hơn** fence mở.

Cú pháp trong `///`:

~~~~java
/// Ví dụ về một đoạn Java.
///
/// ```java
/// int sum = 0;
/// for (int n : List.of(1, 2, 3)) {
///     sum += n; // Chú thích Java trong code block
/// }
/// System.out.println(sum);
/// ```
~~~~

Sau khi Javadoc bỏ ba slash đầu dòng, Markdown thấy:

```java
int sum = 0;
for (int n : List.of(1, 2, 3)) {
    sum += n; // Chú thích Java trong code block
}
System.out.println(sum);
```

**Không có chuyện dấu `//` ở cuối dòng `sum += n` trở thành documentation comment mới**: Java lexer đã coi toàn bộ dòng `/// ...` là comment; các ký tự `//` **sau prefix** chỉ là nội dung. Cũng như vậy, dấu `<`, `>`, `&`, `@` và `{@...}` bên trong fenced block được render như code literal, không bị diễn giải thành HTML tags hoặc Javadoc tags.

### 5.1. Có tác dụng gì khi ghi `java` sau fence?

| Source | Ý nghĩa | Kết luận |
|---|---|---|
| ```java` (3 backticks + `java`) | Mở fenced block với **info string**. | Standard Doclet dùng từ đầu tiên để tạo CSS class cho code HTML; có thể được syntax highlighter dùng. |
| ```` (3 backticks, không info) | Fenced block thường. | Vẫn hiển thị nguyên text nhưng không có language hint. |
| `~~~java` | Cũng là code fence hợp lệ. | Hữu ích khi nội dung cần chứa nhiều backticks. |
| ````java` (4 backticks + `java`) | Mở fence dài bốn. | Cho phép hiển thị một dòng chỉ có ba backticks **bên trong** mà không đóng sớm. |

**Quan trọng:** Ghi `java` sau opening fence **không có nghĩa Javadoc mặc định biên dịch, kiểm thử hay tô màu Java**. JDK 27 doc-comment specification nói info string đóng góp CSS class; **thư viện tô màu JavaScript/CSS có thể được bổ sung** qua `--add-script`/`--add-stylesheet` nếu dự án chủ động quản lý chúng. **Không tải script không tin cậy** vào tài liệu API chỉ để thêm màu.

### 5.2. Ví dụ JavaDoc tags bên trong fence là văn bản

~~~~java
/// Các dòng sau dùng `@Override` và `{@link String}` như **text**.
///
/// ```java
/// @Override
/// public String toString() {
///     // {@link String} vẫn chỉ là comment Java của đoạn minh họa
///     return "hello";
/// }
/// ```
///
/// @return chuỗi khi chạy phương thức thực
public String toString() {
    return "real implementation";
}
~~~~

Trong trường hợp này, **không có Javadoc link** được tạo từ `{@link String}` trong block và `@Override` ở đầu block **không gây lỗi unknown tag**. Tag `@return` sau khi đóng fence là tag thực của method. Để mã Java chạy được, declaration trên phải được đặt bên trong class, và method có thể cần annotation `@Override` **ngoài documentation comment** tùy mục đích.

### 5.3. Một dấu fence không đóng có thể nuốt phần tag phía dưới

Đây là lỗi review quan trọng:

~~~~java
/// Ví dụ **sai**: quên fence đóng.
///
/// ```java
/// System.out.println("hello");
///
/// @param input mô tả tham số
/// @return kết quả
public static String broken(String input) {
    return input;
}
~~~~

Markdown parser có thể coi `@param` và `@return` là **code literal** đến hết documentation comment, chứ không xử lý như tags thật. **Không phải mọi cấu trúc Markdown sai ý tác giả đều tạo Javadoc error**; một unclosed fence có thể render nội dung bất ngờ nhưng quy tắc CommonMark vẫn coi đó là một code block hợp lệ. Cách sửa là thêm **fence đóng trước Javadoc block tags**, rồi xem lại HTML.

## 6. Nút thắt lớn nhất: `*/` nằm trong Java documentation

### 6.1. Vì sao traditional block comment không chứa được `*/`?

Java lexer nhận diện `/*` mở block comment và **gặp cặp ký tự `*/` là kết thúc**. Điều này xảy ra **trước** khi JavaDoc/HTML/Markdown parser có cơ hội xử lý nội dung bên trong.

**Phản ví dụ có chủ đích (KHÔNG phải Java source hợp lệ):**

```text
/**
 * Ví dụ pattern: ".*/"
 * Một dòng khác sau pattern.
 */
public void sample() {}
```

Ngay khi lexer nhìn thấy **hai ký tự `*/` bên trong chuỗi `".*/"`**, block comment phía trên bị đóng. Phần dấu ngoặc kép `"` và các ký tự phía sau bị phân tích như Java code ngoài comment, dẫn tới lỗi syntax hoặc hành vi khác với dự định.

**Không sửa bằng cách đặt `*/` trong một string literal bên trong `/** ... */`**: đó vẫn là các ký tự của **block comment** ở tầng Java lexer. Cũng không thể giả định `{@code ".*/"}` tự bảo vệ dấu `*/` vì Java lexer xử lý dấu đóng comment **trước Javadoc inline tag**.

Trong traditional comments có escape sequences `@/` hoặc cách tổ chức `{@snippet}`/external files cho trường hợp đặc biệt, nhưng khi viết tài liệu Markdown mới trên JDK 23+ thì dùng **`///`** giúp mô tả các ký tự này **tự nhiên, rõ ràng** mà không cần mẹo escape.

### 6.2. Đúng: đặt mẫu có `*/` sau prefix `///`

~~~~java
/// Phân tích một chuỗi có dấu gạch chéo cuối.
///
/// Pattern `.*/` khớp một chuỗi kết thúc bằng dấu `/`.
///
/// ```java
/// // Một chú thích trên một dòng.
/// /* Một block comment trong ví dụ */
/// String pattern = ".*/";
/// boolean matched = "/tmp/".matches(pattern);
/// ```
///
/// @param input chuỗi cần kiểm tra
/// @return `true` nếu chuỗi kết thúc bằng dấu slash
public static boolean endsWithSlash(String input) {
    return input.matches(".*/");
}
~~~~

**Giải thích theo thứ tự xử lý:** Java lexer chỉ thấy các dòng end-of-line comment bắt đầu `///`. Từng `*/` xuất hiện sau prefix **không phải token đóng comment đang mở**. Sau đó Standard Doclet nhận Markdown, tạo **code span** cho pattern và **fenced block** cho ví dụ Java, rồi xử lý `@param`/`@return` ở **ngoài** block.

Ví dụ là một **method member snippet**, chưa phải file Java độc lập; phần 9 sẽ có chương trình hoàn chỉnh. Ở code thật nên kiểm tra `input != null` theo contract của API và minh họa exception nếu cần.

### 6.3. Ba dạng Java comments có thể xuất hiện trong ví dụ

| Muốn hiển thị | Dòng documentation comment | Kết quả trong rendered code |
|---|---|---|
| Comment một dòng `//` | `/// // ghi chú` | `// ghi chú` |
| Block comment `/* ... */` | `/// /* giải thích */` | `/* giải thích */` |
| Javadoc comment `/** ... */` | `/// /** API docs */` | `/** API docs */` |
| Chuỗi `*/` trong regex | `/// String regex = ".*/";` | `String regex = ".*/";` |
| Chú thích Markdown mới `///` | `/// /// hướng dẫn API` | `/// hướng dẫn API` |

**Lưu ý:** cột thứ hai thể hiện **một dòng Java source documentation**; nếu người học muốn nó thành code block nhiều dòng, phải đặt **giữa hai fence** hoặc dùng indented code block. Không nên để các dòng `/// // ...` rải trong một đoạn Markdown rồi mong chúng tự gộp thành một block.

### 6.4. Glob/path có dấu `*/`

Thư viện filesystem, log analyzers hoặc pattern parsers thường cần mô tả glob chứa cả dấu sao và slash:

~~~~java
/// Mẫu glob minh họa được hiển thị nguyên văn:
///
/// ```text
/// /home/*/*.txt
/// // Dòng giải thích: dấu sao được đặt trước dấu slash.
/// ```
///
/// Pattern này chỉ là văn bản minh họa; không được tự động
/// coi là đường dẫn có quyền truy cập hợp lệ trên máy đang chạy.
public final class GlobDocumentation {
    private GlobDocumentation() {}
}
~~~~

**Vì sao `text` ở fence?** Nội dung ở đây giải thích một pattern, **không phải toàn bộ Java source**. Dùng info string phản ánh đúng ngôn ngữ minh họa để CSS/syntax highlighter tùy chọn không làm người đọc tưởng đó là một đoạn Java hoàn chỉnh.

## 7. Code fences lồng dấu backtick: tránh đóng khối quá sớm

Một tài liệu hướng dẫn Markdown thường cần **hiển thị chính ba backticks** như nội dung. Nếu mở khối bằng **ba backticks** và bên trong có một dòng cũng gồm ba backticks, parser có thể hiểu dòng đó là **fence đóng**.

### 7.1. Dùng bốn backticks để chứa ba backticks

~~~~java
/// Giới thiệu cú pháp Markdown fenced code.
///
/// ````text
/// ```java
/// int n = 42;
/// ```
/// ````
public final class FenceTeaching {
    private FenceTeaching() {}
}
~~~~

Sau khi tách prefix, Javadoc thấy **fence mở dài bốn**, hai dòng chứa **fence dài ba** chỉ là dữ liệu, và **fence dài bốn** cuối cùng mới đóng khối.

### 7.2. Dùng dấu tilde thay vì backticks

~~~~java
/// Ví dụ ghi những dấu backticks nguyên vẹn.
///
/// ~~~text
/// ```java
/// System.out.println("hello");
/// ```
/// ~~~
public final class TildeTeaching {
    private TildeTeaching() {}
}
~~~~

Ở đây **`~~~text`** mở fenced code block theo CommonMark, nên các dòng ba backticks trở thành nội dung. **Loại ký tự để đóng fence phải trùng loại đã mở**: không thể mở bằng ba dấu tilde rồi đóng bằng backticks.

### 7.3. Đừng nhầm fence của bài Markdown với fence trong file Java

Vì bài học này cũng được lưu dưới dạng **Markdown**, ví dụ source `///` có thể được bao bởi **bốn dấu tilde** ở lớp ngoài để tránh mâu thuẫn với **ba backticks bên trong source**. Khi chép source vào `.java`, người học chỉ chép phần bên trong block của bài, không chép bộ fence của tài liệu giáo trình.

**Quy tắc tổng quát:** nếu nội dung có N backticks liên tiếp trên một dòng, chọn fence mở/đóng **dài hơn N** hoặc dùng **fence tilde**, và kiểm tra HTML render chứ không chỉ nhìn raw text.

## 8. Những lớp ký tự đặc biệt thường xuất hiện cùng code

### 8.1. Dấu `<`, `>`, `&` trong Java generics và biểu thức

Trong prose HTML/Javadoc, các ký tự có thể được hiểu như markup; trong **Markdown code spans và code blocks**, chúng là **text literal** và được escape phù hợp khi tạo HTML.

~~~~java
/// Danh sách có kiểu `List<Map<String, Integer>>`.
///
/// ```java
/// Map<String, Integer> counts = Map.of("ok", 2, "fail", 1);
/// boolean valid = counts.size() > 0 && counts.get("ok") > 1;
/// ```
public final class GenericExamples {
    private GenericExamples() {}
}
~~~~

Với **code literal**, không cần biến các dấu `<` thành `&lt;` ở source. Nếu muốn chèn HTML thật **bên ngoài** code span/block, phải tuân thủ HTML escaping, accessibility và các kiểm tra DocLint. Đừng trộn HTML `<code>`/`<pre>` thủ công với Markdown code fences khi không có nhu cầu cụ thể.

### 8.2. Javadoc inline tag, block tag và annotation trong code

| Nơi đặt | Ví dụ | Doclet xử lý ra sao |
|---|---|---|
| Trong câu bình thường | `{@link String}` | Được xử lý như **Javadoc link** tới class. |
| Bên trong code span | ``{@link String}`` | **Giữ literal**, không tạo link. |
| Trong fenced code | Dòng `/// {@link String}` giữa fences | **Giữ literal**, không tạo link. |
| Sau mô tả, ngoài fenced block | Dòng `/// @param name ...` | Được xử lý như **block tag**. |
| Trong fenced code | Dòng `/// @Override` | Là text Java annotation, không phải Javadoc tag. |
| Trong code span | ``@param`` | Là text “@param”, không mở phần mô tả tham số. |

Chọn loại văn bản theo **mục tiêu**:

- Để **nhắc tên API** nhưng không cần liên kết: code span `List.of()`.
- Để **liên kết API có thật**: `{@link java.util.List}` hoặc extended Markdown API link `[java.util.List]` ở ngoài code literal.
- Để **hiển thị code nhiều dòng**: fenced block.
- Để **thuyết minh tham số/ngoại lệ** của method: block tags `@param`, `@return`, `@throws` **sau main description**, không đặt trong fence.

### 8.3. Dòng `@param` bắt đầu quá sớm

Quy tắc của Javadoc: **main description** kết thúc khi gặp **block tag đầu tiên**. Vì thế nên đặt prose, ví dụ và code fences **trước** `@param`, `@return`, `@throws`.

**Khuyến nghị bố cục:**

~~~~java
/// Tóm tắt ngắn về phương thức ngay trong câu đầu.
///
/// Mô tả thêm và code span `value > 0`.
///
/// ```java
/// int value = 10;
/// System.out.println(value > 0);
/// ```
///
/// @param value giá trị đầu vào
/// @return `true` khi giá trị dương
public static boolean positive(int value) {
    return value > 0;
}
~~~~

**Sai lầm:** chuyển code block sang **sau** `@return` mà không chủ động thiết kế nó là **phần nội dung của block tag**. Làm vậy có thể khiến tài liệu xuất hiện trong mục “Returns” thay vì main description, gây khó đọc.

## 9. Chương trình thực hành hoàn chỉnh: Javadoc chứa comment Java thật

Thí nghiệm này kết hợp **code spans, fenced Java code block và nội dung có `*/`**. Các file bên dưới là **source mẫu để người học tự tạo**, không phải file mới mà worker sinh ra trong module.

### 9.1. File `src/demo/DocumentedRegex.java`

~~~~java
package demo;

import java.util.Objects;

/// Tiện ích kiểm tra **dấu slash cuối chuỗi**.
///
/// API sử dụng regex `.*/`. Ký tự `*/` ở đây **không**
/// đóng documentation comment vì comment bắt đầu với `///`.
///
/// Danh sách ví dụ về các loại comment có thể ghi trong code:
///
/// ```java
/// // Ví dụ line comment.
/// /* Ví dụ block comment */
/// String regex = ".*/";
/// boolean ok = "/tmp/".matches(regex);
/// ```
///
/// Nếu cần hiển thị tag `{@link String}` như **ký tự**,
/// dùng code span; để tạo link thật, dùng [String#matches(String)].
public final class DocumentedRegex {

    private DocumentedRegex() {
        // Không khởi tạo utility class.
    }

    /// Kiểm tra chuỗi có kết thúc bằng ký tự slash không.
    ///
    /// Các mẫu `/tmp/` và `/home/user/` trả về `true`,
    /// còn `/tmp` trả về `false`.
    ///
    /// ```java
    /// // Comment trong code block không phải Javadoc tag.
    /// /* Đây là block comment Java hợp lệ trong đoạn minh họa. */
    /// String closingMarker = "*/"; // "*/" ở đây nằm trong string
    /// boolean valid = DocumentedRegex.endsWithSlash("/tmp/");
    /// ```
    ///
    /// @param path đường dẫn chuỗi, không được `null`
    /// @return `true` nếu chuỗi kết thúc bằng `/`
    /// @throws NullPointerException khi `path` là `null`
    public static boolean endsWithSlash(String path) {
        return Objects.requireNonNull(path).matches(".*/");
    }

    /// Chạy **smoke test** cho ví dụ được mô tả trong Javadoc.
    ///
    /// @param args đối số dòng lệnh, không sử dụng
    public static void main(String[] args) {
        System.out.println(endsWithSlash("/tmp/"));
        System.out.println(endsWithSlash("/tmp"));
    }
}
~~~~

**Đoạn đặc biệt cần hiểu:** cả các dòng `/// /* ... */` và `/// String closingMarker = "*/";` đều nằm **sau prefix `///`**, nên không đóng documentation comment Java. Phần mã minh họa là **các statements/phần của method**, không phải một compilation unit đầy đủ; Javadoc chỉ render code block, **không tự biên dịch nó**. Nếu code sample là thuật toán production cần được kiểm thử tự động, xem phần 11 về `{@snippet}` và test ví dụ.

### 9.2. File `src/demo/package-info.java`

~~~~java
/// Các ví dụ **Markdown Javadoc** dùng Java 23 trở lên.
///
/// Gói này minh họa code span, fenced code block và comment `*/`.
package demo;
~~~~

Sử dụng `package-info.java` là cách hiện hành để cung cấp mô tả package. Trong project thật có thể đặt Markdown pages dưới `doc-files`; không cần dùng `package.html` khi bắt đầu tài liệu mới.

### 9.3. Compile, chạy và tạo HTML docs

```bash
# Chạy tại thư mục project mẫu có cấu trúc src/demo/...
# JDK23+; không có --enable-preview và không dùng incubator.
java -version
javac -encoding UTF-8 -d out \
  src/demo/package-info.java src/demo/DocumentedRegex.java

java -cp out demo.DocumentedRegex

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -d docs -sourcepath src -subpackages demo
```

Đầu ra chương trình khi chạy:

```text
true
false
```

Kỳ vọng tài liệu sinh ở `docs/demo/DocumentedRegex.html` và `docs/demo/package-summary.html`. Mở HTML trong browser của máy thực hành rồi kiểm tra:

1. Tên package/class/method hiển thị đúng, không mất docs do comment không liền nhau.
2. Code span của regex `.*/` và của `{@link String}` được render **nguyên văn**.
3. Extended Markdown link `[String#matches(String)]` **thực sự dẫn tới API method**.
4. Fenced block giữ **Java `//`, `/* ... */`, `"*/"`**, generic text và khoảng trắng.
5. `@param path`, `@return` và `@throws` nằm trong các phần **Parameters/Returns/Throws**, không phải được in thô trong code block.
6. **Không cần** `--enable-preview` trên compiler, java runtime hoặc javadoc.

**Không kết luận tài liệu đúng chỉ vì `javac` thành công.** Compiler sẽ bỏ qua comments ở góc độ chương trình, trong khi **javadoc** và browser mới cho thấy phần nội dung tác giả định render.

### 9.4. Kiểm tra DocLint có thể tự động hóa

```bash
# Strict documentation pass (JDK23+ Standard Doclet).
javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -Xdoclint:all -Werror \
  -d docs-strict -sourcepath src -subpackages demo

# Kiểm tra dangling /// comments ở nguồn khi công cụ hỗ trợ.
javac -Xlint:dangling-doc-comments \
  -d out \
  src/demo/package-info.java src/demo/DocumentedRegex.java
```

DocLint kiểm tra các nhóm **html, syntax, reference, accessibility, missing** và `-Werror` biến warnings thành lỗi build. Khi project có thư viện hoặc API ngoài ví dụ chưa được document, `missing` có thể chỉ ra nhiều mục cần bổ sung; **không tắt toàn bộ DocLint để che lỗi**. Có thể áp dụng chính sách doclint theo nhóm/giới hạn package có chủ đích.

**Giới hạn DocLint:** Markdown **sai ý tác giả** nhưng vẫn là CommonMark hợp lệ (ví dụ quên fence đóng, code block hiện dưới mục Returns, hoặc một dòng `///` bị tách) có thể không báo error. Luôn **proofread HTML output** bằng mắt và kiểm tra các điểm chốt trong tài liệu.

## 10. Indented code block: lựa chọn không cần fence

CommonMark còn có **indented code block**: văn bản được thụt ít nhất bốn dấu cách **sau khi loại incidental indentation** và có ranh giới block phù hợp. Nội dung được hiển thị **literal**, vì vậy Javadoc tags bên trong không được diễn giải.

Ví dụ:

~~~~java
/// Ví dụ không dùng fenced code block:
///
///     // Đây là code literal.
///     /* Chú thích Java có dấu */ 
///     String regex = ".*/";
///
/// @return tên ví dụ
public String exampleName() {
    return "indented";
}
~~~~

**Ưu điểm:** không cần xử lý backticks/fence đóng. **Nhược điểm:** dễ sai khi có nhiều cấp indentation trong Java source, nested lists hoặc blockquote; không gắn language hint `java` tiện như fenced block.

Với Java code từ hai dòng trở lên, **fenced code block thường dễ review hơn**. Indented code block vẫn là **CommonMark chuẩn**, không phải cơ chế cũ bị loại bỏ.

### 10.1. Giữ dòng trống giữa code và prose

~~~~java
/// Đây là đoạn mô tả.
///
///     String a = "ok"; // code do thụt bốn spaces
///
/// Đây lại là đoạn mô tả thông thường.
public final class IndentedCode {
    private IndentedCode() {}
}
~~~~

Nếu bỏ dòng `///` trống hoặc căn lề không đủ, code có thể không được parse như mong muốn. Tab/space có thể trông giống nhau trong IDE nhưng kết quả Markdown khác; cần xem **HTML render**.

## 11. Khi nào dùng Markdown fence, khi nào dùng `{@snippet}`?

**JEP 413** đưa tag **`{@snippet}`** vào Javadoc từ JDK 18; cơ chế này **vẫn được hỗ trợ** ở JDK 27. **JEP 467** bổ sung code spans và code blocks qua Markdown từ JDK 23. Chúng **bổ trợ nhau**.

| Tình huống | Code span | Fenced code block | `{@snippet}` |
|---|---|---|---|
| Tên API, pattern, annotation ngay trong câu | **Phù hợp** | Dài dòng | Không cần |
| Mã Java nhiều dòng để minh họa | Không | **Phù hợp** | Phù hợp nếu cần tính năng bổ sung |
| Có `*/`, `//`, `/* ... */`, regex/glob | Cho text ngắn | **Rất phù hợp** với `///` | Cần xem quy tắc nhúng; external snippet là lựa chọn |
| Ngôn ngữ `java` để hỗ trợ CSS/JS | Không | Info string | Thuộc tính `lang="java"` |
| Highlight substring, link element, hide/replace region | Không | Không có snippet markup | **Có** snippet markup |
| Mã ví dụ lấy từ file test thật | Không | Thường copy thủ công | **External/hybrid snippet** |
| Tự chứng minh code compile/run | Không | **Không** | **Standard Doclet cũng không tự compile**; external snippet thuận tiện cho test riêng |

### 11.1. Ví dụ Javadoc inline snippet

~~~~java
/// Một ví dụ dùng **snippet tag**, khác Markdown fence:
///
/// {@snippet lang="java" :
/// String text = "hello";
/// System.out.println(text.toUpperCase());
/// }
///
/// @return mô tả ví dụ
public String upperExample() {
    return "HELLO";
}
~~~~

`{@snippet ...}` ở đây nằm **ngoài code span/fence**, nên Javadoc xử lý như inline tag. Nếu đặt tag nguyên vẹn **bên trong fenced block**, nó chỉ là **literal text**, không kích hoạt snippet.

### 11.2. External snippet dễ gắn với kiểm thử thực

Đối với code dài, đặt ví dụ vào **file Java thật** dưới thư mục `snippet-files` hoặc đường dẫn `--snippet-path` theo tài liệu Oracle; đánh dấu region bằng snippet markup, và tham chiếu từ Javadoc.

**Ví dụ mang tính khái niệm, chỉ hoạt động khi có file/region phù hợp:**

~~~~java
/// Một ví dụ có thể quản lý độc lập ở tệp nguồn ngoài:
///
/// {@snippet class="ExternalExamples" region="lastSlash"}
///
/// @return kết quả của API thực
public boolean supported() {
    return true;
}
~~~~

Để tag trên hoạt động, dự án **phải có** tệp snippet tương ứng và region `lastSlash`; đoạn này **chưa phải compilation unit độc lập**. Nó chỉ giúp phân biệt cú pháp external snippet với CommonMark fence.

**Oracle xác nhận Standard Doclet không tự compile/test snippets.** External snippets dễ test hơn vì nằm trong những tệp mà toolchain Java có thể biên dịch và thực thi. Nếu ví dụ mô tả logic bảo mật, đồng thời hoặc định dạng dữ liệu quan trọng, cần có **automated tests** riêng.

### 11.3. Chọn theo mục đích, không vì “mới hơn”

Inline snippet có quy tắc riêng về braces, markup comments và giới hạn khi nhúng vào documentation comment. Với ví dụ chứa nhiều ký tự comment Java/regex, **Markdown `///` + fenced code block** là cách rõ ràng để giữ literal. Nếu cần highlight, linked expressions, regions hoặc đồng bộ ví dụ với code test, **external/hybrid snippet** hữu ích hơn.

**Không khẳng định `{@snippet}` đã lỗi thời** hoặc rằng một fenced block tự cung cấp snippet features. Cả hai cơ chế tiếp tục được hỗ trợ trên JDK hiện hành.

## 12. Quy tắc style guide cho thư viện lớn

1. Mở đầu bằng **câu tóm tắt hoàn chỉnh**; Standard Doclet dùng phần mô tả đầu để làm summary.
2. Dùng **code span** cho identifier/method/path/pattern ngắn; dùng **API link** riêng khi cần điều hướng.
3. Dùng **fenced block có language hint** cho code nhiều dòng; nhưng không giả định được syntax highlight tự động.
4. **Không đưa secrets, internal endpoints hoặc customer identifiers** vào tài liệu có thể publish công khai.
5. Các dòng `///` phải **liền nhau**; dùng `///` trên dòng trống; đặt `@param`/`@return`/`@throws` ở cuối.
6. **Không tự chèn `<pre>` HTML** khi Markdown fence đã đủ; HTML chỉ khi có nhu cầu đặc thù.
7. Fences phải **đóng**, nếu có triple backticks literal hãy dùng four-backticks hoặc tildes.
8. Với `*/`, dùng Markdown `///` hoặc external snippet thay vì biến đổi chuỗi làm sai ví dụ.
9. Syntax highlighting là **tùy chọn có review bảo mật**, không phải một cam kết mặc định khi ghi `java` sau opening fence.
10. Chạy **DocLint và xem HTML** là một phần review khi sửa API docs.

### 12.1. Template comment cho public method

~~~~java
/// [Mô tả ngắn gọn mục đích phương thức].
///
/// Giải thích trạng thái và semantics đặc biệt.
/// `List<String>` là code span, còn [String] là API link.
///
/// ```java
/// // Một ví dụ Java có comment:
/// String regex = ".*/";
/// ```
///
/// @param input ý nghĩa tham số, nullability và range
/// @return ý nghĩa của kết quả
/// @throws IllegalArgumentException khi đầu vào không hợp lệ
public static String sample(String input) {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("input is blank");
    }
    return input;
}
~~~~

Đây là **template member**, chưa phải class độc lập. Với public API thật, **code mẫu, nullability, `@throws` và implementation phải khớp nhau**. Không viết documentation ví dụ code đẹp mà logic sai hoặc dùng API đã bị loại bỏ.

### 12.2. Link đến API khác code span

Trong `///` Markdown, extended links có thể trỏ tới Java elements:

~~~~java
/// Dùng [List] cho tập hợp có thứ tự, [String#isBlank()]
/// để kiểm tra chuỗi và `List.of(...)` cho code literal.
///
/// Không đặt [String#isBlank()] **vào trong code span**
/// nếu muốn liên kết được tạo.
public final class ApiLinks {
    private ApiLinks() {}
}
~~~~

| Cách viết | Kết quả |
|---|---|
| `[String#isBlank()]` ngoài code literal | Javadoc cố resolve thành **reference link**. |
| `String#isBlank()` trong code span | Chỉ là **literal**, không có hyperlink. |
| `{@link String#isBlank()}` ngoài code literal | **Inline Javadoc link tag**. |
| ``{@link String#isBlank()}`` bên trong code span | Chỉ là cú pháp tag được in ra. |

DocLint có thể phát hiện reference link không resolve, nhưng một **code span không cần tên symbol tồn tại**, vì chỉ là text.

## 13. Sơ đồ chẩn đoán theo đúng lớp lỗi

```mermaid
flowchart TD
  A["Source Java có /// Javadoc Markdown"] --> B{"javac biên dịch được?"}
  B -->|"Không"| C["Kiểm Java lexer, quotes, */ trong traditional block comment"]
  B -->|"Có"| D{"javadoc/DocLint báo lỗi?"}
  D -->|"Có"| E["Kiểm tags @param/@return, HTML syntax, API references"]
  D -->|"Không"| F{"HTML render đúng?"}
  F -->|"Không"| G["Kiểm /// continuity, code span, fence đóng, indentation"]
  F -->|"Có"| H{"Code ví dụ đã được test?"}
  H -->|"Chưa hoặc lỗi"| I["Tạo external snippet / test Java source riêng"]
  H -->|"Có"| J["Review hoàn tất"]
```

**Thứ tự xử lý:** nếu `javac` báo syntax error sau đoạn `/** ... */` chứa `*/`, không bắt đầu bằng sửa CSS của Javadoc. Nếu HTML thiếu phần docs ở đầu, kiểm tra continuity `///`. Nếu `@param` xuất hiện như code, kiểm fence. Nếu code render chính xác nhưng sample không chạy được, cần **test code**, không có Javadoc flag nào tự biến ví dụ thành một unit test.

## 14. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa đúng |
|---|---|---|
| Compiler báo lỗi string/syntax sau traditional comment | `*/` trong `/** ... */` đóng comment quá sớm. | Chuyển ví dụ sang `///` Markdown hoặc external snippet. |
| Phần mô tả đầu bị mất | Một dòng trống thật tách hai nhóm `///`. | Dùng một dòng `///` trống bên trong comment. |
| `@param`/`@return` xuất hiện trong code block | Fence không đóng hoặc tags nằm bên trong block. | Đóng fence trước block tags. |
| `{@link String}` không tạo link | Đặt bên trong code span/fence. | Đưa Javadoc link ra ngoài literal code. |
| `{@link String}` bị xử lý, dù chỉ định in cú pháp | Đặt ngoài code literal. | Bao bằng backticks/fence. |
| `@Override` bị coi là tag không nhận diện | Đặt annotation text ở đầu dòng documentation, không trong code literal. | Đưa vào code span hoặc fenced code block. |
| Mã Java bị mất thụt lề | Sai độ lệch tương đối khi strip incidental indentation. | Dùng spaces nhất quán, xem rendered HTML. |
| Fence đóng quá sớm | Triple-backticks literal trùng fence mở dài ba. | Dùng 4+ backticks hoặc tildes. |
| Code fence không có màu Java | `java` info string chỉ tạo CSS class/hint. | Dùng highlighter được review riêng nếu cần, không giả định mặc định. |
| `List<String>` hiển thị sai | Dùng angle brackets ngoài code literal/HTML mà không escape. | Code span/fence, hoặc HTML escape trong prose. |
| Java compile thành công nhưng HTML docs sai | Compiler không kiểm ý đồ Markdown. | Javadoc + visual review + DocLint. |
| Docs build thành công nhưng ví dụ không chạy | Doclet không tự compile/test fenced code hay snippets. | External/hybrid snippet hoặc test fixture riêng. |
| Javadoc tool không nhận diện `///` | Đang dùng toolchain trước JDK 23/custom doclet không tương thích. | Nâng Standard Doclet JDK 23+ và test toolchain. |
| Table/heading ở doc-files bị render khác GitHub | Standard Doclet dùng CommonMark + tập extensions cụ thể. | Đối chiếu Oracle docs, không giả định hỗ trợ mọi GFM feature. |
| HTML trang docs chứa nội dung không an toàn | Raw HTML/JS hoặc CSS từ nguồn chưa được kiểm tra. | Có review security, không đưa dữ liệu không tin cậy vào docs. |

### 14.1. Negative fixtures giúp kiểm chứng quy tắc

Trong một project **thử nghiệm độc lập**, có thể cố tình tạo những trường hợp dự kiến fail hoặc render khác:

1. Một traditional comment có chuỗi `"*/"` nằm bên trong, rồi kiểm compiler báo lỗi.
2. Hai nhóm `///` ngăn bằng dòng trống không prefix, xác minh nhóm đầu không gắn vào khai báo.
3. Một fenced code block thiếu dấu đóng, xác minh `@return` phía sau hiện như **literal**.
4. Cùng `{@link String}` đặt **trong** và **ngoài** code span, so HTML có link.
5. Một reference `{@link MissingType}` ngoài literal code, xác minh DocLint báo lỗi reference.

**Không ship intentionally broken source** trong app production. Hãy để negative fixtures ở job riêng có kỳ vọng exit code/output rõ ràng. Các fixtures này nhằm kiểm **cơ chế Javadoc**, không nhằm dạy cách tắt DocLint.

## 15. Tích hợp vào build và review workflow

### 15.1. Quy trình áp dụng khi thêm Markdown Javadoc

| Bước | Hành động | Tiêu chí PASS |
|---|---|---|
| **1. Toolchain** | Chọn `javadoc` từ JDK 23+ vẫn được vendor bảo trì, kiểm đúng version trong CI. | Không dùng Javadoc trước JEP 467. |
| **2. Source quality** | Ghi `///` liền nhau trước declaration, đủ summary/tags, không có broken comments. | `javac` compile, `-Xlint:dangling-doc-comments` không báo lỗi mới ngoài expectation. |
| **3. Literal code** | Dùng code spans/fences đúng, thể hiện `*/`, `@Override`, `{@link ...}` theo ý định. | Không nuốt tag hoặc đóng fence ngoài ý muốn. |
| **4. DocLint** | `javadoc -Xdoclint:all -Werror`, ngoại lệ có review. | Không có lỗi reference/syntax/html/accessibility/missing quan trọng. |
| **5. HTML** | Mở trang HTML và so các block hiển thị. | Đúng thứ tự heading, code indentation, links và tags. |
| **6. Example tests** | Compile/run source examples thật hoặc external snippets khi phù hợp. | Code cho kết quả đúng với mô tả. |
| **7. Publish** | Quét nội dung nhạy cảm, version links, metadata, lưu tài liệu build artifact. | Không lộ secrets; generated docs gắn với release code. |

### 15.2. Không đánh giá Markdown bằng chỉ một công cụ

`javac` chỉ bảo đảm tính hợp lệ của **Java source**; comment sai ý đồ Markdown vẫn có thể compile. `javadoc` chuyển source thành tài liệu, và **Markdown CommonMark thường không báo lỗi** với những cấu trúc mà tác giả nghĩ là malformed. `DocLint` giúp tìm lỗi HTML/tags/reference nhưng **không bảo đảm render đúng tất cả yêu cầu thẩm mỹ**. Browser/manual review hoặc snapshot assertions với những docs quan trọng là lớp bổ sung hợp lý.

Với production library:

- Có thể bật `-Werror` để ngăn warnings mới.
- Không nên bật `-Xdoclint:none` toàn bộ chỉ vì một cú pháp fence sai.
- Dùng **Standard Doclet** để có hành vi được Oracle document; custom doclets **có thể khác**.
- Khi chuyển JDK 23 → 25/27, **tạo lại docs và review** vì HTML generator/CSS có thể cải tiến, nhưng **không có preview flag nào cần mở**.
- Giữ version documentation cùng artifact/library để links được resolve đúng.

### 15.3. Chiến lược snapshot/assertion có thể dùng trong CI

Thay vì chụp nguyên toàn bộ HTML (dễ bị nhiễu do timestamp/layout), có thể kiểm **các điều kiện mang tính ngữ nghĩa**:

```text
DocumentedRegex.html tồn tại.
Phần mô tả class có đoạn "Tiện ích kiểm tra dấu slash cuối chuỗi".
Code span regex hiển thị đủ ký tự .*/
Code block hiển thị cả //, /* ... */, chuỗi "*/".
Mô tả @param path xuất hiện trong Parameters.
Mô tả @return xuất hiện trong Returns.
Javadoc link String#matches(String) resolve đúng target.
Không xuất hiện "invalid @code", "unknown tag" hoặc broken HTML.
```

**Cảnh báo:** ký tự `<`/`>`/`&` trong HTML có thể được **entity-escaped**, nên đừng dựa vào simple string search nguyên code để kết luận element có hiển thị hay không. Khi build snapshot checker, hãy parse DOM/render hoặc kiểm có chọn lọc, tránh parser quá phụ thuộc CSS classes nội bộ.

## 16. Bài tập thực hành

### Bài 1 — Chọn code span

Hãy viết Markdown Javadoc cho phương thức `parse(String)`, trong một câu phải hiển thị nguyên văn `List<Map<String, Integer>>`, `@Override` và `{@link String}`. Chứng minh ba biểu thức **không** trở thành HTML tags hoặc Javadoc link ngoài ý muốn.

**Tiêu chí đạt:** dùng backticks hợp lệ, HTML render đúng, không cần preview.

### Bài 2 — Code span có backtick literal

Trong API docs, hãy hiển thị đúng một dấu backtick hoặc một đoạn ``code`` có backtick bên trong. Vì sao một cặp single backticks không đủ trong trường hợp nội dung đã có backtick?

**Tiêu chí đạt:** chọn delimiter dài hơn chuỗi backtick bên trong, theo CommonMark code-span rules.

### Bài 3 — Fenced Java code block

Viết `///` comment có fenced block Java: một vòng `for`, một `//` comment, một `/* ... */` comment và một dòng chứa `@Override` như text. Đảm bảo `@param` thật nằm sau dấu fence đóng.

**Tiêu chí đạt:** indentation giữ đúng; Javadoc tags trong code là literal, tags bên ngoài được xử lý.

### Bài 4 — Chuỗi `*/`

Giải thích tại sao `"/home/*/*.txt"` hoặc `".*/"` có thể phá traditional `/** ... */`. Viết lại example bằng Markdown `///` mà **không thay đổi pattern**.

**Tiêu chí đạt:** hiểu khác biệt Java lexer với Markdown parser và có source biên dịch được.

### Bài 5 — Fence dài hơn

Một API documentation dạy cách viết ba backticks. Hãy chọn **bốn backticks** hoặc **tildes** để code block bao ngoài vẫn chứa literal triple-backtick lines.

**Tiêu chí đạt:** không đóng block sớm, xem HTML hiển thị đúng ba backticks.

### Bài 6 — Dòng trống đúng

Viết một comment gồm ba paragraphs, một fenced block và hai tags `@param`/`@return`. Hãy cố ý thay một dòng `///` trống bằng dòng trống không prefix trong fixture, rồi so output HTML.

**Tiêu chí đạt:** mô tả được tại sao documentation comment bị tách và cách sửa.

### Bài 7 — Javadoc link và literal

So sánh:

```text
/// Dùng {@link String} để tạo link.
/// Dùng `{@link String}` để in cú pháp thô.
```

**Tiêu chí đạt:** biết rằng nội dung trong code span **không kích hoạt Javadoc tag**, còn ngoài code span có xử lý link.

### Bài 8 — Đổi fenced block sang external snippet

Một đoạn Java 40 dòng được copy vào docs và thường xuyên bị lệch với source thật. Nên giữ fenced block hay chuyển sang `{@snippet}`? Đề xuất cách đặt file testable, region, build tests.

**Tiêu chí đạt:** dùng external/hybrid snippet cho code cần đồng bộ với thực thi, không tuyên bố Javadoc tự compile code.

### Bài 9 — DocLint và kiểm HTML

Tạo project theo phần 9, chạy `javac` và `javadoc -Xdoclint:all -Werror`, mở trang HTML. Liệt kê tối thiểu năm tiêu chí kiểm: code spans, fence, `*/`, API links, tag placement.

**Tiêu chí đạt:** phân biệt compile source với render docs, có bằng chứng từ HTML.

### Bài 10 — Security review

Một code block docs hiển thị token thật, còn config Javadoc dùng script tô màu từ nguồn không tin cậy. Đề xuất thay dữ liệu test, quy trình audit và chính sách JavaScript/CSS.

**Tiêu chí đạt:** ví dụ không chứa secrets; chỉ sử dụng scripts/assets được review.

### Bài 11 — Multi-JDK compatibility

Một thư viện runtime nhắm Java 17 nhưng đội viết tài liệu muốn dùng JEP 467. Chỉ ra cách tách **toolchain tạo Javadoc** (JDK 23+) với **compiler/runtime target** của Java source, và loại test cần chạy để đảm bảo backward compatibility.

**Tiêu chí đạt:** không suy ra Markdown Javadoc là preview class-file feature; vẫn kiểm bytecode/API target thật.

### Bài 12 — Chẩn đoán hỏng Javadoc

Một class có `///` docs liền nhau, tuy nhiên sau một fenced example các dòng `@param` và `@return` xuất hiện như code thô. Hãy xác định nguyên nhân khả dĩ, quy trình xác minh, và cách sửa **không dùng `-Xdoclint:none`**.

**Tiêu chí đạt:** kiểm fence đóng, CommonMark parsing và HTML trước khi chỉnh tag.

## 17. Đáp án định hướng và tự kiểm tra

| Bài | Ý trả lời cốt lõi |
|---|---|
| **1–2** | Backtick code spans giữ literal; dấu backtick bên trong cần delimiter dài hơn, không dùng cách escape tùy tiện. |
| **3** | Fence `java` với đủ dấu đóng; `@Override`/`//`/`/* */` ở trong là code, còn `@param` ngoài là block tag. |
| **4** | Lexer Java sẽ kết thúc traditional block comment tại `*/`; `///` không có giới hạn đó. |
| **5** | Dùng ≥4 backticks hoặc ~~~ để chứa literal triple backticks. |
| **6** | Chuỗi `///` phải liên tiếp; dòng trống nội bộ phải có prefix `///`. |
| **7** | `{@link String}` ngoài code literal tạo link; trong backticks chỉ in chuỗi ký tự. |
| **8** | Code cần compile/test/đồng bộ thường thích hợp external/hybrid snippets; doclet không tự test. |
| **9** | `javac` + `javadoc` + DocLint + HTML render review là các lớp kiểm tra khác nhau. |
| **10** | Không đưa secret/JS không tin cậy vào docs; review assets và publish path. |
| **11** | JEP 467 stable cho Javadoc toolchain từ 23, nhưng runtime target của code Java vẫn phải build/test riêng. |
| **12** | Khả năng cao fence bị quên đóng hoặc tags nằm trong code block; sửa layout và kiểm HTML, không tắt lint. |

## 18. Checklist trước khi merge thay đổi Javadoc Markdown

```text
[ ] Đã xác định JDK/Javadoc Standard Doclet 23+ hiện hành.
[ ] Không bật --enable-preview cho JEP467 stable.
[ ] Mọi Markdown documentation comment được viết bằng các dòng /// liền nhau.
[ ] Dòng trống bên trong comment vẫn bắt đầu bằng ///.
[ ] Main description xuất hiện trước block tags.
[ ] Code ngắn được đặt trong code spans, không bị parse thành HTML/tags.
[ ] Code span chứa backticks dùng delimiter đủ dài.
[ ] Code nhiều dòng dùng fence hoặc indented code block hợp lệ.
[ ] Mọi fence được đóng đúng ký tự và đủ độ dài.
[ ] Info string java chỉ được xem là language hint, không cam kết highlighting.
[ ] Các dòng //, /* ... */, /** ... */ và */ hiển thị chính xác.
[ ] Chuỗi */ được bảo vệ bằng việc dùng /// chứ không làm biến đổi pattern.
[ ] JavaDoc tags trong code span/block là literal theo yêu cầu.
[ ] JavaDoc @param/@return/@throws thật nằm ngoài code block.
[ ] API links thực sự resolve khi dùng {@link ...} hoặc [Type#member()].
[ ] Không đưa untrusted raw HTML/scripts/secrets vào API documentation.
[ ] Source compile với JDK/compiler target đúng.
[ ] javadoc -Xdoclint:all -Werror và rendered HTML đã được review.
[ ] Các ví dụ cần kiểm thử được đưa vào Java tests/external snippets.
[ ] File docs được version hóa cùng API/library release.
```

## 19. Câu hỏi nhanh: điều gì thực sự thay đổi từ Java 23?

| Câu hỏi | Trả lời chính xác theo JDK 27 |
|---|---|
| **Javadoc Markdown có phải preview ở Java 23?** | **Không.** JEP 467 được triển khai chính thức ở JDK 23. |
| **Có dùng `///` thay cho `/** ... */` được không?** | **Có.** Cả hai loại docs được hỗ trợ; có thể dùng trong cùng source file. |
| **Một dòng trống thật có thuộc cùng `///` comment?** | **Không.** Muốn tạo blank line trong comment phải có dòng `///`. |
| **Có thể ghi nguyên `*/` trong Markdown docs không?** | **Có**, nếu dùng các dòng end-of-line documentation comments `///`, không phải traditional block comments. |
| **Code span có hiểu `{@link String}` thành link?** | **Không.** Bên trong code span, đó là literal text. |
| **Fenced block có xử lý `@param` không?** | **Không** ở bên trong code block; viết tag thật ở phần ngoài. |
| **Fenced block dùng dấu gì?** | Ba hoặc nhiều backticks; hoặc ba hoặc nhiều tildes. |
| **Ghi `java` sau fence đã tự tô màu syntax chưa?** | **Chưa chắc.** Doclet dùng info string làm CSS class/hint; highlighter cần hỗ trợ phù hợp. |
| **`{@snippet}` đã bị thay thế bởi Markdown fence?** | **Không.** Vẫn hỗ trợ từ JDK 18 và hữu ích cho regions, highlighting, linked examples. |
| **Javadoc tự compile/test Java snippet không?** | **Không.** Standard Doclet không tự compile/test snippets hoặc Markdown code blocks. |
| **`javac` thành công đã chứng minh Javadoc đúng chưa?** | **Chưa.** Phải chạy `javadoc` và xem HTML/DocLint. |
| **Có nên chuyển toàn bộ HTML/Javadoc truyền thống sang Markdown?** | **Không bắt buộc.** Chuyển có chọn lọc khi tăng readability, giảm lỗi `*/` và phù hợp style guide. |

## 20. Kết luận vận dụng

**JEP 467 là một cải tiến Javadoc đã ổn định từ Java 23, không phải preview.** Với JDK hiện đại, có thể dùng `///` Markdown documentation comments để viết những câu mô tả API dễ đọc và **giữ nguyên nội dung code**:

- Dùng **code span** cho method names, generic types, annotation names, patterns và Javadoc-tag syntax muốn in như text.
- Dùng **fenced code block** cho ví dụ Java nhiều dòng, kể cả dòng chứa `//`, `/* ... */`, `/** ... */`, `*/` và `{@link ...}`. Chúng được hiển thị nguyên văn, không mở thêm Java comments hay Javadoc tags.
- Nhớ các dòng `///` phải **liền nhau**, blank lines bên trong cần `///`, và tags `@param`/`@return`/`@throws` phải nằm **ngoài vùng literal** khi muốn doclet xử lý.
- Dùng fence đủ dài/tilde nếu chính ví dụ có dấu backticks; language hint `java` giúp cung cấp metadata CSS nhưng **không tự động biên dịch hoặc tô màu syntax**.
- Khi cần test/reuse ví dụ thật, cân nhắc **external/hybrid `{@snippet}`** và automated tests; Markdown fence đơn thuần chỉ lo phần trình bày.
- Kết hợp **compile source, DocLint, xem HTML và test code examples** trước khi merge tài liệu API.

**Quan trọng nhất:** lỗi `*/` trong traditional comment được tạo ở **Java lexer**, không thể chữa bằng Markdown styling sau đó. Dùng `///` đúng chỗ là giải pháp chuẩn, còn được hỗ trợ trong **JDK 27**, không cần cờ preview và không áp dụng bất kỳ API legacy mới nào.

## 21. Nguồn chính thức và tài liệu tiếp tục

1. **OpenJDK [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467)** — tính năng được triển khai trong JDK 23, không phải preview; phân biệt `///` với `/** ... */`, hỗ trợ Markdown.
2. **[Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html)** — giới thiệu, cú pháp `///`, whitespace/blank lines, code spans, fenced code blocks, `*/`, JavaDoc tags, rendered HTML.
3. **[Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html)** — quy tắc Standard Doclet, Markdown/CommonMark, CSS info strings, code literals, tag boundaries, escape sequences.
4. **[Oracle JDK 24 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html)** — đối chiếu tính ổn định của JEP 467 ngay sau Java 23.
5. **[Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html)** — `-d`, `-encoding`, `-docencoding`, `-charset`, `-Werror`, `-Xdoclint:all`, `--add-script` và các tùy chọn chuẩn.
6. **[Oracle JDK 27 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html)** — pipeline doclet, DocLint, HTML review, giới hạn kiểm HTML và custom doclet.
7. **[Oracle JDK 27 — Snippets](https://docs.oracle.com/en/java/javase/27/javadoc/snippets.html)** — `{@snippet}`, inline/external/hybrid snippets, regions, markup, testing snippets.
8. **OpenJDK [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413)** — snippet tags đã có từ JDK 18 và vẫn phù hợp cùng Markdown.
9. **[CommonMark 0.31.2 — Code Spans](https://spec.commonmark.org/0.31.2/#code-spans)** — backtick delimiters, dấu backtick literal, xử lý whitespace ở code span.
10. **[CommonMark 0.31.2 — Fenced Code Blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks)** — backticks/tildes, info string, số ký tự fence mở/đóng.
11. **[CommonMark 0.31.2 — Indented Code Blocks](https://spec.commonmark.org/0.31.2/#indented-code-blocks)** — code literal được thụt lề.
12. **[Java Language Specification 27 §3.7 — Comments](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.7)** — lexer phân biệt end-of-line comments với traditional comments và dấu `*/`.
13. **[Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)** — khi cần phân biệt tính năng ngôn ngữ preview với **Javadoc tooling** đã chuẩn hóa.

> **Giới hạn của bài STEP 4:** Tài liệu này cung cấp hướng dẫn, source mẫu và lệnh để người học tự thực hiện; worker **chưa chạy build, javadoc hay các bài test trong workspace**, và chưa thực hiện vòng **Content QA chuyên môn STEP 6**. Các kết quả HTML được mô tả là **kỳ vọng cần xác minh khi chạy thực tế**, không phải kết quả benchmark/test đã được thực thi.
