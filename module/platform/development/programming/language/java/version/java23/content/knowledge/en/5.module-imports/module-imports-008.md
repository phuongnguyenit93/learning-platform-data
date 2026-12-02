# Dùng trong mã thuộc unnamed module

## 1. Mục tiêu: tận dụng module imports mà không chuyển cả ứng dụng sang JPMS

**Module Import Declarations** cho phép viết `import module M;` để đưa các kiểu public từ các package được module `M` export vào phạm vi tên của một file Java. Điểm đáng chú ý: **file chứa lệnh này không bắt buộc phải thuộc named module**. Một chương trình chạy theo kiểu truyền thống trên **classpath** (thuộc **unnamed module**) vẫn có thể sử dụng cú pháp đó.

Đây là bài thuộc chương **Import module** của module **`JAVA_VERSION_JAVA23`**. Mục tiêu module là khảo sát các cải tiến giới thiệu quanh Java 23 còn có giá trị trên JDK hiện đại, nhất là cú pháp, Javadoc Markdown, thư viện và công cụ; vì vậy bài tập trung vào **cách dùng hiện hành**, đồng thời đánh dấu rõ các yêu cầu preview của JDK 23/24 đã không còn cần khi tính năng chính thức trên JDK mới.

Kết thúc bài, bạn có thể:

1. Phân biệt **unnamed module**, **unnamed package**, **ordinary class** và **compact source file**.
2. Viết `import module java.base;` và `import module java.sql;` trong code **không có `module-info.java`**.
3. Hiểu `import module` chỉ là **import-on-demand của tên kiểu**, không phải `requires`, không tự tải dependency và không bảo đảm module chưa resolve sẽ được kích hoạt.
4. Sử dụng `--add-modules java.se` khi root module không được chọn mặc định.
5. Giải quyết các xung đột tên như `java.util.List` và `java.awt.List`.
6. Thiết lập compile/run/test với **JDK 23 preview**, **JDK 24 second preview**, **JDK 25/27 final** mà không trộn output.

> **Trạng thái đến tháng 11/2026:** **Java 23 — JEP 476 (Preview); Java 24 — JEP 494 (Second Preview); Java 25 — JEP 511 (Final); Java 26/27 — vẫn final.** Java 23/24 là các bản non-LTS đã qua chu kỳ cập nhật thông thường: thích hợp tái hiện để học/migration, không nên chọn cho sản phẩm mới. Với code production hiện đại, dùng **JDK còn được hỗ trợ**, ví dụ Java 25 LTS. **Không cần `--enable-preview` trên JDK 25+ chỉ vì có module import declaration.**

## 2. Unnamed module thực chất là gì?

Java Platform Module System (JPMS) từ Java 9 cho phép chia code thành các **named modules** được khai báo bằng `module-info.java`. Nhưng code Java truyền thống vẫn hoạt động trên **classpath**.

**Unnamed module** là module không có tên do JVM gắn với một class loader. Những class được loader ấy nạp từ classpath và **không thuộc named module** nằm trong unnamed module của loader đó. Vì vậy:

- File `Hello.java` không có `module-info.java` vẫn có thể biên dịch và chạy như một ứng dụng bình thường.
- File `src/demo/app/Hello.java` có `package demo.app;` **vẫn có thể thuộc unnamed module** nếu được build/chạy trên classpath.
- **Unnamed module** không đồng nghĩa **unnamed package**. Một class có thể nằm trong package **có tên**, nhưng module của nó **không có tên**.
- Mỗi class loader có thể có unnamed module riêng. Khi nói “the unnamed module”, cần nhớ có thể tồn tại nhiều unnamed modules ở runtime.

### Hai chiều tổ chức độc lập

| Khái niệm | Có tên? | Nguồn quyết định | Ví dụ |
| --- | --- | --- | --- |
| **Unnamed package** | Không có tên package | File không có `package ...;` | `Hello.java` |
| **Named package trong unnamed module** | Package có tên, module không tên | Có `package demo.app;`, nhưng class thuộc classpath | `demo.app.Hello` |
| **Named module** | Module có tên | `module-info.java` và cách đóng gói/module path | `module com.acme.app { ... }` |
| **Compact source file** | Có implicit class theo đặc tả hiện đại | Cú pháp simple/compact source file JDK tương ứng | `void main() { ... }` trên JDK 25+ |

**Đừng nhầm:** “`import module java.base;`” **không** có nghĩa class đang chứa lệnh import trở thành một class trong module `java.base`. Nó chỉ cho phép **dùng tên ngắn** của những Java types được export phù hợp.

### Tự quan sát module tại runtime

```java
// Fragment trong một method Java chạy trên classpath.
Module current = YourClass.class.getModule();
System.out.println(current.isNamed()); // false
System.out.println(current.getName()); // null

Module platform = String.class.getModule();
System.out.println(platform.getName()); // java.base
```

`YourClass` là tên thay thế, không phải file có sẵn. Ở mục 5, chúng ta sẽ chạy ví dụ hoàn chỉnh dùng `YourClass.class.getModule()` tương đương để xác nhận class ứng dụng **vẫn nằm trong unnamed module**.

## 3. Cú pháp `import module M;`: nhập tên kiểu, không nhập “module vào project”

Cú pháp tổng quát:

```java
import module java.base;
```

Theo JLS `7.5.5` của Java 25, **single-module-import declaration** mang hiệu quả import-on-demand đối với **public top-level classes và interfaces** trong:

1. Các package **được module `M` export tới module đang chứa source**.
2. Các package được export bởi những module mà module hiện tại **read được do đọc `M`**, ví dụ các module `M` có **`requires transitive`**.

**Không phải import tất cả các class tùy tiện của JDK.** Quy tắc `public`, `exports` và module graph/readability vẫn áp dụng. Package **không export** không thể được truy cập chỉ bằng cách viết `import module`.

