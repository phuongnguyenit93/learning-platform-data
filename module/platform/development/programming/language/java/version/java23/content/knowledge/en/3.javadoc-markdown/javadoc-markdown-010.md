# Quan hệ giữa Markdown, HTML và comment Javadoc truyền thống

## 1. Bức tranh tổng thể: ba lớp cú pháp, một mục tiêu tài liệu API

**JEP 467 — Markdown Documentation Comments** được chuẩn hóa trong **JDK 23**. Từ đó, standard doclet của `javadoc` hỗ trợ cả comment tài liệu truyền thống `/** ... */` và comment tài liệu Markdown `///`. Khả năng này vẫn có mặt trong **JDK 24, 25 LTS, 26 và 27**; **không cần `--enable-preview`**.

Bài thuộc chương **Javadoc Markdown** trong module `JAVA_VERSION_JAVA23`. Chủ đề **“Quan hệ giữa Markdown, HTML và comment Javadoc truyền thống”** nhằm trả lời bốn câu hỏi: nguồn Java dùng cú pháp nào; Javadoc parser hiểu nội dung ra sao; HTML xuất ra có cấu trúc gì; và nên chọn phương án nào trên JDK đang sử dụng.

Trong một tài liệu API có ba lớp tách biệt:

- **Vỏ documentation comment:** `/** ... */` hoặc các dòng `///` liên tiếp. Nó quyết định trình phân tích nào xử lý mô tả.
- **Ngôn ngữ đánh dấu trong mô tả:** kiểu truyền thống dùng **HTML + văn bản**; kiểu Markdown dùng **CommonMark + GFM pipe tables đơn giản**, và **vẫn có thể chứa HTML**.
- **Các JavaDoc tags mang ngữ nghĩa Java:** `@param`, `@return`, `@throws`, `{@link ...}`, `{@code ...}`, `{@inheritDoc}`, `{@snippet ...}`. Chúng **dùng được trong cả hai kiểu**, trừ các vị trí được coi là văn bản literal như Markdown code spans/fences.

Cả hai dạng tài liệu đều được standard doclet biến thành **HTML**. Markdown không phải định dạng đầu ra thay thế HTML của `javadoc`.

**Định hướng sử dụng hiện nay:** ưu tiên `///` khi nó làm paragraph, danh sách và ví dụ code dễ đọc hơn; giữ `/** ... */` ở các chỗ đang ổn định; dùng HTML trong `///` khi cần caption, cấu trúc bảng hoặc ngữ nghĩa HTML không thể biểu đạt đầy đủ bằng Markdown. Không ép toàn bộ codebase phải đổi một lần.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt traditional Javadoc, Markdown Javadoc, HTML, CommonMark, GFM và JavaDoc tags.
2. Hiểu comment `/** ... */` **không tự parse Markdown**, trong khi `///` có parser Markdown.
3. Biết **hai loại comment cùng tồn tại trong một source file**, nhưng một declaration chỉ nhận **một comment gần nhất**.
4. Kết hợp inline HTML và HTML blocks trong Markdown, tránh đặt Markdown bên trong HTML block rồi mong được render.
5. Chuyển paragraph, emphasis, lists, links, code, headings và tables từ traditional sang Markdown.
6. Giữ chính xác `@param`, `@return`, `@throws`, `{@link}` và `{@inheritDoc}`.
7. Phân biệt Java symbol reference link như `[String]` với text code span `String` và URL link.
8. Hiểu heading Markdown `#` được doclet tự điều chỉnh mức, khác raw HTML heading.
9. Tạo tài liệu `doc-files/*.md`, dùng `package-info.java` và nhận biết phạm vi hỗ trợ.
10. Dùng `javadoc -Xdoclint:all`, kiểm tra generated HTML và chuẩn hóa quy trình review.

## 2. So sánh nhanh hai kiểu documentation comments

| Tiêu chí | `/** ... */` (truyền thống) | `///` (Markdown) |
| --- | --- | --- |
| Vỏ cú pháp | Một block comment mở `/**` và đóng `*/`. | Các dòng `///` liên tục trước declaration. |
| Định dạng chính | HTML 5, văn bản và Javadoc tags. | CommonMark, GFM pipe tables, HTML và Javadoc tags. |
| Paragraph | `<p>` hoặc cấu trúc HTML. | Dòng `///` trống giữa các đoạn. |
| Emphasis | `<em>` và `<strong>`. | `*em*` và `**strong**`. |
| Inline code | `{@code text}` hoặc `<code>text</code>`. | Dấu backtick `code`; cũng hỗ trợ `{@code ...}`. |
| List | `<ul><li>` và `<ol><li>`. | `- item` hoặc `1. item`. |
| Link tới Java element | `{@link java.util.List}`. | `[java.util.List]` hoặc `{@link ...}`. |
| External URL | `<a href="...">...`. | `[text](https://...)` hoặc HTML. |
| Heading | `<h2>`, `<h4>`: tác giả đặt cấp. | `#`, `##`: doclet tự dịch cấp cho trang. |
| Code block | `<pre>`/`{@snippet}` khi phù hợp. | Fenced/indented blocks hoặc `{@snippet}`. |
| Table | HTML table đầy đủ. | GFM pipe table đơn giản, hoặc HTML. |
| Bảng có caption | HTML `<caption>`. | Nên dùng HTML table. |
| JavaDoc block tags | `@param`, `@return`, `@throws`. | **Giữ nguyên các tags**. |
| Output từ standard doclet | HTML pages. | HTML pages. |
| Toolchain | JDK cũ vẫn hiểu. | `javadoc` **JDK 23+** hoặc công cụ có hỗ trợ tương đương. |

**Không diễn giải sai:** JDK 23 đưa ra **cách viết mới**, không phải bãi bỏ cách viết trước. Nếu một dự án vẫn dùng traditional comments thì không vì thế mà trở thành lỗi thời.

### 2.1. Pipeline tổng quát

```mermaid
flowchart TD
    A["Java source declaration"] --> B{"Kiểu documentation comment?"}
    B -->|"Traditional"| C["HTML + JavaDoc tags"]
    B -->|"Markdown"| D["CommonMark + HTML + JavaDoc tags"]
    C --> E["Standard javadoc doclet"]
    D --> E
    E --> F["Generated HTML pages"]
    F --> G["Browser / IDE / API website"]
    G --> H["Review semantics, links, accessibility"]
```

