# Java 23 là mốc kiến thức; ví dụ dùng JDK mới hơn phải ghi rõ phiên bản

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Định hướng Java 23.
>
> **Mục tiêu:** đọc Java 23 như một **mốc lịch sử để hiểu hướng phát triển Java hiện đại**, nhận biết tính năng **chuẩn / preview / incubator / deprecated / chỉ có ở JDK sau**, rồi viết ví dụ và hướng dẫn chạy có **nhãn phiên bản chính xác**. Trọng tâm là các ý tưởng còn áp dụng hiện nay: Markdown Javadoc, công cụ, thư viện chuẩn, tiến hóa ngôn ngữ, quản lý phụ thuộc và nâng cấp runtime.

**Phạm vi cập nhật: 29/11/2026.** Java 23 được phát hành ngày **17/09/2024** và có **12 JEP**. Nó là **feature release không LTS**, không phải lựa chọn mặc định để triển khai ứng dụng mới lâu dài vào cuối năm 2026. Nhiều ý tưởng của Java 23 đã trở thành API/ngôn ngữ chuẩn ở **JDK 24 hoặc JDK 25**; một số khác vẫn **preview/incubator ở JDK 27**. Vì vậy, **“được giới thiệu ở Java 23” không đồng nghĩa “đang chuẩn hóa ở Java 23” hoặc “chỉ có thể dùng trên JDK 23”**.

**Nguyên tắc biên soạn và học tập của bài:** mọi ví dụ dựa vào tính năng theo phiên bản đều phải có **nhãn JDK**, trạng thái ở JDK đó, lệnh **biên dịch**, lệnh **chạy**, yêu cầu preview/incubator nếu có và **hướng sử dụng ở JDK hiện hành**. Không đưa một đoạn code từ JDK 27 vào bài Java 23 rồi mặc nhiên trình bày như thể chạy trên JDK 23.

## 1. Vì sao phải xem Java 23 là mốc kiến thức?

Một bản Java có thể có giá trị học tập sau khi chu kỳ hỗ trợ của nó đã kết thúc. Java 23 minh họa rất rõ quá trình từ **ý tưởng/JEP** đến **API/cú pháp chuẩn hóa**:

~~~text
                 JDK 23 — 17/09/2024
                   /    |       \
                  /     |        \
         Đã chuẩn     Preview      Incubator
         ngay 23      tại 23       tại 23
            |            |             |
      Markdown Javadoc   |         Vector API
            |            |             |
         Dùng tiếp   Có thể đổi API   Tiếp tục incubate
            |         qua JDK khác     đến JDK 27
            |
        JDK 24: Class-File API, Stream Gatherers thành chuẩn
        JDK 25: module import, compact source, constructor bodies,
                Scoped Values thành chuẩn
        JDK 27: primitive patterns và Structured Concurrency
                vẫn preview; Vector API vẫn incubator
~~~

**Học mốc** giúp hiểu lý do một API được thiết kế và tác động tới ứng dụng; **dùng trong sản phẩm** phải căn cứ vào **phiên bản đang chạy**, vendor, maintenance policy, mức ổn định và test thực tế.

Ba câu hỏi phải luôn tách biệt:

1. **Tính năng bắt đầu xuất hiện ở phiên bản nào?** Ví dụ `Markdown Documentation Comments` từ JDK 23.
2. **Nó có trạng thái gì tại phiên bản đó?** `JEP 467` đã là tính năng chuẩn; `JEP 476` mới là preview.
3. **Hiện nay dùng như thế nào?** Module import đã chuẩn trong JDK 25; cấu trúc preview JDK 23 phải được biên dịch lại khi chuyển sang compiler mới.

### 1.1. Nguồn đáng tin khi phiên bản thay đổi

Đối với mỗi tính năng, ưu tiên:

- **OpenJDK JEP**: JEP số mấy, tên tính năng, Release, trạng thái Preview/Incubator/Final.
- **Oracle/OpenJDK JDK release notes** của phiên bản **GA** và **bản cập nhật**: những điểm đã phát hành hoặc bị xóa.
- **Java Language Updates**, **Javadoc**, **API Specification** của đúng release.
- **Migration Guide**: khác biệt behavior, runtime options, deprecations và hạn chế compatibility.
- **Compiler và JVM thực tế**: `javac --version`, `java --version`, test source và artifacts được deploy.

Không coi blog, slide giới thiệu tính năng hoặc đoạn mã chạy trên **early-access build** là bằng chứng rằng tính năng đó đã chuẩn khi một bản JDK được phát hành chính thức.

## 2. Bốn trạng thái khác nhau cần nắm

| Trạng thái | Ý nghĩa | Cách dùng đúng |
| --- | --- | --- |
| **Standard / Final** | Đã là phần được hỗ trợ trong Java SE hoặc JDK release tương ứng | Sử dụng theo Java API/Language Specification, không cần `--enable-preview` chỉ vì tính năng này |
| **Preview** | Cú pháp/API được thử nghiệm qua JEP 12, **có thể thay đổi hoặc rút lại** | Chỉ dùng với đúng JDK và `--enable-preview` khi biên dịch/chạy; kiểm tra lại trên JDK sau |
| **Incubator** | API trong module incubating, không có cam kết tính ổn định như Java SE standard | Thêm module như `--add-modules jdk.incubator.vector`, xem đúng tài liệu JEP và thử theo JDK |
| **Deprecated for removal** | API đã được đánh dấu có thể loại bỏ, không còn là lựa chọn cho code mới | Lập kế hoạch thay thế bằng API được hỗ trợ; kiểm tra runtime warnings và release notes |

**Không đánh đồng**:

- `--enable-preview` áp dụng cho **preview** của đúng Java release, **không** phải cách bật mọi incubator.
- `--add-modules` giải quyết module incubating hoặc modules không resolve tự động, **không** tự biến preview language syntax thành standard.
- Một API standard có thể được deprecate sau đó; “standard” không có nghĩa bất biến mãi mãi.
- “Đã xuất hiện trong JEP” không bảo đảm mọi provider, architecture, framework hoặc Java distribution đều hỗ trợ cùng tính năng ở cùng ngày.

### 2.1. Một ví dụ về tên giống nhau nhưng trạng thái khác nhau

**JEP 473** ở **JDK 23** là **Stream Gatherers (Second Preview)**. Đến **JDK 24**, **JEP 485** chuẩn hóa Stream Gatherers. Vì vậy:

- Một đoạn dùng `Stream.gather` **trên JDK 23** cần preview.
- Một đoạn dùng `Stream.gather` **trên JDK 24+** không cần preview vì riêng API này đã chuẩn.
- Không nên viết “Stream Gatherers là tính năng preview của Java” trong tài liệu hiện hành mà không nêu rõ **JDK 23**.

## 3. Ma trận đầy đủ 12 JEP của Java 23 và trạng thái tới JDK 27

| JEP trong JDK 23 | Tính năng / trạng thái **tại JDK 23** | Trạng thái và cách hiểu **đến JDK 27** |
| --- | --- | --- |
| **455** | Primitive Types in Patterns, `instanceof`, `switch` — **first preview** | Vẫn **fifth preview** ở JDK 27 (**JEP 532**); chưa trình bày như cú pháp chuẩn |
| **466** | Class-File API — **second preview** | **Chuẩn từ JDK 24**, **JEP 484** |
| **467** | Markdown Documentation Comments — **chuẩn từ JDK 23** | Dùng được trên các JDK mới qua `javadoc`; không cần preview |
| **469** | Vector API — **eighth incubator** | **Twelfth incubator** ở JDK 27, **JEP 537**; module và API còn đang phát triển |
| **471** | Deprecate Memory-Access Methods in `sun.misc.Unsafe` for Removal — **quyết định deprecation** | Từ **JDK 24/JEP 498** có runtime warnings; chuyển sang `VarHandle`/FFM, không dùng API này cho code mới |
| **473** | Stream Gatherers — **second preview** | **Chuẩn từ JDK 24**, **JEP 485** |
| **474** | Generational ZGC mặc định khi **chọn ZGC** | Từ JDK 24/**JEP 490** chế độ non-generational bị loại bỏ; không đồng nghĩa ZGC là default GC |
| **476** | Module Import Declarations — **first preview** | **Chuẩn từ JDK 25**, **JEP 511** |
| **477** | Implicitly Declared Classes and Instance Main Methods — **third preview** | **Chuẩn từ JDK 25**, đổi tên **Compact Source Files and Instance Main Methods**, **JEP 512** |
| **480** | Structured Concurrency — **third preview** | **Seventh preview** tại JDK 27, **JEP 533**; các signature/API đã và có thể còn thay đổi |
| **481** | Scoped Values — **third preview** | **Chuẩn từ JDK 25**, **JEP 506**; dùng API `java.lang.ScopedValue` của JDK 25+ |
| **482** | Flexible Constructor Bodies — **second preview** | **Chuẩn từ JDK 25**, **JEP 513** |

**Đặc biệt dễ nhầm:** JDK 23 có **3 nội dung đã có hiệu lực không phải preview** trong bộ JEP của nó: JEP 467 (Markdown Javadoc), JEP 471 (deprecation chính thức), JEP 474 (đổi default mode của ZGC). Nhưng JEP 471/474 là **thay đổi trạng thái/VM**, không phải các API ngôn ngữ mới. Đừng nói tất cả 12 JEP đều là preview hoặc tất cả đều “final feature”.

### 3.1. Cách đọc mốc cũ và mốc hiện hành

Ví dụ một tài liệu viết năm 2024: “Class-File API là second preview trong JDK 23.” Đây là **sự thật lịch sử**.

Một tài liệu hướng dẫn người dùng JDK 27 hôm nay phải viết:

> Class-File API được thử nghiệm ở JDK 23 qua JEP 466; **đã chuẩn hóa ở JDK 24 qua JEP 484**. Ví dụ sau sử dụng **API chuẩn của JDK 24+**.

Tương tự, với Structured Concurrency **không** thay “preview” bằng “final” chỉ vì đã tồn tại qua nhiều JDK: release notes **JDK 27** vẫn ghi **seventh preview (JEP 533)**.

## 4. Quy tắc gắn nhãn phiên bản cho mọi đoạn code

Trong một tài liệu kỹ thuật, đặt **metadata ngay cạnh ví dụ**, không để người đọc phải đoán từ tiêu đề của cả khóa học:

| Trường gợi ý | Nội dung |
| --- | --- |
| **Ví dụ** | Tên file hoặc phần chức năng |
| **Yêu cầu JDK** | `23`, `24+`, `25+` hoặc chính xác `27` |
| **Trạng thái tại JDK đó** | Standard / Preview / Incubator |
| **Lệnh compile** | Lệnh `javac` có `--release`/`--enable-preview` phù hợp |
| **Lệnh run** | Lệnh `java` và các options cần thiết |
| **Tương thích** | Cần recompile? Cú pháp/API có đổi không? |
| **Mục tiêu** | Học lịch sử hay áp dụng trong dự án hiện tại? |

Một cách ghi nhãn rõ ràng:

~~~text
[CODE — JDK 23 — STANDARD]
[CODE — JDK 23 — PREVIEW: --enable-preview]
[CODE — JDK 24+ — STANDARD: JEP 485]
[CODE — JDK 25+ — STANDARD: JEP 506]
[DISCUSSION — JDK 27 — SEVENTH PREVIEW: JEP 533]
~~~

**Không dùng nhãn `Java 23+`** cho đoạn code chỉ có thể biên dịch trên JDK 25+, và cũng không dùng dấu `+` nếu các bản JDK sau có breaking changes trong giai đoạn preview.

## 5. Ví dụ A — Markdown Javadoc: tính năng chuẩn ngay từ JDK 23

**Phiên bản:** JDK 23+ · **Trạng thái:** Standard · **JEP:** 467 · **Preview flag:** Không cần.

Markdown documentation comments sử dụng **những dòng liên tiếp bắt đầu bằng `///`**. Javadoc chuẩn của JDK 23 và các phiên bản mới có thể diễn giải Markdown theo CommonMark với phần mở rộng hỗ trợ tag/link của Javadoc.

### 5.1. Mã chạy được: `LineItem.java`

~~~java
/// Một dòng hàng bất biến của đơn đặt hàng.
///
/// - Mã hàng `sku` không được rỗng.
/// - Số lượng `quantity` không được âm.
///
/// Ví dụ:
///
///     LineItem item = new LineItem("SKU-42", 3);
///
/// @param sku mã hàng do hệ thống định nghĩa
/// @param quantity số lượng, lớn hơn hoặc bằng 0
public record LineItem(String sku, int quantity) {
    public LineItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
    }
}
~~~

**Chạy trên JDK 23** hoặc JDK mới hơn:

~~~bash
java --version
javac --release 23 -encoding UTF-8 LineItem.java
javadoc -encoding UTF-8 -d docs LineItem.java
~~~

Mã `record` bản thân là tính năng chuẩn từ trước JDK 23. Phần **mới của JDK 23 trong ví dụ** là định dạng **`///` Markdown Javadoc**: công cụ `javadoc` có thể tạo HTML document từ các dòng này.

**Không cần** `--enable-preview` để biên dịch hoặc xuất tài liệu Markdown Javadoc trên JDK 23+. Với ứng dụng đang biên dịch `--release 17` bằng JDK 27, cần kiểm tra hành vi của công cụ `javadoc` và chính sách build; `///` là cú pháp Javadoc của **tool hiện đại**, không biến các API mới thành sẵn có trong nền Java 17.

### 5.2. Tránh lỗi khi viết Markdown Javadoc

- Các dòng `///` của cùng một comment phải **liền nhau**. Một **dòng trống thật** ngăn cách hai cụm sẽ ngắt comment; muốn thêm dòng trống vào nội dung, viết một dòng chỉ có `///`.
- Dấu đầu dòng, danh sách, tiêu đề, đoạn code có định dạng Markdown; không bắt buộc dùng HTML thủ công cho mọi trường hợp.
- Vẫn có thể dùng Javadoc block tags như `@param`, `@return`, `@throws`; không làm mất contract mô tả API.
- Không tự copy một file `README.md` vào source rồi kỳ vọng mọi đường dẫn hình/link sẽ hoạt động chính xác trong context Javadoc; cần xem link resolution.
- `javadoc` xử lý comment, **không** phải trình phân tích hợp đồng bảo mật. Thông tin tham số/quyền trong docs phải trùng với code và tests.

**Bài học về versioning:** một nguồn thông tin từng giới thiệu “Markdown Javadoc mới trong Java 23” vẫn đúng; nhưng tài liệu mới **không gọi JEP 467 là preview** và không bắt người dùng JDK 27 bật một flag không cần thiết.

## 6. Ví dụ B — Module import trong JDK 23 (preview), rồi chuyển sang JDK 25 (standard)

**Phiên bản lần đầu:** JDK 23 · **Trạng thái lúc đó:** Preview (JEP 476). **Từ JDK 25:** Standard (JEP 511).

### 6.1. Tệp `ModuleImport23.java`

~~~java
// JDK 23: module-import là PREVIEW.
// JDK 25+: cùng cú pháp cơ bản đã là STANDARD.
import module java.base;

public class ModuleImport23 {
    public static void main(String[] args) {
        List<String> values = List.of("gamma", "alpha", "beta");
        System.out.println(values.stream().sorted().toList());
    }
}
~~~

Vì `import module java.base;` cho phép dùng tên các public types được các package của module này export, source không phải liệt kê riêng `java.util.List`. Tuy nhiên, import không đồng nghĩa tự tạo một **named module** hoặc tự thêm toàn bộ module dependencies của ứng dụng.

**Trên JDK 23 — JEP 476 Preview:**

~~~bash
# javac/java PHẢI là từ JDK 23.
javac --release 23 --enable-preview ModuleImport23.java
java --enable-preview ModuleImport23
~~~

Kết quả mong đợi:

~~~text
[alpha, beta, gamma]
~~~

**Trên JDK 25 hoặc mới hơn — JEP 511 Standard:** Biên dịch lại từ chính source với `javac` của runtime đích:

~~~bash
# JDK 25 hoặc mới hơn.
javac --release 25 ModuleImport23.java
java ModuleImport23
~~~

Không cần preview chỉ vì `import module`. Nếu dùng `javac` của JDK 27 với `--release 25`, compiler phải đảm bảo target theo public Java SE 25; không nên dùng code này để suy rằng các tính năng preview mới của JDK 27 cũng được phép.

### 6.2. Hai điều cần tránh

1. **Không chạy class file preview build bằng JDK 23 trên JDK 25** rồi thêm `--enable-preview` để cố “sửa”. Preview class files gắn với Java release tương ứng; **phải biên dịch lại** từ source theo bản JDK mới.
2. **Không thay `import module` thành `requires`** trong `module-info.java`. `import` quyết định tên type khả dụng trong source; `requires` khai báo quan hệ module/reads khi ứng dụng là một **named module**.

Khi nhiều module export cùng một simple class name, module-import-on-demand có thể gây ambiguity. Với thư viện production, dùng single-type import hoặc fully qualified name nếu cần rõ ràng.

## 7. Ví dụ C — Stream Gatherers: bản JDK 24+ chuẩn, không nhầm với JDK 23 preview

**Mã sau:** JDK 24+ · **Trạng thái:** Standard · **JEP:** 485. **Không chạy nguyên mã dưới nhãn JDK 23 chuẩn.**

Với Stream Gatherers, có thể tạo các intermediate operations mới, chẳng hạn chia một stream thành cửa sổ cố định.

**Tệp `Window24.java`:**

~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class Window24 {
    public static void main(String[] args) {
        List<List<Integer>> windows = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(windows);
    }
}
~~~

**Chạy bằng JDK 24+**:

~~~bash
javac --release 24 Window24.java
java Window24
~~~

Kết quả:

~~~text
[[1, 2], [3, 4], [5]]
~~~

**Mốc phát triển:** JDK 23 có **JEP 473 — Stream Gatherers (Second Preview)**, nên code sử dụng API này lúc đó phải theo phiên bản preview; **JDK 24/JEP 485** là lần chuẩn hóa. Không sao chép ví dụ API Preview cũ mà không so với API chuẩn.

**Khi ứng dụng chạy JDK 21:** `Stream.gather` chưa thuộc Java SE 21. Có thể viết logic tương đương bằng vòng lặp hoặc thư viện hiện có; không dán source Java 24 vào project `--release 21` rồi bật `--enable-preview` để mong method mới xuất hiện.

## 8. Ví dụ D — Scoped Values: chỉ trình bày bản chuẩn JDK 25+

**Mã sau:** JDK 25+ · **Trạng thái:** Standard · **JEP:** 506. **Không phải ví dụ chạy JDK 23 không preview.**

Scoped Values giúp truyền một giá trị theo **dynamic scope** khi xử lý request; thích hợp với dữ liệu như trace ID hoặc context bất biến. JDK 23 giới thiệu **third preview (JEP 481)**, nhưng ví dụ production nên chọn API cuối cùng của **JDK 25**.

**Tệp `ScopedTrace25.java`:**

~~~java
public class ScopedTrace25 {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE_ID, "trace-42").run(
                ScopedTrace25::logContext);
    }

    private static void logContext() {
        System.out.println(TRACE_ID.get());
    }
}
~~~

**Chạy bằng JDK 25+**:

~~~bash
javac --release 25 ScopedTrace25.java
java ScopedTrace25
~~~

Kết quả:

~~~text
trace-42
~~~

**Không cần** `--enable-preview` cho riêng `ScopedValue` trên JDK 25+. Tuy nhiên nếu code **còn kết hợp `StructuredTaskScope`**, phần Structured Concurrency ấy **vẫn là preview ở JDK 27** và có thể đòi preview flags riêng. **Một chương trình dùng cả API chuẩn lẫn API preview không tự trở thành “100% standard”.**

**Cảnh báo thiết kế:** Scoped Values truyền giá trị theo phạm vi; chúng **không tự tạo authorization** và không làm dữ liệu nhạy cảm an toàn chỉ bằng cách lưu ở một context. Context phải bất biến hoặc được kiểm soát phù hợp, quyền truy cập vẫn cần kiểm tra ở tầng ứng dụng.

## 9. Ví dụ E — Compact Source Files: chuẩn từ JDK 25, không viết như JDK 23

**Mã sau:** JDK 25+ · **Trạng thái:** Standard · **JEP:** 512. Dạng JDK 23/JEP 477 chỉ là third preview.

**Tệp `Hello25.java`:**

~~~java
void main() {
    System.out.println("Hello from a compact source file");
}
~~~

**Chạy trên JDK 25+**:

~~~bash
java Hello25.java
~~~

Đây là một **compact source file** với instance main, **không cần khai báo class bao ngoài**. Source-file mode của `java` có từ JDK 11; điểm mới được chuẩn hóa ở JDK 25 là dạng source/entry point tiện cho người học.

JDK 23 từng gọi là **Implicitly Declared Classes and Instance Main Methods (Third Preview, JEP 477)**. **Không gọi mã JDK 25 “một preview Java 23”** khi dùng thực tế vào cuối 2026.

### 9.1. Thay đổi về `IO` không được mang nguyên từ preview cũ

Trong giai đoạn thử nghiệm, các helper I/O đã thay đổi qua JDK. **JDK 25/JEP 512** đặt class `IO` ở `java.lang` và **không còn tự động static-import** `println`/`readln` vào compact source file. Muốn dùng helper này trên JDK 25+:

~~~java
void main() {
    IO.println("Hello");
}
~~~

Hoặc dùng `System.out.println` như ví dụ chính để không phụ thuộc vào hành vi auto-import của các phiên bản preview cũ. **Đừng dùng `java.io.IO` của một ví dụ JDK 24 preview như thể nó là API chuẩn JDK 27**.

## 10. Hai nhóm vẫn đang phát triển tới JDK 27: không dán lại code preview JDK 23

### 10.1. Primitive Types in Patterns, `instanceof`, `switch`

- **JDK 23:** JEP 455 — first preview.
- **JDK 24:** JEP 488 — second preview.
- **JDK 25:** JEP 507 — third preview.
- **JDK 26:** JEP 530 — fourth preview.
- **JDK 27:** JEP 532 — **fifth preview**.

Tính năng mở rộng pattern matching và `switch` cho primitive types, có các yêu cầu về conversions, tính tổng quát (exhaustiveness) và matching. **Chưa nên mô tả như cú pháp Java SE đã hoàn thiện ở JDK 27**.

Nếu phải thử prototype trên JDK 27:

~~~bash
# Minh họa FLAGS, không phải mẫu source JDK 23.
javac --release 27 --enable-preview PrimitivePatterns27.java
java --enable-preview PrimitivePatterns27
~~~

`PrimitivePatterns27.java` là **tên placeholder của bài thực hành riêng**, không phải file có sẵn trong bài này. Cần kiểm tra cú pháp JEP 532/JLS của **JDK 27** trước khi viết phần source. Không mang một đoạn JEP 455 preview từ JDK 23 sang JDK 27 rồi giả định không phải sửa.

### 10.2. Structured Concurrency

- **JDK 23:** JEP 480 — third preview.
- **JDK 24:** JEP 499 — fourth preview.
- **JDK 25:** JEP 505 — fifth preview.
- **JDK 26:** JEP 525 — sixth preview.
- **JDK 27:** JEP 533 — **seventh preview**.

Ý tưởng **quản lý vòng đời nhóm tác vụ như một cấu trúc** vẫn rất có giá trị: task cha chịu trách nhiệm chờ/hủy/cập nhật lỗi của các child tasks. Nhưng **API và chi tiết `StructuredTaskScope` trong các preview đã thay đổi**.

Vì vậy, đối với bài định hướng:

- Mô tả **nguyên tắc**: structured lifetime, cancellation, error propagation, observability.
- Nếu viết code ví dụ, **gắn JDK 27 + JEP 533**, dùng đúng Javadoc/JEP của version đó và bật preview.
- Không ghi ví dụ dùng `StructuredTaskScope.ShutdownOnFailure` ở JDK cũ như một recipe áp dụng nguyên trạng cho JDK 27.
- Nếu không cần preview trong sản phẩm, có thể tổ chức tasks theo API chuẩn hiện có, nhưng không gọi chúng là JEP 533.

### 10.3. Vector API

- **JDK 23:** `jdk.incubator.vector` — JEP 469, eighth incubator.
- **JDK 27:** JEP 537, twelfth incubator.

**Không trình bày Vector API là standard Java SE ở JDK 27.** Bản incubator có thể phát triển theo Project Panama/Valhalla và cách tối ưu CPU; tùy ứng dụng, cần đo hiệu năng thực tế và có fallback.

Nếu cần thử đúng module incubating trên một JDK hỗ trợ:

~~~bash
# Các lệnh là mẫu tùy module tồn tại trong JDK đang dùng.
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
~~~

`VectorDemo.java` chỉ là **placeholder của một bài riêng**. Không tự gắn `--enable-preview` thay cho `--add-modules`; nếu ứng dụng còn dùng tính năng preview khác thì phải cấp đúng flags của **hai nhóm**.

## 11. JDK 23 có thay đổi runtime vẫn quan trọng: ZGC và Unsafe

### 11.1. JEP 474: Generational ZGC mặc định **khi chọn ZGC**

Ở JDK 23, JEP 474 đổi **mode mặc định của ZGC** sang **generational**. Nhưng:

~~~text
Không đồng nghĩa:
  JDK 23 dùng ZGC làm garbage collector mặc định cho mọi chương trình.

Đúng là:
  Khi ứng dụng chọn ZGC, mode generational là mặc định ở JDK 23.
~~~

Từ **JDK 24/JEP 490**, **non-generational ZGC bị loại bỏ**. Với runtime mới, dùng `-XX:+UseZGC` nếu chọn ZGC và kiểm tra GC logs; đừng tiếp tục xây config phụ thuộc vào việc bật/tắt mode cũ qua `ZGenerational`.

~~~bash
# Ví dụ trên JDK 24+ khi ứng dụng đã quyết định chọn ZGC.
java -XX:+UseZGC -Xlog:gc -jar app.jar
~~~

Lệnh trên là **minh họa chính sách cấu hình**, không phải một test benchmark cho mọi workload; `app.jar` là placeholder. Một workload có thể phù hợp G1 hơn ZGC; chọn theo pause time, CPU, heap size, throughput và memory headroom. **JDK 27/JEP 523** còn đưa G1 thành collector mặc định ở mọi môi trường, không biến ZGC thành default.

### 11.2. JEP 471: bắt đầu loại bỏ phụ thuộc vào Unsafe memory-access

**JDK 23/JEP 471** đánh dấu **các memory-access methods của `sun.misc.Unsafe`** là deprecated for removal. **JDK 24/JEP 498** bổ sung runtime warning cho các lời gọi trong phạm vi bị ảnh hưởng.

Các hướng thay thế **đã chuẩn hóa và còn phù hợp**:

| Nhu cầu cũ | API mới nên ưu tiên | Tại sao |
| --- | --- | --- |
| Field/array access, CAS, access modes | `VarHandle` / `java.util.concurrent.atomic` | Có mô hình memory ordering và type safety rõ |
| Off-heap allocation và access | `java.lang.foreign.MemorySegment`, `Arena` | Có bounds/lifetime, FFM đã final từ JDK 22 |
| Java object serialization/performance hacks | Phiên bản library được bảo trì, APIs chuẩn | Tránh phụ thuộc vào layout/JVM internals |

Dùng `jdeps --jdk-internals` để rà static dependencies, kết hợp runtime test với `--sun-misc-unsafe-memory-access=debug` khi tìm call sites trên JDK 24+. Không dùng `--sun-misc-unsafe-memory-access=allow` như biện pháp migration dài hạn.

**Mốc phải ghi đúng:** JDK 23 **deprecate**, JDK 24 **thêm runtime warning**. Viết “JDK 23 tự phát cảnh báo runtime giống JEP 498” là sai phiên bản.

## 12. Những kiến thức liên quan Java 23 nên dùng và không nên dùng hiện nay

| Nhóm | Nên làm trong dự án mới | Không nên làm |
| --- | --- | --- |
| Markdown Javadoc | Viết `///` và @tags rõ nghĩa trong API docs | Nhầm nó là preview và thêm flag không cần |
| Module imports | Dùng cú pháp final **JDK 25+** khi giúp code dễ đọc | Copy preview JDK 23 mà không test name resolution |
| Stream Gatherers | Dùng API chuẩn **JDK 24+** khi intermediate operation phù hợp | Gắn vĩnh viễn `--enable-preview` chỉ cho Gatherers |
| Class-File API | Dùng API chuẩn **JDK 24+** cho tooling bytecode | Dùng APIs JEP 466 preview cũ theo mù quáng |
| Scoped Values | Dùng API chuẩn **JDK 25+** với scope rõ | Giữ signature preview JDK 23 mà không kiểm tra breaking changes |
| Compact source files | Dùng JDK 25+ cho scripts/giảng dạy | Tưởng mọi class nên bỏ khai báo class bao ngoài |
| Flexible constructor bodies | Dùng cú pháp chuẩn **JDK 25+** nếu thực sự cần khởi tạo trước `super(...)` | Sao chép Java 23 preview mà không kiểm tra luật constructor |
| Primitive patterns | Coi **JDK 27 preview**, cân nhắc policy | Quảng cáo là chuẩn và build không flag |
| Structured Concurrency | Nắm semantics, thử JDK27 preview có test | Đặt `StructuredTaskScope` preview trong thư viện không chấp nhận breaking changes |
| Vector API | Benchmark API incubator có fallback | Giả định tối ưu vector luôn nhanh trên mọi CPU/JDK |
| ZGC | Đo bằng công cụ, hiểu generational-only ở JDK mới | Duy trì cờ non-generational đã bị xóa |
| Unsafe memory access | Migrate sang `VarHandle`/FFM hoặc update library | Duy trì internal APIs không được hỗ trợ |

### 12.1. Một ví dụ “không phải lỗi Java 23 nhưng không nên dùng”

**String Templates** từng được preview ở **JDK 21/22** nhưng **không nằm trong 12 JEP JDK 23**, vì thiết kế preview trước đó đã được rút khỏi hướng phát hành này. Đừng đưa ví dụ `STR."..."` cũ vào bài Java 23 và ghi nhãn “Java 23 standard”. Nếu cần string interpolation hôm nay, dùng APIs có hợp đồng hiện hành như `String.format`, `formatted` hoặc formatter/template engine đã được duy trì, tùy nhu cầu escaping/security.

## 13. Chiến lược chạy ví dụ đúng release

### 13.1. Kiểm tra bản JDK thật đang dùng

~~~bash
java --version
javac --version
javadoc --version
~~~

Cũng cần kiểm tra `JAVA_HOME` và PATH trong terminal, IDE, CI runner, build tool, Docker image. Lệnh `java` và `javac` có thể đến từ **hai JDK khác nhau**; chương trình chạy bằng một JVM khác có thể tạo kết quả khác.

### 13.2. Bảng lệnh kiểm thử theo JDK

| Mục tiêu | Biên dịch | Chạy | Trạng thái |
| --- | --- | --- | --- |
| Markdown Javadoc JDK23 | `javac --release 23 LineItem.java` | `javadoc -d docs LineItem.java` | JDK 23 standard |
| Module Import JDK23 | `javac --release 23 --enable-preview ModuleImport23.java` | `java --enable-preview ModuleImport23` | JDK 23 preview |
| Gatherers JDK24 | `javac --release 24 Window24.java` | `java Window24` | JDK 24 standard |
| Module Import JDK25 | `javac --release 25 ModuleImport23.java` | `java ModuleImport23` | JDK 25 standard, **recompile** |
| Scoped Values JDK25 | `javac --release 25 ScopedTrace25.java` | `java ScopedTrace25` | JDK 25 standard |
| Compact Source JDK25 | `java Hello25.java` (source launcher) | Cùng lệnh | JDK 25 standard |
| Structured Concurrency JDK27 | `javac --release 27 --enable-preview ...` | `java --enable-preview ...` | JDK 27 preview; source riêng theo JEP533 |

**Các lệnh trên giả định công cụ `javac`/`java` tương ứng với target**. Ví dụ không chạy `javac --release 25` bằng compiler JDK 23 rồi chờ nó hiểu source release 25. Hơn nữa, một Java 23 preview class file **không được xem là binary portable** sang Java 25/27; cách đúng là **recompile source** theo API cuối cùng.

### 13.3. Incubator có một kiểu lệnh khác

Khi dùng `jdk.incubator.vector`:

~~~bash
# Dùng với JDK cung cấp module incubating này.
javac --add-modules jdk.incubator.vector VectorDemo.java
java --add-modules jdk.incubator.vector VectorDemo
~~~

Không cần nhầm `--add-modules` và `--enable-preview`: chúng xử lý hai bài toán khác nhau. Nếu source thực tế dùng thêm preview syntax thì compiler/runtime cần cả flags tương ứng; đừng tự áp một flag cho mọi JEP.

### 13.4. Vì sao `javac --release` không phải phép màu?

`javac --release N` định hướng source/language/API target **trong phạm vi compiler hỗ trợ**. Nó **không**:

- Bổ sung API mới của JDK 24 vào một runtime JDK 21.
- Làm một class preview JDK 23 trở thành class chuẩn của JDK 27.
- Thay phiên bản GC, tzdb, provider bảo mật hoặc module system trên runtime.
- Thực thi benchmark thay cho người học.
- Bảo đảm không có phụ thuộc native/third-party incompatible.

Luôn kết hợp **compile check** với **runtime/integration check**, đặc biệt khi triển khai trên JDK khác máy build.

## 14. Phân biệt ba lớp tương thích khi nâng JDK

~~~text
                    Source Code
                        │
         ┌──────────────┴─────────────┐
         │                            │
  Compile-time checks           Dependency analysis
         │                      jdeps / jdeprscan
         │                            │
         └──────────────┬─────────────┘
                        │
                    JVM target
                        │
          Startup + module linkage + flags
                        │
       Integration / security / regression tests
                        │
               Đo GC, latency, memory
~~~

| Lớp | Câu hỏi | Một ví dụ Java 23 → JDK mới |
| --- | --- | --- |
| **Source** | Cú pháp/API còn biên dịch không? | Module import preview23 đã final25; phải recompile và có thể sửa imports |
| **Binary** | Class files đã build cũ còn load/link được không? | Preview class files có ràng buộc phiên bản; không dùng binary preview23 trên JDK27 |
| **Behavioral** | Kết quả/semantics runtime còn phù hợp không? | ZGC generational-only ở JDK24; Unsafe warnings; locale/tzdb update |
| **Operational** | Runtime, flags, container, libraries có được hỗ trợ không? | JDK23 non-LTS; chọn bản JDK có chính sách bảo trì/vá bảo mật |

Đặc biệt, **JDK 25 là LTS** ở các vendor có chương trình hỗ trợ LTS tương ứng; JDK 27 là feature release mới hơn. Khi chọn production runtime, **đọc chính sách hỗ trợ của đúng vendor và bản vá**, đừng chỉ nhìn ngày GA hoặc tên “LTS”.

## 15. Mẫu ghi chú phiên bản có thể tái sử dụng trong team

Đối với mọi ví dụ có preview/incubator, nên lưu một bảng cạnh mã nguồn hoặc trong tài liệu:

~~~yaml
lesson: "Markdown Javadoc"
introduced_in: 23
jdk_for_example: 23
status_on_example_jdk: "standard"
preview_flag_required: false
current_status_at_jdk_27: "standard"
minimum_supported_jdk: 23
source_file: "LineItem.java"
compile: "javac --release 23 LineItem.java"
verify: "javadoc -d docs LineItem.java"
~~~

Đây là **metadata mẫu cho người học**, **không phải một YAML file mới được tạo trong module**. Nên phân biệt `minimum_supported_jdk` với `jdk_for_example`: một JEP xuất hiện ở JDK 23 không có nghĩa dự án muốn hỗ trợ từ Java 8 có thể sử dụng trực tiếp tính năng đó.

Đối với preview:

~~~yaml
lesson: "Module Imports — historical preview"
introduced_in: 23
jdk_for_example: 23
status_on_example_jdk: "preview"
preview_flag_required: true
current_status_at_jdk_27: "standard since 25"
source_file: "ModuleImport23.java"
compile: "javac --release 23 --enable-preview ModuleImport23.java"
run: "java --enable-preview ModuleImport23"
migration: "Recompile with JDK 25+ without preview"
~~~

**Quy tắc:** metadata phải đi cùng bài viết thực tế. Nếu mượn một ví dụ từ JDK 25, hãy ghi rõ **JDK 25+** ngay trong text, không chỉ trong một YAML hoặc tên file mà người dùng không nhìn thấy.

## 16. Kế hoạch học Java 23 theo hướng còn hữu ích

Một thứ tự học khuyến nghị:

1. **Mốc và trạng thái**: đọc 12 JEP, phân biệt standard/preview/incubator/deprecation.
2. **Markdown Javadoc — JDK 23 standard**: viết tài liệu API và dùng `javadoc`.
3. **Stream Gatherers / Class-File API — JDK 24 standard**: thử API cuối cùng, không phụ thuộc bản preview cũ.
4. **Module imports / compact source / flexible constructor bodies / Scoped Values — JDK 25 standard**: giải quyết bài toán thực tế bằng API chuẩn.
5. **Structured Concurrency / primitive patterns — JDK 27 preview**: học hướng thiết kế và thử nghiệm theo JEP mới nhất, không phụ thuộc binary preview cũ.
6. **Vector API — JDK 27 incubator**: chỉ thử sau khi có workload cần SIMD và phép đo phù hợp CPU.
7. **ZGC và Unsafe**: đọc thay đổi vận hành, dọn flags và dependencies legacy trước khi nâng.
8. **Tooling / CI**: `javac --release`, `jdeps --jdk-internals`, `jdeprscan`, integration tests trên bản JDK thực.

Cách tiếp cận này tận dụng giá trị của **Java 23 như cột mốc phát triển** mà vẫn giữ tài liệu **đúng với JDK hiện hành**.

## 17. Lỗi diễn giải thường gặp

| Phát biểu sai | Cách hiểu đúng |
| --- | --- |
| “Có trong JEP JDK 23 là Java 23 standard.” | JDK 23 có standard, preview, incubator, deprecation và runtime changes |
| “`Stream.gather` vẫn preview trên Java 27 vì nó preview ở Java 23.” | Stream Gatherers **đã standard JDK 24** |
| “Class-File API mới từ Java 23, mọi ví dụ JEP 466 đều chạy nguyên trên JDK 27.” | JEP 466 là preview; dùng **JEP 484 standard từ JDK 24** |
| “Module imports luôn cần `--enable-preview`.” | Chỉ cần ở JDK 23/24; **standard JDK 25+** |
| “Scoped Values preview mãi.” | **Standard JDK 25**; structured concurrency dùng kèm vẫn preview nếu có |
| “Structured Concurrency final vì đã preview nhiều lần.” | **Seventh preview JDK 27**, JEP 533 |
| “Vector API là Java SE standard sau 12 lần incubator.” | **Vẫn incubator JDK 27** |
| “Primitive type patterns đã final JDK 27.” | **Fifth preview JDK 27**, JEP 532 |
| “JDK 23 mặc định chạy ZGC.” | JEP 474 chỉ đổi **mode của ZGC khi được chọn** |
| “Kể từ JDK 23 mọi Unsafe invocation bị runtime warning.” | JDK23 **deprecate methods**; **JDK24 JEP498** thêm runtime warnings |
| “`--enable-preview` của JDK27 giúp chạy preview class build bằng JDK23.” | Preview bị ràng buộc release; **biên dịch lại** |
| “Java 23 không LTS, mọi kiến thức đều hết giá trị.” | Markdown Javadoc vẫn chuẩn và nhiều JEP đã chuẩn hóa trong JDK 24/25 |
| “`java --source 23` giống `javac --release 23`.” | `java` source launcher và `javac` compiler có options/mục đích khác nhau |
| “Cứ đặt tất cả ví dụ trong một file Java23 để chạy chung.” | Nên tách theo **version/API status**, nhất là các nhóm preview thay đổi |
| “String Templates là tính năng Java 23 chuẩn.” | Preview cũ bị rút; không đưa ví dụ `STR` vào code hiện hành |

## 18. Bộ kiểm thử phiên bản cho tài liệu và CI

Để khóa học có thể được bảo trì sau một bản Java mới, hãy thiết kế **test matrix**:

| Test | JVM/compiler | Nội dung | Kết quả mong muốn |
| --- | --- | --- | --- |
| T01 | JDK 23 | `javadoc -d docs LineItem.java` | Xuất HTML từ `///` không preview |
| T02 | JDK 23 | Compile `ModuleImport23` **không** preview | Compiler từ chối cú pháp preview |
| T03 | JDK 23 | Compile `ModuleImport23` **có** preview | Biên dịch/chạy, in `[alpha, beta, gamma]` |
| T04 | JDK 24 | `Window24` standard | In `[[1, 2], [3, 4], [5]]` |
| T05 | JDK 25 | Recompile `ModuleImport23` không preview | Thành công với JEP511 standard |
| T06 | JDK 25 | `ScopedTrace25` | In `trace-42` |
| T07 | JDK 25 | `Hello25.java` | Chạy không preview |
| T08 | JDK 27 | Tạo và compile source dùng primitive patterns JEP532 | Cần preview flags, đúng source version |
| T09 | JDK 27 | Build Structured Concurrency JEP533 | Vẫn preview; không dùng snippets cũ chưa xác minh |
| T10 | JDK 27 | Kiểm tra module Vector API | Vẫn incubating; cần module theo chính sách JDK |
| T11 | JDK 24+ | Test runtime dùng Unsafe memory-access | Quan sát warning/call sites đúng JEP498 |
| T12 | JDK 24+ | Chọn ZGC | Generational-only, không dựa non-gen option cũ |
| T13 | JDK mục tiêu | `jdeps --jdk-internals` + `jdeprscan` | Kiểm kê third-party dependencies |
| T14 | JDK mục tiêu | Startup + integration + performance | Xác minh behavioral compatibility |

**Tại sao không chạy một test matrix chỉ bằng JDK 27?** Nó giúp xác minh tính hiện hành nhưng **không chứng minh** một câu “JDK 23 preview” là đúng cú pháp/flags ở năm 2024. Nếu cần kiểm chứng lịch sử, chạy **JDK 23 trong môi trường thực hành cô lập**, không dùng làm runtime production mới.

### 18.1. Đề xuất báo cáo kết quả kiểm thử

~~~text
Example: ModuleImport23
Claim: preview JDK 23, standard JDK 25+
Environment:
  JDK23: build/vendor = ...
  JDK25: build/vendor = ...
Files:
  ModuleImport23.java
Evidence:
  javac 23: preview required = yes
  javac 25: preview required = no
  output: [alpha, beta, gamma]
Migration:
  recompile from source on JDK25+
Result:
  pass / fail / skipped with reason
~~~

Không viết kết quả `pass` nếu chưa chạy kiểm thử. Nội dung bài học cung cấp **lệnh và đầu ra kỳ vọng**, còn quá trình QA thực tế cần bản JDK tương ứng và hệ thống CI riêng.

## 19. Thực hành và câu hỏi ôn tập

**Bài 1 — phân loại.** Trong 12 JEP của JDK 23, chỉ ra một JEP standard, một preview ngôn ngữ, một preview library, một incubator và một JEP về deprecation. Giải thích vì sao loại nào cũng có thể xuất hiện trong release notes.

**Bài 2 — Markdown Javadoc.** Tạo `LineItem.java` với `///`, tiêu đề Markdown, danh sách và `@param`. Chạy `javadoc` và kiểm tra HTML được sinh; thử chèn một dòng trống **không có `///`** xem comment bị ngắt ra sao.

**Bài 3 — preview của JDK 23.** Biên dịch `ModuleImport23.java` một lần không có preview và một lần có preview. Ghi lại compiler diagnostics. Tại sao code không cần `--enable-preview` khi recompile bằng JDK 25?

**Bài 4 — so sánh API preview/final.** Tìm JEP 473 (JDK 23) và JEP 485 (JDK 24). Viết `Window24.java`, nêu vì sao version label phải là JDK 24+.

**Bài 5 — Scoped Values.** Chạy `ScopedTrace25.java` trên JDK 25+ và mô tả khi nào binding tồn tại. Có nên dùng nó thay kiểm tra quyền người dùng không? Vì sao?

**Bài 6 — compact source.** Chạy `Hello25.java` trên JDK 25; chỉnh thành `IO.println`, giải thích việc `IO` không còn được auto static import như trong một số bài preview trước.

**Bài 7 — bản JDK 27.** Tra release notes và phân loại **JEP 532**, **JEP 533**, **JEP 537**. Viết ba nhãn ví dụ chuẩn `[CODE/DISCUSSION — JDK ...]`; không đặt tên “standard”.

**Bài 8 — ZGC.** Một file JVM options từ JDK 23 có `-XX:+UseZGC` và `-XX:-ZGenerational`. Điều nào không còn phù hợp ở JDK 24+? Thử startup ở runtime đích và sửa config theo release notes.

**Bài 9 — Unsafe.** Phân biệt JEP 471 (JDK 23) và JEP 498 (JDK 24). Đưa ra cách tìm thư viện phụ thuộc gọi `Unsafe` bằng `jdeps` và runtime diagnostics.

**Bài 10 — xây metadata.** Với một ví dụ muốn giới thiệu API `ClassFile`, điền: `introduced_in`, `jdk_for_example`, `status_on_example_jdk`, `preview_flag_required`, `migration`. Chọn JDK 24+ làm bản standard thay vì mượn preview JDK 23.

**Bài 11 — nâng cấp.** Một dự án build Java 21, người phát triển thấy ví dụ module import JDK 25 và copy vào source target 21. Vì sao `--enable-preview` không giúp? Đề xuất hai hướng: nâng target theo policy hoặc giữ imports chuẩn hiện có trên JDK 21.

**Bài 12 — review tài liệu.** Đánh dấu câu nào phải sửa: “Scoped Values là preview ở Java 23”, “Scoped Values vẫn preview ở Java 27”, “Javadoc Markdown chuẩn từ Java 23”, “Structured Concurrency standard ở Java 27”. Giải thích mỗi kết luận với JEP/version.

## 20. Danh mục nguồn chính thức theo mốc

1. [OpenJDK — JDK 23 Project](https://openjdk.org/projects/jdk/23/) và [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): 12 JEP, ngày GA 17/09/2024 và trạng thái gốc.
2. [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-23.html): tổng quan về language, library, tools, deprecations và runtime.
3. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467) và [Oracle JDK 23 Javadoc Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): `///` đã standard JDK 23.
4. [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476) và [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): preview JDK 23, final JDK 25.
5. [OpenJDK JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) và [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): preview JDK 23, final JDK 25.
6. [OpenJDK JEP 466 — Class-File API (Second Preview)](https://openjdk.org/jeps/466) và [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard JDK 24.
7. [OpenJDK JEP 473 — Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) và [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): standard JDK 24.
8. [OpenJDK JEP 481 — Scoped Values (Third Preview)](https://openjdk.org/jeps/481) và [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): standard JDK 25.
9. [OpenJDK JEP 482 — Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) và [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): standard JDK 25.
10. [OpenJDK JEP 455 — Primitive Types in Patterns](https://openjdk.org/jeps/455) và [JEP 532 — Fifth Preview](https://openjdk.org/jeps/532): vẫn preview tại JDK 27.
11. [OpenJDK JEP 480 — Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) và [JEP 533 — Seventh Preview](https://openjdk.org/jeps/533): vẫn preview tại JDK 27.
12. [OpenJDK JEP 469 — Vector API (Eighth Incubator)](https://openjdk.org/jeps/469) và [JEP 537 — Twelfth Incubator](https://openjdk.org/jeps/537): vẫn incubator tại JDK 27.
13. [OpenJDK JEP 471 — Deprecate Unsafe Memory-Access Methods for Removal](https://openjdk.org/jeps/471), [JEP 498 — Runtime Warnings](https://openjdk.org/jeps/498): xác định đúng JDK 23 deprecation và JDK 24 warnings.
14. [OpenJDK JEP 474 — Generational ZGC by Default](https://openjdk.org/jeps/474), [JEP 490 — Remove Non-Generational ZGC](https://openjdk.org/jeps/490): lịch sử tùy chọn collector và cách nâng cấp.
15. [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html), [JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): kiểm tra tính năng đã chuẩn hóa và những preview/incubator còn hiệu lực.
16. [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html), [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): tình trạng JEP ở runtime hiện hành.
17. [Oracle — ScopedValue JDK 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): ví dụ code dùng API chuẩn hiện hành.
18. [Oracle — JEP 12: Preview Features](https://openjdk.org/jeps/12) và [OpenJDK — JEP 11: Incubator Modules](https://openjdk.org/jeps/11): lý do phải gắn release và lệnh chạy đúng loại thử nghiệm.

**Ghi nhớ:** **Java 23 là mốc kiến thức, không phải chiếc nhãn phiên bản dùng cho mọi ví dụ mới.** **Markdown Javadoc đã standard từ JDK 23**; **Class-File API và Stream Gatherers standard từ JDK 24**; **Module Imports, Compact Source Files, Flexible Constructor Bodies và Scoped Values standard từ JDK 25**; còn **Primitive Patterns và Structured Concurrency vẫn preview, Vector API vẫn incubator ở JDK 27**. Hãy ghi **phiên bản, trạng thái, lệnh compile/run, giới hạn tương thích và hướng migration** ngay cạnh từng ví dụ, đồng thời chọn runtime còn được duy trì để triển khai.
