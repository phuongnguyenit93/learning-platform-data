# JEP 494: Module Import Declarations — preview lần 2 trong Java 24

## 1. Mục tiêu và bối cảnh

**Module Import Declarations** cho phép đưa các kiểu công khai từ những package mà một module xuất ra vào phạm vi sử dụng chỉ bằng một câu lệnh:

```java
import module java.base;
```

Trong **Java SE 24**, đây là **preview lần thứ hai** theo [JEP 494](https://openjdk.org/jeps/494), tiếp nối JEP 476 ở Java 23. Từ **Java SE 25**, tính năng đã trở thành **chính thức** theo [JEP 511](https://openjdk.org/jeps/511). Vì vậy, kiến thức về cú pháp, phạm vi import và xử lý tên trùng vẫn hữu ích khi phát triển trên JDK mới; yêu cầu `--enable-preview` trong bài chỉ áp dụng khi **biên dịch/chạy bằng JDK 24**.

Bài học thuộc chủ đề **Import module** trong chương trình Java 24. Sau khi học, bạn sẽ:

1. Giải thích vì sao `import module M;` rút ngắn danh sách `import` mà vẫn tuân thủ hệ module của Java (JPMS).
2. Phân biệt `import module` với `import package.*`, `requires` và `requires transitive`.
3. Đọc đúng quy tắc import theo `exports`, module readability và quan hệ phụ thuộc bắc cầu.
4. Phân tích các thay đổi quan trọng của **preview lần 2** so với lần đầu ở Java 23.
5. Chạy được ví dụ trên JDK 24, xử lý lỗi trùng tên hoặc module chưa được resolve và đưa ra lựa chọn hợp lý cho mã đang bảo trì.

> **Lưu ý về hiện trạng:** Không gọi `import module` là một tính năng preview “hiện nay” một cách chung chung: đây là trạng thái lịch sử **của Java 24**. Tại Java 25 trở đi, cú pháp này đã được chuẩn hóa. Đối với mã triển khai thực tế, kiểm tra phiên bản JDK đích, khả năng hỗ trợ của nhà cung cấp và tài liệu đúng release.

## 2. Vấn đề: nhiều package thuộc cùng một module

Trước khi có `import module`, một chương trình sử dụng nhiều kiểu ở các package khác nhau trong `java.base` thường cần:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
```

Cách nhập theo wildcard cũng vẫn phải lặp lại tên từng package:

```java
import java.time.*;
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
```

Nguyên nhân là **package** và **module** là hai mức tổ chức khác nhau: `import java.util.*;` chỉ import kiểu từ `java.util`, **không** bao gồm `java.util.stream`, `java.util.function` hoặc các package con. Java 9 đã có module để gom những package thành một đơn vị cung cấp API, nhưng chưa có cú pháp import các kiểu theo module.

Với Java 24 khi bật preview, hoặc Java 25+ khi tính năng đã chính thức, có thể viết:

```java
import module java.base;
```

Đây là cách import **các kiểu từ các package exported** của `java.base` theo nhu cầu tại thời điểm phân giải tên. Nó không import mọi thứ nằm trong JDK, không nhập trực tiếp các trường/phương thức static, và không vượt qua quy tắc `exports` hoặc `requires` của hệ module.

## 3. Cú pháp và phạm vi chính xác

Theo [JLS 24, đặc tả preview §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html), cú pháp là:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Ví dụ:

```java
import module java.base;
import module java.sql;
```

Phạm vi import được tính như sau:

| Thành phần | `import module M;` có tác dụng gì? |
| --- | --- |
| Kiểu `public` ở package do `M` **export** cho module hiện tại | Được import theo nhu cầu (*on demand*), có thể dùng tên ngắn nếu không xung đột |
| Kiểu `public` ở module mà module hiện tại đọc được thông qua quan hệ **`requires transitive`** của `M` | Cũng có thể được import theo nhu cầu; quy tắc được áp dụng đệ quy theo graph đọc module |
| Package không `exports` hoặc chỉ `exports ... to` cho module khác | **Không** được import nhờ câu lệnh này |
| Kiểu không `public`, thành viên `private`/`protected` không thể truy cập | **Không** được mở quyền truy cập |
| Thành viên `static` của lớp | Không được import như `import static`; vẫn truy cập qua tên lớp hoặc dùng `import static` riêng |
| Các file nguồn khác trong cùng package | Không tự nhận các import của file này: mỗi compilation unit có phạm vi import riêng |

Ví dụ cụ thể, `java.sql` có các phụ thuộc **transitive** tới các module có API như `java.logging` và `java.xml`. Do đó, trong bối cảnh các module được resolve/read đúng, `import module java.sql;` cho phép dùng các kiểu từ `java.sql` cùng những kiểu exported của các module transitive đó. Nó **không** có nghĩa mọi module gián tiếp trong đồ thị phụ thuộc đều được import: phân biệt `requires transitive` với một phụ thuộc `requires` thông thường.

### 3.1. `import module` khác `requires` như thế nào?

Trong dự án JPMS, hai lệnh giữ vai trò khác nhau:

```java
// module-info.java — mô tả phụ thuộc giữa các module
module com.example.app {
    requires java.sql;
}
```

```java
// App.java — giúp dùng tên lớp ngắn trong compilation unit này
import module java.sql;

class App {
    java.sql.Connection connection;
}
```

- **`requires java.sql;`** trong `module-info.java` quyết định module ứng dụng có **đọc được** `java.sql` hay không.
- **`import module java.sql;`** ở file nguồn quyết định những tên kiểu exported nào có thể sử dụng **không cần tên package đầy đủ**.
- **`requires transitive java.sql;`** còn công bố mối phụ thuộc bắc cầu cho module **phụ thuộc vào ứng dụng này**; đây là một quyết định về cấu trúc API của module, hoàn toàn khác việc tiện lợi hóa tên kiểu trong file nguồn.

Đặc tả yêu cầu module được nêu trong `import module M;` phải **được module hiện tại đọc được**, nếu không là lỗi biên dịch. Lệnh import **không tự thêm** `requires`, không tự resolve module vắng mặt và không thay `--module-path`/`--add-modules` khi công cụ cần những tùy chọn đó.

Mã không có `module-info.java` vẫn có thể dùng `import module` trong **unnamed module**, nếu module đích nằm trong tập module đã resolve và có thể đọc được. Đây là trường hợp phổ biến khi dùng `java.base` và `java.sql` trong ứng dụng classpath.

### 3.2. Tác động chỉ ở độ ngắn của tên kiểu

Hai biểu thức sau cùng tham chiếu một kiểu:

```java
import module java.base;

class TypeNames {
    List<String> a = List.of("a");
    java.util.List<String> b = java.util.List.of("b");
}
```

Java không sinh ra phiên bản `List` mới chỉ vì có `import module`. Tương tự, câu lệnh import không khiến API `java.lang.classfile` có mặt ở những JDK trước Java 24, hay tự kích hoạt AOT, Stream Gatherers hoặc các cải tiến virtual threads. Các năng lực này phụ thuộc vào **phiên bản JDK và khả năng runtime thực sự**.

## 4. Những thay đổi quan trọng của preview lần 2 (JEP 494)

| Khía cạnh | Java 23 — JEP 476 (preview đầu) | Java 24 — JEP 494 (preview lần 2) |
| --- | --- | --- |
| Import các package exported của một module bằng `import module M;` | Được giới thiệu | Tiếp tục được hỗ trợ |
| `import java.awt.*;` khi cùng có `import module java.base;` và `import module java.desktop;` | Quy tắc che khuất module import chưa theo dạng được điều chỉnh ở lần 2 | **Type-import-on-demand** có thể che khuất các kiểu nhập qua module import, giúp xử lý trùng tên thuận tiện hơn |
| Phụ thuộc bắc cầu tới `java.base` trong `module-info.java` | Chưa cho phép khai báo trực tiếp `requires transitive java.base` | Cho phép, vì hữu ích cho các module gom nhóm API |
| `java.se` | Chưa có quan hệ transitive tới `java.base` như lần 2 | `java.se` khai báo phụ thuộc bắc cầu vào `java.base`, cho phép import đầy đủ API Java SE qua `import module java.se;` khi module đã được resolve |

Các thay đổi này được nêu trong [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) và [đặc tả JLS preview JEP 494](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html). Java 25 đã chính thức hóa theo JEP 511 **mà không có thay đổi đáng kể về thiết kế cú pháp**, vì vậy hiểu đúng quy tắc này vẫn có giá trị trên những JDK mới.

### 4.1. Vì sao `java.se` cần chú ý?

`java.se` là module tổng hợp các API Java SE và bản thân nó không trực tiếp export package nào. Nó `requires transitive` nhiều module khác; từ Java 24, quan hệ transitive tới `java.base` cũng được bổ sung trong khuôn khổ preview. Nhờ đó:

```java
import module java.se;
```

có thể import theo nhu cầu các kiểu từ **toàn bộ API Java SE được export và đọc được**. Tuy nhiên, `java.se` **không thuộc tập root module mặc định** của ứng dụng chạy trên unnamed module. Nếu dùng kiểu thuộc các module đó, ví dụ Java 24 có thể cần:

```bash
javac --enable-preview --release 24 --add-modules java.se SeDemo.java
java --enable-preview --add-modules java.se SeDemo
```

Với mã nguồn chạy trực tiếp trên JDK 24:

```bash
java --enable-preview --add-modules java.se SeDemo.java
```

Trong các câu lệnh này, `--add-modules java.se` giúp **resolve** module tổng hợp; `--enable-preview` bật **cú pháp import module** của Java 24. Hai tùy chọn giải quyết **hai vấn đề khác nhau**. Trên JDK 25+, riêng cú pháp import module không còn cần `--enable-preview`, nhưng yêu cầu module phải được resolve/read vẫn tồn tại.

## 5. Thực hành với JDK 24

### 5.1. Xác minh phiên bản công cụ

Trước khi thử ví dụ **preview lần 2**, kiểm tra:

```bash
java --version
javac --version
```

Hai công cụ phải thuộc **JDK 24**. `--enable-preview` chỉ bật các preview **của release JDK đang dùng**, nên không thể dùng một `javac` JDK 25+ để biên dịch lại **preview của Java 24** bằng `--release 24 --enable-preview`.

### 5.2. Ví dụ cơ bản: một import cho nhiều package thuộc `java.base`

Tạo file `ModuleImportDemo.java`:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 11, 29);
        List<Integer> values = List.of(2, 4, 6);
        int total = values.stream().mapToInt(Integer::intValue).sum();
        System.out.println(day + " - sum=" + total);
    }
}
```

`LocalDate` thuộc `java.time`; `List` thuộc `java.util`; `Integer` thuộc `java.lang`. Đây là các kiểu public trong package exported bởi `java.base` nên có thể dùng tên ngắn với module import.

Biên dịch và chạy **trên JDK 24**:

```bash
javac --enable-preview --release 24 ModuleImportDemo.java
java --enable-preview ModuleImportDemo
```

Kết quả kỳ vọng:

```text
2026-11-29 - sum=12
```

Lệnh `javac` có thể báo thông tin/cảnh báo về việc dùng preview; điều đó bình thường ở JDK 24. Muốn hiển thị chi tiết, thêm `-Xlint:preview` trong lệnh biên dịch.

Nếu chỉ chạy thử một file, source-file mode của JDK 24 cũng hỗ trợ:

```bash
java --enable-preview --source 24 ModuleImportDemo.java
```

Cờ phải đặt **trước tên file**. Trong source-file mode, launcher biên dịch và chạy mã nguồn trong cùng lệnh, nhưng khi build JAR hoặc class file cho ứng dụng thật, vẫn nên kiểm thử riêng bước `javac` và `java`.

### 5.3. Ví dụ transitive: module `java.sql`

`java.sql` export các kiểu như `Connection` và có quan hệ transitive với `java.logging`/`java.xml`. Thử file `SqlModuleImportDemo.java`:

```java
import module java.sql;

public class SqlModuleImportDemo {
    public static void main(String[] args) {
        Connection connection = null;
        Logger logger = Logger.getLogger("module-import-demo");
        logger.info("Connection configured: " + (connection != null));
    }
}
```

`Connection` được khai báo trong `java.sql`, còn `Logger` trong `java.util.logging` của module `java.logging`. Câu lệnh import module nhận cả những kiểu exported ở các module mà quan hệ transitive làm cho ứng dụng đọc được. Ví dụ không cần kết nối cơ sở dữ liệu thật.

```bash
javac --enable-preview --release 24 SqlModuleImportDemo.java
java --enable-preview SqlModuleImportDemo
```

Dòng log thể hiện `Connection configured: false`; **thời gian và định dạng** của thông báo có thể khác theo runtime. Nếu module không thuộc tập mặc định được resolve ở cấu hình Java cụ thể, cần bổ sung tùy chọn module thích hợp.

### 5.4. Ví dụ module tổng hợp `java.se`

Tạo `SeDemo.java`:

```java
import module java.se;

public class SeDemo {
    public static void main(String[] args) {
        List<String> names = List.of("A", "B");
        Color color = Color.BLUE;
        System.out.println(names.size() + " / " + color.getBlue());
    }
}
```

`List` từ `java.base`, `Color` từ `java.desktop`. Với **unnamed module**, bật preview và yêu cầu resolve `java.se`:

```bash
javac --enable-preview --release 24 --add-modules java.se SeDemo.java
java --enable-preview --add-modules java.se SeDemo
```

Kết quả kỳ vọng:

```text
2 / 255
```

Giá trị ví dụ này **không** chứng minh ứng dụng desktop luôn phải import cả `java.se`. Trong dự án thực tế, import cụ thể thường dễ review và giúp tránh trùng tên hơn. Chỉ dùng module tổng hợp khi mục đích thực sự cần sự tiện lợi đó.

## 6. Trùng tên kiểu và cách giải quyết

Import nhiều module cùng lúc có thể đưa vào scope các kiểu khác package nhưng **trùng simple name**. Ví dụ:

```java
import module java.base;
import module java.desktop;

class AmbiguousExample {
    List<String> names; // Có thể mơ hồ: java.util.List hay java.awt.List
}
```

Trong Java 24, `java.base` export `java.util.List`, `java.desktop` export `java.awt.List`. Khi dùng `List` không định danh package, trình biên dịch báo tên nhập không rõ ràng. Tương tự, `Label` có thể trùng giữa `java.awt.Label` và `java.lang.classfile.Label` (Class-File API được chuẩn hóa trong Java 24).

Ba cách xử lý:

**1. Thêm một single-type import — rõ ràng nhất khi chỉ cần vài kiểu:**

```java
import module java.base;
import module java.desktop;
import java.util.List;

class ResolvedList {
    List<String> names = List.of("Java", "24");
}
```

**2. Dùng type-import-on-demand để ưu tiên một package — quy tắc được bổ sung rõ ở preview lần 2:**

```java
import module java.base;
import module java.desktop;
import java.awt.*;

class AwtListExample {
    List awtList = new List(); // java.awt.List
}
```

**3. Dùng tên đầy đủ ở vị trí có thể gây hiểu nhầm:**

```java
import module java.base;
import module java.desktop;

class QualifiedTypes {
    java.util.List<String> names = java.util.List.of("a");
    java.awt.List widget = new java.awt.List();
}
```

Lựa chọn thứ nhất thường dễ duy trì nhất khi cần phân biệt hai `List` hoặc hai `Label`. Tránh đưa nhiều module lớn vào cùng file nếu bạn chỉ cần một vài kiểu, bởi số tên có thể xung đột tăng khi các API public được bổ sung trong JDK mới.

**Quy tắc cần nhớ:** `import module` chỉ nhập kiểu theo nhu cầu; khi có nhiều kiểu cùng tên từ các module import thì cần ưu tiên kiểu cụ thể qua import thường hoặc tên đầy đủ. Trên Java 24, `import java.awt.*` còn có quy tắc *shadow* kiểu nhập bằng `import module`, nên kết quả phân giải khác một số ví dụ thử nghiệm của Java 23. Tham khảo [JLS preview §6.4.1 và §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html).

## 7. Những hiểu nhầm khi ứng dụng

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| `import module java.base;` là cách khai báo ứng dụng phụ thuộc `java.base` | `import` ảnh hưởng phân giải tên trong file nguồn; phụ thuộc module thuộc `requires`/module resolution. Mọi module Java vốn đã đọc `java.base` theo quy tắc nền tảng |
| `import module M;` có nghĩa import tất cả package/kiểu kể cả `internal` | Chỉ lấy kiểu **public** từ package **được export và có thể truy cập**, không phá đóng gói JPMS |
| `requires transitive M` và `import module M` là tương đương | `requires transitive` thay đổi graph readability; `import module` chỉ giúp tham chiếu các kiểu bằng tên ngắn trong compilation unit |
| Dùng `--enable-preview` là đủ để sử dụng mọi module | Module vẫn cần được resolve/read; `java.se` trong unnamed module là ví dụ thường cần `--add-modules java.se` |
| Dùng `import module` sẽ tự động có Stream Gatherers, Class-File API, AOT hoặc ML-KEM/ML-DSA | Import chỉ ảnh hưởng tên kiểu trong nguồn. Sự hiện diện của API, thuật toán và hành vi runtime phụ thuộc JDK/version/provider |
| Java 24 preview nghĩa là cú pháp vẫn đang preview trên mọi JDK mới | **Java 25 đã chuẩn hóa tính năng này**. Cần lấy trạng thái từ tài liệu release đích |
| Mã dùng preview Java 24 có thể chạy class file nguyên vẹn trên JDK 25+ | Preview class file của Java 24 có ràng buộc version; nên biên dịch lại trên JDK mục tiêu và kiểm thử tương thích |

### Cách quyết định có dùng `import module` hay không

`import module` hữu ích cho ví dụ học tập, JShell, chương trình thử nghiệm, ứng dụng sử dụng đồng thời nhiều kiểu từ các package thuộc một module và một số thư viện modular đã thiết kế nhóm API rõ ràng. Với codebase sản phẩm, hãy cân nhắc **độ rõ ràng của các phụ thuộc** và **nguy cơ trùng tên kiểu** trong review, IDE và khi nâng cấp JDK. Cú pháp ngắn hơn không tự cải thiện hiệu năng hay bảo mật.

Khi yêu cầu chạy trên **Java 24**, phải chấp nhận preview và cấu hình compile/runtime cho đúng. Khi mục tiêu triển khai là **Java 25 hoặc bản mới hơn được hỗ trợ**, nên biên dịch lại bằng bản đích và dùng trạng thái **chính thức**, không giữ cờ preview chỉ vì bài hướng dẫn Java 24 có nó. Mọi API khác trong dự án (ví dụ Structured Concurrency, Vector API) vẫn phải xét trạng thái riêng, không suy theo `import module`.

## 8. Checklist kiểm thử và nâng cấp

1. **Khóa JDK:** kiểm tra `java --version`, `javac --version` tại terminal, IDE và CI. Kiểm tra runtime deploy độc lập với compiler.
2. **Đối chiếu trạng thái:** Java 23 = JEP 476 (first preview); Java 24 = **JEP 494 (second preview)**; Java 25 = **JEP 511 (final)**.
3. **Biên dịch đúng bản:** với JDK 24, dùng `javac --enable-preview --release 24 File.java`; khi chạy class từ preview, dùng `java --enable-preview ClassName`.
4. **Xác minh module:** kiểm tra `module-info.java`, `requires`/`requires transitive`, package `exports`, module path và `--add-modules` nếu module chưa được resolve.
5. **Kiểm tra tên trùng:** build lại các file dùng nhiều module import; thay tên đơn giản mơ hồ bằng `import package.Type;` hoặc fully qualified name.
6. **Chuyển JDK:** biên dịch lại ở release mới, rà soát đặc tả/Javadoc bản đích, chạy unit/integration test và loại bỏ `--enable-preview` nếu toàn ứng dụng không còn tính năng preview nào khác.
7. **Đánh giá cấu trúc dự án:** `import module` không thay thế khai báo dependency ở Maven/Gradle, `module-info.java`, `jlink` hoặc kiểm tra khả năng tương thích thư viện.

## 9. Tài liệu chính thức

- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): mục tiêu thiết kế, lý do đổi từ Java 23, các ví dụ trong JDK 24.
- [JLS Java 24 — Module Import Declarations (Second Preview), §6.4.1 và §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): quy tắc pháp lý về phạm vi, shadowing, `requires transitive` và readability.
- [Oracle Java 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): giải thích và ví dụ `java.base`, `java.sql`, `java.se`, tên trùng.
- [Oracle JDK 24 — Preview Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách bật `--enable-preview` ở compiler và runtime.
- [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): thay đổi của JEP 494 trong release 24.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) và [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): xác minh tính năng đã chính thức từ Java 25 và đối chiếu trong quá trình nâng cấp.
