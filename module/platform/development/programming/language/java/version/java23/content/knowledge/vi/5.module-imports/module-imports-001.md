# Trạng thái: preview đầu tiên ở Java 23, chính thức từ Java 25

## 1. Định hướng: bài học Java 23 nào vẫn dùng được hiện nay?

**Module Import Declarations** cho phép nhập các **kiểu public có thể truy cập** từ những package được module export chỉ bằng một câu lệnh:

```java
import module java.base;
```

Tính năng ra đời trong **Java 23 dưới dạng preview đầu tiên (JEP 476)**, được điều chỉnh trong **Java 24 dưới dạng preview thứ hai (JEP 494)**, và **chính thức trở thành một phần ngôn ngữ Java từ Java 25 (JEP 511)**. Trên **JDK 25, 26 và 27**, bạn có thể sử dụng mà **không cần `--enable-preview`**.

Bài thuộc chương **Import module** của module `JAVA_VERSION_JAVA23`. Chủ đề trực tiếp là **“Trạng thái: preview đầu tiên ở Java 23, chính thức từ Java 25”**: không chỉ học cú pháp, mà còn biết **khi nào cú pháp có giá trị sử dụng ổn định**, điểm thay đổi giữa hai bản preview, các điều kiện của Java Platform Module System (JPMS), và cách tránh đưa lối build preview cũ vào dự án hiện đại.

Bối cảnh module học Java 23 bao gồm Javadoc Markdown, công cụ, thư viện và hướng tiến hóa của ngôn ngữ Java. Trong đó, **module import** là ví dụ điển hình về một **tính năng ngôn ngữ chuyển từ preview sang final**. Không nên áp dụng một đoạn mã Java 23 preview nguyên trạng làm “chuẩn hiện hành” khi đã có cú pháp final của Java 25.

**Thông điệp quan trọng nhất:** `import module M;` là **cơ chế nhập tên kiểu vào phạm vi của một source file**. Nó **không tự tải thư viện**, **không thay `requires` trong `module-info.java`**, **không mở quyền truy cập package nội bộ**, và **không tự đưa các phương thức static vào phạm vi tên**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Trình bày đúng lộ trình **JEP 476 (JDK 23 preview) → JEP 494 (JDK 24 second preview) → JEP 511 (JDK 25 final)**.
2. Viết `import module java.base;` trên JDK 25+, chạy bằng `javac --release 25` mà không cần preview flag.
3. Giải thích các **public top-level types** trong những package được export và các module đọc gián tiếp qua `requires transitive`.
4. Phân biệt `import module`, `import java.util.*`, `import static`, `requires`, `exports`, `opens` và `--add-modules`.
5. Giải quyết **ambiguous simple names** như `List` hoặc `Label` khi nhiều modules được nhập.
6. Hiểu `import module java.se;` và trường hợp cần `--add-modules java.se` trong **unnamed module**.
7. Áp dụng trong cả **ordinary Java source**, **named module** và **compact source files** khi đúng bối cảnh JDK 25.
8. Chọn phiên bản build/runtime hợp lệ, tránh biên dịch Java 25 syntax như thể ứng dụng còn hỗ trợ trực tiếp Java 21/23.
9. Lập kế hoạch áp dụng có kiểm thử, phân biệt lợi ích giảm import với rủi ro tên kiểu xung đột.

## 2. Bảng trạng thái theo từng bản JDK

