# Phân biệt `import module`, import package và `import static`

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Import module.
>
> **Mục tiêu:** phân biệt import một kiểu, import kiểu theo package, import các kiểu được export từ module và import thành viên `static`; chọn cú pháp phù hợp với JDK đang dùng, kiểm soát xung đột tên, tính dễ đọc và ràng buộc JPMS.
>
> **Mốc áp dụng (29/11/2026):** `import module ...;` được giới thiệu ở **Java 23 dưới dạng preview** (JEP 476), tiếp tục preview ở **Java 24** (JEP 494), rồi trở thành **tính năng chuẩn từ Java 25** (JEP 511). Trên JDK 25/26/27 có thể dùng cú pháp chuẩn và **không cần `--enable-preview`** chỉ cho module imports. `import java.util.List;`, `import java.util.*;` và `import static ...;` là các cơ chế Java ổn định từ trước và tiếp tục hoạt động. Trong dự án hiện đại, hãy biên dịch theo **JDK/runtime tối thiểu cần hỗ trợ**, không mặc định sử dụng cú pháp preview của JDK 23.

## 1. Bốn kiểu `import` giải quyết bốn nhu cầu

Java tổ chức mã ở các mức khác nhau:

~~~text
Module: java.base
   ├── package java.util
   │      ├── type List
   │      └── type Map
   ├── package java.time
   │      └── type LocalDate
   └── package java.util.stream
          ├── type Stream
          └── type Collectors

Type: java.lang.Math
   ├── static method max(...)
   └── static field PI
~~~

Điều quan trọng là `package` chứa kiểu, `module` chứa các package, còn `static member` thuộc một class/interface. Chúng là các **tầng khác nhau**; cùng từ khóa `import` không làm chúng có tác dụng như nhau.

| Cú pháp | Đơn vị được đưa vào phạm vi tên ngắn | Ví dụ dùng được | Không làm gì |
| --- | --- | --- | --- |
| `import java.util.List;` | **Một type** được nêu rõ | `List.of(...)` | Không đưa `Map` hay `ArrayList` vào phạm vi |
| `import java.util.*;` | Các **type có thể truy cập** trong package `java.util` khi cần (*on demand*) | `List`, `Map`, `ArrayList` | Không đưa `Stream` từ `java.util.stream` |
| `import module java.base;` | Các **public top-level types** từ package được export bởi `java.base` và các export có thể truy cập qua `requires transitive` | `List`, `LocalDate`, `Stream` | Không nhập trực tiếp `max`, `PI`; không thay `requires` |
| `import static java.lang.Math.max;` | Một **tên static member** của type được chỉ rõ | `max(2, 5)` | Không nhập `List` hay mọi method khác của `Math` |
| `import static java.lang.Math.*;` | Các **static members có thể truy cập** của `Math` theo nhu cầu | `max(2, 5)`, `PI` | Không nhập package hoặc mọi class thuộc module |

Trong tiếng Việt, “import package” thường được dùng để chỉ `import java.util.*;`, nhưng **Java không có câu lệnh `import package java.util;`**. Ngữ pháp chuẩn dùng `import packageOrTypeName.*;` (type-import-on-demand), còn `import java.util.List;` là *single-type import*.

**Đặc điểm chung:** tất cả import này tạo thuận tiện ở **bước phân giải tên lúc biên dịch** trong compilation unit (file nguồn tương ứng). Chúng không sao chép source, không tự tải tất cả classes vào JVM, không tự tải dependency và không biến một API chưa accessible thành accessible.

