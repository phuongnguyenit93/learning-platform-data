# Vai trò của Java 23 trong tiến trình phát triển Java

> **Định hướng Java 23 — cập nhật đến 29/11/2026.** **Java 23** phát hành ngày **17/09/2024**, là bản **feature release không phải LTS**, với **12 JDK Enhancement Proposals (JEPs)**. Giá trị chính của Java 23 ở thời điểm hiện nay không nằm ở việc chọn **JDK 23 làm runtime cho dự án mới** mà ở việc hiểu các ý tưởng của nó đã **được chuẩn hóa, tiếp tục preview, incubate hoặc thay đổi** như thế nào trên **JDK 25 LTS và JDK 27**. Bài này phân tích tiến trình đó và ưu tiên **API/cơ chế còn áp dụng trên JDK mới**; mã nguồn Java 23 preview trong tài liệu cũ chỉ được sử dụng để **hiểu lịch sử**, không sao chép làm hướng dẫn hiện hành.

## 1. Java 23 đứng ở đâu trong nhịp phát hành Java?

Java hiện đại được phát hành theo **nhịp khoảng sáu tháng**. Mỗi bản tính năng có thể đưa vào nền tảng:

- **Tính năng chính thức (final/permanent):** thuộc hợp đồng Java SE/JDK của release; dùng bình thường khi chọn target/runtime thích hợp.
- **Preview language/API:** có chủ đích để nhà phát triển trải nghiệm và phản hồi; **cú pháp, kiểu dữ liệu và hợp đồng có thể đổi** ở release tiếp theo. Cần `--enable-preview` ở cả biên dịch và chạy.
- **Incubator API/module:** API thử nghiệm phân phối qua module như `jdk.incubator.vector`; có thể bị điều chỉnh hoặc loại bỏ; thường cần `--add-modules`, không nên hứa ổn định nhị phân lâu dài.
- **Thay đổi runtime/tooling/integrity:** ví dụ garbage collector, cảnh báo API nguy hiểm, Javadoc, compiler. Không nhất thiết là cú pháp Java mới.

**Ngày phát hành và vị trí:**

| Bản | Phát hành | Loại | Ý nghĩa khi học/nâng cấp |
|---|---|---|---|
| **Java 21** | 19/09/2023 | **LTS** | Đã có virtual threads, record patterns và pattern matching `switch` ở trạng thái chính thức. |
| **Java 22** | 19/03/2024 | Feature release | FFM API (`java.lang.foreign`) trở thành chính thức; một số ý tưởng Java 23 còn là preview từ thời điểm này. |
| **Java 23** | **17/09/2024** | **Feature release, không LTS** | Chốt nền tảng **Javadoc Markdown**, thử nghiệm các bước tiếp theo của ngôn ngữ, Stream Gatherers, Class-File API, Structured Concurrency và Scoped Values. |
| **Java 24** | 18/03/2025 | Feature release | **Stream Gatherers** và **Class-File API** chính thức, đồng thời có những thay đổi đáng kể về runtime và security. |
| **Java 25** | **16/09/2025** | **LTS** | Điểm hội tụ: module imports, compact source files, flexible constructor bodies và Scoped Values đã chính thức. |
| **Java 26** | 17/03/2026 | Feature release | Tiếp tục tiến hóa các preview API/ngôn ngữ và thêm cải tiến runtime. |
| **Java 27** | **15/09/2026** | Feature release hiện hành ở thời điểm bài viết | Primitive patterns và Structured Concurrency **vẫn preview**, Vector API **vẫn incubator**; không nhầm “mới nhất” với “LTS”. |

**LTS không có nghĩa bản trước bị xóa khỏi lịch sử**, và bản không LTS cũng không đồng nghĩa công nghệ đó “không hữu ích”. Java 23 là một **bước thử nghiệm/chuẩn hóa** trong chuỗi phát hành, nhưng vòng hỗ trợ thường ngắn hơn LTS. Với ứng dụng cần ổn định và cập nhật bảo mật dài hạn, chọn **JDK 25 LTS** (hoặc một LTS được tổ chức hỗ trợ) hợp lý hơn **triển khai mới bằng bản Java 23 đã qua chu kỳ feature release**. Chọn nhà cung cấp JDK, lịch cập nhật và chính sách vận hành dựa vào yêu cầu thực tế, không chỉ con số phiên bản.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định Java 23 là **mốc gì** giữa Java 21 LTS và 25 LTS, phân biệt một bản phát hành với các tính năng trong bản đó.
2. Nhận diện **12 JEP của JDK 23** và trạng thái tương ứng trên JDK 25/27.
3. Biết **Javadoc Markdown** đã chính thức từ JDK 23, và ứng dụng thực tế của nó trong tài liệu API.
4. Phân biệt **Stream Gatherers/Class-File API đã final** với **Structured Concurrency/primitive patterns còn preview**, **Vector API còn incubator**.
5. Hiểu vì sao một số mẫu mã **preview Java 23 không thể chuyển nguyên xi** sang Java 25/27.
6. Xác định những gì nên đưa vào **production**, những gì chỉ nên **thử nghiệm trong branch/PoC**.
7. Lập kế hoạch nâng cấp mã, build, toolchain, CI và quan sát runtime mà không dùng lại những lựa chọn legacy.

## 2. Tổng quan 12 JEP của Java 23 và trạng thái hiện nay

Oracle/OpenJDK liệt kê **12 JEP** cho JDK 23. Bảng sau phân loại theo **trạng thái tại JDK 23** và **vị trí cuối năm 2026**, thay vì chỉ đọc tiêu đề release rồi mặc định tất cả là API ổn định.

| JEP Java 23 | Chủ đề | Trạng thái tại 23 | Tình trạng trên JDK 25/27 và cách áp dụng |
|---|---|---|---|
| **JEP 467** | **Markdown Documentation Comments** | **Chính thức** | **Ổn định** từ 23; Javadoc hỗ trợ `///` và Markdown trên JDK 25/27. |
| **JEP 466** | **Class-File API (Second Preview)** | Preview thứ hai | **Chính thức từ JDK 24 (JEP 484)**, dùng `java.lang.classfile` trong công cụ phân tích/biến đổi bytecode. |
| **JEP 473** | **Stream Gatherers (Second Preview)** | Preview thứ hai | **Chính thức từ JDK 24 (JEP 485)**, dùng `Stream.gather` và `Gatherers`. |
| **JEP 476** | **Module Import Declarations** | Preview thứ nhất | **Chính thức từ JDK 25 (JEP 511)**; cú pháp `import module ...;` có thể dùng không preview. |
| **JEP 477** | **Implicitly Declared Classes and Instance Main Methods** | Preview thứ ba | Tiến hóa thành **Compact Source Files and Instance Main Methods**, **chính thức từ JDK 25 (JEP 512)**. |
| **JEP 482** | **Flexible Constructor Bodies** | Preview thứ hai | **Chính thức từ JDK 25 (JEP 513)**, cho phép kiểm tra/chuẩn bị hợp lệ trước lời gọi constructor trong phạm vi ràng buộc. |
| **JEP 481** | **Scoped Values (Third Preview)** | Preview thứ ba | **Chính thức từ JDK 25 (JEP 506)**; chọn API `ScopedValue` đã ổn định để truyền ngữ cảnh theo scope. |
| **JEP 455** | **Primitive Types in Patterns, `instanceof`, and `switch`** | Preview thứ nhất | **Vẫn preview ở JDK 27 (JEP 532, lần thứ năm)**; không xem là cú pháp chính thức. |
| **JEP 480** | **Structured Concurrency (Third Preview)** | Preview thứ ba | **Vẫn preview ở JDK 27 (JEP 533, lần thứ bảy)**; API `StructuredTaskScope` đã thay đổi đáng kể sau 23. |
| **JEP 469** | **Vector API (Eighth Incubator)** | Incubator lần thứ tám | **Vẫn là incubator trong JDK 27**, không ổn định như một API Java SE final. |
| **JEP 474** | **ZGC: Generational Mode by Default** | Thay đổi **runtime chính thức** | **Generational ZGC vẫn phù hợp**; từ **JDK 24 (JEP 490)** chế độ ZGC **non-generational** đã bị loại bỏ. |
| **JEP 471** | **Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** | Chính sách **deprecation for removal** | Định hướng tránh API nguy hiểm còn đúng: dùng **VarHandle, FFM API hoặc API chuẩn thích hợp**; không xây phụ thuộc mới vào các phương thức `Unsafe` sẽ bị loại bỏ. |

**Bốn phân biệt cốt lõi:**

- **Không phải 12 tính năng mới hoàn toàn:** nhiều mục là lần **preview/incubator thứ hai, thứ ba hoặc thứ tám**. Tính năng có thể đã xuất hiện lần đầu ở release trước.
- **Chính thức về sau không có nghĩa Java 23 tự nhiên hỗ trợ bản final:** `Gatherers` final trên JDK 24 không làm binary/API preview 23 trở thành “final trên 23”.
- **Deprecation/đổi default không phải cú pháp mới:** JEP 471 là tín hiệu di trú khỏi `Unsafe`; JEP 474 thay đổi hành vi GC khi bật ZGC.
- **Bảng này là snapshot cuối năm 2026:** khi JDK sau 27 phát hành, hãy đối chiếu JEP và Javadoc phiên bản đích, không phỏng đoán preview sẽ tự được chuẩn hóa.

## 3. Sơ đồ tiến hóa: từ ý tưởng Java 23 tới API đã ổn định

```text
JDK 21 LTS           JDK 23              JDK 24              JDK 25 LTS                 JDK 27
    |                   |                   |                    |                         |
    |                   +-- Javadoc Markdown [FINAL] ---------------------------------------->
    |                   |
    |                   +-- Gatherers preview --> Gatherers [FINAL] ------------------------>
    |                   +-- Class-File preview -> Class-File [FINAL] ------------------------>
    |                   |
    |                   +-- Module imports preview ----------------> [FINAL] --------------->
    |                   +-- Simple source preview -----------------> Compact source [FINAL] ->
    |                   +-- Flexible constructors preview ---------> [FINAL] --------------->
    |                   +-- Scoped Values preview -----------------> [FINAL] --------------->
    |                   |
    |                   +-- Primitive patterns preview ----------------------> [PREVIEW 5] -+
    |                   +-- Structured Concurrency preview ------------------> [PREVIEW 7] -+
    |                   +-- Vector API incubator --------------------------------> INCUBATOR -+
    |
    +-- Virtual threads [FINAL] ------------------------------------------------------------>
```

Điểm đáng chú ý là **Java 23 không bắt buộc phải được triển khai trong production để hưởng lợi từ các ý tưởng của nó**. Bạn có thể học tiến trình ở Java 23, sau đó lập trình bằng **API final của JDK 25 LTS**. Đây là hướng phù hợp với yêu cầu chỉ sử dụng kiến thức **còn áp dụng hiện giờ**.

### Chọn bài học theo nhu cầu

