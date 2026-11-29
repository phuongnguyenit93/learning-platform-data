# Cú pháp import module và phạm vi tên được nhập

> **Chương: Import module — Java 23.** Cơ chế **Module Import Declarations** cho phép viết `import module M;` để đưa **các kiểu công khai, truy cập được** từ các package do module `M` xuất ra (và một số module phụ thuộc **transitive**) vào **phạm vi tìm tên của đúng compilation unit**. Tính năng bắt đầu ở **JDK 23 qua JEP 476 (first preview)**, tiếp tục ở **JDK 24 qua JEP 494 (second preview)** và **đã chính thức trong JDK 25 qua JEP 511**. Bài học này dùng Java 23 để giải thích xuất xứ, nhưng hướng triển khai hiện hành là **JDK 25 LTS hoặc JDK được bảo trì với API ngôn ngữ đã final**; không sao chép cờ preview Java 23 vào production mới. Tài liệu đối chiếu theo **Java Language Specification (JLS) §7.5.5, §6.3, §6.4** và hướng dẫn Oracle JDK 25.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài, người học sẽ:

1. Viết đúng cú pháp **`import module M;`**, hiểu khi nào dùng trên JDK 23 (preview) và JDK 25+ (final).
2. Phân biệt **module name**, **package name**, **type name** và **static member**.
3. Xác định chính xác **tập hợp kiểu được nhập**: các **public top-level classes/interfaces** thuộc package **exported tới module đang biên dịch**, cộng các package xuất ra từ **những module được đọc do quan hệ transitive qua M**.
4. Hiểu **on-demand import** không có nghĩa mọi class đều được eagerly load hay tất cả tên đều không nhập nhằng.
5. Nắm **phạm vi**: một compilation unit, bao gồm các khai báo type/module và annotation hợp lệ, **không tự lan sang các file Java khác**.
6. Dự đoán cách xử lý **shadowing/ambiguity** của `import module` khi kết hợp `import java.util.List;` hoặc `import java.util.*;` trên JDK 25.
7. Phân biệt `import module` với **`requires`, `requires transitive`, `exports`, `opens` và `--add-modules`**.
8. Viết được ba ví dụ **java.base, java.sql, java.se** và các negative tests cho scope, visibility, module resolution.
9. Đánh giá lợi ích đọc hiểu source, rủi ro xung đột tên, thời điểm giữ imports tường minh và cách kiểm tra trong CI.

### Tiêu chí nghiệm thu

| Nội dung kiểm thử | Kết quả cần thấy |
| --- | --- |
| **Cú pháp** | `import module java.base;` biên dịch trên **JDK 25+ không preview flag** |
| **Tập tên** | `List`, `Map`, `Stream` trong nhiều package thuộc `java.base` có thể dùng tên ngắn |
| **Giới hạn visibility** | Internal/non-exported types **không tự trở thành accessible** |
| **Phạm vi** | Import ở `A.java` không khiến `B.java` tự nhận tên kiểu |
| **Xung đột** | `java.awt.List` và `java.util.List` gây ambiguity nếu cùng imported on demand |
| **Khắc phục** | Import kiểu cụ thể hoặc import package phù hợp trên JDK 25 |
| **Transitive** | `import module java.sql;` đưa thêm kiểu export từ `java.logging`/`java.xml` vào phạm vi |
| **Module resolution** | `java.se` cần nằm trong resolved/readable module graph; với classpath thường dùng `--add-modules java.se` |
| **Versioning** | Java 23 preview khác JDK 25 final; preview artifact JDK 23 không dùng trực tiếp ở JDK mới |

## 2. Nhìn lại cách import Java trước khi có module import

Trong Java thông thường có những dạng import sau:

```java
import java.util.List;            // single-type import
import java.util.*;               // type-import-on-demand: 1 package
import static java.lang.Math.PI;  // single-static import
import static java.lang.Math.*;   // static-import-on-demand
```

Ví dụ, một pipeline sử dụng `List`, `Stream`, `Function` và `Collectors` thường cần nhiều import:

```java
import java.util.List;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class OldStyleImports {
    public static void main(String[] args) {
        List<String> words = List.of("lan", "minh", "lan");
        var counts = words.stream().collect(
                Collectors.groupingBy(Function.identity(),
                        Collectors.counting()));
        System.out.println(counts);
    }
}
```

Thay bằng `import java.util.*;` **chưa đủ**, vì `java.util.function` và `java.util.stream` là **những package riêng**, không phải kiểu con tự được nhập từ package cha.

**Từ JDK 25**, có thể rút gọn cả nhóm thành:

```java
import module java.base;

public class ModuleImports25 {
    public static void main(String[] args) {
        List<String> words = List.of("lan", "minh", "lan");
        var counts = words.stream().collect(
                Collectors.groupingBy(Function.identity(),
                        Collectors.counting()));
        System.out.println(counts);
    }
}
```

Ở đây, `List` thuộc `java.util`, `Function` thuộc `java.util.function`, `Collectors` thuộc `java.util.stream`; các package ấy đều được **`java.base` export**. Do đó một module import giúp các tên công khai có thể được tra cứu mà không ghi từng package.

**Không nhầm phạm vi:** `import module java.base;` **không biến tất cả module trong JDK thành java.base**; nó giới hạn theo package exports và những phụ thuộc transitively readable của chính module đó. Mở rộng sang `java.desktop` hoặc `java.sql` là bước riêng.

## 3. Cú pháp chuẩn và vị trí hợp lệ trong source

Theo **JLS §7.5.5**, cấu trúc của single-module-import declaration là:

```text
SingleModuleImportDeclaration:
    import module ModuleName ;
```

Ví dụ:

```java
import module java.base;
import module java.sql;
```

### 3.1. Nên đặt ở đâu?

Trong một **ordinary compilation unit**:

```java
package org.example.orders;

import module java.base;
import java.sql.Connection;

public final class OrderQuery {
    public Map<String, Integer> totals() {
        return Map.of("accepted", 3, "rejected", 1);
    }

    public Connection connectionExample() {
        return null; // chỉ minh họa type trong API
    }
}
```

- `package` declaration (nếu có) đứng trước phần imports.
- Các `import` declarations đứng trước phần khai báo class/interface.
- `import module` **có thể trộn** với single-type, package-on-demand và static imports khi cần.
- Có thể dùng trong **compact compilation units** (final từ JDK 25) và **modular compilation units / module-info.java** theo quy tắc JLS, không chỉ trong classpath applications.
- Import một module **hai lần trong cùng file** là thừa; JLS coi các declaration trùng nhau như một lần import, nhưng không nên lặp trong code style.

### 3.2. Ví dụ cú pháp sai

| Câu lệnh | Vấn đề |
| --- | --- |
| `import java.base;` | Không phải import module; bị hiểu như import type `java.base` không tồn tại |
| `import module java.util;` | `java.util` là **package**, không phải module name |
| `import module java.base.*;` | Module import **không có `.*`** |
| `import static module java.base;` | Không tồn tại static-module-import |
| `import module "java.base";` | Module name không phải string literal |
| `import module nonexistent;` | Module không được tìm/readable, compiler error |
| `import module java.base` | Thiếu dấu chấm phẩy kết thúc import |
| Viết `import module` trong thân method | Imports là declarations ở đầu compilation unit, không phải statements |

