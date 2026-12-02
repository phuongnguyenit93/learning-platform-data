# Kiểm tra snippet bằng biên dịch hoặc kiểm thử riêng: từ Javadoc Markdown tới CI đáng tin cậy

> **Chương:** Chất lượng tài liệu  
> **Module:** `JAVA_VERSION_JAVA23` — khảo sát các hướng cải tiến giới thiệu quanh Java 23 còn có giá trị trong Java hiện đại, đặc biệt **Javadoc Markdown, công cụ và thư viện**; phân biệt API đã chuẩn hóa với preview/incubator để chọn đúng cơ chế theo JDK mục tiêu.  
> **Trạng thái:** đối chiếu **29/11/2026** với tài liệu **Oracle JDK 27**. `{@snippet}` là tính năng **chính thức từ JDK 18 (JEP 413)**; Markdown documentation comments `///` là tính năng **chính thức từ JDK 23 (JEP 467)**. **Không cần** `--enable-preview` hoặc `--add-modules` cho hai cơ chế này. Các bài kiểm tra cần chạy bằng toolchain JDK/vendor còn được hỗ trợ; không khuyên xây production mới trên bản JDK 23 đã hết vòng đời feature release.

## 1. Vấn đề thực tế: tài liệu hiển thị đẹp chưa chắc code đúng

Một ví dụ trong tài liệu API có thể trông rất hợp lý:

```java
var result = Integer.parseInt("12x");
System.out.println(result); // "12" — SAI: NumberFormatException
```

Markdown parser vẫn render mã thành HTML. `javadoc` có thể tạo một trang API hợp lệ. DocLint có thể không báo lỗi, vì **nội dung Java của ví dụ không được biên dịch hoặc chạy**. Người dùng sao chép code sẽ gặp lỗi hoặc kết quả khác mô tả.

Các lỗi thường xuyên gặp khác:

- Ví dụ dùng một **method đã đổi tên** sau khi nâng dependency.
- File snippet chứa Java source **có lỗi cú pháp**, nhưng Javadoc vẫn nhúng text bình thường.
- Code **compile được nhưng sai hành vi**, như xử lý `null`, Unicode, múi giờ, tiền tệ hoặc ngoại lệ.
- Documentation của API đã đổi nhưng **snippet cũ** tiếp tục dùng kiểu trả về, default value hoặc exception contract cũ.
- Ví dụ chứa **preview API của JDK 23** trong khi production đã chuyển sang **API final** của JDK 24/25; muốn chạy phải bật những cờ không còn phù hợp.
- Tệp bên ngoài chứa logic đúng nhưng Javadoc **trỏ nhầm vùng** (`region`) hoặc file cũ, nên người đọc thấy snippet khác code được test.
- Một **fenced Java block** trong Markdown `///` là text literal, **không tự trở thành một file .java có thể compile**.

**Đề bài:** “Kiểm tra snippet bằng biên dịch hoặc kiểm thử riêng”. Mục tiêu là xây **các lớp kiểm tra độc lập nhưng liên kết với nhau**, để ví dụ trong Javadoc **cập nhật được, chạy đúng và hiển thị đúng**.

### 1.1. Sáu câu hỏi chất lượng bắt buộc

| Câu hỏi | Cách xác minh | Không được suy ra từ |
|---|---|---|
| **Tệp nguồn API hợp lệ?** | `javac` trên source thật. | Javadoc HTML tồn tại. |
| **Tệp chứa snippet có cú pháp/kiểu hợp lệ?** | `javac` với đúng dependency/JDK target. | Standard Doclet tìm thấy file. |
| **Code ví dụ có hành vi đúng?** | Test asserts, smoke/integration tests, kiểm tra exception/output. | Biên dịch thành công. |
| **Javadoc tham chiếu đúng tệp/vùng?** | Chạy `javadoc`, kiểm lỗi tìm file/region, inspect rendered HTML. | Test source chạy đúng. |
| **Mã hiển thị là mã đã test?** | Single source of truth, hoặc kiểm **hybrid snippet**/synchronization. | Hai đoạn code trông tương tự nhau trong pull request. |
| **Bản Java thật tương thích?** | JDK release, `javac --release`, runtime matrix, dependency graph. | Version Java trên laptop người viết. |

Vì vậy, **“compile PASS”**, **“test PASS”** và **“Javadoc PASS”** là **ba tuyên bố khác nhau**, cùng với kiểm tra ánh xạ snippet và compatibility.

## 2. Những gì Javadoc bảo đảm — và không bảo đảm

Hai cơ chế hiện hành liên quan tới bài học:

1. **JEP 413 (JDK 18):** `{@snippet ...}` chèn đoạn code **inline**, **external** hoặc **hybrid**, có markup cho vùng, link, highlight, replace.
2. **JEP 467 (JDK 23):** chuỗi `///` cho phép **Markdown** trong Javadoc, gồm backtick code span và fenced code blocks; Javadoc tags như `{@snippet}` tiếp tục được xử lý **khi nằm ngoài vùng literal code**.

Tài liệu [Oracle JDK 27, doc-comment specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) mô tả rõ cách Standard Doclet tìm snippet và xử lý markup. Hướng dẫn [Oracle Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/22/javadoc/programmers-guide-snippets.html) nêu trực tiếp: **Standard Doclet không biên dịch hoặc kiểm thử snippets**, mà cung cấp cơ chế để các tool bên ngoài làm việc đó.

| Khả năng | `javadoc` / Standard Doclet | `javac` | Test runner |
|---|---|---|---|
| Trích xuất file/vùng và tạo HTML | **Có** | Không | Không |
| Kiểm tra cú pháp tag `{@snippet}`/region reference | **Có**, theo đặc tả doclet | Không | Không |
| Kiểm tra kiểu Java, import, accessibility trong code ví dụ | **Không tự làm** | **Có**, khi code là compilation unit phù hợp | Gián tiếp qua bước compile |
| Kiểm tra output, null, exception, trạng thái và side effect | **Không** | Không | **Có**, nếu test được viết đúng |
| Kiểm tra block docs render theo ý tác giả | Chỉ một phần, cần **HTML review** | Không | Có thể thêm snapshot/semantic assertions |
| Tự bảo đảm tính tương thích trên tất cả JDK | **Không** | Chỉ theo target release | Phải chạy matrix trên runtimes cần hỗ trợ |

### 2.1. Vì sao DocLint không phải “JUnit cho code ví dụ”?

`javadoc -Xdoclint:all -Werror` hữu ích để bắt vấn đề về **syntax của tài liệu, HTML, accessibility, references và thiếu tài liệu**. Nhưng dòng code như:

```java
int result = 1 / 0;
```

có thể được **render** mà không bị DocLint đánh dấu là logic sai. Thậm chí một ví dụ compile được với `int denominator = 0; int result = 1 / denominator;` vẫn gây `ArithmeticException` khi chạy.

**Bảo đảm tối đa của DocLint:** chất lượng **cấu trúc tài liệu** theo phạm vi kiểm tra của nó, **không phải** semantics của source ví dụ. Nên coi DocLint, javac và unit/integration tests là **các cổng riêng** trong CI.

## 3. Chọn loại snippet dựa trên khả năng kiểm thử

| Kiểu trình bày | Ví dụ trong source | Khả năng tái sử dụng mã thực | Chiến lược kiểm tra |
|---|---|---|---|
| **Markdown code span** | ``String.isBlank()`` | Chỉ là text trong một câu. | Review API name, link/DocLint nếu cần; không “compile code span”. |
| **Markdown fenced block** | Comment `///` chứa một khối code mở bằng ba backticks và gắn nhãn `java`. | Text nằm trực tiếp trong comment, có thể thiếu imports/class/context. | Dời ví dụ thành mã thực và test, hoặc dùng pipeline trích xuất có wrapper được quản lý. |
| **Inline `{@snippet}`** | `{@snippet lang="java" : ... }` | Nội dung trong docs, cần extractor/template nếu muốn compile. | Với vài dòng ngắn, review + parser/test riêng; tốt nhất externalize khi logic quan trọng. |
| **External `{@snippet file=...}`** | `{@snippet file="SnippetCases.java" region="happy"}` | **Có**, trỏ tới file source tồn tại ngoài docs. | **Compile/run file source**, sau đó Javadoc lấy một region đã test. |
| **Hybrid `{@snippet file=... : ...}`** | Có cả text nội bộ và external. | Có, nhưng có hai bản text phải đồng bộ. | Doclet **so sánh** kết quả phần inline và external, mismatch là lỗi; vẫn test source ngoài riêng. |

**Đề xuất mặc định:** đối với public API có ví dụ Java quan trọng, dùng **external snippet từ mã nguồn kiểm thử**, hoặc dùng test fixture là nguồn chân lý duy nhất. Inline snippet/Markdown fenced code vẫn hữu ích cho minh họa ngắn, nhưng **không tự bảo vệ ví dụ khỏi lỗi khi refactor**.

### 3.1. Các dạng `{@snippet}` còn áp dụng trên JDK 27

~~~~java
/// Mô tả API và ví dụ ngắn.
///
/// {@snippet lang="java" :
/// System.out.println("Hello");
/// }
///
/// Ví dụ ở file ngoài:
/// {@snippet file="SnippetCases.java" region="happy"}
///
/// Ví dụ toàn bộ class ngoài:
/// {@snippet class="SnippetCases"}
public final class Illustration {
    private Illustration() {}
}
~~~~

