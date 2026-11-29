# Bật preview khi chạy source-file mode và JShell trên Java 24

## Mục tiêu bài học

Trong Java 24, bạn có thể chạy trực tiếp một file nguồn bằng `java TenFile.java` hoặc thử biểu thức trong JShell. Hai cách làm này rất tiện khi khảo sát tính năng mới, nhưng nếu ví dụ dùng một **preview feature của Java 24**, cần bật `--enable-preview` cho đúng công cụ và đúng phiên bản JDK. Bài học này thuộc chương **Cờ tính năng và tương thích**, tập trung vào thao tác, điều kiện hoạt động và cách xác minh thay vì chỉ ghi nhớ một tùy chọn lệnh.

Đọc xong, bạn có thể:

1. Phân biệt **chạy file nguồn trực tiếp** (source-file mode), **JShell REPL** và **bật preview**.
2. Chạy một chương trình Java 24 dùng *Simple Source Files and Instance Main Methods* (JEP 495) bằng `java --enable-preview`.
3. Thử *Module Import Declarations* (JEP 494) trong cả source-file mode và JShell 24.
4. Xử lý các lỗi liên quan đến vị trí tùy chọn, phiên bản JDK, compile/runtime và sự thay đổi trạng thái preview sau Java 24.

> **Phạm vi phiên bản:** Những ví dụ gắn nhãn *preview* dưới đây nói về **JDK 24**. Đây là cách làm hợp lệ khi cần thử hoặc duy trì mã có mục tiêu Java 24; không nên giữ nguyên yêu cầu bật preview cho một tính năng đã trở thành chính thức trên JDK mới hơn. Java 24 không phải bản LTS, vì vậy lựa chọn runtime cho sản phẩm cần đối chiếu phiên bản JDK đang được nhà cung cấp hỗ trợ và bản cập nhật bảo mật hiện hành.

## 1. Ba khái niệm độc lập cần nắm

| Khái niệm | Nó làm gì? | Có cần `--enable-preview` mặc định không? |
| --- | --- | --- |
| **Source-file mode** | `java` biên dịch nguồn để chạy ngay, không cần gọi `javac` thủ công; trên Java 24 còn hỗ trợ chạy chương trình nhiều file nguồn phụ thuộc nhau | **Không**. Chỉ cần bật preview nếu mã nguồn dùng tính năng preview |
| **JShell** | Môi trường REPL để nhập và đánh giá từng biểu thức, khai báo, lệnh hoặc đoạn mã (snippet) | **Không**. Bật preview khi muốn thử snippet sử dụng preview của JDK đang mở JShell |
| **Preview feature** | Tính năng ngôn ngữ hoặc API đã có triển khai và đặc tả thử nghiệm nhưng có thể thay đổi trước khi trở thành chính thức | **Có**. Phải bật cho bước biên dịch và chạy liên quan, theo đúng phiên bản |

Ví dụ, `java Hello.java` là cách chạy file nguồn ổn định, không phải tính năng preview của Java 24. Tương tự, `jshell` là công cụ chính thức từ nhiều phiên bản trước Java 24. `--enable-preview` mở các khả năng thử nghiệm **của release hiện tại**, không tự nâng cấp cú pháp hay biến API preview thành API lâu dài.

Trong **JDK 24**, một số ví dụ thích hợp để thực hành cờ này là:

- **JEP 494 — Module Import Declarations (Second Preview):** `import module java.base;` đưa các kiểu công khai từ những package được module xuất ra vào phạm vi import.
- **JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview):** viết `void main()` ở cấp file, không cần khai báo lớp tường minh.
- **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** và **JEP 492 — Flexible Constructor Bodies (Third Preview):** những tính năng ngôn ngữ khác cần kiểm tra đúng cú pháp Java 24.
- **JEP 478 (KDF API), JEP 487 (Scoped Values), JEP 499 (Structured Concurrency):** các API vẫn thuộc nhóm preview ở JDK 24; trạng thái có thể khác ở phiên bản mới hơn.

Ngược lại, **Stream Gatherers (JEP 485)**, **Class-File API (JEP 484)**, cải tiến pinning của virtual threads (JEP 491), AOT class loading/linking (JEP 483), và các thuật toán ML-KEM/ML-DSA (JEP 496/497) là những khả năng chính thức được bổ sung trong JDK 24; không bật `--enable-preview` chỉ vì đang dùng một trong các tính năng ấy. Cũng không nhầm cờ preview với `--add-modules` dùng cho một module incubator, hoặc cờ JVM riêng cho một cơ chế experimental.

