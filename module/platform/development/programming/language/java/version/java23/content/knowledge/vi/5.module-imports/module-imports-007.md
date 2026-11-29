# Ảnh hưởng của requires transitive đến tập kiểu được nhập

## 1. Mục tiêu và bối cảnh Java hiện đại

Bài học thuộc chương **Import module** của module `JAVA_VERSION_JAVA23`. Trọng tâm là hiểu **vì sao chỉ một câu `import module M;` có thể đưa tên kiểu từ nhiều module vào phạm vi sử dụng**, và lý do chính là các cạnh **`requires transitive`** trong đồ thị Java Platform Module System (JPMS). Cơ chế này giúp sử dụng API của một module cùng những kiểu công khai mà API ấy phụ thuộc, nhưng **không phá vỡ ranh giới module hay tự động nhập toàn bộ dependency graph**.

Sau bài học, người học có thể:

1. Phân biệt `requires`, `requires transitive`, `exports`, `exports ... to` và `import module` theo **readability**, **accessibility** và **imported simple names**.
2. Tính chính xác tập kiểu `public` được nhập on-demand từ module được nêu tên và các module được đọc nhờ những cạnh transitive.
3. Giải thích ví dụ `import module java.sql;` cho phép dùng kiểu từ `java.sql`, `java.logging`, `java.transaction.xa` và `java.xml` mà không import riêng mọi package.
4. Chứng minh `requires M5;` thông thường **không làm package M5 được nhập gián tiếp**, dù M5 xuất package public cho mọi nơi.
5. Kiểm tra qualified exports, accessibility của kiểu, name ambiguity và tác động khi đổi một `requires` thành `requires transitive`.
6. Biên dịch/chạy ví dụ Java 23 preview, rồi chuyển sang Java 25+ khi module import đã là tính năng chuẩn.
7. Đánh giá sự thay đổi của module graph/ABI/API contracts, build tool và rủi ro tương thích trước khi chấp nhận module import rộng.

> **Kiến thức còn áp dụng đến 29/11/2026:** `import module ...;` được giới thiệu ở **JDK 23 — JEP 476 (preview)**; JDK 24 tiếp tục **JEP 494 (second preview)**; từ **JDK 25 — JEP 511**, module import declarations đã **final/standard**, tiếp tục có trên JDK 26/27. Vì thế **không cần `--enable-preview` trên JDK 25+ khi chỉ sử dụng tính năng này**. JDK 23 là bản non-LTS đã qua vòng cập nhật thông thường: các lệnh Java 23 trong bài dành cho **môi trường lab**, còn ứng dụng production nên dùng JDK được vendor hỗ trợ và kiểm thử bằng đúng release. Không chuyển nguyên class-file preview JDK 23 sang JDK mới.

**Cốt lõi:** `requires transitive` đã là một phần ổn định của JPMS từ Java 9; cái mới ở Java 23 là **module import declaration** dùng thông tin readability/transitive dependencies để mở rộng **tập tên kiểu on-demand**. Đừng gọi bản thân `requires transitive` là tính năng preview.

## 2. Phân biệt dependency, readability, export và import

Bốn thao tác dưới đây không đồng nghĩa:

| Cơ chế | Nằm ở đâu? | Tác dụng | Không làm gì? |
|---|---|---|---|
| `requires M;` | `module-info.java` của một named module | Module hiện tại **đọc M** và dùng exported types của M (với import/qualified name phù hợp) | Không tự cho mọi module khác đang đọc module hiện tại đọc M |
| `requires transitive M;` | `module-info.java` | Module hiện tại đọc M; **module khác đọc module hiện tại cũng đọc M** theo luật JPMS | Không xuất các package nội bộ của M; không tự đưa tên kiểu vào scope source |
| `exports p;` | `module-info.java` của module khai báo package p | Cho các module đọc nó truy cập **public types** ở p | Không biến `package-private`/private thành public |
| `exports p to A;` | `module-info.java` | Chỉ cho tập module đích (ví dụ A) truy cập exported public types của p | Không mở p cho mọi module |
| `import module M;` | Một Java compilation unit: `.java` hoặc `module-info.java` phù hợp | **On-demand imports** public top-level types từ packages exported bởi M và các module đọc được **do đọc M** | **Không** thêm `requires`/`exports` vào module graph, không tạo dependency runtime mới bằng một câu import |
| `import p.Type;` | Java source | Single-type import, đặt tên `Type` trực tiếp trong source | Không tự làm module chứa p trở nên readable |
| `import p.*;` | Java source | On-demand import các kiểu accessible của một package | Không mở rộng sang các packages khác cùng module |

**Ba câu hỏi độc lập phải được trả lời đúng thứ tự:**

1. **Readability:** module biên dịch hiện tại có đọc được module định nghĩa type không?
2. **Accessibility:** package đó có được `exports` cho module hiện tại không, và type có `public`, top-level/đủ điều kiện truy cập không?
3. **Import/lookup:** simple name (ví dụ `Logger`) có nằm trong các imports, cùng package, Java implicit imports, hoặc scope khác không? Có xung đột tên không?

Sử dụng **fully qualified name** giúp tránh cần import simple name, nhưng **không bỏ qua** readability hoặc `exports`. Dùng `import module` giúp đặt simple names trong phạm vi sử dụng, nhưng **không thể truy cập `internal` packages bằng cách “import rộng”**.

### 2.1. Định nghĩa chính xác theo JLS

Một khai báo:

```java
import module M;
```

**nhập on-demand các lớp và interface top-level `public`** trong:

1. **Những package mà M xuất cho compilation unit/module đang dùng**.
2. **Những package do các module khác xuất cho compilation unit/module đang dùng**, khi current module đọc được các module khác **do đang đọc M**, theo các đường `requires transitive`.

Nếu một module trên tuyến `requires transitive` tiếp tục dùng `requires transitive` tới module khác, ảnh hưởng có thể **lan truyền đệ quy**. Nhưng import vẫn bị chặn bởi `exports`/qualified exports và khả năng đọc trong module graph thực được resolve.

**Tính on-demand:** import không eager-load mọi class, không instantiate các types, không thay runtime class loading semantics và không copy bytecode vào ứng dụng. Tên kiểu chỉ được tra cứu khi source dùng một simple name. Tương tự `import java.util.*;`, ký tự `*` không mang nghĩa “import mọi subpackage”.

## 3. Đồ thị trực giác: cạnh transitive khác cạnh thường

Giả sử có các named modules:

```text
                  requires transitive
   app.M0  ----requires---->  facade.M1  ----------------->  shared.M4
                                 |
                                 | requires (thường)
                                 v
                             internal.M5

facade.M1:
  exports facade.api;                 -> public với người đọc M1
  exports facade.friend to app.M0;    -> chỉ app.M0
  exports facade.partner to other.M;  -> không export cho app.M0

shared.M4:
  exports shared.api;

internal.M5:
  exports internal.api;
```

