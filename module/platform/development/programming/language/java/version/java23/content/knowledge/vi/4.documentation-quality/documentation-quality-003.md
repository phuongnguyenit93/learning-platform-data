# Phát hiện comment sai vị trí bằng -Xlint:dangling-doc-comments

> **Chương:** Chất lượng tài liệu — **JAVA_VERSION_JAVA23**. Bài học sử dụng tùy chọn **`javac -Xlint:dangling-doc-comments`** để tìm những documentation comments **thừa, không gắn với declaration, hoặc đặt sau phần bắt đầu của declaration**. Đây là một cải tiến công cụ được bổ sung trong **JDK 23 (JDK-8303689)** và vẫn hữu ích trên các JDK hiện hành; bài cũng liên kết với **Markdown Javadoc `///`** được chuẩn hóa ở JDK 23 (JEP 467).

**Tính cập nhật — 29/11/2026:** `-Xlint:dangling-doc-comments` có trong **JDK 23** và vẫn được mô tả trong tài liệu `javac` của **JDK 27**. Đây là **cảnh báo của compiler**, không phải API runtime, preview hoặc incubator. `///` Markdown documentation comments đã là tính năng **ổn định** từ JDK 23; không cần `--enable-preview` cho nội dung bài. Hãy dùng JDK hiện hành được hỗ trợ để xây dựng sản phẩm, và chọn `--release` theo minimum runtime thật sự cần tương thích.

## 1. Mục tiêu bài học

Sau bài này, bạn sẽ có thể:

1. Giải thích **documentation comment** là gì và vì sao **vị trí** của nó ảnh hưởng tài liệu HTML được sinh ra.
2. Phân biệt comment tài liệu `/** ... */`, `///` với comment thông thường `/* ... */` hoặc `// ...`.
3. Dùng `javac -Xlint:dangling-doc-comments` để tìm comment tài liệu không được gắn đúng vào declaration.
4. Phát hiện ba tình huống chính: comment cho class **ở trước package/import**, comment nằm **sau annotation/modifier**, và **nhiều comment tài liệu** cùng đứng trước một declaration.
5. Giải thích comment nào `javadoc` thực sự dùng khi có nhiều comment ở cùng vị trí.
6. Nhận diện lỗi riêng của `///` khi **một dòng trắng không có ///** tách comment thành hai đoạn.
7. Sửa lỗi bằng cách **di chuyển comment**, **gộp comment**, hoặc **đổi decorative banner** thành comment thường.
8. Kết hợp `-Xlint` với `-Werror` có chủ đích trong CI; tránh nhầm warning với compiler error mặc định.
9. Dùng `-Xlint:all`, `-Xlint:all,-dangling-doc-comments` và `@SuppressWarnings("dangling-doc-comments")` đúng trường hợp.
10. Phân biệt **lint vị trí** với **DocLint** (`-Xdoclint`) kiểm tra cú pháp/thẻ/liên kết/nội dung.
11. Thiết lập workflow Maven/Gradle không làm vỡ bản build bởi nguồn sinh (generated code) có decorative Javadoc.
12. Thiết kế test âm/dương, checklist review và lộ trình tăng độ nghiêm ngặt cho dự án lớn.
13. Xác định hạn chế của linter, kể cả **false positives** và vấn đề documentation vẫn thiếu/sai dù lệnh compile không cảnh báo.

**Điều kiện:** Có JDK 23 hoặc mới hơn với `javac`/`javadoc`. Ví dụ Java cơ bản, không dùng thư viện ngoài. Nếu chạy `--release 23` bằng compiler mới, compiler đó phải còn hỗ trợ target 23; xác nhận bằng `javac --help`.

## 2. Comment thông thường và documentation comment

Trong Java, ba kiểu comment có mục đích khác nhau:

| Cú pháp | Loại | Có được Javadoc xem là documentation comment? | Lưu ý |
|---|---|---|---|
| `// Ghi chú` | Comment một dòng | **Không** | Phù hợp giải thích ngắn bên trong code |
| `/* Ghi chú */` | Comment khối thường | **Không** | Có thể làm banner/ghi chú implementation |
| `/** Tài liệu */` | **Traditional Javadoc** | **Có** | Phải được gắn đúng chỗ trước declaration |
| `/// Tài liệu Markdown` | **Markdown Javadoc** | **Có từ JDK 23** | Các dòng `///` phải liền nhau |

**Documentation comment là metadata phục vụ công cụ**, không chỉ là chữ giúp người đọc source. Javadoc sử dụng chúng để sinh tài liệu API cho class, method, constructor, field, enum constant, package và module tùy ngữ cảnh.

Một comment có nội dung rất hay nhưng đặt sai chỗ vẫn có thể **không xuất hiện trên trang API được mong đợi**.

### Một ví dụ đúng

~~~java
package example.docs;

/// Cung cấp phép cộng hai số nguyên với kiểm tra tràn số.
public final class Calculator {

    private Calculator() {
    }