Nguồn đặc tả: [JLS Java SE 27 `7.5 — Import Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5).

## 2. Import một type: `import java.util.List;`

Khi biết rõ lớp cần dùng, viết một tên đầy đủ sau `import`:

~~~java
import java.time.LocalDate;
import java.util.List;

public class SingleTypeExample {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(names + " | " + date);
    }
}
~~~

Giải thích:

- `import java.util.List;` cho phép viết `List` thay vì `java.util.List` trong **file này**.
- `import java.time.LocalDate;` cho phép viết `LocalDate`.
- `java.lang.String` và `java.lang.System` được import ngầm ở Java thông thường (cùng các public types khác của `java.lang`); không phải `java.util` hay toàn bộ `java.base` đều được import ngầm trong mọi file.
- Import không tự áp dụng cho các file Java khác trong cùng package; mỗi compilation unit khai báo các import của mình.

Nếu không import, luôn có thể dùng **fully qualified name** (khi module/package/type accessible), ví dụ:

~~~java
java.util.List<String> names = java.util.List.of("Lan", "Minh");
~~~

**Khi dùng:** source production, public API, lớp có nhiều kiểu trùng tên, hoặc khi cần thấy rõ dependency trong code review. Đây thường là lựa chọn dễ đọc nhất khi số kiểu sử dụng không nhiều.

## 3. Import package theo nhu cầu: `import java.util.*;`

Dấu `*` trong type-import-on-demand nói rằng các public, accessible types của **package được đặt tên** có thể được dùng bằng simple name khi compiler cần:

~~~java
import java.util.*;
import java.time.*;

public class PackageImportExample {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>();
        names.add("Lan");
        names.add("Minh");
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(names + " | " + date);
    }
}
~~~

`java.util.*` cho `List`, `ArrayList`, `Map`, `Set`... nếu accessible; `java.time.*` cho `LocalDate`. **Không có cơ chế import đệ quy subpackages.**

Sai lầm điển hình:

~~~java
import java.util.*; // Không đưa java.util.stream.Stream vào scope

class MissingStream {
    Stream<String> values; // Lỗi: không tìm thấy Stream nếu không import riêng
}
~~~

Sửa bằng một trong hai kiểu:

~~~java
import java.util.stream.Stream; // Một type cụ thể
// Hoặc: import java.util.stream.*; // Các type trong package con
~~~

Tên package có dấu chấm không làm `java.util.stream` trở thành thành viên **type** của `java.util`. `import java.util;` cũng **không hợp lệ** vì `java.util` là package, không phải một type.

**Phân biệt thêm:** `import java.util.Map.*;` (nếu áp dụng) là type-import-on-demand từ **một type** `Map`, nhằm import **member types** có thể truy cập của nó; nó không đồng nghĩa `import java.util.*;` và không nhập static methods chỉ bằng cú pháp này.

**Khi dùng:** file ví dụ, bài thực hành hoặc source dùng nhiều class trong cùng package. Trong mã được bảo trì lâu dài, single-type imports thường giúp tìm nguồn và giảm xung đột tên rõ hơn.

## 4. Module import: `import module java.base;`

### 4.1. Quy tắc chuẩn từ Java 25

Cú pháp:

~~~java
import module java.base;
~~~

Theo [JLS Java SE 27 `7.5.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5.5), một *single-module-import declaration* nhập **on demand** các **public top-level classes/interfaces** trong:

1. Các package mà module được nêu **export tới module hiện tại**.
2. Các package được export bởi các module khác mà module hiện tại **đọc được do quan hệ đọc module nêu trong import** (thường qua `requires transitive`, có thể nhiều cấp).

Nó không tự tạo quyền đọc module; module cần **readable** đối với compilation unit và package vẫn phải **export** đúng phạm vi. Một package không export (hoặc export riêng tới module khác) không trở nên accessible chỉ vì có câu lệnh `import module`.

Với `java.base`, nhiều package chuẩn như `java.util`, `java.time`, `java.nio.file`, `java.util.stream` đều được export. Vì vậy một module import có thể thay thế **nhiều** câu lệnh import package ở đầu file.

~~~java
import module java.base;

