# Quan hệ với requires và tính đọc được của module

> **Module:** `JAVA_VERSION_JAVA23` · **Chương:** Import module.
>
> **Mục tiêu:** hiểu đúng mối quan hệ giữa `import module M;`, `requires M;`, `requires transitive M;`, `exports` và `opens`; kiểm tra **module readability**, khả năng truy cập public types và nguồn gốc các types được import; xây ví dụ JPMS có thể biên dịch trên JDK 23 (preview) và JDK 25+ (standard).

**Cập nhật 29/11/2026:** `import module` được giới thiệu ở **JDK 23/JEP 476 (first preview)**, thử nghiệm lần hai ở **JDK 24/JEP 494 (second preview)** và **chuẩn hóa ở JDK 25/JEP 511**. JDK 26/27 tiếp tục hỗ trợ cú pháp đã chuẩn này, không cần `--enable-preview` chỉ vì module import. Ngược lại, `module-info.java`, `requires`, `requires transitive` và `exports` là **cơ chế chuẩn của JPMS từ JDK 9**, không phải tính năng preview Java 23. Để phát triển hiện nay, ưu tiên JDK được bảo trì, dùng semantics chuẩn JDK 25+; chỉ bật preview khi học đúng JDK 23/24.

**Quy tắc quan trọng nhất:** `requires` tạo **readability** (quyền đọc module) trong **module graph**; `exports` quyết định **package/type có accessible** cho module gọi; `import module` chỉ làm **tên các public accessible types** có thể được dùng không cần fully qualified name trong **một tệp source**. Viết `import module M;` **không tự tạo `requires M;`, không thêm read edge và không làm package chưa export trở thành public**.

## 1. Câu chuyện thực tế: class nhìn thấy trên disk nhưng compiler báo không truy cập được

Giả sử ứng dụng sử dụng `java.sql.Connection` và `java.util.logging.Logger`. Một lập trình viên đã quen với classpath sẽ thử:

~~~java
import module java.sql;

public final class Demo {
    Connection connection;
    Logger logger;
}
~~~

Trong Java 23+, đây là cú pháp có thể hợp lệ **nếu language feature được bật và module graph thỏa mãn điều kiện**. Với **named module** còn phải khai báo:

~~~java
module com.example.demo {
    requires java.sql;
}
~~~

Đặc biệt, `java.sql` có **`requires transitive java.logging`** và **`requires transitive java.xml`**, vì vậy importer có thể sử dụng public types được export từ các module đọc transitively này. Nhưng nếu bỏ `requires java.sql;` trong named module, **việc nhìn thấy `java.sql` trong JDK image chưa đủ** để `import module java.sql;` hợp lệ.

Cần hỏi bốn câu khác nhau:

| Câu hỏi | Nơi quyết định | Ví dụ |
| --- | --- | --- |
| Module được **resolve** chưa? | JDK runtime image, module path và root modules | `java.sql` có trong graph không? |
| Module của mình **đọc** nó chưa? | `requires`, `requires transitive` và module graph | `com.example.demo` reads `java.sql`? |
| Package có **export** cho mình không? | Descriptor của module cung cấp type | `java.sql` export `java.sql`? |
| Type có **simple name** trong tệp source không? | `import` và name resolution | Viết `Connection` thay cho `java.sql.Connection`? |

**Không đồng nhất** các lớp này. Một JAR xuất hiện ở `--module-path` có thể vẫn **chưa được resolve**; một module resolved vẫn có thể **không được current module đọc**; một module readable có thể chứa **unexported packages**; và một type accessible vẫn cần import hoặc tên đầy đủ để viết ngắn.

## 2. Bốn tầng cơ chế trong JPMS

~~~text
   1. OBSERVABLE / RESOLVED
       Module B nằm trong module graph?
                    │
                    ▼
   2. READABILITY
       Module A ──requires──▶ B
       hoặc A đọc B nhờ requires transitive
                    │
                    ▼
   3. ACCESSIBILITY
       B exports package p cho A?
       Type p.T có public không?
                    │
                    ▼
   4. SOURCE NAME RESOLUTION
       import module B; hoặc import p.T;
       Được viết T thay vì p.T trong tệp này?
~~~

### 2.1. `requires M;`: dependency ở cấp module

Nằm trong `module-info.java`:

~~~java
module com.example.report {
    requires java.sql;
}
~~~

Điều này cho biết `com.example.report` **đọc `java.sql`** khi module resolution thành công. Quan hệ ấy là ở **cấp module**, nên mọi source files thuộc module report đều có cùng khả năng readability tới `java.sql`.

Tuy nhiên, `requires java.sql;` **không tự thêm `import java.sql.Connection;`** ở mỗi source file. Code vẫn cần import hoặc fully qualified name.

### 2.2. `import module M;`: khai báo import ở cấp tệp nguồn

