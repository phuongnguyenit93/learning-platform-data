# Tiêu đề, đoạn văn, danh sách và bảng đơn giản trong Javadoc Markdown

## 1. Tại sao cần học Javadoc Markdown trên Java hiện đại?

**Javadoc Markdown** giúp viết chú thích tài liệu API ngay cạnh mã Java bằng cú pháp Markdown dễ đọc: `#` cho tiêu đề, dòng trống cho đoạn văn, `-` hoặc `1.` cho danh sách và `|` cho bảng. **JEP 467 — Markdown Documentation Comments** được đưa vào **Java 23 như tính năng chuẩn**, không phải preview. Khả năng này tiếp tục có giá trị khi viết thư viện, SDK và tài liệu API trên các JDK mới.

Bài thuộc chương **Javadoc Markdown** của học phần **`JAVA_VERSION_JAVA23`**. Học phần khảo sát những cải tiến quanh Java 23 còn hữu ích với Java hiện đại, đặc biệt công cụ và tài liệu. Vì vậy bài tập trung vào **cú pháp đã ổn định**, không lấy cách xử lý Markdown của các công cụ legacy hoặc một extension không chuẩn làm giả định mặc định.

Sau bài học, bạn có thể:

1. Phân biệt `///` documentation comments với `//` và `/** ... */`.
2. Viết **tiêu đề ATX** (`#`, `##`) và **setext** (`===`, `---`), hiểu quy tắc cấp tiêu đề trong trang Javadoc được sinh.
3. Tạo **đoạn văn riêng**, dòng xuống trong cùng đoạn, nhấn mạnh và mã nội tuyến mà không ngắt nhầm comment.
4. Tạo danh sách **không thứ tự**, **có thứ tự**, **lồng nhau**, biết khi nào dùng danh sách thay vì bảng.
5. Viết **GFM pipe table đơn giản**; hiểu những giới hạn về caption và accessibility.
6. Kết hợp Markdown với JavaDoc tags như `@param`, `@return`, `@since` và liên kết Java API.
7. Sinh HTML bằng `javadoc`, tự kiểm tra kết quả và nhận diện lỗi phổ biến.
8. Dùng kiến thức trên JDK hiện hành **không bật preview** và không nhầm Javadoc Markdown với file Markdown thông thường.

### 1.1. Mốc phiên bản: tính năng đã chuẩn

| Công nghệ | Java 23 | Java 24–27 | Cách áp dụng nên dùng |
| --- | --- | --- | --- |
| **Markdown documentation comments `///`** | **Chuẩn hóa trong JEP 467** | Tiếp tục được hỗ trợ | Sử dụng trực tiếp trong Java source |
| **CommonMark headings, paragraphs, lists** | Được standard doclet hỗ trợ | Tiếp tục có giá trị | Dùng cú pháp Markdown thông dụng, xem output thật |
| **Bảng GFM pipe đơn giản** | Được hỗ trợ | Tiếp tục được hỗ trợ | Dùng cho bảng nhỏ, không có caption/phức tạp |
| **`@param`, `@return`, `{@link}`** | Hoạt động trong Markdown docs | Vẫn được hỗ trợ | Giữ hợp đồng API rõ ràng |
| **HTML table có caption/scope** | Vẫn có thể nhúng khi cần | Vẫn là lựa chọn phù hợp | Dùng khi bảng cần accessibility nâng cao |

**Không cần** `--enable-preview`, `--source 23` hay `--add-modules` chỉ để dùng `///` Javadoc Markdown trên **JDK 23 trở lên**. Dù một chương trình khác có preview feature, đó là quyết định **riêng** của chương trình ấy.

> **Nguyên tắc lâu dài:** chú thích API là một phần của hợp đồng dùng thư viện. Hãy ưu tiên nội dung đúng, tiêu đề dễ điều hướng, đoạn văn ngắn, danh sách rõ ràng và bảng có cấu trúc phù hợp. Markdown giúp viết dễ hơn nhưng **không tự chứng minh tài liệu đầy đủ, dễ truy cập hoặc chính xác**.

## 2. Cấu trúc cơ bản của `///` documentation comments

### 2.1. Ba cách viết comment không tương đương

```java
/// Describes the class with **Markdown** Javadoc.
public class CommentStyles {
    // Chú thích nguồn Java thông thường, không tạo API docs.
    private final int first = 1;

    /** Traditional Javadoc: a simple method description. */
    public int traditional() {
        return first;
    }

    /// Markdown Javadoc: a method using `code` and **emphasis**.
    public int modern() {
        return first;
    }
}
```

Trong `/** ... */`, các dấu `#`, `-`, `|` **không tự chuyển thành Markdown theo quy tắc của `///`**. Ngược lại, từng dòng thuộc Markdown documentation comment phải bắt đầu bằng **`///`** và các dòng phải **liền nhau**.

### 2.2. Dòng `///` trống khác dòng trống thật

Đúng:

```java
/// Returns a greeting to a user.
///
/// This second paragraph describes how the user name is rendered.
///
/// - Works without any network call.
/// - Does not modify input data.
public final class GreetingGuide { }
```

**Dòng `///` ở giữa** biểu diễn **dòng trống bên trong cùng một documentation comment**. Nó giúp Javadoc/Markdown nhận ra ranh giới giữa hai đoạn và trước danh sách.

Sai:

```java
/// This first part may become a dangling documentation comment.

/// This second part is the one adjacent to the declaration.
class BrokenBlankLine { }
```

Vì có một **dòng hoàn toàn trống không bắt đầu bằng `///`**, hai nhóm `///` bị tách rời; thường **chỉ nhóm gần declaration** được dùng để tạo docs, phần trước bị bỏ qua. Không coi việc mã Java vẫn biên dịch là bằng chứng đã giữ đủ Javadoc.

### 2.3. Doc comment phải đứng đúng vị trí

```java
/// Describes the API element immediately below.
public class LocatedComment {
    /// Returns a constant.
    public int answer() {
        return 42;
    }
}
```

Documentation comments gắn với **declaration** kế tiếp như module, package, type, method, constructor hoặc field; không đặt tùy ý giữa các statements rồi kỳ vọng `javadoc` tạo docs. Mỗi declaration chỉ có **một** documentation comment được nhận diện; nếu có nhiều comment đứng trước declaration thì chỉ comment hợp lệ gần declaration nhất được dùng.

### 2.4. CommonMark + mở rộng riêng của JavaDoc

Standard doclet dùng **CommonMark** cho nội dung Markdown, bổ sung:

- JavaDoc **inline tags**, ví dụ `{@code value}`, `{@link java.util.List}`.
- JavaDoc **block tags**, ví dụ `@param`, `@return`, `@throws`.
- Liên kết nhận biết Java API, ví dụ `[String]` hoặc `[java.util.List]`.
- **Bảng đơn giản theo cú pháp GitHub Flavored Markdown** (GFM), dù không có nghĩa **mọi extension GFM** đều được hỗ trợ như trong GitHub README.