| Bản JDK | JEP | Trạng thái của module import | Cách hiểu đúng |
| --- | --- | --- | --- |
| **JDK 21–22** | Chưa có JEP này trong ngôn ngữ | **Chưa hỗ trợ `import module`**. | Code dùng cú pháp này không biên dịch được ở source level cũ. |
| **JDK 23** | [JEP 476](https://openjdk.org/jeps/476) | **First Preview** | Lần đầu cho phép nhập các package được module export; chưa phải tính năng final. |
| **JDK 24** | [JEP 494](https://openjdk.org/jeps/494) | **Second Preview** | Bổ sung quy tắc **type-import-on-demand ưu tiên hơn module import**, cho phép `requires transitive java.base`, và `java.se` transitively requires `java.base`. |
| **JDK 25 LTS** | [JEP 511](https://openjdk.org/jeps/511) | **FINAL / permanent** | Chính thức hóa module imports, không có thay đổi lớn so với second preview của 24. |
| **JDK 26** | JEP 511 đã final | **Tiếp tục là cú pháp chuẩn** | Không cần `--enable-preview` cho module import. |
| **JDK 27** | JEP 511 đã final | **Tiếp tục là cú pháp chuẩn** | Khi viết code mới, dùng semantics JDK 25+ và JLS hiện hành. |

**Mốc đối chiếu:** 29/11/2026. Ở mốc này, **JDK 25 là LTS**, JDK 27 là release đã phát hành. Bản Java 23 được giữ trong tài liệu để hiểu **lịch sử tính năng**, không phải khuyến nghị quay lại một JDK non-LTS để viết code mới.

Nguồn chính thức:

- [Oracle — Java Language Changes JDK 23](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): module import first preview.
- [Oracle — Java Language Changes JDK 24](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): second preview và các điều chỉnh.
- [Oracle — Java Language Changes JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): final theo JEP 511.
- [Oracle — Java Language Changes JDK 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): xác nhận trạng thái của những tính năng đã final.
- [JLS Java SE 25 — `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): đặc tả ngôn ngữ chính thức.

### 2.1. Timeline để nhớ mốc “preview → final”

```mermaid
flowchart LR
    A["JDK 23 • 2024\nJEP 476\nFirst Preview"] --> B["JDK 24 • 2025\nJEP 494\nSecond Preview"]
    B --> C["JDK 25 • 2025\nJEP 511\nFINAL"]
    C --> D["JDK 26 • 2026\nStandard syntax"]
    D --> E["JDK 27 • 2026\nStandard syntax"]
```

**Điểm đích cần nhớ là Java 25, không phải Java 23.** Bạn có thể học nguồn gốc ở JEP 476 nhưng source dùng production nên nhắm tới **JLS đã final** nếu dự án chọn module imports.

## 3. Vì sao Java cần thêm `import module`?

Từ lâu Java có nhiều kiểu import:

```java
// Nhập từng type:
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Stream;
import java.util.stream.Collectors;

// Hoặc nhập tất cả public top-level types trong một package:
import java.util.*;
import java.util.function.*;
import java.util.stream.*;
```

Một **module** như `java.base` export nhiều packages: `java.util`, `java.util.function`, `java.util.stream`, `java.nio.file`, `java.time` và những package khác. Dù muốn dùng các loại type nằm trong cùng một module, trước JEP 476 bạn vẫn phải viết **nhiều package imports**.

Từ Java 25:

```java
import module java.base;
```

có thể đưa vào phạm vi tìm kiếm những **public top-level classes và interfaces** thuộc các package mà `java.base` export cho source hiện tại. Với chương trình nhỏ, bài demo hoặc ứng dụng có API usage rải khắp `java.base`, lượng import boilerplate có thể giảm mạnh.

**Không phải:** `import module java.base;` nhập **tất cả các package của mọi module trong JDK**, hoặc nhập toàn bộ **static methods** của `java.lang.Math`. Nó chỉ có tác dụng theo những **package exports và readability rules** quy định trong JLS.

### 3.1. Đúng tên: module, package và type là ba thứ khác nhau

| Ví dụ | Bản chất | Cách dùng |
| --- | --- | --- |
| `java.base` | **Module name** | `import module java.base;` |
| `java.util` | **Package name** | `import java.util.*;` |
| `java.util.List` | **Public interface** | `import java.util.List;` |
| `java.lang.Math.max` | **Static method** | Gọi `Math.max(...)` hoặc `import static java.lang.Math.max;` |
| `java.desktop` | **Module name** | `import module java.desktop;` |
| `java.sql` | **Module name**, đồng thời có package trùng tên | `import module java.sql;` và `import java.sql.Connection;` là **hai dạng import khác nhau**. |
| `java.se` | **Aggregator module** | `import module java.se;` khi module được resolve/read. |

Sai thường gặp:

```java
// SAI: java.util là package, không phải module.
import module java.util;

// SAI: java.base là module, không phải tên một package.
import java.base.*;

// SAI: module import không có cú pháp wildcard theo tên module.
import module java.base.*;
```

Đây là ví dụ **cố ý không hợp lệ**; không đưa các dòng sai vào source production.

## 4. Cú pháp `import module M;` và phạm vi hiệu lực

JLS Java SE 25 định nghĩa:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Ví dụ hợp lệ:

```java
import module java.base;
import module java.sql;
import module java.desktop;
```

Module imports là **import-on-demand**, đưa các type candidates vào **phạm vi của compilation unit/source file**. Chúng **không tạo class, không thêm field/method runtime, không kéo mọi thư viện vào JAR**. Chỉ những tên kiểu thực sự tham chiếu mới được giải quyết.

Theo **JLS `7.5.5**, một module import nhập on demand:

1. Các **public top-level classes/interfaces** trong packages được module `M` **export tới module hiện tại**.
2. Các type trong packages được export từ những module mà module hiện tại **đọc được gián tiếp do đọc `M`**, thường liên quan `requires transitive`.

Điều kiện **public** và **exports** rất quan trọng: type package-private, package không export, hoặc package chỉ export có điều kiện cho module khác **không tự trở nên truy cập được**.

### 4.1. Trường hợp một module export rất nhiều packages

```java
import module java.base;

public final class TypesFromBase {
    List<String> users = List.of();
    Map<String, Integer> counts = Map.of();
    Path file = Path.of("data.txt");
    LocalDate today = LocalDate.of(2026, 11, 29);
}
```

Dù `List`, `Map`, `Path` và `LocalDate` thuộc những packages khác nhau, tất cả đều được `java.base` export. Module import đủ để compiler resolve các **type names** này khi không có xung đột.

### 4.2. Import không làm mọi thứ public

```java
import module java.base;

// Dòng bên dưới KHÔNG có nghĩa bạn được phép dùng
// một type nội bộ thuộc package không được export:
// jdk.internal.misc.Unsafe unsafe;
```

Không nên dùng `--add-exports` hoặc reflective `--add-opens` để lách JPMS chỉ vì một module import không cho truy cập tới internal packages. Các JDK internals có thể thay đổi/biến mất giữa releases.

### 4.3. Một source file có thể có nhiều module imports

```java
import module java.base;
import module java.sql;
```

Việc khai báo một module import **hai lần trong cùng file** là dư thừa về mặt hiệu quả nhập tên; không tạo thêm tính năng. Cân nhắc nhập ít module nhất để giảm khả năng simple-name collision.

## 5. Ví dụ chạy được trên JDK 25–27: `BaseImports25.java`

Tệp **`BaseImports25.java`** dưới đây dùng **chỉ một module import** và gọi API ở nhiều packages thuộc `java.base`:

```java
import module java.base;

public final class BaseImports25 {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Binh", "An");

        Map<Integer, Long> byLength = names.stream()
                .collect(Collectors.groupingBy(
                        String::length,
                        TreeMap::new,
                        Collectors.counting()));

        Path report = Path.of("reports", "summary.txt");
        LocalDate date = LocalDate.of(2026, 11, 29);
        Instant instant = Instant.parse("2026-11-29T03:00:00Z");

        System.out.println("By length: " + byLength);
        System.out.println("Report file: " + report.getFileName());
        System.out.println("Date: " + date);
        System.out.println("Instant: " + instant);
    }
}
```

Trong code trên, các type được module import làm hiện ra:

- `List`, `Map`, `TreeMap`: `java.util`.
- `Collectors`: `java.util.stream`.
- `Path`: `java.nio.file`.
- `LocalDate`, `Instant`: `java.time`.

**Không dùng một package import ngầm do IDE tự thêm**. Code chỉ có `import module java.base;` nên minh họa trực tiếp tính năng final.

### 5.1. Biên dịch và chạy

Dùng **JDK 25 trở lên**:

```bash
java --version
javac --version

javac --release 25 BaseImports25.java
java BaseImports25
```

Output kỳ vọng:

```text
By length: {2=1, 3=1, 4=1}
Report file: summary.txt
Date: 2026-11-29
Instant: 2026-11-29T03:00:00Z
```

`TreeMap` làm cho thứ tự keys trong output có tính dự đoán; `getFileName()` giúp tránh phụ thuộc dấu phân cách đường dẫn Windows/Linux. Chương trình **không ghi file** thực, chỉ tạo một đối tượng `Path`.

**Không cần `--enable-preview`** vì JDK 25 đã final module imports.

### 5.2. Tại sao không đặt `--release 23` hoặc `--release 24`?

`javac --release 25` yêu cầu compiler đủ mới (JDK 25+). Nếu đổi sang `--release 23` hoặc `--release 24` trên compiler JDK 25/27, **`import module` chưa được chuẩn hóa ở source level đó**; JDK mới **không hỗ trợ tái kích hoạt các preview feature cũ** bằng `--enable-preview --release 23`.

**Cảnh báo:** Dùng `-source 23 -target 23` trên compiler mới không phải cách hợp lệ để đưa syntax Java 25 vào artifact tuyên bố chạy JDK 23. Hãy lựa chọn minimum Java version thật sự phù hợp.

## 6. Lộ trình preview: Java 23 và Java 24 đã khác Java 25 như thế nào?

### 6.1. Java 23 — JEP 476, preview đầu tiên

JDK 23 giới thiệu dạng:

```java
import module java.base;
```

với mục tiêu **nhập hàng loạt exported packages** bằng một câu lệnh. Đây là **preview language feature**, không phải API final. Thời điểm đó, thử nghiệm thường yêu cầu:

```bash
# CHỈ là lệnh lịch sử trên đúng JDK 23; không khuyến nghị
# dùng cho project sản phẩm mới năm 2026.
javac --enable-preview --release 23 Example23.java
java --enable-preview Example23
```

Đoạn lệnh trên **không được chuyển nguyên sang JDK 25/27**: với `--enable-preview`, compiler chỉ hỗ trợ **preview features của chính release compiler đang chạy**. Nó không cung cấp kho lưu trữ source syntax preview của các JDK quá khứ.

### 6.2. Java 24 — JEP 494, preview thứ hai và các cải tiến quan trọng

JDK 24 điều chỉnh thiết kế:

1. **Type-import-on-demand declarations shadow module imports**, giúp người viết có thể dùng `import java.awt.*;` để ưu tiên các type của package đó trước các type do module import đưa vào.
2. **Module được phép khai báo `requires transitive java.base;`** (trước đó chưa được phép, bởi module đã ngầm cần `java.base`).
3. **`java.se` transitively requires `java.base`**, để `import module java.se;` thực sự có thể nhập toàn bộ Java SE API theo quy tắc mới.

Chính ba điểm này rất có giá trị để hiểu **semantics final** trên JDK 25+.

Tại JDK 24, tính năng vẫn là preview, và việc thử trong môi trường lịch sử cần flags tương ứng JDK 24. Nhưng khi áp dụng hiện nay, **không sử dụng JEP 494 preview như tiêu chuẩn cuối cùng**.

### 6.3. Java 25 — JEP 511, final

Theo [Java SE 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html), module import **trở thành permanent/final mà không có thay đổi đáng kể so với bản preview JDK 24**.

Điểm cần dùng:

```bash
# Cú pháp final, JDK 25+:
javac --release 25 BaseImports25.java
java BaseImports25
```

**Không bật preview.** Việc thêm `--enable-preview` ở JDK 25/27 có thể vô tình kích hoạt **các preview features khác** của phiên bản đó, làm build/tooling khó quản lý; module import **không cần**.

### 6.4. JDK 26 và 27

Ở JDK 26/27, module import tiếp tục là **cú pháp chính thức**. Một dự án có mục tiêu Java 25 có thể compile bằng compiler JDK 27 với `--release 25` và chạy artifact trên JDK 25+ (tùy dependencies). Nếu dùng language/API khác chỉ có từ JDK 27, phải nâng minimum target phù hợp.

**Kết luận lịch sử:** JEP 476 là mốc khởi đầu, JEP 494 làm sáng tỏ rules, JEP 511 là **hợp đồng ngôn ngữ ổn định** nên dùng để xây code mới.

## 7. Module import khác gì package import?

Ba cách sau đều có thể đưa `List` vào phạm vi:

```java
import java.util.List;
```

```java
import java.util.*;
```

```java
import module java.base;
```

Nhưng **độ rộng import và thứ tự giải quyết tên khác nhau**.

| Cú pháp | Phạm vi được nhập | Ưu tiên/nhược điểm |
| --- | --- | --- |
| `import java.util.List;` | **Một type** cụ thể. | Rõ nghĩa nhất, tránh nhiều ambiguities. |
| `import java.util.*;` | Public top-level types trong **một package**. | Ngắn gọn nhưng có thể gây xung đột với package khác. |
| `import module java.base;` | Public top-level types trong **nhiều exported packages** của module và các exports đọc gián tiếp phù hợp. | Rất gọn nhưng dễ tăng simple-name collisions. |
| `import static java.lang.Math.max;` | Một **static member**. | Không tương đương module import. |
| `import static java.lang.Math.*;` | Static members của type `Math`. | Module import **không thay thế**. |

### 7.1. Dùng module import không có nghĩa gọi static methods ngắn hơn

```java
import module java.base;

public class StaticDemo25 {
    public static void main(String[] args) {
        System.out.println(Math.max(5, 8));
        // max(5, 8); // không hợp lệ nếu không có static import.
    }
}
```

Module import cho phép dùng **type name `Math`**; không tự động đưa static method `max` vào scope. Muốn dùng `max` không có `Math.`, cần:

```java
import static java.lang.Math.max;
```

Đừng thêm `import static module java.base;` vì **không tồn tại cú pháp đó**.

### 7.2. Độ rõ ràng quan trọng hơn số dòng import

Với thư viện lớn nhiều module, explicit imports có lợi cho:

- Code review: dễ biết type đến từ package nào.
- IDE refactoring: tránh thêm symbol có cùng tên sau khi dependency thay đổi.
- API design: giúp source chỉ phụ thuộc các classes cụ thể.
- Security/architecture audit: thể hiện dependency surface rõ.

Với bài demo, unit tests, công cụ nhỏ hoặc code dùng nhiều APIs cùng một module, `import module` có thể cải thiện readability. **Không ép thay tất cả single-type imports trong dự án**.

## 8. Ambiguity: `List` và `Label` khi nhập nhiều modules

Khi nhập hai modules có nhiều public types, có thể có cùng simple name.

Ví dụ **cố ý thất bại khi compile**:

```java
import module java.base;
import module java.desktop;

public class Ambiguous25 {
    public static void main(String[] args) {
        List<String> data = List.of("A", "B");
        Label label = new Label("OK");
        System.out.println(data.size() + label.getText());
    }
}
```

Ở JDK 25+:

- `java.util.List` (interface) và `java.awt.List` (class) cùng tên `List`.
- `java.lang.classfile.Label` (interface, API chính thức JDK 24+) và `java.awt.Label` (class) cùng tên `Label`.

Do **module imports đều là on-demand**, tên kiểu `List` và `Label` trở nên **ambiguous**. Compiler báo lỗi **reference to ... is ambiguous**, chứ không tự chọn type dựa trên cách bạn định dùng.

### 8.1. Cách sửa bằng single-type imports

```java
import module java.base;
import module java.desktop;

import java.util.List;
import java.awt.Label;

public class Resolved25 {
    public static void main(String[] args) {
        List<String> data = List.of("A", "B");
        Label label = new Label("OK");
        System.out.println(data.size() + label.getText());
    }
}
```

Biên dịch/chạy:

```bash
javac --release 25 Resolved25.java
java Resolved25
```

Output:

```text
2OK
```

`import java.util.List;` và `import java.awt.Label;` là **single-type imports**, được ưu tiên so với ứng viên on-demand từ module imports. Ở ví dụ này, `new Label("OK")` chỉ tạo object AWT, không dựng giao diện nên có thể chạy trong nhiều môi trường không có màn hình; nếu runtime image thiếu `java.desktop` thì cần xử lý module availability riêng.

### 8.2. `import java.awt.*;` cũng có thể shadow module imports

Từ **JEP 494 (JDK 24 preview)** và là semantics final của **JEP 511 (JDK 25)**:

```java
import module java.base;
import module java.desktop;
import java.awt.*;
```

Một **type-import-on-demand** như `import java.awt.*;` có thể được ưu tiên hơn các `import module` đối với type name có trong `java.awt`. Tuy nhiên, cách này mang thêm nhiều tên kiểu từ package `java.awt`; nếu bạn cần chắc chắn dùng `java.util.List`, **single-type import `import java.util.List;` vẫn rõ ràng hơn**.

### 8.3. Khi không muốn ưu tiên import nào

Có thể dùng **fully qualified type name** tại chỗ:

```java
java.util.List<String> items = java.util.List.of("A");
java.awt.Label label = new java.awt.Label("OK");
```

Hữu ích nếu chỉ có một vài chỗ dùng và tác giả muốn giữ cả hai type khác package trong cùng một file.

**Không xử lý lỗi ambiguous imports bằng `--add-exports` hoặc `--enable-preview`.** Đây là vấn đề **name resolution của Java language**, không phải module encapsulation hay preview feature.

## 9. `import module java.sql;` và `requires transitive`

Module import không chỉ lấy các package export trực tiếp từ một module, mà còn tính tới **module readability do transitive dependencies**.

Theo Oracle JDK 25, `import module java.sql;` nhập các public types từ `java.sql` và những API export gián tiếp thuộc `java.logging` và `java.xml` nhờ `requires transitive` của `java.sql`.

### 9.1. Minh họa nguồn gốc type

```mermaid
flowchart LR
    A["import module java.sql;"] --> B["java.sql exported packages"]
    A --> C["requires transitive -> java.logging"]
    A --> D["requires transitive -> java.xml"]
    B --> E["Connection / DriverManager"]
    C --> F["Logger"]
    D --> G["Source / TransformerFactory"]
```

Ở mức khái niệm:

- `Connection` là type trong `java.sql`.
- `Logger` thuộc `java.util.logging` trong module `java.logging`.
- `Source` thuộc `javax.xml.transform` trong module `java.xml`.

Lưu ý **module export không đồng nghĩa package nested**. Các public types này vẫn nằm trong **packages của chính chúng**, nhưng import module có thể giúp viết simple names.

### 9.2. Named module demo chạy được trên JDK 25+

Thư mục thực hành dự kiến:

```text
src/
└── com.example.reports/
    ├── module-info.java
    └── com/
        └── example/
            └── reports/
                └── ReportMain.java
```

**`src/com.example.reports/module-info.java`**:

```java
module com.example.reports {
    requires java.sql;
}
```

**`src/com.example.reports/com/example/reports/ReportMain.java`**:

```java
package com.example.reports;

import module java.sql;

public final class ReportMain {
    public static void main(String[] args) {
        System.out.println(Connection.class.getName());
        System.out.println(Logger.class.getName());
        System.out.println(Source.class.getName());
    }
}
```

Compiler trên JDK 25+:

```bash
javac --release 25 \
  --module-source-path src \
  -d mods \
  -m com.example.reports

java --module-path mods \
  -m com.example.reports/com.example.reports.ReportMain
```

Output kỳ vọng:

```text
java.sql.Connection
java.util.logging.Logger
javax.xml.transform.Source
```

**Vì sao `module-info.java` vẫn cần `requires java.sql;`?** Module import điều khiển **tên type có thể viết ngắn**, còn `requires` mô tả **sự phụ thuộc module/readability** của module đã đặt tên. `import module java.sql;` **không tự chèn một `requires` vào descriptor** và không thay đổi runtime graph.

**Vì sao không thêm `requires java.logging;`/`java.xml;` trong ví dụ?** `java.sql` đã biểu đạt transitive readability phù hợp, theo JLS; với modules tự xây, phải kiểm tra dependency descriptors thực tế thay vì suy rằng mọi `requires` đều là transitive.

## 10. Phân biệt `import module` với JPMS `requires`, `exports`, `opens`

Những cú pháp có chữ `module` thường bị nhầm với nhau:

| Cú pháp | Nơi viết | Vai trò |
| --- | --- | --- |
| `import module java.sql;` | Trong **Java source file**, trước class/interface (hoặc trong modular compilation unit). | Cho phép **nhập type names on demand**. |
| `requires java.sql;` | Trong `module-info.java` | Module hiện tại **đọc module** `java.sql`. |
| `requires transitive java.sql;` | Trong `module-info.java` | Bộc lộ module dependency cho các modules đọc module hiện tại. |
| `exports com.example.api;` | Trong `module-info.java` của module cung cấp | Cho phép modules khác truy cập public types của package. |
| `exports com.example.internal to friend;` | Trong descriptor của module cung cấp | Export có điều kiện cho module `friend`. |
| `opens com.example.domain;` | Trong module descriptor | Điều chỉnh deep reflection access, **không tự export type names** cho mọi code. |
| `--add-modules M` | Compiler/launcher CLI | Thêm module `M` vào tập **root modules cần resolve** ở bối cảnh phù hợp. |
| `--add-reads`/`--add-exports` | CLI JPMS special flags | Điều chỉnh readability/exports bằng command line; **không nên là thay thế lâu dài cho descriptor đúng**. |

### 10.1. Import không thể phá encapsulation

Module `com.vendor.lib` có thể chứa package `com.vendor.internal` nhưng **không export** nó. Câu lệnh:

```java
import module com.vendor.lib;
```

**không** làm các non-exported internal classes xuất hiện trong phạm vi các type truy cập được. `exported packages` quyết định bề mặt public API, và đó là lý do module import có tính chất phù hợp với modular libraries.

### 10.2. Import không đồng nghĩa class loading

Một module import không làm JVM lập tức load mọi class trong module và không tự động sử dụng bộ nhớ tương ứng cho tất cả types. Import chỉ liên quan **compile-time name resolution**. Code cuối cùng tham chiếu các classes/methods nào còn tùy mã nguồn thực tế.

### 10.3. `import module` có thể dùng ở một file không thuộc named module

**Có.** JLS cho phép module imports trong **ordinary compilation units** thuộc unnamed module. Một chương trình Java nhỏ `public class App` không cần `module-info.java` chỉ để dùng:

```java
import module java.base;
```

Điều này giúp giảm boilerplate cho chương trình nhỏ, đồng thời vẫn giữ nguyên các giới hạn JPMS.

## 11. `import module java.se;` — vì sao đặc biệt và cần `--add-modules`?

`java.se` là **aggregator module**: bản thân nó không trực tiếp export các packages như `java.base`, nhưng nó có những `requires transitive` tới các modules Java SE. Từ **JDK 24/JEP 494**, `java.se` cũng **transitively requires `java.base`**. Vì vậy:

```java
import module java.se;
```

có thể nhập **toàn bộ public Java SE API surface** từ các modules export trực tiếp/gián tiếp phù hợp, bao gồm `java.base`.

### 11.1. Tại sao không khuyến nghị dùng khắp mọi project?

Một module import rộng có thể làm tăng xung đột tên, ví dụ:

- `java.awt.List` và `java.util.List`.
- `java.awt.Label` và `java.lang.classfile.Label`.
- Các kiểu `Element` ở những packages khác nhau.

Hơn nữa, modular project lớn thường nên khai báo dependencies cụ thể, tránh phụ thuộc quá rộng làm API coupling mơ hồ.

**Khi nào `java.se` phù hợp?** Demo/one-off tool khám phá nhiều APIs, hoặc chương trình đặc biệt có lý do cần nhiều Java SE modules. Phần lớn ứng dụng có thể chọn `java.base` và modules hẹp hơn.

### 11.2. Ví dụ `JavaSe25.java` (unnamed module)

```java
import module java.se;

// Xác định rõ List trong trường hợp import rất rộng.
import java.util.List;

public final class JavaSe25 {
    public static void main(String[] args) {
        List<String> messages = List.of("Hello", "Java 25");
        System.out.println(messages);
        System.out.println(Connection.class.getName());
    }
}
```

Với unnamed module, tài liệu Oracle nêu `java.se` **không thuộc tập default root modules**. Vì vậy cần đưa nó vào quá trình module resolution:

```bash
javac --release 25 --add-modules java.se JavaSe25.java
java --add-modules java.se JavaSe25
```

**Đừng bỏ `--add-modules java.se` rồi ngạc nhiên khi import báo module không được đọc/resolve** trong dự án unnamed module. Dấu `--add-modules` **không phải preview flag**; đây là **tùy chọn giải quyết module**.

### 11.3. Named module tương đương

Nếu ứng dụng là named module, descriptor có thể khai báo:

```java
module com.example.broad {
    requires java.se;
}
```

và source file:

```java
import module java.se;
```

Nhưng nên cân nhắc **sự phụ thuộc quá rộng vào toàn bộ Java SE API** và dùng `requires` cụ thể khi dự án lớn cần ranh giới kiến trúc rõ ràng.

## 12. Module imports và Compact Source Files từ JDK 25

Một điểm có liên quan nhưng **không đồng nhất** với JEP 511 là **JEP 512 — Compact Source Files and Instance Main Methods**, được final từ **JDK 25**.

Trong **compact source file**, compiler **ngầm import toàn bộ public top-level types từ các packages do `java.base` export**, tương đương có:

```java
import module java.base;
```

ở đầu file. Vì vậy demo JDK 25 có thể là:

**`HelloCompact25.java`**:

```java
void main() {
    List<String> names = List.of("Lan", "Minh");
    IO.println(names);
}
```

Chạy:

```bash
java HelloCompact25.java
```

Kỳ vọng:

```text
[Lan, Minh]
```

**Chú ý quan trọng:**

- Đây là **compact source file**, không phải ordinary class chứa explicit `public static void main`.
- `java.lang.IO` đã final trong JDK 25; không sao chép cách gọi `java.io.IO` từ preview cũ làm API hiện hành.
- Việc tự nhập `java.base` diễn ra trong **compact source files**, không có nghĩa ordinary source files cũng tự nhập mọi package của `java.base`.
- Trong ordinary compilation unit, mặc định vẫn tự import `java.lang.*`; muốn các packages khác, cần explicit package imports hoặc module import.
- Dù compact source file tiện cho học tập, ứng dụng nhiều packages/services vẫn nên tổ chức cấu trúc class/module có chủ đích.

**Không biến hướng dẫn này thành bài học về cú pháp `IO` preview của Java 23.** Trọng tâm là quan hệ: **module imports final** là cơ chế giúp compact files có cú pháp ngắn.

## 13. Khi nào nên dùng trong dự án, khi nào nên tránh?

### 13.1. Những trường hợp phù hợp

- Ví dụ dạy học dùng `List`, `Map`, `Path`, `LocalDate` và `Stream` từ `java.base`.
- CLI tools nhỏ dùng APIs ở nhiều packages của cùng một module.
- Unit tests/experiment code nơi số dòng imports nhiều hơn logic.
- Ứng dụng JDK 25+ có quy ước code rõ ràng và ít ambiguous types.
- Modules có API cohesive, được export hợp lý và có trách nhiệm tương thích.

### 13.2. Những trường hợp cần thận trọng

- Public library còn hỗ trợ **JDK 17/21/23/24**.
- Codebase lớn nhiều `java.desktop`/`java.base` imports gây xung đột kiểu `List`/`Label`.
- Nhóm đang kiểm soát imports cụ thể để phục vụ dependency auditing/code review.
- Build đa JDK hoặc nhiều IDE/plugins chưa cùng hỗ trợ grammar Java 25.
- JPMS module descriptors chưa đúng; module import không sửa được `requires` thiếu.
- Thư viện nội bộ/third-party modules có exports thay đổi qua version, làm tập imported names thay đổi.
- Dùng `java.se` không có nhu cầu rõ ràng, làm phạm vi imports quá rộng.

**Điểm quyết định:** giảm số dòng import là lợi ích về **readability**, không phải yêu cầu hiệu năng runtime. Không có bằng chứng chỉ từ một dòng `import module` rằng ứng dụng chạy nhanh hơn hoặc ít RAM hơn.

### 13.3. Quy tắc code style gợi ý

1. Ở code production, ưu tiên **explicit single-type imports** nếu tên có khả năng xung đột.
2. Dùng `import module java.base;` cho source có nhiều type từ `java.base` khi điều đó thực sự dễ đọc hơn.
3. Tránh import toàn bộ `java.se` trừ khi có lý do kiểm chứng được.
4. Không kết hợp `import module java.base;` với nhiều unused explicit imports không cần thiết; giữ code sạch.
5. Thiết lập IDE auto-import phù hợp grammar Java 25+, không để formatter phá/đổi câu lệnh.
6. Code review **diff imports** khi nâng library hoặc thêm modules.
7. Nếu codebase có baseline `--release 21`, không tự giới thiệu Java 25 syntax vào đó.
8. Trước khi đổi, ghi minimum supported JDK và kiểm chứng CI toolchain/runtime.

## 14. Maven và Gradle: khóa compiler JDK và `--release`

`import module` là **tính năng của Java compiler**, không phải một dependency có thể thêm bằng Maven Central hoặc Gradle. Build tool chỉ cần chạy **compiler JDK 25+** với **source level 25+**.

### 14.1. Maven

Ví dụ một phần `pom.xml` cho dự án có minimum runtime **JDK 25**:

```xml
<properties>
  <maven.compiler.release>25</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.16.0</version>
      <configuration>
        <release>25</release>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Cấu hình này giả định dự án đã có những phần POM khác thích hợp. Cần chạy Maven/JDK và plugin tương thích:

```bash
mvn -version
mvn clean verify
```

Nếu có Maven Wrapper, dùng `./mvnw` theo quy ước dự án. **Ghi chính xác JDK mà Maven đang dùng**, không chỉ giá trị `JAVA_HOME` trong shell khác. `--enable-preview` không cần thiết cho module imports final.

### 14.2. Gradle Kotlin DSL

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(25)
}
```

Chạy wrapper:

```bash
./gradlew --version
./gradlew clean test
```

Để dùng JDK 25 toolchain, **Gradle version phải hỗ trợ JDK phù hợp** và toolchain có thể được phát hiện/tải theo policy. Java 27 cũng có thể compile code target 25 bằng `--release 25`; cần kiểm tra wrapper compatibility với daemon/compiler JDK thực tế.

### 14.3. Dự án vẫn cần chạy trên JDK 21?

Không thể đặt `import module java.base;` trong source baseline rồi bảo compiler phát hành Java 21 artifact bằng `--release 21`. Cần chọn:

1. **Giữ explicit imports `import java.util.List;`** để hỗ trợ target 21.
2. **Nâng minimum JDK lên 25** rồi chuyển source sau khi đã migration/tests.
3. **Tách một source set/artifact riêng cho JDK 25+** nếu sản phẩm có nhiều target; chi phí test và packaging phải được biện minh.

**Không biến `-source 21 -target 21` thành workaround** để gọi tính năng ngôn ngữ JDK 25. `--release` mới là cách khai báo target đúng cho thư viện chạy trên runtime cũ.

## 15. Các lỗi compile hay gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| `module imports are a preview feature` | Đang dùng compiler JDK 23/24 hoặc target source preview. | Với code hiện hành, nâng compiler/target **JDK 25+**, không cố giữ preview cũ. |
| `module imports are not supported in -source 21` | Source target thấp hơn 25. | Dùng explicit imports hoặc nâng baseline JDK. |
| `invalid flag: --release 25` | `javac` đang là JDK quá cũ hoặc toolchain trỏ sai. | Kiểm tra `javac --version`, build tool wrapper và actual compiler JDK. |
| `reference to List is ambiguous` | Có cả `java.awt.List` và `java.util.List`. | `import java.util.List;` hoặc viết fully-qualified name. |
| `reference to Label is ambiguous` | Có `java.awt.Label` và `java.lang.classfile.Label`. | Import type đích rõ ràng hoặc tên đầy đủ. |
| `package ... is not visible` | Package không được export hoặc module không được đọc. | Sửa JPMS `requires`/`exports` đúng kiến trúc; không dựa vào module import để bypass. |
| `module not found: ...` | Module không tồn tại trong image hoặc module path. | Kiểm tra `java --list-modules`, `--module-path`, dependencies. |
| `module java.se does not read ...`/resolution error | `java.se` không được resolve làm root trong unnamed module. | Dùng `--add-modules java.se` khi đúng nhu cầu. |
| Không nhận diện `import module` trong IDE | IDE/language server đang dùng grammar/toolchain cũ. | Nâng IDE/plugin/JDK configuration tương thích Java 25. |
| Source compile JDK 27 nhưng không chạy JDK 21 | Bytecode/API target ≥25, không phải runtime 21. | Chạy đúng minimum runtime 25+ hoặc biên dịch source tương thích 21. |
| Đặt `import module java.util;` | Nhầm **package name** với **module name**. | `import module java.base;` hoặc `import java.util.*;`. |
| Dùng `--enable-preview` nhưng vẫn báo lỗi | Preview flag không giải quyết module resolution/ambiguity. | Sửa source imports và module declarations/paths. |

**Tránh parse chính xác toàn văn diagnostic messages** trong automated tests vì compiler errors có thể khác theo vendor/version. Test chính phải kiểm tra **exit code** và tình huống lỗi đã được hiểu đúng.

## 16. Bộ kiểm thử regression khi chuyển từ imports cũ

### 16.1. Test matrix

| Ca | JDK/source | Input | Kỳ vọng |
| --- | --- | --- | --- |
| M01 | JDK 25, `--release 25` | `BaseImports25.java` | Compile/run thành công, output deterministic. |
| M02 | JDK 27, `--release 25` | Cùng source | Thành công, không cần preview. |
| M03 | JDK 25+, `--release 21` | `import module java.base;` | **Compile failure** đúng vì syntax Java 25. |
| M04 | JDK 25+, `--release 25` | `Ambiguous25.java` | **Compile failure** do `List`/`Label`. |
| M05 | JDK 25+, `--release 25` | `Resolved25.java` | Thành công sau single-type imports. |
| M06 | JDK 25+, `--release 25` | Named module `com.example.reports` | `requires java.sql` và module import hoạt động. |
| M07 | JDK 25+, `--release 25` | `JavaSe25.java` với `--add-modules java.se` | Thành công, module graph được resolve. |
| M08 | JDK 25+ | `HelloCompact25.java` | Compact source final, `List` và `IO` dùng được. |
| M09 | JDK 25+ | Source có `import module java.util;` | **Compile failure** do sai module name. |
| M10 | JDK 25+ | Truy cập package non-exported | **Compile failure**, không vượt encapsulation. |
| M11 | JDK 25+ custom image | Import module không có trong runtime image | Lỗi resolution/availability; cần runtime image đúng. |
| M12 | JDK 25+ | IDE/Maven/Gradle clean checkout | Toolchain và source version phải nhất quán. |

### 16.2. Quan sát thế nào là pass?

- **Positive tests** compile và chạy trên đúng JDK/OS được hỗ trợ.
- **Negative tests** thất bại **có chủ đích**, không được “sửa” bằng preview flag hoặc `--add-exports`.
- **Error ambiguity** được giải quyết bằng lựa chọn type rõ ràng.
- **Runtime** có những modules thật sự cần theo application dependencies.
- **Source compatibility** với minimum JDK được kiểm bằng `javac --release <minimum>`.
- **JDK 25/27** cho kết quả nhất quán về mặt semantic dù tool/compiler diagnostics có thể khác.

### 16.3. Đừng chỉ test một ví dụ nhỏ

Với dự án chuyển imports hàng loạt, nên thêm:

1. Full clean build nhiều modules.
2. Unit tests của những classes đã đổi imports.
3. Static analysis/IDE inspections về ambiguous imports và unused imports.
4. JPMS tests cho module descriptors và service loading.
5. Integration tests với custom `jlink` runtime image nếu ứng dụng dùng.
6. Security audit để chắc không dựa vào `jdk.internal.*`.
7. Compatibility tests trên minimum runtime JDK.
8. CI gate chống `--enable-preview` được thêm không cần thiết.

## 17. Những hiểu nhầm về trạng thái preview/final

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Module import đã là final của Java 23.” | **Sai**: Java 23 **first preview, JEP 476**. |
| “Java 24 đã chính thức hóa module imports.” | **Sai**: Java 24 **second preview, JEP 494**. |
| “JDK 25 vẫn cần `--enable-preview` vì feature ra đời ở 23.” | **Sai**: **JEP 511 final từ 25**. |
| “Java 27 đổi lại module import thành incubator.” | Sai: tính năng **vẫn standard**. |
| “`import module java.base;` nhập toàn bộ Java SE.” | Không; Java SE rộng hơn `java.base`, dùng `java.se` nếu cần full Java SE và resolve phù hợp. |
| “`import module java.se;` lúc nào cũng được resolve trong unnamed module.” | Sai: thường cần `--add-modules java.se`. |
| “Module import thay thế `requires` trong `module-info.java`.” | Sai: chỉ giải quyết simple names, không tạo readability dependency. |
| “Nó cho phép dùng `jdk.internal.*`.” | Không: module exports và access checks vẫn áp dụng. |
| “Import module làm JVM tải toàn bộ classes vào RAM.” | Không: import ảnh hưởng **compile-time name resolution**. |
| “Module import tự nhập static methods.” | Không: cần static imports hoặc gọi qua type. |
| “`java.util` là module.” | Không: `java.util` là package của `java.base`. |
| “`import module java.base.*;` là hợp lệ.” | Sai cú pháp; tên module không có wildcard. |
| “Compiler tự chọn `java.util.List` nếu `java.awt.List` cũng có.” | Không: nếu on-demand cùng ưu tiên thì ambiguous. |
| “Chỉ có single-type imports mới shadow module import.” | Từ JDK24/JEP494, **package on-demand imports cũng có thể shadow** module imports. |
| “`import module java.sql;` không thể cho phép viết `Logger`.” | Có thể, vì `java.sql` requires transitive `java.logging`. |
| “Cứ `--release 21` là được cả syntax Java 25.” | Sai: `--release` ràng buộc source/API theo release. |
| “Không có `module-info.java` thì `import module` không thể dùng.” | Sai: ordinary source trong unnamed module cũng có thể dùng. |
| “Module import giảm runtime memory/CPU rõ rệt.” | Không có bảo đảm; lợi ích chính là **cú pháp/import boilerplate**. |
| “Đã final thì IDE/build tool nào cũng hiểu ngay.” | Không: vẫn phải chọn compiler/tooling hỗ trợ Java 25+. |

## 18. Bài tập thực hành

1. Mở JEP 476, 494 và 511; viết timeline 3 mốc và trạng thái release tương ứng.
2. Chạy `BaseImports25.java` bằng JDK 25+; liệt kê package của `List`, `Collectors`, `Path`, `LocalDate`.
3. Thử bỏ `import module java.base;` trong `BaseImports25.java`; xem những type nào không resolve.
4. Viết lại `BaseImports25.java` thành các single-type imports; so số dòng và khả năng đọc.
5. Thử compile source module import với `--release 21`; giải thích vì sao không thể dùng cú pháp mới trong JDK 21 library.
6. Tạo `Ambiguous25.java` theo ví dụ; quan sát lỗi `List`/`Label`.
7. Thêm `import java.util.List;` và `import java.awt.Label;`; chạy `Resolved25.java`.
8. Thử `import java.awt.*;` cùng hai module imports; giải thích quy tắc shadowing từ JEP 494.
9. Dùng fully qualified names thay cho explicit imports; ưu/nhược trong code review?
10. Viết `StaticDemo25.java` và cố gọi `max(5,8)` chỉ với module import; sửa bằng `import static`.
11. Tạo named module `com.example.reports`; dùng `requires java.sql;` và `import module java.sql;` để in tên `Connection`, `Logger`, `Source`.
12. Bỏ `requires java.sql;` ở descriptor; phân biệt lỗi readability với lỗi thiếu import.
13. Tạo `JavaSe25.java`; so compile khi có/không `--add-modules java.se`.
14. Giải thích vì sao `java.se` cần transitive `java.base` từ JDK 24 và ảnh hưởng với `import module java.se;`.
15. Chạy `HelloCompact25.java`; vì sao không cần viết `import module java.base;` trong compact source file?
16. Trong ordinary class, bỏ `import module java.base;` nhưng vẫn dùng `List`; vì sao `java.lang.*` không đủ?
17. Thiết kế Maven/Gradle build dùng toolchain 25 và target 25; xác minh runtime JDK 25+.
18. Nếu thư viện đang có minimum JDK 21, đề xuất cách vẫn giữ source tương thích mà không dùng module imports.
19. Viết ba ca negative test: wrong module name, non-exported package, ambiguous `List`; tại sao không nên sửa bằng `--enable-preview`?
20. Lập bảng code-review policy: import module ở bài demo, unit tests và production libraries nên dùng ra sao?
21. So `import module` với `requires transitive` trong module graph; nêu một trường hợp module import không thay đổi module dependencies.
22. Đối chiếu JLS `7.5.5` và JDK27 docs để xác định module imports vẫn final.

### Checklist trước khi dùng trong codebase thật

- [ ] Biết rõ **JEP 476/JDK23 first preview → JEP494/JDK24 second preview → JEP511/JDK25 FINAL**.
- [ ] Compiler/toolchain **JDK 25+** và target `--release 25` hoặc cao hơn.
- [ ] Không dùng `--enable-preview` chỉ vì module import.
- [ ] Source không thuộc baseline phải chạy trên JDK 17/21/23/24.
- [ ] Module name thật, không nhầm package name.
- [ ] Imported types đều public và thuộc exported packages accessible.
- [ ] `module-info.java` vẫn có `requires` phù hợp khi là named module.
- [ ] Không lách non-exported internals bằng `--add-exports` để cứu import.
- [ ] Có xử lý `List`/`Label` và các simple-name collisions.
- [ ] Không coi module import là static import.
- [ ] Chỉ dùng `java.se` nếu chấp nhận scope rộng và có `--add-modules`/`requires` phù hợp.
- [ ] Compact source files dùng JDK 25 final behavior, không lấy preview `java.io.IO` cũ.
- [ ] Test clean build Maven/Gradle và version của IDE/language server.
- [ ] CI chạy đúng JDK và kiểm tra output/runtime thực tế.
- [ ] Có negative compile tests và JPMS/module-path tests.
- [ ] Documentation/code style nói rõ khi nào explicit imports tốt hơn.
- [ ] Không tuyên bố lợi ích performance/memory vô căn cứ.
- [ ] Kiểm tra lại JDK 25–27 docs trước khi áp dụng mẫu từ blog thời Java 23.

## 19. Nguồn chính thức và kết luận

### 19.1. JEP và lịch sử chuẩn hóa

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): **JDK 23**, first preview.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): **JDK 24**, bổ sung quy tắc shadowing và transitive `java.base`.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, final.
- [Oracle — Java 23 Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): trạng thái preview đầu tiên.
- [Oracle — Java 24 Language Changes](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): second preview.
- [Oracle — Java 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): chính thức hóa.
- [Oracle — Java 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): đối chiếu đến release hiện hành.

### 19.2. Hướng dẫn ngôn ngữ và JPMS

- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `import module java.base`, ambiguous `List`/`Label`, `java.se` và compact source files.
- [Oracle JDK 27 — Module Import Declarations](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html): hướng dẫn phiên bản hiện hành.
- [Java SE 25 JLS — `7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5): các dạng import và quy tắc resolution.
- [Java SE 25 JLS — `7.5.5 Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): semantics, readability, transitive exports, ambiguous types.
- [Java SE 25 JLS — `7.7 Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `exports` và module descriptors.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): JDK 25 final, compact source có module import `java.base` ngầm.
- [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release` và compiler flags.
- [Oracle Java Toolchain Guide — `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): kiểm tra module dependencies khi cần migration.

### 19.3. Ghi nhớ

**Ghi nhớ:** Cú pháp **`import module M;` xuất hiện lần đầu dưới dạng preview ở Java 23 (JEP 476)**, được cải tiến ở Java 24 (JEP 494), và **FINAL từ Java 25 (JEP 511)**; nó vẫn là cú pháp chuẩn trên **JDK 26/27**. Khi dùng hiện nay, **không cần `--enable-preview`**, chỉ cần JDK/source level phù hợp. Một module import đưa các **public top-level types trong exported packages** của module và các module đọc gián tiếp phù hợp vào **phạm vi tên của source file**; nó **không thay `requires`, không bỏ encapsulation, không nhập static methods, không làm JVM tải mọi classes**. Với xung đột `List`/`Label`, ưu tiên **single-type imports** hoặc tên đầy đủ; với `java.se` trong unnamed module, chú ý `--add-modules java.se`. Chỉ áp dụng trên code có minimum **JDK 25+** và thực hiện CI/module-path tests; với thư viện còn hỗ trợ Java 21/23, giữ kiểu imports truyền thống thay vì bắt compiler cũ hiểu một cú pháp đã final ở bản sau.
