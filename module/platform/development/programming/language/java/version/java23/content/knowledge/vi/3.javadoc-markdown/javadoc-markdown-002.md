# Cú pháp /// và vị trí gắn comment với khai báo

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Javadoc Markdown.
>
> **Mục tiêu:** viết đúng **Markdown documentation comments** bằng `///`, hiểu chính xác **comment nào gắn với khai báo nào**, nhận diện lỗi khi đặt comment trước `package`/`import`, sau annotation hoặc modifier, giữa nhiều nhóm comment, và kiểm tra kết quả bằng `javac` / `javadoc` trên JDK hiện đại.

**Phiên bản và mức ổn định (29/11/2026):** **JEP 467 — Markdown Documentation Comments** là tính năng **chuẩn từ JDK 23**, tiếp tục được tài liệu **JDK 27** hỗ trợ. Không cần `--enable-preview` để dùng `///`. Đây là cú pháp **documentation comment** và cách xử lý của công cụ `javadoc`, **không phải** tính năng preview như một số ngôn ngữ/API khác từng giới thiệu ở Java 23. Các ví dụ trong bài dùng **Java 23 standard**; nên kiểm tra lại bằng `javadoc` của **JDK đang dùng trong sản phẩm**.

**Thông điệp chính:** một nhóm `///` không có nghĩa là “bất kỳ ghi chú nào nằm gần source”. Nó chỉ được công nhận là **Javadoc comment của một khai báo** khi xuất hiện ở **vị trí đúng, ngay trước phần bắt đầu của khai báo ấy**. Phần bắt đầu có thể là **annotation**, **modifier**, **keyword** hoặc tên phần tử; đặt comment sau đó thường khiến Javadoc **bỏ qua**.

## 1. Phân biệt comment thông thường với Markdown Javadoc

Java có nhiều cách ghi chú:

| Cú pháp | Ví dụ | Công dụng |
| --- | --- | --- |
| `//` | `// ghi chú triển khai` | Comment thông thường; **không** tạo API documentation |
| `/* ... */` | `/* ghi chú nhiều dòng */` | Comment thông thường; **không** phải Javadoc |
| `/** ... */` | `/** Mô tả API. */` | Javadoc kiểu truyền thống; vẫn được hỗ trợ |
| **`///`** | `/// Mô tả API bằng Markdown.` | **Markdown Javadoc** từ JDK 23 |

Ví dụ đơn giản và hợp lệ trên JDK 23:

~~~java
/// Trả về tên tài khoản đã được chuẩn hóa.
public final class AccountName {
    private AccountName() { }
}
~~~

Khi chạy `javadoc`, phần mô tả đứng sau `///` sẽ được xử lý như **documentation cho class `AccountName`**. Nó không phải một chú thích nằm trong thân class, cũng không phải một câu lệnh Java được thực thi.

**Điều không thay đổi:** từ lâu Javadoc đã hỗ trợ `/** ... */`. Bạn vẫn có thể trộn hai loại documentation comment trong **cùng một tệp nguồn** khi cần migration từng bước; không phải đổi toàn bộ source cùng lúc. Tuy nhiên, **chỉ một documentation comment được dùng cho mỗi khai báo**, không gộp hai nhóm thành một.

### 1.1. Mục đích của JEP 467

JEP 467 giúp tài liệu trong Java source dễ viết và đọc bằng **CommonMark**:

- Dùng danh sách `-` và dấu **nhấn mạnh** `**...**`.
- Viết tiêu đề bằng `#` và bảng Markdown đơn giản.
- Dùng **fenced code blocks** để chứa Java ví dụ, kể cả chuỗi `*/` vốn làm kết thúc `/** ... */`.
- Vẫn hỗ trợ **Javadoc inline tags** và **block tags** như `{@link ...}`, `{@code ...}`, `@param`, `@return`, `@throws`.
- Tạo trang HTML bằng **standard doclet** của `javadoc`, không phải trình Markdown độc lập.

**Giới hạn cần nhớ:** không phải mọi dialect Markdown đều hỗ trợ như GitHub README. Standard doclet dùng **CommonMark và một số mở rộng** (ví dụ bảng pipe theo GitHub Flavored Markdown, links tới Java elements). Hãy dựa vào **JavaDoc Specification của JDK đang dùng** thay vì plugin Markdown của IDE bất kỳ.

## 2. Quy tắc nhận diện nhóm `///`

Một **Markdown documentation comment** là **chuỗi các dòng liên tiếp**, mỗi dòng:

1. Có thể có **khoảng trắng trước**.
2. Sau đó bắt đầu bằng đúng **`///`**.
3. Phần còn lại của dòng là nội dung comment.

Sơ đồ:

~~~text
[whitespace tùy chọn] /// [nội dung Markdown]
[whitespace tùy chọn] /// [nội dung Markdown]
[whitespace tùy chọn] /// [nội dung Markdown]
                    └─ 1 nhóm Javadoc duy nhất
~~~

Ví dụ:

~~~java
/// Một đối tượng đơn hàng.
///
/// Đây là mô tả bổ sung của cùng **một** comment.
///
/// - Mã đơn không được rỗng.
/// - Ngày tạo phải hợp lệ.
public record OrderSummary(String code, java.time.LocalDate createdAt) { }
~~~

Ba dòng có chữ và hai dòng chỉ chứa `///` đều thuộc một comment liên tục. Khi kết hợp Markdown, dòng chỉ có `///` tạo **dòng trống trong nội dung**, thường ngăn các đoạn hoặc danh sách.

### 2.1. Dòng trống bên trong bắt buộc có `///`

**ĐÚNG**:

~~~java
/// Mô tả đoạn đầu.
///
/// Mô tả đoạn thứ hai.
public class GoodDocumentation { }
~~~

**SAI VỀ Ý ĐỊNH**:

~~~java
/// Đoạn đầu đáng lẽ thuộc cùng comment.

/// Đoạn hai trở thành comment khác.
public class SplitDocumentation { }
~~~

Ở ví dụ thứ hai, dòng **thật sự trống** chấm dứt nhóm đầu. Nhóm `///` sau là documentation comment **gần khai báo hơn**; nhóm đầu trở thành **dangling/unattached** và sẽ không được gộp vào phần mô tả của `SplitDocumentation`.

