# Kết hợp Markdown với @param, @return, @throws và inline tag

## 1. Vì sao cần kết hợp Markdown và các tag Javadoc?

**JEP 467 — Markdown Documentation Comments** đưa cú pháp `///` vào công cụ Javadoc dưới dạng **tính năng chính thức từ Java 23**, không phải preview hay incubator. Một nhóm dòng `///` liền nhau đặt ngay trước khai báo Java có thể chứa **CommonMark**, bảng đơn giản, **block tags** Javadoc (`@param`, `@return`, `@throws`) và **inline tags** (`{@link}`, `{@code}`, `{@inheritDoc}`...).

Với thư viện Java, sự kết hợp này mang lại hai lợi ích đồng thời: **source comment dễ đọc** và **HTML API documentation có cấu trúc**. Nội dung Markdown cung cấp mô tả, tiêu đề, danh sách, ví dụ; các tag giúp `javadoc` hiểu tham số, giá trị trả về, exception và liên kết tới phần tử Java.

Bài thuộc chương **Javadoc Markdown** của module **`JAVA_VERSION_JAVA23`**, tập trung vào những khả năng Java 23 **vẫn áp dụng cho Java hiện đại**. Bạn sẽ học cách:

1. Viết Markdown comment đúng quy tắc `///` liên tiếp.
2. Dùng `@param`, `@return`, `@throws` như **block tags** ở cuối comment, đồng thời dùng Markdown trong mô tả của tag.
3. Kết hợp `{@link}`, `{@linkplain}`, `{@code}`, `{@literal}`, `{@return}` và `{@inheritDoc}`.
4. Hiểu chỗ nào tag **được xử lý** và chỗ nào chỉ là **văn bản literal**.
5. Sinh tài liệu với `javadoc`, bật `-Xdoclint:all -Werror` và kiểm tra HTML tạo ra.

> **Trạng thái đến tháng 11/2026:** Markdown Javadoc là **final từ JDK 23** và vẫn dùng trên JDK 24–27. JDK 23 và 24 là bản non-LTS cũ, chỉ nên dùng để tái hiện bài học/migration. Với thư viện mới hãy dùng JDK còn được hỗ trợ, ví dụ **JDK 25 LTS**; **không cần `--enable-preview`, `--add-modules` hoặc API incubator** chỉ để viết `///`.

## 2. Hai dạng documentation comment còn hợp lệ

| Kiểu | Dạng source | Cách xử lý |
| --- | --- | --- |
| **Truyền thống** | `/** ... */` | Văn bản, HTML và Javadoc tags theo quy tắc truyền thống; **không** coi toàn bộ comment là CommonMark |
| **Markdown Javadoc** | Các dòng liên tiếp bắt đầu `///` | CommonMark, GFM pipe tables đơn giản, Markdown links mở rộng và **Javadoc tags** |

**Kiểu truyền thống vẫn hợp lệ:**

```java
/**
 * Converts a value to its decimal text form.
 *
 * @param value the input integer
 * @return its decimal representation
 */
public static String asText(int value) {
    return Integer.toString(value);
}
```

**Kiểu Markdown đã chuẩn hóa từ Java 23:**

```java
/// Chuyển số nguyên sang dạng **chuỗi thập phân**.
///
/// - Không có side effect.
/// - Xem thêm [Integer#toString(int)].
///
/// @param value số nguyên cần chuyển
/// @return chuỗi thập phân, ví dụ `"42"`
public static String asText(int value) {
    return Integer.toString(value);
}
```

Trong ví dụ thứ hai, `@param` và `@return` vẫn là **block tags**; ký hiệu `**...**` và code spans trong nội dung được render thành Markdown. `[Integer#toString(int)]` là **Markdown reference link mở rộng của Javadoc** tới phần tử Java, không chỉ là văn bản trong ngoặc.

### Quy tắc quan trọng của `///`

- Mỗi dòng có thể có whitespace rồi đến **ba dấu slash** `///`; các dòng tạo thành một **nhóm liên tục**.
- Dòng trống **bên trong** comment phải là `///`, không dùng dòng trắng thuần xen vào.
- Comment phải xuất hiện **ngay trước khai báo** module/package/class/interface/field/constructor/method..., không đặt trong body method.
- Javadoc chuẩn hóa indentation theo dòng ít thụt nhất, nhưng các khoảng trắng còn lại vẫn có ý nghĩa đối với Markdown.
- Có thể dùng cả hai dạng trong một file; nếu nhiều doc comments cùng cạnh một declaration, Javadoc nhận comment **gần khai báo nhất**.

**Sai — nhóm bị tách bởi dòng trắng thuần:**

```java
/// Mô tả mục đích.

/// @param input dữ liệu nguồn
/// @return dữ liệu không đổi
public static String identity(String input) {
    return input;
}
```

**Đúng — giữ nhóm liên tiếp:**

```java
/// Mô tả mục đích.
///
/// @param input dữ liệu nguồn
/// @return dữ liệu không đổi
public static String identity(String input) {
    return input;
}
```

Chú ý: đây là những **method fragments** dùng để minh họa; một chương trình hoàn chỉnh ở mục sau.

## 3. Vị trí của block tags và main description

Một documentation comment gồm **mô tả chính** trước, sau đó là các **block tags**:

```text
/// Summary sentence ngắn, nêu chức năng của method.
///
/// # Chi tiết
///
/// - Một ý Markdown.
/// - Liên kết tới Java API.
///
/// @param first mô tả tham số thứ nhất
/// @param second mô tả tham số thứ hai
/// @return mô tả kết quả
/// @throws SomeException điều kiện phát sinh exception
```

Block tag bắt đầu ở **đầu một dòng**, bỏ qua whitespace và prefix comment. **`@param`** hoặc **`@throws`** nằm giữa câu văn không được hiểu như block tag nếu không ở vị trí bắt đầu dòng. Một khi gặp **block tag đầu tiên**, main description **đã kết thúc**; nội dung tiếp theo thuộc về block tag gần nhất cho tới khi gặp block tag khác hoặc hết comment.

Vì vậy, **không** viết đoạn giải thích mới sau `@throws` rồi nghĩ nó trở lại main description. Để dễ bảo trì, nên thống nhất:

1. **Summary sentence** đầu tiên (trình bày mục đích rõ ràng).
2. **Markdown body** chứa mô tả, ví dụ, link, heading.
3. **`@param` cho từng tham số** (kể cả type parameters nếu có).
4. **`@return`** cho method trả giá trị.
5. **`@throws`** cho ngoại lệ cần mô tả; có thể thêm `@since` hoặc `@see` nếu thực sự hữu ích.

**Thứ tự trên là quy ước viết dễ đọc**, không phải tuyên bố parser chỉ hoạt động khi sắp các tag theo đúng thứ tự. Quan trọng là mọi tag có nội dung chính xác và nằm **sau main description**.

## 4. `@param`: mô tả tham số bằng Markdown

**Cú pháp:**

```text
/// @param tenThamSo mô tả của tham số
```

`tenThamSo` phải trùng **chính xác** với tham số được khai báo trong Java. Đổi tên từ `value` thành `input` mà quên đổi `@param` khiến tài liệu có tham chiếu sai. Nội dung mô tả sau tên có thể dùng **nhấn mạnh, code spans, danh sách** và **links**.

```java
/// Bỏ khoảng trắng Unicode ở hai đầu chuỗi.
///
/// Tương tự [String#strip()], nhưng **không** chuyển
/// giá trị `null` thành chuỗi rỗng.
///
/// @param value chuỗi đầu vào, **không được** là `null`.
///   Có thể dùng [String#isBlank()] để kiểm tra trước.
/// @return chuỗi đã xử lý, có thể rỗng
/// @throws NullPointerException nếu `value` là `null`
public static String normalize(String value) {
    return java.util.Objects.requireNonNull(value).strip();
}
```

Trong ví dụ:

- Phần mô tả `@param value` được render bằng Markdown, gồm **bold** và code spans.
- `[String#isBlank()]` được JavaDoc giải quyết tới phần tử `String`, tạo link.
- Dòng tiếp theo mở đầu bằng `///   Có thể ...` vẫn thuộc **phần mô tả của `@param value`**, không phải quay lại phần body.

### Tham số generic: `@param <T>`

Một generic method có thể dùng **type-parameter tag**:

```java
/// Lấy phần tử đầu tiên của danh sách không rỗng.
///
/// @param <T> kiểu của phần tử
/// @param values danh sách phần tử, **không được rỗng**
/// @return phần tử tại vị trí `0`
/// @throws java.util.NoSuchElementException nếu danh sách rỗng
public static <T> T first(java.util.List<T> values) {
    if (values.isEmpty()) {
        throw new java.util.NoSuchElementException("empty");
    }
    return values.get(0);
}
```

`@param <T>` mô tả **type parameter**, không phải biến thường tên `T`. Còn `@param values` là **value parameter**. `@param <T>` là cú pháp tag mà Javadoc hiểu trực tiếp; **không** cần escape dấu `<` và `>` trong vị trí tên type parameter của tag.

**Đừng thêm tag cho tham số không tồn tại** hoặc viết tên sai chữ hoa/chữ thường. Với một API public, nên kiểm tra danh sách `@param` mỗi khi refactor chữ ký method.

## 5. `@return` và inline `{@return ...}`

**`@return`** là block tag mô tả **ngữ nghĩa giá trị được trả về**:

```text
/// @return kết quả và các bảo đảm mà caller cần biết
```

Đừng chỉ viết “returns a list” khi return type đã là `List<String>`. Những cam kết quan trọng hơn gồm **có thể là null không**, **giữ thứ tự không**, **có mutable không**, **trường hợp rỗng** và **xử lý dữ liệu biên**.

```java
/// Tách chuỗi theo một dấu phân cách literal.
///
/// @param input chuỗi nguồn, không được là `null`
/// @param delimiter dấu phân cách, **không được rỗng**
/// @return danh sách **không thể sửa đổi**, giữ cả các trường rỗng cuối
/// @throws NullPointerException nếu input hoặc delimiter là `null`
/// @throws IllegalArgumentException nếu delimiter rỗng
public static java.util.List<String> split(
        String input, String delimiter) {
    java.util.Objects.requireNonNull(input, "input");
    java.util.Objects.requireNonNull(delimiter, "delimiter");
    if (delimiter.isEmpty()) {
        throw new IllegalArgumentException("empty delimiter");
    }
    String[] parts = input.split(
            java.util.regex.Pattern.quote(delimiter), -1);
    return java.util.List.copyOf(java.util.Arrays.asList(parts));
}
```