Nguồn đối chiếu: [Oracle — Preview Features cho JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html), [Java 24 Language Changes](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html), [JDK 24 Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html).

## 2. Khóa đúng JDK 24 trước khi thực hành

Chạy ba lệnh sau trong cùng terminal dùng cho bài học:

```bash
java --version
javac --version
jshell --version
```

Ví dụ mong đợi: cả ba công cụ đều báo major version **24**. Nếu lệnh báo 21, 25 hoặc phiên bản khác, hãy chỉnh đường dẫn executable, cấu hình SDK/JDK của IDE hoặc môi trường terminal trước khi thử đoạn mã của Java 24. Máy có thể cài đồng thời nhiều JDK; `java`, `javac` và `jshell` không nhất thiết cùng nguồn cài đặt.

**Quy tắc quan trọng:** Một JDK mới hơn có thể hỗ trợ `--source 24` hay `--release 24` cho mã Java 24 *chính thức*, nhưng **không có nghĩa** có thể bật lại các tính năng preview của Java 24 trên JDK đó. Preview của mỗi release chỉ dùng với chính JDK tương ứng. Khi chuyển sang JDK khác, phải biên dịch lại với đặc tả/tùy chọn và trạng thái tính năng của bản đích.

## 3. Bật preview trong source-file mode

### 3.1. Cấu trúc lệnh

Với file `.java` thông thường, Java 24 dùng:

```bash
java [tuy-chon-cho-java] TenFile.java [tham-so-cua-chuong-trinh]
```

`java` tự biên dịch mã nguồn và chạy lớp đầu vào. Không cần tạo file `.class` ra thư mục dự án trong luồng chạy này. Khi nguồn cần preview của Java 24, có hai cách tương đương trên **JDK 24**:

```bash
java --enable-preview TenFile.java
java --enable-preview --source 24 TenFile.java
```

Ở JDK 24, khi có `--enable-preview` mà bỏ `--source`, trình khởi chạy ngầm lấy mức release **24** cho phần biên dịch. Viết `--source 24` làm mục tiêu phiên bản rõ ràng hơn; còn với tên file không có đuôi `.java`, `--source` cũng giúp launcher chọn chế độ nguồn. Mọi tùy chọn cho launcher phải đặt **trước** tên file nguồn; những đối số sau `TenFile.java` được chuyển vào `main(String[] args)` nếu entry point có nhận tham số.

> **Đúng:** `java --enable-preview --source 24 TenFile.java alpha beta`  
> **Sai mục đích:** `java TenFile.java --enable-preview` — chuỗi `--enable-preview` lúc này là **tham số ứng dụng**, không bật preview cho việc biên dịch mã nguồn.

### 3.2. Đối chứng: source-file mode không yêu cầu preview

Tạo file `Hello24.java`:

```java
class Hello24 {
    public static void main(String[] args) {
        System.out.println("Chay truc tiep file nguon");
    }
}
```

Chạy:

```bash
java Hello24.java
```

Kết quả:

```text
Chay truc tiep file nguon
```

Đây là cấu trúc Java ổn định. Bật `--enable-preview` **không cần thiết** cho chương trình này.

### 3.3. Ví dụ preview Java 24: file chỉ có `void main()`

Tạo file `SimpleSource24.java` với **toàn bộ nội dung** sau:

```java
void main(String[] args) {
    System.out.println("Java 24 preview: " + args.length + " tham so");
}
```

Không có `class` bao quanh và `main` không phải `static`: đây là *Simple Source Files and Instance Main Methods* của **JEP 495 (Fourth Preview)** trên Java 24. Chạy bằng JDK 24:

```bash
java --enable-preview --source 24 SimpleSource24.java alpha beta
```

Kết quả:

```text
Java 24 preview: 2 tham so
```

Nếu bỏ `--enable-preview` khi chạy trên JDK 24, trình biên dịch tích hợp sẽ từ chối phần cú pháp thuộc preview. Ngược lại, nếu dùng **JDK 25 trở lên**, hãy tra cứu lại *Compact Source Files and Instance Main Methods* của bản đích: tính năng này đã thành **chính thức trong Java 25 (JEP 512)**, vì thế ví dụ đơn giản như trên không còn đòi cờ preview chỉ vì có `void main()`.

