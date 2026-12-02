# Phân biệt liên kết Markdown thường với tham chiếu phần tử Java

> **Chương Javadoc Markdown — cập nhật đến 29/11/2026.** Java 23 đưa **Markdown Documentation Comments (JEP 467)** vào `javadoc` ở trạng thái **chính thức**. Cú pháp `///` và các dạng liên kết được standard doclet hỗ trợ tiếp tục hoạt động trên **JDK 25 LTS, JDK 26 và JDK 27**, **không cần `--enable-preview`**. Bài học tập trung vào hai cơ chế rất dễ nhầm: **liên kết Markdown tới một URI** và **tham chiếu ngữ nghĩa tới module/package/class/member của Java**. Tất cả ví dụ hướng tới cú pháp hiện hành, không sử dụng tính năng preview đã thay đổi hoặc phương pháp viết tài liệu đã lỗi thời.

## 1. Vấn đề: cùng cặp ngoặc vuông nhưng liên kết có ý nghĩa khác nhau

Trong một bài viết Markdown thông thường, bạn viết:

```markdown
[Hướng dẫn Javadoc](https://docs.oracle.com/en/java/javase/25/javadoc/)
```

Đích đến là một **URL**, hoàn toàn do người viết cung cấp. Trình xử lý Markdown không cần hiểu Java có class `String`, method `length()` hay package `java.util`.

Nhưng trong **Javadoc Markdown comment** của Java 23 trở lên, bạn còn có thể viết:

```java
/// Dùng [java.util.List] để giữ dữ liệu.
/// Đo độ dài bằng [String#length()].
/// Xem [mô tả API][String#isBlank()] khi cần.
public class TextGuide { }
```

Ở đây, dấu ngoặc vuông **không chứa URL** mà chứa **Java program-element reference**. Standard doclet sẽ phân tích tên phần tử dựa trên **Java symbol resolution**, tự xác định trang/anchor tài liệu API và tạo liên kết. Đây là **mở rộng của Markdown reference links** trong `javadoc`, không phải cú pháp Markdown phổ thông mà mọi renderer đều hiểu.

**Câu hỏi phân biệt nhanh:**

- Đích là **trang web, tài liệu hướng dẫn, trang chủ, issue hoặc một file**? → Dùng **Markdown URI link**.
- Đích là **một class, method, field, constructor, module hoặc package Java**? → Ưu tiên **Javadoc element reference**.
- Muốn hiển thị mô tả tiếng Việt khác tên Java? → Dùng **`[mô tả][JavaReference]`** hoặc `{@linkplain ...}`.
- Muốn **chỉ in một tên Java, không tạo link**? → Dùng **code span ``tên``** hoặc văn bản thường.
- Muốn liên kết tới **heading/anchor của trang Javadoc sinh ra**? → Xem `##fragment` và Markdown `#fragment` ở mục 9.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt chính xác **`[text](URI)`, `[text][label]`, `[Class]` và `[text][Class#method()]`**.
2. Viết liên kết tới **module, package, class, constructor, field và method** bằng tên Java được standard doclet giải quyết.
3. Hiểu tương quan với `{@link}`, `{@linkplain}` và `@see`, bao gồm cách chọn monospace hoặc plain text.
4. Biết khi nào một Markdown reference label **được định nghĩa rõ bằng `[label]: URI`** và khi nào Javadoc **ngầm hiểu là phần tử Java**.
5. Xử lý **overloaded methods, dấu `#`, tham số array, imports, tên trùng**, external documentation và anchors.
6. Biên dịch một tệp Java 25+, chạy `javadoc`, đọc HTML kết quả và phân loại lỗi liên kết.
7. Thiết kế kiểm tra CI/documentation review để không phát hành tài liệu với Java references sai, dead links hoặc nội dung gây hiểu nhầm.

## 2. Cơ chế của Javadoc Markdown trong Java hiện đại

### 2.1. `///` là Markdown documentation comment chính thức

Từ **JDK 23**, standard doclet xử lý một chuỗi các dòng `///` liền nhau như một tài liệu Markdown gắn với khai báo Java ngay sau nó:

```java
/// Đây là một tài liệu API cho [String].
///
/// Có thể dùng **in đậm**, _in nghiêng_ và liên kết.
public final class TextGuide { }
```

Nếu muốn có một dòng trống trong comment, phải viết dòng **`///` trống nội dung**. Một dòng **trống hoàn toàn không có `///`** sẽ **ngắt chuỗi documentation comment**, khiến các comment trước có thể không còn gắn với khai báo dự kiến.

```java
/// Đoạn đầu không còn là comment tài liệu liền mạch.

/// Đoạn này mới gắn trực tiếp với class.
public final class SeparateDocs { }
```

Đây không phải preview. Các project dùng JDK 23, 24, 25, 26 hoặc 27 đều có thể sinh Javadoc Markdown mà **không cần `--enable-preview`**. Vì Java 23 không phải LTS, ví dụ trong bài sẽ dùng **JDK 25 LTS** để thực hành; nếu build bằng JDK 27, hãy kiểm tra tài liệu và cấu hình theo JDK 27 thực tế.

### 2.2. Ngữ pháp nền tảng

Standard doclet hỗ trợ:

- **CommonMark Markdown**, gồm headings, paragraphs, code spans, fenced code blocks và links.
- Một số phần mở rộng, chẳng hạn **GFM pipe tables**.
- **Javadoc inline tags** `{@link ...}`, `{@code ...}`, `{@inheritDoc}` và **block tags** `@param`, `@return`, `@see`, `@throws`.
- **Java program-element reference links** được bổ sung vào quy tắc Markdown reference links.

**Quan trọng:** `/** ... */` vẫn là kiểu Javadoc comment truyền thống được hỗ trợ. Bạn **không phải chuyển toàn bộ comment cũ** thành `///`, nhưng nếu muốn dùng cú pháp **`[Class]`** để liên kết tới Java API, hãy đặt nó trong **Markdown documentation comment `///`**, không giả định mọi đoạn comment Java đều được parse như Markdown.

### 2.3. Liên kết nào cần trình phân giải Java?

| Mẫu viết trong `///` | Trình xử lý hiểu đích như thế nào? | Ví dụ |
|---|---|---|
| **Inline URI link** `[text](URI)` | Dùng trực tiếp URI do tác giả đưa ra. | `[OpenJDK](https://openjdk.org/)` |
| **Reference URI link** `[text][id]` và `[id]: URI` | Tìm **định nghĩa nhãn** trong cùng phần comment được phép, rồi dùng URI đó. | `[Tài liệu][guide]` |
| **Shortcut Java link** `[JavaReference]` | Khi không có nhãn URI được định nghĩa rõ, standard doclet kiểm tra Java reference và resolve symbol. | `[java.util.List]` |
| **Java link có nhãn** `[text][JavaReference]` | Từ nhãn bên phải resolve phần tử Java, hiển thị text bên trái. | `[một danh sách][java.util.List]` |
| **Javadoc inline tag** `{@link JavaReference}` | Giải quyết một Java reference bằng Javadoc tag truyền thống. | `{@link String#length()}` |
| **Literal code span** ``[JavaReference]`` | Chỉ là **văn bản code**, không sinh liên kết. | ``[String]`` |

**Điểm quyết định không phải là dấu `[` hoặc `]`**, mà là **cấu trúc của link, sự tồn tại của reference definition và ngữ cảnh standard doclet**. Nếu bạn đưa `[String]` vào README của GitHub mà **không định nghĩa reference**, nó thường chỉ còn là text; đặt `[String]` trong `///` Javadoc đúng ngữ cảnh, standard doclet hiểu `String` là class Java.

## 3. Liên kết Markdown thường: đích là URI, không phải Java symbol

Trong tài liệu API, **Markdown links thông thường** hợp lý khi cần dẫn tới **nguồn ngoài Java API**, ví dụ JEP, RFC, design guide, issue tracker hoặc hướng dẫn sử dụng.

### 3.1. Inline link `[text](URI)`

```java
/// Xem [JEP 467](https://openjdk.org/jeps/467)
/// để biết lịch sử Markdown documentation comments.
public class DocLinks { }
```

Phân tích:

1. **`JEP 467`** là text hiển thị.
2. **`https://openjdk.org/jeps/467`** là đích URI.
3. Javadoc **không kiểm tra** xem `JEP 467` có phải tên Java class/method hay không.
4. Dù Java class nào đổi tên, liên kết vẫn trỏ tới cùng URI; **URI có thể chết hoặc chuyển hướng** theo thời gian.

### 3.2. Markdown reference link có URL định nghĩa rõ

Tài liệu dài có nhiều liên kết tới một hướng dẫn. Thay vì lặp URI:

```java
/// [Đọc hướng dẫn Oracle][oracle-guide] trước khi viết docs.
/// Chi tiết liên kết có trong [cùng hướng dẫn][oracle-guide].
///
/// [oracle-guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
public class LinkNotes { }
```

Ở đây:

- `[oracle-guide]: URI` là **reference definition**.
- Hai liên kết `[...][oracle-guide]` đều dùng **chính URI đó**, **không** hỏi Java có phần tử tên `oracle-guide`.
- Nhãn có thể khác text hiển thị. Markdown renderer dùng định nghĩa để tạo links.
- Trong Javadoc Markdown, **định nghĩa phải nằm trong cùng documentation comment**, và phải tuân thủ ranh giới main description/block tag (xem mục 8).

**Không dùng reference URI labels như kho toàn cục** để một comment `///` ở file A định nghĩa rồi comment `///` ở file B tự dùng được. Từng documentation comment là một ngữ cảnh parse độc lập.

### 3.3. Link tới file và anchor thông thường