**Không cần `module-info.java` chỉ để dùng `import module java.base;`** trong ứng dụng classpath. Nhưng khi dự án là **named module**, điều kiện *readability* và JPMS module graph vẫn áp dụng.

## 4. Trạng thái theo phiên bản: học Java 23, viết code hiện hành

| Java release | JEP | Trạng thái module import | Cách dùng phù hợp |
| --- | --- | --- | --- |
| **JDK 23** | **JEP 476** | **First preview** | Chỉ tái hiện trong lab với `--enable-preview`; không khuyên production |
| **JDK 24** | **JEP 494** | **Second preview** | Các quy tắc shadowing và java.se/java.base được cập nhật; vẫn là preview |
| **JDK 25 LTS** | **JEP 511** | **Final / permanent** | Dùng theo **JLS SE 25 §7.5.5**, không cần preview |
| **JDK 26/27** | Tiếp tục Java language feature | **Vẫn final** | Biên dịch theo release đích và kiểm tra compiler toolchain |

### Lệnh cho bài thực hành trên JDK hiện đại (khuyến nghị)

```sh
java --version
javac --version

# Dùng JDK 25 (hoặc cao hơn có --release 25).
javac --release 25 ModuleImports25.java
java ModuleImports25
```

**Không bật `--enable-preview`** cho module import final trên JDK 25+. Nếu đang dùng compiler JDK 27 để target `--release 25`, cần xác nhận compiler hỗ trợ release đó và API/library dependencies tương ứng.

### Lệnh lịch sử để tái hiện JDK 23 (không khuyên production)

```sh
# Chỉ trên JDK 23 đã cài và chuẩn bị cho lab.
javac --enable-preview --release 23 ModuleImports25.java
java --enable-preview ModuleImports25
```

Ví dụ `ModuleImports25.java` ở trên chỉ dùng ngữ pháp `import module java.base;` và các API ổn định đã tồn tại, nên minh họa được ý tưởng của JEP 476 trên JDK 23. Tuy nhiên **không mang class files preview JDK 23 sang JVM JDK 25/27**; mỗi round preview có hợp đồng gắn với release.

### Vì sao JEP 494 quan trọng?

**Second preview ở JDK 24** không chỉ đổi tên JEP mà còn chỉnh quy tắc **type-import-on-demand declarations có thể shadow các tên từ module import**, đồng thời làm **`java.se` requires transitive `java.base`** (và cho phép khai báo transitive dependency tới `java.base`). Từ đó import `java.se` có thể đưa **toàn bộ API Java SE** vào phạm vi theo cấu trúc module graph. **Đây là điểm không được suy ngược nguyên trạng về Java 23 first preview.**


## 5. Chính xác những tên nào được nhập?

Theo **JLS SE 25 §7.5.5**, một khai báo `import module M;` đưa vào cơ chế **on-demand name lookup** các **public top-level classes/interfaces** thuộc:

1. **Những package do module M export tới module đang biên dịch**, và
2. **Những package do các module mà module hiện tại đọc được *do đọc M* export tới module hiện tại** — tức quan hệ `requires transitive` theo module graph, có thể lan tiếp qua nhiều bước.

Các điều kiện được xem xét **ở compile time**. Chúng chịu ảnh hưởng của **module readability**, **qualified exports** và phiên bản module trên module path/runtime image.

### 5.1. Ba lớp lọc trước khi một tên khả dụng

```mermaid
flowchart TD
    A["import module M;"] --> B{"Module M đã được resolved và readable?"}
    B -->|Không| X["Compile-time error"]
    B -->|Có| C["Packages M exports tới module hiện tại"]
    B -->|Có| D["Packages từ transitive-readable modules qua M"]
    C --> E["Chỉ public top-level types accessible"]
    D --> E
    E --> F["On-demand simple names trong compilation unit"]
    F --> G{"Có xung đột/shadowing?"}
    G -->|Không| H["Tên ngắn resolve được"]
    G -->|Có| I["Thêm explicit/package import hoặc fully-qualified name"]
```

| Trường hợp trong module được import | Có vào phạm vi tên ngắn không? | Vì sao |
| --- | --- | --- |
| `public class Service` trong package `exports api;` | **Có**, nếu module readable | Package exported, top-level public |
| `interface Contract` (public) trong `exports api;` | **Có** | Public top-level interface |
| `package-private class Internal` trong `exports api;` | **Không** | Không phải public top-level type accessible |
| `public class Hidden` trong package **không export** | **Không** | JPMS encapsulation |
| `public class Restricted` trong `exports p to another.module;` | **Không** nếu module hiện tại không được chỉ định | Qualified exports |
| `public class FromTransitive` trong module N qua `M requires transitive N` | **Có**, nếu N export package tới module hiện tại | Transitive readability |
| Type ở N khi M chỉ có `requires N;` | **Không *do import M*** | Không có transitive readability qua M |
| Nested type `Map.Entry` | Không tự nhập tên đơn `Entry` | Module import chỉ public **top-level** types |
| Static method `Math.max` hoặc field `Math.PI` | **Không nhập trực tiếp** | Không phải static import |
| Resource file hoặc ServiceLoader provider | **Không được thêm vào tên Java** | Không phải Java type import |

**Nói chính xác:** module import nhập **khả năng tra cứu kiểu theo simple name**, không “import nguyên package thành một biến”, không “import private APIs” và **không load tất cả classes vào JVM khi startup**.

### 5.2. Public không đồng nghĩa accessible

Một class có khai báo `public` vẫn có thể nằm trong package mà module **không export**. Trong trường hợp đó, consumer ở module khác không được phép dùng class ấy chỉ vì nó biết module name.

Ví dụ về một module giả định:

```java
module com.example.engine {
    exports com.example.engine.api;
    // Không exports com.example.engine.internal
}
```

Nếu `com.example.engine.api.Service` là public, nó có thể được đưa vào scope khi consumer đọc module và dùng `import module com.example.engine;`. Nhưng `com.example.engine.internal.SecretUtil` **không** được nhập bằng tên ngắn, cũng không thành API hợp lệ khi cố dùng tên đầy đủ từ consumer module.

**`opens` không phải `exports`**: một package chỉ `opens` cho deep reflection **không vì thế trở thành exported package để module import**. Không dùng `--add-opens` để sửa lỗi compile thiếu public export; kiểm tra thiết kế module/API.

### 5.3. Qualified exports phụ thuộc người đang import

Ví dụ:

```java
module com.example.lib {
    exports com.example.publicapi;
    exports com.example.partnerapi to com.example.partner;
}
```

Module `com.example.partner` được phép thấy public types ở cả hai package (nếu đọc `com.example.lib`). Một module consumer khác chỉ thấy types thuộc `com.example.publicapi`. **Cùng một câu `import module com.example.lib;` có thể cho tập tên khả dụng khác nhau** theo module hiện tại và module graph.

Không lách bằng `import module com.example.lib;` hay `import com.example.partnerapi.Type;`: access checks của JPMS vẫn được áp dụng.

### 5.4. Public top-level khác nested member type

Ví dụ:

```java
import module java.base;

public class EntryDemo25 {
    public static void main(String[] args) {
        Map<String, Integer> map = Map.of("a", 1);
        Map.Entry<String, Integer> first = map.entrySet().iterator().next();
        System.out.println(first.getKey() + "=" + first.getValue());
    }
}
```