Tương tự, một dòng `// ghi chú` chen vào giữa hai nhóm `///` cũng **chấm dứt** nhóm trước. Đừng cố gộp nội dung bằng một formatter chỉ xóa/di chuyển prefix `///`.

### 2.2. Khoảng trắng, lùi đầu dòng và Markdown indentation

Standard doclet xử lý nội dung như sau:

1. Bỏ toàn bộ whitespace đứng **trước** ba dấu slash và bỏ ba dấu `/`.
2. **Căn trái phần nội dung** bằng cách xóa lượng whitespace đầu dòng chung nhỏ nhất của các dòng không trống.
3. Giữ **indent bổ sung** và khoảng trắng cuối dòng có ý nghĩa Markdown.

Ví dụ:

~~~java
    /// Công thức áp dụng:
    ///
    ///     int total = price * quantity;
    ///
    /// Đây là câu kết.
    class Example { }
~~~

Bốn dấu cách trước `///` là indentation Java, không phải một code block của nội dung Markdown. Bốn dấu cách **sau `///`** ở dòng `int total...` có thể biểu thị **indented Markdown code block** sau khi trừ indentation chung.

**Không căn lề tùy tiện các phần sau `///`** nếu tài liệu chứa code block, nested list hoặc bảng: một công cụ format thay đổi indentation có thể làm output HTML đổi mà source vẫn biên dịch bình thường.

### 2.3. `///` phải đứng đầu một dòng comment

**ĐÚNG**:

~~~java
/// Mô tả trường.
/// Được dùng để đo thời gian chờ.
private int timeoutSeconds;
~~~

**KHÔNG phải documentation comment cho field**:

~~~java
private int timeoutSeconds; /// chú giải cuối dòng
~~~

Quy tắc Javadoc Markdown nói tới **các end-of-line comments ở trên dòng riêng** và đứng trước declaration. Kiểu chú giải ở **cuối dòng code** có thể là một comment Java nhưng không được dùng như Javadoc attached to field. Không chuyển cú pháp của ngôn ngữ khác như `///<` vào Java.

## 3. Gắn comment đúng: đứng trước **token đầu tiên** của declaration

Javadoc nhận documentation comment khi nó **đứng ngay trước phần bắt đầu của khai báo**. Phần bắt đầu có thể là:

- Annotation như `@Deprecated`, `@Override`, `@FunctionalInterface`.
- Modifier như `public`, `protected`, `private`, `static`, `final`, `sealed`.
- Keyword như `class`, `interface`, `enum`, `record`, `module`, `package`.
- Tên của constructor, method, field hoặc enum constant, nếu không có thành phần mở đầu khác.

~~~text
ĐÚNG:
  /// tài liệu của khai báo X
  @SomeAnnotation
  public final class X { }

SAI:
  @SomeAnnotation
  /// tài liệu đặt SAU token đầu tiên của khai báo
  public final class X { }
~~~

Nói cách khác: **comment phải đứng trước annotation đầu tiên nếu có annotation**. Một block tài liệu đặt **giữa annotation và modifier**, hay **giữa các modifiers**, thường được xem là **misplaced/dangling documentation**.

### 3.1. Lý do quy tắc này quan trọng

Bạn có thể viết class đúng cú pháp Java, biên dịch thành công, nhưng `javadoc` **không hiển thị phần mô tả như mong muốn** vì comment đặt sai chỗ. Lỗi này dễ xuất hiện khi:

- Công cụ refactor tự thêm annotation ở trước nhóm `///`.
- Người viết thêm modifier `public` rồi đặt `///` giữa các thành phần.
- Comment của class được đặt **trên đầu file trước các `import`**.
- Có hai nhóm Javadoc liên tiếp và người viết tưởng chúng hợp lại.
- Comment dành cho method vô tình nằm trong method body, không nằm trước method declaration.

Giải pháp không phải thêm flag preview mà là **đưa comment về đúng vị trí** và bật cảnh báo compiler về tài liệu lạc chỗ.

## 4. Ví dụ gắn với class, interface, enum và record

Các ví dụ sau dùng cú pháp Java chuẩn có sẵn trên JDK 23. **Không cần `--enable-preview`**.

### 4.1. Class

~~~java
/// Biểu diễn một kết quả đã được kiểm tra.
///
/// Class này không chứa dữ liệu phiên làm việc.
public final class ValidationResult {
    private final boolean valid;

    public ValidationResult(boolean valid) {
        this.valid = valid;
    }

    public boolean valid() {
        return valid;
    }
}
~~~

Documentation của class gắn với `ValidationResult` vì comment đứng trước `public final class`. Những thành viên public ở trong class **chưa tự động có mô tả riêng**; nên thêm Javadoc cho public constructor/method nếu xây dựng API thực tế.

### 4.2. Interface có annotation

~~~java
/// Một hàm kiểm tra đầu vào đơn giản.
///
/// @param <T> kiểu dữ liệu được kiểm tra
@FunctionalInterface
public interface Validator<T> {
    /// Xác định đối tượng có hợp lệ hay không.
    ///
    /// @param value dữ liệu cần kiểm tra
    /// @return `true` nếu dữ liệu đáp ứng quy tắc
    boolean isValid(T value);
}
~~~

**ĐÚNG:** `///` đứng trước `@FunctionalInterface`.

**SAI VỀ VỊ TRÍ** (dù compiler Java có thể chấp nhận annotation/khai báo):

~~~java
@FunctionalInterface
/// Dòng mô tả nằm SAU annotation, không ở đầu khai báo.
public interface MisplacedValidator {
    boolean test(String input);
}
~~~

Hãy dùng `javac -Xlint:dangling-doc-comments` để tìm các trường hợp như vậy.

### 4.3. Enum và enum constant

~~~java
/// Mức độ nghiêm trọng của một sự kiện.
public enum Severity {
    /// Thông tin vận hành thông thường.
    INFO,

    /// Cảnh báo có thể cần theo dõi.
    WARN,

    /// Lỗi cần xử lý.
    ERROR
}
~~~

Mỗi `///` đứng **trước chính enum constant** mà nó mô tả. Một comment đặt sau `INFO,` sẽ không thể được hiểu là tài liệu đặt ở đầu declaration của `INFO`.

### 4.4. Record và record components

