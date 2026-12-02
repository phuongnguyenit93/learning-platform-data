# Viết và sinh tài liệu API bằng Javadoc Markdown

Javadoc từ JDK 23 có thể viết tài liệu API bằng Markdown trực tiếp trong mã nguồn Java. Thay vì chỉ dùng comment dạng `/** ... */` chứa HTML và các tag Javadoc, bạn có thể dùng comment nhiều dòng bắt đầu bằng `///`, viết tiêu đề, danh sách, bảng, liên kết và code block theo Markdown. Standard Doclet chuyển nội dung đó thành HTML cùng các liên kết đến class, method và field trong API.

Tính năng này được chuẩn hóa trong **JEP 467: Markdown Documentation Comments**, được phát hành chính thức trong JDK 23. Trên JDK 23 trở lên, đây là tính năng ổn định, không cần `--enable-preview`. Ví dụ và lệnh thực hành trong bài dùng JDK 27; khi dự án nhắm đến JDK 23, có thể chạy Javadoc bằng JDK 23 hoặc dùng JDK mới hơn với `--release 23`.

## 1. Phạm vi của Javadoc Markdown

Javadoc vẫn có hai kiểu documentation comment:

| Kiểu comment | Cách viết | Cách diễn giải |
| --- | --- | --- |
| Traditional documentation comment | `/** ... */` | HTML, inline tags và block tags của Javadoc |
| Markdown documentation comment | Các dòng liên tiếp bắt đầu bằng `///` | CommonMark, HTML cần thiết, inline tags và block tags của Javadoc |

Hai kiểu có thể cùng xuất hiện trong một source file. Các comment `/** ... */` cũ tiếp tục được xử lý như trước; JDK không tự chuyển đổi chúng sang Markdown. Markdown được hỗ trợ bởi Standard Doclet mặc định. Một custom doclet có thể diễn giải documentation comment theo quy tắc riêng, vì vậy không nên giả định mọi doclet đều render Markdown giống Standard Doclet.

Javadoc Markdown không phải một tính năng preview của Java language. Nó là khả năng của công cụ Javadoc và Standard Doclet, được hỗ trợ từ JDK 23. Không cần bật preview khi biên dịch hoặc sinh tài liệu.

## 2. Cú pháp comment `///`

Một Markdown documentation comment là một chuỗi các dòng liên tiếp, mỗi dòng bắt đầu bằng ba dấu gạch chéo `///`, có thể có khoảng trắng ở phía trước:

```java
package com.example.hello;

/// Chương trình minh họa documentation comment bằng Markdown.
///
/// Có thể dùng **chữ đậm**, *chữ nghiêng*, `code` và danh sách:
///
/// - Dòng thứ nhất
/// - Dòng thứ hai
public class HelloApi {
}
```

Javadoc loại bỏ khoảng trắng đầu dòng và ba dấu `/` đầu tiên, sau đó chuẩn hóa phần thụt lề chung. Khoảng trắng thụt lề còn lại và khoảng trắng cuối dòng được giữ vì chúng có thể mang ý nghĩa trong code block hoặc hard line break.

### Quy tắc về dòng trống và vị trí

- Các dòng `///` của cùng một documentation comment phải liền nhau. Không chèn comment `//` hoặc comment khác vào giữa.
- Muốn tạo một dòng trống bên trong comment, viết một dòng chỉ có `///`.
- Một dòng trống thực sự, không có `///`, kết thúc documentation comment. Nếu có một nhóm `///` khác sau đó, nhóm gần declaration nhất mới được dùng làm tài liệu cho declaration đó.
- Comment phải nằm ngay trước declaration mà nó mô tả, trước annotation, modifier hoặc keyword của declaration.
- Một declaration chỉ nhận một documentation comment; nếu có nhiều comment phía trước, comment gần declaration nhất được dùng.

Ví dụ đúng:

```java
/// Mô tả API được áp dụng cho class bên dưới.
///
/// Dòng `///` thứ hai tạo một đoạn văn mới.
@Deprecated
public class LegacyOrderApi {
}
```

Ví dụ sai:

```java
/// Comment này bị kết thúc bởi dòng trống thực sự.

/// Comment thứ hai mới gắn với declaration bên dưới.
public class OrderApi {
}
```

Nếu comment xuất hiện sai vị trí hoặc không gắn với declaration, có thể dùng `javac -Xlint:dangling-doc-comments` để tìm các documentation comment bị bỏ qua.

## 3. Markdown, HTML và Javadoc tags

Standard Doclet hỗ trợ CommonMark trong `///` comment, cùng một số mở rộng phục vụ tài liệu API:

| Nội dung | Cú pháp trong `///` |
| --- | --- |
| Tiêu đề | `#`, `##`, `###` |
| Chữ đậm/nghiêng | `**bold**`, `*italic*` |
| Code trong dòng | `` `Order` `` |
| Danh sách | `- item` hoặc `1. item` |
| Code block | Fenced block với ba dấu backtick hoặc ba dấu ngã |
| Bảng đơn giản | Bảng pipe theo GitHub Flavored Markdown |
| Liên kết web | `[JDK 27](https://docs.oracle.com/en/java/javase/27/)` |
| Liên kết Java API | `[Order]`, `[#findById(String)]` |
| HTML | HTML inline hoặc HTML block khi Markdown chưa đáp ứng nhu cầu |

Tiêu đề Markdown nên bắt đầu từ `#` rồi tăng dần `##`, `###`. Standard Doclet tự điều chỉnh cấp heading phù hợp với vị trí của declaration trong trang HTML được sinh.

### Bảng Markdown và bảng HTML

Bảng pipe đơn giản được hỗ trợ:

```java
/// | Thành phần | Mô tả |
/// | --- | --- |
/// | `id` | Mã đơn hàng |
/// | `amount` | Số tiền |
/// | `createdAt` | Thời điểm tạo |
```

Bảng pipe không hỗ trợ caption và một số tính năng accessibility. Nếu bảng cần caption hoặc cấu trúc tiêu đề phức tạp, hãy dùng HTML table:

```java
/// <table>
///   <caption>Các trường của đơn hàng</caption>
///   <thead>
///     <tr><th scope="col">Trường</th><th scope="col">Ý nghĩa</th></tr>
///   </thead>
///   <tbody>
///     <tr><th scope="row">id</th><td>Mã đơn hàng</td></tr>
///     <tr><th scope="row">amount</th><td>Số tiền</td></tr>
///   </tbody>
/// </table>
```

HTML trong Markdown comment là raw HTML. Đặc biệt, Markdown syntax không được diễn giải bên trong HTML block; hãy kết thúc HTML block trước khi viết tiếp Markdown. HTML nên tuân thủ HTML5. DocLint có thể phát hiện một số lỗi HTML thường gặp, nhưng không thay thế HTML conformance validator.

### Phân biệt Markdown với HTML trong comment

```java
/// **Đây là Markdown bold.**
///
/// Đây là một liên kết đến [Order].
///
/// <span class="api-note">Đây là HTML inline.</span>
```

Trong traditional comment `/** ... */`, các dấu `**` không tự biến thành chữ đậm vì comment đó được diễn giải theo HTML/Javadoc truyền thống. Muốn chữ đậm trong traditional comment, dùng `<strong>...</strong>`. Trong `///`, nên dùng Markdown cho các cấu trúc phổ biến và chỉ dùng HTML khi cần cấu trúc mà Markdown không hỗ trợ tốt.

## 4. Liên kết đến class, method và field

Một điểm hữu ích của Javadoc Markdown là có thể viết reference link trông giống Markdown nhưng đích đến là một Java program element. Khi nhãn trong ngoặc vuông khớp với một reference hợp lệ, Standard Doclet tạo liên kết đến trang API tương ứng.

```java
/// Dùng [Order] để biểu diễn một đơn hàng.
///
/// Có thể đọc mã đơn hàng qua [Order#id()] và số tiền qua [Order#amount()].
///
/// Dịch vụ tạo đơn hàng được cung cấp bởi [OrderService].
```

Các dạng thường dùng:

| Cú pháp | Kết quả |
| --- | --- |
| `[Order]` | Liên kết đến class `Order`, nhãn hiển thị là tên element |
| `[Order#amount()]` | Liên kết đến method `amount()` |
| `[the order amount][Order#amount()]` | Liên kết đến method với nhãn tùy chỉnh |
| `[Order#id()][]` | Dạng collapsed reference link |
| `[java.base/]` | Liên kết đến module `java.base` |
| `[java.util]` | Liên kết đến package `java.util` |

Các liên kết trong cùng API được giải quyết dựa trên declaration, import và phạm vi của source file. Khi method bị overload, nên ghi rõ danh sách kiểu tham số, ví dụ `[#find(String)]` hoặc `[OrderService#create(String, BigDecimal)]`. Nếu reference chứa tham số mảng, cần escape dấu ngoặc vuông theo quy tắc Markdown, ví dụ `[String#copyValueOf(char\[\])]`.

