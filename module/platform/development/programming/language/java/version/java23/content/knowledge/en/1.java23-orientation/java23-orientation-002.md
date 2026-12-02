# Các nhóm thay đổi: ngôn ngữ, thư viện, JVM và công cụ

> **Chương: Định hướng Java 23.** Java 23 phát hành **ngày 17/09/2024** và là bản **non-LTS**, chứa những bước thử nghiệm ngôn ngữ và thư viện, cải tiến HotSpot, Javadoc Markdown và thay đổi chính sách build. Bài này tổ chức các thay đổi thành **ngôn ngữ, thư viện, JVM/runtime và công cụ**, đồng thời phân biệt rõ trạng thái **chuẩn**, **preview**, **incubator**, **experimental**, **deprecated for removal**. Ngày **29/11/2026**, nhiều ý tưởng Java 23 đã trở thành tính năng chính thức của **Java 24/25**, trong khi **Structured Concurrency**, **primitive patterns** và **Vector API** vẫn đang tiến hóa ở **JDK 27**. Vì vậy không nên sao chép cú pháp preview hoặc JVM flag năm 2024 vào production mà không đối chiếu release đích.

## 1. Định hướng: vì sao phải chia thay đổi thành bốn nhóm?

Một ứng dụng Java có thể chịu ảnh hưởng dù không sửa một dòng source. Ngược lại, một tính năng được trình bày trong release notes chưa chắc là **API ổn định cho sản phẩm**.

| Nhóm | Thay đổi đặc trưng trong Java 23 | Đối tượng chịu ảnh hưởng | Việc cần kiểm tra ngày nay |
| --- | --- | --- | --- |
| **Ngôn ngữ** | Primitive patterns, module import, flexible constructor bodies, implicit classes / instance main — **4 JEP preview** | Cú pháp Java, parser, compiler, IDE | Tính năng nào đã **final ở 25**, tính năng nào còn **preview ở 27** |
| **Thư viện** | Class-File API, Stream Gatherers, Structured Concurrency, Scoped Values — **4 JEP preview**; Vector API — **1 incubator** | JDK libraries, module graph, frameworks, code nghiệp vụ | Class-File/Gatherers final **24**, ScopedValue final **25**, Structured/Vector vẫn đang thử nghiệm |
| **JVM / runtime** | **JEP 474**: Generational ZGC trở thành mode mặc định khi chọn ZGC; **JEP 471**: cảnh báo trước việc loại bỏ một số memory-access methods của `Unsafe` | GC, hiệu năng, dependency nội bộ, native memory | JDK 24 chỉ còn Generational ZGC; thay Unsafe bằng VarHandle/FFM |
| **Công cụ** | **JEP 467**: Markdown trong Javadoc; thay đổi mặc định annotation processing của `javac` | Tài liệu API, code generation, CI/build pipeline | Javadoc Markdown đã ổn định; khai báo processor rõ ràng |

**Đừng nhầm “được giới thiệu trong Java 23” với “đã thành Java SE API chuẩn trong Java 23”.** Phần lớn các JEP ngôn ngữ/thư viện năm đó vẫn là **preview/incubator**. Ngược lại, **Markdown Documentation Comments (JEP 467)** đã là công cụ có thể dùng bình thường ngay từ JDK 23.

### Một sơ đồ quyết định

```mermaid
flowchart TD
    A["Tìm thấy tính năng trong Java 23"] --> B{"Thuộc nhóm nào?"}
    B -->|Ngôn ngữ/Thư viện| C{"Standard, preview hay incubator?"}
    B -->|JVM/Runtime| D["Đo hành vi JDK đích và flags hiện còn"]
    B -->|Công cụ| E["Kiểm tra javac, javadoc, build plugin và CI"]
    C -->|Standard| F["Dùng trên JDK hỗ trợ và kiểm thử"]
    C -->|Preview| G["Kiểm tra trạng thái JDK 25/27, biên dịch lại"]
    C -->|Incubator| H["Module riêng, compatibility và benchmark"]
    D --> I["Không giữ cờ/hướng dẫn legacy"]
    E --> I
    F --> J["Chọn runtime còn được bảo trì"]
    G --> J
    H --> J
    I --> J
```

## 2. Nhóm ngôn ngữ: bốn preview của Java 23

Java 23 **không đưa bốn thay đổi ngôn ngữ này thành final**. Chúng phục vụ thử nghiệm công khai để hoàn thiện quy tắc cú pháp và semantics.

| Java 23 | JEP / trạng thái **tại 23** | Mục đích | Trạng thái đã xác minh **đến JDK 27** |
| --- | --- | --- | --- |
| **Primitive Types in Patterns, `instanceof`, and `switch`** | **JEP 455 — First Preview** | Mở pattern matching, `instanceof` và `switch` cho primitive types, với những quy tắc conversion an toàn | **JEP 532 — Fifth Preview ở JDK 27**; chưa final |
| **Module Import Declarations** | **JEP 476 — First Preview** | Dùng `import module ...;` để import các package được export từ một module | **JEP 511 — Final ở JDK 25** |
| **Flexible Constructor Bodies** | **JEP 482 — Second Preview** | Cho phép một số lệnh và phép kiểm tra hợp lệ trước `super(...)` hoặc `this(...)` | **JEP 513 — Final ở JDK 25** |
| **Implicitly Declared Classes and Instance Main Methods** | **JEP 477 — Third Preview** | Giảm boilerplate khi bắt đầu với chương trình Java nhỏ | Phát triển thành **Compact Source Files and Instance Main Methods — JEP 512, Final JDK 25**; tên và một số chi tiết API đã đổi |

### 2.1. Primitive patterns: ý tưởng còn giá trị, cú pháp cần khóa theo release

Mục tiêu của **JEP 455** là mở rộng cách pattern matching xử lý các kiểu nguyên thủy, kết hợp kiểm tra tính chính xác của phép chuyển đổi. Ví dụ, một ý tưởng là chỉ nhận giá trị `long` có thể chuyển sang `int` mà không mất dữ liệu. Đây không phải lời mời thay mọi câu `if` hoặc chuyển kiểu thông thường thành primitive pattern preview.

Tính đến JDK 27, primitive patterns vẫn là **preview (JEP 532, lần thứ năm)**. Với ứng dụng cần ổn định, hãy tiếp tục sử dụng **các biểu thức so sánh, kiểm tra range và chuyển kiểu có kiểm soát** của Java SE hiện hành; nếu muốn dùng preview thì đối chiếu **JLS/JEP của chính release đích**, biên dịch và kiểm thử riêng.

### 2.2. Module import: từ thử nghiệm Java 23 đến API ngôn ngữ chính thức Java 25

Ở Java 23, cú pháp `import module java.base;` cần preview. Nhưng **Java 25 đã final** theo JEP 511; vì thế hướng dùng còn phù hợp hiện nay là **đọc tài liệu của Java 25+**, không tiếp tục dùng ví dụ `--enable-preview` Java 23 làm hướng dẫn sản xuất.

Module import **không phải** thay thế cho khai báo phụ thuộc JPMS `requires` trong `module-info.java`. Nó là **cú pháp import các type names từ packages được module export**, trong khi resolution/module graph thuộc một vấn đề khác.

### 2.3. Flexible constructor bodies: final ở Java 25

