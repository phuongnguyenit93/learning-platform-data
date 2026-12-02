# Kiểm tra tài liệu được sinh trong quy trình build

> **Chương:** Chất lượng tài liệu · **Module:** `JAVA_VERSION_JAVA23` · **Cập nhật:** 29/11/2026.  
> **Mục tiêu:** biến tài liệu API Java thành **một artifact được biên dịch, kiểm tra và xuất bản có kiểm soát**. Người học sẽ biết đặt cổng CI cho `javadoc`, phân biệt lỗi tài liệu với lỗi source, dùng **DocLint và `-Werror`**, kiểm tra **HTML output, Java symbol links, URL/fragment, accessibility, API coverage và phiên bản**, rồi tích hợp vào **Maven, Gradle và pipeline phát hành**. Javadoc Markdown bằng `///` được chuẩn hóa từ **Java 23 — JEP 467** và tiếp tục có trên **JDK 24–27**; các ví dụ dùng công cụ đang được hỗ trợ, không dựa vào cấu hình Javadoc/Java 8 đã legacy.

## 1. Chất lượng tài liệu phải được kiểm tra ở đầu ra

Một tài liệu API không đạt yêu cầu nếu `javadoc` chạy exit code 0 nhưng người dùng:

- Không thấy **module/package/type** công khai cần tra cứu.
- Nhấn link `[Type#method(int)]` và tới **sai overload**.
- Thấy `[MyType]` dưới dạng chữ thường vì Markdown parser không tạo link.
- Mở liên kết ngoài trỏ tới JDK hoặc dependency **sai phiên bản** hoặc URL 404.
- Không đọc được ví dụ mã, thiếu giải thích lỗi/điều kiện biên, hoặc snippet bị lệch khỏi source.
- Không điều hướng được bằng bàn phím/screen reader do labels, headings hoặc bảng HTML không phù hợp.
- Tải trang docs từ release cũ và không biết **API version** đang xem.

Do vậy cần kiểm tra cả **quá trình sinh** lẫn **sản phẩm đã sinh**:

```mermaid
flowchart LR
    A["Java source + /// và /** docs"] --> B["Compiler/dependency checks"]
    B --> C["javadoc + DocLint + Werror"]
    C --> D["Generated HTML + element-list"]
    D --> E["Local file, href, fragment checks"]
    E --> F["External link/version checks"]
    F --> G["Accessibility + example contract review"]
    G --> H["Versioned docs artifact + publication"]
```

### 1.1. Sáu cổng chất lượng, không thể thay nhau

| Cổng | Cần trả lời | Kiểm tra chính | Chưa thể chứng minh |
| --- | --- | --- | --- |
| **G1 — Source & API surface** | Khai báo Java đúng, những API nào được xuất bản? | `javac`/`javadoc` theo đúng module/source sets | Nội dung mô tả có dễ hiểu không |
| **G2 — Comment semantics** | Tags/references/HTML nhúng có hợp lệ? | `javadoc -Xdoclint:all -Werror` | Mọi URL ngoài còn sống |
| **G3 — Output completeness** | Có trang module/package/class/API index tương ứng? | Kiểm tra `index.html`, `element-list`, pages/coverage | Links bên trong trang đều đúng |
| **G4 — Navigation integrity** | Local links và `#fragment` trỏ đúng file/anchor? | HTML/link checker hoặc parser kiểm tra `href` + `id` | Tài liệu nghiệp vụ được giải thích đúng |
| **G5 — External coherence** | JDK/dependency docs cùng phiên bản và vẫn truy cập được? | `-link`/`-linkoffline` metadata, kiểm tra URLs có giới hạn | Remote site luôn tồn tại trong tương lai |
| **G6 — Usability & release** | Có accessibility, examples và version rõ? | Review trang thật, checks, publish digest/version | API code runtime đúng nếu không chạy tests |

**Định nghĩa “pass” phải có ranh giới:** `javadoc -Werror` PASS là **không còn warnings/errors do tool nhận diện theo cấu hình đó**; không có nghĩa toàn bộ docs hoàn hảo. Công cụ phân tích HTML có thể bắt lỗi mà DocLint chưa phát hiện, và con người vẫn phải đánh giá nội dung nghiệp vụ. <https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html>

## 2. Java 23 là mốc tài liệu, không phải yêu cầu chạy runtime 23

Java 23 (JEP 467) đã hỗ trợ documentation comments Markdown theo dạng:

```java
/// Đại diện một bộ lọc không biến đổi dữ liệu nguồn.
///
/// Xem [java.util.List], [java.util.Map.Entry] và
/// [java.base/java.lang.String#chars()].
///
/// @param <T> kiểu dữ liệu được lọc
public interface Filter<T> {
    /// Kiểm tra một giá trị có được chấp nhận hay không.
    ///
    /// @param value giá trị cần đánh giá
    /// @return `true` nếu bộ lọc chấp nhận
    boolean test(T value);
}
```

- `///` là **tính năng đã chuẩn hóa** trên JDK 23, không yêu cầu `--enable-preview`.
- Nhiều dòng `///` phải **liền nhau**, kể cả dòng trống bên trong comment cần một dòng `///` riêng.
- Java symbol link `[java.util.List]` được **standard doclet** hiểu đặc biệt; Markdown renderer thông thường không nhất thiết hiểu nó.
- `@param`, `@return`, `@throws`, `@see`, `{@link ...}` vẫn là Javadoc tags được hỗ trợ, không biến mất khi viết `///`.
- Một bản JDK mới có thể sinh HTML với layout/anchors khác; **không nên so byte-for-byte HTML từ JDK 23 và 27 rồi quy mọi diff thành regression**.
- Với hệ thống mới cuối 2026, chọn **JDK đang được vendor bảo trì**, ví dụ JDK 25 LTS, làm toolchain phù hợp; dùng Java 23 để hiểu mốc xuất hiện tính năng, không cố giữ một runtime non-LTS cũ.

**Phân biệt:** JEP 467 (Javadoc Markdown **final từ Java 23**) khác **JEP 466 Class-File API Second Preview ở Java 23**, về sau chuẩn hóa bằng JEP 484 ở Java 24. Không bật preview chỉ để làm tài liệu Markdown.