```markdown
[Trang sử dụng](doc-files/usage.md)
[Mục liên quan](#example-section)
[Trang công khai](https://example.org/docs/#configuration)
```

Những link này vẫn thuộc **Markdown URI links**. Với `doc-files/usage.md`, **file phải thật sự tồn tại** và thuộc vị trí mà standard doclet xuất bản/giữ đường dẫn thích hợp. Với `#example-section`, bạn phải biết **anchor ID thực sự** của HTML được sinh ra. `javadoc` không tự kiểm tra rằng website ngoài hay một fragment bất kỳ luôn có nội dung.

**Không tự tạo đường dẫn tới một trang Java kiểu `java/lang/String.html#length()`** nếu mục tiêu là Java API. Đường dẫn HTML và anchors của Javadoc có thể phụ thuộc phiên bản, cấu hình module/package và doclet. Dùng **Java program-element reference** sẽ giúp doclet sở hữu nhiệm vụ tạo destination.

### 3.4. Link thường không giải quyết Java overload

Ví dụ:

```java
/// Xem [phương thức ở trang HTML](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html).
```

Link này chỉ dẫn tới **trang String**. Nó **không** xác định overload `String.valueOf(int)` hay `String.valueOf(Object)`. Muốn link đúng method, nên dùng `[String#valueOf(int)]` hoặc `[chuyển số nguyên thành chuỗi][String#valueOf(int)]`. Doclet sẽ kiểm tra kiểu tham số và sinh anchor phù hợp.

## 4. Tham chiếu phần tử Java: Markdown link có ý nghĩa ngữ nghĩa

Đây là mở rộng quan trọng của **JEP 467**. Standard doclet cho phép **nhãn của Markdown reference link** mang cú pháp tương tự **Javadoc program-element reference**. Nếu nhãn **không được định nghĩa rõ bằng URI** và hợp lệ về cấu trúc, doclet sẽ **tra phần tử Java** trong scope tài liệu.

### 4.1. Tham chiếu ngắn, shortcut và collapsed forms

```java
import java.util.List;

/// Trả về một [List] các phần tử hợp lệ.
/// Chi tiết trong [java.util.List].
/// So sánh với [String] và [String][].
public class ShortLinks { }
```

- `[List]`: **shortcut reference link** tới class `java.util.List` (vì có `import java.util.List;`).
- `[java.util.List]`: cùng đích nhưng viết **fully qualified**; rõ ràng hơn khi imports không có hoặc dễ trùng tên.
- `[String]`: Java class `java.lang.String`, được giải quyết nhờ `java.lang` trong Java.
- `[String][]`: **collapsed reference link** tương đương trong ngữ cảnh không có explicit URI definition.

Hai dạng **shortcut** và **collapsed** thường render tên Java theo **font monospace**, gần giống `{@link java.util.List}`. **Dạng có text thay thế** (mục 5) thường render bằng font chữ bình thường.

### 4.2. Class, interface, record và generic type

```java
/// - [String]
/// - [java.util.List]
/// - [java.util.Map]
/// - [java.util.Map.Entry]
public class TypesGuide { }
```

Các links trên trỏ đến **declaration/documentation của kiểu**, không phải một `List<String>` object lúc chạy. `java.util.Map.Entry` là một **nested type**; Javadoc reference xử lý tên kiểu, không cần bạn tự đoán đường dẫn HTML thành `Map.Entry.html`.

Khi cần nói về parameterized type, bạn có thể viết **text mô tả riêng**:

```java
/// Dữ liệu được lưu thành [danh sách chuỗi][java.util.List],
/// với mỗi giá trị là [String].
```

Điều này tránh nhầm một **generic usage** như `List<String>` với một trang tài liệu riêng cho từng type argument. Cú pháp tham chiếu Javadoc có hỗ trợ các loại tên có type parameters theo đặc tả, nhưng trong tài liệu API thông thường **link tới declaration `List`** dễ đọc và bảo trì hơn.

### 4.3. Module và package

```java
/// - Module Java cơ sở: [java.base/]
/// - Package collections: [java.util]
/// - Package date/time: [java.time]
/// - Class: [java.time.Instant]
```

Đừng bỏ dấu `/` ở `[java.base/]` khi bạn **cố tình trỏ tới module**. Trong trường hợp một module/package/class có tên có thể gây nhầm, **dấu `/` giúp biểu đạt đích là module** theo cú pháp tham chiếu Javadoc. Module link thường dẫn tới **module summary**; package link tới **package summary**.

### 4.4. Field, enum constant và method

```java
/// - Field: [Integer#MAX_VALUE]
/// - Enum constant: [java.time.DayOfWeek#MONDAY]
/// - Method không tham số: [String#isBlank()]
/// - Method có tham số: [String#valueOf(int)]
/// - Method trong class hiện tại: [#calculate(int)]
```

**`#` là dấu phân cách member của Javadoc**, không có nghĩa là Markdown heading ở đây. Nếu đang ở class có `calculate(int)`, `[#calculate(int)]` là tham chiếu hợp lệ tới member của chính class. Nếu không có member đó, doclet sẽ không thể giải quyết reference.

### 4.5. Constructor và method overload

Một API có thể khai báo hai phương thức cùng tên:

```java
/// [#parse(String)] xử lý dạng đơn giản.
/// [#parse(String,int)] áp dụng giới hạn kích thước.
public final class ParserGuide {
    /// Parse dạng mặc định.
    /// @param raw đầu vào
    /// @return chuỗi sau xử lý
    public String parse(String raw) { return raw; }

    /// Parse với giới hạn.
    /// @param raw đầu vào
    /// @param limit giới hạn
    /// @return chuỗi sau xử lý
    public String parse(String raw, int limit) { return raw; }
}
```

Hai `[#parse(...)]` trỏ tới **hai declarations khác nhau**. **Không dựa vào `[#parse]` khi có overload** và cần xác định đúng một phương thức; ghi signature là cách ổn định hơn. Với constructor, reference thường có dạng `[ClassName#ClassName(Type)]` khi mục tiêu là một constructor cụ thể.

### 4.6. Tổng hợp cú pháp tham chiếu

| Muốn trỏ tới | Mẫu `///` | Ý nghĩa |
|---|---|---|
| Module | `[java.base/]` | Trang module `java.base`. |
| Package | `[java.util]` | Trang package `java.util`. |
| Class | `[String]` hoặc `[java.lang.String]` | Trang declaration của `String`. |
| Nested type | `[java.util.Map.Entry]` | Trang kiểu lồng. |
| Field | `[Integer#MAX_VALUE]` | Field `MAX_VALUE`. |
| Enum constant | `[java.time.DayOfWeek#MONDAY]` | Hằng enum `MONDAY`. |
| Method không tham số | `[String#isBlank()]` | Method với parameter list rỗng. |
| Overloaded method | `[String#valueOf(int)]` | Đúng overload nhận `int`. |
| Member của class hiện tại | `[#calculate(int)]` | Member được suy ra theo ngữ cảnh khai báo. |
| Constructor | `[Parser#Parser(String)]` | Constructor đúng signature khi declaration tương ứng tồn tại. |
| Heading anchor Javadoc | `[phần riêng][Type##fragment-id]` | Fragment trong trang tài liệu của type. |

**Cú pháp là Java symbol reference, không phải reflection expression**: bạn không gọi method, không load class và không thực thi code khi sinh tài liệu. Standard doclet chỉ tra **biểu tượng chương trình và metadata tài liệu**, rồi tạo hyperlinks trong HTML.

## 5. Tham chiếu Java có văn bản hiển thị riêng

Trong tài liệu API tiếng Việt, rất thường muốn link đúng một symbol nhưng **hiển thị một câu tự nhiên** thay vì hiển thị tên class/method.

### 5.1. `[mô tả][JavaReference]`

```java
/// Hãy dùng [danh sách không thay đổi được][java.util.List]
/// và kiểm tra [chuỗi có rỗng hay không][String#isBlank()].
```

Nội dung:

- **Text giữa cặp ngoặc thứ nhất** là **nhãn nhìn thấy trên trang web**.
- **Đích ở cặp ngoặc thứ hai** là **Java program-element reference**.
- Standard doclet liên kết tới **declaration Java**, tương đương mục đích của `{@linkplain ...}`.
- Nhãn nhìn thấy thường dùng **font thường**. Muốn chỉ một phần trong nhãn hiển thị bằng monospace, thêm **code span**.

Ví dụ pha trộn chữ tự nhiên và code font:

```java
/// Đọc [phương thức `isBlank()`][String#isBlank()]
/// trước khi xử lý đầu vào.
```

Ở dạng trên, khi thay các ký hiệu ` thành backticks thật, code span `isBlank()` nằm **trong nhãn hiển thị** của Markdown link; phần mô tả vẫn có thể dùng font thường.

### 5.2. Tên Java ngắn hay tên đầy đủ?

```java
import java.util.List;

