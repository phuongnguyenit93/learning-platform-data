# Điều kiện biên dịch, chạy preview trên cùng phiên bản JDK

## 1. Mục tiêu và phạm vi bài học

Một **preview feature** của Java là tính năng đã được thiết kế và triển khai đủ để người dùng trải nghiệm, nhưng **chưa trở thành một phần vĩnh viễn của Java SE**. Cú pháp, API và hành vi có thể thay đổi, được chuẩn hóa hoặc thậm chí bị rút khỏi JDK trong các bản tiếp theo. Vì vậy, với mã dùng **preview của Java 23**, câu hỏi đầu tiên không chỉ là “đã thêm `--enable-preview` chưa?” mà còn là **“`javac` và `java` đang chạy bản JDK nào?”**.

Đây là bài thuộc chương **Môi trường thực hành** của học phần **`JAVA_VERSION_JAVA23`**. Học phần khảo sát những hướng cải tiến được giới thiệu quanh Java 23 vẫn có ích trên Java hiện đại, nhất là **Javadoc Markdown, công cụ, thư viện và sự phát triển của ngôn ngữ**. Do đó bài sử dụng Java 23 **để hiểu và tái hiện preview theo đúng phiên bản**, nhưng khuyến nghị code sản phẩm mới **ưu tiên tính năng đã chuẩn hóa trên một JDK đang được hỗ trợ**.

Sau bài học, bạn sẽ:

1. Hiểu tại sao **compiler và runtime của cùng bản phát hành** là điều kiện bắt buộc khi thử preview Java 23.
2. Biên dịch đúng bằng **`javac --enable-preview --release 23`** và chạy bằng **`java --enable-preview`**, đều từ **JDK 23**.
3. Nhận diện tệp class dùng preview Java 23 bằng **major `67`, minor `65535`** và lý do class này không chạy nguyên trạng trên JDK 24+.
4. Thử ví dụ **`import module java.base;`**: preview tại Java 23 (**JEP 476**), nhưng đã **final từ Java 25 (JEP 511)**.
5. Chạy source-file mode và JShell đúng cách, hiểu giới hạn về phiên bản và nơi lưu output.
6. Đọc lỗi biên dịch, `UnsupportedClassVersionError`, JDK mismatch và những trường hợp `--enable-preview` không phải giải pháp.
7. Thiết kế kiểm tra CI phân biệt mã **preview cũ để nghiên cứu** và mã **đã chuẩn hóa để triển khai trên JDK mới**.

### 1.1. Quy tắc cần nhớ

**Để sử dụng preview của Java phiên bản `N`:**

```text
Compiler: javac của JDK N
          + --enable-preview
          + --release N (hoặc -source N)

Runtime:  java của JDK N
          + --enable-preview

Class file sử dụng preview language/VM feature của N:
          major = 44 + N   (Java 23 → 67)
          minor = 65535
          chỉ JVM đúng release N có bật preview được phép load
```

Với **Java 23**, `N = 23`. **Không thể lấy `javac` JDK 25, thêm `--enable-preview --release 23` rồi yêu cầu compiler tái tạo preview Java 23**: compiler chỉ hỗ trợ preview **của chính phiên bản compiler**.

**Lưu ý về version:** Java 23 là một bản phát hành thuộc chu kỳ sáu tháng từ năm 2024, không nên mặc định đây là runtime production còn được vendor hỗ trợ. Nếu chỉ cần một khả năng đã được chuẩn hóa ở Java 25+, hãy dùng **JDK được hỗ trợ hiện nay** và source syntax/API **ổn định** của nó.

## 2. Preview khác gì tính năng chuẩn và incubator?

| Trạng thái | Ý nghĩa | Cách bật / cách dùng |
| --- | --- | --- |
| **Standard/permanent** | Có trong Java SE/JDK API hoặc ngôn ngữ đã chuẩn hóa | Không cần `--enable-preview` chỉ vì tính năng này |
| **Preview language feature** | Cú pháp ngôn ngữ chưa vĩnh viễn, ràng buộc theo release | `javac --enable-preview --release N`, `java --enable-preview` trên **JDK N** |
| **Preview API** | API đánh dấu preview, có thể thay đổi ở bản kế tiếp | Tham khảo Javadoc đúng JDK; sử dụng `--enable-preview` theo yêu cầu của JDK và tool |
| **Incubating module/API** | Module thử nghiệm nằm ngoài tập Java SE chuẩn | Thường cần `--add-modules jdk.incubator....`; **khác** `--enable-preview` |
| **Experimental VM option** | Tùy chọn JVM mang tính thử nghiệm, không phải Java language preview | Cú pháp và khả năng hỗ trợ tùy JVM; **không tự động được bật bằng `--enable-preview`** |

**`--enable-preview` không phải “bật tất cả các tính năng mới”.** Java 23 còn có các tính năng chuẩn (không cần flag preview), cũng như incubator modules cần cách cấu hình khác. Xem **JEP và Javadoc của đúng bản JDK** trước khi quyết định flags.

### 2.1. Java 23 là mốc giới thiệu, không phải mức độ ổn định hiện nay

| Khả năng quanh Java 23 | Trạng thái tại Java 23 | Trạng thái phù hợp để học/áp dụng hiện nay |
| --- | --- | --- |
| **Module Import Declarations — JEP 476** | Preview | **Final Java 25, JEP 511**; bài mẫu chính sử dụng tính năng này |
| **Implicitly Declared Classes and Instance Main Methods — JEP 477** | Third Preview | Phát triển thành **Compact Source Files and Instance Main Methods**, final **Java 25, JEP 512**, có điều chỉnh API/cú pháp |
| **Flexible Constructor Bodies — JEP 482** | Second Preview | **Final Java 25, JEP 513** |
| **Class-File API — JEP 466** | Second Preview | **API chuẩn Java 24, JEP 484** |
| **Stream Gatherers — JEP 473** | Second Preview | **API chuẩn Java 24, JEP 485** |
| **Scoped Values — JEP 481** | Third Preview | **API chuẩn Java 25, JEP 506**; xem thay đổi signature/API |
| **Structured Concurrency — JEP 480** | Third Preview | **Vẫn preview ở Java 27, JEP 533**; không dùng API Java 23 nguyên xi trong code mới |
| **Primitive Types in Patterns, `instanceof`, and `switch` — JEP 455** | Preview lần đầu | Preview đến **Java 27/JEP 532**; **ngày 09/11/2026 OpenJDK thông báo dự kiến rút khỏi JDK 28**, nên không khuyến nghị phụ thuộc trong sản phẩm |
| **Markdown Documentation Comments — JEP 467** | **Tính năng chuẩn Java 23** | Tiếp tục hữu ích với `javadoc` trên JDK mới, **không cần preview** |

**Thông tin cập nhật đến 29/11/2026:** thông báo của nhóm Amber/OpenJDK ngày **09/11/2026** cho biết dự định **ngừng phát triển Primitive Types in Patterns** và loại khỏi **JDK 28**. JDK 28 chưa phải bản JDK dùng ở bài này; đây là **kế hoạch đã được công bố**, không phải khẳng định JDK 27 đã bỏ tính năng. Ví dụ trong bài sẽ **không dựa vào primitive patterns** — vì điều đó đi ngược yêu cầu chỉ chọn kiến thức còn giá trị lâu dài.