~~~java
/// Dữ liệu cần thiết của một sản phẩm.
///
/// @param sku mã hàng
/// @param quantity số lượng, không âm
public record StockItem(String sku, int quantity) {

    /// Xác định mặt hàng có còn trong kho hay không.
    ///
    /// @return `true` khi số lượng lớn hơn 0
    public boolean inStock() {
        return quantity > 0;
    }
}
~~~

**Phân biệt:** documentation trước `record StockItem(...)` mô tả **record**; dùng `@param sku` và `@param quantity` để mô tả **record components**. Viết `///` xen giữa các component tokens trong header **không phải** cách thay thế cho quy tắc documentation của record.

## 5. Vị trí với method và constructor

### 5.1. Method không có annotation

~~~java
public final class Prices {
    private Prices() { }

    /// Tính tổng chi phí từ giá và số lượng.
    ///
    /// @param unitPrice đơn giá, không âm
    /// @param quantity số lượng, không âm
    /// @return tổng chi phí
    /// @throws IllegalArgumentException nếu giá hoặc số lượng âm
    public static long total(long unitPrice, int quantity) {
        if (unitPrice < 0 || quantity < 0) {
            throw new IllegalArgumentException("negative input");
        }
        return Math.multiplyExact(unitPrice, quantity);
    }
}
~~~

Các tag `@param`, `@return` và `@throws` vẫn là **Javadoc tags** hợp lệ trong `///` Markdown. Khi đặt doc cho **method**, đưa comment **trước modifiers** và ghi rõ contract của method.

### 5.2. Method có annotation

**ĐÚNG**:

~~~java
public class Handler {
    /// Xử lý dữ liệu đầu vào ở dạng UTF-8.
    ///
    /// @param data dữ liệu
    @Deprecated(since = "23")
    public void handle(byte[] data) { }
}
~~~

**SAI VỀ VỊ TRÍ**:

~~~java
public class HandlerBad {
    @Deprecated(since = "23")
    /// Comment không đứng ở đầu declaration.
    public void handle(byte[] data) { }
}
~~~

`@Deprecated` trong ví dụ là **annotation thực** trên method. `@param` ở trong `///` lại là **Javadoc block tag**; đừng trộn hai vai trò. Lưu ý `@Deprecated(since = "23")` trong bài là **ví dụ cú pháp annotation**, không có nghĩa method được deprecate thật trong sản phẩm nào.

### 5.3. Constructor

~~~java
public class RetryPolicy {
    private final int attempts;

    /// Tạo chính sách thử lại.
    ///
    /// @param attempts số lần thử, ít nhất 1
    /// @throws IllegalArgumentException nếu `attempts` nhỏ hơn 1
    public RetryPolicy(int attempts) {
        if (attempts < 1) {
            throw new IllegalArgumentException("attempts must be >= 1");
        }
        this.attempts = attempts;
    }

    /// Trả về số lần thử được cấu hình.
    ///
    /// @return số lần thử
    public int attempts() {
        return attempts;
    }
}
~~~

Comment của constructor đứng trước **tên constructor** (vì không có annotation/modifier khác); comment của method đứng trước `public`. Không đặt documentation giữa parameter list hoặc bên trong constructor body rồi kỳ vọng Javadoc gắn với constructor.

## 6. Field, constant và tài liệu ở trong class

~~~java
/// Thông số giới hạn của bộ lọc.
public final class FilterLimits {

    /// Số mục tối đa có thể xử lý mỗi lần.
    public static final int MAX_ITEMS = 500;

    /// Mã lỗi mặc định.
    public static final String DEFAULT_ERROR = "UNKNOWN";

    private FilterLimits() { }
}
~~~

Hai comment thành viên gắn với **hai field riêng**. Nếu chỉ có comment trên class, Javadoc **không tự coi đó là documentation của từng field**.

**Lưu ý visibility:** mặc định `javadoc` tạo tài liệu cho **public/protected API**, không nhất thiết hiển thị private members. Nếu comment cho `private` field mà không thấy trên HTML, không vội kết luận placement sai: thử `javadoc -private` trong môi trường thực hành nếu muốn xuất tài liệu implementation, hoặc xem JavaDoc tool options.

### 6.1. Dùng Markdown Javadoc cạnh annotation của field

~~~java
public class FeatureSwitch {

    /// Tên tính năng được triển khai.
    @Deprecated(since = "23")
    public static final String LEGACY_NAME = "old";

}
~~~

**Quy tắc:** nếu cần ghi chú annotation ở cùng element, đặt `///` **trước annotation**; không chen `///` giữa `@Deprecated` và `public static final`.

## 7. Comment ở đầu file: khác nhau giữa class, package và module

Đây là lỗi placement phổ biến nhất khi bắt đầu dùng `///`.

### 7.1. Comment của **top-level class** phải sau `package` và `import`

**ĐÚNG — `src/main/java/com/example/api/Invoice.java`:**

~~~java
package com.example.api;

import java.time.LocalDate;

/// Hóa đơn được gắn với một ngày phát hành.
///
/// @param issuedAt ngày phát hành hóa đơn
public record Invoice(LocalDate issuedAt) { }
~~~

**SAI nếu mong tài liệu thuộc `Invoice`:**

~~~java
/// Đây KHÔNG phải chỗ mô tả Invoice khi còn package/import bên dưới.
package com.example.api;

import java.time.LocalDate;

public record Invoice(LocalDate issuedAt) { }
~~~

Nhóm `///` trước `package` ở ví dụ sai **có thể được hiểu là tài liệu của package**, hoặc dẫn đến cảnh báo khi bạn định dùng nó để mô tả class. Nó **không** vượt qua `package` và `import` để tự gắn với `Invoice`.

**Quy tắc nhớ:** mô tả **class** đặt sát khai báo class, **sau các declarations và imports đứng trước class**. Khi muốn mô tả **package**, dùng `package-info.java` dành riêng cho package.

### 7.2. Comment của **package** trong `package-info.java`

**Tệp:** `src/main/java/com/example/api/package-info.java`

~~~java
/// Các kiểu dữ liệu API cho hệ thống hóa đơn.
///
/// Package này chứa những thành phần công khai có contract ổn định.
package com.example.api;
~~~