| Bạn đang làm gì? | Bắt đầu từ đâu? | Khi nào nên đào sâu? |
|---|---|---|
| Viết thư viện cần tài liệu API dễ đọc | **Javadoc Markdown `///`** từ JDK 23 | Khi muốn docs có headings, code fences, links, tables và doclint. |
| Xử lý Stream với cửa sổ, gom nhóm, tích lũy từng bước | **`Stream.gather`/`Gatherers`** final từ JDK 24 | Khi `map/filter/flatMap` và terminal collector không biểu đạt tốt intermediate transformation. |
| Phân tích hoặc sinh `.class` mà không cần framework bytecode ngoài | **Class-File API** final từ JDK 24 | Với compiler plugins, instrumentation, analysis/transform pipeline. |
| Viết Java cho người mới hoặc script mẫu | **Compact Source Files/Instance Main Methods** final JDK 25 | Khi cần học cách tổ chức mã đơn giản trước khi chuyển sang class/module đầy đủ. |
| Viết module ngắn gọn hơn | **Module Import Declarations** final JDK 25 | Khi thực sự dùng JPMS và muốn import exported packages từ một module. |
| Xác thực tham số trước constructor chain | **Flexible Constructor Bodies** final JDK 25 | Với class hierarchy có validation phức tạp. |
| Truyền request context giữa method và structured subtasks | **`ScopedValue`** final JDK 25 | Với server nhiều request/virtual threads, immutable context. |
| Fan-out có hủy tác vụ chị em | **Structured Concurrency** preview JDK 27 | Chỉ khi tổ chức chấp nhận preview; nếu không, dùng APIs ổn định hiện có với lifecycle rõ. |
| SIMD hiệu năng cao | **Vector API** incubator | Với workload đã đo trên phần cứng cụ thể và chấp nhận module thử nghiệm. |
| Tối ưu GC latency | **Generational ZGC** trên JDK mới | Sau khi đo GC pauses, throughput, heap và OS/CPU phù hợp. |

## 4. Ví dụ chính thức ngay từ Java 23: Javadoc viết bằng Markdown

Đóng góp **ổn định nhất và trực tiếp nhất của JDK 23** là **JEP 467 — Markdown Documentation Comments**. Trước đây nhiều tài liệu Java dùng cú pháp `/** ... */` kết hợp HTML và Javadoc tags. Từ JDK 23, standard doclet của `javadoc` còn nhận những **dòng `///` liên tiếp**, chứa **Markdown** (CommonMark cùng các mở rộng cho Javadoc).

**Các điều cần nhớ:**

- `///` là **cú pháp cho Javadoc comments**, không phải syntax tạo class/method mới.
- Mỗi dòng tài liệu phải bắt đầu bằng `///` (có thể có whitespace phía trước). Muốn có **dòng trống bên trong khối**, vẫn viết một dòng `///`.
- Có thể dùng headings, lists, code fences, links, tables; đồng thời vẫn dùng **`@param`, `@return`, `@throws`, `{@link ...}`**.
- Không cần `--enable-preview` ở **JDK 23 trở lên**.
- Khi trộn Markdown với Javadoc inline tags, cần kiểm tra **output HTML thực** bằng `javadoc`/doclint, không chỉ nhìn source comment.

### 4.1. Ví dụ đầy đủ `ReportStats.java`

```java
import java.util.List;

/// # ReportStats
///
/// Công cụ tổng hợp số liệu theo một quy tắc đơn giản.
///
/// - Nhận một danh sách số nguyên.
/// - Từ chối phần tử `null` hoặc giá trị âm.
/// - Kiểm tra tràn số khi tính tổng.
///
/// Ví dụ:
///
/// ```java
/// long result = ReportStats.total(List.of(2L, 3L, 5L));
/// // result == 10
/// ```
///
/// Danh sách đầu vào là một {@link java.util.List}.
public final class ReportStats {
    private ReportStats() { }

    /// Tính tổng các số nguyên không âm.
    ///
    /// @param values danh sách không `null` và không chứa phần tử âm
    /// @return tổng các giá trị, dưới dạng `long`
    /// @throws IllegalArgumentException nếu input không hợp lệ
    /// @throws ArithmeticException nếu tổng vượt `long`
    public static long total(List<Long> values) {
        if (values == null) {
            throw new IllegalArgumentException("Missing values");
        }
        long total = 0;
        for (Long value : values) {
            if (value == null || value < 0) {
                throw new IllegalArgumentException("Invalid score");
            }
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(total(List.of(2L, 3L, 5L)));
    }
}
```

**Chạy với JDK 25 LTS trở lên:**

```bash
java -version
javac --release 25 ReportStats.java
java ReportStats
javadoc -encoding UTF-8 -charset UTF-8 -d api-docs ReportStats.java
```

Đầu ra của chương trình:

```text
10
```

Lệnh `javadoc` tạo thư mục **`api-docs/`** chứa HTML do **standard doclet** sinh. Mở `api-docs/ReportStats.html` để kiểm tra heading, bullet list, code fence đã render, link `List`, và thông tin `@param/@return/@throws`. Tệp HTML này là **sản phẩm hướng dẫn thực hành**, không phải file Worker tạo trong repository hiện tại.

**Không nhầm ```java` nằm trong Javadoc comment với ```java` trong tệp Markdown bài học.** Ở source Java, các dòng Markdown fence trong comment vẫn **bắt đầu bằng `///`**; nếu bỏ `///`, compiler sẽ coi chúng là mã Java gây lỗi.

### 4.2. Khi nào nên dùng `///`?

| Trường hợp | Lợi ích | Lưu ý |
|---|---|---|
| Tài liệu API có code examples | Đọc dễ hơn các đoạn HTML `<pre>` dài. | Bật doclint; kiểm tra cả cú pháp Java và nội dung ví dụ. |
| Hướng dẫn thư viện/team convention | Markdown phù hợp bảng, headings, lists. | Giữ sự nhất quán giữa tài liệu `///` và `/** ... */` hiện có; không bắt buộc chuyển toàn bộ. |
| Source dùng static analysis | Javadoc comment được công cụ `javadoc` hiểu. | Không nhầm Markdown `///` với **ba dấu slash trong một chuỗi literal**. |
| Sinh docs trong CI | Tạo HTML từ source, dễ phát hiện links/tags lỗi. | Dùng chính `javadoc` của JDK mục tiêu và review output. |

**Không tự động thay mọi comment `/** ... */` bằng `///`.** Tài liệu Javadoc kiểu cũ **vẫn được hỗ trợ**. Sử dụng Markdown comments khi tăng readability, và chỉ chuyển codebase khi đã kiểm thử doclet/plugin/documentation pipeline. Trong những cấu trúc có block tags phức tạp, cần thử output để bảo đảm Markdown/HTML và Javadoc tags không xung đột.

### 4.3. Về bảo mật và tính đúng của tài liệu

Code fences trong tài liệu **không tự chạy** nên cần test riêng những ví dụ quan trọng. Javadoc hỗ trợ nhiều kiểu links, nhưng link từ file HTML/documentation không nên trỏ tới nguồn giả hoặc địa chỉ có nội dung nhạy cảm. Nếu docs có data samples, hãy dùng dữ liệu minh họa; không copy secrets, token hoặc endpoint nội bộ vào tài liệu public.

## 5. Hai ý tưởng preview ở Java 23 đã trở thành API Java 24: Gatherers và Class-File

Đây là ví dụ điển hình cho vai trò **“cầu nối”** của Java 23: cả **Stream Gatherers (JEP 473)** và **Class-File API (JEP 466)** đều **preview thứ hai** trong 23, nhưng trở thành **chính thức ngay ở Java 24**. Vì vậy:

- **Code mới trên JDK 25/27 nên dùng API final** của `java.util.stream.Gatherers` và `java.lang.classfile`, **không dùng các signature preview cũ nếu đã thay đổi**.
- Không cần `--enable-preview` cho hai API này trên JDK 24+.
- Khi target tương thích Java 21 hoặc 23, **không** thể giả định class/library đó có sẵn: phải lựa chọn alternative hoặc nâng minimum runtime.

### 5.1. Stream Gatherers: thêm intermediate operations cho Stream

`Stream` vốn có `map`, `filter`, `flatMap` và terminal operations như `collect`. Có những phép biến đổi **trạng thái theo luồng** khó diễn đạt bằng các intermediate operations cũ: **fixed/sliding windows**, **prefix scan**, **fold**, hoặc **mapping đồng thời có giới hạn**.

`Stream.gather(gatherer)` cho phép bổ sung **một intermediate operation** theo hợp đồng `Gatherer`. JDK 25 có các built-in gatherers như `windowFixed`, `windowSliding`, `scan`, `fold` và `mapConcurrent`.

**Ví dụ hoàn chỉnh `GathererOverview.java`:**

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public final class GathererOverview {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5, 6, 7)
                .gather(Gatherers.windowFixed(3))
                .toList();

        List<Integer> prefix = Stream.of(2, 3, 5)
                .gather(Gatherers.scan(
                        () -> 0, (sum, value) -> sum + value))
                .toList();

        System.out.println("Windows: " + windows);
        System.out.println("Prefix sums: " + prefix);

        if (!windows.equals(List.of(
                List.of(1, 2, 3),
                List.of(4, 5, 6),
                List.of(7)))
                || !prefix.equals(List.of(2, 5, 10))) {
            throw new AssertionError("Unexpected stream result");
        }
    }
}
```

**Biên dịch và chạy trên JDK 25+:**

```bash
javac --release 25 GathererOverview.java
java GathererOverview
```

Kết quả:

```text
Windows: [[1, 2, 3], [4, 5, 6], [7]]
Prefix sums: [2, 5, 10]
```

**Ý nghĩa kiến trúc:** `gather` là **intermediate stream operation**, khác `collect` là **terminal operation**. Bạn có thể nối tiếp các phép biến đổi trước `toList` hoặc `collect`. Tuy nhiên, `Gatherers.windowFixed` **không tự biến Stream thành công cụ stream processing phân tán** và có thể cấp phát các cửa sổ trong memory. Với luồng vô hạn/dữ liệu lớn, cần xem semantics của gatherer, bounded windows, backpressure và memory profile.

**Không ép mọi trường hợp dùng `gather`.** Nếu `map/filter` là đủ, giữ cách đơn giản. Với danh sách dữ liệu cần nhóm theo key và trả kết quả terminal, `Collectors.groupingBy` có thể phù hợp hơn. `Gatherers.mapConcurrent` có thể sử dụng virtual threads nhưng giới hạn concurrency theo tham số; vẫn phải bảo vệ downstream I/O bằng quota/timeouts thực tế.

### 5.2. Class-File API: chuẩn hóa công cụ đọc/biến đổi bytecode

Trước khi có `java.lang.classfile`, nhiều hệ thống phân tích/instrumentation dùng thư viện bytecode của bên thứ ba hoặc internal APIs phụ thuộc implementation JDK. **JEP 484** chính thức hóa Class-File API trong **JDK 24**, giúp parsing, generation và transformation class files bằng public JDK API.

Các abstractions cơ bản:

| Loại | Vai trò |
|---|---|
| `ClassFile` | Điểm vào để `parse`, `build`, `transformClass`, `verify`. |
| `ClassModel` | Mô hình bất biến/lazy của một `.class` đã phân tích. |
| `MethodModel` / `FieldModel` | Các phương thức/trường trong class. |
| `CodeModel`, instruction elements | Biểu diễn và xử lý mã bytecode có cấu trúc. |
| Attribute mappers / processing options | Quyết định giữ/biến đổi/loại một số attributes; cần hiểu hậu quả cho compatibility. |

**Ví dụ đầy đủ `ClassFileOverview.java`** (không sửa tệp `.class`):

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Path;

public final class ClassFileOverview {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java ClassFileOverview <file.class>");
        }
        var model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println("Class: "
                + model.thisClass().asInternalName());
        System.out.println("Classfile major version: "
                + model.majorVersion());
        System.out.println("Methods: " + model.methods().size());
        System.out.println("Fields: " + model.fields().size());
    }
}
```