Đoạn trên minh họa **cú pháp**; muốn external tags hoạt động, người học cần có **file tương ứng ở snippet search path**. `class=` dùng cho source file ứng với tên class, `file=` dùng file tương ứng có thể không phải Java. Dạng `file="SnippetCases.java"` là lựa chọn trong bài vì minh bạch, dễ ghép với đường dẫn thực tế.

**Ràng buộc:** khi dùng Markdown code span/fence chứa nguyên chuỗi `{@snippet ...}`, doclet coi nó là **văn bản literal**, không đưa vào xử lý snippet. Đặt tag ngoài vùng literal khi muốn render snippet thật.

## 4. Kiến trúc kiểm thử: mã ví dụ là một phần của test suite

Thay vì sao chép nguyên một đoạn Java trong docs rồi tạo test khác với semantics gần giống, dựng một cấu trúc:

```mermaid
flowchart TD
    A["Source API: Slug.java"] --> B["javac: compile API"]
    C["Test source: SnippetCases.java có @start/@end"] --> D["javac: compile snippet/test"]
    B --> D
    D --> E["java: chạy assertions và exception cases"]
    A --> F["javadoc: parse docs"]
    C --> F
    F --> G["HTML: snippet được trích đúng region"]
    E --> H["CI release gate"]
    G --> H
    H --> I["Public documentation artifact"]
```

Mã thực hành dưới đây **không cần Maven, Gradle, JUnit hay thư viện bên ngoài**. Chúng ta dùng:

- JDK 23+ cho `///` và `{@snippet}`.
- Java API `Slug.normalize(String)` có hợp đồng rõ: bỏ khoảng trắng ở hai đầu, chữ thường theo `Locale.ROOT`, gộp **ASCII whitespace** giữa các từ thành dấu `-` và từ chối chuỗi rỗng.
- File **SnippetCases.java** được compiler biên dịch và JVM chạy; trong nó có **hai named regions** mà Javadoc trích xuất.
- Cùng một **test file** là nơi chứa code sẽ hiển thị, không có bản sao khác để lỗi thời.

## 5. Cấu trúc project mẫu để người học tự tạo

```text
docs-snippet-lab/
├── src/
│   ├── main/java/demo/docs/Slug.java
│   └── test/java/demo/docs/SnippetCases.java
└── build/                     # tạo khi chạy lệnh ở bước sau
    ├── classes/
    ├── test-classes/
    └── docs/
```

**Giải thích vị trí:** `SnippetCases.java` nằm ở thư mục **test source**, **không nằm trong runtime JAR của thư viện**. Javadoc sẽ tìm nó qua `--snippet-path src/test/java/demo/docs`. Đây là đường dẫn tới **directory chứa trực tiếp** file `SnippetCases.java`; cách làm này giảm rủi ro nhầm package hierarchy và giúp compile test source theo workflow quen thuộc.

Nếu dùng công cụ build thực tế, có thể thay thế bằng cấu trúc `snippet-files` chuẩn của Javadoc; tài liệu [Javadoc tool JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) xác nhận Standard Doclet tìm file **trước tiên ở package-local `snippet-files`**, sau đó ở các đường dẫn do `--snippet-path` cung cấp. Đừng để **hai file cùng tên khác nội dung** ở hai vị trí này gây hiểu nhầm nguồn được render.

### 5.1. Tạo thư mục thực hành trên máy người học

```bash
mkdir -p docs-snippet-lab/src/main/java/demo/docs
mkdir -p docs-snippet-lab/src/test/java/demo/docs
cd docs-snippet-lab
mkdir -p build/classes build/test-classes build/docs
java -version
javac -version
javadoc --version
```

Các file `Slug.java` và `SnippetCases.java` trong phần tiếp theo là **nội dung người học tự tạo theo bài**, **không** phải file mà worker viết vào repository bài học ở STEP 4. Dùng đúng toolchain JDK còn được hỗ trợ như **JDK 25 LTS hoặc JDK 27**, đồng thời `javac --release 23` sẽ bảo đảm API/language target thấp nhất của demo.

## 6. Source thật được tài liệu hóa: `Slug.java`

File `src/main/java/demo/docs/Slug.java`:

~~~~java
package demo.docs;

import java.util.Locale;
import java.util.Objects;

/// Chuẩn hóa một nhãn hiển thị thành slug dùng trong URL.
///
/// Quy tắc:
///
/// - Xóa whitespace ở hai đầu bằng `String.strip()`.
/// - Chuyển sang chữ thường ổn định theo `Locale.ROOT`.
/// - Gộp **ASCII whitespace** liên tiếp thành dấu `-`.
/// - Từ chối `null` và chuỗi chỉ gồm whitespace.
///
/// Ví dụ thành công được lấy từ **source test thực**:
///
/// {@snippet file="SnippetCases.java" region="happy"}
///
/// Ví dụ kiểm thử trường hợp không hợp lệ:
///
/// {@snippet file="SnippetCases.java" region="blank"}
public final class Slug {
    private Slug() {}

    /// Chuyển một nhãn thành slug.
    ///
    /// @param raw nhãn đầu vào, không được `null` hoặc rỗng sau khi trim
    /// @return slug dạng lowercase với các nhóm ASCII whitespace thành `-`
    /// @throws NullPointerException nếu `raw` là `null`
    /// @throws IllegalArgumentException nếu không còn ký tự sau `strip()`
    public static String normalize(String raw) {
        String value = Objects.requireNonNull(raw, "raw").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("raw must contain text");
        }
        return value.toLowerCase(Locale.ROOT).replaceAll("\\s+", "-");
    }
}
~~~~

**Lưu ý về hợp đồng API:** regex Java `\\s+` trong cấu hình mặc định của `java.util.regex.Pattern` nhận các ký tự whitespace phổ biến kiểu ASCII; với đầu vào Unicode, `String.strip()` và `\\s` không nhất thiết phân loại cùng một tập ký tự. Trong hệ thống thực cần quyết định rõ **Unicode whitespace/normalization, ký tự tiếng Việt, percent-encoding và URL safety**. Demo giới hạn vào ví dụ ASCII để kết quả test minh bạch; **không** gọi nó là slugify đầy đủ cho mọi ngôn ngữ.

**Tại sao đặt snippet ở documentation của class?** Vì người dùng cần thấy **cách gọi** API, không phải implementation được copy vào tài liệu. Test snippet sẽ được biên dịch riêng, trong khi class sản phẩm chỉ chứa hợp đồng và hành vi thực.

## 7. Source thử nghiệm có thể chạy: `SnippetCases.java`

File `src/test/java/demo/docs/SnippetCases.java`:

~~~~java
package demo.docs;

public final class SnippetCases {
    private SnippetCases() {}

    private static void happyPath() {
        // @start region=happy
        String result = Slug.normalize("  Hello   Java  ");
        if (!"hello-java".equals(result)) {
            throw new AssertionError("Unexpected slug: " + result);
        }
        // @end region=happy
    }

    private static void rejectsBlank() {
        // @start region=blank
        try {
            Slug.normalize("   ");
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            // Đường kiểm thử thành công: reject dữ liệu whitespace.
        }
        // @end region=blank
    }

    private static void rejectsNull() {
        try {
            Slug.normalize(null);
            throw new AssertionError("Expected NullPointerException");
        } catch (NullPointerException expected) {
            // Contract đã được kiểm tra.
        }
    }

    public static void main(String[] args) {
        happyPath();
        rejectsBlank();
        rejectsNull();
        System.out.println("SNIPPET TESTS PASSED");
    }
}
~~~~

**Bốn điều đúng của thiết kế:**

1. Đây là **Java compilation unit hoàn chỉnh**: có package, class, methods, dấu ngoặc cân bằng và một `main` để test.
2. Các **markup comments** `// @start region=happy` / `// @end region=happy` và tương tự `blank` là cú pháp Javadoc snippet: **không xuất hiện trong HTML snippet output**, nhưng vùng code ở giữa vẫn compile/run vì chúng chỉ là Java comments.
3. Test không dùng `assert ...;` của Java nên không phụ thuộc cờ `-ea`. Nếu expected outcome sai, ném `AssertionError` và process phải exit nonzero.
4. Hai vùng **đã được Javadoc refer** đều được **JVM thực thi** từ `main`. Thử null là thêm test để bảo vệ contract, dù chưa nhất thiết phải render trong docs.

**Ranh giới kiểm tra:** code trong region `happy` sử dụng biến `Slug` từ cùng package. Nếu chỉ copy hai dòng vào JShell hay một class không có import, context có thể khác. Đây là lý do **compile source file đầy đủ** quan trọng hơn bắt snippet text đứng độc lập trong mọi trường hợp.

## 8. Quy trình ba lệnh bắt buộc: `javac → java → javadoc`

Chạy từ thư mục `docs-snippet-lab` đã tạo ở phần 5. Ví dụ bên dưới dùng **Bash trên Linux/macOS**, với **JDK 23+** của một vendor còn được hỗ trợ. Chúng là lệnh hướng dẫn người học, **chưa được worker chạy** trong STEP 4.

### 8.1. Cổng 1 — biên dịch chính API theo mức Java tối thiểu

```bash
javac --release 23 -encoding UTF-8 \
  -d build/classes \
  src/main/java/demo/docs/Slug.java
```