Trong một source của `app.M0`:

```java
import module facade.M1;
```

Giả sử app.M0 đọc facade.M1, và đã resolve graph đầy đủ, tập tên kiểu có thể nhìn qua module import như sau:

| Package | Module sở hữu | Lý do được hoặc không được nhập |
|---|---|---|
| `facade.api` | facade.M1 | **Được**: M1 exports không điều kiện |
| `facade.friend` | facade.M1 | **Được**: qualified export tới đúng app.M0 |
| `facade.partner` | facade.M1 | **Không**: chỉ exports tới other.M, không phải app.M0 |
| `shared.api` | shared.M4 | **Được**: M1 `requires transitive` M4, app.M0 đọc M4 nhờ đọc M1 |
| `internal.api` | internal.M5 | **Không tự được nhập**: M1 chỉ `requires M5`, không transitive |

**Bẫy quan trọng:** package `internal.api` của M5 có thể public/exported, nhưng **app.M0 không tự đọc M5 chỉ vì đang đọc M1**. Khi app.M0 khai báo `requires internal.M5;` riêng, nó có thể dùng exported types của M5 với import cụ thể, **nhưng `import module facade.M1;` vẫn không tự import M5 chỉ bởi dependency độc lập**.

Đây là khác biệt giữa:

- **Đọc được module M5** do app trực tiếp yêu cầu.
- **M5 được đọc *do việc đọc M1*** qua một cạnh transitive.

Chỉ trường hợp thứ hai đóng góp vào tập import ngầm từ một `import module M1;`.

### 3.1. Một cạnh transitive nữa

Nếu shared.M4 khai báo:

```java
module shared.M4 {
    requires transitive extra.M6;
    exports shared.api;
}
```

và extra.M6 `exports extra.api;`, app.M0 đọc được extra.M6 **nhờ chuỗi transitive** app.M0 → M1 → M4 → M6. Khi đó `import module facade.M1;` có thể đưa thêm kiểu public từ `extra.api` vào on-demand import.

Ngược lại, đổi cạnh M4 → M6 thành `requires extra.M6;` thông thường sẽ **dừng mở rộng ở đó**. Module `extra.M6` có thể vẫn được resolve/runtime quan sát ở nơi khác, nhưng **không được thêm vào import set chỉ vì M1**.

## 4. Ví dụ thật trong Java SE 23: `import module java.sql;`

Trong Oracle JDK 23, **module `java.sql`** chứa các package trực tiếp như `java.sql`, `javax.sql` và khai báo các dependencies:

```java
module java.sql {
    requires transitive java.logging;
    requires transitive java.transaction.xa;
    requires transitive java.xml;
    // Các exports java.sql và javax.sql được ghi trong descriptor thực.
}
```

Đây là **sơ đồ rút gọn**, không phải nội dung `module-info.java` đầy đủ của JDK. Ba cạnh transitive rất có ích vì các APIs JDBC tham chiếu các kiểu từ logging, transaction/XA hoặc XML.

Sơ đồ:

```text
                         java.sql
                /------------|--------------\
               /             |               \
 requires transitive  requires transitive  requires transitive
        |                    |                  |
        v                    v                  v
 java.logging       java.transaction.xa       java.xml
 java.util.logging  javax.transaction.xa     javax.xml.parsers
                                            javax.xml.xpath
```

Bởi vậy một câu:

```java
import module java.sql;
```

có thể khiến simple names sau được nhận diện:

| Simple name | Canonical name | Module thật sự sở hữu | Nguồn import |
|---|---|---|---|
| `Driver` | `java.sql.Driver` | `java.sql` | Export trực tiếp của java.sql |
| `DataSource` | `javax.sql.DataSource` | `java.sql` | Export trực tiếp của java.sql |
| `Logger` | `java.util.logging.Logger` | `java.logging` | java.sql `requires transitive java.logging` |
| `XAResource` | `javax.transaction.xa.XAResource` | `java.transaction.xa` | java.sql `requires transitive java.transaction.xa` |
| `DocumentBuilderFactory` | `javax.xml.parsers.DocumentBuilderFactory` | `java.xml` | java.sql `requires transitive java.xml` |
| `XPath` | `javax.xml.xpath.XPath` | `java.xml` | java.sql `requires transitive java.xml` |

### 4.1. File Java đầy đủ, không cần JDBC driver thật

Tạo file **`TransitiveSql23.java`** trong thư mục thực hành:

```java
import module java.sql;

public final class TransitiveSql23 {
    public static void main(String[] args) throws Exception {

        // Hai kiểu do java.sql trực tiếp xuất.
        Driver driver = null;
        DataSource source = null;

        // Ba kiểu do các modules requires transitive xuất.
        Logger logger = Logger.getLogger("demo.module-import");
        XAResource xa = null;
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();

        System.out.println("Driver is null: " + (driver == null));
        System.out.println("DataSource is null: " + (source == null));
        System.out.println("Logger name: " + logger.getName());
        System.out.println("XAResource is null: " + (xa == null));
        System.out.println("XML factory available: " + (factory != null));
    }
}
```

**Điều làm ví dụ đáng học:** source không có `import java.util.logging.Logger;`, `import javax.transaction.xa.XAResource;` hay `import javax.xml.parsers.DocumentBuilderFactory;`. Các tên `Logger`, `XAResource` và `DocumentBuilderFactory` là hệ quả **gián tiếp** của transitive dependencies, không phải được định nghĩa trong `java.sql`. Ví dụ không kết nối database, không đăng nhập và không cần JDBC driver ngoài JDK.

### 4.2. Chạy trong lab Java 23

Xác minh shell đang dùng **JDK 23 cho cả compiler và runtime**:

```bash
java --version
javac --version

javac --enable-preview --release 23 TransitiveSql23.java
java --enable-preview TransitiveSql23
```

Kỳ vọng:

```text
Driver is null: true
DataSource is null: true
Logger name: demo.module-import
XAResource is null: true
XML factory available: true
```

Các provider implementations của `DocumentBuilderFactory` có thể khác theo JDK/vendor; ứng dụng cần có `java.xml` trong runtime image. Nếu sử dụng custom `jlink` image hoặc cấu hình provider, test trên đúng runtime ấy.

Trên Windows PowerShell, cùng các lệnh trên dùng được khi `java`/`javac` ở `PATH`. Nếu compiler báo lỗi preview, kiểm `javac --version` thật sự là 23, flags `--enable-preview --release 23` đã có và source không bị biên dịch bởi compiler JDK khác trong IDE/Gradle.

**Tại sao cần `java --enable-preview`?** Java 23 `import module` còn là preview (JEP 476); class-file sử dụng preview có thể mang **major 67, minor 65535**. Preview class của Java 23 chỉ được chạy trên Java 23 với preview bật, **không thể** bê nguyên binary preview ấy lên Java 25/27 và bật preview ở bản mới để chạy.