Hai bảo đảm ở `@return` — **không thể chỉnh sửa** và **giữ trường rỗng ở cuối** — không thể suy từ chữ ký Java, nên cần được ghi thành hợp đồng rõ ràng.

### Inline tag `{@return}`: tính năng đã ổn định

Javadoc hỗ trợ inline `{@return description}` từ **JDK 16**; nó hoạt động đặc biệt: đặt ở **đầu main description của method**, vừa tạo **summary sentence**, vừa tạo nội dung phần **Returns** mà không cần lặp block `@return`.

```java
/// {@return số Unicode code points trong chuỗi}
///
/// @param text chuỗi cần đếm, không được là `null`
public static int codePointLength(String text) {
    return text.codePointCount(0, text.length());
}
```

**Chỉ dùng một trong hai cách**: hoặc block `@return`, hoặc inline `{@return ...}` ở đúng vị trí. Không dùng inline `{@return}` trong comment constructor, field hoặc ở giữa body của method. Nếu một method trả `void`, **không** ghi `@return`/`{@return}`.

## 6. `@throws` và `@exception`: mô tả điều kiện lỗi

**Cú pháp:**

```text
/// @throws SomeException điều kiện phát sinh ngoại lệ
```

`@exception` là alias đã tồn tại từ lâu của `@throws`, nhưng với tài liệu mới nên **thống nhất dùng `@throws`**. Ghi rõ **điều kiện** dẫn tới lỗi, không chỉ lặp tên exception.

**Không đủ thông tin:**

```java
/// @throws IllegalArgumentException nếu có lỗi
```

**Hữu ích cho caller:**

```java
/// @throws IllegalArgumentException nếu `delimiter` là chuỗi rỗng;
///   dấu phân cách **khác rỗng** luôn được so khớp literal,
///   không diễn giải như regex pattern.
```

Mô tả `@throws` có thể trải nhiều dòng, dùng Markdown và **inline links**. Ví dụ câu `{@link IllegalArgumentException}` trong phần mô tả có thể tạo link tới exception type. **Javadoc không tự chứng minh logic method có thực sự ném exception đã viết hay không**: cần test runtime riêng để xác minh hợp đồng, đặc biệt checked exceptions, error branches và validation behavior.

## 7. Các inline tag còn hữu ích trên JDK hiện đại

**Inline tag** có dạng `{@tenTag noiDung}`, xuất hiện trong main description hoặc trong phần mô tả của block tag phù hợp.

| Inline tag | Chức năng | Cách sử dụng |
| --- | --- | --- |
| `{@link java.util.List}` | Tạo API hyperlink với nhãn dạng code | Dẫn đến type, method hoặc field |
| `{@linkplain java.util.List a list}` | Tạo hyperlink với nhãn văn bản thường | Viết một câu tự nhiên |
| `{@code value}` | In code literal, escape HTML | Ký hiệu hoặc mảnh code |
| `{@literal <value>}` | In literal text, escape HTML | Ký hiệu không dùng code font |
| `{@inheritDoc}` | Kế thừa tài liệu từ method cha phù hợp | Method override |
| `{@return result}` | Summary và Returns section | Chỉ tại đầu main description của method |
| `{@snippet : ... }` | Ví dụ mã với hỗ trợ snippets | Khi cần highlight/regions |
| `{@value}` | Hiển thị giá trị constant field | Tài liệu của hằng số |

**Code spans** của Markdown như `null`, `String` hay `<T>` cũng rất hữu ích khi chỉ cần trình bày literal code, nhưng **không tự tạo hyperlink** tới Java API.

### `{@link}` trong block tags

```java
/// Sao chép collection vào danh sách không chỉnh sửa được.
///
/// @param values dữ liệu nguồn;
///   xem {@link java.util.List#copyOf(java.util.Collection)}
///   để hiểu quy định về phần tử null
/// @return một {@link java.util.List} không sửa đổi được
/// @throws NullPointerException nếu `values` là `null`
public static <T> java.util.List<T> immutableCopy(
        java.util.Collection<? extends T> values) {
    return java.util.List.copyOf(values);
}
```

`{@link}` có thể xuất hiện trong `@param`, `@return` và `@throws`. Với method overload hoặc generics, dùng **Javadoc reference syntax** cho đúng; không chèn tùy ý chữ ký generic quá phức tạp vào label.

### `{@code}`, `{@literal}` và ký tự đặc biệt

```java
/// Nếu điều kiện `x < 10`, trả về {@code true}.
///
/// - Dạng generic được viết là `<T>`.
/// - Nội dung {@literal <not-an-html-tag>} là literal text.
/// - Xem {@link java.util.Objects#requireNonNull(Object)}.
```

Đây là fragment documentation comment để minh họa. `{@code}` tạo cách hiển thị code, `{@literal}` giữ văn bản mà không mặc định dùng font code; Markdown code span thường ngắn gọn hơn. Khi inline tag có dấu ngoặc nhọn, phải giữ **balanced braces** để Javadoc nhận ra điểm kết thúc.

## 8. Markdown reference links tới Java elements

Javadoc mở rộng CommonMark reference links để hiểu **references tới phần tử Java**:

```java
/// Tham khảo [String], [String#strip()] và [java.util.List].
///
/// Dùng [một collection][java.util.Collection] để hiển thị
/// nhãn thân thiện với người đọc.
///
/// @param text chuỗi nguồn; tham khảo [String#isBlank()]
/// @return giá trị kiểu [String]
```

- `[String]` hoặc `[String#strip()]`: tham chiếu Java type/method để sinh API link.
- `[một collection][java.util.Collection]`: link Java với nhãn thay thế.
- `[Oracle](https://www.oracle.com/)`: link Markdown thường tới URL.
- `{@link java.util.List}`: Javadoc inline tag tương đương cho nhiều trường hợp.

**Quy tắc khi viết links:**

1. **Phần tử được tham chiếu phải tồn tại/resolve được**. Nếu tên ngắn không đủ, dùng tên có package hoặc chữ ký method đầy đủ.
2. Với method có **array parameter**, escape dấu ngoặc vuông bên trong reference label: `[String#copyValueOf(char\[\])]`.
3. Một **explicit reference definition** như `[guide]: https://example.org` phải nằm cùng phần được xử lý (main description hoặc riêng một inline/block tag) với reference sử dụng nó; không khai báo ở main description rồi dùng chéo trong `@param`.
4. **Implicit Java-element references** như `[String]` không cần URL definition nếu tên Java hợp lệ.
5. Nếu muốn nhãn văn bản thường thay vì kiểu code, dùng `[nhãn][String]` hoặc `{@linkplain ...}`.

**Không tắt doclint để giấu link sai**. Các reference không resolve phải được sửa, hoặc đổi thành URL/định danh đúng ngữ cảnh.

### Bảng Markdown trong Javadoc

```java
/// | Input | Kết quả |
/// | --- | --- |
/// | `"a"` | `"A"` |
/// | `"b"` | `"B"` |
```

Javadoc hỗ trợ **GFM pipe tables đơn giản**, nhưng bảng cần caption hoặc cấu trúc accessibility phức tạp vẫn có thể cần HTML phù hợp.

## 9. Vùng code literal không phân tích Javadoc tags

Trong **Markdown code span**, **indented code block** hoặc **fenced code block**, Javadoc tags **không được diễn giải**.

```java
/// Ví dụ mô tả annotation.
///
/// Ngoài code span: {@link java.lang.Override} là link API.
/// Trong code span: `{@link java.lang.Override}` chỉ là text.
///
/// ```java
/// @Override
/// public String toString() {
///     return "{@link java.lang.String}";
/// }
/// ```
///
/// @return kết quả của method có comment này
```

Trong ví dụ, `@Override` và `{@link ...}` ở **bên trong fenced block** chỉ là đoạn code hiển thị. **Sau khi đóng fence**, `@return` đầu dòng trở lại là block tag. Từng dòng bên trong code fence vẫn **phải bắt đầu bằng `///`** để không làm đứt nhóm documentation comment.

| Dạng trình bày | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Code span `code` | Ngắn, dễ đọc trong câu | Không tự liên kết đến Java element |
| Fenced block `java ...` | Dễ viết nhiều dòng CommonMark | Không có markup chuyên dụng của Javadoc snippets |
| `{@snippet : ... }` | Có thể dùng regions, highlighting và snippet files | Cần cú pháp snippet riêng |

**Chọn giải pháp đơn giản nhất:** với ví dụ vài dòng, code span/fenced block thường đủ. Khi cần dẫn code mẫu từ file độc lập hoặc liên kết/highlight, dùng `{@snippet}` — đây là một cơ chế Javadoc đã có trước Java 23, **không cần preview**.

## 10. Ví dụ Java hoàn chỉnh: hợp đồng API và HTML Javadoc

Tạo file **`DocContractDemo.java`**. File dùng **Java SE API đã ổn định**, không cần preview hoặc module incubator:

```java
import java.util.Arrays;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.regex.Pattern;

/// Một tập hợp phép xử lý chuỗi minh họa **Markdown Javadoc**.
///
/// # Hợp đồng tài liệu
///
/// - Dùng Markdown để mô tả và liên kết [String], [List].
/// - Dùng JavaDoc tags để diễn tả tham số, giá trị và lỗi.
/// - Không cần preview trên Java 23 hoặc các JDK mới.
public final class DocContractDemo {
    private DocContractDemo() {}

    /// Tách chuỗi theo một dấu phân cách **literal**.
    ///
    /// # Đặc tính
    ///
    /// - Giữ cả phần tử rỗng ở cuối.
    /// - Danh sách trả về **không sửa đổi được**.
    /// - Xem [Pattern#quote(String)] để hiểu escape delimiter.
    ///
    /// ```text
    /// split("a|b|", "|") -> ["a", "b", ""]
    /// ```
    ///
    /// @param input chuỗi đầu vào, không được là `null`
    /// @param delimiter dấu phân cách **không được rỗng**;
    ///   được hiểu như literal, không phải regex
    /// @return một [List] theo thứ tự xuất hiện;
    ///   không hỗ trợ thêm, xóa hoặc thay phần tử
    /// @throws NullPointerException nếu `input` hoặc `delimiter` là `null`
    /// @throws IllegalArgumentException nếu `delimiter` rỗng
    public static List<String> split(String input, String delimiter) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(delimiter, "delimiter");
        if (delimiter.isEmpty()) {
            throw new IllegalArgumentException(
                    "delimiter must not be empty");
        }
        String[] parts = input.split(Pattern.quote(delimiter), -1);
        return List.copyOf(Arrays.asList(parts));
    }

    /// {@return số Unicode code points của `text`}
    ///
    /// Phân biệt [String#length()] tính UTF-16 code units
    /// với [String#codePointCount(int, int)].
    ///
    /// @param text chuỗi nguồn, không được là `null`
    /// @throws NullPointerException nếu `text` là `null`
    public static int countCodePoints(String text) {
        Objects.requireNonNull(text, "text");
        return text.codePointCount(0, text.length());
    }

    /// Lấy phần tử đầu tiên của danh sách.
    ///
    /// @param <T> kiểu của phần tử
    /// @param values danh sách nguồn, **không được rỗng**
    /// @return phần tử ở vị trí `0`
    /// @throws NullPointerException nếu `values` là `null`
    /// @throws NoSuchElementException nếu danh sách rỗng
    public static <T> T first(List<T> values) {
        Objects.requireNonNull(values, "values");
        if (values.isEmpty()) {
            throw new NoSuchElementException("empty list");
        }
        return values.get(0);
    }

    /// Thực thi ba phép thử mẫu.
    ///
    /// @param args tham số dòng lệnh, không dùng trong demo
    public static void main(String[] args) {
        System.out.println(split("a|b|", "|"));
        System.out.println(split("a|b|", "|").size());
        System.out.println(countCodePoints("😀"));
        System.out.println(first(List.of("first", "second")));
    }
}
```

**Kiểm tra logic của ví dụ:**

- `split` dùng `Pattern.quote(delimiter)` để delimiter được xử lý literal và `String.split(..., -1)` để **giữ các trường rỗng cuối**.
- `List.copyOf` trả danh sách **không thể sửa đổi qua giao diện List**, phù hợp mô tả `@return`.
- `countCodePoints` dùng **inline `{@return}`**, không lặp thêm block `@return`.
- `first` có `@param <T>` cho type parameter, hai `@throws` cho điều kiện lỗi.
- `main` trả `void`, nên **không ghi `@return`**.

### Biên dịch và chạy

```bash
java -version
javac -version
javac --release 23 DocContractDemo.java
java DocContractDemo
```

Đây là các lệnh khi dùng **JDK 23 compiler/runtime**. Với **JDK 25** hoặc **JDK 27**, có thể dùng compiler của phiên bản đó để biên dịch source API chuẩn. Nếu mục tiêu là class file Java 23, compiler mới vẫn có thể chọn `--release 23` trong phạm vi target release được hỗ trợ.

**Đầu ra dự kiến:**

```text
[a, b, ]
3
1
first
```

Đầu ra dạng `[a, b, ]` có thể gây nhầm vì phần tử cuối là chuỗi rỗng; dòng tiếp theo `3` xác nhận thực sự có **ba phần tử**. Emoji có **một Unicode code point** dù chiếm hai UTF-16 code units.

### Sinh Javadoc HTML và bật DocLint

```bash
# Dùng bộ javadoc của JDK 23 trở lên.
javadoc -encoding UTF-8 -d docs/jdk23 \
    -Xdoclint:all -Werror DocContractDemo.java
```

**Windows PowerShell** dùng một dòng:

```powershell
javadoc -encoding UTF-8 -d docs/jdk23 -Xdoclint:all -Werror DocContractDemo.java
```

**Không cần `--enable-preview`** cho Markdown comment. Nếu chạy trên JDK 25/27, có thể chọn đường dẫn `docs/jdk25` hoặc `docs/jdk27` để tránh ghi đè HTML từ công cụ khác phiên bản. Kiểm tra trong trang **`docs/jdk23/DocContractDemo.html`** (hoặc đường dẫn tương ứng) rằng:

1. Phần mô tả class render **heading và bullet list**.
2. `split` có **Parameters** gồm `input` và `delimiter`.
3. `split` có **Returns** thể hiện collection không sửa đổi được.
4. `split` có **Throws** gồm `NullPointerException` và `IllegalArgumentException`.
5. API references như `List`, `Pattern#quote(String)` được giải quyết thành links.
6. `countCodePoints` có **Returns** dù source dùng `{@return ...}` thay vì `@return`.
7. Code fence trong comment `split` hiển thị literal, không biến nội dung code thành tag.

**`-Xdoclint:all`** yêu cầu kiểm tra các nhóm như **syntax, reference, missing, HTML và accessibility**; **`-Werror`** khiến warnings dẫn đến kết quả command lỗi, hữu ích cho CI. Một dự án có docs cũ có thể cần sửa nhiều cảnh báo tồn tại trước khi bật quy tắc nghiêm ngặt. Đừng tùy tiện dùng `-Xdoclint:none` để ẩn các link/tag sai.

## 11. Kế thừa tài liệu giữa comment truyền thống và Markdown

`{@inheritDoc}` **không phụ thuộc** việc comment ở parent dùng `/** ... */` hay comment ở override dùng `///`. Nó kế thừa tài liệu của **method có quan hệ override hợp lệ**, không dùng để copy docs từ hai method không liên quan.

```java
import java.util.Locale;

interface Formatter {
    /**
     * Formats an input into a normalized representation.
     *
     * @param input the text to format
     * @return normalized text
     * @throws NullPointerException if input is null
     */
    String format(String input);
}

final class UpperFormatter implements Formatter {
    /// {@inheritDoc}
    ///
    /// Implementation detail: uses [String#toUpperCase(java.util.Locale)]
    /// with [Locale#ROOT].
    @Override
    public String format(String input) {
        return input.toUpperCase(Locale.ROOT);
    }
}
```