**Đừng nhầm các mốc sau khi nâng cấp:** một chương trình Java 23 dùng `import module` có thể **được viết lại và biên dịch mới** trên Java 25 mà không cần preview, nhưng **bytecode mang marker Java 23 preview không tự trở thành mã Java 25 chuẩn**.

## 3. Chuẩn bị môi trường: kiểm tra chính xác toolchain

### 3.1. Cần gì cho bài thực hành?

Với mục tiêu **tái hiện Java 23 preview**, cần:

- Một bản **JDK 23** đáng tin cậy có đủ `java`, `javac`, `javap` và `jshell`.
- Terminal Bash hoặc PowerShell, quyền tạo **thư mục thực hành riêng**.
- Source Java trong ví dụ, không cần tải dependency Maven/Gradle hoặc API của bên thứ ba.
- Khả năng đặt **JAVA_HOME/PATH** tới đúng JDK 23 trong phiên terminal thực hành.

Với mục tiêu **áp dụng tính năng đã chuẩn hóa** vào sản phẩm, chọn một **JDK được tổ chức hỗ trợ**, chẳng hạn JDK 25/27 ở thời điểm học, theo chính sách hỗ trợ/vendor của hệ thống; không ép ứng dụng hiện đại quay về JDK 23 chỉ vì bài mang nhãn Java 23.

### 3.2. Xác định version thật, đừng dựa vào tên thư mục

Trên Linux/macOS:

```bash
java --version
javac --version
jshell --version
command -v java
command -v javac
echo "$JAVA_HOME"
```

Trên Windows PowerShell:

```powershell
java --version
javac --version
jshell --version
Get-Command java,javac,jshell | Select-Object Name,Source
$env:JAVA_HOME
```

**Không đủ** nếu `java --version` là 23 nhưng `javac --version` là 25 (hoặc ngược lại). `JAVA_HOME`, `PATH`, IDE toolchain, Maven/Gradle daemon và CI agent có thể chọn **những bản JDK khác nhau**.

Ví dụ môi trường cần có:

```text
openjdk 23.x.x ...
javac 23.x.x
jshell 23.x.x
```

Patch version và vendor có thể khác, nhưng **feature release phải là 23**. Để thực hành đáng tin cậy, ưu tiên cùng **một JDK distribution** cho cả compile/test/run; tránh sửa `PATH` tùy hứng khi nhiều Java programs đang hoạt động.

### 3.3. Cấu hình PATH cho một phiên terminal

Trong ví dụ sau, thay `/path/to/jdk-23` bằng thư mục **đã được cài đặt hợp lệ trên máy**; đây là đường dẫn minh họa, không phải đường dẫn hệ thống mặc định:

```bash
export JAVA_HOME="/path/to/jdk-23"
export PATH="$JAVA_HOME/bin:$PATH"
java --version
javac --version
```

Trên Windows PowerShell (đường dẫn chỉ là ví dụ):

```powershell
$env:JAVA_HOME = 'C:\jdks\jdk-23'
$env:PATH = "$env:JAVA_HOME\bin;$env:PATH"
java --version
javac --version
```

Các thay đổi trên chỉ có tác dụng ở **phiên terminal hiện tại** và các tiến trình con. Tránh sửa cấu hình Java toàn hệ thống nếu mục tiêu chỉ là tái hiện một thí nghiệm. Khi có nhiều runtime song song, có thể gọi trực tiếp `$JAVA_HOME/bin/javac` và `$JAVA_HOME/bin/java` để không nhầm phiên bản.

### 3.4. Bảng tiền kiểm

| Điều kiện | Kiểm tra | Nếu không đạt |
| --- | --- | --- |
| Compiler đúng bản | `javac --version` hiển thị 23 | Chọn lại JDK/toolchain |
| Runtime đúng bản | `java --version` hiển thị 23 | Chọn lại runtime trước khi thử preview |
| Có JShell | `jshell --version` hiển thị 23 | Dùng đúng `$JAVA_HOME/bin/jshell` |
| Có `javap` | `javap -help` mở được | Cần full JDK, không chỉ runtime tối giản |
| Có nơi ghi output | Thư mục project do mình sở hữu | Dùng thư mục thực hành riêng |
| Không trộn file build cũ | Tách `out23` và `out25` | Xóa có chọn lọc output demo hoặc tạo directory mới |
| Biết trạng thái JEP | Đối chiếu Java 23 và JDK sẽ triển khai | Không bê nguyên cú pháp preview cũ vào production |

**Trên máy kiểm thử của bài biên soạn**, JDK khả dụng trong PATH là **OpenJDK 25.0.1**. Vì vậy các ví dụ Java 23 preview sẽ được chỉ dẫn theo **Oracle JDK 23 specification**, còn phần chạy thực nghiệm đã kiểm chứng trực tiếp chỉ dựa vào **cú pháp đã trở thành chuẩn ở JDK 25**; không tuyên bố đã chạy Java 23 nếu không có runtime 23.

## 4. Bài thực hành chính: `import module java.base;`

### 4.1. Vì sao chọn module import?

`import module java.base;` được giới thiệu trong **JEP 476 — Module Import Declarations (Preview)** ở Java 23. Nó import-on-demand các public top-level types từ những packages được module `java.base` export, giúp tránh nhiều lệnh import riêng lẻ. **Từ Java 25 (JEP 511)**, cú pháp này đã thành **tính năng vĩnh viễn**.

Nó phù hợp để học hai mục tiêu đồng thời:

1. **Tái hiện lịch sử Java 23**: ở thời điểm đó cú pháp này phải bật preview khi biên dịch/chạy.
2. **Áp dụng với JDK mới**: tái biên dịch source trên JDK 25+ mà **không cần `--enable-preview`**.

### 4.2. Tạo `ModuleImportDemo.java`

Trong thư mục thực hành riêng, tạo tệp **`ModuleImportDemo.java`**:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        List<String> words = List.of("java", "23", "preview");
        String result = words.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));
        System.out.println(result);
    }
}
```

**Điểm cần quan sát:** ví dụ **không** có `import java.util.List;` hoặc `import java.util.stream.Collectors;`. Hai types được thấy vì `import module java.base;`. Java compiler vẫn kiểm soát **module readability, exports và những tên type xung đột** — lệnh này **không mở private/internal JDK packages**.

Kết quả mong đợi:

```text
JAVA 23 PREVIEW
```

### 4.3. Biên dịch trên **JDK 23**: cần cả `--enable-preview` và `--release 23`

```bash
# Cả java và javac dưới đây phải đến từ JDK 23.
javac --enable-preview --release 23 \
    -Xlint:preview \
    -encoding UTF-8 \
    -d out23 \
    ModuleImportDemo.java