Thử với class đã biên dịch từ ví dụ Javadoc ở mục 4:

```bash
javac --release 25 ReportStats.java
javac --release 25 ClassFileOverview.java
java ClassFileOverview ReportStats.class
```

Đầu ra gồm:

```text
Class: ReportStats
Classfile major version: 69
Methods: ...
Fields: ...
```

`69` là **major class-file version của Java 25**. Số method/field phụ thuộc mã nguồn và compiler, không bắt buộc giống nhau nếu thay ví dụ. `ClassFile.of().parse(Path)` **đọc** bytecode, không tự chèn instrumentation hoặc viết lại file. Khi thực sự transform class:

- Phải hiểu classfile version tương thích với runtime đích.
- Giữ/biến đổi **attributes** phù hợp (annotations, debug info, stack map frames, unknown attributes) theo hợp đồng API.
- Dùng `ClassFile.verify`/test và kiểm tra class loading của artifact sau biến đổi.
- Không dùng internal JDK package chỉ vì tiện trong một bản build; public API phù hợp hơn cho tương thích lâu dài.

### 5.3. Vì sao hai ví dụ này không cần preview?

`Stream.gather`/`Gatherers` và `ClassFile` đều **được đánh dấu `Since: 24`** trong Javadoc của Java 25, cho nên:

```text
JDK 23:  cả hai đang PREVIEW
JDK 24+: cả hai đã FINAL

JDK 25:
    javac --release 25 GathererOverview.java
    javac --release 25 ClassFileOverview.java

Không cần:
    --enable-preview
```

Đây là một tình huống tốt để giải thích **“học cơ chế qua Java 23, hiện thực bằng phiên bản đã hoàn thiện”**.

## 6. Ba hướng cải tiến cú pháp preview của Java 23 đã chính thức ở Java 25

Trong Java 23, nhiều cải tiến ngôn ngữ nhằm **giảm mã lặp, hỗ trợ người mới và làm hệ thống module dễ dùng hơn** còn đang preview. JDK 25 LTS là mốc đáng chú ý vì **JEP 511, 512 và 513** đã đưa các hướng đó vào Java như tính năng chính thức.

### 6.1. Module Import Declarations: viết `import module ...;` có chủ đích

**JEP 476** giới thiệu preview `import module` trong Java 23, tiếp tục ở JDK 24 và **final theo JEP 511 trong JDK 25**. Ý tưởng: một module có thể export nhiều packages; thay vì viết từng import theo package, code có thể yêu cầu import các **public top-level types trong packages được module đó export**, theo quy tắc resolve tên của Java.

Ví dụ file **`ModuleImportDemo.java`** trên JDK 25:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình", "Chi");
        System.out.println(names.stream()
                .map(String::toUpperCase)
                .toList());
    }
}
```

Biên dịch/chạy:

```bash
javac --release 25 ModuleImportDemo.java
java ModuleImportDemo
```

**Đầu ra minh họa:**

```text
[AN, BÌNH, CHI]
```

`List`, `String`, `System` và các loại khác có mặt qua module import. Tuy nhiên:

- `import module java.base;` **không tương đương** `requires java.base;` ở module descriptor `module-info.java`; một cái giải quyết import trong compilation unit, cái kia là **readability/dependency** của JPMS module graph.
- Module import chỉ đưa vào scope các types được **export**, không phá module encapsulation hay tự mở private APIs.
- Khi có **trùng simple name** từ nhiều packages hoặc imports khác, cần quy tắc ưu tiên/qualified name; đừng giả định module import làm biến mất ambiguity.
- Mã không dùng module path vẫn có thể hưởng lợi trong một số source files, nhưng nên chọn explicit imports khi cần **khả năng đọc và audit dependencies rõ ràng**.

**Vì sao đây là ví dụ còn hiện hành?** Cú pháp đã final từ JDK 25, vì vậy không bật `--enable-preview`. Trong dự án có minimum runtime/source Java 21, **không** dùng trực tiếp `import module` nếu chưa nâng baseline.

### 6.2. Compact Source Files and Instance Main Methods

**JEP 477** của JDK 23 gọi tính năng là **Implicitly Declared Classes and Instance Main Methods (Third Preview)**. Sau các vòng thiết kế, JDK 25 **final hóa JEP 512** dưới tên **Compact Source Files and Instance Main Methods**.

**Ví dụ `HelloModern.java`** (không khai báo class tường minh):

```java
void main() {
    IO.println("Xin chào Java hiện đại!");
}
```

Chạy với **JDK 25+**:

```bash
java HelloModern.java
```

`IO.println` là API `java.lang.IO` được sử dụng trong mô hình chương trình compact source của JDK 25, có ý nghĩa cho ví dụ nhập môn. Khi chuyển sang thư viện/ứng dụng lớn, vẫn nên dùng **named packages, explicit classes, tests, modules và build system** phù hợp; compact source không thay thế thiết kế hệ thống.

**Không** copy nguyên những ví dụ JDK 23 dùng `--enable-preview`/tên “implicitly declared class” rồi giả định hành vi không đổi trên JDK 25. Giữ ý tưởng đơn giản hóa bước đầu học Java, nhưng thực hành với **cú pháp final của JEP 512**.

### 6.3. Flexible Constructor Bodies

**JEP 482** ở JDK 23 là **preview thứ hai**. Mục tiêu là cho phép một số statement **được chạy trước explicit constructor invocation (`super(...)` hoặc `this(...)`)**, ví dụ validate tham số hoặc khởi tạo dữ liệu trong phạm vi cho phép. **JEP 513** đưa thay đổi thành chính thức trong JDK 25.

Ví dụ **`ConstructorValidation.java`**:

```java
class BaseAccount {
    BaseAccount(String accountId) {
        System.out.println("Created account " + accountId);
    }
}

public class ConstructorValidation extends BaseAccount {
    private final int quota;

    public ConstructorValidation(String id, int quota) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing id");
        }
        if (quota < 0) {
            throw new IllegalArgumentException("Invalid quota");
        }
        super(id);
        this.quota = quota;
    }

    public static void main(String[] args) {
        var account = new ConstructorValidation("a-101", 10);
        System.out.println("Quota: " + account.quota);
    }
}
```

Biên dịch và chạy:

```bash
javac --release 25 ConstructorValidation.java
java ConstructorValidation
```

Đầu ra:

```text
Created account a-101
Quota: 10
```

**Lợi ích thực tế:** có thể **fail fast trước khi gọi constructor lớp cha**, tránh để superclass thực hiện side effects rồi mới phát hiện đối số không hợp lệ. Tuy nhiên **early construction context** có ràng buộc nghiêm ngặt: không thể tùy tiện truy cập `this`, gọi instance methods hoặc đọc instance fields trước khi superclass đã được khởi tạo đầy đủ. Cần tham khảo JLS/JEP 513 khi viết logic phức tạp.

**Tuyệt đối không xem việc constructor linh hoạt là giấy phép bỏ qua invariants của class hierarchy.** Kiểm tra parameter cần deterministic và không nên làm I/O/side effects bất ngờ trước `super` chỉ vì cú pháp cho phép một số statement.

### 6.4. Scoped Values: từ preview Java 23 tới API chính thức Java 25

`ScopedValue` có hướng đi khác: nó là **library API**, không phải cú pháp ngôn ngữ. JEP 481 đưa vào JDK 23 ở **preview thứ ba**, qua JDK 24 preview thứ tư và **final ở JDK 25 (JEP 506)**.

Trên JDK 25+, có thể viết:

```java
public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void process() {
        System.out.println(REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42").run(
                ScopedContextDemo::process);

        System.out.println("Bound afterward: "
                + REQUEST_ID.isBound());
    }
}
```

```bash
javac --release 25 ScopedContextDemo.java
java ScopedContextDemo
```

Đầu ra:

```text
req-42
Bound afterward: false
```

**Không cần preview** cho `ScopedValue` trên JDK 25/27. Nhưng **Structured Concurrency** liên quan đến inheritance của scoped values vào subtasks vẫn có API `StructuredTaskScope` **preview**; không nhập nhằng trạng thái của hai công nghệ.

### So sánh cách áp dụng

| Công nghệ | Ví dụ cuối năm 2026 | Dùng production? | Lưu ý |
|---|---|---|---|
| `import module java.base;` | Import types do `java.base` export | **Có, JDK 25+** | Không thay `module-info.java`/module graph. |
| Compact source `void main()` | Học nhập môn, script mẫu | **Có, JDK 25+**; cân nhắc quy mô | Dùng package/class/build ở dự án lớn. |
| Validate trước `super` | Constructor kiểm tra tham số | **Có, JDK 25+** | Tuân thủ early construction restrictions. |
| `ScopedValue.where(...).run(...)` | Read-only request context | **Có, JDK 25+** | Không tự tạo authorization và không sửa object mutable. |

## 7. Những ý tưởng Java 23 vẫn preview hoặc incubator trên Java 27

Không phải mọi JEP đều có đường đi “preview ở 23 → final ở 25”. Hai xu hướng ngôn ngữ/thư viện còn tiến hóa vào cuối năm 2026:

- **Primitive Types in Patterns, `instanceof`, and `switch`** — preview lần thứ nhất **JEP 455** ở Java 23, rồi tiếp tục đến **JEP 532 (fifth preview) ở Java 27**.
- **Structured Concurrency** — preview lần thứ ba **JEP 480** ở Java 23, tiếp tục đến **JEP 533 (seventh preview) ở Java 27**.
- **Vector API** — lần incubator thứ tám **JEP 469** ở Java 23, đến Java 27 vẫn ở **`jdk.incubator.vector`**. Số vòng incubator nhiều không có nghĩa API đã ổn định.

### 7.1. Primitive type patterns vẫn là preview: ví dụ riêng JDK 27

Ý tưởng của `JEP 455` là cho phép Java biểu diễn chính xác các phép kiểm tra/chuyển đổi primitive types trong pattern matching, `instanceof` và `switch`, thay vì giới hạn một số ngữ cảnh vào reference types.

Ví dụ **`PrimitivePatternPreview.java`**, **chỉ dành cho JDK 27 với preview**:

```java
public class PrimitivePatternPreview {
    static String describe(int value) {
        return switch (value) {
            case byte small -> "fits in byte: " + small;
            default -> "outside byte range: " + value;
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(42));
        System.out.println(describe(1000));
    }
}
```

```bash
# Dùng javac/java THUỘC JDK 27.
javac --enable-preview --release 27 PrimitivePatternPreview.java
java --enable-preview PrimitivePatternPreview
```

Đầu ra:

```text
fits in byte: 42
outside byte range: 1000
```

**Điểm kỹ thuật:** `case byte small` khớp khi giá trị `int` có thể chuyển sang `byte` **chính xác**, không làm mất thông tin; `1000` không thể chuyển chính xác nên chọn `default`. Đây là ví dụ cho cú pháp **preview JDK 27**, không phải một đặc tính đã được chốt trong Java SE. Khi cần tương thích LTS mà **không bật preview**, viết kiểm tra range tường minh trước khi cast sẽ có thể bảo trì ổn định:

```java
static String describeStable(int value) {
    if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
        return "fits in byte: " + (byte) value;
    }
    return "outside byte range: " + value;
}
```

**Không làm những việc sau:** biên dịch preview bằng `javac --release 25` nhưng dùng `java` từ JDK 27, hoặc tin rằng mọi cú pháp preview JDK 23 vẫn đúng nguyên trạng ở JDK 27. Chọn **compiler/runtime cùng major JDK**, đánh giá các thay đổi JEP và cấu hình cờ preview trong build/test/container entrypoint.

### 7.2. Structured Concurrency vẫn preview dù rất hữu ích

**JEP 480** (JDK 23, third preview) cải thiện khả năng quản lý **các nhóm tác vụ liên quan** theo vòng đời có cấu trúc: subtasks được fork trong scope của request, parent join/handle errors/cancel/close để không để lại công việc vô chủ.

Điểm nhạy cảm là **API đã được thiết kế lại ở các preview sau**:

| JDK | JEP | Điểm lưu ý |
|---|---|---|
| 23 | **480** — third preview | Các ví dụ thường dùng `StructuredTaskScope.ShutdownOnFailure`/`ShutdownOnSuccess`. |
| 24 | **499** — fourth preview | Tiếp tục mô hình cũ trong giai đoạn này. |
| 25 | **505** — fifth preview | Chuyển sang factory `StructuredTaskScope.open()` và `Joiner`. |
| 26 | **525** — sixth preview | Tiếp tục tinh chỉnh API/exception contracts. |
| 27 | **533** — seventh preview | Vẫn preview; `join` mặc định có cơ chế lỗi/exception mới so với JDK 25. |

**Trích đoạn `StructuredTaskScope` trên JDK 27**, chỉ để nhìn ý tưởng:

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedTasksPreview {
    static String aggregate() throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> "profile");
            var orders = scope.fork(() -> "orders");

            scope.join();
            return user.get() + "/" + orders.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(aggregate());
    }
}
```