public class ModuleExample {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh"); // java.util.List
        LocalDate date = LocalDate.of(2026, 11, 29); // java.time.LocalDate
        Path file = Path.of("notes.txt");            // java.nio.file.Path
        Stream<String> stream = names.stream();      // java.util.stream.Stream

        System.out.println(stream.count() + " | " + date + " | " + file);
    }
}
~~~

Ví dụ dùng các public types từ **nhiều package của cùng `java.base`** mà không phải liệt kê `java.util.*`, `java.time.*`, `java.nio.file.*`, `java.util.stream.*` riêng lẻ.

Các giới hạn cần hiểu:

- Không có `import module *;`; phải nêu **tên module**.
- Không import cả mọi module có mặt trong JDK; `java.base` và `java.desktop` là các module khác nhau.
- Không import `static` members như `Math.max` để gọi trần `max(...)`; muốn gọi như vậy vẫn dùng `import static`.
- Không làm cho code tự động chạy trên JDK **trước Java 25** khi biên dịch `--release 25`; bytecode và runtime phải tương thích.
- Không cấp quyền truy cập vào package nội bộ không export hoặc members `private`/package-private`.
- Không áp dụng import sang một file nguồn Java khác: mỗi compilation unit có phạm vi import riêng.

### 4.2. Import module và import package không có cùng biên giới

Với nhu cầu dùng `List`, `LocalDate`, `Stream`:

~~~java
// Cách A: single-type imports — rõ type nào được dùng
import java.util.List;
import java.time.LocalDate;
import java.util.stream.Stream;

// Cách B: package imports — vẫn phải liệt kê từng package
import java.util.*;
import java.time.*;
import java.util.stream.*;

// Cách C: module import — gói các exported packages
import module java.base;
~~~

Ba cách có thể khiến các tên đơn giản nói trên dùng được, nhưng **phạm vi tên có thể trùng** của C là rộng nhất. Thêm một module import lớn có thể làm tên class bị mơ hồ, kể cả khi source vẫn ngắn hơn.

### 4.3. Ví dụ `java.sql` và `requires transitive`

JLS còn nói về các package được import thông qua **readability từ dependencies khai báo `requires transitive`** của module đang import.

Chẳng hạn, `java.sql` có những phụ thuộc transitive tới các module chứa API liên quan (như `java.logging` và `java.xml`). Trong một compilation unit được phép đọc `java.sql`:

~~~java
import module java.sql;

class SqlRelatedTypes {
    Connection connection;   // java.sql.Connection
    Logger logger;           // java.util.logging.Logger
    Document document;       // org.w3c.dom.Document
}
~~~

Phần ví dụ diễn tả **kiểu compile-time** (không chạy DB). Module import `java.sql` có thể đem vào các exported package từ transitive dependencies; không phải chỉ import `java.sql.*`.

Trong **named module** của ứng dụng, chỉ có `import module java.sql;` sẽ **không** thay việc khai báo dependency trong `module-info.java`. Ví dụ:

~~~java
module com.example.dbclient {
    requires java.sql;
}
~~~

và một file source thuộc module đó có `import module java.sql;`. `requires java.sql` xác lập dependency/readability, còn `import module java.sql` chỉ giúp dùng các type bằng simple name. Với Java modules bên thứ ba, những module transitively read cũng phải export packages tới đúng đối tượng.

### 4.4. `java.se` có ích nhưng có điều kiện

Module `java.se` gom các phụ thuộc transitive tới nhiều module chuẩn và bản thân không export package. Cú pháp:

~~~java
import module java.se;
~~~

có thể đưa nhiều public types của Java SE vào scope thông qua những module `java.se` đọc được. Nhưng ở classpath/unnamed module, `java.se` **không luôn là root module được resolve mặc định**; [hướng dẫn Oracle Java 25](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) dùng `--add-modules java.se` cho trường hợp này.

Nếu định dùng `import module java.se;` trong ví dụ hoặc project, kiểm tra **module graph** và arguments `javac`/`java`; không khuyên thay mọi imports của dự án bằng một dòng quá rộng khi không cần.

## 5. `import static` nhắm tới thành viên của type

`import static` khác cả import type lẫn module import. Nó đưa các **static fields**, **static methods**, và **static member types** có thể truy cập của một class/interface vào phạm vi tên ngắn.

### 5.1. Chọn từng member

~~~java
import java.util.List;
import static java.lang.Math.max;
import static java.lang.System.out;
import static java.util.List.of;

public class StaticImportExample {
    public static void main(String[] args) {
        List<String> names = of("Lan", "Minh");
        out.println(names);
        out.println(max(2, 5));
    }
}
~~~

Trong ví dụ:

- `import java.util.List` đem **type `List`** vào scope.
- `import static java.util.List.of` đem **static method `of(...)`** vào scope.
- `import static java.lang.System.out` đem **static field `out`** vào scope.
- `import static java.lang.Math.max` đem **static method `max(...)`** vào scope.

Không thể dùng `import static java.util.*;` để import static members của tất cả classes trong package. Sau `import static` phải là **tên type cụ thể** cùng tên member hoặc `.*`.

### 5.2. Chọn tất cả static members có thể truy cập của một type

~~~java
import static java.lang.Math.*;

public class MathExample {
    public static void main(String[] args) {
        double radius = 2.0;
        System.out.println(PI * radius * radius);
        System.out.println(max(3, 8));
    }
}
~~~

`import static java.lang.Math.*;` **không** import instance methods của các class khác và không nhập cả package `java.lang`; nó chỉ lấy static members có thể truy cập từ `Math`.

**Lựa chọn trong code production:** import static có chọn lọc (ví dụ `assertEquals` trong tests, `Collectors.joining` trong stream processing hoặc `Math.max`) giúp code gọn. Nếu import nhiều static methods trùng tên từ nhiều type, hãy dùng qualifier rõ ràng để giảm nhầm lẫn.

### 5.3. Kết hợp module import và static import

Vì chúng giải quyết hai việc khác nhau, **có thể kết hợp an toàn khi không có xung đột tên**:

~~~java
import module java.base;
import static java.lang.Math.max;
import static java.util.stream.Collectors.joining;

public class CombinedImports {
    public static void main(String[] args) {
        List<String> names = List.of("Lan", "Minh");
        String value = names.stream().collect(joining(", "));
        LocalDate date = LocalDate.of(2026, 11, 29);
        System.out.println(value + " | " + date + " | " + max(3, 8));
    }
}
~~~

Kết quả:

~~~text
Lan, Minh | 2026-11-29 | 8
~~~

`List` và `LocalDate` đến từ **module import**; `max` và `joining` đến từ **static imports**. Nếu bỏ hai static imports, phải viết `Math.max(3, 8)` và `Collectors.joining(", ")`. Dù `import module java.base;` có thể đưa type `Math` và `Collectors` vào scope, nó **không** đưa method của hai type vào scope trực tiếp.

## 6. Trùng tên khi import nhiều module/package

### 6.1. Trường hợp `List`

`java.util.List` là interface và `java.awt.List` là class. Cả hai đều public, nhưng nằm ở các package/module khác nhau:

~~~java
import module java.base;
import module java.desktop;

public class AmbiguousList {
    List values; // Lỗi compile: List có nhiều nghĩa
}
~~~

`java.base` export `java.util` và `java.desktop` export `java.awt`, nên hai type đều có simple name `List`. Đây là lỗi **biên dịch**, không phải lỗi chỉ phát hiện khi chạy. Import tất cả module có thể rút ngắn file nhưng tăng nguy cơ đụng tên.

**Cách 1 — chỉ định một type cần ưu tiên:**

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class ExplicitList {
    List<String> values = List.of("Lan", "Minh");
}
~~~

**Cách 2 — dùng tên đầy đủ tại vị trí dùng:**

~~~java
import module java.base;
import module java.desktop;

public class QualifiedList {
    java.util.List<String> names = java.util.List.of("Lan", "Minh");
    java.awt.List widgets; // Chỉ khai báo kiểu, không cần tạo UI
}
~~~

JLS quy định một **single-type-import** có thể phân giải xung đột với module imports. Một **type-import-on-demand** cụ thể cũng có thể che type đến từ module import theo luật shadowing, nhưng dùng single-type import thường rõ mục đích hơn.

### 6.2. Không cần nhiều module vẫn có thể mơ hồ

Ví dụ từ JLS `7.5.5: chỉ với `import module java.desktop;`, tên `Element` có thể chỉ `javax.swing.text.Element` hoặc `javax.swing.text.html.parser.Element`. Do đó **ngay một module** cũng có khả năng export nhiều package chứa cùng simple type name.