`Map` là **public top-level type** do package `java.util` được export. `Map.Entry` là **nested interface** của `Map`, có thể sử dụng qua tên đủ `Map.Entry` sau khi đã có `Map`. **Không kết luận `Entry` được nhập riêng chỉ nhờ `import module java.base;`**; nếu cần simple name `Entry`, dùng single-type import phù hợp `import java.util.Map.Entry;`.

## 6. Quan hệ transitive: đọc module kéo theo API nào?

### 6.1. Ví dụ hiện hành: `import module java.sql;`

Trên Java 25, module `java.sql` export API database và khai báo **transitive dependencies** tới các module như `java.logging` và `java.xml`.

Vì vậy:

```java
import module java.sql;

public class SqlScope25 {
    public static void main(String[] args) throws Exception {
        // java.sql:
        Connection unusedConnection = null;

        // java.logging qua transitive readability:
        Logger logger = Logger.getLogger("module-import-demo");

        // java.xml qua transitive readability:
        XPath xpath = XPathFactory.newInstance().newXPath();

        logger.info("Connection=" + unusedConnection
                + ", XPath=" + xpath.getClass().getSimpleName());
    }
}
```

```sh
# Dùng JDK 25+ (không preview).
javac --release 25 SqlScope25.java
java SqlScope25
```

**Expected:** source biên dịch, `Logger` và `XPath` resolve được mà không viết từng `import java.util.logging.Logger;`/`import javax.xml.xpath.XPath;`. Không có kết nối database thật và chương trình **không cần JDBC driver** cho ví dụ này.

**Không tổng quát hóa sai:** `import module java.sql;` không tự nhập toàn bộ các module khác chỉ vì chúng có mặt trong runtime image. Chỉ những exported types có liên quan từ module đang import và **transitive dependencies được đọc do module đó** mới thuộc phạm vi theo JLS.

### 6.2. Sơ đồ giả định: exports + requires transitive

Giả sử:

```java
module m.app {
    requires m.facade;
}

module m.facade {
    exports facade.api;
    exports facade.partner to m.app;
    requires transitive m.contract;
    requires m.helper;
}

module m.contract {
    exports contract.api;
}

module m.helper {
    exports helper.api;
}
```

Các module declarations trên là **ví dụ mô hình**, không đặt nhiều `module` declarations vào cùng một `module-info.java` thật. Với một file thuộc `m.app`:

```java
import module m.facade;

class Demo {
    FacadeService service;   // facade.api.FacadeService nếu public
    ContractType contract;   // contract.api.ContractType nếu public
}
```

| Package | Có đến từ import `m.facade`? | Lý do |
| --- | --- | --- |
| `facade.api` | Có | Export công khai từ m.facade |
| `facade.partner` | Có **trong m.app** | Export qualified tới m.app |
| `contract.api` | Có | m.facade `requires transitive m.contract` |
| `helper.api` | **Không do import đó** | m.facade chỉ `requires m.helper`, không transitive |
| Internal package chưa export | Không | Access restriction |

**Kết luận của ví dụ:** `import module M` không tương đương “gom tất cả những module nằm ở đằng sau M”. Tác động của `requires transitive` phải đọc từ **module descriptor và đồ thị readability**, không đoán theo tên.

### 6.3. `java.se`: aggregator module và thay đổi từ Java 24

`java.se` là một **aggregator module**: bản thân nó **không export package nào**, nhưng có các yêu cầu `requires transitive` tới những module Java SE khác.

- Ở **JDK 23 first preview**, không thể giả định `import module java.se;` bao gồm toàn bộ `java.base` API theo semantics mới.
- **JDK 24/JEP 494** cho phép transitive dependency tới `java.base`, và `java.se` được bổ sung `requires transitive java.base`.
- Từ **JDK 25 final/JEP 511**, `import module java.se;` có thể đưa **toàn bộ Java SE exported APIs** vào phạm vi (khi module readable/resolved), bao gồm `java.base`.

Ví dụ JDK 25:

```java
import module java.se;

public class JavaSeScope25 {
    public static void main(String[] args) {
        List<String> values = List.of("a", "b"); // java.base
        XPath xpath = XPathFactory.newInstance().newXPath(); // java.xml
        System.out.println(values.size()
                + ": " + xpath.getClass().getSimpleName());
    }
}
```

Với ứng dụng **classpath/unnamed module**, `java.se` **không thuộc default set of root modules**; cần bảo đảm nó được resolved:

```sh
javac --release 25 --add-modules java.se JavaSeScope25.java
java --add-modules java.se JavaSeScope25
```

Nếu là **named module**, khai báo dependency phù hợp trong `module-info.java` thay vì chỉ thêm cờ tùy tiện. **Không đồng nhất “Java SE API” với mọi module có prefix `jdk.*`**: JDK-specific tools/internal modules không tự trở thành public Java SE API qua `java.se`.

**Không nên dùng `import module java.se;` ở mọi file** khi chỉ cần hai loại. Phạm vi quá rộng làm tăng khả năng **trùng simple names** và giảm độ rõ ràng về dependencies.

## 7. Phạm vi (scope): một compilation unit, không phải toàn package

Một **import declaration** làm cho tên kiểu có thể dùng dưới dạng **simple name** trong **đúng compilation unit chứa import**. Nó không có phạm vi toàn project/module, không tự áp dụng sang source file ở cùng package, và không “đổi package hiện tại”.

### 7.1. Scope minh họa bằng hai source files

Tệp `A.java`:

```java
import module java.base;

class A {
    List<String> values() {
        return List.of("a");
    }
}
```

Tệp `B.java` **không khai báo import**:

```java
class B {
    // Compile error: List không nằm trong java.lang
    List<String> values = List.of("b");
}
```

Chạy:

```sh
javac --release 25 A.java B.java
```

**Expected:** `A.java` có thể resolve `List`; `B.java` báo lỗi không tìm thấy `List`. Việc compile cùng một lệnh, cùng thư mục hoặc cùng package **không chia sẻ import declarations**.

Sửa `B.java` thành:

```java
import java.util.List;

class B {
    List<String> values = List.of("b");
}
```

Bây giờ hai file đều tự có các tên cần thiết. **Ưu tiên import rõ kiểu** ở file có ít dependencies hoặc khi đọc source của nhiều nhóm/team khác nhau.

### 7.2. Scope trong các khai báo và annotation

Theo **JLS §6.3**, tên kiểu được nhập bởi module import có phạm vi trong:

- Các **class/interface declarations** của compilation unit hiện tại.
- **Module declaration** nếu import đặt trong một modular compilation unit.
- Một số **annotations áp dụng lên module/package declaration** của cùng compilation unit.

**Không** bao gồm các compilation units khác, **phần biểu thức của những import declarations khác**, hoặc **package declaration** (ngoại trừ annotation của chính package declaration theo quy tắc JLS).

### 7.3. Import không phải statement runtime

```java
import module java.base;

public class ScopeDemo25 {
    public static void main(String[] args) {
        List<Integer> values = List.of(1, 2, 3);
        System.out.println(values.size());
    }
}
```

Lệnh `import module` được xử lý khi **compile**; nó **không** chạy trước `main`, không gọi module initializer, không phân bổ List, không tự tạo objects và không làm lớp nào được load chỉ vì tên đã được import.

Mọi access, class loading, JCA providers, ServiceLoader hoặc native libraries vẫn phụ thuộc cơ chế runtime/module graph thực tế.