    /// Cộng hai số nguyên, báo lỗi nếu vượt giới hạn `int`.
    ///
    /// @param a số hạng thứ nhất
    /// @param b số hạng thứ hai
    /// @return tổng
    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
~~~

**Lưu ý:** `@param` phải tương ứng với tham số của declaration đang được tài liệu hóa, không nên đặt `@param a`/`@param b` trong tài liệu class `Calculator`. Lint vị trí không bắt lỗi nội dung tag như thế; sử dụng `-Xdoclint` để kiểm tra nội dung và tham chiếu Javadoc.

### Vì sao cần một warning category riêng?

Javadoc có thể **bỏ qua** những documentation comments không nằm tại vị trí hợp lệ. Nếu chỉ xem HTML được sinh ra, người viết khó phát hiện mô tả đã bị mất. `-Xlint:dangling-doc-comments` giúp phát hiện **ngay khi compile** thay vì đợi review tài liệu HTML.

## 3. Tính năng đến từ JDK 23 và còn hiệu lực

Oracle JDK 23 Release Notes, mục **JDK-8303689**, giới thiệu lint category:

~~~shell
javac -Xlint:dangling-doc-comments Example.java
~~~

Nó có thể được bật theo ba cách:

~~~shell
# Chỉ kiểm tra comment tài liệu bị thừa/sai vị trí:
javac -Xlint:dangling-doc-comments Example.java

# Bật toàn bộ các recommended lint categories:
javac -Xlint Example.java

# Dạng rõ ràng của toàn bộ categories:
javac -Xlint:all Example.java
~~~

**Đây là các cách bật kiểm tra**, không nên chạy cả ba trên cùng một file rồi nghĩ rằng chúng tạo ba phép phân tích độc lập. Trong CI, chọn **một** cấu hình được quản lý thống nhất.

### Cảnh báo hay lỗi?

- Nếu đặt `-Xlint:dangling-doc-comments`: compiler có thể **phát warning** nhưng vẫn tạo `.class` nếu source hợp lệ và không có lỗi khác.
- Nếu thêm **`-Werror`**: bất cứ warning nào được compiler phát trong lần biên dịch có thể làm **compilation thất bại**.
- `-Werror` **không có nghĩa** chỉ category dangling được coi là error; nếu bật các category khác, những warning đó cũng có thể gây fail.

~~~shell
javac -Xlint:dangling-doc-comments -Werror Example.java
~~~

**Điểm phiên bản:** `-Xlint:dangling-doc-comments` mới từ JDK 23. Compiler JDK 21 không thể được kỳ vọng hiểu category này. Không cố khắc phục bằng `--enable-preview`; đây là thay đổi **công cụ** chứ không phải tính năng preview của ngôn ngữ.

## 4. Quy tắc cốt lõi: comment phải đứng trước điểm bắt đầu declaration

Tài liệu Javadoc chuẩn xác định documentation comment hợp lệ phải nằm **ngay trước điểm bắt đầu declaration**, tức **trước annotation, modifier, keyword hoặc tên** thuộc declaration đó.

~~~mermaid
flowchart TD
    A["Java source"] --> B["Compiler nhận documentation comment"]
    B --> C{"Comment đứng trước phần đầu declaration?"}
    C -->|"Có"| D{"Có nhiều documentation comments?"}
    D -->|"Không"| E["Javadoc có thể dùng comment đó"]
    D -->|"Có"| F["Comment gần declaration nhất được dùng<br/>các comment thừa bị lint cảnh báo"]
    C -->|"Không"| G["Dangling / misplaced comment<br/>compiler cảnh báo khi bật Xlint"]
    F --> H["Gộp tài liệu thành một comment"]
    G --> I["Đưa comment tới trước annotation/modifier<br/>hoặc đổi sang comment thường"]
~~~

### Vị trí hợp lệ

~~~java
/** API chuyển đổi dữ liệu. */
@Deprecated
public class Converter {

    /** Chuyển nội dung sang chữ hoa. */
    public String upper(String value) {
        return value.toUpperCase();
    }
}
~~~

Ở đây comment class nằm **trước `@Deprecated`**. Nếu method có annotation `@Override` hay `@Deprecated`, documentation comment của method cũng nên nằm **trước annotation đầu tiên**, không chen giữa modifier và return type.

### Vị trí sai

~~~java
@Deprecated
/** Comment này xuất hiện sau annotation của class. */
public class Converter {
}
~~~

`@Deprecated` là **phần đầu** của declaration. Một documentation comment chỉ xuất hiện sau đó sẽ bị xem là đặt sai chỗ. **Đừng di chuyển annotation tùy tiện vì mục đích style**; nên đặt Javadoc trước toàn bộ annotation/modifier của cùng declaration.

## 5. Tình huống A: comment cho class đứng trước package/import

Giả sử người viết muốn mô tả class `InvoiceService` nhưng đặt comment ở **đầu file**, rồi mới khai báo `package` và `import`.

### Sai: comment đứng xa declaration

File `InvoiceService.java`:

~~~java
/** Quản lý hóa đơn của ứng dụng. */
package example.docs;

import java.math.BigDecimal;

public class InvoiceService {

    public BigDecimal zero() {
        return BigDecimal.ZERO;
    }
}
~~~

Đây là kiểu comment bị Oracle ghi nhận trong danh sách tình huống lint có thể phát hiện: **comment dự định cho top-level class nhưng đứng trước package/import declaration**.

**Không hiểu nhầm rằng mọi comment trước `package` đều sai.** Comment tài liệu **cho chính package** có vị trí riêng; Java hiện đại nên đặt nó trong `package-info.java` (phần dưới). Điều sai trong ví dụ là **mục đích mô tả class** nhưng vị trí lại nằm trước một declaration khác.

### Đúng: đưa comment xuống ngay trước class

~~~java
package example.docs;

import java.math.BigDecimal;

/// Quản lý các thao tác liên quan đến hóa đơn.
public class InvoiceService {

    /// Trả về giá trị 0 để minh họa.
    public BigDecimal zero() {
        return BigDecimal.ZERO;
    }
}
~~~

`///` là Markdown Javadoc chuẩn từ Java 23. Cách đặt trước `public class` phù hợp với cùng quy tắc của traditional Javadoc.

### Nếu tài liệu thực sự mô tả package

Tạo file **`package-info.java`** (khác với `InvoiceService.java`):

~~~java
/// Các API xử lý hóa đơn.
///
/// Package cung cấp các thành phần dùng chung cho mô hình hóa đơn.
package example.docs;
~~~

**`package-info.java` là cơ chế được khuyến nghị** để cung cấp documentation của package. Không dùng một Javadoc đầu file `InvoiceService.java` như một thay thế thiếu rõ ràng cho package-level documentation.

### Ghi chú về comment tiêu đề file

Nếu bạn chỉ muốn ghi license/header không gắn với Java declaration, hãy dùng **comment thường**:

~~~java
/*
 * Copyright (c) Example Organization.
 * License: SPDX-License-Identifier: Apache-2.0
 */
package example.docs;
~~~

Đây không phải Javadoc. Nó không phải documentation comment và sẽ không bị coi là dangling chỉ vì nằm trước `package`.

## 6. Tình huống B: comment nằm sau annotation hoặc modifier

### Sai: sau annotation

~~~java
package example.docs;

@Deprecated
/** Tài liệu class bị đặt sau annotation. */
public class LegacyAdapter {
}
~~~

Đặt comment **trước `@Deprecated`**:

~~~java
package example.docs;

/// Adapter dùng để tương thích với API cũ còn tồn tại.
///
/// @deprecated Sử dụng API mới theo hợp đồng sản phẩm.
@Deprecated
public class LegacyAdapter {
}
~~~

Ở đây `@Deprecated` và `@deprecated` có vai trò **khác nhau**:

- `@Deprecated`: Java annotation đánh dấu API deprecated.
- `@deprecated`: Javadoc block tag dùng mô tả thay thế/lý do.

Linter vị trí không thay thế kiểm tra nội dung deprecation; các warning category `deprecation` hoặc `dep-ann` và DocLint có mục tiêu riêng.

### Sai: giữa các modifier của method

~~~java
package example.docs;

public final class PriceRules {