Nhóm comment đứng **ngay trước khai báo `package`**, nên gắn với **package**. Đây là cấu trúc **được khuyến nghị hiện nay**; không cần dùng file `package.html` thuộc cơ chế lịch sử.

Nếu `package-info.java` có annotation package-level, đặt comment **trước annotation đầu tiên**:

~~~java
/// Gói dữ liệu kiểm tra đầu vào.
@Deprecated
package com.example.legacy;
~~~

`@Deprecated` được phép dùng ở package declaration trong ví dụ trên; đây là ví dụ minh họa placement, **không khuyến khích deprecate package tùy tiện**.

### 7.3. Comment của **module** trong `module-info.java`

**Tệp:** `src/main/java/module-info.java`

~~~java
/// Module cung cấp API hóa đơn cho ứng dụng.
///
/// - Export các kiểu có hợp đồng công khai.
/// - Không export các gói triển khai nội bộ.
module com.example.billing {
    exports com.example.api;
}
~~~

Cấu trúc đúng: comment **đứng trước `module com.example.billing`**, không đặt bên trong block `module { ... }` để mong nó mô tả module. Một tài liệu module thường có phần lớn ngữ cảnh hơn tài liệu class, nhưng vẫn theo cú pháp `///`.

**Điều kiện để ví dụ module build được:** package `com.example.api` phải tồn tại và có source types tương ứng trong module source tree. Đây là **cấu trúc ví dụ**, không phải tuyên bố chỉ file `module-info.java` đơn lẻ với package chưa tồn tại sẽ tạo một module đủ chạy.

### 7.4. Ba câu hỏi xác định comment sẽ gắn với đâu

Với bất kỳ nhóm `///` nào:

1. **Token khai báo nào xuất hiện gần nhất phía sau comment?**
2. **Có `package/import` hoặc một khai báo khác chen vào trước element mình muốn mô tả không?**
3. **Comment có ở trước annotation/modifier đầu tiên của chính element đó không?**

Nếu trả lời không rõ, chạy `javac -Xlint:dangling-doc-comments` và mở HTML Javadoc được sinh. Đừng dựa vào màu syntax highlighting trong IDE để kết luận nó đã gắn đúng.

## 8. Hai nhóm documentation comment trước cùng một khai báo

Java cho phép trong cùng tệp có `/** ... */` lẫn `///`, nhưng **không cộng dồn** chúng cho cùng một declaration.

~~~java
/** Ghi chú cũ. */
/// Ghi chú mới là phần được dùng.
public class OnlyOneDoc { }
~~~

Theo JavaDoc Specification: **chỉ một doc comment trên mỗi khai báo được nhận diện**, và nếu có nhiều comment trước khai báo thì comment **gần phần bắt đầu khai báo nhất** được dùng. Ví dụ trên, phần `Ghi chú mới` thuộc `OnlyOneDoc`; `/** Ghi chú cũ. */` bị bỏ qua trong tài liệu class.

Ngược lại:

~~~java
/// Phần Markdown bị bỏ qua.
/** Phần traditional comment gần class hơn. */
public class TraditionalWins { }
~~~

Cách sửa đúng là **gộp nội dung vào một comment hợp lệ**, không hi vọng `javadoc` tự nối hai nguồn.

### 8.1. Khi có comment thường chen giữa

~~~java
/// Đoạn đầu tài liệu API.
// TODO: kiểm tra lại hợp đồng API.
/// Đoạn sau gần khai báo hơn.
public class DifferentGroups { }
~~~

`// TODO` **chấm dứt** nhóm `///` trước. Nếu muốn giữ `TODO` là ghi chú triển khai, chuyển nó ra ngoài nhóm tài liệu; nếu cần xuất hiện trong API docs, viết **một dòng bắt đầu bằng `///`** và bảo đảm không lộ thông tin nội bộ.

## 9. Markdown syntax bên trong nhóm `///`

JEP 467 dùng **CommonMark**, hỗ trợ nhiều cấu trúc phổ biến. Một ví dụ:

~~~java
/// Tính điểm cho một giỏ hàng.
///
/// # Quy tắc
///
/// - Điểm tối thiểu là `0`.
/// - Khách hàng có đơn hợp lệ mới được tính điểm.
///
/// | Hạng | Điểm cộng |
/// |------|-----------|
/// | Cơ bản | 10 |
/// | Vàng | 20 |
///
/// Ví dụ:
///
/// ```java
/// int points = 10;
/// System.out.println(points);
/// ```
///
/// @return điểm thưởng
int rewardPoints() {
    return 10;
}
~~~

**Giải thích các lớp cú pháp:**

- Các `///` thuộc **Java source**.
- `# Quy tắc`, `- Điểm...`, `| Hạng |...`, ````java` thuộc **Markdown content**.
- `@return` thuộc **Javadoc block tag**, không phải Markdown list.
- `int rewardPoints()` là **Java declaration** được comment mô tả.

Vì comment là các dòng `///`, bên trong fenced code block có thể viết các ký tự như `/*`, `*/` và `//` mà không phải thoát để tránh kết thúc traditional Javadoc comment.

### 9.1. Đặt dòng `@param` và `@return` đúng vị trí

Javadoc có hai phần chính:

1. **Main description**: bắt đầu comment đến trước block tag đầu tiên.
2. **Block tags**: `@param`, `@return`, `@throws`, `@since`... ở đầu dòng (sau whitespace và prefix comment).

Ví dụ:

~~~java
/// Chọn tên hiển thị cho người dùng.
///
/// Tên dự phòng chỉ được dùng nếu tên chính rỗng.
///
/// @param primary tên chính
/// @param fallback tên dự phòng
/// @return tên được chọn
String displayName(String primary, String fallback) {
    return primary == null || primary.isBlank() ? fallback : primary;
}
~~~

Không đặt thêm mô tả **main description** sau các block tags rồi mong `javadoc` gom vào đầu. Dòng tiếp theo sau `@param` có thể được hiểu là **nội dung tiếp theo của chính tag đó** cho đến block tag kế tiếp.

### 9.2. Inline tags vẫn dùng được

~~~java
/// Chuẩn hóa tên theo quy tắc của [String].
///
/// Xem thêm: {@link java.lang.String#strip()}.
///
/// @param raw chuỗi cần loại bỏ khoảng trắng đầu/cuối
/// @return kết quả chuẩn hóa
String normalize(String raw) {
    return raw.strip();
}
~~~