Biện pháp: import type cụ thể, dùng fully qualified name, hoặc thu hẹp phạm vi bằng import package khi thích hợp. **Java không có cú pháp alias `import X as Y`** như một số ngôn ngữ khác.

### 6.3. Thứ tự import không phải cơ chế ưu tiên

Đảo thứ tự hai dòng `import module java.desktop` và `import module java.base` không khiến type nào “thắng”. Quy tắc phân giải tên dựa vào loại import, scope và shadowing theo JLS, **không** dựa vào thứ tự xuất hiện.

Nếu conflict là các static methods như `max(...)` từ nhiều type, phải kiểm tra overload resolution và có thể gọi tên đầy đủ (`Math.max(...)`) để thể hiện ý định; đừng áp dụng máy móc quy tắc shadowing của type vào mọi static method.

## 7. `import module` không thay `requires` hoặc `exports`

Trong Java Platform Module System (JPMS), ba câu lệnh này có tác dụng độc lập:

| Cấu trúc | Nằm ở đâu | Ý nghĩa |
| --- | --- | --- |
| `requires foo.bar;` | `module-info.java` | Module của ứng dụng phụ thuộc/đọc module `foo.bar` |
| `exports com.example.api;` | `module-info.java` | Cho phép module khác truy cập các public API của package đó |
| `import module foo.bar;` | File Java có import declaration | Đưa accessible types từ exported packages của module đó vào **phạm vi tên ngắn của file** |