### 3.4. Ví dụ preview Java 24: `import module java.base`

Tạo `ModuleImport24.java`:

```java
import module java.base;

class ModuleImport24 {
    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        List<String> topics = List.of("preview", "source-file");
        System.out.println(day + " / " + topics.size());
    }
}
```

`LocalDate` thuộc `java.time`, `List` thuộc `java.util`; cả hai được module `java.base` xuất ra. Java 24 chấp nhận khai báo `import module` khi bật JEP 494:

```bash
java --enable-preview ModuleImport24.java
```

Kết quả:

```text
2026-11-29 / 2
```

Thử lại **trên JDK 24** bằng `java ModuleImport24.java`: lỗi xuất hiện vì `import module` còn là cú pháp preview trong release này. Thử với `java --enable-preview --source 24 ModuleImport24.java` cho cùng kết quả thành công. Trên JDK 25, tính năng này đã thành chuẩn qua **JEP 511**; vì vậy không dùng quy tắc preview Java 24 để mô tả Java 25.

### 3.5. So sánh với biên dịch thành class file

Source-file mode thực hiện bước biên dịch ngầm khi chạy; còn khi build/đóng gói thật, bạn thường gọi `javac` rồi chạy class:

```bash
javac --enable-preview --release 24 ModuleImport24.java
java --enable-preview ModuleImport24
```

Trong lệnh `javac`, `--enable-preview` cần đi cùng `--release 24` hoặc `-source 24`. Ở bước chạy class đã biên dịch có dùng preview, runtime cũng cần `--enable-preview`. Trong source-file mode, **một** lệnh `java --enable-preview ...java` thực hiện cả khâu biên dịch và chạy với preview.

Lớp được biên dịch dựa trên **preview language feature** của Java 24 có thể mang class-file version **68.65535** (68 là major Java 24, 65535 là dấu hiệu phụ thuộc preview); bạn có thể kiểm tra bằng:

```bash
javap -verbose ModuleImport24.class
```

Lớp như vậy chỉ được JVM Java 24 nạp khi preview được bật; JVM thuộc Java 25+ không nạp trực tiếp class file preview của Java 24, ngay cả khi có `--enable-preview`. Hãy **biên dịch lại mã trên JDK đích** và sửa chỗ có thay đổi đặc tả nếu muốn nâng cấp. Tham khảo [JVMS 24 §4.1](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html) và [Javadoc ClassFileVersion của JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html).

## 4. Bật preview trong JShell trên JDK 24

### 4.1. Khởi động phiên JShell với preview

Trong terminal đã trỏ tới **JDK 24**, dùng:

```bash
jshell --enable-preview
```

Tùy chọn này cho JShell biên dịch và thực thi các snippet phụ thuộc preview **của Java 24**. Không cần thêm `--source 24` cho lệnh `jshell`; `--source` là tùy chọn của `java` source launcher, còn cú pháp tùy chọn của JShell phải theo chính trang [The jshell Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html).

Trong REPL, thử lần lượt (những dòng bắt đầu bằng `jshell>` là **prompt**, không phải nội dung phải gõ):

```text
jshell> import module java.base;

jshell> LocalDate.of(2026, 11, 29)
$1 ==> 2026-11-29

jshell> /imports

jshell> /exit
```

Lệnh `import module java.base;` là phần preview của **JEP 494** trên Java 24. `LocalDate.of(...)` cho kết quả cố định nên thích hợp để tự kiểm tra. ` /imports` (gõ không có dấu cách đầu dòng) liệt kê các import đang có; danh sách có thể gồm các import từ startup script và những import bạn tự nhập. ID `$1` có thể khác tùy các snippet đã chạy trước đó.

**Đối chứng:** Khởi động `jshell` **không có** `--enable-preview` rồi thử `import module java.base;` trên JDK 24 để quan sát lỗi do chưa bật preview. Tuy nhiên, lệnh thông thường như `1 + 2`, `Math.max(3, 7)` và `List.of(1, 2)` vẫn chạy trong JShell không bật preview: đó là cú pháp/API ổn định, không phụ thuộc cờ.

### 4.2. Thử qua script JShell khi cần tái lập

JShell có thể tải script `.jsh` gồm các snippet và lệnh JShell. Ví dụ nội dung file minh họa `preview-demo.jsh`:

```java
import module java.base;
LocalDate.of(2026, 11, 29)
List.of("Java", "24").size()
```

Chạy script với JShell 24 đã bật preview:

```bash
jshell --enable-preview preview-demo.jsh
```

Hoặc ở bên trong phiên **đã** khởi động bằng `jshell --enable-preview`, nhập `/open preview-demo.jsh` để tải file. JShell giữ trạng thái giữa các snippet; nếu đang kiểm chứng kết quả độc lập, có thể dùng `/reset` để xóa lịch sử snippet, rồi `/open` lại. Hãy xem [JShell Scripts](https://docs.oracle.com/en/java/javase/24/jshell/scripts.html) để biết cách tải/lưu script.

### 4.3. Giới hạn cần nhớ trong JShell

- **`jshell --enable-preview` là tùy chọn lúc khởi động công cụ.** Các tùy chọn hợp lệ của `/env`, `/reset`, `/reload` trong tài liệu JDK 24 chủ yếu là cấu hình module/class path; đừng giả định gõ `/env --enable-preview` có thể bật cờ này cho phiên vốn khởi chạy không preview. Để chắc chắn, thoát rồi mở lại bằng `jshell --enable-preview`.
- **`--enable-preview` không thay cho module path/class path.** Nếu đang thử code phụ thuộc JAR hay module riêng, vẫn cần cấu hình `--class-path`, `--module-path` hoặc `--add-modules` cho đúng ngữ cảnh; có thể xem lại bằng `/env`.
- **JShell không phải bản build sản phẩm.** Một snippet chạy được chưa chứng minh lớp/ứng dụng đã biên dịch với cấu hình Maven/Gradle, module path, runtime và CI tương ứng; tiếp tục chạy kiểm thử ở chế độ build/launch thật.
- **Theo dõi phiên bản.** Cùng một snippet dùng preview của JDK 24 không mặc nhiên vẫn là preview hoặc giữ nguyên API ở JDK khác. Kiểm tra release-specific Javadoc và JEP trước khi chuyển môi trường.

## 5. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `import module ...` bị từ chối trên Java 24 | Chưa bật preview lúc biên dịch/chạy nguồn | Dùng `java --enable-preview File.java` hoặc `javac --enable-preview --release 24 ...` và `java --enable-preview ...` |
| File chỉ có `void main()` chạy lỗi ở Java 24 | `Simple Source Files` là preview của JDK 24 | Khởi chạy bằng `java --enable-preview --source 24 File.java`; kiểm tra file thực sự đang được biên dịch bằng JDK 24 |
| Đặt `--enable-preview` sau tên file mà lỗi vẫn còn | Launcher hiểu chuỗi đó là đối số cho ứng dụng | Chuyển cờ lên **trước** `File.java` |
| `jshell> import module java.base;` không chạy | JShell đang chạy không bật preview hoặc không phải JShell 24 | Thoát phiên, kiểm tra `jshell --version`, rồi chạy `jshell --enable-preview` bằng JDK 24 |
| `javac --enable-preview` báo thiếu tham số phiên bản | `javac` yêu cầu `--release`/`-source` đúng release | Dùng `javac --enable-preview --release 24 File.java` trên JDK 24 |
| Biên dịch ở JDK 24 nhưng chạy preview class trên JDK 25+ báo lỗi | Class file preview phụ thuộc chính release đã tạo ra nó | Build lại trên JDK đích; kiểm tra cú pháp/API đã final hay tiếp tục preview |
| `--enable-preview` vẫn không tìm thấy `jdk.incubator.*` | Incubator module cần cách khai báo module riêng | Kiểm tra module có tồn tại ở JDK đích, dùng `--add-modules` phù hợp; không coi incubator là preview |
| JShell dùng được một API nhưng ứng dụng build không được | Class path/module path, SDK hoặc cấu hình build khác với REPL | Đồng bộ JDK/flags/dependencies, kiểm thử lại qua lệnh build và runtime thực tế |

Lỗi hiển thị cụ thể có thể khác giữa nhà cung cấp JDK, bản vá và loại snippet; nên chẩn đoán từ **lệnh thực tế + phiên bản thực tế** trước khi dựa vào nguyên văn một thông báo lỗi.

## 6. Tương thích với phiên bản sau Java 24

Preview là đặc điểm của **mỗi lần phát hành**, không phải nhãn cố định cho cả vòng đời tính năng:

| Tính năng | Trên Java 24 | Trên Java 25 | Hàm ý khi nâng cấp |
| --- | --- | --- | --- |
| `import module java.base;` (JEP 494 → JEP 511) | Second Preview, cần `--enable-preview` | Đã chính thức | Biên dịch lại bằng JDK 25; riêng cú pháp này không còn đòi preview |
| File `void main()` không khai báo lớp (JEP 495 → JEP 512) | Fourth Preview, cần `--enable-preview` | Đã chính thức, tên gọi *Compact Source Files and Instance Main Methods* | Dùng tài liệu Java 25 cho cấu trúc mới và kiểm thử lại entry point |
| Các preview API khác như Structured Concurrency của Java 24 | Preview, chữ ký có thể đổi | Cần tra trạng thái/API của chính bản đích | Không tái sử dụng nhị phân hoặc giả định cùng chữ ký/mức ổn định |
| `java File.java` và JShell nói chung | Cơ chế ổn định | Cơ chế ổn định | Chỉ bỏ hoặc thêm cờ dựa trên **mã thực sự sử dụng preview nào** |

Nếu chương trình chỉ dùng Java 24 để **thử tính năng trước khi chuẩn hóa**, nên xem kết quả như thử nghiệm phiên bản. Nếu chương trình chuẩn bị vận hành dài hạn, hãy chọn JDK còn được hỗ trợ và kiểm tra lại tương thích source, binary, behavior trên bản đó. Ví dụ `import module` và `void main` đã chính thức từ Java 25; không tiếp tục quảng bá chúng như preview “mới nhất” trong tài liệu dành cho một bản JDK hiện hành.

## 7. Quy trình kiểm tra nhanh trên máy và CI

Với mỗi đoạn mã cần dùng preview, ghi lại cả **mã ví dụ**, **JDK** và **lệnh chạy**. Một vòng kiểm chứng ngắn:

1. **Khóa JDK:** kiểm tra kết quả `java --version`, `javac --version`, `jshell --version` cùng phiên bản 24 và đúng đường dẫn executable.
2. **Xác nhận tính năng:** kiểm tra JEP/Javadoc của Java 24 để kết luận ví dụ thật sự dùng preview hay một API đã final; đừng bật cờ chỉ vì tính năng xuất hiện trong danh sách JDK 24.
3. **Thử source-file mode:** chạy `java --enable-preview --source 24 File.java`, rồi bỏ cờ để quan sát khác biệt trên đúng đoạn mã preview.
4. **Thử JShell:** chạy `jshell --enable-preview`, nhập snippet, ghi lại kết quả; đối chiếu với phiên `jshell` không bật preview.
5. **Thử build tường minh:** nếu là mã cần đóng gói, chạy `javac --enable-preview --release 24 File.java` và `java --enable-preview TenLop`, kiểm tra CI có truyền flags cho cả biên dịch lẫn runtime.
6. **Kiểm thử bản đích mới hơn:** tra JEP/trạng thái API của bản đích, biên dịch lại, kiểm tra lỗi source/binary, regression test và bỏ cờ preview khi **không còn tính năng preview nào cần nó**.

Không thể suy ra tính ổn định, hỗ trợ bảo mật hoặc tương thích nhị phân chỉ từ việc chạy được một ví dụ trong JShell hay source-file mode. Cần tách rõ việc **thử cú pháp của Java 24** với quyết định **dùng JDK nào trong sản phẩm đang vận hành**.

## Tài liệu chính thức nên dùng

1. [Oracle JDK 24 — The java Command: Using Source-File Mode](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs): các quy tắc chọn source-file mode, `--source`, vị trí options, `--enable-preview`.
2. [Oracle JDK 24 — The jshell Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html): `--enable-preview`, `/imports`, `/open`, `/env`, `/reset` và `--class-path`.
3. [Oracle Java 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): vòng đời preview, cách bật khi `javac`, `java`, `jshell`.
4. [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) và [JLS Preview JEP 494](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html).
5. [JLS 24 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/simple-source-files-instance-main-methods-jls.html), tham chiếu JEP 495.
6. [JDK 24 — Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html) và [JVMS 24 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se24/html/jvms-4.html).
7. **Đối chiếu sau Java 24:** [Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) và [Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).