### 4.3. Java 25+ — API đã chuẩn

Nếu ứng dụng có JDK 25 hoặc một release mới **còn được vendor hỗ trợ**, cùng source `TransitiveSql23.java` thường có thể biên dịch/chạy như sau:

```bash
javac TransitiveSql23.java
java TransitiveSql23
```

**Không cần `--enable-preview` cho module import** trên Java 25+. Khi chuyển từ Java 23 preview, **phải biên dịch lại source** trên JDK đích, cập nhật build scripts và chạy tests. Đừng dùng compiler JDK 25 với `--enable-preview --release 23` để cố tạo Java 23 preview bytecode — preview của mỗi release chỉ được bật trên **JDK cùng release**.

## 5. Những gì `requires transitive` KHÔNG làm

Năm điều dễ hiểu sai cần loại bỏ ngay:

1. **Không tự import static methods/fields** của các class trong module. `import module java.sql;` nhập **kiểu top-level** on-demand, không thay `import static java.lang.Math.*;`.
2. **Không mở package chưa exported**. `requires transitive M` chỉ làm readability lan truyền, không được quyền chui vào `internal` packages.
3. **Không nâng quyền truy cập thành viên**. Một public type có private/package-private members; module import không thay Java access control.
4. **Không tự import module được `requires` thường**. Đừng đi theo mọi cạnh module graph mà bỏ qua nhãn `transitive`.
5. **Không giải quyết tên trùng**. Import rộng có thể làm các `simple names` như `List`, `Element`, `Date` hoặc `Module` xung đột. Dùng single-type import hoặc fully qualified name khi cần.

Một type `public` nhưng thuộc package chỉ `opens` chứ không `exports` vẫn **không trở thành type accessible ở compile time**. `opens` thường liên quan reflective access tại runtime; đây không phải thay thế `exports`. Nếu thư viện dùng `exports p to A;`, chỉ A (và các module đích khác nếu có) đọc được kiểu public trong package ấy bằng JPMS rules.

## 6. Lab đồ thị bốn module: một cạnh transitive, một cạnh thường

Bài lab này chứng minh luật qua **project JPMS tự tạo**, không phụ thuộc thư viện ngoài JDK. Đặt tên module theo quy ước DNS, phân chia thành bốn module:

```text
                      requires
com.example.app --------------------> com.example.api
                                            |
                      requires transitive   |   requires (plain)
                         +------------------+------------------+
                         |                                     |
                         v                                     v
                com.example.types                   com.example.hidden
                 exports types                      exports hidden

App chỉ khai báo requires com.example.api.
App source chỉ dùng import module com.example.api.
```

### 6.1. Cây source file

Trong thư mục bài thực hành cá nhân (không ghi file thêm vào module knowledge), tạo:

```text
src/
  com.example.types/
    module-info.java
    com/example/types/Widget.java
  com.example.hidden/
    module-info.java
    com/example/hidden/HiddenService.java
  com.example.api/
    module-info.java
    com/example/api/ApiService.java
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

**Module A — types public (API type).**

File `src/com.example.types/module-info.java`:

```java
module com.example.types {
    exports com.example.types;
}
```

File `src/com.example.types/com/example/types/Widget.java`:

```java
package com.example.types;

public final class Widget {
    private final String label;

    public Widget(String label) {
        this.label = label;
    }

    public String label() {
        return label;
    }
}
```

**Module B — dependency implementation, chỉ requires thường.**

File `src/com.example.hidden/module-info.java`:

```java
module com.example.hidden {
    exports com.example.hidden;
}
```

File `src/com.example.hidden/com/example/hidden/HiddenService.java`:

```java
package com.example.hidden;

public final class HiddenService {
    public String marker() {
        return "internal";
    }
}
```

**Chú ý:** dù tên package là `hidden`, lab này cố ý **exports nó công khai** để tách bạch tác động của **requires thường** với tác động của **exports**. Trong một thư viện sản xuất, implementation package nội bộ thường **không cần export**. Tên folder/package không có hiệu lực kiểm soát truy cập; chỉ `module-info.java` và modifiers mới quyết định.

**Module C — façade API, chứa hai kiểu dependency.**

File `src/com.example.api/module-info.java`:

```java
module com.example.api {
    requires transitive com.example.types;
    requires com.example.hidden;

    exports com.example.api;
}
```

File `src/com.example.api/com/example/api/ApiService.java`:

```java
package com.example.api;

import com.example.hidden.HiddenService;

public final class ApiService {
    public String status() {
        return "api:" + new HiddenService().marker();
    }
}
```

**Module D — ứng dụng chỉ require façade.**

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.api;
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import module com.example.api;

public final class Main {
    public static void main(String[] args) {
        ApiService service = new ApiService();
        Widget widget = new Widget("ok");

        System.out.println(service.status());
        System.out.println(widget.label());

        // THỬ LỖI: bỏ comment ở dòng dưới:
        // HiddenService hidden = new HiddenService();
    }
}
```

**Vì sao `Widget` dùng được?** `Widget` là public top-level type ở package `com.example.types` do `com.example.types` export; `com.example.api` yêu cầu `com.example.types` bằng `requires transitive`, và app đọc `com.example.api`. Vì vậy `import module com.example.api;` nhập cả `ApiService` (trực tiếp) lẫn `Widget` (gián tiếp).

**Vì sao `HiddenService` không được nhập?** `com.example.api` chỉ dùng `requires com.example.hidden` thường. App không tự đọc module này nhờ đọc com.example.api; `import module com.example.api;` không khiến simple name `HiddenService` hiện diện.

### 6.2. Biên dịch và chạy trên JDK 23 (preview)

Trên JDK 23, kiểm tra phiên bản trước:

```bash
java --version
javac --version

javac --enable-preview --release 23 \
    --module-source-path src \
    -d out \
    -m com.example.types,com.example.hidden,com.example.api,com.example.app

java --enable-preview \
    --module-path out \
    -m com.example.app/com.example.app.Main
```