**Vì sao `--release 23`?** Bài học dùng Javadoc Markdown chính thức từ Java 23 và ứng dụng demo không dựa vào API hay cú pháp final chỉ có ở JDK 24/25/27. Dùng compiler JDK 25/27 với target 23 giúp kiểm soát **source language level, các Java SE APIs hợp lệ và class-file target**.

Một số giới hạn:

- `--release 23` **không cho phép** sử dụng các API final chỉ có từ Java 24/25 nếu chúng không có trong 23.
- Khi build thư viện hỗ trợ cả Java 17, phải đổi **target 17** và đảm bảo source/API chỉ dùng API Java 17; tài liệu Javadoc vẫn có thể tạo bằng công cụ JDK 23+ nếu build được source.
- `--release 23` không yêu cầu hay kích hoạt `--enable-preview` vì ta không dùng tính năng preview của Java 23. **Không khuyến nghị giữ binary phụ thuộc preview Java 23** để chuyển lên JDK 27.
- Nếu compiler báo lỗi, **không chạy hai bước sau và không đánh dấu bài test thành công**.

### 8.2. Cổng 2 — biên dịch tệp chứa snippet bằng cùng target

```bash
javac --release 23 -encoding UTF-8 \
  -cp build/classes \
  -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java
```

Lệnh này đảm bảo đoạn source **thật** mà Javadoc chuẩn bị trích có Java syntax hợp lệ, truy cập được API trong `build/classes` và **không vô tình dùng API JDK 27** nếu thư viện đang target Java 23.

**Điểm dễ nhầm:** `javadoc` đọc snippet file như **text**, còn compiler muốn thấy đúng package, imports, class/method context, dependencies và access modifiers. Đây là hai ngữ cảnh khác nhau. Đặt snippet trong file test hợp lệ giúp giải quyết thiếu ngữ cảnh.

### 8.3. Cổng 3 — chạy test ví dụ, không chỉ xem có file .class

```bash
# Linux/macOS: classpath separator là dấu hai chấm.
java -cp "build/classes:build/test-classes" demo.docs.SnippetCases
```

Đầu ra **kỳ vọng**:

```text
SNIPPET TESTS PASSED
```

Nếu một kiểm tra fail, `AssertionError` làm process exit lỗi, và một pipeline dùng `set -e` có thể dừng ngay. Chỉ nhìn thấy dòng `SNIPPET TESTS PASSED` trong log từ **lần build cũ** là chưa đủ; pipeline phải ghi **exit code của process hiện tại** và bảo đảm test classes được build sạch.

Trên **Windows PowerShell**, dấu phân cách classpath là `;`:

```powershell
java -cp "build\classes;build\test-classes" demo.docs.SnippetCases
if ($LASTEXITCODE -ne 0) { throw "Snippet tests failed" }
```

### 8.4. Cổng 4 — tạo HTML từ mã API và file snippets đã test

```bash
javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -sourcepath src/main/java -subpackages demo.docs \
  --snippet-path src/test/java/demo/docs \
  -Xdoclint:all -Werror \
  -d build/docs
```

Kết quả **dự kiến**, cần xác minh trên máy người học: `build/docs/demo/docs/Slug.html` và phần mô tả class chứa hai code snippets (`happy` và `blank`), được trích từ `SnippetCases.java`.

Tùy chọn quan trọng:

| Option | Vai trò |
|---|---|
| `-sourcepath src/main/java` | Nơi tìm Java source/API cần tạo docs. |
| `-subpackages demo.docs` | Chọn package để doclet document. |
| `--snippet-path src/test/java/demo/docs` | Directory thứ hai nơi doclet tìm external `SnippetCases.java`. |
| `-encoding UTF-8` | Đọc Java source đúng encoding. |
| `-docencoding UTF-8 -charset UTF-8` | Sinh HTML và metadata charset đúng. |
| `-Xdoclint:all` | Bật toàn bộ nhóm kiểm tra docs được hỗ trợ. |
| `-Werror` | Biến warnings thành thất bại build; tránh bỏ qua thông báo. |
| `-d build/docs` | Output HTML riêng, không ghi vào src. |

**Thứ tự có ý nghĩa:** đảm bảo **API compile → snippet file compile → tests run → javadoc generates HTML**. Chạy riêng `javadoc` trước vẫn có thể thành công, nhưng đó **không phải bằng chứng snippet đúng**.

### 8.5. Kế hoạch smoke test đầy đủ, không tạo thêm framework dependency

Trên Bash, người học có thể gói các lệnh thành script cho CI:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy từ thư mục docs-snippet-lab.
mkdir -p build/classes build/test-classes build/docs

javac --release 23 -encoding UTF-8 -d build/classes \
  src/main/java/demo/docs/Slug.java

javac --release 23 -encoding UTF-8 \
  -cp build/classes -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java

java -cp "build/classes:build/test-classes" demo.docs.SnippetCases

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  -sourcepath src/main/java -subpackages demo.docs \
  --snippet-path src/test/java/demo/docs \
  -Xdoclint:all -Werror -d build/docs

test -s build/docs/demo/docs/Slug.html
printf 'Source, snippet tests and Javadoc: PASS\n'
```

**Không dùng script này như phép đo thời gian hoặc stress test.** Nó chỉ kiểm một tập **API scenarios đã chỉ định** và sự tồn tại của trang HTML. Phần tiếp theo mở rộng kiểm tra semantic HTML, lỗi vùng snippet và API compatibility.

## 9. Xác minh phần **được hiển thị**, không chỉ phần **được chạy**

Sau khi chạy bốn cổng:

1. Mở `build/docs/demo/docs/Slug.html` bằng browser.
2. Trong class description, tìm ví dụ trích từ vùng `happy`. Code phải chứa lời gọi `Slug.normalize("  Hello   Java  ")` và phép kiểm `"hello-java"`.
3. Tìm vùng `blank`, xác minh ví dụ dùng `IllegalArgumentException`, không hiển thị các dòng markup `// @start region=...` và `// @end region=...`.
4. Kiểm summary/description và tags `@param`, `@return`, `@throws` trong phương thức `normalize`.
5. Nếu cần liên kết Java symbols từ docs, dùng Javadoc links ngoài code literal và kiểm chúng resolve.
6. Ghi lại JDK/vendor/build của công cụ đã tạo HTML.

### 9.1. Vì sao kiểm tra HTML cần thiết dù DocLint PASS?

Javadoc và CommonMark có nhiều cách render **hợp lệ về cú pháp nhưng không đúng ý tác giả**. Chẳng hạn:

- Vùng `happy` tồn tại nhưng **chỉ trích một dòng** thay vì cả ba.
- Người viết đặt tag `{@snippet ...}` **trong fenced Markdown code block**; nó hiển thị nguyên văn như một ví dụ về cú pháp tag, không nhúng file.
- File test có hai regions tên gần giống nhau; Javadoc link tới vùng cũ nhưng vẫn hợp lệ.
- Markup `@replace` làm code hiển thị **khác code chạy**; tính đúng runtime đã PASS nhưng docs cần review riêng.
- Một HTML code section có thiếu ngữ cảnh `import`, khiến người dùng copy snippet vào project khác không compile được.

**Không sửa lỗi bằng `-Xdoclint:none`:** cần sửa file/vùng, cấu trúc comment, hoặc trình bày rõ imports/context. Tooling warnings không phải kẻ thù; một bộ test **có ý nghĩa** phải bắt được lỗi, không chỉ chạy nhanh.

### 9.2. Dùng semantic assertions, không phụ thuộc toàn bộ HTML bytes

Một bài test snapshots có thể kiểm:

```text
PASS: Trang Slug.html tồn tại và không rỗng.
PASS: Có class description của Slug.
PASS: Có đoạn code Slug.normalize("  Hello   Java  ").
PASS: Có đoạn kiểm "hello-java".
PASS: Có đoạn xử lý IllegalArgumentException.
PASS: Không còn marker @start/@end region trong phần code hiển thị.
PASS: Mục Parameters/Returns/Throws của normalize đúng.
PASS: Không có unresolved snippet/file/region và warning DocLint.
```

Nếu kiểm bằng HTML text search, nhớ ký tự `<`, `>`, `&`, quotes và entities có thể được encode tùy chỗ, nên **parse HTML/DOM hoặc dùng HTML-aware assertions** khi cần. Cũng không nên so toàn bộ generated HTML vì version JDK, CSS classes, timestamp và layout có thể đổi mà semantics API docs không đổi.

### 9.3. Test cả **tính nhất quán** và **tính đúng**

Một tài liệu đúng phải thỏa hai mệnh đề:

\[
\text{RenderedSnippet}
=\text{IntendedRegion}(\text{TestedSource})
\]

và

\[
\text{Behavior}(\text{TestedSource})
=\text{DocumentedContract}.
\]

Mệnh đề đầu bảo vệ **docs/source synchronization**; mệnh đề sau bảo vệ **runtime correctness**. Chỉ có mệnh đề đầu thì vẫn có thể **đồng bộ một đoạn code sai**; chỉ có mệnh đề sau thì người đọc vẫn có thể thấy **một vùng cũ**.

## 10. Hiểu cách tìm external snippet và đánh dấu region

Theo đặc tả của Standard Doclet:

- `{@snippet class=Example}` tham chiếu một **Java source file** theo class name.
- `{@snippet file="Example.java"}` tham chiếu tệp theo tên/đường dẫn ngắn; có thể dùng cho Java hoặc non-Java source như `.properties`, `.json`.
- `region="name"` chọn **một phần** tệp được xác định bằng markup comments.
- Đường dẫn tìm kiếm gồm **package-local `snippet-files`** và thư mục trong `--snippet-path`; file bên ngoài phải **thật sự tồn tại** khi Javadoc chạy.
- **Không bao giờ mặc định file thuộc `--snippet-path` sẽ được Javadoc biên dịch**: path này phục vụ tìm **text snippets**, không phải Java compiler sourcepath.

### 10.1. Region markers đúng

```java
public static void example() {
    // @start region=happy
    String text = "hello";
    System.out.println(text);
    // @end region=happy
}
```

Đặt `@start`/`@end` trong **Java line comments** giữ source compile bình thường. Khi doclet xử lý:

- Nó chọn nội dung **giữa vùng**, áp dụng indent trimming như snippet rules.
- Markup comments `// @start ...` và `// @end ...` **không xuất hiện trong output**.
- Tên region phải **khớp chính xác** chữ hoa/thường với `region="happy"`.
- Một file có thể chứa **nhiều vùng**, thậm chí lồng nhau hoặc overlap, nhưng nên **đặt tên rõ, không overlap khi không thật sự cần** để dễ bảo trì.
- Vùng phải đóng đúng; một region thiếu `@end` hoặc có markup lỗi không nên được xem là tài liệu hợp lệ.

### 10.2. Tránh để snippet biến thành Java code giả

Markup `@replace`, `@highlight` và `@link` có thể thay đổi **phần hiển thị** mà không đổi code được biên dịch. Ví dụ minh họa:

```java
String token = "example"; // @replace substring='"example"' replacement='"<TOKEN>"'
```

**Compiler/test vẫn xử lý chuỗi `"example"`**, còn HTML có thể hiển thị `"<TOKEN>"`. Đây là công cụ hữu ích để **ẩn bớt chi tiết** hoặc minh họa placeholder; nhưng nếu docs cho người đọc **copy/paste chính xác** thì ví dụ sau replacement có thể **không còn chạy được y nguyên**.

**Quy tắc review:** nếu dùng markup thay mã/ẩn đoạn, ghi trong tài liệu rằng phần hiển thị là **pseudo-code/placeholder**, không nhầm với source đã test. Tránh thay đổi snippet chỉ để che credentials; **secrets thật không được đưa vào source/training** ngay từ đầu.

### 10.3. So sánh external và hybrid

Một hybrid snippet bao gồm **hai nguồn nội dung**:

~~~~java
/// {@snippet file="SnippetCases.java" region="happy" :
/// String result = Slug.normalize("  Hello   Java  ");
/// if (!"hello-java".equals(result)) {
///     throw new AssertionError("Unexpected slug: " + result);
/// }
/// }
~~~~

**Đây chỉ là phần documentation comment minh họa**, chưa phải class Java hoàn chỉnh. Theo đặc tả, Javadoc xử lý **phần inline và external**, rồi **báo lỗi nếu kết quả không khớp**. Nó giúp phát hiện *text drift* giữa nội dung trong docs và file test. Dù vậy, **không thay thế việc chạy `javac`/tests** để kiểm runtime behavior.

**Đề xuất:** nếu không có lý do cần đọc source docs thấy đầy đủ ví dụ, dùng **external-only** để **tránh có hai nơi phải sửa**. Hybrid phù hợp khi readability trong source là yêu cầu mạnh và team chấp nhận kiểm cả hai biểu diễn.

## 11. Markdown fenced code block không tự là một bài test

JEP 467 hỗ trợ code spans và fenced code blocks trong `///` documentation comments từ JDK 23:

~~~~java
/// Ví dụ một lời gọi hàm:
///
/// ```java
/// String result = Slug.normalize("  Hello   Java  ");
/// System.out.println(result); // hello-java
/// ```
public final class DescriptionOnly {
    private DescriptionOnly() {}
}
~~~~

**Đây là Markdown code block**: Standard Doclet render văn bản như code, nhưng **không compile**. Một người có thể sửa output comment thành `hello_world` mà Javadoc vẫn có thể chạy thành công. Ngoài ra, hai câu lệnh trên **không phải Java compilation unit**: chưa có package, enclosing class/method và imports.

### 11.1. Ba cách kiểm khi phải giữ fenced code trong tài liệu

1. **Trích ra thành Java source thật và test** — thêm class/test fixture có package, imports và assertions; chỉ phù hợp nếu team đặt quy trình đồng bộ giữa docs và fixture. Nhược điểm: **hai bản code có thể khác nhau** khi refactor.
2. **Dùng doc example extractor** — công cụ riêng lấy fenced blocks, ghép với template compilable, biên dịch/test. Cần định nghĩa syntax, marker, imports, main/test context, error messages và build reproducibility. **Không mặc định Java/Javadoc có sẵn công cụ này**.
3. **Thay code block bằng external `{@snippet}` trích từ file test** — là hướng tốt hơn khi cần single source of truth. Thay đổi API sẽ làm compiler/tests phát hiện sai ngay trên code được hiển thị.

**Quyết định:** với ví dụ **mang tính thuật toán, bảo mật hoặc có thể được copy-paste vào app**, ưu tiên cách 3 hoặc cách 2 có test nghiêm ngặt. Code fences chỉ nên giữ cho **minh họa ngắn, pseudo-code hoặc ngữ pháp** khi việc biến chúng thành code tự chạy không có ý nghĩa.

### 11.2. Cẩn thận với `///` và các ký tự `*/`

Traditional documentation comments `/** ... */` không thể chứa trực tiếp cặp ký tự `*/` mà không kết thúc comment. Markdown `///` thì có thể hiển thị:

~~~~java
/// Mẫu regex kết thúc bằng slash:
///
/// ```java
/// String regex = ".*/";
/// /* Java block comment trong ví dụ được hiển thị nguyên vẹn. */
/// ```
public final class RegexDocs {
    private RegexDocs() {}
}
~~~~

Khi đưa sample chứa dấu `*/` vào file test ngoài, cũng phải bảo đảm **vị trí cú pháp Java hợp lệ**, ví dụ `String regex = ".*/";` là string literal, còn `/* ... */` là Java comment thực. Javadoc `///` giúp render không bị đóng comment sớm, nhưng **không làm một chuỗi code sai Java trở nên đúng Java**.

### 11.3. Code span trong câu nên được review theo tài liệu API

Ví dụ `String.isBlank()` ở code span chỉ là **văn bản literal**. Nó có thể không tồn tại trên runtime quá cũ (trước JDK 11), hoặc signature đã đổi với thư viện ngoài. Nếu muốn liên kết có kiểm tra references, dùng **Javadoc API link** ngoài code span (ví dụ `{@link String#isBlank()}`) hoặc Markdown extended API reference. **Cả link thành công cũng không kiểm runtime semantics của ví dụ**.

## 12. Thay các assertions thủ công bằng JUnit khi dự án có test framework

Ví dụ phần 7 dùng `main()` để độc lập dependency. Trong một codebase có **JUnit Jupiter** được quản lý bằng Maven/Gradle, có thể dùng **`@Test`, `assertEquals`, `assertThrows`** để kiểm ví dụ và hợp đồng API.

File *minh họa* `SlugContractTest.java` (chỉ compile nếu project đã khai báo JUnit Jupiter version tương thích):

```java
package demo.docs;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class SlugContractTest {
    @Test
    void normalizesWords() {
        assertEquals("hello-java",
                Slug.normalize("  Hello   Java  "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Slug.normalize("   "));
    }

    @Test
    void rejectsNull() {
        assertThrows(NullPointerException.class,
                () -> Slug.normalize(null));
    }
}
```

**Phân biệt mẫu JUnit với project tối giản:**

- `SlugContractTest.java` **không** tự chạy chỉ bằng lệnh `java SlugContractTest`; JUnit test engine/launcher cần được cung cấp bởi build tool hoặc JUnit ConsoleLauncher phù hợp.
- Không bịa một `junit-*.jar` path/version hay khẳng định JVM tích hợp sẵn JUnit. Framework là **dependency bên ngoài**, cần quản lý BOM/version và CVE theo project.
- Một test class **không chứa các markup regions mà Javadoc đang trích** vẫn là kiểm hợp đồng API, nhưng **không chứng minh source snippet chính nó đúng**. Vì vậy vẫn nên giữ **SnippetCases.java** làm nguồn snippet hoặc chuyển Javadoc trỏ vào một source fixture được JUnit compile/chạy trực tiếp.
- Thêm test cho `null` và `blank` tốt, nhưng project production còn cần boundary conditions, Unicode locale, security, concurrency và integration paths tùy hợp đồng.

### 12.1. Lỗi phổ biến: `assert` Java không bật

Đoạn:

```java
assert "hello-java".equals(Slug.normalize("  Hello Java  "));
```

chỉ thực thi check khi JVM **bật assertions** (ví dụ `java -ea ...`). Nếu pipeline chạy mặc định không bật, ví dụ có thể “PASS” dù sai. Đây là lý do demo dùng `if (...) throw new AssertionError(...)` hoặc JUnit `assertEquals(...)`.