Link `[String]` là **mở rộng JavaDoc cho Markdown reference** để liên kết tới Java element; `{@link ...}` là cú pháp Javadoc inline tag truyền thống. Cả hai đều còn được hỗ trợ.

**Đừng suy tất cả `[name]` là link external URL.** Trong Markdown documentation comments, JavaDoc có quy tắc resolve type/module/package/member; tên không resolve hoặc viết sai dễ dẫn đến lỗi `reference` của DocLint. Dùng fully qualified names khi ambiguity.

### 9.3. JavaDoc tags trong code spans/blocks là chữ thường

~~~java
/// Viết `@param` trong tài liệu, không phải mọi ký tự @ đều thành tag.
///
/// Ví dụ một đoạn literal:
///
/// ```java
/// // @Override ở đây chỉ là nội dung ví dụ.
/// String text = "{@link String}";
/// ```
int answer() { return 42; }
~~~

Bên trong **inline code span** hoặc **fenced code block**, các chuỗi `@param`, `{@link ...}` được xem là **literal text** thay vì Javadoc tags. Do đó, muốn link thật, đặt tag **ngoài** code span/fence.

## 10. Ví dụ ứng dụng đầy đủ: một tệp có cả class, record, field, constructor và method

**Tệp:** `Shipment.java` · **JDK:** 23+ · **Trạng thái:** Standard Javadoc Markdown, không preview.

~~~java
import java.time.LocalDate;
import java.util.Objects;

/// Một lô hàng có ngày gửi và mã định danh.
///
/// # Hợp đồng dữ liệu
///
/// - `trackingId` không rỗng.
/// - `shippedOn` không được `null`.
///
/// Xem thêm [LocalDate] để biểu diễn ngày lịch.
///
/// @since 23
public final class Shipment {

    /// Mã theo dõi lô hàng.
    private final String trackingId;

    /// Ngày bắt đầu vận chuyển.
    private final LocalDate shippedOn;

    /// Tạo một lô hàng.
    ///
    /// @param trackingId mã không rỗng
    /// @param shippedOn ngày bắt đầu vận chuyển
    /// @throws IllegalArgumentException nếu mã rỗng
    /// @throws NullPointerException nếu ngày là `null`
    public Shipment(String trackingId, LocalDate shippedOn) {
        if (trackingId == null || trackingId.isBlank()) {
            throw new IllegalArgumentException("trackingId is blank");
        }
        this.trackingId = trackingId;
        this.shippedOn = Objects.requireNonNull(shippedOn);
    }

    /// Trả về mã theo dõi đã kiểm tra.
    ///
    /// @return mã theo dõi
    public String trackingId() {
        return trackingId;
    }

    /// Trả về ngày bắt đầu vận chuyển.
    ///
    /// @return ngày bắt đầu
    public LocalDate shippedOn() {
        return shippedOn;
    }

    /// Xác định lô hàng đã được gửi trước ngày cho trước hay chưa.
    ///
    /// @param referenceDate ngày để đối chiếu
    /// @return `true` nếu `shippedOn` đứng trước ngày này
    /// @throws NullPointerException nếu `referenceDate` là `null`
    public boolean shippedBefore(LocalDate referenceDate) {
        return shippedOn.isBefore(
                Objects.requireNonNull(referenceDate));
    }

    /// Loại dịch vụ vận chuyển.
    public enum Service {
        /// Dịch vụ thông thường.
        STANDARD,

        /// Dịch vụ ưu tiên.
        EXPRESS
    }
}
~~~

**Giải thích vị trí:**

| Comment | Khai báo mà nó mô tả |
| --- | --- |
| `/// Một lô hàng...` ngay trước `public final class` | Class `Shipment` |
| `/// Mã theo dõi...` ngay trước `private final String` | Field `trackingId` |
| `/// Ngày bắt đầu...` ngay trước `private final LocalDate` | Field `shippedOn` |
| `/// Tạo một lô hàng...` ngay trước `public Shipment(...)` | Constructor |
| `/// Trả về mã...` ngay trước `public String trackingId()` | Method |
| `/// Xác định lô hàng...` ngay trước `public boolean shippedBefore(...)` | Method |
| `/// Loại dịch vụ...` ngay trước `public enum Service` | Nested enum |
| `/// Dịch vụ thông thường...` ngay trước `STANDARD` | Enum constant |

**Đầu ra tài liệu:** nếu chạy `javadoc` ở chế độ mặc định, private fields thường không được đưa vào HTML công khai. Đừng đánh giá sai việc gắn comment chỉ vì những field này không hiển thị; dùng `-private` để khảo sát toàn bộ thành viên trong thực hành.

### 10.1. Lệnh biên dịch và tạo Javadoc

Với **full JDK 23+**, trong thư mục chứa `Shipment.java`:

~~~bash
java --version
javac --version

# Biên dịch Java 23 standard, bật cảnh báo vị trí comment.
javac --release 23 -encoding UTF-8 -Xlint:dangling-doc-comments Shipment.java

# Tạo HTML và kiểm tra documentation.
javadoc -encoding UTF-8 -d docs -Xdoclint:all Shipment.java
~~~

**Không cần `--enable-preview`**. Lệnh `javac --release 23` cần compiler **JDK 23 hoặc mới hơn có hỗ trợ target 23**; lệnh `javadoc` dùng tool của **JDK hiện có**, có thể xử lý tài liệu theo rules của tool đó. Muốn tái hiện **hành vi JDK 23 chính xác**, dùng `javadoc` của chính JDK 23.

### 10.2. Với Maven/Gradle/CI

Một quy trình bảo trì phù hợp:

1. Chọn **JDK 25 LTS (nếu được vendor hỗ trợ)** hoặc JDK được duy trì theo policy để chạy build/CI; dùng source target thích hợp với dự án.
2. Bật compiler lint `-Xlint:dangling-doc-comments` cho code Java 23+ khi muốn bắt comment đặt sai vị trí.
3. Chạy `javadoc` với `-Xdoclint:all` theo scope công khai cần publish.
4. Mở HTML để kiểm tra **comment gắn đúng phần tử**, link Java API, headings, code blocks và bảng hiển thị.
5. Không tắt DocLint hàng loạt chỉ để pipeline xanh nếu có lỗi docs thực sự cần sửa.