Nằm trong `Main.java`, không phải trong `requires` directive:

~~~java
import module java.sql;
~~~

Nó cho phép viết simple names của các **public top-level types** ở những package được module `java.sql` export **cho current module**, cũng như public types từ modules đọc được **do quan hệ transitive khi đọc java.sql**.

Import này **chỉ áp dụng cho compilation unit đang chứa nó**. File `Worker.java` trong cùng package vẫn phải khai báo imports của riêng mình hoặc dùng qualified names.

### 2.3. `exports p;`: gói nào có thể được truy cập?

Trong module cung cấp types:

~~~java
module com.example.library {
    exports com.example.library.api;
}
~~~

Các public types trong `com.example.library.api` có thể accessible từ modules khác **đọc được library**. Nếu library có một package `com.example.library.internal` nhưng không export, import-on-demand **không đem các classes ấy thành public API**.

### 2.4. `requires transitive M;`: truyền khả năng đọc cho clients

~~~java
module com.example.library {
    exports com.example.library.api;
    requires transitive java.sql;
}
~~~

Nếu module client có `requires com.example.library;` thì nó **đọc library** và **đọc java.sql** nhờ `requires transitive` của library. Điều này hữu ích khi public methods trong library nhận/trả về `java.sql.Connection` hoặc `SQLException`.

**Không có phép kéo theo tự động** từ `library requires java.sql` (không transitive) tới tất cả clients. Một module chỉ đọc module B **không đương nhiên đọc mọi dependency thường của B**.

## 3. Quy tắc chính xác của module import trong JLS

