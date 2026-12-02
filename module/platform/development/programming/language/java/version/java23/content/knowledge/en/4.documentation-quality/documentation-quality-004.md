# Doclint và kiểm tra tham chiếu không tồn tại

## 1. Vì sao tài liệu Java cần được kiểm tra như một phần của build?

Một thư viện Java có thể **biên dịch, chạy test và phát hành thành công** nhưng tài liệu API lại trỏ tới một class không tồn tại, mô tả sai tên tham số, thiếu giá trị trả về hoặc hiển thị markup bị lỗi. Với thư viện được nhiều nhóm sử dụng, lỗi Javadoc có thể dẫn đến cách gọi API sai, suy đoán nhầm hợp đồng, hoặc làm mất lòng tin vào release.

**DocLint** là bộ kiểm tra tài liệu được cung cấp trong toolchain JDK: nó phân tích những vấn đề phổ biến trong documentation comments, gồm **tham chiếu tới phần tử Java không tồn tại** và một số lỗi cú pháp/HTML/khả năng truy cập cũng như thiếu tài liệu. DocLint được tích hợp vào **`javadoc`** và có khả năng dùng với **`javac`**. Khác với kiểm tra Java syntax, nó đánh giá nội dung **Javadoc**, tức một phần của giao diện mà người dùng API thực sự đọc.

Bài **“Doclint và kiểm tra tham chiếu không tồn tại”** thuộc chương **Chất lượng tài liệu** của module **JAVA_VERSION_JAVA23**. Mục tiêu là nhận diện đúng **loại vấn đề**, tái hiện được một tham chiếu sai, sửa nó tại nguồn và đưa việc kiểm tra vào CI theo một chính sách có thể duy trì.

> **Phạm vi còn áp dụng đến 29/11/2026:** Những nhóm DocLint và cách dùng `-Xdoclint` được tài liệu hóa ở **Oracle JDK 23 và JDK 27**. Cơ chế Markdown documentation comments **`///`** được chính thức hóa bởi **JEP 467 trong Java 23** và vẫn hoạt động ở JDK hiện nay; không cần `--enable-preview` cho Javadoc Markdown. Ví dụ trong bài dùng Java API ổn định, không phụ thuộc các cú pháp preview Java 23 đã thay đổi. Khi xây công cụ mới, dùng một JDK/bản phân phối đang được vendor bảo trì thay vì giữ JDK 23 cũ chỉ để chạy DocLint.

**Kết quả cần đạt:** có thể giải thích **reference** khác **missing**, chạy `javadoc -Xdoclint:all` và `-Werror`, khắc phục `{@link ...}`/`@see`/Markdown reference links bị lỗi, xác minh tài liệu HTML, và biết **những điều DocLint không đảm bảo**.