**Không dùng `System.out.println("PASS")` làm test nếu không hề có assertions.** Output được in là thông báo chứ không phải bằng chứng correctness.

### 12.2. Lỗi phổ biến: bắt nhầm exception và nuốt lỗi

Kiểm thử ngoại lệ phải đảm bảo hai tình huống:

1. Nếu **không có** ngoại lệ như mong muốn → **fail**.
2. Nếu có **đúng loại** ngoại lệ (và, khi cần, đúng thông điệp/cause) → **pass**.

Ví dụ:

```java
try {
    Slug.normalize(" ");
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    // PASS
}
```

**Không bắt `Throwable` rồi im lặng**: cách làm đó có thể nuốt `AssertionError`, `OutOfMemoryError` và những lỗi bất thường, làm test báo PASS giả. Trong JUnit, `assertThrows` là lựa chọn rõ hơn.

### 12.3. Test data có chủ đích, không chỉ happy path

| Input | Hành vi mong đợi của ví dụ `Slug.normalize` | Mục đích |
|---|---|---|
| `"  Hello   Java  "` | `"hello-java"` | Chuẩn hóa chữ/ASCII whitespace. |
| `"HELLO"` | `"hello"` | Case conversion bằng `Locale.ROOT`. |
| `" "` | `IllegalArgumentException` | Chuỗi trắng bị từ chối. |
| `null` | `NullPointerException` | Null contract. |
| `"a-b"` | `"a-b"` | Dấu `-` sẵn có được giữ. |
| `"ab\\tcd"` (tab thật) | `"ab-cd"` | Regex ASCII whitespace gộp. |
| Non-ASCII Unicode | Theo **spec mở rộng** của sản phẩm, không tự khẳng định. | Buộc team quyết định Unicode/URL escaping. |

Đối với **code được publish**, nên chứng minh ít nhất **một đường thành công, một đường thất bại, một boundary case**. Không nên diễn giải bảng test ngắn trên là hợp đồng cho mọi slug Unicode hoặc URL encoding.

## 13. Kiểm lỗi có chủ đích: sáu negative scenarios

Một pipeline chất lượng phải **bắt được lỗi khi người viết cố tình làm hỏng ví dụ**. Hãy tạo các negative fixtures riêng trong branch thử nghiệm, rồi **khôi phục source đúng** sau khi đánh giá; không ship broken fixtures trong tài liệu chính.

| Kịch bản | Thay đổi có chủ đích | Gate cần FAIL | Điều nó chứng minh |
|---|---|---|---|
| **N1 — cú pháp Java lỗi** | Xóa dấu `;` trong `SnippetCases.java`. | `javac` test source. | Snippet thực sự được compiler kiểm. |
| **N2 — kết quả sai** | Thay `"hello-java"` thành `"hello_world"` trong assertion. | `java demo.docs.SnippetCases`. | Test không chỉ compile mà kiểm semantics. |
| **N3 — đường không hợp lệ** | Sửa `Slug.normalize("   ")` để trả về `""`, trái contract. | Negative tests. | Có kiểm ngoại lệ, không chỉ happy path. |
| **N4 — tên region sai** | Đổi `region="happy"` thành `region="happyy"` trong docs. | `javadoc`/DocLint. | Tài liệu thực sự tìm đúng vùng. |
| **N5 — file snippet mất** | Đổi tên tệp `SnippetCases.java` nhưng không cập nhật docs. | `javadoc`. | Build docs không âm thầm lấy file cũ. |
| **N6 — snippet drift** | Trong hybrid snippet, sửa inline khác external. | `javadoc` mismatch. | Có kiểm đối chiếu nội dung hiển thị. |

**Nên chạy một lượt clean** trước mỗi negative test quan trọng. Nếu Javadoc hoặc tests lấy artifact cũ trong `build/`, kết quả “PASS” có thể xuất phát từ cache/stale classes, không phải source đang xét. Tách outputs theo commit/build ID và kiểm process exit codes.

### 13.1. Tình huống lỗi **không** được các gate trên tự động phát hiện

| Tình huống | Vì sao có thể qua hết gates? | Bổ sung |
|---|---|---|
| Javadoc trỏ tới một region **có thật nhưng sai ý** | Region tồn tại, source compile và tests cũng pass. | Semantic HTML review; test mapping ID→expected example. |
| Một method bị test không đủ boundary cases | Code compile và test hiện có không chạm tình huống lỗi. | Property-based, fuzz, integration, boundary tests. |
| Doc snippet là pseudo-code có ellipsis | Không phải Java hợp lệ, không phù hợp test compile trực tiếp. | Đánh dấu rõ pseudo-code; test underlying algorithm riêng. |
| Ví dụ phụ thuộc OS/locale/timezone | Pass trên CI Linux locale mặc định, fail trên máy khác. | Matrix OS/locale/timezone, deterministic fixtures. |
| Ví dụ cần secrets/external services | CI test dùng mock nhưng production dependencies khác. | Integration staging được cô lập, không đưa secrets vào docs. |
| Markup `@replace` thay text hiển thị | Compiler test raw source, HTML render đã bị thay. | Review rendered semantics; kiểm replacement không làm sai hướng dẫn. |

## 14. CI/CD: kiểm source, test, docs và rendered output riêng

Trình tự thực tế khuyến nghị:

```mermaid
flowchart TD
    A["Checkout đúng commit; chọn JDK toolchain"] --> B["Clean outputs/cache theo job"]
    B --> C["Compile production source --release N"]
    C --> D["Compile executable snippet fixtures"]
    D --> E["Run assertions/unit/integration tests"]
    E --> F["Generate Javadoc + DocLint + Werror"]
    F --> G["Verify snippet file, region and rendered HTML"]
    G --> H["Artifact provenance, security review"]
    H --> I["Publish docs with same release build"]
```

### 14.1. Mẫu CI shell đơn giản

```bash
#!/usr/bin/env bash
set -euo pipefail

# Job chạy tại root docs-snippet-lab sau checkout.
test -f src/main/java/demo/docs/Slug.java
test -f src/test/java/demo/docs/SnippetCases.java

# Trong job CI nên dùng workspace sạch hoặc build directory theo run id.
mkdir -p build/classes build/test-classes build/docs

javac --release 23 -encoding UTF-8 \
  -d build/classes src/main/java/demo/docs/Slug.java

javac --release 23 -encoding UTF-8 \
  -cp build/classes -d build/test-classes \
  src/test/java/demo/docs/SnippetCases.java

java -cp "build/classes:build/test-classes" \
  demo.docs.SnippetCases

javadoc -encoding UTF-8 -docencoding UTF-8 -charset UTF-8 \
  --snippet-path src/test/java/demo/docs \
  -sourcepath src/main/java -subpackages demo.docs \
  -Xdoclint:all -Werror -d build/docs

test -s build/docs/demo/docs/Slug.html
printf 'CI source + executable snippets + Javadoc: PASS\n'
```

**Mục tiêu:** mọi lệnh phải **trả exit code 0** trong job sạch. Dùng `set -euo pipefail` tránh “test đầu fail, lệnh cuối echo PASS” khi copy lệnh thành script.

**Chưa đủ cho dự án lớn:** phải cấu hình build tool để tự chạy `test` và `javadoc` trong CI, pin plugin/toolchain versions, kiểm kết quả cho **mọi module public API**. Shell demo trên chỉ bao phủ một class/API và một test fixture.

### 14.2. Thiết lập test matrix theo tương thích

| Phạm vi dự án | Compile source | Run tests | Generate docs | Kết luận |
|---|---|---|---|---|
| Chỉ hỗ trợ Java 25 LTS | `--release 25` với compiler vendor JDK 25+ | **JDK 25** được hỗ trợ | `javadoc` của JDK 25 hoặc 27 | API/fixtures phải pass trong phạm vi Java25. |
| Hỗ trợ Java 23 language/API ở môi trường migration | `--release 23` với compiler JDK 23+ | Chạy trên JDK mục tiêu thực tế, ví dụ 25/27; JDK23 chỉ trong môi trường bảo trì được phép | JDK 23+ | Documentation `///` final, không preview. |
| Hỗ trợ Java 17 runtime nhưng muốn docs Markdown | `--release 17` bằng compiler JDK hiện hành | Thử trên JDK 17 còn được vendor hỗ trợ và JDK mới | `javadoc` JDK 23+ cho source phù hợp | Javadoc toolchain và **runtime bytecode/API target** là hai khái niệm riêng. |
| Code sử dụng Stream Gatherers final JDK 24+ | `--release 24` | JDK 24+ đích | Javadoc JDK 24+ | Không dùng preview flags của Gatherers JDK23. |
| Code sử dụng Scoped Values final JDK 25+ | `--release 25` | JDK 25+ đích | Javadoc JDK 25+ | Không dùng preview flags JDK23/24. |
| Code experimental preview riêng | Đúng JDK N, `--release N --enable-preview` | Đúng JDK N, `--enable-preview` | Toolchain đúng release | Không lẫn artifact phụ thuộc preview với core docs được publish rộng rãi. |
| Code tùy chọn Vector incubator | `--add-modules jdk.incubator.vector` trên JDK có module | JVM cùng version và flags | Docs phần tùy chọn | Không biến incubator thành dependency bắt buộc của examples phổ thông. |