/// [List] là đủ ngắn khi import không gây mơ hồ.
/// [java.util.List] rõ đích khi viết tài liệu cho người ngoài module.
/// [các phần tử][java.util.List] dễ hiểu hơn khi viết câu văn dài.
```

**Quy tắc thực hành:** dùng **fully qualified names** khi có nguy cơ trùng tên, khi tài liệu được tái cấu trúc sang package khác hoặc khi muốn link **không phụ thuộc import**. Dùng simple name khi đã được resolve rõ và làm source dễ đọc.

### 5.3. Markdown link label khác biệt với Java type label

Hai ví dụ:

```java
/// [Tài liệu `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
/// [Tài liệu `List`][java.util.List]
```

Đều có thể hiển thị giống nhau nhưng hoạt động rất khác:

- Câu đầu **hardcode trang HTML của một JDK cụ thể**. Nếu docs được xuất bản cho JDK khác, link vẫn trỏ về Java 25 trừ khi bạn tự sửa.
- Câu sau **trỏ tới Java symbol**. Standard doclet tự quyết định destination dựa vào module/package, tài liệu đang sinh và cấu hình liên kết Javadoc; tính bảo trì thường tốt hơn.

**Không nên nhầm “có URL dẫn tới trang API” với “đã tham chiếu Java element”.** Một URL HTML có thể mở được nhưng không xác minh overload, tính hiện diện của member hay module resolution.

### 5.4. So sánh font hiển thị

| Cú pháp | Đích | Thường hiển thị |
|---|---|---|
| `[String]` | Java class `String` | `String` theo monospace. |
| `[String][]` | Java class `String` | `String` theo monospace. |
| `[xử lý chuỗi][String]` | Java class `String` | “xử lý chuỗi” theo font thường. |
| ``[`String`][String]`` | Java class `String` | `String` bằng monospace do tác giả đặt trong code span. |
| `[String](https://example.org/)` | URI web | “String” theo cách render Markdown thông thường, không phải class reference. |
| ``[String]`` | Không có đích | Text literal dạng code; **không click được**. |

Font chỉ giúp người đọc hiểu ý định; **không phải phép kiểm tra đích liên kết**. Khi review, xem **HTML generated `href`** thay vì chỉ nhìn chữ có màu xanh hay không.

## 6. So sánh với `{@link}`, `{@linkplain}` và `@see`

Markdown link tới Java element **không xóa** các Javadoc tags có trước Java 23. Chúng vẫn hợp lệ trong `///` và `/** ... */`; điều thay đổi là có thêm cách diễn đạt **gọn hơn, gần với Markdown**.

### 6.1. Hai cách viết link kiểu monospace

```java
/// Có thể dùng [String#isBlank()] cho input validation.
/// Có thể dùng {@link String#isBlank()} cho input validation.
```

Với ngữ cảnh đầy đủ, cả hai hướng đến **cùng member Java**. Dạng `[String#isBlank()]` đọc gần với Markdown, còn `{@link ...}` hợp với codebase đang dùng Javadoc tags truyền thống.

### 6.2. Hai cách viết link kiểu plain text

```java
/// Xem [hàm kiểm tra chuỗi trống][String#isBlank()].
/// Xem {@linkplain String#isBlank() hàm kiểm tra chuỗi trống}.
```

Hai cách này có **mô tả được tác giả chọn** và thường hiển thị bằng font chữ thường. Nếu muốn tên method trong mô tả là monospace, dùng:

```java
/// Xem [`isBlank()` trả về boolean][String#isBlank()].
```

### 6.3. Khi nào dùng `@see`?

`@see` là một **block tag** Javadoc: nó thường tạo entry trong **See Also**, không phải liên kết inline ngay giữa câu văn như Markdown link:

```java
/// Phương thức kiểm tra nội dung.
///
/// @see String#isBlank()
/// @see java.util.List
```

Vì vậy:

- Viết **`[String#isBlank()]`** hoặc `{@link ...}` khi muốn người đọc click **ngay trong lời giải thích**.
- Viết **`@see String#isBlank()`** khi muốn danh sách tài liệu tham khảo trong **See Also**.
- Có thể dùng **cả hai** nếu có giá trị điều hướng rõ; đừng lặp trùng nhiều lần chỉ để tài liệu “nhiều link”.

### 6.4. Bảng ánh xạ ngữ nghĩa

| Dạng Javadoc Markdown | Dạng Javadoc tag gần tương đương | Link ở đâu? |
|---|---|---|
| `[java.util.List]` | `{@link java.util.List}` | Inline, text Java monospace. |
| `[java.util.List][]` | `{@link java.util.List}` | Inline, text Java monospace. |
| `[một danh sách][java.util.List]` | `{@linkplain java.util.List một danh sách}` | Inline, text thông thường. |
| ``[`một danh sách`][java.util.List]`` | `{@link java.util.List một danh sách}` về ý nghĩa link/code label | Inline, nhãn monospace do code span. |
| `[Hướng dẫn](https://openjdk.org/jeps/467)` | Không có Java element; dùng URL/HTML link thích hợp | Inline, đích URI. |
| `@see java.util.List` | Chính nó | Mục See Also, không phải inline body. |
| ``java.util.List`` | `{@code java.util.List}` | **Không tạo link**. |

Sự tương đương ở đây là **ngữ nghĩa destination và cách hiển thị chủ đạo**, không hứa **HTML byte-for-byte giống nhau** giữa Markdown renderer và Javadoc tag renderer. Kiểm tra output thật nếu hệ thống CSS/site theme có yêu cầu đặc biệt.

### 6.5. Literal text khác link

Code span:

```java
/// Viết `[String]` khi hướng dẫn cú pháp liên kết.
/// Viết [String] khi thực sự muốn trỏ tới class String.
```

Dòng đầu **hiển thị dấu ngoặc vuông như text**, không resolve Java reference. Dòng thứ hai tạo Java element link. Tương tự, trong một **fenced code block**:

```java
/// ~~~text
/// [String]
/// [String#isBlank()]
/// ~~~
```

hai dòng ngoặc vuông cũng là **ví dụ literal**, không phải links đã render. Điều này rất quan trọng khi soạn tutorial về chính cú pháp Javadoc: muốn người đọc copy `[Class#method()]` thì đặt trong code span/fence, muốn clickable thì đặt ngoài literal context.

## 7. Java reference resolution: imports, overload và tên trùng

### 7.1. JavaDoc tra symbol theo ngữ cảnh Java

Tham chiếu `[List]` không được hiểu bằng cách đoán xem file HTML tên `List.html` ở thư mục nào. Doclet sử dụng **cú pháp tham chiếu phần tử Java**, xét **package/class hiện tại, các import liên quan và cấu trúc program elements**.

```java
package example.docs;

import java.util.List;

/// Tham chiếu ngắn [List] trỏ tới java.util.List.
/// Viết [java.util.List] khi muốn rõ package.
public class ImportGuide { }
```

Nếu sau này dự án tự thêm một class khác cũng có simple name `List` hoặc thay imports, `[List]` có thể trở nên **khó đọc, mơ hồ hoặc trỏ nhầm mục tiêu**. Với tài liệu dùng làm contract public API, cân nhắc **fully qualified reference**.

### 7.2. Member trong class hiện tại

```java
/// Xem [#calculate(int)] để biết cách tính.
public final class Calculator {
    /// Tính bình phương.
    /// @param value số cần tính
    /// @return bình phương
    public int calculate(int value) { return value * value; }
}
```

`[#calculate(int)]` có nghĩa tìm member trong **Calculator**. Nếu bạn di chuyển đoạn comment tới class khác, reference có thể không còn đúng; trong trường hợp docs tái sử dụng, viết `[Calculator#calculate(int)]` rõ ràng hơn.

### 7.3. Overloads cần parameter signature

Giả sử:

```java
public static String valueOf(int number);
public static String valueOf(Object value);
```

Hai khai báo trên chỉ là **hình dạng API minh họa**, không phải file Java được biên dịch độc lập vì thiếu phần thân. Để trỏ đúng:

```java
/// [String#valueOf(int)] có overload nhận primitive int.
/// [String#valueOf(Object)] có overload nhận Object.
```

**Không tự đoán anchor URL**. Đưa signature vào Java reference và để Javadoc resolve. Nếu thay method signatures, CI documentation generation nên phát hiện những reference không còn hợp lệ.

### 7.4. Tham số array: thoát dấu ngoặc vuông

Trong **Markdown reference link**, dấu `[` và `]` có ý nghĩa cú pháp, nên khi một Java method nhận **array parameter** phải **escape dấu ngoặc vuông** trong tên kiểu tham số:

```java
/// Chuyển char array với [String#copyValueOf(char\[\])].
/// Mô tả khác: [copy ký tự][String#copyValueOf(char\[\])].
```

Giải thích từng bước:

1. `String#copyValueOf(char[])` là **Java reference** muốn biểu đạt.
2. Markdown phải thấy dấu ngoặc vuông của parameter type là **literal**, nên viết `char\[\]` trong source `///`.
3. Dùng `[String#copyValueOf(char\[\])]` hoặc `[mô tả][String#copyValueOf(char\[\])]`.
4. Trong **HTML kết quả**, destination được Javadoc xây từ method và type signature, không chứa các backslashes làm ký tự phương thức Java.

**Đừng chuyển thành `String#copyValueOf(char[])` nằm trong Markdown square brackets mà bỏ escapes** và mong mọi renderer sẽ đọc đúng. Chính Oracle đưa đây là trường hợp cần escape theo CommonMark.

### 7.5. Phân biệt Java `#` với Markdown `#`

| Cách viết | Trình xử lý | Đích |
|---|---|---|
| `[#calculate(int)]` | Javadoc reference resolution | Method trong class ngữ cảnh. |
| `[Calculator#calculate(int)]` | Javadoc reference resolution | Method trong `Calculator`. |
| `[Mục A](#section-a)` | Markdown URI link | Fragment `section-a` trên trang hiện tại. |
| `[Mục A][Calculator##section-a]` | Javadoc fragment reference | Anchor `section-a` trên trang `Calculator`. |

Đặc biệt **`##` trong Java reference** mang ý nghĩa **URI fragment trong trang tài liệu của phần tử Java**, không phải “hai headings Markdown cấp 2”. Xem chi tiết ở mục 9.

## 8. Quy tắc ưu tiên của Markdown reference definitions

Đây là phần **dễ nhầm nhất** khi kết hợp CommonMark với Javadoc extension.

### 8.1. Không có explicit URI definition → thử Java symbol

```java
/// Xem [String] khi làm việc với text.
public class AutoRefGuide { }
```

Nếu không có định nghĩa `[String]: ...` và phần tử `String` có thể resolve, đây là **Java element link**. Doclet tự tạo link theo Java semantics.

### 8.2. Có explicit `[label]: URI` → dùng URI

```java
/// Đây là [String] theo cách diễn giải của tác giả.
///
/// [String]: https://example.org/language-notes
public class ExplicitRefGuide { }
```

Trong **cùng phần tài liệu hợp lệ**, `[String]: URI` là **định nghĩa Markdown reference rõ ràng**, nên `[String]` bây giờ dùng **URI**, **không** được ngầm giải quyết thành `java.lang.String`.

**Rủi ro:** đặt tên Markdown reference label trùng với Java class phổ biến (ví dụ `String`, `List`, `Map`) có thể làm người đọc **nghĩ nhầm là API link**. Để tránh, dùng labels mang nghĩa URL như `oracle-guide`, `design-note`, `project-readme`.

### 8.3. Labels phải nằm trong cùng comment và cùng phần hợp lệ

Standard doclet **không cho reference label của Markdown link tùy ý trỏ tới định nghĩa ở comment khác**. Hơn nữa, một documentation comment được chia thành **main description** và các vùng **inline/block tag**. Một **reference URI label được định nghĩa rõ** phải nằm **trong cùng phần** mà reference đó được dùng.

**Ví dụ đúng:**

```java
/// Đọc [hướng dẫn][guide] về Javadoc Markdown.
///
/// [guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
///
/// @see java.lang.String
public class SamePartRefGuide { }
```

`[guide]` được định nghĩa trong **main description**, nơi `[hướng dẫn][guide]` cũng nằm. **Không** chuyển dòng `[guide]: ...` sang một `@param`/`@return` và giả định link ở main description vẫn dùng được.

### 8.4. Ngoại lệ quan trọng ở câu đầu tiên

Theo **JavaDoc Documentation Comment Specification**, không dùng **reference link trong câu tóm tắt đầu tiên** nếu nó phụ thuộc vào **user-defined Markdown reference definition nằm ở nơi khác trong comment**. Trong trường hợp cần URI ngay ở câu đầu, dùng **inline URI link**:

```java
/// Xem [tài liệu Oracle](https://docs.oracle.com/en/java/javase/25/javadoc/)
/// để hiểu cách sinh HTML API.
public class FirstSentenceGuide { }
```

Sau câu đầu, có thể dùng `[mô tả][guide]` với định nghĩa `[guide]: URI` trong cùng phần comment. **Reference link ngầm tới Java element** như `[String]` không phải trường hợp “user-defined link reference definition” vừa nói; đó là cơ chế Javadoc program element.

### 8.5. Nhãn trông như Java reference nhưng không resolve

```java
/// Xem [ClassDoesNotExist#missing()].
public class BadJavaRefGuide { }
```

Vì nhãn có dạng **Java program-element reference** và **không có explicit URI definition**, standard doclet sẽ cố resolve, rồi **báo lỗi khi không có phần tử tương ứng**. Điều này **khác** với một Markdown URI link `[title](https://example.org/)`: Javadoc không thể dựa vào Java symbol table để biết URL ngoài sẽ còn hoạt động về sau.

**Không phải mọi chuỗi Markdown sai đều làm `javadoc` báo lỗi**: CommonMark có thể cho một cấu trúc không được nhận diện hiển thị như plain text. Do đó cần **cả kiểm tra doclet diagnostics và kiểm tra HTML hiển thị thực tế**.

## 9. Link tới heading, fragment và trang tài liệu được sinh ra

Markdown link tới một heading của trang hiện tại và Javadoc reference tới fragment của một Java element **cùng có `#` trong cú pháp**, nhưng đi qua **hai cơ chế khác nhau**.

### 9.1. Markdown link cùng trang bằng `#fragment`

```java
/// [Đi xuống mục hướng dẫn](#usage-guide).
///
/// ## Usage guide
///
/// Các ví dụ ở đây dùng [String].
public class HeadingLinks { }
```

Ở trên:

- `[Đi xuống mục hướng dẫn](#usage-guide)` là **Markdown inline URI link**.
- `usage-guide` là fragment trên **chính trang hiện tại**, thường được doclet tạo từ heading `Usage guide` theo quy tắc heading IDs.
- Nếu bạn đổi tên heading, fragment có thể đổi; hãy **kiểm tra `id` thực tế trong HTML**.

### 9.2. Tham chiếu Javadoc bằng `##fragment`

Oracle Javadoc hỗ trợ một dạng **Java reference tới fragment**:

```java
/// [Đến phần Usage guide][HeadingLinks##usage-guide].
```

Ý nghĩa:

1. Doclet tìm **program element `HeadingLinks`**.
2. Doclet trỏ tới **trang HTML tương ứng**.
3. `##usage-guide` chỉ **fragment `usage-guide` trên trang đó**.

Ưu điểm là **không hardcode tên file HTML và đường dẫn thư mục**. `[HeadingLinks##usage-guide]` liên kết tới fragment nhưng **không xác minh bằng Java symbol table rằng fragment do bạn tự tạo luôn tồn tại**; bạn vẫn cần kiểm tra ID/HTML sau build, đặc biệt khi đổi heading.

### 9.3. Khi nào dùng dạng nào?

| Bạn cần | Cú pháp | Rủi ro cần kiểm tra |
|---|---|---|
| Mục trong **cùng trang** | `[phần hướng dẫn](#usage-guide)` | `id` có khớp HTML sinh ra không. |
| Heading trong tài liệu **class khác** | `[hướng dẫn][HeadingLinks##usage-guide]` | Class tồn tại và fragment có thật. |
| **Method** Java | `[HeadingLinks#methodName()]` | Method/signature tồn tại. |
| **Trang web ngoài** | `[guide](https://docs.example.org/)` | URL còn sống, SSL, redirect, version. |
| **File trong doc-files** | `[hướng dẫn](doc-files/usage.md)` | File được xuất bản và relative path đúng. |

**Lưu ý về tiêu đề:** Với Markdown `///`, có thể dùng heading `#`/`##` theo mức logic rồi để standard doclet điều chỉnh mức HTML phù hợp. Không áp quy tắc heading HTML `<h4>` dành cho member docs một cách máy móc vào Markdown source. Tuy vậy, **anchor `id` vẫn phải được kiểm tra trên HTML đầu ra** khi bạn tạo liên kết fragment.

## 10. Ví dụ Java hoàn chỉnh: cả URI link và Java element link trong một class

Đây là bài thực hành chính. Tạo tệp **`src/sample/docs/LinkGuide.java`** trong thư mục thực hành; biên dịch bằng **JDK 25 LTS trở lên**. Tệp minh họa đồng thời:

- Markdown URL trực tiếp và URL định nghĩa bằng reference label.
- Shortcut Java references, link có nhãn, module/package/class/member.
- Method overload, field, tham số array cần escape.
- Link tới heading bằng `##fragment`.
- Code span chứa cú pháp link nhưng không tạo hyperlink.
- `{@link}`, `{@linkplain}`, `@see` và các block tags.

### 10.1. Mã nguồn đầy đủ: `LinkGuide.java`

```java
package sample.docs;

import java.util.List;

/// Hướng dẫn các liên kết API dựa trên [List] và [String].
///
/// ## Link targets
///
/// **Markdown URI links:**
///
/// - [JEP 467](https://openjdk.org/jeps/467)
/// - [Hướng dẫn Oracle][oracle-guide]
///
/// **Java element references:**
///
/// - Module: [java.base/]
/// - Package: [java.util]
/// - Class: [java.util.List]
/// - Field: [LinkGuide#DEFAULT_LIMIT]
/// - Method: [String#isBlank()]
/// - Method overload 1: [#parse(String)]
/// - Method overload 2: [#parse(String,int)]
/// - Method có array: [String#copyValueOf(char\[\])]
///
/// **Java element link có text riêng:**
///
/// - [hàm parse với giới hạn][#parse(String,int)]
/// - [`parse` dạng đơn giản][#parse(String)]
/// - [đến heading của trang này][LinkGuide##link-targets]
///
/// **Các Javadoc inline tags còn hợp lệ:**
///
/// - {@link String#isBlank()}
/// - {@linkplain String#isBlank() phép kiểm tra chuỗi rỗng}
///
/// **Chỉ là literal:** `[String]` không tạo hyperlink.
///
/// [oracle-guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
///
/// @see String#length()
/// @see java.util.List
public final class LinkGuide {

    /// Giới hạn độ dài mặc định của dữ liệu được parse.
    public static final int DEFAULT_LIMIT = 32;

    private LinkGuide() { }

    /// Phân tích chuỗi với giới hạn mặc định.
    ///
    /// Dùng [#parse(String,int)] khi muốn tự chọn giới hạn.
    ///
    /// @param raw nội dung đầu vào, không được trống
    /// @return giá trị được giữ trong [Entry]
    /// @throws IllegalArgumentException nếu input không hợp lệ
    public static Entry parse(String raw) {
        return parse(raw, DEFAULT_LIMIT);
    }

    /// Phân tích chuỗi với giới hạn kích thước cho trước.
    ///
    /// Sử dụng [String#strip()] trước khi kiểm tra dữ liệu.
    ///
    /// @param raw nội dung đầu vào
    /// @param limit số ký tự tối đa sau khi loại khoảng trắng hai đầu
    /// @return kết quả [Entry] mới
    /// @throws IllegalArgumentException nếu input hoặc limit không hợp lệ
    public static Entry parse(String raw, int limit) {
        if (raw == null || limit < 1) {
            throw new IllegalArgumentException("Invalid input");
        }
        String cleaned = raw.strip();
        if (cleaned.isEmpty() || cleaned.length() > limit) {
            throw new IllegalArgumentException("Invalid length");
        }
        return new Entry(cleaned);
    }

    /// Một kết quả đã kiểm tra nội dung đầu vào.
    ///
    /// @param value dữ liệu đã được loại khoảng trắng ở hai đầu
    public record Entry(String value) { }

    /// Điểm vào để chạy smoke test tại console.
    ///
    /// @param args không sử dụng
    public static void main(String[] args) {
        Entry entry = parse("  demo  ");
        System.out.println(List.of(entry));
    }
}
```

**Vì sao dùng `List` trong source?** `import java.util.List;` vừa giúp tham chiếu `[List]` được resolve bằng simple name, vừa được dùng trong `main` để tạo output. Ngoài ra, `Entry` là record public nested trong class; các links `[Entry]` sẽ dẫn tới declaration được sinh tài liệu nếu doclet bao gồm kiểu đó.

**Vì sao giữ reference definition `[oracle-guide]: ...` trong phần main description?** Vì nó phục vụ `[Hướng dẫn Oracle][oracle-guide]` trong cùng phần chính của comment, trước `@see`; không dựa vào label ở một comment hay block tag khác.

### 10.2. Biên dịch, chạy và sinh Javadoc

**Bash (Linux/macOS) hoặc PowerShell (Windows)**, chạy từ thư mục chứa `src/`:

```bash
java -version
javac -version
javadoc --version

javac --release 25 -d out src/sample/docs/LinkGuide.java
java -cp out sample.docs.LinkGuide

javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror \
    -d api-docs src/sample/docs/LinkGuide.java
```

**PowerShell** (không dùng ký tự `\` để nối dòng kiểu Bash):

```powershell
java -version
javac --release 25 -d out src/sample/docs/LinkGuide.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

java -cp out sample.docs.LinkGuide
if ($LASTEXITCODE -ne 0) { throw "java failed" }

javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror -d api-docs src/sample/docs/LinkGuide.java
if ($LASTEXITCODE -ne 0) { throw "javadoc failed" }
```

**Điều kiện:** các lệnh `javac --release 25` trên yêu cầu **javac thuộc JDK 25 hoặc mới hơn có hỗ trợ target 25**, nhưng người học nên ưu tiên **JDK 25** cho môi trường đầu tiên. Nếu dùng JDK 27 để sinh docs, standard doclet/HTML/Java platform docs cũng tương ứng **JDK 27**, và nên kiểm tra output theo chính bản đó. Không cần `--enable-preview` cho `///` và các links từ JDK 23 trở lên.

Đầu ra của chương trình khi gọi `main`:

```text
[Entry[value=demo]]
```

Tài liệu dự kiến sinh thành các tệp HTML, trong đó có:

```text
api-docs/
  index.html
  sample/docs/LinkGuide.html
  sample/docs/LinkGuide.Entry.html
  ...
```

**`api-docs` là thư mục output của lệnh người học chạy**, không phải file Worker tạo trong repository bài học. Tên những file auxiliary khác và chi tiết HTML có thể thay đổi theo bản JDK. Người học nên mở **`api-docs/sample/docs/LinkGuide.html`** trước.

### 10.3. Có cần tải tài liệu Java API từ Internet không?

Ví dụ mặc định không thêm `-link` để **không phụ thuộc mạng Internet lúc sinh docs**. Tuy nhiên, để thực sự có hyperlinks đi tới **JDK platform API được tài liệu hóa bên ngoài** (như `String`, `List` hoặc `java.base/`), bạn nên tạo docs với **platform external links** thích hợp cho phiên bản JDK:

```bash
javadoc -encoding UTF-8 -charset UTF-8 -Xdoclint:all -Werror \
    -link https://docs.oracle.com/en/java/javase/25/docs/api/ \
    -d api-docs-linked src/sample/docs/LinkGuide.java
```

Lệnh `-link` khai báo **external API documentation**, khác với `[Tài liệu Oracle](https://...)` trong comment. Nếu môi trường CI không có Internet, dùng `-linkoffline` với dữ liệu tài liệu external đã chuẩn bị/cached theo quy trình của đội; **không giả định `-link` online luôn hoạt động**. Các Java references tới **các member do chính dự án đang generate** (như `[#parse(String)]`) không cần URL ngoài.

**Kết quả hiển thị có thể khác giữa các cấu hình `-link`, bản JDK và phạm vi types được sinh docs**, nhưng link vẫn là **Java reference** trong source: tác giả không phải tự ghi URL cho từng method.

### 10.4. Các hyperlink cần tự kiểm tra trong HTML

| Nội dung trên trang `LinkGuide.html` | Đích mong đợi | Vì sao? |
|---|---|---|
| “JEP 467” | `https://openjdk.org/jeps/467` | Markdown URI link. |
| “Hướng dẫn Oracle” | Oracle `using-markdown-documentation-comments.html` | Markdown reference URL đã được định nghĩa. |
| “List” | Tài liệu Java API cho `java.util.List` | Java element reference, theo `-link`/platform docs. |
| “Method overload 1” | `parse(String)` trong `LinkGuide` | Java reference resolve đúng signature. |
| “Method overload 2” | `parse(String,int)` trong `LinkGuide` | Khác overload 1, không cùng anchor. |
| “Field” | `DEFAULT_LIMIT` trong `LinkGuide` | Java field reference. |
| “đến heading của trang này” | `LinkGuide.html` fragment `link-targets` | `##fragment` trong Java element reference. |
| “Chỉ là literal: `[String]`” | **Không có `href` riêng cho `[String]`** | Code span không parse thành link. |
| “See Also” | Các API `String#length()`, `java.util.List` | `@see` block tags, không lặp inline link trong body. |

**Điểm nghiệm thu:** HTML có đúng **hai overload targets khác nhau**, URI links trỏ tới đúng website, Java links trỏ tới đúng element và literal code span **không tự trở thành hyperlink**. Đừng chỉ dựa vào việc `javadoc` trả exit code 0.

## 11. Link tới phần tử Java của thư viện khác và Java Platform API

Một thư viện nội bộ thường sinh Javadoc **chỉ cho API của chính mình**, nhưng có thể muốn liên kết tới:

1. Các declarations của dự án đang được `javadoc` xử lý.
2. Các declarations từ **dependency** hoặc một **JDK module** không nằm trong tập files được xuất ra.
3. Các hướng dẫn **không phải Java API** như OpenJDK JEP, tài liệu công ty, RFC.

Ba mục tiêu này dùng **cơ chế khác nhau**.

### 11.1. Declaration trong cùng lần generate

```java
/// [#parse(String)] dẫn tới method trong class hiện tại.
/// [LinkGuide.Entry] dẫn tới record nested đã được document.
```

Ở đây, Javadoc có thể tạo link đến các trang và anchors **chính nó sinh ra**. **Không cần** người viết biết thư mục HTML, tên trang hay anchor được đặt theo quy tắc nào của doclet.

Vì vậy khi refactor code:

- Nếu di chuyển `parse`, cập nhật `[#parse(String)]` sang reference đến vị trí mới.
- Nếu đổi tên method/đổi signature, tài liệu cần được kiểm tra lại; references cũ có thể lỗi.
- Nếu class trở thành non-public hoặc bị loại khỏi phạm vi docs, **đích có thể không có trang HTML công khai** dù code còn compile.

### 11.2. Declaration trong docs của dependency/JDK

Ví dụ:

```java
/// Trả về một [java.util.List] dữ liệu.
/// Chi tiết tính độ dài trong [String#length()].
```

Trong project chỉ generate class riêng, `java.util.List` và `String` thường được link tới **documentation của Java Platform**. Để điều khiển destination tới một **bộ docs bên ngoài**, standard doclet có các option:

| Option `javadoc` | Mục đích | Điều kiện |
|---|---|---|
| `-link URL` | Đăng ký **API docs external** qua URL/path và metadata của nó. | Truy cập tới tài liệu/metadata external phù hợp khi generate. |
| `-linkoffline URL PATH` | Đăng ký URL hiển thị nhưng dùng **local metadata** của API external để resolve. | Cần chuẩn bị metadata tài liệu external đúng phiên bản. |
| `-d OUTPUT` | Chọn nơi xuất HTML của docs đang generate. | Không làm các trang external tự được download vào OUTPUT. |
| `-Xdoclint:all` | Bật kiểm tra rộng hơn cho Javadoc comments. | Không thay link checker cho website ngoài. |
| `-Werror` | Xem warnings của `javadoc` là lỗi build. | Không phát hiện mọi URL chết hoặc fragment thiếu. |

**Quan trọng:** `-link` **không phải** URI target của riêng một link trong comment, mà là **cấu hình cho toàn bộ API documentation generation**. Nếu bạn viết `[String]`, doclet vẫn cần giải quyết symbol `String`, sau đó mới quyết định link đến đâu theo cấu hình.

Khi muốn có **một link cố định đến một trang hướng dẫn** (không phải một Java declaration), hãy chọn Markdown `[Hướng dẫn](https://...)` chứ không dùng `-link` để làm việc đó.

### 11.3. Chỉ biết URL không có nghĩa symbol tồn tại

Ví dụ:

```java
/// [Hướng dẫn List](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
```

Lệnh `javadoc` có thể tạo HTML với link này ngay cả khi:

- Website ngoài đang trả **404**.
- URL là **JDK version cũ**, không đúng API mà project cần hỗ trợ.
- Người viết thực tế muốn `List#of(E...)` nhưng link chỉ dẫn tới class `List`.

Trái lại:

```java
/// [java.util.List#of()]
```

được phân tích như **Java member reference** và có thể resolve chính overload không tham số của `List.of` khi symbol hiện diện. Nếu muốn overload nhận số lượng/kiểu tham số cụ thể, cần ghi signature đúng, không suy đoán từ tên method.

### 11.4. Multi-module và JPMS

Với dự án dùng Java Platform Module System, Javadoc references có thể mang **tên module** ở phía trước:

```java
/// [java.base/java.lang.String]
/// [java.base/java.util.List]
/// [java.base/]
```

Khi sinh tài liệu đa module:

- Dùng module name khi cần xác định rõ **module owner** hoặc tránh mơ hồ.
- Trỏ tới class/package được **export/visible** theo cấu hình tài liệu, không giả định tài liệu public cho mọi internal package.
- Lập **module-path/class-path/source-path** tương thích với cách dự án build, rồi dùng `javadoc` trên đúng source/module inputs.
- Không lẫn **`module/Type`** trong Java reference với một **file path `module/Type.html`** do tác giả tự đoán.

**Hợp đồng public API quan trọng hơn link “có màu xanh”.** Nếu không tìm thấy symbol vì dependency bị thiếu khỏi classpath/module-path hoặc không được export, sửa **cấu hình build và reference đúng**; đừng thay bằng một URL giả để né diagnostic.

## 12. Chẩn đoán link sai: đọc diagnostic và HTML output

### 12.1. Không phải mọi lỗi đều giống nhau

| Hiện tượng | Nhóm nguyên nhân | Cách xử lý |
|---|---|---|
| `[String]` hiện thành chữ không click trong README | README dùng Markdown thường, **không có Javadoc element extension**. | Trong README dùng URL thực hoặc reference URI definition. |
| `[List]` trong Javadoc không trỏ đúng class | Thiếu import, tên trùng, package/module context khác. | Ghi `[java.util.List]` và kiểm tra source/imports. |
| `[Class#method()]` báo reference lỗi | Method không tồn tại, overload khác, class không visible. | Dùng đúng qualified name và signature theo source hiện hành. |
| `[String#copyValueOf(char[])]` bị parser hiểu sai | Dấu `[ ]` trong parameter array chưa escape. | Viết `[String#copyValueOf(char\[\])]`. |
| `[oracle-guide]` không sinh link như mong muốn | Nhãn thiếu definition trong cùng phần comment. | Dùng `[text](URI)` hoặc `[text][oracle-guide]` + `[oracle-guide]: URI` đúng scope. |
| `[String]` bất ngờ trỏ tới website thay vì class | Trong comment có `[String]: https://...` rõ ràng. | Đổi reference URI label thành `java-doc-guide` và dùng `[String]` cho class. |
| Link Java platform trỏ về JDK không mong muốn | External docs `-link` đang chọn release sai. | Pin URL docs theo JDK supported, kiểm tra generated href. |
| Link tới heading báo 404/không cuộn | `#fragment` hay `##fragment` sai hoặc heading đổi. | Mở HTML, kiểm tra `id` rồi cập nhật reference. |
| Trong code fence `[String]` không click được | Đây là **literal code**, behavior đúng. | Đặt link ngoài code span/fence nếu muốn hyperlink thật. |
| URL website trong Markdown bị hỏng | Website đổi host/path hoặc network lỗi. | Chạy external link checker riêng, review URL/redirect policy. |
| `javadoc` chạy exit 0 nhưng HTML không đúng | Markdown sai có thể render thành plain text, hoặc fragment không tồn tại. | **Review HTML** và kiểm tra link output bằng test phù hợp. |

### 12.2. Bài thử âm tính: Java element không tồn tại

Tạo **`BrokenJavaLink.java` trong thư mục thí nghiệm**:

```java
/// Đoạn này cố ý tham chiếu tới [MissingService#notThere()].
public final class BrokenJavaLink { }
```

Sinh docs:

```bash
javadoc -Xdoclint:all -Werror -d broken-docs BrokenJavaLink.java
```

**Kỳ vọng:** doclet cố resolve Java reference và **báo diagnostic vì không có symbol tương ứng**; với `-Werror` không nên chấp nhận job thành công khi có lỗi liên kết. **Không dùng file cố ý sai này trong bộ docs phát hành.**

**Điểm khác với link URI:** nếu thay comment bằng:

```java
/// Đây là [trang ví dụ](https://example.org/does-not-exist).
public final class ExternalUrlGuide { }
```

`javadoc` có thể tạo hyperlink chứa URI đó mà **không xác thực được URL ngoài thực sự trả HTTP 200**. Đừng dùng `-Werror` làm lời cam kết “mọi external link còn sống”.

### 12.3. Bài thử âm tính: thiếu định nghĩa nhãn Markdown

Ví dụ:

```java
/// Xem [hướng dẫn nội bộ][missing-guide] để biết thêm.
public class MissingUriLabel { }
```

Nếu `[missing-guide]` không có định nghĩa trong cùng phần comment, nó có thể **không tạo link đúng** và xuất ra **literal Markdown text** hoặc diagnostic tùy cấu trúc/nội dung. Vì vậy đây là trường hợp **phải review output**, không suy “cứ có `[...]` là chắc chắn link”.

**Lưu ý:** `[missing-guide]` khác `[MissingService#notThere()]`. Cái thứ nhất là một label Markdown có thể không tương ứng Java reference, cái thứ hai có dạng rõ một Java class/member reference, nên tiêu chuẩn Javadoc quy định lỗi khi không có element.

### 12.4. Kiểm tra generated HTML bằng trình duyệt

Sau khi sinh `api-docs/sample/docs/LinkGuide.html`:

1. Mở file trong **trình duyệt** (hoặc bản docs đã được host trên staging).
2. Hover/click các link **JEP 467**, **Hướng dẫn Oracle**, **List**, **String#isBlank()**, **parse(String)** và **parse(String,int)**.
3. Kiểm tra hai overload dẫn tới **đúng anchors khác nhau**.
4. Với `##link-targets`, xác nhận click đến heading “Link targets”, không chỉ đứng nguyên đầu trang.
5. Với `[String]` được bọc trong code span, xác minh nó là **text literal**.
6. Kiểm tra `See Also` và `@param/@return` của các method.
7. Xem cả phiên bản mobile/accessibility và màu/underline của links để người dùng nhận biết chỗ click.

**Đừng chỉ inspect string `href` bằng một grep đơn giản nếu HTML được minify/escape hoặc format thay đổi theo JDK**. Tìm theo DOM/HTML output hoặc một công cụ link check phù hợp, và giới hạn test vào **destination/semantics**, không buộc CSS hoặc thứ tự attributes phải giống hệt.

### 12.5. Cẩn trọng khi log/đăng công khai diagnostics

Log `javadoc` có thể chứa **đường dẫn source**, package nội bộ, tên module, hostnames nội bộ hoặc URI tài liệu chưa public. Nếu tài liệu được sinh trong CI, hãy quản lý quyền truy cập logs/artifacts; không công bố toàn bộ `-linksource` nếu nó có thể để lộ phần cài đặt private của project.

## 13. Các tình huống thiết kế tài liệu và cách chọn link phù hợp

### 13.1. Tình huống A: document method trả về collection

Bạn đang viết Java library có một API trả về danh sách:

```java
import java.util.List;

/// Lấy các kết quả đã được kiểm tra.
///
/// @return [danh sách][List] kết quả; không bao giờ là `null`
List<String> findResults();
```

**Vì sao chọn `[danh sách][List]`?** Vì `List` là **Java interface**, không phải trang bài viết bất kỳ. Tên type có thể được Javadoc tra thông qua import. Phần `@return` trong `///` vẫn cho phép Markdown và Java element references.

**Không nên làm:**

```java
/// @return [danh sách](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
```

Khi đây là API Java, hardcode URL khiến thư viện **ràng buộc link** với một bản Java cụ thể, mà không tận dụng symbol resolution. URI link vẫn có giá trị nếu thực sự muốn **chỉ rõ** một bản external API docs cụ thể vì yêu cầu tài liệu.

### 13.2. Tình huống B: giải thích method overload

```java
/// Chọn [bản mặc định][#parse(String)]
/// hoặc [bản giới hạn][#parse(String,int)].
```

Trong cùng class, hai links mang **Java reference có signature cụ thể**, nên không phụ thuộc URL fragment do tác giả tự thiết kế. Khi đổi method signature hoặc xóa overload, Javadoc có cơ sở phát hiện reference không hợp lệ.

### 13.3. Tình huống C: dẫn đến một design decision/RFC

```java
/// Các giới hạn được mô tả trong
/// [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
```

**Đây là Markdown URI link đúng mục đích** vì RFC không phải class/method Java. Đừng tạo một Java class “RFC9110” chỉ để sử dụng cú pháp `[RFC9110]`. Phương pháp viết link phải phản ánh **bản chất của tài liệu đích**.

### 13.4. Tình huống D: liên kết cùng trang hoặc trang API khác

```java
/// Đọc [phần Details](#details) nếu đang ở cùng trang.
/// Đọc [phần Details][LinkGuide##details] nếu muốn
/// trỏ tới heading trong trang của class LinkGuide.
```

Ở mẫu này, giả định **heading có anchor `details` thật**. Nếu trang đích **không có fragment đó**, browser sẽ không cuộn tới nội dung mong muốn; Java element reference chỉ giải quyết **đúng trang**, không tạo fragment còn thiếu. Với Javadoc generated HTML, cần kiểm tra ID khi title thay đổi.

### 13.5. Tình huống E: code sample có tên API

```java
/// Dùng [String#isBlank()] để kiểm tra chuỗi.
///
/// Mã ví dụ:
///
/// ~~~java
/// boolean valid = !text.isBlank();
/// // [String#isBlank()] ở đây là literal comment trong code sample.
/// ~~~
```

Đoạn đầu là link API thật; code block chứa **mã nguồn để copy**, không tự tạo hyperlinks. Nếu yêu cầu người đọc click vào một symbol **ngay trong đoạn source đã được render**, Javadoc `{@snippet ...}` có hỗ trợ annotation/markup liên kết phức tạp hơn; đó là **cơ chế khác**, không phải cứ đặt `[String]` trong fenced code block rồi tự có link.

### 13.6. Tình huống F: không muốn một Java name bị tự hiểu là link

Giả sử bạn giải thích cú pháp:

```java
/// Để tạo link tới String, gõ `[String]` trong tài liệu.
/// Còn đây là hyperlink thực: [String].
```

**Code span** là cách đơn giản nhất để biểu đạt **cú pháp** thay vì tạo link. Nếu muốn chỉ nhắc đến một keyword Java mà không cần điều hướng, viết ``String`` thay vì `[String]`.

### 13.7. Quy ước viết docs cho nhóm

Một style guide thực dụng có thể định nghĩa:

| Mục đích | Quy ước đề xuất | Lý do |
|---|---|---|
| Type/member Java trong một câu | `[Class#method(args)]` | Có ngữ nghĩa, tự resolve, monospace. |
| Type/member Java với mô tả tự nhiên | `[text][Class#method(args)]` | Đúng destination, dễ đọc. |
| Tài liệu thiết kế, JEP, RFC | `[text](https://...)` | Đích là URL, không phải program element. |
| URI dùng lại nhiều lần | `[text][guide-id]` và `[guide-id]: URI` | Giảm lặp URL, labels dễ hiểu. |
| Literal code/cú pháp | ``code`` hoặc fenced code block | Tránh tạo link ngoài ý muốn. |
| Tài liệu Java cùng class | `[#method(args)]` khi rõ | Ngắn gọn, doclet resolve theo scope. |
| Tài liệu giữa packages/modules | Fully qualified Java references | Giảm nhầm lẫn khi đổi imports. |
| Tài liệu tới heading | `[text](#fragment)` hoặc `[text][Class##fragment]` | Tùy cùng trang hay trang khác, xác minh IDs. |

**Cân nhắc accessibility:** Tên link như “bấm vào đây” không mô tả đích, gây khó cho screen reader. Ưu tiên **nhãn có nghĩa** như “hướng dẫn Javadoc Markdown”, “method `parse(String,int)`” hoặc “quy tắc giới hạn dữ liệu”. Đừng dùng quá nhiều link trùng nhau trong một đoạn ngắn.

## 14. Tích hợp kiểm tra Javadoc links vào quy trình CI

### 14.1. Gợi ý các lớp kiểm tra

```text
Source *.java có /// comments
             |
             v
     javac --release 25
             |
             v
  javadoc -Xdoclint:all -Werror
             |
             +------> Java symbol references hợp lệ?
             |
             +------> @param/@return/@throws phù hợp?
             |
             v
       HTML đã được sinh
             |
             +------> Đúng href/anchor cho method overloads?
             |
             +------> Markdown labels được render đúng?
             |
             +------> Code spans không tự thành hyperlink?
             |
             +------> Website ngoài còn reachable?
             |
             v
      Review & publish docs
```

**Đừng coi những hộp kiểm này đã được Java tự động thực hiện tất cả**. `javadoc` cung cấp phần generate và kiểm tra Javadoc references; link-checker/DOM tests để xác nhận fragment hoặc URL bên ngoài là **bước bổ sung** do đội phát triển lựa chọn.

### 14.2. Shell command cho một dự án nhỏ

```bash
# Chạy trong thư mục của dự án thực hành sau khi tạo LinkGuide.java.
javac --release 25 -d out src/sample/docs/LinkGuide.java
java -cp out sample.docs.LinkGuide

javadoc -encoding UTF-8 -charset UTF-8 \
    -Xdoclint:all -Werror \
    -d api-docs src/sample/docs/LinkGuide.java
```

**Công cụ JDK phải cùng hệ sinh thái build.** Xác nhận `java -version`, `javac -version`, `javadoc --version` đều tương thích với **JDK 25 baseline**. Đừng để `javac` là JDK 25 nhưng `javadoc` được lấy từ JDK 21 rồi kỳ vọng hiểu `///` đúng.

### 14.3. Tách kiểm tra local references và external references

Một pipeline thực tế có thể chia:

1. **Build local, không network:** kiểm tra Java code, Javadoc comments, internal links/anchors, HTML generation.
2. **Build docs với external API metadata:** khai báo `-link` hoặc `-linkoffline` tới đúng docs version; thử các links Java Platform API.
3. **Link checker định kỳ:** kiểm tra URLs ngoài như `openjdk.org`, RFCs, project docs (xử lý rate limits, redirects và các site chặn bot).
4. **Review khi thay public API:** kiểm tra những Java references bị ảnh hưởng bởi rename, move, overload/remove, module export changes.
5. **Visual/accessibility review:** đủ nhãn link và không dùng code span khi muốn tương tác thật.

Vì một website ngoài có thể trả **429/503 tạm thời** hoặc yêu cầu đăng nhập, link checker nên có **timeout, retry có giới hạn, allowlist và báo cáo hợp lý**, không làm mọi build production thất bại vì sự cố web không liên quan đến source correctness. Với docs nội bộ, không tự chạy link checker bên ngoài tổ chức vào **URL private** nếu không có chính sách cho phép.

### 14.4. Kiểm tra thay đổi JDK

Từ Java 23 lên JDK 25/27, Javadoc Markdown **vẫn là tính năng final**, nhưng standard doclet và output HTML có thể được cải tiến. Khi nâng:

- Sinh lại docs với `javadoc` của JDK target, không tái sử dụng HTML cũ nếu cần API mới.
- Kiểm tra `-link` external platform version (JDK 25 hay 27), class references và module graph.
- Tránh test snapshot HTML **byte-for-byte** nếu mục tiêu chỉ là xác nhận semantics của links; CSS, DOM wrappers, ID styles có thể đổi giữa bản phát hành.
- Dùng `-Xdoclint:all` và một số **DOM/link assertions** ổn định theo project thay vì chỉ grep toàn bộ HTML.
- Nếu docs được xuất qua **custom doclet**, xác nhận doclet ấy có hỗ trợ Markdown extensions của standard doclet; không mặc định mọi renderer có quy tắc giống nhau.

### 14.5. Vấn đề bảo mật và riêng tư khi tạo liên kết

- **Không gửi người dùng tới URL đáng ngờ** bằng một text hiển thị như tên API nổi tiếng; URI links có thể tạo cảm giác giống Java API links, nên review cả label và `href`.
- Không đặt **tokens, session IDs, bearer headers** hoặc API keys trong URL/Markdown link; chúng có thể xuất hiện trong HTML, referrer và access logs.
- Nếu link tới website bên ngoài, ưu tiên **HTTPS**, nguồn chính thức và phiên bản docs rõ.
- Với Javadoc `-linksource`, phải hiểu nó có thể xuất **source code** kèm chi tiết mà bạn không định công khai; không bật cho repository private một cách vô thức.
- Đừng phát hành **package/module names nội bộ** trong docs public chỉ vì copy diagnostics/link fragments. Kiểm tra phạm vi tài liệu công bố.

## 15. Bài tập thực hành và câu hỏi ôn tập

### 15.1. Bài tập A — Phân loại 12 biểu thức liên kết

Đọc các biểu thức **nằm trong `///` Markdown comments** và điền loại đích:

| Cú pháp | Loại | Cần giải quyết Java symbol không? |
|---|---|---|
| `[Java Docs](https://docs.oracle.com/en/java/javase/25/)` | ... | ... |
| `[java.util.List]` | ... | ... |
| `[String#isBlank()]` | ... | ... |
| `[cách tạo list][java.util.List]` | ... | ... |
| `[List][]` | ... | ... |
| `[guide][guide-ref]` cùng `[guide-ref]: https://example.org/` | ... | ... |
| `[java.base/]` | ... | ... |
| `[java.util]` | ... | ... |
| `[#parse(String,int)]` trong class có method tương ứng | ... | ... |
| `[mục ví dụ](#examples)` | ... | ... |
| `[mục ví dụ][LinkGuide##link-targets]` | ... | ... |
| ``[String]`` | ... | ... |

**Đáp án tóm tắt:**

- **URI Markdown**: hàng 1, 6, 10 (đích lấy từ URI/fragment explicit).
- **Java element reference**: hàng 2, 3, 4, 5, 7, 8, 9, 11 (đích do Javadoc resolve theo program element, hàng 11 thêm fragment).
- **Literal text không có link**: hàng 12.

Nếu `[List]` có một **explicit reference definition `[List]: URI` trong cùng phần comment**, phải đánh giá lại: nó không còn mang ý nghĩa Java element mặc định.

### 15.2. Bài tập B — Sửa method link không đúng overload

Một API có:

```java
public String load(int id) { return ""; }
public String load(String code) { return ""; }
```

Các method declarations này chỉ là phần trích cho bài tập, không phải class chạy độc lập. Nhóm tài liệu muốn:

- Link A tới overload nhận `int`.
- Link B tới overload nhận `String`, hiển thị text “tìm theo mã”.
- Link C tới class chứa chúng (giả sử class `LookupService`).

**Đáp án gợi ý:**

```java
/// A: [LookupService#load(int)]
/// B: [tìm theo mã][LookupService#load(String)]
/// C: [LookupService]
```

**Không** dùng URL tự ghép như `LookupService.html#load` khi đã có khả năng chỉ ra method signatures.

### 15.3. Bài tập C — Sửa array parameter và scope label

Hai dòng sau có nguy cơ:

```java
/// [String#copyValueOf(char[])]
/// [hướng dẫn][guide]
```

Với dòng đầu, hãy **escape `[ ]` trong parameter array**:

```java
/// [String#copyValueOf(char\[\])]
```

Với dòng thứ hai, hãy định nghĩa label trong **cùng phần comment**:

```java
/// Xem [hướng dẫn][guide] để biết quy tắc.
///
/// [guide]: https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html
```

Nếu link xuất hiện trong **summary sentence đầu tiên**, chuyển sang **inline URL** thay vì user-defined link reference định nghĩa ở nơi khác trong comment.

### 15.4. Bài tập D — Sinh docs và kiểm thử ba loại link

Từ `LinkGuide.java` ở mục 10:

1. Sinh docs với `-Xdoclint:all -Werror`.
2. Xác nhận `JEP 467` là **URI link**, còn `[#parse(String)]` và `[#parse(String,int)]` là **Java symbol links**.
3. Xác nhận `[oracle-guide]: URI` không xuất hiện thành một đoạn nội dung “định nghĩa” trong HTML thông thường.
4. Xác nhận `[String]` trong **code span** được hiển thị như literal.
5. Nhấp `[đến heading của trang này][LinkGuide##link-targets]` và kiểm tra đúng fragment.
6. Đổi tên `parse(String,int)` trong source nhưng **không sửa documentation comment**; quan sát `javadoc` phản hồi. Sau đó sửa reference và tái sinh docs.
7. Thay một URL ngoài bằng địa chỉ không tồn tại trong môi trường test; phân biệt kết quả của Javadoc với external link checker.

**Nghiệm thu:** người học có thể giải thích bằng **HTML `href` thực tế** thay vì chỉ nói “cả hai đều có dấu ngoặc vuông”.

### 15.5. Bài tập E — Chọn kiểu link trong dự án thư viện

Một tài liệu có các nhu cầu:

1. Trỏ tới overload `String.valueOf(int)` trong Java Platform API.
2. Trỏ tới một hướng dẫn GitHub của dự án.
3. Trỏ tới `@see` để tập trung tham khảo ở cuối tài liệu.
4. Trỏ tới heading `Compatibility` trong trang class `LibraryConfig`.
5. Giải thích literal syntax `[Class#method()]`, không muốn clickable.

**Phương án:**

| Nhu cầu | Cách viết đề xuất |
|---|---|
| 1. Java member | `[String#valueOf(int)]` — Javadoc resolve đúng overload nhận `int`, không phải chỉ dẫn tới trang `String`. |
| 2. Hướng dẫn GitHub | `[hướng dẫn sử dụng](https://github.com/your-org/your-project)`, sau khi thay bằng URL thật. |
| 3. See Also | `@see String#valueOf(int)` ở phần block tags. |
| 4. Heading trang khác | `[tương thích][LibraryConfig##compatibility]` nếu fragment `compatibility` tồn tại. |
| 5. Literal | ``[Class#method()]`` trong code span. |

**Bài học ở mục 1:** method overload cần **reference với parameter signature thật**. `[String#valueOf(int)]` và `[String#valueOf(Object)]` đều hợp lệ về cấu trúc nhưng **khác destination**, nên không thay thế tùy tiện. Nếu chỉ cần tài liệu của class, `[String]` đã đủ.

### 15.6. Bộ câu hỏi phỏng vấn ngắn

1. Vì sao `[String]` trong README GitHub và `[String]` trong `///` Javadoc **khác nhau**?
2. Mục đích của phần **`[label]: URI`** là gì? Nếu label trùng tên class Java thì link đi đâu?
3. `[mô tả][List]` khác `[List]` về text hiển thị và font ra sao?
4. Tại sao `[String#valueOf(int)]` có lợi hơn link trực tiếp tới HTML của `String`?
5. Khi nào cần viết `[java.base/]`?
6. Vì sao `String.copyValueOf(char[])` cần escape square brackets trong Markdown reference link?
7. `[mục](#id)` khác `[mục][Type##id]` thế nào?
8. `{@link}` và `{@linkplain}` có bị JDK 25 loại bỏ không?
9. Tại sao `@see` không thay thế hoàn toàn inline links?
10. `-link`/`-linkoffline` có dùng để định nghĩa một URL cho riêng `[text](URI)` không?
11. Có nên suy ra Javadoc link đúng chỉ vì `javadoc` exit 0 không?
12. Tại sao một URL ngoài chết có thể không bị doclint phát hiện?
13. Có thể đặt Markdown reference definition ở file hoặc block tag khác rồi sử dụng ở đây không?
14. Link trong fenced code block có resolve Java symbol không?
15. Dùng cú pháp Markdown `///` này trên Java 25/27 có cần `--enable-preview` không?

**Đáp án ngắn:** (1) Javadoc bổ sung implicit Java program references; (2) explicit URI definition được ưu tiên trong cùng phần; (3) nhãn tự nhiên thường plain, shortcut thường monospace; (4) chọn đúng overload và doclet xây link; (5) khi muốn chỉ rõ **module**; (6) Markdown parser dùng brackets cho links; (7) URI fragment tại trang hiện tại vs fragment trên trang Java element; (8) không, vẫn được hỗ trợ; (9) block See Also vs inline; (10) không, đó là config external API docs; (11) không; (12) URL không phải Java symbol; (13) không; (14) không; (15) không.

## 16. Nguồn chính thức và tổng kết

### 16.1. Tài liệu Java/OpenJDK

- [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): thiết kế chính thức từ **JDK 23**, cú pháp `///`, các dạng Java reference links, tương quan với Javadoc tags truyền thống.
- [Oracle — Markdown in Documentation Comments, JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): hướng dẫn trực tiếp cho `[java.util.List]`, `[text][element]`, `[String#chars()]`, array parameter `char\[\]` và `##fragment`.
- [Oracle — Markdown in Documentation Comments, JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): xác nhận cùng cơ chế tiếp tục được hỗ trợ trên JDK hiện hành.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): **chuẩn ngữ nghĩa quan trọng nhất** cho Markdown reference definition, resolution Java symbols, first-sentence rule, scope của main description/block tags, `{@link}`/`{@linkplain}`.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): tài liệu tương ứng với bản JDK mới, kiểm tra contract của standard doclet.
- [Oracle — `javadoc` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javadoc.html): `-link`, `-linkoffline`, `-Xdoclint`, `-Werror`, `-encoding` và `-d`.
- [Oracle — `javadoc` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): đối chiếu command-line options và hành vi trên JDK hiện hành.
- [Oracle — Java Language Specification `3.7 Comments`, Java SE 25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.7): quy tắc comment `///` gắn với khai báo.
- [Oracle — JDK 25 `String` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): ví dụ thực tế về `length()`, `isBlank()`, `copyValueOf(char[])`.
- [Oracle — JDK 25 `List` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): ví dụ về class/interface references và overload của các factory methods.

### 16.2. Chuẩn Markdown làm nền

- [CommonMark — Link syntax](https://spec.commonmark.org/0.31.2/#links): cú pháp inline, reference links, shortcut/collapsed forms và escaping.
- [CommonMark — Link reference definitions](https://spec.commonmark.org/0.31.2/#link-reference-definitions): phân biệt `[label]: destination` với một Java element reference do Javadoc thêm vào.
- [CommonMark — Code spans](https://spec.commonmark.org/0.31.2/#code-spans): tại sao `[String]` trong code span là literal, không resolve link.
- [GitHub Flavored Markdown — Tables](https://github.github.com/gfm/#tables-extension-): nền tảng bảng pipe được standard doclet hỗ trợ trong `///` comments.

### 16.3. Bảng ghi nhớ cuối bài

| Cần làm | Viết theo mẫu | Ai quyết định destination? |
|---|---|---|
| Dẫn tới URL web | `[Mô tả](https://example.org/)` | **Tác giả** gõ URI. |
| Dùng lại một URL | `[Mô tả][guide]` + `[guide]: URI` | **Reference definition** trong cùng phần comment. |
| Dẫn tới class Java | `[java.util.List]` | **Javadoc Java symbol resolver**. |
| Dẫn tới member cụ thể | `[String#isBlank()]` | **Javadoc resolver** theo signature. |
| Dẫn tới member, nhãn tiếng Việt | `[kiểm tra chuỗi trống][String#isBlank()]` | **Javadoc resolver** cho đích; tác giả chọn text. |
| Dẫn tới module | `[java.base/]` | **Javadoc module reference**. |
| Dẫn tới fragment trong Java type | `[mục hướng dẫn][Type##fragment]` | **Javadoc** cho trang; fragment cần được xác minh. |
| Dẫn tới fragment trong cùng trang | `[mục hướng dẫn](#fragment)` | **Markdown URI link**, author/HTML anchor. |
| Chỉ hiển thị code literal | ``[String]`` | **Không có hyperlink**. |
| Tài liệu trong See Also | `@see java.util.List` | **Javadoc block tag**, không phải inline link. |

**Kết luận:** **Java 23 không thay thế các liên kết Markdown bằng Java references**; nó làm `javadoc` thông minh hơn khi gặp một **reference label có cú pháp Java**. Link `[text](URI)` và `[text][label]` với `[label]: URI` vẫn hoạt động như Markdown; `[String]` hoặc `[text][String#method()]` được chuẩn hóa để trỏ tới phần tử Java khi không có explicit URI definition. Trên JDK 25/27, hãy **dùng đúng loại link theo đối tượng đích**, ghi **method signatures đầy đủ**, escape **`char\[\]`**, tách **literal code** khỏi link thực và xác minh kết quả bằng **`javadoc` + HTML review + external link checks**. Đây là cách tạo tài liệu API vừa dễ đọc, vừa bền vững khi ứng dụng và JDK được nâng cấp.