Ví dụ một thư viện:

~~~java
module com.example.library {
    exports com.example.library.api;
    // Package com.example.library.internal không được export.
}
~~~

Ứng dụng dùng thư viện:

~~~java
module com.example.app {
    requires com.example.library;
}
~~~

Trong một source của `com.example.app`:

~~~java
package com.example.app;

import module com.example.library;

class App {
    // Dùng được public top-level types trong
    // com.example.library.api nếu tên không mơ hồ.
    // Không thể dùng internal types chỉ nhờ import module.
}
~~~

Trong code trên, `import module` **không** cấp quyền đến `com.example.library.internal`, không thay `requires`, và không tự thay đổi `exports` của thư viện. `opens` là cơ chế khác, chủ yếu phục vụ reflective access lúc runtime; nó không đồng nghĩa package được export để compiler dùng các public types.

Với ứng dụng classpath không có `module-info.java`, các file thuộc **unnamed module**; vẫn có thể dùng `import module` từ JDK 25 khi module đích đã được giải quyết (resolved/readable). Có thể cần `--add-modules` cho module không được giải quyết theo mặc định. Với named modules, lựa chọn chính nên là `requires` rõ ràng trong descriptor.

## 8. Tính năng này đã thay đổi trạng thái qua các phiên bản

| JDK | `import module ...;` | Cách biên dịch và vận hành |
| --- | --- | --- |
| **21 LTS** | **Chưa hỗ trợ** cú pháp | Dùng imports thông thường (`import type/package/static`) |
| **23** | **Preview lần đầu**, [JEP 476](https://openjdk.org/jeps/476) | Chỉ khi tái hiện lịch sử: dùng đúng `javac/java` JDK 23 với `--enable-preview` và source/release 23 |
| **24** | **Second Preview**, [JEP 494](https://openjdk.org/jeps/494) | Đúng JDK 24, cờ preview riêng của release 24 |
| **25 LTS** | **Chuẩn**, [JEP 511](https://openjdk.org/jeps/511) | Biên dịch `--release 25` trên compiler hỗ trợ, không cần preview flag |
| **26/27** | Tiếp tục là **cú pháp chuẩn** | Dùng theo `JLS` của phiên bản JDK đích, kiểm thử compiler/runtime thực tế |

**Không bê nguyên cờ preview Java 23 vào JDK 25/27.** Java 25 chuẩn hóa cú pháp; nếu source dùng module imports và muốn biên dịch cho Java 21 bằng `--release 21`, compiler phải từ chối. `--release N` kiểm soát cú pháp, API và classfile target — nó không “hạ cấp” một cú pháp chỉ ra đời ở Java 25 thành cú pháp Java 21.

Đối với **class file phụ thuộc preview Java 23** (thường mang `major 67, minor 65535`), JVM Java 25/27 không thể nạp trực tiếp kể cả bật preview của JVM mới. Cần cập nhật source theo cú pháp **đã chuẩn hóa** và biên dịch lại. Đây là quy tắc tương thích bytecode, tách biệt với việc bản thân imports không hoạt động ở runtime như một lệnh nạp class.

### Một lưu ý về compact source files (Java 25+)

Trong **compact source files/implicitly declared classes** đã chuẩn hóa ở Java 25, JLS quy định các public top-level types từ những package export bởi `java.base` được import ngầm như có `import module java.base;`. Điều này giúp viết ví dụ nhỏ. **Không áp dụng sự import ngầm rộng đó cho mọi ordinary class source**; các class thông thường vẫn luôn có import ngầm `java.lang.*` chứ không tự có `List` từ `java.util`.

## 9. Thực hành trên JDK 25 trở lên

Từ một thư mục thực hành mới, tạo `CombinedImports.java` theo mục 5.3. Kiểm tra compiler:

~~~bash
java --version
javac --version
javac --help
~~~

Biên dịch bằng JDK 25 hoặc mới hơn và target Java 25:

~~~bash
javac --release 25 CombinedImports.java
java CombinedImports
~~~

Nếu trên Windows PowerShell, hai lệnh cũng tương tự:

~~~powershell
javac --release 25 CombinedImports.java
java CombinedImports
~~~

Kết quả kỳ vọng:

~~~text
Lan, Minh | 2026-11-29 | 8
~~~

Kiểm tra bytecode nếu cần:

~~~bash
javap -verbose CombinedImports
~~~

Class thông thường biên dịch `--release 25` có `major version: 69`, `minor version: 0`. JVM **25+** có thể đọc định dạng đó; JVM 21 hay 23 không đọc được major 69. Việc class file được chấp nhận vẫn chưa chứng minh mọi dependency/API phù hợp — phải chạy tests trên runtime đích.

Chạy đối chứng:

1. Thay `import module java.base;` bằng ba single-type imports `java.util.List`, `java.time.LocalDate`, cùng các imports cần thiết cho từng type dùng.
2. Giữ `import static` và chạy lại; so sánh output.
3. Bỏ `import static java.lang.Math.max;` để quan sát lỗi `cannot find symbol` với `max`, rồi đổi `max(3,8)` thành `Math.max(3,8)`.
4. Thêm `import module java.desktop;` và đổi sang dùng `List` không có single-type import, quan sát ambiguity; sau đó khôi phục `import java.util.List;`.
5. Thử `javac --release 21 CombinedImports.java` trên JDK 25/27 và giải thích lỗi source level, thay vì thêm preview flag để lách.

Nếu dự án dùng Maven/Gradle, thiết lập **JDK toolchain 25+** và target Java 25 cho source có module import chuẩn; xác minh cả JVM chạy build và JVM chạy tests. Trên Maven, `maven.compiler.release=25` chỉ đặt target compiler (và cần compiler JDK đủ mới). Trên Gradle, cấu hình `JavaLanguageVersion.of(25)` cùng `options.release.set(25)`, sử dụng Gradle Wrapper tương thích JDK đã chọn. Không tự giả định `JAVA_HOME` của terminal cũng là JVM test.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hành động phù hợp |
| --- | --- | --- |
| `import module java.base;` không được hiểu | JDK trước 23 hoặc dùng JDK 23/24 nhưng không bật preview | Với dự án mới dùng JDK 25+ và release 25+; với bài cũ dùng đúng JDK preview của release đó |
| `--enable-preview` báo không dùng được với `--release 23` trên JDK 27 | Preview chỉ áp dụng release hiện hành của `javac`, không dùng để bật preview lịch sử | Dùng cú pháp chuẩn và target 25+, hoặc JDK 23 thật nếu cần tái hiện lịch sử |
| `List is ambiguous` | Nhiều module/package import chứa simple name `List` | Thêm `import java.util.List;` hoặc dùng tên đầy đủ |
| `cannot find symbol: Stream` sau `import java.util.*;` | Type nằm trong subpackage `java.util.stream` | Thêm `import java.util.stream.Stream;` hoặc `import java.util.stream.*;` |
| `cannot find symbol: max` sau `import module java.base;` | Module import đưa type vào scope, không đem static method `max` vào scope | Dùng `Math.max(...)` hoặc `import static java.lang.Math.max;` |
| Module `foo.bar` not found / not read | Module chưa có trên module path, chưa resolved hoặc descriptor không `requires` | Khai báo đúng `requires`, module path/`--add-modules` và xác minh module graph |
| Type thuộc module nhưng inaccessible | Package không export đúng nơi hoặc type không public | Chỉ dùng public APIs được export; xem module descriptor, tránh package nội bộ |
| Compile qua `--release 25` nhưng runtime Java 21 fail | Runtime không đọc class major 69 hoặc API không có | Nâng runtime được hỗ trợ hoặc viết lại source cho Java 21 và biên dịch target 21 |
| Import static cả `Math.*` gây tên khó hiểu | Nhiều static methods/constants có tên giống nhau | Dùng explicit static imports hoặc `Math.method(...)` |
| Đổi thứ tự import nhưng vẫn ambiguous | Thứ tự import không quyết định ưu tiên | Chọn single-type import rõ ràng hoặc dùng fully qualified name |

## 11. Cách chọn import trong dự án thực tế

1. **Library/public API đang cần hỗ trợ Java 21:** dùng `import type/package/static` ổn định, viết source phù hợp `--release 21`; không sử dụng `import module` chỉ vì developer có JDK 27.
2. **Ứng dụng Java 25+ dùng nhiều public types trải trên các package của cùng module:** `import module` có thể giảm boilerplate, nhất là ví dụ, tools và code thao tác API module có tính cohesive.
3. **Source lớn có tên type trùng nhau hoặc cần review dependency rõ:** ưu tiên **single-type imports**; dùng module imports khi phạm vi rộng thực sự có lợi và không gây khó hiểu.
4. **Methods/constants tĩnh gọi nhiều lần:** cân nhắc `import static` có chọn lọc; nếu đọc code khó biết hàm đến từ đâu, viết `Type.method(...)`.
5. **Dự án JPMS:** khai báo đúng `requires` trong `module-info.java` và chỉ dùng những packages được `exports`; `import` không phải quyền truy cập.
6. **Bản Java 23/24 chỉ để kiểm thử lịch sử:** tách job riêng cho preview, tuyệt đối không phát hành classfiles phụ thuộc preview cũ rồi kỳ vọng chạy nguyên trên JDK mới; nâng source, biên dịch và kiểm thử lại theo version đích.

## 12. Bài tập tự kiểm tra

### Bài A — ba cách nhập type

Viết chương trình dùng `List`, `LocalDate`, `Stream`. Lần lượt thay import bằng single-type, package-on-demand và module import; lập bảng số dòng import, compiler target cần thiết và rủi ro trùng tên. Xác nhận rằng `import java.util.*` không đủ cho `Stream`.

### Bài B — phân biệt type với static member

Dùng `import module java.base;` và gọi `max(3, 8)` trực tiếp. Vì sao lỗi? Thêm `import static java.lang.Math.max;`, rồi thử thay bằng `Math.max(3, 8)` để giải thích cách Java tìm member.

### Bài C — xung đột tên

Thêm hai dòng `import module java.base;` và `import module java.desktop;`. Dùng tên `List` không có qualifier. Ghi thông báo compiler. Sửa bằng `import java.util.List;`, giải thích tại sao thứ tự hai module imports không quan trọng.

### Bài D — JPMS

Giả sử `module com.example.app` có mã `import module com.example.library;` nhưng thư viện không export package chứa type bạn muốn dùng. Vì sao không thành công? Hãy nêu điều kiện cần ở module graph, `module-info.java` của hai bên và visibility của type.

### Bài E — chuẩn hóa qua release

Cho một file Java dùng `import module java.base;`. Xác định tính hợp lệ của `javac --release 21`, `javac --release 25` trên JDK 27 và `javac --enable-preview --release 23` trên JDK 23; giải thích điểm khác nhau giữa preview Java 23 và chuẩn Java 25.

### Câu hỏi tự kiểm tra

- `import java.util.List;` và `import java.util.*;` khác phạm vi thế nào?
- Tại sao `import java.util.*;` không import `java.util.stream.Stream`?
- `import module java.base;` có mang static method `Math.max` thành tên `max` không?
- `import module java.sql;` có thể import type từ module nào khác, và cơ chế `requires transitive` liên quan thế nào?
- Có thể dùng `import module` để bỏ `requires` trong JPMS không?
- Có thể truy cập package `internal` không export nhờ `import module` không?
- Tại sao `List` mơ hồ khi import cả `java.base` lẫn `java.desktop`?
- Module imports trở thành chuẩn tại JDK nào? Cờ preview của Java 23 có còn cần trên JDK 27 không?
- Khi nào nên dùng static import, khi nào nên giữ qualifier `Math.max`?

## 13. Tài liệu chính thức

- [JEP 476 — Module Import Declarations (Preview), Java 23](https://openjdk.org/jeps/476): mốc giới thiệu ban đầu.
- [JEP 494 — Module Import Declarations (Second Preview), Java 24](https://openjdk.org/jeps/494): lần preview tiếp theo.
- [JEP 511 — Module Import Declarations, Java 25](https://openjdk.org/jeps/511): chuẩn hóa module imports.
- [Java Language Specification SE 27 §7.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5): các dạng import type, package, static và module; luật scope.
- [Java Language Specification SE 27 §7.5.5](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.5.5): module imports, export/readability, transitive imports và xung đột tên.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): ví dụ java.base/java.desktop/java.sql/java.se và cách xử lý ambiguity.
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): xác nhận module imports trở thành tính năng permanent từ Java 25.
- [JLS SE 27 §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html#jls-7.7): `requires`, `exports` và quy tắc readability.
- [Java 27 javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, target và giới hạn compiler.

**Kết quả cần đạt:** chọn đúng `import type/package/static/module` theo nhu cầu; giải thích vì sao module import không mở quyền JPMS và không mang static methods trực tiếp vào scope; sửa được lỗi trùng tên `List`; xác định yêu cầu phiên bản JDK, biết module imports đã **chuẩn hóa từ Java 25** và xây/kiểm thử code với runtime phù hợp.