**Tôn trọng SPECIAL_NOTE:** không khuyên dùng JDK 23 preview APIs trong sản phẩm mới. Các ví dụ Javadoc hiện đại chỉ dùng Java SE stable APIs. Với một library target 17 hoặc 21, compile target và test matrix phải khớp contract; **không nhầm khả năng tạo tài liệu Javadoc mới với khả năng app runtime chạy bytecode mới**.

## 15. Ba nguồn thất bại và quy trình chẩn đoán

### 15.1. Compiler fail: sửa Java code, không sửa HTML

Các vấn đề thuộc **Java compilation**:

- Syntax sai: quên `;`, braces, ngoặc, string quote.
- Import hoặc package không đúng.
- Gọi method đã đổi chữ ký, hoặc dùng API ngoài `--release` target.
- Method/class không đủ visibility để test source truy cập.
- Chỉ copy một expression vào tệp `.java` mà không tạo class/method context hợp lệ.
- Dependency classpath/module-path chưa có; ví dụ có `@Test` JUnit nhưng thiếu JUnit Jupiter.

**Cách sửa:** compiler diagnostic chỉ ra tệp/dòng; sửa source/API/tests. **Không bật preview flag một cách mù quáng** để che lỗi chưa có API hoặc chưa đúng Java version.

### 15.2. Test runtime fail: tìm lỗi hành vi/contract

Các vấn đề thuộc **runtime correctness**:

- Assertion failure vì output khác tài liệu.
- Expected exception không xảy ra hoặc khác loại.
- Locale/timezone/encoding làm output không deterministic.
- Race condition/timing dependency chỉ xuất hiện khi chạy song song.
- Test bắt `Throwable` rộng rồi nuốt exception, làm false PASS.
- Cơ sở dữ liệu/file/network không được cô lập; các test có side effect.

**Cách sửa:** gắn test với một contract rõ, kiểm failure cả positive lẫn negative, dùng deterministic input, kiểm exit code và thêm integration tests theo môi trường thực. Tài liệu trích đúng code nhưng code sai vẫn phải **FAIL release gate**.

### 15.3. Javadoc fail hoặc render sai: tìm lỗi tài liệu

Các vấn đề thuộc **render/docs**:

- Tệp `SnippetCases.java` không có tại vị trí doclet tìm kiếm.
- `region="happy"` không tương ứng `// @start region=happy` và `// @end region=happy`.
- Markup comments sai cú pháp hoặc vùng không đóng.
- Inline hybrid không khớp external output.
- `{@snippet ...}` nằm **trong fenced Markdown code block**, nên chỉ hiện literal.
- Docs bị ngắt chuỗi `///` bởi dòng trống không có `///`.
- Code span/fence không đóng hoặc block tags `@param`/`@return` bị coi là văn bản.
- Javadoc API links lỗi reference.

**Cách sửa:** xem Javadoc diagnostics và HTML; kiểm `--snippet-path`, file/region, marker syntax, literal boundaries, DocLint. **Không thay `javac` flags chỉ để sửa một vấn đề đường dẫn snippet**.

### 15.4. Bảng phân loại nhanh

| Dấu hiệu | Compiler | Test | Javadoc/HTML | Bước tiếp |
|---|---|---|---|---|
| `cannot find symbol: Slug` trong test | **FAIL** | Chưa chạy | Có thể vẫn render text | Sửa test classpath/package. |
| `AssertionError: Unexpected slug` | PASS | **FAIL** | Có thể PASS | Sửa code/expected contract. |
| `SnippetCases.java not found` khi tạo HTML | Có thể PASS | Có thể PASS | **FAIL** | Sửa `--snippet-path` hoặc source location. |
| `region not found: happy` | PASS | PASS | **FAIL** | Sửa tên/marker vùng. |
| Javadoc render mã từ một vùng sai nhưng hợp lệ | PASS | PASS | Có thể **PASS** | HTML semantic review + mapping checks. |
| Code block hiển thị `{@snippet...}` nguyên văn | PASS | PASS | HTML **khác mục tiêu** | Đưa Javadoc tag ra ngoài Markdown literal. |
| JDK chạy báo `UnsupportedClassVersionError` | Compile có thể PASS trên JDK mới | **FAIL** trên runtime cũ | Docs có thể PASS | Sửa `--release`/runtime target, test version matrix. |
| Code JDK23 preview không chạy trên JDK27 | Compile lịch sử có thể PASS | **FAIL** khi port | Docs có thể PASS | Chuyển sang stable API/cú pháp JDK đích. |

## 16. Các mẫu code không nên coi là đã được kiểm thử

### 16.1. Snippet thiếu import/context

```java
Path path = Path.of("demo.txt");
Files.writeString(path, "hello");
```

Đây có thể là ví dụ hợp lệ **trong một method với imports** `java.nio.file.Path` và `java.nio.file.Files`, nhưng **không phải compilation unit đứng độc lập**. Muốn kiểm thật, tạo một test method trong class hợp lệ, dùng temporary directory và cleanup, tránh ghi trực tiếp vào working directory sản phẩm.

### 16.2. Ví dụ chỉ in output mà không kiểm

```java
System.out.println(Slug.normalize("HELLO"));
```

Dòng này có thể chạy, nhưng stdout không bắt buộc được đối chiếu với contract. Khi viết test, chuyển thành:

```java
String actual = Slug.normalize("HELLO");
if (!"hello".equals(actual)) {
    throw new AssertionError("Expected hello, got " + actual);
}
```

### 16.3. Ví dụ phụ thuộc hệ thống bên ngoài

```java
// Pseudocode: không gọi API có thật trong demo.
var response = paymentGateway.charge(customer, amount);
```

Đây **không phải code hoàn chỉnh để biên dịch**, và **không nên thực thi** trong CI với tài khoản/gateway thật. Với docs cho API thanh toán, dùng **sandbox/mock có xác nhận**, test idempotency/error paths và tránh dữ liệu người dùng thật. Ghi rõ “pseudocode” thay vì gọi đó là **executable snippet**.

### 16.4. Ví dụ có preview API chưa final

```java
// KHÔNG phải code production JDK23/27; chỉ minh họa rủi ro:
// một ví dụ phụ thuộc API Structured Concurrency preview.
```

Nếu docs Java 23 năm 2024 chứa preview type/method, tới JDK 27 cú pháp/behavior có thể khác. Tốt hơn nên **port ví dụ sang API đã final khi có**, hoặc **cô lập một bộ test preview theo đúng JDK N và flags `--enable-preview`**. Với Java SE public docs muốn hỗ trợ nhiều runtime, ưu tiên **stable alternatives** và phân biệt rõ experimental examples.

## 17. Quản trị vòng đời và bảo mật của snippets

### 17.1. Source of truth và tránh code duplication

Thiết kế **ít trùng lặp nhất**:

```text
Production API
    |
    +-- Unit/integration tests (compile/run)
    |      |
    |      +-- Vùng // @start/@end trong source test
    |               |
    |               +-- Javadoc {@snippet file=... region=...}
    |
    +-- Public API docs generated từ cùng release commit
```

Một thay đổi API phải làm **code test fail khi không tương thích**, và vì docs trỏ vào **cùng source test**, đoạn ví dụ cũng được cập nhật khi test sửa. Điều này tốt hơn việc duy trì hai ví dụ giống nhau nhưng ở hai nơi có thể không đồng bộ.

**Nhưng vẫn cần review:** source test có thể bị sửa mà `region` cũ không còn đúng về mặt hướng dẫn, hoặc code snippet bị làm rối bởi setup/assertions. Đừng trộn quá nhiều test internals vào phần hiển thị; chọn region ngắn và rõ.

### 17.2. Test artifacts và release provenance

Mỗi lần publish docs nên có:

| Metadata | Tại sao |
|---|---|
| **JDK vendor/build** dùng để compile/test/javadoc | Phân biệt môi trường và cập nhật doclet/tooling. |
| **Source commit / artifact version** | Docs phải khớp API được phát hành. |
| **Java SE target** `--release N` | Tránh dùng API mới trong docs của thư viện target JDK cũ. |
| **Test suite version/report** | Chứng minh test nào thật sự chạy, không chỉ nói PASS. |
| **Javadoc log/DocLint result** | Bắt file/region/reference errors và warnings. |
| **Generated HTML artifact** | Dễ xem lại sau release và kiểm semantic snippets. |
| **Dependency locks/SBOM** | Reproducibility, đặc biệt với optional examples. |

**Không xuất bản raw test logs chứa secrets, token hoặc đường dẫn nội bộ**. Source snippet có thể xuất hiện trong public docs: mọi giá trị nằm trong vùng đều phải **an toàn để công khai**.

### 17.3. Tối thiểu hóa rủi ro khi chạy ví dụ

- Không chạy snippet có side effect **trên production database**, email gateway, thanh toán hoặc hệ thống thật.
- Dùng **temp directory**, sandbox/test accounts/mock servers và dữ liệu giả.
- Nếu ví dụ tạo virtual threads, network calls hoặc native APIs, có **timeouts, resource limits, cleanup**.
- Giữ test deterministic: tránh `now()`, random không seed, timezone/locale mặc định hoặc thứ tự thread nondeterministic trừ khi chính chúng là đối tượng test.
- Nếu snippet dùng API JDK hiện hành nhưng phụ thuộc native library, chạy kiểm tra trên **đúng OS/CPU/ABI**; `javac` thành công không chứng minh load native thành công.
- Chỉ xuất bản tài liệu sau khi **DocLint + tests + docs review** PASS; việc có Markdown/Javadoc mới không tự tạo bảo đảm security.

