# Markdown documentation comments chính thức từ Java 23

> **Chương: Javadoc Markdown — module Java 23.** **JEP 467 — Markdown Documentation Comments** được đưa vào **JDK 23 (tháng 9/2024)** như một **tính năng chính thức của công cụ JavaDoc**, cho phép viết tài liệu API trực tiếp trong mã Java bằng những dòng liên tiếp bắt đầu với `///`. Standard doclet hiểu **CommonMark**, bổ sung bảng đơn giản, liên kết tham chiếu đến phần tử Java và các tag JavaDoc truyền thống. Đây **không phải preview**, không cần `--enable-preview`, không thay đổi logic chạy của chương trình. Đến **29/11/2026**, JDK 25 LTS và JDK 27 vẫn hỗ trợ cơ chế này; với dự án mới nên dùng **JDK/vendor còn được bảo trì**, đồng thời kiểm tra phiên bản của **`javadoc` thực sự tạo tài liệu**, thay vì dựa vào ví dụ preview hoặc công cụ đã ngừng hỗ trợ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Markdown JavaDoc của JEP 467** với ghi chú `//`, Markdown README và JavaDoc `/** ... */` truyền thống.
2. Viết đúng cú pháp `///` **liên tục**, hiểu tác động của dòng trắng, thụt lề và nơi đặt documentation comment.
3. Dùng **định dạng CommonMark**: nhấn mạnh, danh sách, mã inline, fenced code, heading và bảng đơn giản.
4. Tạo liên kết **đúng kiểu JavaDoc** tới module, package, type, field, method, section và liên kết ngoài.
5. Kết hợp với **`@param`, `@return`, `@throws`, `@since`, `@see`, `{@inheritDoc}`, `{@snippet}`** khi thích hợp.
6. Dựng tài liệu HTML có kiểm tra lỗi bằng **`javadoc` 23+**, DocLint và rà trực quan.
7. Cân nhắc chuyển tài liệu cũ sang Markdown **có chọn lọc** mà không làm hỏng link, accessibility, docs build hay minimum JDK.
8. Hiểu tại sao **một lỗi Markdown không nhất thiết khiến công cụ báo lỗi** và biết thiết lập CI tương ứng.

### Kết quả mong đợi của bài thực hành

| Thứ cần chứng minh | Bằng chứng |
| --- | --- |
| Chú thích `///` được nhận diện | HTML sinh ra có mô tả API thay vì mất comment |
| Markdown được render | Đoạn văn, danh sách và khối mã có bố cục mong đợi |
| Java element links hợp lệ | Các link type/method dẫn đến đúng trang/phần tử |
| JavaDoc tags hợp lệ | `@param`/`@return`/`@throws` xuất hiện đúng nội dung |
| Toolchain ổn định | `javac` và `javadoc` đúng JDK 23+; không cần preview |
| CI đáng tin cậy | DocLint và `-Werror` khi phù hợp; HTML được kiểm tra thêm |
| Bài không dùng kiến thức lỗi thời | Không khuyến nghị tự động đổi toàn bộ `/**...*/` hay dùng flags preview không cần thiết |

## 2. JEP 467 giải quyết vấn đề gì?

Tài liệu API Java vốn được viết theo kiểu JavaDoc truyền thống:

```java
/**
 * Trả về danh sách tên đã chuẩn hóa.
 *
 * <p>Ví dụ:
 * <pre>{@code
 * var names = Names.normalize(List.of(" An ", " B "));
 * }</pre>
 *
 * @param raw các chuỗi đầu vào
 * @return danh sách đã chuẩn hóa
 */
```

Kiểu này **vẫn hoàn toàn được hỗ trợ**. Nhưng khi tài liệu chứa nhiều đoạn văn, danh sách và ví dụ mã, người viết phải phối hợp HTML, `{@code}`, `{@link}` và những thẻ đóng/mở dễ gây mất cân đối.

Với **JEP 467**, có thể viết tương đương bằng Markdown:

~~~~java
/// Trả về danh sách tên đã chuẩn hóa.
///
/// Ví dụ:
///
/// ```java
/// var names = Names.normalize(List.of(" An ", " B "));
/// ```
///
/// @param raw các chuỗi đầu vào
/// @return danh sách đã chuẩn hóa
~~~~

Dòng `///` là **line documentation comment**: văn bản nằm sát source code, được JavaDoc thu thập và render thành HTML. Một vài lợi ích thực tế:

- **Dễ đọc trong editor** ngay cả khi chưa sinh tài liệu HTML.
- **Danh sách, code và heading** có cú pháp gọn hơn HTML thuần.
- Vẫn có **liên kết kiểu JavaDoc**, tìm tới khai báo Java bằng symbol reference, không phải chỉ là link URL.
- Vẫn giữ các **block/inline tags** như `@param`, `@return` và `{@inheritDoc}`.
- Có thể **pha trộn nhiều kiểu comment giữa các khai báo** trong một source file; không ép toàn bộ codebase chuyển ngay.

### Định vị đúng tính năng trong Java 23

| Thuộc tính | Trạng thái |
| --- | --- |
| JEP | **467 — Markdown Documentation Comments** |
| Bắt đầu hỗ trợ | **JDK 23** |
| Thành phần | **tools / javadoc**, liên quan cú pháp comment và Compiler Tree API |
| Tình trạng tại Java 23 | **Delivered / standard**, không phải preview hay incubator |
| Có cần `--enable-preview`? | **Không** |
| Có cần `--add-modules`? | **Không** đối với JavaDoc Markdown |
| Cú pháp đặc trưng | Các dòng liên tiếp `///` đặt ngay trước khai báo cần mô tả |
| Khả năng hỗ trợ hiện nay | **Javadoc JDK 23–27**, tùy bản build và pipeline |
| Cái không đổi | Java language semantics, Java bytecode, runtime GC/JIT và API của chương trình |

**Đừng nhầm JEP 467 với** các JEP Java 23 còn preview như **Module Import Declarations (JEP 476)**, **Scoped Values (JEP 481)** hay **Stream Gatherers (JEP 473)**. JavaDoc Markdown đã chính thức ngay tại release được giới thiệu; các API/cú pháp kia có vòng đời khác.

## 3. Cú pháp `///`: quy tắc chính xác và các bẫy

### 3.1. Nhiều dòng `///` liên tiếp tạo thành một documentation comment

~~~~java
/// Tóm tắt một dòng.
///
/// Đây là đoạn mô tả thứ hai, sau một dòng `///` trống.
///
/// - Mục thứ nhất.
/// - Mục thứ hai.
public class Greeting {
}
~~~~

**Quy tắc:**

- Mỗi dòng bắt đầu bằng **khoảng trắng tùy chọn**, sau đó là **ba dấu gạch chéo `///` nhận dạng comment Markdown**; nội dung sau tiền tố được xử lý như văn bản tài liệu.
- Các dòng thuộc **cùng một documentation comment phải liền kề**. Nếu cần **dòng trống của tài liệu**, viết `///` trống.
- **Dòng vật lý trống thật** chen giữa sẽ **tách thành hai comment khác nhau**; phần nằm xa khai báo có thể **không được tính vào tài liệu**.
- Chú thích phải nằm **ngay trước khai báo** được mô tả (package, module, class, method, constructor, field...) chứ không nằm tùy ý giữa các lệnh.
- Khi cùng một khai báo có nhiều documentation comments kế nhau, **chỉ một comment được công nhận** theo quy tắc của doclet; tránh đặt hai mô tả chồng lấn và nghĩ chúng sẽ được ghép.
- Một source file có thể dùng cả `/** ... */` và `///`, **ở những khai báo khác nhau**.