**Lưu ý:** `-Xdoclint:all` có thể báo thiếu tài liệu ở nhiều public members trong dự án cũ; điều chỉnh scope hoặc remediation plan theo thực tế, không hiểu đó là lỗi riêng của cú pháp `///`.

## 11. Bắt lỗi vị trí bằng `javac -Xlint:dangling-doc-comments`

**Tính năng hiện hành của JDK 23:** `-Xlint:dangling-doc-comments` được bổ sung theo **JDK-8303689**; đây là **compiler lint cho vị trí documentation comment**, không phải JEP 467 preview flag.

Lệnh:

~~~bash
javac -Xlint:dangling-doc-comments Shipment.java
~~~

Nó có thể cảnh báo cho những trường hợp:

- Documentation comment dành cho **class** bị đặt trước `package`/`import`.
- Documentation comment đặt **sau annotation hoặc modifier** của declaration.
- Có **nhiều documentation comments** sát một declaration, trong đó comment không phải comment được chọn.
- Một nhóm `///` bị tách bởi blank line/comment và trở thành tài liệu **lạc chỗ**.

JDK 23 release notes xác nhận danh mục cảnh báo này và khuyến nghị `-Xlint` hoặc `-Xlint:all`. Các comment trang trí kiểu `/*** ... ***/` cũng có thể bị coi là doc comment ngoài ý muốn; sửa thành comment thông thường thay vì suppress mọi warning.

### 11.1. Phân biệt hai loại kiểm tra

| Công cụ | Lỗi chủ yếu | Ví dụ |
| --- | --- | --- |
| **`javac -Xlint:dangling-doc-comments`** | **Vị trí** comment lạc/chèn sai | `///` sau `@Deprecated`, doc class trước `import` |
| **`javadoc -Xdoclint:all`** | **Nội dung và tham chiếu** trong tài liệu | `@param` thiếu, `{@link ...}` không resolve, HTML lỗi |
| **Đọc HTML thật** | Layout, ý nghĩa, khả năng sử dụng | Heading sai bậc, bảng khó đọc, comment gắn nhầm |

**Không** cho rằng `-Xdoclint:all` tự thay compiler lint ở mọi trường hợp lạc comment: hãy dùng **cả hai** trong quy trình review documentation.

### 11.2. Có nên dùng `@SuppressWarnings("dangling-doc-comments")`?

Compiler có hỗ trợ suppression trong phạm vi phù hợp, nhưng **không khuyến khích** dùng nó để che lỗi phân bố comments khi viết API docs mới. Sửa vị trí đúng sẽ dễ hiểu và an toàn hơn:

~~~java
// Sai ý định: mô tả class đứng trước import.
/// Đây là API.
import java.util.List;
public class Example { }

// Đúng: import trước, documentation sát class.
import java.util.List;
/// Đây là API.
public class Example { }
~~~

Hai phần trên là **các đoạn minh họa riêng**; không phải gộp vào cùng một tệp rồi biên dịch vì có declarations/imports lặp. Nếu cần ví dụ chạy được, đặt một trong hai vào file tương ứng.

## 12. Checklist đặt comment trước khai báo

| Kiểu khai báo | Vị trí đúng của `///` | Ví dụ cần tránh |
| --- | --- | --- |
| **Top-level class/interface/record/enum** | Sau `package` và `import`, trước annotation/modifier/keyword | Đặt doc class trước `package` |
| **Nested class/interface/enum/record** | Ngay trước nested declaration trong type bao ngoài | Đặt doc trong thân nested type |
| **Field** | Trước modifier/annotation của field | Trailing `///` sau dấu `;` |
| **Constructor** | Trước annotation/modifier hoặc tên constructor | `///` trong parameter list |
| **Method** | Trước annotation/modifier của method | `///` sau `@Override` |
| **Enum constant** | Trước tên constant | `///` sau dấu phẩy của constant |
| **Record** | Trước keyword `record`, component docs qua `@param` | Chèn doc comment tùy ý giữa các components |
| **Package** | Trong `package-info.java`, trước `package` hoặc annotation package | Viết class docs ở đầu tệp rồi tưởng là package docs |
| **Module** | Trong `module-info.java`, trước `module`/annotation module | Đặt documentation trong block `module { }` |
| **Annotation interface element** | Trước declaration của element | Chèn `///` sau modifier |

**Không có kiểu gắn Javadoc vào một câu lệnh bình thường** như `if`, `for`, `return` hay biến local trong method. Chúng không nằm trong danh mục các khai báo API mà standard doclet nhận diện để xuất tài liệu. Dùng `//` để giải thích logic nội bộ nếu cần.

## 13. Tình huống debugging: tại sao tài liệu không xuất hiện?

### Tình huống A — nhóm `///` bị đứt vì dòng trống

~~~java
/// Summary intended for class.

/// Additional details.
public class MissingSummary { }
~~~

**Triệu chứng:** HTML chỉ hiện đoạn `Additional details`, không có summary mong muốn.

**Khắc phục:** thay blank line thật bằng `///` để giữ thành **một nhóm liên tiếp**.

### Tình huống B — annotation đứng trước comment

~~~java
@Deprecated
/// Tài liệu này đặt quá muộn.
public class AnnotationFirst { }
~~~

**Triệu chứng:** compiler lint cảnh báo hoặc Javadoc bỏ qua comment.

**Khắc phục:** chuyển `///` lên trước `@Deprecated`.

### Tình huống C — class docs nằm ở đầu file, phía trên import

~~~java
/// Tài liệu dành cho Demo nhưng đặt trước import.
import java.util.List;

public class Demo { }
~~~

**Triệu chứng:** class `Demo` không nhận đoạn documentation ở đầu file.

**Khắc phục:** chuyển đoạn `///` xuống ngay trước `public class Demo`.

### Tình huống D — hai docs cùng một element

~~~java
/// Bản đầu.
/** Bản thứ hai. */
public class DuplicateDocs { }
~~~

**Triệu chứng:** chỉ một phần tài liệu xuất hiện.

**Khắc phục:** gộp thành **một** block comment; nếu cần Markdown, chuyển cả nội dung sang `///`.