    public /** Comment đặt sau modifier public. */
    static int twice(int x) {
        return x * 2;
    }
}
~~~

### Đúng

~~~java
package example.docs;

public final class PriceRules {

    /// Trả về giá trị nhân đôi.
    ///
    /// @param x giá trị đầu vào
    /// @return hai lần x
    public static int twice(int x) {
        return x * 2;
    }
}
~~~

**Nguyên tắc tổng quát:** Đặt doc comment trước **token đầu tiên** của declaration, bất kể token đó là annotation, `public`, `static`, `final` hay tên kiểu.

### Trường hợp @Override

~~~java
public class Printable {
    @Override
    /** Sai vị trí đối với tài liệu cho method. */
    public String toString() {
        return "Printable";
    }
}
~~~

Sửa thành:

~~~java
public class Printable {
    /// Trả về tên đối tượng dùng khi debug.
    @Override
    public String toString() {
        return "Printable";
    }
}
~~~

Không khẳng định `@Override` luôn cần comment; ví dụ nhằm minh họa **thứ tự đặt doc comment** khi bạn quyết định thêm documentation riêng cho method.

## 7. Tình huống C: nhiều documentation comments đứng trước một declaration

Javadoc chỉ chọn **một** comment — comment đứng **gần declaration nhất**. Những comment tài liệu khác có thể bị bỏ qua mà không được đưa vào HTML.

### Sai: hai khối comment đều bắt đầu bằng /**

~~~java
/** Mô tả cũ của API. */
/** Mô tả mới của API. */
public class DuplicateDocs {
}
~~~

`javadoc` sẽ dùng comment gần `class DuplicateDocs` hơn; nội dung cũ không được gộp tự động. Khi bật lint, compiler có thể cảnh báo documentation comment thừa.

### Đúng: gộp thành một comment

~~~java
/**
 * API dùng chung của ứng dụng.
 *
 * <p>Các ghi chú quan trọng được tập hợp tại một nơi.
 */
public class DuplicateDocs {
}
~~~

Hoặc dùng Markdown Javadoc:

~~~java
/// API dùng chung của ứng dụng.
///
/// - Giữ đầy đủ mô tả có giá trị.
/// - Không chia thành nhiều comment cùng tài liệu cho một declaration.
public class DuplicateDocs {
}
~~~

### Cảnh báo review

Không nên **xóa ngay** comment bị lint cảnh báo mà chưa đọc nội dung. Một comment bị bỏ qua có thể chứa cảnh báo concurrency, tham số quan trọng hoặc ví dụ API chưa được copy sang comment gần declaration nhất. Sửa ở mức **nội dung** rồi mới xóa phần thừa.

## 8. Tình huống D: Markdown Javadoc /// bị ngắt bằng dòng trắng

Từ **JEP 467**, documentation comments có thể viết thành **các dòng liền nhau bắt đầu bằng `///`**. Dòng trống **không có `///`** sẽ tách chúng thành **hai documentation comments**.

### Sai

~~~java
package example.docs;

public class MarkdownBreak {

    /// Mô tả tổng quan của method.

    /// @return giá trị mặc định
    public int value() {
        return 1;
    }
}
~~~

Dòng trống giữa hai đoạn `///` không có dấu `///`. Theo JavaDoc Documentation Comment Specification, phần đầu có thể trở thành **dangling**, còn phần sát declaration được nhận làm tài liệu của method.

### Đúng: dòng trống cũng bắt đầu bằng ///

~~~java
package example.docs;

public class MarkdownBreak {