Ví dụ **sai do ngắt dòng vật lý**:

~~~~java
/// Mô tả quan trọng sẽ không được ghép với phần phía dưới.

/// Mô tả thực sự sát khai báo.
public class BrokenDocs {
}
~~~~

Dòng vật lý trống chia đoạn thành hai documentation comments. **Đúng** là:

~~~~java
/// Mô tả đầu tiên.
///
/// Mô tả kế tiếp sau một dòng Markdown trống.
public class CorrectDocs {
}
~~~~

### 3.2. Phân biệt `//`, `///` và `/** ... */`

| Cú pháp | JavaDoc chuẩn đọc như tài liệu API? | Vai trò |
| --- | --- | --- |
| `// ghi chú` | **Không** (chỉ comment nguồn thông thường) | Ghi chú nội bộ |
| `/// mô tả` | **Có**, từ JDK 23 | JavaDoc Markdown |
| `/** mô tả */` | **Có**, từ lâu | JavaDoc truyền thống |
| `/* ghi chú */` | **Không** như JavaDoc truyền thống | Comment khối thường |
| `# README` trong file tùy ý | **Không tự trở thành API docs** | Tài liệu repo; có thể dùng `doc-files/*.md` khi đúng vị trí |

**Không biến `///` thành một comment trong JavaScript/Kotlin rồi mong `javadoc` xử lý.** Đây là cú pháp thuộc hệ công cụ Java và chuẩn doclet của JDK.

### 3.3. Xử lý dấu cách và thụt lề

Theo tài liệu JavaDoc:

1. Loại bỏ phần khoảng trắng đầu dòng và ba dấu `///`.
2. Loại phần thụt lề chung của **những dòng không trống**, để dòng ít thụt lề nhất bắt đầu ở cột 0.
3. **Giữ** các khoảng trắng thụt lề tương đối còn lại và khoảng trắng cuối dòng, vì chúng có thể ảnh hưởng Markdown, đặc biệt các đoạn mã.

Ví dụ:

~~~~java
/// ## Ví dụ
///
///     int x = 42;
///     System.out.println(x);
public class IndentExample {
}
~~~~

Sau chuẩn hóa, nội dung vẫn có **code block thụt lề bốn dấu cách**. Nếu chỉnh code format tự động, phải kiểm tra công cụ có làm mất thụt lề Markdown cần thiết không. Với ví dụ dài, **fenced code** thường dễ kiểm soát hơn.

### 3.4. Vị trí của documentation comment

JavaDoc chỉ gắn comment với các khai báo phù hợp. Ví dụ:

~~~~java
/// Tài liệu cho lớp.
@Deprecated
public class Decorated {
    /// Tài liệu cho hằng số.
    public static final int LIMIT = 10;

    /// Trả về giới hạn.
    /// @return giá trị giới hạn
    public int limit() {
        return LIMIT;
    }
}
~~~~

Comment đứng **trước annotation** thuộc khai báo. Nếu đặt comment **sau annotation hoặc giữa modifiers và tên khai báo**, công cụ có thể không gắn với phần tử như mong muốn. Thực hành tốt là đặt JavaDoc ngay trước toàn bộ declaration.

## 4. Markdown được hỗ trợ: viết sao cho HTML đúng kỳ vọng

**Chuẩn nội dung** của JavaDoc Markdown là **CommonMark**, cộng các phần mở rộng riêng của JavaDoc cho **Java references, tags** và bảng dạng **GFM pipe table**. Không nên khẳng định nó hỗ trợ *mọi* GitHub Flavored Markdown extension hoặc mọi plugin Markdown như Mermaid tự động.

| Cú pháp trong `///` | Kết quả thường có | Lưu ý |
| --- | --- | --- |
| `*nhấn mạnh*`, `**đậm**` | Văn bản italic/bold | Theo CommonMark |
| ``mã inline`` | Code span | `@param` và `{@...}` bên trong là **văn bản literal**, không xử lý tag |
| `- mục` hoặc `1. mục` | Danh sách có thứ tự/không thứ tự | Dòng cần liền kề `///` |
| `> ghi chú` | Blockquote | Giữ thụt lề |
| `# Chi tiết` | Heading | Doclet tự điều chỉnh cấp heading khi đặt trong trang API |
| Fenced ```java` | Code block | Info string tạo CSS class, **không bảo đảm có syntax highlighting JS** |
| `[List]` | Java element link | Cần resolve symbol trong ngữ cảnh source |
| `[tài liệu](https://example.org)` | URL link thông thường | Đọc kiểm tra links ngoài |
| GFM `| cột | cột |` | Bảng đơn giản | Bảng có caption và accessibility yêu cầu cân nhắc HTML |
| Inline HTML, HTML entities | Cấu trúc mà Markdown khó diễn đạt | Markdown thường **không phân tích bên trong HTML block** |

### Heading và bố cục trang

Trong comment `///`, bắt đầu heading Markdown ở **`#`**, sau đó dùng `##` / `###` khi lồng cấp. **Javadoc điều chỉnh heading level trong HTML sinh ra** cho phù hợp cấu trúc trang API. Không tự hardcode heading `<h4>` trong mọi comment chỉ để khớp một layout hiện tại.

### Dùng Markdown table khi nào?

Ví dụ bảng đơn giản:

~~~~java
/// | Mức | Ý nghĩa |
/// |-----|---------|
/// | LOW | Chấp nhận |
/// | HIGH | Cần xét duyệt |
public enum RiskLevel { LOW, HIGH }
~~~~

**Nhược điểm cần biết:** cú pháp GFM pipe table của JavaDoc **không cung cấp caption và các khả năng accessibility nâng cao như HTML table**. Khi tài liệu API công khai cần caption/structured headers/semantics phức tạp, dùng HTML có chủ đích và kiểm tra WCAG/DocLint, thay vì ép mọi bảng vào Markdown.

### Không trộn Markdown và raw HTML một cách tùy tiện

CommonMark phân biệt **inline HTML** và **HTML blocks**. Markdown không tự được phân tích bên trong một HTML block theo cách người viết đôi khi mong đợi. Nếu cần kết hợp, để Markdown ở các đoạn riêng và kiểm tra HTML được tạo.

**Ưu tiên:** văn bản đơn giản → Markdown; cấu trúc đặc biệt → HTML đúng chuẩn; Java element references → cú pháp liên kết của JavaDoc; code có chức năng phụ trợ → `{@snippet}` khi thực sự cần.


## 5. Liên kết đến các phần tử Java: điểm khác biệt với Markdown thông thường

Khi viết tài liệu kỹ thuật, một URL viết tay tới một file HTML cụ thể dễ hỏng sau khi thư viện đổi package/module hoặc phiên bản JavaDoc. JEP 467 cung cấp **extended Markdown reference links** để trỏ thẳng đến phần tử Java theo cú pháp JavaDoc.

### 5.1. Link nhanh, dùng tên symbol

| Ý định | Cú pháp trong comment `///` | Ghi chú |
| --- | --- | --- |
| Module | `[java.base/]` | Dấu `/` thể hiện module reference |
| Package | `[java.util]` | Package reference |
| Class | `[java.lang.String]` hoặc `[String]` | Có thể rút gọn nếu được JavaDoc resolve |
| Class có import | `[List]` | Cần `import java.util.List;` khi dùng tên ngắn |
| Field | `[String#CASE_INSENSITIVE_ORDER]` | Tham chiếu field |
| Method | `[String#chars()]` | Tham chiếu method không tham số |
| Method có array argument | `[String#copyValueOf(char\[\])]` | Escape `[`/`]` nằm trong link label |
| Heading/section anchor | `[mục chi tiết][SomeType##section-id]` | Link đến generated ID/anchor |
| URL ngoài | `[CommonMark](https://spec.commonmark.org/)` | Markdown URL thông thường |