Ý tưởng ban đầu của JEP 482 giúp kiểm tra đầu vào hoặc chuẩn bị giá trị trước lời gọi super constructor. Tuy nhiên các giới hạn về việc truy cập **đối tượng chưa khởi tạo** vẫn quan trọng: không thể tùy tiện gọi instance method hoặc đọc `this` như sau khi constructor chaining hoàn tất.

Ở **JDK 25, JEP 513 đã final**. Khi nâng ứng dụng, cập nhật source dựa vào semantics final; không dùng syntax preview Java 23 để suy mọi tình huống hợp lệ trong bản mới.

### 2.4. Chương trình ít boilerplate: tên đã thay đổi

JEP 477 ở Java 23 dùng thuật ngữ **Implicitly Declared Classes and Instance Main Methods**. Khi final ở Java 25, tính năng được gọi **Compact Source Files and Instance Main Methods (JEP 512)**.

Một điểm version-specific: **lớp `IO` và các import ngầm đã thay đổi** trong quá trình preview → final. Vì thế bài giảng hoặc blog dùng `java.io.IO`, cách gọi `println` implicit ở preview trước đó **không nên được copy nguyên vào Java 25+**. Với bài học Java nhập môn hiện hành, dùng cú pháp và hướng dẫn **JEP 512 final**.

### 2.5. Những ví dụ không nên dùng cho sản phẩm mới

- Không thêm `--enable-preview` vào tất cả dự án chỉ để tiện thử vài biểu thức.
- Không đưa **class files có preview minor version 65535 của JDK 23** vào ứng dụng chạy trên JDK 24/25/27.
- Không tự kết luận một JEP ngôn ngữ final chỉ vì nó đã có 3–5 vòng preview.
- Không dựa vào semantics của implicit `IO` từ tài liệu preview khi đã có Java 25 final.

## 3. Nhóm thư viện: preview, incubator và con đường final

| Java 23 | JEP / trạng thái tại 23 | Giá trị kỹ thuật | Tình trạng sau Java 23 |
| --- | --- | --- | --- |
| **Class-File API** | **JEP 466 — Second Preview** | API đọc/sinh/biến đổi class files, tránh phụ thuộc internal implementation của JDK | **JEP 484 — Final JDK 24**, namespace `java.lang.classfile` |
| **Stream Gatherers** | **JEP 473 — Second Preview** | Custom intermediate operations trong Stream pipelines | **JEP 485 — Final JDK 24**, `Stream.gather(...)` và `Gatherers` |
| **Scoped Values** | **JEP 481 — Third Preview** | Truyền dữ liệu bất biến theo phạm vi động, hữu ích với virtual threads | **JEP 506 — Final JDK 25**, theo đúng API mới |
| **Structured Concurrency** | **JEP 480 — Third Preview** | Quản lý vòng đời/cancellation của những task liên quan như một đơn vị | **JEP 533 — Seventh Preview JDK 27**, vẫn chưa final |
| **Vector API** | **JEP 469 — Eighth Incubator** | Thao tác SIMD/vector qua API mức cao trong `jdk.incubator.vector` | **JEP 537 — Twelfth Incubator JDK 27**, chưa là Java SE standard |

### 3.1. Class-File API: giảm phụ thuộc nội bộ nhưng cần JDK thích hợp

JDK 23 cho phép thử Class-File API ở preview; **JDK 24 đưa API thành final**. Đây là lựa chọn hiện hành để xây các công cụ như bytecode analyzers, generators hoặc transformations theo Java class-file format.

Không dùng ví dụ class-file preview của Java 23 như thể **mọi chữ ký method đã được giữ nguyên**. Dùng Javadoc **`java.lang.classfile` của JDK đích**, kiểm tra class-file version, verification, module boundaries và Java agents.

Nếu thư viện phải chạy với minimum JDK 21, không thể gọi các APIs chỉ có từ JDK 24 ở đường code luôn được thực thi. Cần nâng minimum runtime hoặc phân tách module/classpath variants có kiểm thử.

### 3.2. Stream Gatherers: bài học từ preview đến final

Trong Java 23, JEP 473 cho phép thử custom gatherers; **JEP 485 final ở Java 24**. Dùng bản final nếu cần chia nhóm, cửa sổ, stateful intermediate operations hoặc composition trong Stream pipelines.

Ví dụ **chỉ chạy với JDK 24+**:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class WindowDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(windows);
        // [[1, 2], [3, 4], [5]]
    }
}
```

```sh
# JDK 24+; KHÔNG cần --enable-preview cho Gatherers final.
javac --release 24 WindowDemo.java
java WindowDemo
```

Với JDK 25/27, biên dịch theo target phù hợp. Nếu sản phẩm vẫn phải chạy JDK 21, dùng những phép Stream chuẩn đã có từ 21 hoặc giữ một thành phần riêng cho tính năng mới, không trộn class files.

### 3.3. Scoped Values và Structured Concurrency không cùng trạng thái

- **ScopedValue** ở JDK 23 chỉ preview; sau JEP 506 ở **JDK 25 đã final**. Nếu dùng code mới, theo API đã final, chú ý thời hạn binding và không nhầm với mutable thread-local state.
- **StructuredTaskScope / Structured Concurrency** vẫn **preview trong JDK 27**; API từ những đợt preview cũ có thể thay đổi mạnh. Không đặt ví dụ dùng các subclass kiểu `ShutdownOnFailure` của JDK 23 làm mẫu bền vững cho JDK 27. Nếu đánh giá, dùng **JEP 533 và Javadoc JDK 27**, tách mã thử nghiệm khỏi API hợp đồng ổn định.

Cả hai ý tưởng đều liên quan việc quản lý context/task với virtual threads, nhưng **tính ổn định và thời điểm final khác nhau**.

### 3.4. Vector API: incubator không phải preview

Vector API trong JDK 23 là **Eighth Incubator**, nằm trong module **`jdk.incubator.vector`**. Một ví dụ lệnh dùng module trên một JDK có hỗ trợ:

```sh
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

Không cần gắn `--enable-preview` chỉ vì Vector API; đó là **incubating module**, không phải preview language feature. Tuy nhiên, **API có thể thay đổi giữa các release** và không có lời hứa rằng SIMD luôn nhanh hơn vòng lặp scalar. Benchmark theo CPU features, JIT compilation, array sizes, allocations và fallback paths.

Tính đến **JDK 27 (JEP 537, twelfth incubator)**, Vector API vẫn chưa final. Không khóa thiết kế hệ thống lâu dài vào một version incubator mà thiếu phương án thay thế.

## 4. Nhóm JVM và runtime: ZGC, hiệu năng và API không an toàn

### 4.1. JEP 474 — Generational ZGC trở thành mode mặc định **của ZGC**

Trước Java 23, ZGC có cả hai cách chạy: **non-generational** và **generational**. **JEP 474** làm **generational trở thành lựa chọn mặc định nếu ứng dụng chủ động chọn ZGC**, đồng thời deprecated non-generational mode.

**Không được nói “Java 23 đổi GC mặc định của toàn JVM thành ZGC”.** Trên những môi trường HotSpot thông thường, G1 vẫn là collector mặc định; **JEP 474 chỉ đổi mode bên trong ZGC**. Việc chọn collector và mode là hai quyết định độc lập.