Nên phân biệt **mã nguồn**, **parser**, **output HTML** và **trải nghiệm người đọc**. Một comment nhìn đẹp trong IDE chưa chắc được render đúng khi pipeline CI dùng JDK khác hoặc custom doclet.

## 3. Traditional comment `/** ... */` và HTML

Traditional documentation comment phải đặt ngay trước declaration Java:

```java
/**
 * Tính tổng hai số nguyên.
 *
 * <p>Đây là đoạn thứ hai chứa <strong>HTML</strong>.</p>
 *
 * @param left số hạng đầu
 * @param right số hạng sau
 * @return tổng, nếu không bị tràn
 * @throws ArithmeticException nếu phép cộng bị tràn số
 */
public static int add(int left, int right) {
    return Math.addExact(left, right);
}
```

Những điểm cần hiểu:

- `<p>`, `<strong>`, `<em>`, `<ul>`, `<table>` là HTML markup.
- `{@code ...}`, `{@link ...}` là **inline JavaDoc tags**, không phải HTML tags.
- `@param`, `@return`, `@throws` là **block Javadoc tags**.
- Javadoc bỏ phần tiền tố `*` trong cách viết truyền thống theo những quy tắc indentation riêng.
- Chuỗi `*/` kết thúc Java block comment nên **không thể viết nguyên văn bên trong** như dữ liệu tùy ý.

### 3.1. Traditional comment không tự hỗ trợ Markdown

```java
/**
 * Dòng **rất quan trọng** này chứa dấu hoa thị Markdown.
 * Dòng `value` có backticks.
 */
public void sample() { }
```

Cách này **không tương đương** viết `<strong>rất quan trọng</strong>` và `{@code value}`. Traditional comment được diễn giải theo HTML/Javadoc, **không kích hoạt CommonMark chỉ vì có dấu `*` hoặc backtick**.

Muốn trình bày đúng mà vẫn giữ traditional:

```java
/**
 * Dòng <strong>rất quan trọng</strong> này dùng HTML.
 * Dòng {@code value} dùng inline JavaDoc tag.
 */
public void sample() { }
```

Traditional Javadoc vẫn phù hợp với thư viện có tài liệu lâu năm, các bảng HTML phức tạp hoặc tooling phải hỗ trợ compiler/Javadoc cũ. Trên JDK 27 nó **không phải API legacy đã bị deprecate**.

### 3.2. `/* ... */` khác `/** ... */`

```java
/* Đây chỉ là comment Java thông thường. */
private int counter;

/** Đây là documentation comment truyền thống. */
public int counter() { return counter; }
```

Một dấu `*` hay hai dấu `*` sau dấu `/` quyết định compiler/doclet phân loại comment. Đừng giả định tất cả block comments đều xuất hiện trong Javadoc HTML.

## 4. Markdown `///`: quy tắc liền dòng và giữ indentation

Từ JDK 23, các dòng Java line comments bắt đầu bằng `///`, **liền nhau**, được nhận như documentation comment Markdown:

```java
/// Tính tổng hai số nguyên.
///
/// Đây là mô tả **Markdown**:
///
/// - Thao tác dùng `Math.addExact`.
/// - Phép tính phát hiện overflow.
///
/// @param left số hạng đầu
/// @param right số hạng sau
/// @return tổng nếu hợp lệ
/// @throws ArithmeticException nếu bị tràn số
public static int add(int left, int right) {
    return Math.addExact(left, right);
}
```

Các quy tắc quan trọng:

1. Mỗi dòng thuộc comment tài liệu cần có `///` sau optional leading whitespace.
2. Dòng trống **bên trong documentation comment** phải viết `///` riêng.
3. Một dòng trống thuần, không có `///`, **ngắt thành hai comment khác nhau**.
4. Sau khi bỏ indentation chung tối thiểu, khoảng trắng còn lại **có ý nghĩa** với Markdown lists, code blocks, line breaks.
5. Vẫn phải đặt comment ngay trước declaration, **trước annotation và modifiers**.
6. Một comment có thể có main description và các block tags, không phải chỉ là text Markdown.

### 4.1. Ví dụ đúng: dòng trống có `///`

```java
/// Mô tả thứ nhất.
///
/// Mô tả thứ hai vẫn thuộc cùng một comment.
///
/// @return kết quả
public int answer() { return 42; }
```

### 4.2. Ví dụ sai: dòng trống thuần chia đôi comment

```java
/// Mô tả này bị tách khỏi phần phía dưới.

/// Chỉ mô tả này gần method nhất.
/// @return kết quả
public int answer() { return 42; }
```

Khi có hai nhóm, Javadoc chỉ sử dụng comment gần declaration hơn; phần trước có thể trở thành **dangling documentation comment**. Trên JDK hỗ trợ, dùng `javac -Xlint:dangling-doc-comments` để phát hiện.

### 4.3. Indentation vẫn ảnh hưởng nội dung

```java
/// Danh sách:
///
/// - Mục cấp 1
///   - Mục cấp 2
///
///     Code được thụt trong khối.
public void nested() { }
```

Đừng dùng formatter xóa mọi indentation/trailing spaces trong `///`, bởi Markdown dựa vào chúng để quyết định nesting và các loại block.

## 5. Hai kiểu comments có thể cùng tồn tại trong một Java file

Bạn có thể dùng traditional comment cho một method và Markdown cho method khác:

```java
/**
 * Phiên bản tài liệu dùng <em>HTML</em>.
 *
 * @return văn bản
 */
public String oldStyle() { return "old"; }

/// Phiên bản tài liệu dùng *Markdown*.
///
/// @return văn bản
public String newStyle() { return "new"; }
```

**Không bắt buộc cả repository phải chuyển sang `///`.** Trên JDK 23–27, hai cách viết đều được standard doclet chấp nhận.

### 5.1. Chỉ một comment có hiệu lực trên mỗi declaration

```java
/** Comment truyền thống thứ nhất. */
/// Comment Markdown thứ hai.
public void doWork() { }
```

Hai comments **không cộng dồn**. Chỉ comment gần declaration nhất được gắn vào tài liệu method. Khi migrate từ `/** ... */` sang `///`, phải **chuyển toàn bộ nội dung có nghĩa** rồi loại comment cũ, không xếp hai comment sát nhau để “kế thừa”.

### 5.2. Comment phải đứng trước annotation

```java
/// Mô tả việc chuyển đối tượng thành chuỗi.
@Override
public String toString() {
    return "demo";
}
```