Ví dụ tài liệu của một method:

~~~~java
/// Chuẩn hóa phần tử của [List] và sử dụng [String#strip()].
///
/// Để hiểu cách làm việc với chuỗi, đọc [String].
///
/// Tham khảo [Java SE API][java.base/] và
/// [đặc tả CommonMark](https://spec.commonmark.org/).
public static List<String> normalize(List<String> input) {
    // ...
}
~~~~

Đây là **đoạn minh họa documentation comment**, phần `// ...` là placeholder, không phải một method đầy đủ độc lập. Với code biên dịch thực tế, xem ví dụ tại mục 7.

### 5.2. Muốn hiển thị nhãn riêng: `[text][element]`

- `[List]`: phần hiển thị mặc định là tên phần tử, theo kiểu monospace của JavaDoc.
- `[một danh sách][List]`: phần hiển thị là **“một danh sách”**; đích vẫn là type `java.util.List`.
- `[hàm loại khoảng trắng][String#strip()]`: hiển thị tên dễ đọc nhưng link vẫn trỏ đến method thực.

Đừng nhầm:

- `[tên](https://example.org)`: **link URL** theo Markdown.
- `[tên][List]`: **link phần tử Java** theo mở rộng Javadoc, khi `List` được resolve.
- `[tên][my-label]` + `[my-label]: https://...`: **reference link Markdown chuẩn**, dùng nhãn do tác giả định nghĩa.

**Giới hạn phạm vi của nhãn:** một Markdown reference definition dùng trong **main description** không mặc nhiên được lookup từ nội dung của một `@param`/`@return` tag; cùng một label cần được định nghĩa trong đúng phần comment theo Javadoc spec. Khi tạo docs lớn, ưu tiên **Java element links đơn giản** để tránh rủi ro scope.

### 5.3. Overload và parameter types

Khi có nhiều overload, phải trỏ tới signature đúng. Một link kiểu `[String#copyValueOf(char\[\])]` chứa array parameter, vì vậy dấu ngoặc vuông `[`/`]` bên trong link cần được **escape** bằng `\`, tránh parser Markdown hiểu nhầm cấu trúc link.

Nếu dùng class/method của thư viện ngoài, tài liệu được tạo có thể cần các tùy chọn **`-link`/`-linkoffline`, classpath/module-path** phù hợp để xây link. Trước khi release API docs, mở URL thật của những method overload quan trọng và kiểm tra DocLint.

### 5.4. Link nội bộ tới section và khả năng ổn định

JavaDoc hỗ trợ notation `##` để liên kết đến ID hoặc anchor trong tài liệu đã sinh. Nhưng **generated anchors có thể phụ thuộc heading name, cách xử lý Unicode và doclet**.

Để link quan trọng sống lâu, ưu tiên:

1. Link đến Java member/type có tên ổn định.
2. Nếu cần section: dùng ID/anchor có chủ đích và **kiểm tra HTML đầu ra**.
3. Tránh hardcode những đường dẫn tương đối `SomeClass.html#...` mà không có regression test.

**Không phải mọi dấu `[... ]` trong README đều được JavaDoc coi là Java symbol.** Mở rộng này thuộc **JavaDoc Markdown standard doclet**; renderer Markdown tổng quát không hiểu Java type references.

## 6. JavaDoc tags vẫn hoạt động trong `///`

Markdown **không thay thế toàn bộ hệ thống JavaDoc tags**. Tài liệu API còn cần các mối quan hệ chính xác giữa param/return/exception và khai báo Java.

### 6.1. Block tags

| Tag | Mục đích | Sử dụng trong `///` |
| --- | --- | --- |
| `@param` | Ý nghĩa tham số/kiểu generic | Đặt sau mô tả chính |
| `@return` | Mô tả giá trị trả về | Cần cho method có return value phù hợp |
| `@throws` hoặc `@exception` | Hợp đồng exception | Ghi điều kiện ném exception, không chỉ nêu tên |
| `@since` | Phiên bản **API của thư viện** xuất hiện | Không mặc định điền “23” chỉ vì comment dùng JDK 23 |
| `@see` | Tham chiếu API khác | Có thể cùng tồn tại với Markdown link |
| `@implSpec` / `@implNote` | Điều kiện triển khai/ghi chú | Nội dung có thể dùng Markdown |
| `@deprecated` | Thông tin migration cho API deprecated | Phối hợp với annotation `@Deprecated` khi cần |

Một ví dụ cho method:

~~~~java
/// Tạo nhãn an toàn để hiển thị.
///
/// @param name tên đầu vào; không được `null`
/// @return giá trị đã loại khoảng trắng đầu/cuối
/// @throws NullPointerException nếu `name` là `null`
public static String label(String name) {
    return java.util.Objects.requireNonNull(name).strip();
}
~~~~

**Ranh giới đặc biệt:** **main description kết thúc khi bắt đầu block tag đầu tiên**. Không đặt một đoạn mô tả mới sau `@return` rồi nghĩ nó sẽ được render như phần main description; nếu muốn bổ sung, đưa vào nội dung của tag tương ứng hoặc viết ở phía trên block tags.

### 6.2. Inline tags

Các inline tags như:

- `{@inheritDoc}`: lấy tài liệu được kế thừa từ method bị override.
- `{@link java.util.List}`: vẫn được hỗ trợ nếu tác giả thích JavaDoc truyền thống.
- `{@code ...}`, `{@literal ...}`: xử lý literal/format đặc biệt; với văn bản đơn giản có thể dùng code span Markdown.
- `{@snippet : ... }`: code sample có metadata/markup phong phú hơn fenced code.
- `{@summary ...}`: kiểm soát tóm tắt được đưa vào bảng liệt kê API trong các trường hợp đặc biệt.

**Điểm quan trọng:** trong **Markdown code span** và **fenced/indented code block**, chuỗi `{@inheritDoc}`, `@param` hoặc `{@link ...}` được coi là **văn bản literal**, không kích hoạt JavaDoc tag. Muốn tag hoạt động, đặt nó **ngoài code block/span**.

Ví dụ literal:

~~~~java
/// Để ghi chính văn bản `{@inheritDoc}` trong ví dụ:
///
/// ~~~text
/// {@inheritDoc}
/// @param sample
/// ~~~
///
/// Đoạn code trên không thực hiện chức năng kế thừa tài liệu.
public void printExample() { }
~~~~

### 6.3. Tái sử dụng tài liệu khi override

~~~~java
interface LabelSource {
    /// Trả về nhãn hiện hành.
    /// @return chuỗi nhãn
    String currentLabel();
}

final class CachedLabelSource implements LabelSource {
    /// {@inheritDoc}
    @Override
    public String currentLabel() {
        return "ready";
    }
}
~~~~

JavaDoc có thể kế thừa tài liệu giữa **Markdown** và **traditional** comments, không bắt buộc hai khai báo sử dụng cùng định dạng. Tuy nhiên, `{@inheritDoc}` vẫn phải xuất hiện ở **ngữ cảnh hợp lệ của method override** và theo quy tắc của JavaDoc; không dùng nó như phép include toàn bộ Markdown file.

### 6.4. Fenced code và `{@snippet}`: chọn khi nào?

**Fenced code**:

- Tốt cho đoạn ngắn minh họa usage.
- Dễ đọc ngay trong source.
- Có thể kèm **info string** như `java` hoặc `text`; JavaDoc có thể tạo CSS class để các công cụ trình bày riêng thực hiện syntax highlighting.
- **Không bảo đảm compile/test** ví dụ nằm trong comment.