### Tình huống E — output không có mô tả private field

~~~java
public class HiddenField {
    /// Dữ liệu chỉ dùng nội bộ.
    private int secretCounter;
}
~~~

**Triệu chứng:** trang HTML mặc định không thấy `secretCounter`.

**Khắc phục:** kiểm tra mức visibility của `javadoc`; dùng `-private` cho bài thực hành nếu muốn xem implementation docs. **Không** đổi private thành public chỉ để làm documentation hiển thị.

### Tình huống F — Markdown syntax không như README

~~~java
/// | Key | Value |
/// | --- | --- |
/// | A | 1 |
public class TableDemo { }
~~~

**Triệu chứng:** bảng Markdown render khác thư viện GitHub hoặc thiếu caption.

**Khắc phục:** kiểm tra khả năng của **standard doclet**. Simple pipe tables được hỗ trợ; nếu bảng cần caption hoặc accessibility markup phức tạp, dùng HTML thích hợp hoặc chia lại nội dung.

## 14. Khác biệt giữa tài liệu `///` gắn khai báo và Markdown độc lập

Có hai trường hợp **đều còn được Javadoc hỗ trợ**:

| Hình thức | Đặt ở đâu | Vai trò |
| --- | --- | --- |
| **`///` comment** | Trước declaration trong `*.java` | Gắn với Java element cụ thể |
| **`doc-files/*.md`** | Trong thư mục `doc-files` của package | Trang thông tin bổ sung, **không gắn một declaration bằng cú pháp `///`** |

Ví dụ **file nội dung Markdown bổ sung**:

~~~text
src/main/java/com/example/api/doc-files/migration.md
~~~

Bên trong có thể đặt heading, link và Javadoc tags theo quy tắc của standard doclet. Nhưng không cần đặt `///` ở đầu từng dòng trong file `.md`: **`///` dành cho comment nằm trong Java source file**.

Một cơ chế lịch sử như `package.html` vẫn được công cụ nhận cho compatibility, nhưng tài liệu mới nên dùng **`package-info.java`** và `///`. Đây là cách tiếp cận phù hợp yêu cầu **không lấy kiến thức legacy làm khuyến nghị hiện hành**.

## 15. Bảo trì khi nâng JDK: không dùng nhầm preview flags

| JDK | Trạng thái `///` Markdown Javadoc | Cách dùng |
| --- | --- | --- |
| **JDK 22 trở về trước** | Chưa có JEP 467 standard | Giữ `/** ... */` nếu cần tương thích công cụ Javadoc cũ |
| **JDK 23** | **JEP 467 final/standard** | Viết `///`, chạy `javadoc` không preview |
| **JDK 24** | Tiếp tục standard | Dùng `///` và các cải tiến tool khác, không đổi cú pháp chỉ để “lên 24” |
| **JDK 25/26/27** | Tiếp tục standard | Kiểm tra docs và output bằng tool thực tế, duy trì lint/doclint |

**Nếu project compile target Java 17 nhưng chạy build bằng JDK 25/27:**

- Source Java 17 có thể vẫn được biên dịch với `javac --release 17` khi không dùng API/ngôn ngữ mới, nhưng cú pháp documentation `///` liên quan **tooling JDK 23+**.
- Không mặc định tool `javadoc` JDK 17 hiểu `///`. Nếu documentation của project còn phải build bằng JDK 17, dùng `/** ... */` cho code cần hỗ trợ đường build đó hoặc nâng chính toolchain Javadoc.
- Không chỉ dựa vào `java --version`: kiểm tra **`javadoc --version`** và phiên bản compiler thật trong IDE/CI.
- Các JEP preview khác của Java 23 không biến `///` thành preview. Ngược lại, `///` standard không làm một source sử dụng preview khác được miễn flag.

**Khuyến nghị:** với ứng dụng và thư viện mới đang nhắm Java hiện đại, dùng phiên bản JDK có chính sách hỗ trợ phù hợp, bật Javadoc lint trong CI và review HTML đầu ra. Java 23 là mốc bắt đầu cú pháp, không cần giữ Java 23 làm runtime production chỉ để dùng `///`.

## 16. Quy trình kiểm tra trong CI và code review

Một chu trình nhẹ nhưng có tác dụng lâu dài:

~~~text
Source .java
   │
   ├── Kiểm tra compiler warning:
   │      javac -Xlint:dangling-doc-comments
   │
   ├── Kiểm tra Javadoc content:
   │      javadoc -Xdoclint:all
   │
   ├── Mở trang HTML:
   │      class / member / package / module pages
   │
   └── Review hợp đồng tài liệu:
          parameters, return values, exceptions, links, visibility
~~~

**Checklist review:**

1. JDK toolchain ≥23 cho file sử dụng `///`.
2. Comment nằm đúng ngay trước **token đầu của element**.
3. Nếu có annotation, comment nằm **trên annotation đầu tiên**.
4. Mọi dòng trống nằm trong nhóm có prefix `///`.
5. Không chèn `//` hoặc `/** ... */` vào giữa một nhóm mà mong chúng nối lại.
6. Class documentation đặt **sau `package/import`**, package docs dùng `package-info.java`.
7. Module docs trong `module-info.java` ngay trước declaration.
8. Mỗi public method có `@param`/`@return`/`@throws` đúng theo API contract.
9. Link `[Type]`, `{@link ...}` resolve đúng trong output.
10. Có kiểm tra Markdown fenced blocks, headings, tables và khả năng đọc HTML.
11. Không public hóa private fields chỉ để nhìn thấy docs.
12. Không nhầm compiler lint và DocLint hoặc coi source compile sạch là docs hoàn hảo.

## 17. Bài tập thực hành

**Bài 1 — nhóm liên tiếp.** Viết một `///` comment ba đoạn. Thử dùng blank line thật giữa đoạn 1 và 2; so output và sau đó sửa bằng dòng `///`.

**Bài 2 — trước annotation.** Tạo một method có `@Deprecated(since="23")`; cố đặt `///` sau annotation, bật `-Xlint:dangling-doc-comments`, rồi chuyển lên trước annotation.

**Bài 3 — class sau imports.** Tạo `package com.example.api;` và `import java.util.List;`; thử đặt documentation comment của class lên đầu tệp, rồi chuyển xuống ngay trước class. So sánh HTML.