Do đó, bài này dùng **CommonMark cho phần lớn nội dung** và **GFM pipe tables** riêng cho bảng. Không tự thêm các extension chỉ có trong một trình render Markdown khác rồi kỳ vọng standard doclet Java hiểu giống hệt.

## 3. Tiêu đề: điều hướng thay vì trang trí

### 3.1. Tiêu đề ATX: từ `#` đến `######`

Trong Markdown Javadoc, cú pháp sau tạo heading:

```java
/// Provides utility operations for formatted reports.
///
/// # Overview
/// General behavior and terminology appear here.
///
/// ## Inputs
/// Description of accepted inputs.
///
/// ## Outputs
/// Description of generated values.
///
/// ### Exceptional cases
/// Description of unusual conditions.
public final class ReportGuide { }
```

**Cách đọc:**

| Markdown trong `///` | Ý nghĩa logic | Quy tắc sử dụng |
| --- | --- | --- |
| `# Overview` | Heading **cấp 1** trong comment Markdown | Cấp đầu tiên của nội dung comment |
| `## Inputs` | Heading **cấp 2** | Mục con của cấp 1 |
| `### Details` | Heading **cấp 3** | Mục chi tiết dưới cấp 2 |
| `#### Examples` | Heading cấp 4 | Chỉ dùng khi nội dung đủ sâu |
| `###### Notes` | Heading cấp 6 | Thường nên tránh tài liệu quá lồng |

Trong **Markdown documentation comments**, heading nên **bắt đầu ở cấp 1** và tăng cấp theo cấu trúc nội dung comment. Khi sinh HTML, **standard doclet điều chỉnh mức heading** sao cho phù hợp với vị trí comment (class, method, package...) trong trang API; **đừng tự bắt đầu ở `##` hoặc `####` chỉ vì nghĩ Javadoc trang lớn đã có `h1`**. Đây là khác biệt quan trọng so với việc tự viết raw HTML headings.

Ví dụ mã `/// # Overview` trong một comment cho class không nhất thiết xuất ra `<h1>`: doclet tự ánh xạ sang cấp heading phù hợp trong trang class.

### 3.2. Khoảng trắng sau dấu `#`

```java
/// # Valid heading
/// ## Also valid
///
/// #InvalidAsHeading
/// This line is plain text, not an ATX heading.
class HeadingSyntax { }
```

Muốn tạo heading bằng `#`, **phải có khoảng trắng thích hợp sau dấu `#`**. Không nhầm `#tag` trong một đoạn văn với heading.

### 3.3. Tiêu đề setext

CommonMark còn cho phép đặt dấu bằng hoặc dấu gạch dưới dòng chữ:

```java
/// Operational notes
/// =================
///
/// Constraints
/// -----------
///
/// This section describes the constraints.
class SetextGuide { }
```

`===` tạo heading tương đương cấp 1, còn `---` dưới một dòng văn bản tạo heading tương đương cấp 2. **Đây không phải ký hiệu chia ngang đơn thuần** trong trường hợp line preceding đủ điều kiện làm heading. Khi review, hãy kiểm tra người viết có vô tình biến một đoạn text thành heading hay không.

### 3.4. Heading nên đặt sau câu tóm tắt đầu tiên

```java
/// Formats a report summary for display.
///
/// # Usage
/// Call the formatter after validating the input.
public final class DocumentedFormatter { }
```

Javadoc dùng **summary sentence** đầu comment để tạo các trang tổng quan và danh sách API. Vì thế nên bắt đầu bằng **một câu mô tả ngắn, đủ nghĩa**, sau đó mới tới heading. Không mở comment bằng một heading đẹp mắt nhưng làm thiếu/nhầm câu tóm tắt API.

### 3.5. Tránh cấu trúc heading lộn xộn

Không nên:

```java
/// Describes a complicated operation.
///
/// # Configuration
/// #### Timeout
/// # Logging
/// #### Exceptions
public final class JumpingLevels { }
```

Nhảy từ cấp 1 lên cấp 4 khiến outline khó hiểu. Với tài liệu API thông thường, **một hoặc hai cấp heading là đủ**. Nếu một method cần quá nhiều mục, hãy cân nhắc đưa hướng dẫn dài sang `doc-files/*.md` và giữ Javadoc method tập trung vào hợp đồng.

## 4. Đoạn văn: tách ý và giữ comment liên tục

### 4.1. Dòng vật lý khác đoạn văn

```java
/// A short summary of the operation.
/// This second source line still belongs to the same paragraph.
///
/// This is a new paragraph after the blank documentation line.
/// It adds an operational detail.
class ParagraphGuide { }
```

Trong **CommonMark**, hai dòng nội dung liền nhau **thường thuộc cùng một paragraph**; trình render có thể chuyển line break nguồn thành **khoảng trắng**. Muốn có **đoạn văn mới**, thêm một dòng **`///` trống**. Không thêm thẻ `<p>` cho mọi paragraph nếu Markdown đã biểu diễn được ý đó.

**Viết đúng nghĩa** quan trọng hơn việc xuống dòng đẹp trong editor. Một câu dài có thể được wrap nhiều dòng trong source mà vẫn là một paragraph HTML.

### 4.2. Ví dụ viết hai đoạn về contract

```java
/// Normalizes a display label for a UI component.
///
/// The input is trimmed and converted to uppercase using
/// a locale-independent rule.
///
/// The method does not perform input authorization.
/// Callers must validate whether a label may be displayed.
public final class LabelGuide { }
```

Phân đoạn như vậy giúp tách **hành vi bình thường** với **giới hạn của API**; thay vì nhét mọi chi tiết vào câu mở đầu dài hoặc dùng nhiều `<p>` không cần thiết.

### 4.3. Nhấn mạnh và mã nội tuyến

```java
/// This operation is **deterministic** for the same input.
///
/// Treat an empty string as _valid input_.
/// The literal `null` is **not** a supported value.
///
/// Callers may use `String.isBlank()` before invoking the operation.
class InlineGuide { }
```

Trong đoạn trên, `**bold**` dùng để nhấn mạnh quy tắc quan trọng, `_italic_` dùng cho thuật ngữ và dấu backtick đơn để biểu diễn **literal code**.

Ở code sample thực tế, backtick trong `///` là ký tự Markdown, **không phải** syntax của ngôn ngữ Java. Khi copy đoạn code ra file Java, bảo đảm các backticks chỉ nằm **trong doc comments**, không ở code executable.

### 4.4. Cách biểu diễn line break đặc biệt

Nếu thật sự cần line break trong **cùng một paragraph**, CommonMark có **hard line break** bằng hai khoảng trắng cuối dòng hoặc dấu gạch chéo ngược cuối dòng. Tuy nhiên trailing spaces dễ bị editor/formatter xóa nên **đừng phụ thuộc vào chúng để dàn trang API**.