Để liên kết đến một heading hoặc anchor tự định nghĩa trong trang API, dùng dấu `##` trước fragment, ví dụ `[quy tắc định danh][OrderService##validation-rules]`. Có thể dùng Markdown link thông thường cho URL bên ngoài:

```java
/// Xem [JEP 467](https://openjdk.org/jeps/467) để biết bối cảnh của tính năng.
```

Nếu không muốn nhãn liên kết được hiển thị bằng font monospace, dùng nhãn tùy chỉnh `[một đơn hàng][Order]` hoặc inline tag `{@linkplain Order một đơn hàng}`. Dạng `[Order]` tương đương với `{@link Order}`.

## 5. Block tags và inline tags

Markdown documentation comment vẫn dùng được các tag Javadoc chuẩn. Block tag phải nằm ở đầu dòng (sau `///`), còn inline tag xuất hiện trong nội dung văn bản.

| Nhóm | Tag | Mục đích |
| --- | --- | --- |
| Block | `@param` | Mô tả tham số hoặc type parameter |
| Block | `@return` | Mô tả giá trị trả về |
| Block | `@throws` | Mô tả exception có thể được ném |
| Block | `@since` | Phiên bản API được giới thiệu |
| Block | `@see` | Thêm mục tham khảo |
| Block | `@deprecated` | Giải thích API đã deprecated |
| Inline | `{@link ...}` | Liên kết API với nhãn mặc định hoặc tùy chỉnh |
| Inline | `{@linkplain ...}` | Liên kết API với nhãn dạng văn bản thường |
| Inline | `{@code ...}` | Hiển thị literal code |
| Inline | `{@snippet ...}` | Chèn code snippet có hỗ trợ định dạng và markup |
| Inline | `{@inheritDoc}` | Kế thừa phần tài liệu từ method được override |
| Inline | `{@summary ...}` | Chỉ định rõ phần summary của API |

Ví dụ block tags:

```java
/// Tạo một đơn hàng mới từ mã định danh và số tiền.
///
/// @param id mã đơn hàng không được để trống
/// @param amount số tiền phải lớn hơn 0
/// @return đơn hàng vừa được tạo
/// @throws IllegalArgumentException nếu mã bị trùng hoặc số tiền không hợp lệ
/// @throws NullPointerException nếu tham số bắt buộc là `null`
public Order create(String id, BigDecimal amount) { ... }
```

Với generic method, type parameter phải được viết trong dấu ngoặc nhọn, ví dụ `@param <T> kiểu phần tử`. Không nhầm type parameter với tham số thông thường.

Ví dụ inline tags:

```java
/// Phương thức tương đương với {@link #findById(String)}.
///
/// Giá trị trả về là {@code Optional<Order>}.
```

Trong Markdown comment, `@param`, `@return`, `{@link ...}` vẫn được nhận diện như Javadoc tags. Tuy nhiên, các chuỗi tag nằm trong code span hoặc fenced/indented code block được xem là văn bản literal, không được xử lý như tag:

```java
/// Ghi chú: `{@link Order}` là ví dụ về cú pháp inline tag.
///
/// ```java
/// // @Override ở đây là annotation trong code mẫu.
/// @Override
/// public String toString() { ... }
/// ```
```

Nếu muốn bắt đầu một dòng văn bản bằng ký tự `@` mà không tạo block tag, dùng HTML entity `&#064;` hoặc đặt ký tự đó trong code span. Đối với API deprecated, trong Markdown comment cần có annotation `@Deprecated`; tag `@deprecated` bổ sung lời giải thích và hướng thay thế.

## 6. Code block và `{@snippet}`

Có hai cách phổ biến để đưa code vào tài liệu:

1. Fenced code block của Markdown: đơn giản, phù hợp ví dụ minh họa.
2. Javadoc `{@snippet}`: hỗ trợ syntax highlighting, external snippet, region và markup để highlight hoặc liên kết đến API khác.

Ví dụ fenced code block:

```java
/// Ví dụ sử dụng service:
///
/// ```java
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// ```
```

Ví dụ inline snippet tag:

```java
/// {@snippet lang="java" :
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// }
```

Nội dung inline snippet là phần sau dấu `:` và xuống dòng đầu tiên cho đến dấu `}` đóng tag. Snippet có thể đặt `lang="java"` để xác định ngôn ngữ. Với ví dụ dài hoặc cần tái sử dụng, nên đặt code trong file riêng ở thư mục `snippet-files` theo package hierarchy và tham chiếu bằng `{@snippet file="..."}`. Nếu file nằm ngoài thư mục mặc định, truyền đường dẫn tìm kiếm bằng `--snippet-path`.

Snippet hỗ trợ markup comment trong code như `// @highlight`, `// @start region=...`, `// @end` và `// @link`. Markup comment điều khiển phần code hiển thị trong HTML, không xuất hiện như code thông thường. Khi dùng external snippet, có thể giữ nguyên file code đầy đủ để công cụ khác biên dịch/kiểm thử, sau đó chọn một region để đưa vào tài liệu.

Không nên xem code block hoặc snippet là bằng chứng code chắc chắn chạy được. Nếu ví dụ quan trọng với hợp đồng API, hãy đặt ví dụ vào source/test riêng và kiểm thử nó trong build của dự án.

## 7. Bài thực hành tổng hợp: xây dựng API quản lý đơn hàng

Trong bài tập này, tạo một API nhỏ gồm `Order` và `OrderService`. Mục tiêu là viết tài liệu cho package, class, constructor và method; dùng Markdown links, bảng, block tags, code snippet; sau đó sinh HTML và sửa các lỗi DocLint.

### 7.1. Cấu trúc source

Tạo các file sau:

```text
src/main/java/
└── com/example/orders/
    ├── package-info.java
    ├── Order.java
    └── OrderService.java
```

### 7.2. Tài liệu package bằng Markdown

File `src/main/java/com/example/orders/package-info.java`:

```java
/// Cung cấp API tạo và tra cứu đơn hàng.
///
/// Các kiểu chính của package là [com.example.orders.Order] và
/// [com.example.orders.OrderService].
/// Dịch vụ trả về các đối tượng đơn hàng bất biến để caller có thể sử dụng
/// trong các bước xử lý tiếp theo.
package com.example.orders;
```

`package-info.java` là vị trí hiện hành để đặt package documentation và annotation của package. Cách này phù hợp hơn file `package.html` vốn chỉ còn được hỗ trợ vì lý do tương thích lịch sử.

### 7.3. Viết class Order

File `src/main/java/com/example/orders/Order.java`:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

/// Biểu diễn một đơn hàng bất biến đã được tiếp nhận.
///
/// Mỗi đơn hàng có mã định danh, số tiền dương và thời điểm tạo. Số tiền
/// dùng [BigDecimal] để tránh sai số biểu diễn nhị phân của `double`.
///
/// | Accessor | Ý nghĩa |
/// | --- | --- |
/// | [#id()] | Mã đơn hàng |
/// | [#amount()] | Số tiền của đơn hàng |
/// | [#createdAt()] | Thời điểm tạo đơn hàng |
///
/// Dùng [OrderService] để tạo đơn hàng mới.
///
/// @see OrderService
/// @since 1.0
public final class Order {
    private final String id;
    private final BigDecimal amount;
    private final Instant createdAt;