```bash
javac --enable-preview --release 27 ScopedTasksPreview.java
java --enable-preview ScopedTasksPreview
```

Đầu ra:

```text
profile/orders
```

Đây là **demo preview JDK 27**, không mang hợp đồng thành API final. Đối với thư viện cần hỗ trợ nhiều JDK mà **không chấp nhận preview**, có thể dùng những API stable như `ExecutorService`/`Future`/virtual-thread-per-task executor đã chính thức từ JDK 21; nhưng phải **tự quản lý vòng đời, hủy, deadline và close**. Không tự thay mô hình structured scope bằng `CompletableFuture` rồi nghĩ hai cơ chế có semantics hủy đồng nhất.

### 7.3. Vector API vẫn là incubator

Vector API biểu diễn phép tính **SIMD** (single instruction, multiple data) để JIT có thể phát mã vector tối ưu trên phần cứng hỗ trợ. Trong JDK 23, API này là **eighth incubator (JEP 469)**; trong JDK 27, module **`jdk.incubator.vector`** vẫn tồn tại và có thể thay đổi.

**Điều này không mâu thuẫn với “Java 27 rất mới”:** một module thử nghiệm có thể được giữ qua nhiều release để đánh giá thiết kế/hardware, không có cam kết final chỉ vì đã nhiều lần incubate.

Ví dụ lựa chọn **JDK 27** để biên dịch mã dùng Vector API:

```bash
# Chỉ minh họa các tùy chọn module khi có source import
# jdk.incubator.vector.*:
javac --add-modules jdk.incubator.vector VectorWorkload.java
java --add-modules jdk.incubator.vector VectorWorkload
```

Không có `VectorWorkload.java` đi kèm vì đây là **minh họa lệnh module**; nếu muốn viết chương trình, trước hết cần import và sử dụng các loại `IntVector`/`FloatVector` từ Javadoc đúng JDK. **Không cần `--enable-preview` chỉ vì một module là incubator**; cơ chế incubator khác preview.

**Không khuyên dùng Vector API ngay cho mọi vòng lặp cộng số.** Trước tiên đo baseline scalar trên CPU thực, dữ liệu đủ lớn, memory bandwidth, vector species, mask/tail handling và kết quả sai số số thực. Khi tối ưu đa kiến trúc, kiểm thử Intel x64/ARM AArch64 riêng; code SIMD không đảm bảo hiệu năng cao hơn cho workload nhỏ hoặc CPU không có SIMD tối ưu.

### 7.4. Chọn cách thử nghiệm không làm hỏng pipeline production

**Một cách phân tách hợp lý:**

- **Nhánh sản phẩm ổn định:** dùng JDK 25 LTS và các API đã final (Markdown Javadoc, Gatherers, Class-File API, ScopedValue, module import, compact source, flexible constructors).
- **Nhánh PoC/JDK 27:** thử primitive patterns và Structured Concurrency **preview** với `--enable-preview`, Vector API **incubator** với `--add-modules`.
- **Điểm quyết định đưa vào release:** giá trị thực tế, mức hỗ trợ của vendor/runtime, compatibility khi nâng JDK, cost duy trì, phương án fallback nếu preview thay đổi.

Đừng bật `--enable-preview` một cách toàn cục cho mọi dự án chỉ để thử một ví dụ. Cấu hình riêng module/task và luôn xem **bytecode preview có thể gắn với release đích**, yêu cầu biên dịch lại khi nâng.

## 8. Java 23 thúc đẩy cả runtime và tính toàn vẹn của nền tảng

Hai JEP ít gây ấn tượng về cú pháp nhưng có ý nghĩa **kỹ thuật/vận hành**:

1. **JEP 474 — ZGC: Generational Mode by Default** thay đổi chế độ khi **chọn ZGC**, không phải thay thế default garbage collector của mọi Java application.
2. **JEP 471 — Deprecate the Memory-Access Methods in `sun.misc.Unsafe` for Removal** định hướng di trú khỏi những memory APIs nội bộ nguy hiểm sang APIs chuẩn.

### 8.1. ZGC generational theo mốc phát hành

ZGC là garbage collector hướng tới **thời gian dừng ứng dụng thấp**. Ở JDK 23, khi bật ZGC thì **generational mode** là mặc định theo JEP 474. Đến **JDK 24 (JEP 490)**, **non-generational ZGC mode bị loại bỏ**; không còn nhu cầu cố bật một chế độ ZGC cũ “để tương thích” trên JDK mới.

| Phát biểu | Chính xác? | Giải thích |
|---|---|---|
| “Java 23 đặt ZGC làm GC mặc định của tất cả ứng dụng.” | **Sai.** | Chỉ thay đổi **default mode của ZGC khi ZGC được chọn**. |
| “Generational ZGC tiếp tục có ích trên JDK 25/27.” | **Đúng.** | Dùng cho workload phù hợp sau khi đo pause/throughput/memory. |
| “Nên dùng `-XX:-ZGenerational` để quay về ZGC cũ.” | **Không.** | Non-generational mode đã bị loại bỏ; không đề xuất flag legacy. |
| “GC nhanh hơn trong một benchmark là lý do bật toàn hệ thống.” | **Không đủ.** | Cần đo GC pauses p99, heap occupancy, CPU, allocation rate và SLA thực. |

Ví dụ kiểm tra HotSpot runtime trong **môi trường thử**:

```bash
java -version
java -XX:+UseZGC -Xlog:gc* -version
```

Log cho biết JVM build/GC được chọn; nếu vendor/runtime/platform không hỗ trợ ZGC hoặc options cụ thể, lệnh có thể báo lỗi và cần đối chiếu tài liệu của **chính runtime**. **Không** kết luận ZGC luôn tốt hơn G1 hay Shenandoah; chọn GC theo workload, máy chủ, heap và mục tiêu latency.

### 8.2. Từ `sun.misc.Unsafe` memory access tới APIs có hợp đồng rõ

`sun.misc.Unsafe` từng được nhiều framework/runtime dùng để đọc/ghi memory hoặc tạo các hiệu ứng không qua kiểm tra type/bounds thường gặp. JEP 471 **đánh dấu các memory-access methods for removal**, không khuyến nghị thêm phụ thuộc mới.

**Phân loại ý định:**

| Trường hợp | API thay thế hiện hành cần xem | Ranh giới |
|---|---|---|
| Truy cập/atomic operations trên field/array Java | **`VarHandle`**, `Atomic*` hoặc cấu trúc đồng thời phù hợp. | Tuân thủ Java Memory Model; không suy từ bit-level read/write rằng thread-safe. |
| Cấp phát/truy cập off-heap memory | **Foreign Function & Memory (FFM) API**, `Arena`, `MemorySegment`, `ValueLayout`. | Quản lý lifetime, bounds, alignment; restricted native operations có chính sách quyền riêng. |
| Gọi native function | **FFM API** hoặc JNI theo kế hoạch hiện hành; kiểm soát native access. | ABI, lifetime, thread-safety và OS security vẫn phải kiểm thử. |
| Xử lý byte arrays/buffers | `ByteBuffer`, `VarHandle`, `MemorySegment` tùy nhu cầu. | Không tự giả định byte order/alignment. |