Ưu tiên **hai đoạn văn riêng** hoặc **danh sách** nếu các ý cần tách. Chỉ dùng HTML `<br>` khi thật cần kiểm soát line break, và nhớ HTML được render trong tài liệu cần an toàn/dễ truy cập.

## 5. Danh sách: khi nào dùng bullet và khi nào dùng số?

### 5.1. Danh sách không thứ tự

```java
/// The formatter supports:
///
/// - Plain text input.
/// - Unicode characters.
/// - Empty strings.
public final class SupportedInputGuide { }
```

Các dấu `-`, `*`, hoặc `+` đều là markers danh sách không thứ tự trong CommonMark, nhưng nên **thống nhất một kiểu** trong project để dễ review.

**Trường hợp phù hợp:** liệt kê capabilities, điều kiện độc lập, hạn chế, lựa chọn tương đương hoặc nhóm tham số không cần trình tự thực thi.

### 5.2. Danh sách có thứ tự

```java
/// To create a normalized label:
///
/// 1. Validate the input.
/// 2. Remove leading and trailing spaces.
/// 3. Convert the label to uppercase.
/// 4. Display the result.
public final class WorkflowGuide { }
```

Dùng **`1.`, `2.`, `3.`** nếu thứ tự thực hiện mang ý nghĩa. Danh sách có thứ tự giúp tránh hiểu các bước có thể hoán đổi tùy ý.

### 5.3. Danh sách lồng nhau

```java
/// The component has two operating modes:
///
/// - Development mode
///   - Writes a console log.
///   - Uses a local test configuration.
/// - Production mode
///   - Sends metrics to the approved endpoint.
///   - Avoids logging sensitive values.
public final class ModeGuide { }
```

**Thụt lề phải đủ** để các items cấp con thuộc đúng item cấp cha. Standard doclet loại bỏ phần thụt lề chung của toàn bộ `///` comment, nhưng vẫn giữ các thụt lề **tương đối**, nên indentation trong từng danh sách có ý nghĩa.

Tránh code formatter tự bỏ spaces hoặc thay indentation của riêng các dòng danh sách mà không preview output Javadoc. Nếu danh sách lồng quá ba cấp, cân nhắc tách thành các heading nhỏ.

### 5.4. Một item dài có nhiều dòng

```java
/// Validation rules:
///
/// - The input must be UTF-8 text.
///   Additional details about encoding remain in this list item.
/// - The result must not contain control characters.
///   Validation is performed before formatting.
class ListWrappingGuide { }
```

Dòng giải thích tiếp theo được **thụt vào** để cho thấy nó vẫn thuộc item trước. Không đặt một câu ở cột đầu một cách tình cờ làm parser hiểu thành paragraph ngoài danh sách.

### 5.5. Chọn danh sách hay bảng?

| Nội dung | Nên dùng | Vì sao |
| --- | --- | --- |
| Tập hợp các khả năng độc lập | Bullet list | Dễ đọc và không cần nhiều cột |
| Các bước người dùng cần thực hiện | Numbered list | Thứ tự thao tác rõ ràng |
| Một item có nhóm con | Nested list | Biểu diễn phân cấp |
| So sánh cùng thuộc tính của nhiều lựa chọn | Bảng đơn giản | Dễ quét theo dòng/cột |
| Dữ liệu cần caption, headers phức tạp hoặc cell spanning | HTML table được thiết kế accessible | GFM pipe table không biểu đạt đủ |

## 6. Bảng đơn giản trong Javadoc Markdown

### 6.1. JavaDoc hỗ trợ GFM pipe tables

**JavaDoc standard doclet từ Java 23** hỗ trợ **bảng đơn giản** theo cú pháp của **GitHub Flavored Markdown**. Trong `///` comment, mỗi dòng bảng vẫn cần `///`:

```java
/// Supported return codes:
///
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
/// | 1    | RETRY   |
/// | 2    | ERROR   |
public final class ReturnCodeGuide { }
```

**Ba thành phần bắt buộc của dạng bảng đơn giản:**

1. **Header row**: tên các cột, ngăn bởi `|`.
2. **Delimiter row**: tối thiểu các dấu `-` tương ứng từng cột, ngăn bởi `|`.
3. **Body rows**: giá trị từng cột, theo đúng thứ tự headers.

Trong **Markdown của bài học** (không còn `///` tiền tố), bảng trên tương đương:

| Code | Meaning |
| --- | --- |
| 0 | OK |
| 1 | RETRY |
| 2 | ERROR |

**Đừng nhầm `|` với Java bitwise OR**. Trong đoạn `///`, các ký tự này thuộc **chú thích tài liệu**, không phải biểu thức Java.

### 6.2. Căn trái, giữa và phải bằng dấu hai chấm

```java
/// A quick view of documented values:
///
/// | Option | Meaning | Timeout (ms) |
/// |:-------|:-------:|-------------:|
/// | fast   | Low     |           50 |
/// | safe   | High    |          500 |
public final class AlignmentGuide { }
```

Trong **GFM**, dấu `:` ở trái delimiter để căn trái; ở **cả hai đầu** để căn giữa; ở **phải** để căn phải. Căn lề là cách trình bày; không biến các ô thành một kiểu dữ liệu số hay thay đổi contract Java.

Với bảng nhỏ, nên ưu tiên readability: tên cột ngắn, hàng ít, không lặp văn bản dài và không cố nhồi nhiều dòng logic vào một cell.

### 6.3. Chứa ký tự `|` bên trong một ô

Một ký tự `|` chưa escape có thể bị parser hiểu là **vạch phân chia cột**:

```java
/// Common expressions:
///
/// | Expression    | Meaning |
/// |---------------|---------|
/// | `a \| b`     | logical OR example |
/// | `x + y`      | addition |
class EscapedPipeGuide { }
```

Trong ví dụ này, `\|` (backslash rồi pipe) minh họa cách **escape dấu pipe** trong Markdown table; khi viết JavaDoc thực tế, hãy xem HTML đã sinh để bảo đảm parser giữ nguyên số cột. Khi ô chứa code phức tạp, dấu xuống dòng, dấu pipe nhiều cấp hoặc HTML, **cân nhắc dùng danh sách hoặc HTML table** thay vì làm GFM table khó đọc.

### 6.4. Giới hạn quan trọng: caption và accessibility

**GFM pipe table đơn giản không hỗ trợ caption và những tính năng cấu trúc phức tạp cần cho accessibility** (theo tài liệu JavaDoc chính thức). Nó không phải công cụ thay thế đầy đủ cho **HTML table** với:

- `<caption>` để mô tả mục đích bảng.
- `<th scope="col">` hoặc `<th scope="row">` để liên kết đúng headers.
- `colspan`/`rowspan` và các cấu trúc nhiều cấp nếu cần.

Khi một bảng lớn thực sự cần caption và scope, **dùng HTML table** trong `///` comment:

```java
/// <table>
/// <caption>Operation status codes</caption>
/// <thead>
///   <tr><th scope="col">Code</th><th scope="col">Description</th></tr>
/// </thead>
/// <tbody>
///   <tr><td>0</td><td>Completed</td></tr>
///   <tr><td>1</td><td>Retry later</td></tr>
/// </tbody>
/// </table>
public final class AccessibleTableGuide { }
```

**Đây không phải bước quay lại một cơ chế Javadoc legacy**: CommonMark có hỗ trợ raw HTML; JavaDoc standard doclet cho phép dùng **HTML phù hợp** khi Markdown không diễn đạt đủ cấu trúc. **Không chèn JavaScript hoặc markup không đáng tin cậy** vào nội dung HTML tài liệu.

### 6.5. Vì sao không dùng bảng cho mọi thứ?

Một bảng trong Javadoc là một **cấu trúc dữ liệu trình bày**, không phải spreadsheet hay schema validator. Khi một ô chứa cả đoạn văn dài, các bước hành động hoặc danh sách nhiều cấp, khả năng đọc trên màn hình nhỏ và công cụ đọc màn hình có thể kém.

**Quy tắc thực tế:** dùng bảng khi **các hàng có cùng nhóm thuộc tính và cùng ý nghĩa cột**. Nếu cần mô tả từng option bằng vài paragraphs, chọn **headings nhỏ + bullet lists** và thêm bảng tóm tắt thật ngắn nếu cần.

## 7. Ví dụ tích hợp: tài liệu hóa một API trạng thái

Để nối bốn kỹ năng đã học, hãy viết một **class Java thực sự có thể biên dịch**. API minh họa nhận số nguyên trạng thái và trả nhãn hiển thị; không thực hiện network I/O hay cập nhật dữ liệu.

### 7.1. Mã hoàn chỉnh `MarkdownStatusGuide.java`

Trong thư mục thực hành do người học quản lý, tạo file **`MarkdownStatusGuide.java`**:

```java
/// Converts numeric operation states into short display labels.
///
/// # Supported states
///
/// The mapping is **deterministic** and independent of locale.
/// Codes outside the table are returned as `UNKNOWN`.
///
/// | Code | Label   | Retryable |
/// |:----:|---------|:---------:|
/// | 0    | `OK`    | No        |
/// | 1    | `RETRY` | Yes       |
///
/// # Usage
///
/// 1. Read a trusted operation result code.
/// 2. Convert it by calling [#label(int)].
/// 3. Display the returned text to the user.
///
/// # Notes
///
/// - An unknown code returns `UNKNOWN`.
/// - Only code `1` is retryable in this example.
/// - This utility **does not** make an authorization decision.
///
/// @since 1.0
public final class MarkdownStatusGuide {
    private MarkdownStatusGuide() {
        // Utility class: no instances.
    }

    /// Returns a short label for an operation state.
    ///
    /// The method accepts **any integer** and never returns `null`.
    ///
    /// | Input | Result    |
    /// |------:|-----------|
    /// | 0     | `OK`      |
    /// | 1     | `RETRY`   |
    /// | other | `UNKNOWN` |
    ///
    /// @param code operation state to format
    /// @return one of `OK`, `RETRY` or `UNKNOWN`
    public static String label(int code) {
        return switch (code) {
            case 0 -> "OK";
            case 1 -> "RETRY";
            default -> "UNKNOWN";
        };
    }

    /// Indicates whether an operation should be retried.
    ///
    /// - `true` for code `1`
    /// - `false` for all other codes
    ///
    /// @param code operation state to check
    /// @return whether this sample marks the code retryable
    public static boolean isRetryable(int code) {
        return code == 1;
    }

    /// Prints a few examples of the documented mapping.
    ///
    /// @param args command-line arguments (unused)
    public static void main(String[] args) {
        for (int code : new int[] {0, 1, 2}) {
            System.out.println(code + " -> " + label(code)
                + ", retry=" + isRetryable(code));
        }
    }
}
```

**Điểm cần đọc trong source:**

- `/// Converts...` là **câu tóm tắt** của class.
- `# Supported states`, `# Usage` và `# Notes` là ba **heading cùng cấp**, doclet tự điều chỉnh cấp HTML.
- Hai dòng `///` trống phân chia các **paragraphs** và các Markdown blocks.
- Bảng có header, delimiter row và body; `:` định hướng canh lề từng cột.
- `1.`, `2.`, `3.` là **danh sách có thứ tự**.
- `-` biểu diễn **danh sách bullet** các lưu ý.
- `[#label(int)]` là **liên kết tới Java member** do Javadoc xử lý, không phải URL trang web thông thường.
- `@since 1.0`, `@param` và `@return` vẫn là JavaDoc tags; chúng nằm ở **cuối main description của chính comment**.
- `switch` expression trong method `label` là **tính năng Java chuẩn đã có trước Java 23**, không cần bật preview chỉ vì syntax này.

**`@since 1.0` là version của thư viện demo**, không có nghĩa class thuộc chuẩn Java SE từ Java 1.0.

### 7.2. Biên dịch và chạy

Trên **JDK 23 trở lên**:

```bash
java --version
javac --version
javac --release 23 -encoding UTF-8 MarkdownStatusGuide.java
java MarkdownStatusGuide
```

Đầu ra mong đợi:

```text
0 -> OK, retry=false
1 -> RETRY, retry=true
2 -> UNKNOWN, retry=false
```

**Lưu ý version:** `javac --release 23` yêu cầu compiler hỗ trợ release 23. Trên **OpenJDK 25.0.1**, cú pháp ổn định trên đã được kiểm tra và không cần `--enable-preview`. Khi dùng JDK mới hơn trong tương lai, hãy xác minh `javac --help` còn chấp nhận target đó; không giả định compiler bất kỳ mãi giữ mọi `--release` cũ.

### 7.3. Sinh Javadoc HTML

Trong thư mục thực hành mới, chạy:

```bash
# Không cần --enable-preview cho JEP 467.
javadoc -d docs \
    -encoding UTF-8 \
    -docencoding UTF-8 \
    -charset UTF-8 \
    -Xdoclint:all \
    MarkdownStatusGuide.java
```

PowerShell, đặt trên một dòng:

```powershell
javadoc -d docs -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 -Xdoclint:all MarkdownStatusGuide.java
```

Trong output chuẩn, tìm trang tương ứng với class (thường là **`docs/MarkdownStatusGuide.html`** cho class không có package). Nếu code đặt trong package, đường dẫn HTML sẽ theo **package path**. Mở HTML trong trình duyệt và xác nhận headings, paragraphs, lists, tables và parameter docs.

**Các tùy chọn này có nhiệm vụ khác nhau:**

| Option | Vai trò |
| --- | --- |
| `-d docs` | Thư mục Javadoc HTML được sinh |
| `-encoding UTF-8` | Encoding khi đọc source Java |
| `-docencoding UTF-8` | Encoding HTML output |
| `-charset UTF-8` | Charset được khai báo trong HTML |
| `-Xdoclint:all` | Yêu cầu Javadoc kiểm tra nội dung theo các nhóm doclint |