```

Trên Windows PowerShell, chạy trên **một dòng**:

```powershell
javac --enable-preview --release 23 -Xlint:preview -encoding UTF-8 -d out23 ModuleImportDemo.java
```

Ở đây:

- `--enable-preview`: cho phép **preview features của JDK 23**.
- `--release 23`: quy định **source, class-file target và Java SE API level 23**; không phải chỉ đặt tên tệp là 23.
- `-Xlint:preview`: yêu cầu compiler hiển thị thêm **cảnh báo/chi tiết về preview usage**; các bản JDK có thể trình bày lời cảnh báo khác nhau.
- `-encoding UTF-8`: giúp source không bị giải mã khác giữa hệ điều hành.
- `-d out23`: tạo class files dưới thư mục output riêng; **không trộn với `out25`**.

**Quan trọng:** có thể dùng `-source 23` cùng `--enable-preview` khi biên dịch với JDK 23, nhưng `--release 23` thường **an toàn hơn cho build tái lập** vì giới hạn cả Java SE APIs. `--release` **không** kiểm chứng dependencies bên ngoài thư viện chuẩn có thật sự tương thích target runtime.

### 4.4. Chạy trên **JDK 23**: bật preview lần nữa

```bash
java --enable-preview -cp out23 ModuleImportDemo
```

Kết quả:

```text
JAVA 23 PREVIEW
```

**Cờ preview của `javac` không tự được truyền cho `java`.** Mỗi tiến trình Java VM được tạo mới khi chạy/test cần cấu hình runtime riêng. Một unit test runner, IDE hoặc application server có thể khởi tạo **VM khác** với terminal bạn vừa biên dịch.

### 4.5. Xem class file bằng `javap`

```bash
javap -verbose -classpath out23 ModuleImportDemo
```

Tìm hai dòng:

```text
minor version: 65535
major version: 67
```

Đây là marker thông thường cho **class sử dụng preview language feature ở Java 23**. Major **67** tương ứng Java 23. Minor **65535** biểu thị class phụ thuộc preview features **của chính release đó**.

Trên PowerShell, có thể lọc output:

```powershell
javap -verbose -classpath out23 ModuleImportDemo | Select-String 'minor version','major version'
```

**Phân biệt kỹ:** `--enable-preview` là quyền **sử dụng tính năng**; **không phải mọi class** trong một dự án được build với flag đó đều bắt buộc có minor 65535. Với class **thực sự sử dụng preview language feature** như `import module` ở Java 23, compiler tạo class file gắn preview marker. Khi mã chỉ dùng API stable hoặc phụ thuộc một preview API theo cách khác, cần inspect artifact thay vì đoán từ một build flag chung.

### 4.6. Di chuyển source sang Java 25+: không cần preview

Vì `import module` đã final tại Java 25, trong project triển khai **JDK 25+** có thể **biên dịch lại từ source**:

```bash
# Cả javac và java là JDK 25 (hoặc bản mới được hỗ trợ).
javac --release 25 -d out25 ModuleImportDemo.java
java -cp out25 ModuleImportDemo
```

Kết quả vẫn là:

```text
JAVA 23 PREVIEW
```

Với `javac` JDK 25 và `--release 25`, class được sinh có **major 69, minor 0** nếu không dùng preview feature khác. **Không thêm `--enable-preview` chỉ vì cú pháp từng là preview ở Java 23**: trạng thái của module import trên Java 25 đã là chuẩn.

**Đã kiểm chứng trên OpenJDK 25.0.1 trong JShell:** `import module java.base;` được chấp nhận **không cần flag preview**, sử dụng `List` và `Collectors` cho kết quả `JAVA 23 PREVIEW`. Việc chạy JDK 25 chỉ chứng minh **cú pháp đã chuẩn hóa**; không thay thế phép test `javac` và `java` của JDK 23 ở mục 4.3–4.5.

## 5. Bốn phép thử âm: khi thiếu cờ hoặc nhầm phiên bản

Hiểu **lỗi dự kiến** quan trọng hơn việc “sao chép được lệnh chạy”. Các lệnh ở mục này dùng **source `ModuleImportDemo.java` từ mục 4** và **JDK được chỉ rõ**. Đừng xem chúng như script để tự chạy trên một JVM production.

### 5.1. Trường hợp A — Không bật preview lúc biên dịch Java 23

```bash
# Trên JDK 23: cố ý THIẾU --enable-preview
javac --release 23 -d out-no-preview ModuleImportDemo.java
```

**Kỳ vọng:** compiler không chấp nhận `import module java.base;` dưới source level 23 khi preview bị tắt; lỗi thường chỉ ra rằng đây là preview feature.

**Cách sửa:** dùng `javac --enable-preview --release 23 ...` của JDK 23, **không xóa bừa câu lệnh import** rồi coi đó là lời giải lâu dài. Nếu ứng dụng đã chuyển sang JDK 25+, lựa chọn khác là **biên dịch source theo Java 25** để dùng cú pháp đã final.

### 5.2. Trường hợp B — Biên dịch có preview nhưng chạy Java 23 không bật

```bash
# Cần đã tạo out23/ModuleImportDemo.class bằng JDK 23 ở mục 4.
java -cp out23 ModuleImportDemo
```

**Kỳ vọng:** `UnsupportedClassVersionError` hoặc chẩn đoán tương đương về **preview features disabled**. Định dạng **67.65535** nói rõ class phụ thuộc preview feature Java 23; VM 23 **không tự bật** nó.

**Cách sửa:** chạy bằng:

```bash
java --enable-preview -cp out23 ModuleImportDemo
```

Nếu lỗi phát sinh trong test runner thay vì CLI, cấu hình JVM chạy **tests** cũng cần `--enable-preview`. Thêm flag ở compile task **không đủ** cho test-runtime task.

### 5.3. Trường hợp C — Compiler JDK mới không tái tạo preview JDK cũ

```bash
# Trên JDK 25: cố ý thử sai để thấy giới hạn.
javac --enable-preview --release 23 \
    -d out-wrong ModuleImportDemo.java