Đúng: comment nằm trước `@Override`. Đặt comment sau `@Override` hoặc chen vào giữa modifier và declaration có thể làm comment không được gắn như ý. Đây là quy tắc vị trí chung của Javadoc, không phải lỗi Markdown riêng.

## 6. Quy đổi cú pháp HTML sang Markdown

Bảng bên dưới dùng để hướng dẫn migration, **không phải công thức bảo đảm output DOM giống từng byte**:

| Tác vụ | Traditional HTML/Javadoc | Markdown `///` |
| --- | --- | --- |
| Tách paragraph | `<p>` | Một dòng `///` trống. |
| In nghiêng | `<em>text</em>` | `*text*`. |
| In đậm | `<strong>text</strong>` | `**text**`. |
| Inline code | `{@code foo()}` / `<code>foo()</code>` | `foo()` giữa cặp backticks. |
| Bullet list | `<ul><li>A</li><li>B</li></ul>` | `- A`, `- B`. |
| Numbered list | `<ol><li>...</li></ol>` | `1. ...`, `2. ...`. |
| HTTP link | `<a href="https://example.org">docs</a>` | `[docs](https://example.org)`. |
| API link | `{@link java.util.List}` | `[java.util.List]`. |
| API link, custom text | `{@linkplain java.util.List danh sách}` | `[danh sách][java.util.List]`. |
| Heading của method | `<h4>Ví dụ</h4>` | `# Ví dụ` và doclet tự điều chỉnh. |
| Code block | `<pre>` hoặc `{@snippet}`. | Fence `~~~java` hoặc `{@snippet}`. |
| Bảng nhỏ | HTML `<table>`. | GFM pipe table. |
| Bảng có caption | HTML `<caption>`. | **Giữ HTML**. |
| Contract tags | `@param`, `@return`, `@throws`. | **Giữ nguyên**. |

Tuy Markdown giảm nhiều cú pháp HTML lặp lại, **raw HTML vẫn hợp lệ trong Markdown**. Không nên đổi tất cả HTML nếu HTML có khả năng riêng cần giữ.

### 6.1. Paragraph khác một lần xuống dòng

```java
/// Câu trên dòng thứ nhất.
/// Câu trên dòng thứ hai vẫn cùng paragraph.
///
/// Đây mới là paragraph thứ hai.
public void paragraphs() { }
```

Một newline thông thường trong CommonMark không nhất thiết biến thành `<br>`. Với văn bản tài liệu, ưu tiên paragraphs đúng nghĩa thay vì thêm nhiều `<br>` để ép dòng.

Trong traditional:

```java
/**
 * Đây là paragraph thứ nhất.
 * <p>Đây là paragraph thứ hai.</p>
 */
public void paragraphs() { }
```

Khi đổi markup, kiểm tra HTML được sinh thay vì chỉ so số dòng trong source.

## 7. JavaDoc tags vẫn giữ nguyên trong Markdown

Các **inline tags** thường gặp:

- `{@link ...}`: liên kết tới Java symbol.
- `{@linkplain ...}`: liên kết với text không buộc font code.
- `{@code ...}`: code literal.
- `{@literal ...}`: text literal.
- `{@inheritDoc}`: kế thừa tài liệu từ supertype.
- `{@snippet ...}`: code example có cơ chế hỗ trợ riêng.
- `{@summary ...}`: giúp xác định summary đầu tài liệu.
- `{@value ...}`: liên kết/hiển thị giá trị field phù hợp.

Các **block tags** thường gặp:

- `@param`, `@return`, `@throws`/`@exception`.
- `@see`, `@since`, `@deprecated`.
- `@implSpec`, `@implNote` và các tag chuẩn/custom được doclet hỗ trợ.

**Không hiểu nhầm:** Chuyển sang Markdown không làm `@param` biến thành bullet list, cũng không làm `{@link}` trở nên không hợp lệ.

### 7.1. Cùng một hợp đồng method bằng hai dạng

Traditional:

```java
/**
 * Chuẩn hóa chuỗi đầu vào.
 *
 * @param text chuỗi không được là {@code null}
 * @return kết quả được cắt khoảng trắng hai đầu
 * @throws NullPointerException nếu {@code text} là {@code null}
 */
public static String normalize(String text) {
    return text.trim();
}
```

Markdown:

```java
/// Chuẩn hóa chuỗi đầu vào.
///
/// @param text chuỗi không được là `null`
/// @return kết quả được cắt khoảng trắng hai đầu
/// @throws NullPointerException nếu `text` là `null`
public static String normalize(String text) {
    return text.trim();
}
```

Ở ví dụ thứ hai, `null` và `text` được bao bởi backticks trong nội dung thực tế, tạo code spans. Javadoc vẫn hiểu các block tags như cũ.

### 7.2. Main description phải đứng trước block tags

```java
/// Tính số lượng phần tử.
///
/// @return tổng số phần tử
/// Dòng này tiếp tục nội dung của @return,
/// không quay lại làm main description.
public int count() { return 0; }
```

Khi bắt đầu một `@return` hay `@param`, phần sau là **nội dung tag** cho tới tag kế tiếp hoặc hết comment. Muốn có paragraph mô tả độc lập, đặt nó **trước tag đầu tiên**.

### 7.3. `{@inheritDoc}` hỗ trợ mix traditional và Markdown

```java
interface Processor {
    /**
     * Xử lý một chuỗi.
     *
     * @param value nội dung
     */
    void process(String value);
}

final class ProcessorImpl implements Processor {
    /// {@inheritDoc}
    ///
    /// Triển khai này ghi dữ liệu đã nhận.
    @Override
    public void process(String value) {
        System.out.println(value);
    }
}
```

Quy tắc kế thừa dựa trên **method inheritance** chứ không yêu cầu parent và child cùng dùng một định dạng comment. Đừng lạm dụng `{@inheritDoc}` trên method không override/implement được tài liệu tương ứng.

## 8. Link syntax: URL, Java symbol và inline code không giống nhau

### 8.1. URL link

```java
/// Xem [Java Documentation](https://docs.oracle.com/en/java/).
public void help() { }
```

Đây là **Markdown URL link**. Trong traditional, tác giả có thể dùng `<a href="...">...`.

### 8.2. Reference links tự nhận Java symbols