**`javadoc` không phải `javac`**: nó sinh **HTML docs**, không phải cách đóng gói JAR để chạy ứng dụng. Việc Java source biên dịch được cũng không đảm bảo mọi nội dung Markdown được render như tác giả tưởng. Cần **mở trang HTML kiểm chứng**.

### 7.4. Những gì cần xem trong HTML

Sau khi mở trang được sinh, kiểm tra theo thứ tự:

1. Câu summary `Converts numeric operation states...` hiển thị gọn ở đầu class docs.
2. Có ba heading **Supported states**, **Usage**, **Notes** với outline dễ theo dõi.
3. Đoạn `The mapping is deterministic...` không bị dính vào heading hoặc bảng.
4. Bảng **Code/Label/Retryable** có **đúng ba cột**, hai hàng dữ liệu.
5. Danh sách **Usage** có ba bước theo thứ tự; **Notes** có ba bullet items.
6. Link `label(int)` dẫn về method tương ứng.
7. Method `label(int)` có bảng **Input/Result** và hai mục **Parameters/Returns** do JavaDoc tags tạo.
8. Cả ba method public có mô tả rõ ràng; không thấy lỗi doclint, link vỡ, HTML không đóng hoặc bảng tràn màn hình không hợp lý.

Nếu muốn kiểm tra việc sinh HTML bằng công cụ tự động sau này, có thể tạo kiểm thử build/docs trong CI. Tuy nhiên **bài học không coi một câu lệnh grep trên HTML là thay thế cho kiểm tra accessibility hay thông tin API**.

### 7.5. Kiểm tra nhanh bằng source-file mode

Nếu chỉ muốn chạy chương trình mà chưa cần tệp `.class`:

```bash
java MarkdownStatusGuide.java
```

Từ Java 23, source-file mode vẫn hữu ích cho ví dụ nhỏ: launcher có thể biên dịch và thực thi source. Nhưng **nó không tạo HTML Javadoc**; muốn xem Markdown thực sự được render thành bảng/heading, vẫn phải chạy `javadoc`.

## 8. Kết hợp Markdown với JavaDoc tags đúng cách

### 8.1. Main description trước, block tags sau

Trong Javadoc comment, **main description kết thúc khi gặp block tag đầu tiên**. Do đó:

```java
/// Returns a normalized value.
///
/// # Details
/// Trimming happens before returning the value.
///
/// @param input the value to normalize
/// @return the normalized value
public static String normalize(String input) {
    return input.trim();
}
```

Đặt `@param` và `@return` **sau** paragraphs, headings, lists và tables thuộc mô tả chung. Không viết tiếp một heading `# More details` sau `@return` rồi kỳ vọng nó quay trở lại main description; text ấy có thể trở thành **nội dung của block tag gần nhất**.

**Ví dụ `normalize` là một đoạn minh họa method cần đặt bên trong class khi tự chạy**, không phải toàn bộ source file đứng độc lập.

### 8.2. Markdown vẫn dùng được bên trong nội dung block tag

```java
/// Returns a display label.
///
/// @param code the numeric code; use `0` for **success**
/// @return `OK`, `RETRY`, or `UNKNOWN`
public static String statusName(int code) {
    return code == 0 ? "OK" : code == 1 ? "RETRY" : "UNKNOWN";
}
```

Theo đặc tả, phần text của `@param` và `@return` có thể chứa **Markdown markup** trong `///` documentation comments. Một số JavaDoc block tags có thể chứa nhiều dòng; nếu dùng danh sách trong mô tả param, nhớ giữ indentation và xác minh nó thuộc đúng tag.

### 8.3. Dấu backtick không phải JavaDoc link

```java
/// Invokes `List.of()` to create an immutable list.
///
/// See also [java.util.List] for the API contract.
class ReferenceGuide { }
```

`List.of()` ở dạng backtick là **literal code**. `[java.util.List]` là **liên kết tới Java API** nhờ phần mở rộng của standard doclet. Tùy mục tiêu:

- Dùng **backtick** khi chỉ cần nhấn mạnh tên token/literal.
- Dùng **JavaDoc link** khi người đọc cần điều hướng tới một type/method thực sự.
- Dùng `{@link ...}` nếu có lý do tương thích/biểu diễn rõ hơn, nhưng không cần thay mọi Markdown links bằng HTML `<a>`.

### 8.4. Code span và fenced code không xử lý JavaDoc tags bên trong

Trong CommonMark code span:

```java
/// The literal expression `{@link String}` is shown as text, not a link.
class CodeSpanGuide { }
```

JavaDoc **không** thực thi/interpolate `{@link String}` khi nó nằm trong một Markdown **code span** hoặc **fenced code block**. Để tạo liên kết thực sự, đặt tag ra ngoài code span hoặc dùng JavaDoc link syntax:

```java
/// See [String] for more information.
class WorkingLinkGuide { }
```

Một lỗi thường gặp khác là dùng dấu backtick để bọc `@param` ở đầu dòng trong comment rồi hy vọng Javadoc tự tạo mục Parameters. **Đó chỉ là chữ hiển thị**, không phải block tag.

## 9. Lỗi thường gặp: Markdown đúng cú pháp chưa chắc hiển thị đúng ý

### 9.1. Bỏ quên `///` ở dòng trống

**Sai:**

```java
/// Describes the service.

/// # Configuration
/// Configuration details follow.
class SplitDescription { }
```

**Đúng:**

```java
/// Describes the service.
///
/// # Configuration
/// Configuration details follow.
class ConnectedDescription { }
```

Trường hợp sai tạo **hai documentation comment groups**. Đoạn đầu không tự động gộp lại chỉ vì giữa chúng có một dòng trống. Nếu IDE có cảnh báo **dangling doc comments**, đừng chỉ tắt warning; hãy sửa cấu trúc.

Tùy compiler, có thể bật kiểm tra:

```bash
javac -Xlint:dangling-doc-comments MarkdownStatusGuide.java
```

Tùy chọn này có trên những bản JDK hỗ trợ, nhưng **không phát hiện mọi lỗi bố cục Markdown**. Kết hợp với bước xem HTML.

### 9.2. Thiếu khoảng trắng sau marker heading

| Viết trong `///` | Parser thường hiểu | Cách sửa |
| --- | --- | --- |
| `# Overview` | Heading cấp 1 | Giữ |
| `## Examples` | Heading cấp 2 | Giữ |
| `#Overview` | Chữ bình thường | Thêm khoảng trắng sau `#` |
| `Overview` rồi `===` | Setext heading cấp 1 | Giữ khi thật sự muốn tiêu đề |
| `Overview` rồi `---` | Setext heading cấp 2 | Đảm bảo không nhầm đường phân cách |
| `#### Details` ngay sau `# Overview` | Cấp heading nhảy quá xa | Dùng `## Details` nếu là cấp con trực tiếp |