Nguồn: [JEP 467](https://openjdk.org/jeps/467), [JDK 27 Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html).

## 3. Chọn chính xác phạm vi tài liệu cần xuất bản

Mặc định standard doclet sinh tài liệu cho các **public/protected types và members được chọn**. Việc chọn package/module, visibility và nguồn là một phần quan trọng của quality gate.

### 3.1. Các phạm vi khác nhau

| Phạm vi | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Public library API** | Public classes/interfaces, protected members | Các API người tiêu dùng được phép gọi có trang và tags đúng |
| **Internal service docs** | Public APIs trong internal modules, một số package internal | Có policy nội bộ; không vô tình xuất secrets/implementation |
| **Module docs** | `module-info.java` | Có module summary, requires/exports được diễn giải |
| **Package docs** | `package-info.java` | Có package summary, mô tả thiết kế/public contract |
| **Record/enum docs** | Record components, enum constants, annotations | `@param`/`@return` và mô tả values đúng |
| **Deprecated API** | `@Deprecated`/`@deprecated` | Có hướng migration, version và hậu quả |
| **Examples/snippets** | `{@snippet}`, `doc-files/*.md` | Code/paths/regions có thật và đúng API version |

**`-public` không bao gồm protected members**; default `-protected` có thể phù hợp hơn cho framework cho phép kế thừa. Không dùng `-private` làm mặc định khi định publish tài liệu công khai: nó có thể lộ chi tiết private implementation, thậm chí mã nguồn nếu dùng `-linksource`.

### 3.2. Thế nào là đầy đủ?

Không chỉ đếm số lượng trang. Hãy tạo **API surface inventory** từ source/binary/target release và so với danh sách mà doclet thực sự publish:

- Số modules, packages và types public/protected.
- Các public/protected constructors, methods, fields, enum constants.
- Các overload có anchors và signature riêng.
- Cờ deprecated, `@since` và hướng thay thế tương ứng.
- Nội dung description cho package/module và các exported APIs.
- Các APIs chủ chốt có ví dụ và error semantics.

Dấu hiệu bất thường: source thêm 6 public types nhưng docs artifact không thêm trang nào vì Javadoc task chạy **nhầm source set** hoặc chỉ chọn một package. Một build không lỗi cũng có thể phát hành **tài liệu thiếu phần lớn API** nếu tham số source/visibility sai.

### 3.3. Một module mẫu kiểm tra được bằng `javadoc`

Cấu trúc độc lập dùng với JDK 23+:

```text
doc-quality-lab/
  src/
    com.example.docs/
      module-info.java
      com/example/docs/
        package-info.java
        Calculator.java
  docs/                   # javadoc tạo
  out/                    # javac tạo
```

Tệp `module-info.java`:

```java
/// Module minh họa chất lượng Javadoc.
///
/// API công khai nằm trong package [com.example.docs].
module com.example.docs {
    exports com.example.docs;
}
```

Tệp `package-info.java`:

```java
/// Cung cấp các hàm tính toán số nguyên với kiểm tra overflow.
///
/// Kiểu chính là [Calculator]; các phép toán dùng [java.lang.Math].
package com.example.docs;
```

Tệp `Calculator.java`:

```java
package com.example.docs;

/// Cung cấp phép cộng số nguyên có kiểm tra overflow.
///
/// Kết quả của [#sumExact(int, int)] dùng quy tắc của
/// [Math#addExact(int, int)].
///
/// @since 1.0
public final class Calculator {
    private Calculator() {}

    /// Cộng hai số nguyên và báo lỗi khi vượt phạm vi `int`.
    ///
    /// @param left số hạng thứ nhất
    /// @param right số hạng thứ hai
    /// @return tổng của `left` và `right`
    /// @throws ArithmeticException nếu phép cộng bị tràn
    public static int sumExact(int left, int right) {
        return Math.addExact(left, right);
    }
}
```

Mọi `[Type]`/`[Type#method]` trong ví dụ đều trỏ tới **symbol có thật**, không phải URL HTML tự đoán. Đây là **source demo để người học tự tạo ở một workspace riêng**, không phải mã đã chạy trong phạm vi viết bài này.

### 3.4. Build dựa trên đúng JDK mục tiêu

Khi áp dụng Java 23 Markdown Javadoc vào codebase mới:

- Dùng một **JDK mới đủ hỗ trợ `///`** để chạy công cụ `javadoc`.
- Ghi rõ **source/minimum runtime** của library, và cấu hình `--release` khi cần kiểm tra Java SE APIs cũ.
- Test library runtime bằng JVM mục tiêu, vì **build docs không thay integration/compatibility tests**.
- Khi muốn link tới Java SE API theo target JDK 23 thay vì docs JDK 27, kiểm tra platform links và options `--release`/`--source`; đừng tự hard-code JDK 27 links nếu public API không có những classes đó.

## 4. Bắt đầu bằng CLI `javac` và `javadoc`

### 4.1. Kiểm tra environment

```bash
java -version
javac -version
javadoc --version
javadoc --help
```

Ba version đầu ra phải được ghi trong CI evidence. `JAVA_HOME` có thể trỏ khác toolchain Gradle/Maven; kiểm tra **executable thực đang chạy**, không chỉ environment variable. Đối với SDK image tối giản, `javadoc` có thể không được đóng gói: cần dùng JDK/toolchain đầy đủ tại build stage, không bắt buộc đưa công cụ vào runtime image production.

### 4.2. Biên dịch module, sau đó sinh HTML có kiểm tra

Từ thư mục `doc-quality-lab`:

```bash
javac --module-source-path src -d out --module com.example.docs

javadoc \
  --module-source-path src \
  --module com.example.docs \
  -d docs \
  -encoding UTF-8 \
  -Xdoclint:all \
  -Werror \
  -notimestamp
```

Dấu `\` cuối dòng trong ví dụ chỉ là **line continuation của POSIX shell**; Windows PowerShell cần dùng một dòng hoặc dấu backtick PowerShell. Không copy dấu `\` cuối dòng thẳng vào PowerShell.

**Ý nghĩa của từng tham số:**

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `--module-source-path src` | Cho Javadoc biết layout module source |
| `--module com.example.docs` | Chọn module API cần document |
| `-d docs` | Thư mục chứa HTML output |
| `-encoding UTF-8` | Đọc Java source và comments có tiếng Việt đúng |
| `-Xdoclint:all` | Bật tất cả nhóm DocLint |
| `-Werror` | Đánh dấu lỗi nếu có warning; dùng làm gate CI |
| `-notimestamp` | Bỏ timestamp ẩn do tool tạo trong HTML, giúp giảm nhiễu diff |
| `-quiet` (tùy chọn) | Giảm log tiến trình, vẫn giữ warnings/errors |

**Kỳ vọng:** nếu mọi declarations/docs của ví dụ hợp lệ, tool tạo `docs/index.html`, `docs/element-list`, module summary, package summary và trang `Calculator.html`. Tuy nhiên trong bài này **không chạy công cụ** vì phạm vi tác vụ chỉ là viết tài liệu STEP 4; output phải được kiểm tra thực khi người học hoặc CI áp dụng.

### 4.3. Chạy Javadoc ở phạm vi đúng thay vì tự chọn một file ngẫu nhiên

Sai lầm phổ biến: kiểm tra mỗi `Calculator.java` rồi cho rằng cả module đã đủ docs. `javadoc` có thể chỉ sinh trang cho type được chọn, bỏ qua package/module docs không có trong run. Với dự án có nhiều modules, CI phải chọn **đúng modules/packages cần publish**, thậm chí có job aggregation riêng nếu project có nhiều artifact.

Một compiler pass chỉ xác minh source hợp lệ. `javadoc` có thể **thất bại độc lập** nếu `@param` không đúng tên, `@return` trên method `void` hoặc Java symbol link không resolve. Ngược lại, `javadoc` thành công không chứng minh logic `Math.addExact` của ứng dụng đã được kiểm thử.

## 5. Dùng DocLint và `-Werror` đúng mục đích

JDK 27 `javadoc` hỗ trợ **DocLint** để phát hiện vấn đề trong **documentation comments**; theo Oracle, DocLint được bật mặc định ở mức recommended checks, nhưng các dự án nên **nêu rõ cấu hình** khi build CI.

```bash
# Gate nghiêm ngặt:
javadoc -Xdoclint:all -Werror ...

# Có lý do rõ và được phê duyệt cho một dự án đang chuyển đổi:
javadoc -Xdoclint:all,-missing -Werror ...

# KHÔNG dùng để "fix" lỗi API reference:
javadoc -Xdoclint:none ...
```

### 5.1. Năm nhóm DocLint

| Nhóm | Phát hiện điển hình | Cách sửa |
| --- | --- | --- |
| **`reference`** | `{@link MissingType}`, `[Type#missing()]`, `@see` trỏ tới phần tử không tồn tại | Kiểm tra imports, method signature, dependency, module graph |
| **`missing`** | Documentation comments hoặc `@param`/`@return` cần thiết chưa đủ | Thêm mô tả có ý nghĩa, không tạo comment rỗng cho đủ số |
| **`syntax`** | Inline/block tag sai, ký tự đặc biệt không escape | Sửa cú pháp Javadoc/Markdown/HTML |
| **`html`** | HTML tag nesting/cấu trúc không hợp lệ | Sửa raw HTML trong docs |
| **`accessibility`** | `img` thiếu `alt`, bảng thiếu caption/headers phù hợp | Bổ sung semantic text và accessibility metadata |

**Hạn chế:** DocLint **không phải bộ kiểm tra tuân thủ HTML đầy đủ**; nó thường xác định source location tốt hơn downstream HTML checker, nhưng không thể biết mọi `href` bên ngoài còn sống, không đánh giá độ chính xác của lời giải thích nghiệp vụ, và không thay được kiểm thử UI/accessibility.

Nguồn: [Oracle JDK 27 — javadoc DocLint](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html).

### 5.2. Khi nào nên cho phép warnings có chọn lọc?

Nếu thư viện rất lớn chưa thể bổ sung mọi `@param` trong một lần, team có thể áp dụng **hai bước có thời hạn**:

1. Chặn ngay `reference`, `syntax`, `html`, `accessibility`; với `missing` tạm làm backlog có owner.
2. Từng package/module đạt mức tài liệu đã cam kết và chuyển dần sang **`-Xdoclint:all -Werror`** toàn bộ.

`-Xdoclint:all,-missing` là cấu hình có chủ đích để **không xem lỗi thiếu tài liệu là gate**, chứ **không có nghĩa tài liệu đủ**. Ghi exception trong policy, deadline và số diagnostics giảm dần. Không tắt `reference` chỉ vì dependency thiếu; sửa classpath/module path hoặc thêm external metadata.

JDK còn hỗ trợ `@SuppressWarnings("doclint:missing")` để triệt thông báo theo declaration, nhưng đây là **biện pháp ngoại lệ có review**, không nên đặt trên toàn package/module để giấu một backlog lớn.

### 5.3. `-Werror` và exit code

`-Werror` yêu cầu `javadoc` **trả lỗi khi có warnings**. Trong CI, **cần kiểm tra process exit code**, không chỉ đọc một dòng `warning:` trong logs. Các wrappers/plugins có thể có cấu hình riêng khiến task/build **bỏ qua lỗi**, vì vậy cần kiểm tra cả `failOnError` và `failOnWarnings` của Maven/Gradle.

**Không** dùng lệnh `javadoc ... || true`, `continue-on-error: true` hoặc cấu hình bỏ qua warnings rồi tuyên bố gate đã bật. Một pipeline xanh khi Javadoc bị skip cũng không phải “docs PASS”.

## 6. Negative tests: cố ý làm hỏng docs trong một bản sao

Một gate chỉ đáng tin khi chứng minh được nó **thật sự chặn** loại lỗi mình kỳ vọng.

**Làm trong project test hoặc PR thử nghiệm, không cố ý ghi lỗi vào production source.**

| Thay đổi thử | Ví dụ trong `Calculator.java` | Gate nên kích hoạt |
| --- | --- | --- |
| Sai method link | `[Calculator#sumsExact(int, int)]` | DocLint `reference` |
| Sai parameter name | `@param rigth ...` thay `right` | DocLint `reference`/`missing` |
| Thiếu `@return` | Xóa `@return` trong method `int` | DocLint `missing` khi bật |
| HTML không đúng | `<b>chưa đóng` trong doc comment | DocLint `html/syntax` |
| Ảnh thiếu `alt` | `<img src="x.png">` trong docs | DocLint `accessibility` |
| Dangling `///` | Chèn dòng trắng vật lý cắt comment khỏi khai báo | Lint/source + xem docs output |
| URL ngoài 404 | `[site](https://example.invalid/missing)` | **External link checker**, không trông chờ DocLint |
| Local anchor không tồn tại | Link URL tới `#unknown` trong HTML | **Output link/fragment checker** |
| Bỏ module/package khỏi output | Chạy Javadoc chỉ cho một type | **Artifact completeness gate**, không nhất thiết DocLint |

**Một bộ test âm tính hoàn chỉnh không cần cố ý phá toàn bộ checks trong mỗi PR.** Có thể thiết kế một dự án fixture chuyên thử tooling, chạy khi cập nhật JDK, plugin hoặc CI script, để tránh tăng thời gian và log noise.

### 6.1. Bẫy của Markdown: text không phải link

Trong Javadoc Markdown `///`, một tham chiếu như `[List]` thường được standard doclet chuyển thành Java element link, nhưng nếu tác giả đặt bên trong **code span**:

```java
/// Dạng literal `[List]` được hiển thị như code,
/// còn [java.util.List] bên ngoài code span mới là link API.
```

DocLint có thể không báo lỗi ở `[List]` bên trong code span vì đó là **lựa chọn biểu diễn văn bản**, không phải Java element reference. Vì thế cần xem HTML output thay vì chỉ kiểm tra exit code.

**Markdown `///` là final trong JDK 23+**, còn browser/GitHub Markdown parser độc lập **không tự có JavaDoc symbol extensions**. Đừng kiểm tra tài liệu chỉ bằng preview của IDE rồi coi đã thay bước `javadoc`.

## 7. Kiểm tra artifact HTML sau khi build

### 7.1. Bộ tệp tối thiểu

Theo ví dụ module trên, sau Javadoc run hãy kiểm tra:

```text
docs/
  index.html
  element-list
  com.example.docs/
    module-summary.html
    com/example/docs/
      package-summary.html
      Calculator.html
  ... assets/search index khác do standard doclet sinh
```

Một số index/assets/layout có thể đổi giữa các phiên bản JDK; **không hard-code danh sách file toàn phần** cho mọi JDK. Tuy vậy, với public module, **trang module/package/type và `element-list` phải được xác nhận** theo output của toolchain cụ thể.

**Kiểm tra nhanh POSIX shell:**

```bash
test -s docs/index.html
test -s docs/element-list
test -s docs/com.example.docs/module-summary.html
test -s docs/com.example.docs/com/example/docs/package-summary.html
test -s docs/com.example.docs/com/example/docs/Calculator.html
```

Các lệnh này là **smoke checks**: chỉ kiểm tra file tồn tại và không rỗng. Chúng **không kiểm tra mọi hyperlink, internal anchors hoặc HTML semantics**. Với CI cần báo lỗi rõ và giữ artifact khi fail để debug.

### 7.2. Xác minh nội dung, không chỉ tồn tại file

Các câu hỏi nên dùng khi xem `Calculator.html`:

- Có mô tả class và method `sumExact` mà người đọc hiểu được?
- `@param left` / `@param right` có hiện đúng ý nghĩa không?
- `@return`, `@throws ArithmeticException` mô tả đúng contract và điều kiện overflow không?
- Link `[Math#addExact(int, int)]` có dẫn tới overload nhận `int, int` của Java platform?
- Có anchor riêng cho `sumExact(int, int)` khi method được mở từ nơi khác?
- Module/package pages có thể tìm tới `Calculator` theo navigation?
- `@since 1.0` có được hiển thị theo cấu hình xuất bản không?

**Không dùng `grep -q "sumExact"` làm bằng chứng link đúng.** Java text có thể xuất hiện nhưng `href` trỏ sai fragment, hoặc trang bị thiếu nội dung summary/detail. Cần HTML parser/link checker dùng **các URI thực trong generated output**.

### 7.3. Local link checker cần thực hiện gì?

Với mọi link nội bộ (không bắt đầu bằng HTTP/HTTPS):

1. Chuẩn hóa một `href` theo **đường dẫn tương đối của file HTML đang chứa link**.
2. Loại/giải mã query/fragment đúng theo URI/HTML, không dùng string replace tùy tiện.
3. Với `href="Other.html#foo"`: bảo đảm **`Other.html` tồn tại** và bên trong có **`id="foo"`** tương ứng.
4. Với `href="#bar"`: bảo đảm trang hiện tại có fragment `bar`.
5. Kiểm tra case sensitivity theo **môi trường hosting thật**: link có thể chạy trên Windows nhưng 404 trên Linux.
6. Chặn đường dẫn thoát root docs hoặc trỏ tới artifact bị thiếu; đừng dùng link checker để đọc tùy ý file ngoài repo.
7. Thống kê broken targets theo **source page → href → cause**, tránh log chỉ có “error count=5”.
8. Phân biệt expected external URLs, `mailto:` và `javascript:` theo policy thay vì cố xử lý mọi scheme như file path.

**Không viết bộ parser HTML bằng regex đơn giản** để giả định mọi attribute dùng dấu `"`, mọi fragment chưa percent-encode và mọi link nằm một dòng. Dùng một HTML parser/link checker được duy trì, cấu hình allowlist và giới hạn đường dẫn.

### 7.4. Element list là phần của artifact API docs

`element-list` (hoặc `package-list` ở tài liệu non-modular cũ) là metadata mà **Javadoc của project khác sử dụng để tạo external links**. Nếu team chỉ copy `*.html` lên website và quên `element-list`, downstream `-link` có thể thất bại dù người dùng duyệt trang HTML vẫn thấy ổn.

**Không tự sửa metadata bằng tay.** Publish **nguyên output** cùng legal/assets/search index theo policy để các project downstream có thể link chính xác tới modules/packages hiện có. Khi build docs theo module, kiểm tra `element-list` phản ánh modules/packages đã xuất bản.

## 8. Liên kết giữa module và library: kiểm tra cả resolution và website

Liên kết trong `///`:

```java
/// Tham khảo [java.base/] và [java.util.List].
/// API khác: [com.example.commons.api.Parser].
```

có thể trông hợp lệ trong source nhưng có **hai bước khác nhau**:

- `javadoc` cần biết **Java element** từ source/dependencies/module path và import.
- Standard doclet cần biết **HTML documentation target** cho phần tử ở ngoài phạm vi generate.

### 8.1. `-link` và `-linkoffline` vẫn dùng được

```bash
# Cần truy cập metadata docs ở external URL trong lúc build:
javadoc -link https://docs.example.org/commons/api/ ...

# Dùng element-list/package-list đã cache trong CI:
javadoc \
  -linkoffline https://docs.example.org/commons/api/ \
               ./cached-commons-docs \
  ...
```

`docs.example.org` chỉ là tên minh họa; thay bằng website thật đã được tin cậy và publish. `-linkoffline` nhận **hai tham số**: URL sẽ nằm trong `href` của HTML, và vị trí metadata local `element-list`/`package-list` để Javadoc đọc. Nó **không cam kết remote HTTP URL sẽ tồn tại** sau publish.

**Đừng dùng `-link` như cách sửa thiếu dependency:** `-link` không thêm thư viện Java vào module graph; cần `requires` và `--module-path`/classpath thích hợp để resolve types đúng.

### 8.2. Gắn docs Java platform đúng target version

JDK hiện hành có **platform links mặc định**; có `--no-platform-links` nếu muốn tắt. Khi thư viện nhắm `--release 23`, hãy xác nhận output không trỏ nhầm tới một API chỉ tồn tại trong JDK 27. Cấu hình platform links và docs version của dependencies nên **được pin**, không mặc định dùng trang “latest” chưa rõ bản.

Một external link checker phải xử lý:

- HTTP failures (404, 410) so với timeout/429/5xx tạm thời.
- Redirects (301/302) hợp lệ và HTTPS requirement.
- External anchors/`#fragment` có thể không xác minh được bằng `HEAD` đơn thuần.
- Rate limiting và caching để không flood website người khác.
- Quyền mạng của CI, DNS/proxy và chứng thư TLS.
- Không để code/comments từ PR ngoài quyền tin cậy biến link checker thành **SSRF scanner** truy cập internal metadata endpoints. Chặn private-address ranges, localhost và không follow redirects tới mạng nội bộ khi chạy checker trên nội dung PR không tin cậy.

**Có thể tách gate:** local links kiểm tra **bắt buộc từng PR**, external links kiểm tra theo **lịch hoặc trước publish** với retry/policy để giảm flakiness. Nếu link tới tài liệu an toàn/bắt buộc của API công khai bị 404, phải xử lý trước release, không coi “mạng chập chờn” là lời giải mặc định.

## 9. Accessibility và trải nghiệm người đọc

`DocLint accessibility` phát hiện một số lỗi trong documentation comments (ví dụ `img` thiếu `alt`, tables không có ngữ nghĩa cần thiết), nhưng **không thể thay kiểm thử toàn trang**.

| Phần | Nên kiểm tra | Ví dụ hành động |
| --- | --- | --- |
| **Headings** | Một trang có cấu trúc heading logic; không nhảy cấp khó hiểu | Xem generated HTML outline |
| **Link text** | Mô tả đích rõ nghĩa, không lặp “click here” | `[Tài liệu JCA][java.security.Security]` |
| **Images/diagrams** | `alt` đúng ý; diagram phức tạp có mô tả cạnh hình | Review img/figure |
| **Tables** | Header/`th`, caption khi cần, dữ liệu không phụ thuộc màu | HTML accessibility checks |
| **Code** | Mã copy được, snippets không bị render sai | Test snippets và code blocks |
| **Keyboard** | Navigation/search hoạt động, focus nhìn thấy được | Browser/assistive tests |
| **Screen reader** | Tên link, heading, code block có thể hiểu | Review màn hình thực với test assistive |
| **Contrast** | Themes/styling tùy chỉnh không phá độ tương phản | Accessibility audit |
| **Mobile** | Trang API đọc/tìm trên viewport nhỏ | Responsive smoke test |

**Không gọi một website đã đạt “WCAG AA” chỉ vì `-Xdoclint:accessibility` không báo lỗi.** Điều đó cần một quy trình đánh giá riêng, kết hợp automated HTML checks và kiểm tra thực tế với browser/assistive technology.

### 9.1. Nội dung cũng cần được kiểm tra như một hợp đồng API

Ví dụ một method thực tế có thể ném `IllegalArgumentException` khi input không hợp lệ. Nếu Javadoc chỉ ghi “Xử lý input”, người đọc chưa biết tiền điều kiện. Nên kiểm tra review theo checklist:

- **Behavior:** method trả gì, khi nào có side effects, thứ tự gọi quan trọng?
- **Inputs:** nullability, range, encoding, timezone, các trường hợp rỗng.
- **Errors:** exception, retryability, timeout, cancellation, resource cleanup.
- **Concurrency:** thread safety, synchronization, immutable/mutable, backpressure.
- **Security:** authorization, secrets, dữ liệu nhạy cảm, trust boundaries.
- **Compatibility:** `@since`, `@deprecated` và hướng migrate đúng version.
- **Examples:** snippet/CLI dùng được trên **JDK/API target**, không dùng preview đã đổi.
- **Performance:** chỉ ghi cam kết về latency/memory nếu có test/contract phù hợp.

**Không chỉ kiểm tra grammar/markdown formatting.** Một method doc sai `@throws` hoặc không nói rõ thread safety có thể khiến người dùng dùng API sai dù mọi link vẫn hợp lệ.

## 10. Kiểm tra `{@snippet}` và `doc-files/*.md`

Các JDK hiện hành có hỗ trợ `{@snippet}` để trình bày mã ví dụ. Nó hữu ích hơn việc copy một đoạn code dài rồi không kiểm tra tính tương thích:

```java
/// Ví dụ sử dụng:
///
/// {@snippet :
///     int result = Calculator.sumExact(2, 3);
///     System.out.println(result);
/// }
```

**Không nhầm:** Javadoc tạo HTML từ đoạn snippet **không tự chứng minh snippet đã được chạy như một chương trình hoàn chỉnh**. Để kiểm tra logic, lấy ví dụ từ **một file source test có thể biên dịch/chạy**, rồi hiển thị đúng phần đó bằng snippet region nếu phù hợp. Khi snippet nằm ngoài comment, `--snippet-path` và cấu hình packaging phải trỏ tới file thực.

Với **hybrid snippet** (có source nội bộ và external source), Javadoc có cơ chế so khớp nội dung; nếu lệch có thể báo lỗi. Tuy nhiên external snippet đơn giản vẫn có thể tham chiếu file tồn tại nhưng ví dụ nghiệp vụ sai. Do vậy nên có:

1. **Compile/unit test** các example sources đã trích vào docs.
2. **Javadoc parse/snippet gate** kiểm tra tags, paths, regions.
3. **Output check** bảo đảm code hiển thị nguyên vẹn, indentation/escaping đúng.
4. **Review ví dụ** về API version, imports, exception handling và credentials.

Tệp `doc-files/*.md` là tài liệu Markdown bổ sung được standard doclet xử lý, khác với comment `///` nằm trong `.java`. Cần kiểm tra **mọi HTML page phát sinh từ `doc-files`**, không chỉ trang class/module. Đừng publish thẳng raw Markdown file rồi cho rằng website API sẽ tự render giống `javadoc`.

Nguồn: [Oracle JDK 27 — Snippets](https://docs.oracle.com/en/java/javase/27/javadoc/using-snippets.html), [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 11. Tích hợp Maven: tài liệu phải trở thành gate của lifecycle

**Maven không tự chạy Javadoc ở mọi lần `mvn verify` chỉ vì project có một phần cấu hình plugin.** Phải gắn goal vào lifecycle hoặc gọi một goal Javadoc riêng từ CI.

Theo tài liệu **Apache Maven Javadoc Plugin 3.12.0** đang công bố:

- `<doclint>all</doclint>` chọn các nhóm DocLint (tương đương `-Xdoclint:all`).
- `<failOnError>true</failOnError>` khiến plugin thất bại khi tool có lỗi; giá trị mặc định là `true`.
- `<failOnWarnings>true</failOnWarnings>` khiến build thất bại nếu có warnings; **giá trị mặc định là `false`**, phải bật chủ động.
- `javadoc` là goal tạo HTML; `jar` tạo Javadoc JAR; `aggregate` dành cho báo cáo tổng hợp multi-module theo cấu hình.
- `<reporting>` và `<build><plugins>` có semantics khác; chỉ để plugin trong `<pluginManagement>` chưa kích hoạt goal.

### 11.1. Cấu hình `pom.xml` mẫu cho build chất lượng

Đoạn dưới là **phần `build` của một POM Maven đang tồn tại**, không phải tệp POM hoàn chỉnh. Goal `jar` được bind vào `verify` để vừa tạo HTML vừa đóng gói Javadoc JAR:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-javadoc-plugin</artifactId>
      <version>3.12.0</version>
      <configuration>
        <encoding>UTF-8</encoding>
        <doclint>all</doclint>
        <failOnError>true</failOnError>
        <failOnWarnings>true</failOnWarnings>
      </configuration>
      <executions>
        <execution>
          <id>verify-and-package-api-docs</id>
          <phase>verify</phase>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Chạy trong CI:

```bash
./mvnw -B -ntp verify

# Nếu không bind goal vào lifecycle, gọi trực tiếp:
./mvnw -B -ntp \
  org.apache.maven.plugins:maven-javadoc-plugin:3.12.0:javadoc
```

**Kiểm tra hiệu lực:** log phải chứng minh goal đã chạy, failOnWarnings được kích hoạt, và artifact HTML/JAR ở đúng output directory của goal. Đừng đoán mọi phiên bản plugin đều sinh vào cùng đường dẫn; `target/site/apidocs`, `target/reports/apidocs` hoặc output tùy cấu hình có thể khác. Xác định đường dẫn thực từ goal/log và dùng đường dẫn đó cho link checker.

**Không** dùng `-Dmaven.javadoc.skip=true`, `<skip>true</skip>`, Maven profile chưa kích hoạt hoặc `-DskipTests` vô ý trong một job được quảng bá là quality gate đầy đủ. Khi chỉ cần xác minh docs, có thể gọi goal `javadoc` thay vì sản xuất Javadoc JAR.

### 11.2. Multi-module: tách kiểm tra từng module và aggregate

Với repository nhiều Maven modules:

1. **Per-module Javadoc gate** giúp định vị lỗi trong chính module có source/comment hỏng.
2. **Aggregate docs** kiểm tra navigation/cross-module references ở phạm vi người dùng sẽ xem.
3. Build docs cần đúng dependency graph, compile phase và artifacts của modules liên quan.
4. `javadoc:aggregate` theo plugin là **goal báo cáo**; `aggregate-jar` đóng gói tổng hợp, nhưng không nhất thiết thay mọi job per-module.
5. Các module không có Java source cần quy tắc **skip có ghi nhận**, không để output trống bị báo là đã thành công.

Nguồn: [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html), [`javadoc:javadoc` parameters](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html), [`javadoc:aggregate`](https://maven.apache.org/plugins/maven-javadoc-plugin/aggregate-mojo.html).

## 12. Tích hợp Gradle Kotlin DSL: nối `javadoc` vào `check`

Theo **Gradle Java plugin** hiện hành, task `javadoc` được tạo cho main Java source set. `Javadoc.isFailOnError` có mặc định `true`, nhưng **không đồng nghĩa mọi warning chặn build**. Cần thêm `-Werror` và kết nối task vào lifecycle mà CI thực sự gọi.

### 12.1. `build.gradle.kts` mẫu

```kotlin
import org.gradle.api.tasks.javadoc.Javadoc
import org.gradle.external.javadoc.StandardJavadocDocletOptions

plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<Javadoc>().configureEach {
    isFailOnError = true

    val std = options as StandardJavadocDocletOptions
    std.encoding = "UTF-8"
    std.docEncoding = "UTF-8"
    std.charSet = "UTF-8"
    std.addBooleanOption("Xdoclint:all", true)
    std.addBooleanOption("Werror", true)
    std.addBooleanOption("notimestamp", true)
}

tasks.named("check") {
    dependsOn(tasks.named("javadoc"))
}
```

`java-library` là identifier được đặt trong **backticks của Kotlin DSL**. Nếu dự án không có Java source set, custom doclet, hoặc có nhiều modules, điều chỉnh task source/module path tương ứng. Toolchain JDK 25 LTS trong ví dụ chỉ là lựa chọn được hỗ trợ cuối 2026, không ép sản phẩm phải chạy trên 25 nếu compile `--release` và compatibility tests được thiết kế đúng.

Chạy:

```bash
./gradlew --no-daemon clean check

# Hoặc kiểm tra docs riêng:
./gradlew --no-daemon javadoc
```

Output phổ biến là `build/docs/javadoc`, nhưng hãy lấy **output directory thật** nếu task có `destinationDirectory` riêng. Gradle task `check` không tự đảm bảo `javadoc` chạy nếu chưa cấu hình `dependsOn` hoặc chưa gọi task ở CI.

### 12.2. Tại sao dùng `addBooleanOption`?

`-Xdoclint:all` và `-Werror` là **flags không nhận giá trị**. API Gradle `addBooleanOption("Xdoclint:all", true)` sẽ phát đúng flag, khác cách đưa một chuỗi giá trị trống vào `addStringOption`. `isFailOnError=true` giúp Gradle phản ánh lỗi command; `Werror` thay đổi **severity** của các warnings phát sinh từ Javadoc.

Nguồn: [Gradle Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html), [Gradle Javadoc Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.javadoc.Javadoc.html), [Gradle addBooleanOption](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.external.javadoc/-core-javadoc-options/add-boolean-option.html).

## 13. Thiết kế pipeline CI không phụ thuộc vendor

Một pipeline có **hai đường kiểm chứng riêng**: **code tests** và **documentation quality**. Cả hai phải pass trước khi release:

```mermaid
flowchart TD
    A["Checkout exact commit"] --> B["Pin JDK + Maven/Gradle wrapper"]
    B --> C["Compile + unit/integration tests"]
    B --> D["Javadoc + DocLint + -Werror"]
    C --> E{"Code tests PASS?"}
    D --> F{"Doc generation PASS?"}
    E -- "No" --> X["Block release"]
    F -- "No" --> X
    F -- "Yes" --> G["HTML files, local href/fragment, API coverage"]
    G --> H["External links + accessibility + review"]
    H --> I{"Quality gates PASS?"}
    I -- "No" --> X
    E -- "Yes" --> I
    I -- "Yes" --> J["Package versioned docs artifact"]
    J --> K["Stage, smoke-check URLs, then publish"]
```

### 13.1. CI shell job mẫu cho Gradle project ở phần 12

```bash
#!/usr/bin/env bash
set -euo pipefail

java -version
./gradlew --version

# check có dependsOn javadoc như cấu hình minh họa:
./gradlew --no-daemon --stacktrace clean check

# File existence checks — CHƯA phải full HTML QA:
test -s build/docs/javadoc/index.html
test -s build/docs/javadoc/element-list

# Project thật phải thêm maintained HTML link/fragment checker.
echo "Code tests and Javadoc command passed"
```

**Không** tự coi `test -s` là link checker: nó chỉ xác nhận file hiện diện và không rỗng. Local `href`/`id`, module/package navigation, external URLs và accessibility là những bước khác.

### 13.2. Các jobs độc lập với GitHub Actions/GitLab/Jenkins

| Job | Input | Điều kiện PASS |
| --- | --- | --- |
| **Build/test** | Commit SHA, JDK, lockfile | Tests/code quality đạt |
| **Javadoc** | Source, module path, options | Exit 0, DocLint warnings đúng policy |
| **Artifact smoke** | Output docs tree | Trang chính, module/package/type, element-list không rỗng |
| **Local links** | HTML và target anchors | 0 broken local href/fragments |
| **External links** | Docs URLs/metadata có pin version | URLs bắt buộc reachable theo retry/policy |
| **Accessibility** | Generated HTML/representative pages | Automated checks + review có kết quả |
| **Publish** | Artifact đã QA và checksum | Đúng version, immutable, staging URLs PASS |

Có thể chạy code tests và Javadoc song song; chỉ promote khi **cả hai hoàn thành thành công**. Nếu PR đến từ fork/untrusted contributor, job link checker phải bị giới hạn mạng để không biến một URL Javadoc thành yêu cầu truy cập private IP/metadata service, và không cấp publish secrets cho job chạy nội dung chưa review.

### 13.3. Multi-module và docs bị bỏ sót

- Job nhanh theo module cho feedback sớm trên PR.
- Job tổng hợp trước merge/release để kiểm tra cross-module navigation.
- Docs từ thư viện third-party dùng metadata đúng bản; không lấy bản `latest` ngoài kiểm soát.
- Những modules không có Java source phải có skip policy được ghi rõ; không phát HTML rỗng kèm trạng thái PASS.
- Giữ artifact kiểm tra khi fail để người sửa thấy HTML/log thực, nhưng giới hạn thời gian lưu và quyền truy cập.

## 14. Tính tái lập: timestamp và toolchain là đầu vào

JDK 27 `javadoc` hỗ trợ:

```bash
# Bỏ timestamp ẩn trên generated pages để giảm diff:
javadoc -notimestamp ...

# Hoặc ghi timestamp xác định, theo cú pháp ISO 8601:
javadoc --date 2026-11-29T10:00:00+07:00 ...
```

**Không được kết hợp `-notimestamp` và `--date`**. `--date` là option nâng cao và có giới hạn về ngày hợp lệ; nếu chỉ cần build ít nhiễu, `-notimestamp` thường dễ vận hành hơn.

Các biến khác làm thay output ngay cả khi source không đổi:

- JDK/doclet version, locale/time zone, stylesheet/theme/`-windowtitle`.
- Module/source set selection, visibility filters, custom taglets.
- Dependency versions, platform links và external `element-list` metadata.
- Annotation processors/generated source order.
- Build-injected version/hash/date trong `-header` hoặc `-bottom`.
- Snippet/source file changes, search index và asset pipeline.

**Tái lập** là pin tập đầu vào của **một build toolchain**; không phải đòi HTML của JDK 23 và JDK 27 **giống byte-for-byte**. Khi nâng JDK, review diff theo API semantics và điều hướng.

### 14.1. Lưu manifest bằng chứng phát hành

```yaml
# Dữ liệu minh họa, KHÔNG phải syntax Javadoc:
docs:
  source_revision: "commit-sha"
  library_version: "2.3.0"
  jdk_vendor_build: "vendor / JDK 25.0.x"
  build_tool: "pinned Gradle/Maven wrapper"
  output_path: "build/docs/javadoc"
  source_encoding: "UTF-8"
  doclint: "all"
  fail_on_warnings: true
  external_metadata: "version-locked"
  artifact_checksum: "sha256 from verified archive"
  public_url: "/docs/api/2.3.0/"
```

Không đưa secrets/access tokens vào generated HTML, build logs hoặc manifest.

## 15. Đối chiếu tài liệu với hợp đồng API và phiên bản phát hành

Một thư viện có thể biên dịch thành công nhưng **hợp đồng API với người dùng đã đổi**: method bị bỏ, overload mới được thêm, exception contract thay đổi, hoặc min JDK tăng. Doc build phải phản ánh đúng những thay đổi ấy.

| Thay đổi Java API | Dấu hiệu cần có trong docs | Gate bổ trợ |
| --- | --- | --- |
| Thêm public type | Trang type và navigation/package index xuất hiện | API surface inventory |
| Thêm overload | Method signature/anchor riêng, tham chiếu đúng overload | Local fragment checker |
| Đổi tên method | Javadoc link được cập nhật hoặc docs cũ vẫn theo version cũ | DocLint reference + compatibility review |
| Thay visibility/exports | Public docs không lộ internal/private types | `module-info` review + page inventory |
| `@Deprecated` mới | Có `@deprecated` mô tả thay thế và mốc thời gian | API review |
| Tăng minimum JDK | `@since`/platform links phù hợp, ví dụ dùng API có thật ở JDK đó | `--release` + runtime tests |
| Thay nullability/exception | `@param`/`@throws` phù hợp implementation | Unit/contract tests |
| Thay concurrency semantics | Docs phản ánh thread safety, blocking/cancellation | Integration tests |
| Thay serialization/protocol | Docs/`@since`/migration guide đúng version | Compatibility tests |

**Đừng dùng Javadoc thay cho binary compatibility checking.** Các vấn đề như generics erasure, inlining của constant, interface method resolution, module exports và serialization format có thể thay mà documentation gate không tự phát hiện. Kết hợp compiler/ABI checker, unit/integration tests và API review.

### 15.1. Xuất bản theo version, không ghi đè trang cũ

Ví dụ:

```text
/docs/api/2.2.0/
/docs/api/2.3.0/
/docs/api/latest/      # chỉ là alias tới một version cụ thể
```

Người dùng `2.2.0` cần xem API mà ứng dụng họ đang chạy thực sự có, không bị chuyển tới API v2.3.0 rồi nhận gợi ý method chưa tồn tại.

**Yêu cầu release docs:**

- Source commit, library/artifact version và JDK version được ghi nhận.
- URL external dependencies được pin theo version tương ứng, không mặc định `latest`.
- Không xóa old docs trong support window; khi thay URL, dùng redirect có kiểm soát.
- Artifact đã được CI kiểm tra nên được **promote nguyên vẹn** từ staging sang production, không rebuild thầm bằng toolchain khác.
- Có quy trình **rollback publish** nếu xuất sai docs, không rollback Java runtime chỉ vì sửa tài liệu.

### 15.2. Phân biệt “đủ về hình thức” và “đúng về hành vi”

Ví dụ:

```java
/// Tìm giá trị theo khóa và chờ tối đa một thời hạn.
///
/// @param key khóa không được `null`
/// @param timeout thời hạn chờ, phải dương
/// @return giá trị nếu tìm thấy; `null` nếu không có
/// @throws IllegalArgumentException nếu timeout không hợp lệ
public Value find(String key, Duration timeout);
```

`Value` và `Duration` là types minh họa. DocLint có thể chấp nhận tất cả các `@param`, `@return` và `@throws` như văn bản hợp lệ, **nhưng không chứng minh** implementation có thực sự chặn `timeout <= 0`, có trả `null` khi không có dữ liệu, hoặc có tôn trọng timeout dưới tải. Những việc đó cần **contract tests**.

**Nguyên tắc:** DocLint kiểm tra **chất lượng diễn đạt cấu trúc**, còn tests/review xác nhận **tính đúng của lời hứa API**.

## 16. Xử lý sự cố khi kiểm tra tài liệu trong build

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `javadoc: error: cannot find symbol` | Sai import, missing dependency, module graph hoặc method signature | Xác minh source/package, `requires`, classpath |
| `@param` bị cảnh báo/lỗi | Tên parameter trong tag khác khai báo | Sửa tag, không disable `reference` |
| Docs warnings rất nhiều | Public API thiếu mô tả và tags | Ưu tiên public surface, policy `missing` có thời hạn |
| `mvn verify` xanh dù docs có warning | Maven `failOnWarnings` đang mặc định false | Bật `<failOnWarnings>true</failOnWarnings>` |
| `gradle check` xanh nhưng không sinh docs | `javadoc` chưa nằm trong task graph | Thêm `check.dependsOn(javadoc)` hoặc gọi task tường minh |
| Maven `verify` không chạy Javadoc | Plugin chỉ trong `reporting`/`pluginManagement` | Bind execution phase hoặc gọi đúng goal |
| `///` mất phần trước | Dòng trống vật lý không có `///` làm cắt comment | Duy trì comment liền nhau |
| `[Type#method]` hiện literal | Sai Markdown syntax, import/scope hoặc nằm trong code span | Kiểm tra symbol, HTML output và DocLint |
| Chỉ có HTML một class | Javadoc chọn riêng sourcefile, không document module/packages | Chạy với module/package scope |
| `-link` thất bại do mạng | Metadata `element-list` không tải được | Dùng `-linkoffline` từ cache có pin version |
| Local link `#foo` không tìm thấy target | Doclet đổi anchor hoặc hard-code fragment | Dùng Java symbol link, chạy local checker |
| HTML khác mỗi build | Timestamp, JDK, locale, external metadata thay | `-notimestamp`, pin toolchain/options |
| Link checker báo sai ở URI encoded | Parser dùng regex hoặc không normalize URI | Dùng maintained HTML parser/URI logic |
| Browser hiển thị chữ lạ | Encoding source/output không thống nhất | UTF-8, kiểm tra HTTP charset khi publish |
| Trang docs lộ private source | Bật `-private` hoặc `-linksource` không review | Giới hạn public surface và source linking |
| External URL 404 sau publish | Docs website chuyển path/version | Check URLs, version pinning, redirects |
| `element-list` không có | Chỉ copy HTML từng file, bỏ metadata | Publish cả output directory |
| `{@snippet}` hiển thị code sai | Sai region, source/path hoặc snippet drift | Test snippets và kiểm tra HTML |
| Docs job bị skip trên PR | Pipeline branch condition/filter sai | Test negative fixture và task graph |
| Link checker gọi internal IP | URL do PR cung cấp chưa được hạn chế | Network isolation, allowlist, SSRF hardening |
| `@deprecated` có nhưng không có cách migrate | Chưa review nội dung API | Thêm replacement API và thời điểm |
| Tool quá cũ không hiểu `///` | Javadoc của JDK trước 23 | Dùng toolchain JDK 23+ được hỗ trợ |

### 16.1. Đừng chữa lỗi bằng cách làm yếu quality gate

Các cách thường tạo vẻ thành công giả:

```text
-Xdoclint:none
continue-on-error: true
maven.javadoc.skip=true
maven.javadoc.failOnWarnings=false   # khi policy yêu cầu warnings = errors
gradle javadoc.ignoreFailures=true   # không phải cấu hình khuyến nghị
```

**Chú ý:** dòng `gradle javadoc.ignoreFailures=true` ở trên chỉ biểu diễn **một lối nghĩ sai**, không phải khẳng định `Javadoc` task có property `ignoreFailures`. Trên Gradle hãy dùng API thật `isFailOnError` và `-Werror`, không suy ra từ các task type khác.

Nếu bắt buộc tạm bỏ group `missing` trong một legacy module, hãy ghi rõ **phạm vi, lý do, owner, thời hạn** và vẫn bắt buộc chạy `reference/syntax/html/accessibility`. Một pipeline không kiểm tra docs thực sự phải báo trạng thái **SKIPPED**, không phải PASS.

## 17. Case study: tài liệu đã sinh nhưng liên kết hỏng sau nâng API

Giả sử thư viện giả định `com.example.orders` đổi:

```java
// Version 1:
public Result fetch(String id);

// Version 2:
public Result fetch(String id, Duration timeout);
```

Một API consumer còn comment:

```java
/// Gọi [OrderClient#fetch(String)] để lấy dữ liệu.
```

**Phân tích theo cổng:**

1. **Compiler của library v2** có thể PASS vì method mới là khai báo Java hợp lệ.
2. **DocLint reference** của consumer v2 có thể FAIL nếu `OrderClient#fetch(String)` không còn tồn tại và build dùng đúng dependency v2.
3. Nếu comment chứa **raw URL** tới fragment `#fetch(java.lang.String)` của docs v1, DocLint có thể không phát hiện; **HTML link checker hoặc kiểm tra sau publish** mới phát hiện đường dẫn hỏng.
4. Nếu consumer vẫn dùng runtime/JAR v1 thì tài liệu v1 phải tiếp tục truy cập được, không dẫn người dùng v1 tới v2 mà không có cảnh báo.

**Cách khắc phục có kiểm soát:**

- Cập nhật JavaDoc target thành `[OrderClient#fetch(String, Duration)]` với import/fully qualified type hợp lệ.
- Cập nhật semantics của `timeout` trong `@param` và `@throws`, `@since` hoặc migration notes.
- Chạy compiler, Javadoc, DocLint, local fragment checker và API contract tests.
- Publish docs v2 theo URL versioned; giữ v1 docs trong support window.
- Nếu breaking change không được phê duyệt, sửa thiết kế API thay vì chỉ sửa documentation link.

**Bài học:** Không đánh đồng “chạy được Javadoc” với “API consumer có thể dùng đúng library”. Một file HTML có thể hoàn hảo về syntax nhưng sai về compatibility/behavior.

## 18. Checklist trước khi duyệt pull request và phát hành

### Trước khi tạo tài liệu

- [ ] Chọn JDK 23+ cho `///` và dùng phiên bản đang được vendor cập nhật; không cần `--enable-preview` cho JEP 467.
- [ ] Ghi JDK vendor/build, toolchain Gradle/Maven wrapper, dependency versions, source commit.
- [ ] Đặt đúng public/protected API scope, module/package source paths, JDK target release.
- [ ] Java source compile và unit/integration/compatibility tests PASS.
- [ ] `module-info.java`/`package-info.java` có docs khi public modules/packages cần giải thích.
- [ ] Public methods/types có `@param`, `@return`, `@throws`, `@since`, `@deprecated` khi phù hợp, giải thích đúng behavior.
- [ ] Markdown `///` liền nhau, symbol links đúng type/member/overload, không đặt links cần click trong code spans.
- [ ] Snippets và external `doc-files` được chuẩn bị cùng với source/release tương ứng.

### Trong bước `javadoc`

- [ ] Dùng `-Xdoclint:all -Werror` hoặc policy ngoại lệ có owner/thời hạn.
- [ ] Với Maven, `failOnWarnings=true` được bật nếu warnings là errors; goal thực sự chạy trong `verify` hoặc CI.
- [ ] Với Gradle, task `javadoc` nằm trong job/`check` và `addBooleanOption("Werror", true)` có hiệu lực.
- [ ] Exit status được CI kiểm tra, không có `|| true` hoặc ignore failures.
- [ ] Encoding UTF-8 và output charset phù hợp Unicode/tiếng Việt.
- [ ] Không công khai `-private` hoặc `-linksource` khi chưa có security review.
- [ ] `-notimestamp` hoặc reproducibility strategy được áp dụng nhất quán.
- [ ] HTML output chứa `index.html`, `element-list` và các trang API quan trọng.

### Sau khi tạo tài liệu

- [ ] Chạy **local href + fragment checker** trên generated HTML thực, không chỉ file existence.
- [ ] Kiểm tra cross-module links và phiên bản của `element-list`/`package-list`.
- [ ] Kiểm tra external links theo retry/allowlist policy; tách lỗi remote tạm thời và broken links.
- [ ] Accessibility checks kiểm tra labels/alt/headings/tables và review trải nghiệm người đọc.
- [ ] So API surface/`@since`/`@deprecated`/migration notes với release thật.
- [ ] Code snippets được compile/test nếu đang hứa có thể copy chạy, không chỉ render.
- [ ] Documentation archive có commit/version/JDK metadata, checksum và giữ nguyên khi publish.
- [ ] Thử **negative fixture** để chứng minh pipeline thật sự FAIL với JavaDoc reference sai.
- [ ] Không publish docs nếu hard gate FAIL; exceptions có owner, lý do và thời hạn.
- [ ] Giữ versioned docs cũ và redirects nếu người dùng còn sử dụng.
- [ ] Không để public CI link checker truy cập private IP hoặc có publish credentials không cần thiết.

## 19. Câu hỏi ôn tập

**1. `javac` PASS đã đủ để phát hành API docs chưa?** Chưa. `@param`/symbol links/HTML pages có thể sai; phải chạy Javadoc + kiểm tra artifact.

**2. Javadoc Markdown `///` trên Java 23 có phải preview không?** Không. Đây là tính năng chuẩn theo **JEP 467**, còn dùng ở JDK 24–27.

**3. `-Xdoclint:all` và `-Werror` làm hai việc gì?** Option đầu bật nhóm kiểm tra; option sau chuyển warnings thành lỗi, làm command thất bại.

**4. Năm nhóm DocLint là gì?** `accessibility`, `html`, `missing`, `reference` và `syntax`.

**5. Vì sao DocLint PASS không chứng minh mọi URL ngoài sống?** DocLint không truy cập và kiểm tra tất cả remote pages; cần external link checker.

**6. Cần kiểm tra gì ngoài `index.html`?** Module/package/type pages, `element-list`, local `href` và fragments, external links và accessibility.

**7. `failOnWarnings` trong Maven Javadoc Plugin có mặc định chặn warnings không?** Không, mặc định `false`; cần bật `true` theo policy.

**8. Vì sao Gradle `check` đôi khi không chạy Javadoc?** Task `javadoc` riêng, phải nối dependency hoặc gọi trực tiếp.

**9. `-linkoffline` đảm bảo URL ngoài còn tồn tại không?** Không. Nó cho Javadoc metadata local và URL sẽ được gắn vào HTML, remote website vẫn có thể 404.

**10. Có dùng `-notimestamp` cùng `--date` trên JDK 27 được không?** Không. Chọn một.

**11. Vì sao `-linksource` nguy hiểm với public docs?** Nó có thể phơi bày private implementation/source details trong output.

**12. `{@snippet}` được render đúng có chắc Java code chạy đúng không?** Không. Cần compile/test snippet sources và kiểm tra contract.

**13. Một Javadoc link tới `#method(...)` hỏng sau đổi Java version, nên sửa bằng gì?** Ưu tiên Java symbol reference thay vì hard-code URL fragment, sau đó test generated HTML.

**14. Nếu docs generation PASS mà public package chưa được chọn, kết quả có được tính đủ?** Không. Gate API coverage phải phát hiện thiếu module/package/type pages.

**15. Vì sao không nên dùng cùng URL `latest` cho mọi phiên bản docs?** Người dùng library cũ có thể được dẫn tới API mới không tồn tại trong runtime họ dùng; cần versioned docs.

## 20. Tài liệu tham khảo chính thức và hiện hành

1. [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` final từ Java 23.
2. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): trạng thái tại release 23.
3. [Oracle JDK 27 — Javadoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html): standard doclet, CSS, snippets, Markdown.
4. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html): `-Xdoclint`, `-Werror`, `-link`, `-linkoffline`, `-notimestamp`, `--date` và visibility options.
5. [Oracle JDK 27 — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): tags, symbol references, scope, snippets và `doc-files/*.md`.
6. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html): link syntax và comment formatting.
7. [Oracle JDK 27 — Snippets in JavaDoc](https://docs.oracle.com/en/java/javase/27/javadoc/using-snippets.html): external snippets, regions và source references.
8. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compiler options và doc-comment lint.
9. [Apache Maven Javadoc Plugin 3.12.0 — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html): build/report integration.
10. [Apache Maven Javadoc Plugin 3.12.0 — javadoc:javadoc](https://maven.apache.org/plugins/maven-javadoc-plugin/javadoc-mojo.html): `doclint`, `failOnError`, `failOnWarnings` và output behavior.
11. [Apache Maven Javadoc Plugin — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html), [aggregate](https://maven.apache.org/plugins/maven-javadoc-plugin/aggregate-mojo.html): docs JAR và multimodule docs.
12. [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `javadoc` task.
13. [Gradle — Javadoc Task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.javadoc.Javadoc.html): `failOnError`, toolchain, destination.
14. [Gradle — CoreJavadocOptions.addBooleanOption](https://docs.gradle.org/current/kotlin-dsl/gradle/org.gradle.external.javadoc/-core-javadoc-options/add-boolean-option.html): truyền `-Xdoclint` và `-Werror` đúng Kotlin DSL.
15. [JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484 — Class-File API (Final)](https://openjdk.org/jeps/484): phân biệt feature Javadoc Markdown final Java 23 với API bytecode preview cùng thời.

> **Ghi nhớ:** Tài liệu API là **artifact của build**. Cần kiểm tra ở **hai lớp**: `javadoc -Xdoclint:all -Werror` cho comments/tags/references, và **HTML sau khi sinh** cho module/package/type pages, `element-list`, local `href`/fragments, external URLs, accessibility và nội dung hợp đồng API. Maven/Gradle phải chạy gate thật trong CI, không bỏ qua warnings. Javadoc Markdown `///` đã chuẩn hóa từ Java 23 (JEP 467) và tiếp tục được hỗ trợ trên JDK hiện hành; chỉ phát hành docs khi nó **trỏ đúng API, phản ánh đúng behavior và đã được kiểm tra theo phiên bản**.