```java
import java.util.List;

/// Trả về một [List].
///
/// Xem thêm [String], [String#chars()] và [java.util.Map].
///
/// Cũng có thể ghi [một danh sách][java.util.List].
///
/// @return danh sách tên
public List<String> names() {
    return List.of("An", "Bình");
}
```

Giải thích:

- `[List]` là JavaDoc reference link tới type nếu được resolve bằng import/package/context.
- `[String#chars()]` liên kết tới method.
- `[một danh sách][java.util.List]` có text tùy ý, tương tự `{@linkplain java.util.List một danh sách}`.
- `[java.base/]` có thể liên kết tới module, `[java.util]` tới package.
- `[text](https://...)` là URL link, không tự link tới symbol.
- `List` giữa backticks chỉ là **code span**, không nhất thiết có hyperlink.

Đừng đánh đồng “nhìn như tên class” với “đã tạo hyperlink”. Với API, links đúng làm tài liệu hữu ích hơn rất nhiều.

### 8.3. Escape ký tự `[ ]` trong tên method có mảng

Một Java symbol reference tới `String.copyValueOf(char[])` có dấu ngoặc vuông trong type `char[]`. Với Markdown reference label, phải escape chúng theo CommonMark:

```java
/// Gọi [String#copyValueOf(char\[\])] nếu có mảng `char`.
public void arrayLink() { }
```

Nếu không escape `[ ]`, parser Markdown có thể hiểu sai ranh giới reference label. Khi link unresolved, `-Xdoclint` và xem generated HTML giúp phát hiện.

### 8.4. Explicit reference definitions có phạm vi giới hạn

```java
/// Đọc [quy chuẩn nhóm][guide].
///
/// [guide]: https://example.org/java-docs
public void seeGuide() { }
```

Definition `[guide]` phải ở **cùng documentation comment**, không nằm ở comment của class/method khác. Một reference dùng trong main description không thể trỏ đến definition nằm trong phần của `@return` hay tag khác. Với câu summary đầu tiên, tránh phụ thuộc vào user-defined reference labels được định nghĩa tận phía sau; dùng link inline khi cần.

## 9. HTML trong `///`: inline HTML khác HTML block

Markdown Javadoc **cho phép chèn HTML**. Điều này không có nghĩa mọi tổ hợp HTML và Markdown luôn được parse như nhau.

### 9.1. Inline HTML

```java
/// Diện tích đo bằng m<sup>2</sup>.
///
/// <span class="note">Lưu ý cho người đọc.</span>
public void area() { }
```

Inline HTML phù hợp với phần tử HTML không có Markdown tương đương gọn và rõ. Nên giữ đơn giản, tránh inline CSS phức tạp gây lệ thuộc Javadoc theme.

### 9.2. Markdown không parse bên trong HTML block

```java
/// <div>
/// **Dòng này trong HTML block không được parse Markdown strong.**
/// </div>
///
/// **Dòng này** nằm ngoài HTML block và là Markdown strong.
public void mixed() { }
```

Theo quy tắc **CommonMark HTML blocks**, Markdown syntax trong HTML block được coi là raw text thay vì trở thành `<strong>` hay danh sách Markdown. Bởi vậy **không đặt `**bold**` hoặc pipe tables bên trong `<div>`/`<table>` rồi mong doclet tự diễn giải**.

Nếu muốn danh sách trong HTML block, viết HTML list:

```java
/// <div>
/// <ul>
/// <li>Bước một</li>
/// <li>Bước hai</li>
/// </ul>
/// </div>
public void htmlList() { }
```

Hoặc bỏ HTML block, dùng Markdown list:

```java
/// Các bước:
///
/// - Bước một
/// - Bước hai
public void markdownList() { }
```

### 9.3. Không lồng GFM table vào `<table>`

**Sai mục đích**:

```java
/// <table>
/// | Tên | Giá trị |
/// | --- | --- |
/// | A | 1 |
/// </table>
public void wrongTable() { }
```

Đây không phải cách tạo HTML table có các hàng/cột tương ứng với GFM table, vì parser đang ở **HTML block**. Hãy viết **bảng GFM thuần** hoặc **bảng HTML thuần**.

### 9.4. Raw HTML phải được review

Dù dùng traditional hay Markdown:

- Viết HTML 5 hợp lệ và có semantic meaning.
- Tránh tự tạo `id` trùng với anchor JavaDoc-generated.
- Kiểm tra links, heading hierarchy, captions và screen reader support.
- Không nhúng HTML/JS lấy từ dữ liệu chưa được kiểm duyệt.
- Không nghĩ standard doclet sẽ tự sửa/sanitize mọi lỗi HTML.

**`javadoc` không phải HTML validator đầy đủ.** Doclint hỗ trợ tìm lỗi, nhưng luôn kiểm tra HTML output nếu có raw markup.

## 10. Headings: cấp Markdown `#` không giống raw HTML `<h2>`

Trong documentation comment traditional dùng HTML, specification khuyến nghị:

- Với module/package/type descriptions, headings trong comment bắt đầu từ **`<h2>`**.
- Với method/constructor/field descriptions, headings bắt đầu từ **`<h4>`**.
- Với standalone HTML pages trong `doc-files`, heading có thể bắt đầu **`<h1>`**.

Đây là cấp heading trong **generated HTML page**, nơi standard doclet đã tạo heading cho module/class/method.

### 10.1. Traditional method comment

```java
/**
 * Tính chiều dài.
 *
 * <h4>Ví dụ</h4>
 * <p>Sử dụng phương thức này trong ứng dụng gọi.</p>
 */
public int length() { return 1; }
```

### 10.2. Markdown method comment

```java
/// Tính chiều dài.
///
/// # Ví dụ
///
/// Sử dụng phương thức này trong ứng dụng gọi.
///
/// ## Lưu ý
///
/// Đây là nội dung heading cấp con.
public int length() { return 1; }
```

Trong `///`, Markdown heading **bắt đầu bằng `#` cho heading cấp cao nhất**; Javadoc tự chuyển sang heading level phù hợp khi tạo HTML. **Đừng copy `<h4>` thành `####`** như một phép thay máy móc, vì doclet đã tự điều chỉnh ngữ cảnh.

### 10.3. HTML headings bên trong Markdown

```java
/// Tính chiều dài.
///
/// <h4>Ví dụ HTML</h4>
/// <p>Raw HTML heading do tác giả chọn cấp.</p>
public int length() { return 1; }
```