**Điều gì xảy ra?**

- Interface định nghĩa tài liệu bằng **comment truyền thống**.
- Override dùng **Markdown `///`** và inline `{@inheritDoc}`.
- Javadoc có thể kế thừa mô tả, Parameters, Returns và Throws của method cha, đồng thời ghi thêm thông tin implementation vào main description khi thích hợp.

**Lưu ý thực tế:** Nếu override **thay đổi ràng buộc hoặc cách xử lý exception**, đừng chỉ kế thừa nội dung cũ khi không còn đúng. Hãy tài liệu hóa những thay đổi theo hợp đồng và kiểm tra bằng DocLint.

### `{@inheritDoc}` bên trong một block tag

```java
/// Biến đổi văn bản thành chữ hoa.
///
/// @param input {@inheritDoc}
/// @return {@inheritDoc}
/// @throws NullPointerException {@inheritDoc}
public String format(String input) {
    return input.toUpperCase(java.util.Locale.ROOT);
}
```

Đây là **method fragment của một class implement `Formatter`**, không phải file hoàn chỉnh độc lập. `{@inheritDoc}` trong `@param`/`@return`/`@throws` cho phép **kế thừa phần mô tả cụ thể**, không có nghĩa mọi comment có tag này đều hợp lệ. Chỉ sử dụng khi có method cha/thành phần tương ứng để kế thừa.

## 12. Các trường hợp khó: multiline tags, Markdown list và vị trí `@`

### Multiline `@param` có list

**Một block tag có thể chứa nhiều dòng, thậm chí nhiều đoạn Markdown.** Điều này hữu ích khi tham số có nhiều ràng buộc:

```java
/// Ghi dữ liệu theo các tùy chọn đã khai báo.
///
/// @param options tập hợp cấu hình, trong đó:
///
///   - `retryCount` phải không âm.
///   - `timeout` cần lớn hơn `0`.
///   - `charset` nên là UTF-8 nếu dữ liệu là văn bản.
///
/// @throws IllegalArgumentException nếu bất kỳ giá trị
///   bắt buộc nào không nằm trong miền hợp lệ
```

Đây là **đoạn comment minh họa**, chưa kèm chữ ký method. Dòng `///` trống và list tiếp theo **không** tự kết thúc `@param`; chỉ khi đến `@throws` mới bắt đầu một block tag khác. Khi soạn một list trong tag, cần kiểm tra HTML vì **indentation theo CommonMark** quyết định đây là danh sách hay indented code.

### Phân biệt ký hiệu `@` trong văn bản với block tag

Một block tag được nhận khi `@tênTag` nằm ở **đầu dòng nội dung**. Ví dụ:

```java
/// Giá trị email có thể chứa dấu @, như a@example.org.
///
/// `@param` trong code span là văn bản hiển thị.
///
/// @param email địa chỉ được yêu cầu
/// @return địa chỉ sau khi loại khoảng trắng thừa
```

Nếu muốn một dòng bắt đầu bằng ký hiệu `@` nhưng **không** trở thành tag, bạn có thể viết nó **trong code fence** hoặc dùng HTML entity **`&#064;`** khi phù hợp. Đừng viết một dòng `/// @param ...` làm ví dụ literal bên ngoài code block rồi mong Javadoc không xem đó là block tag.

### Tên method, link và tag trong block mô tả

Khi muốn nói đến chính method đang được mô tả:

```java
/// Dùng phương thức [#normalize(String)] để xử lý dữ liệu.
///
/// @param input nội dung đầu vào, xem {@link java.util.Objects}
/// @return chuỗi kết quả; tham khảo [String#strip()]
```

**`[#normalize(String)]`** chỉ resolve khi type chứa method thực sự có một method **`normalize(String)`** phù hợp. Đây là **lời nhắc về kiểm tra references**, không phải đoạn comment gắn với một class trong ví dụ này. Khi chưa chắc tên overload, dùng phương thức qua fully qualified name hoặc kiểm tra HTML sau khi sinh.

## 13. Kiểm soát chất lượng Javadoc trong dự án

### 13.1. Những gì DocLint kiểm tra và không kiểm tra

| Nhóm | Có thể kiểm tra | Không được coi là đã chứng minh |
| --- | --- | --- |
| **syntax** | Cấu trúc tag, cú pháp Javadoc comment | Tính đúng đắn thuật toán |
| **reference** | Phần tử Java được `{@link}` hay Markdown reference trỏ đến | Tính ổn định của external URLs theo thời gian |
| **missing** | Thiếu comment/tag theo mức visibility và quy tắc doclint | Mọi ngữ nghĩa API đã được diễn giải đủ |
| **html** | Một số lỗi HTML trong tài liệu | Mọi sự khác biệt rendering theo trình duyệt |
| **accessibility** | Một số vấn đề cấu trúc có thể phát hiện | Mọi nhu cầu của người sử dụng assistive technology |

**Quy trình đề xuất:**