### So sánh ba loại import

```java
// Import một kiểu cụ thể:
import java.util.List;

// Import-on-demand tất cả public top-level types
// từ MỘT package:
import java.util.*;

// Import-on-demand public top-level types
// từ NHIỀU package được module export:
import module java.base;
```

**Đây là ba cách minh họa độc lập** trong một code block, không khuyên đặt cả ba trong cùng một file thật. `import module java.base;` tiện khi dùng `List`, `Map`, `Stream`, `Collectors`, `Function`... từ nhiều package `java.base` export.

### Không phải `import static`, cũng không tự tải dependency

- `import module java.base;` **không** import tự động **mọi static methods** trong module. Ví dụ muốn dùng `emptyList()` không có qualifier, vẫn cần `import static java.util.Collections.emptyList;`, hoặc gọi `Collections.emptyList()`.
- `import module com.acme.lib;` **không** tự tải một dependency từ Maven Central hay tạo JAR cho ứng dụng. Module `com.acme.lib` phải **có mặt và quan sát/resolve được** trong build/runtime.
- `import module java.sql;` **không** tạo database connection, không tự cài JDBC driver, và không thay cho cấu hình URL, credentials, connection pool.
- `import module` **không** cấp quyền truy cập package nội bộ chưa export. Tùy chọn `--add-exports` có mục đích khác và việc dựa vào internal APIs không nên là hướng phát triển mới.

### Vì sao import kiểu module vẫn dùng được trong unnamed module?

```text
                  Source trên classpath
                           |
                 (unnamed module)
                           |
                  import module M;
                           |
                  Compiler / module graph
                           |
          +----------------+----------------+
          |                                 |
       M exports                         requires
       package p1                        transitive N
          |                                 |
     public types                      N exports p2
          |                                 |
          +---------------+-----------------+
                          |
               Các type names có thể dùng
               trong compilation unit

       KHÔNG tạo module-info.java hay named module
```

Một unnamed module có khả năng **read** các named modules trong module graph, nhưng **một module phải được resolve/observable phù hợp** và package phải được export. Vì vậy **`import module M;` và `--add-modules M` giải quyết hai vấn đề khác nhau**: câu lệnh import hỗ trợ **tên kiểu trong source**; tùy chọn launcher/compiler hỗ trợ **đưa module vào graph** khi cần.

## 4. Ma trận tương thích: preview cũ và cách dùng final

| Phiên bản | Trạng thái `import module` | Compile | Run | Ghi chú |
| --- | --- | --- | --- | --- |
| **JDK 23** | **Preview — JEP 476** | `javac --enable-preview --release 23` | `java --enable-preview` | Dùng đúng compiler/runtime JDK 23 |
| **JDK 24** | **Second Preview — JEP 494** | `javac --enable-preview --release 24` | `java --enable-preview` | Dùng đúng compiler/runtime JDK 24 |
| **JDK 25** | **Final — JEP 511** | `javac --release 25` | `java` | Không cần preview cho module imports |
| **JDK 26/27** | **Final** | `javac --release 26/27` theo đích | `java` | Dùng JDK tương ứng và API ổn định |

**Quy tắc preview:** `--enable-preview` chỉ bật **preview của chính bản JDK compiler**. Dùng `javac 27 --release 23 --enable-preview` **không** tái hiện được ngữ nghĩa preview JDK 23. Nếu thật sự cần chạy ví dụ **Java 23 preview**, dùng **javac/java của JDK 23**. Khi nâng lên JDK 25/27, **biên dịch lại từ source** theo đặc tả final; đừng dùng artifact preview `.class` của JDK 23 làm chương trình production hiện đại.

### Kiểm tra toolchain thay vì nhìn IDE language level

```bash
java -version
javac -version
java -XshowSettings:properties -version

# Linux/macOS:
command -v java
command -v javac
```

**PowerShell:**

```powershell
java -version
javac -version
Get-Command java -All
Get-Command javac -All
```

IDE project language level, `JAVA_HOME`, Maven/Gradle daemon và executable trên `PATH` **có thể khác nhau**. Để thử nhiều JDK, sử dụng biến tự cấu hình `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, `JDK27_HOME` trỏ tới thư mục cài đặt thật; đây **không phải** biến mặc định do Java tạo.

**Bash, gọi compiler chính xác:**

```bash
"$JDK23_HOME/bin/javac" -version
"$JDK25_HOME/bin/java" -version
```

**PowerShell, gọi compiler chính xác:**

```powershell
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK25_HOME\bin\java.exe" -version
```

Không sử dụng JDK 23 archive không đáng tin trong môi trường production chỉ để chạy một cú pháp nay đã final trên Java 25.

## 5. Thực hành A: ordinary class thuộc unnamed module dùng `java.base`

Tạo **`ClasspathModuleImportDemo.java`** ở thư mục thực hành. Không cần `package` và **không tạo `module-info.java`**:

```java
import module java.base;