**`{@snippet}`**:

- Phù hợp khi cần liên kết tới Java declarations trong code, đánh dấu region, highlight dòng, hoặc trỏ đến snippet source external.
- Có cú pháp và các quy tắc riêng; không phải mọi text trong `{@snippet}` đều tự động biên dịch.
- Nên dùng khi đã có quy trình **test code samples** để ngăn tài liệu drift so với implementation.

Không thêm thư viện JavaScript highlight tùy tiện vào trang tài liệu công khai; nếu dùng `javadoc --add-script` hoặc custom stylesheet, phải có review về nguồn, CSP/security và accessibility.

## 7. Bài thực hành hoàn chỉnh: class Java dùng `///`

Tạo thư mục (đây là **mẫu để người học tự thực hành**, STEP_4 không tạo các file ví dụ riêng):

```text
src/
  com/
    example/
      docs/
        Labels.java
        package-info.java
        doc-files/
          usage.md
```

### 7.1. Tệp `src/com/example/docs/Labels.java`

~~~~java
package com.example.docs;

import java.util.List;
import java.util.Objects;

/// Chuẩn hóa [List] gồm các nhãn hiển thị.
///
/// Mỗi phần tử được xử lý bằng [String#strip()] và những
/// phần tử trống sẽ bị loại bỏ. Giữ nguyên thứ tự đầu vào.
///
/// # Ví dụ
///
/// ~~~java
/// var result = Labels.normalize(List.of(" An ", "", "B "));
/// // result.equals(List.of("An", "B")) == true
/// ~~~
///
/// Đọc thêm [tài liệu của List][List] hoặc [java.base/].
///
/// @since 1.0
public final class Labels {

    private Labels() { }

    /// Trả về một danh sách mới chứa các nhãn không trống.
    ///
    /// @param input danh sách đầu vào; bản thân và từng phần tử
    ///              đều không được `null`
    /// @return danh sách nhãn đã loại khoảng trắng và bỏ chuỗi rỗng
    /// @throws NullPointerException nếu `input` hoặc một phần tử là `null`
    public static List<String> normalize(List<String> input) {
        Objects.requireNonNull(input, "input");

        return input.stream()
                .map(s -> Objects.requireNonNull(s, "element").strip())
                .filter(s -> !s.isEmpty())
                .toList();
    }
}
~~~~

**Giải thích ví dụ:**

- `Labels` là public API type, document comment đặt trước class.
- `[List]` được resolve nhờ `import java.util.List;`.
- `[String#strip()]` trỏ đến method Java SE đã có từ Java 11.
- Dấu `///` trên dòng trống bảo đảm mô tả không bị tách.
- Code fence `~~~java` trong source được CommonMark hỗ trợ. Ở file Markdown bài học, dùng outer `~~~~java` để tránh nested fence gây nhầm khi hiển thị.
- `@since 1.0` chỉ **phiên bản ví dụ của thư viện**, không nói method được đưa vào Java SE 1.0.
- Code dùng các Java APIs ổn định; **không dùng preview features**.

### 7.2. Tệp `src/com/example/docs/package-info.java`

~~~~java
/// Cung cấp tiện ích làm sạch nhãn cho ứng dụng.
///
/// API được trình bày bằng **Javadoc Markdown**.
///
package com.example.docs;
~~~~

`package-info.java` là cách **được khuyến nghị** cho mô tả package; không nên tạo `package.html` mới chỉ để bắt chước hệ thống cũ. Có thể thêm package annotations nếu cần theo cú pháp Java.

### 7.3. Tệp `src/com/example/docs/doc-files/usage.md`

~~~~markdown
# Hướng dẫn dùng Labels

Các nhãn đầu vào được xử lý mà không sửa đổi danh sách ban đầu.

Ví dụ:

```java
var normalized = com.example.docs.Labels.normalize(
        java.util.List.of(" An ", "", "B "));
```

Sử dụng liên kết API đến [com.example.docs.Labels].
~~~~

**Đây là standalone Markdown document**, không thêm `///` trước mỗi dòng. `javadoc` hỗ trợ `doc-files/*.md`, xử lý thành trang bổ sung cho package, với tiêu đề lấy từ heading đầu tiên. Liên kết và JavaDoc tags trong file có thể được xử lý theo cơ chế standard doclet; phải kiểm tra link sau khi sinh HTML.

**Không sử dụng YAML front matter kiểu Pandoc** trong `doc-files/*.md` và kỳ vọng JavaDoc hiểu metadata đó. Javadoc Markdown không đồng nghĩa với một trình dựng website bất kỳ.

### 7.4. Biên dịch và dựng HTML

Trên **JDK 23+** có cả `javac` và `javadoc`:

```sh
java --version
javac --version
javadoc --version

# Biên dịch Java source bình thường. Không cần --enable-preview.
javac --release 23 -encoding UTF-8 -d out \
    src/com/example/docs/Labels.java \
    src/com/example/docs/package-info.java

# Dựng tài liệu cho package, phát hiện các lỗi phổ biến.
javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d build/docs \
    -sourcepath src com.example.docs
```

**Điều kiện sử dụng lệnh trên:**

- Thư mục `src/com/example/docs` chứa đúng source Java/package như minh họa.
- Shell ví dụ là Bash/POSIX, với `\` để xuống dòng; trên PowerShell hãy viết một dòng hoặc dùng continuation riêng của PowerShell.
- JDK 23+ hỗ trợ `///`. Nếu dùng `javac`/`javadoc` cũ hơn, kết quả có thể khác hoặc mất documentation.
- `-Xdoclint:all` phát hiện nhóm lỗi syntax/reference/missing/accessibility/HTML thông thường, còn `-Werror` biến warnings thành build failure.
- Nếu project đang thiếu docs cho API public khác, `-Werror` có thể làm build đỏ; việc sửa docs cần phù hợp policy chứ không tắt kiểm tra toàn cục.
- Các command này là **hướng dẫn để tự chạy**, chưa được thực thi trong bước viết Knowledge.

### 7.5. Kết quả đầu ra cần kiểm tra

Sau khi chạy `javadoc`, mở:

```text
build/docs/index.html
build/docs/com/example/docs/package-summary.html
build/docs/com/example/docs/Labels.html
```

Trong trình duyệt, xác nhận:

1. Phần class `Labels` có mô tả tiếng Việt, không bị bỏ nửa đầu do dòng trống.
2. Heading “Ví dụ” và code fence hiển thị đúng dạng, không lộ ký hiệu `~~~` như văn bản thô.
3. Link `List` và `String#strip()` dẫn tới API hợp lệ.
4. Method `normalize` có `@param`, `@return` và `@throws` đúng nội dung.
5. Trang package hiển thị phần giới thiệu.
6. File `doc-files/usage.md` được xử lý thành tài liệu bổ sung; đường dẫn output và link thực tế cần được kiểm tra thay vì đoán tuyệt đối.
7. Không có broken links, HTML thiếu semantic headings, lỗi accessibility hay nội dung Markdown bị in raw.

**Nếu chỉ compile mà không chạy `javadoc` thì chưa kiểm tra được JEP 467.** Ngược lại, docs được tạo nhưng HTML sai bố cục cũng chưa phải là bài kiểm thử đạt.

## 8. `@snippet`, code fences và ví dụ phải đồng bộ với source

Khi comment chứa ví dụ:

~~~~java
/// Ví dụ nhanh:
///
/// ~~~java
/// var result = Labels.normalize(List.of(" A ", ""));
/// ~~~
~~~~