**Phần lớn lỗi Markdown không khiến compiler báo error.** Standard doclet coi nhiều chuỗi không hợp lệ theo ý tác giả như **văn bản thông thường**. Vì thế việc chạy `javac`/`javadoc` thành công chưa đủ để chứng minh headings đã tạo đúng.

### 9.3. Nhầm newline vật lý với paragraph break

```java
/// First idea.
/// Second idea.
class SameParagraph { }
```

Ở CommonMark, hai dòng trên thường hiển thị trong **một paragraph**.

```java
/// First idea.
///
/// Second idea.
class SeparateParagraphs { }
```

Dòng `///` trống mới tạo ranh giới paragraph rõ ràng. Không thêm dấu cách cuối dòng để ép hai đoạn độc lập khi có thể biểu diễn bằng blank documentation line.

### 9.4. Bảng bị vỡ cột hoặc không được nhận diện

**Sai hoặc khó đoán:**

```java
/// Code | Name
/// 0 | OK
/// 1 | RETRY
class MissingDelimiterRow { }
```

Ở đây **không có delimiter row** theo GFM, nên không tạo bảng hợp lệ chỉ nhờ các dấu `|`.

**Đúng:**

```java
/// | Code | Name  |
/// |------|-------|
/// | 0    | OK    |
/// | 1    | RETRY |
class ValidPipeTable { }
```

**Lưu ý thêm:**

- Mỗi row cần số cột tương ứng. GFM có thể điền/loại bớt cells theo quy tắc riêng, nhưng **đừng dựa vào hành vi sửa sai** trong tài liệu API.
- Nếu cell chứa dấu `|`, escape phù hợp và **xem HTML output**.
- Nếu cần bảng phức tạp, nhiều cấp heading hoặc caption, chuyển sang **HTML table có semantic markup**.
- Không gõ một bảng kiểu spreadsheet với tabs rồi mong doclet tự hiểu là GFM pipe table.

### 9.5. Markdown trong HTML block không hoạt động như mong đợi

CommonMark phân biệt **inline HTML** và **HTML block**. Trong một số HTML blocks, text bên trong **không được diễn giải lại bằng Markdown**.

Ví dụ:

```java
/// <table>
///   <tr><td>**This may remain literal Markdown text**</td></tr>
/// </table>
class HtmlBlockExample { }
```

Nếu đã chọn **HTML table**, viết **HTML hợp lệ** cho nội dung cells và scope, không trộn bừa `**bold**` theo kỳ vọng trình render GitHub. Có thể dùng `<strong>` khi thực sự cần nhấn mạnh văn bản trong HTML block.

### 9.6. Đặt `@param` trước bảng/heading thuộc mô tả chung

```java
/// Returns a result.
///
/// @param code the input code
/// # Supported codes
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
public static String wrongPlacement(int code) {
    return code == 0 ? "OK" : "UNKNOWN";
}
```

Trong Javadoc, sau khi gặp **block tag `@param`**, nội dung tiếp theo có thể được hiểu **là phần giải thích của tag đó**, không còn thuộc main description.

Đúng hơn:

```java
/// Returns a result.
///
/// # Supported codes
///
/// | Code | Meaning |
/// |------|---------|
/// | 0    | OK      |
///
/// @param code the input code
/// @return the display label
public static String correctPlacement(int code) {
    return code == 0 ? "OK" : "UNKNOWN";
}
```

Hai method fragments này cần được đặt **bên trong class** khi thực hành. Ví dụ được trình bày để so sánh bố cục documentation, không phải file source độc lập.

### 9.7. Bảng không có caption: đúng cú pháp nhưng chưa đủ accessibility

**Không coi GFM pipe table là lời giải cho mọi yêu cầu về truy cập.** Với bảng báo cáo nghiệp vụ quan trọng, nhiều header rows hoặc yêu cầu caption, hãy chọn HTML table với `<caption>` và `<th scope=...>`. Nếu Javadoc output được công khai, cần kiểm tra bằng trình duyệt và công cụ hỗ trợ đọc màn hình khi có yêu cầu.

### 9.8. Markdown comment không gắn với declaration

```java
/// This documentation is before an unrelated statement.
class ExamplePlacement {
    void run() {
        // A documentation comment here will not describe the class.
        int value = 1;
        System.out.println(value);
    }
}
```

Không phải mọi comment đều thuộc Javadoc API. Comment `///` phải là một **documentation comment hợp lệ trước một declaration** để xuất hiện trong trang tài liệu. Một comment trong method body dùng để giải thích internal logic thường nên viết `//`.

## 10. Quy trình kiểm chứng phù hợp cho CI và code review

### 10.1. Ba lớp kiểm tra

| Lớp | Công cụ/phương pháp | Phát hiện tốt | Không tự chứng minh |
| --- | --- | --- | --- |
| **Java syntax** | `javac` của JDK 23+ | Mã Java hợp lệ, class chạy được | Heading/table render đúng |
| **Doclet generation** | `javadoc -Xdoclint:all` | Một số lỗi tags, links, HTML và cấu trúc tài liệu | Mọi lỗi cú pháp Markdown và accessibility |
| **Rendered documentation** | Mở HTML bằng browser + review accessibility | Bố cục, heading outline, tables, line wrapping và links | Mọi câu mô tả hành vi API là đúng |

**Code review** vẫn phải kiểm xem hợp đồng API có khớp implementation, test và tài liệu phiên bản mục tiêu hay không. Markdown làm dễ viết hơn, không thay thế review.

### 10.2. Checklist cho mỗi JavaDoc comment

```text
[ ] Comment dùng ///, các dòng liên tục không bị chèn dòng trống thường
[ ] Có câu summary ngắn, đầy đủ trước headings và block tags
[ ] Heading đầu tiên dùng # và cấp tiếp theo hợp logic
[ ] Giữa paragraphs có dòng /// trống, không dựa vào newline thường
[ ] Danh sách có marker nhất quán và thụt lề tương đối đúng
[ ] Ordered list được dùng cho quy trình có thứ tự
[ ] Table có header row + delimiter row + đúng số cột dữ liệu
[ ] Table không cần caption/scope phức tạp; nếu cần thì dùng HTML table
[ ] Không dựa vào cú pháp extension ngoài CommonMark/GFM tables
[ ] @param/@return/@throws đúng tên, đúng vị trí ở cuối main description
[ ] Links tới Java types/members có đích đúng trong generated HTML
[ ] Không làm lộ thông tin bí mật trong ví dụ/log/cấu hình minh họa
[ ] javadoc thành công, xem HTML bằng trình duyệt
[ ] Không cần --enable-preview chỉ vì JEP 467
[ ] Dùng đúng JDK và standard doclet khi kiểm chứng Javadoc Markdown
```

### 10.3. Test dương và test âm