Windows PowerShell, viết mỗi lệnh một dòng (không dùng dấu `\` của POSIX shell):

```powershell
javac --enable-preview --release 23 --module-source-path src -d out -m com.example.types,com.example.hidden,com.example.api,com.example.app
java --enable-preview --module-path out -m com.example.app/com.example.app.Main
```

Kết quả dự kiến:

```text
api:internal
ok
```

Với multi-module compilation bằng `-m`, `javac` tìm từng module trong `--module-source-path src`. Không cần một dependency manager chỉ để chạy lab này; ở dự án thật, Maven/Gradle vẫn có nhiệm vụ quản lý dependencies, module path, plugin/compiler/test JVM.

Nếu dòng lệnh báo `module not found`, kiểm cây folder khớp tên module, đúng `module-info.java`, mọi modules cùng được biên dịch và source nằm đúng đường `src/<module-name>/...`. Nếu `javac` báo preview, kiểm compiler JDK23 và flags; nếu runtime báo preview class, kiểm `java --enable-preview` và đúng JVM23.

### 6.3. Chạy trên JDK 25+ đã chuẩn hóa

Trên JDK 25 hoặc release mới có hỗ trợ `import module` chuẩn, biên dịch lại **source**:

```bash
javac --module-source-path src \
    -d out25 \
    -m com.example.types,com.example.hidden,com.example.api,com.example.app

java --module-path out25 \
    -m com.example.app/com.example.app.Main
```

Không dùng `--enable-preview` cho riêng module imports trên JDK25+, và không dùng các class-files `67.65535` từ build Java23 preview. JDK mới có thể có các thay đổi riêng ở compiler/modules, vì thế **rebuild và chạy lại regression suite**, không coi cùng source đồng nghĩa binary preview cũ sẽ tự hợp lệ.

## 7. Ba negative tests cho `requires`, `requires transitive` và `exports`

Trong thư mục lab, hãy thực hiện từng thí nghiệm một, sau đó **khôi phục file gốc**. Không cần thay một số `-XX` runtime flags nào để giải quyết lỗi compile-time module graph.

### 7.1. Thí nghiệm A: đổi transitive thành requires thường

Trong `src/com.example.api/module-info.java` đổi:

```diff
-requires transitive com.example.types;
+requires com.example.types;
```

Build lại từ source với cùng lệnh ở mục 6.2 hoặc 6.3. Khi app chỉ có `requires com.example.api;` và chỉ `import module com.example.api;`, **`Widget` không được nhập từ types nữa**, và app cũng không tự có readability tới types nhờ façade.

Lỗi thường có nội dung tương tự:

```text
cannot find symbol
  symbol: class Widget
```

**Cách sửa tốt nhất khi types thuộc public API của façade:** giữ `requires transitive com.example.types;`. Nếu types chỉ là chi tiết nội bộ, giữ `requires` thường và **đừng thiết kế source của app sử dụng Widget nhờ façade**; app muốn dùng trực tiếp thì tự khai báo `requires com.example.types;` và import phù hợp.

**Không chọn `requires transitive` chỉ để một file ít dòng import hơn**: nó công bố dependency được truyền sang người dùng API của module, là một phần của hợp đồng module graph.

### 7.2. Thí nghiệm B: thêm requires thường cho module hidden từ app

Giữ `com.example.api` như ban đầu. Trong `com.example.app/module-info.java` thêm:

```java
module com.example.app {
    requires com.example.api;
    requires com.example.hidden;
}
```

**Điều mới:** app giờ có thể dùng `com.example.hidden.HiddenService` nếu package vẫn được export. Nhưng **không vì thế mà `import module com.example.api;` nhập tên `HiddenService`**. Muốn dùng simple name, phải có một import thích hợp:

```java
import com.example.hidden.HiddenService;
// Hoặc trên JDK hỗ trợ:
import module com.example.hidden;
```

Hoặc viết tên đầy đủ ở nơi sử dụng:

```java
com.example.hidden.HiddenService hidden =
        new com.example.hidden.HiddenService();
```

**Giải thích:** app đọc hidden do **requires riêng của app**, không phải **do đọc api**. Quy tắc module import không được mở rộng tùy tiện thành “mọi module app đọc được đều có tên kiểu được import bởi `import module api`”.

### 7.3. Thí nghiệm C: module không export package

Khôi phục module graph ban đầu, nhưng bỏ dòng:

```java
exports com.example.types;
```

khỏi `module-info.java` của `com.example.types`. Giữ `requires transitive com.example.types;` ở api. App vẫn đọc module types, **nhưng `Widget` không còn accessible** qua `import module api` bởi package không được export.

Tương tự, nếu đổi thành qualified export chỉ cho một module khác:

```java
exports com.example.types to com.example.other;
```

và app không phải một trong các module được export tới, `Widget` vẫn không phải accessible type của app. Ví dụ này mang tính sơ đồ: `com.example.other` phải tồn tại hoặc compiler có thể cảnh báo target module không tìm thấy khi thực hành.

**Kết luận ba phép thử:**

| Điều kiện | `Widget` từ app qua `import module api`? | Lý do |
|---|---|---|
| `api requires transitive types`; `types exports package` | **Có** | Readability + export + on-demand import |
| `api requires types` thường; `types exports package` | **Không** | Không có transitive readability qua api |
| `api requires transitive types`; `types không exports package` | **Không** | Readability có, accessibility không |
| `api requires transitive types`; `types exports ... to app` | **Có**, nếu app nằm đúng qualified export targets | Export cho đúng module đích |
| app `requires hidden` riêng nhưng chỉ `import module api` | **Không tự nhập `HiddenService`** | Readability riêng không đồng nghĩa import từ api |

## 8. Qualified exports và hai loại giới hạn

Một ví dụ chuẩn trong JLS JDK 23 giả sử compilation unit ở `M0` có:

```java
import module M1;
```

với các module descriptors:

```java
module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}

module M4 {
    exports p10;
}

module M5 {
    exports p11;
}
```

Các declarations trên là **sơ đồ riêng từng file `module-info.java`**, không phải nhiều `module` blocks trong một file Java thật.

**Tập type on-demand được import vào M0:**

- `p1`: **có**, M1 exports công khai.
- `p2`: **có**, M1 exports đặc biệt tới **M0**.
- `p3`: **không**, chỉ xuất tới M3.
- `p10`: **có**, M1 `requires transitive M4` và M4 exports p10.
- `p11`: **không**, M1 chỉ `requires M5` bình thường.

Đây là bài mẫu **rất sát định nghĩa JLS §7.5.5**. Để quyết định type nào có thể dùng bằng simple name, ngoài packages còn phải kiểm **type public**, top-level, không bị một declaration khác shadow và không gây ambiguous import.

### 8.1. `opens` không thay `exports`

```java
module com.example.types {
    opens com.example.types;
}
```

`opens` có tác động đến deep reflection tùy điều kiện, **không** tạo quyền compile-time truy cập public types của package như `exports`. Một module import **không** được quyền khai thác `opens` để đưa các kiểu chưa exported vào source.

### 8.2. `exports ... to` là hợp đồng với đúng module name

Nếu module app được đổi từ `com.example.app` sang `com.example.client`, một qualified export `exports p to com.example.app;` **không tự áp dụng** cho module name mới. Tên module trong `module-info.java` là một phần hợp đồng; đổi tên module có thể làm ứng dụng không truy cập được kiểu dù source `import module ...;` vẫn y hệt.

Với ứng dụng trong **unnamed module** trên class path, qualified exports tới một named module cụ thể cũng **không mặc nhiên mở cho unnamed module**. Đừng phát biểu rằng “mọi `import module M` đều lấy hết qualified exports” — thực tế phải xét *current module*.

## 9. Name ambiguity: transitive import cũng là on-demand import

Khi một module xuất nhiều packages (hoặc import thêm các exports transitively), các tên kiểu giống nhau có thể va chạm. Lấy ví dụ kinh điển:

```java
import module java.base;
import module java.desktop;