public class ClasspathModuleImportDemo {
    public static void main(String[] args) {
        // List, Map, TreeMap đến từ java.util;
        // Collectors đến từ java.util.stream.
        List<String> words = List.of("pear", "apple", "kiwi");

        Map<Integer, List<String>> byLength = words.stream()
                .collect(Collectors.groupingBy(
                        String::length,
                        TreeMap::new,
                        Collectors.toList()));

        Module appModule = ClasspathModuleImportDemo.class.getModule();
        System.out.println("unnamed=" + !appModule.isNamed());
        System.out.println("moduleName=" + appModule.getName());
        System.out.println("javaBase=" + String.class.getModule().getName());
        System.out.println("lengths=" + byLength);
    }
}
```

### Dùng compiler/runtime **JDK 23** để tái hiện preview

**Bash:**

```bash
mkdir -p out/23-basic

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-basic ClasspathModuleImportDemo.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-basic ClasspathModuleImportDemo
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force out/23-basic | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 -d out/23-basic ClasspathModuleImportDemo.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview -cp out/23-basic ClasspathModuleImportDemo
```

**Kết quả dự kiến:**

```text
unnamed=true
moduleName=null
javaBase=java.base
lengths={4=[pear, kiwi], 5=[apple]}
```

Các dòng trên là **kết quả logic mong đợi**, không phải một transcript đã chạy ở máy hiện tại. Vì `TreeMap::new` được sử dụng, key độ dài xuất hiện theo thứ tự tăng dần. Lớp `ClasspathModuleImportDemo` thuộc **unnamed module** dù compiler nhận `import module java.base;`; trái lại `String` thuộc named module `java.base`.

### Chạy cùng source bằng **JDK 25** đã final

```bash
mkdir -p out/25-basic
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-basic ClasspathModuleImportDemo.java
"$JDK25_HOME/bin/java" -cp out/25-basic ClasspathModuleImportDemo
```

**Không cần `--enable-preview` trên JDK 25.** Với JDK 27, dùng `--release 27` và `java`/`javac` của JDK 27, output **`out/27-basic`** tách biệt. Không dùng cùng một `out` cho bytecode phát sinh từ Java 23 preview và Java 25 final.

### Vì sao ví dụ này không cần `--add-modules java.base`?

`java.base` là **module nền tảng được resolve mặc định** trong mọi chương trình modular/unnamed. Điều cần thêm trong JDK 23/24 là **cờ cho cú pháp preview**, không phải resolve `java.base`. Bạn **không phải** chuyển dự án sang module path hoặc tạo `module-info.java` chỉ để dùng tiện ích ngôn ngữ này.

## 6. Thực hành B: có named package nhưng vẫn ở unnamed module

Tạo file **`src/demo/client/SqlModuleImportClasspath.java`**:

```java
package demo.client;

import module java.sql;

public final class SqlModuleImportClasspath {
    public static void main(String[] args) {
        // java.sql trực tiếp export java.sql.*;
        Connection.class.getName();

        // java.sql có requires transitive tới java.logging/java.xml;
        // các public types được export tương ứng có thể được import.
        Logger logger = Logger.getLogger("demo.client");
        String xmlNs = XMLConstants.XML_NS_URI;

        System.out.println("unnamed="
                + !SqlModuleImportClasspath.class.getModule().isNamed());
        System.out.println("sql=" + Connection.class.getModule().getName());
        System.out.println("logging=" + logger.getClass().getModule().getName());
        System.out.println("xml=" + XMLConstants.class.getModule().getName());
        System.out.println("xmlNs=" + xmlNs);
    }
}
```

**Giải thích vì sao các tên ngắn được dùng:**

- `Connection` đến từ package `java.sql` do module `java.sql` export.
- `Logger` đến từ package `java.util.logging` của module `java.logging`; `java.sql` có **`requires transitive java.logging`**.
- `XMLConstants` đến từ package `javax.xml` của `java.xml`; `java.sql` có **`requires transitive java.xml`**.
- `package demo.client;` đặt tên package của class, **không đổi module của class** nếu ứng dụng vẫn chạy theo classpath.

**Không cần thiết lập một JDBC connection thật** để chạy ví dụ. `Connection.class` chỉ tham chiếu interface, không yêu cầu JDBC driver, database URL, username, password hoặc network access.

### Biên dịch và chạy bằng JDK 23

```bash
mkdir -p out/23-sql

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-sql src/demo/client/SqlModuleImportClasspath.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-sql demo.client.SqlModuleImportClasspath
```

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out/23-sql | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 -d out/23-sql src/demo/client/SqlModuleImportClasspath.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview -cp out/23-sql demo.client.SqlModuleImportClasspath
```

**Kết quả dự kiến:**

```text
unnamed=true
sql=java.sql
logging=java.logging
xml=java.xml
xmlNs=http://www.w3.org/XML/1998/namespace
```

Đặc biệt, class `demo.client.SqlModuleImportClasspath` **vẫn có `getModule().getName() == null`**. Điều này chứng minh một **named package** không đồng nghĩa với một **named module**, và `import module java.sql` không thay đổi nơi class ứng dụng thuộc về.

### Vì sao module import có thể kéo theo API transitively?

`java.sql` có API công khai tương tác với các package của module khác, ví dụ logging và XML. Khi module declaration của `java.sql` yêu cầu module khác với `requires transitive`, code đọc `java.sql` có quyền đọc các module phụ thuộc **theo quy tắc JPMS**. Module import declaration tận dụng graph đó để đưa các type names phù hợp vào scope.

**Không suy diễn:** `import module M;` sẽ **không** import-on-demand *mọi package* từ các dependency mà `M` chỉ yêu cầu bằng `requires` thường. Import-on-demand tuân theo **readability/exports khi đọc `M`**; non-exported packages và các dependency không đọc được theo đường transitive vẫn bị giới hạn.

## 7. Khi nào `--add-modules` thực sự cần trong unnamed module?

Classpath application có tập **default root modules**. Trên Oracle/OpenJDK JDK, nhiều system modules có **unqualified exports** được chọn làm roots mặc định cho unnamed module, ví dụ `java.sql`. Nhưng **không phải tất cả module quan sát được đều tự nằm trong graph**.

**Trường hợp điển hình: `java.se`**. Module tổng hợp `java.se` **không tự export package**; nó chủ yếu có các `requires transitive` tới những Java SE modules khác. Vì `java.se` không thuộc tập root modules mặc định của unnamed module, khi muốn dùng:

```java
import module java.se;
```

với **classpath app**, thường cần yêu cầu resolve module tổng hợp:

```bash
--add-modules java.se
```

Lệnh này là một **tùy chọn cho `javac`/`java`**, không phải một dòng Java trong source.