Raw `<h4>` **không được điều chỉnh như Markdown `#`**. Tác giả cần tự bảo đảm đúng heading hierarchy. Khi tạo anchors cho heading, đọc generated HTML; đừng hardcode IDs khi chưa thấy output thực.

## 11. Tables: GFM đơn giản, HTML khi cần accessibility

### 11.1. GFM pipe table

```java
/// Mã kết quả:
///
/// | Mã | Ý nghĩa |
/// | --- | --- |
/// | 200 | Thành công |
/// | 404 | Không tìm thấy |
public void codes() { }
```

GFM pipe table đơn giản được standard doclet hỗ trợ trong `///`. Nó phù hợp bảng nhỏ, ít nested content, không cần gộp ô.

### 11.2. HTML table có `<caption>` và header

```java
/// Mã kết quả:
///
/// <table>
/// <caption>Mã trạng thái và ý nghĩa</caption>
/// <thead>
/// <tr><th scope="col">Mã</th>
///     <th scope="col">Ý nghĩa</th></tr>
/// </thead>
/// <tbody>
/// <tr><td>200</td><td>Thành công</td></tr>
/// <tr><td>404</td><td>Không tìm thấy</td></tr>
/// </tbody>
/// </table>
public void codes() { }
```

Theo Oracle Javadoc Guide, **GFM tables thiếu caption và một số khả năng accessibility**. Khi tài liệu cần `<caption>`, `scope`, merged cells, headers nhiều tầng hoặc semantics bảng đặc biệt, HTML table là lựa chọn phù hợp.

**Markdown và HTML bổ sung nhau**, không phải cách mới bắt buộc thay hoàn toàn cách cũ.

## 12. Code spans, code fences và `{@snippet}`

### 12.1. Inline code khác JavaDoc link

Traditional:

```java
/**
 * Gọi {@code Math.max(a, b)} để lấy số lớn hơn.
 */
public void explain() { }
```

Markdown:

```java
/// Gọi `Math.max(a, b)` để lấy số lớn hơn.
public void explain() { }
```

Ở câu Markdown trên, nội dung `Math.max(a, b)` được bao bởi backticks trong tệp cuối cùng, tạo **code span**. Nó không tự sinh JavaDoc link. Muốn link, dùng `[Math#max(int, int)]` hoặc `{@link Math#max(int, int)}`.

### 12.2. Fenced code blocks

```java
/// Ví dụ:
///
/// ~~~java
/// int larger = Math.max(5, 9);
/// System.out.println(larger); // 9
/// ~~~
public void example() { }
```

Fences có thể dùng **ba backticks** hoặc **ba tildes**. Info string `java` cho biết ngôn ngữ của đoạn code; **không có bảo đảm mọi Javadoc output đều tự tô màu như IDE**. CSS/script có thể được thêm theo cấu hình doclet/site.

### 12.3. JavaDoc tags trong code spans/fences là literal

```java
/// Cú pháp tag chỉ được *hiển thị*, không xử lý:
///
/// `{@link java.lang.String}`
///
/// ~~~text
/// {@link java.lang.String}
/// @Override
/// ~~~
///
/// Liên kết thật nằm ngoài code block: [String].
public void tagLiteral() { }
```

Trong Markdown code span hoặc fenced/indented code block, chuỗi `{@link ...}` hay `@Override` **không được nhận như JavaDoc tag**. Đây là lợi thế khi tài liệu hóa ví dụ về chính cú pháp của Javadoc.

### 12.4. `{@snippet}` có giá trị riêng

`{@snippet ...}` được chuẩn hóa từ **JDK 18 (JEP 413)** và vẫn dùng được trong cả traditional và Markdown documentation comments. Nó hữu ích nếu cần:

- Liên kết trong code snippet tới API elements.
- Highlight/regions/replacements.
- Dùng external snippet source, phù hợp kiểm tra drift với code thực.
- Trình bày một chương trình ví dụ phức tạp có cấu trúc.

Fenced code blocks đơn giản, nhưng **không mặc nhiên được compiler chạy/kiểm chứng**. Không coi một code fence có `java` là một unit test.

### 12.5. Dấu `*/` trong ví dụ

Traditional block comment bị đóng nếu có nguyên văn chuỗi `*/`. Trong Markdown `///`, vì mỗi dòng là Java line comment, bạn có thể viết:

```java
/// Pattern ví dụ:
///
/// ~~~text
/// .*/
/// ~~~
public void pattern() { }
```

Chuỗi `.*/` không làm kết thúc `///`. Đây là ưu điểm thực tế khi tài liệu hóa regex, glob hoặc source snippets chứa comment Java.

## 13. Escaping và các ranh giới JavaDoc tag parsing

### 13.1. Một `@` ở đầu dòng có thể thành block tag

Một block tag như `@param` xuất hiện ở đầu dòng nội dung, sau bỏ comment prefix/whitespace. Nếu muốn viết literal `@something` ở đầu dòng, dùng code fence hoặc HTML entity `&#064;` thay vì trông chờ Javadoc không nhận nó là tag.

```java
/// Đây là phần mô tả.
///
/// @param user người dùng
/// @return kết quả
public String hello(String user) {
    return "Xin chào " + user;
}
```

Các dòng mô tả **sau `@return`** tiếp tục phần `@return`, không trở lại main description cho đến hết comment.

### 13.2. Escaping không hoàn toàn giống nhau

- **Markdown `///`**: CommonMark hỗ trợ escapes cho punctuation, code spans, code fences và HTML entities.
- **Traditional `/** ... */`**: JavaDoc có những escape sequences ngữ cảnh như `@@`, `@/` và `@*` cho các tình huống đặc biệt.
- **Cả hai**: có thể dùng HTML entities như `&lt;`, `&gt;`, `&amp;` và `&#064;` khi cần.
- **Java source**: dù là traditional hay Markdown, tài liệu vẫn phải xuất hiện trong **Java comments hợp lệ**.

Không thay escapes bằng search-and-replace đơn giản nếu không kiểm tra lại parse semantics.

### 13.3. HTML và bảo mật tài liệu

Raw HTML có thể hữu ích nhưng cũng làm phát sinh lỗi accessibility/markup hoặc rủi ro khi dữ liệu tài liệu không đáng tin cậy. Standard doclet **không bảo đảm tự làm sạch hoặc tự sửa hoàn toàn** HTML có thể chứa nội dung thực thi. Khi publish public API docs, review việc nhúng scripts/styles/external resources theo chính sách bảo mật của tổ chức.