```mermaid
flowchart TD
    A["JDK 23, không cấu hình GC"] --> B["Collector mặc định theo JDK/ergonomics"]
    C["JDK 23, -XX:+UseZGC"] --> D["Generational ZGC mặc định"]
    E["JDK 24+, -XX:+UseZGC"] --> F["Chỉ còn Generational ZGC (JEP 490)"]
    D --> G["Đo GC pauses, allocations, CPU, memory"]
    F --> G
```

**Cột mốc kế tiếp:** **JEP 490 trong Java 24 loại bỏ non-generational ZGC**, giữ generational mode. Vì vậy ngày nay không nên đưa `-XX:-ZGenerational` vào những ví dụ deployment mới với kỳ vọng bật lại collector cũ.

Ví dụ quan sát trên một **JDK hiện hành có ZGC**:

```sh
# Ví dụ staging; heap size phải chọn theo workload thực.
java -XX:+UseZGC -Xms512m -Xmx512m \
     -Xlog:gc*:file=zgc.log:time,uptime,level,tags \
     -jar app.jar
```

**Khi đo hiệu năng**, giữ nguyên hardware/CPU quotas, heap sizing, concurrency, input datasets và độ dài thử nghiệm; so **throughput, allocation rate, latency p95/p99, footprint và thời gian startup**. Không kết luận “ZGC luôn tốt hơn G1” chỉ từ một số liệu GC pause nhỏ. Collector thích hợp tùy workload và mục tiêu dịch vụ.

### 4.2. JEP 471 — Deprecated for removal khác đã removed

**JEP 471** trong Java 23 đánh dấu **các memory-access methods thuộc phạm vi xác định của `sun.misc.Unsafe`** bằng **`@Deprecated(forRemoval=true)`**. Điều đó có nghĩa:

- `javac` có thể phát **warning [removal]** khi source trực tiếp gọi API tương ứng.
- API **chưa bị xóa** chỉ vì annotation này xuất hiện.
- Đây là tín hiệu mạnh yêu cầu **di trú sang API được hỗ trợ**.

Từ Java 24, **JEP 498** bổ sung runtime warning khi dùng các memory-access methods này, với option `--sun-misc-unsafe-memory-access=allow|warn|debug|deny`. Theo tài liệu JDK 27, nhóm phương thức này vẫn được mô tả là **deprecated for removal**, không nên khẳng định cả class `Unsafe` đã bị xóa.

| Nhu cầu cũ | Cách tiếp cận đang được hỗ trợ |
| --- | --- |
| Đọc/ghi field hoặc atomic update theo offset | **`VarHandle`**, có memory-ordering modes rõ ràng |
| Làm việc với vùng nhớ native/off-heap | **`MemorySegment`, `Arena`** của **FFM API (JEP 454, final JDK 22)** |
| Tìm caller ẩn trong dependency JAR | `jdeps --jdk-internals` cùng integration tests |
| Kiểm tra khả năng sống thiếu memory-access methods | `--sun-misc-unsafe-memory-access=deny` trong test/staging, không bật thẳng trên production |

Chỉ dùng các phương thức của `Unsafe` **để giải thích rủi ro legacy hoặc viết phép kiểm thử di trú**, không lấy chúng làm code mẫu cho dự án mới.

### 4.3. Graal JIT thử nghiệm: đừng áp dụng lại cờ của Java 23

Oracle **tích hợp Graal JIT dưới dạng lựa chọn experimental** trong **Oracle JDK 23**, không phải bảo đảm mọi OpenJDK distribution hỗ trợ. Hướng dẫn lịch sử của thời điểm đó có thể nhắc đến:

```text
-XX:+UnlockExperimentalVMOptions -XX:+UseGraalJIT
```

Tuy nhiên **Oracle JDK 25 đã loại bỏ experimental Graal JIT** tích hợp này. Vì vậy **các flag trên chỉ là bối cảnh release 23, không phải lệnh cấu hình dành cho JDK 25/27**. Nếu cần đánh giá trình biên dịch GraalVM hiện nay, cần xem **sản phẩm và tài liệu của distribution GraalVM cụ thể**, không suy có sẵn trong mọi Oracle JDK hay OpenJDK.

**Không nhầm Graal JIT với GraalVM Native Image:** một bên tối ưu bytecode khi chạy trong JVM, bên kia tạo native executable theo toolchain và mô hình đóng gói khác.

## 5. Nhóm công cụ: JEP 467 — Markdown Documentation Comments

**JEP 467** là thay đổi có thể dùng lâu dài nhất khi nhìn từ góc độ **công cụ Java 23**. Từ **JDK 23**, standard doclet của **`javadoc`** hỗ trợ các **documentation comments bắt đầu bằng `///`**, viết bằng Markdown/CommonMark và các mở rộng liên kết phần tử Java.

**Đây không phải preview.** Dùng được trên JDK 23+ **không cần** `--enable-preview`. Các comment `/** ... */` truyền thống vẫn được hỗ trợ, và có thể trộn hai kiểu trong một source file.

### 5.1. Ví dụ Javadoc Markdown hoàn chỉnh

Tệp **`src/com/example/PriceLabels.java`**:

```java
package com.example;

import java.util.List;

/// Hỗ trợ xử lý nhãn giá hiển thị.
///
/// - Đầu vào là một [List] các [String].
/// - Giá trị trống hoặc toàn khoảng trắng bị bỏ qua.
/// - Kết quả là số nhãn hợp lệ.
///
/// Ví dụ:
///
/// ```java
/// int count = (int) PriceLabels.countValid(List.of(" A ", "", "B"));
/// // count == 2
/// ```
///
/// @since 23
public final class PriceLabels {
    private PriceLabels() { }

    /// Đếm các chuỗi không trống sau khi loại khoảng trắng.
    ///
    /// @param labels các nhãn; **không được** chứa `null`
    /// @return số nhãn không rỗng
    /// @throws NullPointerException nếu đầu vào hoặc phần tử là `null`
    public static long countValid(List<String> labels) {
        return labels.stream()
                .filter(label -> !label.isBlank())
                .count();
    }
}
```

Biên dịch và tạo tài liệu bằng **JDK 23+**:

```sh
javac --release 23 -d out src/com/example/PriceLabels.java
javadoc -encoding UTF-8 -d apidocs -sourcepath src com.example
```

Sau đó mở tài liệu HTML được tạo trong `apidocs`. Kiểm tra việc hiển thị link [List]/[String], danh sách, mã nguồn, tag `@param`/`@return` và phần ví dụ. Đối với bộ tài liệu lớn, có thể bật các cảnh báo doclint phù hợp và kiểm tra CI documentation build.

**Điểm cần nhớ:** Markdown trong JavaDoc **không thay đổi cách `javac` thực thi method**. Nó là **cú pháp khai báo tài liệu** được `javadoc` nhận diện; chương trình ở ví dụ dùng API chuẩn Java 11+ và không dùng preview.

### 5.2. Những quy tắc dễ sai

- Các dòng `///` của **cùng một comment phải liền kề**; muốn dòng trắng trong documentation comment phải viết **`///` trên chính dòng ấy**, không chèn dòng trống vật lý.
- Có thể dùng headings, lists, inline code, fenced code, Markdown links và Javadoc tags.
- Với liên kết đến Java element, viết **`[List]`**, **`[String#isBlank()]`** hoặc đầy đủ khi thiếu import. Đây là tiện ích của JavaDoc, không phải link Markdown tùy ý.
- Tag **`@param`**, **`@return`**, **`@throws`**, **`{@inheritDoc}`** tiếp tục có ý nghĩa trong `///` comments.
- Không cho rằng Markdown thuần sẽ tự sinh link method chính xác nếu reference Java không tồn tại.
- **JavaDoc Markdown và GFM không đồng nhất tuyệt đối**: tập cú pháp dựa trên CommonMark với các mở rộng như tables/links; HTML đặc biệt vẫn có tình huống cần dùng.
- Có thể có tài liệu Markdown độc lập trong thư mục `doc-files`, nhưng không đồng nghĩa `javadoc` là một trình dựng website Markdown tổng quát hỗ trợ YAML frontmatter kiểu Pandoc.