### Ví dụ Java 25: `JavaSeClasspathDemo.java`

```java
import module java.se;
import java.util.List; // Chủ động chọn java.util.List, tránh java.awt.List.

public class JavaSeClasspathDemo {
    public static void main(String[] args) {
        List<String> labels = List.of("a", "b");
        LocalDate date = LocalDate.of(2026, 11, 29);

        System.out.println("unnamed="
                + !JavaSeClasspathDemo.class.getModule().isNamed());
        System.out.println("labels=" + labels);
        System.out.println("date=" + date);
        System.out.println("sql=" + Connection.class.getModule().getName());
    }
}
```

**Vì sao thêm `import java.util.List;`?** `java.se` mở rộng tới nhiều standard modules, bao gồm module `java.desktop` có `java.awt.List`; `java.base` có `java.util.List`. Một **single-type-import** giúp chọn cụ thể `java.util.List` thay vì gây xung đột.

**Trên JDK 25**, biên dịch/chạy:

```bash
mkdir -p out/25-java-se
"$JDK25_HOME/bin/javac" --release 25 \
    --add-modules java.se \
    -d out/25-java-se JavaSeClasspathDemo.java

"$JDK25_HOME/bin/java" --add-modules java.se \
    -cp out/25-java-se JavaSeClasspathDemo
```

**Kết quả kỳ vọng:**

```text
unnamed=true
labels=[a, b]
date=2026-11-29
sql=java.sql
```

Ở đây **`--add-modules java.se` vẫn cần mặc dù module import đã final từ Java 25**. Hai cờ có ý nghĩa độc lập:

- `--enable-preview`: bật **cú pháp preview của phiên bản compiler/runtime**; **không** cần cho module imports trên JDK 25.
- `--add-modules java.se`: bổ sung **root module**, cần nếu nó không được chọn mặc định và code muốn nhập các API transitively qua `java.se`.

### Lưu ý chuyển từ JDK 23 lên 25 về `java.se`

**Từ JDK 24**, module `java.se` có **`requires transitive java.base`** để `import module java.se;` bao gồm cả những public types của `java.base` theo cơ chế module import. **Trước JDK 24**, `java.se` không có cạnh transitive tới `java.base`; không copy nguyên một snippet phụ thuộc vào tập import của JDK 25 sang JDK 23 rồi cho rằng tên kiểu sẽ được resolve giống hệt. Trên JDK 23, hãy **thêm `import module java.base;` hoặc import cụ thể** cho những kiểu cần dùng từ `java.base`, rồi bật preview tương ứng.

**Không nên dùng `import module java.se;` cho mọi file production** chỉ để giảm một vài dòng import. Nó mở phạm vi tên rất rộng, dễ gây ambiguity, khó theo dõi dependency; thường nên chọn **module import có chủ đích** (như `java.sql`) hoặc explicit imports đối với codebase lớn.

## 8. Xử lý xung đột tên trong unnamed module

Module import là một dạng **on-demand import**. Khi hai module export hai kiểu có cùng **simple name**, Java compiler không biết bạn muốn kiểu nào nếu chỉ viết tên ngắn.

### Sai: nhập cả `java.base` và `java.desktop` rồi dùng `List`

```java
import module java.base;
import module java.desktop;

public class AmbiguousListDemo {
    List<?> data; // Compile error: java.util.List hay java.awt.List?
}
```

**Đây là ví dụ cố ý không biên dịch được.** Cả `java.util.List` (interface) và `java.awt.List` (class GUI) đều là public top-level types của các package được export. Lỗi ambiguity xảy ra ở **độ phân giải tên của compiler**, không phải lỗi ở JVM/module loader.

### Đúng: dùng single-type-import chọn loại cụ thể

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedListDemo {
    List<String> words = List.of("red", "green");

    public static void main(String[] args) {
        System.out.println(
                new ResolvedListDemo().words); // [red, green]
    }
}
```

`import java.util.List;` là **single-type-import** và được ưu tiên hơn các on-demand imports tương ứng. **Không cần xóa cả module import** nếu file thật sự dùng nhiều public types khác từ hai module, nhưng nếu chỉ dùng một vài kiểu, **explicit imports thường rõ ràng hơn**.

### Cách thứ hai: dùng tên đầy đủ tại điểm sử dụng

```java
import module java.base;
import module java.desktop;

public class QualifiedListDemo {
    java.util.List<String> words =
            java.util.List.of("red", "green");
}
```

Tên đủ package giải quyết được ambiguity mà không cần single-type import. **Không nên dùng `java.awt.List` trong ứng dụng headless để tránh một xung đột tên**: đó là GUI component không thay thế cho `java.util.List`.

### Một module cũng có thể mang hai kiểu cùng tên

Theo ví dụ trong **JLS Java 25**, chỉ riêng `import module java.desktop;` đã có thể tạo ambiguity với tên `Element`: package `javax.swing.text` có interface `Element`, còn `javax.swing.text.html.parser` có class `Element`. Vì vậy, **module import không bảo đảm hoàn toàn không có collision ngay cả khi import một module duy nhất**.

**Cách xử lý có hệ thống:**

1. Xem thông báo compiler và xác định các types có cùng simple name.
2. Ưu tiên `import foo.bar.Type;` cho kiểu được dùng chính.
3. Dùng tên đủ package khi thật sự cần cả hai kiểu trùng tên trong một file.
4. Tránh thêm `import module java.se;` đại trà vào các ứng dụng nhiều imports đã ổn định.
5. Giữ code reviews chú ý **tên kiểu trong scope**; khi JDK nâng cấp, những kiểu mới được export có thể làm lộ ra ambiguity.

## 9. Module import khác hoàn toàn với named-module dependency

**Cùng một source có `import module java.sql;`**, nhưng cách thiết lập dependency khác theo việc nó thuộc **unnamed module** hay **named module**.

### Unnamed module / classpath app

```text
src/demo/client/SqlModuleImportClasspath.java
     |
     +-- package demo.client;
     +-- import module java.sql;
     |