## 14. Ví dụ Java độc lập: một class với cả hai phong cách

Tạo **`src/lesson/docs/DocStyles.java`** trong thư mục thực hành:

```java
package lesson.docs;

import java.util.List;

/// # Bộ phép toán số học
///
/// Ví dụ class dùng **Markdown Javadoc**.
///
/// Xem [List] và [Math#multiplyExact(int, int)].
///
/// <span class="note">Ghi chú HTML inline.</span>
public final class DocStyles {

    private DocStyles() {
    }

    /**
     * Nhân đôi một số nguyên.
     *
     * <p>Method này dùng <strong>HTML truyền thống</strong>.</p>
     *
     * @param value số nguyên đầu vào
     * @return kết quả nhân đôi
     * @throws ArithmeticException nếu bị tràn số
     */
    public static int traditionalDouble(int value) {
        return Math.multiplyExact(value, 2);
    }

    /// Nhân đôi một số nguyên.
    ///
    /// Method này dùng **Markdown**, nhưng vẫn có
    /// [liên kết tới method cũ][#traditionalDouble(int)].
    ///
    /// # Ví dụ
    ///
    /// ~~~java
    /// int result = DocStyles.markdownDouble(21);
    /// System.out.println(result); // 42
    /// ~~~
    ///
    /// | Đầu vào | Kết quả |
    /// | --- | --- |
    /// | 21 | 42 |
    ///
    /// @param value số nguyên đầu vào
    /// @return kết quả nhân đôi
    /// @throws ArithmeticException nếu bị tràn số
    public static int markdownDouble(int value) {
        return Math.multiplyExact(value, 2);
    }

    /// In kết quả của **hai methods có tài liệu khác kiểu**.
    ///
    /// @param args tham số command-line, không sử dụng
    public static void main(String[] args) {
        System.out.println(traditionalDouble(21));
        System.out.println(markdownDouble(21));
    }
}
```

Điểm học được:

- Class dùng `///`; method thứ nhất dùng `/** ... */`; method thứ hai dùng `///`.
- `@param`, `@return` và `@throws` giữ contract như nhau.
- `[Math#multiplyExact(int, int)]` là JavaDoc symbol link.
- `[liên kết tới method cũ][#traditionalDouble(int)]` thể hiện alternate link text.
- `<span>` là inline HTML được phép trong Markdown.
- `# Ví dụ` là Markdown heading tự được doclet điều chỉnh level.
- GFM table và code fence nằm trong Markdown method comment, không đòi thêm thư viện.
- Không cần `--enable-preview` vì đây là JEP 467 đã final.

### 14.1. Biên dịch và chạy

Với JDK 23 trở lên:

```bash
java --version
javac --version
javadoc --version

javac --release 23 -d build/classes \
  src/lesson/docs/DocStyles.java

java -cp build/classes lesson.docs.DocStyles
```

Kỳ vọng:

```text
42
42
```

Đường dẫn là ví dụ cho Bash/Linux/macOS; trên Windows PowerShell có thể viết câu lệnh một dòng. `javac --release 23` chọn ngôn ngữ/API/class file theo Java 23, **không phải cờ kích hoạt Markdown**.

### 14.2. Sinh HTML Javadoc bằng standard doclet

```bash
javadoc -d build/docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  src/lesson/docs/DocStyles.java
```

Sau khi tạo tài liệu, mở trang thường là:

```text
build/docs/lesson/docs/DocStyles.html
```

Hãy kiểm tra bằng mắt:

1. Hai methods đều có mô tả.
2. `@param`/`@return`/`@throws` xuất hiện dưới đúng method.
3. Liên kết tới `Math.multiplyExact` và `traditionalDouble` có đích đúng.
4. Code fence, bảng và paragraphs hiển thị đúng.
5. Heading Markdown trong method **không bị biến thành HTML `<h1>` cấp trang**.
6. Inline HTML `<span>` hiển thị hợp lệ.
7. Không có warnings/errors về JavaDoc tag hoặc link unresolved.

**Cần phân biệt:** dùng `javadoc` JDK 23+ để đọc `///`; nếu ứng dụng phải chạy trên Java 21, một compiler mới hơn vẫn có thể biên dịch source **`--release 21`** khi source và dependencies chỉ dùng API Java 21. Đây là khả năng **tooling**, không làm Java 23 trở thành runtime minimum bắt buộc chỉ vì tài liệu `///`.

## 15. `package-info.java` và `doc-files/*.md`

Javadoc không chỉ tài liệu hóa class/method. Tài liệu cho package nên đặt ở `package-info.java`, còn tài liệu nhiều trang có thể đặt trong `doc-files`.

### 15.1. Package documentation

Tạo file **`src/lesson/docs/package-info.java`**:

```java
/// # Gói ví dụ
///
/// Cung cấp các phương thức học **JavaDoc Markdown**.
///
/// Xem [lesson.docs.DocStyles].
package lesson.docs;
```

Dạng này áp dụng `///` ngay trước package declaration. Không cần trở về `package.html` lịch sử chỉ để có đoạn văn mô tả gói.

### 15.2. Standalone Markdown page

Cấu trúc ví dụ:

```text
src/
└── lesson/
    └── docs/
        ├── DocStyles.java
        ├── package-info.java
        └── doc-files/
            └── guide.md
```

Nội dung file `guide.md`:

```markdown
# Hướng dẫn sử dụng

Tài liệu này là Markdown độc lập, không cần tiền tố `///`.

- Gọi `DocStyles.traditionalDouble(21)`.
- Gọi `DocStyles.markdownDouble(21)`.