Nguồn chuẩn: [Oracle JDK 23 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/23/javadoc/javadoc-tool.html), [Oracle JDK 23 — `javadoc` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html), [Oracle JDK 27 — `javadoc` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html), [JEP 467](https://openjdk.org/jeps/467).

## 2. Ba tầng kiểm tra không được trộn lẫn

Khi xử lý một file `Api.java`:

```mermaid
flowchart TD
    A[Java source: declarations + Javadoc] --> B[javac: phân tích Java và type checking]
    A --> C[javadoc + standard doclet]
    C --> D[DocLint: accessibility / html / missing / reference / syntax]
    D --> E{Có diagnostic?}
    E -->|Error| F[Build tài liệu thất bại hoặc có output không đáng tin]
    E -->|Warning| G[-Werror có thể biến thành build failure]
    E -->|Không| H[HTML được sinh]
    G --> H
    H --> I[Review nội dung, liên kết và giao diện thực tế]
```

| Tầng | Nó kiểm tra gì? | Không bảo đảm điều gì? |
| --- | --- | --- |
| **Java compiler** | Source hợp cú pháp, tên và kiểu trong **mã Java**, Java language constraints | Comment mô tả đúng, link Javadoc đúng, ví dụ trong comment chạy được |
| **`javadoc` + DocLint** | Các documentation comments được đưa vào tài liệu, tham chiếu API, thiếu tags, một số cú pháp/HTML/accessibility | Không thay thế mọi HTML conformance checker, không chứng minh câu văn đúng về nghiệp vụ |
| **Review HTML và link checking bổ sung** | Tài liệu hiển thị đúng, điều hướng hữu ích, external URLs còn sống nếu được kiểm tra riêng | Không thay compiler/test nghiệp vụ, không tự bảo đảm source/binary compatibility |

**DocLint không sửa lỗi thay bạn.** Nó báo diagnostic tại dòng source và phân nhóm để kỹ sư điều chỉnh. Khi thấy warning, cần đọc cả **file, vị trí, thông báo, loại tham chiếu, JavaDoc visibility** rồi mới quyết định sửa.

## 3. Năm nhóm kiểm tra của DocLint

Oracle JDK 23 và JDK 27 mô tả năm nhóm:

| Nhóm | Ý nghĩa | Ví dụ | Mức diagnostic thường gặp |
| --- | --- | --- | --- |
| **`reference`** | Tham chiếu tới **Java API elements** không tìm thấy hoặc khai báo sai tên | `{@link MissingType}`, `@see MissingType`, `@param wrongName` | **Error** thường gặp |
| **`missing`** | Thiếu documentation comment hoặc những tags cần có | Public method thiếu `@param` hoặc `@return`; class không có Javadoc | **Warning** thường gặp |
| **`syntax`** | Cú pháp Javadoc thấp tầng không hợp lệ | Inline tag không hợp lệ, `<`/`&` không được escape đúng trong nội dung HTML truyền thống | **Error** thường gặp |
| **`html`** | HTML markup có vấn đề | Thẻ yêu cầu đóng nhưng không đóng, block element nằm trong inline element | **Error** thường gặp |
| **`accessibility`** | Nội dung tài liệu có nguy cơ khó tiếp cận | Ảnh HTML không có thuộc tính `alt`, một số bảng thiếu thông tin cho người đọc hỗ trợ | **Error** có thể xảy ra |

**Hai sự phân biệt đặc biệt quan trọng:**

1. `missing` **không đồng nghĩa `reference`**. Thiếu `@param input` là một vấn đề về **mức độ đầy đủ**; có `@param inputt` khi method chỉ có `input` là **tham chiếu sai tới tên tham số**.
2. Không mặc định mọi warning là lỗi hoặc mọi error chỉ là warning. Oracle chỉ mô tả **mức thường gặp**; thực tế phụ thuộc loại vi phạm, JDK/doclet và tùy chọn. **`-Werror`** yêu cầu `javadoc` **báo lỗi nếu có warning**.

### 3.1. Nhóm `reference` thực sự kiểm tra những gì?

Những tham chiếu phải được giải quyết theo **symbol table và API signatures** của Java, không đơn giản dựa vào một URL có thể mở:

- `{@link Type}`, `{@linkplain Type label}` và `@see Type`.
- `{@link Type#method(parameterTypes)}` hoặc `{@link #method()}`.
- Các link Markdown được nhận diện là **tham chiếu Java element** khi dùng `///`, ví dụ `[String#strip()]`.
- Tên trong `@param` phải khớp formal parameter/type parameter đúng.
- Tên type trong `@throws`/`@exception` phải phù hợp theo quy tắc của JavaDoc.

Đối với Java compiler và DocLint, một method mang tên `strip` **khác** `stripp`; `input` **khác** `imput`; `#method()` **khác** `#method(int)`. Case sensitivity và overload signatures có ý nghĩa.

### 3.2. Nhóm `missing` kiểm tra mức bao phủ tài liệu

Ví dụ:

```java
/// Nhân một số với hai.
public int doubleIt(int number) {
    return number * 2;
}
```

Code compile, reference không nhất thiết sai, nhưng với chính sách `missing` nghiêm ngặt, documentation comment có thể cần **`@param number`** và **`@return`**. Trái lại:

```java
/// Nhân một số với hai.
/// @param numberr số được nhân
/// @return kết quả gấp đôi
public int doubleIt(int number) {
    return number * 2;
}
```

Tên `numberr` không khớp `number`: đây là **reference problem**, đồng thời có thể làm tag hợp lệ cho `number` bị thiếu. Khi điều tra, ưu tiên sửa **tên thực sự được định nghĩa** thay vì tắt nhóm `missing`.

## 4. Cấu hình `javadoc`: tất cả nhóm, từng nhóm và policy CI

### 4.1. Các tùy chọn cần ghi nhớ

| Cú pháp | Tác dụng | Khi nào dùng? |
| --- | --- | --- |
| `-Xdoclint` | Bật kiểm tra DocLint được khuyến nghị | Khi muốn kiểm tra docs trong quá trình phát triển |
| `-Xdoclint:all` | Bật đủ **năm nhóm** | **Baseline chất lượng** của API public |
| `-Xdoclint:reference` | Chỉ bật nhóm **reference** | Tập trung tìm tham chiếu tới Java elements sai |
| `-Xdoclint:reference,missing` | Bật hai nhóm | Kiểm tra symbol links và tags bắt buộc |
| `-Xdoclint:all,-missing` | Tất cả trừ nhóm **missing** | Chuyển đổi repository có nợ thiếu mô tả, vẫn giữ kiểm tra reference/HTML |
| `-Xdoclint:none` | Vô hiệu hóa kiểm tra DocLint | Chỉ dùng khi có lý do rõ, **không khuyến nghị làm gate lâu dài** |
| `-Xdoclint/package:-com.vendor.*` | Loại một vùng package khỏi DocLint theo cú pháp package filter | Khoanh vùng code được quản lý riêng, phải giải thích ngoại lệ |
| `-Werror` | Làm `javadoc` báo lỗi khi có **warnings** | CI muốn failure nếu tài liệu có warnings |
| `-public`, `-protected`, `-package`, `-private` | Xác định tập declarations đưa vào docs | Cố định mức visibility trước khi so diagnostic giữa các lần |

**Mặc định:** Theo Oracle `javadoc` manual của JDK 23/27, DocLint **đã được bật** mặc định. Dù vậy, nên ghi **`-Xdoclint:all` tường minh trong pipeline** để reviewer biết chính sách, và để phát hiện cấu hình build vô tình tắt checks.

**Đặc biệt:** `-Xdoclint:all,-missing` **không hề tắt nhóm `reference`**. Nó có thể hữu ích như **cách chuyển tiếp tạm thời** khi dự án cũ có nhiều public methods thiếu comment, nhưng một tham chiếu `{@link MissingType}` vẫn cần được sửa. Không dùng nó để che lỗi tài liệu không được phép giải quyết.

### 4.2. Các lệnh mẫu

Giả sử source nằm ở `src/demo/docs/ApiDocs.java`:

```bash
# Kiểm tra tất cả nhóm và chỉ sinh phần API public.
javadoc -d docs-out -public -Xdoclint:all \
    -encoding UTF-8 -docencoding UTF-8 \
    src/demo/docs/ApiDocs.java

# Chỉ kiểm tra nhóm reference.
javadoc -d docs-ref-only -public -Xdoclint:reference \
    src/demo/docs/ApiDocs.java

# Tất cả trừ missing, nhưng lỗi reference vẫn được kiểm tra.
javadoc -d docs-migrate -public -Xdoclint:all,-missing \
    src/demo/docs/ApiDocs.java

# CI gate: warnings cũng làm lệnh thất bại.
javadoc -d docs-ci -public -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/demo/docs/ApiDocs.java
```

Các đường dẫn là **minh họa dành cho source bạn tạo trong lab**, không có ý nghĩa source đã tồn tại trong repository học tập. **Chỉ dùng `-Werror` sau khi xác định chính sách warnings**, vì nó áp dụng cho warnings của lệnh `javadoc` nói chung, không chỉ warning `missing`.

### 4.3. Phạm vi được kiểm tra phụ thuộc phạm vi được xuất tài liệu

Theo Javadoc manual, khi chạy qua `javadoc`, DocLint **thông thường kiểm tra những comments được dùng trong generated documentation**. Vì thế:

- `-public` kiểm tra tài liệu API public được xuất; code private thông thường không nằm trong scope.
- `-private` mở rộng đối tượng được đưa vào tài liệu, có thể phát hiện thêm thiếu mô tả và lỗi references.
- `-protected` là mức mặc định về visibility ở công cụ `javadoc`, nhưng tổ chức có thể chọn mức khác.
- Có trường hợp một số private members của serializable classes vẫn xuất trong **Serialized Forms** và được kiểm tra.

Do đó, **“DocLint PASS” phải đi kèm “đã chạy trên tập declarations nào”**. Không lấy PASS của `-public` làm bằng chứng mọi internal/private Javadoc đều không lỗi.

## 5. Ba kiểu tham chiếu: JavaDoc tag, Markdown API reference và URL thường

### 5.1. JavaDoc inline links

Ví dụ hợp lệ:

```java
/** Dùng {@link String#strip()} để loại whitespace. */
public String normalize(String source) {
    return source.strip();
}
```

Ngược lại, comment hợp lệ về **cú pháp Javadoc** nhưng chứa **tham chiếu sai**:

```java
/** SAI: {@link String#stripp()} không thể resolve. */
public String wrongLink(String source) {
    return source.strip();
}
```

Đặt snippet trong một class thực và đưa method vào **phạm vi `javadoc` được xuất**: compiler vẫn có thể biên dịch `source.strip()` bình thường, nhưng nhóm `reference` sẽ gặp `String#stripp()` không tồn tại. Lab ở mục 7 cung cấp một **class độc lập** với nhiều lỗi để bạn quan sát diagnostics thực tế.

### 5.2. Markdown documentation comments từ JDK 23

JEP 467 cho phép dùng link tham chiếu API gọn hơn:

```java
/// Dùng [String#strip()] để loại khoảng trắng.
///
/// Xem thêm [java.util.List] hoặc [the Java String class][String].
public final class MarkdownApiLinks { }
```

Ở đây:

- `[String#strip()]` tương đương liên kết tới một **Java method**.
- `[java.util.List]` tham chiếu tới một **Java class/interface**.
- `[the Java String class][String]` dùng text hiển thị tùy chỉnh; nhãn `String` là một reference Java hợp lệ.
- `[String#copyValueOf(char\[\])]` là cách viết Markdown cần escape dấu ngoặc vuông khi method có **array parameter**.

Tham chiếu tới Java program element phải tồn tại trong bối cảnh mà `javadoc` có thể resolve, tính cả **imports và những dependencies được cung cấp**. Nếu nhãn trông như Java element nhưng không tồn tại, Javadoc có thể báo **reference error**.

**Không phải mọi `[text]` trong Markdown đều bị kiểm tra như Java API link.** Với một **Markdown reference definition** `[label]: https://...`, nhãn được giải theo CommonMark. Một mẫu Markdown không khớp Java program-element syntax có thể được render thành literal text, không tự động biến thành một lỗi JavaDoc. Không được xem “không có error” là bảo đảm mọi link trong prose đều hoạt động.

### 5.3. `@see` và method signatures

```java
/// Chuyển một nhãn thành dạng có thể hiển thị.
///
/// @see String#strip()
public String display(String input) {
    return input.strip();
}
```

Các forms tham chiếu cần đúng type/member và signature:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `{@link String}` | Type |
| `{@link java.lang.String}` | Type với tên đầy đủ |
| `{@link String#strip()}` | Instance method không tham số |
| `{@link #display(String)}` | Method của chính class chứa comment |
| `[String#strip()]` | Markdown link tới method, JDK 23+ |
| `[String#copyValueOf(char\[\])]` | Markdown link với array parameter, cần escape bracket |
| `@see String#strip()` | Link trong phần “See Also” |

Với overload, `#method()` không tự đại diện mọi signature. Dùng đúng **parameter types**, đủ dấu ngoặc và package/imports. Không viết `String.stripp` rồi kỳ vọng Javadoc “đoán gần đúng” như spell checker.

## 6. Cách phân biệt lỗi ký hiệu với lỗi trình bày

Một tham chiếu có nhiều lớp cần kiểm chứng:

```text
Tác giả viết {@link Type#method(int)}
              │
              ▼
Javadoc resolve Type trong classpath/module path/import scope
              │
              ▼
Kiểm tra member + parameter types + visibility / khả năng link
              │
              ▼
Sinh URL/anchor tương ứng vào HTML, nếu có đích tài liệu phù hợp
              │
              ▼
Browser hoặc external link checker kiểm tra điều hướng thực tế
```

**Hai lỗi khác nhau:**

1. **Reference không tồn tại trong Java symbol graph**: ví dụ `String#stripp()`. DocLint `reference` có thể phát hiện ở ngay source. Đây là vấn đề chính của bài.
2. **Một URL HTTP/HTTPS đã lỗi thời**: ví dụ Markdown `[Hướng dẫn](https://example.org/old-page)`. DocLint **không phải công cụ liên tục truy cập HTTP để kiểm tra status 404/redirect/TLS**. Muốn xác minh external links, cần một link checker **riêng**, chạy theo chính sách mạng, retry/rate limit và whitelist.

Đừng dùng `-Xdoclint:reference` như cam kết rằng mọi URL trong HTML đều truy cập được. Ngược lại, một URL trả HTTP 200 **không chứng minh** nó đang trỏ đúng Java member hoặc cung cấp tài liệu phiên bản phù hợp.

### 6.1. `-link` không phải một phép kiểm tra toàn bộ URL

Khi tạo tài liệu cho một thư viện phụ thuộc vào Java SE hoặc thư viện ngoài, `javadoc` có các options như `-link`/`-linkoffline` để cấu hình liên kết tới tài liệu ngoài. Điều đó giúp link tới những phần tử không được xuất trong bộ docs hiện tại, **nhưng không phải giải pháp dò tất cả broken links trên Internet**.

Trong CI:

- Đảm bảo **classpath/module path** chứa types cần resolve.
- Nếu cần link tới tài liệu ngoài, cung cấp external documentation location theo đúng Javadoc version/contract.
- Nếu mạng không ổn định, cân nhắc `-linkoffline` với **metadata docs được chuẩn bị trước**, nhưng vẫn phải kiểm tra link destination và version compatibility.
- Không dùng một URL documentation JDK 21 để khẳng định method chỉ được thêm trong JDK 25 có trang tài liệu tương ứng.

## 7. Lab lỗi có chủ đích: source Java compile được nhưng Javadoc sai

Tạo file `src/docs/qc/BrokenApi.java` trong một **workspace lab riêng**. Đây là ví dụ dùng **Java source ổn định** với Markdown Javadoc `///` từ JDK 23:

```java
package docs.qc;

/// Một API minh họa các lỗi tham chiếu trong documentation.
public final class BrokenApi {
    private BrokenApi() { }

    /// Chuẩn hóa nhãn hiển thị.
    ///
    /// SAI: phương thức [String#stripp()] không tồn tại.
    /// SAI: class {@link docs.qc.MissingType} không tồn tại.
    ///
    /// @param inputt tên tham số sai so với source Java
    /// @see docs.qc.OtherMissingType
    public static String normalize(String input) {
        return input.strip();
    }
}
```

**Vì sao Java code ở trên vẫn hợp lệ?** Biểu thức trong method body chỉ gọi `input.strip()` — API đúng của `String`. Các tên `stripp`, `MissingType`, `OtherMissingType`, `inputt` nằm **trong documentation comments**; compiler không cần tìm chúng để tạo bytecode của method. Chúng trở thành **vấn đề của Javadoc/DocLint**.

### 7.1. Bước 1 — kiểm tra Java compilation

```bash
# Dùng JDK 23 hoặc một JDK mới vẫn hỗ trợ --release 23.
java --version
javac --version
javadoc --version

javac --release 23 -d classes src/docs/qc/BrokenApi.java
```

Đây là lệnh để **người học thực hành**, không phải báo cáo đã chạy trên workspace bài học. `javac` ở chế độ biên dịch thông thường có thể tạo `BrokenApi.class` thành công, dù tài liệu chứa tham chiếu không hợp lệ. Nếu bật thêm DocLint ở `javac`, kết quả có thể khác; xem mục 11.

### 7.2. Bước 2 — chạy `javadoc` với DocLint đầy đủ

```bash
javadoc -d docs-broken -public \
    -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/docs/qc/BrokenApi.java
```

**Kỳ vọng:** lệnh báo diagnostics và thất bại vì các references không thể resolve. Tùy JDK build và doclet, thông báo có thể nói **`reference not found`**, **`invalid reference`**, **`@param name not found`** hoặc biến thể từ ngữ tương đương. **Không giả định chính xác số dòng lỗi hay thứ tự diagnostics** giữa JDK 23 và 27.

| Dòng có vấn đề | Nhóm DocLint | Vì sao? |
| --- | --- | --- |
| `[String#stripp()]` | **reference** | Không có method `stripp()` trên `java.lang.String` |
| `{@link docs.qc.MissingType}` | **reference** | Không có class `MissingType` trong package/context dùng để xây docs |
| `@see docs.qc.OtherMissingType` | **reference** | Target của see-also không tồn tại |
| `@param inputt` | **reference** | Formal parameter thật là `input`, không phải `inputt` |
| Thiếu `@return` | **missing** | Public method trả `String` nhưng không mô tả kết quả |

**Điều cần ghi nhận:** Không phải có `-Werror` thì DocLint mới thấy references sai. Các reference problems nghiêm trọng thường được báo **error ngay cả khi không có `-Werror`**. `-Werror` làm gate cứng thêm với **warnings** như thiếu documentation comment/tag.

### 7.3. Bước 3 — dùng riêng `reference`

```bash
javadoc -d docs-broken-ref -public \
    -Xdoclint:reference \
    src/docs/qc/BrokenApi.java
```

Nếu code và môi trường cùng nhau, bạn vẫn mong thấy vấn đề về `stripp`, hai classes không tồn tại và `inputt`. Nhưng cảnh báo **thiếu `@return`** thuộc `missing` có thể không được báo trong cấu hình chỉ bật `reference`.

**Không coi `-Xdoclint:reference` là “làm Javadoc hợp lệ”**: nó chỉ giới hạn **nhóm kiểm tra**, không sửa source hoặc cam kết HTML/missing/accessibility đạt chuẩn. Để gate phát hành, nên chạy policy rộng hơn.

## 8. Lab sửa lỗi: mẫu Javadoc rõ hợp đồng và link đúng

Tạo file **`src/docs/qc/FixedApi.java`**:

```java
package docs.qc;

/// Cung cấp phép chuẩn hóa nhãn hiển thị.
///
/// Kết quả tương thích với [String#strip()] và xử lý chuỗi Java.
/// Xem thêm kiểu [java.util.List] khi cần xử lý nhiều nhãn.
public final class FixedApi {
    private FixedApi() { }

    /// Loại bỏ whitespace ở đầu và cuối của chuỗi đầu vào.
    ///
    /// Phép này không sửa đổi `String` gốc.
    ///
    /// @param input chuỗi đầu vào, phải khác `null`
    /// @return chuỗi sau khi loại whitespace ở hai đầu
    /// @throws NullPointerException nếu `input` là `null`
    /// @see String#strip()
    public static String normalize(String input) {
        return java.util.Objects.requireNonNull(input, "input").strip();
    }
}
```

**Điểm đã sửa:**

1. `String#stripp()` thành **`String#strip()`**, có thật từ Java 11.
2. `MissingType`/`OtherMissingType` được thay bằng các tham chiếu có thật (`String`, `java.util.List`).
3. `@param inputt` thành **`@param input`**, khớp method signature.
4. Bổ sung **`@return`** cho method trả `String`.
5. Thêm `@throws NullPointerException` tương ứng với chính hành vi `requireNonNull` trong body.
6. Dùng **một nhóm `///` liên tiếp**, kể cả các dòng trống `///`, để không vô tình làm thất lạc main description hay tags.

### 8.1. Chạy lại kiểm tra

```bash
javac --release 23 -d classes src/docs/qc/FixedApi.java

javadoc -d docs-fixed -public \
    -Xdoclint:all -Werror \
    -encoding UTF-8 -docencoding UTF-8 \
    src/docs/qc/FixedApi.java
```

**Kỳ vọng:** với source như trên, JDK hỗ trợ Java 23+ và classpath phù hợp, `javadoc` không còn báo các lỗi references cố ý của bản BrokenApi. Một build ở môi trường cụ thể vẫn có thể báo diagnostic khác nếu option, doclet, classpath hoặc build JDK thay đổi; hãy kiểm tra output và exit code thật.

Mở **`docs-fixed/docs/qc/FixedApi.html`** rồi xác minh **summary, link, method description và các block tags**. Việc kiểm tra không kết thúc ở exit code: một reference có thể resolve nhưng **văn bản mô tả** vẫn thiếu thông tin nghiệp vụ quan trọng.

### 8.2. Kiểm tra điều hướng không đồng nghĩa kiểm tra HTTP

Nếu HTML render text cho `java.util.List` nhưng không tạo link ra một trang Java SE ngoài, hãy kiểm tra **cấu hình external-doc links** (`-link` hoặc `-linkoffline`) thay vì kết luận type `List` không tồn tại. DocLint kiểm tra **Java element name resolution** trong context và documentation rendering có phạm vi riêng; việc tạo/điều hướng các URL bên ngoài còn phụ thuộc cách liên kết external docs.

## 9. Reference resolution: classpath, module path, imports và overloads

### 9.1. Nhiều lỗi “không tồn tại” thực chất là thiếu ngữ cảnh build

Giả sử thư viện ứng dụng chứa:

```java
/// Dùng {@link com.acme.contract.PaymentResult} để trả kết quả.
public void pay() { }
```

Nếu `PaymentResult` **có tồn tại trong dependency**, nhưng khi gọi `javadoc` bạn không cấp đúng **classpath/module path**, DocLint có thể báo **reference not found**. Phải phân biệt:

- **Sai chính tả/không tồn tại thật**: sửa target trong documentation.
- **Target có thật nhưng không nằm trên đường phân giải**: sửa invocation (`--class-path` hoặc `--module-path`, source path, module relationships) phù hợp build.
- **Target đã bị đổi tên/xóa** trong một release dependency: cập nhật docs theo API version thật, không chỉ dùng dependency cũ để né cảnh báo.
- **Target là API internal/private** không nên lộ: cân nhắc viết lại tài liệu trỏ tới public API phù hợp thay vì thêm `--add-exports` tùy tiện chỉ để link xuất hiện.

Không nên che lỗi bằng `-Xdoclint:none` ngay khi thấy “cannot find symbol”. Trước hết **đối chiếu dependency versions** với bộ artifact thực sự dùng trong sản phẩm.

### 9.2. Viết tên đầy đủ khi dễ nhầm

Các references có thể được viết với tên giản lược nhờ imports hoặc fully qualified:

```java
import java.util.List;

/// Trả kết quả dưới dạng [List].
///
/// @see java.util.List
public final class ResultLists { }
```

Trong tài liệu dài, dùng **tên đầy đủ** khi có hai types trùng simple name ở các packages khác nhau. Với method overloads, thêm signature:

```java
/// Xem [String#valueOf(int)] và [String#valueOf(long)].
public final class StringLinks { }
```

Đừng viết một signature không tồn tại rồi quy lỗi cho doclet. JavaDoc cần tìm đúng **member với parameter types tương ứng**; kết quả không giống “tìm kiếm gần đúng” bằng text.

### 9.3. Ví dụ mảng: escape Markdown trước khi resolve Java method

```java
/// Xem [String#copyValueOf(char\[\])].
public final class ArrayLinks { }
```

Trong Markdown link, dấu `[` và `]` của `char[]` cần escape dưới dạng `\[\]` để parser hiểu **label đầy đủ**, sau đó JavaDoc mới có thể resolve Java signature. Nếu không escape, lỗi có thể nằm ở **cú pháp Markdown label** chứ không nằm ở việc `String.copyValueOf(char[])` không tồn tại.

**Không đổi Java method signature để sửa Markdown parser.** Kiểm tra **cả hai tầng**: reference được parse như mong muốn chưa, và target có nằm trong Java symbol graph chưa?

## 10. DocLint và Markdown Javadoc: chỗ nào báo lỗi, chỗ nào chỉ render literal?

JEP 467 cho phép JavaDoc tags và Markdown cùng tồn tại:

```java
/// Chuyển chuỗi thành dạng không có khoảng trắng thừa.
///
/// Tham khảo [String#strip()].
///
/// @param input chuỗi đầu vào
/// @return chuỗi đã được chuẩn hóa
public static String normalize(String input) {
    return input.strip();
}
```

Những điều cần nhớ:

- **`///`** là comment marker trên **mỗi dòng source**, ngay cả dòng trống.
- `[String#strip()]` được Javadoc hiểu là link tới Java element, có thể được nhóm `reference` kiểm tra.
- `@param` và `@return` vẫn là **block tags** nếu nằm đúng vị trí ngoài literal code.
- Markdown **CommonMark** không coi mọi chuỗi trông không đẹp là syntax error. Nếu bạn thiếu closing fence, markup có thể render thành đoạn code lớn hoặc literal text thay vì tạo diagnostic rõ ràng.
- JavaDoc tags **bên trong code spans hoặc fenced/indented code blocks** được xem là **literal**, không thành `@param` hay `{@link}` thật.

Ví dụ một reference **chỉ là văn bản**:

````java
/// Trong ví dụ này, `{@link DoesNotExist}` nằm trong code span.
///
/// ```java
/// // {@link AlsoNotAType}
/// ```
public void showLiteralExamples() { }
````

Đối với file `.java` thật, các dấu backtick bao quanh `{@link DoesNotExist}` làm nó **thuộc code span literal**, còn `{@link AlsoNotAType}` nằm trong code fence. **Không dùng mẫu này để kỳ vọng DocLint tìm ra symbol không tồn tại**: đây là ví dụ về **vùng không resolve tags**.

Một dòng vật lý trống **không có `///`** ở giữa Markdown comment có thể khiến comment bị chia; chỉ nhóm gần declaration nhất được dùng. Vì thế một nhóm chứa bad references bị bỏ đi có thể **không còn được DocLint kiểm tra khi chạy qua `javadoc`**, do nó không nằm trong tài liệu được xuất. Đây là lý do **review source và HTML** vẫn cần ngay cả khi DocLint PASS.

### 10.1. Những link Markdown “trông hợp lý” nhưng không phải program-element links

```java
/// [Giới thiệu dự án](https://example.org/docs) là URL ngoài.
///
/// [Tài liệu chính][project-docs] là một Markdown reference link.
///
/// [project-docs]: https://example.org/docs
public final class ExternalDocs { }
```

Đây là **Markdown links tới HTTP URL**, không phải type/member Java để nhóm `reference` xác minh sự tồn tại. Nếu URL đổi, DocLint không cần gọi HTTP endpoint và **không thể thay external link checker**.

Với những reference definitions trong một Markdown documentation comment, **nhãn phải được định nghĩa trong phạm vi thích hợp**; riêng các reference labels giữa main description và Javadoc block tags có giới hạn theo đặc tả, nên không được phân tán định nghĩa sang comment khác rồi kỳ vọng parser tìm ra.

## 11. `javac` cũng có DocLint, nhưng phạm vi khác `javadoc`

Oracle JDK 23 `javadoc` manual nêu sự khác biệt:

- Khi chạy **`javadoc`**, DocLint mặc định phân tích **documentation comments được sử dụng để sinh tài liệu**. Danh sách chịu ảnh hưởng từ `-public`/`-protected`/`-package`/`-private` và phạm vi packages/modules được đưa vào docs.
- Khi chạy **`javac`**, DocLint dựa vào những tùy chọn **`-Xdoclint...` của compiler** để quyết định comments cần kiểm tra; nó không có cùng cơ chế “chỉ tập comments xuất ra generated HTML” như `javadoc`.
- **`javac` mặc định không bật DocLint**, khác với **`javadoc` mặc định bật DocLint** theo Oracle manuals. Muốn compiler kiểm tra comments, hãy khai báo `-Xdoclint` hoặc `-Xdoclint:all` tường minh.
- `javac` làm nhiệm vụ **biên dịch**, không thay thế bước dựng tài liệu HTML và kiểm tra layout/link rendering của **standard doclet**.

Ví dụ:

```bash
# Chỉ biên dịch Java source với target Java 23.
javac --release 23 -d classes src/docs/qc/FixedApi.java

# Biên dịch và yêu cầu compiler DocLint kiểm tra tất cả nhóm.
javac --release 23 -Xdoclint:all \
    -d classes src/docs/qc/FixedApi.java

# Sinh HTML và áp chính sách DocLint + -Werror của javadoc.
javadoc -public -d docs-fixed -Xdoclint:all -Werror \
    src/docs/qc/FixedApi.java
```

**Tại sao chạy cả hai?** Tích hợp `javac -Xdoclint` có thể hữu ích để phát hiện sớm khi edit source, nhưng **tài liệu phát hành là HTML**: việc thực sự mở nó trong trình duyệt, kiểm tra layout, headings, code examples và các liên kết vẫn là trách nhiệm của bước `javadoc`/review.

**Đừng nghĩ `-Xdoclint` đã bật trên `javac` thì việc `javadoc` luôn tự kế thừa chính sách đó.** Mỗi command/tool invocation cần mang cấu hình rõ ràng trong CI hoặc build-system task tương ứng.

### 11.1. Kiểm tra bổ trợ: `-Xlint:dangling-doc-comments`

Từ **JDK 23**, `javac` có một option sát với bài toán chất lượng tài liệu: **`-Xlint:dangling-doc-comments`** (JDK-8303689). Nó cảnh báo những documentation comments **thừa hoặc đặt sai vị trí** gần declaration; Oracle tiếp tục mô tả cờ này trong JDK 27.

```bash
# Cảnh báo documentation comments dư/thừa hoặc bị đặt sai vị trí.
javac --release 23 -Xlint:dangling-doc-comments \
    -d classes src/docs/qc/FixedApi.java

# Kết hợp kiểm tra tài liệu có tham chiếu sai với kiểm tra vị trí comments.
javac --release 23 -Xdoclint:all -Xlint:dangling-doc-comments \
    -d classes src/docs/qc/FixedApi.java
```

**Phân biệt vai trò:** `-Xdoclint:reference` kiểm tra **các Java elements được nhắc trong documentation comment**; `-Xlint:dangling-doc-comments` giúp tìm **comment không được gắn đúng với declaration** (ví dụ nhóm `///` trước một dòng trắng vật lý). Đây là **hai checks bổ sung**, không thay việc review HTML cuối cùng.

Nếu muốn **CI fail vì compiler warnings**, thêm `-Werror` vào **lệnh `javac`** tương ứng. Cờ `-Werror` ở bước `javadoc` là một invocation **khác**, không tự biến warning của compiler thành lỗi khi compiler chạy ở task riêng.

Nguồn: [Oracle JDK 23 Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html) và [Oracle JDK 27 `javac` manual](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html).

## 12. Giới hạn visibility, classpath và module path

DocLint không chỉ phụ thuộc nội dung comment; nó còn phụ thuộc **bối cảnh phân giải Java source**.

| Yếu tố | Tác động | Hành động đúng |
| --- | --- | --- |
| `-public` | Chủ yếu kiểm tra public API được xuất | Dùng cho public library docs |
| `-protected` | Bao gồm API protected (mức mặc định của `javadoc`) | Phù hợp thư viện thiết kế để subclass |
| `-private` | Phạm vi rộng, có thể lộ internal comments thiếu docs | Chỉ dùng khi thực sự muốn tạo internal docs |
| `--class-path` | Cung cấp classes/dependencies ở classpath | Đảm bảo đúng artifact versions, không kéo dependency cũ để che lỗi |
| `--module-path` | Cung cấp modules trong ứng dụng modular | Kiểm tra readability/exports và module graph thực tế |
| `--source-path` hoặc `-sourcepath` | Chỉ dẫn source tree để Javadoc tìm packages | Tránh chỉ kiểm tra một file mà bỏ các packages còn lại |
| `-subpackages` | Chọn package subtree để sinh docs | Giữ scope nhất quán giữa local và CI |
| `-Xdoclint/package:...` | Giới hạn hoặc loại các packages khỏi DocLint | Dùng như ngoại lệ có chủ đích và lý do ghi nhận |

**Một “reference not found” không nhất thiết là typo.** Nếu target ở một module phụ thuộc, hãy kiểm tra:

1. Tên module/package/type có còn tồn tại trong phiên bản dependency bạn đang dùng không.
2. Module đã có trên module path, và package cần tham chiếu có được xuất/readable theo module graph không.
3. Source path/classpath của task tạo docs có nhất quán với task compile production không.
4. Method có phải overload với signature đúng, hay đã đổi tên/xóa theo version?
5. Tham chiếu có vô tình trỏ sang một internal API không thuộc hợp đồng public?

Nếu compile code đang dùng dependency nhưng `javadoc` fail, kiểm tra **options truyền cho hai tools**. Không kết luận “DocLint có false positive” trước khi so lại classpath/module path và version của chúng.

### 12.1. Các external dependencies và API versioning

Giả sử Javadoc của package `docs.api` có `{@link com.vendor.lib.Result}`. Nếu thư viện `Result` đã đổi package trong bản mới, phải **cập nhật Javadoc** để phản ánh API mới. Chỉ thêm một JAR cũ vào `--class-path` để tài liệu “PASS” có thể tạo **link hợp lệ về mặt symbol** nhưng **sai về hợp đồng sử dụng** của sản phẩm hiện tại.

**Mục tiêu của DocLint là nhất quán tham chiếu với Java symbols mà tool thấy**, không phải tự biết roadmap hay binary compatibility policy của vendor. Cần chạy trên **đúng dependency graph của release**.

## 13. Chính sách xử lý warnings: sửa, ngoại lệ có kiểm soát, không che toàn bộ

### 13.1. Chuyển đổi repository lớn từng bước

Một codebase cũ có hàng nghìn public members thiếu `@param`/`@return` có thể khó bật `-Werror -Xdoclint:all` trong một commit. Có thể chuyển tiếp:

**Giai đoạn 1 — giữ các lỗi nghiêm trọng:**

```bash
javadoc -d docs-stage1 -public -Xdoclint:all,-missing \
    -Werror src/docs/qc/FixedApi.java
```

Lệnh này **không tắt `reference`**. Nó loại nhóm `missing` khỏi DocLint nhưng vẫn yêu cầu references, syntax, HTML và accessibility không có warnings/errors.

**Giai đoạn 2 — giảm nợ `missing`:** Lập báo cáo các public types/methods thiếu comments/tags, ưu tiên APIs được dùng nhiều, lên kế hoạch bổ sung đúng hợp đồng thay vì tạo mô tả rỗng chỉ để “qua lint”.

**Giai đoạn 3 — mở đủ nhóm:**

```bash
javadoc -d docs-strict -public -Xdoclint:all -Werror \
    src/docs/qc/FixedApi.java
```

Lệnh chỉ mang tính minh họa; trong CI của dự án thật, phải thay `FixedApi.java` bằng **toàn bộ API source scope cần phát hành**, và đảm bảo các dependencies có mặt.

### 13.2. Giới hạn package — lựa chọn ngoại lệ rõ ràng

```bash
# Ví dụ: kiểm tra tất cả, nhưng loại package tree legacy
# khỏi DocLint nếu được phê duyệt tạm thời.
javadoc -d docs-packages -Xdoclint:all \
    -Xdoclint/package:-docs.legacy.* \
    -sourcepath src -subpackages docs
```

Điều này **không có nghĩa code legacy an toàn hoặc documentation đã đầy đủ**; nó chỉ là một scope exception. Nên ghi **owner, lý do, ngày rà soát lại**, và giữ một bản thống kê các packages chưa nằm trong gate.

### 13.3. Suppression trên declaration cụ thể

Oracle JDK 23/27 hỗ trợ `@SuppressWarnings` cho DocLint, chẳng hạn:

```java
/// API chuyển tiếp, được quản lý bởi một nhóm khác.
@SuppressWarnings("doclint:missing")
public final class HistoricalAdapter {
    // Ví dụ về annotation scope, không phải mã production hoàn chỉnh.
}
```

`"doclint:missing"` tắt một nhóm cảnh báo cụ thể trong phạm vi được hỗ trợ (có thể ảnh hưởng lexical enclosing declarations theo contract), **không tự làm biến mất nhóm `reference`**. Một `@SuppressWarnings("doclint")` tổng quát có thể che **cả năm nhóm** và nên tránh trừ ngoại lệ cực kỳ có căn cứ.

**Không lạm dụng suppression** để bỏ qua `{@link NonexistentType}`: link đó vô ích với người dùng API dù tool ngừng báo lỗi. Đặt suppression cần có giải thích code review và lộ trình xóa.

## 14. CI gate thực tế: build docs, lưu diagnostics và xác minh exit code

Một pipeline tốt cần **fail rõ**, giữ logs để điều tra và không nhầm lẫn giữa **warning**, **error** và **nội dung HTML sau build**.

### 14.1. Bash/Linux/macOS

Giả sử trong workspace của một dự án riêng, package `docs.qc` chỉ chứa **source đã sửa** (không còn `BrokenApi` của bài lab):

```bash
#!/usr/bin/env bash
set -euo pipefail

mkdir -p reports

javadoc \
  -d reports/api \
  -public \
  -sourcepath src \
  -subpackages docs.qc \
  -encoding UTF-8 \
  -docencoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  2>&1 | tee reports/javadoc.log

echo "JavaDoc quality gate PASSED."
```

**Giải thích:**

- `set -euo pipefail` khiến failure từ `javadoc` không bị `tee` che mất exit code trong Bash.
- `-sourcepath src -subpackages docs.qc` giúp tài liệu bao trùm **cả package subtree**, thay vì chỉ một source file.
- `-public` giữ phạm vi public API. Nếu phát hành protected API, thay bằng `-protected` và giữ nhất quán trong CI.
- `-Werror` làm warning trở thành điều kiện thất bại (ngoài các errors có sẵn).
- `reports/javadoc.log` nên được lưu làm diagnostic artifact **theo chính sách retention và bảo mật logs**.

Nếu cả `BrokenApi.java` và `FixedApi.java` cùng còn nằm trong `src/docs/qc`, gate **phải thất bại** vì BrokenApi chứa lỗi cố ý. Khi thực hành, nên dùng **hai lab workspaces riêng** hoặc chỉ chọn FixedApi trong lần kiểm tra kết quả sửa.

### 14.2. Windows PowerShell

Mẫu tương đương, dùng exit code thật:

```powershell
New-Item -ItemType Directory -Force -Path .\reports | Out-Null

& javadoc -d reports\api -public -sourcepath src -subpackages docs.qc -encoding UTF-8 -docencoding UTF-8 -Xdoclint:all -Werror

if ($LASTEXITCODE -ne 0) {
    throw "JavaDoc quality gate failed with exit code $LASTEXITCODE"
}

Write-Output "JavaDoc quality gate PASSED."
```

Đây là ví dụ để chạy **ở workspace dự án của người học**. Trong PowerShell 5.1, không sao chép `set -euo pipefail` của Bash. Nếu cần ghi log, dùng cơ chế redirect/`Tee-Object` phù hợp và **bảo toàn exit code `javadoc`**, không lấy exit code của lệnh cuối trong pipeline làm bằng chứng mà không kiểm tra.

### 14.3. Tích hợp vào build-system hiện đại

Với Maven/Gradle hoặc một build tool khác, thiết kế **task tạo Javadoc** như một phần của quality gate:

1. Chọn **đúng JDK toolchain** dùng cho release.
2. Cấp cùng **dependencies, source path, module path** như khi build thư viện.
3. Thiết lập **DocLint groups** và chính sách warnings rõ ràng.
4. Chạy tài liệu **trong CI** cho public/protected API cần xuất.
5. Lưu **diagnostic logs và generated HTML** để xem lại khi gate fail.
6. Bật `javac -Xlint:dangling-doc-comments` trong compiler checks khi cần phát hiện comments thừa/sai vị trí.
7. Chạy **smoke tests** kiểm tra nội dung HTML, và **link checker bên ngoài** nếu documentation có nhiều URL HTTP.

Không sao chép một cấu hình plugin version cũ/không còn được vendor hỗ trợ chỉ để minh họa. Cách truyền CLI options vào từng build tool **có thể khác nhau**; xác minh theo phiên bản plugin hiện hành mà dự án thực sự sử dụng.

## 15. Kiểm tra ngoài DocLint: tài liệu hợp lệ có thể vẫn gây hiểu nhầm

DocLint **không bảo đảm đầy đủ về tính đúng đắn của câu chữ**. Ví dụ:

```java
/// Trả về kết quả lớn hơn hoặc bằng 0.
///
/// @return kết quả không âm
public int offset() {
    return -42;
}
```

Mô tả có thể đầy đủ tags và không sai reference, nhưng **sai hợp đồng thực tế của method**. Việc review nguồn, unit tests hoặc executable examples mới giúp phát hiện.

Những nội dung cần kiểm tra độc lập:

| Vấn đề | DocLint có đảm bảo phát hiện? | Cách kiểm tra phù hợp |
| --- | --- | --- |
| `{@link MissingClass}` | **Có thể phát hiện trong nhóm reference** | Chạy Javadoc trên đúng classpath/module path |
| `@param wrongName` | **Có thể phát hiện trong nhóm reference** | Sửa tên theo method declaration |
| Thiếu `@return` | **Có thể phát hiện trong nhóm missing** | Bổ sung mô tả kết quả |
| HTML/attribute bất thường | **Có thể phát hiện một số** | DocLint + HTML accessibility validator nếu cần |
| Một liên kết HTTP trả 404 | **Không bảo đảm** | External URL checker với rate limits |
| Code sample trong prose chạy sai | **Không bảo đảm** | Compile/run snippet tests riêng trên JDK target |
| Javadoc diễn giải sai thread safety hoặc exception semantics | **Không** | Review kỹ thuật với tests/implementation |
| Hai nhóm `///` bị ngắt làm mất paragraph đầu | **Không bảo đảm** | Source diff review + kiểm tra HTML |
| Documentation comment bị đặt thừa hoặc không gắn đúng declaration | **DocLint không bảo đảm** | Bổ sung `javac -Xlint:dangling-doc-comments` từ JDK 23 |
| Nội dung `{@link ...}` nằm trong Markdown code fence | **Không resolve như JavaDoc tag thật** | Kiểm tra cú pháp fence và ý định tác giả |
| Tài liệu link tới version cũ nhưng type vẫn tồn tại | **Không đủ ngữ cảnh nghiệp vụ** | Rà soát release docs và dependency API evolution |

**Đừng nhầm “không có DocLint diagnostic” với “đã có chất lượng tài liệu sản phẩm”.** DocLint là **lớp tự động**, còn một tài liệu tốt cần chính xác về hành vi, rõ điều kiện đầu vào, trả về, ngoại lệ, concurrency, resource lifecycle và security.

## 16. Quy trình điều tra khi nhận diagnostic “reference not found”

Khi `javadoc` báo một tham chiếu không resolve, làm theo thứ tự:

```mermaid
flowchart TD
    A[DocLint: reference not found] --> B{Target có thật trong JDK/dependencies hiện tại?}
    B -->|Không| C[Sửa hoặc xóa link theo public API hiện hành]
    B -->|Có| D{Tên chính xác? package/type/member/signature/case}
    D -->|Sai| E[Sửa tên và overload signature]
    D -->|Đúng| F{Classpath/module-path/source scope đúng?}
    F -->|Không| G[Sửa task javadoc & dependency graph]
    F -->|Có| H{Nó nằm trong literal/code fence hoặc special Markdown link?}
    H -->|Có| I[Đọc lại Markdown/Javadoc syntax]
    H -->|Không| J[Kiểm tra visibility/exports/doclet/JDK version]
    C --> K[Chạy lại DocLint và kiểm tra HTML]
    E --> K
    G --> K
    I --> K
    J --> K
```

**Ví dụ xử lý có căn cứ:**

- `String#stripp()` → sai chính tả, sửa thành `String#strip()`.
- `@param inputt` khi method có `input` → sửa `inputt` thành `input`.
- `com.vendor.Result` không resolve → kiểm tra đúng dependency JAR/module/version; nếu API đã xóa hoặc đổi tên thì sửa reference.
- Markdown `[String#copyValueOf(char[])]` hiển thị sai → xem yêu cầu **escape `[`/`]`** của CommonMark, không sửa chữ ký Java đang tồn tại.
- `[Hướng dẫn](https://...)` dẫn tới trang mất → dùng **external link checker**; đây không phải Java reference resolution.

Trong mọi trường hợp, **sửa nguyên nhân**, tránh tắt `reference` hoặc gắn suppression diện rộng để pipeline “xanh” mà docs của người đọc vẫn sai.

## 17. Các lỗi thường gặp khi tích hợp DocLint

| Dấu hiệu | Nguyên nhân có thể | Cách khắc phục hiện hành |
| --- | --- | --- |
| `reference not found` đối với `String#stripp()` | Method không tồn tại, sai chính tả | Sửa thành `String#strip()` và chạy lại `reference` |
| `@param name not found` | Tag dùng tên khác formal parameter | Đồng bộ `@param` với method signature |
| `@see` tới class lỗi dù code compile | Type không tồn tại, sai package hoặc thiếu dependency trong Javadoc invocation | Kiểm tra package/type và `--class-path`/`--module-path` |
| Chỉ cảnh báo “no @return” | Thiếu block tag mô tả giá trị trả về | Bổ sung `@return` hoặc xem method thật sự có return không |
| Không thấy cảnh báo “missing” | Lệnh dùng `-Xdoclint:reference` hoặc `all,-missing` | Bật `-Xdoclint:all` khi muốn kiểm tra đủ |
| DocLint không phát hiện link tới trang HTTPS 404 | Đó là **external URL**, không phải Java program-element reference | Dùng công cụ kiểm tra HTTP links riêng |
| Source có Markdown link nhưng không báo lỗi dù hiển thị literal | Link không được nhận diện là reference tới Java element, hoặc nằm trong code span/fence | Rà soát Markdown semantics, kiểm tra HTML |
| `javadoc` báo lỗi ở private API mà `-public` trước đây PASS | Scope generation đổi sang `-private` hoặc Serialized Forms | Ghi rõ visibility scope, sửa docs nếu cần |
| `javadoc` FAIL khi dùng `-Werror` dù không có error references | Có warnings khác, như missing docs/tags | Đọc diagnostics; sửa hoặc đặt policy ngoại lệ có kiểm soát |
| Compiler `javac` PASS nhưng CI `javadoc` FAIL | `javac` compilation không bao trùm Docs/DocLint policy | Không coi hai tasks tương đương |
| Warning biến mất sau khi thêm `@SuppressWarnings("doclint")` | Suppression quá rộng | Thu hẹp theo nhóm và giải thích lý do |
| Links trong trang sinh không clickable như mong đợi | External-doc linking hoặc target không được xuất trong docs | Kiểm tra `-link`, API scope, link targets và HTML |
| Cùng source nhưng Javadoc JDK 23/27 cho diagnostics khác nhau | JDK/doclet và scope options khác, docs/markup cải tiến | Pin toolchain theo release, kiểm tra tài liệu JDK đích |
| Đổi `-Xdoclint:none` thì build xanh | Kiểm tra bị vô hiệu hóa, lỗi source vẫn tồn tại | Khôi phục `reference` tối thiểu và lên kế hoạch `all` |
| Source code trong Javadoc fence không được lint như Java | Code nằm trong literal Markdown, không phải chương trình compile thực tế | Dùng snippet compilation/tests nếu yêu cầu tính đúng của ví dụ |
| Paragraph đầu của `///` biến mất khỏi HTML | Có dòng nguồn trắng **không có `///`** chia comment | Giữ dòng `///` trống trong cùng group và review HTML |
| Nhóm `///` dư/sai vị trí nhưng DocLint không báo | Dangling comment không phải document được gắn vào declaration | Thêm `javac -Xlint:dangling-doc-comments` |
| `///` không được nhận diện dù dùng JDK 23+ | Tool invocation có thể đã bật `--disable-line-doc-comments` | Bỏ option vô hiệu hóa nếu muốn dùng Javadoc Markdown |

## 18. Bài tập có đáp án

### Bài tập A — Phân loại lỗi theo DocLint

Cho public method:

```java
/// Trả một chuỗi nhãn.
///
/// Xem [String#stripp()] để chuẩn hóa.
///
/// @param labelName nhãn đầu vào
public String label(String input) {
    return input.strip();
}
```

**Câu hỏi:** có ít nhất những vấn đề nào? Dùng nhóm nào để phát hiện?

**Đáp án:** `[String#stripp()]` sai reference; `@param labelName` không có formal parameter khớp, cũng là reference problem; thiếu `@return` và `@param input` thuộc missing/documentation coverage, tùy diagnostics. `-Xdoclint:reference` tập trung lỗi tên, còn `-Xdoclint:all` kiểm tra thêm thiếu tags. Sửa thành `[String#strip()]`, `@param input` và bổ sung `@return`.

### Bài tập B — Java symbol reference hay URL ngoài?

Xét:

```java
/// Xem [String#strip()] để chuẩn hóa.
///
/// Xem [tài liệu dự án](https://example.org/guide) để cài đặt.
public final class Links { }
```

**Đáp án:** `[String#strip()]` là **Java program-element reference** có thể được DocLint resolve; URL `https://example.org/guide` là **external HTTP link** cần kiểm tra bằng một công cụ/tiến trình khác khi muốn chắc nó còn truy cập được. Không coi DocLint PASS là xác nhận HTTP 200.

### Bài tập C — Sửa lỗi do thiếu dependencies

Một class `PaymentService` dùng dependency `com.example.payment-client`, tài liệu trỏ tới `com.example.payment.Result`. Unit tests/compile có đủ dependency, nhưng `javadoc` báo không tìm thấy `Result`.

**Câu hỏi:** nên tắt `reference` hay sửa build?

**Đáp án:** trước tiên **so sánh dependency graph** của task `javadoc` và task compile, kiểm tra `--class-path`/`--module-path`, package và version của `Result`. Nếu `Result` thực sự đã đổi tên hoặc không còn public, **sửa tài liệu** theo API còn được hỗ trợ. Không tắt `reference` để che lỗi.

### Bài tập D — Thiết kế chính sách chuyển tiếp

Một thư viện public có 400 warnings thiếu `@param` nhưng không có lỗi reference. Đội muốn bật chất lượng tài liệu ngay hôm nay mà không sửa hết comments cùng lúc.

**Đáp án gợi ý:** dùng **`-Xdoclint:all,-missing -Werror`** như một bước chuyển tiếp, giữ `reference/html/syntax/accessibility`, lập danh sách nợ `missing` theo owner và deadline; sửa dần rồi chuyển về **`-Xdoclint:all -Werror`**. Không dùng `-Xdoclint:none` hay `@SuppressWarnings("doclint")` đại trà.

### Bài tập E — Kiểm tra source Markdown bị tách

```java
/// Đây là summary cần giữ.

/// @return giá trị xử lý
public int compute() {
    return 1;
}
```

**Đáp án:** Dòng trắng vật lý chia hai nhóm `///`; summary bị tách, nhóm `@return` nằm gần method nên được chọn. Thay dòng trắng vật lý bằng **`///`**, sinh lại HTML và kiểm tra summary. DocLint có thể báo một số warning về mô tả nhưng **không bảo đảm** phát hiện mọi trường hợp này.

### Bài tập F — Viết tài liệu đúng cho overloaded methods

Giả sử có hai methods `convert(int)` và `convert(long)`, hãy viết hai links để trỏ tới đúng overload:

```java
/// Dùng [#convert(int)] cho số nguyên 32-bit.
///
/// Dùng [#convert(long)] cho số nguyên 64-bit.
public final class Converter {
    private Converter() { }

    /// @param number số nguyên 32-bit
    /// @return số nguyên đã chuyển
    public static String convert(int number) {
        return Integer.toString(number);
    }

    /// @param number số nguyên 64-bit
    /// @return số nguyên đã chuyển
    public static String convert(long number) {
        return Long.toString(number);
    }
}
```

**Đáp án:** Hai references `[#convert(int)]` và `[#convert(long)]` trỏ các overload khác nhau. Chạy DocLint để xác minh cả hai. Đừng thay bằng `[#convert()]` — một signature không tồn tại — chỉ vì muốn viết gọn.

## 19. Checklist chất lượng tài liệu trước khi phát hành

1. **Chọn JDK toolchain đang được vendor hỗ trợ**, đồng nhất với API target của sản phẩm. Javadoc Markdown `///` là ổn định từ JDK 23, không cần preview.
2. **Xác định documentation scope:** public/protected API nào được xuất, source packages/modules và dependencies có đúng không?
3. **Bật DocLint tường minh:** `-Xdoclint:all` trong quality gate mục tiêu.
4. **Kiểm tra references:** `{@link ...}`, `{@linkplain ...}`, `@see`, Markdown `[Type#member()]` và target đã resolve đúng type/signature.
5. **Kiểm tra `@param`:** tên formal parameter/type parameter phải khớp Java declaration.
6. **Kiểm tra `@return` và `@throws`:** đầy đủ và đúng hợp đồng, không chỉ thêm tags rỗng.
7. **Kiểm tra nhóm `syntax/html/accessibility`:** tránh markup sai hoặc tài liệu không phù hợp người dùng hỗ trợ.
8. **Dùng `-Werror` khi chính sách cho phép:** warnings phải được xử lý hoặc có ngoại lệ tạm thời giải thích rõ.
9. **Nếu còn nợ missing docs:** có thể dùng `-Xdoclint:all,-missing` tạm thời, nhưng không tắt `reference`.
10. **Không suppress diện rộng:** mọi `@SuppressWarnings("doclint:...")` hoặc package exemption cần owner và lý do.
11. **Đảm bảo context resolution:** classpath, module path, source path và dependency versions khớp release thực tế.
12. **Phân biệt Java symbols và external URLs:** kiểm tra HTTP links bằng công cụ riêng nếu cần.
13. **Bảo toàn Markdown comment groups:** không xóa dòng `///` trống; theo dõi formatter và code fences.
14. **Chạy `javadoc` trong CI** với source scope đầy đủ, lưu diagnostics/exit code.
15. **Bổ sung `javac -Xlint:dangling-doc-comments`** cho những comments thừa/sai vị trí không được DocLint kiểm tra đầy đủ.
16. **Review generated HTML:** paragraphs, tables, headings, code fences, links và tags của API quan trọng.
17. **Kiểm tra nội dung nghiệp vụ:** mô tả threading, nullability, timeouts, security, exception behavior phải khớp code/tests.
18. **Không tin một lần PASS trên một file:** kiểm tra toàn bộ API packages được phát hành, không chỉ ví dụ `FixedApi.java`.
19. **So sánh theo bản JDK:** docs layout/diagnostics có thể thay đổi; không áp một HTML snapshot cũ lên mọi release.

## 20. Tài liệu chính thức và tham khảo còn áp dụng

1. [Oracle JDK 23 — JavaDoc Tool](https://docs.oracle.com/en/java/javase/23/javadoc/javadoc-tool.html): vai trò của standard doclet, DocLint, cảnh báo về giới hạn kiểm tra và việc cần đọc generated HTML.
2. [Oracle JDK 23 — `javadoc` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): `-Xdoclint`, năm nhóm, `-Xdoclint/package`, `-Werror`, visibility options, classpath/module path.
3. [Oracle JDK 27 — `javadoc` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): xác nhận nhóm DocLint và options tiếp tục áp dụng ở JDK hiện hành.
4. [Oracle JDK 23 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): reference resolution, `{@link}`, `@see`, `@param`, `@throws`, main description, CommonMark links và comment boundaries.
5. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): hợp đồng Javadoc hiện hành về syntax, links, Markdown và tags.
6. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467): cú pháp `///` thành **tính năng chính thức ở JDK 23**.
7. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): Markdown link syntax, reference labels, JavaDoc tags trong code span/fence, và giới hạn CommonMark error diagnostics.
8. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): cú pháp tiếp tục áp dụng trên JDK mới.
9. [Oracle JDK 23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): cách dùng `-Xdoclint` ở compiler, khác với tool tạo HTML.
10. [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): các options compiler hiện hành và mục đích compilation checks.
11. [Oracle JDK 23 — `Elements` API](https://docs.oracle.com/en/java/javase/23/docs/api/java.compiler/javax/lang/model/util/Elements.html): API để annotation processors/tooling đọc documentation comments được gắn với elements.
12. [CommonMark Specification](https://spec.commonmark.org/0.31.2/): reference links, code spans/fences, escaping và những trường hợp Markdown malformed vẫn hiển thị dạng literal.
13. [Oracle JDK 23 Release Notes — JDK-8303689](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): `-Xlint:dangling-doc-comments` kiểm tra documentation comments bị thừa/sai vị trí, vẫn hỗ trợ trong JDK 27.

**Kết luận:** Chất lượng Javadoc không chỉ là số dòng mô tả, mà còn là **khả năng resolve đúng các Java API references**. DocLint `reference` giúp phát hiện `{@link}`, `@see`, Markdown element links hoặc tên `@param` sai; nhóm `missing` phát hiện tài liệu thiếu; `-Xdoclint:all -Werror` cung cấp một cổng kiểm tra cho CI. Tuy vậy, DocLint **không phải công cụ kiểm tra HTTP links hoặc kiểm chứng toàn bộ ngữ nghĩa của prose**. Cần ghép **compiler + DocLint + HTML review + kiểm tra nội dung nghiệp vụ** để tài liệu của Java 23 và các JDK hiện đại thực sự đáng tin cậy.