```

**Kỳ vọng:** compiler từ chối yêu cầu dùng **preview feature của release 23** bằng `javac` release 25. `--enable-preview` chỉ bật **preview của chính JDK compiler đang chạy**, không cung cấp một “bộ biên dịch preview của mọi bản trước”.

**Hướng đúng:**

- Muốn tái hiện **Java 23 preview**: dùng compiler **JDK 23** + flags 23.
- Muốn **khai thác module import đã chuẩn hóa**: dùng compiler **JDK 25+** và source level phù hợp (ví dụ `--release 25`) **không bật preview**.

### 5.4. Trường hợp D — JVM mới hơn không chạy class preview Java 23

```bash
# Class trong out23 được tạo ở JDK23, có version 67.65535.
# Chạy lệnh sau với JVM JDK25 là thử nghiệm lỗi có chủ đích.
java --enable-preview -cp out23 ModuleImportDemo
```

**Kỳ vọng:** `UnsupportedClassVersionError` vì **class file preview Java 23 (67.65535)** không hợp lệ trên JVM Java 25. Ngay cả khi JDK 25 vẫn cho bật một **preview feature của JDK 25**, nó không chấp nhận preview class files **của JDK 23**.

Theo **JVMS `4.1`**, class file có **minor=65535** ràng buộc vào **đúng Java SE release tương ứng major version**. Điều này mạnh hơn cảnh báo “preview APIs có thể không tương thích”: JVM **cố ý không load** preview-marked class trên Java SE release khác.

**Cách sửa chuẩn:** giữ **source gốc**, cập nhật cú pháp/API theo JDK mới, **biên dịch lại**, sau đó chạy đầy đủ test. **Không** chỉ đổi byte `67` thành `69` hoặc chuyển `minor=65535` thành `0` bằng hex editor; compiler và verifier phải bảo đảm toàn bộ bytecode tương thích.

### 5.5. Ma trận bốn tình huống

| `javac` | `java` | Flags | Kết quả dự kiến |
| --- | --- | --- | --- |
| **23** | **23** | Compile và run đều `--enable-preview` | **PASS** với mã Java 23 preview |
| **23** | **23** | Thiếu flag compile | **FAIL lúc biên dịch** |
| **23** | **23** | Compile có flag, runtime thiếu flag | **FAIL khi load class 67.65535** |
| **23** | **25** | Cả hai có flag preview | **FAIL khi load class 67.65535** trên JVM khác release |
| **25** | **25** | `--release 25`, **không** preview, biên dịch lại source đã final | **PASS** với `import module` |
| **25** | **25** | `--enable-preview --release 23` | **FAIL lúc biên dịch** vì yêu cầu preview release cũ |

**Phân biệt:** một file **67.0** biên dịch bằng Java 23 **không dùng preview** thường chạy được trên JVM mới hơn theo quy tắc tương thích, miễn code/dependencies còn hợp lệ. Ràng buộc “chỉ cùng release” áp dụng cho **class file mang minor 65535**, không phải mọi class file có major 67.

## 6. Source-file mode: chạy Java 23 preview không cần tự gọi `javac`

Trong **Java 23**, launcher `java` có thể biên dịch và chạy file `.java` trực tiếp bằng **source-file mode**. Đây là cách tốt để thử một file nhỏ:

```bash
# Tất cả được chạy bằng JDK 23; file ModuleImportDemo.java ở mục 4.
java --enable-preview --source 23 ModuleImportDemo.java
```

Kết quả:

```text
JAVA 23 PREVIEW
```

Từ **JDK 23**, câu lệnh `java --enable-preview ModuleImportDemo.java` (không nêu `--source`) cũng có thể dùng đúng **release của JVM hiện hành**, nhưng **nên viết `--source 23` khi muốn chỉ rõ môi trường Java 23** trong tài liệu học.

### 6.1. Source-file mode thực chất làm gì?

```text
       ModuleImportDemo.java
                |
  java --enable-preview --source 23
                |
         compile in memory
                |
          launch main()
                |
          JAVA 23 PREVIEW
```

Launcher xử lý các compile options liên quan, biên dịch source trong bộ nhớ rồi nạp class để chạy; **không ghi tệp `ModuleImportDemo.class` theo luồng `javac -d out23` thông thường**. Vì vậy:

- Muốn nhìn **`major/minor` bằng `javap`**, dùng luồng **`javac` ra `out23`** ở mục 4.
- Muốn chạy thử nhanh cú pháp preview một tệp, dùng **source-file mode**.
- Muốn build artifact/JAR cho CI, dùng **build workflow tái lập**, không coi source-file mode là bước đóng gói.

### 6.2. Đừng nhầm `--source 23` với môi trường preview Java 23

`java --source 23 ModuleImportDemo.java` **không có `--enable-preview`** sẽ không chấp nhận cú pháp `import module` dưới Java 23. Còn `java --enable-preview --source 23 ...` khi chạy bằng **JDK 25** không cung cấp preview Java 23, vì **runtime và compiler của source-file mode vẫn là JDK 25**.

**Quy tắc:** source-file mode giúp đơn giản hóa **cách biên dịch**, **không** loại bỏ yêu cầu compiler/runtime thuộc đúng release preview.

## 7. JShell và Javadoc: hỗ trợ preview nhưng không phải phép màu cross-version

### 7.1. JShell dùng chính JDK đang chạy

Với **JDK 23**:

```bash
jshell --enable-preview
```

Nhập tại prompt `jshell>`:

```java
import module java.base;
List<String> names = List.of("java", "23");
names.stream().map(String::toUpperCase).toList();
```

Kết quả dạng:

```text
names ==> [java, 23]
$... ==> [JAVA, 23]
```

`jshell --enable-preview` hỗ trợ **preview của phiên bản JShell**, ở đây phải là **JDK 23**. Với **JShell JDK 25**, `import module` đã thành chuẩn, có thể viết trực tiếp **không cần bật preview**.

**Không nên kiểm tra ràng buộc class-file preview bằng cách đếm tệp `.class` của JShell**: snippets có cơ chế biên dịch và classloader riêng. Dùng `javac` + `javap` khi muốn thấy marker **67.65535** rõ ràng.

### 7.2. Javadoc cũng có `--enable-preview`

Nếu cần sinh API docs cho source có cú pháp preview Java 23:

```bash
# Trên JDK 23, trong project thực hành riêng:
javadoc --enable-preview --source 23 \
    -encoding UTF-8 \
    -d docs23 \
    ModuleImportDemo.java
```

Với **Windows PowerShell**, dùng một dòng:

```powershell
javadoc --enable-preview --source 23 -encoding UTF-8 -d docs23 ModuleImportDemo.java
```

`javadoc` là một tool khác nhưng tuân thủ **preview release của JDK đó**. Việc sinh documentation **không cho phép** một VM JDK 25 chạy classfile preview 23. Nếu chỉ muốn tạo docs cho mã **đã final**, dùng JDK hiện hành và không cần `--enable-preview`.

### 7.3. Markdown Javadoc có từ Java 23 nhưng **không phải preview**

**JEP 467 — Markdown Documentation Comments** đã được **chuẩn hóa trong Java 23**. Đây là ví dụ tiêu biểu về tính năng của Java 23 **vẫn áp dụng ngay** trên JDK mới và **không cần preview flags**.

Ví dụ `MarkdownDocsDemo.java`:

```java
/// A small example of Markdown documentation comments.
///
/// This API returns a **greeting** and can be documented with
/// regular Markdown such as lists and links.
public class MarkdownDocsDemo {
    /// Returns a greeting for the supplied name.
    ///
    /// @param name the displayed name
    /// @return a friendly greeting
    public static String hello(String name) {
        return "Hello, " + name;
    }

    public static void main(String[] args) {
        System.out.println(hello("Java 23"));
    }
}
```

Trên **JDK 23**, biên dịch/run bình thường:

```bash
javac --release 23 MarkdownDocsDemo.java
java MarkdownDocsDemo
javadoc -d docs-markdown MarkdownDocsDemo.java
```

Kết quả chương trình:

```text
Hello, Java 23
```

**Không cần `--enable-preview`** cho `///` comments. Điều đó chứng minh tại sao trước khi sao chép một bộ cờ JVM, bạn cần biết **tính năng thuộc trạng thái nào**.

## 8. Ranh giới phiên bản trong IDE, build tools và CI

### 8.1. Có ba nơi thường chọn JDK khác nhau

```text
               Source Java 23 preview
                        |
                [build tool / IDE]
                 compiler JDK ?  <--- version = 23?
                        |
                   class 67.65535
                        |
                [unit/integration tests]
                 test JVM JDK ?  <--- version = 23?
                        |
                 --enable-preview ?
                        |
                    [application]
                 runtime JDK ?   <--- version = 23?
                        |
                 --enable-preview ?
```