Đọc thêm [Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/).
```

Standard doclet hỗ trợ **`doc-files/*.md` và `doc-files/*.html`**. File Markdown được xử lý như Markdown documentation; **title** được suy từ heading đầu. Các JavaDoc tags có thể được xử lý theo quy tắc doclet ở những file này.

**Không giả định `README.md` ở root tự được import vào Javadoc**. Cần đặt đúng `doc-files` hoặc dùng các option/doclet tương ứng. **YAML front matter kiểu Pandoc không được standard doclet hỗ trợ**.

## 16. Quy trình migration từ traditional sang Markdown

Không có lý do chuyển toàn bộ source code một lần. Hướng migration nên làm theo từng phần có lợi ích rõ:

1. Ghi lại **JDK của `javadoc`/IDE/CI**. Muốn dùng `///` phải có support từ JDK 23.
2. Sinh **baseline HTML** của comment truyền thống trước khi sửa.
3. Chuyển markup đơn giản: `<p>` → dòng `///` trống, `<em>` → `*...*`, `<strong>` → `**...**`.
4. Chuyển lists thành Markdown khi không có nested HTML semantics phức tạp.
5. Giữ `@param`, `@return`, `@throws`, `@implSpec`, `{@inheritDoc}` và những tags quan trọng.
6. Chuyển API links có chọn lọc: `{@link SomeClass}` → `[SomeClass]` nếu có thể resolve, còn không giữ JavaDoc tag.
7. Giữ các HTML tables có captions/semantic headers; không nhét GFM table vào `<table>`.
8. Sửa headings theo **Markdown `#`**, không copy `<h4>` thành `####` máy móc.
9. Dùng code fences cho ví dụ đơn giản; giữ `{@snippet}` khi cần chức năng riêng.
10. Kiểm tra escaped HTML entities, raw HTML blocks và các dấu `*/` ở mã ví dụ.
11. Chạy `javadoc -Xdoclint:all`, xem generated HTML, links, headings, tables, code.
12. Review các thay đổi theo **những diff nhỏ có thể xác minh**, không trộn với refactor code không cần thiết.

### 16.1. Khi không nên chuyển

Giữ traditional nếu tài liệu ngắn và đang rõ, nếu dự án còn chạy doclet cũ, hoặc nếu có HTML tables phức tạp cần kiểm soát chặt. **`/** ... */` không deprecated chỉ vì `///` đã tồn tại**. Mục tiêu là tài liệu đúng, dễ bảo trì và có thể kiểm thử, không phải đạt tỷ lệ `///` 100%.

## 17. Kiểm thử chất lượng Javadoc trong CI

Một chương trình **compile Java thành công** không chứng minh tài liệu render đúng hoặc link hợp lệ. Nên có các checks:

```bash
# Compiler: phát hiện comment không gắn declaration.
javac -Xlint:dangling-doc-comments \
  -d build/classes src/lesson/docs/DocStyles.java

# Javadoc: kiểm tra tags và nhiều vấn đề HTML.
javadoc -Xdoclint:all \
  -encoding UTF-8 \
  -d build/docs \
  src/lesson/docs/DocStyles.java
```

**Không dùng `-Xdoclint:none` để che warnings rồi coi tài liệu đã đúng**. Nếu công cụ báo lỗi, đọc nguyên nhân và sửa source. Vì Javadoc không kiểm tra được mọi loại HTML/Markdown error, cần thêm **visual review** và accessibility/link checks.

| Hạng mục | Cách kiểm | Lý do |
| --- | --- | --- |
| Doc comment attached | `-Xlint:dangling-doc-comments` và HTML sinh ra. | Comment sai vị trí bị bỏ qua. |
| Summary and blocks | Kiểm tra đoạn đầu, paragraph/list. | Markdown line breaks khác HTML `<p>`. |
| Java symbol links | Mở `[Class]`/`{@link}` trong output. | Một tên không resolve được có thể thành broken reference. |
| HTML block | Xem `<div>`/`<table>` chứa text hay markup. | Markdown không parse trong block HTML. |
| Headings | Xem hierarchy của type/method/field. | HTML raw levels khác Markdown levels tự dịch. |
| Tables | GFM vs HTML caption/headers. | Accessibility không giống nhau. |
| Code samples | Kiểm tra indentation, literal tags và content. | Source snippet có thể được render sai hoặc lỗi thời. |
| `doc-files/*.md` | Kiểm tra trang được sinh và điều hướng. | Đặt file sai thư mục dẫn đến không có docs. |
| Raw HTML | HTML 5, IDs và scripts. | Doclet không tự sanitize/sửa mọi lỗi. |
| Cross-JDK | JDK 23/25/27 nếu dự án yêu cầu. | Output và diagnostics có thể khác theo toolchain. |

Một pipeline có thể dùng **JDK 25 LTS để sinh Markdown Javadoc**, trong khi phần Java code được build bằng **`--release 21`** và chạy kiểm thử trên Java 21. Hãy ghi toolchain version để không nhầm Javadoc capability với class-file target.

## 18. Các sai lầm thường gặp

| Nhận định sai / triệu chứng | Giải thích |
| --- | --- |
| “Markdown đã thay thế `/** ... */` trong JDK 23.” | Sai: cả hai được hỗ trợ đến JDK 27. |
| “Viết `**bold**` trong traditional sẽ thành HTML strong.” | Không tự parse Markdown trong traditional comment. |
| “`///` chỉ là Java comment thường và Javadoc không nhận.” | Từ JDK 23, chuỗi `///` trước declaration được nhận là Markdown doc comment. |
| “Dòng trống không có `///` vẫn thuộc cùng doc comment.” | Sai: nó ngắt comment; chỉ comment gần declaration nhất có hiệu lực. |
| “Hai comments liền nhau được Javadoc cộng dồn.” | Sai: một declaration chỉ nhận một comment gần nhất. |
| “`@param` không còn cần thiết trong `///`.” | Sai: Javadoc tags vẫn có vai trò contract. |
| “`{@link}` trong code fence vẫn trở thành link.” | Sai: literal code không parse tags. |
| “`<div>**bold**</div>` chắc chắn render bold.” | Không; Markdown không parse bên trong HTML block. |
| “GFM table bọc `<table>` sẽ thành HTML table đúng.” | Sai: Markdown trong HTML block không tự sinh rows. |
| “GFM table luôn đủ caption và accessibility.” | Không, cần HTML table khi có yêu cầu đó. |
| “`#` trong method docs sẽ tạo literal HTML `<h1>`.” | Không: Javadoc tự điều chỉnh level. |
| “`<h4>` được tự chỉnh như Markdown heading.” | Raw HTML heading do tác giả chọn. |
| “Backticks quanh `String` nghĩa là link tới API.” | Không: đó là code span; dùng `[String]` hoặc `{@link String}`. |
| “`[String]` luôn resolve ở mọi nơi.” | Symbol resolution tùy import/package/context. |
| “Có `java` ở code fence đảm bảo syntax highlighting.” | Không bảo đảm; còn tùy styles/scripts/site. |
| “`{@inheritDoc}` buộc parent và child cùng kiểu comment.” | Không; traditional và Markdown có thể trộn giữa supertype/subtype. |
| “`README.md` tự xuất hiện trong Javadoc.” | Không; dùng `doc-files/*.md` hoặc options rõ ràng. |
| “YAML front matter hoạt động trong `doc-files/*.md`.” | Không được standard doclet hỗ trợ. |
| “Compile pass là HTML Javadoc chắc chắn đúng.” | Cần `javadoc -Xdoclint:all` và review output. |
| “Markdown Javadoc cần `--enable-preview`.” | Sai: JEP 467 final từ JDK 23. |
| “Standard doclet sẽ sanitize tất cả HTML untrusted.” | Không có bảo đảm như vậy; phải review. |