// Không thể tự động xác định List là java.util.List hay java.awt.List.
public final class Lists23 {
    List list;
}
```

Cả `java.base` và `java.desktop` có public type tên đơn `List`. Khi chỉ viết `List`, compiler có thể báo **reference to List is ambiguous**.

**Cách sửa ổn định nhất** là single-type import:

```java
import module java.base;
import module java.desktop;
import java.util.List;

public final class Lists23 {
    List<String> data = List.of("a", "b");
    java.awt.List awtList; // Tên đầy đủ, không bắt buộc tạo instance.
}
```

Single-type import `java.util.List` giải quyết sự nhập nhằng của `List`; `java.awt.List` vẫn có thể dùng bằng canonical name. Nếu source không cần AWT, đơn giản **đừng import `java.desktop`**: module imports rộng thường không phù hợp với library có API surface nhỏ và cần readability rõ ràng.

### 9.1. Một module import duy nhất cũng có thể nhập tên trùng

`java.desktop` tự export cả `javax.swing.text.Element` và `javax.swing.text.html.parser.Element`. Vì thế:

```java
import module java.desktop;

class AmbiguousElement23 {
    Element element;
}
```

có thể bị ambiguous dù chỉ có **một** module import. Tên package cụ thể hoặc single-type import sẽ giúp rõ ràng; không cần sửa `requires transitive` cho chuyện xung đột tên kiểu.

### 9.2. Khác biệt JDK 23 và JDK 24 ở độ ưu tiên imports

Theo JEP 494, Java 24 bổ sung quy tắc **type-import-on-demand declarations shadow module import declarations** khi cùng một simple type name. Quy tắc ấy tiếp tục áp dụng trong bản final Java 25.

**Đừng áp dụng nguyên thứ tự ưu tiên on-demand của JDK 24/25 cho bản preview JDK 23** mà không đọc JLS preview tương ứng. Một **single-type import** hoặc **fully qualified name** là cách rõ ràng, dễ bảo trì trên các version khi tránh xung đột tên. Trong một migration test, hãy compile bằng **đúng JDK target** và test cả ambiguous cases.

## 10. Trường hợp đặc biệt `java.se`: bản 23 khác bản 24+

`java.se` là **aggregator module**: nó không trực tiếp export một package riêng, nhưng `requires transitive` nhiều Java SE modules. Vì thế về nguyên tắc `import module java.se;` là cách lấy types từ các modules đó khi `java.se` thực sự readable/resolved.

**Tuy nhiên có một thay đổi lịch sử quan trọng:**

- **JDK 23:** `java.se` **chưa có `requires transitive java.base;`**. Không được tuyên bố `import module java.se;` trong JDK 23 là cách bảo đảm nhập **mọi Java SE package, gồm `java.util`**.
- **JDK 24 — JEP 494:** JPMS cho phép `requires transitive java.base;`, và `java.se` được cập nhật để dùng nó.
- **JDK 25+ — JEP 511 final:** `import module java.se;` có thể nhập toàn bộ Java SE API thông qua transitive graph khi module `java.se` được resolve.

Ví dụ dùng từ JDK 25+:

```java
import module java.se;

public class AllSe {
    List<String> names = List.of("java", "modules");

    public static void main(String[] args) {
        System.out.println(new AllSe().names);
    }
}
```

Với một chương trình class path/unnamed module, cần bảo đảm aggregator module có trong resolved module graph:

```bash
javac --add-modules java.se AllSe.java
java --add-modules java.se AllSe
```

**Cẩn trọng:** `java.se` không nằm trong default root module set của unnamed module trên một số configuration, nên `--add-modules java.se` có ý nghĩa; đây không phải preview flag. Nếu không có module trong custom runtime image, không thể giải quyết bằng cách thêm option vào command line khi image không chứa module ấy.

Trong phần lớn ứng dụng lớn, việc nhập **toàn bộ Java SE** làm simple-name space rất rộng và dễ ambiguous. `import module java.sql;` hoặc các single-type imports có chủ đích thường dễ review hơn; chọn cách nhập phù hợp quy ước dự án.

## 11. Quy trình suy luận và đánh giá source code thật

Khi thấy `import module M;` trong một pull request, đừng vội mở rộng sang danh sách tất cả packages xuất hiện trong dependency tree. Hãy làm theo thuật toán có căn cứ:

**Bước 1 — Xác định compilation unit và current module.**

- Source thuộc một **named module** thì xem `module-info.java` của nó.
- Source thông thường trên class path thuộc **unnamed module**, có root module resolution riêng.
- Nếu dùng module import trong `module-info.java`, chính descriptor cũng là compilation unit; áp dụng quy tắc readability/exports cho module đang khai báo.
- Kiểm JDK feature release: **23 preview**, **24 preview**, **25+ final**.

**Bước 2 — Xác minh M có thể đọc được.**

- Named module thường cần `requires M;`, hoặc đọc M do một `requires transitive` chain khác; JPMS resolution phải thành công.
- `import module M;` **không thay thế** `requires M;` trong module descriptor.
- Unnamed module cần M là một **resolved/readable module**; có thể cần `--add-modules`, ví dụ aggregator `java.se`.

**Bước 3 — Lấy exported packages của M.**

Chỉ lấy các packages M `exports` công khai hoặc `exports ... to <current-module>`. Với mỗi package, chỉ các accessible `public top-level class/interface types` mới có thể được dùng qua on-demand import.

**Bước 4 — Đi theo các cạnh `requires transitive`.**

Đối với các modules được current module đọc **do đọc M**, tiếp tục đi theo edges transitive, không đi theo các cạnh `requires` thường để tự động nhập thêm packages. Mỗi module liên quan vẫn phải được resolve và các exported packages vẫn được lọc theo module đích.

**Bước 5 — Trả về tập tên kiểu *có thể* được nhập.**

Lúc dùng `SimpleName`, compiler còn thực hiện quy tắc scope, shadowing, ambiguity và accessibility. Nói “imported on demand” không đồng nghĩa mọi simple name dùng được không điều kiện.

**Bước 6 — Kiểm build và hành vi thực.**

Build trên **đúng JDK**; test named/unnamed module setups, custom runtime images, module path, preview migration, conflicts và class-file versions.

### 11.1. Bảng quyết định ba tầng

| Readable? | Package exported cho app? | `import module M` có đưa SimpleName vào tập imports? |
|---|---|---|
| Không | Dù `exports p;` | **Không** — trước hết cần readability |
| Có, trực tiếp ở M | Có | **Có**, nếu type public/top-level và không bị luật scope ngăn |
| Có, qua chain `requires transitive` từ M | Có | **Có**, theo luật indirect exports |
| Có, chỉ do app `requires M5` riêng | Có | **Không tự động từ một `import module M` không liên quan** |
| Có | `exports p to Other`, không tới app | **Không** — qualified export chặn |
| Có | Không export, chỉ `opens p` | **Không** — reflective opens không phải compile-time export |
| Có | Export public package nhưng type package-private | **Không** — type chưa đủ accessibility |

### 11.2. Công cụ xem module graph

Dùng trên JDK đang có (đường dẫn được dùng ở terminal phải đúng runtime thực):

```bash
java --list-modules
java --describe-module java.sql
java --describe-module java.logging
java --describe-module java.xml
java --describe-module java.transaction.xa
```

Kết quả `--describe-module` có thể cho `requires transitive java.logging`, `requires transitive java.xml`, `requires transitive java.transaction.xa` và các exported packages. Đây là phép kiểm **descriptor thực**, tốt hơn suy từ tên JAR hoặc một sơ đồ cũ.

Nếu quan tâm việc resolve module khi khởi động:

```bash
java --show-module-resolution \
    --enable-preview TransitiveSql23