    /// Mô tả tổng quan của method.
    ///
    /// @return giá trị mặc định
    public int value() {
        return 1;
    }
}
~~~

Khi viết Javadoc Markdown, cần nhớ:

1. Từng dòng của cùng một comment bắt đầu bằng `///`.
2. Muốn có dòng trống bên trong nội dung, hãy viết một dòng chỉ có `///`.
3. Dòng trống thực sự không có `///` **chấm dứt comment trước đó**.
4. Những comment `///` sau một khoảng ngắt có thể được hiểu là comment khác.
5. Một comment khác, kể cả comment không phải `///`, chen giữa cũng có thể làm chuỗi `///` kết thúc.

**Quy tắc này tiếp tục đúng trên JDK 27**, nên rất quan trọng với tài liệu chất lượng cao viết sau Java 23.

### Traditional và Markdown comments có thể cùng tồn tại

Một file Java có thể dùng cả `/** ... */` và `///` cho **những declarations khác nhau**. Nhưng không nên đặt hai documentation comments nối nhau cho **cùng** một declaration; công cụ có quy tắc chọn comment gần nhất và lint có thể cảnh báo comment thừa.

## 9. Tình huống E: decorative banner bị hiểu nhầm là Javadoc

Một số dự án đặt banner trang trí bằng comment nhiều dấu sao:

~~~java
/***********************************************
 * VÙNG XỬ LÝ DỮ LIỆU
 ***********************************************/
public class DataProcessor {
}
~~~

Nhiều người nghĩ đây chỉ là comment kiểu `/* ... */`, nhưng nó **bắt đầu bằng `/**`**, tức được công cụ nhận diện như **documentation comment**. Nếu banner không gắn đúng declaration hoặc có thêm documentation comment thật, nó có thể gây **false positive** khi bật lint.

### Sửa nếu banner không phải tài liệu API

~~~java
/*
 * =============================================
 * VÙNG XỬ LÝ DỮ LIỆU
 * =============================================
 */
public class DataProcessor {
}
~~~

Hoặc:

~~~java
// ---------------------------------------------
// VÙNG XỬ LÝ DỮ LIỆU
// ---------------------------------------------
public class DataProcessor {
}
~~~

**Đây là khuyến nghị trực tiếp trong Oracle release notes:** Nếu decorative comment vô tình bắt đầu bằng `/**`, hãy đổi sang dạng comment thường, ví dụ thay dấu sao thứ hai hoặc bỏ một dấu sao.

Nếu nội dung là **tài liệu API thực sự**, thay vì đổi comment thường, hãy viết nó thành documentation comment hợp lệ ngay trước declaration, tránh đặt thêm nhiều comment tài liệu.

### Không giải quyết false positive bằng cách tắt toàn bộ lint ngay

Tắt `-Xlint` để né vài banner sẽ làm mất cả khả năng phát hiện comment thực sự sai vị trí. Ưu tiên **sửa cú pháp comment nguồn**, vì lỗi dễ xử lý và tăng chất lượng tài liệu.

## 10. Kết hợp -Xlint, -Xlint:all và -Werror đúng mục tiêu

| Cấu hình | Ý nghĩa | Dùng khi |
|---|---|---|
| `-Xlint:dangling-doc-comments` | Chỉ bật category về doc comment đặt sai | Kiểm tra chuyên biệt trong bài, áp dần cho codebase lớn |
| `-Xlint` | Bật tập warning categories được khuyến nghị | Kiểm tra mã rộng hơn |
| `-Xlint:all` | Bật tất cả lint categories | Phù hợp dự án muốn quality gate toàn diện |
| `-Xlint:all,-dangling-doc-comments` | Bật tất cả trừ category dangling | Chỉ là ngoại lệ **tạm thời** khi nguồn sinh chưa sửa được |
| `-Xlint:dangling-doc-comments -Werror` | Biến warnings của lần compile thành lỗi | CI có baseline sạch |
| `-Xlint:all -Werror` | Fail compilation nếu có bất kỳ warning nào | Codebase đã quản lý đầy đủ các categories |

### Ví dụ lệnh đúng

~~~shell
javac --release 23 -encoding UTF-8 \
  -Xlint:dangling-doc-comments \
  -d build/classes \
  src/main/java/example/docs/GoodDocs.java
~~~

Với Bash/Linux/macOS, dấu `\` nối dòng là cú pháp shell. Với PowerShell, sử dụng **một dòng**:

~~~powershell
javac --release 23 -encoding UTF-8 -Xlint:dangling-doc-comments -d build/classes src/main/java/example/docs/GoodDocs.java
~~~

`--release 23` giới hạn language/API/classfile target; **không phải nguyên nhân bật lint**. Linter đến từ compiler JDK 23+, vẫn có thể chạy khi compile cho một target khác mà compiler hỗ trợ. Nếu mục tiêu là Java 25 LTS, hãy dùng `--release 25` theo nhu cầu thật.

### Negative test với Werror

~~~shell
javac --release 23 -Xlint:dangling-doc-comments \
  -Werror -d build/classes \
  src/test-fixtures/BadDocs.java
~~~

Các đường dẫn là **ví dụ cho file được người học tạo trong repo riêng**. Trong bài học, `BadDocs.java` phải cố ý chứa Javadoc sai vị trí; kết quả mong muốn là **compiler trả exit code khác 0** khi warning xảy ra và `-Werror` được bật. Không hard-code toàn bộ tiếng Anh của diagnostics vì cách diễn đạt có thể thay đổi theo bản build/JDK.

## 11. Thực hành đối chiếu: file sai, file đúng và comment gắn đúng

Hãy dùng **hai file độc lập** trong thư mục thực hành riêng.

### 11.1. BadDocs.java — nguồn cố ý có lỗi

~~~java
/** Đây là ghi chú định mô tả class, nhưng trước package. */
package example.docs;

/** Đoạn tài liệu thừa sẽ bị bỏ qua. */
/** Đoạn ngay trước class là đoạn được dùng. */
@Deprecated
public class BadDocs {

    public /** Sai: comment sau modifier. */
    int number() {
        return 42;
    }

    /// Mô tả method bị tách do dòng trống.

    /// @return chuỗi mặc định
    public String text() {
        return "demo";
    }
}
~~~

Những vấn đề cần tìm:

1. Comment đầu file bị đặt sai với mục đích **mô tả class**.
2. Hai Javadoc đứng liền trước `@Deprecated`, comment đầu có thể bị bỏ qua.
3. Javadoc của `number` xuất hiện **sau `public`**, không trước declaration.
4. Chuỗi Markdown Javadoc của `text` bị tách bởi một dòng trắng không có `///`.

**Đây là nguồn chủ động tạo warning**. Không chạy `-Werror` trong production source; giữ nó trong tài liệu/test-fixtures của dự án thực hành.

### 11.2. GoodDocs.java — nguồn đã sửa

~~~java
package example.docs;

/// Ví dụ tài liệu API được đặt đúng vị trí.
///
/// - Không đặt class Javadoc trước package.
/// - Giữ một comment sát declaration.
@Deprecated
public class GoodDocs {

    /// Trả về số mặc định.
    ///
    /// @return 42
    public int number() {
        return 42;
    }