**Một ví dụ `VarHandle` hoàn chỉnh trên JDK 25+:**

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public final class VarHandleOverview {
    private static final VarHandle ARRAY_INT =
            MethodHandles.arrayElementVarHandle(int[].class);

    public static void main(String[] args) {
        int[] state = { 0 };

        boolean updated = (boolean) ARRAY_INT.compareAndSet(
                state, 0, 0, 1);
        int value = (int) ARRAY_INT.getVolatile(state, 0);

        System.out.println("CAS updated: " + updated);
        System.out.println("Value: " + value);
    }
}
```

```bash
javac --release 25 VarHandleOverview.java
java VarHandleOverview
```

Đầu ra:

```text
CAS updated: true
Value: 1
```

Ví dụ này minh họa atomic compare-and-set trên **một phần tử array Java**, **không** sử dụng off-heap memory. Đối với code production, cách dùng `AtomicInteger` hoặc `AtomicIntegerArray` có thể rõ ràng hơn khi không cần `VarHandle` cụ thể.

### 8.3. FFM API và native access — phân biệt hai vấn đề

**FFM API đã final từ JDK 22 (JEP 454)**, trước Java 23. Một vài phương thức bị đánh dấu **restricted** (gọi native function, reinterpret một số memory segments, v.v.) chịu chính sách **`--enable-native-access`** trên các JDK mới; đó là vấn đề **khác** với việc deprecate `sun.misc.Unsafe`. Không bật mọi native-access permission toàn cục chỉ để “sửa warning” khi bạn chưa xác định module/call site cần quyền.

**Không dùng API `Unsafe` chỉ để thao tác bit/int mà API chuẩn đã giải quyết.** Với thư viện binary compatibility cũ, tiến hành inventory bằng công cụ như `jdeps`/`jdeprscan` và nâng dependency, thay vì chỉ ẩn warnings trên toàn bộ CI.

## 9. Preview, incubator và `--release`: cách chạy đúng, không nhầm cờ

Đọc các tutorial Java 23 thường gặp các ví dụ yêu cầu `--enable-preview`. Với dự án triển khai hôm nay, có **ba nhóm hành vi khác nhau**:

| Nhóm | Ví dụ | Lệnh khi dùng đúng bản JDK | Có ổn định với mã biên dịch cho release khác không? |
|---|---|---|---|
| **Final standard API/language** | `///` Javadoc, Gatherers, Class-File API, `ScopedValue` ở JDK 25 | `javac --release 25 ...`, `java ...` | Có kỳ vọng tương thích theo Java SE/JDK public API và target/runtime phù hợp. |
| **Preview language/API** | Primitive patterns, `StructuredTaskScope` ở JDK 27 | `javac --enable-preview --release 27 ...` và `java --enable-preview ...` | **Không** hứa binary/source preview tương thích qua các JDK. |
| **Incubator module** | `jdk.incubator.vector` | `javac --add-modules jdk.incubator.vector ...` và `java --add-modules jdk.incubator.vector ...` | API/module có thể thay đổi hoặc không hiện diện ở một runtime khác. |

**Cú pháp preview đúng cho JDK 27:**

```bash
java -version
javac --version
javac --enable-preview --release 27 PrimitivePatternPreview.java
java --enable-preview PrimitivePatternPreview
```

**Cú pháp stable API JDK 25:**

```bash
javac --release 25 GathererOverview.java
java GathererOverview
```

### 9.1. Những lỗi dễ gặp

- **`javac --enable-preview --release 23` bằng JDK 27:** không phải cách hợp lệ để kích hoạt preview **của phiên bản cũ**. Preview của một compiler chỉ được hỗ trợ đối với **release hiện tại** của compiler ấy.
- **`javac --release 23` bằng JDK 27:** có thể dùng để biên dịch **cú pháp/API đã final trước hoặc ở Java 23** tùy compiler, nhưng **không** tạo quyền dùng Stream Gatherers/Class-File API đã final ở 24, hay các preview cũ đã thay đổi.
- **`java --enable-preview` mà không `--release`/`-source` phù hợp ở compile:** không tự làm cho cú pháp Java 23 preview biến thành cú pháp mới.
- **Dùng JDK 25 biên dịch preview 25 rồi chạy trên JDK 27:** preview classfile có **giới hạn release**; không cam kết JVM 27 sẽ nạp thành công. Cần **recompile/retest** với preview JDK 27 và API hiện hành.
- **`--add-modules jdk.incubator.vector` trên JDK không có module:** không thể biến một module không tồn tại thành public API bằng flags.
- **Dùng `-Xlint:-preview` để giấu cảnh báo:** không biến preview thành tính năng final hay đảm bảo compatibility lâu dài.

### 9.2. Mục đích của `--release`

`javac --release N` ràng buộc:

1. **Cú pháp/ngôn ngữ** phù hợp bản phát hành N.
2. **JDK public APIs** được phép tham chiếu trong release N.
3. **Target classfile version** tương ứng N.

Tuy nhiên `--release N` **không đóng gói runtime** trong JAR, **không tự cung cấp dependency** và **không khóa behavior của mọi dữ liệu JVM** (Unicode data, GC implementation, timezone updates, TLS defaults, v.v.) khi sau này chạy trên JDK khác. Ví dụ, `--release 25` không tự đưa `Gatherers` vào JDK 21: app vẫn yêu cầu **runtime đủ mới**.

**Chiến lược đúng:** công bố rõ `minimum runtime version`, kiểm tra trong CI, có startup checks khi cần, và triển khai bundled runtime hoặc runtime đã được quản lý. Dùng `--release` để giảm vô tình tham chiếu APIs quá mới, **không** dùng nó thay kế hoạch kiểm thử runtime.

### 9.3. Dependency đã dùng preview có ảnh hưởng app dù app không tự viết preview?

**Có thể.** Một thư viện đã được biên dịch bằng preview release không tương thích với runtime đích có thể khiến ứng dụng lỗi **`UnsupportedClassVersionError`** hoặc lỗi API khi nạp class. Vì vậy trước nâng JDK cần kiểm tra **binary artifacts của cả dependencies**, không chỉ `pom.xml`/`build.gradle` của app. Nếu một dependency yêu cầu preview cũ không còn hỗ trợ, hãy **nâng phiên bản dependency** hoặc chọn bản API final thay thế, không tìm cờ magic để duy trì mọi binary preview mãi mãi.

## 10. Định hướng nâng cấp từ Java 21/23 lên JDK 25 LTS

Java 23 có ích như **bản đồ thay đổi**, nhưng để nâng một dịch vụ thật nên lập kế hoạch theo **rủi ro và hợp đồng runtime**, không ghép tùy ý mọi JEP vào cùng một commit.

### 10.1. Khảo sát ban đầu

Trong **repository của ứng dụng cần di trú** (không phải repository của tài liệu bài học), có thể chạy:

```bash
java -version
javac -version
mvn -version
# Hoặc:
gradle --version

# Với JAR ứng dụng đã được build:
jdeps --jdk-internals app.jar
jdeprscan --for-removal app.jar
```

`jdeps --jdk-internals` giúp phát hiện một số tham chiếu đến **JDK internal APIs** (ví dụ `sun.misc.Unsafe`); `jdeprscan --for-removal` tìm API bị deprecated for removal. **Không coi kết quả quét là toàn bộ sự thật**: reflection, dynamically generated bytecode, native libraries, plugins và cấu hình launcher có thể không hiện đầy đủ trong static analysis.

**Phân biệt khác nhau giữa “tìm API cũ” và “được phép sửa”:** có thư viện bên thứ ba bạn không sở hữu, cần nâng dependency chính thức thay vì patch JAR. Mã gọi API final mới phải nằm trong source set được biên dịch target/runtime phù hợp.

### 10.2. Trình tự nâng cấp ít rủi ro

| Giai đoạn | Việc làm | Điều kiện thông qua |
|---|---|---|
| **A. Kiểm kê** | Ghi JDK vendor/build, framework, dependencies, GC flags, agents, native DLL/SO, modules. | Có baseline hiện trạng và danh sách rủi ro. |
| **B. Nâng toolchain** | Chọn **JDK 25 LTS**, cập nhật Maven/Gradle/IDE/test runner/plugin cho Java 25. | CI có thể compile và chạy unit tests. |
| **C. Sửa lỗi compatibility** | Cập nhật dependencies, bỏ flags removed/unsupported, giảm `Unsafe`/internal API. | Không cần bỏ qua warning quan trọng để build. |
| **D. Ổn định runtime** | Thử GC, TLS, encoding, Unicode, OS/container, filesystem, network. | Integration/security tests pass. |
| **E. Ứng dụng feature final có giá trị** | Từng bước dùng Javadoc Markdown, Gatherers, Class-File API, ScopedValue, module imports. | Tính dễ đọc/hiệu quả được chứng minh bằng review/tests. |
| **F. Preview PoC** | Tách Structured Concurrency/primitive patterns/vector experiment. | Đánh giá lợi ích & chi phí; không phá minimum runtime promise. |
| **G. Triển khai** | Canary/rolling update, logs/metrics, rollback plan, patch cadence. | SLO và security baseline ổn định. |

**Không đồng thời đổi JDK, GC, DB driver, serialization và validation framework** nếu có thể tách: khi xảy ra regression, sẽ khó phân biệt nguyên nhân. Có thể gom thay đổi cần thiết để tương thích JDK, nhưng phải lưu rõ baseline/test coverage và rollback.

### 10.3. Tại sao không cần chạy production Java 23 để “đi qua bước 23”?

Không có quy tắc Java bắt buộc phải **deploy tuần tự 21 → 22 → 23 → 24 → 25**. Thông thường bạn có thể **nâng trực tiếp từ một LTS sang LTS kế tiếp** nếu toolchain và dependencies hỗ trợ, rồi kiểm thử đủ. Các JEP trung gian giải thích **tại sao API hiện tại có hình dạng đó**, không phải các bước upgrade runtime bắt buộc.

**Nhưng vẫn phải xem migration guides của từng release**, vì các thay đổi runtime có thể tích lũy: removal/deprecation, encapsulation, security defaults, garbage collection, font/Unicode data, native access, classfile format, compiler warnings, launcher options, v.v. Không deploy chéo nhiều phiên bản rồi chỉ test “Hello World”.

### 10.4. Một ví dụ hướng quyết định

Giả sử doanh nghiệp có dịch vụ chạy **JDK 21 LTS** với:

- Java Streams để xử lý log batches.
- Một bytecode instrumentation tool phụ thuộc thư viện bytecode cũ.
- Code dùng `ThreadLocal` để lưu correlation ID.
- P99 latency có vấn đề do GC pauses.

**Lộ trình có cơ sở:**

1. Nâng runtime lên **JDK 25 LTS** sau khi framework/agents tương thích, giữ behavior cũ.
2. Thử `Gatherers.windowFixed` ở **một luồng dữ liệu cụ thể**, so memory/throughput với implementation hiện tại.
3. Đánh giá `java.lang.classfile` cho **tool nội bộ** nếu giảm được dependency/chi phí bảo trì; không nhất thiết rewrite mọi ASM-based tool nếu chúng hoạt động tốt và được hỗ trợ.
4. Dùng `ScopedValue` cho context **bất biến được truyền theo dynamic scope**, nhưng vẫn đánh giá `ThreadLocal` dùng cho state/legacy frameworks; không thay mọi ThreadLocal cơ học.
5. Đo **G1 vs ZGC** trên workload/heap thực, không đổi GC chỉ vì Java 23 có JEP 474.
6. Structured Concurrency/primitive pattern preview trong **branch riêng**, chỉ đưa vào khi chấp nhận rủi ro/bằng chứng phù hợp.

Điểm chính của bài không phải “phải dùng toàn bộ JEP”, mà là **chọn đúng công cụ đã chín và giải quyết vấn đề thật**.

## 11. Khi nào nên học, thử và đưa vào sản phẩm?

### 11.1. Ma trận giá trị–rủi ro