## 8. Trùng tên, ambiguity, shadowing: tính năng quan trọng nhất để sử dụng đúng

Vì một câu `import module java.base;` có thể đem vào scope **rất nhiều tên public**, khả năng trùng tên tăng lên khi kết hợp nhiều module.

### 8.1. Hai module cùng có `List`

Ví dụ **cố ý không biên dịch** trên JDK 25:

```java
import module java.base;    // java.util.List
import module java.desktop; // java.awt.List

public class AmbiguousList25 {
    List<String> values = List.of("a"); // ERROR: List is ambiguous
}
```

**Nguyên nhân:** `java.base` export `java.util.List` (interface), còn `java.desktop` export `java.awt.List` (class GUI). Hai class/interface công khai đều có **simple name `List`**. Module import là **on demand**; không chọn một tên tùy tiện khi gặp xung đột.

**Lưu ý:** `java.lang.classfile.Label` (được final trong JDK 24) cũng có thể xung đột tên `Label` với `java.awt.Label` khi cả `java.base` và `java.desktop` được import. Những sự trùng tên mới có thể xuất hiện khi nâng JDK dù source dùng ít thay đổi.

### 8.2. Cách sửa 1: single-type import tường minh

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedList25 {
    List<String> values = List.of("a");
    java.awt.List desktopList; // ghi tên đầy đủ nếu cần kiểu AWT
}
```

**Expected:** `List` được hiểu là `java.util.List`. Single-type import tường minh **shadow** các bản imported on demand có simple name giống nhau.

Đây là cách sửa **ít nhập nhằng nhất**, hoạt động tốt ngay cả khi chuyển giữa các phiên bản Java có quy tắc shadowing hơi khác ở giai đoạn preview.

### 8.3. Cách sửa 2: package-on-demand import ở JDK 24+

```java
import module java.base;
import module java.desktop;
import java.util.*;

public class ResolvedWithPackage25 {
    List<String> values = List.of("a");
}
```

Ở **JDK 24 second preview và JDK 25 final**, **type-import-on-demand `import java.util.*;` shadow các tên cùng simple name được nhập qua module import**. Vì vậy `List` từ `java.util` được ưu tiên, dù vẫn có `java.awt.List` trong phạm vi module import.

**Bẫy lịch sử:** đây là phần semantics được chỉnh qua **JEP 494 trong Java 24**. **Không khẳng định quy tắc package-on-demand shadow giống hệt trong Java 23 first preview**; hãy dùng JLS của compiler đang chạy. Với codebase cần ít gây bất ngờ, explicit `import java.util.List;` vẫn là lựa chọn an toàn và dễ review nhất.

### 8.4. Cách sửa 3: fully qualified name

```java
import module java.base;
import module java.desktop;

public class ExplicitNames25 {
    java.util.List<String> values = java.util.List.of("a");
    java.awt.List guiList; // chưa tạo instance: an toàn khi chạy headless
}
```

Cách này phù hợp ở vài điểm hiếm cần **hai kiểu cùng tên** trong một file. Tránh dùng tên đầy đủ cho tất cả types nếu làm source khó đọc.

### 8.5. Quy tắc ưu tiên cần nhớ trên JDK 25

| Tình huống | Kết quả |
| --- | --- |
| Hai `import module` đem vào cùng simple name `List` từ hai packages | **Ambiguous** nếu không có declaration shadowing phù hợp |
| Thêm `import java.util.List;` | **Single-type import** làm rõ `List` |
| Thêm `import java.util.*;` | **Type-import-on-demand shadow module import** (JDK 24+ semantics) |
| Thêm `import static SomeType.*;` đưa vào nested type cùng tên | **Static-import-on-demand** cũng có quy tắc shadow module import |
| Một type trùng tên được khai báo trong package đang biên dịch | Quy tắc declaration/shadowing của JLS quyết định; không tùy ý chọn module import |
| Hai **single-type imports** khác packages cùng simple name | Thường **compile-time error ngay ở imports**, dù có module import |
| Viết `import module java.base;` hai lần | Thừa, hiệu quả như một lần |
| Dùng tên đủ `java.util.List` | Không dựa vào lookup bằng simple name |
| Dùng một tên chưa xuất hiện trong code | Không có lý do gì compile phải resolve nó thành class cụ thể | 

**Đừng nghĩ module import thay đổi tên đầy đủ của type.** `java.util.List` vẫn là `java.util.List`; module import chỉ quyết định có dùng **`List`** trong source được hay không.

### 8.6. Shadowing không phải security boundary

Ngay cả khi `import java.util.List;` che `java.awt.List` trong phép lookup simple name, **cả hai vẫn là APIs có thể truy cập** theo module graph nếu đủ điều kiện. Shadowing **không tắt module khác**, không giấu API ở runtime, không có tác dụng quản lý quyền truy cập.

Tương tự, `--add-exports` là một cách **thay đổi access ở biên module** trong trường hợp hẹp, không phải giải pháp mặc định để chữa simple-name ambiguity. Với code mới, sửa import và thiết kế module rõ ràng hơn.

## 9. `import module` khác `requires` và `exports` như thế nào?

Đây là điểm dễ nhầm nhất khi học Java module system (JPMS).

| Cơ chế | Nơi khai báo | Tác động chính | Có đưa tên ngắn vào scope? |
| --- | --- | --- | --- |
| `import module M;` | Đầu source file / modular unit | Nhập accessible public types từ exports/transitive packages theo JLS | **Có, trong file hiện tại** |
| `requires M;` | `module-info.java` | Module hiện tại **đọc** M (readability edge) | **Không** tự import simple names vào source |
| `requires transitive M;` | `module-info.java` | Module hiện tại đọc M và chuyển tiếp readability cho client modules | **Không** tự import simple names |
| `exports p;` | `module-info.java` | Mở public types của package p cho các consumer modules | **Không** tự import ở consumer |
| `exports p to A;` | `module-info.java` | Chỉ export tới module A | Không, vẫn phải import/ref đầy đủ |
| `opens p;` | `module-info.java` | Cho phép deep reflection theo JPMS | **Không** tạo compile-time import access |
| `--add-modules M` | Command line | Thêm module root cho resolution | Không thay cú pháp source imports |
| `--add-reads`/`--add-exports` | Command line (tool/runtime) | Override/module graph/access tạm thời | Không là phương án chuẩn cho API design |
| `import p.Type;` | Đầu file Java | Nhập một type có canonical name | Có, type đó |
| `import p.*;` | Đầu file Java | Import on demand từ **một package** | Có, các types tương ứng |

### 9.1. Ví dụ named module đủ điều kiện

Cấu trúc minh họa (các tệp bên dưới là **bài tập viết code**, không tạo file mới trong STEP_4):

```text
src/
  example.report/
    module-info.java
    example/report/Report.java
```

Tệp `src/example.report/module-info.java`:

```java
module example.report {
    requires java.sql;
}
```

Tệp `src/example.report/example/report/Report.java`:

```java
package example.report;

import module java.sql;

public final class Report {
    public static void main(String[] args) {
        Driver driver = null;
        System.out.println("Uses type: " + Driver.class.getName());
    }
}
```

Build và chạy với **JDK 25**:

```sh
javac --release 25 --module-source-path src \
      -d out --module example.report