1. Chạy unit tests/integration tests cho **hành vi thực của method**.
2. Sinh Javadoc bằng **toolchain thực sự dùng để phát hành**.
3. Bật **`-Xdoclint:all -Werror`** trong job kiểm tra tài liệu nếu dự án đã giải quyết các cảnh báo nền tảng.
4. Đọc **HTML được sinh** để xác nhận Summary, Parameters, Returns, Throws và hyperlinks.
5. Khi đổi method signature hoặc generic type parameters, cập nhật `@param` và liên kết rồi chạy lại documentation job.
6. Khi nâng JDK/doclet, so sánh phần **hợp đồng tài liệu**, không yêu cầu HTML từ các version phải giống nhau từng byte.

### 13.2. Các công cụ và phiên bản cần tách bạch

```bash
# Nên đến cùng bản JDK khi thử tái hiện Java 23:
java -version
javac -version
javadoc --version

# Document job trong CI:
javadoc -encoding UTF-8 -d docs/api \
    -Xdoclint:all -Werror DocContractDemo.java
```

`javac --release 23` từ một JDK mới giúp đặt target **ngôn ngữ/API/class file**, **không** biến `javadoc` JDK 22 trở xuống thành một tool hiểu `///`. Nếu build server cài nhiều JDK, gọi **đúng `bin/javadoc`** của JDK muốn dùng, hoặc cấu hình Maven/Gradle Javadoc toolchain rõ ràng.

**Với Maven:** dùng phiên bản **Maven Javadoc Plugin** tương thích compiler/toolchain JDK mục tiêu, và cấu hình DocLint theo chính sách dự án. **Với Gradle:** dùng tác vụ `Javadoc` và đúng Java Toolchain/Javadoc tool. Đừng coi `maven.compiler.release` hay `java.sourceCompatibility` tự động chọn binary `javadoc`.

**Nếu dùng doclet tùy chỉnh:** hỗ trợ Markdown `///` có thể khác **standard doclet**. JEP 467 và Javadoc guide mô tả hành vi của **standard doclet**, vì vậy cần xác minh plugin/doclet bạn đang sử dụng.

### 13.3. Khi chuyển tài liệu cũ sang Markdown

Không cần chuyển toàn bộ `/** ... */` sang `///` trong một lần. Hai kiểu comment có thể tồn tại song song, kể cả khi **override kế thừa docs từ interface cũ**. Đề xuất chuyển dần theo nguyên tắc:

- Ưu tiên các **API public** đang được sửa hoặc có tài liệu khó đọc.
- Giữ nguyên **meaning** của `@param`, `@return`, `@throws`; thay phần trình bày, không tự đổi hợp đồng.
- Chuyển HTML lists/paragraphs thông thường sang Markdown, nhưng **không chuyển mù quáng** bảng phức tạp có caption/accessibility.
- Thay API links bằng `{@link}` hoặc Markdown reference links **có thể resolve**.
- Review **summary sentence** và khu vực dành cho block tags trước khi commit.
- Kiểm tra rằng `///` không bị đứt nhóm bởi dòng trắng thuần, formatter hay linter.
- Dùng **source control diff** để kiểm tra tài liệu mới không làm mất ngoại lệ hoặc điều kiện biên vốn có.

**Không cố lưu comment Markdown bằng cú pháp cũ `/** ... */` rồi hy vọng doclet tự suy ra CommonMark.** Sử dụng `///` khi muốn dùng cú pháp Markdown Javadoc chuẩn, hoặc dùng kiểu truyền thống cùng HTML/Javadoc tags vốn vẫn được hỗ trợ.

## 14. Sai lầm thường gặp và cách xử lý

| Vấn đề | Nguyên nhân điển hình | Cách sửa |
| --- | --- | --- |
| `///` không render Markdown trong HTML | Đang chạy `javadoc` từ JDK trước 23 hoặc doclet không hỗ trợ | Dùng **standard doclet JDK 23+** và xác minh toolchain |
| Mất đoạn mô tả đầu comment | Có dòng trống thuần làm tách hai nhóm `///` | Thay bằng một dòng `///` |
| `@param` xuất hiện như text hoặc bị bỏ qua | Tag viết ở vị trí không đúng hoặc nằm trong code fence | Đặt tag ở đầu dòng **ngoài code fence**, sau main description |
| `@return` bị gắn vào phần `@throws` | Dòng bắt đầu không đúng hoặc tag bị đưa vào code block | Sửa block tag placement, xem output HTML |
| DocLint báo unknown parameter | Tên trong `@param` không khớp chữ ký method | Sửa tên, bao gồm chữ hoa/thường |
| Generic docs thiếu type parameter | Quên `@param <T>` | Tài liệu hóa type parameter nếu API có `<T>` |
| Javadoc có hai mô tả Returns | Dùng cả `{@return}` và `@return` không cần thiết | Chọn **một cách** mô tả |
| Dùng `@return` cho `void` method | Không có giá trị trả về | Bỏ `@return`; mô tả side effects và exceptions |
| `@throws` nói “nếu lỗi xảy ra” | Thiếu điều kiện cụ thể | Ghi đúng input/state nào dẫn đến lỗi |
| `{@link}` xuất hiện nguyên văn trong HTML | Tag nằm trong code span/code fence | Đưa ra ngoài literal code nếu muốn link thật |
| Link `[Type#method()]` không resolve | Sai tên, signature, import hoặc accessibility | Sửa reference, dùng fully qualified name khi cần |
| Link đến method nhận mảng không hoạt động | Quên escape `[`/`]` bên trong Markdown reference | Ví dụ `[String#copyValueOf(char\[\])]` |
| Text sau `@throws` bị gộp vào Throws | Main description không được tiếp tục sau block tags | Di chuyển mô tả lên phía trước mọi block tags |
| `{@inheritDoc}` không có nội dung | Không có method cha phù hợp hoặc không có docs để kế thừa | Viết docs trực tiếp hoặc sửa inheritance source |
| Bảng Markdown có accessibility không đạt | Pipe table không có caption/semantics cần thiết | Dùng HTML table có caption/header hợp lệ |
| Javadoc job thất bại khi bật `-Werror` | Có warning DocLint hoặc doclet khác | Sửa nguyên nhân; chỉ giảm mức check có chủ đích |
| Đổi Java 23 sang 25 vẫn dùng preview flag cho `///` | Hiểu nhầm Markdown Javadoc là preview | Xóa cờ không cần thiết; `///` đã final từ JDK 23 |