```

Dòng trên dành cho **JDK23 lab** với `TransitiveSql23.class` đã compile như mục 4. Output debug không cần giống byte-for-byte giữa vendors. Với JDK25+ chạy source được build lại, bỏ `--enable-preview`. Lệnh `java --show-module-resolution` cho biết module resolution ở runtime, **không trực tiếp liệt kê mọi simple name compiler đã import**.

Với named modules của lab:

```bash
java --describe-module com.example.api \
    --module-path out
```

Tùy launcher, có thể đặt `--module-path out` trước `--describe-module com.example.api` cho rõ:

```bash
java --module-path out --describe-module com.example.api
```

Xem output: `requires transitive com.example.types` và `requires com.example.hidden`. Nếu transitive edge không có trong descriptor thực, compiler không có lý do để lan truyền types như dự kiến.

## 12. Thiết kế API: khi nào dùng `requires transitive`?

Không nên coi `requires transitive` là “chế độ import mọi thứ” để giảm vài dòng source. Nó là cách **công bố dependency có tính lan truyền** trong module contract.

### 12.1. Khi API công khai trực tiếp sử dụng kiểu từ module khác

Ví dụ một façade khai báo:

```java
package com.example.api;

import com.example.types.Widget;

public interface WidgetFactory {
    Widget create(String label);
}
```

Nếu `com.example.api` định nghĩa public method trả về `Widget` từ `com.example.types`, consumers đọc API này thường cần type `Widget` để compile/use chữ ký công khai. Khi đó:

```java
module com.example.api {
    requires transitive com.example.types;
    exports com.example.api;
}
```

là một thiết kế tự nhiên. Người dùng:

```java
module com.example.app {
    requires com.example.api;
}
```

đọc được `com.example.types` theo luật JPMS và `import module com.example.api;` còn cho các simple names exported transitively xuất hiện on-demand.

### 12.2. Khi dependency chỉ là implementation detail

Nếu module service chỉ dùng `com.example.hidden.HiddenService` trong thân method, không có public API signature hay contract phụ thuộc kiểu của module hidden, thông thường:

```java
module com.example.api {
    requires com.example.hidden;
    exports com.example.api;
}
```

là ràng buộc gọn và đúng ý hơn. **Đừng biến hidden thành transitive** chỉ để consumers nhận thêm simple names; thay đổi như thế tăng diện tích API surface, số khả năng xung đột tên và nghĩa vụ tương thích.

**Quy tắc thực hành:** xem các public/protected API signatures, generic types, thrown types, records và annotations có public visibility để quyết định module nào là **public dependency**. Nếu module chỉ dùng nội bộ để parse config, logging nội bộ hay lưu cache, `requires` thường có thể phù hợp hơn.

### 12.3. Tính tương thích khi đổi module descriptor

| Thay đổi | Tác động có thể xảy ra |
|---|---|
| `requires` → `requires transitive` | Mở rộng readability cho consumers; `import module façade` có thể đem vào nhiều simple names hơn, gây ambiguity |
| `requires transitive` → `requires` | Consumers mất indirect readability; source dùng types nhờ import rộng có thể không compile |
| Bỏ `exports p;` | Types trong p trở nên inaccessible với external named modules, có thể là breaking change |
| `exports p;` → `exports p to A;` | Những consumers không phải A mất quyền truy cập |
| Thêm một `requires transitive X` mới | Tập types on-demand được nhập có thể rộng ra, có thể tạo xung đột tên mới |
| Nâng JDK thay đổi `java.se` graph | Một `import module java.se` có thể import thêm types (JDK 24+ có `java.base` transitive) |
| Nâng từ JDK23 preview lên JDK25 final | Cần rebuild source, kiểm syntax/precedence và toàn bộ dependencies/agents |

Do đó cùng một `import module M;` có thể có **tập kiểu được nhập khác nhau khi module descriptor của M đổi**. Đây là trade-off giữa code ngắn và tác động không hiển nhiên của dependency versions. Trong thư viện public, ưu tiên imports tường minh cho các tên dễ xung đột hoặc API compatibility quan trọng.

## 13. Maven, Gradle, IDE và runtime images

### 13.1. Compiler/toolchain là điều kiện tiên quyết

| Môi trường | Điều cần kiểm |
|---|---|
| Terminal | `java --version`, `javac --version`, đúng JDK trên PATH |
| IntelliJ/Eclipse/VS Code | Project SDK/compiler JDK, preview flags của JDK23, module path, IDE build engine |
| Maven | Maven process JVM có thể khác **Compiler JDK Toolchain**; cần đưa `--enable-preview` vào compiler/test khi target23 |
| Gradle | Gradle daemon có thể chạy JDK khác Java toolchain; cần `options.compilerArgs`/task JVM flags phù hợp trong lab23 |
| Production JDK25+ | Dùng release có hỗ trợ module imports final, không còn preview flag chỉ vì module import |
| `jlink` image | Các module thực sự có trong custom image, exports/readability, đủ dependencies runtime |

Ví dụ ý tưởng cấu hình Maven compiler cho **Java 23 lab**, không phải POM hoàn chỉnh:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
</properties>
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version><!-- Dùng bản đang được tổ chức hỗ trợ --></version>
            <configuration>
                <release>23</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Đây là sơ đồ chứ chưa phải POM chạy ngay** vì trường `<version>` là placeholder. Điểm chính là phải chọn compiler JDK23 thật và enable preview ở **compile, test và run** khi source sử dụng module imports preview. Khi nâng JDK25+, loại cấu hình preview dành riêng cho module imports và compile với release mới phù hợp.

Với Gradle Java project (Kotlin DSL) dùng Java23 toolchain trong lab:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(23))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(23)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}
```