java --module-path out -m example.report/example.report.Report
```

**Giải thích:**

- `requires java.sql;` tạo **readability edge** để module `example.report` thấy `java.sql`.
- `import module java.sql;` cho phép code `Report.java` dùng `Driver` thay vì `java.sql.Driver`.
- `Driver.class.getName()` chỉ in tên class; không cần có JDBC driver provider và không kết nối database.
- Nếu xóa `requires java.sql;`, `import module java.sql;` **không tự tạo dependency** thay thế. Compiler sẽ báo module chưa được đọc hoặc type không accessible.

### 9.2. Import còn có thể đặt trong `module-info.java`

JLS SE 25 cho phép một **modular compilation unit** có imports trước module declaration, ví dụ:

```java
import module java.sql;

module example.report {
    requires java.sql;
    uses Driver;
}
```

Trong ví dụ trên, `Driver` ở `uses Driver;` được resolve thành `java.sql.Driver` theo quy tắc import và module readability. Cách viết tương đương mà nhiều dự án chọn vì rõ ràng hơn:

```java
module example.report {
    requires java.sql;
    uses java.sql.Driver;
}
```

**Không nên dùng `import module` trong `module-info.java` chỉ để rút bớt một tên hiếm** nếu đội chưa quen. `requires` vẫn có vai trò độc lập; không xóa nó chỉ vì đã có import.

### 9.3. Không có static import ngầm

```java
import module java.base;

public class NoStaticImport25 {
    public static void main(String[] args) {
        double a = Math.max(2.0, 3.0);  // OK: tên type Math có sẵn
        double b = Math.PI;             // OK: static field qua tên type

        // max(2.0, 3.0);               // ERROR nếu thiếu static import
        System.out.println(a + b);
    }
}
```

Nếu muốn dùng trực tiếp `max(...)` hoặc `PI` mà không viết `Math.`:

```java
import module java.base;
import static java.lang.Math.max;
import static java.lang.Math.PI;

public class WithStaticImport25 {
    public static void main(String[] args) {
        System.out.println(max(2.0, 3.0) + PI);
    }
}
```

**Kết luận:** module import không nhập static methods/fields trực tiếp. Những members chỉ được dùng bằng cú pháp **`Type.member`** hoặc một **static import riêng**.

### 9.4. Import không phải `ServiceLoader` hoặc module image builder

Một service provider chỉ được đưa vào resolved graph khi module resolution và cách đóng gói cho phép; `import module M;` không tự `uses`/`provides` service hay bổ sung provider JAR.

Để kiểm tra module graph của một runtime image, dùng công cụ phù hợp thay vì suy từ source imports. `jlink` có vai trò tạo custom runtime images; module import là **cơ chế lookup compile time**, không thay cho `jlink --add-modules`.


## 10. Cách quan sát module graph và tự kiểm tra tập tên

Không có một câu lệnh duy nhất in ra chính xác “mọi simple name mà import module M sẽ đưa vào” cho mọi source file. Kết quả còn phụ thuộc **module của compilation unit**, qualified exports, compiler release và những imports/declarations khác. Tuy vậy, có thể ghép các công cụ sau để điều tra:

```sh
# Xem các module trong JDK/runtime image hiện tại.
java --list-modules

# Kiểm tra descriptor chính thức của java.sql.
java --describe-module java.sql

# Kiểm tra descriptor của aggregator java.se.
java --describe-module java.se

# Nếu module được đóng gói trong modular JAR:
jar --describe-module --file libs/example-library.jar