Theo **JLS `7.5.5 — Single-Module-Import Declarations** (JDK 25 chuẩn), khi viết:

~~~java
import module M;
~~~

thì:

1. **Current module phải đọc được M**; nếu không, đây là **compile-time error**.
2. Import-on-demand gồm **các public top-level classes và interfaces** trong **packages M export cho current module**.
3. Ngoài ra, có thể nhập các kiểu trong những packages được export bởi **modules current module đọc được vì đang đọc M** — tức nhánh **`requires transitive`** từ M theo module graph.
4. Không nhập **private/package-private types**, không nhập packages **không exported** cho current module.
5. Không tự nhập **static fields/methods** như `import static`.
6. Không nhập names vào cả package hoặc tất cả source files; phạm vi là **compilation unit**.
7. Nếu nhiều kiểu có cùng simple name cùng được import-on-demand, việc dùng tên đó có thể **ambiguous**; dùng single-type import hoặc fully qualified name.

**Nên phân biệt hai điều kiện ngay từ đầu:** một module **readable** chưa chắc có packages **exported**, và một package exported chưa chắc current module **read** module chứa package đó. Cả hai điều kiện đều cần khi truy cập types từ module khác.

### 3.1. Một cách viết ngắn cho quan hệ transitive

~~~text
A requires B
B requires transitive C
B requires D

A đọc:
   B
   C       (nhờ requires transitive)
A KHÔNG tự động đọc:
   D       (chỉ requires thường của B)

import module B; trong A:
   nhập các public accessible types được export từ B
   và từ C theo transitive-readability.
   Không tự lấy types từ D chỉ vì B phụ thuộc D.
~~~

Nếu A còn đọc D qua **một quan hệ khác**, điều đó không khiến `import module B;` bỗng trở thành “import mọi module mà A đọc được”. Phạm vi module import phụ thuộc quan hệ tới **chính B**.

### 3.2. `java.base` không chứng minh mọi module cũng implicit

Named modules có implicit dependence tới `java.base` (trừ `java.base`). Java source thông thường cũng được tự động import `java.lang.*`.

Điều đó **không** có nghĩa `java.sql`, `java.net.http` hay một module ứng dụng khác cũng được implicit required. Thường phải khai báo rõ `requires` cho những modules này trong descriptor.

## 4. Ví dụ chính: named module có `requires java.sql`

Mục tiêu là chạy được mà **không cần database, JDBC driver hoặc network**. Ta chỉ in tên types đã được compiler phân giải.

### 4.1. Cấu trúc thư mục mẫu

~~~text
project/
  src/
    com.example.report/
      module-info.java
      com/
        example/
          report/
            Main.java
~~~

**Tệp `src/com.example.report/module-info.java`:**

~~~java
module com.example.report {
    requires java.sql;
}
~~~

**Tệp `src/com.example.report/com/example/report/Main.java`:**

~~~java
package com.example.report;

import module java.sql;

public final class Main {
    private Main() { }

    public static void main(String[] args) {
        // java.sql exports package java.sql
        System.out.println(Connection.class.getName());

        // java.sql requires transitive java.logging
        System.out.println(Logger.class.getName());

        // java.sql requires transitive java.xml
        System.out.println(Document.class.getName());
    }
}
~~~

Đầu ra kỳ vọng:

~~~text
java.sql.Connection
java.util.logging.Logger
org.w3c.dom.Document
~~~

**Giải thích từng type:**

| Simple name | Tên đầy đủ | Vì sao có thể dùng? |
| --- | --- | --- |
| `Connection` | `java.sql.Connection` | `java.sql` export package `java.sql` |
| `Logger` | `java.util.logging.Logger` | `java.sql` requires transitive `java.logging`; package export |
| `Document` | `org.w3c.dom.Document` | `java.sql` requires transitive `java.xml`; package export |

Đây không phải kết quả của “import mọi thứ trong JDK”; nó là **import-on-demand có ràng buộc với readable/exported modules**.

### 4.2. Chạy với JDK 23 — first preview

**Yêu cầu:** compiler và launcher của **JDK 23**, **JEP 476 là preview**.

Từ thư mục `project`:

~~~bash
java --version
javac --version

javac --enable-preview --release 23 \
      --module-source-path src \
      -d out23 \
      -m com.example.report

java --enable-preview --module-path out23 \
     -m com.example.report/com.example.report.Main
~~~

- `javac --enable-preview --release 23` cho phép preview của **release 23**.
- `java --enable-preview` cho phép chạy class files sử dụng preview đúng release đó.
- `--module-source-path src` và `-m com.example.report` giúp compiler tìm cấu trúc source module.
- `--module-path out23` là nơi tìm compiled modules khi chạy.
- `requires java.sql;` là cơ chế JPMS chuẩn, không phải điều được bật bởi preview flag.

### 4.3. Chạy với JDK 25+ — standard

**Yêu cầu:** JDK 25, 26 hoặc 27, **JEP 511 standard từ JDK 25**.

~~~bash
javac --release 25 \
      --module-source-path src \
      -d out25 \
      -m com.example.report

java --module-path out25 \
     -m com.example.report/com.example.report.Main
~~~

Không cần `--enable-preview` cho `import module`. Khi compiler thuộc JDK 26/27, `--release 25` vẫn là một lựa chọn hợp lệ nếu muốn target API/language của Java 25.

**Không dùng class files JDK 23 đã biên dịch với preview để chạy trên JDK 25/27**: preview class file gắn với release; phải **biên dịch lại source** theo cú pháp và API đã chuẩn hóa.

### 4.4. Kiểm tra descriptor của chính JDK

~~~bash
java --list-modules
java --describe-module java.sql
java --describe-module java.logging
java --describe-module java.xml
~~~

Quan sát `java.sql` có những dòng `requires transitive` tới `java.logging`/`java.xml` và các `exports`. Các lệnh trên nên chạy bằng **JDK thật sẽ dùng trong dự án**, không chỉ đọc một screenshot của release cũ.

## 5. Bài thử âm tính: xóa `requires`, giữ nguyên `import module`

Thay nội dung `src/com.example.report/module-info.java` bằng:

~~~java
// BẢN SAI CỐ Ý: không có requires java.sql.
module com.example.report {
}
~~~

Giữ `Main.java`:

~~~java
import module java.sql;
~~~

Biên dịch trên JDK 25+:

~~~bash
javac --release 25 --module-source-path src \
      -d out-invalid -m com.example.report
~~~

**Kỳ vọng:** compiler từ chối vì named module `com.example.report` **không đọc `java.sql`**. Chi tiết diagnostic thay đổi tùy compiler/vendor.

~~~text
module com.example.report
  -- requires java.sql;        [đã xóa]
  -- import module java.sql;   [chỉ ở Main.java]
                     |
             Không có read edge
                     |
                Compile error
~~~

**Giải pháp đúng:** đưa `requires java.sql;` về `module-info.java`. Không chữa bằng:

- Viết thêm `import java.sql.*;`.
- Dùng `java.sql.Connection` thay `Connection`.
- Đặt JAR vào classpath để lách nghĩa của named module.
- Dùng `--add-opens` hoặc `--add-exports` làm workaround thường trực.

Ngay cả khi dùng fully qualified name, **điều kiện module readability vẫn tồn tại**.

### 5.1. Lệnh thử cùng lỗi trên Java 23

Giữ `--enable-preview --release 23` khi biên dịch. Compiler cũng phải kiểm tra điều kiện read edge. Preview chỉ cho phép **cú pháp**, không bỏ qua các quy tắc JPMS.

## 6. `requires transitive` và API công khai của thư viện

Một tình huống khác: library `com.example.catalog` có public interface mà method trả type `java.sql.Connection`. Client `com.example.cli` muốn dùng method/type đó.

### 6.1. Module graph

~~~text
com.example.cli
     |
     | requires com.example.catalog
     v
com.example.catalog
     |
     | requires transitive java.sql
     v
java.sql
     |
     +-- requires transitive java.logging
     +-- requires transitive java.xml
~~~

**Điều kiện:** `com.example.catalog` export package chứa public interface; `java.sql` export package chứa `Connection`/`SQLException`. Client đọc catalog và **được lan khả năng đọc java.sql**.

### 6.2. Cấu trúc dự án

~~~text
project/
  src/
    com.example.catalog/
      module-info.java
      com/example/catalog/CatalogPort.java
    com.example.cli/
      module-info.java
      com/example/cli/Main.java
~~~

**`src/com.example.catalog/module-info.java`:**

~~~java
module com.example.catalog {
    exports com.example.catalog;
    requires transitive java.sql;
}
~~~

**`src/com.example.catalog/com/example/catalog/CatalogPort.java`:**

~~~java
package com.example.catalog;

import module java.sql;

public interface CatalogPort {
    Connection open() throws SQLException;
}
~~~

Không cần JDBC driver để **biên dịch một interface**; không kết nối tới DB trong bài này.

**`src/com.example.cli/module-info.java`:**

~~~java
module com.example.cli {
    requires com.example.catalog;
}
~~~

**`src/com.example.cli/com/example/cli/Main.java`:**

~~~java
package com.example.cli;

import module com.example.catalog;

public final class Main {
    private Main() { }

    public static void main(String[] args) {
        System.out.println(CatalogPort.class.getName());
        System.out.println(Connection.class.getName());
        System.out.println(SQLException.class.getName());
    }
}
~~~

Đầu ra kỳ vọng:

~~~text
com.example.catalog.CatalogPort
java.sql.Connection
java.sql.SQLException
~~~

### 6.3. Chạy trên JDK 25+ (chuẩn)

~~~bash
javac --release 25 \
      --module-source-path src \
      -d out25 \
      -m com.example.catalog,com.example.cli

java --module-path out25 \
     -m com.example.cli/com.example.cli.Main
~~~

Tác dụng từng thành phần:

- Client `requires com.example.catalog` nên **đọc library**.
- Library `exports com.example.catalog` để **public interface accessible**.
- Library `requires transitive java.sql` nên **client đọc được java.sql**.
- Client `import module com.example.catalog` để **nhập public type names** từ library và các transitive modules.

### 6.4. Thay `requires transitive` bằng `requires` và quan sát lỗi

Trong library:

~~~java
module com.example.catalog {
    exports com.example.catalog;
    requires java.sql; // Không còn transitive.
}
~~~

Library vẫn đọc được `java.sql` nhưng **client không tự động đọc java.sql**. Dòng `Connection.class.getName()` trong client, hoặc việc dùng signatures chứa `Connection`, có thể bị compiler từ chối vì thiếu readability.

**Ba phương án thiết kế đúng:**

1. Nếu `Connection` thực sự là **phần API public**, library giữ `requires transitive java.sql;`.
2. Nếu JDBC chỉ là **chi tiết triển khai**, library giữ `requires java.sql;` và export một facade/DTO không lộ `Connection`.
3. Nếu client cần `java.sql` **độc lập với catalog**, client tự khai báo `requires java.sql;`. Điều đó không xóa trách nhiệm đánh giá contract của library.

**Không biến mọi `requires` thành `requires transitive` chỉ để tránh viết dependency**: transitive readability là quyết định về bề mặt public API.

## 7. `exports`, `exports ... to` và tính accessible

Ví dụ một module provider:

~~~java
module com.example.provider {
    exports com.example.api;
    exports com.example.internalmodel to com.example.friend;
}
~~~

Một client khác:

~~~java
module com.example.client {
    requires com.example.provider;
}
~~~

Trong `Main.java` của client:

~~~java
import module com.example.provider;
~~~

Câu lệnh import có thể đưa public types từ `com.example.api` vào tệp, **không đưa types từ `com.example.internalmodel`** nếu client không phải `com.example.friend`.

| Tình huống | Readable? | Package export cho caller? | Có thể dùng public type? |
| --- | --- | --- | --- |
| `requires provider` + `exports api` | Có | Có | Có |
| `requires provider` + package không export | Có | Không | Không |
| `requires provider` + qualified export cho module khác | Có | Không | Không |
| Public type nằm trong package export, caller không reads provider | Không | Có | Không |
| Non-public type nằm trong exported package | Có | Có | Không từ ngoài package |
| `import module provider` nhưng thiếu requires của named caller | Không | Bất kỳ | Compile-time error |

**Không có chuyện module import tự mở private/internal APIs.** Encapsulation và Java access modifiers vẫn áp dụng.

### 7.1. `opens` khác `exports`

~~~java
module com.example.provider {
    exports com.example.api;
    opens com.example.persistence to com.example.framework;
}
~~~

- `exports` cho phép **truy cập public types khi biên dịch** (với điều kiện reads).
- `opens` cho phép **deep reflection ở runtime** theo cấu hình.
- `opens` **không** làm types trong package ấy import được ở compile time.

Vì thế `--add-opens` không phải cách hợp lệ để sửa lỗi source type không nhìn thấy hoặc một `import module` unreadable.

## 8. Unnamed module và named module không giống nhau

### 8.1. Chương trình classpath

Không có `module-info.java`, ứng dụng thường chạy trong **unnamed module**, nơi module readability thoáng hơn: nó đọc các **resolved modules**.

**`ReportMain.java` (JDK 25+):**

~~~java
import module java.sql;

public class ReportMain {
    public static void main(String[] args) {
        System.out.println(Connection.class.getName());
    }
}
~~~

~~~bash
javac --release 25 ReportMain.java
java ReportMain
~~~

Trên full JDK với cấu hình giải quyết modules Java SE thông thường, ví dụ chạy được mà không có `requires` vì **không có named module descriptor của ứng dụng**.

**Không suy rằng unnamed module luôn tự resolve mọi third-party module trên disk.** Với custom modules, module path và root modules (`--add-modules` nếu phù hợp) có thể ảnh hưởng module graph.

### 8.2. Không bê nguyên kết luận từ classpath sang named module

Thêm `module-info.java` biến ứng dụng thành **named module** và đặt các quan hệ readability dưới sự kiểm soát của descriptor. Nếu vẫn import `java.sql` mà không `requires java.sql;`, không thể lấy thành công của bản classpath làm bằng chứng.

### 8.3. Automatic modules

Một JAR không có module descriptor, khi đặt trên module path, có thể trở thành **automatic module** với cơ chế readability/exports phục vụ migration. Tên module được xác định theo manifest hoặc suy ra từ artifact, có thể thay đổi khi vendor phát hành bản mới.

Trong code duy trì lâu dài, nên xác định rõ module name bằng:

~~~bash
jar --describe-module --file some-library.jar
~~~

`some-library.jar` là placeholder. Không xây public module contract dựa vào **tên module tự đoán** hoặc các quyền rộng tạm thời của automatic modules.

## 9. `requires static` không phải `import static`

JPMS cũng có:

~~~java
module com.example.app {
    requires static com.example.optional;
}
~~~

Ý nghĩa: dependency **bắt buộc khi compile**, nhưng **có thể vắng mặt ở runtime**. Đây không phải static import và không giải quyết bài toán gọi một API thực sự cần module ấy lúc chạy.

| Cú pháp | Tác dụng |
| --- | --- |
| `requires M;` | Thêm dependency/readability tới M |
| `requires transitive M;` | Thêm readability tới M và truyền khả năng đọc tới client reads current module |
| `requires static M;` | Dependency compile-time, có thể optional ở runtime |
| `requires static transitive M;` | Kết hợp các modifiers; cần kiểm tra resolution/readability khi M optional |
| `import module M;` | Nhập-on-demand các accessible type names trong **một compilation unit** |
| `import static p.T.method;` | Nhập một static member, không thêm module dependency |

Nếu module optional vắng ở runtime nhưng code thật sự chạm tới class ấy, có thể gặp lỗi linkage như `NoClassDefFoundError`. Không dùng `requires static` để giả vờ một dependency bắt buộc đã trở nên không cần thiết.

## 10. Phạm vi source và xung đột tên

### 10.1. Import không lan sang file khác

~~~java
// File A.java
import module java.sql;
~~~

không tạo import trong `B.java` cùng package. `requires java.sql;` (readability) tác động toàn module, trong khi `import module java.sql;` (name resolution) chỉ tác động **tệp A**.

Đó là lý do bạn có thể gặp `cannot find symbol Connection` dù `module-info.java` đã có `requires java.sql;`: đơn giản là thiếu import/fully qualified name.

### 10.2. Xung đột `List` giữa hai modules

~~~java
// Cố tình mơ hồ trên JDK 25+, KHÔNG là mẫu chạy đúng.
import module java.base;
import module java.desktop;

public class Ambiguous {
    List<String> values = List.of("a", "b");
}
~~~

`java.util.List` và `java.awt.List` cùng có simple name `List`. Sửa bằng import cụ thể:

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class Unambiguous {
    List<String> values = List.of("a", "b");
}
~~~

Hoặc viết `java.util.List`. Nếu đây là **named module**, còn phải đảm bảo reads `java.desktop` (ví dụ `requires java.desktop;`) cho cú pháp import module `java.desktop`. Trên một CLI không dùng AWT, cách tốt nhất là **không import java.desktop**.

### 10.3. JDK 24 có điều chỉnh quy tắc import priority

**JEP 494 (JDK 24 second preview)** điều chỉnh ưu tiên của **type-import-on-demand** so với **module import**, và cập nhật quan hệ `java.se` transitively requires `java.base`.

Những thay đổi này chứng minh code preview JDK 23 có thể cần kiểm tra lại semantics khi nâng JDK. Ở JDK 25+ hãy xem **JLS `7.5` của phiên bản hiện hành** và ưu tiên single-type import khi đơn giản names xung đột.

### 10.4. Module import không nhập methods và fields

~~~java
import module java.base;
~~~

làm `List`, `Map`, `Collectors` thành các kiểu có thể dùng bằng tên ngắn, nhưng không tự cho phép gọi `emptyList()` của `java.util.Collections` mà không có type qualifier. Nếu muốn:

~~~java
import static java.util.Collections.emptyList;
~~~

hoặc gọi `Collections.emptyList()`. Không nhầm cú pháp `import module` với wildcard cho toàn bộ static members của module.

## 11. `java.base` và `java.se` là hai trường hợp đặc biệt

| Import | Ý nghĩa |
| --- | --- |
| `import module java.base;` | Public types trong các packages được `java.base` export |
| `import module java.sql;` | Public types từ `java.sql` và các modules đọc transitively khi đọc sql |
| `import module java.se;` (JDK 24+) | Public types trong các Java SE modules được aggregate/read transitively qua `java.se` |
| Không import module | `java.lang.*` vẫn được tự nhập trong source thông thường |

JDK 24 thay đổi để `java.se` transitively require `java.base`; không bê nguyên phát biểu về Java SE aggregator từ Java 24 ngược về JDK 23 preview.

**Không khuyến nghị `import module java.se;` mặc định trong mọi file**: import diện rộng có thể gây nhiều trùng tên và che module dependencies thực. Trong named module, `import module java.se;` vẫn đòi hỏi current module **read được java.se**, ví dụ khi đã `requires java.se;` một cách có chủ đích.

Một **compact source file** (chuẩn từ JDK 25) có cơ chế ngầm import module `java.base` riêng; điều đó **không** biến mọi normal `public class Main` thành implicit module import.

## 12. Chẩn đoán lỗi theo từng tầng

| Thông báo / triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `module not found: M` | Module chưa có trong graph hoặc module path sai | Artifact, module name, `--module-path` |
| `module ... does not read M` | Named module thiếu read edge | `module-info.java`, `requires` và transitive graph |
| `package p is not visible` | Không reads hoặc package chưa exported | `requires`, `exports`/qualified export |
| `cannot find symbol Connection` | Thiếu source import hoặc package chưa accessible | `import module`, specific imports, visibility |
| `reference to List is ambiguous` | Trùng simple names | Single-type import hoặc fully qualified name |
| Reflection bị từ chối | `opens`/reflection access restrictions | Descriptor `opens` và API reflection phù hợp |
| Compile được nhưng runtime thiếu module | Runtime image khác / optional dependency vắng | Runtime `java --list-modules`, module path |
| Preview feature disabled | JDK 23/24 thiếu preview flags | `javac --enable-preview --release N` / `java --enable-preview` |
| Preview class JDK 23 không chạy trên JDK 25 | Binary preview ràng buộc release | Biên dịch lại trên JDK 25+ |
| Import module syntax không được nhận ở JDK 21 | Chưa có feature | Dùng Java package imports thông thường |

**Chẩn đoán sai phổ biến:** dùng `--add-opens` để sửa `module does not read` hoặc `cannot find symbol`. `--add-opens` chủ yếu phục vụ runtime reflection, không thay thiết kế `requires` hoặc làm type không exported trở thành API được hỗ trợ.

### 12.1. Công cụ kiểm tra module

~~~bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
jdeps --module-path out25 --module com.example.report --print-module-deps
~~~

`jdeps` hữu ích để xem dependencies ở static bytecode/modules. Nó không tự sửa module-info hoặc chứng minh reflection/service loading sẽ thành công; cần thêm integration tests.

### 12.2. `--add-modules`, `--add-reads`, `--add-exports`

- `--module-path`: **nơi tìm modules**.
- `--add-modules`: thêm **root modules được resolve** trong cấu hình thích hợp.
- `--add-reads`: bổ sung **read edge** theo cấu hình launch/compile, hữu ích cho chẩn đoán tương thích nhưng không thay thiết kế descriptor.
- `--add-exports`: nới quyền export khi migration, không biến API nội bộ thành public contract vĩnh viễn.
- `--add-opens`: mở cho reflection, không thay import.

Với **mã mới và JPMS rõ ràng**, nên sửa **module descriptors/exports** đúng thay vì giữ workaround flags vô thời hạn.

## 13. Dùng `requires transitive` theo bề mặt API

Hỏi trước khi chọn `requires transitive`:

1. Public/protected signature của module A có **type từ B** không?
2. Client dùng A có cần **đọc B** để hiểu, implement hoặc gọi public API?
3. B có thể ẩn sau DTO/facade của A để giảm coupling không?
4. Module name và dependency version của B có được duy trì ổn định không?
5. Có runtime/compile modules nào bị thiếu do packaging không?

| Public API của A | Hướng thiết kế |
| --- | --- |
| Public method trả `Connection` từ `java.sql` | `requires transitive java.sql;` thường hợp lý |
| JDBC chỉ dùng trong private persistence layer | `requires java.sql;` có thể đủ |
| B là optional annotation/module hỗ trợ compile | Xem `requires static B;` + runtime tests |
| Client cũng dùng B cho chức năng độc lập | Client có thể tự `requires B;` |
| API A không cần expose B | Export abstraction/DTO của A, tránh public dependency B |

**Maven/Gradle dependency graph ≠ JPMS readability graph**. Một JAR đã được tải theo dependency tree không tự động tạo read edge trong named module. Cả build graph **và** module graph phải nhất quán.

## 14. Ma trận nâng JDK 23 → JDK hiện đại

| JDK | Trạng thái `import module` | Biên dịch | Chạy |
| --- | --- | --- | --- |
| **23** | **JEP 476 first preview** | `javac --enable-preview --release 23` | `java --enable-preview` |
| **24** | **JEP 494 second preview** | `javac --enable-preview --release 24` | `java --enable-preview` |
| **25** | **JEP 511 final/standard** | `javac --release 25` | `java` bình thường |
| **26–27** | Standard | Chọn `--release` được compiler hỗ trợ | `java` bình thường |

Để chuyển **source đang dùng JDK 23 preview** sang **JDK 25+**, hãy biên dịch lại và kiểm tra imports/ambiguous names. **Không dùng `javac --enable-preview --release 23` của JDK 25** để yêu cầu compiler giữ một preview ngôn ngữ từ release cũ.

Nếu project còn phải hỗ trợ **Java 21**, cú pháp `import module` chưa hiện diện; hãy dùng `import java.sql.Connection;` và các imports kiểu Java thông thường, không xem `--enable-preview` của JDK 21 là cách bật feature Java 23.

## 15. Checklist thiết kế và kiểm thử

| Bước | Cần xác nhận |
| --- | --- |
| 1. Toolchain | Đúng `java` / `javac` version, vendor và flags |
| 2. Resolved modules | Module JDK/application thực sự nằm trong graph |
| 3. Readability | Named module có `requires`/read edges thích hợp |
| 4. Export accessibility | Package được export cho module gọi, type public |
| 5. Imports | Simple names có phạm vi và không mơ hồ |
| 6. Public API | `requires transitive` chỉ khi dependency thực sự công khai |
| 7. Runtime | Module path, services/providers, custom JDK image không thiếu |
| 8. Migration | Preview class files đã được biên dịch lại trên JDK mới |
| 9. Tests | Có cả positive và negative compilation tests |
| 10. Scope | Không sửa mọi `requires` thành transitive chỉ để code compile |

### 15.1. Các trường hợp kiểm thử đề xuất

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | JDK23 + `requires java.sql` + `import module java.sql` + preview | Compile/run thành công |
| T02 | JDK23 cùng source nhưng bỏ preview | Compiler từ chối cú pháp preview |
| T03 | JDK25+ cùng source, biên dịch lại không preview | Compile/run thành công |
| T04 | Xóa `requires java.sql` trong named module | Compile fail vì không reads sql |
| T05 | Bỏ import, giữ requires, dùng qualified type names | Compile/run được |
| T06 | Nhập `Logger` và `Document` qua module import sql | Thấy types từ transitive modules |
| T07 | Library `requires transitive java.sql`, client `requires library` | Client dùng type `Connection` |
| T08 | Đổi library thành `requires java.sql` thường | Client thiếu transitive readability |
| T09 | Package không export nhưng type public | Caller không truy cập được |
| T10 | `exports ... to friend` nhưng caller không phải friend | Không import được package |
| T11 | Chỉ `opens` package | Không biến package thành compile-time export |
| T12 | Import hai modules chứa `List` | Ambiguity, cần single-type import |
| T13 | Import module trong file A, file B cùng package không có import | B không tự nhận simple types |
| T14 | Unnamed module với `java.sql` resolved | Chạy mà không cần module-info |
| T15 | Dùng syntax module import trong Java 21 | Compiler không hỗ trợ |
| T16 | Preview class file JDK23 chạy JDK25 | Không portable, cần recompile |
| T17 | Runtime thiếu optional module | Có thể lỗi linkage nếu code thật sự cần |
| T18 | `java --describe-module java.sql` | Xem requires transitive và exports thực tế |

Các kết quả là **kỳ vọng cần người học chạy trên công cụ JDK phù hợp**, không phải tuyên bố đã chạy compile/tests trong quá trình viết nội dung.

## 16. Bài tập tự luyện

**Bài 1 — định nghĩa:** Giải thích khác biệt giữa `requires M;`, `requires transitive M;` và `import module M;` bằng một sơ đồ hai/ba module.

**Bài 2 — lỗi thiếu readability:** Biên dịch ví dụ `com.example.report` sau khi xóa `requires java.sql;`. Vì sao `import module java.sql;` không chữa lỗi?

**Bài 3 — quan hệ java.sql:** Chạy `java --describe-module java.sql`, tìm hai dependencies transitive, rồi giải thích vì sao `Logger` và `Document` có thể được viết ngắn.

**Bài 4 — transitive library:** Xây module catalog và client như ở mục 6; đổi `requires transitive` thành `requires` và dự đoán nơi compiler báo lỗi.

**Bài 5 — facade:** Chuyển public API `Connection open()` thành `CatalogRecord find(String id)` để JDBC chỉ còn trong implementation. Nêu khi nào `requires java.sql;` đủ.

**Bài 6 — qualified exports:** Mô tả output của `import module provider;` ở friend module so với client module không phải friend.

**Bài 7 — opens:** Thiết kế một framework cần reflection tới persistence package; phân biệt `opens` với public source API export.

**Bài 8 — unnamed module:** Chạy `ReportMain.java` trên classpath rồi chuyển thành named module. Ghi lại những thay đổi cần làm.

**Bài 9 — ambiguous names:** Dùng `java.util.List` và `java.awt.List` cùng một source, sửa ambiguity bằng specific import mà không sửa module graph sai.

**Bài 10 — phạm vi import:** Hai source files cùng package, chỉ một có `import module java.sql;`. Chứng minh file kia cần import riêng hoặc qualified type name.

**Bài 11 — requires static:** Tạo một optional module cho compile, bỏ nó ở runtime. Nêu rủi ro nếu code thực sự load type từ module ấy.

**Bài 12 — version migration:** Chạy JDK23 preview và JDK25 standard, ghi compiler/launcher flags khác nhau. Tại sao không tái sử dụng class preview JDK23 ở JVM mới?

**Bài 13 — xem module graph:** Dùng `jdeps` và `jar --describe-module` trên artifacts trong một dự án JPMS, đối chiếu với `module-info.java`.

**Bài 14 — chống over-import:** Vì sao `import module java.se;` không nên là quy ước mặc định cho mọi ứng dụng? Nêu ví dụ type-name ambiguity.

**Bài 15 — phân loại lỗi:** Phân biệt module not found, module does not read, package not exported, ambiguous simple name. Lập checklist sửa lỗi tương ứng.

## 17. Nguồn chính thức

1. [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): lần đầu ở JDK 23.
2. [Oracle JDK 23 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): semantics và hướng dẫn preview đúng version.
3. [Oracle JDK 23 — Preview JLS Module Import](https://docs.oracle.com/en/java/javase/23/docs/specs/module-import-declarations-jls.html): compile-time error khi imported module không readable và phạm vi transitive import.
4. [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): thay đổi trong JDK 24.
5. [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): chuẩn hóa trong JDK 25.
6. [Java SE 25 JLS `7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): quy tắc chính thức về public exported types, readable module, imports transitive.
7. [Java SE 25 JLS `7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `requires transitive`, `exports`, `opens`.
8. [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): ví dụ `java.base`/`java.sql` final.
9. [Oracle JDK 23 — java.lang.module](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/module/package-summary.html): module resolution/readability graph.
10. [Oracle JDK 25 — java.lang.module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): semantics của `requires transitive` và automatic modules.
11. [Oracle JDK 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--module-source-path` và module compilation.
12. [Oracle JDK 25 — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--add-modules`, `--add-reads` và `-m`.
13. [Oracle JDK 25 — jdeps](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): dependency analysis và `--print-module-deps`.
14. [Oracle JDK 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): đối chiếu JEP 476/494/511 đến các JDK hiện đại.

**Ghi nhớ:** `import module M;` chỉ **nhập tên kiểu ở cấp tệp nguồn**, không tạo read edge. Với **named module**, `requires`/`requires transitive` trong `module-info.java` phải làm module được import **readable**, `exports` phải làm package **accessible**, rồi import mới giúp viết simple types. `requires transitive` có ý nghĩa khi **public API** của một module lộ types từ dependency cho clients; không nên dùng tràn lan. Module import là **preview ở JDK 23/24 nhưng standard từ JDK 25**, nên sử dụng cú pháp đã chuẩn hóa trên runtime hiện hành, biên dịch lại preview sources khi nâng và kiểm tra module graph thay vì che descriptor sai bằng các workaround flags.