| ID | Bước thử | Kỳ vọng |
| --- | --- | --- |
| **T01** | Biên dịch `MarkdownStatusGuide.java` trên JDK 23+ | Không cần preview, mã chạy |
| **T02** | Chạy `MarkdownStatusGuide.main` | In 3 dòng trạng thái đúng |
| **T03** | Sinh `javadoc` | Có trang HTML của class |
| **T04** | Mở HTML class | Headings **Supported states**, **Usage**, **Notes** xuất hiện |
| **T05** | Kiểm tra bảng ở class | Có 3 columns, 2 rows |
| **T06** | Kiểm tra bảng ở `label(int)` | Có **Input**, **Result**, 3 rows |
| **T07** | Kiểm tra danh sách | 3 ordered steps và 3 bullet notes |
| **T08** | Kiểm tra `label(int)` | Có `@param code`, `@return` thành sections phù hợp |
| **T09** | Thử bỏ `///` ở dòng trống | Đoạn trước bị tách thành comment khác, không xuất hiện như kỳ vọng |
| **T10** | Thử xóa delimiter row của một bảng | Không còn bảng GFM hợp lệ |
| **T11** | Đổi `# Usage` thành `#Usage` | Không còn heading đúng |
| **T12** | Dùng HTML table có caption/scope | Bảng accessible hơn về mặt cấu trúc HTML |

Trong **negative tests T09–T11**, một số trường hợp **không gây lỗi compiler/doclet**, nhưng là **lỗi output đối với yêu cầu của bài**. CI có thể ghi nhận test pass khi *thấy đúng sự khác biệt cần phát hiện*, không chỉ khi lệnh trả exit code khác 0.

### 10.4. Giới hạn khi so sánh HTML giữa các bản JDK

Không nên viết test phụ thuộc chính xác vào số lượng spaces, thứ tự attributes HTML, CSS class hoặc cấp `hN` cụ thể của mọi heading. Standard doclet được phép điều chỉnh outline theo vị trí và phiên bản JDK.

Ưu tiên xác minh:

- **Nội dung logic** (summary, heading text, số rows/columns, parameter semantics).
- **Có thể truy cập và dùng được** (navigation, links, caption khi cần).
- **Không bị mất nội dung** do comment bị chia cắt.
- **Không sai cấu trúc** vì bảng hoặc danh sách không được nhận dạng.

Khi cập nhật JDK hoặc đổi Javadoc theme/doclet, **chạy kiểm tra lại HTML thật**, không giả định byte-for-byte output giữ nguyên.

## 11. Khi nào chuyển nội dung dài sang `doc-files/*.md`?

Một class API không nên có hàng chục headings và bảng dài chỉ để mô tả một quy trình vận hành. JavaDoc có thể xử lý **standalone Markdown files** trong thư mục **`doc-files`** để tạo tài liệu bổ sung gắn với package.

Ví dụ cấu trúc project **do người học tự tạo**:

```text
src/main/java/
  demo/
    MarkdownStatusGuide.java
    package-info.java
    doc-files/
      status-codes.md
```

Nội dung file `status-codes.md` có thể viết **Markdown trực tiếp**, không cần prefix `///` trên từng dòng:

```markdown
# Status code reference

The status codes describe **display labels**, not access rights.

## Valid codes

| Code | Label |
|------|-------|
| 0    | OK    |
| 1    | RETRY |

## Handling

1. Validate the incoming value.
2. Convert it to a display label.
3. Log unexpected values without exposing secrets.
```

Đây là cách tách **hướng dẫn dài** khỏi **API contract ngắn**. Theo tài liệu JDK 23, nội dung `doc-files/*.md` được xử lý bằng Markdown; tiêu đề trang thường được suy ra từ **heading đầu tiên**. **Không mặc định front matter dạng YAML/Pandoc sẽ được chuẩn doclet hỗ trợ** — Javadoc tài liệu chính thức nêu rõ những metadata này **không được hỗ trợ**.

**Khác biệt cần giữ rõ:**

| Nơi đặt nội dung | Cách viết | Mục đích |
| --- | --- | --- |
| Comment cạnh declaration Java | Mỗi dòng bắt đầu `///` | Tài liệu API của class/method/field |
| `package-info.java` | `///` trên comment trước declaration `package` | Tổng quan package |
| `doc-files/topic.md` | Markdown bình thường | Hướng dẫn dài thuộc package |
| Standalone `README.md` | Phụ thuộc hệ thống render README | Hướng dẫn repository, **không tự có nghĩa được xuất thành Javadoc** |

Để liên kết từ tài liệu API tới `doc-files`, dùng URL tương đối đúng cấu trúc publish; sau khi chạy `javadoc` phải mở link thật trong trình duyệt và kiểm tra đường dẫn. Không dùng một đường dẫn trên GitHub README làm bằng chứng đường dẫn tương ứng có trong Javadoc HTML.

### 11.1. Tiêu đề trong standalone Markdown

Trong tài liệu `doc-files/*.md`, bắt đầu bằng `# Status code reference` là hợp lý để xác định tiêu đề trang. Trong `///` comment gắn type hoặc method, vẫn nên có **câu tóm tắt trước**, sau đó các headings `#` để doclet điều chỉnh cấp độ theo HTML page. Hai trường hợp có **mục đích khác nhau**, dù cùng dùng CommonMark.

### 11.2. Tương thích JDK và công cụ biên tập

Khi viết tài liệu mới:

- Dùng **JDK 23 trở lên** với standard doclet hoặc doclet có hỗ trợ tương thích được xác minh.
- Kiểm tra IDE và CI thực tế có xử lý `///` Markdown docs chứ không chỉ làm nổi bật comment như `//` thường.
- Tránh ép preview flags chỉ để docs render — **JEP 467 là tính năng chuẩn**.
- Với tài liệu quan trọng, thống nhất một build profile `javadoc` trong CI, cùng encoding/charset, và lưu kết quả review/preview.
- Nếu codebase vẫn biên dịch cho **Java 17 hoặc 21**, đừng mặc định tool `javac` JDK 17/21 có thể xử lý `///` như Javadoc Markdown. Cần điều chỉnh toolchain và chính sách tài liệu theo runtime/compiler đích.

## 12. Bài tập và đáp án định hướng

### Bài 1 — Tạo hai đoạn văn

Chuyển đoạn mô tả sau thành **hai paragraphs** trong **một `///` documentation comment**:

```text
Builds a label for display.
The output uses uppercase characters.
Do not use this method to authorize a user.
```

**Đáp án gợi ý:**

```java
/// Builds a label for display.
/// The output uses uppercase characters.
///
/// Do not use this method to authorize a user.
class ParagraphExercise { }
```

Hai dòng đầu là một paragraph, phần cảnh báo là paragraph riêng. Nếu muốn ba paragraphs, thêm một `///` trống giữa hai câu đầu.

### Bài 2 — Viết outline có ý nghĩa