javac [preview flags ở JDK23/24] -d out ...
java  [preview flags ở JDK23/24] -cp out demo.client...
     |
     +-- class thuộc unnamed module
     +-- java.sql được resolve từ JDK
```

**Không có `module-info.java`**, code của bạn không khai báo `requires java.sql` ở mức module declaration. Đây là kiểu tổ chức được chủ đề bài học hướng đến.

### Named module / JPMS app

```java
// module-info.java, chỉ minh họa một ứng dụng có tên module:
module com.acme.report {
    requires java.sql;
}
```

Trong named module, `requires java.sql;` khai báo **module dependency**. Trong file source bên trong module, `import module java.sql;` chỉ **hỗ trợ dùng tên kiểu** và **không thay thế** điều kiện module readability. Lệnh biên dịch/chạy sẽ cần module path/module graph phù hợp. **Không** tạo thêm `module-info.java` chỉ để sử dụng module imports trong chương trình classpath.

### Với thư viện bên thứ ba

Giả sử team nhận được một JAR named-module hư cấu có module name **`com.acme.catalog`** từ nhà cung cấp. Cú pháp source có thể là:

```java
import module com.acme.catalog;
```

Điều này **không** tải artifact từ Maven. Trước hết build tool phải lấy JAR, đặt trên **module path** hoặc cấu hình toolchain phù hợp; với classpath app, nếu module **không nằm trong default roots**, có thể cần **`--add-modules com.acme.catalog`** ở compiler và runtime.

**Ví dụ lệnh minh họa, chỉ hoạt động khi có JAR hợp lệ ở `libs`:**

```bash
javac --module-path libs \
    --add-modules com.acme.catalog \
    -d out/25-client Client.java

java --module-path libs \
    --add-modules com.acme.catalog \
    -cp out/25-client Client
```

**Hai file `Client.java` và JAR `com.acme.catalog` không được cung cấp trong bài**; các lệnh chỉ trình bày cấu hình. JAR có thể là explicit named module hoặc automatic module với tên thực tế cần kiểm tra; không suy tên module từ Maven groupId. Để lấy artifact, dùng Maven/Gradle dependency management với phiên bản được quản lý; không dùng `import module` như một package manager.

**Nếu JAR chỉ nằm trên `-cp`**, các class của nó thuộc unnamed module chứ **không** tự biến thành module tên `com.acme.catalog`. Không thể dùng `import module com.acme.catalog;` để tìm tên một “module” không tồn tại; khi đó dùng package imports thông thường hoặc chuyển JAR sang module path theo chính sách migration.

### Kiểm tra module name và export thật

```bash
java --list-modules
java --describe-module java.sql
java --describe-module java.se

# Với JAR có thực:
jar --describe-module --file libs/catalog.jar
```

`jar --describe-module` có thể giúp xem explicit/automatic module descriptor; tên `libs/catalog.jar` chỉ là minh họa. Đừng đưa tài liệu/hướng dẫn sử dụng các package **không export** vào code production chỉ vì có thể “mở” chúng bằng các JVM flags nội bộ.

## 10. Dự án có `package ...;` nhưng vẫn thuộc unnamed module

Một hiểu nhầm phổ biến là chương trình bắt buộc **không có package** mới thuộc unnamed module. Điều đó không đúng.

```java
package com.example.report;

import module java.base;

public class Report {
    public static void main(String[] args) {
        List<String> titles = List.of("A", "B");
        System.out.println(titles);
        System.out.println(Report.class.getModule().isNamed());
    }
}
```

**Khi được đặt trên classpath** và không có `module-info.java`, chương trình trên in:

```text
[A, B]
false
```

Để chạy, phải dùng **fully qualified main class** `com.example.report.Report`, không dùng `java Report`:

```bash
# Giả sử file nằm tại src/com/example/report/Report.java
javac --release 25 -d out/25-packaged \
    src/com/example/report/Report.java
java -cp out/25-packaged com.example.report.Report
```

Lệnh này dùng **JDK 25 compiler/runtime** vì module import đã final. Nếu dùng **JDK 23**, thay bằng `--enable-preview --release 23` ở compile và `java --enable-preview` ở run, cùng đường output **khác**.

### Phân biệt với compact source file

Từ **Java 25**, JEP 512 đã final **Compact Source Files and Instance Main Methods**; kiểu file không khai báo class tường minh có thể tự import các public types từ `java.base`. Nhưng **đó là tính năng khác**:

```java
// Compact source file, JDK 25+ (minh họa):
void main() {
    System.out.println(List.of("A", "B"));
}
```

Một file `Report.java` có `public class Report` **không tự động có tất cả imports của `java.base` chỉ vì nó đang thuộc unnamed module**. Trong **ordinary compilation unit**, bạn vẫn cần `import module java.base;` hoặc các package/type imports cụ thể. **Unnamed module ≠ implicitly declared class ≠ unnamed package**.

## 11. Cấu hình Maven theo đúng trạng thái tính năng

Với dự án Maven **không có `module-info.java`**, bạn hoàn toàn có thể giữ cấu trúc Maven thông thường:

```text
maven-classpath-app/
├── pom.xml
└── src/
    ├── main/java/com/example/report/Report.java
    └── test/java/com/example/report/ReportTest.java