## 15. Bài tập thực hành

### Bài tập 1 — Sửa nhóm `///` bị ngắt

Cho một comment có dòng trắng thuần xen giữa body và `@param`. **Cách sửa:** thay dòng trắng đó bằng **`///`**. Sau đó sinh lại Javadoc và kiểm tra mô tả chính/Parameters cùng tồn tại.

### Bài tập 2 — Mô tả đúng hợp đồng

Method trả về `List<String>` không thể sửa đổi và luôn giữ phần tử rỗng cuối. **Câu `@return` tốt** phải nêu **cả hai** bảo đảm này, không chỉ nói “trả về danh sách”.

### Bài tập 3 — Type parameter

Method `public static <T> T first(List<T> values)` cần mô tả những gì? **`@param <T>`** cho kiểu, **`@param values`** cho danh sách, **`@return`** và `@throws` cho các trường hợp rỗng/null.

### Bài tập 4 — Inline `{@return}`

Có nên vừa viết `{@return result}` ở đầu method comment, vừa viết block `@return result` không? **Không cần**: inline tag đã tạo Returns section. Chọn một cách nhất quán.

### Bài tập 5 — Code fence

Nếu một fenced Java code block chứa `@Override` và `{@link String}`, Javadoc có hiểu đây là block/inline tags không? **Không**; đó là literal code trong Markdown fence.

### Bài tập 6 — API reference

Muốn tham chiếu `String.copyValueOf(char[])` bằng Markdown link, phải escape gì? **Hai dấu ngoặc vuông** của kiểu mảng bên trong reference label; sử dụng `[String#copyValueOf(char\[\])]`.

### Bài tập 7 — Comment ở method override

Interface dùng `/** ... */`, implementation dùng `/// {@inheritDoc}` có được không? **Có**, khi đây là override hợp lệ và tài liệu có thể kế thừa.

### Bài tập 8 — Chọn công cụ

Ứng dụng dùng JDK 25 nhưng CI chạy `javadoc` từ JDK 22; có nên thêm `--enable-preview` để hiểu `///` không? **Không**. Chọn **javadoc tool JDK 23+** phù hợp; Markdown Javadoc là tính năng final, không cần preview.

### Checklist trước khi merge tài liệu

- [ ] Đã xác minh `java -version`, `javac -version` và **`javadoc --version`**.
- [ ] Mỗi Markdown doc comment có các dòng `///` **liên tiếp**, kể cả dòng trống.
- [ ] Có **summary sentence** và Markdown body rõ ràng trước block tags.
- [ ] Từng `@param` khớp chính xác với formal parameter; type parameter dùng `@param <T>` khi có.
- [ ] Method trả giá trị có mô tả `@return` hoặc inline `{@return}` đúng vị trí.
- [ ] `@throws` nêu **điều kiện lỗi**, không chỉ lặp tên exception.
- [ ] Không đặt Javadoc tags muốn được xử lý vào code span/fence.
- [ ] Mọi `{@link}`/Markdown API links đều resolve được.
- [ ] `{@inheritDoc}` chỉ dùng trong quan hệ override có tài liệu nguồn.
- [ ] Chọn code fence, snippet hoặc HTML theo nhu cầu; không ép mọi ví dụ thành cấu trúc phức tạp.
- [ ] Chạy `javadoc -Xdoclint:all -Werror` theo policy và xem **HTML thực tế**.
- [ ] Không dùng preview/incubator flags cho Markdown Javadoc final từ Java 23.

## Tài liệu chính thức còn áp dụng

1. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): cú pháp `///` chính thức từ Java 23, kết hợp CommonMark/Javadoc tags.
2. [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): dòng `///` liên tiếp, bảng Markdown, links, code blocks và sử dụng block/inline tags.
3. [Oracle Java 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): main description, `@param`, `@return`, `@throws`, `{@link}`, `{@inheritDoc}` và references.
4. [Oracle Java 23 — The `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-encoding`, `-d`, `-Xdoclint:all` và `-Werror`.
5. [Oracle Java 25 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): hành vi Markdown Javadoc tiếp tục hỗ trợ trong JDK LTS.
6. [Oracle Java 25 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): cách liên kết Java elements, vị trí tags và tương tác CommonMark ở JDK mới.
7. [Oracle Java 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): xác minh cú pháp chuẩn tiếp tục sử dụng ở JDK 27.