Tạo ba heading về **Input**, **Output** và **Errors** trong một comment, với **Output detail** là mục con của Output.

**Đáp án:** dùng `# Input`, `# Output`, `## Output detail`, `# Errors` sau câu summary; không nhảy trực tiếp sang cấp 4.

### Bài 3 — Đổi danh sách bullet thành ordered

Một API có quy trình:

```text
validate, normalize, save
```

**Đáp án:** dùng:

```java
/// To process the input:
///
/// 1. Validate the input.
/// 2. Normalize the value.
/// 3. Save the result.
class OrderedExercise { }
```

**Tại sao?** Đây là những bước **có thứ tự**, không phải ba đặc điểm ngang hàng.

### Bài 4 — Danh sách lồng nhau

Cho hai mode `FAST` và `SAFE`. Mỗi mode có hai đặc điểm. Viết bullet list **hai cấp**.

**Gợi ý:** mỗi item cấp cha bắt đầu `/// - FAST` / `/// - SAFE`; các ý con dùng `///   - ...` với indentation đủ để parser đặt dưới item tương ứng. Preview HTML để xác nhận.

### Bài 5 — Sửa bảng không có delimiter row

```java
/// | Name | Value |
/// | FAST | 1     |
/// | SAFE | 2     |
class MissingTableHeaderSeparator { }
```

**Đáp án:** thêm `/// |------|-------|` giữa hàng header và hàng dữ liệu; có thể bổ sung dòng `///` trống trước bảng để tách paragraph.

### Bài 6 — Căn lề số liệu

Viết bảng có hai cột **Mode** và **Timeout (ms)**, cột thứ hai **căn phải**.

**Đáp án gợi ý:**

```java
/// | Mode | Timeout (ms) |
/// |------|-------------:|
/// | fast |           50 |
/// | safe |          500 |
class NumericTableExercise { }
```

Giải thích: `:` ở **phải** delimiter cho cột thứ hai.

### Bài 7 — Bảng cần caption

Một nhóm cần bảng gồm **Code**, **Meaning** cùng caption “Public operation statuses” để đáp ứng quy tắc accessibility. Có thể chỉ dùng GFM pipe table không?

**Đáp án:** không nên. Bảng GFM đơn giản không có cú pháp caption đầy đủ theo Javadoc; dùng HTML `<table>`, `<caption>` và `<th scope="col">` trong `///` docs.

### Bài 8 — Đoạn văn mất khi sinh docs

```java
/// Describes an operation.

/// # Notes
/// Additional information.
class LostDocs { }
```

**Đáp án:** thay dòng trống thật bằng **`///`** để toàn bộ nội dung trở thành **một** Markdown documentation comment. Mở output HTML để xác minh đoạn summary không bị mất.

### Bài 9 — Vị trí JavaDoc block tags

Một method có `@param` rồi mới đến `# Examples`. Tại sao heading có thể xuất hiện sai chỗ?

**Đáp án:** block tag **kết thúc main description**; phần sau có thể nằm trong text của block tag gần nhất. Đưa heading/paragraph/list/table **lên trước** `@param` và `@return`.

### Bài 10 — Comment nào cần preview?

Chương trình Java 23 chỉ có `///` Markdown docs, `switch` expression chuẩn và `List.of`. Có cần bật `--enable-preview` không?

**Đáp án:** **không**. JEP 467 là tính năng chuẩn từ Java 23; các API/cú pháp còn lại đã ổn định từ trước. Không dùng flags preview để giải quyết một vấn đề không liên quan.

### Bài 11 — Kiểm chứng trên JDK hiện hành

Bạn sinh tài liệu bằng JDK 25 rồi thấy một heading xuất ra với tag HTML khác một project cũ dùng JDK 23. Điều này có nhất thiết là lỗi?

**Đáp án:** không. Standard doclet **điều chỉnh heading level theo vị trí** và output HTML/CSS có thể tiến hóa. Nên kiểm tra **outline logic**, nội dung, links và accessibility thay vì cố định một thẻ `hN` cho mọi phiên bản.

### Bài 12 — Tạo mini API documentation hoàn chỉnh

Tự viết `PriorityLabel.java` có method `label(int priority)`. Yêu cầu:

1. Câu summary rõ ràng.
2. Hai headings `# Values` và `# Examples`.
3. Một paragraph giải thích code ngoài miền.
4. Một bảng GFM gồm **3 cột**, **ít nhất 3 rows**.
5. Một numbered list gồm **3 bước**.
6. `@param` và `@return` ở cuối comment của method.
7. `javac` và `javadoc -Xdoclint:all` không cần preview; HTML render đúng.

**Tiêu chí tự chấm:** nội dung API phải **đúng với implementation**, ngoài việc có đủ yếu tố Markdown. Dùng `///` trống để phân ranh paragraph/list/table, kiểm đúng số cột và mở tài liệu HTML đã sinh để xác nhận.

## 13. Tài liệu chính thức để đối chiếu

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): bản JEP chuẩn hóa Javadoc Markdown trong **Java 23**, mục tiêu và phạm vi.
- [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): cú pháp `///`, paragraph, headings, links, bảng GFM, tags và cách kiểm output.
- [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): quy định comment placement, summary, JavaDoc tags, Markdown headings và tables.
- [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): CLI sinh API docs, encoding, doclint và cảnh báo dangling documentation comments.
- [Oracle JDK 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): khẳng định hỗ trợ vẫn tiếp tục trên JDK mới hơn Java 23.
- [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): đối chiếu cú pháp và quy tắc còn giá trị trong bộ JDK hiện hành.
- [CommonMark Specification](https://spec.commonmark.org/0.31.2/): quy tắc heading, paragraph, lists, indentation và code spans.
- [GitHub Flavored Markdown Specification — Tables extension](https://github.github.com/gfm/#tables-extension-): cú pháp bảng `|`, delimiter rows và alignment. JavaDoc chỉ cam kết hỗ trợ **simple tables** theo extension này, không phải mọi tính năng trong hệ sinh thái GitHub.
- [Oracle JDK 25 — `javadoc` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): công cụ sinh tài liệu và những tùy chọn còn được hỗ trợ trên JDK mới.

**Tổng kết:** Từ **Java 23**, Javadoc hỗ trợ Markdown comment bắt đầu bằng **`///`** nhờ **JEP 467 đã chuẩn hóa**, nên **không cần `--enable-preview`**. Trong một comment hợp lệ, dùng **`#`/`##`** để tạo heading, **`///` trống** để tách paragraphs, **`-` và `1.`** để tạo lists, và **GFM `|` tables** để hiển thị dữ liệu đơn giản. Khi bảng cần **caption hoặc accessibility nâng cao**, dùng HTML table. Luôn đặt **mô tả chung trước `@param`/`@return`**, sinh HTML bằng `javadoc` và **xem kết quả thật**; compiler/build thành công không chứng minh Markdown hiển thị đúng ý.