### 5.3. Làm sao quyết định có chuyển tài liệu cũ sang Markdown?

| Tình huống | Hướng xử lý |
| --- | --- |
| Dự án JDK minimum 23+, pipeline tài liệu dùng `javadoc` 23+ | Có thể viết mới bằng `///` Markdown |
| Dự án có source Java 17/21 nhưng toolchain Javadoc đã cập nhật 23+ | Đánh giá riêng khả năng docs/source pipeline; không suy compiler cũ có cùng Markdown doclet |
| Tài liệu đang dùng `/** ... */` với nhiều `{@link}`/HTML đã ổn | Không cần đổi hàng loạt chỉ để “theo trend” |
| Tài liệu yêu cầu bảng có caption/accessibility/HTML đặc biệt | Giữ HTML có chủ đích hoặc kết hợp Markdown + HTML |
| Pipeline có DocLint, API docs checks hoặc custom doclet | Chạy thử output HTML và cập nhật custom doclet/parser nếu cần |

**Chiến lược an toàn:** áp dụng `///` cho API mới trước, xây một golden docs snapshot và kiểm tra accessibility/links; chỉ di trú tài liệu cũ khi có lợi ích bảo trì thực.

## 6. Thay đổi `javac` quan trọng nhưng không phải JEP ngôn ngữ: annotation processing

**JDK-8321314** thay đổi **chính sách mặc định của annotation processing trong `javac` từ JDK 23**: compiler **không tự động chạy processors được tìm qua classpath** nếu không có cấu hình/liên hệ rõ ràng tới annotation processing.

Việc này giúp giảm nguy cơ **thực thi mã của processor không chủ ý** trong build. Nhưng nếu dự án phụ thuộc code generated (MapStruct, Dagger, Lombok, các mapper/serialization adapters...), việc nâng JDK mà không sửa compiler plugin có thể dẫn tới **thiếu generated sources**.

| Trường hợp | Trước JDK 23 | Từ JDK 23 trở đi |
| --- | --- | --- |
| Processor JAR tình cờ có mặt trên classpath | Có thể được phát hiện/chạy ngầm | **Không tự chạy** khi thiếu cấu hình processor |
| Build khai báo processor path rõ ràng | Có thể hoạt động | **Cách khuyến nghị** để tái lập |
| Processor chưa cập nhật cho compiler mới | Có nguy cơ lỗi | Cần nâng processor/compiler plugin |
| Code Java thuần không cần processing | Không ảnh hưởng lớn | Không cần bổ sung processor flags |

Ví dụ câu lệnh **minh họa**, đường dẫn JAR cần thay bằng dependencies thật:

```sh
javac --release 23 \
  --processor-path libs/my-processor-and-deps.jar \
  -proc:full \
  -cp libs/app-api.jar \
  -d out \
  src/com/example/Model.java
```

**Đừng coi `-proc:full` là lời khuyên bật tự động mọi processor không kiểm soát.** Trong dự án thật, hãy **chỉ định rõ processor artifact/processor path, pin version, kiểm tra nguồn gốc và generated outputs**; Maven/Gradle có cấu hình processor path/annotationProcessor dependencies phù hợp.

### 6.1. Dấu hiệu build đang vướng annotation processing

- Source đã biên dịch trên JDK 21 nhưng lên JDK 23+ báo `cannot find symbol` ở class được sinh.
- Code compile thành công trong IDE nhưng thiếu implementation class khi build trên CI.
- Processor đã chạy, nhưng không hiểu cấu trúc Java compiler mới hoặc version của dependency.
- Shadow/shaded JAR làm mất `META-INF/services/javax.annotation.processing.Processor`.

**Cách xác minh:** chạy build sạch có khai báo processors, kiểm tra generated source directory, logs, module/classpath thực tế và dependency resolution. Không chỉ fix bằng cách thêm `--add-opens` hay nhét hết dependencies vào một classpath tùy ý.

## 7. Các trạng thái phát hành: dùng flag nào cho đúng?

Phân loại **tại release cần chạy**, không chỉ theo thời điểm feature được giới thiệu.

| Trạng thái | Ý nghĩa kỹ thuật | Có thể dùng trong production lâu dài? | Cơ chế triển khai |
| --- | --- | --- | --- |
| **Final/standard** | Language/API được đưa vào đặc tả hoặc công cụ chính thức | Có, nếu runtime đã hỗ trợ và kiểm thử đầy đủ | `javac --release N`, không cần preview flag |
| **Preview (ngôn ngữ/thư viện)** | Tính năng thử nghiệm, API/cú pháp có thể đổi hoặc bị rút | Không làm dependency mặc định cho hợp đồng ổn định | `javac --enable-preview --release N` và `java --enable-preview` đúng release |
| **Incubating module** | Module JDK không phải thành phần Java SE chuẩn, có thể thay đổi | Chỉ khi chấp nhận quản lý rủi ro phiên bản | `--add-modules jdk.incubator.vector`, cập nhật module/compile path |
| **Experimental VM option** | Tính năng JVM có thể biến mất, phụ thuộc HotSpot/vendor | Không nên dựa vào làm SLA hay build portability | Flags riêng của JDK/version, phải kiểm tra còn tồn tại |
| **Deprecated for removal** | API/cơ chế vẫn tồn tại nhưng đã đánh dấu để loại bỏ | Di trú, không tiếp tục phụ thuộc | `-Xlint:removal`, đọc migration notes |
| **Removed/withdrawn** | API/port/preview không còn được hỗ trợ trong release tương ứng | Không | Sửa source/dependency hoặc thay giải pháp |

### 7.1. Các lệnh CLI thường bị nhầm

Một chương trình Java 23 dùng preview **phù hợp chính release 23** có thể được biên dịch bằng:

```sh
# Chỉ để thử nghiệm trên môi trường JDK 23.
javac --enable-preview --release 23 PreviewDemo.java
java --enable-preview PreviewDemo
```

Đó là **hướng dẫn nhận diện trạng thái**; không mặc định có tệp `PreviewDemo.java` hoặc khuyên sản phẩm cuối 2026 chạy bản preview cũ.

Trên **JDK 25** nếu dùng những **tính năng đã final** như module import hoặc flexible constructor bodies:

```sh
# Chạy với JDK 25 có source code tương ứng.
javac --release 25 ModuleImports25.java
java ModuleImports25
```

Trên **JDK 27**, nếu vẫn đánh giá một **preview** của release 27, phải dùng `--enable-preview --release 27` và **API của JDK 27**, chứ không copy preview bytecode Java 23 sang.

Với **Vector API** trên JDK có module:

```sh
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
```