| Nhóm | Tính năng tiêu biểu | Mức thay đổi mã | Rủi ro phiên bản | Gợi ý |
|---|---|---|---|---|
| **Giá trị nhanh, ổn định** | `///` Markdown Javadoc | Thấp | Thấp từ JDK 23+ | Áp dụng cho docs của thư viện mới; cập nhật tool Javadoc/IDE. |
| **Đã final, lợi ích có điều kiện** | Stream Gatherers | Vừa | Thấp trên JDK 24+ | Áp dụng khi cần stream intermediate operations mới, đo memory. |
| **Đã final, công cụ chuyên sâu** | Class-File API | Vừa/cao | Thấp với public API hiện hành, nhưng bytecode domain phức tạp | Dùng cho tooling/transform khi đủ coverage. |
| **Đã final, giúp readability** | Module imports, compact sources, constructor bodies | Thấp/vừa | Thấp JDK 25+ | Dùng theo style guide, tránh áp dụng tùy tiện. |
| **Đã final, hỗ trợ context** | ScopedValue | Vừa | Thấp JDK 25+ | Phù hợp context chỉ đọc theo dynamic scope. |
| **Preview, API còn thay đổi** | Primitive patterns | Có thể thấp | **Cao** | PoC JDK 27, hạn chế đưa vào thư viện cần binary stability. |
| **Preview, kiến trúc concurrency** | StructuredTaskScope | Vừa/cao | **Cao** vì API/exception đã thay đổi | PoC có kiểm thử cancellation/timeout, tính chi phí nâng JDK. |
| **Incubator, tối ưu hiệu năng** | Vector API | Cao | **Cao** và phụ thuộc CPU | Dùng khi có benchmark thật và chấp nhận module incubator. |
| **Runtime tuning** | ZGC generational | Hầu như không sửa source | Trung bình về tài nguyên/tuning | A/B theo SLO, heap/RSS và throughput. |
| **Di trú bắt buộc về lâu dài** | Tránh `sun.misc.Unsafe` memory methods | Có thể cao | Cao nếu trì hoãn | Nâng framework/deps và dùng APIs chuẩn. |

### 11.2. Một rubric ngắn cho quyết định kỹ thuật

Trước khi chọn một feature, ghi rõ:

1. **Vấn đề hiện tại là gì?** (Mã lặp, khó viết docs, latency, memory safety, bytecode compatibility, context propagation...)
2. **Feature đang ở trạng thái gì trên JDK sản xuất?** (final/preview/incubator/removed)
3. **Minimum Java version của product/library là bao nhiêu?**
4. **Cần compiler/runtime flags nào?** Có ảnh hưởng container/IDE/test runner/CI không?
5. **Có cách stable đơn giản hơn không?** (ví dụ range check thay primitive pattern preview)
6. **Cách đo/kiểm thử giá trị và rủi ro?** Có negative tests, upgrade tests, rollback strategy không?

**Khuyến nghị:** Với dự án Java 25 LTS mới, ưu tiên **những API đã final**. Preview/incubator có giá trị cho học tập và cải tiến sản phẩm có kiểm soát, nhưng **không nên biến một ví dụ nghiên cứu thành dependency production không có kế hoạch nâng cấp**.

## 12. Những hiểu nhầm và kiến thức Java 23 không nên áp dụng nguyên trạng

Java phát triển theo nhiều tuyến song song, nên một hướng dẫn “Java 23 new features” xuất bản năm 2024 có thể đã **lỗi thời về trạng thái** chứ không hoàn toàn sai về ý tưởng.

| Hiểu nhầm | Điều đúng ở thời điểm hiện nay | Hành động |
|---|---|---|
| “Java 23 là LTS kế tiếp sau Java 21.” | **Không.** Java 23 là feature release; **Java 25 là LTS**. | Chọn baseline từ chính sách hỗ trợ vendor/LTS, không chọn chỉ theo tutorial. |
| “Cả 12 JEP Java 23 đều final.” | **Sai.** Nhiều JEP preview/incubator và có JEP là deprecation/GC. | Gắn nhãn trạng thái cho từng tính năng. |
| “Gatherers luôn cần `--enable-preview`.” | **Không còn đúng trên JDK 24+.** JEP 485 đã final. | Dùng `Stream.gather`/`Gatherers` final, bỏ preview flag không cần thiết. |
| “Class-File API là thư viện preview thử nghiệm mãi.” | **Đã final từ JDK 24.** | Dùng public `java.lang.classfile` APIs, có tests với classfile versions/attributes. |
| “`ScopedValue` vẫn preview vì Java 23 preview.” | **Đã final từ JDK 25.** | Dùng stable API, kiểm tra scope/immutability/authorization. |
| “StructuredTaskScope ở Java 27 dùng y nguyên `ShutdownOnFailure` của Java 23.” | **API preview đã thiết kế lại.** JDK 27 dùng `StructuredTaskScope.open`/Joiner. | Đọc Javadoc/JEP 533 và biên dịch riêng JDK 27. |
| “Primitive patterns đã final vì preview tới lần thứ năm.” | **Chưa:** vẫn preview trên JDK 27. | Chỉ dùng khi chấp nhận preview, có fallback với code stable. |
| “Vector API nằm ở `jdk.incubator` là API production lâu dài theo nghĩa Java SE final.” | **Chưa có lời hứa final.** | Benchmark/cô lập module phụ thuộc, đánh giá khả năng nâng JDK. |
| “GC mặc định của Java 23 là ZGC.” | **Sai.** JEP 474 đặt **generational mode làm mặc định khi chọn ZGC**. | Theo dõi GC mà runtime thực dùng, không suy từ JEP title. |
| “Vẫn cần chọn non-generational ZGC cho ứng dụng cũ.” | **Không.** Chế độ này đã bị loại ở JDK 24. | Bỏ flags/assumptions legacy và đo lại trên GC hiện hành. |
| “`sun.misc.Unsafe` sẽ được dùng mãi vì vẫn compile được.” | **Sai lầm bảo trì.** Memory-access methods bị deprecated for removal. | Di trú `VarHandle`/FFM hoặc nâng dependencies. |
| “String Templates là tính năng Java 23 có thể dùng như ví dụ chuẩn.” | **Không.** Tính năng preview JDK 21/22 **đã bị rút lại trước Java 23**. | Không dùng `STR."..."` hay string-template processors cũ làm kiến thức hiện hành. |
| “Java 23 không có Stream Gatherers final nên cần quay lại code preview 23.” | **Không cần.** | Nâng minimum runtime nếu muốn API final; không backport classfile preview một cách ngẫu nhiên. |
| “Biên dịch `--release 25` thì app tự mang JDK 25 chạy mọi nơi.” | **Không.** Nó chỉ giới hạn compiler/API/classfile target. | Quản lý runtime deployment hoặc đóng gói runtime riêng. |
| “`--enable-preview` sẽ bật lại tính năng đã withdrawn/removed.” | **Không.** Preview flag chỉ bật feature preview có trong JDK đang dùng. | Chọn API đã được hỗ trợ; không tìm cờ để khôi phục String Templates cũ. |

### 12.1. String Templates: ví dụ rõ nhất rằng preview không phải cam kết final

**JEP 430** (JDK 21) và **JEP 459** (JDK 22) từng preview **String Templates**. Một số tutorial cũ có dạng:

```java
// CÚ PHÁP PREVIEW ĐÃ BỊ RÚT LẠI, CHỈ ĐỂ NHẬN DIỆN KHI AUDIT:
// String line = STR."Hello \{name}";
```

Oracle Language Changes xác nhận **JEP 465 dự định re-preview ở JDK 23 nhưng đã bị rút lại**. **JDK 23 không phát hành tính năng này**, và trên JDK 25/27 không nên xem `STR` là cơ chế template chuẩn có thể bật lại bằng một flag.

**Cách hiện hành theo nhu cầu:**

- Ghép chuỗi đơn giản: `String.format`, string concatenation hoặc `StringBuilder` khi phù hợp.
- Sinh HTML/XML/JSON: dùng **encoder/serializer/template engine** kiểm soát escaping đúng định dạng, **không** nối chuỗi tùy ý từ untrusted input.
- SQL có tham số: dùng **`PreparedStatement`/bind parameters**, không string interpolation trực tiếp.
- Log có cấu trúc: dùng logging API/structured fields, không gộp secrets vào string.

**Bài học thiết kế:** ngay cả preview được quảng bá rộng vẫn có thể **thay đổi hoặc bị rút** sau phản hồi cộng đồng. Đây là lý do cần phân biệt API final với PoC.

### 12.2. Đừng nhầm tính năng mới, chính sách loại bỏ và cải tiến vận hành

JEP 467 làm tài liệu API **dễ viết hơn**; JEP 471 hướng tới **giảm rủi ro truy cập memory không an toàn**; JEP 474 thay đổi **GC mode mặc định khi chọn collector**. Chúng đều thuộc Java 23 nhưng phục vụ **ba mục tiêu khác nhau**. Không đánh giá toàn bộ bản phát hành chỉ qua số lượng cú pháp Java mới.

### 12.3. Cẩn trọng với tài liệu “Java 23 code” khi dùng JDK 25+

Một số mã Java 23 dựa vào:

- Package/class **preview có signature đã thay đổi**.
- `java.io.IO` theo một preview của chương trình compact source; ở JDK 25 class final là **`java.lang.IO`** và phương thức tĩnh **không tự nhập vào scope** như giai đoạn thử nghiệm.
- `StructuredTaskScope.ShutdownOnFailure` không còn là cách tiếp cận mới của JDK 25/27.
- GC options không còn được hỗ trợ sau khi loại non-generational ZGC.

**Cách đọc tutorial đúng:** giữ lại **ý tưởng** (giảm boilerplate, structured lifecycle, immutable context, SIMD, bytecode API...), nhưng **xác nhận cú pháp và cờ chạy bằng tài liệu JDK đích**.

## 13. CI và kiểm thử: tách ổn định khỏi thử nghiệm

### 13.1. Ba pipeline khác nhau

```text
                    Cùng repository source
                             |
           +-----------------+-------------------+
           |                 |                   |
           v                 v                   v
   LTS production        API docs job        Experimental PoC
       JDK 25               JDK 25                JDK 27
       (final)              (javadoc)       (--enable-preview)
           |                 |                   |
           |         Markdown /// check          +--> Vector incubator
           |                 |                         (--add-modules)
           v                 v                   v
    Unit/integration      HTML/doclint        PoC/test/benchmark
           |                 |                   |
           +-------+---------+                   |
                   v                             v
             Release gates                 Không publish mặc định
```

**Đây là mô hình gợi ý, không bắt buộc mọi đội có ba hệ thống CI riêng.** Một CI có thể tổ chức ba **jobs/stages** với toolchain được pin. Quan trọng là không để một flag thử nghiệm **âm thầm lan vào** bản build production chỉ vì test PoC nằm cùng source tree.

### 13.2. Ma trận kiểm thử bản Java