`javadoc` **hiển thị** đoạn đó, nhưng **không tự chứng minh nó biên dịch hoặc khớp behavior thật**. Một số lựa chọn hiện hành:

| Lựa chọn | Lợi thế | Trách nhiệm kiểm thử |
| --- | --- | --- |
| Markdown code fence | Nhanh, dễ đọc, phù hợp 1–10 dòng usage | CI tự kiểm tra bằng unit tests hoặc snippet test harness nếu cần |
| `{@snippet}` inline | Có cơ chế đánh dấu/highlight region và JavaDoc semantics | Đảm bảo cú pháp tag, nội dung compile đúng |
| `{@snippet file=...}` external | Có thể chia sẻ file nguồn testable với docs | Quản lý snippet path, version và CI |
| `doc-files/*.md` | Thích hợp cho hướng dẫn dài, sơ đồ, giải thích | Test navigation, links, HTML/accessibility |
| `/** ... */` truyền thống | Phù hợp với codebase cần giữ compatibility cũ | Không bắt buộc migrate sang `///` |

**Ví dụ minimal của inline snippet** (dùng trong một method comment thực, thay `Labels` bằng API tương ứng):

~~~~java
/// Ví dụ sử dụng:
///
/// {@snippet :
/// var values = java.util.List.of(" A ", "");
/// var normalized = Labels.normalize(values);
/// }
public void demo() { }
~~~~

Javadoc có quy tắc cân bằng dấu ngoặc nhọn và cách xử lý content cho `{@snippet}`. **Không đặt nội dung snippet trong fenced Markdown code block** nếu muốn JavaDoc xử lý inline tag thật; ở trong code block nó sẽ là literal text.

**Phân biệt info string và công cụ highlighting:** dòng `~~~java` hoặc ```java` giúp JavaDoc tạo metadata CSS class, nhưng không có nghĩa trình duyệt đã tự kèm bộ tô màu cú pháp hoàn chỉnh. Khi tùy biến docs UI, ưu tiên công cụ tin cậy và review mã/script được nhúng.


## 9. Chuyển từ JavaDoc truyền thống sang Markdown có kiểm soát

**Không có yêu cầu bắt buộc phải chuyển mọi `/** ... */` thành `///`.** JEP 467 đã đặt mục tiêu rõ ràng là **không phá cách hiểu các comment cũ**, đồng thời không cam kết công cụ chuyển đổi tự động.

### 9.1. Phân loại comment trước khi sửa

| Loại comment | Nên giữ hay chuyển? | Lý do |
| --- | --- | --- |
| Method docs ít dòng, nhiều `{@link}` hợp lệ | Có thể **giữ nguyên** | Đã hoạt động tốt, không có lợi ích lớn khi thay |
| Docs mới viết, nhiều list và code samples | Ưu tiên **`///` Markdown** | Dễ đọc source |
| Javadoc cũ chứa bảng HTML phức tạp, caption, `scope`, `headers` | Giữ HTML hoặc refactor riêng | Tránh làm mất accessibility khi chuyển sang pipe table |
| Docs của API public được kiểm thử snapshots | Chuyển **từng nhóm nhỏ**, có snapshot comparison | Bảo vệ nội dung HTML và links |
| Comment chứa `<p>`, `<pre>`, `{@code}` ở nhiều chỗ | Có thể chuyển nếu output tương đương | Giảm cú pháp, nhưng cần kiểm tra escaping |
| Source phải được biên dịch **và tạo docs** bởi JDK 17/21 | **Cần kiểm tra pipeline trước** | Javadoc cũ hơn 23 không hỗ trợ `///` là tài liệu |
| Custom doclet/plugin/AST parser | Nâng parser/tooling trước khi di trú | Markdown comments còn được biểu diễn trong Compiler Tree API |
| Comment chỉ là ghi chú maintainer, không phải API contract | Giữ `//` hoặc `/* */` | Không nên xuất nội bộ ra public docs |

### 9.2. Ánh xạ cú pháp phổ biến

| JavaDoc truyền thống | Markdown `///` | Ghi chú |
| --- | --- | --- |
| `<p>` | Dòng trống `///` giữa đoạn | Đừng chèn dòng trống vật lý |
| `<b>đậm</b>` | `**đậm**` | CommonMark |
| `<em>nhấn mạnh</em>` | `*nhấn mạnh*` | CommonMark |
| `{@code value}` | ``value`` | Khi chỉ cần inline code |
| `<pre>{@code ... }</pre>` | Fenced code `~~~java` | Phải giữ escape/indent đúng |
| `{@link java.util.List}` | `[java.util.List]` | Java element link |
| `{@linkplain List mô tả}` | `[mô tả][List]` | Link có nhãn hiển thị riêng |
| `<ul><li>...` | `- ...` | Dễ đọc trong source |
| `<table>...` | GFM pipe table **khi đơn giản** | Giữ HTML nếu cần caption/accessibility |
| `@param` / `@return` | **Giữ JavaDoc tags** | Không biến chúng thành Markdown list labels |

### 9.3. Các bước di trú có thể review

1. Chọn **một package hoặc API mới**, không đổi cả codebase.
2. Dùng **JDK 23+** cho JavaDoc; với production hiện nay, ưu tiên JDK được bảo trì như **25 LTS**.
3. Lưu **HTML cũ**/screenshots hoặc link map để so sánh.
4. Chuyển đoạn văn, danh sách, code fence; giữ các **JavaDoc tags** đúng ngữ cảnh.
5. Đổi những liên kết type/method phù hợp sang **`[JavaElement]`**, không sửa bừa URL ngoài.
6. Chạy **`javadoc -Xdoclint:all -Werror`** (hoặc policy dự án đã phê duyệt).
7. Xem HTML render: headings, code, bảng, package navigation, links, Unicode.
8. Chỉ merge khi nội dung API contract không biến mất; sửa custom doclet/IDE/build plugin nếu cần.

**Cảnh báo thường gặp:** Khi chuyển `<pre>` hoặc code span, những chuỗi như `{@link ...}` trong code có thể trở thành **literal text** thay vì tag có hiệu lực. Đây có thể là đúng với code sample, nhưng phải xác nhận link thực sự mong muốn nằm ngoài literal block.

## 10. Xây CI cho tài liệu: kiểm tra máy và kiểm tra bằng mắt

Một pipeline đáng tin cậy cần **source compile, docs generation, link checking và accessibility review**; Markdown là cú pháp dễ viết nhưng không loại bỏ các lỗi tài liệu.

### 10.1. Các lệnh cơ bản

Với source sample ở mục 7, trên JDK 23+:

```sh
# Xác minh toolchain thực dùng, đặc biệt khi máy cài nhiều JDK.
java --version
javac --version
javadoc --version

# Kiểm tra dangling doc comments ở compiler khi cần.
javac --release 23 -Xlint:dangling-doc-comments \
    -encoding UTF-8 -d out \
    src/com/example/docs/Labels.java \
    src/com/example/docs/package-info.java

# Tạo HTML và bật các nhóm DocLint.
javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d build/docs -sourcepath src com.example.docs
```

**Không dùng `--disable-line-doc-comments`** nếu muốn các dòng `///` được hiểu như Markdown documentation comments. Tùy chọn này xuất hiện trong `javac`/`javadoc` phiên bản hiện đại để **vô hiệu hóa** cơ chế line documentation comments; nó không phải cờ cần bật tính năng mới.

### 10.2. DocLint kiểm tra những gì?