**Không tự bật `--enable-preview` cho incubator**, không dùng `--add-modules` để “final hóa” một preview API, và không dùng runtime flag để khôi phục một feature đã removed.

### 7.2. Class files preview bị ràng buộc vào phiên bản

Class file bình thường của Java 23 có **major 67 / minor 0**. Class file có đánh dấu preview của Java 23 có thể có **major 67 / minor 65535**. JVM của JDK 24/25/27 **không chấp nhận preview class files của Java 23**, kể cả khi bật preview tại runtime mới.

```sh
# Kiểm tra metadata lớp đã biên dịch; thay đường dẫn thật.
javap -verbose -classpath out com.example.MyClass
```

Tìm `major version` và `minor version`. Khi preview tiến hóa hoặc final, phải **cập nhật source nếu API thay đổi và biên dịch lại cho release đích**; không chỉnh bytecode version bằng tay để qua loader.

## 8. Dòng thời gian 23 → 24 → 25 → 27: dùng gì hiện nay?

| Ý tưởng từ Java 23 | **Java 23** | **Java 24** | **Java 25** | **Java 27 (11/2026)** |
| --- | --- | --- | --- | --- |
| Primitive type patterns | JEP 455 — preview 1 | JEP 488 — preview 2 | JEP 507 — preview 3 | **JEP 532 — preview 5** |
| Module import | JEP 476 — preview 1 | JEP 494 — preview 2 | **JEP 511 — final** | Tiếp tục final |
| Flexible constructor bodies | JEP 482 — preview 2 | JEP 492 — preview 3 | **JEP 513 — final** | Tiếp tục final |
| Implicit/compact source, instance main | JEP 477 — preview 3 | JEP 495 — preview 4 | **JEP 512 — final** | Tiếp tục final |
| Class-File API | JEP 466 — preview 2 | **JEP 484 — final** | Tiếp tục final | Tiếp tục final |
| Stream Gatherers | JEP 473 — preview 2 | **JEP 485 — final** | Tiếp tục final | Tiếp tục final |
| Scoped Values | JEP 481 — preview 3 | JEP 487 — preview 4 | **JEP 506 — final** | Tiếp tục final |
| Structured Concurrency | JEP 480 — preview 3 | JEP 499 — preview 4 | JEP 505 — preview 5 | **JEP 533 — preview 7** |
| Vector API | JEP 469 — incubator 8 | JEP 489 — incubator 9 | JEP 508 — incubator 10 | **JEP 537 — incubator 12** |
| ZGC generational | **Mode mặc định khi chọn ZGC** | **Non-generational removed, JEP 490** | Generational-only | Generational-only |
| Markdown Javadoc | **JEP 467 — standard** | Standard | Standard | Standard |
| Memory access `Unsafe` | **JEP 471 — deprecated for removal** | **JEP 498 — runtime warning** | Tiếp tục bị cảnh báo/phụ thuộc chính sách | Vẫn không nên dùng |
| Experimental Graal JIT của Oracle JDK | **Có ở Oracle JDK 23 (experimental)** | Chỉ hỗ trợ trên bản phát hành có tính năng | **Đã bị loại bỏ khỏi Oracle JDK 25** | Không đề xuất cờ JDK 23 |

**Đây là bảng lịch sử tiến hóa kèm trạng thái hiện hành**, không khuyên dùng mọi công nghệ trong bảng. Nhất là **Structured Concurrency, primitive patterns và Vector API chưa final** tại JDK 27.

**Ngoại lệ version 26:** giữa Java 25 và Java 27 cũng có Java 26, nơi các JEP preview/incubator tiếp tục tiến hóa. Bảng lược bớt cột 26 cho dễ định hướng, **không có nghĩa tính năng nhảy trực tiếp giữa 25 và 27**. Khi triển khai tại 26, dùng Javadoc/JEP của release 26.

### Ví dụ Java 25 final: module import

Tệp `ModuleImports25.java`:

```java
import module java.base;

public class ModuleImports25 {
    public static void main(String[] args) {
        List<String> values = List.of("java", "23", "25");
        System.out.println(values);
    }
}
```

```sh
# JDK 25+, import module không còn là preview.
javac --release 25 ModuleImports25.java
java ModuleImports25
```

Trên **JDK 23**, cú pháp này là **JEP 476 preview**, vì thế không thể biên dịch bằng `javac --release 23` mà không preview. Với hệ thống cần chạy Java 21, tiếp tục dùng import theo package thông thường hoặc nâng minimum runtime.

## 9. Cách chọn theo nhu cầu kỹ thuật, không theo danh sách JEP

| Bài toán | Lựa chọn phù hợp hiện nay | Không nên chọn |
| --- | --- | --- |
| Viết API docs dễ đọc, liên kết tới Java elements | **Javadoc Markdown `///` trên JDK 23+** | Preview flag không cần thiết, thay toàn bộ docs cũ ngay |
| Sinh/đọc class files bằng API JDK | **Class-File API final JDK 24+** | JDK-internal bytecode API hoặc preview Java 23 |
| Custom Stream intermediate operations | **Gatherers final JDK 24+** | Dùng phiên bản API preview JDK 23 |
| Chia sẻ immutable request context trong task hierarchy | **ScopedValue final JDK 25+** | Coi ScopedValue preview 23 là API final |
| Task lifecycle/cancellation phức tạp | Có thể dùng `ExecutorService`, `CompletableFuture` ổn định; đánh giá Structured Concurrency preview riêng | Kéo JDK 23 StructuredTaskScope preview vào production không có quản lý phiên bản |
| SIMD/vector workloads | Benchmark scalar/Vector API trên đúng JDK; có fallback | Mặc định mọi vectorized code đều nhanh hơn |
| Bảo trì bộ nhớ off-heap | **FFM `MemorySegment`/`Arena` final từ JDK 22** | Tiếp tục dùng `Unsafe.allocateMemory` trong code mới |
| Giảm GC pause cho workload lớn | Đánh giá **Generational ZGC** và G1 bằng số liệu | Tái bật non-generational ZGC đã bị removed |
| Kích hoạt annotation code generation | Explicit processor paths, pinned versions và kiểm thử | Cho mọi JAR tình cờ trong classpath tự chạy processor |
| Tối ưu startup/JIT | JFR, GC/JIT profiling và AOT capabilities của JDK đang dùng | Dùng cờ Graal JIT experimental đã loại khỏi Oracle JDK 25 |

**Nguyên tắc minimum runtime:** nếu ứng dụng còn phải hỗ trợ JDK 21 LTS, không gọi APIs chỉ có từ 24/25 trong code bắt buộc ở runtime 21. Chọn bản JVM đích trước khi chấp nhận dependency vào `ClassFile`, `Gatherer` hoặc `ScopedValue` final.

## 10. Quy trình nâng cấp có ý nghĩa đối với Java hiện đại

Bài học Java 23 hữu ích nhất khi được dùng để **đánh giá dự án Java 21/22 hoặc ứng dụng từng thử JDK 23 trước khi lên JDK được bảo trì**.

### 10.1. Chốt ba biến khác nhau: build JDK, class-file target, runtime JDK