    /// Trả về một chuỗi minh họa.
    ///
    /// @return chuỗi demo
    public String text() {
        return "demo";
    }
}
~~~

Dùng một file có **cùng public class name với tên file** khi thực hành. Kết quả `GoodDocs` không còn những lỗi vị trí có chủ đích trong `BadDocs`.

### 11.3. Lệnh so sánh

~~~shell
# Dùng thư mục riêng, không trộn nguồn lỗi vào build sản phẩm.
javac -Xlint:dangling-doc-comments -d build/classes BadDocs.java
javac -Xlint:dangling-doc-comments -Werror -d build/classes BadDocs.java

# Sau khi sửa comment:
javac -Xlint:dangling-doc-comments -Werror -d build/classes GoodDocs.java
~~~

**Lưu ý đường dẫn:** Các lệnh ở mục này giả định bạn đã đặt hai file **ngay tại working directory**. Nếu dùng cây `src/test-fixtures` hoặc `src/main/java` như mục trước, hãy thay đường dẫn cho nhất quán. Package `example.docs` không cấm sử dụng `javac -d` với source file ở bất kỳ thư mục nào, nhưng nên sắp xếp nguồn theo package trong một dự án thực tế.

**Không khẳng định số lượng warning cố định.** Compiler có thể cho diagnostics khác nhau về số dòng và thứ tự ở các bản khác nhau; hãy kiểm tra mỗi loại lỗi tồn tại, rồi bảo đảm file đã sửa không có cảnh báo thuộc category này.

## 12. Kết quả khi chạy và cách đọc diagnostics

Lệnh:

~~~shell
javac -Xlint:dangling-doc-comments BadDocs.java
~~~

có thể tạo warning được diễn đạt tương tự:

~~~text
BadDocs.java:<line>: warning: [dangling-doc-comments] ...
~~~

**Đây là dạng output minh họa, không phải bản chép một lần chạy thực tế.** Số dòng và câu chữ tùy compiler. Quan tâm đến:

- **File và vị trí source** đang có comment không được gắn đúng.
- **Category `dangling-doc-comments`** nếu compiler in code cảnh báo.
- Có thêm warnings khác hay không nếu bạn bật `-Xlint:all`.
- **Exit code**: warning đơn thuần thường không ngăn compile; `-Werror` làm compiler fail.

### Chu trình xử lý

~~~mermaid
flowchart TD
    A["javac -Xlint:dangling-doc-comments"] --> B{"Có warnings?"}
    B -->|"Không"| C["Xem tiếp DocLint/Javadoc output"]
    B -->|"Có"| D["Mở file và xem declaration thật"]
    D --> E{"Comment là tài liệu API?"}
    E -->|"Có"| F["Di chuyển trước token đầu tiên<br/>hoặc gộp thành một comment"]
    E -->|"Không"| G["Đổi /** thành /* hoặc //"]
    F --> H["Compile lại với -Werror"]
    G --> H
    H --> I{"Warnings còn?"}
    I -->|"Có"| D
    I -->|"Không"| J["Review HTML + API docs"]
~~~

**Không dùng `javadoc` làm kiểm tra duy nhất** cho những vấn đề này. Javadoc có thể bỏ qua comment bị đặt sai và tạo tài liệu thiếu mô tả mà không thể hiện rõ nguyên nhân như `javac` với lint category chuyên dụng.

## 13. -Xlint:dangling-doc-comments khác -Xdoclint như thế nào?

Đây là hai cơ chế **bổ sung nhau**, không thay thế nhau.

| Vấn đề | `-Xlint:dangling-doc-comments` | `-Xdoclint` / Javadoc DocLint |
|---|---|---|
| Comment nằm sau modifier/annotation | **Đúng mục tiêu** | Có thể không nhìn thấy comment bị bỏ qua |
| Hai comments tài liệu trước một declaration | **Đúng mục tiêu** | Thường chỉ phân tích comment được Javadoc nhận |
| Chuỗi `///` bị cắt bởi dòng trắng | **Đúng mục tiêu** | Có thể chỉ xem phần gần declaration |
| Tag `@param` sai tên tham số | Không kiểm tra | **Nhóm reference/syntax** |
| Link `{@link}` tới type không tồn tại | Không kiểm tra | **Nhóm reference** |
| HTML markup sai | Không kiểm tra | **Nhóm html/syntax** |
| Thiếu mô tả public API | Không kiểm tra | **Nhóm missing** tùy cấu hình/visibility |
| Khả năng truy cập của HTML docs | Không kiểm tra | **Nhóm accessibility** |

Các nhóm DocLint được Oracle mô tả: **`accessibility`, `html`, `missing`, `reference`, `syntax`**. Trong `javac`, `-Xdoclint` được **tắt theo mặc định**, còn `javadoc` có cơ chế kiểm tra DocLint khi sinh tài liệu theo phạm vi đã chọn.

### Ví dụ kiểm hai tầng

~~~shell
# Tầng 1: comment đặt đúng vị trí.
javac --release 23 -Xlint:dangling-doc-comments \
  -d build/classes src/main/java/example/docs/GoodDocs.java

# Tầng 2: kiểm tra nội dung Javadoc và sinh tài liệu.
javadoc -encoding UTF-8 -Xdoclint:all \
  -d build/docs src/main/java/example/docs/GoodDocs.java
~~~

Với JDK và source có public APIs, Javadoc cũng có thể cảnh báo **missing documentation** cho các thành phần không mô tả; phải phân loại thật thay vì tắt DocLint toàn bộ.

### Một ví dụ cho thấy vị trí đúng vẫn có lỗi nội dung

~~~java
/// Cộng hai số nguyên.
///
/// @param first giá trị thứ nhất
/// @return tổng
public static int add(int a, int b) {
    return a + b;
}
~~~

Đây là **method fragment** đặt trong class. Comment nằm trước method nên không có lỗi vị trí, nhưng `@param first` **không tồn tại** trong signature, còn tham số `a` và `b` chưa được tài liệu hóa đúng. `-Xdoclint:all` phù hợp hơn để phát hiện lỗi đó.

**Kết luận:** Từ lúc source được viết đến khi API docs được xuất bản, dùng **lint vị trí + DocLint nội dung + review HTML**.

## 14. @SuppressWarnings và khi nào không nên dùng

Tài liệu Oracle xác nhận có thể bỏ qua warning category cục bộ bằng:

~~~java
@SuppressWarnings("dangling-doc-comments")
~~~

Đặt annotation trên **một declaration bao quanh vị trí cảnh báo** nếu đúng phạm vi và compiler hỗ trợ.

Ví dụ minh họa một class có tài liệu cũ do generator tạo và chưa thể sửa ngay:

~~~java
@SuppressWarnings("dangling-doc-comments")
public final class GeneratedWrapper {
    // Những warnings có thể nằm trong các members thuộc class này.
}
~~~

**Chú ý:** Đoạn này chỉ cho biết cú pháp; nó **không tự tạo warning cần suppress**. Để xác nhận suppression có hiệu lực cho warning cụ thể, hãy kiểm tra warning **trước và sau** với compiler thật. Warning đầu file **trước package** thường không nằm dưới một declaration bao quanh, nên gắn annotation trên một class bất kỳ có thể **không** suppress được.

### Thứ tự ưu tiên khắc phục

1. **Sửa trực tiếp** vị trí comment hoặc gộp các comments thừa.
2. Đổi banner decorative sang comment thường `/* ... */` hay `//` nếu không phải Javadoc.
3. Nếu warning phát ra từ **generated code**, sửa generator/template tại nguồn.
4. Nếu thực sự không kiểm soát được generator, cân nhắc **loại source sinh khỏi một quality gate chuyên biệt** hoặc suppress có phạm vi hẹp và có hạn xử lý.
5. Chỉ trong trường hợp ngoại lệ, cấu hình build tạm thời không bật category này; **ghi rõ lý do và kế hoạch quay lại**.

**Không gắn `@SuppressWarnings("dangling-doc-comments")` trên toàn bộ module như chính sách mặc định.** Làm vậy che lỗi tài liệu mới của những source không liên quan.

## 15. Generated sources và vấn đề false positives khi bật -Werror

Một hệ thống thường sinh source bằng annotation processor, code generator, schema tool hoặc framework. Generated source vẫn có thể chứa:

~~~java
/**
 * ==================================================
 * DO NOT EDIT — GENERATED SOURCE
 * ==================================================
 */
package generated.example;

public final class GeneratedConfig {
}
~~~

Nếu comment đầu file nhằm làm **header chú thích cho người đọc**, nhưng bắt đầu bằng `/**`, compiler có thể xem nó như documentation comment không gắn với declaration mong muốn. Với `-Xlint:all -Werror`, một warning như thế đủ làm build fail.

**Đây không phải lý do từ bỏ linter**. Cần làm rõ ai sở hữu generated source và sửa template.

### Các hướng xử lý theo mức ưu tiên

| Phương án | Ưu điểm | Rủi ro / lưu ý |
|---|---|---|
| Sửa generator dùng `/* ... */` cho file header | **Tốt nhất**: sửa nguyên nhân gốc, warnings biến mất | Có thể cần nâng bản generator |
| Đưa tài liệu thật tới trước class | Javadoc hữu ích, đúng ngữ nghĩa | Không nên biến license thành class docs một cách tùy tiện |
| Compile generated source riêng với lint policy hẹp | Giữ quality gate cho source do nhóm sở hữu | Cần build configuration rõ, tránh tắt quá nhiều |
| Dùng `-Xlint:all,-dangling-doc-comments` tạm | Có thể unblock build | **Mất cảnh báo** category này cho toàn compilation |
| Tắt `-Werror` toàn dự án | Không bị warning mới làm fail | Dễ bỏ qua regression và giảm chất lượng |

**Không khuyến nghị sửa file generated trực tiếp**: generator sẽ ghi đè khi build tiếp theo. Nếu plugin/framework chưa có bản sửa, cập nhật issue và ghi debt có thời hạn.

### Vì sao warning mới có thể “đột nhiên” làm CI đỏ khi nâng JDK?

Một mã nguồn không thay đổi có thể build tốt trên JDK 21/22, nhưng khi chuyển sang compiler **JDK 23+**, category mới bắt đầu được nhận diện trong `-Xlint:all`. Khi có `-Werror`, warning thành lỗi build. Đây là thay đổi **hệ thống chẩn đoán source**, không phải lỗi runtime hoặc thay đổi ý nghĩa Java bytecode.

## 16. Thiết lập Maven và Gradle

### 16.1. Maven — quản lý release và compiler warnings

Một cấu hình tham khảo trong `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.14.1</version>
      <configuration>
        <compilerArgs>
          <arg>-Xlint:dangling-doc-comments</arg>
          <arg>-Werror</arg>
        </compilerArgs>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Đây là **fragment** cần đặt trong một POM hợp lệ, không phải một POM hoàn chỉnh. Phiên bản Maven Compiler Plugin ở đây là **ví dụ đã công bố** và cần kiểm tra phiên bản được tổ chức hỗ trợ trước khi sử dụng; compiler `javac` được chọn phải là **JDK 23+**.

**Quan trọng:** `maven.compiler.release=23` không tự nâng JDK đang dùng để chạy Maven. Nếu Maven/Toolchains chọn javac JDK 21, option `-Xlint:dangling-doc-comments` không được hỗ trợ. Đồng bộ compiler toolchain với CI.

Khi `-Werror` gây lỗi bởi generated sources, hãy sửa generator hoặc cấu hình phân biệt source sets/profiles có chủ đích, không xóa warnings cho tất cả source.

### 16.2. Gradle Kotlin DSL

Một `build.gradle.kts` minh họa:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.encoding = "UTF-8"
    options.compilerArgs.add("-Xlint:dangling-doc-comments")
    options.compilerArgs.add("-Werror")
}
~~~

Đoạn này chọn **compiler JDK 25** nhưng target API/classfile **Java 23**. `options.release` và **compiler JDK** là hai quyết định khác nhau; linter phải tồn tại trong compiler thật.

Cấu hình trên áp dụng cho **mọi JavaCompile task** bao gồm test sources; chỉ làm thế khi codebase sạch warning. Nếu cần rollout từng module, giới hạn đúng task/source set và nêu rõ owner.

### Không khóa target Java 23 chỉ để sử dụng linter

Nếu minimum runtime của ứng dụng là Java 25 LTS, có thể đặt `options.release=25` hoặc `maven.compiler.release=25`. Tùy chọn `-Xlint:dangling-doc-comments` vẫn dùng được; nó không yêu cầu class-file target 23. **JDK 23 là mốc giới thiệu linter, không phải mức target bắt buộc.**

## 17. Bash/PowerShell: smoke test cho comment vị trí

### Bash/Linux/macOS

~~~bash
#!/usr/bin/env bash
set -euo pipefail

java --version
javac --version
mkdir -p build/classes

# File đúng phải compile sạch với quality gate:
javac --release 23 \
  -Xlint:dangling-doc-comments -Werror \
  -d build/classes GoodDocs.java

# File sai phải có warnings, -Werror khiến exit nonzero:
if javac --release 23 \
    -Xlint:dangling-doc-comments -Werror \
    -d build/classes BadDocs.java; then
    echo "ERROR: expected documentation placement warning"
    exit 1
else
    echo "PASS: misplaced comments detected"
fi
~~~

**Đường dẫn giả định:** `GoodDocs.java` và `BadDocs.java` nằm tại working directory nơi chạy script (dù package là `example.docs`); file được tách thành hai lần compile, tránh warning của test âm ảnh hưởng test dương.

### Windows PowerShell

~~~powershell
java --version
javac --version
New-Item -ItemType Directory -Force -Path "build/classes" | Out-Null

javac --release 23 -Xlint:dangling-doc-comments -Werror -d build/classes GoodDocs.java
if ($LASTEXITCODE -ne 0) {
    throw "GoodDocs failed quality gate"
}

javac --release 23 -Xlint:dangling-doc-comments -Werror -d build/classes BadDocs.java
if ($LASTEXITCODE -eq 0) {
    throw "Expected BadDocs compilation to fail"
}

Write-Output "PASS: dangling docs detected"
~~~

**Lưu ý:** Negative test chỉ xác nhận compiler **trả nonzero**. Để tránh false success do một lỗi cú pháp không liên quan, hãy kiểm tra thêm **stderr chứa category `dangling-doc-comments` hoặc thông báo tương đương**. Không cố giữ một câu tiếng Anh diagnostics cố định qua mọi JDK/vendor.

### Nhớ kiểm compiler version

~~~shell
javac --version
javac --help
~~~

Nếu đang sử dụng compiler JDK 21, target `--release 23` đã không hợp lệ và lint category cũng chưa tồn tại; một test âm chỉ dựa vào exit code sẽ dễ cho kết quả sai. Cần kiểm tra toolchain **trước** khi chạy positive/negative tests.

## 18. Kiểm thử theo tình huống biên

| Test case | Input | Điều cần xác minh |
|---|---|---|
| Comment đúng trước class | `/** doc */ public class` | Không có warning dangling vì vị trí |
| Comment đúng trước annotation | `/** doc */ @Deprecated class` | Không cảnh báo placement |
| Comment sau annotation | `@Deprecated /** doc */ class` | Có warning vị trí khi bật lint |
| Comment sau modifier | `public /** doc */ static method` | Có warning vị trí |
| Hai Javadocs cho một declaration | `/** one */ /** two */ class` | Comment thừa được cảnh báo; Javadoc dùng phần sát nhất |
| Class doc đặt trước package/import | Header `/** ... */` rồi package/import | Warning khi không gắn đúng declaration mong muốn |
| Package docs trong package-info.java | `/// ...` ngay trước `package` | Hợp đồng tài liệu package hợp lệ |
| Hai nhóm `///` tách bởi dòng trống | `/// A`, blank, `/// B` | Nhóm đầu có thể dangling |
| Dòng trống trong `///` được đánh `///` | `/// A`, `///`, `/// B` | Một comment Markdown hợp lệ |
| Decorative banner dùng `/***` | Comment nhằm phân cách section | Có thể bị linter xem là Javadoc |
| Decorative banner dùng `/*` | Comment thường | Không bị xem là Javadoc |
| Comment đúng vị trí nhưng `@param` sai | Method signature không khớp | Lint placement không báo; DocLint có thể báo |
| CI dùng `-Werror` | Source có lint warning | Compilation bị dừng |
| Compiler JDK 21 | Lint category chưa được thêm | Không coi test là hợp lệ; phải dùng JDK 23+ |

**Đừng khẳng định mọi dòng code giả định luôn sinh chính xác một warning.** Java compilers có thể báo nhiều diagnostics, và warning số lượng/thứ tự khác nhau theo context. Kiểm tra mục đích từng ca và verify fix làm **mất warning đúng category**.

## 19. Quy trình chuẩn hóa trong code review

### Checklist trước khi merge

- [ ] Javadoc của class/method/field đứng **trước tất cả annotations/modifiers**.
- [ ] Không có documentation comments thừa cho cùng một declaration.
- [ ] `///` liên tiếp; dòng trống trong comment có tiền tố `///`.
- [ ] License/banner dùng comment thường nếu không phục vụ tài liệu API.
- [ ] Package docs nằm trong `package-info.java`; không gửi nhầm tài liệu class lên đầu file.
- [ ] Compiler JDK 23+ bật `-Xlint:dangling-doc-comments` hoặc `-Xlint:all`.
- [ ] Warning mới được sửa tại nguồn, không bị tắt toàn bộ.
- [ ] CI có quy tắc `-Werror` được rollout sau khi baseline sạch.
- [ ] Nếu dùng `@SuppressWarnings`, lý do, scope và thời hạn đều rõ.
- [ ] Generated source/template được kiểm soát, không chỉnh file sinh tạm.
- [ ] `javadoc`/DocLint chạy bổ sung để kiểm tra nội dung, links và tags.
- [ ] Kiểm tra HTML/API docs của những API quan trọng, đặc biệt khi có `///` Markdown.

### Cách rollout với codebase lớn

1. Đo **số lượng warnings hiện có** bằng `-Xlint:dangling-doc-comments` mà chưa dùng `-Werror`.
2. Phân nhóm theo module, source do nhóm sở hữu và generated source.
3. Sửa các lỗi đơn giản: chuyển banner `/**` → `/*`, chuyển doc trước annotation, gộp comments.
4. Kiểm tra tài liệu HTML sau sửa để không vô tình mất thông tin có ích.
5. Tách những warnings từ generator, nâng/fix generator theo kế hoạch.
6. Với module đã sạch, bật `-Werror` hoặc quality gate tương đương.
7. Theo dõi warnings mới và định kỳ rà lại những suppression tạm.

## 20. Phân biệt với các thay đổi Java 23 khác

Module **JAVA_VERSION_JAVA23** nghiên cứu những cải tiến còn áp dụng cho Java hiện đại và phân biệt stable/preview.

| Khả năng | Tình trạng ở JDK 23 | Tình trạng trên JDK hiện hành |
|---|---|---|
| **`-Xlint:dangling-doc-comments`** | **Tooling enhancement mới** | Tiếp tục được `javac` JDK 27 hỗ trợ |
| **Markdown Javadoc `///`** | **Chuẩn, JEP 467** | Tiếp tục trên JDK 25–27 |
| **`javadoc` + DocLint** | Công cụ ổn định | Tiếp tục, kiểm tra nội dung |
| **`javac --release`** | Công cụ ổn định | Tiếp tục, chọn target API/classfile theo runtime tối thiểu |
| **Stream Gatherers** | Preview lần hai (JEP 473) | Final từ Java 24 (JEP 485), **không liên quan lint** |
| **Các preview features Java 23 khác** | Cần bật preview trên đúng JDK 23 | Phải kiểm JEP ở JDK mới; không giữ binary preview cũ |

**Không thêm `--enable-preview` cho `-Xlint:dangling-doc-comments` hay Javadoc Markdown**. Cả hai đã là chức năng chính thức của JDK 23. Khi soạn code mới, ưu tiên toolchain có cập nhật bảo mật và API đã final, không dùng tính năng thử nghiệm đã đổi/ngừng hỗ trợ chỉ để tái hiện hướng dẫn lịch sử.

## 21. Troubleshooting thực tế

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| `invalid flag: -Xlint:dangling-doc-comments` | `javac` quá cũ, trước JDK 23 | Chuyển compiler/toolchain lên JDK 23+ |
| `release version 23 not supported` | Compiler cũ không hỗ trợ target 23 | Dùng `javac --version`/`--help`, chọn target phù hợp |
| Compile thành công nhưng JavaDoc mất mô tả | Comment đặt sai hoặc bị comment khác che | Bật `-Xlint:dangling-doc-comments`, xem thứ tự comments |
| Warning ở ngay đầu file trước `package` | Header `/**` hiểu như Javadoc cho class/package sai vị trí | Chuyển thành `/*` hoặc dùng `package-info.java` cho package docs |
| Warning ở `@Override`/`@Deprecated` | Javadoc đứng sau annotation | Đưa Javadoc lên trước annotation |
| Warning ở method signature | Javadoc chen sau modifier | Đưa lên trước `public`, `static`, ... |
| Warning ở dòng `///` đầu | Chuỗi Markdown Javadoc bị ngắt bởi dòng trắng | Dùng `///` cho dòng trống thuộc comment |
| Warning ở đoạn banner `/****` | Banner bắt đầu bằng `/**` | Đổi thành comment thường |
| `-Werror` làm CI fail sau khi nâng JDK | JDK 23+ thêm category lint mới, warnings giờ thành errors | Sửa source/generator, rollout từng module |
| Suppression không có tác dụng | Annotation không bao quanh vị trí warning, hoặc scope sai | Đưa comment đúng chỗ; kiểm lại warning trong compiler |
| `-Xdoclint:all` báo lỗi dù lint vị trí sạch | Tags/HTML/references sai | Sửa Javadoc content theo DocLint |
| Lint vị trí có warning nhưng Javadoc vẫn sinh HTML | Javadoc bỏ qua comment thừa, dùng comment sát declaration | Đọc warning, sửa để tài liệu không bị mất |
| Build trên IDE được, CI fail | JDK compiler/lint flags khác nhau | Khóa toolchain, in `javac --version` |
| Generated source gây lỗi mà không sửa được file | Generator sinh header `/**` | Sửa template/plugin, không edit output sinh |
| `-Xlint:all,-dangling-doc-comments` khiến warnings biến mất | Category đã bị tắt | Bật lại khi source/generator được sửa |
| `@SuppressWarnings("dangling-doc-comments")` vẫn tạo warning khác | Suppression chỉ áp dụng đúng category | Đọc diagnostic khác, sửa theo mục tiêu riêng |
| Lệnh compile không phát warning nhưng docs sai | Linter chỉ kiểm placement, không kiểm semantics | Chạy Javadoc DocLint và review HTML |

## 22. Bài tập thực hành

1. **Phân loại:** Viết sự khác nhau giữa `/** ... */`, `///`, `/* ... */` và `//`.
2. **Annotation:** Viết một class có Javadoc sau `@Deprecated`, chạy lint, rồi đưa comment lên trước annotation.
3. **Modifier:** Viết một method có Javadoc sau `public`; sửa thành comment trước `public`.
4. **Duplicate:** Đặt hai Javadocs trước class và quan sát comment nào được `javadoc` dùng.
5. **Package:** Viết sai Javadoc class trước `package`, sau đó tạo `package-info.java` cho package docs và chuyển class docs đúng chỗ.
6. **Markdown split:** Viết hai cụm `///` tách bằng một dòng trống, sửa bằng một dòng `///`.
7. **Banner:** Biến một decorative `/**** ... */` thành comment `/* ... */`; giải thích vì sao warning mất.
8. **Warning vs error:** Biên dịch `BadDocs.java` có và không có `-Werror`; so exit status.
9. **Lint all:** So `-Xlint:dangling-doc-comments` với `-Xlint:all` trên cùng nguồn và ghi lại warning categories khác nhau.
10. **DocLint:** Viết một Javadoc method có `@param` sai; chứng minh lint vị trí không thay thế `-Xdoclint:all`.
11. **Generated source:** Giả lập generator tạo header `/**` trước `package`; thiết kế cách sửa ở template.
12. **Suppression:** Với member warning nằm trong class, thử `@SuppressWarnings("dangling-doc-comments")` trên một declaration bao quanh; so kết quả và giải thích giới hạn scope.
13. **Bash:** Viết một quality gate compile positive và negative test; kiểm warning category thay vì chỉ exit code.
14. **PowerShell:** Viết quality gate tương tự với `$LASTEXITCODE`; kiểm toolchain version trước.
15. **Javadoc Markdown:** Đặt `///` trước method có `@Override`, rồi sinh HTML bằng `javadoc` JDK 23+.
16. **Maven:** Đưa flag lint vào Maven Compiler Plugin; bảo đảm compiler thật là JDK 23+ và release đúng runtime tối thiểu.
17. **Gradle:** Đặt `options.compilerArgs`, `options.release` và toolchain độc lập; giải thích thứ tự.
18. **CI rollout:** Lập lộ trình baseline warnings → sửa → `-Werror` cho một codebase nhiều module.
19. **Quality review:** Tạo checklist kiểm tài liệu API có đúng vị trí, nội dung, links và phạm vi.
20. **JDK hiện hành:** Chạy linter trên JDK 23 và một JDK mới hơn; ghi khác biệt (nếu có) về diagnostics nhưng giữ cùng hợp đồng vị trí.
21. **Security:** Giải thích vì sao không đưa secret/token hoặc chi tiết triển khai nhạy cảm vào Javadoc có thể được publish công khai.

**Tiêu chí hoàn thành:** Bạn nhận diện được comment sai vị trí, chạy `javac -Xlint:dangling-doc-comments` để thấy warning, sửa comment trước declaration, biết dùng `-Werror` trong CI, phân biệt `-Xdoclint` và hiểu quy tắc `///` liên tiếp từ Java 23. Không có bước nào đòi hỏi preview.

## 23. Tài liệu tham khảo chính thức và còn hiệu lực

1. Oracle, [JDK 23 Consolidated Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) — chính thức bổ sung `-Xlint:dangling-doc-comments`, ba loại lỗi vị trí, false positives decorative comments và suppression.
2. Oracle, [`javac` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `-Xlint` categories, `-Werror` và `-Xdoclint`.
3. Oracle, [`javac` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — xác nhận category vẫn được hỗ trợ trên JDK hiện hành.
4. Oracle, [`javadoc` — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — quy tắc gắn comment với declaration, comment gần nhất và lint placement.
5. Oracle, [JavaDoc Documentation Comment Specification — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — vị trí hợp lệ của traditional và Markdown docs, package docs, nhiều comments.
6. Oracle, [Markdown in Documentation Comments — JDK 23](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — `///`, dòng liên tiếp, dòng trống và trường hợp dangling.
7. OpenJDK, [JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — tính năng chuẩn từ Java 23.
8. Oracle, [`javadoc` — JDK 23](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html) — DocLint, groups và API docs.
9. Oracle, [`jdk.compiler` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/jdk.compiler/module-summary.html) — `@SuppressWarnings("dangling-doc-comments")`.
10. Oracle, [Markdown in Documentation Comments — JDK 24](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — Javadoc Markdown vẫn được hỗ trợ.
11. OpenJDK, [JEP 247: Compile for Older Platform Versions](https://openjdk.org/jeps/247) — dùng `--release` để khóa language/API/classfile target.
12. Apache Maven, [Maven Compiler Plugin — Documentation](https://maven.apache.org/plugins/maven-compiler-plugin/) — cấu hình javac và `compilerArgs`.
13. Gradle, [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — chọn compiler JDK độc lập với `options.release`.

> **Ghi nhớ:** `-Xlint:dangling-doc-comments` là **tùy chọn javac được bổ sung từ JDK 23**, vẫn có trên JDK 27. Nó phát hiện **documentation comments đặt sai vị trí, thừa hoặc bị cắt khỏi declaration**. Đặt Javadoc **trước annotation/modifier**, giữ `///` **liền nhau**, đưa package docs vào `package-info.java`, và dùng comment `/* ... */` cho banner không phải tài liệu. Kết hợp **lint vị trí + DocLint nội dung + review HTML**; bật `-Werror` khi baseline sạch. **Không cần preview.**