Đây là **mảnh cấu hình cho project đã áp dụng Java plugin**, không tự định nghĩa test engine/dependencies, module source paths hoặc `mainModule`. Khi dùng multi-module JPMS thật, plugin phải chuyển chính xác `--module-path`, `--module-source-path`, test module flags và dependencies. Không dùng build success của compiler như bảo đảm mọi test JVM đã bật preview.

### 13.2. Không nhầm Java module với Maven/Gradle module

- **JPMS module** có descriptor `module-info.java` và `requires transitive`.
- **Maven module** thường là một thành phần trong multi-module reactor, không mặc nhiên tương ứng với JPMS module.
- **Gradle subproject** là đơn vị build; cũng không tự tạo hoặc chỉnh `module-info.java`.
- Một JAR trên class path thuộc unnamed module, còn JAR trên module path có thể là named/automatic module tùy metadata.
- Dependency của Maven/Gradle không mặc định trở thành `requires transitive` trong Java module descriptor.

Nếu dependency tree cho thấy `com.example.hidden` là transitive dependency của Maven, từ “transitive” ở Maven **không có cùng nghĩa** với từ khóa Java `requires transitive`. Java compiler dùng **JPMS descriptor/readability**, không suy luật module import từ dependency graph quản lý bằng Maven.

### 13.3. Runtime image và module resolution

Một custom `jlink` runtime chỉ chứa những modules đã link. Nếu source có `import module java.sql;` nhưng image triển khai thiếu `java.sql`/`java.xml`/`java.logging` cần thiết, chương trình không thể chạy bình thường bằng cách “import” thêm. Khi nâng JDK hoặc relink image:

1. Xác minh `java --list-modules` trong **image/bin/java** thực.
2. Bảo đảm named modules và required transitive modules đã được resolve.
3. Test behavior của API gọi thật: DB drivers, XML parser, logger/security providers.
4. Đừng suy rằng compiler imports tương đương tính năng runtime được khởi tạo.
5. Lưu JDK vendor/full build và image digest; cập nhật/relink image khi có bản vá.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đúng |
|---|---|---|
| `'module' is a preview feature and is disabled by default` trên JDK23 | Thiếu `--enable-preview --release 23` | Bật preview ở compiler JDK23, test JVM và runtime cùng JDK23 |
| `preview features are only supported for release 23` | Dùng compiler khác target `--release` hoặc sai cờ | Kiểm `javac --version`, compiler target trùng feature release khi bật preview |
| `module com.example.api not found` | Module path/source path thiếu output hoặc module descriptor | Kiểm `--module-source-path`, module output, `-m`/`-p` |
| `package ... is not visible` | Module không readable hoặc package chưa exported | Sửa `requires`/`exports` phù hợp, không dùng import để vượt JPMS |
| `cannot find symbol: Widget` sau đổi transitive | `requires transitive types` thành `requires types` | Khôi phục transitive khi type là public contract, hoặc app requires/import trực tiếp |
| `HiddenService` không có simple name | `requires hidden` thường không lan từ façade | App tự `requires` và `import` hidden nếu đúng thiết kế |
| `List is ambiguous` | `java.util.List` và `java.awt.List` cùng on-demand imports | Thêm `import java.util.List;`, dùng FQCN, hoặc thu hẹp import |
| Type trong `exports p to A` không xuất hiện ở B | Qualified export không đến B | Xem tên named module hiện tại và descriptor |
| Package chỉ `opens` | Reflection được phép nhưng source vẫn không thể dùng type | Cần `exports` cho compile-time API; không dùng `opens` để chữa |
| `import module java.se` không thấy `java.util.List` trên JDK23 | Trước JDK24 chưa có `java.se requires transitive java.base` | Dùng `import module java.base;` hoặc imports cụ thể; khi nâng JDK24+ kiểm lại |
| `module java.se not found/not read` trong unnamed module | `java.se` chưa resolved root hoặc không nằm trong runtime | Thử `--add-modules java.se` khi module tồn tại; kiểm JDK image |
| Class file preview 67.65535 không load trên JDK25 | Preview bytecode bound đúng JDK23 | Recompile source trên JDK25+ không preview cho module imports |
| Mã compile trên class path nhưng fail ở module path | Named module có readability/exports khác unnamed | Kiểm `module-info.java` và module path, không suy từ class path |
| Một library nâng version bỗng tạo tên nhập nhằng | Module import nhận thêm indirect exports sau descriptor change | Dùng single-type imports/FQCN và test source compatibility |
| Static helper method không tìm thấy | Module import chỉ nhập top-level types | Dùng `import static` hoặc gọi qua tên class |
| `--add-modules` dùng được khi module đã có | Nếu module không nằm trong image, flag không thể tạo ra module | Rebuild runtime image với module cần thiết |

**Không chữa lỗi visibility bằng cách thêm `--add-opens` tùy tiện**, vì `--add-opens` phục vụ reflective access, không làm `import module` tự truy cập package chưa exported. Các tùy chọn `--add-exports` là ngoại lệ mạnh về encapsulation và không nên là giải pháp thường xuyên thay cho thiết kế exports đúng.

## 15. Bài tập tự đánh giá (có đáp án)

### Bài 1 — Nhìn graph và tính import set

Cho M0 đọc M1, M1 `exports p1; requires transitive M4; requires M5;`, M4 `exports p4;`, M5 `exports p5;`. Khi M0 dùng `import module M1;`, các packages nào được nhập?

**Đáp án:** `p1` và `p4`, không có `p5`. M5 chỉ được M1 require thông thường, không lan readability từ M1 sang M0.

### Bài 2 — Qualified export

M1 còn `exports p2 to M0; exports p3 to M3;`. M0 import M1, `p2` và `p3` thế nào?

**Đáp án:** `p2` được nhập vì export dành cho M0; `p3` không được nhập vì chỉ dành cho M3. Đều phải là accessible public top-level types.

### Bài 3 — Thêm direct requires

M0 tự thêm `requires M5;`. Khi chỉ `import module M1;`, `p5` có tự nhập không?

**Đáp án:** **Không tự nhập** từ M1. M0 đọc M5 nhờ requires độc lập, nhưng để dùng simple names ở p5 cần `import module M5;`, `import p5.Type;` hoặc package import thích hợp.

### Bài 4 — Hai loại “transitive”

Một POM Maven kéo module `lib-B` như transitive dependency. Điều này có làm `import module lib-A;` tự nhập types từ lib-B không?

**Đáp án:** không thể suy như vậy. Cần named JPMS modules, `module-info.java`, `requires transitive lib-B` và `exports`/readability/accessibility đúng. Maven dependency resolution không thay các quy tắc Java compiler.

### Bài 5 — Java SQL và indirect exports

Vì sao `import module java.sql;` có thể cho phép `Logger` và `XPath`? Chúng thuộc module nào?

**Đáp án:** `java.sql` requires transitive `java.logging` và `java.xml`. `Logger` do `java.logging` export; `XPath` do `java.xml` export.