| Khái niệm | Ví dụ | Kết luận đúng |
| --- | --- | --- |
| **Compiler JDK** | `javac` 25 | Compiler có thể biết APIs/syntax mới |
| **`--release` target** | `--release 21` | Giới hạn Java language/API/class-file target theo Java 21 |
| **Runtime JDK** | `java` 21, 25 hoặc 27 | Chính JVM và libraries tại runtime quyết định hành vi |
| **Preview runtime version** | JDK 23 + preview class **67.65535** | Không được chuyển nguyên artifact preview sang JDK 25 |
| **Modules/providers** | `jdk.incubator.vector` | Khả năng triển khai phụ thuộc chính JDK và module graph |

Ví dụ **trên JDK 25**, một dự án không cần API mới có thể giữ mức tương thích Java 21:

```sh
javac --release 21 -d out src/com/example/PriceLabels.java

# Lớp PriceLabels là utility không có main: chạy unit tests của
# ứng dụng trên runtime Java 21 và Java 25 để xác nhận tương thích.
```

Lớp `PriceLabels` là **utility class**, không chứa `main`. Hãy kiểm thử bằng test runner hoặc entrypoint của ứng dụng trên từng JVM thực tế; không suy **compile thành công** bằng `--release 21` đồng nghĩa binary của thư viện ngoài cũng chạy trên JDK 21.

### 10.2. Inventory và rà đúng loại rủi ro

1. Ghi bản **JDK vendor, major/minor/patch**, OS/architecture, launch flags và runtime image thực tế.
2. Phân loại source **dùng Java SE standard** hay code phụ thuộc **preview/incubator/internal APIs**.
3. Kiểm kê **Maven/Gradle dependencies, annotation processors, Java agents và native libraries**.
4. Dùng `jdeps --jdk-internals` để tìm static references đến JDK internals; nhớ rằng **reflection/JNI không được phân tích hết**.
5. Kiểm tra **JavaDoc build**, vì JDK 23 đã thay đổi cách nhận `///`.
6. Rà **memory access via Unsafe** và chuyển hướng dùng VarHandle/FFM.
7. Kiểm tra **ZGC flags** và kết quả GC trên JDK đích.
8. Thiết lập **CI matrix** riêng cho compile, unit, integration, runtime behavior và performance.

Các lệnh đọc tình trạng hiện tại:

```sh
java --version
javac --version
javadoc --version

# Static scan dependency nội bộ; dùng artifact thật trong dự án.
jdeps --jdk-internals --recursive app.jar

# Kiểm tra class-file major/minor của lớp đã build.
javap -verbose -classpath out com.example.MyClass
```

**Không dùng việc `jdeps` không in gì như bảo đảm tuyệt đối** vì dependency có thể load class bằng reflection hoặc thao tác native chỉ khi chạy một nhánh nghiệp vụ hiếm.

### 10.3. Làm thí nghiệm trên JDK 23 mà vẫn tránh nợ kỹ thuật

Nếu cần tái hiện **preview behavior của JDK 23** để hiểu lịch sử:

- Dùng workspace/lab riêng, ghi rõ **JDK 23** và `--enable-preview`.
- Ghi lại JEP/API signatures và chương trình có assertions kiểm tra semantics.
- Không xuất class preview 67.65535 như một artifact hỗ trợ dài hạn.
- Sau đó **chuyển source sang JDK 25 final API** nếu tính năng đã final (module imports, constructor bodies, compact source, Scoped Values) hoặc **JDK 24 final API** (Class-File, Gatherers).
- Với **primitive patterns/Structured Concurrency/Vector API**, xây nhánh thử nghiệm có tests và fallback; không mặc định có backward compatibility qua các preview/incubation cycles.

### 10.4. Chiến lược production tại cuối năm 2026

Java 23 là **non-LTS** từ năm 2024. Với hệ thống thực hiện nâng cấp ngày nay, chọn JDK **còn được vendor vá bảo mật** và tương thích framework/dependencies; **JDK 25 LTS** là một lựa chọn có vòng đời dài hạn. JDK 27 có các tính năng đang preview/incubator hữu ích để **đánh giá sớm**, nhưng không biến chúng thành stable APIs chỉ vì release mới.

**Không có yêu cầu bắt buộc phải triển khai Java 23 hoặc Java 24 lên production để được hưởng lợi từ Class-File API, Stream Gatherers, Scoped Values hay Javadoc Markdown.** Những tính năng đã final vẫn có trong những JDK mới hơn.

## 11. Ba tình huống thường gặp khi đọc release notes Java 23

### Tình huống A: dự án đang dùng JDK 21, lên JDK 25 thì mất generated mappers

**Dấu hiệu:** source có annotation processors trên classpath nhưng không tạo mapper implementations sau khi đổi compiler.

**Nguyên nhân hợp lý:** **thay đổi chính sách `javac` từ JDK 23** bị bỏ qua trong lộ trình 21 → 25; cũng có thể processor framework/plugin quá cũ.

**Cách xử lý:** khai báo annotation processor dependencies và đường dẫn xử lý rõ ràng; test generated sources và compiler logs, pin versions. **Không** mặc định loại bỏ JDK mới hoặc bật thực thi mọi processor ngầm.

### Tình huống B: bài viết Java 23 hướng dẫn dùng StructuredTaskScope, trên JDK 27 báo lỗi compile

**Dấu hiệu:** import/type names hoặc các factory/constructor/methods được dùng ở preview JDK 23 không còn giống docs hiện hành.

**Nguyên nhân:** **Structured Concurrency vẫn preview sau nhiều lần đổi API**; JDK 27 đang ở **JEP 533, seventh preview**.

**Cách xử lý:** đọc Javadoc/JEP bản JDK đích; viết lại code theo preview API mới nếu vẫn muốn thử. Với API cần ổn định và đội không quản lý preview changes, dùng `ExecutorService` hoặc các concurrency primitives final thích hợp với nhu cầu.

### Tình huống C: code cũ gắn `-XX:-ZGenerational` và `-XX:+UseGraalJIT` trên JDK 25

**Dấu hiệu:** startup thất bại do option không còn được nhận diện, hoặc hiệu năng khác kỳ vọng.

**Nguyên nhân:** những flag từng có ý nghĩa ở bản JDK cũ **không còn hợp lệ sau khi non-generational ZGC bị xóa ở 24 và Graal JIT tích hợp experimental bị Oracle JDK 25 loại bỏ**.

**Cách xử lý:** đọc release notes của **vendor/JDK đích**, bỏ tùy chọn lỗi thời, chọn GC được hỗ trợ và benchmark lại với JFR/GC logs. Không tìm cách tái tạo một compiler option đã bị removed bằng `--enable-preview`.

## 12. Lỗi thường gặp: phân biệt compile, linkage, behavior và tooling