Ngay cả khi IDE đã chọn **Project SDK 23**, một Gradle daemon, Maven runner hoặc terminal ngoài IDE có thể sử dụng JDK khác. **Tất cả các tiến trình sinh/đọc preview classfiles** phải được xem xét riêng: compile, unit tests, integration tests, Javadoc, app launch, profiler/agent nếu nó load classes trong JVM.

### 8.2. Cấu hình ở cấp trách nhiệm, không chỉ một flag chung

| Thành phần | Điều phải cấu hình | Điều nên kiểm |
| --- | --- | --- |
| **Compiler/Javac** | Toolchain **JDK 23**, `--enable-preview --release 23` | `javac --version`, warning preview |
| **Test JVM** | Runtime **JDK 23**, `--enable-preview` | Test class có minor 65535 load được |
| **JavaExec/application** | Runtime **JDK 23**, `--enable-preview` | Startup không lỗi preview-disabled |
| **IDE Run/Debug** | JDK 23, VM option `--enable-preview` | IDE không dùng JDK 25 trong khi output là 67.65535 |
| **Source-file mode** | Java launcher JDK 23, `--enable-preview --source 23` | Hành vi source-file đúng như javac+java |
| **JShell** | JShell JDK 23 + `--enable-preview` | Snippet preview được compiler 23 chấp nhận |
| **Javadoc** | Javadoc JDK 23 + `--enable-preview --source 23` | Docs được tạo, không nhầm với compiler output |
| **Môi trường production mới** | Toolchain/JDK hỗ trợ + **API đã final** | Không vận chuyển class 67.65535 sang JVM 25+ |

**Gradle/Maven:** dự án có thể dùng Java Toolchains/Compiler Plugin để chọn `languageVersion/release = 23`, thêm preview compiler arguments vào **compile tasks** và VM flag `--enable-preview` vào **test/run tasks**. Tuy nhiên **DSL và plugin versions thay đổi**, nên áp dụng theo tài liệu chính thức của **đúng phiên bản plugin bạn đang dùng**. Một thiết lập **`sourceCompatibility = 23` đơn độc không tự bật preview**, còn đặt `argLine=--enable-preview` cho tests **không khiến compiler hỗ trợ cú pháp preview**.

### 8.3. CI: tách lane “tái hiện Java 23” với lane “hiện đại hóa”

Một ma trận CI dễ kiểm soát:

| Lane | Compiler/runtime | Nguồn và flags | Mục tiêu |
| --- | --- | --- | --- |
| **Historical preview lab** | **JDK 23** / JDK 23 | `--enable-preview --release 23` + runtime `--enable-preview` | Kiểm thử tái hiện chính xác ví dụ Java 23 |
| **Migration review** | JDK 25+ | Sửa source theo các API đã final | Tìm chỗ code preview cũ không còn đúng |
| **Modern stable build** | Một JDK **được hỗ trợ** | `--release` mục tiêu + **không preview** khi dùng `import module` final | Tạo artifact có thể triển khai lâu dài |
| **Future compatibility** | Các JDK mới được chấp thuận | Compile/run/test từng phiên bản và dependency | Phát hiện API đã đổi, preview bị rút hoặc toolchain mismatch |

**Không chạy lane Java 23 preview trên agent JDK 25 chỉ bằng cách đổi một số trong `--release`.** Thất bại ở đây là **đúng thiết kế JEP 12 và JVMS**, không phải lỗi phiên bản Gradle/Maven.

## 9. Chẩn đoán lỗi preview theo triệu chứng

### 9.1. Không bật preview ở compiler

Dấu hiệu có thể gặp:

```text
error: ... is a preview feature and is disabled by default
error: use --enable-preview to enable ...
```

**Nguyên nhân:** source sử dụng cú pháp/API preview của bản compiler hiện hành nhưng compiler chạy ở chế độ chuẩn.

**Hướng xử lý:** xác minh tính năng thật sự là preview ở **release nào**, xác minh `javac --version`, sau đó truyền **`--enable-preview --release <same-release>`**. Nếu tính năng đã **final**, ưu tiên **nâng source/build target** phù hợp thay vì kéo dài sử dụng preview cũ.

### 9.2. `--enable-preview` kết hợp sai `--release`

Lỗi dạng:

```text
error: invalid source release ... with --enable-preview
       (preview language features are only supported for release ...)
```

**Nguyên nhân:** dùng `javac` của **JDK N mới** nhưng yêu cầu **preview của release khác**. Thậm chí khi compiler còn hỗ trợ `--release 23` để biên dịch **Java 23 standard**, nó **không** hỗ trợ `--enable-preview --release 23` nếu chính compiler là JDK 25.

**Hướng xử lý:** chọn **toolchain JDK 23** cho bài Java 23 preview; hoặc **di trú mã** rồi biên dịch không preview bằng JDK đã chuẩn hóa feature.

### 9.3. Compiler đúng bản nhưng JVM thiếu `--enable-preview`

Lỗi thường có dạng:

```text
java.lang.UnsupportedClassVersionError:
  Preview features are not enabled for ...
  (class file version 67.65535).
```

**Nguyên nhân:** runtime JDK 23 gặp class gắn marker preview **67.65535**, nhưng không bật preview.

**Hướng xử lý:** thêm `--enable-preview` vào **JVM process chạy class đó** — có thể là unit test, application launcher hoặc service, không phải chỉ đặt ở compile task.

### 9.4. JVM khác bản phát hành

Dấu hiệu có thể là `UnsupportedClassVersionError` kèm nội dung kiểu:

```text
Preview features are not supported for class file version 67.65535.
... recognizes preview features for class file version 69.65535.
```

**Nguyên nhân:** preview class file **Java 23** được đưa vào JVM **Java 25**. JVM không cho load class preview của release khác. Đặt `--enable-preview` trên Java 25 **không thể chuyển marker 67.65535 thành 69.65535**.

**Hướng xử lý:** biên dịch lại từ source với cú pháp/JDK đích mới, kiểm tra source compatibility và dependencies. **Không sửa byte header** để “qua mặt” loader.

### 9.5. JVM quá cũ so với class thường

Ví dụ:

```text
class file version 69.0
runtime chỉ hỗ trợ đến version 67.0
```

**Nguyên nhân:** build bằng target Java 25 nhưng chạy trên runtime Java 23 — lỗi **class version quá mới**, **không nhất thiết liên quan preview**.

**Hướng xử lý:** dùng JDK runtime phù hợp hoặc compile lại theo `--release 23` **chỉ với source/APIs chuẩn Java 23**. Không thể ép Java 25 feature/APIs mới xuống Java 23 chỉ bằng `--target`.

### 9.6. `ClassNotFoundException` hoặc `Could not find or load main class`

Đây thường là **classpath/module-path/output directory** sai:

```bash
# Nếu biên dịch ra -d out23:
java --enable-preview -cp out23 ModuleImportDemo
```

Nếu class có package `demo` thì tên chạy phải là `demo.ModuleImportDemo` và classpath root là thư mục **cha của `demo/`**. **Không** dùng cờ `--enable-preview` để sửa lỗi không tìm thấy class.

### 9.7. IDE chạy được nhưng test runner thất bại

Có thể IDE dùng `javac 23` và `java 23`, trong khi Maven/Gradle test JVM thực tế là `java 25` hoặc thiếu `--enable-preview`. Kiểm tra:

- Toolchain nào tạo **class file**? `javac --version`.
- Class version thật? `javap -verbose`.
- Test runner dùng VM nào? Log startup version + VM args.
- Runtime có nhận `--enable-preview` không?
- Build cache có đang tái sử dụng class preview của release cũ không?

**Không sửa bằng xóa toàn bộ repository hoặc đổi `PATH` toàn hệ thống**. Thay đúng build output và toolchain lỗi.

## 10. Test tự động: điều kiện dương và âm

### 10.1. Test case cho Java 23 preview

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **P01** | `java --version` và `javac --version` đều là 23 | Môi trường hợp lệ |
| **P02** | Biên dịch `ModuleImportDemo.java` bằng `javac --enable-preview --release 23` | Compile thành công, có thể có preview warning/note |
| **P03** | `javap -verbose` kiểm tra output | **major=67, minor=65535** |
| **P04** | Chạy bằng `java --enable-preview` của JDK23 | In `JAVA 23 PREVIEW` |
| **P05** | Biên dịch JDK23 nhưng không bật preview | **Bị từ chối** |
| **P06** | Chạy class 67.65535 trên JDK23 không bật preview | **Bị từ chối** |
| **P07** | Chạy class 67.65535 trên JVM JDK25 kể cả bật preview | **Bị từ chối do release mismatch** |
| **P08** | Dùng `java --enable-preview --source 23 ModuleImportDemo.java` trên JDK23 | In `JAVA 23 PREVIEW` |
| **P09** | Dùng `jshell --enable-preview` trên JDK23 | Snippet `import module java.base` hoạt động |

Trong pipeline, phép thử âm **cần thành công khi lệnh mục tiêu thất bại đúng lý do**. Đừng đánh dấu `FAIL` của `P05` hoặc `P06` là lỗi CI toàn bộ nếu đó là **hành vi được thiết kế để chứng minh**.

### 10.2. Test case khi chuyển sang JDK 25+

| ID | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **M01** | Biên dịch lại `ModuleImportDemo.java` bằng `javac --release 25` | PASS **không** cần preview |
| **M02** | Chạy bằng `java` JDK25 | PASS và in `JAVA 23 PREVIEW` |
| **M03** | `javap -verbose` xem bản mới | Major **69**, minor **0** nếu không dùng preview nào khác |
| **M04** | Biên dịch/chạy `MarkdownDocsDemo.java` với `javac --release 23` ở JDK25 | `///` docs vẫn là cú pháp hợp lệ của Java23 (không cần preview) |
| **M05** | Xóa mọi `--enable-preview` khỏi chương trình chỉ dùng module import đã final | Không phát sinh lỗi preview-disabled |
| **M06** | Chạy regression tests + external dependencies | Không còn lệ thuộc vào APIs/semantics preview của bản cũ |

**M04 có điều kiện:** compiler JDK25 phải vẫn hỗ trợ source target Java23 (JDK25 hiện hỗ trợ); khi các compiler mới hơn giảm thời gian giữ các bản `--release` cũ, kiểm tra `javac --help` và dùng toolchain thích hợp. Không coi một target cũ sẽ còn mãi trong mọi JDK tương lai.

### 10.3. Kiểm tra output class version một cách có chủ đích

Nếu bạn muốn CI xác nhận class không còn preview marker, nên kiểm tra **cả major và minor**:

```bash
javap -verbose -classpath out25 ModuleImportDemo
```

Trên PowerShell:

```powershell
$details = javap -verbose -classpath out25 ModuleImportDemo
$details | Select-String 'major version','minor version'
```

Đừng chỉ kiểm tra tên `.jar` hoặc manifest `Implementation-Version` rồi suy ra bytecode bên trong tương thích. Một JAR có thể chứa class files từ nhiều nguồn; multi-release JAR có các lớp dưới `META-INF/versions/`. Với sản phẩm thật, cần kiểm soát **cả các dependencies** và toolchain sinh từng artifact.

### 10.4. Kiểm thử source ổn định không sử dụng preview

Nếu hệ thống vẫn cần target **Java 23 nhưng không được phép mang preview**, hãy thay cú pháp module import bằng **imports chuẩn lâu đời**:

```java
import java.util.List;
import java.util.stream.Collectors;

public class StableImportDemo {
    public static void main(String[] args) {
        List<String> words = List.of("java", "23", "stable");
        String result = words.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));
        System.out.println(result);
    }
}
```

Trên JDK23 hoặc compiler hỗ trợ `--release 23`:

```bash
javac --release 23 -d out-stable StableImportDemo.java
java -cp out-stable StableImportDemo
```

Đầu ra:

```text
JAVA 23 STABLE
```

Output **67.0** (không preview) thường chạy trên JVM mới hơn khi dependencies còn tương thích. Với Java 23 runtime, không cần `--enable-preview` cho chương trình này.

**Cách học bền vững:** nắm vững ý nghĩa preview marker và compiler/runtime flags, sau đó **ưu tiên mã chuẩn** khi làm phần mềm mới. Đây là kiến thức vẫn đúng trên các bản JDK hiện tại và hữu ích khi tính năng preview sau này được chuẩn hóa.

## 11. Những giới hạn quan trọng khi nâng cấp

### 11.1. Nâng JDK không chỉ đổi số ở compiler flags

Java 23 preview có thể thay đổi **tên API, kiểu dữ liệu, cú pháp, điều kiện type checking hoặc hàm tiện ích** trong bản chuẩn hóa:

- **Module import**: JEP 476 Java 23 preview → JEP 511 Java 25 final; ví dụ hiện tại có thể biên dịch lại trực tiếp.
- **Compact source files/instance main**: Java 23 JEP 477 preview có cơ chế `java.io.IO` và import ngầm khác cách chuẩn hóa Java 25 JEP 512, nên **không copy ví dụ `println(...)` cũ vào code mới mà bỏ qua thay đổi**.
- **Flexible constructor bodies**: JEP 482 Java 23 preview → JEP 513 Java 25 final; đọc restrictions của phiên bản đích.
- **Class-File API**: JEP 466 Java 23 preview → JEP 484 Java 24 final; những API signatures trong preview có thể khác bản chuẩn.
- **Stream Gatherers**: JEP 473 Java 23 preview → JEP 485 Java 24 final; mã cũ cần được thử với JDK đích.
- **Scoped Values**: JEP 481 Java 23 preview → JEP 506 Java 25 final; mô hình API đã trải qua điều chỉnh.

**Không có lời hứa tương thích source/binary giữa preview của Java 23 và Java 25**. Cách nâng đúng là đọc release notes/JEP tương ứng, cập nhật source, build bằng compiler mới và chạy tests trên JVM mới.

### 11.2. Không phụ thuộc vào preview đã có kế hoạch rút lại

Ngày **09/11/2026**, nhóm OpenJDK Amber thông báo **dự định ngừng phát triển primitive types in patterns, `instanceof` và `switch`**, gắn với các JEP 455/488/507/530/532, và **dự kiến loại khỏi JDK 28**. Cơ chế **Constant Patterns** được nghiên cứu theo hướng khác, nhưng tại thời điểm bài này không phải một API thay thế đã final.

Vì vậy:

- Với code production mới, **không phụ thuộc JEP 455** như một tính năng ổn định lâu dài.
- Với code có sẵn, lưu lại test cases và chuẩn bị **di trú lại type checks/switch** bằng cú pháp chuẩn hiện hành nếu cần.
- Không giả định `--enable-preview` ở JDK 28 sẽ tiếp tục bật primitive patterns.
- Khi nâng tới bản JDK sau, kiểm tra **JEP/changelog thực tế** thay vì xem kế hoạch như một release note đã phát hành.

Thông tin này minh họa rõ **preview có thể bị rút**, điều mà đặc tả **JEP 12 — Preview Features** đã cho phép từ đầu.

### 11.3. Không dùng `--enable-preview` như security boundary

`--enable-preview` chỉ cho phép dùng các preview features tương ứng. Nó **không**:

- Cho phép truy cập mọi internal JDK packages.
- Bật `native access` cho các phương thức JNI/FFM restricted.
- Tạo sandbox an toàn để chạy code tải từ Internet.
- Làm cho API mật mã/thuật toán provider không hỗ trợ trở nên khả dụng.
- Sửa lỗi thiếu JAR, thiếu module exports, classpath hoặc dependency.
- Bảo đảm mọi preview feature sẽ được giữ nguyên trên JDK tương lai.

Trong phần mềm thật, vẫn cần các cơ chế **authorization, OS process isolation, dependency validation, testing và compatibility checks** riêng.

## 12. Bộ câu hỏi thực hành và đáp án

### Bài 1 — Xác định toolchain

Bạn chạy `javac --version` thấy **25.0.1**, còn `java --version` thấy **23.0.x**. Có nên dùng `javac --enable-preview --release 23` để biên dịch tính năng Java 23 preview?

**Đáp án:** không; compiler **JDK 25 không hỗ trợ preview Java 23**. Chọn lại compiler JDK23 hoặc nâng cấp source để dùng tính năng đã final trên JDK25.

### Bài 2 — Vì sao cần hai lần bật preview?

Đã biên dịch thành công trên JDK23 với `--enable-preview`, nhưng chạy `java -cp out23 ModuleImportDemo` bị lỗi. Vì sao?

**Đáp án:** runtime là JVM khác process; class mang marker **67.65535** nên JVM23 cũng cần `--enable-preview` lúc load.

### Bài 3 — Đổi JVM nhưng giữ class cũ

`ModuleImportDemo.class` là **67.65535**. Bạn copy sang server JDK25 và bật `java --enable-preview`. Chạy được không?

**Đáp án:** không; JVM25 không load preview classfile gắn Java23. **Biên dịch lại source** trên JDK25 với `--release 25`, không preview cho `import module` đã final.

### Bài 4 — So sánh `--release` và `--source`

Tại sao `javac --enable-preview --release 23` nên được ưu tiên hơn `-source 23` khi tạo artifact thực hành có target Java23?

**Đáp án:** `--release` kiểm soát **source level, bytecode target và Java SE API availability**; `-source` chủ yếu quy định cú pháp và có thể cần cấu hình tương thích thêm. Dù vậy, `--release` cũng không bảo đảm mọi dependency bên ngoài Java SE tương thích.

### Bài 5 — Tính năng đã final

JDK25 có cần `--enable-preview` để biên dịch `import module java.base;` không?

**Đáp án:** không; JEP 511 đã chuẩn hóa từ Java25. Nếu class còn marker 67.65535 thì đó là **artifact cũ**, hãy biên dịch lại.

### Bài 6 — Markdown Javadoc

Vì sao `///` documentation comments trong Java23 không cần preview flags, dù được giới thiệu cùng thời kỳ nhiều preview features?

**Đáp án:** **JEP 467 là tính năng đã chuẩn hóa trong Java 23**. Thời điểm ra mắt và trạng thái preview là hai thuộc tính khác nhau.

### Bài 7 — Source-file mode

Lệnh `java --enable-preview --source 23 ModuleImportDemo.java` và `javac -d out23 ...` khác nhau về output và ứng dụng nào phù hợp?

**Đáp án:** source-file mode biên dịch trong bộ nhớ để chạy nhanh; `javac -d` tạo class files kiểm tra/đóng gói được, phù hợp CI/artifact. Cả hai vẫn cần **JDK23** nếu source dùng **preview của JDK23**.

### Bài 8 — Đọc thông báo lỗi

Bạn thấy `UnsupportedClassVersionError` có nội dung **class file version 67.65535**. Ba câu cần hỏi trước khi sửa là gì?

**Gợi ý:** JVM hiện chạy phiên bản nào? JVM có bật preview chưa? Class có được build từ **JDK23 preview** và còn phù hợp source/runtime hiện tại không?

### Bài 9 — Chọn công nghệ có giá trị dài hạn

Trong một dự án mới cuối năm 2026, nên chọn **module imports Java25 final**, **Markdown Javadoc Java23 standard**, hay **primitive types in patterns Java27 preview** cho code nền tảng ổn định?

**Đáp án:** ưu tiên hai tính năng **đã final** nếu phù hợp; không phụ thuộc primitive patterns vì OpenJDK đã **thông báo kế hoạch rút khỏi JDK28**.

### Bài 10 — Thiết kế CI migration

Hãy vẽ pipeline gồm **historical lane** (JDK23 có preview), **modern lane** (JDK25+ không preview cho feature đã final) và **negative tests**. Mỗi lane phải ghi rõ compiler/runtime, flags, expected class version và lý do một lỗi được coi là PASS hay FAIL.

**Gợi ý:** dùng bảng P01–P09 và M01–M06, kiểm `javap`, không trộn cache và không dùng JDK25 compiler để giả lập JDK23 preview.

## 13. Quy trình nâng mã preview sang JDK được hỗ trợ

Khi kế thừa một repository có Java 23 preview, **đừng bắt đầu bằng cách thêm `--enable-preview` vào mọi nơi**. Hãy kiểm kê để biết **tính năng nào thực sự được sử dụng** và trạng thái của nó trong bản JDK đang chọn.

### Bước 1 — Kiểm kê compiler và các tệp artifact

Thu thập:

- `java --version`, `javac --version`, `JAVA_HOME`, IDE SDK, test runner JVM.
- `--release`, `--source` và flags preview ở compile/test/run tasks.
- Class-file **major/minor** trong build output và dependencies quan trọng.
- Các lỗi runtime và các bản JDK mà người dùng cuối cần hỗ trợ.

**Không kết luận toàn bộ artifact là preview chỉ vì startup script có `--enable-preview`.** Có thể flag đã được để lại sau khi tính năng final. Ngược lại, một JAR có thể chứa class 67.65535 dù script chạy đã xóa flag.

### Bước 2 — Đối chiếu JEP và trạng thái trên JDK đích