## 18. Case study: một pull request làm hỏng contract nhưng Javadoc vẫn đẹp

Giả sử một PR đổi `Slug.normalize` thành:

```java
public static String normalize(String raw) {
    return raw.trim().toLowerCase(); // Mã lỗi có chủ đích:
                                     // không kiểm blank,
                                     // dùng default locale,
                                     // không thay whitespace.
}
```

**Đoạn code này là một phản ví dụ, KHÔNG phải implementation khuyến nghị.** Những điều pipeline sẽ thấy:

1. Java source vẫn **có thể compile PASS**.
2. `SnippetCases.happyPath()` **FAIL** vì output không là `hello-java`.
3. `rejectsBlank()` **FAIL** vì không có `IllegalArgumentException`.
4. `rejectsNull()` có thể vẫn nhận NPE từ `trim()`, nhưng **một test còn PASS không chứng minh toàn bộ API contract được giữ nguyên**.
5. `javadoc` vẫn có thể **render PASS** vì chỉ hiển thị tệp/vùng mà nó tìm được.

**Ý nghĩa:** khi source test vừa là ví dụ tài liệu vừa là kiểm thử hành vi, PR thay đổi API có nguy cơ sai sẽ được phát hiện **trước lúc publish docs**. Một ví dụ “hiển thị đẹp” không bào chữa cho test thất bại.

### 18.1. Khi thay đổi contract là có chủ đích

Nếu sản phẩm quyết định thay semantics từ lowercase-join thành một mapping khác:

- Thảo luận breaking changes và migration guide.
- Thay implementation.
- Sửa *contract tests* và negative tests.
- Sửa ví dụ trong snippet source file.
- Kiểm docs trích đúng vùng và output/exception mới.
- Cân nhắc version docs và thông báo khách hàng nếu API public thay đổi.

**Không đơn giản sửa assertion cho PASS khi code sai yêu cầu ban đầu.** Test expected values phải xuất phát từ **hợp đồng đã được phê duyệt**, không từ output tình cờ của implementation.

### 18.2. Rubric review từng snippet

| Hạng mục | Câu hỏi review | Tín hiệu cần thấy |
|---|---|---|
| **API correctness** | Ví dụ gọi API/signature thực tế? | `javac` PASS. |
| **Runtime correctness** | Positive/negative paths đúng contract? | Unit/integration tests PASS. |
| **Source/doc synchronization** | Docs trích đúng source test đã kiểm? | External region valid; HTML verified. |
| **Compatibility** | Phù hợp minimum JDK và dependency versions? | `--release` + runtime matrix. |
| **Clarity** | Ví dụ copy-paste được, hay đã ghi rõ pseudo-code? | Có imports/context/requirements. |
| **Security** | Có secrets/side effects/sensitive data? | Sanitized fixtures và isolated tests. |
| **Maintenance** | Ai sở hữu snippet khi API đổi? | Owner và CI gates rõ. |

## 19. Bài tập thực hành tích hợp

### Bài 1 — Phân biệt render và test

Một fenced code block chứa:

```java
int n = Integer.parseInt("abc");
System.out.println(n);
```

Tại sao `javadoc` có thể PASS? Hãy viết một Java test có **expected `NumberFormatException`**, và giải thích khi nào đoạn code trên thực sự hợp lệ như ví dụ “minh họa lỗi”.

**Điều kiện đạt:** phân biệt compile, runtime behavior và mục đích tài liệu, có assertion rõ ràng.

### Bài 2 — Reproduce external snippets

Dựng đủ hai tệp `Slug.java` và `SnippetCases.java`, chạy các lệnh trong phần 8. Nộp:

- `java -version`, `javac -version`, `javadoc --version`.
- Lệnh và exit code compile API.
- Lệnh và exit code compile test fixture.
- Đầu ra `SNIPPET TESTS PASSED` từ lần chạy mới.
- Lệnh Javadoc và đường dẫn HTML cuối.

**Điều kiện đạt:** tất cả steps chạy trên đúng source/target và source test nằm ở `--snippet-path` thực.

### Bài 3 — Region boundaries

Thêm vùng `null` vào `SnippetCases.java`, đưa code gọi `Slug.normalize(null)` vào region, rồi thêm tag Javadoc ở class description. Test null **phải chạy trong main/test runner** và được Javadoc render.

**Điều kiện đạt:** code xuất hiện đúng region và markup comment không xuất hiện.

### Bài 4 — Negative tests bắt lỗi

Thử N1/N2/N4 của phần 13 trong một branch thử nghiệm. Ghi cổng nào fail, exit code, diagnostic và cách khôi phục. Giải thích vì sao N2 có thể **không** làm Javadoc báo lỗi.

**Điều kiện đạt:** hiểu khác nhau giữa Java syntax, behavior và Javadoc reference.

### Bài 5 — Không bị đánh lừa bởi PASS giả

Trong `SnippetCases.java`, thay mọi kiểm tra bằng `assert ...;` và chạy JVM không có `-ea`. Có thể xảy ra chuyện gì? Sửa test bằng câu điều kiện ném `AssertionError` hoặc JUnit `assertEquals`.

**Điều kiện đạt:** tests thật sự kiểm expected values, không chỉ in dòng PASS.

### Bài 6 — Javadoc thiếu file

Đổi tên `SnippetCases.java` mà quên sửa `{@snippet file=...}` hoặc `--snippet-path`. Phân tích lỗi dự kiến khi generate docs. Có khác việc test class không compile không?

**Điều kiện đạt:** phân biệt Javadoc search path với Java test source/classpath.

### Bài 7 — Drift trong hybrid snippet

Thay một chữ ở đoạn inline của hybrid `{@snippet ... : ...}` nhưng giữ external source cũ. Quan sát lỗi theo đặc tả và giải thích **tại sao vẫn cần tests runtime** nếu inline/external đã khớp.

**Điều kiện đạt:** hiểu **text equality ≠ behavior correctness**.

### Bài 8 — Markdown code fence

Một tài liệu dùng `///` và fenced code block chứa 20 dòng Java, không có snippet file. Thiết kế:

- Một strategy trích xuất và ghép template class để compile, **hoặc**
- Kế hoạch externalize thành source test có named regions.

**Điều kiện đạt:** có một đường thực để biến **văn bản** thành **mã có context và assertions**.

### Bài 9 — Version matrix

Thư viện của team có public API chạy trên **JDK 17**, trong khi Javadoc đang được tạo bằng **JDK 27** và dùng `///`. Đề xuất compiler target, runtime tests và docs toolchain. Vì sao không có chuyện “docs tạo trên JDK27 thì class file bắt buộc major 71”?

**Điều kiện đạt:** phân biệt **documentation tool version** với Java SE API/bytecode target.

### Bài 10 — Một API dùng tính năng mới

Docs chứa ví dụ `Stream.gather(...)`. Xác định **minimum JDK stable** của API này; phải thay `--release 23` bằng giá trị nào nếu sample bắt buộc dùng Gatherers bản final? Vì sao không nên khuyên bật preview từ Java23?

**Điều kiện đạt:** Gatherers final JDK24; dùng `--release 24` và tests/runtime 24+.

### Bài 11 — Lỗi Unicode và locale

Mở rộng `Slug.normalize` có khả năng xử lý Unicode whitespace và locale policy của một sản phẩm đa ngôn ngữ. Viết test cho tiếng Việt, Turkish locale edge cases và ký tự Unicode. Giải thích tại sao một code example dùng `Locale.getDefault()` có thể không deterministic.

**Điều kiện đạt:** định nghĩa **hợp đồng Unicode cụ thể**, không tự coi demo ASCII hiện tại đã xử lý toàn cầu.

### Bài 12 — Docs security review

Một external snippet chứa token test thật và gửi request tới database production. Đề xuất thay thế test fixtures/credentials/service endpoint, audit raw HTML và quản lý logs khi publish docs.

**Điều kiện đạt:** test được cô lập, không có secrets hoặc side effects production.

### Bài 13 — Bằng chứng phiên bản release

Một nhóm tạo Javadoc từ commit A nhưng source library phát hành từ commit B. Dù cả hai pipeline PASS, điều gì có thể sai? Thiết kế metadata gồm commit SHA, JDK vendor/build, test report và checksum source.

**Điều kiện đạt:** docs và artifact gắn với **cùng release identity**.

### Bài 14 — Review tài liệu có replacement markup

Một external snippet có `@replace` biến một chuỗi trong source thành `"<TOKEN>"` trên trang HTML. Code gốc compile và test PASS. Làm thế nào xác minh replacement không làm người đọc hiểu nhầm mã chạy thật?

**Điều kiện đạt:** phân biệt runtime source với rendered text, ghi rõ placeholder/pseudocode.

### Bài 15 — Kiểm thử không kết thúc

Một snippet minh họa virtual threads hoặc HTTP server có thể treo nếu quên đóng executor/server. Đề xuất test timeout, resource cleanup và tách API demo khỏi integration load tests. Có nên để Javadoc build tự chạy server ấy không?

**Điều kiện đạt:** **không** cho doclet thực thi code; test runner cô lập với timeout và shutdown.

### Bài 16 — Xây checklist PR hoàn chỉnh