| Triệu chứng | Nhóm vấn đề | Hướng chẩn đoán |
| --- | --- | --- |
| `javac: preview features are disabled by default` | **Source/tooling** | Preview có dùng đúng JDK/release không? Nếu feature đã final thì bỏ flag và dùng final API |
| `UnsupportedClassVersionError` | **Binary / class file** | Xem major/minor, `javap -verbose`, runtime JDK; preview bytes không vượt release |
| `cannot find symbol` ở classes generated | **Annotation processing / build** | Kiểm tra processor path và plugin version, không chỉ source logic |
| `NoSuchMethodError`/`NoSuchFieldError` | **Binary linkage** | Kiểm tra libraries, classpath conflicts, API bị removed |
| `Module ... not found` khi chạy Vector API | **Module configuration** | `--add-modules jdk.incubator.vector`, module availability của đúng JDK |
| `javadoc` không hiển thị `///` đúng kỳ vọng | **Tooling version/format** | Kiểm tra Javadoc JDK 23+ và các comment có liền kề; thử output HTML |
| Documentation links `[List]` không resolve | **Doc reference / import** | Kiểm tra import/qualified reference, doclint |
| Đã chọn ZGC nhưng GC statistics khác bản cũ | **VM behavior** | JEP 474/490, GC logs, heap/CPU/latency |
| Compiler báo `[removal]` về Unsafe | **Deprecation** | JEP 471, code chưa bị xóa nhưng cần di trú |
| Runtime cảnh báo `sun.misc.Unsafe` | **JDK 24+ integrity warning** | JEP 498, debug/deny test và sửa dependency |
| Graal JIT option không nhận ở JDK 25 | **Removed experimental VM feature** | Không dùng flag Oracle JDK 23 trên JDK mới |
| String Templates preview Java 22 không biên dịch ở Java 23 | **Withdrawn proposal** | String Templates bị rút trước JDK 23; dùng Java APIs ổn định |
| App chạy nhưng output ngày/số khác | **Behavioral compatibility** | Locale/CLDR/tzdata/JDK default; golden tests |
| Package Java thuần chạy nhưng native DLL lỗi | **Native ABI/OS** | Phân biệt JVM target và binary native; test JNI/JNA |
| Kết quả benchmark thay đổi nhưng không có regression tests | **Đo lường thiếu kiểm soát** | So cùng CPU/OS, heap, JDK flags, workload, warm-up |

**Chú ý String Templates:** JEP 430/459 từng preview trong Java 21/22 nhưng **đã withdrawn và không được đưa vào JDK 23**. Đây là ví dụ rõ ràng vì sao **preview không phải lời hứa về tính năng tương lai**. Không viết tài liệu hiện hành khuyên người học sử dụng `STR."..."` như một API Java 23 chuẩn.

## 13. Ma trận kiểm thử đề xuất cho một dự án đi từ 21 qua 23 đến JDK mới

| Kiểm thử | Artifact/JDK | Bằng chứng cần lưu |
| --- | --- | --- |
| **SRC-01** — Mã hiện tại compile | Compiler đích với `--release` đã chốt | Compiler output, source/API compatibility |
| **SRC-02** — Kiểm tra preview | JDK đích + source có/không preview | Không mang preview bytes release cũ |
| **SRC-03** — Generated code | Processor path rõ ràng, clean build | Generated classes tồn tại và test đạt |
| **DOC-01** — Markdown JavaDoc | Javadoc 23+ | HTML output, links/anchors, doclint |
| **LIB-01** — Class-File/Gatherers | JDK 24+ | Compilation no-preview, regression tests |
| **LIB-02** — ScopedValue final | JDK 25+ | API đúng release, context/lifetime tests |
| **LIB-03** — Structured preview | JDK 27 nếu thử nghiệm | JEP533 API hiện hành, explicit preview and tests |
| **LIB-04** — Vector module | JDK có module | Correctness against scalar fallback, JMH benchmarks |
| **VM-01** — Generational ZGC | JVM đích + `-XX:+UseZGC` | GC logs, memory, latency p99 |
| **VM-02** — Unsafe dependencies | Runtime đích | `jdeps`, warnings, compat test |
| **OPS-01** — Runtime JDK và dependencies | Docker/image/installer thực tế | Vendor, patch, architecture, binary provenance |
| **OPS-02** — Rollout an toàn | Staging/canary/prod | Error rate, p95/p99, CPU, RSS và rollback triggers |

**Điểm chốt:** CI “xanh” chỉ có ý nghĩa khi chạy **trên đúng JDK/runtime đích** và có các nhánh nghiệp vụ quan trọng. Tính năng đã final không loại bỏ nhu cầu kiểm thử phụ thuộc third-party libraries và behavioral changes.

## 14. Những hiểu lầm phổ biến cần tránh

| Nhận định | Thực tế |
| --- | --- |
| “Mọi JEP trong Java 23 đã được chuẩn hóa.” | **Sai:** đa số language/library JEP còn preview hoặc incubator |
| “Javadoc Markdown phải bật `--enable-preview`.” | **Sai:** **JEP 467 chuẩn ngay từ Java 23** |
| “Cú pháp `///` là một Java language feature preview mới.” | **Sai:** là cú pháp doc-comment của tool/documentation; không thay logic chương trình |
| “Java 23 đổi collector mặc định toàn JVM thành ZGC.” | **Sai:** **JEP 474 đổi mode mặc định khi ZGC được chọn** |
| “JDK 24 vẫn dùng non-generational ZGC được.” | **Sai:** JEP 490 đã remove mode cũ |
| “`Unsafe` bị xóa hoàn toàn ở Java 23.” | **Sai:** các memory-access methods bị đánh dấu **for removal**; JDK 24 thêm runtime warning |
| “Có `--enable-preview` là dùng được Vector API.” | **Sai:** incubator cần module `jdk.incubator.vector` |
| “Scoped Values và Structured Concurrency cùng final ở 25.” | **Sai:** Scoped Values final 25; Structured Concurrency vẫn preview đến 27 |
| “Primitive patterns chắc chắn đã final ở 27.” | **Sai:** JEP 532 mới là **fifth preview** |
| “Class-File API và Gatherers cần preview trên JDK 25.” | **Sai:** cả hai **final từ 24** |
| “Java 23 `import module` vẫn preview ở Java 27.” | **Sai:** JEP 511 final Java 25 |
| “JDK 23 experimental Graal JIT flag là lựa chọn JVM hiện hành của mọi vendor.” | **Sai:** vendor-specific, đã bị loại khỏi Oracle JDK 25 |
| “String Templates là một tính năng Java 23.” | **Sai:** đề xuất preview trước đó bị **withdrawn**, không có trong JDK 23 |
| “Có processor JAR trong classpath thì `javac` 23 tự chạy như trước.” | **Sai:** từ JDK 23 cần cấu hình annotation processing rõ |
| “Preview class Java 23 chạy tốt trên JDK 27 chỉ cần thêm `--enable-preview`.” | **Sai:** class files preview phụ thuộc chính release tạo chúng |
| “Một JEP VM có hiệu quả tăng tốc mọi workload.” | **Sai:** phải đo SLO/GC/JIT và dependency thực trên môi trường đích |

## 15. Câu hỏi ôn tập và hướng trả lời

**Câu 1 — Java 23 có bao nhiêu nhóm thay đổi và nhóm nào phù hợp đưa vào dự án mới?**

Có thể phân thành **ngôn ngữ, thư viện, JVM/runtime và công cụ**. Javadoc Markdown là lựa chọn ổn định từ 23; các đề xuất ngôn ngữ/thư viện preview của 23 phải theo dõi xem đã final trên JDK hiện hành hay chưa.

**Câu 2 — Vì sao Java 23 có JEP 467 mà không cần `--enable-preview`?**

Vì đây là **tính năng standard doclet Javadoc được phát hành chính thức**. Dấu `///` là hình thức documentation comment mà Javadoc nhận diện.

**Câu 3 — JEP 474 có chuyển GC mặc định của toàn bộ HotSpot sang ZGC không?**

Không. **Chỉ mặc định generational mode khi đã chọn ZGC**. Bản thân collector mặc định phụ thuộc JDK/ergonomics; phải kiểm tra runtime thật.