# Phân tích static module dependencies của JAR ứng dụng (thay file thật).
jdeps --print-module-deps app.jar
```

### 10.1. Đọc `requires transitive` trước khi suy về imports

Một kết quả dạng mô tả cho `java.sql` có thể thể hiện:

```text
exports java.sql
exports javax.sql
requires transitive java.logging
requires transitive java.transaction.xa
requires transitive java.xml
```

Đây là **các dòng tiêu biểu**, không phải output đầy đủ và cố định của một bản JDK cụ thể. Câu hỏi từ đó là: **module nguồn có đọc được java.sql không?** Nếu có, các public types thuộc packages được `java.sql` export và những modules được đọc *do transitive dependencies của java.sql* là ứng viên được module import đưa vào simple-name lookup.

**Không nhầm modules có mặt trong image với modules đã resolved/readable.** Một module có trong `java --list-modules` không bảo đảm nó đã được đưa vào module graph của ứng dụng tại compile/run.

### 10.2. Khi compiler báo lỗi, dùng diagnostics rõ hơn

```sh
javac --release 25 -Xdiags:verbose AmbiguousList25.java
```

**Expected:** compiler chỉ ra các types có cùng tên và packages xuất phát. Đọc **hai candidates** trước khi sửa; đừng đổi ngẫu nhiên module hoặc tắt JavaDoc/JVM flags.

### 10.3. Có thể dùng tên đầy đủ để xác minh access không?

Có — ví dụ trong code dùng `java.util.List<String>` thay `List<String>`. Nếu compiler báo không thể truy cập khi dùng tên đầy đủ, nguyên nhân có thể là **module không đọc module chứa package, package chưa export**, hoặc dependency vắng mặt. Thêm một câu `import module M;` **không phải** phương án cấp quyền.

Ngược lại, nếu **fully qualified name chạy được** nhưng simple name không resolve, tập trung vào **imports, scope và shadowing**.

## 11. Chọn import hợp lý cho dự án thực tế

Module import có mục tiêu **giảm boilerplate**, đặc biệt trong code học tập, API examples hoặc các thư viện tổ chức exports hợp lý. Tuy vậy, **ít dòng import không luôn có nghĩa dễ hiểu hơn**.

### 11.1. Bảng lựa chọn

| Tình huống | Lựa chọn nên cân nhắc | Vì sao |
| --- | --- | --- |
| Một file dùng nhiều classes từ `java.util`, `java.util.stream`, `java.util.function` | `import module java.base;` trên JDK 25+ | Giảm nhóm imports từ nhiều packages cùng module |
| Chỉ dùng `List` và `Map` | `import java.util.List;` và `import java.util.Map;` | Dependency hiện rõ, scope hẹp |
| Code dùng SQL/JDBC + logging + XML APIs transitively exported | `import module java.sql;` | Group API phù hợp, vẫn cần giải thích transitive |
| GUI + collections gây `List` ambiguity | Explicit `import java.util.List;`/`java.awt.List` | Không dựa vào inference |
| Source là API public/thư viện duy trì lâu dài | Imports có chủ đích, formatter/linter thống nhất | Dễ review dependencies, hạn chế drift theo JDK |
| Ứng dụng modular JPMS | `requires` trong `module-info.java` + imports theo file | Giữ rõ readability và source lookup |
| Source phải biên dịch với `--release 21`/`23` | Package/type imports thông thường | Module import **chưa là final language feature** của release cũ |
| Tutorial nhỏ trên Java 25+ | `import module java.base;` hoặc compact source | Học API nhanh, giảm boilerplate |
| Ứng dụng cần “mọi Java SE APIs” | Có thể `import module java.se;` + module resolution phù hợp | Phạm vi rất rộng, chỉ dùng khi chủ đích |
| Internal/non-exported APIs | **Không** dùng module import để lách | JPMS encapsulation vẫn giữ nguyên |

### 11.2. Đánh đổi rõ ràng

**Lợi ích:**

- Ít dòng imports khi một module chứa nhiều public packages.
- Làm nổi bật **nhóm API** mà ứng dụng sử dụng.
- Hữu ích cho ví dụ/chương trình nhỏ, nơi điều kiện dependency đã rõ.
- Có thể tận dụng modules được thiết kế như **facade** với `requires transitive`.

**Chi phí/rủi ro:**

- Đưa thêm nhiều simple names vào scope, tăng khả năng ambiguous khi thêm module hoặc nâng JDK.
- Code reviewer khó nhận ra một type thuộc package nào nếu chỉ nhìn import module.
- Qualified exports/transitive graph thay đổi theo module version hoặc context.
- Không giảm các quyết định về JPMS readability; có thể gây hiểu nhầm giữa `import` và `requires`.
- Có thể làm import-on-demand cho một tên **shadow** tên từ module khác theo quy tắc JDK 25, khiến ngữ nghĩa code phụ thuộc tương tác import rules.

**Khuyến nghị:** trong dự án có coding standard nghiêm ngặt, thống nhất rule **explicit imports cho những simple names dễ trùng** như `List`, `Date`, `Label`; sử dụng module import khi thật sự tăng rõ ràng, không dùng chỉ vì ít ký tự hơn.

### 11.3. Minimum runtime và biên dịch lại

Một source file sử dụng `import module java.base;` là source Java 25 final. Khi chạy:

```sh
# Compiler JDK 25; không thể dùng cú pháp ngôn ngữ Java 25 ở target 21.
javac --release 21 ModuleImports25.java
```

**Expected: compile error** do cú pháp module import không thuộc Java 21. **`--release` không chỉ đổi major version của bytecode**; nó còn giới hạn **cú pháp ngôn ngữ và Java SE APIs** cho release đích.

Có hai cách tiếp cận:

1. Nếu vẫn hỗ trợ Java 21, **giữ imports truyền thống** và không dùng language feature Java 25 trong shared source.
2. Nếu nâng minimum runtime lên Java 25+, **đổi compiler release target**, cập nhật dependencies/CI/documentation, kiểm thử thật trên JDK đích.

**Đừng lấy `javac --enable-preview --release 23` trên compiler JDK 25** để tạo binary cho JVM 23. Preview chỉ được bật cho release của compiler hiện tại; không có cách hợp lệ “backport” một preview cũ qua flag ấy.

### 11.4. Về binary và hiệu năng

`import module M;` thay đổi **cú pháp và name resolution ở compile time**, không phải một JEP tăng tốc JIT hay thêm instruction vào JVM. Với cùng một type/method được resolve, import style **không phải yếu tố làm thuật toán nhanh hơn**.

Tuy nhiên có một nguồn rủi ro source compatibility: khi nâng JDK/module API, **tập hợp public types được export có thể thay đổi**, dẫn đến simple-name ambiguity mới. Vì vậy compile regression tests vẫn quan trọng.

## 12. Ma trận kiểm thử: đúng phạm vi tên và đúng hành vi

| Test ID | Bài kiểm tra | Expected result | Trục |
| --- | --- | --- | --- |
| **SYN-01** | `import module java.base;` trên JDK 25 | Biên dịch không preview | Syntax |
| **SYN-02** | `import module java.util;` | Compiler lỗi vì không phải module | Syntax |
| **SYN-03** | `import module java.base.*;` | Compiler lỗi | Syntax |
| **SYN-04** | Đặt import trong method body | Compiler lỗi | Grammar |
| **SYN-05** | Cùng module import viết hai lần | Về semantics tương đương một lần | Redundancy |
| **SCP-01** | Một file import module `java.base` rồi dùng `List`, `Map`, `Stream` | Names resolve được | Scope |
| **SCP-02** | `A.java` có import, `B.java` không có | B không dùng `List` đơn tên được | Scope |
| **SCP-03** | Kiểu `Map.Entry` chỉ viết `Entry` | Không có nested type import ngầm | Scope |
| **SCP-04** | Dùng `max(...)` không static import | Không tự resolve từ module import | Scope |
| **EXP-01** | Public top-level type trong exported package | Import được nếu readable | Export |
| **EXP-02** | Public type trong non-exported package | Không thể import/qualified-access bình thường | Encapsulation |
| **EXP-03** | Qualified exports tới module khác | Consumer hiện tại không được access | Export |
| **TRN-01** | `java.sql` đưa `Logger` và `XPath` vào scope | Biên dịch với JPMS graph đúng | Transitive |
| **TRN-02** | Module dùng `requires M` không transitive tới N | Types của N không imported do import M | Transitive |
| **TRN-03** | `java.se` + `--add-modules java.se` (classpath) | Các Java SE names phù hợp resolve | Resolution |
| **AMB-01** | `java.base` + `java.desktop` và `List` | Ambiguous compile error | Ambiguity |
| **AMB-02** | Thêm `import java.util.List;` | Resolve thành `java.util.List` | Shadowing |
| **AMB-03** | Thêm `import java.util.*;` trên JDK 25 | Package-on-demand shadow module import | Shadowing |
| **AMB-04** | Dùng `java.awt.List` và `java.util.List` đầy đủ | Không dựa vào simple-name lookup | Qualification |
| **JPMS-01** | Named module có `requires java.sql;` | `import module java.sql;` hoạt động | Readability |
| **JPMS-02** | Xóa `requires java.sql;` khỏi named module | Compilation fails | Readability |
| **JPMS-03** | Import trong `module-info.java` với `uses Driver;` | Resolve `java.sql.Driver` nếu module readable | Modular unit |
| **MIG-01** | Dùng `--release 21` với module import | Compiler từ chối source Java 25 | Compatibility |
| **MIG-02** | Dùng `--release 25` JDK 25/27 | Biên dịch bình thường, không preview | Compatibility |
| **MIG-03** | Build preview JDK 23, chạy trên JDK 25 | Không được phụ thuộc preview binary cũ | Compatibility |
| **OPS-01** | `java --describe-module java.sql` | Thấy exports/transitive dependencies | Tooling |
| **OPS-02** | Update JDK và compile lại cùng source | Không có ambiguity mới chưa được review | CI |

**Đánh giá kết quả:** một trường hợp cố tình gây compiler error là **negative test PASS nếu lỗi đúng nguyên nhân mong đợi**. Không nên chạy tất cả snippets lỗi trong cùng một build rồi coi CI fail là sản phẩm hỏng. Tách test cases và ghi expected exit codes.

### Hướng xây CI matrix

```text
job: jdk25-module-import
  compiler: JDK 25
  flags: --release 25
  expected: positive samples compile/run PASS

job: jdk27-module-import
  compiler: JDK 27
  flags: --release 27
  expected: no new ambiguity/regression

job: jdk21-minimum-runtime
  compiler: JDK 25
  flags: --release 21
  expected: traditional-import fallback PASS; module-import source FAIL

job: java23-historical-preview-lab (optional)
  compiler/runtime: JDK 23
  flags: --enable-preview --release 23 / --enable-preview
  expected: only JEP476 historical semantics, no production artifact
