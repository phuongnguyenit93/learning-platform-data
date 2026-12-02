# Bản đồ tính năng Java 23 còn áp dụng và phiên bản hiện hành

## 1. Đọc Java 23 từ góc nhìn JDK hiện đại

**Java 23** phát hành ngày **17/09/2024**, là bản phát hành tính năng theo chu kỳ sáu tháng, **không phải LTS**. Nó có **12 JEP**, trong đó nhiều cải tiến ngôn ngữ và thư viện khi ấy đang ở trạng thái *preview* hoặc *incubator*. Đến thời điểm đối chiếu **29/11/2026**, **Java 27** đã phát hành, còn **Java 25 là bản LTS** phù hợp để cân nhắc làm nền tảng nâng cấp dài hạn nếu được nhà cung cấp hỗ trợ.

Bài thuộc chương **Định hướng Java 23** của module `JAVA_VERSION_JAVA23`, với đề bài trực tiếp: **“Bản đồ tính năng Java 23 còn áp dụng và phiên bản hiện hành”**. Mục đích không phải hướng dẫn đưa JDK 23 cũ vào sản phẩm mới, mà là **truy nguồn một ý tưởng xuất hiện quanh Java 23 tới API/cơ chế được hỗ trợ hiện nay**, đặc biệt ở Javadoc Markdown, công cụ, thư viện và xu hướng phát triển ngôn ngữ.

Một quyết định đúng phải phân biệt:

1. **Khởi điểm**: tính năng có mặt trong JDK 23 dưới hình thức nào?
2. **Tiến hóa**: JEP tiếp theo có thay đổi API, cú pháp hoặc tùy chọn không?
3. **Trạng thái hiện tại**: đã final, còn preview, đang incubating, bị deprecate hay đã removed?
4. **Ngưỡng JDK để dùng**: có thể dùng `--release 23` hay cần `24`/`25`/`27`?
5. **Quyết định ứng dụng**: nên dùng trong production, thử nghiệm có kiểm soát, hay phải di trú khỏi lối làm cũ?

> **Nguyên tắc của bài:** chỉ khuyến nghị các cơ chế **còn áp dụng hiện giờ**. Các trạng thái Java 23 và cờ preview của thời điểm đó chỉ được dùng như **lịch sử để hiểu sự tiến hóa**, không phải chỉ dẫn mặc định cho JDK 27.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Kể tên và phân nhóm đủ **12 JEP của Java 23**.
- Tra **JEP / Oracle Release Notes / Javadoc** để xác định trạng thái hiện hành.
- Nhận ra **Class-File API** và **Stream Gatherers** đã final từ JDK 24.
- Nhận ra **Scoped Values**, **module imports**, **compact source files**, **flexible constructor bodies** đã final ở JDK 25.
- Nhận ra **primitive patterns**, **structured concurrency**, **Vector API** vẫn chưa final trong JDK 27.
- Sử dụng **Markdown Javadoc `///`** của JEP 467 bằng JDK 23+ mà không cần preview.
- Hiểu **Generational ZGC** đang được dùng khi chọn ZGC và chế độ non-generational đã bị loại bỏ.
- Lập checklist lựa chọn API và cấu hình build theo minimum supported JDK.

## 2. Các nhãn trạng thái không được đánh đồng

| Trạng thái | Ý nghĩa | Quy tắc sử dụng |
| --- | --- | --- |
| **Final / permanent / standard** | Ngôn ngữ/API/cơ chế đã trở thành tính năng chính thức ở JDK được chỉ định. | Có thể dùng khi minimum JDK đáp ứng, nhưng vẫn cần test và xác minh vendor/runtime. |
| **Preview** | Ngôn ngữ hoặc API đang lấy phản hồi, có thể thay đổi mạnh ở JDK tiếp theo. | Dùng **`--enable-preview` trên chính JDK phát hành preview**; không bảo đảm source/binary tương thích qua release. |
| **Incubator** | API thử nghiệm trong module `jdk.incubator.*` riêng. | Thêm `--add-modules` và test module có mặt trong JDK; **không coi như API final**. |
| **Deprecated** | Vẫn có thể có mặt nhưng không nên dùng hoặc được đánh dấu sẽ loại bỏ. | Lên kế hoạch thay thế; xem `since`, `forRemoval` và tình trạng release đích. |
| **Removed** | API/cơ chế đã bị xóa khỏi JDK upstream của phiên bản đó. | Không thể khôi phục chỉ bằng `--enable-preview` hoặc thêm một JVM flag. |
| **Withdrawn** | Đề xuất/preview đã bị rút, không tiếp tục có mặt trong JDK mới theo thiết kế cũ. | Không xây code mới theo ví dụ preview cũ. |
| **JDK-specific** | Công cụ, VM flag hoặc module ngoài bảo đảm Java SE chung. | Kiểm tra đúng JDK vendor, VM implementation, runtime image và release notes. |

Đặc biệt, **`--enable-preview` không có nghĩa bật toàn bộ tính năng mới**. Ví dụ **Markdown Javadoc**, `Gatherers` final ở JDK 24, và `ScopedValue` final từ JDK 25 **không cần** cờ này. Ngược lại, `jdk.incubator.vector` dùng `--add-modules` chứ không dựa vào `--enable-preview`.

## 3. Bản đồ đủ 12 JEP của Java 23, cập nhật đến Java 27

Bảng dưới đây là **bản đồ điều hướng chính**: cột đầu ghi **trạng thái khi xuất hiện trên Java 23**, cột sau cho biết **trạng thái đã xác minh ở 29/11/2026**.