| Nhóm | Loại rủi ro |
| --- | --- |
| **`syntax`** | Cú pháp documentation/tag có vấn đề |
| **`reference`** | Tham chiếu symbol/tag không resolve đúng |
| **`missing`** | Thiếu docs hoặc tag cho API cần được mô tả |
| **`html`** | Cấu trúc HTML lỗi, lồng thẻ không hợp lệ |
| **`accessibility`** | Một số vấn đề accessibility phổ biến, như hình thiếu text mô tả hoặc bảng không phù hợp |

`-Xdoclint:all` yêu cầu kiểm tra mọi nhóm tương ứng; `-Werror` coi warning là lỗi ở bước dựng docs. Với các thư viện lớn, có thể dùng `-Xdoclint:reference,syntax,html,accessibility` trong giai đoạn đầu để không bị vướng toàn bộ nợ `missing`, sau đó mở rộng khi đủ nguồn lực. Đây là **lựa chọn chính sách nhóm**, không phải giới hạn của JavaDoc Markdown.

### 10.3. Giới hạn rất quan trọng: Markdown sai có thể **không báo lỗi**

Oracle mô tả: ngoài các trường hợp sử dụng JavaDoc tags, nhiều chuỗi được người viết cho là Markdown sai vẫn được CommonMark coi là nội dung hợp lệ và hiển thị **như văn bản nguyên dạng**.

Ví dụ:

~~~~java
/// ## Tiêu đề
///
/// ```java
/// System.out.println("Ví dụ nhưng quên đóng fence");
public class MissingFence {
}
~~~~

Không thể chỉ kỳ vọng `javadoc` trả non-zero exit code. Cần xem HTML tạo ra để phát hiện cả những lỗi **ngữ nghĩa và bố cục**: thiếu khối mã, bảng bị bung, link sai, heading cấp bất thường.

**Chính sách CI nên có hai lớp:**

- **Tự động:** compile + Javadoc DocLint, broken internal links, HTML checker, unit/snippet tests.
- **Rà nội dung:** preview HTML sau mỗi thay đổi lớn; kiểm tra tóm tắt, code samples, accessibility, các link quan trọng.

### 10.4. Tạo docs tái lập và kiểm thử khác biệt

- Pin **JDK vendor/patch và phiên bản plugin** tạo docs.
- Giữ `-encoding UTF-8` và `-charset UTF-8` nhất quán.
- Khi cần reproducibility, dùng những tùy chọn JavaDoc được JDK hỗ trợ để quản lý timestamp (ví dụ `-notimestamp` hoặc `--date` theo phiên bản), không tự copy HTML đã sinh bằng bản JDK cũ mà không rebuild.
- So diff các thành phần nội dung có ý nghĩa, tránh coi thay đổi cosmetic/stylesheet là lỗi API contract.
- Kiểm tra links ngoài bằng công cụ chuyên dụng khi cần, vì DocLint **không phải một web crawler kiểm chứng mọi URL Internet**.
- Không phát hành build logs có đường dẫn/private API descriptions nhạy cảm nếu docs chưa công khai.

### 10.5. Rủi ro bảo mật của HTML và scripts trong docs

Markdown cho phép **một mức độ HTML trực tiếp**, và JavaDoc có thể được tùy biến bằng CSS/JavaScript. Điều này **không biến tất cả đầu vào thành an toàn** nếu lấy comment từ nguồn không tin cậy. Đối với hệ thống public docs, tránh nhúng script không kiểm soát và cần có review về HTML, content sanitization, link targets và trình xem docs.

Javadoc source là một dạng **đầu vào xây dựng website**. Nếu xây docs từ các contribution không được duyệt, cần coi đó là một phần của supply-chain review, không chỉ là mã không ảnh hưởng runtime.

## 11. Tính tương thích từ Java 23 đến JDK hiện hành

JEP 467 được đưa vào **JDK 23 như tính năng chính thức**, nên sử dụng trên JDK 24/25/27 không có bước chuyển preview → final. Tuy nhiên **toolchain support, minimum runtime và compiler release target** là ba vấn đề khác nhau.

| Tình huống | Hướng xử lý đúng |
| --- | --- |
| Source Java chạy trên JDK 23, dùng `///` | Dùng `javadoc` 23+, không cần preview |
| Codebase minimum runtime Java 21 | Có thể giữ API/language target phù hợp 21; tài liệu `///` chỉ có bảo đảm khi dựng bằng Javadoc 23+ |
| Build bằng JDK 25 LTS | Dùng `javac`/`javadoc` của JDK 25; không bật preview chỉ cho docs |
| Build docs bằng JDK 27 | JavaDoc Markdown tiếp tục được hỗ trợ; kiểm tra custom docs tooling |
| Nhà phát triển chạy IDE/extension cũ | Nâng hỗ trợ syntax/highlighting/parser, kiểm tra actual generated docs |
| Một mô-đun dùng preview primitive patterns/Structured Concurrency | Đó là dependency khác; JavaDoc Markdown **không làm code preview thành final** |
| Dự án có custom doclet hoặc Compiler Tree API plugin | Cần xử lý Markdown doc comment nodes đúng, test compatibility |
| Tài liệu trước đây dùng traditional comments | Có thể giữ nguyên; không có removal deadline chỉ vì JEP 467 ra đời |

### 11.1. Phân biệt version của tài liệu và version của class file

Ví dụ trên JDK 25:

```sh
# Java API chỉ sử dụng những tính năng phù hợp Java 21.
javac --release 21 -d out src/com/example/docs/Labels.java

# Dùng Javadoc 25 để render docs Markdown.
javadoc -sourcepath src -d build/docs com.example.docs
```

Nếu mã Java trong ví dụ chỉ dùng APIs sẵn có ở Java 21, **bytecode target có thể là 21** dù documentation comments được Javadoc mới xử lý. Tuy nhiên **đừng dựa vào giả định để bỏ test JVM 21**: các dependencies và cách đóng gói cũng phải tương thích.

### 11.2. Không có preview minor class-file version chỉ vì `///`

Mã Java dùng `///` mà **không dùng preview APIs/features** có thể biên dịch thành class files bình thường với `minor version 0` theo release target. **`///` không làm class file 67.65535**. Ngược lại, code sử dụng preview language/API của JDK 23 có thể tạo preview class file và chịu giới hạn riêng của release ấy.

### 11.3. Khi nào không nên chuyển sang `///` ngay?

- Đội ngũ phải hỗ trợ **cả quá trình tạo tài liệu bằng JDK dưới 23**.
- Custom doclet hoặc plugin kiểm tra AST **chưa xử lý Markdown doc comments**.
- Docs hiện tại phụ thuộc HTML phức tạp mà Markdown table làm mất semantics.
- Migration không có regression tests cho generated HTML.
- Việc chuyển format không tạo lợi ích thực so với giữ `/** ... */` đang tốt.

**Khuyến nghị:** khi bắt đầu một API mới trên JDK được hỗ trợ, chọn định dạng dễ bảo trì; với code cũ, quyết định dựa trên **lợi ích, công cụ và bằng chứng**, không phải xu hướng.