```

Đây là **pseudocode mô tả CI jobs**, không phải YAML của một hệ thống CI cụ thể. Tạo jobs tương ứng với build tool đang dùng, pin JDK/vendor/patch và lưu compiler diagnostics.

## 13. Tình huống lỗi thường gặp

| Triệu chứng | Khả năng cao | Kiểm tra/cách sửa |
| --- | --- | --- |
| `class, interface, enum, or record expected` gần `import module` | Import bị đặt sai vị trí | Đưa về đầu compilation unit |
| `preview features are disabled by default` trên JDK 23 | JEP 476 chưa final ở 23 | Lab dùng `--enable-preview --release 23`, production dùng JDK 25 |
| `--enable-preview` bị từ chối với `--release 23` trên JDK 25 | Preview flag không dành cho release khác compiler | Biên dịch lại theo source/final API JDK 25 |
| `reference to List is ambiguous` | Cùng import java.base/java.desktop | Single-type import hoặc FQN |
| Compiler chọn tên từ import `java.util.*` thay vì module import | Quy tắc shadowing JDK 24+ | Đọc JLS §6.4.1 và làm rõ bằng explicit import |
| `module not found: java.se` hoặc không đọc được | Module chưa resolved/readable | Trên classpath thử `--add-modules java.se`; với JPMS xem `requires` |
| `package ... is not visible` | Missing readability hoặc non-exported package | Kiểm tra `module-info.java` và exports |
| `cannot find symbol` cho public type thuộc module transitive | Dependency không phải `requires transitive` hoặc qualified exports không phù hợp | Dùng `java --describe-module` và JLS |
| Nested interface `Entry` không resolve | Module import không tự nhập nested member type | `Map.Entry` hoặc single-type import |
| Static `max()` không resolve | Module import không phải static import | `Math.max(...)` hoặc `import static Math.max;` |
| Một file khác cùng package thiếu `List` | Imports không có scope toàn package | Thêm import ở từng file |
| Code chạy trên JDK 25 nhưng không compile dưới `--release 21` | Module import là language feature Java 25 final | Dùng import truyền thống hoặc nâng minimum runtime |
| `ClassNotFoundException` khi load ứng dụng | Vấn đề runtime packaging/classloading | Kiểm tra classpath/modulepath/image, không chỉ imports |
| Một library JAR có qualified exports thay đổi | Module API/visibility contract thay đổi | Pin dependency, compile tests trên JDK đích |
| Nhiều unused imports khi dùng module import | Style/linter hoặc IDE config không hợp | Tối giản imports, cài formatter/linter hiểu Java 25 |
| IDE tô đỏ module import nhưng `javac` 25 compile được | IDE parser/language level chưa cập nhật | Nâng IDE/toolchain và project language settings |

### Một quy trình chẩn đoán ngắn

1. Kiểm tra **`javac --version`** và flags `--release`/`--enable-preview`.
2. Xác định tên sau `import module` là **module name thật**, có trong module path/runtime.
3. Với named modules, rà **`requires`** và điều kiện readability.
4. Mở module descriptor, xem **`exports`, `exports ... to`, `requires transitive`**.
5. Với ambiguity, thêm **explicit type import hoặc fully qualified name**.
6. Thử lại trên JDK đích; giữ compiler diagnostics, không đưa các cờ lách JPMS không cần thiết.


## 14. Bài thực hành có đáp án

### Bài A — Thay nhiều package imports bằng một module import

**Đề bài:** dùng API `List`, `Map`, `Stream` và `Predicate` trong JDK 25. Viết hai phiên bản: từng import kiểu cụ thể và `import module java.base;`.

**Đáp án tham khảo:**

```java
import module java.base;