```

**Maven build trên classpath** không tự biến code thành named module chỉ vì một file dùng `import module`. Tuy nhiên, compiler plugin, Surefire và toolchain phải dùng **JDK phù hợp**.

### Profile học Java 23 preview

Đoạn cấu hình dưới đây là **phần đặt bên trong `pom.xml`**, không phải file POM hoàn chỉnh:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>23</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Điều kiện để cấu hình này có nghĩa:** Maven Compiler Plugin phải thực sự dùng **javac của JDK 23**, và JVM chạy tests phải hỗ trợ preview Java 23. `<release>23</release>` **không tự chọn compiler JDK 23**; quản lý Maven Toolchains hoặc khởi chạy Maven với JDK phù hợp rồi kiểm tra output.

**Nếu project đã dùng JaCoCo hoặc Java agents:** `argLine` của Surefire có thể đã chứa giá trị từ plugin khác. Phải **gộp** `--enable-preview` vào các tham số đó, không ghi đè và làm mất agent/coverage. Integration tests dùng Failsafe có thể cần cấu hình tương tự.

### Profile production trên JDK 25 trở lên

Vì module import đã **final từ JDK 25**, mục compiler có thể chuyển sang:

```xml
<configuration>
    <release>25</release>
    <!-- Không bật preview chỉ vì import module. -->
</configuration>
```

Với build JDK 27 ổn định, dùng `<release>27</release>` cùng compiler JDK 27 phù hợp. Cần **xóa cờ preview không còn cần thiết** ở compiler, Surefire, Failsafe và JVM launcher. **Không xóa `--enable-preview`** nếu code còn dùng **tính năng khác** thực sự preview trên release đó.

### Nếu bài dùng `java.se`

Thêm root module vào compiler và test JVM trong profile **cụ thể**:

```xml
<!-- Bên trong maven-compiler-plugin configuration -->
<compilerArgs>
    <arg>--add-modules</arg>
    <arg>java.se</arg>
</compilerArgs>

<!-- Bên trong maven-surefire-plugin configuration -->
<argLine>--add-modules java.se</argLine>
```

Đây là **đoạn cấu hình dành cho ví dụ `import module java.se;`**, không nên áp dụng cho mọi classpath app. Khi chạy JAR bên ngoài Maven, `java --add-modules java.se ...` vẫn cần nếu app phụ thuộc module đó và không được resolve mặc định. Với ví dụ chỉ dùng `java.base` hoặc `java.sql` trên JDK mặc định, thường không cần thêm `--add-modules java.se`.

## 12. Cấu hình Gradle Java Toolchains cho project classpath

Với Gradle **Groovy DSL**, chọn **toolchain JDK 23** và bật preview cho source trong `src/main/java`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(23)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

**Chọn Gradle wrapper tương thích với JDK 23** và bảo đảm toolchain có sẵn. JDK chạy Gradle daemon có thể khác JDK toolchain; không chỉ nhìn `JAVA_HOME`.

Với **Gradle/JDK 25** nếu source chỉ dùng module imports **final**:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
}
```

**Không cần `--enable-preview`** trong compiler/Test/JavaExec chỉ vì có `import module`. Nếu code dùng `java.se` trong unnamed module, thêm `--add-modules java.se` vào `options.compilerArgs` và `jvmArgs` tương ứng:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['--add-modules', 'java.se']
}
tasks.withType(Test).configureEach {
    jvmArgs '--add-modules', 'java.se'
}
tasks.withType(JavaExec).configureEach {
    jvmArgs '--add-modules', 'java.se'
}
```

**Tối ưu cấu hình:** tốt nhất tách các ví dụ Java 23 preview và Java 25 final thành **hai subprojects/profiles**. Đừng đặt preview flags toàn bộ Gradle multi-project chỉ vì một bài thực hành cần tái hiện Java 23. Các JDK/toolchains cũ có thể phải cài ở môi trường cô lập cho mục tiêu học/CI migration.

## 13. Ma trận kiểm thử và điều kiện PASS

| Job | Source | Compiler/runtime | Compiler flags | Runtime flags |
| --- | --- | --- | --- | --- |
| `java23-unnamed-base` | `ClasspathModuleImportDemo` | **JDK 23** | `--enable-preview --release 23` | `--enable-preview` |
| `java23-named-package` | `SqlModuleImportClasspath` | **JDK 23** | `--enable-preview --release 23` | `--enable-preview` |
| `java24-preview` | Cùng source phù hợp JDK 24 | **JDK 24** | `--enable-preview --release 24` | `--enable-preview` |
| `java25-final` | `ClasspathModuleImportDemo` | **JDK 25** | `--release 25` | Không preview |
| `java25-java-se` | `JavaSeClasspathDemo` | **JDK 25** | `--release 25 --add-modules java.se` | `--add-modules java.se` |
| `java27-final` | `ClasspathModuleImportDemo` | **JDK 27** | `--release 27` | Không preview |
| `java27-java-se` | `JavaSeClasspathDemo` | **JDK 27** | `--release 27 --add-modules java.se` | `--add-modules java.se` |

**Kiểm tra kỹ thuật nên thực hiện:**

1. In `java -version`, `javac -version`, JDK vendor/build và đường dẫn executable.
2. Tách `out/23-*`, `out/24-*`, `out/25-*`, `out/27-*`; **không trộn class files**.
3. Xác nhận `isNamed() == false` cho class ứng dụng chạy trên classpath, kể cả khi class có `package`.
4. Xác nhận `String.class.getModule().getName()` là `java.base`, `Connection` là `java.sql`.
5. Kiểm tra compile chỉ bật preview khi JDK đó còn preview.
6. Kiểm tra `java.se` có mặt/được resolve khi bài dùng `import module java.se;`.
7. Dùng **single-type import** hoặc qualified name giải quyết ambiguity.
8. Đối chiếu module descriptors và exports khi nâng JDK hoặc thêm JAR/module của bên thứ ba.
9. Chạy regression trên JDK **được sản phẩm hỗ trợ**, không coi JDK 23 non-LTS là môi trường production mặc định.

### Kiểm tra class-file target khi debug lỗi phiên bản

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-basic ClasspathModuleImportDemo
```