Chọn một public method của thư viện; tạo docs bằng `///` và external snippet, một positive test, một negative test, Javadoc DocLint và HTML semantic assertions. Nộp file tree, commands, test report, HTML evidence và ghi chú về JDK target.

**Điều kiện đạt:** đủ các lớp kiểm tra compile, execute, region/render, compatibility và release provenance.

## 20. Đáp án định hướng và rubric

### 20.1. Đáp án ngắn theo nhóm

| Nhóm bài | Ý bắt buộc |
|---|---|
| 1, 4, 5 | `javadoc` không thực thi snippet; `javac` kiểm syntax/types; test runner kiểm output/exception với asserts có hiệu lực. |
| 2, 3, 6 | `--snippet-path` độc lập với `-sourcepath`/`-cp`; `file` và `region` phải tìm đúng source đã test, marker được xử lý nhưng không hiện ra HTML. |
| 7, 8 | Hybrid chỉ so nội dung inline/external; fenced Markdown là text literal, cần extractor hoặc external Java fixture nếu muốn compile. |
| 9–10 | `--release` phụ thuộc minimum runtime/API, Javadoc Markdown đã stable từ JDK23; Gatherers final JDK24, không khuyên preview cũ. |
| 11–12 | Unicode/locale/side effects phải có contract/test riêng, không đưa secrets hay production side effects vào examples. |
| 13–14 | Pin source/artifact/docs cùng commit; markup `@replace` thay **rendered text** chứ không đổi source code đã test. |
| 15–16 | Test runner dùng timeouts/cleanup; publish chỉ sau khi compile + test + DocLint + HTML review PASS. |

### 20.2. Thang đánh giá thực hành

| Tiêu chí | Trọng số | Mức đạt |
|---|---:|---|
| **Cấu trúc và source test** | 20% | Source API + executable snippet fixture, region rõ và có cùng package/context. |
| **Biên dịch theo JDK target** | 15% | Có `--release` hợp lệ, dependency resolution và compile logs. |
| **Runtime assertions** | 20% | Positive/negative tests và exit codes thật, không PASS giả. |
| **Javadoc reference/HTML** | 20% | File/region đúng, DocLint, rendered snippet đúng source. |
| **Version/security** | 15% | Stable API, đúng runtime matrix, không secrets/side effects. |
| **CI/release provenance** | 10% | Clean pipeline, reproducible release metadata, error diagnostics. |

**Tổng 100%.** Không cho điểm tối đa nếu chỉ tạo được HTML mà không chạy test; cũng không tối đa nếu test chạy đúng nhưng Javadoc đang hiển thị một ví dụ khác.

## 21. Checklist trước khi merge và publish Java API docs

```text
[ ] Chọn JDK toolchain còn được hỗ trợ; ghi vendor/build cụ thể.
[ ] Javadoc Markdown /// là stable từ JDK23, không yêu cầu preview.
[ ] {@snippet} là standard từ JDK18, không phải incubator.
[ ] API contract trong prose khớp implementation và exceptions.
[ ] Javadoc snippet có mục tiêu rõ: inline/external/hybrid/fenced Markdown.
[ ] Các ví dụ public API quan trọng có executable test source thật.
[ ] Test source có package/import/class/method context compile được.
[ ] Source API và test fixtures compile theo --release của library target.
[ ] Không vô tình dùng API final của JDK24/25 trong target JDK23.
[ ] Test runner thực sự chạy; process exit code được CI kiểm.
[ ] Assertions có hiệu lực (JUnit asserts hoặc if/throw, không PASS giả).
[ ] Positive, negative và boundary scenarios đáp ứng contract.
[ ] External snippet file có đúng vị trí tìm kiếm, không bị shadow bởi file cũ.
[ ] --snippet-path độc lập với --sourcepath và compile classpath.
[ ] Mọi region @start/@end có tên/ranh giới hợp lệ.
[ ] File/vùng được Javadoc hiển thị chính là mã đã được compile/run.
[ ] Hybrid snippet nếu có không lệch text giữa inline và external.
[ ] @replace/@highlight/@link được review về rendered semantics.
[ ] Fenced code block nếu cần test phải có fixture/extractor tương ứng.
[ ] DocLint -Xdoclint:all và -Werror không phát sinh lỗi/warning chặn release.
[ ] Trang HTML tồn tại và các snippets được review theo ngữ nghĩa.
[ ] Không coi Javadoc PASS là bằng chứng code example compile/run.
[ ] Tests có timeout/cleanup khi cần, không dùng production side effects.
[ ] Secrets, customer data, private endpoints không xuất hiện trong docs/logs.
[ ] Build/docs/test artifacts gắn cùng release commit/checksum.
[ ] CI clean workspace và kiểm exit codes của tất cả bước.
[ ] Có owner để cập nhật snippets khi API/dependency/JDK thay đổi.
```

## 22. Kết luận ứng dụng

**Javadoc không phải trình biên dịch hay test runner cho code snippets.** Kể từ **JDK 18**, `{@snippet}` đã hỗ trợ mã bên ngoài và markup regions; từ **JDK 23**, Markdown documentation comments `///` giúp diễn đạt code spans, fenced code blocks và tài liệu API dễ đọc. Cả hai vẫn là cơ chế **chính thức** trên JDK hiện hành, **không cần cờ preview/incubator**.

Một hệ thống tài liệu đáng tin cậy phải đáp ứng các điều kiện độc lập:

1. **Source API và source ví dụ compile được** với minimum JDK/API target rõ ràng.
2. **Bài test chạy thật** và khẳng định kết quả/exception theo contract.
3. **Javadoc lấy đúng source/region** từ những tệp đã được kiểm, không dùng một bản sao lỗi thời.
4. **Rendered HTML được review**, vì DocLint không phát hiện mọi lỗi Markdown hoặc khác biệt giữa văn bản được hiển thị và ý định người viết.
5. **Pipeline tái lập được**, không đưa secrets hoặc side effects production vào ví dụ, có owner/versioning khi Java/JDK/dependencies phát triển.

Để đạt đồng thời các điều kiện, cách thực dụng là **external snippet trỏ tới Java test source**: compiler biết các types và imports, test runner kiểm hành vi, còn Javadoc chỉ trích đúng phần source cần dạy. Với Markdown fenced blocks không có file source bên ngoài, phải **thêm test fixture hoặc extraction pipeline riêng** nếu muốn khẳng định “ví dụ đã được kiểm thử”.

**Thông điệp quan trọng:** một trang Javadoc render đẹp là **điều kiện cần về trình bày**, không phải **bằng chứng về tính đúng của mã**.

## 23. Tài liệu chính thức và nguồn đối chiếu

1. [OpenJDK — JEP 413: Code Snippets in Java API Documentation](https://openjdk.org/jeps/413) — `{@snippet}` được chuẩn hóa từ JDK 18, động cơ, ngoại lệ và hướng external code.
2. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467) — `///` và CommonMark trong JavaDoc từ JDK 23, không phải preview.
3. [Oracle JDK 27 — Documentation Comment Specification for Standard Doclet](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html) — inline/external/hybrid snippets, file/class attributes, regions, markup, literal Markdown boundaries.
4. [Oracle JDK 27 — The javadoc Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javadoc.html) — `--snippet-path`, `-sourcepath`, `-subpackages`, `-Xdoclint`, `-Werror`, encoding và outputs.
5. [Oracle JDK 27 — JavaDoc Guide](https://docs.oracle.com/en/java/javase/27/javadoc/index.html) — hướng dẫn tool, snippets, Markdown documentation comments.
6. [Oracle JDK 26 — Snippets](https://docs.oracle.com/en/java/javase/26/javadoc/snippets.html) — cơ chế class/file, local `snippet-files`, `@start`/`@end`, external/hybrid, display markup.
7. [Oracle — Programmer's Guide to Snippets](https://docs.oracle.com/en/java/javase/22/javadoc/programmers-guide-snippets.html) — nói rõ Standard Doclet **không compile/test snippets**, cách thử với tools bên ngoài.
8. [Oracle JDK 27 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/27/javadoc/using-markdown-documentation-comments.html) — `///`, fenced blocks, literal tags, CommonMark rendering.
9. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, classpath/module-path, source/API compatibility.
10. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — classpath, runtime, flags, target JDK constraints.
11. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) — tại sao preview code gắn chặt với release và không nên dùng mù khi port.
12. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) và [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — ví dụ feature được final JDK 24/25, phân biệt minimum JDK khi kiểm snippets.
13. [CommonMark — Fenced Code Blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks) và [Code Spans](https://spec.commonmark.org/0.31.2/#code-spans) — các vùng literal của Markdown không tự kiểm cú pháp Java.
14. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — xác minh trạng thái final/preview theo JDK mục tiêu.
15. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK vendor/release còn support khi chạy tests và publish tài liệu.

> **Giới hạn STEP 4:** Các đường dẫn, code Java và shell commands ở bài là **hướng dẫn cho người học tự tạo project và thực hiện**. Worker **không tạo thêm file nguồn/test**, **không chạy `javac`/`javadoc`/JUnit/CI thật** trong workspace này và **chưa thực hiện vòng Content QA chuyên môn STEP 6**. Những dòng output/HTML nói “kỳ vọng” phải được kiểm chứng trên JDK/toolchain tương ứng khi làm bài.
