# Cách đọc đặc tả, API Docs và ghi chú tương thích

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Định hướng Java 23.
>
> **Mục tiêu:** biết tìm đúng nguồn tài liệu Java, phân biệt quy tắc đặc tả với API và hành vi triển khai, truy vết vòng đời một tính năng từ Java 23 đến JDK đang sử dụng, và biến thông tin về tính tương thích thành quyết định build/test/nâng cấp có căn cứ.
>
> **Mốc đối chiếu:** 29/11/2026. Java 23 phát hành tháng 9/2024, **không phải LTS**; dòng Eclipse Temurin 23 kết thúc hỗ trợ từ tháng 3/2025. Tại thời điểm này, **JDK 27** là bản Java SE mới nhất đã phát hành và **JDK 25** là bản LTS mới nhất của Oracle. Vì vậy, tài liệu Java 23 được dùng để hiểu nguồn gốc và tái hiện hành vi đúng phiên bản; khi viết ứng dụng mới hoặc nâng cấp, phải so sánh với tài liệu **JDK đích đang được hỗ trợ**. Nguồn: [Temurin Support](https://adoptium.net/support/), [Java SE Downloads](https://www.oracle.com/java/technologies/downloads/), [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

## 1. Đọc tài liệu Java theo câu hỏi cần trả lời

Một câu hỏi như “Java 23 có hỗ trợ tính năng X không?” thường có **nhiều câu trả lời khác nhau**: tính năng có mặt ở dạng preview hay chuẩn? `javac` có biên dịch nó không? JVM nào chạy được bytecode? API thuộc Java SE hay chỉ thuộc một JDK cụ thể? Và cơ chế còn được bảo trì hiện nay không?

| Câu hỏi của người phát triển | Nguồn nên mở đầu | Thông tin cần ghi lại |
| --- | --- | --- |
| Cú pháp này hợp lệ theo Java 23 hay 27? | **Java Language Specification (JLS)** của release đích; Language Updates | Ngữ pháp, type checking, preview của release đó |
| Class file hoặc quy tắc nạp lớp có hợp lệ? | **Java Virtual Machine Specification (JVMS)** | Major/minor version, linking, verification, runtime behavior |
| Phương thức, class, module này có tồn tại? | **API Documentation** của đúng release | Signature, module, `@since`, trạng thái preview/deprecated, hợp đồng API |
| Vì sao Java thêm hoặc thay đổi tính năng? | **JEP** (JDK Enhancement Proposal) và release notes | Động cơ, mục tiêu, lịch sử preview, JEP chính thức gắn với release |
| Lệnh `javac`, `java`, `javadoc`, `jdeps` nhận cờ gì? | **JDK Tool Specifications** của phiên bản công cụ | Cú pháp cờ, giới hạn và tác dụng của từng tùy chọn |
| Nâng từ JDK cũ sang JDK mới có nguy cơ gì? | **Release Notes, Migration Guide**, mục Removed/Deprecated | API bị loại bỏ, thay đổi hành vi, cờ JVM, bảo mật, hành động kiểm thử |
| Chạy trên OpenJDK/Temurin/Oracle JDK có khác biệt? | Tài liệu **vendor** + compatibility notes | Cấu hình, nhà cung cấp, cập nhật bảo mật, công cụ/feature tùy bản phân phối |

**Quy tắc dùng nguồn:** JEP giải thích **đề xuất và hành trình của tính năng**; JLS/JVMS và API Specification ở **release đích** mô tả hợp đồng cần tuân thủ. Release notes bổ sung thay đổi vận hành, vấn đề tương thích và khác biệt triển khai. Không lấy một bài blog về Java 23 thay cho đặc tả chính thức của JDK 27.

### 1.1. Danh mục tài liệu gốc đáng ghim

| Loại tài liệu | Java 23 | JDK 27 (mốc hiện hành) |
| --- | --- | --- |
| Trang tài liệu trung tâm | [JDK 23 Documentation](https://docs.oracle.com/en/java/javase/23/) | [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/) |
| Danh mục đặc tả | [JDK 23 Specifications](https://docs.oracle.com/en/java/javase/23/docs/specs/index.html) | [JDK 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html) |
| API Docs | [API 23](https://docs.oracle.com/en/java/javase/23/docs/api/) | [API 27](https://docs.oracle.com/en/java/javase/27/docs/api/) |
| Tính năng ngôn ngữ qua các phiên bản | [Language Changes 23](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html) | [Language Changes by Release 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) |
| Lệnh JDK | [JDK 23 Tool Specifications](https://docs.oracle.com/en/java/javase/23/docs/specs/man/index.html) | [JDK 27 Tool Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/man/index.html) |
| Preview API | [Preview List 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html) | [Preview List 27](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) |
| Deprecated API | [Deprecated List 23](https://docs.oracle.com/en/java/javase/23/docs/api/deprecated-list.html) | [Deprecated List 27](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html) |
| Hướng dẫn chuyển phiên bản | [JDK 23 Migration Guide](https://docs.oracle.com/en/java/javase/23/migrate/) | [JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/) |

**Đừng bỏ phần số phiên bản trong URL.** Đường dẫn `/java/javase/23/` và `/java/javase/27/` có ý nghĩa như hai bản đặc tả khác nhau; tìm kiếm trên web có thể tự đưa bạn đến bản mới nhất, trong khi dự án đang chạy một JDK cũ.

## 2. Đọc Java Language Specification (JLS) sao cho đúng

**JLS** định nghĩa ngôn ngữ Java: cú pháp, kiểu, chuyển đổi, biểu thức, câu lệnh, generic, overload resolution, kiểm tra lúc compile và quy tắc ngữ nghĩa liên quan. Khi câu hỏi là “đoạn code này hợp lệ về mặt ngôn ngữ không?”, bắt đầu ở JLS.

Cách đọc một quy tắc cụ thể:

1. Mở [JLS Java SE 23](https://docs.oracle.com/javase/specs/jls/se23/html/index.html) hoặc [JLS Java SE 27](https://docs.oracle.com/javase/specs/jls/se27/html/index.html) theo mục tiêu.
2. Dùng mục lục để tìm **Lexical Structure**, **Types**, **Conversions and Contexts**, **Statements**, **Expressions** hay phần liên quan. Đọc phần **định nghĩa/điều kiện áp dụng**, không chỉ ví dụ.
3. Kiểm tra phần **Preview Features** và tài liệu preview riêng của **đúng release**. Một cú pháp được mô tả trong JLS preview của Java 23 không tự động là cú pháp chuẩn ở Java 27.
4. Với một thay đổi quan trọng, so sánh ngôn ngữ và các điều kiện ràng buộc ở hai edition; ghi rõ release đầu tiên hỗ trợ dạng chuẩn.

### Ví dụ: Module Import Declarations qua nhiều release

Ở **Java 23**, `import module java.base;` được đưa vào **preview** qua [JEP 476](https://openjdk.org/jeps/476). Java 24 tiếp tục preview theo [JEP 494](https://openjdk.org/jeps/494). Tới **Java 25**, tính năng trở thành chuẩn theo [JEP 511](https://openjdk.org/jeps/511), tiếp tục sử dụng trong JDK 27.

`import module java.base;` cho phép import các package được export từ một module theo quy tắc Java; đây **không phải** câu lệnh khai báo module `module-info.java`. Trong mã mới dùng JDK 25+, tra JLS của đúng bản Java đang biên dịch để xem cú pháp chuẩn; không bê cấu hình `--enable-preview` dành cho Java 23 sang JDK 27.

Ví dụ mã có thể dùng trên Java 25+:

```java
import module java.base;

public class ImportedModule {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        System.out.println(names);
    }
}
```

Ví dụ này nhằm minh họa lịch sử **preview → chuẩn**. Nếu phải chạy trên Java 21 hoặc Java 23, hãy dùng import chuẩn thông thường của release đó, chẳng hạn `import java.util.List;`, hoặc kiểm thử riêng tính năng preview đúng JDK 23.

## 3. Đọc Java Virtual Machine Specification (JVMS) khi nghiên cứu bytecode

**JVMS** mô tả cấu trúc class file, load/link/initialize, kiểu dữ liệu và tập lệnh bytecode, xác minh và mô hình thực thi. Nó giúp giải thích vì sao **source cùng biên dịch được** nhưng class file không được JVM cũ chấp nhận.

- [JVMS SE 23](https://docs.oracle.com/javase/specs/jvms/se23/html/index.html) dành cho JVM Java 23.
- [JVMS SE 27](https://docs.oracle.com/javase/specs/jvms/se27/html/index.html) dành cho JVM Java 27.
- ``4.1 The ClassFile Structure`` quy định cách đọc `major_version` và `minor_version`.

| Runtime Java | Major class file thông thường | Giá trị minor thông thường |
| --- | ---: | ---: |
| Java 21 | 65 | 0 |
| **Java 23** | **67** | **0** |
| Java 24 | 68 | 0 |
| Java 25 | 69 | 0 |
| Java 27 | 71 | 0 |

Từ Java 12 trở đi, class file có thể mang **minor = 65535** để đánh dấu phụ thuộc preview của release tương ứng. Chẳng hạn, class file `67.65535` dùng preview Java 23 **không thể nạp bằng JVM 24/25/27**, kể cả bật `--enable-preview` của runtime mới; cần cập nhật source và biên dịch lại theo trạng thái tính năng ở release mới.

Kiểm tra một class đã biên dịch. Tạo `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Java documentation");
    }
}
```

Sau đó chạy:

```bash
javac --version
javac --release 23 Hello.java
javap -verbose Hello
```

Trong kết quả `javap -verbose`, tìm `major version: 67` và `minor version: 0` cho class thông thường được biên dịch target 23. Nếu compiler mới của bạn không còn hỗ trợ `--release 23`, hãy dùng JDK/toolchain tương thích; kiểm tra `javac --help` để biết các release hợp lệ.

**Một giới hạn cần nhớ:** major/minor hợp lệ chỉ xác nhận **khả năng đọc class format**. Phụ thuộc thư viện, version API, module graph, native library và hành vi JVM vẫn cần kiểm chứng thực tế. `UnsupportedClassVersionError` khác với `NoSuchMethodError` dù cả hai có thể xảy ra khi nâng/hạ phiên bản Java.

## 4. Đọc API Docs: hợp đồng phương thức và trạng thái API

API Docs (JavaDoc HTML) không chỉ là danh sách tên class. Để chọn một API, hãy đọc theo các lớp thông tin sau:

1. **Module và package:** API thuộc `java.base`, một module Java SE khác hay module `jdk.*`? Module `jdk.*` thuộc phạm vi JDK cụ thể và không nhất thiết hiện diện trên mọi bản triển khai Java SE.
2. **Declaration và signature:** tên đầy đủ, generic type, overload, nullable contract (nếu được mô tả), tham số, kiểu trả về và checked exceptions.
3. **`@since`/Since:** chỉ phiên bản đầu tiên công bố API được mô tả; **không** đảm bảo API vẫn có cùng hợp đồng ở mọi bản sau hoặc hoạt động với mọi runtime.
4. **`@Deprecated`/Deprecated và `forRemoval`:** phân biệt API bị khuyên tránh sử dụng với API có kế hoạch loại bỏ. Khi có phần **For Removal**, mức ưu tiên thay thế cao hơn.
5. **Preview/incubating/experimental:** tìm nhãn `PREVIEW`, phần **Preview API**, module `jdk.incubator.*`, và ghi chú của **release hiện hành**.
6. **Throws, Implementation Requirements, Implementation Notes, API Notes:** xác định lời hứa chuẩn và phần giải thích triển khai. Không lấy mô tả của một implementation note làm bảo đảm chung cho mọi nhà cung cấp JDK.
7. **See Also, Specification và liên kết JEP:** theo về nguồn đặc tả để hiểu trường hợp biên, thay đổi hợp đồng và lịch sử ra đời.

### 4.1. Phân biệt Java SE API và JDK-specific API

Trang đầu [API 23](https://docs.oracle.com/en/java/javase/23/docs/api/) và [API 27](https://docs.oracle.com/en/java/javase/27/docs/api/) chia nhóm **Java SE** (modules thường bắt đầu bằng `java.`) với **JDK** (modules thường bắt đầu bằng `jdk.`). Khi đóng gói runtime bằng `jlink`, hoặc khi ứng dụng chạy trên bản phân phối JRE tùy biến, **phải kiểm tra module thực sự có trong runtime**.

Tránh phụ thuộc package nội bộ không được hỗ trợ (như `jdk.internal.*`, `sun.*`) nếu không có hợp đồng API công khai rõ ràng. Dùng [`jdeps --jdk-internals`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) để phát hiện nhiều dạng phụ thuộc tĩnh; đối với reflection hoặc class loading động phải kiểm tra bổ sung.

### 4.2. So sánh API theo release để tránh kết luận sai

Ví dụ tiêu biểu:

| Tính năng/API | Java 23 | Java 24 | Tại JDK 27 | Kết luận khi đọc tài liệu |
| --- | --- | --- | --- | --- |
| **Markdown Javadoc comments** ([JEP 467](https://openjdk.org/jeps/467)) | **Chuẩn** từ 23 | Chuẩn | Chuẩn | Dùng `///` với tool JDK 23+; không cần cờ preview |
| **Class-File API** (`java.lang.classfile`; JEP 466/484) | **Second Preview** | **Chuẩn** | Chuẩn | Dùng API chuẩn trên 24+, tránh giữ class preview của 23 |
| **Stream Gatherers** (`java.util.stream.Gatherers`; JEP 473/485) | **Second Preview** | **Chuẩn** | Chuẩn | Tính năng chuẩn từ 24, không có trong Java 21 API |
| **Module Import Declarations** (JEP 476/511) | **Preview** | Second Preview | Chuẩn từ 25 | Đổi cách build theo release sử dụng |
| **Primitive types in patterns** (JEP 455/532) | **Preview** | Second Preview | **Fifth Preview** | Không mặc định xem là ổn định ở JDK 27 |

Đây là ví dụ vì sao **tên tính năng giống nhau chưa đủ**. “Có trong Java 23” có thể chỉ là preview trong JDK 23, còn API/cú pháp phải sử dụng theo hợp đồng của một release sau khi được chuẩn hóa. Nguồn đối chiếu: [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html), [Preview API 23](https://docs.oracle.com/en/java/javase/23/docs/api/preview-list.html), [JEP 484](https://openjdk.org/jeps/484), [JEP 485](https://openjdk.org/jeps/485).

### 4.3. Deprecated chưa chắc đã removed

Khi thấy cảnh báo deprecated:

- **Deprecated:** lời nhắc không nên viết thêm phụ thuộc mới; đọc đề xuất thay thế và phiên bản bắt đầu deprecated.
- **Deprecated for removal:** API có nguy cơ biến mất trong một release sau; đưa vào danh sách cần xử lý trước khi nâng runtime.
- **Removed:** API/công cụ đã không còn ở một release cụ thể; sửa code, dependencies hoặc thay thế chức năng trước khi triển khai trên release đó.

Một cảnh báo `@Deprecated` ở JDK 23 có thể đã trở thành **removed** ở JDK 27. Ngược lại, một API bị deprecated có thể vẫn còn trong bản mới nhưng không nên được chọn cho mã mới. Luôn mở **Deprecated List 27**, **Removed APIs 27** và release notes của các bản nằm giữa.

## 5. Đọc Javadoc Markdown trong Java 23: ví dụ thực hành

Một thay đổi **ổn định, còn áp dụng hiện nay** của Java 23 là [JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467). Từ JDK 23, `javadoc` standard doclet hiểu comment liền nhau bắt đầu bằng **`///`**, hỗ trợ CommonMark, link đến phần tử Java và JavaDoc tags.

Tạo `DisplayNames.java`:

```java
/// Công cụ tạo tên hiển thị.
///
/// Dùng [String#strip()] để loại khoảng trắng ở hai đầu.
public final class DisplayNames {
    private DisplayNames() {}

    /// Chuẩn hóa tên để hiển thị.
    ///
    /// @param raw tên đầu vào, không được `null`
    /// @return tên đã loại khoảng trắng đầu/cuối
    /// @throws NullPointerException nếu `raw` là `null`
    /// @since 23
    public static String normalize(String raw) {
        return raw.strip();
    }
}
```

Biên dịch và tạo tài liệu với **JDK 23 hoặc mới hơn**:

```bash
javac --version
javac --release 23 DisplayNames.java
javadoc -encoding UTF-8 -d docs -Xdoclint:all DisplayNames.java
```

Mở `docs/DisplayNames.html` để kiểm tra kết quả. `String#strip()` có từ Java 11, nên ví dụ không cần API preview. `@since 23` trong đoạn mã là **metadata do tác giả thư viện khai báo**: người viết API phải đặt đúng lần đầu API đó được phát hành, không nhầm nó với “JDK tối thiểu để biên dịch mã trong method”.

**Quy tắc cú pháp quan trọng:** mọi dòng thuộc cùng comment Markdown phải bắt đầu bằng `///`, kể cả dòng trống (viết `///`). Một dòng trắng hoàn toàn sẽ chia comment thành hai nhóm; nhóm đầu có thể không được liên kết với declaration bên dưới.

Java 23 vẫn hỗ trợ Javadoc truyền thống `/** ... */`. Chọn kiểu phù hợp coding conventions của nhóm; không cần chuyển toàn bộ tài liệu cũ chỉ vì JDK mới hỗ trợ Markdown. Tài liệu tham khảo: [Javadoc Markdown 23](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html), [Documentation Comment Specification 27](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html).

## 6. Đọc JEP theo vòng đời tính năng

JEP thường trả lời **vì sao** và **cái gì thay đổi**, nhưng không mặc định biến mọi ví dụ trên JEP thành API đã ổn định. Đọc theo trình tự:

1. Tìm JEP gắn với **release đang hỏi** qua release notes hoặc danh sách Language Changes, không tìm JEP chỉ theo từ khóa tên tính năng.
2. Đọc **Summary, Goals, Non-Goals, Motivation** để hiểu phạm vi và những điều JEP không hứa.
3. Xác định **Release/Status** và nhãn **Preview, Incubator, Experimental** nếu có; lưu ý một tính năng có thể đi qua **nhiều JEP khác nhau**.
4. Kiểm tra **Specification/Testing/Risks and Assumptions** nếu cần áp dụng trực tiếp.
5. Đối chiếu **JLS/JVMS/API Docs của release đích**; khi chưa có tài liệu chuẩn hóa cho bản đang chạy, không tự suy rằng preview cũ vẫn giữ cú pháp/API cũ.
6. Dành riêng phần quyết định cho **hỗ trợ runtime, bảo mật, hiệu năng, dependencies, CI**; JEP đơn lẻ không thay thế thử nghiệm trên deployment thực.

### 6.1. Ba chuỗi tiến hóa cần biết

**Chuỗi A — tính năng thành chuẩn:**

```text
Java 23: Module Imports — Preview (JEP 476)
       ↓
Java 24: Module Imports — Second Preview (JEP 494)
       ↓
Java 25: Module Imports — Chuẩn (JEP 511)
       ↓
Java 27: Dùng cú pháp chuẩn theo JLS 27
```

**Chuỗi B — API trở thành chuẩn sớm:**

```text
Java 23: Class-File API — Second Preview (JEP 466)
       ↓
Java 24: Class-File API — Chuẩn (JEP 484)
       ↓
Java 27: Tra API docs 27 trước khi viết code mới
```

**Chuỗi C — preview vẫn tiếp tục:**

```text
Java 23: Primitive patterns — Preview (JEP 455)
       ↓
Java 24: Second Preview (JEP 488)
       ↓
Java 25: Third Preview (JEP 507)
       ↓
Java 26: Fourth Preview (JEP 530)
       ↓
Java 27: Fifth Preview (JEP 532)
```

Ở chuỗi C, việc trải qua nhiều vòng preview **không đồng nghĩa** tính năng mặc nhiên đã ổn định. Đối chiếu [JDK 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) và [JDK 27 primitive patterns](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html).

## 7. Phân biệt preview, incubator, experimental và API chuẩn

| Nhãn/trạng thái | Nằm ở đâu? | Điều kiện sử dụng và rủi ro |
| --- | --- | --- |
| **Standard / Permanent** | JLS/JVMS/API chính thức của release | Dùng theo điều kiện version/API, không cần cờ preview chỉ vì ra mắt gần đây |
| **Language/API Preview** | JLS preview / Preview API List / JEP | Thông thường dùng `--enable-preview` với **đúng JDK và target release**; nguồn có thể thay đổi ở bản tiếp theo |
| **Incubator module** | Module tên `jdk.incubator.*` và tài liệu incubator | Thường cần khai báo module với `--add-modules`; khác với cờ preview |
| **Experimental VM feature** | Tài liệu JVM/vendor cho release cụ thể | Có thể cần `-XX:+UnlockExperimentalVMOptions` và option riêng; không biến ngôn ngữ thành preview |
| **Deprecated for removal** | Deprecated List/API Docs/release notes | Tồn tại trong release hiện tại nhưng cần kế hoạch loại bỏ phụ thuộc |

Ví dụ, `java.lang.classfile` thuộc API preview ở **JDK 23**, nhưng trở thành **API chuẩn ở JDK 24**. Trên JDK 27, hãy sử dụng mô tả API 27, thay vì dùng hướng dẫn build preview 23. Ngược lại, primitive patterns còn ở preview của JDK 27, nên cờ và đặc tả cần bám JDK 27.

Không gộp ba nhóm “preview”, “incubator” và “experimental” thành một tập cờ giống nhau. Cờ `--enable-preview` không kích hoạt module incubator hoặc mọi lựa chọn JVM. Cờ `--add-modules` cũng không tự bật preview của ngôn ngữ.

## 8. Đọc Release Notes và Migration Guide theo đường nâng cấp

Từ một dự án đang dùng Java 23, không nên chỉ mở một changelog Java 27. Hãy kiểm tra **chuỗi release 24 → 25 → 26 → 27** để phát hiện thay đổi đã xuất hiện ở bản trung gian. Với production cần duy trì lâu dài, hãy ưu tiên chọn một **dòng LTS còn được vendor bảo trì** (chẳng hạn JDK 25, hoặc JDK 21 khi hệ thống còn phụ thuộc API 21).

Một lần đọc release notes có hiệu quả nên ghi lại:

| Nhóm thay đổi | Cần tìm | Ảnh hưởng thực tế |
| --- | --- | --- |
| **New / Permanent Features** | Tính năng vừa chuẩn hóa; tên API mới | Có thể gỡ phụ thuộc preview khi mã đã được migrate |
| **Preview and Incubator** | Feature vẫn đang thử nghiệm, đổi API/signature | Recompile hoặc sửa source; kiểm tra flags |
| **Removed APIs / Components** | Class/module/tool đã bị loại bỏ | Source, plugin hoặc runtime có thể ngừng hoạt động |
| **Deprecated for Removal** | API, cờ JVM hoặc cơ chế không còn được khuyến khích | Tạo công việc chuyển đổi trước kỳ nâng cấp tiếp |
| **Compatibility Notes** | Charset, TLS/provider, GC, class loading, module access | Test tích hợp và hoạt động production |
| **Security Updates** | Thay đổi mặc định, thuật toán/provider | Test kết nối TLS, key management, cryptography |
| **Vendor Differences** | Cờ/kết quả thay đổi theo bản phân phối | Xác minh trên đúng runtime triển khai |

Ví dụ khi hệ thống chuyển qua **Java 24**, có những thay đổi runtime (như virtual threads với `synchronized`) không nhất thiết yêu cầu đổi cú pháp source, nhưng có thể ảnh hưởng hiệu năng/chẩn đoán. Khi khảo sát AOT hay mật mã hậu lượng tử của JDK mới, kiểm tra tài liệu triển khai và release notes của **bản runtime cụ thể** thay vì suy từ việc code compile thành công. Những khả năng này có điều kiện áp dụng riêng, không tự động là preview.

Các nguồn thực hành:

- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) cho mốc lịch sử.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) cho trạng thái hiện hành.
- [Migration Guide 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html) cho thứ tự nâng cấp, các thay đổi đáng chú ý, API bị loại bỏ và chuẩn bị migration.
- [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) cho lịch sử preview/permanent qua các release.

## 9. Dùng công cụ JDK kiểm tra những gì tài liệu dự báo

Tài liệu giúp xác định **giới hạn lý thuyết**; công cụ và test chứng minh artifact thực tế phù hợp.

### 9.1. Ghi lại phiên bản thực thi

```bash
java --version
javac --version
javadoc --version
```

Nếu dự án dùng Maven/Gradle, còn phải xác nhận JVM chạy tool, JDK toolchain dùng biên dịch và JVM dùng chạy test; ba bản này có thể khác nhau.

### 9.2. Kiểm tra phiên bản class file

```bash
javac --release 23 Hello.java
javap -verbose Hello
```

`--release 23` yêu cầu compiler hỗ trợ mức 23, đồng thời giới hạn source, bytecode và API Java SE theo Java 23. Nó **không chạy test trên JVM 23** và không bảo đảm tất cả thư viện bên thứ ba cũng được biên dịch target 23. Nếu đang dùng API preview của JDK 23, phải dùng đúng compiler/runtime 23 và cờ preview phù hợp; preview bytecode 23 sẽ không chạy được trên JDK 27.

### 9.3. Quét phụ thuộc JDK nội bộ và API deprecated

Sau khi ứng dụng đã có artifact `app.jar`:

```bash
# Phụ thuộc tĩnh vào API nội bộ của JDK.
jdeps --jdk-internals app.jar

# API Java SE đã deprecated trong bộ JDK đang chạy công cụ.
jdeprscan app.jar

# Chỉ API Java SE được đánh dấu deprecated for removal.
jdeprscan --for-removal app.jar
```

Phải bảo đảm đầy đủ classpath/module path cho những thư viện được phân tích nếu công cụ cần resolution. `jdeps` và `jdeprscan` là **phân tích tĩnh**, có thể bỏ sót phụ thuộc chỉ được nạp qua reflection, `ServiceLoader`, JNI hoặc cấu hình runtime. `jdeprscan` chỉ nhận diện API Java SE của JDK, không bao phủ deprecated annotations do thư viện bên thứ ba đặt ra.

Xem cú pháp và giới hạn của chính bản đang chạy: [JDK 27 jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html), [JDK 27 jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html).

## 10. Quy trình ra quyết định có thể tái sử dụng

Áp dụng quy trình **6 câu hỏi** trước khi chọn một API hoặc cú pháp có nguồn gốc từ Java 23.

1. **Phiên bản deploy nhỏ nhất là gì?** Ví dụ Java 21, 25 hay 27? Nhu cầu hỗ trợ khách hàng quan trọng hơn JDK mới nhất trên máy cá nhân.
2. **Tính năng nằm ở JLS, JVMS, API docs hay cờ JVM?** Chọn nguồn có hiệu lực đúng tầng (ngôn ngữ, bytecode, API, runtime).
3. **Trạng thái chính xác tại runtime đích?** Nếu preview ở 23 nhưng chuẩn ở 25, áp dụng hợp đồng/cách build 25; nếu vẫn preview ở 27, cân nhắc chính sách chấp nhận preview của dự án.
4. **Có yêu cầu API/module và vendor riêng không?** Ghi `@since`, package/module, deprecation, `--add-modules` hoặc các điều kiện quyền truy cập.
5. **Artifact có chạy trên mọi runtime mục tiêu không?** Chọn `--release` phù hợp, kiểm tra class major/minor, phụ thuộc và thực hiện ma trận test thật.
6. **Có rủi ro bảo trì không?** Kiểm tra release notes/migration guide và lịch cập nhật bảo mật của dòng JDK; ưu tiên giải pháp chuẩn và có đường nâng cấp.

### Ca học tập A — thư viện cần chạy trên Java 21

Một thư viện có yêu cầu chạy trên Java 21 nhưng nhóm build bằng JDK 27. Khi đọc API Docs 27, bạn thấy `Stream.gather(...)`. Tra lại lịch sử: Stream Gatherers chỉ trở thành API chuẩn từ **Java 24**. Vì vậy không thể chỉ dùng API này rồi biên dịch `--release 21`; compiler sẽ báo API không có. Lựa chọn là viết lại bằng API Java 21 hoặc tách riêng module/nhánh chỉ dùng cho runtime 24+.

### Ca học tập B — dự án đang dùng Class-File API từ JDK 23

Class-File API ở JDK 23 còn là **second preview**. Nếu dự án nâng lên JDK 25/27, hãy mở API Docs **của release mới** và JEP 484 để cập nhật signature nếu cần, biên dịch lại mã theo bản chuẩn, test tác vụ đọc/ghi/transformation class file và loại bỏ cờ preview cũ khi không còn dùng preview khác. Không giữ nguyên class preview `67.65535` rồi kỳ vọng JVM mới sẽ nạp được.

### Ca học tập C — viết Javadoc Markdown mới

Tính năng `///` đã chuẩn hóa ngay ở **JDK 23** và tiếp tục được hỗ trợ trên JDK 27. Nếu công cụ tạo tài liệu của nhóm chạy JDK 23+, có thể dùng cú pháp này. Vẫn cần kiểm tra Markdown rendering, JavaDoc tags và URL liên kết đến type; với pipeline cũ hơn JDK 23, nâng công cụ tài liệu hoặc tiếp tục dùng `/** ... */`.

## 11. Những lỗi đọc tài liệu thường gặp

| Sai lầm | Cách đọc/kiểm chứng đúng |
| --- | --- |
| Đọc tài liệu Java 23 rồi kết luận tính năng vẫn preview trên JDK 27 | Tra **release đích** và chuỗi JEP; xem mục Permanent/Preview của JDK 27 |
| Thấy JEP “Targeted” và xem mọi đoạn mã trong JEP là chuẩn vĩnh viễn | Kiểm tra JLS/JVMS/API Docs và release notes của release đã phát hành |
| Thấy `Since: 23` rồi cho rằng API chạy trên Java 21 với `--release 21` | `--release 21` chỉ cho phép API có trong Java 21; dùng target đủ mới hoặc thay API |
| Nghĩ class file Java 23 luôn chạy trên JVM 27 | Phân biệt class thường `67.0` với class phụ thuộc preview `67.65535`; kiểm tra dependency/API |
| Trộn lẫn `@Deprecated` và “đã bị xóa” | Đọc Deprecated List, Removed APIs và release notes của từng bản |
| Dùng hướng dẫn JVM flag từ blog cũ | Tra lệnh `java` và VM options của **đúng JDK/vendor**; xác minh cờ còn tồn tại |
| Chỉ nhìn `java --version` của terminal khi Gradle/Maven test sai | Kiểm tra compiler JDK, build toolchain, test runtime và JVM đóng gói riêng |
| Dùng `jdeps`/`jdeprscan` như bằng chứng ứng dụng chắc chắn chạy | Bổ sung unit/integration tests, kiểm tra reflection, JNI, dynamic loading và môi trường thực |

## 12. Bài tập thực hành: đọc tài liệu như một người bảo trì

**Bài 1 — truy vết lịch sử:** lập bảng ba cột `Java 23`, `Java 25` và `Java 27` cho **Module Imports**, **Class-File API** và **Primitive Patterns**. Ở từng ô, ghi trạng thái chuẩn/preview; đặt link JEP hoặc API Docs chứng minh. Giải thích vì sao cần nhiều hơn một link JEP.

**Bài 2 — kiểm chứng API:** chọn một phương thức Java SE được thêm sau Java 21, mở API Docs 27 và 21. Ghi `Since`, signature, module, điều kiện sử dụng; thử biên dịch cùng source với `--release 21` và một `--release` đủ mới. Phân biệt lỗi API chưa tồn tại với lỗi bytecode runtime.

**Bài 3 — sinh Javadoc:** tạo `DisplayNames.java` như mục 5 bằng JDK 23+, sinh HTML và xem link `String#strip()`; cố tình để một dòng trắng không có `///` giữa comment để quan sát sự khác biệt, sau đó khôi phục cú pháp đúng.

**Bài 4 — kế hoạch migration:** giả sử ứng dụng chạy JDK 23 và có plugin thao tác bytecode qua Class-File API preview. Viết checklist chuyển sang JDK 25 LTS: tìm tài liệu chính thức, xác định cần recompile gì, chọn `--release`, quét API deprecated, kiểm thử plugin và xác nhận JDK chạy trong môi trường production. Giải thích vì sao không đưa artifact preview 23 trực tiếp sang JVM 25.

### Câu hỏi tự kiểm tra

- Trường hợp nào dùng JLS, trường hợp nào dùng JVMS, và khi nào API Docs là nguồn trực tiếp nhất?
- Một JEP ghi “Preview” ở Java 23 có nghĩa gì nếu JDK 25 đã chuẩn hóa cùng tính năng?
- Tại sao `@since` chưa đủ chứng minh API tồn tại trên runtime cũ?
- Java SE API khác JDK-specific API ở điểm nào khi đóng gói runtime?
- Vì sao phải đọc Migration Guide ngoài release notes?
- Lệnh `jdeps --jdk-internals` phát hiện điều gì, và bỏ sót loại phụ thuộc nào?
- Vì sao `--release 23` không tương đương với test trên JVM 23?
- Giữa JDK 23 và JDK 27, vì sao tên tính năng “primitive patterns” không phải bằng chứng nó đã ổn định?

## 13. Nguồn chính thức và cách giữ tài liệu không lỗi thời

- [OpenJDK JEP Index](https://openjdk.org/jeps/0): tra JEP theo số và release; sử dụng như lịch sử thiết kế, đối chiếu với đặc tả đã phát hành.
- [Java SE Specifications (các edition)](https://docs.oracle.com/javase/specs/): chọn JLS/JVMS của đúng release.
- [JDK 23 Documentation](https://docs.oracle.com/en/java/javase/23/): bản lịch sử và thông số tool/API của JDK 23.
- [JDK 27 Documentation](https://docs.oracle.com/en/java/javase/27/): tài liệu release đang phát hành tại ngày đối chiếu.
- [Java 27 Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): trạng thái chuẩn/preview theo phiên bản.
- [JDK 23 Javadoc Markdown Guide](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): cú pháp `///` chuẩn hóa ở Java 23.
- [JDK 27 API Docs](https://docs.oracle.com/en/java/javase/27/docs/api/): contract/API, module, preview/deprecated của bản đích.
- [Oracle Migration Guide 27](https://docs.oracle.com/en/java/javase/27/migrate/index.html): hướng dẫn thực tế, các phần bị loại bỏ và kiểm tra khi nâng cấp.
- [Eclipse Adoptium Support](https://adoptium.net/support/): vòng đời cập nhật của các dòng Temurin.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/): xác nhận bản Java SE mới nhất và LTS tại thời điểm tra cứu.

**Kết quả cần đạt:** có khả năng mở **đúng edition** JLS/JVMS và API Docs, đọc JEP như tài liệu theo vòng đời, nhận ra preview/đã chuẩn hóa/đã deprecated, đối chiếu với Release Notes và Migration Guide, và dùng công cụ/CI để xác minh lựa chọn trên **JDK thực tế sẽ triển khai**. Khi Java có release mới sau ngày 29/11/2026, phải cập nhật **mốc version và nguồn đích** trước khi áp dụng các kết luận liên quan trạng thái tính năng.