| JEP tại Java 23 | Nhóm / trạng thái **JDK 23** | Diễn tiến đến **JDK 27** | Khuyến nghị hiện hành |
| --- | --- | --- | --- |
| **[JEP 455](https://openjdk.org/jeps/455)** — Primitive Types in Patterns, `instanceof`, `switch` | **First Preview** — ngôn ngữ | JDK 24 JEP 488 (2nd); 25 JEP 507 (3rd); 26 JEP 530 (4th); **27 JEP 532 (5th Preview)**. | **Chưa final**; thí nghiệm với đúng JDK 27/`--enable-preview`, không dùng syntax preview 23 làm chuẩn. |
| **[JEP 466](https://openjdk.org/jeps/466)** — Class-File API | **Second Preview** — thư viện | **Final ở JDK 24, JEP 484**, package `java.lang.classfile`. | Có thể dùng trong code mới **JDK 24+**, không cần preview. |
| **[JEP 467](https://openjdk.org/jeps/467)** — Markdown Documentation Comments | **Final ngay JDK 23** — công cụ Javadoc | Vẫn được `javadoc` hỗ trợ trên JDK 24–27. | **Dùng ngay** khi toolchain `javadoc` ≥23; comment `///`. |
| **[JEP 469](https://openjdk.org/jeps/469)** — Vector API | **Eighth Incubator** — `jdk.incubator.vector` | Tiếp tục incubator; **JDK 27: JEP 537 (12th Incubator)**. | Chỉ dùng khi chấp nhận API chưa final, thêm `--add-modules jdk.incubator.vector` và benchmark. |
| **[JEP 471](https://openjdk.org/jeps/471)** — Deprecate Unsafe memory access for removal | **Deprecated for removal** từ JDK 23 | JDK 24 **JEP 498** bắt đầu runtime warnings; JDK 27 vẫn có chính sách `allow/warn/debug/deny`. | **Di trú** sang `VarHandle` và `MemorySegment`/FFM; không viết code mới dùng memory access của `sun.misc.Unsafe`. |
| **[JEP 473](https://openjdk.org/jeps/473)** — Stream Gatherers | **Second Preview** — Stream API | **Final ở JDK 24, JEP 485**. | Dùng `Stream.gather`/`Gatherers` trên JDK 24+, không cần preview. |
| **[JEP 474](https://openjdk.org/jeps/474)** — ZGC: Generational Mode by Default | **Thay đổi VM/GC chính thức** | **JDK 24 JEP 490 xóa non-generational mode**; generational là chế độ ZGC còn lại đến 27. | Chọn `-XX:+UseZGC` khi phù hợp latency, đo GC; **không dùng `ZGenerational` flag cũ**. |
| **[JEP 476](https://openjdk.org/jeps/476)** — Module Import Declarations | **First Preview** — ngôn ngữ | JDK 24 JEP 494 (2nd); **final JDK 25, JEP 511**. | Dùng `import module java.base;` trên **JDK 25+** khi giúp code dễ đọc. |
| **[JEP 477](https://openjdk.org/jeps/477)** — Implicitly Declared Classes and Instance Main Methods | **Third Preview** — ngôn ngữ | JDK 24 JEP 495 (4th); **JDK 25 JEP 512 final** dưới tên *Compact Source Files and Instance Main Methods*. | Dùng cú pháp **JDK 25+**, `java.lang.IO`, không sao chép `java.io.IO` preview cũ. |
| **[JEP 480](https://openjdk.org/jeps/480)** — Structured Concurrency | **Third Preview** — thư viện | Vẫn tiến hóa; **JDK 27 JEP 533 (Seventh Preview)**. | **Chưa final**; tra `StructuredTaskScope` theo JDK đích, không giữ mã preview 23 nguyên trạng. |
| **[JEP 481](https://openjdk.org/jeps/481)** — Scoped Values | **Third Preview** — thư viện | JDK 24 JEP 487 (4th); **final JDK 25, JEP 506**. | Dùng `ScopedValue` chuẩn **JDK 25+** để truyền context đọc theo scope. |
| **[JEP 482](https://openjdk.org/jeps/482)** — Flexible Constructor Bodies | **Second Preview** — ngôn ngữ | JDK 24 JEP 492 (3rd); **final JDK 25, JEP 513**. | Dùng mã xác thực/tính toán an toàn trước `super(...)` theo **JDK 25+**. |

**Diễn giải nhanh:** **12 JEP không có nghĩa Java 23 đã final 12 tính năng.** Tại Java 23, **Markdown Javadoc** và **thay đổi mặc định của ZGC** là các thay đổi đã chính thức, trong khi phần lớn các mục “ngôn ngữ mới” còn preview và Vector API vẫn incubator. Việc JEP 471 deprecate một API nội bộ cũng **không phải tính năng nên bắt đầu dùng**.

**Nguồn:** [Oracle JDK 23 Release Notes, 17/09/2024](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Oracle JDK 27 Release Notes, 15/09/2026](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Java Language Changes Summary JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).

## 4. Bản đồ thời gian: từ preview sang final hoặc tiếp tục thử nghiệm

```mermaid
flowchart TD
    A["JDK 23 • 09/2024\n12 JEP • nhiều preview/incubator"] --> B["JDK 24 • 03/2025\nClass-File API & Gatherers final\nNon-generational ZGC removed"]
    B --> C["JDK 25 LTS • 09/2025\nScoped Values final\nModule imports final\nCompact source final\nFlexible constructors final"]
    C --> D["JDK 26 • 03/2026\nPrimitive patterns: 4th preview\nStructured: 6th preview\nVector: 11th incubator"]
    D --> E["JDK 27 • 09/2026\nPrimitive patterns: 5th preview\nStructured: 7th preview\nVector: 12th incubator"]
    A --> F["JEP 467 Markdown Javadoc\nĐã final từ JDK 23\nTiếp tục hỗ trợ ở JDK 27"]
    A --> G["JEP 471 Unsafe memory access\nDeprecated for removal JDK 23\nCảnh báo runtime từ JDK 24"]
```

### 4.1. Tính năng đã final ở bản sau không mang theo API preview y nguyên

Tại JDK 23, code `ScopedValue` hay `StructuredTaskScope` có thể phải dùng flag preview và chữ ký riêng. Khi một API được chuẩn hóa hoặc tái preview:

- Package/class/method names có thể được sửa.
- Life-cycle/cancellation/error handling có thể được thiết kế lại.
- Startup/compile flags khác.
- Bytecode dùng preview của JDK 23 không được bảo đảm chạy trên JDK 24/25/27.

**Không có cơ chế “bật preview 23” trên JDK 27.** Hãy xây source theo chính API của JDK mà chương trình được chạy và compile; thay đổi trước đó chỉ dùng để đọc lịch sử.

### 4.2. Tính năng final không có nghĩa luôn phải sử dụng

`Gatherers` rất tiện để tạo pipeline có intermediate operations mới, nhưng nếu `map/filter` đã rõ ràng thì không cần thay thế. `ScopedValue` phù hợp với **dữ liệu context không thay đổi trong dynamic scope**, không thay mọi `ThreadLocal` có dữ liệu cần mutate. `Module import` giảm số import nhưng đôi khi import tường minh tốt hơn trong thư viện lớn. **Chọn giải pháp theo nhu cầu**, không theo số JEP mới nhất.

## 5. JEP 467 — Markdown Javadoc: giá trị ổn định từ Java 23

Đây là một trong những thay đổi **trực tiếp sử dụng được từ JDK 23 và tiếp tục áp dụng đến hiện nay**.

Từ JDK 23, chuẩn doclet của `javadoc` chấp nhận tài liệu comment theo **CommonMark** bằng các dòng liền nhau bắt đầu bằng **ba dấu gạch chéo `///`**. Thay vì buộc mô tả dài sử dụng HTML xen kẽ, lập trình viên có thể viết:

- Markdown headings, ordered/unordered lists, bảng đơn giản.
- Inline code và code blocks.
- Liên kết giữa phần tử Java, Javadoc tags `@param`, `@return`, `@throws`.
- `doc-files/*.md` để bổ sung tài liệu package.

### 5.1. Ví dụ có thể biên dịch: `MarkdownDoc23.java`

```java
/// # Công cụ tính điểm
///
/// Chứa hàm tính điểm sử dụng API Java chuẩn.
///
/// * Trả về kết quả mới, không biến đổi đầu vào.
/// * Dùng `Math.multiplyExact` để phát hiện overflow.
///
/// @see java.lang.Math
public final class MarkdownDoc23 {
    private MarkdownDoc23() { }

    /// Tính điểm thưởng gấp đôi.
    ///
    /// @param points điểm gốc, phải không âm
    /// @return giá trị gấp đôi
    /// @throws IllegalArgumentException nếu `points` âm
    /// @throws ArithmeticException nếu kết quả tràn số
    public static int doublePoints(int points) {
        if (points < 0) {
            throw new IllegalArgumentException("Negative points");
        }
        return Math.multiplyExact(points, 2);
    }

    public static void main(String[] args) {
        System.out.println(doublePoints(21));
    }
}
```

**Chú ý:** `///` là phần **Java source comment** mà công cụ `javadoc` hiểu, **không phải một tính năng preview của ngôn ngữ**. Để dễ liên kết type/method trong nội dung, có thể sử dụng Javadoc tags hoặc Markdown links theo [Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html).

Chạy trong thư mục thực hành:

```bash
javac --release 23 MarkdownDoc23.java
java MarkdownDoc23

# Tạo HTML và xem warnings của doclet.
javadoc -d api-docs -Xdoclint:all MarkdownDoc23.java
```

Kết quả nghiệp vụ:

```text
42
```

Thư mục `api-docs` sẽ có các trang HTML do `javadoc` tạo. Từ **JDK 23 trở lên không cần `--enable-preview`** để sử dụng Markdown comments.

### 5.2. Những lỗi thường gặp với `///`

- Phải đặt comment **ngay trước declaration** được mô tả, trước annotation/modifier theo đặc tả.
- Một chuỗi comment Markdown phải **liền kề**; dòng trống **không bắt đầu bằng `///`** làm ngắt khối.
- Viết `///` trong một string/comment thông thường **không tạo Javadoc**.
- Markdown documentation comments khác với tài liệu `README.md` ở root repository; để doclet kết hợp, dùng đúng `doc-files` hoặc doc comments.
- Đừng tạo ví dụ với `{@code ...}`/`<pre>` rồi khẳng định Markdown không thể dùng cùng Javadoc tags: chuẩn doclet hỗ trợ phối hợp các dạng thích hợp.

**Áp dụng:** cải thiện tài liệu Java APIs, README-like snippets sát source code, API client libraries và giảm chi phí bảo trì Javadoc.

## 6. JEP 466 → JEP 484: Class-File API đã final từ Java 24

**Java 23:** Class-File API ở **second preview** (JEP 466). **Java 24:** JEP 484 đã đưa `java.lang.classfile` thành **API chuẩn**. Từ đó trên JDK 24–27, ứng dụng có thể đọc, tạo và biến đổi Java class file mà không cần dùng các internal APIs không ổn định của JDK.

**Ứng dụng thực tế:**

- Công cụ phân tích lớp `.class` để kiểm tra metadata hoặc bytecode.
- Sinh bytecode cho compiler/DSL framework.
- Class transforms khi instrument ứng dụng.
- Test pipeline kiểm tra class-file versions, bytecode models và thuộc tính class.
- Tăng tính tương thích công cụ khi JVM class-file format tiến hóa.

### 6.1. Ví dụ JDK 24+: `ClassFileReader24.java`

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public final class ClassFileReader24 {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileReader24 path/to/File.class");
        }
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: "
                + model.thisClass().asInternalName());
        System.out.println("Superclass: "
                + model.superclass().map(
                        symbol -> symbol.asInternalName()).orElse("<none>"));
    }
}
```

Biên dịch/chạy:

```bash
javac --release 24 ClassFileReader24.java
java ClassFileReader24 ClassFileReader24.class
```

`ClassFile.of().parse(Path)` là API chính thức JDK 24+. Khi xây tooling production cần kiểm thử **classfile versions/attributes thực tế**, version-sensitive transformations và policy khi gặp malformed classfiles.

**Không cần `--enable-preview` trên JDK 24–27.** Cũng không dùng package nội bộ kiểu `jdk.internal.org.objectweb.asm` để thay thế API đã chuẩn hóa; JDK internals không phải hợp đồng cho libraries.

## 7. JEP 473 → JEP 485: Stream Gatherers đã final từ Java 24

**Java 23:** `Stream.gather`/`Gatherer` đang **second preview** (JEP 473). **Java 24:** **JEP 485** chuẩn hóa Stream Gatherers, cung cấp cách thêm **custom intermediate operations** vào Stream.

Các gatherers tích hợp đáng chú ý trong `java.util.stream.Gatherers`:

| Gatherer | Sử dụng phù hợp |
| --- | --- |
| `windowFixed(n)` | Nhóm các phần tử liên tiếp thành những cửa sổ không chồng lấn. |
| `windowSliding(n)` | Các cửa sổ trượt phục vụ phân tích chuỗi quan sát. |
| `scan(initial, integrator)` | Tính trạng thái tích lũy và xuất kết quả theo tiến trình. |
| `fold(initial, integrator)` | Gộp một luồng phần tử thành giá trị kết thúc. |
| `mapConcurrent(maxConcurrency, mapper)` | Ánh xạ với concurrency có giới hạn; kiểm tra thứ tự và mô hình workload. |

### 7.1. Ví dụ JDK 24+: `Gatherers24Demo.java`

```java
import java.util.List;
import java.util.stream.Gatherers;

public final class Gatherers24Demo {
    public static void main(String[] args) {
        List<List<Integer>> batches = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(batches);
    }
}
```

```bash
javac --release 24 Gatherers24Demo.java
java Gatherers24Demo
```

Output:

```text
[[1, 2], [3, 4], [5]]
```

**Không đánh đồng:** `windowFixed` không bảo đảm nhóm cuối đủ kích thước `n`. Với custom gatherer, phải hiểu **state, integrator, finisher, cancellation và parallel execution**; không giả định mọi gatherer đều phù hợp với parallel streams. Với `mapConcurrent`, nên giới hạn mức concurrency theo I/O/downstream capacity.

**Quyết định:** sử dụng trực tiếp trên JDK 24+ khi pipeline cần intermediate behavior; trên JDK 21 minimum, không import `Gatherers` trong code baseline vì API chưa tồn tại.

## 8. JEP 481 → JEP 506: Scoped Values đã final từ Java 25

**Java 23:** `ScopedValue` là **third preview** (JEP 481). **Java 24:** fourth preview (JEP 487). **Java 25:** **JEP 506** đã chính thức hóa API. JDK 25–27 dùng `java.lang.ScopedValue` chuẩn.

### 8.1. Khi nào nên dùng?

- Request/correlation ID được truyền trong call chain mà không lặp tham số.
- Context bất biến như tenant ID, tracing metadata hay security context đã xác thực.
- Kết hợp virtual threads và structured tasks theo quy tắc kế thừa context của API hiện hành.

**Không dùng `ScopedValue` để thay thế mọi `ThreadLocal`**. Nó hướng tới **binding trong một dynamic scope**, không cung cấp cơ chế ghi đè tùy tiện/giữ trạng thái mutable lâu dài kiểu thread-local. Khi truyền dữ liệu bảo mật, phải quản lý **scope, key visibility và nguồn context**, không coi API như authorization mechanism.

### 8.2. Ví dụ chuẩn JDK 25+: `ScopedContext25Demo.java`

```java
import java.lang.ScopedValue;

public final class ScopedContext25Demo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void handleRequest() {
        System.out.println("Request = " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedContext25Demo::handleRequest);

        System.out.println("Bound afterwards = "
                + REQUEST_ID.isBound());
    }
}
```

```bash
javac --release 25 ScopedContext25Demo.java
java ScopedContext25Demo
```

Output:

```text
Request = req-42
Bound afterwards = false
```

Chương trình **không cần `--enable-preview`** trên JDK 25+. Chỉ cần **JDK 25+ thực tế**: `javac --release 25` trên toolchain đích và runtime đủ API. Không copy ví dụ preview của Java 23 rồi giả định mọi chi tiết API/structured-concurrency interaction đã giữ nguyên.

## 9. Ba thay đổi ngôn ngữ Java 23 đã final cùng Java 25

### 9.1. Module Import Declarations — JEP 476 → JEP 511

Trong Java 23, `import module M;` là **preview**. Từ **JDK 25**, **JEP 511** đưa cú pháp vào ngôn ngữ chuẩn.

```java
// ModuleImport25Demo.java
import module java.base;

public final class ModuleImport25Demo {
    public static void main(String[] args) {
        List<String> labels = List.of("a", "b", "c");
        System.out.println(labels);
    }
}
```

```bash
javac --release 25 ModuleImport25Demo.java
java ModuleImport25Demo
```

`import module java.base;` nhập các public top-level types trong những packages được module export vào phạm vi tìm kiếm type names, **không có nghĩa ứng dụng tự động được phép truy cập mọi non-exported package**. Khi code lớn dễ xung đột tên, import tường minh vẫn giúp dễ đọc.

### 9.2. Compact Source Files + Instance Main — JEP 477 → JEP 512

Ở Java 23, implicitly declared classes và instance main còn preview. Từ **JDK 25**, **JEP 512** đã chuẩn hóa *Compact Source Files and Instance Main Methods*.

Tệp ngắn **`Hello25.java`**:

```java
void main() {
    IO.println("Xin chào từ Java 25+");
}
```

Chạy trên **JDK 25+**:

```bash
java Hello25.java
```

**Không dùng `java.io.IO` của preview JDK 23/24 làm hướng dẫn hiện hành**: với JDK 25 final, **`IO` nằm ở `java.lang.IO`**, và nên gọi `IO.println` tường minh. Compact source files hữu ích cho ví dụ, scripts đơn giản và nhập môn, nhưng **không thay thế module/package organization** của ứng dụng lớn.

### 9.3. Flexible Constructor Bodies — JEP 482 → JEP 513

Ở Java 23, phần câu lệnh an toàn **trước `super(...)`/`this(...)`** là second preview. Từ **JDK 25**, **JEP 513** đã final.

```java
// Constructor25Demo.java
import java.util.Objects;

class NamedThing {
    NamedThing(String label) {
        System.out.println("Constructed: " + label);
    }
}

public final class Constructor25Demo extends NamedThing {
    Constructor25Demo(String value) {
        String checked = Objects.requireNonNull(value).trim();
        if (checked.isEmpty()) {
            throw new IllegalArgumentException("Blank label");
        }
        super(checked);
    }

    public static void main(String[] args) {
        new Constructor25Demo(" example ");
    }
}
```

```bash
javac --release 25 Constructor25Demo.java
java Constructor25Demo
```

**Giới hạn:** Các lệnh trước `super(...)` không được đọc hoặc sử dụng **`this` theo cách chưa hợp lệ**; quy tắc khởi tạo object/constructor safety vẫn do Java Language Specification quản lý. Với class con có field cần khởi tạo trước superclass constructor để ngăn trạng thái default lộ ra qua overridden methods, API này có giá trị đặc biệt.

## 10. Ba tính năng từ Java 23 vẫn chưa final ở Java 27

| Khả năng | Java 23 | Java 27 | Cách dùng có kiểm soát |
| --- | --- | --- | --- |
| **Primitive patterns, `instanceof` và `switch`** | JEP 455 — first preview | **JEP 532 — fifth preview** | Chỉ compile `--enable-preview --release 27` trên JDK 27, test exhaustiveness/dominance/numeric conversion theo luật mới. |
| **Structured Concurrency** | JEP 480 — third preview | **JEP 533 — seventh preview** | `StructuredTaskScope` và policy/join/cancellation có thể thay đổi, cần tra Javadoc đúng version. |
| **Vector API** | JEP 469 — eighth incubator | **JEP 537 — twelfth incubator** | Thêm `jdk.incubator.vector`, benchmark và fallback khi CPU/JDK khác. |

### 10.1. Primitive patterns: nguyên tắc an toàn hơn sao chép cú pháp

Mục tiêu là mở rộng pattern matching ra primitive types và các trường hợp `switch`, kiểm tra những kiểu chuyển đổi **exact/safe**. Vì đã trải qua năm bản preview, **các quy tắc dominance, conversion và type checking đã tiếp tục được điều chỉnh**.

Thử nghiệm theo **JDK 27**:

```bash
javac --enable-preview --release 27 PrimitivePatterns27Demo.java
java --enable-preview PrimitivePatterns27Demo
```

Tệp `PrimitivePatterns27Demo.java` ở đây là **tên giả định** cho thử nghiệm theo [hướng dẫn JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html). Không có chương trình mẫu trong bài vì **không nên dạy cú pháp preview cũ bằng cách giả vờ nó là API final hiện nay**.

### 10.2. Structured Concurrency vẫn đang phát triển

Structured Concurrency giúp nhóm những tác vụ đồng thời liên quan theo **một lifetime rõ ràng**, thuận lợi cho cancellation và error propagation. Tuy nhiên, **Java 27 vẫn preview (JEP 533)**. Một số ví dụ JDK 23 dùng kiểu API/constructors/policies cũ **không còn là hướng dẫn nên sao chép**.

Với ứng dụng cần ổn định:

- Trước tiên dùng **virtual threads final từ JDK 21** với `Executors.newVirtualThreadPerTaskExecutor()` khi phù hợp.
- Nếu thử Structured Concurrency, đặt mã trong module giới hạn, theo đúng **JDK 27 `java.util.concurrent.StructuredTaskScope` API** và chạy preview build/test rõ ràng.
- Không dựa vào tác vụ preview để tạo public API library cho nhiều bản Java, trừ khi có chính sách hỗ trợ cụ thể.
- Luôn kiểm tra **join**, deadline, cancellation, failure propagation, interruption và resource closure.

### 10.3. Vector API: incubator không phải preview

Trên **JDK 27**:

```bash
# Ví dụ giả định tệp VectorExperiment.java nhập jdk.incubator.vector.*
javac --add-modules jdk.incubator.vector VectorExperiment.java
java --add-modules jdk.incubator.vector VectorExperiment
```

Ở đây `VectorExperiment.java` là tệp **chưa được tạo trong bài**, chỉ minh họa **cách bật module incubator**. Không có yêu cầu `--enable-preview` riêng chỉ để dùng `jdk.incubator.vector`. Khả năng tăng tốc phụ thuộc **CPU instruction set, backend JIT, dữ liệu và compiler/runtime**, nên cần so với scalar baseline trên đúng phần cứng.

**Không suy rằng Java 27 có Vector API final** vì số thứ tự incubator đã đến 12; đây vẫn là module thử nghiệm.

## 11. JEP 474 — Generational ZGC: ổn định, nhưng cần hiểu đúng “default”

**JDK 23 JEP 474** làm **generational mode trở thành default của ZGC**, đồng thời deprecate chế độ **non-generational ZGC**. **JDK 24 JEP 490 đã loại bỏ non-generational mode**.

Điều này **không** có nghĩa “JDK 23 đổi garbage collector mặc định của mọi chương trình thành ZGC”. JVM vẫn chọn GC mặc định theo môi trường/JDK chính sách; generational là **chế độ chạy khi bạn đã chọn ZGC**.

### 11.1. Ví dụ cấu hình hiện hành

```bash
# Chỉ ví dụ lựa chọn ZGC để thử nghiệm latency.
java -XX:+UseZGC -Xmx2g -Xlog:gc* -jar app.jar
```

Trên JDK 24–27, `ZGC` chạy ở chế độ **generational**, không còn ý nghĩa chọn lại non-generational mode. **Đừng đưa `-XX:+ZGenerational` hay `-XX:-ZGenerational` từ tài liệu JDK cũ vào khuyến nghị JDK 27**, vì `ZGenerational` đã bị xóa theo JEP 490.

### 11.2. Cách ra quyết định chọn collector

Không lựa chọn ZGC chỉ vì JEP 474 nghe có vẻ “mới hơn G1”. Cần đo:

- **p95/p99 latency và GC pause distribution** dưới tải đại diện.
- **Allocation rate, live-set, heap headroom, RSS và GC CPU time**.
- **Request throughput và CPU quota/cgroup limits**.
- Startup/warmup, memory pressure, OS và kiến trúc.
- Khả năng vận hành, metrics/logs và performance của các collector khác trên **JDK đích**.

Trong một hệ thống throughput-oriented, G1 có thể phù hợp hơn; trong hệ thống cần latency thấp, ZGC có thể có lợi. **Kết quả benchmark và SLA mới quyết định**.

## 12. JEP 471 — Deprecation của `sun.misc.Unsafe`: một tín hiệu di trú, không phải API mới

JDK 23 đánh dấu nhiều **memory-access methods** của **`sun.misc.Unsafe`** là **deprecated for removal** theo JEP 471. Các thao tác này có API thay thế được hỗ trợ:

| Nhu cầu mã cũ | Cách tiếp cận hiện hành |
| --- | --- |
| Đọc/ghi field theo memory offset | `VarHandle` hoặc truy cập field Java bình thường. |
| CAS/volatile/acquire-release | `VarHandle.compareAndSet`, `AtomicInteger`, `AtomicReference`. |
| Bộ đệm/arrays | Java arrays, `ByteBuffer`, `VarHandle` cho array elements. |
| Off-heap allocation/read/write | FFM `MemorySegment` + `Arena`. |
| Gọi hàm native | JNI khi bắt buộc hoặc FFM Linker/SymbolLookup theo chính sách native access hiện hành. |

**JDK 24 JEP 498** bắt đầu **cảnh báo lúc chạy** khi các memory-access methods đã deprecate được gọi. Các mode hiện hành là:

```bash
--sun-misc-unsafe-memory-access=allow
--sun-misc-unsafe-memory-access=warn
--sun-misc-unsafe-memory-access=debug
--sun-misc-unsafe-memory-access=deny
```

- **`warn`**: mặc định JDK 24–27; tối đa một warning trong toàn JVM.
- **`debug`**: warning + stack trace cho **mỗi lần gọi**, thích hợp chẩn đoán staging giới hạn.
- **`deny`**: ném `UnsupportedOperationException` tại memory-access method chưa bị loại bỏ, giúp test sẵn sàng.
- **`allow`**: tiếp tục chạy không warning; **không phải giải pháp bảo trì dài hạn**.

Điều này **khác** `--illegal-native-access` của JNI/FFM, vốn chặn theo module bằng `IllegalCallerException`. **Không thay hai cờ cho nhau**.

### 12.1. Tìm dependency còn dùng Unsafe

```bash
jdeps --jdk-internals --recursive app.jar

# Khai báo dependencies phù hợp với runtime app khi cần.
jdeps --jdk-internals --recursive --class-path 'lib/*' app.jar
```

`jdeps` là **static analysis**: có thể không thấy reflection/dynamic code. Phối hợp với integration tests và `--sun-misc-unsafe-memory-access=debug/deny` trên workload đại diện để xác định call site. Đừng viết một demo Java mới sử dụng `Unsafe` như API nên học; thay vào đó chọn `VarHandle`/FFM.

## 13. Những thứ không nằm trong 12 JEP và các giả định lịch sử cần bỏ

### 13.1. String Templates **không được đưa vào Java 23**

**String Templates** từng là preview ở **JDK 21 (JEP 430)** và **JDK 22 (JEP 459)**. Đề xuất được dự định tái preview cho JDK 23 nhưng **đã withdrawn**. Oracle JDK 23 release notes nêu rõ nó **không có trong Java 23**.

Vì vậy:

- Không dùng cú pháp `STR."..."`/templates của các bản preview cũ như cú pháp Java 23–27 đang được hỗ trợ.
- Không đưa template expressions cũ vào khóa học production Java hiện hành.
- Với code cần định dạng chuỗi, sử dụng `String.format`, text blocks, `MessageFormat` hoặc API chuẩn phù hợp ngữ cảnh.
- **Escape tham số SQL/HTML bằng API chuyên trách** (prepared statements, template engine có escaping), không coi string interpolation tự tạo là bảo vệ injection.

### 13.2. Không quy nhầm các tính năng Java 21/22 vào Java 23

| Công nghệ | Mốc final đúng | Phân biệt với Java 23 |
| --- | --- | --- |
| **Virtual Threads** | **JDK 21, JEP 444** | `Structured Concurrency`/`ScopedValue` preview ở 23 xây dựng trên nền tảng này, nhưng virtual threads đã final trước đó. |
| **Record Patterns** | **JDK 21, JEP 440** | Primitive patterns trong JEP 455 là phần mở rộng vẫn preview, không phải record patterns mới xuất hiện ở 23. |
| **Pattern Matching for switch** | **JDK 21, JEP 441** | Java 23 preview mở rộng hỗ trợ primitive patterns/conversions. |
| **Unnamed Variables and Patterns** | **JDK 22, JEP 456** | Đã final trước JDK 23, không cần `--enable-preview`. |
| **Foreign Function & Memory API** | **JDK 22, JEP 454** | Là API chuẩn thay thế off-heap Unsafe, không phải preview mới của JDK 23. |
| **KEM API** | **JDK 21, JEP 452** | JDK 24 mới bổ sung implementation ML-KEM theo JEP 496; không quy JEP 496 cho 23. |

**Phân biệt “có trên JDK 23” với “mới được giới thiệu ở JDK 23”** là kỹ năng cốt lõi khi xây release notes hoặc tài liệu nâng cấp.

## 14. Cách kiểm tra trạng thái tính năng trước khi áp dụng

### 14.1. Nguồn ưu tiên và câu hỏi cần trả lời

| Nguồn chính thức | Dùng để xác minh |
| --- | --- |
| **Oracle JDK 23 Release Notes** | 12 JEP, tên, mức preview/incubator/final **ở thời điểm JDK 23**. |
| **JEP page** | Mục tiêu, release target, lịch sử chỉnh sửa và phân loại. |
| **Oracle JDK 27 Release Notes** | Preview/incubator mới nhất đến 29/11/2026, removals và runtime changes. |
| **Java Language Changes by Release** | Trạng thái và khác biệt cú pháp ngôn ngữ qua release. |
| **Javadoc 24/25/27** | Package, method signatures, `Since`, `PREVIEW`, `Deprecated`. |
| **Migration Guide** | Features/flags removed, behavior changes, security provider, GC. |
| **`java --version` / `javac --version`** | Version runtime/compile thực sự, tránh lệch `JAVA_HOME`/PATH. |
| **`jdeps` / `jdeprscan`** | Dependencies vào JDK internals, deprecated Java SE APIs. |

**Không dùng bài viết năm 2024 nói “preview JDK 23” làm lời khuyên cuối cho Java 27.** Mở tài liệu **bản đang chạy** và chỉ dùng tài liệu cũ để giải thích nguồn gốc.

### 14.2. Kiểm tra toolchain và module

```bash
java --version
javac --version
javadoc --version

# Chỉ mang tính kiểm tra module có trong runtime.
java --list-modules

# Đọc help/khả năng compiler thực tế.
javac --help
```

`java --list-modules` cho biết **modules có trong runtime image**, nhưng không phải xác nhận **một tính năng preview đã final**. Điều này phải xác định qua release documentation và compiler.

### 14.3. Bảng cờ compile/runtime theo trạng thái

| Tình huống | Lệnh và ý nghĩa |
| --- | --- |
| **Markdown Javadoc final từ 23** | `javac --release 23 MarkdownDoc23.java`; `javadoc -d api-docs MarkdownDoc23.java`. |
| **Gatherers / ClassFile final từ 24** | `javac --release 24 Gatherers24Demo.java`; **không preview**. |
| **ScopedValue + cú pháp ngôn ngữ final từ 25** | `javac --release 25 ScopedContext25Demo.java`; **không preview**. |
| **Preview JDK 27** | `javac --enable-preview --release 27 Feature27.java` và `java --enable-preview Feature27`; **đúng JDK 27**. |
| **Vector incubator JDK 27** | `javac --add-modules jdk.incubator.vector VectorExperiment.java` và cùng cờ khi chạy. |
| **Mã preview của JDK 23** | Chỉ nghiên cứu/khả dụng theo **JDK 23 + `--enable-preview --release 23`**, không dùng như cách build mới. |
| **ZGC hiện hành** | `java -XX:+UseZGC ...`, không đặt `ZGenerational` cũ. |

**Quan trọng:** `--release N` vừa giới hạn **class-file version** vừa giới hạn **API khả dụng** đối với release `N`. Một JAR muốn chạy **JDK 21+** không được gọi trực tiếp `Stream.gather` hoặc `ScopedValue` trong baseline `--release 21`. Không giải quyết được bằng cách compile `-source 21 -target 21` nhưng vẫn dùng APIs mới.

## 15. Ma trận quyết định theo minimum supported JDK

| Mức hỗ trợ thấp nhất của sản phẩm | Có thể dùng trực tiếp | Cần tránh/kiểm soát |
| --- | --- | --- |
| **JDK 21 LTS** | Virtual Threads, record patterns, pattern switch, KEM API, Java APIs chuẩn đến 21. | Markdown Javadoc cần tool ≥23; không gọi `Gatherers`/`ClassFile`/`ScopedValue` trực tiếp trong baseline 21. |
| **JDK 23** (chỉ nếu có runtime/vendor policy riêng) | Markdown Javadoc; các API final trước 23. | Hầu hết tính năng mới 23 còn preview/incubator, không nên đặt 23 làm nền production dài hạn mới. |
| **JDK 24** | **Class-File API, Gatherers, Markdown Javadoc**, generational ZGC. | `ScopedValue`, module imports, flexible constructors vẫn preview ở 24; không dùng cờ non-generational ZGC. |
| **JDK 25 LTS** | Toàn bộ final của 24; **ScopedValue, module imports, compact source, flexible constructors**. | Primitive patterns, Structured Concurrency, Vector chưa final; phải tách khỏi API public ổn định. |
| **JDK 27** | Các tính năng đã final từ 23–25 còn được hỗ trợ; thêm các thay đổi runtime hiện hành. | Primitive patterns **fifth preview**, Structured **seventh preview**, Vector **twelfth incubator**. |

**Khuyến nghị kiến trúc:** Chọn **minimum supported JDK** theo vòng đời sản phẩm và vendor support, không chọn vì một snippet đẹp. Với ứng dụng dùng API mới nhưng vẫn phải chạy JDK 21, cân nhắc adapter/module versioned **chỉ khi thực sự cần**; tránh giấu version incompatibility bằng reflection thiếu test.

### 15.1. Vai trò LTS

**Java 23 không phải LTS**. **JDK 25 là bản LTS** theo lộ trình hiện hành, trong khi JDK 27 là bản phát hành tính năng mới nhất ở mốc bài. Chọn JDK 25 LTS cho một nền sản phẩm dài hạn khi support lifecycle phù hợp; chọn JDK 27 để kiểm thử sớm những thay đổi/preview, hoặc production nếu vendor/support/process cho phép. **Không coi “LTS” là bảo đảm tự động rằng mọi dependency đã tương thích.**

## 16. Lộ trình học và nâng cấp từ Java 23 sang Java hiện hành

### 16.1. Lộ trình học theo lợi ích thực tế

1. **Bắt đầu với Javadoc Markdown**: thử `///` và sinh tài liệu từ code bằng JDK 25/27. Đây là tính năng final từ 23, rủi ro áp dụng thấp.
2. **Học Class-File API** nếu viết tooling/bytecode: dùng `java.lang.classfile` final từ 24, chạy ví dụ parse/validate `.class`.
3. **Học Stream Gatherers** để mở rộng Stream pipelines: batch/sliding/scan, kiểm thử state và parallel semantics.
4. **Học Scoped Values** khi có ngữ cảnh read-only/request trên virtual threads: dùng JDK 25+ final, không dựa vào preview 23.
5. **Học ngôn ngữ final JDK 25**: `import module`, compact source `IO`, constructor pre-super.
6. **Quan sát và tối ưu GC**: generational ZGC hiện hành, benchmark với G1/collector khác trên workload thật.
7. **Rà soát internal APIs**: tìm `sun.misc.Unsafe`, thay bằng VarHandle/FFM, chạy warnings/deny tests.
8. **Nghiên cứu preview/incubator riêng**: primitive patterns, Structured Concurrency, Vector API đúng JDK 27; không bắt production phụ thuộc.
9. **Đưa kết quả vào CI**: compile target release, unit/integration/security tests và baseline latency/throughput.
10. **Cập nhật theo mỗi JDK release**: review JEP final/removals, đừng chép flags của năm 2024 vào runtime năm 2026.

### 16.2. Quy trình migration cho một dự án

```mermaid
flowchart TD
    A["Kiểm kê JDK cũ, code, dependencies"] --> B["Chọn min JDK / JDK đích"]
    B --> C["Lập bảng JEP 23 → trạng thái JDK 27"]
    C --> D{"Tính năng final?"}
    D -->|"Có, min JDK phù hợp"| E["Áp dụng API chuẩn / test"]
    D -->|"Preview/incubator"| F["Tách thử nghiệm, không khóa public contract"]
    D -->|"Deprecated/removed"| G["Thay API hoặc kiến trúc"]
    E --> H["Build --release + test matrix"]
    F --> H
    G --> H
    H --> I["Benchmarks + security review"]
    I --> J["Canary + rollback + docs cập nhật"]
```

**Không chạy `--enable-preview` toàn bộ project “cho chắc”**: điều đó khiến thư viện khó bảo trì và tăng nguy cơ trộn binary preview. Cờ chỉ nên xuất hiện nếu module/test cụ thể thật sự dùng tính năng đang preview và đội ngũ biết giới hạn tương thích.

## 17. Kiểm thử và khả năng vận hành khi chọn tính năng Java 23 “còn áp dụng”

| Chủ đề | Kiểm thử tối thiểu | Không được suy từ một test |
| --- | --- | --- |
| **Javadoc Markdown** | Chạy `javadoc -Xdoclint:all`, kiểm tra HTML links/tags và doc examples. | Mã compile thành công không bảo đảm tài liệu không có lỗi. |
| **Class-File API** | Parse real classfiles từ nhiều bản, malformed input, class attributes. | Parse một `.class` không chứng minh transform an toàn mọi bytecode. |
| **Gatherers** | Order, partial window, cancellation, stateful operations, parallel vs sequential. | Pipeline đẹp không đồng nghĩa nhanh hơn hoặc không tốn RAM. |
| **Scoped Values** | Binding scope, restoration khi exception, nested bindings, virtual threads. | Kết quả đúng một thread không chứng minh propagation/security đúng mọi task. |
| **Module import / compact files** | Compile trên minimum JDK thực, ambiguity, source launcher. | JDK 25 feature không có trên JDK 21. |
| **Constructor bodies** | Chặn null/invalid before super, inheritance invariants, side effects. | Có statement trước `super` không cho phép dùng `this` tự do. |
| **Generational ZGC** | p99 latency, allocation, live-set, heap/RSS, GC logs so baseline. | ZGC được dùng không có nghĩa CPU/memory tốt nhất. |
| **Unsafe migration** | `jdeps`, runtime `debug/deny`, concurrency, off-heap lifetime. | Hết warning khi `allow` không chứng minh đã bỏ Unsafe. |
| **Primitive patterns preview** | Compile/run theo JDK 27, numeric conversions/overlaps. | Pass JDK 23 preview không bảo đảm JDK 27. |
| **Structured preview** | Failure/cancellation/join/deadline/interruption, task leakage. | Code snippet trên blog cũ không phải final API. |
| **Vector incubator** | Correctness scalar/vector, CPU features và benchmark đa kiến trúc. | Intrinsics trên laptop không bảo đảm tốc độ trong container khác. |

### 17.1. Phân biệt unit, integration và JVM-level checks

- **Unit**: xác minh semantics của gatherers/context/constructor và điều kiện lỗi.
- **Integration**: chạy trên minimum JDK, container/OS, framework/dependencies đúng thực tế.
- **Tooling**: `javadoc`, `jdeps`, `jdeprscan` và JDK release docs.
- **Runtime**: GC logs, JFR, memory/CPU, API/CLI flags, test Java modules in runtime image.
- **Security**: dependency inventory, internal-API migration, reflection/JNI/FFM controls, cập nhật vendor.
- **Performance**: ít nhất một warmup và workload đại diện, không dựa một lần đo.

**Tình trạng final không có nghĩa code mới là nhanh hoặc an toàn hơn trong mọi trường hợp.**

## 18. Những hiểu nhầm dễ mắc về Java 23

| Nhận định sai | Phân biệt đúng |
| --- | --- |
| “Java 23 đã đưa Class-File API và Gatherers vào final.” | **Chưa**: đều **second preview ở 23**, **final từ JDK 24**. |
| “Java 23 có 12 JEP tức là 12 API Java SE mới.” | Sai: gồm preview, incubator, tooling, GC policy và deprecation. |
| “Java 27 vẫn phải bật preview để dùng `ScopedValue`.” | Sai: `ScopedValue` **final từ JDK 25**. |
| “Module import/flexible constructor cần preview trên JDK 25.” | Sai: **JEP 511/513 final** trong JDK 25. |
| “`java.io.IO` của demo preview 23 là API nên dùng ngày nay.” | Sai: JDK 25 final dùng **`java.lang.IO`** và gọi `IO.println` tường minh. |
| “Primitive patterns đã final khi sang JDK 27.” | Sai: **JEP 532, fifth preview**. |
| “StructuredTaskScope final ở JDK 25 vì ScopedValue final.” | Sai: structured concurrency **vẫn seventh preview ở JDK 27**. |
| “Vector API 12 lần incubator thì chắc chắn đã final.” | Sai: **JEP 537 (12th Incubator)** trên JDK 27. |
| “JEP 474 biến ZGC thành GC mặc định cho mọi app.” | Sai: chỉ **generational là default khi dùng ZGC**. |
| “Cờ `-XX:-ZGenerational` giúp chạy ZGC kiểu cũ trên JDK 27.” | Sai: non-generational mode và `ZGenerational` đã **bị xóa ở JDK 24**. |
| “Deprecated `sun.misc.Unsafe` memory access nghĩa là nó bị xóa ngay JDK 23.” | Sai: deprecated for removal từ 23; runtime warnings từ 24, cần lên kế hoạch thay. |
| “String Templates là feature mới JDK 23.” | Sai: preview từ 21/22 **đã withdrawn**, **không có trong JDK 23**. |
| “`--enable-preview --release 23` trên JDK 27 giữ syntax preview cũ.” | Sai: preview là **release-specific**. |
| “`--add-modules jdk.incubator.vector` tương đương `--enable-preview`.” | Sai: incubator module và preview là hai cơ chế khác nhau. |
| “Compile với `--release 21` vẫn dùng API 24 nếu compiler là JDK 27.” | Sai: `--release` ràng buộc API theo target. |
| “JDK 27 có mặt nghĩa mọi provider hỗ trợ đủ JDK-specific flags.” | Sai: còn phụ thuộc vendor, OS, JVM và runtime image. |
| “Java 23 non-LTS phải dùng production để học đúng JEP 467.” | Sai: Markdown Javadoc được hỗ trợ bởi các JDK hiện hành ≥23. |
| “Final = không bao giờ có changes hoặc bug fixes.” | Sai: tính năng có contract, vẫn có cập nhật tương thích, performance và security. |

## 19. Bài tập áp dụng theo phiên bản

1. Mở [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), ghi đủ **12 JEP**, nhóm mỗi JEP theo final/preview/incubator/deprecation/runtime.
2. Giải thích vì sao **Markdown Javadoc JEP 467** là lựa chọn dùng production ngay, còn **Vector JEP 469** cần test riêng.
3. Chạy `MarkdownDoc23.java` trên JDK ≥23, sinh HTML Javadoc và sửa một link/tag bị sai; quan sát `-Xdoclint:all`.
4. Chạy `ClassFileReader24.java` và `Gatherers24Demo.java` trên JDK ≥24; thử `javac --release 23` để chứng minh chúng chưa phải Java 23 final APIs.
5. Chạy `ScopedContext25Demo.java`, quan sát binding khi còn trong `run` và `isBound()==false` sau scope.
6. Chạy `ModuleImport25Demo.java` với `import module java.base;`; giải thích khác nhau giữa module import và JPMS `requires`.
7. Chạy `Hello25.java` bằng source launcher, giải thích `java.lang.IO` và lý do không dùng `java.io.IO` preview cũ.
8. Chạy `Constructor25Demo.java`; sửa thành một phép kiểm tra null/blank trước `super` rồi thử truy cập `this` trái phép để hiểu giới hạn.
9. So sánh **JEP 455 / 488 / 507 / 530 / 532**; nêu vì sao các thay đổi dominance/exactness khiến một snippet preview có thể cần sửa giữa các bản.
10. Kiểm tra **JEP 480 / 533**, liệt kê tiêu chí cancellation, error propagation, deadline và resource lifecycle trước khi chọn thử Structured Concurrency.
11. Chạy `java --list-modules` trên JDK27 để xác nhận có `jdk.incubator.vector` trong runtime image; giải thích vì sao module có mặt không có nghĩa đã final.
12. Benchmark một workload đại diện với **ZGC** và collector mặc định; ghi p95/p99, CPU, heap headroom. Vì sao không thêm `-XX:-ZGenerational`?
13. Chạy `jdeps --jdk-internals` với một dependency JAR thử nghiệm; phác thảo migration `Unsafe` sang `VarHandle`/FFM.
14. Trả lời tại sao **String Templates** không nên xuất hiện trong bài demo Java 23 production.
15. Viết bảng **min JDK=21, 24, 25, 27** cho từng tính năng ở mục 3 và xác định `--release` tương ứng.
16. Tạo checklist code review gồm các câu hỏi: API final? JDK đích? preview/incubator? fallback? security/performance tests? vendor support?
17. Giải thích vì sao `Thread.ofVirtual()` vốn **final từ JDK 21** không nên được tính thành “feature mới Java 23” dù Scoped Values/Structured Concurrency ở 23 thường dùng cùng virtual threads.

### Checklist kiểm kê trước khi nâng JDK

- [ ] Đã biết **Java 23 phát hành 17/09/2024**, không phải LTS; ngày đối chiếu hiện hành là 29/11/2026.
- [ ] Đã xác minh đủ **12 JEP** và trạng thái JDK 23/24/25/27 cho từng JEP.
- [ ] Chỉ khuyến nghị **`///` Markdown Javadoc** với tool `javadoc` ≥23.
- [ ] Dùng **Gatherers/Class-File API final** từ JDK 24, không thêm preview flags.
- [ ] Dùng **Scoped Values, module imports, compact source, flexible constructors final** từ JDK 25.
- [ ] Không dạy **primitive patterns/Structured Concurrency/Vector** như API final JDK 27.
- [ ] Không dùng **String Templates withdrawn** hoặc `java.io.IO` preview cũ như chuẩn hiện hành.
- [ ] Không sử dụng `ZGenerational` flag đã removed; đo GC theo JVM thật.
- [ ] Có kế hoạch thay **Unsafe memory-access methods** đã deprecated.
- [ ] Có `javac --release` và **minimum supported JDK** rõ ràng.
- [ ] Có CI trên đúng JDK/vendor/container/OS/CPU được hỗ trợ.
- [ ] Có security tests/benchmarks khi tính năng tác động runtime, native memory hoặc concurrency.
- [ ] Có quy trình đọc **Javadoc/release notes của bản chạy thực tế**, không chỉ bài blog cũ.

## 20. Nguồn chính thức và tổng kết

### 20.1. Nguồn về Java 23

- [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): 12 JEP, mốc **17/09/2024**, preview/incubator, ZGC/Javadoc/Unsafe, String Templates withdrawn.
- [Oracle JDK 23 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html): ảnh hưởng code hiện hành.
- [Oracle Java 23 Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): primitive patterns, module import, implicit classes, constructor bodies.
- [Oracle JDK 23 Javadoc Doc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): Markdown `///`, `doc-files`, Javadoc tags.
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): tính năng final từ 23.
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): thay đổi ZGC đã áp dụng trong 23.
- [JEP 471 — Deprecate `sun.misc.Unsafe` Memory Access](https://openjdk.org/jeps/471): lịch sử deprecation và API thay thế.
- [JEP 455](https://openjdk.org/jeps/455), [JEP 466](https://openjdk.org/jeps/466), [JEP 469](https://openjdk.org/jeps/469), [JEP 473](https://openjdk.org/jeps/473), [JEP 476](https://openjdk.org/jeps/476), [JEP 477](https://openjdk.org/jeps/477), [JEP 480](https://openjdk.org/jeps/480), [JEP 481](https://openjdk.org/jeps/481), [JEP 482](https://openjdk.org/jeps/482): xuất phát điểm các preview/incubator Java 23.

### 20.2. Nguồn về trạng thái đã/đang phát triển đến Java 27

- [Oracle JDK 24 Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): **Class-File API/Gatherers final**, ZGC remove non-generational, warnings Unsafe.
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484), [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): final JDK 24.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490), [Oracle ZGC JDK 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): `ZGenerational` removed.
- [JEP 498 — Warn on `sun.misc.Unsafe` Memory Access](https://openjdk.org/jeps/498), [Oracle `java` Launcher JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): modes `warn/debug/deny/allow`.
- [Oracle JDK 25 Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html): final module imports/compact source/flexible constructors.
- [Oracle JDK 25 `ScopedValue` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): stable scoped value binding.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511), [JEP 512 — Compact Source Files](https://openjdk.org/jeps/512), [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): final JDK 25.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **JEP 532 fifth preview**, **JEP 533 seventh preview**, **JEP 537 twelfth incubator**.
- [Oracle JDK 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): thay đổi primitive patterns 2024–2026.
- [Oracle JDK 27 Java SE & JDK API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/): dùng khi triển khai trên JDK hiện hành.

### 20.3. Ghi nhớ

**Ghi nhớ:** Tính năng **mới được thảo luận ở Java 23** không nhất thiết là **tính năng đã chuẩn hóa của Java 23**. Đến **29/11/2026**, **JEP 467 Markdown Javadoc** đã final từ 23; **Class-File API và Gatherers** đã final từ **JDK 24**; **Scoped Values, module imports, compact source files, flexible constructor bodies** đã final từ **JDK 25**. Ngược lại, **primitive patterns (JEP 532)** và **Structured Concurrency (JEP 533)** vẫn **preview** trên **JDK 27**, còn **Vector API (JEP 537)** vẫn **incubator**. **Generational ZGC** vẫn phù hợp khi chọn ZGC nhưng non-generational mode đã removed từ 24; memory access của **`sun.misc.Unsafe`** cần migrate; **String Templates** của các bản preview cũ đã withdrawn. Khi áp dụng, **chọn JDK còn được hỗ trợ, kiểm tra trạng thái trong Javadoc/JEP bản đích, biên dịch bằng `--release` đúng minimum JDK và chạy test đúng runtime thực tế** — không sao chép các cờ hoặc API preview năm 2024 sang năm 2026.