## 19. Bài tập và checklist

### 19.1. Bài tập thực hành

1. Tạo hai methods cùng contract, một traditional và một Markdown, rồi so generated HTML.
2. Viết `**strong**` trong traditional comment; so với `<strong>`.
3. Chuyển ba `<p>` truyền thống thành paragraphs Markdown có dòng `///` trống.
4. Tạo một dòng trắng thuần giữa hai `///` groups và quan sát warning dangling comment.
5. Thêm `@param`, `@return`, `@throws` vào Markdown method, xác minh doclet nhận đủ.
6. Đặt `{@link String}` trong code span rồi ngoài code span; kiểm tra literal vs link.
7. Chuyển `{@link java.util.List}` thành `[java.util.List]` và kiểm tra kết quả.
8. Tạo link tới `String.copyValueOf(char[])` với escapes trong Markdown reference label.
9. Đặt `**bold**` trong `<div>` và ngoài HTML block; so cách render.
10. Chuyển HTML table hai cột sang GFM pipe table, rồi thêm yêu cầu caption để chọn HTML.
11. So Markdown heading `#` với traditional method heading `<h4>`.
12. Tạo code fence `~~~java` có ví dụ chứa `*/`.
13. Viết interface traditional và implementation Markdown dùng `{@inheritDoc}`.
14. Di chuyển doc comment xuống sau `@Override`, quan sát mất kết nối với declaration.
15. Tạo `package-info.java` và `doc-files/guide.md`, sinh tài liệu package.
16. Tạo Markdown reference label ở comment khác, rồi sửa lại cho nằm cùng comment.
17. So việc dùng code fence với `{@snippet}` trong một đoạn hướng dẫn.
18. Chạy `javadoc -Xdoclint:all` trên JDK 25 hoặc 27, sửa tất cả diagnostics có ý nghĩa.
19. Lập kế hoạch migration 100 comments truyền thống: chọn scope, review links/HTML/code và bảo toàn tags.
20. Đề xuất checklist reviewer cho comment bị thay đổi: vị trí, syntax, links, tags, HTML blocks và accessibility.

### 19.2. Checklist trước khi phát hành tài liệu

- [ ] Tool `javadoc` dùng là JDK **23+** nếu cần `///`.
- [ ] Hiểu `/** ... */` vẫn được hỗ trợ, không bị loại bỏ.
- [ ] Không mong Markdown markup trong traditional comment được tự parse.
- [ ] Chuỗi `///` liền nhau; dòng trắng trong comment viết thành `///`.
- [ ] Comment trước annotation/modifier của declaration.
- [ ] Không để hai documentation comments trước một declaration và mong chúng cộng nội dung.
- [ ] Contract tags `@param`/`@return`/`@throws` đầy đủ, đúng chữ ký.
- [ ] Phân biệt `[Class]` API link và `Class` code span.
- [ ] Links và reference definitions ở đúng phạm vi.
- [ ] Markdown heading dùng `#` và HTML heading dùng level có chủ đích.
- [ ] Markdown không nằm trong HTML block nếu muốn được parse.
- [ ] HTML tables có `<caption>`/headers khi yêu cầu accessibility.
- [ ] Code spans/fences giữ nguyên nội dung literal, không làm tag bị xử lý nhầm.
- [ ] `doc-files/*.md` đặt đúng vị trí, không dùng YAML front matter.
- [ ] `javadoc -Xdoclint:all` pass và generated HTML đã được xem.
- [ ] Tránh raw HTML/script chưa review trong docs công khai.
- [ ] Không dùng `--enable-preview` cho Javadoc Markdown final từ JDK 23.

## 20. Nguồn chính thức và ghi nhớ

### 20.1. Đặc tả và hướng dẫn

- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): JDK 23 final.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): hướng dẫn gốc.
- [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): hướng dẫn **hiện hành** về `///`, HTML, headings, links, tables, `doc-files`.
- [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): đối chiếu traditional `/** ... */`, Markdown `///`, JavaDoc tags, parse rules.
- [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): đối chiếu thời điểm JEP 467 ra đời.

### 20.2. Công cụ và cú pháp liên quan

- [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): standard doclet, doclint và dangling comments.
- [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments`.
- [OpenJDK JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): `{@snippet}` hỗ trợ ví dụ code.
- [CommonMark Specification](https://spec.commonmark.org/): HTML blocks, inline syntax, links, whitespace và escapes.
- [GitHub Flavored Markdown Tables](https://github.github.com/gfm/#tables-extension-): bảng pipe đơn giản.
- [Oracle JDK 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html): tổng quan cách dùng Javadoc hiện hành.

### 20.3. Kết luận

**Ghi nhớ:** Từ **JDK 23**, có thể dùng **`///` Markdown Javadoc** bên cạnh **`/** ... */` traditional Javadoc**. Traditional dùng **HTML + JavaDoc tags**, còn Markdown dùng **CommonMark + GFM pipe tables + HTML + JavaDoc tags**. Hai kiểu có thể **cùng tồn tại trong một Java file**, nhưng **một declaration chỉ nhận comment gần nhất**, không cộng dồn. Dùng Markdown để viết paragraph, lists, code, links và headings dễ đọc; dùng HTML khi cần semantic table/caption hoặc các cấu trúc không có trong Markdown. **Markdown không parse bên trong HTML blocks**; `#` tự điều chỉnh heading level, khác raw HTML `<h4>`. Tags `@param`, `@return`, `@throws` và `{@inheritDoc}` tiếp tục có ý nghĩa. Trên JDK 25 LTS/JDK 27, hãy dùng đúng `javadoc`, chạy `-Xdoclint:all`, xem HTML kết quả và chuyển đổi **có kiểm soát**, không coi traditional comment hay mọi HTML là đã lỗi thời.