    /// Tạo một giá trị đơn hàng bất biến.
    ///
    /// @param id mã đơn hàng không được null hoặc để trống
    /// @param amount số tiền phải lớn hơn 0
    /// @param createdAt thời điểm tạo đơn hàng
    /// @throws NullPointerException nếu một tham số là `null`
    /// @throws IllegalArgumentException nếu mã rỗng hoặc số tiền không dương
    public Order(String id, BigDecimal amount, Instant createdAt) {
        this.id = Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        this.amount = Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    /// Trả về mã định danh của đơn hàng.
    ///
    /// @return mã đơn hàng
    public String id() {
        return id;
    }

    /// Trả về số tiền của đơn hàng.
    ///
    /// @return số tiền dương được lưu bằng [BigDecimal]
    public BigDecimal amount() {
        return amount;
    }

    /// Trả về thời điểm tạo đơn hàng.
    ///
    /// @return thời điểm tạo theo [Instant]
    public Instant createdAt() {
        return createdAt;
    }
}
```

Điểm cần quan sát:

- Comment class có summary sentence, mô tả và bảng Markdown.
- `[BigDecimal]`, `[Instant]`, `[OrderService]` và các link đến accessor được Standard Doclet phân giải thành link API.
- Constructor có `@param` cho đủ ba tham số và `@throws` cho các trường hợp lỗi.
- Mỗi method public có mô tả cùng `@return`.

### 7.4. Viết class OrderService

File `src/main/java/com/example/orders/OrderService.java`:

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

/// Tạo và tra cứu đơn hàng trong bộ nhớ.
///
/// Service lưu đơn hàng theo mã định danh. Đối tượng được trả về là [Order]
/// bất biến. Sau khi tạo, caller có thể tìm lại đơn hàng bằng
/// [#findById(String)].
///
/// ## Ví dụ
///
/// {@snippet lang="java" :
/// OrderService service = new OrderService();
/// Order order = service.create("ORD-42", new BigDecimal("125.50"));
/// System.out.println(order.id());
/// }
///
/// @see Order
/// @since 1.0
public final class OrderService {
    private final Map<String, Order> orders = new ConcurrentHashMap<>();

    /// Tạo một service mới với kho đơn hàng rỗng.
    public OrderService() {
    }

    /// Tạo và lưu một đơn hàng mới.
    ///
    /// Mã đơn hàng phải duy nhất. Số tiền phải lớn hơn 0. Đơn hàng đã tạo
    /// có thể được truy vấn bằng [#findById(String)].
    ///
    /// @param id mã định danh duy nhất của đơn hàng
    /// @param amount số tiền phải lớn hơn 0
    /// @return đơn hàng vừa được tạo và lưu thành công
    /// @throws NullPointerException nếu `id` hoặc `amount` là `null`
    /// @throws IllegalArgumentException nếu mã rỗng, số tiền không dương,
    ///         hoặc mã đã tồn tại
    public Order create(String id, BigDecimal amount) {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }

        Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        Order order = new Order(id, amount, Instant.now());
        if (orders.putIfAbsent(id, order) != null) {
            throw new IllegalArgumentException("order id already exists: " + id);
        }
        return order;
    }

    /// Tìm một đơn hàng theo mã định danh.
    ///
    /// @param id mã đơn hàng cần tìm
    /// @return `Optional` chứa đơn hàng nếu tìm thấy, nếu không thì empty
    /// @throws NullPointerException nếu `id` là `null`
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(orders.get(Objects.requireNonNull(id, "id")));
    }
}
```

Ví dụ này minh họa một API nhỏ, không phải thiết kế kho dữ liệu production. Trọng tâm là tài liệu API: mô tả hành vi, điều kiện đầu vào, giá trị trả về, ngoại lệ và liên kết giữa các declaration.

## 8. Kiểm tra JDK và công cụ Javadoc

Trước khi sinh tài liệu, xác nhận `java`, `javac` và `javadoc` đến từ cùng một JDK. Trên Windows PowerShell:

```powershell
Get-Command java, javac, javadoc | Select-Object Name, Source
java --version
javac --version
javadoc --version
```

Javadoc Markdown cần JDK 23 trở lên. Nếu `java` là JDK 27 nhưng `javadoc` lại được lấy từ một JDK cũ hơn trong `PATH`, lệnh có thể không nhận diện `///` như Markdown documentation comment. Sửa `PATH` hoặc gọi trực tiếp `javadoc.exe` thuộc đúng JDK.

## 9. Biên dịch và sinh HTML API

Tạo thư mục output:

```powershell
New-Item -ItemType Directory -Force .\build\classes, .\build\apidocs | Out-Null
```

Biên dịch source bằng JDK 27:

```powershell
$javaSources = Get-ChildItem .\src\main\java -Recurse -Filter *.java |
    ForEach-Object { $_.FullName }

javac --release 27 -encoding UTF-8 -d .\build\classes $javaSources
```

Sau đó chạy Javadoc cho package và các subpackage:

```powershell
javadoc --release 27 `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders `
    -encoding UTF-8 `
    -docencoding UTF-8 `
    -Xdoclint:all `
    -Werror `
    -notimestamp
```

Ý nghĩa các tùy chọn:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `--release 27` | Dùng API và source level của Java 27; đổi thành `23` nếu thư viện nhắm đến Java 23 |
| `-d` | Thư mục chứa HTML được sinh |
| `-sourcepath` | Thư mục gốc chứa source package |
| `-subpackages` | Sinh tài liệu cho package chỉ định và các subpackage |
| `-encoding UTF-8` | Encoding của source file |
| `-docencoding UTF-8` | Encoding của file HTML đầu ra |
| `-Xdoclint:all` | Bật tất cả nhóm kiểm tra DocLint |
| `-Werror` | Chuyển warning thành lỗi để build thất bại nếu còn warning |
| `-notimestamp` | Loại timestamp khỏi output để dễ so sánh artifact giữa các lần build |

Javadoc hỗ trợ truyền trực tiếp source file thay cho `-subpackages`. Với module hoặc project nhiều package, hãy dùng `-sourcepath`, `-subpackages`, `--module-source-path` hoặc `--module` tùy cấu trúc source thực tế.

Trong một lệnh, dùng `-encoding` cho source và chọn một tùy chọn output là `-docencoding` hoặc `-charset`; không truyền đồng thời cả hai tùy chọn output. Ví dụ trên chọn `-docencoding UTF-8` để ghi HTML bằng UTF-8.

Nếu API nhắm đến Java 23, có thể chạy cùng JDK 27 nhưng đổi `--release 27` thành `--release 23`. Điều này giúp kiểm tra source và API theo mức tương thích của Java 23 trong khi dùng Javadoc mới hơn.

### Liên kết đến tài liệu của thư viện bên ngoài

Các link đến Java platform API thường được Standard Doclet tạo mặc định. Với thư viện bên thứ ba, dùng `-link` để chỉ thư mục gốc của tài liệu Javadoc đã sinh:

```text
javadoc -link <URL-thu-muc-javadoc-ben-ngoai> ...
```

Thư mục được liên kết cần có `element-list` hoặc `package-list`. Nếu máy build không truy cập được tài liệu bên ngoài, dùng `-linkoffline` với URL đích và thư mục cục bộ chứa danh sách package/module tương ứng. Không truyền URL đến một trang HTML class đơn lẻ thay cho thư mục gốc tài liệu.

## 10. Kiểm tra HTML được sinh ra

Sau khi chạy thành công, cấu trúc output thường có dạng:

```text
build/apidocs/
├── index.html
├── element-list
├── help-doc.html
├── index-all.html
└── com/example/orders/
    ├── package-summary.html
    ├── Order.html
    └── OrderService.html
```

Liệt kê các file HTML:

```powershell
Get-ChildItem .\build\apidocs -Recurse -Filter *.html |
    Select-Object -ExpandProperty FullName
```

Tìm nội dung và link trong trang API:

```powershell
Select-String `
    -Path .\build\apidocs\com\example\orders\OrderService.html `
    -Pattern 'Creates and stores', 'findById', 'Order.html'
```

Mở tài liệu trong trình duyệt:

```powershell
Start-Process .\build\apidocs\index.html
```

Khi xem trang, xác nhận:

- Summary của class/method hiển thị đúng câu đầu tiên.
- Heading và đoạn văn không bị dính vào nhau.
- Bảng, danh sách, code block và inline code được render đúng.
- Link `[Order]`, `[Order#amount()]` và `[#findById(String)]` trỏ đến đúng declaration.
- Các mục Parameters, Returns và Throws xuất hiện với nội dung phù hợp.
- Code snippet được hiển thị, có syntax highlighting nếu được bật trong output.
- Không có HTML thô bị hiển thị như văn bản ngoài ý muốn.

Đừng chỉ dựa vào việc lệnh Javadoc trả exit code 0. Một liên kết ngoài có thể sai URL, CSS có thể làm nội dung khó đọc hoặc HTML có thể chưa đạt yêu cầu accessibility dù DocLint không báo lỗi.

## 11. Dùng DocLint để tìm và sửa lỗi

DocLint là bộ kiểm tra documentation comment tích hợp trong `javadoc` và `javac`. Javadoc bật các kiểm tra được khuyến nghị theo mặc định; có thể ghi rõ `-Xdoclint:all` để yêu cầu toàn bộ nhóm kiểm tra.

| Nhóm | Phát hiện |
| --- | --- |
| `accessibility` | Vấn đề accessibility, ví dụ ảnh thiếu `alt`, bảng HTML thiếu caption |
| `html` | HTML sai cấu trúc, thiếu thẻ đóng hoặc lồng block/inline không hợp lệ |
| `missing` | Thiếu documentation comment hoặc thiếu tag như `@param`, `@return` |
| `reference` | Link đến Java element không tồn tại, tên tham số trong tag không đúng |
| `syntax` | Sai cú pháp tag, ký tự `<`, `>`, `&` không được escape phù hợp |

### Tình huống 1: Link đến class không tồn tại

Giả sử trong `OrderService` viết nhầm:

```java
/// Trả về một [Ordre] mới được tạo.
```

`Ordre` không phải declaration trong API. DocLint nhóm `reference` sẽ báo không tìm thấy reference. Sửa thành:

```java
/// Trả về một [Order] mới được tạo.
```

### Tình huống 2: Link đến method sai tên hoặc sai chữ ký

Nếu viết `[#findOrder(String)]` trong khi declaration thực tế là `findById(String)`, DocLint không thể phân giải reference. Sửa thành:

```java
/// Có thể truy vấn bằng [#findById(String)].
```

Với method overload, thêm đủ kiểu tham số để Javadoc xác định đúng declaration. Nếu link đến method có tham số mảng, escape dấu `[` và `]` bên trong reference theo quy tắc Markdown.

### Tình huống 3: Tên `@param` không khớp declaration

Giả sử method nhận tham số `id` nhưng comment ghi `@param orderId`. DocLint có thể báo tag mô tả một tham số không tồn tại và tham số `id` chưa được mô tả.

```java
/// @param id mã đơn hàng cần tìm
```

Tên trong `@param` phải khớp chính xác tên tham số ở declaration. Với generic method, ghi `@param <T>` cho type parameter.

### Tình huống 4: HTML không hợp lệ

Ví dụ sau thiếu thẻ đóng:

```java
/// <strong>Important: the amount must be positive.
```

Sửa bằng cách đóng thẻ hoặc chuyển sang Markdown:

```java
/// **Important:** the amount must be positive.
```

Nếu dùng HTML table, thêm `<caption>` và cấu trúc `<thead>`, `<tbody>`, `<th scope="...">` phù hợp để cải thiện accessibility.

### Tình huống 5: Ký tự đặc biệt hoặc tag đặt sai vị trí

Trong HTML context, ký tự `&` phải được escape nếu nó không mở đầu một HTML entity hợp lệ. Khi muốn hiển thị dấu nhỏ hơn/lớn hơn như văn bản, dùng code span hoặc `{@code ...}`. Không đặt `@param` giữa câu văn; block tag phải ở đầu dòng. Nếu muốn hiển thị `@Override` trong văn bản, đặt trong code span hoặc fenced code block.

### Chạy lại sau khi sửa

Chạy cùng lệnh để bảo đảm tài liệu sạch warning:

```powershell
javadoc --release 27 `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders `
    -encoding UTF-8 `
    -docencoding UTF-8 `
    -Xdoclint:all `
    -Werror `
    -notimestamp
```

Không nên dùng `-Xdoclint:none` chỉ để làm build xanh. Nếu một nhóm thực sự không áp dụng cho package cụ thể, hãy giới hạn phạm vi có chủ đích bằng `-Xdoclint/package:` và ghi lại lý do trong cấu hình build.

DocLint báo vị trí và loại lỗi để developer sửa source; nó không tự sửa comment. DocLint cũng không phải HTML validator đầy đủ và không bảo đảm mọi URL bên ngoài đều truy cập được. Sau khi DocLint sạch, vẫn cần mở HTML được sinh ra và dùng công cụ kiểm tra HTML/link phù hợp khi chất lượng tài liệu yêu cầu.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Markdown hiển thị nguyên dấu `**` | Comment đang dùng `/** ... */` | Dùng `///` nếu muốn Markdown; hoặc dùng HTML trong traditional comment |
| Chỉ phần comment cuối được sinh | Có dòng trống thực sự hoặc comment khác chia cắt nhóm `///` | Dùng `///` cho mọi dòng, kể cả dòng trống |
| Javadoc không nhận `///` | Đang chạy Javadoc/JDK trước Java 23 hoặc nhầm executable trong `PATH` | Kiểm tra `javadoc --version`, dùng JDK 23+ |
| Link `[Type]` báo không tìm thấy | Sai tên, thiếu source/class trên sourcepath/classpath hoặc sai chữ ký method | Kiểm tra declaration, import, `-sourcepath`, `-classpath` và reference |
| Tag `@param` bị báo sai | Tên tag không trùng tham số hoặc type parameter | Đối chiếu trực tiếp declaration và sửa tên tag |
| Markdown không render trong HTML block | CommonMark không được áp dụng bên trong raw HTML block | Viết Markdown ngoài HTML block hoặc dùng HTML thuần trong block |
| Code tag trong ví dụ bị xử lý như Javadoc | Tag nằm ngoài code span/fenced block | Đặt ví dụ trong backticks hoặc fenced code block |
| Bảng không đạt accessibility | Pipe table không hỗ trợ caption | Dùng HTML table có caption và header phù hợp |
| Build báo warning dù HTML vẫn sinh | DocLint tìm thấy lỗi hoặc thiếu thông tin | Sửa comment, không tắt DocLint để che lỗi |
| Link ngoài không mở được | URL sai, tài liệu ngoài đổi phiên bản hoặc thiếu external link metadata | Kiểm tra URL; dùng `-link`/`-linkoffline` đúng thư mục tài liệu |

## 13. Tài liệu Markdown độc lập trong Javadoc

Ngoài `///` comment gắn với declaration, Standard Doclet còn hỗ trợ file Markdown trong thư mục `doc-files` của package. Ví dụ:

```text
src/main/java/com/example/orders/
├── Order.java
├── OrderService.java
└── doc-files/
    └── order-lifecycle.md
```

File `order-lifecycle.md` được xử lý như nội dung Markdown documentation comment. Có thể liên kết đến file này từ package/class documentation bằng đường dẫn tương đối phù hợp. Ngoài ra, tùy chọn `-overview` chấp nhận file `.md` để tạo nội dung cho trang overview:

```powershell
javadoc --release 27 `
    -overview .\docs\overview.md `
    -doctitle "Order API" `
    -d .\build\apidocs `
    -sourcepath .\src\main\java `
    -subpackages com.example.orders
```

Trong đó nội dung của file Markdown được dùng làm nội dung trang overview; tiêu đề trang có thể đặt bằng `-doctitle`. Đây là cách mở rộng tài liệu hướng dẫn, ví dụ luồng nghiệp vụ hoặc ghi chú sử dụng bên cạnh tài liệu gắn trực tiếp vào API.

## 14. Checklist hoàn thành bài tập

1. Tạo `package-info.java`, `Order.java` và `OrderService.java` trong đúng package.
2. Viết tất cả documentation comment theo `///` và giữ các dòng comment liền nhau.
3. Dùng Markdown heading, paragraph, list, table và fenced code block.
4. Dùng reference link đến class, method và accessor trong cùng API.
5. Dùng `@param`, `@return`, `@throws`, `@see` và `@since` ở declaration phù hợp.
6. Thêm ít nhất một `{@snippet}` minh họa cách gọi API.
7. Xác nhận `java`, `javac`, `javadoc` đang dùng cùng JDK 23 trở lên.
8. Biên dịch source bằng `javac` với `--release` phù hợp.
9. Sinh HTML bằng `javadoc` với `-Xdoclint:all` và `-Werror`.
10. Cố ý tạo một broken reference, quan sát lỗi DocLint, sửa và chạy lại.
11. Mở `index.html`, kiểm tra trang package/class/method, code snippet và các liên kết.
12. Kiểm tra HTML/link đầu ra bằng công cụ phù hợp nếu tài liệu sẽ phát hành công khai.

## 15. Trạng thái tính năng và tài liệu tham khảo

| Thành phần | Trạng thái |
| --- | --- |
| Markdown documentation comments `///` | Ổn định từ JDK 23 theo JEP 467 |
| Traditional documentation comments `/** ... */` | Vẫn được hỗ trợ; nội dung theo HTML/Javadoc tags |
| Standard Doclet Markdown | CommonMark cùng JavaDoc tags và liên kết đến program elements |
| `{@snippet}` | API Javadoc ổn định từ JDK 18; dùng được trong Markdown documentation comment |
| DocLint | Tích hợp trong `javadoc`/`javac`; không phải HTML validator đầy đủ |
| `--enable-preview` | Không cần cho Javadoc Markdown |

- [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — mục tiêu và phạm vi tính năng được phát hành trong JDK 23.
- [JavaDoc Guide — JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — tài liệu công cụ Javadoc; chương 4 trình bày Markdown in Documentation Comments.
- [JavaDoc Documentation Comment Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — cấu trúc comment, references, tags, snippet và quy tắc Standard Doclet.
- [The `javadoc` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — `--release`, `-d`, `-sourcepath`, `-subpackages`, `-link`, `-Werror`, `-Xdoclint` và DocLint groups.
- [JavaDoc Tool — JavaDoc Guide JDK 27](https://docs.oracle.com/en/java/javase/27/javadoc/javadoc-tool.html) — Standard Doclet, HTML output, snippets và DocLint.
- [Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html) — xác nhận Javadoc documentation comments có thể viết bằng Markdown từ JDK 23.

Javadoc Markdown giúp API documentation dễ đọc ngay trong source và vẫn giữ được liên kết ngữ nghĩa đến declaration Java. Hãy dùng `///` cho nội dung Markdown, giữ Javadoc tags để mô tả hợp đồng API, sinh HTML bằng JDK 23 trở lên, chạy DocLint nghiêm ngặt và kiểm tra trang HTML cuối cùng trước khi phát hành.