Java 23 dùng **class-file major version 67**; Java 24 là **68**, Java 25 là **69**, Java 27 là **71**. Preview-dependent classes có thể được đánh dấu **minor version 65535**, nhưng **không được suy từ duy nhất cờ `--enable-preview`** rằng mọi class file đều phải có minor 65535: hãy kiểm tra thực tế với `javap`.

Khi nâng JDK, **biên dịch lại** theo đặc tả final. `--release 23` của một compiler mới không khôi phục lại khả năng thử **preview Java 23** và có thể dẫn đến lỗi nếu kết hợp `--enable-preview` với một target cũ hơn compiler.

## 14. Những lỗi thường gặp khi dùng module imports trong unnamed module

| Triệu chứng hoặc hiểu nhầm | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| “Dùng `import module` thì phải tạo `module-info.java`.” | Nhầm **import declaration** với **module declaration** | Giữ classpath app nếu phù hợp; `import module` dùng được trong unnamed module |
| “Có `package demo.client` thì class thuộc named module.” | Nhầm **named package** với **named module** | Đọc `getModule().isNamed()`; classpath vẫn là unnamed module |
| `import module java.base;` không biên dịch trên JDK 22 | JDK 22 chưa có cú pháp module import declarations | Dùng JDK 23/24 preview hoặc JDK 25+ final |
| `preview features are disabled` trên JDK 23 | Chưa bật preview khi compile | `javac --enable-preview --release 23` |
| `import module` bị từ chối trên JDK 24 | JDK 24 vẫn second preview | `javac --enable-preview --release 24` |
| Bật `--enable-preview` trên JDK 25 vì `import module` | Cờ mang từ Java 23 nhưng tính năng đã final | Bỏ cờ nếu source không dùng preview khác |
| Compile bằng JDK 25 rồi run bằng JDK 23 | JVM cũ không hỗ trợ class-file major 69 | Build mục tiêu đúng JDK/classfile hoặc nâng runtime |
| `java.se` không được resolve trong classpath app | Không nằm trong tập default roots | Thêm `--add-modules java.se` tại compile và run |
| `import module com.acme.catalog;` báo module not found | Module không có trên module path hoặc chưa observable | Kiểm tra JAR/module name, `--module-path`, `--add-modules` |
| `package ... is not visible` | Package không export hoặc module graph không cho phép truy cập | Sử dụng public exported APIs; tránh tùy tiện `--add-exports` |
| `List` ambiguous sau khi import `java.base` và `java.desktop` | Có cả `java.util.List` và `java.awt.List` | `import java.util.List;` hoặc tên đủ package |
| `Element` ambiguous dù chỉ nhập `java.desktop` | Hai exported packages có class/interface `Element` | Chọn single-type import hoặc qualified name |
| `Logger` không tìm thấy dù import `java.sql` | JDK/module graph không như mong đợi hoặc build tool dùng JDK khác | Kiểm tra `java --describe-module java.sql`, compiler JDK và exports |
| Dùng `import module` rồi gọi static method không có qualifier | Module imports không đồng nghĩa static imports | Dùng `Type.method()` hoặc `import static ...` |
| `No suitable driver` / JDBC connect fail | `import module java.sql` không cài JDBC provider | Thêm JDBC driver dependency/connection settings hợp lệ |
| File `Report.java` chạy bằng `java Report` thất bại | Lớp có `package com.example.report` | Chạy `java -cp out com.example.report.Report` |
| Compact source file import được List mà class thường không | JDK 25 compact source files có implicit `java.base` module import | Phân biệt compact source với ordinary compilation unit |
| Maven `<release>23</release>` mà preview lỗi | Maven có thể dùng `javac` không phải JDK 23 | Cấu hình toolchain, kiểm tra compiler thực |
| Chạy `java --list-modules` thấy JAR/module nhưng import vẫn lỗi | **Có mặt** không đồng nghĩa **được resolve/đọc/export** | Xem roots, module path và readability |

**Không dùng lỗi compiler ở một JDK để suy trạng thái tính năng trên JDK khác.** Đầu tiên kiểm tra đúng `java -version` và `javac -version`, tiếp theo mới kiểm tra module graph và imports.

## 15. Bài tập tự kiểm tra

### Bài 1 — Phân biệt module với package

Class `demo.client.Report` nằm trong `src/demo/client/Report.java`, có `package demo.client;`, được build bằng `javac -d out` và chạy qua `java -cp out demo.client.Report`, không có `module-info.java`. Class thuộc named hay unnamed module?

**Đáp án:** **Unnamed module**. Class có **named package**, nhưng module do class loader cung cấp cho classpath code không có tên.

### Bài 2 — Cú pháp hoạt động từ Java nào?

`import module java.base;` trên Java 23 có chính thức chưa? Cần cờ nào?

**Đáp án:** Chưa; **JEP 476 là preview**, biên dịch bằng compiler **JDK 23** với `--enable-preview --release 23`, và chạy theo setup preview của cùng runtime.

### Bài 3 — Vì sao Java 25 không cần preview?

Cùng file `ClasspathModuleImportDemo.java` khi chuyển qua JDK 25 cần `--enable-preview` không?

**Đáp án:** **Không**, vì module imports **final từ JDK 25**. Nếu app có **tính năng preview khác**, điều kiện bật preview là do tính năng kia.

### Bài 4 — Module import có tự tạo dependency không?

Một file classpath chứa `import module java.se;`. Nếu `java.se` chưa nằm trong graph, nên sửa code thành named module ngay không?

**Đáp án:** **Không bắt buộc**. Có thể thêm `--add-modules java.se` ở compile và run cho classpath app; lựa chọn named module tùy kiến trúc dự án, không phải điều kiện cú pháp.

### Bài 5 — Java SQL và thư viện phụ thuộc