## 12. Bảng lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng giải quyết |
| --- | --- | --- |
| Javadoc không thấy mô tả `///` | Dùng Javadoc trước 23 hoặc `--disable-line-doc-comments` | Chạy `javadoc --version`, bỏ flag disable |
| Chỉ có **phần cuối** mô tả hiện ra | Có **dòng vật lý trống** cắt chuỗi `///` | Dùng `///` trống thay dòng trống thực |
| Comment xuất hiện trên khai báo không mong muốn | Đặt comment sai vị trí so với annotation/declaration | Dời ngay trước toàn bộ khai báo |
| JavaDoc bỏ một trong hai comment gần nhau | Có nhiều documentation comments trước một declaration | Chỉ dùng **một** comment đầy đủ |
| Text `**đậm**` xuất hiện nguyên | Sai context Markdown, code block hoặc HTML block | Rà CommonMark parsing/indentation |
| Fence không thành code block | Thiếu fence đóng hoặc thụt lề không đúng | Thêm fence và xem rendered HTML |
| `@param` không hiện là tag | Đặt trong code span/fenced block | Đưa tag ra ngoài vùng literal |
| Đoạn văn thêm sau `@return` không nằm ở main description | Main description đã kết thúc ở block tag đầu | Đưa mô tả trước block tags hoặc vào tag |
| Link `[List]` không dẫn tới API | Không có import/không resolve symbol | Dùng `[java.util.List]` hoặc thêm import |
| Link method overloaded sai | Thiếu signature hoặc escape dấu ngoặc array | Viết link đầy đủ và kiểm tra HTML |
| Bảng được render nhưng thiếu caption | GFM table đơn giản không có caption | Giữ HTML table semantic nếu cần |
| `{@snippet}` hiện thành literal | Nằm trong code span/fence Markdown | Đặt inline JavaDoc tag ở ngoài code block |
| `doc-files/*.md` hiện như file text thuần | Sai vị trí file hoặc toolchain cũ | Đặt dưới source package `doc-files`, dùng Javadoc 23+ |
| YAML front matter hiện thành text | JavaDoc không hỗ trợ metadata kiểu Pandoc | Bỏ front matter, dùng heading/docs options |
| `javadoc` sinh HTML nhưng có broken URL | DocLint không rà mọi external links | Thêm link checker/CI HTML review |
| `-Werror` làm docs build fail | Có DocLint warning trong docs khác | Sửa docs thiếu hoặc điều chỉnh phạm vi checks có kiểm soát |
| Source dùng `///` trên JVM 21 compile được nhưng docs cũ mất | `javac` compile và `javadoc` render là hai công cụ khác | Pin Javadoc 23+ cho docs, test compiler/runtime riêng |
| Dùng `--enable-preview` nhưng docs vẫn lỗi | Preview không liên quan tới JEP 467 | Xem syntax/docs pipeline thay vì bật flags |
| Custom doclet hỏng sau nâng JDK | Parser/AST API chưa hỗ trợ line comments mới | Nâng custom doclet, viết tests cho từng comment form |

**Không tắt toàn bộ DocLint để che một link lỗi.** Hãy phân biệt vấn đề Markdown parsing, JavaDoc reference resolution, Java source compilation và HTML accessibility; mỗi loại có công cụ kiểm tra tương ứng.


## 13. Ma trận kiểm thử bài thực hành

| Test ID | Nội dung | Bằng chứng PASS | Vì sao cần? |
| --- | --- | --- | --- |
| **DOC-01** | Xác nhận JDK/Javadoc ≥ 23 | In đúng `javadoc --version` | Tránh hiểu nhầm `///` bị JavaDoc cũ bỏ qua |
| **DOC-02** | `///` gắn ngay trước class | Class page có summary | Xác định comment đúng declaration |
| **DOC-03** | Dòng trống bằng `///` | Đủ mọi đoạn văn trong HTML | Chống cắt comment |
| **DOC-04** | Markdown list / bold / inline code | Render thành HTML đúng ngữ nghĩa | Không chỉ kiểm tra tool exit code |
| **DOC-05** | Fenced code có info string | Code block hiển thị, giữ whitespace | Tránh code xuất hiện thành text |
| **DOC-06** | Java type link `[List]` | Link dẫn đúng `java.util.List` | JavaDoc symbol resolution |
| **DOC-07** | Method link `[String#strip()]` | Link đúng method | Không chỉ là đoạn text có dấu [] |
| **DOC-08** | Tham chiếu array method | `char\[\]` escape, link resolve | Tránh Markdown parser xung đột |
| **DOC-09** | `@param` / `@return` / `@throws` | Method docs có ba mục đúng nội dung | API contract rõ |
| **DOC-10** | `{@inheritDoc}` ở override | Docs kế thừa từ interface | Không yêu cầu hai bên cùng comment format |
| **DOC-11** | `package-info.java` | `package-summary.html` có giới thiệu | Tài liệu package đúng chuẩn |
| **DOC-12** | `doc-files/usage.md` | Trang tài liệu phụ xuất hiện | Tài liệu mở rộng |
| **DOC-13** | DocLint reference/syntax | Không có lỗi/warning chưa xử lý | Bảo vệ liên kết và tag |
| **DOC-14** | `-Werror` theo policy | CI thất bại khi có warning | Không đẩy lỗi âm thầm |
| **DOC-15** | Check HTML visual | Heading/list/code/table đúng | Bắt các lỗi CommonMark không báo exception |
| **DOC-16** | Build code với `--release 21` nếu cần | Class target/runtime tests đạt | Tách tài liệu khỏi compatibility Java language |
| **DOC-17** | Dự án có custom doclet | Render đúng cả `///` và `/**...*/` | Đảm bảo tooling không bỏ qua dạng mới |
| **DOC-18** | CI trên JDK được bảo trì | Reproducible docs build và links | Bảo đảm kiến thức còn dùng được sau nâng JDK |

**Không đánh dấu PASS chỉ vì tạo ra thư mục HTML.** Phải có **kiểm tra nội dung**, nhất là link Java element và code examples. DocLint là công cụ hỗ trợ, không chứng nhận toàn bộ HTML hoặc chất lượng diễn giải.

### Bài tập tự luyện

**Bài A — Đổi cú pháp có kiểm soát.** Viết một method `sum` bằng `/**...*/` chứa `@param`, `@return`, code sample. Chuyển sang `///`. So HTML trước/sau. **Kỳ vọng:** nội dung hợp đồng không mất, code block dễ đọc.

**Bài B — Dòng trống.** Chèn dòng trắng vật lý giữa hai nhóm `///`; dựng docs rồi sửa thành dòng `///` trống. **Kỳ vọng:** chỉ phiên bản liền kề chứa đủ hai đoạn mô tả.

**Bài C — Java references.** Trong docs của `Labels`, viết `[List]`, `[String#strip()]` và `[String#copyValueOf(char\[\])]`. **Kỳ vọng:** link type/method đúng, không in raw syntax.

**Bài D — Code samples.** So fenced code với `{@snippet}`, thử một ví dụ API thực sự và xác nhận code compile thông qua test riêng. **Kỳ vọng:** docs hiển thị đúng, unit test xác nhận behavior.

**Bài E — Documentation for packages.** Tạo `package-info.java` và `doc-files/usage.md`, dựng API docs. **Kỳ vọng:** package page và tài liệu phụ được liên kết, không cần YAML frontmatter.

**Bài F — Negative link test.** Đổi `[String#strip()]` thành một method không tồn tại; bật DocLint. **Kỳ vọng:** có diagnostic hoặc link lỗi được nhận diện qua kiểm tra docs; không release artifact chưa được sửa.

**Bài G — Backward support.** Biên dịch source bằng JDK mới với `--release 21`, tạo docs bằng `javadoc` 25, chạy unit tests trên JVM 21. **Kỳ vọng:** runtime target 21 không đồng nghĩa “phải dùng Javadoc 21 để render `///`”.

## 14. Câu hỏi ôn tập và đáp án

**Câu 1 — Từ phiên bản nào có Markdown documentation comments chính thức?**

**JDK 23**, theo **JEP 467**. Đây là tính năng **standard doclet**, không phải preview. Các bản JDK mới hơn tiếp tục hỗ trợ.

**Câu 2 — Vì sao `///` khác `//`?**