### Bài 6 — Ranh giới package

Một module `requires transitive lib.internal`, lib.internal chỉ có `opens p;`. Có import được `p.Secret` bằng simple name từ façade không?

**Đáp án:** **Không**, vì package chưa exported và type cần đủ public/accessibility; `opens` phục vụ reflection chứ không thay `exports`.

### Bài 7 — Name collision

Source có `import module java.base; import module java.desktop; List<?> xs;`. Tại sao không compile và sửa ra sao?

**Đáp án:** `java.util.List` và `java.awt.List` cùng tên. Thêm `import java.util.List;` hoặc viết `java.util.List<?> xs;`, cân nhắc bỏ import module rộng.

### Bài 8 — Aggregator java.se theo phiên bản

Trên JDK23, dùng `import module java.se;` nhưng `List` không nhập như dự kiến. Vì sao ví dụ Java25+ có thể khác?

**Đáp án:** từ JDK24 `java.se` đã `requires transitive java.base`, còn JDK23 chưa có; cần `java.base` import riêng ở JDK23 và `--add-modules java.se` nếu aggregator chưa resolved. JDK25 module imports final.

### Bài 9 — Preview và migration

Lab JDK23 compile bằng `--enable-preview --release 23`. Có thể đưa file `67.65535` lên JVM27 chỉ với `--enable-preview` không?

**Đáp án:** **Không**. Class-file preview phải đúng JDK release của nó; biên dịch lại source bằng JDK27 (module imports đã final), chọn Java target và chạy tests.

### Bài 10 — Đổi public API contract

Tại sao thư viện công bố public method `Widget create()` lại thường dùng `requires transitive com.example.types;` thay `requires`?

**Đáp án:** type `Widget` xuất hiện trong public API signature; consumers cần đọc module định nghĩa type. `requires transitive` phản ánh public dependency và giúp `import module façade` nhập type cần thiết.

### Bài 11 — Module import có mở package nội bộ không?

M1 requires transitive M4, nhưng M4 có `internal.impl.Hidden` package-private và không exports internal.impl. Dùng `import module M1;` có nhìn thấy Hidden không?

**Đáp án:** không. Readability, exports và public top-level access là điều kiện độc lập.

### Bài 12 — Tự viết thêm negative test

Từ lab mục 6, hãy làm `Widget` mất khả năng truy cập bằng hai cách khác nhau, rồi khôi phục.

**Đáp án:** (1) chuyển `requires transitive com.example.types` thành `requires com.example.types`; (2) bỏ `exports com.example.types;` khỏi descriptor của module types. Hai lỗi khác nguyên nhân nhưng đều làm `Widget` không dùng được từ app.

## 16. Checklist khi chọn module import trong dự án

- [ ] Biết `requires transitive` ổn định từ Java 9; `import module` preview JDK23/24, **final từ JDK25**.
- [ ] Biết một module import là **on-demand type import**, không phải `requires`/classpath extension.
- [ ] Có bảng current module, module being imported và actual resolved module graph.
- [ ] Kiểm direct exported packages và qualified exports đến **đúng current module**.
- [ ] Đi theo **transitive dependencies**, không nhầm với plain `requires`.
- [ ] Không tự nhập module được app `requires` riêng qua một import module façade không liên quan.
- [ ] Chỉ coi accessible **public top-level types** là ứng viên import.
- [ ] Biết `opens` không thay `exports` và FQCN không bypass JPMS.
- [ ] Biết `java.sql` exposes `java.logging`, `java.transaction.xa`, `java.xml` transitively.
- [ ] Không dùng mô hình `java.se` sau JDK24 để mô tả `java.se` của JDK23.
- [ ] Phân biệt compiler/module readability với Maven/Gradle dependency transitivity.
- [ ] Kiểm conflict simple names, sử dụng single-type import khi cần.
- [ ] Test named và unnamed modules nếu dự án hỗ trợ cả hai.
- [ ] Kiểm source JDK23 preview có `--enable-preview --release 23` ở compile, preview ở run.
- [ ] Port/recompile khi chuyển sang JDK25+, bỏ preview flag chỉ dùng cho module imports.
- [ ] Kiểm APIs được module graph công khai trước khi đổi `requires` ↔ `requires transitive`.
- [ ] Test build, runtime images, dependencies và CI trên JDK thực còn được vendor hỗ trợ.
- [ ] Có rollback khi thay đổi module descriptors, public exports hoặc nâng JDK.

## 17. Nguồn chính thức và tài liệu còn hiệu lực

1. [Oracle JDK23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — cú pháp preview, kiểu được nhập và ví dụ `java.sql`.
2. [Oracle JDK23 — JLS Addendum, Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/docs/specs/module-import-declarations-jls.html) — **§7.5.5**, ví dụ chuẩn M0/M1/M4/M5, qualified exports và lỗi ambiguous imports.
3. [OpenJDK — JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — Java23 preview, mục tiêu thiết kế.
4. [OpenJDK — JEP 494: Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — JDK24 cập nhật type-on-demand precedence và `java.se requires transitive java.base`.
5. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — chuẩn hóa tại JDK25.
6. [Oracle JDK26 — Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html) — hướng dẫn hiện hành về imported types, `java.sql`, `java.se`, name ambiguity.
7. [Oracle JDK26 — Java Language Specification §7.5.5](https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.5.5) — định nghĩa import của current Java language.
8. [Oracle JDK23 — Module `java.sql`](https://docs.oracle.com/en/java/javase/23/docs/api/java.sql/module-summary.html) — exported/indirect exported packages và requires transitive tới logging/XA/XML.
9. [Oracle JDK23 — Package `java.lang.module`](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/module/package-summary.html) — module resolution, root modules và transitive dependencies.
10. [Oracle JDK23 — Preview Language Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html) — flags đúng JDK23 và giới hạn binary preview.
11. [Oracle JDK23 — `javac` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html) — `--release`, `--enable-preview`, module compilation.
12. [Oracle JDK23 — `java` Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/java.html) — `--module-path`, `--show-module-resolution`, `--describe-module`.
13. [Oracle JDK24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — riêng `java.se` thay đổi transitive tới `java.base`.
14. [Oracle JDK27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — xác nhận trạng thái preview 23/24 và final JDK25 trong các release sau.
15. [Oracle JDK25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — mốc chuẩn hóa JEP511 và khác biệt JEP494.

**Kết luận:** `import module M;` lấy **public top-level types** từ các **exported packages của M** và từ **các modules đọc được do M yêu cầu transitive**, **không** từ mọi `requires` thường. `requires transitive` quyết định sự lan truyền readability; `exports` quyết định khả năng truy cập; `import module` quyết định các simple names có thể được tra cứu. Ba cơ chế đó phải đúng **đồng thời**, và trạng thái Java23 preview phải được tách khỏi API đã chuẩn hóa từ Java25.
