# Phân biệt tính năng chính thức, preview và incubator trong Java 23 — áp dụng đúng trên JDK hiện hành

> **Chương:** Định hướng Java 23  
> **Module:** `JAVA_VERSION_JAVA23` — khảo sát các hướng cải tiến xuất hiện quanh Java 23 vẫn có giá trị với Java hiện đại, nhất là **Markdown Javadoc, công cụ, thư viện và tiến hóa ngôn ngữ**; phân biệt tính năng đã ổn định với preview/incubator đang thay đổi để dùng đúng phiên bản.  
> **Đối chiếu ngày:** 29/11/2026. **Java 23** phát hành ngày **17/09/2024** và hiện là một bản feature release lịch sử, **không phải bản LTS nên không nên chọn làm đích mới mặc định**. Ví dụ production trong bài ưu tiên các API **đã chuẩn hóa ở JDK 23, 24 hoặc 25**; preview và incubator chỉ được trình bày với cờ, điều kiện, giới hạn và trạng thái cập nhật tới **JDK 27 (GA 15/09/2026)**. Thông tin dự kiến cho **JDK 28 (chưa GA tại thời điểm này)** được gắn nhãn rõ, không xem như API chính thức đã phát hành.

## 1. Mục tiêu: hiểu trạng thái tính năng trước khi viết code

Đọc thông báo “JDK 23 có 12 JEP” dễ dẫn đến một hiểu lầm: mọi JEP đều đồng nghĩa **một khả năng Java SE mới đã ổn định**. Trên thực tế, JDK 23 có **8 tính năng preview, 1 incubator và 3 thay đổi thuộc công cụ/runtime/chính sách**. Những mục này có vòng đời, cách biên dịch và mức cam kết tương thích khác nhau.

Sau bài học, người đọc phải làm được năm việc:

1. Phân biệt **standard/final/permanent** với **preview**, **incubating API**, **deprecation/removal** và **runtime default changes**.
2. Xác định đúng **JEP và phiên bản**: JDK 23 là nơi xuất hiện hay re-preview một ý tưởng; JDK 24/25/27 mới quyết định API có còn giống vậy hay không.
3. Dùng đúng `javac`/`java` options: production API không cần flag; preview dùng `--enable-preview` cùng release **khớp JDK**; incubator dùng `--add-modules jdk.incubator.vector`.
4. Đánh giá rủi ro **source/API/binary compatibility**, nhất là class file preview gắn chặt với đúng phiên bản Java.
5. Đưa ra quyết định thực tế: **cái gì nên áp dụng ngay** trên JDK được hỗ trợ, cái gì chỉ nên thử trong nghiên cứu và cái gì **không nên triển khai mới** vì đã bị rút hoặc sắp bị loại.

Ví dụ điển hình:

- **Markdown Documentation Comments** của [JEP 467](https://openjdk.org/jeps/467) là khả năng của công cụ **ổn định từ JDK 23** — không cần `--enable-preview`.
- **Stream Gatherers** tại JDK 23 là **Second Preview** ([JEP 473](https://openjdk.org/jeps/473)), nhưng **đã final từ JDK 24** ([JEP 485](https://openjdk.org/jeps/485)) — nên dùng API **bản chuẩn** khi viết ứng dụng mới.
- **Vector API** vẫn là **incubator lần thứ 12 ở JDK 27** ([JEP 537](https://openjdk.org/jeps/537)), không phải API Java SE ổn định và không bật bằng `--enable-preview`.
- **Primitive Types in Patterns** vẫn có trong JDK 27 dưới dạng preview lần thứ năm, nhưng **OpenJDK đã công bố ngày 11/11/2026 rằng sẽ rút tính năng này khỏi JDK 28**. Đây là ví dụ điển hình cho lý do **không đặt cược production code vào preview**.

## 2. Bốn nhãn cần phân biệt, không xếp theo “mới/cũ”

| Loại | Cam kết | Cách bật | Hành động khuyến nghị |
|---|---|---|---|
| **Chính thức / standard / final / permanent** | Đã là API hoặc ngôn ngữ chuẩn, có yêu cầu tương thích trong Java SE kể từ bản final; không miễn trừ khác biệt hành vi triển khai. | Dùng trực tiếp trên **JDK tối thiểu** có tính năng. | Dùng cho production khi runtime/vendor support phù hợp. |
| **Preview (language/VM/API)** | Thiết kế/đặc tả/triển khai đã đủ hoàn chỉnh để nhận phản hồi, nhưng **chưa cam kết tồn tại hoặc giữ nguyên** ở release kế tiếp. | `javac --enable-preview --release N ...` và `java --enable-preview ...`, đều dùng **JDK N**. | Thử trong module riêng; có test và kế hoạch thay thế, không đưa vào thư viện public bắt buộc tương thích đa JDK. |
| **Incubator API/module** | API thử nghiệm được đóng gói thành **module incubating** của JDK, không phải phần ổn định của Java SE; có thể đổi/hủy. | `javac --add-modules jdk.incubator.vector ...` và `java --add-modules jdk.incubator.vector ...`. | Thử có benchmark, giữ scalar fallback và lock JDK/toolchain. |
| **Thay đổi runtime/công cụ hoặc stewardship** | Không nhất thiết đưa API mới. Có thể là chính sách GC, deprecation, thay đổi tool hoặc loại bỏ kỹ thuật nợ. | Theo bản JDK/config/tool; có thể **không có** cờ bật mới nào. | Đọc release notes, kiểm tra defaults và migration risks. |

**Hai nhãn khác nhưng thường đi kèm:**

- **Deprecated / deprecated for removal**: API cũ vẫn có ở phiên bản đang nói tới nhưng bị cảnh báo và có lộ trình loại bỏ; **không phải preview**. Ví dụ `sun.misc.Unsafe` memory-access methods ([JEP 471](https://openjdk.org/jeps/471)).
- **Withdrawn/removed preview**: một tính năng từng được preview nhưng đã **không còn tiếp tục** ở bản sau; dù thêm `--enable-preview` cũng không thể dùng cú pháp đã bị rút trong release đó.

### 2.1. Sơ đồ lựa chọn

```mermaid
flowchart TD
  A["Muốn dùng một khả năng Java được giới thiệu ở JDK 23"] --> B{"Đã final trong JDK đích?"}
  B -->|"Có"| C["Dùng API/cú pháp chuẩn + unit/integration tests"]
  B -->|"Không"| D{"Là preview?"}
  D -->|"Có"| E["--enable-preview theo đúng JDK; chỉ thử nghiệm và có fallback"]
  D -->|"Không"| F{"Là incubator?"}
  F -->|"Có"| G["--add-modules incubator; benchmark + compatibility plan"]
  F -->|"Không"| H["Đọc JEP: policy/runtime/deprecation/withdrawal"]
  E --> I["Kiểm tra tình trạng release tiếp theo"]
  G --> I
  H --> I
  I --> J{"Có bị rút/không còn phù hợp?"}
  J -->|"Có"| K["Không triển khai mới; chuyển sang stable alternative"]
  J -->|"Không"| L["Đánh giá đúng phạm vi và JDK lifecycle"]
```

**JEP “Closed / Delivered” không đồng nghĩa tính năng đã final.** Một JEP preview hoặc incubator có thể **được giao thành công** cho JDK 23, rồi tiếp tục preview/incubation ở JDK 24, 25, 26, 27. Muốn biết cam kết Java SE, hãy đọc **tên JEP, trạng thái preview/incubator trong release notes và API docs của phiên bản đích**.

## 3. Toàn cảnh chính xác 12 JEP của JDK 23

Oracle xác nhận JDK 23 phát hành **12 JEP, gồm 8 preview và 1 incubator**. Bảng bên dưới tách trạng thái **khi ra JDK 23** với **khả năng thực sự nên dùng vào tháng 11/2026**.

| JEP JDK 23 | Thay đổi | Trạng thái **tại JDK 23** | Trạng thái/hướng sử dụng trên JDK hiện hành |
|---|---|---|---|
| **[455](https://openjdk.org/jeps/455)** | Primitive Types in Patterns, `instanceof`, `switch` | **Preview lần 1** | **JDK 27: preview lần 5** ([JEP 532](https://openjdk.org/jeps/532)); **11/11/2026 có thông báo rút khỏi JDK 28** — **không bắt đầu code mới dựa trên nó**. |
| **[466](https://openjdk.org/jeps/466)** | Class-File API | **Second Preview** | **Final từ JDK 24** ([JEP 484](https://openjdk.org/jeps/484)); dùng `java.lang.classfile` chuẩn khi cần phân tích/tạo/biến đổi bytecode. |
| **[467](https://openjdk.org/jeps/467)** | Markdown Documentation Comments | **Chính thức (tooling)** | **Ổn định từ JDK 23**. Viết `///` Javadoc Markdown, không cần preview flag. |
| **[469](https://openjdk.org/jeps/469)** | Vector API | **Eighth Incubator** | **JDK 27: Twelfth Incubator** ([JEP 537](https://openjdk.org/jeps/537)). Tiếp tục thử trong `jdk.incubator.vector`, chưa phải Java SE standard. |
| **[471](https://openjdk.org/jeps/471)** | Deprecate memory-access methods của `sun.misc.Unsafe` | **Stewardship / deprecated for removal** | **JDK 24/JEP 498** thêm runtime warnings; dùng API chuẩn `VarHandle` hoặc FFM từ JDK 22, không viết code mới dựa Unsafe. |
| **[473](https://openjdk.org/jeps/473)** | Stream Gatherers | **Second Preview** | **Final từ JDK 24** ([JEP 485](https://openjdk.org/jeps/485)); dùng `Stream.gather`, `Gatherers` không cần preview flag. |
| **[474](https://openjdk.org/jeps/474)** | ZGC: Generational Mode by Default | **Thay đổi runtime đã triển khai** | ZGC generational là hướng hiện hành; **JDK 24/JEP 490** xóa non-generational ZGC. **JDK 27/JEP 523** đổi G1 thành GC mặc định ở mọi môi trường; chọn ZGC khi có dữ liệu phù hợp. |
| **[476](https://openjdk.org/jeps/476)** | Module Import Declarations | **Preview lần 1** | **Final từ JDK 25** ([JEP 511](https://openjdk.org/jeps/511)); `import module java.base;` là cú pháp chuẩn trên 25+. |
| **[477](https://openjdk.org/jeps/477)** | Implicitly Declared Classes and Instance Main Methods | **Third Preview** | **Final từ JDK 25** với tên **Compact Source Files and Instance Main Methods** ([JEP 512](https://openjdk.org/jeps/512)); chi tiết cách dùng `IO` đã thay đổi so với các preview cũ. |
| **[480](https://openjdk.org/jeps/480)** | Structured Concurrency | **Third Preview** | **JDK 27: Seventh Preview** ([JEP 533](https://openjdk.org/jeps/533)); **JEP 543 đã tích hợp để final trong JDK 28 đang phát triển**, chưa phải API final của bản GA 27. |
| **[481](https://openjdk.org/jeps/481)** | Scoped Values | **Third Preview** | **Final từ JDK 25** ([JEP 506](https://openjdk.org/jeps/506)); dùng binding bất biến theo dynamic scope với API chuẩn. |
| **[482](https://openjdk.org/jeps/482)** | Flexible Constructor Bodies | **Second Preview** | **Final từ JDK 25** ([JEP 513](https://openjdk.org/jeps/513)); cho phép prologue an toàn trước `super(...)`/`this(...)`. |

### 3.1. Phân loại theo nhóm tại thời điểm JDK 23

<escape>**Preview (8):** 455, 466, 473, 476, 477, 480, 481, 482.</escape>

<escape>**Incubator (1):** 469.</escape>

<escape>**Không phải preview/incubator (3):** 467 (Markdown Javadoc), 474 (ZGC runtime policy) và 471 (deprecation stewardship).</escape>

Không nên gọi **JEP 471** là “tính năng mới có thể bật” hoặc **JEP 474** là API Java cần import. Đồng thời không nên tính **String Templates** là một trong 12 JEP JDK 23: dự thảo re-preview [JEP 465](https://openjdk.org/jeps/465) đã **bị rút**, nên JDK 23 **không có String Templates preview**. Đây là ví dụ lịch sử về việc **preview không bảo đảm sẽ thành final**.

## 4. Timeline tiến hóa tới JDK 27 và quyết định công nghệ

```text
JDK 23 (09/2024): 8 preview + 1 incubator
   |
   +--> JDK 24 (03/2025)
   |      Class-File API FINAL (JEP 484)
   |      Stream Gatherers FINAL (JEP 485)
   |      ZGC only generational (JEP 490)
   |      Primitive patterns vẫn preview
   |
   +--> JDK 25 (09/2025, LTS)
   |      Scoped Values FINAL (JEP 506)
   |      Module Import Declarations FINAL (JEP 511)
   |      Compact Source Files / Instance Main FINAL (JEP 512)
   |      Flexible Constructor Bodies FINAL (JEP 513)
   |      Structured Concurrency vẫn preview
   |
   +--> JDK 26 (03/2026): Vector API vẫn incubator
   |
   +--> JDK 27 (09/2026, GA)
          Primitive Patterns FIFTH PREVIEW (JEP 532)
          Structured Concurrency SEVENTH PREVIEW (JEP 533)
          Vector API TWELFTH INCUBATOR (JEP 537)
          |
          +--> 11/11/2026: Primitive Patterns được thông báo
                sẽ rút khỏi JDK 28 (chưa GA).
          +--> JDK 28 đang phát triển: JEP 543 đã integrated
                cho Structured Concurrency final, chưa
                được tính là GA Java SE tại 29/11/2026.
```

**Hai mốc quan trọng nhưng dễ lẫn:**

- **Delivered JEP JDK 23** không nói tính năng còn nguyên trên JDK 27, vì có thể **đã final**, **đổi chữ ký API** hoặc **chuẩn bị bị rút**.
- **JDK 28 EA/integrated** không phải **bản Java SE 28 GA**. Các cập nhật tương lai cần đọc lại JEP release status khi 28 thực sự phát hành.

### 4.1. Quy tắc ưu tiên học và triển khai

| Mục tiêu | Ưu tiên trong 2026 | Vì sao |
|---|---|---|
| Viết API docs thân thiện bằng Markdown | **Dùng JEP 467** (JDK 23+). | Không phụ thuộc preview. |
| Phân tích/tạo class file cho instrumentation/build tools | **Class-File API final** (JDK 24+). | Không dựa vào API preview JDK 23 có thể khác. |
| Batch/window/scan trong Stream | **Stream Gatherers final** (JDK 24+). | API ổn định, giúp loại stream workarounds. |
| Context bất biến xuyên qua virtual threads | **Scoped Values final** (JDK 25+). | Thay thế thích hợp cho một số trường hợp ThreadLocal có scope rõ. |
| Import module, constructor prologue, source files gọn | **Cú pháp final JDK 25+**. | Không cần `--enable-preview` khi dùng bản chuẩn. |
| Structured Concurrency | **Thử preview JDK 27 theo JEP 533** hoặc dùng structured task patterns với ExecutorService hiện có khi production chưa chấp nhận preview; theo dõi final JDK 28. | API ở JDK 23/25/26 đã qua nhiều lần thay đổi. |
| SIMD/vectorized compute | **Thử Vector incubator JDK 27**, benchmark CPU thật, giữ scalar fallback. | Chưa có cam kết API Java SE, có thể đổi trong JDK sau. |
| Primitive patterns JDK 23–27 | **Không viết code mới dựa trên preview này.** | Đã có thông báo sẽ xóa khỏi JDK 28. |
| Mở rộng native memory bằng `Unsafe` | **Không dùng**; chọn `VarHandle` và FFM. | Unsupported/deprecated for removal, có warning runtime. |

## 5. Ví dụ chính thức JDK 23: Markdown Javadoc không cần preview

[JEP 467](https://openjdk.org/jeps/467) là ví dụ lý tưởng cho **tính năng mới đã chính thức ngay khi JDK 23 phát hành**. Nó mở rộng công cụ **`javadoc`**, không thêm cú pháp biểu thức Java hay biến thành runtime preview API.

File `Greeting.java`:

```java
import java.util.Objects;

/// Một công cụ tạo lời chào đơn giản.
///
/// - Đầu vào là tên **không null**.
/// - Đầu ra có tiền tố `Hello, `.
public final class Greeting {
    private Greeting() {}

    /// Tạo lời chào với tên đã được kiểm tra.
    ///
    /// @param name tên không null
    /// @return chuỗi lời chào
    public static String hello(String name) {
        return "Hello, " + Objects.requireNonNull(name);
    }
}
```

**Cú pháp hiện hành:** Ba dấu gạch chéo **`///`** ở đầu các dòng kề nhau tạo *Markdown documentation comment*. Có thể dùng CommonMark, Javadoc tags như `@param`, `@return`, `{@link String}`; không phải mọi cú pháp GitHub Flavored Markdown đều được chuẩn doclet bảo đảm.

Biên dịch và tạo trang HTML:

```bash
# JDK 23+ có JEP 467. Không truyền --enable-preview.
javac Greeting.java
javadoc -d docs Greeting.java
```

**Cách đọc:** nếu `javadoc` xuất được docs và phần danh sách/đậm được render đúng, đã dùng công cụ Markdown Javadoc. `javac` bản thân không “biến Markdown thành mã”; nó chỉ biên dịch Java. **Không cần** `--enable-preview` cho khả năng này trên bất kỳ bản JDK 23–27 nào.

### 5.1. Kiểm tra review tài liệu

1. **Source compile PASS**: các `///` comments không thay đổi hành vi runtime.
2. **Javadoc render PASS**: dấu nhấn, danh sách và Javadoc tags có kết quả đúng.
3. **Links API**: `{@link java.util.Map}` liên kết tới symbol; không viết URL thủ công dễ lỗi khi renaming.
4. **HTML safety**: với HTML nhúng trong Markdown, không đưa nội dung bên ngoài không tin cậy vào doclet thiếu kiểm soát.
5. **IDE/build tool**: dùng Javadoc toolchain JDK 23+ thay vì công cụ JDK cũ không hiểu `///`.

Một ứng dụng **đang chạy trên JDK cũ** nhưng team muốn dùng Javadoc mới có thể build docs với toolchain mới và chọn `javac --release` cho bytecode target phù hợp. Cần xác minh **source language compatibility**; không suy ra `///` làm tăng class-file version nếu code khác không đổi.

## 6. API preview JDK 23 đã final JDK 24: Stream Gatherers và Class-File API

### 6.1. Stream Gatherers

Ở JDK 23, [JEP 473](https://openjdk.org/jeps/473) là **second preview**, do vậy code mẫu JDK 23 lúc đó cần preview flags. **Từ JDK 24/JEP 485**, `Stream.gather(...)` và `Gatherers` đã **final**. Bài hướng tới hiện tại nên dùng **cú pháp chuẩn JDK 24+**.

File `WindowedOrders.java`:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class WindowedOrders {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream
                .of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();
        System.out.println(batches);
    }
}
```

```bash
# JDK 24 trở lên, KHÔNG cần --enable-preview.
javac --release 24 WindowedOrders.java
java WindowedOrders
```

Kết quả:

```text
[[1, 2, 3], [4, 5, 6], [7, 8]]
```

**Giới hạn cần biết:** Last window có thể nhỏ hơn kích thước yêu cầu, các window list là **unmodifiable**, và gatherer có trạng thái/short-circuit/concurrency semantics riêng. Không coi stream gatherer nào cũng song song vô hạn hoặc sẽ tự xử lý backpressure. Khi dùng `Gatherers.mapConcurrent(...)` cần hiểu virtual threads, thứ tự kết quả và side effects. Đọc API docs của **bản chuẩn** thay cho một blog dùng preview JDK 23.

### 6.2. Class-File API

Ở JDK 23, [JEP 466](https://openjdk.org/jeps/466) là **second preview** của API phân tích/tạo/biến đổi class files. **JDK 24/JEP 484** đưa `java.lang.classfile` thành API chuẩn, là hướng phù hợp nếu đang xây bytecode tooling cho JDK hiện hành.

File `ClassFileVersionInspector.java`:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public final class ClassFileVersionInspector {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileVersionInspector <file.class>");
        }
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class major: " + model.majorVersion());
        System.out.println("Class minor: " + model.minorVersion());
        System.out.println("Methods: " + model.methods().size());
    }
}
```

```bash
# Biên dịch API chuẩn trên JDK24+.
javac --release 24 ClassFileVersionInspector.java
javac --release 24 WindowedOrders.java
java ClassFileVersionInspector WindowedOrders.class
```

**Kỳ vọng:** class file compile target Java 24 thường mang **major 68, minor 0**. Nếu dùng class có preview features được javac ghi dấu, **minor 65535** mang ý nghĩa đặc biệt (xem phần 9). `ClassFile.of().parse(Path)` có thể ném lỗi với class malformed hoặc version cao hơn runtime; không đọc class files từ nguồn không tin cậy mà không giới hạn kích thước/tài nguyên.

**Điểm áp dụng:** không cần preview flags cho code `java.lang.classfile` **bản JDK 24+**, nhưng không khẳng định cùng code này biên dịch trên JDK 23 khi không bật preview. API có thể đã thay đổi giữa bản preview và final, nên migrate source/tests trước khi đóng gói tooling.

## 7. Bốn tính năng preview Java 23 đã trở thành chuẩn ở JDK 25

JDK 25 là ví dụ về một bản phát hành **nhiều preview đã hoàn tất vòng thử nghiệm**. Đối với bài học về trạng thái tính năng, điều quan trọng là: *từ JDK 25 chúng đã là tính năng chính thức, không còn cần `--enable-preview`* — nhưng code dựa trên **hình thức preview JDK 23** có thể phải đổi.

### 7.1. Module Import Declarations — final từ JDK 25, JEP 511

Trong JDK 23, [JEP 476](https://openjdk.org/jeps/476) cho phép thử cú pháp `import module ...;`, nhưng đó là preview. Từ [JDK 25/JEP 511](https://openjdk.org/jeps/511), cú pháp này đã final.

File `ModuleImportDemo.java`:

```java
import module java.base;

public final class ModuleImportDemo {
    public static void main(String[] args) {
        Map<String, Integer> counts = Map.of("ok", 2, "error", 1);
        System.out.println(counts);
    }
}
```

```bash
# JDK25+ — import module đã final.
javac --release 25 ModuleImportDemo.java
java ModuleImportDemo
```

**Phân biệt:** `import module java.base;` là **cú pháp import tên kiểu vào phạm vi source**, **không thay thế** `requires java.base;` trong `module-info.java` của JPMS và không tự cấp quyền `--add-opens`, `--enable-native-access`. Cú pháp này có thể làm xuất hiện các xung đột tên kiểu: không coi nó luôn tốt hơn explicit imports trong mọi thư viện lớn.

### 7.2. Compact Source Files and Instance Main Methods — final từ JDK 25, JEP 512

Tính năng [JEP 477](https://openjdk.org/jeps/477) từng được gọi **Implicitly Declared Classes and Instance Main Methods (Third Preview)** ở JDK 23. Từ [JDK 25/JEP 512](https://openjdk.org/jeps/512), dạng final gọi là **Compact Source Files and Instance Main Methods**. Điểm thay đổi đáng chú ý: class `IO` nay thuộc **`java.lang`**, và các static methods của nó **không còn được import ngầm định** vào compact source file như preview cũ.

File `HelloCompact.java`:

```java
void main() {
    IO.println("Hello from Java 25+!");
}
```

```bash
# Có thể chạy source trực tiếp bằng JDK25+.
java HelloCompact.java
```

**Không dùng lại tài liệu preview JDK 23** yêu cầu gọi trần `println(...)` hoặc kỳ vọng vị trí `java.io.IO` và khẳng định đó là cách viết hiện hành. Khi app lớn cần maintainability, packages/modules, dependencies và testing, dạng compact là **một lựa chọn** hữu ích cho chương trình nhỏ/giảng dạy, không phải yêu cầu thay mọi class bằng dạng compact.

### 7.3. Scoped Values — final từ JDK 25, JEP 506

JDK 23/JEP 481 là **Third Preview**. Từ [JDK 25/JEP 506](https://openjdk.org/jeps/506), `ScopedValue` là API chuẩn: cho phép gắn **context bất biến** với một dynamic scope, hữu ích trong một số cấu trúc virtual threads và request handling.

File `ScopedContextDemo.java`:

```java
public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void handle() {
        System.out.println("Request ID = " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42").run(
                ScopedContextDemo::handle);
    }
}
```

```bash
javac --release 25 ScopedContextDemo.java
java ScopedContextDemo
```

Output:

```text
Request ID = req-42
```

**Scope và quyền truy cập:** bên ngoài binding, gọi `get()` không tự cho ra default value; dùng `isBound()` hoặc cơ chế fallback thích hợp. Đừng xem `ScopedValue` là bộ nhớ chia sẻ có thể thay đổi để thay thế mọi mục đích của `ThreadLocal`; cách truyền context qua threads/concurrency cần bảo đảm scope inheritance và lifetime phù hợp.

### 7.4. Flexible Constructor Bodies — final từ JDK 25, JEP 513

JDK 23/JEP 482 là **Second Preview**. Từ [JDK 25/JEP 513](https://openjdk.org/jeps/513), một constructor có thể thực hiện **các statement an toàn** trước `super(...)` hoặc `this(...)`, với quy tắc **không truy cập instance đang khởi tạo trong early construction context**.

File `ConstructorValidation.java`:

```java
class Base {
    Base(int size) {
        System.out.println("Created base size=" + size);
    }
}

public final class ConstructorValidation extends Base {
    ConstructorValidation(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be > 0");
        }
        super(size);
    }

    public static void main(String[] args) {
        new ConstructorValidation(3);
    }
}
```

```bash
javac --release 25 ConstructorValidation.java
java ConstructorValidation
```

**Điều kiện an toàn:** Các statement trước `super(...)` trong ví dụ chỉ kiểm tra **tham số**, không dùng `this` hoặc gọi instance method. Điều này không cho phép tùy ý thực thi mọi logic trên đối tượng chưa khởi tạo; JLS đặt giới hạn rõ về early construction context. Đừng copy hướng dẫn preview JDK 22–24 nếu code/syntax khác bản final.

## 8. Preview thực sự còn ở JDK 27: Structured Concurrency và vòng đời phát triển

[JEP 480](https://openjdk.org/jeps/480) là **Third Preview** của Structured Concurrency trong JDK 23. Tính năng này trải qua nhiều vòng:

| JDK | JEP | Trạng thái |
|---|---|---|
| 23 | [480](https://openjdk.org/jeps/480) | Third Preview |
| 24 | [499](https://openjdk.org/jeps/499) | Fourth Preview |
| 25 | [505](https://openjdk.org/jeps/505) | Fifth Preview |
| 26 | [525](https://openjdk.org/jeps/525) | Sixth Preview |
| 27 | [533](https://openjdk.org/jeps/533) | **Seventh Preview**; version GA hiện hành. |
| 28 (đang phát triển) | [543](https://openjdk.org/jeps/543) | Đã **integrated** cho **final API**; **chưa có GA JDK 28** tại 29/11/2026. |

**Một ví dụ API của JDK 27** cho phép thấy preview được bật như thế nào. Không dùng API JDK 23 như `StructuredTaskScope.ShutdownOnFailure` trong code hiện tại: API đã được thiết kế lại ở các preview sau.

File `StructuredPreview27.java`:

```java
import java.util.concurrent.StructuredTaskScope;

public final class StructuredPreview27 {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.<String>open()) {
            var first = scope.fork(() -> "hello");
            var second = scope.fork(() -> "world");
            scope.join();  // default: mọi subtask phải thành công
            System.out.println(first.get() + " " + second.get());
        }
    }
}
```

```bash
# Chỉ JDK 27; compiler/runtime cùng release.
javac --enable-preview --release 27 \
  -Xlint:preview StructuredPreview27.java
java --enable-preview StructuredPreview27
```

**Kỳ vọng:** `hello world`; chương trình dùng API preview của **JDK 27**, cần flags ở cả hai bước. Trong code thật, khi task fail, `join()` có thể báo `ExecutionException`; cancellation/interruptibility, timeout và structured lifetime phải được kiểm thử. Đoạn code này là **demo preview cô lập**, không phải lệnh biên dịch trên JDK 23 hoặc một bảo đảm API sẽ giữ nguyên trong mọi bản sau.

**Định hướng sản phẩm:** nếu tổ chức không cho phép preview, có thể dùng **`ExecutorService`/virtual threads chuẩn** và quản lý cancellation/timeout rõ ràng, rồi đánh giá API final của JDK 28 **khi bản GA thực sự phát hành và vendor hỗ trợ**. Với JDK 27, đừng gọi Structured Concurrency là API standard dù JEP 543 đã được tích hợp trên nhánh phát triển 28.

### 8.1. Không hiểu sai từ “seventh preview”

Số vòng preview **không bảo đảm** rằng tính năng sẽ final kỳ tiếp theo. Việc đã preview nhiều lần cho thấy thiết kế tiếp tục được đánh giá; mỗi release có thể thay chữ ký, exception model hoặc execution semantics. Ví dụ JDK 27 có generic exception type parameter `StructuredTaskScope<T,R,R_X>`, khác JDK 26. **Luôn biên dịch và test theo API JDK đích** chứ không thay mỗi option `--release`.

## 9. Preview được kích hoạt và gắn phiên bản như thế nào?

### 9.1. Lệnh cho JDK 23 và JDK 27 là hai quy trình khác nhau

```bash
# MẪU CÚ PHÁP LỊCH SỬ để thử preview JDK 23:
# phải chạy với chính JDK23, không khuyên triển khai mới:
javac --enable-preview --release 23 -Xlint:preview Example23.java
java --enable-preview Example23

# MẪU HIỆN HÀNH cho source dùng preview JDK27:
javac --enable-preview --release 27 -Xlint:preview Example27.java
java --enable-preview Example27
```

**Không thực thi hai lệnh đầu bằng file giả định `Example23.java` chưa có**; đó là **mẫu tùy chọn**, trong khi `StructuredPreview27.java` ở phần 8 là ví dụ **có source đầy đủ**. Cần cài đúng JDK tương ứng.

- `javac --enable-preview --release N` phải chạy bằng compiler **JDK N**; không dùng compiler JDK 27 để yêu cầu `--release 23 --enable-preview` với semantics preview JDK 23.
- `java --enable-preview` dùng JVM **JDK N** để tải class được compile phụ thuộc preview của N.
- `-Xlint:preview` giúp thấy nơi source tham chiếu preview APIs/constructs; có thể dùng `-Werror` trên production module để chặn warning nhưng cần cấu hình build cẩn thận.
- `--enable-preview` **không cho phép chọn một preview feature riêng** trong release; nó bật toàn bộ preview features được release đó cung cấp.
- Khi tính năng đã **final** từ JDK 24 hoặc 25, **không truyền preview flag không cần thiết** cho code chỉ dùng API chuẩn.

### 9.2. Class-file major/minor: điều quyết định runtime compatibility

Khi một class **phụ thuộc preview features** của Java N, Java Virtual Machine Specification quy định:

- **Major version** tương ứng với Java N.
- **Minor version = 65535** là dấu hiệu class file phụ thuộc preview của **đúng N**.
- JVM release khác **không được** load class preview của N, **kể cả có `--enable-preview`** ở phiên bản khác.

| Java | Class major | Class thông thường | Class phụ thuộc preview |
|---|---:|---|---|
| 23 | **67** | `67.0` | `67.65535` |
| 24 | **68** | `68.0` | `68.65535` |
| 25 | **69** | `69.0` | `69.65535` |
| 26 | **70** | `70.0` | `70.65535` |
| 27 | **71** | `71.0` | `71.65535` |

Thực hành với mã `StructuredPreview27.java`:

```bash
javac --enable-preview --release 27 StructuredPreview27.java
javap -v StructuredPreview27.class | grep -E 'major version|minor version'
```

Với class phụ thuộc preview JDK 27, mong đợi **major 71 / minor 65535**. Tuy nhiên **không phải mọi source được compile kèm `--enable-preview` đều nhất thiết mang minor 65535**: JVM/class-file spec và quyết định của compiler dựa trên việc class có *phụ thuộc* preview hay không.

**Tại sao rủi ro?** Một thư viện phát hành `.class` phụ thuộc preview Java 23 **không thể** được coi là Java 27-ready chỉ bằng cách thêm `--enable-preview` khi khởi động JVM 27. Cần **port source sang API/cú pháp hiện hành, compile và test lại**; nếu tính năng bị rút thì **phải thay thiết kế**.

### 9.3. Cảnh báo thực tiễn từ bản rút Primitive Patterns

[JEP 455](https://openjdk.org/jeps/455) được preview tại JDK 23 và trải qua JDK 24/25/26/27, nhưng bài đăng [Inside.java ngày 11/11/2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) thông báo nhóm thiết kế **ngừng phát triển** và **sẽ bỏ tính năng này khỏi JDK 28**. Thông điệp gốc trên mailing list [amber-spec-experts](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) giải thích hướng khác là **Constant Patterns** đang được phát triển; **không thể coi Constant Patterns là tính năng chuẩn của JDK 27**.

**Phân biệt hiện tại và tương lai:**

- **Hiện tại (JDK 27 GA):** [JEP 532](https://openjdk.org/jeps/532) vẫn liệt kê Primitive Types in Patterns (Fifth Preview).
- **Quyết định đã công bố:** rút bản preview này khỏi **JDK 28** đang phát triển.
- **Khuyến nghị:** không dùng mới; với code preview hiện có, đổi sang **range checks, explicit conversions, traditional `switch`/reference pattern matching ổn định**, rồi thử bản build/JDK target tiếp theo.

Ví dụ code **ổn định trên Java 17+** thay vì dựa vào primitive pattern preview:

```java
public final class SafeByteRange {
    static boolean fitsByte(int value) {
        return value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE;
    }

    static byte checkedCast(int value) {
        if (!fitsByte(value)) {
            throw new IllegalArgumentException("Out of byte range: " + value);
        }
        return (byte) value;
    }

    public static void main(String[] args) {
        System.out.println(checkedCast(42));
    }
}
```

```bash
# Không cần --enable-preview hay Vector incubator.
javac --release 17 SafeByteRange.java
java SafeByteRange
```

**Nguyên tắc:** lựa chọn ổn định ở đây không khôi phục toàn bộ ergonomics primitive patterns, nhưng **bảo toàn semantics conversion an toàn** và không đặt production module vào tính năng sắp bị rút.

## 10. Incubator: Vector API không phải preview và không bật bằng cùng flag

JDK 23 mang [JEP 469](https://openjdk.org/jeps/469) **Vector API (Eighth Incubator)**. Đến JDK 27, [JEP 537](https://openjdk.org/jeps/537) vẫn là **Twelfth Incubator**, module **`jdk.incubator.vector`**.

**Một incubating module:**

- **Chưa phải Java SE standard API**. Tên package/module và các API có thể thay đổi ở phiên bản kế tiếp.
- Có thể **không được resolve tự động** trong ứng dụng classpath/module-path; muốn thử phải thêm module khi biên dịch và chạy.
- **Không** dùng `--enable-preview` để bật Vector API; dùng `--add-modules jdk.incubator.vector` trong lệnh phù hợp.
- Thường in **warning về incubating module** ngay cả khi program hoạt động; cảnh báo này không giống warning preview.
- SIMD performance phụ thuộc CPU ISA, JIT, vector species, kích thước dữ liệu và overhead. **Không bảo đảm mọi phép toán vector đều nhanh hơn scalar**.

### 10.1. Code vector hóa đơn giản, có scalar tail

File `VectorSum27.java`:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorOperators;
import jdk.incubator.vector.VectorSpecies;

public final class VectorSum27 {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    static int sum(int[] values) {
        int sum = 0;
        int i = 0;
        int bound = SPECIES.loopBound(values.length);

        for (; i < bound; i += SPECIES.length()) {
            IntVector v = IntVector.fromArray(SPECIES, values, i);
            sum += v.reduceLanes(VectorOperators.ADD);
        }
        for (; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    public static void main(String[] args) {
        int[] values = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        System.out.println(sum(values));
    }
}
```

Lệnh **trên JDK 27 có incubator module**:

```bash
javac --add-modules jdk.incubator.vector VectorSum27.java
java --add-modules jdk.incubator.vector VectorSum27
```

Output:

```text
45
```

**Điều phải kiểm tra:** với mảng rỗng, nhỏ hơn vector species hoặc kích thước không chia hết species, vòng scalar tail phải cho kết quả đúng. Demo dùng cộng `int`, semantics overflow vẫn giống phép cộng `int` thông thường; với floating-point reductions, order/rounding có thể khiến kết quả khác khi vector hóa. **Benchmark trên CPU đích và so scalar path** trước khi đưa vào workload đòi throughput cao.

### 10.2. Một named module có dependency incubating

Với JPMS, muốn dùng incubator từ named module, `module-info.java` cần:

```java
module com.example.simd {
    requires jdk.incubator.vector;
}
```

Khi build theo cấu trúc module project, phải đảm bảo toolchain nhận module `jdk.incubator.vector` (thường `--add-modules jdk.incubator.vector` khi cần) và có integration tests trên **đúng JDK vendor/build**. File `module-info.java` ở đây chỉ minh họa cách khai báo dependency, **không đủ để tự chạy riêng** vì thiếu package/classes ứng dụng; ví dụ có thể biên dịch độc lập nằm ở phần 10.1.

Nếu phát hành thư viện dùng Vector API, đừng áp đặt incubating module như dependency bắt buộc lên mọi consumer cần Java SE ổn định/đa JDK. Cân nhắc **module tùy chọn / runtime feature detection / scalar fallback** và hiệu năng đã được kiểm chứng.

### 10.3. So sánh nhanh ba chế độ CLI

```bash
# STANDARD (JDK24+): Stream Gatherers / Class-File API
javac --release 24 WindowedOrders.java
java WindowedOrders

# PREVIEW (JDK27): Structured Concurrency JEP533
javac --release 27 --enable-preview StructuredPreview27.java
java --enable-preview StructuredPreview27

# INCUBATOR (JDK27): Vector API JEP537
javac --add-modules jdk.incubator.vector VectorSum27.java
java --add-modules jdk.incubator.vector VectorSum27
```

**Không tráo hai bộ flag:** thêm `--enable-preview` không giải quyết module incubator thiếu; thêm `--add-modules jdk.incubator.vector` không làm một preview API Java 27 được phép sử dụng. Nếu một ứng dụng dùng **cả hai**, phải cấu hình cả hai và kiểm thử đầy đủ trên đúng JDK.

## 11. JEP về runtime và stewardship: không nhầm với API

### 11.1. JEP 474 — ZGC generational default khi dùng ZGC

**JDK 23/JEP 474** biến **generational mode** thành hành vi mặc định **khi chọn ZGC**, không có nghĩa ZGC trở thành GC mặc định **cho mọi ứng dụng Java 23**. Từ **JDK 24/JEP 490**, non-generational ZGC mode đã bị loại bỏ; không áp dụng tài liệu cũ hướng dẫn chuyển lại chế độ không phân thế hệ. **JDK 27/JEP 523** còn đưa **G1 thành GC mặc định trên tất cả môi trường**.

| Phát biểu | Đúng hay sai? | Giải thích |
|---|---|---|
| “JDK 23 có ZGC generational mặc định **nếu bật ZGC**.” | Đúng. | JEP 474 là về ZGC mode, không phải thay default collector toàn JVM. |
| “JDK 27 mọi ứng dụng sẽ mặc định dùng ZGC.” | Sai. | JEP 523: **G1** được chọn mặc định cho tất cả môi trường. |
| “Từ JDK 24 có thể bật lại non-generational ZGC bằng flag.” | Sai. | JEP 490 đã loại bỏ mode đó. |
| “ZGC không còn trong Java 27.” | Sai. | ZGC vẫn là lựa chọn tùy workload/cấu hình JVM. |

Ví dụ **chẩn đoán collector thực**, không cần preview/incubator:

```bash
# JDK27: xem GC được chọn khi không ép cờ.
java -Xlog:gc=info -version

# Chọn ZGC có chủ đích để thử trên JVM hỗ trợ.
java -XX:+UseZGC -Xlog:gc=info -version

# Với app thật, dùng GC logs/JFR và workload tương đương.
java -XX:+UseZGC -Xlog:gc*:file=gc.log:uptime,level,tags -jar app.jar
```

Không xem lệnh `java -version` là **benchmark GC**; nó chỉ kiểm tra VM option/collector selection. Trên production, chọn G1/ZGC dựa trên **heap, pauses, throughput, CPU, allocation và SLO**, không dựa vào nhãn “mới hơn” của JEP.

### 11.2. JEP 471 — Deprecation của `sun.misc.Unsafe` memory access

**JEP 471** là một thay đổi **stewardship**: deprecate for removal các phương thức truy cập bộ nhớ không được hỗ trợ của `sun.misc.Unsafe` trong JDK 23. Từ **JDK 24/JEP 498**, runtime có cảnh báo khi các methods này được dùng; **JDK 27** vẫn cung cấp chế độ `warn/debug/deny/allow`, mặc định warning. Không nói “JDK 27 đã xóa toàn bộ class Unsafe” khi điều đó chưa xảy ra.

| Nhu cầu từng dùng Unsafe | Hướng chuẩn còn áp dụng |
|---|---|
| Atomic field updates, CAS | `VarHandle` ([JEP 193](https://openjdk.org/jeps/193)) hoặc `java.util.concurrent.atomic`. |
| Quản lý vùng nhớ native off-heap | FFM `Arena`, `MemorySegment`, `ValueLayout` ([JEP 454](https://openjdk.org/jeps/454), chuẩn từ JDK 22). |
| Thao tác field/array theo offset thô | Dùng Java APIs, `VarHandle`, collections được hỗ trợ. |
| Third-party library dùng Unsafe | Nâng dependency có hỗ trợ JDK hiện hành, giữ integration/performance regression tests. |

Để **khảo sát tương thích ứng dụng** (chỉ trên staging/CI khi được phép):

```bash
# Xác định class/JAR tham chiếu JDK internal APIs.
jdeps --jdk-internals --class-path "lib/*" app.jar

# Thử policy nghiêm ngặt hơn cho memory-access methods deprecated:
java --sun-misc-unsafe-memory-access=deny -jar app.jar
```

**Không tự ý dùng `allow` để che warning dài hạn.** `deny` có thể làm một số luồng ném `UnsupportedOperationException`; muốn kiểm tra toàn diện phải chạy **các flows liên quan**, không chỉ ứng dụng startup. Chú ý `jdeps` là static analysis, không phát hiện mọi call site qua reflection/generated bytecode.

### 11.3. Một ví dụ stable thay Unsafe với VarHandle

File `AtomicCounter.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class AtomicCounter {
    private volatile int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup()
                    .findVarHandle(AtomicCounter.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    int incrementAndGet() {
        return ((int) VALUE.getAndAdd(this, 1)) + 1;
    }

    public static void main(String[] args) {
        var counter = new AtomicCounter();
        System.out.println(counter.incrementAndGet());
        System.out.println(counter.incrementAndGet());
    }
}
```

```bash
# VarHandle là API chuẩn từ JDK9; demo compile trên JDK17+.
javac --release 17 AtomicCounter.java
java AtomicCounter
```

Kết quả:

```text
1
2
```

Không thay `getAndAdd` atomic bằng cặp `get()`/`set()` không atomic khi migration; phải kiểm chứng **visibility, happens-before, contention, thread safety** theo mục đích cũ.

## 12. Các mức độ tương thích phải kiểm tra riêng

Một tính năng được gọi là “final” không có nghĩa **mọi** artifact hoặc deployment dùng nó đều chạy trên **mọi** Java.

| Mức | Câu hỏi | Ví dụ |
|---|---|---|
| **Language syntax** | Compiler có hiểu keyword/construct không? | `import module ...` final JDK25: JDK23 phải bật preview, JDK24/25 semantics có thể khác. |
| **Java SE API availability** | Class/method được giới thiệu ở JDK nào? | `Stream.gather` chỉ có từ bản final JDK24; `ScopedValue` final từ JDK25. |
| **Class-file version** | JVM có hỗ trợ major version của class? | Java 23 class major **67**, Java 27 major **71**. |
| **Preview marker** | Minor version có 65535 và JVM có đúng Java N + preview flags không? | `67.65535` **không** tải trên JVM27. |
| **Module graph** | Incubator/named modules có được resolve? | `jdk.incubator.vector` cần module ở compile/runtime. |
| **Source/binary compatibility** | API có đổi package/type/method khi final? | JDK23 implicit classes → JDK25 compact files/`IO` khác. |
| **Runtime/tool behavior** | Chính sách GC, native, TLS, JIT, Javadoc có đổi? | JDK23 ZGC generational default, JDK27 G1 default; Javadoc `///` đã stable. |
| **Vendor support** | CPU/OS/vòng đời security updates có hợp lệ? | JDK23 feature release không phải lựa chọn support dài hạn mặc định. |

### 12.1. Lỗi không phải preview

| Triệu chứng | Nguyên nhân thường gặp | Cách phân biệt |
|---|---|---|
| `UnsupportedClassVersionError` | Runtime quá cũ cho class major version. | `javap -v`, `java --version`, `javac --release` target. |
| `Preview features are not enabled` hoặc class preview minor mismatch | Chưa bật preview đúng JDK hoặc class phụ thuộc preview khác release. | `--enable-preview` cả compiler/runtime, kiểm major/minor, **recompile** trên JDK đích. |
| `package jdk.incubator.vector is not visible` | Incubating module chưa được add/resolve. | `--add-modules jdk.incubator.vector`, module graph. |
| Warning `using incubating module(s)` | Có incubator module (đúng trạng thái). | Không phải compile failure; đánh giá policy hỗ trợ. |
| Không tìm được `java.lang.classfile` trên JDK23 không bật preview | API lúc đó preview, chưa final. | Sử dụng JDK24+ final Class-File API. |
| `cannot find symbol: IO` trong code preview cũ khi nâng JDK | Source import/namespace khác sau khi final. | Dùng `java.lang.IO` và `IO.println(...)` theo JDK25+. |
| `SecurityException`/native access warnings | JVM security policy đổi, **không** có quan hệ trực tiếp preview. | Đọc JDK migration/release notes và flags riêng. |

### 12.2. Cách đọc tài liệu Oracle/OpenJDK để tránh hiểu nhầm

Một bài blog năm 2024 có thể ghi “available in JDK23” nhưng không nói rõ **preview**. Quy trình kiểm:

1. Tìm **JEP number** và **tên tính năng** trong [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html).
2. Đọc tên JEP: `(Preview)`, `(Second Preview)`, `(Eighth Incubator)`, `Deprecated for Removal` hoặc không có nhãn.
3. Đọc **release notes và API docs cho JDK mục tiêu** (ví dụ Java SE 27), không mặc nhiên sử dụng docs Java23.
4. Với tính năng preview, kiểm tra **JEP vòng tiếp theo** và thông báo **withdrawal/finalization** mới nhất; đặc biệt Primitive Patterns tại 11/2026.
5. Kiểm tra package/module, annotations hoặc nhãn **PREVIEW** trên API docs; nếu **incubator**, kiểm module và `--add-modules`.
6. Đối chiếu **minimum JDK, compiler flags, runtime flags, class file version** và plugin build tool.
7. Chạy **automated tests trên bản JDK đích** và lưu lại kết quả; không đoán từ version string của IDE.

## 13. CI/CD: tách stable build khỏi preview/incubator experiments

Một tổ chức có thể muốn học các hướng phát triển của Java mà **không khiến application production phụ thuộc preview**. Nên tách module và build matrix:

```mermaid
flowchart TD
  A["Source repository"] --> B["Stable module (Java SE API final)"]
  A --> C["Preview experiments (đúng JDK N)"]
  A --> D["Incubator/vector experiments"]
  B --> E["CI: --release 25, no preview/incubator flags"]
  C --> F["CI: --release 27 --enable-preview"]
  D --> G["CI: --add-modules jdk.incubator.vector"]
  E --> H["Production artifact & regression tests"]
  F --> I["Report + feedback, không ship vào API public"]
  G --> J["SIMD benchmark + scalar fallback"]
```

### 13.1. Gợi ý policy cho production module

1. **Khai báo minimum Java SE**: code dùng Gatherers/Class-File API tối thiểu **JDK 24**, dùng Scoped Values/module import/compact source/flexible constructor tối thiểu **JDK 25**.
2. **Không bật preview flag trong production artifact chính** nếu chỉ dùng các tính năng đã final. CI nên phát hiện sự xuất hiện ngoài ý muốn của preview class files.
3. **Không có dependency bắt buộc vào incubator** trong thư viện public cần hỗ trợ nhiều JDK; optional module path hoặc abstraction là lựa chọn tốt hơn.
4. **Lưu SHA-256 của runtime/JAR**, compiler version, `javac --release` target và plugin versions, đặc biệt với multi-release JAR và bytecode instrumentation.
5. **Kiểm thử âm tính**: một module stable không được vô tình cần `--enable-preview`; với module experimental, phải fail có ý nghĩa khi thiếu flag.
6. **Không dựa trên tính năng đã bị rút**: String Templates preview không có trong JDK23 và Primitive Patterns có thông báo ngừng phát triển.

### 13.2. Ma trận kiểm thử tối thiểu

| Job | Compiler/runtime | Lệnh chính | Mục đích |
|---|---|---|---|
| **Stable Javadoc** | JDK 23+ | `javadoc -d docs Greeting.java` | Xác minh JEP467 không cần preview. |
| **Stable API 24** | JDK 24/25/27 | `javac --release 24 WindowedOrders.java` | Gatherers API final không cần flag. |
| **Stable Class-File** | JDK 24/25/27 | `javac --release 24 ClassFileVersionInspector.java` | Tooling chuẩn phân tích `.class`. |
| **Stable API 25** | JDK 25/27 | `javac --release 25 ScopedContextDemo.java` | ScopedValue đã final. |
| **Stable language 25** | JDK 25/27 | `javac --release 25 ModuleImportDemo.java` | Import module final. |
| **Preview JDK 27** | **JDK 27** | `javac --release 27 --enable-preview StructuredPreview27.java` | Kiểm API seventh preview, chỉ experimental. |
| **Vector incubator JDK27** | **JDK 27** | `javac --add-modules jdk.incubator.vector VectorSum27.java` | SIMD module và scalar parity. |
| **Deprecation scan** | Tool từ JDK target | `jdeps --jdk-internals` / `jdeprscan --for-removal` | Gỡ Unsafe/old APIs, không phụ thuộc preview. |

Một build server dùng JDK 27 chạy `javac --release 24` **không** “bật tính năng preview Java24”. `--release` kiểm soát source/API/class-file target, còn preview **bắt buộc compiler/runtime đúng release preview**. Tên flag giống nhau nhưng ngữ nghĩa phải phân biệt rõ.

### 13.3. Cách dùng `jdeps`, `javap`, `jdeprscan`

```bash
# Chạy trên artifact do chính bạn build, trên JDK hỗ trợ công cụ.
jdeps --jdk-internals myapp.jar
jdeprscan --for-removal --release 27 myapp.jar

# Kiểm tra một class file có preview marker hay không.
javap -v -classpath . StructuredPreview27 |
  grep -E 'major version|minor version'
```

**Phạm vi:** `jdeps` kiểm tra liên kết tĩnh, `jdeprscan` nhận diện deprecated Java SE APIs trong phạm vi hỗ trợ. Chúng **không** phải một scanner tự động tìm mọi preview language construct và mọi đường chạy qua reflection/service loader/generated bytecode. Muốn kiểm tra preview marker, xem **class major/minor**; muốn kiểm tra runtime, **chạy test trên đúng JDK**.

Trên Windows PowerShell, phần inspect có thể dùng:

```powershell
javap -v -classpath . StructuredPreview27 |
  Select-String -Pattern 'major version|minor version'
```

Các lệnh trên **giả định artifact đã tồn tại**, không nên coi mẫu là bước tạo package tự động.

## 14. Quy trình ra quyết định trước khi áp dụng một JEP

Một phiếu đánh giá ngắn giúp tránh việc cả team hiểu “mới” thành “ổn định”.

| Trường | Câu trả lời cần ghi |
|---|---|
| **Feature/JEP** | Tên, số JEP, JDK lần đầu preview/incubate/final. |
| **Trạng thái trên JDK mục tiêu** | Standard, preview vòng mấy, incubator vòng mấy, deprecated/withdrawn. |
| **Release/JVM** | Exact JDK vendor/build + OS/architecture được hỗ trợ. |
| **Minimum Java SE** | Bản đầu tiên **final** nếu dùng stable path, hoặc bản preview/ incubator thử nghiệm. |
| **Compiler/runtime options** | `--release`, `--enable-preview`, `--add-modules`, module graph, flags riêng. |
| **Rủi ro tương thích** | Source/API signature, binary preview minor, reflection/framework support, library ABI. |
| **Giải pháp thay thế** | Stable API/idiom khi preview/incubator đổi hoặc bị xóa. |
| **Kiểm thử** | Compile, runtime, negative tests, performance/security tests theo workload. |
| **Owner và deadline** | Ai theo dõi thay đổi JEP/JDK, khi nào quyết định final/withdraw migration. |

**Ví dụ phiếu đánh giá:**

```text
Feature          : Primitive Types in Patterns, instanceof, switch
Origin           : JDK23 / JEP455 first preview
As-of JDK27      : JEP532 fifth preview
New official news: Nov 11 2026, withdrawal from JDK28 announced
Production usage : NOT RECOMMENDED
Stable alternative: range check + checked conversions + stable switch
CI action        : detect preview class files/source, port away before JDK28
Owner            : application language/platform team
```

Điểm quan trọng ở đây là **“trạng thái của tính năng” không phải một thuộc tính bất biến trong tài liệu năm 2024**. Mỗi bản JDK mới có thể thay đổi quyết định; đến 11/2026 đã có bằng chứng rõ về Primitive Patterns.

## 15. Các ca ứng dụng có quyết định khác nhau

### 15.1. Team phát triển SDK/documentation

**Bối cảnh:** SDK phát hành Javadoc cho public API, cần documentation rõ, còn library có thể chạy trên Java 17–21.

**Quyết định hợp lý:** dùng **Javadoc Markdown JEP 467** với toolchain JDK 23+ để tạo docs; giữ `javac --release 17` cho runtime bytecode nếu source Java và API vẫn tương thích. Vì `///` documentation comments không phải preview language feature, không cần phát hành preview class files.

**Kiểm tra:** render HTML, links, Markdown tables/headings và các custom doclet/plugin; đừng tự giả định mọi third-party doclet có hỗ trợ `///` dù standard doclet có.

### 15.2. Service xử lý đơn hàng cần windowing

**Bối cảnh:** team từng dùng code preview Gatherers JDK23 nhưng hiện target runtime 25.

**Quyết định hợp lý:** cập nhật lên **JEP485 standard API** trên JDK24+, bỏ preview flags, chạy regression tests cho window size, stream order, null/empty streams và memory footprint.

**Kiểm tra:** nếu dự án dùng custom gatherers, xem `Gatherer.Integrator`/`Downstream.push(...)` và short-circuit semantics của bản **final**; không mặc định một integrator preview còn compile nguyên trên 27.

### 15.3. Framework xử lý bytecode cần instrumentation

**Bối cảnh:** framework tự build class files, ban đầu theo JEP466 preview Java23.

**Quyết định hợp lý:** dùng **Class-File API chuẩn** từ JDK24. Xây test classfile roundtrip/verification, module access, bytecode version, stack maps, transforms; đối chiếu với ASM/Byte Buddy nếu có.

**Kiểm tra:** không chỉ compile; phải test verify, class loading, exception tables, generics annotations, code model và class-file versions của các dependencies.

### 15.4. Backend xử lý đồng thời với virtual threads

**Bối cảnh:** team quan tâm Structured Concurrency, Scoped Values và virtual threads.

**Quyết định hợp lý:** sử dụng **Scoped Values chuẩn JDK25+** cho context một chiều/immutable, còn **Structured Concurrency trên JDK27 vẫn preview**. Nếu không chấp nhận preview production, dùng executors/virtual threads stable API với cancellation strategy riêng. Đến JDK28 GA, đánh giá JEP543 final sau khi vendor hỗ trợ.

**Kiểm tra:** cancellation, interrupt, timeout, owner thread, try-with-resources, ThreadLocal/scoped propagation và lỗi khi service shutdown.

### 15.5. Nhóm tối ưu tính toán SIMD

**Bối cảnh:** nhóm ảnh/tín hiệu/ML muốn tăng throughput bằng Vector API.

**Quyết định hợp lý:** tách experimental module có **scalar fallback**, dùng `jdk.incubator.vector` trên JDK27, đo trên CPU thật; không biến incubator thành dependency bắt buộc cho tất cả customer runtimes.

**Kiểm tra:** arrays nhỏ/lớn, tail lanes, overflow/NaN, different species, x64/AArch64, warmup JIT, p95 throughput và khả năng fallback khi module không tồn tại.

## 16. Checklist trước khi tạo pull request

```text
[ ] Đã tra JEP number và status ở JDK 23 release notes.
[ ] Đã tra lại trạng thái trên JDK mục tiêu (tối thiểu JDK 24/25/27).
[ ] Đã phân biệt preview, incubator, standard và deprecation/runtime policy.
[ ] JDK 23: không đếm String Templates như JEP đã delivered.
[ ] Có bằng chứng rằng JEP467 Markdown Javadoc final từ JDK23.
[ ] Gatherers/Class-File API dùng bản final JDK24+, không dùng preview flags cũ.
[ ] Module import / compact source / ScopedValue / constructor dùng bản JDK25+ final.
[ ] Code Java23 StructuredTaskScope.ShutdownOnFailure không được tái dùng mù ở JDK27.
[ ] Structured Concurrency JDK27 chỉ seventh preview; JDK28 chưa GA.
[ ] Primitive Patterns đã có thông báo withdraw khỏi JDK28; không viết code mới.
[ ] Vector API JDK27 vẫn twelfth incubator; không gọi là Java SE standard.
[ ] Không tráo --enable-preview và --add-modules jdk.incubator.vector.
[ ] Compiler và runtime đúng release N nếu class phụ thuộc preview N.
[ ] Đã inspect class major/minor, không ship class phụ thuộc preview sai version.
[ ] JDK23 ZGC generational default không đồng nghĩa JDK27 ZGC default.
[ ] JDK23 Unsafe memory access deprecated -> migrate VarHandle/FFM.
[ ] Code stable không phụ thuộc preview/incubator ngoài ý muốn.
[ ] Có unit/integration/negative tests trên OS, vendor JDK, build thực.
[ ] Có fallback/owner/deadline cho mọi thử nghiệm incubator/preview.
[ ] Không dựa vào artifact của JDK23 để xây release production mới dài hạn.
```

## 17. Bài tập kiểm tra hiểu biết

**Bài 1 — Phân loại:** Giải thích ba nhãn **standard / preview / incubator** bằng một ví dụ Java23 cho mỗi nhãn. Vì sao JEP471 và JEP474 **không** thuộc hai nhóm preview/incubator?

**Bài 2 — Đếm JEP:** Trong 12 JEP Java23, hãy liệt kê 8 preview, 1 incubator và 3 thay đổi còn lại. **String Templates** có nằm trong 12 JEP delivered không? Vì sao?

**Bài 3 — Javadoc Markdown:** Viết một API `greet(String)` có `///` Markdown, `@param`, `@return`; tạo docs bằng JDK23+ và xác định có cần `--enable-preview` không.

**Bài 4 — Gatherers migration:** Đoạn code JDK23 dùng `Stream.gather(...)` với preview flags. Sau khi nâng JDK25, nên dùng JEP nào và sửa phần build flags thế nào?

**Bài 5 — Class-File API:** Từ `ClassFileVersionInspector`, đọc major/minor của một class final JDK24 và một class phụ thuộc preview JDK27. Vì sao minor 65535 quan trọng?

**Bài 6 — Final từ JDK25:** Tạo bảng ghép JEP476/477/481/482 với JEP511/512/506/513. Mỗi tính năng có còn cần `--enable-preview` trên JDK25+ không?

**Bài 7 — ScopedValues:** Một `ScopedValue` đã được bind trong dynamic scope. Trước/sau khi rời scope, lời gọi `get()` có hành vi gì? Khi nào dùng `orElse(...)`?

**Bài 8 — Structured Concurrency:** Vì sao code JDK23 dùng `ShutdownOnFailure` có thể không compile trên JDK27? Nêu JEP hiện hành và điều kiện bật preview đúng.

**Bài 9 — Vector API:** Phân biệt lệnh compile/run VectorSum27 với StructuredPreview27. Tại sao `--enable-preview` **không** tự resolve `jdk.incubator.vector`?

**Bài 10 — Preview withdrawal:** Đến 29/11/2026, một team đang dùng Primitive Types in Patterns của JDK27. Trạng thái trên JDK27 là gì? Bản JDK nào đã được thông báo sẽ xóa nó, và nên thay bằng gì?

**Bài 11 — GC:** ZGC generational mode là mặc định ở JDK23 trong điều kiện nào? G1 default ở JDK27 có mâu thuẫn không? Thiết kế một test kiểm tra GC selection thực.

**Bài 12 — Unsafe:** Một thư viện cũ gọi `sun.misc.Unsafe::objectFieldOffset`. JEP471 và JEP498 nói gì? Nêu thay thế API chuẩn và cách test CI trước khi bật policy deny.

**Bài 13 — Release matrix:** Dự án cần JDK25 LTS và library chạy trên 21, 24, 25. Có thể bắt buộc `Stream.gather` trong một artifact target 21 không? Đề xuất multi-release/module separation hoặc API fallback.

**Bài 14 — Class file preview mismatch:** Vì sao `67.65535` không chạy trên JVM27 dù có `--enable-preview`? Trình bày cách port source/compile lại.

**Bài 15 — Production review:** Một PR bật toàn bộ preview flags ở startup, phụ thuộc Vector API và dùng `import module`, `ScopedValue` trong cùng module. Trình bày cách tách stable JDK25 portion, preview experiments và optional SIMD.

**Bài 16 — Phiếu đánh giá JEP:** Chọn một tính năng được re-preview trong JDK23, tự điền feature/JEP, trạng thái JDK mục tiêu, build flags, rủi ro, fallback và acceptance tests.

## 18. Đáp án định hướng và tiêu chí chấm

| Bài | Ý trả lời bắt buộc |
|---|---|
| 1–2 | Đúng 8 preview (455/466/473/476/477/480/481/482), 1 incubator (469), 3 mục khác (467/471/474); String Templates không delivered. |
| 3 | `///` Javadoc là standard JDK23+, **không preview**. |
| 4–5 | Gatherers final JEP485 JDK24; Class-File API final JEP484; preview class minor 65535 ràng buộc đúng JVM release. |
| 6–7 | JEP511/512/506/513 final JDK25; ScopedValue bindings là dynamic scope và không tự có giá trị bên ngoài. |
| 8–9 | JDK27 StructuredTaskScope JEP533 seventh preview dùng `--enable-preview`; Vector JEP537 twelfth incubator dùng `--add-modules`. |
| 10 | JDK27 primitive patterns vẫn fifth preview nhưng đã có thông báo rút khỏi JDK28; không phát triển mới dựa nó. |
| 11–12 | ZGC generational default **khi chọn ZGC**, G1 default toàn hệ thống JDK27; Unsafe deprecated/warn, thay bằng VarHandle/FFM. |
| 13–16 | Có migration/version gates, fallback, chính xác major/minor và không trộn stable/experimental dependencies. |

**Tiêu chí chấm tổng quát:** đúng **lịch sử 2024** lẫn **trạng thái 11/2026**, biết tách tool/API/runtime, có mã chạy trên **JDK đúng phiên bản**, và trình bày kế hoạch tương thích. Không chấm điểm cao cho việc “dùng được nhiều preview” nếu bỏ qua tính không ổn định hoặc nguy cơ bị rút.

## 19. Kết luận áp dụng cho Java hiện đại

**Java 23 có ý nghĩa như một mốc tiến hóa, không phải một danh sách API đều ổn định để mang nguyên sang JDK 27.** Một số thay đổi đã đạt chuẩn ngay trong JDK23 (**Markdown Javadoc**); các ý tưởng thư viện trở thành chuẩn ở JDK24 (**Stream Gatherers, Class-File API**); một số tính năng ngôn ngữ và context API final ở JDK25 (**module imports, compact source files, Scoped Values, Flexible Constructor Bodies**).

Trong khi đó **Structured Concurrency vẫn preview ở JDK27**, **Vector API vẫn incubator**, và **Primitive Types in Patterns đã được thông báo rút khỏi JDK28**. Hai mục còn lại của JDK23 như **ZGC generational default** và **deprecation Unsafe** cần đọc như thay đổi **runtime/stewardship**, không phải cú pháp Java preview.

Chiến lược hợp lý cho sản phẩm năm 2026: **chọn JDK vendor/release còn hỗ trợ**, ưu tiên stable APIs và Javadoc/tooling, khóa preview experiments vào module riêng, có fallback cho incubator, ghi phiên bản compiler/runtime và kiểm thử class files. **Không gắn nhãn “final” chỉ vì một JEP đã Delivered ở Java23.**

## 20. Nguồn tham khảo chính thức và cập nhật

1. [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — 12 JEP, 8 preview, 1 incubator, Java23 GA 2024, deprecation Unsafe.
2. [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html) — phân biệt preview, Javadoc, ZGC và String Templates bị rút.
3. [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — release và danh sách JEP chính thức.
4. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) — khái niệm, quy tắc enable/finalize/withdraw.
5. [Oracle — Preview Features (JDK 27)](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — javac/java flags, tương thích preview theo version.
6. [Oracle — Java Virtual Machine Specification 27 §1.5 & §4.1](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html) — major/minor preview 65535 và giới hạn cross-release.
7. [OpenJDK — JEP 467: Markdown Documentation Comments](https://openjdk.org/jeps/467), [Oracle Javadoc Markdown](https://docs.oracle.com/en/java/javase/24/javadoc/using-markdown-documentation-comments.html) — tính năng JDK23+ đã final.
8. [OpenJDK — JEP 466: Class-File API (Second Preview)](https://openjdk.org/jeps/466), [JEP 484: Class-File API](https://openjdk.org/jeps/484), [Oracle ClassFile API JDK24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFile.html) — vòng preview tới API chuẩn JDK24.
9. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473), [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485), [Oracle Gatherers API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — final JDK24.
10. [OpenJDK — JEP 476: Module Import Declarations](https://openjdk.org/jeps/476), [JEP 511: Final](https://openjdk.org/jeps/511) — final JDK25.
11. [OpenJDK — JEP 477: Implicitly Declared Classes](https://openjdk.org/jeps/477), [JEP 512: Compact Source Files & Instance Main](https://openjdk.org/jeps/512), [Oracle JDK25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).
12. [OpenJDK — JEP 481: Scoped Values](https://openjdk.org/jeps/481), [JEP 506: Final](https://openjdk.org/jeps/506), [Oracle ScopedValue API JDK25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).
13. [OpenJDK — JEP 482: Flexible Constructor Bodies](https://openjdk.org/jeps/482), [JEP 513: Final](https://openjdk.org/jeps/513), [Oracle Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html).
14. [OpenJDK — JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480), [JEP 533: Seventh Preview JDK27](https://openjdk.org/jeps/533), [Oracle Structured Concurrency JDK27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).
15. [OpenJDK — JEP 543: Structured Concurrency (JDK28 target)](https://openjdk.org/jeps/543) — integrated vào JDK28 đang phát triển, **chưa GA** 11/2026.
16. [OpenJDK — JEP 455: Primitive Patterns (Preview)](https://openjdk.org/jeps/455), [JEP 532: Fifth Preview](https://openjdk.org/jeps/532), [Inside.java — Withdrawing Primitive Patterns (11/11/2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — thông báo rút khỏi JDK28.
17. [OpenJDK mailing list — Primitive Patterns Withdrawal](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — thông điệp trực tiếp từ nhóm ngôn ngữ 09/11/2026.
18. [OpenJDK — JEP 469: Vector API (Eighth Incubator)](https://openjdk.org/jeps/469), [JEP 537: Twelfth Incubator JDK27](https://openjdk.org/jeps/537), [Oracle IntVector API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html).
19. [OpenJDK — JEP 471: Unsafe Memory Access Deprecation](https://openjdk.org/jeps/471), [JEP 498: Runtime Warnings](https://openjdk.org/jeps/498), [JEP 454: FFM Standard](https://openjdk.org/jeps/454) — định hướng tránh Unsafe.
20. [OpenJDK — JEP 474: ZGC Generational by Default](https://openjdk.org/jeps/474), [JEP 490: Remove Non-Generational ZGC](https://openjdk.org/jeps/490), [JEP 523: G1 Default](https://openjdk.org/jeps/523) — thay đổi policy GC theo phiên bản.
21. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — danh sách preview/incubator đang GA; JDK27 released 15/09/2026.
22. [Oracle — Java Language Changes by Release (JDK27)](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — evolution các feature ngôn ngữ.
23. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK/vendor có support lifecycle phù hợp.

> **Giới hạn học thuật:** Các lệnh ví dụ yêu cầu các file Java mà người học tạo theo nội dung bài, sử dụng **JDK/version đúng** và môi trường được phép chạy. Bài do worker viết ở **STEP 4**; chưa thực thi build/tests/benchmark thật và chưa trải qua vòng **Content QA chuyên môn STEP 6**. Trạng thái JDK 28 và các feature đang phát triển cần được xác minh lại khi bản 28 GA.