`//` là comment thông thường; chuỗi dòng `///` liên tiếp ngay trước khai báo là **documentation comment Markdown** được JavaDoc nhận diện.

**Câu 3 — Làm sao viết một đoạn mới mà không làm JavaDoc mất comment?**

Chèn **dòng `///` trống**, không chèn một **dòng vật lý trống** giữa chuỗi.

**Câu 4 — JavaDoc Markdown có xóa bỏ `/** ... */` không?**

Không. **Cả hai vẫn được hỗ trợ** và có thể cùng xuất hiện trong một source file ở những khai báo khác nhau. Không có thời hạn bắt buộc chuyển đổi.

**Câu 5 — `[List]` khác `[List](https://...)` như thế nào?**

`[List]` là **JavaDoc element reference** được resolve theo symbol context; `[List](https://...)` là Markdown URL link với destination xác định.

**Câu 6 — Có dùng `@param` và `{@inheritDoc}` trong `///` được không?**

Có. JavaDoc block/inline tags vẫn hoạt động **ngoài vùng literal** của code span/fenced code. `{@inheritDoc}` cũng hoạt động giữa comment truyền thống và Markdown ở method override phù hợp.

**Câu 7 — Khi nào nên dùng HTML table thay vì GFM pipe table?**

Khi cần caption, header associations, layout/semantics/accessibility đặc biệt mà pipe table đơn giản không biểu diễn đầy đủ.

**Câu 8 — Tại sao build `javadoc` thành công vẫn có thể có lỗi Markdown?**

Vì nhiều chuỗi không đúng ý tác giả vẫn được CommonMark coi là văn bản hợp lệ. Một code fence không được đóng có thể chỉ làm bố cục HTML sai mà không có JavaDoc tag error.

**Câu 9 — Có cần `--enable-preview` hoặc một incubator module cho JEP 467 không?**

Không. Đây là JavaDoc tooling chuẩn từ JDK 23. Các flag preview/incubator chỉ có ý nghĩa nếu **source thực sự** dùng feature khác tương ứng.

**Câu 10 — Minimum runtime 21 có đồng nghĩa phải tạo docs bằng Javadoc 21?**

Không. Có thể chọn **compiler release target 21** và **Javadoc 23+** để dựng docs; nhưng cần kiểm thử công cụ, source, dependencies và runtime theo quy trình hỗ trợ.

## 15. Checklist áp dụng vào dự án

- [ ] Biết chính xác **JDK/Javadoc thực sự chạy**; từ JDK 23 trở lên.
- [ ] Không gọi JEP 467 là preview, không thêm `--enable-preview` chỉ vì `///`.
- [ ] Tất cả dòng documentation comment bắt đầu bằng `///` và **liền nhau**.
- [ ] Dòng trống trong comment vẫn có tiền tố `///`.
- [ ] Comment nằm ngay trước khai báo, trước annotations/modifiers.
- [ ] Không có hai JavaDoc comments gần nhau gây bỏ mất một phần mô tả.
- [ ] Mô tả đầu tiên đủ súc tích, phản ánh hợp đồng API.
- [ ] Heading Markdown bắt đầu hợp lý, có hierarchy rõ.
- [ ] Các code blocks có fence đóng và thụt lề được giữ.
- [ ] JavaDoc tags nằm **ngoài code spans/blocks** khi cần thực thi.
- [ ] `@param`, `@return`, `@throws` mô tả các điều kiện thật của method.
- [ ] Java element links tới class, field, methods đã được kiểm tra.
- [ ] Link đến array-parameter method có escaping đúng nếu dùng reference syntax.
- [ ] Các bảng phức tạp có kiểm tra accessibility; không ép mọi bảng sang GFM.
- [ ] `{@snippet}` và external snippets được test cùng source khi có thể.
- [ ] `package-info.java` và `doc-files/*.md` nằm đúng vị trí source tree.
- [ ] Không dùng Pandoc YAML frontmatter để lưu JavaDoc metadata.
- [ ] Không dùng `--disable-line-doc-comments` trong docs build có `///`.
- [ ] CI có `-Xdoclint:all`/chính sách tương đương và xử lý warnings.
- [ ] HTML generated được xem lại: bố cục, navigation, anchors, links, Unicode.
- [ ] Kiểm tra external links bằng công cụ riêng nếu cần.
- [ ] Không dùng script/HTML không tin cậy trong docs site.
- [ ] Với codebase vẫn chạy Java 21, tách riêng **runtime compatibility** và **docs toolchain**.
- [ ] Custom doclets/IDE/build plugins đã hỗ trợ `///`.
- [ ] Production/docs pipeline chọn JDK/vendor **còn bản vá bảo mật**; không giữ JDK 23 non-LTS làm đích dài hạn.

## 16. Kết luận và định hướng sử dụng hiện nay

**JEP 467 đã làm Markdown documentation comments trở thành khả năng chính thức của JavaDoc ngay từ Java 23.** Cú pháp `///` giúp viết docs rõ ràng, gần với văn bản kỹ thuật hiện đại hơn, trong khi vẫn tương thích hệ thống JavaDoc tags và các liên kết đến Java declarations. Tính năng này **không phải preview** và **không thay thế bắt buộc** những JavaDoc truyền thống đang ổn định.

Cách sử dụng bền vững trên JDK hiện hành là:

- **Viết mới bằng `///`** khi nó làm source/docs dễ bảo trì hơn.
- **Giữ `/**...*/`** khi mã cũ đã tốt và có ràng buộc toolchain.
- **Dùng Java element references** để tránh hardcode URL.
- **Dựng docs bằng JDK 23+ đang được bảo trì**, bật DocLint và kiểm tra HTML thực tế.
- **Kiểm thử code examples** độc lập; Markdown dễ đọc không bảo đảm ví dụ đúng.
- **Nâng cấp docs tooling có kiểm soát**, không mang cờ preview/legacy không liên quan vào build.

Bài học này thuộc **module Java 23**, nhưng kiến thức vẫn còn áp dụng tới **JDK 25 LTS và JDK 27**. Khi cần xử lý một dự án cụ thể, luôn dùng **JavaDoc Guide, doc-comment specification và Javadoc command manual của đúng JDK/vendor đích**, bởi khả năng rendering/IDE/plugins có thể thay đổi theo từng bản phát hành.

## Nguồn tham khảo chính thức

- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — đề xuất chính thức, delivered trong JDK 23; cú pháp `///` và Compiler Tree API.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — danh sách tính năng release Java 23.
- [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — xác nhận đưa JavaDoc Markdown vào JDK 23.
- [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — line contiguity, links, tables, tags, code, headings, HTML và doc-files.
- [Oracle Java 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — xác nhận cú pháp và khả năng hỗ trợ trong JDK hiện hành.
- [Oracle Java 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — chi tiết parsing, reference tags, block tags và standalone docs.
- [Oracle Java 26 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html) — đối chiếu quy tắc doclet mới hơn.
- [Oracle Java 23 — javadoc Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — `-sourcepath`, `-encoding`, `-Xdoclint`, `-Werror`, `--disable-line-doc-comments`.
- [Oracle Java 23 — javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — compiler release target và dangling-doc-comments checks.
- [CommonMark Specification](https://spec.commonmark.org/) — nguyên tắc parse Markdown, code fences, links và block contexts.
- [GitHub Flavored Markdown — Tables Extension](https://github.github.com/gfm/#tables-extension-) — pipe tables (Javadoc hỗ trợ dạng đơn giản).
- [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html) — dùng tính năng trên JDK 25 LTS.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn distribution/JDK còn nhận cập nhật bảo mật.