| Nếu repository dùng... | Cần làm |
| --- | --- |
| `import module java.base;` | Trên **JDK 25+**, dùng cú pháp final, biên dịch lại không preview |
| `///` Javadoc Markdown | Đây đã là Java 23 standard; không cần chuyển về Javadoc comment cũ |
| Implicit class/instance main kiểu JEP 477 | Đối chiếu **JEP 512** và thay đổi cú pháp/IO của Java 25 |
| Constructor statements trước `super(...)` | Đối chiếu **JEP 513** và ràng buộc constructor body mới |
| `java.lang.classfile` phiên bản preview Java 23 | Chuyển sang API **chuẩn Java 24+** và test lại source/binary |
| `java.util.stream.Gatherer` Java 23 preview | Dùng API **chuẩn Java 24+** theo JEP 485 |
| `ScopedValue` preview | Dùng API **chuẩn Java 25+**, cập nhật các lời gọi đã thay đổi |
| `StructuredTaskScope` Java 23 preview | Xem **JDK hiện hành**; API vẫn preview ở Java 27, không mặc định code cũ còn biên dịch |
| Primitive patterns Java 23 preview | Không mở rộng phụ thuộc; theo dõi **kế hoạch rút JDK 28** và thiết kế cách thay thế |

### Bước 3 — Sửa source rồi mới bỏ flag preview

Với `ModuleImportDemo`, trên JDK 25+ có thể giữ nguyên source và chạy:

```bash
javac --release 25 -d out25 ModuleImportDemo.java
java -cp out25 ModuleImportDemo
```

Với feature có **API đổi chữ ký**, cần sửa source trước. Không xóa `--enable-preview` trong CI rồi hy vọng bộ build tự biến preview API thành standard API. Bỏ flag là **hệ quả của việc đã di trú xong**, không phải bản thân thao tác di trú.

### Bước 4 — Cập nhật tests và artifacts

1. Tạo **build output mới** tách khỏi `out23`.
2. Kiểm tra **major/minor** bằng `javap -verbose`.
3. Chạy unit/integration tests trong đúng JDK đích.
4. Kiểm tra classpath/module-path và các third-party libraries.
5. Nếu sản phẩm dùng custom classloaders hoặc instrumentation, kiểm thử loading và bytecode compatibility riêng.
6. Không tái sử dụng JAR 67.65535 từ cache khi đã chuyển runtime sang JDK 25.

### Bước 5 — Chọn chính sách hỗ trợ lâu dài

Theo chính sách của tổ chức, chọn một **JDK được vendor hỗ trợ** để triển khai. Nếu phải giữ một nhánh Java 23 chỉ để kiểm chứng lịch sử, cô lập nó thành một **compatibility/test lane** được định nghĩa rõ và không xem đó là nền tảng bảo mật production.

**Không có đảm bảo một preview luôn được chuẩn hóa.** Trường hợp primitive patterns năm 2026 cho thấy tại sao ổn định API cần được xác minh theo **JEP và release notes tại thời điểm triển khai**, chứ không chỉ theo nhãn “đã thử nghiệm vài phiên bản”.

## 14. Checklist cuối trước khi build/run Java 23 preview

```text
[ ] Hiểu rõ tính năng đang thử là Java23 preview hay đã standard
[ ] Chỉ dùng Java23 preview trong bài tái hiện; chọn JDK được hỗ trợ cho dự án mới
[ ] javac --version là JDK 23
[ ] java --version là JDK 23
[ ] JAVA_HOME/PATH và IDE/CI toolchain không bị lẫn JDK
[ ] javac --enable-preview --release 23 (hoặc -source 23) để compile
[ ] Nếu dùng javac với --release 23, kiểm tra API availability đúng release
[ ] javap -verbose cho class dùng preview cho major 67, minor 65535
[ ] java --enable-preview để load class preview Java23
[ ] Test JVM, IDE launch, source-file mode và JShell dùng cùng release
[ ] Không đưa class 67.65535 nguyên trạng lên runtime Java24/25/26/27
[ ] Có test âm cho thiếu flag compile/runtime và JVM mismatch
[ ] Không nhầm incubator --add-modules với preview --enable-preview
[ ] Không đặt preview flags cho Javadoc Markdown JEP467 standard
[ ] Khi feature đã final, biên dịch lại bằng compiler JDK mục tiêu, bỏ preview
[ ] Không áp dụng primitive patterns như stable feature mới (kế hoạch rút JDK28)
[ ] Không trộn output/cache của out23 và out25
[ ] CI kiểm tra compiler version, runtime version, major/minor và test results
[ ] Xác minh vendor release notes/JEP khi nâng major JDK
```

## 15. Tài liệu chính thức và nguồn cập nhật

- [Oracle JDK 23 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): quy tắc `javac --enable-preview --release N`, `java --enable-preview`, JShell/Javadoc và khả năng không tương thích giữa releases.
- [Oracle JDK 23 — `javac` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): `--enable-preview` kết hợp `-source`/`--release` và các lựa chọn build.
- [Oracle JDK 23 — `java` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html): launcher, source-file mode, `--source`, `--enable-preview` và ý nghĩa của classpath.
- [Oracle JDK 23 — `jshell` command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/jshell.html): `--enable-preview` cho snippets của release tương ứng.
- [Oracle JDK 23 — Java Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): các language previews của Java23 và liên kết tới JEPs.
- [Oracle JDK 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): ví dụ `import module java.base;` ở Java23 preview.
- [Oracle JDK 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): những tính năng được chuẩn hóa tới Java25, preview còn có ở Java27.
- [Oracle JVMS Java SE 23 — `4.1 ClassFile structure`](https://docs.oracle.com/javase/specs/jvms/se23/html/jvms-4.html): class major **67** và quy định minor **65535** cho preview class files.
- [Oracle JVMS Java SE 27 — `1.5 Preview Features`](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-1.html#jvms-1.5): lý do preview classfile của một release chỉ được load đúng release đó.
- [OpenJDK JEP 12 — Preview Features](https://openjdk.org/jeps/12): vòng đời preview, có thể final, re-preview hoặc bị rút.
- [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): nguồn gốc của ví dụ ở Java23.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): trạng thái **final Java25** của module imports.
- [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): tính năng **standard Java23**, không cần preview.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): trạng thái Java25 final và các thay đổi so với JEP477.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): Java25 final cho hướng constructor bodies.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484) và [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): hai API preview quanh Java23 đã final ở Java24.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): API Scoped Values final Java25.
- [OpenJDK JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): Structured Concurrency tiếp tục preview ở Java27.
- [OpenJDK JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): trạng thái preview ở Java27.
- [OpenJDK Amber — Thông báo rút primitive patterns, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): **kế hoạch** ngừng phát triển và loại tính năng khỏi JDK28, là thông tin cần thiết khi cân nhắc rủi ro preview cuối năm 2026.

**Tóm tắt:** Để biên dịch và chạy **preview Java 23**, cần dùng đúng **`javac` JDK23 + `--enable-preview --release 23`** và **`java` JDK23 + `--enable-preview`**. Class dùng preview language feature thường có version **67.65535**, **không chạy trên JVM phát hành khác** dù JVM đó có bật preview. `import module java.base;` là ví dụ có giá trị vì được **chuẩn hóa từ Java25**, nên giải pháp cho dự án mới là **biên dịch lại với JDK đang được hỗ trợ mà không giữ flags preview cũ**. Các tính năng đã standard như **Javadoc Markdown JEP467** không cần preview; các preview còn thay đổi hoặc có kế hoạch rút phải được đánh giá riêng. **Đúng phiên bản, đúng trạng thái và đúng mục tiêu triển khai** là ba điều quan trọng hơn việc chỉ thêm một cờ JVM.