| Job | Compiler/runtime | Đầu vào tiêu biểu | Điều kiện đạt |
|---|---|---|---|
| **Docs** | JDK 25 | `ReportStats.java` | `javadoc` tạo HTML, `///` Markdown render đúng, links/tags không lỗi. |
| **Final library API** | JDK 25 | `GathererOverview.java` | Window/prefix outputs đúng, không cần `--enable-preview`. |
| **Bytecode tooling** | JDK 25 | `ClassFileOverview.java` + class hợp lệ | `ClassFile.of().parse` đọc class đúng, biết version, không ghi hỏng bytecode. |
| **Final language** | JDK 25 | `ModuleImportDemo`, `HelloModern`, `ConstructorValidation` | Biên dịch/chạy không có preview flag. |
| **Context API** | JDK 25 | `ScopedContextDemo` | Binding được thu hồi khi scope kết thúc. |
| **Native/internal API audit** | JDK 25 | `jdeps`/`jdeprscan` trên app JAR | Các tham chiếu nội bộ/deprecated được phân loại và có kế hoạch sửa. |
| **Performance GC** | JDK 25 production-equivalent | Workload thật | Có p95/p99/CPU/heap/error rate trước và sau chọn GC, không chỉ throughput tổng. |
| **Preview language** | JDK 27 | `PrimitivePatternPreview.java` | Build với preview JDK 27, output đúng, không trộn binary release. |
| **Preview concurrency** | JDK 27 | `ScopedTasksPreview.java` | `fork/join/get/close` đúng, test cancellation/error nếu mở rộng. |
| **Vector experiment** | JDK 27 + incubator module | SIMD benchmark | Correctness giống scalar, benchmark nhiều CPU/data sizes, không tuyên bố thắng từ một mẫu. |

### 13.3. Kiểm tra phiên bản công cụ trước khi chạy

```bash
java -version
javac -version
javadoc --version

# Danh sách module có sẵn ở runtime, gồm incubator nếu được phân phối:
java --list-modules
```

**Không suy từ tên `JAVA_HOME` mà bỏ qua `java -version`**: PATH/IDE/test runner/container entrypoint có thể chọn JDK khác. Để build reproducible hơn, pin **vendor/build**, dependency versions, flags, OS image và tham chiếu commit; không chỉ pin major version.

### 13.4. Các kiểm thử âm tính đáng có

1. Build JDK 25 **không có preview** vẫn thành công với mọi source **đã final**.
2. Code primitive pattern preview trên JDK 27 **không được vô tình đưa** vào artifact cần Java 25 runtime.
3. Dependency/module không có `jdk.incubator.vector` phải có **fallback** hoặc được **loại khỏi cấu hình sản xuất**, không crash bất ngờ.
4. `javadoc` không phát hiện links tới API không tồn tại hoặc ví dụ mô tả sai; dùng doclint/review output.
5. `ClassFile` parsing trên bytecode malformed hoặc phiên bản không được hỗ trợ **fail có kiểm soát**, không bỏ qua exception rồi nạp class hỏng.
6. Gatherer custom/parallel pipelines có tests cho ordering, empty input, short-circuit và resource consumption khi phù hợp.
7. Các native/`Unsafe` usages không bị “sửa” bằng cách tắt toàn bộ cảnh báo; audit chạy trên đúng ứng dụng và các libraries được phân phối.
8. GC option không còn tồn tại phải được phát hiện khi JVM startup, thay vì chỉ đến production mới thấy JVM không chạy.

### 13.5. Đo hiệu năng khi nào?

Đối với Gatherers/Vector/ZGC, **benchmark phải tách khỏi unit tests chức năng**:

- **Đầu vào đại diện**: kích thước dữ liệu, mức phân bổ, patterns thực của người dùng.
- **Warm-up và nhiều lần đo**: tránh nhìn một lần cold start rồi kết luận.
- **Tài nguyên**: CPU model, core count, memory, heap options, GC logs, JDK vendor/build.
- **Chỉ số**: latency p50/p95/p99, throughput, allocations, RSS, GC pause, backend errors.
- **Cách lặp lại**: lưu code, input, flags và cấu hình; nêu cả **giới hạn của phép đo**.

Một Stream pipeline viết ngắn hơn nhờ Gatherers **không tự động nhanh hơn** một vòng lặp đã tối ưu. Một chương trình SIMD viết bằng Vector API **không chắc nhanh hơn** scalar trên workload nhỏ. Generational ZGC **không là lựa chọn tốt nhất cho mọi heap**. Hãy đo và lý giải.

## 14. Lộ trình thực hành định hướng: từ một bản Java 23 tới JDK 25/27

Mục tiêu của loạt bài tập này **không** phải chạy tất cả những tính năng Java 23 preview trên một máy Java 23 cũ. Thay vào đó, người học sẽ **nhận diện ý tưởng tại JDK 23**, sử dụng **API final khi có** và thử nghiệm **những API còn preview** trong môi trường tách biệt.

### Bài tập A — Viết và xuất bản Javadoc Markdown

**Đầu vào:** `ReportStats.java` ở mục 4.

**Các bước:**

1. Chọn **JDK 25 LTS**, kiểm tra `java/javac/javadoc` từ cùng một JDK.
2. Biên dịch `ReportStats.java` với `--release 25`, chạy test cho tổng dương và đầu vào lỗi.
3. Sinh HTML bằng `javadoc -encoding UTF-8 -charset UTF-8 -d api-docs ReportStats.java`.
4. Mở HTML và kiểm tra link `java.util.List`, headings, code fences, bullet list, `@param`/`@return`/`@throws`.
5. Cố tình viết một Javadoc link sai trong bản thí nghiệm và quan sát phản hồi của doclint; sửa lại trước khi commit.

**Nghiệm thu:** docs có cấu trúc Markdown đúng và **không phải bật preview**. Giải thích được vì sao `///` là **tính năng được giới thiệu chính thức từ JDK 23**.

### Bài tập B — Stream Gatherers final từ JDK 24

**Đầu vào:** luồng `1,2,3,4,5,6,7` và `GathererOverview.java`.

**Nhiệm vụ:**

1. Dùng `Gatherers.windowFixed(3)` tạo các nhóm.
2. Đổi `windowFixed(3)` thành `windowSliding(3)` và so output.
3. Đặt lại input rỗng và input ngắn hơn window size.
4. Dùng `Gatherers.scan` tạo tổng tích lũy và kiểm tra từng bước.
5. Viết một phiên bản bằng vòng lặp đơn giản và so sánh độ dễ đọc/test coverage.

**Nghiệm thu:** code chạy JDK 25 **không cần preview**; đầu ra đúng; người học phân biệt **intermediate gather** với **terminal collect**.

### Bài tập C — Phân tích class file bằng API public

**Đầu vào:** `ReportStats.class` và `ClassFileOverview.java`.

**Nhiệm vụ:**

1. Biên dịch một class `--release 25`, đọc tên/major version/method count.
2. Biên dịch lại class `--release 21` từ source có cú pháp tương thích Java 21; so major version.
3. Thử đưa file bytecode hỏng vào parser trong môi trường test và xác định exception.
4. Giải thích vì sao **không nên write lại classfile** chỉ sau khi parse được mà chưa hiểu attributes/verifier.

**Nghiệm thu:** hiểu sự khác nhau giữa **source compatibility**, **binary classfile version** và **runtime compatibility**. Với một JDK 25 compiler, classfile version **65** là target Java 21, **69** là target Java 25.

### Bài tập D — Chọn stable hay preview

Có một service có hai yêu cầu: phân loại số `int` theo `byte` range và fan-out tới hai backend.

- **Thiết kế stable JDK 25:** dùng kiểm tra range tường minh; dùng `ExecutorService`/`Future` và virtual threads (nếu phù hợp), quản lý cancellation/cleanup tự viết.
- **PoC preview JDK 27:** dùng `case byte b` và `StructuredTaskScope.open`, cùng tập test success/error/timeout.

**Câu hỏi:** nếu một thư viện public phải hỗ trợ nhiều bản LTS, bạn chọn cách nào, vì sao? Cần chi phí gì nếu chọn preview? Không đánh giá theo số dòng code ngắn hơn mà bỏ qua support policy.

### Bài tập E — Vector và ZGC: kỹ thuật đo thay vì đoán

Chọn một workload **có thể tái lập**, ví dụ cộng hai arrays số nguyên lớn hoặc xử lý batches trong service:

1. Có **scalar baseline** đúng về kết quả.
2. Thử Vector API trên JDK 27 nếu team chấp nhận incubator, ghi `--add-modules jdk.incubator.vector`.
3. Đối chiếu ít nhất hai kích thước input, warm-up và nhiều lần đo.
4. Với service backend, thử G1 và ZGC trên cùng workload/heap có kiểm soát, đo p95/p99, throughput, CPU, RSS.
5. Không dùng non-generational ZGC flags đã loại bỏ.

**Nghiệm thu:** có báo cáo định lượng và môi trường, không chỉ khẳng định “Java 23 tăng hiệu năng”.

### Bài tập F — Đánh giá công cụ/phụ thuộc hiện có

Giả sử một artifact có `sun.misc.Unsafe`, một bản thư viện đang dùng class-file parsing private API, và một tài liệu `String Templates` từ Java 22.

Hãy phân nhóm:

| Phụ thuộc | Mức độ | Hướng xử lý |
|---|---|---|
| `sun.misc.Unsafe` memory-access methods | API deprecated for removal; rủi ro nâng cấp | Tìm call sites/dependencies, ưu tiên bản có VarHandle/FFM/official support. |
| Bytecode parser phụ thuộc JDK internals | Rủi ro nếu JDK thay đổi implementation | Đánh giá Class-File API final từ JDK 24 hoặc thư viện public được bảo trì. |
| String Templates syntax | Preview đã withdrawn | Dùng APIs string/templating/serialization đang hỗ trợ, không bật preview cố khôi phục. |

**Nghiệm thu:** không gây regression do xóa code vô tội vạ; có kế hoạch nâng dependencies và tests.

## 15. Câu hỏi ôn tập và từ khóa cần nhớ

### 15.1. Câu hỏi tự kiểm tra

1. Java 23 phát hành vào ngày nào? Nó có phải LTS không? LTS tiếp theo sau Java 21 là bản nào?
2. Vì sao có **12 JEP** không có nghĩa là có **12 API final hoàn toàn mới**?
3. Tính năng nào được chuẩn hóa **ngay ở Java 23** và sử dụng cú pháp `///`?
4. Java 23 `Stream Gatherers`/`Class-File API` đang ở preview thứ mấy? Được final ở bản nào?
5. `Gatherers.windowFixed(3)` có tự biến một Stream thành distributed data processing system không?
6. `ClassFile.of().parse` khác bytecode transformation về rủi ro như thế nào?
7. `import module java.base;` đã final ở JDK nào? Có thay `requires java.base;` ở `module-info.java` không?
8. “Implicitly declared classes” ở Java 23 đã tiến hóa thành tên tính năng nào ở Java 25?
9. `IO.println` ở Java 25 thuộc package nào? Vì sao các tutorial `java.io.IO` ở giai đoạn preview cần được cập nhật?
10. Flexible Constructor Bodies được final ở JDK nào? Trước `super(...)` có thể tùy ý truy cập `this` không?
11. `ScopedValue` ở Java 23 có trạng thái nào và final ở phiên bản nào?
12. `StructuredTaskScope.ShutdownOnFailure` từ Java 23 có còn là cách viết cập nhật cho JDK 27 không?
13. Primitive type patterns trên JDK 27 đã final chưa? Cần compiler/runtime flags nào?
14. Vector API trên JDK 27 là **incubator** hay **preview**? Cách chọn module khác `--enable-preview` thế nào?
15. Java 23 có biến ZGC thành collector mặc định toàn JVM không? Non-generational ZGC còn có trên JDK 25 không?
16. JEP 471 khuyên nhà phát triển tránh loại method nào? Đề xuất hai nhóm APIs thay thế.
17. String Templates có được phát hành trong JDK 23 không? Vì sao không nên hướng dẫn dùng `STR` như tính năng đang có?
18. Khi biên dịch `javac --release 25`, Java runtime 21 có tự chạy được class dùng `Gatherers` không?
19. Có cần bật `--enable-preview` cho Javadoc Markdown trên JDK 25 không?
20. Vì sao một team có thể **nâng trực tiếp JDK 21 LTS lên 25 LTS** mà không deploy JDK 22/23/24 từng bước?
21. Một bài benchmark Vector API thắng trong một lần chạy có đủ cơ sở chọn công nghệ không? Vì sao?
22. Với mã Java 23 preview, tại sao phải **đọc JEP/Javadoc JDK đích** trước khi chuyển lên 27?
23. Khi `jdeps --jdk-internals` không thấy `Unsafe`, có thể chắc chắn mọi dependency động đã sạch không?
24. Vì sao `Structured Concurrency` và `ScopedValue`, dù hay được dùng cùng nhau, lại có **trạng thái ổn định khác nhau** trên JDK 27?