Vì sao `import module java.sql;` cho phép dùng `Logger` từ `java.logging`?

**Đáp án:** `java.sql` có **`requires transitive java.logging`**; compiler nhập on-demand các public top-level types trong package export được đọc transitively theo graph. Đó không phải vì `java.sql` chứa class `Logger`.

### Bài 6 — `List` không rõ thuộc package nào

`import module java.base; import module java.desktop;` rồi dùng `List` gây lỗi gì và sửa thế nào?

**Đáp án:** **Ambiguous simple name**, vì `java.util.List` và `java.awt.List` cùng vào scope. Dùng `import java.util.List;` hoặc `java.util.List` ở chỗ sử dụng.

### Bài 7 — `requires` và module import

Trong `module com.acme.app { requires java.sql; }`, `requires java.sql` có tác dụng gì mà `import module java.sql;` không có?

**Đáp án:** `requires` khai báo **readability/dependency** ở **named module**, còn `import module` chỉ tổ chức **type names** trong compilation unit. Không thay cờ graph bằng import declaration.

### Bài 8 — Java 25 compact source files

Vì sao chương trình `void main() { System.out.println(List.of(1, 2)); }` trên Java 25 có thể dùng `List` mà không viết `import module java.base;`?

**Đáp án:** Đây là **compact source file**, có implicit module import `java.base` theo JEP 512. Ordinary class trên classpath không có implicit imports rộng ấy.

### Bài 9 — Compiler mới và preview cũ

Có thể tái hiện preview JDK 23 bằng lệnh `javac 27 --enable-preview --release 23` không?

**Đáp án:** **Không**. Cờ preview chỉ áp dụng cho **release hiện tại của compiler**. Muốn thử lịch sử JEP 476, dùng **JDK 23**; muốn phát triển ứng dụng mới, biên dịch source với **JDK 25/27** theo đặc tả final.

### Bài 10 — Thư viện bên thứ ba

JAR có một public class trên classpath. Viết `import module some.jar;` để nhập các public types của nó có đúng không?

**Đáp án:** **Không**. `import module` dùng **tên module được nhận diện** và module phải observable/resolved trong graph; JAR classpath không tự thành named module. Dùng package import hoặc bố trí dependency thành named/automatic module với module name đúng và flags cần thiết.

### Checklist áp dụng trong ứng dụng thật

- [ ] Xác nhận code thực chạy trên **classpath/unnamed module**, không đánh đồng với unnamed package.
- [ ] Dùng `import module java.base;` hoặc `java.sql` chỉ khi scope on-demand giúp code rõ hơn.
- [ ] Kiểm tra `getModule().isNamed()` thay vì suy đoán từ `package`.
- [ ] JDK 23/24: bật `--enable-preview` **đúng compiler/release** nếu dùng module import.
- [ ] JDK 25+: không giữ preview flag **chỉ do module import đã final**.
- [ ] Kiểm tra module cần nhập đã **observable, resolved, readable** và export public packages.
- [ ] Chỉ thêm `--add-modules` khi cần root module chưa được chọn (đặc biệt `java.se`).
- [ ] Không nhầm `import module` với `requires` hoặc một công cụ tải Maven dependencies.
- [ ] Có biện pháp rõ ràng giải quyết `List`/`Element` và các xung đột type names.
- [ ] Giữ module imports **có chủ đích**, tránh `java.se` ở mọi file sản phẩm lớn.
- [ ] Tách output JDK 23 preview khỏi JDK 25/27 final và kiểm tra runtime target.
- [ ] Biên dịch, chạy test và vận hành trên **JDK còn được hỗ trợ** theo chính sách sản phẩm.

## 16. Tài liệu chính thức còn áp dụng

1. [Oracle Java 23 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): nguồn giới thiệu JEP 476, ví dụ `import module java.base`, transitive packages và giải quyết ambiguity.
2. [Oracle Java 24 — Module Import Declarations (Second Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): Java 24 vẫn preview, các thay đổi liên quan `java.se` và `java.base`.
3. [Oracle Java 25 — Module Import Declarations (Final)](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): cách dùng hiện đại, import Java SE modules và thứ tự ưu tiên type imports.
4. [Oracle Java 25 — JLS `7.5.5: Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): quy tắc chính thức, scope, export/readability, source thuộc unnamed module và ambiguity.
5. [OpenJDK — JEP 476 (Preview)](https://openjdk.org/jeps/476), [JEP 494 (Second Preview)](https://openjdk.org/jeps/494), [JEP 511 (Final)](https://openjdk.org/jeps/511): lịch sử và trạng thái tính năng Java 23–25.
6. [Oracle Java 25 — `java.lang.Module`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `isNamed`, `getName` và mô hình unnamed module theo class loader.
7. [Oracle Java 25 — `java.lang.module`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): default root modules, module graph và các quy tắc resolution cho code classpath.
8. [Oracle Java 25 — `javac` Manual](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--add-modules`, module path và classpath.
9. [Oracle Java 23 — Preview Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): `--enable-preview` ở compile/run và giới hạn theo release của compiler.
10. [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) và [Java 27 — Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): module imports đã final từ Java 25.
11. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): phân biệt implicit `java.base` imports trong compact source files với ordinary classes.
12. [Gradle — JVM Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) và [Apache Maven — Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): cấu hình JDK compiler/`--release` cho các ví dụ theo phiên bản.

**Kết luận:** Một file nằm trong **unnamed module** hoàn toàn có thể viết `import module M;` để truy cập tên ngắn của các API công khai mà module `M` export. Nhưng **import không tạo named module, không thay dependency/readability và không tự resolve module vắng mặt**. Trên JDK 23/24 phải tính tới preview; **JDK 25+ đã chính thức**, nên hãy dùng API/cú pháp ổn định và cấu hình module graph rõ ràng theo nhu cầu thực.