public class Collections25 {
    public static void main(String[] args) {
        Predicate<String> longEnough = s -> s.length() >= 3;
        List<String> result = Stream.of("an", "binh", "lan")
                .filter(longEnough)
                .toList();
        Map<String, Integer> lengths = result.stream()
                .collect(Collectors.toMap(s -> s, String::length));
        System.out.println(lengths);
    }
}
```

```sh
javac --release 25 Collections25.java
java Collections25
```

**Expected:** in một map chứa hai key `binh` và `lan` với lengths `4` và `3` (map iteration order không phải hợp đồng; không assert chuỗi in theo thứ tự cố định). Đổi import module về package imports phải giữ nguyên logic.

### Bài B — Bắt lỗi phạm vi giữa hai files

**Đề bài:** tạo hai classes trong cùng package, chỉ một file có `import module java.base;`; cả hai dùng `List`.

**Expected:** file thiếu import báo compile error ở `List`. Thêm `import java.util.List;` trong file đó sẽ sửa lỗi. **Một import không áp dụng cho cả package hoặc build command.**

### Bài C — Gây ambiguity có kiểm soát

**Đề bài:** trong một file, import `java.base` và `java.desktop`, rồi khai báo `List<String>`.

**Expected:** compiler báo ambiguous giữa `java.util.List` và `java.awt.List`. Thử ba bản sửa: `import java.util.List;`, `import java.util.*;` (JDK 25), hoặc fully qualified name. Giải thích quy tắc **JDK 24+ package-on-demand shadow module import**.

### Bài D — Kiểm tra transitive Java SE APIs

**Đề bài:** dùng `import module java.sql;`, khai báo biến kiểu `Logger` và `XPath`, không viết hai package imports tường minh.

**Expected:** JDK 25 compile được do `java.sql` đọc các modules `java.logging` và `java.xml` transitively; không cần tạo JDBC connection hay database.

### Bài E — Aggregator `java.se`

**Đề bài:** chạy ví dụ JavaSeScope25 trên classpath mà quên `--add-modules java.se`, sau đó thêm option.

**Expected:** khi `java.se` chưa resolved/readable, compiler báo module chưa có trong graph; khi thêm `--add-modules java.se` ở compile/run thích hợp, các types trong Java SE API được resolve. Nhớ rằng đây là **đặc điểm module resolution**, không phải câu lệnh `import` tự bật một module.

### Bài F — So `exports` và `opens`

**Đề bài:** tạo hai packages trong named module, một `exports` và một chỉ `opens`. Consumer module khai báo `requires` và `import module`.

**Expected:** public top-level type của package `exports` có thể dùng theo rules; type trong package chỉ `opens` **không tự truy cập được ở compile time**. Không sửa bằng cách cấp quyền deep reflection khi mục tiêu là public API.

### Bài G — Static method không tự import

**Đề bài:** thêm `import module java.base;` rồi gọi `max(1, 2)`. Hãy sửa mà không xóa module import.

**Expected:** dùng `Math.max(1, 2)` hoặc thêm `import static java.lang.Math.max;`. Module import không import trực tiếp static methods.

### Bài H — Named module không có `requires`

**Đề bài:** bỏ `requires java.sql;` khỏi `module-info.java` của dự án example.report, giữ `import module java.sql;`.

**Expected:** compiler từ chối vì module không readable. Thêm lại `requires java.sql;`, không đổi `import module` thành `--add-opens`.

### Bài I — Khảo sát tương thích release

**Đề bài:** build ModuleImports25.java bằng:

```sh
javac --release 21 ModuleImports25.java
javac --release 25 ModuleImports25.java
```

**Expected:** bản `--release 21` lỗi syntax, bản `--release 25` thành công trên compiler JDK 25+. Không sử dụng preview flags để lách minimum runtime requirement.

### Bài J — Kiểm tra module descriptor

**Đề bài:** đọc `java --describe-module java.sql` và `java --describe-module java.se` trên JDK 25; ghi module exports và transitive dependencies.

**Expected:** giải thích được vì sao `java.sql` đem thêm logging/XML API vào scope và vì sao `java.se` có thể đem các API `java.base` vào scope từ JDK 24/25. Không cần đọc internal implementation files của JDK.

## 15. Câu hỏi ôn tập và đáp án

**Câu 1 — `import module java.base;` có nhập mọi class trong JDK không?**

**Không.** Nó nhập on demand các **public top-level types** thuộc packages mà `java.base` export tới module hiện tại, cùng những trường hợp transitive theo JLS. Nó không tự nhập modules `java.desktop`/`java.sql` hoặc các `jdk.internal.*` APIs.

**Câu 2 — Từ Java nào có `import module` final?**

**JDK 25, JEP 511.** Java 23 là **first preview JEP 476**, Java 24 là **second preview JEP 494**. Với code mới, dùng compiler/JLS 25+ và **không bật preview**.

**Câu 3 — Import module có đưa public types từ package chưa export vào scope không?**

**Không.** `public` chỉ là một điều kiện; **JPMS exports và module readability** vẫn cần đúng. Qualified exports có thể khác nhau theo consumer module.

**Câu 4 — Vì sao `java.sql` có thể giúp dùng `Logger` và `XPath`?**

Do `java.sql` có **requires transitive dependencies** tới các modules export các types tương ứng. Quy tắc import module cho phép tra cứu cả những types có được qua transitive readability.

**Câu 5 — `import module` khác `requires` ở điểm nào?**

`import module` làm **simple names** khả dụng trong source compilation unit; `requires` tạo **module readability dependency** trong `module-info.java`. Không có cái nào thay hoàn toàn cho cái kia.

**Câu 6 — Vì sao `List` ambiguous khi import `java.base` và `java.desktop`?**

Hai modules export public types cùng tên `java.util.List` và `java.awt.List`. Dùng **single-type import**, **package-on-demand import** theo JDK25 shadowing rules hoặc **fully qualified name**.

**Câu 7 — Một file import module thì các files cùng package có được dùng tên ngắn không?**

**Không.** Import có scope của **compilation unit chứa declaration**, không lan sang các files khác dù được compile cùng lúc.

**Câu 8 — `import module java.base;` có nhập `Math.max` như static method `max()` không?**

**Không.** Nó cho phép type names; gọi `Math.max(...)` hoặc `import static java.lang.Math.max;` riêng.

**Câu 9 — Vì sao phải dùng `--add-modules java.se` với chương trình classpath?**

Bởi `java.se` không thuộc default roots trong trường hợp thông thường của unnamed module. Import module không tự thêm module vào resolved graph. Với named modules, định nghĩa `requires` cho graph đúng.

**Câu 10 — Có nên mặc định dùng `import module java.se;` cho mọi file?**

Không. Phạm vi rất rộng dễ gây trùng tên và che khuất package dependency. Dùng import module theo nhu cầu; file chỉ dùng một vài types thường rõ hơn với single-type imports.

## 16. Checklist áp dụng và kết luận

- [ ] Đã phân biệt **JDK 23 preview JEP 476** với **JDK 25 final JEP 511**.
- [ ] Dùng JDK/vendor còn cập nhật; không lấy Java 23 non-LTS làm production baseline.
- [ ] Cú pháp đúng: `import module M;`, với **M là module name**.
- [ ] Import được đặt ở phần import declarations, không trong method body.
- [ ] Xác nhận module M đã **resolved và readable** trong môi trường build.
- [ ] Với named modules, `module-info.java` vẫn khai báo **requires** phù hợp.
- [ ] Biết `import module` chỉ có scope trong **compilation unit hiện tại**.
- [ ] Không kỳ vọng imports lan sang files khác cùng package.
- [ ] Biết tên ngắn chỉ áp dụng cho **public top-level types accessible**.
- [ ] Kiểm tra `exports`/`exports ... to`, không nhầm với `opens`.
- [ ] Kiểm tra dependencies `requires transitive` theo module descriptor.
- [ ] Không kỳ vọng `requires` thường tương đương `requires transitive`.
- [ ] Không kỳ vọng package con được tự nhập qua `import p.*;`.
- [ ] Không kỳ vọng nested type `Entry` được nhập riêng qua `import module`.
- [ ] Không kỳ vọng `Math.max` tự được static import vào `max()`.
- [ ] Thử compile trên JDK đích để bắt **ambiguous simple names** mới.
- [ ] Với `List`/`Date`/`Label`, ưu tiên explicit imports khi cần rõ ràng.
- [ ] Khi kết hợp `import p.*;` với module imports, dùng semantics **JDK 24+/JLS 25**.
- [ ] Với `java.se` trên classpath, kiểm tra `--add-modules java.se`.
- [ ] Không suy từ `import module` rằng module/class đã được eager load ở runtime.
- [ ] Không dùng `--add-opens` để sửa lỗi source import hoặc exports.
- [ ] Nếu còn hỗ trợ Java 21/23 stable, giữ import package/type kiểu truyền thống.
- [ ] Biên dịch module import final bằng **`--release 25` hoặc JDK mới thích hợp**.
- [ ] Không mang preview Java 23 artifacts trực tiếp sang runtime JDK25/27.
- [ ] CI có positive/negative compiler tests và JPMS/module graph checks.
- [ ] Các source imports được review vì **độ rõ ràng và phạm vi**, không chỉ ngắn.
- [ ] Tham khảo JLS/JEP của **đúng JDK đích** nếu behavior gặp khác biệt.

**Kết luận:** **`import module M;` là một cách nhập tên kiểu có phạm vi compile-time rõ ràng**: nó nhập on demand các **public top-level classes/interfaces** từ những packages accessible mà M export và các exported packages đi qua transitive readability. Nó **không cấp quyền JPMS, không nhập static members, không ảnh hưởng các files khác và không tự đưa module vào module graph**. Giá trị hiện hành của ý tưởng Java 23 là **cú pháp đã final trong Java 25**; hãy chọn import module khi làm rõ nhóm APIs và giảm boilerplate, nhưng giữ explicit imports để tránh ambiguity và giúp code review. **Đừng mang những giả định từ JDK 23 preview vào JLS Java 25/27 mà không đối chiếu.**

## Tài liệu tham khảo chính thức

- [JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476) — first preview trong JDK 23.
- [Oracle Java 23 — Module Import Declarations](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html) — cú pháp và ý tưởng đầu tiên.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494) — thay đổi shadowing, `java.se`/`java.base` trong JDK 24.
- [Oracle Java 24 — Module Import Declarations (Second Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html) — hướng dẫn phiên bản thứ hai.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) — final trong JDK 25.
- [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — ví dụ java.base/java.sql/java.se, ambiguity và `--add-modules java.se`.
- [Java SE 25 JLS §7.5 — Import Declarations, §7.5.5 Single-Module-Import](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5) — ngữ nghĩa chính thức của cú pháp và transitive imports.
- [Java SE 25 JLS §6.3 — Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3) — phạm vi của types được import.
- [Java SE 25 JLS §6.4.1 — Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1) — thứ tự ưu tiên giữa module/package/single-type imports.
- [Java SE 25 JLS §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7) — `requires`, `requires transitive`, `exports`, `opens`.
- [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận Java 25 final.
- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — đối chiếu trạng thái hiện hành.
- [Java SE 25 — java.lang.module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html) — module resolution và readability.
- [Oracle Java 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release`, `--module-path`, `--add-modules` và diagnostics.
- [Oracle Java 25 — java](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `--add-modules`, `--module-path`, `--describe-module`.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn release/JDK còn bảo trì.