**Câu 4 — Vì sao code Structured Concurrency preview của Java 23 có thể không compile trên JDK 27?**

Vì API đã qua nhiều vòng preview và có thể đổi; **JDK 27 vẫn preview theo JEP 533**. Không có cam kết source/binary compatibility cho preview API qua mọi release.

**Câu 5 — Khi build từ JDK 21 lên 25 và thiếu classes được generate, nên kiểm tra gì?**

Thay đổi **annotation processing default từ Java 23**, compiler plugin, processor path, dependency versions và generated source outputs trước khi sửa logic nghiệp vụ.

**Câu 6 — Java 23 có String Templates không?**

Không. Preview JEP 430/459 từ Java 21/22 đã bị withdrawn trước Java 23. Không sử dụng cú pháp đó như tính năng Java hiện hành.

**Câu 7 — JEP 471 có nghĩa `sun.misc.Unsafe` biến mất không?**

Không. JEP 471 là **deprecated for removal** đối với nhóm phương thức memory-access; để di trú hãy dùng **VarHandle** hoặc **FFM API**, và kiểm tra các runtime warnings trong JDK mới.

**Câu 8 — Chọn JDK 23 hay JDK 25 để dùng Stream Gatherers trong production cuối 2026?**

JDK 23 chỉ có preview của Gatherers; **JDK 24 trở đi đã final**. Chọn **một JDK còn được bảo trì**, ví dụ **25 LTS**, dùng bản API final và kiểm tra minimum runtime của sản phẩm.

## 16. Checklist áp dụng có kiểm soát

- [ ] Xác nhận đang xét **Java 23 (17/09/2024)**, không coi nó là LTS.
- [ ] Phân loại mỗi thay đổi là **ngôn ngữ, thư viện, JVM hay công cụ**.
- [ ] Phân biệt **final, preview, incubator, experimental, deprecated và removed**.
- [ ] Nếu dùng Javadoc Markdown, đã chọn **Javadoc 23+** và kiểm tra HTML output.
- [ ] Các `///` comments cần liền kề, links/Javadoc tags được kiểm tra.
- [ ] Không thêm `--enable-preview` khi chỉ dùng `///` comments.
- [ ] Nếu dùng Class-File API, đã lấy **bản final JDK 24+**.
- [ ] Nếu dùng Stream Gatherers, đã dùng **bản final JDK 24+**.
- [ ] Nếu dùng Scoped Values, đã dùng **API final JDK 25+**.
- [ ] Nếu dùng module imports, compact source hoặc flexible constructor bodies, đã dùng **final JDK 25+**.
- [ ] Primitive patterns và Structured Concurrency được xác định vẫn **preview ở 27**, có nhánh thử nghiệm và tests riêng nếu dùng.
- [ ] Vector API được xác định vẫn **incubator ở 27**, có module configuration và scalar fallback.
- [ ] Không mang class files preview **67.65535** từ Java 23 sang runtime 24/25/27.
- [ ] Annotation processors được khai báo rõ, versions/pipeline được pin, có test generated outputs.
- [ ] JEP 474 được hiểu là **generational mode của ZGC**, không là GC mặc định của mọi JVM.
- [ ] Không dùng cờ chọn non-generational ZGC sau khi JEP 490 đã remove.
- [ ] Không tiếp tục sử dụng memory-access methods `sun.misc.Unsafe` trong code mới.
- [ ] Không dùng Graal JIT experimental flags của Oracle JDK 23 trên Oracle JDK 25+.
- [ ] Không hướng dẫn dùng String Templates như tính năng Java 23.
- [ ] CI xác minh **source, binary, runtime behavior, documentation và performance** riêng.
- [ ] Production dùng JDK/vendor **còn security updates**, có bản vá/rollback, không khóa vào Java 23.

**Kết luận:** Java 23 mang lại **một công cụ tài liệu bền vững (Javadoc Markdown)**, các **ý tưởng ngôn ngữ/thư viện từng ở preview và incubator**, cùng bước tiến **Generational ZGC** và thay đổi quan trọng về **an toàn của build/Unsafe**. Giá trị học thuật đến hiện giờ không nằm ở việc giữ lại các flag hoặc source preview năm 2024, mà ở cách **theo dõi JEP từ thử nghiệm tới final, phân biệt thay đổi compiler với runtime, kiểm thử các đường phụ thuộc và chọn JDK còn được cập nhật**.

## Tài liệu tham khảo chính thức

### Phát hành Java 23 và công cụ

- [Oracle — JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — danh sách JEP, ngày phát hành, JDK-8321314 và String Templates withdrawn.
- [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) — phạm vi release và các JEP đã được tích hợp.
- [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) — tính năng standard JavaDoc.
- [Oracle Java 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html) — cú pháp `///`, links, tags, tables và fenced code.
- [Oracle Java 23 — Javadoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html) — quy tắc Markdown/traditional comments.
- [Oracle Java 23 — javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — compile, preview, `-proc` và xử lý annotation.
- [OpenJDK JDK-8321314](https://bugs.openjdk.org/browse/JDK-8321314) — annotation processing không còn tự khởi chạy theo classpath mặc định.

### JEP ngôn ngữ và thư viện

- [JEP 455 — Primitive Types in Patterns, instanceof, and switch](https://openjdk.org/jeps/455) — preview Java 23; [JEP 532](https://openjdk.org/jeps/532) — preview thứ năm JDK 27.
- [JEP 476 — Module Import Declarations](https://openjdk.org/jeps/476) — preview Java 23; [JEP 511](https://openjdk.org/jeps/511) — final Java 25.
- [JEP 482 — Flexible Constructor Bodies](https://openjdk.org/jeps/482) — preview Java 23; [JEP 513](https://openjdk.org/jeps/513) — final Java 25.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods](https://openjdk.org/jeps/477) — preview Java 23; [JEP 512](https://openjdk.org/jeps/512) — compact source final Java 25.
- [JEP 466 — Class-File API](https://openjdk.org/jeps/466) — preview Java 23; [JEP 484](https://openjdk.org/jeps/484) — final Java 24.
- [JEP 473 — Stream Gatherers](https://openjdk.org/jeps/473) — preview Java 23; [JEP 485](https://openjdk.org/jeps/485) — final Java 24.
- [JEP 481 — Scoped Values](https://openjdk.org/jeps/481) — preview Java 23; [JEP 506](https://openjdk.org/jeps/506) — final Java 25.
- [JEP 480 — Structured Concurrency](https://openjdk.org/jeps/480) — preview Java 23; [JEP 533](https://openjdk.org/jeps/533) — preview thứ bảy JDK 27.
- [JEP 469 — Vector API](https://openjdk.org/jeps/469) — incubator Java 23; [JEP 537](https://openjdk.org/jeps/537) — incubator thứ mười hai JDK 27.

### JVM, di trú và tình trạng cập nhật

- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) và [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490).
- [JEP 471 — Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) và [JEP 498 — Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498).
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454) — final Java 22, thay thế off-heap Unsafe.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — Class-File/Gatherers final, ZGC và Unsafe.
- [Oracle — Java 25 Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html) — tính năng ngôn ngữ final Java 25.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — final features và **Graal JIT experimental removed**.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — preview primitive patterns/Structured Concurrency và Vector incubator hiện hành.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — xác nhận tình trạng JDK 27.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK còn nhận bản vá bảo mật.