**Bài 4 — record.** Tạo `record Customer(String id, String fullName)` có `///` trước declaration và `@param id`, `@param fullName`. Tạo thêm method được documented riêng.

**Bài 5 — enum.** Tạo `enum Priority { LOW, NORMAL, HIGH }`; đặt một nhóm `///` trước từng enum constant. Kiểm tra trang HTML có mô tả từng constant không.

**Bài 6 — constructor.** Tạo class có constructor validate đầu vào, `@param` và `@throws`. Đặt comment trước constructor và thử di chuyển vào parameter list để quan sát sai vị trí.

**Bài 7 — hai doc comments.** Đặt `/** ... */` ngay trước một nhóm `///` rồi khai báo class; dự đoán đoạn nào được dùng. Đổi thứ tự và chạy lại.

**Bài 8 — package-info và module-info.** Tạo project module tối giản, đặt `///` trước `package` và trước `module` ở các file đúng tên. Tạo docs cho package và module, kiểm tra mô tả xuất hiện trên trang phù hợp.

**Bài 9 — Markdown code.** Bên trong `///` dùng Markdown fence chứa `/*...*/`, dấu `*/` và lời gọi `System.out.println`. Giải thích vì sao `///` có thể chứa các ký tự đó mà không đóng comment.

**Bài 10 — JavaDoc tags.** Viết comment sử dụng `[String]`, `{@link java.lang.String#strip()}`, `@param`, `@return` và inline code span chứa chuỗi literal `@param`. Kiểm tra link và tag.

**Bài 11 — visibility.** Tạo public class có private field và public getter. So `javadoc` mặc định với `javadoc -private`; phân biệt lỗi visibility với lỗi placement.

**Bài 12 — CI.** Viết kế hoạch kiểm tra bằng `javac -Xlint:dangling-doc-comments` và `javadoc -Xdoclint:all`, yêu cầu kiểm tra HTML cho API docs công khai. Đề xuất cách xử lý warnings của code cũ mà không suppress toàn bộ.

**Bài 13 — JDK cũ.** Một repo dùng JDK 17 để sinh HTML nhưng muốn thêm `///`. Đánh giá hai phương án: duy trì `/** ... */` hoặc nâng toolchain Javadoc trong CI và kiểm thử kết quả; không gắn `--enable-preview` như workaround.

## 18. Câu hỏi kiểm tra nhanh

| Câu hỏi | Đáp án |
| --- | --- |
| JEP nào đưa Markdown Javadoc vào Java? | **JEP 467, JDK 23, standard** |
| `///` có cần `--enable-preview` trên JDK 23? | **Không** |
| Một dòng trống hoàn toàn giữa các `///` thì sao? | **Chia comment thành hai nhóm** |
| Muốn một dòng trống bên trong comment phải viết gì? | Một dòng chỉ chứa **`///`** (có thể đứng sau indentation) |
| `///` sau `@Override` có gắn đúng method không? | **Không;** phải đặt trước annotation |
| Class docs nên đặt ở đâu nếu có imports? | **Sau imports**, ngay trước class |
| Tài liệu package nên đặt ở file nào? | **`package-info.java`**, trước `package` |
| Tài liệu module nên đặt ở file nào? | **`module-info.java`**, trước `module` |
| Hai doc comments cùng trước class có cộng dồn? | **Không, comment gần declaration nhất được chọn** |
| Tool nào bắt doc comments lạc vị trí? | **`javac -Xlint:dangling-doc-comments`** |
| Tool nào kiểm tra tham chiếu/tag Javadoc? | **`javadoc -Xdoclint:all`** |
| `///` có thể chứa Markdown bảng và code fences không? | **Có**, theo cú pháp standard doclet hỗ trợ |
| Comment `///` bên trong method body có trở thành API docs không? | **Không**, không đứng trước declaration được Javadoc nhận |
| `doc-files/help.md` có phải thêm `///` trước từng dòng không? | **Không**, là standalone Markdown file |
| Code nhắm JDK 27 có thể dùng `///` không? | **Có**, đã standard từ JDK 23 |

## 19. Những nguồn chính thức nên đọc

1. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): mục tiêu, giới thiệu cú pháp `///` và trạng thái chuẩn từ JDK 23.
2. [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): điều kiện nhận diện comment, **đặt trước phần đầu declaration**, nhóm liên tiếp, chú thích đa loại và vị trí package/module.
3. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): đối chiếu quy tắc `///` tiếp tục có hiệu lực ở JDK mới.
4. [Oracle JDK 24 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html): hướng dẫn thực hành CommonMark, Markdown links, tables, Javadoc tags, code fences và `doc-files/*.md`.
5. [Oracle JDK 23 — `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): placement, `-Xdoclint`, visibility/output và tương tác với compiler lint.
6. [Oracle JDK 23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `-Xlint:dangling-doc-comments` và `-Xdoclint`.
7. [Oracle JDK 23 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): thay đổi **JDK-8303689** bổ sung cảnh báo comment lạc chỗ.
8. [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): kiểm tra chức năng `javadoc` trên JDK hiện hành.
9. [Java SE 23 — `Elements.getDocCommentKind`](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): compiler API phân biệt doc comment và cách xử lý `///`.
10. [CommonMark Specification](https://spec.commonmark.org/): cơ sở cú pháp Markdown mà standard doclet sử dụng (kèm mở rộng riêng cho Javadoc).

**Ghi nhớ:** `///` là **Markdown Javadoc standard từ JDK 23**, không cần preview. Mỗi dòng của cùng comment phải **liên tiếp**; muốn dòng trống trong nội dung, viết một dòng `///`. Comment phải đứng **trước annotation/modifier/token đầu tiên của khai báo**, không nằm sau một phần của declaration. Class docs đặt sau package/import; package docs ở `package-info.java` và module docs ở `module-info.java`; nếu có nhiều comments, chỉ **comment gần khai báo nhất** được dùng. Để phát hiện lỗi thật, dùng **`javac -Xlint:dangling-doc-comments`**, **`javadoc -Xdoclint:all`** và **kiểm tra trang HTML sinh ra**. Đây đều là kiến thức còn áp dụng với JDK mới, không phụ thuộc vào những tính năng preview đã thay đổi.