### 15.2. Đáp án rút gọn

| Câu | Đáp án trọng tâm |
|---|---|
| 1–3 | **17/09/2024**, Java 23 không LTS; Java 25 LTS; **JEP 467 Javadoc Markdown** final ở Java 23. |
| 4–6 | Gatherers/Class-File đều **second preview** ở 23, **final ở 24**; gather != distributed stream processing; parse != transform. |
| 7–10 | Module imports **JEP 511**, compact sources **JEP 512**, flexible constructor bodies **JEP 513** đều final JDK 25; `java.lang.IO`; early construction restrictions vẫn có. |
| 11–12 | `ScopedValue` final **JDK 25**; `StructuredTaskScope` **vẫn preview JDK 27**, API đã khác thời JDK 23. |
| 13–14 | Primitive patterns **preview JEP 532**, `--enable-preview`; Vector **incubator JEP 537**, `--add-modules jdk.incubator.vector`. |
| 15–17 | Chỉ ZGC **generational mode default khi chọn ZGC**; non-gen removed; `Unsafe` memory access deprecated; String Templates withdrawn trước 23. |
| 18–20 | `--release` không đóng gói runtime; Markdown final không cần preview; có thể nâng **trực tiếp LTS → LTS** khi kiểm thử/migration đạt. |
| 21–24 | Cần benchmark đúng, verify static/dynamic dependencies, đọc preview JEP theo release, không gộp trạng thái `ScopedValue` và `StructuredTaskScope`. |

### 15.3. Từ điển tối giản

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| **Feature release** | Bản JDK phát hành theo chu kỳ phát triển thường xuyên, có thể chứa final/preview/incubator/runtime changes. |
| **LTS** | Long-Term Support: vòng hỗ trợ dài tùy vendor/contract, phù hợp làm baseline production. |
| **JEP** | JDK Enhancement Proposal: đề xuất cải tiến JDK; có thể là language/API/tooling/runtime/integrity. |
| **Final/Permanent** | Tính năng đã được chuẩn hóa trong release và không cần preview flag. |
| **Preview** | Cú pháp/API để thử nghiệm, cần bật `--enable-preview`, có thể thay đổi ở JDK kế tiếp. |
| **Incubator** | Module/API đang thử nghiệm (ví dụ `jdk.incubator.vector`), không có cam kết final. |
| **Javadoc doclet** | Thành phần của công cụ `javadoc` biến documentation comments thành output như HTML. |
| **Gatherer** | Thành phần tạo intermediate operation cho Stream pipeline. |
| **Classfile** | Định dạng bytecode `.class` theo JVM Specification, có major/minor version. |
| **JPMS** | Java Platform Module System: tổ chức modules/packages, readability và exports/opens. |
| **Scoped binding** | Giá trị gắn với một phạm vi gọi động, được thu hồi/khôi phục khi scope kết thúc. |
| **Structured task lifecycle** | Các subtasks sinh bởi scope có owner, join/close/cancellation được quản lý. |
| **Garbage collector** | Thành phần quản lý bộ nhớ heap; được chọn/điều chỉnh theo workload và runtime. |
| **Deprecation for removal** | Tín hiệu API dự kiến bị loại bỏ trong tương lai; cần có kế hoạch di trú. |

**Mẹo nhớ:** hãy gán cho mỗi ý tưởng Java 23 **hai nhãn**: **“ở Java 23 là gì?”** và **“ở JDK chạy production hiện nay là gì?”**. Không trả lời câu hỏi thứ hai chỉ bằng số JEP/cú pháp từ một bài blog cũ.

## 16. Nguồn chính thức để kiểm chứng và tiếp tục học

### Bản phát hành Java 23 và lộ trình Java hiện đại

- [Oracle — JDK 23 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/23all-relnotes.html): ngày phát hành 17/09/2024, 12 JEPs cùng các thay đổi runtime, tooling, libraries.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/): tập hợp enhancements của bản phát hành JDK 23.
- [Oracle — Java 23 Language Changes by Release](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): các lần preview của primitive patterns, module imports, flexible constructors, implicit classes và việc **String Templates bị rút khỏi JDK 23**.
- [Oracle — Java 27 Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): mốc chính thức của module imports, compact source files, flexible constructors và trạng thái primitive patterns ở JDK 27.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): preview/concurrency, **Vector API (Twelfth Incubator, JEP 537)** và các cải tiến runtime.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): phân biệt vòng hỗ trợ LTS/non-LTS; lịch hỗ trợ phụ thuộc vendor và điều khoản.

### Các JEP thuộc chính Java 23

| JEP | Tài liệu OpenJDK | Vì sao nên đọc |
|---|---|---|
| **455** | [Primitive Types in Patterns, `instanceof`, and `switch` (Preview)](https://openjdk.org/jeps/455) | Mốc khởi đầu của syntax preview primitive patterns. |
| **466** | [Class-File API (Second Preview)](https://openjdk.org/jeps/466) | Lý do thiết kế API bytecode công khai. |
| **467** | [Markdown Documentation Comments](https://openjdk.org/jeps/467) | Tính năng final nổi bật của Java 23; `///`. |
| **469** | [Vector API (Eighth Incubator)](https://openjdk.org/jeps/469) | SIMD, vector species và module incubator. |
| **471** | [Deprecate Memory-Access Methods in `sun.misc.Unsafe` for Removal](https://openjdk.org/jeps/471) | Chiến lược giảm phụ thuộc APIs memory nguy hiểm. |
| **473** | [Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) | Lịch sử intermediate stream operations. |
| **474** | [ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) | Phân biệt generational mode với lựa chọn GC mặc định JVM. |
| **476** | [Module Import Declarations (Preview)](https://openjdk.org/jeps/476) | Hướng làm cú pháp import modules gọn hơn. |
| **477** | [Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) | Nguồn gốc compact source files. |
| **480** | [Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) | Vòng đời nhóm tác vụ với lỗi/cancellation. |
| **481** | [Scoped Values (Third Preview)](https://openjdk.org/jeps/481) | Truyền dữ liệu ngữ cảnh an toàn theo dynamic scope. |
| **482** | [Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) | Early construction context và validation trước `super`. |

### Những JEP sau Java 23 giúp xác định trạng thái hiện hành

- [JEP 484 — Class-File API](https://openjdk.org/jeps/484): **final JDK 24**.
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): **final JDK 24**.
- [JEP 490 — Remove the Non-Generational Mode of ZGC](https://openjdk.org/jeps/490): **JDK 24**, loại bỏ chế độ ZGC cũ.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): **final JDK 25**.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): **final JDK 25**.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **final JDK 25**.
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): **final JDK 25**.
- [JEP 532 — Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://openjdk.org/jeps/532): **vẫn preview JDK 27**.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): **vẫn preview JDK 27**.
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): **vẫn incubator JDK 27**.

### Javadoc, standard libraries và build tooling — tài liệu Java 25/27

- [Oracle — Markdown in Documentation Comments, JDK 25](https://docs.oracle.com/en/java/javase/25/javadoc/using-markdown-documentation-comments.html): cú pháp `///`, Markdown extensions, JavaDoc tags/code fences và lỗi.
- [Oracle — JavaDoc Documentation Comment Specification, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html): ý nghĩa normative của documentation comments trong standard doclet.
- [Oracle — Gatherers API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Gatherers.html): `windowFixed`, `scan`, `fold`, `windowSliding`, `mapConcurrent` — API **Since: 24**.
- [Oracle — ClassFile API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/ClassFile.html): `of`, `parse`, `transformClass`, `verify` — API **Since: 24**.
- [Oracle — Class-File API Package, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/classfile/package-summary.html): cấu trúc ClassModel/method/fields/attributes và giới hạn khi transform.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): cú pháp final `void main()`, `java.lang.IO`, automatic imports.
- [Oracle — Module Import Declarations, JDK 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): quy tắc import, resolve tên và modules.
- [Oracle — Flexible Constructor Bodies, JDK 25](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): early construction restrictions.
- [Oracle — ScopedValue API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): binding/lifetime và `where`/`run`/`call`.
- [Oracle — Java 27 Language Updates](https://docs.oracle.com/en/java/javase/27/language/index.html): cú pháp preview mới nhất của primitive patterns.
- [Oracle — StructuredTaskScope API, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`/`Joiner` và hợp đồng quản lý subtasks trên preview hiện hành.
- [Oracle — Vector API, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): JDK incubator module và quy tắc SIMD.
- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--enable-preview` và public API compatibility.
- [Oracle — `jdeps` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): `--jdk-internals`, phân tích dependency trước migration.
- [Oracle — `jdeprscan` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): kiểm tra APIs deprecated for removal.

### Kết luận

**Java 23 là một mốc phát triển có ảnh hưởng, không phải lựa chọn production LTS mặc định cuối năm 2026.** Điểm sáng được chuẩn hóa ngay trong release là **Javadoc Markdown**; nhiều ý tưởng preview của nó trở thành **Stream Gatherers/Class-File API final ở JDK 24** và **module import, compact source, flexible constructors, Scoped Values final ở JDK 25**. Đồng thời, **primitive patterns/Structured Concurrency vẫn preview**, **Vector API vẫn incubator**, còn **generational ZGC và hướng rời bỏ `sun.misc.Unsafe`** là những cải tiến vận hành/toàn vẹn có tác động lâu dài.

Khi phát triển Java hiện đại, hãy **học Java 23 để hiểu “vì sao”**, nhưng **lập trình bằng phiên bản và hợp đồng API đã ổn định trên JDK đích**, kiểm thử riêng công nghệ còn preview/incubator và giữ pipeline nâng cấp rõ ràng. Bản chất của một release không nằm ở việc “thử hết 12 JEP”, mà ở **khả năng chọn chính xác những thay đổi đã chín để giải quyết vấn đề thực tế**.
